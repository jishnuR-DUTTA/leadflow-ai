"""Isolated dashboard tests. The only HTTP server here is FastAPI TestClient."""

import json
from datetime import date
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError
from streamlit.testing.v1 import AppTest

from app.api import get_repository
from app.capture import InstagramPayload, WebsitePayload
from app.config import Settings
from app.crm import DatabaseUnavailable
from app.main import create_app
from app.persistence import queue
from dashboard.client import APIError, Client
from dashboard.config import Config
from dashboard.formatting import cohort, counts, filter_leads, summary
from dashboard.scenarios import SCENARIOS, draft, send_once
from dashboard.views.evaluation import GRADES, load
from tests.test_actions import open_hot, tick
from tests.test_capture import CRM, HOOK
from tests.test_qualification import follow, inbound

ROOT = Path(__file__).resolve().parents[1]


def config(**kw):
    return Config(
        _env_file=None, crm_key=CRM["X-API-Key"], webhook_key=HOOK["X-API-Key"], **kw
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org:8000",
        "http://user@localhost:8000",
        "http://localhost:8000?key=test",
        "http://127.0.0.1:8080/path",
    ],
)
def test_loopback(url):
    with pytest.raises(ValidationError):
        config(api_url=url)
    assert config(api_url="http://localhost:8000/").api_url == "http://localhost:8000"


@pytest.mark.parametrize("status", [401, 403, 409, 422, 429, 500, 503])
def test_private_errors(status):
    handler = Mock(
        return_value=httpx.Response(status, json={"detail": "sensitive-private"})
    )
    api = Client(config(), transport=httpx.MockTransport(handler))
    with pytest.raises(APIError) as exc:
        api.post("/webhooks/website", {})
    assert (
        exc.value.status == status
        and "sensitive-private" not in str(exc.value)
        and HOOK["X-API-Key"] not in str(exc.value)
    )
    assert (
        handler.call_count == 1
        and handler.call_args.args[0].headers["X-API-Key"] == HOOK["X-API-Key"]
    )


def test_read_cache_pagination():
    seen = []

    def respond(request):
        assert request.headers["X-API-Key"] == CRM["X-API-Key"]
        seen.append(request.method)
        if request.method == "POST":
            return httpx.Response(200, json={})
        n = int(request.url.params["offset"])
        return httpx.Response(
            200, json=[{"id": str(i)} for i in range(n, min(n + 2, 5))]
        )

    api = Client(config(), transport=httpx.MockTransport(respond))
    for _ in range(2):
        assert len(api.rows("/leads", 2)) == 5
    assert len(seen) == 3
    api.post("/leads/test/reply", {})
    assert not api.cache
    api.rows("/leads", 2)
    assert len(seen) == 7 and not Client(config()).cache


def test_bad_response():
    for handler in (
        Mock(return_value=httpx.Response(200, text="private")),
        Mock(side_effect=httpx.ConnectError("private")),
    ):
        with pytest.raises(APIError, match="API") as exc:
            Client(config(), transport=httpx.MockTransport(handler)).request("/health")
        assert "private" not in str(exc.value)


def test_metrics():
    assert sum(counts([]).values()) == 0 and summary({})["Budget"] == "—"
    rows = [
        {
            "id": "a",
            "source": "website",
            "classification": "Hot",
            "bookings": 1,
            "reviews": 2,
            "pending": 0,
            "failed": 0,
            "score": 100,
            "confidence": 0.8,
            "created_at": "2026-12-15T23:00:00Z",
            "email": "synthetic@example.org",
            "phone": "+12025550145",
            "opted_out": False,
            "status": "Scored",
        },
        {
            "id": "b",
            "bookings": 0,
            "reviews": 0,
            "pending": 2,
            "failed": 1,
            "created_at": "2026-12-16T23:00:00Z",
            "opted_out": True,
        },
    ]
    assert counts(rows) == {
        "Total leads": 2,
        "Hot": 1,
        "Warm": 0,
        "Cold": 0,
        "Needs review": 1,
        "Booked": 1,
        "Pending jobs": 2,
        "Failed jobs": 1,
    }
    assert cohort(rows, (date(2026, 12, 15),) * 2) == rows[:1]
    assert (
        filter_leads(
            rows,
            "synthetic",
            ["Hot"],
            ["website"],
            ["Scored"],
            (80, 100),
            (80, 90),
            True,
            False,
        )
        == rows[:1]
    )
    assert filter_leads(rows, grades=["Unclassified"], opt=True) == rows[1:]
    assert all(rows[0][k] not in str(summary(rows[0])) for k in ("email", "phone"))


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_drafts(scenario):
    first = draft(scenario, "website")
    second = draft(scenario, "instagram", first["email"])
    assert WebsitePayload(**first).email == InstagramPayload(**second).email
    assert first["submission_id"] != second["event_id"]


def test_explicit_replay():
    api = Mock()
    state = {}
    data = draft(next(iter(SCENARIOS)), "website")
    send_once(api, state, "/webhooks/website", data)
    send_once(api, state, "/webhooks/website", data)
    assert api.post.call_count == 1
    send_once(api, state, None, None, True)
    assert (
        api.post.call_count == 2
        and api.post.call_args_list[0] == api.post.call_args_list[1]
    )


