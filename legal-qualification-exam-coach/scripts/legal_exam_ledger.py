#!/usr/bin/env python3
"""Maintain a local JSON ledger for legal-exam errors and spaced reviews."""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

INTERVALS = (0, 1, 3, 7, 14)


def load(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("ledger must be an object containing an items list")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def add(args: argparse.Namespace) -> None:
    data = load(args.file)
    today = date.fromisoformat(args.on)
    item = {
        "id": args.id,
        "subject": args.subject,
        "issue": args.issue,
        "first_divergence": args.first_divergence,
        "root_cause": args.root_cause,
        "source_status": args.source_status,
        "level": "L0",
        "interval_index": 0,
        "next_review": today.isoformat(),
        "history": [],
    }
    if any(x.get("id") == args.id for x in data["items"]):
        raise ValueError(f"duplicate id: {args.id}")
    data["items"].append(item)
    save(args.file, data)


def review(args: argparse.Namespace) -> None:
    data = load(args.file)
    item = next((x for x in data["items"] if x.get("id") == args.id), None)
    if item is None:
        raise ValueError(f"unknown id: {args.id}")
    today = date.fromisoformat(args.on)
    independent = args.result == "independent"
    if args.result == "wrong":
        index = 1
        level = "L1"
    elif args.result == "prompted":
        index = max(1, int(item.get("interval_index", 0)))
        level = "L2"
    else:
        index = min(int(item.get("interval_index", 0)) + 1, len(INTERVALS) - 1)
        previous_independent = bool(item.get("history")) and item["history"][-1]["result"] == "independent"
        level = "L4" if previous_independent else "L3"
    item["interval_index"] = index
    item["level"] = level
    item["next_review"] = (today + timedelta(days=INTERVALS[index])).isoformat()
    item.setdefault("history", []).append({"date": today.isoformat(), "result": args.result})
    save(args.file, data)


def due(args: argparse.Namespace) -> None:
    data = load(args.file)
    cutoff = date.fromisoformat(args.on)
    rows = [x for x in data["items"] if date.fromisoformat(x["next_review"]) <= cutoff]
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser()
    p.add_argument("--file", type=Path, required=True)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("add")
    a.add_argument("--id", required=True)
    a.add_argument("--subject", required=True)
    a.add_argument("--issue", required=True)
    a.add_argument("--first-divergence", required=True)
    a.add_argument("--root-cause", required=True)
    a.add_argument("--source-status", choices=("V0", "V1", "V2", "V3"), default="V1")
    a.add_argument("--on", default=date.today().isoformat())
    a.set_defaults(func=add)
    r = sub.add_parser("review")
    r.add_argument("--id", required=True)
    r.add_argument("--result", choices=("wrong", "prompted", "independent"), required=True)
    r.add_argument("--on", default=date.today().isoformat())
    r.set_defaults(func=review)
    d = sub.add_parser("due")
    d.add_argument("--on", default=date.today().isoformat())
    d.set_defaults(func=due)
    return p


if __name__ == "__main__":
    ns = parser().parse_args()
    ns.func(ns)
