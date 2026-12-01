import {
  INFORMATIVOS,
  INFO_TYPE_COLORS,
} from "@/features/news/api/informatives"
import { BORDER, CARD } from "@/lib/theme"

export default function InformativosTab() {
  return (
    <div
      style={{
        padding: "0 20px 120px",
        display: "flex",
        flexDirection: "column",
        gap: 12,
      }}
    >
      {INFORMATIVOS.map((item) => (
        <div
          key={item.id}
          style={{
            background: CARD,
            border: `1px solid ${BORDER}`,
            borderRadius: 16,
            padding: "14px 16px",
            display: "flex",
            gap: 14,
            transition: "border-color 0.15s ease",
          }}
          onMouseEnter={(e) =>
            (e.currentTarget.style.borderColor = INFO_TYPE_COLORS[item.type])
          }
          onMouseLeave={(e) => (e.currentTarget.style.borderColor = BORDER)}
        >
          <div
            style={{
              width: 38,
              height: 38,
              borderRadius: 12,
              background: `${INFO_TYPE_COLORS[item.type]}22`,
              border: `1px solid ${INFO_TYPE_COLORS[item.type]}44`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: 18,
              flexShrink: 0,
            }}
          >
            {item.icon}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                marginBottom: 4,
              }}
            >
              <p
                style={{
                  margin: 0,
                  color: "#ddd",
                  fontSize: 13.5,
                  fontWeight: 700,
                  flex: 1,
                }}
              >
                {item.title}
              </p>
              <div
                style={{
                  width: 7,
                  height: 7,
                  borderRadius: "50%",
                  background: INFO_TYPE_COLORS[item.type],
                  flexShrink: 0,
                }}
              />
            </div>
            <p
              style={{
                margin: "0 0 8px",
                color: "#555",
                fontSize: 12.5,
                lineHeight: 1.55,
              }}
            >
              {item.body}
            </p>
            <span style={{ color: "#333", fontSize: 11, fontWeight: 500 }}>
              {item.date}
            </span>
          </div>
        </div>
      ))}
    </div>
  )
}
