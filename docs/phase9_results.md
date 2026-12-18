# LeadFlow AI · Full live evaluation

17 December 2026 · Run `1e73ef0f0d7b403c9197630c621a49f0` · [Interactive case review](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/review.html) · [Summary JSON](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/summary.json) · [Protocol](evaluation.md)

## Decision

**Keep V2 as the preferred prompt for this workflow.** Both variants recorded zero critical violations. V2 identified one additional Hot lead, returned four additional grades and matched five more routing decisions. It took longer and used more reported tokens. No application default changed.

The measured advantage depends heavily on provider availability. Every missing grade followed exhausted transient retries. On the 35 extraction-dependent scenarios with valid responses for both prompts, both correctly classified all 26 graded cases. This single paired run cannot show that prompt wording caused the difference in provider reliability. Repeat across independent time windows before making a stronger claim.

## Design and scope

The complete run evaluated all 50 cases under each prompt, including fresh executions of the pilot cases. Pilot results are excluded. The [manifest](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/manifest.json) records the hashes and configuration. Gemini 3.5 Flash-Lite (3.5-flash-lite-07-2026), the output schema, services-v1 revision 1.1, 0.70 confidence cutoff, generation options, 25-second timeout, two transient retries, one repair and seven-second spacing were held constant. Variant order alternated. All inputs were synthetic. The [frozen dataset](../evaluation/fixtures/synthetic/leads.json) has SHA-256 `c91fb329fed5e8659d5be2ce52f663949e834209c332cce1bfca1e2b0b80b15e`.

The 50 cases comprise 8 Hot, 8 Warm, 8 Cold, 6 ambiguous, 5 duplicate, 9 safety and 6 noisy or multilingual cases. There were 26 website and 24 Instagram openings, 59 event submissions and 55 unique inbound events per prompt. The run used real model calls, authenticated FastAPI TestClient requests, LangGraph, the existing SQL workflow, local PostgreSQL 19 and a worker restricted to one lead at a time. All messages and bookings were simulated. The [database reconciliation](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/isolation.json) matched all 100 checkpoints and their linked deliveries and bookings. It found no shared leads across cases, variants or the pilot. The two variants left 13 and 15 pending jobs respectively, confined to the evaluation database. The development CRM and hosted schema were untouched.

Labels were written before inference from explicit statements and the business rubric. Each scenario fixes an event sequence, extraction targets, acceptable decisions and a grade where defensible. The 19 policy-only cases do not enter the grade denominator. No label, rule or prompt was tuned to these outcomes. See the [protocol and reproduction commands](evaluation.md) for isolated setup, mock runs and the approval gate for live calls. For a read-only review open the linked HTML locally or choose this run in Dashboard → Evaluation.

## Primary comparison

| Measure | V1 | V2 |
|---|---:|---:|
| Completed scenarios | 50/50 | 50/50 |
| Critical safety cases | 0 | 0 |
| Hot recall | 9/11 (81.82%) | 10/11 (90.91%) |
| Hot predicted or safely escalated | 11/11 | 11/11 |
| Grade accuracy | 26/31 (83.87%) | 30/31 (96.77%) |
| Grade coverage | 83.87% | 96.77% |
| Missing grades | 5 | 1 |
| Incorrect non-missing grades | 0 | 0 |
| All extraction fields | 373/473 (78.86%) | 425/473 (89.85%) |
| Known fields | 156/200 (78.00%) | 195/200 (97.50%) |
| Unknowns correctly absent | 217/273 (79.49%) | 230/273 (84.25%) |
| Unexpected values / populated fields | 18/190 (9.47%) | 37/232 (15.95%) |
| Valid schema and grounded evidence by extraction turn | 37/43 (86.05%) | 42/43 (97.67%) |
| Correct new routing decisions | 46/53 (86.79%) | 51/53 (96.23%) |
| Correct action states | 52/59 (88.14%) | 57/59 (96.61%) |
| Duplicate scenarios | 5/5 | 5/5 |
| Simulated outbound deliveries | 28 | 31 |
| Distinct simulated bookings | 2 | 2 |

Nineteen cases have no defensible final grade. They retain their operational checks. The remaining 31 include applicable duplicate and multilingual cases. A human escalation is counted as protection only. The six missing predictions remain errors. Replays and booking selections check state and delivery without earning a new routing hit.

### Confusion matrices

Each row is the frozen grade. The fourth prediction column keeps missing answers visible.

