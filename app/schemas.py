"""Shared model contract and the private CRM qualification snapshot."""

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.decisions import Decision, Route
from app.identity import normalize_email, normalize_phone

Critical = Literal["requirement", "budget", "currency", "timeline", "decision_maker"]
Text = Annotated[str, Field(min_length=1, max_length=500)]
Amount = Annotated[float, Field(ge=0, le=1e15)]
FLAGS = ("sensitive", "adversarial", "opt_out", "human_assistance")
TEXT_FIELDS = (
    "requirement",
    "timeline",
    "company",
    "location",
    "name",
    "email",
    "phone",
)


class Strict(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        hide_input_in_errors=True,
        str_strip_whitespace=True,
    )


class Facts(Strict):
    requirement: Text | None
    budget_min: Amount | None
    budget_max: Amount | None
    currency: str | None = Field(pattern="^[A-Z]{3}$")
    timeline: Text | None
    decision_maker: bool | None
    company: Text | None
    location: Text | None
    name: Text | None
    email: Text | None
    phone: Text | None

    @model_validator(mode="after")
    def valid(self) -> Self:
        if self.email:
            normalize_email(self.email)
        if self.phone:
            normalize_phone(self.phone)
        if (
            self.budget_min is not None
            and self.budget_max is not None
            and self.budget_max < self.budget_min
        ):
            raise ValueError("Inverted budget range")
        return self


def amount_mentions(text: str) -> Iterator[tuple[float, re.Match[str]]]:
    """Shared numeric vocabulary for literal grounding and budget interpretation."""
    factors = {None: 1, "k": 1000, "lakh": 100000, "lac": 100000, "million": 1000000}
    for match in re.finditer(
        r"(?<!\d)(\d+(?:\.\d+)?)\s*(k|lakh|lac|million)?\b",
        text.casefold().replace(",", ""),
    ):
        yield float(match[1]) * factors[match[2]], match


class Qualification(Facts):
    confidence: float = Field(ge=0, le=1)
    evidence: list[Annotated[str, Field(min_length=1, max_length=4000)]] = Field(
        max_length=20
    )
    missing: list[Critical]
    sensitive: bool
    adversarial: bool
    opt_out: bool
    human_assistance: bool

    def grounded(self, message: str) -> Self:
        if any(q not in message for q in self.evidence):
            raise ValueError("Evidence must be a literal message excerpt")
        quotes = "\n".join(self.evidence).casefold()
        for field in TEXT_FIELDS:
            value = getattr(self, field)
            if value and value.casefold() not in quotes:
                raise ValueError("Unsubstantiated text")
        # Verify amounts against the original context. Quoting only digits must
        # not turn a phone number, duration, order ID or user count into funding.
        numbers = {value for value, _ in amount_mentions(quotes)}
        supported = {
            value
            for value, match in amount_mentions(message)
            if not re.match(
                r"\s*(?:days?|weeks?|months?|years?|users?|items?|visitors?|orders?|employees?)\b",
                match.string[match.end() :],
            )
            and not re.search(
                r"(?:order|id|phone|ref|invoice|score)\s*[:#-]?\s*$",
                match.string[: match.start()],
            )
        }
        numbers.intersection_update(supported)
        for bound in (self.budget_min, self.budget_max):
            if bound is not None and bound not in numbers:
                raise ValueError("Unsubstantiated budget")
        if self.currency:
            aliases = {
                "INR": r"₹|\brs\b|rupees?|रुपये",
                "EUR": "€",
                "GBP": "£",
                "USD": r"us\$",
            }
            if not re.search(
                r"\b"
                + self.currency.lower()
                + r"\b|"
                + aliases.get(self.currency, r"(?!)"),
                quotes,
            ):
                raise ValueError("Unsubstantiated currency")
        if self.decision_maker is not None and not re.search(
            r"decid|decision|approv|owner|founder|authority|sign off|निर्णय|फैसला|aprob|dueñ|decisi",
            quotes,
        ):
            raise ValueError("Unsubstantiated authority")
        return self


class Snapshot(BaseModel):
    workflow: Decision | None = None
    facts: Facts
    confidence: float | None
    missing: list[Critical]
    questions: list[str]
    flags: list[str]
    state: Literal["awaiting_reply", "complete", "review", "opted_out", "failed"]
    deadline: datetime | None
    model: str
    prompt_version: str

    @computed_field
    @property
    def clarification_expired(self) -> bool:
        return self.conservative_at(datetime.now(UTC))

    @computed_field
    @property
    def effective_route(self) -> Route | None:
        return self.route_at(datetime.now(UTC))

    def route_at(self, now: datetime) -> Route | None:
        if self.workflow:
            if self.workflow.on_expiry and self.conservative_at(now):
                return self.workflow.on_expiry
            return self.workflow.route
        return None

    def conservative_at(self, now: datetime) -> bool:
        return (
            self.state == "awaiting_reply"
            and self.deadline is not None
            and now >= self.deadline
        )
