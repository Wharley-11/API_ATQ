import { useState } from "react"
import Field from "@/features/auth/components/Field"
import PasswordField from "@/features/auth/components/PasswordField"
import WaveText from "@/features/auth/components/WaveText"
import useAuthForm from "@/features/auth/hooks/useAuthForm"
import type { AuthTab } from "@/features/auth/types"
import { BG, BORDER, GLOW, PILL, SAFE_B, SAFE_T } from "@/lib/theme"
import PrivacyPolicyScreen from "@/screens/PrivacyPolicyScreen"
import TermsOfUseScreen from "@/screens/TermsOfUseScreen"
import appLogo from "@/logo_branco.png"

/* ─── AUTH ──────────────────────────────────────────────── */
export default function AuthScreen({
  onSuccess,
  onAuthenticate,
  notice,
}: {
  onSuccess?: () => void
  onAuthenticate?: (email: string, password: string) => Promise<void>
  notice?: string
}) {
  const {
    tab,
    setTab,
    showPassword: showPass,
    togglePassword,
    showPasswordConfirmation: showPassC,
    togglePasswordConfirmation,
    acceptedTerms,
    setAcceptedTerms,
    legalDocument,
    openLegalDocument,
    closeLegalDocument,
  } = useAuthForm()
  const [email, setEmail] = useState("")
  const [password, setPassword] = useState("")
  const [authError, setAuthError] = useState("")
  const [authLoading, setAuthLoading] = useState(false)
  const integratedLogin = Boolean(onAuthenticate)
  const activeIdx = tab === "login" ? 0 : 1
  const registrationBlocked = tab === "cadastro" && !acceptedTerms
  const loginBlocked = integratedLogin && (!email.trim() || !password)

  async function submitLogin() {
    if (!onAuthenticate) {
      onSuccess?.()
      return
    }

    setAuthError("")
    setAuthLoading(true)
    try {
      await onAuthenticate(email, password)
    } catch (reason) {
      setAuthError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível iniciar a sessão.",
      )
    } finally {
      setAuthLoading(false)
    }
  }

  if (legalDocument === "terms") {
    return <TermsOfUseScreen onBack={closeLegalDocument} />
  }

  if (legalDocument === "privacy") {
    return <PrivacyPolicyScreen onBack={closeLegalDocument} />
  }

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
      onKeyDown={(event) => {
        if (
          integratedLogin &&
          event.key === "Enter" &&
          event.target instanceof HTMLInputElement
        ) {
          event.preventDefault()
          if (!loginBlocked && !authLoading) void submitLogin()
        }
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
            src={appLogo}
            alt="Símbolo da Alcateia"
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
        <p
          role="note"
          style={{
            color: "#64748b",
            fontSize: 11,
            margin: "-12px 0 20px",
          }}
        >
          {integratedLogin
            ? "Prévia administrativa · acesso restrito"
            : "Prévia demonstrativa · dados fictícios e não persistentes"}
        </p>
        {notice && (
          <p className="preview-notice" role="status">
            {notice}
          </p>
        )}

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
          {(["login", "cadastro"] as AuthTab[]).map((t) => (
            <button
              key={t}
              disabled={integratedLogin && t === "cadastro"}
              onClick={() => {
                if (!integratedLogin || t === "login") setTab(t)
              }}
              style={{
                flex: 1,
                padding: "10px 0",
                background: "transparent",
                border: "none",
                borderRadius: 10,
                fontFamily: "'Outfit',sans-serif",
                fontSize: 13.5,
                fontWeight: 600,
                cursor:
                  integratedLogin && t === "cadastro"
                    ? "not-allowed"
                    : "pointer",
                position: "relative",
                zIndex: 1,
                color: tab === t ? "#0d0d0d" : "#555",
                transition: "color 0.25s ease",
                opacity: integratedLogin && t === "cadastro" ? 0.55 : 1,
              }}
            >
              {t === "login" ? "Login" : "Cadastrar"}
            </button>
          ))}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {!integratedLogin && tab === "cadastro" && (
            <Field
              label="Nome completo"
              type="text"
              placeholder="Wharley Saraiva"
            />
          )}
          <Field
            label="E-mail"
            type="email"
            placeholder="atq@exemplo.com"
            value={integratedLogin ? email : undefined}
            onChange={integratedLogin ? setEmail : undefined}
            autoComplete={integratedLogin ? "username" : undefined}
            required={integratedLogin}
          />
          <PasswordField
            label="Senha"
            placeholder="••••••••"
            show={showPass}
            onToggle={togglePassword}
            value={integratedLogin ? password : undefined}
            onChange={integratedLogin ? setPassword : undefined}
            autoComplete={integratedLogin ? "current-password" : undefined}
            required={integratedLogin}
          />
          {!integratedLogin && tab === "cadastro" && (
            <PasswordField
              label="Confirmar senha"
              placeholder="••••••••"
              show={showPassC}
              onToggle={togglePasswordConfirmation}
            />
          )}

          {!integratedLogin && tab === "login" && (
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
          {!integratedLogin && tab === "cadastro" && (
            <label
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: 10,
                cursor: "pointer",
              }}
            >
              <input
                type="checkbox"
                checked={acceptedTerms}
                onChange={(event) => setAcceptedTerms(event.target.checked)}
                required
                aria-required="true"
                style={{
                  width: 17,
                  height: 17,
                  accentColor: "#fff",
                  flexShrink: 0,
                  marginTop: 2,
                  cursor: "pointer",
                }}
              />
              <span
                style={{ color: "#475569", fontSize: 12.5, lineHeight: 1.5 }}
              >
                Aceito os{" "}
                <a
                  href="#termos-de-uso"
                  onClick={(event) => {
                    event.preventDefault()
                    openLegalDocument("terms")
                  }}
                  style={{
                    color: "#667891",
                    textDecoration: "underline",
                    cursor: "pointer",
                  }}
                >
                  termos de uso
                </a>{" "}
                e a{" "}
                <a
                  href="#politica-de-privacidade"
                  onClick={(event) => {
                    event.preventDefault()
                    openLegalDocument("privacy")
                  }}
                  style={{
                    color: "#667891",
                    textDecoration: "underline",
                    cursor: "pointer",
                  }}
                >
                  política de privacidade
                </a>
                . *
              </span>
            </label>
          )}

          {authError && (
            <p className="preview-notice error" role="alert">
              {authError}
            </p>
          )}
          <button
            onClick={() => {
              if (registrationBlocked || authLoading) return
              void submitLogin()
            }}
            disabled={registrationBlocked || loginBlocked || authLoading}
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
              cursor:
                registrationBlocked || loginBlocked || authLoading
                  ? "not-allowed"
                  : "pointer",
              opacity:
                registrationBlocked || loginBlocked || authLoading ? 0.45 : 1,
              transition: "opacity 0.15s ease",
            }}
            onMouseEnter={(e) => {
              if (!registrationBlocked && !loginBlocked && !authLoading)
                e.currentTarget.style.opacity = "0.88"
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.opacity =
                registrationBlocked || loginBlocked || authLoading
                  ? "0.45"
                  : "1"
            }}
          >
            {authLoading
              ? "Verificando..."
              : tab === "login"
                ? "Entrar"
                : "Criar conta"}
          </button>

          {!integratedLogin && (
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
          )}

          {!integratedLogin && <button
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
          </button>}
        </div>
      </div>
    </div>
  )
}
