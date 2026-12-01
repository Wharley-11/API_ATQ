import type { ReactNode } from "react"
import { BORDER, CARD } from "@/lib/theme"

export default function AppDialog({
  title,
  description,
  children,
  cancelLabel = "Cancelar",
  confirmLabel,
  destructive = false,
  confirmDisabled = false,
  onCancel,
  onConfirm,
}: {
  title: string
  description?: string
  children?: ReactNode
  cancelLabel?: string
  confirmLabel: string
  destructive?: boolean
  confirmDisabled?: boolean
  onCancel: () => void
  onConfirm: () => void
}) {
  return (
    <div
      role="presentation"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 600,
        display: "grid",
        placeItems: "center",
        padding: 24,
        background: "rgba(0,0,0,.72)",
        backdropFilter: "blur(5px)",
      }}
    >
      <section
        role="alertdialog"
        aria-modal="true"
        aria-label={title}
        style={{
          width: "100%",
          maxWidth: 340,
          padding: 20,
          borderRadius: 20,
          border: `1px solid ${BORDER}`,
          background: CARD,
          boxShadow: "0 24px 80px rgba(0,0,0,.65)",
        }}
      >
        <h2
          style={{
            margin: 0,
            color: "#fff",
            fontSize: 18,
            fontWeight: 700,
          }}
        >
          {title}
        </h2>
        {description && (
          <p
            style={{
              margin: "8px 0 0",
              color: "#64748b",
              fontSize: 13,
              lineHeight: 1.55,
            }}
          >
            {description}
          </p>
        )}
        {children && <div style={{ marginTop: 18 }}>{children}</div>}
        <div
          style={{
            display: "flex",
            justifyContent: "flex-end",
            gap: 10,
            marginTop: 20,
          }}
        >
          <button
            type="button"
            onClick={onCancel}
            style={{
              padding: "10px 14px",
              border: "none",
              background: "transparent",
              color: "#94a3b8",
              fontFamily: "'Outfit',sans-serif",
              fontWeight: 650,
              cursor: "pointer",
            }}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            disabled={confirmDisabled}
            onClick={onConfirm}
            style={{
              padding: "10px 16px",
              border: "none",
              borderRadius: 10,
              background: destructive ? "#dc2626" : "#fff",
              color: destructive ? "#fff" : "#0d0d0d",
              fontFamily: "'Outfit',sans-serif",
              fontWeight: 700,
              cursor: confirmDisabled ? "not-allowed" : "pointer",
              opacity: confirmDisabled ? 0.45 : 1,
            }}
          >
            {confirmLabel}
          </button>
        </div>
      </section>
    </div>
  )
}
