"""Operator controls and review records. Always lock the lead before a review."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.booking import Automation, Stage
from app.crm import insert, read_lead
from app.status import Status, check_transition


def decode(value):
    return json.loads(value) if isinstance(value, str) else value


def activity(tx, lead, kind, now):
    insert(
        tx,
        "activities",
        id=str(uuid4()),
        lead_id=str(lead.id),
        status=lead.status.value,
        kind=kind,
        created_at=now.isoformat(),
    )


def save_control(tx, lead, now):
    tx.execute(
        """update leads set automation=%s,status=%s,opted_out=%s,owner=%s,updated_at=%s where id=%s""",
        (
            lead.automation.model_dump_json(),
            lead.status.value,
            lead.opted_out,
            lead.owner,
            now.isoformat(),
            str(lead.id),
        ),
    )


def change(tx, lead, target, now):
    check_transition(lead.status, target)
    lead.status = target
    tx.execute(
        "update leads set status=%s,updated_at=%s where id=%s",
        (target.value, now.isoformat(), str(lead.id)),
    )


def cancel_pending(tx, key, now, reason, condition=""):
    tx.execute(
        """update outbound_actions set state='cancelled',last_error=%s,completed_at=%s
        where lead_id=%s and state='pending' """
        + condition,
        (reason, now.isoformat(), str(key)),
    )


def held(tx, lead):
    return (
        lead.opted_out
        or lead.status in (Status.REVIEW, Status.CLOSED, Status.OUT)
        or (lead.automation and lead.automation.takeover)
        or bool(
            tx.execute(
                "select 1 from human_reviews where lead_id=%s and resolved_at is null limit 1",
                (str(lead.id),),
            ).fetchone()
        )
    )


def escalate(tx, lead, ref, reason, now, *, booking=False):
    key = str(lead.id)
    auto = lead.automation or Automation()
    lead.automation = auto
    auto.takeover = True
    lead.owner = lead.owner or "review.team"
    if booking and not auto.meeting_id:
        auto.move(Stage.REVIEW)
    if not lead.opted_out:
        check_transition(lead.status, Status.REVIEW)
        lead.status = Status.REVIEW
    save_control(tx, lead, now)
    cancel_pending(tx, key, now, "human_review")
    q = lead.qualification
    flags = q.flags if q else []
    details = {
        "conversation_id": ref.conversation_id,
        "priority": "urgent" if flags or booking or lead.opted_out else "normal",
        "classification": lead.classification,
        "confidence": q.workflow.confidence.value
        if q and q.workflow
        else lead.confidence,
        "owner": lead.owner,
        "context": {
            "flags": flags,
            "missing": q.missing if q else [],
            "category": reason,
        },
        "status": "assigned" if lead.owner else "open",
        "notes": None,
    }
    tx.execute(
        """insert into human_reviews(id,lead_id,source,event_id,reason,candidates,created_at,details)
        values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict(source,event_id) do update
        set details=excluded.details,reason=excluded.reason where human_reviews.details is null""",
        (
            str(uuid4()),
            key,
            ref.source,
            ref.event_id,
            reason,
            json.dumps([key]),
            now.isoformat(),
            json.dumps(details),
        ),
    )


def review_view(row):
    data = dict(row)
    details = decode(data.pop("details")) or {}
    data.pop("candidates", None)
    return {
        "status": "resolved" if data["resolved_at"] else "open",
        "priority": "normal",
        "owner": None,
        "conversation_id": None,
        **data,
        **details,
    }


def edit_review(db, review_id, *, owner=None, notes=None):
    now = datetime.now(UTC)
    with db.transaction() as tx:
        args = (str(review_id),)
        row = tx.execute(
            "select lead_id from human_reviews where id=%s", args
        ).fetchone()
        if not row:
            raise KeyError()
        lead = read_lead(tx, str(row["lead_id"]), lock=True) if row["lead_id"] else None
        row = tx.execute(
            "select * from human_reviews where id=%s" + tx.for_update, args
        ).fetchone()
        if row["resolved_at"]:
            raise ValueError("Already resolved")
        data = decode(row["details"]) or {}
        if owner:
            data.update(owner=owner, status="assigned")
            if lead:
                lead.owner = owner
        else:
            data.update(notes=notes, status="resolved")
        tx.execute(
            "update human_reviews set details=%s,resolved_at=%s where id=%s",
            (json.dumps(data), None if owner else now.isoformat(), *args),
        )
        if lead:
            lead.automation = lead.automation or Automation()
            lead.automation.takeover = True
            save_control(tx, lead, now)
            cancel_pending(tx, lead.id, now, "review_hold")
            activity(tx, lead, "review_" + data["status"], now)
        return review_view(
            tx.execute("select * from human_reviews where id=%s", args).fetchone()
        )


def control(db, lead_id, operation, actor, verified=False):
    now = datetime.now(UTC)
    with db.transaction() as tx:
        lead = read_lead(tx, str(lead_id), lock=True)
        now = max(datetime.now(UTC), lead.updated_at + timedelta(microseconds=1))
        auto = lead.automation or Automation()
        lead.automation = auto
        if operation == "takeover":
            auto.takeover = True
            lead.owner = actor
        else:
            if tx.execute(
                "select 1 from human_reviews where lead_id=%s and resolved_at is null",
                (str(lead_id),),
            ).fetchone():
                raise ValueError("Open review")
            if tx.execute(
                """select 1 from webhook_events where lead_id=%s and normalized_event is not null
                and (qualification_result is null or qualification_result->'pending' is not null)""",
                (str(lead_id),),
            ).fetchone():
                raise ValueError("Unfinished capture")
            if operation == "reconsent":
                if not verified or not lead.opted_out:
                    raise ValueError("Verified reconsent required")
                check_transition(lead.status, Status.QUALIFYING, verified_consent=True)
                lead.opted_out = False
                lead.status = Status.QUALIFYING
                auto.takeover = True
            elif operation == "release":
                if (
                    lead.opted_out
                    or lead.status == Status.CLOSED
                    or not (auto.takeover or lead.status == Status.REVIEW)
                ):
                    raise ValueError("Cannot release")
                auto.takeover = False
                if lead.status == Status.REVIEW:
                    check_transition(
                        lead.status, Status.QUALIFYING, operator_release=True
                    )
                    lead.status = Status.QUALIFYING
                if not auto.meeting_id:
                    auto = Automation()
                auto.resumed_at = now
                lead.automation = auto
                lead.owner = None
            else:
                raise ValueError("Unknown operation")
        cancel_pending(tx, lead.id, now, operation)
        save_control(tx, lead, now)
        activity(tx, lead, operation, now)
        event_id = str(uuid4())
        insert(
            tx,
            "webhook_events",
            event_id=event_id,
            source="internal",
            lead_id=str(lead.id),
            outcome="applied",
            fingerprint=event_id,
            created_at=now.isoformat(),
        )
        insert(
            tx,
            "audit_logs",
            id=str(uuid4()),
            lead_id=str(lead.id),
            source="internal",
            event_id=event_id,
            decision=operation,
            created_at=now.isoformat(),
            masked_input=json.dumps({"operator": actor, "verified": verified}),
        )
        return auto
