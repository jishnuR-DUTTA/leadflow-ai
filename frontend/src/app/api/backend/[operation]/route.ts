import { operations } from "@/lib/contracts"
import { ApiError } from "@/lib/errors"
import { backend, operation, parameters } from "@/server/backend"
import { requireApi } from "@/server/session"
import { checkRequest, failure, json, payload } from "@/server/http"

type Context = { params: Promise<{ operation: string }> }

async function handle(req: Request, context: Context) {
  try {
    await requireApi(req)
    checkRequest(req)
    const name = operation((await context.params).operation)
    const spec = operations[name]
    if (spec.method !== req.method) throw new ApiError(405)
    const query = parameters(name, new URL(req.url).searchParams)
    const input = spec.input.safeParse(req.method === "POST" ? await payload(req) : undefined)
    if (!input.success) throw new ApiError(422)
    const result = await backend(name, query, input.data)
    await requireApi(req)
    return json(result.data, result.status)
  } catch (error) {
    return failure(error)
  }
}

export { handle as GET, handle as POST }
