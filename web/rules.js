// 由 scripts/build_web.py 產生，請勿手動修改
const RULE_BUNDLE = {
 "bundle_id": "evac-ch4-s1-v1",
 "description": "第四章第一節（出入口、走廊、樓梯）可執行規則。",
 "law_code": "D0070115",
 "law_name": "建築技術規則建築設計施工編",
 "version": "2026-02-23",
 "applicability": {
  "article": "89",
  "article_ref": "第89條",
  "source_quote": "本節規定之適用範圍，以左列情形之建築物為限",
  "applies_when": {
   "any": [
    {
     "fact": "use",
     "op": "in",
     "value": [
      "A",
      "B",
      "D",
      "E",
      "F",
      "G",
      "H"
     ]
    },
    {
     "fact": "building_floors",
     "op": ">=",
     "value": 3
    },
    {
     "fact": "total_floor_area_sqm",
     "op": ">",
     "value": 1000
    },
    {
     "fact": "is_basement",
     "op": "==",
     "value": true
    }
   ]
  },
  "notes": "未建模第 4 款的無窗戶居室。"
 },
 "not_covered": [
  {
   "article": "90",
   "text": "第 1 款：避難層應設二處以上不同方向出入口，及避難通路尺寸"
  },
  {
   "article": "90-1",
   "text": "第 1、2 款：依面積計算的出入口總寬度、外開門"
  },
  {
   "article": "91",
   "text": "第 1、2 款：依面積計算的出入口總寬度；第 3 款防火門時效"
  },
  {
   "article": "92",
   "text": "第 2 款 A-1 觀眾席走廊、第 3 款坡度、第 4 款防火時效與裝修"
  },
  {
   "article": "94",
   "text": "避難層自樓梯口至屋外出入口的步行距離"
  },
  {
   "article": "95",
   "text": "第 2 項：重複步行路徑長度"
  }
 ],
 "facts": {
  "use": "用途類組",
  "floor_index": "樓層",
  "is_evacuation_floor": "是否為避難層",
  "is_directly_above_evacuation_floor": "是否為避難層直上層",
  "is_basement": "是否為地下層",
  "building_floors": "建築總樓層數",
  "total_floor_area_sqm": "總樓地板面積",
  "floor_area_sqm": "該層樓地板面積",
  "habitable_area_sqm": "該層居室樓地板面積",
  "ward_area_sqm": "病房樓地板面積",
  "fire_resistant": "是否為防火構造或以不燃材料建造",
  "exit_kind": "出入口類型",
  "is_dwelling": "是否為住宅",
  "is_collective_housing": "是否為集合住宅",
  "is_classroom_part": "是否供教室使用",
  "corridor_both_sides_habitable": "走廊兩側是否都有居室",
  "is_live_audience_studio": "是否為有現場觀眾的電視攝影場",
  "is_duplex_inner_level": "是否為複層內無出入口的樓層",
  "exit_width_mm": "出入口寬度",
  "exit_height_mm": "出入口高度",
  "corridor_width_mm": "走廊寬度",
  "evac_walking_distance_m": "步行距離",
  "stair_count": "直通樓梯數"
 },
 "rule_count": 24,
 "rules": [
  {
   "rule_id": "BTR-90-EXIT-WIDTH",
   "article": "90",
   "article_ref": "第90條第2款",
   "title": "直通樓梯開向屋外的出入口寬度",
   "target": "exit.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "stair_to_outdoor"
     }
    ]
   },
   "adjustments": [],
   "source_quote": "直通樓梯於避難層開向屋外之出入口，寬度不得小於一‧二公尺，高度不得小於一‧八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-90-EXIT-HEIGHT",
   "article": "90",
   "article_ref": "第90條第2款",
   "title": "直通樓梯開向屋外的出入口高度",
   "target": "exit.height_mm",
   "operator": ">=",
   "threshold": 1800,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "stair_to_outdoor"
     }
    ]
   },
   "adjustments": [],
   "source_quote": "直通樓梯於避難層開向屋外之出入口，寬度不得小於一‧二公尺，高度不得小於一‧八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-90-1-EXIT-WIDTH-PUBLIC",
   "article": "90-1",
   "article_ref": "第90條之1第3款",
   "title": "避難層出入口寬度（A-1、B-1、B-2、D-1、D-2）",
   "target": "exit.width_mm",
   "operator": ">=",
   "threshold": 2000,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "building_to_outdoor"
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "A-1",
       "B-1",
       "B-2",
       "D-1",
       "D-2"
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "前二款每處出入口之寬度不得小於二公尺，高度不得小於一．八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-90-1-EXIT-HEIGHT-PUBLIC",
   "article": "90-1",
   "article_ref": "第90條之1第3款",
   "title": "避難層出入口高度（A-1、B-1、B-2、D-1、D-2）",
   "target": "exit.height_mm",
   "operator": ">=",
   "threshold": 1800,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "building_to_outdoor"
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "A-1",
       "B-1",
       "B-2",
       "D-1",
       "D-2"
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "前二款每處出入口之寬度不得小於二公尺，高度不得小於一．八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-90-1-EXIT-WIDTH-OTHER",
   "article": "90-1",
   "article_ref": "第90條之1第3款",
   "title": "避難層出入口寬度（其他建築物）",
   "target": "exit.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "building_to_outdoor"
     },
     {
      "not": {
       "fact": "use",
       "op": "in",
       "value": [
        "A-1",
        "B-1",
        "B-2",
        "D-1",
        "D-2"
       ]
      }
     },
     {
      "fact": "is_dwelling",
      "op": "==",
      "value": false
     }
    ]
   },
   "adjustments": [],
   "source_quote": "其他建築物（住宅除外）出入口每處寬度不得小於一‧二公尺，高度不得小於一‧八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-90-1-EXIT-HEIGHT-OTHER",
   "article": "90-1",
   "article_ref": "第90條之1第3款",
   "title": "避難層出入口高度（其他建築物）",
   "target": "exit.height_mm",
   "operator": ">=",
   "threshold": 1800,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": true
     },
     {
      "fact": "exit_kind",
      "op": "==",
      "value": "building_to_outdoor"
     },
     {
      "not": {
       "fact": "use",
       "op": "in",
       "value": [
        "A-1",
        "B-1",
        "B-2",
        "D-1",
        "D-2"
       ]
      }
     },
     {
      "fact": "is_dwelling",
      "op": "==",
      "value": false
     }
    ]
   },
   "adjustments": [],
   "source_quote": "其他建築物（住宅除外）出入口每處寬度不得小於一‧二公尺，高度不得小於一‧八公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-91-EXIT-WIDTH",
   "article": "91",
   "article_ref": "第91條第3款",
   "title": "樓層出入口寬度",
   "target": "exit.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "A-1",
       "B-1",
       "B-2",
       "D-1",
       "D-2"
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "前二款規定每處出入口寬度，不得小於一‧二公尺",
   "review_status": "active",
   "notes": "條文寫「前二款規定每處出入口」，因此只適用第 1、2 款列出的用途，不適用住宅等其他用途。"
  },
  {
   "rule_id": "BTR-92-CLASSROOM-BOTH",
   "article": "92",
   "article_ref": "第92條第1款附表第一欄",
   "title": "教室走廊寬度（兩側有居室）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 2400,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "all": [
       {
        "fact": "use",
        "op": "in",
        "value": [
         "D-3",
         "D-4",
         "D-5"
        ]
       },
       {
        "fact": "is_classroom_part",
        "op": "==",
        "value": true
       }
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": true
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為Ｄ－３、Ｄ－４、Ｄ－５組供教室使用部分｜二‧四○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-CLASSROOM-OTHER",
   "article": "92",
   "article_ref": "第92條第1款附表第一欄",
   "title": "教室走廊寬度（其他走廊）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1800,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "all": [
       {
        "fact": "use",
        "op": "in",
        "value": [
         "D-3",
         "D-4",
         "D-5"
        ]
       },
       {
        "fact": "is_classroom_part",
        "op": "==",
        "value": true
       }
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": false
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為Ｄ－３、Ｄ－４、Ｄ－５組供教室使用部分｜一‧八○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-F1-BOTH",
   "article": "92",
   "article_ref": "第92條第1款附表第二欄",
   "title": "F-1 醫療照護走廊寬度（兩側有居室）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1600,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "use",
      "op": "in",
      "value": [
       "F-1"
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": true
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為Ｆ–１組｜一‧六○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-F1-OTHER",
   "article": "92",
   "article_ref": "第92條第1款附表第二欄",
   "title": "F-1 醫療照護走廊寬度（其他走廊）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "fact": "use",
      "op": "in",
      "value": [
       "F-1"
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": false
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為Ｆ–１組｜一‧二○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-LARGE-BOTH",
   "article": "92",
   "article_ref": "第92條第1款附表第三欄",
   "title": "走廊寬度（居室面積較大、兩側有居室）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1600,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "all": [
       {
        "not": {
         "all": [
          {
           "fact": "use",
           "op": "in",
           "value": [
            "D-3",
            "D-4",
            "D-5"
           ]
          },
          {
           "fact": "is_classroom_part",
           "op": "==",
           "value": true
          }
         ]
        }
       },
       {
        "not": {
         "fact": "use",
         "op": "in",
         "value": [
          "F-1"
         ]
        }
       }
      ]
     },
     {
      "any": [
       {
        "all": [
         {
          "fact": "is_basement",
          "op": "==",
          "value": false
         },
         {
          "fact": "habitable_area_sqm",
          "op": ">=",
          "value": 200
         }
        ]
       },
       {
        "all": [
         {
          "fact": "is_basement",
          "op": "==",
          "value": true
         },
         {
          "fact": "habitable_area_sqm",
          "op": ">=",
          "value": 100
         }
        ]
       }
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": true
     }
    ]
   },
   "adjustments": [],
   "source_quote": "（一）同一樓層內之居室樓地板面積在二百平方公尺以上（地下層時為一百平方公尺以上）｜一‧六○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-LARGE-OTHER",
   "article": "92",
   "article_ref": "第92條第1款附表第三欄",
   "title": "走廊寬度（居室面積較大、其他走廊）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "all": [
       {
        "not": {
         "all": [
          {
           "fact": "use",
           "op": "in",
           "value": [
            "D-3",
            "D-4",
            "D-5"
           ]
          },
          {
           "fact": "is_classroom_part",
           "op": "==",
           "value": true
          }
         ]
        }
       },
       {
        "not": {
         "fact": "use",
         "op": "in",
         "value": [
          "F-1"
         ]
        }
       }
      ]
     },
     {
      "any": [
       {
        "all": [
         {
          "fact": "is_basement",
          "op": "==",
          "value": false
         },
         {
          "fact": "habitable_area_sqm",
          "op": ">=",
          "value": 200
         }
        ]
       },
       {
        "all": [
         {
          "fact": "is_basement",
          "op": "==",
          "value": true
         },
         {
          "fact": "habitable_area_sqm",
          "op": ">=",
          "value": 100
         }
        ]
       }
      ]
     },
     {
      "fact": "corridor_both_sides_habitable",
      "op": "==",
      "value": false
     }
    ]
   },
   "adjustments": [],
   "source_quote": "（一）同一樓層內之居室樓地板面積在二百平方公尺以上（地下層時為一百平方公尺以上）｜一‧二○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-92-SMALL",
   "article": "92",
   "article_ref": "第92條第1款附表第三欄",
   "title": "走廊寬度（居室面積較小）",
   "target": "corridor.width_mm",
   "operator": ">=",
   "threshold": 1200,
   "unit": "mm",
   "applies_when": {
    "all": [
     {
      "all": [
       {
        "not": {
         "all": [
          {
           "fact": "use",
           "op": "in",
           "value": [
            "D-3",
            "D-4",
            "D-5"
           ]
          },
          {
           "fact": "is_classroom_part",
           "op": "==",
           "value": true
          }
         ]
        }
       },
       {
        "not": {
         "fact": "use",
         "op": "in",
         "value": [
          "F-1"
         ]
        }
       }
      ]
     },
     {
      "not": {
       "any": [
        {
         "all": [
          {
           "fact": "is_basement",
           "op": "==",
           "value": false
          },
          {
           "fact": "habitable_area_sqm",
           "op": ">=",
           "value": 200
          }
         ]
        },
        {
         "all": [
          {
           "fact": "is_basement",
           "op": "==",
           "value": true
          },
          {
           "fact": "habitable_area_sqm",
           "op": ">=",
           "value": 100
          }
         ]
        }
       ]
      }
     }
    ]
   },
   "adjustments": [],
   "source_quote": "（二）同一樓層內之居室樓地板面積未滿二百平方公尺（地下層時為未滿一百平方公尺）｜一‧二○公尺以上",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-93-STAIR-MIN",
   "article": "93",
   "article_ref": "第93條第1項第1款",
   "title": "每層至少一座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 1,
   "unit": "count",
   "applies_when": {
    "fact": "is_evacuation_floor",
    "op": "==",
    "value": false
   },
   "adjustments": [],
   "source_quote": "任何建築物自避難層以外之各樓層均應設置一座以上之直通樓梯",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-93-WALK-30",
   "article": "93",
   "article_ref": "第93條第1項第2款第1目",
   "title": "到樓梯口步行距離（A 類、B-1、B-2、B-3、D-1）",
   "target": "evac.walking_distance_m",
   "operator": "<=",
   "threshold": 30,
   "unit": "m",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "A",
       "B-1",
       "B-2",
       "B-3",
       "D-1"
      ]
     }
    ]
   },
   "adjustments": [
    {
     "label": "十五層以上",
     "threshold": 20,
     "applies_when": {
      "fact": "floor_index",
      "op": ">=",
      "value": 15
     },
     "article_ref": "第93條第1項第2款第3目",
     "source_quote": "建築物第十五層以上之樓層依其使用應將前二目規定為三十公尺者減為二十公尺，五十公尺者減為四十公尺"
    },
    {
     "label": "非防火構造",
     "threshold": 30,
     "applies_when": {
      "fact": "fire_resistant",
      "op": "==",
      "value": false
     },
     "article_ref": "第93條第1項第2款第5目",
     "source_quote": "非防火構造或非使用不燃材料所建造之建築物，不論任何用途，應將本款所規定之步行距離減為三十公尺以下"
    }
   ],
   "source_quote": "建築物用途類組為Ａ類、Ｂ－１、Ｂ－２、Ｂ－３及Ｄ－１組者，不得超過三十公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-93-WALK-70",
   "article": "93",
   "article_ref": "第93條第1項第2款第1目",
   "title": "到樓梯口步行距離（C 類）",
   "target": "evac.walking_distance_m",
   "operator": "<=",
   "threshold": 70,
   "unit": "m",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "C"
      ]
     }
    ]
   },
   "adjustments": [
    {
     "label": "有現場觀眾的電視攝影場",
     "threshold": 30,
     "applies_when": {
      "fact": "is_live_audience_studio",
      "op": "==",
      "value": true
     },
     "article_ref": "第93條第1項第2款第1目",
     "source_quote": "除有現場觀眾之電視攝影場不得超過三十公尺外"
    },
    {
     "label": "十五層以上",
     "threshold": 20,
     "applies_when": {
      "all": [
       {
        "fact": "is_live_audience_studio",
        "op": "==",
        "value": true
       },
       {
        "fact": "floor_index",
        "op": ">=",
        "value": 15
       }
      ]
     },
     "article_ref": "第93條第1項第2款第3目",
     "source_quote": "建築物第十五層以上之樓層依其使用應將前二目規定為三十公尺者減為二十公尺，五十公尺者減為四十公尺"
    },
    {
     "label": "非防火構造",
     "threshold": 30,
     "applies_when": {
      "fact": "fire_resistant",
      "op": "==",
      "value": false
     },
     "article_ref": "第93條第1項第2款第5目",
     "source_quote": "非防火構造或非使用不燃材料所建造之建築物，不論任何用途，應將本款所規定之步行距離減為三十公尺以下"
    }
   ],
   "source_quote": "建築物用途類組為Ｃ類者，除有現場觀眾之電視攝影場不得超過三十公尺外，不得超過七十公尺",
   "review_status": "active",
   "notes": "第 3 目只調整 30m 與 50m 兩檔，C 類的 70m 在十五層以上沒有對應的減列規定。"
  },
  {
   "rule_id": "BTR-93-WALK-50",
   "article": "93",
   "article_ref": "第93條第1項第2款第2目",
   "title": "到樓梯口步行距離（其他用途）",
   "target": "evac.walking_distance_m",
   "operator": "<=",
   "threshold": 50,
   "unit": "m",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "not": {
       "fact": "use",
       "op": "in",
       "value": [
        "A",
        "B-1",
        "B-2",
        "B-3",
        "D-1"
       ]
      }
     },
     {
      "not": {
       "fact": "use",
       "op": "in",
       "value": [
        "C"
       ]
      }
     }
    ]
   },
   "adjustments": [
    {
     "label": "十五層以上",
     "threshold": 40,
     "applies_when": {
      "fact": "floor_index",
      "op": ">=",
      "value": 15
     },
     "article_ref": "第93條第1項第2款第3目",
     "source_quote": "建築物第十五層以上之樓層依其使用應將前二目規定為三十公尺者減為二十公尺，五十公尺者減為四十公尺"
    },
    {
     "label": "集合住宅複層內無出入口的樓層",
     "threshold": 40,
     "applies_when": {
      "all": [
       {
        "fact": "is_collective_housing",
        "op": "==",
        "value": true
       },
       {
        "fact": "is_duplex_inner_level",
        "op": "==",
        "value": true
       }
      ]
     },
     "article_ref": "第93條第1項第2款第4目",
     "source_quote": "集合住宅採取複層式構造者，其自無出入口之樓層居室任一點至直通樓梯之步行距離不得超過四十公尺"
    },
    {
     "label": "非防火構造",
     "threshold": 30,
     "applies_when": {
      "fact": "fire_resistant",
      "op": "==",
      "value": false
     },
     "article_ref": "第93條第1項第2款第5目",
     "source_quote": "非防火構造或非使用不燃材料所建造之建築物，不論任何用途，應將本款所規定之步行距離減為三十公尺以下"
    }
   ],
   "source_quote": "前目規定以外用途之建築物不得超過五十公尺",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-95-STAIR-FLOOR8",
   "article": "95",
   "article_ref": "第95條第1項",
   "title": "八層以上至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "floor_index",
      "op": ">=",
      "value": 8
     }
    ]
   },
   "adjustments": [],
   "source_quote": "八層以上之樓層及下列建築物，應自各該層設置二座以上之直通樓梯達避難層或地面",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-95-STAIR-BASEMENT",
   "article": "95",
   "article_ref": "第95條第1項第1款",
   "title": "地下層 200㎡ 以上至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "is_basement",
      "op": "==",
      "value": true
     },
     {
      "fact": "floor_area_sqm",
      "op": ">=",
      "value": 200
     }
    ]
   },
   "adjustments": [],
   "source_quote": "地下層樓地板面積在二百平方公尺以上者",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-95-STAIR-A1",
   "article": "95",
   "article_ref": "第95條第1項第1款第1目",
   "title": "A-1 組樓層至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "A-1"
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為 A-1 組者",
   "review_status": "active",
   "notes": null
  },
  {
   "rule_id": "BTR-95-STAIR-F1",
   "article": "95",
   "article_ref": "第95條第1項第1款第2目",
   "title": "F-1 組病房面積超過門檻至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "fact": "use",
      "op": "in",
      "value": [
       "F-1"
      ]
     },
     {
      "any": [
       {
        "all": [
         {
          "fact": "fire_resistant",
          "op": "==",
          "value": true
         },
         {
          "fact": "ward_area_sqm",
          "op": ">",
          "value": 100
         }
        ]
       },
       {
        "all": [
         {
          "fact": "fire_resistant",
          "op": "==",
          "value": false
         },
         {
          "fact": "ward_area_sqm",
          "op": ">",
          "value": 50
         }
        ]
       }
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為 F-1 組樓層，其病房之樓地板面積超過一○○平方公尺者",
   "review_status": "active",
   "notes": "非防火構造依第 2 款改用 50㎡。"
  },
  {
   "rule_id": "BTR-95-STAIR-H1-B4-HOUSING",
   "article": "95",
   "article_ref": "第95條第1項第1款第3目",
   "title": "H-1、B-4、集合住宅樓層面積超過門檻至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "any": [
       {
        "fact": "use",
        "op": "in",
        "value": [
         "H-1",
         "B-4"
        ]
       },
       {
        "fact": "is_collective_housing",
        "op": "==",
        "value": true
       }
      ]
     },
     {
      "any": [
       {
        "all": [
         {
          "fact": "fire_resistant",
          "op": "==",
          "value": true
         },
         {
          "fact": "floor_area_sqm",
          "op": ">",
          "value": 240
         }
        ]
       },
       {
        "all": [
         {
          "fact": "fire_resistant",
          "op": "==",
          "value": false
         },
         {
          "fact": "floor_area_sqm",
          "op": ">",
          "value": 100
         }
        ]
       }
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "建築物使用類組為 H-1、B-4 組及供集合住宅使用，且該樓層之樓地板面積超過二四○平方公尺者",
   "review_status": "active",
   "notes": "非防火構造依第 2 款改用 100㎡。"
  },
  {
   "rule_id": "BTR-95-STAIR-OTHER",
   "article": "95",
   "article_ref": "第95條第1項第1款第4目",
   "title": "其他用途樓層面積超過門檻至少兩座直通樓梯",
   "target": "stair.count",
   "operator": ">=",
   "threshold": 2,
   "unit": "count",
   "applies_when": {
    "all": [
     {
      "fact": "is_evacuation_floor",
      "op": "==",
      "value": false
     },
     {
      "not": {
       "fact": "use",
       "op": "in",
       "value": [
        "A-1",
        "F-1"
       ]
      }
     },
     {
      "not": {
       "any": [
        {
         "fact": "use",
         "op": "in",
         "value": [
          "H-1",
          "B-4"
         ]
        },
        {
         "fact": "is_collective_housing",
         "op": "==",
         "value": true
        }
       ]
      }
     },
     {
      "any": [
       {
        "all": [
         {
          "fact": "is_directly_above_evacuation_floor",
          "op": "==",
          "value": true
         },
         {
          "any": [
           {
            "all": [
             {
              "fact": "fire_resistant",
              "op": "==",
              "value": true
             },
             {
              "fact": "floor_area_sqm",
              "op": ">",
              "value": 400
             }
            ]
           },
           {
            "all": [
             {
              "fact": "fire_resistant",
              "op": "==",
              "value": false
             },
             {
              "fact": "floor_area_sqm",
              "op": ">",
              "value": 200
             }
            ]
           }
          ]
         }
        ]
       },
       {
        "all": [
         {
          "fact": "is_directly_above_evacuation_floor",
          "op": "==",
          "value": false
         },
         {
          "any": [
           {
            "all": [
             {
              "fact": "fire_resistant",
              "op": "==",
              "value": true
             },
             {
              "fact": "floor_area_sqm",
              "op": ">",
              "value": 240
             }
            ]
           },
           {
            "all": [
             {
              "fact": "fire_resistant",
              "op": "==",
              "value": false
             },
             {
              "fact": "floor_area_sqm",
              "op": ">",
              "value": 100
             }
            ]
           }
          ]
         }
        ]
       }
      ]
     }
    ]
   },
   "adjustments": [],
   "source_quote": "供前三目以外用途之使用，其樓地板面積在避難層直上層超過四○○平方公尺，其他任一層超過二四○平方公尺者",
   "review_status": "active",
   "notes": "非防火構造依第 2 款改用 200㎡／100㎡。"
  }
 ]
};
