-- The FastAPI route POST /cart/items calls this function through the RPC
-- endpoint /rpc/add_to_cart_atomic. It does not create that HTTP route.
CREATE OR REPLACE FUNCTION public.add_to_cart_atomic(
    p_user_id uuid,
    p_product_id uuid,
    p_qty integer
)
RETURNS TABLE (id uuid)
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = ''
AS $function$
DECLARE
    v_stock integer;
    v_cart_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR p_user_id IS NULL
       OR auth.uid() IS DISTINCT FROM p_user_id THEN
        RAISE EXCEPTION USING
            ERRCODE = '42501',
            MESSAGE = 'cart_user_mismatch';
    END IF;

    IF p_qty IS NULL OR p_qty < 1 THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'invalid_quantity';
    END IF;

    SELECT product.stock
      INTO v_stock
      FROM public.product AS product
     WHERE product.id = p_product_id
       AND product.active IS TRUE;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'product_unavailable';
    END IF;

    -- This is a per-cart usability check, not an inventory reservation.
    -- The checkout RPC performs the authoritative multi-product reservation.
    IF p_qty > v_stock THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'insufficient_stock';
    END IF;

    INSERT INTO public.cart AS cart_row (user_id, product_id, quantity)
    VALUES (p_user_id, p_product_id, p_qty)
    ON CONFLICT (user_id, product_id)
    DO UPDATE
       SET quantity = cart_row.quantity + EXCLUDED.quantity
     WHERE cart_row.quantity + EXCLUDED.quantity <= v_stock
    RETURNING cart_row.id INTO v_cart_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'insufficient_stock';
    END IF;

    RETURN QUERY SELECT v_cart_id;
END;
$function$;

-- CREATE OR REPLACE preserves old grants, so revoke every standard Supabase
-- role before granting only to authenticated users.
REVOKE ALL ON FUNCTION public.add_to_cart_atomic(uuid, uuid, integer)
    FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION public.add_to_cart_atomic(uuid, uuid, integer)
    TO authenticated;

NOTIFY pgrst, 'reload schema';
