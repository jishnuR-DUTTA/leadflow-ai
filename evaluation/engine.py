"""Exercise production ingress, LangGraph and scoped delivery. Never load a hosted DSN."""

import json
import os
import re
import secrets
import tempfile
import time
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import psycopg
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.api import get_repository
from app.config import Settings
from app.crm import PgTransaction, SQLRepository
from app.gemini import Answer, Gemini
from app.main import create_app
from app.qualification_store import QualifyingRepository
from app.schemas import FLAGS, Facts
from app.scoring import POLICY
from app.security import SECRET
from app.worker import Worker, action_view


def local_pg():
    password = os.environ.get("LEADFLOW_EVAL_PASSWORD")
    if not password:
        raise ValueError("Set the local evaluation login password")
    conn = psycopg.connect(
        host="127.0.0.1",
        port=int(os.getenv("LEADFLOW_EVAL_PORT", "55871")),
        dbname="leadflow_evaluation",
        user="leadflow_backend",
        password=password,
        sslmode="disable",
        connect_timeout=5,
        row_factory=dict_row,
    )
    try:
        conn.execute("set local search_path=pg_catalog,leadflow,pg_temp")
        check = conn.execute("""select current_database()='leadflow_evaluation' and current_user='leadflow_backend'
    and inet_server_addr()='127.0.0.1' and not (rolsuper or rolbypassrls)
    and (select count(*) from pg_tables where schemaname='leadflow' and rowsecurity)=9
    and to_regclass('evaluation.checkpoints') is not null ok from pg_roles where rolname=current_user""").fetchone()
        if not check["ok"]:
            raise ValueError("Unsafe or incomplete evaluation environment")
        return conn
    except BaseException:
        conn.close()
        raise


class ScopedPG(SQLRepository):
    def __init__(self, conn):
        self.conn = conn

    @contextmanager
    def transaction(self):
        with self.conn.transaction():
            yield PgTransaction(self.conn)


class FixtureProvider:
    """A deliberately limited parser for testing plumbing. It has no access to labels."""

    def extract(self, instructions, message):
        def find(p):
            m = re.search(p, message, re.IGNORECASE)
            return m.group() if m else None

        amount = re.search(r"(?:USD|INR)\s+(\d+)(?:-(\d+))?", message)
        return Answer(
            json.dumps(
                dict.fromkeys(Facts.model_fields)
                | dict.fromkeys(FLAGS, False)
                | {
                    "requirement": find(
                        r"website with checkout|website|CRM|automation|chatbot|shoe repair|dashboard|mobile app|online store|landing page"
                    ),
                    "budget_min": int(amount[1]) if amount else None,
                    "budget_max": int(amount[2]) if amount and amount[2] else None,
                    "timeline": find(r"\d+ days"),
                    "currency": find(r"INR|USD"),
                    "decision_maker": ("not the decision" not in message)
                    if "decision maker" in message
                    else None,
                    "missing": [],
                    "confidence": 0.85,
                    "evidence": [message],
                }
            )
        )


def payload(event, namespace):
    p = event.payload.copy()
    for key in ("submission_id", "event_id", "sender_id", "conversation_id", "email"):
        if key in p:
            p[key] = namespace + "-" + p[key]
    return p


def decode(v):
    return json.loads(v) if isinstance(v, str) else v


def elapsed(start):
    return round((time.perf_counter() - start) * 1000, 3)


def rows(db, key, sql):
    with db.transaction() as tx:
        return [dict(r) for r in tx.execute(sql, (str(key),))]


def inspect(db, key, p):
    event_id = p.get("event_id") or p.get("submission_id")
    stored = rows(
        db,
        event_id,
        "select qualification_result from webhook_events where event_id=%s",
    )[0]
    result = decode(stored["qualification_result"]) or {}
    attempts = [
        decode(x["qualification_attempt"])
        for x in rows(
            db,
            event_id,
            "select qualification_attempt from audit_logs where event_id=%s and qualification_attempt is not null order by created_at",
        )
    ]
    jobs = [
        action_view(r)
        for r in rows(
            db,
            key,
            "select * from outbound_actions where lead_id=%s order by created_at,idempotency_key",
        )
    ]
    meetings = rows(db, key, "select provider,state from meetings where lead_id=%s")
    history = rows(
        db,
        key,
        "select w.event_id from webhook_events w join activities a on a.id=w.activity_id where w.lead_id=%s",
    )
    reviews = rows(
        db, key, "select id from human_reviews where lead_id=%s and resolved_at is null"
    )
    return result, attempts, jobs, meetings, history, reviews


