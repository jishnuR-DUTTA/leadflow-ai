"""Regression probes P1–P5 from the Phase 5 acceptance audit."""

from uuid import uuid4

import pytest

from app.capture import WebsitePayload, as_command
from app.scoring import score
from app.status import Status
from tests.test_qualification import answer, follow, inbound
from tests.test_scoring import facts
from tests.test_workflow import HOT, READY, workflow


def website(email, text, day=12, **kwargs):
    return as_command(
        WebsitePayload(
            submission_id=str(uuid4()),
            email=email,
            name="Synthetic Test",
            timestamp=f"2026-12-{day:02}T10:00:00Z",
            message=text,
            **kwargs,
        ).normalize()
    )


@pytest.mark.parametrize(
    "request_text",
    [
        "Please do not email me again.",
        "Please remove me from your mailing list.",
        "Don't send me any more emails.",
        "Take me off your email list.",
        "Stop emailing me.",
        "Please don’t text me again.",
    ],
)
def test_p1_block_before_sdk(repo, request_text):
    text = request_text + " " + HOT
    wf = workflow(repo, answer(text, **READY))
    cmd = inbound(text)
    key = wf.apply(cmd).lead_id
    assert wf.apply(cmd).replay
    lead = wf.get(key)
    assert lead.opted_out and lead.status == Status.OUT
    assert (
        lead.qualification.effective_route.intent == "suppress" and lead.score is None
    )
    assert not wf.provider.extract.called


def test_p1_late_opt_out_still_honored(repo):
    email = f"{uuid4()}@example.org"
    wf = workflow(repo, answer(HOT, **READY))
    initial = website(email, HOT, budget=80000, currency="INR")
    key = wf.apply(initial).lead_id
    wf.apply(
        website(
            email, "Remove me from your mailing list. I have a complaint.", 11, budget=1
        )
    )
    lead = wf.get(key)
    assert lead.budget == 80000 and lead.opted_out
    assert (
        lead.qualification.effective_route.review
        and lead.qualification.effective_route.intent == "suppress"
    )
    assert wf.provider.extract.call_count == 1


@pytest.mark.parametrize(
    "need",
    [
        "I need something",
        "We want something.",
        "I would like some help",
        "I need more information",
    ],
)
def test_p2_vague(need):
    result = score(facts(requirement=need))
    assert result.dimensions["requirement"].points == 5
    assert result.dimensions["fit"].points == 0


@pytest.mark.parametrize(
    "text",
    [
        "I am not willing to discuss budget",
        "We do not decide together",
        "I won't discuss the budget",
        "We don't decide together",
        "I am not an influencer",
        "No shared authority",
        "Budget is not flexible",
        "We cannot afford to discuss our budget",
    ],
)
def test_p3_negation(text):
    result = score(facts(), context=text)
    assert result.dimensions["authority"].points == 0
    assert result.dimensions["budget"].points == 0


def test_p3_positive_control():
    result = score(
        facts(requirement="I need a website with checkout"),
        context="No rush. We decide together and are willing to discuss budget.",
    )
    assert [
        result.dimensions[k].points for k in ("requirement", "authority", "budget")
    ] == [25, 10, 10]


def test_p3_evidence_cannot_drop_negation(repo):
    cmd = inbound("I am not willing to discuss budget. We do not decide together.")
    wf = workflow(
        repo, answer("discuss budget", evidence=["discuss budget", "decide together"])
    )
    decision = wf.get(wf.apply(cmd).lead_id).qualification.workflow
    assert decision.score.total == 5


def test_p3_no_purchase_holds_hot(repo):
    cmd = inbound("Not buying. " + HOT)
    wf = workflow(repo, answer(HOT, **READY))
    lead = wf.get(wf.apply(cmd).lead_id)
    assert lead.classification == "Hot" and lead.score == 75
    assert lead.status == Status.REVIEW and lead.qualification.effective_route.review
    assert "no_purchase_intent" in lead.qualification.workflow.confidence.conflicts


@pytest.mark.parametrize(
    "text,points",
    [
        ("My budget is USD 500.", 5),
        ("My budget is USD 500. At least 10 pages.", 5),
        ("USD 500. Delivery in 20 days from now.", 5),
        ("Minimum budget of USD 500", 15),
        ("500 USD or more", 15),
        ("USD 500–800", 15),
        ("Correction: USD 500.", 5),
        ("At least USD 500", 15),
        ("USD 500 or more", 15),
        ("USD 500+", 15),
        ("Starting from USD 500", 15),
    ],
)
def test_p4_single_amount_vs_lower_bound(text, points):
    assert (
        score(facts(budget_min=500, currency="USD"), context=text)
        .dimensions["budget"]
        .points
        == points
    )


