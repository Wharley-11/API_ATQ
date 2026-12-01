import { useMemo, useState } from "react"
import ScreenHeader from "@/components/ScreenHeader"
import { FAQS } from "@/features/settings/api/help"
import { BG, BORDER, CARD } from "@/lib/theme"

const CATEGORIES = [
  "Todos",
  "Pedidos",
  "Pagamentos",
  "Conta",
  "Entrega",
] as const

export default function HelpCenterScreen({ onBack }: { onBack: () => void }) {
  const [search, setSearch] = useState("")
  const [category, setCategory] = useState<typeof CATEGORIES[number]>("Todos")
  const [expanded, setExpanded] = useState<number | null>(null)
  const [supportRequested, setSupportRequested] = useState(false)
  const filtered = useMemo(
    () =>
      FAQS.filter(
        (item) =>
          (category === "Todos" || item.category === category) &&
          `${item.question} ${item.answer}`
            .toLowerCase()
            .includes(search.toLowerCase()),
      ),
    [category, search],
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
      <ScreenHeader title="Central de ajuda" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "18px 20px 120px" }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 10,
            padding: "11px 14px",
            border: `1px solid ${BORDER}`,
            borderRadius: 14,
            background: CARD,
          }}
        >
          <svg
            width="17"
            height="17"
            viewBox="0 0 24 24"
            fill="none"
            stroke="#64748b"
            strokeWidth="2"
          >
            <circle cx="11" cy="11" r="8" />
            <path d="m21 21-4.35-4.35" />
          </svg>
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Buscar ajuda..."
            style={{
              flex: 1,
              border: "none",
              outline: "none",
              background: "transparent",
              color: "#e2e8f0",
              fontFamily: "'Outfit',sans-serif",
              fontSize: 13.5,
            }}
          />
        </div>
        <div
          style={{
            overflowX: "auto",
            margin: "14px -20px 18px",
            padding: "0 20px",
          }}
        >
          <div style={{ display: "flex", gap: 8, width: "max-content" }}>
            {CATEGORIES.map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setCategory(item)}
                style={{
                  padding: "8px 12px",
                  border: `1px solid ${category === item ? "#fff" : BORDER}`,
                  borderRadius: 99,
                  background: category === item ? "#fff" : CARD,
                  color: category === item ? "#0d0d0d" : "#64748b",
                  fontFamily: "'Outfit',sans-serif",
                  fontSize: 11.5,
                  fontWeight: 650,
                  cursor: "pointer",
                }}
              >
                {item}
              </button>
            ))}
          </div>
        </div>
        <div
          style={{
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            background: CARD,
            overflow: "hidden",
          }}
        >
          {filtered.map((item, index) => {
            const originalIndex = FAQS.indexOf(item)
            const open = expanded === originalIndex
            return (
              <div
                key={item.question}
                style={{
                  borderBottom:
                    index === filtered.length - 1
                      ? "none"
                      : `1px solid ${BORDER}`,
                }}
              >
                <button
                  type="button"
                  onClick={() => setExpanded(open ? null : originalIndex)}
                  style={{
                    width: "100%",
                    display: "flex",
                    alignItems: "center",
                    gap: 12,
                    padding: "14px",
                    border: "none",
                    background: "transparent",
                    color: "#d8dee9",
                    textAlign: "left",
                    fontFamily: "'Outfit',sans-serif",
                    fontSize: 13,
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  <span style={{ flex: 1 }}>{item.question}</span>
                  <span
                    style={{
                      color: "#526174",
                      fontSize: 18,
                      transform: open ? "rotate(45deg)" : "none",
                      transition: "transform .2s",
                    }}
                  >
                    +
                  </span>
                </button>
                {open && (
                  <p
                    style={{
                      margin: 0,
                      padding: "0 14px 15px",
                      color: "#64748b",
                      fontSize: 12.5,
                      lineHeight: 1.6,
                    }}
                  >
                    {item.answer}
                  </p>
                )}
              </div>
            )
          })}
        </div>
        {supportRequested && (
          <p
            style={{
              margin: "18px 0 0",
              color: "#4ade80",
              fontSize: 12.5,
              textAlign: "center",
            }}
          >
            Solicitação iniciada. Nossa equipe responderá pelo e-mail da conta.
          </p>
        )}
        <button
          type="button"
          onClick={() => setSupportRequested(true)}
          style={{
            width: "100%",
            marginTop: 22,
            padding: 14,
            border: "none",
            borderRadius: 14,
            background: "#fff",
            color: "#0d0d0d",
            fontFamily: "'Outfit',sans-serif",
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          {supportRequested ? "Suporte contatado" : "Falar com o suporte"}
        </button>
      </div>
    </div>
  )
}
