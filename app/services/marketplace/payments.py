"""
app/services/marketplace/payments.py -- Checkout via Mercado Pago.

Dois pontos de seguranca criticos neste arquivo:

1. IDEMPOTENCIA no checkout (evita cobranca duplicada)
   Se o app do usuario perder a resposta de rede e reenviar o POST
   /checkout (retry automatico, dedo no botao duas vezes, etc.), o backend
   nao pode criar dois pedidos/duas preferencias de pagamento. Isso e
   resolvido em client.py com uma chave de idempotencia por usuario+carrinho
   armazenada em `idempotency_keys` (ver db/schema_additions.sql).

2. VALIDACAO DE ASSINATURA DO WEBHOOK (evita pagamento falso)
   Qualquer um pode fazer um POST para o endpoint de webhook fingindo ser o
   Mercado Pago dizendo "pagamento aprovado". Sem validar a assinatura
   `x-signature`, um atacante poderia liberar pedidos sem pagar. Por isso
   `verify_webhook_signature` e chamada ANTES de qualquer efeito colateral
   (ver routes/marketplace.py) -- se a assinatura nao bate, a requisicao e
   rejeitada com 401 e nada no pedido muda.
"""

from __future__ import annotations

import hashlib
import hmac

import mercadopago
from fastapi import HTTPException, status

from app.config import settings

_sdk = mercadopago.SDK(settings.mp_access_token) if settings.mp_access_token else None


def create_checkout_preference(
    *,
    order_id: str,
    items: list[dict],
    shipping_price: float,
    payer_email: str,
    notification_url: str,
) -> dict:
    """
    items: [{"title": str, "quantity": int, "unit_price": float}, ...]
    Retorna o dict de preferencia do Mercado Pago (contem "id" e "init_point").
    """
    if _sdk is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Pagamento indisponivel no momento.",
        )

    preference_items = list(items)
    if shipping_price > 0:
        preference_items.append(
            {"title": "Frete", "quantity": 1, "unit_price": round(shipping_price, 2)}
        )

    preference_data = {
        "items": preference_items,
        "payer": {"email": payer_email},
        "external_reference": order_id,  # amarra a preferencia ao pedido interno
        "notification_url": notification_url,
        "auto_return": "approved",
    }

    request_options = mercadopago.config.RequestOptions()
    # Idempotency-key do lado do Mercado Pago tambem, alem da nossa propria
    # (ver docstring do modulo) -- defesa em profundidade contra retry duplo.
    request_options.custom_headers = {"x-idempotency-key": f"order-{order_id}"}

    result = _sdk.preference().create(preference_data, request_options)
    if result.get("status") not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel iniciar o pagamento.",
        )
    return result["response"]


def verify_webhook_signature(
    *, x_signature: str | None, x_request_id: str | None, data_id: str | None
) -> bool:
    """
    Valida o header `x-signature` do webhook do Mercado Pago.

    Formato do header: "ts=<timestamp>,v1=<hmac_sha256_hex>"
    Manifest assinado pelo Mercado Pago:
        "id:{data_id};request-id:{x_request_id};ts:{ts};"

    Retorna False (nunca lanca excecao) para que o chamador decida o que
    responder -- ver routes/marketplace.py, que responde 401 sem revelar
    detalhes do motivo da falha.
    """
    if not settings.mp_webhook_secret or not x_signature or not data_id:
        return False

    parts = dict(part.split("=", 1) for part in x_signature.split(",") if "=" in part)
    ts = parts.get("ts")
    received_hash = parts.get("v1")
    if not ts or not received_hash:
        return False

    manifest = f"id:{data_id};"
    if x_request_id:
        manifest += f"request-id:{x_request_id};"
    manifest += f"ts:{ts};"

    computed_hash = hmac.new(
        settings.mp_webhook_secret.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    # comparacao em tempo constante -- evita timing attack na validacao do HMAC
    return hmac.compare_digest(computed_hash, received_hash)


def get_payment_status(payment_id: str) -> dict:
    if _sdk is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Pagamento indisponivel.")
    result = _sdk.payment().get(payment_id)
    if result.get("status") != 200:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Nao foi possivel consultar o pagamento.")
    return result["response"]
