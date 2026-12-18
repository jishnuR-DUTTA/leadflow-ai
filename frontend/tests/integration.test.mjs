import { before, after, test } from "node:test"
import assert from "node:assert/strict"
import { createServer } from "node:http"
import { once } from "node:events"
import { spawn } from "node:child_process"
import { randomBytes } from "node:crypto"
import { setTimeout as wait } from "node:timers/promises"

const secret = () => randomBytes(32).toString("hex")
const password = secret(), crm = secret(), webhook = secret(), signing = secret()
const requests = []
const receipt = { outcome: "applied", lead_id: null, replay: false }
const website = { name: "Demo", message: "Hello", submission_id: "demo", email: "demo@example.org", timestamp: "2026-12-01T00:00:00Z" }
let base, origin, child, session, mode
const mock = createServer(async (req, res) => {
  requests.push({ url: req.url, key: req.headers["x-api-key"], method: req.method })
  res.setHeader("content-type", "application/json")
  if (mode === "identity") return res.writeHead(409).end(JSON.stringify({...receipt,outcome:"conflict",conversation_id:"private-thread"}))
  if (mode === "timeout") await wait(1400)
  if (mode === "redirect") {
    res.writeHead(302, { Location: "/unexpected" }).end()
  } else if (mode === "malformed") res.end(JSON.stringify({ detail: crm }))
  else if (typeof mode === "number") res.writeHead(mode).end(JSON.stringify({ detail: password }))
  else if (req.url === "/health") res.end(JSON.stringify({ status: "ok" }))
  else if (req.method === "POST") res.writeHead(202).end(JSON.stringify({ ...receipt, outcome: "queued" }))
  else res.end("[]")
})

async function listen(server) {
  server.listen(0, "127.0.0.1")
  await once(server, "listening")
  return server.address().port
}
before(async () => {
  const apiPort = await listen(mock)
  const temp = createServer()
  const port = await listen(temp)
  temp.close()
  base = "http://127.0.0.1:" + port
  // Model TLS termination locally. HTTP test client explicitly supplies the Secure cookie.
  origin = "https://127.0.0.1:" + port
  child = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", String(port)], {
    env: { ...process.env, NODE_ENV: "production", NEXT_TELEMETRY_DISABLED: "1",
      LEADFLOW_API_URL: "http://127.0.0.1:" + apiPort, LEADFLOW_FRONTEND_ORIGIN: origin,
      LEADFLOW_CRM_KEY: crm, LEADFLOW_WEBHOOK_KEY: webhook, LEADFLOW_DASHBOARD_PASSWORD: password,
      LEADFLOW_SESSION_SECRET: signing, LEADFLOW_SESSION_SECONDS: "12", LEADFLOW_DASHBOARD_TIMEOUT: "1" },
    stdio: "ignore",
  })
  for (let i = 0; i < 100; i++) {
    try { if ((await fetch(base + "/login")).ok) return } catch {}
    await wait(100)
  }
  throw new Error("Build the frontend before running the tests.")
})
after(() => { child?.kill(); mock.closeAllConnections(); mock.close() })

async function send(path, { auth = session, body, headers = {} } = {}) {
  const response = await fetch(base + path, {
    redirect: "manual", method: body === undefined ? "GET" : "POST",
    headers: { origin, "content-type": "application/json", "x-leadflow-request": "1",
      ...(auth ? { cookie: auth.cookie, "x-leadflow-session": auth.scope } : {}), ...headers },
    body: JSON.stringify(body),
  })
  const text = await response.text()
  for (const key of [password, crm, webhook, signing]) {
    assert.ok(!text.includes(key) && !JSON.stringify([...response.headers]).includes(key))
  }
  return { status: response.status, headers: response.headers, text }
}
const api = (op, options) => send("/api/backend/" + op, options)
async function login() {
  const res = await send("/api/auth/login", { body: { password } })
  assert.equal(res.status, 200)
  const cookie = res.headers.get("set-cookie")
  for (const field of ["HttpOnly", "Secure", "SameSite=strict", "Path=/", "Max-Age=12"]) {
    assert.ok(cookie.toLowerCase().includes(field.toLowerCase()))
  }
  session = { cookie: cookie.split(";")[0], scope: JSON.parse(res.text).scope }
}

