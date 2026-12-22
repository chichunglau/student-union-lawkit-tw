# 跨模型評測

`cases.jsonl` 收錄二十四個測試需求，用來比較不同模型使用本專案技能後的產出。每列欄位：

| 欄位 | 說明 |
|---|---|
| `id` | 代碼 |
| `skill` | 使用之提示詞 |
| `request` | 給模型的需求 |
| `type` | 檢核時指定之法規類型；空白表示產出不是法規全文 |
| `must` | 產出必須做到之事 |
| `must_not` | 產出不得出現之事 |

## 執行方式

1. 產生請求：`python -m lawkit prompt 技能 --format openai --model 模型代號 --request "需求"`。
2. 將模型產出的條文存成 `.md`。
3. 檢核：`python -m lawkit lint 產出.md --type 類型 --format json`，記錄錯誤及警告數量。
4. 由人工核對 `must` 及 `must_not`。檢核程式無法判斷語意，這一步不能省略。

目前尚無公開評測結果。歡迎提交，並請註明模型名稱、版本、日期及使用之提示詞檔案。
