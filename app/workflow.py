"""One synchronous LangGraph run per normalized capture or queue replay."""

import json
import re
import time
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from typing import TypedDict
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.actions import Reference, booking_reply, plan
from app.capture import as_command
from app.crm import DatabaseUnavailable, insert, read_lead
from app.decisions import Confidence, Decision, Route, Score
from app.domain import Command, Lead, Result
from app.qualification import Outcome, run
from app.qualification_store import QualifyingRepository
from app.schemas import Qualification, Snapshot
from app.scoring import NO_PURCHASE, assess, route, score
from app.status import Status, check_transition


class State(TypedDict, total=False):
    event_id: str
    source: str
    message: str
    trace_id: str
    prompt_version: str
    model: str
    command: Command
    receipt: Result
    lead_id: UUID
    lead: Lead
    outcome: Outcome
    snapshot: Snapshot
    now: datetime
    flags: list[str]
    conflicts: list[str]
    evidence: float
    context: str
    result: Score | None
    confidence: Confidence
    routing: Route
    proposed: list[str]
    error: str | None
    booking_handled: bool
    stale: bool
    status: Status


def inspect_evidence(lead: Lead, records: list[dict]):
    """Compare supplied facts against grounded extractions. Newer replies supersede older estimates."""
    latest = {}
    conflicts = set()
    messages = []
    for row in records:
        item = row["extraction"]
        if item and not row["flags"]:
            if item["budget_min"] is not None or item["budget_max"] is not None:
                latest.pop("budget_min", None)
                latest.pop("budget_max", None)
            if (
                item["decision_maker"] is not None
                and "decision_maker" in latest
                and item["decision_maker"] != latest["decision_maker"]
            ):
                conflicts.add("decision_maker")
            if item["decision_maker"] is True and re.search(
                r"\bnot (?:the |a )?(?:final )?(?:decision[ -]maker|approver)\b",
                row["message"],
                re.IGNORECASE,
            ):
                conflicts.add("decision_maker")
            latest.update({k: v for k, v in item.items() if v is not None})
            # A valid literal excerpt may omit "not" or another crucial qualifier.
            messages.append(row["message"])
            if NO_PURCHASE.search(row["message"]):
                conflicts.add("no_purchase_intent")
    for field in ("currency", "decision_maker", "email", "phone", "timeline"):
        value = getattr(lead, field)
        if (
            value is not None
            and field in latest
            and str(value).casefold() != str(latest[field]).casefold()
        ):
            conflicts.add(field)
    if lead.budget is not None and (
        latest.get("budget_min", 0) > float(lead.budget)
        or latest.get("budget_max", latest.get("budget_min", float("inf")))
        < float(lead.budget)
    ):
        conflicts.add("budget")
    return sorted(conflicts), "\n".join(messages)


def questions(lead: Lead, q: Snapshot, now: datetime):
    prior = lead.qualification
    proposed = list(prior.workflow.proposed) if prior and prior.workflow else []
    if prior and prior.deadline and q.deadline:
        q.deadline = prior.deadline
    if q.conservative_at(now):
        q.questions = []
    fresh = []
    for question in q.questions:
        if len(proposed) >= 2:
            break
        if question not in proposed:
            fresh.append(question)
            proposed.append(question)
    q.questions = fresh
    return proposed


def transition(lead: Lead, reply: bool, intent: str, scored: bool) -> Status:
    current = lead.status
    if intent in ("suppress", "human_review"):
        target = Status.OUT if intent == "suppress" else Status.REVIEW
    else:
        if current == Status.NEW or reply:
            check_transition(current, Status.QUALIFYING, reply)
            current = Status.QUALIFYING
        target = Status.SCORED if scored and intent != "clarify" else current
    check_transition(current, target, reply)
    return target


