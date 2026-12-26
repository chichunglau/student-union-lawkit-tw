"""由範本建立一套以貴校名稱填妥的法規草案。"""
from __future__ import annotations

import re
from pathlib import Path

from .lawlint import int2cn
from .system import DIVISION, DIVISION_FILE, SYSTEMS, UNION, UNION_OUT, Overlay

LEVELS = {
    "university": {
        "設立依據": "大學法第三十三條第二項",
        "學生代表依據": "大學法第三十三條第一項",
        "會費條款": "會員應依財務法規定繳納會費。",
        "選舉區": "各學院",
        "代表單位": "各學系、獨立研究所及學位學程",
        "校內受理單位": "學生事務處",
        "系級": "系級",
        "次級自治組織": "系學會",
    },
    "college": {
        "設立依據": "專科學校法第四十二條第二項",
        "學生代表依據": "專科學校法第二十一條第二項及第四十二條第一項",
        "會費條款": "會員應依財務法規定繳納會費。",
        "選舉區": "各科",
        "代表單位": "各科",
        "校內受理單位": "學生事務處",
        "系級": "科級",
        "次級自治組織": "科學會",
    },
    "highschool": {
        "設立依據": "高級中等教育法第五十三條第一項",
        "學生代表依據": "高級中等教育法第二十五條第二項及第五十五條",
        "會費條款": "會員得自由決定是否繳納會費，本會不得強制收取。",
        "選舉區": "各年級",
        "代表單位": "各班",
        "校內受理單位": "學生事務處",
        "系級": "班級",
        "次級自治組織": "班級自治組織",
    },
}

TEMPLATES = {
    "charter": "01-charter.md",
    "standards": "02-legislation-standards.md",
    "organization": "03-organization-act.md",
    "council-procedure": "04-council-procedure-act.md",
    "election": "05-election-recall-act.md",
    "adjudication": "06-adjudication-procedure-act.md",
    "finance": "07-finance-act.md",
    "special": "08-special-act.md",
    "order": "09-regulation-order.md",
    "council-organization": "10-council-organization-act.md",
    "representative": "11-student-representative-act.md",
    "information": "12-information-privacy-act.md",
    "handover": "13-handover-act.md",
    "office-rules": "14-office-rules.md",
    "equipment": "15-equipment-loan-order.md",
    "external": "16-external-affairs-act.md",
    "violation": "17-violation-act.md",
    "rights": "18-rights-case-act.md",
}

DOCUMENTS = {
    "letter": "letter-to-school.md",
    "letter-decision": "letter-decision.md",
    "letter-objection": "letter-objection.md",
    "rights-receipt": "rights-receipt.md",
    "rights-transfer": "rights-transfer.md",
    "rights-closure": "rights-closure.md",
    "litigation": "litigation-assessment.md",
    "letter-correction": "letter-correction.md",
    "notice": "notice.md",
    "notice-closure": "notice-closure.md",
    "meeting": "meeting.md",
    "memo": "memo.md",
    "decree": "decree.md",
    "minutes": "minutes.md",
    "judgment": "judgment-annul.md",
    "judgment-conflict": "judgment-conflict.md",
    "ruling-dismiss": "ruling-dismiss.md",
    "ruling-provisional": "ruling-provisional.md",
}


def data_dir(name: str) -> Path:
    here = Path(__file__).resolve().parent
    for p in (here / name, here.parent / name):
        if p.is_dir():
            return p
    raise SystemExit(f"找不到 {name} 資料夾，請於原始碼目錄執行或重新安裝。")


def cn_amount(n: int) -> str:
    """金額轉國字：350 → 三百五十。"""
    if n >= 10000:
        return int2cn(n // 10000) + "萬" + (int2cn(n % 10000) if n % 10000 else "")
    return int2cn(n)


def system_text(key: str, system: str) -> str:
    """取得某一體制之範本原文；預留欄位未填。"""
    if system == DIVISION:
        return _overlay(DIVISION_FILE).apply(key, system_text(key, "federal"))
    text = (data_dir("templates") / TEMPLATES[key]).read_text(encoding="utf-8")
    overlay = SYSTEMS[system][2]
    if not overlay:
        return text
    return _overlay(overlay).apply(key, text)


def _overlay(name: str) -> Overlay:
    return Overlay((data_dir("systems") / name).read_text(encoding="utf-8"))


def union_text(system: str = "federal") -> str:
    """聯邦制之總章程；預留欄位未填。"""
    text = (data_dir("systems") / UNION).read_text(encoding="utf-8")
    return _overlay(DIVISION_FILE).apply("union", text) if system == DIVISION else text


def branch_list(campuses: list[str]) -> str:
    return "\n\n".join(f"{int2cn(i)}、{c}分會。" for i, c in enumerate(campuses, 1))


def _fill(text: str, v: dict[str, str]) -> str:
    return re.sub(r"\{\{(.+?)\}\}", lambda m: v[m.group(1)], text)


def create(kind: str, school: str, level: str, fee: int, outdir: str, system: str = "presidential", campuses: list[str] | None = None,
           divisions: list[str] | None = None) -> list[Path]:
    v = dict(LEVELS[level], 學校全銜=school, 會費金額=cn_amount(fee))
    out = Path(outdir)
    todo: list[tuple[Path, str]] = []
    if kind in DOCUMENTS:
        if system != "presidential":
            raise SystemExit("文書範本依三權總統制撰寫，不適用 --system；請建立後自行改寫機關名稱及評議人數。")
        todo.append((out / DOCUMENTS[kind], _fill((data_dir("documents") / DOCUMENTS[kind]).read_text(encoding="utf-8"), v)))
    else:
        keys = list(TEMPLATES) if kind == "all" else [kind]
        if system == "federal":
            if campuses and divisions:
                raise SystemExit("--campus 及 --division 只能擇一：分會依校區或依學制設置。")
            system = DIVISION if divisions else system
            names = list(dict.fromkeys(c.strip() for c in divisions or campuses or []))
            if len(names) < 2 or not all(names):
                raise SystemExit("聯邦制須指定二個以上分會：依校區者用 --campus 甲校區 乙校區；依學制者用 --division 日間部 進修部 研究所。")
            if any(re.search(r'[\\/:*?"<>|]|^\.+$', n) for n in names):
                raise SystemExit("校區或學制名稱不得含有 \\ / : * ? \" < > | 或僅由句點組成。")
            if kind in ("all", "charter"):
                todo.append((out / "總會" / UNION_OUT, _fill(union_text(system), dict(v, 分會清單=branch_list(names)))))
            for name in names:
                todo += [(out / name / TEMPLATES[k], _fill(system_text(k, system), dict(v, 校區=name, 學制別=name))) for k in keys]
        elif campuses or divisions:
            raise SystemExit("--campus 及 --division 僅適用於 --system federal。")
        else:
            todo += [(out / TEMPLATES[k], _fill(system_text(k, system), v)) for k in keys]
    for f, _ in todo:
        if f.exists():
            raise SystemExit(f"{f} 已存在；為免覆蓋既有條文，請改用其他資料夾。")
    for f, text in todo:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    return [f for f, _ in todo]
