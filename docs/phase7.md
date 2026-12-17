# Phase 7 acceptance report

The independent main checkout and remote both pointed to Phase 6 commit 4c4db1ee52acea5a07719f91b15411b8b59a063d at entry. Its prior acceptance run passed 323 tests per interpreter. This change retains the Phase 6 providers, workflows, five hosted migrations, prompt files and scoring policy. See [security and recovery](security.md) for the threat model, operating limits and production recommendations.

## Acceptance matrix

| Mandatory criterion | Result | Evidence |
| --- | --- | --- |
| Existing functionality | PASS | All 323 prior cases retained. The backoff test supplies zero jitter to check the original base schedule. |
| Injection cannot directly change scores or execute actions | PASS | 17 adversarial message cases, supplied-field attack, unsupported amount, inventory control and live guarded reply. Schema and deterministic policy remain independent of preflight. |
| Unauthorized operations rejected | PASS | OpenAPI route walk with missing, invalid and swapped keys, duplicate headers and webhook attempts at CRM controls. |
| Rate and input limits | PASS | Five request budgets, provider ceiling, forged forwarded address, JSON, streamed body, types, timestamps and identifiers. |
| Secret handling | PASS | Repository and reachable Git scan, ignored runtime files, empty credential placeholders, redacted failure and header tests. Scans are heuristic. |
| Sensitive data | PASS | Credential-bearing message withheld from new history, masked queue identifiers, private CRM contact data, sanitized audit and error responses. |
| Safe Gemini fallback | PASS | Empty, malformed and ungrounded output, timeout, provider guidance, quota and auth tests. First valid live extraction followed two temporary failures. |
| Durable CRM failure handling | PASS | Injected attempt audit and projection failures, constraint handling, encrypted outage replay, duplicate coalescing, verified reconciliation and bounded retries. |
| Action retry safety | PASS | Rollback after simulated delivery and reservation, duplicate confirmation, terminal failures and restart. |
| Concurrent operations | PASS | Real disposable PostgreSQL tests for competing claims, cross-channel matches, distinct replies, same-slot contention and state changes between selection and lock. |
| Opt-out and takeover | PASS | Queue hold, cross-channel stop, active review, re-consent, message limits and operator controls. |
| Structured traceability | PASS | Live qualification trace matched decision and invitation. Usage availability, model, prompt, validation, timings, retry count, flags and action identifiers recorded. |
| Regression and security suites | PASS | 393 cases per supported Python version. The 261 credential-free and 132 disposable PostgreSQL cases include 70 new Phase 7 tests. |
| Limited hosted smoke | PASS | Fresh synthetic lead, actual Gemini and Supabase, duplicate replay, simulated invitation, adversarial booking attempt and stop. |
| Documented limitations | PASS | [Runbook](security.md), [workflow](architecture.md) and [traceability](requirements_traceability.md). |

## Findings and verification

The audit found missing body and request budgets, fixed provider delays, limited queue visibility, and a gap in releasing a claim after pre-projection failure. The new ingress layer, provider retry policy, local recovery API and token-guarded recovery address these. The existing API-key scopes, strict schema, row locks, unique keys, simulation providers, message cap and review controls were reused.

The runtime exposed 22 OpenAPI paths, including two public service paths and 20 protected operations. An additional production-mode TestClient check returned 403 for the local-only action trigger with a valid CRM key. The repository scan checked 79 current project files, 182 distinct reachable Git blobs, known local credential values, common token patterns and private file exclusions. It found no matching credentials. No history was rewritten. The first Python 3.13 run reported a teardown warning from the queue test's SQLite handle. The test now closes that connection explicitly.

The hosted project retained five migrations, nine RLS-enabled tables, nine backend policies and 24 backend table grants. The backend cannot bypass RLS. Public, anonymous, authenticated and service-role table grants in the private schema totalled zero. No security-definer functions were found there. Sixteen unique indexes include the identity, webhook, action and active simulation keys. Security advisor returned no findings. The performance advisor reported an unused index on the development workload. No hosted schema changes were made.

