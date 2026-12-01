import { PILL } from "@/lib/theme"

interface SlidingPillItem<T extends string> {
  key: T
  label: string
}

/* ─── Sliding Pill Menu ─────────────────────────────────── */
export default function SlidingPillMenu<T extends string>({
  items,
  active,
  onSelect,
}: {
  items: SlidingPillItem<T>[]
  active: T
  onSelect: (k: T) => void
}) {
  const idx = items.findIndex((i) => i.key === active)
  return (
    <div
      style={{
        position: "relative",
        display: "flex",
        alignItems: "center",
        background: PILL,
        border: `1px solid #272727`,
        borderRadius: 20,
        padding: "4px",
        flex: 1,
      }}
    >
      <div
        style={{
          position: "absolute",
          top: 4,
          bottom: 4,
          left: `calc(4px + ${idx} * (100% - 8px) / ${items.length})`,
          width: `calc((100% - 8px) / ${items.length})`,
          background: "#fff",
          borderRadius: 16,
          transition: "left 0.28s cubic-bezier(0.4,0,0.2,1)",
          pointerEvents: "none",
        }}
      />
      {items.map(({ key, label }) => {
        const on = active === key
        return (
          <button
            key={key}
            onClick={() => onSelect(key)}
            style={{
              flex: 1,
              padding: "7px 10px",
              background: "transparent",
              border: "none",
              borderRadius: 16,
              fontFamily: "'Outfit',sans-serif",
              fontSize: 12,
              fontWeight: on ? 700 : 500,
              cursor: "pointer",
              whiteSpace: "nowrap",
              letterSpacing: "0.01em",
              color: on ? "#0d0d0d" : "#666",
              position: "relative",
              zIndex: 1,
              transition: "color 0.25s ease",
            }}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}
