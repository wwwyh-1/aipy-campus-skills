#!/usr/bin/env python3
"""Deterministic extraction and cross-material consistency pre-audit."""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


def extract_pdf(path):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("解析 PDF 需要 pypdf：python -m pip install pypdf") from exc
    pages = []
    for i, page in enumerate(PdfReader(str(path)).pages, 1):
        pages.append({"location": f"p.{i}", "text": page.extract_text() or ""})
    return pages


def extract_docx(path):
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    blocks = []
    for i, para in enumerate(root.findall(".//w:p", ns), 1):
        text = "".join(node.text or "" for node in para.findall(".//w:t", ns)).strip()
        if text:
            blocks.append({"location": f"段落{i}", "text": text})
    return blocks


def extract_text(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".docx":
        return extract_docx(path)
    if suffix not in {".txt", ".md", ".markdown", ".rtf"}:
        raise RuntimeError(f"不支持的格式：{suffix}")
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if suffix == ".rtf":
        text = re.sub(r"\\'[0-9a-fA-F]{2}|\\[a-zA-Z]+-?\d* ?|[{}]", "", text)
    return [{"location": f"段落{i}", "text": s.strip()} for i, s in enumerate(re.split(r"\n\s*\n", text), 1) if s.strip()]


FIELDS = {
    "项目名称": r"(?:项目名称|项目名)\s*[：:]\s*([^\n。；;]{2,60})",
    "目标用户": r"(?:目标用户|目标客户|服务对象)\s*[：:]\s*([^\n。；;]{2,100})",
    "价格": r"(?:定价|售价|客单价)\s*[：:]\s*([^\n。；;]{1,50})",
    "市场规模": r"(?:市场规模|TAM|SAM|SOM)\s*[：:]\s*([^\n。；;]{1,80})",
    "专利状态": r"(?:专利|知识产权)\s*[：:]\s*([^\n。；;]{1,100})",
}


def scan(path):
    blocks = extract_text(path)
    joined = "\n".join(x["text"] for x in blocks)
    fields = {key: match.group(1).strip() for key, pattern in FIELDS.items() if (match := re.search(pattern, joined, re.I))}
    return {"file": str(path), "blocks": blocks, "fields": fields, "warnings": ["未提取到文本，可能是扫描件"] if not joined.strip() else []}


def audit(paths):
    docs = [scan(path) for path in paths]
    conflicts = []
    for field in FIELDS:
        values = [(doc["file"], doc["fields"][field]) for doc in docs if field in doc["fields"]]
        normalized = {re.sub(r"\s+", "", value).lower() for _, value in values}
        if len(normalized) > 1:
            conflicts.append({"field": field, "severity": "P1", "values": values, "note": "脚本仅做字面初筛，需语义复核"})
    return {"documents": [{"file": d["file"], "fields": d["fields"], "warnings": d["warnings"]} for d in docs], "conflicts": conflicts}


def main():
    parser = argparse.ArgumentParser(description="大学生竞赛材料实验室")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("extract")
    one.add_argument("file", type=Path)
    many = sub.add_parser("scan")
    many.add_argument("files", nargs="+", type=Path)
    check = sub.add_parser("audit")
    check.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "extract":
            result = scan(args.file)
        elif args.command == "scan":
            result = [scan(path) for path in args.files]
        else:
            result = audit(args.files)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
