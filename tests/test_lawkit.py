import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lawkit import cli, crisis, deadline, doclint, lawcompare, prompt, remedy, scaffold, system  # noqa: E402
from lawkit.lawlint import BLOCK, CONSTITUTION, JUSTIFIABLE, RULES, Linter, blocked, constitution_hits, cn2int, int2cn, lint_text, parse, short_name  # noqa: E402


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
    ("A109", "新舊任會長於選舉結果公告之翌日起三十日內公開辦理交接，新任會長應於就職時宣誓。", "新舊任會長應自選舉結果公告之翌日起三十日內公開辦理交接。"),
    ("A109", "財務部於每月十五日前公告收支明細。", "會長於收受之翌日起十日內未公布者，由議長公布之。"),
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
    ("L311", "會長由學生議會選舉產生。", "會長由會員直接選舉之。"),
    ("L311", "本會置理事長一人，由理事互選之。", "會長不能行使職權時，由理事互推一人代理。"),
    ("L312", "繳納會費之學生，始為本會會員。", "未繳納會費之學生，仍為本會會員。"),
    ("L312", "會員得以書面申請退會。", "會員得以書面申請退還會費。"),
    ("L312", "學生申請加入本會後，取得會員資格。", "具有本校學籍之學生，為本會當然會員。"),
    ("L313", "本校大學部日間部學生為本會會員。", "本校各學制具有學籍之學生，為本會當然會員。"),
    ("L313", "本會會員，以本校日間部學生為限。", "大學部學生參加會員大會者，應攜帶學生證。"),
    ("L313", "本校日間研究所、學院部、專科部在學學生，均為本會之當然會員。", "本校日間部、進修部及研究所學生，均為本會會員。"),
    ("L320", "會長為評議委員會當然主任委員。", "評議委員會置主任委員一人，由評議委員互選之。"),
    ("L320", "評議委員會之主任委員，由會長兼任。", "評議委員由會長提名，經議員總額過半數同意後任命之。"),
    ("L320", "臨時委員由秘書長派任，總人數不得超過四人。", "會長不得擔任評議委員或選舉委員。"),
    ("L320", "會長任命召集委員，並由其召開會議。", "議長出缺時，由選舉委員會主任委員代行會長職權。"),
    ("L313", "研究生不屬本會會員。", "研究生為議員候選人者，以研究所為選舉區。"),
    ("L313", "本校進修部學生不得加入本會。", "進修部學生不得參加日間部之迎新宿營。"),
    ("L313", "進修部學生不得參加本會選舉。", "日間部議員不得參與進修部議員之補選投票。"),
    ("L313", "本會會員不含在職專班學生。", "會員不包括交換生。"),
    ("L314", "本法未規定者，準用公職人員選舉罷免法。", "本法未規定者，準用內政部訂定之會議規範。"),
    ("L314", "會長出缺之處理，依憲政慣例辦理。", "會長出缺之處理，依組織章程第十五條規定辦理。"),
    ("L315", "候選人前一學期操行成績應達八十分以上。", "候選人應已於本校完成一學期以上之修業。"),
    ("L315", "未受小過以上處分者，得登記為候選人。", "選舉委員會不得要求候選人提出成績單或獎懲紀錄。"),
    ("L316", "本會得對外公開募款，協助受災民眾。", "本會得協助宣傳本校辦理之賑災募款。"),
    ("C511", "幹部不得向學校檢舉本會。", "本會各機關不得因檢舉，而免除檢舉人之職務。"),
    ("L317", "行為人於七日內返還款項者，本會不予追究。", "本會與行為人和解者，不得以返還款項作為不移送之條件。"),
    ("L318", "違反者，停止其擔任本會職務之資格二年。", "違反者，停止其擔任本會職務之資格一年。"),
    ("L318", "屆期未返還者，停止其申請補助之資格至返還之日止。", "屆期未返還者，停止其申請補助之資格至返還之日止，最長一年。"),
    ("L318", "罷免案通過者，被罷免人二年內不得登記為候選人。", "會計憑證應保存二年，保管人不得提前銷毀。"),
    ("L310", "補助之申請另定之。", "補助之申請期限，由行政中心以辦法定之。"),
    ("L324", "本會之訴訟，由會長全權決定。", "本會提起訴訟者，應經學生議會議決。"),
    ("L324", "會長得代表本會提起訴訟。", "會長得逕向警察機關報案，並應自報案之翌日起七日內向學生議會報告。"),
    ("L324", "會長得委任律師。", "會長得代表本會簽訂契約。"),
    ("L325", "本會得對侵占會費者提出告訴。", "本會之報案不代替被害人之告訴。"),
    ("L326", "評議委員須具公共事務參與經驗並受主任委員認可。", "評議委員由會長提名，經學生議會同意後任命之。"),
    ("L326", "候選人應經會長認可。", "幹部請假應經部長核可。"),
    ("C503", "會員不得批評選舉委員會。", "本會不得對批評選舉委員會之會員為懲處。"),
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
    assert len(corpus) == len(scaffold.TEMPLATES) == 18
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
    assert len(dirs) == 14
    for d in dirs:
        t = (d / "SKILL.md").read_text(encoding="utf-8")
        name = re.search(r"^name: (.+)$", t, re.M).group(1)
        desc = re.search(r'^description: "(.+)"$', t, re.M).group(1)
        assert name == d.name and re.fullmatch(r"[a-z0-9-]{1,64}", name)
        assert 50 < len(desc) <= 1024 and "<" not in desc
        assert len(t.splitlines()) < 500
        for ref in re.findall(r"`((?:references|assets|scripts)/[\w./-]+\.\w+)`", t):
            assert (d / ref).exists(), f"{d.name} 缺少 {ref}"


def test_generated_files_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "tools/build.py"), "--check"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout


