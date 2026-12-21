# LeadFlow AI

LeadFlow AI is my personal AI engineering portfolio project. I built it to explore a practical sales problem. When someone asks about a website on Instagram and sends a budget through a form, how can a small team recognize the same buyer, prioritize the enquiry and avoid sending two follow-ups?

Gemini extracts facts from the conversation. Python applies a transparent scoring rubric, and LangGraph coordinates the next step. The Next.js and Streamlit dashboards show what the system decided, the evidence behind it and where a person needs to take over.

**Benchmark highlight** · On 50 synthetic scenarios, the default V2 prompt correctly graded 30 of 31 eligible cases and identified 10 of 11 Hot leads. One eligible case went ungraded after provider retries failed. The [case study](docs/portfolio.md) explains the trade-offs, including latency and missing cost data.

**Simulation boundary.** Instagram and website events are synthetic. Outbound delivery, consultation slots and Google Meet bookings are simulated. No social account, recipient or external calendar is contacted. Configured Gemini and Supabase connections are real. Use synthetic data only.

[Demo script](docs/demo.md) · [Architecture](docs/architecture.md) · [Rubric PDF](docs/scoring_rubric.pdf) · [Benchmark](docs/phase9_results.md) · [PRD](docs/prd.pdf) · [Reflection](docs/reflection.pdf) · [AI disclosure](docs/ai_usage.md)

## Next.js operator workspace

