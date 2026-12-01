import type { Post } from "@/features/news/types"
import { BORDER, CARD } from "@/lib/theme"

export default function NewsCard({ post }: { post: Post }) {
  return (
    <div
      style={{
        background: CARD,
        border: `1px solid ${BORDER}`,
        borderRadius: 20,
        overflow: "hidden",
      }}
    >
      <div
        style={{
          position: "relative",
          width: "100%",
          aspectRatio: "16/9",
          background: "#1a1a1a",
        }}
      >
        <img
          src={post.cover}
          alt={post.title}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            display: "block",
          }}
        />
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "linear-gradient(to bottom,rgba(0,0,0,0.1),rgba(0,0,0,0.72))",
          }}
        />
        <span
          style={{
            position: "absolute",
            top: 12,
            left: 12,
            background: "rgba(255,255,255,0.12)",
            backdropFilter: "blur(8px)",
            border: "1px solid rgba(255,255,255,0.15)",
            color: "#fff",
            fontSize: 10,
            fontWeight: 600,
            letterSpacing: "0.06em",
            padding: "3px 9px",
            borderRadius: 20,
            textTransform: "uppercase",
          }}
        >
          {post.tag}
        </span>
        <h3
          style={{
            position: "absolute",
            bottom: 12,
            left: 12,
            right: 12,
            margin: 0,
            color: "#fff",
            fontSize: 14,
            fontWeight: 700,
            lineHeight: 1.35,
          }}
        >
          {post.title}
        </h3>
      </div>
      <div style={{ padding: "12px 14px 14px" }}>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            marginBottom: 8,
          }}
        >
          <img
            src={post.avatar}
            alt={post.author}
            style={{
              width: 28,
              height: 28,
              borderRadius: "50%",
              objectFit: "cover",
              border: `1.5px solid #2a2a2a`,
            }}
          />
          <span style={{ color: "#888", fontSize: 12, fontWeight: 500 }}>
            {post.author}
          </span>
          <span style={{ color: "#2e2e2e" }}>·</span>
          <span style={{ color: "#555", fontSize: 12 }}>{post.date}</span>
        </div>
        <p
          style={{
            margin: 0,
            color: "#555",
            fontSize: 12.5,
            lineHeight: 1.6,
            display: "-webkit-box",
            WebkitLineClamp: 2,
            WebkitBoxOrient: "vertical",
            overflow: "hidden",
          }}
        >
          {post.description}
        </p>
      </div>
    </div>
  )
}
