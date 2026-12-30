# building-law-etl

把台灣《建築技術規則》的逃生規定轉成**可驗證的規則**，再用這些規則檢查一棟建築是否合規。每個結論都附法條原文。

*Turns Taiwan's building-code egress articles into verifiable, source-grounded rules and runs deterministic compliance checks on building data. LLMs may draft rules, but never decide a verdict.*

**[線上 Demo](https://valentinaa0214.github.io/building-law-etl/)**｜[評測](docs/evaluation.md)｜[規則格式與判定方式](docs/rules.md)

![操作示範：把 14 樓改成 15 樓後結果變紅，縮短步行距離後恢復綠色，再套用範例、開啟整棟的檔案、查看法條原文](docs/demo.gif)

例子：同一間商場，最遠處離樓梯口 28 公尺。在 14 樓合格，搬到 15 樓就不合格，因為 15 樓以上的上限從 30 公尺減為 20 公尺。

## 它怎麼運作

![系統流程圖：上半部離線把法規變成規則包，下半部用規則包檢查一層樓](docs/pipeline.png)

**圖 1**　(a) 離線階段把法規全文拆成條、項、款、目，抽出規則草稿，經過引文驗證與人工覆核後成為規則包 *R*。(b) 檢查時只用 *R* 計算：選出適用規則、套用例外、比較數值，最後附上法條原文。

- **LLM 只在離線階段寫草稿。** 檢查時不呼叫任何模型，同樣的輸入永遠得到同樣的結果。
- **引文逐字驗證。** 規則包裡每一段引文都由測試比對官方全文，改寫過的引文不會通過。
- **資料不足不硬判。** 只有缺少的資料會改變結論時，才回報「需人工確認」，並列出缺哪些欄位。
- **例外條款會改變門檻。** 引擎會同時引用原本的規定和例外兩條依據。

## 使用 Demo

不用安裝。也可以下載專案後，直接用瀏覽器打開 `web/index.html`。

1. **套用一個例子，或按「清空，自己填」。** 五個例子分別示範合格、步行距離太遠、大門太窄、走廊太窄、缺資料。
2. **在左邊填這層樓的尺寸。** 不知道的可以空著，沒填的尺寸不會檢查，畫面會寫出來。
3. **看右邊的結果。**

   | 顏色 | 意思 |
   | --- | --- |
   | 綠 | 檢查的項目都符合 |
   | 紅 | 至少一項不符合，大字寫出差多少 |
   | 黃 | 還缺會影響結論的資料，並寫出缺什麼 |

4. **往下捲看每一項。** 可以看到你的數值、法定標準和法條原文。

### 一次檢查整棟

上傳 `.xlsx` 或 `.csv`，一列填一層樓，最多 200 列。頁面上可以下載範本。檔案只在瀏覽器裡讀取，不會傳到伺服器。

| 樓層 | 用途類組 | 防火構造 | 步行距離(m) | 直通樓梯數 | 走廊寬度(mm) | 走廊兩側有居室 | 出入口寬度(mm) | 樓地板面積(㎡) | 居室面積(㎡) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 15F | B-3 | 是 | 26 | 2 | 1800 | 是 | 1200 | 900 | 650 |
| 3F | B-2 | 是 | 28 | 2 | 1800 | 是 | 1200 | 1500 | 1100 |

只有「樓層」和「用途類組」必填，欄位順序不拘。

## 用指令執行

需要 Python 3.10 以上。以下全部離線執行，不需要 API key。

```bash
git clone https://github.com/Valentinaa0214/building-law-etl.git
cd building-law-etl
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

建築 JSON 的格式見 [`schemas/building_v1.json`](schemas/building_v1.json)，也可以參考 [`examples/`](examples)。

### HTTP API

```bash
pip install -e ".[api]"
uvicorn api_server:app --port 8000   # 互動文件在 http://localhost:8000/docs

curl -X POST localhost:8000/v1/check -H "Content-Type: application/json" \
  -d @examples/mall_violations.json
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