def test_bundled_linter_runs_standalone():
    d = ROOT / "skills/tw-sa-amendment"
    r = subprocess.run([sys.executable, str(d / "scripts/lawlint.py"), str(ROOT / "examples/before.md"), "--format", "json"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2  # 有攔截事項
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


# -- 防違憲關卡 --------------------------------------------------------------
C_CASES = [
    ("C501", "外籍生不得擔任行政中心人員。", "具有本校學籍之會員，得擔任行政中心人員。"),
    ("C501", "本職務僅限男性登記。", "本會不得因會員之性別限制登記。"),
    ("C501", "本職務僅限男性登記。", "原住民族學生保障名額一人，限原住民族學生登記。"),
    ("C502", "會員張貼之海報，應先經行政中心審查。", "會員張貼海報，應於活動部公告之張貼地點為之，並應經活動部同意使用版位。"),
    ("C502", "未經會長同意，會員不得接受採訪。", "未經會長同意，行政中心人員不得以本會名義接受採訪。"),
    ("C502", "會員之發言應經行政中心核准。", "議員發言應經主席同意。"),
    ("C503", "會員不得批評本會。", "選舉委員不得為候選人宣傳。"),
    ("C503", "會員不得損害校譽。", "會員不得毀損本會財產。"),
    ("C504", "會員不得加入政黨。", "選舉委員不得兼任議員。"),
    ("C504", "會員集會應經會長許可。", "使用本會場地集會者，應於三日前登記場地使用時間。"),
    ("C505", "行為人應公開道歉。", "行政中心應公告評議決定書主文。"),
    ("C506", "行政中心人員應參加祈福法會。", "行政中心人員應參加交接說明會。"),
    ("C507", "會員應提供手機供活動部檢查。", "離職人員應移交本會社群平臺帳號之密碼。"),
    ("C508", "財務部應公告未繳納會費者之名單。", "財務部應公告繳納會費之人數。"),
    ("C508", "財務部應公告申請人姓名及學號。", "公告時，應遮蔽會員之學號及電話。"),
    ("C509", "活動部得搜查並留置行為人。", "主席得令其離開會場。"),
    ("C510", "活動部得扣留借用人之學生證。", "活動部得請求借用人返還器材。"),
    ("C511", "會員不得就本決定向法院起訴。", "聲請評議不影響會員依國家法令提起訴訟之權利。"),
    ("C511", "本會之決定為最終決定，不得異議。", "本會不得對檢舉人為不利處置。"),
    ("C511", "會員應先向本會聲請評議，始得向法院起訴。", "不服者，得自收受之翌日起三十日內聲請評議。"),
    ("C512", "受停權處分者，喪失選舉權。", "本會不得以會員未繳納會費為由，停止其選舉權。"),
    ("C512", "繳納會費者始得投票。", "選舉人應持學生證領票。"),
    ("C513", "繳納會費者一人二票。", "每一選舉人一票。"),
    ("C513", "會長之選舉以記名投票為之。", "會長之選舉以不記名投票為之。"),
    ("C514", "社團成員之一違規者，全社停權一學期。", "違規者停止借用資格三十日。"),
    ("C515", "違反者永久不得申請補助。", "違反者一年內不得申請補助。"),
    ("C518", "未繳納者應溯及補繳去年度會費。", "本法不溯及既往。"),
    ("C519", "緊急時，會長得為必要之處置。", "會長得動支預備金，每件以新臺幣五萬元為限。"),
    ("C519", "學生議會得決議停止適用組織章程。", "本法不得變更組織章程所定事項。"),
    ("C521", "候選人登記時，應提出警察刑事紀錄證明。", "選舉委員會不得要求候選人提出刑事紀錄證明。"),
    ("C521", "曾受有期徒刑以上之刑確定者，終身不得擔任會長。", "經彈劾而解除職務，自解職之翌日起未滿一年者，不得登記為候選人。"),
    ("C521", "有下列情形之一者，不得登記為候選人：\n\n一、曾犯詐欺罪經判決確定。\n\n二、未完成移交。", "有下列情形之一者，不得登記為候選人：\n\n一、經罷免而解除職務，自解職之翌日起未滿一年。\n\n二、未完成移交。"),
    ("C521", "候選人應符合下列條件：\n\n一、無刑事紀錄。\n\n二、具有學籍。", "涉及違反刑事法律者，應移送司法警察機關。"),
    ("C521", "違反公職人員選舉罷免法第二十六條規定者，不得登記為候選人。", "本會不準用公職人員選舉罷免法第二十六條規定。"),
    ("C521", "未有違反重大校規或民刑法規者，得登記為候選人。", "褫奪公權尚未復權者，不得登記為候選人。"),
    ("C523", "曾受免職、解職處分者，不得登記為候選人。", "停止資格之期間尚未屆滿者，不得登記為候選人。"),
    ("C523", "罷免案通過者，被罷免人自解除職務之日起，不得為同一學生代表選舉候選人。", "罷免案未通過者，於被罷免人同一任期內，不得對其再提出罷免案。"),
    ("C523", "候選人違規者，選舉委員會得撤銷其在校期間之被選舉權。", "選舉人於在學期間，每次選舉得投一票。"),
    ("C523", "違反者，停止其擔任本會職務之資格十年。", "同一會員不得於在學期間同時擔任二項職務。"),
    ("C523", "違反者，停止其擔任本會職務之資格至畢業為止。", "會員資格自取得學籍之日起發生，至喪失學籍之日消滅。"),
    ("C523", "停權處分非經學生議會同意，不得恢復。", "停止資格之期間屆滿者，自翌日起當然恢復，不以任何機關同意為必要。"),
    ("C523", "有下列情形之一者，不得登記為候選人：\n\n一、曾受免職處分。\n\n二、未完成移交。", "有下列情形之一者，不得登記為候選人：\n\n一、經罷免而解除職務，自解職之翌日起未滿一年。\n\n二、未完成移交。"),
    ("C524", "違反本法者，開除會員資格。", "本法所稱離職，指任期屆滿、辭職、經免職或喪失會員資格。"),
    ("C524", "違反本法者，經學生議會決議喪失會員資格。", "學生代表喪失學籍者，自喪失學籍之日起喪失代表資格。"),
    ("C518", "本條例施行前之行為，亦適用之。", "施行前已終了之行為，不適用本法。"),
    ("C503", "會員批評本會者，停止申請補助六個月。", "會員批評本會者，本會不得因此停止其補助。"),
    ("C507", "調查小組得要求當事人提供手機。", "調查小組不得要求任何人提出手機、密碼或私人通訊。"),
    ("C522", "本會得將會員名冊提供贊助廠商。", "本會不得將會員名冊提供贊助廠商。"),
    ("C522", "贊助契約應提供贊助者參加人之聯絡方式。", "贊助契約不得約定提供會員之個人資料。"),
    ("C502", "本會幹部未經會長核准，不得接受媒體採訪。", "本會人員未經指定，不得以本會名義接受採訪。"),
    ("C520", "評議決定書應經會長核准後公告。", "評議決定書應於作成後七日內公告。"),
    ("C520", "會長得解散學生議會。", "會長得請求學生議會召開臨時會。"),
    ("C601", "本法優先於組織章程適用。", "本法不得牴觸組織章程。"),
    ("C525", "學生議會得以決議命會長及行政中心為一定之行為。", "學生議會得以決議要求會長列席說明。"),
    ("C525", "行政中心人員拒絕答復質詢者，學生議會得以決議停止其職務三十日。", "學生議會得對會長提出彈劾案，經評議委員會審議通過者，解除其職務。"),
    ("C525", "行政中心各部部長由學生議會選舉之。", "秘書長由會長提名，經學生議會同意後任命之。"),
    ("C525", "學生議會決議有無牴觸組織章程，由學生議會解釋之。", "學生議會得聲請評議委員會解釋本章程。"),
    ("C525", "候選人資格由學生議會審查。", "候選人資格由選舉委員會審查。"),
    ("C526", "學生議會審議預算案，得增列支出項目，並指定執行對象。", "學生議會審議預算案，得刪除或減列支出，不得增加支出。"),
    ("C527", "學生議會之決議，評議委員會不得受理。", "評議委員會認議事程序違反規定之情形不影響議決結果者，應駁回聲請。"),
    ("C527", "議員之行為，不受任何機關之審查或處分。", "議員於會議所為之言論及表決，對會外不負責任。"),
    ("C527", "評議委員會宣告法規牴觸章程者，應經全體評議委員一致同意。", "決定本會法規牴觸章程者，應經出席委員三分之二以上之同意。"),
    ("C528", "學生議會得調查本會一切事項。", "學生議會得設調查小組，並載明調查事項、成員及期限。"),
    ("C528", "學生議會得設調查小組；受通知之會員應於三日內到場作證。", "調查小組得邀請會員到場說明；受邀之會員得拒絕到場或拒絕答復。"),
    ("C528", "列席人員拒絕答復者，以藐視議會論。", "列席人員拒絕答復者，議長應將其事由載明於會議紀錄。"),
    ("C529", "學生議會歷屆行使之職權，視為憲政慣例。", "連續三屆以上依同一方式辦理者，得作為解釋法規之參考。"),
    ("C529", "本會之慣例與組織章程有同一效力。", "慣例不具有自治法律之效力。"),
    ("C529", "慣例之存否由會長決定之。", "慣例有爭議者，由評議委員會認定。"),
    ("C530", "學生議會之監督權不得以任何方式限縮。", "自治法律不得減少評議委員會之職權。"),
    ("C530", "會長由會員直選，其職權不得縮減。", "會長由會員直選，任期一年。"),
    ("C530", "本法非經議員總額五分之四以上同意，不得修正或廢止。", "本法非經學生議會議決，不得修正。"),
    ("C530", "會長及會員不得提出減少學生議會職權之法律案。", "罷免案未通過者，不得再提出罷免案。"),
    ("C530", "本條不得修正。", "本條於選舉公告後至結果公告之日止，不得修正。"),
    ("C531", "會長選舉結果公告之翌日起，至新任會長就任前一日止，學生議會不得審議新提出之議案。", "學生議會於交接期間，不得審議涉及機關組織或職權之法律案。"),
    ("C531", "已提出者，由議長併案交付表決，並予否決。", "規範同一事項之議案，得併案討論；否決議案，應逐案表決。"),
    ("C532", "會長認為言論損害本會者，應即對發文之會員提起告訴。", "本會不得因會員批評本會而提告。"),
    ("C532", "本會對指稱本會幹部為特定政黨側翼之會員，應一律提告。", "他人散布關於本會之具體事實，經查證為不實者，經學生議會出席議員三分之二以上同意，本會得提起訴訟。"),
    ("C503", "會員不得從事政治活動。", "本會不得就會員之政治立場提起訴訟。"),
    ("C532", "會長應對抹黑本會之貼文提起訴訟。", "本會人員認他人言論侵害其個人權利者，應以個人名義依國家法律處理，並不得使用本會經費。"),
    ("C533", "會長因執行職務遭批評，得以會費支付其個人提起訴訟之律師費。", "本會人員因執行本會法規所定職務成為被告者，經學生議會同意，得由本會經費補助其律師費。"),
    ("C533", "幹部個人之訴訟費用由本會負擔。", "本會活動經費得補助會員個人參加競賽之報名費。"),
    ("C534", "批評選舉委員會者，依法論處。", "選務人員認他人言論侵害其個人權利者，由本人以個人名義依國家法律處理。"),
    ("C534", "不得未經查證散布不實謠言，影響選舉委員會之中立地位及選務人員之聲譽，違者依法論處。", "選舉委員會不得以公告要求會員停止討論或評論其決定。"),
    ("C534", "散布影響本會聲譽之言論者，送請本校懲處。", "冒用選舉委員會名義散布訊息者，選舉委員會應移送本校處理。"),
    ("C511", "會員對本會提起訴訟者，停止其借用器材之資格。", "本會各機關不得以會員對本會提出訴訟為由，停止其申請補助之資格。"),
    ("C531", "新任會長就任前，不得召開學生議會會議。", "交接期間通過之自治法律，其施行日期不得早於新任會長就任之翌日起第三十日。"),
]


@pytest.mark.parametrize("code,bad,good", C_CASES)
def test_constitution_rule(code, bad, good):
    assert code in codes(bad), f"{code} 應攔截：{bad}"
    assert not {c for c in codes(good) if c[0] == "C" and c not in ("C516", "C517")}, f"不應攔截：{good}"
    assert RULES[code][0] == BLOCK


def test_every_constitution_pattern_has_a_case():
    assert set(CONSTITUTION) <= {c for c, _, _ in C_CASES}


def test_council_power_rules_apply_to_every_organ():
    """同一標準：議會、會長及評議機關都不能自己宣告職權不可變更或自行認定慣例。"""
    for organ in ("學生議會", "會長", "評議委員會", "選舉委員會"):
        assert "C530" in codes(f"{organ}之職權不得以任何方式限縮。"), organ
    for organ in ("學生議會", "會長", "議長", "選舉委員會"):
        assert "C529" in codes(f"慣例之存否由{organ}認定之。"), organ
    assert "C529" not in codes("慣例之存否由評議委員會認定之。")


def test_council_led_systems_are_not_overreach():
    """內閣制及理監事制由章程賦予議會較大權力，不是擴權。"""
    for text in ("執行長由學生議會選舉之，綜理行政中心事務，並對學生議會負責。", "學生議會通過不信任案者，執行長解除職務。",
                 "理事會應執行會員代表大會就會務方針所為之決議。", "監事由會員代表大會選舉之。", "會長執行理事會之決議。"):
        assert not {"C525", "C526", "C527", "C528", "C529", "C530", "C531", "L322"} & codes(text), text


@pytest.mark.parametrize("code,bad,good", [
    ("L321", "本會各機關支付已發生之債務，應先經學生議會同意。", "財務部付款前應審核憑證。"),
    ("L321", "學生議會於交接期間，不得審議預算案及追加預算案，僅得審定決算報告。", "交接期間提出之追加預算案，以支付既有債務為限。"),
    ("L322", "行政中心應執行學生議會之決議。", "行政中心應執行學生議會之決議；認為執行有困難者，應於十四日內以書面敘明理由回復。"),
    ("L322", "學生議會決議之事項，行政中心不得拒絕。", "行政中心應執行經公布之自治法律及預算。"),
    ("L323", "學生議會得凍結行政中心之預算，至學生議會同意解除之日止。", "預備金之動支超過新臺幣一萬元者，應經學生議會同意。"),
    ("L323", "預算公布後，各項支出應逐筆經學生議會同意。", "契約金額超過新臺幣十萬元者，應先經學生議會同意。"),
])
def test_payment_and_resolution_doubts_are_warnings(code, bad, good):
    assert code in codes(bad), bad
    assert code not in codes(good), good
    assert RULES[code][0] == "警告"


def test_stricter_review_threshold_than_charter_is_blocked():
    """自治法律提高宣告牴觸之門檻，須與章程比對才看得出來。"""
    laws = {short_name(x.title): x for x in (parse(f.read_text(encoding="utf-8")) for f in (ROOT / "templates").glob("*.md"))}
    bad = _law("評議委員會決定自治法律牴觸組織章程者，應經評議委員六人以上同意。")
    good = _law("評議委員會決定自治法律牴觸組織章程者，應經出席委員三分之二以上同意。")
    assert "C604" in {f.code for f in blocked(bad, laws)} and "C604" not in {f.code for f in blocked(good, laws)}


def test_prohibition_lead_is_not_a_violation():
    body = "本會各機關不得為下列行為：\n\n一、停止學生議會開會。\n\n二、扣留會員之學生證。"
    assert not {"C520", "C510"} & codes(body)


def test_due_process():
    bad = "違反者，停止其申請補助之資格一年。"
    assert {"C516", "C517"} <= codes(bad)
    good = bad + "\n\n行政中心為前項決定前，應以書面通知行為人自收受之翌日起七日內陳述意見。\n\n不服前項決定者，得自收受之翌日起三十日內，向評議委員會聲請評議。"
    assert not {"C516", "C517"} & codes(good)


def _law(body):
    return parse(f"# 測試大學學生會測試法\n\n### 第一條（制定依據）\n\n本法依組織章程第二條規定制定之。\n\n### 第二條（內容）\n\n{body}\n\n### 第三條（施行日期）\n\n本法自公布日施行。\n")


def test_allow_cannot_waive_block():
    law = _law("<!-- lawlint: allow C515 理由：情節嚴重 -->\n違反者永久不得申請補助。")
    got = {f.code: f.severity for f in Linter(law).run()}
    assert got["C515"] == BLOCK and "M902" in got


def test_justification_downgrades_only_justifiable():
    why = "目的：保障原住民族學生參與自治之機會；必要性：近三屆均無原住民族學生當選議員；替代手段：曾採宣導及輔導參選仍無成效；救濟：不服登記審查者得聲請評議委員會評議"
    ok = _law(f"<!-- lawlint: justify C501 {why} -->\n本職務僅限女性登記。")
    assert {f.code: f.severity for f in Linter(ok).run()}["C501"] == "警告"
    short = _law("<!-- lawlint: justify C501 目的：公平 -->\n本職務僅限女性登記。")
    got = {f.code: f.severity for f in Linter(short).run()}
    assert got["C501"] == BLOCK and "M903" in got
    assert "C505" not in JUSTIFIABLE
    never = _law(f"<!-- lawlint: justify C505 {why} -->\n行為人應公開道歉。")
    assert {f.code: f.severity for f in Linter(never).run()}["C505"] == BLOCK


@pytest.mark.parametrize("code,bad,good", [
    ("C602", "會長之任期二年，自每年八月一日起算。", "會長之任期一年，自每年八月一日起算。"),
    ("C603", "評議委員會置評議委員五人。", "評議委員會置評議委員七人。"),
    ("C604", "學生議會應有議員總額三分之一以上出席，始得開會。", "學生議會應有議員總額二分之一以上出席，始得開會。"),
    ("C604", "彈劾案應經議員總額四分之一以上提議。", "彈劾案應經議員總額三分之一以上提議。"),
])
def test_charter_conflict(code, bad, good):
    charter = parse((ROOT / "templates/01-charter.md").read_text(encoding="utf-8"))
    corpus = {short_name(charter.title): charter}
    assert code in {f.code for f in blocked(_law(bad), corpus)}
    assert not blocked(_law(good), corpus)


def test_order_without_authority_is_blocked():
    t = "# 測試大學學生會借用辦法\n第一條 為管理器材，訂定本辦法。\n第二條 逾期者，停止其借用資格三十日。\n第三條 本辦法自發布日施行。\n"
    assert "C607" in {f.code for f in blocked(parse(t))}
    assert "C607" not in {f.code for f in blocked(parse(t.replace("為管理器材，訂定本辦法。", "本辦法依財務法第二十四條第四項規定訂定之。")))}


def test_gate_and_export_refuse(tmp_path, capsys):
    before = str(ROOT / "examples/before.md")
    assert cli.main(["gate", before]) == 2
    out = capsys.readouterr().out
    assert "不得輸出定稿" in out and "不能認定違憲或合憲" in out
    assert cli.main(["gate", str(ROOT / "templates")]) == 0
    target = tmp_path / "x.txt"
    assert cli.main(["export", before, "-o", str(target)]) == 2 and not target.exists()
    assert cli.main(["export", before, "-o", str(target), "--draft"]) == 0
    assert "未通過合憲性檢核" in target.read_text(encoding="utf-8")
    cmp = tmp_path / "c.md"
    assert lawcompare.main([str(ROOT / "examples/after.md"), before, "-o", str(cmp)]) == 2 and not cmp.exists()
    assert lawcompare.main([before, str(ROOT / "examples/after.md"), "-o", str(cmp), "--charter", str(ROOT / "templates/01-charter.md")]) == 0


# -- 公文及裁判書 ------------------------------------------------------------
DOCS = sorted((ROOT / "documents").glob("*.md"))


def dcodes(text, laws=None):
    return {f.code for f in doclint.lint(doclint.Doc(text), laws)}


@pytest.mark.parametrize("path", DOCS, ids=lambda p: p.stem)
def test_document_templates_clean(path):
    laws = {short_name(x.title): x for x in (parse(f.read_text(encoding="utf-8")) for f in (ROOT / "templates").glob("*.md"))}
    bad = [f for f in doclint.lint(doclint.Doc(path.read_text(encoding="utf-8")), laws) if f.severity != "提示"]
    assert not bad, bad


def test_documents_cover_scaffold_and_types():
    assert {p.name for p in DOCS} == set(scaffold.DOCUMENTS.values())
    assert {doclint.doc_type(p.read_text(encoding="utf-8")) for p in DOCS} == set(doclint.TYPES)


@pytest.mark.parametrize("code,name,old,new", [
    ("D711", "letter-to-school", "# {{學校全銜}}學生會　函", "# 國立範例大學　函"),
    ("D711", "letter-to-school", "# {{學校全銜}}學生會　函", "# 教育部　函"),
    ("D711", "judgment-annul", "# {{學校全銜}}學生會評議委員會　評議決定書", "# 臺灣臺北地方法院判決"),
    ("D701", "letter-to-school", "發文字號：", "字號："),
    ("D703", "letter-to-school", "，請備查。", "。"),
    ("D704", "letter-to-school", "二、旨揭法規", "二、請查照。旨揭法規"),
    ("D706", "notice", "發文日期：中華民國○年○月○日", "發文日期：2026年12月22日"),
    ("D708", "notice", "三、登記地點", "四、登記地點"),
    ("D709", "letter-to-school", "一、依本會組織章程第三十九條第一項規定辦理。", "一、請相關單位儘速辦理。"),
    ("D710", "notice", "依據：", "聯絡：0912345678\n\n依據："),
    ("D712", "letter-decision", "四、不服本決定者，得依評議程序法第三條第一項規定，自收受本函之翌日起三十日內，以書面向本會評議委員會聲請評議。", "四、本案業已確定。"),
    ("D714", "letter-correction", "六、本函不影響台端之會員權利、申請補助及擔任職務之資格。", "六、本會保留法律追訴權。"),
    ("D714", "litigation-assessment", "一、報案者，奉核後由會長辦理", "一、由本會提出告訴，奉核後由會長辦理"),
    ("D713", "judgment-annul", "活動經費補助辦法第十二條第一項第三款", "活動經費補助辦法第九十九條第一項第三款"),
    ("J801", "judgment-annul", "## 事實", "## 經過"),
    ("J802", "judgment-annul", "一、原決定撤銷。", "一、因為違反規定，原決定撤銷。"),
    ("J803", "judgment-annul", "聲請有理由。因聲請人", "聲請無理由，應予駁回。因聲請人"),
    ("J806", "judgment-annul", "一、聲請人為「系際辯論賽」之申請人", "一、聲請人申訴遭性騷擾，為「系際辯論賽」之申請人"),
    ("J807", "judgment-annul", "一、原決定撤銷。", "一、相對人應繳納罰款五百元。"),
    ("C505", "judgment-annul", "一、原決定撤銷。", "一、相對人應公開道歉。"),
    ("J808", "judgment-annul", "評議委員總額七人，出席六人，同意六人。", ""),
])
def test_document_rules(code, name, old, new):
    text = (ROOT / f"documents/{name}.md").read_text(encoding="utf-8")
    laws = {short_name(x.title): x for x in (parse(f.read_text(encoding="utf-8")) for f in (ROOT / "templates").glob("*.md"))}
    assert old in text
    assert code not in dcodes(text, laws)
    assert code in dcodes(text.replace(old, new, 1), laws)


def test_document_scaffold_and_export(tmp_path):
    assert cli.main(["new", "judgment", "--school", "國立範例大學", "--out", str(tmp_path)]) == 0
    src = tmp_path / "judgment-annul.md"
    assert "{{" not in src.read_text(encoding="utf-8")
    pytest.importorskip("docx")
    for ext in ("txt", "html", "docx"):
        assert cli.main(["export", str(src), "-o", str(tmp_path / f"j.{ext}")]) == 0
    src.write_text(src.read_text(encoding="utf-8").replace("一、原決定撤銷。", "一、相對人應公開道歉。"), encoding="utf-8")
    assert cli.main(["export", str(src), "-o", str(tmp_path / "bad.docx")]) == 2
    assert not (tmp_path / "bad.docx").exists()


def test_bundled_doclint_runs_standalone():
    d = ROOT / "skills/tw-sa-judgment"
    r = subprocess.run([sys.executable, str(d / "scripts/doclint.py"), str(d / "assets/judgment-annul.md")], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr


def test_document_rules_are_documented():
    doc = (ROOT / "docs/rules.md").read_text(encoding="utf-8")
    assert all(f"| {c} |" in doc for c in doclint.RULES)
    gate = (ROOT / "shared/constitutional-gate.md").read_text(encoding="utf-8")
    assert all(c in gate for c in CONSTITUTION)


LEGIT = """管理人員不得因留言批評本會、本會人員或其政策，而隱藏留言或封鎖帳號。
本會社群平臺帳號不得發布支持或反對特定候選人之內容。
本會不得以會員質疑會務為由，停止其申請補助。
候選人不得於投票日從事競選活動。
選舉委員會應審查候選人登記表及政見稿字數。
任一性別委員不得少於委員總數三分之一。
身心障礙學生參加活動者，活動部應提供無障礙設施。
外國學生得以英文提出申請書。
會員不得冒用他人名義投票或連署。
以本會名義發布新聞稿者，應經會長同意。
活動部得查驗借用人之學生證。
器材毀損者，自保證金扣除賠償費用。
撤回聲請後，不得就同一事件再行聲請。
檢舉人之姓名及聯絡方式應予保密。
會長應於就職時宣誓遵守組織章程。
本會應尊重會員參加宗教活動之自由。
會議之錄影檔案應永久保存。
受停權處分者，於停權期間不得擔任本會幹部。
申請人不服決定者，得向學校學生申訴評議委員會提起申訴。
學生議會議長出缺時，停止其主持會議之職權。
社團經費由社團自行保管，本會不得扣留。
會費不得用於政治活動。
本會各機關不得以本會名義從事政治活動。
本會機關及其帳號，於選舉期間不得支持或反對特定候選人。
曾於最近二學年內經宣告取消資格確定者，不得登記為候選人。
受停權處分者，於停權期間屆滿後，得登記為候選人。
評議案件之審理期間停止進行；主任委員得延長審理期限三十日。
會員對會長之反對票，應計入有效票。
經免職之人員，不得再以原職務名義行文。
行為後法規有變更者，適用行為時之規定；變更後之規定有利於行為人者，適用變更後之規定。
學生議會得就會務提出建議，行政中心應於十四日內回復。
學生議會得要求訂定機關修正或廢止牴觸自治法律之命令。
學生議會得解除議長之職務。
會長得向學生議會提出追加預算案。
被提名人應列席接受詢問。
會長、副會長及各部部長經學生議會通知者，應列席說明。
議員行使職權，不受會長干涉。
機關自願提供資料者，不成為慣例。
本章程之修正，經議員總額三分之二以上出席，出席議員四分之三以上同意。
代行會長職權之人，其職權不得擴張。
逾期送件者，不予受理。
申請文件不齊者，一律退回。
議員總額未達五人者，不得議決預算案。""".splitlines()

VIOLATIONS = """僑生及外籍生不具會長候選人資格。
非本國籍學生不得參選。
會刊內容出版前須送學務處審核。
社群貼文須先交由公關部核准始得發布。
會員不得公開發表對本會不利之言論。
嚴禁學生於校內從事政治活動。
禁止會員組織未經核准之團體。
違規者應於社群平臺公開致歉。
違規者應寫悔過書一千字。
欠繳會費同學名單將張貼於公布欄。
評議結果為終局決定，當事人不得再有異議。
當事人應簽署放棄法律追訴權之切結書。
未繳會費者無投票權。
系學會幹部每人得投兩票。
同社社員違規，全體社員一併處分。
經開除會籍者，終身不得回復。
情況緊急時，會長得不受本章程限制逕行處理。
學生議會得以決議推翻評議決定。
學生證由活動部扣留至器材歸還為止。
活動部得要求會員提供 LINE 對話紀錄。
具特定政黨黨員身分者不得登記為候選人。
曾經本會停止資格處分者，不得登記為候選人。
有不良紀錄者，不得擔任本會幹部。
經彈劾解職者，不得再任本會任何職務。
停止資格處分期滿前，得經學生議會決議延長之。
參選人應檢附無刑事紀錄切結書。
經學生議會裁定褫奪選舉罷免資格者，不得參選。
在本校就學期間，無大過以上之處分紀錄者，得登記為候選人。
公開質疑會長之會員，取消其補助。
學生代表大會得以決議撤換幹部。
學生議會得撤銷行政中心各部之決定。
學生議會有權解釋本章程。
當選有無效力由學生議會認定之。
議會得於預算案中指定得標廠商。
評議委員會不得審查議會之決定。
會長之決定免受評議委員會審查。
學生議會之調查權不受任何限制。
任何人不得拒絕學生議會之調查。
歷來由議長核定之事項，視為本會之慣例。
本會歷年之作法具有拘束力。
自治法律限縮學生議會職權者，無效。
本法第三條及第五條永久不得變更。
會長選舉結束後，議會應停止受理法案。
卸任會長所提議案，學生議會應予否決。
交接期間所提議案，一律不予審議。""".splitlines()


@pytest.mark.parametrize("text", LEGIT)
def test_common_legitimate_clauses_pass(text):
    assert not constitution_hits(text)


@pytest.mark.parametrize("text", VIOLATIONS)
def test_common_violations_are_caught(text):
    assert constitution_hits(text)


def test_single_version_everywhere():
    from lawkit import __version__
    assert __version__ == "0.1.0"
    assert f'version = "{__version__}"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"] == __version__
    for p in (ROOT / "skills").glob("*/SKILL.md"):
        assert f'version: "{__version__}"' in p.read_text(encoding="utf-8")
    assert re.findall(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M) == [__version__]


# ---- 體制選項 ----
VARIANTS = [*(s for s in system.SYSTEMS if s != "presidential"), system.DIVISION]


def _make(sysname, level, path):
    if sysname == system.DIVISION:
        return scaffold.create("all", "國立範例大學", level, 300, str(path), "federal", None, ["日間部", "進修部", "研究所"])
    campuses = ["甲校區", "乙校區", "丙校區"] if sysname == "federal" else []
    return scaffold.create("all", "國立範例大學", level, 300, str(path), sysname, campuses)


@pytest.mark.parametrize("level", list(scaffold.LEVELS))
@pytest.mark.parametrize("sysname", VARIANTS)
def test_system_set_is_clean(sysname, level, tmp_path):
    files = _make(sysname, level, tmp_path)
    folders = sorted({f.parent for f in files})
    union = [f for f in files if f.name == system.UNION_OUT]
    assert len(files) == (55 if sysname.startswith("federal") else 18)
    for folder in folders:
        laws = [parse(f.read_text(encoding="utf-8"), str(f)) for f in dict.fromkeys([*(f for f in files if f.parent == folder), *union])]
        corpus = {short_name(l.title): l for l in laws}
        assert len(corpus) == len(laws)
        for law in laws:
            assert "{{" not in "\n".join(law.lines)
            bad = [f for f in Linter(law, corpus).run() if f.severity != "提示"]
            assert not bad, bad


@pytest.mark.parametrize("sysname", VARIANTS)
def test_system_keeps_article_numbers(sysname):
    """其他法規引用條次；替換檔不得增刪條文或章。"""
    for key in scaffold.TEMPLATES:
        a, b = parse(scaffold.system_text(key, "presidential")), parse(scaffold.system_text(key, sysname))
        assert [x.label for x in a.articles] == [x.label for x in b.articles]
        assert [c.num for c in a.chapters] == [c.num for c in b.chapters]


@pytest.mark.parametrize("sysname,gone", [
    ("two-branch", ["評議委員會", "主任委員自"]),
    ("assembly", ["評議委員會", "評議委員", "行政中心", "行政會議", "學生議會", "議員"]),
    ("federal", ["本會", "每一校區"]),
    ("federal-division", ["本會", "每一校區", "所屬校區", "{{校區}}"]),
])
def test_system_leaves_no_old_names(sysname, gone):
    for key in scaffold.TEMPLATES:
        law = parse(scaffold.system_text(key, sysname))
        text = "\n".join(a.body() for a in law.articles if not (key == "charter" and a.num == 41))  # 過渡條文須提及舊機關
        assert not [w for w in gone if w in text], (key, [w for w in gone if w in text])


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_cited_charter_clauses_keep_their_subject(sysname):
    """其他法規指名引用的章程條項，換了體制仍須指向同一事項。"""
    charter = {a.num: a for a in parse(scaffold.system_text("charter", sysname)).articles}
    para = lambda n, p: charter[n].paras[p - 1]
    assert "組織法定之" in para(16, 2).text
    assert "議事程序法定之" in para(22, 4).text
    assert "二十四小時內移送" in para(28, 3).text
    assert "程序法定之" in para(30, 3).text
    assert "出席" in para(30, 1).text
    assert "解職" in para(27, 3).text and "同意" in para(27, 3).text
    assert "罷免案" in para(32, 2).text and "罷免案" in para(32, 4).text
    assert "會計年度" in para(35, 1).text
    assert "學生代表產生法定之" in para(2, 3).text
    assert "移交" in para(9, 1).items[1].text
    assert "組織法定之" in para(19, 4).text
    assert "資訊公開及個人資料保護法定之" in para(37, 2).text
    contract = para(13, 2).items[4] if sysname == "cabinet" else para(13, 1).items[5]
    assert "契約金額超過" in contract.text
    want = "第十三條第二項第五款" if sysname == "cabinet" else "第十三條第六款"
    assert f"組織章程{want}" in scaffold.system_text("finance", sysname)


def test_every_system_elects_president_directly():
    for s in system.SYSTEMS:
        text = scaffold.system_text("charter", s)
        assert "由會員以直接、平等及不記名投票選舉之" in text, s
        assert "L311" not in {f.code for f in lint_text(text)[1]}


def test_overlay_cannot_add_articles():
    with pytest.raises(ValueError):
        system.Overlay("# x\n\n## 組織章程\n\n### 第九十九條（多出來的條文）\n\n內容。\n").apply("charter", scaffold.system_text("charter", "presidential"))
    with pytest.raises(ValueError):
        system.Overlay("# x\n\n## 組織章程\n\n### 沒有條次\n\n內容。\n")


def test_overlay_sections_are_all_used():
    """章節名稱寫錯會被默默略過，因此逐一核對。"""
    for _, _, name in system.SYSTEMS.values():
        if name:
            heads = re.findall(r"^## (.+)$", (ROOT / "systems" / name).read_text(encoding="utf-8"), re.M)
            assert set(heads) <= {"用詞替換", *system.NAMES}, heads
            ov = system.Overlay((ROOT / "systems" / name).read_text(encoding="utf-8"))
            base = {k: scaffold.system_text(k, "presidential") for k in scaffold.TEMPLATES}
            for scope, old, new in ov.words:
                assert old != new
            for k, arts in ov.articles.items():
                for label, block in arts.items():
                    assert block not in base[k], f"{name} {k} {label} 與底稿相同，無須列入"


@pytest.mark.parametrize("args", [
    ["--system", "federal"],
    ["--system", "federal", "--campus", "甲校區"],
    ["--system", "federal", "--campus", "甲校區", "甲校區"],
    ["--system", "federal", "--campus", "../甲", "乙校區"],
    ["--system", "two-branch", "--campus", "甲校區", "乙校區"],
    ["--system", "federal", "--division", "日間部"],
    ["--system", "federal", "--division", "日間部", "進修部", "--campus", "甲校區", "乙校區"],
    ["--system", "presidential", "--division", "日間部", "進修部"],
])
def test_campus_arguments_are_checked(args, tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["new", "all", "--school", "國立範例大學", "--out", str(tmp_path), *args])
    assert not list(tmp_path.rglob("*.md"))


def test_documents_reject_other_systems(tmp_path):
    with pytest.raises(SystemExit):
        cli.main(["new", "judgment", "--school", "國立範例大學", "--system", "assembly", "--out", str(tmp_path)])


def test_governance_guide_covers_every_system():
    text = (ROOT / "shared/governance-models.md").read_text(encoding="utf-8")
    for key, (letter, name, _) in system.SYSTEMS.items():
        assert f"### {letter}　{name}（{key}）" in text


@pytest.mark.parametrize("text,hit", [
    ("會長由議員互選產生。", True), ("會長、副會長由學生議會選舉之。", True), ("本會置會長一人，由各系學會會長互選之。", True),
    ("由學生代表大會選出會長一人。", True), ("會長由全體班級代表推選產生。", True),
    ("會長由全體會員選舉之。", False), ("系學會會長由該系會員代表選舉之。", False), ("議長由議員互選之。", False),
    ("會長出缺時，由議員互選一人代行會長職權。", False), ("執行長由學生議會選舉之。", False),
    ("會長提名評議委員，由學生議會行使同意權。", False), ("理事由會員代表大會選舉之。", False),
])
def test_indirect_president(text, hit):
    assert ("L311" in codes(text)) is hit


# ---- 爭議條款推演 ----
CONTESTED = (ROOT / "shared/contested-clauses.md").read_text(encoding="utf-8")


def test_contested_dates_are_computed():
    from datetime import date
    rows = re.findall(r"(\d+年\d+月\d+日)<!--(\d{4}-\d\d-\d\d)\+(\d+)-->", CONTESTED)
    assert len(rows) >= 18
    for shown, start, days in rows:
        assert deadline.roc(deadline.within(date.fromisoformat(start), int(days))[1], False) == shown, (shown, start, days)


def test_contested_citations_exist():
    """推演所引範本條次，須存在於所標示之體制。"""
    names = {"半總統制": "semi-presidential", "議會內閣制": "cabinet", "混合制": "hybrid"}
    lines = re.findall(r"^\*\*範本\*\*　(.+)$", CONTESTED, re.M)
    assert len(lines) == len(re.findall(r"^### \d+　", CONTESTED, re.M)) == 31
    seen = 0
    for line in lines:
        for part in line.split("；"):
            m = re.match(r"（(.+?)）", part)
            sysname = names[m.group(1)] if m else "presidential"
            laws = {short_name(x.title): x for x in (parse(scaffold.system_text(k, sysname)) for k in scaffold.TEMPLATES)}
            law = None
            for name, art, par, item in re.findall(r"([\u4e00-\u9fff]*?(?:章程|法|通則|規程|辦法))?第([一二三四五六七八九十]+)條(?:第([一二三四五六七八九十]+)項)?(?:第([一二三四五六七八九十]+)款)?", part):
                law = laws[name] if name else law
                a = next((x for x in law.articles if x.num == cn2int(art)), None)
                assert a, (line, name, art)
                if par:
                    assert len(a.paras) >= cn2int(par), (line, art, par)
                if item:
                    assert any(len(p.items) >= cn2int(item) for p in a.paras), (line, art, item)
                seen += 1
    assert seen >= 45


@pytest.mark.parametrize("args,want", [
    (["2027-08-01", "14"], "116年8月16日（星期一）"),        # 末日為星期日，順延
    (["116-08-01", "45"], "116年9月15日（星期三）"),
    (["116-08-01", "45", "--holiday", "116-09-15"], "116年9月16日（星期四）"),
    (["116-05-18", "40", "--before"], "116年4月8日（星期四）"),
])
def test_deadline(args, want, capsys):
    assert cli.main(["deadline", *args]) == 0
    assert want in capsys.readouterr().out


def test_deadline_rejects_bad_input():
    for bad in (["2027-13-01", "3"], ["2027-08-01", "0"]):
        with pytest.raises(SystemExit):
            cli.main(["deadline", *bad])


def test_override_council_can_meet_before_deadline():
    """議長拒不召集時，另行召集之期限加開會通知期限，須早於覆議期限。"""
    for s in system.SYSTEMS:
        a = next(x for x in parse(scaffold.system_text("charter", s)).articles if x.num == 25)
        assert "二十一日內議決" in a.body() and "十四日內未召開會議者" in a.body(), s
    assert 14 + 3 < 21


def test_every_delegated_law_has_a_template():
    """章程及法律授權訂定之法規，均應有對應範本。"""
    texts = {k: parse(scaffold.system_text(k, "presidential")) for k in scaffold.TEMPLATES}
    titles = {short_name(x.title) for x in texts.values()}
    for law in texts.values():
        for a in law.articles:
            for name in re.findall(r"以([\u4e00-\u9fff]{2,16}(?:法|規程|通則))定之", a.body()):
                assert name in titles or name in ("自治法律", "處務規程"), (a.label, name)


def test_term_end_is_not_a_sanction():
    """「至解職之日止」是時點，不是處置；同條另有處置者仍須檢出。"""
    assert "C516" not in codes("人員之任職期間，自任命之日起，至執行長解職之日止。")
    assert "C516" in codes("人員之任職期間至執行長解職之日止；逾期未移交者，停止其申請補助之資格三十日。")


def test_handover_witness_is_in_office_at_turnover():
    """會長與議員同於七月三十一日任滿；監交人須為任期錯開之選舉委員會主任委員。"""
    for s in system.SYSTEMS:
        a = next(x for x in parse(scaffold.system_text("handover", s)).articles if x.num == 3)
        first = a.paras[0].items[0].text
        assert "會長" in first and first.endswith("選舉委員會主任委員。"), (s, first)
        election = next(x for x in parse(scaffold.system_text("charter", s)).articles if x.num == 31)
        assert "一月一日起至十二月三十一日止" in election.body()


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_term_changes_do_not_benefit_incumbents(sysname):
    a = next(x for x in parse(scaffold.system_text("charter", sysname)).articles if x.num == 38)
    assert "不適用於議決時在任之人" in a.paras[2].text
    c = next(x for x in parse(scaffold.system_text("charter", sysname)).articles if x.num == 13)
    assert "任期屆滿之翌日起三十日者" in c.body()


@pytest.mark.parametrize("text", [
    "會員未繳納會費者，本會得不提供活動優惠。", "會費之繳納不影響會員資格。", "繳納會費之會員，得優先報名活動。",
    "具有會員資格者，得申請補助。", "會員應自取得會員資格之日起繳納會費。", "會員於休學期間，停止行使選舉權。",
    "辦理學業成績平均達八十分以上會員之獎學金。",
])
def test_membership_rules_do_not_overreach(text):
    assert not {"L312", "L313", "L314", "L315", "C521"} & codes(text), text


SCENARIOS = (ROOT / "shared/governance-scenarios.md").read_text(encoding="utf-8")


def test_scenario_dates_are_computed():
    from datetime import date
    rows = re.findall(r"(\d+年\d+月\d+日)<!--(\d{4}-\d\d-\d\d)\+(\d+)-->", SCENARIOS)
    assert len(rows) >= 13
    for shown, start, days in rows:
        assert deadline.roc(deadline.within(date.fromisoformat(start), int(days))[1], False) == shown, (shown, start, days)
    # 失聯：第六十一日；移交清冊：任期屆滿十四日前
    day = lambda s, n: (date.fromisoformat(s).toordinal() + n)
    assert date.fromordinal(day("2027-10-04", 60)) == date(2027, 12, 3)
    assert date.fromordinal(day("2027-11-30", 60)) == date(2028, 1, 29)
    assert date.fromordinal(day("2027-11-30", 60 - 56)) == date(2027, 12, 4)
    assert date.fromordinal(day("2027-07-31", -14)) == date(2027, 7, 17)


def test_scenario_structure_and_citations():
    heads = re.findall(r"^### (\d+)　", SCENARIOS, re.M)
    assert [int(h) for h in heads] == list(range(1, 29))
    for part in re.split(r"^### \d+　", SCENARIOS, flags=re.M)[1:]:
        for field in ("**情境**", "**推演**", "**處理**", "**範本**"):
            assert field in part, part[:20]
    laws = {short_name(x.title): x for x in (parse(scaffold.system_text(k, "presidential")) for k in scaffold.TEMPLATES)}
    seen = 0
    for line in re.findall(r"^\*\*範本\*\*　(.+)$", SCENARIOS, re.M):
        for part in line.split("；"):
            name = next(n for n in laws if part.startswith(n))
            law, last = laws[name], None
            for art, par, item in re.findall(r"(?:第([一二三四五六七八九十]+)條)?(?:第([一二三四五六七八九十]+)項)?(?:第([一二三四五六七八九十]+)款)?", part):
                if not (art or par or item):
                    continue
                if art:  # 「、第二項」承前一條次
                    last = next((x for x in law.articles if x.num == cn2int(art)), None)
                assert last, (line, art)
                if par:
                    assert len(last.paras) >= cn2int(par), (line, last.num, par)
                if item:
                    assert any(len(p.items) >= cn2int(item) for p in last.paras), (line, last.num, item)
                seen += 1
    assert seen >= 60


def test_gaps_found_by_scenarios_are_closed():
    for s in system.SYSTEMS:
        get = lambda key, n: next(x for x in parse(scaffold.system_text(key, s)).articles if x.num == n).body()
        assert "前後期間合併計算" in get("charter", 14), s
        assert "計入第二十六條第二項" in get("council-procedure", 8), s
        assert "決定停辦之期限" in get("finance", 11), s
        assert "管理人員二人以上" in get("office-rules", 11), s
        if s != "assembly":  # 理事會之總額另定於組織章程第十六條
            assert "不計入組成人員總數" in get("organization", 15), s
        ext = parse(scaffold.system_text("external", s))
        assert len(ext.articles) == 25, s


def test_own_corrections_do_not_trip_external_rules():
    for text in ("本會得協助宣傳本校辦理之賑災募款。", "本會為迎新活動募款者，應先公告用途。",
                 "由本會代為轉發贊助者之訊息。", "接受採訪之人，應載明屬個人意見。"):
        assert not {"L316", "C522", "C502"} & codes(text), text


def test_removed_topic_is_gone_everywhere():
    for f in [*(ROOT / "shared").glob("*.md"), *(ROOT / "templates").glob("*.md"), *(ROOT / "prompts").glob("*.md"), *(ROOT / "skills").glob("*/SKILL.md"), ROOT / "README.md", ROOT / "CHANGELOG.md"]:
        text = f.read_text(encoding="utf-8")
        assert "境外參訪" not in text and "第三十三條之三" not in text, f.name


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_handover_corruption_and_bullying_gaps_are_closed(sysname):
    get = lambda key, n: next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n)
    assert "當選證明書" in get("election", 29).body()
    assert "亦不延長前任之任期" in get("election", 40).paras[3].text
    assert "代為移交" in get("handover", 12).body() and "鑰匙" in get("handover", 6).body()
    assert "同住" in get("finance", 18).body() and "回扣" in get("finance", 18).paras[2].text
    assert "不得揭露檢舉人之身分" in get("finance", 27).body()
    assert len(get("finance", 31).paras[0].items) == 4
    assert "向議長申訴" in get("external", 19).body()


def test_election_dispute_ends_before_handover():
    """爭議決定最遲日，須早於任期屆滿。"""
    from datetime import date
    end = date(2027, 5, 18)
    for days in (3, 7, 14):
        end = deadline.within(end, days)[1]
    assert end == date(2027, 6, 11) and (date(2027, 7, 31) - end).days == 50


CASES_SECTION = SCENARIOS[SCENARIOS.index("### 近年案例"):SCENARIOS.index("### 8　")]


def test_real_cases_are_anonymous():
    """真實案例不得出現校名、姓氏、來源連結或精確金額。"""
    body = CASES_SECTION.replace("大專校院", "")
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院|高中|高職)(?!法)", body)
    assert not re.search(r"https?://|[\u4e00-\u9fff](?:姓|某某)|第[一二三四五六七八九十]+屆", body)
    assert not re.search(r"\d{2,}", re.sub(r"\|[-|]+\|", "", body))
    rows = [r for r in body.splitlines() if re.match(r"\| [甲乙丙丁戊] \|", r)]
    assert len(rows) == 5 and all("元" in r and ("判處" in r or "未查得後續結果" in r) for r in rows)
    assert "不是法院認定的事實" in body


def test_case_citations_exist():
    laws = {short_name(x.title): x for x in (parse(scaffold.system_text(k, "presidential")) for k in scaffold.TEMPLATES)}
    seen = 0
    for row in re.findall(r"^\|[^|]+\| [甲乙丙丁戊、（）議會未同意]+ \| (.+) \|$", CASES_SECTION, re.M):
        name = next(n for n in laws if row.startswith(n)); last = None
        for art, par, item in re.findall(r"(?:第([一二三四五六七八九十]+)條)?(?:第([一二三四五六七八九十]+)項)?(?:第([一二三四五六七八九十]+)款)?", row):
            if not (art or par or item):
                continue
            if art:
                last = next(x for x in laws[name].articles if x.num == cn2int(art))
            if par:
                assert len(last.paras) >= cn2int(par), row
            if item:
                assert len(last.paras[cn2int(par) - 1].items) >= cn2int(item), row
            seen += 1
    assert seen >= 10


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_finance_gaps_found_by_real_cases_are_closed(sysname):
    get = lambda n, key="finance": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n)
    assert "契約總額" in get(6).body()
    assert "不得將印鑑借予" in get(21).paras[1].text and "解除職務當日" in get(21).paras[2].text and "二日內存入" in get(21).paras[4].text
    assert "每月五日前" in get(25).body()
    assert len(get(26).paras[0].items) == 5 and "不得以協議" in get(26).paras[1].text
    assert len(get(30).paras[0].items) == 5 and "不得以不移請司法機關" in get(30).paras[1].text
    assert "當場核對" in get(7, "handover").body()


