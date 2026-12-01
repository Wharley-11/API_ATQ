import { useState } from "react"
import AppDialog from "@/components/AppDialog"
import ScreenHeader from "@/components/ScreenHeader"
import SettingsInput from "@/components/SettingsInput"
import ana from "@/imports/IMG_5229__1_.png"
import { ACCENT, BG, BORDER, CARD, GLOW } from "@/lib/theme"

export interface ProfileData {
  name: string
  course: string
  photo: string
}

export default function EditProfileScreen({
  profile,
  onBack,
  onSave,
}: {
  profile: ProfileData
  onBack: () => void
  onSave: (profile: ProfileData) => void
}) {
  const [name, setName] = useState(profile.name)
  const [course, setCourse] = useState(profile.course)
  const [photo, setPhoto] = useState<string>(profile.photo || ana)
  const [password, setPassword] = useState("")
  const [showPasswordDialog, setShowPasswordDialog] = useState(false)

  const loadPhoto = (file?: File) => {
    if (!file) return
    const reader = new FileReader()
    reader.onload = () => setPhoto(String(reader.result))
    reader.readAsDataURL(file)
  }

  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        background: BG,
        display: "flex",
        flexDirection: "column",
      }}
    >
      <ScreenHeader title="Editar perfil" onBack={onBack} />
      <div style={{ flex: 1, overflowY: "auto", padding: "24px 20px 120px" }}>
        <div
          style={{ display: "grid", placeItems: "center", marginBottom: 28 }}
        >
          <img
            src={photo}
            alt="Foto atual do perfil"
            style={{
              width: 92,
              height: 92,
              borderRadius: "50%",
              objectFit: "cover",
              border: `3px solid ${ACCENT}`,
              boxShadow: `0 0 0 4px ${BG}, 0 0 24px ${GLOW}`,
            }}
          />
          <span style={{ marginTop: 10, color: "#64748b", fontSize: 12 }}>
            Foto atual
          </span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
          <SettingsInput
            label="Nome atual"
            value={profile.name}
            onChange={() => {}}
          />
          <SettingsInput
            label="Novo nome de usuário"
            value={name}
            onChange={setName}
          />
          <SettingsInput
            label="Curso atual"
            value={profile.course}
            onChange={() => {}}
          />
          <SettingsInput
            label="Novo curso"
            value={course}
            onChange={setCourse}
          />
          <label>
            <span
              style={{
                display: "block",
                margin: "0 0 7px 2px",
                color: "#64748b",
                fontSize: 10.5,
                fontWeight: 700,
                letterSpacing: ".07em",
                textTransform: "uppercase",
              }}
            >
              Nova foto
            </span>
            <span
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
                padding: "12px 14px",
                border: `1px solid ${BORDER}`,
                borderRadius: 12,
                background: CARD,
                color: "#94a3b8",
                fontSize: 13,
                cursor: "pointer",
              }}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M12 5v14M5 12h14" />
              </svg>
              Selecionar imagem
              <input
                type="file"
                accept="image/*"
                onChange={(event) => loadPhoto(event.target.files?.[0])}
                style={{ display: "none" }}
              />
            </span>
          </label>
        </div>

        <button
          type="button"
          onClick={() => setShowPasswordDialog(true)}
          style={{
            width: "100%",
            marginTop: 28,
            padding: 15,
            border: "none",
            borderRadius: 14,
            background: "#fff",
            color: "#0d0d0d",
            fontFamily: "'Outfit',sans-serif",
            fontSize: 14,
            fontWeight: 700,
            cursor: "pointer",
          }}
        >
          Confirmar
        </button>
      </div>

      {showPasswordDialog && (
        <AppDialog
          title="Confirme sua senha"
          description="Digite sua senha para salvar as alterações do perfil."
          confirmLabel="Confirmar"
          confirmDisabled={!password}
          onCancel={() => {
            setPassword("")
            setShowPasswordDialog(false)
          }}
          onConfirm={() => {
            onSave({ name, course, photo })
            setPassword("")
            setShowPasswordDialog(false)
            onBack()
          }}
        >
          <SettingsInput
            label="Senha"
            type="password"
            value={password}
            onChange={setPassword}
            placeholder="••••••••"
          />
        </AppDialog>
      )}
    </div>
  )
}
