import { test } from "node:test"
import assert from "node:assert/strict"
import { QueryClient } from "@tanstack/react-query"
import { clearSession } from "../src/lib/cache.ts"
import { Lead, Qualification, ReplyPayload, Score, Confidence } from "../src/lib/generated.ts"

test("unknown values, evidence and safety flags survive parsing", () => {
  const payload = { requirement: null, budget_min: null, budget_max: null, currency: null,
    timeline: null, decision_maker: null, company: null, location: null, name: null, email: null,
    phone: null, confidence: 0.6, evidence: ["Please stop"], missing: ["timeline"], sensitive: false,
    adversarial: false, opt_out: true, human_assistance: true }
  assert.deepEqual(Qualification.parse(payload), payload)
  assert.equal(Qualification.safeParse({ ...payload, confidence: 2 }).success, false)
  assert.equal(Lead.shape.classification.safeParse("Unknown").success, false)
  assert.equal(Lead.shape.classification.safeParse(null).success, true)
  assert.equal(Confidence.shape.value.safeParse(-1).success, false)
  assert.equal(Score.shape.total.safeParse(101).success, false)
})

test("reply requires a conversation and rejects supplied scores", () => {
  const sample = { source: "website", event_id: "evt", message: "Hello", timestamp: "2026-12-01T12:00:00Z" }
  assert.equal(ReplyPayload.safeParse(sample).success, false)
  assert.equal(ReplyPayload.safeParse({ ...sample, conversation_id: "a", score: 100 }).success, false)
})

test("logout clears the session's read and mutation caches", () => {
  const client = new QueryClient()
  client.setQueryData(["scope", "leads"], ["synthetic"])
  client.getMutationCache().build(client, { mutationKey: ["reply"] })
  clearSession(client)
  assert.equal(client.getQueryCache().getAll().length, 0)
  assert.equal(client.getMutationCache().getAll().length, 0)
})