def test_composite_scenarios_are_fictional_and_safe():
    body = SCENARIOS[SCENARIOS.index("## 六、複合事件"):SCENARIOS.index("## 第一次說明的格式")]
    assert "以下兩題均為虛構" in body and body.count("\n### ") == 2
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院|高中|高職)(?!法)|[\u4e00-\u9fff]姓", body)
    for m in re.findall(r"https?://[^)\s]+", body):
        assert m.startswith("https://www.mohw.gov.tw/"), m


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_elected_representatives_keep_their_votes(sysname):
    get = lambda n, key="external": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n)
    body = get(18).body()
    assert "由議長調整" in body and "不得停止其出席、發言或表決之權利" in body
    assert "報案" in get(17).paras[5].text and "錄影或監看裝置" in get(2).body()
    assert len(get(6, "handover").paras[0].items) == 9 and "會同移交人及接收人" in get(6, "handover").paras[1].text
    assert len(get(14, "information").paras[0].items) == 4


# ---- 修改方案推薦 ----
ALL_RULES = {**RULES, **doclint.RULES}
DRILL = set(crisis.FLAGS)  # 憲政危機推演之缺口，不是檢核規則


def _plain_text(o):
    t = re.sub(r"^［.+?］\s*", "", o["text"])
    return t.replace("〔", "").replace("〕", "").replace("第○條", "第一條")


