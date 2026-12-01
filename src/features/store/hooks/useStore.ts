import { useCallback, useMemo, useRef, useState } from "react"
import { PRODUCTS } from "@/features/store/api/products"
import type { CartItem, FlyAnimation, Product } from "@/features/store/types"

export default function useStore() {
  const [liked, setLiked] = useState<Set<number>>(new Set())
  const [cart, setCart] = useState<CartItem[]>([])
  const [flyAnimation, setFlyAnimation] = useState<FlyAnimation | null>(null)
  const cartIconRef = useRef<HTMLDivElement>(null)

  const toggleLike = useCallback((id: number) => {
    setLiked((previous) => {
      const next = new Set(previous)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }, [])

  const addToCart = useCallback((product: Product, source: HTMLElement) => {
    setCart((previous) => {
      const index = previous.findIndex((item) => item.product.id === product.id)
      if (index < 0) return [...previous, { product, qty: 1 }]
      const next = [...previous]
      next[index] = { ...next[index], qty: next[index].qty + 1 }
      return next
    })
    const sourceRect = source.getBoundingClientRect()
    const destinationRect = cartIconRef.current?.getBoundingClientRect()
    if (!destinationRect) return
    setFlyAnimation({
      startX: sourceRect.left + sourceRect.width / 2,
      startY: sourceRect.top + sourceRect.height / 2,
      endX: destinationRect.left + destinationRect.width / 2,
      endY: destinationRect.top + destinationRect.height / 2,
      key: Date.now(),
    })
    window.setTimeout(() => setFlyAnimation(null), 620)
  }, [])

  const removeFromCart = useCallback((id: number) => {
    setCart((previous) => previous.filter((item) => item.product.id !== id))
  }, [])

  const cartCount = useMemo(
    () => cart.reduce((sum, item) => sum + item.qty, 0),
    [cart],
  )
  const likedProducts = useMemo(
    () => PRODUCTS.filter((product) => liked.has(product.id)),
    [liked],
  )

  return {
    liked,
    cart,
    flyAnimation,
    cartIconRef,
    toggleLike,
    addToCart,
    removeFromCart,
    cartCount,
    likedProducts,
  }
}
