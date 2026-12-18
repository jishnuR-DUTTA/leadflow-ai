import { z } from "zod"
import { ApiError } from "@/lib/errors"
import { backend } from "@/server/backend"
import { checkLogin, end, start } from "@/server/session"
import { checkRequest, failure, json, payload } from "@/server/http"

export async function POST(req: Request, ctx: { params: Promise<{ operation: string }> }) {
  try {
    checkRequest(req)
    const { operation } = await ctx.params
    if (operation === "logout") {
      await end(req)
    } else if (operation === "login") {
      const input = z.strictObject({ password: z.string().max(512) }).safeParse(await payload(req, 4096))
      if (!input.success) throw new ApiError(401)
      checkLogin(input.data.password)
      await backend("leads", { limit: 1 }, undefined)
      return json({ ok: true, scope: await start() })
    } else throw new ApiError(404)
    return json({ ok: true })
  } catch (error) {
    return failure(error)
  }
}
