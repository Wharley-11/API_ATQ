import { useState } from "react"
import { BORDER, CARD } from "@/lib/theme"

export default function PasswordField({
  label,
  placeholder,
  show,
  onToggle,
  value,
  onChange,
  autoComplete,
  required,
}: {
  label: string
  placeholder: string
  show: boolean
  onToggle: () => void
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
      <div style={{ position: "relative" }}>
        <input
          type={show ? "text" : "password"}
          placeholder={placeholder}
          value={value}
          onChange={(event) => onChange?.(event.target.value)}
          autoComplete={autoComplete}
          required={required}
          onFocus={() => setF(true)}
          onBlur={() => setF(false)}
          style={{
            width: "100%",
            padding: "13px 44px 13px 16px",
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
        <button
          type="button"
          onClick={onToggle}
          style={{
            position: "absolute",
            right: 14,
            top: "50%",
            transform: "translateY(-50%)",
            background: "none",
            border: "none",
            cursor: "pointer",
            color: "#444",
            padding: 0,
            display: "flex",
            alignItems: "center",
          }}
        >
          {show ? (
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24" />
              <line x1="1" y1="1" x2="23" y2="23" />
            </svg>
          ) : (
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
          )}
        </button>
      </div>
    </div>
  )
}
