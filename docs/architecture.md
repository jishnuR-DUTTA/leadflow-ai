# LeadFlow AI architecture

## Operator clients

```mermaid
flowchart LR
  Browser -->|Same origin session and CSRF checks| Next[Next.js operator workspace]
  Next -->|Fixed operation and scoped key| API[FastAPI]
  Streamlit -->|Scoped key| API
  Next -->|Read pinned summaries and comparisons| Archive[Saved synthetic runs]
  API --> CRM[(Existing CRM)]
```

The [frontend guide](../frontend/README.md) covers launch, credentials, route mapping and session limits. TanStack Query separates cache entries by session and invalidates them on successful writes. The workspace fetches complete paged cohorts for totals and refuses repeated identifiers. Offset pages can still shift during concurrent updates. The latest-activity series counts each lead once. It does not count every historical message.

All commands pass through existing FastAPI handlers. The simulator retains its exact request in memory for replay. Replies carry the selected lead and conversation. Review resolution leaves release to a separate confirmed operation. FastAPI enforces eligibility, suppression, message caps and queue ordering. API liveness provides no worker heartbeat. The archive reader verifies fixed file hashes before exposing selected benchmark fields. See the [page checklist](../frontend/PARITY.md).

## End-to-end system

```mermaid
flowchart TD
  I[Simulated Instagram DM, comment or lead form] --> API
  W[Simulated website form] --> API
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

The diagram follows one accepted conversation. Private CRM reads go from the authenticated API directly to PostgreSQL. A held lead stays under operator control. Resolving a ticket and releasing takeover are separate decisions. The worker handles scheduled follow-ups, clarification and booking deadlines, and bounded retries. The encrypted queue needs an operator for recovery. Only synthetic message text crosses the Gemini boundary. All channel traffic and booking delivery are simulated.

See the [detailed decision workflow](#phase-5-langgraph) and the delivery and trust boundaries below.

## Current service

Uvicorn serves the FastAPI application in `app/main.py`. The application factory accepts validated settings for isolated tests. Pydantic defines the API responses and rejects invalid environment names at startup. Web startup does not open a database connection. The Phase 3 routes use the Phase 2 transaction and encrypted outage queue.

## Phase 8 operator workspace

```mermaid
flowchart LR
  U[Local operator] --> S[Streamlit session and passphrase gate]
  S --> H[Server-side HTTPX client]
  S --> E[Validated local evaluation report when present]
  H -->|Webhook key| W[Website and Instagram simulators]
  H -->|CRM key| R[Private reads and projections]
  H -->|CRM key and operator confirmation| C[Replies, reviews and recovery]
  W --> F[FastAPI policy and workflow]
  C --> F
  R --> D[(Private CRM)]
  F --> D
  F --> Q[(Encrypted local queue)]
  D --> B[Worker with safety checks]
  B --> A[Simulated receipts and bookings]
  H -. Failure .-> X[Sanitized status and manual refresh]
```

The dashboard uses [session-local read caching](dashboard.md#data-and-api-boundaries). The local gate verifies the CRM credential against the backend before showing records. All state changes use existing endpoints. The three new read-only projections return per-lead aggregates, simulated meetings and allowlisted trace metadata. They share CRM authentication, rate limits and private response headers. The UI does not load the database DSN, run scoring or trigger a background polling loop.

## Phase 7 trust boundaries

```mermaid
flowchart TD
  A[Untrusted website, Instagram or CRM input] --> B[Scoped key and peer request limit]
  B -->|Denied| X[Safe HTTP error]
  B --> C[Bound body and validate JSON]
  C -->|Invalid| X
  C --> D[Claim event and lock identities]
  D -->|Duplicate| E[Replay receipt]
  D -->|Conflict| H[Human review and hold]
  D --> F[Safety checks and booking state]
  F -->|Guarded| H
  F -->|Opt out| O[Suppress and cancel]
  F -->|Eligible message| G[Gemini call budget and timeout]
  G -->|Transient| T[Bounded jittered retries]
  T --> G
  G --> V[Schema and literal evidence]
  V -->|One repair| G
  V -->|Failed or conflicting| H
  V --> P[Deterministic score and route]
  F -->|Confirmed slot| J[Locked simulated reservation]
  J --> Q[(Private CRM and durable outbox)]
  P --> Q
  Q --> W[Worker rechecks queue, lock, consent and limits]
  W -->|Allowed| S[Idempotent simulated receipt]
  W -->|Suppressed| O
  W -->|Safe retry| Q
  W -->|Uncertain| H
  D -. Outage .-> L[(Encrypted local queue)]
  Q -. Rollback .-> L
  L --> R[CRM authorized FIFO retry or reconciliation]
  R -->|Retry original event| D
  P --> U[Masked audit and trace IDs]
  S --> U
