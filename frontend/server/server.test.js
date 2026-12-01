import assert from "node:assert/strict"

import { afterEach, test } from "node:test"

import { createPreviewServer, readConfig } from "./index.js"

import { seal, SESSION_COOKIE } from "./session.js"

const SESSION_SECRET = "preview-session-test-secret-0123456789"

const servers = new Set()

function config(enabled = true) {
  return readConfig({
    ADMIN_PREVIEW_ENABLED: String(enabled),

    ADMIN_PREVIEW_SESSION_SECRET: SESSION_SECRET,

    ADMIN_PREVIEW_COOKIE_SECURE: "false",

    API_BASE_URL: "https://api.example.test",

    SUPABASE_STORAGE_ORIGIN: "https://storage.example.test",
  })
}

async function startServer(options = {}) {
  const server = createPreviewServer(config(options.enabled), options.fetchImpl)

  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve))

  servers.add(server)

  return `http://127.0.0.1:${server.address().port}`
}

function response(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status,

    headers: { "Content-Type": "application/json" },
  })
}

function sessionCookie() {
  const value = seal(
    {
      accessToken: "private-access-token",

      refreshToken: "private-refresh-token",

      expiresAt: Date.now() + 60_000,
    },

    SESSION_SECRET,
  )

  return `${SESSION_COOKIE}=${value}`
}

function apiStub(role = 3, calls = []) {
  return async (input, init = {}) => {
    const url = new URL(input)

    calls.push({ path: url.pathname, method: init.method ?? "GET" })

    if (url.pathname === "/profile/me") {
      return response({
        id: "00000000-0000-4000-8000-000000000001",

        name: "Preview User",

        username: "preview",

        role,
      })
    }

    if (url.pathname === "/products") {
      return response({
        items: [],

        next_cursor: null,

        access_token: "must-not-reach-browser",

        refresh_token: "must-not-reach-browser",

        token_hash: "must-not-reach-browser",
      })
    }

    if (url.pathname === "/seller/products") {
      return response([])
    }

    return response({ detail: "Not found" }, 404)
  }
}

afterEach(async () => {
  await Promise.all(
    [...servers].map(
      (server) =>
        new Promise((resolve) => {
          server.close(resolve)
        }),
    ),
  )

  servers.clear()
})

test("disabled preview routes return 404", async () => {
  const baseUrl = await startServer({ enabled: false })

  const result = await fetch(`${baseUrl}/admin-preview`)

  assert.equal(result.status, 404)

  const health = await fetch(`${baseUrl}/api/health`)

  assert.equal(health.status, 404)
})

test("health check is public and proxies only a generic healthy status", async () => {
  const calls = []
  const fetchImpl = async (input, init = {}) => {
    const url = new URL(input)
    calls.push({ path: url.pathname, method: init.method })
    return response({
      status: "ok",
      service: "private-service-name",
      debug: true,
    })
  }
  const baseUrl = await startServer({ fetchImpl })

  const result = await fetch(`${baseUrl}/api/health`)

  assert.equal(result.status, 200)
  assert.deepEqual(await result.json(), { status: "ok" })
  assert.deepEqual(calls, [{ path: "/api/health", method: "GET" }])
})

test("health check reports upstream failures without exposing details", async () => {
  const fetchImpl = async () => response({ detail: "internal failure" }, 500)
  const baseUrl = await startServer({ fetchImpl })

  const result = await fetch(`${baseUrl}/api/health`)

  assert.equal(result.status, 503)
  assert.doesNotMatch(await result.text(), /internal failure/)
})

test("preview API returns 401 without a session", async () => {
  const baseUrl = await startServer({ fetchImpl: apiStub() })

  const result = await fetch(`${baseUrl}/admin-preview-api/products`)

  assert.equal(result.status, 401)
})

test("non-admin profile is denied and its cookie is cleared", async () => {
  const baseUrl = await startServer({ fetchImpl: apiStub(2) })

  const result = await fetch(`${baseUrl}/admin-preview-api/products`, {
    headers: { Cookie: sessionCookie() },
  })

  assert.equal(result.status, 403)

  assert.match(result.headers.get("set-cookie") ?? "", /Max-Age=0/)
})

test("admin can use allowed routes without exposing upstream tokens", async () => {
  const baseUrl = await startServer({ fetchImpl: apiStub() })

  const result = await fetch(`${baseUrl}/admin-preview-api/products`, {
    headers: { Cookie: sessionCookie() },
  })

  assert.equal(result.status, 200)

  const body = await result.text()

  assert.doesNotMatch(
    body,
    /private-access-token|private-refresh-token|must-not-reach-browser/,
  )

  assert.match(result.headers.get("cache-control") ?? "", /no-store/)
})

test("admin can load seller products through the authenticated API proxy", async () => {
  const calls = []
  const baseUrl = await startServer({ fetchImpl: apiStub(3, calls) })

  const result = await fetch(`${baseUrl}/admin-preview-api/seller/products`, {
    headers: { Cookie: sessionCookie() },
  })

  assert.equal(result.status, 200)
  assert.deepEqual(await result.json(), [])
  assert.ok(
    calls.some(
      ({ path, method }) => path === "/seller/products" && method === "GET",
    ),
  )
})

test("admin login stores tokens only in the HttpOnly cookie", async () => {
  const fetchImpl = async (input) => {
    const url = new URL(input)

    if (url.pathname === "/auth/login") {
      return response({
        access_token: "login-access-token",

        refresh_token: "login-refresh-token",

        expires_in: 3600,
      })
    }

    if (url.pathname === "/profile/me") {
      return response({
        id: "00000000-0000-4000-8000-000000000001",

        name: "Preview User",

        username: "preview",

        role: "admin",
      })
    }

    return response({ detail: "Not found" }, 404)
  }

  const baseUrl = await startServer({ fetchImpl })

  const result = await fetch(`${baseUrl}/admin-preview-session/login`, {
    method: "POST",

    headers: { "Content-Type": "application/json" },

    body: JSON.stringify({
      email: "preview@example.test",
      password: "pass1234",
    }),
  })

  const body = await result.text()

  assert.equal(result.status, 200)

  assert.doesNotMatch(body, /login-access-token|login-refresh-token/)

  assert.match(result.headers.get("set-cookie") ?? "", /HttpOnly/)
})

test("unlisted API routes are not proxied", async () => {
  const calls = []

  const baseUrl = await startServer({ fetchImpl: apiStub(3, calls) })

  const result = await fetch(`${baseUrl}/admin-preview-api/not-allowed`, {
    headers: { Cookie: sessionCookie() },
  })

  assert.equal(result.status, 404)

  assert.equal(calls.filter(({ path }) => path === "/not-allowed").length, 0)
})

test("cross-origin writes are rejected before reaching the API", async () => {
  const calls = []

  const baseUrl = await startServer({ fetchImpl: apiStub(3, calls) })

  const result = await fetch(`${baseUrl}/admin-preview-api/cart/items`, {
    method: "POST",

    headers: {
      Cookie: sessionCookie(),

      Origin: "https://attacker.example",

      "Content-Type": "application/json",
    },

    body: JSON.stringify({
      product_id: "00000000-0000-4000-8000-000000000001",
    }),
  })

  assert.equal(result.status, 403)

  assert.equal(calls.filter(({ path }) => path === "/cart/items").length, 0)
})
