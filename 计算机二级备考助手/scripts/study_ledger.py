#!/usr/bin/env python3
"""Local JSON ledger for NCRE Level 2 error fingerprints and spaced retests."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path

INTERVALS = (0, 1, 3, 7, 14)


def load(path: Path) -> dict:
    if not path.exists():
        return {"version": 1, "profile": {}, "items": []}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("账本格式无效")
    return data


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def parse_day(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def init_cmd(args: argparse.Namespace) -> None:
    path = Path(args.file)
    data = load(path)
    data["profile"] = {"subject": args.subject, "software_version": args.software_version}
    save(path, data)
    print(f"已初始化：{path}")


def add_cmd(args: argparse.Namespace) -> None:
    path = Path(args.file)
    data = load(path)
    today = parse_day(args.day)
    serial = 1 + sum(item.get("coordinate") == args.coordinate for item in data["items"])
    fingerprint = f"{args.subject}-{args.mechanism}-{serial:02d}"
    item = {
        "fingerprint": fingerprint,
        "subject": args.subject,
        "coordinate": args.coordinate,
        "mechanism": args.mechanism,
        "evidence": args.evidence,
        "mastery": "M1",
        "stage": 1,
        "created": today.isoformat(),
        "due": (today + timedelta(days=INTERVALS[1])).isoformat(),
        "history": [],
    }
    data["items"].append(item)
    save(path, data)
    print(json.dumps(item, ensure_ascii=False, indent=2))


def review_cmd(args: argparse.Namespace) -> None:
    path = Path(args.file)
    data = load(path)
    today = parse_day(args.day)
    item = next((x for x in data["items"] if x["fingerprint"] == args.fingerprint), None)
    if item is None:
        raise ValueError("未找到该错因指纹")
    independent = args.result == "independent"
    if independent:
        item["stage"] = min(int(item.get("stage", 1)) + 1, len(INTERVALS) - 1)
        independent_wins = sum(h["result"] == "independent" for h in item["history"]) + 1
        item["mastery"] = "M4" if independent_wins >= 2 and item["stage"] >= 3 else "M3"
    elif args.result == "hinted":
        item["stage"] = max(1, int(item.get("stage", 1)))
        item["mastery"] = "M2"
    else:
        item["stage"] = 1
        item["mastery"] = "M1"
    item["due"] = (today + timedelta(days=INTERVALS[item["stage"]])).isoformat()
    item["history"].append({"day": today.isoformat(), "result": args.result})
    save(path, data)
    print(json.dumps(item, ensure_ascii=False, indent=2))


def due_cmd(args: argparse.Namespace) -> None:
    data = load(Path(args.file))
    today = parse_day(args.day)
    due = [x for x in data["items"] if date.fromisoformat(x["due"]) <= today]
    print(json.dumps(due, ensure_ascii=False, indent=2))


def report_cmd(args: argparse.Namespace) -> None:
    data = load(Path(args.file))
    counts: dict[str, int] = {}
    for item in data["items"]:
        counts[item["mechanism"]] = counts.get(item["mechanism"], 0) + 1
    report = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total": len(data["items"]),
        "by_mechanism": dict(sorted(counts.items(), key=lambda x: (-x[1], x[0]))),
        "due_count": sum(date.fromisoformat(x["due"]) <= date.today() for x in data["items"]),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="计算机二级错因指纹与复练账本")
    sub = root.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--file", required=True)
    init.add_argument("--subject", required=True)
    init.add_argument("--software-version", default="")
    init.set_defaults(func=init_cmd)

    add = sub.add_parser("add")
    add.add_argument("--file", required=True)
    add.add_argument("--subject", required=True)
    add.add_argument("--coordinate", required=True)
    add.add_argument("--mechanism", required=True)
    add.add_argument("--evidence", default="E1")
    add.add_argument("--day")
    add.set_defaults(func=add_cmd)

    review = sub.add_parser("review")
    review.add_argument("--file", required=True)
    review.add_argument("--fingerprint", required=True)
    review.add_argument("--result", choices=("wrong", "hinted", "independent"), required=True)
    review.add_argument("--day")
    review.set_defaults(func=review_cmd)

    due = sub.add_parser("due")
    due.add_argument("--file", required=True)
    due.add_argument("--day")
    due.set_defaults(func=due_cmd)

    report = sub.add_parser("report")
    report.add_argument("--file", required=True)
    report.set_defaults(func=report_cmd)
    return root


def main() -> None:
    args = parser().parse_args()
    try:
        args.func(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit(f"错误：{exc}") from exc


if __name__ == "__main__":
    main()
