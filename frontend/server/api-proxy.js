import { Readable } from "node:stream"

import { randomBytes } from "node:crypto"

import {
  clearUploadCookie,
  readCookies,
  unseal,
  uploadCookieHeader,
  uploadCookieName,
} from "./session.js"

const UUID =
  "[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"

const POST_KEY = `(?:${UUID}|[a-z0-9]+(?:-[a-z0-9]+)*)`

const RULES = [
  ["GET", /^\/profile\/me$/],

  ["PATCH", /^\/profile\/me$/],

  ["GET", /^\/products$/],

  ["GET", new RegExp(`^/product/${UUID}$`)],

  ["GET", /^\/cart$/],

  ["POST", /^\/cart\/items$/],

  ["GET", new RegExp(`^/cart/items/${UUID}$`)],

  ["PATCH", new RegExp(`^/cart/items/${UUID}$`)],

  ["DELETE", new RegExp(`^/cart/items/${UUID}$`)],

  ["POST", /^\/cart\/shipping$/],

  ["GET", /^\/cart\/cupom\/[A-Za-z0-9_-]{3,32}$/],

  ["POST", /^\/checkout$/],

  ["GET", /^\/orders$/],

  ["GET", new RegExp(`^/order/${UUID}$`)],

  ["GET", new RegExp(`^/order/${UUID}/status$`)],

  ["GET", new RegExp(`^/order/${UUID}/payment$`)],

  ["PATCH", new RegExp(`^/order/${UUID}/status$`)],

  ["POST", new RegExp(`^/orders/${UUID}/return$`)],

  ["GET", /^\/seller\/products$/],

  ["POST", /^\/seller\/products$/],

  ["PATCH", new RegExp(`^/seller/product/${UUID}$`)],

  ["DELETE", new RegExp(`^/seller/products/${UUID}$`)],

  ["GET", /^\/seller\/orders$/],

  ["POST", /^\/posts\/media\/upload-url$/],

  ["POST", new RegExp(`^/posts/${UUID}/cover/upload-url$`)],

  ["GET", /^\/posts$/],

  ["POST", /^\/posts$/],

  ["GET", /^\/posts\/me$/],

  ["GET", new RegExp(`^/posts/me/${POST_KEY}$`)],

  ["GET", new RegExp(`^/posts/${POST_KEY}/comments$`)],

  ["POST", new RegExp(`^/posts/${POST_KEY}/comments$`)],

  ["PATCH", new RegExp(`^/posts/comments/${UUID}$`)],

  ["DELETE", new RegExp(`^/posts/comments/${UUID}$`)],

  ["POST", new RegExp(`^/posts/${POST_KEY}/like$`)],

  ["DELETE", new RegExp(`^/posts/${POST_KEY}/like$`)],

  ["GET", new RegExp(`^/posts/${POST_KEY}$`)],

  ["PATCH", new RegExp(`^/posts/${UUID}$`)],

  ["DELETE", new RegExp(`^/posts/${UUID}$`)],

  ["POST", /^\/auth\/password\/change$/],

  ["POST", /^\/auth\/password\/recovery$/],

  ["POST", /^\/auth\/password\/reset$/],

  ["POST", /^\/auth\/email\/change$/],

  ["POST", /^\/auth\/account\/delete$/],
]

const MAX_JSON_BODY_BYTES = 2 * 1024 * 1024

const MAX_API_RESPONSE_BYTES = 5 * 1024 * 1024

const UPLOAD_ID = new RegExp(`^${UUID}$`)

const ALLOWED_UPLOAD_MIME_TYPES = new Set([
  "image/jpeg",

  "image/png",

  "image/webp",

  "image/gif",

  "video/mp4",

  "video/webm",
])

function sendJson(response, status, value, headers = {}) {
  response.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",

    "Cache-Control": "private, no-store",

    "X-Content-Type-Options": "nosniff",

    ...headers,
  })

  response.end(JSON.stringify(value))
}

