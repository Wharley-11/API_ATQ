"""
app/schemas/marketplace.py -- Schemas do marketplace (produtos, carrinho,
frete, cupom, checkout, pedidos, devolucoes).

Decisoes de modelagem que valem explicar:
    - IDs de produto/pedido/item sao `UUID`, nunca `str` cru ou inteiro
      sequencial. Alem de ser o padrao do Postgres/Supabase (coluna
      `uuid default gen_random_uuid()`), IDs sequenciais permitem um
      ataque de enumeracao trivial (um cliente mal-intencionado consegue
      "varrer" /product/1, /product/2, ... e descobrir todo o catalogo,
      inclusive produtos ainda nao publicados). UUID como path param tambem
      da validacao de formato gratis via Pydantic -- uma string malformada
      nunca chega a virar uma query no banco.
    - Dinheiro usa `Decimal`, nunca `float`. `float` tem erro de
      arredondamento binario (0.1 + 0.2 != 0.3) -- inaceitavel para preco/
      troco/desconto. `Decimal` com `decimal_places=2` e o padrao correto.
    - Nenhum schema de request de checkout aceita um total "pronto" vindo
      do cliente. O total e sempre recalculado no servidor a partir dos
      precos atuais no banco -- ver client.py. Isso fecha uma classe
      inteira de fraude (adulterar o preco no client antes de enviar).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationInfo, field_validator

from app.utils.security import COUPON_CODE_RE, normalize_cep

Money = Decimal


# ---------------------------------------------------------------------
# Produto
# ---------------------------------------------------------------------
class ProductOut(BaseModel):
    id: UUID
    seller_id: UUID
    name: str
    brand: str | None = None
    description: str | None = None
    price: Money
    stock: int
    badge: str | None = None
    image_url: str | None = None
    active: bool = True


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    brand: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    price: Money = Field(gt=0, decimal_places=2)
    stock: int = Field(ge=0)
    badge: str | None = Field(default=None, max_length=40)
    image_url: str | None = None
    # peso/dimensoes sao necessarios para cotacao de frete (ver shipping.py)
    weight_kg: Money = Field(gt=0, decimal_places=3)
    height_cm: Money = Field(gt=0, decimal_places=1)
    width_cm: Money = Field(gt=0, decimal_places=1)
    length_cm: Money = Field(gt=0, decimal_places=1)


class ProductUpdate(BaseModel):
    """Todos os campos opcionais -- so atualiza o que for enviado (PATCH)."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    brand: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=4000)
    price: Money | None = Field(default=None, gt=0, decimal_places=2)
    stock: int | None = Field(default=None, ge=0)
    badge: str | None = Field(default=None, max_length=40)
    image_url: str | None = None
    active: bool | None = None


class ProductFeedPage(BaseModel):
    """Resposta paginada por cursor (ver client.py sobre por que nao offset)."""

    items: list[ProductOut]
    next_cursor: str | None = None


# ---------------------------------------------------------------------
# Carrinho
# ---------------------------------------------------------------------
class CartAddRequest(BaseModel):
    product_id: UUID
    quantity: int = Field(default=1, ge=1, le=99)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemOut(BaseModel):
    id: UUID
    product_id: UUID
    product_name: str
    product_image: str | None = None
    unit_price: Money
    quantity: int
    subtotal: Money


class CartOut(BaseModel):
    items: list[CartItemOut]
    subtotal: Money


# ---------------------------------------------------------------------
# Frete
# ---------------------------------------------------------------------
class ShippingQuoteRequest(BaseModel):
    destination_cep: str

    @field_validator("destination_cep")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_cep(value)


class ShippingOption(BaseModel):
    service_name: str
    carrier: str
    price: Money
    delivery_days: int


class ShippingQuoteResponse(BaseModel):
    destination_cep: str
    address_summary: str | None = None  # preenchido via ViaCEP, se disponivel
    options: list[ShippingOption]


# ---------------------------------------------------------------------
# Cupom
# ---------------------------------------------------------------------
class CouponCheckResponse(BaseModel):
    code: str
    valid: bool
    discount_type: Literal["percent", "fixed"] | None = None
    discount_value: Money | None = None
    message: str | None = None


# ---------------------------------------------------------------------
# Checkout
# ---------------------------------------------------------------------
class CardCheckoutPayment(BaseModel):
    """Cartao tokenizado por MercadoPago.js; nunca enviar numero/CVV ao backend."""

    model_config = ConfigDict(extra="forbid")

    method: Literal["credit_card", "debit_card"]
    payment_method_id: str = Field(min_length=1, max_length=64)
    token: str = Field(
        min_length=1,
        max_length=512,
        repr=False,
        description="Token de uso unico gerado pelo Card Payment Brick/MercadoPago.js.",
    )
    installments: int = Field(default=1, ge=1, le=24)


