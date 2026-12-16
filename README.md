# LeadFlow AI

LeadFlow AI will help a technology services team qualify Instagram and website enquiries and decide when a person should take over. Phase 1 runs locally without credentials. It exposes service metadata, a liveness check and interactive API documentation. Lead processing and external integrations are pending.

## Run locally

From this directory in PowerShell, use Python 3.12 or 3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [service information](http://127.0.0.1:8000/), [health](http://127.0.0.1:8000/health) or [Swagger UI](http://127.0.0.1:8000/docs). A healthy process returns `{"status":"ok"}`. This measures liveness only. Stop Uvicorn with Ctrl+C.

Optional local configuration goes in `.env` beside this file. Copy `.env.example` once if needed. LEADFLOW_ENV defaults to local and also accepts test, staging or production. Environment variables take precedence. Leave provider values blank. Only Phase 1 dependencies are installed.

## Design and assumptions

[Architecture and workflow diagram](docs/architecture.md) · [Development plan](DEVELOPMENT_PLAN.md)

Use synthetic data and simulated webhooks so reviewers can replay the same inputs. Log simulated follow-ups and booking requests to avoid contacting real people. The planned clarification limit is two questions per enquiry to limit friction. No reply after 24 hours triggers conservative scoring so incomplete leads do not wait indefinitely. These defaults need evaluation.

## AI assistance

OpenAI Codex reviewed the assignment and planning conversation, generated the initial API, tests and documentation, and ran local checks. The candidate should review the design and update this disclosure as implementation progresses.
