-- Apply after checkout_stock_reservations.sql and mercadopago_orders_checkout.sql.
-- Harden payment finalization, reservation locking, and client table privileges.

ALTER TABLE public.orders
    ADD COLUMN IF NOT EXISTS mercadopago_payment_id text;

CREATE UNIQUE INDEX IF NOT EXISTS orders_mercadopago_payment_id_uidx
    ON public.orders (mercadopago_payment_id)
    WHERE mercadopago_payment_id IS NOT NULL;

REVOKE ALL ON TABLE public.orders, public.orders_items, public.order_status_history
    FROM PUBLIC, anon, authenticated;
REVOKE SELECT (mercadopago_order_id, mercadopago_payment_id, payment_preference_id)
    ON TABLE public.orders
    FROM PUBLIC, anon, authenticated;
GRANT SELECT (
    id,
    user_id,
    status,
    subtotal,
    discount,
    shipping_price,
    total,
    destination_cep,
    coupon_code,
    tracking_code,
    created_at,
    updated_at
) ON TABLE public.orders TO authenticated;
GRANT SELECT ON TABLE public.orders_items, public.order_status_history TO authenticated;

REVOKE TRUNCATE, REFERENCES, TRIGGER ON TABLE public.product
    FROM PUBLIC, anon, authenticated;

REVOKE ALL ON TABLE public.order_stock_reservations, public.late_payment_refunds
    FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.set_orders_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_orders_updated_at ON public.orders;
CREATE TRIGGER trg_orders_updated_at
    BEFORE UPDATE ON public.orders
    FOR EACH ROW
    EXECUTE FUNCTION public.set_orders_updated_at();

CREATE OR REPLACE FUNCTION public.finalize_order_stock_atomic(
    p_order_id uuid,
    p_mp_status text,
    p_payment_id text
)
RETURNS TABLE (action text)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_order_status text;
    v_order_created_at timestamptz;
    v_order_payment_id text;
    v_migration_applied_at timestamptz;
    v_current_time timestamptz;
    v_payment_id text;
    v_error_message text;
    v_item record;
    v_reservation record;
    v_item_count integer := 0;
    v_reservation_count integer;
    v_expired_count integer;
    v_legacy_stock_reserved boolean := TRUE;
    v_refund_status text;
