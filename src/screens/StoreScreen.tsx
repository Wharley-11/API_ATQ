import IconButton from "@/components/IconButton"
import PlaceholderPage from "@/components/PlaceholderPage"
import SlidingPillMenu from "@/components/SlidingPillMenu"
import ProductCard from "@/features/store/components/ProductCard"
import { CATEGORIES } from "@/features/store/api/categories"
import useProductFilters from "@/features/store/hooks/useProductFilters"
import type { AddToCart } from "@/features/store/types"
import { BG, BORDER, CARD, SAFE_T } from "@/lib/theme"
import type { StorePage } from "@/types/navigation"

export default function StoreScreen({
  liked,
  toggleLike,
  addToCart,
  setStorePage,
  onSwitchToSeller,
}: {
  liked: Set<number>
  toggleLike: (id: number) => void
  addToCart: AddToCart
  setStorePage: (p: StorePage) => void
  onSwitchToSeller: () => void
}) {
  const {
    category: cat,
    setCategory: setCat,
    search,
    setSearch,
    searchFocused: sfocused,
    setSearchFocused: setSfocused,
    filteredProducts: filtered,
  } = useProductFilters()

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
      {/* Header */}
      <div
        style={{
          paddingTop: `calc(${SAFE_T} + 16px)`,
          padding: `calc(${SAFE_T} + 16px) 20px 0 20px`,
          flexShrink: 0,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            marginBottom: 16,
          }}
        >
          <div>
            <h2
              style={{
                margin: 0,
                color: "#fff",
                fontSize: 22,
                fontWeight: 700,
                letterSpacing: "-0.02em",
              }}
            >
              Loja
            </h2>
            <p style={{ margin: "2px 0 0", color: "#444", fontSize: 13 }}>
              Descubra produtos incríveis
            </p>
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              onClick={onSwitchToSeller}
              style={{
                height: 40,
                padding: "0 14px",
                borderRadius: 12,
                border: `1px solid ${BORDER}`,
                background: "#fff",
                color: BG,
                fontFamily: "'Outfit',sans-serif",
                fontSize: 12,
                fontWeight: 700,
                cursor: "pointer",
              }}
            >
              Vender
            </button>
            <IconButton onClick={() => setStorePage("favorites")}>
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z" />
              </svg>
            </IconButton>
            <IconButton onClick={() => setStorePage("cart")}>
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="9" cy="21" r="1" />
                <circle cx="20" cy="21" r="1" />
                <path d="M1 1h4l2.68 13.39a2 2 0 002 1.61h9.72a2 2 0 001.97-1.67L23 6H6" />
              </svg>
            </IconButton>
          </div>
        </div>

        {/* Search */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            background: CARD,
            border: `1.5px solid ${sfocused ? "#333" : BORDER}`,
            borderRadius: 14,
            padding: "11px 16px",
            marginBottom: 16,
            transition: "border-color 0.2s ease",
          }}
        >
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#555"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onFocus={() => setSfocused(true)}
            onBlur={() => setSfocused(false)}
            placeholder="Buscar produtos, marcas..."
            style={{
              flex: 1,
              background: "transparent",
              border: "none",
              outline: "none",
              color: "#e8e8e8",
              fontSize: 14,
              fontFamily: "'Outfit',sans-serif",
            }}
          />
        </div>

        {/* Category pills — same sliding pill style */}
        <div style={{ marginBottom: 16 }}>
          <SlidingPillMenu
            items={CATEGORIES.map((c) => ({ key: c, label: c }))}
            active={cat}
            onSelect={setCat}
          />
        </div>
      </div>

      {/* Banner */}
      <div
        style={{
          margin: "0 20px 16px",
          borderRadius: 20,
          overflow: "hidden",
          position: "relative",
          height: 130,
          background: "#1a1a1a",
          flexShrink: 0,
        }}
      >
        <img
          src="https://images.unsplash.com/photo-1558769132-cb1aea458c5e?w=800&h=260&fit=crop&auto=format"
          alt="banner"
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(90deg,rgba(0,0,0,0.82) 0%,transparent 70%)",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            padding: "16px 20px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "flex-end",
          }}
        >
          <span
            style={{
              color: "#aaa",
              fontSize: 10,
              fontWeight: 600,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
            }}
          >
            Oferta especial
          </span>
          <h3
            style={{
              margin: "3px 0 0",
              color: "#fff",
              fontSize: 16,
              fontWeight: 700,
            }}
          >
            Até 40% off em Eletrônicos
          </h3>
        </div>
      </div>

      {/* Grid */}
      <div style={{ flex: 1, overflowY: "auto" }}>
        {filtered.length === 0 ? (
          <PlaceholderPage
            icon="🔍"
            title="Sem resultados"
            sub="Tente outro filtro ou busca."
          />
        ) : (
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 12,
              padding: "0 20px 120px",
            }}
          >
            {filtered.map((p) => (
              <ProductCard
                key={p.id}
                product={p}
                liked={liked.has(p.id)}
                onLike={() => toggleLike(p.id)}
                onAddToCart={addToCart}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
