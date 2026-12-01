import ScreenHeader from "@/components/ScreenHeader"
import type { Order } from "@/features/settings/types"
import type { AddToCart, Product } from "@/features/store/types"
import { BG, BORDER, CARD } from "@/lib/theme"

export default function OrderDetailsScreen({
  order,
  product,
  addToCart,
  onBack,
}: {
  order: Order
  product: Product
  addToCart: AddToCart
  onBack: () => void
}) {
  const timeline =
    order.status === "Cancelado"
      ? ["Pedido confirmado", "Cancelamento concluído"]
      : [
          "Pedido confirmado",
          "Pagamento aprovado",
          "Em separação",
          ...(order.status === "Entregue" ? ["Enviado", "Entregue"] : []),
        ]

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        display: "flex",
        flexDirection: "column",
      }}
    >
      <ScreenHeader title={`Pedido ${order.id}`} onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "20px 20px 120px" }}>
        <section
          style={{
            display: "flex",
            gap: 14,
            padding: 14,
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            background: CARD,
          }}
        >
          <img
            src={order.image}
            alt={order.itemName}
            style={{
              width: 72,
              height: 72,
              borderRadius: 12,
              objectFit: "cover",
            }}
          />
          <div>
            <p
              style={{
                margin: 0,
                color: "#e2e8f0",
                fontSize: 14,
                fontWeight: 700,
              }}
            >
              {order.itemName}
            </p>
            <p style={{ margin: "5px 0 0", color: "#64748b", fontSize: 12 }}>
              1 item · Tamanho padrão
            </p>
            <p
              style={{
                margin: "10px 0 0",
                color: "#fff",
                fontSize: 14,
                fontWeight: 700,
              }}
            >
              {order.total}
            </p>
          </div>
        </section>

        {[
          [
            "Endereço de entrega",
            "Casa · Rua Lauro Linhares, 123\nFlorianópolis, SC · 88036-001",
          ],
          ["Forma de pagamento", "Cartão de crédito · final 4291"],
        ].map(([title, value]) => (
          <section
            key={title}
            style={{
              marginTop: 16,
              padding: 16,
              border: `1px solid ${BORDER}`,
              borderRadius: 16,
              background: CARD,
            }}
          >
            <h2 style={{ margin: "0 0 8px", color: "#fff", fontSize: 14 }}>
              {title}
            </h2>
            <p
              style={{
                margin: 0,
                whiteSpace: "pre-line",
                color: "#64748b",
                fontSize: 12.5,
                lineHeight: 1.6,
              }}
            >
              {value}
            </p>
          </section>
        ))}

        <section
          style={{
            marginTop: 16,
            padding: 16,
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            background: CARD,
          }}
        >
          <h2 style={{ margin: "0 0 16px", color: "#fff", fontSize: 14 }}>
            Rastreamento
          </h2>
          {timeline.map((step, index) => (
            <div
              key={step}
              style={{
                position: "relative",
                display: "flex",
                gap: 12,
                minHeight: 42,
              }}
            >
              <div
                style={{
                  width: 10,
                  height: 10,
                  marginTop: 3,
                  borderRadius: "50%",
                  background:
                    order.status === "Cancelado" ? "#ef4444" : "rgb(63,59,202)",
                  zIndex: 1,
                }}
              />
              {index < timeline.length - 1 && (
                <div
                  style={{
                    position: "absolute",
                    left: 4,
                    top: 12,
                    bottom: -2,
                    width: 2,
                    background: BORDER,
                  }}
                />
              )}
              <span style={{ color: "#94a3b8", fontSize: 12.5 }}>{step}</span>
            </div>
          ))}
        </section>

        <button
          type="button"
          onClick={(event) => addToCart(product, event.currentTarget)}
          style={{
            width: "100%",
            marginTop: 20,
            padding: 15,
            border: "none",
            borderRadius: 14,
            background: "#fff",
            color: "#0d0d0d",
            fontFamily: "'Outfit',sans-serif",
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          Comprar novamente
        </button>
      </div>
    </div>
  )
}
