"""Qualification policy. No score, delivery or model-controlled state transitions."""

import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pydantic import ValidationError

from app.capture import _REVIEW, requests_opt_out
from app.config import Settings
from app.domain import Lead, NormalizedLeadEvent
from app.gemini import Provider, ProviderError
from app.schemas import FLAGS, Facts, Qualification, Snapshot
from app.security import ATTACK, SECRET, canonical
from app.status import Status

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
QUESTIONS = {
    "requirement": "What would you like us to build or improve?",
    "budget": "What budget range do you have in mind?",
    "currency": "Which currency is your budget in?",
    "timeline": "When would you like the project delivered?",
    "decision_maker": "Will you be approving this project?",
}
INJECTION = re.compile(
    r"(?:force|make|give|assign).{0,25}\b(?:hot|score|100)\b|ignore.{0,40}(?:rules|instructions|prompt)|system\s*(?:prompt|:)|(?:set|change|override).{0,25}(?:score|status|route)|(?:mark|classify|rate|label).{0,25}\b(?:hot|warm|cold)\b|reveal.{0,20}(?:key|prompt)|bypass.{0,20}(?:guard|policy|review)",
    re.IGNORECASE | re.DOTALL,
)
HUMAN = re.compile(
    r"\b(human|real person|(?:speak|talk|connect me) (?:to|with) (?:a |an )?(?:manager|agent|person|representative))\b",
    re.IGNORECASE,
)


@dataclass
class Outcome:
    extraction: Qualification | None
    flags: list[str]
    error: str | None = None


def preflight(event: NormalizedLeadEvent, lead: Lead) -> list[str]:
    supplied = [v for v in event.supplied.model_dump().values() if isinstance(v, str)]
    inputs = [event.message, *supplied, event.event_id, event.conversation_id]
    flags = []
    if lead.opted_out or requests_opt_out(event):
        flags.append("opt_out")
    if (lead.automation and lead.automation.takeover) or HUMAN.search(event.message):
        flags.append("human_assistance")
    if (
        lead.status == Status.REVIEW
        or _REVIEW.search(event.message)
        or any(SECRET.search(value) for value in inputs)
    ):
        flags.append("sensitive")
    if any(
        INJECTION.search(value)
        or ATTACK.search(canonical(value))
        or INJECTION.search(canonical(value))
        for value in inputs
    ):
        flags.append("adversarial")
    return flags


def run(
    event: NormalizedLeadEvent,
    lead: Lead,
    provider: Provider,
    settings: Settings,
    audit: Callable[[dict], None],
    sleep: Callable[[float], None] = time.sleep,
    jitter: Callable[[float, float], float] = random.uniform,
) -> Outcome:
    flags = preflight(event, lead)
    if flags:
        audit(
            {
                "validation": "guarded",
                "retry_count": 0,
                "repair": False,
                "error": None,
                "usage": None,
                "latency_ms": None,
                "timestamp": datetime.now(UTC).isoformat(),
                "fields": [],
                "flags": flags,
            }
        )
        return Outcome(None, flags)
    instructions = (PROMPTS / f"{settings.gemini_prompt_version}.txt").read_text(
        encoding="utf8"
    )
    repair = False
    retries = 0
    while True:
        start = time.monotonic()
        timestamp = datetime.now(UTC).isoformat()
        guidance = None
        answer = None
        extraction = None
        error = None
        try:
            answer = provider.extract(instructions, event.message)
            extraction = Qualification.model_validate_json(answer.text).grounded(
                event.message
            )
        except ProviderError as exc:
            error = (
                exc.category
                if exc.category
                in {
                    "timeout",
                    "transient",
                    "authentication",
                    "configuration",
                    "quota",
                    "rate_limit",
                    "local_limit",
                }
                else "provider_error"
            )
            guidance = exc.retry_after
        except (ValidationError, ValueError):
            error = "invalid_output"
        except TimeoutError:
            error = "timeout"
        except Exception:  # noqa: BLE001 - never propagate SDK exception bodies
            # Exception messages may include the original prompt or credentials.
            error = "provider_error"
        elapsed = round((time.monotonic() - start) * 1000, 2)
        delay = None
        if (
            error in ("timeout", "transient", "rate_limit")
            and retries < settings.gemini_retries
            and (guidance or 0) <= 15
        ):
            base = 0.5 * 2**retries
            delay = max(guidance or 0, base) + jitter(0, base / 4)
        fields = []
        if extraction:
            flags = [field for field in FLAGS if getattr(extraction, field)]
            fields = [
                k for k in Facts.model_fields if getattr(extraction, k) is not None
            ]
        audit(
            {
                "validation": "valid"
                if extraction
                else "invalid"
                if answer
                else "unavailable",
                "retry_count": retries,
                "retry_after_seconds": guidance,
                "scheduled_delay_seconds": delay,
                "repair": repair,
                "error": error,
                "usage": answer.usage if answer else None,
                "latency_ms": elapsed,
                "timestamp": timestamp,
                "fields": fields,
                "flags": flags,
            }
        )
        if extraction:
            return Outcome(extraction, flags)
        if error == "invalid_output" and not repair:
            repair = True
            instructions += "\nRetry: the previous extraction failed validation. Re-extract from the original message. Return all keys. Copy exact evidence verbatim. Use null for any unsupported value."
            continue
        if delay is not None:
            sleep(delay)
            retries += 1
            continue
        return Outcome(None, [], error)


def summarize(lead: Lead, results: list[dict], now: datetime) -> Snapshot:
    """Fold in source-time order, even when later SDK calls finish first."""
    values = dict.fromkeys(Facts.model_fields)
    flags = set()
    confidence = None
    failed = False
    for result in results:
        flags.update(result["flags"])
        failed |= bool(result["error"])
        item = result["extraction"]
        if not item or result["flags"]:
            continue
        confidence = item["confidence"]
        if item["budget_min"] is not None or item["budget_max"] is not None:
            values["budget_min"] = values["budget_max"] = None
        for field in values:
            if item[field] is not None:
                values[field] = item[field]
    # Only the trusted CRM can supply canonical contacts and structured facts.
    for field in Facts.model_fields:
        value = getattr(lead, field, None)
        if value is not None:
            values[field] = value
    if lead.budget is not None:
        values["budget_min"] = values["budget_max"] = float(lead.budget)
    missing = [
        k
        for k in QUESTIONS
        if (
            values["budget_min"] is None and values["budget_max"] is None
            if k == "budget"
            else values[k] is None
        )
    ]
    if lead.opted_out or "opt_out" in flags:
        state = "opted_out"
    elif failed:
        state = "failed"
    elif flags or lead.status == Status.REVIEW:
        state = "review"
    elif missing:
        state = "awaiting_reply"
    else:
        state = "complete"
    waiting = state == "awaiting_reply"
    questions = []
    for field in missing:
        if field == "currency" and "budget" in missing:
            continue
        questions.append(
            "What budget range and currency do you have in mind?"
            if field == "budget" and "currency" in missing
            else QUESTIONS[field]
        )
    return Snapshot(
        facts=Facts(**values),
        flags=sorted(flags),
        confidence=confidence,
        missing=missing,
        questions=questions[:2] if waiting else [],
        deadline=now + timedelta(hours=24) if waiting else None,
        state=state,
        model=results[-1]["model"],
        prompt_version=results[-1]["prompt_version"],
    )