BEGIN
    IF p_order_id IS NULL OR p_mp_status IS NULL THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'invalid_payment_finalization';
    END IF;

    v_payment_id := NULLIF(btrim(p_payment_id), '');
    IF p_mp_status = 'approved' AND v_payment_id IS NULL THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'payment_id_required_for_approval';
    END IF;

    SELECT orders.status, orders.created_at, orders.mercadopago_payment_id
      INTO v_order_status, v_order_created_at, v_order_payment_id
      FROM public.orders AS orders
     WHERE orders.id = p_order_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'order_unavailable';
    END IF;

    IF p_mp_status = 'approved'
       AND EXISTS (
           SELECT 1
             FROM public.orders AS other_orders
            WHERE other_orders.mercadopago_payment_id = v_payment_id
              AND other_orders.id <> p_order_id
       ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'payment_id_order_mismatch';
    END IF;

    PERFORM 1
      FROM public.order_stock_reservations AS reservations
     WHERE reservations.order_id = p_order_id
     ORDER BY reservations.product_id
     FOR UPDATE;

    v_current_time := clock_timestamp();

    IF p_mp_status = 'approved' THEN
        IF v_order_status = 'cancelled' THEN
            v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
            RETURN QUERY SELECT v_refund_status;
            RETURN;
        END IF;

        IF v_order_status IN ('paid', 'processing', 'shipped', 'delivered', 'returned') THEN
            IF v_order_payment_id IS NULL THEN
                -- The trusted backend must validate the provider resource,
                -- external reference, amount, and currency before this backfill.
                UPDATE public.orders AS orders
                   SET mercadopago_payment_id = v_payment_id
                 WHERE orders.id = p_order_id;
                RETURN QUERY SELECT 'already_paid'::text;
                RETURN;
            END IF;

            IF v_order_payment_id = v_payment_id THEN
                RETURN QUERY SELECT 'already_paid'::text;
                RETURN;
            END IF;

            v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
            RETURN QUERY SELECT v_refund_status;
            RETURN;
        END IF;

        IF v_order_status <> 'pending_payment' THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P0001',
                MESSAGE = 'payment_approved_after_order_closed';
        END IF;

        SELECT count(*)
          INTO v_reservation_count
          FROM public.order_stock_reservations AS reservations
         WHERE reservations.order_id = p_order_id
           AND reservations.status = 'reserved';

        IF v_reservation_count > 0 THEN
            SELECT count(*)
              INTO v_expired_count
              FROM public.order_stock_reservations AS reservations
             WHERE reservations.order_id = p_order_id
               AND reservations.status = 'reserved'
               AND reservations.expires_at <= v_current_time;

            IF v_expired_count > 0 THEN
                FOR v_reservation IN
                    SELECT reservations.product_id, reservations.quantity
                      FROM public.order_stock_reservations AS reservations
                     WHERE reservations.order_id = p_order_id
                       AND reservations.status = 'reserved'
                     ORDER BY reservations.product_id
                     FOR UPDATE
                LOOP
                    UPDATE public.product AS product
                       SET stock = product.stock + v_reservation.quantity
                     WHERE product.id = v_reservation.product_id;
                END LOOP;

                UPDATE public.order_stock_reservations AS reservations
                   SET status = 'released'
                 WHERE reservations.order_id = p_order_id
                   AND reservations.status = 'reserved';

                UPDATE public.orders AS orders
                   SET status = 'cancelled'
                 WHERE orders.id = p_order_id;

                INSERT INTO public.order_status_history (order_id, status, note)
                VALUES (
                    p_order_id,
                    'cancelled',
                    'Pagamento aprovado após expiração da reserva; reembolso integral enfileirado.'
                );

                v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
                RETURN QUERY SELECT v_refund_status;
                RETURN;
            END IF;

            IF EXISTS (
                SELECT 1
                  FROM (
                      SELECT items.product_id, sum(items.quantity)::integer AS quantity
                        FROM public.orders_items AS items
                       WHERE items.order_id = p_order_id
                       GROUP BY items.product_id
                  ) AS items
                  FULL OUTER JOIN (
                    SELECT reservations.product_id, reservations.quantity
                      FROM public.order_stock_reservations AS reservations
                     WHERE reservations.order_id = p_order_id
                       AND reservations.status = 'reserved'
                  ) AS reservations
                    ON reservations.product_id = items.product_id
                 WHERE items.product_id IS NULL
                    OR reservations.product_id IS NULL
                    OR items.quantity <> reservations.quantity
            ) THEN
                RAISE EXCEPTION USING
                    ERRCODE = 'P0001',
                    MESSAGE = 'order_stock_reservation_inconsistent';
            END IF;

            UPDATE public.order_stock_reservations AS reservations
               SET status = 'committed'
             WHERE reservations.order_id = p_order_id
               AND reservations.status = 'reserved';
        ELSE
            IF EXISTS (
                SELECT 1
                  FROM public.order_stock_reservations AS reservations
                 WHERE reservations.order_id = p_order_id
            ) THEN
                UPDATE public.orders AS orders
                   SET status = 'cancelled'
                 WHERE orders.id = p_order_id;

                INSERT INTO public.order_status_history (order_id, status, note)
                VALUES (
                    p_order_id,
                    'cancelled',
                    'Pagamento aprovado sem reserva ativa; reembolso integral enfileirado.'
                );

                v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
                RETURN QUERY SELECT v_refund_status;
                RETURN;
            END IF;

            SELECT migration.applied_at
              INTO v_migration_applied_at
              FROM public.stock_reservation_migration AS migration
             WHERE migration.singleton IS TRUE;

            IF v_migration_applied_at IS NULL
               OR v_order_created_at >= v_migration_applied_at THEN
                UPDATE public.orders AS orders
                   SET status = 'cancelled'
                 WHERE orders.id = p_order_id;

                INSERT INTO public.order_status_history (order_id, status, note)
                VALUES (
                    p_order_id,
                    'cancelled',
                    'Pagamento aprovado sem reserva de estoque; reembolso integral enfileirado.'
                );

                v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
                RETURN QUERY SELECT v_refund_status;
                RETURN;
            END IF;

            -- Only orders created before this migration may use legacy
            -- inventory finalization. Roll back partial decrements if any
            -- item is unavailable, then queue a full refund.
            BEGIN
                FOR v_item IN
                    SELECT items.product_id, sum(items.quantity)::integer AS quantity
                      FROM public.orders_items AS items
                     WHERE items.order_id = p_order_id
                     GROUP BY items.product_id
                     ORDER BY items.product_id
                LOOP
                    v_item_count := v_item_count + 1;
                    IF v_item.product_id IS NULL THEN
                        RAISE EXCEPTION USING
                            ERRCODE = 'PZ001',
                            MESSAGE = 'legacy_order_item_product_missing';
                    END IF;

                    UPDATE public.product AS product
                       SET stock = product.stock - v_item.quantity
                     WHERE product.id = v_item.product_id
                       AND product.active IS TRUE
                       AND product.stock >= v_item.quantity;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION USING
                            ERRCODE = 'PZ001',
                            MESSAGE = 'insufficient_stock';
                    END IF;

                    INSERT INTO public.order_stock_reservations (
                        order_id, product_id, quantity, status
                    )
                    VALUES (p_order_id, v_item.product_id, v_item.quantity, 'committed');
                END LOOP;

                IF v_item_count = 0 THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'PZ001',
                        MESSAGE = 'legacy_order_items_missing';
                END IF;
            EXCEPTION
                WHEN SQLSTATE 'PZ001' THEN
                    GET STACKED DIAGNOSTICS v_error_message = MESSAGE_TEXT;
                    IF v_error_message IN (
                        'legacy_order_item_product_missing',
                        'insufficient_stock',
                        'legacy_order_items_missing'
                    ) THEN
                        v_legacy_stock_reserved := FALSE;
                    ELSE
                        RAISE;
                    END IF;
            END;

            IF NOT v_legacy_stock_reserved THEN
                UPDATE public.orders AS orders
                   SET status = 'cancelled'
                 WHERE orders.id = p_order_id;

                INSERT INTO public.order_status_history (order_id, status, note)
                VALUES (
                    p_order_id,
                    'cancelled',
                    'Pedido legado sem estoque disponível; reembolso integral enfileirado.'
                );

                v_refund_status := public.queue_late_payment_refund(p_order_id, v_payment_id);
                RETURN QUERY SELECT v_refund_status;
                RETURN;
            END IF;
        END IF;

        UPDATE public.orders AS orders
           SET status = 'paid',
               mercadopago_payment_id = v_payment_id
         WHERE orders.id = p_order_id;

        INSERT INTO public.order_status_history (order_id, status)
        VALUES (p_order_id, 'paid');
        RETURN QUERY SELECT 'paid'::text;
        RETURN;
    END IF;

    IF p_mp_status NOT IN ('cancelled', 'expired') THEN
        RETURN QUERY SELECT 'ignored'::text;
        RETURN;
    END IF;

    IF v_order_status <> 'pending_payment' THEN
        RETURN QUERY SELECT 'already_finalized'::text;
        RETURN;
    END IF;

    FOR v_reservation IN
        SELECT reservations.product_id, reservations.quantity
          FROM public.order_stock_reservations AS reservations
         WHERE reservations.order_id = p_order_id
           AND reservations.status = 'reserved'
         ORDER BY reservations.product_id
         FOR UPDATE
    LOOP
        UPDATE public.product AS product
           SET stock = product.stock + v_reservation.quantity
         WHERE product.id = v_reservation.product_id;
    END LOOP;

    UPDATE public.order_stock_reservations AS reservations
       SET status = 'released'
     WHERE reservations.order_id = p_order_id
       AND reservations.status = 'reserved';

    UPDATE public.orders AS orders
       SET status = 'cancelled'
     WHERE orders.id = p_order_id;

    INSERT INTO public.order_status_history (order_id, status)
    VALUES (p_order_id, 'cancelled');

    RETURN QUERY SELECT 'cancelled'::text;
END;
$function$;

REVOKE ALL ON FUNCTION public.finalize_order_stock_atomic(uuid, text, text)
    FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.finalize_order_stock_atomic(uuid, text, text)
    TO service_role;
