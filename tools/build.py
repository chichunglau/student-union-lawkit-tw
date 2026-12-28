#!/usr/bin/env python3
"""由單一來源產生各技能附件、單檔提示詞及規則總表。

    python tools/build.py           產生
    python tools/build.py --check   檢查產生物是否與來源一致（CI 使用）
    python tools/build.py --zip     另將各技能打包至 dist/（供網頁版上傳）
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lawkit import crisis, doclint, remedy  # noqa: E402
from lawkit.lawlint import RULES, rules_md  # noqa: E402
from lawkit.scaffold import TEMPLATES, system_text, union_text  # noqa: E402
from lawkit.system import DIVISION, DIVISION_FILE, SYSTEMS, UNION, UNION_OUT  # noqa: E402

SHARED = ["workflow.md", "clarity.md", "constitutional-gate.md", "wording.md", "format.md", "legal-boundaries.md"]
# 公文及裁判書不使用條文體例，只附需要的準則
SHARED_FOR = {k: ["constitutional-gate.md", "wording.md", "legal-boundaries.md"] for k in ("tw-sa-official-document", "tw-sa-judgment", "tw-sa-rights-case")}
# 只供部分技能使用的共用文件
EXTRA = {"tw-sa-charter": ["governance-models.md", "contested-clauses.md"], "tw-sa-law-planner": ["governance-models.md", "contested-clauses.md", "governance-scenarios.md"],
         "tw-sa-crisis-drill": ["crisis-drills.md", "contested-clauses.md"], "tw-sa-rights-case": ["rights-case-guide.md", "litigation-guide.md", "term-sites.md"],
         "tw-sa-official-document": ["litigation-guide.md", "term-sites.md"], "tw-sa-judgment": ["term-sites.md"],
         "tw-sa-organization-act": ["governance-scenarios.md", "litigation-guide.md"], "tw-sa-law-review": ["contested-clauses.md", "governance-scenarios.md", "crisis-drills.md"]}
VARIANTS = {**{k: f for k, (_, _, f) in SYSTEMS.items() if f}, DIVISION: DIVISION_FILE}
ASSETS = {
    "tw-sa-charter": ["01-charter.md"],
    "tw-sa-legislation-standards": ["02-legislation-standards.md", "12-information-privacy-act.md", "13-handover-act.md", "17-violation-act.md", "18-rights-case-act.md"],
    "tw-sa-organization-act": ["03-organization-act.md", "10-council-organization-act.md", "16-external-affairs-act.md"],
    "tw-sa-procedure-act": ["04-council-procedure-act.md", "05-election-recall-act.md", "06-adjudication-procedure-act.md", "11-student-representative-act.md"],
    "tw-sa-finance-act": ["07-finance-act.md"],
    "tw-sa-special-act": ["08-special-act.md"],
    "tw-sa-subordinate-regulation": ["09-regulation-order.md", "14-office-rules.md", "15-equipment-loan-order.md"],
    "tw-sa-official-document": ["letter-to-school.md", "letter-decision.md", "letter-objection.md", "letter-correction.md", "notice.md", "notice-closure.md", "meeting.md", "memo.md", "litigation-assessment.md", "decree.md", "minutes.md"],
    "tw-sa-judgment": ["judgment-annul.md", "judgment-conflict.md", "ruling-dismiss.md", "ruling-provisional.md"],
    "tw-sa-crisis-drill": ["letter-objection.md", "notice-closure.md", "ruling-provisional.md"],
    "tw-sa-rights-case": ["18-rights-case-act.md", "rights-receipt.md", "rights-transfer.md", "rights-closure.md", "litigation-assessment.md", "letter-correction.md"],
}
SCRIPTS = {"tw-sa-law-planner": [], "tw-sa-charter": ["lawlint.py", "deadline.py"], "tw-sa-law-review": ["lawlint.py", "deadline.py", "crisis.py"], "tw-sa-crisis-drill": ["crisis.py", "deadline.py", "lawlint.py"], "tw-sa-amendment": ["lawlint.py", "lawcompare.py"],
           "tw-sa-official-document": ["lawlint.py", "doclint.py", "terms.py"], "tw-sa-rights-case": ["deadline.py", "lawlint.py", "doclint.py", "terms.py"], "tw-sa-judgment": ["lawlint.py", "doclint.py", "terms.py"]}


def asset(name: str) -> Path:
    return next(p for p in (ROOT / "templates" / name, ROOT / "documents" / name) if p.exists())


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def body(md: str) -> str:
    return re.sub(r"^---\n.*?\n---\n", "", md, count=1, flags=re.S).strip()


def shift(md: str) -> str:
    """標題降兩級，便於併入單檔。"""
    return re.sub(r"^(#{1,4}) ", lambda m: "##" + m.group(1) + " ", md, flags=re.M)


def skills() -> list[Path]:
    return sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))


def bundle(d: Path) -> str:
    """單檔提示詞：技能 + 共用準則 + 專屬指引 + 底稿。"""
    parts = [f"<!-- 由 tools/build.py 產生，請勿直接編輯。來源：skills/{d.name} -->",
             "你是臺灣學生自治法規及文書的起草助理。下列為工作指示、準則及底稿。文中提到 `references/` 或 `assets/` 的檔案，內容均已附於本文後段。",
             "無法執行程式時，改用「人工檢核表」，並告知使用者未經程式檢核。", body(read(d / "SKILL.md"))]
    if d.name == "tw-sa-charter":
        parts.append("`assets/systems/` 之檔案因篇幅未附。使用者選用三權總統制以外之體制時，請其另行提供專案 `systems/` 資料夾中該體制之 `01-charter.md`；未提供前，不得假稱已依該範本撰寫。")
    for s in SHARED_FOR.get(d.name, SHARED) + EXTRA.get(d.name, []):
        parts.append(f"## 附：references/{s}\n\n" + shift(read(ROOT / "shared" / s)))
    for f in sorted((d / "references").glob("*.md")):
        if f.name not in SHARED + EXTRA.get(d.name, []) and f.name != "remedies.md":
            parts.append(f"## 附：references/{f.name}\n\n" + shift(read(f)))
    if d.name == "tw-sa-law-review":
        parts.append("## 附：references/remedies.md\n\n" + shift(remedies()))
    for t in ASSETS.get(d.name, []):
        parts.append(f"## 附：assets/{t}\n\n````markdown\n" + read(asset(t)).strip() + "\n````")
    return "\n\n".join(parts) + "\n"


def remedies() -> str:
    return remedy.table_md({**{c: r[1] for c, r in {**RULES, **doclint.RULES}.items()}, **crisis.FLAGS})


def outputs() -> dict[Path, str]:
    out: dict[Path, str] = {}
    # 各體制之整套範本；預留欄位維持未填
    union = read(ROOT / "systems" / UNION).replace("{{分會清單}}", "一、{{校區}}分會。\n\n二、{{另一校區}}分會。")
    charter_assets = ROOT / "skills" / "tw-sa-charter" / "assets" / "systems"
    for key, overlay in VARIANTS.items():
        for k, name in TEMPLATES.items():
            out[ROOT / "systems" / key / name] = system_text(k, key)
        out[charter_assets / f"{key}-charter.md"] = system_text("charter", key)
        out[charter_assets / overlay] = read(ROOT / "systems" / overlay)
    out[ROOT / "systems" / "federal" / UNION_OUT] = union
    out[charter_assets / UNION] = union
    union2 = union_text(DIVISION).replace("{{分會清單}}", "一、{{學制別}}分會。\n\n二、{{另一學制}}分會。")
    out[ROOT / "systems" / DIVISION / UNION_OUT] = union2
    out[charter_assets / f"{DIVISION}-union.md"] = union2
    for d in skills():
        for s in SHARED_FOR.get(d.name, SHARED) + EXTRA.get(d.name, []):
            out[d / "references" / s] = read(ROOT / "shared" / s)
        for t in ASSETS.get(d.name, []):
            out[d / "assets" / t] = read(asset(t))
        scripts = SCRIPTS.get(d.name, ["lawlint.py"])
        for f in [*scripts, *(["remedy.py"] if scripts else [])]:
            out[d / "scripts" / f] = read(ROOT / "lawkit" / f)
        out[ROOT / "prompts" / f"{d.name.removeprefix('tw-sa-')}.md"] = bundle(d)
    out[ROOT / "docs" / "remedies.md"] = remedies()
    out[ROOT / "skills" / "tw-sa-law-review" / "references" / "remedies.md"] = remedies()
    out[ROOT / "docs" / "rules.md"] = ("# 檢核規則總表\n\n由 `python -m lawkit lint --rules` 產生。「錯誤」表示條文無法運作或超出自治權限；"
                                       "「警告」表示容易發生爭議；「提示」供參考。"
                                       "「攔截」表示有違憲疑義、牴觸章程或逾越自治權限，改寫前不得輸出定稿。\n\n" + rules_md() + "\n" + doclint.rules_md())
    return out


def main() -> int:
    outs = outputs()
    if "--check" in sys.argv:
        bad = [str(p.relative_to(ROOT)) for p, t in outs.items() if not p.exists() or read(p) != t]
        if bad:
            print("下列檔案與來源不一致，請執行 python tools/build.py：\n  " + "\n  ".join(bad))
            return 1
        print(f"{len(outs)} 個產生檔均與來源一致。")
        return 0
    for p, t in outs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8", newline="\n")
    print(f"已產生 {len(outs)} 個檔案。")
    if "--zip" in sys.argv:
        dist = ROOT / "dist"
        dist.mkdir(exist_ok=True)
        for d in skills():
            with zipfile.ZipFile(dist / f"{d.name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(d.rglob("*")):
                    if f.is_file() and "__pycache__" not in f.parts:
                        z.write(f, f"{d.name}/{f.relative_to(d).as_posix()}")
        print(f"已打包至 {dist}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
