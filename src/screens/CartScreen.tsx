import PlaceholderPage from "@/components/PlaceholderPage"
import type { CartItem } from "@/features/store/types"
import { BG, BORDER, CARD, SAFE_T } from "@/lib/theme"

/* ─── CART ──────────────────────────────────────────────── */
export default function CartScreen({
  cart,
  removeFromCart,
}: {
  cart: CartItem[]
  removeFromCart: (id: number) => void
}) {
  const subtotal = cart.reduce((s, i) => s + i.product.price * i.qty, 0)
  const frete = cart.length > 0 ? 19.9 : 0
  const total = subtotal + frete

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
      <div
        style={{
          paddingTop: `calc(${SAFE_T} + 16px)`,
          padding: `calc(${SAFE_T} + 16px) 20px 16px 20px`,
          flexShrink: 0,
        }}
      >
        <h2
          style={{
            margin: 0,
            color: "#fff",
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "-0.02em",
          }}
        >
          Sacola
        </h2>
        <p style={{ margin: "4px 0 0", color: "#444", fontSize: 13 }}>
          {cart.reduce((s, i) => s + i.qty, 0)}{" "}
          {cart.reduce((s, i) => s + i.qty, 0) === 1 ? "item" : "itens"}
        </p>
      </div>

      <div style={{ flex: 1, overflowY: "auto" }}>
        {cart.length === 0 ? (
          <PlaceholderPage
            icon=""
            title="Sacola vazia :'("
            sub="Adicione produtos com o botão Adicionar."
          />
        ) : (
          <div
            style={{
              padding: "0 20px",
              display: "flex",
              flexDirection: "column",
              gap: 12,
            }}
          >
            {cart.map(({ product, qty }) => (
              <div
                key={product.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 14,
                  background: CARD,
                  border: `1px solid ${BORDER}`,
                  borderRadius: 16,
                  padding: "12px 14px",
                }}
              >
                <img
                  src={product.img}
                  alt={product.name}
                  style={{
                    width: 60,
                    height: 60,
                    borderRadius: 12,
                    objectFit: "cover",
                    flexShrink: 0,
                  }}
                />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <p
                    style={{
                      margin: 0,
                      color: "#555",
                      fontSize: 10,
                      fontWeight: 600,
                      textTransform: "uppercase",
                      letterSpacing: "0.05em",
                    }}
                  >
                    {product.brand}
                  </p>
                  <p
                    style={{
                      margin: "2px 0 4px",
                      color: "#ddd",
                      fontSize: 13,
                      fontWeight: 600,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {product.name}
                  </p>
                  <div
                    style={{ display: "flex", alignItems: "center", gap: 8 }}
                  >
                    <span
                      style={{
                        background: "#1a1a1a",
                        border: `1px solid ${BORDER}`,
                        borderRadius: 8,
                        padding: "2px 10px",
                        color: "#888",
                        fontSize: 12,
                        fontWeight: 600,
                      }}
                    >
                      {qty}×
                    </span>
                    <span
                      style={{ color: "#fff", fontSize: 13, fontWeight: 700 }}
                    >
                      {product.priceLabel}
                    </span>
                  </div>
                </div>
                <button
                  onClick={() => removeFromCart(product.id)}
                  style={{
                    background: "none",
                    border: "none",
                    cursor: "pointer",
                    color: "#333",
                    padding: 4,
                    transition: "color 0.15s ease",
                    flexShrink: 0,
                  }}
                  onMouseEnter={(e) => (e.currentTarget.style.color = "#888")}
                  onMouseLeave={(e) => (e.currentTarget.style.color = "#333")}
                >
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                  >
                    <polyline points="3 6 5 6 21 6" />
                    <path d="M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6" />
                    <path d="M10 11v6M14 11v6" />
                    <path d="M9 6V4h6v2" />
                  </svg>
                </button>
              </div>
            ))}

            {/* Summary */}
            <div
              style={{
                background: CARD,
                border: `1px solid ${BORDER}`,
                borderRadius: 16,
                padding: "16px",
                marginTop: 8,
              }}
            >
              {[
                ["Subtotal", `R$ ${subtotal.toFixed(2).replace(".", ",")}`],
                ["Frete", `R$ ${frete.toFixed(2).replace(".", ",")}`],
              ].map(([lbl, val]) => (
                <div
                  key={lbl}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    marginBottom: 10,
                  }}
                >
                  <span style={{ color: "#555", fontSize: 13 }}>{lbl}</span>
                  <span style={{ color: "#aaa", fontSize: 13 }}>{val}</span>
                </div>
              ))}
              <div
                style={{ height: 1, background: BORDER, margin: "4px 0 12px" }}
              />
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                <span style={{ color: "#fff", fontSize: 15, fontWeight: 700 }}>
                  Total
                </span>
                <span style={{ color: "#fff", fontSize: 15, fontWeight: 700 }}>
                  R$ {total.toFixed(2).replace(".", ",")}
                </span>
              </div>
            </div>

            <button
              style={{
                width: "100%",
                padding: "15px 0",
                background: "#fff",
                color: "#0d0d0d",
                border: "none",
                borderRadius: 14,
                fontFamily: "'Outfit',sans-serif",
                fontSize: 15,
                fontWeight: 700,
                cursor: "pointer",
                transition: "opacity 0.15s ease",
                marginBottom: 24,
              }}
              onMouseEnter={(e) => (e.currentTarget.style.opacity = "0.88")}
              onMouseLeave={(e) => (e.currentTarget.style.opacity = "1")}
            >
              Finalizar compra
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
