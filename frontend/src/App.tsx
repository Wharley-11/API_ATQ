import BottomDock from "@/components/BottomDock"
import FlyingCartDot from "@/components/FlyingCartDot"
import PageShell from "@/components/PageShell"
import useAppController from "@/hooks/useAppController"
import { BG } from "@/lib/theme"
import AuthScreen from "@/screens/AuthScreen"

export default function App() {
  const app = useAppController()
  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        fontFamily: "'Outfit',sans-serif",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {!app.authenticated ? (
        <AuthScreen onSuccess={app.authenticate} />
      ) : (
        <>
          <div style={{ position: "absolute", inset: 0 }}>
            <PageShell
              nav={app.navigation}
              storePage={app.storePage}
              setStorePage={app.setStorePage}
              storeMode={app.storeMode}
              switchStoreMode={app.switchStoreMode}
              sellerTab={app.sellerTab}
              setSellerTab={app.setSellerTab}
              liked={app.liked}
              toggleLike={app.toggleLike}
              cart={app.cart}
              addToCart={app.addToCart}
              removeFromCart={app.removeFromCart}
              likedProducts={app.likedProducts}
              onSignOut={app.signOut}
            />
          </div>
          <BottomDock
            nav={app.navigation}
            setNav={app.setNavigation}
            setStorePage={app.setStorePage}
            storeMode={app.storeMode}
            sellerTab={app.sellerTab}
            setSellerTab={app.setSellerTab}
            cartCount={app.cartCount}
            cartIconRef={app.cartIconRef}
          />
        </>
      )}
      <FlyingCartDot animation={app.flyAnimation} />
    </div>
  )
}
