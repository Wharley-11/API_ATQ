import type { TopMenu } from "@/features/news/types"

interface TopMenuItem {
  key: TopMenu
  label: string
}

export const TOP_MENU: TopMenuItem[] = [
  { key: "news", label: "News!" },
  { key: "calendar", label: "Calendário" },
  { key: "info", label: "Informativos" },
]
