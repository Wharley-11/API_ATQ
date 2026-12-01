import { useCallback, useEffect, useState } from "react"

import type { FormEvent } from "react"

import {
  apiRequest,
  getCart,
  getPreviewConfig,
  getProducts,
  type Cart,
  type CheckoutResult,
  type CouponResult,
  type ProductPage,
  type ShippingQuote,
} from "../api"

import type { Product } from "../types"

import CardPaymentBrick from "./CardPaymentBrick"

const money = (value: string | number) =>
  new Intl.NumberFormat("pt-BR", {
    style: "currency",

    currency: "BRL",
  }).format(Number(value))

export default function MarketplacePage({
  onCartCountChange,
  onSwitchToSeller,
}: {
  onCartCountChange?: (count: number) => void
  onSwitchToSeller: () => void
}) {
  const [products, setProducts] = useState<Product[]>([])

  const [nextCursor, setNextCursor] = useState<string | null>(null)

  const [cart, setCart] = useState<Cart>({ items: [], subtotal: 0 })

  const [shipping, setShipping] = useState<ShippingQuote | null>(null)

  const [selectedShipping, setSelectedShipping] = useState("")

  const [couponCode, setCouponCode] = useState("")

  const [coupon, setCoupon] = useState<CouponResult | null>(null)

  const [cep, setCep] = useState("")

  const [email, setEmail] = useState("")

  const [checkout, setCheckout] = useState<CheckoutResult | null>(null)

  const [paymentMethod, setPaymentMethod] = useState<"pix" | "card">("pix")

  const [mercadoPagoPublicKey, setMercadoPagoPublicKey] =
    useState<string | null>(null)

  const [notice, setNotice] = useState("")

  const [error, setError] = useState("")

  const [busy, setBusy] = useState(false)

  const reload = useCallback(async () => {
    setError("")

    try {
      const [catalog, currentCart] = await Promise.all([getProducts(), getCart()])

      setProducts(catalog.items)

      setNextCursor(catalog.next_cursor)

      setCart(currentCart)

    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível carregar o marketplace.",
      )
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  useEffect(() => {
    onCartCountChange?.(
      cart.items.reduce((count, item) => count + item.quantity, 0),
    )
  }, [cart, onCartCountChange])

  useEffect(() => {
    let active = true

    getPreviewConfig()

      .then(({ mercadoPagoPublicKey: key }) => {
        if (active) setMercadoPagoPublicKey(key)
      })

      .catch(() => {
        if (active)
          setError("Não foi possível carregar a configuração do checkout.")
      })

    return () => {
      active = false
    }
  }, [])

  async function runAction(
    action: () => Promise<void>,
    successMessage?: string,
  ) {
    setBusy(true)

    setError("")

    setNotice("")

    try {
      await action()

      if (successMessage) setNotice(successMessage)
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível concluir a operação.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function loadMore() {
    if (!nextCursor) return

    const page: ProductPage = await getProducts(nextCursor)

    setProducts((current) => [...current, ...page.items])

    setNextCursor(page.next_cursor)
  }

  async function addToCart(product: Product) {
    await runAction(async () => {
      await apiRequest("/cart/items", {
        method: "POST",

        body: JSON.stringify({ product_id: product.id, quantity: 1 }),
      })

      setCart(await getCart())

      setShipping(null)

      setCoupon(null)

      setCheckout(null)
    }, "Produto adicionado ao carrinho.")
  }

  async function changeQuantity(itemId: string, quantity: number) {
    if (quantity < 1) return

    await runAction(async () => {
      await apiRequest(`/cart/items/${encodeURIComponent(itemId)}`, {
        method: "PATCH",

        body: JSON.stringify({ quantity }),
      })

      setCart(await getCart())

      setShipping(null)

      setCoupon(null)

      setCheckout(null)
    })
  }

  async function removeCartItem(itemId: string) {
    await runAction(async () => {
      await apiRequest(`/cart/items/${encodeURIComponent(itemId)}`, {
        method: "DELETE",
      })

      setCart(await getCart())

      setShipping(null)

      setCoupon(null)

      setCheckout(null)
    })
  }

  async function quoteShipping(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    await runAction(async () => {
      const result = await apiRequest<ShippingQuote>("/cart/shipping", {
        method: "POST",

        body: JSON.stringify({ destination_cep: cep }),
      })

      setShipping(result)

      setSelectedShipping(result.options[0]?.service_name ?? "")
    })
  }

  async function checkCoupon() {
    if (!couponCode.trim()) return

    await runAction(async () => {
      const result = await apiRequest<CouponResult>(
        `/cart/cupom/${encodeURIComponent(couponCode.trim())}`,
      )

      setCoupon(result)
    })
  }

  async function submitCheckout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (paymentMethod !== "pix") return

    if (!selectedShipping) {
      setError("Consulte e selecione uma opção de frete antes do checkout.")

      return
    }

    await runAction(async () => {
      const key = crypto.randomUUID()

      const result = await apiRequest<CheckoutResult>("/checkout", {
        method: "POST",

        headers: { "Idempotency-Key": key },

        body: JSON.stringify({
          destination_cep: cep,

          shipping_service: selectedShipping,

          coupon_code: coupon?.valid ? coupon.code : null,

          payment: { method: "pix" },

          payer: { email },
        }),
      })

      setCheckout(result)

      setCart(await getCart())
    }, "Checkout enviado para a API.")
  }

  const shippingPrice =
    shipping?.options.find((option) => option.service_name === selectedShipping)
      ?.price ?? 0

  const couponDiscount =
    coupon?.valid && coupon.discount_value !== null
      ? coupon.discount_type === "percent"
        ? Math.round(
            (Number(cart.subtotal) * Number(coupon.discount_value) +
              Number.EPSILON) *
              100,
          ) / 100
        : Math.min(Number(coupon.discount_value), Number(cart.subtotal))
      : 0

  const checkoutTotal = Math.max(
    0,

    Math.round(
      (Number(cart.subtotal) -
        couponDiscount +
        Number(shippingPrice) +
        Number.EPSILON) *
        100,
    ) / 100,
  )

  const payerEmailIsValid = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)

  const submitCardCheckout = useCallback(
    async (
      cardData: MercadoPagoCardFormData,

      additionalData: MercadoPagoCardAdditionalData,
    ) => {
      setBusy(true)

      setError("")

      setNotice("")

      try {
        const method = additionalData.paymentTypeId

        if (method !== "credit_card" && method !== "debit_card") {
          throw new Error("Tipo de cartão não permitido.")
        }

        const result = await apiRequest<CheckoutResult>("/checkout", {
          method: "POST",

          headers: { "Idempotency-Key": crypto.randomUUID() },

          body: JSON.stringify({
            destination_cep: cep,

            shipping_service: selectedShipping,

            coupon_code: coupon?.valid ? coupon.code : null,

            payment: {
              method,

              payment_method_id: cardData.payment_method_id,

              token: cardData.token,

              installments: cardData.installments,
            },

            payer: {
              email: cardData.payer?.email || email,

              ...(cardData.payer?.identification?.type &&
              cardData.payer.identification.number
                ? {
                    identification: {
                      type: cardData.payer.identification.type,

                      number: cardData.payer.identification.number,
                    },
                  }
                : {}),
            },
          }),
        })

        setCheckout(result)

        setCart(await getCart())

        setNotice("Checkout com cartão enviado para a API.")
      } catch (reason) {
        setError(
          reason instanceof Error
            ? reason.message
            : "Não foi possível processar o pagamento.",
        )

        throw reason
      } finally {
        setBusy(false)
      }
    },

    [cep, coupon, email, selectedShipping],
  )

  const cardBrickError = useCallback(() => {
    setError("Não foi possível carregar ou validar o formulário de cartão.")
  }, [])

  return (
    <section className="preview-stack">
      <div className="preview-panel">
        <div className="admin-marketplace-heading">
          <div>
            <h2>Marketplace</h2>
            <p className="muted">
              Catálogo, carrinho, frete, cupons e checkout são carregados da API.
            </p>
          </div>
          <button
            className="button-secondary"
            onClick={onSwitchToSeller}
            type="button"
          >
            Minha loja
          </button>
        </div>
        {error && <p className="preview-notice error">{error}</p>}
        {notice && <p className="preview-notice">{notice}</p>}
        <div className="preview-grid">
          {products.map((product) => (
            <article className="preview-card" key={product.id}>
              {product.image_url && (
                <img src={product.image_url} alt="" loading="lazy" />
              )}
              <div className="preview-card-body">
                <h3>{product.name}</h3>
                <p>{product.brand || "Alcateia"}</p>
                <p>
                  <strong>{money(product.price)}</strong>
                  {" · "}
                  {product.stock} em estoque
                </p>
                <button
                  className="button-primary"
                  disabled={busy || !product.active || product.stock < 1}
                  onClick={() => void addToCart(product)}
                  type="button"
                >
                  Adicionar ao carrinho
                </button>
              </div>
            </article>
          ))}
        </div>
        {nextCursor && (
          <p>
            <button
              className="button-secondary"
              disabled={busy}
              onClick={() => void runAction(loadMore)}
              type="button"
            >
              Carregar mais produtos
            </button>
          </p>
        )}
      </div>

      <div className="preview-panel">
        <h2>Carrinho</h2>
        {cart.items.length === 0 ? (
          <p className="muted">O carrinho está vazio.</p>
        ) : (
          <div className="preview-stack">
            {cart.items.map((item) => (
              <div className="preview-row" key={item.id}>
                <div>
                  <strong>{item.product_name}</strong>
                  <div className="muted">
                    {money(item.unit_price)} por unidade · subtotal{" "}
                    {money(item.subtotal)}
                  </div>
                </div>
                <div className="preview-actions">
                  <button
                    className="button-secondary"
                    disabled={busy || item.quantity <= 1}
                    onClick={() =>
                      void changeQuantity(item.id, item.quantity - 1)
                    }
                    type="button"
                  >
                    −
                  </button>
                  <span>{item.quantity}</span>
                  <button
                    className="button-secondary"
                    disabled={busy || item.quantity >= 99}
                    onClick={() =>
                      void changeQuantity(item.id, item.quantity + 1)
                    }
                    type="button"
                  >
                    +
                  </button>
                  <button
                    className="button-danger"
                    disabled={busy}
                    onClick={() => void removeCartItem(item.id)}
                    type="button"
                  >
                    Remover
                  </button>
                </div>
              </div>
            ))}
            <strong>Total parcial: {money(cart.subtotal)}</strong>
          </div>
        )}
      </div>

      <div className="preview-panel">
        <h2>Frete, cupom e checkout</h2>
        <form className="preview-form" onSubmit={quoteShipping}>
          <label>
            CEP de entrega
            <input
              autoComplete="postal-code"
              inputMode="numeric"
              maxLength={9}
              onChange={(event) => {
                setCep(event.target.value)

                setShipping(null)

                setSelectedShipping("")

                setCheckout(null)
              }}
              placeholder="00000-000"
              required
              value={cep}
            />
          </label>
          <button className="button-secondary" disabled={busy} type="submit">
            Consultar frete
          </button>
        </form>

        {shipping && (
          <div className="preview-stack" style={{ marginTop: 16 }}>
            <p className="muted">
              {shipping.address_summary || shipping.destination_cep}
            </p>
            <label className="preview-form">
              Serviço de entrega
              <select
                onChange={(event) => setSelectedShipping(event.target.value)}
                value={selectedShipping}
              >
                {shipping.options.map((option) => (
                  <option key={option.service_name} value={option.service_name}>
                    {option.carrier} · {option.service_name} ·{" "}
                    {money(option.price)} · {option.delivery_days} dias
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}

        <div className="preview-actions" style={{ marginTop: 18 }}>
          <input
            aria-label="Cupom"
            onChange={(event) => {
              setCouponCode(event.target.value)

              setCoupon(null)

              setCheckout(null)
            }}
            placeholder="Código de cupom"
            value={couponCode}
          />
          <button
            className="button-secondary"
            disabled={busy || !couponCode.trim()}
            onClick={() => void checkCoupon()}
            type="button"
          >
            Validar cupom
          </button>
          {coupon && (
            <span className="preview-pill">
              {coupon.valid
                ? coupon.message || "Cupom válido"
                : "Cupom inválido"}
            </span>
          )}
        </div>

        <form
          className="preview-form"
          onSubmit={submitCheckout}
          style={{ marginTop: 18 }}
        >
          <label>
            E-mail do pagador
            <input
              autoComplete="email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <label>
            Forma de pagamento
            <select
              onChange={(event) =>
                setPaymentMethod(event.target.value as "pix" | "card")
              }
              value={paymentMethod}
            >
              <option value="pix">Pix</option>
              <option value="card">Cartão de crédito ou débito</option>
            </select>
          </label>
          {paymentMethod === "pix" && (
            <p className="muted">
              O pagamento Pix é processado pelo Mercado Pago.
            </p>
          )}
          <button
            className="button-primary"
            disabled={
              busy || cart.items.length === 0 || paymentMethod !== "pix"
            }
            type="submit"
          >
            Criar pedido Pix
          </button>
        </form>
        {paymentMethod === "card" && !mercadoPagoPublicKey && (
          <p className="preview-notice error">
            Checkout com cartão indisponível: configure MP_PUBLIC_KEY no serviço
            da prévia.
          </p>
        )}
        {paymentMethod === "card" &&
          mercadoPagoPublicKey &&
          selectedShipping &&
          payerEmailIsValid &&
          checkoutTotal > 0 &&
          !checkout && (
            <div className="preview-stack" style={{ marginTop: 18 }}>
              <p className="muted">Total estimado: {money(checkoutTotal)}</p>
              <p className="muted">
                Os dados do cartão são coletados pelo Brick oficial do Mercado
                Pago; o número completo e o CVV não passam pela API.
              </p>
              <CardPaymentBrick
                amount={checkoutTotal}
                onError={cardBrickError}
                onSubmit={submitCardCheckout}
                payerEmail={email}
                publicKey={mercadoPagoPublicKey}
              />
            </div>
          )}
        {checkout && (
          <div className="preview-notice" style={{ marginTop: 16 }}>
            <strong>Pedido {checkout.order_id}</strong>
            <p>
              Total: {money(checkout.total)} · pagamento:{" "}
              {checkout.payment_status}
            </p>
            {checkout.qr_code_base64 && (
              <img
                alt="QR Code Pix"
                src={
                  checkout.qr_code_base64.startsWith("data:")
                    ? checkout.qr_code_base64
                    : `data:image/png;base64,${checkout.qr_code_base64}`
                }
                style={{ width: 220, maxWidth: "100%" }}
              />
            )}
            {checkout.qr_code && <p>{checkout.qr_code}</p>}
            {checkout.ticket_url && (
              <p>
                <a href={checkout.ticket_url} rel="noreferrer" target="_blank">
                  Abrir pagamento
                </a>
              </p>
            )}
          </div>
        )}
      </div>

    </section>
  )
}