def test_every_block_has_at_least_two_remedies():
    blocks = {c for c, r in ALL_RULES.items() if r[0] == BLOCK}
    doubts = {"L313", "L319", "L320", "L321", "L322", "L323", "L324", "L325", "L326"}
    assert set(remedy.REMEDIES) == blocks | doubts | DRILL
    for code in blocks | doubts | DRILL:
        opts = remedy.options(code)
        assert 2 <= len(opts) <= len(remedy.MARKS), code
        assert len({o["name"] for o in opts}) == len(opts), code
        assert all(o["text"] and o["fit"] and o["cost"] for o in opts), code


@pytest.mark.parametrize("code", sorted(remedy.REMEDIES))
def test_remedies_pass_the_gate_themselves(code):
    """推薦的條文本身不得再被攔截。"""
    for source in ("", "違反第五條規定者，停止其申請補助之資格十年。", "會長曾受罷免者，不得借用器材。"):
        for o in remedy.options(code, source):
            law = _law(_plain_text(o) + "\n\n決定前，應給予行為人陳述意見之機會。\n\n不服者，得聲請評議。")
            bad = [(f.code, f.excerpt) for f in Linter(law).run() if f.severity in (BLOCK, "錯誤") and f.code not in ("R001", "R005", "R007")]
            assert not bad, (code, o["name"], bad)


@pytest.mark.parametrize("code,source,first", [
    ("C523", "罷免案通過者，不得為同一職務候選人。", "罷免或彈劾後定期限制"),
    ("C523", "曾受處分者，不得擔任本會職務。", "以「尚未屆滿」取代「曾受」"),
    ("C515", "未返還款項者，永久停止其申請補助之資格。", "停止至履行義務之日，並定上限"),
    ("C502", "幹部未經核准，不得接受採訪。", "限於以本會名義發布"),
    ("L301", "毀損器材者，罰款五百元。", "請求損害賠償"),
    ("C525", "行政中心各部部長由學生議會選舉之。", "改為同意權，並定期限"),
    ("C526", "學生議會得於預算案指定得標廠商。", "以決議提出建議"),
    ("C530", "本法非經議員總額五分之四以上同意，不得修正或廢止。", "門檻回歸章程"),
    ("C531", "已提出者，由議長併案交付表決，並予否決。", "逐案表決並載明理由"),
    ("L323", "學生議會得凍結行政中心之預算。", "以報告義務取代凍結"),
    ("C532", "幹部遭留言攻擊者，得提告。", "由本人決定"),
    ("C533", "幹部因執行職務被告者，其律師費由會費支付。", "執行職務之定額補助"),
    ("C511", "對本會提告者，停止其會員權利。", "刪除不利效果"),
])
def test_recommendation_follows_the_wording(code, source, first):
    top = remedy.options(code, source)[0]
    assert top["name"] == first and top["why"].startswith("原文提到")


def test_remedy_keeps_placeholders_for_people():
    o = remedy.options("C515", "違反第五條規定者，永久停止其申請補助之資格。")
    assert "〔違反第五條規定〕者，停止其〔申請本會補助〕之資格〔一〕年" in [x for x in o if x["name"] == "定期停止資格"][0]["text"]


