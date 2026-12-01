export type TopMenu = "news" | "calendar" | "info"
export interface Post {
  id: number
  title: string
  description: string
  cover: string
  avatar: string
  author: string
  date: string
  tag: string
  eventDay: number
}
export interface Informative {
  id: number
  icon: string
  title: string
  body: string
  date: string
  type: "update" | "system" | "config" | "info"
}
