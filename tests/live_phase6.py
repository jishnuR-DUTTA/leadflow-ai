"""Explicit live test. Writes synthetic records to the configured Supabase project."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.persistence import repository
from app.worker import Worker, action_view
from tests.live_phase5 import CASES


def main():
    prefix = "p6-" + uuid4().hex[:12]
    print("Synthetic run", prefix, flush=True)
    start = (datetime.now(UTC) + timedelta(days=5, minutes=uuid4().int % 1440)).replace(
        second=0, microsecond=0
    )
    slots = [start + timedelta(hours=i) for i in range(3)]
    cfg = Settings(leadflow_followup_hours=0, leadflow_demo_slots=slots)
    assert cfg.gemini_api_key and cfg.leadflow_actions_enabled
    db = repository(cfg)
    db.verify()
    app = create_app(cfg)
    worker = Worker(db, cfg)
    hook = {"X-API-Key": cfg.leadflow_webhook_key.get_secret_value()}
    crm = {"X-API-Key": cfg.leadflow_crm_key.get_secret_value()}

    def request(path, body, headers, expected=201):
        with TestClient(app, raise_server_exceptions=False) as api:
            response = api.post(path, headers=headers, json=body)
            assert response.status_code == expected, (path, response.status_code)
            return response.json()

    def opening(index):
        event = f"{prefix}-{index}"
        _, intent, msg, budget, timeline = CASES[[0, 0, 1, 2, 3, 4, 1][index]]
        body = {
            "submission_id": event,
            "name": "Synthetic Test",
            "email": event + "@example.org",
            "message": msg,
            "timestamp": datetime.now(UTC).isoformat(),
            "budget": budget,
            "currency": "INR" if budget else None,
            "timeline": timeline,
        }
        path = "/webhooks/website"
        if index == 1:
            path = "/webhooks/instagram"
            body = {
                "event_id": event,
                "sender_id": event,
                "username": "demo",
                "event_type": "dm",
                "message": msg + " My budget is INR 80000. Launch in 20 days.",
                "timestamp": body["timestamp"],
            }
        key = request(path, body, hook)["lead_id"]
        if index == 0:
            assert request(path, body, hook, 200)["replay"]
        lead = db.get(key)
        print(
            index,
            lead.classification,
            lead.score,
            lead.qualification.workflow.route.intent,
            flush=True,
        )
        assert lead.qualification.workflow.route.intent == intent, index
        return key

    def reply(i, text):
        body = {
            "source": "instagram" if i == 1 else "website",
            "conversation_id": f"{prefix}-{i}",
            "event_id": f"{prefix}-reply-{i}",
            "message": text,
            "timestamp": datetime.now(UTC).isoformat(),
        }
        url = f"/leads/{keys[i]}/reply"
        assert request(url, body, crm)["lead_id"] == keys[i]
        if i == 0:
            assert request(url, body, crm, 200)["replay"]

    def run(i):
        return worker.run_once(lead_id=keys[i])

    with ThreadPoolExecutor(3) as pool:
        keys = list(pool.map(opening, range(7)))
        reply(6, "Please do not email me again. I have a complaint.")
        print("Worker counts", list(pool.map(run, range(7))), flush=True)
        assert all(db.get(keys[i]).automation.slots == slots for i in (0, 1))
        list(pool.map(lambda i: reply(i, "Slot 1"), [0, 1]))
        print("Both reservation attempts completed", flush=True)
        reply(4, "Budget INR 80000. Launch in 20 days.")
        list(pool.map(run, [0, 1, 4]))
    with TestClient(app) as api:
        assert api.get("/reviews", headers=hook).status_code == 401
        reviews = api.get("/reviews?limit=200", headers=crm).json()
        rid = next(r["id"] for r in reviews if r["lead_id"] == keys[5])
        path = "/reviews/" + rid
        assert (
            api.post(
                path + "/assign", headers=crm, json={"owner": "demo.operator"}
            ).status_code
            == 200
        )
        assert (
            api.post(
                path + "/resolve",
                headers=crm,
                json={"notes": "Synthetic case reviewed. Remain paused."},
            ).status_code
            == 200
        )
        assert db.get(keys[5]).automation.takeover
        assert api.get("/leads/" + keys[0] + "/booking", headers=crm).status_code == 200
        assert (
            api.get("/leads/" + keys[2] + "/actions", headers=crm).json()[0]["status"]
            == "delivered"
        )
    with db.transaction() as tx:
        rows = tx.execute(
            """select * from outbound_actions where event_id like %s order by created_at""",
            (prefix + "-%",),
        ).fetchall()
        messages = [action_view(row) for row in rows if row["delivery_id"]]
        print("Simulated deliveries", sorted(m["kind"] for m in messages))
        assert sorted(m["kind"] for m in messages) == sorted(
            [
                "invite",
                "invite",
                "confirmation",
                "conflict",
                "warm",
                "clarify",
                "invite",
            ]
        )
        assert len({m["delivery_id"] for m in messages}) == len(messages)
        assert all(
            m["simulated"] and m["message"].startswith("[Simulation]") for m in messages
        )
        assert (
            tx.execute(
                """select count(*) n from meetings where lead_id in (%s,%s) and state='booked'""",
                tuple(keys[:2]),
            ).fetchone()["n"]
            == 1
        )
        assert any(
            str(r["lead_id"]) == keys[6] and r["state"] == "cancelled" for r in rows
        )
        assert not any(str(m["lead_id"]) in keys[5:] for m in messages)
        assert (
            tx.execute(
                "select count(*) n from human_reviews where event_id like %s",
                (prefix + "-%",),
            ).fetchone()["n"]
            == 2
        )
        assert (
            tx.execute(
                "select count(*) n from audit_logs where event_id like %s and decision='qualification_valid'",
                (prefix + "-%",),
            ).fetchone()["n"]
            == 7
        )
    assert (
        db.get(keys[3]).status == "Parked"
        and db.get(keys[4]).classification == "Hot"
        and db.get(keys[6]).opted_out
    )
    print(
        "PASS: hosted CRM, Gemini, outbox, concurrent slot conflict, review and suppression"
    )


if __name__ == "__main__":
    main()
