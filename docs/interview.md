# Technical walkthrough · 30 minutes

Use a stored lead and the [system map](architecture.md). Leave credentials and live provider calls out of the walkthrough.

## 0–5 min · Design

1. **Why this architecture?** Separate receipt, interpretation, policy and delivery so a failure in one step leaves an inspectable record. Trace app/api.py through workflow.py and worker.py.
2. **Why LangGraph?** The workflow branches on safety, evidence and clarification. Explicit nodes make alternate paths testable. PostgreSQL owns durable business state.
3. **Why Supabase?** Managed PostgreSQL gives transactions, unique constraints, locks and RLS. The backend uses a restricted SQL role. SQLite alone cannot demonstrate these concurrency guarantees.
4. **Why Gemini?** The SDK supports structured extraction of noisy messages with a shared schema. Its availability must be measured separately from extraction quality.
5. **Why separate scoring?** A fixed [policy](../app/scoring_v1.json) makes grades reproducible and reviewable. The model cannot edit thresholds or book slots.

## 5–12 min · Trace one enquiry and a failure

6. **Hallucinations?** Pydantic rejects unexpected shapes. Grounding checks excerpts and numeric support. Unknowns stay null. A quote alone cannot establish meaning.
7. **Cross-channel identity?** Normalize email and phone, retain source IDs and match shared identifiers under locks. Never match by name. Conflicting candidates stay separate for review.
8. **Webhook replay?** Atomically claim the source and event ID. Return the recorded result for a completed replay and reject changed content under the same ID. Unique action keys protect effects.
9. **Gemini unavailable?** Retry transient failures twice by default. Invalid output gets one repair. Unresolved failure leads to review. Show H06 in [failure analysis](phase9_results.md#failure-analysis).
10. **CRM unavailable?** The local encrypted SQLite queue preserves recoverable commands. An operator retries with the same ID and acknowledges after commit. Disk failures must surface. The host and key remain dependencies.
11. **Outbound failure?** Persist work before execution. The worker retries temporary failures with delay and escalates uncertain or exhausted outcomes. Check the queue before replay to avoid double delivery.
12. **Two simultaneous bookings?** Lock and recheck the offer. Unique active reservation indexes arbitrate collisions. A losing selection gets alternatives. An external calendar would require its own reconciliation.

## 12–17 min · Guardrails

13. **Prompt injection?** Preflight screens manipulation, instructions stay separate from untrusted JSON and Gemini has no tools. A deterministic policy checks the extracted result. Patterns have blind spots.
14. **Takeover?** Review blocks automation. Closing a ticket does not release takeover. The worker checks holds before delivery.
15. **Opt-out?** Suppress across linked channels and cancel pending sends. A sensitive request can still need internal review. Re-consent requires verification.
16. **Privacy?** Use synthetic data, separate keys, restricted SQL, verified remote TLS, masked audit metadata and encrypted local fallback. Message text can contain personal data. Shared access limits accountability.

## 17–25 min · Defend the results

17. **Why V2?** Ten Hot detections versus nine and 51 correct routes versus 46 out of 53, with zero observed critical failures each. Provider availability confounds the difference.
18. **Hot recall?** Correct Hot predictions divided by all true Hot cases. Missing predictions count against it. Human rescue is a separate protection measure.
19. **Coverage?** Reporting only successful classifications hides outages. V1 graded 26/31 and V2 30/31. Neither should be divided by 50 for grade accuracy.
20. **Who set labels?** Rubric-based expected facts, decisions and grades were authored with Codex assistance and frozen before inference. Gemini did not judge itself.
21. **Benchmark limits?** Fifty synthetic scenarios, one paired run, a simulated worker and no production outcomes. Perfect accuracy on the 26 common successful grades cannot establish universal superiority.
22. **Cost versus latency?** V2 averaged 8.20 seconds against 5.85. Observed paid equivalents were $0.0224 and $0.0166 per respective 50-case run. Fifty-nine attempts lacked telemetry. No actual invoice can be inferred.

## 25–30 min · Operational judgment

23. **Scale?** Move recovery and throttling to shared durable infrastructure, measure backlog age, add per-operator authorization and validate concurrent workers before horizontal rollout.
24. **More time?** Collect reviewed corrections, test a larger multilingual holdout and compare adaptive qualification under the same safety criteria. Reconcile external delivery before enabling real channels.
25. **AI contribution?** ChatGPT helped plan. Codex assisted implementation, debugging, tests and writing. Gemini performed runtime extraction. Explain one correction from the [assistance log](ai_usage.md) and distinguish personal actions from automated checks.
