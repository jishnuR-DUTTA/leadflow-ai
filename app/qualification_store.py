"""Post-commit qualification with event leases and serialized CRM projection."""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.booking import BookingProvider
from app.config import Settings
from app.crm import SQLRepository, Transaction, insert, read_lead, reserve_action
from app.domain import Activity, Command, Lead, Result
from app.gemini import Provider
from app.qualification import Outcome, summarize
from app.schemas import Snapshot
from app.scoring import Policy
from app.status import Status


class QualifyingRepository:
    def __init__(
        self,
        db: SQLRepository,
        settings: Settings,
        provider: Provider,
        policy: Policy | None = None,
        *,
        actions: bool = False,
        booking: BookingProvider | None = None,
    ):
        self.booking = booking
        self.actions = actions
        self.policy = policy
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
        if not command.capture:
            return self.db.apply(command)
        from app.workflow import process

        return process(self, command)

    def claim(
        self, command: Command, receipt: Result, claim: str
    ) -> tuple[Result, Lead | None, dict | None]:
        key = str(receipt.lead_id)
        event = (command.source, command.event_id)
        cfg = self.settings
        now = datetime.now(UTC)
        lease = now + timedelta(
            seconds=(cfg.gemini_retries + 2) * cfg.gemini_timeout_seconds + 120
        )
        with self.db.transaction() as tx:
            acquired = tx.execute(
                """update webhook_events set qualification_claim=%s,qualification_until=%s
                where source=%s and event_id=%s and lead_id=%s and (qualification_result is null or qualification_result->'pending' is not null)
                and (qualification_claim is null or qualification_until<%s)""",
                (claim, lease.isoformat(), *event, key, now.isoformat()),
            )
            if not acquired.rowcount:
                row = tx.execute(
                    """select (qualification_result is null or qualification_result->'pending' is not null) as pending
                    from webhook_events where source=%s and event_id=%s""",
                    event,
                ).fetchone()
                return (
                    receipt.model_copy(
                        update={"qualification_pending": bool(row["pending"])}
                    ),
                    None,
                    None,
                )
            stored = tx.execute(
                "select qualification_result from webhook_events where source=%s and event_id=%s",
                event,
            ).fetchone()["qualification_result"]
            if isinstance(stored, str):
                stored = json.loads(stored)
            return receipt, read_lead(tx, key), stored["pending"] if stored else None

    def auditor(self, command: Command, key: str, trace: str):
        cfg = self.settings

        def audit(attempt: dict) -> None:
            metadata = {
                **attempt,
                "trace_id": trace,
                "usage_available": attempt.get("usage") is not None,
            }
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

        return audit

    def project(
        self,
        tx: Transaction,
        cmd: Command,
        key: str,
        claim: str,
        outcome: Outcome,
        cached: dict | None,
    ):
        lead = read_lead(tx, key, lock=True)
        now = max(datetime.now(UTC), lead.updated_at + timedelta(microseconds=1))
        result = cached or {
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
            """select a.created_at,w.qualification_result, w.normalized_event->>'timestamp' as event_time,
                       w.normalized_event->>'message' as message from webhook_events w
                join activities a on a.id=w.activity_id where w.lead_id=%s
                and w.qualification_result->'booking_event' is null and w.qualification_result is not null and w.qualification_result->'pending' is null order by a.created_at,a.id""",
            (key,),
        )
        # Equal source times retain the database's capture order. Only the
        # in-memory projection gets original text, never the audit or checkpoint.
        records = []
        for row in sorted(rows, key=lambda r: datetime.fromisoformat(r["event_time"])):
            stored = row["qualification_result"]
            item = json.loads(stored) if isinstance(stored, str) else stored
            created = row["created_at"]
            if isinstance(created, str):
                created = datetime.fromisoformat(created)
            if (
                lead.automation
                and lead.automation.resumed_at
                and created <= lead.automation.resumed_at
                and (item["flags"] or item["error"])
            ):
                continue
            records.append({**item, "message": row["message"]})
        snapshot = summarize(
            lead,
            records,
            now,
        )
        return (
            lead,
            snapshot,
            now,
            result,
            records,
        )

    def update(
        self,
        tx: Transaction,
        cmd: Command,
        lead: Lead,
        snapshot: Snapshot,
        now: datetime,
        result: dict,
        status: Status,
    ):
        key = str(lead.id)
        decision = snapshot.workflow
        if decision:
            result["workflow"] = decision.model_dump(mode="json")
            tx.execute(
                """update webhook_events set qualification_result=%s where source=%s and event_id=%s""",
                (json.dumps(result), cmd.source, cmd.event_id),
            )
            if decision.score:
                score = decision.score
                tx.execute(
                    """update leads set score=%s,classification=%s,scoring_reason=%s,
                    confidence=%s,signals=%s where id=%s""",
                    (
                        score.total,
                        score.classification,
                        score.rationale,
                        decision.confidence.value,
                        json.dumps(
                            [f"{k}: {v.evidence}" for k, v in score.dimensions.items()]
                        ),
                        key,
                    ),
                )
        tx.execute(
            """update leads set qualification=%s,status=%s,opted_out=%s,updated_at=%s
                      where id=%s""",
            (
                snapshot.model_dump_json(
                    exclude={"clarification_expired", "effective_route"}
                ),
                status.value,
                status == Status.OUT,
                now.isoformat(),
                key,
            ),
        )
        if status in (Status.OUT, Status.REVIEW):
            reserve_action(tx, cmd, lead.model_copy(update={"status": status}))
        if (
            result["error"]
            or set(result["flags"]) - {"opt_out"}
            or (decision and decision.route.review)
        ):
            tx.execute(
                """insert into human_reviews(id,lead_id,source,event_id,reason,candidates,created_at)
                values (%s,%s,%s,%s,%s,%s,%s) on conflict(source,event_id) do nothing""",
                (
                    str(uuid4()),
                    key,
                    cmd.source,
                    cmd.event_id,
                    result["error"]
                    or (decision.route.reason if decision else "qualification_flag"),
                    json.dumps([key]),
                    now.isoformat(),
                ),
            )
