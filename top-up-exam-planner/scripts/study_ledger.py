#!/usr/bin/env python3
"""Local JSON study ledger. Run only after the learner authorizes persistence."""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path


def load(path: Path) -> dict:
    if not path.exists():
        return {"profile": {}, "checkins": [], "errors": [], "reviews": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Maintain an authorized 专升本 study ledger")
    parser.add_argument("--file", required=True, help="Ledger JSON path")
    sub = parser.add_subparsers(dest="command", required=True)

    profile = sub.add_parser("profile")
    profile.add_argument("--province", required=True)
    profile.add_argument("--year", required=True)
    profile.add_argument("--subjects", required=True, help="Comma-separated")
    profile.add_argument("--days", type=int, required=True)

    checkin = sub.add_parser("checkin")
    checkin.add_argument("--task", required=True)
    checkin.add_argument("--minutes", type=int, required=True)
    checkin.add_argument("--accuracy", type=float)
    checkin.add_argument("--energy", type=int, choices=range(1, 6))

    error = sub.add_parser("error")
    error.add_argument("--subject", required=True)
    error.add_argument("--topic", required=True)
    error.add_argument("--cause", required=True)
    error.add_argument("--repair", required=True)

    sub.add_parser("due")
    args = parser.parse_args()
    path = Path(args.file).resolve()
    data = load(path)
    today = date.today()

    if args.command == "profile":
        data["profile"] = {"province": args.province, "year": args.year,
                           "subjects": [x.strip() for x in args.subjects.split(",") if x.strip()],
                           "remaining_days": args.days, "updated": today.isoformat()}
    elif args.command == "checkin":
        data["checkins"].append({"date": today.isoformat(), "task": args.task,
                                 "minutes": args.minutes, "accuracy": args.accuracy,
                                 "energy": args.energy})
    elif args.command == "error":
        item_id = f"{args.subject}-{args.topic}-{len(data['errors']) + 1}"
        data["errors"].append({"id": item_id, "date": today.isoformat(), "subject": args.subject,
                               "topic": args.topic, "cause": args.cause, "repair": args.repair})
        for gap in (1, 3, 7, 14):
            data["reviews"].append({"error_id": item_id, "due": (today + timedelta(days=gap)).isoformat(),
                                    "status": "pending"})
    elif args.command == "due":
        due = [x for x in data["reviews"] if x["status"] == "pending" and x["due"] <= today.isoformat()]
        print(json.dumps(due, ensure_ascii=False, indent=2))
        return

    save(path, data)
    print(json.dumps({"ok": True, "file": str(path), "command": args.command}, ensure_ascii=False))


if __name__ == "__main__":
    main()
