# Supabase setup and recovery

Phase 2 uses psycopg over PostgreSQL. The FastAPI service still starts without credentials. Only run the following provisioning steps when you choose to create a project. Use synthetic data and an empty project. The migrations create a database role and schema and intentionally fail if those names already exist.

## Existing LeadFlow deployment

All five migrations are already registered on the configured hosted project. Skip provisioning and use `python -m app.persistence verify` from the configured environment. Select the leadflow schema in Table Editor to see the nine tables. The local database connection references runtime/supabase-root.crt relative to the repository root. The queue key is a separate Fernet key. Never replace it with a Supabase API key.

## Create a project manually

1. Sign in to [Supabase](https://supabase.com/dashboard). Select New project, choose your organization, enter a name such as leadflow-dev, generate a strong database password and save it in a password manager. Select the region and review the plan before choosing Create project. Wait until the database is ready.
2. Open Connect. Use the direct connection on port 5432 if IPv6 is available. Otherwise choose Session pooler on port 5432. Copy the exact hostname, database name and administrator username. For the pooler the administrator is postgres.PROJECT_REF. Avoid transaction pooling for setup.
3. From Database settings download the server root certificate and save it as `$HOME\supabase-root.crt`. Keep the leadflow schema out of the Data API exposed schema list. No API keys are required.
4. Install the PostgreSQL client tools if needed. Confirm `psql --version` works in PowerShell. Open the independent repository root.

## Upgrade an existing Phase 2 installation

Skip this step if capture_events is already applied. Otherwise, with the administrator connection described below, apply only the new file using `psql -W -d $admin -v ON_ERROR_STOP=1 -1 -f supabase/migrations/20261216160403_capture_events.sql`. No new grants are required. Existing event rows keep null capture columns.

## Upgrade from Phase 3

If qualification is absent from migration history, apply only the new file after capture_events. Use the administrator connection below and run `psql -W -d $admin -v ON_ERROR_STOP=1 -1 -f supabase/migrations/20261216170624_qualification.sql`. It adds five nullable columns across leads, webhook_events and audit_logs. It preserves existing RLS and privileges. Earlier rows stay unqualified until processed.

On an existing Phase 5 database, apply only [the actions migration](../supabase/migrations/20261217061939_actions.sql) in one transaction after [preflight](phase6_migration.md). Skip this on the configured project.

## Apply all five migrations once on a fresh installation

Replace HOST and ADMIN below with the dashboard values. The database name defaults to postgres. Enter the admin password at the hidden prompt. The single transaction includes all five files. Stop on any error and inspect the cause before retrying.

```powershell
$env:PGSSLMODE = 'verify-full'
$env:PGSSLROOTCERT = "$HOME\supabase-root.crt"
$admin = 'host=HOST port=5432 dbname=postgres user=ADMIN'
psql -W -d $admin -v ON_ERROR_STOP=1 -1 -f supabase/migrations/20261216154715_crm.sql -f supabase/migrations/20261216154724_backend_access.sql -f supabase/migrations/20261216160403_capture_events.sql -f supabase/migrations/20261216170624_qualification.sql -f supabase/migrations/20261217061939_actions.sql
if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
psql -W -d $admin
```

At the psql prompt run the following. Set a separate random password for the backend when prompted twice. The query should list nine tables, all with rowsecurity true.

```sql
\password leadflow_backend
select tablename, rowsecurity from pg_tables where schemaname='leadflow' order by 1;
\q
```

This manual installation does not write Supabase CLI migration history. Record all five filenames for this project and reconcile history before using CLI deployment. Do not apply these files twice. The first file uses SET LOCAL and requires a transaction. Schema ownership remains with the migration administrator.

## Configure and verify the backend

If `.env.local` already contains a generated queue key, skip the following creation step and edit LEADFLOW_DATABASE_URL in that file. Settings in `.env.local` override `.env`. For a fresh checkout without either file, run the following once from the repository root with the locked environment installed. This creates an ignored .env with an encryption key generated locally. If you have an existing .env, preserve it and add missing settings manually. Keep the same key while any encrypted entries remain.

```powershell
if (Test-Path .env) { throw 'Preserve the existing .env' }
$key = .\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
if ($LASTEXITCODE -ne 0) { throw 'Key generation failed' }
(Get-Content .env.example) -replace '^LEADFLOW_QUEUE_KEY=$', "LEADFLOW_QUEUE_KEY=$key" | Set-Content -Encoding utf8 .env
Remove-Variable key
```

Edit LEADFLOW_DATABASE_URL in the active local file. Use one line, the downloaded certificate's absolute path with forward slashes, the backend password and the dashboard host. This example uses libpq keyword syntax. Use a password manager to generate a long alphanumeric password to avoid quoting issues.

```dotenv
LEADFLOW_DATABASE_URL="host=HOST port=5432 dbname=postgres user=leadflow_backend password=BACKEND_PASSWORD sslmode=verify-full sslrootcert='C:/Users/USERNAME/supabase-root.crt'"
```

For the session pooler replace the username with `leadflow_backend.PROJECT_REF`. Keep admin credentials out of .env. Restrict the file and runtime directory to the backend OS user. Never send the DSN or encryption key to clients.

```powershell
.\.venv\Scripts\python.exe -m app.persistence verify
```

Expected output is `Backend role verified. All nine CRM tables have RLS enabled. Capture and qualification columns available.` This read-only check also probes the leads table. The HTTP health endpoint checks only the web process.

## Integration tests

Use a separate disposable PostgreSQL cluster or Supabase test project. Apply all five files in order as above and configure a dedicated backend login. Tests create synthetic records and leave them for inspection. They never reset a schema. Do not use the development or production database. Plain PostgreSQL can use the same migration procedure without Supabase roles. TLS is mandatory for remote connections. A local-only test server may use a loopback hostname without TLS.

In a fresh PowerShell session at the repository root, enter the test DSN when prompted. The explicit test variable is read only from the process environment.

```powershell
$env:LEADFLOW_TEST_DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host 'Disposable backend DSN' -AsSecureString)).Password
try {
    .\.venv\Scripts\python.exe -m pytest -q -m postgres -W error
} finally {
    Remove-Item Env:LEADFLOW_TEST_DATABASE_URL
}
```

The integration fixture checks the role and RLS before use. Tests exercise real rollback, advisory and row locks, simultaneous claims, action collisions and opt-out. SQLite cannot validate these PostgreSQL semantics.

## Recover after a database outage

Use `app.persistence.save(command, settings)` for durable writes. DatabaseUnavailable returns a queued result only after encrypted local storage succeeds. Direct repository calls propagate failures. Preserve runtime/fallback.sqlite3 and the original encryption key. After reconnecting, pause writes and run the following until pending reaches zero.

```powershell
.\.venv\Scripts\python.exe -m app.persistence replay
```

One call acknowledges up to 50 items. Stop if the database fails again. A blocked count requires operator review. Inspect only IDs and attempts with a local SQLite tool. Restore the correct key before resetting a wrong-key row with a parameterized update of blocked to 0 by ID. Never reset an invalid command blindly. Use a corrected command with a new event ID after investigating the state conflict. Keep a backup before any manual repair. Replay is local to one host and does not guarantee ordering versus concurrent live writes. Resolve pending opt-outs before any future delivery worker starts.

## Supabase references

See the official [connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres), [role guide](https://supabase.com/docs/guides/database/postgres/roles), [Data API security guide](https://supabase.com/docs/guides/api/securing-your-api) and [RLS guide](https://supabase.com/docs/guides/database/postgres/row-level-security).
