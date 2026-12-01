import type { CSSProperties } from "react"

export default function WaveText({
  text,
  style,
}: {
  text: string
  style?: CSSProperties
}) {
  return (
    <h1 style={{ ...style, display: "flex", flexWrap: "wrap" }}>
      {text.split("").map((char, i) => (
        <span
          key={i}
          style={{
            display: "inline-block",
            whiteSpace: char === " " ? "pre" : "normal",
            animation: `wave-bounce 2s ease-in-out infinite`,
            animationDelay: `${i * 0.1}s`,
          }}
        >
          {char}
        </span>
      ))}
    </h1>
  )
}
