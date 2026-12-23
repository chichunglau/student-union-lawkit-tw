# 範例：同一部辦法，改寫前後

| 檔案 | 內容 |
|---|---|
| [before.md](before.md) | 常見寫法：每一條單看都像沒問題 |
| [after.md](after.md) | 依本工具包改寫 |
| [lint-before.txt](lint-before.txt) | 對改寫前條文的檢核結果 |
| [gate-before.md](gate-before.md) | 對改寫前條文的防違憲攔截報告 |
| [comparison.md](comparison.md) | 由程式產生的條文對照表 |
| [crisis-table.md](crisis-table.md) | 憲政危機推演：填好的機關與期限對照表，內容為虛構之舊制規定 |
| [crisis-report.md](crisis-report.md) | 對上表的斷點體檢報告，附修改方案及人工核對表 |

重新產生：

```
python -m lawkit lint examples/before.md
python -m lawkit gate examples/before.md
python -m lawkit compare examples/before.md examples/after.md
python -m lawkit crisis check --table examples/crisis-table.md
python -m lawkit crisis run 1 --table examples/crisis-table.md --judges 3
```

條文及對照表均為虛構，與任何學校無關。
