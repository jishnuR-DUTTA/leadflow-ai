"""Transactional action planning and booking replies for LangGraph."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app import templates
from app.booking import Automation, BookingProvider, DemoBooking, Stage, selection
from app.crm import insert, read_lead
from app.handover import activity, cancel_pending, change, escalate, held, save_control
from app.qualification import preflight
from app.status import Status


@dataclass(frozen=True)
class Reference:
    source: str
    event_id: str
    conversation_id: str

    @classmethod
    def of(cls, event):
        return cls(event.source, event.event_id, event.conversation_id)


def enqueue(tx, lead, ref, kind, now, *, due=None, extra=None):
    key = hashlib.sha256(
        json.dumps([str(lead.id), ref.source, ref.event_id, kind]).encode()
    ).hexdigest()
    decision = lead.qualification.workflow if lead.qualification else None
    details = {
        "simulated": True,
        "trace_id": decision.trace_id if decision else None,
        **(extra or {}),
    }
    tx.execute(
        """insert into outbound_actions(idempotency_key,lead_id,kind,created_at,source,event_id,
        conversation_id,due_at,attempts,max_attempts,template_version,details)
        values (%s,%s,%s,%s,%s,%s,%s,%s,0,3,%s,%s) on conflict(idempotency_key) do nothing""",
        (
            key,
            str(lead.id),
            kind,
            now.isoformat(),
            ref.source,
            ref.event_id,
            ref.conversation_id,
            (due or now).isoformat(),
            templates.VERSION,
            json.dumps(details),
        ),
    )
    return key


def latest(tx, lead, ref):
    row = tx.execute(
        """select w.source,w.event_id from webhook_events w join activities a on a.id=w.activity_id
        where w.lead_id=%s order by a.created_at desc,a.id desc limit 1""",
        (str(lead.id),),
    ).fetchone()
    return bool(row and row["source"] == ref.source and row["event_id"] == ref.event_id)


def plan(tx, lead, ref, decision, now, cfg):
    intent = decision.intent
    if decision.review:
        flags = lead.qualification.flags
        reason = next(
            (
                flag
                for flag in ("adversarial", "human_assistance", "sensitive")
                if flag in flags
            ),
            decision.reason,
        )
        escalate(tx, lead, ref, reason, now)
    if intent in ("suppress", "human_review"):
        cancel_pending(tx, lead.id, now, intent)
        return
    if held(tx, lead) or not latest(tx, lead, ref):
        return
    auto = lead.automation or Automation()
    if auto.meeting_id:
        return
    if (
        auto.stage == Stage.WAITING
        and intent == "consultation"
        and auto.conversation_id == ref.conversation_id
        and auto.channel == ref.source
    ):
        # An unrelated reply is neither a slot choice nor a reason to repeat the invitation.
        return
    answered_warm = (
        intent == "follow_up"
        and ref.event_id != ref.conversation_id
        and tx.execute(
            """select 1 from outbound_actions where lead_id=%s and kind='warm'
           and conversation_id=%s and source=%s and state in ('pending','sent') limit 1""",
            (str(lead.id), ref.conversation_id, ref.source),
        ).fetchone()
    )
    cancel_pending(tx, lead.id, now, "superseded", "and details is not null")
    if auto.stage == Stage.WAITING:
        auto.move(Stage.CANCELLED)
        auto.slots = []
        auto.deadline = None
        save_control(tx, lead, now)
    if intent == "consultation":
        enqueue(tx, lead, ref, "invite", now)
    elif intent == "follow_up" and not answered_warm:
        enqueue(
            tx,
            lead,
            ref,
            "warm",
            now,
            due=now + timedelta(hours=cfg.leadflow_followup_hours),
        )
    elif intent == "nurture":
        change(tx, lead, Status.PARKED, now)
        activity(tx, lead, "parked", now)
    elif intent == "clarify":
        q = lead.qualification
        enqueue(tx, lead, ref, "clarify", now, extra={"questions": q.questions})
        enqueue(tx, lead, ref, "clarification_expiry", now, due=q.deadline)


def booking_reply(repo, cmd, key, token, provider: BookingProvider | None = None):
    """Consume an explicit booking turn under the same lead lock as the reservation."""
    event = cmd.capture
    choice = selection(event.message)
    if not cmd.reply or not choice:
        return False
    ref = Reference.of(event)
    provider = provider or DemoBooking(repo.settings)
    with repo.db.transaction() as tx:
        lead = read_lead(tx, key, lock=True)
        auto = lead.automation
        if (
            not auto
            or (auto.channel, auto.conversation_id) != (ref.source, ref.conversation_id)
            or auto.stage not in (Stage.WAITING, Stage.BOOKED)
            or preflight(event, lead)
            or held(tx, lead)
        ):
            return False
        now = datetime.now(UTC)
        result = {"booking_event": True, "flags": [], "error": None, "extraction": None}
        won = tx.execute(
            """update webhook_events set qualification_result=%s,qualification_claim=null,qualification_until=null
            where source=%s and event_id=%s and qualification_claim=%s""",
            (json.dumps(result), ref.source, ref.event_id, token),
        )
        if not won.rowcount:
            return True

        def move(stage):
            auto.move(stage)
            activity(tx, lead, "booking_" + stage.value, now)

        # Another customer turn may have committed capture while its safety
        # assessment is still in flight. Do not reserve against stale consent.
        unfinished = tx.execute(
            """select 1 from webhook_events where lead_id=%s
            and normalized_event is not null and qualification_claim is not null
            and qualification_result is null limit 1""",
            (key,),
        ).fetchone()
        if unfinished and choice != "cancel":
            escalate(tx, lead, ref, "pending_qualification", now, booking=True)
            return True
        if choice in ("cancel", "reschedule"):
            if auto.meeting_id and not provider.cancel(tx, key, auto.meeting_id):
                escalate(
                    tx, lead, ref, "booking_cancellation_conflict", now, booking=True
                )
                return True
            cancel_pending(tx, key, now, "booking_change")
            auto.meeting_id = None
            auto.starts_at = None
            auto.deadline = None
            auto.slots = []
            move(
                Stage.CHANGE
                if choice == "reschedule" and auto.stage == Stage.BOOKED
                else Stage.CANCELLED
            )
            enqueue(
                tx, lead, ref, "invite" if choice == "reschedule" else "cancel", now
            )
        elif auto.stage == Stage.BOOKED:
            activity(tx, lead, "already_booked", now)
        elif not auto.deadline or now >= auto.deadline or lead.classification != "Hot":
            move(Stage.EXPIRED)
            escalate(tx, lead, ref, "booking_expired", now, booking=True)
        elif choice == "ambiguous" or int(choice) > len(auto.slots):
            cancel_pending(
                tx, key, now, "new_selection", "and kind in ('selection','conflict')"
            )
            enqueue(tx, lead, ref, "selection", now)
        else:
            slot = auto.slots[int(choice) - 1]
            move(Stage.PENDING)
            uid = provider.reserve(tx, key, slot, now, ref.conversation_id, ref.source)
            cancel_pending(
                tx,
                key,
                now,
                "selection_received",
                "and kind in ('selection','conflict')",
            )
            if uid:
                move(Stage.BOOKED)
                auto.meeting_id = uid
                auto.starts_at = slot
                auto.deadline = None
                auto.slots = []
                cancel_pending(tx, key, now, "booked", "and kind='booking_expiry'")
                enqueue(tx, lead, ref, "confirmation", now, extra={"meeting_id": uid})
            else:
                move(Stage.WAITING)
                enqueue(tx, lead, ref, "conflict", now)
        save_control(tx, lead, now)
        insert(
            tx,
            "audit_logs",
            id=str(uuid4()),
            lead_id=key,
            source=ref.source,
            event_id=ref.event_id,
            created_at=now.isoformat(),
            decision="simulated_booking_" + auto.stage.value,
            masked_output=json.dumps({"trace_id": token, "simulated": True}),
        )
    return True
