"""
app/services/marketplace/client.py -- Regras de negocio do marketplace.

Principios de seguranca aplicados em TODO este arquivo (nao repetidos em
cada funcao):
    - Nenhum preco/total e aceito vindo do cliente. Tudo e recalculado a
      partir do banco (`product.price` no momento da consulta).
    - Toda operacao de escrita em `product`/`orders` verifica posse
      (seller_id / user_id) antes de agir -- nunca confia apenas em o
      usuario estar autenticado.
    - O carrinho nao reserva estoque. No checkout, `reserve_order_stock_atomic`
      debita todos os itens em uma unica transacao; o webhook confirma a reserva
      ou a libera, e reservas expiradas sao estornadas pelo job do banco.

Paginacao por cursor (nao por OFFSET):
    O feed de `/products` original usava `.range(start, end)` (OFFSET).
    OFFSET fica progressivamente mais lento a medida que a pagina aumenta,
    porque o Postgres precisa varrer e descartar todas as linhas anteriores
    antes de chegar na pagina pedida. Cursor (`WHERE (created_at, id) <
    (cursor_created_at, cursor_id) ORDER BY created_at DESC, id DESC LIMIT
    n`) tem custo constante independente da pagina, desde que exista um
    indice composto em (created_at, id) -- ver db/schema_additions.sql.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import asyncio
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from pydantic import ValidationError
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.schemas.marketplace import (
    CartItemOut,
    CartOut,
    CardCheckoutPayment,
    CheckoutRequest,
    CheckoutPaymentStatusOut,
    CheckoutResponse,
    CouponCheckResponse,
    OrderItemOut,
    OrderOut,
    OrderStatusEvent,
    OrderStatusUpdateRequest,
    OrderTrackingOut,
    ProductCreate,
    ProductFeedPage,
    ProductOut,
    ProductUpdate,
    PixCheckoutPayment,
    ReturnRequestCreate,
    ReturnRequestOut,
    SellerOrderOut,
    ShippingQuoteRequest,
    ShippingQuoteResponse,
)
from app.services.marketplace.payments import (
    create_mercadopago_order,
    get_mercadopago_order,
)
from app.services.marketplace.shipping import lookup_cep_address, quote_shipping
from app.services.support.tickets import send_return_ticket_email
from app.utils.cache import CacheStore
from app.utils.security import AuthenticatedUser

PRODUCT_FEED_PAGE_SIZE = 20


def _as_dict(value: Any, *, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Resposta inválida do banco para {field_name}.",
        )
    return value


def _as_list_of_dicts(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    if isinstance(value, dict):
        return [value]
    return []


def _not_found(entity: str = "Recurso") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{entity} nao encontrado.")


def _forbidden() -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Voce nao tem permissao para isso.")


def _cart_rpc_error(exc: APIError, function_name: str) -> HTTPException:
    if exc.code == "P0001" and exc.message == "insufficient_stock":
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Estoque insuficiente.")
    if exc.code == "P0002" and exc.message == "product_unavailable":
        return _not_found("Produto")
    if exc.code == "42501":
        return _forbidden()
    if exc.code == "PGRST202":
        return HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                f"A função {function_name} não está instalada ou foi alterada no Supabase. "
                "Verifique a migração SQL correspondente e atualize o schema cache do PostgREST."
            ),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Não foi possível processar o item do carrinho no banco de dados.",
    )






def _encode_cursor(created_at: str, product_id: str) -> str:
    raw = json.dumps([created_at, product_id]).encode()
    return base64.urlsafe_b64encode(raw).decode()


def _decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        if len(cursor) > 256:
            raise ValueError("cursor too long")
        raw = base64.b64decode(cursor.encode("ascii"), altchars=b"-_", validate=True)
        decoded = json.loads(raw)
        if (
            not isinstance(decoded, list)
            or len(decoded) != 2
            or not isinstance(decoded[0], str)
            or not isinstance(decoded[1], str)
        ):
            raise ValueError("invalid cursor fields")
        created_at, product_id = decoded
        timestamp = datetime.fromisoformat(created_at)
        if timestamp.tzinfo is None:
            raise ValueError("cursor timestamp must include a timezone")
        return timestamp.isoformat(), str(UUID(product_id))
    except (binascii.Error, UnicodeEncodeError, UnicodeDecodeError, json.JSONDecodeError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cursor invalido.") from exc


def _catalog_cache_key(resource: str, parameters: dict[str, object]) -> str:
    canonical = json.dumps(parameters, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    return f"atq:cache:public:catalog:{resource}:{digest}"





async def list_products(
    db: AsyncClient,
    cursor: str | None,
    limit: int = PRODUCT_FEED_PAGE_SIZE,
    cache: CacheStore | None = None,
    cache_ttl: int = 30,
) -> ProductFeedPage:
    cursor_values = _decode_cursor(cursor) if cursor else None
    cache_key = _catalog_cache_key(
        "feed",
        {"scope": "public", "cursor": cursor_values, "limit": limit},
    )
    if cache is not None:
        cached = await cache.get_json(cache_key)
        if cached is not None:
            try:
                return ProductFeedPage.model_validate(cached)
            except ValidationError:
                await cache.invalidate_tag("public:catalog:products")

    query = (
        db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active, created_at")
        .eq("active", True)
        .order("created_at", desc=True)
        .order("id", desc=True)
        .limit(limit + 1)
    )
    if cursor_values:
        created_at, product_id = cursor_values


        query = query.or_(
            f"created_at.lt.{created_at},and(created_at.eq.{created_at},id.lt.{product_id})"
        )

    result = await query.execute()
    rows = _as_list_of_dicts(result.data)

    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = _encode_cursor(str(last["created_at"]), str(last["id"]))

    response = ProductFeedPage(items=[ProductOut(**row) for row in rows], next_cursor=next_cursor)
    if cache is not None:
        await cache.set_json(
            cache_key,
            response.model_dump(mode="json"),
            cache_ttl,
            tags=("public:catalog:products",),
        )
    return response


async def get_product(
    db: AsyncClient,
    product_id: UUID,
    cache: CacheStore | None = None,
    cache_ttl: int = 30,
) -> ProductOut:
    cache_key = _catalog_cache_key("product", {"scope": "public", "product_id": str(product_id)})
    if cache is not None:
        cached = await cache.get_json(cache_key)
        if cached is not None:
            try:
                return ProductOut.model_validate(cached)
            except ValidationError:
                await cache.invalidate_tag("public:catalog:products")

    result = (
        await db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active")
        .eq("id", str(product_id))
        .eq("active", True)
        .maybe_single()
        .execute()
    )
    if result is None or not result.data:
        raise _not_found("Produto")
    payload = _as_dict(result.data, field_name="produto")
    response = ProductOut(**payload)
    if cache is not None:
        await cache.set_json(
            cache_key,
            response.model_dump(mode="json"),
            cache_ttl,
            tags=("public:catalog:products",),
        )
    return response





_CART_SELECT = "id, product_id, quantity, product(name, price, image_url)"


def _row_to_cart_item(row: dict[str, Any]) -> CartItemOut:
    record = _as_dict(row, field_name="item do carrinho")
    product = _as_dict(record.get("product"), field_name="produto do carrinho")
    unit_price = Decimal(str(product["price"]))
    quantity = int(record["quantity"])
    return CartItemOut(
        id=record["id"],
        product_id=record["product_id"],
        product_name=str(product["name"]),
        product_image=product.get("image_url"),
        unit_price=unit_price,
        quantity=quantity,
        subtotal=unit_price * quantity,
    )


async def get_cart(db: AsyncClient, user_id: str) -> CartOut:
    result = await db.table("cart").select(_CART_SELECT).eq("user_id", user_id).execute()
    items = [_row_to_cart_item(row) for row in _as_list_of_dicts(result.data)]
    subtotal = sum((item.subtotal for item in items), Decimal("0"))
    return CartOut(items=items, subtotal=subtotal)


async def add_to_cart(db: AsyncClient, user_id: str, product_id: UUID, quantity: int) -> CartItemOut:
    """
    Usa a funcao Postgres `add_to_cart_atomic` (ver db/add_to_cart_atomic.sql):
    valida a quantidade contra o estoque atual e faz upsert em uma unica
    transacao. O carrinho nao reserva unidades; a reserva autoritativa,
    incluindo todos os itens, acontece atomicamente no checkout.
    """
    try:
        result = await db.rpc(
            "add_to_cart_atomic",
            {"p_user_id": user_id, "p_product_id": str(product_id), "p_qty": quantity},
        ).execute()
    except APIError as exc:
        raise _cart_rpc_error(exc, "add_to_cart_atomic") from exc

    row = result.data[0] if isinstance(result.data, list) else result.data
    row_data = _as_dict(row, field_name="resultado do carrinho")
    row_data = _as_dict(row, field_name="resultado do carrinho")
    cart_row = await db.table("cart").select(_CART_SELECT).eq("id", row_data["id"]).single().execute()
    cart_payload = _as_dict(cart_row.data, field_name="item do carrinho")
    return _row_to_cart_item(cart_payload)

async def get_cart_item(db: AsyncClient, user_id: str, item_id: UUID) -> CartItemOut:
    result = (
        await db.table("cart")
        .select(_CART_SELECT)
        .eq("id", str(item_id))
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )
    if result is None or not result.data:
        raise _not_found("Item do carrinho")
    payload = _as_dict(result.data, field_name="item do carrinho")
    return _row_to_cart_item(payload)


async def update_cart_item(db: AsyncClient, user_id: str, item_id: UUID, quantity: int) -> CartItemOut:
    try:
        result = await db.rpc(
            "update_cart_item_atomic",
            {"p_user_id": user_id, "p_cart_id": str(item_id), "p_qty": quantity},
        ).execute()
    except APIError as exc:
        raise _cart_rpc_error(exc, "update_cart_item_atomic") from exc
    if result is None or not result.data:
        raise _not_found("Item do carrinho")
    return await get_cart_item(db, user_id, item_id)


async def remove_cart_item(db: AsyncClient, user_id: str, item_id: UUID) -> None:
    result = await db.table("cart").delete().eq("id", str(item_id)).eq("user_id", user_id).execute()
    if not result.data:
        raise _not_found("Item do carrinho")





async def quote_cart_shipping(db: AsyncClient, user_id: str, request: ShippingQuoteRequest) -> ShippingQuoteResponse:
    cart = await get_cart(db, user_id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Carrinho vazio.")

    product_ids = [str(item.product_id) for item in cart.items]
    dims_result = (
        await db.table("product")
        .select("id, price, weight_kg, height_cm, width_cm, length_cm")
        .in_("id", product_ids)
        .execute()
    )
    dims_by_id = {str(row["id"]): row for row in _as_list_of_dicts(dims_result.data)}

    cart_items_for_quote = []
    for item in cart.items:
        dims = dims_by_id.get(str(item.product_id))
        if not dims:
            continue
        cart_items_for_quote.append(
            {
                "product_id": item.product_id,
                "price": dims["price"],
                "quantity": item.quantity,
                "weight_kg": dims["weight_kg"],
                "height_cm": dims["height_cm"],
                "width_cm": dims["width_cm"],
                "length_cm": dims["length_cm"],
            }
        )

    address_summary = await lookup_cep_address(request.destination_cep)
    options = await quote_shipping(request.destination_cep, cart_items_for_quote)
    return ShippingQuoteResponse(
        destination_cep=request.destination_cep, address_summary=address_summary, options=options
    )





async def check_coupon(db: AsyncClient, code: str, cart_subtotal: Decimal) -> CouponCheckResponse:
    result = (
        await db.table("coupons")
        .select("code, active, max_uses, used_count, min_order_value, discount_type, discount_value")
        .eq("code", code)
        .maybe_single()
        .execute()
    )
    coupon = _as_dict(result.data, field_name="cupom") if result is not None and result.data is not None else None
    if not coupon or not coupon.get("active"):
        return CouponCheckResponse(code=code, valid=False, message="Cupom nao encontrado.")

    if coupon.get("max_uses") is not None and int(coupon.get("used_count") or 0) >= int(coupon["max_uses"]):
        return CouponCheckResponse(code=code, valid=False, message="Cupom esgotado.")

    min_order_value = coupon.get("min_order_value")
    if min_order_value and cart_subtotal < Decimal(str(min_order_value)):
        return CouponCheckResponse(code=code, valid=False, message=f"Pedido minimo de R$ {min_order_value}.")

    discount_type = coupon.get("discount_type")
    if discount_type not in {"percent", "fixed"}:
        return CouponCheckResponse(code=code, valid=False, message="Cupom invalido.")

    return CouponCheckResponse(
        code=code,
        valid=True,
        discount_type=cast(Literal["percent", "fixed"], discount_type),
        discount_value=Decimal(str(coupon["discount_value"])),
    )


def _apply_discount(subtotal: Decimal, coupon: CouponCheckResponse) -> Decimal:
    if not coupon.valid or coupon.discount_value is None:
        return Decimal("0")
    if coupon.discount_type == "percent":
        return (subtotal * coupon.discount_value / Decimal("100")).quantize(Decimal("0.01"))
    return min(coupon.discount_value, subtotal)


def _provider_payment_data(provider_order: dict[str, Any]) -> dict[str, Any]:
    transactions = provider_order.get("transactions")
    if not isinstance(transactions, dict):
        return {}
    payments = transactions.get("payments")
    if not isinstance(payments, list) or not payments or not isinstance(payments[0], dict):
        return {}
    return payments[0]


def _provider_payments(provider_order: dict[str, Any]) -> list[dict[str, Any]]:
    transactions = provider_order.get("transactions")
    if not isinstance(transactions, dict):
        return []
    payments = transactions.get("payments")
    if not isinstance(payments, list):
        return []
    if any(not isinstance(payment, dict) for payment in payments):
        return []
    return payments


def _validate_provider_amount_and_currency(
    provider_amount: Any,
    provider_currency: Any,
    expected_total: Any,
) -> None:
    try:
        amount = Decimal(str(provider_amount))
        total = Decimal(str(expected_total))
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O valor retornado pelo Mercado Pago nao corresponde ao pedido.",
        ) from exc

    if (
        not amount.is_finite()
        or not total.is_finite()
        or amount != total
        or provider_currency != "BRL"
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O valor ou a moeda retornados pelo Mercado Pago nao correspondem ao pedido.",
        )


def _transaction_security_url(payment: dict[str, Any], method_data: dict[str, Any]) -> str | None:
    security = payment.get("transaction_security")
    if not isinstance(security, dict):
        security = method_data.get("transaction_security")
    if not isinstance(security, dict):
        return None
    url = security.get("url")
    return url if isinstance(url, str) else None


def _checkout_payment_response(
    order_id: UUID,
    total: Decimal,
    requested_method: str,
    provider_order: dict[str, Any],
) -> CheckoutResponse:
    payment = _provider_payment_data(provider_order)
    payment_method = payment.get("payment_method")
    method_data = payment_method if isinstance(payment_method, dict) else {}
    return CheckoutResponse(
        order_id=order_id,
        total=total,
        mercadopago_order_id=str(provider_order["id"]),
        payment_status=str(payment.get("status") or provider_order.get("status") or "processing"),
        payment_status_detail=payment.get("status_detail") or provider_order.get("status_detail"),
        payment_method=str(method_data.get("id") or requested_method),
        transaction_id=str(payment["id"]) if payment.get("id") else None,
        qr_code=method_data.get("qr_code"),
        qr_code_base64=method_data.get("qr_code_base64"),
        ticket_url=method_data.get("ticket_url"),
        transaction_security_url=_transaction_security_url(payment, method_data),
    )


def _payment_status_response(
    order_id: UUID, provider_order: dict[str, Any]
) -> CheckoutPaymentStatusOut:
    payment = _provider_payment_data(provider_order)
    payment_method = payment.get("payment_method")
    method_data = payment_method if isinstance(payment_method, dict) else {}
    return CheckoutPaymentStatusOut(
        order_id=order_id,
        mercadopago_order_id=str(provider_order["id"]),
        payment_status=str(payment.get("status") or provider_order.get("status") or "processing"),
        payment_status_detail=payment.get("status_detail") or provider_order.get("status_detail"),
        payment_method=str(method_data["id"]) if method_data.get("id") else None,
        transaction_id=str(payment["id"]) if payment.get("id") else None,
        qr_code=method_data.get("qr_code"),
        qr_code_base64=method_data.get("qr_code_base64"),
        ticket_url=method_data.get("ticket_url"),
        transaction_security_url=_transaction_security_url(payment, method_data),
    )


def _build_mercadopago_order(
    order_id: str, total: Decimal, request: CheckoutRequest
) -> dict[str, Any]:
    payer: dict[str, Any] = {"email": str(request.payer.email)}
    if request.payer.first_name:
        payer["first_name"] = request.payer.first_name
    if request.payer.last_name:
        payer["last_name"] = request.payer.last_name
    if request.payer.identification:
        payer["identification"] = request.payer.identification.model_dump()
    if request.payer.address:
        payer["address"] = request.payer.address.model_dump(exclude_none=True)

    payment_method: dict[str, Any]
    if isinstance(request.payment, CardCheckoutPayment):
        payment_method = {
            "id": request.payment.payment_method_id,
            "type": request.payment.method,
            "token": request.payment.token,
            "installments": request.payment.installments,
        }
    elif isinstance(request.payment, PixCheckoutPayment):
        payment_method = {"id": "pix", "type": "bank_transfer"}
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Metodo de pagamento invalido.",
        )

    provider_request: dict[str, Any] = {
        "type": "online",
        "processing_mode": "automatic",
        "external_reference": order_id,
        "total_amount": f"{total:.2f}",
        "payer": payer,
        "transactions": {
            "payments": [
                {
                    "amount": f"{total:.2f}",
                    "payment_method": payment_method,
                    **(
                        {"expiration_time": "PT30M"}
                        if isinstance(request.payment, PixCheckoutPayment)
                        else {}
                    ),
                }
            ]
        },
    }
    if request.payer.address:
        provider_request["config"] = {
            "location": {"state_id": f"BR-{request.payer.address.state.upper()}"}
        }
    return provider_request


async def _persist_checkout_attempt(
    admin_db: AsyncClient,
    user_id: str,
    idempotency_key: str,
    *,
    order_id: str,
    fingerprint: str,
    state: Literal["processing", "completed", "failed"],
    response: dict[str, Any] | None = None,
) -> None:
    await (
        admin_db.table("checkout_attempts")
        .update(
            {
                "status": state,
                "response": response,
                "provider_lease_until": None,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        .eq("user_id", user_id)
        .eq("idempotency_key", idempotency_key)
        .eq("order_id", order_id)
        .eq("request_fingerprint", fingerprint)
        .execute()
    )


async def process_mercadopago_order(
    admin_db: AsyncClient,
    provider_order: dict[str, Any],
    cache: CacheStore | None = None,
) -> None:
    provider_order_id = provider_order.get("id")
    external_reference = provider_order.get("external_reference")
    if (
        not isinstance(provider_order_id, str)
        or not provider_order_id.strip()
        or not isinstance(external_reference, str)
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A resposta do Mercado Pago nao identifica a order e o pedido local.",
        )
    try:
        local_order_id = str(UUID(external_reference))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A referencia externa da order do Mercado Pago e invalida.",
        ) from None

    existing = (
        await admin_db.table("orders")
        .select("id, total, mercadopago_order_id")
        .eq("id", local_order_id)
        .maybe_single()
        .execute()
    )
    if existing is None or not existing.data:
        return
    order_row = _as_dict(existing.data, field_name="pedido do checkout")
    _validate_provider_amount_and_currency(
        provider_order.get("total_amount"),
        provider_order.get("currency_id"),
        order_row.get("total"),
    )

    saved_provider_id = order_row.get("mercadopago_order_id")
    if saved_provider_id and saved_provider_id != provider_order_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A order do Mercado Pago nao corresponde ao pedido local.",
        )

    payments = _provider_payments(provider_order)
    payment = payments[0] if payments else {}
    provider_status = provider_order.get("status")
    provider_detail = provider_order.get("status_detail") or payment.get("status_detail")
    payment_id = payment.get("id")

    if provider_status == "processed" and provider_detail == "accredited":
        if (
            len(payments) != 1
            or payment.get("status") != "processed"
            or payment.get("status_detail") != "accredited"
            or not isinstance(payment_id, str)
            or not payment_id.strip()
        ):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="O pagamento aprovado nao tem uma identidade verificavel.",
            )
        _validate_provider_amount_and_currency(
            provider_order.get("total_paid_amount"),
            provider_order.get("currency_id"),
            order_row.get("total"),
        )
        _validate_provider_amount_and_currency(
            payment.get("paid_amount"),
            provider_order.get("currency_id"),
            order_row.get("total"),
        )
        internal_status = "approved"
    elif provider_status == "expired":
        internal_status = "expired"
    elif provider_status in {"cancelled", "canceled", "failed"}:
        internal_status = "cancelled"
    else:
        internal_status = None

    if not saved_provider_id:
        saved = await (
            admin_db.table("orders")
            .update({"mercadopago_order_id": provider_order_id})
            .eq("id", local_order_id)
            .is_("mercadopago_order_id", "null")
            .select("mercadopago_order_id")
            .execute()
        )
        saved_rows = _as_list_of_dicts(getattr(saved, "data", None))
        if not any(row.get("mercadopago_order_id") == provider_order_id for row in saved_rows):
            current = (
                await admin_db.table("orders")
                .select("mercadopago_order_id")
                .eq("id", local_order_id)
                .maybe_single()
                .execute()
            )
            if current is None or not current.data:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="O pedido local nao esta mais disponivel para vincular a order.",
                )
            current_data = _as_dict(current.data, field_name="pedido do checkout")
            if current_data.get("mercadopago_order_id") != provider_order_id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A order do Mercado Pago ja esta vinculada a outro pagamento.",
                )

    if internal_status is not None:
        await process_payment_webhook(
            admin_db,
            local_order_id,
            internal_status,
            payment_id.strip() if isinstance(payment_id, str) else None,
            cache,
        )


async def process_mercadopago_payment(
    admin_db: AsyncClient,
    provider_payment: dict[str, Any],
    cache: CacheStore | None = None,
) -> None:
    payment_id = provider_payment.get("id")
    external_reference = provider_payment.get("external_reference")
    if (
        isinstance(payment_id, bool)
        or not isinstance(payment_id, (str, int))
        or not str(payment_id).strip()
        or not isinstance(external_reference, str)
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A resposta do Mercado Pago nao identifica o pagamento e o pedido local.",
        )
    try:
        local_order_id = str(UUID(external_reference))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A referencia externa do pagamento do Mercado Pago e invalida.",
        ) from None

    existing = (
        await admin_db.table("orders")
        .select("id, total")
        .eq("id", local_order_id)
        .maybe_single()
        .execute()
    )
    if existing is None or not existing.data:
        return
    order_row = _as_dict(existing.data, field_name="pedido do pagamento")
    _validate_provider_amount_and_currency(
        provider_payment.get("transaction_amount"),
        provider_payment.get("currency_id"),
        order_row.get("total"),
    )

    provider_status = provider_payment.get("status")
    if provider_status == "approved":
        internal_status = "approved"
    elif provider_status == "expired":
        internal_status = "expired"
    elif provider_status in {"cancelled", "canceled"}:
        internal_status = "cancelled"
    else:
        return

    await process_payment_webhook(
        admin_db,
        local_order_id,
        internal_status,
        str(payment_id).strip(),
        cache,
    )


async def sync_mercadopago_order(
    admin_db: AsyncClient,
    provider_order_id: str,
    cache: CacheStore | None = None,
    expected_external_reference: str | None = None,
) -> dict[str, Any]:
    provider_order = await asyncio.to_thread(get_mercadopago_order, provider_order_id)
    if str(provider_order.get("id", "")).lower() != provider_order_id.lower():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A order consultada nao corresponde a notificacao.",
        )
    if (
        expected_external_reference is not None
        and provider_order.get("external_reference") != expected_external_reference
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A order consultada nao corresponde ao pedido local.",
        )
    await process_mercadopago_order(admin_db, provider_order, cache)
    return provider_order


async def _complete_mercadopago_checkout(
    admin_db: AsyncClient,
    user: AuthenticatedUser,
    order_id: str,
    total: Decimal,
    idempotency_key: str,
    fingerprint: str,
    method: str,
    provider_order: dict[str, Any],
    cache: CacheStore | None,
) -> CheckoutResponse:
    provider_order_id = provider_order.get("id")
    if not isinstance(provider_order_id, str) or not provider_order_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Resposta incerta do provedor. Reenvie a mesma requisicao "
                "com a mesma chave de idempotencia."
            ),
        )
    if provider_order.get("external_reference") != order_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="A order retornada pelo provedor nao corresponde ao pedido local.",
        )

    await process_mercadopago_order(admin_db, provider_order, cache)
    response = _checkout_payment_response(
        UUID(order_id), total, method, provider_order
    )
    if response.payment_status not in {"failed", "cancelled", "expired"}:
        await admin_db.table("cart").delete().eq("user_id", user.id).execute()

    await _persist_checkout_attempt(
        admin_db,
        user.id,
        idempotency_key,
        order_id=order_id,
        fingerprint=fingerprint,
        state="completed",
        response=response.model_dump(mode="json"),
    )
    if cache is not None:
        await cache.invalidate_tag("public:catalog:products")
    return response


async def _retry_uncertain_checkout(
    admin_db: AsyncClient,
    db: AsyncClient,
    user: AuthenticatedUser,
    order_id: str,
    total: Decimal,
    idempotency_key: str,
    fingerprint: str,
    method: str,
    provider_payload: dict[str, Any],
    cache: CacheStore | None,
) -> CheckoutResponse:
    await _claim_checkout_provider_attempt(
        admin_db,
        user.id,
        idempotency_key,
        order_id,
    )
    try:
        provider_order = await asyncio.to_thread(
            create_mercadopago_order, provider_payload, f"checkout-{order_id}"
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY:
            await admin_db.rpc(
                "finalize_order_stock_atomic",
                {"p_order_id": order_id, "p_mp_status": "cancelled", "p_payment_id": None},
            ).execute()
            await _persist_checkout_attempt(
                admin_db, user.id, idempotency_key, order_id=order_id,
                fingerprint=fingerprint, state="failed",
            )
            if cache is not None:
                await cache.invalidate_tag("public:catalog:products")
        raise
    return await _complete_mercadopago_checkout(
        admin_db, user, order_id, total, idempotency_key,
        fingerprint, method, provider_order, cache,
    )


async def _claim_checkout_provider_attempt(
    admin_db: AsyncClient,
    user_id: str,
    idempotency_key: str,
    order_id: str,
) -> None:
    result = await admin_db.rpc(
        "claim_checkout_provider_attempt",
        {
            "p_user_id": user_id,
            "p_idempotency_key": idempotency_key,
            "p_order_id": order_id,
        },
    ).execute()
    claimed = getattr(result, "data", None)
    if not isinstance(claimed, bool):
        raise RuntimeError("Checkout provider claim RPC returned an invalid result.")
    if not claimed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "O pedido ainda nao possui uma reserva de estoque valida ou "
                "ja esta sendo enviado ao provedor. Tente novamente em instantes."
            ),
        )





async def checkout(
    db: AsyncClient,
    user: AuthenticatedUser,
    request: CheckoutRequest,
    idempotency_key: str,
    admin_db: AsyncClient,
    cache: CacheStore | None = None,
) -> CheckoutResponse:
    fingerprint = hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest()
    attempt = (
        await admin_db.table("checkout_attempts")
        .select("order_id, request_fingerprint, status, response, provider_payload, total")
        .eq("user_id", user.id)
        .eq("idempotency_key", idempotency_key)
        .maybe_single()
        .execute()
    )
    if attempt is not None and attempt.data:
        attempt_row = _as_dict(attempt.data, field_name="tentativa idempotente")
        if attempt_row["request_fingerprint"] != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A chave de idempotencia ja foi usada com outros dados.",
            )
        if attempt_row["status"] == "completed" and isinstance(attempt_row.get("response"), dict):
            return CheckoutResponse(**attempt_row["response"])
        if (
            attempt_row["status"] == "processing"
            and isinstance(attempt_row.get("provider_payload"), dict)
            and attempt_row.get("total") is not None
        ):
            order_id = str(attempt_row["order_id"])
            total = Decimal(str(attempt_row["total"]))
            provider_payload = attempt_row["provider_payload"]
            return await _retry_uncertain_checkout(
                admin_db,
                db,
                user,
                order_id,
                total,
                idempotency_key,
                fingerprint,
                request.payment.method,
                provider_payload,
                cache,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este checkout ja esta em processamento ou falhou. Consulte o pedido antes de tentar novamente.",
        )

    order_id = str(uuid4())
    try:
        await admin_db.table("checkout_attempts").insert(
            {
                "user_id": user.id,
                "idempotency_key": idempotency_key,
                "order_id": order_id,
                "request_fingerprint": fingerprint,
                "status": "processing",
            }
        ).execute()
    except APIError as exc:
        if exc.code not in {"23505", "409"}:
            raise
        existing_attempt = (
            await admin_db.table("checkout_attempts")
            .select("order_id, request_fingerprint, status, response, provider_payload, total")
            .eq("user_id", user.id)
            .eq("idempotency_key", idempotency_key)
            .maybe_single()
            .execute()
        )
        if existing_attempt is None or not existing_attempt.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este checkout ja esta sendo iniciado. Tente consultar o pedido em instantes.",
            ) from exc
        row = _as_dict(existing_attempt.data, field_name="tentativa idempotente")
        if row.get("request_fingerprint") != fingerprint:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A chave de idempotencia ja foi usada com outros dados.",
            ) from exc
        if row.get("status") == "completed" and isinstance(row.get("response"), dict):
            return CheckoutResponse(**row["response"])
        if (
            row.get("status") == "processing"
            and isinstance(row.get("provider_payload"), dict)
            and row.get("total") is not None
        ):
            return await _retry_uncertain_checkout(
                admin_db,
                db,
                user,
                str(row["order_id"]),
                Decimal(str(row["total"])),
                idempotency_key,
                fingerprint,
                request.payment.method,
                row["provider_payload"],
                cache,
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este checkout ja esta em processamento. Consulte o pedido antes de tentar novamente.",
        ) from exc

    order_created = False
    reservation_started = False
    try:
        cart = await get_cart(db, user.id)
        if not cart.items:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Carrinho vazio.")

        shipping_quote = await quote_cart_shipping(
            db, user.id, ShippingQuoteRequest(destination_cep=request.destination_cep)
        )
        chosen = next((o for o in shipping_quote.options if o.service_name == request.shipping_service), None)
        if not chosen:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Opcao de frete invalida.")

        discount = Decimal("0")
        if request.coupon_code:
            coupon = await check_coupon(db, request.coupon_code, cart.subtotal)
            if not coupon.valid:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=coupon.message or "Cupom invalido.")
            discount = _apply_discount(cart.subtotal, coupon)

        total = cart.subtotal - discount + chosen.price
        provider_payload = _build_mercadopago_order(order_id, total, request)
        await (
            admin_db.table("checkout_attempts")
            .update(
                {
                    "provider_payload": provider_payload,
                    "total": str(total),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
            )
            .eq("user_id", user.id)
            .eq("idempotency_key", idempotency_key)
            .eq("order_id", order_id)
            .execute()
        )

        order_row = {
            "id": order_id,
            "user_id": user.id,
            "status": "pending_payment",
            "subtotal": str(cart.subtotal),
            "discount": str(discount),
            "shipping_price": str(chosen.price),
            "total": str(total),
            "destination_cep": request.destination_cep,
            "coupon_code": request.coupon_code,
        }
        await admin_db.table("orders").insert(order_row).execute()
        order_created = True

        items_rows = [
            {
                "order_id": order_id,
                "product_id": str(item.product_id),
                "product_name": item.product_name,
                "unit_price": str(item.unit_price),
                "quantity": item.quantity,
            }
            for item in cart.items
        ]
        await admin_db.table("orders_items").insert(items_rows).execute()

        await admin_db.table("order_status_history").insert(
            {"order_id": order_id, "status": "pending_payment", "changed_by": user.id}
        ).execute()

        reservation_started = True
        await admin_db.rpc(
            "reserve_order_stock_atomic",
            {"p_order_id": order_id},
        ).execute()
    except APIError as exc:
        if reservation_started and order_created:
            await admin_db.rpc(
                "finalize_order_stock_atomic",
                {
                    "p_order_id": order_id,
                    "p_mp_status": "cancelled",
                    "p_payment_id": None,
                },
            ).execute()
            if cache is not None:
                await cache.invalidate_tag("public:catalog:products")
        elif order_created:
            await admin_db.table("orders").update(
                {"status": "cancelled"}
            ).eq("id", order_id).execute()
        await _persist_checkout_attempt(
            admin_db,
            user.id,
            idempotency_key,
            order_id=order_id,
            fingerprint=fingerprint,
            state="failed",
        )
        if exc.code == "P0001" and exc.message == "insufficient_stock":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Estoque insuficiente para concluir o pedido.",
            ) from exc
        if exc.code == "P0002" and exc.message == "order_item_product_missing":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Um produto do pedido não está mais disponível.",
            ) from exc
        raise
    except HTTPException:
        await _persist_checkout_attempt(
            admin_db, user.id, idempotency_key, order_id=order_id,
            fingerprint=fingerprint, state="failed",
        )
        raise
    await _claim_checkout_provider_attempt(
        admin_db,
        user.id,
        idempotency_key,
        order_id,
    )
    try:
        provider_order = await asyncio.to_thread(
            create_mercadopago_order,
            provider_payload,
            f"checkout-{order_id}",
        )
    except HTTPException as exc:
        if exc.status_code in {
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            status.HTTP_503_SERVICE_UNAVAILABLE,
        }:
            await admin_db.rpc(
                "finalize_order_stock_atomic",
                {"p_order_id": order_id, "p_mp_status": "cancelled", "p_payment_id": None},
            ).execute()
            await _persist_checkout_attempt(
                admin_db, user.id, idempotency_key, order_id=order_id,
                fingerprint=fingerprint, state="failed",
            )
            if cache is not None:
                await cache.invalidate_tag("public:catalog:products")
        elif exc.status_code == status.HTTP_502_BAD_GATEWAY:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=(
                    "Resposta incerta do provedor; repita a mesma requisicao "
                    "com a mesma chave de idempotencia. "
                    f"Pedido local para consulta: {order_id}."
                ),
            ) from exc
        raise
    return await _complete_mercadopago_checkout(
        admin_db, user, order_id, total, idempotency_key,
        fingerprint, request.payment.method, provider_order, cache,
    )


async def process_payment_webhook(
    admin_db: AsyncClient,
    order_id: str,
    mp_status: str,
    payment_id: str | None,
    cache: CacheStore | None = None,
) -> None:
    """Internal finalizer; callers must pass only a verified provider resource."""
    if mp_status not in {"approved", "cancelled", "expired"}:
        return
    if mp_status == "approved" and (
        not isinstance(payment_id, str) or not payment_id.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="O pagamento aprovado nao tem um identificador verificavel.",
        )

    result = await admin_db.rpc(
        "finalize_order_stock_atomic",
        {
            "p_order_id": order_id,
            "p_mp_status": mp_status,
            "p_payment_id": payment_id,
        },
    ).execute()
    rows = result.data
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or not isinstance(rows[0], dict)
        or not isinstance(rows[0].get("action"), str)
    ):
        raise RuntimeError("Payment finalization RPC returned an invalid result.")

    if cache is not None and rows[0]["action"] in {
        "paid",
        "cancelled",
        "refund_queued",
        "refund_manual_review",
    }:
        await cache.invalidate_tag("public:catalog:products")





_ORDER_SELECT = (
    "id, user_id, status, total, shipping_price, destination_cep, tracking_code, created_at, "
    "orders_items(product_id, product_name, unit_price, quantity)"
)


def _row_to_order(row: dict[str, Any]) -> OrderOut:
    record = _as_dict(row, field_name="pedido")
    return OrderOut(
        id=record["id"],
        status=record["status"],
        total=record["total"],
        shipping_price=record["shipping_price"],
        destination_cep=record["destination_cep"],
        tracking_code=record.get("tracking_code"),
        created_at=record["created_at"],
        items=[OrderItemOut(**item) for item in _as_list_of_dicts(record.get("orders_items"))],
    )


async def list_orders(db: AsyncClient, user_id: str) -> list[OrderOut]:
    result = (
        await db.table("orders")
        .select(_ORDER_SELECT)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return [_row_to_order(row) for row in _as_list_of_dicts(result.data)]


async def get_order(db: AsyncClient, user: AuthenticatedUser, order_id: UUID) -> OrderOut:
    result = await db.table("orders").select(_ORDER_SELECT).eq("id", str(order_id)).maybe_single().execute()
    if result is None or not result.data:
        raise _not_found("Pedido")
    payload = _as_dict(result.data, field_name="pedido")
    if payload["user_id"] != user.id and user.role < 3:
        raise _forbidden()
    return _row_to_order(payload)


async def get_order_tracking(db: AsyncClient, user: AuthenticatedUser, order_id: UUID) -> OrderTrackingOut:
    result = (
        await db.table("orders")
        .select(
            "id, user_id, status, tracking_code, "
            "order_status_history(status, tracking_code, note, created_at, changed_by)"
        )
        .eq("id", str(order_id))
        .order("created_at", desc=False, foreign_table="order_status_history")
        .maybe_single()
        .execute()
    )
    if result is None or not result.data:
        raise _not_found("Pedido")
    payload = _as_dict(result.data, field_name="rastreamento do pedido")
    if payload["user_id"] != user.id and user.role < 3:
        raise _forbidden()

    return OrderTrackingOut(
        order_id=order_id,
        current_status=payload["status"],
        tracking_code=payload.get("tracking_code"),
        history=[
            OrderStatusEvent(**row)
            for row in _as_list_of_dicts(payload.get("order_status_history"))
        ],
    )


async def get_checkout_payment_status(
    db: AsyncClient,
    admin_db: AsyncClient,
    user: AuthenticatedUser,
    order_id: UUID,
    cache: CacheStore | None = None,
) -> CheckoutPaymentStatusOut:
    await get_order(db, user, order_id)
    result = (
        await admin_db.table("orders")
        .select("mercadopago_order_id")
        .eq("id", str(order_id))
        .maybe_single()
        .execute()
    )
    if result is None or not result.data:
        raise _not_found("Pedido")
    provider_order_id = _as_dict(result.data, field_name="pedido")["mercadopago_order_id"]
    if not provider_order_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O pagamento deste pedido ainda nao foi iniciado.",
        )

    provider_order = await sync_mercadopago_order(
        admin_db,
        provider_order_id,
        cache,
        expected_external_reference=str(order_id),
    )
    return _payment_status_response(order_id, provider_order)


async def create_return_request(
    db: AsyncClient, user: AuthenticatedUser, order_id: UUID, request: ReturnRequestCreate
) -> ReturnRequestOut:
    order = await get_order(db, user, order_id)
    if order.status not in ("delivered", "shipped"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="So e possivel solicitar troca/devolucao apos o envio do pedido.",
        )

    ticket_id = uuid4()
    await db.table("order_returns").insert(
        {
            "id": str(ticket_id),
            "order_id": str(order_id),
            "user_id": user.id,
            "kind": request.kind,
            "reason": request.reason,
            "status": "aberto",
        }
    ).execute()

    await send_return_ticket_email(
        ticket_id=str(ticket_id),
        order_id=str(order_id),
        customer_email=user.email or "",
        customer_name=user.email or user.id,
        kind=request.kind,
        reason=request.reason,
    )

    return ReturnRequestOut(ticket_id=ticket_id, order_id=order_id, status="aberto")





async def list_seller_products(db: AsyncClient, seller_id: str) -> list[ProductOut]:
    result = (
        await db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active")
        .eq("seller_id", seller_id)
        .order("created_at", desc=True)
        .execute()
    )
    return [ProductOut(**row) for row in _as_list_of_dicts(result.data)]


async def create_seller_product(
    db: AsyncClient,
    seller_id: str,
    request: ProductCreate,
    cache: CacheStore | None = None,
) -> ProductOut:
    row = request.model_dump()
    row = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in row.items()}
    row["id"] = str(uuid4())
    row["seller_id"] = seller_id
    row["active"] = True
    await db.table("product").insert(row).execute()
    if cache is not None:
        await cache.invalidate_tag("public:catalog:products")
    return await get_product(db, UUID(row["id"]))


async def _get_owned_product_or_403(db: AsyncClient, seller: AuthenticatedUser, product_id: UUID) -> dict:
    result = await db.table("product").select("id, seller_id").eq("id", str(product_id)).maybe_single().execute()
    if result is None or not result.data:
        raise _not_found("Produto")
    payload = _as_dict(result.data, field_name="produto do vendedor")
    if payload["seller_id"] != seller.id and seller.role < 3:


        raise _forbidden()
    return payload


async def update_seller_product(
    db: AsyncClient,
    seller: AuthenticatedUser,
    product_id: UUID,
    request: ProductUpdate,
    cache: CacheStore | None = None,
) -> ProductOut:
    await _get_owned_product_or_403(db, seller, product_id)
    changes = {k: v for k, v in request.model_dump(exclude_unset=True).items() if v is not None}
    changes = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in changes.items()}
    if changes:
        await db.table("product").update(changes).eq("id", str(product_id)).execute()
        if cache is not None:
            await cache.invalidate_tag("public:catalog:products")
    return await get_product(db, product_id)


async def delete_seller_product(
    db: AsyncClient,
    seller: AuthenticatedUser,
    product_id: UUID,
    cache: CacheStore | None = None,
) -> None:
    await _get_owned_product_or_403(db, seller, product_id)


    await db.table("product").update({"active": False}).eq("id", str(product_id)).execute()
    if cache is not None:
        await cache.invalidate_tag("public:catalog:products")


async def list_seller_orders(admin_db: AsyncClient, seller_id: str) -> list[SellerOrderOut]:
    """Pedidos de fulfillment do vendedor, incluindo somente os itens dele."""
    seller_products = (
        await admin_db.table("product")
        .select("id")
        .eq("seller_id", seller_id)
        .execute()
    )
    product_ids = [str(row["id"]) for row in _as_list_of_dicts(seller_products.data)]
    if not product_ids:
        return []

    items_result = (
        await admin_db.table("orders_items")
        .select("order_id, product_id, product_name, unit_price, quantity")
        .in_("product_id", product_ids)
        .execute()
    )
    items_by_order: dict[str, list[OrderItemOut]] = {}
    for row in _as_list_of_dicts(items_result.data):
        order_id = str(row["order_id"])
        items_by_order.setdefault(order_id, []).append(
            OrderItemOut(
                product_id=row["product_id"],
                product_name=row["product_name"],
                unit_price=row["unit_price"],
                quantity=row["quantity"],
            )
        )
    order_ids = list(items_by_order)
    if not order_ids:
        return []

    orders_result = (
        await admin_db.table("orders")
        .select("id, status, tracking_code, created_at")
        .in_("id", order_ids)
        .in_("status", ["paid", "processing", "shipped"])
        .order("created_at", desc=True)
        .execute()
    )
    return [
        SellerOrderOut(
            id=row["id"],
            status=row["status"],
            tracking_code=row.get("tracking_code"),
            created_at=row["created_at"],
            items=items_by_order[str(row["id"])],
        )
        for row in _as_list_of_dicts(orders_result.data)
    ]


async def update_order_status(
    admin_db: AsyncClient,
    actor: AuthenticatedUser,
    order_id: UUID,
    request: OrderStatusUpdateRequest,
) -> OrderStatusEvent:
    """Vendedor (dono de ao menos um item do pedido) ou admin (role >= 3)."""
    order_result = (
        await admin_db.table("orders")
        .select("id, status")
        .eq("id", str(order_id))
        .maybe_single()
        .execute()
    )
    if order_result is None or not order_result.data:
        raise _not_found("Pedido")
    current_status = order_result.data["status"]

    if request.status == "paid":
        raise _forbidden()

    if actor.role < 3:
        seller_products = (
            await admin_db.table("product")
            .select("id")
            .eq("seller_id", actor.id)
            .execute()
        )
        seller_product_ids = {str(row["id"]) for row in _as_list_of_dicts(seller_products.data)}
        order_items = (
            await admin_db.table("orders_items")
            .select("product_id")
            .eq("order_id", str(order_id))
            .execute()
        )
        order_product_ids = {str(row["product_id"]) for row in _as_list_of_dicts(order_items.data)}
        if seller_product_ids.isdisjoint(order_product_ids):
            raise _forbidden()

        allowed_transitions = {
            "paid": {"processing"},
            "processing": {"shipped"},
            "shipped": {"delivered"},
        }
        if request.status not in allowed_transitions.get(current_status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Transicao de status invalida para vendedor.",
            )

    update_payload = {"status": request.status}
    if request.tracking_code:
        update_payload["tracking_code"] = request.tracking_code
    update_result = (
        await admin_db.table("orders")
        .update(update_payload)
        .eq("id", str(order_id))
        .eq("status", current_status)
        .select("id")
        .execute()
    )
    if not _as_list_of_dicts(update_result.data):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O status do pedido foi alterado por outra operação.",
        )

    event_row = {
        "order_id": str(order_id),
        "status": request.status,
        "tracking_code": request.tracking_code,
        "note": request.note,
        "changed_by": actor.id,
    }


    result = await admin_db.table("order_status_history").insert(event_row).execute()
    payload = _as_dict(_as_list_of_dicts(result.data)[0], field_name="evento de status")
    return OrderStatusEvent(**payload)
