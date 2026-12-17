"""Persisted, non-executable policy outputs."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Grade = Literal["Hot", "Warm", "Cold"]
Intent = Literal[
    "suppress", "human_review", "clarify", "consultation", "follow_up", "nurture"
]


class Signal(BaseModel):
    points: int = Field(ge=0, le=25)
    reason: str
    evidence: str


class Score(BaseModel):
    total: int = Field(ge=0, le=100)
    classification: Grade
    dimensions: dict[str, Signal]
    rationale: str
    version: str
    revision: str | None = None


class Confidence(BaseModel):
    value: float = Field(ge=0, le=1)
    model: float
    coverage: float
    evidence: float
    valid: bool
    conflicts: list[str]


class Route(BaseModel):
    intent: Intent
    reason: str
    review: bool = False


class Decision(BaseModel):
    trace_id: str
    score: Score | None
    confidence: Confidence
    route: Route
    on_expiry: Route | None = None
    flags: list[str]
    scored_at: datetime | None
    decided_at: datetime
    model: str
    prompt_version: str
    version: str
    revision: str | None = None
    missing: list[str]
    proposed: list[str]
    status: str
