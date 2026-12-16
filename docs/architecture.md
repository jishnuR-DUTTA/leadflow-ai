# LeadFlow AI architecture

## Current service

Uvicorn serves the FastAPI application in `app/main.py`. The application factory accepts validated settings for isolated tests. Pydantic defines the API responses and rejects invalid environment names at startup. The service has no database or model dependency yet.

## Planned workflow

```mermaid
flowchart TD
  I[Instagram simulator] --> N[Normalize and claim event]
  W[Website simulator] --> N
  N -->|Replay| R[Return recorded result]
  N -->|New event| G{Consent and safety}
  G -->|Opt out| O[Suppress pending messages]
  G -->|Sensitive| H[Human queue]
  G -->|Allowed| Q[Gemini extraction and schema validation]
  Q --> C[(Supabase CRM and activity history)]
  C -->|Missing facts| A[Ask up to two questions]
  A -->|Reply| N
  A -->|Timeout| S[Conservative scoring]
  C -->|Ready| S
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

Record masked input, validated output, model and prompt versions, decision and action. Tenacity will bound transient retries. Retry malformed extraction once with validation feedback. Keep a durable local failure queue available during CRM outages. Test failure recovery with injected provider errors before enabling delivery.