```

The external SDK receives one message after preflight. The workflow alone decides which effects to persist. Operator review and suppressed states can coexist. The [security guide](security.md) covers trust assumptions, grant boundaries, retries, recovery and concurrency limits.

## Phase 6 actions and conversations

```mermaid
flowchart TD
  A[Website, Instagram or CRM reply] --> B[Authenticate, validate, claim and resolve identity]
  B -->|Replay| C[Existing receipt]
  B -->|Conflict| H[(Human reviews)]
  B --> D{Safe booking command in active conversation?}
  D -->|Yes| E[Simulated booking provider]
  E --> F[(Meeting and conversation state)]
  D -->|No| G[LangGraph safety, Gemini extraction and Python scoring]
  G --> I[Persist decision and plan actions]
  I -->|Risk| H
  I -->|Opt-out or hold| J[Cancel pending work]
  I -->|Cold| K[Park]
  I -->|Eligible| L[(Action outbox)]
  F -->|Confirmation or new options| L
  M[Worker or scoped local trigger] --> L
  L --> N[Lock lead, claim due action and recheck policy]
  N -->|Timer| O[Expire invitation or apply conservative route]
  O -->|New work| L
  N -->|Blocked| J
  N -->|Eligible| P[Render template and simulate delivery]
  P -->|Invitation| E
  P --> Q[(Receipt, activity and masked audit)]
  P -->|Transient| L
  P -->|Terminal or uncertain| H
  N -->|Message cap| H
  H --> J
  I -. Database failure .-> R[Encrypted capture replay]
  R -. Manual replay .-> B
```

The [operating guide](phase6.md) defines commands, timers and review policy. The diagram below expands qualification. After event deduplication, booking_turn can finish an explicit selection under the claim token without Gemini. Otherwise enqueue_actions runs in the CRM projection transaction before audit. Booking decisions and follow-on work commit together. Slots come from the demo provider before an invitation is recorded. PostgreSQL enforces one active simulated reservation per lead and per start time.

The worker claims each due row conditionally under the lead lock. A rollback leaves the action recoverable. The same lock serializes delivery, opt-out and operator controls. A worker outage leaves due rows in PostgreSQL. The encrypted local capture queue has its own manual replay command. See [migration safeguards](phase6_migration.md).

## Phase 5 LangGraph

```mermaid
flowchart TD
  A[Authenticated webhook, reply or decrypted queue command] --> V[Validate event and normalize command]
  V --> P[(Claim event, resolve identity and persist lead plus activity)]
  P -->|Identity conflict| X[Internal review and 409]
  P --> L{Acquire qualification lease}
  L -->|Duplicate or active lease| D[Replay receipt]
  L -->|Claimed| G[Preflight and qualify or reuse recovery output]
  G --> Q{Validate extraction and grounding}
  Q -->|Failed| E[Handle error]
  Q -->|Valid or guarded| M[(Lock lead and merge by source time)]
  E --> M
  M -->|Lost lease| D
  M --> S[Safety and contradiction checks]
  S --> T[Score eligible facts and assess confidence]
  T --> R{Route by priority}
  R -->|Opt-out| O[Suppress and retain review flags]
  R -->|Sensitive, failed, conflict or low confidence| H[Human review]
  R -->|Missing and questions remain| C[Clarification with fallback]
  R -->|Hot| B[Consultation intent]
  R -->|Warm| F[Follow-up intent]
  R -->|Cold| N[Nurture intent]
  O & H & C & B & F & N --> U[(Persist decision, review and lifecycle)]
  U --> J[Masked audit and commit]
  P -. Outage .-> K[Encrypted local queue]
  U -. Rollback .-> K
  K -. Manual replay .-> A
