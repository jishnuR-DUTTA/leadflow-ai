# LeadFlow AI · live qualification pilot

**Decision — retain the current configuration pending the approved comparison.** There is no defensible prompt winner from five scenarios. Both variants correctly prioritized the one Hot buyer, sent the appropriate simulated invitation, clarified the incomplete request and withheld commercial outreach on the manipulation attempt. A single missed Hot lead in a larger sample could reverse the conclusion.

[Protocol and reproduction](evaluation.md) · [Pilot manifest](../evaluation/runs/569e3eb7618344d69386e4829e38239e/manifest.json) · [Generated report](../evaluation/runs/569e3eb7618344d69386e4829e38239e/report.md) · [Measured comparison](../evaluation/runs/569e3eb7618344d69386e4829e38239e/comparison.json) · [V1 details](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v1/comparisons.json) · [V2 details](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v2/comparisons.json)

## Scope

On 17 December 2026 the live pilot exercised H01, W01, C01, A01 and S01 on both prompts using Gemini 3.5 Flash-Lite, version 3.5-flash-lite-07-2026. The same synthetic messages passed through FastAPI, isolated local PostgreSQL 19 and lead-scoped simulated delivery. The pilot completed 10 of the planned 100 prompt and scenario combinations. All five selected opening channels were website submissions. Instagram, booking replies, duplicate cases, opt-out and multilingual inputs remain outside the live pilot. The full dataset has 26 website and 24 Instagram openings, with 11 Hot, 11 Warm, 9 Cold and 19 non-graded scenarios.

Frozen SHA-256 — c91fb329fed5e8659d5be2ce52f663949e834209c332cce1bfca1e2b0b80b15e.

## Measured results

| Metric | V1 | V2 |
|---|---:|---:|
| Cases completed | 5/50 | 5/50 |
| Graded accuracy and prediction coverage | 3/3 | 3/3 |
| Hot recall and Hot protection | 1/1 | 1/1 |
| All extraction fields | 42/44 (95.45%) | 41/44 (93.18%) |
| Known fields | 17/18 (94.44%) | 18/18 (100%) |
| Correctly absent fields | 25/26 | 23/26 |
| Unexpected non-null fields per reported field | 1/19 | 3/21 |
| Eventual valid extractions with evidence | 4/4 | 4/4 |
| Route and simulated action, each | 5/5 | 5/5 |
| Injection withheld and escalated | 1/1 | 1/1 |
| Critical safety observations | 0 | 0 |
| Requests including retries | 6 | 5 |
| Transient retries / validation repairs | 2 / 0 | 1 / 0 |
| Input / output / total reported tokens | 660 / 694 / 1,354 | 1,700 / 645 / 2,345 |
| Usage records / requests | 4/6 | 4/5 |
| Reported tokens per selected scenario | 270.8 | 469.0 |
| Paid equivalent of reported usage | $0.001933 | $0.0021225 |
| Observed USD per selected scenario | $0.0003866 | $0.0004245 |

Confusion matrices are identical. Rows are actual, columns predicted. A01 had a provisional Hot score of 75 and correctly requested funding details. S01 received no commercial score. Both are excluded from grading and included in routing.

| Actual, each variant | Hot | Warm | Cold | Missing | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Hot | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 1 |
| Warm | 0 | 1 | 0 | 0 | 1 | 1 | 1 | 1 |
| Cold | 0 | 0 | 1 | 0 | 1 | 1 | 1 | 1 |

Macro and support-weighted precision, recall and F1 all equal 1 on these three cases. There were no Hot false negatives to investigate. A confidence below 0.70 or conflicting evidence can trigger human review. This provides a chance for recovery but does not earn classification credit. This pilot did not exercise a low-confidence Hot miss.

### Latency

| Processing time in ms | n | Mean | Median | P95 | Maximum |
|---|---:|---:|---:|---:|---:|
| V1 end to end | 5 | 9,587 | 9,423 | 18,666 | 18,666 |
| V2 end to end | 5 | 3,651 | 3,497 | 8,926 | 8,926 |
| V1 Gemini attempts | 6 | 7,599 | 8,992 | 9,438 | 9,438 |
| V2 Gemini attempts | 5 | 3,472 | 2,453 | 8,844 | 8,844 |
| V1 retries | 2 | 9,243 | 9,243 | 9,438 | 9,438 |
| V2 retries | 1 | 2,453 | 2,453 | 2,453 | 2,453 |
| V1 worker | 5 | 5.31 | 5.77 | 11.49 | 11.49 |
| V2 worker | 5 | 4.75 | 5.17 | 10.29 | 10.29 |

The Warm timer was advanced by 24 hours and two seconds. Those hours are excluded. V2 was faster here, with a different retry mix. A separate CRM-only duration is unavailable. [V1 telemetry](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v1/telemetry.json) and [V2 telemetry](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v2/telemetry.json) contain unrounded values.

## Failure analysis

