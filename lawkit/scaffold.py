"""由範本建立一套以貴校名稱填妥的法規草案。"""
from __future__ import annotations

import re
from pathlib import Path

LEVELS = {
    "university": {
        "設立依據": "大學法第三十三條第二項",
        "會費條款": "會員應依財務法規定繳納會費。",
        "選舉區": "各學院",
        "校內受理單位": "學生事務處",
        "系級": "系級",
        "次級自治組織": "系學會",
    },
    "college": {
        "設立依據": "專科學校法第四十二條第二項",
        "會費條款": "會員應依財務法規定繳納會費。",
        "選舉區": "各科",
        "校內受理單位": "學生事務處",
        "系級": "科級",
        "次級自治組織": "科學會",
    },
    "highschool": {
        "設立依據": "高級中等教育法第五十三條第一項",
        "會費條款": "會員得自由決定是否繳納會費，本會不得強制收取。",
        "選舉區": "各年級",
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
}

DOCUMENTS = {
    "letter": "letter-to-school.md",
    "letter-decision": "letter-decision.md",
    "notice": "notice.md",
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
    from .lawlint import int2cn
    if n >= 10000:
        return int2cn(n // 10000) + "萬" + (int2cn(n % 10000) if n % 10000 else "")
    return int2cn(n)


def create(kind: str, school: str, level: str, fee: int, outdir: str) -> list[Path]:
    kinds = list(TEMPLATES) if kind == "all" else [kind]
    v = dict(LEVELS[level], 學校全銜=school, 會費金額=cn_amount(fee))
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for k in kinds:
        folder, name = ("documents", DOCUMENTS[k]) if k in DOCUMENTS else ("templates", TEMPLATES[k])
        text = (data_dir(folder) / name).read_text(encoding="utf-8")
        text = re.sub(r"\{\{(.+?)\}\}", lambda m: v[m.group(1)], text)
        f = out / name
        if f.exists():
            raise SystemExit(f"{f} 已存在；為免覆蓋既有條文，請改用其他資料夾。")
        f.write_text(text, encoding="utf-8")
        made.append(f)
    return made
