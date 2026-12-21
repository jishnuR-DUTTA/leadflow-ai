# LeadFlow AI · Authenticated Next.js workspace

The workspace supports eight operator pages. See the [feature checklist and test boundaries](PARITY.md). Keep the [Streamlit dashboard](../docs/dashboard.md) available alongside Next.js. Scheduled work still needs the existing Python worker or confirmed manual processing.

[Operator login](screenshots/red-login.png) · [Isolated overview](screenshots/red-home.png) · [Mobile overview](screenshots/red-mobile.png) · [Lead score](screenshots/red-score.png) · [Evaluation](screenshots/red-evaluation.png)

## Local startup

Use Node 22.13+ with npm, and the project's existing Python environment. The tested versions were Node 22.17.1 and npm 11.4.2. Follow [backend setup](../README.md) first. If a Next development server already owns this checkout, stop it with Ctrl+C in its terminal before restarting. Changes to environment variables require a process restart.

Open each PowerShell terminal at the repository root. Start FastAPI only if it isn't already running.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Install packages once on a fresh checkout or after lockfile changes. The Python launcher reads process variables first, then the repository root `.env.local`, then the root `.env`. It forwards only the necessary LeadFlow settings to Node. If the passphrase is missing or invalid, enter a unique passphrase of 12–512 characters at the hidden prompt. Avoid dotenv variable references such as `${NAME}`. The launcher saves this value in the ignored root `.env.local` and generates a separate session secret only when missing or invalid. Keep this plaintext file private. Streamlit can also read the shared dashboard password.

Valid terminal overrides take precedence for that terminal only. They are never copied to disk. Remove an invalid override in PowerShell with `Remove-Item Env:LEADFLOW_DASHBOARD_PASSWORD` or `Remove-Item Env:LEADFLOW_SESSION_SECRET` as applicable. Restarting Next.js clears the active session registry. Sign in again with the saved passphrase. No repeat setup is needed.

```powershell
npm --prefix frontend ci
.\.venv\Scripts\python.exe -m frontend.scripts.local
```

