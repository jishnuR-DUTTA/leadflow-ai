import "server-only"
import { z } from "zod"
import { ApiError } from "@/lib/errors"

const local = ["127.0.0.1", "[::1]", "localhost"]
const secret = z.string().min(32).max(512).regex(/^[!-~]+$/)

export function settings() {
  const env = process.env
  const parsed = z.object({
    api: z.url(),
    origin: z.url(),
    crm: secret,
    webhook: secret,
    password: z.string().max(512).refine(p => p.trim().length >= 12),
    secret,
    ttl: z.coerce.number().int().min(1).max(28800),
    timeout: z.coerce.number().int().min(1).max(180),
  }).safeParse({
    api: env.LEADFLOW_API_URL,
    origin: env.LEADFLOW_FRONTEND_ORIGIN,
    crm: env.LEADFLOW_CRM_KEY,
    webhook: env.LEADFLOW_WEBHOOK_KEY,
    password: env.LEADFLOW_DASHBOARD_PASSWORD,
    secret: env.LEADFLOW_SESSION_SECRET,
    ttl: env.LEADFLOW_SESSION_SECONDS ?? 1800,
    timeout: env.LEADFLOW_DASHBOARD_TIMEOUT ?? 160,
  })
  if (!parsed.success) throw new ApiError(503)
  const c = parsed.data
  const api = new URL(c.api)
  const origin = new URL(c.origin)
  const https = origin.protocol === "https:"
  if (
    !local.includes(api.hostname) || !api.port || !["https:", "http:"].includes(api.protocol) ||
    api.origin !== c.api || origin.origin !== c.origin || c.api === c.origin ||
    (!https && (process.env.NODE_ENV !== "development" || origin.protocol !== "http:" || !local.includes(origin.hostname))) ||
    new Set([c.crm, c.webhook, c.password, c.secret]).size !== 4
  ) throw new ApiError(503)
  return { ...c, secure: https, cookie: https ? "__Host-leadflow" : "leadflow-local" }
}
