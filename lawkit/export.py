"""將 Markdown 法規輸出為公布用版面（純文字、HTML、Word）。"""
from __future__ import annotations

import html
import re
from pathlib import Path

from . import doclint
from .lawcompare import load_charter, refusal
from .lawlint import Law, blocked, int2cn, parse

SP = "　"


def lines(law: Law) -> list[tuple[str, int, str]]:
    """回傳 (類型, 縮排字數, 文字)。類型：title、meta、chapter、article、text。"""
    out: list[tuple[str, int, str]] = [("title", 0, law.title)]
    for raw in law.lines:
        if raw.lstrip().startswith(">"):
            out.append(("meta", 0, raw.lstrip("> ").strip()))
        if re.match(r"\s*#*\s*第", raw):
            break
    chap = {c.line: c for c in law.chapters}
    marks = sorted([(c.line, "c", c) for c in chap.values()] + [(a.line, "a", a) for a in law.articles], key=lambda x: x[0])
    for _, k, x in marks:
        if k == "c":
            out.append(("chapter", 0, f"第{int2cn(x.num)}{x.kind}{SP}{x.title}"))
            continue
        head = x.label + (f"（{x.title}）" if x.title else "")
        if x.deleted:
            out.append(("article", 0, f"{x.label}{SP}（刪除）"))
            continue
        out.append(("article", 0, head))
        for p in x.paras:
            if p.text:
                out.append(("text", 2, p.text))
            for i in p.items:
                out.append(("item", 2, f"{int2cn(i.num)}、{i.text}"))
                for s in i.subs:
                    out.append(("item", 3, f"（{int2cn(s.num)}）{s.text}"))
                    out += [("item", 4, f"{t.num}、{t.text}") for t in s.subs]
    return out


def to_txt(law: Law) -> str:
    return "\n".join(SP * n + t for _, n, t in lines(law)) + "\n"


def to_html(law: Law) -> str:
    tag = {"title": "h1", "chapter": "h2", "article": "h3", "meta": "p class=m", "text": "p class=t", "item": "p"}
    body = []
    for k, n, t in lines(law):
        el = tag[k]
        st = f' style="padding-left:{n + 1}em;text-indent:{-2 if k == "item" else 0}em"' if k == "item" else ""
        body.append(f"<{el}{st}>{html.escape(t)}</{el.split()[0]}>")
    return ("<!DOCTYPE html><html lang=\"zh-Hant-TW\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
            f"<title>{html.escape(law.title)}</title><style>body{{font-family:'BiauKai','DFKai-SB','標楷體',serif;line-height:1.8;max-width:42em;margin:2em auto;padding:0 1em}}"
            "h1{text-align:center;font-size:1.5em}h2{text-align:center;font-size:1.2em}h3{font-size:1em;margin:1em 0 0}p{margin:.2em 0}.m{text-align:right;font-size:.9em}.t{text-indent:2em}</style>"
            + "\n".join(body) + "</html>")


def to_docx(law: Law, path: Path) -> None:
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError as e:
        raise SystemExit("輸出 .docx 需安裝 python-docx：pip install python-docx") from e
    d = Document()
    for name in ("Normal", "Title", "Heading 1", "Heading 2"):
        st = d.styles[name]
        st.font.name = "Times New Roman"
        st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "標楷體")
        for att in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme"):
            st.element.rPr.rFonts.attrib.pop(qn(att), None)
        st.font.color.rgb = None
    d.styles["Normal"].font.size = Pt(12)
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)
    for k, n, t in lines(law):
        if k == "title":
            p = d.add_heading(level=1)
            p.alignment = AL.CENTER
            r = p.add_run(t)
            r.font.size = Pt(18)
        elif k == "chapter":
            p = d.add_heading(level=1)
            p.alignment = AL.CENTER
            p.add_run(t).font.size = Pt(14)
        elif k == "article":
            p = d.add_heading(level=2)
            p.paragraph_format.space_before = Pt(8)
            p.add_run(t).font.size = Pt(12)
        else:
            p = d.add_paragraph(t)
            p.paragraph_format.space_after = Pt(2)
            if k == "meta":
                p.alignment = AL.RIGHT
            elif k == "text":
                p.paragraph_format.first_line_indent = Pt(24)
            else:
                p.paragraph_format.left_indent = Pt(12 * (n + 2))
                p.paragraph_format.first_line_indent = Pt(-24)
    from docx.shared import RGBColor
    for p in d.paragraphs:
        for r in p.runs:
            r.font.color.rgb = RGBColor(0, 0, 0)
    d.save(str(path))


def export(src: str, out: str, charter: str | None = None, draft: bool = False) -> tuple[int, str]:
    """輸出公布版面；有攔截事項時拒絕，回傳 (結束碼, 訊息)。"""
    text = Path(src).read_text(encoding="utf-8-sig")
    if doclint.doc_type(text):
        return doclint.export(src, out, draft)
    law = parse(text, src)
    stops = blocked(law, load_charter(charter))
    if stops and not draft:
        return 2, refusal(stops)
    if stops:
        law.title = f"【討論稿：未通過合憲性檢核】{law.title}"
    o = Path(out)
    if o.suffix == ".docx":
        to_docx(law, o)
    elif o.suffix in (".html", ".htm"):
        o.write_text(to_html(law), encoding="utf-8")
    else:
        o.write_text(to_txt(law), encoding="utf-8")
    return 0, f"已輸出 {o}（{len(law.articles)} 條）" + ("；標題已註明未通過合憲性檢核" if stops else "")
