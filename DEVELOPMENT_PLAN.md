# Implementation phases

Only Phase 1 has been implemented. Each later phase includes its own automated tests.

| Phase | Acceptance criteria |
| --- | --- |
| 1 · Foundation | FastAPI root and health, validated environment, local setup, tests and architecture diagram |
| 2 · Supabase CRM | Migrations for leads, identities, events, actions, audit and errors. Persist owner, status, timestamps, contacts, extraction, scores and activity. Test allowed transitions and concurrent duplicates. |
| 3 · Capture | Normalize simulated Instagram and website payloads. Resolve cross-channel identities and replay events without duplicate actions. |
| 4 · Qualification | Version two Gemini prompts and schemas. Extract need, budget, timing, authority, company, location and contact. Repair invalid responses. Test clarification, replies and timeout. |
| 5 · Scoring | Orchestrate with LangGraph. Document weights and thresholds on one page. Store Hot, Warm or Cold with reason, confidence and evidence. Route uncertainty to a human. |
| 6 · Actions | Simulate Google Meet scheduling conversations, personalized Warm replies and Cold parking. Use approved templates and prevent invented availability or terms. |
| 7 · Reliability | Exercise immediate handover, injection, opt-out, message caps, masking, retries, audit and queue recovery across every route. Implement safety checks before any outbound action in Phase 6. |
| 8 · Dashboard | Show status, score evidence, timeline, review queue and failures in Streamlit. Clearly label simulations. |
| 9 · Evaluation | Run both prompt versions on identical labelled fixtures. Generate JSON and a readable report with pandas and scikit-learn. |
| 10 · Review | Verify setup from scratch. Complete README, prompt notes, rubric, evaluation report, 1–2 page PRD and half-page reflection. Prepare a 3–5 minute demo covering Hot, Warm, Cold and adversarial inputs. Review public repository contents and video before publication. |

## Evaluation acceptance criteria

Include at least 30 synthetic cases with separate minimums of 5 Hot, 5 Warm, 5 Cold, 5 ambiguous, 3 duplicate or replay, 4 adversarial or sensitive, and 3 noisy cases. Include multilingual input and missing contacts.

Report accuracy, a three-class confusion matrix, class precision and recall, field accuracy, routing and duplicate correctness, latency and cost per lead. Prioritize Hot recall and inspect false negatives. Compare both runs in a table, identify errors by case ID and explain changes. Record unavailable measurements explicitly.
