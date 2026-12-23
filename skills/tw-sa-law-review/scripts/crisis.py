#!/usr/bin/env python3
"""crisis：憲政危機推演。

把法規整理成「機關與期限對照表」，假設有人不做、不能做、不承認或有兩人自稱，
檢查有沒有人接手（check），並依情境排出逐日時間表（run）。

可單獨執行，不需安裝套件：
    python crisis.py list
    python crisis.py check
    python crisis.py run 1 --start 116-05-18 --seats 21 --stance 會長=拒絕
    python crisis.py table --blank -o 對照表.md      # 填入貴會法規後以 --table 指定

程式只依對照表計算日期及找出缺口，不判斷誰對誰錯，也不修改法規檔案。
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

try:
    from . import deadline, remedy
except ImportError:  # 於技能資料夾單獨執行
    import deadline  # type: ignore
    import remedy  # type: ignore

NOTE = ("本推演依對照表所列期限計算，未計入國定假日；程式不知道實際發生什麼事，也不判斷誰對誰錯。"
        "結果不是法律意見，條文有無牴觸章程由貴會評議機關決定。對照表填錯，推演就會跟著錯。")

# ---------------------------------------------------------------------------
# 對照表
# ---------------------------------------------------------------------------
HEAD = ("代號", "事項", "負責機關", "起算點", "期限（日）", "依據", "不作為時", "接手期限（日）", "接手依據")
HEAD_ORG = ("機關", "不能行使職權時", "依據", "兩人自稱時由誰認定", "認定依據", "不服從決定時", "處理依據")
HEAD_JUDGE = ("裁判機關", "主席由誰擔任", "成員來源及人數", "開會人數", "議決人數", "依據")

GUIDE = """填寫方式：

