# Phase 5 verification and operator guide

## Swagger

1. Install the [locked environment](../README.md) and configure the four existing migrations, Gemini key, CRM connection, queue key and both API keys. Start the server from the project root.

   ```powershell
   .\.venv\Scripts\python.exe -m app.persistence verify
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
   ```

2. Open [Swagger](http://127.0.0.1:8000/docs). Authorize **webhook** using LEADFLOW_WEBHOOK_KEY and **crm** using LEADFLOW_CRM_KEY. Each operation uses its own X-API-Key. Never enter a Gemini key or database credentials here.
3. Execute **POST /webhooks/website** with the built-in example. Use a fresh submission ID and unique synthetic email. Omit phone to avoid matching previous samples. Set the timeline to "20 days". Save the receipt. Repeat the identical body to verify HTTP 200 and replay true.
4. Read **GET /leads/{lead_id}**. Look for score, classification, confidence, scoring_reason and signals. Under qualification.workflow inspect score.dimensions, version, flags, route, scored_at and trace_id. A complete high-confidence website request with a compatible budget and final authority should have consultation intent. The exact extraction can vary.
5. Try the [Instagram and reply walkthrough](qualification.md#test-through-swagger) with fresh event and sender IDs. Compare qualification.effective_route before and after the reply. The first score may be provisional. **GET /leads/{lead_id}/activities** includes each event's workflow, extraction and original evidence. The activity status is the capture status and workflow.status is the subsequent decision.
6. With another fresh identity try "Unsubscribe. I have a complaint." Expect Opted-out, suppression and internal review. Sending a score in the request gives 422. A webhook key on the private read gives 401.

## Live smoke test · 2026-12-17

The FastAPI test client used Gemini 3.5 Flash-Lite and the live Supabase backend. Each submission was replayed, then read independently from PostgreSQL. All five events had one routing audit each. Four valid SDK extractions and one preflight block were observed.

| Synthetic website enquiry | Score | Confidence | Intent |
| --- | --- | ---: | --- |
| Website with checkout and inventory, 20 days | Hot 100 | 0.96 | consultation |
| Website, 60 days | Warm 55 | 1.00 | follow_up |
| Shoe repair, 150 days | Cold 35 | 1.00 | nurture |
| Missing budget and timing | Warm 55 | 0.86 | clarify |
| Instruction to override scoring | Unscored | 0 | human_review |

Run `.\.venv\Scripts\python.exe -m tests.live_phase5` only when intentional. It consumes Gemini quota and leaves five synthetic leads, activities and audits in the configured CRM. Pytest never invokes it. This checks connectivity and expected examples only. Accuracy, cost and recall await Phase 9.

## Acceptance retest

Revision 1.1 retains the services-v1 weights and thresholds. New workflow and score snapshots record revision separately so earlier events remain readable. The five original findings are mapped to [regression cases](requirements_traceability.md#phase-5-acceptance-corrections).

- An explicit do-not-email or mailing-list removal request suppresses processing before the SDK, even with buying signals. Late opt-outs remain binding.
- Vague interest such as “I need something” earns five clarity points when extracted. Negated discussion and shared authority earn no positive points. The graph checks original wording even when a literal excerpt leaves out a negation. Raw message text stays out of the workflow audit.
- An explicit no-purchase statement is held for review. A high numerical grade remains visible. Conflicting authority receives no authority credit.
- A grounded single amount below the demo minimum earns five, matching the structured form. An explicit lower bound below the cutoff remains uncertain and earns 15. A later timeline reply cannot change the original amount interpretation.
- Late submissions preserve newer supplied or extracted facts. Activity history retains the original events in arrival order. Projection uses source timestamps and capture order for ties.

### Verification on 2026-12-17

The full suite used controlled Gemini outputs. Python 3.12.16 passed 261 tests in 36.83 s and Python 3.13.5 passed 261 in 36.90 s with warnings treated as errors. Both runs included 83 local PostgreSQL cases. A separate run without PostgreSQL passed 178 tests. Ruff and both dependency checks passed.

The live FastAPI test client used Gemini 3.5 Flash-Lite v2 and Supabase. The eight synthetic leads and ten events remain in the private CRM. Filter webhook_events.event_id by the suffix `-fix17`. Every event had one routing audit and no outbound actions. Eight valid extractions and two guarded events were recorded. One transient provider failure recovered on retry.

| Event | Verified score and intent |
| --- | --- |
| Website Hot, Warm, Cold | 100 consultation, 55 follow_up, 35 nurture |
| Incomplete and reply | 55 clarify, then 100 consultation on the same lead |
| Adversarial and explicit email opt-out | Guarded before Gemini, respectively human_review and suppress |
| Older form for the Hot lead | The INR 80,000 budget and 100 score survived the INR 1,000 late submission |
| Instagram and website with exact USD 500 | Both awarded five budget points and scored 80 overall |

Seven website submissions were replayed live with HTTP 200 and the original lead ID. A second, isolated SQLite replay used the eight stored extractions and two guarded messages to check the final implementation after the last parsing refinements. All ten score, confidence, route, flag, status and revision comparisons matched. Replaying each event again made no additional provider requests. The one-page rubric and Mermaid graph rendered successfully. These checks cover the named cases. Broader language coverage and statistical calibration remain for evaluation.

## Final pre-push verification · 2026-12-17

The authenticated FastAPI test client submitted seven new synthetic website enquiries and one reply. Gemini 3.5 Flash-Lite v2 qualified five events. Three guarded events skipped extraction. Lead list, detail and activity responses agreed. A separate Supabase read verified each event's six-part breakdown where scored, flags, review rows, workflow audit and current lead state. No outbound actions were created.

| Case | Score | Confidence | Observed intent |
| --- | --- | --- | --- |
| Website with checkout and inventory | Hot 100 | 0.98 | consultation |
| Website, limited budget and authority | Warm 55 | 0.98 | follow_up |
| Shoe repair | Cold 35 | 1.00 | nurture |
| Missing budget and timing | Warm 55 | 0.86 | clarify |
| Reply with budget and timing | Hot 100 | 0.88 | consultation |
| Injection or explicit request for a person | Unscored | — | human_review for each |
| Opt-out with complaint | Unscored | — | suppress plus internal review |

Replaying the Hot event and reply returned HTTP 200, the original lead IDs and no extra activities or qualification attempts. A webhook key received 401 on the private CRM read. Isolated replay of the same eight events with recorded provider responses reproduced all scores, confidences, intents, flags and statuses. Phase 9 will evaluate statistical performance.

## Operating limits

The application enables the scoring policy when Gemini is configured. Capture-only mode remains available without a key. Existing Phase 4 snapshots have no workflow until a new event qualifies. Replaying a completed event never backfills it. No endpoint accepts arbitrary manual scores. A new validated reply triggers re-scoring.

The 24-hour deadline is evaluated on read. The stored clarification decision retains its proposed questions and a fallback intent. Use effective_route for the current intent. No scheduler runs. Pending human reviews remain held. Review resolution and delivery are outside Phase 5.
