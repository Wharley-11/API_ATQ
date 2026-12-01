import type { ReactNode } from "react"
import { BG, BORDER, SAFE_B, SAFE_T } from "@/lib/theme"

interface LegalSection {
  title: string
  content: ReactNode
}

interface LegalDocumentProps {
  title: string
  description: string
  sections: LegalSection[]
  onBack: () => void
}

export default function LegalDocument({
  title,
  description,
  sections,
  onBack,
}: LegalDocumentProps) {
  return (
    <main
      style={{
        width: "100%",
        height: "100%",
        overflowY: "auto",
        background: BG,
        color: "#cbd5e1",
        padding: `calc(${SAFE_T} + 24px) 20px calc(${SAFE_B} + 48px)`,
      }}
    >
      <article style={{ width: "100%", maxWidth: 720, margin: "0 auto" }}>
        <button
          type="button"
          onClick={onBack}
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 28,
            padding: 0,
            border: "none",
            background: "transparent",
            color: "#94a3b8",
            fontFamily: "'Outfit',sans-serif",
            fontSize: 13,
            fontWeight: 600,
            cursor: "pointer",
          }}
        >
          <span aria-hidden="true">←</span>
          Voltar ao cadastro
        </button>

        <header
          style={{
            marginBottom: 36,
            paddingBottom: 28,
            borderBottom: `1px solid ${BORDER}`,
          }}
        >
          <p
            style={{
              margin: "0 0 10px",
              color: "#818cf8",
              fontSize: 11,
              fontWeight: 700,
              letterSpacing: "0.16em",
              textTransform: "uppercase",
            }}
          >
            Alcateia App
          </p>
          <h1
            style={{
              margin: 0,
              color: "#fff",
              fontSize: 30,
              lineHeight: 1.15,
              letterSpacing: "-0.025em",
            }}
          >
            {title}
          </h1>
          <p
            style={{
              margin: "16px 0 0",
              maxWidth: 620,
              color: "#64748b",
              fontSize: 14,
              lineHeight: 1.7,
            }}
          >
            {description}
          </p>
          <p style={{ margin: "14px 0 0", color: "#334155", fontSize: 11 }}>
            Última atualização: 24 de junho de 2025
          </p>
        </header>

        <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
          {sections.map((section, index) => (
            <section key={section.title}>
              <h2
                style={{
                  margin: "0 0 10px",
                  color: "#fff",
                  fontSize: 17,
                  lineHeight: 1.35,
                }}
              >
                {index + 1}. {section.title}
              </h2>
              <div
                style={{
                  color: "#64748b",
                  fontSize: 13.5,
                  lineHeight: 1.75,
                }}
              >
                {section.content}
              </div>
            </section>
          ))}
        </div>
      </article>
    </main>
  )
}
