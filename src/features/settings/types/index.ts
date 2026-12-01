export type SettingsDestination = "edit-profile" | "privacy" | "notifications" | "payments" | "orders" | "wishlist" | "addresses" | "help"

export type SettingsPopup = "language" | "theme" | "rate" | "sign-out" | null

export interface Order {
  id: string
  date: string
  total: string
  status: "Em andamento" | "Entregue" | "Cancelado"
  image: string
  itemName: string
}

export interface Address {
  id: number
  label: string
  zip: string
  street: string
  number: string
  complement: string
  neighborhood: string
  city: string
  state: string
  isDefault: boolean
}
