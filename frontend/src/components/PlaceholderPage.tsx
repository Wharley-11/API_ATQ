export default function PlaceholderPage({
  icon,
  title,
  sub,
}: {
  icon: string
  title: string
  sub: string
}) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        height: "50vh",
        gap: 12,
      }}
    >
      <span style={{ fontSize: 40 }}>{icon}</span>
      <h2 style={{ margin: 0, color: "#fff", fontSize: 20, fontWeight: 700 }}>
        {title}
      </h2>
      <p
        style={{
          margin: 0,
          color: "#444",
          fontSize: 14,
          textAlign: "center",
          maxWidth: 220,
        }}
      >
        {sub}
      </p>
    </div>
  )
}