```

The API validates source payloads before queue submission. The same [typed graph](../app/workflow.py) handles normalized captures and replay. Its normalization node rebuilds trusted commands from sender facts. SQL combines event claim, identity resolution and capture in one transaction. The separate deduplication node controls model work. A guarded event skips the SDK. Validated fields and flags return from the existing Phase 4 adapter. Direct qualification-only callers can omit the scoring policy. The API supplies [services-v1](../app/scoring_v1.json) when qualification is configured.

A lead row lock spans projection, policy, CRM updates and audit. The saved lease token fences stale workers. Rebuild extractions in UTC source-time order with capture order breaking ties. Before writing structured fields, inspect newer submissions and completed unflagged extractions under the same lock. Late forms may fill missing fields. Budget and currency are protected together. Consent withdrawals and sensitive flags always apply, including on older events. Supplied CRM fields take priority in the resulting snapshot. Contradictions between supplied and extracted fields or conflicting authority require review. Valid leads move through Qualifying to Scored. Clarification preserves the provisional score. A reply can reopen qualification under the existing transition rules. Review and opt-out cancel pending actions.

Scoring alone requires no extra migration. The private lead columns store score, classification, explanation, confidence and signals. leads.qualification.workflow contains the versioned decision, timestamps, question history and expiry route. webhook_events.qualification_result.workflow snapshots each decision for its linked activity. Existing rows remain readable. No new grants or RLS changes are needed.

The graph is synchronous and ephemeral. Its conditional branches terminate in a receipt or commit. External tracing is disabled. A masked workflow audit includes the trace ID, path, measured node durations before audit, outcome, dimension evidence labels, policy version and reason. Raw evidence remains in the private activity. Completed replays create no new records. Capture and conflict audits remain separate.

A projection failure rolls back, releases the matching lease and records a redacted error if connectivity permits. Validated output can be held privately as a pending event result and excluded from completed projections. The encrypted queue replays the original event and reuses that output. A full outage before checkpointing may require waiting for lease expiry and another SDK call. Graph memory cannot recover a process crash. See [recovery](qualification.md#observability-and-recovery).

## Phase 4 qualification

```mermaid
flowchart TD
  C[Commit capture and activity] --> L{Claim event lease}
  L -->|Existing result or active lease| D[Replay receipt]
  L -->|Acquired| P{Safety checks}
  P -->|Restricted| H[Suppress or hand over]
  P -->|Eligible| G[Gemini with versioned prompt]
  G --> V{Validate JSON and evidence}
  V -->|One repair| G
  G -->|Bounded transient retries| G
  V -->|Valid| M[Lock lead and merge by source time]
  G -->|Permanent failure| H
  V -->|Exhausted| H
  H --> M
  M --> S[Commit snapshot and per-event result]
  S --> Q[Expose proposed questions or review state]
  G -. Attempt metadata .-> A[Masked audit]
```

The authenticated API and encrypted replay path share app.persistence.workflow. First the CRM commits identity resolution and the original activity. Conflicts have no assigned lead and bypass Gemini. A short transaction claims the event. The adapter makes SDK calls outside database transactions with automatic SDK retries disabled. Each attempt has a separate sanitized audit record. A final row lock and claim token protect against concurrent or stale completions. The transaction updates the event result, snapshot, valid lifecycle state and any required review or cancellation.

The projection folds validated events by source timestamp. It preserves trusted CRM fields, excludes flagged extractions and never turns extracted contact information into a deduplication identity. This reads the lead's completed history on each update and may need incremental projection at higher volume. The [prompt pack](../prompts/README.md) and [operating guide](qualification.md) describe evidence checks, error categories, expiry and recovery.

## Phase 3 capture boundary

```mermaid
flowchart LR
  I[Instagram] --> W[Webhook key]
  S[Website] --> W
  W --> V[Validate and normalize]
  R[Operator reply] --> K[CRM key]
  K --> V
  V --> P[Consent and sensitive flags]
  P --> T[Atomic claim and identity resolution]
  T -->|Reply| B[Check opening event and lead]
  B --> A[Activity and normalized event]
  T -->|New or matched| A
  T -->|Conflict| H[Human review]
  T -. Outage .-> Q[Encrypted queue]
  A --> D[Private CRM reads]
