# 參與指南

## 最需要的協助

1. **真實爭議**：貴校曾因條文不清楚而發生的爭議。以議題表單「回報灰色地帶」提供，請先移除個人資料。
2. **各校差異**：學校對學生會法規採核定或備查的實際規定。
3. **法令更新**：附全國法規資料庫、司法院或主管機關網址。
4. **誤判**：檢核程式抓錯或漏抓的條文，尤其是防違憲攔截。

## 專案結構

| 路徑 | 性質 |
|---|---|
| `lawkit/` | 程式。`lawlint.py`、`lawcompare.py`、`doclint.py`、`deadline.py`、`crisis.py`（憲政危機推演）與 `remedy.py`（修改方案）放在一起即可單獨執行，只用標準函式庫 |
| `shared/` | 各技能共用之準則，唯一來源 |
| `templates/` | 範本法規，唯一來源 |
| `documents/` | 公文及裁判書範本，唯一來源；案情均為虛構 |
| `skills/*/SKILL.md` | 各技能之工作指示 |
| `skills/*/references/` | 共用準則之副本，及該技能專屬指引 |
| `prompts/compact.md`、`mini.md` | 手寫之精簡版 |
| `prompts/` 其餘檔案、`docs/rules.md`、`docs/remedies.md` | 由程式產生 |

修改 `shared/`、`templates/`、`documents/` 或 `lawkit/` 後，執行 `python tools/build.py` 更新副本。

## 送出前

```bash
pip install -e ".[dev]"
python tools/build.py
python -m pytest -q
python -m lawkit lint templates --corpus --fail-on warning
```

## 版本

本專案只維護 0.1.0。變更併入 `CHANGELOG.md` 之 0.1.0 段落，不新增版號。維護者於 GitHub 的 Actions 頁面執行「更新 0.1.0 發布內容」，即可更新下載檔。

## 內容原則

- 條文用語以法律統一用字表及法律統一用語表為準。
- 引用國家法令須附官方來源及查核日期。無法查證者不收錄。
- 範本不預設特定學校的制度；有選擇空間者，寫入決策點並說明各選項後果。
- 對政策問題保持中立。工具負責讓條文清楚，不替學生會決定立場。

## 修改推演

`lawkit/crisis.py` 之對照表逐列記載條次、日數及接手人。修改範本條文時一併更新；測試會到各體制的條文中核對日數是否相符。新增情境時，於 `shared/crisis-drills.md` 補上時間表，日期以 `<!--起始日+日數-->` 標記，由測試重算。真實事件不得寫出學校、姓名、年份或對話內容；只有單方說法者，須在情境開頭註明。條文屬平常用不到的底線者，另於 `_RULES` 增列一項。

## 新增檢核規則

1. 在 `lawlint.py` 的 `RULES` 登錄代碼、等級、名稱及理由。
2. 在 `tests/test_lawkit.py` 的 `CASES` 加入會觸發及不會觸發的條文各一。
3. 攔截規則另須附官方依據，並在 `shared/constitutional-gate.md` 補上合憲寫法；於 `LEGIT` 加入容易誤判的正當條文；並於 `lawkit/remedy.py` 列出二種以上修改方案，方案本身須通過檢核。
4. 十七部範本及 `systems/` 各體制不得因此產生新的錯誤或警告；有的話，先判斷是範本的問題還是規則的誤判。
