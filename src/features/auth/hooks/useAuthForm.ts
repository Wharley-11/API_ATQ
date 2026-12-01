import { useState } from "react"
import type { AuthTab } from "@/features/auth/types"

export type LegalDocument = "terms" | "privacy"

export default function useAuthForm() {
  const [tab, setTab] = useState<AuthTab>("login")
  const [showPassword, setShowPassword] = useState(false)
  const [showPasswordConfirmation, setShowPasswordConfirmation] =
    useState(false)
  const [acceptedTerms, setAcceptedTerms] = useState(false)
  const [legalDocument, setLegalDocument] = useState<LegalDocument | null>(null)

  return {
    tab,
    setTab,
    showPassword,
    togglePassword: () => setShowPassword((value) => !value),
    showPasswordConfirmation,
    togglePasswordConfirmation: () =>
      setShowPasswordConfirmation((value) => !value),
    acceptedTerms,
    setAcceptedTerms,
    legalDocument,
    openLegalDocument: setLegalDocument,
    closeLegalDocument: () => setLegalDocument(null),
  }
}
