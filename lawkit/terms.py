#!/usr/bin/env python3
"""術語查詢連結：把公文或裁判用語轉成官方網站的查詢網址。

可單獨執行，不需安裝套件：
    python terms.py                      # 列出網站
    python terms.py 失所附麗 備查           # 各網站查詢該詞的網址
    python terms.py 備查 --for 公文
    python terms.py 舉證責任 --open        # 用瀏覽器開啟最適合的一個網站

程式只產生網址，不連網、不抓取內容，也不保證該網站收錄這個詞。查詢時不要輸入姓名、學號或案情。
"""
from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from typing import NamedTuple
from urllib.parse import quote


class Site(NamedTuple):
    name: str
    owner: str
    uses: tuple[str, ...]  # 裁判、公文
    home: str
    search: str  # 以 {} 代入詞語；空白表示只能由首頁查詢或閱讀
    note: str


SITES = (
    Site("裁判書用語辭典", "司法院", ("裁判",), "https://terms.judicial.gov.tw/", "https://terms.judicial.gov.tw/List.aspx?SYS=&TXT={}", "裁判用語的白話解釋，分民事、刑事、行政、家事"),
    Site("裁判通俗化用語彙整表", "司法院", ("裁判",), "https://www.judicial.gov.tw/tw/cp-2007-163353-1c72c-1.html", "", "二百三十八項艱澀用語及白話寫法對照"),
    Site("裁判書系統", "司法院", ("裁判",), "https://judgment.judicial.gov.tw/FJUD/default.aspx", "", "查法院實際怎麼寫；於檢索字詞欄輸入"),
    Site("雙語詞彙查詢", "司法院", ("裁判",), "https://www.judicial.gov.tw/tw/lp-158-1.html", "", "司法用語中英對照"),
    Site("文書處理手冊", "行政院", ("公文",), "https://www.ey.gov.tw/Page/F0CD366C64B5A15C/ecb75289-a85d-45be-9fb0-0fa64c302b54", "", "第十八點為公文用語；附錄有統一用字表、統一用語表、數字使用原則及公文作法舉例"),
    Site("公文撰作解析：常見公文用語", "國家文官學院", ("公文",), "https://ws.csptc.gov.tw/001/upload/ebook/%E5%85%AC%E6%96%87%E6%92%B0%E4%BD%9C%E8%A7%A3%E6%9E%90/odbook/files/basic-html/page110.html", "", "起首語、稱謂語、准駁語、期望語等十一類，一頁看完"),
    Site("樂詞網：一般公文用語", "國家教育研究院", ("公文",), "https://terms.naer.edu.tw/search/?&filter_bool=and&filter_term=%27%E4%B8%80%E8%88%AC%E5%85%AC%E6%96%87%E7%94%A8%E8%AA%9E%27&filter_field=subcategory_3.raw&filter_op=term&tabaction=browse", "", "公文用語清單，附英文"),
    Site("樂詞網", "國家教育研究院", ("公文", "裁判"), "https://terms.naer.edu.tw/", "https://terms.naer.edu.tw/search/?query_term={}&query_field=title&query_op=&match_type=phrase", "學術名詞及雙語詞彙，含法律學名詞"),
    Site("重編國語辭典修訂本", "教育部", ("公文", "裁判"), "https://dict.revised.moe.edu.tw/", "https://dict.revised.moe.edu.tw/search.jsp?md=1&word={}", "一般詞義、讀音及公文用詞"),
)
USES = ("公文", "裁判")


def sites(use: str = "") -> list[Site]:
    return [s for s in SITES if not use or use in s.uses]


def links(word: str, use: str = "") -> list[tuple[Site, str]]:
    """可直接查詢該詞之網站；依 SITES 順序，最適合者在前。"""
    w = quote(word.strip(), safe="")
    # 公文用語以國語辭典收錄較多，置於樂詞網之前
    found = [(s, s.search.format(w)) for s in sites(use) if s.search]
    return sorted(found, key=lambda x: x[0].owner != "教育部") if use == "公文" else found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="term", description="產生公文及裁判用語之官方網站查詢連結")
    ap.add_argument("words", nargs="*", help="要查的詞；省略時列出網站")
    ap.add_argument("--for", dest="use", choices=USES, default="", help="只列公文或裁判適用之網站")
    ap.add_argument("--open", action="store_true", help="用瀏覽器開啟；每個詞開啟最適合的一個網站")
    ap.add_argument("--json", action="store_true", help="以 JSON 輸出")
    ns = ap.parse_args(argv)
    words = list(dict.fromkeys(w.strip() for w in ns.words if w.strip()))
    if ns.open and not words:
        ap.error("--open 須指定要查的詞")
    if ns.json:
        data = {w: [{"site": s.name, "owner": s.owner, "url": u} for s, u in links(w, ns.use)] for w in words} if words else [
            {"site": s.name, "owner": s.owner, "for": list(s.uses), "url": s.home, "note": s.note} for s in sites(ns.use)]
        print(json.dumps(data, ensure_ascii=False, indent=2))
    elif words:
        for w in words:
            print(f"■ {w}")
            for s, u in links(w, ns.use):
                print(f"  {s.name}（{s.owner}）\n    {u}")
        print("\n各網站不一定收錄。查到的解釋是國家訴訟或政府公文的用法；會內法規另有定義者，以會內法規為準。")
    else:
        for s in sites(ns.use):
            print(f"■ {s.name}（{s.owner}）　{'、'.join(s.uses)}\n  {s.note}\n  {s.home}")
    if ns.open:
        for w in words:
            webbrowser.open(links(w, ns.use)[0][1])
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
