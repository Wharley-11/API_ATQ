"""
app/routes/marketplace.py -- Rotas do marketplace.

Mapa de autorização:
    1. Público -> GET /products, GET /product/{id}
    2. Cliente logado -> tudo em /cart, /checkout, /orders, /order/{id}
    Vendedor (role >= 2) -> /seller/* e PATCH em /order/{id}/status
    webhook do MP -> POST /checkout/webhook

Todos os IDs de recurso na URL são UUID
"""

from __future__ import annotations

import asyncio
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from supabase import AsyncClient

from app.config import get_admin_db, get_cache, get_db, settings
from app.schemas.marketplace import (
    CartAddRequest,
    CartItemOut,
    CartItemUpdateRequest,
    CartOut,
    CheckoutPaymentStatusOut,
    CheckoutRequest,
    CheckoutResponse,
    CouponCheckResponse,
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
    SellerOrderOut,
    ShippingQuoteRequest,
    ShippingQuoteResponse,
)
from app.services.marketplace import client as marketplace
from app.services.marketplace.payments import (
    PAYMENT_WEBHOOK_PATH,
    get_payment_status,
    verify_webhook_signature,
)
from app.utils.cache import CacheStore
from app.utils.deps import get_current_user, require_seller
from app.utils.security import AuthenticatedUser, limiter

router = APIRouter(tags=["marketplace"])


# Produtos (feed publico)
@router.get("/products", response_model=ProductFeedPage)
@limiter.limit("60/minute")
async def list_products(
    request: Request,
    cursor: str | None = Query(default=None, max_length=256),
    db: AsyncClient = Depends(get_db),
    cache: CacheStore = Depends(get_cache),
):
    return await marketplace.list_products(
        db,
        cursor,
        cache=cache,
        cache_ttl=settings.public_catalog_cache_ttl_seconds,
    )


@router.get("/product/{id}", response_model=ProductOut)
@limiter.limit("120/minute")
async def get_product(
    request: Request,
    id: UUID,
    db: AsyncClient = Depends(get_db),
    cache: CacheStore = Depends(get_cache),
):
    return await marketplace.get_product(
        db,
        id,
        cache=cache,
        cache_ttl=settings.public_catalog_cache_ttl_seconds,
    )


