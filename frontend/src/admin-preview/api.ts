import type {
  ApiErrorShape,
  Cart,
  CheckoutResult,
  Comment,
  CommentPage,
  CouponResult,
  FeedPage,
  MyPostPage,
  Order,
  OrderTracking,
  PostDetail,
  PostLikeResult,
  PostUpload,
  PreviewUser,
  ProductPage,
  ShippingQuote,
} from "./types"

const API_PREFIX = "/admin-preview-api"

const SESSION_PREFIX = "/admin-preview-session"

export class PreviewApiError extends Error {
  constructor(
    message: string,

    readonly status: number,
  ) {
    super(message)

    this.name = "PreviewApiError"
  }
}

async function request<T>(
  path: string,

  init: RequestInit = {},

  prefix = API_PREFIX,
): Promise<T> {
  const headers = new Headers(init.headers)

  if (
    init.body !== undefined &&
    typeof init.body === "string" &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json")
  }

  const response = await fetch(`${prefix}${path}`, {
    ...init,

    credentials: "same-origin",

    headers,
  })

  if (response.status === 204) return undefined as T

  const data = (await response
    .json()
    .catch(() => null)) as T & ApiErrorShape | null

  if (!response.ok) {
    throw new PreviewApiError(
      data && typeof data.detail === "string"
        ? data.detail
        : "Não foi possível concluir a operação.",

      response.status,
    )
  }

  if (data === null) {
    throw new PreviewApiError("Resposta inválida do servidor.", 502)
  }

  return data as T
}

export function login(email: string, password: string) {
  return request<{ user: PreviewUser }>(
    "/login",

    { method: "POST", body: JSON.stringify({ email, password }) },

    SESSION_PREFIX,
  )
}

export function getSession() {
  return request<{ user: PreviewUser }>("/me", {}, SESSION_PREFIX)
}

export function getPreviewConfig() {
  return request<{ mercadoPagoPublicKey: string | null }>(
    "/config",

    {},

    SESSION_PREFIX,
  )
}

export function logout() {
  return request<void>("/logout", { method: "POST" }, SESSION_PREFIX)
}

export function apiRequest<T>(
  path: string,

  init: RequestInit = {},
): Promise<T> {
  return request<T>(path, init)
}

export const getProducts = (cursor?: string | null) => {
  const query = new URLSearchParams()

  if (cursor) query.set("cursor", cursor)

  return request<ProductPage>(`/products${query.size ? `?${query}` : ""}`)
}

export const getCart = () => request<Cart>("/cart")

export const getOrders = () => request<Order[]>("/orders")

export const getOrder = (id: string) =>
  request<Order>(`/order/${encodeURIComponent(id)}`)

export const getOrderTracking = (id: string) =>
  request<OrderTracking>(`/order/${encodeURIComponent(id)}/status`)

export const getPost = (key: string) =>
  request<PostDetail>(`/posts/${encodeURIComponent(key)}`)

export const getMyPosts = (cursor?: string | null) => {
  const query = new URLSearchParams()

  if (cursor) query.set("cursor", cursor)

  return request<MyPostPage>(`/posts/me${query.size ? `?${query}` : ""}`)
}

export const getPostComments = (key: string, cursor?: string | null) => {
  const query = new URLSearchParams()

  if (cursor) query.set("cursor", cursor)

  return request<CommentPage>(
    `/posts/${encodeURIComponent(key)}/comments${
      query.size ? `?${query}` : ""
    }`,
  )
}

export async function uploadPostCover(
  file: File,

  existingPostId?: string,
): Promise<PostUpload> {
  const uploadPath = existingPostId
    ? `/posts/${encodeURIComponent(existingPostId)}/cover/upload-url`
    : "/posts/media/upload-url"

  const upload = await request<PostUpload>(uploadPath, {
    method: "POST",

    body: JSON.stringify({ mime_type: file.type }),
  })

  if (file.size > upload.max_bytes) {
    throw new PreviewApiError("Arquivo acima do limite permitido.", 413)
  }

  const response = await fetch(
    `${API_PREFIX}/uploads/${encodeURIComponent(upload.upload_id)}`,

    {
      method: "PUT",

      credentials: "same-origin",

      headers: { "Content-Type": "application/octet-stream" },

      body: file,
    },
  )

  if (!response.ok) {
    const data = (await response
      .json()
      .catch(() => null)) as ApiErrorShape | null

    throw new PreviewApiError(
      data?.detail ?? "Não foi possível enviar a capa.",

      response.status,
    )
  }

  return upload
}

export type {
  Cart,
  CheckoutResult,
  Comment,
  CouponResult,
  FeedPage,
  MyPostPage,
  Order,
  OrderTracking,
  PostDetail,
  PostLikeResult,
  PreviewUser,
  ProductPage,
  ShippingQuote,
}
