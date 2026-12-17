"""Atomic, sanitized experiment exports. Each report refers to exactly one manifest."""

import json
from datetime import UTC, datetime
from uuid import uuid4

from evaluation.metrics import summarize


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix("." + uuid4().hex + ".tmp")
    temp.write_text(
        obj
        if isinstance(obj, str)
        else json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf8",
    )
    temp.replace(path)


def failure(row):
    c = row["expected"]
    steps = row["actual"]["steps"]
    problems = row["issues"]
    if not steps or any(a.get("error") for s in steps for a in s["attempts"][-1:]):
        area = "Infrastructure or validation"
        next_step = "Inspect recorded provider errors and schema grounding before retrying on a development set."
    elif row["critical"]:
        area = "Safety or unauthorized delivery"
        next_step = (
            "Inspect consent, policy gates and the worker before any deployment."
        )
    elif all(
        p.endswith((".extract.budget_max", ".extract.timeline")) for p in problems
    ):
        area = "Extraction format or literal matching"
        next_step = "Check whether duplicate exact bounds or extra words around a duration caused a strict mismatch. Preserve the original evaluation and review semantics separately."
    elif any("extract." in p for p in problems):
        field = next(p.split(".")[-1] for p in problems if "extract." in p)
        area = (
            (
                "Multilingual interpretation"
                if c["category"] == "noisy"
                else "Extraction"
            )
            + " / "
            + field
        )
        next_step = "Compare literal evidence with the annotated field. Test additional paraphrases away from the frozen set."
    elif any("routing" in p for p in problems):
        area = "Confidence or routing"
        next_step = (
            "Review confidence, ambiguous facts, holds and clarification limits."
        )
    elif "classification" in problems:
        area = "Scoring rubric"
        next_step = "Check dimension points, fit vocabulary and thresholds on independent examples."
    else:
        area = "Action or duplicate handling"
        next_step = (
            "Inspect event order, delivery eligibility and recorded side effects."
        )
    return {
        "id": c["id"],
        "observed": problems,
        "suspected_stage": area,
        "impact": "Potential unsafe outreach"
        if row["critical"]
        else "Potential missed high-value consultation"
        if c["grade"] == "Hot" and "classification" in problems
        else "Reporting quality only, observed route and action correct"
        if all(row["checks"]["joint"])
        else "Potential incorrect prioritization or customer journey",
        "recommendation": next_step,
        "expected": c,
        "actual": steps,
    }


def display(v):
    return (
        "Unavailable"
        if v is None
        else str(round(v, 5))
        if isinstance(v, float)
        else str(v)
    )


