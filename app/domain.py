from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.identity import normalize_email, normalize_phone
from app.status import Status

Channel = Literal["instagram", "website"]
Email = Annotated[str, AfterValidator(normalize_email)]
Phone = Annotated[str, AfterValidator(normalize_phone)]


class Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        str_min_length=1,
        hide_input_in_errors=True,
    )


class Details(Model):
    name: str | None = None
    company: str | None = None
    location: str | None = None
    requirement: str | None = None
    budget: Decimal | None = Field(None, ge=0, allow_inf_nan=False)
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    timeline: str | None = None
    decision_maker: bool | None = None
    score: int | None = Field(None, ge=0, le=100)
    classification: Literal["Hot", "Warm", "Cold"] | None = None
    scoring_reason: str | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    signals: list[str] | None = None
    owner: str | None = None


class Lead(Details):
    id: UUID
    source: Channel
    source_history: list[Channel]
    source_ids: dict[Channel, str]
    email: Email | None = None
    phone: Phone | None = None
    status: Status
    opted_out: bool
    created_at: datetime
    updated_at: datetime


class Action(Model):
    key: str
    kind: Literal["clarification", "booking", "followup", "nurture"]


class Command(Model):
    """One trusted persistence operation. Never bind directly to a public payload."""

    source: Literal["instagram", "website", "internal"]
    event_id: str
    lead_id: UUID | None = None
    source_id: str | None = None
    email: Email | None = None
    phone: Phone | None = None
    details: Details = Field(default_factory=Details)
    status: Status | None = None
    reply: bool = False
    sensitive: bool = False
    action: Action | None = None

    @model_validator(mode="after")
    def validate_target(self) -> Self:
        if self.source == "internal" and (not self.lead_id or self.source_id):
            raise ValueError("Internal writes require a lead ID and no channel ID")
        return self

    def identities(self) -> dict[str, str]:
        items = {"email": self.email, "phone": self.phone, self.source: self.source_id}
        return {key: value for key, value in items.items() if value is not None}


class Result(Model):
    lead_id: UUID | None
    outcome: Literal["applied", "conflict", "queued"]
    replay: bool = False


class Activity(Model):
    id: UUID
    lead_id: UUID
    kind: str
    status: Status
    created_at: datetime
