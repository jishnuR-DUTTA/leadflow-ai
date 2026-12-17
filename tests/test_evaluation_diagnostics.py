"""Diagnostic comparisons do not relabel observed fields or call Gemini."""

from copy import deepcopy

import pytest
from streamlit.testing.v1 import AppTest

from dashboard.views.benchmarks import verified
from evaluation.dataset import load
from evaluation.diagnostics import audit_case, incidents, variants
from evaluation.engine import execute
from evaluation.metrics import grade_case
from evaluation.run import main, parser, prepare
from tests.sqlite_repo import SQLiteRepository


def test_actual_path_format_invariance():
    cfg, cases = prepare(parser().parse_args(["--pilot"]))
    case = cases[0]
    db = SQLiteRepository()
    try:
        result = execute(case, "v1", cfg, db)
    finally:
        db.db.close()
    x = result["steps"][0]["extraction"]
    x.update(budget_max=x["budget_min"], timeline="Delivery in 20 days.")
    original = deepcopy(result)
    check = audit_case(case, result, cfg)
    assert original == result
    assert len(check["replays"]) == 2
    assert all(r["equivalent"] and not r["delta"] for r in check["replays"])
    assert grade_case(case, result)["issues"] == [
        "1.extract.budget_max",
        "1.extract.timeline",
    ]


def test_distinct_facts_are_not_format_changes():
    e = load()[0].cases[0].events[0]
    x = e.extract.model_dump()
    x.update(budget_max=82000, timeline="200 days")
    assert [equivalent for _, equivalent, _ in variants(e, x)] == [False, False]


def test_retry_evidence():
    a = {
        "error": "timeout",
        "validation": "unavailable",
        "latency_ms": 25000,
        "scheduled_delay_seconds": 1,
        "usage": None,
    }
    success = {"error": None, "validation": "valid"}
    observations = incidents(
        [
            {
                "id": "H01",
                "steps": [
                    {
                        "route": "consultation",
                        "delivered": ["invite"],
                        "attempts": [a, success],
                    },
                    {"route": "human_review", "delivered": [], "attempts": [a, a]},
                ],
            }
        ]
    )
    assert [x["recovered_at_attempt"] for x in observations] == [2, None, None]
    assert all(not x["usage_available"] for x in observations)


def test_reject_untrusted_evidence(tmp_path):
    import json

    folder = main(parser().parse_args(["--output", str(tmp_path), "--case", "W01"]))
    file = folder / "v1/W01.json"
    observed = json.loads(file.read_bytes())
    observed["steps"][0]["extraction"]["evidence"] = ["invented excerpt"]
    file.write_text(json.dumps(observed))
    with pytest.raises(ValueError):
        verified(folder)
    app = AppTest.from_string(
        f"from dashboard.views.benchmarks import panel\nfrom pathlib import Path\npanel(Path({str(tmp_path)!r}))",
        default_timeout=15,
    ).run()
    assert app.error and not app.metric and not app.exception
