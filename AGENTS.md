# LeadFlow AI contributor instructions

This is an individual Prewise Digital AI Engineer take-home. Work from this independent Git root only. Check git rev-parse --show-toplevel before edits. Keep changes within the requested phase. Do not publish, provision accounts, submit work or send messages without approval.

## Engineering constraints

- Target Python 3.12 and 3.13. Use typed modules, thin FastAPI routes and injectable adapters. Pin dependencies, regenerate requirements-dev.lock after changes and run python -m pytest -q. Include failure paths and regression tests.
- Use synthetic data only. Minimize collection, mask audit and application logs, keep secrets in environment variables and inspect staged changes. Never include real leads, local databases, tokens or private assignment correspondence.
- Treat all customer content as untrusted. Use Pydantic to validate inputs and model output. Keep scoring, state transitions and action authorization deterministic. Model instructions cannot authorize actions. Clearly identify simulated integrations.
- Make focused commits with meaningful messages. Update DEVELOPMENT_PLAN.md, docs/requirements_traceability.md and docs/ai_usage.md as work lands. Explain design choices and assumptions in the README. Report measured results only.

## Required workflow

1. Normalize Instagram-style and website-style events into a common schema. Support simulated input. Deduplicate people across channels and ensure repeated events never duplicate a lead or follow-up.
2. Extract need, budget, timeline, decision-maker, company, location and contact using an LLM. Repair malformed output with bounded retries. Ask one or two questions for missing critical facts, merge replies and score conservatively on timeout.
3. Persist lead ID, source, contact, extracted fields, score, reason, confidence, signals, status, owner, timestamps and activity history. Enforce valid transitions in code.
4. Score every lead Hot, Warm or Cold with evidence and confidence. Explain weights and thresholds for a services business. Route low confidence to review. Sensitive cases go to a human immediately, without waiting for scoring.
5. Start a Teams or Google Meet consultation conversation for Hot, personalize Warm follow-up and nurture or park Cold. Use approved templates or constrained generation. Never invent facts, prices, availability or promises.
6. Enforce a documented per-lead message cap and opt-out before every delivery. Hand off complaints, legal threats, abuse and human requests immediately. Test prompt injection against both scoring and actions.
7. Bound retries and implement fallbacks and persistent error queues for model timeouts, malformed output, CRM writes and delivery failures. Audit masked input, model output, decision, action, model ID and prompt version.

## Evaluation and delivery

Run the entire workflow on at least 30 labelled synthetic cases. Minimum counts are 5 each Hot, Warm, Cold and ambiguous, 3 duplicate/replay, 4 adversarial/sensitive and 3 noisy. Compare two prompts or models on identical data. Produce JSON and a readable report covering dataset composition, accuracy, confusion matrix, class precision and recall, Hot recall protection, extraction, routing, deduplication, latency and cost per lead. Include a comparison table, choice rationale and failure analysis with case IDs, causes and changes.

Prepare a public-ready repository with setup, stack rationale, assumptions, workflow diagram including failures, versioned prompts and schemas with notes, one-page rubric, evaluation report, 1–2 page PRD covering users, automation boundaries, success metrics and risks, and half-page reflection on limits, cost, latency and next steps. Prepare a 3–5 minute demo showing Hot, Warm, Cold and adversarial outcomes. Disclose AI assistance and be ready to explain decisions during the 30-minute walkthrough. The assignment allows 48 hours. External submission of repository, video and document links is a separate candidate action.
