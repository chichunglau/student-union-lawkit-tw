#!/usr/bin/env python3
"""lawcompare：比對新舊條文，產生修正條文對照表。

    python lawcompare.py 現行.md 修正.md -o 對照表.md
    python lawcompare.py 現行.md 修正.md -o 對照表.html      # 修正處加底線
    python lawcompare.py 現行.md 修正.md -o 對照表.docx      # 需 python-docx
"""
from __future__ import annotations

import argparse
import difflib
import html
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from . import remedy
    from .lawlint import Article, Law, blocked, int2cn, parse, short_name
except ImportError:  # 於技能資料夾內單獨執行
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import remedy
    from lawlint import Article, Law, blocked, int2cn, parse, short_name

NOTE = "【請補充修正理由】"


@dataclass
class Row:
    kind: str  # 修正、新增、刪除、條次變更
    new: Article | None
    old: Article | None
    note: str


def _norm(a: Article) -> str:
    return re.sub(r"\s+", "", a.body())


def _ratio(a: Article, b: Article) -> float:
    return difflib.SequenceMatcher(None, _norm(a), _norm(b), autojunk=False).ratio()


def compare(old: Law, new: Law) -> list[Row]:
    """配對順序：同條次且相似 → 內容完全相同 → 相似度最高 → 同條次之改寫。"""
    o_left = {(a.num, a.sub): a for a in old.articles}
    pair: dict[tuple[int, int], Article] = {}
    n_all = {(a.num, a.sub): a for a in new.articles}
    for k, a in n_all.items():
        b = o_left.get(k)
        if b is not None and (a.deleted or _ratio(a, b) >= 0.5):
            pair[k] = o_left.pop(k)
    for k, a in n_all.items():
        if k in pair or a.deleted:
            continue
        hit = next((ok for ok, b in o_left.items() if _norm(a) == _norm(b)), None)
        if hit:
            pair[k] = o_left.pop(hit)
    cand = sorted(((_ratio(n_all[k], b), k, ok) for k in n_all if k not in pair and not n_all[k].deleted
                   for ok, b in o_left.items()), reverse=True)
    for r, k, ok in cand:
        if r < 0.5:
            break
        if k not in pair and ok in o_left:
            pair[k] = o_left.pop(ok)
    # 全文改寫時相似度偏低；前後鄰條之條次均未移動者，同條次仍並列，方便審議
    keys = list(n_all)
    unmoved = [None if k not in pair else (pair[k].num, pair[k].sub) == k for k in keys]
    for i, k in enumerate(keys):
        if k in pair or k not in o_left or n_all[k].deleted:
            continue
        before = next((u for u in reversed(unmoved[:i]) if u is not None), True)
        after = next((u for u in unmoved[i + 1:] if u is not None), True)
        if before and after:
            pair[k] = o_left.pop(k)

    rows: list[tuple[tuple[float, int], Row]] = []
    for i, a in enumerate(new.articles):
        b = pair.get((a.num, a.sub))
        if b is None:
            if not a.deleted:
                rows.append(((i, 0), Row("新增", a, None, f"一、本條新增。\n二、{NOTE}")))
            continue
        moved = (a.num, a.sub) != (b.num, b.sub)
        same = _norm(a) == _norm(b) and a.title == b.title
        if a.deleted and not b.deleted:
            rows.append(((i, 0), Row("刪除", a, b, f"一、本條刪除。\n二、{NOTE}")))
        elif moved and same:
            rows.append(((i, 0), Row("條次變更", a, b, "條次變更，內容未修正。")))
        elif moved:
            rows.append(((i, 0), Row("修正", a, b, f"一、條次變更。\n二、{NOTE}")))
        elif not same:
            rows.append(((i, 0), Row("修正", a, b, NOTE)))
    pos = {(b.num, b.sub): i for i, a in enumerate(new.articles) if (b := pair.get((a.num, a.sub)))}
    for j, b in enumerate(old.articles):
        if (b.num, b.sub) in o_left and not b.deleted:
            before = [pos[(x.num, x.sub)] for x in old.articles[:j] if (x.num, x.sub) in pos]
            rows.append(((max(before) + 0.5 if before else -0.5, j), Row("刪除", None, b, f"一、本條刪除。\n二、{NOTE}")))
    return [r for _, r in sorted(rows, key=lambda x: x[0])]


def heading(old: Law, new: Law, rows: list[Row]) -> str:
    """依修正條數決定案名：全案修正、部分條文修正、第○條修正。"""
    n = len(rows)
    name = new.title or old.title
    if n * 2 >= max(len(old.articles), 1):
        return f"{name}修正草案條文對照表"
    if n >= 4:
        return f"{name}部分條文修正草案條文對照表"
    labels = "、".join((r.new or r.old).label for r in rows if r.new or r.old)
    return f"{name}{labels}修正草案條文對照表"


def _text(a: Article | None) -> str:
    if a is None:
        return ""
    if a.deleted:
        return f"{a.label}　（刪除）"
    return f"{a.label}" + (f"（{a.title}）" if a.title else "") + "\n" + a.body()


