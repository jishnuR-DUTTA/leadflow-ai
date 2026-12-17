"""Transactional CRM writes shared by PostgreSQL and the SQLite test double."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from uuid import UUID, uuid4

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

from app.domain import Activity, Command, Lead, Result
from app.security import safe_text
from app.status import Status, check_transition


def fingerprint(cmd: Command) -> str:
    # Keep Phase 2 fingerprints stable and exclude derived policy decisions
    # from the identity of a captured payload.
    capture = cmd.capture
    payload = (
        (capture.model_dump_json() + str(cmd.lead_id))
        if capture
        else cmd.model_dump_json(exclude={"capture"})
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class Repository(Protocol):
    def recent(self, limit: int, offset: int) -> list[Lead]: ...
    def apply(self, command: Command) -> Result: ...
    def get(self, lead_id: UUID) -> Lead: ...
    def history(self, lead_id: UUID) -> list[Activity]: ...


class DatabaseUnavailable(Exception):
    pass


class Transaction(Protocol):
    def execute(self, query: str, params: tuple = ()) -> Any: ...
    def lock(self, identities: dict[str, str]) -> None: ...

    for_update: str


def insert(tx: Transaction, table: str, **values: Any) -> None:
    # Only internal table names and model field names enter the SQL text.
    columns = ",".join(values)
    placeholders = ",".join(["%s"] * len(values))
    tx.execute(
        f"insert into {table} ({columns}) values ({placeholders})",
        tuple(values.values()),
    )


def read_lead(tx: Transaction, key: str, lock: bool = False) -> Lead:
    row = tx.execute(
        "select * from leads where id=%s" + (tx.for_update if lock else ""), (key,)
    ).fetchone()
    if row is None:
        raise KeyError("Unknown lead")
    return decode_lead(row)


def decode_lead(row: Any) -> Lead:
    data = dict(row)
    for field in (
        "source_history",
        "source_ids",
        "signals",
        "qualification",
        "automation",
    ):
        if isinstance(data[field], str):
            data[field] = json.loads(data[field])
    return Lead.model_validate(data)


def resolve(tx: Transaction, cmd: Command) -> tuple[list[str], Lead | None, bool]:
    ids = cmd.identities()
    tx.lock(ids)
    candidates = {str(cmd.lead_id)} if cmd.lead_id else set()
    for kind, value in ids.items():
        row = tx.execute(
            "select lead_id from lead_identities where kind=%s and value=%s",
            (kind, value),
        ).fetchone()
        if row:
            candidates.add(str(row["lead_id"]))
    keys = sorted(candidates)
    if len(keys) != 1:
        return keys, None, bool(keys)
    lead = read_lead(tx, keys[0], lock=True)
    known = {**lead.source_ids, "email": lead.email, "phone": lead.phone}
    conflict = any(known.get(k) and known[k] != v for k, v in ids.items())
    return keys, lead, conflict


def fresh_details(tx: Transaction, cmd: Command, old: Lead | None) -> dict:
    """Called under the lead lock. A late capture can fill gaps but cannot replace newer facts."""
    fields = cmd.details.model_dump(exclude_none=True)
    for name in ("name", "company", "location", "timeline"):
        if name in fields:
            fields[name] = safe_text(fields[name])
    if not old or not cmd.capture or not fields:
        return fields
    rows = tx.execute(
        """select normalized_event->>'timestamp' as event_time,
                  normalized_event->'supplied' as supplied,
                  qualification_result->'extraction' as extraction,
                  qualification_result->'flags' as flags
           from webhook_events where lead_id=%s and normalized_event is not null""",
        (str(old.id),),
    )
    for row in rows:
        if datetime.fromisoformat(row["event_time"]) <= cmd.capture.timestamp:
            continue
        protected = set()
        for source in ("supplied", "extraction"):
            if source == "extraction" and row["flags"] not in ([], "[]"):
                continue
            values = row[source]
            if isinstance(values, str):
                values = json.loads(values)
            protected.update(k for k, v in (values or {}).items() if v is not None)
        for name in protected:
            fields.pop(name, None)
        # Never bind a late currency to a newer amount or vice versa.
        if protected.intersection({"budget", "currency", "budget_min", "budget_max"}):
            fields.pop("budget", None)
            fields.pop("currency", None)
    return fields


def persist(tx: Transaction, cmd: Command, old: Lead | None) -> Lead:
    now = datetime.now(UTC)
    if old:
        now = max(now, old.updated_at + timedelta(microseconds=1))
    data = (
        old.model_dump()
        if old
        else {
            "id": uuid4(),
            "source": cmd.source,
            "source_ids": {},
            "source_history": [],
            "created_at": now,
            "status": Status.NEW,
        }
    )
    if cmd.source != "internal" and cmd.source not in data["source_history"]:
        data["source_history"].append(cmd.source)
    if cmd.source_id:
        data["source_ids"][cmd.source] = cmd.source_id
    if cmd.email:
        data["email"] = cmd.email
    if cmd.phone:
        data["phone"] = cmd.phone
    data.update(fresh_details(tx, cmd, old))
    status = cmd.status or data["status"]
    if cmd.sensitive and status != Status.OUT and not (old and old.opted_out):
        status = Status.REVIEW
    check_transition(data["status"], status, cmd.reply)
    data.update(status=status, opted_out=status == Status.OUT, updated_at=now)
    lead = Lead.model_validate(data)
    values = lead.model_dump(mode="json", exclude={"qualification", "automation"})
    for key in ("source_ids", "source_history", "signals"):
        if values[key] is not None:
            values[key] = json.dumps(values[key])
    if old:
        key = values.pop("id")
        assignments = ",".join(f"{field}=%s" for field in values)
        tx.execute(
            f"update leads set {assignments} where id=%s", (*values.values(), key)
        )
    else:
        insert(tx, "leads", **values)
    # Existing values were checked under row lock. Any unexpected collision
    # on a new identity must roll back the entire claim.
    existing = {**old.source_ids, "email": old.email, "phone": old.phone} if old else {}
    for kind, value in cmd.identities().items():
        if existing.get(kind) is None:
            insert(tx, "lead_identities", kind=kind, value=value, lead_id=str(lead.id))
    return lead


def reserve_action(tx: Transaction, cmd: Command, lead: Lead) -> None:
    key = str(lead.id)
    if lead.status in (Status.OUT, Status.REVIEW, Status.CLOSED, Status.PARKED):
        tx.execute(
            """update outbound_actions set state='cancelled',completed_at=%s,last_error='control_hold'
                      where lead_id=%s and state='pending'""",
            (lead.updated_at.isoformat(), key),
        )
        return
    if action := cmd.action:
        tx.execute(
            """insert into outbound_actions(idempotency_key,lead_id,kind,created_at)
                      values (%s,%s,%s,%s) on conflict (idempotency_key) do nothing""",
            (action.key, key, action.kind, lead.updated_at.isoformat()),
        )
        row = tx.execute(
            "select lead_id,kind from outbound_actions where idempotency_key=%s",
            (action.key,),
        ).fetchone()
        if str(row["lead_id"]) != key or row["kind"] != action.kind:
            raise ValueError("Action key reused for a different operation")


class SQLRepository:
    def transaction(self) -> AbstractContextManager[Transaction]:
        raise NotImplementedError

    def get(self, lead_id: UUID) -> Lead:
        with self.transaction() as tx:
            return read_lead(tx, str(lead_id))

    def recent(self, limit: int, offset: int) -> list[Lead]:
        with self.transaction() as tx:
            rows = tx.execute(
                "select * from leads order by updated_at desc,id limit %s offset %s",
                (limit, offset),
            )
            return [decode_lead(row) for row in rows]

    def history(self, lead_id: UUID) -> list[Activity]:
        with self.transaction() as tx:
            read_lead(tx, str(lead_id))
            rows = tx.execute(
                """select a.*, w.normalized_event as event, w.qualification_result from activities a
                   left join webhook_events w on w.activity_id=a.id and w.lead_id=a.lead_id
                   where a.lead_id=%s order by a.created_at,a.id""",
                (str(lead_id),),
            )
            result = []
            for row in rows:
                data = dict(row)
                if isinstance(data["event"], str):
                    data["event"] = json.loads(data["event"])
                stored = data.pop("qualification_result")
                if isinstance(stored, str):
                    stored = json.loads(stored)
                if stored:
                    data["extraction"] = stored.get("extraction")
                    data["workflow"] = stored.get("workflow")
                result.append(Activity.model_validate(data))
            return result

    def apply(self, command: Command) -> Result:
        with self.transaction() as tx:
            return self._apply(tx, command)

    def _apply(self, tx: Transaction, cmd: Command) -> Result:
        event = (cmd.source, cmd.event_id)
        capture = cmd.capture
        digest = fingerprint(cmd)
        conversation = capture.conversation_id if capture else None
        claim = tx.execute(
            """insert into webhook_events(source,event_id,fingerprint,outcome,created_at)
            values (%s,%s,%s,'claimed',%s) on conflict (source,event_id) do nothing""",
            (*event, digest, datetime.now(UTC).isoformat()),
        )
        if not claim.rowcount:
            row = tx.execute(
                """select lead_id,outcome,fingerprint from webhook_events
                                where source=%s and event_id=%s""",
                event,
            ).fetchone()
            if row["fingerprint"] != digest:
                raise ValueError("Event ID reused with different input")
            return Result(
                lead_id=row["lead_id"],
                outcome=row["outcome"],
                replay=True,
                conversation_id=conversation if row["lead_id"] else None,
            )

        candidates, old, conflict = resolve(tx, cmd)
        if capture and cmd.reply:
            root = tx.execute(
                """select 1 from webhook_events w join activities a on a.id=w.activity_id
                where w.source=%s and w.event_id=%s and w.lead_id=%s and a.kind <> 'reply'""",
                (cmd.source, conversation, str(cmd.lead_id)),
            ).fetchone()
            if not root:
                raise KeyError("Unknown conversation")
        lead = None if conflict else persist(tx, cmd, old)
        activity_id = str(uuid4()) if lead else None
        now = datetime.now(UTC).isoformat()
        outcome = "conflict" if conflict else "applied"
        key = str(lead.id) if lead else None
        if lead:
            reserve_action(tx, cmd, lead)
            insert(
                tx,
                "activities",
                id=activity_id,
                lead_id=key,
                created_at=lead.updated_at.isoformat(),
                kind="reply" if cmd.reply else "updated" if old else "created",
                status=lead.status.value,
            )
        if conflict or cmd.sensitive or cmd.status == Status.REVIEW:
            insert(
                tx,
                "human_reviews",
                id=str(uuid4()),
                lead_id=key,
                source=cmd.source,
                event_id=cmd.event_id,
                candidates=json.dumps(candidates),
                created_at=now,
                reason="identity_conflict"
                if conflict
                else "sensitive"
                if cmd.sensitive
                else "manual",
            )
        tx.execute(
            """update webhook_events set lead_id=%s,outcome=%s
                      where source=%s and event_id=%s""",
            (key, outcome, *event),
        )
        if capture:
            private = capture.model_dump(mode="json")
            private["message"] = safe_text(capture.message)
            for field in ("name", "company", "location", "timeline", "username"):
                if value := private["supplied"].get(field):
                    private["supplied"][field] = safe_text(value)
            tx.execute(
                """update webhook_events set normalized_event=%s, activity_id=%s
                          where source=%s and event_id=%s""",
                (json.dumps(private), activity_id, *event),
            )
        insert(
            tx,
            "audit_logs",
            id=str(uuid4()),
            lead_id=key,
            source=cmd.source,
            event_id=cmd.event_id,
            decision=lead.status.value if lead else outcome,
            created_at=now,
            masked_input=json.dumps(sorted(cmd.identities())),
        )
        return Result(
            lead_id=key, outcome=outcome, conversation_id=conversation if lead else None
        )


class PgTransaction:
    for_update = " for update"

    def __init__(self, connection: psycopg.Connection):
        self.connection = connection

    def execute(self, query: str, params: tuple = ()) -> psycopg.Cursor:
        return self.connection.execute(query, params or None)

    def lock(self, identities: dict[str, str]) -> None:
        # Lock absent identities as well as existing ones in a stable order.
        for kind, value in sorted(identities.items()):
            self.execute(
                "select pg_advisory_xact_lock(hashtextextended(%s,0))",
                (f"{kind}:{value}",),
            )


class SupabaseRepository(SQLRepository):
    def __init__(self, dsn: str):
        try:
            params = conninfo_to_dict(dsn)
        except psycopg.ProgrammingError:
            raise ValueError("Invalid database connection string") from None
        if (
            params.get("host") not in {"localhost", "127.0.0.1", "::1"}
            and params.get("sslmode") != "verify-full"
        ):
            raise ValueError("Remote CRM connections require sslmode=verify-full")
        self._dsn = dsn

    @contextmanager
    def transaction(self) -> Iterator[PgTransaction]:
        try:
            with psycopg.connect(
                self._dsn, connect_timeout=5, row_factory=dict_row
            ) as conn:
                conn.execute("set transaction isolation level read committed")
                conn.execute("set local search_path = pg_catalog, leadflow, pg_temp")
                conn.execute("set local statement_timeout = '15s'")
                role = conn.execute("select current_user as name").fetchone()
                if role["name"] != "leadflow_backend":
                    raise PermissionError("Use the dedicated backend login")
                yield PgTransaction(conn)
        except psycopg.OperationalError:
            raise DatabaseUnavailable("CRM unavailable") from None

    def verify(self) -> None:
        with self.transaction() as tx:
            row = tx.execute("""select current_user as role, count(*) as tables
                from pg_tables where schemaname='leadflow' and rowsecurity
                and has_table_privilege(current_user,format('%I.%I',schemaname,tablename),'SELECT')
                """).fetchone()
            if row["role"] != "leadflow_backend" or row["tables"] != 9:
                raise RuntimeError("Unexpected CRM role or schema")
            tx.execute("select id, qualification, automation from leads limit 0")
            tx.execute(
                "select due_at, delivery_id, attempts,details from outbound_actions limit 0"
            )
            tx.execute("select details from meetings limit 0")
            tx.execute("select details from human_reviews limit 0")
            tx.execute(
                "select activity_id, normalized_event, qualification_result from webhook_events limit 0"
            )