class PixCheckoutPayment(BaseModel):
    method: Literal["pix"]


class CheckoutPayerIdentification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["CPF", "CNPJ"]
    number: str = Field(min_length=11, max_length=14, pattern=r"^[0-9]+$")

    @field_validator("number")
    @classmethod
    def _validate_document_length(cls, value: str, info: ValidationInfo) -> str:
        expected_length = 11 if info.data.get("type") == "CPF" else 14
        if len(value) != expected_length:
            raise ValueError("O documento deve ter a quantidade de digitos correspondente ao tipo.")
        return value


class CheckoutPayerAddress(BaseModel):
    model_config = ConfigDict(extra="forbid")

    street_name: str = Field(min_length=1, max_length=160)
    street_number: str = Field(min_length=1, max_length=32)
    zip_code: str = Field(min_length=8, max_length=9)
    neighborhood: str = Field(min_length=1, max_length=120)
    city: str = Field(min_length=1, max_length=120)
    state: str = Field(min_length=2, max_length=2, pattern=r"^[A-Za-z]{2}$")
    complement: str | None = Field(default=None, max_length=120)

    @field_validator("zip_code")
    @classmethod
    def _normalize_zip_code(cls, value: str) -> str:
        normalized = value.replace("-", "").strip()
        if len(normalized) != 8 or not normalized.isdigit():
            raise ValueError("CEP do pagador invalido.")
        return normalized


class CheckoutPayer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    first_name: str | None = Field(default=None, max_length=120)
    last_name: str | None = Field(default=None, max_length=120)
    identification: CheckoutPayerIdentification | None = None
    address: CheckoutPayerAddress | None = None


CheckoutPayment = Annotated[
    CardCheckoutPayment | PixCheckoutPayment,
    Field(discriminator="method"),
]


class CheckoutRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "destination_cep": "01001-000",
                    "shipping_service": "PAC",
                    "payment": {"method": "pix"},
                    "payer": {
                        "email": "comprador-teste@example.com",
                        "first_name": "APRO",
                    },
                }
            ]
        }
    )

    destination_cep: str
    shipping_service: str = Field(
        description="Nome exato de uma modalidade retornada por POST /cart/shipping."
    )
    coupon_code: str | None = Field(default=None, max_length=32)
    payment: CheckoutPayment
    payer: CheckoutPayer

    @field_validator("destination_cep")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return normalize_cep(value)

    @field_validator("coupon_code")
    @classmethod
    def _validate_coupon(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().upper()
        if not COUPON_CODE_RE.match(value):
            raise ValueError("Codigo de cupom invalido.")
        return value

class CheckoutResponse(BaseModel):
    order_id: UUID
    total: Money
    mercadopago_order_id: str
    payment_status: str
    payment_status_detail: str | None = None
    payment_method: str
    transaction_id: str | None = None
    qr_code: str | None = None
    qr_code_base64: str | None = None
    ticket_url: str | None = None
    transaction_security_url: str | None = None


class CheckoutPaymentStatusOut(BaseModel):
    order_id: UUID
    mercadopago_order_id: str
    payment_status: str
    payment_status_detail: str | None = None
    payment_method: str | None = None
    transaction_id: str | None = None
    qr_code: str | None = None
    qr_code_base64: str | None = None
    ticket_url: str | None = None
    transaction_security_url: str | None = None


# ---------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------
OrderStatus = Literal[
    "pending_payment", "paid", "processing", "shipped", "delivered", "cancelled", "returned"
]


class OrderItemOut(BaseModel):
    product_id: UUID
    product_name: str
    unit_price: Money
    quantity: int


class OrderOut(BaseModel):
    id: UUID
    status: OrderStatus
    total: Money
    shipping_price: Money
    destination_cep: str
    tracking_code: str | None = None
    created_at: str
    items: list[OrderItemOut]


class SellerOrderOut(BaseModel):
    id: UUID
    status: OrderStatus
    tracking_code: str | None = None
    created_at: str
    items: list[OrderItemOut]


class OrderStatusUpdateRequest(BaseModel):
    status: OrderStatus
    tracking_code: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=500)


class OrderStatusEvent(BaseModel):
    status: OrderStatus
    tracking_code: str | None = None
    note: str | None = None
    created_at: str
    changed_by: UUID | None = None


class OrderTrackingOut(BaseModel):
    order_id: UUID
    current_status: OrderStatus
    tracking_code: str | None = None
    history: list[OrderStatusEvent]


class ReturnRequestCreate(BaseModel):
    reason: str = Field(min_length=10, max_length=1000)
    kind: Literal["troca", "devolucao"]


class ReturnRequestOut(BaseModel):
    ticket_id: UUID
    order_id: UUID
    status: Literal["aberto", "em_analise", "resolvido"] = "aberto"
