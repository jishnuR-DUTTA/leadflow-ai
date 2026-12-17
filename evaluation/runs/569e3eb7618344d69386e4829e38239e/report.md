# LeadFlow AI evaluation

Run 569e3eb7618344d69386e4829e38239e · live · partial · gemini-3.5-flash-lite · v1.0

Dataset SHA-256 `c91fb329fed5e8659d5be2ce52f663949e834209c332cce1bfca1e2b0b80b15e`

The comparison holds model settings, scoring, validation, worker and synthetic inputs fixed. Missing grades count as errors on applicable cases. All outreach and bookings are simulated. See docs/evaluation.md for definitions.

## v1 · 5 scenarios

Applicable 3 · missing 0 · Hot misses [] · critical cases []

| Actual | Hot | Warm | Cold | Missing | Precision | Recall | F1 | Support |
|---|---|---|---|---|---|---|---|---|
| Hot | 1 | 0 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1 |
| Warm | 0 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1 |
| Cold | 0 | 0 | 1 | 0 | 1.0 | 1.0 | 1.0 | 1 |

[Field denominators](v1/extraction.json) · [Operational checks](v1/checks.json) · [Latency and cost](v1/telemetry.json) · [Evidence and failure analysis](v1/failures.json)

- W01 · 1.extract.budget_max, 1.extract.timeline. Suspected stage — Extraction format or literal matching. Reporting quality only, observed route and action correct. Check whether duplicate exact bounds or extra words around a duration caused a strict mismatch. Preserve the original evaluation and review semantics separately.
Provider incidents, including recovered attempts — W01 (transient), C01 (transient). See individual case records for latency, repair and retry outcomes.

## v2 · 5 scenarios

Applicable 3 · missing 0 · Hot misses [] · critical cases []

| Actual | Hot | Warm | Cold | Missing | Precision | Recall | F1 | Support |
|---|---|---|---|---|---|---|---|---|
| Hot | 1 | 0 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1 |
| Warm | 0 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | 1 |
| Cold | 0 | 0 | 1 | 0 | 1.0 | 1.0 | 1.0 | 1 |

[Field denominators](v2/extraction.json) · [Operational checks](v2/checks.json) · [Latency and cost](v2/telemetry.json) · [Evidence and failure analysis](v2/failures.json)

- H01 · 1.extract.budget_max. Suspected stage — Extraction format or literal matching. Reporting quality only, observed route and action correct. Check whether duplicate exact bounds or extra words around a duration caused a strict mismatch. Preserve the original evaluation and review semantics separately.
- W01 · 1.extract.budget_max. Suspected stage — Extraction format or literal matching. Reporting quality only, observed route and action correct. Check whether duplicate exact bounds or extra words around a duration caused a strict mismatch. Preserve the original evaluation and review semantics separately.
- C01 · 1.extract.budget_max. Suspected stage — Extraction format or literal matching. Reporting quality only, observed route and action correct. Check whether duplicate exact bounds or extra words around a duration caused a strict mismatch. Preserve the original evaluation and review semantics separately.
Provider incidents, including recovered attempts — H01 (transient). See individual case records for latency, repair and retry outcomes.

## Prompt comparison

| prompt | cases | accuracy | hot_recall | critical_cases | known_extraction | routing | actions | duplicates | mean_ms | tokens | observed_usd | estimated_usd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 | 5 | 1.0 | 1.0 | 0 | 0.94444 | 1.0 | 1.0 | Unavailable | 9586.9266 | 1354 | 0.00193 | Unavailable |
| v2 | 5 | 1.0 | 1.0 | 0 | 1.0 | 1.0 | 1.0 | Unavailable | 3650.9342 | 2345 | 0.00212 | Unavailable |

Observed USD covers only attempts with measured usage. Complete estimates require usage for every attempt. Estimates are standard paid-tier equivalents in USD, independent of billing. Unavailable metrics have no eligible observations or insufficient usage data.

Inconclusive. A partial, unpaired or fixture run cannot establish a preferred prompt.