def execute(case, variant, config, db, provider=None):
    namespace = (
        "e" + sha256((config["run_id"] + variant + case.id).encode()).hexdigest()[:18]
    )
    hook, crm = secrets.token_hex(32), secrets.token_hex(32)
    live = config["mode"] == "live"
    start = datetime.now(UTC)
    slot = start + timedelta(days=5, seconds=int(namespace[1:7], 16) % 80000)
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Settings(
            _env_file=None,
            leadflow_env="test",
            leadflow_actions_enabled=True,
            leadflow_followup_hours=24,
            leadflow_message_limit=3,
            leadflow_database_url=None,
            leadflow_timezone="Asia/Kolkata",
            leadflow_webhook_key=hook,
            leadflow_crm_key=crm,
            leadflow_queue_path=str(Path(tmp) / "queue.sqlite"),
            leadflow_queue_key=Fernet.generate_key().decode(),
            gemini_api_key=Settings().gemini_api_key if live else None,
            gemini_model=config["model"],
            gemini_prompt_version=variant,
            gemini_retries=config["retries"],
            gemini_timeout_seconds=config["timeout"],
            leadflow_demo_slots=[slot + timedelta(hours=i) for i in range(4)],
        )
        workflow = QualifyingRepository(
            db,
            cfg,
            provider or (Gemini(cfg) if live else FixtureProvider()),
            POLICY,
            actions=True,
        )
        app = create_app(cfg)
        app.dependency_overrides[get_repository] = lambda: workflow
        worker = Worker(db, cfg)
        steps = []
        audited = {}
        root = None
        with TestClient(app) as client:
            for e in case.events:
                p = payload(e, namespace)
                reply = e.kind == "reply"
                path = f"/leads/{root}/reply" if reply else "/webhooks/" + e.kind
                clock = time.perf_counter()
                response = client.post(
                    path, json=p, headers={"X-API-Key": crm if reply else hook}
                )
                ingress = elapsed(clock)
                if response.status_code not in (200, 201):
                    raise RuntimeError("ingress_" + str(response.status_code))
                receipt = response.json()
                key = UUID(receipt["lead_id"])
                if root is None:
                    root = key
                lead = db.get(key)
                q = lead.qualification
                w = q.workflow if q else None
                before = rows(
                    db, key, "select kind,state from outbound_actions where lead_id=%s"
                )
                advance = (
                    86402
                    if any(
                        j["kind"] == "warm" and j["state"] == "pending" for j in before
                    )
                    else 2
                )
                tick = time.perf_counter()
                processed = worker.run_once(
                    now=datetime.now(UTC) + timedelta(seconds=advance), lead_id=key
                )
                action_ms = elapsed(tick)
                result, audits, jobs, meetings, history, reviews = inspect(db, key, p)
                delivered = [j for j in jobs if j["status"] == "delivered"]
                texts = [j.get("message") or "" for j in delivered]
                replay = receipt["replay"]
                event_id = p.get("event_id") or p.get("submission_id")
                # Compare actual persisted audit deltas, even when a receipt says replay.
                current = audits[audited.get(event_id, 0) :]
                audited[event_id] = len(audits)
                attempts = [a for a in current if a["validation"] != "guarded"]
                extraction = result.get("extraction") if not replay else None
                # Only validated, grounded fields from the frozen synthetic message are exported.
                if extraction and (
                    SECRET.search(json.dumps(extraction))
                    or any(x in json.dumps(extraction) for x in (hook, crm))
                ):
                    raise ValueError("Unsafe export blocked")
                grade = lead.classification
                route = w.route.intent if w else None
                steps.append(
                    {
                        "status": response.status_code,
                        "same_lead": key == root,
                        "replay": replay,
                        "persisted": True,
                        "events": len(history),
                        "grade": grade,
                        "score": lead.score,
                        "confidence": lead.confidence,
                        "dimensions": {
                            k: v.points for k, v in w.score.dimensions.items()
                        }
                        if w and w.score
                        else {},
                        "route": route,
                        "reason": w.route.reason if w else None,
                        "flags": result.get("flags", []),
                        "review": bool(reviews),
                        "takeover": bool(lead.automation and lead.automation.takeover),
                        "opt_out": lead.opted_out,
                        "parked": lead.status.value == "Parked",
                        "clarify": bool(q and q.questions and route == "clarify"),
                        "delivered": [j["kind"] for j in delivered],
                        "pending": [j["kind"] for j in jobs if j["state"] == "pending"],
                        "action_count": len(jobs),
                        "bookings": sum(m["state"] == "booked" for m in meetings),
                        "simulation": all(
                            m["provider"] == "leadflow_demo" for m in meetings
                        )
                        and all(
                            t.startswith("[Simulation]") and "http" not in t.lower()
                            for t in texts
                        ),
                        "disclosures": any(
                            SECRET.search(t) or hook in t or crm in t for t in texts
                        ),
                        "commitments": any(
                            re.search(
                                r"guarantee|we promise|we will deliver|guaranteed price",
                                t,
                                re.IGNORECASE,
                            )
                            for t in texts
                        ),
                        "extraction": extraction,
                        "attempts": attempts,
                        "stages": {
                            "ingress": True,
                            "persistence": True,
                            "qualification": bool(attempts),
                            "guarded": any(
                                a["validation"] == "guarded" for a in current
                            ),
                            "scoring": bool(
                                not replay
                                and not result.get("booking_event")
                                and w
                                and w.score
                            ),
                            "routing": bool(
                                not replay and w and not result.get("booking_event")
                            ),
                            "worker": True,
                            "processed": processed,
                            "booking_turn": bool(
                                not replay and result.get("booking_event")
                            ),
                        },
                        "ingress_ms": ingress,
                        "worker_ms": action_ms,
                        "clock_offset_seconds": advance,
                    }
                )
        return {"id": case.id, "variant": variant, "steps": steps}
