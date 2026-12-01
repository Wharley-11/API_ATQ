interface MercadoPagoCardFormData {
  token: string

  payment_method_id: string

  installments: number

  payer?: {
    email?: string

    identification?: {
      type?: "CPF" | "CNPJ"

      number?: string
    }
  }
}

interface MercadoPagoCardAdditionalData {
  paymentTypeId: "credit_card" | "debit_card" | "prepaid_card" | string
}

interface MercadoPagoBrickController {
  unmount(): void
}

interface MercadoPagoBricksBuilder {
  create(
    type: "cardPayment",

    containerId: string,

    settings: {
      initialization: {
        amount: number

        payer?: { email: string }
      }

      callbacks: {
        onReady: () => void

        onSubmit: (
          data: MercadoPagoCardFormData,

          additionalData: MercadoPagoCardAdditionalData,
        ) => Promise<void>

        onError: (_error: unknown) => void
      }

      customization: {
        paymentMethods: {
          maxInstallments: number

          types: { included: string[] }
        }

        visual: { style: { theme: "dark" } }
      }
    },
  ): Promise<MercadoPagoBrickController>
}

interface MercadoPagoClient {
  bricks(): MercadoPagoBricksBuilder
}

interface Window {
  MercadoPago?: new (
    publicKey: string,

    options: { locale: "pt-BR" },
  ) => MercadoPagoClient
}
