"""
app/services/marketplace/payments.py -- Mercado Pago Orders API.

Dois pontos de seguranca criticos neste arquivo:

1. IDEMPOTENCIA no checkout (evita cobranca duplicada)
   Se o app do usuario perder a resposta de rede e reenviar o POST
   /checkout (retry automatico, dedo no botao duas vezes, etc.), o backend
   nao pode criar duas orders/pagamentos. Isso e resolvido em client.py com
   uma chave de idempotencia local e outra por pedido no Mercado Pago.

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
import logging
import httpx
import mercadopago
from fastapi import HTTPException, status

from app.config import settings

logger = logging.getLogger("atq_api.payments")

PAYMENT_WEBHOOK_PATH = "/checkout/webhook"

_sdk = mercadopago.SDK(settings.mp_access_token) if settings.mp_access_token else None


def _orders_api_request(
    method: str,
    path: str,
    *,
    idempotency_key: str | None = None,
    payload: dict | None = None,
) -> tuple[int, dict]:
    if not settings.mp_access_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Pagamento indisponivel no momento.",
        )

    headers = {
        "Authorization": f"Bearer {settings.mp_access_token}",
        "Content-Type": "application/json",
    }
    if idempotency_key is not None:
        headers["X-Idempotency-Key"] = idempotency_key

    try:
        with httpx.Client(timeout=20.0) as client:
            response = client.request(
                method,
                f"https://api.mercadopago.com{path}",
                headers=headers,
                json=payload,
            )
    except httpx.RequestError as exc:
        logger.warning("Mercado Pago Orders API request failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel confirmar a resposta do provedor de pagamento.",
        ) from exc

    if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        retry_after = response.headers.get("Retry-After")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Limite temporario do provedor de pagamento. Tente novamente.",
            headers={"Retry-After": retry_after} if retry_after else None,
        )

    try:
        body = response.json()
    except ValueError as exc:
        logger.warning("Mercado Pago Orders API returned invalid JSON: status=%s", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Resposta invalida do provedor de pagamento.",
        ) from exc

    if not isinstance(body, dict):
        logger.warning("Mercado Pago Orders API returned an invalid body: status=%s", response.status_code)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Resposta invalida do provedor de pagamento.",
        )
    return response.status_code, body


def create_mercadopago_order(payload: dict, idempotency_key: str) -> dict:
    response_status, response = _orders_api_request(
        "POST",
        "/v1/orders",
        idempotency_key=idempotency_key,
        payload=payload,
    )
    if response_status != 201:
        logger.warning(
            "Mercado Pago rejected order creation: status=%s error=%s",
            response_status,
            response.get("error"),
        )
        raise HTTPException(
            status_code=(
                status.HTTP_422_UNPROCESSABLE_ENTITY
                if response_status in (400, 402)
                else status.HTTP_429_TOO_MANY_REQUESTS
                if response_status == 429
                else status.HTTP_502_BAD_GATEWAY
            ),
            detail="O Mercado Pago nao aceitou os dados do checkout.",
        )
    return response


def get_mercadopago_order(order_id: str) -> dict:
    response_status, response = _orders_api_request("GET", f"/v1/orders/{order_id}")
    if response_status != 200:
        logger.warning(
            "Mercado Pago order lookup failed: status=%s error=%s",
            response_status,
            response.get("error"),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel consultar o pagamento no provedor.",
        )
    return response


def refund_mercadopago_order(order_id: str) -> dict:
    response_status, response = _orders_api_request(
        "POST",
        f"/v1/orders/{order_id}/refund",
        idempotency_key=f"late-payment-refund-{order_id}",
    )
    if response_status not in (200, 201):
        logger.warning(
            "Mercado Pago order refund failed: status=%s error=%s",
            response_status,
            response.get("error"),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel reembolsar o pagamento tardio.",
        )
    refunds = response.get("transactions", {}).get("refunds", [])
    if not isinstance(refunds, list) or not refunds or not isinstance(refunds[0], dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O provedor nao retornou a identificacao do reembolso.",
        )
    refund_id = refunds[0].get("id")
    if not refund_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O provedor nao retornou a identificacao do reembolso.",
        )
    return {"id": str(refund_id)}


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

    parts = {}
    for part in x_signature.split(","):
        key, separator, value = part.partition("=")
        if separator:
            parts[key.strip()] = value.strip()
    ts = parts.get("ts")
    received_hash = parts.get("v1")
    if not ts or not received_hash:
        return False

    manifest = f"id:{data_id.lower()};"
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


def refund_payment(payment_id: str) -> dict:
    """Cria um reembolso integral usando chave idempotente por pagamento."""
    if _sdk is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Pagamento indisponivel no momento.",
        )

    request_options = getattr(mercadopago, "config").RequestOptions()
    request_options.custom_headers = {
        "x-idempotency-key": f"late-payment-refund-{payment_id}"
    }

    result = _sdk.refund().create(payment_id, request_options=request_options)
    if result.get("status") not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Nao foi possivel reembolsar o pagamento tardio.",
        )

    refund = result.get("response")
    if not isinstance(refund, dict) or not refund.get("id"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O provedor nao retornou a identificacao do reembolso.",
        )
    return refund
