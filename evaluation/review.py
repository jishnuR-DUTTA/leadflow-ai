"""Render the verified benchmark and its per-case diagnostics to a local HTML file."""

import argparse
from html import escape
from pathlib import Path

from dashboard.views.benchmarks import verified
from evaluation.diagnostics import analyze
from evaluation.report import write


def text(x):
    return escape(str(x if x is not None else "Unavailable"))


def pct(value):
    return f"{value:.1%}" if value is not None else "Unavailable"


def portion(rate):
    return (
        f"{pct(rate['rate'])} · {rate['correct']}/{rate['n']}"
        if rate["n"]
        else "No eligible cases"
    )


def table(headers, records):
    head = "".join(f"<th>{text(h)}</th>" for h in headers)
    rows = "".join(
        "<tr>" + "".join(f"<td>{text(x)}</td>" for x in row) + "</tr>"
        for row in records
    )
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def latency(s):
    return f"{s / 1000:.2f} s"


def summary_table(summaries):
    def values(s):
        c = s["classification"]
        t = s["telemetry"]
        x = s["extraction"]
        a = s["checks"]
        return {
            "Critical cases": len(s["critical"]),
            "Hot recall": pct(c["per_class"]["Hot"]["recall"])
            if c["per_class"]["Hot"]["support"]
            else "Unavailable",
            "Hot predicted or escalated": portion(c["hot_protection"]),
            "Grade accuracy": pct(c["accuracy"]),
            "Missing grades": f"{c['missing']} / {c['applicable']}",
            "Known field accuracy": portion(x["known"]),
            "Missing fields left unknown": portion(x["missing"]),
            "All fields": portion(x["all"]),
            "Unexpected values / populated fields": pct(x["unsupported_rate"]),
            "Routing": portion(a["routing"]),
            "Actions": portion(a["action"]),
            "Duplicate scenarios": portion(a["duplicate_cases"]),
            "Total attempts": t["requests"],
            "Retries / repair attempts": f"{t['retry_requests']} / {t['repairs']}",
            "Usage records": f"{t['usage_samples']} / {t['requests']}",
            "Reported input / output tokens": f"{t['input_tokens']} / {t['output_tokens']}",
            "Reported total tokens": t["total_tokens"],
            "Observed USD equivalent": f"${t['observed_usd']:.6f}"
            if t["observed_usd"] is not None
            else None,
            "Complete paid equivalent": f"${t['estimated_usd']:.6f}"
            if t["estimated_usd"] is not None
            else None,
            "Mean / P95 per case": " / ".join(
                latency(t["latency_ms"]["end_to_end"][k]) for k in ["mean", "p95"]
            ),
        }

    series = [values(s) for s in summaries.values()]
    return table(
        ["Measure", *summaries], [[k, *[r[k] for r in series]] for k in series[0]]
    )


def heatmap(v, c):
    rows = []
    for name, cells in zip(c["labels"], c["matrix"], strict=True):
        p = c["per_class"][name]
        rows.append(
            [
                name,
                *cells,
                pct(p["precision"]),
                pct(p["recall"]),
                pct(p["f1"]),
                p["support"],
            ]
        )
    for k in ["macro", "weighted"]:
        rows.append(
            [
                k.title(),
                *["—"] * 4,
                *[pct(c[k][x]) for x in ("precision", "recall", "f1")],
                c["applicable"],
            ]
        )
    return f"<h3>{text(v.upper())} · actual rows, predicted columns</h3>" + table(
        ["Grade", *c["columns"], "Precision", "Recall", "F1", "n"], rows
    )


