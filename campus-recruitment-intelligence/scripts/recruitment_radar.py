#!/usr/bin/env python3
"""Extract recruitment text and build a lightweight, evidence-linked opportunity ledger."""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET


SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".markdown", ".rtf"}
COMPANY_SUFFIXES = ("股份有限公司", "有限责任公司", "有限公司", "集团", "公司")
TYPE_PATTERNS = [
    ("双选会", r"双选会"), ("宣讲会", r"宣讲会|空中宣讲"),
    ("招聘会", r"招聘会"), ("实习", r"实习|intern"),
    ("全职校招", r"校招|校园招聘|秋招|春招|应届"),
]
FIELD_PATTERNS = {
    "company": [r"(?:公司|单位|企业|雇主|主办方)\s*[：:]\s*([^\n；;]{2,60})"],
    "role": [r"(?:岗位|职位|招聘职位|招聘岗位)\s*[：:]\s*([^\n；;]{2,120})"],
    "location": [r"(?:工作地点|工作城市|地点|举办地点)\s*[：:]\s*([^\n；;]{2,80})"],
    "deadline_raw": [r"(?:投递截止|网申截止|报名截止|截止时间|截止日期)\s*[：:]?\s*([^\n；;]{2,60})", r"(招满即止|滚动招聘|长期有效)"],
    "event_time": [r"(?:宣讲时间|活动时间|举办时间|时间)\s*[：:]\s*([^\n；;]{2,60})"],
    "apply": [r"(?:投递方式|投递入口|网申地址|申请链接|简历投递|邮箱)\s*[：:]\s*([^\n；;]{2,200})", r"(https?://\S+)", r"([\w.+-]+@[\w.-]+\.[A-Za-z]{2,})"],
    "requirements": [r"(?:任职要求|岗位要求|招聘要求|资格要求|投递要求|申请要求)\s*[：:]\s*([^\n]{2,240})"],
}


def read_text(path: Path) -> list[dict]:
    ext = path.suffix.lower()
    if ext not in SUPPORTED:
        raise ValueError(f"不支持 {ext or '无扩展名'}；支持：{', '.join(sorted(SUPPORTED))}")
    if ext == ".pdf":
        return read_pdf(path)
    if ext == ".docx":
        return read_docx(path)
    raw = path.read_bytes()
    text = decode_bytes(raw)
    if ext == ".rtf":
        text = strip_rtf(text)
    return paragraphs(text, path.name)


