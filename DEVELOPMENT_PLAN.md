# LeadFlow AI acceptance plan

Phases 1–9 are implemented. Hosted migrations through actions are applied. The approved paired live evaluation and Phase 9 review are complete. Phase 10 documentation is prepared. Recording, release and submission await candidate review. Each phase requires tests or documented manual verification, an updated [traceability matrix](docs/requirements_traceability.md) and an [AI usage entry](docs/ai_usage.md) for any assistance.

| Phase | Exit criteria |
| --- | --- |
| 1 · Foundation | Independent Git root, safe example configuration and ignore rules. Install locked packages on Python 3.12 and 3.13. Verify metadata, liveness, docs, OpenAPI, configuration precedence and redacted startup errors. Six service and settings tests pass on both interpreters. |
| 2 · CRM (verified locally) | Apply Supabase PostgreSQL migrations to a disposable database. Round-trip all required fields and history. Reject illegal transitions. Exercise concurrent identity, event and action uniqueness and transaction rollback. |
| 3 · Capture (verified) | Normalize both simulated payloads. Reject malformed input. Match shared contact across channels, flag conflicts and replay event IDs without extra records. Check suppression and immediate review before qualification. |
| 4 · Qualification (verified) | Validate both versioned Gemini prompts against a shared schema. Test missing fields, repair, timeout, reply merge and conservative no-reply behavior with a controlled clock. Guard clarification sends. |
| 5 · Scoring (verified) | Run LangGraph paths with deterministic weights. Verify thresholds on both sides, reasons, evidence, confidence and human overrides. Review the one-page rubric against boundary cases. |
| 6 · Actions | Demonstrate a multi-turn simulated Meet booking, personalized Warm message and Cold parking. Verify template facts, cap, opt-out, replay and handover before any delivery. |
| 7 · Reliability | Inject all four failure classes, observe bounded retries and safe fallback, restart and replay queued work without duplicate delivery. Inspect masked audit records. Run injection and sensitive-case regressions across channels. |
| 8 · Optional dashboard | Show lead timeline, evidence, handovers, error queue and simulated delivery labels in Streamlit. Reconcile displayed records with synthetic fixtures. |
| 9 · Evaluation | Validate all seven dataset minimums. Run two variants on identical isolated inputs. Recompute all metrics from case-level JSON and compare with the report. Account for Hot misses, latency, costs and fixes. |
| 10 · Review and demo | Rehearse clean installation and walkthrough. Check every deliverable and duration against the matrix. Inspect Git history and files for private data. Obtain approval before publishing or submitting links. |

## Phase 10 review · 2026-12-18

- Reconcile the original brief against [implementation evidence](docs/compliance.md), saved metrics and versioned files. Preserve frozen inputs and previous regression results.
- Check a clean locked installation, documentation links, diagrams, print lengths and repository hygiene. Review the [demo](docs/demo.md) and [interview](docs/interview.md).
- Release requires candidate approval, a timed recording and accessible links. Confirm the invitation deadline and complete the [submission checklist](docs/submission.md).

### Verification evidence

- A clean archive of c0dc250 installed from requirements-dev.lock. pip check, application imports, process health, Swagger, OpenAPI scopes and fresh local queue and API key loading passed. External project provisioning was outside this check.
- In that archive, `python -m pytest -q -m "not postgres" --ignore=tests/test_evaluation.py --ignore=tests/test_evaluation_diagnostics.py --tb=no` passed 289 tests with 133 deselected. The 18 evaluation tests were excluded. The full prior result below remains historical.
- Read-only comparison of the full summary confirmed the seven requested measures. Both prompt hashes, the policy, schema and dataset matched config.json. No benchmark or Gemini requests were repeated.
- Rendered eight architecture diagrams and the README diagram offline. Inspected the rubric, two-page PRD and half-page reflection as rendered PDFs. Checked local links, ignored settings, Git index, reachable history and working files. Pattern checks cannot guarantee absence of every kind of sensitive information.

## Phase 9 acceptance · 2026-12-17

