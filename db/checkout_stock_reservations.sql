-- Run after orders, orders_items, order_status_history, and product exist.
CREATE EXTENSION IF NOT EXISTS pg_cron;

CREATE TABLE IF NOT EXISTS public.order_stock_reservations (
    order_id uuid NOT NULL REFERENCES public.orders(id),
    product_id uuid NOT NULL REFERENCES public.product(id),
    quantity integer NOT NULL CHECK (quantity > 0),
    status text NOT NULL DEFAULT 'reserved'
        CHECK (status IN ('reserved', 'committed', 'released')),
    expires_at timestamptz NOT NULL DEFAULT (now() + interval '30 minutes'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (order_id, product_id)
);

CREATE INDEX IF NOT EXISTS order_stock_reservations_expiration_idx
    ON public.order_stock_reservations (expires_at, order_id)
    WHERE status = 'reserved';

ALTER TABLE public.order_stock_reservations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.order_stock_reservations
    FROM PUBLIC, anon, authenticated, service_role;
GRANT ALL ON TABLE public.order_stock_reservations TO service_role;

CREATE TABLE IF NOT EXISTS public.stock_reservation_migration (
    singleton boolean PRIMARY KEY DEFAULT TRUE CHECK (singleton),
    applied_at timestamptz NOT NULL
);

ALTER TABLE public.stock_reservation_migration ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.stock_reservation_migration
    FROM PUBLIC, anon, authenticated, service_role;
GRANT ALL ON TABLE public.stock_reservation_migration TO service_role;

CREATE TABLE IF NOT EXISTS public.late_payment_refunds (
    payment_id text PRIMARY KEY,
    order_id uuid NOT NULL REFERENCES public.orders(id),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'completed', 'manual_review')),
    attempt_count integer NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    next_attempt_at timestamptz NOT NULL DEFAULT now(),
    lease_until timestamptz,
    refund_id text,
    last_error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);

CREATE INDEX IF NOT EXISTS late_payment_refunds_pending_idx
    ON public.late_payment_refunds (next_attempt_at, created_at)
    WHERE status IN ('pending', 'processing');

ALTER TABLE public.late_payment_refunds ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.late_payment_refunds
    FROM PUBLIC, anon, authenticated, service_role;
GRANT ALL ON TABLE public.late_payment_refunds TO service_role;

CREATE OR REPLACE FUNCTION public.expire_order_stock_reservations()
RETURNS integer
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_order record;
    v_reservation record;
    v_expired_count integer := 0;
BEGIN
    FOR v_order IN
        SELECT orders.id
          FROM public.orders AS orders
         WHERE orders.status = 'pending_payment'
           AND EXISTS (
               SELECT 1
                 FROM public.order_stock_reservations AS reservations
                WHERE reservations.order_id = orders.id
                  AND reservations.status = 'reserved'
                  AND reservations.expires_at <= now()
           )
         ORDER BY orders.id
         FOR UPDATE OF orders SKIP LOCKED
    LOOP
        FOR v_reservation IN
            SELECT reservations.product_id, reservations.quantity
              FROM public.order_stock_reservations AS reservations
             WHERE reservations.order_id = v_order.id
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
         WHERE reservations.order_id = v_order.id
           AND reservations.status = 'reserved';

        UPDATE public.orders AS orders
           SET status = 'cancelled'
         WHERE orders.id = v_order.id;

        INSERT INTO public.order_status_history (order_id, status, note)
        VALUES (v_order.id, 'cancelled', 'Reserva de estoque expirada.');

        v_expired_count := v_expired_count + 1;
    END LOOP;

    RETURN v_expired_count;
END;
$function$;

