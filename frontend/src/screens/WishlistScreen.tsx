import { useState } from "react"
import PlaceholderPage from "@/components/PlaceholderPage"
import ScreenHeader from "@/components/ScreenHeader"
import { PRODUCTS } from "@/features/store/api/products"
import type { AddToCart } from "@/features/store/types"
import { BG, BORDER, CARD } from "@/lib/theme"

export default function WishlistScreen({
  onBack,
  addToCart,
}: {
  onBack: () => void
  addToCart: AddToCart
}) {
  const [ids, setIds] = useState(() =>
    PRODUCTS.slice(0, 4).map((product) => product.id),
  )
  const products = PRODUCTS.filter((product) => ids.includes(product.id))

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
      <ScreenHeader title="Lista de desejos" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto" }}>
        {products.length === 0 ? (
          <PlaceholderPage
            icon=""
            title="Sua lista está vazia"
            sub="Produtos salvos aparecerão aqui."
          />
        ) : (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 12,
              padding: "18px 20px 120px",
            }}
          >
            {products.map((product) => (
              <article
                key={product.id}
                style={{
                  overflow: "hidden",
                  border: `1px solid ${BORDER}`,
                  borderRadius: 16,
                  background: CARD,
                }}
              >
                <div style={{ position: "relative", aspectRatio: "1" }}>
                  <img
                    src={product.img}
                    alt={product.name}
                    style={{
                      width: "100%",
                      height: "100%",
                      objectFit: "cover",
                    }}
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setIds((current) =>
                        current.filter((id) => id !== product.id),
                      )
                    }
                    aria-label={`Remover ${product.name}`}
                    style={{
                      position: "absolute",
                      top: 8,
                      right: 8,
                      width: 32,
                      height: 32,
                      display: "grid",
                      placeItems: "center",
                      border: "1px solid rgba(255,255,255,.15)",
                      borderRadius: "50%",
                      background: "rgba(0,0,0,.5)",
                      color: "#ef4444",
                      cursor: "pointer",
                    }}
                  >
                    <svg
                      width="16"
                      height="16"
                      viewBox="0 0 24 24"
                      fill="currentColor"
                      stroke="currentColor"
                      strokeWidth="1.8"
                    >
                      <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78L12 21.23l8.84-8.84a5.5 5.5 0 0 0 0-7.78z" />
                    </svg>
                  </button>
                </div>
                <div style={{ padding: 11 }}>
                  <p
                    style={{
                      margin: 0,
                      color: "#d8dee9",
                      fontSize: 12.5,
                      fontWeight: 650,
                    }}
                  >
                    {product.name}
                  </p>
                  <p
                    style={{
                      margin: "5px 0 10px",
                      color: "#fff",
                      fontSize: 13,
                      fontWeight: 700,
                    }}
                  >
                    {product.priceLabel}
                  </p>
                  <button
                    type="button"
                    onClick={(event) => addToCart(product, event.currentTarget)}
                    style={{
                      width: "100%",
                      padding: "8px 4px",
                      border: "none",
                      borderRadius: 9,
                      background: "#fff",
                      color: "#0d0d0d",
                      fontFamily: "'Outfit',sans-serif",
                      fontSize: 10.5,
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    Adicionar ao carrinho
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
