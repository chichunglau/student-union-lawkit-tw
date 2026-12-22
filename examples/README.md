# 範例：同一部辦法，改寫前後

| 檔案 | 內容 |
|---|---|
| [before.md](before.md) | 常見寫法：每一條單看都像沒問題 |
| [after.md](after.md) | 依本工具包改寫 |
| [lint-before.txt](lint-before.txt) | 對改寫前條文的檢核結果 |
| [gate-before.md](gate-before.md) | 對改寫前條文的防違憲攔截報告 |
| [comparison.md](comparison.md) | 由程式產生的條文對照表 |

重新產生：

```
python -m lawkit lint examples/before.md
python -m lawkit gate examples/before.md
python -m lawkit compare examples/before.md examples/after.md
```

兩份條文均為虛構，與任何學校無關。
