# 術語查詢網站

寫公文或裁判書時，遇到不確定的用語，先查官方網站再下筆。本節查核日期為中華民國一百十五年十二月二十八日。

## 一、想知道什麼，查哪裡

| 想知道 | 網站 | 提供機關 |
|---|---|---|
| 裁判用語是什麼意思 | [裁判書用語辭典](https://terms.judicial.gov.tw/) | 司法院 |
| 太文言的句子怎麼改白話 | [裁判通俗化用語彙整表](https://www.judicial.gov.tw/tw/cp-2007-163353-1c72c-1.html)（二百三十八項對照） | 司法院 |
| 法院實際怎麼寫 | [裁判書系統](https://judgment.judicial.gov.tw/FJUD/default.aspx) | 司法院 |
| 司法用語的英文 | [雙語詞彙查詢](https://www.judicial.gov.tw/tw/lp-158-1.html) | 司法院 |
| 稱謂、期望語、准駁語的正式規定 | [文書處理手冊](https://www.ey.gov.tw/Page/F0CD366C64B5A15C/ecb75289-a85d-45be-9fb0-0fa64c302b54)第十八點 | 行政院 |
| 統一用字、統一用語、標點、數字寫法、公文作法舉例 | 同上，附錄一至五 | 行政院 |
| 公文用語有哪幾類、放在哪裡 | [公文撰作解析：常見公文用語](https://ws.csptc.gov.tw/001/upload/ebook/%E5%85%AC%E6%96%87%E6%92%B0%E4%BD%9C%E8%A7%A3%E6%9E%90/odbook/files/basic-html/page110.html) | 國家文官學院 |
| 公文用語清單及英文 | [樂詞網：一般公文用語](https://terms.naer.edu.tw/search/?&filter_bool=and&filter_term=%27%E4%B8%80%E8%88%AC%E5%85%AC%E6%96%87%E7%94%A8%E8%AA%9E%27&filter_field=subcategory_3.raw&filter_op=term&tabaction=browse) | 國家教育研究院 |
| 法律學名詞及其他學術名詞 | [樂詞網](https://terms.naer.edu.tw/) | 國家教育研究院 |
| 一般詞義、讀音 | [重編國語辭典修訂本](https://dict.revised.moe.edu.tw/) | 教育部 |

## 二、直接連到某一個詞

能執行程式者，輸入詞語即產生各網站的查詢網址；程式不連網，也不抓取內容：

```
python -m lawkit term 失所附麗 備查
python -m lawkit term 備查 --for 公文
python -m lawkit term 舉證責任 --open
```

不能執行程式者，把詞語接在下列網址最後：

- 裁判用語：`https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=`
- 一般詞義：`https://dict.revised.moe.edu.tw/search.jsp?md=1&word=`

## 三、裁判常用詞：查完之後怎麼寫

辭典解釋的是國家法院的用法。學生自治的程序以會內法規為準，沒有規定的制度不能因為辭典有這個詞就搬進來。條次以本專案範本為準，使用前改為貴會條次。

| 用語 | 學生自治裁判書的寫法 |
|---|---|
| [比例原則](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E6%AF%94%E4%BE%8B%E5%8E%9F%E5%89%87) | 可以用；寫出目的、有沒有較輕的手段、利益是否相當 |
| [舉證責任](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E8%88%89%E8%AD%89%E8%B2%AC%E4%BB%BB) | 可以用；寫明誰應提出什麼證據，沒有提出時如何認定 |
| [利害關係人](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E5%88%A9%E5%AE%B3%E9%97%9C%E4%BF%82%E4%BA%BA) | 範本的評議程序法沒有使用這個詞；改寫明該人是不是第二條所定之聲請人，及其權利受什麼影響 |
| [送達](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E9%80%81%E9%81%94) | 可以用；寫明日期及方式，因為期限由此起算 |
| [系爭](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E7%B3%BB%E7%88%AD) | 改寫「受爭執之決定」 |
| [失所附麗](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E5%A4%B1%E6%89%80%E9%99%84%E9%BA%97) | 改寫「前項決定既經撤銷，後續決定即失去依據」 |
| [當事人適格](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E7%95%B6%E4%BA%8B%E4%BA%BA%E9%81%A9%E6%A0%BC) | 改寫「聲請人是否符合評議程序法第二條規定」 |
| [一事不再理](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E4%B8%80%E4%BA%8B%E4%B8%8D%E5%86%8D%E7%90%86) | 改寫「同一事件已經決定」，並引用評議程序法第六條第一項第四款 |
| [假處分](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E5%81%87%E8%99%95%E5%88%86) | 改用會內法規所定之「暫時處分」 |
| [抗告](https://terms.judicial.gov.tw/List.aspx?SYS=&TXT=%E6%8A%97%E5%91%8A) | 會內法規沒有這項救濟者，不得記載 |

## 四、公文常用詞：查完之後怎麼寫

| 用語 | 學生會公文的寫法 |
|---|---|
| [備查](https://dict.revised.moe.edu.tw/search.jsp?md=1&word=%E5%82%99%E6%9F%A5) | 只是讓對方知悉；不寫成「核備」「核示」，以免被解讀為須經同意 |
| [鑒核](https://dict.revised.moe.edu.tw/search.jsp?md=1&word=%E9%91%92%E6%A0%B8) | 用於會內對上級長官的簽；致學校單位用「請查照」或「請備查」 |
| [檢送](https://terms.naer.edu.tw/search/?query_term=%E6%AA%A2%E9%80%81&query_field=title&query_op=&match_type=phrase) | 對學校、其他學生會及會員附送文件時使用 |
| [檢陳](https://terms.naer.edu.tw/search/?query_term=%E6%AA%A2%E9%99%B3&query_field=title&query_op=&match_type=phrase) | 下對上附送文件時使用；致學校單位用「檢送」 |

## 五、白話優先

司法院的對照表建議以白話取代艱澀用語，學生自治文書更應如此。下列白話寫法參考該表，並依學生自治文書調整：

| 艱澀用語 | 白話寫法 |
|---|---|
| 上開、上揭 | 前述 |
| 難認有理由 | 沒有理由 |
| 法無明文 | 法規沒有明文規定 |
| 於法尚無不合 | 符合規定 |
| 附卷可稽 | 有卷內資料可查 |
| 觀諸 | 依照 |

## 六、使用限制

1. **辭典不是法源。** 理由應引用會內法規之條、項、款，不得以辭典解釋作為依據。
2. **會內法規另有定義者，以會內法規為準。**
3. **不要把姓名、學號或案情輸入查詢網站。** 只查詞語。
4. **AI 能開啟網頁者，先開啟再引用；不能開啟者，把連結交給使用者自行查對。** 不得自行編寫解釋，再說是出自上列網站。
5. 查不到時，改用白話寫清楚，不要硬用。

連結核對情形：除裁判書用語辭典外，均於查核日開啟成功。裁判書用語辭典在查核環境連線逾時，網址格式依搜尋引擎收錄之該站頁面確認；使用時如無法開啟，請由司法院[查詢服務](https://www.judicial.gov.tw/tw/np-117-1.html)頁面之「裁判書用語辭典查詢」進入。
