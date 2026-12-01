import { useEffect, useRef, useState } from "react"

const SDK_URL = "https://sdk.mercadopago.com/js/v2"

function loadMercadoPagoSdk() {
  if (window.MercadoPago) return Promise.resolve()

  return new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(
      `script[src="${SDK_URL}"]`,
    )

    if (existing) {
      existing.addEventListener("load", () => resolve(), { once: true })

      existing.addEventListener(
        "error",
        () => reject(new Error("SDK indisponível.")),
        {
          once: true,
        },
      )

      return
    }

    const script = document.createElement("script")

    script.src = SDK_URL

    script.async = true

    script.onload = () => resolve()

    script.onerror = () => reject(new Error("SDK indisponível."))

    document.head.append(script)
  })
}

export default function CardPaymentBrick({
  publicKey,

  amount,

  payerEmail,

  onSubmit,

  onError,
}: {
  publicKey: string

  amount: number

  payerEmail: string

  onSubmit: (
    data: MercadoPagoCardFormData,

    additionalData: MercadoPagoCardAdditionalData,
  ) => Promise<void>

  onError: () => void
}) {
  const [loading, setLoading] = useState(true)

  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true

    let controller: MercadoPagoBrickController | null = null

    async function renderBrick() {
      try {
        await loadMercadoPagoSdk()

        if (!active || !containerRef.current || !window.MercadoPago) return

        const client = new window.MercadoPago(publicKey, { locale: "pt-BR" })

        controller = await client.bricks().create(
          "cardPayment",

          "admin-preview-card-payment",

          {
            initialization: {
              amount,

              payer: { email: payerEmail },
            },

            customization: {
              paymentMethods: {
                maxInstallments: 24,

                types: { included: ["credit_card", "debit_card"] },
              },

              visual: { style: { theme: "dark" } },
            },

            callbacks: {
              onReady: () => {
                if (active) setLoading(false)
              },

              onSubmit,

              onError: () => {
                if (active) {
                  setLoading(false)

                  onError()
                }
              },
            },
          },
        )

        if (!active) controller.unmount()
      } catch {
        if (active) {
          setLoading(false)

          onError()
        }
      }
    }

    setLoading(true)

    void renderBrick()

    return () => {
      active = false

      controller?.unmount()
    }
  }, [amount, onError, onSubmit, payerEmail, publicKey])

  return (
    <div className="preview-stack">
      {loading && <p className="muted">Carregando pagamento seguro...</p>}
      <div id="admin-preview-card-payment" ref={containerRef} />
    </div>
  )
}
