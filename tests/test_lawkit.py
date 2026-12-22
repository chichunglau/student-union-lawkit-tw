import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lawkit import cli, lawcompare, prompt, scaffold  # noqa: E402
from lawkit.lawlint import RULES, Linter, cn2int, int2cn, lint_text, parse, short_name  # noqa: E402


def codes(body, title="測試大學學生會測試法", first="本法依組織章程第二條規定制定之。", **kw):
    text = f"# {title}\n\n### 第一條（制定依據）\n\n{first}\n\n### 第二條（內容）\n\n{body}\n\n### 第三條（施行日期）\n\n本法自公布日施行。\n"
    return {f.code for f in lint_text(text, **kw)[1]}


@pytest.mark.parametrize("n,s", [(3, "三"), (10, "十"), (15, "十五"), (20, "二十"), (98, "九十八"), (100, "一百"),
                                 (101, "一百零一"), (110, "一百十"), (118, "一百十八"), (250, "二百五十"), (1005, "一千零五")])
def test_numerals(n, s):
    assert int2cn(n) == s
    assert cn2int(s) == n


def test_numerals_variants():
    assert cn2int("一百一十八") == 118
    assert cn2int("一○三") == 103
    assert cn2int("１２") == 12


# (代碼, 會觸發, 不會觸發)
CASES = [
    ("A101", "議長應儘速公告會議紀錄。", "議長應自會議結束之翌日起七日內公告會議紀錄。"),
    ("A101", "會長認有必要時，得召開會議。", "會長得召開會議。"),
    ("A102", "議案經議員過半數同意後通過。", "議案經出席議員過半數同意後通過。"),
    ("A102", "罷免案應經三分之二同意。", "罷免案應經議員總額三分之二以上同意。"),
    ("A102", "議案應經2/3以上議員同意。", "議案應經出席議員三分之二以上同意。"),
    ("W206", "議案應經2/3以上議員同意。", "議案應經出席議員三分之二以上同意。"),
    ("A103", "會長應於十日內公布。", "會長應自收受之翌日起十日內公布。"),
    ("A104", "補助項目為印刷費、場地費等。", "補助項目為印刷費及場地費。"),
    ("A104", "補助項目為印刷費、場地費等。", "本會應平等對待會員，並適用於高級中等學校及三親等以內親屬。"),
    ("A105", "有下列情形之一者，不予補助：\n\n一、逾期。\n\n二、其他不宜補助之活動。", "有下列情形之一者，不予補助：\n\n一、逾期。\n\n二、其他依財務法規定不得補助之活動。"),
    ("A106", "器材之借用應經同意。", "器材之借用應經活動部部長同意。"),
    ("A106", "應公告於本會網站。", "議長應公告於本會網站。"),
    ("A110", "會長及／或副會長出席。", "會長或副會長出席。"),
    ("A111", "會議以公開為原則。", "會議應公開。"),
    ("A112", "本會保留最終解釋權。", "解釋爭議由評議委員會決定。"),
    ("A113", "未盡事宜，由會長決定。", "本法未規定者，適用財務法規定。"),
    ("A114", "會長任期一年。", "會長任期一年，自每年八月一日起至翌年七月三十一日止。"),
    ("A117", "學生議會與學代會共同推派代表。", "學生議會推派代表。"),
    ("F003", "有下列情形之一者：\n\n一、甲。\n\n三、乙。", "有下列情形之一者：\n\n一、甲。\n\n二、乙。"),
    ("F008", "會長應出席,並說明。", "會長應出席，並說明。"),
    ("F009", "有下列情形之一者\n\n一、甲。\n\n二、乙。", "有下列情形之一者：\n\n一、甲。\n\n二、乙。"),
    ("F010", "有下列情形者：\n\n一、甲。", "有下列情形之一者：\n\n一、甲。\n\n二、乙。"),
    ("R001", "依第九條規定辦理。", "依第一條規定辦理。"),
    ("R001", "依第一條第三項規定辦理。", "依第一條第一項規定辦理。"),
    ("R002", "依本法第一條規定辦理。", "依第一條規定辦理。"),
    ("R003", "依第一條之規定辦理。", "依第一條規定辦理。"),
    ("R004", "依相關規定辦理。", "依財務法第三條規定辦理。"),
    ("R005", "依前項規定辦理。", "會員得申請補助。\n\n前項申請，應以書面提出。"),
    ("R006", "依第一條、第二條及第三條規定辦理。", "依第一條至第三條規定辦理。"),
    ("W201", "會長應公佈名單。", "會長應公布名單。"),
    ("W201", "議長應製作會議記錄。", "議長應製作會議紀錄。"),
    ("W202", "本會設會長一人。", "本會置會長一人。"),
    ("W203", "本會應公開財務信息。", "本會應公開財務資訊。"),
    ("W204", "會員可以申請。", "會員得申請。"),
    ("W206", "每案上限5000元。", "每案上限五千元。"),
    ("L301", "違反者處罰鍰五百元。", "違反者停止申請補助六十日。"),
    ("L302", "未繳會費者不得註冊。", "會費之繳納，不得列為完成註冊程序之條件。"),
    ("L303", "違反者記過一次。", "違反者停止借用資格三十日。"),
    ("L304", "未繳納會費者，喪失選舉權。", "本會不得以會員未繳納會費為由限制選舉權。"),
    ("L305", "評議委員會應調查性騷擾事件。", "收受性騷擾事件時，會長應即移送學校權責單位。"),
    ("L306", "本會為公法人。", "本會為學生自治組織。"),
    ("L310", "補助之申請另定之。", "補助之申請期限，由行政中心以辦法定之。"),
]


