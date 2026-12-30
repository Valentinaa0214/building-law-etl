#!/usr/bin/env python3
"""法規問答 CLI。

用法：
    python ask.py "走道淨寬規定是什麼？"
    python ask.py "這棟商場的出入口合格嗎？依據哪一條？" --building examples/mall_violations.json
    python ask.py "走道淨寬規定是什麼？" --llm      # 需要 OPENAI_API_KEY
"""

from __future__ import annotations

import argparse
import json
import sys

from law_etl.env import load_dotenv
from law_etl.rule_engine import InputError
from rag.copilot import ask


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="建築法規問答")
    p.add_argument("query")
    p.add_argument("--building", default="", help="建築 JSON 路徑（合規問題需要）")
    p.add_argument("--route", default=None, choices=["rule", "rag", "hybrid"], help="略過自動分類")
    p.add_argument("--mode", default="keyword", choices=["keyword", "semantic", "hybrid"])
    p.add_argument("--provider", default="local", choices=["local", "openai"], help="語意檢索的 embedding")
    p.add_argument("--llm", action="store_true", help="用 OpenAI 整理回答")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    load_dotenv()

    try:
        building = None
        if args.building:
            with open(args.building, encoding="utf-8") as f:
                building = json.load(f)
        r = ask(args.query, building=building, force_route=args.route, use_llm=args.llm,
                mode=args.mode, provider=args.provider)
    except (OSError, ValueError, RuntimeError, InputError) as exc:
        print(f"錯誤：{exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    print(r["answer"])
    if r["citations"]:
        print("\n出處：")
        for c in r["citations"]:
            print(f"  §{c['flno']}  {c['source_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
