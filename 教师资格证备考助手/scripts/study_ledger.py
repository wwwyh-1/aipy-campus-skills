#!/usr/bin/env python3
import argparse
import json
from datetime import date
from pathlib import Path


def load(path):
    if not path.exists():
        return {"profile": {}, "records": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="教师资格证备考证据账本")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init")
    init.add_argument("--file", required=True)
    init.add_argument("--level", required=True)
    init.add_argument("--subject", default="待确认")

    record = sub.add_parser("record")
    record.add_argument("--file", required=True)
    record.add_argument("--module", required=True)
    record.add_argument("--skill", required=True)
    record.add_argument("--result", choices=["wrong", "prompted", "independent"], required=True)
    record.add_argument("--minutes", type=int, default=0)
    record.add_argument("--note", default="")

    report = sub.add_parser("report")
    report.add_argument("--file", required=True)

    args = parser.parse_args()
    path = Path(args.file)
    data = load(path)

    if args.command == "init":
        data["profile"] = {"level": args.level, "subject": args.subject, "created": date.today().isoformat()}
        save(path, data)
        print(f"已初始化：{path}")
    elif args.command == "record":
        mastery = {"wrong": "M1", "prompted": "M2", "independent": "M3"}[args.result]
        data["records"].append({
            "date": date.today().isoformat(), "module": args.module, "skill": args.skill,
            "result": args.result, "mastery": mastery, "minutes": args.minutes, "note": args.note
        })
        save(path, data)
        print(f"已记录：{args.module}/{args.skill} → {mastery}")
    else:
        records = data.get("records", [])
        print(json.dumps({
            "profile": data.get("profile", {}),
            "record_count": len(records),
            "latest": records[-5:]
        }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
