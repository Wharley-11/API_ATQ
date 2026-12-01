import { useState } from "react"
import ana from "@/imports/IMG_5229__1_.png"
import AppDialog from "@/components/AppDialog"
import BottomSheet from "@/components/BottomSheet"
import type { AddToCart } from "@/features/store/types"
import { SETTINGS_GROUPS } from "@/features/settings/api/settings"
import type {
  SettingsDestination,
  SettingsPopup,
} from "@/features/settings/types"
import { ACCENT, BG, BORDER, CARD, GLOW, SAFE_T } from "@/lib/theme"
import AddressesScreen from "@/screens/AddressesScreen"
import EditProfileScreen from "@/screens/EditProfileScreen"
import type { ProfileData } from "@/screens/EditProfileScreen"
import HelpCenterScreen from "@/screens/HelpCenterScreen"
import NotificationsScreen from "@/screens/NotificationsScreen"
import OrdersScreen from "@/screens/OrdersScreen"
import PaymentsScreen from "@/screens/PaymentsScreen"
import PrivacySecurityScreen from "@/screens/PrivacySecurityScreen"
import WishlistScreen from "@/screens/WishlistScreen"

const DESTINATIONS: Record<string, SettingsDestination | SettingsPopup | "accessibility"> =
  {
    "edit-profile": "edit-profile",
    privacy: "privacy",
    notifications: "notifications",
    payments: "payments",
    language: "language",
    theme: "theme",
    accessibility: "accessibility",
    orders: "orders",
    wishlist: "wishlist",
    addresses: "addresses",
    help: "help",
    rate: "rate",
    "sign-out": "sign-out",
  }