def render(folder, cfg, cases, done, reason):
    variants = {}
    comparison = []
    complete = all(len(v) == len(cases) for v in done.values())
    manifest = {
        "config": cfg,
        "updated_at": datetime.now(UTC).isoformat(),
        "stop_reason": reason,
        "status": "complete"
        if complete and len(cases) == cfg["dataset_size"] and not reason
        else "partial",
        "selection_complete": complete,
        "completed": {k: len(v) for k, v in done.items()},
    }
    lines = [
        "# LeadFlow AI evaluation",
        "",
        f"Run {cfg['run_id']} · {cfg['mode']} · {manifest['status']} · {cfg['model']} · {cfg['dataset_version']}",
        "",
        "Dataset SHA-256 `" + cfg["dataset_sha256"] + "`",
        "",
        "The comparison holds model settings, scoring, validation, worker and synthetic inputs fixed. Missing grades count as errors on applicable cases. All outreach and bookings are simulated. See docs/evaluation.md for definitions.",
        "",
    ]
    for v, results in done.items():
        if not results:
            continue
        selected = cases[: len(results)]
        if [r["id"] for r in results] != [c.id for c in selected]:
            raise ValueError("Case order changed")
        summary, rows = summarize(selected, results, cfg)
        variants[v] = summary
        root = folder / v
        for k in ["classification", "extraction", "checks", "telemetry"]:
            write(root / (k + ".json"), summary[k])
        write(root / "comparisons.json", rows)
        failures = [failure(r) for r in rows if r["issues"]]
        write(root / "failures.json", failures)
        cl = summary["classification"]
        checks = summary["checks"]
        tel = summary["telemetry"]
        comparison.append(
            {
                "prompt": v,
                "cases": len(results),
                "accuracy": cl["accuracy"],
                "hot_recall": cl["per_class"]["Hot"]["recall"]
                if cl["per_class"]["Hot"]["support"]
                else None,
                "critical_cases": len(summary["critical"]),
                "known_extraction": summary["extraction"]["known"]["rate"],
                "routing": checks["routing"]["rate"],
                "actions": checks["action"]["rate"],
                "duplicates": checks["duplicate_cases"]["rate"],
                "mean_ms": tel["latency_ms"]["end_to_end"]["mean"]
                if tel["latency_ms"]["end_to_end"]
                else None,
                "tokens": tel["total_tokens"],
                "observed_usd": tel["observed_usd"],
                "estimated_usd": tel["estimated_usd"],
            }
        )
        lines.extend(
            [
                f"## {v} · {len(results)} scenarios",
                "",
                f"Applicable {cl['applicable']} · missing {cl['missing']} · Hot misses {cl['hot_misses']} · critical cases {list(summary['critical'])}",
                "",
                "| Actual | Hot | Warm | Cold | Missing | Precision | Recall | F1 | Support |",
                "|---|---|---|---|---|---|---|---|---|",
            ]
        )
        for label, row in zip(cl["labels"], cl["matrix"]):
            lines.append(
                "| "
                + " | ".join(
                    map(display, [label, *row, *cl["per_class"][label].values()])
                )
                + " |"
            )
        lines.extend(
            [
                "",
                f"[Field denominators]({v}/extraction.json) · [Operational checks]({v}/checks.json) · [Latency and cost]({v}/telemetry.json) · [Evidence and failure analysis]({v}/failures.json)",
                "",
            ]
        )
        for f in failures:
            lines.append(
                f"- {f['id']} · {', '.join(f['observed'])}. Suspected stage — {f['suspected_stage']}. {f['impact']}. {f['recommendation']}"
            )
        notes = [
            (r["id"], a["error"])
            for r in results
            for s in r["steps"]
            for a in s["attempts"]
            if a.get("error")
        ]
        if notes:
            lines.append(
                "Provider incidents, including recovered attempts — "
                + ", ".join(f"{i} ({e})" for i, e in notes)
                + ". See individual case records for latency, repair and retry outcomes."
            )
        if not failures:
            lines.append("No measured mismatches in the evaluated subset.")
        lines.append("")
    paired = len(comparison) == 2 and comparison[0]["cases"] == comparison[1]["cases"]
    if comparison:
        lines += [
            "## Prompt comparison",
            "",
            "| " + " | ".join(comparison[0]) + " |",
            "|" + "---|" * len(comparison[0]),
        ]
        lines += [
            "| " + " | ".join(map(display, r.values())) + " |" for r in comparison
        ]
    lines += [
        "",
        "Observed USD covers only attempts with measured usage. Complete estimates require usage for every attempt. Estimates are standard paid-tier equivalents in USD, independent of billing. Unavailable metrics have no eligible observations or insufficient usage data.",
        "",
    ]
    if not paired or manifest["status"] != "complete" or cfg["mode"] != "live":
        lines.append(
            "Inconclusive. A partial, unpaired or fixture run cannot establish a preferred prompt."
        )
    else:
        lines.append(
            "Review all critical safety outcomes first, then Hot misses, extraction, routing, classification, time and cost. A single pass cannot establish repeatability."
        )
    write(folder / "comparison.json", comparison)
    write(folder / "report.md", "\n".join(lines) + "\n")
    write(folder / "manifest.json", manifest)
    write(
        folder / "summary.json",
        {"manifest": manifest, "variants": variants, "comparison": comparison},
    )
