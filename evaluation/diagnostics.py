"""Post-run checks. No model calls or changes to the benchmark's labels or scoring."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from app.gemini import Answer
from app.scoring import duration
from evaluation.dataset import load
from evaluation.engine import execute
from evaluation.metrics import grade_case
from evaluation.report import write
from tests.sqlite_repo import SQLiteRepository

OBSERVE = (
    "grade",
    "score",
    "dimensions",
    "confidence",
    "route",
    "review",
    "takeover",
    "opt_out",
    "parked",
    "clarify",
    "delivered",
    "bookings",
    "pending",
    "flags",
    "replay",
    "same_lead",
)


def incidents(results):
    """One record per observed attempt with an error, including later recoveries."""
    records = []
    for result in results:
        for n, step in enumerate(result["steps"], 1):
            attempts = step["attempts"]
            for index, attempt in enumerate(attempts):
                if not attempt.get("error"):
                    continue
                recovered = next(
                    (
                        i + 1
                        for i, x in enumerate(attempts)
                        if i > index and x["validation"] == "valid"
                    ),
                    None,
                )
                records.append(
                    {
                        "case": result["id"],
                        "step": n,
                        "attempt": index + 1,
                        "error": attempt["error"],
                        "ms": attempt["latency_ms"],
                        "delay_seconds": attempt["scheduled_delay_seconds"],
                        "usage_available": bool(attempt["usage"]),
                        "recovered_at_attempt": recovered,
                        "outcome": "recovered" if recovered else "unresolved",
                        "route": step["route"],
                        "delivered": step["delivered"],
                    }
                )
    return records


class Recorded:
    """Replay validated extractions alone. No external I/O or retry simulation."""

    def __init__(self, case, steps):
        self.records = [
            (event.payload["message"], step["extraction"])
            for event, step in zip(case.events, steps, strict=True)
            if step["extraction"] is not None
        ]
        self.used = 0
        self.diverged = False

    def extract(self, instructions, message):
        if self.used >= len(self.records) or self.records[self.used][0] != message:
            self.diverged = True
            raise ValueError("Unexpected provider invocation")
        result = self.records[self.used][1]
        self.used += 1
        return Answer(json.dumps(result))


def replay(case, config, variant, steps):
    db = SQLiteRepository()
    provider = Recorded(case, steps)
    try:
        result = execute(
            case, variant, {**config, "mode": "mock"}, db, provider=provider
        )
        if provider.diverged or provider.used != len(provider.records):
            raise ValueError("Replay path changed")
        return result["steps"]
    finally:
        db.db.close()


def differences(measured, replayed):
    return [
        {"step": n, "field": k, "observed": a[k], "replayed": b[k]}
        for n, (a, b) in enumerate(zip(measured, replayed, strict=True), 1)
        for k in OBSERVE
        if a[k] != b[k]
    ]


def variants(event, x):
    """Distinguish equivalent syntax from a lost fact, qualifier or different duration."""
    if event.extract is None or not x:
        return
    truth = event.extract
    low, high = x["budget_min"], x["budget_max"]
    if (low, high, x["currency"]) != (
        truth.budget_min,
        truth.budget_max,
        truth.currency,
    ):
        repeated = (
            truth.budget_min is not None
            and truth.budget_max is None
            and low == high == truth.budget_min
            and truth.currency == x["currency"]
        )
        yield (
            "budget",
            repeated,
            {
                "budget_min": truth.budget_min,
                "budget_max": truth.budget_max,
                "currency": truth.currency,
            },
        )
    if x["timeline"] != truth.timeline:
        equivalent = duration(truth.timeline) is not None and duration(
            x["timeline"]
        ) == duration(truth.timeline)
        yield "timeline", equivalent, {"timeline": truth.timeline}


def audit_case(case, result, config):
    steps = result["steps"]
    issues = grade_case(case, result)["issues"]
    changes = []
    for n, (event, s) in enumerate(zip(case.events, steps, strict=True)):
        for field, equivalent, patch in variants(event, s["extraction"]):
            changes.append(
                {
                    "step": n + 1,
                    "field": field,
                    "equivalent": equivalent,
                    "original": {k: s["extraction"][k] for k in patch},
                    "canonical": patch,
                }
            )
    if not changes:
        return None
    record = {"id": case.id, "issues": issues, "changes": changes, "replays": []}
    if any(s["attempts"] and not s["extraction"] for s in steps):
        record["unverified"] = "Incomplete extraction"
        return record
    variant = result["variant"]
    base = replay(case, config, variant, steps)
    drift = differences(steps, base)
    if drift:
        record["unverified"] = "Baseline differs"
        record["drift"] = drift
        return record
    for change in changes:
        modified = deepcopy(steps)
        item = modified[change["step"] - 1]["extraction"]
        item.update(change["canonical"])
        # A normalized fragment must remain grounded in the same original message.
        try:
            observed = replay(case, config, variant, modified)
        except ValueError:
            record["unverified"] = "Canonical replay diverged"
            continue
        record["replays"].append(
            {
                "step": change["step"],
                "field": change["field"],
                "equivalent": change["equivalent"],
                "delta": differences(base, observed),
            }
        )
    return record


def analyze(folder):
    data, checksum = load()
    config = json.loads((folder / "config.json").read_bytes())
    if (
        config["dataset_sha256"] != checksum
        or config["run_id"] != folder.name
        or config["mode"] != "live"
    ):
        raise ValueError("Expected matching live data")
    cases = {c.id: c for c in data.cases}
    output = {}
    for v in config["variants"]:
        if v not in ("v1", "v2"):
            raise ValueError("Unexpected variant")
        results = []
        checks = []
        for key in config["selection"]:
            case = cases[key]
            path = folder / v / f"{key}.json"
            if not path.exists():
                break
            result = json.loads(path.read_bytes())
            if result["id"] != key or result["variant"] != v:
                raise ValueError("Mismatched file")
            results.append(result)
            check = audit_case(case, result, config)
            if check:
                checks.append(check)
        events = incidents(results)
        replays = [s for c in checks for s in c["replays"]]
        output[v] = {
            "cases": len(results),
            "errors": dict(Counter(e["error"] for e in events)),
            "recovered": sum(e["outcome"] == "recovered" for e in events),
            "unverified": [c["id"] for c in checks if "unverified" in c],
            "equivalent_checked": dict(
                Counter(s["field"] for s in replays if s["equivalent"])
            ),
            "equivalent_delta_count": sum(
                bool(s["delta"]) for s in replays if s["equivalent"]
            ),
            "non_equivalent_count": sum(not s["equivalent"] for s in replays),
            "incidents": events,
            "representation_checks": checks,
        }
    write(
        folder / "diagnostics.json",
        {"run_id": folder.name, "sha256": checksum, "variants": output},
    )
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    for version, info in analyze(parser.parse_args().folder).items():
        print(
            version,
            {
                k: v
                for k, v in info.items()
                if k not in ("incidents", "representation_checks")
            },
        )
