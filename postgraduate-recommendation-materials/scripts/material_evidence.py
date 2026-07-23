#!/usr/bin/env python3
"""Extract source-located text and audit application drafts without network access."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".rtf"}
HIGH_RISK = {
    "role": ["主持", "主导", "独立完成", "负责人"],
    "publication": ["发表", "录用", "第一作者", "通讯作者"],
    "award": ["国家级", "省级", "一等奖", "冠军"],
    "causality": ["显著提升", "证明了", "导致", "实现了"],
}
DATE_RE = re.compile(r"(?<!\d)(?:19|20)\d{2}(?:[./年-](?:0?[1-9]|1[0-2])月?)?(?!\d)")
NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:\.\d+)?\s*(?:%|％|分|名|人|篇|项|次|万|小时|个月|年)?")


def read_text(path: Path) -> list[dict]:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("unsupported text encoding")
    if path.suffix.lower() == ".rtf":
        text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
        text = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", text)
        text = text.replace("{", "").replace("}", "")
    return [{"locator": f"line:{i}", "text": line.strip()} for i, line in enumerate(text.splitlines(), 1) if line.strip()]


def read_docx(path: Path) -> list[dict]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    blocks: list[dict] = []
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    body = root.find("w:body", ns)
    if body is None:
        return blocks
    p_index = t_index = 0
    for child in body:
        if child.tag.endswith("}p"):
            p_index += 1
            text = "".join(node.text or "" for node in child.findall(".//w:t", ns)).strip()
            if text:
                blocks.append({"locator": f"paragraph:{p_index}", "text": text})
        elif child.tag.endswith("}tbl"):
            t_index += 1
            for r_index, row in enumerate(child.findall("w:tr", ns), 1):
                cells = []
                for cell in row.findall("w:tc", ns):
                    value = "".join(node.text or "" for node in cell.findall(".//w:t", ns)).strip()
                    cells.append(value)
                if any(cells):
                    blocks.append({"locator": f"table:{t_index}/row:{r_index}", "text": " | ".join(cells)})
    return blocks


def read_pdf(path: Path) -> list[dict]:
    errors = []
    for module_name in ("pypdf", "PyPDF2"):
        try:
            module = __import__(module_name)
            reader = module.PdfReader(str(path))
            blocks = []
            for index, page in enumerate(reader.pages, 1):
                text = (page.extract_text() or "").strip()
                if text:
                    blocks.append({"locator": f"page:{index}", "text": text})
            return blocks
        except ImportError as exc:
            errors.append(str(exc))
        except Exception as exc:
            raise ValueError(f"PDF parse failed: {exc}") from exc
    raise RuntimeError("PDF support requires pypdf or PyPDF2")


def extract(path: Path) -> dict:
    suffix = path.suffix.lower()
    result = {"file": str(path), "format": suffix, "size": path.stat().st_size, "status": "ok", "blocks": [], "warnings": []}
    try:
        if suffix in TEXT_SUFFIXES:
            result["blocks"] = read_text(path)
        elif suffix == ".docx":
            result["blocks"] = read_docx(path)
        elif suffix == ".pdf":
            result["blocks"] = read_pdf(path)
        elif suffix == ".doc":
            raise ValueError("legacy .doc is not supported; save as .docx or PDF")
        else:
            raise ValueError(f"unsupported format: {suffix or '(none)'}")
        if not result["blocks"]:
            result["warnings"].append("no extractable text; scanned PDF may require OCR")
    except Exception as exc:
        result["status"] = "error"
        result["error"] = str(exc)
    return result


def audit_text(text: str, source: str) -> dict:
    flags = []
    for category, words in HIGH_RISK.items():
        for word in words:
            for match in re.finditer(re.escape(word), text):
                flags.append({"category": category, "term": word, "offset": match.start(), "review": "verify evidence and role/status boundary"})
    return {
        "source": source,
        "dates": sorted(set(DATE_RE.findall(text))),
        "numbers": sorted(set(x.strip() for x in NUMBER_RE.findall(text) if x.strip())),
        "high_risk_claims": flags,
    }


def save_json(path: Path | None, data: object) -> None:
    content = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if path is None:
        sys.stdout.write(content)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a source-located evidence bundle for postgraduate application materials")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("extract", help="extract one PDF/DOCX/TXT/MD/RTF file")
    one.add_argument("input", type=Path)
    one.add_argument("--output", type=Path)
    bundle = sub.add_parser("bundle", help="extract several files into one evidence bundle")
    bundle.add_argument("inputs", nargs="+", type=Path)
    bundle.add_argument("--output", type=Path, required=True)
    audit = sub.add_parser("audit", help="list dates, numbers, and high-risk claims in drafts")
    audit.add_argument("inputs", nargs="+", type=Path)
    audit.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.command == "extract":
        save_json(args.output, extract(args.input.resolve()))
    elif args.command == "bundle":
        items = [extract(path.resolve()) for path in args.inputs]
        data = {"schema_version": "1.0", "files": items, "summary": {"total": len(items), "ok": sum(x["status"] == "ok" for x in items), "errors": sum(x["status"] == "error" for x in items)}}
        save_json(args.output, data)
    else:
        reports = []
        for path in args.inputs:
            item = extract(path.resolve())
            joined = "\n".join(block["text"] for block in item.get("blocks", []))
            report = audit_text(html.unescape(joined), str(path.resolve()))
            report["parse_status"] = item["status"]
            if item["status"] == "error":
                report["error"] = item.get("error")
            reports.append(report)
        save_json(args.output, {"reports": reports})


if __name__ == "__main__":
    main()
