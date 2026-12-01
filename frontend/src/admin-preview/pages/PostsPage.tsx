import { useCallback, useEffect, useState } from "react"

import type { FormEvent } from "react"

import {
  apiRequest,
  getMyPosts,
  getPost,
  getPostComments,
  uploadPostCover,
} from "../api"

import type {
  Comment,
  FeedPage,
  FeedPost,
  MyPostPage,
  PostDetail,
  PostLikeResult,
  PreviewUser,
} from "../types"

const EMPTY_POST_FORM = {
  title: "",

  subtitle: "",

  content: "",

  status: "draft" as "draft" | "published",
}

export default function PostsPage({ user }: { user: PreviewUser }) {
  const [mode, setMode] = useState<"feed" | "mine">("feed")

  const [feed, setFeed] = useState<FeedPost[]>([])

  const [mine, setMine] = useState<MyPostPage["items"]>([])

  const [feedCursor, setFeedCursor] = useState<string | null>(null)

  const [myCursor, setMyCursor] = useState<string | null>(null)

  const [search, setSearch] = useState("")

  const [authorId, setAuthorId] = useState("")

  const [selected, setSelected] = useState<PostDetail | null>(null)

  const [comments, setComments] = useState<Comment[]>([])

  const [commentCursor, setCommentCursor] = useState<string | null>(null)

  const [commentText, setCommentText] = useState("")

  const [replyTo, setReplyTo] = useState<Comment | null>(null)

  const [liked, setLiked] = useState<Record<string, boolean>>({})

  const [form, setForm] = useState(EMPTY_POST_FORM)

  const [coverFile, setCoverFile] = useState<File | null>(null)

  const [editCoverFile, setEditCoverFile] = useState<File | null>(null)

  const [editing, setEditing] = useState(false)

  const [notice, setNotice] = useState("")

  const [error, setError] = useState("")

  const [busy, setBusy] = useState(false)

  const loadFeed = useCallback(
    async (cursor?: string | null, append = false) => {
      const query = new URLSearchParams()

      query.set("limit", "20")

      if (cursor) query.set("cursor", cursor)

      if (search.trim()) query.set("q", search.trim())

      if (authorId.trim()) query.set("author_id", authorId.trim())

      const page = await apiRequest<FeedPage>(`/posts?${query}`)

      setFeed((current) => (append ? [...current, ...page.items] : page.items))

      setFeedCursor(page.next_cursor)
    },
    [authorId, search],
  )

  const loadMine = useCallback(
    async (cursor?: string | null, append = false) => {
      const page = await getMyPosts(cursor)

      setMine((current) => (append ? [...current, ...page.items] : page.items))

      setMyCursor(page.next_cursor)
    },
    [],
  )

  useEffect(() => {
    setError("")

    const action = mode === "feed" ? loadFeed() : loadMine()

    void action.catch((reason: unknown) => {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível carregar os posts.",
      )
    })
  }, [loadFeed, loadMine, mode])

  async function runAction(action: () => Promise<void>, success?: string) {
    setBusy(true)

    setError("")

    setNotice("")

    try {
      await action()

      if (success) setNotice(success)
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Não foi possível concluir a operação.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function openPost(key: string) {
    setBusy(true)

    setError("")

    try {
      const post = await getPost(key)

      setSelected(post)

      setEditing(false)

      if (post.status === "published") {
        const page = await getPostComments(key)

        setComments(page.items)

        setCommentCursor(page.next_cursor)
      } else {
        setComments([])

        setCommentCursor(null)
      }
    } catch (reason) {
      setError(
        reason instanceof Error ? reason.message : "Post não encontrado.",
      )
    } finally {
      setBusy(false)
    }
  }

  async function loadMoreComments() {
    if (!selected || !commentCursor) return

    const page = await getPostComments(
      selected.slug || selected.id,
      commentCursor,
    )

    setComments((current) => [...current, ...page.items])

    setCommentCursor(page.next_cursor)
  }

  async function likePost(post: { id: string; slug: string }) {
    await runAction(async () => {
      const willLike = !liked[post.id]

      const result = await apiRequest<PostLikeResult>(
        `/posts/${encodeURIComponent(post.slug)}/like`,

        { method: willLike ? "POST" : "DELETE" },
      )

      setLiked((current) => ({ ...current, [post.id]: result.liked }))

      setFeed((current) =>
        current.map((item) =>
          item.id === post.id
            ? { ...item, like_count: result.like_count }
            : item,
        ),
      )

      setSelected((current) =>
        current?.id === post.id
          ? { ...current, like_count: result.like_count }
          : current,
      )
    })
  }

  async function submitComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selected) return

    await runAction(async () => {
      const comment = await apiRequest<Comment>(
        `/posts/${encodeURIComponent(selected.slug)}/comments`,

        {
          method: "POST",

          body: JSON.stringify({
            content: commentText,

            parent_id: replyTo?.id ?? null,
          }),
        },
      )

      setComments((current) => [...current, comment])

      setCommentText("")

      setReplyTo(null)

      setSelected((current) =>
        current
          ? { ...current, comment_count: current.comment_count + 1 }
          : current,
      )
    }, "Comentário publicado.")
  }

  async function editComment(comment: Comment) {
    const content = window.prompt(
      "Novo texto do comentário",
      comment.content ?? "",
    )

    if (content === null) return

    await runAction(async () => {
      const updated = await apiRequest<Comment>(
        `/posts/comments/${encodeURIComponent(comment.id)}`,

        { method: "PATCH", body: JSON.stringify({ content }) },
      )

      setComments((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      )
    }, "Comentário atualizado.")
  }

  async function deleteComment(comment: Comment) {
    if (!window.confirm("Remover este comentário?")) return

    await runAction(async () => {
      await apiRequest<void>(
        `/posts/comments/${encodeURIComponent(comment.id)}`,
        {
          method: "DELETE",
        },
      )

      setComments((current) =>
        current.map((item) =>
          item.id === comment.id
            ? { ...item, content: null, is_deleted: true }
            : item,
        ),
      )

      setSelected((current) =>
        current
          ? {
              ...current,
              comment_count: Math.max(0, current.comment_count - 1),
            }
          : current,
      )
    }, "Comentário removido.")
  }

  async function createPost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!coverFile) {
      setError("Selecione uma capa para criar o post.")

      return
    }

    await runAction(async () => {
      const upload = await uploadPostCover(coverFile)

      await apiRequest<PostDetail>("/posts", {
        method: "POST",

        body: JSON.stringify({
          post_id: upload.post_id,

          upload_id: upload.upload_id,

          mime_type: upload.mime_type,

          title: form.title,

          subtitle: form.subtitle || null,

          content: form.content,

          status: form.status,
        }),
      })

      setForm(EMPTY_POST_FORM)

      setCoverFile(null)

      await Promise.all([loadMine(), loadFeed()])
    }, "Post criado.")
  }

  async function savePost(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selected) return

    await runAction(async () => {
      const patch: Record<string, unknown> = {
        title: form.title,

        subtitle: form.subtitle || null,

        content: form.content,

        status: form.status,
      }

      if (editCoverFile) {
        const upload = await uploadPostCover(editCoverFile, selected.id)

        patch.upload_id = upload.upload_id

        patch.mime_type = upload.mime_type
      }

      const updated = await apiRequest<PostDetail>(
        `/posts/${encodeURIComponent(selected.id)}`,

        { method: "PATCH", body: JSON.stringify(patch) },
      )

      setSelected(updated)

      setEditing(false)

      setEditCoverFile(null)

      await Promise.all([loadMine(), loadFeed()])
    }, "Post atualizado.")
  }

  async function deletePost() {
    if (!selected || !window.confirm("Excluir este post?")) return

    await runAction(async () => {
      await apiRequest<void>(`/posts/${encodeURIComponent(selected.id)}`, {
        method: "DELETE",
      })

      setSelected(null)

      await Promise.all([loadMine(), loadFeed()])
    }, "Post removido.")
  }

  function startEditing() {
    if (!selected) return

    setForm({
      title: selected.title,

      subtitle: selected.subtitle ?? "",

      content: selected.content,

      status: selected.status,
    })

    setEditCoverFile(null)

    setEditing(true)
  }

  return (
    <section className="preview-stack">
      <div className="preview-panel">
        <h2>Feed de posts</h2>
        <p className="muted">
          Publicações, comentários e curtidas existentes na API.
        </p>
        {error && <p className="preview-notice error">{error}</p>}
        {notice && <p className="preview-notice">{notice}</p>}
        <div className="preview-nav">
          <button
            aria-current={mode === "feed" ? "page" : undefined}
            onClick={() => setMode("feed")}
            type="button"
          >
            Feed público
          </button>
          <button
            aria-current={mode === "mine" ? "page" : undefined}
            onClick={() => setMode("mine")}
            type="button"
          >
            Meus posts
          </button>
        </div>
        {mode === "feed" && (
          <form
            className="preview-actions"
            onSubmit={(event) => {
              event.preventDefault()

              void runAction(() => loadFeed())
            }}
          >
            <input
              aria-label="Buscar posts"
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Buscar por título ou subtítulo"
              value={search}
            />
            <input
              aria-label="Filtrar por UUID do autor"
              onChange={(event) => setAuthorId(event.target.value)}
              placeholder="UUID do autor (opcional)"
              value={authorId}
            />
            <button className="button-secondary" disabled={busy} type="submit">
              Buscar
            </button>
          </form>
        )}
        {mode === "mine" && (
          <form className="preview-form" onSubmit={createPost}>
            <h3>Criar post</h3>
            <label>
              Título
              <input
                maxLength={150}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    title: event.target.value,
                  }))
                }
                required
                value={form.title}
              />
            </label>
            <label>
              Subtítulo
              <input
                maxLength={250}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    subtitle: event.target.value,
                  }))
                }
                value={form.subtitle}
              />
            </label>
            <label>
              Conteúdo HTML restrito
              <textarea
                maxLength={50000}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    content: event.target.value,
                  }))
                }
                value={form.content}
              />
            </label>
            <label>
              Capa (imagem, GIF ou vídeo permitido pela API)
              <input
                accept="image/jpeg,image/png,image/webp,image/gif,video/mp4,video/webm"
                onChange={(event) =>
                  setCoverFile(event.target.files?.[0] ?? null)
                }
                required
                type="file"
              />
            </label>
            <label>
              Estado inicial
              <select
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,

                    status: event.target.value as "draft" | "published",
                  }))
                }
                value={form.status}
              >
                <option value="draft">Rascunho</option>
                <option value="published">Publicado</option>
              </select>
            </label>
            <button className="button-primary" disabled={busy} type="submit">
              Criar post
            </button>
          </form>
        )}
        <div className="preview-grid" style={{ marginTop: 20 }}>
          {(mode === "feed" ? feed : mine).map((post) => (
            <article className="preview-card" key={post.id}>
              {post.cover.media_type === "video" ? (
                <video controls preload="metadata" src={post.cover.url} />
              ) : (
                <img alt="" loading="lazy" src={post.cover.url} />
              )}
              <div className="preview-card-body">
                <h3>{post.title}</h3>
                {post.subtitle && <p>{post.subtitle}</p>}
                <p className="muted">
                  {"author" in post ? post.author.name : user.name}
                  {"comment_count" in post
                    ? ` · ${post.comment_count} comentários`
                    : ""}
                  {"like_count" in post ? ` · ${post.like_count} curtidas` : ""}
                </p>
                {"status" in post && (
                  <span className="preview-pill">{post.status}</span>
                )}
                <div className="preview-actions" style={{ marginTop: 12 }}>
                  <button
                    className="button-secondary"
                    disabled={busy}
                    onClick={() => void openPost(post.slug)}
                    type="button"
                  >
                    Abrir
                  </button>
                  {mode === "feed" && (
                    <button
                      className="button-secondary"
                      disabled={busy}
                      onClick={() => void likePost(post)}
                      type="button"
                    >
                      {liked[post.id] ? "Descurtir" : "Curtir"}
                    </button>
                  )}
                </div>
              </div>
            </article>
          ))}
        </div>
        {mode === "feed" && feedCursor && (
          <p>
            <button
              className="button-secondary"
              disabled={busy}
              onClick={() => void runAction(() => loadFeed(feedCursor, true))}
              type="button"
            >
              Carregar mais
            </button>
          </p>
        )}
        {mode === "mine" && myCursor && (
          <p>
            <button
              className="button-secondary"
              disabled={busy}
              onClick={() => void runAction(() => loadMine(myCursor, true))}
              type="button"
            >
              Carregar mais
            </button>
          </p>
        )}
      </div>

      {selected && (
        <article className="preview-panel preview-stack">
          <div className="preview-actions">
            <h2 style={{ margin: 0 }}>{selected.title}</h2>
            <span className="preview-pill">{selected.status}</span>
          </div>
          {selected.cover.media_type === "video" ? (
            <video
              controls
              preload="metadata"
              src={selected.cover.url}
              style={{ maxWidth: "100%", maxHeight: 420 }}
            />
          ) : (
            <img
              alt=""
              src={selected.cover.url}
              style={{ maxWidth: "100%", maxHeight: 420, objectFit: "contain" }}
            />
          )}
          {selected.subtitle && <p className="muted">{selected.subtitle}</p>}
          <div dangerouslySetInnerHTML={{ __html: selected.content }} />
          <p className="muted">
            Por {selected.author.name} · {selected.comment_count} comentários ·{" "}
            {selected.like_count} curtidas
          </p>
          <div className="preview-actions">
            {selected.status === "published" && (
              <button
                className="button-secondary"
                onClick={() => void likePost(selected)}
                type="button"
              >
                {liked[selected.id] ? "Descurtir" : "Curtir"}
              </button>
            )}
            {selected.author.id === user.id && (
              <>
                <button
                  className="button-secondary"
                  onClick={startEditing}
                  type="button"
                >
                  Editar
                </button>
                <button
                  className="button-danger"
                  onClick={() => void deletePost()}
                  type="button"
                >
                  Excluir
                </button>
              </>
            )}
          </div>

          {editing && (
            <form className="preview-form" onSubmit={savePost}>
              <h3>Editar publicação</h3>
              <label>
                Título
                <input
                  maxLength={150}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      title: event.target.value,
                    }))
                  }
                  required
                  value={form.title}
                />
              </label>
              <label>
                Subtítulo
                <input
                  maxLength={250}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      subtitle: event.target.value,
                    }))
                  }
                  value={form.subtitle}
                />
              </label>
              <label>
                Conteúdo HTML restrito
                <textarea
                  maxLength={50000}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      content: event.target.value,
                    }))
                  }
                  value={form.content}
                />
              </label>
              <label>
                Status
                <select
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,

                      status: event.target.value as "draft" | "published",
                    }))
                  }
                  value={form.status}
                >
                  <option value="draft">Rascunho</option>
                  <option value="published">Publicado</option>
                </select>
              </label>
              <label>
                Nova capa (opcional)
                <input
                  accept="image/jpeg,image/png,image/webp,image/gif,video/mp4,video/webm"
                  onChange={(event) =>
                    setEditCoverFile(event.target.files?.[0] ?? null)
                  }
                  type="file"
                />
              </label>
              <div className="preview-actions">
                <button
                  className="button-primary"
                  disabled={busy}
                  type="submit"
                >
                  Salvar
                </button>
                <button
                  className="button-secondary"
                  onClick={() => setEditing(false)}
                  type="button"
                >
                  Cancelar
                </button>
              </div>
            </form>
          )}

          {selected.status === "published" && (
            <div>
              <h3>Comentários</h3>
              {comments.map((comment) => (
                <div className="preview-row" key={comment.id}>
                  <div>
                    <strong>{comment.author.name}</strong>
                    <p>
                      {comment.is_deleted
                        ? "Comentário removido"
                        : comment.content}
                    </p>
                    {comment.parent_id && (
                      <span className="preview-pill">Resposta</span>
                    )}
                  </div>
                  <div className="preview-actions">
                    {!comment.parent_id && !comment.is_deleted && (
                      <button
                        className="button-secondary"
                        onClick={() => setReplyTo(comment)}
                        type="button"
                      >
                        Responder
                      </button>
                    )}
                    {comment.author_id === user.id && !comment.is_deleted && (
                      <button
                        className="button-secondary"
                        onClick={() => void editComment(comment)}
                        type="button"
                      >
                        Editar
                      </button>
                    )}
                    {!comment.is_deleted &&
                      (comment.author_id === user.id ||
                        selected.author.id === user.id) && (
                        <button
                          className="button-danger"
                          onClick={() => void deleteComment(comment)}
                          type="button"
                        >
                          Remover
                        </button>
                      )}
                  </div>
                </div>
              ))}
              {commentCursor && (
                <button
                  className="button-secondary"
                  disabled={busy}
                  onClick={() => void runAction(loadMoreComments)}
                  type="button"
                >
                  Mais comentários
                </button>
              )}
              <form className="preview-form" onSubmit={submitComment}>
                <label>
                  {replyTo
                    ? `Resposta para ${replyTo.author.name}`
                    : "Novo comentário"}
                  <textarea
                    maxLength={2000}
                    onChange={(event) => setCommentText(event.target.value)}
                    required
                    value={commentText}
                  />
                </label>
                {replyTo && (
                  <button
                    className="button-secondary"
                    onClick={() => setReplyTo(null)}
                    type="button"
                  >
                    Cancelar resposta
                  </button>
                )}
                <button
                  className="button-primary"
                  disabled={busy || !commentText.trim()}
                  type="submit"
                >
                  Comentar
                </button>
              </form>
            </div>
          )}
        </article>
      )}
    </section>
  )
}
