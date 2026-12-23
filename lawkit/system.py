"""體制選項：將三權總統制範本改為其他體制。

各體制之替換檔（systems/*.md）只替換既有條文，不增刪條次，
使其他法規對組織章程之引用維持有效。替換檔本身亦可供人工或 AI 直接閱讀套用。
"""
from __future__ import annotations

import re

SYSTEMS = {
    "presidential": ("A", "三權總統制", ""),
    "two-branch": ("B", "兩權制加臨時評議", "two-branch.md"),
    "cabinet": ("C", "議會內閣制", "cabinet.md"),
    "hybrid": ("D", "混合制", "hybrid.md"),
    "assembly": ("E", "理監事制", "assembly.md"),
    "federal": ("F", "多校區聯邦制", "federal.md"),
    "semi-presidential": ("G", "半總統制", "semi-presidential.md"),
}
UNION = "federal-union.md"  # 聯邦制之總章程，為完整法規而非替換檔
UNION_OUT = "00-union-charter.md"
DIVISION = "federal-division"  # 聯邦制之學制版：先套用 federal.md，再套用本檔
DIVISION_FILE = "federal-division.md"

NAMES = {
    "組織章程": "charter",
    "法規標準法": "standards",
    "行政中心組織法": "organization",
    "學生議會議事程序法": "council-procedure",
    "選舉罷免法": "election",
    "評議程序法": "adjudication",
    "財務法": "finance",
    "重大災害期間自治事務應變特別條例": "special",
    "活動經費補助辦法": "order",
    "學生議會組織法": "council-organization",
    "學生代表產生法": "representative",
    "資訊公開及個人資料保護法": "information",
    "職務移交通則": "handover",
    "行政中心處務規程": "office-rules",
    "器材借用辦法": "equipment",
    "對外事務及重大事件處理法": "external",
    "違規行為處理法": "violation",
    "學生權益案件處理通則": "rights",
}

_KEYS = {**NAMES, "總章程": "union"}  # 總章程為獨立文件，不列入各體制共通之法規

_NUM = r"[一二三四五六七八九十百]+"
_ART = re.compile(rf"^### (第{_NUM}條)（.+?）[ \t]*$", re.M)
_CHAP = re.compile(rf"^#{{2,3}} (第{_NUM}章) .+$", re.M)


class Overlay:
    def __init__(self, text: str):
        text = re.sub(r"<!--(?! lawlint).*?-->", "", text, flags=re.S)
        self.words: list[tuple[list[str], str, str]] = []
        self.articles: dict[str, dict[str, str]] = {}
        self.chapters: dict[str, dict[str, str]] = {}
        for part in re.split(r"^## ", text, flags=re.M)[1:]:
            head, _, body = part.partition("\n")
            head = head.strip()
            if head == "用詞替換":
                self._table(body)
            elif head in _KEYS:
                self._law(_KEYS[head], body)

    def _table(self, body: str) -> None:
        for line in body.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) != 3 or cells[0] in ("適用法規", "") or set(cells[0]) <= {"-", ":"}:
                continue
            scope = list(NAMES.values()) if cells[0] == "全部" else [_KEYS[n] for n in cells[0].split("、")]
            self.words.append((scope, cells[1], cells[2]))

    def _law(self, key: str, body: str) -> None:
        arts, chaps = self.articles.setdefault(key, {}), self.chapters.setdefault(key, {})
        for block in re.split(r"^(?=### )", body, flags=re.M):
            a, c = _ART.match(block), _CHAP.match(block)
            if a:
                arts[a.group(1)] = block.strip()
            elif c:
                chaps[c.group(1)] = "## " + c.group(0).lstrip("# ")
            elif block.startswith("### "):
                raise ValueError(f"無法辨識的標題：{block.splitlines()[0]}")

    def apply(self, key: str, text: str) -> str:
        """先替換用詞，再以替換條文取代同條次之條文。"""
        for scope, old, new in self.words:
            if key in scope:
                text = text.replace(old, new)
        for label, block in self.articles.get(key, {}).items():
            pat = re.compile(rf"^### {label}（.*?(?=^#{{2,3}} |\Z)", re.M | re.S)
            text, n = pat.subn(lambda _: block + "\n\n", text, count=1)
            if n != 1:
                raise ValueError(f"{key} 無 {label}，替換檔不得增加條次")
        for label, head in self.chapters.get(key, {}).items():
            text, n = re.subn(rf"^## {label} .*$", lambda _: head, text, count=1, flags=re.M)
            if n != 1:
                raise ValueError(f"{key} 無 {label}")
        return text.rstrip() + "\n"
