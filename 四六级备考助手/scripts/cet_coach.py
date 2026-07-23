#!/usr/bin/env python3
"""Deterministic local state helper for the CET closed-loop coaching skill."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any


INTERVALS = [0, 1, 3, 7, 14]


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "version": 1,
            "profile": {},
            "mastery": {},
            "errors": [],
            "review_queue": [],
        }
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def parse_day(value: str | None) -> date:
    return date.fromisoformat(value) if value else date.today()


def due_day(base: date, stage: int, exam_date: str | None) -> date:
    candidate = base + timedelta(days=INTERVALS[stage])
    if exam_date:
        exam = date.fromisoformat(exam_date)
        latest = exam - timedelta(days=1)
        if candidate > latest:
            candidate = max(base, latest)
    return candidate


def cmd_init(args: argparse.Namespace) -> None:
    state = load_state(args.state)
    state["profile"] = {
        "exam": args.exam,
        "exam_date": args.exam_date,
        "current_score": args.current_score,
        "target_score": args.target_score,
        "daily_minutes": args.daily_minutes,
        "weakest_module": args.weakest_module,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    save_state(args.state, state)
    print(json.dumps(state["profile"], ensure_ascii=False, indent=2))


def dna_code(module: str, question_type: str, mechanism: str, recurrence: int) -> str:
    return f"{module.upper()}-{question_type.upper()}-{mechanism.upper()}-{recurrence:02d}"


def cmd_add_error(args: argparse.Namespace) -> None:
    state = load_state(args.state)
    matching = [
        item
        for item in state["errors"]
        if item["module"] == args.module
        and item["question_type"] == args.question_type
        and item["mechanism"] == args.mechanism
    ]
    recurrence = len(matching) + 1
    risk = "高" if recurrence >= 3 else ("中" if recurrence == 2 else "低")
    today = parse_day(args.day)
    dna = dna_code(args.module, args.question_type, args.mechanism, recurrence)
    record = {
        "dna": dna,
        "module": args.module,
        "question_type": args.question_type,
        "mechanism": args.mechanism,
        "root_cause": args.root_cause,
        "recurrence": recurrence,
        "risk": risk,
        "created_on": today.isoformat(),
    }
    state["errors"].append(record)
    state["review_queue"].append(
        {
            "id": dna,
            "kind": "error",
            "label": args.label or dna,
            "stage": 1,
            "due": due_day(today, 1, state["profile"].get("exam_date")).isoformat(),
            "status": "active",
        }
    )
    save_state(args.state, state)
    print(json.dumps(record, ensure_ascii=False, indent=2))


def cmd_review(args: argparse.Namespace) -> None:
    state = load_state(args.state)
    item = next(
        (row for row in state["review_queue"] if row["id"] == args.id),
        None,
    )
    if item is None:
        raise SystemExit(f"未找到复习项：{args.id}")
    today = parse_day(args.day)
    stage = int(item["stage"])
    if args.result == "correct":
        stage = min(stage + 1, len(INTERVALS) - 1)
        item["status"] = "mastered" if stage == len(INTERVALS) - 1 else "active"
    elif args.result == "hinted":
        item["status"] = "active"
    else:
        stage = 1
        item["status"] = "active"
    item["stage"] = stage
    item["last_result"] = args.result
    item["last_reviewed"] = today.isoformat()
    item["due"] = due_day(
        today, stage, state["profile"].get("exam_date")
    ).isoformat()
    save_state(args.state, state)
    print(json.dumps(item, ensure_ascii=False, indent=2))


def cmd_dashboard(args: argparse.Namespace) -> None:
    state = load_state(args.state)
    today = parse_day(args.day)
    active = [x for x in state["review_queue"] if x["status"] == "active"]
    due = [x for x in active if date.fromisoformat(x["due"]) <= today]
    high_risk = [x for x in state["errors"] if x["risk"] == "高"]
    output = {
        "date": today.isoformat(),
        "profile": state["profile"],
        "due_reviews": sorted(due, key=lambda x: x["due"]),
        "active_review_count": len(active),
        "high_risk_errors": high_risk[-5:],
        "mastery": state["mastery"],
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="CET 闭环教练状态工具")
    parser.add_argument("--state", type=Path, required=True, help="学习状态 JSON 路径")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="建立学习档案")
    init.add_argument("--exam", choices=["CET-4", "CET-6"], required=True)
    init.add_argument("--exam-date", required=True)
    init.add_argument("--current-score", type=int)
    init.add_argument("--target-score", type=int)
    init.add_argument("--daily-minutes", type=int, required=True)
    init.add_argument("--weakest-module")
    init.set_defaults(func=cmd_init)

    error = sub.add_parser("add-error", help="记录错题 DNA")
    error.add_argument("--module", required=True)
    error.add_argument("--question-type", required=True)
    error.add_argument("--mechanism", required=True)
    error.add_argument("--root-cause", required=True)
    error.add_argument("--label")
    error.add_argument("--day")
    error.set_defaults(func=cmd_add_error)

    review = sub.add_parser("review", help="更新复测结果")
    review.add_argument("--id", required=True)
    review.add_argument("--result", choices=["correct", "hinted", "wrong"], required=True)
    review.add_argument("--day")
    review.set_defaults(func=cmd_review)

    dashboard = sub.add_parser("dashboard", help="输出今日学习仪表板")
    dashboard.add_argument("--day")
    dashboard.set_defaults(func=cmd_dashboard)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
