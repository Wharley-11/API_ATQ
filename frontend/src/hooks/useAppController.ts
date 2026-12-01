import { useState } from "react"
import useStore from "@/features/store/hooks/useStore"
import type { NavTab, StorePage } from "@/types/navigation"
export default function useAppController() {
  const [authenticated, setAuthenticated] = useState(false)
  const [navigation, setNavigation] = useState<NavTab>("home")
  const [storePage, setStorePage] = useState<StorePage>("browse")
  const store = useStore()
  return {
    authenticated,
    authenticate: () => setAuthenticated(true),
    signOut: () => setAuthenticated(false),
    navigation,
    setNavigation,
    storePage,
    setStorePage,
    ...store,
  }
}