async function readJsonBody(request) {
  const declaredLength = Number(request.headers["content-length"] ?? 0)

  if (declaredLength > MAX_JSON_BODY_BYTES) {
    request.resume()

    return { error: 413 }
  }

  const chunks = []

  let total = 0

  for await (const chunk of request) {
    total += chunk.length

    if (total > MAX_JSON_BODY_BYTES) {
      request.resume()

      return { error: 413 }
    }

    chunks.push(chunk)
  }

  if (total === 0) return { value: null }

  try {
    return { value: JSON.parse(Buffer.concat(chunks).toString("utf8")) }
  } catch {
    return { error: 400 }
  }
}

function isAllowed(method, pathname) {
  return RULES.some(
    ([allowedMethod, pattern]) =>
      method === allowedMethod && pattern.test(pathname),
  )
}

function cleanSensitiveFields(value) {
  if (Array.isArray(value)) return value.map(cleanSensitiveFields)

  if (!value || typeof value !== "object") return value

  const cleaned = {}

  for (const [key, item] of Object.entries(value)) {
    const normalized = key.toLowerCase()

    if (
      normalized === "token" ||
      normalized.includes("token_hash") ||
      normalized.includes("access_token") ||
      normalized.includes("refresh_token") ||
      normalized.includes("password") ||
      normalized === "authorization" ||
      normalized.includes("signed_url") ||
      normalized.includes("signedurl")
    ) {
      continue
    }

    cleaned[key] = cleanSensitiveFields(item)
  }

  return cleaned
}

function rewriteCoverUrls(value) {
  if (Array.isArray(value)) return value.map(rewriteCoverUrls)

  if (!value || typeof value !== "object") return value

  const rewritten = {}

  for (const [key, item] of Object.entries(value)) {
    if (
      key === "cover" &&
      item &&
      typeof item === "object" &&
      typeof value.id === "string"
    ) {
      rewritten[key] = {
        ...cleanSensitiveFields(item),

        url: `/admin-preview-media/posts/${value.id}`,
      }
    } else {
      rewritten[key] = rewriteCoverUrls(item)
    }
  }

  return rewritten
}

function upstreamUrl(apiBaseUrl, pathname, search) {
  return new URL(`${pathname}${search}`, `${apiBaseUrl.replace(/\/+$/, "")}/`)
}

async function callApi(fetchImpl, config, pathname, options = {}) {
  return fetchImpl(
    upstreamUrl(config.apiBaseUrl, pathname, options.search ?? ""),
    {
      method: options.method ?? "GET",

      headers: {
        Authorization: `Bearer ${options.accessToken}`,

        ...(options.contentType ? { "Content-Type": options.contentType } : {}),

        ...(options.idempotencyKey
          ? { "Idempotency-Key": options.idempotencyKey }
          : {}),
      },

      ...(options.body !== undefined ? { body: options.body } : {}),

      redirect: "manual",

      signal: options.signal ?? AbortSignal.timeout(30000),
    },
  )
}

async function responseJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

async function readLimitedResponse(response, maximumBytes) {
  if (!response.body) return Buffer.alloc(0)

  const reader = response.body.getReader()

  const chunks = []

  let total = 0

  try {
    while (true) {
      const { done, value } = await reader.read()

      if (done) break

      total += value.byteLength

      if (total > maximumBytes) {
        await reader.cancel()

        return null
      }

      chunks.push(Buffer.from(value))
    }
  } finally {
    reader.releaseLock()
  }

  return Buffer.concat(chunks, total)
}

