import "server-only"
import { operations, type Operation, type Output, type Params, type Input } from "@/lib/contracts"
import { ApiError } from "@/lib/errors"
import { settings } from "./config"

export function operation(name: string): Operation {
  if (!Object.hasOwn(operations, name)) throw new ApiError(404)
  return name as Operation
}

export function parameters<K extends Operation>(name: K, search: URLSearchParams) {
  if (new Set(search.keys()).size !== search.size) throw new ApiError(400)
  const parsed = operations[name].query.safeParse(Object.fromEntries(search))
  if (!parsed.success) throw new ApiError(422)
  return parsed.data as Params<K>
}

export async function backend<K extends Operation>(
  name: K, params: Params<K>, body: Input<K>,
): Promise<{ status: number; data: Output<K> }> {
  const cfg = settings()
  const spec = operations[operation(name)]
  const input = spec.input.safeParse(body)
  const query = spec.query.safeParse(params)
  if (!input.success || !query.success) throw new ApiError(422)
  const { id, ...rest } = query.data as Record<string, unknown>
  const url = new URL(spec.path.replace(":id", String(id)), cfg.api)
  if (url.origin !== cfg.api) throw new ApiError(400)
  for (const [key, value] of Object.entries(rest)) url.searchParams.set(key, String(value))

  const headers = new Headers({ Accept: "application/json" })
  if (name !== "health") headers.set("X-API-Key",
    name === "instagram" || name === "website" ? cfg.webhook : cfg.crm)
  const content = input.data == null ? undefined : JSON.stringify(input.data)
  if (content) headers.set("Content-Type", "application/json")
  const read = spec.method === "GET"
  const timeout = Math.min(cfg.timeout, read ? 8 : 180) * 1000
  for (let attempt = 0; ; attempt++) {
    const signal = AbortSignal.timeout(timeout)
    try {
      const res = await fetch(url, {
        method: spec.method, body: content, headers, signal, redirect: "manual",
        cache: "no-store", credentials: "omit",
      })
      if (res.status === 409 && ["website","instagram","reply"].includes(name)) {
        // A persisted identity review is distinct from a rejected event ID.
        const receipt = spec.response.safeParse(await res.json().catch(() => null))
        if (receipt.success && "outcome" in receipt.data && receipt.data.outcome === "conflict") {
          return { status: 409, data: { outcome:"conflict", lead_id:null } as Output<K> }
        }
        throw new ApiError(409)
      }
      if (!res.ok) {
        await res.body?.cancel()
        throw new ApiError(res.status >= 400 && res.status <= 599 ? res.status : 502)
      }
      const raw = await res.text()
      let decoded: unknown
      try { decoded = JSON.parse(raw) } catch { throw new ApiError(502) }
      const canonical = JSON.stringify(decoded)
      if ([cfg.crm, cfg.webhook, cfg.secret, cfg.password].some(value =>
        canonical.includes(JSON.stringify(value).slice(1, -1)))) throw new ApiError(502)
      const result = spec.response.safeParse(decoded)
      if (!result.success) throw new ApiError(502)
      return { status: res.status, data: result.data as Output<K> }
    } catch (cause) {
      const error = cause instanceof ApiError ? cause : new ApiError(signal.aborted ? 504 : 503)
      if (!read || attempt || ![503, 504].includes(error.status)) throw error
      await new Promise(resolve => setTimeout(resolve, 150))
    }
  }
}
