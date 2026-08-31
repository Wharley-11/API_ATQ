//Adicionado icons react ;)

import React, { useState, useRef, useCallback, useEffect, ReactNode } from "react"
import { Sparkles, Settings, Bell, ShieldCheck, Package, IdCard} from 'lucide-react'
import davi from "./imports/20260703_215322__1_-1.jpg"
import ana from "./imports/IMG_5229__1_.png"
import wharley from "./imports/20250304_153619__1___1_.jpg"

/* ─── types ─────────────────────────────────────────────── */
type Tab = "login" | "cadastro"
type NavTab = "store" | "home" | "settings"
type TopMenu = "news" | "calendar" | "info"
type StorePage = "browse" | "favorites" | "cart"
type Category = "Todos" | "Roupas" | "Calçados" | "Acessórios"

interface Product {
  id: number
  name: string
  brand: string
  price: number
  priceLabel: string
  badge: string
  img: string
  category: Category
}
interface CartItem {
  product: Product
  qty: number
}
interface FlyAnim {
  startX: number
  startY: number
  endX: number
  endY: number
  key: number
}

/* ─── design tokens ─────────────────────────────────────── */
const BG = "#030811"
const CARD = "#0a1220"
const PILL = "#132136"
const BORDER = "#1c2d4a"
const ACCENT = "rgb(63,59,202)"
const GLOW = "rgba(44,0,121,0.45)"
const SAFE_T = "env(safe-area-inset-top, 0px)"
const SAFE_B = "env(safe-area-inset-bottom, 0px)"

/* ─── global css ────────────────────────────────────────── */
const GLOBAL_CSS = `
  *, *::before, *::after { box-sizing: border-box; }
  * { scrollbar-width: none; }
  *::-webkit-scrollbar { display: none; }

  @keyframes wave-bounce {
    0%,100% { transform:translateY(0); }
    50%      { transform:translateY(-10px); }
  }
  @keyframes fadeSlideUp {
    from { opacity:0; transform:translateY(16px); }
    to   { opacity:1; transform:translateY(0); }
  }
  @keyframes heartPop {
    0%   { transform:scale(1); }
    40%  { transform:scale(1.55); }
    70%  { transform:scale(0.88); }
    100% { transform:scale(1); }
  }
  @keyframes flyBag {
    0%   { transform:translate(-50%,-50%) scale(1); opacity:1; }
    85%  { opacity:1; }
    100% { transform:translate(calc(-50% + var(--dx)), calc(-50% + var(--dy))) scale(0.25); opacity:0; }
  }
  @keyframes badgePop {
    0%   { transform:scale(0.5); opacity:0; }
    60%  { transform:scale(1.25); }
    100% { transform:scale(1); opacity:1; }
  }
  ::placeholder { color:#333; }
`

/* ─── data ──────────────────────────────────────────────── */
const TOP_MENU: { key: TopMenu, label: string }[] = [
  { key: "news", label: "News!" },
  { key: "calendar", label: "Calendário" },
  { key: "info", label: "Informativos" },
]
const NAV_ITEMS: { key: NavTab, label: string }[] = [
  { key: "store", label: "Loja" },
  { key: "home", label: "Início" },
  { key: "settings", label: "Config" },
]
const CATEGORIES: Category[] = ["Todos", "Roupas", "Calçados", "Acessórios"]

const PRODUCTS: Product[] = [
  {
    id: 1,
    name: "Air Max Pulse",
    brand: "Nike",
    price: 849,
    priceLabel: "R$ 849",
    badge: "Novo",
    img: "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400&h=400&fit=crop&auto=format",
    category: "Calçados",
  },
  {
    id: 2,
    name: "Runner Pro",
    brand: "New Balance",
    price: 650,
    priceLabel: "R$ 650",
    badge: "",
    img: "https://images.unsplash.com/photo-1597892657493-6847b9640bac?w=400&h=400&fit=crop&auto=format",
    category: "Calçados",
  },
  {
    id: 3,
    name: "Canvas Slip",
    brand: "Vans",
    price: 299,
    priceLabel: "R$ 299",
    badge: "-15%",
    img: "https://images.unsplash.com/photo-1582588678413-dbf45f4823e9?w=400&h=400&fit=crop&auto=format",
    category: "Calçados",
  },
  {
    id: 4,
    name: "Linen Shirt",
    brand: "COS",
    price: 299,
    priceLabel: "R$ 299",
    badge: "",
    img: "https://images.unsplash.com/photo-1598032895397-b9472444bf93?w=400&h=400&fit=crop&auto=format",
    category: "Roupas",
  },
  {
    id: 5,
    name: "Urban Jacket",
    brand: "Arket",
    price: 799,
    priceLabel: "R$ 799",
    badge: "",
    img: "https://images.unsplash.com/photo-1523398002811-999ca8dec234?w=400&h=400&fit=crop&auto=format",
    category: "Roupas",
  },
  {
    id: 6,
    name: "Street Tee",
    brand: "Uniqlo",
    price: 89,
    priceLabel: "R$ 89",
    badge: "-20%",
    img: "https://images.unsplash.com/photo-1624353656309-8be1a6c457be?w=400&h=400&fit=crop&auto=format",
    category: "Roupas",
  },
  {
    id: 7,
    name: "Classic Tote",
    brand: "Everlane",
    price: 320,
    priceLabel: "R$ 320",
    badge: "",
    img: "https://images.unsplash.com/photo-1548036328-c9fa89d128fa?w=400&h=400&fit=crop&auto=format",
    category: "Acessórios",
  },
  {
    id: 8,
    name: "Retrograde Watch",
    brand: "Fossil",
    price: 1290,
    priceLabel: "R$ 1.290",
    badge: "-20%",
    img: "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400&h=400&fit=crop&auto=format",
    category: "Acessórios",
  },
  {
    id: 9,
    name: "Minimal Shades",
    brand: "Ray-Ban",
    price: 599,
    priceLabel: "R$ 599",
    badge: "Top",
    img: "https://images.unsplash.com/photo-1492707892479-7bc8d5a4ee93?w=400&h=400&fit=crop&auto=format",
    category: "Acessórios",
  },
]