async function handleUploadUrl(
  request,
  response,
  pathname,
  search,
  session,
  config,
  fetchImpl,
) {
  const bodyResult = await readJsonBody(request)

  if (bodyResult.error) {
    sendJson(response, bodyResult.error, { detail: "Requisição inválida." })

    return
  }

  if (
    !bodyResult.value ||
    typeof bodyResult.value.mime_type !== "string" ||
    !ALLOWED_UPLOAD_MIME_TYPES.has(bodyResult.value.mime_type)
  ) {
    sendJson(response, 422, { detail: "Tipo de arquivo inválido." })

    return
  }

  let upstream

  try {
    upstream = await callApi(fetchImpl, config, pathname, {
      method: "POST",

      accessToken: session.accessToken,

      contentType: "application/json",

      body: JSON.stringify(bodyResult.value),

      search,
    })
  } catch {
    sendJson(response, 503, { detail: "Serviço temporariamente indisponível." })

    return
  }

  const data = await responseJson(upstream)

  if (!upstream.ok) {
    sendJson(
      response,

      upstream.status >= 500 ? 503 : upstream.status,

      upstream.status >= 500
        ? { detail: "Não foi possível iniciar o upload." }
        : cleanSensitiveFields(
            data ?? { detail: "Não foi possível iniciar o upload." },
          ),
    )

    return
  }

  const uploadId = data?.upload_id

  const postId = data?.post_id

  if (
    typeof uploadId !== "string" ||
    !UPLOAD_ID.test(uploadId) ||
    typeof postId !== "string" ||
    !UPLOAD_ID.test(postId) ||
    typeof data?.signed_url !== "string" ||
    typeof data?.token !== "string" ||
    !Number.isFinite(data?.max_bytes)
  ) {
    sendJson(response, 502, {
      detail: "Resposta inválida do serviço de upload.",
    })

    return
  }

  const cookie = uploadCookieHeader(
    uploadId,

    {
      signedUrl: data.signed_url,

      token: data.token,

      path: data.path,

      mimeType: bodyResult.value.mime_type,

      maxBytes: data.max_bytes,

      expiresAt: Date.now() + 5 * 60 * 1000,
    },

    config,
  )

  sendJson(
    response,

    201,

    {
      post_id: postId,

      upload_id: uploadId,

      mime_type: bodyResult.value.mime_type,

      max_bytes: data.max_bytes,
    },

    { "Set-Cookie": cookie },
  )
}

async function* multipartStream(request, filename, mimeType, maxBytes) {
  const boundary = `preview-${cryptoRandomBoundary()}`

  const prefix = Buffer.from(
    `--${boundary}\r\n` +
      `Content-Disposition: form-data; name="file"; filename="${filename}"\r\n` +
      `Content-Type: ${mimeType}\r\n\r\n`,
  )

  const suffix = Buffer.from(`\r\n--${boundary}--\r\n`)

  let total = 0

  yield { boundary, chunk: prefix }

  for await (const chunk of request) {
    total += chunk.length

    if (total > maxBytes) throw new RangeError("upload exceeds configured size")

    yield { boundary, chunk }
  }

  yield { boundary, chunk: suffix }
}

function cryptoRandomBoundary() {
  return randomBytes(18).toString("hex")
}

