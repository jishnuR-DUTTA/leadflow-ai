"""Display one immutable run at a time. No CRM access, model calls or writes."""

import json
import math
import re
from pathlib import Path

import streamlit as st

from app.schemas import Qualification
from dashboard.ui import table
from evaluation.dataset import load
from evaluation.metrics import summarize

RUNS = Path(__file__).resolve().parents[2] / "evaluation/runs"


def read(path):
    if path.is_symlink() or not 0 < path.stat().st_size <= 2_000_000:
        raise ValueError()
    return json.loads(path.read_bytes())


def verified(folder):
    if folder.is_symlink() or not re.fullmatch("[0-9a-f]{32}", folder.name):
        raise ValueError()
    data, digest = load()
    blob = read(folder / "summary.json")
    m = blob["manifest"]
    cfg = m["config"]
    if (
        cfg["dataset_sha256"] != digest
        or cfg["dataset_version"] != data.version
        or cfg["dataset_size"] != len(data.cases)
        or cfg["run_id"] != folder.name
        or cfg["mode"] not in ("live", "mock")
        or m["status"] not in ("partial", "complete")
        or not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+", cfg["model"])
        or cfg["variants"] not in (["v1"], ["v2"], ["v1", "v2"])
    ):
        raise ValueError()
    lookup = {c.id: c for c in data.cases}
    selected = cfg["selection"]
    if not selected or len(set(selected)) != len(selected):
        raise ValueError()
    if not set(selected) <= lookup.keys():
        raise ValueError()
    done = m["completed"]
    if set(done) != set(cfg["variants"]) or set(blob["variants"]) != {
        v for v, n in done.items() if n
    }:
        raise ValueError()
    comparisons = {}
    for v, n in done.items():
        if type(n) is not int or not 0 <= n <= len(selected):
            raise ValueError()
        if not n:
            continue
        if (folder / v).is_symlink():
            raise ValueError()
        cases = [lookup[i] for i in selected[:n]]
        results = [read(folder / v / (c.id + ".json")) for c in cases]
        for case, result in zip(cases, results):
            if (
                result["variant"] != v
                or result["id"] != case.id
                or len(result["steps"]) != len(case.events)
            ):
                raise ValueError()
            for e, s in zip(case.events, result["steps"], strict=True):
                if s["extraction"] is not None:
                    Qualification.model_validate(s["extraction"]).grounded(
                        e.payload["message"]
                    )
                if any(
                    not math.isfinite(s[k]) or s[k] < 0
                    for k in ["ingress_ms", "worker_ms"]
                ):
                    raise ValueError()
        summary, rows = summarize(cases, results, cfg)
        if summary != blob["variants"][v]:
            raise ValueError()
        comparisons[v] = rows
    if m["status"] == "complete" and (
        min(done.values()) != len(data.cases) or m["stop_reason"]
    ):
        raise ValueError()
    return blob, comparisons


def pct(x):
    return "Unavailable" if x is None else f"{x:.1%}"


def incident_table(rows):
    failures = []
    for row in rows:
        for turn, step in enumerate(row["actual"]["steps"], 1):
            for n, a in enumerate(step["attempts"], 1):
                if a["error"]:
                    recovered = any(
                        x["validation"] == "valid" for x in step["attempts"][n:]
                    )
                    failures.append(
                        {
                            "Case": row["expected"]["id"],
                            "Step": turn,
                            "Attempt": n,
                            "Issue": a["error"],
                            "Latency ms": a["latency_ms"],
                            "Usage": "Reported" if a["usage"] else "Unavailable",
                            "Outcome": "Recovered" if recovered else "Unresolved",
                        }
                    )
    if failures:
        with st.expander(f"Provider incidents · {len(failures)} attempts"):
            table(failures)


