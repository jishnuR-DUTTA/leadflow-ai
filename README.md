# LeadFlow AI

LeadFlow AI is a Prewise Digital take-home project for qualifying technology services enquiries. **Phase 1 is complete.** The current service exposes metadata and process health. It accepts no lead data and requires no credentials.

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

FastAPI derives OpenAPI responses from Pydantic models. Pydantic Settings validates LEADFLOW_ENV at startup. The default is local. Other accepted values are test, staging and production. Process variables override an optional .env in the working directory. Leave the provider placeholders in .env.example blank. Never commit private configuration.

requirements.txt pins direct runtime dependencies. requirements-dev.txt adds the test client and pytest. The development lock pins both sets and transitive packages. After an intentional dependency change, regenerate with `uv pip compile --universal --python-version 3.12 --no-header requirements-dev.txt -o requirements-dev.lock` and test both interpreters.

## Planned work

Phases 2–10 cover CRM storage, simulated Instagram and website capture, Gemini extraction, scoring, outreach, reliability, an optional dashboard and evaluation. No database, model, lead routes or messaging integrations have been implemented.

PostgreSQL constraints will protect against concurrent duplicates. LangGraph will coordinate replies and pauses. Python will enforce scoring and action rules. Simulated delivery keeps synthetic demonstrations repeatable and avoids contacting customers. The proposed two-question maximum limits friction. A proposed 24-hour timeout lets incomplete leads progress conservatively. Both defaults require evaluation.

[Architecture and diagram](docs/architecture.md) · [Acceptance plan](DEVELOPMENT_PLAN.md) · [Requirement mapping](docs/requirements_traceability.md) · [AI assistance disclosure](docs/ai_usage.md)