async function handleUpload(request, response, uploadId, config, fetchImpl) {
  const cookieName = uploadCookieName(uploadId)

  const cookieValue = readCookies(request).get(cookieName)

  const upload = unseal(cookieValue, config.sessionSecret)

  const clearCookie = clearUploadCookie(uploadId, config)

  if (
    !upload ||
    typeof upload.signedUrl !== "string" ||
    typeof upload.path !== "string" ||
    typeof upload.mimeType !== "string" ||
    !ALLOWED_UPLOAD_MIME_TYPES.has(upload.mimeType) ||
    !Number.isFinite(upload.maxBytes) ||
    upload.expiresAt < Date.now()
  ) {
    sendJson(response, 401, { detail: "Upload expirado ou inválido." }, {
      "Set-Cookie": clearCookie,
    })

    return
  }

  const declaredLength = Number(request.headers["content-length"] ?? 0)

  if (declaredLength > upload.maxBytes) {
    request.resume()

    sendJson(response, 413, { detail: "Arquivo acima do limite permitido." }, {
      "Set-Cookie": clearCookie,
    })

    return
  }

  const filename = upload.path.split("/").pop()

  if (
    !filename ||
    !/^[0-9a-f-]{36}\.(jpg|png|webp|gif|mp4|webm)$/.test(filename)
  ) {
    request.resume()

    sendJson(response, 400, { detail: "Upload inválido." }, {
      "Set-Cookie": clearCookie,
    })

    return
  }

  let bodyStream

  let boundary

  try {
    const iterator = multipartStream(
      request,

      filename,

      upload.mimeType,

      upload.maxBytes,
    )

    const first = await iterator.next()

    boundary = first.value.boundary

    bodyStream = Readable.from(
      (async function* () {
        yield first.value.chunk

        while (true) {
          const next = await iterator.next()

          if (next.done) break

          yield next.value.chunk
        }
      })(),
    )

    const storageUrl = new URL(upload.signedUrl)

    const allowedOrigin = new URL(config.supabaseStorageOrigin).origin

    if (
      storageUrl.origin !== allowedOrigin ||
      storageUrl.protocol !== "https:" ||
      !storageUrl.pathname.startsWith("/storage/v1/object/upload/sign/") ||
      !storageUrl.searchParams.has("token")
    ) {
      throw new Error("storage origin mismatch")
    }

    const upstream = await fetchImpl(storageUrl, {
      method: "PUT",

      headers: {
        "Content-Type": `multipart/form-data; boundary=${boundary}`,

        "x-upsert": "false",
      },

      body: bodyStream,

      duplex: "half",

      redirect: "manual",

      signal: AbortSignal.timeout(10 * 60 * 1000),
    })

    await upstream.body?.cancel()

    request.resume()

    sendJson(
      response,

      upstream.ok ? 201 : upstream.status >= 500 ? 503 : 400,

      upstream.ok
        ? { uploaded: true }
        : { detail: "Não foi possível concluir o upload." },

      { "Set-Cookie": clearCookie },
    )
  } catch (error) {
    request.resume()

    sendJson(
      response,

      error instanceof RangeError ? 413 : 502,

      {
        detail:
          error instanceof RangeError
            ? "Arquivo acima do limite permitido."
            : "Não foi possível concluir o upload.",
      },

      { "Set-Cookie": clearCookie },
    )
  }
}

async function handleMedia(
  request,
  response,
  postId,
  session,
  config,
  fetchImpl,
) {
  if (!new RegExp(`^${UUID}$`).test(postId)) {
    sendJson(response, 404, { detail: "Mídia não encontrada." })

    return
  }

  let postResponse

  try {
    postResponse = await callApi(fetchImpl, config, `/posts/${postId}`, {
      accessToken: session.accessToken,
    })
  } catch {
    sendJson(response, 503, { detail: "Serviço temporariamente indisponível." })

    return
  }

  const post = await responseJson(postResponse)

  const signedUrl = post?.cover?.url

  const mimeType = post?.cover?.mime_type

  if (
    !postResponse.ok ||
    typeof signedUrl !== "string" ||
    !ALLOWED_UPLOAD_MIME_TYPES.has(mimeType)
  ) {
    sendJson(response, postResponse.status === 404 ? 404 : 502, {
      detail: "Mídia não encontrada.",
    })

    return
  }

  let mediaResponse

  try {
    const url = new URL(signedUrl, config.supabaseStorageOrigin)

    if (
      url.origin !== new URL(config.supabaseStorageOrigin).origin ||
      url.protocol !== "https:"
    ) {
      throw new Error("storage origin mismatch")
    }

    mediaResponse = await fetchImpl(url, {
      headers: request.headers.range
        ? { Range: request.headers.range }
        : undefined,

      redirect: "manual",

      signal: AbortSignal.timeout(30000),
    })
  } catch {
    sendJson(response, 502, { detail: "Não foi possível carregar a mídia." })

    return
  }

  if (!mediaResponse.ok && mediaResponse.status !== 206) {
    sendJson(response, 502, { detail: "Não foi possível carregar a mídia." })

    return
  }

  const headers = {
    "Content-Type": mimeType,

    "Cache-Control": "private, no-store",

    "X-Content-Type-Options": "nosniff",

    "Accept-Ranges": "bytes",
  }

  for (const name of ["content-length", "content-range"]) {
    const value = mediaResponse.headers.get(name)

    if (value) headers[name] = value
  }

  response.writeHead(mediaResponse.status, headers)

  if (request.method === "HEAD" || !mediaResponse.body) {
    response.end()

    return
  }

  Readable.fromWeb(mediaResponse.body).pipe(response)
}

