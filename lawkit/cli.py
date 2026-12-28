"""lawkit 命令列入口。"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import __version__, crisis, deadline, doclint, export, lawcompare, lawlint, prompt, scaffold, system, terms

TARGETS = {
    "claude": ".claude/skills",
    "codex": ".agents/skills",
    "cursor": ".agents/skills",
    "gemini": ".agents/skills",
    "copilot": ".github/skills",
    "generic": ".agents/skills",
}


def install(target: str, dest: str, only: list[str]) -> str:
    src = Path(__file__).resolve().parent.parent / "skills"
    if not src.is_dir():
        raise SystemExit("找不到 skills 資料夾；install 指令須於下載的原始碼目錄執行。")
    root = Path(dest).expanduser() / TARGETS[target]
    names = [p.name for p in sorted(src.iterdir()) if (p / "SKILL.md").exists() and (not only or p.name in only)]
    if not names:
        raise SystemExit("沒有符合名稱的技能。")
    for n in names:
        shutil.copytree(src / n, root / n, dirs_exist_ok=True)
    return f"已將 {len(names)} 個技能安裝至 {root}"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["lint"]:
        return lawlint.main(argv[1:])
    if argv[:1] == ["gate"]:
        return lawlint.main(["--gate", "--corpus", *argv[1:]])
    if argv[:1] == ["compare"]:
        return lawcompare.main(argv[1:])
    if argv[:1] == ["doc"]:
        return doclint.main(argv[1:])
    if argv[:1] == ["deadline"]:
        return deadline.main(argv[1:])
    if argv[:1] == ["crisis"]:
        return crisis.main(argv[1:])
    if argv[:1] == ["term"]:
        return terms.main(argv[1:])
    ap = argparse.ArgumentParser(prog="lawkit", description="臺灣學生自治法規撰寫工具包")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("lint", help="檢核條文（引用、灰色地帶、用字、合法性、結構）", add_help=False)
    sub.add_parser("gate", help="防違憲攔截：輸出合憲性檢核報告、修改方案及人工核對表", add_help=False)
    sub.add_parser("compare", help="產生修正條文對照表", add_help=False)
    sub.add_parser("doc", help="檢核公文及裁判書", add_help=False)
    sub.add_parser("deadline", help="計算「自某日之翌日起若干日內」之末日", add_help=False)
    sub.add_parser("crisis", help="憲政危機推演：斷點體檢及逐日時間表", add_help=False)
    sub.add_parser("term", help="產生公文及裁判用語之官方網站查詢連結", add_help=False)
    p = sub.add_parser("new", help="由範本建立法規草案、公文或裁判書")
    p.add_argument("kind", choices=["all", *scaffold.TEMPLATES, *scaffold.DOCUMENTS], help="類型；all 為整套十八部法規")
    p.add_argument("--school", required=True, help="學校全銜，例如「國立範例大學」")
    p.add_argument("--level", default="university", choices=list(scaffold.LEVELS), help="學制：大學、專科、高級中等學校")
    p.add_argument("--fee", type=int, default=300, help="每學期會費（元），預設 300")
    p.add_argument("--system", default="presidential", choices=list(system.SYSTEMS), metavar="體制",
                   help="權力架構：" + "、".join(f"{k}（{a} {n}）" for k, (a, n, _) in system.SYSTEMS.items()) + "；預設 presidential")
    p.add_argument("--campus", nargs="+", default=[], metavar="校區", help="聯邦制依校區設分會：校區名稱，二個以上")
    p.add_argument("--division", nargs="+", default=[], metavar="學制", help="聯邦制依學制設分會：學制名稱，二個以上，例如 日間部 進修部 研究所；未列之學制歸第一個分會")
    p.add_argument("--out", help="輸出資料夾；預設法規為「法規」，公文及裁判書為「文書」")
    p = sub.add_parser("export", help="輸出公布用版面（.txt、.html、.docx）；有攔截事項時拒絕輸出")
    p.add_argument("src")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--charter", help="組織章程檔案；提供後一併檢查有無牴觸章程")
    p.add_argument("--draft", action="store_true", help="有攔截事項仍輸出，但標題註明未通過合憲性檢核")
    p = sub.add_parser("prompt", help="輸出各 AI 平台可用的提示詞或 API 請求內容")
    p.add_argument("skill", nargs="?", help="技能名稱；省略時列出全部")
    p.add_argument("--format", default="text", choices=prompt.FORMATS)
    p.add_argument("--request", default="", help="使用者需求")
    p.add_argument("--model", default="MODEL_ID", help="模型代號，依各供應商文件填寫")
    p = sub.add_parser("install", help="將技能複製到 AI 工具會讀取的資料夾")
    p.add_argument("target", choices=list(TARGETS))
    p.add_argument("--dest", default=".", help="專案根目錄；填 ~ 為個人全域安裝")
    p.add_argument("--only", nargs="*", default=[], help="只安裝指定技能")
    ns = ap.parse_args(argv)
    if ns.cmd == "new":
        made = scaffold.create(ns.kind, ns.school, ns.level, ns.fee, ns.out or ("文書" if ns.kind in scaffold.DOCUMENTS else "法規"),
                               ns.system, ns.campus, ns.division)
        print("已建立：\n" + "\n".join(f"  {f}" for f in made))
    elif ns.cmd == "export":
        code, msg = export.export(ns.src, ns.output, ns.charter, ns.draft)
        print(msg, file=sys.stderr if code else sys.stdout)
        return code
    elif ns.cmd == "prompt":
        print(prompt.render(ns.skill, ns.format, ns.request, ns.model) if ns.skill else "\n".join(prompt.available()))
    elif ns.cmd == "install":
        print(install(ns.target, ns.dest, ns.only))
    return 0