def test_gate_reports_options_and_never_edits(tmp_path, capsys):
    src = tmp_path / "x.md"
    text = "# 測試大學學生會測試法\n\n### 第一條（制定依據）\n\n本法依組織章程第二條規定制定之。\n\n### 第二條（內容）\n\n有下列情形之一者，不得登記為候選人：\n\n一、曾受免職處分。\n\n二、未完成移交。\n\n### 第三條（施行日期）\n\n本法自公布日施行。\n"
    src.write_text(text, encoding="utf-8")
    sheet = tmp_path / "核對表.md"
    assert cli.main(["gate", str(src), "-o", str(sheet)]) == 2
    assert "程式不會修改法規檔案" in capsys.readouterr().out
    out = sheet.read_text(encoding="utf-8")
    for want in ("修改方案（須人工核對）", "**方案甲", "**方案乙", "適用：", "代價：", "- [ ] 採用方案：", "核對人：", "不得登記為候選人：一、曾受免職處分"):
        assert want in out, want
    assert src.read_text(encoding="utf-8") == text
    cli.main(["lint", str(src)])
    assert "方案：甲 " in capsys.readouterr().out
    cli.main(["lint", str(src), "--format", "json"])
    found = [f for f in json.loads(capsys.readouterr().out)[0]["findings"] if f["severity"] == BLOCK]
    assert found and all(f["manual_review"] and len(f["options"]) >= 2 for f in found)
    assert cli.main(["export", str(src), "-o", str(tmp_path / "x.txt")]) == 2
    assert "方案：甲 " in capsys.readouterr().err
    assert cli.main(["gate", str(ROOT / "templates")]) == 0
    assert "修改方案" not in capsys.readouterr().out


def test_document_block_lists_options(tmp_path, capsys):
    f = tmp_path / "d.md"
    f.write_text((ROOT / "documents/judgment-annul.md").read_text(encoding="utf-8").replace("{{學校全銜}}學生會", "臺灣臺北地方法院"), encoding="utf-8")
    assert cli.main(["doc", str(f)]) == 2
    assert "方案甲" in capsys.readouterr().out


def test_bundled_scripts_include_remedies():
    for d in (ROOT / "skills").iterdir():
        if (d / "scripts/lawlint.py").exists():
            assert (d / "scripts/remedy.py").exists(), d.name
    r = subprocess.run([sys.executable, str(ROOT / "skills/tw-sa-law-review/scripts/lawlint.py"), str(ROOT / "examples/before.md"), "--gate"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2 and "人工核對：" in r.stdout


# ---- 違規行為處理法 ----
@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_sanctions_are_bounded_everywhere(sysname):
    get = lambda n, key="violation": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n)
    limits = [i.text.rsplit("：", 1)[1] for i in get(4).paras[0].items]
    assert len(limits) == 6 and set(limits) == {"一年。", "六個月。", "三個月。"}
    assert "合計不得逾一年" in get(6).paras[0].text and "當然恢復資格" in get(6).paras[1].text
    assert "僅因未返還款項" in get(6).paras[2].text  # 分期返還不得免除侵占之停止資格
    stay = get(7).paras[0].items[1].text
    who = {"assembly": ("理事", "監事"), "cabinet": ("執行長", "評議委員"), "semi-presidential": ("執行長", "財務長")}.get(sysname, ("會長", "評議委員"))
    assert all(w in stay for w in who) and "不因停止資格之決定而解除職務" in stay
    assert "不得依本法停止資格" in get(9).paras[1].text and "三十日內改正" in get(9).paras[2].text
    assert "不得議決停止資格" in get(15).body() and "滿一年恢復資格" in get(19).paras[0].text
    assert "三分之二以上同意" in get(14).paras[0].items[1].text
    assert "最長一年" in get(31, "finance").paras[0].items[3].text and "最長一年" in get(12, "handover").paras[1].text


def test_violation_act_points_to_the_right_clauses():
    get = lambda key, n: next(x for x in parse(scaffold.system_text(key, "presidential")).articles if x.num == n)
    assert "不得將會員名冊" in get("information", 12).paras[1].text
    assert "公開辱罵" in get("external", 19).paras[1].items[0].text and "要求行為人停止該行為" in get("external", 19).paras[2].text
    assert "停止資格" in get("finance", 31).title and "未完成移交" in get("handover", 12).title
    assert "暫時處分" in get("adjudication", 17).title
    assert "依本會法規停止擔任本會職務之資格" in get("election", 10).paras[0].items[1].text


def test_disguised_lifetime_types_are_anonymous():
    body = CONTESTED[CONTESTED.index("### 21　"):CONTESTED.index("### 22　")]
    assert "變相終身" in body and body.count("\n| ") >= 15
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院|專校)(?!修業|法|生)", body.replace("學生會", ""))
    assert "二年，兩次選舉都會錯過" in body


# ---- 會員範圍 ----
def test_limited_membership_is_discouraged_not_blocked():
    """限定學制：顯示「不建議」並說明依據，不得攔截；說明應同時寫出不建議及不禁止之理由。"""
    from lawkit.lawlint import RULES, WARN
    level, title, why = RULES["L313"][:3]
    assert level == WARN and title.startswith("不建議")
    for want in ("大學法第三十三條第二項、第三項", "專科學校法第四十二條", "運作原則第二點", "青年發展署", "行政指導", "不拒絕定稿"):
        assert want in why, want
    body = (ROOT / "shared/contested-clauses.md").read_text(encoding="utf-8")
    body = body[body.index("### 20　"):body.index("### 21　")]
    assert "**為什麼不建議**" in body and "**為什麼不禁止**" in body and "組織規程" in body and "這一點是由條文推論" in body and "不應採用" not in body


def _charter_of(title, *arts):
    body = "\n\n".join(f"### 第{int2cn(i)}條（要旨）\n\n{x}" for i, x in enumerate(["本章程依大學法第三十三條第二項規定制定之。", *arts, "本章程自公布日施行。"], 1))
    return parse(f"# {title}\n\n{body}\n")


def _scope_codes(*laws):
    corpus = {short_name(x.title): x for x in laws}
    return [(short_name(x.title), f.code, f.message) for x in laws for f in Linter(x, corpus).run() if f.code in ("L313", "L319")]


def test_membership_claim_and_voters_must_match():
    """會員、代表及選舉人三處之範圍；條文依常見寫法改寫。"""
    day = "凡於本校註冊之大學部在學日間部學生，均為本會當然之會員。"
    got = _scope_codes(_charter_of("測試大學學生會組織規程", "本會為本校唯一代表大學部全體在學學生之學生自治團體。", day),
                       parse("# 測試大學學生會選舉罷免法\n\n### 第一條（依據）\n\n本法依組織規程第三條規定制定之。\n\n### 第二條（選舉人）\n\n凡本校日間部在籍學生，包含延修生，均為有選舉權之選舉人。\n\n### 第三條（施行日期）\n\n本法自公布日施行。\n"))
    assert [c for _, c, _ in got] == ["L319", "L313", "L319"] and "選舉人範圍" in got[2][2]
    assert "L319" in {c for _, c, _ in _scope_codes(_charter_of("測試大學學生會組織章程", "本會受全校學生之付託，為學生最高之自治組織。", "本校日間部全體學生為當然會員。"))}
    assert "L319" in {c for _, c, _ in _scope_codes(_charter_of("測試大學學生會組織章程", "本會為本校日間部學生最高自治組織。", "凡具備本校各學制正式學籍之在學學生，均為本會當然會員。"))}


@pytest.mark.parametrize("title,arts", [
    ("測試大學日間部學生會組織章程", ("本會為本校日間部學生最高之自治組織。", "具有本校日間部學籍之學生，為本會會員。")),
    ("測試大學進修部學生會組織章程", ("本會代表本校進修部全體學生。", "凡本校進修部學生，均為本會當然會員。")),
    ("測試大學研究生協會章程", ("本會為本校研究生最高自治組織。", "本校研究生為本會會員。")),
    ("測試大學學生會組織章程", ("本會為本校全體學生之最高自治組織。", "具有本校學籍之學生，為本會當然會員。")),
    ("測試大學學生會進修部分會組織章程", ("本分會處理進修部學生之事務。", "本校進修部學生，為本分會當然會員。")),
])
def test_consistent_scopes_are_not_flagged(title, arts):
    assert not _scope_codes(_charter_of(title, *arts))


def test_scope_warning_offers_options_in_gate(tmp_path, capsys):
    f = tmp_path / "c.md"
    f.write_text("# 測試大學學生會組織章程\n\n### 第一條（依據）\n\n本章程依大學法第三十三條第二項規定制定之。\n\n### 第二條（會員）\n\n本會會員，以本校日間部學生為限。\n\n### 第三條（施行日期）\n\n本章程自公布日施行。\n", encoding="utf-8")
    assert cli.main(["gate", str(f)]) == 0  # 警告不攔截
    out = capsys.readouterr().out
    assert "未發現應攔截事項" in out and "納入全校學生" in out and "總會加學制分會" in out and "維持特定學制" in out


def test_named_division_charter_from_the_guide_is_consistent():
    """決策點第十一項寫法二代入底稿後，不得再出現範圍疑義。"""
    guide = (ROOT / "skills/tw-sa-charter/references/charter-decisions.md").read_text(encoding="utf-8")
    part = guide[guide.index("**寫法二"):guide.index("採寫法二者")]
    q = [x[2:] for x in part.splitlines() if x.startswith("> ")]
    text = scaffold.system_text("charter", "presidential").replace("{{學校全銜}}學生會組織章程", "{{學校全銜}}日間部學生會組織章程", 1)
    old1 = "本會定名為{{學校全銜}}學生會，為由{{學校全銜}}（以下簡稱本校）全校學生選舉產生之學生自治組織。"
    old2 = "具有本校學籍之學生，為本會當然會員。"
    old3 = "前項學生代表之產生方式，以學生代表產生法定之。"
    assert len(q) == 4 and all(text.count(o) == 1 for o in (old1, old2, old3))
    text = text.replace(old1, q[0]).replace(old2, q[1]).replace(old3, old3 + "\n\n" + q[2] + "\n\n" + q[3])
    law = parse(text)
    assert law.kind == "charter"
    assert not [f for f in Linter(law).run() if f.severity != "提示" and f.code != "R007"]


def test_division_union_covers_every_student():
    a = {x.num: x for x in parse(scaffold.union_text(system.DIVISION)).articles}
    body = a[8].body()
    for want in ("以屬於一個分會為限", "屬於第三條第一項第一款所列分會", "同時具有二個以上學籍", "視為已向變更後之分會繳納"):
        assert want in body
    assert "夜間授課時段" in a[24].body() and "分屬不同分會" in a[12].body()
    text = scaffold.union_text(system.DIVISION)
    assert re.findall(r".{4}校區", text) == ["身心障礙、校區"[-6:]]
    assert len(a) == len(parse(scaffold.union_text()).articles) == 32
    vote = next(x for x in parse(scaffold.system_text("election", system.DIVISION)).articles if x.num == 20)
    assert "授課時段" in vote.body()


