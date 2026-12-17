"""Durable due-work runner. One transaction per action, with lead-first lock order."""

import argparse
import json
import signal
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg

from app import templates
from app.actions import Reference, enqueue, latest, plan
from app.booking import Automation, BookingProvider, DemoBooking, Stage
from app.config import Settings
from app.crm import DatabaseUnavailable, SQLRepository, insert, read_lead
from app.delivery import (
    DeliveryProvider,
    DemoDelivery,
    PermanentFailure,
    TemporaryFailure,
)
from app.error_queue import backlog
from app.handover import activity, change, decode, escalate, held, save_control
from app.status import Status


def action_view(row):
    data = dict(row)
    details = decode(data.pop("details")) or {}
    status = {
        "sent": "delivered" if data["delivery_id"] else "completed",
        "cancelled": "suppressed"
        if data["last_error"]
        in ("suppressed", "message_limit", "control_hold", "human_review", "takeover")
        else "cancelled",
    }.get(data["state"], data["state"])
    return {**data, **details, "status": status, "action_id": data["idempotency_key"]}


class Worker:
    def __init__(
        self,
        db: SQLRepository,
        cfg: Settings,
        delivery: DeliveryProvider | None = None,
        booking: BookingProvider | None = None,
    ):
        self.db = db
        self.cfg = cfg
        self.delivery = delivery or DemoDelivery()
        self.booking = booking or DemoBooking(cfg)

    def run_once(self, now=None, limit=50, lead_id=None):
        if not self.cfg.leadflow_actions_enabled or (
            self.cfg.leadflow_queue_key and backlog(self.cfg.leadflow_queue_path)
        ):
            return 0
        now = now or datetime.now(UTC)
        if now.tzinfo is None:
            raise ValueError("Expected aware time")
        now = now.astimezone(UTC)
        with self.db.transaction() as tx:
            scope = " and lead_id=%s" if lead_id else ""
            args = (
                (now.isoformat(), str(lead_id), limit)
                if lead_id
                else (now.isoformat(), limit)
            )
            rows = tx.execute(
                """select lead_id,idempotency_key from outbound_actions a
                where state='pending' and due_at<=%s and details is not null
                and not exists (select 1 from webhook_events w where w.lead_id=a.lead_id and
                (w.qualification_claim is not null or w.qualification_result->'pending' is not null))"""
                + scope
                + " order by due_at,created_at,idempotency_key limit %s",
                args,
            ).fetchall()
        count = 0
        for row in rows:
            with self.db.transaction() as tx:
                lead = read_lead(tx, str(row["lead_id"]), lock=True)
                if self.cfg.leadflow_queue_key and backlog(
                    self.cfg.leadflow_queue_path
                ):
                    break
                if tx.execute(
                    """select 1 from webhook_events where lead_id=%s and
                        (qualification_claim is not null or qualification_result->'pending' is not null)
                        limit 1""",
                    (str(lead.id),),
                ).fetchone():
                    continue
                key = row["idempotency_key"]
                claim = tx.execute(
                    """update outbound_actions set attempts=attempts+1 where idempotency_key=%s
                    and state='pending' and due_at<=%s and attempts<max_attempts""",
                    (key, now.isoformat()),
                )
                if not claim.rowcount:
                    continue
                item = dict(
                    tx.execute(
                        "select * from outbound_actions where idempotency_key=%s",
                        (key,),
                    ).fetchone()
                )
                self.process(tx, lead, item, now)
                count += 1
        return count

    def process(self, tx, lead, item, now):
        started = time.monotonic()
        key = item["idempotency_key"]
        kind = item["kind"]
        ref = Reference(item["source"], item["event_id"], item["conversation_id"])
        details = decode(item["details"])
        auto = lead.automation or Automation()
        lead.automation = auto
        cfg = self.cfg
        q = lead.qualification

        def finish(state, error=None, receipt=None, due=None):
            if error:
                details.setdefault("first_failure", now.isoformat())
                details["latest_failure"] = now.isoformat()
            details["retryable"] = due is not None
            tx.execute(
                """update outbound_actions set state=%s,last_error=%s,delivery_id=%s,
                details=%s,completed_at=%s,due_at=coalesce(%s,due_at) where idempotency_key=%s""",
                (
                    state,
                    error,
                    receipt,
                    json.dumps(details),
                    None if due else now.isoformat(),
                    due.isoformat() if due else None,
                    key,
                ),
            )
            outcome = error or ("delivered" if receipt else "completed")
            activity(tx, lead, f"demo_{kind}_{outcome}", now)
            insert(
                tx,
                "audit_logs",
                id=str(uuid4()),
                lead_id=str(lead.id),
                source=ref.source,
                event_id=ref.event_id,
                decision=outcome,
                action=kind,
                created_at=now.isoformat(),
                masked_output=json.dumps(
                    {
                        "simulated": True,
                        "attempt": item["attempts"],
                        "action_id": key,
                        "trace_id": details.get("trace_id"),
                        "latency_ms": round((time.monotonic() - started) * 1000, 3),
                        "next_retry": due.isoformat() if due else None,
                        "template": item["template_version"],
                    }
                ),
            )

        def fail(reason, state="failed"):
            finish(state, reason)
            escalate(
                tx,
                lead,
                ref,
                reason,
                now,
                booking=kind in ("confirmation", "conflict", "selection", "invite"),
            )

        if held(tx, lead) or lead.status == Status.PARKED:
            return finish("cancelled", "suppressed")
        if kind in ("warm", "invite", "clarify", "clarification_expiry") and not latest(
            tx, lead, ref
        ):
            return finish("cancelled", "superseded")
        if kind == "booking_expiry":
            if auto.stage != Stage.WAITING or not auto.deadline or now < auto.deadline:
                return finish("cancelled", "superseded")
            auto.move(Stage.EXPIRED)
            auto.slots = []
            save_control(tx, lead, now)
            return finish("sent")
        if kind == "clarification_expiry":
            if not q or not q.conservative_at(now) or not q.workflow.on_expiry:
                return finish("cancelled", "superseded")
            change(tx, lead, Status.SCORED, now)
            finish("sent")
            plan(tx, lead, ref, q.route_at(now), now, cfg)
            return
        if auto.meeting_id and kind != "confirmation":
            return finish("cancelled", "booked")
        if kind == "warm" and (
            lead.classification != "Warm" or lead.status != Status.SCORED
        ):
            return finish("cancelled", "superseded")
        if kind == "invite" and lead.classification != "Hot":
            return finish("cancelled", "superseded")
        if kind == "confirmation" and auto.starts_at and auto.starts_at <= now:
            return fail("appointment_elapsed")
        if kind == "confirmation" and (
            not auto.meeting_id or auto.meeting_id != details.get("meeting_id")
        ):
            return finish("cancelled", "superseded")
        sent = tx.execute(
            """select count(*) as n from outbound_actions where lead_id=%s and state='sent'
            and delivery_id is not null and completed_at>%s""",
            (str(lead.id), (now - timedelta(hours=24)).isoformat()),
        ).fetchone()["n"]
        if sent >= cfg.leadflow_message_limit:
            return fail("message_limit", "cancelled")

        if kind in ("invite", "selection", "conflict"):
            if kind != "invite" and (
                auto.stage != Stage.WAITING or not auto.deadline or now >= auto.deadline
            ):
                return finish("cancelled", "expired")
            slots = self.booking.available(tx, now)[:3]
            if not slots:
                return fail("no_available_slots")
            options = " | ".join(
                f"{i}. {templates.display(slot, cfg.leadflow_timezone)}"
                for i, slot in enumerate(slots, 1)
            )
            message = templates.render(kind, slots=options)
        elif kind == "confirmation":
            message = templates.render(
                kind, time=templates.display(auto.starts_at, cfg.leadflow_timezone)
            )
        elif kind == "warm":
            message = templates.personal(lead)
        elif kind == "clarify":
            if (
                not q
                or not q.questions
                or q.conservative_at(now)
                or q.questions != details["questions"]
            ):
                return finish("cancelled", "expired")
            message = templates.render(kind, questions=" ".join(q.questions[:2]))
        elif kind == "cancel":
            message = templates.render(kind)
        else:
            return fail("unsupported_action")
        details["message"] = message
        try:
            receipt = self.delivery.send(
                key, str(lead.id), ref.source, ref.conversation_id, message
            )
        except PermanentFailure:
            return fail("permanent_failure")
        except (TemporaryFailure, TimeoutError) as exc:
            if isinstance(exc, TimeoutError) and not self.delivery.idempotent:
                return fail("uncertain_delivery")
            if item["attempts"] >= item["max_attempts"]:
                return fail("attempts_exhausted")
            return finish(
                "pending",
                "retry",
                due=now + timedelta(seconds=30 * 2 ** (item["attempts"] - 1)),
            )
        except Exception:  # noqa: BLE001 - an unknown delivery outcome must never trigger a blind retry
            return fail("uncertain_delivery")

        if kind in ("invite", "selection", "conflict"):
            if kind == "invite":
                auto.move(Stage.INVITED)
                activity(tx, lead, "booking_invitation_sent", now)
                auto.move(Stage.WAITING)
                auto.deadline = now + timedelta(hours=cfg.leadflow_booking_hours)
                enqueue(tx, lead, ref, "booking_expiry", now, due=auto.deadline)
            auto.slots = slots
            auto.channel = ref.source
            auto.conversation_id = ref.conversation_id
            save_control(tx, lead, now)
        if kind in ("invite", "warm") and lead.status == Status.SCORED:
            change(tx, lead, Status.SENT, now)
        finish("sent", receipt=receipt)


def main():
    from app.persistence import repository

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["once", "run"])
    args = parser.parse_args()
    cfg = Settings()
    if not cfg.leadflow_actions_enabled:
        raise SystemExit("Action processing disabled")
    if not cfg.leadflow_queue_key:
        raise SystemExit("Recovery queue key required")
    worker = Worker(repository(cfg), cfg)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    while not stop.is_set():
        try:
            print("Processed", worker.run_once(), flush=True)
        except (DatabaseUnavailable, psycopg.Error, sqlite3.Error):
            if args.mode == "once":
                raise SystemExit("CRM unavailable") from None
            print("CRM unavailable. Retrying next poll.", flush=True)
        if args.mode == "once":
            break
        stop.wait(cfg.leadflow_worker_seconds)


if __name__ == "__main__":
    main()
