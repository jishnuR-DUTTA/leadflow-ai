import "server-only"
import { NextResponse } from "next/server"
import { ApiError } from "@/lib/errors"
import { settings } from "./config"

export function json(data: unknown, status = 200) {
  return NextResponse.json(data, {
    status, headers: { "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff" },
  })
}

export function failure(error: unknown) {
  const safe = error instanceof ApiError ? error : new ApiError(500)
  return json({ error: safe.message }, safe.status)
}

export function checkRequest(req: Request) {
  const { origin } = settings()
  const h = req.headers
  if (h.get("host") !== new URL(origin).host ||
      (h.has("sec-fetch-site") && h.get("sec-fetch-site") !== "same-origin") ||
      (h.has("origin") && h.get("origin") !== origin)) throw new ApiError(403)
  if (req.method !== "POST") return
  if (h.get("origin") !== origin || h.get("x-leadflow-request") !== "1") throw new ApiError(403)
  if (h.get("content-type")?.split(";")[0].trim().toLowerCase() !== "application/json") throw new ApiError(415)
}

export async function payload(req: Request, limit = 65536) {
  if (!req.body) throw new ApiError(400)
  const reader = req.body.getReader()
  const decoder = new TextDecoder()
  let length = 0
  let text = ""
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    length += value.length
    if (length > limit) {
      await reader.cancel()
      throw new ApiError(413)
    }
    text += decoder.decode(value, { stream: true })
  }
  try { return JSON.parse(text + decoder.decode()) as unknown }
  catch { throw new ApiError(400) }
}
