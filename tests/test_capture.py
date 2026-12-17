import json
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api import get_repository
from app.capture import InstagramPayload, WebsitePayload
from app.config import Settings
from app.crm import DatabaseUnavailable
from app.main import create_app
from app.persistence import queue
from tests.sqlite_repo import SQLiteRepository

HOOK = {"X-API-Key": "w" * 40}
CRM = {"X-API-Key": "c" * 40}
IG = "/webhooks/instagram"
WEB = "/webhooks/website"


def sample(name):
    return json.loads(
        (Path(__file__).parents[1] / "examples" / f"{name}.json").read_text()
    )


@pytest.fixture
def api(tmp_path):
    settings = Settings(
        _env_file=None,
        leadflow_webhook_key=HOOK["X-API-Key"],
        leadflow_crm_key=CRM["X-API-Key"],
        leadflow_queue_path=str(tmp_path / "local.db"),
        leadflow_queue_key=Fernet.generate_key().decode(),
    )
    app = create_app(settings)
    fake = SQLiteRepository()
    app.dependency_overrides[get_repository] = lambda: fake
    with TestClient(app) as client:
        yield client
    fake.db.close()


def test_examples_and_validation():
    ig = InstagramPayload(**sample("instagram")).normalize()
    site = WebsitePayload(**sample("website")).normalize()
    assert ig.supplied.email == site.supplied.email == "shop@example.org"
    assert ig.timestamp.hour == 4 and ig.timestamp.minute == 30
    assert site.supplied.phone == "+12025550145"
    assert site.supplied.budget == 50000 and ig.supplied.budget is None


@pytest.mark.parametrize("kind", ["comment", "lead_form", "dm"])
def test_instagram_types(api, kind):
    payload = sample("instagram") | {"event_type": kind}
    payload.pop("email")
    assert api.post(IG, json=payload, headers=HOOK).status_code == 201


@pytest.mark.parametrize(
    "path,field,value",
    [
        (IG, "sender_id", 123),
        (IG, "username", " "),
        (IG, "event_id", ""),
        (IG, "message", "a" * 4001),
        (IG, "message", "\x00"),
        (IG, "message", ["private"]),
        (IG, "timestamp", "2025-05-01T10:20:00"),
        (IG, "timestamp", 1234),
        (IG, "event_type", "story"),
        (IG, "status", "Scored"),
        (WEB, "email", "bad"),
        (WEB, "phone", "hello"),
        (WEB, "consent", "true"),
        (WEB, "budget", -1),
        (WEB, "timestamp", "2099-01-01T00:00:00Z"),
        (WEB, "score", 90),
    ],
)
def test_rejections(api, path, field, value):
    body = sample(path.split("/")[-1]) | {field: value}
    res = api.post(path, json=body, headers=HOOK)
    assert res.status_code == 422 and "detail" in res.json()
    assert "shop@example.org" not in res.text and "private" not in res.text
    assert api.get("/leads", headers=CRM).json() == []


def test_missing_fields(api):
    for path, fields in [
        (
            IG,
            ["event_id", "sender_id", "message", "timestamp", "username", "event_type"],
        ),
        (WEB, ["submission_id", "name", "message", "timestamp"]),
    ]:
        for field in fields:
            data = sample(path.split("/")[-1])
            del data[field]
            assert api.post(path, json=data, headers=HOOK).status_code == 422
    no_contact = sample("website") | {"email": None, "phone": None}
    assert api.post(WEB, json=no_contact, headers=HOOK).status_code == 422


