import { useState } from "react"
import { BORDER, CARD } from "@/lib/theme"

export default function Field({
  label,
  type,
  placeholder,
  value,
  onChange,
  autoComplete,
  required,
}: {
  label: string
  type: string
  placeholder: string
  value?: string
  onChange?: (value: string) => void
  autoComplete?: string
  required?: boolean
}) {
  const [f, setF] = useState(false)
  return (
    <div>
      <label
        style={{
          display: "block",
          color: "#94A3B8",
          fontSize: 11,
          fontWeight: 700,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          marginBottom: 8,
          fontFamily: "'Outfit',sans-serif",
        }}
      >
        {label}
      </label>
      <input
        type={type}
        placeholder={placeholder}
        value={value}
        onChange={(event) => onChange?.(event.target.value)}
        autoComplete={autoComplete}
        required={required}
        onFocus={() => setF(true)}
        onBlur={() => setF(false)}
        style={{
          width: "100%",
          padding: "13px 16px",
          background: CARD,
          border: `1.5px solid ${f ? "#333" : BORDER}`,
          borderRadius: 12,
          color: "#e8e8e8",
          fontSize: 14,
          fontFamily: "'Outfit',sans-serif",
          outline: "none",
          boxSizing: "border-box",
          transition: "border-color 0.15s ease",
        }}
      />
    </div>
  )
}