def panel(root=RUNS):
    folders = sorted(
        (
            p.parent
            for p in root.glob("*/summary.json")
            if re.fullmatch("[0-9a-f]{32}", p.parent.name)
        ),
        key=lambda x: (x / "summary.json").stat().st_mtime,
        reverse=True,
    )
    if not folders:
        return False
    folder = st.selectbox("Evaluation run", folders, format_func=lambda p: p.name)
    try:
        data, rows = verified(folder)
        m = data["manifest"]
        cfg = m["config"]
        status = "pilot" if cfg["pilot"] else "benchmark"
        st.info(
            f"{cfg['mode'].upper()} · {status} · {m['status']} · {cfg['model']} · dataset {cfg['dataset_version']} · {cfg['started_at']}"
        )
        if not rows:
            st.warning("No completed observations.")
            return True
        if m["status"] != "complete" or cfg["mode"] == "mock":
            st.caption(
                "Exploratory results only. Mock runs do not measure Gemini. Missing values mean unavailable or inapplicable."
            )
        v = st.radio("Qualification prompt", list(rows), horizontal=True)
        summary = data["variants"][v]
        cls = summary["classification"]
        checks = summary["checks"]
        t = summary["telemetry"]
        x = summary["extraction"]
        cols = st.columns(4)
        cols[0].metric("Cases / dataset", f"{len(rows[v])} / {cfg['dataset_size']}")
        cols[1].metric("Classification accuracy", pct(cls["accuracy"]))
        cols[2].metric(
            "Hot recall",
            pct(cls["per_class"]["Hot"]["recall"])
            if cls["per_class"]["Hot"]["support"]
            else "Unavailable",
        )
        cols[3].metric("Critical cases", len(summary["critical"]))
        st.caption(
            f"Eligible grades {cls['applicable']} · Missing {cls['missing']} · Prediction coverage {pct(cls['coverage'])}"
        )
        if cls["hot_misses"]:
            st.warning("Hot leads missed · " + ", ".join(cls["hot_misses"]))
        if summary["critical"]:
            st.error(
                "Critical outcomes require review · " + ", ".join(summary["critical"])
            )
        st.subheader("Confusion matrix · actual rows, predicted columns")
        table(
            [
                {"Actual": k, **dict(zip(cls["columns"], r, strict=True))}
                for k, r in zip(cls["labels"], cls["matrix"], strict=True)
            ]
        )
        table([{"Grade": name, **row} for name, row in cls["per_class"].items()])
        st.subheader("Extraction and operations")
        table(
            [
                {
                    "Measure": k,
                    "Accuracy": pct(r["rate"]),
                    "Correct": r["correct"],
                    "Eligible": r["n"],
                }
                for k, r in {
                    "Known fields": x["known"],
                    "Unknown fields": x["missing"],
                    **checks,
                }.items()
            ]
        )
        with st.expander("Field-level results"):
            st.json(x)
        st.subheader("Time and usage")
        if cfg["mode"] == "live":
            timing = t["latency_ms"]["end_to_end"]
            metrics = st.columns(4)
            if timing:
                metrics[0].metric("Mean processing", f"{timing['mean'] / 1000:.2f} s")
                metrics[1].metric("P95 processing", f"{timing['p95'] / 1000:.2f} s")
            metrics[2].metric(
                "Usage records / attempts", f"{t['usage_samples']} / {t['requests']}"
            )
            metrics[3].metric("Retries", t["retry_requests"])
            if t["usage_samples"] != t["requests"]:
                st.caption(
                    "Some attempts returned no usage. Observed token totals and costs are partial. The total cost is unknown."
                )
            incident_table(rows[v])
        st.caption(
            "Milliseconds of processing. Scheduled time jumps are excluded. USD estimates use standard pricing and do not establish charges."
        )
        st.json({k: z for k, z in t.items() if k != "cases"})
        st.subheader("Prompt comparison")
        if len(rows) == 2 and len(set(m["completed"].values())) == 1:
            table(
                [
                    {
                        "Prompt": key,
                        "Accuracy": pct(s["classification"]["accuracy"]),
                        "Hot recall": pct(
                            s["classification"]["per_class"]["Hot"]["recall"]
                        )
                        if s["classification"]["per_class"]["Hot"]["support"]
                        else "Unavailable",
                        "Critical": len(s["critical"]),
                        "Known fields": pct(s["extraction"]["known"]["rate"]),
                        "All fields": pct(s["extraction"]["all"]["rate"]),
                        "Routing": pct(s["checks"]["routing"]["rate"]),
                        "Actions": pct(s["checks"]["action"]["rate"]),
                        "Duplicates": pct(s["checks"]["duplicate_cases"]["rate"]),
                        "Mean ms": round(
                            s["telemetry"]["latency_ms"]["end_to_end"]["mean"]
                        ),
                        "Retries": s["telemetry"]["retry_requests"],
                        "Reported tokens": s["telemetry"]["total_tokens"],
                        "Observed USD": s["telemetry"]["observed_usd"],
                        "USD estimate": s["telemetry"]["estimated_usd"],
                    }
                    for key, s in data["variants"].items()
                ]
            )
        else:
            st.caption("Waiting for both variants on identical cases.")
        st.subheader("Failure analysis")
        failed = {r["expected"]["id"]: r for r in rows[v] if r["issues"]}
        if failed:
            key = st.selectbox("Inspect case", list(failed))
            r = failed[key]
            st.text(", ".join(r["issues"]))
            st.text(r["expected"]["rationale"])
            mismatches = []
            for item in r["fields"]:
                if item["correct"]:
                    continue
                n = item["event"] - 1
                field = item["field"]
                observed = r["actual"]["steps"][n]["extraction"]
                mismatches.append(
                    {
                        "Step": n + 1,
                        "Field": field,
                        "Expected": str(r["expected"]["events"][n]["extract"][field]),
                        "Extracted": str(observed.get(field))
                        if observed
                        else "No prediction",
                    }
                )
            if mismatches:
                table(mismatches)
            with st.expander("Scoring and operational evidence"):
                for ix, step in enumerate(r["actual"]["steps"], 1):
                    st.caption(f"Step {ix} · {step['route'] or 'No route recorded'}")
                    st.json(
                        {
                            k: step[k]
                            for k in (
                                "dimensions",
                                "review",
                                "opt_out",
                                "flags",
                                "delivered",
                                "pending",
                                "bookings",
                            )
                        }
                    )
            table(
                [
                    {
                        "Step": i + 1,
                        "Expected": ", ".join(o["route"] for o in e["acceptable"]),
                        "Observed": s["route"],
                        "Score": s["score"],
                        "Confidence": s["confidence"],
                        "Bookings": s["bookings"],
                    }
                    for i, (e, s) in enumerate(
                        zip(r["expected"]["events"], r["actual"]["steps"])
                    )
                ]
            )
        else:
            st.caption("No mismatches observed in the evaluated subset.")
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        IndexError,
        AttributeError,
        ArithmeticError,
    ):
        st.error(
            "Run unavailable. Check the frozen dataset, artifact format and case totals."
        )
    return True
