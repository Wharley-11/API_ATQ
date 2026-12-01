import type { ReactNode } from "react"
import { BORDER, CARD, SAFE_B } from "@/lib/theme"

export default function BottomSheet({
  title,
  children,
  onClose,
}: {
  title: string
  children: ReactNode
  onClose: () => void
}) {
  return (
    <div
      role="presentation"
      onClick={onClose}
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 500,
        display: "flex",
        alignItems: "flex-end",
        background: "rgba(0,0,0,.68)",
        backdropFilter: "blur(4px)",
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
        style={{
          width: "100%",
          maxHeight: "82dvh",
          overflowY: "auto",
          padding: `10px 20px calc(${SAFE_B} + 22px)`,
          border: `1px solid ${BORDER}`,
          borderBottom: "none",
          borderRadius: "24px 24px 0 0",
          background: CARD,
          boxShadow: "0 -18px 60px rgba(0,0,0,.5)",
        }}
      >
        <div
          style={{
            width: 38,
            height: 4,
            borderRadius: 99,
            background: "#334155",
            margin: "0 auto 18px",
          }}
        />
        <h2
          style={{
            margin: "0 0 18px",
            color: "#fff",
            fontSize: 18,
            fontWeight: 700,
          }}
        >
          {title}
        </h2>
        {children}
      </section>
    </div>
  )
}