- 「起算點」是另一列的代號時，表示要等那一件事完成；其他文字視為事件。
- 「期限」填日數；任期屆滿前若干日填負數，例如 -14。法規沒有規定就留白，不要自己補上。
- 「不作為時」四種寫法：接手機關的名稱，做的事不同時寫成 `機關：做什麼`；`→代號`，表示接著適用另一列；`自動：效果`，表示逾期後依規定當然發生的效果；`不設：理由`，表示刻意不設接手人。沒有規定就留白。
- 「成員來源及人數」寫成 `會長3、學生議會3`；須經另一機關同意、抽籤或選舉產生者，把方式一併寫出，例如 `會長提名並經學生議會同意7`。
- 「開會人數」「議決人數」寫 `2/3`、`1/2`、`過半數` 或人數；議決人數以出席者計算。
"""

_DUTIES = """
公告結果|公告選舉結果|選舉委員會|投票日|3|選舉罷免法第二十九條第一項|評議委員會|3|選舉罷免法第二十九條第三項
發證書|發給當選證明書|選舉委員會|公告結果|7|選舉罷免法第二十九條第二項|自動：結果公告與當選證明書有同一效力||選舉罷免法第二十九條第二項
聲請評議|就選舉結果聲請評議|不服之候選人|公告結果|7|選舉罷免法第三十七條第一項|自動：逾期不得再爭執選舉結果||評議程序法第六條第一項第二款
通知缺額|通知評議委員人數不足|評議委員會|迴避事由發生|3|評議程序法第十條第一項|當事人|0|評議程序法第十條第一項
提名臨時|提名臨時評議委員|會長|通知缺額|7|評議程序法第十條第二項|另一提名人|3|評議程序法第十條第三項
同意臨時|同意臨時評議委員|學生議會|提名臨時|7|組織章程第二十二條第五項|自動：逾期未議決，視為同意||組織章程第二十二條第六項
決定爭議|決定選舉爭議|評議委員會|聲請評議|14|選舉罷免法第四十條第一項|自動：不停止當選人就任，也不延長前任任期||選舉罷免法第四十條第四項
提名評委|提名評議委員|會長|評議委員出缺|30|組織章程第二十九條第四項|議長|14|組織章程第二十九條第四項
提名選委|提名選舉委員|會長|選舉委員出缺|14|組織章程第三十一條第五項|議長|14|組織章程第三十一條第八項
同意選委|同意出缺後提名之選舉委員|學生議會|提名選委|7|組織章程第二十二條第五項|自動：逾期未議決，視為同意||組織章程第二十二條第六項
議會同意|議決其他人事同意案|學生議會|收受提名|30|組織章程第二十二條第五項|自動：逾期未議決，視為同意||組織章程第二十二條第六項
送交文本|將議決文本送交會長|議長|議會通過|5|組織章程第二十五條第一項|→副議長代辦||
公布|公布或送請覆議|會長|送交文本|10|組織章程第二十五條第二項|→代公布||
代公布|代為公布|議長|會長逾期|3|組織章程第二十五條第三項|→副議長代辦||
副議長代辦|代議長辦理逾期事項|副議長|議長逾期|7|組織章程第十九條第五項|議員連署推派之人：代副議長辦理|0|組織章程第十九條第五項
覆議|議決覆議案|學生議會|收受覆議案|21|組織章程第二十五條第四項|自動：原決議失其效力||組織章程第二十五條第五項
召開臨時會|召開臨時會|議長|收受請求|14|組織章程第二十一條第二項|→副議長召開||
副議長召開|召開臨時會|副議長|議長逾期|7|組織章程第二十一條第三項|議員連署推派之人|0|組織章程第二十一條第三項
補選議長|補選議長|學生議會|議長出缺|14|組織章程第十九條第三項|議員連署推派之人：召集補選議長之會議|0|組織章程第二十一條第三項
補選會長|完成會長補選|選舉委員會|會長及副會長均出缺|45|組織章程第十五條第三項第一款|自動：議長繼續代行會長職權||組織章程第十五條第三項第一款
清冊初稿|送交移交清冊初稿|前任會長|任期屆滿|-14|職務移交通則第四條第一項|監交人：通知學生議會及接收人|3|職務移交通則第四條第二項
移交|完成移交|前任會長|離職|7|職務移交通則第五條|→催告||
催告|依催告補行移交|前任會長|監交人催告|7|職務移交通則第十二條第一項|→代為移交||
代為移交|會同清點並代為移交|監交人|催告期滿|7|職務移交通則第十二條第五項|學生議會推派之議員|7|職務移交通則第十二條第七項
變更印鑑|變更金融帳戶印鑑|新任會長|就任|14|財務法第二十一條第三項|自動：前任自離職之日起不得提款||職務移交通則第七條第二項
受理|決定受理或不受理|評議委員會|聲請文件齊全|7|評議程序法第七條|不設：裁判不能由其他機關代作||
審理|作成評議決定|評議委員會|受理|45|評議程序法第二十條第一項|不設：裁判不能由其他機關代作||
送達|送達並公告決定書|評議委員會|審理|7|評議程序法第二十三條第一項|不設：裁判不能由其他機關代作||
終結公告|公告未作成決定之終結事由|評議委員會|案件終結|7|評議程序法第十八條第三項|不設：裁判不能由其他機關代作||
依決定辦理|依決定書主文辦理|受拘束之機關|決定書送達|14|評議程序法第二十一條第一項第二款|→通知改正||
通知改正|定期限通知改正|學生議會|聲請人請求|7|評議程序法第二十四條第一項|→自為決定||
自為決定|自為該機關應為之決定|評議委員會|聲請人再聲請|14|評議程序法第二十四條第二項|不設：裁判不能由其他機關代作||
"""

_ORGANS = """
會長|副會長代理或繼任；副會長亦不能者，由秘書長代理|組織章程第十四條第一項、第十五條第一項|選舉委員會公告之當選人；仍有爭議者，由評議委員會決定|選舉罷免法第二十九條第二項、第四十條第四項|學生議會提出彈劾，會員得連署罷免|組織章程第二十七條第一項、第三十二條第一項
議長|副議長代理；出缺者補選|組織章程第十九條第三項|學生議會選舉紀錄；仍有爭議者，由評議委員會決定|組織章程第十九條第一項、第二十八條第二項|副議長接手辦理|組織章程第十九條第五項
學生議會|議員未達應選名額二分之一者，補選；同意案逾期視為同意|組織章程第十八條第六項、第二十二條第六項|選舉委員會公告之當選人|選舉罷免法第二十九條第一項|評議委員會通知改正後，自為決定；預算及法律案除外|評議程序法第二十四條第二項
評議委員會|原任續行職務；人數不足者，任命臨時評議委員|組織章程第二十九條第三項、第八項|經學生議會同意之名單|組織章程第二十九條第一項|當事人聲請迴避或重行評議|評議程序法第九條第一項、第二十五條第一項
選舉委員會|原任續行職務；出缺者重新提名，逾期由另一提名人提名|組織章程第三十一條第三項、第八項|經學生議會同意之名單|組織章程第三十一條第二項|評議委員會宣告投票或當選無效；逾期不公告者，代為公告|選舉罷免法第三十八條、第二十九條第三項
"""

_JUDGES = """
評議委員會|委員互選|會長提名並經學生議會同意7|2/3|過半數|組織章程第二十九條第一項、第三十條第一項
選舉委員會|委員互選|會長提名並經學生議會同意3、議長提名並經學生議會同意2|2/3|過半數|組織章程第三十一條第二項、選舉罷免法第六條第一項
"""

# 各體制與三權總統制不同之列；空字串表示該體制沒有這一步
_WORDS = {"two-branch": [("評議委員會", "評議小組")], "assembly": [("評議委員會", "監事會"), ("評議委員", "監事"), ("學生議會", "會員代表大會"), ("議員", "會員代表")],
          "federal": [("會長", "分會長"), ("副分會長", "副分會長")]}
_DIFF: dict[str, dict[str, str]] = {
    "two-branch": {
        "抽籤組成": "抽籤組成|抽籤組成評議小組|收件機關|聲請文件齊全|3|組織章程第二十九條第三項|學生議會推派之議員|3|評議程序法第十條第四項",
        "通知缺額": "通知缺額|通知收件機關成員迴避|評議小組|迴避事由發生|0|評議程序法第十條第一項|其他成員|0|評議程序法第十條第一項",
        "提名臨時": "提名臨時|抽籤遞補成員|收件機關|通知缺額|1|評議程序法第十條第二項|學生議會推派之議員|3|評議程序法第十條第四項",
        "受理": "受理|決定受理或不受理|評議小組|抽籤組成|7|評議程序法第七條第一項|不設：裁判不能由其他機關代作||",
        "同意臨時": "", "提名評委": ""},
    "cabinet": {
        "公布": "公布|公布議決文本|會長|送交文本|10|組織章程第二十五條第三項|→代公布||",
        "代公布": "代公布|代為公布|議長|會長逾期|3|組織章程第二十五條第六項|→副議長代辦||",
        "變更印鑑": "變更印鑑|變更金融帳戶印鑑|新任執行長|就任|14|財務法第二十一條第三項|自動：前任自離職之日起不得提款||職務移交通則第七條第二項"},
    "assembly": {
        "提名評委": "提名評委|補選監事|會員代表大會|監事出缺|45|組織章程第二十九條第三項|會員代表連署推派之人：召集補選監事之會議|0|組織章程第二十一條第三項"},
}
_DIFF_ORG: dict[str, dict[str, str]] = {
    "two-branch": {
        "評議委員會": "評議小組|成員迴避或拒絕者，抽籤遞補；名冊人數不足者，自會員中抽籤|組織章程第二十九條第三項、第四項|公開抽籤紀錄|組織章程第二十九條第三項|當事人聲請迴避或重行評議|評議程序法第九條第一項、第二十五條第一項"},
    "cabinet": {
        "執行長": "執行長|原任副執行長看守；議長召開會議重新選舉|組織章程第十五條第七項、第八項|學生議會選舉紀錄|組織章程第十二條第四項|學生議會提出不信任案，並同時選出繼任人|組織章程第二十七條第五項"},
    "semi-presidential": {
        "執行長": "執行長|代理人代理；會長於十四日內提名繼任人選|組織章程第十四條第二項、第十五條第七項|經學生議會同意之任命文件|組織章程第十二條第四項|學生議會提出不信任案|組織章程第二十七條第五項"},
    "assembly": {
        "評議委員會": "監事會|任期屆滿者續行職務；人數不足者，補選或任命臨時監事|組織章程第二十九條第二項、第三項、第六項|會員代表大會選舉紀錄|組織章程第二十九條第一項|當事人聲請迴避或重行評議|評議程序法第九條第一項、第二十五條第一項"},
}
_DIFF_JUDGE: dict[str, str] = {
    "two-branch": """評議小組|成員互選|抽籤3|3|2|組織章程第二十九條第三項、第三十條第一項
