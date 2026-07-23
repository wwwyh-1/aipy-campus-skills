#!/usr/bin/env python3
"""Maintain a local, user-authorized accounting-exam error ledger."""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path


REVIEW_DAYS = (0, 1, 3, 7, 14)


def load(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("账簿格式无效：需要包含 items 数组")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def add(args: argparse.Namespace) -> None:
    path = Path(args.file)
    data = load(path)
    start = date.fromisoformat(args.start)
    item = {
        "fingerprint": args.fingerprint,
        "exam": args.exam,
        "subject": args.subject,
        "root_cause": args.root_cause,
        "first_divergence": args.first_divergence,
        "minimal_fix": args.minimal_fix,
        "mastery": "M0",
        "reviews": [
            {"due": (start + timedelta(days=days)).isoformat(), "status": "pending"}
            for days in REVIEW_DAYS
        ],
    }
    existing = next((x for x in data["items"] if x.get("fingerprint") == args.fingerprint), None)
    if existing:
        existing.update(item)
    else:
        data["items"].append(item)
    save(path, data)


def due(args: argparse.Namespace) -> None:
    data = load(Path(args.file))
    rows = []
    for item in data["items"]:
        for review in item.get("reviews", []):
            if review.get("status") == "pending" and review.get("due", "9999-12-31") <= args.on:
                rows.append({"fingerprint": item.get("fingerprint"), "due": review.get("due")})
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="会计考试错因账簿")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("add", help="新增或更新错因")
    a.add_argument("--file", required=True)
    a.add_argument("--fingerprint", required=True)
    a.add_argument("--exam", required=True)
    a.add_argument("--subject", required=True)
    a.add_argument("--root-cause", required=True)
    a.add_argument("--first-divergence", required=True)
    a.add_argument("--minimal-fix", required=True)
    a.add_argument("--start", default=date.today().isoformat())
    a.set_defaults(func=add)
    d = sub.add_parser("due", help="列出到期复测")
    d.add_argument("--file", required=True)
    d.add_argument("--on", default=date.today().isoformat())
    d.set_defaults(func=due)
    return p


if __name__ == "__main__":
    arguments = parser().parse_args()
    arguments.func(arguments)