@pytest.mark.parametrize("code,bad,good", CASES)
def test_rule(code, bad, good):
    assert code in codes(bad), f"{code} 應觸發：{bad}"
    assert code not in codes(good), f"{code} 不應觸發：{good}"


def test_article_sequence_and_label():
    t = "# 測試大學學生會測試法\n第1條 本法依組織章程第二條規定制定之。\n第三條 甲應出席。\n第四條 本法自公布日施行。\n"
    got = {f.code for f in lint_text(t)[1]}
    assert {"F001", "F002"} <= got


def test_moj_style_numbering():
    """全國法規資料庫版面：第 2-1 條。"""
    t = "# 測試大學學生會測試法\n第 1 條\n本法依組織章程第 2 條規定制定之。\n第 2 條\n會長應出席。\n第 2-1 條\n依第 2 條規定辦理。\n第 3 條\n本法自公布日施行。\n"
    law, fs = lint_text(t)
    assert [a.label for a in law.articles] == ["第一條", "第二條", "第二條之一", "第三條"]
    assert not {"F001", "R001"} & {f.code for f in fs}


def test_inserted_and_deleted_articles():
    t = ("# 測試大學學生會測試法\n\n### 第一條\n\n本法依組織章程第二條規定制定之。\n\n### 第一條之一\n\n依第三條之一規定辦理。\n\n"
         "### 第二條　（刪除）\n\n### 第三條\n\n會長應出席會議。\n\n### 第四條\n\n本法自公布日施行。\n")
    law, fs = lint_text(t)
    assert [a.label for a in law.articles] == ["第一條", "第一條之一", "第二條", "第三條", "第四條"]
    assert law.articles[2].deleted
    assert "F001" not in {f.code for f in fs}
    assert any(f.code == "R001" and "第三條之一" in f.excerpt for f in fs)


def test_allow_needs_reason():
    body = "<!-- lawlint: allow A101 理由：定義條文已界定 -->\n會長應妥善保管印信。"
    assert "A101" not in codes(body)
    got = codes("<!-- lawlint: allow A101 -->\n會長應妥善保管印信。")
    assert {"A101", "M901"} <= got


def test_defined_term_is_exempt():
    body = "本法所稱重大災害期間，指學校公告停課七日以上之期間。\n\n重大災害期間，會長得以視訊召開會議。"
    assert "A101" not in codes(body)


def test_order_uses_dingding_and_needs_authority():
    t = "# 測試大學學生會補助辦法\n第一條 為辦理補助，特制定本辦法。\n第二條 會員得向活動部申請補助。\n第三條 本辦法自發布日施行。\n"
    got = {f.code for f in lint_text(t)[1]}
    assert {"W202", "L308"} <= got


def test_corpus_reference():
    laws = [parse((ROOT / "templates" / f).read_text(encoding="utf-8")) for f in ("01-charter.md",)]
    corpus = {short_name(l.title): l for l in laws}
    bad = parse("# 測試大學學生會測試法\n\n### 第一條\n\n本法依組織章程第九十九條規定制定之。\n\n### 第二條\n\n本法自公布日施行。\n")
    assert "R007" in {f.code for f in Linter(bad, corpus).run()}
    ok = parse("# 測試大學學生會測試法\n\n### 第一條\n\n本法依組織章程第十六條第二項規定制定之。\n\n### 第二條\n\n本法自公布日施行。\n")
    assert "R007" not in {f.code for f in Linter(ok, corpus).run()}


@pytest.mark.parametrize("level", list(scaffold.LEVELS))
def test_templates_clean_for_every_level(level, tmp_path):
    files = scaffold.create("all", "國立範例大學", level, 300, str(tmp_path))
    laws = [parse(f.read_text(encoding="utf-8"), str(f)) for f in files]
    corpus = {short_name(l.title): l for l in laws}
    assert len(corpus) == 9
    for law in laws:
        assert "{{" not in "\n".join(law.lines)
        bad = [f for f in Linter(law, corpus).run() if f.severity != "提示"]
        assert not bad, bad


def test_scaffold_refuses_overwrite(tmp_path):
    scaffold.create("charter", "甲大學", "university", 300, str(tmp_path))
    with pytest.raises(SystemExit):
        scaffold.create("charter", "甲大學", "university", 300, str(tmp_path))


