# building-law-etl

把台灣《建築技術規則》的逃生規定轉成**可驗證的規則**，再用這些規則檢查一棟建築是否合規。每個結論都附法條原文。

*Turns Taiwan's building-code egress articles into verifiable, source-grounded rules and runs deterministic compliance checks on building data. LLMs may draft rules, but never decide a verdict.*

**[線上 Demo](https://valentinaa0214.github.io/building-law-etl/)**｜[評測](docs/evaluation.md)｜[規則格式與判定方式](docs/rules.md)

![Demo：15 樓商場的步行距離超過上限，整個畫面變紅，小綠人跑到 20 公尺就停下來](docs/demo.png)

Demo 可以直接輸入數值，也可以上傳 Excel 或 CSV（一列一層樓）檢查整棟。檔案只在瀏覽器裡解析，不會傳到伺服器。

## 為什麼不直接問 LLM

法規檢查需要同樣的輸入永遠得到同樣的結果，而且能指出依據哪一條。所以這裡把工作拆開：

```mermaid
flowchart LR
  A[官方法規 HTML] -->|ETL| B[結構化條文<br>章 節 條 項 款 目 表格]
  B -->|規則式或 LLM 抽取| C[規則草稿]
  C -->|人工覆核| D[可執行規則包<br>24 條]
  D --> E[Rule Engine]
  F[建築 JSON] --> E
  E --> G[符合｜違規｜需人工確認<br>＋法條原文]
  B -->|BM25| H[條文問答]
```

- **LLM 只在離線階段產生草稿。** 判定過程不呼叫任何模型。
- **引文逐字驗證。** 規則包裡每一段引文都由測試比對官方全文，改寫過的引文不會通過。
- **資料不足不硬判。** 引擎用三值邏輯求值，只有當缺少的資料會改變結論時才回報「需人工確認」，並列出缺哪些欄位。
- **例外條款會改變門檻。** 例如商場的步行距離上限是 30 m，15 樓以上減為 20 m，引擎會同時引用兩條依據。

## 快速開始

需要 Python 3.10 以上。以下全部離線執行，不需要 API key。

```bash
pip install -e ".[dev]"

python check.py examples/mall_violations.json   # 檢查一棟建築
python ask.py "走道淨寬規定是什麼？"               # 查條文
pytest                                          # 執行測試
```

`check.py` 的輸出（節錄）：

```
違規 2｜需人工確認 1｜符合 10（法規版本 2026-02-23）

[違規] 16F-餐廳｜到樓梯口步行距離（A 類、B-1、B-2、B-3、D-1）
  實測 28 m，規定不得超過 20 m，不符合
  第93條第1項第2款第1目：「建築物用途類組為Ａ類、Ｂ－１、Ｂ－２、Ｂ－３及Ｄ－１組者，不得超過三十公尺」
  第93條第1項第2款第3目：「建築物第十五層以上之樓層依其使用應將前二目規定為三十公尺者減為二十公尺，…」
```

HTTP API：

```bash
pip install -e ".[api]"
uvicorn api_server:app --port 8000   # 文件在 /docs
```

## 評測

| 項目 | 結果 |
| --- | --- |
| 門檻抽取，隨機抽出的 30 條條文 | 規則式 P **0.90**／R 0.62，gpt-4o-mini P 0.72／R 0.77，兩者 F1 同為 0.74（競賽版 0.35） |
| 兩種方法都抽到的門檻 | 33 筆中 32 筆正確 |
| 條文檢索，全部 389 條，25 題 | Hit@5 **0.92** |
| 規則包引文逐字吻合 | 24／24 條規則 |
| 瀏覽器版與 Python 版引擎 | 3,000 組隨機輸入結果一致 |

樣本不大，數字的限制和重現方式寫在 [docs/evaluation.md](docs/evaluation.md)。

## 檢查範圍

第 89 條（適用範圍）、第 90、90 條之 1、91 條（出入口）、第 92 條（走廊）、第 93 條（步行距離）、第 95 條（直通樓梯座數）。這些條文裡沒有納入的款目列在規則包的 `not_covered`，Demo 頁面也會顯示。

## 專案結構

```
law_etl/          ETL、門檻抽取、引文驗證、Rule Engine
rag/              BM25 檢索、問答路由、選用的向量檢索
data/snapshots/   官方法規全文快照
data/rules/       可執行規則包
data/gold/        評測集
data/eval/        LLM 抽取的原始輸出
web/              Demo（與 Python 共用同一份規則）
schemas/          建築 JSON、規則、草稿的 JSON Schema
```

更新法規：`python etl.py --law D0070115 --refresh`。頁面上的修正日期和目前版本不同時會出現警告，代表規則包需要重新覆核。

## 限制

- 僅供展示與研究，不構成法規審查意見或法律建議。
- 輸入是結構化的建築資料，不會讀取圖面。
- 「步行距離」等數值由使用者提供，程式不會從平面圖計算路徑。

## 來源與授權

本專案源自富品盃競賽題目「AI Building Compliance Copilot」中的法規與 NLP 部分，賽後擴充成可獨立運作的專案。

程式碼採 MIT 授權。法規內容來自[全國法規資料庫](https://law.moj.gov.tw/)。
