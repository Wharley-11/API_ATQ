import { useRef, useState } from "react"
import { ACCENT, BORDER, CARD } from "@/lib/theme"
import type { AddToCart, Product } from "@/features/store/types"

export default function ProductCard({
  product,
  liked,
  onLike,
  onAddToCart,
}: {
  product: Product
  liked: boolean
  onLike: () => void
  onAddToCart: AddToCart
}) {
  const [heartAnim, setHeartAnim] = useState(false)
  const bagBtnRef = useRef<HTMLButtonElement>(null)

  const handleLike = () => {
    setHeartAnim(true)
    onLike()
    setTimeout(() => setHeartAnim(false), 400)
  }

  return (
    <div
      style={{
        background: CARD,
        borderRadius: 18,
        overflow: "hidden",
        border: `1px solid ${BORDER}`,
      }}
    >
      <div
        style={{
          position: "relative",
          aspectRatio: "1",
          background: "#181818",
        }}
      >
        <img
          src={product.img}
          alt={product.name}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
        {product.badge && (
          <span
            style={{
              position: "absolute",
              top: 10,
              left: 10,
              background: ACCENT,
              color: "#fff",
              fontSize: 10,
              fontWeight: 700,
              padding: "2px 8px",
              borderRadius: 10,
            }}
          >
            {product.badge}
          </span>
        )}
        <button
          onClick={handleLike}
          style={{
            position: "absolute",
            top: 8,
            right: 8,
            background: "rgba(0,0,0,0.4)",
            backdropFilter: "blur(6px)",
            border: `1px solid rgba(255,255,255,0.1)`,
            borderRadius: "50%",
            width: 30,
            height: 30,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
            padding: 0,
            animation: heartAnim ? "heartPop 0.38s ease both" : undefined,
            transition: "background 0.2s ease",
          }}
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill={liked ? "#ef4444" : "none"}
            stroke={liked ? "#ef4444" : "#aaa"}
            strokeWidth="2"
          >
            <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78L12 21.23l7.78-7.78a5.5 5.5 0 000-7.78z" />
          </svg>
        </button>
      </div>
      <div style={{ padding: "10px 12px 12px" }}>
        <p
          style={{
            margin: 0,
            color: "#555",
            fontSize: 10,
            fontWeight: 600,
            letterSpacing: "0.05em",
            textTransform: "uppercase",
          }}
        >
          {product.brand}
        </p>
        <p
          style={{
            margin: "3px 0 8px",
            color: "#ddd",
            fontSize: 13,
            fontWeight: 600,
            lineHeight: 1.3,
          }}
        >
          {product.name}
        </p>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <span style={{ color: "#fff", fontSize: 13.5, fontWeight: 700 }}>
            {product.priceLabel}
          </span>
          <button
            ref={bagBtnRef}
            onClick={() =>
              bagBtnRef.current && onAddToCart(product, bagBtnRef.current)
            }
            style={{
              background: "#fff",
              border: "none",
              borderRadius: 8,
              padding: "5px 10px",
              fontSize: 11,
              fontWeight: 700,
              cursor: "pointer",
              color: "#0d0d0d",
              transition: "opacity 0.15s ease",
            }}
            onMouseEnter={(e) => (e.currentTarget.style.opacity = "0.85")}
            onMouseLeave={(e) => (e.currentTarget.style.opacity = "1")}
          >
            Adicionar
          </button>
        </div>
      </div>
    </div>
  )
}