interface Post {
  id: number
  title: string
  description: string
  cover: string
  avatar: string
  author: string
  date: string
  tag: string
  eventDay: number
}
const NEWS_POSTS: Post[] = [
  {
    id: 1,
    title:
      "PDA + ATQ -> ENERGIAAA! Venha beber conosco no evento mais famoso da UFSC",
    description:
      "O maior evento de BEBEDEIRA da cidade contará com a presença de inumeras atléticas, porém a melhor estará lá: ATQ!",
    cover: "https://i.ibb.co/ZRNhF5kb/100-4999.jpg",
    avatar: ana,
    author: "Diretora de Eventos",
    date: "20 ago",
    tag: "Festa",
    eventDay: 20,
  },
  {
    id: 2,
    title:
      "Júlio vai se embreagar de novo, vai perder esse ATQUERO? Venha no PIRANHAS BAR",
    description:
      "Conferência semestral de bêbados traz alegria com Júlio embreagado dizendo as melhores bobagens da Terra.",
    cover: "https://i.ibb.co/MxWD0W2k/8fb45ca9-7cff-45ab-bdfc-49d60ce8c02f.jpg",
    avatar: ana,
    author: "Ana Dura",
    date: "18 ago",
    tag: "Eventos",
    eventDay: 18,
  },
  {
    id: 3,
    title: "Jogos e esportes, tem como ficar melhor? SIM, JOGOS ALCOÓLICOS!",
    description:
      "A organização anunciou os JOGOS ALCOÓLICOS. Por que você não vêm participar dessa loucura em conjunta com a ATQ?",
    cover: "https://i.ibb.co/1GSkVT68/SAM-0255.jpg",
    avatar: davi,
    author: "Davi - Vice Presidente",
    date: "15 ago",
    tag: "Esportes",
    eventDay: 15,
  },
  {
    id: 4,
    title:
      "Alcateia App, já já no ano que vêm. VENHA RECARREGAR O CARTÃO DO RU!",
    description:
      "O PROGRAMADOR FICOU LOUCO, você calouro agora pode recarregar o cartão do RU mais fácil!",
    cover:
      "https://images.unsplash.com/photo-1505373877841-8d25f7d46678?w=700&h=380&fit=crop&auto=format",
    avatar: wharley,
    author: "Wharley",
    date: "12 ago",
    tag: "Tecnologia",
    eventDay: 12,
  },
]
const SETTINGS_GROUPS = [
  {
    title: "Conta",
    items: [
      { icon: "", label: "Editar perfil" },
      { icon: "", label: "Privacidade e segurança" },
      { icon: "", label: "Notificações" },
      { icon: "", label: "Pagamentos" },
    ],
  },
  {
    title: "Preferências",
    items: [
      { icon: "", label: "Idioma e região" },
      { icon: "", label: "Tema e aparência" },
      { icon: "", label: "Acessibilidade" },
    ],
  },
  {
    title: "Loja",
    items: [
      { icon: "", label: "Meus pedidos" },
      { icon: "", label: "Lista de desejos" },
      { icon: "", label: "Endereços salvos" },
    ],
  },
  {
    title: "Suporte",
    items: [
      { icon: "", label: "Central de ajuda" },
      { icon: "", label: "Avaliar o app" },
      { icon: "", label: "Sair da conta" },
    ],
  },
]

/* ═══════════════════════════════════════════════════════════
   ROOT
══════════════════════════════════════════════════════════════ */
export default function App() {
  const [authed, setAuthed] = useState(false)
  const [nav, setNav] = useState<NavTab>("home")
  const [storePage, setStorePage] = useState<StorePage>("browse")
  const [liked, setLiked] = useState<Set<number>>(new Set())
  const [cart, setCart] = useState<CartItem[]>([])
  const [flyAnim, setFlyAnim] = useState<FlyAnim | null>(null)
  const cartIconRef = useRef<HTMLDivElement>(null)

  const toggleLike = useCallback((id: number) => {
    setLiked((prev) => {
      const s = new Set(prev)
      s.has(id) ? s.delete(id) : s.add(id)
      return s
    })
  }, [])

  const addToCart = useCallback((product: Product, srcEl: HTMLElement) => {
    setCart((prev) => {
      const idx = prev.findIndex((i) => i.product.id === product.id)
      if (idx >= 0) {
        const n = [...prev]
        n[idx] = { ...n[idx], qty: n[idx].qty + 1 }
        return n
      }
      return [...prev, { product, qty: 1 }]
    })
    const srcRect = srcEl.getBoundingClientRect()
    const dstRect = cartIconRef.current?.getBoundingClientRect()
    if (dstRect) {
      setFlyAnim({
        startX: srcRect.left + srcRect.width / 2,
        startY: srcRect.top + srcRect.height / 2,
        endX: dstRect.left + dstRect.width / 2,
        endY: dstRect.top + dstRect.height / 2,
        key: Date.now(),
      })
      setTimeout(() => setFlyAnim(null), 620)
    }
  }, [])

  const removeFromCart = useCallback((id: number) => {
    setCart((prev) => prev.filter((i) => i.product.id !== id))
  }, [])

  const cartCount = cart.reduce((s, i) => s + i.qty, 0)
  const likedProducts = PRODUCTS.filter((p) => liked.has(p.id))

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
      <style>{GLOBAL_CSS}</style>

      {!authed ? (
        <AuthScreen onSuccess={() => setAuthed(true)} />
      ) : (
        <>
          <div style={{ position: "absolute", inset: 0 }}>
            <PageShell
              nav={nav}
              storePage={storePage}
              setStorePage={setStorePage}
              liked={liked}
              toggleLike={toggleLike}
              cart={cart}
              addToCart={addToCart}
              removeFromCart={removeFromCart}
              likedProducts={likedProducts}
            />
          </div>
          <BottomDock
            nav={nav}
            setNav={setNav}
            setStorePage={setStorePage}
            cartCount={cartCount}
            cartIconRef={cartIconRef}
          />
        </>
      )}

      {/* Flying bag dot */}
      {flyAnim && (
        <div
          key={flyAnim.key}
          style={{
            position: "fixed",
            pointerEvents: "none",
            zIndex: 9999,
            left: flyAnim.startX,
            top: flyAnim.startY,
            width: 10,
            height: 10,
            borderRadius: "50%",
            background: "#fff",
            transform: "translate(-50%,-50%)",
            animation: "flyBag 0.58s cubic-bezier(0.4,0,0.6,1) both",
            ["--dx" as string]: `${flyAnim.endX - flyAnim.startX}px`,
            ["--dy" as string]: `${flyAnim.endY - flyAnim.startY}px`,
          }}
        />
      )}
    </div>
  )
}