def decode_bytes(raw: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def paragraphs(text: str, source: str) -> list[dict]:
    chunks = [x.strip() for x in re.split(r"\n\s*\n|(?<=。)\s*\n", text) if x.strip()]
    return [{"source": source, "coordinate": f"段落 {i}", "text": x} for i, x in enumerate(chunks, 1)]


def read_pdf(path: Path) -> list[dict]:
    reader = None
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
    except ImportError:
        try:
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                pages = [page.extract_text() or "" for page in pdf.pages]
        except ImportError as exc:
            raise RuntimeError("解析 PDF 需要 pypdf 或 pdfplumber；当前环境均未安装") from exc
    records = []
    for page_no, text in enumerate(pages, 1):
        if text.strip():
            records.append({"source": path.name, "coordinate": f"第 {page_no} 页", "text": text.strip()})
    if not records:
        raise RuntimeError("PDF 未提取到文本，可能是扫描件；请提供 OCR 版或清晰图片")
    return records


def read_docx(path: Path) -> list[dict]:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    records = []
    for i, para in enumerate(root.findall(".//w:body/w:p", ns), 1):
        text = "".join(node.text or "" for node in para.findall(".//w:t", ns)).strip()
        if text:
            records.append({"source": path.name, "coordinate": f"段落 {i}", "text": text})
    for ti, table in enumerate(root.findall(".//w:tbl", ns), 1):
        for ri, row in enumerate(table.findall("./w:tr", ns), 1):
            cells = []
            for cell in row.findall("./w:tc", ns):
                cells.append(" ".join(n.text or "" for n in cell.findall(".//w:t", ns)).strip())
            text = " | ".join(x for x in cells if x)
            if text:
                records.append({"source": path.name, "coordinate": f"表格 {ti}/行 {ri}", "text": text})
    return records


def strip_rtf(text: str) -> str:
    text = re.sub(r"\\u(-?\d+)\??", lambda m: chr(int(m.group(1)) % 65536), text)
    text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", text)
    return html.unescape(re.sub(r"[{}]", "", text))


def first_match(text: str, patterns: list[str]) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip(" ，,。")
    return ""


def infer_type(text: str) -> str:
    for name, pattern in TYPE_PATTERNS:
        if re.search(pattern, text, re.I):
            return name
    return "招聘通知"


def normalize_company(value: str) -> str:
    value = re.sub(r"\s+", "", value).lower()
    for suffix in COMPANY_SUFFIXES:
        if value.endswith(suffix):
            value = value[:-len(suffix)]
            break
    return value


def role_family(value: str) -> str:
    groups = [
        ("技术研发", r"开发|算法|工程师|研发|测试|运维|安全|软件|硬件"),
        ("数据", r"数据|分析|商业智能|bi\b"), ("产品", r"产品经理|产品运营"),
        ("设计", r"设计|ui|ux|视觉"), ("市场销售", r"市场|销售|商务|客户"),
        ("运营", r"运营|增长|内容"), ("职能", r"人力|财务|法务|行政|采购"),
        ("供应链制造", r"供应链|制造|生产|质量|工艺"),
        ("科研", r"研究|科研"), ("教育", r"教师|教研|培训"), ("医疗", r"医生|护士|药|临床"),
    ]
    for family, pattern in groups:
        if re.search(pattern, value, re.I):
            return family
    return "其他" if value else ""


def deadline_status(raw: str) -> str:
    if not raw:
        return "未注明"
    if "招满即止" in raw:
        return "招满即止"
    if "滚动" in raw:
        return "滚动招聘"
    if "长期" in raw:
        return "长期有效"
    return "明确截止"


def opportunity_from_record(record: dict) -> dict:
    text = record["text"]
    values = {key: first_match(text, patterns) for key, patterns in FIELD_PATTERNS.items()}
    family = role_family(values["role"])
    fingerprint_base = "|".join([normalize_company(values["company"]), family, values["location"].lower()])
    fingerprint = hashlib.sha1(fingerprint_base.encode("utf-8")).hexdigest()[:12] if any(values.values()) else ""
    return {
        "id": hashlib.sha1(f'{record["source"]}|{record["coordinate"]}'.encode("utf-8")).hexdigest()[:10],
        "fingerprint": fingerprint,
        "type": infer_type(text),
        "company": values["company"], "role": values["role"], "role_family": family,
        "location": values["location"], "event_time": values["event_time"],
        "deadline_raw": values["deadline_raw"], "deadline_status": deadline_status(values["deadline_raw"]),
        "application": values["apply"], "requirements": values["requirements"],
        "source": record["source"], "coordinate": record["coordinate"],
        "evidence": "E3 原文明确", "needs_confirmation": [],
    }


def scan(paths: list[Path]) -> dict:
    records, errors = [], []
    for path in paths:
        try:
            records.extend(read_text(path))
        except Exception as exc:
            errors.append({"source": path.name, "error": str(exc)})
    opportunities = []
    for record in records:
        item = opportunity_from_record(record)
        if any(item[key] for key in ("company", "role", "deadline_raw", "application")) or re.search(r"招聘|实习|宣讲|双选", record["text"]):
            opportunities.append(item)
    groups: dict[str, list[str]] = {}
    for item in opportunities:
        if item["fingerprint"]:
            groups.setdefault(item["fingerprint"], []).append(item["id"])
    duplicates = [{"fingerprint": key, "candidate_ids": ids, "status": "疑似重复待确认"} for key, ids in groups.items() if len(ids) > 1]
    return {"generated_at": datetime.now().astimezone().isoformat(timespec="seconds"), "sources": [str(p) for p in paths], "errors": errors, "opportunities": opportunities, "duplicates": duplicates}


def write_output(data: dict, output: Path, fmt: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return
    fields = ["company", "role", "type", "location", "event_time", "deadline_raw", "deadline_status", "application", "requirements", "source", "coordinate"]
    if fmt == "csv":
        with output.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader(); writer.writerows(data["opportunities"])
        return
    lines = ["# 校园招聘机会台账", "", "| 公司 | 岗位 | 类型 | 地点 | 截止 | 投递方式 | 来源 |", "|---|---|---|---|---|---|---|"]
    esc = lambda x: str(x or "—").replace("|", "\\|").replace("\n", " ")
    for x in data["opportunities"]:
        lines.append(f'| {esc(x["company"])} | {esc(x["role"])} | {esc(x["type"])} | {esc(x["location"])} | {esc(x["deadline_raw"])} | {esc(x["application"])} | {esc(x["source"] + " " + x["coordinate"])} |')
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="校园招聘信息取证与机会台账工具")
    sub = parser.add_subparsers(dest="command", required=True)
    extract_cmd = sub.add_parser("extract", help="提取文件文本并保留坐标")
    extract_cmd.add_argument("files", nargs="+", type=Path)
    extract_cmd.add_argument("-o", "--output", type=Path, required=True)
    scan_cmd = sub.add_parser("scan", help="提取招聘字段并生成台账")
    scan_cmd.add_argument("files", nargs="+", type=Path)
    scan_cmd.add_argument("-o", "--output", type=Path, required=True)
    scan_cmd.add_argument("--format", choices=("json", "csv", "markdown"), default="json")
    args = parser.parse_args()
    try:
        if args.command == "extract":
            result = {"records": [record for path in args.files for record in read_text(path)]}
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        else:
            write_output(scan(args.files), args.output, args.format)
    except Exception as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    print(str(args.output.resolve()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
