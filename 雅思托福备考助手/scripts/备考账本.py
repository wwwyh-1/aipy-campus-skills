#!/usr/bin/env python3
import argparse
import json
from collections import defaultdict
from datetime import date
from pathlib import Path


def load(path):
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"找不到档案：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def init(args):
    data = {
        "schema": 1,
        "exam": args.exam,
        "target": args.target,
        "created": date.today().isoformat(),
        "records": [],
    }
    save(args.file, data)
    print(f"已初始化：{args.file}")


def add(args):
    data = load(args.file)
    data["records"].append({
        "date": args.date or date.today().isoformat(),
        "module": args.module,
        "micro_skill": args.micro_skill,
        "mastery": args.score,
        "minutes": args.minutes,
        "hints": args.hints,
        "pressure": args.pressure,
        "note": args.note,
    })
    save(args.file, data)
    print(f"已记录：{args.module}/{args.micro_skill}")


def report(args):
    data = load(args.file)
    groups = defaultdict(list)
    for row in data["records"]:
        groups[(row["module"], row["micro_skill"])].append(row)
    print(f"考试：{data['exam']}  目标：{data['target']}  样本：{len(data['records'])}")
    if not groups:
        print("暂无训练记录；先完成一次最小诊断。")
        return
    ranked = []
    for key, rows in groups.items():
        recent = rows[-3:]
        avg = sum(r["mastery"] for r in recent) / len(recent)
        hint_rate = sum(1 for r in recent if r["hints"] > 0) / len(recent)
        trend = recent[-1]["mastery"] - recent[0]["mastery"] if len(recent) > 1 else 0
        risk = (100 - avg) + hint_rate * 15 - min(trend, 10)
        ranked.append((risk, key, avg, hint_rate, trend, len(rows)))
    for _, (module, skill), avg, hints, trend, count in sorted(ranked, reverse=True):
        label = "高" if avg < 60 or hints >= .5 else "中" if avg < 80 else "低"
        print(f"- {module}/{skill}：掌握度{avg:.0f}，提示依赖{hints:.0%}，趋势{trend:+.0f}，风险{label}（{count}条）")
    top = sorted(ranked, reverse=True)[0][1]
    print(f"下一步：优先复测 {top[0]}/{top[1]}，先独立作答，再决定是否升级压力。")


def parser():
    p = argparse.ArgumentParser(description="雅思托福备考证据账本")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("初始化")
    a.add_argument("--文件", dest="file", required=True)
    a.add_argument("--考试", dest="exam", required=True)
    a.add_argument("--目标", dest="target", required=True)
    a.set_defaults(func=init)
    a = sub.add_parser("记录")
    a.add_argument("--文件", dest="file", required=True)
    a.add_argument("--模块", dest="module", required=True)
    a.add_argument("--微能力", dest="micro_skill", required=True)
    a.add_argument("--得分", dest="score", type=float, choices=range(101), required=True)
    a.add_argument("--用时", dest="minutes", type=float, default=0)
    a.add_argument("--提示", dest="hints", type=int, default=0)
    a.add_argument("--压力", dest="pressure", choices=["P0", "P1", "P2", "P3"], default="P0")
    a.add_argument("--日期", dest="date")
    a.add_argument("--备注", dest="note", default="")
    a.set_defaults(func=add)
    a = sub.add_parser("报告")
    a.add_argument("--文件", dest="file", required=True)
    a.set_defaults(func=report)
    return p


if __name__ == "__main__":
    args = parser().parse_args()
    args.func(args)
