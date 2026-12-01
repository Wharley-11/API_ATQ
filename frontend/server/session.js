import {
  createCipheriv,
  createDecipheriv,
  createHash,
  randomBytes,
} from "node:crypto"

export const SESSION_COOKIE = "alcateia_admin_preview"

export function deriveSessionKey(secret) {
  if (typeof secret !== "string" || Buffer.byteLength(secret, "utf8") < 32) {
    throw new Error(
      "ADMIN_PREVIEW_SESSION_SECRET must contain at least 32 bytes.",
    )
  }

  return createHash("sha256").update(secret, "utf8").digest()
}

export function seal(value, secret) {
  const iv = randomBytes(12)

  const cipher = createCipheriv("aes-256-gcm", deriveSessionKey(secret), iv)

  const ciphertext = Buffer.concat([
    cipher.update(JSON.stringify(value), "utf8"),

    cipher.final(),
  ])

  const tag = cipher.getAuthTag()

  return [
    "v1",

    iv.toString("base64url"),

    tag.toString("base64url"),

    ciphertext.toString("base64url"),
  ].join(".")
}

export function unseal(value, secret) {
  if (typeof value !== "string") return null

  const [version, ivText, tagText, ciphertextText, ...extra] = value.split(".")

  if (
    version !== "v1" ||
    !ivText ||
    !tagText ||
    !ciphertextText ||
    extra.length
  ) {
    return null
  }

  try {
    const decipher = createDecipheriv(
      "aes-256-gcm",

      deriveSessionKey(secret),

      Buffer.from(ivText, "base64url"),
    )

    decipher.setAuthTag(Buffer.from(tagText, "base64url"))

    const plaintext = Buffer.concat([
      decipher.update(Buffer.from(ciphertextText, "base64url")),

      decipher.final(),
    ]).toString("utf8")

    return JSON.parse(plaintext)
  } catch {
    return null
  }
}

export function readCookies(request) {
  const cookies = new Map()

  for (const part of (request.headers.cookie ?? "").split(";")) {
    const separator = part.indexOf("=")

    if (separator <= 0) continue

    const name = part.slice(0, separator).trim()

    const value = part.slice(separator + 1).trim()

    if (!cookies.has(name)) cookies.set(name, value)
  }

  return cookies
}

export function serializeCookie(name, value, options = {}) {
  const attributes = [
    `${name}=${value}`,

    `Path=${options.path ?? "/"}`,

    "HttpOnly",

    "SameSite=Strict",
  ]

  if (options.secure) attributes.push("Secure")

  if (options.maxAge !== undefined) attributes.push(`Max-Age=${options.maxAge}`)

  return attributes.join("; ")
}

export function sessionCookieHeader(session, config) {
  const value = seal(session, config.sessionSecret)

  const maxAge = Math.max(
    0,

    Math.floor((session.expiresAt - Date.now()) / 1000),
  )

  return serializeCookie(SESSION_COOKIE, value, {
    secure: config.secureCookies,

    maxAge,
  })
}

export function clearSessionCookie(config) {
  return serializeCookie(SESSION_COOKIE, "", {
    secure: config.secureCookies,

    maxAge: 0,
  })
}

export function uploadCookieName(uploadId) {
  return `alcateia_preview_upload_${uploadId}`
}

export function uploadCookieHeader(uploadId, payload, config) {
  return serializeCookie(
    uploadCookieName(uploadId),

    seal(payload, config.sessionSecret),

    {
      secure: config.secureCookies,

      path: `/admin-preview-api/uploads/${uploadId}`,

      maxAge: 300,
    },
  )
}

export function clearUploadCookie(uploadId, config) {
  return serializeCookie(uploadCookieName(uploadId), "", {
    secure: config.secureCookies,

    path: `/admin-preview-api/uploads/${uploadId}`,

    maxAge: 0,
  })
}

async function readJson(response) {
  try {
    return await response.json()
  } catch {
    return null
  }
}

export function isPreviewAdmin(profile) {
  return (
    profile?.role === 3 ||
    profile?.role === "3" ||
    (typeof profile?.role === "string" &&
      profile.role.toLowerCase() === "admin")
  )
}

function publicProfile(profile) {
  return {
    id: profile.id,

    name: profile.name,

    username: profile.username,

    curso: profile.curso ?? null,

    avatar_url: profile.avatar_url ?? null,

    role: profile.role,
  }
}

async function fetchProfile(apiBaseUrl, accessToken, fetchImpl) {
  const response = await fetchImpl(new URL("/profile/me", apiBaseUrl), {
    headers: { Authorization: `Bearer ${accessToken}` },

    redirect: "manual",

    signal: AbortSignal.timeout(15000),
  })

  return { response, profile: await readJson(response) }
}

export async function loadAuthorizedSession(
  request,
  config,
  fetchImpl = fetch,
) {
  const cookie = readCookies(request).get(SESSION_COOKIE)

  const session = unseal(cookie, config.sessionSecret)

  if (
    !session ||
    typeof session.accessToken !== "string" ||
    typeof session.refreshToken !== "string" ||
    !Number.isFinite(session.expiresAt)
  ) {
    return { status: 401, clearCookie: true }
  }

  let activeSession = session

  if (session.expiresAt <= Date.now() + 30000) {
    let refreshResponse

    try {
      refreshResponse = await fetchImpl(
        new URL("/auth/refresh", config.apiBaseUrl),
        {
          method: "POST",

          headers: { "Content-Type": "application/json" },

          body: JSON.stringify({ refresh_token: session.refreshToken }),

          redirect: "manual",

          signal: AbortSignal.timeout(15000),
        },
      )
    } catch {
      return { status: 503 }
    }

    const refreshed = await readJson(refreshResponse)

    if (
      !refreshResponse.ok ||
      typeof refreshed?.access_token !== "string" ||
      typeof refreshed?.refresh_token !== "string" ||
      !Number.isFinite(refreshed?.expires_in)
    ) {
      return { status: 401, clearCookie: true }
    }

    activeSession = {
      accessToken: refreshed.access_token,

      refreshToken: refreshed.refresh_token,

      expiresAt: Date.now() + refreshed.expires_in * 1000,
    }
  }

  let profileResult

  try {
    profileResult = await fetchProfile(
      config.apiBaseUrl,

      activeSession.accessToken,

      fetchImpl,
    )
  } catch {
    return { status: 503 }
  }

  if (profileResult.response.status === 401) {
    return { status: 401, clearCookie: true }
  }

  if (!profileResult.response.ok || !profileResult.profile?.id) {
    return { status: 503 }
  }

  if (!isPreviewAdmin(profileResult.profile)) {
    return { status: 403, clearCookie: true }
  }

  return {
    status: 200,

    session: activeSession,

    user: publicProfile(profileResult.profile),

    setCookie: activeSession !== session,
  }
}
