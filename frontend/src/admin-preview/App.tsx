import { useEffect, useRef, useState } from "react"
import type { ReactNode } from "react"

import BottomDock from "@/components/BottomDock"
import FlyingCartDot from "@/components/FlyingCartDot"
import AuthScreen from "@/screens/AuthScreen"
import type {
  NavTab,
  SellerTab,
  StoreMode,
  StorePage,
} from "@/types/navigation"
import { BG } from "@/lib/theme"
import logo from "@/logo_branco.png"

import {
  getSession,
  login,
  logout,
  PreviewApiError,
  type PreviewUser,
} from "./api"

import AccountPage from "./pages/AccountPage"
import MarketplacePage from "./pages/MarketplacePage"
import OrdersPage from "./pages/OrdersPage"
import PostsPage from "./pages/PostsPage"
import ProfilePage from "./pages/ProfilePage"
import SellerPage from "./pages/SellerPage"

type SettingsDestination = "orders" | "profile" | "account"

const SETTINGS_ITEMS: Array<{
  id: SettingsDestination
  title: string
  description: string
}> = [
  {
    id: "orders",
    title: "Meus pedidos",
    description: "Acompanhe compras e operações de vendedor.",
  },
  {
    id: "profile",
    title: "Meu perfil",
    description: "Atualize seu nome, usuário, curso e avatar.",
  },
  {
    id: "account",
    title: "Conta e segurança",
    description: "Senha, e-mail, recuperação e exclusão da conta.",
  },
]

function ActionButton({
  children,
  onClick,
  secondary = false,
}: {
  children: ReactNode
  onClick: () => void
  secondary?: boolean
}) {
  return (
    <button
      className={secondary ? "button-secondary" : "button-primary"}
      onClick={onClick}
      type="button"
    >
      {children}
    </button>
  )
}

function SettingsMenu({
  user,
  onOpen,
  onSignOut,
}: {
  user: PreviewUser
  onOpen: (destination: SettingsDestination) => void
  onSignOut: () => void
}) {
  return (
    <section className="preview-stack">
      <div className="preview-panel">
        <h2>Configurações</h2>
        <div className="admin-preview-user-card">
          {user.avatar_url ? (
            <img src={user.avatar_url} alt="" />
          ) : (
            <span aria-hidden="true">
              {(user.name || user.username || "A").slice(0, 1).toUpperCase()}
            </span>
          )}
          <div>
            <strong>{user.name || user.username}</strong>
            <p>Prévia administrativa · regra {String(user.role)}</p>
          </div>
        </div>
      </div>

      <div className="preview-panel admin-preview-settings">
        {SETTINGS_ITEMS.map((item) => (
          <button
            key={item.id}
            className="admin-preview-settings-item"
            onClick={() => onOpen(item.id)}
            type="button"
          >
            <span>
              <strong>{item.title}</strong>
              <small>{item.description}</small>
            </span>
            <svg
              aria-hidden="true"
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <path d="m9 18 6-6-6-6" />
            </svg>
          </button>
        ))}
      </div>

      <div className="preview-panel">
        <button className="admin-preview-signout" onClick={onSignOut} type="button">
          Sair da conta
        </button>
      </div>
    </section>
  )
}

function AccessMessage({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action: () => void
}) {
  return (
    <main className="admin-preview-access">
      <div className="admin-preview-access-card">
        <div className="admin-preview-access-logo">
          <img src={logo} alt="Alcateia" />
        </div>
        <h1>{title}</h1>
        <p>{description}</p>
        <ActionButton onClick={action} secondary>
          Voltar ao login
        </ActionButton>
      </div>
    </main>
  )
}

