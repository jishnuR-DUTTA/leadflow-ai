"""Explicit at-least-once recovery for CRM writes. Never stores exception strings."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from pydantic import ValidationError

from app.crm import DatabaseUnavailable, Repository
from app.domain import Command, Result


class LocalQueue:
    def __init__(self, path: Path, key: str):
        self.cipher = Fernet(key.encode())
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = path
        with self._write() as db:
            db.execute("""create table if not exists pending (
                id integer primary key, payload blob not null,
                attempts integer not null default 0, blocked integer not null default 0)""")

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path, timeout=30)) as db, db:
            db.execute("pragma synchronous=FULL")
            db.execute("begin immediate")
            yield db

    def submit(self, repo: Repository, command: Command) -> Result:
        try:
            return repo.apply(command)
        except DatabaseUnavailable:
            token = self.cipher.encrypt(command.model_dump_json().encode())
            with self._write() as db:
                db.execute("insert into pending(payload) values (?)", (token,))
            return Result(lead_id=None, outcome="queued")

    def replay(self, repo: Repository, limit: int = 50) -> int:
        """One writer per file. Commit each acknowledgement only after CRM commit."""
        done = 0
        for _ in range(limit):
            with self._write() as db:
                item = db.execute("""select id,payload from pending where blocked=0
                                     order by id limit 1""").fetchone()
                if not item:
                    break
                key, payload = item
                try:
                    command = Command.model_validate_json(self.cipher.decrypt(payload))
                    result = repo.apply(command)
                    # Do not acknowledge an active or abandoned qualification lease.
                    if result.qualification_pending:
                        break
                except DatabaseUnavailable:
                    db.execute(
                        "update pending set attempts=attempts+1 where id=?", (key,)
                    )
                    break
                except (InvalidToken, ValidationError, ValueError, KeyError):
                    db.execute(
                        "update pending set blocked=1, attempts=attempts+1 where id=?",
                        (key,),
                    )
                else:
                    db.execute("delete from pending where id=?", (key,))
                    done += 1
        return done

    def counts(self) -> tuple[int, int]:
        with self._write() as db:
            total, blocked = db.execute(
                "select count(*),coalesce(sum(blocked),0) from pending"
            ).fetchone()
            return total - blocked, blocked