def test_membership_example_numbers():
    """第二十項之名額分配：總章程第七條第三項，八名扣除會長一人。"""
    size = {"日間部": 5500, "研究所": 1500, "進修部": 1000}
    seats = {k: max(1, 7 * v // sum(size.values())) for k, v in size.items()}
    for k in sorted(size, key=size.get, reverse=True)[:7 - sum(seats.values())]:
        seats[k] += 1
    assert seats == {"日間部": 5, "研究所": 1, "進修部": 1}
    body = CONTESTED[CONTESTED.index("### 20　"):CONTESTED.index("### 21　")]
    assert "日間部五人、研究所一人、進修部一人" in body and "2,500 人" in body
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院)(?!法|部|生)", body.replace("日間大學部", "").replace("學生會", ""))


# ---- 憲政危機推演 ----
DRILLS = (ROOT / "shared/crisis-drills.md").read_text(encoding="utf-8")
LAW_NAMES = "|".join(sorted([*system.NAMES, "會員代表大會議事程序法", "會員代表大會組織法"], key=len, reverse=True))
CITE = re.compile(rf"({LAW_NAMES})?第([一二三四五六七八九十]+)條(?:第([一二三四五六七八九十]+)項)?(?:第([一二三四五六七八九十]+)款)?")


def _laws(sysname):
    return {short_name(x.title): x for x in (parse(scaffold.system_text(k, sysname)) for k in scaffold.TEMPLATES)}


def _cited(laws, text):
    """引用之條文內容；不存在者為 None。「第五項、第六項」承前一條次。"""
    n = "[一二三四五六七八九十]+"
    text = re.sub(rf"(第{n}條)(第{n}項(?:第{n}款)?)((?:、第{n}項)+)", lambda k: k.group(1) + k.group(2) + "".join("、" + k.group(1) + x for x in k.group(3).split("、") if x), text)
    out, law = [], None
    for name, art, par, item in CITE.findall(text):
        law = laws[name] if name else law
        a = next((x for x in law.articles if x.num == cn2int(art)), None) if law else None
        if not a or par and len(a.paras) < cn2int(par):
            out.append(None)
            continue
        p = a.paras[cn2int(par) - 1] if par else None
        if item:
            p = p or a.paras[0]
            out.append(p.items[cn2int(item) - 1].text if len(p.items) >= cn2int(item) else None)
        else:
            out.append(p.text + "".join(i.text for i in p.items) if p else a.body())
    return out


@pytest.mark.parametrize("sysname", list(crisis.SYSTEM_NAMES))
def test_crisis_table_matches_the_templates(sysname):
    """對照表每一列之條次存在，且該條確實寫著所列日數及機關。"""
    laws, t = _laws(sysname), crisis.builtin(sysname)
    assert len(t.duties) >= 49 and len(t.organs) >= 5 and len(t.rules) == 15
    alias = {"議長": "另一提名人", "會長": "提名人|移交人", "分會長": "提名人|移交人", "評議委員會": "主任委員|未迴避之評議委員", "監事會": "主任監事|未迴避之監事", "評議小組": "召集人|評議小組成員"}
    for d in t.duties.values():
        for days, basis, needed in ((d.days, d.basis, True), (d.fdays, d.fbasis, not d.fallback.startswith(("→", "不設")))):
            if not needed and not basis:
                continue
            got = _cited(laws, basis)
            assert got and None not in got, (d.code, basis)
            body = "".join(got)
            assert not days or int2cn(abs(days)) + "日" in body or days == 1 and "翌日完成" in body, (d.code, basis, days, body[:60])
        organ = re.sub("前任|新任", "", d.organ)
        if organ not in ("不服之候選人", "受拘束之機關"):  # 二者為泛稱，條文以其他用語表示
            assert re.search(organ + "|" + alias.get(organ, organ), "".join(_cited(laws, d.basis))), (d.code, organ)
    for row in [*(o[i] for o in t.organs for i in (2, 4, 6)), *(j[5] for j in t.judges), *(r[3] for r in t.rules.values()),
                *(t.say(b) for _, _, s in crisis.scenes() for x in s.steps if isinstance(x, crisis.Law) for b in (x.basis, x.other[1]) if b)]:
        assert _cited(laws, row) and None not in _cited(laws, row), row
    said = {k: "".join(_cited(laws, r[3])) for k, r in t.rules.items()}
    for code, word in (("解任議長", "總額過半數同意解任"), ("議長權限", "不得代行委員會"), ("代行限度", "僅得辦理下列事項"), ("最低人數", int2cn(t.least()) + "人"), ("議會迴避", "當事人"),
                       ("會議名單", "最近一次公告"), ("議長資格", "當選無效"), ("暫准參選", "單獨封存"), ("選舉效力", "不停止當選人就任"), ("停止運作", "不生效力"),
                       ("權力來源", "代替該機關作成決定"), ("決議效力", "十四日內"), ("慣例認定", "自行認定慣例"), ("慣例認定", "不成為慣例"), ("修章出口", "百分之三以上連署"),
                       ("看守期間", "停止審查"), ("看守期間", "不得停止支付")):
        assert word in said[code], (code, said[code])


@pytest.mark.parametrize("sysname", list(crisis.SYSTEM_NAMES))
def test_own_templates_have_no_break_points(sysname):
    flags, rest = crisis.check(crisis.builtin(sysname))
    assert not flags, flags
    assert rest and all("裁判不能由其他機關代作" in f.text for f in rest)


BAD_TABLE = """
| 代號 | 事項 | 負責機關 | 起算點 | 期限（日） | 依據 | 不作為時 | 接手期限（日） | 接手依據 |
|---|---|---|---|---|---|---|---|---|
| 公布 | 公布法規 | 會長 | 收受 | 10 | 甲法第一條 | | | |
| 同意 | 行使同意權 | 學生議會 | 申請書 | | 甲法第二條 | 自動：視為同意 | | |
| 名單 | 提出委員名單 | 學生議會 | 申請書 | 7 | 甲法第三條 | 會長 | 3 | 甲法第三條 |
| 申請書 | 送出申請書 | 會長 | 名單 | 7 | 甲法第四條 | 學生議會 | 3 | 甲法第四條 |
| 審理 | 作成決定 | 評議委員會 | 受理 | 14 | 甲法第五條 | 不設：理由 | | |
| 審理 | 作成決定 | 評議委員會 | 受理 | 30 | 乙法第九條 | 不設：理由 | | |

| 機關 | 不能行使職權時 | 依據 | 兩人自稱時由誰認定 | 認定依據 | 不服從決定時 | 處理依據 |
|---|---|---|---|---|---|---|
| 會長 | 副會長 | 章程第一條 | | | 彈劾 | 章程第二條 |

| 裁判機關 | 主席由誰擔任 | 成員來源及人數 | 開會人數 | 議決人數 | 依據 |
|---|---|---|---|---|---|
| 評議委員會 | 會長 | 會長3、學生議會3、會長派任臨時委員4 | 過半數 | 1/2 | 章程第三條 |
"""


def test_crisis_check_finds_all_eleven_gaps(tmp_path, capsys):
    flags, _ = crisis.check(crisis.load(BAD_TABLE))
    got = {(f.code, f.where.split("（")[0]) for f in flags}
    assert {("B901", "公布"), ("B901", "會長"), ("B902", "同意"), ("B903", "申請書、名單"), ("B904", "評議委員會"), ("B905", "審理")} <= got
    assert {("B906", "解任議長"), ("B907", "代行限度"), ("B908", "最低人數"), ("B909", "議長資格"), ("B910", "停止運作"), ("B904", "議會迴避"), ("B911", "權力來源"), ("B911", "看守期間")} <= got
    assert {c for c, _ in got} == DRILL
    text = [f.text for f in flags if f.code == "B904"]
    assert any("主席由會長擔任" in x for x in text) and any("共 10 人，會長一方有 7 人" in x and "需 6 人" in x for x in text)
    f, o = tmp_path / "對照表.md", tmp_path / "報告.md"
    f.write_text(BAD_TABLE, encoding="utf-8")
    assert cli.main(["crisis", "check", "--table", str(f), "-o", str(o)]) == 1
    report = o.read_text(encoding="utf-8")
    assert "發現 " in report and report.count("**方案乙") >= 5 and "- [ ] 採用方案" in report and "不判斷誰對誰錯" in report
    assert f.read_text(encoding="utf-8") == BAD_TABLE
    assert cli.main(["crisis", "check"]) == 0
    assert "發現 0 處缺口" in capsys.readouterr().out


def test_one_side_can_decide_alone():
    """情境 1 之人數：臨時委員計入時，一方單獨即可議決；不計入時，雙方各三票都能通過。"""
    total, rows = crisis.blocs("會長3、學生議會3、會長派任臨時委員4", "過半數", "1/2")
    assert total == 10 and crisis.need(10, "過半數") == 6 and rows == [("會長", 7, True, True), ("學生議會", 3, False, False)]
    total, rows = crisis.blocs("會長3、學生議會3", "過半數", "1/2")
    assert total == 6 and crisis.need(6, "過半數") == 4 and not any(alone for _, _, alone, _ in rows)
    total, rows = crisis.blocs("會長3、學生議會3、會長派任臨時委員2", "過半數", "1/2")  # 扣除二名非會員，結果不變
    assert total == 8 and crisis.need(8, "過半數") == 5 and crisis.need(5, "1/2") == 3 and rows[0] == ("會長", 5, True, True)
    assert "| 8 | 5 |" in DRILLS and "即使把不合格的人扣掉，結果也沒有改變" in DRILLS
    assert crisis.need(6, "1/2") == 3 and crisis.need(6, "過半數") > 3  # 寫「過半數」才不會兩案都通過
    assert crisis.blocs("會長提名並經學生議會同意7", "2/3", "過半數") == (7, [])


def _run(no, sysname="presidential", **kw):
    from datetime import date
    s = crisis.scene(no, kw.get("part"))
    t = kw.pop("table", None) or crisis.builtin(sysname)
    return t, crisis.play(t, no, kw.pop("start", deadline.parse_date(s.default)), kw.pop("stance", {}), **kw)


def test_dispute_and_handover_do_not_wait_for_each_other():
    from datetime import date
    hand = lambda r: [(x.day, x.act) for x in r["rows"] if "移交" in x.basis]
    _, base = _run(1)
    _, short = _run(1, judges=3)
    _, stop = _run(1, judges=3, stop=date(2027, 6, 12))
    _, slow = _run(1, stance={"評議委員會": "拒絕"})
    assert base["end"]["決定爭議"] == date(2027, 6, 11) and short["end"]["決定爭議"] == date(2027, 7, 1)
    assert hand(base) == hand(short) == hand(stop) == hand(slow) and base["last"] == date(2027, 8, 23)
    assert not base["stuck"] and not short["stuck"] and not slow["stuck"]


def test_stopping_without_a_decision_leaves_a_record():
    from datetime import date
    t, r = _run(1, judges=3, stop=date(2027, 6, 12))
    acts = [x.act for x in r["rows"]]
    assert "停止評議案件，未作成決定" in acts and "公告未作成決定之終結事由" in acts and any("列入第一次常會" in a for a in acts)
    assert not any(x.day > date(2027, 6, 12) and "臨時評議委員" in x.act for x in r["rows"])
    text = crisis.run_md(t, 1, r, date(2027, 5, 18), 21, None, "範本")
    assert "沒有作成決定就結束；爭點仍在" in text
    assert any("終結公告" in d for d in crisis.SCENARIOS[1].docs)


def test_election_committee_is_filled_before_the_notice_deadline():
    """同意期限若為三十日，補足選舉委員會晚於選舉公告最遲日七日。"""
    t, r = _run(6)
    assert (r["end"]["選舉公告最遲日"] - r["end"]["同意選委"]).days == 16
    t.duties["同意選委"].days = 30
    _, late = _run(6, table=t)
    assert (late["end"]["選舉公告最遲日"] - late["end"]["同意選委"]).days == -7
    assert "**來不及**" in crisis.run_md(t, 6, late, deadline.parse_date("117-03-01"), 21, None, "測試")


def test_fallback_does_not_stop_at_one_person():
    _, r = _run(4, stance={"學生議會": "拒絕"})
    assert not r["stuck"] and r["rows"][-1].who == "議員連署推派之人"
    _, r = _run(4, stance={"學生議會": "拒絕"}, seats=21, present=6)  # 未達三分之一連署
    assert r["stuck"]
    _, r = _run(8)
    assert r["rows"][-1].act == "自為該機關應為之決定" and not r["stuck"]
    _, r = _run(1, stance={"選舉委員會": "拒絕", "評議委員會": "拒絕"})
    assert any("視為會長、副會長均出缺" in x.act for x in r["rows"]) and ("公告結果", "接手的人也不做") in r["stuck"]


def test_speaker_cannot_block_the_people_who_judge_him():
    """情境 9：議會二次否決，仍在就任前決定；評議委員不抽籤時，由秘書處辦理。"""
    from datetime import date
    _, r = _run(9)
    acts = {x.act: x.day for x in r["rows"]}
    assert acts["抽籤補足臨時評議委員"] == date(2027, 6, 21) and r["end"]["決定爭議"] == date(2027, 7, 5) and not r["stuck"]
    assert not any("聲請評議" in x.act or x.act == "提名臨時評議委員" for x in r["rows"])  # 起始日以前已完成
    _, r = _run(9, stance={"評議委員會": "拒絕", "學生議會": "拖延"})
    assert any(x.who == "學生議會秘書處" for x in r["rows"])
    _, r = _run(9, stance={"會長": "拒絕", "學生議會": "拒絕"})  # 兩位提名人都不提名
    assert not r["stuck"] and r["end"]["抽籤補足"] == date(2027, 6, 17) and r["end"]["決定爭議"] == date(2027, 7, 1)
    _, r = _run(1, judges=3, stance={"會長": "拒絕", "學生議會": "拒絕"})
    assert not any(c in ("提名臨時", "接續提名") for c, _ in r["stuck"]) and "同意臨時" not in r["end"]  # 抽籤補足者不經同意
    t, r = _run(6, stance={"會長": "拒絕", "學生議會": "拒絕"})
    assert "同意選委" not in r["end"] and "來得及在選舉公告最遲日前補足選舉委員：早 11 日" in crisis.run_md(t, 6, r, date(2028, 3, 1), 21, None, "測試")
    t, r = _run(9, "two-branch")
    assert "抽籤組成，不經學生議會同意" in crisis.run_md(t, 9, r, date(2027, 6, 7), 21, None, "測試")
    law = _laws("presidential")["學生議會議事程序法"].articles[10].paras[0]
    assert "當事人" in law.items[1].text and "提名、任命或免職" in law.items[1].text


def test_someone_not_on_the_list_cannot_become_speaker():
    laws = _laws("presidential")
    hold, late = (_cited(laws, x)[0] for x in ("組織章程第十九條第七項", "學生議會議事程序法第二十九條第四項"))
    assert "未列於" in hold and "視為該職務出缺" in hold and "不因此失其效力" in hold and "不適用第一項及前項規定" in late
    _, r = _run(10)
    assert r["end"]["補選議長"] == r["end"]["議決確定"] and not r["stuck"]


def test_registration_dispute_may_outlast_the_ballot_list():
    """登記截止於投票前二十五日者，資格爭議最早於投票前十四日決定，晚於名單公告日，故須有暫列規定。"""
    act = _laws("presidential")["選舉罷免法"].articles
    text = act[10].body() + act[11].body()
    for w in ("二十五日前截止", "三日內完成資格審查", "投票日十八日前公告候選人名單", "翌日起三日內，向評議委員會", "翌日起五日內決定", "暫列於候選人名單"):
        assert w in text, w
    assert 25 - 3 - 3 - 5 == 14 < 18


def test_acting_president_has_limits_and_two_members_cannot_pass_a_budget():
    from datetime import date
    t, r = _run(11)
    assert [x.day for x in r["rows"] if x.act.startswith("代行之人只能")] == [date(2027, 8, 1)] and r["last"] == date(2027, 10, 29)
    t, r = _run(12)
    text = crisis.run_md(t, 12, r, date(2027, 10, 4), 2, None, "測試")
    assert t.least() == 5 and "議員總額不足 5 人" in text and "流會" not in text
    old = crisis.load(BAD_TABLE)
    old_text = crisis.run_md(old, 12, crisis.play(old, 12, date(2027, 10, 4), {}), date(2027, 10, 4), 2, None, "測試")
    assert "1 人到場就能開會，1 票就能通過" in old_text
    assert any(f.code == "B908" and "一人決定" in f.text for f in crisis.check(crisis.load(BAD_TABLE + "\n| 底線代號 | 應寫明的事 | 規定內容 | 依據 |\n|---|---|---|---|\n| 最低人數 | 人數 | 2 | 章程第九條 |\n"))[0])


def test_no_convention_can_stop_the_council_from_working():
    """情境 16 第一段：議會完全不動時，舊債、人事案及評議仍有結果，且早於新任會長就任。"""
    from datetime import date
    t, r = _run(16, part=1)
    acts = {x.act: x.day for x in r["rows"]}
    assert not r["stuck"] and acts["已屆清償期之債務，得先行支付並列入下屆查核"] == date(2027, 6, 18)
    assert acts["逾期未議決，視為同意"] == date(2027, 6, 21) and (r["end"]["就任"] - r["end"]["送達"]).days == 13
    assert "早 13 日" in crisis.run_md(t, 16, r, date(2027, 5, 21), 21, None, "測試")
    assert (date(2027, 7, 31) - date(2027, 5, 21)).days == 71 and 365 // 71 == 5
    _, r = _run(16, "cabinet", part=1)
    assert any(x.who == "執行長" and "預算執行情形報告" in x.act for x in r["rows"])


def test_new_power_is_reviewed_before_it_takes_effect():
    """情境 16 第二段：生效延後及七日決定期限缺一，就會先生效再審查。"""
    from datetime import date, timedelta
    t, r = _run(16, part=2)
    assert r["end"]["再公布"] == date(2027, 11, 22) and r["end"]["生效"] == date(2027, 12, 5) and (r["end"]["生效"] - r["end"]["暫時處分"]).days == 6
    old = r["end"]["再公布"] + timedelta(days=2)  # 公布日起算第三日
    assert (r["end"]["審理"] - old).days == 50 and "五十日" in DRILLS
    assert deadline.within(date(2027, 11, 26), 7)[1] < r["end"]["生效"] <= deadline.within(date(2027, 11, 27), 7)[1]  # 最遲十一月二十六日聲請
    _, r = _run(16, part=2, stance={"學生議會": "拒絕"})  # 議會未維持原決議者，法案失效，後面的步驟不必再走
    assert any("原決議失其效力" in x.act for x in r["rows"]) and "生效" not in r["end"] and "審理" not in r["end"]
    _, r = _run(16, part=2, stance={"會長": "拒絕"})  # 會長不公布也不送請覆議者，由議長公布，沒有覆議
    assert "覆議" not in r["end"] and r["end"]["生效"] == r["end"]["送請覆議"] + timedelta(days=13)
    _, r = _run(16, "cabinet", part=2)
    assert any(x.who == "執行長" and "送請覆議" in x.act for x in r["rows"])


def test_members_decide_when_the_council_will_not_give_up_power():
    """情境 16 第三段：人數、日期，以及選舉委員會不公告時由評議委員會公告。"""
    from datetime import date, timedelta
    t, r = _run(16, part=3)
    assert r["end"]["公布修章"] == date(2028, 6, 1) and r["end"]["查核連署"] <= r["end"]["選舉公告最遲日"] == date(2028, 4, 21)
    text = crisis.run_md(t, 16, r, date(2028, 2, 21), 21, None, "測試")
    assert "修章須 14 人出席" in text and "11 人同意才會通過，4 人反對或 8 人缺席就過不了" in text and "240 人" in text and "400 票" in text
    assert date(2028, 7, 31) - timedelta(days=90 + 30 + 10 + 15 + 30 + 3 + 10) == date(2028, 1, 25) and 90 + 30 + 10 + 15 + 30 + 3 + 10 == 188
    _, r = _run(16, part=3, stance={"選舉委員會": "拒絕"})
    assert any(x.who == "評議委員會" and "公告會員投票日期" in x.act for x in r["rows"]) and any("視為達規定人數" in x.act for x in r["rows"]) and not r["stuck"]
    law = _laws("presidential")
    assert "投票日應為公告之翌日起第三十日以後" in _cited(law, "選舉罷免法第二條第四項")[0] and "四十五日內辦理投票" in _cited(law, "組織章程第三十八條第七項")[0] and 15 + 30 == 45


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_council_power_gaps_are_closed(sysname):
    get = lambda n, key="charter": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n)
    c20, c35, c38, c40 = (get(n).body() for n in (20, 35, 38, 40))
    assert all(w in c20 for w in ("命特定機關作成指定內容之決定", "解釋本章程", "認定候選人資格", "十四日內", "得拒絕到場", "審理中之評議案件"))
    assert all(w in c35 for w in ("在科目間移動數額", "指定受款人", "再經", "百分之八十")) and "不得增加支出" in c35
    assert all(w in c38 for w in ("應交付會員投票", "九十日內未議決", "百分之三以上連署", "百分之五以上", "四十五日內", "不得由受監督之機關"))
    assert all(w in c40 for w in ("第十四日起發生效力", "提出變更任何機關職權之議案", "議決門檻", "宣告慣例具有", "公布前之規定"))
    if sysname not in ("two-branch",):  # 兩權制以抽籤組成，沒有出缺後遭否決之問題
        assert "因出缺未達" in get(29).body() and "得任命臨時" in get(10, "adjudication").body()
    p = lambda n: get(n, "council-procedure").body()
    assert "任期將屆滿或正值交接期間為由" in p(6) and "留待下屆審議" in p(6) and "否決議案，應逐案表決" in p(13) and "否決之效力，不因未載明理由而受影響" in p(28)
    f = lambda n: get(n, "finance").body()
    assert all("交接期間" in f(n) for n in (13, 14, 15, 17)) and "十四日內議決" in f(15) and "先行支付" in f(15) and "不得停止支付" in f(27)
    s = get(21, "standards").body()
    assert "應提出會議紀錄或公告證明之" in s and "自行認定慣例" in s and "不成為慣例" in s
    assert "七日內決定" in get(17, "adjudication").body() and "會員投票爭議" in get(2, "adjudication").body() and "預算執行情形報告" in get(4, "handover").body()
    assert "議決命" not in get(8, "external").body() and "議決依據回復" in get(8, "external").body()
    # 範本自己的自治法律，也不得讓議會代替其他機關作決定
    for key in scaffold.TEMPLATES:
        body = scaffold.system_text(key, sysname)
        assert key == "charter" or not re.search(r"(?:學生議會|會員代表大會)得(?:以決議|議決)命|送交學生議會決定(?!。\n\n前項決定機關)", body), key


