import { createReadStream, statSync } from "node:fs"

import { createServer } from "node:http"

import path from "node:path"

import { fileURLToPath } from "node:url"

import {
  clearSessionCookie,
  deriveSessionKey,
  loadAuthorizedSession,
  readCookies,
  seal,
  sessionCookieHeader,
  unseal,
} from "./session.js"

import { proxyApiRequest, proxyMediaRequest } from "./api-proxy.js"

const SERVER_DIRECTORY = path.dirname(fileURLToPath(import.meta.url))

const FRONTEND_DIRECTORY = path.resolve(SERVER_DIRECTORY, "..")

const MAX_LOGIN_BODY_BYTES = 16 * 1024

const LOGIN_WINDOW_MS = 60 * 1000

const LOGIN_MAX_ATTEMPTS = 10

const loginAttempts = new Map()

const UUID =
  "[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"

export function readConfig(environment = process.env) {
  const enabled =
    String(environment.ADMIN_PREVIEW_ENABLED ?? "false").toLowerCase() ===
    "true"

  const apiBaseUrl = new URL(
    environment.API_BASE_URL ?? "https://api-atq.onrender.com",
  )

  if (
    apiBaseUrl.protocol !== "https:" &&
    !["localhost", "127.0.0.1"].includes(apiBaseUrl.hostname)
  ) {
    throw new Error("API_BASE_URL must use HTTPS.")
  }

  if (
    apiBaseUrl.username ||
    apiBaseUrl.password ||
    apiBaseUrl.search ||
    apiBaseUrl.hash
  ) {
    throw new Error(
      "API_BASE_URL must be an origin without credentials or query values.",
    )
  }

  const config = {
    enabled,

    apiBaseUrl: apiBaseUrl.origin,

    supabaseStorageOrigin: environment.SUPABASE_STORAGE_ORIGIN ?? "",

    sessionSecret: environment.ADMIN_PREVIEW_SESSION_SECRET ?? "",

    secureCookies: environment.ADMIN_PREVIEW_COOKIE_SECURE !== "false",

    mercadoPagoPublicKey: environment.MP_PUBLIC_KEY ?? "",

    distDirectory: path.join(FRONTEND_DIRECTORY, "dist-admin-preview"),
  }

  if (enabled) {
    deriveSessionKey(config.sessionSecret)

    if (!config.supabaseStorageOrigin) {
      throw new Error(
        "SUPABASE_STORAGE_ORIGIN is required when the preview is enabled.",
      )
    }

    const storageOrigin = new URL(config.supabaseStorageOrigin)

    if (
      storageOrigin.protocol !== "https:" ||
      storageOrigin.username ||
      storageOrigin.password ||
      storageOrigin.pathname !== "/" ||
      storageOrigin.search ||
      storageOrigin.hash
    ) {
      throw new Error("SUPABASE_STORAGE_ORIGIN must be an HTTPS origin.")
    }

    config.supabaseStorageOrigin = storageOrigin.origin
  }

  return config
}

function sendJson(response, status, value, headers = {}) {
  response.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",

    "Cache-Control": "private, no-store",

    "X-Content-Type-Options": "nosniff",

    ...headers,
  })

  response.end(JSON.stringify(value))
}

function baseSecurityHeaders() {
  return {
    "X-Content-Type-Options": "nosniff",

    "X-Frame-Options": "DENY",

    "Referrer-Policy": "strict-origin-when-cross-origin",

    "Content-Security-Policy":
      "default-src 'self'; " +
      "script-src 'self' https://sdk.mercadopago.com https://*.mercadopago.com https://*.mlstatic.com; " +
      "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://*.mercadopago.com https://*.mlstatic.com; " +
      "img-src 'self' data: https:; " +
      "media-src 'self' https://*.mercadopago.com; " +
      "connect-src 'self' https://*.mercadopago.com https://*.mlstatic.com; " +
      "font-src 'self' data: https://fonts.gstatic.com https://*.mercadopago.com https://*.mlstatic.com; " +
      "frame-src https://*.mercadopago.com https://*.mercadolibre.com; " +
      "object-src 'none'; " +
      "base-uri 'self'; " +
      "form-action 'self'; " +
      "frame-ancestors 'none'",
  }
}

function sendError(response, status) {
  const messages = {
    400: "Requisição inválida.",

    401: "Autenticação necessária.",

    403: "Você não tem permissão para acessar este recurso.",

    404: "Rota não encontrada.",

    413: "Requisição acima do limite permitido.",

    415: "Tipo de conteúdo não suportado.",

    429: "Muitas tentativas. Tente novamente mais tarde.",

    500: "Não foi possível concluir a operação.",

    503: "Serviço temporariamente indisponível.",
  }

  sendJson(response, status, { detail: messages[status] ?? messages[500] })
}

