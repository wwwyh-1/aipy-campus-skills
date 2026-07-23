#!/usr/bin/env python3
"""Deterministic extraction, JD screening, claim audit, and version diff helpers."""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path


STOPWORDS = {
    "负责", "相关", "进行", "完成", "工作", "岗位", "要求", "具备", "以及", "能够",
    "优先", "良好", "较强", "熟悉", "熟练", "使用", "经验", "能力", "以上", "包括",
    "the", "and", "with", "for", "that", "this", "you", "are", "job", "work", "role",
}


def redact(text: str) -> str:
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已脱敏]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[邮箱已脱敏]", text)
    text = re.sub(r"(?<!\d)\d{17}[0-9Xx](?!\d)", "[身份证号已脱敏]", text)
    text = re.sub(r"(?m)(住址|地址)\s*[:：]\s*[^\n]{6,}", r"\1：[详细住址已脱敏]", text)
    return text


def extract_pdf(path: Path) -> tuple[str, str]:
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


def extract_docx(path: Path) -> tuple[str, str]:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("缺少 python-docx；请安装后重试，或将文件另存为 TXT/PDF。") from exc
    doc = Document(str(path))
    chunks = []
    for index, para in enumerate(doc.paragraphs, 1):
        if para.text.strip():
            chunks.append(f"[DOCX para.{index}] {para.text.strip()}")
    for table_index, table in enumerate(doc.tables, 1):
        for row_index, row in enumerate(table.rows, 1):
            cells = [cell.text.strip() for cell in row.cells]
            if any(cells):
                chunks.append(f"[DOCX table.{table_index}.row.{row_index}] " + " | ".join(cells))
    if not chunks:
        raise RuntimeError("DOCX 未提取到文本。")
    return "\n".join(chunks), "paragraph"


def strip_rtf(value: str) -> str:
    value = re.sub(r"\\par[d]?", "\n", value)
    value = re.sub(r"\\'[0-9a-fA-F]{2}", " ", value)
    value = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", value)
    return html.unescape(value.replace("{", "").replace("}", ""))


def extract_text(path: Path) -> tuple[str, str]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".docx":
        return extract_docx(path)
    if suffix == ".doc":
        raise RuntimeError("旧版 .doc 不支持可靠解析；请另存为 .docx 或 PDF。")
    if suffix not in {".txt", ".md", ".markdown", ".rtf"}:
        raise RuntimeError(f"不支持的格式：{suffix or '无扩展名'}")
    raw = path.read_text(encoding="utf-8-sig", errors="replace")
    if suffix == ".rtf":
        raw = strip_rtf(raw)
    lines = [f"[TEXT line.{i}] {line}" for i, line in enumerate(raw.splitlines(), 1) if line.strip()]
    if not lines:
        raise RuntimeError("文件未提取到有效文本。")
    return "\n".join(lines), "line"


def load_payload(path: Path) -> dict:
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "text" in data:
            return data
    text, coordinate = extract_text(path)
    return {"source": str(path.resolve()), "format": path.suffix.lower(), "coordinate": coordinate, "text": text}


def tokens(text: str) -> list[str]:
    english = re.findall(r"[A-Za-z][A-Za-z0-9+#.\-/]{1,30}", text.lower())
    chinese = re.findall(r"[\u4e00-\u9fff]{2,8}", text)
    values = [item.strip(".-/") for item in english + chinese]
    return [item for item in values if item and item not in STOPWORDS]


def cmd_extract(args: argparse.Namespace) -> None:
    source = Path(args.input).resolve()
    text, coordinate = extract_text(source)
    payload = {
        "source": str(source), "format": source.suffix.lower(), "coordinate": coordinate,
        "text": text if args.no_redact else redact(text),
    }
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已提取到 {args.output}")


