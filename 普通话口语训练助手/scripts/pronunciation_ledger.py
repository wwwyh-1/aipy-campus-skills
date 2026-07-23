#!/usr/bin/env python3
"""Maintain a local, evidence-aware Putonghua pronunciation ledger."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path


INTERVALS = (0, 1, 3, 7, 14)


def load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"档案不存在：{path}。请先运行 init。")
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> None:
    if args.file.exists() and not args.force:
        raise SystemExit(f"档案已存在：{args.file}。如需覆盖请加 --force。")
    data = {
        "schema_version": 1,
        "goal": args.goal,
        "target_level": args.target_level,
        "exam_date": args.exam_date,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "nodes": [],
    }
    save(args.file, data)
    print(f"已创建档案：{args.file}")


def cmd_record(args: argparse.Namespace) -> None:
    data = load(args.file)
    same = [
        row for row in data["nodes"]
        if row["category"] == args.category and row["target"] == args.target
    ]
    recurrence = len(same) + 1
    stage = max(0, min(args.stage, len(INTERVALS) - 1))
    day = date.fromisoformat(args.date) if args.date else date.today()
    next_review = day + timedelta(days=INTERVALS[stage])
    node = {
        "id": f"P-{args.category.upper()}-{args.target}-{recurrence:02d}",
        "date": day.isoformat(),
        "category": args.category,
        "target": args.target,
        "performance": args.performance,
        "evidence_level": args.evidence,
        "context": args.context,
        "recurrence": recurrence,
        "impact": args.impact,
        "stage": stage,
        "next_review": next_review.isoformat(),
        "note": args.note,
    }
    data["nodes"].append(node)
    save(args.file, data)
    print(json.dumps(node, ensure_ascii=False, indent=2))


def cmd_report(args: argparse.Namespace) -> None:
    data = load(args.file)
    rows = data.get("nodes", [])
    print(f"目标：{data.get('goal')}  目标等级：{data.get('target_level') or '未设置'}")
    print(f"证据节点：{len(rows)}")
    if not rows:
        print("暂无节点；先完成一次最小诊断。")
        return
    targets = Counter((r["category"], r["target"]) for r in rows)
    evidence = Counter(r["evidence_level"] for r in rows)
    print("证据分布：" + "，".join(f"{key}={value}" for key, value in sorted(evidence.items())))
    print("高频节点：")
    for (category, target), count in targets.most_common(5):
        latest = next(r for r in reversed(rows) if r["category"] == category and r["target"] == target)
        print(
            f"- {category}/{target}：{count}次，压力L{latest['stage']}，"
            f"证据{latest['evidence_level']}，下次复测{latest['next_review']}"
        )
    due = [r for r in rows if r["next_review"] <= args.as_of]
    print(f"到期复测：{len(due)} 个节点")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="普通话声纹错音图谱账本")
    sub = parser.add_subparsers(dest="command", required=True)

    item = sub.add_parser("init")
    item.add_argument("--file", type=Path, required=True)
    item.add_argument("--goal", required=True)
    item.add_argument("--target-level")
    item.add_argument("--exam-date")
    item.add_argument("--force", action="store_true")
    item.set_defaults(func=cmd_init)

    item = sub.add_parser("record")
    item.add_argument("--file", type=Path, required=True)
    item.add_argument("--category", required=True)
    item.add_argument("--target", required=True)
    item.add_argument("--performance", required=True)
    item.add_argument("--evidence", choices=("E0", "E1", "E2", "E3"), required=True)
    item.add_argument("--context", default="")
    item.add_argument("--impact", choices=("低", "中", "高"), default="中")
    item.add_argument("--stage", type=int, choices=range(0, 5), default=0)
    item.add_argument("--date")
    item.add_argument("--note", default="")
    item.set_defaults(func=cmd_record)

    item = sub.add_parser("report")
    item.add_argument("--file", type=Path, required=True)
    item.add_argument("--as-of", default=date.today().isoformat())
    item.set_defaults(func=cmd_report)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
