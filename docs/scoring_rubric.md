# Lead scoring · services-v1 revision 1.1

The [versioned policy](../app/scoring_v1.json) prioritizes clear, funded work for a demo technology services team. Gemini extracts grounded facts. Python applies the same weights to the same facts every time. Code owns routing so a message cannot choose its own grade or authorize a send.

| Signal | Points and evidence |
| --- | --- |
| Requirement · 25 | 25 scoped deliverable with a feature or purpose, 15 identifiable need, 5 vague interest, 0 absent |
| Budget · 25 | 25 compatible lower bound, 15 amount with uncertain compatibility, 10 affirmative discussion offer, 5 explicit shortfall or insufficient ceiling, 0 unknown or no purchasing intent |
| Timing · 20 | 20 within 30 days, 15 for 31–90 days, 5 beyond 90, 0 unknown or unparsed. A week counts as 7 days and a month as 30. |
| Authority · 15 | 15 approver, 10 affirmed shared or influencing, 5 explicitly lacks authority, 0 unknown |
| Fit · 10 | 10 configured match such as website, CRM or automation, 5 related term such as software, 0 unsupported or absent |
| Contact · 5 | 5 validated email or phone, or Instagram reply channel. Otherwise 0. Reachability does not imply consent. |

**Demo assumptions.** Use INR 50,000 or USD 1,000 solely as internal readiness cutoffs. These are illustrative, never quotes or company pricing. A single quoted amount is exact unless qualified as a bound or estimate. No currency conversion. Unknown currency, a crossing range or a ceiling without a compatible floor earns at most 15. English keywords and relative durations can miss multilingual needs or calendar dates.

| Grade | Example in table order | Normal intent |
| --- | --- | --- |
| Hot · 75–100 | Website with checkout, INR 80,000, 20 days, approver, email. 25 + 25 + 20 + 15 + 10 + 5 = **100** | Consultation |
| Warm · 40–74 | Website, INR 10,000 ceiling, 60 days, non-approver, email. 15 + 5 + 15 + 5 + 10 + 5 = **55** | Personal follow-up |
| Cold · 0–39 | Shoe repair, INR 1,000 ceiling, 150 days, non-approver, email. 15 + 5 + 5 + 5 + 0 + 5 = **35** | Park |

**Confidence.** Combine 40% extraction confidence, 20% known fraction of need, budget, currency, timing and authority, 25% evidence quality and 15% valid schema. Evidence starts at 1 with grounded excerpts, otherwise 0. Subtract 0.2 each for uncertain budget and unparsed supplied timing, floored at zero. Subtract 0.35 once for contradictions and floor the result at zero. Failed qualification gets zero. This heuristic is uncalibrated.

**Priority.** Opt-out suppresses all delivery, including during an internal review. Sensitive content, human requests, injection, failure, explicit no-purchase intent, conflicts or confidence below 0.70 require review. Otherwise ask up to two distinct questions for missing facts. Retain provisional scores and use the conservative grade when questions run out or when the worker processes the 24-hour deadline. Preserve missing fields. Keep high scores visible during review and re-score replies to protect potential Hot leads. [Phase 9](phase9_results.md) measures recall with simulated actions only.
