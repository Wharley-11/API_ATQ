import type { ReactNode } from "react"
import { BORDER, CARD } from "@/lib/theme"

export default function IconButton({
  children,
  onClick,
}: {
  children: ReactNode
  onClick?: () => void
}) {
  return (
    <button
      onClick={onClick}
      style={{
        width: 40,
        height: 40,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        background: CARD,
        border: `1px solid ${BORDER}`,
        borderRadius: 12,
        cursor: "pointer",
        color: "#888",
        transition: "all 0.15s ease",
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.background = "#1a1a1a"
        e.currentTarget.style.color = "#ccc"
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.background = CARD
        e.currentTarget.style.color = "#888"
      }}
    >
      {children}
    </button>
  )
}
