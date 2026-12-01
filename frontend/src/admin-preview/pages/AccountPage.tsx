import { useState } from "react"

import type { FormEvent } from "react"

import { apiRequest } from "../api"

type MessageResponse = { message: string }

export default function AccountPage({
  onAccountDeleted,
}: {
  onAccountDeleted: () => Promise<void>
}) {
  const [email, setEmail] = useState("")

  const [resetToken, setResetToken] = useState("")

  const [currentPassword, setCurrentPassword] = useState("")

  const [newPassword, setNewPassword] = useState("")

  const [newEmail, setNewEmail] = useState("")

  const [deletePassword, setDeletePassword] = useState("")

  const [confirmation, setConfirmation] = useState("")

  const [notice, setNotice] = useState("")

  const [error, setError] = useState("")

  const [busy, setBusy] = useState(false)

  async function submit(
    event: FormEvent<HTMLFormElement>,

    action: () => Promise<MessageResponse | void>,
  ): Promise<boolean> {
    event.preventDefault()

    setBusy(true)

    setError("")

    setNotice("")

    try {
      const result = await action()

      if (result && "message" in result) setNotice(result.message)

      return true
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível concluir a operação.",
      )

      return false
    } finally {
      setBusy(false)
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    const succeeded = await submit(event, () =>
      apiRequest<MessageResponse>("/auth/password/change", {
        method: "POST",

        body: JSON.stringify({
          current_password: currentPassword,

          new_password: newPassword,
        }),
      }),
    )

    if (succeeded) {
      setCurrentPassword("")

      setNewPassword("")
    }
  }

  async function requestRecovery(event: FormEvent<HTMLFormElement>) {
    await submit(event, () =>
      apiRequest<MessageResponse>("/auth/password/recovery", {
        method: "POST",

        body: JSON.stringify({ email }),
      }),
    )
  }

  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    const succeeded = await submit(event, () =>
      apiRequest<MessageResponse>("/auth/password/reset", {
        method: "POST",

        body: JSON.stringify({
          token_hash: resetToken,

          new_password: newPassword,
        }),
      }),
    )

    if (succeeded) {
      setResetToken("")

      setNewPassword("")

      await onAccountDeleted()
    }
  }

  async function changeEmail(event: FormEvent<HTMLFormElement>) {
    const succeeded = await submit(event, () =>
      apiRequest<MessageResponse>("/auth/email/change", {
        method: "POST",

        body: JSON.stringify({
          current_password: currentPassword,

          new_email: newEmail,
        }),
      }),
    )

    if (succeeded) {
      setCurrentPassword("")

      setNewEmail("")
    }
  }

  async function deleteAccount(event: FormEvent<HTMLFormElement>) {
    await submit(event, async () => {
      await apiRequest<void>("/auth/account/delete", {
        method: "POST",

        body: JSON.stringify({
          current_password: deletePassword,

          confirmation,
        }),
      })

      await onAccountDeleted()
    })
  }

  return (
    <section className="preview-stack">
      <div className="preview-panel">
        <h2>Segurança da conta</h2>
        <p className="muted">
          As operações usam a API autenticada. Senhas e códigos são enviados no
          corpo da requisição e não são armazenados no navegador.
        </p>
        {error && <p className="preview-notice error">{error}</p>}
        {notice && <p className="preview-notice">{notice}</p>}
      </div>

      <div className="preview-panel">
        <h3>Alterar senha</h3>
        <form className="preview-form" onSubmit={changePassword}>
          <label>
            Senha atual
            <input
              autoComplete="current-password"
              maxLength={72}
              onChange={(event) => setCurrentPassword(event.target.value)}
              required
              type="password"
              value={currentPassword}
            />
          </label>
          <label>
            Nova senha (mínimo 8 caracteres, letras e números)
            <input
              autoComplete="new-password"
              maxLength={72}
              minLength={8}
              onChange={(event) => setNewPassword(event.target.value)}
              pattern="(?=.*[A-Za-z])(?=.*[0-9]).{8,72}"
              required
              type="password"
              value={newPassword}
            />
          </label>
          <button className="button-primary" disabled={busy} type="submit">
            Alterar senha
          </button>
        </form>
      </div>

      <div className="preview-panel">
        <h3>Recuperar senha</h3>
        <p className="muted">
          Solicite o link de recuperação. Depois, use o token_hash fornecido
          pelo fluxo do e-mail para redefinir a senha.
        </p>
        <form className="preview-form" onSubmit={requestRecovery}>
          <label>
            E-mail da conta
            <input
              autoComplete="email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
          </label>
          <button className="button-secondary" disabled={busy} type="submit">
            Enviar instruções
          </button>
        </form>
        <form
          className="preview-form"
          onSubmit={resetPassword}
          style={{ marginTop: 20 }}
        >
          <label>
            Token de recuperação (token_hash)
            <input
              autoComplete="off"
              onChange={(event) => setResetToken(event.target.value)}
              required
              value={resetToken}
            />
          </label>
          <label>
            Nova senha
            <input
              autoComplete="new-password"
              maxLength={72}
              minLength={8}
              onChange={(event) => setNewPassword(event.target.value)}
              pattern="(?=.*[A-Za-z])(?=.*[0-9]).{8,72}"
              required
              type="password"
              value={newPassword}
            />
          </label>
          <button className="button-secondary" disabled={busy} type="submit">
            Redefinir senha
          </button>
        </form>
      </div>

      <div className="preview-panel">
        <h3>Alterar e-mail</h3>
        <p className="muted">
          A alteração depende da confirmação enviada pelo Supabase.
        </p>
        <form className="preview-form" onSubmit={changeEmail}>
          <label>
            Senha atual
            <input
              autoComplete="current-password"
              maxLength={72}
              onChange={(event) => setCurrentPassword(event.target.value)}
              required
              type="password"
              value={currentPassword}
            />
          </label>
          <label>
            Novo e-mail
            <input
              autoComplete="email"
              onChange={(event) => setNewEmail(event.target.value)}
              required
              type="email"
              value={newEmail}
            />
          </label>
          <button className="button-secondary" disabled={busy} type="submit">
            Solicitar alteração
          </button>
        </form>
      </div>

      <div className="preview-panel">
        <h3>Excluir conta</h3>
        <p className="preview-notice error">
          A exclusão é permanente. Esta ação remove a conta pela API existente.
        </p>
        <form className="preview-form" onSubmit={deleteAccount}>
          <label>
            Senha atual
            <input
              autoComplete="current-password"
              maxLength={72}
              onChange={(event) => setDeletePassword(event.target.value)}
              required
              type="password"
              value={deletePassword}
            />
          </label>
          <label>
            Digite EXCLUIR_CONTA para confirmar
            <input
              autoComplete="off"
              onChange={(event) => setConfirmation(event.target.value)}
              required
              value={confirmation}
            />
          </label>
          <button className="button-danger" disabled={busy} type="submit">
            Excluir minha conta
          </button>
        </form>
      </div>
    </section>
  )
}
