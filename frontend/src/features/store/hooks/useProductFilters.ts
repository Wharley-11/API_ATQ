import { useMemo, useState } from "react"
import { PRODUCTS } from "@/features/store/api/products"
import type { Category } from "@/features/store/types"

export default function useProductFilters() {
  const [category, setCategory] = useState<Category>("Todos")
  const [search, setSearch] = useState("")
  const [searchFocused, setSearchFocused] = useState(false)
  const filteredProducts = useMemo(
    () =>
      PRODUCTS.filter(
        (product) =>
          (category === "Todos" || product.category === category) &&
          (search === "" ||
            product.name.toLowerCase().includes(search.toLowerCase()) ||
            product.brand.toLowerCase().includes(search.toLowerCase())),
      ),
    [category, search],
  )
  return {
    category,
    setCategory,
    search,
    setSearch,
    searchFocused,
    setSearchFocused,
    filteredProducts,
  }
}
