# Gemini qualification and verification

With qualification and actions enabled, eligible events can queue simulated messages. See the [Phase 6 worker guide](phase6.md) for processing and suppression.

## Configuration

Use the independent project root. Install requirements-dev.lock and apply the [five database migrations](supabase.md) on a new environment. The configured development project already has them. Settings load .env, then .env.local, then process variables. Keep secrets out of Git and restart after changing them.

| Variable | Default | Effect |
| --- | --- | --- |
| GEMINI_API_KEY | Empty | Enables the official Google GenAI client when populated. An absent key preserves capture-only mode. |
| GEMINI_MODEL | gemini-3.5-flash-lite | Shared model for both prompts |
| GEMINI_PROMPT_VERSION | v2 | Select v1 or v2 on the server |
| GEMINI_TIMEOUT_SECONDS | 25 | Per SDK request, greater than zero and at most 120 |
| GEMINI_RETRIES | 2 | Additional transient attempts, from 0 to 4, across the entire extraction |

The existing key in .env.local is loaded automatically. Use the existing database URL, local encryption key and two distinct API keys described in [capture setup](capture.md). The Gemini key never goes into Swagger. Requests can use provider quota. No billing settings are changed. Google receives the synthetic message text. Never paste customer data or credentials into the simulator.

## Test through Swagger

Run these commands in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m app.persistence verify
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

1. Open [Swagger](http://127.0.0.1:8000/docs). Click **Authorize**. Set **webhook** to LEADFLOW_WEBHOOK_KEY and **crm** to LEADFLOW_CRM_KEY from your local settings. Both use the X-API-Key header on different operations.
2. Open **POST /webhooks/instagram**, choose **Try it out**, paste the JSON below and click **Execute**. For a fresh trial change both IDs and use the new event ID as the conversation ID below.

```json
{
  "event_id": "demo-p4-001",
  "sender_id": "demo-p4-sender-001",
  "username": "synthetic_demo",
  "event_type": "dm",
  "message": "I need a website. I am the final decision maker.",
  "timestamp": "2026-12-16T10:00:00Z"
}
```

3. Copy lead_id and conversation_id from the receipt. A 201 records ingestion. Check the actual qualification outcome with **GET /leads/{lead_id}**. Expect qualification.state awaiting_reply, a website requirement, and questions for budget with currency and timeline. No message is delivered. A null snapshot means qualification has not finished or no key was configured.
4. Open **POST /leads/{lead_id}/reply** and enter the same lead UUID. Use a fresh event_id and the original conversation_id.

```json
{
  "source": "instagram",
  "event_id": "demo-p4-reply-001",
  "conversation_id": "demo-p4-001",
  "message": "My budget is INR 50000. Launch within 3 weeks.",
  "timestamp": "2026-12-16T10:05:00Z"
}
```

5. Read the lead again. The expected state is complete, with both questions cleared. Read **GET /leads/{lead_id}/activities** for each event's supplied facts, extraction, flags and evidence. Resubmit the identical reply to see replay true with no duplicate activity or new completed-event model call. To exercise the website route, use the [website example](../examples/website.json) with a fresh submission ID and a new synthetic email and phone.

## Interpreting results

The current qualification is a separate JSON snapshot on the lead. Per-event evidence stays on the private event. Model values never replace canonical contact identities, supplied details, or scoring fields. Newer source timestamps supersede older model facts. Ties use capture order. Unknown model values do not erase previous facts. Structured CRM fields take priority. The last supported extraction confidence describes its message, not a calibrated probability of conversion.

The server recomputes missing requirement, budget, currency, timeline and authority across the conversation. It proposes at most two distinct questions per scored lead. A missing budget and currency share one question. The 24-hour deadline starts with the first unanswered proposal. On reads, clarification_expired and effective_route expose the conservative fallback without resolving missing facts. Complete eligible leads become Scored. See the [scoring guide](phase5.md).

Sensitive, adversarial and opt-out flags suppress clarification. A review or failed state requires operator attention. Only verified operator re-consent followed by explicit release permits resumption. Simple pattern matching can miss indirect or multilingual attacks. The model cannot submit a score or call tools. Ambiguous identities follow the earlier conflict review path without a Gemini call.

## Observability and recovery

The backend retries network failures, timeouts, temporary rate limits and selected 5xx responses with base delays of 0.5, 1, 2 and 4 seconds plus jitter up to the configured limit. See [provider guidance and recovery](security.md). Authentication, configuration and exhausted quota errors stop immediately. Unknown 429 limits default to quota. Malformed or ungrounded output gets one fresh extraction with validation feedback. Persistent failures open a human review. An SDK failure does not roll back ingestion.

In the private leadflow schema inspect audit_logs for qualification_attempt. Filter by source and event_id. The sanitized input contains only event type and length. Output contains field names and safety indicators. The JSON metadata includes validation, error category, timestamp, retry count, repair marker, measured latency in milliseconds and available token counts. No API keys, exception bodies or verbatim messages belong in audit logs. The actual event and evidence are sensitive CRM data.

Qualification runs synchronously after capture. The per-event lease lasts (retries + 2) × timeout + 120 seconds. If a worker crashes, resend the same event after expiry. Active duplicate requests return qualification_pending. The encrypted queue retains work while a lease is active. An outage after a provider response and before final persistence can require another provider call. A provider call and a database commit cannot be atomic. There is no background recovery worker. See [queue recovery](supabase.md). Keep the Gemini key configured when replaying qualification work.

## Verification on 16 December 2026

Automated tests use mocks for Gemini. There were 64 prior tests and 61 added cases. All 125 passed under Python 3.12.16 and 3.13.5 with warnings treated as errors. PostgreSQL tests require a disposable database. Never direct the full suite at the hosted CRM.

Separately, live FastAPI test-client requests used Gemini and the hosted Supabase project. Both synthetic leads were retained for inspection. Their event IDs start with p4-synthetic-. The following are measured provider-attempt latencies including adapter and validation work, excluding database calls. Missing usage was not estimated.

| Trial | Validation | Latency in ms | Reported total tokens |
| --- | --- | ---: | ---: |
| V1 complete enquiry, initial attempt | Transient error | 1234 | Unavailable |
| V1 retry | Valid | 1563 | 319 |
| V2 incomplete enquiry | Valid | 2500 | 535 |
| V2 reply | Valid | 1359 | 534 |

V2 first asked for budget with currency and delivery timing. Its final snapshot included website, INR 50000, within 3 weeks, decision_maker true, confidence 0.7 and no missing critical facts. A separate read confirmed two complete, unscored leads and three event results. Replays did not add attempts. This small smoke test does not compare quality across prompts.
