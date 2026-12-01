export type Category = "Todos" | "Roupas" | "Calçados" | "Acessórios"

export interface Product {
  id: number
  name: string
  brand: string
  price: number
  priceLabel: string
  badge: string
  img: string
  category: Category
}

export interface CartItem {
  product: Product
  qty: number
}
export interface FlyAnimation {
  startX: number
  startY: number
  endX: number
  endY: number
  key: number
}
export type AddToCart = (product: Product, source: HTMLElement) => void

export type SellerProductStatus = "active" | "inactive"

export interface SellerProduct {
  id: number
  name: string
  brand: string
  category: "Roupas" | "Calçados" | "Acessórios"
  description: string
  price: string
  stock: number
  status: SellerProductStatus
  img: string
  weight: string
  height: string
  width: string
  length: string
}