- Completed the frozen 50-case dataset, scoped local database and worker, both fixture runs, offline reaggregation, dashboard integration and [live pilot](docs/phase9_pilot.md).
- [Full live comparison](docs/phase9_results.md) completed after approval. Both prompts ran on all 50 cases. All Hot misses, safety results, usage gaps and representation checks are documented. The application default is unchanged.
- The final review retained V2 and recorded the limitations of the comparison. The proposed [adaptive hybrid qualification](docs/phase9_results.md#future-work--adaptive-hybrid-qualification) remains unimplemented.

## Phase 8 acceptance · 2026-12-17

- Confirm server-side scoped authentication, page isolation, bounded timeouts, safe errors, read cache invalidation and paginated totals. Verify all eight pages with AppTest and inspect browser captures.
- Trace synthetic submissions through persisted scores, replies, booking, handover, replay and opt-out. Require explicit confirmation for sensitive controls. Exercise eligible recovery on an isolated server.
- Require an honest empty evaluation view and reject malformed artifacts. Run prior regressions and dashboard tests on Python 3.12 and 3.13 with disposable PostgreSQL. See [dashboard evidence](docs/dashboard.md#acceptance-evidence).

## Phase 7 acceptance · 2026-12-17

- Verify scope enforcement on every protected route, JSON and streaming limits, distinct request budgets, normalized multilingual injection cases and a legitimate control.
- Exercise model, database, booking and delivery failures. Require durable reconciliation, a bounded replay path, no repeated simulation and suppression across concurrent operations.
- Check RLS, grants, logs, ignored credentials and repository history. Verify the event, model and action trace with one limited hosted workflow. See [results](docs/phase7.md) and [operator procedures](docs/security.md).

## Phase 6 acceptance · 2026-12-17

- Verify one simulated reservation under concurrent selection, replay, ambiguous input, cancellation and rescheduling. Never issue real links.
- Verify personalized Warm scheduling, Cold parking and reopening, clarification expiry and re-scoring. Require persisted receipts and conversation history.
- Verify authenticated handover, explicit release and re-consent, rolling limits and opt-out at execution. Exercise rollback, bounded retries, restart and concurrent claims.
- Run the complete regression suite on both supported interpreters and compare synthetic live Gemini decisions with hosted records. See [results and limitations](docs/phase6.md#verification) and [coverage](docs/requirements_traceability.md).

## Phase 5 acceptance retest · 2026-12-17

The five original audit findings are covered by 59 additional regression cases. Both supported interpreters passed all 261 cases, including 83 local PostgreSQL cases. The [retest record](docs/phase5.md#acceptance-retest) distinguishes live Gemini, hosted persistence and isolated replay. The [traceability table](docs/requirements_traceability.md#phase-5-acceptance-corrections) links each fix to tests. This retest preceded Phase 6.

## Initial Phase 5 acceptance record for 2026-12-17

- 202 tests passed per interpreter on Python 3.12 and 3.13, including 125 existing cases. The credential-free subset passed 136 tests. A disposable PostgreSQL database covered 66 cases.
- [Scoring](docs/scoring_rubric.md) covers bounds, all six dimensions and thresholds. [LangGraph](docs/architecture.md) covers replay, concurrency, clarification, expiry, failure recovery, safety and routing. Existing private JSON fields hold decision history. No migration was needed.
- [Hosted verification](docs/phase5.md) confirmed all five synthetic routes. Four valid Gemini extractions and one preflight block were persisted. The [Phase 9 comparison](docs/phase9_results.md) now covers both prompts.

## Phase 4 acceptance record for 2026-12-16

- All 125 automated cases passed under Python 3.12 and 3.13, including the previous 64 tests. Gemini responses were mocked for repeatability.
- Both prompt versions passed independent live synthetic checks using the official SDK. V1 recovered from a transient error. V2 combined two messages and cleared the questions. Supabase retained three validated events on two leads.
- The [qualification guide](docs/qualification.md) records evidence, measured attempt metrics, environment settings, replay limitations and the Swagger procedure. The 24-hour cutoff is evaluated on read. Delivery, scoring and LangGraph remain pending.

## Phase 3 acceptance record for 2026-12-16

| Check | Result |
| --- | --- |
| Regression suite | 6 service tests, 28 persistence and lifecycle tests, and 30 capture tests passed on each of Python 3.12.16 and 3.13.5. Warnings were treated as errors. |
| Access controls | The hosted check rejected missing, invalid and swapped keys. The webhook key could neither read CRM records nor post an operator reply. |
| Capture and replay | The hosted test matched Instagram and website submissions by normalized email. Replaying both submissions and the reply preserved one lead and three activities. Rollback was verified. |
| Migration history | All three hosted migration versions and names matched the tracked SQL files. |
| Configuration | Git ignores both local environment files. Only the placeholder template is tracked. |

The hosted run used a local FastAPI test client and the live PostgreSQL backend. The two sources remain simulators. Qualification, requalification and scoring are pending.

Phase 2 verification on 2026-12-16 used PostgreSQL 19.0 on loopback. Both Python 3.12.16 and 3.13.5 passed 20 credential-free and 14 PostgreSQL cases with warnings treated as errors. The CLI advisors returned no findings locally. Local configuration supports .env.local overrides. Hosted backend access, TLS, RLS, writes, deduplication and rollback were verified on 2026-12-16. See [setup and replay](docs/supabase.md).

Safety and reliability checks ship alongside each affected feature. Phase 7 verifies the integrated behavior. No external service is required for Phase 1.

Manual outage check completed against a stopped local server. One write queued, one replay succeeded after restart, and a duplicate submission returned the original result with one activity. No pending or blocked entries remained.
