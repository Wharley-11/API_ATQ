import { useEffect, useState } from "react"
import type { CartItem, AddToCart, Product } from "@/features/store/types"
import CartScreen from "@/screens/CartScreen"
import FavoritesScreen from "@/screens/FavoritesScreen"
import HomeScreen from "@/screens/HomeScreen"
import SettingsScreen from "@/screens/SettingsScreen"
import StoreScreen from "@/screens/StoreScreen"
import type { NavTab, StorePage } from "@/types/navigation"

/* ─── PageShell ─────────────────────────────────────────── */
export default function PageShell({
  nav,
  storePage,
  setStorePage,
  liked,
  toggleLike,
  cart,
  addToCart,
  removeFromCart,
  likedProducts,
  onSignOut,
}: {
  nav: NavTab
  storePage: StorePage
  setStorePage: (p: StorePage) => void
  liked: Set<number>
  toggleLike: (id: number) => void
  cart: CartItem[]
  addToCart: AddToCart
  removeFromCart: (id: number) => void
  likedProducts: Product[]
  onSignOut: () => void
}) {
  const [key, setKey] = useState(0)
  const [visible, setVisible] = useState({ nav, storePage })
  useEffect(() => {
    setVisible({ nav, storePage })
    setKey((k) => k + 1)
  }, [nav, storePage])

  return (
    <div
      key={key}
      style={{
        width: "100%",
        height: "100%",
        animation: "fadeSlideUp 0.3s cubic-bezier(0.4,0,0.2,1) both",
      }}
    >
      {visible.nav === "home" && <HomeScreen />}
      {visible.nav === "settings" && (
        <SettingsScreen addToCart={addToCart} onSignOut={onSignOut} />
      )}
      {visible.nav === "store" && visible.storePage === "browse" && (
        <StoreScreen
          liked={liked}
          toggleLike={toggleLike}
          addToCart={addToCart}
          setStorePage={setStorePage}
        />
      )}
      {visible.nav === "store" && visible.storePage === "favorites" && (
        <FavoritesScreen
          likedProducts={likedProducts}
          liked={liked}
          toggleLike={toggleLike}
          addToCart={addToCart}
        />
      )}
      {visible.nav === "store" && visible.storePage === "cart" && (
        <CartScreen cart={cart} removeFromCart={removeFromCart} />
      )}
    </div>
  )
}
