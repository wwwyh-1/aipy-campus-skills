#!/usr/bin/env python3
"""Deterministic helpers for the Campus Writing & Speaking Studio."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Iterable
from xml.etree import ElementTree as ET


TEXT_SUFFIXES = {".txt", ".md", ".markdown"}
SENSITIVE = [
    ("id_card", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("phone", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("student_id", re.compile(r"(?<!\d)\d{8,14}(?!\d)")),
]


def read_text(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    if suffix in TEXT_SUFFIXES:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        return paragraphs(text, "paragraph")
    if suffix == ".rtf":
        raw = path.read_text(encoding="utf-8", errors="replace")
        raw = re.sub(r"\\par[d]?\b", "\n", raw)
        raw = re.sub(r"\\'[0-9a-fA-F]{2}", "", raw)
        raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw)
        return paragraphs(raw.replace("{", "").replace("}", ""), "paragraph")
    if suffix == ".docx":
        return read_docx(path)
    if suffix == ".pdf":
        return read_pdf(path)
    if suffix == ".doc":
        raise ValueError("旧版 .doc 无法可靠解析，请另存为 .docx 或 PDF。")
    raise ValueError(f"不支持的文件类型：{suffix or '(无扩展名)'}")


def paragraphs(text: str, label: str) -> list[dict]:
    blocks = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"\n\s*\n|\r?\n", text)]
    return [{"location": f"{label} {i}", "text": x} for i, x in enumerate(blocks, 1) if x]


def read_docx(path: Path) -> list[dict]:
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    result = []
    for index, node in enumerate(root.iter(ns + "p"), 1):
        text = "".join((item.text or "") for item in node.iter(ns + "t")).strip()
        if text:
            result.append({"location": f"paragraph {index}", "text": text})
    return result


def read_pdf(path: Path) -> list[dict]:
    try:
        import pdfplumber  # type: ignore
    except ImportError as exc:
        raise RuntimeError("解析 PDF 需要 pdfplumber；请安装依赖或先转为 TXT/DOCX。") from exc
    result = []
    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages, 1):
            text = (page.extract_text() or "").strip()
            if text:
                result.append({"location": f"page {index}", "text": text})
    if not result:
        raise ValueError("PDF 没有可提取文本层，可能是扫描件；请提供 OCR 版或清晰图片。")
    return result


def redact(text: str) -> tuple[str, list[str]]:
    found = []
    for label, pattern in SENSITIVE:
        if pattern.search(text):
            found.append(label)
            text = pattern.sub(f"[已脱敏:{label}]", text)
    return text, sorted(set(found))


def extract(path: Path, keep_sensitive: bool) -> dict:
    blocks = read_text(path)
    sensitive = []
    if not keep_sensitive:
        for block in blocks:
            block["text"], labels = redact(block["text"])
            sensitive.extend(labels)
    return {
        "file": path.name,
        "type": path.suffix.lower(),
        "blocks": blocks,
        "block_count": len(blocks),
        "sensitive_types_redacted": sorted(set(sensitive)),
        "warning": "解析结果需对照原文件复核表格、脚注与版式。",
    }


def scan_text(text: str) -> dict:
    placeholder_patterns = [r"\[待(?:确认|补|填写)[^\]]*\]", r"XX+", r"某某", r"TBD", r"TODO"]
    vague = ["高度重视", "圆满成功", "积极参与", "进一步加强", "取得了良好效果", "意义重大"]
    action_terms = {"deadline": ["截止", "之前", "前提交"], "contact": ["联系人", "联系电话", "咨询"], "owner": ["负责人", "责任人", "由"], "location": ["地点", "会场", "线上入口"]}
    placeholders = []
    for pattern in placeholder_patterns:
        placeholders.extend(re.findall(pattern, text, flags=re.I))
    long_sentences = []
    for sentence in re.split(r"(?<=[。！？!?；;])", text):
        compact = re.sub(r"\s+", "", sentence)
        if len(compact) > 55:
            long_sentences.append({"chars": len(compact), "sample": compact[:80]})
    return {
        "characters": len(re.sub(r"\s+", "", text)),
        "placeholders": sorted(set(placeholders)),
        "vague_phrases": [term for term in vague if term in text],
        "missing_action_signals": [key for key, terms in action_terms.items() if not any(term in text for term in terms)],
        "long_sentences": long_sentences,
    }


def entity_snapshot(text: str) -> dict:
    patterns = {
        "dates": r"(?:20\d{2}年)?\d{1,2}月\d{1,2}日",
        "times": r"(?:上午|下午|晚上)?\s*\d{1,2}[:：]\d{2}",
        "money": r"(?:人民币)?\s*\d+(?:\.\d+)?\s*(?:元|万元)",
        "counts": r"\d+\s*(?:人|名|组|份)",
        "phones": r"(?<!\d)1[3-9]\d{9}(?!\d)",
    }
    return {key: sorted(set(re.findall(pattern, text))) for key, pattern in patterns.items()}


def audit(paths: Iterable[Path]) -> dict:
    snapshots = {}
    for path in paths:
        text = "\n".join(block["text"] for block in read_text(path))
        snapshots[path.name] = entity_snapshot(text)
    fields = next(iter(snapshots.values())).keys() if snapshots else []
    differences = []
    for field in fields:
        values = {name: data[field] for name, data in snapshots.items()}
        nonempty = [tuple(v) for v in values.values() if v]
        if len(set(nonempty)) > 1:
            differences.append({"field": field, "severity": "P1", "values": values, "note": "仅为实体差异初筛，需结合语义人工复核。"})
    return {"files": snapshots, "differences": differences}


def rehearse(text: str, cpm: int) -> dict:
    chars = len(re.sub(r"[\s/【】\[\]]+", "", text))
    seconds = round(chars / cpm * 60) if cpm > 0 else 0
    scan = scan_text(text)
    return {
        "characters": chars,
        "assumed_chars_per_minute": cpm,
        "estimated_seconds": seconds,
        "estimated_display": f"{seconds // 60}分{seconds % 60}秒",
        "long_sentence_count": len(scan["long_sentences"]),
        "long_sentences": scan["long_sentences"],
        "disclaimer": "这是基于字数的估算，不是对真实语速、停顿或发音的测量；请用本人计时录音校准。",
    }


def load_plain(path: Path) -> str:
    return "\n".join(block["text"] for block in read_text(path))


def main() -> int:
    parser = argparse.ArgumentParser(description="校园文书与演讲助手本地工具")
    sub = parser.add_subparsers(dest="command", required=True)
    p_extract = sub.add_parser("extract", help="解析并默认脱敏单个文件")
    p_extract.add_argument("file", type=Path)
    p_extract.add_argument("--keep-sensitive", action="store_true")
    p_scan = sub.add_parser("scan", help="扫描占位符、空话、动作缺口和长句")
    p_scan.add_argument("file", type=Path)
    p_audit = sub.add_parser("audit", help="初筛多份文件中的关键实体差异")
    p_audit.add_argument("files", type=Path, nargs="+")
    p_rehearse = sub.add_parser("rehearse", help="估算演讲时长与可朗读性风险")
    p_rehearse.add_argument("file", type=Path)
    p_rehearse.add_argument("--cpm", type=int, default=250)
    args = parser.parse_args()
    try:
        if args.command == "extract":
            result = extract(args.file, args.keep_sensitive)
        elif args.command == "scan":
            result = scan_text(load_plain(args.file))
        elif args.command == "audit":
            result = audit(args.files)
        else:
            result = rehearse(load_plain(args.file), args.cpm)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