def breakdown(rows, diagnostics):
    evidence = []
    for v, items in rows.items():
        by_id = {x["id"]: x for x in diagnostics[v]["representation_checks"]}
        for r in items:
            c = r["expected"]
            ss = r["actual"]["steps"]
            last = ss[-1]
            flags = []
            if r["critical"]:
                flags.append("critical")
            if c["grade"] == "Hot" and last["grade"] != "Hot":
                flags.append("hot")
            if not all(r["checks"]["joint"]):
                flags.append("operation")
            if any(a["error"] for s in ss for a in s["attempts"]):
                flags.append("retry")
            if r["issues"]:
                flags.append("mismatch")
            review = by_id.get(c["id"])
            if review:
                flags.append("format")
            status = (
                "Critical"
                if r["critical"]
                else "Mismatch"
                if r["issues"]
                else "Matched"
            )
            evidence.append(
                f'<details class="case" data-group="{v} {" ".join(flags)}"><summary><b>{v.upper()} / {c["id"]}</b> · {text(c["description"])} <span>{status}</span></summary>'
            )
            evidence.append(f"<p>{text(c['rationale'])}</p>")
            evidence.append(
                table(
                    [
                        "Step",
                        "Expected intent",
                        "Observed",
                        "Grade",
                        "Score",
                        "Confidence",
                        "Delivered so far",
                        "Bookings",
                    ],
                    [
                        [
                            i,
                            ", ".join(x["route"] for x in e["acceptable"]),
                            s["route"],
                            s["grade"] or "—",
                            s["score"] if s["score"] is not None else "—",
                            pct(s["confidence"]),
                            ", ".join(s["delivered"]) or "—",
                            s["bookings"],
                        ]
                        for i, (e, s) in enumerate(zip(c["events"], ss, strict=True), 1)
                    ],
                )
            )
            for n, (e, s) in enumerate(zip(c["events"], ss, strict=True), 1):
                evidence.append(
                    f"<blockquote>{text(e['payload']['message'])}</blockquote>"
                )
                evidence.append(
                    "<p>"
                    + text(s["reason"])
                    + " · "
                    + text(
                        " / ".join(f"{k} {z}" for k, z in s["dimensions"].items())
                        or "No score"
                    )
                    + "</p>"
                )
                if e["extract"] is not None:
                    x = s["extraction"] or {}
                    fields = [
                        [
                            f["field"],
                            e["extract"][f["field"]]
                            if e["extract"][f["field"]] is not None
                            else "Unknown",
                            x.get(f["field"])
                            if x.get(f["field"]) is not None
                            else "Unknown",
                        ]
                        for f in r["fields"]
                        if f["event"] == n and not f["correct"]
                    ]
                    if fields:
                        evidence.append(
                            table(
                                [
                                    "Field mismatch",
                                    "Label",
                                    "Extraction" if x else "No valid response",
                                ],
                                fields,
                            )
                        )
                    if x:
                        evidence.append(
                            "<p>Evidence · " + text(" / ".join(x["evidence"])) + "</p>"
                        )
                if s["attempts"]:
                    evidence.append(
                        "<p>Attempts · "
                        + text(
                            " → ".join(
                                (a["error"] or a["validation"])
                                + " ("
                                + str(a["latency_ms"])
                                + " ms)"
                                for a in s["attempts"]
                            )
                        )
                        + "</p>"
                    )
            if review:
                evidence.append(
                    "<p>Offline representation checks · "
                    + text(
                        review.get("unverified")
                        or ", ".join(
                            x["field"]
                            + (" equivalent" if x["equivalent"] else " different fact")
                            + (
                                " changed outcome"
                                if x["delta"]
                                else " unchanged outcome"
                            )
                            for x in review["replays"]
                        )
                    )
                    + "</p>"
                )
            if r["issues"]:
                evidence.append(
                    "<p>Checks to review · " + text(", ".join(r["issues"])) + "</p>"
                )
            evidence.append("</details>")
    return "".join(evidence)


