import PlaceholderPage from "@/components/PlaceholderPage"
import ProductCard from "@/features/store/components/ProductCard"
import type { AddToCart, Product } from "@/features/store/types"
import { BG, SAFE_T } from "@/lib/theme"

export default function FavoritesScreen({
  likedProducts,
  liked,
  toggleLike,
  addToCart,
}: {
  likedProducts: Product[]
  liked: Set<number>
  toggleLike: (id: number) => void
  addToCart: AddToCart
}) {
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
          Favoritos
        </h2>
        <p style={{ margin: "4px 0 0", color: "#444", fontSize: 13 }}>
          {likedProducts.length} {likedProducts.length === 1 ? "item" : "itens"}{" "}
          curtidos
        </p>
      </div>
      <div style={{ flex: 1, overflowY: "auto" }}>
        {likedProducts.length === 0 ? (
          <PlaceholderPage
            icon="❤️"
            title="Nenhum favorito"
            sub="Curta produtos na loja para vê-los aqui."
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
            {likedProducts.map((p) => (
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
