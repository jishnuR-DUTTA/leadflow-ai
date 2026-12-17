# Phase 8 • LeadFlow AI operator guide

## Install and start

Use Windows PowerShell from the independent checkout. The repository pins Streamlit 1.68.0, Plotly 7.2.0, pandas 3.1.2 and HTTPX 0.29.0. Use Python 3.12 or 3.13. For a fresh checkout create the environment first. You can skip creation and installation on the verified workstation.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
```

Keep private settings in the ignored .env.local or process environment. See [.env.example](../.env.example). Existing backend variables for database, queue, CRM and webhook keys and Gemini remain unchanged. No database migration is required. The dashboard loads only LEADFLOW_API_URL, LEADFLOW_CRM_KEY, LEADFLOW_WEBHOOK_KEY, LEADFLOW_DASHBOARD_PASSWORD and LEADFLOW_DASHBOARD_TIMEOUT. Use a loopback HTTP(S) origin with an explicit port and no credentials, path or query. Default read timeout is 160 seconds to accommodate backend model retries.

**Terminal 1** starts the API.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

**Terminal 2** runs Streamlit. At the hidden prompt, choose a separate passphrase of 12 or more characters for this session. Enter that same passphrase in the dashboard. Skip the assignment if already configured server-side.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
$env:LEADFLOW_DASHBOARD_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose dashboard passphrase' -AsSecureString)).Password
if ($env:LEADFLOW_DASHBOARD_PASSWORD.Length -lt 12) { throw "Choose at least 12 characters before starting Streamlit." }
.\.venv\Scripts\python.exe -m streamlit run dashboard/main.py --server.address 127.0.0.1 --server.port 8501
```

