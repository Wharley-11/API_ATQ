import { useState } from "react"
import useStore from "@/features/store/hooks/useStore"
import type {
  NavTab,
  SellerTab,
  StoreMode,
  StorePage,
} from "@/types/navigation"
export default function useAppController() {
  const [authenticated, setAuthenticated] = useState(false)
  const [navigation, setNavigation] = useState<NavTab>("home")
  const [storePage, setStorePage] = useState<StorePage>("browse")
  const [storeMode, setStoreMode] = useState<StoreMode>("buyer")
  const [sellerTab, setSellerTab] = useState<SellerTab>("summary")
  const store = useStore()

  const switchStoreMode = (mode: StoreMode) => {
    setStoreMode(mode)
    setNavigation("store")
    if (mode === "buyer") setStorePage("browse")
    else setSellerTab("summary")
  }

  return {
    authenticated,
    authenticate: () => setAuthenticated(true),
    signOut: () => setAuthenticated(false),
    navigation,
    setNavigation,
    storePage,
    setStorePage,
    storeMode,
    switchStoreMode,
    sellerTab,
    setSellerTab,
    ...store,
  }
}
