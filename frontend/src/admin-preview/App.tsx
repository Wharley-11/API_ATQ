import { useEffect, useState } from "react"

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

type PreviewSection = "marketplace" | "orders" | "posts" | "profile" | "account"

const SECTIONS: Array<{ id: PreviewSection; label: string }> = [
  { id: "marketplace", label: "Marketplace" },

  { id: "orders", label: "Pedidos" },

  { id: "posts", label: "Feed e posts" },

  { id: "profile", label: "Perfil" },

  { id: "account", label: "Conta" },
]

function LoginPanel({
  onLogin,

  notice,
}: {
  onLogin: (email: string, password: string) => Promise<void>

  notice: string
}) {
  const [email, setEmail] = useState("")

  const [password, setPassword] = useState("")

  const [error, setError] = useState("")

  const [loading, setLoading] = useState(false)

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()

    setError("")

    setLoading(true)

    try {
      await onLogin(email, password)
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível iniciar a sessão.",
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="preview-login">
      <section className="preview-panel">
        <div className="preview-brand-mark" aria-hidden="true">
          A
        </div>
        <h1>Prévia administrativa</h1>
        <p className="muted">
          Entre com uma conta autorizada para visualizar a prévia Alcateia.
        </p>
        {notice && <p className="preview-notice">{notice}</p>}
        {error && <p className="preview-notice error">{error}</p>}
        <form className="preview-form" onSubmit={submit}>
          <label>
            E-mail
            <input
              autoComplete="username"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            Senha
            <input
              autoComplete="current-password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          <button className="button-primary" disabled={loading} type="submit">
            {loading ? "Verificando..." : "Entrar"}
          </button>
        </form>
      </section>
    </main>
  )
}

export default function AdminPreviewApp() {
  const [user, setUser] = useState<PreviewUser | null>(null)

  const [section, setSection] = useState<PreviewSection>("marketplace")

  const [authNotice, setAuthNotice] = useState("")

  const [access, setAccess] =
    useState<"loading" | "ready" | "login" | "forbidden">(
      "loading",
    )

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

      setAccess("login")
    }
  }

  if (access === "loading") {
    return <main className="preview-loading">Verificando permissão…</main>
  }

  if (access === "login")
    return <LoginPanel onLogin={signIn} notice={authNotice} />

  if (access === "forbidden") {
    return (
      <main className="preview-login">
        <section className="preview-panel">
          <h1>Acesso negado</h1>
          <p className="preview-notice error">
            Esta conta não tem permissão para acessar a prévia administrativa.
          </p>
          <button
            className="button-secondary"
            onClick={() => {
              void signOut()
            }}
            type="button"
          >
            Voltar ao login
          </button>
        </section>
      </main>
    )
  }

  return (
    <main className="preview-shell">
      <header className="preview-header">
        <div className="preview-brand">
          <div className="preview-brand-mark" aria-hidden="true">
            A
          </div>
          <div>
            <h1>Alcateia</h1>
            <p>Prévia administrativa</p>
          </div>
        </div>
        <div className="preview-user">
          <span>{user?.name || user?.username}</span>
          <button className="button-secondary" onClick={() => void signOut()}>
            Sair
          </button>
        </div>
      </header>

      <nav className="preview-nav" aria-label="Seções da prévia">
        {SECTIONS.map((item) => (
          <button
            key={item.id}
            aria-current={section === item.id ? "page" : undefined}
            onClick={() => setSection(item.id)}
            type="button"
          >
            {item.label}
          </button>
        ))}
      </nav>

      {section === "marketplace" && <MarketplacePage />}
      {section === "orders" && <OrdersPage />}
      {section === "posts" && <PostsPage user={user!} />}
      {section === "profile" && <ProfilePage onProfileChange={setUser} />}
      {section === "account" && <AccountPage onAccountDeleted={signOut} />}
    </main>
  )
}
