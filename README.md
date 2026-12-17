# LeadFlow AI

LeadFlow AI is a Prewise Digital take-home project for qualifying technology services enquiries. **Phases 1–9 are implemented.** The FastAPI service captures simulated Instagram and website enquiries, stores their supplied facts in PostgreSQL and links replies to a conversation. Metadata and health remain public. Capture and CRM operations require separate API keys. Gemini qualifies captured messages when configured. LangGraph coordinates deterministic scoring and routing. A separate worker records simulated messages and consultation bookings. No customers or calendars are contacted.

[Run the PowerShell walkthrough](docs/capture.md) · [Instagram sample](examples/instagram.json) · [Website sample](examples/website.json) · [Reply sample](examples/reply.json)

## Run the current service

Use PowerShell from the independent project folder. Python 3.12 and 3.13 are supported. For a fresh checkout, create an environment once with either installed Python version.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
```

With the environment prepared, run the tests and server.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

| Endpoint | Expected result |
| --- | --- |
| [GET /](http://127.0.0.1:8000/) | Service name, version and documentation path |
| [GET /health](http://127.0.0.1:8000/health) | HTTP 200 and `{"status":"ok"}` for a live process |
| [GET /docs](http://127.0.0.1:8000/docs) | Swagger UI |
| [GET /openapi.json](http://127.0.0.1:8000/openapi.json) | Machine-readable response schemas |

Stop with Ctrl+C. If port 8000 is busy, change the port in the command and links.

## Configuration and dependency maintenance

FastAPI derives OpenAPI responses from Pydantic models. Pydantic Settings validates LEADFLOW_ENV at startup. The default is local. Other accepted values are test, staging and production. Start from the project root. Settings load from `.env`, then `.env.local`, then process variables. Later values take precedence. Leave the placeholders blank for web-only development. Never commit private configuration.

requirements.txt pins direct runtime dependencies. requirements-dev.txt adds the test client and pytest. The development lock pins both sets and transitive packages. After an intentional dependency change, regenerate with `uv pip compile --universal --python-version 3.12 --no-header requirements-dev.txt -o requirements-dev.lock` and test both interpreters.

## Phase 9 evaluation · full live benchmark complete

The [protocol and commands](docs/evaluation.md) cover the frozen 50-case dataset, the isolated local PostgreSQL database and the approval gate for the full live comparison. The [full report](docs/phase9_results.md) and [interactive case review](evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/review.html) cover 50 cases per prompt. V2 achieved 30/31 correct grades and V1 achieved 26/31. Provider failures explain all missing grades. The existing V2 default remains unchanged. The [pilot](docs/phase9_pilot.md) is reported separately.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_evaluation.py -q
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --prompt both --output .tools\mock-runs
```

The Streamlit Evaluation page reads and checks run artifacts under evaluation/runs. The approved benchmark is complete. The earlier pilot is a separate partial run. The credential-free command above keeps test artifacts separate. No hosted CRM or credentials are needed for the mock runner.

## Phase 8 operator dashboard

[Setup, operator guide and verification](docs/dashboard.md) · [Security](docs/security.md) · [Architecture](docs/architecture.md)

After installing the updated requirements-dev.lock and starting FastAPI, open a second PowerShell terminal in the project root. Choose a separate passphrase of at least 12 characters. The application validates CRM access with FastAPI. The browser never needs either API key.

```powershell
$env:LEADFLOW_DASHBOARD_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose dashboard passphrase' -AsSecureString)).Password
if ($env:LEADFLOW_DASHBOARD_PASSWORD.Length -lt 12) { throw "Choose at least 12 characters before starting Streamlit." }
.\.venv\Scripts\python.exe -m streamlit run dashboard/main.py --server.address 127.0.0.1 --server.port 8501
```

