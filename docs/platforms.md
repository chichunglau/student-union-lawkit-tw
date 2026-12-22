# 各 AI 平台使用方式

平台功能變動快速。下列路徑查核至中華民國一百十五年十二月二十二日，以各平台文件為準。

## 支援技能資料夾的工具

| 工具 | 專案資料夾 | 安裝指令 | 說明文件 |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `python -m lawkit install claude` | [文件](https://code.claude.com/docs/en/skills) |
| OpenAI Codex | `.agents/skills/` | `python -m lawkit install codex` | [文件](https://developers.openai.com/codex/skills) |
| Cursor | `.agents/skills/` | `python -m lawkit install cursor` | [文件](https://cursor.com/docs/skills) |
| Gemini CLI | `.agents/skills/` | `python -m lawkit install gemini` | [文件](https://geminicli.com/docs/cli/tutorials/skills-getting-started/) |
| GitHub Copilot | `.github/skills/` | `python -m lawkit install copilot` | [文件](https://code.visualstudio.com/docs/agent-customization/agent-skills) |
| 其他支援 Agent Skills 者 | 多為 `.agents/skills/` | `python -m lawkit install generic` | [規格](https://agentskills.io/specification) |

加上 `--dest ~` 安裝至個人目錄，所有專案皆可使用。加上 `--only tw-sa-charter tw-sa-law-review` 只安裝指定技能。

可上傳技能壓縮檔的網頁版平台：自 [Releases](https://github.com/chichunglau/student-union-lawkit-tw/releases) 下載所需技能的 zip 檔後上傳，不必解壓縮。也可以執行 `python tools/build.py --zip` 自行產生。

## 讀取專案指示檔的工具

本專案提供 `AGENTS.md`；`CLAUDE.md`、`GEMINI.md` 及 `.github/copilot-instructions.md` 均指向它。

## 聊天視窗及自訂助理

| 情境 | 檔案 | 說明 |
|---|---|---|
| 自訂助理之指示欄位 | `prompts/compact.md` | 約二千五百字，適合有字數上限的欄位 |
| 助理之知識檔或附件 | `prompts/charter.md` 等完整版 | 含範本及準則全文 |
| 內容長度較大的模型 | 直接貼上完整版 | 程序法一檔最長，約三萬一千字 |
| 小型或本機模型 | `prompts/mini.md` | 十二條規則 |

建議組合：指示欄位放精簡版，知識檔上傳需要的完整版。

## API

`prompt` 指令只產生請求內容，不會連線，也不需要金鑰。

```bash
python -m lawkit prompt charter --format openai    --model 模型代號 --request "起草章程" > body.json
python -m lawkit prompt charter --format anthropic --model 模型代號 --request "起草章程" > body.json
python -m lawkit prompt charter --format gemini    --request "起草章程" > body.json
```

`openai` 格式為 Chat Completions 之 `messages` 結構，多數相容服務及自架推論伺服器均可使用。

## 本機模型

```bash
python -m lawkit prompt compact --format ollama --model 模型名稱 > Modelfile
ollama create xuesheng-fagui -f Modelfile
```

模型選擇：起草章程或整部程序法，需要能穩定處理三萬字以上內容的模型。較小的模型適合單條改寫及初步審查，產出後一律以 `lawkit lint` 檢核。

## 沒有程式執行環境時

技能會要求模型改用「人工檢核表」，並告知使用者條文未經程式檢核。使用者可以將產出存成 `.md`，自行執行檢核。
