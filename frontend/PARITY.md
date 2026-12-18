# Next.js and Streamlit operator checklist

Phase 11H–11I acceptance review · 18 December 2026

PASS covers the named check in the stated environment. PARTIAL identifies narrower coverage. NOT TESTED identifies work outside this exercise. The scope is parity with the existing personal project, including its simulated delivery and booking limits.

## Evidence

- **Read** used a temporary Next development server and the running local FastAPI service. The browser blocked all non-GET backend operations. Login and logout used temporary session credentials. Two single-item pages returned distinct leads. A synthetic contact matched detail and activity history. The direct unauthenticated request returned 401. The developer bundle scan found none of the four supplied operator secrets.
- **Isolated** used Chrome, the real Next adapter, FastAPI with an overridden repository, temporary SQLite storage, an encrypted temporary recovery queue, a stub extractor and simulated providers. API writes below belong exclusively to this environment. A queued capture produced 202 and a blocked process request returned 409. Booking checks then used a clear queue and a shared fixture slot inventory.
- **Tests** used the production build and an isolated mock HTTP server, deterministic helpers and the existing archive. 29 frontend tests passed with no failures or skips. TypeScript, zero-warning ESLint, production build and npm audit passed. The final Python run passed all 440 backend, Streamlit and evaluation regression tests plus six launcher tests. It included the disposable loopback PostgreSQL cluster. Neither suite reported failures or skips.

| Streamlit area and behavior | Result | Evidence and limits |
|---|---|---|
| Shared operator access, logout and session protection | PASS | Read login, logout and revoked access. Tests exercised every protected page, CSRF, altered cookies, expiry, rate limits and scope isolation. |
| Errors and unavailable backend | PASS | Tests covered malformed responses, redirects, unavailable upstream, read timeouts, no automatic writes and sanitized errors. |
| Overview totals, reviews, booking and action counts | PASS | Read loaded CRM charts and recent tables. Tests aggregated 401 rows across three pages and rejected overlapping IDs. Needs review counts affected leads. |
| Overview source, status, score and booking distribution | PASS | Read switched chart modes. Scores exclude missing values. Creation and last activity use UTC and one observation per lead. |
| Simulator presets on website and Instagram | PASS | Tests generated all ten paired drafts. Isolated website and Instagram returned 201 and the same identity was shown. Exact replay returned 200. |
| Simulator qualification, safety, opt-out and review | PASS | All ten website presets returned 201 in Chrome with a stub extractor. Hot, Warm, parked Cold, awaiting reply, injection and sensitive handovers, human requests, opt-out and noisy inputs rendered. The cross-channel submission returned 201 and exact replay returned 200. No live model evaluation. |
| Lead CRM search, reset, paging and contact privacy | PASS | Read exercised empty search, reset and both paging directions. Tests checked masked summaries and sender search. Authenticated operators can reveal contacts. |
| Lead detail, score, facts, evidence, customer, actions, history, booking and reviews | PASS | Read opened the detail views and fetched matching activities. Disclosure of detail is restricted to the shared operator session. |
| Filtering and sort controls | PASS | Exercised search, grade filtering, reset, pagination and all four sort modes. Combinations were sampled. No exhaustive field-by-field reconciliation. |
| Conversations and simulated replies | PASS | Read loaded the thread. Isolated replies returned 201, due processing returned 200 and opt-out became visible. No unrestricted outbound composer. |
| Consultations, slot selection, reschedule and cancellation | PASS | Read opened history and conversation link. Isolated rescheduling showed booked and cancelled rows. A fresh reservation was cancelled and the stage was checked separately. All slots are simulated UTC. |
| Human review and automation controls | PASS | Read opened queue and resolved tabs. Isolated assignment, resolution, takeover and explicit release each returned 200. Resolution is separate from release. |
| Monitoring health, actions, audit and errors | PASS | Read opened all sections. Isolated durable reconciliation and retry each returned 200. Tests rejected exhausted, blocked and deferred retries. Worker heartbeat is unavailable. |
| Evaluation comparison, cases and incident reporting | PASS | Read switched variant and pilot. Tests loaded 50 and 5 cases per prompt and checked chart denominators, grade counts, quality and latency series against stored artifacts. No rerun or cost projection for missing samples. |
| Other archive formats or future runs | NOT TESTED | Only the two present paired runs are supported. The Streamlit legacy fallback and arbitrary run discovery are excluded from the web reader. |
| Responsive rendering | PASS | Chrome loaded all eight pages at 1440, 1280, 820 and 390 px. No page overflow or uncaught errors in the initial run. Wide tables scroll internally. Confirmations were exercised at mobile width. |
| Sidebar and keyboard navigation | PASS | Desktop collapse and expand worked. At 390 px the menu opened CRM, Ctrl+K found Simulator, and Escape dismissed confirmation without submitting. |
| Accessibility certification and production deployment | NOT TESTED | Keyboard controls and labeled states are included. No complete screen reader, contrast or production TLS audit. |

## Security and release checks

- Server handlers enforce a fixed operation list, loopback backend origin, scoped keys and schema checks. Redirects fail closed. Mutations require an exact origin and request header. Tests cover tampering, expiry, logout revocation, login throttling, HttpOnly and SameSite cookies and Secure under a modeled HTTPS origin.
- Authorization is shared across operators. Contact summaries are masked. Authenticated operators can access private records and activity details. Use synthetic records only. Local HTTP is restricted to development.
- Backend regressions cover prompt injection, message limits, opt-out, takeover and persistent idempotency. The adapter retries eligible reads only.
- npm production audit and pip-audit of the installed Python environment found no known vulnerabilities at review time. Pattern and configured-value scans covered pending files, index, reachable history and production static assets. Such scans cannot guarantee detection of every possible secret.

## Operational limits

Keep both clients available. Next uses a shared operator identity with process-local throttling and revocation. Full-cohort filters require multiple requests for large lists. Concurrent writes can shift offsets. Refresh after a change from another client. An ambiguous timeout needs history inspection before manual replay. Draft replay state lasts only while the component is mounted.

The existing API has no worker heartbeat, unrestricted outbound sending, live calendar, bulk editing or deletion for these screens. No endpoint change was needed. Hosted writes, Gemini requests and benchmark execution were excluded. Browser exercises were separate from automated suite counts. For commands and settings see the [frontend guide](README.md) and [Streamlit guide](../docs/dashboard.md).