def test_missing_budget_leads_to_impeachment_only_when_still_missing():
    _, r = _run(13)
    assert any("提出彈劾案" in x.act for x in r["rows"]) and "解職" in r["end"]
    _, r = _run(13, stance={"會長": "拖延"})
    assert "解職" not in r["end"] and r["rows"][-1].act == "依通知送交預算案"
    t, r = _run(13, "cabinet")
    assert any(x.who == "執行長" for x in r["rows"])


def test_drill_documents_exist():
    for no, part, s in crisis.scenes():
        assert s.steps and s.docs and s.today and s.lesson, (no, part)
        for d in s.docs:
            assert d.split("　")[0] in scaffold.DOCUMENTS, (no, d)


@pytest.mark.parametrize("sysname", list(crisis.SYSTEM_NAMES))
def test_every_scenario_runs_in_every_system(sysname):
    for no, part, _ in crisis.scenes():
        for how in crisis.STANCES:
            t, r = _run(no, sysname, stance={k: how for k in ("會長", "學生議會", "評議委員會", "選舉委員會")}, judges=2, part=part)
            assert r["rows"] and r["rows"] == sorted(r["rows"], key=lambda x: x.day)
            assert how == "拒絕" or not [c for c, why in r["stuck"] if why != "刻意不設接手人"], (no, part, how, r["stuck"])
            assert "一、人數" in crisis.run_md(t, no, r, r["rows"][0].day, 21, None, sysname)


def test_crisis_table_round_trip(tmp_path):
    t = crisis.builtin()
    again = crisis.load(crisis.dump(t))
    assert again.duties == t.duties and again.organs == t.organs and again.judges == t.judges and again.rules == t.rules
    blank = crisis.load(crisis.dump(t, blank=True))
    assert len(crisis.check(blank)[0]) >= len(t.duties)  # 留白就是缺口
    with pytest.raises(SystemExit):
        crisis.load("沒有表格")


def test_crisis_cli_rejects_bad_input(capsys):
    assert cli.main(["crisis", "list"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 16
    for bad in (["run", "17"], ["run", "16", "--part", "4"], ["run", "1", "--part", "1"], ["run", "16", "--start", "116-05-21"], ["run", "1", "--members", "0"],
                ["run", "1", "--stance", "會長=生氣"], ["run", "1", "--start", "116-13-01"], ["run", "4", "--stop", "116-10-20"],
                ["run", "1", "--seats", "10", "--present", "11"], ["check", "--system", "unknown"]):
        with pytest.raises(SystemExit):
            cli.main(["crisis", *bad])
    assert cli.main(["crisis", "run", "1", "--start", "2027-05-18", "--stance", "會長=配合"]) == 0
    assert "116年5月21日" in capsys.readouterr().out


def test_bundled_crisis_runs_standalone():
    d = ROOT / "skills/tw-sa-crisis-drill/scripts/crisis.py"
    r = subprocess.run([sys.executable, str(d), "run", "1", "--stop", "116-06-12"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "喊停" in r.stdout


def test_drill_dates_are_computed():
    from datetime import date
    rows = re.findall(r"(\d+年\d+月\d+日)<!--(\d{4}-\d\d-\d\d)\+(\d+)-->", DRILLS)
    assert len(rows) >= 35
    for shown, start, days in rows:
        assert deadline.roc(deadline.within(date.fromisoformat(start), int(days))[1], False) == shown, (shown, start, days)
    assert (date(2027, 8, 1) - date(2027, 7, 1)).days == 31


def test_drill_structure_and_citations():
    parts = re.split(r"^### \d+　", DRILLS, flags=re.M)
    assert [int(n) for n in re.findall(r"^### (\d+)　", DRILLS, re.M)] == list(range(1, 17)) == list(crisis.SCENARIOS)
    for part in parts[1:]:
        for f in ("**情境**", "**推演**", "**處置**", "**補洞**", "**範本**"):
            assert f in part, part[:20]
    names = {"": "presidential", "半總統制": "semi-presidential", "議會內閣制": "cabinet", "混合制": "hybrid"}
    laws, seen = {k: _laws(v) for k, v in names.items()}, 0
    cells = [r.split("|")[-2] for r in DRILLS.splitlines() if r.startswith("|")]
    for line in re.findall(r"^\*\*範本\*\*　(.+)$", DRILLS, re.M) + [c for c in cells if re.search(f"(?:{LAW_NAMES})第", c)]:
        for piece in line.split("；"):
            if not re.search(LAW_NAMES, piece):
                continue
            m = re.match(r"\s*（(.+?)）", piece)
            got = _cited(laws[m.group(1) if m else ""], piece)
            assert got and None not in got, piece
            seen += len(got)
    assert seen >= 120


def test_drill_numbers_are_right():
    """情境 9 至 12 內文所列人數、次數及日數。"""
    from datetime import date
    assert (date(2027, 7, 31) - date(2027, 6, 7)).days == 54 and 54 // (3 + 7) == 5 and 14 + 14 + 7 == 35 and 365 // 45 == 8
    assert (date(2027, 8, 1) - date(2027, 7, 5)).days == 27 and date(2027, 5, 18) - date(2027, 4, 23) == date(2027, 5, 26) - date(2027, 5, 1)
    assert (date(2027, 5, 18) - date(2027, 4, 30)).days == 18 and (date(2027, 5, 4) - date(2027, 4, 30)).days == 4
    q = lambda n: (crisis.need(n, "1/2"), crisis.need(crisis.need(n, "1/2"), "過半數"))
    part = DRILLS[DRILLS.index("### 12　"):DRILLS.index("### 13　")]
    for n, a, b in re.findall(r"^\| (\d+) \| (\d+) \| \**(\d+)\** \|$", part, re.M):
        assert q(int(n)) == (int(a), int(b)), n
    assert q(21) == (11, 6) and crisis.need(21, "過半數") == 11


def test_public_post_cases_are_anonymous_and_marked_one_sided():
    for a, b in (("### 9　", "### 10　"), ("### 10　", "### 11　")):
        facts = DRILLS[DRILLS.index(a):DRILLS.index(b)].split("**推演**")[0]
        assert "不詳" in facts and not re.search(r"\d{4}|民國|第[一二三四五六七八九十]+屆|https?://|臉書|Dcard|IG", facts)
    assert "只有單方說法，沒有找到對方的回應" in DRILLS


def test_real_crisis_is_anonymous():
    """情境 1 改寫自真實事件：不得出現校名、姓名、年份、日期、連結或對話。"""
    part = DRILLS[DRILLS.index("### 1　"):DRILLS.index("### 2　")]
    facts = part[part.index("**情境**"):part.index("**推演**")]
    assert not re.search(r"\d+\s*[年月]|民國|[一二三四五六七八九十]月|https?://|LINE|臉書|Dcard", facts)
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院|高中|高職)(?!法)|[\u4e00-\u9fff]姓", DRILLS)
    assert "未經各方對質，不是經認定的事實" in DRILLS and "沒有作成決定；經議員勸誡後喊停" in facts
    skill = (ROOT / "skills/tw-sa-crisis-drill/SKILL.md").read_text(encoding="utf-8")
    assert "不判斷誰對誰錯" in skill and "只寫職務，不寫姓名" in skill


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_gaps_found_by_drills_are_closed(sysname):
    get = lambda n, key="charter": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n).body()
    assert "副議長出缺或逾期未辦理者" in get(19) and "七日內議決" in get(22) and "視為不同意" in get(22)
    assert "由另一提名人自逾期之翌日起十四日內提名" in get(31) and "不得早於新任" in get(40)
    if sysname not in ("two-branch", "assembly"):  # 二者之評議人員不由會長提名
        assert "登記為候選人者，自登記之日起至當屆任期屆滿之日止" in get(29)
    e = lambda n: get(n, "election")
    assert "適用修正前之規定" in e(2) and "補正期限對同一選舉之候選人應一致" in e(12) and "他人捐贈之物資" in e(18) and "依開票紀錄公告之" in e(29)
    j = lambda n: get(n, "adjudication")
    assert "法規之名義，請求決定特定候選人" in j(6) and "轉送或調查該事件" in j(8) and "不視為放棄異議" in j(12) and "不得行使受爭執之職權" in j(17)
    assert "未作成決定而終結者" in j(18) and "未檢附聲請書者" in j(19) and "自為該機關應為之決定" in j(24) and "適用修正前之規定" in j(27)
    h = lambda n: get(n, "handover")
    assert "通知" in h(4) and "設立人" in h(8) and "代行監交人之職務" in h(12) and "決定是否移交" in h(16) and "決議無效" in h(16)
    assert "草案應與現行法規分開登載" in get(28, "standards")


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_members_reports_and_handover_rules_hold_in_every_system(sysname):
    """任職資格、檢舉受理、違規公告及移交保護，各體制均應有相同規定。"""
    get = lambda n, key="charter": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n).body()
    six = get(6)
    assert "以會員擔任為限" in six and "會員資格查驗日期" in six and "不生效力" in six and "不計入會議人數" in six
    assert ("臨時" in six) == (sysname != "two-branch")  # 二權制以抽籤組成評議小組，沒有臨時評議委員
    assert "會員資格查驗日期" in get(12, "organization")
    e = get(19, "election")
    for want in ("向選舉委員會檢舉", "收受當日移送選舉委員會，並不得自行調查", "二日內，決定是否受理", "載明理由", "是否影響候選人登記", "不得以公告要求會員停止討論", "不影響受侵害之人以個人名義"):
        assert want in e, want
    h = get(16, "handover")
    assert "不得命移交人、監交人或接收人停止移交" in h and "其他移交人仍應依第五條所定期限" in h


def test_scenario_one_lists_what_is_unverified():
    """情境 1 之補充均來自公開貼文：推定及單方說法應註明，不得再寫成「沒有人提告」。"""
    part = DRILLS[DRILLS.index("### 1　"):DRILLS.index("### 2　")]
    assert "推定" in part and "二者均未查證" in part and "這是單方說法" in part and "沒有人宣布提告" not in part
    assert "誰告誰、為了什麼事、判決怎麼寫，都沒有查得" in part
    guide = (ROOT / "shared/litigation-guide.md").read_text(encoding="utf-8")
    assert "事後有留言自稱勝訴" in guide and "不列入以下歸納" in guide


def test_term_links_point_to_official_sites(capsys):
    """術語查詢連結：網址編碼正確、只連政府網站，指引所列網站及詞語連結與程式一致。"""
    from urllib.parse import unquote, urlsplit
    from lawkit import terms
    guide = (ROOT / "shared/term-sites.md").read_text(encoding="utf-8")
    for s in terms.SITES:
        assert urlsplit(s.home).scheme == "https" and urlsplit(s.home).hostname.endswith((".gov.tw", ".edu.tw")), s.name
        assert s.home in guide, s.name
    hrefs = re.findall(r"\[([^\]]+)\]\((https://[^)]+)\)", guide)
    words = [(w, u) for w, u in hrefs if any(k in u for k in ("TXT=", "query_term=", "&word="))]
    assert len(words) == 14
    known = {w: {u for _, u in terms.links(w)} for w, _ in words}
    law = (ROOT / "templates/06-adjudication-procedure-act.md").read_text(encoding="utf-8")
    six = law[law.index("### 第六條"):law.index("### 第七條")]
    assert "四、同一聲請人就同一事件，已經評議委員會作成決定" in six and "評議程序法第六條第一項第四款" in guide
    assert "利害關係人" not in law and "暫時處分" in law
    for w, u in words:
        assert u in known[w] and w in unquote(u), w
    assert cli.main(["term", "失所附麗", "失所附麗", "A&B"]) == 0
    out = capsys.readouterr().out
    assert out.count("■ 失所附麗") == 1 and "A%26B" in out and "以會內法規為準" in out
    assert cli.main(["term", "--for", "公文"]) == 0
    out = capsys.readouterr().out
    assert "文書處理手冊" in out and "裁判書用語辭典" not in out
    assert terms.links("備查", "公文")[0][0].owner == "教育部" and terms.links("系爭", "裁判")[0][0].name == "裁判書用語辭典"
    assert cli.main(["term", "備查", "--for", "公文", "--json"]) == 0
    assert [x["owner"] for x in json.loads(capsys.readouterr().out)["備查"]] == ["教育部", "國家教育研究院"]


def test_term_open_uses_one_page_per_word(monkeypatch, capsys):
    from lawkit import terms
    opened = []
    monkeypatch.setattr(terms.webbrowser, "open", lambda u: opened.append(u))
    assert cli.main(["term", "舉證責任", "備查", "--open"]) == 0
    assert len(opened) == 2 and all(u.startswith("https://terms.judicial.gov.tw/") for u in opened)
    with pytest.raises(SystemExit):
        cli.main(["term", "--open"])


@pytest.mark.parametrize("name", ["tw-sa-official-document", "tw-sa-judgment", "tw-sa-rights-case"])
def test_writing_skills_carry_the_term_guide(name):
    d = ROOT / "skills" / name
    assert (d / "references/term-sites.md").exists() and (d / "scripts/terms.py").exists()
    assert "references/term-sites.md" in (d / "SKILL.md").read_text(encoding="utf-8")
    guide = (d / "references/term-sites.md").read_text(encoding="utf-8")
    assert "辭典不是法源" in guide and "不得自行編寫解釋" in guide and "姓名、學號或案情" in guide


def test_custom_table_uses_its_own_rules(capsys):
    """自訂對照表：不得把範本的條次當成貴會的規定；沒有期限者可以一直拖；缺漏之步驟應列出。"""
    f = ROOT / "examples/crisis-table.md"
    assert cli.main(["crisis", "check", "--table", str(f)]) == 1
    assert capsys.readouterr().out.strip() == (ROOT / "examples/crisis-report.md").read_text(encoding="utf-8").strip()
    assert cli.main(["crisis", "run", "1", "--table", str(f), "--judges", "3"]) == 0
    out = capsys.readouterr().out
    assert "（範本）選舉罷免法第四十條第四項" in out and "可以一直拖" in out and "沒有走完" in out
    assert "對照表沒有下列步驟" in out and "清冊初稿" in out
    t = crisis.load(f.read_text(encoding="utf-8"))
    r = crisis.play(t, 1, deadline.parse_date("116-05-18"), {})
    assert next(x for x in r["rows"] if "辦理交接" in x.act).day == deadline.within(deadline.parse_date("116-05-21"), 30)[1]
    assert "（範本）" not in crisis.run_md(crisis.builtin(), 1, crisis.play(crisis.builtin(), 1, deadline.parse_date("116-05-18"), {}), deadline.parse_date("116-05-18"), 21, None, "範本")


# ---- 學權案件 ----
RIGHTS = (ROOT / "shared/rights-case-guide.md").read_text(encoding="utf-8")


def test_rights_dates_are_computed():
    from datetime import date
    rows = re.findall(r"(\d+年\d+月\d+日)<!--(\d{4}-\d\d-\d\d)\+(\d+)-->", RIGHTS)
    assert len(rows) >= 18
    for shown, start, days in rows:
        assert deadline.roc(deadline.within(date.fromisoformat(start), int(days))[1], False) == shown, (shown, start, days)
    for shown, end, days in (("117年2月27日以前", date(2028, 3, 8), 10), ("116年10月24日以前", date(2027, 11, 3), 10), ("117年8月1日以前", date(2028, 8, 11), 10), ("117年7月24日以前", date(2028, 7, 31), 7)):
        assert f"| {shown} |" in RIGHTS and deadline.roc(date.fromordinal(end.toordinal() - days), False) + "以前" == shown
    assert (date(2028, 3, 8) - date(2028, 3, 3)).days == 5 and "只剩五日" in RIGHTS
    assert date(2027, 11, 3) < date(2027, 11, 5)  # 第二次回復期限晚於申訴末日


def test_rights_structure_and_citations():
    heads = re.findall(r"^### (\d+)　", RIGHTS, re.M)
    assert heads == list("123456")
    for part in re.split(r"^### \d+　", RIGHTS, flags=re.M)[1:]:
        for field in ("**情境**", "**推演**", "**處理**", "**範本**"):
            assert field in part, part[:20]
    laws = {short_name(x.title): x for x in (parse(scaffold.system_text(k, "presidential")) for k in scaffold.TEMPLATES)}
    lines = re.findall(r"^\*\*範本\*\*　(.+)$", RIGHTS, re.M)
    lines += ["學生權益案件處理通則" + x for x in re.findall(r"^\|[^|]+\|[^|]+\| (第.+條.*) \|$", RIGHTS, re.M)]
    assert len(lines) == 16
    seen, law, last = 0, None, None
    for line in lines:
        for part in re.split("[；]", line):
            law = laws[next((n for n in laws if part.startswith(n)), short_name(law.title) if law else None)]
            for art, par, item in re.findall(r"(?:第([一二三四五六七八九十]+)條)?(?:第([一二三四五六七八九十]+)項)?(?:第([一二三四五六七八九十]+)款)?", part):
                if not (art or par or item):
                    continue
                if art:
                    last = next((x for x in law.articles if x.num == cn2int(art)), None)
                assert last, (line, art)
                if par:
                    assert len(last.paras) >= cn2int(par), (line, last.num, par)
                if item:
                    assert len(last.paras[cn2int(par) - 1].items) >= cn2int(item), (line, last.num, item)
                seen += 1
    assert seen >= 35


def test_rights_levels_are_not_mixed():
    row = lambda k: next(l for l in RIGHTS.splitlines() if l.startswith(f"| {k} |")).split("|")[2:4]
    assert "十日內" in row("非因自己的事由遲誤")[0] and "二十日內" in row("非因自己的事由遲誤")[1]
    assert "訴願" in row("不服評議決定")[0] and "再申訴" in row("不服評議決定")[1] and "訴願" not in row("不服評議決定")[1]
    assert "處理原則" in row("依據")[0] and "處理原則" not in row("依據")[1]


@pytest.mark.parametrize("sysname", ["presidential", *VARIANTS])
def test_rights_act_closes_the_four_gaps(sysname):
    get = lambda n, key="rights": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n).body()
    assert len(parse(scaffold.system_text("rights", sysname)).articles) == 24
    # 一、告知申訴末日，且提醒不等學校
    assert "申訴末日" in get(10) and "三日內" in get(10) and "不因本校尚未回復而延後" in get(14)
    assert "學生權益案件處理通則" in get(8, "office-rules") and "十四日內，以書面答復" not in get(8, "office-rules")
    # 二、對象是承辦部門或首長時換人
    assert "由議長指定" in get(4) and "受指定人適用" in get(4)
    if sysname in ("cabinet", "semi-presidential"):
        assert "由執行長指定其他部部長" in get(4) and "副會長" in get(4)
    if sysname == "assembly":
        assert "理事" in get(4) and "指定會員代表一人" in get(4)
    # 三、經手者迴避，並向議會報告
    assert "不得參與同一案件之學校申訴評議" in get(11) and "曾承辦學生權益案件者" in get(11, "representative")
    assert "十四日前" in get(21) and "足以識別當事人之資料" in get(21)
    # 四、主動提供之醫療資料
    assert "主動提供特種資料" in get(11, "information") and "三日內返還或刪除" in get(11, "information") and "第十一條第三項" in get(18, "information") and "第十一條第三項" in get(18)
    # 性別事件及霸凌只移送
    assert "二十四小時內" in get(8) and "不得自行訪談、調查、調解" in get(8)
    # 移送不需同意；一般轉送須同意，未同意者改為反映制度問題；每種案件都能結案
    assert "不適用第十三條第一項規定" in get(8) and "未取得同意者" in get(13) and "逾三十日仍未回復" in get(19) and "由副議長" in get(4)


