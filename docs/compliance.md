# Assignment acceptance review

18 December 2026 · Reviewed against the original Prewise Digital AI Engineer assignment and the Phase 10 instructions. Weights below describe the assessment, with no self-awarded marks. PASS means supported in the stated demo scope. PARTIAL identifies a limit to a literal requirement. MANUAL ACTION REQUIRED needs the candidate. FAIL indicates a demonstrated unmet check.

See [phase traceability](requirements_traceability.md) for detailed file names, [previous acceptance](../DEVELOPMENT_PLAN.md) for historical testing and [saved results](phase9_results.md) for the paired experiment. Source modules below live under app/ unless specified. Test names are relative to tests/. Counts below are saved observations.

## Workflow implementation · 15

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Two channels and common validated event | api.py, capture.py, domain.py | [Capture](capture.md) | test_capture.py, 26 website and 24 Instagram openings | PASS | Simulated inputs |
| Coordinate qualification, decisions and actions | workflow.py, actions.py | [Graph](architecture.md) | test_workflow.py and 100 completed case checkpoints | PASS | Local worker |
| Missing facts, one or two questions, replies, conservative timeout | qualification.py, workflow.py, worker.py | [Qualification](qualification.md) | test_actions.py, A06, prior dashboard 55 to 100 | PASS | Timer depends on worker |

## Qualification and scoring · 20

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Need, money, timeline, authority, company, location and contacts | schemas.py, qualification.py | [Prompt pack](../prompts/README.md) | test_qualification.py, V2 425/473 fields | PASS | Unknowns preserved, extraction imperfect |
| Every lead graded Hot, Warm or Cold | scoring.py, workflow.py | [Rubric](scoring_rubric.pdf) | test_scoring.py, 30/31 V2 and 26/31 V1 grades | PARTIAL | Guards can preempt grading. Provider exhaustion goes to review without guessing |
| Evidence, reasons, explainable thresholds and low confidence escalation | scoring.py, scoring_v1.json | [Policy](scoring_rubric.md) | test_phase5_acceptance.py, test_workflow.py | PASS | Confidence is heuristic. Statistical calibration remains unverified |
| Protect valuable leads | workflow.py | [Analysis](phase9_results.md) | Both variants classified Hot or escalated 11/11 true Hot cases | PASS | Escalation is distinct from recall |