Open [LeadFlow AI](http://127.0.0.1:8501). The local passphrase gates use of the server credentials. Unlocking also requires a successful authenticated FastAPI read. Never enter a CRM key in the browser. Use Lock workspace before leaving. Inactivity is checked on the next rerun after 30 minutes. A previously rendered page stays visible until rerun. Keep the workstation locked and the app local. The operator gate does not establish individual identity or tenant isolation.

If you see a configuration warning instead of the login form, stop Streamlit with Ctrl+C. In the same terminal, repeat both the passphrase assignment and the launch command. Use a value different from both API keys. A running server cannot inherit a variable set later in another terminal. A new VS Code checkout can use these commands in integrated PowerShell terminals without local launch profiles. If you change the API port, set LEADFLOW_API_URL to the matching loopback origin in the dashboard terminal before startup.

**Terminal 3** is optional. For a scoped demonstration leave the worker stopped and process only the selected lead. Both CLI modes below consider all due work in the configured CRM, including older fixtures. Choose one.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
.\.venv\Scripts\python.exe -m app.worker once
# Or continuously
.\.venv\Scripts\python.exe -m app.worker run
```

Stop each process with Ctrl+C. Use [Swagger](http://127.0.0.1:8000/docs) for direct API inspection.

## Demonstration

1. Open Overview. Select both UTC dates or clear the range. Each unique lead belongs to its creation cohort and initial source. The grade, status and score reflect current records. Unclassified leads remain in Total. Needs review counts distinct leads with unresolved reviews. Booked counts active simulated reservations. Pending and failed jobs count corresponding outbox rows including timers. The funnel counts cohort leads, those with a delivered simulated invitation, and those invited with an active reservation. Latest activity shows one most recent activity per lead. Metrics never count webhook retries as new leads.
2. In Simulator choose Website and Hot. Use synthetic data only. Submit once and inspect the receipt, persisted score, confidence, rubric dimensions, model, prompt and planned action. The model may vary. Submissions can consume Gemini quota and persist records in Supabase. Refresh reads state. Replay resends the exact previous payload. New draft generates fresh identifiers. After a timeout verify CRM state before intentionally replaying.
3. Choose Process due simulations for this lead. In Conversations verify the customer and conversation ID, select an offered slot, check the confirmation box and submit. Process again. Inspect the simulated confirmation and Consultations. Slot options are displayed in UTC. The provider may format the message in its own zone. Cancellation and rescheduling are inbound commands for an existing booking. No meeting URL or external calendar exists.
4. Submit Warm and inspect the pending follow-up. The default delay is 24 hours. Replay this webhook and verify the replay flag. Submit Cold and inspect Parked. For Incomplete, process the clarification, then select Clarification in Conversations, confirm and submit. Read the refreshed score in Lead CRM.
5. Use the adversarial, sensitive, Instagram human assistance and opt-out scenarios. Check the route and flags. For Cross-channel identity, submit on one channel then switch channel within that scenario without clicking New draft. Confirm the shared email links to the same lead. A fresh Hinglish scenario is also available.
6. In Lead CRM search the lead ID, name, contact or company. Filters combine grade, source history, CRM state, score, confidence, open review, opt-out and creation period. Full-range numeric filters retain unknowns. Summary contacts are masked. Customer and History contain private fields and evidence. Actions, Bookings and Reviews expose linked records.
7. In Human review inspect the review and owner. Confirm assignment and provide sanitized notes before resolving. Use Lead controls for takeover or explicit release. Resolution alone leaves the hold in force. The backend enforces consent, outstanding reviews and unfinished work. The dashboard offers no consent override.
8. In Monitoring inspect actions by state or page through audit metadata. Processing occurs inside one transaction, so an in-flight count and worker heartbeat are unavailable. Errors shows local unresolved commands. Inspect the oldest item and confirm either retry or durable verification. Retry reuses the stored command. Resolve requires a matching completed event. Follow the [recovery guide](security.md#operator-recovery). Never create failures on a live system just to populate this page.
9. Open Evaluation, select the run and switch between V1 and V2. Check mode, scope, completed cases and grade support. Inspect the operational checks and select failed cases to review score and routing differences. No experiment is run by the UI.

## Data and API boundaries

Streamlit owns no database connection. The server-side HTTPX client sends the webhook key only to POST /webhooks/website and /webhooks/instagram. The remaining private calls use the CRM key. Public GET /health checks liveness. The dashboard uses GET /leads, /leads/{lead_id} and its activities, actions and booking resources. POST reply appends an inbound event. POST takeover and release change controls. GET /reviews and /reviews/{review_id} support inspection. POST assign and resolve support handover. GET /actions filters outbox states. POST /actions/process is scoped to one lead in local/test mode. GET /errors and POST /errors/{error_id}/retry or /resolve use existing recovery logic.

The three new read endpoints reuse CRM authentication, rate limiting and no-store responses. GET /crm/overview provides per-lead counts and last activity without contacts. GET /crm/bookings lists simulated reservations. GET /crm/audit projects selected metadata and trace IDs without raw payloads. All aggregates traverse pages. An inconsistent repeated ID causes an error rather than double counting. Offset pagination cannot guarantee a single snapshot under concurrent writes. Refresh if the population changes.

Reads are cached in one Streamlit session for up to 25 seconds. Refresh and writes clear that session's cache. No automatic polling, redirects, environment proxies or automatic mutation retries. Timeout, invalid response and HTTP errors map to safe messages. Long operations may require refreshing the view. A shared operator passphrase and CRM key are suitable only for trusted local demonstrations. Real production needs operator identities, least privilege, protected sessions, login throttling and tenant authorization.

## Keeping development records out of evaluation

The dashboard shows the entire configured CRM. Dates and the p8- prefix alone cannot isolate earlier fixtures, pending timers, or identities. Keep the demo database and its encrypted queue intact. Before any future evaluation, use a separate empty disposable database with all five migrations and the dedicated backend role. Configure LEADFLOW_DATABASE_URL for that database in a fresh process, along with a new LEADFLOW_QUEUE_PATH, independent LEADFLOW_QUEUE_KEY and separate API credentials. LEADFLOW_TEST_DATABASE_URL alone affects pytest only. Use fresh synthetic identifiers and a different loopback port. Confirm the database target, run the backend role check, then verify empty leads, actions, bookings, reviews and errors before enabling a worker. Never run the full regression suite in the empty evaluation database. Keep workers scoped to their own environment.

## Phase 9 run viewer

The primary source is evaluation/runs/<run_id>/summary.json and per-case files under v1 and v2. Select run `1e73ef0f0d7b403c9197630c621a49f0` for the approved [full benchmark](phase9_results.md). Both prompt choices show 50/50, with separate incident histories and disclosure of partial usage. Select H06 under Failure analysis to inspect missed Hot outcomes. The [pilot](phase9_pilot.md) should show LIVE, pilot, partial and 5 / 50 for each prompt. The dashboard checks the frozen checksum, case order, summary and underlying telemetry. The fourth matrix column counts missing predictions. Comparison requires the same completed case prefix within one run. Unknown metrics remain unavailable. To inspect mock data in this viewer, omit the --output override in the [reproduction commands](evaluation.md). A missing report produces an empty state. An inconsistent run produces a warning and no scores. The acceptance evidence below records the earlier Phase 8 checks.

## Legacy evaluation artifact contract

The optional single-file fallback is evaluation/results.json, limited to 2 MB. The [validated schema](../dashboard/views/evaluation.py) requires dataset_size, accuracy, a 3 × 3 confusion_matrix in Hot/Warm/Cold order with actual rows, per_class entries for each grade with precision, recall and f1, extraction_accuracy, routing_correctness, duplicate_handling, latency_ms with average, p50 and p95, prompt_accuracy with v1 and v2, and failure_analysis as a list of strings. Fractions must be in [0,1]. Matrix counts must sum to dataset size. tokens and estimated_cost_usd may be absent. Use only sanitized aggregate data. It is used only when there are no run summaries.

## Acceptance evidence

The browser used the local FastAPI service, hosted Supabase and synthetic inputs. Website Hot scored 100 and produced a simulated invitation. Selecting slot 1 resulted in one reservation and one confirmation. Warm scored 55 and scheduled a follow-up. Its exact replay returned replay=true. Cold scored 35 and parked. A clarification reply moved an incomplete enquiry from 55 to 100. The adversarial scenario opened review. The Instagram assistance case was assigned and resolved with takeover retained. Opt-out resulted in suppression with no outbound rows. The seven synthetic leads and their history remain in the development CRM.

The browser check covered submission, score display, conversation and confirmation. Other live cases used the same dashboard HTTP client against the running API. A separate Streamlit AppTest exercise used a real loopback API and disposable PostgreSQL with an isolated encrypted queue. An injected outage created one eligible item. The unchecked retry left it pending and confirmation replayed it once. No hosted outage was induced.

The final acceptance run used Streamlit AppTest over real HTTP against all eight pages. One additional synthetic Instagram assistance enquiry replayed without duplication. An opt-out reply produced two distinct inbound events in total and zero outbound actions. The pre-reply snapshot had 54 leads, including 19 Hot, 10 Warm, 7 Cold and 18 unclassified. All eight overview totals agreed with independent SQL queries. The earlier 53-lead screenshot predates this additional record. The final isolated run also exercised Website submission and replay. With concurrent test inserts, the pagination guard rejected an inconsistent read. Once writes stopped, the same recovery check passed. Refresh after concurrent writes.

Run tests from the configured checkout. The first command below skips the PostgreSQL dashboard case unless the test DSN is already set. For all PostgreSQL cases use only a [disposable test DSN](supabase.md#integration-tests). The normal suite uses mocked Gemini. The live exercises above are separate.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_dashboard.py -q -W error
.\.venv\Scripts\python.exe -m pytest -q -m "not postgres" -W error
$env:LEADFLOW_TEST_DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host 'Disposable backend DSN' -AsSecureString)).Password
try {
    .\.venv\Scripts\python.exe -m pytest -q -W error
    # Optional second interpreter, if installed with the same dependency lock
    if (Test-Path .\.venv313\Scripts\python.exe) { .\.venv313\Scripts\python.exe -m pytest -q -W error }
} finally {
    Remove-Item Env:LEADFLOW_TEST_DATABASE_URL
}
```

## Phase 8 completion report

The eight pages are Overview, Lead CRM, Conversations, Consultations, Human review, Simulator, Monitoring and Evaluation. The [architecture diagram](architecture.md#phase-8-operator-workspace) shows the boundaries between them, FastAPI and storage. The dashboard does not change qualification, scoring, prompts, delivery rules or database schema.

### Acceptance matrix

| Mandatory check | Result | Evidence |
| --- | --- | --- |
| Streamlit startup | PASS | Browser loaded the dashboard on loopback port 8501. AppTest exercised all eight pages. |
| Actual API communication | PASS | Unlock required an authenticated lead read. Live synthetic submissions went through local FastAPI. |
| Persisted overview | PASS | Hosted CRM snapshot showed 53 leads, including 17 unclassified, 3 booked and 6 pending jobs. Counts include earlier fixtures. |
| Website and Instagram | PASS | Website Hot and Instagram assistance submissions produced persisted CRM records. |
| Classification | PASS | Live Hot 100, Warm 55 and Cold 35. The Warm replay was identified as a duplicate. |
| Scoring evidence | PASS | The browser showed the persisted Hot breakdown and 96% confidence. |
| Conversation and replies | PASS | Clarification changed Warm 55 to Hot 100. Conversation history showed the invitation and confirmation. |
| Simulated reservations | PASS | Selecting the first offered slot produced one simulated reservation. |
| Review operations | PASS | The assistance case was assigned and resolved through the CRM API. Adversarial input went to review. |
| Consent and takeover | PASS | Opt-out suppressed outbound work. The resolved review retained its takeover flag. Both states have explicit UI indicators. |
| Monitoring and recovery | PASS | Isolated API and PostgreSQL exercise verified confirmation gating and successful retry. Worker heartbeat and in-flight counts are unavailable from the backend. |
| Evaluation readiness | PASS | Browser showed the missing-report state. Tests cover artifact validation. No evaluation was run. |
| Credential protection | PASS | Redaction tests passed. Known-secret and token-pattern checks found no matches in 99 project files and 213 historical blobs. Only the blank environment template is tracked. |
| Backend protection | PASS | Authorization, rate limiting and dashboard endpoint regression tests passed. New reads use CRM authentication. |
| Automated tests | PASS | 422 passed with zero skips on each of Python 3.12.16 and 3.13.5, including 133 disposable PostgreSQL cases. The 289 non-PostgreSQL tests also passed separately. Phase 8 adds 29 tests. |
| Documentation | PASS | Setup, demonstration, architecture, plan, traceability and AI disclosure updated. All seven Mermaid diagrams rendered offline. |

The automated runs use test doubles for Gemini. Live qualification used Gemini and hosted Supabase separately. Neither the dashboard nor the test requires a real calendar or outbound messaging account. The five local captures are in the ignored runtime directory as p8-overview.png, p8-simulator.png, p8-scoring.png, p8-conversation.png and p8-evaluation.png. Keep captures private because they reflect CRM state.

### File inventory

**Created (20)**

- `.streamlit/config.toml`
- `app/dashboard_api.py`
- `dashboard/__init__.py`
- `dashboard/auth.py`
- `dashboard/client.py`
- `dashboard/config.py`
- `dashboard/formatting.py`
- `dashboard/main.py`
- `dashboard/scenarios.py`
- `dashboard/ui.py`
- `dashboard/views/__init__.py`
- `dashboard/views/bookings.py`
- `dashboard/views/conversations.py`
- `dashboard/views/evaluation.py`
- `dashboard/views/leads.py`
- `dashboard/views/operations.py`
- `dashboard/views/overview.py`
- `dashboard/views/simulator.py`
- `docs/dashboard.md`
- `tests/test_dashboard.py`

**Modified (10)**

- `.env.example`
- `DEVELOPMENT_PLAN.md`
- `README.md`
- `app/api.py`
- `app/security.py`
- `docs/ai_usage.md`
- `docs/architecture.md`
- `docs/requirements_traceability.md`
- `requirements-dev.lock`
- `requirements.txt`

Recommended commit message after review

`feat: add authenticated Streamlit CRM dashboard and interactive lead simulator`