選舉委員會|委員互選|會長提名並經學生議會同意3、議長提名並經學生議會同意2|2/3|過半數|組織章程第三十一條第二項、選舉罷免法第六條第一項""",
    "assembly": """監事會|監事互選|會員代表大會選舉5|2/3|過半數|組織章程第二十九條第一項、第三十條第一項
選舉委員會|委員互選|會長提名並經會員代表大會同意3、議長提名並經會員代表大會同意2|2/3|過半數|組織章程第三十一條第二項、選舉罷免法第六條第一項""",
}


@dataclass
class Duty:
    code: str
    act: str
    organ: str
    start: str
    days: int | None
    basis: str
    fallback: str
    fdays: int | None
    fbasis: str


@dataclass
class Table:
    duties: dict[str, Duty] = field(default_factory=dict)
    organs: list[tuple[str, ...]] = field(default_factory=list)
    judges: list[tuple[str, ...]] = field(default_factory=list)
    clashes: list[tuple[Duty, Duty]] = field(default_factory=list)  # 同一事項有二種規定
    custom: bool = False  # 使用者自行填寫；範本之條次不得當成貴會的規定

    def add(self, d: Duty) -> None:
        old = self.duties.get(d.code)
        if old and (old.organ, old.days, old.fallback, old.fdays) != (d.organ, d.days, d.fallback, d.fdays):
            self.clashes.append((old, d))
        self.duties.setdefault(d.code, d)


def _num(s: str) -> int | None:
    s = s.strip().replace("日", "")
    return int(s) if re.fullmatch(r"-?\d+", s) else None


def _duty(cells: list[str]) -> Duty:
    c = [x.strip() for x in cells] + [""] * (len(HEAD) - len(cells))
    blank = lambda x: "" if x in ("無", "—", "-", "－") else x
    return Duty(c[0], c[1], c[2], c[3], _num(c[4]), blank(c[5]), blank(c[6]), _num(c[7]), blank(c[8]))


def builtin(system: str = "presidential") -> Table:
    """本專案範本之對照表。"""
    t = Table()
    base = "federal" if system == "federal-division" else system
    diff, words = _DIFF.get(base, {}), _WORDS.get(base, [])

    def rename(line: str) -> str:
        if base == "federal":
            return re.sub(r"(?<!分)會長", "分會長", line)
        for old, new in words:
            line = line.replace(old, new)
        return line

    seen = set()
    for line in _DUTIES.strip().splitlines():
        code = line.split("|")[0]
        seen.add(code)
        if code in diff and not diff[code]:
            continue
        t.add(_duty((diff[code] if code in diff else rename(line)).split("|")))
    for code, line in diff.items():
        if code not in seen and line:
            t.add(_duty(line.split("|")))
    od = _DIFF_ORG.get(base, {})
    for line in _ORGANS.strip().splitlines():
        key = line.split("|")[0]
        row = od.get(key, rename(line))
        t.organs.append(tuple(row.split("|")))
    t.organs[1:1] = [tuple(v.split("|")) for k, v in od.items() if k == "執行長"]
    t.judges = [tuple(x.split("|")) for x in (_DIFF_JUDGE[base] if base in _DIFF_JUDGE else rename(_JUDGES)).strip().splitlines()]
    return t


def load(text: str) -> Table:
    """讀取使用者填寫之對照表（Markdown 表格）。"""
    t, mode = Table(custom=True), ""
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] == HEAD[0]:
            mode = "duty"
        elif cells[0] == HEAD_ORG[0]:
            mode = "organ"
        elif cells[0] == HEAD_JUDGE[0]:
            mode = "judge"
        elif set("".join(cells)) <= set("-: ") or not cells[0]:
            continue
        elif mode == "duty":
            t.add(_duty(cells))
        elif mode == "organ":
            t.organs.append(tuple((cells + [""] * 7)[:7]))
        elif mode == "judge":
            t.judges.append(tuple((cells + [""] * 6)[:6]))
    if not t.duties:
        raise SystemExit("對照表沒有任何「代號」列；請先以 crisis table --blank 產生空白表。")
    return t


def dump(t: Table, blank: bool = False) -> str:
    """輸出對照表；blank 時保留代號及事項，其餘留白供填寫。"""
    row = lambda c: "| " + " | ".join(str(x) for x in c) + " |"
    s = lambda n: "" if n is None else n
    out = ["# 機關與期限對照表", "", GUIDE, "## 一、應做的事", "", row(HEAD), "|" + "---|" * len(HEAD)]
    out += [row((d.code, d.act, *([""] * 7))) if blank else row((d.code, d.act, d.organ, d.start, s(d.days), d.basis, d.fallback, s(d.fdays), d.fbasis)) for d in t.duties.values()]
    out += ["", "## 二、機關", "", row(HEAD_ORG), "|" + "---|" * len(HEAD_ORG)]
    out += [row((o[0], *([""] * 6))) if blank else row(o) for o in t.organs]
    out += ["", "## 三、裁判機關", "", row(HEAD_JUDGE), "|" + "---|" * len(HEAD_JUDGE)]
    out += [row((j[0], *([""] * 5))) if blank else row(j) for j in t.judges]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# 斷點體檢
# ---------------------------------------------------------------------------
def need(n: int, rule: str) -> int:
    """依門檻計算人數：2/3 → 無條件進位；過半數 → 超過二分之一。"""
    rule = rule.strip()
    if "過半" in rule:
        return n // 2 + 1
    m = re.search(r"(\d+)\s*/\s*(\d+)", rule)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        return -(-n * a // b)
    return _num(rule) or n


def blocs(members: str, quorum: str, votes: str) -> tuple[int, list[tuple[str, int, bool, bool]]]:
    """各單一來源之人數，能否單獨開會並議決、能否以缺席使其開不成會。"""
    got: dict[str, int] = {}
    neutral = 0
    for who, n in re.findall(r"([^、，,；\d（）()]+?)\s*(\d+)", members):
        if re.search(r"同意|抽籤|選舉|互推|共同", who):
            neutral += int(n)
        else:
            key = re.sub(r"(?:提名|推派|推舉|派任|指派|任命|指定)?(?:之)?(?:臨時|常任|當然)?(?:評議|選舉)?(?:委員)?$", "", who.strip()) or who.strip()
            got[key] = got.get(key, 0) + int(n)
    total = neutral + sum(got.values())
    q = need(total, quorum)
    return total, [(k, n, n >= q and n >= need(max(n, q), votes), total - n < q) for k, n in got.items()]


@dataclass
class Flag:
    code: str
    where: str
    text: str


def _cycle(t: Table) -> list[list[str]]:
    """起算點互為前提之循環。"""
    out, done = [], set()
    for code in t.duties:
        path, cur = [], code
        while cur in t.duties and cur not in path:
            path.append(cur)
            cur = t.duties[cur].start
        if cur in path:
            loop = path[path.index(cur):]
            if frozenset(loop) not in done:
                done.add(frozenset(loop))
                out.append(loop)
    return out


def check(t: Table) -> tuple[list[Flag], list[Flag]]:
    """回傳（缺口，刻意不設接手人之剩餘風險）。"""
    flags, rest = [], []
    for d in t.duties.values():
        where = f"{d.code}（{d.organ or '未填負責機關'}）"
        if not d.organ:
            flags.append(Flag("B901", where, f"「{d.act}」沒有寫由誰負責"))
            continue
        if d.days is None:
            flags.append(Flag("B902", where, f"「{d.act}」沒有期限，無法判斷何時算不作為"))
        if d.fallback.startswith("不設"):
            rest.append(Flag("", where, f"「{d.act}」刻意不設接手人：{d.fallback.partition('：')[2] or '未寫理由'}"))
        elif d.fallback.startswith("→"):
            nxt = d.fallback[1:].strip()
            if nxt not in t.duties:
                flags.append(Flag("B901", where, f"「{d.act}」指向「{nxt}」，但對照表沒有這一列"))
        elif not d.fallback:
            flags.append(Flag("B901", where, f"{d.organ}不「{d.act}」時，沒有人接手，也沒有寫逾期的效果"))
        elif not d.fallback.startswith("自動"):
            if d.fallback.partition("：")[0] == d.organ:
                flags.append(Flag("B901", where, f"接手的仍是{d.organ}自己"))
            if d.fdays is None:
                flags.append(Flag("B902", where, f"{d.fallback}接手「{d.act}」，沒有期限"))
    for loop in _cycle(t):
        flags.append(Flag("B903", "、".join(loop), "彼此都要等對方先完成：" + "→".join([*loop, loop[0]])))
    for o in t.organs:
        for i, what in ((1, "不能行使職權時由誰代行"), (3, "兩人自稱時由誰認定"), (5, "不服從決定時由誰處理")):
            if o[i] in ("", "無"):
                flags.append(Flag("B901", o[0], f"沒有寫{what}"))
    parties = {o[0] for o in t.organs} | {d.organ for d in t.duties.values()}
    for j in t.judges:
        chair = j[1]
        if any(p and p in chair for p in parties if p != j[0]) and not re.search(r"互選|互推|抽籤|同意", chair):
            flags.append(Flag("B904", j[0], f"主席由{chair}擔任或指派，而{chair}可能就是當事人"))
        total, rows = blocs(j[2], j[3], j[4])
        for who, n, alone, veto in rows:
            if alone:
                flags.append(Flag("B904", j[0], f"共 {total} 人，{who}一方有 {n} 人，單獨出席即可開會（需 {need(total, j[3])} 人）並議決"))
            elif veto:
                flags.append(Flag("B904", j[0], f"共 {total} 人，{who}一方 {n} 人全部缺席，就開不成會（需 {need(total, j[3])} 人）"))
    for a, b in t.clashes:
        diff = "；".join(f"{n}：{x or '未規定'}／{y or '未規定'}" for n, x, y in (("負責機關", a.organ, b.organ), ("期限", a.days, b.days), ("不作為時", a.fallback, b.fallback)) if x != y)
        flags.append(Flag("B905", a.code, f"同一件事有二種規定（{a.basis or '未填依據'}與{b.basis or '未填依據'}）。{diff}"))
    return flags, rest


FLAGS = {"B901": "沒有人接手", "B902": "沒有期限", "B903": "互相等待", "B904": "球員兼裁判", "B905": "條文互撞"}


def check_md(t: Table, title: str) -> str:
    flags, rest = check(t)
    out = [f"# 斷點體檢：{title}", "", f"檢查 {len(t.duties)} 件應做的事、{len(t.organs)} 個機關及 {len(t.judges)} 個裁判機關。**發現 {len(flags)} 處缺口。**", ""]
    if flags:
        out += ["| 種類 | 位置 | 問題 |", "|---|---|---|"] + [f"| {FLAGS[f.code]} | {f.where} | {f.text} |" for f in flags] + [""]
    out += ["## 每個機關的四種狀況", "", "| 機關 | 不做 | 不能做 | 不承認決定 | 兩人自稱 |", "|---|---|---|---|---|"]
    cn = lambda x: x or "**沒有規定**"
    for o in t.organs:
        mine = [d for d in t.duties.values() if d.organ in (o[0], "前任" + o[0], "新任" + o[0])]
        gap = [d.code for d in mine if not d.fallback]
        does = f"{len(mine)} 件，" + (f"**{'、'.join(gap)}沒有人接手**" if gap else "均有接手人或逾期效果") if mine else "未列入對照表"
        if any(d.fallback.startswith("不設") for d in mine):
            does = does.replace("均有接手人或逾期效果", "部分刻意不設接手人，見下表")
        out.append(f"| {o[0]} | {does} | {cn(o[1])} | {cn(o[5])} | {cn(o[3])} |")
    if rest:
        out += ["", "## 刻意不設接手人", "", "| 位置 | 說明 |", "|---|---|"] + [f"| {f.where} | {f.text} |" for f in rest]
    items = {f.code: (f.where, f.code, FLAGS[f.code], f.text) for f in reversed(flags)}
    if items:
        out += ["", *remedy.sheet([items[c] for c in sorted(items)])]
    return "\n".join(out + ["", "---", "", NOTE]) + "\n"


# ---------------------------------------------------------------------------
# 情境推演
# ---------------------------------------------------------------------------
STANCES = ("配合", "拖延", "拒絕")
_GROUP = {"副會長": "會長", "秘書長": "會長", "前任會長": "會長", "議長": "學生議會", "副議長": "學生議會", "學生議會推派之議員": "學生議會",
          "監交人": "選舉委員會", "另一提名人": "學生議會"}


@dataclass
class Step:
    code: str
    after: str = "起始"  # 起始、屆滿、就任，或另一步驟之代號
    when: str = ""       # short：評議人數不足時；stop：喊停時；decide：未喊停時


@dataclass
class Law:
    """依規定當然發生的效果，不需任何人行動。"""
    key: str
    after: str
    days: int
    text: str
    basis: str
    when: str = ""
    needs: str = ""                       # 該步驟沒有完成時，改適用 other
    other: tuple[str, str] = ("", "")


@dataclass
class Scenario:
    title: str
    start: str
    default: str
    steps: list[Step | Law]
    stance: dict[str, str]
    today: list[str]
    docs: list[str]
    lesson: str
    before: tuple[str, str, str] | None = None  # 甲步驟須早於乙；第三欄為說明


SCENARIOS: dict[int, Scenario] = {
    1: Scenario("選舉爭議拖進交接期", "投票日", "116-05-18", [
        Step("公告結果"), Step("發證書", "公告結果"), Step("聲請評議", "公告結果"),
        Step("通知缺額", "聲請評議", "short"), Step("提名臨時", "通知缺額|聲請評議", "short"), Step("同意臨時", "提名臨時", "short"),
        Step("決定爭議", "同意臨時|提名臨時|聲請評議", "decide"), Step("終結公告", "喊停", "stop"),
        Step("清冊初稿", "屆滿"), Law("就任", "屆滿", 1, "當選人就任；前任職權當然終止", "選舉罷免法第四十條第四項", needs="公告結果",
                other=("沒有經公告之當選人，視為會長、副會長均出缺，由議長代行會長職權", "組織章程第十五條第四項")), Step("移交", "屆滿"), Step("變更印鑑", "就任")],
        {"會長": "拒絕", "學生議會": "拖延", "評議委員會": "拖延", "選舉委員會": "拖延", "不服之候選人": "拖延"},
        ["選舉委員會公告結果，並發給當選證明書", "把「選舉爭議」和「交接」分成兩張時間表，不互相等待", "評議委員逐一書面確認有無迴避事由；候選人及曾調查本案的人先退出"],
        ["letter-objection　參加評議並保留異議之函", "ruling-provisional　暫時處分裁定書", "notice-closure　案件終結公告"],
        "爭議可以沒有結論，交接不能沒有期限。喊停之後，仍應公告爭點並送交議會修法。",
        ("決定爭議", "就任", "在新任會長就任前決定爭議")),
    2: Scenario("兩個人都說自己是會長", "前任任期屆滿日", "116-07-31", [
        Law("就任", "起始", 1, "當選人就任，憑當選證明書對外行使職權", "選舉罷免法第二十九條第二項"),
        Step("變更印鑑", "就任"), Step("移交", "起始"), Step("受理", "就任"), Step("審理", "受理"), Step("送達", "審理")],
        {"會長": "拒絕", "評議委員會": "拖延", "選舉委員會": "拖延", "新任會長": "配合"},
        ["由選舉委員會重申當選名單，附當選證明書影本", "當日通知學校、金融機構及社群平臺以何人為準", "雙方都不要刪文、換鎖或另開新帳號"],
        ["letter　致學校說明代表人之函", "notice　當選人就任公告", "judgment-conflict　權限爭議決定書"],
        "身分由結果公告決定，不必等評議；評議推翻結果時，才往後生效。"),
    3: Scenario("爭議進行中修改規則", "學生議會通過修正案之日", "116-06-11", [
        Step("送交文本"), Step("公布", "送交文本"), Law("不適用", "起始", 0, "本次選舉、罷免及其爭議，仍適用修正前之規定", "選舉罷免法第二條第二項"),
        Law("施行", "屆滿次日", 30, "交接期間通過之組織、財務、選舉或評議規定，最早於此日施行", "組織章程第四十條第二項"),
        Step("受理", "公布"), Step("審理", "受理"), Step("送達", "審理")],
        {"會長": "配合", "學生議會": "配合", "評議委員會": "拖延"},
        ["在修正案寫明施行日期及不適用於進行中的案件", "把提案人是否為當事人寫進會議紀錄", "草案不得列入現行法規目次"],
        ["minutes　會議紀錄", "notice　草案公告"],
        "可以修，但不能用來贏這一局。"),
    4: Scenario("會長不公布，議會自行公布", "學生議會通過之日", "116-10-13", [Step("送交文本"), Step("公布", "送交文本")],
        {"會長": "拒絕", "學生議會": "拖延"},
        ["議長保存送達會長的證明", "期限屆滿的翌日才由議長公布，不要提早", "公布時載明依據條次及會長收受日期"],
        ["letter　送交議決文本之函", "decree　公布令"],
        "接手的人也可能不做；議長之後還要有副議長及議員。"),
    5: Scenario("已經解職，人卻不走", "請求召開臨時會之日", "116-11-01", [
        Step("召開臨時會"), Step("受理", "召開臨時會"), Step("審理", "受理"), Step("送達", "審理"),
        Law("解職", "送達", 0, "被彈劾人自決定書公告之日起解職；副會長繼任", "組織章程第二十七條第三項"), Step("移交", "解職")],
        {"會長": "拒絕", "學生議會": "拖延", "評議委員會": "拖延", "選舉委員會": "拖延"},
        ["決定書公告當日，由議長通知金融機構停用印鑑", "繼任人公告聯絡窗口", "不搶辦公室，請學校協助更換門禁"],
        ["judgment-annul　決定書格式", "letter　致金融機構或學校之函"],
        "解職自公告生效，不需要本人同意，也不需要本人離開。"),
    6: Scenario("選舉委員會組不成", "選舉委員出缺致不足三人之日", "117-03-01", [
        Step("提名選委"), Step("同意選委", "提名選委"), Law("選舉公告最遲日", "最遲投票日", -40, "五月三十一日投票者，最遲於此日發布選舉公告", "選舉罷免法第十五條第一項")],
        {"會長": "拒絕", "學生議會": "拖延"},
        ["確認剩下幾名委員，不足三人不能開會", "雙方提名人同時提名，不要互相等待", "倒推選舉公告最遲日，寫在提名函上"],
        ["letter　提名函", "notice　補足選舉委員公告"],
        "沒有選務機關，就沒有下一任會長。", ("同意選委", "選舉公告最遲日", "在選舉公告最遲日前補足選舉委員")),
    7: Scenario("會長、副會長及議長同時出缺", "三人均出缺之日", "117-03-01", [
        Law("暫代", "起始", 0, "選舉委員會主任委員代行會長職權，限於辦理選舉及支付已發生之債務", "組織章程第十五條第六項"),
        Step("補選議長"), Law("議長代行", "補選議長", 0, "新議長代行會長職權，議長職務由副議長代理", "組織章程第十五條第五項"), Step("補選會長")],
        {"會長": "拒絕", "學生議會": "拖延", "選舉委員會": "拖延"},
        ["公告目前由誰代行、權限到哪裡", "只付已經發生的債務，不簽新契約", "同時啟動議長補選及會長補選"],
        ["notice　代行職權公告", "meeting　臨時會開會通知單"],
        "代行的人權限要小，期限要短。", ("補選會長", "屆滿", "在任期屆滿前選出新會長")),
    8: Scenario("機關拒不執行評議決定", "決定書送達之日", "116-10-18", [Step("依決定辦理")],
        {"受拘束之機關": "拒絕", "學生議會": "拒絕", "評議委員會": "拖延"},
        ["聲請人以書面請求依決定辦理，保存送達紀錄", "期限屆滿翌日，請求定期限通知改正", "不要另外作成內容相反的決定"],
        ["letter　請求依決定辦理之函", "ruling-provisional　暫時處分裁定書"],
        "最後一步不能還是靠不執行的那個機關。"),
}


@dataclass
class Row:
    day: date
    who: str
    act: str
    basis: str
    result: str


def play(t: Table, no: int, start: date, stance: dict[str, str], term_end: date | None = None, seats: int = 21, present: int | None = None,
         judges: int | None = None, stop: date | None = None) -> dict:
    """依情境計算時間表。"""
    s = SCENARIOS[no]
    if term_end is None:
        term_end = start if s.start.endswith("屆滿日") else date(start.year + (start.month > 7), 7, 31)
    st = dict(s.stance)
    st.update(stance)
    if present is not None and present < need(seats, "1/2") and st.get("學生議會") != "拒絕":
        st["學生議會"] = "流會"
    if present is not None and present < need(seats, "1/3"):
        st["議員連署推派之人"] = "拒絕"
    floor = _min_judges(t)
    short = judges is not None and judges < floor

    def attitude(organ: str) -> str:
        for k in (organ, _GROUP.get(organ, ""), organ.replace("分會長", "會長"), {"監事會": "評議委員會", "評議小組": "評議委員會", "其他成員": "評議委員會", "收件機關": "選舉委員會", "會員代表大會": "學生議會", "會員代表連署推派之人": "議員連署推派之人",
                                                                       "會員代表大會推派之會員代表": "學生議會", "新任執行長": "新任會長"}.get(organ, "")):
            if k in st:
                v = st[k]
                return ("拖延" if organ != "學生議會" and organ != "會員代表大會" else "拒絕") if v == "流會" else v
        g = _GROUP.get(organ.replace("分會長", "會長"), "")
        return st.get(g, "拖延")

    rows: list[Row] = []
    stuck: list[tuple[str, str]] = []
    missing: list[str] = []
    own = (lambda b: f"（範本）{b}") if t.custom else (lambda b: b)
    end: dict[str, date | None] = {"起始": start, "屆滿": term_end, "屆滿次日": term_end + timedelta(days=1), "喊停": stop, "最遲投票日": date(term_end.year, 5, 31)}

    def due(base: date, days: int | None) -> date:
        if days is None:
            return base
        return base + timedelta(days=days) if days <= 0 else deadline.within(base, days)[1]

    def do(code: str, base: date) -> tuple[date | None, bool]:
        """回傳（完成日，是否由機關實際完成）。"""
        d = t.duties[code]
        last = due(base, d.days)
        how = attitude(d.organ)
        if d.days is None and how != "配合":
            rows.append(Row(base, d.organ, f"應{d.act}，但沒有期限", d.basis, "可以一直拖"))
            stuck.append((code, "沒有期限"))
            return None, False
        if how == "配合":
            day = last if (d.days or 0) <= 1 else due(base, 1)
            rows.append(Row(day, d.organ, d.act, d.basis, "完成"))
            return day, True
        if how == "拖延":
            rows.append(Row(last, d.organ, d.act, d.basis, "最後一日才完成"))
            return last, True
        rows.append(Row(last, d.organ, f"未{d.act}", d.basis, "逾期"))
        fb = d.fallback
        if fb.startswith("自動"):
            rows.append(Row(last, "依規定", fb.partition("：")[2], d.fbasis, "當然發生"))
            return last, False
        if fb.startswith("→") and fb[1:].strip() in t.duties:
            return do(fb[1:].strip(), last)
        if fb.startswith("不設") or not fb or fb.startswith("→"):
            why = "刻意不設接手人" if fb.startswith("不設") else "沒有人接手"
            rows.append(Row(last, "—", f"「{d.act}」停在這裡", d.basis, why))
            stuck.append((code, why))
            return None, False
        if d.fdays is None:
            rows.append(Row(last, fb.partition("：")[0], f"可以接手{d.act}，但沒有期限", d.fbasis, "可以一直拖"))
            stuck.append((code, "沒有期限"))
            return None, False
        nxt = due(last, d.fdays)
        fb, _, other = fb.partition("：")
        if attitude(fb) == "拒絕":
            rows.append(Row(nxt, fb, f"也未{other or d.act}", d.fbasis, "接手的人也不做"))
            stuck.append((code, "接手的人也不做"))
            return None, False
        rows.append(Row(nxt, fb, other or f"接手{d.act}", d.fbasis, "完成"))
        return nxt, True

    for x in s.steps:
        if isinstance(x, Step) and x.code not in t.duties and t.custom and not (x.when == "short" and not short or x.when == "stop" and stop is None or x.when == "decide" and stop is not None):
            missing.append(x.code)
        if x.when == "short" and not short or isinstance(x, Step) and x.code not in t.duties or x.when == "stop" and stop is None or x.when == "decide" and stop is not None:
            continue
        key = x.key if isinstance(x, Law) else x.code
        base = next((end[k] for k in x.after.split("|") if k in end), None)
        if base is None:
            end[key] = None
            continue
        if isinstance(x, Law):
            day = base + timedelta(days=x.days)
            text, basis = x.other if x.needs and end.get(x.needs) is None else (x.text, x.basis)
            rows.append(Row(day, "依規定", text, own(basis), "當然發生"))
            end[key] = None if x.needs and end.get(x.needs) is None else day
        elif x.code in t.duties:
            if t.custom and x.after in ("起始", "屆滿", "就任") and end.get(t.duties[x.code].start):
                base = end[t.duties[x.code].start]  # 貴會所定起算點優先於情境預設
            pre = t.duties[x.code].start  # 對照表另有前置步驟，而情境沒有列出
            if pre in t.duties and pre not in end and pre not in {y.code for y in s.steps if isinstance(y, Step)}:
                end[pre], _ = do(pre, base)
                if end[pre] is None:
                    end[key] = None
                    continue
                base = end[pre]
            day, real = do(x.code, base)
            end[key] = None if x.code == "聲請評議" and not real else day
    if stop is not None and no == 1:
        halted = {t.duties[c].basis for c in ("通知缺額", "提名臨時", "同意臨時") if c in t.duties} | {t.duties[c].fbasis for c in ("通知缺額", "提名臨時", "同意臨時") if c in t.duties}
        rows = [r for r in rows if r.day <= stop or r.basis not in halted]  # 喊停之後，不再補足評議人數
        rows.append(Row(stop, "當事人", "停止評議案件，未作成決定", own("評議程序法第十八條第三項"), "喊停"))
        if end.get("終結公告"):
            rows.append(Row(end["終結公告"], "評議委員會", "將所涉條文及爭點送交學生議會，列入第一次常會", own("評議程序法第十八條第四項"), "接續修法"))
    rows.sort(key=lambda r: r.day)
    days = sorted({r.day for r in rows} | {start})
    gap = max(((b - a).days, a, b) for a, b in zip(days, days[1:])) if len(days) > 1 else (0, start, start)
    return {"scenario": s, "rows": rows, "stuck": stuck, "gap": gap, "last": rows[-1].day, "term_end": term_end, "stance": st, "end": end, "short": short, "floor": floor, "missing": missing}


def _min_judges(t: Table) -> int:
    j = next((x for x in t.judges if not x[0].startswith("選舉")), None)
    return 4 if j is None else {"監事會": 3, "評議小組": 3}.get(j[0], 4)


def run_md(t: Table, no: int, r: dict, start: date, seats: int, present: int | None, name: str) -> str:
    s: Scenario = r["scenario"]
    d = lambda x: deadline.roc(x)
    out = [f"# 憲政危機推演 {no}：{s.title}", "", f"規則：{name}。{s.start}：{d(start)}；任期屆滿：{d(r['term_end'])}。", "",
           "各方態度：" + "、".join(f"{k}{v}" for k, v in r["stance"].items()) + "。", ""]
    out += ["## 一、人數", "", f"議員總額 {seats} 人：開會 {need(seats, '1/2')} 人，總額過半數 {need(seats, '過半數')} 人，三分之一連署 {need(seats, '1/3')} 人，三分之二 {need(seats, '2/3')} 人。"
            + (f"實際到場 {present} 人，{'開得成會' if present >= need(seats, '1/2') else '開不成會，須由議會合議的事項一律視為未辦理'}。" if present is not None else ""), ""]
    if r["short"]:
        out += [f"可參與審理的評議人員不足 {r['floor']} 人，先補足人數才能議決。", ""]
    out += ["## 二、時間表", "", "| 日期 | 誰 | 做了什麼 | 依據 | 結果 |", "|---|---|---|---|---|"]
    out += [f"| {d(x.day)} | {x.who} | {x.act} | {x.basis} | {x.result} |" for x in r["rows"]]
    if t.custom:
        out += ["", "標示（範本）者，是本專案範本的規定。貴會法規沒有相同規定時，這個效果不會自動發生，應列為缺口。"]
    if r["missing"]:
        out += ["", f"**對照表沒有下列步驟，未能推演：{'、'.join(r['missing'])}。** 請確認是法規沒有規定，還是漏填。"]
    g, a, b = r["gap"]
    left = (r["term_end"] - r["last"]).days
    halt = [c for c, why in r["stuck"] if why != "刻意不設接手人"]
    out += ["", "## 三、結果", "", (f"- 推演到 {d(r['last'])} 為止，**有 {len(halt)} 個步驟停住，沒有走完。**" if halt else
                                 f"- 全部步驟最遲於 {d(r['last'])} 走完，" + (f"距任期屆滿還有 {left} 日。" if left >= 0 else f"已超過任期屆滿 {-left} 日。")),
            f"- 最長 {g} 日沒有任何動作（{d(a)}至{d(b)}）；這段期間最容易出現傳言，應主動說明進度。"]
    if s.before:
        x, y = (r["end"].get(k) for k in s.before[:2])
        if x and y:
            n = (y - x).days
            out.append(f"- {'來得及' if n >= 0 else '**來不及**'}{s.before[2]}：" + (f"早 {n} 日。" if n > 0 else "同一日。" if n == 0 else f"**晚 {-n} 日**，期限應縮短或提早開始。"))
        elif y:
            out.append("- 評議案件沒有作成決定就結束；爭點仍在，須由議會修法解決。" if r["end"].get("喊停") else f"- **未能{s.before[2]}。**")
    out += [f"- **停在「{t.duties[c].act}」：{why}。**" for c, why in r["stuck"]] or ["- 每一步都有人接手，或有逾期的效果。"]
    out += ["", f"> {s.lesson}", "", "## 四、今天先做", ""] + [f"{i}. {x}。" for i, x in enumerate(s.today, 1)]
    out += ["", "可用的文書（`python -m lawkit new 代號`）：", ""] + [f"- {x}" for x in s.docs]
    items = []
    for c, why in r["stuck"]:
        k = {"沒有期限": "B902", "刻意不設接手人": ""}.get(why, "B901")
        if k:
            items.append((f"{c}（{t.duties[c].organ}）", k, FLAGS[k], f"{t.duties[c].organ}應「{t.duties[c].act}」，但{why}"))
    if items:
        out += ["", "## 五、要補的條文", "", *remedy.sheet(items)]
    return "\n".join(out + ["", "---", "", NOTE]) + "\n"


# ---------------------------------------------------------------------------
# 命令列
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="crisis", description="憲政危機推演：斷點體檢及逐日時間表")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="列出八個情境")

    def common(p):
        p.add_argument("--system", default="presidential", help="使用本專案哪一種體制之範本；預設 presidential")
        p.add_argument("--table", help="貴會自行填寫之對照表（Markdown）；指定後不使用內建範本")
        p.add_argument("-o", "--output", help="寫入檔案")
    p = sub.add_parser("check", help="斷點體檢：找出沒人接手、沒有期限、互相等待、球員兼裁判及條文互撞")
    common(p)
    p = sub.add_parser("table", help="輸出機關與期限對照表")
    p.add_argument("--blank", action="store_true", help="只留代號及事項，供填入貴會法規")
    common(p)
    p = sub.add_parser("run", help="依情境排出逐日時間表")
    p.add_argument("no", type=int, choices=list(SCENARIOS), help="情境編號，見 list")
    p.add_argument("--start", help="起始日，西元或民國，例如 116-05-18；省略時使用示範日期")
    p.add_argument("--term-end", help="任期屆滿日；省略時為起始日之後第一個七月三十一日")
    p.add_argument("--seats", type=int, default=21, help="議員總額，預設 21")
    p.add_argument("--present", type=int, help="實際能到場之議員人數；不足開會人數時，議會視為無法行使職權")
    p.add_argument("--judges", type=int, help="扣除應迴避者後，能參與審理之評議委員人數")
    p.add_argument("--stance", nargs="*", default=[], metavar="機關=態度", help="態度為 配合、拖延、拒絕，例如 會長=拒絕 學生議會=拖延")
    p.add_argument("--stop", help="情境一專用：未作成決定即喊停之日期")
    common(p)
    ns = ap.parse_args(argv)
    if ns.cmd == "list":
        for k, s in SCENARIOS.items():
            print(f"{k}　{s.title}（起始日：{s.start}）")
        return 0
    if ns.table:
        t, name = load(Path(ns.table).read_text(encoding="utf-8-sig")), Path(ns.table).name
    else:
        if ns.system not in SYSTEM_NAMES:
            ap.error("--system 應為：" + "、".join(SYSTEM_NAMES))
        t, name = builtin(ns.system), f"本專案範本（{SYSTEM_NAMES[ns.system]}）"
    code = 0
    if ns.cmd == "check":
        text = check_md(t, name)
        code = 1 if check(t)[0] else 0
    elif ns.cmd == "table":
        text = dump(t, ns.blank)
    else:
        s = SCENARIOS[ns.no]
        stance = {}
        for x in ns.stance:
            k, _, v = x.partition("=")
            if v not in STANCES:
                ap.error(f"「{x}」應寫成 機關=配合、機關=拖延 或 機關=拒絕")
            stance[k] = v
        try:
            start = deadline.parse_date(ns.start or s.default)
            end = deadline.parse_date(ns.term_end) if ns.term_end else None
            stop = deadline.parse_date(ns.stop) if ns.stop else None
        except ValueError:
            ap.error("日期格式應為 2027-05-18 或 116-05-18")
        if stop and ns.no != 1:
            ap.error("--stop 僅適用於情境一")
        if ns.seats < 1 or ns.present is not None and not 0 <= ns.present <= ns.seats:
            ap.error("--seats 應為一以上，--present 不得超過議員總額")
        text = run_md(t, ns.no, play(t, ns.no, start, stance, end, ns.seats, ns.present, ns.judges, stop), start, ns.seats, ns.present, name)
    if ns.output:
        Path(ns.output).write_text(text, encoding="utf-8")
        print(f"已寫入 {ns.output}。")
    else:
        print(text)
    return code


SYSTEM_NAMES = {"presidential": "三權總統制", "two-branch": "兩權制加臨時評議", "cabinet": "議會內閣制", "hybrid": "混合制", "assembly": "理監事制",
                "federal": "多校區聯邦制分會", "federal-division": "多學制聯邦制分會", "semi-presidential": "半總統制"}

if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