def test_compare(tmp_path):
    head = "# 甲大學學生會測試法\n\n"
    arts = [f"### 第{int2cn(i)}條（要旨{i}）\n\n{t}\n\n" for i, t in enumerate(
        ["本法依組織章程第二條規定制定之。", "議案經過半數同意通過。", "會長應公告名單並載明姓名及職稱。", "議長應製作會議紀錄並簽名保存。", "本法自公布日施行。"], 1)]
    old = parse(head + "".join(arts))
    same = lawcompare.compare(old, parse(head + "".join(arts)))
    assert same == []
    new = parse(head + arts[0] + arts[1].replace("經過半數", "經出席議員過半數") + "### 第三條（新）\n\n學生議會設法制委員會，置委員五人，由議員互選之。\n\n"
                + "".join(a.replace(f"第{int2cn(i)}條", f"第{int2cn(i + 1)}條") for i, a in ((3, arts[2]), (4, arts[3]), (5, arts[4]))))
    kinds = [(r.kind, (r.new or r.old).label) for r in lawcompare.compare(old, new)]
    assert kinds == [("修正", "第二條"), ("新增", "第三條"), ("條次變更", "第四條"), ("條次變更", "第五條"), ("條次變更", "第六條")]
    pytest.importorskip("docx")
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    a.write_text("\n".join(old.lines), encoding="utf-8")
    b.write_text("\n".join(new.lines), encoding="utf-8")
    for ext in ("md", "html", "docx"):
        assert lawcompare.main([str(a), str(b), "-o", str(tmp_path / f"o.{ext}")]) == 0
        assert (tmp_path / f"o.{ext}").stat().st_size > 200


def test_heading_rule():
    old = parse("# 甲大學學生會測試法\n" + "".join(f"第{int2cn(i)}條 會長應辦理編號{int2cn(i)}之業務。\n" for i in range(1, 21)))
    row = lawcompare.Row("修正", old.articles[4], old.articles[4], "")
    assert "第五條修正草案" in lawcompare.heading(old, old, [row])
    assert "部分條文修正草案" in lawcompare.heading(old, old, [row] * 4)
    assert lawcompare.heading(old, old, [row] * 10).endswith("測試法修正草案條文對照表")


def test_export(tmp_path):
    pytest.importorskip("docx")
    for ext in ("txt", "html", "docx"):
        out = tmp_path / f"c.{ext}"
        assert cli.main(["export", str(ROOT / "templates/01-charter.md"), "-o", str(out)]) == 0
        assert out.stat().st_size > 1000


@pytest.mark.parametrize("skill", prompt.available())
def test_prompt_formats(skill):
    for fmt in ("openai", "anthropic", "gemini"):
        assert json.loads(prompt.render(skill, fmt, "起草章程"))
    assert "起草章程" in prompt.render(skill, "text", "起草章程")
    assert prompt.render(skill, "ollama").startswith("FROM ")


def test_compact_prompt_fits_small_limits():
    assert len((ROOT / "prompts/compact.md").read_text(encoding="utf-8")) < 7500
    assert len((ROOT / "prompts/mini.md").read_text(encoding="utf-8")) < 1400


def test_skill_frontmatter_and_links():
    dirs = [p.parent for p in (ROOT / "skills").glob("*/SKILL.md")]
    assert len(dirs) == 10
    for d in dirs:
        t = (d / "SKILL.md").read_text(encoding="utf-8")
        name = re.search(r"^name: (.+)$", t, re.M).group(1)
        desc = re.search(r'^description: "(.+)"$', t, re.M).group(1)
        assert name == d.name and re.fullmatch(r"[a-z0-9-]{1,64}", name)
        assert 50 < len(desc) <= 1024 and "<" not in desc
        assert len(t.splitlines()) < 500
        for ref in re.findall(r"`((?:references|assets|scripts)/[\w.-]+\.\w+)`", t):
            assert (d / ref).exists(), f"{d.name} 缺少 {ref}"


def test_generated_files_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "tools/build.py"), "--check"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout


def test_bundled_linter_runs_standalone():
    d = ROOT / "skills/tw-sa-amendment"
    r = subprocess.run([sys.executable, str(d / "scripts/lawlint.py"), str(ROOT / "examples/before.md"), "--format", "json"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 1
    assert json.loads(r.stdout)[0]["articles"] == 9
    r = subprocess.run([sys.executable, str(d / "scripts/lawcompare.py"), str(ROOT / "examples/before.md"), str(ROOT / "examples/after.md")],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "修正條文" in r.stdout


def test_every_rule_is_documented():
    doc = (ROOT / "docs/rules.md").read_text(encoding="utf-8")
    assert all(f"| {c} |" in doc for c in RULES)


def test_install(tmp_path):
    assert cli.main(["install", "claude", "--dest", str(tmp_path), "--only", "tw-sa-charter"]) == 0
    assert (tmp_path / ".claude/skills/tw-sa-charter/SKILL.md").exists()


def test_release_notes_cover_every_skill():
    r = subprocess.run([sys.executable, str(ROOT / "tools/release_notes.py"), "v0.1.0"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0
    for d in (ROOT / "skills").iterdir():
        assert f"`{d.name}.zip`" in r.stdout
