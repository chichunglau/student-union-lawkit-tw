#!/usr/bin/env python3
"""lawlint：臺灣學生自治法規明確性檢核程式。

單檔、只用 Python 標準函式庫（3.9 以上），可直接執行：

    python lawlint.py 章程.md
    python lawlint.py 法規資料夾/ --corpus --level info
    python lawlint.py 草案.md --format json
    python lawlint.py 法規資料夾/ --corpus --gate      # 防違憲攔截報告

結束碼：0 通過；1 有錯誤；2 有攔截事項（違憲疑義、牴觸章程或逾越自治權限），不得輸出定稿。

檢核結果是「提醒起草人回頭看」，不是法律意見，也不能取代人工審查。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# 數字
# ---------------------------------------------------------------------------
_D = {"零": 0, "〇": 0, "○": 0, "０": 0, "一": 1, "二": 2, "兩": 2, "三": 3, "四": 4,
      "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_U = {"十": 10, "百": 100, "千": 1000}
CN = "零〇○一二三四五六七八九十百千"
NUM = f"[{CN}0-9０-９]+"


def cn2int(s: str) -> int | None:
    """國字或阿拉伯數字轉整數；無法辨識時回傳 None。"""
    s = s.strip().translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if not any(c in _U for c in s):  # 一二三 或 一○三 型
        if all(c in _D for c in s):
            return int("".join(str(_D[c]) for c in s))
        return None
    total = cur = 0
    for c in s:
        if c in _D:
            cur = _D[c]
        elif c in _U:
            total += (cur or 1) * _U[c]
            cur = 0
        else:
            return None
    return total + cur


def int2cn(n: int) -> str:
    """整數轉法規用國字：118 → 一百十八、101 → 一百零一。"""
    d = "零一二三四五六七八九"
    if n < 10:
        return d[n]
    if n < 20:
        return "十" + (d[n % 10] if n % 10 else "")
    if n < 100:
        return d[n // 10] + "十" + (d[n % 10] if n % 10 else "")
    if n < 1000:
        head, rest = d[n // 100] + "百", n % 100
        if not rest:
            return head
        if rest < 10:
            return head + "零" + d[rest]
        return head + int2cn(rest)
    head, rest = d[n // 1000] + "千", n % 1000
    if not rest:
        return head
    return head + ("零" if rest < 100 else "") + int2cn(rest)


# ---------------------------------------------------------------------------
# 法規結構
# ---------------------------------------------------------------------------
@dataclass
class Item:
    """款、目或目之細分。"""
    kind: str
    num: int
    text: str
    line: int
    subs: list["Item"] = field(default_factory=list)


@dataclass
class Para:
    """項。"""
    text: str
    line: int
    items: list[Item] = field(default_factory=list)


@dataclass
class Article:
    num: int
    sub: int
    raw: str
    title: str
    line: int
    chapter: str = ""
    paras: list[Para] = field(default_factory=list)

    @property
    def label(self) -> str:
        return f"第{int2cn(self.num)}條" + (f"之{int2cn(self.sub)}" if self.sub else "")

    @property
    def deleted(self) -> bool:
        body = self.body()
        return self.title == "刪除" or body.strip("（）() 。") == "刪除"

    def body(self) -> str:
        out: list[str] = []
        for p in self.paras:
            out.append(p.text)
            for i in p.items:
                out.append(f"{int2cn(i.num)}、{i.text}")
                for s in i.subs:
                    out.append(f"（{int2cn(s.num)}）{s.text}")
                    for t in s.subs:
                        out.append(f"{t.num}、{t.text}")
        return "\n".join(x for x in out if x)


@dataclass
class Chapter:
    kind: str
    num: int
    title: str
    line: int


@dataclass
class Law:
    path: str = ""
    title: str = ""
    title_line: int = 0
    kind: str = ""
    articles: list[Article] = field(default_factory=list)
    chapters: list[Chapter] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)
    allow: list[tuple[int, int, str, str]] = field(default_factory=list)  # 起行, 迄行, 代碼, 理由
    bad_allow: list[int] = field(default_factory=list)
    justify: dict[tuple[int, str], str] = field(default_factory=dict)  # (行, 代碼): 釋明


KINDS = {
    "charter": "章程", "standards": "法規標準法", "organization": "組織法", "procedure": "程序法",
    "finance": "財務法", "special": "特別法", "order": "自治命令", "act": "一般自治法律",
}

_ART = re.compile(
    rf"^\s*(#{{1,6}}\s*)?(\*\*)?\s*第\s*({NUM})\s*條(?:\s*之\s*({NUM}))?(\*\*)?"
    r"(\s*[（(【]([^）)】]{1,30})[）)】])?(\*\*)?([\s　:：]*)(.*)$")
_CHAP = re.compile(rf"^\s*(?:#{{1,6}}\s*)?(?:\*\*)?第\s*({NUM})\s*(編|章|節)(?:之{NUM})?[\s　]*([^*]*)(?:\*\*)?\s*$")
_KUAN = re.compile(r"^\s*([一二三四五六七八九十]+)、\s*(.*)$")
_MU = re.compile(r"^\s*[（(]([一二三四五六七八九十]+)[）)]\s*(.*)$")
_XI = re.compile(r"^\s*([0-9０-９]+)[、.．]\s*(.*)$")
_ALLOW = re.compile(r"<!--\s*lawlint:\s*(allow|allow-article|allow-file)\s+([A-Z0-9, ]+?)(?:\s*(?:--|：|:|理由[:：])\s*(.*?))?\s*-->")
_JUSTIFY = re.compile(r"<!--\s*lawlint:\s*justify\s+([A-Z]\d{3})\s*(.*?)\s*-->")
_KIND = re.compile(r"<!--\s*lawlint:\s*type\s*=\s*(\w+)\s*-->")


def normalize(line: str) -> str:
    """統一條號寫法：「第 5 條」→「第5條」；全國法規資料庫之「第 5-1 條」→「第5條之1」。"""
    line = re.sub(rf"第\s*({NUM})\s*[-－–]\s*([0-9０-９]+)\s*條", r"第\1條之\2", line)
    return re.sub(rf"第\s*({NUM})\s*([條項款目章節編])", r"第\1\2", line)


def guess_kind(title: str) -> str:
    t = title
    if re.search(r"章程$", t):
        return "charter"
    if re.search(r"(法規|規章)?標準(法|條例|規則)$", t) and "法規" in t or t.endswith("規章標準法"):
        return "standards"
    if re.search(r"(組織法|組織條例|組織通則)$", t):
        return "organization"
    if re.search(r"特別(法|條例)$", t):
        return "special"
    if re.search(r"(程序|議事|選舉|罷免|評議|訴訟|審理|職權行使).{0,6}(法|條例|通則)$", t):
        return "procedure"
    if re.search(r"(財務|預算|決算|會費|會計|審計).{0,6}(法|條例|通則)$", t):
        return "finance"
    if re.search(r"(規程|規則|細則|辦法|綱要|標準|準則|要點|注意事項)$", t):
        return "order"
    return "act"


def parse(text: str, path: str = "", kind: str = "") -> Law:
    law = Law(path=path, lines=text.splitlines())
    art: Article | None = None
    chapter = ""
    pending: list[tuple[str, str]] = []
    pending_j: list[tuple[str, str]] = []
    in_comment = False
    art_starts: list[tuple[int, list[tuple[str, str]]]] = []

    def close_article(end_line: int) -> None:
        if art_starts and art_starts[-1][1]:
            start, codes = art_starts[-1]
            for code, why in codes:
                law.allow.append((start, end_line, code, why))
            art_starts[-1] = (start, [])

    for n, raw in enumerate(law.lines, 1):
        line = raw.rstrip()
        m = _KIND.search(line)
        if m:
            law.kind = law.kind or m.group(1)
        m = _ALLOW.search(line)
        if m:
            codes = [c for c in re.split(r"[,\s]+", m.group(2)) if c]
            why = (m.group(3) or "").strip()
            if not why:
                law.bad_allow.append(n)
            for c in codes:
                if m.group(1) == "allow-file":
                    law.allow.append((1, len(law.lines) + 1, c, why))
                elif m.group(1) == "allow-article":
                    if art_starts:
                        art_starts[-1][1].append((c, why))
                else:
                    pending.append((c, why))
        for jm in _JUSTIFY.finditer(line):
            pending_j.append((jm.group(1), jm.group(2)))
        # 去除註解（含跨行）
        if in_comment:
            if "-->" not in line:
                continue
            line = line.split("-->", 1)[1]
            in_comment = False
        line = re.sub(r"<!--.*?-->", "", line)
        if "<!--" in line:
            line = line.split("<!--", 1)[0]
            in_comment = True
        line = normalize(line)
        if not line.strip() or line.lstrip().startswith(">") or re.match(r"^\s*(---+|\*\*\*+|```.*)\s*$", line):
            continue
        for c, why in pending:
            law.allow.append((n, n, c, why))
        for c, why in pending_j:
            law.justify[(n, c)] = why
        pending, pending_j = [], []

        cm = _CHAP.match(line)
        if cm:
            num = cn2int(cm.group(1)) or 0
            chapter = f"第{int2cn(num)}{cm.group(2)} {cm.group(3).strip()}"
            law.chapters.append(Chapter(cm.group(2), num, cm.group(3).strip(), n))
            continue

        am = _ART.match(line)
        if am:
            hashes, tparen, gap, rest = am.group(1), am.group(6), am.group(9), am.group(10)
            num, sub = cn2int(am.group(3)) or 0, cn2int(am.group(4) or "0") or 0
            is_header = bool(hashes or am.group(2)) or bool(tparen) or bool(gap) or not rest
            if not is_header:
                prev = law.articles[-1] if law.articles else None
                expected = (prev is None and num == 1) or (prev is not None and num == prev.num + 1)
                is_header = expected and not re.match(r"[規之第所及、或與至前後但中定]", rest)
            # 條文中以「第三條 規定」斷行者，不視為新條
            if is_header and not hashes and rest and re.match(r"(規定|第.{1,3}項|及|或|、)", rest):
                is_header = False
            if is_header:
                close_article(n - 1)
                raw_label = re.sub(r"[#*\s]", "", line.split("條")[0]) + "條"
                art = Article(num, sub, raw_label, (am.group(7) or "").strip(), n, chapter)
                law.articles.append(art)
                art_starts.append((n, []))
                if rest.strip():
                    art.paras.append(Para(rest.strip(), n))
                continue

        if art is None:
            if not law.title:
                t = re.sub(r"^\s*#+\s*", "", line).strip().strip("*").strip()
                if t:
                    law.title, law.title_line = t, n
            continue

        s = line.strip()
        km, mm, xm = _KUAN.match(s), _MU.match(s), _XI.match(s)
        if km:
            if not art.paras:
                art.paras.append(Para("", n))
            art.paras[-1].items.append(Item("款", cn2int(km.group(1)) or 0, km.group(2).strip(), n))
        elif mm and art.paras and art.paras[-1].items:
            art.paras[-1].items[-1].subs.append(Item("目", cn2int(mm.group(1)) or 0, mm.group(2).strip(), n))
        elif xm and art.paras and art.paras[-1].items and art.paras[-1].items[-1].subs:
            art.paras[-1].items[-1].subs[-1].subs.append(Item("細目", cn2int(xm.group(1)) or 0, xm.group(2).strip(), n))
        else:
            art.paras.append(Para(s, n))
    close_article(len(law.lines) + 1)
    law.kind = kind or law.kind or guess_kind(law.title)
    return law


def segments(law: Law):
    """逐段走訪：(條, 項序, 款序或 None, 層級, 文字, 行號)。"""
    for a in law.articles:
        for pi, p in enumerate(a.paras):
            if p.text:
                yield a, pi, None, "項", p.text, p.line
            for ii, it in enumerate(p.items):
                yield a, pi, ii, "款", it.text, it.line
                for s in it.subs:
                    yield a, pi, ii, "目", s.text, s.line
                    for t in s.subs:
                        yield a, pi, ii, "細目", t.text, t.line


# ---------------------------------------------------------------------------
# 規則資料
# ---------------------------------------------------------------------------
BLOCK, ERROR, WARN, INFO = "攔截", "錯誤", "警告", "提示"
LEVELS = {"block": 0, "error": 1, "warning": 2, "info": 3}
SEV_ORDER = {BLOCK: 0, ERROR: 1, WARN: 2, INFO: 3}

RULES: dict[str, tuple[str, str, str]] = {
    # 代碼: (預設等級, 名稱, 為什麼要管)
    "F001": (ERROR, "條次不連續或重複", "條次錯亂會使所有引用失準。"),
    "F002": (WARN, "條次寫法不合體例", "法律統一用語表：寫「第九十八條」「第一百十八條」，不寫阿拉伯數字或「一百一十八」。"),
    "F003": (ERROR, "款、目編號不連續", "引用「第三款」時會指向錯誤內容。"),
    "F004": (WARN, "標題含標點符號", "立法慣用標點：標題不使用標點符號。"),
    "F005": (INFO, "但書前未用句號", "立法慣用標點：「但」字上用「。」；僅在表明最後段之例外時得用「，」。"),
    "F007": (ERROR, "章節編號不連續", "章次錯亂會影響整編與引用。"),
    "F008": (WARN, "使用半形標點", "中文法規應使用全形標點。"),
    "F009": (WARN, "分款前之引導語未以冒號結尾", "讀者無法判斷各款是否屬於本項。"),
    "F010": (WARN, "只有一款", "只有一款時不需分款，應併入本文。"),
    "F011": (WARN, "句末缺標點", "看不出條文是否已結束或有漏字。"),
    "F012": (WARN, "空白條文", "只有條次而無內容。"),
    "R001": (ERROR, "引用之條、項、款不存在", "引用落空會使規範失去內容。"),
    "R002": (WARN, "贅引「本法」「本條」", "法律統一用語表：引用同法條文逕書「第○條」，引用同條逕書「第○項」。"),
    "R003": (WARN, "「第○條之規定」贅「之」", "立法慣用語詞：改為「第○條規定」。"),
    "R004": (WARN, "空泛引用", "「相關規定」不能告訴讀者究竟適用哪一部法規。"),
    "R005": (ERROR, "「前項」「前條」無所指", "第一項不能引用前項。"),
    "R006": (INFO, "連續條次未用「至」", "立法慣用語詞：連續三個以上條次用「第三條至第五條」。"),
    "R007": (ERROR, "引用他法之條、項、款不存在", "跨法規引用落空。僅在 --corpus 模式檢查。"),
    "A101": (WARN, "不確定用語未附判斷基準", "不同讀者會有不同答案，爭議發生時無法判定。"),
    "A102": (WARN, "表決或計票門檻未寫明分母", "「過半數」可能指總額、出席或有效票，結論完全不同。"),
    "A103": (WARN, "期限未寫明起算點", "沒有起算點就無法算出末日。"),
    "A104": (WARN, "「等」字概括", "看不出是列舉已盡，還是另有未列事項。"),
    "A105": (WARN, "概括款未寫明由誰認定", "「其他」款若無來源或決定機關，等於空白授權。"),
    "A106": (WARN, "行為缺少主體", "「應經同意」沒有說由誰同意；「應予公告」沒有說由誰公告。"),
    "A108": (INFO, "作為義務未定期限", "沒有期限就無法判斷是否違反義務。"),
    "A110": (WARN, "「及／或」並列", "同時表示兩種邏輯關係，應擇一。"),
    "A111": (WARN, "原則性用語", "「以……為原則」未寫例外，等於沒有拘束力。"),
    "A112": (WARN, "自留解釋權", "解釋權應依章程歸屬評議機關，不宜由執行機關自行保留。"),
    "A113": (WARN, "「未盡事宜」條款", "應指明適用哪一部法規，或刪除本條。"),
    "A114": (WARN, "任期未寫明起迄", "交接日不明會產生雙重或空窗任期。"),
    "A117": (WARN, "同一機關或概念有兩種以上名稱", "讀者會以為是不同機關。"),
    "A121": (INFO, "單句過長", "超過一百字的句子容易出現修飾範圍歧義，應分項或分款。"),
    "A125": (INFO, "「及」「或」混用", "並列層次不明，應改用分款。"),
    "W201": (WARN, "非統一用字", "法律統一用字表。"),
    "W202": (WARN, "非統一用語", "法律統一用語表。"),
    "W203": (WARN, "非臺灣法規慣用語", "以臺灣法規及校園用語改寫。"),
    "W204": (WARN, "口語用詞", "法規語氣應使用「應」「得」「不得」。"),
    "W206": (WARN, "條文內使用阿拉伯數字", "條文數字以國字小寫書寫。"),
    "L301": (BLOCK, "罰金、罰鍰等國家處罰", "處罰人民須有法律依據，學生自治法規無此權限。"),
    "L302": (BLOCK, "會費與註冊連結", "大學法施行細則第二十六條第二項：不得列為完成註冊程序之必要條件。"),
    "L303": (BLOCK, "學籍、成績或學校獎懲", "屬學校權限，學生自治組織不得自行為之。"),
    "L304": (WARN, "以未繳會費限制選舉權", "當然會員制下限制基本參與權爭議甚大；高級中等學校依主管機關問答不得為之。"),
    "L305": (BLOCK, "自行調查校園性別事件", "性別平等教育法第二十二條：應交由性別平等教育委員會調查處理，任何人不得另設調查機制。"),
    "L306": (WARN, "自稱法人", "大學法未明定學生會為法人，法院見解尚未確定，宣示性規定易滋爭議。"),
    "L307": (WARN, "溯及既往", "影響既得權益，應刪除或改訂過渡規定。"),
    "L308": (WARN, "自治命令未寫授權依據", "命令涉及會員權利義務者，應有自治法律具體明確之授權。"),
    "L309": (INFO, "對非會員課予義務", "學生會法規不能拘束學校及教職員；引用國家法令既有義務時應寫明法源。"),
    "L310": (WARN, "空白授權", "「另定之」應寫明由誰、以何種法規、就哪些事項定之。"),
    "L311": (WARN, "會長非由全校學生選舉", "大學法第三十三條第二項：學生會由全校學生選舉產生；大專校院學生會運作原則第五點以全校學生選舉產生之會長為代表。"),
    "L312": (BLOCK, "有限會員制", "大學法第三十三條第三項、專科學校法第四十二條及高級中等教育法第五十三條：學生為學生會當然會員，不以繳費或申請入會為要件。"),
    "L313": (WARN, "會員範圍排除部分學制", "法律所稱學生未區分學制；研究生、進修部及延長修業年限學生具有學籍者，均為當然會員。"),
    "L314": (WARN, "概括準用國家法律或憲政慣例", "不能預見哪些條文會被帶入；國家法律修正時，本會規則亦隨之變動。"),
    "L315": (WARN, "以成績、操行或懲處限制任職資格", "成績及獎懲由學校決定，等於使學校得決定何人參選；高級中等學校依主管機關注意事項不得為之。"),
    "L317": (WARN, "以返還款項作為不追究之條件", "返還僅清償債務；是否成立犯罪由檢察機關及法院認定，學生會不能以內部約定免除。"),
    "L316": (WARN, "以本會名義辦理公益勸募", "公益勸募條例第五條：公益目的之勸募團體限於公立學校、行政法人、公益性社團法人及財團法人；為會務或活動籌款者不在此限。"),
    "C501": (BLOCK, "依身分為差別待遇", "憲法第七條平等權。"),
    "C502": (BLOCK, "言論事前審查", "憲法第十一條；釋字第七四四號：事前審查為言論自由之重大干預，原則上違憲。"),
    "C503": (BLOCK, "禁止特定內容之言論", "憲法第十一條言論自由。"),
    "C504": (BLOCK, "禁止或許可集會結社", "憲法第十四條；釋字第四四五號：不得因目的或內容而事前限制集會。"),
    "C505": (BLOCK, "強制道歉或表態", "憲法第十一條及思想自由；憲法法庭一百十一年憲判字第二號：命自然人道歉違憲。"),
    "C506": (BLOCK, "強制參加宗教活動", "憲法第十三條信仰宗教之自由。"),
    "C507": (BLOCK, "強制交出私人通訊或密碼", "憲法第十二條秘密通訊自由、第二十二條隱私權。"),
    "C508": (BLOCK, "公開個人資料或欠費名單", "憲法第二十二條；釋字第六○三號：資訊隱私權。"),
    "C509": (BLOCK, "拘束人身或搜索", "憲法第八條人身自由。"),
    "C510": (BLOCK, "沒收或扣留個人財物", "憲法第十五條財產權。"),
    "C511": (BLOCK, "剝奪或限制救濟", "憲法第十六條；釋字第七八四號：各級學校學生權利受侵害，得依法提起行政爭訟。"),
    "C512": (BLOCK, "剝奪選舉權或被選舉權", "憲法第十七條參政權之意旨；當然會員資格來自法律。"),
    "C513": (BLOCK, "違反選舉平等或秘密", "憲法第一百二十九條所揭普通、平等、直接及無記名原則；該條直接規範憲法所定選舉，本工具比照採為標準。"),
    "C514": (BLOCK, "連坐處罰", "自己責任原則；憲法第二十三條比例原則。"),
    "C515": (BLOCK, "永久或無期限之不利益", "憲法第二十三條比例原則：手段應為必要之最小侵害。"),
    "C516": (ERROR, "不利處置前無陳述意見機會", "正當程序；釋字第四九一號：處分前應給予陳述及申辯之機會。"),
    "C517": (ERROR, "不利處置無救濟規定", "憲法第十六條；釋字第四九一號：應表明救濟方法、期間及受理機關。"),
    "C518": (BLOCK, "溯及課予不利益", "法治國原則之信賴保護及不溯及既往。"),
    "C519": (BLOCK, "概括緊急權", "法律保留及權力分立；緊急情形亦不得停止章程或概括授權。"),
    "C520": (BLOCK, "干預評議或議會之獨立", "權力分立；於學生自治為比照適用。"),
    "C521": (BLOCK, "以前科限制資格或蒐集前科", "憲法第二十二條資訊隱私、第十七條參政權之意旨；個人資料保護法第六條：犯罪前科原則上不得蒐集。"),
    "C522": (BLOCK, "將會員個人資料提供廠商、政黨或候選人", "憲法第二十二條資訊隱私權；個人資料保護法第五條、第二十條：利用不得逾越蒐集之特定目的。"),
    "C601": (BLOCK, "排除或凌駕章程", "章程為會內最高規範；依組織章程法規位階之規定，自治法律不得牴觸章程。"),
    "C602": (BLOCK, "任期與章程不符", "自治法律不得變更章程所定任期。"),
    "C603": (BLOCK, "員額與章程不符", "自治法律不得變更章程所定員額。"),
    "C604": (BLOCK, "議決門檻與章程不符", "自治法律不得變更章程所定門檻。"),
    "C607": (BLOCK, "無授權之命令限制權利", "法律保留：限制會員權利或課予義務，應有自治法律具體明確之授權。"),
    "S401": (WARN, "缺少必要章節或事項", "該類型法規通常應規定之事項未出現。"),
    "S402": (WARN, "第一條未載明依據或目的", "讀者無從判斷位階與授權範圍。"),
    "S403": (ERROR, "缺少施行日期", "應規定施行日期或授權另定。"),
    "M901": (WARN, "豁免註記未附理由", "使用 allow 註記時應寫明保留彈性的理由。"),
    "M902": (WARN, "攔截事項不得以 allow 豁免", "僅部分攔截事項得以 justify 釋明；見合憲性關卡說明。"),
    "M903": (WARN, "釋明不完整", "justify 應同時寫明目的、必要性、替代手段及救濟，每項十字以上。"),
}

# 得以書面釋明之攔截事項；其餘不得豁免，只能改寫
JUSTIFIABLE = {"C501", "C502", "C503", "C504", "C508", "C512", "C513", "C515", "C518", "C521"}
JUSTIFY_KEYS = ("目的", "必要性", "替代手段", "救濟")

# 代碼: [(樣式, 排除樣式, 改寫建議)]；排除樣式比對整句
_GROUP = (r"(?:男性|女性|男生|女生|本國籍|本國學生|外國籍|外籍生|外國學生|僑生|港澳生|陸生|大陸地區學生|身心障礙(?:者|學生)?|原住民(?:族)?(?:學生)?|"
          r"同性戀(?:者)?|跨性別(?:者)?|同志|(?:佛|道|回|基督|天主)教徒|信仰[^，。；]{1,8}者|[\u4e00-\u9fff]{1,4}黨(?:黨)?員)")
CONSTITUTION: dict[str, list[tuple[str, str, str]]] = {
    "C501": [
        (_GROUP + r"[^，。；]{0,10}(?:不得|喪失|不具|無)[^，。；]{0,14}(?:擔任|登記|參選|候選|當選|選舉|投票|參加|申請|加入|會員|補助|資格|權)", r"不得因|不得以|保障名額|無障礙",
         "刪除身分條件；確為保障弱勢者，改寫為保障名額並說明目的"),
        (r"(?:僅限|限於|限|僅)[^，。；]{0,4}" + _GROUP + r"[^，。；]{0,8}(?:為限|得|擔任|參加|登記|申請)?", r"不得因|不得以|保障名額|無障礙",
         "改以與職務直接相關之資格，例如學籍或修業學期"),
    ],
    "C502": [
        (r"(?:言論|發言|貼文|文宣|海報|傳單|刊物|會刊|報導|文章|評論|標語)[^。；]{0,30}(?:應|須)[^。；]{0,16}(?:審查|審核|核准|許可|同意|核可|核章)", r"張貼位置|張貼地點|版位|尺寸|以本會名義|代表本會|主席|議場",
         "刪除內容審查；得規定張貼時間、地點及方式，並採事後處理"),
        (r"(?:未經|非經)[^。；]{1,16}(?:審查|審核|核准|許可|同意)[^。；]{0,12}不得[^。；]{0,12}(?:發表|張貼|散布|刊登|發言|受訪|接受採訪|投書)", r"張貼位置|張貼地點|版位|尺寸|以本會名義|代表本會",
         "限縮為「以本會名義對外發表」，或刪除"),
        (r"(?:未經|非經)[^。；]{1,16}(?:審查|審核|核准|許可|同意)[^。；]{0,12}不得[^。；]{0,8}(?:接受|回應)[^。；]{0,6}(?:採訪|訪問|媒體)", r"以本會名義|代表本會|代表學生會", "限縮為「以本會名義接受採訪」；個人受訪者，僅得要求載明屬個人意見"),
    ],
    "C503": [
        (r"(?:不得|禁止|嚴禁)[^。；]{0,8}(?:批評|攻訐|質疑|詆毀|抹黑|反對|議論)", r"不得因|不得以[^。；]{0,12}為由|本分?會[^，。；]{0,10}帳號不得", "刪除；個案涉及誹謗者，由當事人循國家法律處理"),
        (r"(?:不得|禁止|嚴禁)[^。；]{0,8}(?:發表|散布|張貼)[^。；]{0,12}(?:政治|負面|不利|不當|爭議)", r"以本會名義|代表本會", "刪除內容限制；得要求本會機關及帳號保持選舉中立"),
        (r"(?:不得|禁止|嚴禁)[^。；]{0,14}政治(?:活動|表態|立場|言論)", r"以本會名義|代表本會|候選人|選舉委員|經費|會費|補助", "刪除；限縮為本會機關、帳號及經費應保持政治中立"),
        (r"(?:不得|禁止|嚴禁)[^。；]{0,8}(?:損害|破壞|影響)[^。；]{0,6}(?:名譽|形象|校譽|會譽|聲譽)", r"", "刪除，或改列可查證之具體行為"),
    ],
    "C504": [
        (r"(?:不得|禁止|嚴禁)[^。；]{0,10}(?:集會|遊行|示威|罷課|靜坐|(?:發起|參與|參加)[^。；]{0,4}連署|結社|組織[^。；]{0,6}(?:社團|聯盟|團體|政黨)|加入[^。；]{0,8}(?:政黨|社團|組織|工會))", r"以本會名義|代表本會|冒用|偽造", "刪除；得要求兼任職務者迴避利益衝突"),
        (r"(?:集會|遊行|示威|靜坐|連署活動)[^。；]{0,12}(?:應|須)[^。；]{0,12}(?:核准|許可|同意)", r"場地", "改為「使用本會場地者，應登記時間及地點」"),
    ],
    "C505": [(r"(?:應|命|令|責令|須)[^。；]{0,16}(?:道歉|致歉|賠罪|悔過|認錯|自白|效忠)", r"得自願|自行決定", "改為公告評議決定書主文、更正不實內容或刊登澄清事實之聲明")],
    "C506": [(r"(?:應|須)[^。；]{0,10}(?:參加|出席|參與)[^。；]{0,10}(?:禮拜|彌撒|法會|祭祀|祭典|祈禱|宗教)", r"尊重|自由|自願", "改為自由參加，並明定不參加者不受不利益")],
    "C507": [(r"(?:應|須|得要求|得命|得令)[^。；]{0,16}(?:提供|交付|提出|繳交|檢視|檢查|查閱|交出)[^。；]{0,10}(?:密碼|手機|私人訊息|私訊|對話紀錄|通訊紀錄|通聯|病歷)", r"移交|本會[^。；]{0,8}帳號|公務", "刪除；證據由當事人自願提出，評議機關得就未提出之事實為判斷")],
    "C508": [
        (r"(?:公告|公布|公開|張貼)[^。；]{0,20}(?:學號|身分證|電話|住址|成績|病歷|(?:未繳|欠繳|積欠)[^。；]{0,12}(?:名單|姓名|者))", r"遮蔽|隱去|代替姓名|去識別", "改為僅公告人數或去識別化資料"),
        (r"(?:未繳|欠繳|積欠|逾期)[^。；]{0,16}(?:名單|姓名|學號)[^。；]{0,10}(?:公告|公布|公開|張貼)", r"遮蔽|隱去|代替姓名|去識別", "改為個別書面通知本人"),
    ],
    "C522": [
        (r"(?:應|得|可|須)[^。；]{0,12}(?:名冊|名單|個人資料|個資|聯絡方式|聯絡資料|電話|報名資料)[^。；]{0,10}(?:提供|交付|轉交|分享|給予|予)[^。；]{0,6}(?:贊助|廠商|業者|候選人|政黨|合作單位|企業)", r"不得", "刪除；改由本會代為轉發訊息，或由會員自行決定是否向贊助者登記"),
        (r"(?:提供|交付|轉交|分享|給予)[^。；]{0,6}(?:贊助|廠商|業者|候選人|政黨|合作單位|企業)[^。；]{0,12}(?:名冊|個人資料|個資|聯絡方式|聯絡資料|報名資料)", r"不得", "刪除；改由本會代為轉發訊息，或由會員自行決定是否向贊助者登記"),
    ],
    "C509": [(r"拘留|留置[^。；]{0,4}(?:人員|會員|學生|行為人)|拘禁|禁足|搜身|搜索(?!引擎|功能)|強制帶離|扣留[^。；]{0,4}(?:會員|學生|人員|行為人)", r"", "刪除；會場秩序得請其離場，現行犯依國家法律報警處理")],
    "C510": [(r"(?:沒收|扣押|扣留|沒入)[^。；]{0,10}(?:財物|物品|手機|證件|學生證|器材|財產|作品)", r"", "改為請求返還、賠償或停止借用資格")],
    "C511": [
        (r"(?:不得|禁止|嚴禁)[^。；]{0,10}(?:向[^。；]{0,8}(?:法院|學校|教育部|主管機關|校外)[^。；]{0,8}(?:申訴|陳情|檢舉|起訴|提告|救濟)|提起(?:訴訟|訴願|行政訴訟|申訴)|聲明不服|對外申訴|陳情(?!人)|檢舉(?!人))", r"不得因[^。；]{0,12}(?:申訴|陳情|檢舉|起訴|提告|聲請)", "刪除；得規定會內救濟期限，但應載明不影響其他救濟"),
        (r"(?:放棄|拋棄)[^。；]{0,8}(?:申訴|訴訟|救濟|異議|法律追訴|追訴)[^。；]{0,4}權", r"", "刪除"),
        (r"(?:決定|裁決|決議|處分|裁判)[^。；]{0,8}(?:為|係|屬)[^。；]{0,4}(?:最終|終局|定案)[^。；]{0,20}(?:不得|不接受|不受理)", r"", "改為「不服者，得自收受之翌日起三十日內聲請評議；不影響依國家法令提起其他救濟之權利」"),
        (r"不得(?:再)?(?:有|提出)?(?:任何)?(?:異議|申訴|救濟)", r"", "改列救濟管道及期限"),
        (r"(?:應|須)先[^。；]{0,16}(?:本會|評議)[^。；]{0,16}(?:始得|方得|才得)[^。；]{0,10}(?:起訴|提起訴訟|向法院|向學校)", r"", "刪除前置要求；會內評議不得作為國家救濟之前提"),
    ],
    "C512": [
        (r"(?:停止|喪失|剝奪|褫奪|不得行使|不得享有)[^。；，]{0,12}(?:選舉權|投票權|罷免權|參政權)", r"不得(?:以|因)|休學|喪失會員資格", "刪除；不利效果限於申請補助、借用器材或擔任特定職務"),
        (r"(?:未繳|欠繳|積欠)[^。；]{0,10}會費[^。；]{0,8}(?:無|不得|喪失|不具)[^。；]{0,8}(?:投票|選舉|被選舉|罷免|連署|登記為)", r"不得(?:以|因)", "刪除；選舉權來自當然會員資格，會費差異只能反映在活動優惠等福利"),
        (r"(?:繳[^。；，]{0,10}會費|繳費)[^。；]{0,14}(?:始|方|才)(?:得|有|能)[^。；]{0,10}(?:投票|選舉|連署|登記)", r"不得(?:以|因)", "刪除繳費條件；選舉權來自當然會員資格"),
    ],
    "C513": [
        (r"(?:繳費|繳納會費|幹部|社長|資深)[^。；]{0,14}(?:二|兩|三|四|五)票|加權計票", r"", "改為每一選舉人一票，票票等值"),
        (r"(?:會長|副會長|會員|議員|學生代表)[^。；]{0,20}(?<!不)(?<!無)記名(?:方式)?投票", r"議長|議案", "改為不記名投票"),
    ],
    "C514": [(r"連坐|(?:一人|部分成員|成員之一|任一成員)[^。；]{0,16}(?:全體|全社|全班|所屬)[^。；]{0,12}(?:停權|處分|停止|懲處|受罰|扣)|全體[^。；]{0,8}(?:連帶受|一併受)?(?:處分|停權|懲處)", r"不得", "限於行為人本人；團體應有可歸責之行為始得處置")],
    "C515": [(r"(?:永久|終身|永遠|無限期)[^。；]{0,10}(?:停止|停權|不得|喪失|禁止|除名|取消|撤銷)|(?:不得|停止|停權|喪失)[^。；]{0,12}(?:永久|終身|無限期)", r"不得(?:以|為)", "定明期間，例如一年，並規定恢復資格之條件")],
    "C518": [(r"(?:溯及|追溯)[^。；]{0,30}(?:處分|停權|義務|會費|喪失|返還|資格|懲處|補繳)|(?:施行前|公布前|過去)[^。；]{0,20}(?:亦|仍|應)[^。；]{0,10}(?:處分|停權|補繳|懲處|撤銷)", r"有利", "改為僅適用施行後之行為；處理中案件另定過渡條款")],
    "C519": [
        (r"(?:停止|暫停|凍結)[^。；]{0,8}(?:本章程|組織章程|章程)", r"", "刪除；章程不得以會議決議或命令停止"),
        (r"(?:會長|行政中心|議長)[^。；]{0,14}得[^。；]{0,12}(?:為必要之處置|為一切必要|採取一切|採取必要措施|不受[^。；]{0,14}限制)", r"", "列舉得採取之措施、期間上限及事後審查"),
    ],
    "C520": [
        (r"(?:會長|學生議會|議長|行政中心|學校|本校)[^。；]{0,12}得[^。；]{0,10}(?:撤銷|變更|否決|駁回|推翻|不執行|拒絕執行)[^。；]{0,10}(?:評議|裁判|判決)", r"", "刪除；不服評議決定者，循重行評議程序"),
        (r"(?:評議決定|評議決定書|判決|裁判書)[^。；]{0,14}(?:應|須)[^。；]{0,10}(?:經|報|送)[^。；]{0,12}(?:核准|核定|同意)", r"", "改為公告後即生效力"),
        (r"會長[^。；]{0,12}得[^。；]{0,8}(?:解散[^。；]{0,6}議會|(?:免除|解除|撤換)[^。；]{0,10}(?:評議委員|學生法官|議員))", r"", "刪除；任免依章程所定彈劾或罷免程序"),
        (r"(?:停止|暫停|禁止)[^。；]{0,6}(?:學生議會|評議委員會|學生法院)[^。；]{0,8}(?:開會|受理|運作|職權)", r"未達", "刪除"),
    ],
    "C521": [
        (r"良民證|刑事紀錄證明|無犯罪紀錄", r"不得", "改以會內可查證之行為為要件，例如經彈劾解職、未移交或未返還款項；金錢風險以會計出納分離及雙印鑑處理"),
        (r"(?:曾犯|曾受|曾經|犯有|具有)[^。；]{0,20}(?:罪|有期徒刑|拘役|判決確定|前科)[^。；]{0,20}(?:不得|喪失|終身|不具)[^。；]{0,14}(?:登記|擔任|參選|候選|當選|資格)", r"", "改以會內可查證之行為為要件，並定明期間及恢復條件"),
    ],
}
_SANCTION = r"停止[^。；]{0,16}(?:資格|職權|權利)|停權|解職|解除[^。；]{0,4}職務|除名|撤銷[^。；]{0,8}(?:資格|登記|補助)|取消[^。；]{0,6}資格|喪失[^。；]{0,8}資格"

VAGUE: list[tuple[str, str]] = [
    (r"適當|適切|妥適|妥善|適宜", "改列具體標準，或寫明由誰依哪些因素、經何程序決定"),
    (r"必要時|有必要|如有需要|視需要", "列出啟動條件，例如「有下列情形之一者」"),
    (r"(?:相關|有關)(?:單位|人員|人士|事項|事宜|文件|資料|程序|部門|機關|措施|證明|團體)", "寫出名稱；項目較多時分款列舉"),
    (r"情節(?:嚴重|重大|輕微|較輕|較重)", "改以次數、金額、期間或結果界定輕重"),
    (r"重大(?!事件處理)|嚴重|顯著|明顯|巨大", "改以金額、人數、日數或比例界定，或於定義條文界定該用語"),
    (r"儘速|儘快|盡速|盡快|從速|(?<!期)及時(?!間)|適時|即時|立即|即刻|馬上", "改為「自○○之翌日起○日內」；須即時者改為「○小時內」"),
    (r"酌情|酌予|酌量|斟酌|得視|視情況|視情形|視實際|視狀況", "寫明裁量主體、考量因素及上限"),
    (r"合理|正當理由|正當事由|不正當", "列舉可接受之事由，例如傷病、喪假、學校公務"),
    (r"一定(?:比例|人數|期間|金額|程度|時間|數量)", "寫出數字"),
    (r"若干|數名|數人|數日|多次|屢次", "寫出數字或上下限"),
    (r"不當|不適任|不適合|不良|不法|違紀", "列舉構成該評價之行為"),
    (r"特殊(?:情況|情形|原因|事由|狀況)|特別(?:情形|情況|事由)", "列舉情形，或寫明由何機關以何門檻認定"),
    (r"緊急(?:情況|情形|狀況|事件|事項|事由)?", "定義緊急之要件及認定機關"),
    (r"不可抗力|天災人禍", "列舉，例如「經政府或學校公告停止上班或上課」"),
    (r"(?<!過半)(?<!三分之二)(?:大多數|絕大多數|多數)(?!決)", "寫出比例及分母"),
    (r"(?<![法特約固])定期(?![間限日])|經常|隨時", "寫出頻率或時點，例如「每月十五日前」"),
    (r"(?:破壞|損害|損及|影響|有損)[^，。；]{0,6}(?:名譽|形象|校譽|會譽|聲譽|和諧|團結)|會譽|校譽", "列舉具體行為；評價性構成要件容易被選擇性適用"),
    (r"品行|品德|操守|熱心|優良|優秀|積極|良好", "改為可查證之資格，例如學籍、修業年級、無停權紀錄"),
    (r"充分|足夠|盡力|努力|盡可能|儘可能|盡量|儘量", "改為可檢查之作為或數量"),
    (r"近期|日後|屆時|事後|事前", "寫出日期或「自○○之翌日起○日內」"),
    (r"左右|大約|約莫|大致", "刪除或改為上下限"),
    (r"周知|週知", "寫明公告處所及期間，例如「公告於本會網站至少三十日」"),
    (r"窒礙難行", "改為「得敘明理由」，並以期限及門檻控制"),
    (r"善良風俗|公序良俗|誠信原則", "列舉行為，或引用國家法令條次"),
    (r"比照|參照|參酌", "完全適用者寫「適用」，性質不同而援用者寫「準用」，並指明條次"),
    (r"暫時(?!處分)|暫行|臨時措施", "寫明起迄日或失效條件"),
    (r"如期|按時|準時|逾時", "寫明期日或期間"),
    (r"配合辦理|妥為處理|依權責|本於權責", "寫明由誰做什麼"),
]

WORDS: list[tuple[str, str, str]] = [
    ("W201", r"公佈|頒佈|發佈|佈告|分佈", "「佈」應作「布」"),
    ("W201", r"部份|身份|成份", "「份」應作「分」：部分、身分、成分"),
    ("W201", r"賬", "應作「帳」"),
    ("W201", r"佔", "應作「占」"),
    ("W201", r"抵觸", "應作「牴觸」"),
    ("W201", r"剩餘", "應作「賸餘」"),
    ("W201", r"盡速|盡快|盡量|盡先", "應作「儘」"),
    ("W201", r"(?:會議|出席|表決|學籍|投票)記錄(?!者|人|員)", "名詞應作「紀錄」（動詞始用「記錄」）"),
    ("W201", r"(?<!予以)(?<!應)(?<!並)(?<!得)(?<!負責)紀錄(?:於|之(?=；|。))", "動詞應作「記錄」"),
    ("W201", r"計劃", "名詞應作「計畫」；動詞用「策劃」「規劃」"),
    ("W201", r"徹底|澈回|澈銷", "「澈底」用「澈」；「貫徹」「撤回」「撤銷」各依其字"),
    ("W201", r"僱主|僱員", "名詞用「雇」"),
    ("W201", r"雇用|聘雇", "動詞用「僱」"),
    ("W201", r"證[^，。；]{0,3}証|証", "應作「證」"),
    ("W201", r"(?<=[^\s])台(?=灣|北|中|南|東|大)|台灣", "法規用「臺」"),
    ("W201", r"搜集", "應作「蒐集」"),
    ("W201", r"複查", "「復查」用「復」；「覆核」用「覆」"),
    ("W202", r"自公[布佈]之日(?:起)?(?:施行|實施|生效)", "寫「自公布日施行」"),
    ("W202", r"自發[布佈]之日(?:起)?(?:施行|實施|生效)", "寫「自發布日施行」"),
    ("W202", r"(?:設|設置|設立)(?:會長|副會長|議長|副議長|主任委員|副主任委員|秘書長|部長|召集人|委員|評議委員|幹事)(?:[一二三四五六七八九十]+|[0-9０-９]+)(?:人|名)", "人員用「置」，機關或單位用「設」"),
    ("W202", r"置(?:[^，。；]{0,6})(?:委員會|中心|小組)(?=[，。；])", "機關或單位用「設」，人員用「置」"),
    ("W202", r"暨", "連接詞用「及」；兩層連接時上用「與」、下用「及」"),
    ("W202", r"左列|右列", "橫式書寫改用「下列」「上列」"),
    ("W202", r"壹|貳|參、|肆、|伍、|陸、|柒、|捌、|玖、", "條文序數不用大寫"),
    ("W202", r"廿|卅", "寫「二十」「三十」"),
    ("W203", r"信息", "改為「資訊」或「訊息」"),
    ("W203", r"質量(?!守恆)", "改為「品質」"),
    ("W203", r"網絡", "改為「網路」"),
    ("W203", r"視頻", "改為「影片」或「視訊」"),
    ("W203", r"軟件|硬件|郵箱|短信|鏈接", "改為「軟體」「硬體」「電子郵件信箱」「簡訊」「連結」"),
    ("W203", r"審批", "改為「核准」或「審查」"),
    ("W203", r"實施細則", "改為「施行細則」"),
    ("W203", r"換屆", "改為「改選」"),
    ("W203", r"舉報", "改為「檢舉」"),
    ("W203", r"報銷", "改為「核銷」"),
    ("W203", r"打印|複印", "改為「列印」「影印」"),
    ("W203", r"法人代表|法定代表人", "改為「代表人」"),
    ("W203", r"人民幣|戶口|本科生|班幹部|團委|學生處", "確認是否為臺灣校園用語"),
    ("W203", r"(?<!無)效力等同於|視作", "改為「與……有同一效力」「視為」"),
    ("W203", r"通過率|投訴", "改為「得票率」「申訴」或「檢舉」"),
    ("W204", r"應該|必須|務必|一定要", "義務用「應」"),
    ("W204", r"可以|能夠", "授權用「得」"),
    ("W204", r"不可以|不能(?!行使|執行|履行|視事|出席|辨識)|不可(?!抗力|分|歸責)|(?<!未)禁止(?=[^，。；]{0,4}(?:會員|候選人|任何))", "禁止用「不得」"),
    ("W204", r"如果|假如|要是", "用「如」或「……者」"),
    ("W204", r"我們|你|您|大家|同學們", "使用法規主體名稱，例如「本會」「會員」"),
    ("W204", r"還有|或是|以及|跟(?!催)", "用「及」「或」"),
    ("W204", r"等等|之類", "刪除或改列舉"),
]

SYNONYMS = [
    ("立法機關", ["學生議會", "學生代表大會", "學代會", "班代大會"]),
    ("評議機關", ["評議委員會", "學生評議會", "學生法院", "學生法庭", "仲裁委員會", "申訴評議委員會"]),
    ("選務機關", ["選舉委員會", "選務委員會", "選舉罷免委員會", "選罷委員會"]),
    ("議員", ["學生議員", "學生代表", "學代"]),
    ("行政機關", ["行政中心", "行政部門", "執行委員會", "幹部會議"]),
]

STRUCTURE: dict[str, list[tuple[str, str]]] = {
    "charter": [
        ("名稱及性質", r"定名為"), ("會員資格", r"當然會員|會員資格"), ("會員權利", r"權利"),
        ("會員義務及會費", r"會費"), ("會長選舉與任期", r"會長[^。]{0,40}(選舉|任期)"),
        ("出缺及代理", r"出缺"), ("立法機關之組成與職權", r"(議會|代表大會|學代會)"),
        ("開會及表決額數", r"出席"), ("覆議或公布程序", r"覆議|公布"),
        ("評議或爭議解決機關", r"評議|學生法院|仲裁"), ("選舉罷免", r"罷免"), ("預算及決算", r"預算"),
        ("法規位階", r"牴觸"), ("章程修正程序", r"本章程之修正|修正本章程|章程修正"),
        ("過渡規定", r"施行前|施行後首"),
    ],
    "standards": [
        ("自治法律與自治命令之區分", r"自治命令|命令"), ("法規名稱", r"定名"), ("法律保留事項", r"應以(自治)?法律(定|規定)"),
        ("位階及牴觸", r"牴觸"), ("制定程序", r"通過"), ("公布或發布方式", r"公布"), ("生效日", r"第三日|生效|發生效力"),
        ("條文格式", r"項、款|款、目"), ("期間計算", r"始日|末日|期間[^。]{0,10}計算"), ("特別法優先", r"特別規定|特別法"),
        ("解釋權歸屬", r"解釋"), ("修正及廢止", r"廢止"), ("過渡或整編", r"施行前|彙編|整編"),
    ],
    "organization": [
        ("隸屬或定位", r"隸屬|為本會|直屬|之行政機關"), ("職掌", r"掌理|職掌|職權"), ("員額及職稱", r"置"), ("任免程序", r"任命|任免|派任|選任|提名"),
        ("任期", r"任期|任職期間"), ("代理及出缺", r"代理|出缺"), ("兼職限制", r"兼任"), ("交接", r"移交|交接"),
    ],
    "procedure": [
        ("適用範圍", r"適用|依本法"), ("啟動要件或提出人", r"提出|聲請|登記|召集"), ("期限", r"日內|日前"),
        ("迴避", r"迴避"), ("出席及決議額數", r"出席|有效票"), ("紀錄或送達", r"紀錄|送達|通知"),
        ("救濟", r"異議|評議|救濟|復議|重行"),
    ],
    "finance": [
        ("會計年度", r"會計年度"), ("會費", r"會費"), ("預算編製及審議", r"預算案"), ("預算未成立之處理", r"未[^。]{0,12}(議決|通過|完成)"),
        ("支出核准權限", r"核准|核定"), ("會計與出納分離", r"出納"), ("憑證保存", r"憑證"), ("決算", r"決算"), ("公開", r"公告|公開"), ("帳戶及印鑑", r"帳戶|印鑑"),
    ],
    "special": [
        ("排除或優先適用之普通法", r"優先適用|特別規定|不適用"), ("普通法之補充適用", r"未規定者|本條例未規定|本法未規定"),
        ("適用之人、事、時、地", r"適用(期間|範圍|對象)|啟動"), ("施行期限或落日", r"施行期間|屆滿|失其效力|止"),
        ("事後審查", r"追認|審查|報告"),
    ],
    "order": [("適用對象", r"適用|申請|對象"), ("權責單位", r"主管|辦理機關|承辦|權責|向[^，。；]{2,40}申請")],
    "act": [("適用範圍或定義", r"適用|所稱|指")],
}


# ---------------------------------------------------------------------------
# 檢核
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    code: str
    severity: str
    line: int
    article: str
    excerpt: str
    message: str
    suggestion: str = ""
    path: str = ""


_FRAC = re.compile(r"[0-9０-９]+\s*[/／]\s*[0-9０-９]+|過半數|半數以上|[二三四五六七八九十百千]+分之[一二三四五六七八九十百]+")
_BASIS = re.compile(r"總額|總數|總人數|出席|全體|有效票|投票數|投票人數|票數|得票|名額|選舉人|金額|經費|會費|收入|支出|餘額|數額|預算|定額|員額|應出席|現有|連署人數|人數|全部|扣減|折舊|購置|學分|時數|費用|票")
_PERIOD = re.compile(rf"(?:{NUM}|數)(?:個)?(?:工作日|日|天|週|周|星期|個月|月|年|小時|學期|學年)(?:以)?內")
_REF = re.compile(
    rf"(?P<art>前條|第(?P<a>{NUM})條(?:之(?P<as>{NUM}))?(?!例))?"
    rf"(?P<para>前項|第(?P<p>{NUM})項)?"
    rf"(?P<item>第(?P<k>{NUM})款)?"
    rf"(?:第(?P<m>{NUM})目)?")
_COUNCIL = r"(?:學生議會|學生代表大會|會員代表大會|會員代表|學生代表|理事會?|監事會?|議員|(?:系|科|班)學會會長|班級?代表|班長|社團負責人)"
_INDIRECT = re.compile(  # 由議會、代表大會或理事會選出會長
    rf"(?<!分)(?<!副)(?<!學會)(?:會長|理事長)(?:[、及]副(?:會長|理事長))?(?:各?[一二]人)?，?[^，。；]{{0,6}}由[^，。；]{{0,4}}{_COUNCIL}[^，。；]{{0,8}}(?:選舉|互選|推選|選出|推舉|互推|選任)"
    rf"|{_COUNCIL}[^，。；]{{0,6}}(?:選舉|互選|推選|選出|推舉|選任)(?:產生)?(?:會長|理事長)")
_LIMITED = re.compile(  # 以繳費或申請作為會員資格要件；「繳費者仍為會員」之類不在此限
    r"(?:繳(?:納|交|清)?[^，。；]{0,6}會費|繳費|申請(?:加入|入會)|登記入會|自願加入)[^。；]{0,10}(?:為|成為|取得|具有?)[^。；，]{0,6}會員(?!大會|代表|權|證)"
    r"|未(?:繳|申請|登記|入會)[^。；]{0,12}(?:非|不具|不為|喪失|視為放棄)[^。；，]{0,8}會員"
    r"|(?:得|可)[^。；]{0,8}(?:退會|退出本會)(?!費)")
_PARTIAL = re.compile(
    r"(?:大學部|日間部|學士班|日間學制)[^。；]{0,10}學生[^。；]{0,10}(?:為|均為|皆為)[^。；，]{0,8}會員"
    r"|(?:研究生|進修部|延畢生|在職專班)[^。；]{0,12}(?:不為|非為|不屬|不具|非)[^。；，]{0,8}會員")
_BLANKET = re.compile(
    r"(?:未規定|未盡|不足)[^。；]{0,8}(?:準用|適用|比照|依|參照)[^。；]{0,8}(?:中華民國憲法|憲法|憲政慣例|地方制度法|公職人員選舉罷免法|立法院[^。；]{0,8}法|行政程序法|行政訴訟法|民法|刑法)(?!第)"
    r"|(?:依|準用|比照|援用)[^。；，]{0,6}(?:國家|中央政府|立法院|行政院)?[^。；，]{0,4}憲政慣例")
_GRADES = re.compile(
    r"(?:學業|操行|德行|學期|平均)(?:平均)?(?:成績|評量|分數)[^。；]{0,12}(?:分以上|及格|等以上|名以內|百分之)"
    r"|(?:未|無|未曾|不得有|曾|有)受?[^。；]{0,6}(?:警告|小過|大過|申誡|記過|懲處)(?:以上)?[^。；]{0,4}(?:處分|紀錄|者)")
_BUYOUT = re.compile(r"(?:返還|歸還|繳回|補足|賠償|清償)[^。；]{0,16}(?:不予追究|不再追究|免予追究|不追究|免除其?責任|不移送|不予移送|不提告|不報案|視為未發生)")
_CHARITY = re.compile(
    r"(?:募款|募捐|勸募|募集(?:款項|善款|捐款))[^。；]{0,20}(?:救災|災民|受災|賑災|急難|弱勢|慈善|公益|重病)"
    r"|(?:救災|災民|受災|賑災|急難|弱勢|慈善|公益|重病)[^。；]{0,20}(?:募款|募捐|勸募|募集(?:款項|善款|捐款))")
_LAWNAME = re.compile(r"(?:法|條例|通則|章程|規程|規則|細則|辦法|綱要|標準|準則|要點|憲法)$")
_SELF = re.compile(r"本(?:法|條例|通則|章程|規程|規則|細則|辦法|綱要|標準|準則|要點)$")
_LINK = re.compile(r"^(?:[、及或與至，]|前段|後段|但書|規定|之|所定|各款|各項|序文){0,3}$")


def short_name(title: str) -> str:
    """去除校名與「學生會」前綴，取得法規簡稱。"""
    t = re.sub(r"\{\{.*?\}\}", "", title)
    t = re.sub(r"^.*?學生(?:自治)?會(?:[^，。]{0,12}分會)?", "", t)
    return re.sub(r"（.*?）|\(.*?\)", "", t).strip() or title


def _sentence_before(text: str, pos: int) -> str:
    start = max((text.rfind(c, 0, pos) for c in "。；："), default=-1)
    return text[start + 1:pos]


def _clause_before(text: str, pos: int) -> str:
    start = max((text.rfind(c, 0, pos) for c in "。；：，"), default=-1)
    return text[start + 1:pos]


def justified(text: str) -> bool:
    """釋明須同時具備四項，且每項至少十字。"""
    parts = re.split("(" + "|".join(JUSTIFY_KEYS) + ")[：:]", text)
    got = {parts[i]: parts[i + 1].strip("；;，, 。") for i in range(1, len(parts) - 1, 2)}
    return all(len(got.get(k, "")) >= 10 for k in JUSTIFY_KEYS)


def constitution_hits(t: str, lead: str = "") -> list[tuple[str, int, int, str]]:
    """回傳 (代碼, 起, 迄, 改寫建議)。引導語或前文為禁止規定者，不視為違反。"""
    hits = []
    if lead and re.search(r"不得|不適用|無效|應不受理|不予受理", lead):
        return hits
    for code, pats in CONSTITUTION.items():
        for pat, skip, tip in pats:
            for m in re.finditer(pat, t):
                start = max((t.rfind(c, 0, m.start()) for c in "。；"), default=-1) + 1
                ends = [i for i in (t.find(c, m.end()) for c in "。；") if i >= 0]
                sent = t[start:min(ends) if ends else len(t)]
                if (skip and re.search(skip, sent)) or re.search(r"不得|不應|禁止|無權|不因此|不致|避免|防止", t[start:m.start()]):
                    continue
                hits.append((code, m.start(), m.end(), tip))
                break
    return hits


class Linter:
    def __init__(self, law: Law, corpus: dict[str, Law] | None = None):
        self.law, self.corpus, self.out = law, corpus or {}, []
        self.full = "\n".join(a.title + "\n" + a.body() for a in law.articles)
        self.terms = self._defined_terms()

    def _defined_terms(self) -> list[str]:
        terms = set(re.findall(r"以下(?:簡|併|合)稱(?:為)?「?([^」）)，。]{2,15})", self.full))
        terms |= set(re.findall(r"所稱「?([^」，。：]{2,18}?)」?，(?:係)?指", self.full))
        for a in self.law.articles:
            for p in a.paras:
                for it in p.items:
                    m = re.match(r"「?([^：「」，。]{2,18})」?：(?:係)?指", it.text)
                    if m:
                        terms.add(m.group(1))
        return sorted(terms, key=len, reverse=True)

    def add(self, code: str, line: int, art: Article | None, excerpt: str, suggestion: str = "", message: str = "", severity: str = "") -> None:
        sev, name, why = RULES[code]
        self.out.append(Finding(code, severity or sev, line, art.label if art else "（全文）", excerpt.strip()[:60],
                                message or name, suggestion or why, self.law.path))

    # -- 主流程 ------------------------------------------------------------
    def run(self) -> list[Finding]:
        if not self.law.articles:
            self.out.append(Finding("F012", ERROR, 1, "（全文）", self.law.title, "找不到任何條文",
                                    "條文須以「第一條」開頭書寫。", self.law.path))
            return self.out
        self.check_format()
        self.check_refs()
        self.check_text()
        self.check_structure()
        for ln in self.law.bad_allow:
            self.add("M901", ln, None, self.law.lines[ln - 1])
        kept = []
        for f in self.out:
            waived = any(s <= f.line <= e and c in (f.code, "ALL") and w for s, e, c, w in self.law.allow)
            if RULES[f.code][0] == BLOCK:
                if waived:
                    kept.append(Finding("M902", WARN, f.line, f.article, f.excerpt, RULES["M902"][1], RULES["M902"][2], f.path))
                why = self.law.justify.get((f.line, f.code))
                if why is not None and f.code in JUSTIFIABLE:
                    if justified(why):
                        f.severity, f.message = WARN, f.message + "（已附釋明，提案時應一併公開，並由評議機關確認）"
                    else:
                        kept.append(Finding("M903", WARN, f.line, f.article, f.excerpt, RULES["M903"][1], RULES["M903"][2], f.path))
                kept.append(f)
            elif not waived:
                kept.append(f)
        seen, uniq = set(), []
        for f in sorted(kept, key=lambda f: (f.line, SEV_ORDER[f.severity], f.code)):
            key = (f.code, f.line, f.excerpt)
            if key not in seen:
                seen.add(key)
                uniq.append(f)
        self.out = uniq
        return uniq

    # -- 體例 --------------------------------------------------------------
    def check_format(self) -> None:
        law = self.law
        if re.search(r"[，。；：、,.;:]", law.title):
            self.add("F004", law.title_line, None, law.title)
        prev = None
        for a in law.articles:
            if prev is None:
                ok = a.num == 1 and a.sub == 0
                want = "第一條"
            else:
                ok = (a.num, a.sub) in ((prev.num + 1, 0), (prev.num, prev.sub + 1))
                want = f"第{int2cn(prev.num + 1)}條"
            if not ok:
                self.add("F001", a.line, a, a.raw, f"依序應為{want}")
            canon = f"第{int2cn(a.num)}條"
            if a.raw != canon:
                self.add("F002", a.line, a, a.raw, f"改為「{canon}」")
            if a.title and re.search(r"[，。；：]", a.title):
                self.add("F004", a.line, a, a.title)
            if not a.paras and a.title != "刪除":
                self.add("F012", a.line, a, a.raw)
            for p in a.paras:
                self._seq(a, p.items, "款")
                if len(p.items) == 1:
                    self.add("F010", p.items[0].line, a, p.items[0].text)
                if p.items and p.text and not p.text.endswith(("：", ":")):
                    self.add("F009", p.line, a, p.text[-20:], "改以「如下：」「下列……：」結尾")
                for it in p.items:
                    self._seq(a, it.subs, "目")
            prev = a
        last: dict[str, int] = {}
        for c in law.chapters:
            if c.kind == "章":
                last["節"] = 0
            if c.num != last.get(c.kind, 0) + 1:
                self.add("F007", c.line, None, f"第{int2cn(c.num)}{c.kind} {c.title}")
            last[c.kind] = c.num
            if re.search(r"[，。；：]", c.title):
                self.add("F004", c.line, None, c.title)
        for a, _, _, lv, t, ln in segments(law):
            if a.deleted:
                continue
            if not re.search(r"[。；：，」）]$|\{\{", t):
                self.add("F011", ln, a, t[-15:])
            for m in re.finditer(r"(?<=[\u4e00-\u9fff])[,;:?!]|[,;:?!](?=[\u4e00-\u9fff])", t):
                self.add("F008", ln, a, t[max(0, m.start() - 6):m.end() + 6])
            for m in re.finditer(r"，但(?!書)", t):
                if "；" not in t[:m.start()]:
                    self.add("F005", ln, a, t[max(0, m.start() - 8):m.end() + 8])

    def _seq(self, a: Article, items: list[Item], kind: str) -> None:
        for i, it in enumerate(items, 1):
            if it.num != i:
                self.add("F003", it.line, a, f"{int2cn(it.num)}、{it.text}", f"依序應為第{int2cn(i)}{kind}")
                break

    # -- 引用 --------------------------------------------------------------
    def check_refs(self) -> None:
        idx = {(a.num, a.sub): i for i, a in enumerate(self.law.articles)}
        for a, pi, ii, lv, t, ln in segments(self.law):
            ai = idx.get((a.num, a.sub), 0)
            for m in re.finditer(rf"本(?:法|條例|通則|章程|規程|規則|細則|辦法|準則|標準)第{NUM}條", t):
                self.add("R002", ln, a, m.group(0), f"改為「{re.sub('^本[^第]+', '', m.group(0))}」")
            for m in re.finditer(rf"本條第{NUM}項", t):
                self.add("R002", ln, a, m.group(0), f"改為「{m.group(0)[2:]}」")
            for m in re.finditer(rf"(?:第{NUM}條(?:之{NUM})?(?:第{NUM}項)?(?:第{NUM}款)?|前[條項款])之規定", t):
                self.add("R003", ln, a, m.group(0), f"改為「{m.group(0).replace('之規定', '規定')}」")
            for m in re.finditer(r"(?:依|按|照|適用|準用|遵守|參照)?(?:本會|學校|政府)?(?:相關|有關|其他|其它|各該)(?:之)?(?:法規|法令|規定|辦法|法律)", t):
                if re.match(r"其他(?:自治)?(?:法律|法規)另有", t[m.start():]) or re.search(r"(?:除|本章程|自治法律)[^，。]*$", t[:m.start()]) and "其他" in m.group(0):
                    continue
                self.add("R004", ln, a, t[max(0, m.start() - 4):m.end() + 6], "寫出法規名稱及條次")
            for m in re.finditer(rf"(?:第{NUM}條(?:、|及)){{2,}}第{NUM}條", t):
                nums = [cn2int(x) for x in re.findall(rf"第({NUM})條", m.group(0))]
                if None not in nums and all(b - c == 1 for b, c in zip(nums[1:], nums)):
                    self.add("R006", ln, a, m.group(0), f"改為「第{int2cn(nums[0])}條至第{int2cn(nums[-1])}條」")
            for m in re.finditer(r"前([二三四五六七八九十]*)項", t):
                n = cn2int(m.group(1)) if m.group(1) else 1
                prefix = t[max(0, m.start() - 1):m.start()]
                if prefix != "條" and n and pi < n:
                    self.add("R005", ln, a, t[max(0, m.start() - 4):m.end() + 8], f"本項為第{int2cn(pi + 1)}項，無前{m.group(1)}項可引用")
            if ai == 0 and re.search(r"前[二三四五六七八九十]*條", t):
                self.add("R005", ln, a, "前條", "第一條無前條可引用")
            for m in re.finditer(r"前([二三四五六七八九十]*)款", t):
                n = cn2int(m.group(1)) if m.group(1) else 1
                if lv == "款" and ii is not None and n and ii < n:
                    self.add("R005", ln, a, m.group(0), "無前款可引用")
            self._numbered_refs(a, ai, pi, t, ln, idx)

    def _numbered_refs(self, a: Article, ai: int, pi: int, t: str, ln: int, idx: dict) -> None:
        ctx_law: Law | None = self.law
        ctx_art: Article | None = a
        ctx_para: int | None = None
        prev_end = -1
        external = False
        for m in _REF.finditer(t):
            if not m.group(0):
                continue
            between = t[prev_end:m.start()] if prev_end >= 0 else None
            chained = between is not None and bool(_LINK.match(between))
            head = t[:m.start()]
            named = bool(_LAWNAME.search(head)) and not _SELF.search(head)
            if m.group("art"):
                if named:
                    ctx_law = self._lookup(head)
                    external = True
                elif not (chained and external):
                    ctx_law, external = self.law, False
                if m.group("art") == "前條":
                    ctx_law, external = self.law, False
                    ctx_art = self.law.articles[ai - 1] if ai > 0 else None
                else:
                    key = (cn2int(m.group("a")) or 0, cn2int(m.group("as") or "0") or 0)
                    if ctx_law is not None:
                        ctx_art = next((x for x in ctx_law.articles if (x.num, x.sub) == key), None)
                        if ctx_art is None:
                            code = "R001" if ctx_law is self.law else "R007"
                            self.add(code, ln, a, (short_name(ctx_law.title) if code == "R007" else "") + m.group("art"),
                                     f"「{short_name(ctx_law.title)}」共 {len(ctx_law.articles)} 條，查無此條")
                    else:
                        ctx_art = None
                ctx_para = None
            elif named:
                prev_end = m.end()
                ctx_law, ctx_art, external = None, None, True
                continue
            elif not chained:
                ctx_law, ctx_art, ctx_para, external = self.law, a, None, False
            code = "R001" if ctx_law is self.law else "R007"
            if ctx_art is not None and ctx_law is not None:
                where = "" if ctx_art is a and ctx_law is self.law else ctx_art.label
                if m.group("para"):
                    if m.group("para") == "前項":
                        ctx_para = pi - 1 if ctx_art is a else None
                    else:
                        ctx_para = (cn2int(m.group("p")) or 0) - 1
                        if ctx_para >= len(ctx_art.paras) or ctx_para < 0:
                            self.add(code, ln, a, where + m.group("para"), f"{ctx_art.label}僅有 {len(ctx_art.paras)} 項")
                            ctx_para = None
                if m.group("item"):
                    k = cn2int(m.group("k")) or 0
                    if ctx_para is not None and 0 <= ctx_para < len(ctx_art.paras):
                        pool = [ctx_art.paras[ctx_para]]
                    elif ctx_art is a and not m.group("art"):
                        pool = [ctx_art.paras[pi]] if ctx_art.paras[pi].items else ctx_art.paras
                    else:
                        pool = ctx_art.paras[:1] if ctx_art.paras and ctx_art.paras[0].items else ctx_art.paras
                    if not any(k in [i.num for i in p.items] for p in pool):
                        self.add(code, ln, a, where + (m.group("para") or "") + m.group("item"), "引用處查無此款")
            prev_end = m.end()

    def _lookup(self, head: str) -> Law | None:
        best = None
        for name, law in self.corpus.items():
            if head.endswith(name) and (best is None or len(name) > len(best[0])):
                best = (name, law)
        return best[1] if best else None

    # -- 用字、明確性、合法性 ------------------------------------------------
    def check_text(self) -> None:
        for a, pi, ii, lv, t, ln in segments(self.law):
            if a.deleted:
                continue
            masked = t
            for term in self.terms:
                masked = masked.replace(term, "◇" * len(term))
            self._vague(a, masked, t, ln, lv)
            for code, pat, tip in WORDS:
                for m in re.finditer(pat, t):
                    self.add(code, ln, a, t[max(0, m.start() - 5):m.end() + 5], tip)
            is_order = self.law.kind == "order"
            m = re.search(r"特?(制定|訂定)(?:本)?(法|條例|通則|章程|辦法|細則|規則|規程|準則|標準|之)", t) if a.num == 1 and not a.sub and pi == 0 else None
            if m:
                want = "訂定" if is_order else "制定"
                if m.group(1) != want:
                    self.add("W202", ln, a, t[max(0, m.start() - 6):m.end()], f"{'自治命令用「訂定」' if is_order else '經議會通過之章程及自治法律用「制定」'}")
            for m in re.finditer(r"[0-9０-９]+\s*[/／]\s*[0-9０-９]+(?=[\u4e00-\u9fff])|(?<![A-Za-z0-9./@_-])[0-9０-９]+(?![A-Za-z0-9./@_-])", t):
                self.add("W206", ln, a, t[max(0, m.start() - 5):m.end() + 5], "改用國字小寫")
            self._legal(a, t, ln)
            lead = a.paras[pi].text if lv != "項" else ""
            if re.search(r"不得[^。；]{0,8}(?:登記|擔任|參選|為候選人)", lead):
                m = re.search(r"(?:曾|犯|受)[^。；]{0,24}(?:罪|徒刑|拘役|判決確定|前科|保安處分)", t)
                if m:
                    self.add("C521", ln, a, t[max(0, m.start() - 4):m.end() + 8], f"依據：{RULES['C521'][2]}　改寫：{CONSTITUTION['C521'][1][2]}")
            for code, s0, e0, tip in constitution_hits(t, lead):
                self.add(code, ln, a, t[max(0, s0 - 4):e0 + 8], f"依據：{RULES[code][2]}　改寫：{tip}")
        self._charter()
        self._due_process()
        for concept, names in SYNONYMS:
            found = []
            for n in names:
                others = [o for o in names if o != n and n in o]
                txt = self.full
                for o in others:
                    txt = txt.replace(o, "")
                if n in txt:
                    found.append(n)
            if len(found) > 1:
                first = next((i for i, l in enumerate(self.law.lines, 1) if found[1] in l), 1)
                self.add("A117", first, None, "、".join(found), f"全文擇一使用，或以「以下簡稱」統一（概念：{concept}）")

    def _vague(self, a: Article, t: str, raw: str, ln: int, lv: str) -> None:
        taken: list[tuple[int, int]] = []
        for pat, tip in VAGUE:
            for m in re.finditer(pat, t):
                if any(m.start() < e and s < m.end() for s, e in taken):  # 「情節嚴重」已列，不再列「嚴重」
                    continue
                taken.append(m.span())
                self.add("A101", ln, a, raw[max(0, m.start() - 6):m.end() + 6], tip, f"「{raw[m.start():m.end()]}」未附判斷基準")
        for m in _FRAC.finditer(t):
            near = _clause_before(raw, m.start())[-28:]
            after = raw[m.end():m.end() + 14]
            if re.match(r"」?：", after) or re.match(r"指(?:超過)?$", near):  # 定義條文
                continue
            if not _BASIS.search(near) and not re.match(r"(?:以上)?(?:之)?(?:總額|出席|有效票|投票)", after):
                self.add("A102", ln, a, raw[max(0, m.start() - 10):m.end() + 8], "寫明「議員總額」「出席議員」「有效票」或其他分母")
        for m in _PERIOD.finditer(t):
            sent = _sentence_before(t, m.start())
            if not re.search(r"起|前|每|屆滿", sent[-60:]):
                self.add("A103", ln, a, raw[max(0, m.start() - 12):m.end() + 4], "改為「自○○之翌日起○日內」")
        for m in re.finditer(r"(?<![平同高均相對優特初中上下劣不此何甲乙丙丁頭親])等(?!(?:以?內|數字|字樣)|[級於待候同第值量分式差號距一二三四五六七八九十兩])", t):
            self.add("A104", ln, a, raw[max(0, m.start() - 8):m.end() + 6], "列舉已盡者刪除「等」；另有未列者，加列「其他經○○議決之事項」並分款")
        if lv in ("款", "目") and re.match(r"其他|其它", t):
            if not re.search(r"(?:依|經|由|為).{0,40}(?:規定|議決|決議|核定|認定|同意|通過|指定|公告|交辦|所定|定之)|依[^，。]{0,10}(?:法令|法律|法規|章程)|(?:規定|所定|明定)(?:之|應)", t):
                self.add("A105", ln, a, raw[:30], "改為「其他依自治法律規定……」或「其他經○○議決……」")
        for m in re.finditer(r"(?<!已)(?<!曾)經(?:書面)?(同意|核准|許可|核定|認可|審查|審核|議決|決議|通過|認定|核可|批准)", t):
            self.add("A106", ln, a, raw[max(0, m.start() - 8):m.end() + 4], f"寫明由誰{m.group(1)}，例如「經學生議會{m.group(1)}」")
        if lv == "項" and re.match(r"(?:應|得|須|不得)(?!票)(?![^，。]{0,20}(?:而未|者))", t):
            self.add("A106", ln, a, raw[:16], "句首補上行為主體")
        for m in re.finditer(r"應(?:予)?(?:公告|公布|發布|通知|送達|函送|提出|提報|召開|召集|補選|改選|移交|陳報|備查|答復|回復|繳還|退還)", t):
            sent = t[max(t.rfind(c, 0, m.start()) for c in "。；") + 1:]
            sent = re.split(r"[。；]", sent)[0]
            if not re.search(r"日|週|月|年|時|期|前|後|同時|當場|當日", sent):
                self.add("A108", ln, a, raw[max(0, m.start() - 6):m.end() + 8], "補上「自○○之翌日起○日內」")
        if re.search(r"及／或|及/或|和/或|與/或|及或", t):
            self.add("A110", ln, a, raw[:40], "擇一使用「及」或「或」")
        for m in re.finditer(r"原則上|以[^，。；]{1,16}為(?:原則|度)", t):
            self.add("A111", ln, a, raw[m.start():m.end()], "改寫為規則，並以但書列出例外")
        for m in re.finditer(r"(?:最終|最後)?解釋權|保留[^，。；]{0,10}(?:權利|之權)", t):
            self.add("A112", ln, a, raw[max(0, m.start() - 6):m.end() + 6], "刪除；解釋爭議由章程所定評議機關決定")
        if re.search(r"未盡事宜|未盡事項|如有未盡", t):
            self.add("A113", ln, a, raw[:40], "改為「本法未規定者，適用○○法規定」，或刪除")
        for m in re.finditer(r"任期(?:均|各|為|均為|各為)*(?:[一二三四]|半)(?:個)?(?:學年|學期|年)", t):
            if not re.search(r"起", a.body()):
                self.add("A114", ln, a, raw[max(0, m.start() - 6):m.end() + 6], "補上「自每年八月一日起至翌年七月三十一日止」")
        for s in re.split(r"[。；]", t):
            if len(s) > 100:
                self.add("A121", ln, a, s[:30], f"本句 {len(s)} 字，考慮分項或分款")
            m = re.search(r"及[^，。；、]{1,14}或|或[^，。；、]{1,14}及", s)
            if m:
                self.add("A125", ln, a, raw[raw.find(m.group(0)):][:30] if m.group(0) in raw else m.group(0))

    def _legal(self, a: Article, t: str, ln: int) -> None:
        body = a.body()
        neg = bool(re.search(r"不得|非經|不適用|移送|通報|轉介", t))
        m = re.search(r"罰金|罰鍰|罰款|沒入|拘留|沒收(?!保證金)", t)
        if m and not re.search(r"不得[^。]{0,12}" + m.group(0), t):
            self.add("L301", ln, a, t[max(0, m.start() - 8):m.end() + 8], "改用自治範圍內之效果，例如停止申請補助、停權、解職；損害賠償循民事途徑")
        if "會費" in body and re.search(r"(?:始|方)(?:得|可|能)[^。]{0,8}註冊|不得[^。]{0,4}註冊|未繳[^。]{0,20}註冊|(?:完成)?註冊[^。]{0,8}(?:應|須)[^。]{0,6}(?:先)?繳", t) and not re.search(r"不得(?:列為|作為|以)", t):
            self.add("L302", ln, a, t[:40], "刪除；會費與註冊程序應脫鉤")
        m = re.search(r"退學|開除學籍|記(?:大|小)?過|申誡(?=[^。]{0,6}學校)|操行(?:成績)?|扣(?:減)?學分|不予畢業|留校察看", t)
        if m and not re.search(r"退學者|因退學|或退學|、退學|受[^。]{0,8}(?:記過|退學)|學校[^。]{0,10}(?:權責|權限)|不得", t):
            self.add("L303", ln, a, t[max(0, m.start() - 8):m.end() + 8], "刪除，或改為「移請學校依學生獎懲規定處理」")
        if re.search(r"未(?:依規定)?繳[^。]{0,12}會費", t) and re.search(r"(?:喪失|停止|不得|無)[^。]{0,10}(?:選舉|被選舉|投票|罷免|連署|登記)", t) and not re.search(r"不得(?:以|因)", t):
            self.add("L304", ln, a, t[:40], "改以活動費優惠、補助申請順序等福利差異處理")
        if re.search(r"性騷擾|性侵害|性霸凌|性別事件|師生戀", t) and re.search(r"調查|審理|審議|懲處|評議", t) and not neg:
            self.add("L305", ln, a, t[:40], "改為「知悉後移由學校性別平等教育委員會處理」")
        if re.search(r"本會[^。]{0,6}(?:為|係|具)[^。]{0,10}(?:公法人|法人)", t):
            self.add("L306", ln, a, t[:40], "改為「為由全校學生選舉產生之學生自治組織」")
        if re.search(r"溯及|追溯(?:至|自)", t) and not re.search(r"不(?:溯及|追溯)|不得", t):
            self.add("L307", ln, a, t[:40])
        for m in re.finditer(r"(?:學校|校方|校長|學務處|教務處|總務處|教師|指導老師|系所|教職員)(?:均|並)?(?:應|不得|須)", t):
            if not re.search(r"依[^。]{0,24}(?:法|細則|規程|辦法)|本會得請求|請求學校", t):
                self.add("L309", ln, a, t[max(0, m.start() - 4):m.end() + 10], "寫明國家法令條次，或改為「本會得請求學校……」")
        m = _LIMITED.search(t)
        if m and not re.search(r"仍|不影響|不因|不得|不以|不論|無論", _sentence_before(t, m.start()) + m.group(0)):
            self.add("L312", ln, a, m.group(0), "改寫為「具有本校學籍之學生，為本會當然會員」；差別待遇限於活動優惠等福利")
        m = _PARTIAL.search(t)
        if m:
            self.add("L313", ln, a, m.group(0), "以學籍為唯一標準；各學制需求以保障名額或另設次級組織處理")
        m = _BLANKET.search(t)
        if m and "不適用" not in _sentence_before(t, m.start()) + t[m.start():m.end() + 30]:
            self.add("L314", ln, a, m.group(0), "把需要的內容寫進條文；確要準用者，指明法律名稱及條次")
        m = _BUYOUT.search(t)
        if m and "不得" not in _sentence_before(t, m.start()) + m.group(0):
            self.add("L317", ln, a, m.group(0), "刪除；改為「約定分期返還或和解者，應經學生議會同意，並不得以不移請司法機關處理為條件」")
        m = _CHARITY.search(t)
        if m and not re.search(r"不得|公益勸募條例|協助宣傳", _sentence_before(t, m.start()) + t[m.start():m.end() + 20]):
            self.add("L316", ln, a, m.group(0), "改為協助宣傳本校或取得許可之團體辦理之募款；為會務或活動籌款者，寫明用途")
        m = _GRADES.search(t)
        if m and re.search(r"候選|參選|登記|擔任|任職|資格|幹部", a.body()) and not re.search(r"不得(?:以|因|要求)|補助|獎學金|獎助", t):
            self.add("L315", ln, a, m.group(0), "刪除；改以修業期間、任期內不會畢業，及會內解職或未移交紀錄為要件")
        m = re.search(_INDIRECT, t)
        if m and not re.search(r"代理|代行|出缺|不能行使|補選|議長|主席|繼任", _sentence_before(t, m.start()) + m.group(0)):
            self.add("L311", ln, a, m.group(0), "會長改由全校學生直選，行政權交由議會選出之執行長；或先函詢學校確認")
        for m in re.finditer(r"(?:另(?:行)?(?:以[^，。]{0,8})?(?:定|訂|訂定|制定|規定)之|另定之|另訂之)", t):
            if not re.search(r"由[^，。]{2,14}(?:以[^，。]{2,8})?$", t[:m.start()].split("，")[-1]) and not re.search(r"以(?:自治)?(?:法律|命令|法規)", m.group(0)):
                self.add("L310", ln, a, t[max(0, m.start() - 14):m.end()], "改為「……之辦法，由○○定之」，並寫明授權事項")

    def _due_process(self) -> None:
        """不利處置之程序及救濟；章程由程序法補充，不在此檢查。"""
        if self.law.kind == "charter":
            return
        for a, pi, _, lv, t, ln in segments(self.law):
            lead = a.paras[pi].text if lv != "項" else ""
            if "不得" in lead:
                continue
            # 「至解職之日止」等僅作為時點者，不是處置
            m = next((x for x in re.finditer(_SANCTION, t)
                      if not re.search(r"不得|不服|恢復|尚未", t[max(0, x.start() - 16):x.start()] + t[x.end():x.end() + 6])
                      and not re.match(r"之翌?日|[、或]出缺|時，", t[x.end():])), None)
            if not m:
                continue
            if not re.search(r"陳述意見|答辯|申辯|到場陳述", self.full):
                self.add("C516", ln, a, t[max(0, m.start() - 8):m.end() + 8], "增訂：「○○作成前項決定前，應以書面通知行為人自收受通知之翌日起七日內陳述意見。」")
            if not re.search(r"聲請評議|聲請重行|評議委員會|學生法院|不服[^。]{0,30}得|救濟", self.full):
                self.add("C517", ln, a, t[max(0, m.start() - 8):m.end() + 8], "增訂：「不服前項決定者，得自收受書面通知之翌日起三十日內，向評議委員會聲請評議。」")
            return

    def _charter(self) -> None:
        """牴觸章程之檢查；需數字比對者，僅於 --corpus 含章程時進行。"""
        law = self.law
        if law.kind == "charter":
            return
        for a, pi, _, lv, t, ln in segments(law):
            lead = a.paras[pi].text if lv != "項" else ""
            m = re.search(r"(?:不受|排除|不適用|優先於|停止適用)[^。；]{0,8}(?:組織章程|本會章程|學生會章程)(?!第[^。；]{1,12}(?:但書|規定之程序))"
                          r"|章程[^。；]{0,12}(?:牴觸|不一致|不同|衝突)[^。；]{0,8}(?:依|以|適用)本(?:法|條例|辦法|細則|規則)", t)
            if m and not re.search(r"不得", t[:m.start()] + lead):
                self.add("C601", ln, a, t[max(0, m.start() - 6):m.end() + 8], "刪除；需變更章程所定事項者，依章程修正程序辦理")
            if law.kind == "order" and not re.search(r"依(?:據)?[^。]{2,40}(?:法|條例|通則|章程)第[^。]{1,6}條", law.articles[0].body()):
                m = re.search(_SANCTION + r"|罰款|應(?:負擔|繳納|賠償)", t)
                if m and "不得" not in t[:m.start()]:
                    self.add("C607", ln, a, t[max(0, m.start() - 8):m.end() + 8], "先於自治法律增訂授權條文，寫明授權事項及範圍，再訂定本命令")
        # 聯邦制另有總章程；分會法規應與分會組織章程比對
        charter = self.corpus.get("組織章程") or next((x for x in self.corpus.values() if x.kind == "charter"), None)
        if charter is None:
            return
        base = "\n".join(a.body() for a in charter.articles)
        role = r"(副會長|會長|議員|評議委員|選舉委員)[^。；，]{0,6}之?任期(?:為)?([一二三四半])(?:學)?(年|學期)"
        terms = {m.group(1): m.group(2) + m.group(3) for m in re.finditer(role, base)}
        seat = r"(?:(評議委員會|選舉委員會)置(?:評議|選舉)?委員|置(副會長|會長|副議長|議長|秘書長))([一二三四五六七八九十]+)人"
        seats = {m.group(1) or m.group(2): m.group(3) for m in re.finditer(seat, base)}
        fr = r"([二三四五六七八九十百]+分之[一二三四五六七八九十百]+|過半數)"
        marks = [("學生議會開會額數", r"議員總額" + fr + r"(?:以上)?(?:之)?出席[^。；]{0,4}始得開會"),
                 ("彈劾案提議門檻", r"彈劾案[^。；]{0,8}議員總額" + fr + r"[^。；]{0,4}提議"),
                 ("彈劾案移送門檻", r"議員總額" + fr + r"[^。；]{0,4}同意後，移送評議"),
                 ("覆議維持原決議門檻", r"覆議[^。]{0,40}出席議員" + fr + r"[^。；]{0,6}維持原決議"),
                 ("章程修正出席門檻", r"(?:章程修正案|修正本?章程)[^。]{0,40}議員總額" + fr + r"[^。；]{0,4}出席")]
        limits = {n: m.group(1) for n, p in marks if (m := re.search(p, base))}
        for a, pi, _, lv, t, ln in segments(law):
            for m in re.finditer(role, t):
                if m.group(1) in terms and terms[m.group(1)] != m.group(2) + m.group(3):
                    self.add("C602", ln, a, m.group(0), f"章程所定{m.group(1)}任期為{terms[m.group(1)]}；改為引用章程，或先修正章程")
            for m in re.finditer(seat, t):
                k = m.group(1) or m.group(2)
                if k in seats and seats[k] != m.group(3):
                    self.add("C603", ln, a, m.group(0), f"章程所定為{seats[k]}人；改為引用章程，或先修正章程")
            for n, p in marks:
                m = re.search(p, t)
                if m and n in limits and limits[n] != m.group(1):
                    self.add("C604", ln, a, m.group(0), f"章程所定{n}為{limits[n]}；改為引用章程，或先修正章程")

    # -- 結構 --------------------------------------------------------------
    def check_structure(self) -> None:
        law = self.law
        first = law.articles[0]
        fb = first.body()
        if not re.search(r"依(?:據)?[^。]{2,60}(?:規定)?[^。]{0,6}(?:制定|訂定)|為[^。]{4,80}(?:制定|訂定)|除[^。]{2,30}外，依本", fb):
            self.add("S402", first.line, first, fb[:30], "例如「本法依○○第○條第○項規定制定之」")
        if law.kind == "order" and not re.search(r"依(?:據)?[^。]{2,40}第[^。]{1,6}條", fb):
            self.add("L308", first.line, first, fb[:40], "第一條寫明「依○○法第○條第○項規定訂定之」")
        tail = "\n".join(a.body() for a in law.articles[-3:])
        if not re.search(r"施行(?!細則)|生效", tail):
            self.add("S403", law.articles[-1].line, law.articles[-1], law.articles[-1].body()[:30], "末條寫「本法自公布日施行」")
        for name, pat in STRUCTURE.get(law.kind, []):
            if not re.search(pat, self.full):
                self.add("S401", law.title_line or 1, None, name, f"補充「{name}」；確無必要者以 allow-file 註記並附理由", f"{KINDS.get(law.kind, '')}通常應有「{name}」")


# ---------------------------------------------------------------------------
# 輸出
# ---------------------------------------------------------------------------
def lint_text(text: str, path: str = "", kind: str = "", corpus: dict[str, Law] | None = None) -> tuple[Law, list[Finding]]:
    law = parse(text, path, kind)
    return law, Linter(law, corpus).run()


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(x for x in p.rglob("*") if x.suffix in (".md", ".txt") and x.name.lower() != "readme.md")
        elif p.exists():
            files.append(p)
        else:
            raise SystemExit(f"找不到檔案：{p}")
    return files


def render_text(law: Law, fs: list[Finding], hidden: int) -> str:
    out = [f"■ {law.title or law.path}（{KINDS.get(law.kind, law.kind)}，{len(law.articles)} 條）{law.path}"]
    for f in fs:
        out.append(f"  [{f.severity}] {f.code} 第 {f.line} 行 {f.article}：{f.message}")
        out.append(f"      原文：{f.excerpt}")
        out.append(f"      建議：{f.suggestion}")
    n = {s: sum(f.severity == s for f in fs) for s in (BLOCK, ERROR, WARN, INFO)}
    if n[BLOCK]:
        out.append(f"  ⛔ 攔截 {n[BLOCK]} 項：改寫或釋明前，不得輸出定稿或提案。")
    out.append(f"  小計：攔截 {n[BLOCK]}、錯誤 {n[ERROR]}、警告 {n[WARN]}、提示 {n[INFO]}" + (f"（另有 {hidden} 則較低等級未顯示，加 --level info 查看）" if hidden else ""))
    return "\n".join(out)


def render_md(law: Law, fs: list[Finding]) -> str:
    out = [f"## {law.title}", "", "| 等級 | 代碼 | 條次 | 原文 | 問題 | 建議 |", "|---|---|---|---|---|---|"]
    esc = lambda s: s.replace("|", "｜").replace("\n", " ")
    out += [f"| {f.severity} | {f.code} | {f.article} | {esc(f.excerpt)} | {esc(f.message)} | {esc(f.suggestion)} |" for f in fs]
    return "\n".join(out if fs else out[:2] + ["未發現問題。"]) + "\n"


GATE_NOTE = ("本報告以文字樣式比對，只能提示疑義，不能認定違憲或合憲。國家法令是否違憲，由憲法法庭判斷；"
             "本會法規有無牴觸章程，由本會評議機關決定。")


def gate_md(results: list[tuple[Law, list[Finding]]], has_charter: bool) -> str:
    """防違憲攔截報告。"""
    out = ["# 合憲性檢核報告", ""]
    total = sum(1 for _, fs in results for f in fs if f.severity == BLOCK)
    doubt = sum(1 for _, fs in results for f in fs if f.severity != BLOCK and f.code[0] == "C")
    out += [f"**結果：{'攔截，不得輸出定稿' if total else '未發現應攔截事項'}**　攔截 {total} 項，其他合憲性疑義 {doubt} 項。", ""]
    if not has_charter:
        out += ["未提供組織章程，任期、員額及門檻有無牴觸章程，未經檢查。", ""]
    esc = lambda x: x.replace("|", "｜").replace("\n", " ")
    for law, fs in results:
        rows = [f for f in fs if f.severity == BLOCK or f.code[0] == "C" or f.code in ("M902", "M903")]
        out += [f"## {law.title}", ""]
        if not rows:
            out += ["未發現應攔截事項。", ""]
            continue
        out += ["| 結果 | 代碼 | 條次 | 原文 | 疑義 | 依據及改寫 | 得否釋明 |", "|---|---|---|---|---|---|---|"]
        for f in rows:
            basis = f.suggestion if f.suggestion.startswith("依據") else f"依據：{RULES[f.code][2]}　改寫：{f.suggestion}"
            can = "得" if f.code in JUSTIFIABLE else ("否" if RULES[f.code][0] == BLOCK else "不適用")
            out.append(f"| {f.severity} | {f.code} | {f.article} | {esc(f.excerpt)} | {esc(f.message)} | {esc(basis)} | {can} |")
        out.append("")
    return "\n".join(out + ["---", "", GATE_NOTE]) + "\n"


def blocked(law: Law, corpus: dict[str, Law] | None = None) -> list[Finding]:
    """供輸出程式使用：回傳仍應攔截之事項。"""
    return [f for f in Linter(law, corpus).run() if f.severity == BLOCK]


def rules_md() -> str:
    names = {"F": "體例", "R": "引用", "A": "明確性（灰色地帶）", "W": "用字用語", "L": "合法性風險", "C": "合憲性（防違憲攔截）", "S": "結構", "M": "註記"}
    out, cur = [], ""
    for code, (sev, name, why) in RULES.items():
        if code[0] != cur:
            cur = code[0]
            out += ["", f"## {names[cur]}", "", "| 代碼 | 等級 | 檢核項目 | 理由 |", "|---|---|---|---|"]
        out.append(f"| {code} | {sev} | {name} | {why} |")
    return "\n".join(out).strip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lawlint", description="臺灣學生自治法規明確性檢核")
    ap.add_argument("paths", nargs="*", help="法規檔案或資料夾（.md、.txt）；「-」表示標準輸入")
    ap.add_argument("--type", default="", choices=[""] + list(KINDS), help="指定法規類型；未指定時依名稱判斷")
    ap.add_argument("--corpus", action="store_true", help="將所有輸入視為同一套法規，檢查跨法規引用")
    ap.add_argument("--level", default="warning", choices=list(LEVELS), help="顯示的最低等級（預設 warning）")
    ap.add_argument("--fail-on", default="error", choices=list(LEVELS) + ["never"], help="達到此等級時回傳非零結束碼（預設 error）")
    ap.add_argument("--format", default="text", choices=["text", "md", "json", "github"])
    ap.add_argument("--gate", action="store_true", help="輸出防違憲攔截報告（Markdown）；有攔截事項時結束碼為 2")
    ap.add_argument("--rules", action="store_true", help="列出全部規則後結束")
    ns = ap.parse_args(argv)
    if ns.rules:
        print(rules_md())
        return 0
    if not ns.paths:
        ap.error("請指定檔案或資料夾")
    texts = [("-", sys.stdin.read())] if ns.paths == ["-"] else [(str(p), p.read_text(encoding="utf-8-sig")) for p in collect(ns.paths)]
    laws = [parse(t, p, ns.type) for p, t in texts]
    corpus = {short_name(l.title): l for l in laws if l.title} if ns.corpus else {}
    if ns.gate:
        results = [(law, Linter(law, corpus).run()) for law in laws]
        print(gate_md(results, any(l.kind == "charter" for l in laws) and ns.corpus))
        return 2 if any(f.severity == BLOCK for _, fs in results for f in fs) else 0
    worst, records, chunks = 9, [], []
    for law in laws:
        fs = Linter(law, corpus).run()
        worst = min([worst] + [SEV_ORDER[f.severity] for f in fs])
        shown = [f for f in fs if SEV_ORDER[f.severity] <= LEVELS[ns.level]]
        if ns.format == "json":
            records.append({"path": law.path, "title": law.title, "type": law.kind, "articles": len(law.articles), "findings": [asdict(f) for f in shown]})
        elif ns.format == "md":
            chunks.append(render_md(law, shown))
        elif ns.format == "github":
            gh = {BLOCK: "error", ERROR: "error", WARN: "warning", INFO: "notice"}
            chunks += [f"::{gh[f.severity]} file={f.path},line={f.line},title={f.code} {f.message}::{f.article}：{f.excerpt}　建議：{f.suggestion}" for f in shown]
        else:
            chunks.append(render_text(law, shown, len(fs) - len(shown)))
    print(json.dumps(records, ensure_ascii=False, indent=2) if ns.format == "json" else "\n\n".join(chunks) if ns.format != "github" else "\n".join(chunks))
    if ns.fail_on == "never" or worst > LEVELS[ns.fail_on]:
        return 0
    return 2 if worst == SEV_ORDER[BLOCK] else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
