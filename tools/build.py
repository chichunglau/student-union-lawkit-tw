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
from lawkit.lawlint import rules_md  # noqa: E402

SHARED = ["workflow.md", "clarity.md", "wording.md", "format.md", "legal-boundaries.md"]
ASSETS = {
    "tw-sa-charter": ["01-charter.md"],
    "tw-sa-legislation-standards": ["02-legislation-standards.md"],
    "tw-sa-organization-act": ["03-organization-act.md"],
    "tw-sa-procedure-act": ["04-council-procedure-act.md", "05-election-recall-act.md", "06-adjudication-procedure-act.md"],
    "tw-sa-finance-act": ["07-finance-act.md"],
    "tw-sa-special-act": ["08-special-act.md"],
    "tw-sa-subordinate-regulation": ["09-regulation-order.md"],
}
SCRIPTS = {"tw-sa-law-planner": [], "tw-sa-amendment": ["lawlint.py", "lawcompare.py"]}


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
             "你是臺灣學生自治法規的起草助理。下列為工作指示、準則及底稿。文中提到 `references/` 或 `assets/` 的檔案，內容均已附於本文後段。",
             "無法執行程式時，改用「人工檢核表」，並告知使用者未經程式檢核。", body(read(d / "SKILL.md"))]
    for s in SHARED:
        parts.append(f"## 附：references/{s}\n\n" + shift(read(ROOT / "shared" / s)))
    for f in sorted((d / "references").glob("*.md")):
        if f.name not in SHARED:
            parts.append(f"## 附：references/{f.name}\n\n" + shift(read(f)))
    for t in ASSETS.get(d.name, []):
        parts.append(f"## 附：assets/{t}\n\n````markdown\n" + read(ROOT / "templates" / t).strip() + "\n````")
    return "\n\n".join(parts) + "\n"


def outputs() -> dict[Path, str]:
    out: dict[Path, str] = {}
    for d in skills():
        for s in SHARED:
            out[d / "references" / s] = read(ROOT / "shared" / s)
        for t in ASSETS.get(d.name, []):
            out[d / "assets" / t] = read(ROOT / "templates" / t)
        for f in SCRIPTS.get(d.name, ["lawlint.py"]):
            out[d / "scripts" / f] = read(ROOT / "lawkit" / f)
        out[ROOT / "prompts" / f"{d.name.removeprefix('tw-sa-')}.md"] = bundle(d)
    out[ROOT / "docs" / "rules.md"] = ("# 檢核規則總表\n\n由 `python -m lawkit lint --rules` 產生。「錯誤」表示條文無法運作或超出自治權限；"
                                       "「警告」表示容易發生爭議；「提示」供參考。\n\n" + rules_md())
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
