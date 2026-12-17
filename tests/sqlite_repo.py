"""Credential-free test double. SQLite serializes writers instead of PostgreSQL row locks."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app.crm import SQLRepository


class SQLiteRepository(SQLRepository):
    for_update = ""

    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma foreign_keys=on")
        migration = next(
            (Path(__file__).parents[1] / "supabase/migrations").glob("*_crm.sql")
        )
        tables = (
            migration.read_text()
            .split("-- BEGIN PORTABLE TABLES")[1]
            .split("-- END PORTABLE TABLES")[0]
        )
        self.db.executescript(tables.replace("budget numeric", "budget text"))

        capture = next(migration.parent.glob("*_capture_events.sql")).read_text()
        self.db.executescript(
            capture.split("-- BEGIN PORTABLE CAPTURE")[1].split(
                "-- END PORTABLE CAPTURE"
            )[0]
        )

        migration4 = next(migration.parent.glob("*_qualification.sql")).read_text()
        self.db.executescript(
            migration4.split("-- BEGIN PORTABLE QUALIFICATION")[1].split(
                "-- END PORTABLE QUALIFICATION"
            )[0]
        )

        migration6 = next(migration.parent.glob("*_actions.sql")).read_text()
        self.db.executescript(
            migration6.split("-- BEGIN PORTABLE ACTIONS")[1].split(
                "-- END PORTABLE ACTIONS"
            )[0]
        )

    @contextmanager
    def transaction(self) -> Iterator["SQLiteRepository"]:
        with self.db:
            self.db.execute("begin immediate")
            yield self

    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        return self.db.execute(query.replace("%s", "?"), params)

    def lock(self, identities: dict[str, str]) -> None:
        pass
