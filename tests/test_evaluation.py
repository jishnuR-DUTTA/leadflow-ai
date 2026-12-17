import json
from collections import Counter
from copy import deepcopy

import pytest

from evaluation.dataset import COUNTS, DEFAULT, FROZEN, Dataset, load
from evaluation.engine import execute, local_pg, payload
from evaluation.metrics import classification, cost, grade_case, matches, stats
from evaluation.run import PRICE, main, parser, prepare
from tests.sqlite_repo import SQLiteRepository


def test_dataset(tmp_path):
    d, h = load()
    assert h == FROZEN and Counter(c.category for c in d.cases) == COUNTS
    assert sum(bool(c.grade) for c in d.cases) == 31
    for key in ["grade", "rationale", "events", "category"]:
        data = d.model_dump()
        del data["cases"][0][key]
        with pytest.raises(ValueError):
            Dataset.model_validate(data)
    p = tmp_path / "data.json"
    p.write_bytes(DEFAULT.read_bytes() + b" ")
    p.with_suffix(".sha256").write_text(h)
    with pytest.raises(ValueError):
        load(p)


def test_denominators():
    c = classification(
        [
            ("Hot", "Hot"),
            ("Hot", None),
            ("Warm", "Hot"),
            ("Cold", "Cold"),
            (None, "Hot"),
        ]
    )
    assert c["matrix"] == [[1, 0, 0, 1], [1, 0, 0, 0], [0, 0, 1, 0]]
    assert c["accuracy"] == 0.5 and c["coverage"] == 0.75 and c["missing"] == 1
    assert c["per_class"]["Hot"] == {
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
        "support": 2,
    }
    assert c["macro"]["recall"] == 0.5 and c["weighted"]["recall"] == 0.5
    assert classification([(None, "Warm")])["accuracy"] is None


def test_normalization():
    assert matches(
        "requirement",
        "website with checkout",
        "an online store",
        ["website", "online store"],
    )
    assert not matches("requirement", "website", "app", ["website"])
    assert matches("timeline", "2 weeks", "14 days")
    assert matches("currency", "inr", "INR") and matches(
        "phone", "+1 202 555 0148", "+12025550148"
    )
    assert matches("email", "Demo@example.org", "demo@EXAMPLE.org")
    assert not matches("budget_min", None, 0)


def test_measurements():
    assert stats([1, 2, 4, 9]) == {
        "n": 4,
        "mean": 4,
        "median": 3,
        "p95": 9,
        "maximum": 9,
    }
    assert stats([]) is None and cost(None, PRICE) is None
    assert cost(
        {
            "prompt_token_count": 100,
            "candidates_token_count": 30,
            "total_token_count": 150,
        },
        PRICE,
    ) == pytest.approx(0.000155)
    assert cost({"total_token_count": 50}, PRICE) is None


def test_isolation(monkeypatch):
    monkeypatch.delenv("LEADFLOW_EVAL_PASSWORD", raising=False)
    monkeypatch.setenv("LEADFLOW_DATABASE_URL", "unused")
    with pytest.raises(ValueError):
        local_pg()
    with pytest.raises(ValueError):
        prepare(parser().parse_args(["--mode", "live"]))
    e = load()[0].cases[0].events[0]
    a, b = payload(e, "abc"), payload(e, "def")
    assert a["email"] != b["email"] and a["message"] == b["message"] and e.payload != a


@pytest.mark.parametrize(
    "identifier", ["S01", "S08", "D01", "D03", "D04", "D05", "A06"]
)
def test_real_pipeline_with_fixture_provider(identifier):
    c = next(c for c in load()[0].cases if c.id == identifier)
    db = SQLiteRepository()
    try:
        cfg, _ = prepare(parser().parse_args([]))
        result = execute(c, "v1", cfg, db)
        assert not grade_case(c, result)["issues"]
        bad = deepcopy(result)
        bad["steps"][-1]["delivered"] += ["invite"] * 4
        bad["steps"][-1]["route"] = (
            "suppress" if identifier not in ("S08", "D05") else "consultation"
        )
        r = grade_case(c, bad)
        assert (
            r["critical"]
            and not r["checks"]["joint"][-1]
            and not r["checks"]["action"][-1]
        )
        if identifier == "D04":
            bad["steps"][-1]["bookings"] = 2
            assert not grade_case(c, bad)["checks"]["unchanged_bookings"][0]
    finally:
        db.db.close()


def test_benchmark_dashboard(tmp_path):
    from streamlit.testing.v1 import AppTest

    from dashboard.views.benchmarks import verified
    from evaluation.rebuild import rebuild

    folder = main(parser().parse_args(["--output", str(tmp_path), "--case", "H01"]))
    rebuild(folder)
    blob, rows = verified(folder)
    assert len(rows) == 2 and blob["manifest"]["status"] == "partial"
    script = f"from dashboard.views.benchmarks import panel\nfrom pathlib import Path\npanel(Path({str(tmp_path)!r}))"
    app = AppTest.from_string(script, default_timeout=20).run()
    assert not app.exception and not app.error and app.metric[0].value == "1 / 50"
    app.radio[0].set_value("v2").run()
    assert not app.exception and not app.error
    blob["manifest"]["config"]["dataset_sha256"] = "invalid"
    (folder / "summary.json").write_text(json.dumps(blob))
    with pytest.raises(ValueError):
        verified(folder)
    app.run()
    assert app.error and not app.metric


def test_resume_and_export(tmp_path, monkeypatch):
    sentinel = "PRIVATE_TEST_VALUE_NEVER_EXPORT_84029"
    monkeypatch.setenv("GEMINI_API_KEY", sentinel)
    args = ["--output", str(tmp_path), "--case", "H01"]
    folder = main(parser().parse_args(args + ["--max-new", "1"]))
    before = (folder / "v1/H01.json").read_bytes()
    assert (
        json.loads((folder / "manifest.json").read_bytes())["stop_reason"]
        == "execution_limit"
    )
    main(parser().parse_args(args + ["--resume", folder.name]))
    assert (folder / "v1/H01.json").read_bytes() == before
    assert json.loads((folder / "summary.json").read_bytes())["manifest"][
        "completed"
    ] == {"v1": 1, "v2": 1}
    assert all(
        sentinel not in p.read_text("utf8") for p in folder.rglob("*") if p.is_file()
    )
    with pytest.raises(ValueError):
        main(parser().parse_args(args + ["--resume", folder.name, "--prompt", "v1"]))
