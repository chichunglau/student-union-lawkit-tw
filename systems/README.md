# 體制選項

選擇方式、利弊及法規界限，見[體制選項說明](../shared/governance-models.md)。A 三權總統制為預設，範本在 [`templates/`](../templates)。

| 體制 | 整套範本（直接取用） | 替換條文（比較差異或改制時使用） |
|---|---|---|
| B 兩權制加臨時評議 | [two-branch/](two-branch) | [two-branch.md](two-branch.md) |
| C 議會內閣制 | [cabinet/](cabinet) | [cabinet.md](cabinet.md) |
| D 混合制 | [hybrid/](hybrid) | [hybrid.md](hybrid.md) |
| E 理監事制 | [assembly/](assembly) | [assembly.md](assembly.md) |
| F 多校區聯邦制 | [federal/](federal)：總章程一部，每一校區分會各十八部 | [federal.md](federal.md)、[federal-union.md](federal-union.md) |
| F-2 多學制聯邦制 | [federal-division/](federal-division)：總章程一部，每一學制分會各十八部 | [federal-division.md](federal-division.md)，疊在 F 之上 |
| G 半總統制 | [semi-presidential/](semi-presidential) | [semi-presidential.md](semi-presidential.md) |

各資料夾由程式依 `templates/` 及替換條文產生，請勿直接編輯。`{{ }}` 為待填欄位，也可以由程式填妥：

```bash
python -m lawkit new all --school 國立範例大學 --system two-branch --out 法規
python -m lawkit new all --school 國立範例大學 --system federal --campus 甲校區 乙校區 --out 法規
python -m lawkit new all --school 國立範例大學 --system federal --division 日間部 進修部 研究所 --out 法規
```

各體制之同一部法規條數及條次相同，其他法規之引用因此維持有效。不同體制之條文不得混用。
