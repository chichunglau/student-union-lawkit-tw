#!/usr/bin/env python3
"""doclint：學生自治公文及裁判書檢核。

    python doclint.py 函.md
    python doclint.py 評議決定書.md --format json

檔案開頭以註解指定類型，例如 <!-- doclint: type=letter -->。
可用類型：letter 函、notice 公告、meeting 開會通知單、memo 簽、decree 令、minutes 會議紀錄、
judgment 判決性質之決定書、ruling 裁定性質之裁定書。

結束碼：0 通過；1 有錯誤；2 有攔截事項（冒用機關名義、違憲疑義、逾越權限）。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path

try:
    from . import remedy
    from .lawlint import BLOCK, ERROR, INFO, RULES as LAW_RULES, WARN, Article, Finding, Law, Linter, Para, SEV_ORDER, cn2int, collect, constitution_hits, int2cn, parse, short_name
except ImportError:  # 於技能資料夾內單獨執行
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import remedy
    from lawlint import BLOCK, ERROR, INFO, RULES as LAW_RULES, WARN, Article, Finding, Law, Linter, Para, SEV_ORDER, cn2int, collect, constitution_hits, int2cn, parse, short_name

TYPES = {"letter": "函", "notice": "公告", "meeting": "開會通知單", "memo": "簽", "decree": "令", "minutes": "會議紀錄",
         "judgment": "評議決定書（判決）", "ruling": "評議裁定書（裁定）"}
COURT = ("judgment", "ruling")

RULES: dict[str, tuple[str, str, str]] = {
    "D701": (ERROR, "缺少必要欄位", "該類文書通常應記載之事項未出現。"),
    "D702": (WARN, "主旨過長或分項", "文書處理手冊：主旨為全文精要，不分項，一段完成。"),
    "D703": (WARN, "主旨缺少期望語", "例如「請查照」「請鑒核」「請核示」；受文者才知道要做什麼。"),
    "D704": (WARN, "期望語重複", "文書處理手冊：概括之期望語列入主旨，不在辦法段內重複。"),
    "D705": (WARN, "稱謂不一致", "對同一受文者只用一種直接稱謂；自稱用「本會」。"),
    "D706": (WARN, "日期未用民國紀年", "寫「中華民國一百十五年十二月二十二日」或「中華民國115年12月22日」。"),
    "D707": (INFO, "尚有未填資料", "發文前逐一填妥；不得由 AI 代填文號、日期或姓名。"),
    "D708": (ERROR, "分項編號不連續", "依一、（一）、1、（1）順序。"),
    "D709": (WARN, "期限或對象不明確", "文書處理手冊：准駁性、建議性及判斷性用語必須明確肯定。"),
    "D710": (ERROR, "未遮蔽個人資料", "公告及決定書應遮蔽學號、身分證統一編號、電話及地址。"),
    "D711": (BLOCK, "冒用機關或法院名義", "學生自治組織只能以自己名義行文；不得使人誤認為學校、政府機關或國家法院之文書。"),
    "D712": (ERROR, "不利決定未載明理由或救濟", "憲法第十六條；釋字第四九一號：應附記理由，並表明救濟方法、期間及受理機關。"),
    "D713": (ERROR, "引用之會內條文不存在", "以 --laws 指定法規資料夾時檢查。"),
    "D714": (WARN, "提告用語有誤", "刑事訴訟法第二百三十七條：告訴乃論之罪，自知悉犯人之時起六個月內提出；聲明「保留」不會使期間停止。學生會屬非法人團體者，以團體名義送件僅屬告發。"),
    "J801": (ERROR, "決定書缺少必要事項", "參照行政訴訟法第二百零九條：當事人、主文、事實、理由、日期；另應有委員姓名及救濟教示。"),
    "J802": (WARN, "主文夾帶理由", "主文只寫結論，使承辦人不讀理由也能執行。"),
    "J803": (ERROR, "主文與理由不一致", "參照行政訴訟法再審事由：判決理由與主文顯有矛盾。"),
    "J804": (ERROR, "理由未引用法規條次", "沒有條次，當事人無法檢驗結論。"),
    "J805": (WARN, "理由缺少涵攝", "理由應依序寫出：規範內容、認定之事實及證據、事實如何該當規範、結論。"),
    "J806": (BLOCK, "受理不得受理之案件", "成績、學籍、獎懲、校園性別事件及校園霸凌事件，應不受理並移送學校權責單位。"),
    "J807": (BLOCK, "主文逾越權限", "評議機關不得諭知刑罰、罰鍰、記過、退學或命道歉。"),
    "J808": (WARN, "未載明評議額數", "寫明評議委員總額、出席人數及同意人數，供查驗議決是否合法。"),
}

_TYPE = re.compile(r"<!--\s*doclint:\s*type\s*=\s*(\w+)\s*-->")
_OWN = re.compile(r"學生(?:自治)?會|學生議會|評議委員會|選舉委員會|學生法院|學會|聯合會|社$|自治組織")
_STATE = re.compile(r"(?:臺灣|福建|台灣)?[\u4e00-\u9fff]{0,6}(?:地方|高等|最高|行政|智慧財產及商業|少年及家事)法院|憲法法庭|司法院|行政院|教育部|(?:市|縣)政府|檢察署")
_WISH = re.compile(r"請(?:查照|鑒核|核示|備查|照辦|核備|同意|准予|惠予|惠允|出席|公告|轉知|辦理|撥冗|協助|轉行|見復|依說明)|查照(?:轉知|辦理|見復|惠復)|鑒核|核示")
_PII = [(r"[A-Z][12]\d{8}", "身分證統一編號"), (r"09\d{2}[- ]?\d{3}[- ]?\d{3}", "行動電話"), (r"(?<![\d年月日第])\b[A-Za-z]?\d{8,10}\b", "學號或號碼")]
_ADVERSE = re.compile(r"撤銷[^。；]{0,10}(?:補助|資格|登記)|停止[^。；]{0,14}(?:資格|職務)|不予(?:補助|受理|核准)|駁回|解除[^。；]{0,4}職務|命[^。；]{0,8}返還")

FIELDS: dict[str, list[tuple[str, str]]] = {
    "letter": [("受文者", r"^受文者："), ("發文日期", r"^發文日期："), ("發文字號", r"^發文字號："), ("速別", r"^速別："), ("附件", r"^附件："),
               ("主旨", r"^主旨："), ("正本", r"^正本："), ("署名", r"^(?:代理)?(?:會長|議長|主任委員|院長|社長|理事長|(?:[\u4e00-\u9fff]{1,6}部)?部長)")],
    "notice": [("發文日期", r"^發文日期："), ("發文字號", r"^發文字號："), ("主旨", r"^主旨："), ("依據", r"^依據："), ("公告事項", r"^公告事項："),
               ("署名", r"^(?:代理)?(?:會長|議長|主任委員|院長|社長|理事長)")],
    "meeting": [("受文者", r"^受文者："), ("發文日期", r"^發文日期："), ("發文字號", r"^發文字號："), ("開會事由", r"^開會事由："), ("開會時間", r"^開會時間："),
                ("開會地點", r"^開會地點："), ("主持人", r"^主持人："), ("聯絡人及電話", r"^聯絡人"), ("出席者", r"^出席者："), ("備註或議程", r"^(?:備註|議程)：")],
    "memo": [("簽辦單位", r"^簽\s*於|^#.*簽"), ("主旨", r"^主旨："), ("說明", r"^說明："), ("擬辦", r"^擬辦："), ("承辦人", r"^承辦人|敬陳|^會簽")],
    "decree": [("發文日期", r"^發文日期："), ("發文字號", r"^發文字號："), ("制定、修正或廢止之意旨", r"^(?:茲)?(?:制定|訂定|修正|廢止)"),
               ("署名", r"^(?:代理)?(?:會長|議長|主任委員|院長)")],
    "minutes": [("時間", r"^(?:時間|開會時間)："), ("地點", r"^(?:地點|開會地點)："), ("主席", r"^主席："), ("紀錄", r"^紀錄："), ("出席", r"^出席"),
                ("議決或決議", r"議決|決議"), ("散會時間", r"^散會")],
}


def doc_type(text: str) -> str:
    m = _TYPE.search(text)
    return m.group(1) if m and m.group(1) in TYPES else ""


class Doc:
    """逐行讀取之文書；head 為標題，sections 為段名對應內容。"""

    def __init__(self, text: str, path: str = ""):
        self.path, self.type, self.lines = path, doc_type(text), []
        inside = False
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if inside:
                inside = "-->" not in line
                continue
            if line.startswith("<!--"):
                inside = "-->" not in line
                continue
            line = re.sub(r"\*\*|<!--.*?-->", "", line)
            line = re.sub(r"^>\s?", "", line)
            if line and not re.fullmatch(r"-{3,}", line):
                self.lines.append((n, line))
        self.title = next((re.sub(r"^#+\s*", "", t) for _, t in self.lines if t.startswith("#")), "")
        self.title_line = next((n for n, t in self.lines if t.startswith("#")), 1)
        self.sections: dict[str, list[tuple[int, str]]] = {}
        cur = ""
        for n, t in self.lines:
            m = re.match(r"^#{2,}\s*(\S.*)$", t) or re.match(r"^(主旨|說明|辦法|擬辦|依據|公告事項|備註|議程|正本|副本|附件|出席者|列席者)：(.*)$", t)
            if m:
                cur = re.sub(r"\s|　", "", m.group(1))
                self.sections.setdefault(cur, [])
                if m.lastindex and m.lastindex > 1 and m.group(2).strip():
                    self.sections[cur].append((n, m.group(2).strip()))
            elif cur:
                self.sections[cur].append((n, t))

    def sec(self, name: str) -> str:
        return "\n".join(t for _, t in self.sections.get(name, []))

    @property
    def text(self) -> str:
        return "\n".join(t for _, t in self.lines)


def cited(doc: Doc, laws: dict[str, Law]) -> list[Finding]:
    """檢查文書引用之會內法規條、項、款是否存在；僅檢查寫明法規名稱者。"""
    art = Article(1, 0, "第一條", "", 1, paras=[Para("文書", 1)])
    probe = Linter(Law(path=doc.path, articles=[art]), laws)
    for n, t in doc.lines:
        probe._numbered_refs(art, 0, 0, t, n, {})
    sev, name, _ = RULES["D713"]
    return [Finding("D713", sev, f.line, "引用", f.excerpt, name, f.suggestion, doc.path) for f in probe.out if f.code == "R007"]


def lint(doc: Doc, laws: dict[str, Law] | None = None) -> list[Finding]:
    out: list[Finding] = cited(doc, laws) if laws else []

    def add(code: str, line: int, where: str, excerpt: str, tip: str = "", msg: str = "") -> None:
        sev, name, why = RULES[code]
        out.append(Finding(code, sev, line, where, excerpt.strip()[:60], msg or name, tip or why, doc.path))

    full, court = doc.text, doc.type in COURT
    # 名義
    issuer = re.sub(r"[\s　]", "", doc.title)
    if doc.type == "memo" and not _STATE.search(issuer):
        pass  # 簽為內部文書，標題不需冠全銜
    elif not _OWN.search(re.sub(r"(?:函|公告|令|簽|開會通知單|會議紀錄|評議決定書|評議裁定書|判決|裁定|書)$", "", issuer)):
        add("D711", doc.title_line, "標題", doc.title or "（無標題）", "標題寫明學生自治組織全銜，例如「國立範例大學學生會　函」")
    elif _STATE.search(issuer):
        add("D711", doc.title_line, "標題", doc.title)
    for n, t in doc.lines:
        if re.search(r"以國家名義|國徽|^(?:審判長)?法\s*官", t) and "學生法官" not in t:
            add("D711", n, "署名", t, "評議委員或學生法官署名；不得使用國家法院之職稱及標誌")
    # 必要欄位
    for name, pat in FIELDS.get(doc.type, []):
        if not any(re.search(pat, t) for _, t in doc.lines):
            add("D701", doc.title_line, "全文", name, f"補上「{name}」")
    # 編號
    want: dict[int, int] = {}
    for n, t in doc.lines:
        m = re.match(r"^(?:([一二三四五六七八九十]+)、|（([一二三四五六七八九十]+)）|([0-9]+)[、.．]|（([0-9]+)）)", t)
        if not m:
            if re.match(r"^#|^[\u4e00-\u9fff]{2,5}：", t):
                want = {}
            continue
        lv = next(i for i in range(4) if m.group(i + 1))
        num = cn2int(m.group(lv + 1)) or 0
        want = {k: v for k, v in want.items() if k <= lv}
        if num != want.get(lv, 0) + 1:
            add("D708", n, "分項", t[:20], f"依序應為{int2cn(want.get(lv, 0) + 1)}")
        want[lv] = num
    # 日期、未填、明確性
    for n, t in doc.lines:
        if re.search(r"(?:19|20)\d{2}\s*[年/-]", t):
            add("D706", n, "日期", t)
        if re.search(r"[○〇]{1,}|\{\{|【(?:待補|請填)", t) and not re.search(r"^受文者：", t):
            add("D707", n, "全文", t)
        for m in re.finditer(r"儘速|儘快|盡速|盡快|適時|(?<!期)及時(?!間)|近期|日後|(?:相關|有關)(?:單位|人員|規定|事宜)", t):
            add("D709", n, "全文", t[max(0, m.start() - 8):m.end() + 8], "寫出日期、機關名稱或法規條次")
        m = re.search(r"保留[^。；，]{0,8}(?:追訴|追究|訴訟|告訴)[^。；，]{0,4}(?:權|權利)", t)
        if m:
            add("D714", n, "全文", t[max(0, m.start() - 8):m.end() + 6], "刪除，或改寫已採取的行動及日期；另在案件登記表記下告訴期限之末日")
        m = re.search(r"本會[^。；]{0,16}(?:提出|提起)[^。；]{0,4}告訴(?!期)", t)
        if m and not re.search(r"不得|不代替|個人名義|本人|被害人|不使用", t):
            add("D714", n, "全文", t[max(0, m.start() - 4):m.end() + 6], "改為「報案」或「告發」；須告訴乃論者，由被害人本人提出告訴")
    # 個資
    if doc.type in ("notice", "minutes", *COURT):
        for n, t in doc.lines:
            if re.match(r"^(?:發文字號|聯絡人|案號)", t) or "字第" in t:
                continue
            for pat, name in _PII:
                m = re.search(pat, t)
                if m:
                    add("D710", n, "個人資料", t[max(0, m.start() - 6):m.start()] + "（已隱去）", f"遮蔽{name}")
                    break
    # 主旨
    if "主旨" in doc.sections:
        sec = doc.sections["主旨"]
        text = "".join(t for _, t in sec)
        n = sec[0][0] if sec else doc.title_line
        if len(text) > 120 or any(re.match(r"^[一二三四五六七八九十]+、", t) for _, t in sec):
            add("D702", n, "主旨", text, f"現有 {len(text)} 字；細節移至說明段")
        if doc.type in ("letter", "memo") and not _WISH.search(text):
            add("D703", n, "主旨", text)
        for name in ("說明", "辦法", "擬辦"):
            for ln, t in doc.sections.get(name, []):
                if re.search(r"請查照|請鑒核|請核示|請照辦", t):
                    add("D704", ln, name, t)
    if doc.type == "letter":
        own = "\n".join(t for _, t in doc.sections.get("主旨", []) + doc.sections.get("說明", []) + doc.sections.get("辦法", []))
        if re.search(r"貴(?:校|處|組|單位)", own) and re.search(r"鈞(?:校|處|長|部)", own):
            add("D705", doc.title_line, "稱謂", "貴、鈞併用", "擇一使用；無隸屬關係之平行機關稱「貴」")
        for ln, t in doc.lines:
            if re.search(r"敝會|我們|我會|您|你們", t):
                add("D705", ln, "稱謂", t, "自稱「本會」；對個人稱「台端」「先生」「女士」或「君」")
    # 不利決定
    if doc.type in ("letter", "notice") and _ADVERSE.search(full):
        m = _ADVERSE.search(full)
        if not re.search(r"不服[^。]{0,40}(?:聲請|申請|提起|提出)|聲請評議", full):
            add("D712", doc.title_line, "救濟教示", m.group(0), "增列：「不服本決定者，得自收受本函之翌日起三十日內，以書面向本會評議委員會聲請評議。」")
        if not re.search(r"第[一二三四五六七八九十百零0-9]+條", full):
            add("D712", doc.title_line, "理由", m.group(0), "寫明所依據之法規名稱及條次", "不利決定未引用法規條次")
    # 違憲疑義：對外發生效力之內容逐句檢查
    scope = doc.sections.get("主文", []) if court else [x for k in ("主旨", "辦法", "公告事項", "擬辦") for x in doc.sections.get(k, [])]
    for ln, t in scope:
        for code, s0, e0, tip in constitution_hits(t):
            out.append(Finding(code, BLOCK, ln, "主文" if court else "正文", t[max(0, s0 - 4):e0 + 8], LAW_RULES[code][1],
                               f"依據：{LAW_RULES[code][2]}　改寫：{tip}", doc.path))
    if court:
        _judgment(doc, add)
    return sorted({(f.code, f.line, f.excerpt): f for f in out}.values(), key=lambda f: (f.line, SEV_ORDER[f.severity], f.code))


def _judgment(doc: Doc, add) -> None:
    full = doc.text
    main, facts = doc.sections.get("主文", []), doc.sec("事實") or doc.sec("事實及爭點") or doc.sec("事實及理由")
    reason = doc.sec("理由") or doc.sec("事實及理由")
    mtext = "\n".join(t for _, t in main)
    ln = main[0][0] if main else doc.title_line
    dismissed = "不受理" in mtext
    need = [("案號", r"字第"), ("聲請人", r"聲請人"), ("相對人", r"相對人|不受理|解釋"), ("評議委員或學生法官姓名", r"(?:評議委員|學生法官|主任委員)\s*[　 ：]*\S"),
            ("作成日期", r"中\s*華\s*民\s*國[^\n]*日")]
    for name, pat in need:
        if not re.search(pat, full):
            add("J801", doc.title_line, "全文", name, f"補上「{name}」")
    if not main:
        add("J801", doc.title_line, "全文", "主文", "補上「主文」段")
    if not facts and not dismissed:
        add("J801", doc.title_line, "全文", "事實", "補上「事實」段；不受理者得不記載")
    if not reason:
        add("J801", doc.title_line, "全文", "理由", "補上「理由」段")
    if not re.search(r"不影響[^。]{0,40}(?:救濟|權利)|得[^。]{0,40}(?:重行評議|向[^。]{0,16}(?:申訴|法院))", full):
        add("J801", doc.title_line, "全文", "救濟教示", "文末載明：「本決定不影響當事人依國家法令提起申訴、訴願、訴訟或其他救濟之權利。」")
    for n, t in main:
        if re.search(r"因為|由於|經查|爰|理由|按[^照時]|蓋", t):
            add("J802", n, "主文", t)
        if re.search(r"罰金|罰鍰|罰款|徒刑|拘役|退學|記過|申誡|道歉|悔過", t):
            add("J807", n, "主文", t, "改為撤銷、確認、命重新作成決定、宣告牴觸或駁回")
    if reason:
        won = re.search(r"撤銷|牴觸|應予?受理|無效|停止[^。]{0,20}效力|命|應自", mtext) and not re.search(r"駁回", mtext)
        if won and re.search(r"聲請(?:為)?無理由，應予駁回", reason):
            add("J803", ln, "主文", mtext, "主文准許聲請，理由卻認聲請無理由")
        if re.search(r"^(?:一、)?聲請駁回", mtext) and re.search(r"聲請(?:為)?有理由", reason) and not re.search(r"部分", reason):
            add("J803", ln, "主文", mtext, "主文駁回聲請，理由卻認聲請有理由")
        if not re.search(r"第[一二三四五六七八九十百零0-9]+條", reason):
            add("J804", ln, "理由", reason[:30])
        if not dismissed and not (re.search(r"按|規定[：，]|定有明文", reason) and re.search(r"經查|查[，：]|本件", reason)):
            add("J805", ln, "理由", reason[:30])
        if not re.search(r"總額|出席[^。]{0,10}人|同意[^。]{0,8}人", full):
            add("J808", doc.title_line, "全文", "評議額數")
    if re.search(r"性騷擾|性侵害|性霸凌|校園性別事件|校園霸凌|成績(?:評定|更正)|學籍處分|記過處分|退學處分", doc.sec("事實") + mtext + doc.sec("案由")) and not dismissed:
        add("J806", ln, "主文", mtext or "（無主文）", "改作不受理裁定，並移送學校權責單位")


def blocked(doc: Doc) -> list[Finding]:
    return [f for f in lint(doc) if f.severity == BLOCK]


# -- 輸出 --------------------------------------------------------------------
def _plain(doc: Doc, draft: bool) -> list[tuple[str, str]]:
    out = [("title", ("【討論稿：未通過檢核】" if draft else "") + doc.title)]
    for n, t in doc.lines:
        if n == doc.title_line:
            continue
        if t.startswith("#"):
            out.append(("head", re.sub(r"^#+\s*", "", t)))
        elif re.match(r"^（[一二三四五六七八九十]+）", t):
            out.append(("item2", t))
        elif re.match(r"^[一二三四五六七八九十]+、", t):
            out.append(("item", t))
        elif re.match(r"^(?:主旨|說明|辦法|擬辦|依據|公告事項)：", t):
            out.append(("lead", t))
        elif re.match(r"^[^：。]{2,14}：", t) or doc.type in COURT and re.match(r"^(?:聲請人|相對人|代理人|代表人|主任委員|評議委員|學生法官|書記)", t):
            out.append(("field", t))
        else:
            out.append(("text", t))
    return out


def export(src: str, out: str, draft: bool = False) -> tuple[int, str]:
    doc = Doc(Path(src).read_text(encoding="utf-8-sig"), src)
    stops = blocked(doc)
    if stops and not draft:
        msg = [f"⛔ 已攔截，未輸出檔案：{len(stops)} 項。"]
        for f in stops:
            msg += [f"  {f.code} {f.article}（第 {f.line} 行）：{f.message}", f"      原文：{f.excerpt}", f"      {f.suggestion}", f"      方案：{remedy.brief(f.code, f.excerpt)}"]
        return 2, "\n".join(msg + ["改寫後重新執行；僅供內部討論者，加上 --draft。"])
    rows, o = _plain(doc, bool(stops)), Path(out)
    if o.suffix == ".docx":
        _docx(doc, rows, o)
    elif o.suffix in (".html", ".htm"):
        cls = {"title": "h1", "head": "h2"}
        body = "\n".join(f"<{cls.get(k, 'p class=' + k)}>{html.escape(t)}</{cls.get(k, 'p')}>" for k, t in rows)
        o.write_text("<!DOCTYPE html><html lang=\"zh-Hant-TW\"><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width\">"
                     f"<title>{html.escape(doc.title)}</title><style>body{{font-family:'BiauKai','DFKai-SB','標楷體',serif;line-height:1.8;max-width:42em;margin:2em auto;padding:0 1em}}"
                     "h1,h2{text-align:center}h1{font-size:1.5em}h2{font-size:1.15em}p{margin:.2em 0}.lead,.field{padding-left:3em;text-indent:-3em}.item{padding-left:4em;text-indent:-2em}"
                     ".item2{padding-left:6em;text-indent:-3em}.text{text-indent:2em}</style>" + body + "</html>", encoding="utf-8")
    else:
        pad = {"item": "　", "item2": "　　", "text": "　　" if doc.type in COURT else ""}
        o.write_text("\n".join(pad.get(k, "") + t for k, t in rows) + "\n", encoding="utf-8")
    return 0, f"已輸出 {o}（{TYPES.get(doc.type, '文書')}）"


def _docx(doc: Doc, rows: list[tuple[str, str]], path: Path) -> None:
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt
    except ImportError as e:
        raise SystemExit("輸出 .docx 需安裝 python-docx：pip install python-docx") from e
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "標楷體")
    s = d.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Cm(2.5)
    big = 14 if doc.type in COURT else 16
    size = {"title": 20, "head": big + 1, "lead": big, "item": big, "item2": big, "text": big if doc.type in COURT else 14, "field": 12}
    hang = {"lead": (3, 3), "item": (3 if doc.type not in COURT else 2, 2), "item2": (5 if doc.type not in COURT else 4, 3), "field": (0, 0)}
    for k, t in rows:
        p = d.add_paragraph()
        r = p.add_run(t)
        r.font.size = Pt(size[k])
        p.paragraph_format.space_after = Pt(2)
        if k in ("title", "head"):
            p.alignment, r.bold = AL.CENTER, k == "title"
            p.paragraph_format.space_before = Pt(8)
        elif k in hang:
            left, first = hang[k]
            p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Pt(size[k] * left), Pt(-size[k] * first)
        elif doc.type in COURT:
            p.paragraph_format.first_line_indent = Pt(size[k] * 2)
    d.save(str(path))


def rules_md() -> str:
    out = ["## 公文及裁判書", "", "| 代碼 | 等級 | 檢核項目 | 理由 |", "|---|---|---|---|"]
    return "\n".join(out + [f"| {c} | {s} | {n} | {w} |" for c, (s, n, w) in RULES.items()]) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="doclint", description="學生自治公文及裁判書檢核")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--type", default="", choices=["", *TYPES], help="未以註解指定類型時使用")
    ap.add_argument("--laws", help="會內法規檔案或資料夾；提供後檢查引用之條、項、款是否存在")
    ap.add_argument("--level", default="warning", choices=["block", "error", "warning", "info"])
    ap.add_argument("--format", default="text", choices=["text", "json"])
    ns = ap.parse_args(argv)
    keep = {"block": 0, "error": 1, "warning": 2, "info": 3}[ns.level]
    worst, records = 9, []
    laws = {short_name(x.title): x for x in (parse(f.read_text(encoding="utf-8-sig"), str(f)) for f in collect([ns.laws]))} if ns.laws else {}
    for p in ns.paths:
        doc = Doc(Path(p).read_text(encoding="utf-8-sig"), p)
        doc.type = doc.type or ns.type
        if not doc.type:
            raise SystemExit(f"{p} 未指定類型；請在檔案開頭加註 <!-- doclint: type=letter -->，或使用 --type。")
        fs = lint(doc, laws)
        worst = min([worst] + [SEV_ORDER[f.severity] for f in fs])
        shown = [f for f in fs if SEV_ORDER[f.severity] <= keep]
        if ns.format == "json":
            records.append({"path": p, "title": doc.title, "type": doc.type, "findings": [
                dict(asdict(f), options=remedy.options(f.code, f.excerpt), manual_review=True) if f.severity == BLOCK else asdict(f) for f in shown]})
            continue
        print(f"■ {doc.title}（{TYPES[doc.type]}）{p}")
        for f in shown:
            print(f"  [{f.severity}] {f.code} 第 {f.line} 行 {f.article}：{f.message}\n      原文：{f.excerpt}\n      建議：{f.suggestion}")
            for o in remedy.options(f.code, f.excerpt) if f.severity == BLOCK else []:
                print(f"      方案{o['mark']}　{o['name']}：{o['text']}　適用：{o['fit']}。代價：{o['cost']}。（須人工核對）")
        n = {s: sum(f.severity == s for f in fs) for s in (BLOCK, ERROR, WARN, INFO)}
        print(f"  小計：攔截 {n[BLOCK]}、錯誤 {n[ERROR]}、警告 {n[WARN]}、提示 {n[INFO]}")
    if records:
        print(json.dumps(records, ensure_ascii=False, indent=2))
    return 2 if worst == 0 else 1 if worst == 1 else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
