# AI assistance log

| Date | Tool | Work performed | Verification and limits |
| --- | --- | --- | --- |
| 2026-12-16 | ChatGPT | Interpreted the assignment and suggested a stack, phased plan and implementation prompt. | Planning only. The original assignment defines the requirements. |
| 2026-12-16 | OpenAI Codex | Read the shared discussion and assignment, wrote the initial FastAPI service, configuration, four tests, dependency files and architecture notes. | Ran four tests on Python 3.13 and checked HTTP responses locally. |
| 2026-12-16 | OpenAI Codex | Isolated the project, reviewed Phase 1, expanded Git exclusions, updated and locked dependencies, hid configuration inputs in formatted validation errors, added a regression test and revised project documentation. | Tested both Python versions. No lead processing, model evaluation, publication or human sign-off occurred. |
| 2026-12-16 | OpenAI Codex | Reviewed Supabase guidance and wrote the Phase 2 migrations, repository, lifecycle, recovery queue, tests and operations guide. | Verified both migrations in local PostgreSQL 19, corrected SQL formatting and timestamp ties, and tested both Python versions. No hosted project or outreach. |
| 2026-12-16 | OpenAI Codex | Added local Supabase configuration and a settings precedence test. | Generated the queue key locally. Hosted credentials remain unset. |
| 2026-12-16 | OpenAI Codex | Applied the CRM migrations and configured hosted PostgreSQL access. | Verified role isolation, write, replay, cross-channel deduplication and rollback. No credentials committed. |
| 2026-12-16 | OpenAI Codex | Prepared the Phase 2 repository for GitHub and extended credential exclusions. | Checked tracked history for secrets and ran all 34 tests on Python 3.12 and 3.13 with disposable PostgreSQL. |
| 2026-12-16 | OpenAI Codex | Implemented Phase 3 capture, protected CRM endpoints, normalized activity persistence, sample payloads and tests. Applied the approved additive migration. | Verified on both Python versions, exercised local HTTP requests and rolled back hosted synthetic writes. No model or scoring. |
| 2026-12-16 | OpenAI Codex | Performed the final Phase 3 regression and release checks and updated verification records. | Ran 64 tests per interpreter, verified all six routes with hosted rollback and matched migration names and versions to Git. |
| 2026-12-16 | OpenAI Codex and Gemini 3.5 Flash-Lite | Codex implemented the SDK adapter, versioned prompts, validation, CRM updates, tests and documentation. Gemini extracted synthetic enquiries during verification. | All 125 automated cases passed per interpreter. Two live prompts produced validated persisted results. One transient failure recovered. No scoring or delivery. |
| 2026-12-17 | OpenAI Codex and Gemini 3.5 Flash-Lite | Codex reran the Phase 1-4 suite and checked live qualification, Supabase persistence, migrations and staged files. | 125 tests passed on each of Python 3.12 and 3.13. Supabase recorded one valid V1 result and two valid V2 results for two synthetic leads. |

For future entries record the date, tool, affected files, accepted or rejected suggestions, checks run and unresolved limitations. The candidate should independently review the implementation before submission.
