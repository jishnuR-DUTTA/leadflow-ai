"""Single-host encrypted recovery. The original command is the only retry input."""

import hashlib
import hmac
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import psycopg
from cryptography.fernet import Fernet, InvalidToken
from pydantic import ValidationError

from app.crm import DatabaseUnavailable, Repository, fingerprint, insert
from app.domain import Command, Result
from app.security import masked

MAX_REPLAYS = 5


def backlog(path):
    """Read independently of a replay writer. Failure must stop delivery."""
    file = Path(path)
    if not file.exists():
        return False
    with closing(sqlite3.connect(file.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return bool(db.execute("select 1 from pending limit 1").fetchone())


class LocalQueue:
    def __init__(self, path: Path, key: str):
        self.cipher = Fernet(key.encode())
        self._key = key.encode()
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = path
        with self._write() as db:
            db.execute("""create table if not exists pending (
                id integer primary key, payload blob not null,
                attempts integer not null default 0, blocked integer not null default 0)""")
            columns = {row[1] for row in db.execute("pragma table_info(pending)")}
            for name in (
                "error_id",
                "fingerprint",
                "first_at",
                "latest_at",
                "next_at",
                "category",
            ):
                if name not in columns:
                    db.execute(f"alter table pending add column {name} text")
            db.execute("""update pending set error_id=lower(hex(randomblob(16))),category='legacy'
                        where error_id is null""")
            db.execute(
                "create unique index if not exists pending_command on pending(fingerprint)"
            )

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("pragma synchronous=FULL")
            db.execute("begin immediate")
            yield db

    def _decode(self, row):
        return Command.model_validate_json(self.cipher.decrypt(row["payload"]))

    def submit(self, repo: Repository, command: Command) -> Result:
        try:
            if (
                backlog(self.path)
                and not command.sensitive
                and command.status != "Opted-out"
            ):
                raise DatabaseUnavailable()
            return repo.apply(command)
        except (DatabaseUnavailable, psycopg.OperationalError):
            category = "storage_unavailable"
        except psycopg.IntegrityError:
            self._save(command, "constraint", True)
            raise
        self._save(command, category)
        return Result(lead_id=None, outcome="queued")

    def _save(self, command, category, blocked=False):
        raw = command.model_dump_json().encode()
        fingerprint = hmac.new(self._key, raw, hashlib.sha256).hexdigest()
        now = datetime.now(UTC).isoformat()
        with self._write() as db:
            db.execute(
                """insert into pending(payload,error_id,fingerprint,first_at,latest_at,category,blocked)
                values (?,?,?,?,?,?,?) on conflict(fingerprint) do update set latest_at=excluded.latest_at""",
                (
                    self.cipher.encrypt(raw),
                    uuid4().hex,
                    fingerprint,
                    now,
                    now,
                    category,
                    blocked,
                ),
            )

    def inspect(self, limit=50, offset=0):
        records = []
        with self._write() as db:
            for row in db.execute(
                "select * from pending order by id limit ? offset ?", (limit, offset)
            ):
                try:
                    cmd = self._decode(row)
                except (InvalidToken, ValidationError):
                    cmd = None
                blocked = bool(row["blocked"]) or row["attempts"] >= MAX_REPLAYS
                records.append(
                    {
                        "error_id": row["error_id"],
                        "stage": "capture_or_projection",
                        "event_id": masked(cmd.event_id) if cmd else None,
                        "source": cmd.source if cmd else None,
                        "lead_id": str(cmd.lead_id) if cmd and cmd.lead_id else None,
                        "action_id": masked(cmd.action.key)
                        if cmd and cmd.action
                        else None,
                        "category": row["category"],
                        "description": "CRM operation requires reconciliation"
                        if blocked
                        else "Awaiting durable CRM completion",
                        "first_failure": row["first_at"],
                        "latest_failure": row["latest_at"],
                        "next_retry": row["next_at"],
                        "retryable": not blocked and cmd is not None,
                        "attempts": row["attempts"],
                        "max_attempts": MAX_REPLAYS,
                        "status": "blocked" if blocked else "pending",
                    }
                )
        return records

    def replay(self, repo: Repository, limit: int = 50, *, error_id=None) -> int:
        """Serialize oldest-first recovery. Never skip a possible consent change."""
        done = 0
        for _ in range(limit):
            with self._write() as db:
                row = db.execute("select * from pending order by id limit 1").fetchone()
                if not row or (error_id and row["error_id"] != error_id):
                    break
                now = datetime.now(UTC)
                count = row["attempts"]
                if count >= MAX_REPLAYS or (
                    row["blocked"] and row["category"] != "ciphertext"
                ):
                    break
                if row["next_at"] and row["next_at"] > now.isoformat():
                    break
                try:
                    command = self._decode(row)
                    result = repo.apply(command)
                    if result.qualification_pending or result.outcome == "queued":
                        break
                except InvalidToken:
                    if row["blocked"]:
                        break
                    category = "ciphertext"
                except (ValidationError, ValueError, KeyError, psycopg.IntegrityError):
                    category = "invalid_or_conflicting"
                except (DatabaseUnavailable, psycopg.OperationalError):
                    category = "storage_unavailable"
                else:
                    db.execute("delete from pending where id=?", (row["id"],))
                    done += 1
                    continue
                count += 1
                blocked = category != "storage_unavailable" or count >= MAX_REPLAYS
                delay = (
                    None
                    if blocked or count == 1
                    else (now + timedelta(seconds=2**count)).isoformat()
                )
                db.execute(
                    """update pending set attempts=?,blocked=?,category=?,latest_at=?,next_at=?
                         where id=?""",
                    (count, blocked, category, now.isoformat(), delay, row["id"]),
                )
                break
        return done

    def reconcile(self, db_repo, error_id: str, qualified: bool):
        """Acknowledge a lost response only on proof of an identical committed event."""
        with self._write() as db:
            row = db.execute("select * from pending order by id limit 1").fetchone()
            if not row or row["error_id"] != error_id:
                return False
            try:
                cmd = self._decode(row)
            except (InvalidToken, ValidationError):
                return False
            with db_repo.transaction() as tx:
                stored = tx.execute(
                    """select lead_id,outcome,fingerprint,qualification_claim,
                    (qualification_result is not null and qualification_result->'pending' is null) as complete
                    from webhook_events where source=%s and event_id=%s"""
                    + tx.for_update,
                    (cmd.source, cmd.event_id),
                ).fetchone()
                if (
                    not stored
                    or stored["fingerprint"] != fingerprint(cmd)
                    or stored["outcome"] not in ("applied", "conflict")
                    or stored["qualification_claim"]
                ):
                    return False
                if (
                    qualified
                    and cmd.capture
                    and stored["lead_id"]
                    and not stored["complete"]
                ):
                    return False
                insert(
                    tx,
                    "audit_logs",
                    id=str(uuid4()),
                    source=cmd.source,
                    event_id=cmd.event_id,
                    lead_id=stored["lead_id"],
                    decision="recovery_verified",
                    created_at=datetime.now(UTC).isoformat(),
                )
            db.execute("delete from pending where id=?", (row["id"],))
            return True

    def counts(self) -> tuple[int, int]:
        with self._write() as db:
            total, blocked = db.execute(
                "select count(*),coalesce(sum(blocked),0) from pending"
            ).fetchone()
            return total - blocked, blocked