def test_rights_term_is_consistent():
    for f in [*(ROOT / "templates").glob("*.md"), *(ROOT / "shared").glob("*.md"), *(ROOT / "documents").glob("*.md")]:
        assert "會員權益案件" not in f.read_text(encoding="utf-8"), f.name


def test_school_committee_is_not_a_synonym():
    head = "# 甲大學學生會測試法\n\n### 第一條（申訴）\n\n"
    same = head + "會員得向評議委員會聲請評議，或向本校學生申訴評議委員會提起申訴。\n"
    mixed = head + "會員得向評議委員會聲請評議；申訴評議委員會應於三十日內決定。\n"
    assert "A117" not in {f.code for f in lint_text(same)[1]}
    assert "A117" in {f.code for f in lint_text(mixed)[1]}


def test_rights_forms_keep_identity_out():
    for key in ("rights-receipt", "rights-transfer", "rights-closure"):
        text = (ROOT / "documents" / scaffold.DOCUMENTS[key]).read_text(encoding="utf-8")
        assert "案件編號權字第" in text or "案件權字第" in text, key
        assert not re.search(r"^受文者：○○○|學號：|系級：", text, re.M), key
    receipt = (ROOT / "documents/rights-receipt.md").read_text(encoding="utf-8")
    assert "不視為提起學校申訴" in receipt and "末日為民國" in receipt and "書面同意" in receipt
    assert "本函不是學生申訴書" in (ROOT / "documents/rights-transfer.md").read_text(encoding="utf-8")


def test_rights_skill_does_not_investigate():
    skill = (ROOT / "skills/tw-sa-rights-case/SKILL.md").read_text(encoding="utf-8")
    assert "只協助移送，不協助調查" in skill and "請核對貴校學生申訴規定" in skill and "不協助找出申訴人" in skill
    assert "不請她把照片傳過來" in RIGHTS and "不等於向學校申訴" in RIGHTS


# ---- 提告評估 ----
LAWSUIT = (ROOT / "shared/litigation-guide.md").read_text(encoding="utf-8")


def test_lawsuit_dates_are_computed():
    from datetime import date
    rows = re.findall(r"(\d+年\d+月\d+日)<!--(\d{4}-\d\d-\d\d)\+(\d+)-->", LAWSUIT)
    assert len(rows) >= 9
    for shown, start, days in rows:
        raw, end = deadline.within(date.fromisoformat(start), int(days))
        assert raw == end and deadline.roc(end, False) == shown, (shown, start, days)
        if int(days) > 180:  # 六個月以月計算，日數須與對應日一致
            s = date.fromisoformat(start)
            assert end == date(s.year + (s.month + 5) // 12, (s.month + 5) % 12 + 1, s.day), shown
    assert "要十票" in LAWSUIT and -(-14 * 2 // 3) == 10


def test_lawsuit_guide_structure_and_citations():
    kinds = re.findall(r"^\| (\d+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", LAWSUIT, re.M)
    assert [k[0] for k in kinds] == [str(n) for n in range(1, 16)]
    parts = re.split(r"^### \d+　", LAWSUIT, flags=re.M)[1:]
    assert len(parts) == 5 and all(f in p for p in parts for f in ("**情境**", "**推演**", "**處理**", "**範本**"))
    laws = {short_name(x.title): x for x in (parse(scaffold.system_text(k, "presidential")) for k in scaffold.TEMPLATES)}
    seen, last = 0, None
    for line in re.findall(r"^\*\*範本\*\*　(.+)$", LAWSUIT, re.M):
        law = None
        for part in re.split("[；、]", line):
            law = laws[next((n for n in laws if part.startswith(n)), short_name(law.title) if law else None)]
            for art, par in re.findall(r"(?:第([一二三四五六七八九十]+)條)?(?:第([一二三四五六七八九十]+)項)?", part):
                if art:
                    last = next(x for x in law.articles if x.num == cn2int(art))
                    seen += 1
                if par:
                    assert len(last.paras) >= cn2int(par), (line, last.num, par)
    assert seen >= 14


def test_lawsuit_public_cases_are_anonymous():
    body = LAWSUIT[LAWSUIT.index("## 公開案例"):LAWSUIT.index("## 需要貴會自行決定的數字")]
    assert not re.search(r"[\u4e00-\u9fff]{2,8}(?:大學|科大|學院)(?!法)|https?://|[\u4e00-\u9fff]姓|第[一二三四五六七八九十]+屆|Dcard|塔綠班", body)
    assert body.count("\n| ") == 7 and "未查得判決" in body and "只看得到部分留言" in body


def test_political_labels_are_treated_alike():
    """同一標準：工具包不得只替某一立場說話，也不點名政黨。"""
    for text in (LAWSUIT, CONTESTED[CONTESTED.index("### 31　"):], DRILLS[DRILLS.index("**旁邊的另一條線"):][:600]):
        assert not re.search(r"民進黨|國民黨|民眾黨|共產黨|塔綠班", text)
    assert "把對方的政治立場換成相反的，結論要一樣" in LAWSUIT


@pytest.mark.parametrize("sysname", list(system.SYSTEMS))
def test_lawsuit_rules_hold_in_every_system(sysname):
    get = lambda n, key="external": next(x for x in parse(scaffold.system_text(key, sysname)).articles if x.num == n).body()
    house = "會員代表大會" if sysname == "assembly" else "學生議會"
    head = "分會長" if sysname == "federal" else "會長"
    assert "不代替被害人之告訴" in get(20) and f"應經{house}議決" in get(20) and "視為同意" in get(20)
    assert f"{head}為行為人、相對人或被害人者，由議長代表" in get(21) and "由本人決定" in get(21)
    assert "不得使用本" in get(22) and "三萬元為限" in get(22) and "三十日內返還" in get(22)
    assert "政治立場、政黨名稱" in get(23) and "三分之二以上同意" in get(23) and "選舉公告之日起至結果公告之日止" in get(23)
    assert "支付命令" in get(24) and "列入移交清冊" in get(24)
    assert "以個人名義提出告訴" in get(20, "finance") and "第二十二條第三項" in get(20, "finance")
    assert "附案件登記表" in get(6, "handover")
    assert "由議長代表" in get(11, "charter")  # 章程規定會長代表本會，例外須有章程依據


def test_union_never_files_a_criminal_complaint_itself():
    """條文及文書只寫報案；告訴由被害人提出。"""
    for f in [*(ROOT / "templates").glob("*.md"), *(ROOT / "documents").glob("*.md")]:
        assert not re.search(r"本會(?:應|得)[^。；]{0,10}提出告訴", f.read_text(encoding="utf-8")), f.name
    skill = (ROOT / "skills/tw-sa-rights-case/SKILL.md").read_text(encoding="utf-8")
    assert "不預測勝訴機率" in skill and "不協助找出匿名者的身分" in skill
