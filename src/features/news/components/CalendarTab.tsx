import { NEWS_POSTS } from "@/features/news/api/posts"
import type { Post } from "@/features/news/types"
import { ACCENT, BORDER, CARD } from "@/lib/theme"

/* ─── CALENDAR TAB ──────────────────────────────────────── */
const TAG_COLORS: Record<string, string> = {
  Festa: "#7c3aed",
  Eventos: "#0891b2",
  Esportes: "#16a34a",
  Tecnologia: "#d97706",
}

export default function CalendarTab({
  onLegendClick,
}: {
  onLegendClick: (postId: number) => void
}) {
  const now = new Date()
  const year = now.getFullYear()
  const month = now.getMonth()
  const today = now.getDate()
  const firstDay = new Date(year, month, 1).getDay() // 0=Sun
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const monthName = now.toLocaleString("pt-BR", {
    month: "long",
    year: "numeric",
  })

  const eventDays: Record<number, Post> = {}
  NEWS_POSTS.forEach((p) => {
    eventDays[p.eventDay] = p
  })

  const cells: (number | null)[] = [
    ...Array(firstDay).fill(null),
    ...Array.from({ length: daysInMonth }, (_, i) => i + 1),
  ]
  while (cells.length % 7 !== 0) cells.push(null)

  const WEEKDAYS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]

  return (
    <div style={{ padding: "0 20px 120px" }}>
      {/* Month label */}
      <h3
        style={{
          margin: "0 0 16px",
          color: "#fff",
          fontSize: 16,
          fontWeight: 700,
          textTransform: "capitalize",
          letterSpacing: "-0.01em",
        }}
      >
        {monthName}
      </h3>

      {/* Weekday headers */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7,1fr)",
          gap: 4,
          marginBottom: 8,
        }}
      >
        {WEEKDAYS.map((d) => (
          <div
            key={d}
            style={{
              textAlign: "center",
              color: "#444",
              fontSize: 10.5,
              fontWeight: 600,
              letterSpacing: "0.04em",
            }}
          >
            {d}
          </div>
        ))}
      </div>

      {/* Day grid */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(7,1fr)",
          gap: 4,
        }}
      >
        {cells.map((day, i) => {
          if (!day) return <div key={i} />
          const post = eventDays[day]
          const isToday = day === today
          const color = post ? (TAG_COLORS[post.tag] ?? ACCENT) : undefined
          return (
            <div
              key={i}
              onClick={() => post && onLegendClick(post.id)}
              style={{
                aspectRatio: "1",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                borderRadius: 10,
                background: isToday
                  ? "rgba(255,255,255,0.08)"
                  : post
                    ? `${color}22`
                    : "transparent",
                border: isToday
                  ? `1px solid rgba(255,255,255,0.15)`
                  : post
                    ? `1px solid ${color}44`
                    : "1px solid transparent",
                cursor: post ? "pointer" : "default",
                position: "relative",
                transition: "background 0.15s ease",
              }}
            >
              <span
                style={{
                  fontSize: 13,
                  fontWeight: isToday ? 700 : post ? 600 : 400,
                  color: isToday ? "#fff" : post ? color : "#555",
                }}
              >
                {day}
              </span>
              {post && (
                <div
                  style={{
                    position: "absolute",
                    bottom: 4,
                    left: "50%",
                    transform: "translateX(-50%)",
                    width: 4,
                    height: 4,
                    borderRadius: "50%",
                    background: color,
                  }}
                />
              )}
            </div>
          )
        })}
      </div>

      {/* Legend */}
      <div
        style={{
          marginTop: 24,
          display: "flex",
          flexDirection: "column",
          gap: 8,
        }}
      >
        <p
          style={{
            margin: "0 0 8px",
            color: "#333",
            fontSize: 11,
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
          }}
        >
          Eventos do mês
        </p>
        {NEWS_POSTS.map((post) => (
          <button
            key={post.id}
            onClick={() => onLegendClick(post.id)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 12,
              padding: "10px 14px",
              background: CARD,
              border: `1px solid ${BORDER}`,
              borderRadius: 14,
              cursor: "pointer",
              textAlign: "left",
              transition: "border-color 0.15s ease, background 0.15s ease",
              width: "100%",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = "#161616"
              e.currentTarget.style.borderColor = TAG_COLORS[post.tag] ?? "#333"
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = CARD
              e.currentTarget.style.borderColor = BORDER
            }}
          >
            <div
              style={{
                width: 8,
                height: 8,
                borderRadius: "50%",
                background: TAG_COLORS[post.tag] ?? ACCENT,
                flexShrink: 0,
              }}
            />
            <div style={{ flex: 1, minWidth: 0 }}>
              <p
                style={{
                  margin: 0,
                  color: "#ddd",
                  fontSize: 12.5,
                  fontWeight: 600,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
              >
                {post.title}
              </p>
              <p style={{ margin: "2px 0 0", color: "#555", fontSize: 11 }}>
                {post.date} · {post.tag}
              </p>
            </div>
            <svg
              width="12"
              height="12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#333"
              strokeWidth="2"
              strokeLinecap="round"
            >
              <polyline points="9 18 15 12 9 6" />
            </svg>
          </button>
        ))}
      </div>
    </div>
  )
}
