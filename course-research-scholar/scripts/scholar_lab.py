#!/usr/bin/env python3
"""Local extraction and lightweight audit utilities for course-research-scholar."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

def extract_pdf(path: Path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("PDF extraction requires pypdf") from exc
    pages, empty = [], 0
    reader = PdfReader(str(path))
    for i, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").strip()
        if not text: empty += 1
        pages.append({"locator": f"p.{i}", "text": text})
    warning = None
    if pages and empty / len(pages) >= 0.5:
        warning = "多数页面没有文本层，疑似扫描版 PDF；请提供 OCR 版本。"
    return pages, warning

def extract_docx(path: Path):
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("DOCX extraction requires python-docx") from exc
    doc, out = Document(str(path)), []
    for i, p in enumerate(doc.paragraphs, 1):
        if p.text.strip(): out.append({"locator": f"para.{i}", "text": p.text.strip()})
    for ti, table in enumerate(doc.tables, 1):
        for ri, row in enumerate(table.rows, 1):
            text = " | ".join(c.text.strip() for c in row.cells)
            if text.strip(" |"):
                out.append({"locator": f"table.{ti}.row.{ri}", "text": text})
    return out, None

def extract_text(path: Path):
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() == ".rtf":
        text = re.sub(r"\\'[0-9a-fA-F]{2}|\\[a-zA-Z]+-?\d* ?|[{}]", "", text)
    blocks = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()]
    return [{"locator": f"para.{i}", "text": x} for i, x in enumerate(blocks, 1)], None

def extract(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".pdf": blocks, warning = extract_pdf(path)
    elif suffix == ".docx": blocks, warning = extract_docx(path)
    elif suffix in {".txt", ".md", ".markdown", ".rtf"}: blocks, warning = extract_text(path)
    elif suffix == ".doc": raise RuntimeError("旧 .doc 请另存为 .docx 或 PDF")
    else: raise RuntimeError(f"不支持的格式: {suffix or '[无扩展名]'}")
    return {"file": path.name, "format": suffix, "characters": sum(len(x["text"]) for x in blocks), "warning": warning, "blocks": blocks}

def scan(paths):
    rows = []
    for p in paths:
        try:
            data = extract(p)
            rows.append({k: data[k] for k in ("file", "format", "characters", "warning")})
        except Exception as exc:
            rows.append({"file": p.name, "error": str(exc)})
    return rows

def audit_questions(path: Path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    items = data.get("questions", data) if isinstance(data, dict) else data
    required = ("knowledge_node", "prompt", "answer", "explanation", "source", "difficulty")
    issues = []
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict): issues.append(f"Q{i}: 不是对象"); continue
        missing = [k for k in required if not str(item.get(k, "")).strip()]
        if missing: issues.append(f"Q{i}: 缺少 {', '.join(missing)}")
        if item.get("source") in {"", None, "unknown", "待补"}: issues.append(f"Q{i}: 来源不可追溯")
    return {"questions": len(items), "issues": issues, "passed": not issues}

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract"); e.add_argument("file", type=Path)
    s = sub.add_parser("scan"); s.add_argument("files", nargs="+", type=Path)
    q = sub.add_parser("questions"); q.add_argument("file", type=Path)
    args = ap.parse_args()
    try:
        result = extract(args.file) if args.cmd == "extract" else scan(args.files) if args.cmd == "scan" else audit_questions(args.file)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr); return 1
    return 0

if __name__ == "__main__": raise SystemExit(main())