/* ─── PageShell ─────────────────────────────────────────── */
function PageShell({
  nav,
  storePage,
  setStorePage,
  liked,
  toggleLike,
  cart,
  addToCart,
  removeFromCart,
  likedProducts,
}: {
  nav: NavTab
  storePage: StorePage
  setStorePage: (p: StorePage) => void
  liked: Set<number>
  toggleLike: (id: number) => void
  cart: CartItem[]
  addToCart: (p: Product, el: HTMLElement) => void
  removeFromCart: (id: number) => void
  likedProducts: Product[]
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
      {visible.nav === "settings" && <SettingsScreen />}
      {visible.nav === "store" && visible.storePage === "browse" && (
        <StoreBrowse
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

/* ─── Bottom Dock ───────────────────────────────────────── */
function BottomDock({
  nav,
  setNav,
  setStorePage,
  cartCount,
  cartIconRef,
}: {
  nav: NavTab
  setNav: (n: NavTab) => void
  setStorePage: (p: StorePage) => void
  cartCount: number
  cartIconRef: React.RefObject<HTMLDivElement | null>
}) {
  const icons: Record<NavTab, React.JSX.Element> = {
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

/* ─── Sliding Pill Menu ─────────────────────────────────── */
function SlidingPillMenu<T extends string>({
  items,
  active,
  onSelect,
}: {
  items: { key: T, label: string }[]
  active: T
  onSelect: (k: T) => void
}) {
  const idx = items.findIndex((i) => i.key === active)
  return (
    <div
      style={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        background: PILL,
        border: `1px solid #272727`,
        borderRadius: 20,
        padding: "4px",
        flex: 1,
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 4,
          bottom: 4,
          left: `calc(4px + ${idx} * (100% - 8px) / ${items.length})`,
          width: `calc((100% - 8px) / ${items.length})`,
          background: "#fff",
          borderRadius: 16,
          transition: "left 0.28s cubic-bezier(0.4,0,0.2,1)",
          pointerEvents: "none",
        }}
      />
      {items.map(({ key, label }) => {
        const on = active === key
        return (
          <button
            key={key}
            onClick={() => onSelect(key)}
            style={{
              flex: 1,
              padding: "7px 10px",
              background: "transparent",
              border: "none",
              borderRadius: 16,
              fontFamily: "'Outfit',sans-serif",
              fontSize: 12,
              fontWeight: on ? 700 : 500,
              cursor: "pointer",
              whiteSpace: "nowrap",
              letterSpacing: "0.01em",
              color: on ? "#0d0d0d" : "#666",
              position: "relative",
              zIndex: 1,
              transition: "color 0.25s ease",
            }}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}

/* ─── HOME ──────────────────────────────────────────────── */
function HomeScreen() {
  const [topMenu, setTopMenu] = useState<TopMenu>("news")
  const [jumpTo, setJumpTo] = useState<number | null>(null)

  const handleLegendClick = (postId: number) => {
    setTopMenu("news")
    setJumpTo(postId)
  }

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
          paddingLeft: 20,
          paddingRight: 20,
          paddingBottom: 12,
          display: "flex",
          alignItems: "center",
          gap: 12,
          flexShrink: 0,
        }}
      >
        <div
          style={{
            width: 36,
            height: 36,
            background: "#233F61",
            borderRadius: 11,
            boxShadow: `${GLOW} 0 0 18px 6px`,
            flexShrink: 0,
          }}
        >
          <img
            src="https://i.ibb.co/1fWKwLVP/logo-alcateia.png"
            alt="Logo Alcateia"
            style={{
              width: "100%",
              height: "100%",
              objectFit: "contain",
              borderRadius: 11,
            }}
          />
        </div>
        <SlidingPillMenu
          items={TOP_MENU}
          active={topMenu}
          onSelect={(k) => {
            setTopMenu(k)
            setJumpTo(null)
          }}
        />
      </div>
      <div style={{ flex: 1, overflowY: "auto" }}>
        {topMenu === "news" && (
          <NewsFeed jumpTo={jumpTo} onJumpDone={() => setJumpTo(null)} />
        )}
        {topMenu === "calendar" && (
          <CalendarTab onLegendClick={handleLegendClick} />
        )}
        {topMenu === "info" && <InformativosTab />}
      </div>
    </div>
  )
}

/* ─── NEWS FEED ─────────────────────────────────────────── */
function NewsFeed({
  jumpTo,
  onJumpDone,
}: {
  jumpTo: number | null
  onJumpDone: () => void
}) {
  const refs = useRef<Record<number, HTMLDivElement | null>>({})
  useEffect(() => {
    if (jumpTo !== null && refs.current[jumpTo]) {
      refs.current[jumpTo]!.scrollIntoView({
        behavior: "smooth",
        block: "start",
      })
      onJumpDone()
    }
  }, [jumpTo])
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 16,
        padding: "4px 20px 120px",
      }}
    >
      {NEWS_POSTS.map((p) => (
        <div
          key={p.id}
          ref={(el) => {
            refs.current[p.id] = el
          }}
        >
          <NewsCard post={p} />
        </div>
      ))}
    </div>
  )
}

/* ─── CALENDAR TAB ──────────────────────────────────────── */
const TAG_COLORS: Record<string, string> = {
  Festa: "#7c3aed",
  Eventos: "#0891b2",
  Esportes: "#16a34a",
  Tecnologia: "#d97706",
}

function CalendarTab({
  onLegendClick,
}: {
  onLegendClick: (postId: number) => void
}) {
  const now = new Date()
  const year = now.getFullYear()
  const month = now.getMonth()
  const today = now.getDate()
  const firstDay = new Date(year, month, 1).getDay() // 0=Sun
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const monthName = now.toLocaleString("pt-BR", {
    month: "long",
    year: "numeric",
  })

  const eventDays: Record<number, Post> = {}
  NEWS_POSTS.forEach((p) => {
    eventDays[p.eventDay] = p
  })

  const cells: (number | null)[] = [
    ...Array(firstDay).fill(null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ]
  while (cells.length % 7 !== 0) cells.push(null)

  const WEEKDAYS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]

  return (
    <div style={{ padding: "0 20px 120px" }}>
      {/* Month label */}
      <h3
        style={{
          margin: "0 0 16px",
          color: "#fff",
          fontSize: 16,
          fontWeight: 700,
          textTransform: "capitalize",
          letterSpacing: "-0.01em",
        }}
      >
        {monthName}
      </h3>

      {/* Weekday headers */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7,1fr)",
          gap: 4,
          marginBottom: 8,
        }}
      >
        {WEEKDAYS.map((d) => (
          <div
            key={d}
            style={{
              textAlign: "center",
              color: "#444",
              fontSize: 10.5,
              fontWeight: 600,
              letterSpacing: "0.04em",
            }}
          >
            {d}
          </div>
        ))}
      </div>

      {/* Day grid */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7,1fr)",
          gap: 4,
        }}
      >
        {cells.map((day, i) => {
          if (!day) return <div key={i} />
          const post = eventDays[day]
          const isToday = day === today
          const color = post ? (TAG_COLORS[post.tag] ?? ACCENT) : undefined
          return (
            <div
              key={i}
              onClick={() => post && onLegendClick(post.id)}
              style={{
                aspectRatio: "1",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: 10,
                background: isToday
                  ? "rgba(255,255,255,0.08)"
                  : post
                    ? `${color}22`
                    : "transparent",
                border: isToday
                  ? `1px solid rgba(255,255,255,0.15)`
                  : post
                    ? `1px solid ${color}44`
                    : "1px solid transparent",
                cursor: post ? "pointer" : "default",
                position: "relative",
                transition: "background 0.15s ease",
              }}
            >
              <span
                style={{
                  fontSize: 13,
                  fontWeight: isToday ? 700 : post ? 600 : 400,
                  color: isToday ? "#fff" : post ? color : "#555",
                }}
              >
                {day}
              </span>
              {post && (
                <div
                  style={{
                    position: "absolute",
                    bottom: 4,
                    left: "50%",
                    transform: "translateX(-50%)",
                    width: 4,
                    height: 4,
                    borderRadius: "50%",
                    background: color,
                  }}
                />
              )}
            </div>
          )
        })}
      </div>

      {/* Legend */}
      <div
        style={{
          marginTop: 24,
          display: "flex",
          flexDirection: "column",
          gap: 8,
        }}
      >
        <p
          style={{
            margin: "0 0 8px",
            color: "#333",
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
          }}
        >
          Eventos do mês
        </p>
        {NEWS_POSTS.map((post) => (
          <button
            key={post.id}
            onClick={() => onLegendClick(post.id)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 12,
              padding: "10px 14px",
              background: CARD,
              border: `1px solid ${BORDER}`,
              borderRadius: 14,
              cursor: "pointer",
              textAlign: "left",
              transition: "border-color 0.15s ease, background 0.15s ease",
              width: "100%",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = "#161616"
              e.currentTarget.style.borderColor = TAG_COLORS[post.tag] ?? "#333"
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = CARD
              e.currentTarget.style.borderColor = BORDER
            }}
          >
            <div
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                background: TAG_COLORS[post.tag] ?? ACCENT,
                flexShrink: 0,
              }}
            />
            <div style={{ flex: 1, minWidth: 0 }}>
              <p
                style={{
                  margin: 0,
                  color: "#ddd",
                  fontSize: 12.5,
                  fontWeight: 600,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {post.title}
              </p>
              <p style={{ margin: "2px 0 0", color: "#555", fontSize: 11 }}>
                {post.date} · {post.tag}
              </p>
            </div>
            <svg
              width="12"
              height="12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#333"
              strokeWidth="2"
              strokeLinecap="round"
            >
              <polyline points="9 18 15 12 9 6" />
            </svg>
          </button>
        ))}
      </div>
    </div>
  )
}

