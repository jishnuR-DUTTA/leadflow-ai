import pytest

from app.schemas import Facts
from app.scoring import POLICY, Policy, classify, score


def facts(**data):
    return Facts(**(dict.fromkeys(Facts.model_fields) | data))


@pytest.mark.parametrize(
    "n,grade",
    [(0, "Cold"), (39, "Cold"), (40, "Warm"), (74, "Warm"), (75, "Hot"), (100, "Hot")],
)
def test_thresholds(n, grade):
    assert classify(n) == grade


@pytest.mark.parametrize("value", [-1, 101])
def test_invalid_scores(value):
    with pytest.raises(ValueError):
        classify(value)


def test_range_and_repeatability():
    assert score(facts()).total == 0
    item = facts(
        requirement="website with checkout",
        budget_min=50000,
        currency="INR",
        timeline="in 30 days",
        decision_maker=True,
        email="sales@example.org",
    )
    result = score(item)
    assert result == score(item) and result.total == 100
    assert all(s.reason and s.evidence for s in result.dimensions.values())
    assert sum(s.points for s in result.dimensions.values()) == 100
    cfg = Policy.model_validate(
        POLICY.model_dump() | {"minimum": {"INR": 80000}, "version": "other"}
    )
    assert score(item, policy=cfg).total == 90
    assert score(item).version == "services-v1"


@pytest.mark.parametrize(
    "need,clarity,fit",
    [
        (None, 0, 0),
        ("interested", 5, 0),
        ("website", 15, 10),
        ("software", 15, 5),
        ("shoe repair", 15, 0),
        ("mobile app with booking", 25, 10),
    ],
)
def test_service(need, clarity, fit):
    result = score(facts(requirement=need)).dimensions
    assert (result["requirement"].points, result["fit"].points) == (clarity, fit)


@pytest.mark.parametrize(
    "low,high,currency,context,points",
    [
        (None, None, None, "", 0),
        (None, None, None, "discuss budget", 10),
        (50000, None, "INR", "not buying", 0),
        (50000, 60000, "INR", "", 25),
        (10000, 70000, "INR", "", 15),
        (1000, None, "XYZ", "", 15),
        (None, 900, "USD", "", 5),
        (None, 1200, "USD", "", 15),
        (100000, None, None, "", 15),
        (0, 0, "INR", "", 5),
    ],
)
def test_budget(low, high, currency, context, points):
    assert (
        score(
            facts(budget_min=low, budget_max=high, currency=currency), context=context
        )
        .dimensions["budget"]
        .points
        == points
    )


@pytest.mark.parametrize(
    "timing,points",
    [
        (None, 0),
        ("unknown", 0),
        ("2 weeks", 20),
        ("30 days", 20),
        ("31 days", 15),
        ("3 months", 15),
        ("91 days", 5),
        ("1 year", 5),
    ],
)
def test_time(timing, points):
    assert score(facts(timeline=timing)).dimensions["timeline"].points == points


def test_influencer():
    assert (
        score(facts(), context="We decide together").dimensions["authority"].points
        == 10
    )
