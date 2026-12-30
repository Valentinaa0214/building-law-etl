#!/usr/bin/env python3
"""檢索、路由與合規問答評測。

用法：
    python eval_rag.py                                  # BM25，離線
    python eval_rag.py --mode hybrid --provider local   # 需先跑 index_rag.py
"""

from __future__ import annotations

import argparse
import json
import sys

from rag.eval import evaluate_retrieval, evaluate_router, evaluate_verdicts


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="RAG 評測")
    p.add_argument("--gold", default="data/gold/rag_qa_gold_v1.json")
    p.add_argument("--mode", default="keyword", choices=["keyword", "semantic", "hybrid"])
    p.add_argument("--provider", default="local", choices=["local", "openai"])
    p.add_argument("--rows", action="store_true", help="列出每一題")
    args = p.parse_args(argv)

    with open(args.gold, encoding="utf-8") as f:
        queries = json.load(f)["queries"]

    print(f"檢索（{args.mode}，全部條文）")
    for split in ("dev", "test"):
        qs = [q for q in queries if q["split"] == split and q["route"] == "rag"]
        r = evaluate_retrieval(qs, mode=args.mode, provider=args.provider)
        print(f"  {split:<5} n={r['count']:<3} Hit@1={r['hit_at_1']:.2f}  "
              f"Hit@5={r['hit_at_5']:.2f}  MRR@10={r['mrr_at_10']:.2f}")
        if args.rows:
            for row in r["rows"]:
                print(f"    {row['id']} rank={row['rank']} top={row['top']}")
    print(f"路由準確率 {evaluate_router(queries)['accuracy']:.2f}（n={len(queries)}）")
    v = evaluate_verdicts(queries)
    print(f"合規結論正確率 {v['accuracy']:.2f}（n={v['count']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