export default function AdminPreviewApp() {
  const [user, setUser] = useState<PreviewUser | null>(null)
  const [navigation, setNavigation] = useState<NavTab>("home")
  const [storeMode, setStoreMode] = useState<StoreMode>("buyer")
  const [sellerTab, setSellerTab] = useState<SellerTab>("summary")
  const [settingsDestination, setSettingsDestination] =
    useState<SettingsDestination | null>(null)
  const [cartCount, setCartCount] = useState(0)
  const [authNotice, setAuthNotice] = useState("")
  const [access, setAccess] =
    useState<"loading" | "ready" | "login" | "forbidden">("loading")
  const cartIconRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true

    getSession()
      .then(({ user: currentUser }) => {
        if (!active) return
        setUser(currentUser)
        setAccess("ready")
      })
      .catch((error: unknown) => {
        if (!active) return
        if (error instanceof PreviewApiError && error.status === 403) {
          setAccess("forbidden")
        } else {
          setAccess("login")
        }
      })

    return () => {
      active = false
    }
  }, [])

  async function signIn(email: string, password: string) {
    const result = await login(email, password)
    setAuthNotice("")
    setUser(result.user)
    setAccess("ready")
    window.location.replace("/admin-preview")
  }

  async function signOut() {
    try {
      await logout()
      setAuthNotice("")
    } catch {
      setAuthNotice(
        "A sessão local foi encerrada, mas não foi possível confirmar a revogação remota.",
      )
    } finally {
      setUser(null)
      setSettingsDestination(null)
      setAccess("login")
    }
  }

  if (access === "loading") {
    return (
      <main className="admin-preview-access" aria-live="polite">
        Verificando permissão…
      </main>
    )
  }

  if (access === "login") {
    return (
      <div
        className="admin-preview-app"
        style={{ background: BG, fontFamily: "'Outfit',sans-serif" }}
      >
        <AuthScreen onAuthenticate={signIn} notice={authNotice} />
      </div>
    )
  }

  if (access === "forbidden") {
    return (
      <div className="admin-preview-app">
        <AccessMessage
          title="Acesso negado"
          description="Esta conta não tem permissão para acessar a prévia administrativa."
          action={() => void signOut()}
        />
      </div>
    )
  }

  return (
    <div
      className="admin-preview-app"
      style={{ background: BG, fontFamily: "'Outfit',sans-serif" }}
    >
      <main className="admin-preview-scroll">
        <div className="admin-preview-content">
          {navigation === "home" && user && <PostsPage user={user} />}
          {navigation === "store" &&
            (storeMode === "buyer" ? (
              <MarketplacePage
                onCartCountChange={setCartCount}
                onSwitchToSeller={() => {
                  setStoreMode("seller")
                  setSellerTab("summary")
                }}
              />
            ) : (
              user && (
                <SellerPage
                  activeTab={sellerTab}
                  onTabChange={setSellerTab}
                  onSwitchToBuyer={() => setStoreMode("buyer")}
                  user={user}
                  onProfileChange={setUser}
                />
              )
            ))}
          {navigation === "settings" &&
            (settingsDestination === null ? (
              user && (
                <SettingsMenu
                  user={user}
                  onOpen={setSettingsDestination}
                  onSignOut={() => void signOut()}
                />
              )
            ) : (
              <section className="preview-stack">
                <div className="admin-preview-back">
                  <ActionButton
                    onClick={() => setSettingsDestination(null)}
                    secondary
                  >
                    Voltar às configurações
                  </ActionButton>
                </div>
                {settingsDestination === "orders" && <OrdersPage />}
                {settingsDestination === "profile" && (
                  <ProfilePage onProfileChange={setUser} />
                )}
                {settingsDestination === "account" && (
                  <AccountPage onAccountDeleted={signOut} />
                )}
              </section>
            ))}
        </div>
      </main>
      <BottomDock
        nav={navigation}
        setNav={(next) => {
          if (navigation === "settings" || next !== "settings") {
            setSettingsDestination(null)
          }
          if (next === "store") {
            setStoreMode("buyer")
            setSellerTab("summary")
          }
          setNavigation(next)
        }}
        setStorePage={(_page: StorePage) => {}}
        storeMode={storeMode}
        sellerTab={sellerTab}
        setSellerTab={setSellerTab}
        cartCount={cartCount}
        cartIconRef={cartIconRef}
      />
      <FlyingCartDot animation={null} />
    </div>
  )
}
