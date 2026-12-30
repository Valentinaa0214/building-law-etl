#!/usr/bin/env python3
"""Hybrid Copilot CLI — Router + Rule Engine + RAG。

用法：
  python ask.py --query "走道淨寬規定是什麼？" --provider local
  python ask.py --query "1500mm 走道夠嗎？" --context-json '{"corridor_width_mm":1500,"corridor_both_sides_habitable":false}'
  python ask.py --query "1500mm 走道夠嗎？依據哪一條？" --context-json '...' --provider local
  python ask.py --query "..." --force-route rag
"""

from __future__ import annotations

import argparse
import json
import logging
import sys

from rag.copilot import ask, ask_to_json


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Hybrid 法規 Copilot")
    p.add_argument("--query", required=True, help="使用者問題")
    p.add_argument("--law-code", default="D0070115")
    p.add_argument("--context-json", default="", help="Building IR 或 flat check context JSON")
    p.add_argument("--rules-path", default="", help="規則包 JSON（預設 MVP active）")
    p.add_argument("--flnos", default="", help="RAG 條文篩選（預設 MVP §90–95）")
    p.add_argument("--chapter-prefix", default="第四章")
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--min-score", type=float, default=0.25)
    p.add_argument("--persist-dir", default="data/rag/chroma")
    p.add_argument("--provider", default="openai", choices=["openai", "local"])
    p.add_argument("--force-route", default="", choices=["", "rule", "rag", "hybrid"])
    p.add_argument("--json", action="store_true")
    p.add_argument("--base-dir", default=".")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    building_ir = None
    if args.context_json:
        building_ir = json.loads(args.context_json)

    flnos = [x.strip() for x in args.flnos.split(",") if x.strip()] or None

    try:
        result = ask(
            args.query,
            law_code=args.law_code,
            building_ir=building_ir,
            rules_path=args.rules_path or None,
            persist_dir=args.persist_dir,
            provider=args.provider,
            top_k=args.top_k,
            flnos=flnos,
            chapter_prefix=args.chapter_prefix,
            min_score=args.min_score,
            base_dir=args.base_dir,
            force_route=args.force_route or None,
        )
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    if args.json:
        print(ask_to_json(result))
        return 0

    print(f"[route: {result['route']}]")
    print(result["answer"])
    if result.get("citations"):
        print("\n引用：")
        for c in result["citations"]:
            print(f"  §{c.get('flno', c.get('article', '?'))} — {c.get('source_url', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
