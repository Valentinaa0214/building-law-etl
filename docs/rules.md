# 規則格式與判定方式

規則包：[`data/rules/evac_rules_v1.json`](../data/rules/evac_rules_v1.json)，格式定義在 [`schemas/rule_v1.json`](../schemas/rule_v1.json)。

```json
{
  "rule_id": "BTR-93-WALK-30",
  "article_ref": "第93條第1項第2款第1目",
  "target": "evac.walking_distance_m",
  "operator": "<=",
  "threshold": 30,
  "applies_when": {"all": [
    {"fact": "is_evacuation_floor", "op": "==", "value": false},
    {"fact": "use", "op": "in", "value": ["A", "B-1", "B-2", "B-3", "D-1"]}
  ]},
  "adjustments": [{
    "label": "十五層以上",
    "threshold": 20,
    "applies_when": {"fact": "floor_index", "op": ">=", "value": 15},
    "source_quote": "建築物第十五層以上之樓層依其使用應將前二目規定為三十公尺者減為二十公尺…"
  }],
  "source_quote": "建築物用途類組為Ａ類、Ｂ－１、Ｂ－２、Ｂ－３及Ｄ－１組者，不得超過三十公尺"
}
```

- `applies_when`：由 `all`、`any`、`not` 組成的條件。用途寫 `A` 代表 A-1 與 A-2。
- `adjustments`：成立時收緊門檻，採所有成立者中最嚴格的一個。
- `source_quote`：必須逐字出自條文。表格寫成「用途欄｜數值欄」，兩格必須在同一列。

## 資料不足時怎麼判

條件的值可以是成立、不成立或未知。假設辦公室的步行距離是 40 m，而且不知道是不是防火構造：

| 步行距離 | 防火構造（上限 50 m） | 非防火構造（上限 30 m） | 結論 |
| --- | --- | --- | --- |
| 25 m | 符合 | 符合 | 符合 |
| 40 m | 符合 | 違規 | **需人工確認：是否為防火構造** |
| 60 m | 違規 | 違規 | 違規 |

多用途樓層會對每個用途分別檢查，採最嚴重的結果。

## 解讀上的取捨

- **第 91 條第 3 款**寫「前二款規定每處出入口」，所以 1.2 m 只套用在 A-1、B-1、B-2、D-1、D-2，不套用在住宅。
- **第 93 條第 3 目**只提到 30 m 減為 20 m、50 m 減為 40 m，因此 C 類的 70 m 在 15 層以上不變。
- **第 95 條**地下層 200 ㎡ 的門檻沒有寫在第 2 款的減列名單，因此不分構造一律用 200 ㎡。
- **第 89 條第 4 款**的無窗戶居室沒有建模。

## 修改規則

1. 編輯 `data/rules/evac_rules_v1.json`
2. `python scripts/build_web.py` 同步到 Demo
3. `pytest` 檢查格式、引文與兩個引擎是否一致
