# LeadFlow AI acceptance plan

Phases 1–3 are implemented. Hosted migrations through capture_events are applied. Phases 4–10 are planned. Each phase requires tests or documented manual verification, an updated [traceability matrix](docs/requirements_traceability.md) and an [AI usage entry](docs/ai_usage.md) for any assistance.

| Phase | Exit criteria |
| --- | --- |
| 1 · Foundation | Independent Git root, safe example configuration and ignore rules. Install locked packages on Python 3.12 and 3.13. Verify metadata, liveness, docs, OpenAPI, configuration precedence and redacted startup errors. Five tests pass on both interpreters. |
| 2 · CRM (verified locally) | Apply Supabase PostgreSQL migrations to a disposable database. Round-trip all required fields and history. Reject illegal transitions. Exercise concurrent identity, event and action uniqueness and transaction rollback. |
| 3 · Capture (verified) | Normalize both simulated payloads. Reject malformed input. Match shared contact across channels, flag conflicts and replay event IDs without extra records. Check suppression and immediate review before qualification. |
| 4 · Qualification | Validate both versioned Gemini prompts against a shared schema. Test missing fields, repair, timeout, reply merge and conservative no-reply behavior with a controlled clock. Guard clarification sends. |
| 5 · Scoring | Run LangGraph paths with deterministic weights. Verify thresholds on both sides, reasons, evidence, confidence and human overrides. Review the one-page rubric against boundary cases. |
| 6 · Actions | Demonstrate a multi-turn simulated Meet booking, personalized Warm message and Cold parking. Verify template facts, cap, opt-out, replay and handover before any delivery. |
| 7 · Reliability | Inject all four failure classes, observe bounded retries and safe fallback, restart and replay queued work without duplicate delivery. Inspect masked audit records. Run injection and sensitive-case regressions across channels. |
| 8 · Optional dashboard | Show lead timeline, evidence, handovers, error queue and simulated delivery labels in Streamlit. Reconcile displayed records with synthetic fixtures. |
| 9 · Evaluation | Validate all seven dataset minimums. Run two variants on identical isolated inputs. Recompute all metrics from case-level JSON and compare with the report. Account for Hot misses, latency, costs and fixes. |
| 10 · Review and demo | Rehearse clean installation and walkthrough. Check every deliverable and duration against the matrix. Inspect Git history and files for private data. Obtain approval before publishing or submitting links. |

Phase 3 verification on 2026-12-16 passed 48 credential-free and 16 PostgreSQL cases on both supported Python versions. Repeated PowerShell requests against local Uvicorn returned one conversation history per lead. A hosted transactional smoke test verified capture, reply, replay and rollback. Supabase security advisors reported no findings. External channel integration, LLM extraction, requalification and scoring remain out of scope.

Phase 2 verification on 2026-12-16 used PostgreSQL 19.0 on loopback. Both Python 3.12.16 and 3.13.5 passed 20 credential-free and 14 PostgreSQL cases with warnings treated as errors. The CLI advisors returned no findings locally. Local configuration supports .env.local overrides. Hosted backend access, TLS, RLS, writes, deduplication and rollback were verified on 2026-12-16. See [setup and replay](docs/supabase.md).

Safety and reliability checks ship alongside each affected feature. Phase 7 verifies the integrated behavior. No external service is required for Phase 1.

Manual outage check completed against a stopped local server. One write queued, one replay succeeded after restart, and a duplicate submission returned the original result with one activity. No pending or blocked entries remained.
