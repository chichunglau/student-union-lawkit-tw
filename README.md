# 學生自治法規撰寫工具包

[![CI](https://github.com/chichunglau/student-union-lawkit-tw/actions/workflows/ci.yml/badge.svg)](https://github.com/chichunglau/student-union-lawkit-tw/actions/workflows/ci.yml)

協助臺灣的學生會、學生議會及評議委員會，用 AI 撰寫只有一種解釋的法規。適用大學、專科學校及高級中等學校。

「過半數同意」是議員總額的一半，還是出席議員的一半？會長收到法案後不公布也不退回，接下來怎麼辦？學生自治的爭議，多半不是有人違法，而是條文沒寫清楚。本專案提供：

- **十四個 AI 技能**：章程、法規標準法、組織法、程序法、財務法、特別法、自治命令、修正案、審查、整體規劃、憲政危機推演、學權案件經手，以及公文、裁判書。
- **十八部互相引用的範本法規**：共四百十二條，可直接改成貴校版本。
- **七種體制任選**：三權、兩權、內閣、混合、理監事、聯邦（依校區或依學制設分會）、半總統，各有整套範本，並說明利弊。
- **爭議條款推演**：三十一個常見爭議代入實際人數及日期走一遍，說明兩邊的理由及建議寫法，包括監督和擴權怎麼分、選後看守期間能做什麼、學生會能不能告批評自己的會員。
- **治理問題推演**：二十八個情境，從敗選拒絕交接、職場霸凌、回扣及款項短少，到活動受傷、聲明寫錯、記者來電、贊助及複合事件，說明誰在什麼時候做什麼；財務部分附五件不具名的近年案例。
- **憲政危機推演**：機關停擺、互不承認、互相等待或單獨坐大時，排出逐日時間表，標出十一種缺口，例如沒有人接手、球員兼裁判、換不掉人、權力自己說了算。十六個情境，含三件不具名的真實事件；也可以填入貴會自己的法規推演。
- **學權案件經手指引**：同學來投訴，先送哪裡、哪一天申訴期限到、什麼不能做。六個情境，附受理通知、轉送學校函及結案通知；分列大專校院與高級中等學校的差別。
- **提告評估指引**：被罵、會費被侵占、收到支付命令，要不要告、誰來告、錢誰出。十五種案件、期限表、八個問題及五個推演題，附提告評估表及請求更正函。
- **十八份公文及裁判書範本**：函、公告、開會通知單、簽、令、會議紀錄、評議決定書、裁定書，含保留異議之函、案件終結公告、請求更正函、提告評估表及學權案件三份通知。
- **術語查詢連結**：寫公文或裁判書時，一鍵連到司法院、行政院、國家教育研究院及教育部的官方網站查用語，並附白話寫法。見 [術語查詢網站](shared/term-sites.md)。
- **檢核程式**：找出灰色地帶、引用錯誤、用字錯誤及結構缺漏。不需連網，不需安裝其他套件。
- **防違憲攔截**：有違憲疑義、牴觸章程或逾越自治權限的條文，程式拒絕輸出定稿，並列出二種以上修改方案、適用情形及代價，附人工核對表。
- **修正條文對照表產生器**：自動比對新舊條文，輸出 Word。

## 三種用法

### 一、只會用聊天視窗

1. 打開 [`prompts/compact.md`](prompts/compact.md)，複製全文。
2. 貼進 ChatGPT、Claude、Gemini、Copilot、DeepSeek 或其他模型的對話、自訂指令或專案指示。
3. 說明需求，例如：「我們是國立○○大學學生會，要寫選舉罷免法。」

要寫特定類型時，改貼或上傳該類型的完整版，內含範本全文：

| 要寫什麼 | 檔案 |
|---|---|
| 不確定從哪裡開始 | [law-planner.md](prompts/law-planner.md) |
| 學生會章程 | [charter.md](prompts/charter.md) |
| 法規標準法、資訊公開及個資、職務移交、違規行為處理 | [legislation-standards.md](prompts/legislation-standards.md) |
| 組織法、對外事務及重大事件處理 | [organization-act.md](prompts/organization-act.md) |
| 議事、選舉罷免、學生代表、評議程序 | [procedure-act.md](prompts/procedure-act.md) |
| 會費、預算、核銷 | [finance-act.md](prompts/finance-act.md) |
| 特別法、特別條例 | [special-act.md](prompts/special-act.md) |
| 辦法、細則、規則 | [subordinate-regulation.md](prompts/subordinate-regulation.md) |
| 修法及條文對照表 | [amendment.md](prompts/amendment.md) |
| 找現有條文的漏洞或違憲疑義 | [law-review.md](prompts/law-review.md) |
| 機關停擺、互不承認、選舉爭議拖到交接期 | [crisis-drill.md](prompts/crisis-drill.md) |
| 經手同學的投訴、申訴，算申訴期限、寫通知；評估要不要提告 | [rights-case.md](prompts/rights-case.md) |
| 函、公告、開會通知、簽、令、會議紀錄 | [official-document.md](prompts/official-document.md) |
| 評議決定書、學生法院裁判書 | [judgment.md](prompts/judgment.md) |

### 二、使用支援技能的 AI 工具

技能採 [Agent Skills](https://agentskills.io/specification) 開放格式。

```bash
git clone https://github.com/chichunglau/student-union-lawkit-tw
cd student-union-lawkit-tw
python -m lawkit install claude  --dest 你的專案資料夾   # .claude/skills
python -m lawkit install codex   --dest 你的專案資料夾   # .agents/skills，Cursor、Gemini CLI 亦讀取此處
python -m lawkit install copilot --dest 你的專案資料夾   # .github/skills
```

不使用 Git 者，可至 [Releases](https://github.com/chichunglau/student-union-lawkit-tw/releases) 下載各技能的壓縮檔，再上傳至支援技能的平台。

也可以直接在本專案資料夾開啟 AI 工具，它會讀取 `AGENTS.md` 並找到對應技能。各平台細節見 [docs/platforms.md](docs/platforms.md)。

### 三、使用命令列

需要 Python 3.9 以上。

```bash
# 建立貴校的整套草案（university、college、highschool）
python -m lawkit new all --school 國立範例大學 --level university --fee 300 --out 法規

# 選擇其他體制，例如兩權制加臨時評議；多校區須指定校區名稱
python -m lawkit new all --school 國立範例大學 --system two-branch --out 法規
python -m lawkit new all --school 國立範例大學 --system federal --campus 甲校區 乙校區 --out 法規

# 日間部、進修部、研究所各設分會，由總會對外代表；沒有列到的學制歸第一個分會
python -m lawkit new all --school 國立範例大學 --system federal --division 日間部 進修部 研究所 --out 法規

# 檢核，並檢查各法規互相引用是否正確
python -m lawkit lint 法規 --corpus

# 防違憲攔截報告，附修改方案及人工核對表；有攔截事項時結束碼為 2
python -m lawkit gate 法規
python -m lawkit gate 法規 -o 核對表.md

# 產生修正條文對照表（Word 需先 pip install python-docx）
python -m lawkit compare 現行.md 修正.md -o 對照表.docx

# 計算期限：自十月十八日之翌日起十日內，末日是哪一天
python -m lawkit deadline 116-10-18 10

# 查公文或裁判用語：產生官方網站的查詢連結；加 --open 直接開啟瀏覽器
python -m lawkit term 失所附麗 備查
python -m lawkit term 備查 --for 公文 --open

# 憲政危機推演：找斷點、排時間表；會長拒絕配合、可參與評議者只剩三人
python -m lawkit crisis check
python -m lawkit crisis run 1 --start 116-05-18 --seats 21 --judges 3 --stance 會長=拒絕

# 情境 16 分三段；第二段從議會通過增權法案那一天起算
python -m lawkit crisis run 16 --part 2 --start 116-10-13 --members 8000

# 推演貴會自己的法規：先輸出空白對照表，填好後指定
python -m lawkit crisis table --blank -o 對照表.md
python -m lawkit crisis check --table 對照表.md

# 輸出公布版面；有攔截事項時拒絕輸出
python -m lawkit export 法規/07-finance-act.md --charter 法規/01-charter.md -o 財務法.docx

# 建立、檢核及輸出公文或裁判書
python -m lawkit new letter --school 國立範例大學
python -m lawkit doc 文書/letter-to-school.md --laws 法規
python -m lawkit export 文書/letter-to-school.md -o 函.docx

# 產生 API 請求內容（openai 格式亦適用多數相容服務）
python -m lawkit prompt charter --format openai --model 模型代號 --request "起草章程"
```

## 改寫前後

> **改寫前**　借用期間原則上以一週為限，情節特殊者得酌予延長。

檢核程式指出：「原則上」沒有拘束力；「酌予」沒有裁量主體及上限。

> **改寫後**　借用期間自領取之日起七日以內。
> 下一順序無人申請者，借用人得於歸還日前一日以書面申請延長一次，延長期間為七日以內。

完整範例見 [examples](examples/README.md)。

## 防違憲攔截

條文分兩道關卡檢查：國家憲法所保障的基本權利，以及貴會組織章程。

| 攔截的寫法 | 為什麼 | 可以改成 |
|---|---|---|
| 海報內容應先經核准 | 言論事前審查 | 只規定張貼時間、地點及方式 |
| 違規者應公開道歉 | 強制表態 | 公告評議決定書主文 |
| 公告未繳會費名單 | 資訊隱私 | 個別通知本人 |
| 本決定為最終決定，不得異議 | 剝奪救濟 | 定救濟期限，並載明不影響其他救濟 |
| 違反者永久不得申請 | 違反比例原則 | 定明期間及恢復條件 |
| 曾受處分者，不得參選 | 變相終身 | 停止資格一年，期滿當然恢復 |
| 一人違規，全社停權 | 連坐 | 限於行為人 |
| 會長任期二年（章程定一年） | 牴觸章程 | 引用章程，或先修正章程 |
| 議會得以決議命會長三日內執行 | 代替其他機關決定 | 決議屬建議，對方十四日內回復理由 |
| 監督權不得以任何方式限縮 | 不讓任何人調整職權 | 列舉核心職權，方式及門檻可以修章 |

每一攔截事項都附二種以上修改方案，寫明條文、適用情形及代價，並依原文用字指出建議先考慮哪一種。例如「罷免案通過者，不得再為候選人」，會建議改為「自解除職務之翌日起一年內，不得登記為同一職務之候選人」。**方案須由人選擇並逐項核對，程式不會修改你的檔案。** 全部方案見 [docs/remedies.md](docs/remedies.md)。

`export` 及 `compare` 遇到攔截事項會拒絕輸出。僅供內部討論時，可加 `--draft`，標題會註明「未通過合憲性檢核」。一般的豁免註記對攔截事項無效；少數事項得以書面釋明目的、必要性、替代手段及救濟，降為警告。

**這項機制只能提示疑義，不能認定違憲或合憲。** 國家法令是否違憲由憲法法庭判斷；法規有無牴觸章程由貴會評議機關決定。程式比對的是文字樣式，換一種說法就可能漏抓，仍須人工審查。完整清單、憲法依據及五步審查見 [防違憲關卡](shared/constitutional-gate.md)，實際報告見 [範例](examples/gate-before.md)。

## 憲政危機推演

條文平常看不出問題，要等有人不做、不能做或不承認時才會斷。推演先假設最壞的情形，再把每一步排成日期：

| 情境 | 問的是什麼 |
|---|---|
| 1 選舉爭議拖進交接期 | 爭議沒有結論，交接會不會跟著停 |
| 2 兩個人都說自己是會長 | 學校及銀行該聽誰的 |
| 3 爭議進行中修改規則 | 新規則能不能用在這一案 |
| 4 會長不公布 | 接手的人也不做時，還有誰 |
| 5 解職後不走 | 何時失去職權，何時交出印鑑 |
| 6 選舉委員會組不成 | 趕不趕得上選舉公告最遲日 |
| 7 會長、副會長及議長都出缺 | 誰能簽名，能簽到哪裡 |
| 8 拒不執行評議決定 | 最後一步是不是還要靠不執行的那個機關 |
| 9 議長擋下審理自己案件的人 | 當事人能不能主持，人選被一再否決怎麼辦 |
| 10 不是議員的人當上議長 | 多數人承認，能不能補足資格 |
| 11 一再選不出會長 | 議長能代行多久、做到哪裡 |
| 12 議會只剩一兩個人 | 一個人能不能通過全年預算 |
| 13 會長不送預算案 | 有期限卻沒有後果，算不算規定 |
| 14 校方宣告選舉無效 | 前任能不能因此不交接 |
| 15 有人宣告學生會解散 | 誰有權這樣做，已經欠的錢誰付 |
| 16 議會獨大 | 用慣例停審、用法律增權、不讓別人減權，各要在哪一天以前處理 |

排成日期才看得到的問題：撰寫範本時，原先打算把人事同意期限一律定為三十日，單看合理；推演情境 6 才發現，補足選舉委員會比選舉公告最遲日晚七日，因此選舉委員出缺後的同意期限改為七日。推演情境 12 時又發現，議員只剩二人的議會，一個人就能開會並通過預算，因此加上五人的下限。情境 16 則發現，增加議會職權的法律公布後第三日就生效，評議決定卻可能再晚五十日才出來，因此改為第十四日生效，並規定七日內決定要不要先停止效力；新的檢核規則也抓到範本自己有一條寫著「學生議會得議決命會長撤回」，一併改掉。

程式只依條文計算日期及找出缺口，**不判斷誰對誰錯，也不預測結果**。做法、時間表及處置見 [憲政危機推演](shared/crisis-drills.md)；填好的對照表及體檢報告見 [範例](examples/crisis-report.md)。

## 先選體制

| 體制 | 誰來運作 | 主要的利 | 主要的弊 | 整套範本 |
|---|---|---|---|---|
| A 三權總統制（預設） | 直選會長、學生議會、評議委員會 | 權責最清楚，爭議有中立機關 | 需要的人最多 | [templates](templates) |
| B 兩權制加臨時評議 | 直選會長、學生議會；有案件才抽籤組成評議小組 | 人力需求低 | 日常只有議會制衡，個案見解可能不一致 | [two-branch](systems/two-branch) |
| C 議會內閣制 | 直選會長對外代表；議會選出執行長領導行政 | 行政與議會較不易僵持 | 監督容易流於形式 | [cabinet](systems/cabinet) |
| D 混合制 | 同 A，部會首長須經議會同意 | 個別部會也能究責 | 人事同意可能成為籌碼 | [hybrid](systems/hybrid) |
| E 理監事制 | 理事會、會員代表大會、監事會 | 不由一人獨斷，代表較易產生 | 合議較慢，責任分散 | [assembly](systems/assembly) |
| F 多校區聯邦制 | 總會加各校區分會 | 小校區不被淹沒 | 職位最多，全校決議較慢 | [federal](systems/federal) |
| F-2 多學制聯邦制 | 總會加日間部、進修部、研究所等學制分會 | 各學制自主，對外仍只有一個學生會 | 同上，另須處理學制歸屬及轉換 | [federal-division](systems/federal-division) |
| G 半總統制 | 直選會長掌管財務處等直屬機關；會長提名、議會同意的執行長領導內閣；選舉委員會獨立 | 管帳與花錢分開；可只換執行長 | 權限容易重疊，職位多 | [semi-presidential](systems/semi-presidential) |

全國採用情形、各校實例、所需人數及法規界限，見[體制選項說明](shared/governance-models.md)。只用聊天視窗者，選定後將該資料夾的 `01-charter.md` 連同 [`prompts/charter.md`](prompts/charter.md) 一起提供給 AI。

## 範本法規

| 範本 | 條數 | 處理的典型僵局 |
|---|---|---|
| [組織章程](templates/01-charter.md) | 42 | 正副會長均出缺、會長不公布、評議委員不足額、任命的人不是會員 |
| [法規標準法](templates/02-legislation-standards.md) | 30 | 生效日、特別法優先、文字歧義如何解釋 |
| [行政中心組織法](templates/03-organization-act.md) | 20 | 職掌重疊、卸任不移交、帳號由個人持有 |
| [學生議會議事程序法](templates/04-council-procedure-act.md) | 30 | 流會、中途離席、委員會不審案 |
| [選舉罷免法](templates/05-election-recall-act.md) | 42 | 同額競選、得票數相同、系統中斷、檢舉由誰受理、選舉爭議 |
| [評議程序法](templates/06-adjudication-procedure-act.md) | 27 | 迴避後人數不足、機關不執行決定、案件沒有結論就停止 |
| [財務法](templates/07-finance-act.md) | 33 | 預算未通過、會長核准自己的請款、個人帳戶 |
| [重大災害期間應變特別條例](templates/08-special-act.md) | 12 | 何時啟動、何時結束、不能碰的底線 |
| [活動經費補助辦法](templates/09-regulation-order.md) | 14 | 主觀評分、逾期核銷 |
| [學生議會組織法](templates/10-council-organization-act.md) | 14 | 秘書處無人負責、調查權沒有界限 |
| [學生代表產生法](templates/11-student-representative-act.md) | 16 | 代表由誰選、能否自行判斷、缺席 |
| [資訊公開及個人資料保護法](templates/12-information-privacy-act.md) | 20 | 拒絕公開的理由、個資留存多久、外洩通知 |
| [職務移交通則](templates/13-handover-act.md) | 17 | 找不到接收人、帳號綁在個人手機、逾期不移交、卸任前提早關閉服務 |
| [行政中心處務規程](templates/14-office-rules.md) | 14 | 公文沒人回、誰有權核決、刪除批評留言 |
| [器材借用辦法](templates/15-equipment-loan-order.md) | 12 | 毀損賠償、逾期歸還 |
| [對外事務及重大事件處理法](templates/16-external-affairs-act.md) | 25 | 誰能代表發言、聲明寫錯、贊助、危機說明、誰決定提告、律師費誰出 |
| [違規行為處理法](templates/17-violation-act.md) | 20 | 停權多久、何時恢復、選前能否停權、民選人員如何處理 |
| [學生權益案件處理通則](templates/18-rights-case-act.md) | 24 | 申訴期限錯過、投訴對象就是會長、匿名信、案情外流、換屆沒人接 |

上表為 A 三權總統制；其他體制的條數相同，F 另有總章程三十二條。

範本中的門檻、金額及日數是可運作的預設值，不是標準答案。章程的選項及後果見 [決策點說明](skills/tw-sa-charter/references/charter-decisions.md)；門檻、不信任、覆議、罷免、選務隸屬、監督與擴權等爭議設計見 [爭議條款推演](shared/contested-clauses.md)；已經發生的事件怎麼處理，見 [治理問題推演](shared/governance-scenarios.md)；機關停擺或互不承認，見 [憲政危機推演](shared/crisis-drills.md)；同學來投訴或申訴，見 [學權案件經手指引](shared/rights-case-guide.md)；要不要提告，見 [提告評估指引](shared/litigation-guide.md)；還需要哪些法規見 [法規體系表](skills/tw-sa-law-planner/references/regulation-map.md)。

## 檢核規則

| 類別 | 檢查什麼 |
|---|---|
| A 明確性 | 不確定用語、門檻分母、期限起算點、「等」字、概括條款、缺少主體、漏寫「應」、任期起迄 |
| R 引用 | 引用的條、項、款是否存在，包含跨法規引用 |
| C 合憲性 | 平等、言論、集會結社、隱私、人身、財產、救濟、選舉、比例原則、正當程序、權力分立、議會擴權、自行認定慣例、限制他人調整職權、因批評而提告、以會費支付個人訴訟、以追究責任限制評論、牴觸章程 |
| L 合法性 | 罰鍰、會費與註冊連結、學籍成績、自行調查性別事件、空白授權、裁判者由當事人擔任或指派、付款受阻、凍結預算、訴訟由一人決定、以本會名義提出刑事告訴、資格由一人認可 |
| W 用字 | 法律統一用字表及用語表、口語、中國大陸用語、阿拉伯數字 |
| F 體例 | 條次、款次、標點、分款 |
| S 結構 | 該類型法規通常應有而缺少的事項 |
| D、J 文書 | 公文及裁判書之必要欄位、主旨、稱謂、救濟教示、主文與理由、冒用機關名義、提告用語 |

全部規則見 [docs/rules.md](docs/rules.md)。確需保留彈性的用語，可加註理由後豁免：

```markdown
<!-- lawlint: allow A101 理由：第三條已定義重大災害期間 -->
```

## 在貴會的法規專案自動檢核

```yaml
# .github/workflows/law.yml
on: [push, pull_request]
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: chichunglau/student-union-lawkit-tw@main
        with:
          path: 法規
```

## 使用前須知

- 本專案不是法律意見。程式只能找出文字層面的問題，無法判斷政策是否妥當。
- 公文及裁判書技能只協助撰寫學生自治組織自己的文書，不得用於冒用學校、政府機關或國家法院名義。評議結果應由評議委員決定，不由 AI 決定。
- 各校組織規程對學生會的規定不同。提案前，務必確認貴校採核定或備查，以及應送哪個單位。
- 國家法令引用查核至中華民國一百十五年十二月二十三日，來源見 [法源與自治界限](shared/legal-boundaries.md)。
- 技能格式依各平台公開文件製作；不同模型的起草品質會有差異。請以檢核程式及人工審查把關。
- 把條文貼給 AI 之前，先移除姓名、學號等個人資料。

## 參與

歡迎回報貴校遇過的條文爭議，這是新增檢核規則最好的來源。見 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 授權

程式、技能及文件採 [MIT](LICENSE)。範本條文採 [CC0](LICENSE-TEMPLATES.md)，各校可直接採用，不需標示來源。
