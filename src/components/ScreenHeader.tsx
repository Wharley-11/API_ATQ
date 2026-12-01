import { BG, BORDER, SAFE_T } from "@/lib/theme"

export default function ScreenHeader({
  title,
  onBack,
  action,
}: {
  title: string
  onBack: () => void
  action?: React.ReactNode
}) {
  return (
    <header
      style={{
        padding: `calc(${SAFE_T} + 12px) 16px 12px`,
        display: "flex",
        alignItems: "center",
        gap: 12,
        background: BG,
        borderBottom: `1px solid ${BORDER}`,
        flexShrink: 0,
      }}
    >
      <button
        type="button"
        onClick={onBack}
        aria-label="Voltar"
        style={{
          width: 40,
          height: 40,
          borderRadius: 12,
          border: "none",
          background: "transparent",
          color: "#cbd5e1",
          display: "grid",
          placeItems: "center",
          cursor: "pointer",
        }}
      >
        <svg
          width="21"
          height="21"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M19 12H5" />
          <path d="m12 19-7-7 7-7" />
        </svg>
      </button>
      <h1
        style={{
          flex: 1,
          margin: 0,
          color: "#fff",
          fontSize: 18,
          fontWeight: 700,
          letterSpacing: "-0.01em",
        }}
      >
        {title}
      </h1>
      {action}
    </header>
  )
}