```

Source-specific payloads produce NormalizedLeadEvent. The supplied object preserves sender assertions, including consent, independently of any future AI output. Username is metadata. Only sender ID and normalized contact identifiers participate in matching. Timestamps retain event time in UTC. Activity order uses ingestion time. Only fresh fields update existing supplied facts. A late submission retains its original values on the activity. The simulator assumes valid sender timestamps, so clock skew can still affect ordering.

One opening event defines a conversation within a channel. A reply must reference an existing opening activity on the specified lead and source. A mismatch rolls back the event claim. The fingerprint includes the normalized input and target lead, so changes to routing rules do not invalidate retries. Event details are joined by activity ID. Conflicts remain unassigned and retain their supplied evidence on the claimed event for review. After reply capture, the qualification workflow checks the lifecycle before reopening qualification.

The trusted CRM key grants access to the single team. Simulators have a separate key. Failure to configure a strong, distinct key disables that group. Validation errors omit submitted values and private responses disable caching. See [capture contracts](capture.md).

## Phase 2 transaction

```mermaid
flowchart LR
  A[Trusted Command] --> B[Claim source and event ID]
  B -->|Replay| R[Return prior result]
  B -->|New| L[Lock identities then lead]
  L -->|Conflict| H[Review with candidate IDs]
  L -->|Consistent| U[Check transition and update lead]
  U --> P[Append activity and reserve or cancel action]
  H --> C[Audit and commit]
  P --> C
  A -. Database unavailable .-> Q[Encrypted local SQLite]
  Q -->|Manual replay| B
```

The backend uses psycopg for a single transaction across all affected records. The private leadflow schema grants the backend login scoped table access with RLS. The login can operate across leads, so only trusted server code may construct commands. Only callers with the CRM key can read customer records. An administrative user remains responsible for migrations.

At READ COMMITTED an insert on the source and event ID waits for a competing claim. A matching replay returns the original lead ID and outcome. A changed payload with the same key fails. Internal updates use a separate event namespace. Sorted transaction advisory locks protect missing identities. Row locks serialize updates to an existing lead. A unique identity belongs to one lead and a lead has at most one value per kind. Channel IDs are case-sensitive and scoped to one configured account per channel. Supplied identifiers are accepted as evidence without ownership verification. Shared mailboxes can still produce false matches. No identifiers means a new lead per distinct event.

A disagreement creates a review with candidate IDs and leaves candidate records untouched. The originating event ID points to the upstream system for investigation. No raw payload is retained in audit logs. Resolution is manual, including any ambiguous opt-out. Actions have globally unique keys. Opt-out cancels pending actions and persists until verified operator re-consent. Sensitive flags bypass ordinary state progression and open review. A reply may return scored, sent, parked or closed leads to qualification. Human review cannot be reopened by an automated reply.

LocalQueue uses authenticated Fernet encryption and SQLite transactions. Replay acknowledges after commit and reuses the exact command ID. Repeated outages stop that replay pass. Invalid ciphertext and invalid commands stay blocked for inspection. Disk failures propagate to callers. This is a single-host recovery mechanism with no automatic queue replay. See [operations](supabase.md).

## Isolated evaluation

Phase 9 has a separate [evaluation process](evaluation.md). It submits synthetic events through TestClient, authenticates against the existing routes, injects a local transaction-scoped SQL repository and calls the same graph and worker. Live scenarios commit the CRM state and checkpoint atomically to leadflow_evaluation on loopback. The mock provider uses SQLite. The dashboard reads and recomputes saved results without invoking Gemini. The [five-case pilot](phase9_pilot.md) is complete. The [approved paired run](phase9_results.md) completed on both variants. Offline diagnostic replay uses recorded responses without affecting live results.
