#!/usr/bin/env python3
"""Maintain a small, local Kaoyan English error ledger."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path


def load(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"档案不存在：{path}。请先运行 init。")
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def cmd_init(args: argparse.Namespace) -> None:
    path = Path(args.file)
    if path.exists() and not args.force:
        raise SystemExit(f"档案已存在：{path}。如需覆盖请加 --force。")
    data = {
        "schema_version": 1,
        "exam_type": args.exam_type,
        "exam_date": args.exam_date,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "records": [],
    }
    save(path, data)
    print(f"已创建档案：{path}")


def cmd_add(args: argparse.Namespace) -> None:
    path = Path(args.file)
    data = load(path)
    record = {
        "date": args.date or date.today().isoformat(),
        "module": args.module,
        "source": args.source,
        "error_tag": args.error_tag,
        "secondary_tags": args.secondary_tag or [],
        "cause": args.cause,
        "fix": args.fix,
        "score": args.score,
        "reviewed": False,
    }
    data.setdefault("records", []).append(record)
    save(path, data)
    print(f"已记录：{args.module} / {args.error_tag} / {args.source}")


def cmd_report(args: argparse.Namespace) -> None:
    data = load(Path(args.file))
    records = data.get("records", [])
    print(f"考试：{data.get('exam_type', '未设置')}  日期：{data.get('exam_date', '未设置')}")
    print(f"记录数：{len(records)}")
    if not records:
        print("暂无错题记录。")
        return
    tags = Counter(item.get("error_tag", "未标注") for item in records)
    modules = defaultdict(list)
    for item in records:
        modules[item.get("module", "未分类")].append(item.get("score"))
    print("\n错因画像：")
    for tag, count in tags.most_common():
        level = "重复模式" if count >= 3 else "观察信号"
        print(f"- {tag}: {count} 次（{level}）")
    print("\n模块表现：")
    for module, scores in sorted(modules.items()):
        numeric = [score for score in scores if score is not None]
        suffix = f"，平均得分 {sum(numeric) / len(numeric):.1%}" if numeric else ""
        print(f"- {module}: {len(scores)} 条{suffix}")
    print("\n优先动作：")
    for tag, count in tags.most_common(3):
        fixes = [r.get("fix") for r in records if r.get("error_tag") == tag and r.get("fix")]
        action = Counter(fixes).most_common(1)[0][0] if fixes else "补充一个可验证的纠偏动作"
        print(f"- {tag}（{count} 次）：{action}")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="考研英语错因账本")
    sub = root.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="创建档案")
    init.add_argument("--file", required=True)
    init.add_argument("--exam-type", choices=["英语一", "英语二"], required=True)
    init.add_argument("--exam-date", required=True)
    init.add_argument("--force", action="store_true")
    init.set_defaults(func=cmd_init)
    add = sub.add_parser("add", help="添加错题记录")
    add.add_argument("--file", required=True)
    add.add_argument("--module", required=True)
    add.add_argument("--source", required=True)
    add.add_argument("--error-tag", required=True)
    add.add_argument("--secondary-tag", action="append")
    add.add_argument("--cause", required=True)
    add.add_argument("--fix", required=True)
    add.add_argument("--score", type=float, choices=[0.0, 1.0])
    add.add_argument("--date")
    add.set_defaults(func=cmd_add)
    report = sub.add_parser("report", help="输出错因画像")
    report.add_argument("--file", required=True)
    report.set_defaults(func=cmd_report)
    return root


if __name__ == "__main__":
    arguments = parser().parse_args()
    arguments.func(arguments)
