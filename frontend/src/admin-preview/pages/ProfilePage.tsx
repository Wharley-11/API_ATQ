import { useEffect, useState } from "react"

import type { FormEvent } from "react"

import { apiRequest } from "../api"

import type { PreviewUser } from "../types"

export default function ProfilePage({
  onProfileChange,
}: {
  onProfileChange: (user: PreviewUser) => void
}) {
  const [profile, setProfile] = useState<PreviewUser | null>(null)

  const [name, setName] = useState("")

  const [username, setUsername] = useState("")

  const [curso, setCurso] = useState("")

  const [avatarUrl, setAvatarUrl] = useState("")

  const [notice, setNotice] = useState("")

  const [error, setError] = useState("")

  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true

    apiRequest<PreviewUser>("/profile/me")

      .then((result) => {
        if (!active) return

        setProfile(result)

        setName(result.name)

        setUsername(result.username)

        setCurso(result.curso ?? "")

        setAvatarUrl(result.avatar_url ?? "")
      })

      .catch((reason: unknown) => {
        if (active) {
          setError(
            reason instanceof Error
              ? reason.message
              : "Não foi possível carregar o perfil.",
          )
        }
      })

    return () => {
      active = false
    }
  }, [])

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    setBusy(true)

    setError("")

    setNotice("")

    try {
      const updated = await apiRequest<PreviewUser>("/profile/me", {
        method: "PATCH",

        body: JSON.stringify({
          name,

          username,

          curso: curso || null,

          avatar_url: avatarUrl || null,
        }),
      })

      setProfile(updated)

      setName(updated.name)

      setUsername(updated.username)

      setCurso(updated.curso ?? "")

      setAvatarUrl(updated.avatar_url ?? "")

      onProfileChange(updated)

      setNotice("Perfil atualizado.")
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível atualizar o perfil.",
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="preview-panel">
      <h2>Meu perfil</h2>
      <p className="muted">
        Dados públicos do perfil associados à conta autenticada.
      </p>
      {error && <p className="preview-notice error">{error}</p>}
      {notice && <p className="preview-notice">{notice}</p>}
      {profile && (
        <form className="preview-form" onSubmit={saveProfile}>
          <label>
            Nome
            <input
              maxLength={120}
              onChange={(event) => setName(event.target.value)}
              required
              value={name}
            />
          </label>
          <label>
            Nome de usuário
            <input
              maxLength={32}
              minLength={3}
              onChange={(event) => setUsername(event.target.value)}
              pattern="[a-zA-Z0-9_.]+"
              required
              value={username}
            />
          </label>
          <label>
            Curso
            <input
              maxLength={120}
              onChange={(event) => setCurso(event.target.value)}
              value={curso}
            />
          </label>
          <label>
            URL do avatar
            <input
              onChange={(event) => setAvatarUrl(event.target.value)}
              placeholder="https://..."
              type="url"
              value={avatarUrl}
            />
          </label>
          {avatarUrl && (
            <img
              alt="Prévia do avatar"
              src={avatarUrl}
              style={{
                width: 96,
                height: 96,
                borderRadius: "50%",
                objectFit: "cover",
              }}
            />
          )}
          <p className="muted">
            Identificador: {profile.id} · Regra: {String(profile.role)}
          </p>
          <button className="button-primary" disabled={busy} type="submit">
            Salvar perfil
          </button>
        </form>
      )}
    </section>
  )
}