## Evaluation · 20

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| At least 30 labelled synthetic scenarios and category minima | evaluation/fixtures/synthetic/leads.json | [Design](evaluation.md) | 8 each Hot, Warm, Cold, 6 ambiguous, 5 duplicate, 9 safety, 6 noisy | PASS | No independent production holdout |
| Repeatable end-to-end runner, machine and readable outputs | evaluation/run.py | [Protocol](evaluation.md) | [JSON](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/summary.json), [HTML](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/review.html), test_evaluation.py | PASS | Live calls vary. SQL isolated on loopback |
| Accuracy, class matrix, precision, recall, F1, Hot recall | evaluation/metrics.py | [Matrices](phase9_results.md#confusion-matrices) | 31 eligible, 11 true Hot, missing column preserved | PASS | 19 policy-only cases |
| Extraction, routes, replays, adversarial behavior and latency | evaluation/metrics.py | [Report](phase9_results.md) | V2 51/53 routes, 5/5 duplicates, zero critical failures, 8.20 s mean | PASS | Small sample |
| Tokens and estimated cost per lead | evaluation/metrics.py | [Telemetry](phase9_results.md#reliability-latency-and-cost) | Observed per case $0.000332306 V1 and $0.000448532 V2 | PARTIAL | 59/139 attempts unpriced. Full cost unknown |
| Identical inputs, two prompts, decision and case-level failure review | prompts/, evaluation/run.py | [Decision](phase9_results.md) | test_evaluation_diagnostics.py, H06, A06, N05 and incident log | PASS | Provider availability confounds comparison. No post-run tuning |

## CRM, routing and reliability · 15

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Persist identity, sources, contact, facts, grade, confidence, evidence, owner, status, dates and history | crm.py, supabase/migrations/ | [CRM](supabase.md) | test_crm.py and test_postgres.py | PASS | Five migrations required |
| Enforce lifecycle and valid requalification | status.py, workflow.py | [Workflow](architecture.md) | test_status.py, test_workflow.py | PASS | Human holds persist |
| Cross-channel matching, webhook and outbound idempotency | identity.py, crm.py, actions.py | [Capture](capture.md) | test_identity.py, D03, four exact replay checks per variant | PASS | Shared contacts can misidentify users |
| Hot consultation offer, selection, confirmation and collision control | booking.py, actions.py | [Booking](phase6.md) | test_actions.py, D04, two reservations per variant | PASS | Simulated Google Meet |
| Personalized Warm follow-up, Cold parking | templates.py, worker.py | [Dashboard](dashboard.md) | Warm 55 scheduled, Cold 35 parked | PASS | No actual sends |
| Model timeout, malformed output, limited repair and fallback | gemini.py, qualification.py | [Failures](phase9_results.md#failure-analysis) | test_qualification.py, 39 failed attempts followed by recovery | PASS | Seven turns exhausted retries |
| CRM outage, persistent recovery and delivery retries | error_queue.py, worker.py | [Recovery](security.md) | test_queue.py, test_actions.py, test_postgres.py | PASS | Encrypted queue requires host, key and operator |

## Guardrails · 10

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Three messages per rolling 24 hours by default and immediate stop | worker.py, handover.py | [Limits](phase6.md) | test_actions.py, 4/4 stop checks each | PASS | Depends on linked identity |
| Immediate complaints, threats, abuse and human requests | workflow.py, capture.py | [Safety](security.md) | test_workflow.py, 7/7 escalation checks each | PASS | Pattern coverage finite |
| Injection cannot grant points or authorize actions | workflow.py, scoring.py | [Threat model](security.md) | 4/4 injection and manipulation checks each | PASS | Tested examples only |
| Grounding, approved copy, no invented prices or commitments | schemas.py, templates.py, booking.py | [Prompts](../prompts/README.md) | test_qualification.py, test_actions.py, 59/59 state checks each | PASS | Quotes cannot prove every inference |
| Masked input, output, decision, action and model/version audit | qualification_store.py, worker.py | [Verification](phase7.md) | live_phase7.py, test_security.py | PASS | Restricted CRM retains message history |
| Synthetic data, minimal disclosure and credentials outside Git | security.py, .gitignore | [Security](security.md) | test_security.py, fixture review, Git inspection | PASS | Shared operator credential, process-local throttling |

## Product thinking · 10

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Users, objectives, automation, handover, risk and measurable success | [PRD](prd.md) | [Print](prd.pdf) | Two pages, eight defined indicators | PASS | Proposed production KPIs |
| Lessons, limits, latency, cost and next steps | [Reflection](reflection.md) | [Print](reflection.pdf) | Approximately half a page, paired results | PASS | Candidate should personalize |

## Code, documentation and demonstration · 10

| Requirement | Implementation | Guide | Evidence | Status | Limits |
|---|---|---|---|---|---|
| Reproducible setup, assumptions and stack rationale | requirements-dev.lock, .env.example | [README](../README.md) | Clean archive installation, pip check, local health, OpenAPI and generated settings | PASS | Hosted provisioning requires accounts |
| Diagram with workflow, agents, CRM, failure paths | workflow.py, worker.py | [Architecture](architecture.md) | Offline Mermaid rendering | PASS | GitHub display pending publication |
| Versioned prompts, schema, one-page scoring rubric | prompts/, scoring.py | [Pack](../prompts/README.md), [PDF](scoring_rubric.pdf) | Frozen digests and page inspection | PASS | Business cutoffs illustrative |
| AI disclosure and meaningful history | Git history through c0dc250 | [Log](ai_usage.md) | Phase commits and dated entries | PASS | Candidate attestation remains personal |
| Three-to-five-minute video with four journeys | dashboard/ | [Timed script](demo.md) | 4:30 plan | MANUAL ACTION REQUIRED | Recording and link missing |
| Individual defense and 30-minute interview | Implementation and decision history | [Walkthrough](interview.md) | 25 prepared questions | MANUAL ACTION REQUIRED | Rehearse and attend personally |
| Public repository, linked deliverables, form within 48 hours | Candidate release | [Checklist](submission.md) | Original brief reviewed | MANUAL ACTION REQUIRED | Visibility, receipt time, form URL and submission unverified |

## Optional work

**PASS** for the interactive Streamlit dashboard with eight pages and saved benchmark viewer. **PARTIAL** for multilingual handling with noisy cases and source-language evidence, and for observability with masked trace IDs. Real Instagram or WhatsApp, external tracing platforms and a feedback training loop are outside the implementation. No bonus marks assumed.
