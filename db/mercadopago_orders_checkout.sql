-- Apply after the marketplace tables and `idempotency_keys` exist.
-- Mercado Pago Checkout Transparente Orders API integration.

ALTER TABLE public.orders
    ADD COLUMN IF NOT EXISTS mercadopago_order_id text;

CREATE UNIQUE INDEX IF NOT EXISTS orders_mercadopago_order_id_uidx
    ON public.orders (mercadopago_order_id)
    WHERE mercadopago_order_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.checkout_attempts (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    idempotency_key text NOT NULL
        CHECK (length(idempotency_key) BETWEEN 1 AND 128),
    order_id uuid NOT NULL,
    request_fingerprint text NOT NULL,
    provider_payload jsonb,
    total numeric(12, 2),
    status text NOT NULL DEFAULT 'processing'
        CHECK (status IN ('processing', 'completed', 'failed')),
    response jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, idempotency_key),
    UNIQUE (order_id)
);

ALTER TABLE public.checkout_attempts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.checkout_attempts FROM PUBLIC, anon, authenticated;
GRANT ALL ON TABLE public.checkout_attempts TO service_role;

CREATE INDEX IF NOT EXISTS checkout_attempts_order_id_idx
    ON public.checkout_attempts (order_id);

-- Covers the 30-minute Pix validity and the up-to-40-minute card 3DS challenge.
ALTER TABLE public.order_stock_reservations
    ALTER COLUMN expires_at SET DEFAULT (now() + interval '45 minutes');