/* ─── INFORMATIVOS TAB ──────────────────────────────────── */
interface Informativo {
  id: number
  icon: ReactNode
  title: string
  body: string
  date: string
  type: "update" | "system" | "config" | "info"
}
const INFORMATIVOS: Informativo[] = [
  {
    id: 1,
    icon: <Sparkles size={18}/>,
    title: "Versão 2.4 disponível",
    body: "Novidades: Calendário interativo, feed Informativos, animação de coração e melhorias de performance geral do app.",
    date: "Hoje, 09:00",
    type: "update",
  },
  {
    id: 2,
    icon: <Settings size={20}/>,
    title: "Ajuste no sistema de notificações",
    body: "As notificações push foram recalibradas. Verifique em Configurações > Notificações se suas preferências estão corretas.",
    date: "Ontem, 14:30",
    type: "system",
  },
  {
    id: 3,
    icon: <Bell size={20}/>,
    title: "Configurações pendentes",
    body: "Você ainda não definiu seus interesses na loja. Complete o perfil para receber recomendações personalizadas.",
    date: "22 ago, 10:15",
    type: "config",
  },
  {
    id: 4,
    icon: <ShieldCheck size={20}/>,
    title: "Atualização de segurança aplicada",
    body: "Uma correção de segurança foi aplicada automaticamente. Nenhuma ação necessária da sua parte.",
    date: "21 ago, 08:00",
    type: "system",
  },
  {
    id: 5,
    icon: <Package size={20}/>,
    title: "Sua última compra foi enviada",
    body: "O pedido #4821 foi despachado e deve chegar em até 3 dias úteis. Acompanhe em Loja > Meus Pedidos.",
    date: "20 ago, 17:45",
    type: "info",
  },
  {
    id: 6,
    icon: <IdCard size={20}/>,
    title: "Método de pagamento expirando",
    body: "Seu cartão com final 4291 expira em 30 dias. Atualize em Configurações > Pagamentos para evitar interrupções.",
    date: "19 ago, 12:00",
    type: "config",
  },
]

