"""
app/services/marketplace/shipping.py -- Calculo de frete.

Por que Melhor Envio em vez do webservice classico dos Correios:
    O webservice SOAP antigo dos Correios (ws.correios.com.br) esta
    descontinuado/pago para uso comercial e e notoriamente instavel. O
    Melhor Envio e a integracao padrao do mercado brasileiro hoje: agrega
    Correios + transportadoras privadas em uma unica API REST, cotacao e
    gratuita, e o retorno ja vem em JSON (sem parsing de XML).

    ViaCEP entra apenas para validar/enriquecer o CEP (endereco legivel
    para confirmar com o usuario) antes de gastar uma chamada no Melhor
    Envio -- e gratuito, sem autenticacao, e praticamente nao falha.
"""

from __future__ import annotations

import httpx
from fastapi import HTTPException, status

from app.config import settings
from app.schemas.marketplace import ShippingOption

VIACEP_URL = "https://viacep.com.br/ws/{cep}/json/"

_MELHOR_ENVIO_BASE = (
    "https://sandbox.melhorenvio.com.br" if settings.melhor_envio_sandbox else "https://melhorenvio.com.br"
)
_CALCULATE_URL = f"{_MELHOR_ENVIO_BASE}/api/v2/me/shipment/calculate"

# CEP de origem da loja/estoque -- ajuste para o CEP real do remetente.
ORIGIN_CEP = "01310-100"
UNPROCESSABLE_STATUS = int(
    getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", status.HTTP_422_UNPROCESSABLE_ENTITY)
)


async def lookup_cep_address(cep: str) -> str | None:
    """Retorna um resumo de endereco ('Rua X, Bairro Y - Cidade/UF') ou None."""
    async with httpx.AsyncClient(timeout=5.0) as http:
        try:
            response = await http.get(VIACEP_URL.format(cep=cep))
            response.raise_for_status()
        except httpx.HTTPError:
            return None

    data = response.json()
    if data.get("erro"):
        raise HTTPException(status_code=UNPROCESSABLE_STATUS, detail="CEP nao encontrado.")

    parts = [p for p in (data.get("logradouro"), data.get("bairro")) if p]
    city_state = f"{data.get('localidade', '')}/{data.get('uf', '')}"
    summary = ", ".join(parts)
    return f"{summary} - {city_state}" if summary else city_state


async def quote_shipping(destination_cep: str, cart_items: list[dict]) -> list[ShippingOption]:
    """
    cart_items: lista de dicts com weight_kg/height_cm/width_cm/length_cm/
    price/quantity de cada produto no carrinho (client.py monta isso a
    partir do banco -- nunca a partir de valores enviados pelo cliente).
    """
    if not settings.melhor_envio_token:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Calculo de frete indisponivel no momento.",
        )

    payload = {
        "from": {"postal_code": ORIGIN_CEP},
        "to": {"postal_code": destination_cep},
        "products": [
            {
                "id": str(item["product_id"]),
                "width": float(item["width_cm"]),
                "height": float(item["height_cm"]),
                "length": float(item["length_cm"]),
                "weight": float(item["weight_kg"]),
                "insurance_value": float(item["price"]),
                "quantity": item["quantity"],
            }
            for item in cart_items
        ],
        "options": {"receipt": False, "own_hand": False},
    }
    headers = {
        "Authorization": f"Bearer {settings.melhor_envio_token}",
        "User-Agent": f"Alcateia Marketplace ({settings.support_email})",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=10.0) as http:
        try:
            response = await http.post(_CALCULATE_URL, json=payload, headers=headers)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Nao foi possivel calcular o frete no momento.",
            ) from exc
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="O calculo de frete demorou demais.",
            ) from exc

    quotes = response.json()
    options: list[ShippingOption] = []
    for quote in quotes:
        # Cotacoes com erro (ex.: transportadora nao atende a rota) vem com
        # a chave "error" preenchida -- ignoramos essas silenciosamente.
        if quote.get("error"):
            continue
        price = quote.get("custom_price") or quote.get("price")
        delivery_time = quote.get("custom_delivery_time") or quote.get("delivery_time")
        if price is None or delivery_time is None:
            continue
        options.append(
            ShippingOption(
                service_name=quote.get("name", "Frete"),
                carrier=(quote.get("company") or {}).get("name", ""),
                price=price,
                delivery_days=int(delivery_time),
            )
        )

    return options
