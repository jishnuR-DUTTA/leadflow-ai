# Capture and replies

With qualification and actions enabled, eligible events can queue simulated messages. See the [Phase 6 worker guide](phase6.md) for processing and suppression.

## Run a synthetic conversation

Apply the [database migrations](supabase.md) and set the database connection and queue key first. The configured development project already has the capture migration. For a fresh installation, set two different random secrets named LEADFLOW_WEBHOOK_KEY and LEADFLOW_CRM_KEY in the ignored .env.local file. Use at least 32 characters each. This one-time PowerShell command generates missing keys without printing them. If you copied blank settings, remove the two blank lines first.

```powershell
.\.venv\Scripts\python.exe -c "from pathlib import Path; import secrets; from dotenv import dotenv_values; p=Path('.env.local'); values=dotenv_values(p); f=p.open('a',encoding='utf8'); f.writelines('\n'+k+'='+secrets.token_urlsafe(32)+'\n' for k in ('LEADFLOW_WEBHOOK_KEY','LEADFLOW_CRM_KEY') if k not in values); f.close()"
```

From the project root run the following. Restart after changing settings.

```powershell
.\.venv\Scripts\python.exe -m app.persistence verify
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

In another PowerShell window in the same directory, run the example below. This writes synthetic records to the configured database. It uses [Instagram](../examples/instagram.json), [website](../examples/website.json) and [reply](../examples/reply.json) samples. Use a development database. The final list and detail calls return private data. Do not share the output from a real deployment.

```powershell
$base = 'http://127.0.0.1:8000'
$python = '.\.venv\Scripts\python.exe'
$hook = @{ 'X-API-Key' = (& $python -c "from app.config import Settings; print(Settings().leadflow_webhook_key.get_secret_value())") }
$crm = @{ 'X-API-Key' = (& $python -c "from app.config import Settings; print(Settings().leadflow_crm_key.get_secret_value())") }
$ig = Invoke-RestMethod "$base/webhooks/instagram" -Method Post -Headers $hook -ContentType 'application/json' -InFile examples/instagram.json
$web = Invoke-RestMethod "$base/webhooks/website" -Method Post -Headers $hook -ContentType 'application/json' -InFile examples/website.json
if (!$web.lead_id -or $web.lead_id -ne $ig.lead_id) { throw 'Check capture receipts before replying' }
$id = $web.lead_id
Invoke-RestMethod "$base/leads/$id/reply" -Method Post -Headers $crm -ContentType 'application/json' -InFile examples/reply.json
Invoke-RestMethod "$base/leads?limit=5" -Headers $crm
Invoke-RestMethod "$base/leads/$id" -Headers $crm
Invoke-RestMethod "$base/leads/$id/activities" -Headers $crm | ConvertTo-Json -Depth 8
```

Expect a single lead matching the shared email, both sources and three activities. Repeating the same requests returns the same lead and unchanged history. To try a different submission, change its ID and the corresponding reply conversation ID. Each distinct reply also needs a fresh event ID.

## Request contract

All routes use the X-API-Key header. Use the corresponding scheme in [Swagger UI](http://127.0.0.1:8000/docs). Neither token belongs in frontend code. These shared keys model trusted simulators and one internal team. They do not implement per-user authorization or Meta signatures. Use HTTPS outside loopback.

| Route | Key | Behavior |
| --- | --- | --- |
| POST /webhooks/instagram | Webhook | Require event_id, sender_id, username, event_type (dm, comment or lead_form), message and timestamp. Optional phone, email and consent. |
| POST /webhooks/website | Webhook | Require submission_id, name, email or phone, message and timestamp. Optional company, location, budget, currency, timeline and consent. |
| POST /leads/{lead_id}/reply | CRM | Require source, conversation_id, new event_id, message and timestamp. Optional consent. The conversation ID is the original Instagram event ID or website submission ID on that channel. |
| GET /leads | CRM | Most recently updated first, default limit 25, maximum 100 and nonnegative offset. |
| GET /leads/{lead_id} | CRM | Current lead, including source history and opt-out. |
| GET /leads/{lead_id}/activities | CRM | Chronological actions and the normalized messages with supplied facts. Phase 2 activity rows have a null event. |

Messages contain 1–4000 characters after trimming. Identifiers are case-sensitive, 1–128 characters. Use a timestamp such as 2026-12-16T10:00:00+05:30. Dates before 1970 and times more than five minutes ahead are rejected. Consent is a JSON boolean or null. Unknown fields are rejected. Explicit false consent or a recognized stop request opts out the lead. True consent cannot clear suppression. The small English phrase list routes obvious sensitive requests to review and needs broader evaluation in later phases.

## Responses and recovery

| HTTP | Meaning | What the caller should do |
| --- | --- | --- |
| 201 | New event applied, including updates to existing leads | Keep lead_id and conversation_id for replies. |
| 200 | Successful read or exact replay | Check replay on write receipts. |
| 202 | Encrypted queue accepted the command during an outage | Replay with [recovery instructions](supabase.md). Retry the same event to retrieve its result after recovery. |
| 401 | Missing or wrong key | Use the key for that route group. |
| 404 | Unknown lead or conversation | Check the lead, channel and opening event. |
| 409 | Identity conflict submitted for review or event ID reused with changed input | Inspect outcome or detail. Never retry a different payload under an existing event ID. |
| 422 | Invalid request | Correct the indicated field. |
| 503 | Storage, queue or configuration unavailable | Preserve the event and retry unchanged after recovery. |

Only a successful queue write receives 202. A queued reply is checked against the original conversation when the database is available. Missing targets move to blocked recovery. Audit logs contain identity field names. Full synthetic messages are stored in the private CRM for qualification. When configured, [Gemini qualification](qualification.md) follows capture. [LangGraph scoring](phase5.md) follows validation. Intents are recorded without sending messages.
