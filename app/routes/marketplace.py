"""
app/routes/marketplace.py -- Rotas do marketplace.

Mapa de autorizacao (quem pode chamar o que):
    Publico            -> GET /products, GET /product/{id}
    Cliente logado      -> tudo em /cart*, /checkout, /orders*, /order/{id}*
    Vendedor (role>=2)  -> /seller/* e PATCH em /order/{id}/status
    Webhook do MP       -> POST /checkout/webhook, SEM auth de usuario --
                            protegido pela validacao de assinatura HMAC
                            (ver payments.verify_webhook_signature)

Todos os IDs de recurso na URL sao `UUID` (tipagem do Pydantic/FastAPI) --
uma requisicao com um ID malformado nunca chega a virar uma query no
banco, ela e rejeitada com 422 antes mesmo de entrar na funcao da rota.
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from supabase import AsyncClient

from app.config import get_db
from app.schemas.marketplace import (
    CartAddRequest,
    CartItemOut,
    CartItemUpdateRequest,
    CartOut,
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
    ShippingQuoteRequest,
    ShippingQuoteResponse,
)
from app.services.marketplace import client as marketplace
from app.services.marketplace.payments import verify_webhook_signature
from app.utils.deps import get_current_user, require_seller
from app.utils.security import AuthenticatedUser, limiter

router = APIRouter(tags=["marketplace"])


# =======================================================================
# Produtos (feed publico)
# =======================================================================
@router.get("/products", response_model=ProductFeedPage)
async def list_products(cursor: str | None = None, db: AsyncClient = Depends(get_db)):
    return await marketplace.list_products(db, cursor)


@router.get("/product/{id}", response_model=ProductOut)
async def get_product(id: UUID, db: AsyncClient = Depends(get_db)):
    return await marketplace.get_product(db, id)


# =======================================================================
# Carrinho
# =======================================================================
@router.get("/cart", response_model=CartOut)
async def get_cart(user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)):
    return await marketplace.get_cart(db, user.id)


@router.post("/cart/items", response_model=CartItemOut, status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    body: CartAddRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.add_to_cart(db, user.id, body.product_id, body.quantity)


@router.get("/cart/items/{id}", response_model=CartItemOut)
async def get_cart_item(
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_cart_item(db, user.id, id)


@router.patch("/cart/items/{id}", response_model=CartItemOut)
async def update_cart_item(
    id: UUID,
    body: CartItemUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.update_cart_item(db, user.id, id, body.quantity)


@router.delete("/cart/items/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cart_item(
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    await marketplace.remove_cart_item(db, user.id, id)


@router.post("/cart/shipping", response_model=ShippingQuoteResponse)
async def quote_cart_shipping(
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


# =======================================================================
# Checkout
# =======================================================================
@router.post("/checkout", response_model=CheckoutResponse)
@limiter.limit("10/minute")
async def checkout(
    request: Request,
    body: CheckoutRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    db: AsyncClient = Depends(get_db),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
):
    base_url = str(request.base_url).rstrip("/")
    return await marketplace.checkout(db, user, body, idempotency_key, base_url)


@router.post("/checkout/webhook", status_code=status.HTTP_200_OK, include_in_schema=False)
async def payment_webhook(
    request: Request,
    db: AsyncClient = Depends(get_db),
    x_signature: str | None = Header(default=None),
    x_request_id: str | None = Header(default=None),
):
    """
    Endpoint publico chamado pelo Mercado Pago. NAO tem Depends(get_current_user)
    -- a autenticidade da chamada vem exclusivamente da assinatura HMAC.
    """
    data_id = request.query_params.get("data.id") or request.query_params.get("id")

    if not verify_webhook_signature(x_signature=x_signature, x_request_id=x_request_id, data_id=data_id):
        # 401 generico -- nao entrega detalhe nenhum sobre o motivo da falha.
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Assinatura invalida.")

    from app.services.marketplace.payments import get_payment_status

    payment = get_payment_status(data_id)
    order_id = payment.get("external_reference")
    mp_status = payment.get("status")
    if order_id and mp_status:
        await marketplace.process_payment_webhook(db, order_id, mp_status)

    return {"received": True}


# =======================================================================
# Pedidos (cliente)
# =======================================================================
@router.get("/orders", response_model=list[OrderOut])
async def list_orders(user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)):
    return await marketplace.list_orders(db, user.id)


@router.get("/order/{id}", response_model=OrderOut)
async def get_order(
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_order(db, user, id)


@router.get("/order/{id}/status", response_model=OrderTrackingOut)
async def get_order_status(
    id: UUID, user: AuthenticatedUser = Depends(get_current_user), db: AsyncClient = Depends(get_db)
):
    return await marketplace.get_order_tracking(db, user, id)


@router.patch("/order/{id}/status", response_model=OrderStatusEvent)
async def update_order_status(
    id: UUID,
    body: OrderStatusUpdateRequest,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
):
    """
    Vendedor dono de algum item do pedido, ou admin (role >= 3) -- a
    checagem fina de posse acontece em marketplace.update_order_status.
    """
    return await marketplace.update_order_status(db, seller, id, body)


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


# =======================================================================
# Area do vendedor (somente role >= 2)
# =======================================================================
@router.get("/seller/products", response_model=list[ProductOut])
async def list_seller_products(
    seller: AuthenticatedUser = Depends(require_seller), db: AsyncClient = Depends(get_db)
):
    return await marketplace.list_seller_products(db, seller.id)


@router.post("/seller/products", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_seller_product(
    body: ProductCreate,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.create_seller_product(db, seller.id, body)


@router.patch("/seller/product/{id}", response_model=ProductOut)
async def update_seller_product(
    id: UUID,
    body: ProductUpdate,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
):
    return await marketplace.update_seller_product(db, seller, id, body)


@router.delete("/seller/products/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_seller_product(
    id: UUID,
    seller: AuthenticatedUser = Depends(require_seller),
    db: AsyncClient = Depends(get_db),
):
    await marketplace.delete_seller_product(db, seller, id)


@router.get("/seller/orders", response_model=list[OrderOut])
async def list_seller_orders(
    seller: AuthenticatedUser = Depends(require_seller), db: AsyncClient = Depends(get_db)
):
    return await marketplace.list_seller_orders(db, seller.id)