def test_auth_and_pagination(api):
    for path in ["/leads", f"/leads/{uuid4()}", f"/leads/{uuid4()}/activities"]:
        assert api.get(path).status_code == 401
        assert api.get(path, headers=HOOK).status_code == 401
    assert api.post(WEB, json=sample("website"), headers=CRM).status_code == 401
    assert (
        api.post(
            f"/leads/{uuid4()}/reply", json=sample("reply"), headers=HOOK
        ).status_code
        == 401
    )
    assert api.get("/leads?limit=101", headers=CRM).status_code == 422
    assert api.get(f"/leads/{uuid4()}", headers=CRM).status_code == 404
    assert api.get(f"/leads/{uuid4()}/activities", headers=CRM).status_code == 404
    assert api.get("/leads", headers=CRM).headers["cache-control"] == "no-store"
    schema = api.get("/openapi.json").json()
    assert set(schema["components"]["securitySchemes"]) == {"crm", "webhook"}
    api.app.state.settings.leadflow_crm_key = None
    assert api.get("/leads", headers=CRM).status_code == 503


def test_capture_and_reply(api, repo):
    api.app.dependency_overrides[get_repository] = lambda: repo
    token = uuid4().hex
    email = token + "@example.org"
    ig = sample("instagram") | {
        "sender_id": token,
        "event_id": token,
        "email": email.upper(),
    }
    web = sample("website") | {"submission_id": token, "email": email, "phone": None}
    one = api.post(IG, json=ig, headers=HOOK)
    assert one.status_code == 201
    key = one.json()["lead_id"]
    two = api.post(WEB, json=web, headers=HOOK)
    assert two.status_code == 201 and two.json()["lead_id"] == key
    assert api.post(WEB, json=web, headers=HOOK).status_code == 200
    assert (
        api.post(WEB, json=web | {"message": "changed"}, headers=HOOK).status_code
        == 409
    )
    path = f"/leads/{key}"
    reply = sample("reply") | {"conversation_id": token, "event_id": str(uuid4())}
    assert api.post(path + "/reply", json=reply, headers=CRM).status_code == 201
    repeated = api.post(path + "/reply", json=reply, headers=CRM)
    assert repeated.status_code == 200 and repeated.json()["replay"]
    # Expiry tests can leave future-dated fixtures in the shared test database.
    # Check the exact row position and one-row page against the persisted order.
    with repo.transaction() as tx:
        position = tx.execute(
            """select count(*) as n from leads where updated_at >
            (select updated_at from leads where id=%s)
            or (updated_at=(select updated_at from leads where id=%s) and id<%s)""",
            (key, key, key),
        ).fetchone()["n"]
    page = api.get(f"/leads?limit=1&offset={position}", headers=CRM).json()
    assert len(page) == 1 and page[0]["id"] == key
    record = api.get(path, headers=CRM).json()
    assert record["source_history"] == ["instagram", "website"]
    assert record["score"] is None and record["requirement"] is None
    history = api.get(path + "/activities", headers=CRM).json()
    assert len(history) == 3 and history[2]["kind"] == "reply"
    assert history[2]["event"]["message"] == reply["message"]
    assert history[0]["event"]["supplied"]["username"] == ig["username"]
    assert history[1]["event"]["supplied"]["consent"] is True


def test_conversation_isolation(api):
    key = api.post(WEB, json=sample("website"), headers=HOOK).json()["lead_id"]
    other = api.post(
        IG, json=sample("instagram") | {"email": None}, headers=HOOK
    ).json()["lead_id"]
    reply = sample("reply")
    for target, data in [
        (other, reply),
        (uuid4(), reply),
        (key, reply | {"source": "instagram"}),
    ]:
        assert (
            api.post(f"/leads/{target}/reply", json=data, headers=CRM).status_code
            == 404
        )
    assert (
        api.post(
            f"/leads/{key}/reply", json=reply | {"message": " "}, headers=CRM
        ).status_code
        == 422
    )
    assert api.post(f"/leads/{key}/reply", json=reply, headers=CRM).status_code == 201
    nested = reply | {"conversation_id": reply["event_id"], "event_id": "nested"}
    assert api.post(f"/leads/{key}/reply", json=nested, headers=CRM).status_code == 404
    assert len(api.get("/leads", headers=CRM).json()) == 2