function requestOriginMatches(request) {
  const origin = request.headers.origin

  if (!origin) return true

  let parsedOrigin

  try {
    parsedOrigin = new URL(origin)
  } catch {
    return false
  }

  const host = request.headers.host

  const forwardedProtocol = request.headers["x-forwarded-proto"]

  const protocol =
    typeof forwardedProtocol === "string"
      ? forwardedProtocol.split(",")[0].trim()
      : request.socket.encrypted
        ? "https"
        : "http"

  return (
    (protocol === "https" || protocol === "http") &&
    parsedOrigin.origin === `${protocol}://${host}`
  )
}

async function readJsonBody(request, maximumBytes) {
  const contentType = request.headers["content-type"] ?? ""

  if (!contentType.toLowerCase().startsWith("application/json")) {
    return { status: 415 }
  }

  const declaredLength = Number(request.headers["content-length"] ?? 0)

  if (declaredLength > maximumBytes) return { status: 413 }

  const chunks = []

  let length = 0

  for await (const chunk of request) {
    length += chunk.length

    if (length > maximumBytes) return { status: 413 }

    chunks.push(chunk)
  }

  try {
    const value = JSON.parse(Buffer.concat(chunks).toString("utf8"))

    if (!value || typeof value !== "object" || Array.isArray(value)) {
      return { status: 400 }
    }

    return { value }
  } catch {
    return { status: 400 }
  }
}

function loginIsRateLimited(request) {
  const forwarded = request.headers["x-forwarded-for"]

  const address =
    (typeof forwarded === "string" ? forwarded.split(",")[0].trim() : "") ||
    request.socket.remoteAddress ||
    "unknown"

  const now = Date.now()

  const attempts = (loginAttempts.get(address) ?? []).filter(
    (timestamp) => now - timestamp < LOGIN_WINDOW_MS,
  )

  if (attempts.length >= LOGIN_MAX_ATTEMPTS) {
    loginAttempts.set(address, attempts)

    return true
  }

  attempts.push(now)

  loginAttempts.set(address, attempts)

  if (loginAttempts.size > 10000) {
    for (const [key, timestamps] of loginAttempts) {
      if (timestamps.every((timestamp) => now - timestamp >= LOGIN_WINDOW_MS)) {
        loginAttempts.delete(key)
      }
    }
  }

  return false
}

async function readApiJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

async function proxyHealth(response, config, fetchImpl) {
  let upstream

  try {
    upstream = await fetchImpl(new URL("/api/health", config.apiBaseUrl), {
      method: "GET",

      headers: { Accept: "application/json" },

      redirect: "manual",

      signal: AbortSignal.timeout(10000),
    })
  } catch {
    sendError(response, 503)

    return
  }

  const health = upstream.ok ? await readApiJson(upstream) : null

  if (health?.status !== "ok") {
    sendError(response, 503)

    return
  }

  sendJson(response, 200, { status: "ok" })
}

function profileForBrowser(profile) {
  return {
    id: profile.id,

    name: profile.name,

    username: profile.username,

    curso: profile.curso ?? null,

    avatar_url: profile.avatar_url ?? null,

    role: profile.role,
  }
}

