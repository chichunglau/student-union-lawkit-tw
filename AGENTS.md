# 給 AI 代理的指示

本專案協助臺灣的學生自治組織撰寫、修正及審查法規。回覆及條文使用臺灣正體字及臺灣法規用語。

## 使用者要求撰寫或審查法規時

依需求讀取對應技能的 `SKILL.md`，再依其指示讀取同資料夾之 `references/` 及 `assets/`。

| 需求 | 技能 |
|---|---|
| 不確定要寫哪一種、規劃整套法規 | `skills/tw-sa-law-planner` |
| 學生會章程 | `skills/tw-sa-charter` |
| 法規標準法 | `skills/tw-sa-legislation-standards` |
| 組織法 | `skills/tw-sa-organization-act` |
| 議事、選舉罷免、評議程序 | `skills/tw-sa-procedure-act` |
| 會費、預算、決算、核銷 | `skills/tw-sa-finance-act` |
| 特別法、特別條例 | `skills/tw-sa-special-act` |
| 辦法、細則、規則、標準 | `skills/tw-sa-subordinate-regulation` |
| 修正案、條文對照表、廢止 | `skills/tw-sa-amendment` |
| 審查、找漏洞、解釋爭議條文 | `skills/tw-sa-law-review` |

起草後執行 `python -m lawkit lint <檔案或資料夾> --corpus --level info`，處理全部錯誤；警告應修正或說明保留理由。

不得虛構法條、解釋、判決、學校規定、文號或日期。

## 修改本專案時

- `shared/`、`templates/`、`lawkit/` 是唯一來源。`skills/*/references/` 之共用檔、`skills/*/assets/`、`skills/*/scripts/`、`prompts/`（`compact.md` 與 `mini.md` 除外）及 `docs/rules.md` 由程式產生，不直接編輯。
- 修改後依序執行：

```
python tools/build.py
python -m pytest -q
python -m lawkit lint templates --corpus --fail-on warning
```

- `lawkit/lawlint.py` 與 `lawkit/lawcompare.py` 會被複製到技能資料夾單獨執行，只能使用標準函式庫（輸出 .docx 除外）。
- 新增檢核規則時，同時新增會觸發及不會觸發的測試各一個。
