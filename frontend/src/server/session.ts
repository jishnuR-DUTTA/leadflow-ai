import "server-only"
import { cookies } from "next/headers"
import { redirect } from "next/navigation"
import { randomUUID, timingSafeEqual, createHash, createHmac } from "node:crypto"
import { sealData, unsealData } from "iron-session"
import { ApiError } from "@/lib/errors"
import { settings } from "./config"

// Single Node server. Restart, logout and credential rotation invalidate saved cookies.
type Session = { id: string; scope: string; expires: number; digest: string }
const shared = globalThis as typeof globalThis & {
  leadflowAuth?: { active: Map<string, Session>; attempts: number[] }
}
const state = shared.leadflowAuth ??= { active: new Map<string, Session>(), attempts: [] as number[] }

function options() {
  const c = settings()
  const password = createHmac("sha256", c.secret)
    .update(JSON.stringify([c.origin, c.api, c.password, c.crm, c.webhook])).digest("hex")
  return { password, ttl: c.ttl }
}

export function checkLogin(value: string) {
  const now = Date.now()
  state.attempts = state.attempts.filter(time => time > now - 60000)
  if (state.attempts.length >= 5) throw new ApiError(429)
  state.attempts.push(now)
  const hash = (s: string) => createHash("sha256").update(s).digest()
  if (!timingSafeEqual(hash(value), hash(settings().password))) throw new ApiError(401)
}

export async function current() {
  const token = (await cookies()).get(settings().cookie)?.value
  if (!token) return null
  const data = await unsealData<{ id?: string }>(token, options()).catch(() => null)
  if (!data?.id) return null
  const session = state.active.get(data.id)
  if (session && session.digest !== createHash("sha256").update(token).digest("hex")) return null
  if (!session || session.expires <= Date.now()) {
    state.active.delete(data.id)
    return null
  }
  return session
}

export async function requirePage() {
  const session = await current().catch(() => null)
  if (!session) redirect("/login")
  return { scope: session.scope, expires: session.expires }
}

export async function requireApi(req: Request) {
  const session = await current()
  if (!session || req.headers.get("x-leadflow-session") !== session.scope) throw new ApiError(401)
  return session
}

async function write(value: string, maxAge: number) {
  const c = settings()
  const jar = await cookies()
  jar.set(c.cookie, value, {
    httpOnly: true, secure: c.secure, sameSite: "strict", path: "/", maxAge,
  })
}

export async function start() {
  const old = await current()
  if (old) state.active.delete(old.id)
  const { ttl } = settings()
  const now = Date.now()
  for (const [id, item] of state.active) if (item.expires <= now) state.active.delete(id)
  const id = randomUUID()
  const scope = randomUUID()
  const expires = now + ttl * 1000
  const token = await sealData({ id }, options())
  await write(token, ttl)
  state.active.set(id, { id, scope, expires, digest: createHash("sha256").update(token).digest("hex") })
  return scope
}

export async function end(req: Request) {
  const session = await requireApi(req)
  state.active.delete(session.id)
  await write("", 0)
}
