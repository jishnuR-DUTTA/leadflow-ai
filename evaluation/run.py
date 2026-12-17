"""python -m evaluation.run --help"""

import argparse
import json
import platform
import re
import time
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from google import genai
from google.genai import types

from app.config import Settings
from app.scoring import POLICY
from evaluation.dataset import COUNTS, DEFAULT, PILOT, ROOT, load
from evaluation.engine import ScopedPG, execute, local_pg
from evaluation.report import render, write
from tests.sqlite_repo import SQLiteRepository

MODEL = "gemini-3.5-flash-lite"
PRICE = {
    "input": 0.30,
    "output": 2.50,
    "date": "2026-12-17",
    "source": "https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite",
}


def model_version(model):
    key = Settings().gemini_api_key
    if not key:
        raise ValueError("Missing Gemini key")
    with genai.Client(
        api_key=key.get_secret_value(),
        vertexai=False,
        http_options=types.HttpOptions(
            timeout=15000, retry_options=types.HttpRetryOptions(attempts=1)
        ),
    ) as client:
        info = client.models.get(model=model)
        if info.name != "models/" + model or "generateContent" not in (
            info.supported_actions or []
        ):
            raise ValueError("Unsupported model")
        return info.version


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode", choices=["mock", "live"], default="mock")
    p.add_argument("--prompt", choices=["both", "v1", "v2"], default="both")
    p.add_argument("--model")
    p.add_argument("--dataset", type=Path, default=DEFAULT)
    p.add_argument("--output", type=Path, default=ROOT / "runs")
    f = p.add_mutually_exclusive_group()
    f.add_argument("--pilot", action="store_true")
    f.add_argument("--case")
    f.add_argument("--category", choices=COUNTS)
    p.add_argument("--limit", type=int, default=50, help="maximum cases per variant")
    p.add_argument(
        "--max-new",
        type=int,
        default=100,
        help="checkpoint and pause after this many new case/variant pairs",
    )
    p.add_argument("--delay", type=float, default=4)
    p.add_argument("--retries", type=int, choices=range(3), default=2)
    p.add_argument("--timeout", type=int, choices=range(1, 121), default=25)
    p.add_argument("--resume", help="existing run ID, repeat original settings")
    p.add_argument(
        "--approved-full-live",
        action="store_true",
        help="only after the operator approves live expansion",
    )
    p.add_argument(
        "--pricing",
        type=Path,
        help="verified JSON with model, input, output, source, date",
    )
    return p


def digest(path):
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def prepare(args):
    data, checksum = load(args.dataset)
    cases = [
        c
        for c in data.cases
        if (not args.pilot or c.id in PILOT)
        and (not args.case or c.id == args.case)
        and (not args.category or c.category == args.category)
    ][: args.limit]
    if not cases or args.limit < 1 or args.max_new < 1 or not 0 <= args.delay <= 600:
        raise ValueError("Invalid selection")
    live = args.mode == "live"
    if (
        live
        and not args.approved_full_live
        and (not args.pilot or checksum != load()[1])
    ):
        raise ValueError("Live expansion requires explicit operator approval")
    if live and args.delay < 1:
        raise ValueError("Live pacing must be at least one second")
    prompts = ["v1", "v2"] if args.prompt == "both" else [args.prompt]
    model = (args.model or Settings().gemini_model) if live else "gemini-mock"
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]{1,80}", model):
        raise ValueError("Invalid model")
    price = PRICE if model == MODEL else None
    if args.pricing and live:
        custom = json.loads(args.pricing.read_text())
        if (
            custom.pop("model") != model
            or custom.keys() != PRICE.keys()
            or min(custom["input"], custom["output"]) < 0
            or not re.fullmatch(
                r"https://(?:ai\.google\.dev|aistudio\.google\.com)/[\w./#-]+",
                custom["source"],
            )
        ):
            raise ValueError("Pricing requires matching official citation")
        datetime.fromisoformat(custom["date"])
        price = custom
    if live:
        with local_pg() as db:
            pg_version = db.info.server_version
    else:
        pg_version = None
    run_id = args.resume or uuid4().hex
    if not re.fullmatch("[0-9a-f]{32}", run_id):
        raise ValueError("Invalid run ID")
    config = {
        "run_id": run_id,
        "mode": args.mode,
        "dataset_sha256": checksum,
        "dataset_version": data.version,
        "dataset_size": len(data.cases),
        "selection": [c.id for c in cases],
        "pilot": args.pilot,
        "variants": prompts,
        "model": model,
        "model_version": model_version(model) if live else "fixture-parser",
        "prompt_sha256": {
            v: digest(ROOT.parent / "prompts" / f"{v}.txt") for v in prompts
        },
        "schema_sha256": digest(ROOT.parent / "prompts/qualification.schema.json"),
        "rubric": POLICY.version,
        "revision": POLICY.revision,
        "policy_sha256": digest(ROOT.parent / "app/scoring_v1.json"),
        "retries": args.retries,
        "timeout": args.timeout,
        "delay": args.delay,
        "pricing": price,
        "python": platform.python_version(),
        "environment": "local PostgreSQL" if live else "in-memory SQLite",
        "postgres": pg_version,
        "settings": "SDK defaults, JSON schema, max output 2048, single SDK attempt, one validation repair",
        "evaluation_version": "1.0",
    }
    return config, cases


