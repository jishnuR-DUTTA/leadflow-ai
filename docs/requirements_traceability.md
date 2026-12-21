# LeadFlow AI feature and test map

Phases 1–9 cover the implementation and evaluation. Phases 2 and 3 passed hosted transactional checks with verified rollback. See the [portfolio case study](portfolio.md) for design decisions and the [verification matrix](compliance.md) for evidence and limitations. Module paths are relative to the repository root. Test filenames without a directory belong under tests/.

## Workspace visual refresh

The [design guide](../frontend/README.md#visual-system-and-packages) describes the responsive shell, local artwork and score scale. See frontend/src/components/shell.tsx, lead.tsx, overview.tsx and preview.tsx. Check the three score bands against app/scoring_v1.json and retain the benchmark regression in frontend/tests/workspace.test.mjs.

## Phase 11H–11I final review

[Acceptance checklist](../frontend/PARITY.md) covers page parity, security and verification boundaries. The persistent local launcher in `frontend/scripts/local.py` is covered by `frontend/tests/test_local.py`. The [root guide](../README.md#final-frontend-and-security-checks) records repeatable test commands.

## Phase 11C–11G operator experience

| Requirement | Implementation in frontend/src | Verification |
|---|---|---|
| Session gates, API allowlist, failures and conflict receipts | server/backend.ts, components/workspace.tsx | tests/integration.test.mjs and tests/contracts.test.mjs in frontend |
| Cohort metrics, masking, CRM evidence and simulator | components/overview.tsx, crm.tsx, lead.tsx, simulator.tsx | frontend/tests/workspace.test.mjs and [browser checks](../frontend/PARITY.md) |
| Reply and booking commands, review, holds and recovery | components/threads.tsx, operations.tsx, shared.tsx | Disposable FastAPI exercises in the checklist and eligibility unit tests |
| Verified comparisons and charts | server/benchmarks.ts, components/evaluation.tsx, preview.tsx | Stored pilot and full projections, full chart regression in workspace.test.mjs |

## Phase 11B secure frontend

| Requirement | Implementation | Evidence |
|---|---|---|
| Operator login, CSRF, rate limits, expiry and logout | frontend/src/server/, frontend/src/app/api/auth/ | [Integration tests](../frontend/tests/integration.test.mjs), [login](../frontend/screenshots/login.png) |
| Protected pages and scoped adapter | frontend/src/app/(workspace)/, frontend/src/app/api/backend/ | Direct navigation, allowlist, credential isolation, timeout and no mutation retry tests |
| Runtime contracts, typed queries and cache clearing | frontend/src/lib/, frontend/src/components/workspace.tsx | [Contract and cache tests](../frontend/tests/contracts.test.mjs), [schema generator](../frontend/scripts/contracts.py) |
| Live read-only verification | frontend/scripts/verify.py | CRM pages, synthetic detail and activity history, [FastAPI status](../frontend/screenshots/authenticated.png) |

## Phase 11A frontend foundation

| Requirement | Implementation | Evidence |
|---|---|---|
| Isolated Next.js project and all Streamlit destinations | frontend/src/app/, frontend/src/lib/routes.ts | [Route map](../frontend/README.md), 11 initial HTTP checks superseded by authenticated route tests |
| Dark design system and responsive shell | frontend/src/components/, frontend/src/app/globals.css | [Desktop](../frontend/screenshots/overview.png), [mobile](../frontend/screenshots/mobile.png), [menu](../frontend/screenshots/menu.png) |
| No protected data or fabricated business metrics | frontend/src/lib/preview.ts | [Saved results](phase9_results.md), no off-origin requests during browser checks |
| Preserve Streamlit and plan authenticated access | [Authentication boundaries](../frontend/README.md#authentication-and-session-boundaries) | Python services unchanged. Private access added separately in Phase 11B |

## Phase 9 evaluation coverage

The [full results](phase9_results.md) include the approved 100 case executions, provider incident records, offline diagnostic replays in evaluation/diagnostics.py, the interactive report in evaluation/review.py and independent reconciliation in evaluation/verify.py. See tests/test_evaluation_diagnostics.py for replay and disclosure checks.

| Brief | Implementation | Evidence and status |
| --- | --- | --- |
| 1–4 · Dataset, truth, isolation | evaluation/dataset.py, fixtures/synthetic, local.sql, engine.py | Frozen v1.0, 50 scenarios, separate local PostgreSQL database. test_dataset and test_isolation |
| 5–6, 14 · Runner and fairness | evaluation/run.py, engine.py and unchanged prompts | Prompt hashes, alternating order, scoped worker, transaction checkpoints, mock resumption and five live cases each. Full run complete |
| 7–11 · Quality and safety | evaluation/metrics.py | test_denominators, test_normalization, test_real_pipeline_with_fixture_provider and Phase 7 failure tests. All five duplicate cases verified live per prompt |
| 12–13 · Latency and costs | evaluation/metrics.py and run.py | test_measurements, usage availability and dated official rates |
| 15–18 · Artifacts and comparison | evaluation/report.py, rebuild.py, dashboard/views/benchmarks.py | test_benchmark_dashboard and [pilot analysis](phase9_pilot.md). V2 recommended with reliability caveat |
| 19–22 · Verification and reporting | tests/test_evaluation.py, [protocol](evaluation.md) | Regression checks and pilot complete. Full live benchmark and final review complete |

## Phase 8 dashboard coverage

| Brief | Implementation | Evidence |
| --- | --- | --- |
| 1–4, 13. Local configuration, protected session and HTTP transport | dashboard/main.py, auth.py, config.py, client.py, ui.py, .streamlit/config.toml | tests/test_dashboard.py covers loopback restrictions, HTTP failures, redaction, cache and lock |
| 5, 7. Overview, lead search, filters and evidence | dashboard/formatting.py, dashboard/views/overview.py and leads.py | test_metrics, test_workspace_and_recovery and browser inspection |
| 6, 8–9. Synthetic enquiries, replies and simulated consultations | dashboard/scenarios.py, dashboard/views/simulator.py, conversations.py and bookings.py | test_drafts, test_explicit_replay, test_reporting and [live demonstration](dashboard.md#acceptance-evidence) |
| 10–11. Human controls, monitoring and recovery | dashboard/views/operations.py | AppTest confirmation, scoped live assignment and resolution, disposable recovery |
| 12. Future artifact validation | dashboard/views/evaluation.py | test_artifacts and empty-state AppTest |
| 14. Minimal protected read projections | app/dashboard_api.py, app/api.py, app/security.py | test_reporting and test_every_route_scope |
| 15–18. Tests, demonstration and instructions | tests/test_dashboard.py, [operator guide](dashboard.md) | Full regression, browser and hosted checks |

## Verified Phase 7 coverage

| Brief | Implementation | Verification |
| --- | --- | --- |
| 1–2. Baseline, injection and evidence | app/security.py, app/capture.py, app/qualification.py, app/schemas.py | test_security.py injection, inventory, field and unsupported budget cases |
| 3–4. Scope and resource controls | app/api.py, app/security.py, app/config.py, app/gemini.py | test_every_route_scope, test_rate_scope, test_ingress, test_invalid, test_guidance_and_budget |
| 5–6. Private storage and PII | app/crm.py, app/security.py, supabase/migrations/ | test_postgres.py, test_sensitive_data and [hosted checks](phase7.md) |
| 7–9. Recovery and delivery | app/gemini.py, app/workflow.py, app/worker.py, app/actions.py | test_failure_history, test_atomic_recovery, test_actions.py |
| 10–11. Races and safety | app/handover.py, app/actions.py, app/worker.py | test_pending_race, test_parallel_webhook_and_replies, test_duplicate_booking_and_workers, test_queued_optout_pauses_delivery |
| 12. Encrypted recovery operations | app/error_queue.py, app/action_api.py | test_authenticated_recovery, test_queue_bound, test_reconciliation_requires_same_committed_input |
| 13–15. Audit joins, tests and evaluation inputs | app/qualification_store.py, app/workflow.py, app/worker.py | test_security.py, tests/live_phase7.py and prompt selection tests |
| 16–18. Documentation and acceptance | [Architecture](architecture.md), [runbook](security.md) | [Verification report](phase7.md) |

## Verified Phase 6 coverage

The [operator guide](phase6.md) distinguishes hosted extraction and storage from simulations. The following named tests belong to tests/test_actions.py.

| Requirement | Implementation | Evidence |
| --- | --- | --- |
| 1–3, 11. Typed routing, approved templates and simulated conversation receipts | app/workflow.py, app/actions.py, app/templates.py, app/delivery.py | test_booking, test_warm_schedule, test_terminal_failure |
| 4–5. Slot validation, booking lifecycle and atomic reservations | app/booking.py, app/actions.py, supabase/migrations/20261217061939_actions.sql | test_ambiguous, test_unavailable, test_reschedule, test_booking_expires, test_invalid_transition, test_concurrent_workers_and_reservations |
| 6–7. Scheduled Warm and conservative Cold | app/actions.py, app/worker.py | test_replied_warm_hot, test_warm_to_cold_reply, test_cold_no_consent, test_cold_then_initiated_enquiry |
| 8. Clarification, requalification and expiry | app/qualification.py, app/qualification_store.py, app/worker.py | test_clarify_then_reply, test_clarification_expiry |
| 9–10. Handover, cap, explicit release and consent | app/handover.py, app/status.py, app/worker.py | test_takeover_release, test_review_then_explicit_release, test_verified_reconsent, test_confirmation_over_limit, test_cross_channel_suppression |
| 12–13. Durable outbox, recovery and private persistence | app/crm.py, app/worker.py, app/persistence.py | test_retry_restart, test_rollback_after_receipt, test_timeout_unknown_delivery, tests/live_phase6.py |
| 14. Authenticated action, booking and review controls | app/api.py, app/action_api.py | test_crm_operations, tests/live_phase6.py |
| 15–18. Regression, hosted smoke, docs and acceptance | tests/live_phase6.py, docs/architecture.md, docs/phase6_migration.md | [Run evidence](phase6.md#verification), [acceptance criteria](../DEVELOPMENT_PLAN.md) |

## Verified Phase 5 coverage

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Six dimensions, thresholds, stable grades and evidence | app/scoring.py, app/scoring_v1.json, app/decisions.py, [rubric](scoring_rubric.md) | test_scoring.py checks 0, 39, 40, 74, 75, 100, unsupported needs, currency and ambiguity |
| Confidence, safety precedence, mixed flags and human handover | app/workflow.py, app/capture.py, app/qualification.py | test_workflow.py covers test_low_confidence_hot, test_guards, test_combined_flags_after_scoring and test_conflicting_authority |
| Typed graph, private CRM updates and masked audit | app/workflow.py, app/qualification_store.py, app/persistence.py, app/crm.py | test_routes, test_failure, test_recovery and test_racing_reply in test_workflow.py |
| Two questions, deadline and re-scoring | app/schemas.py, app/workflow.py | test_clarify_and_rescore, test_exhaustion, test_api_reply |
| Protected API, cross-channel replay and manual checks | app/api.py, app/domain.py, [Swagger](phase5.md) | test_api_cross_channel_conflict, test_api_reply, tests/live_phase5.py |

### Phase 5 acceptance corrections

| Audit case | Implementation | Regression evidence in tests/test_phase5_acceptance.py |
| --- | --- | --- |
| P1 email and mailing-list opt-outs | app/capture.py, app/qualification.py | test_p1_block_before_sdk, test_p1_late_opt_out_still_honored, test_p1_standalone_preflight |
| P2 vague requests | app/scoring.py | test_p2_vague |
| P3 negation, omitted context and no purchase intent | app/workflow.py, app/scoring.py | test_p3_negation, test_p3_evidence_cannot_drop_negation, test_p3_negation_omitted_from_approval_quote, test_p3_no_purchase_holds_hot |
| P4 exact and lower-bound amounts | app/schemas.py, app/scoring.py | test_p4_single_amount_vs_lower_bound, test_p4_same_budget_across_channels, test_lower_bound_survives_numeric_reply |
| P5 late facts and ordering | app/crm.py, app/qualification_store.py | test_p5_reverse_order_preserves_newer_fields, test_p5_late_extraction_preserves_later_reply, test_late_form_does_not_override_newer_extraction |

## Verified Phase 4 coverage

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Official SDK, configurable model, two prompt versions | app/gemini.py, app/config.py, prompts/v1.txt, prompts/v2.txt | test_sdk_contract_and_api, test_complete_and_duplicate, [live trials](qualification.md) |
| Strict shared schema and evidence checks | app/schemas.py, prompts/qualification.schema.json | test_schema, test_language_and_ambiguity, test_unsupported_output_after_repair |
| Retry, repair and review | app/qualification.py, app/qualification_store.py | test_repair, test_classification, test_failure_preserves_lead, test_backoff |
| Preserve supplied data and merge replies with a deadline | app/qualification.py, app/domain.py | test_preserve_supplied_facts, test_clarification_across_turns |
| Prevent unsafe automation | app/capture.py, app/qualification.py | test_preflight, test_model_flags_suppress, test_reject_flagged_facts |
| Persist snapshots, attempts and event leases | [qualification migration](../supabase/migrations/20261216170624_qualification.sql), app/qualification_store.py | test_parallel_replay, test_delayed_completion_does_not_reverse_reply, test_lease_crash_and_recovery |

All named Phase 4 cases are in tests/test_qualification.py. The larger comparison dataset and final scoring evaluation are pending.

## Verified Phase 3 coverage

| Requirement | Existing implementation | Verification |
| --- | --- | --- |
| Two sources and normalized supplied facts | app/capture.py, app/domain.py, examples/ | test_capture.py validates both channels, timestamps, contact formats, malformed data and size bounds |
| Restricted reads, pagination, reply and simulator permissions | app/api.py, app/config.py | test_auth_and_pagination, test_storage_error_is_redacted |
| Claim, conflict, consent and immediate review | app/crm.py, app/capture.py | test_review_and_optout, test_malformed_and_sensitive_payloads |
| Persist original messages and link replies without duplicate leads | supabase/migrations/*_capture_events.sql, app/crm.py | test_capture_and_reply on both repositories, test_conversation_isolation, test_concurrent_replies |
| Durable failure handling and runnable examples | app/error_queue.py, docs/capture.md | test_outage_recovery and local HTTP walkthrough |

### Phase 3 release evidence

| Requirement | Evidence from 2026-12-16 |
| --- | --- |
| Webhook and CRM access separation | Hosted FastAPI client checks returned 401 for absent, invalid and cross-scope credentials. Correct keys authorized all six routes. |
| Cross-channel identity | The two source receipts returned the same lead ID for case variants of the same email. The lead retained both sources. |
| Stable replays | Both webhook retries and the reply retry returned 200 with replay set to true. Activity history remained at three entries. |
| Test isolation | After rollback, a separate transaction found neither the synthetic lead nor any of the three claimed events. |
| Migration tracking | Supabase history matched [CRM](../supabase/migrations/20261216154715_crm.sql), [backend access](../supabase/migrations/20261216154724_backend_access.sql) and [capture](../supabase/migrations/20261216160403_capture_events.sql) by version and name. |

## Verified Phase 2 coverage

| Requirement | Existing implementation | Existing tests or check |
| --- | --- | --- |
| Nine tables, nullable facts, source history, scores and owner | supabase/migrations/*_crm.sql, app/domain.py, app/crm.py | test_crm.py record round trip, test_postgres.py constraints |
| Private backend role, scoped privileges, RLS, TLS | supabase/migrations/*_backend_access.sql, app/config.py, app/crm.py | test_postgres.py privileges, test_queue.py TLS, app.persistence verify |
| Normalization and conservative cross-channel matching | app/identity.py, app/crm.py | test_identity.py, test_crm.py conflict and name cases |
| Atomic event claim, outbox reservation and rollback | app/crm.py | test_postgres.py races, test_crm.py replay and rollback |
| Lifecycle, opt-out, activity history and sensitive handover flags | app/status.py, app/crm.py | test_status.py, test_crm.py, test_postgres.py concurrent opt-out |
| Encrypted local fallback and replay after ambiguous commit | app/error_queue.py, app/persistence.py | test_queue.py with fake outage and real PostgreSQL replay |
| Credential-free repository and real DB suite | tests/sqlite_repo.py, tests/conftest.py | pytest markers and docs/supabase.md |

P2 stores supplied scores and reserves actions. P3 adds basic English phrase checks for sensitive messages and opt-outs. P6 uses simulated meetings and delivery with a separately started worker. Broader guardrail evaluation and contact verification remain future work. The server error queue has schema only. The local outage queue is functional.

## End-to-end coverage

| Requirement | Phase | Implementation or artifact | Verification |
| --- | --- | --- | --- |
| Local setup, typed responses, liveness and configuration | P1 complete | app/main.py, app/config.py, .env.example, requirements-dev.lock | test_service.py covers local overrides, metadata, docs, health, method rejection, OpenAPI, settings and redaction |
| Independent repository, environment credentials and no secrets | P1, P10 | .gitignore, .env.example, app/config.py | Check Git root, ignored paths, template values, staged diff and reachable history for credentials before publishing |
| Instagram and website simulation with one normalized schema | P3 | app/capture.py, app/domain.py | test_capture.py validates both channels and rejects missing identifiers |
| Structured LLM extraction of need, budget, timeline, decision-maker, company, location and contact | P4 | app/qualification.py, app/schemas.py, prompts/v1.txt | test_qualification.py compares typed fields to labelled fixtures and preserves unknowns |
| Missing critical fields, one or two questions, replies and conservative timeout | P4–5 | app/qualification.py, app/schemas.py, app/scoring.py | test_clarification_across_turns checks the deadline, replies and question limit |
| CRM ID, source, contact, extracted fields, score, reason, confidence, signals, status, owner, timestamps and history | P2, P5 | supabase/migrations/, app/crm.py | test_crm.py saves, reloads and compares complete records and history |
| Code-enforced lifecycle including opt-out | P2, P5 | app/status.py, app/workflow.py | test_status.py exercises permitted and forbidden transitions |
| Same person across channels | P2–3 | app/identity.py, app/crm.py | test_identity.py checks shared email or phone, conflicts and concurrent inserts |
| Replayed webhook creates no duplicate record or follow-up | P2–3, P6 | app/capture.py, app/crm.py, app/actions.py | test_capture.py, test_postgres.py and test_actions.py repeat an event concurrently and after restart |
| Hot, Warm or Cold with reason, confidence and supporting signals | P5 | app/scoring.py, docs/scoring_rubric.md | test_scoring.py checks every boundary and missing evidence |
| Low confidence overrides automated routing | P5 | app/workflow.py | test_workflow.py checks review routing and suppression |
| Hot consultation conversation on simulated Google Meet | P6 | app/booking.py | test_actions.py checks proposed slot, reply and confirmed simulation |
| Personalized Warm follow-up and Cold nurture or parking | P6 | app/actions.py, app/templates.py | test_actions.py checks personalization and no outbound action for parked leads |
| LLM timeout and malformed output repair, bounded retries and fallback | P4, P7 | app/qualification.py, app/gemini.py, app/error_queue.py | test_qualification.py covers timeout, repair and review. test_security.py adds provider guidance, jitter and exhaustion. |
| CRM and delivery failure retries, fallback and durable queue | P2, P6–7 | app/crm.py, app/worker.py, app/error_queue.py | test_actions.py and test_queue.py simulate outage, restart and safe replay |
| Per-lead message limit and immediate opt-out suppression | P3–4, P6–7 | app/handover.py, app/worker.py | test_actions.py covers pending sends, retries, cap boundary and opt-out on another channel |
| Audit input, model output, decision, action, model and prompt version | P2, P4–7 | app/qualification_store.py, app/workflow.py, app/worker.py | tests/live_phase7.py verifies correlated masked records for success and failure |
| Prompt injection cannot affect score or authorize action | P4–7 | prompts/, app/workflow.py, app/scoring.py | test_workflow.py blocks attempted overrides before scoring |
| No invented facts, prices, commitments or availability | P4, P6 | app/templates.py, app/booking.py | test_actions.py checks deterministic copy and injection handling |
| Minimize personal data, mask logs and use synthetic data only | P1–10 | app/schemas.py, app/security.py, app/crm.py | test_security.py scans logs and error paths for fixture identifiers, manual fixture review |
| Immediate human routing for complaints, legal threats, abuse and human requests | P3, P5–7 | app/capture.py, app/workflow.py | test_workflow.py exercises all four triggers before model calls, including simultaneous opt-out |
| At least 30 labelled synthetic cases with 5 Hot, 5 Warm, 5 Cold, 5 ambiguous, 3 duplicate/replay, 4 adversarial/sensitive and 3 noisy minimum | P9 | evaluation/fixtures/synthetic/leads.json | tests/test_evaluation.py checks labels, minima and linked event sequences |
| Repeatable end-to-end evaluation with JSON and readable report | P9 | evaluation/run.py, evaluation/runs/<id>/summary.json, docs/evaluation.md | test_evaluation.py verifies isolation, case IDs and reproducible aggregation |
| Overall accuracy, three-class confusion matrix, precision and recall per class, Hot recall protection | P9 | evaluation/metrics.py, docs/evaluation.md | tests/test_evaluation.py uses a hand-calculated matrix and reviews Hot false negatives |
| Extraction accuracy, routing correctness, duplicate handling, latency and cost per lead | P9 | evaluation/metrics.py, evaluation/run.py | tests/test_evaluation.py checks field denominators, replay counts, timing and usage-based cost |
| Compare two prompts or models on identical data, justify selection, analyze failures and changes | P4, P9 | prompts/v1.txt, prompts/v2.txt, docs/evaluation.md | test_evaluation.py checks identical case sets and variant IDs, manual comparison table and error review |
| README with setup, architecture, stack justification and defended assumptions | P1 existing, P10 | README.md | Repeat installation from clean checkout and compare defaults to code |
| Workflow diagram with agents, sources, CRM, scoring, actions, handover and failures | P1 design, P10 | docs/architecture.md | Render Mermaid and walk each branch against integration tests |
| Versioned prompt pack, schemas and design notes | P4, P9 | prompts/v1.txt, prompts/v2.txt, prompts/README.md | test_qualification.py validates the shared schema and prompt versions |
| One-page business rubric with signals and weights | P5 | docs/scoring_rubric.md | Compare examples with test_scoring.py and check page count |
| 1–2 page PRD with users, automation and handover boundaries, success metrics and risks | P10 | docs/prd.md | Manual coverage and length review |
| Synthetic walkthrough covering Hot, Warm, Cold and adversarial cases | P10 | docs/demo.md | Check the script against the saved dashboard evidence |
| Half-page reflection on limitations, latency, cost and next steps | P10 | docs/reflection.md | Cross-check claims against evaluation JSON |
| AI disclosure, development history and technical walkthrough | P1–10 | docs/ai_usage.md, Git history, docs/interview.md | Review log, inspect commits and rehearse design explanations |
| Portfolio case study | P10 | docs/portfolio.md | Check design claims against the implementation and saved results |

The Streamlit dashboard is implemented. Real social integrations, external tracing and feedback loops remain future work.