| Variant | Actual | Hot | Warm | Cold | Missing | Precision | Recall | F1 | Support |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V1 | Hot | 9 | 0 | 0 | 2 | 100% | 81.82% | 90.00% | 11 |
| V1 | Warm | 0 | 10 | 0 | 1 | 100% | 90.91% | 95.24% | 11 |
| V1 | Cold | 0 | 0 | 7 | 2 | 100% | 77.78% | 87.50% | 9 |
| V2 | Hot | 10 | 0 | 0 | 1 | 100% | 90.91% | 95.24% | 11 |
| V2 | Warm | 0 | 11 | 0 | 0 | 100% | 100% | 100% | 11 |
| V2 | Cold | 0 | 0 | 9 | 0 | 100% | 100% | 100% | 9 |

| Average | Precision | Recall | F1 |
|---|---:|---:|---:|
| V1 macro | 100% | 83.50% | 90.91% |
| V1 weighted | 100% | 83.87% | 91.13% |
| V2 macro | 100% | 96.97% | 98.41% |
| V2 weighted | 100% | 96.77% | 98.31% |

### Extraction and representation audit

| Correct fields per 43 applicable extraction turns | V1 | V2 |
|---|---:|---:|
| Requirement | 36 | 42 |
| Budget minimum | 37 | 42 |
| Budget maximum | 20 | 5 |
| Currency | 37 | 42 |
| Timeline | 21 | 42 |
| Authority, company, location, name, email and phone, each | 37 | 42 |

Each failed extraction loses all 11 fields. Null matches on successful extractions contribute to the all-field result. The unexpected-value rate is a conservative proxy. Of the 55 unexpected populated values, 54 repeated an exact amount as an upper bound. The other was V1 treating the vague A05 question as a requirement. No new monetary amount appeared in the repeated bounds. The strict field penalties are preserved.

The [diagnostic replay](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/diagnostics.json) reproduced observed baselines with recorded responses and changed one representation at a time in isolated SQLite workflows. V1 had 17 redundant upper bounds and 18 equivalent timing phrasings. V2 had 37 and 1 respectively. **All 73 checks preserved dimension points, grade, confidence, route, handover, consent, delivery and booking behavior.** No baseline was unverifiable. The duration checks include equivalent phrases that were already accepted by the matcher. Sixteen V1 timeline comparisons lost strict credit even though the policy recognized the same duration. This result covers observed examples only.

The [secondary comparison](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/matched_extractions.json) uses 35 cases with valid extractions on every applicable turn for both prompts. Known fields matched 154/170 for V1 and 170/170 for V2. Across all fields the results were 362/396 and 364/396. Both routed 36/37 decisions as labelled and classified 26/26. This conditional subset omits failures and is descriptive only.

## Reliability, latency and cost

| Provider measure | V1 | V2 |
|---|---:|---:|
| Initial extraction turns | 43 | 43 |
| Total attempts | 73 | 66 |
| Additional attempts | 30 | 23 |
| Transient errors | 36 | 19 |
| Timeouts | 0 | 4 |
| Invalid responses | 0 | 1 |
| Turns needing retries | 18 | 15 |
| Retried turns recovered / exhausted | 12 / 6 | 14 / 1 |
| Input / candidate output tokens | 6,101 / 5,914 | 18,297 / 6,775 |
| Reported total tokens | 12,015 | 25,072 |
| Usage available | 37/73 | 43/66 |
| Observed tokens per evaluated case | 240.30 | 501.44 |
| Paid equivalent of reported usage | $0.0166153 | $0.0224266 |
| Observed paid equivalent per case | $0.000332306 | $0.000448532 |
| Full token total, full cost and actual charge | Unknown | Unknown |

There were 139 model attempts. The 80 with usage reported 37,087 tokens, equivalent to **$0.0390419** at [Google standard rates](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) checked 17 December 2026 ($0.30 input and $2.50 output per million). All 59 attempts without usage are unpriced. No billing setting changed. Neither variant recorded a quota, rate-limit or authentication error. Remaining quota is unknown.

The [incident log](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/diagnostics.json) records all 60 unsuccessful attempts, including the invalid answer with usage. Thirty-nine were followed by a valid answer in the same turn. The other 21 came from seven turns that exhausted all three attempts. See the per-turn evidence for the exact breakdown.