def process(repo: QualifyingRepository, command: Command) -> Result:
    event = command.capture
    cfg = repo.settings
    policy = repo.policy
    trace = str(uuid4())
    path = []
    stack = ExitStack()
    tx = None
    records = []
    payload = {}
    cached = None
    graph = StateGraph(State)

    def node(name, fn):
        def measured(s: State):
            start = time.perf_counter()
            try:
                changes = fn(s)
            except Exception:
                path.append(
                    {
                        "node": name,
                        "outcome": "failed",
                        "ms": round((time.perf_counter() - start) * 1000, 3),
                    }
                )
                raise
            path.append(
                {
                    "node": name,
                    "outcome": changes.get("error") or "ok",
                    "ms": round((time.perf_counter() - start) * 1000, 3),
                }
            )
            return changes

        graph.add_node(name, measured)

    def validate(s):
        if event.event_id != command.event_id or event.source != command.source:
            raise ValueError("Invalid event")
        return {
            "message": event.message,
            "source": event.source,
            "event_id": event.event_id,
        }

    def normalize(s):
        # Rebuild trusted fields on encrypted replay as well as first delivery.
        return {"command": as_command(event, command.lead_id)}

    def persist(s):
        receipt = repo.db.apply(s["command"])
        return {"receipt": receipt, "lead_id": receipt.lead_id}

    def claim(s):
        nonlocal cached
        receipt, lead, cached = repo.claim(s["command"], s["receipt"], trace)
        return {"receipt": receipt, "lead": lead}

    def booking_turn(s):
        return {
            "booking_handled": booking_reply(
                repo, s["command"], str(s["lead_id"]), trace, repo.booking
            )
        }

    def enqueue_actions(s):
        lead = read_lead(tx, str(s["lead_id"]))
        plan(tx, lead, Reference.of(event), s["routing"], s["now"], cfg)
        return {}

    def qualify(s):
        if cached:
            item = cached["extraction"]
            return {
                "outcome": Outcome(
                    Qualification.model_validate(item) if item else None,
                    cached["flags"],
                    cached["error"],
                ),
                "error": cached["error"],
                "model": cached["model"],
                "prompt_version": cached["prompt_version"],
            }
        outcome = run(
            event,
            s["lead"],
            repo.provider,
            cfg,
            repo.auditor(s["command"], str(s["lead_id"]), trace),
        )
        return {"outcome": outcome, "error": outcome.error}

    def validate_result(s):
        # SDK repair/validation happens inside run. Verify grounding before projection.
        if item := s["outcome"].extraction:
            item.grounded(s["message"])
        return {"flags": s["outcome"].flags}

    def project(s):
        nonlocal tx, records, payload
        tx = stack.enter_context(repo.db.transaction())
        projection = repo.project(
            tx, s["command"], str(s["lead_id"]), trace, s["outcome"], cached
        )
        if not projection:
            return {
                "stale": True,
                "receipt": s["receipt"].model_copy(
                    update={"qualification_pending": True}
                ),
            }
        lead, q, now, payload, records = projection
        return {"lead": lead, "snapshot": q, "now": now}

    def safety(s):
        q = s["snapshot"]
        conflicts, context = inspect_evidence(s["lead"], records)
        flags = set(q.flags)
        if q.state == "opted_out":
            flags.add("opt_out")
        if q.state == "review" and not flags:
            flags.add("review_hold")
        if q.state == "failed":
            return {
                "error": s["error"] or "prior_failure",
                "flags": sorted(flags),
                "conflicts": conflicts,
                "context": context,
            }
        return {"flags": sorted(flags), "conflicts": conflicts, "context": context}

    def scoring(s):
        if s["flags"] or s["error"] or not policy:
            return {"result": None}
        lead = s["lead"]
        # Later numeric replies about timing must not reinterpret the earlier budget.
        budget_message = next(
            (
                row["message"]
                for row in reversed(records)
                if not row["flags"]
                and row["extraction"]
                and row["extraction"]["budget_min"] is not None
            ),
            "",
        )
        return {
            "result": score(
                s["snapshot"].facts,
                bool(lead.source_ids.get("instagram")),
                s["context"],
                policy,
                budget_context=budget_message,
                authority_conflict="decision_maker" in s["conflicts"],
            )
        }

    def confidence(s):
        q = s["snapshot"]
        # Literal grounding is mandatory. Unparseable timelines and ambiguous budgets reduce support.
        quality = (
            1.0
            if any(
                r["extraction"] and not r["flags"] and r["extraction"]["evidence"]
                for r in records
            )
            else 0.0
        )
        if result := s["result"]:
            if q.facts.timeline and not result.dimensions["timeline"].points:
                quality -= 0.2
            if result.dimensions["budget"].points == 15:
                quality -= 0.2
        return {"confidence": assess(q, max(0, quality), s["conflicts"])}

    def routing(s):
        q = s["snapshot"]
        if repo.actions and q.deadline:
            q.deadline = s["now"] + timedelta(hours=cfg.leadflow_clarification_hours)
        proposed = questions(s["lead"], q, s["now"])
        decision = route(
            s["flags"], s["confidence"], s["result"], bool(q.questions), policy
        )
        if decision.intent != "clarify":
            q.questions = []
            if decision.review and q.state not in ("failed", "opted_out"):
                q.state = "review"
                q.deadline = None
            prior = s["lead"].qualification
            proposed = prior.workflow.proposed if prior and prior.workflow else []
        return {"routing": decision, "proposed": proposed}

    def prepare(s):
        q = s["snapshot"]
        intent = (
            s["routing"].intent
            if policy
            else {
                "opted_out": "suppress",
                "failed": "human_review",
                "review": "human_review",
            }.get(q.state, "qualify")
        )
        reopen = repo.actions and s["lead"].status in (Status.SENT, Status.PARKED)
        status = transition(
            s["lead"], command.reply or reopen, intent, bool(s["result"])
        )
        if policy:
            old = s["lead"].qualification
            previous = old.workflow if old else None
            q.workflow = Decision(
                trace_id=trace,
                score=s["result"] or (previous.score if previous else None),
                confidence=s["confidence"],
                route=s["routing"],
                on_expiry=route(s["flags"], s["confidence"], s["result"], False, policy)
                if intent == "clarify"
                else None,
                flags=s["flags"],
                scored_at=s["now"]
                if s["result"]
                else previous.scored_at
                if previous
                else None,
                decided_at=s["now"],
                model=q.model,
                prompt_version=q.prompt_version,
                version=policy.version,
                revision=policy.revision,
                missing=q.missing,
                proposed=s["proposed"],
                status=status.value,
            )
        return {"status": status}

    def update(s):
        repo.update(
            tx, s["command"], s["lead"], s["snapshot"], s["now"], payload, s["status"]
        )
        return {}

    def audit(s):
        decision = s["snapshot"].workflow
        if decision:
            masked = decision.model_dump(mode="json", exclude={"proposed"})
            masked["path"] = path + [{"node": "audit", "outcome": "ok"}]
            insert(
                tx,
                "audit_logs",
                id=str(uuid4()),
                source=event.source,
                event_id=event.event_id,
                lead_id=str(s["lead_id"]),
                created_at=datetime.now(UTC).isoformat(),
                decision=decision.route.intent,
                action=None,
                model_version=s["model"],
                prompt_version=s["prompt_version"],
                masked_output=json.dumps(masked),
            )
        return {}

    for name, fn in (
        ("validate_event", validate),
        ("normalize", normalize),
        ("persist_lead", persist),
        ("deduplicate", claim),
        ("qualify", qualify),
        ("validate_qualification", validate_result),
        ("merge", project),
        ("safety", safety),
        ("score", scoring),
        ("assess_confidence", confidence),
        ("route", routing),
        ("crm_update", update),
        ("audit", audit),
    ):
        node(name, fn)

    def failure(s):
        return {"error": s["error"] or "qualification_failed"}

    node("handle_error", failure)

    def chain(*names):
        for a, b in pairwise(names):
            graph.add_edge(a, b)

    chain(START, "validate_event", "normalize", "persist_lead")
    graph.add_conditional_edges(
        "persist_lead", lambda s: "deduplicate" if s["lead_id"] else END
    )
    if repo.actions:
        node("booking_turn", booking_turn)
        node("enqueue_actions", enqueue_actions)
        graph.add_conditional_edges(
            "booking_turn", lambda s: END if s["booking_handled"] else "qualify"
        )
    graph.add_conditional_edges(
        "deduplicate",
        lambda s: ("booking_turn" if repo.actions else "qualify") if s["lead"] else END,
    )
    chain("qualify", "validate_qualification")
    graph.add_conditional_edges(
        "validate_qualification", lambda s: "handle_error" if s["error"] else "merge"
    )
    chain("handle_error", "merge")
    graph.add_conditional_edges("merge", lambda s: END if s.get("stale") else "safety")
    chain("safety", "score", "assess_confidence")
    if policy:
        chain("assess_confidence", "route")
        branches = [
            "suppress",
            "human_review",
            "clarify",
            "consultation",
            "follow_up",
            "nurture",
        ]
        graph.add_conditional_edges("route", lambda s: s["routing"].intent, branches)
    else:
        branches = ["qualification_only"]
        chain("assess_confidence", "qualification_only")
    for branch in branches:
        node(branch, prepare)
        chain(branch, "crm_update")
    if repo.actions:
        chain("crm_update", "enqueue_actions", "audit", END)
    else:
        chain("crm_update", "audit", END)

    with tracing_context(enabled=False), stack:
        try:
            final = graph.compile().invoke(
                {
                    "trace_id": trace,
                    "model": cfg.gemini_model,
                    "prompt_version": cfg.gemini_prompt_version,
                }
            )
            return final["receipt"]
        except Exception as exc:
            if tx is None and not any(
                step["node"] == "deduplicate" and step["outcome"] == "ok"
                for step in path
            ):
                raise
            # Roll back projection before releasing this worker's lease. Encrypted
            # replay can retry the original command even if cleanup is offline.
            stack.__exit__(type(exc), exc, exc.__traceback__)
            # Save validated output privately so a projection retry skips the SDK.
            payload.pop("workflow", None)
            checkpoint = json.dumps({"pending": payload}) if payload else None
            with repo.db.transaction() as recovery:
                released = recovery.execute(
                    """update webhook_events set qualification_claim=null,qualification_until=null,qualification_result=coalesce(%s,qualification_result)
                    where source=%s and event_id=%s and qualification_claim=%s""",
                    (checkpoint, event.source, event.event_id, trace),
                )
                if released.rowcount:
                    insert(
                        recovery,
                        "audit_logs",
                        id=str(uuid4()),
                        source=event.source,
                        event_id=event.event_id,
                        decision="workflow_error",
                        created_at=datetime.now(UTC).isoformat(),
                        masked_output=json.dumps({"trace_id": trace, "path": path}),
                    )
            raise DatabaseUnavailable("Workflow projection failed") from None
