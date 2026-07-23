#!/usr/bin/env python3
"""Maintain a local JSON ledger for the postgraduate strategy skill."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def load(path: Path):
    if not path.exists():
        return {"schema_version": "1.0", "events": []}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("events", []), list):
        raise ValueError("ledger must be a JSON object with an events array")
    data.setdefault("schema_version", "1.0")
    data.setdefault("events", [])
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ledger", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("add")
    add.add_argument("kind", choices=["school", "practice", "memory", "mock", "review", "plan"])
    add.add_argument("payload", help="JSON object")
    sub.add_parser("summary")
    args = parser.parse_args()
    data = load(args.ledger)
    if args.command == "add":
        payload = json.loads(args.payload)
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        data["events"].append({"kind": args.kind, "at": datetime.now(timezone.utc).isoformat(), "payload": payload})
        args.ledger.parent.mkdir(parents=True, exist_ok=True)
        with args.ledger.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        print(json.dumps({"saved": True, "events": len(data["events"])}, ensure_ascii=False))
    else:
        counts = {}
        for event in data["events"]:
            counts[event.get("kind", "unknown")] = counts.get(event.get("kind", "unknown"), 0) + 1
        print(json.dumps({"events": len(data["events"]), "by_kind": counts}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
