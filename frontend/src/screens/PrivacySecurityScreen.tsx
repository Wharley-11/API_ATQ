import { useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import ToggleRow from "@/components/ToggleRow"
import { BG, BORDER, CARD } from "@/lib/theme"

const GROUPS = [
  {
    title: "App",
    items: [
      [
        "profile",
        "Perfil visível",
        "Permitir que estudantes encontrem seu perfil",
      ],
      [
        "biometric",
        "Login biométrico",
        "Usar biometria disponível neste dispositivo",
      ],
      ["alerts", "Alertas de login", "Avisar sobre novos acessos à sua conta"],
    ],
  },
  {
    title: "Conta",
    items: [
      [
        "twoFactor",
        "Autenticação em dois fatores",
        "Adicionar uma etapa extra de segurança",
      ],
      [
        "sharing",
        "Compartilhamento de dados",
        "Permitir dados anônimos para melhorar o app",
      ],
      [
        "sessions",
        "Sessões ativas",
        "Manter acesso em outros dispositivos reconhecidos",
      ],
    ],
  },
] as const

export default function PrivacySecurityScreen({
  onBack,
}: {
  onBack: () => void
}) {
  const [values, setValues] = useState<Record<string, boolean>>({
    profile: true,
    biometric: false,
    alerts: true,
    twoFactor: false,
    sharing: false,
    sessions: true,
  })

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
      <ScreenHeader title="Privacidade e segurança" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "20px 20px 120px" }}>
        {GROUPS.map((group) => (
          <section key={group.title} style={{ marginBottom: 22 }}>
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
              {group.title}
            </p>
            <div
              style={{
                border: `1px solid ${BORDER}`,
                borderRadius: 16,
                background: CARD,
                overflow: "hidden",
              }}
            >
              {group.items.map(([key, label, description], index) => (
                <ToggleRow
                  key={key}
                  label={label}
                  description={description}
                  checked={values[key]}
                  isLast={index === group.items.length - 1}
                  onChange={(checked) =>
                    setValues((current) => ({ ...current, [key]: checked }))
                  }
                />
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  )
}
