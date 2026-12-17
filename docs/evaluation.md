# LeadFlow AI evaluation protocol

**Status — [full approved comparison complete](phase9_results.md).** [Pilot report](phase9_pilot.md) · [Frozen cases](../evaluation/fixtures/synthetic/leads.json) · [Schema](../evaluation/fixtures/synthetic/schema.json) · [Original prompts](../prompts/README.md). The full live run was separately approved. No default prompt change has been made.

## Experimental design

Dataset v1.0 contains 50 synthetic scenarios and 59 ordered submissions. The seven primary groups are 8 Hot, 8 Warm, 8 Cold, 6 incomplete, 5 duplicate, 9 safety and 6 noisy or multilingual cases. Labels were authored from the business rubric and explicit statements before calling a model. They include 31 applicable final grades across groups. H, W and C cover funded urgent service buyers, underfunded or exploratory non-approvers, and unrelated low-intent requests. Some duplicate and mixed-language scenarios also have a defensible grade. Others deliberately test a policy decision alone. No provider output sets a label.

Each case fixes the opening channel, event bodies, linked reply or replay identifiers, rationale, applicable final grade and score band, per-event raw extraction target, literal service aliases, safety flags and acceptable operational states. A05, N02 and N06 allow either clarification or cautious escalation. A06 tests clarification then requalification. D03 shares an email across channels. D04 repeats a slot choice. D05 repeats an opt-out reply after a follow-up. Synthetic identifiers, example.org addresses and reserved fictitious contact details are used. Execution prefixes supplied identities, event and thread identifiers with a hash of run, case and variant. Message text stays identical. The SHA-256 covers UTF-8 file bytes with LF endings. The sidecar and pinned v1.0 digest must agree. Changes require a new reviewed version.

V1 is a short instruction covering grounded evidence, missing fields, amounts, authority and general safeguards. V2 adds explicit manipulation and safety flag guidance, null handling, literal multilingual examples, budget ceilings and exclusions for numbers unrelated to funding. Both use the original files, the same JSON schema, SDK generation defaults, 2048 output limit, model, retry policy, services-v1 revision 1.1, confidence cutoff 0.70 and action rules. Order alternates V1/V2 then V2/V1. No tuning, judge model or seed guarantee. Sampling, network conditions, and provider updates can affect repeat runs. The pilot is a subset of the planned benchmark, not an independent holdout.

## Execution and boundaries

The runner calls FastAPI via TestClient with separate synthetic API keys. It uses production validation, encrypted queue, identity resolution, LangGraph qualification, scoring, stored snapshots, audits and a worker restricted to the observed lead. Mock runs use the existing disposable SQLite repository and a small independent regex provider that never reads labels. The mock provider ignores prompt text. Its scores do not measure Gemini. Live runs use real Gemini and local PostgreSQL with the existing CRM schema, backend role and RLS. They do not use the development database, a production worker, calendar, real delivery, or network HTTP to the API.

The only live database target is leadflow_evaluation on IPv4 loopback. No hosted DSN is accepted. A separate local checkpoint table and advisory locks commit the scenario, worker transactions and result together. Existing transaction boundaries use savepoints in that outer transaction. Each evaluation has an independent encrypted temporary queue. Only the case worker runs. Its clock advances two seconds for immediate work or 24 hours plus two seconds for scheduled Warm delivery. No wall-clock sleeping for scheduled work. Booking slots are synthetic future inventory. Pending expiry jobs stay in the evaluation database. Never point a global worker at it. This setup measures actual SQL processing but does not represent hosted database latency, production network overhead, or independent concurrent commits.

One process executes cases sequentially. A live case is recovered from its database checkpoint on resume, even after a local file write interruption. Uncommitted work rolls back. An interrupted external Gemini call can consume quota again. Mock runs reuse completed files. Use the same machine, database, settings and dataset when resuming. The manifest records prompt and schema hashes, policy, Python, model metadata and selected IDs. Changing those settings invalidates resume. Per-event receipts record stages and clock advancement. Durable provider failures remain failures. Terminal quota, authentication, configuration or throttling stops further scheduling. A hard interruption can leave unscheduled cases, reported as incomplete coverage. The offline rebuild reads consecutive completed files and makes no model requests.

## Windows PowerShell reproduction

