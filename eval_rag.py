#!/usr/bin/env python3
"""RAG 評測 CLI。

用法：
  python eval_rag.py --gold data/gold/rag_qa_gold_v0.json --provider local
  python eval_rag.py --gold data/gold/rag_qa_gold_v0.json --provider local --out data/output/rag_eval.json
"""

from __future__ import annotations

import argparse
import json
import sys

from law_etl.rule_engine import check, load_rules
from rag.copilot import ask
from rag.eval import (
    evaluate_answer_citations,
    evaluate_retrieval,
    evaluate_router,
    evaluate_rule_compliance,
)
from rag.index import index_law_json


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="RAG / Router 評測")
    p.add_argument("--gold", default="data/gold/rag_qa_gold_v0.json")
    p.add_argument("--law-json", default="data/output/D0070115.json")
    p.add_argument("--provider", default="local", choices=["openai", "local"])
    p.add_argument("--persist-dir", default="data/rag/chroma_eval")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--chapter-prefix", default="第四章")
    p.add_argument("--skip-index", action="store_true")
    p.add_argument("--with-answers", action="store_true", help="也跑 LLM answer 評測（需 OPENAI_API_KEY）")
    p.add_argument("--out", default="")
    args = p.parse_args(argv)

    with open(args.gold, encoding="utf-8") as f:
        gold = json.load(f)
    queries = gold["queries"]
    law_code = gold.get("law_code", "D0070115")
    default_flnos = gold.get("default_flnos")

    if not args.skip_index:
        index_law_json(
            args.law_json,
            flnos=default_flnos,
            persist_dir=args.persist_dir,
            chunks_dir="data/rag/chunks_eval",
            provider=args.provider,
            reset=True,
        )

    retrieval = evaluate_retrieval(
        queries,
        law_code=law_code,
        persist_dir=args.persist_dir,
        provider=args.provider,
        top_k=args.top_k,
        flnos=default_flnos,
        chapter_prefix=args.chapter_prefix,
        chunks_dir="data/rag/chunks_eval",
    )
    router = evaluate_router(queries)

    rule_rows = []
    for item in queries:
        if item.get("route") not in {"rule", "hybrid"}:
            continue
        ctx = item.get("context")
        if not ctx:
            continue
        rr = check(ctx, load_rules())
        rule_rows.append(
            {
                "id": item.get("id"),
                "violations": rr["violations"],
                "passes": rr["passes"],
            }
        )
    rule_eval = evaluate_rule_compliance(queries, rule_rows)

    report = {
        "gold_count": len(queries),
        "retrieval_recall_at_k": round(retrieval["recall_at_k"], 3),
        "router_accuracy": round(router["accuracy"], 3) if router["accuracy"] is not None else None,
        "rule_check_rate": round(rule_eval["check_rate"], 3) if rule_eval["check_rate"] is not None else None,
        "retrieval": retrieval,
        "router": router,
        "rule": rule_eval,
    }

    if args.with_answers:
        answers = []
        for item in queries:
            if item.get("route") == "rule":
                continue
            ans = ask(
                item["query"],
                law_code=law_code,
                building_ir=item.get("context"),
                persist_dir=args.persist_dir,
                provider=args.provider,
                top_k=args.top_k,
                flnos=default_flnos,
                chapter_prefix=args.chapter_prefix,
                force_route=item.get("route") if item.get("route") != "hybrid" else None,
            )
            answers.append(
                {
                    "id": item.get("id"),
                    "answer": ans.get("answer", ""),
                    "citations": ans.get("citations", []),
                }
            )
        citation = evaluate_answer_citations(queries, answers)
        report["citation_accuracy"] = (
            round(citation["citation_accuracy"], 3)
            if citation["citation_accuracy"] is not None
            else None
        )
        report["citation"] = citation

    summary = {
        k: report[k]
        for k in (
            "gold_count",
            "retrieval_recall_at_k",
            "router_accuracy",
            "rule_check_rate",
            "citation_accuracy",
        )
        if k in report
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