def process(case, v, cfg, folder):
    path = folder / v / (case.id + ".json")
    if cfg["mode"] == "mock":
        if path.exists():
            return json.loads(path.read_text("utf8"))
        db = SQLiteRepository()
        try:
            r = execute(case, v, cfg, db)
        finally:
            db.db.close()
    else:
        token = (cfg["run_id"], v, case.id)
        fingerprint = sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()
        with local_pg() as conn:
            conn.execute(
                "select pg_advisory_xact_lock(hashtextextended(%s,0))",
                ("/".join(token),),
            )
            row = conn.execute(
                "select fingerprint,result from evaluation.checkpoints where run_id=%s and variant=%s and case_id=%s",
                token,
            ).fetchone()
            if row:
                if row["fingerprint"] != fingerprint:
                    raise ValueError("Incompatible checkpoint")
                r = row["result"]
            else:
                if path.exists():
                    raise ValueError("Database checkpoint missing")
                r = execute(case, v, cfg, ScopedPG(conn))
                conn.execute(
                    "insert into evaluation.checkpoints values(%s,%s,%s,%s,%s)",
                    (*token, fingerprint, json.dumps(r)),
                )
    write(path, r)
    return r


def main(args):
    cfg, cases = prepare(args)
    folder = args.output / cfg["run_id"]
    if not args.resume:
        folder.mkdir(parents=True, exist_ok=False)
        cfg["started_at"] = datetime.now(UTC).isoformat()
        write(folder / "config.json", cfg)
    else:
        original = json.loads((folder / "config.json").read_text("utf8"))
        cfg["started_at"] = original["started_at"]
        if cfg != original:
            raise ValueError("Cannot change experiment on resume")
    print("Run", cfg["run_id"], cfg["mode"], cfg["model"], flush=True)
    done = {v: [] for v in cfg["variants"]}
    new = 0
    reason = None
    try:
        for i, c in enumerate(cases):
            for v in cfg["variants"][:: 1 if i % 2 == 0 else -1]:
                path = folder / v / (c.id + ".json")
                fresh = not path.exists()
                if fresh and new >= args.max_new:
                    reason = "execution_limit"
                    return folder
                if fresh and new and args.mode == "live":
                    time.sleep(args.delay)
                result = process(c, v, cfg, folder)
                done[v].append(result)
                new += int(fresh)
                print(v, c.id, len(done[v]), "/", len(cases), flush=True)
                write(
                    folder / "progress.json",
                    {k: [r["id"] for r in group] for k, group in done.items()},
                )
                if fresh:
                    for s in result["steps"]:
                        if s["attempts"] and s["attempts"][-1]["error"] in (
                            "quota",
                            "rate_limit",
                            "authentication",
                            "configuration",
                            "local_limit",
                        ):
                            reason = s["attempts"][-1]["error"]
                            return folder
    except BaseException as exc:
        reason = type(exc).__name__
        raise
    finally:
        render(folder, cfg, cases, done, reason)
    return folder


if __name__ == "__main__":
    try:
        main(parser().parse_args())
    except Exception as exc:  # noqa: BLE001 - suppress SDK details and connection strings
        raise SystemExit(
            "Evaluation stopped safely. Check configuration, approval, local database and selection. "
            + type(exc).__name__
        ) from None