test("all eight pages enforce login on direct requests", async () => {
  for (const name of ["", "leads", "conversations", "bookings", "human-review", "simulator", "monitoring", "evaluation"]) {
    const res = await send("/" + name)
    assert.equal(res.status, 307)
    assert.equal(res.headers.get("location"), "/login")
    assert.ok(!res.text.includes("Qualification funnel"))
  }
})
test("missing session rejected on backend and logout", async () => {
  assert.equal((await api("leads")).status, 401)
  assert.equal((await send("/api/auth/logout", { body: {} })).status, 401)
})
test("invalid password is generic and never reaches CRM", async () => {
  assert.equal((await send("/api/auth/login", { body: { password: "invalid" } })).status, 401)
  assert.equal(requests.length, 0)
})
test("cross-origin login is blocked", async () => {
  assert.equal((await send("/api/auth/login", { body: { password }, headers: { origin: "https://example.org" } })).status, 403)
})
test("valid login checks CRM and survives refresh", async () => {
  await login()
  assert.ok(requests.at(-1).key === crm)
  for (const path of ["/", "/", "/leads"]) {
    const r = await send(path)
    assert.equal(r.status, 200)
    assert.match(r.headers.get("cache-control"), /no-store/)
  }
})
test("tampering or stale cache scope denied", async () => {
  assert.equal((await api("health", { auth: { ...session, cookie: session.cookie + "x" } })).status, 401)
  assert.equal((await api("health", { headers: { "x-leadflow-session": "wrong" } })).status, 401)
})
test("login rotates and invalidates a previous session", async () => {
  const old = session
  await login()
  assert.ok(session.cookie !== old.cookie)
  assert.equal((await api("leads", { auth: old })).status, 401)
})
test("read routes apply auth scope, pagination, no-store and header isolation", async () => {
  const res = await api("leads?limit=2&offset=3", { headers: { "x-api-key": "discard" } })
  assert.equal(res.status, 200)
  assert.match(res.headers.get("cache-control"), /no-store/)
  assert.ok(requests.at(-1).key === crm)
  assert.equal(requests.at(-1).url, "/leads?limit=2&offset=3")
  assert.equal((await api("health")).status, 200)
  assert.equal(requests.at(-1).key, undefined)
})
test("allowlist, methods, duplicate parameters and invalid identifiers", async () => {
  const count = requests.length
  for (const path of ["unknown", "constructor", "leads?limit=200", "leads?url=https://example.org", "lead?id=bad", "leads?offset=0&offset=1"]) {
    assert.ok([400,404,422].includes((await api(path)).status))
  }
  assert.equal((await api("website")).status, 405)
  assert.equal(requests.length, count)
})
test("CSRF guards cover mutations and logout", async () => {
  assert.equal((await api("website", { body: website, headers: { origin: "https://example.org" } })).status, 403)
  assert.equal((await send("/api/auth/logout", { body: {}, headers: { "x-leadflow-request": "" } })).status, 403)
})
test("mocked ingestion uses only webhook key and preserves queued status", async () => {
  const r = await api("website", { body: website })
  assert.equal(r.status, 202)
  assert.equal(JSON.parse(r.text).outcome, "queued")
  assert.ok(requests.at(-1).key === webhook)
})
test("mocked reply uses CRM scope and refuses client-supplied fields", async () => {
  const op = "reply?id=12345678-abcd-4abc-8abc-123456789abc"
  const reply = { message: "Hello", source: "website", event_id: "event", conversation_id: "conversation", timestamp: website.timestamp }
  const count = requests.length
  assert.equal((await api(op, { body: { ...reply, classification: "Hot" } })).status, 422)
  assert.equal(requests.length, count)
  assert.equal((await api(op, { body: reply })).status, 202)
  assert.ok(requests.at(-1).key === crm)
})
test("persisted identity conflict returns only a minimal review receipt",async()=>{
  mode="identity"
  try {
    const r=await api("website",{body:website})
    assert.equal(r.status,409)
    assert.deepEqual(JSON.parse(r.text),{outcome:"conflict",lead_id:null})
  } finally { mode=undefined }
})
test("no mutation retries and no upstream diagnostic leakage", async () => {
  const count = requests.length
  try {
    for (mode of [400, 401, 403, 404, 409, 422, 429, 500, 503]) {
      assert.equal((await api("website", { body: website })).status, mode)
    }
    assert.equal(requests.length, count + 9)
  } finally { mode = undefined }
})
test("redirects and malformed responses fail closed", async () => {
  try {
    for (mode of ["redirect", "malformed"]) assert.equal((await api("health")).status, 502)
    assert.ok(!requests.some(req => req.url === "/unexpected"))
  } finally { mode = undefined }
})
test("bounded read retries and timeout", async () => {
  try {
    for (const [failure, code] of [[503,503], ["timeout",504], [429,429]]) {
      const before = requests.length
      mode = failure
      assert.equal((await api("health")).status, code)
      assert.equal(requests.length - before, code === 429 ? 1 : 2)
    }
  } finally { mode = undefined }
})
test("logout revokes replay of the original cookie", async () => {
  assert.equal((await send("/api/auth/logout", { body: {} })).status, 200)
  assert.equal((await api("leads")).status, 401)
})
test("an unavailable backend returns a sanitized 503", async () => {
  await login()
  mock.close()
  mock.closeAllConnections()
  assert.equal((await api("health")).status, 503)
})
test("expired session requires login", async () => {
  await wait(12100)
  assert.equal((await api("health")).status, 401)
  assert.equal((await send("/leads")).status, 307)
})
test("login throttling ignores forged forward headers", async () => {
  await send("/api/auth/login", { body: { password: "no" } })
  assert.equal((await send("/api/auth/login", { body: { password }, headers: { "x-forwarded-for": "127.0.0.2" } })).status, 429)
})
