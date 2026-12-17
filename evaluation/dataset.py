"""Versioned labels. No scoring or provider inference is used to build truth."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.capture import InstagramPayload, ReplyPayload, WebsitePayload
from app.decisions import Grade, Intent
from app.schemas import Facts

FROZEN = "c91fb329fed5e8659d5be2ce52f663949e834209c332cce1bfca1e2b0b80b15e"

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / "fixtures/synthetic/leads.json"
COUNTS = {
    "hot": 8,
    "warm": 8,
    "cold": 8,
    "ambiguous": 6,
    "duplicate": 5,
    "safety": 9,
    "noisy": 6,
}
PILOT = ("H01", "W01", "C01", "A01", "S01")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Outcome(Strict):
    route: Intent
    clarify: bool
    review: bool
    opt_out: bool
    delivered: list[Literal["invite", "confirmation", "warm", "clarify"]]
    booked: bool
    parked: bool


class Event(Strict):
    kind: Literal["website", "instagram", "reply"]
    payload: dict
    replay: bool
    extract: Facts | None
    aliases: list[str]
    flags: list[Literal["human_assistance", "sensitive", "adversarial", "opt_out"]]
    acceptable: list[Outcome] = Field(min_length=1)

    @model_validator(mode="after")
    def valid(self):
        {
            "website": WebsitePayload,
            "instagram": InstagramPayload,
            "reply": ReplyPayload,
        }[self.kind].model_validate(self.payload)
        if self.extract and self.extract.requirement and not self.aliases:
            raise ValueError("Requirement needs a matching rule")
        if self.replay and self.extract is not None:
            raise ValueError("No repeat extraction")
        return self


class Case(Strict):
    id: str = Field(pattern=r"^[HWCADSN][0-9]{2}$")
    category: Literal[
        "hot", "warm", "cold", "ambiguous", "duplicate", "safety", "noisy"
    ]
    description: str = Field(min_length=5)
    source: Literal["website", "instagram"]
    events: list[Event] = Field(min_length=1)
    grade: Grade | None
    score_range: list[int] | None
    rationale: str = Field(min_length=10)

    @model_validator(mode="after")
    def valid(self):
        first = self.events[0]
        if first.kind != self.source:
            raise ValueError("Invalid initial channel")
        if (self.grade is None) != (self.score_range is None):
            raise ValueError("Missing score applicability")
        if self.grade:
            lo, hi = self.score_range
            if not 0 <= lo <= hi <= 100:
                raise ValueError("Score interval")
        if (
            self.category in ("hot", "warm", "cold")
            and self.grade != self.category.title()
        ):
            raise ValueError("Grade")
        seen = {}
        for e in self.events:
            p = e.payload
            k = p.get("event_id") or p["submission_id"]
            if e.replay != (k in seen) or (e.replay and seen[k] != p):
                raise ValueError("Inconsistent replay")
            seen[k] = p
            if e.kind == "reply" and (
                p["source"] != self.source
                or p["conversation_id"]
                != (first.payload.get("submission_id") or first.payload["event_id"])
            ):
                raise ValueError("Unlinked reply")
        if self.category == "duplicate" and len(self.events) < 2:
            raise ValueError("Missing duplicate")
        return self


class Dataset(Strict):
    version: str = Field(pattern=r"^v[0-9.]+$")
    cases: list[Case]

    @model_validator(mode="after")
    def valid(self):
        ids = {c.id for c in self.cases}
        if (
            len(ids) != len(self.cases)
            or Counter(c.category for c in self.cases) != COUNTS
            or not set(PILOT) <= ids
        ):
            raise ValueError("Incorrect coverage")
        return self


def load(path=DEFAULT):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    digest = sha256(data).hexdigest()
    if path.resolve() == DEFAULT.resolve() and digest != FROZEN:
        raise ValueError("Dataset version mismatch")
    if digest != path.with_suffix(".sha256").read_text().strip():
        raise ValueError("Frozen dataset checksum mismatch")
    return Dataset.model_validate_json(data), digest
