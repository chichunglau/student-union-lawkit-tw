---
name: tw-sa-official-document
description: "撰寫臺灣學生會、學生議會、選舉委員會及評議委員會的公文：函、公告、開會通知單、簽、令、會議紀錄，並檢查主旨、期望語、稱謂、准駁理由及救濟教示。使用者說「幫我寫公文」「發函給學務處」「寫公告」「開會通知」「簽呈」「公布令」「會議紀錄」「催告函」「陳述意見通知」「請學校代收會費的函」時使用。不用於以學校或政府機關名義行文。"
license: MIT
compatibility: "純文字即可使用；檢核程式需 Python 3.9 以上"
metadata:
  version: "0.1.0"
  locale: zh-Hant-TW
---

# 學生自治公文

好的公文，受文者讀完主旨就知道要做什麼、什麼時候以前做完。

## 不變的規則

1. 只能以學生自治組織自己的名義行文。不仿製學校或政府機關的信頭、印信、校徽或簽名。
2. 不編造發文字號、會議日期、表決結果、姓名或金額；沒有就留空格並列入待填清單。
3. 主旨不分項，寫出請求及期望語；期望語不在說明或辦法重複。
4. 不利於受文者的決定，寫明結論、法規條次、事實及救濟方法。
5. 內容不得有違憲或逾越自治權限之處，依 `references/constitutional-gate.md` 檢查。

## 先確認

1. 誰發給誰；發文者是會長、議會、選舉委員會或評議委員會。
2. 要受文者做什麼；期限。
3. 依據：法規條次、會議決議或來文文號。
4. 附件。
5. 學校有無指定格式；受文者的稱謂慣例。

一次問完。使用者已說明者不再問。

## 步驟

1. 依 `references/document-writing.md` 第一節選擇文別。
2. 開啟 `assets/` 對應範本：

   | 文別 | 範本 |
   |---|---|
   | 函（致學校） | `assets/letter-to-school.md` |
   | 函（不利決定） | `assets/letter-decision.md` |
   | 函（參加程序並保留異議） | `assets/letter-objection.md` |
   | 函（請求更正不實內容） | `assets/letter-correction.md` |
   | 公告 | `assets/notice.md` |
   | 公告（案件未作成決定而終結） | `assets/notice-closure.md` |
   | 開會通知單 | `assets/meeting.md` |
   | 簽 | `assets/memo.md` |
   | 簽（提告評估表） | `assets/litigation-assessment.md`；填寫前先讀 `references/litigation-guide.md` |
   | 令 | `assets/decree.md` |
   | 會議紀錄 | `assets/minutes.md` |

3. 先寫主旨。寫不進一百二十字，表示一份公文處理了兩件事，拆開。
4. 再寫說明：依據、事實、理由、附件，每項一個意思。
5. 不確定的稱謂、期望語或准駁語，依 `references/term-sites.md` 開啟官方網站查對；能執行程式者用 `python scripts/terms.py 詞語 --for 公文` 取得連結。無法開啟網頁時，把連結列入待確認事項，不自行編寫解釋。
6. 檢核。能執行程式者：

   ```
   python scripts/doclint.py 函.md --laws 法規資料夾 --level info
   ```

   結束碼 2 為攔截，必須改寫。不能執行者，依下列清單人工核對。

## 人工檢核表

- [ ] 標題為學生自治組織全銜及文別
- [ ] 主旨一段，有請求、期限及期望語
- [ ] 說明第一項寫依據；引用之條、項、款正確
- [ ] 稱謂一致；自稱「本會」
- [ ] 准駁明確，沒有「再研議」「視情況」
- [ ] 不利決定有理由及救濟教示
- [ ] 日期、文號、金額、姓名均由使用者提供，或已列為待填
- [ ] 附件名稱、份數與內文一致
- [ ] 公告未揭露個人資料
- [ ] 沒有寫「保留法律追訴權」；也沒有以本會名義「提出告訴」

## 交付

1. 完整公文。
2. 待填清單：文號、日期及其他未提供之資料。
3. 寄送提醒：起算法定期限者，提醒保存送達紀錄；須先給予陳述意見機會者，提醒先發通知。

## 必讀

- `references/document-writing.md`：文別、段落、期望語、稱謂及情境對照。
- `references/constitutional-gate.md`：防違憲關卡。
- `references/wording.md`：用字用語。
- `references/term-sites.md`：公文用語查詢網站；遇到不確定的用語時閱讀。
- `references/legal-boundaries.md`：法源及自治界限。