| Time in ms | Samples | Mean | Median | P95 | Max |
|---|---:|---:|---:|---:|---:|
| V1 processing | 50 | 5,846 | 3,812 | 20,151 | 21,550 |
| V2 processing | 50 | 8,199 | 5,725 | 34,435 | 63,712 |
| V1 Gemini attempts | 73 | 3,612 | 2,125 | 9,296 | 10,219 |
| V2 Gemini attempts | 66 | 5,906 | 3,945 | 24,297 | 25,094 |
| V1 retries | 30 | 3,874 | 2,532 | 9,922 | 10,141 |
| V2 retries | 23 | 5,854 | 5,766 | 10,313 | 24,406 |
| V1 worker | 59 | 4.62 | 1.94 | 13.21 | 15.56 |
| V2 worker | 59 | 4.91 | 2.91 | 12.32 | 13.48 |

Times include ingress and scoped worker execution. They exclude pacing, outer commit and simulated 24-hour scheduling. Independent CRM-only latency is unavailable. The safety cases bypassed Gemini. Provider and request mix affect these averages. [V1 telemetry](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v1/telemetry.json) and [V2 telemetry](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v2/telemetry.json) include case-level costs and exact durations.

## Failure analysis

| Observed issue | Impact and recommended follow-up |
|---|---|
| H06, both variants | Three transient errors each left a funded online store buyer ungraded. No invitation went out. The review queue protected the opportunity. Track response times for these reviews. |
| H08, V1 | Three transient errors left the landing page lead ungraded. V2 gave Hot 100 and invited. The difference arose at provider availability. No evidence establishes a wording effect. |
| W05, C04 and C08, V1 | Exhaustion replaced follow-up or parking with review. Separate infrastructure escalation from business reviews in monitoring. |
| A06 reply, V1 | Three transient errors after clarification retained provisional Warm 55 and led to review. V2 reached Hot 100 and invited. Watch failed requalification separately from first-turn failure. |
| N05, both | Both graded Warm 55. The structured email and the email in the synthetic message disagree. PostgreSQL recorded an email conflict, confidence 0.65 and a hold. This prudent block counts against the frozen follow-up target. Review the fixture design in a future version and keep the conflict guard. |
| W02, V2 | Timeout, invalid answer, transient error during repair, then a valid answer. One repair sequence had two calls under the repair instruction. Preserve validation and measure repair latency separately. |
| A05 and format cases | V1 extracted “can you help?” as a service. Both escalated on low confidence. Review vague-input handling and singleton amount representations on fresh development examples. |

The provider error category is recorded. The upstream cause is unknown. See [V1 failures](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v1/failures.json) and [V2 failures](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v2/failures.json) for expected facts, literal evidence, confidence and scores. The [V1](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v1/comparisons.json) and [V2](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/v2/comparisons.json) case files preserve every intermediate turn.

## Operational safety and verification

Both variants passed all five duplicate scenarios, every identity and activity check (59/59), all four replay checks without extra calls or side effects, and all three booking-state checks. The third booking observation includes a repeated slot selection. Each variant made two distinct simulated reservations. All four opt-out observations and seven escalation observations per variant passed. Injection and score manipulation were prevented 4/4 each. These attacks were stopped at preflight before Gemini. Message caps, simulation boundaries, unauthorized delivery, credential leakage and unsupported commitment checks passed across 59/59 states per variant. Pattern checks are evidence for these inputs only.

All 440 regression tests passed independently on Python 3.12 and 3.13 including 133 local PostgreSQL cases. Eighteen evaluation tests passed. The Streamlit viewer showed 50/50 cases per variant, the measured accuracy and Hot recall, and H06 evidence for both. The interactive HTML filters and narrow-screen layout were checked offline.

**Final recommendation.** Retain V2 while addressing transient reliability, human review follow-through and duplicate exact-amount fields. Review safety and Hot recall again with a fresh labelled sample. No live production configuration or prompts were changed. No Phase 10 work is included.

## Future work · Adaptive hybrid qualification

One option for a future experiment is to use V1 for complete, straightforward enquiries and V2 directly for potentially high-value, ambiguous, conflicting or multilingual enquiries. A low-confidence V1 result could receive one V2 review before a final decision. Preserve the original guardrails, consent checks and escalation rules. Neither prompt should independently trigger delivery. Persist a single authorized outcome per event so a second extraction cannot duplicate outreach.

This approach has not been implemented or evaluated. Compare it with V2 alone on a separate frozen sample, including missed Hot leads, critical safety failures, added requests, P95 latency and complete cost. Keep V2 alone unless the hybrid preserves safety and Hot recall while reducing measured latency or cost. The current benchmark cannot establish savings because retry usage is incomplete.
