import type { ReactElement, RefObject } from "react"
import { ACCENT, PILL, SAFE_B } from "@/lib/theme"
import type {
  NavTab,
  SellerTab,
  StoreMode,
  StorePage,
} from "@/types/navigation"

interface NavigationItem {
  key: NavTab
  label: string
}

const NAV_ITEMS: NavigationItem[] = [
  { key: "store", label: "Loja" },
  { key: "home", label: "Início" },
  { key: "settings", label: "Config" },
]

/* ─── Bottom Dock ───────────────────────────────────────── */
export default function BottomDock({
  nav,
  setNav,
  setStorePage,
  storeMode,
  sellerTab,
  setSellerTab,
  cartCount,
  cartIconRef,
}: {
  nav: NavTab
  setNav: (n: NavTab) => void
  setStorePage: (p: StorePage) => void
  storeMode: StoreMode
  sellerTab: SellerTab
  setSellerTab: (tab: SellerTab) => void
  cartCount: number
  cartIconRef: RefObject<HTMLDivElement | null>
}) {
  if (storeMode === "seller") {
    return <SellerDock active={sellerTab} onSelect={setSellerTab} />
  }

  const icons: Record<NavTab, ReactElement> = {
    store: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z" />
        <line x1="3" y1="6" x2="21" y2="6" />
        <path d="M16 10a4 4 0 01-8 0" />
      </svg>
    ),
    home: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z" />
        <polyline points="9 22 9 12 15 12 15 22" />
      </svg>
    ),
    settings: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="12" cy="12" r="3" />
        <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z" />
      </svg>
    ),
  }
  const activeIdx = NAV_ITEMS.findIndex((i) => i.key === nav)

  return (
    <div
      style={{
        position: "fixed",
        bottom: 0,
        left: 0,
        right: 0,
        zIndex: 200,
        display: "flex",
        justifyContent: "center",
        alignItems: "flex-end",
        paddingBottom: `calc(${SAFE_B} + 20px)`,
        paddingTop: 8,
        background: "transparent",
        pointerEvents: "none",
      }}
    >
      <div
        ref={cartIconRef}
        style={{
          position: "relative",
          display: "flex",
          alignItems: "center",
          background: PILL,
          border: `1px solid #272727`,
          borderRadius: 28,
          padding: "5px",
          boxShadow: "0 8px 40px rgba(0,0,0,0.7)",
          pointerEvents: "all",
        }}
      >
        {/* sliding indicator */}
        <div
          style={{
            position: "absolute",
            top: 5,
            bottom: 5,
            left: `calc(5px + ${activeIdx} * (100% - 10px) / ${NAV_ITEMS.length})`,
            width: `calc((100% - 10px) / ${NAV_ITEMS.length})`,
            background: "#fff",
            borderRadius: 22,
            transition: "left 0.3s cubic-bezier(0.4,0,0.2,1)",
            pointerEvents: "none",
          }}
        />
        {NAV_ITEMS.map(({ key, label }) => {
          const active = nav === key
          return (
            <button
              key={key}
              onClick={() => {
                setNav(key)
                if (key === "store") setStorePage("browse")
              }}
              style={{
                position: "relative",
                zIndex: 1,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 3,
                background: "transparent",
                border: "none",
                borderRadius: 22,
                padding: "9px 22px",
                cursor: "pointer",
                color: active ? "#0d0d0d" : "#555",
                transition: "color 0.25s ease",
                fontFamily: "'Outfit',sans-serif",
              }}
            >
              <div style={{ position: "relative" }}>
                {icons[key]}
                {key === "store" && cartCount > 0 && (
                  <span
                    style={{
                      position: "absolute",
                      top: -5,
                      right: -7,
                      background: ACCENT,
                      color: "#fff",
                      fontSize: 9,
                      fontWeight: 700,
                      width: 16,
                      height: 16,
                      borderRadius: "50%",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      animation: "badgePop 0.3s ease both",
                    }}
                  >
                    {cartCount}
                  </span>
                )}
              </div>
              <span
                style={{
                  fontSize: 10,
                  fontWeight: active ? 700 : 500,
                  letterSpacing: "0.03em",
                }}
              >
                {label}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}

interface SellerNavigationItem {
  key: SellerTab
  label: string
  icon: ReactElement
}

const SELLER_ITEMS: SellerNavigationItem[] = [
  {
    key: "summary",
    label: "Resumo",
    icon: <path d="M4 19V9m6 10V5m6 14v-7m4 7H2" />,
  },
  {
    key: "products",
    label: "Produtos",
    icon: (
      <>
        <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4z" />
        <path d="M3 6h18M9 10a3 3 0 006 0" />
      </>
    ),
  },
  {
    key: "orders",
    label: "Pedidos",
    icon: (
      <>
        <path d="M6 2h12v20l-3-2-3 2-3-2-3 2z" />
        <path d="M9 7h6M9 11h6" />
      </>
    ),
  },
  {
    key: "profile",
    label: "Perfil",
    icon: (
      <>
        <circle cx="12" cy="8" r="4" />
        <path d="M4 22a8 8 0 0116 0" />
      </>
    ),
  },
]

function SellerDock({
  active,
  onSelect,
}: {
  active: SellerTab
  onSelect: (tab: SellerTab) => void
}) {
  const activeIdx = SELLER_ITEMS.findIndex((item) => item.key === active)
  return (
    <div
      style={{
        position: "fixed",
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 200,
        display: "flex",
        justifyContent: "center",
        padding: `8px 14px calc(${SAFE_B} + 20px)`,
        pointerEvents: "none",
      }}
    >
      <nav
        style={{
          width: "min(96%, 440px)",
          position: "relative",
          display: "flex",
          padding: 5,
          border: "1px solid #272747",
          borderRadius: 28,
          background: PILL,
          boxShadow: "0 8px 40px rgba(0,0,0,.7)",
          pointerEvents: "all",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 5,
            bottom: 5,
            left: `calc(5px + ${activeIdx} * (100% - 10px) / 4)`,
            width: "calc((100% - 10px) / 4)",
            borderRadius: 22,
            background: "#7c3aed",
            transition: "left .3s cubic-bezier(.4,0,.2,1)",
          }}
        />
        {SELLER_ITEMS.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => onSelect(item.key)}
            style={{
              flex: 1,
              zIndex: 1,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 3,
              padding: "9px 5px",
              border: 0,
              background: "transparent",
              color: active === item.key ? "#fff" : "#61708a",
              fontFamily: "'Outfit',sans-serif",
              cursor: "pointer",
            }}
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              {item.icon}
            </svg>
            <span style={{ fontSize: 10, fontWeight: 650 }}>{item.label}</span>
          </button>
        ))}
      </nav>
    </div>
  )
}
