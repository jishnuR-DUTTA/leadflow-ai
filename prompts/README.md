# Qualification prompt pack

Both [v1](v1.txt) and [v2](v2.txt) use the [same JSON schema](qualification.schema.json) and GEMINI_MODEL. V1 is a short extraction baseline. V2 adds source-language examples, amount and range rules, ambiguity handling and specific instructions for rejecting attempts to manipulate the workflow. V2 is the default design choice. The live smoke checks do not establish comparative accuracy.

Set GEMINI_PROMPT_VERSION to v1 or v2 and restart the process. To compare variants use independent, identically seeded test databases and the same inputs. Reusing a completed event returns its original result, even if you switch variants. Never give the customer control over prompt selection. Freeze these files before evaluation and create a new version for subsequent edits.

The provider passes trusted instructions separately from one JSON-encoded message. It sends no CRM records or structured contact fields. Message text can contain contacts, so use synthetic data only. Obvious credential patterns, manipulation, stop requests and sensitive cases are screened before model invocation. Later safeguards reject unexpected keys and unsupported facts. No tools or action permissions are supplied to Gemini.

## Contract

All extraction keys are required. Unknown facts are null. Text fields are requirement, timeline, company, location, name, email and phone. Decision authority is a nullable Boolean. Budget bounds are nonnegative numbers with a separate three-letter currency. A single amount may have equal bounds or a lower bound alone. Confidence is a self-reported extraction value from 0 to 1. Evidence consists of exact excerpts in the source language. Missing fields and the four safety flags are explicit.

Pydantic validates the response twice at most, once per parseable request and once after repair. Evidence checks require literal excerpts, matching text, supported numbers and currencies, and an authority cue. These checks cannot prove that a quotation entails every claim. Unsupported translations, currency shorthand or authority phrasing may produce false rejections. Treat input, quotes and extracted strings as untrusted in every future display or prompt.

The schema is generated from app/schemas.py. After changing the contract regenerate from the project root and run the schema test.

```powershell
.\.venv\Scripts\python.exe -c "import json; from pathlib import Path; from app.schemas import Qualification; Path('prompts/qualification.schema.json').write_text(json.dumps(Qualification.model_json_schema(), indent=2)+'\n', encoding='utf8')"
.\.venv\Scripts\python.exe -m pytest tests/test_qualification.py -k test_schema -q
```
