"""
app/services/marketplace/client.py -- Regras de negocio do marketplace.

Principios de seguranca aplicados em TODO este arquivo (nao repetidos em
cada funcao):
    - Nenhum preco/total e aceito vindo do cliente. Tudo e recalculado a
      partir do banco (`product.price` no momento da consulta).
    - Toda operacao de escrita em `product`/`orders` verifica posse
      (seller_id / user_id) antes de agir -- nunca confia apenas em o
      usuario estar autenticado.
    - Alteracoes de estoque usam a funcao Postgres `decrement_stock` via
      RPC, que faz `UPDATE ... WHERE stock >= qty` em uma unica operacao
      atomica -- evita a race condition de "ler estoque, decidir, escrever"
      que existia no codigo original (dois requests simultaneos podiam
      vender mais unidades do que o estoque real, o classico problema de
      overselling em e-commerce).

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
import json
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from supabase import AsyncClient

from app.schemas.marketplace import (
    CartItemOut,
    CartOut,
    CheckoutRequest,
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
    ReturnRequestCreate,
    ReturnRequestOut,
    ShippingQuoteRequest,
    ShippingQuoteResponse,
)
from app.services.marketplace.payments import create_checkout_preference
from app.services.marketplace.shipping import lookup_cep_address, quote_shipping
from app.services.support.tickets import send_return_ticket_email
from app.utils.security import AuthenticatedUser

PRODUCT_FEED_PAGE_SIZE = 20


def _not_found(entity: str = "Recurso") -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{entity} nao encontrado.")


def _forbidden() -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Voce nao tem permissao para isso.")


# ---------------------------------------------------------------------
# Cursor de paginacao: base64(json([created_at, id])) -- opaco de proposito,
# para o cliente nunca precisar (nem poder) montar um cursor manualmente.
# ---------------------------------------------------------------------
def _encode_cursor(created_at: str, product_id: str) -> str:
    raw = json.dumps([created_at, product_id]).encode()
    return base64.urlsafe_b64encode(raw).decode()


def _decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        created_at, product_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return created_at, product_id
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cursor invalido.") from exc


# =======================================================================
# Produtos (feed publico)
# =======================================================================
async def list_products(db: AsyncClient, cursor: str | None, limit: int = PRODUCT_FEED_PAGE_SIZE) -> ProductFeedPage:
    query = (
        db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active, created_at")
        .eq("active", True)
        .order("created_at", desc=True)
        .order("id", desc=True)
        .limit(limit + 1)
    )
    if cursor:
        created_at, product_id = _decode_cursor(cursor)
        # Emula (created_at, id) < (cursor_created_at, cursor_id) com um OR,
        # ja que o PostgREST nao expressa comparacao de tupla diretamente.
        query = query.or_(
            f"created_at.lt.{created_at},and(created_at.eq.{created_at},id.lt.{product_id})"
        )

    result = await query.execute()
    rows = result.data or []

    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = _encode_cursor(last["created_at"], last["id"])

    return ProductFeedPage(items=[ProductOut(**row) for row in rows], next_cursor=next_cursor)


async def get_product(db: AsyncClient, product_id: UUID) -> ProductOut:
    result = (
        await db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active")
        .eq("id", str(product_id))
        .eq("active", True)
        .maybe_single()
        .execute()
    )
    if not result.data:
        raise _not_found("Produto")
    return ProductOut(**result.data)


# =======================================================================
# Carrinho
# =======================================================================
_CART_SELECT = "id, product_id, quantity, product(name, price, image_url)"


def _row_to_cart_item(row: dict) -> CartItemOut:
    product = row["product"]
    unit_price = Decimal(str(product["price"]))
    quantity = row["quantity"]
    return CartItemOut(
        id=row["id"],
        product_id=row["product_id"],
        product_name=product["name"],
        product_image=product.get("image_url"),
        unit_price=unit_price,
        quantity=quantity,
        subtotal=unit_price * quantity,
    )


async def get_cart(db: AsyncClient, user_id: str) -> CartOut:
    result = await db.table("cart").select(_CART_SELECT).eq("user_id", user_id).execute()
    items = [_row_to_cart_item(row) for row in (result.data or [])]
    subtotal = sum((item.subtotal for item in items), Decimal("0"))
    return CartOut(items=items, subtotal=subtotal)


async def add_to_cart(db: AsyncClient, user_id: str, product_id: UUID, quantity: int) -> CartItemOut:
    """
    Usa a funcao Postgres `add_to_cart_atomic` (ver db/schema_additions.sql):
    verifica estoque disponivel e faz upsert (soma a quantidade se o item
    ja existir no carrinho) em uma unica transacao atomica no banco --
    evita tanto overselling quanto itens duplicados no carrinho.
    """
    try:
        result = await db.rpc(
            "add_to_cart_atomic",
            {"p_user_id": user_id, "p_product_id": str(product_id), "p_qty": quantity},
        ).execute()
    except APIError as exc:
        # A funcao levanta uma excecao no Postgres quando o estoque e
        # insuficiente ou o produto nao existe/esta inativo.
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Estoque insuficiente.") from exc

    row = result.data[0] if isinstance(result.data, list) else result.data
    cart_row = await db.table("cart").select(_CART_SELECT).eq("id", row["id"]).single().execute()
    return _row_to_cart_item(cart_row.data)


async def get_cart_item(db: AsyncClient, user_id: str, item_id: UUID) -> CartItemOut:
    result = (
        await db.table("cart")
        .select(_CART_SELECT)
        .eq("id", str(item_id))
        .eq("user_id", user_id)  # garante posse -- nunca ver item de outro usuario
        .maybe_single()
        .execute()
    )
    if not result.data:
        raise _not_found("Item do carrinho")
    return _row_to_cart_item(result.data)


async def update_cart_item(db: AsyncClient, user_id: str, item_id: UUID, quantity: int) -> CartItemOut:
    try:
        result = await db.rpc(
            "update_cart_item_atomic",
            {"p_user_id": user_id, "p_cart_id": str(item_id), "p_qty": quantity},
        ).execute()
    except APIError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Estoque insuficiente.") from exc
    if not result.data:
        raise _not_found("Item do carrinho")
    return await get_cart_item(db, user_id, item_id)


async def remove_cart_item(db: AsyncClient, user_id: str, item_id: UUID) -> None:
    result = await db.table("cart").delete().eq("id", str(item_id)).eq("user_id", user_id).execute()
    if not result.data:
        raise _not_found("Item do carrinho")


# =======================================================================
# Frete
# =======================================================================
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
    dims_by_id = {row["id"]: row for row in (dims_result.data or [])}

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


# =======================================================================
# Cupom
# =======================================================================
async def check_coupon(db: AsyncClient, code: str, cart_subtotal: Decimal) -> CouponCheckResponse:
    result = await db.table("coupons").select("*").eq("code", code).maybe_single().execute()
    coupon = result.data
    if not coupon or not coupon.get("active"):
        return CouponCheckResponse(code=code, valid=False, message="Cupom nao encontrado.")

    if coupon.get("max_uses") is not None and coupon["used_count"] >= coupon["max_uses"]:
        return CouponCheckResponse(code=code, valid=False, message="Cupom esgotado.")

    min_order_value = coupon.get("min_order_value")
    if min_order_value and cart_subtotal < Decimal(str(min_order_value)):
        return CouponCheckResponse(code=code, valid=False, message=f"Pedido minimo de R$ {min_order_value}.")

    return CouponCheckResponse(
        code=code,
        valid=True,
        discount_type=coupon["discount_type"],
        discount_value=Decimal(str(coupon["discount_value"])),
    )


def _apply_discount(subtotal: Decimal, coupon: CouponCheckResponse) -> Decimal:
    if not coupon.valid or coupon.discount_value is None:
        return Decimal("0")
    if coupon.discount_type == "percent":
        return (subtotal * coupon.discount_value / Decimal("100")).quantize(Decimal("0.01"))
    return min(coupon.discount_value, subtotal)


# =======================================================================
# Checkout
# =======================================================================
async def checkout(
    db: AsyncClient,
    user: AuthenticatedUser,
    request: CheckoutRequest,
    idempotency_key: str,
    notification_base_url: str,
) -> CheckoutResponse:
    # --- idempotencia: se essa chave ja foi processada, devolve o mesmo resultado ---
    existing = (
        await db.table("idempotency_keys")
        .select("response")
        .eq("user_id", user.id)
        .eq("key", idempotency_key)
        .maybe_single()
        .execute()
    )
    if existing.data:
        return CheckoutResponse(**existing.data["response"])

    cart = await get_cart(db, user.id)
    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Carrinho vazio.")

    # --- recotar o frete no servidor -- nunca confiar em preco vindo do cliente ---
    shipping_quote = await quote_cart_shipping(db, user.id, ShippingQuoteRequest(destination_cep=request.destination_cep))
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

    order_id = str(uuid4())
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
    await db.table("orders").insert(order_row).execute()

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
    await db.table("orders_items").insert(items_rows).execute()

    await db.table("order_status_history").insert(
        {"order_id": order_id, "status": "pending_payment", "changed_by": user.id}
    ).execute()

    preference = create_checkout_preference(
        order_id=order_id,
        items=[
            {"title": item.product_name, "quantity": item.quantity, "unit_price": float(item.unit_price)}
            for item in cart.items
        ],
        shipping_price=float(chosen.price),
        payer_email=user.email or "",
        notification_url=f"{notification_base_url}/marketplace/checkout/webhook",
    )

    await db.table("orders").update(
        {"payment_preference_id": preference["id"]}
    ).eq("id", order_id).execute()

    # carrinho e limpo apos o pedido ser criado -- os itens ja foram
    # "congelados" em orders_items com preco/quantidade no momento da compra
    await db.table("cart").delete().eq("user_id", user.id).execute()

    response = CheckoutResponse(
        order_id=UUID(order_id),
        total=total,
        payment_checkout_url=preference["init_point"],
        payment_preference_id=preference["id"],
    )

    await db.table("idempotency_keys").insert(
        {"user_id": user.id, "key": idempotency_key, "response": json.loads(response.model_dump_json())}
    ).execute()

    return response


async def process_payment_webhook(db: AsyncClient, order_id: str, mp_status: str) -> None:
    """Chamado pela rota de webhook DEPOIS que a assinatura ja foi validada."""
    new_status = {"approved": "paid", "rejected": "cancelled", "cancelled": "cancelled"}.get(mp_status)
    if not new_status:
        return  # status intermediario (in_process, pending) -- nada a fazer ainda

    await db.table("orders").update({"status": new_status}).eq("id", order_id).execute()
    await db.table("order_status_history").insert({"order_id": order_id, "status": new_status}).execute()

    if new_status == "paid":
        # Efetiva a baixa de estoque agora que o pagamento foi confirmado.
        items = await db.table("orders_items").select("product_id, quantity").eq("order_id", order_id).execute()
        for item in items.data or []:
            await db.rpc(
                "decrement_stock", {"p_product_id": item["product_id"], "p_qty": item["quantity"]}
            ).execute()


# =======================================================================
# Pedidos (cliente)
# =======================================================================
_ORDER_SELECT = (
    "id, status, total, shipping_price, destination_cep, tracking_code, created_at, "
    "orders_items(product_id, product_name, unit_price, quantity)"
)


def _row_to_order(row: dict) -> OrderOut:
    return OrderOut(
        id=row["id"],
        status=row["status"],
        total=row["total"],
        shipping_price=row["shipping_price"],
        destination_cep=row["destination_cep"],
        tracking_code=row.get("tracking_code"),
        created_at=row["created_at"],
        items=[OrderItemOut(**item) for item in row.get("orders_items", [])],
    )


async def list_orders(db: AsyncClient, user_id: str) -> list[OrderOut]:
    result = (
        await db.table("orders")
        .select(_ORDER_SELECT)
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return [_row_to_order(row) for row in (result.data or [])]


async def get_order(db: AsyncClient, user: AuthenticatedUser, order_id: UUID) -> OrderOut:
    result = await db.table("orders").select(_ORDER_SELECT).eq("id", str(order_id)).maybe_single().execute()
    if not result.data:
        raise _not_found("Pedido")
    if result.data["user_id"] != user.id and user.role < 3:
        raise _forbidden()
    return _row_to_order(result.data)


async def get_order_tracking(db: AsyncClient, user: AuthenticatedUser, order_id: UUID) -> OrderTrackingOut:
    order = await get_order(db, user, order_id)  # ja valida posse
    history = (
        await db.table("order_status_history")
        .select("status, tracking_code, note, created_at, changed_by")
        .eq("order_id", str(order_id))
        .order("created_at", desc=False)
        .execute()
    )
    return OrderTrackingOut(
        order_id=order_id,
        current_status=order.status,
        tracking_code=order.tracking_code,
        history=[OrderStatusEvent(**row) for row in (history.data or [])],
    )


async def create_return_request(
    db: AsyncClient, user: AuthenticatedUser, order_id: UUID, request: ReturnRequestCreate
) -> ReturnRequestOut:
    order = await get_order(db, user, order_id)  # valida posse; 404/403 se nao for do usuario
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


# =======================================================================
# Area do vendedor
# =======================================================================
async def list_seller_products(db: AsyncClient, seller_id: str) -> list[ProductOut]:
    result = (
        await db.table("product")
        .select("id, seller_id, name, brand, description, price, stock, badge, image_url, active")
        .eq("seller_id", seller_id)
        .order("created_at", desc=True)
        .execute()
    )
    return [ProductOut(**row) for row in (result.data or [])]


async def create_seller_product(db: AsyncClient, seller_id: str, request: ProductCreate) -> ProductOut:
    row = request.model_dump()
    row = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in row.items()}
    row["id"] = str(uuid4())
    row["seller_id"] = seller_id
    row["active"] = True
    await db.table("product").insert(row).execute()
    return await get_product(db, UUID(row["id"]))


async def _get_owned_product_or_403(db: AsyncClient, seller: AuthenticatedUser, product_id: UUID) -> dict:
    result = await db.table("product").select("id, seller_id").eq("id", str(product_id)).maybe_single().execute()
    if not result.data:
        raise _not_found("Produto")
    if result.data["seller_id"] != seller.id and seller.role < 3:
        # Impede que um vendedor edite/exclua produto de outro vendedor
        # (IDOR) -- so o dono do produto ou um admin (role >= 3) pode agir.
        raise _forbidden()
    return result.data


async def update_seller_product(
    db: AsyncClient, seller: AuthenticatedUser, product_id: UUID, request: ProductUpdate
) -> ProductOut:
    await _get_owned_product_or_403(db, seller, product_id)
    changes = {k: v for k, v in request.model_dump(exclude_unset=True).items() if v is not None}
    changes = {k: (str(v) if isinstance(v, Decimal) else v) for k, v in changes.items()}
    if changes:
        await db.table("product").update(changes).eq("id", str(product_id)).execute()
    return await get_product(db, product_id)


async def delete_seller_product(db: AsyncClient, seller: AuthenticatedUser, product_id: UUID) -> None:
    await _get_owned_product_or_403(db, seller, product_id)
    # Soft delete (active=False) em vez de DELETE fisico: preserva o
    # historico de orders_items que referenciam este produto.
    await db.table("product").update({"active": False}).eq("id", str(product_id)).execute()


async def list_seller_orders(db: AsyncClient, seller_id: str) -> list[OrderOut]:
    """Pedidos pagos/em processamento que contem ao menos um produto deste vendedor."""
    seller_products = await db.table("product").select("id").eq("seller_id", seller_id).execute()
    product_ids = [row["id"] for row in (seller_products.data or [])]
    if not product_ids:
        return []

    items = (
        await db.table("orders_items")
        .select("order_id")
        .in_("product_id", product_ids)
        .execute()
    )
    order_ids = list({row["order_id"] for row in (items.data or [])})
    if not order_ids:
        return []

    result = (
        await db.table("orders")
        .select(_ORDER_SELECT)
        .in_("id", order_ids)
        .in_("status", ["paid", "processing"])
        .order("created_at", desc=True)
        .execute()
    )
    return [_row_to_order(row) for row in (result.data or [])]


async def update_order_status(
    db: AsyncClient, actor: AuthenticatedUser, order_id: UUID, request: OrderStatusUpdateRequest
) -> OrderStatusEvent:
    """Vendedor (dono de ao menos um item do pedido) ou admin (role >= 3)."""
    order_result = await db.table("orders").select("id").eq("id", str(order_id)).maybe_single().execute()
    if not order_result.data:
        raise _not_found("Pedido")

    if actor.role < 3:
        seller_products = await db.table("product").select("id").eq("seller_id", actor.id).execute()
        seller_product_ids = {row["id"] for row in (seller_products.data or [])}
        order_items = await db.table("orders_items").select("product_id").eq("order_id", str(order_id)).execute()
        order_product_ids = {row["product_id"] for row in (order_items.data or [])}
        if seller_product_ids.isdisjoint(order_product_ids):
            raise _forbidden()

    update_payload = {"status": request.status}
    if request.tracking_code:
        update_payload["tracking_code"] = request.tracking_code
    await db.table("orders").update(update_payload).eq("id", str(order_id)).execute()

    event_row = {
        "order_id": str(order_id),
        "status": request.status,
        "tracking_code": request.tracking_code,
        "note": request.note,
        "changed_by": actor.id,
    }
    result = await db.table("order_status_history").insert(event_row).execute()
    return OrderStatusEvent(**result.data[0])
