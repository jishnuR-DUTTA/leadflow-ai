import { z } from "zod"
import * as api from "./generated"

// FastAPI's unannotated dictionary projections. Keep these aligned with action_api,
// dashboard_api, error_queue.inspect, action_view and review_view.
const id = z.guid()
const text = z.string()
const nullable = text.nullable()
const count = z.int().nonnegative()
const recoveryId = z.union([id, z.string().regex(/^[0-9a-f]{32}$/i)])
const state = z.enum(["pending", "failed", "sent", "cancelled"])
const grade = api.Score.shape.classification.nullable()
const meeting = z.object({
  id, lead_id: id, provider: text, starts_at: nullable, state: text, created_at: text,
})
export const booking = z.object({
  conversation: api.Automation,
  meetings: meeting.extend({
    details: z.object({ simulated: z.boolean(), conversation_id: nullable, channel: text }).nullable(),
  }).array(),
})
export const review = z.object({
  id, lead_id: id.nullable(), source: text, event_id: text, reason: text, created_at: text,
  resolved_at: nullable, owner: nullable, priority: text, status: text, conversation_id: nullable,
  classification: grade.optional(), confidence: z.number().min(0).max(1).nullish(),
  notes: nullable.optional(),
  context: z.object({ flags: text.array(), missing: text.array(), category: text }).optional(),
})
export const action = z.object({
  idempotency_key: text, lead_id: id, kind: text, state, created_at: text, source: nullable,
  event_id: nullable, conversation_id: nullable, due_at: nullable, completed_at: nullable,
  attempts: count.nullable(), max_attempts: count.nullable(), delivery_id: id.nullable(),
  template_version: nullable, last_error: nullable, status: text, action_id: text,
  simulated: z.boolean().optional(), trace_id: nullable.optional(), questions: text.array().optional(),
  retryable: z.boolean().optional(), latest_failure: text.optional(), message: text.optional(),
  meeting_id: text.optional(),
})
export const queueItem = z.object({
  error_id: recoveryId, stage: text, event_id: nullable, source: nullable, lead_id: id.nullable(),
  action_id: nullable, category: nullable, description: text, first_failure: nullable,
  latest_failure: nullable, next_retry: nullable, retryable: z.boolean(), attempts: count,
  max_attempts: count, status: z.enum(["blocked", "pending"]),
})
const resolved = z.object({ error_id: recoveryId, status: z.literal("resolved") })
const overview = z.object({
  id, source: text, classification: grade, status: api.Status, score: count.max(100).nullable(),
  created_at: text, updated_at: text, reviews: count, bookings: count, pending: count,
  failed: count, activity: nullable, activity_at: nullable,
})
const audit = z.object({
  id, lead_id: id.nullable(), created_at: text, source: text, event_id: text,
  decision: text, action: nullable, model_version: nullable, prompt_version: nullable,
  trace_id: nullable, latency_ms: z.number().nullable(), retry_count: count.nullable(),
  tokens: count.nullable(), failure: nullable,
})

const none = z.strictObject({})
const key = z.strictObject({ id })
const page = (max: number) => z.strictObject({
  limit: z.coerce.number().int().min(1).max(max).optional(),
  offset: z.coerce.number().int().min(0).optional(),
})
const get = <Q extends z.ZodObject, R extends z.ZodType>(path: string, query: Q, response: R) =>
  ({ method: "GET", path, query, response, input: z.undefined() } as const)
const post = <Q extends z.ZodObject, B extends z.ZodType, R extends z.ZodType>(
  path: string, query: Q, input: B, response: R,
) => ({ method: "POST", path, query, input, response } as const)

const noBody = z.null()
const errorKey = z.strictObject({ id: recoveryId })
export const operations = {
  health: get("/health", none, api.Health),
  leads: get("/leads", page(100), api.Lead.array()),
  lead: get("/leads/:id", key, api.Lead),
  activities: get("/leads/:id/activities", key, api.Activity.array()),
  booking: get("/leads/:id/booking", key, booking),
  leadActions: get("/leads/:id/actions", key, action.array()),
  overview: get("/crm/overview", page(200), overview.array()),
  bookings: get("/crm/bookings", page(200), meeting.extend({ conversation_id: nullable }).array()),
  audit: get("/crm/audit", page(100).extend({ lead_id: id.optional() }), audit.array()),
  actions: get("/actions", page(200).extend({ state: state.optional() }), action.array()),
  reviews: get("/reviews", page(200).extend({ resolved: z.enum(["true", "false"]).optional() }), review.array()),
  review: get("/reviews/:id", key, review),
  errors: get("/errors", page(100), queueItem.array()),
  retry: post("/errors/:id/retry", errorKey, noBody, resolved),
  reconcile: post("/errors/:id/resolve", errorKey, noBody, resolved),
  processDue: post("/actions/process", z.strictObject({ lead_id: id }), noBody,
    z.object({ simulated: z.literal(true), processed: count })),
  assign: post("/reviews/:id/assign", key, api.Operator, review),
  resolve: post("/reviews/:id/resolve", key, api.Resolution, review),
  takeover: post("/leads/:id/takeover", key, api.Operator, api.Automation),
  release: post("/leads/:id/release", key, api.Operator, api.Automation),
  reconsent: post("/leads/:id/reconsent", key, api.Consent, api.Automation),
  instagram: post("/webhooks/instagram", none, api.InstagramPayload, api.Result),
  website: post("/webhooks/website", none, api.WebsitePayload, api.Result),
  reply: post("/leads/:id/reply", key, api.ReplyPayload, api.Result),
}

type Contract = typeof operations
export type Operation = keyof Contract
export type Read = { [K in Operation]: Contract[K]["method"] extends "GET" ? K : never }[Operation]
export type Write = Exclude<Operation, Read>
export type Params<K extends Operation> = z.output<Contract[K]["query"]>
export type Input<K extends Operation> = z.input<Contract[K]["input"]>
export type Output<K extends Operation> = z.output<Contract[K]["response"]>
