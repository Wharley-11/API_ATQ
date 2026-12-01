import { useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import { ORDERS } from "@/features/settings/api/orders"
import type { Order } from "@/features/settings/types"
import { PRODUCTS } from "@/features/store/api/products"
import type { AddToCart } from "@/features/store/types"
import { BG, BORDER, CARD } from "@/lib/theme"
import OrderDetailsScreen from "@/screens/OrderDetailsScreen"

const TABS = ["Todos", "Em andamento", "Entregue", "Cancelado"] as const

export default function OrdersScreen({
  onBack,
  addToCart,
}: {
  onBack: () => void
  addToCart: AddToCart
}) {
  const [tab, setTab] = useState<typeof TABS[number]>("Todos")
  const [selected, setSelected] = useState<Order | null>(null)
  if (selected)
    return (
      <OrderDetailsScreen
        order={selected}
        product={
          PRODUCTS.find((product) => product.name === selected.itemName) ??
          PRODUCTS[0]
        }
        addToCart={addToCart}
        onBack={() => setSelected(null)}
      />
    )

  const filtered =
    tab === "Todos" ? ORDERS : ORDERS.filter((order) => order.status === tab)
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
      <ScreenHeader title="Meus pedidos" onBack={onBack} />
      <div
        style={{ padding: "14px 16px 8px", overflowX: "auto", flexShrink: 0 }}
      >
        <div style={{ display: "flex", gap: 8, width: "max-content" }}>
          {TABS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setTab(item)}
              style={{
                padding: "8px 13px",
                borderRadius: 99,
                border: `1px solid ${tab === item ? "#fff" : BORDER}`,
                background: tab === item ? "#fff" : CARD,
                color: tab === item ? "#0d0d0d" : "#64748b",
                fontFamily: "'Outfit',sans-serif",
                fontSize: 12,
                fontWeight: 650,
                cursor: "pointer",
              }}
            >
              {item}
            </button>
          ))}
        </div>
      </div>
      <div
        style={{
          flex: 1,
          overflowY: "auto",
          padding: "8px 20px 120px",
          display: "flex",
          flexDirection: "column",
          gap: 12,
        }}
      >
        {filtered.map((order) => (
          <button
            key={order.id}
            type="button"
            onClick={() => setSelected(order)}
            style={{
              width: "100%",
              display: "flex",
              gap: 13,
              padding: 13,
              border: `1px solid ${BORDER}`,
              borderRadius: 16,
              background: CARD,
              textAlign: "left",
              cursor: "pointer",
            }}
          >
            <img
              src={order.image}
              alt={order.itemName}
              style={{
                width: 66,
                height: 66,
                borderRadius: 12,
                objectFit: "cover",
              }}
            />
            <span style={{ flex: 1, minWidth: 0 }}>
              <span
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 8,
                }}
              >
                <strong style={{ color: "#e2e8f0", fontSize: 13 }}>
                  {order.id}
                </strong>
                <span
                  style={{
                    padding: "3px 7px",
                    borderRadius: 99,
                    background:
                      order.status === "Entregue"
                        ? "#14532d55"
                        : order.status === "Cancelado"
                          ? "#7f1d1d55"
                          : "#312e8155",
                    color:
                      order.status === "Entregue"
                        ? "#4ade80"
                        : order.status === "Cancelado"
                          ? "#f87171"
                          : "#a5b4fc",
                    fontSize: 9.5,
                    fontWeight: 700,
                  }}
                >
                  {order.status}
                </span>
              </span>
              <span
                style={{
                  display: "block",
                  marginTop: 5,
                  color: "#526174",
                  fontSize: 11,
                }}
              >
                {order.date}
              </span>
              <strong
                style={{
                  display: "block",
                  marginTop: 8,
                  color: "#fff",
                  fontSize: 13,
                }}
              >
                {order.total}
              </strong>
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}
