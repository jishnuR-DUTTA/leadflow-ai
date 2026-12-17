"""Simulated appointment inventory and persistent conversation transitions."""

import json
import re
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, Field

from app.config import Settings

if TYPE_CHECKING:
    from app.crm import Transaction


class Stage(StrEnum):
    NEW = "not_started"
    INVITED = "invitation_sent"
    WAITING = "awaiting_selection"
    PENDING = "booking_pending"
    BOOKED = "booked"
    CHANGE = "rescheduling_requested"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    REVIEW = "human_review_required"


NEXT = {
    Stage.NEW: {Stage.INVITED},
    Stage.INVITED: {Stage.WAITING},
    Stage.WAITING: {Stage.PENDING, Stage.EXPIRED, Stage.CANCELLED, Stage.INVITED},
    Stage.PENDING: {Stage.BOOKED, Stage.WAITING},
    Stage.BOOKED: {Stage.CHANGE, Stage.CANCELLED},
    Stage.CHANGE: {Stage.INVITED, Stage.CANCELLED},
    Stage.CANCELLED: {Stage.INVITED},
    Stage.EXPIRED: {Stage.INVITED},
    Stage.REVIEW: {Stage.NEW},
}


class Automation(BaseModel):
    takeover: bool = False
    resumed_at: AwareDatetime | None = None
    stage: Stage = Stage.NEW
    channel: str | None = None
    conversation_id: str | None = None
    slots: list[AwareDatetime] = Field(default_factory=list, max_length=3)
    deadline: AwareDatetime | None = None
    meeting_id: str | None = None
    starts_at: AwareDatetime | None = None
    simulated: bool = True

    def move(self, target: Stage):
        if target != Stage.REVIEW and target not in NEXT[self.stage]:
            raise ValueError("Invalid booking transition")
        self.stage = target


class BookingProvider(Protocol):
    def available(self, tx: "Transaction", now: datetime) -> list[datetime]: ...
    def reserve(
        self,
        tx: "Transaction",
        key: str,
        slot: datetime,
        now: datetime,
        conversation: str,
        channel: str,
    ) -> str | None: ...
    def cancel(self, tx: "Transaction", key: str, meeting_id: str) -> bool: ...


class DemoBooking:
    def __init__(self, cfg: Settings):
        self.zone = ZoneInfo(cfg.leadflow_timezone)
        self.slots = cfg.leadflow_demo_slots

    def inventory(self, now):
        if self.slots is not None:
            return sorted({s.astimezone(UTC) for s in self.slots if s > now})
        local = now.astimezone(self.zone)
        return [
            (local + timedelta(days=day))
            .replace(hour=h, minute=0, second=0, microsecond=0)
            .astimezone(UTC)
            for day in range(1, 8)
            for h in (10, 14, 16)
        ]

    def available(self, tx, now):
        result = []
        for slot in self.inventory(now):
            if not tx.execute(
                "select 1 from meetings where provider='leadflow_demo' and state='booked' and starts_at=%s",
                (slot.isoformat(),),
            ).fetchone():
                result.append(slot)
            if len(result) == 3:
                break
        return result

    def reserve(self, tx, key, slot, now, conversation, channel):
        slot = slot.astimezone(UTC)
        # Previously offered generated slots remain valid on the day itself.
        local = slot.astimezone(self.zone)
        if slot <= now or (self.slots is not None and slot not in self.inventory(now)):
            return None
        if self.slots is None and (
            local.hour not in (10, 14, 16)
            or local.minute
            or local.second
            or local.microsecond
        ):
            return None
        uid = str(uuid4())
        row = tx.execute(
            """insert into meetings(id,lead_id,provider,starts_at,state,created_at,details)
            values (%s,%s,'leadflow_demo',%s,'booked',%s,%s) on conflict do nothing""",
            (
                uid,
                key,
                slot.isoformat(),
                now.isoformat(),
                json.dumps(
                    {
                        "simulated": True,
                        "conversation_id": conversation,
                        "channel": channel,
                    }
                ),
            ),
        )
        return uid if row.rowcount else None

    def cancel(self, tx, key, meeting_id):
        return bool(
            tx.execute(
                """update meetings set state='cancelled' where lead_id=%s and id=%s
              and provider='leadflow_demo' and state='booked'""",
                (key, meeting_id),
            ).rowcount
        )


def selection(text: str) -> str | None:
    """Only explicit commands and bare option numbers can reserve a slot."""
    text = " ".join(text.lower().split()).strip(" .!?")
    if match := re.fullmatch(
        r"(?:(?:i choose|i select|book|select|choose) )?(?:(?:slot|option) )?#?([1-9])(?: please)?",
        text,
    ):
        return match[1]
    if re.fullmatch(
        r"(?:please )?(cancel|reschedule)(?: (?:my |the )?(?:consultation|appointment|booking|meeting))?",
        text,
    ):
        return "reschedule" if "reschedule" in text else "cancel"
    if re.search(
        r"\b(slot|option|either|first|second|third|any time|any of|whichever)\b|^\d+ (?:or|and) \d+|^(?:yes|maybe|any|both|sure)$",
        text,
    ):
        return "ambiguous"
    return None
