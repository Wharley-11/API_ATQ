-- Apply after checkout_stock_reservations.sql and mercadopago_orders_checkout.sql.
-- Serialize provider submissions and require a live, complete stock reservation.

ALTER TABLE public.checkout_attempts
    ADD COLUMN IF NOT EXISTS provider_lease_until timestamptz;

CREATE OR REPLACE FUNCTION public.claim_checkout_provider_attempt(
    p_user_id uuid,
    p_idempotency_key text,
    p_order_id uuid
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_order_user_id uuid;
    v_order_status text;
BEGIN
    IF p_user_id IS NULL
       OR p_idempotency_key IS NULL
       OR p_order_id IS NULL THEN
        RETURN FALSE;
    END IF;

    SELECT orders.user_id, orders.status
      INTO v_order_user_id, v_order_status
      FROM public.orders AS orders
     WHERE orders.id = p_order_id
     FOR UPDATE;

    IF NOT FOUND
       OR v_order_user_id <> p_user_id
       OR v_order_status <> 'pending_payment' THEN
        RETURN FALSE;
    END IF;

    PERFORM 1
      FROM public.order_stock_reservations AS reservations
     WHERE reservations.order_id = p_order_id
     ORDER BY reservations.product_id
     FOR UPDATE;

    IF NOT EXISTS (
        SELECT 1
          FROM public.order_stock_reservations AS reservations
         WHERE reservations.order_id = p_order_id
           AND reservations.status = 'reserved'
           AND reservations.expires_at > clock_timestamp() + interval '2 minutes'
    ) THEN
        RETURN FALSE;
    END IF;

    IF EXISTS (
        WITH order_items AS (
            SELECT items.product_id, sum(items.quantity)::bigint AS quantity
              FROM public.orders_items AS items
             WHERE items.order_id = p_order_id
             GROUP BY items.product_id
        ),
        active_reservations AS (
            SELECT reservations.product_id,
                   sum(reservations.quantity)::bigint AS quantity
              FROM public.order_stock_reservations AS reservations
             WHERE reservations.order_id = p_order_id
               AND reservations.status = 'reserved'
               AND reservations.expires_at > clock_timestamp() + interval '2 minutes'
             GROUP BY reservations.product_id
        )
        SELECT 1
          FROM order_items
          FULL OUTER JOIN active_reservations USING (product_id)
         WHERE order_items.quantity IS DISTINCT FROM active_reservations.quantity
    ) THEN
        RETURN FALSE;
    END IF;

    UPDATE public.checkout_attempts AS attempts
       SET provider_lease_until = clock_timestamp() + interval '2 minutes',
           updated_at = clock_timestamp()
     WHERE attempts.user_id = p_user_id
       AND attempts.idempotency_key = p_idempotency_key
       AND attempts.order_id = p_order_id
       AND attempts.status = 'processing'
       AND attempts.provider_payload IS NOT NULL
       AND (
           attempts.provider_lease_until IS NULL
           OR attempts.provider_lease_until <= clock_timestamp()
       );

    RETURN FOUND;
END;
$function$;

REVOKE ALL ON FUNCTION public.claim_checkout_provider_attempt(uuid, text, uuid)
    FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.claim_checkout_provider_attempt(uuid, text, uuid)
    TO service_role;
