#!/usr/bin/env python3
"""Local extraction and interview-session ledger for AI Interview Dojo."""
from __future__ import annotations
import argparse, html, json, re, sys
from pathlib import Path

def redact(text):
    text = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "[手机号已脱敏]", text)
    text = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "[邮箱已脱敏]", text)
    return re.sub(r"(?<!\d)\d{17}[0-9Xx](?!\d)", "[身份证号已脱敏]", text)

def extract(path):
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try: from pypdf import PdfReader
        except ImportError as e: raise RuntimeError("缺少 pypdf，请安装后重试或另存为 TXT/DOCX") from e
        parts = [f"[PDF p.{i}]\n{t.strip()}" for i,p in enumerate(PdfReader(str(path)).pages,1) if (t := p.extract_text() or "").strip()]
        if not parts: raise RuntimeError("PDF 没有可提取文本，可能是扫描件；请提供 OCR 版")
        return "\n\n".join(parts), "page"
    if suffix == ".docx":
        try: from docx import Document
        except ImportError as e: raise RuntimeError("缺少 python-docx，请安装后重试或另存为 TXT/PDF") from e
        doc, parts = Document(str(path)), []
        parts += [f"[DOCX para.{i}] {p.text.strip()}" for i,p in enumerate(doc.paragraphs,1) if p.text.strip()]
        for ti,table in enumerate(doc.tables,1):
            for ri,row in enumerate(table.rows,1):
                cells=[c.text.strip() for c in row.cells]
                if any(cells): parts.append(f"[DOCX table.{ti}.row.{ri}] " + " | ".join(cells))
        if not parts: raise RuntimeError("DOCX 未提取到文本")
        return "\n".join(parts), "paragraph"
    if suffix == ".doc": raise RuntimeError("旧版 .doc 不支持可靠解析，请另存为 .docx 或 PDF")
    if suffix not in {".txt",".md",".markdown",".rtf"}: raise RuntimeError(f"不支持的格式：{suffix}")
    raw=path.read_text(encoding="utf-8-sig", errors="replace")
    if suffix == ".rtf":
        raw=re.sub(r"\\par[d]?", "\n", raw); raw=re.sub(r"\\'[0-9a-fA-F]{2}", " ", raw)
        raw=html.unescape(re.sub(r"\\[a-zA-Z]+-?\d* ?", "", raw).replace("{","").replace("}",""))
    return "\n".join(f"[TEXT line.{i}] {x}" for i,x in enumerate(raw.splitlines(),1) if x.strip()), "line"

def cmd_extract(a):
    src=Path(a.input).resolve(); text,coord=extract(src)
    Path(a.output).write_text(json.dumps({"source":str(src),"format":src.suffix.lower(),"coordinate":coord,"text":text if a.no_redact else redact(text)},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"已提取到 {a.output}")

def cmd_new(a):
    template=Path(__file__).resolve().parent.parent/"assets"/"session-template.json"
    data=json.loads(template.read_text(encoding="utf-8")); data["candidate"].update({"target_role":a.role,"target_company":a.company,"consent_to_save":True})
    Path(a.output).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8"); print(f"已创建面试账本 {a.output}")

def cmd_record(a):
    p=Path(a.session); data=json.loads(p.read_text(encoding="utf-8")); scores=json.loads(a.scores)
    required={"relevance","accuracy","evidence","logic","boundary","delivery"}
    if set(scores)!=required or any(not isinstance(v,(int,float)) or v<0 for v in scores.values()) or sum(scores.values())>100: raise RuntimeError("评分必须包含六个非负维度且总分不超过100")
    data["turns"].append({"seat":a.seat,"question":a.question,"answer":a.answer,"scores":scores,"total":sum(scores.values()),"feedback":a.feedback})
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8"); print(f"已记录第 {len(data['turns'])} 题")

def cmd_report(a):
    data=json.loads(Path(a.session).read_text(encoding="utf-8")); turns=data.get("turns",[]); lines=["# AI 面试模拟复盘","",f"- 目标岗位：{data['candidate'].get('target_role') or '待确认'}",f"- 题数：{len(turns)}",""]
    for i,t in enumerate(turns,1): lines += [f"## 第 {i} 题｜{t['seat']}｜{t['total']:g} 分",f"- 问题：{t['question']}",f"- 回答摘要：{t['answer']}",f"- 改进：{t.get('feedback') or '待补充'}",""]
    Path(a.output).write_text("\n".join(lines),encoding="utf-8"); print(f"已生成复盘 {a.output}")

def parser():
    p=argparse.ArgumentParser(); s=p.add_subparsers(dest="command",required=True)
    q=s.add_parser("extract"); q.add_argument("input"); q.add_argument("output"); q.add_argument("--no-redact",action="store_true"); q.set_defaults(func=cmd_extract)
    q=s.add_parser("new-session"); q.add_argument("output"); q.add_argument("--role",default=""); q.add_argument("--company",default=""); q.set_defaults(func=cmd_new)
    q=s.add_parser("record"); q.add_argument("session"); q.add_argument("--seat",choices=["technical","project","hr"],required=True); q.add_argument("--question",required=True); q.add_argument("--answer",required=True); q.add_argument("--scores",required=True); q.add_argument("--feedback",default=""); q.set_defaults(func=cmd_record)
    q=s.add_parser("report"); q.add_argument("session"); q.add_argument("output"); q.set_defaults(func=cmd_report); return p

def main():
    try: a=parser().parse_args(); a.func(a); return 0
    except Exception as e: print(f"错误：{e}",file=sys.stderr); return 1
if __name__ == "__main__": raise SystemExit(main())
