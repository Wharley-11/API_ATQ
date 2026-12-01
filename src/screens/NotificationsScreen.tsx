import { useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import ToggleRow from "@/components/ToggleRow"
import { BG, BORDER, CARD } from "@/lib/theme"

const NOTIFICATIONS = [
  ["purchases", "Compras", "Ofertas e confirmações de compra"],
  ["orders", "Pedidos", "Atualizações de separação e entrega"],
  ["payments", "Pagamentos", "Cobranças, estornos e comprovantes"],
  ["events", "Eventos", "Lembretes e mudanças em eventos"],
  ["posts", "Novas postagens", "Novidades da comunidade"],
  ["calendar", "Calendário", "Compromissos e prazos próximos"],
] as const

export default function NotificationsScreen({
  onBack,
}: {
  onBack: () => void
}) {
  const [values, setValues] = useState<Record<string, boolean>>(
    Object.fromEntries(NOTIFICATIONS.map(([key]) => [key, true])),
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
      <ScreenHeader title="Notificações" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "20px 20px 120px" }}>
        <p
          style={{
            margin: "0 0 8px 4px",
            color: "#475569",
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: ".08em",
            textTransform: "uppercase",
          }}
        >
          Tipos de notificação
        </p>
        <div
          style={{
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            background: CARD,
            overflow: "hidden",
          }}
        >
          {NOTIFICATIONS.map(([key, label, description], index) => (
            <ToggleRow
              key={key}
              label={label}
              description={description}
              checked={values[key]}
              isLast={index === NOTIFICATIONS.length - 1}
              onChange={(checked) =>
                setValues((current) => ({ ...current, [key]: checked }))
              }
            />
          ))}
        </div>
      </div>
    </div>
  )
}
