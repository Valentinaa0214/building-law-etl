#!/usr/bin/env python3
"""建立向量索引（選用；預設的 BM25 檢索不需要這一步）。

需要 pip install -e ".[rag]"。

用法：
  python index_rag.py --law-json data/output/D0070115.json
  python index_rag.py --law-json data/output/D0070115.json --flnos 90,91,92,93,95
  python index_rag.py --law-json data/output/D0070115.json --provider local
  python index_rag.py --law-json data/output/D0070115.json --chunks-only
"""

from __future__ import annotations

import argparse
import logging
import sys

from rag.index import index_law_json


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="法規條文 chunk + vector index")
    p.add_argument("--law-json", required=True, help="ETL 輸出的 normalized law JSON")
    p.add_argument("--flnos", default="", help="逗號分隔 flno；空則全部")
    p.add_argument("--chapter-prefix", default="", help="只 index chapter 以此開頭的條文")
    p.add_argument("--max-chars", type=int, default=800, help="chunk 字元上限（預設 800）")
    p.add_argument("--persist-dir", default="data/rag/chroma", help="Chroma 持久化目錄")
    p.add_argument("--chunks-dir", default="data/rag/chunks", help="chunks JSON 輸出目錄")
    p.add_argument("--provider", default="auto", choices=["auto", "openai", "local"])
    p.add_argument("--reset", action="store_true", help="刪除既有 collection 後重建")
    p.add_argument("--chunks-only", action="store_true", help="只輸出 chunks JSON，不建 index")
    p.add_argument("--base-dir", default=".", help="專案根目錄（讀 .env）")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    flnos = [x.strip() for x in args.flnos.split(",") if x.strip()] or None

    try:
        result = index_law_json(
            args.law_json,
            base_dir=args.base_dir,
            flnos=flnos,
            chapter_prefix=args.chapter_prefix,
            max_chars=args.max_chars,
            persist_dir=args.persist_dir,
            chunks_dir=args.chunks_dir,
            provider=args.provider,
            reset=args.reset,
            chunks_only=args.chunks_only,
        )
    except Exception as exc:
        logging.error("%s", exc)
        return 1

    if result["status"] == "chunks_only":
        print(
            f"{result['law_code']} chunks={result['chunk_count']} "
            f"-> {result['chunks_path']}"
        )
    else:
        by_type = ", ".join(f"{k}={v}" for k, v in sorted(result["by_type"].items()))
        print(
            f"{result['law_code']} indexed={result['count']} ({by_type}) "
            f"provider={result['provider']} "
            f"-> {result['persist_dir']}/{result['collection']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
