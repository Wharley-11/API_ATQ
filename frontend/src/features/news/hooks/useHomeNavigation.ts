import { useState } from "react"
import type { TopMenu } from "@/features/news/types"
export default function useHomeNavigation() {
  const [topMenu, setTopMenu] = useState<TopMenu>("news")
  const [jumpTo, setJumpTo] = useState<number | null>(null)
  const showPost = (postId: number) => {
    setTopMenu("news")
    setJumpTo(postId)
  }
  const selectMenu = (menu: TopMenu) => {
    setTopMenu(menu)
    setJumpTo(null)
  }
  const clearJump = () => setJumpTo(null)
  return { topMenu, jumpTo, showPost, selectMenu, clearJump }
}
