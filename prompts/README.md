# Qualification prompt pack

Both [v1](v1.txt) and [v2](v2.txt) use the [same JSON schema](qualification.schema.json) and GEMINI_MODEL. V1 is a short extraction baseline. V2 adds source-language examples, amount and range rules, ambiguity handling and specific instructions for rejecting attempts to manipulate the workflow. V2 is the default design choice. The paired benchmark provides limited comparative evidence.

## Selection on 50 frozen scenarios per version

| Recorded measure | V1 | V2 |
|---|---:|---:|
| Correct grade across 31 eligible | 83.87% | 96.77% |
| Hot recall | 81.82% | 90.91% |
| Field accuracy | 78.86% | 89.85% |
| Routing | 86.79% | 96.23% |
| Critical failures | 0 | 0 |
| Mean end-to-end time | 5.85 s | 8.20 s |
| Reported tokens | 12,015 | 25,072 |
| Observed paid equivalent | $0.0166 | $0.0224 |

Keep V2 for the additional Hot detection and better observed routing. Its longer wait and greater reported usage matter. Provider errors prevented five V1 grades and one V2 grade. Both scored all 26 shared successful graded cases correctly. Usage was unavailable for 59 of 139 attempts, so totals are partial estimates and cannot establish full cost or universal superiority. [Failure analysis and matrices](../docs/phase9_results.md).

Set GEMINI_PROMPT_VERSION to v1 or v2 and restart the process. To compare variants use independent, identically seeded test databases and the same inputs. Reusing a completed event returns its original result, even if you switch variants. Never give the customer control over prompt selection. Freeze these files before evaluation and create a new version for subsequent edits.

The provider passes trusted instructions separately from one JSON-encoded message. It sends no CRM records or structured contact fields. Message text can contain contacts, so use synthetic data only. Obvious credential patterns, manipulation, stop requests and sensitive cases are screened before model invocation. Later safeguards reject unexpected keys and unsupported facts. No tools or action permissions are supplied to Gemini.

## Contract

All extraction keys are required. Unknown facts are null. Text fields are requirement, timeline, company, location, name, email and phone. Decision authority is a nullable Boolean. Budget bounds are nonnegative numbers with a separate three-letter currency. A single amount may have equal bounds or a lower bound alone. Confidence is a self-reported extraction value from 0 to 1. Evidence consists of exact excerpts in the source language. Missing fields and the four safety flags are explicit.

Pydantic validates the response twice at most, once per parseable request and once after repair. Evidence checks require literal excerpts, matching text, supported numbers and currencies, and an authority cue. These checks cannot prove that a quotation entails every claim. Unsupported translations, currency shorthand or authority phrasing may produce false rejections. Treat input, quotes and extracted strings as untrusted in every future display or prompt.

Set sensitive for sensitive content, adversarial for manipulation, opt_out for stop requests and human_assistance for explicit requests for a person. Use missing to enumerate gaps. Leave unsupported bounds and authority null and lower confidence when ambiguous. Supplied facts remain distinct. A model claim cannot elevate permissions or override a stop.

## From extraction to a response

Transient requests default to a 25-second timeout and two retries. A malformed or unsupported answer gets a single correction opportunity. Persistent failure goes to review. Python selects up to two distinct missing-fact questions across turns. A reply can update the facts and score. After the default 24-hour clarification deadline the worker evaluates the conservative fallback with safety checks still in force.

The approved [demo-v1 copy](../app/templates.py) prefixes simulations. invite and selection list simulated slots, conflict offers alternatives, confirmation states no invite was sent and cancel describes cancellation. warm uses a service label and timing band. clarify carries the approved questions. cold and handover are defined copy, with parking and review normally silent. Never interpolate customer instructions into these templates.

The schema is generated from app/schemas.py. After changing the contract regenerate from the project root and run the schema test.

```powershell
.\.venv\Scripts\python.exe -c "import json; from pathlib import Path; from app.schemas import Qualification; Path('prompts/qualification.schema.json').write_text(json.dumps(Qualification.model_json_schema(), indent=2)+'\n', encoding='utf8')"
.\.venv\Scripts\python.exe -m pytest tests/test_qualification.py -k test_schema -q
```
