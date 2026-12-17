"""Inbound simulator contracts and deterministic pre-qualification policy."""

import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator

from app.domain import (
    Channel,
    Command,
    Details,
    Email,
    Model,
    NormalizedLeadEvent,
    Phone,
    SuppliedFacts,
)
from app.security import SECRET, canonical
from app.status import Status

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.:@-]{1,128}$")]
ShortText = Annotated[str, Field(max_length=160)]


class Message(Model):
    message: str = Field(max_length=4000)
    timestamp: AwareDatetime
    consent: StrictBool | None = None

    @field_validator("*", mode="before")
    @classmethod
    def opaque_ids(cls, value, info):
        if (
            info.field_name
            in {"submission_id", "conversation_id", "event_id", "sender_id"}
            and isinstance(value, str)
            and (SECRET.search(value) or re.search(r"\S+@\S+\.\S+", value))
        ):
            raise ValueError("Use opaque identifiers")
        return value

    @field_validator("timestamp", mode="before")
    @classmethod
    def require_iso(cls, value: object) -> object:
        if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}T", value):
            raise ValueError("Expected ISO 8601 with timezone")
        return value

    @field_validator("timestamp")
    @classmethod
    def utc_time(cls, value: datetime) -> datetime:
        if value > datetime.now(UTC) + timedelta(minutes=5) or value.year < 1970:
            raise ValueError("Timestamp outside accepted range")
        return value.astimezone(UTC)

    @field_validator("*", mode="before")
    @classmethod
    def valid_text(cls, value: object) -> object:
        if isinstance(value, str) and re.search(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", value
        ):
            raise ValueError("Unsupported control character")
        return value


class ContactMessage(Message):
    email: Email | None = Field(None, max_length=254)
    phone: Phone | None = Field(None, max_length=32)

    @field_validator("email")
    @classmethod
    def contact_email(cls, value: str | None) -> str | None:
        if value:
            local, host = value.split("@")
            if (
                len(local) > 64
                or local.startswith(".")
                or local.endswith(".")
                or ".." in local
                or any(
                    not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                    for part in host.split(".")
                )
            ):
                raise ValueError("Invalid email")
        return value


class InstagramPayload(ContactMessage):
    event_id: Identifier
    sender_id: Identifier
    username: str = Field(pattern=r"^@?[A-Za-z0-9_.]{1,30}$")
    event_type: Literal["dm", "comment", "lead_form"]

    def normalize(self) -> NormalizedLeadEvent:
        return NormalizedLeadEvent(
            source="instagram",
            event_id=self.event_id,
            conversation_id=self.event_id,
            event_type=self.event_type,
            timestamp=self.timestamp,
            message=self.message,
            supplied=SuppliedFacts(
                sender_id=self.sender_id,
                username=self.username,
                email=self.email,
                phone=self.phone,
                consent=self.consent,
            ),
        )


class WebsitePayload(ContactMessage):
    submission_id: Identifier
    name: ShortText
    company: ShortText | None = None
    location: ShortText | None = None
    budget: Decimal | None = Field(
        None, ge=0, max_digits=15, decimal_places=2, allow_inf_nan=False
    )
    currency: str | None = Field(None, pattern="^[A-Z]{3}$")
    timeline: ShortText | None = None

    @model_validator(mode="after")
    def check_contact(self) -> Self:
        if not (self.email or self.phone):
            raise ValueError("Email or phone required")
        return self

    def normalize(self) -> NormalizedLeadEvent:
        return NormalizedLeadEvent(
            source="website",
            event_id=self.submission_id,
            conversation_id=self.submission_id,
            event_type="submission",
            message=self.message,
            timestamp=self.timestamp,
            supplied=SuppliedFacts(
                **self.model_dump(exclude={"submission_id", "message", "timestamp"})
            ),
        )


class ReplyPayload(Message):
    source: Channel
    event_id: Identifier
    conversation_id: Identifier

    def normalize(self) -> NormalizedLeadEvent:
        return NormalizedLeadEvent(
            source=self.source,
            event_id=self.event_id,
            conversation_id=self.conversation_id,
            event_type="reply",
            message=self.message,
            timestamp=self.timestamp,
            supplied=SuppliedFacts(consent=self.consent),
        )


_STOP = re.compile(
    r"\b(?:unsubscribe|opt[ -]?out|stop (?:all )?(?:messages|emails|contact)|"
    r"stop (?:messaging|texting|contacting|calling|e-?mailing)(?: me| us)?|"
    r"(?:do not|don['’]t|never) (?:contact|e-?mail|message|text|call|reach out to) (?:me|us)|"
    r"(?:do not|don['’]t|never) contact|"
    r"(?:(?:do not|don['’]t|never) send|stop sending) (?:me |us )?(?:any )?(?:more )?(?:e-?mails?|messages?|texts?)|"
    r"no more (?:e-?mails?|messages?|texts?)|"
    r"(?:remove (?:me|us|my e-?mail(?: address)?) from|take (?:me|us) off) "
    r"(?:(?:your|the|this|all) )?(?:(?:mailing|marketing|e-?mail|contact|distribution) )?lists?)\b"
    r"|^(?:please )?stop(?:[.!;,]|[ ]*$)",
    re.IGNORECASE,
)


def requests_opt_out(event: NormalizedLeadEvent) -> bool:
    return event.supplied.consent is False or bool(
        _STOP.search(" ".join(event.message.split()))
        or _STOP.search(canonical(event.message))
    )


_REVIEW = re.compile(
    r"\b(complaint|complain|lawyer|legal (?:action|notice|threat|proceedings)|attorney|take (?:you|this) to court|sue|lawsuit|abuse|abusive|idiot|scam|fraud|harassment|human|real person|(?:speak|talk|connect me) (?:to|with) (?:a |an )?(?:manager|agent|person|representative))\b",
    re.IGNORECASE,
)


def as_command(event: NormalizedLeadEvent, lead_id: UUID | None = None) -> Command:
    facts = event.supplied
    suppress = requests_opt_out(event)
    return Command(
        source=event.source,
        event_id=event.event_id,
        lead_id=lead_id,
        source_id=facts.sender_id,
        email=facts.email,
        phone=facts.phone,
        details=Details(**facts.model_dump(include=set(Details.model_fields))),
        reply=event.event_type == "reply",
        sensitive=bool(_REVIEW.search(event.message)),
        status=Status.OUT if suppress else None,
        capture=event,
    )