def cmd_match(args: argparse.Namespace) -> None:
    resume = load_payload(Path(args.resume))
    jd = load_payload(Path(args.jd))
    resume_tokens = Counter(tokens(resume["text"]))
    jd_tokens = Counter(tokens(jd["text"]))
    ranked = [item for item, _ in jd_tokens.most_common(args.limit)]
    covered = [item for item in ranked if item in resume_tokens]
    missing = [item for item in ranked if item not in resume_tokens]
    visibility = round(100 * len(covered) / len(ranked), 1) if ranked else 0.0
    hard_patterns = [r"本科(?:及以上)?", r"硕士(?:及以上)?", r"博士", r"\d+\s*年", r"到岗", r"每周\s*\d+\s*天", r"英语\s*[四六]级", r"CET[- ]?[46]"]
    hard_gates = []
    for pattern in hard_patterns:
        for match in re.findall(pattern, jd["text"], flags=re.I):
            hard_gates.append({"requirement": match, "status": "待语义确认"})
    payload = {
        "resume_source": resume.get("source"), "jd_source": jd.get("source"),
        "keyword_visibility": visibility, "covered_keywords": covered, "missing_keywords": missing,
        "hard_gates": hard_gates,
        "notice": "关键词覆盖仅是初筛，不等于能力匹配或录用概率；请继续做语义与证据复核。",
    }
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成初筛匹配结果 {args.output}")


def cmd_audit(args: argparse.Namespace) -> None:
    payload = load_payload(Path(args.input))
    text = payload["text"]
    patterns = {
        "强角色主张": r"主导|负责|独立完成|从\s*0\s*到\s*1|牵头|owner",
        "强技能主张": r"精通|专家|expert|proficient",
        "量化主张": r"(?:提升|降低|增长|减少|节省|优化)[^\n。；]{0,30}?\d+(?:\.\d+)?%|\d+(?:\.\d+)?%",
        "因果主张": r"因此|从而|带来|直接导致|driv(?:e|en)|result(?:ed)? in",
    }
    findings = []
    for label, pattern in patterns.items():
        for match in re.finditer(pattern, text, flags=re.I):
            start = max(0, match.start() - 45)
            end = min(len(text), match.end() + 65)
            findings.append({"type": label, "match": match.group(0), "context": text[start:end].replace("\n", " "), "action": "核对角色、口径和可追问证据"})
    result = {"source": payload.get("source"), "risk_count": len(findings), "findings": findings}
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成主张审计 {args.output}")


def cmd_diff(args: argparse.Namespace) -> None:
    before = load_payload(Path(args.before))["text"].splitlines()
    after = load_payload(Path(args.after))["text"].splitlines()
    diff = list(difflib.unified_diff(before, after, fromfile=args.before, tofile=args.after, lineterm=""))
    added = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in diff if line.startswith("-") and not line.startswith("---")]
    payload = {
        "baseline": str(Path(args.before).resolve()), "target": str(Path(args.after).resolve()),
        "added_lines": added, "removed_lines": removed, "unified_diff": diff,
        "notice": "请继续核对时间、角色、技术栈和数字口径是否跨版本一致。",
    }
    Path(args.output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成版本 DNA 差异 {args.output}")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="简历与实习求职助手：取证、匹配、主张审计与版本差异")
    sub = root.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract"); p.add_argument("input"); p.add_argument("output"); p.add_argument("--no-redact", action="store_true"); p.set_defaults(func=cmd_extract)
    p = sub.add_parser("match"); p.add_argument("resume"); p.add_argument("jd"); p.add_argument("output"); p.add_argument("--limit", type=int, default=40); p.set_defaults(func=cmd_match)
    p = sub.add_parser("audit"); p.add_argument("input"); p.add_argument("output"); p.set_defaults(func=cmd_audit)
    p = sub.add_parser("diff"); p.add_argument("before"); p.add_argument("after"); p.add_argument("output"); p.set_defaults(func=cmd_diff)
    return root


def main() -> int:
    try:
        args = parser().parse_args()
        args.func(args)
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