def test_artifacts(tmp_path):
    file = tmp_path / "results.json"
    assert load(file) is None
    data = {
        "dataset_size": 3,
        "accuracy": 1.0,
        "confusion_matrix": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        "per_class": {x: {"precision": 1, "recall": 1, "f1": 1} for x in GRADES},
        "extraction_accuracy": 1,
        "routing_correctness": 1,
        "duplicate_handling": 1,
        "latency_ms": {"average": 1, "p50": 1, "p95": 1},
        "prompt_accuracy": {"v1": 1, "v2": 1},
        "failure_analysis": [],
    }
    file.write_text(json.dumps(data))
    assert load(file).dataset_size == 3
    for patch in (
        {"dataset_size": 99},
        {"accuracy": 1.1},
        {"latency_ms": {}},
        {"prompt_accuracy": {}},
    ):
        file.write_text(json.dumps(data | patch))
        with pytest.raises(ValueError):
            load(file)


@pytest.fixture
def bridge(repo, tmp_path):
    cfg = Settings(
        _env_file=None,
        leadflow_webhook_key=HOOK["X-API-Key"],
        leadflow_crm_key=CRM["X-API-Key"],
        leadflow_queue_key=Fernet.generate_key().decode(),
        leadflow_queue_path=str(tmp_path / "q.db"),
    )
    app = create_app(cfg)
    app.dependency_overrides[get_repository] = lambda: repo
    with TestClient(app) as client:
        yield client, cfg


def test_reporting(repo, bridge):
    client, _ = bridge
    wf, w, cmd, key = open_hot(repo)
    wf.apply(follow(cmd, key, "1"))
    tick(w, key)
    for route in ("overview", "audit", "bookings"):
        assert client.get("/crm/" + route, headers=HOOK).status_code == 401
        res = client.get("/crm/" + route, headers=CRM, params={"limit": 1})
        assert res.status_code == 200 and res.headers["cache-control"] == "no-store"
    audit = client.get("/crm/audit", params={"lead_id": key}, headers=CRM).json()
    assert any(a["trace_id"] for a in audit)
    assert "masked_output" not in str(audit) and "message" not in audit[0]
    for route in ("overview", "bookings"):
        batches = []
        for offset in range(0, 100000, 200):
            batch = client.get(
                "/crm/" + route, params={"limit": 200, "offset": offset}, headers=CRM
            ).json()
            batches.extend(batch)
            if len(batch) < 200:
                break
        match = next(r for r in batches if r.get("lead_id", r["id"]) == str(key))
        assert (
            (match["bookings"] == 1 and match["score"] == 100)
            if route == "overview"
            else match["state"] == "booked"
        )


def button(app, name):
    return next(b for b in app.button if b.label == name)


def test_workspace_and_recovery(tmp_path, monkeypatch):
    from tests.sqlite_repo import SQLiteRepository

    repo = SQLiteRepository()
    _wf, _w, _cmd, _key = open_hot(repo)
    cfg = Settings(
        _env_file=None,
        leadflow_webhook_key=HOOK["X-API-Key"],
        leadflow_crm_key=CRM["X-API-Key"],
        leadflow_queue_key=Fernet.generate_key().decode(),
        leadflow_queue_path=str(tmp_path / "queue.sqlite"),
    )
    server = create_app(cfg)
    server.dependency_overrides[get_repository] = lambda: repo
    password = uuid4().hex
    monkeypatch.setenv("LEADFLOW_DASHBOARD_PASSWORD", password)
    monkeypatch.setenv("LEADFLOW_CRM_KEY", CRM["X-API-Key"])
    monkeypatch.setenv("LEADFLOW_WEBHOOK_KEY", HOOK["X-API-Key"])
    with TestClient(server) as client:

        def request(self, path, *, body=None, params=None, method="GET", expected=dict):
            headers = HOOK if path.startswith("/webhooks") else CRM
            response = client.request(
                method, path, headers=headers, params=params, json=body
            )
            assert response.status_code == 200, (path, response.status_code)
            return response.json()

        monkeypatch.setattr(Client, "request", request)
        at = AppTest.from_file(
            str(ROOT / "dashboard" / "main.py"), default_timeout=25
        ).run()
        assert not at.sidebar.button
        at.text_input[0].set_value(password)
        button(at, "Open workspace").click().run()
        assert not at.exception and at.title[0].value == "Overview"
        for page in [
            "Lead CRM",
            "Conversations",
            "Consultations",
            "Human review",
            "Simulator",
            "Evaluation",
            "Monitoring",
        ]:
            button(at, page).click().run()
            assert not at.exception and not at.error and at.title[0].value == page, page
            if page == "Lead CRM":
                assert any(s.value == "Score breakdown" for s in at.subheader)
            if page == "Evaluation":
                assert at.info
        q = queue(cfg)
        failed = Mock()
        failed.apply.side_effect = DatabaseUnavailable()
        q.submit(failed, inbound("Synthetic enquiry"))
        at.radio[0].set_value("Errors").run()
        button(at, "Retry oldest operation").click().run()
        assert q.counts() == (1, 0) and at.warning
        at.checkbox[0].check()
        button(at, "Retry oldest operation").click().run()
        assert not at.exception and q.counts() == (0, 0)
        button(at, "Lock workspace").click().run()
        assert not at.sidebar.button
    repo.db.close()
