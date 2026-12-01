import { BORDER } from "@/lib/theme"

export default function ToggleRow({
  label,
  description,
  checked,
  onChange,
  isLast = false,
}: {
  label: string
  description?: string
  checked: boolean
  onChange: (checked: boolean) => void
  isLast?: boolean
}) {
  return (
    <label
      style={{
        minHeight: 62,
        padding: "12px 14px",
        display: "flex",
        alignItems: "center",
        gap: 14,
        borderBottom: isLast ? "none" : `1px solid ${BORDER}`,
        cursor: "pointer",
      }}
    >
      <span style={{ flex: 1 }}>
        <span
          style={{
            display: "block",
            color: "#d8dee9",
            fontSize: 14,
            fontWeight: 550,
          }}
        >
          {label}
        </span>
        {description && (
          <span
            style={{
              display: "block",
              marginTop: 3,
              color: "#526174",
              fontSize: 11.5,
              lineHeight: 1.4,
            }}
          >
            {description}
          </span>
        )}
      </span>
      <span
        style={{
          position: "relative",
          width: 42,
          height: 24,
          borderRadius: 99,
          background: checked ? "rgb(63,59,202)" : "#273244",
          transition: "background 0.2s ease",
          flexShrink: 0,
        }}
      >
        <input
          type="checkbox"
          checked={checked}
          onChange={(event) => onChange(event.target.checked)}
          style={{
            position: "absolute",
            opacity: 0,
            pointerEvents: "none",
          }}
        />
        <span
          style={{
            position: "absolute",
            top: 3,
            left: checked ? 21 : 3,
            width: 18,
            height: 18,
            borderRadius: "50%",
            background: "#fff",
            boxShadow: "0 1px 4px rgba(0,0,0,.35)",
            transition: "left 0.2s cubic-bezier(.4,0,.2,1)",
          }}
        />
      </span>
    </label>
  )
}
