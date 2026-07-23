#!/usr/bin/env python3
"""Deterministic extraction and local interview-ledger helpers."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path


def redact(text: str) -> str:
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已脱敏]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[邮箱已脱敏]", text)
    text = re.sub(r"(?<!\d)\d{17}[0-9Xx](?!\d)", "[身份证号已脱敏]", text)
    return text


def extract_pdf(path: Path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("缺少 pypdf；请安装后重试，或将 PDF 另存为 TXT/DOCX。") from exc
    pages = []
    for index, page in enumerate(PdfReader(str(path)).pages, 1):
        value = page.extract_text() or ""
        if value.strip():
            pages.append(f"[PDF p.{index}]\n{value.strip()}")
    if not pages:
        raise RuntimeError("PDF 没有可提取文本，可能是扫描件；请提供 OCR 版或清晰图片。")
    return "\n\n".join(pages), "page"


def extract_docx(path: Path):
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("缺少 python-docx；请安装后重试，或将文件另存为 TXT/PDF。") from exc
    doc = Document(str(path))
    chunks = []
    for index, para in enumerate(doc.paragraphs, 1):
        if para.text.strip():
            chunks.append(f"[DOCX para.{index}] {para.text.strip()}")
    for t_index, table in enumerate(doc.tables, 1):
        for r_index, row in enumerate(table.rows, 1):
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                chunks.append(f"[DOCX table.{t_index}.row.{r_index}] " + " | ".join(cells))
    if not chunks:
        raise RuntimeError("DOCX 未提取到文本。")
    return "\n".join(chunks), "paragraph"


def strip_rtf(value: str) -> str:
    value = re.sub(r"\\par[d]?", "\n", value)
    value = re.sub(r"\\'[0-9a-fA-F]{2}", " ", value)
    value = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", value)
    return html.unescape(value.replace("{", "").replace("}", ""))


def extract_text(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".doc":
        raise RuntimeError("旧版 .doc 不支持可靠解析；请另存为 .docx 或 PDF。")
    if suffix not in {".txt", ".md", ".markdown", ".rtf"}:
        raise RuntimeError(f"不支持的格式：{suffix}")
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if suffix == ".rtf":
        raw = strip_rtf(raw)
    lines = [f"[TEXT line.{i}] {line}" for i, line in enumerate(raw.splitlines(), 1) if line.strip()]
    return "\n".join(lines), "line"


def cmd_extract(args):
    source = Path(args.input).resolve()
    text, coordinate = extract_text(source)
    payload = {"source": str(source), "format": source.suffix.lower(), "coordinate": coordinate,
               "text": redact(text) if not args.no_redact else text}
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已提取到 {args.output}")


def cmd_profile(args):
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    text = data.get("text", "")
    keywords = re.findall(r"(?:项目|课题|研究|实习|竞赛|论文|系统|模型|算法)[^\n]{0,80}", text)
    claims = [{"claim_id": f"C{i:03d}", "excerpt": value[:160], "evidence_level": "E3",
               "source": data.get("source"), "needs_role_boundary": True} for i, value in enumerate(keywords, 1)]
    profile = {"source_files": [data.get("source")], "evidence_claims": claims,
               "signals": {"claim_count": len(claims)},
               "pending_confirmation": ["目标院校", "报考专业与方向", "本人在团队项目中的角色边界"]}
    Path(args.output).write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成画像到 {args.output}")


def cmd_new_session(args):
    template = Path(__file__).resolve().parent.parent / "assets" / "session-template.json"
    data = json.loads(template.read_text(encoding="utf-8"))
    data["candidate"].update({"target_school": args.school, "major": args.major, "direction": args.direction,
                              "consent_to_save": True})
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已创建面试账本 {args.output}")


def cmd_record(args):
    path = Path(args.session)
    data = json.loads(path.read_text(encoding="utf-8"))
    if args.scores:
        scores = json.loads(args.scores)
    else:
        scores = {}
        for item in args.score:
            key, separator, value = item.partition("=")
            if not separator:
                raise RuntimeError("--score 格式应为 维度=分数。")
            scores[key] = float(value)
    required = {"relevance", "accuracy", "evidence", "logic", "boundary", "delivery"}
    if set(scores) != required or any(not isinstance(v, (int, float)) or v < 0 for v in scores.values()):
        raise RuntimeError("scores 必须包含 relevance/accuracy/evidence/logic/boundary/delivery 六个非负数值。")
    total = sum(scores.values())
    if total > 100:
        raise RuntimeError("单题总分不能超过 100。")
    data["turns"].append({"seat": args.seat, "question": args.question, "answer": args.answer,
                          "scores": scores, "total": total, "risk": args.risk, "feedback": args.feedback})
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已记录第 {len(data['turns'])} 题，总分 {total:g}")


def cmd_report(args):
    data = json.loads(Path(args.session).read_text(encoding="utf-8"))
    turns = data.get("turns", [])
    by_seat = {}
    for turn in turns:
        by_seat.setdefault(turn["seat"], []).append(turn.get("total", 0))
    lines = ["# 考研复试模拟复盘报告", "", f"- 目标：{data['candidate'].get('target_school') or '待确认'} / {data['candidate'].get('major') or '待确认'} / {data['candidate'].get('direction') or '待确认'}", f"- 题数：{len(turns)}"]
    for seat, values in by_seat.items():
        lines.append(f"- {seat}席平均分：{sum(values)/len(values):.1f}")
    lines.extend(["", "## 逐题复盘", ""])
    for i, turn in enumerate(turns, 1):
        lines.extend([f"### 第 {i} 题｜{turn['seat']}｜{turn.get('total', 0):g} 分", f"- 问题：{turn['question']}", f"- 回答摘要：{turn['answer']}", f"- 风险：{turn.get('risk') or '未标注'}", f"- 修正：{turn.get('feedback') or '待补充'}", ""])
    Path(args.output).write_text("\n".join(lines), encoding="utf-8")
    print(f"已生成报告 {args.output}")


def parser():
    root = argparse.ArgumentParser(description="考研复试模拟助手：材料取证与面试账本")
    sub = root.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract"); p.add_argument("input"); p.add_argument("output"); p.add_argument("--no-redact", action="store_true"); p.set_defaults(func=cmd_extract)
    p = sub.add_parser("profile"); p.add_argument("input"); p.add_argument("output"); p.set_defaults(func=cmd_profile)
    p = sub.add_parser("new-session"); p.add_argument("output"); p.add_argument("--school", default=""); p.add_argument("--major", default=""); p.add_argument("--direction", default=""); p.set_defaults(func=cmd_new_session)
    p = sub.add_parser("record"); p.add_argument("session"); p.add_argument("--seat", required=True); p.add_argument("--question", required=True); p.add_argument("--answer", required=True); score_group = p.add_mutually_exclusive_group(required=True); score_group.add_argument("--scores"); score_group.add_argument("--score", action="append"); p.add_argument("--risk", default=""); p.add_argument("--feedback", default=""); p.set_defaults(func=cmd_record)
    p = sub.add_parser("report"); p.add_argument("session"); p.add_argument("output"); p.set_defaults(func=cmd_report)
    return root


def main():
    try:
        args = parser().parse_args()
        args.func(args)
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
