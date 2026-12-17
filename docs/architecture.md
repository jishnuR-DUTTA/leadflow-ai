# LeadFlow AI architecture

## Current service

Uvicorn serves the FastAPI application in `app/main.py`. The application factory accepts validated settings for isolated tests. Pydantic defines the API responses and rejects invalid environment names at startup. Web startup does not open a database connection. The Phase 3 routes use the Phase 2 transaction and encrypted outage queue.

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
  V -->|Valid| M[Lock lead and merge in capture order]
  G -->|Permanent failure| H
  V -->|Exhausted| H
  H --> M
  M --> S[Commit snapshot and per-event result]
  S --> Q[Expose proposed questions or review state]
  G -. Attempt metadata .-> A[Masked audit]
```

The authenticated API and encrypted replay path share app.persistence.workflow. First the CRM commits identity resolution and the original activity. Conflicts have no assigned lead and bypass Gemini. A short transaction claims the event. The adapter makes SDK calls outside database transactions with automatic SDK retries disabled. Each attempt has a separate sanitized audit record. A final row lock and claim token protect against concurrent or stale completions. The transaction updates the event result, snapshot, valid lifecycle state and any required review or cancellation.

The projection folds validated events in activity order. It preserves trusted CRM fields, excludes flagged extractions and never turns extracted contact information into a deduplication identity. This reads the lead's completed history on each update and may need incremental projection at higher volume. The [prompt pack](../prompts/README.md) and [operating guide](qualification.md) describe evidence checks, error categories, expiry and recovery.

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

Source-specific payloads produce NormalizedLeadEvent. The supplied object preserves sender assertions, including consent, independently of any future AI output. Username is metadata. Only sender ID and normalized contact identifiers participate in matching. Timestamps retain event time in UTC. Activity order uses ingestion time. A later submission can update current supplied fields without changing prior events.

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

A disagreement creates a review with candidate IDs and leaves candidate records untouched. The originating event ID points to the upstream system for investigation. No raw payload is retained in audit logs. Resolution is manual, including any ambiguous opt-out. Actions have globally unique keys. Opt-out cancels pending actions and is terminal. Sensitive flags bypass ordinary state progression and open review. A reply may return scored, sent, parked or closed leads to qualification. Human review cannot be reopened by an automated reply.

LocalQueue uses authenticated Fernet encryption and SQLite transactions. Replay acknowledges after commit and reuses the exact command ID. Repeated outages stop that replay pass. Invalid ciphertext and invalid commands stay blocked for inspection. Disk failures propagate to callers. This is a single-host recovery mechanism with no background worker. See [operations](supabase.md).

## Planned workflow

```mermaid
flowchart TD
  I[Instagram simulator] --> N[Normalize and claim event]
  W[Website simulator] --> N
  N -->|Replay| R[Return recorded result]
  N -->|New event| G{Consent and safety}
  G -->|Opt out| O[Suppress pending messages]
  G -->|Sensitive| H[Human queue]
  G -->|Allowed| C[(Persist capture in Supabase)]
  C --> Q[Gemini extraction and schema validation]
  Q --> U[Update qualification snapshot]
  U -->|Missing facts| A[Ask up to two questions]
  A -->|Reply| N
  A -->|Timeout| S[Conservative scoring]
  U -->|Ready| S
  S --> D{Confidence and policy}
  D -->|Low confidence| H
  D -->|Hot| B[Consultation conversation]
  D -->|Warm| F[Personalized follow-up]
  D -->|Cold| P[Park]
  B --> T[Check consent and cap before delivery]
  F --> T
  T --> L[Simulated delivery log]
  Q -. Failure .-> E[Bounded retries and repair]
  C -. Failure .-> E
  T -. Failure .-> E
  E -->|Exhausted| X[Persistent error queue]
  X --> H
```

## Decisions for later phases

Use LangGraph to resume a conversation after a reply. Gemini extracts evidence from free text. Python computes the score, confidence and permitted transition so a customer's instructions cannot directly authorize a booking. Store missing facts as unknown. Route complaints, legal threats, abuse and requests for a person immediately. Opt-out suppresses all outbound messages even when human review is needed.

Use Postgres uniqueness constraints for source event IDs and normalized contact identities. A replay reuses the event result. A new event with a matching email or phone appends history to the same lead. Conflicting identities require review. Commit state changes and pending actions together, with a unique action key to prevent duplicate delivery on replay.

Record masked input, validated output, model and prompt versions, decision and action. The qualification adapter bounds transient retries in Python. Retry malformed extraction once with validation feedback. Keep a durable local failure queue available during CRM outages. Test failure recovery with injected provider errors before enabling delivery.