const INFO_TYPE_COLORS: Record<string, string> = {
  update: "#7c3aed",
  system: "#0891b2",
  config: "#d97706",
  info: "#16a34a",
}

function InformativosTab() {
  return (
    <div
      style={{
        padding: "0 20px 120px",
        display: "flex",
        flexDirection: "column",
        gap: 12,
      }}
    >
      {INFORMATIVOS.map((item) => (
        <div
          key={item.id}
          style={{
            background: CARD,
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            padding: "14px 16px",
            display: "flex",
            gap: 14,
            transition: "border-color 0.15s ease",
          }}
          onMouseEnter={(e) =>
            (e.currentTarget.style.borderColor = INFO_TYPE_COLORS[item.type])
          }
          onMouseLeave={(e) => (e.currentTarget.style.borderColor = BORDER)}
        >
          <div
            style={{
              width: 38,
              height: 38,
              borderRadius: 12,
              background: `${INFO_TYPE_COLORS[item.type]}22`,
              border: `1px solid ${INFO_TYPE_COLORS[item.type]}44`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              color: INFO_TYPE_COLORS[item.type],
              flexShrink: 0,
            }}
          >
            {item.icon}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                marginBottom: 4,
              }}
            >
              <p
                style={{
                  margin: 0,
                  color: "#ddd",
                  fontSize: 13.5,
                  fontWeight: 700,
                  flex: 1,
                }}
              >
                {item.title}
              </p>
              <div
                style={{
                  width: 7,
                  height: 7,
                  borderRadius: "50%",
                  background: INFO_TYPE_COLORS[item.type],
                  flexShrink: 0,
                }}
              />
            </div>
            <p
              style={{
                margin: "0 0 8px",
                color: "#555",
                fontSize: 12.5,
                lineHeight: 1.55,
              }}
            >
              {item.body}
            </p>
            <span style={{ color: "#333", fontSize: 11, fontWeight: 500 }}>
              {item.date}
            </span>
          </div>
        </div>
      ))}
    </div>
  )
}