def test_review_and_optout(api):
    site = sample("website")
    key = api.post(WEB, json=site | {"consent": False}, headers=HOOK).json()["lead_id"]
    assert (
        api.post(IG, json=sample("instagram") | {"consent": True}, headers=HOOK).json()[
            "lead_id"
        ]
        == key
    )
    assert (
        api.post(f"/leads/{key}/reply", json=sample("reply"), headers=CRM).status_code
        == 201
    )
    assert api.get(f"/leads/{key}", headers=CRM).json()["opted_out"]
    second = site | {
        "submission_id": "new",
        "email": "second@example.org",
        "phone": None,
        "message": "I need a human",
    }
    other = api.post(WEB, json=second, headers=HOOK).json()["lead_id"]
    assert api.get(f"/leads/{other}", headers=CRM).json()["status"] == "Handed Over"
    conflict = api.post(
        IG,
        json=sample("instagram") | {"event_id": "collision", "email": second["email"]},
        headers=HOOK,
    )
    assert conflict.status_code == 409 and conflict.json()["outcome"] == "conflict"
    assert conflict.json()["lead_id"] is None


def test_outage_recovery(api):
    real = api.app.dependency_overrides[get_repository]()
    broken = Mock()
    broken.apply.side_effect = broken.recent.side_effect = DatabaseUnavailable(
        "private"
    )
    api.app.dependency_overrides[get_repository] = lambda: broken
    assert api.get("/leads", headers=CRM).status_code == 503
    res = api.post(IG, json=sample("instagram"), headers=HOOK)
    assert res.status_code == 202 and res.json()["outcome"] == "queued"
    local = queue(api.app.state.settings)
    assert local.replay(real) == 1
    assert (
        real.history(real.recent(1, 0)[0].id)[0].event.message
        == sample("instagram")["message"]
    )
    api.app.state.settings.leadflow_queue_key = None
    res = api.post(IG, json=sample("instagram"), headers=HOOK)
    assert res.status_code == 503 and "private" not in res.text


def test_malformed_and_sensitive_payloads(api):
    res = api.post(
        WEB,
        content='{"email":"private",',
        headers={**HOOK, "Content-Type": "application/json"},
    )
    assert res.status_code == 422 and "private" not in res.text
    for bad in ["test..user@example.org", "a@-x.org"]:
        assert (
            api.post(
                WEB, json=sample("website") | {"email": bad}, headers=HOOK
            ).status_code
            == 422
        )
    data = sample("website") | {"message": "Please unsubscribe me. I want a human."}
    result = api.post(WEB, json=data, headers=HOOK)
    key = result.json()["lead_id"]
    assert api.get(f"/leads/{key}", headers=CRM).json()["status"] == "Opted-out"
    repo = api.app.dependency_overrides[get_repository]()
    with repo.transaction() as tx:
        assert (
            tx.execute(
                "select count(*) from human_reviews where lead_id=%s", (key,)
            ).fetchone()[0]
            == 1
        )


def test_storage_error_is_redacted(api):
    import psycopg

    broken = Mock()
    broken.apply.side_effect = psycopg.IntegrityError("private failure")
    api.app.dependency_overrides[get_repository] = lambda: broken
    result = api.post(IG, json=sample("instagram"), headers=HOOK)
    assert result.status_code == 503 and result.json() == {
        "detail": "storage_unavailable"
    }


@pytest.mark.postgres
def test_concurrent_replies(pg):
    from app.capture import ReplyPayload, as_command
    from tests.test_postgres import race

    data = sample("instagram") | {
        "sender_id": str(uuid4()),
        "event_id": str(uuid4()),
        "email": None,
    }
    result = pg.apply(as_command(InstagramPayload(**data).normalize()))
    reply = ReplyPayload(
        **(
            sample("reply")
            | {
                "event_id": str(uuid4()),
                "source": "instagram",
                "conversation_id": result.conversation_id,
            }
        )
    )
    cmd = as_command(reply.normalize(), result.lead_id)
    receipts = race(pg, [cmd] * 5)
    assert sum(not item.replay for item in receipts) == 1
    assert len(pg.history(result.lead_id)) == 2