Open [operator login](http://127.0.0.1:3000/login) using that exact host. Enter the same passphrase. Use the sidebar status button to recheck liveness and the top-right sign-out button to revoke the session. The green indicator confirms a successful health read. Login separately verifies CRM access with a one-row read.

## Server settings

The launcher requires no separate frontend secrets file. For a Node-only launch, configure the following in ignored `frontend/.env.local` from [the blank template](.env.example) and run `npm --prefix frontend run dev`. Never copy the entire backend environment. The UI needs neither Gemini nor database credentials. Do not use NEXT_PUBLIC variables or put secrets in next.config.ts.

| Setting | Source and constraints |
|---|---|
| LEADFLOW_API_URL | Existing FastAPI origin. Use http://127.0.0.1:8000 with no trailing slash. Loopback origin and explicit port only |
| LEADFLOW_CRM_KEY / LEADFLOW_WEBHOOK_KEY | Reuse the corresponding distinct backend keys. At least 32 printable, non-space ASCII characters each |
| LEADFLOW_DASHBOARD_PASSWORD | Existing shared operator passphrase or hidden prompt. Must differ from both keys |
| LEADFLOW_FRONTEND_ORIGIN | New trusted origin. Use http://127.0.0.1:3000 for development. HTTPS required in production |
| LEADFLOW_SESSION_SECRET | Persistent separate random secret. The launcher generates 32 random bytes as hex once. For manual configuration generate at least 32 random bytes in a password manager and store as hex |
| LEADFLOW_SESSION_SECONDS | Optional absolute lifetime, default 1800 seconds, maximum 28800. Short lifetimes are useful in isolated tests |
| LEADFLOW_DASHBOARD_TIMEOUT | Optional upper bound in seconds, default 160, maximum 180. Each read is capped at eight seconds |

Use plain HTTP only for development on trusted loopback. The production build requires HTTPS at the public origin and a trusted TLS terminator preserving Host. Keep the internal Next listener private. Running `next start` alone on plain HTTP is insufficient for production login. No hosting or TLS infrastructure is provisioned here.

## Authentication and session boundaries

The operator enters the passphrase over the same origin. POST /api/auth/login compares fixed-length hashes with Node timingSafeEqual, checks CRM access, then issues a fresh encrypted iron-session cookie. A successful login replaces the previous browser session. Five credential attempts per rolling minute share one process-wide budget. Forwarded headers cannot create extra buckets. Rate limiting can temporarily block other operators.

The cookie contains a random identifier. The server separately tracks its digest, absolute expiry and a public cache scope. Cookies are HttpOnly, host-only, SameSite=Strict and Path=/. HTTPS uses Secure and the __Host- prefix. Rotation of credentials or session secret rejects older cookies. Navigation and page rendering check the session on the server. Each backend handler also checks the cookie and matching X-LeadFlow-Session scope. The scope alone grants no access.

POST /api/auth/logout revokes the identifier and expires the cookie. The frontend starts a fresh QueryClient per scope, clears read and mutation caches on logout or expiry, signals other tabs via BroadcastChannel and rechecks navigation after back-forward restoration. No persisted query cache, credentials in browser storage or automatic polling. The shared operator has no individual identity, role separation or per-person audit trail. Session and rate state are in memory on one Node instance. Restarts invalidate sessions. Multi-instance operation would require coordinated storage and rate limits.

## Server adapter

Only allowlisted operation names are accepted under `/api/backend/{operation}`. Every request uses the operator session. POST requests including login and logout require an exact trusted Origin and Host, same-origin browser metadata when supplied, application/json and X-LeadFlow-Request set to 1. Backend calls use fixed relative paths and locally validated UUIDs, filters and pagination. Incoming API keys, URLs and forwarding headers are never forwarded. Redirects fail closed. The adapter chooses the API key. FastAPI remains authoritative for all business rules.

| Method | Operation names | FastAPI scope |
|---|---|---|
| GET | health | No upstream key. Session required by Next |
| GET | leads, lead, activities, booking, leadActions, overview, bookings, audit, actions, reviews, review, errors | CRM |
| POST | reply, assign, resolve, takeover, release, reconsent, processDue, retry, reconcile | CRM |
| POST | instagram, website | Webhook |

Use `id` as a query argument for path identifiers. The adapter substitutes it into the corresponding fixed path. processDue takes lead_id. List operations accept limit and offset where supported. The upstream list is an array with no fabricated total. Use separate pages and stop on a short page. Concurrent changes can shift offset pagination. For empty-body operations supply JSON null. Keep event IDs stable on manual replay. Never use production mutations to test connectivity.

`useRead` and `useWrite` provide typed calls. Query keys include the session scope, operation and parameters. Reads stay fresh for 30 seconds. The adapter retries a network failure, 503 or timeout once for GET. There are no browser retries or automatic POST retries. Successful writes invalidate that scope. A 202 receipt can still mean queued or qualification pending. A timeout leaves a write outcome uncertain. Verify the existing event before retrying.

Responses are private and no-store. Errors map to fixed messages without upstream bodies. 400/422 indicate invalid input, 401 prompts reauthentication, 403 blocks an operation, 404 indicates a missing resource, 409 signals conflict and 429 requires waiting. 500, 502, 503 and 504 cover service errors, mismatched contracts, unavailability and timeout. The CRM key grants team-level access. Treat returned records and every message as sensitive, untrusted input.

## Contract maintenance and verification

Regenerate Pydantic-backed schemas and inferred types offline from the repository root. The script reads create_app().openapi() without calling the database or model. Review the generated diff whenever FastAPI contracts change. The schemas preserve optional fields, nulls, decision flags, evidence and decimal strings. Additional Python validators remain authoritative. Dictionary responses without detailed OpenAPI definitions are manually projected in src/lib/contracts.ts from app/action_api.py, dashboard_api.py, worker.py, handover.py and error_queue.py. Review these projections when those modules change. Conversations use existing activities, booking state and replies.

```powershell
.\.venv\Scripts\python.exe -m frontend.scripts.contracts
npm --prefix frontend run typecheck
npm --prefix frontend run lint
npm --prefix frontend run build
npm --prefix frontend test
npm --prefix frontend audit
```

Build before testing. Node tests create an isolated Next production process with ephemeral credentials and a mock loopback backend. They model TLS termination by supplying the HTTPS origin and cookie explicitly. No real writes are exercised. The separate live smoke check below needs the local launcher running, two existing synthetic leads and an example.org contact on one of the first two pages. It signs in and out using its own session and prints only check labels and status codes. All upstream requests are GET.

```powershell
.\.venv\Scripts\python.exe -m frontend.scripts.verify
```

The [feature checklist](PARITY.md) separates read-only browser checks, disposable write tests and remaining acceptance work. Use the existing Python worker instructions in the root README for scheduled processing.

## Structure

| Path | Responsibility |
|---|---|
| src/app/layout.tsx, icon.svg, globals.css | Shared layout, original LeadFlow mark, local Geist and Tailwind theme |
| src/app/(workspace)/ | Authenticated overview and seven allowlisted pages with route metadata. Unknown sections return 404 |
| src/components/loading.tsx, src/app/error.tsx | Reusable skeleton and recoverable error boundary |
| src/components/shell.tsx | App shell, responsive navigation, breadcrumbs and page finder |
| src/components/ui/ | shadcn/ui source for buttons, cards, dialogs, inputs, labels, skeletons and tables |
| src/components/states.tsx, chart-card.tsx | Page header, status, empty and error views, chart frame |
| src/components/preview.tsx, src/lib/preview.ts | Reusable funnel and tested full-run chart series |
| src/components/overview.tsx, crm.tsx, lead.tsx, simulator.tsx | Cohort metrics, search, lead inspection and capture |
| src/components/threads.tsx, operations.tsx | Replies, consultations, operator queues and recovery |
| src/components/evaluation.tsx, src/server/benchmarks.ts | Prompt comparison and restricted archive reader |
| src/components/shared.tsx, workspace.tsx, src/lib/records.ts, scenarios.ts | Dialogs, tables, session queries, pagination, summaries and drafts |
| src/lib/routes.ts, utils.ts | Shared navigation metadata and class merging |
| components.json, package-lock.json | shadcn configuration and pinned dependency graph |
| src/server/ and src/app/api/ | Server configuration, session checks, upstream requests and route handlers |
| src/lib/contracts.ts and generated.ts | Runtime schemas, typed operations and parameters |
| scripts/ and tests/ | Local launcher, schema generation, live read check and isolated Node tests |

## Dashboard parity

The second column is the current Streamlit label. The last column describes existing FastAPI capabilities mapped in the adapter. The review workflow keeps assignment, resolution and release separate. Booking commands are inbound replies on the matching thread. A persisted identity conflict returns a minimal review receipt. Other conflicts remain errors.

| Route | Existing page | Relevant API paths |
|---|---|---|
| / | Overview | GET /crm/overview |
| /leads | Lead CRM | GET /leads, /leads/{lead_id}, /leads/{lead_id}/activities |
| /conversations | Conversations | GET activities and POST /leads/{lead_id}/reply |
| /bookings | Consultations | GET /crm/bookings, /leads/{lead_id}/booking |
| /human-review | Human review | GET /reviews, POST review assignment, resolution, takeover and release |
| /simulator | Simulator | POST /webhooks/instagram, /webhooks/website |
| /monitoring | Monitoring | GET /crm/audit, /actions, /errors and authenticated recovery operations |
| /evaluation | Evaluation | Existing saved run viewer, separate from CRM traffic |

### Synthetic chart provenance

Overview totals use all CRM pages for the selected creation cohort. Evaluation retains comparison charts for [the paired benchmark](../docs/phase9_results.md), run `1e73ef0f0d7b403c9197630c621a49f0`. These are synthetic test outcomes. They cannot measure customer conversion or live CRM volume. No experiment was repeated. The server reads only three pinned JSON files per approved run from the sibling evaluation/runs tree. It checks SHA-256 after normalizing line endings, validates schemas and sends selected fields to authenticated operators. Missing or changed files display an unavailable state. Keep both run directories beside frontend when starting Next.js.

- V2 funnel counts progress from 50 scenarios to 31 with target grades, 30 actual grades and 10 classified Hot within that subset. Percentages use all 50. The grade distribution includes the missing eligible outcome.
- Accuracy, Hot recall, extraction and routing use their own report denominators of 31, 11, 473 and 53.
- Each latency sample sums ingress and worker milliseconds over the steps of one stored scenario. The chart uses nearest-rank percentiles and the two-middle-value median for P50, in seconds rounded to two decimals. The final point is P95. The chart does not show maximum latency.
- V2 had higher observed coverage and latency. Missing grades followed provider failures. The comparison cannot isolate prompt quality from availability. Missing token usage prevents a complete cost estimate.

## Visual system and packages

The workspace uses an original red wave image served locally from `public/flow.webp`, bold white headings and rounded warm-white cards. The horizontal navigation keeps all eight routes available alongside the optional sidebar, keyboard finder and mobile menu. The Overview Filters dialog contains the date range and source controls. The synthetic V2 benchmark in the header links to Evaluation.

Lead score markers use a light orange to red scale, with 100 at the red end. The labels reflect the services-v1 rubric in app/scoring_v1.json. The API supplies the classification. Unscored leads have no marker. The qualification funnel still encodes lead counts and cohort percentages. The line, bar and doughnut charts retain their original measures.

| Token | Value |
|---|---|
| Background / sidebar / card / border | #F1EFEC / #FFFDFA / #FFFEFD / #E4DED9 |
| Primary / secondary | #BC241E / #9C3924 |
| Text / muted | #211E1E / #686260 |
| Success / warning / error | #176541 / #895104 / #B21A1A |

Next.js App Router and React render protected routes dynamically. Strict TypeScript and Tailwind CSS v4 keep component interfaces and design tokens explicit. Geist is bundled locally. The shadcn/ui New York registry primitives are checked into src/components/ui with local import paths and [MIT notice](SHADCN-LICENSE.md). Radix UI provides focus management, Lucide React provides icons and Recharts draws the comparison and distribution examples. A custom SVG renders the qualification funnel. Class Variance Authority, clsx and tailwind-merge support the component variants.

TanStack Query manages session-bound requests, Zod validates contracts and Sonner provides error feedback. TanStack Table and React Hook Form remain available for later screens. The small read-only table uses semantic shadcn elements. ESLint 9 is deprecated but matches the React, import and accessibility peer constraints in the pinned Next lint configuration. Recheck compatibility before moving to ESLint 10. See [package.json](package.json) for versions.