Open [the workspace](http://127.0.0.1:8501). Use Overview, Lead CRM, Conversations, Consultations, Human review, Simulator, Monitoring and Evaluation. Live simulation uses quota and stores synthetic data. Process one lead at a time for isolated demonstrations. Evaluation lists validated experiments and distinguishes pilot and fixture runs.

## Phase 7 security and recovery

[Threat model and operator recovery](docs/security.md) · [Verification and limitations](docs/phase7.md) · [Trust boundaries](docs/architecture.md)

Use a single local API process and one protected recovery queue shared with the worker. No additional hosted migration, credentials or paid service is required. Configure the per-minute budgets and body ceiling in [.env.example](.env.example). Authenticated payloads require JSON. HTTP 429 includes Retry-After. Treat all customer fields as untrusted. The model has no action permissions.

The CRM key protects GET /errors and POST /errors/{error_id}/retry or /resolve. These operate on the oldest local item and cannot force delivery. Pause the worker during recovery. Queue backlog blocks delivery. The team key does not identify individual operators.

## Phase 6 actions

[Swagger payloads, scheduling, templates and handover](docs/phase6.md) · [Workflow](docs/architecture.md) · [Migration and rollback](docs/phase6_migration.md)

Apply the [five migrations](docs/supabase.md) on fresh installations. The connected project is upgraded. Configure the existing database, queue, CRM, webhook and Gemini secrets. No new credentials are needed. With LEADFLOW_ACTIONS_ENABLED=true, qualified events can create durable work. Start the API as above. In another PowerShell window in the same folder, choose one worker mode.

```powershell
.\.venv\Scripts\python.exe -m app.worker once
# Or poll until Ctrl+C
.\.venv\Scripts\python.exe -m app.worker run
```

The CLI considers all due actions in the configured CRM. Use POST /actions/process with one lead_id in local Swagger for an isolated demo. With no worker or manual processing, timed jobs stay in PostgreSQL. Hot leads can select a simulated slot, Warm follow-ups default to 24 hours and Cold leads are parked. Review and opt-out block outreach across channels.

## Phase 5 scoring and routing

[One-page rubric](docs/scoring_rubric.md) · [Swagger and live verification](docs/phase5.md) · [LangGraph diagram](docs/architecture.md#phase-5-langgraph)

With Gemini configured, the authenticated webhooks and reply endpoint run a single graph. Python computes a repeatable score from grounded evidence and the [versioned configuration](app/scoring_v1.json). The model has no control over weights, thresholds or actions. Scores of 75 and up are Hot, 40–74 Warm and below 40 Cold. Review is independent of grade so a promising but uncertain enquiry stays visible to a human. Confidence is heuristic. Demo budget cutoffs are internal assumptions only.

Read score, classification and confidence on GET /leads/{lead_id}. Inspect qualification.workflow for the breakdown, evidence labels, routing decision and timestamps. Use qualification.effective_route for the current intent after a clarification deadline. Activities preserve the earlier decision and private supporting quotes. Existing records are scored on a new eligible event. Phase 6 consumes these intents.

Revision 1.1 checks explicit opt-outs before Gemini, excludes negated signals and routes no-purchase statements to review even when the remaining score is Hot. Exact quoted budgets use the same criteria as form values. Newer event times protect existing facts from late submissions. See [acceptance retest](docs/phase5.md#acceptance-retest).

## Phase 4 qualification

[Swagger walkthrough and live results](docs/qualification.md) · [Versioned prompts and schema](prompts/README.md)

Set GEMINI_API_KEY in .env or .env.local. The official Google GenAI SDK uses gemini-3.5-flash-lite with the v2 prompt by default. Use GEMINI_MODEL and GEMINI_PROMPT_VERSION to change them. GEMINI_TIMEOUT_SECONDS defaults to 25 and GEMINI_RETRIES to 2. Restart the API after changes. If the key is absent, CRM capture still works. Apply the [qualification migration](supabase/migrations/20261216170624_qualification.sql) once on a Phase 3 installation. The configured hosted project is already upgraded.

Only use synthetic messages. The text goes to Gemini after capture and safety checks. GET /leads/{lead_id} returns a separate qualification snapshot with facts, confidence, missing fields and up to two proposed questions. GET /leads/{lead_id}/activities exposes message-level evidence. Supplied fields take priority. Replies update the snapshot without overwriting identity records. Invalid output gets one repair. Unresolved failures go to review.

## Phase 3 capture

Set LEADFLOW_WEBHOOK_KEY and LEADFLOW_CRM_KEY to distinct random secrets in .env.local. Apply the capture migration before running the API against an existing Phase 2 database. See the [configuration and examples](docs/capture.md) for key generation, request schemas and recovery instructions.

| Method | Route | X-API-Key |
| --- | --- | --- |
| POST | /webhooks/instagram | Webhook |
| POST | /webhooks/website | Webhook |
| POST | /leads/{lead_id}/reply | CRM |
| GET | /leads | CRM |
| GET | /leads/{lead_id} | CRM |
| GET | /leads/{lead_id}/activities | CRM |

### Verified behavior

A website submission and an Instagram message with the same normalized email resolve to one lead. A reply references the opening event on its channel. Retrying all three requests with their original IDs returns the same lead and leaves three activities. A reused ID with changed content returns HTTP 409. Conflicting identities go to human review.

On 2026-12-16, a FastAPI test client exercised all six routes against hosted Supabase in a rollback-only transaction. Missing, invalid and swapped keys returned HTTP 401. The check confirmed that the synthetic lead and event rows were absent after rollback. External channel delivery remains simulated.

## Phase 2 persistence

See [manual Supabase setup, migrations, integration tests and recovery](docs/supabase.md). The private schema uses a dedicated PostgreSQL login. Remote connections require TLS certificate verification. The application does not need service-role API keys.

Use app.persistence.save with a typed app.domain.Command and Settings for a durable write. Use repository(settings).get and .history for reads. The event ID must remain stable on retry. Internal changes require a lead ID and a new operation ID.

Email is lowercased and trimmed without removing aliases. Ten-digit mobile numbers starting with 6–9 assume India (+91) for this demo. Other numbers require an explicit international prefix. Names never establish identity. Conflicts create a human review without changing either lead. Unknown fields remain null. Updates omit nulls and preserve known facts.

## Reproduce the Phase 9 regression checks

Run the 307 credential-free tests with `.\.venv\Scripts\python.exe -m pytest -q -m "not postgres"`. The test repository uses in-memory SQLite. To include the 133 PostgreSQL cases, follow the [disposable database instructions](docs/supabase.md#integration-tests), set LEADFLOW_TEST_DATABASE_URL in the test process, then run `.\.venv\Scripts\python.exe -m pytest -q -W error`. Without that variable the PostgreSQL cases skip. Do not point the full suite at the hosted CRM because integration tests persist fixtures.

All 440 tests passed on both Python 3.12.16 and 3.13.5 using PostgreSQL 19. The automated suite uses mocked Gemini responses. The [Phase 6 live run](docs/phase6.md#verification) covers seven synthetic leads. An earlier [live smoke test](docs/phase5.md) covered five initial enquiries. The revision 1.1 retest verified ten events across eight synthetic leads on Supabase.

## Planned work

Phase 10 covers final review and submission materials.

PostgreSQL constraints protect against concurrent duplicates. LangGraph coordinates replies. Python enforces scoring and routing rules. Simulated delivery keeps synthetic demonstrations repeatable and avoids contacting customers. The two-question maximum limits friction. An unanswered clarification expires after 24 hours with a conservative fallback intent. Both defaults require evaluation.

[Architecture and diagram](docs/architecture.md) · [Acceptance plan](DEVELOPMENT_PLAN.md) · [Requirement mapping](docs/requirements_traceability.md) · [AI assistance disclosure](docs/ai_usage.md)
