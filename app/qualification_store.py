"""Post-commit qualification with event leases and serialized CRM projection."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.config import Settings
from app.crm import SQLRepository, insert, read_lead, reserve_action
from app.domain import Activity, Command, Lead, Result
from app.gemini import Provider
from app.qualification import Outcome, run, summarize
from app.status import Status, check_transition


class QualifyingRepository:
    def __init__(self, db: SQLRepository, settings: Settings, provider: Provider):
        self.db = db
        self.settings = settings
        self.provider = provider

    def get(self, lead_id: UUID) -> Lead:
        return self.db.get(lead_id)

    def recent(self, limit: int, offset: int) -> list[Lead]:
        return self.db.recent(limit, offset)

    def history(self, lead_id: UUID) -> list[Activity]:
        return self.db.history(lead_id)

    def apply(self, command: Command) -> Result:
        receipt = self.db.apply(command)
        if not command.capture or not receipt.lead_id:
            return receipt
        key = str(receipt.lead_id)
        event = (command.source, command.event_id)
        claim = str(uuid4())
        cfg = self.settings
        now = datetime.now(UTC)
        lease = now + timedelta(
            seconds=(cfg.gemini_retries + 2) * cfg.gemini_timeout_seconds + 120
        )
        with self.db.transaction() as tx:
            acquired = tx.execute(
                """update webhook_events set qualification_claim=%s,qualification_until=%s
                where source=%s and event_id=%s and lead_id=%s and qualification_result is null
                and (qualification_claim is null or qualification_until<%s)""",
                (claim, lease.isoformat(), *event, key, now.isoformat()),
            )
            if not acquired.rowcount:
                row = tx.execute(
                    """select qualification_result is null as pending
                    from webhook_events where source=%s and event_id=%s""",
                    event,
                ).fetchone()
                return receipt.model_copy(
                    update={"qualification_pending": bool(row["pending"])}
                )
            lead = read_lead(tx, key)

        # No open database transaction during a model call, retry or delay.
        def audit(attempt: dict) -> None:
            metadata = attempt.copy()
            fields = metadata.pop("fields")
            flags = metadata.pop("flags")
            with self.db.transaction() as tx:
                insert(
                    tx,
                    "audit_logs",
                    id=str(uuid4()),
                    source=command.source,
                    event_id=command.event_id,
                    lead_id=key,
                    created_at=attempt["timestamp"],
                    decision="qualification_" + attempt["validation"],
                    model_version=cfg.gemini_model,
                    prompt_version=cfg.gemini_prompt_version,
                    masked_input=json.dumps(
                        {
                            "type": command.capture.event_type,
                            "characters": len(command.capture.message),
                        }
                    ),
                    masked_output=json.dumps({"fields": fields, "flags": flags}),
                    qualification_attempt=json.dumps(metadata),
                )

        outcome = run(command.capture, lead, self.provider, cfg, audit)
        self._finish(command, key, claim, outcome)
        return receipt

    def _finish(self, cmd: Command, key: str, claim: str, outcome: Outcome) -> None:
        with self.db.transaction() as tx:
            lead = read_lead(tx, key, lock=True)
            now = max(datetime.now(UTC), lead.updated_at + timedelta(microseconds=1))
            result = {
                "extraction": outcome.extraction.model_dump()
                if outcome.extraction
                else None,
                "flags": outcome.flags,
                "error": outcome.error,
                "model": self.settings.gemini_model,
                "prompt_version": self.settings.gemini_prompt_version,
            }
            saved = tx.execute(
                """update webhook_events set qualification_result=%s,qualification_claim=null,
                qualification_until=null where source=%s and event_id=%s and qualification_claim=%s""",
                (json.dumps(result), cmd.source, cmd.event_id, claim),
            )
            if not saved.rowcount:
                return
            rows = tx.execute(
                """select w.qualification_result from webhook_events w
                join activities a on a.id=w.activity_id where w.lead_id=%s
                and w.qualification_result is not null order by a.created_at,a.id""",
                (key,),
            )
            records = [r["qualification_result"] for r in rows]
            snapshot = summarize(
                lead,
                [json.loads(v) if isinstance(v, str) else v for v in records],
                now,
            )
            status = lead.status
            if snapshot.state == "opted_out":
                status = Status.OUT
            elif snapshot.state in ("failed", "review"):
                status = Status.REVIEW
            elif status == Status.NEW or cmd.reply:
                status = Status.QUALIFYING
            check_transition(lead.status, status, cmd.reply)
            tx.execute(
                """update leads set qualification=%s,status=%s,opted_out=%s,updated_at=%s
                          where id=%s""",
                (
                    snapshot.model_dump_json(exclude={"clarification_expired"}),
                    status.value,
                    status == Status.OUT,
                    now.isoformat(),
                    key,
                ),
            )
            if status in (Status.OUT, Status.REVIEW):
                reserve_action(tx, cmd, lead.model_copy(update={"status": status}))
            if outcome.error or set(outcome.flags) - {"opt_out"}:
                tx.execute(
                    """insert into human_reviews(id,lead_id,source,event_id,reason,candidates,created_at)
                    values (%s,%s,%s,%s,%s,%s,%s) on conflict(source,event_id) do nothing""",
                    (
                        str(uuid4()),
                        key,
                        cmd.source,
                        cmd.event_id,
                        outcome.error or "qualification_flag",
                        json.dumps([key]),
                        now.isoformat(),
                    ),
                )