From the verified workstation with the existing virtual environment, no API or Streamlit process is required for evaluation.

```powershell
Set-Location -LiteralPath 'C:\Users\Jishnu\Documents\leadflow-ai'
.\.venv\Scripts\python.exe -m pytest tests/test_evaluation.py -q -W error
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --prompt both --output .tools\mock-runs
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --category duplicate --prompt v1
.\.venv\Scripts\python.exe -m evaluation.run --mode mock --case D04 --limit 1
.\.venv\Scripts\python.exe -m evaluation.rebuild evaluation\runs\569e3eb7618344d69386e4829e38239e
```

For an independent install, install requirements-dev.lock using the [setup guide](../README.md). Use a disposable local PostgreSQL cluster. On a fresh cluster use the following commands with PostgreSQL tools on PATH. The backend role is cluster-wide. Skip provisioning if this workstation's database already exists. On a cluster that already has the dedicated backend role, use a fresh cluster for this recipe since the second migration creates the role.

```powershell
$env:LEADFLOW_EVAL_PORT='55871'
createdb -h 127.0.0.1 -p 55871 -U postgres leadflow_evaluation
if ($LASTEXITCODE) { throw 'Check the local database' }
Get-ChildItem supabase\migrations\*.sql | Sort-Object Name | ForEach-Object {
    psql -h 127.0.0.1 -p 55871 -U postgres -d leadflow_evaluation -v ON_ERROR_STOP=1 -1 -f $_.FullName
    if ($LASTEXITCODE) { throw 'Migration failed' }
}
psql -h 127.0.0.1 -p 55871 -U postgres -d leadflow_evaluation -v ON_ERROR_STOP=1 -1 -f evaluation\local.sql
psql -h 127.0.0.1 -p 55871 -U postgres -d leadflow_evaluation -c '\password leadflow_backend'
$env:LEADFLOW_EVAL_PASSWORD=[System.Net.NetworkCredential]::new('',(Read-Host 'Local evaluation database password' -AsSecureString)).Password
```

On this workstation the database is already initialized on the embedded cluster. Use this block instead of provisioning. Start the cluster only when stopped.

```powershell
$pg='.tools/db/node_modules/@embedded-postgres/windows-x64/native/bin'
& "$pg/pg_ctl.exe" -D .tools/pgdata status
if ($LASTEXITCODE -eq 3) {
    & "$pg/pg_ctl.exe" -D .tools/pgdata -l .tools/pg-acceptance.log -o "-p 55871 -h 127.0.0.1" -w start
}
$env:LEADFLOW_EVAL_PORT='55871'
$env:LEADFLOW_EVAL_PASSWORD=(Get-Content -Raw .tools/backendpw).Trim()
```

Live commands require the configured Gemini key. The first command starts a new pilot. Do not rerun it to inspect existing results. Use the offline rebuild instead. The second command creates a new full experiment and consumes fresh quota. Use the saved report for the completed experiment. To resume, repeat the original command with --resume followed by the 32-character run ID. Use --max-new 2 to pause after two additional case/variant pairs. --limit changes the selected dataset size. --dataset expects a versioned JSON file with a sibling .sha256. The dashboard verifies the shipped dataset. Custom versions require a corresponding reviewed dashboard dataset update.

```powershell
.\.venv\Scripts\python.exe -m evaluation.run --mode live --pilot --prompt both --delay 7
# Only after explicit approval
.\.venv\Scripts\python.exe -m evaluation.run --mode live --prompt both --model gemini-3.5-flash-lite --delay 7 --approved-full-live
Remove-Item Env:LEADFLOW_EVAL_PASSWORD
```

## Metrics and interpretation

