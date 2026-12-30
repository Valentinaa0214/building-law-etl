#!/usr/bin/env python3
"""法規 RAG 問答 CLI。

用法：
  python query_rag.py --query "走道淨寬規定" --provider local --retrieve-only
  python query_rag.py --query "..." --flnos 90,91,92,93,95
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from rag.answer import answer, answer_to_json
from rag.copilot import MVP_FLNOS
from rag.retrieve import retrieve


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="法規 RAG 問答")
    p.add_argument(
        "--law-code",
        default="D0070115",
        help="法規代碼（預設 D0070115 建築技術規則建築設計施工編）",
    )
    p.add_argument("--query", required=True, help="使用者問題")
    p.add_argument(
        "--flnos",
        default="",
        help="逗號分隔 flno 篩選（預設 MVP §90–95）",
    )
    p.add_argument("--chapter-prefix", default="", help="chapter 前綴篩選")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--min-score", type=float, default=0.08)
    p.add_argument("--persist-dir", default="data/rag/chroma")
    p.add_argument("--chunks-dir", default="data/rag/chunks")
    p.add_argument("--provider", default="local", choices=["openai", "local"])
    p.add_argument("--retrieve-only", action="store_true", help="只檢索，不呼叫 LLM")
    p.add_argument("--json", action="store_true", help="JSON 輸出")
    p.add_argument("--base-dir", default=".", help="專案根目錄（讀 .env）")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    flnos = [x.strip() for x in args.flnos.split(",") if x.strip()] or MVP_FLNOS

    try:
        if args.retrieve_only:
            result = retrieve(
                args.query,
                law_code=args.law_code,
                persist_dir=args.persist_dir,
                chunks_dir=args.chunks_dir,
                provider=args.provider,
                top_k=args.top_k,
                flnos=flnos,
                chapter_prefix=args.chapter_prefix,
                min_score=args.min_score,
                base_dir=args.base_dir,
            )
        else:
            result = answer(
                args.query,
                law_code=args.law_code,
                persist_dir=args.persist_dir,
                provider=args.provider,
                top_k=args.top_k,
                flnos=flnos,
                chapter_prefix=args.chapter_prefix,
                min_score=args.min_score,
                base_dir=args.base_dir,
            )
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    if args.json:
        if args.retrieve_only:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(answer_to_json(result))
        return 0

    if args.retrieve_only:
        print(f"query: {result['query']}")
        print(f"refused: {result['refused']} ({result['reason']})")
        for hit in result["hits"]:
            flno = hit.get("metadata", {}).get("flno", "?")
            print(f"  [{hit['score']:.3f}] §{flno} {hit['chunk_id']}")
        return 0

    print(result["answer"])
    if result["citations"]:
        print("\n引用：")
        for c in result["citations"]:
            print(f"  §{c['flno']} — {c['source_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
