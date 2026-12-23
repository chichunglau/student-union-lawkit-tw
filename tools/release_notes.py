#!/usr/bin/env python3
"""由 CHANGELOG.md 取出指定版本之說明，並附上技能壓縮檔對照表。"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    ("tw-sa-law-planner", "不確定要寫哪一種，先做規劃"),
    ("tw-sa-charter", "學生會章程，含七種體制"),
    ("tw-sa-legislation-standards", "法規標準法、資訊公開及個資、職務移交、違規行為處理"),
    ("tw-sa-organization-act", "組織法、對外事務及重大事件處理法，附治理問題推演"),
    ("tw-sa-procedure-act", "議事、選舉罷免、學生代表、評議程序"),
    ("tw-sa-finance-act", "會費、預算、決算、核銷"),
    ("tw-sa-special-act", "特別法、特別條例"),
    ("tw-sa-subordinate-regulation", "辦法、細則、規則"),
    ("tw-sa-amendment", "修正案及條文對照表"),
    ("tw-sa-crisis-drill", "憲政危機推演：斷點體檢、逐日時間表、處置及修法方案"),
    ("tw-sa-rights-case", "學權案件經手：分流、申訴末日、受理通知、轉送函及結案通知"),
    ("tw-sa-law-review", "審查現有條文，含防違憲關卡及修改方案"),
    ("tw-sa-official-document", "函、公告、開會通知單、簽、令、會議紀錄"),
    ("tw-sa-judgment", "評議決定書、裁定書"),
    ("student-union-lawkit-tw", "全部內容：技能、範本及檢核程式"),
]


INTRO = """協助臺灣的學生會、學生議會及評議委員會，用 AI 撰寫只有一種解釋的法規。適用大學、專科學校及高級中等學校。

「過半數同意」是議員總額的一半，還是出席議員的一半？會長收到法案後不公布也不退回，接下來怎麼辦？學生自治的爭議，多半來自條文沒寫清楚。本工具包提供撰寫技能、可直接改用的範本，以及找出灰色地帶並攔截違憲疑義的檢核程式。

可用於 Claude、ChatGPT、Gemini、Copilot、Cursor 及其他 AI 工具。完整說明見 [README](https://github.com/chichunglau/student-union-lawkit-tw#readme)。"""


def notes(tag: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(tag.lstrip('v'))}[^\d\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        raise SystemExit(f"CHANGELOG.md 沒有 {tag} 的說明，請先補上。")
    rows = "\n".join(f"| `{n}.zip` | {d} |" for n, d in FILES)
    return (f"{INTRO}\n\n## 這一版包含\n\n{m.group(1).strip()}\n\n## 下載哪一個\n\n| 檔案 | 用途 |\n|---|---|\n{rows}\n\n"
            "每個 `tw-sa` 開頭的壓縮檔都可單獨使用，直接上傳至支援技能的 AI 平台，不必解壓縮。"
            "只用聊天視窗者不需下載，請複製 `prompts/compact.md` 全文。\n\n"
            "範本為可運作的預設值，不是法律意見；提案前請確認貴校規定並經人工審查。\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(notes(sys.argv[1]))
