# LeadFlow AI

LeadFlow AI is a Prewise Digital take-home project for qualifying technology services enquiries. **Phase 4 is implemented.** The FastAPI service captures simulated Instagram and website enquiries, stores their supplied facts in PostgreSQL and links replies to a conversation. Metadata and health remain public. Capture and CRM operations require separate API keys. Gemini qualifies captured messages when configured. Scoring and delivery are pending.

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

## Reproduce the Phase 4 checks

Run the 81 credential-free tests with `.\.venv\Scripts\python.exe -m pytest -q -m "not postgres"`. The test repository uses in-memory SQLite. To include the 44 PostgreSQL cases, follow the [disposable database instructions](docs/supabase.md#integration-tests), set LEADFLOW_TEST_DATABASE_URL in the test process, then run `.\.venv\Scripts\python.exe -m pytest -q -W error`. Without that variable the PostgreSQL cases skip. Do not point the full suite at the hosted CRM because integration tests persist fixtures.

All 125 tests passed on both Python 3.12.16 and 3.13.5 using PostgreSQL 19. The automated suite uses mocked Gemini responses. A separate [live smoke test](docs/qualification.md) persisted two synthetic enquiries on Supabase.

## Planned work

Phases 5–10 cover scoring, outreach, reliability, an optional dashboard and evaluation. The hosted Supabase CRM is configured locally. The qualification workflow has no automated delivery.

PostgreSQL constraints protect against concurrent duplicates. LangGraph will coordinate replies and pauses. Python will enforce scoring and action rules. Simulated delivery keeps synthetic demonstrations repeatable and avoids contacting customers. The two-question maximum limits friction. An unanswered clarification expires after 24 hours for future conservative scoring. Both defaults require evaluation.

[Architecture and diagram](docs/architecture.md) · [Acceptance plan](DEVELOPMENT_PLAN.md) · [Requirement mapping](docs/requirements_traceability.md) · [AI assistance disclosure](docs/ai_usage.md)