async function createLoginSession(request, response, config, fetchImpl) {
  if (request.method !== "POST") {
    sendError(response, 404)

    return
  }

  if (!requestOriginMatches(request)) {
    sendError(response, 403)

    return
  }

  if (loginIsRateLimited(request)) {
    sendError(response, 429)

    return
  }

  const bodyResult = await readJsonBody(request, MAX_LOGIN_BODY_BYTES)

  if (bodyResult.status) {
    sendError(response, bodyResult.status)

    return
  }

  if (
    typeof bodyResult.value.email !== "string" ||
    typeof bodyResult.value.password !== "string" ||
    Object.keys(bodyResult.value).some(
      (key) => !["email", "password"].includes(key),
    )
  ) {
    sendError(response, 400)

    return
  }

  let loginResponse

  try {
    loginResponse = await fetchImpl(new URL("/auth/login", config.apiBaseUrl), {
      method: "POST",

      headers: { "Content-Type": "application/json" },

      body: JSON.stringify(bodyResult.value),

      redirect: "manual",

      signal: AbortSignal.timeout(15000),
    })
  } catch {
    sendError(response, 503)

    return
  }

  const tokens = await readApiJson(loginResponse)

  if (
    !loginResponse.ok ||
    typeof tokens?.access_token !== "string" ||
    typeof tokens?.refresh_token !== "string" ||
    !Number.isFinite(tokens?.expires_in) ||
    tokens.expires_in <= 0
  ) {
    sendJson(response, loginResponse.status >= 500 ? 503 : 401, {
      detail: "E-mail ou senha inválidos.",
    })

    return
  }

  let profileResponse

  try {
    profileResponse = await fetchImpl(
      new URL("/profile/me", config.apiBaseUrl),
      {
        headers: { Authorization: `Bearer ${tokens.access_token}` },

        redirect: "manual",

        signal: AbortSignal.timeout(15000),
      },
    )
  } catch {
    sendError(response, 503)

    return
  }

  const profile = await readApiJson(profileResponse)

  if (!profileResponse.ok || !profile?.id) {
    sendError(response, profileResponse.status === 401 ? 401 : 503)

    return
  }

  const session = {
    accessToken: tokens.access_token,

    refreshToken: tokens.refresh_token,

    expiresAt: Date.now() + tokens.expires_in * 1000,
  }

  const isAdmin =
    profile.role === 3 ||
    profile.role === "3" ||
    (typeof profile.role === "string" && profile.role.toLowerCase() === "admin")

  response.writeHead(isAdmin ? 200 : 403, {
    ...baseSecurityHeaders(),

    "Content-Type": "application/json; charset=utf-8",

    "Cache-Control": "private, no-store",

    "Set-Cookie": isAdmin
      ? sessionCookieHeader(session, config)
      : clearSessionCookie(config),
  })

  if (!isAdmin) {
    response.end(
      JSON.stringify({
        detail: "Você não tem permissão para acessar este recurso.",
      }),
    )

    return
  }

  response.end(JSON.stringify({ user: profileForBrowser(profile) }))
}

async function logout(request, response, config, fetchImpl) {
  if (request.method !== "POST") {
    sendError(response, 404)

    return
  }

  if (!requestOriginMatches(request)) {
    sendError(response, 403)

    return
  }

  const cookie = readCookies(request).get("alcateia_admin_preview")

  const session = unseal(cookie, config.sessionSecret)

  let revocationFailed = false

  if (session?.accessToken) {
    try {
      const upstream = await fetchImpl(
        new URL("/auth/logout", config.apiBaseUrl),
        {
          method: "POST",

          headers: { Authorization: `Bearer ${session.accessToken}` },

          redirect: "manual",

          signal: AbortSignal.timeout(10000),
        },
      )

      revocationFailed = !upstream.ok && ![401, 403].includes(upstream.status)
    } catch {
      revocationFailed = true
    }
  }

  if (revocationFailed) {
    sendJson(
      response,

      503,

      {
        detail:
          "Sessão local encerrada, mas não foi possível revogar a sessão remota.",
      },

      {
        ...baseSecurityHeaders(),

        "Set-Cookie": clearSessionCookie(config),
      },
    )

    return
  }

  response.writeHead(204, {
    ...baseSecurityHeaders(),

    "Cache-Control": "private, no-store",

    "Set-Cookie": clearSessionCookie(config),
  })

  response.end()
}

async function serveProtectedFile(
  response,
  filePath,
  contentType,
  statusCode = 200,
) {
  let fileStats

  try {
    fileStats = statSync(filePath)
  } catch {
    sendError(response, 503)

    return
  }

  if (!fileStats.isFile()) {
    sendError(response, 404)

    return
  }

  response.writeHead(statusCode, {
    ...baseSecurityHeaders(),

    "Content-Type": contentType,

    "Content-Length": fileStats.size,

    "Cache-Control": "private, no-store",
  })

  createReadStream(filePath).pipe(response)
}

function applyAuthCookie(response, auth, config) {
  if (auth.clearCookie) {
    response.setHeader("Set-Cookie", clearSessionCookie(config))
  } else if (auth.setCookie) {
    response.setHeader("Set-Cookie", sessionCookieHeader(auth.session, config))
  }
}