/* ─── STORE BROWSE ──────────────────────────────────────── */
function StoreBrowse({
  liked,
  toggleLike,
  addToCart,
  setStorePage,
}: {
  liked: Set<number>
  toggleLike: (id: number) => void
  addToCart: (p: Product, el: HTMLElement) => void
  setStorePage: (p: StorePage) => void
}) {
  const [cat, setCat] = useState<Category>("Todos")
  const [search, setSearch] = useState("")
  const [sfocused, setSfocused] = useState(false)

  const filtered = PRODUCTS.filter(
    (p) =>
      (cat === "Todos" || p.category === cat) &&
      (search === "" ||
        p.name.toLowerCase().includes(search.toLowerCase()) ||
        p.brand.toLowerCase().includes(search.toLowerCase())),
  )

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
            <IconBtn onClick={() => setStorePage("favorites")}>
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
            </IconBtn>
            <IconBtn onClick={() => setStorePage("cart")}>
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
            </IconBtn>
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

/* ─── Product Card ──────────────────────────────────────── */
function ProductCard({
  product,
  liked,
  onLike,
  onAddToCart,
}: {
  product: Product
  liked: boolean
  onLike: () => void
  onAddToCart: (p: Product, el: HTMLElement) => void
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

/* ─── FAVORITES ─────────────────────────────────────────── */
function FavoritesScreen({
  likedProducts,
  liked,
  toggleLike,
  addToCart,
}: {
  likedProducts: Product[]
  liked: Set<number>
  toggleLike: (id: number) => void
  addToCart: (p: Product, el: HTMLElement) => void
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

/* ─── CART ──────────────────────────────────────────────── */
function CartScreen({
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

/* ─── SETTINGS ──────────────────────────────────────────── */
function SettingsScreen() {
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
          paddingTop: `calc(${SAFE_T} + 24px)`,
          padding: `calc(${SAFE_T} + 24px) 20px 20px 20px`,
          display: "flex",
          alignItems: "center",
          gap: 16,
          flexShrink: 0,
        }}
      >
        <div style={{ position: "relative", flexShrink: 0 }}>
          <img
            src={ana}
            alt="Usuário"
            style={{
              width: 62,
              height: 62,
              borderRadius: "50%",
              objectFit: "cover",
              border: `2.5px solid ${ACCENT}`,
              boxShadow: `0 0 0 3px ${BG}, 0 0 20px ${GLOW}`,
            }}
          />
          <div
            style={{
              position: "absolute",
              bottom: 2,
              right: 2,
              width: 12,
              height: 12,
              background: "#22c55e",
              borderRadius: "50%",
              border: `2px solid ${BG}`,
            }}
          />
        </div>
        <div>
          <h2
            style={{
              margin: 0,
              color: "#4f86ab",
              fontSize: 18,
              fontWeight: 700,
              letterSpacing: "-0.01em",
            }}
          >
            Ana Dura - Diretora de Eventos
          </h2>
          <p style={{ margin: "3px 0 0", color: "#4f86ab", fontSize: 13 }}>
            atq@exemplo.com
          </p>
        </div>
      </div>
      <div
        style={{
          display: "flex",
          margin: "0 20px 20px",
          background: CARD,
          border: `1px solid ${BORDER}`,
          borderRadius: 16,
          overflow: "hidden",
          flexShrink: 0,
        }}
      >
        {[
          ["12", "Pedidos"],
          ["4", "Listas"],
          ["891", "Pontos"],
        ].map(([val, lbl], i) => (
          <div
            key={lbl}
            style={{
              flex: 1,
              padding: "14px 0",
              textAlign: "center",
              borderRight: i < 2 ? `1px solid ${BORDER}` : "none",
            }}
          >
            <p
              style={{
                margin: 0,
                color: "#475569",
                fontSize: 18,
                fontWeight: 700,
              }}
            >
              {val}
            </p>
            <p style={{ margin: "2px 0 0", color: "#555", fontSize: 11.5 }}>
              {lbl}
            </p>
          </div>
        ))}
      </div>
      <div style={{ flex: 1, overflowY: "auto", padding: "0 20px 120px" }}>
        {SETTINGS_GROUPS.map((group, gi) => (
          <div key={gi} style={{ marginBottom: 20 }}>
            <p
              style={{
                margin: "0 0 8px 4px",
                color: "#333",
                fontSize: 11,
                fontWeight: 700,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              {group.title}
            </p>
            <div
              style={{
                background: CARD,
                border: `1px solid ${BORDER}`,
                borderRadius: 16,
                overflow: "hidden",
              }}
            >
              {group.items.map((item, ii) => (
                <button
                  key={ii}
                  style={{
                    width: "100%",
                    display: "flex",
                    alignItems: "center",
                    gap: 14,
                    padding: "14px 16px",
                    background: "transparent",
                    border: "none",
                    borderBottom:
                      ii < group.items.length - 1
                        ? `1px solid ${BORDER}`
                        : "none",
                    cursor: "pointer",
                    textAlign: "left",
                    transition: "background 0.15s ease",
                  }}
                  onMouseEnter={(e) =>
                    (e.currentTarget.style.background = "#161616")
                  }
                  onMouseLeave={(e) =>
                    (e.currentTarget.style.background = "transparent")
                  }
                >
                  <span style={{ fontSize: 18, flexShrink: 0 }}>
                    {item.icon}
                  </span>
                  <span
                    style={{
                      flex: 1,
                      color: "#ccc",
                      fontSize: 14,
                      fontWeight: 500,
                      fontFamily: "'Outfit',sans-serif",
                    }}
                  >
                    {item.label}
                  </span>
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="#333"
                    strokeWidth="2"
                    strokeLinecap="round"
                  >
                    <polyline points="9 18 15 12 9 6" />
                  </svg>
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

/* ─── AUTH ──────────────────────────────────────────────── */
function AuthScreen({ onSuccess }: { onSuccess: () => void }) {
  const [tab, setTab] = useState<Tab>("login")
  const [showPass, setShowPass] = useState(false)
  const [showPassC, setShowPassC] = useState(false)
  const activeIdx = tab === "login" ? 0 : 1

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        overflowY: "auto",
      }}
    >
      <div
        style={{
          width: "100%",
          maxWidth: 420,
          padding: `calc(${SAFE_T} + 32px) 24px calc(${SAFE_B} + 40px)`,
          animation: "fadeSlideUp 0.4s ease both",
        }}
      >
        <div
          className="logo"
          style={{
            width: 52,
            height: 52,
            background: "#233F61",
            borderRadius: 16,
            boxShadow: `${GLOW} 0 0 28px 10px`,
            marginBottom: 32,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            overflow: "hidden",
          }}
        >
          <img
            src="https://i.ibb.co/1fWKwLVP/logo-alcateia.png"
            alt="Logo Alcateia"
            style={{ width: "100%", height: "100%", objectFit: "contain" }}
          />
        </div>
        <WaveText
          text="AaAuuUuuuUUuU!!"
          style={{
            color: "#fff",
            fontSize: 28,
            fontWeight: 700,
            letterSpacing: "-0.02em",
            lineHeight: 1.15,
            margin: "0 0 8px",
          }}
        />
        <p style={{ color: "#475569", fontSize: 14, margin: "0 0 24px" }}>
          {tab === "login"
            ? "Entre para continuar"
            : "Preencha os dados abaixo"}
        </p>

        {/* tab switcher */}
        <div
          style={{
            position: "relative",
            display: "flex",
            background: PILL,
            border: `1px solid #272727`,
            borderRadius: 14,
            padding: "4px",
            marginBottom: 24,
          }}
        >
          <div
            style={{
              position: "absolute",
              top: 4,
              bottom: 4,
              left: `calc(4px + ${activeIdx} * (100% - 8px) / 2)`,
              width: "calc((100% - 8px) / 2)",
              background: "#fff",
              borderRadius: 10,
              transition: "left 0.28s cubic-bezier(0.4,0,0.2,1)",
              pointerEvents: "none",
            }}
          />
          {(["login", "cadastro"] as Tab[]).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              style={{
                flex: 1,
                padding: "10px 0",
                background: "transparent",
                border: "none",
                borderRadius: 10,
                fontFamily: "'Outfit',sans-serif",
                fontSize: 13.5,
                fontWeight: 600,
                cursor: "pointer",
                position: "relative",
                zIndex: 1,
                color: tab === t ? "#0d0d0d" : "#555",
                transition: "color 0.25s ease",
              }}
            >
              {t === "login" ? "Login" : "Cadastrar"}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {tab === "cadastro" && (
            <Field
              label="Nome completo"
              type="text"
              placeholder="Wharley Saraiva"
            />
          )}
          <Field label="E-mail" type="email" placeholder="atq@exemplo.com" />
          <PasswordField
            label="Senha"
            placeholder="••••••••"
            show={showPass}
            onToggle={() => setShowPass((v) => !v)}
          />
          {tab === "cadastro" && (
            <PasswordField
              label="Confirmar senha"
              placeholder="••••••••"
              show={showPassC}
              onToggle={() => setShowPassC((v) => !v)}
            />
          )}

          {tab === "login" && (
            <div style={{ textAlign: "right", marginTop: -8 }}>
              <button
                style={{
                  background: "none",
                  border: "none",
                  color: "#475569",
                  fontSize: 13,
                  cursor: "pointer",
                  fontFamily: "'Outfit',sans-serif",
                }}
              >
                Esqueci a senha
              </button>
            </div>
          )}
          {tab === "cadastro" && (
            <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
              <div
                style={{
                  width: 17,
                  height: 17,
                  borderRadius: 5,
                  border: `1.5px solid #2a2a2a`,
                  background: "#151515",
                  flexShrink: 0,
                  marginTop: 2,
                }}
              />
              <span
                style={{ color: "#475569", fontSize: 12.5, lineHeight: 1.5 }}
              >
                Aceito os{" "}
                <span
                  style={{
                    color: "#667891",
                    textDecoration: "underline",
                    cursor: "pointer",
                  }}
                >
                  termos de uso
                </span>{" "}
                e a{" "}
                <span
                  style={{
                    color: "#667891",
                    textDecoration: "underline",
                    cursor: "pointer",
                  }}
                >
                  política de privacidade
                </span>
              </span>
            </div>
          )}

          <button
            onClick={onSuccess}
            style={{
              marginTop: 8,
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
            }}
            onMouseEnter={(e) => (e.currentTarget.style.opacity = "0.88")}
            onMouseLeave={(e) => (e.currentTarget.style.opacity = "1")}
          >
            {tab === "login" ? "Entrar" : "Criar conta"}
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div style={{ flex: 1, height: 1, background: BORDER }} />
            <span
              style={{
                color: "#475569",
                fontSize: 12,
                letterSpacing: "0.05em",
              }}
            >
              OU
            </span>
            <div style={{ flex: 1, height: 1, background: BORDER }} />
          </div>

          <button
            style={{
              width: "100%",
              padding: "13px 0",
              background: "transparent",
              color: "#bbb",
              border: `1.5px solid ${BORDER}`,
              borderRadius: 14,
              fontFamily: "'Outfit',sans-serif",
              fontSize: 14,
              fontWeight: 500,
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              gap: 10,
              transition: "border-color 0.15s ease",
            }}
            onMouseEnter={(e) => (e.currentTarget.style.borderColor = "#333")}
            onMouseLeave={(e) => (e.currentTarget.style.borderColor = BORDER)}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
              <path
                d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
                fill="#4285F4"
              />
              <path
                d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
                fill="#34A853"
              />
              <path
                d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z"
                fill="#FBBC05"
              />
              <path
                d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
                fill="#EA4335"
              />
            </svg>
            Continuar com Google
          </button>
        </div>
      </div>
    </div>
  )
}

/* ─── MICRO COMPONENTS ──────────────────────────────────── */
function WaveText({
  text,
  style,
}: {
  text: string
  style?: React.CSSProperties
}) {
  return (
    <h1 style={{ ...style, display: "flex", flexWrap: "wrap" }}>
      {text.split("").map((char, i) => (
        <span
          key={i}
          style={{
            display: "inline-block",
            whiteSpace: char === " " ? "pre" : "normal",
            animation: `wave-bounce 2s ease-in-out infinite`,
            animationDelay: `${i * 0.1}s`,
          }}
        >
          {char}
        </span>
      ))}
    </h1>
  )
}

function NewsCard({ post }: { post: Post }) {
  return (
    <div
      style={{
        background: CARD,
        border: `1px solid ${BORDER}`,
        borderRadius: 20,
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "relative",
          width: "100%",
          aspectRatio: "16/9",
          background: "#1a1a1a",
        }}
      >
        <img
          src={post.cover}
          alt={post.title}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            display: "block",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(to bottom,rgba(0,0,0,0.1),rgba(0,0,0,0.72))",
          }}
        />
        <span
          style={{
            position: "absolute",
            top: 12,
            left: 12,
            background: "rgba(255,255,255,0.12)",
            backdropFilter: "blur(8px)",
            border: "1px solid rgba(255,255,255,0.15)",
            color: "#fff",
            fontSize: 10,
            fontWeight: 600,
            letterSpacing: "0.06em",
            padding: "3px 9px",
            borderRadius: 20,
            textTransform: "uppercase",
          }}
        >
          {post.tag}
        </span>
        <h3
          style={{
            position: "absolute",
            bottom: 12,
            left: 12,
            right: 12,
            margin: 0,
            color: "#fff",
            fontSize: 14,
            fontWeight: 700,
            lineHeight: 1.35,
          }}
        >
          {post.title}
        </h3>
      </div>
      <div style={{ padding: "12px 14px 14px" }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 8,
          }}
        >
          <img
            src={post.avatar}
            alt={post.author}
            style={{
              width: 28,
              height: 28,
              borderRadius: "50%",
              objectFit: "cover",
              border: `1.5px solid #2a2a2a`,
            }}
          />
          <span style={{ color: "#888", fontSize: 12, fontWeight: 500 }}>
            {post.author}
          </span>
          <span style={{ color: "#2e2e2e" }}>·</span>
          <span style={{ color: "#555", fontSize: 12 }}>{post.date}</span>
        </div>
        <p
          style={{
            margin: 0,
            color: "#555",
            fontSize: 12.5,
            lineHeight: 1.6,
            display: "-webkit-box",
            WebkitLineClamp: 2,
            WebkitBoxOrient: "vertical",
            overflow: "hidden",
          }}
        >
          {post.description}
        </p>
      </div>
    </div>
  )
}

function PlaceholderPage({
  icon,
  title,
  sub,
}: {
  icon: string
  title: string
  sub: string
}) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        height: "50vh",
        gap: 12,
      }}
    >
      <span style={{ fontSize: 40 }}>{icon}</span>
      <h2 style={{ margin: 0, color: "#fff", fontSize: 20, fontWeight: 700 }}>
        {title}
      </h2>
      <p
        style={{
          margin: 0,
          color: "#444",
          fontSize: 14,
          textAlign: "center",
          maxWidth: 220,
        }}
      >
        {sub}
      </p>
    </div>
  )
}

function IconBtn({
  children,
  onClick,
}: {
  children: React.ReactNode
  onClick?: () => void
}) {
  return (
    <button
      onClick={onClick}
      style={{
        width: 40,
        height: 40,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: CARD,
        border: `1px solid ${BORDER}`,
        borderRadius: 12,
        cursor: "pointer",
        color: "#888",
        transition: "all 0.15s ease",
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.background = "#1a1a1a"
        e.currentTarget.style.color = "#ccc"
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.background = CARD
        e.currentTarget.style.color = "#888"
      }}
    >
      {children}
    </button>
  )
}

function Field({
  label,
  type,
  placeholder,
}: {
  label: string
  type: string
  placeholder: string
}) {
  const [f, setF] = useState(false)
  return (
    <div>
      <label
        style={{
          display: "block",
          color: "#94A3B8",
          fontSize: 11,
          fontWeight: 700,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          marginBottom: 8,
          fontFamily: "'Outfit',sans-serif",
        }}
      >
        {label}
      </label>
      <input
        type={type}
        placeholder={placeholder}
        onFocus={() => setF(true)}
        onBlur={() => setF(false)}
        style={{
          width: "100%",
          padding: "13px 16px",
          background: CARD,
          border: `1.5px solid ${f ? "#333" : BORDER}`,
          borderRadius: 12,
          color: "#e8e8e8",
          fontSize: 14,
          fontFamily: "'Outfit',sans-serif",
          outline: "none",
          boxSizing: "border-box",
          transition: "border-color 0.15s ease",
        }}
      />
    </div>
  )
}

function PasswordField({
  label,
  placeholder,
  show,
  onToggle,
}: {
  label: string
  placeholder: string
  show: boolean
  onToggle: () => void
}) {
  const [f, setF] = useState(false)
  return (
    <div>
      <label
        style={{
          display: "block",
          color: "#94A3B8",
          fontSize: 11,
          fontWeight: 700,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          marginBottom: 8,
          fontFamily: "'Outfit',sans-serif",
        }}
      >
        {label}
      </label>
      <div style={{ position: "relative" }}>
        <input
          type={show ? "text" : "password"}
          placeholder={placeholder}
          onFocus={() => setF(true)}
          onBlur={() => setF(false)}
          style={{
            width: "100%",
            padding: "13px 44px 13px 16px",
            background: CARD,
            border: `1.5px solid ${f ? "#333" : BORDER}`,
            borderRadius: 12,
            color: "#e8e8e8",
            fontSize: 14,
            fontFamily: "'Outfit',sans-serif",
            outline: "none",
            boxSizing: "border-box",
            transition: "border-color 0.15s ease",
          }}
        />
        <button
          type="button"
          onClick={onToggle}
          style={{
            position: "absolute",
            right: 14,
            top: "50%",
            transform: "translateY(-50%)",
            background: "none",
            border: "none",
            cursor: "pointer",
            color: "#444",
            padding: 0,
            display: "flex",
            alignItems: "center",
          }}
        >
          {show ? (
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24" />
              <line x1="1" y1="1" x2="23" y2="23" />
            </svg>
          ) : (
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
          )}
        </button>
      </div>
    </div>
  )
}
