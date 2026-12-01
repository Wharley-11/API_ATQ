import { BORDER, CARD } from "@/lib/theme"

export default function SettingsInput({
  label,
  value,
  onChange,
  placeholder,
  type = "text",
  inputMode,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  placeholder?: string
  type?: string
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"]
}) {
  return (
    <label style={{ display: "block" }}>
      <span
        style={{
          display: "block",
          margin: "0 0 7px 2px",
          color: "#64748b",
          fontSize: 10.5,
          fontWeight: 700,
          letterSpacing: ".07em",
          textTransform: "uppercase",
        }}
      >
        {label}
      </span>
      <input
        type={type}
        inputMode={inputMode}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        style={{
          width: "100%",
          padding: "13px 14px",
          borderRadius: 12,
          border: `1px solid ${BORDER}`,
          outline: "none",
          background: CARD,
          color: "#e2e8f0",
          fontFamily: "'Outfit',sans-serif",
          fontSize: 14,
        }}
      />
    </label>
  )
}