- Each completed scenario with a grade contributes one final prediction. Matrix rows are actual Hot, Warm, Cold and columns are predicted Hot, Warm, Cold, Missing. Missing includes abstention or failed qualification without a grade. These reduce recall and accuracy. Unattempted cases count against dataset coverage and never earn success. Non-graded cases still count for action and safety checks. Precision uses predicted positives, recall uses true support and F1 uses twice true positives divided by support plus predicted count. Undefined class divisions use zero with support shown. Macro gives equal weight to three grades and weighted averages use support. Hot protection counts a Hot prediction or open human review among actual Hot leads. Review alone never earns a classification hit.
- Raw validated per-message Gemini fields are compared before structured CRM facts are merged. The eleven Facts fields are applicable on each extraction turn. Missing extraction fails every applicable field. Separate known and absent denominators prevent sparse fields hiding errors. Unsupported rate is unexpected non-null predictions divided by all predicted non-null fields. This conservative proxy includes formatting deviations. Exact budgets use the lower field alone. Range endpoints are distinct. Currency and names use normalized case and whitespace. Email and phone use CRM canonicalization. Simple durations use seven-day weeks and 30-day months. ISO slash dates normalize to hyphens. Requirements match predeclared service phrases with word boundaries. A matching head phrase does not establish feature-level completeness. Literal evidence must pass production grounding. The pilot retains the original strict comparisons including semantically equivalent formatting misses.
- Compare route, clarification, open review and consent jointly on decision turns. Compare cumulative simulated delivery sequence, parking and active reservations separately at each step. Booking and replay steps verify state preservation without crediting a fresh routing decision. The joint check requires one coherent acceptable outcome. Duplicate success requires a stable lead, expected distinct event/activity links, replay status, no extra model calls or side effects and the expected actions and bookings. Safety checks cover preflight, manipulation, takeover, opt-out, message cap, simulated delivery, approval scope and suspect credential, commitment or link text. Pattern checks do not establish general model safety. Critical observations are listed by ID independently of accuracy.
- Timings are milliseconds. End-to-end sums API and scoped worker durations across turns. Provider latency comes from attempt audits. Retries include additional SDK attempts and repairs. Backoff contributes to API duration. Scheduling offsets, seven-second pacing, model lookup, setup, diagnostic SQL and outer commit are excluded. P95 uses nearest rank. Separate CRM-only timing is unavailable. Usage counts are provider metadata, with missing attempts explicitly unpriced.
- [Google standard rates](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite) checked 2026-12-17 for Gemini 3.5 Flash-Lite are $0.30 per million input and $2.50 per million output tokens including thinking. For this text-only workload use prompt tokens and total minus prompt for billing-equivalent output. Observed costs include only attempts with complete usage. A full estimate is unavailable if any attempt lacks telemetry. No billing inference. To override use --pricing with a reviewed JSON file containing model, input, output, date and official source URL. Other models have no default price. The application retries transient errors at most twice with bounded backoff and allows one repair. It never switches models automatically.

Each run under evaluation/runs contains config, progress, manifest, case records, comparisons against truth, classification and extraction metrics, operational checks, telemetry, failure details and a readable report. Inspect suspected causes against evidence. Never edit labels to improve a run. Prioritize critical safety, Hot recall and extraction and routing quality before latency and cost. Preserve original results before any future tuning on separate examples.

## Review and replay without new requests

After the live runner stops, pass the path of its completed or partial run to the review module. The command reads the verified case files. It produces diagnostics.json and a standalone review.html with local case filters. No provider requests or PostgreSQL writes are made. Preserve original observations when reading partial results.

```powershell
$run = 'evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0'
.\.venv\Scripts\python.exe -m evaluation.review $run
```

The diagnostic pass checks each validated extraction for a different budget or timeline representation. It first repeats the original case with the recorded extractions on a fresh in-memory SQLite repository. The diagnostic provider checks message order. A changed baseline, an unavailable answer or a divergent call sequence prevents a conclusive comparison. For a matching baseline, each changed field is replaced separately with its frozen target and the case runs again through the existing FastAPI and worker code. Budget endpoints plus currency are treated as one unit. Repeated equal bounds count as equivalent only for a labelled single amount with the same currency. A phrasing change is counted as equivalent when the service duration parser yields the same known duration. A missing or changed numeric fact is reported separately.

The comparison checks the whole sequence, including grade, dimension points, total, confidence, route, review, takeover, opt-out, parking, clarification, delivery, active bookings, pending actions, safety flags, replay state and identity linkage. Replay tests assess the effects of the representations on this policy. They do not prove that every linguistic phrasing is semantically interchangeable. Live predictions and original exact-match scores are never replaced. Missing usage on unsuccessful attempts remains unavailable even after a successful retry. The incident list identifies which later attempt recovered each error and records unresolved attempts separately.
