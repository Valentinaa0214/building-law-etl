#!/usr/bin/env python3
"""門檻抽取評測 CLI。

用法：
    python etl.py --law D0070115            # 先產生條文 JSON（離線）
    python eval_extract.py                    # 離線；LLM 使用已存檔的輸出
    python eval_extract.py --provider openai  # 重新呼叫 LLM，需要 OPENAI_API_KEY（可寫在 .env）

provider：
    naive      每個數字都當門檻
    heuristic  規則式
    llm        data/eval/ 裡存檔的 gpt-4o-mini 輸出
    agree      heuristic 與 llm 都抽到的才算
"""

from __future__ import annotations

import argparse
import json
import sys

from law_etl.env import load_dotenv
from law_etl.extract_eval import agreement, naive_baseline, score
from law_etl.rule_extract import extract_article, normalize_llm_rules

LLM_OUTPUTS = "data/eval/llm_outputs_gpt-4o-mini.json"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="評測條文門檻抽取")
    p.add_argument("--law-json", default="data/output/D0070115.json")
    p.add_argument("--gold", default="data/gold/requirements_gold_v1.json")
    p.add_argument("--provider", action="append", choices=["naive", "heuristic", "llm", "agree", "openai"])
    p.add_argument("--errors", action="store_true", help="列出每一筆漏抽與誤抽")
    p.add_argument("--out", default="", help="把完整結果寫成 JSON")
    args = p.parse_args(argv)
    load_dotenv()

    with open(args.law_json, encoding="utf-8") as f:
        law = json.load(f)
    with open(args.gold, encoding="utf-8") as f:
        gold = json.load(f)
    if law["amend_date"] != gold["law_version"]:
        print(f"警告：法規版本 {law['amend_date']} 與 gold 版本 {gold['law_version']} 不同", file=sys.stderr)
    articles = {a["flno"]: a for a in law["articles"]}

    with open(LLM_OUTPUTS, encoding="utf-8") as f:
        saved = json.load(f)["outputs"]

    def heuristic(a: dict) -> list[dict]:
        return extract_article(law, a)

    def llm(a: dict) -> list[dict]:
        return normalize_llm_rules(law, a, saved[a["flno"]])

    extractors = {
        "naive": naive_baseline,
        "heuristic": heuristic,
        "llm": llm,
        "agree": agreement(heuristic, llm),
        "openai": lambda a: extract_article(law, a, provider="openai", fallback=False),
    }
    report: dict = {}
    print(f"{'split':<6}{'provider':<11}{'P':>7}{'R':>7}{'F1':>7}{'全對條文':>8}{'引文逐字':>8}")
    splits = dict(gold["splits"])
    splits["test*"] = {"articles": splits["test"]["articles"] + splits["test2"]["articles"]}
    for split, data in splits.items():
        for name in args.provider or ["naive", "heuristic", "llm", "agree"]:
            try:
                r = score(data, articles, extractors[name])
            except (OSError, RuntimeError, ValueError) as exc:
                print(f"{name} 執行失敗：{exc}", file=sys.stderr)
                return 1
            report.setdefault(split, {})[name] = r
            print(f"{split:<6}{name:<11}{r['precision']:>7.2f}{r['recall']:>7.2f}{r['f1']:>7.2f}"
                  f"{r['article_exact_match']:>10.0%}{r['verbatim_quote_rate']:>11.0%}")
            if args.errors:
                for e in r["errors"]:
                    op, value, unit = e["key"]
                    kind = "漏抽" if e["type"] == "missed" else "誤抽"
                    print(f"      第{e['article']}條 {kind} {op} {value:g} {unit}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