def runs(old: str, new: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
    """回傳（舊文片段, 新文片段），布林值表示是否為差異部分。"""
    o, n = [], []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if a2 > a1:
            o.append((old[a1:a2], op != "equal"))
        if b2 > b1:
            n.append((new[b1:b2], op != "equal"))
    return o, n


def _cells(r: Row):
    o, n = _text(r.old), _text(r.new)
    if r.kind == "修正":
        return runs(o, n) if _ratio(r.new, r.old) >= 0.35 else ([(o, True)], [(n, True)])
    return [(o, r.kind == "刪除")] if o else [], [(n, r.kind == "新增")] if n else []


def to_md(title: str, rows: list[Row]) -> str:
    def cell(rs):
        return "".join(("<u>" + t.replace("\n", "</u><br><u>") + "</u>" if d else t.replace("\n", "<br>")) for t, d in rs).replace("|", "｜").replace("<u></u>", "")
    out = [f"# {title}", "", "| 修正條文 | 現行條文 | 說明 |", "|---|---|---|"]
    for r in rows:
        o, n = _cells(r)
        out.append(f"| {cell(n)} | {cell(o)} | {r.note.replace(chr(10), '<br>')} |")
    return "\n".join(out) + "\n"


def to_html(title: str, rows: list[Row]) -> str:
    def cell(rs):
        return "".join((f"<u>{html.escape(t)}</u>" if d else html.escape(t)) for t, d in rs).replace("\n", "<br>")
    body = "".join(f"<tr><td>{cell(n)}</td><td>{cell(o)}</td><td>{html.escape(r.note).replace(chr(10), '<br>')}</td></tr>"
                   for r in rows for o, n in [_cells(r)])
    return ("<!DOCTYPE html><html lang=\"zh-Hant-TW\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
            f"<title>{html.escape(title)}</title><style>body{{font-family:'BiauKai','DFKai-SB','標楷體',serif;line-height:1.7;margin:2em}}"
            "h1{font-size:1.3em;text-align:center}table{border-collapse:collapse;width:100%;table-layout:fixed}"
            "td,th{border:1px solid #000;padding:.5em;vertical-align:top}@media print{body{margin:0}tr{break-inside:avoid}}</style>"
            f"<h1>{html.escape(title)}</h1><table><tr><th>修正條文</th><th>現行條文</th><th>說明</th></tr>{body}</table></html>")


def to_docx(title: str, rows: list[Row], path: Path) -> None:
    try:
        from docx import Document
        from docx.enum.section import WD_ORIENT
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError as e:
        raise SystemExit("輸出 .docx 需安裝 python-docx：pip install python-docx") from e
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Times New Roman", Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "標楷體")
    s = d.sections[0]
    s.orientation, s.page_width, s.page_height = WD_ORIENT.LANDSCAPE, Cm(29.7), Cm(21)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2)
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r0 = p.add_run(title)
    r0.bold, r0.font.size = True, Pt(16)
    t = d.add_table(rows=1, cols=3)
    t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, ("修正條文", "現行條文", "說明")):
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraphs[0].add_run(h).bold = True
    tr = t.rows[0]._tr.get_or_add_trPr()
    tr.append(tr.makeelement(qn("w:tblHeader"), {}))

    def fill(cell, rs):
        para = cell.paragraphs[0]
        for text, diff in rs:
            for i, part in enumerate(text.split("\n")):
                if i:
                    para = cell.add_paragraph()
                if part:
                    para.add_run(part).underline = diff
    for r in rows:
        o, n = _cells(r)
        cells = t.add_row().cells
        fill(cells[0], n)
        fill(cells[1], o)
        fill(cells[2], [(r.note, False)])
    d.save(str(path))


def load_charter(path: str | None) -> dict[str, Law]:
    if not path:
        return {}
    law = parse(Path(path).read_text(encoding="utf-8-sig"), path, "charter")
    return {short_name(law.title): law}


def refusal(stops: list) -> str:
    out = [f"⛔ 已攔截，未輸出檔案：{len(stops)} 項違憲疑義、牴觸章程或逾越自治權限。"]
    for f in stops:
        out += [f"  {f.code} {f.article}（第 {f.line} 行）：{f.message}", f"      原文：{f.excerpt}", f"      {f.suggestion}",
                f"      方案：{remedy.brief(f.code, f.excerpt)}"]
    out.append("各方案全文及人工核對表：python -m lawkit gate <法規檔案>。")
    out.append("改寫後重新執行；僅供內部討論者，加上 --draft，標題會註明未通過合憲性檢核。")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lawcompare", description="產生修正條文對照表")
    ap.add_argument("old", help="現行條文檔案")
    ap.add_argument("new", help="修正後條文檔案")
    ap.add_argument("-o", "--output", help="輸出檔（.md、.html、.docx）；未指定時輸出 Markdown 至螢幕")
    ap.add_argument("--charter", help="組織章程檔案；提供後一併檢查有無牴觸章程")
    ap.add_argument("--draft", action="store_true", help="有攔截事項仍輸出，但標題加註未通過合憲性檢核")
    ns = ap.parse_args(argv)
    old, new = (parse(Path(p).read_text(encoding="utf-8-sig"), p) for p in (ns.old, ns.new))
    rows = compare(old, new)
    if not rows:
        print("兩份條文內容相同，無須製作對照表。")
        return 0
    title = heading(old, new, rows)
    stops = blocked(new, load_charter(ns.charter))
    if stops and not ns.draft:
        print(refusal(stops), file=sys.stderr)
        return 2
    if stops:
        title = f"【討論稿：未通過合憲性檢核】{title}"
    if not ns.output:
        print(to_md(title, rows))
        return 0
    out = Path(ns.output)
    if out.suffix == ".docx":
        to_docx(title, rows, out)
    elif out.suffix in (".html", ".htm"):
        out.write_text(to_html(title, rows), encoding="utf-8")
    else:
        out.write_text(to_md(title, rows), encoding="utf-8")
    n = {k: sum(r.kind == k for r in rows) for k in ("修正", "新增", "刪除", "條次變更")}
    print(f"已輸出 {out}：" + "、".join(f"{k} {v} 條" for k, v in n.items() if v))
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