[Frontend guide](frontend/README.md) · [Architecture](docs/architecture.md#operator-clients) · [Login](frontend/screenshots/red-login.png) · [Overview](frontend/screenshots/red-home.png) · [Feature checklist](frontend/PARITY.md)

The protected Next.js workspace connects all eight operator pages to FastAPI or the verified benchmark archive. Explore CRM records, simulate enquiries and replies, inspect bookings, manage reviews and recover failed operations. The original Streamlit dashboard remains available. Only use synthetic inputs. A confirmed submission or retry may persist records and consume Gemini quota.

Complete the Python and CRM setup below and start FastAPI first. Use Node 22.13+ and npm. In a second PowerShell terminal at the repository root, install once and start the local launcher.

```powershell
npm --prefix frontend ci
.\.venv\Scripts\python.exe -m frontend.scripts.local
```

Open [operator login](http://127.0.0.1:3000/login). On first use, enter a separate passphrase of at least 12 characters at the hidden terminal prompt. The launcher saves it and the generated session secret in the ignored root `.env.local`. Subsequent launches reuse them. Sign in again in the browser after a restart. Keep the backend environment out of frontend files.

## How a lead moves

```mermaid
flowchart TD
  I[Simulated Instagram DM, comment or lead form] --> API
  W[Simulated website form] --> API
  Web[Next.js operator dashboard] -->|Session and CSRF checks| Adapter[Server-only API adapter]
  Adapter -->|Webhook or CRM scope| API
  Web -->|Server-side read| Archive[Verified evaluation archive]
  UI[Streamlit operator dashboard] -->|Webhook or CRM scope| API[FastAPI authentication and validation]
  API --> N[Normalize input and verify reply context]
  N --> C[(PostgreSQL on Supabase)]
  C --> D{Claim event and resolve identity}
  D -->|Completed replay| E[Existing receipt]
  D -->|Conflicting identities| H[Human review]
  D -->|New work| V{Safe booking command?}
  V -->|No| G[LangGraph and safety checks]
  G -->|Restricted| H
  G -->|Opt out| X[Suppress and cancel pending work]
  G -->|Eligible| L[Gemini extraction and Pydantic grounding]
  L -->|Validated| S[Python score and confidence policy]
  L -->|Retries exhausted| H
  S -->|Low confidence or conflict| H
  S -->|Clarify, Hot or Warm| A[(Durable action outbox)]
  S -->|Cold| P[Park]
  A --> B[Worker rechecks consent, holds and cap]
  B --> T[Simulated messages and booking invitations]
  T -. Customer reply .-> API
  V -->|Valid slot selection| M[Reserve simulated slot and queue confirmation]
  M --> A
  N -. CRM outage .-> Q[Encrypted local queue]
  Q -. Authorized replay .-> D
  G -. Decision trace .-> Z[(Masked audit records)]
  B -. Outcome .-> Z
```

FastAPI and Pydantic share validation with OpenAPI. PostgreSQL transactions on Supabase arbitrate concurrent claims. Gemini interprets free text while LangGraph makes branches explicit and Python keeps score thresholds reproducible. A database outbox survives restarts. Next.js, TypeScript, TanStack Query, Zod and Recharts power the main operator workspace. Streamlit remains a fallback. Both clients keep backend keys on the server.

| Directory | Start here |
|---|---|
| app/ | main.py, api.py, crm.py, qualification.py, workflow.py, scoring.py, actions.py and worker.py |
| frontend/ | Next.js App Router, protected API handlers, UI, local launcher and tests |
| dashboard/ | main.py, scenarios.py and views/ |
| supabase/migrations/ | Five ordered SQL files for the private CRM |
| prompts/ and examples/ | [Versioned prompts](prompts/README.md), schema and sample requests |
| evaluation/ | Frozen fixtures, runner, metrics and saved runs |
| tests/ and docs/ | Regression tests, operating guides and acceptance evidence |

## Fresh checkout on Windows

Install Git and Python 3.12 or 3.13 on PATH. Use PowerShell. The offline tests and saved HTML report need no provider accounts. For CRM setup also install psql and arrange access to a dedicated Supabase project.

```powershell
git clone https://github.com/jishnuR-DUTTA/leadflow-ai.git
Set-Location .\leadflow-ai
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip check
```

## Configuration and dependency maintenance

FastAPI derives OpenAPI responses from Pydantic models. Pydantic Settings validates LEADFLOW_ENV at startup. The default is local. Other accepted values are test, staging and production. Start from the project root. Settings load from `.env`, then `.env.local`, then process variables. Later values take precedence. Leave the placeholders blank for web-only development. Never commit private configuration.

requirements.txt pins direct runtime dependencies. requirements-dev.txt adds the test client and pytest. The development lock pins both sets and transitive packages. After an intentional dependency change, regenerate with `uv pip compile --universal --python-version 3.12 --no-header requirements-dev.txt -o requirements-dev.lock` and test both interpreters.


| Mode | Required settings in ignored .env or .env.local |
|---|---|
| Metadata, health, offline tests | None. Health checks the process only. |
| Capture and CRM | LEADFLOW_DATABASE_URL with verified TLS, LEADFLOW_QUEUE_KEY (Fernet), distinct random LEADFLOW_WEBHOOK_KEY and LEADFLOW_CRM_KEY of at least 32 characters each |
| Full qualification | Add GEMINI_API_KEY from your own authorized account. Keep GEMINI_MODEL=gemini-3.5-flash-lite and GEMINI_PROMPT_VERSION=v2. Without a key capture remains available. |
| Dashboard | Use the Next.js launcher for one-time setup of LEADFLOW_DASHBOARD_PASSWORD and LEADFLOW_SESSION_SECRET. Keep LEADFLOW_API_URL=http://127.0.0.1:8000 for local use. |
| Optional overrides | [Template](.env.example) lists timeouts, action enablement, messaging limits, timezone, polling and queue location. Protect the queue directory and keep its key stable. |

1. Follow [Supabase setup](docs/supabase.md) to create a project, download the CA certificate and let the migrations create the backend role. On a fresh database use **Apply all five migrations once** in timestamp order from CRM through actions. Run as migration administrator with stop-on-error. Existing deployments should use the upgrade sections.
2. Use the restricted login for the app. For a new checkout let the setup script create .env from .env.example with a generated queue key. Set the database connection there and run the connectivity probe in [Configure and verify](docs/supabase.md#configure-and-verify-the-backend). Generate separate API secrets in .env.local using the [capture guide](docs/capture.md). Avoid copying blank settings over configured values. Keep credentials out of Git, screenshots and browser code.
3. Start each process from the checkout root. Restart after configuration changes.

**Terminal 1 · FastAPI**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

**Terminal 2 · Next.js**

Install dependencies once with `npm --prefix frontend ci`. Start the [operator workspace](http://127.0.0.1:3000/login) from the project root.

```powershell
.\.venv\Scripts\python.exe -m frontend.scripts.local
```

**Streamlit fallback**

If you already configured the password in the root environment file, run just the final command. Otherwise set a temporary password in the same PowerShell session.

```powershell
$env:LEADFLOW_DASHBOARD_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose a separate dashboard passphrase' -AsSecureString)).Password
if ($env:LEADFLOW_DASHBOARD_PASSWORD.Length -lt 12) { throw 'Use at least 12 characters' }
.\.venv\Scripts\python.exe -m streamlit run dashboard/main.py --server.address 127.0.0.1 --server.port 8501
```

Enter the same passphrase at [127.0.0.1:8501](http://127.0.0.1:8501). Keep it different from both API keys. If the login box is missing, check the root settings and terminal overrides before restarting Streamlit.

**Terminal 3 · Optional continuous worker**

```powershell
.\.venv\Scripts\python.exe -m app.worker run
```

This processes **all due jobs** on the configured CRM. Use `.\.venv\Scripts\python.exe -m app.worker once` for one pass. For a scoped demo, leave both worker modes stopped and choose **Process due simulations** for the selected lead. This respects the due time. Stop servers with Ctrl+C.

| Endpoint | Expected result |
| --- | --- |
| [GET /](http://127.0.0.1:8000/) | Service name, version and documentation path |
| [GET /health](http://127.0.0.1:8000/health) | HTTP 200 and `{"status":"ok"}` for a live process |
| [GET /docs](http://127.0.0.1:8000/docs) | Swagger UI |
| [GET /openapi.json](http://127.0.0.1:8000/openapi.json) | Machine-readable response schemas |


## Try an enquiry

In Swagger **Authorize**, enter the raw webhook key under `webhook` or CRM key under `crm`. Both use X-API-Key. Use one scope at a time on a trusted local machine. The Streamlit server supplies keys automatically.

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


Paste [Instagram DM](examples/instagram.json), then [website form](examples/website.json) into the matching POST bodies on an isolated CRM. Repeat the unchanged form to demonstrate replay. Use the returned lead ID and [reply](examples/reply.json) with the matching conversation. [PowerShell requests](docs/capture.md) include headers. New eligible submissions can consume Gemini quota.

For a recorded walkthrough use **Lead CRM** and saved synthetic records. For a future interactive test choose **Simulator** and one preset per fresh identity. Hot · website build should offer a consultation, Warm · planning schedules follow-up and Cold · unrelated service parks. Human assistance should open review. Opt-out should suppress pending delivery. See [demo steps](docs/demo.md) and [dashboard guide](docs/dashboard.md).

## Phase 5 scoring and routing

[One-page rubric](docs/scoring_rubric.md) · [Swagger and live verification](docs/phase5.md) · [LangGraph diagram](docs/architecture.md#phase-5-langgraph)

With Gemini configured, the authenticated webhooks and reply endpoint run a single graph. Python computes a repeatable score from grounded evidence and the [versioned configuration](app/scoring_v1.json). The model has no control over weights, thresholds or actions. Scores of 75 and up are Hot, 40–74 Warm and below 40 Cold. Review is independent of grade so a promising but uncertain enquiry stays visible to a human. Confidence is heuristic. Demo budget cutoffs are internal assumptions only.

Read score, classification and confidence on GET /leads/{lead_id}. Inspect qualification.workflow for the breakdown, evidence labels, routing decision and timestamps. Use qualification.effective_route for the current intent after a clarification deadline. Activities preserve the earlier decision and private supporting quotes. Existing records are scored on a new eligible event. Phase 6 consumes these intents.

Revision 1.1 checks explicit opt-outs before Gemini, excludes negated signals and routes no-purchase statements to review even when the remaining score is Hot. Exact quoted budgets use the same criteria as form values. Newer event times protect existing facts from late submissions. See [acceptance retest](docs/phase5.md#acceptance-retest).


## Phase 7 security and recovery

[Threat model and operator recovery](docs/security.md) · [Verification and limitations](docs/phase7.md) · [Trust boundaries](docs/architecture.md)

Use a single local API process and one protected recovery queue shared with the worker. No additional hosted migration, credentials or paid service is required. Configure the per-minute budgets and body ceiling in [.env.example](.env.example). Authenticated payloads require JSON. HTTP 429 includes Retry-After. Treat all customer fields as untrusted. The model has no action permissions.

The CRM key protects GET /errors and POST /errors/{error_id}/retry or /resolve. These operate on the oldest local item and cannot force delivery. Pause the worker during recovery. Queue backlog blocks delivery. The team key does not identify individual operators.


[Actions, schedules and takeover](docs/phase6.md) · [Qualification and repair](docs/qualification.md) · [Database recovery](docs/supabase.md)

## Phase 9 evaluation · full live benchmark complete

The [protocol and commands](docs/evaluation.md) cover the frozen 50-case dataset, the isolated local PostgreSQL database and the approval gate for the full live comparison. The [full report](docs/phase9_results.md) and [interactive case review](evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/review.html) cover 50 cases per prompt. V2 achieved 30/31 correct grades and V1 achieved 26/31. Provider failures explain all missing grades. The existing V2 default remains unchanged. The [pilot](docs/phase9_pilot.md) is reported separately.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_evaluation.py -q
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --prompt both --output .tools\mock-runs
```

The Streamlit Evaluation page reads and checks run artifacts under evaluation/runs. The approved benchmark is complete. The earlier pilot is a separate partial run. The credential-free command above keeps test artifacts separate. No hosted CRM or credentials are needed for the mock runner.


| Saved result | V1 | V2 |
|---|---:|---:|
| Classification accuracy, 31 eligible | 83.87% | 96.77% |
| Hot recall | 81.82% | 90.91% |
| Extraction | 78.86% | 89.85% |
| Routing | 86.79% | 96.23% |
| Critical violations | 0 | 0 |
| Mean latency | 5.85 s | 8.20 s |
| Observed paid equivalent per variant | $0.0166 | $0.0224 |

V2 recovered one more Hot lead. Provider failures left five V1 and one V2 grades missing. Both got 26/26 on common successful graded cases. Usage was missing on 59/139 attempts. Costs are incomplete estimates, never bills. See [live reproduction prerequisites](docs/evaluation.md) before considering a separately approved quota-consuming run. For read-only inspection open the downloaded review.html locally or select the complete run under Evaluation.

## Final frontend and security checks

See the [acceptance record](frontend/PARITY.md) and [test instructions](frontend/README.md#contract-maintenance-and-verification). Run these from the repository root with dependencies installed. The production build must precede the Node tests.

```powershell
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
npm --prefix frontend test
npm --prefix frontend audit --omit=dev
.\.venv\Scripts\python.exe -m pytest -q frontend/tests/test_local.py
```

The saved V2 run reached 96.77% classification accuracy over 31 eligible scenarios, 90.91% Hot recall, 89.85% extraction accuracy and 96.23% routing correctness with zero observed critical safety failures. Usage was reported for 43 of 66 requests. Paid-tier equivalents only cover reported samples. See the [report](docs/phase9_results.md) for provider failures and comparison limits.

## Reproduce the Phase 9 regression checks

Run the 307 credential-free tests with `.\.venv\Scripts\python.exe -m pytest tests -q -m "not postgres"`. The test repository uses in-memory SQLite. To include the 133 PostgreSQL cases, follow the [disposable database instructions](docs/supabase.md#integration-tests), set LEADFLOW_TEST_DATABASE_URL in the test process, then run `.\.venv\Scripts\python.exe -m pytest tests -q -W error`. Without that variable the PostgreSQL cases skip. Do not point the full suite at the hosted CRM because integration tests persist fixtures.

All 440 tests passed on both Python 3.12.16 and 3.13.5 using PostgreSQL 19. The automated suite uses mocked Gemini responses. The [Phase 6 live run](docs/phase6.md#verification) covers seven synthetic leads. An earlier [live smoke test](docs/phase5.md) covered five initial enquiries. The revision 1.1 retest verified ten events across eight synthetic leads on Supabase.


## Limits and next steps

English keyword rules can miss multilingual cues. A ten-digit mobile starting in 6–9 assumes India. Names alone never link leads. Two clarification questions limit friction. A 24-hour deadline needs worker processing. Shared operator access, process-local throttling and single-host recovery suit a local demonstration. Prioritize individual permissions, distributed limits, broader evaluation and verified channel integrations before production.

ChatGPT assisted planning. Codex helped implement, test and document the system. Review the [AI disclosure](docs/ai_usage.md), [acceptance history](DEVELOPMENT_PLAN.md) and [compliance review](docs/compliance.md).
