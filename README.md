# LeadFlow AI

LeadFlow AI is a Prewise Digital take-home project for qualifying technology services enquiries. **Phase 2 is implemented and tested locally.** The backend can persist synthetic CRM records in Supabase PostgreSQL. The web API still exposes only service information and liveness and runs without credentials. Hosted setup is optional for local unit tests.

## Run the current service

Use PowerShell from the independent project folder. Python 3.12 and 3.13 are supported. For a fresh checkout, create an environment once with either installed Python version.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
```

With the environment prepared, run the tests and server.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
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

## Phase 2 persistence

See [manual Supabase setup, migrations, integration tests and recovery](docs/supabase.md). The private schema uses a dedicated PostgreSQL login. Remote connections require TLS certificate verification. The application does not need service-role API keys.

Use app.persistence.save with a typed app.domain.Command and Settings for a durable write. Use repository(settings).get and .history for reads. The event ID must remain stable on retry. Internal changes require a lead ID and a new operation ID. No HTTP lead endpoint has been added.

Email is lowercased and trimmed without removing aliases. Ten-digit mobile numbers starting with 6–9 assume India (+91) for this demo. Other numbers require an explicit international prefix. Names never establish identity. Conflicts create a human review without changing either lead. Unknown fields remain null. Updates omit nulls and preserve known facts.

Run credential-free tests with `.\.venv\Scripts\python.exe -m pytest -q -m "not postgres"`. The test double runs SQLite in memory. PostgreSQL tests skip without LEADFLOW_TEST_DATABASE_URL. The Phase 2 release passed all 34 tests on Python 3.12.16 and 3.13.5, including 20 credential-free tests and 14 integration tests against disposable local PostgreSQL 19.

## Planned work

Phases 3–10 cover simulated Instagram and website capture, Gemini extraction, scoring, outreach, reliability, an optional dashboard and evaluation. The hosted Supabase CRM is configured locally. Model integration, lead routes and delivery are pending.

PostgreSQL constraints protect against concurrent duplicates. LangGraph will coordinate replies and pauses. Python will enforce scoring and action rules. Simulated delivery keeps synthetic demonstrations repeatable and avoids contacting customers. The proposed two-question maximum limits friction. A proposed 24-hour timeout lets incomplete leads progress conservatively. Both defaults require evaluation.

[Architecture and diagram](docs/architecture.md) · [Acceptance plan](DEVELOPMENT_PLAN.md) · [Requirement mapping](docs/requirements_traceability.md) · [AI assistance disclosure](docs/ai_usage.md)
