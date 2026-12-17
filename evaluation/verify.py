"""Independent post-run reconciliation, without reissuing webhooks or model requests."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from dashboard.views.benchmarks import verified
from evaluation.dataset import load
from evaluation.engine import local_pg
from evaluation.metrics import summarize
from evaluation.report import write


def matched(folder):
    """Secondary descriptive comparison. Never replace primary scores with this subset."""
    blob, rows = verified(folder)
    cfg = blob["manifest"]["config"]
    if set(rows) != {"v1", "v2"}:
        raise ValueError("Two variants required")
    indexed = {
        v: {r["actual"]["id"]: r["actual"] for r in records}
        for v, records in rows.items()
    }
    common = []
    for case in load()[0].cases:
        if not any(e.extract for e in case.events):
            continue
        if all(
            case.id in group
            and all(
                not event.extract or step["extraction"]
                for event, step in zip(
                    case.events, group[case.id]["steps"], strict=True
                )
            )
            for group in indexed.values()
        ):
            common.append(case)
    output = {"run_id": cfg["run_id"], "matched_ids": [c.id for c in common]}
    for v, group in indexed.items():
        output[v] = summarize(common, [group[c.id] for c in common], cfg)[0]
    write(folder / "matched_extractions.json", output)
    return output


def database(folder):
    """Use SELECTs only. Check separate leads across the entire local checkpoint history."""
    blob, _ = verified(folder)
    manifest = blob["manifest"]
    if manifest["config"]["mode"] != "live":
        raise ValueError("Live run required")
    cases = {c.id: c for c in load()[0].cases}
    summary = {}
    seen = set()
    with local_pg() as connection:
        sql = connection.execute
        checkpoints = sql(
            "select run_id,variant,case_id,result from evaluation.checkpoints"
        ).fetchall()
        for item in checkpoints:
            run, v, k, r = [item[x] for x in ("run_id", "variant", "case_id", "result")]
            prefix = "e" + sha256((run + v + k).encode()).hexdigest()[:18] + "-"
            events = sql(
                "select lead_id,event_id from webhook_events where left(event_id,%s)=%s",
                (len(prefix), prefix),
            ).fetchall()
            leads = {x["lead_id"] for x in events}
            if len(leads) != 1 or None in leads or seen & leads:
                raise ValueError("Identity isolation failed")
            seen.update(leads)
            if run != folder.name:
                continue
            if v not in ("v1", "v2") or k not in cases:
                raise ValueError("Unexpected checkpoint")
            if len(events) != sum(not e.replay for e in cases[k].events):
                raise ValueError("Unexpected event count")
            if r != json.loads((folder / v / (k + ".json")).read_bytes()):
                raise ValueError("Checkpoint mismatch")
            last = r["steps"][-1]
            lead = next(iter(leads))
            counts = sql(
                """select count(*) jobs,count(*) filter(where state='sent' and delivery_id is not null) sent,
                count(*) filter(where state='pending') pending from outbound_actions where lead_id=%s""",
                (lead,),
            ).fetchone()
            bookings = sql(
                "select count(*) n from meetings where lead_id=%s and state='booked' and provider='leadflow_demo'",
                (lead,),
            ).fetchone()["n"]
            if (counts["jobs"], counts["sent"], counts["pending"], bookings) != (
                last["action_count"],
                len(last["delivered"]),
                len(last["pending"]),
                last["bookings"],
            ):
                raise ValueError("Stored actions or bookings disagree")
            out = summary.setdefault(
                v,
                {
                    "cases": 0,
                    "distinct_inbound": 0,
                    "delivered": 0,
                    "pending": 0,
                    "booked": 0,
                },
            )
            out["cases"] += 1
            out["distinct_inbound"] += len(events)
            out["delivered"] += counts["sent"]
            out["pending"] += counts["pending"]
            out["booked"] += bookings
    if any(
        summary.get(v, {}).get("cases", 0) != n
        for v, n in manifest["completed"].items()
    ):
        raise ValueError("Incomplete checkpoint coverage")
    write(
        folder / "isolation.json",
        {
            "run": folder.name,
            "verified": summary,
            "shared_leads": 0,
            "checkpoint_mismatches": 0,
        },
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--database", action="store_true")
    args = parser.parse_args()
    print("Matched extraction cases", len(matched(args.folder)["matched_ids"]))
    if args.database:
        print(database(args.folder))
