import { useEffect, useRef } from "react"
import { NEWS_POSTS } from "@/features/news/api/posts"
import NewsCard from "@/features/news/components/NewsCard"

export default function NewsFeed({
  jumpTo,
  onJumpDone,
}: {
  jumpTo: number | null
  onJumpDone: () => void
}) {
  const refs = useRef<Record<number, HTMLDivElement | null>>({})
  useEffect(() => {
    if (jumpTo !== null && refs.current[jumpTo]) {
      refs.current[jumpTo]!.scrollIntoView({
        behavior: "smooth",
        block: "start",
      })
      onJumpDone()
    }
  }, [jumpTo])
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        gap: 16,
        padding: "4px 20px 120px",
      }}
    >
      {NEWS_POSTS.map((p) => (
        <div
          key={p.id}
          ref={(el) => {
            refs.current[p.id] = el
          }}
        >
          <NewsCard post={p} />
        </div>
      ))}
    </div>
  )
}