def test_p4_same_budget_across_channels(repo):
    msg = "Budget USD 500."
    wf = workflow(
        repo,
        answer(msg, budget_min=500, currency="USD"),
        answer("website", requirement="website"),
    )
    ig = wf.apply(inbound(msg)).lead_id
    web = wf.apply(
        website(f"{uuid4()}@example.org", "website", budget=500, currency="USD")
    ).lead_id
    for key in (ig, web):
        assert wf.get(key).qualification.workflow.score.dimensions["budget"].points == 5


def test_p4_correction_supersedes_previous_bounds(repo):
    text = "At least INR 80000"
    cmd = inbound(text)
    reply = "Correction: USD 500."
    wf = workflow(
        repo,
        answer(text, budget_min=80000, currency="INR"),
        answer(reply, budget_min=500, currency="USD"),
    )
    key = wf.apply(cmd).lead_id
    wf.apply(follow(cmd, key, reply))
    assert wf.get(key).qualification.workflow.score.dimensions["budget"].points == 5


def test_p5_reverse_order_preserves_newer_fields(repo):
    email = f"{uuid4()}@example.org"
    text = "I need a website with checkout. I am the decision maker."
    wf = workflow(
        repo,
        answer(text, requirement="website with checkout", decision_maker=True),
        answer("shoe repair", requirement="shoe repair"),
        answer(text, requirement="website with checkout", decision_maker=True),
    )
    first = website(
        email, text, budget=80000, currency="INR", timeline="20 days", company="New"
    )
    older = website(
        email,
        "shoe repair",
        11,
        budget=1000,
        currency="USD",
        timeline="150 days",
        company="Old",
        location="Goa",
    )
    key = wf.apply(first).lead_id
    assert wf.apply(older).lead_id == key and wf.apply(older).replay
    lead = wf.get(key)
    assert (lead.budget, lead.currency, lead.timeline, lead.company, lead.location) == (
        80000,
        "INR",
        "20 days",
        "New",
        "Goa",
    )
    assert (
        lead.score == 100
        and lead.qualification.facts.requirement == "website with checkout"
    )
    assert wf.history(key)[1].event.supplied.budget == 1000
    wf.apply(website(email, text, 13, budget=1000, currency="INR"))
    assert wf.get(key).budget == 1000 and wf.get(key).score == 80


def test_p5_late_extraction_preserves_later_reply(repo):
    first = inbound("website in 20 days")
    wf = workflow(
        repo,
        answer("website in 20 days", requirement="website", timeline="20 days"),
        answer("90 days", timeline="90 days"),
        answer("10 days", timeline="10 days"),
    )
    key = wf.apply(first).lead_id
    newer = follow(first, key, "90 days")
    older = follow(first, key, "10 days")
    older.capture.timestamp = older.capture.timestamp.replace(day=14)
    wf.apply(newer)
    wf.apply(older)
    assert wf.get(key).qualification.facts.timeline == "90 days"


def test_lower_bound_survives_numeric_reply(repo):
    cmd = inbound("At least USD 500")
    wf = workflow(
        repo,
        answer("USD 500", budget_min=500, currency="USD"),
        answer("20 days", timeline="20 days"),
    )
    key = wf.apply(cmd).lead_id
    wf.apply(follow(cmd, key, "20 days"))
    assert wf.get(key).qualification.workflow.score.dimensions["budget"].points == 15


def test_late_form_does_not_override_newer_extraction(repo):
    email = f"{uuid4()}@example.org"
    wf = workflow(repo, answer(HOT, **READY), answer("website", requirement="website"))
    key = wf.apply(website(email, HOT)).lead_id
    wf.apply(
        website(email, "website", 11, budget=1000, currency="USD", timeline="90 days")
    )
    q = wf.get(key).qualification
    assert (q.facts.budget_min, q.facts.currency, q.facts.timeline) == (
        80000,
        "INR",
        "20 days",
    )
    assert q.workflow.score.total == 100


def test_p1_standalone_preflight(repo):
    from app.qualification import preflight

    cmd = inbound("Please remove me from your mailing list.")
    lead = repo.get(repo.apply(inbound("hello")).lead_id)
    assert "opt_out" in preflight(cmd.capture, lead)


def test_p3_later_denial_overrides_earlier_offer():
    item = score(
        facts(),
        context="We decide together. We do not decide together anymore. I would discuss budget. I won't discuss budget.",
    )
    assert item.total == 0


def test_p3_negation_omitted_from_approval_quote(repo):
    msg = "I am not the decision maker."
    wf = workflow(repo, answer("decision maker", decision_maker=True))
    lead = wf.get(wf.apply(inbound(msg)).lead_id)
    assert lead.qualification.workflow.score.dimensions["authority"].points == 0
    assert lead.status == Status.REVIEW