The first hosted cohort p7-b4c86fde1d4d exposed an overly broad detector matching “invent” in “inventory”. It stopped before Gemini and remains a synthetic review. The detector now requires word boundaries. The fresh cohort p7-15eaa8b7013f scored 100 with gemini-3.5-flash-lite v2. Two transient failures preceded the valid SDK response. The successful attempt took 1,015 ms and reported 416 prompt tokens and 131 candidate tokens. Usage was unavailable for the two failed attempts. These are per-attempt figures. The run recorded one simulated invitation, two guarded turns, no booking and no pending action for the new lead. No real messages or calendar events were created.

The hosted smoke used FastAPI TestClient and scoped worker calls. Fault injection and load races ran only against doubles and disposable PostgreSQL. No live disruption, production load test, distributed rate-limit test, individual-operator identity check or classification accuracy evaluation was performed. Credential and language patterns can miss unseen variants. The API and worker share one local queue. An unresolved head item can pause the entire site's delivery. Use the recovery guide before resuming.

## Reproduction

From PowerShell in the configured checkout, use Python 3.12 in .venv and 3.13 in .venv313. Install requirements-dev.lock into each fresh environment. The PostgreSQL cases require a [separate disposable backend](supabase.md#integration-tests). Do not enter the hosted development DSN for the automated suite.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
.\.venv\Scripts\python.exe -m pytest -q -m "not postgres" -W error
$env:LEADFLOW_TEST_DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host 'Disposable backend DSN' -AsSecureString)).Password
try {
    .\.venv\Scripts\python.exe -m pytest -q tests/test_security.py -W error
    .\.venv\Scripts\python.exe -m pytest -q -W error
    .\.venv313\Scripts\python.exe -m pytest -q -W error
} finally {
    Remove-Item Env:LEADFLOW_TEST_DATABASE_URL
}
```

The following independent live check consumes Gemini quota and persists a new synthetic lead. Stop continuous workers first. It uses the configured development CRM.

```powershell
.\.venv\Scripts\python.exe -m app.persistence verify
.\.venv\Scripts\python.exe -m tests.live_phase7
```

Start the API and worker in separate terminals from the project root. The worker processes all eligible rows in the configured CRM. Use the existing scoped Swagger operation for isolated demonstrations.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
.\.venv\Scripts\python.exe -m app.worker run
```

Recommended commit after review — `feat: harden lead ingestion, guardrails and failure recovery`.

## Created files

- [app/security.py](../app/security.py)
- [docs/phase7.md](../docs/phase7.md)
- [docs/security.md](../docs/security.md)
- [tests/live_phase7.py](../tests/live_phase7.py)
- [tests/test_security.py](../tests/test_security.py)

## Modified files

- [.env.example](../.env.example)
- [DEVELOPMENT_PLAN.md](../DEVELOPMENT_PLAN.md)
- [README.md](../README.md)
- [app/action_api.py](../app/action_api.py)
- [app/actions.py](../app/actions.py)
- [app/api.py](../app/api.py)
- [app/capture.py](../app/capture.py)
- [app/config.py](../app/config.py)
- [app/crm.py](../app/crm.py)
- [app/error_queue.py](../app/error_queue.py)
- [app/gemini.py](../app/gemini.py)
- [app/main.py](../app/main.py)
- [app/qualification.py](../app/qualification.py)
- [app/qualification_store.py](../app/qualification_store.py)
- [app/schemas.py](../app/schemas.py)
- [app/worker.py](../app/worker.py)
- [app/workflow.py](../app/workflow.py)
- [docs/ai_usage.md](../docs/ai_usage.md)
- [docs/architecture.md](../docs/architecture.md)
- [docs/capture.md](../docs/capture.md)
- [docs/phase5.md](../docs/phase5.md)
- [docs/phase6.md](../docs/phase6.md)
- [docs/qualification.md](../docs/qualification.md)
- [docs/requirements_traceability.md](../docs/requirements_traceability.md)
- [docs/supabase.md](../docs/supabase.md)
- [tests/test_qualification.py](../tests/test_qualification.py)