export default function SettingsScreen({
  addToCart,
  onSignOut,
}: {
  addToCart: AddToCart
  onSignOut: () => void
}) {
  const [destination, setDestination] = useState<SettingsDestination | null>(
    null,
  )
  const [popup, setPopup] = useState<SettingsPopup>(null)
  const [language, setLanguage] = useState("Português (Brasil)")
  const [theme, setTheme] = useState("Escuro")
  const [rating, setRating] = useState(0)
  const [comment, setComment] = useState("")
  const [notice, setNotice] = useState("")
  const [profile, setProfile] = useState<ProfileData>({
    name: "Ana Dura",
    course: "Engenharia Química",
    photo: ana,
  })

  const back = () => setDestination(null)
  if (destination === "edit-profile")
    return (
      <EditProfileScreen profile={profile} onSave={setProfile} onBack={back} />
    )
  if (destination === "privacy") return <PrivacySecurityScreen onBack={back} />
  if (destination === "notifications")
    return <NotificationsScreen onBack={back} />
  if (destination === "payments") return <PaymentsScreen onBack={back} />
  if (destination === "orders")
    return <OrdersScreen onBack={back} addToCart={addToCart} />
  if (destination === "wishlist")
    return <WishlistScreen onBack={back} addToCart={addToCart} />
  if (destination === "addresses") return <AddressesScreen onBack={back} />
  if (destination === "help") return <HelpCenterScreen onBack={back} />

  const openItem = (key: string) => {
    const target = DESTINATIONS[key]
    if (
      target === "language" ||
      target === "theme" ||
      target === "rate" ||
      target === "sign-out"
    ) {
      setPopup(target)
      return
    }
    if (target === "accessibility") {
      setNotice("Recursos de acessibilidade estarão disponíveis em breve.")
      window.setTimeout(() => setNotice(""), 2400)
      return
    }
    setDestination(target)
  }

  const selectionList = (
    options: string[],
    selected: string,
    onSelect: (option: string) => void,
  ) => (
    <div
      style={{
        overflow: "hidden",
        border: `1px solid ${BORDER}`,
        borderRadius: 14,
      }}
    >
      {options.map((option, index) => {
        const active = selected === option
        return (
          <button
            key={option}
            type="button"
            onClick={() => onSelect(option)}
            style={{
              width: "100%",
              minHeight: 50,
              display: "flex",
              alignItems: "center",
              gap: 12,
              padding: "0 14px",
              border: "none",
              borderBottom:
                index === options.length - 1 ? "none" : `1px solid ${BORDER}`,
              background: active ? "rgba(63,59,202,.12)" : "transparent",
              color: active ? "#fff" : "#94a3b8",
              fontFamily: "'Outfit',sans-serif",
              fontSize: 13.5,
              textAlign: "left",
              cursor: "pointer",
            }}
          >
            <span
              style={{
                width: 18,
                height: 18,
                borderRadius: "50%",
                border: `2px solid ${active ? "#818cf8" : "#334155"}`,
                display: "grid",
                placeItems: "center",
              }}
            >
              {active && (
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: "50%",
                    background: "#818cf8",
                  }}
                />
              )}
            </span>
            {option}
          </button>
        )
      })}
    </div>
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
      <div
        style={{
          padding: `calc(${SAFE_T} + 24px) 20px 20px`,
          display: "flex",
          alignItems: "center",
          gap: 16,
          flexShrink: 0,
        }}
      >
        <div style={{ position: "relative", flexShrink: 0 }}>
          <img
            src={profile.photo}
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
            }}
          >
            {profile.name} - Diretora de Eventos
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
        ].map(([value, label], index) => (
          <div
            key={label}
            style={{
              flex: 1,
              padding: "14px 0",
              textAlign: "center",
              borderRight: index < 2 ? `1px solid ${BORDER}` : "none",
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
              {value}
            </p>
            <p style={{ margin: "2px 0 0", color: "#555", fontSize: 11.5 }}>
              {label}
            </p>
          </div>
        ))}
      </div>

      <div style={{ flex: 1, overflowY: "auto", padding: "0 20px 120px" }}>
        {SETTINGS_GROUPS.map((group) => (
          <section key={group.title} style={{ marginBottom: 20 }}>
            <p
              style={{
                margin: "0 0 8px 4px",
                color: "#333",
                fontSize: 11,
                fontWeight: 700,
                letterSpacing: ".08em",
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
              {group.items.map((item, index) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => openItem(item.key)}
                  style={{
                    width: "100%",
                    display: "flex",
                    alignItems: "center",
                    gap: 14,
                    padding: "14px 16px",
                    background: "transparent",
                    border: "none",
                    borderBottom:
                      index < group.items.length - 1
                        ? `1px solid ${BORDER}`
                        : "none",
                    cursor: "pointer",
                    textAlign: "left",
                  }}
                >
                  <span
                    style={{
                      flex: 1,
                      color: item.key === "sign-out" ? "#f87171" : "#ccc",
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
                    stroke="#334155"
                    strokeWidth="2"
                    strokeLinecap="round"
                  >
                    <polyline points="9 18 15 12 9 6" />
                  </svg>
                </button>
              ))}
            </div>
          </section>
        ))}
      </div>

      {notice && (
        <div
          role="status"
          style={{
            position: "fixed",
            left: "50%",
            bottom: 108,
            zIndex: 300,
            transform: "translateX(-50%)",
            width: "calc(100% - 40px)",
            maxWidth: 360,
            padding: "11px 14px",
            border: `1px solid ${BORDER}`,
            borderRadius: 12,
            background: "#172033",
            color: "#cbd5e1",
            fontSize: 12,
            textAlign: "center",
            boxShadow: "0 12px 30px rgba(0,0,0,.45)",
          }}
        >
          {notice}
        </div>
      )}

      {popup === "language" && (
        <BottomSheet title="Idioma e região" onClose={() => setPopup(null)}>
          <p
            style={{
              margin: "0 0 8px 2px",
              color: "#526174",
              fontSize: 10.5,
              fontWeight: 700,
              textTransform: "uppercase",
              letterSpacing: ".08em",
            }}
          >
            Idioma
          </p>
          {selectionList(
            ["English", "Español", "Português (Brasil)"],
            language,
            (option) => {
              setLanguage(option)
              setPopup(null)
            },
          )}
          <p
            style={{
              margin: "18px 0 8px 2px",
              color: "#526174",
              fontSize: 10.5,
              fontWeight: 700,
              textTransform: "uppercase",
              letterSpacing: ".08em",
            }}
          >
            Região
          </p>
          {selectionList(["Brasil"], "Brasil", () => {})}
        </BottomSheet>
      )}

      {popup === "theme" && (
        <BottomSheet title="Tema e aparência" onClose={() => setPopup(null)}>
          {selectionList(["Claro", "Escuro", "Sistema"], theme, (option) => {
            setTheme(option)
            setPopup(null)
          })}
        </BottomSheet>
      )}

      {popup === "rate" && (
        <BottomSheet title="Avaliar o app" onClose={() => setPopup(null)}>
          <p
            style={{
              margin: "0 0 14px",
              color: "#64748b",
              fontSize: 13,
            }}
          >
            Como está sendo sua experiência?
          </p>
          <div style={{ display: "flex", justifyContent: "center", gap: 10 }}>
            {[1, 2, 3, 4, 5].map((star) => (
              <button
                key={star}
                type="button"
                onClick={() => setRating(star)}
                aria-label={`${star} estrelas`}
                style={{
                  padding: 2,
                  border: "none",
                  background: "transparent",
                  color: star <= rating ? "#facc15" : "#334155",
                  cursor: "pointer",
                }}
              >
                <svg
                  width="34"
                  height="34"
                  viewBox="0 0 24 24"
                  fill="currentColor"
                  stroke="currentColor"
                  strokeWidth="1.5"
                >
                  <path d="m12 2.7 2.8 5.67 6.26.91-4.53 4.42 1.07 6.24L12 17l-5.6 2.94 1.07-6.24-4.53-4.42 6.26-.91L12 2.7Z" />
                </svg>
              </button>
            ))}
          </div>
          <textarea
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            placeholder="Comentário opcional"
            rows={4}
            style={{
              width: "100%",
              marginTop: 18,
              resize: "none",
              padding: 13,
              border: `1px solid ${BORDER}`,
              borderRadius: 12,
              outline: "none",
              background: "#0d1726",
              color: "#e2e8f0",
              fontFamily: "'Outfit',sans-serif",
              fontSize: 13,
            }}
          />
          <button
            type="button"
            disabled={!rating}
            onClick={() => {
              setPopup(null)
              setRating(0)
              setComment("")
              setNotice("Obrigado pela sua avaliação.")
            }}
            style={{
              width: "100%",
              marginTop: 14,
              padding: 14,
              border: "none",
              borderRadius: 13,
              background: "#fff",
              color: "#0d0d0d",
              fontFamily: "'Outfit',sans-serif",
              fontWeight: 700,
              cursor: rating ? "pointer" : "not-allowed",
              opacity: rating ? 1 : 0.45,
            }}
          >
            Enviar avaliação
          </button>
        </BottomSheet>
      )}

      {popup === "sign-out" && (
        <AppDialog
          title="Sair da sua conta?"
          description="Você precisará entrar novamente para acessar seu perfil, pedidos e preferências."
          confirmLabel="Sair"
          destructive
          onCancel={() => setPopup(null)}
          onConfirm={onSignOut}
        />
      )}
    </div>
  )
}