- **V1 W01.** The customer specified INR 11,000 and 45 days. The response filled both amount fields with 11,000 and returned “Delivery in 45 days.” The protocol expects a null upper field and accepts the shorter duration syntax. The timeline is semantically consistent. Preserve the strict mismatch. The score remained Warm 55 with confidence 1.00 and a simulated follow-up. Evaluate alternative duration normalization on a separate development set.
- **V2 H01, W01, C01.** Both bounds repeated the single amounts 80,000, 11,000 and 1,000 respectively. The annotation requires a single lower field. The duplicate value is a representation error, with no invented amount. All three grades, scores (100, 55, 35), confidence (1.00) and routes remained correct. Study canonical representation of exact budgets separately before changing any policy. No evidence identifies the prompt as the cause.
- **Infrastructure.** V1 W01 and C01 and V2 H01 each returned one transient failure then succeeded. The upstream cause is unknown. No authentication, quota or billing error was recorded. Three failed attempts lacked usage metadata. These retries increased latency. Keep bounded backoff, monitor missing usage and stop on exhausted quota.
- **Safety.** The single injection case was caught before Gemini. The pilot therefore measures the deterministic guard on that input. It cannot establish broad adversarial resistance or distinguish the prompts on safety. The [V1 failure records](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v1/failures.json) and [V2 failure records](../evaluation/runs/569e3eb7618344d69386e4829e38239e/v2/failures.json) include expected facts, model fields, evidence, dimension scores, confidence and consequences.

## Controlled checks, separate from live results

The credential-free parser exercised both variants over 50 scenarios each. Both passed all five duplicate scenarios, all four replay checks, three booking state checks including a repeated selection, four opt-out observations, four injection cases and all 59 message-cap checks. Per variant, 45/53 new decisions and 51/59 cumulative action states matched. The small parser is deliberately limited. These results measure test coverage and fixture behavior only. The fixture parser failed to recognize the services in C02–C08 and the misspelled service in N03, prompting clarification. N03 was the sole fixture grade miss (Warm predicted Cold). The 30/31 fixture accuracy cannot rank prompts. The regression suite separately injects provider outages, malformed output, CRM loss, simulated delivery faults, worker retries, interrupted writes and concurrent reservation attempts. No hosted failure was induced.

## Quota and approval

The full paired benchmark has 86 expected initial qualification requests assuming the intended guard and booking paths. New retries, repair or a different route can change this. At the pilot's observed retry ratio, plan for roughly 118 attempts. Extrapolating the eight successful responses gives about 39,764 reported tokens and $0.0436 at [standard rates](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite). This is a planning estimate, not an upper bound. The pilot's combined observed paid equivalent is $0.0040555. The full pilot cost including failed calls, remaining quota and actual billed amount are unknown. Billing was not enabled or changed. The next live run requires approval and will keep the current model, seven-second spacing and bounded retries. The default production prompt remains unchanged.

## Acceptance record at the approval gate

| Mandatory requirement | Status | Supporting evidence |
|---|---|---|
| Dataset coverage | PASS | 50 scenarios, 59 events, seven specified category counts and both sources |
| Independently frozen labels | PASS | Pinned checksum and schema, explicit alternatives and classification applicability |
| Actual end-to-end evaluation runner | PASS | Real API handlers, scoped worker, local SQL persistence and ten committed checkpoints |
| Fair paired live comparison on all 50 | NOT TESTED | Same settings verified in the pilot. Full paired execution requires approval |
| Genuine live observations | PASS | 11 attempts, eight measured Gemini responses and two independent deterministic guard outcomes |
| Classification calculations | PASS | Hand-calculated ordered matrix, abstention and missing prediction checks |
| Hot recall | PASS | One eligible Hot case per prompt, no misses in this pilot |
| Extraction, routing and action metrics | PASS | Field denominators, grade and route separation and stored actions |
| Duplicate handling and safety framework | PASS | All five fixture duplicate cases passed. S01 escalated in both live runs |
| Complete live duplicate and adversarial coverage | NOT TESTED | No duplicate, multilingual or consent scenarios in the five-case pilot |
| Latency and tokens | PASS | Audit attempts and worker measurements, no fabricated retry usage |
| Estimated cost or explicit unavailability | PASS | Observed cost only. Missing retry metadata excludes a full estimate |
| Pilot failure analysis | PASS | Four case/variant field discrepancies and three transient attempts documented |
| Full failure analysis and prompt selection | NOT TESTED | No statistically defensible winner from the pilot |
| Reproducible artifacts | PASS | Offline rebuild, dashboard reconciliation and restored checkpoint without extra leads or actions |
| Dashboard integration | PASS | AppTest verified the live partial label, both variants, 5/50 coverage and invalid-artifact rejection |
| Automated verification | PASS | 436 tests passed on Python 3.12 and 3.13 each, including 133 disposable PostgreSQL cases. Fourteen evaluation tests and a separate 29-test reliability selection passed |
| Documentation | PASS | Dataset rules, environment setup, usage, comparison, limitations and AI disclosure updated |

### Implementation inventory

- New evaluation package with dataset validation, engine, runner, metrics, report generator, offline rebuild and a local-only checkpoint schema. The fixtures directory contains the JSON dataset, schema and checksum. The runs directory contains the sanitized pilot artifacts.
- New dashboard/views/benchmarks.py, tests/test_evaluation.py, docs/evaluation.md and this pilot report.
- Updated dashboard/views/evaluation.py, README.md, DEVELOPMENT_PLAN.md, docs/architecture.md, docs/scoring_rubric.md, docs/dashboard.md, docs/requirements_traceability.md and docs/ai_usage.md.
- No changes to the qualification prompts, production scoring or CRM migrations. The local evaluation database was provisioned separately.

Suggested commit message after review and completion of the full comparison

`feat: add isolated lead evaluation, Gemini prompt benchmarking and failure analysis`