CREATE OR REPLACE FUNCTION public.reserve_order_stock_atomic(p_order_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_order_status text;
    v_item record;
    v_item_count integer := 0;
BEGIN
    IF p_order_id IS NULL THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'invalid_order_id';
    END IF;

    SELECT orders.status
      INTO v_order_status
      FROM public.orders AS orders
     WHERE orders.id = p_order_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'order_unavailable';
    END IF;

    IF v_order_status <> 'pending_payment' THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'order_not_pending_payment';
    END IF;

    IF EXISTS (
        SELECT 1
          FROM public.order_stock_reservations AS reservations
         WHERE reservations.order_id = p_order_id
           AND reservations.status <> 'reserved'
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'order_stock_already_finalized';
    END IF;

    IF EXISTS (
        SELECT 1
          FROM public.order_stock_reservations AS reservations
         WHERE reservations.order_id = p_order_id
           AND reservations.status = 'reserved'
    ) THEN
        RETURN;
    END IF;

    IF EXISTS (
        SELECT 1
          FROM public.orders_items AS items
         WHERE items.order_id = p_order_id
           AND items.product_id IS NULL
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'order_item_product_missing';
    END IF;

    FOR v_item IN
        SELECT items.product_id, sum(items.quantity)::integer AS quantity
          FROM public.orders_items AS items
         WHERE items.order_id = p_order_id
         GROUP BY items.product_id
         ORDER BY items.product_id
    LOOP
        v_item_count := v_item_count + 1;

        UPDATE public.product AS product
           SET stock = product.stock - v_item.quantity
         WHERE product.id = v_item.product_id
           AND product.active IS TRUE
           AND product.stock >= v_item.quantity;

        IF NOT FOUND THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P0001',
                MESSAGE = 'insufficient_stock';
        END IF;

        INSERT INTO public.order_stock_reservations (
            order_id, product_id, quantity
        )
        VALUES (p_order_id, v_item.product_id, v_item.quantity);
    END LOOP;

    IF v_item_count = 0 THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'order_items_unavailable';
    END IF;
END;
$function$;

CREATE OR REPLACE FUNCTION public.queue_late_payment_refund(
    p_order_id uuid,
    p_payment_id text
)
RETURNS text
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_status text;
    v_order_id uuid;
BEGIN
    IF p_order_id IS NULL OR NULLIF(btrim(p_payment_id), '') IS NULL THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'invalid_refund_intent';
    END IF;

    INSERT INTO public.late_payment_refunds (payment_id, order_id)
    VALUES (p_payment_id, p_order_id)
    ON CONFLICT (payment_id) DO NOTHING;

    SELECT refunds.status, refunds.order_id
      INTO v_status, v_order_id
      FROM public.late_payment_refunds AS refunds
     WHERE refunds.payment_id = p_payment_id;

    IF v_order_id <> p_order_id THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'refund_payment_order_mismatch';
    END IF;

    IF v_status = 'completed' THEN
        RETURN 'refund_completed';
    END IF;

    IF v_status = 'manual_review' THEN
        RETURN 'refund_manual_review';
    END IF;

    RETURN 'refund_queued';
END;
$function$;

DROP FUNCTION IF EXISTS public.finalize_order_stock_atomic(uuid, text);
DROP FUNCTION IF EXISTS public.finalize_order_stock_atomic(uuid, text, text);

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
    v_migration_applied_at timestamptz;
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

    SELECT orders.status, orders.created_at
      INTO v_order_status, v_order_created_at
      FROM public.orders AS orders
     WHERE orders.id = p_order_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'order_unavailable';
    END IF;

    IF p_mp_status = 'approved' THEN
        IF v_order_status = 'paid' THEN
            RETURN QUERY SELECT 'already_paid'::text;
            RETURN;
        END IF;

        IF v_order_status = 'cancelled' THEN
            v_refund_status := public.queue_late_payment_refund(p_order_id, p_payment_id);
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
               AND reservations.expires_at <= now();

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

                v_refund_status := public.queue_late_payment_refund(p_order_id, p_payment_id);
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
                  FULL OUTER JOIN public.order_stock_reservations AS reservations
                    ON reservations.order_id = p_order_id
                   AND reservations.product_id = items.product_id
                   AND reservations.status = 'reserved'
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

                v_refund_status := public.queue_late_payment_refund(p_order_id, p_payment_id);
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

                v_refund_status := public.queue_late_payment_refund(p_order_id, p_payment_id);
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
                            ERRCODE = 'P0001',
                            MESSAGE = 'legacy_order_item_product_missing';
                    END IF;

                    UPDATE public.product AS product
                       SET stock = product.stock - v_item.quantity
                     WHERE product.id = v_item.product_id
                       AND product.active IS TRUE
                       AND product.stock >= v_item.quantity;

                    IF NOT FOUND THEN
                        RAISE EXCEPTION USING
                            ERRCODE = 'P0001',
                            MESSAGE = 'insufficient_stock';
                    END IF;

                    INSERT INTO public.order_stock_reservations (
                        order_id, product_id, quantity, status
                    )
                    VALUES (p_order_id, v_item.product_id, v_item.quantity, 'committed');
                END LOOP;

                IF v_item_count = 0 THEN
                    RAISE EXCEPTION USING
                        ERRCODE = 'P0001',
                        MESSAGE = 'legacy_order_items_missing';
                END IF;
            EXCEPTION
                WHEN SQLSTATE 'P0001' THEN
                    v_legacy_stock_reserved := FALSE;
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

                v_refund_status := public.queue_late_payment_refund(p_order_id, p_payment_id);
                RETURN QUERY SELECT v_refund_status;
                RETURN;
            END IF;
        END IF;

        UPDATE public.orders AS orders
           SET status = 'paid'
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

CREATE OR REPLACE FUNCTION public.claim_late_payment_refunds(p_limit integer DEFAULT 10)
RETURNS TABLE (payment_id text, order_id uuid, attempt_count integer)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
BEGIN
    IF p_limit IS NULL OR p_limit < 1 OR p_limit > 100 THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'invalid_refund_batch_size';
    END IF;

    RETURN QUERY
    WITH candidates AS (
        SELECT refunds.payment_id
          FROM public.late_payment_refunds AS refunds
         WHERE (refunds.status = 'pending' AND refunds.next_attempt_at <= now())
            OR (refunds.status = 'processing' AND refunds.lease_until <= now())
         ORDER BY refunds.next_attempt_at, refunds.created_at
         LIMIT p_limit
         FOR UPDATE SKIP LOCKED
    ),
    claimed AS (
        UPDATE public.late_payment_refunds AS refunds
           SET status = 'processing',
               attempt_count = refunds.attempt_count + 1,
               lease_until = now() + interval '5 minutes',
               updated_at = now()
          FROM candidates
         WHERE refunds.payment_id = candidates.payment_id
        RETURNING refunds.payment_id, refunds.order_id, refunds.attempt_count
    )
    SELECT claimed.payment_id, claimed.order_id, claimed.attempt_count
      FROM claimed;
END;
$function$;

CREATE OR REPLACE FUNCTION public.complete_late_payment_refund(
    p_payment_id text,
    p_refund_id text
)
RETURNS void
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
BEGIN
    UPDATE public.late_payment_refunds AS refunds
       SET status = 'completed',
           refund_id = p_refund_id,
           lease_until = NULL,
           last_error = NULL,
           updated_at = now(),
           completed_at = now()
     WHERE refunds.payment_id = p_payment_id
       AND refunds.status <> 'completed';

    IF NOT FOUND AND NOT EXISTS (
        SELECT 1
          FROM public.late_payment_refunds AS refunds
         WHERE refunds.payment_id = p_payment_id
           AND refunds.status = 'completed'
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'refund_intent_unavailable';
    END IF;
END;
$function$;

CREATE OR REPLACE FUNCTION public.retry_late_payment_refund(
    p_payment_id text,
    p_error text
)
RETURNS text
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_status text;
BEGIN
    UPDATE public.late_payment_refunds AS refunds
       SET status = CASE
               WHEN refunds.attempt_count >= 10 THEN 'manual_review'
               ELSE 'pending'
           END,
           next_attempt_at = now() + make_interval(
               secs => LEAST(
                   3600,
                   15 * power(2, LEAST(refunds.attempt_count - 1, 8))::integer
               )
           ),
           lease_until = NULL,
           last_error = left(COALESCE(p_error, 'Unknown refund error'), 1000),
           updated_at = now()
     WHERE refunds.payment_id = p_payment_id
       AND refunds.status = 'processing'
    RETURNING refunds.status INTO v_status;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'refund_intent_unavailable';
    END IF;

    RETURN v_status;
END;
$function$;

REVOKE ALL ON FUNCTION public.expire_order_stock_reservations()
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.reserve_order_stock_atomic(uuid)
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.queue_late_payment_refund(uuid, text)
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.finalize_order_stock_atomic(uuid, text, text)
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.claim_late_payment_refunds(integer)
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.complete_late_payment_refund(text, text)
    FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON FUNCTION public.retry_late_payment_refund(text, text)
    FROM PUBLIC, anon, authenticated, service_role;

GRANT EXECUTE ON FUNCTION public.expire_order_stock_reservations()
    TO service_role;
GRANT EXECUTE ON FUNCTION public.reserve_order_stock_atomic(uuid)
    TO service_role;
GRANT EXECUTE ON FUNCTION public.queue_late_payment_refund(uuid, text)
    TO service_role;
GRANT EXECUTE ON FUNCTION public.finalize_order_stock_atomic(uuid, text, text)
    TO service_role;
GRANT EXECUTE ON FUNCTION public.claim_late_payment_refunds(integer)
    TO service_role;
GRANT EXECUTE ON FUNCTION public.complete_late_payment_refund(text, text)
    TO service_role;
GRANT EXECUTE ON FUNCTION public.retry_late_payment_refund(text, text)
    TO service_role;

-- This cutoff distinguishes genuinely legacy orders from new orders that
-- accidentally reached payment without a successful stock reservation.
INSERT INTO public.stock_reservation_migration (singleton, applied_at)
VALUES (TRUE, clock_timestamp())
ON CONFLICT (singleton) DO NOTHING;

DO $schedule$
BEGIN
    EXECUTE $sql$
        SELECT cron.unschedule(jobid)
          FROM cron.job
         WHERE jobname = 'atq-expire-order-stock-reservations'
    $sql$;
    EXECUTE $sql$
        SELECT cron.schedule(
            'atq-expire-order-stock-reservations',
            '* * * * *',
            'SELECT public.expire_order_stock_reservations()'
        )
    $sql$;
END;
$schedule$;

NOTIFY pgrst, 'reload schema';
