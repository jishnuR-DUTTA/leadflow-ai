"""Recalculate a selected run offline without touching PostgreSQL or Gemini."""

import argparse
import json
from pathlib import Path

from evaluation.dataset import DEFAULT, load
from evaluation.report import render


def rebuild(folder, dataset=DEFAULT):
    data, digest = load(dataset)
    cfg = json.loads((folder / "config.json").read_bytes())
    if cfg["dataset_sha256"] != digest or cfg["run_id"] != folder.name:
        raise ValueError("Dataset or run mismatch")
    lookup = {c.id: c for c in data.cases}
    cases = [lookup[k] for k in cfg["selection"]]
    done = {}
    for variant in cfg["variants"]:
        if variant not in {"v1", "v2"}:
            raise ValueError("Unknown variant")
        done[variant] = []
        for c in cases:
            file = folder / variant / (c.id + ".json")
            if not file.exists():
                break
            result = json.loads(file.read_bytes())
            if result["variant"] != variant or result["id"] != c.id:
                raise ValueError("Mixed cases")
            done[variant].append(result)
    old = folder / "manifest.json"
    reason = (
        json.loads(old.read_bytes())["stop_reason"] if old.exists() else "interrupted"
    )
    render(folder, cfg, cases, done, reason)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--dataset", type=Path, default=DEFAULT)
    args = parser.parse_args()
    rebuild(args.folder, args.dataset)
