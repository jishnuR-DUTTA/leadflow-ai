from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest

from app.domain import Action
from tests.test_crm import event, update

pytestmark = pytest.mark.postgres


def race(repo, commands):
    barrier = Barrier(len(commands))

    def run(command):
        barrier.wait(timeout=10)
        return repo.apply(command)

    with ThreadPoolExecutor(max_workers=len(commands)) as pool:
        return list(pool.map(run, commands))


def test_concurrent_claims(pg):
    cmd = event(email=f"{uuid4()}@example.org")
    results = race(pg, [cmd] * 6)
    assert sum(not r.replay for r in results) == 1
    assert len(pg.history(results[0].lead_id)) == 1


def test_concurrent_identity_and_action(pg):
    email = f"{uuid4()}@example.org"
    results = race(
        pg, [event(source=s, email=email) for s in ["website", "instagram"] * 3]
    )
    assert len({r.lead_id for r in results}) == 1
    key = results[0].lead_id
    assert len(pg.history(key)) == 6
    action = Action(key=str(uuid4()), kind="clarification")
    race(pg, [update(key, action=action) for _ in range(5)])
    with pg.transaction() as tx:
        assert (
            tx.execute(
                "select count(*) n from outbound_actions where lead_id=%s", (str(key),)
            ).fetchone()["n"]
            == 1
        )


def test_backend_privileges(pg):
    with pg.transaction() as tx:
        assert not tx.execute("""select rolbypassrls from pg_roles
                                where rolname=current_user""").fetchone()[
            "rolbypassrls"
        ]
        assert not tx.execute("""select rolname from pg_roles
            where rolname in ('anon','authenticated','service_role')
            and has_schema_privilege(rolname,'leadflow','USAGE')""").fetchall()
    with pytest.raises(psycopg.errors.InsufficientPrivilege), pg.transaction() as tx:
        tx.execute("delete from audit_logs where false")
    with pytest.raises(psycopg.errors.CheckViolation), pg.transaction() as tx:
        key = pg.apply(event()).lead_id
        tx.execute("update leads set score=101 where id=%s", (str(key),))


def test_concurrent_optout(pg):
    key = pg.apply(event()).lead_id
    action = Action(key=str(uuid4()), kind="clarification")
    race(pg, [update(key, action=action), update(key, status="Opted-out")])
    assert pg.get(key).opted_out
    with pg.transaction() as tx:
        assert not tx.execute(
            """select 1 from outbound_actions where lead_id=%s
                                 and state='pending'""",
            (str(key),),
        ).fetchone()
