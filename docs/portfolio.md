# LeadFlow AI · Engineering case study

I built LeadFlow AI to explore how a small sales team could prioritize enquiries without losing track of the person behind each message. The hardest decisions came when two channels disagreed, a model request failed or a buyer asked to stop.

[Run locally](../README.md) · [System diagram](architecture.md) · [Demo script](demo.md) · [Technical Q&A](interview.md) · [AI assistance](ai_usage.md)

## One buyer, two channels

A buyer asks about an ordering site on [Instagram](../examples/instagram.json), then sends a [website form](../examples/website.json) with the same email in a different case. The two messages should appear in one history. If the website retries the same event, that retry should add nothing.

I separated identity matching from event processing. PostgreSQL enforces uniqueness for identities, incoming events and outbound actions. Normalized contact details can link conversations. A name alone cannot. If identifiers point to different people, the CRM opens a review and leaves both records alone. The [capture guide](capture.md) walks through these cases.

## Why the model stops at extraction

Gemini interprets the message and provides evidence. Pydantic validates the response. The scoring code then applies six weighted dimensions. This separation lets an operator inspect a decision without trusting a model-generated explanation.

In the [dashboard walkthrough](dashboard.md#acceptance-evidence), a website buyer with a defined scope, INR 80,000 and a 20-day timeline scored 100. A different enquiry scored 55 and scheduled a follow-up. A shoe repair request scored 35 and was parked. An attempt to demand a score of 100 went to human review. The worker checks opt-out and takeover again before delivery, since permission can change while a message is waiting.

[Prompt versions](../prompts/README.md) · [Scoring rubric](scoring_rubric.pdf) · [Recovery and security](security.md)

## What the benchmark changed about my interpretation

I kept V2 as the default. On the same 50 synthetic scenarios, it identified 10 of 11 Hot leads compared with 9 for V1. It also matched 51 of 53 routing decisions compared with 46. Both recorded zero critical safety failures.

The difference in grade coverage matters. Provider retries failed on five gradeable cases for V1 and one for V2. Both prompts correctly classified all 26 gradeable cases where both produced valid extractions. That makes it difficult to isolate the effect of prompt wording. V2 also took 8.20 seconds on average versus 5.85 for V1. Usage was unavailable for 59 of 139 attempts, so a complete cost comparison remains open.

[Full benchmark and failure analysis](phase9_results.md) · [Saved results](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/summary.json) · [Verification matrix](compliance.md)

## Scope and next steps

The benchmark used live Gemini calls with isolated local PostgreSQL. The development CRM used Supabase. The inbound channels, outbound messages and consultation bookings are simulations. These results measure system behavior on synthetic examples. They provide no evidence of production sales or conversion rates.

Before connecting real channels, I would prioritize individual operator accounts, distributed rate limits and monitoring for provider failures. I would also test a larger multilingual sample with independent labels and measure how often human review recovers missed buyers.

[Product requirements](prd.pdf) · [Personal reflection](reflection.pdf) · [Feature and test map](requirements_traceability.md)