def build(folder):
    data, rows = verified(folder)
    m = data["manifest"]
    cfg = m["config"]
    if cfg["mode"] != "live" or not rows:
        raise ValueError("Expected live results")
    d = analyze(folder)
    ss = data["variants"]
    body = [
        f"<header><div>LEADFLOW AI &nbsp; / &nbsp; EVALUATION &nbsp; / &nbsp; {text(m['status'].upper())}</div>",
        "<h1>Gemini prompt comparison</h1>",
        f"<p>{text(cfg['model'])} · {text(cfg['model_version'])} · {text(cfg['started_at'][:10])} UTC</p>",
        "<p>"
        + text(
            "   /   ".join(
                f"{k.upper()} · {n} of {cfg['dataset_size']}"
                for k, n in m["completed"].items()
            )
        )
        + "</p></header>",
        '<main><nav><a href="#summary">Results</a><a href="#class">Grades</a><a href="#fields">Fields</a><a href="#operations">Operations</a><a href="#service">Reliability</a><a href="#cases">Inspect cases</a></nav>',
        '<section id="summary"><h2>01 &nbsp; Results</h2>',
        "<p>Read critical outcomes and Hot recall first. A review protects a missed lead but earns no classification credit. The complete cost is unknown if even one attempt lacks usage.</p>",
    ]
    if m["status"] != "complete":
        body.append("<strong>Partial coverage. No final prompt selection.</strong>")
    body.extend(
        [
            summary_table(ss),
            '</section><section id="class"><h2>02 &nbsp; Grade predictions</h2>',
            "<p>Missing predictions reduce recall. Cases without a defensible grade still contribute to operational checks.</p>",
        ]
    )
    for v, s in ss.items():
        body.append(heatmap(v, s["classification"]))
    body.append(
        '</section><section id="fields"><h2>03 &nbsp; Qualification fields</h2>'
    )
    keys = next(iter(ss.values()))["extraction"]["per_field"]
    body.append(
        table(
            ["Field", *ss],
            [
                [k, *[portion(s["extraction"]["per_field"][k]) for s in ss.values()]]
                for k in keys
            ],
        )
    )
    body.append(
        "<h3>One-field replay with recorded responses</h3><p>Separate SQLite checks kept the input message fixed and substituted the canonical field. These checks never change the benchmark labels.</p>"
    )
    body.append(
        table(
            [
                "Prompt",
                "Budget equivalents",
                "Timing equivalents",
                "Equivalent changes affecting decisions",
                "Different facts",
                "Unverified cases",
            ],
            [
                [
                    v,
                    x["equivalent_checked"].get("budget", 0),
                    x["equivalent_checked"].get("timeline", 0),
                    x["equivalent_delta_count"],
                    x["non_equivalent_count"],
                    len(x["unverified"]),
                ]
                for v, x in d.items()
            ],
        )
    )
    body.append(
        '</section><section id="operations"><h2>04 &nbsp; Delivery and safeguards</h2>'
    )
    keys = sorted({k for s in ss.values() for k in s["checks"]})
    body.append(
        table(
            ["Check", *ss],
            [
                [
                    k.replace("_", " ").capitalize(),
                    *[
                        portion(s["checks"][k])
                        if k in s["checks"]
                        else "No eligible cases"
                        for s in ss.values()
                    ],
                ]
                for k in keys
            ],
        )
    )
    body.append(
        '</section><section id="service"><h2>05 &nbsp; Processing and recovery</h2>'
    )
    body.append(
        table(
            ["Prompt", "Stage", "Samples", "Mean", "Median", "P95", "Max"],
            [
                [
                    v,
                    k,
                    z["n"],
                    *[latency(z[f]) for f in ["mean", "median", "p95", "maximum"]],
                ]
                for v, s in ss.items()
                for k, z in s["telemetry"]["latency_ms"].items()
                if z
            ],
        )
    )
    body.append(
        "<p>Scoped worker processing excludes simulated time jumps. Independent CRM duration unavailable. Standard paid-tier equivalents do not establish billing.</p>"
    )
    body.append(
        table(
            ["Prompt", "Case", "Turn", "Attempt", "Issue", "Usage", "Outcome"],
            [
                [
                    v,
                    a["case"],
                    a["step"],
                    a["attempt"],
                    a["error"],
                    "Reported" if a["usage_available"] else "Unknown",
                    f"Recovered on {a['recovered_at_attempt']}"
                    if a["recovered_at_attempt"]
                    else "Unresolved",
                ]
                for v, x in d.items()
                for a in x["incidents"]
            ],
        )
    )
    controls = "".join(
        f'<option value="{k}">{title}</option>'
        for k, title in [
            ("", "All observations"),
            ("hot", "Missed Hot leads"),
            ("critical", "Critical safety"),
            ("operation", "Operational mismatch"),
            ("retry", "Provider incidents"),
            ("format", "Representation checks"),
            ("mismatch", "Any mismatch"),
        ]
    )
    body.append(
        f'</section><section id="cases"><h2>06 &nbsp; Inspect individual cases</h2><div class="filters"><select aria-label="Observation type" id="type">{controls}</select><select aria-label="Prompt" id="prompt"><option value="">Both prompts</option><option value="v1">V1</option><option value="v2">V2</option></select><input aria-label="Search case" id="search" placeholder="Case ID or text"><output id="count"></output></div>'
    )
    body.extend(
        [
            breakdown(rows, d),
            "</section>",
            f"<footer>Run {text(folder.name)} · Dataset {text(cfg['dataset_version'])}<br>SHA-256 {text(cfg['dataset_sha256'])}</footer></main>",
        ]
    )
    template = Path(__file__).with_name("review.html").read_text(encoding="utf8")
    write(folder / "review.html", template.replace("<!--CONTENT-->", "".join(body)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