export async function proxyApiRequest(
  request,

  response,

  pathname,

  search,

  session,

  config,

  fetchImpl = fetch,
) {
  if (
    request.method === "POST" &&
    (pathname === "/posts/media/upload-url" ||
      new RegExp(`^/posts/${UUID}/cover/upload-url$`).test(pathname))
  ) {
    await handleUploadUrl(
      request,

      response,

      pathname,

      search,

      session,

      config,

      fetchImpl,
    )

    return
  }

  const uploadMatch = pathname.match(
    new RegExp(`^/uploads/(${UUID})$`),
  )

  if (uploadMatch && request.method === "PUT") {
    await handleUpload(request, response, uploadMatch[1], config, fetchImpl)

    return
  }

  const mediaMatch = pathname.match(
    new RegExp(`^/media/posts/(${UUID})$`),
  )

  if (mediaMatch && (request.method === "GET" || request.method === "HEAD")) {
    await handleMedia(
      request,

      response,

      mediaMatch[1],

      session,

      config,

      fetchImpl,
    )

    return
  }

  if (!isAllowed(request.method, pathname)) {
    sendJson(response, 404, { detail: "Rota não encontrada." })

    return
  }

  let body

  if (
    request.method !== "GET" &&
    request.method !== "HEAD" &&
    request.method !== "DELETE"
  ) {
    const bodyResult = await readJsonBody(request)

    if (bodyResult.error) {
      sendJson(response, bodyResult.error, { detail: "Requisição inválida." })

      return
    }

    body =
      bodyResult.value === null ? undefined : JSON.stringify(bodyResult.value)
  }

  let upstream

  try {
    upstream = await callApi(fetchImpl, config, pathname, {
      method: request.method,

      accessToken: session.accessToken,

      contentType: body ? "application/json" : undefined,

      idempotencyKey: request.headers["idempotency-key"],

      body,

      search,
    })
  } catch {
    sendJson(response, 503, { detail: "Serviço temporariamente indisponível." })

    return
  }

  if (upstream.status === 204) {
    response.writeHead(204, {
      "Cache-Control": "private, no-store",

      "X-Content-Type-Options": "nosniff",
    })

    response.end()

    return
  }

  const contentType = upstream.headers.get("content-type") ?? ""

  if (!contentType.toLowerCase().includes("application/json")) {
    sendJson(response, 502, { detail: "Resposta inválida da API." })

    return
  }

  const bytes = await readLimitedResponse(upstream, MAX_API_RESPONSE_BYTES)

  if (bytes === null) {
    sendJson(response, 502, { detail: "Resposta acima do limite permitido." })

    return
  }

  let data

  try {
    data = JSON.parse(bytes.toString("utf8"))
  } catch {
    sendJson(response, 502, { detail: "Resposta inválida da API." })

    return
  }

  if (upstream.status >= 500) {
    sendJson(response, 503, { detail: "Serviço temporariamente indisponível." })

    return
  }

  sendJson(
    response,

    upstream.status,

    rewriteCoverUrls(cleanSensitiveFields(data)),
  )
}

export async function proxyMediaRequest(
  request,

  response,

  postId,

  session,

  config,

  fetchImpl = fetch,
) {
  await handleMedia(request, response, postId, session, config, fetchImpl)
}