async function handlePreviewRequest(request, response, config, fetchImpl) {
  if (!config.enabled) {
    sendError(response, 404)

    return
  }

  const requestUrl = new URL(request.url, "http://preview.local")

  const pathname = requestUrl.pathname

  if (pathname === "/api/health") {
    if (request.method !== "GET") {
      sendError(response, 404)

      return
    }

    await proxyHealth(response, config, fetchImpl)

    return
  }

  if (pathname === "/admin-preview-session/login") {
    await createLoginSession(request, response, config, fetchImpl)

    return
  }

  if (pathname === "/admin-preview-session/logout") {
    await logout(request, response, config, fetchImpl)

    return
  }

  const assetMatch = pathname.match(
    /^\/admin-preview\/assets\/([A-Za-z0-9._-]+)$/,
  )

  if (assetMatch && request.method === "GET") {
    const assetPath = path.join(config.distDirectory, "assets", assetMatch[1])

    await serveProtectedFile(response, assetPath, contentTypeFor(assetPath))

    return
  }

  const previewPage =
    pathname === "/admin-preview" || pathname === "/admin-preview/"

  const auth = await loadAuthorizedSession(request, config, fetchImpl)

  if (auth.status !== 200) {
    if (auth.clearCookie) applyAuthCookie(response, auth, config)

    if (previewPage && auth.status === 401 && request.method === "GET") {
      await serveProtectedFile(
        response,

        path.join(config.distDirectory, "admin-preview.html"),

        "text/html; charset=utf-8",

        401,
      )

      return
    }

    sendError(response, auth.status)

    return
  }

  applyAuthCookie(response, auth, config)

  if (pathname === "/admin-preview-session/me" && request.method === "GET") {
    sendJson(response, 200, { user: auth.user })

    return
  }

  if (
    pathname === "/admin-preview-session/config" &&
    request.method === "GET"
  ) {
    sendJson(response, 200, {
      mercadoPagoPublicKey: config.mercadoPagoPublicKey || null,
    })

    return
  }

  if (previewPage) {
    if (request.method !== "GET") {
      sendError(response, 404)

      return
    }

    await serveProtectedFile(
      response,

      path.join(config.distDirectory, "admin-preview.html"),

      "text/html; charset=utf-8",
    )

    return
  }

  if (
    pathname === "/admin-preview-api/session/me" &&
    request.method === "GET"
  ) {
    sendJson(response, 200, { user: auth.user })

    return
  }

  if (
    pathname === "/admin-preview-api/session/config" &&
    request.method === "GET"
  ) {
    sendJson(response, 200, {
      mercadoPagoPublicKey: config.mercadoPagoPublicKey || null,
    })

    return
  }

  const apiMatch = pathname.match(/^\/admin-preview-api(\/.*)?$/)

  if (apiMatch) {
    if (
      !["GET", "HEAD"].includes(request.method) &&
      !requestOriginMatches(request)
    ) {
      sendError(response, 403)

      return
    }

    const apiPath = apiMatch[1] || "/"

    await proxyApiRequest(
      request,

      response,

      apiPath.startsWith("/uploads/")
        ? apiPath
        : apiPath.startsWith("/media/")
          ? apiPath
          : apiPath,

      requestUrl.search,

      auth.session,

      config,

      fetchImpl,
    )

    return
  }

  const mediaMatch = pathname.match(
    new RegExp(`^/admin-preview-media/posts/(${UUID})$`),
  )

  if (mediaMatch && ["GET", "HEAD"].includes(request.method)) {
    await proxyMediaRequest(
      request,

      response,

      mediaMatch[1],

      auth.session,

      config,

      fetchImpl,
    )

    return
  }

  sendError(response, 404)
}

function contentTypeFor(filePath) {
  const extension = path.extname(filePath).toLowerCase()

  return (
    {
      ".js": "text/javascript; charset=utf-8",

      ".css": "text/css; charset=utf-8",

      ".svg": "image/svg+xml",

      ".woff": "font/woff",

      ".woff2": "font/woff2",

      ".png": "image/png",

      ".jpg": "image/jpeg",

      ".webp": "image/webp",
    }[extension] ?? "application/octet-stream"
  )
}

export function createPreviewServer(config, fetchImpl = fetch) {
  return createServer((request, response) => {
    Promise.resolve(
      handlePreviewRequest(request, response, config, fetchImpl),
    ).catch(
      () => {
        if (response.headersSent) {
          response.destroy()
        } else {
          sendError(response, 500)
        }
      },
    )
  })
}

const invokedPath = process.argv[1] ? path.resolve(process.argv[1]) : ""

if (invokedPath === fileURLToPath(import.meta.url)) {
  const config = readConfig()

  const port = Number(process.env.PORT ?? 3000)

  const server = createPreviewServer(config)

  server.listen(port, "0.0.0.0", () => {
    process.stdout.write(`Admin preview BFF listening on port ${port}.\n`)
  })
}