# Carrinho
@router.get("/cart", response_model=CartOut)
@limiter.limit("60/minute")
async def get_cart(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.get_cart(db, user.id)


@router.post("/cart/items", response_model=CartItemOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def add_cart_item(
    request: Request,
    body: CartAddRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.add_to_cart(db, user.id, body.product_id, body.quantity)


@router.get("/cart/items/{id}", response_model=CartItemOut)
@limiter.limit("60/minute")
async def get_cart_item(
    request: Request,
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_cart_item(db, user.id, id)


@router.patch("/cart/items/{id}", response_model=CartItemOut)
@limiter.limit("30/minute")
async def update_cart_item(
    request: Request,
    id: UUID,
    body: CartItemUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.update_cart_item(db, user.id, id, body.quantity)


@router.delete("/cart/items/{id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("30/minute")
async def delete_cart_item(
    request: Request,
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    await marketplace.remove_cart_item(db, user.id, id)


@router.post("/cart/shipping", response_model=ShippingQuoteResponse)
@limiter.limit("20/minute")
async def quote_cart_shipping(
    request: Request,
    body: ShippingQuoteRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.quote_cart_shipping(db, user.id, body)


@router.get("/cart/cupom/{cod}", response_model=CouponCheckResponse)
@limiter.limit("20/minute")  # evita brute-force de codigos de cupom
async def check_coupon(
    request: Request,
    cod: str,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    cart = await marketplace.get_cart(db, user.id)
    return await marketplace.check_coupon(db, cod.strip().upper(), cart.subtotal)


# Checkout
@router.post(
    "/checkout",
    response_model=CheckoutResponse,
    status_code=status.HTTP_201_CREATED,
    description=(
        "Cria e processa um pedido pela Mercado Pago Orders API. "
        "Use payment.method=credit_card/debit_card com tokenizacao oficial "
        "ou pix. Boleto nao esta habilitado. O valor e calculado no servidor."
    ),
)
@limiter.limit("10/minute")
async def checkout(
    request: Request,
    body: CheckoutRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
    admin_db: AsyncClient = Depends(get_admin_db),
    cache: CacheStore = Depends(get_cache),
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
        description="Chave única por tentativa de checkout; reutilize-a somente para repetir a mesma requisição.",
    ),
):
    return await marketplace.checkout(
        db,
        user,
        body,
        idempotency_key,
        admin_db,
        cache,
    )


@router.post(PAYMENT_WEBHOOK_PATH, status_code=status.HTTP_200_OK, include_in_schema=False)
@limiter.limit("60/minute")
async def payment_webhook(
    request: Request,
    admin_db: AsyncClient = Depends(get_admin_db),
    cache: CacheStore = Depends(get_cache),
    x_signature: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
):

    # Endpoint publico chamado pelo Mercado Pago.
    data_id = request.query_params.get("data.id") or request.query_params.get("id")

    if not data_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Identificador do pagamento ausente.")

    if not verify_webhook_signature(x_signature=x_signature, x_request_id=x_request_id, data_id=data_id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Assinatura invalida.")

    notification_type = request.query_params.get("type") or request.query_params.get("topic")
    if notification_type == "payment":
        payment = await asyncio.to_thread(get_payment_status, data_id)
        order_id = payment.get("external_reference")
        mp_status = payment.get("status")
        if order_id and mp_status:
            payment_id = str(payment.get("id") or data_id)
            await marketplace.process_payment_webhook(
                admin_db,
                order_id,
                mp_status,
                payment_id,
                cache,
            )
        return {"received": True}
    if notification_type not in (None, "order"):
        return {"received": True}

    await marketplace.sync_mercadopago_order(admin_db, data_id, cache)

    return {"received": True}


# Pedidos (cliente)
@router.get("/orders", response_model=list[OrderOut])
@limiter.limit("30/minute")
async def list_orders(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.list_orders(db, user.id)


@router.get("/order/{id}", response_model=OrderOut)
@limiter.limit("60/minute")
async def get_order(
    request: Request,
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_order(db, user, id)


@router.get("/order/{id}/status", response_model=OrderTrackingOut)
@limiter.limit("30/minute")
async def get_order_status(
    request: Request,
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_order_tracking(db, user, id)


@router.get("/order/{id}/payment", response_model=CheckoutPaymentStatusOut)
@limiter.limit("30/minute")
async def get_order_payment_status(
    request: Request,
    id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
    admin_db: AsyncClient = Depends(get_admin_db),
    cache: CacheStore = Depends(get_cache),
):
    return await marketplace.get_checkout_payment_status(db, admin_db, user, id, cache)


@router.patch("/order/{id}/status", response_model=OrderStatusEvent)
async def update_order_status(
    id: UUID,
    body: OrderStatusUpdateRequest,
    seller: AuthenticatedUser = Depends(require_seller),
    admin_db: AsyncClient = Depends(get_admin_db),
):
    return await marketplace.update_order_status(admin_db, seller, id, body)


@router.post("/orders/{id}/return", response_model=ReturnRequestOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute")
async def request_return(
    request: Request,
    id: UUID,
    body: ReturnRequestCreate,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.create_return_request(db, user, id, body)


# Area do vendedor (somente role >= 2)
@router.get("/seller/products", response_model=list[ProductOut])
@limiter.limit("30/minute")
async def list_seller_products(
    request: Request,
    seller: AuthenticatedUser = Depends(require_seller), db: AsyncClient = Depends(get_db)
):
    return await marketplace.list_seller_products(db, seller.id)


@router.post("/seller/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
async def create_seller_product(
    request: Request,
    body: ProductCreate,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
    cache: CacheStore = Depends(get_cache),
):
    return await marketplace.create_seller_product(db, seller.id, body, cache)


@router.patch("/seller/product/{id}", response_model=ProductOut)
@limiter.limit("20/minute")
async def update_seller_product(
    request: Request,
    id: UUID,
    body: ProductUpdate,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
    cache: CacheStore = Depends(get_cache),
):
    return await marketplace.update_seller_product(db, seller, id, body, cache)


@router.delete("/seller/products/{id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute")
async def delete_seller_product(
    request: Request,
    id: UUID,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
    cache: CacheStore = Depends(get_cache),
):
    await marketplace.delete_seller_product(db, seller, id, cache)


@router.get("/seller/orders", response_model=list[SellerOrderOut])
@limiter.limit("20/minute")
async def list_seller_orders(
    request: Request,
    seller: AuthenticatedUser = Depends(require_seller),
    admin_db: AsyncClient = Depends(get_admin_db),
):
    return await marketplace.list_seller_orders(admin_db, seller.id)
