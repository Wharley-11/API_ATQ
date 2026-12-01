import { useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import SettingsInput from "@/components/SettingsInput"
import { BG, BORDER, CARD } from "@/lib/theme"

const EMPTY_CARD = { number: "", name: "", expiry: "", cvv: "" }

export default function PaymentsScreen({ onBack }: { onBack: () => void }) {
  const [credit, setCredit] = useState(EMPTY_CARD)
  const [debit, setDebit] = useState(EMPTY_CARD)
  const [cpf, setCpf] = useState("")
  const [saved, setSaved] = useState(false)

  const cardFields = (type: "credit" | "debit") => {
    const card = type === "credit" ? credit : debit
    const setCard = type === "credit" ? setCredit : setDebit
    return (
      <div style={{ display: "grid", gap: 14 }}>
        <SettingsInput
          label="Número do cartão"
          value={card.number}
          onChange={(number) => setCard({ ...card, number })}
          inputMode="numeric"
          placeholder="0000 0000 0000 0000"
        />
        <SettingsInput
          label="Nome impresso"
          value={card.name}
          onChange={(name) => setCard({ ...card, name })}
          placeholder="Nome completo"
        />
        <div
          style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}
        >
          <SettingsInput
            label="Validade"
            value={card.expiry}
            onChange={(expiry) => setCard({ ...card, expiry })}
            inputMode="numeric"
            placeholder="MM/AA"
          />
          <SettingsInput
            label="CVV"
            value={card.cvv}
            onChange={(cvv) => setCard({ ...card, cvv })}
            inputMode="numeric"
            placeholder="000"
          />
        </div>
      </div>
    )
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
      <ScreenHeader title="Pagamentos" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "20px 20px 120px" }}>
        {[
          ["Cartão de crédito", cardFields("credit")],
          ["Cartão de débito", cardFields("debit")],
        ].map(([title, fields]) => (
          <section
            key={String(title)}
            style={{
              marginBottom: 18,
              padding: 16,
              border: `1px solid ${BORDER}`,
              borderRadius: 16,
              background: CARD,
            }}
          >
            <h2 style={{ margin: "0 0 16px", color: "#fff", fontSize: 15 }}>
              {title}
            </h2>
            {fields}
          </section>
        ))}
        <SettingsInput
          label="CPF do titular"
          value={cpf}
          onChange={setCpf}
          inputMode="numeric"
          placeholder="000.000.000-00"
        />
        {saved && (
          <p style={{ color: "#22c55e", fontSize: 12, textAlign: "center" }}>
            Dados salvos neste protótipo.
          </p>
        )}
        <button
          type="button"
          onClick={() => setSaved(true)}
          style={{
            width: "100%",
            marginTop: 22,
            padding: 15,
            border: "none",
            borderRadius: 14,
            background: "#fff",
            color: "#0d0d0d",
            fontFamily: "'Outfit',sans-serif",
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          Salvar
        </button>
      </div>
    </div>
  )
}
