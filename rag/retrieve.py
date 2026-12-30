"""query → top-k 條文 chunks。

mode：
- keyword   BM25，預設，不需要索引或 API
- semantic  向量檢索，需先跑 index_rag.py 並安裝 `pip install -e ".[rag]"`
- hybrid    兩者以 RRF 合併
"""

from __future__ import annotations

import functools
import json
import os
from typing import Any

from law_etl.pipeline import build_law

from .bm25 import BM25
from .chunk import chunk_law
from .index import embed_openai
from .keywords import query_terms, reciprocal_rank_fusion

DEFAULT_CHUNKS_DIR = "data/rag/chunks"
# 最相關的 chunk 至少要涵蓋查詢這個比例的資訊量，否則回答「找不到」
MIN_COVERAGE = 0.25


@functools.lru_cache(maxsize=8)
def load_corpus(
    law_code: str, chunks_dir: str = DEFAULT_CHUNKS_DIR, base_dir: str = "."
) -> tuple[list[dict], BM25]:
    """有 index_rag.py 產生的 chunks 就用；沒有則直接由條文即時切分。"""
    path = os.path.join(base_dir, chunks_dir, f"{law_code}.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            chunks = json.load(f)
    else:
        chunks = chunk_law(build_law(law_code, base_dir=base_dir)[0])
    return chunks, BM25([c["text"] for c in chunks])


def _semantic_ranking(
    query: str, *, law_code: str, persist_dir: str, provider: str, top_n: int
) -> list[str]:
    try:
        import chromadb
    except ImportError as exc:
        raise RuntimeError("語意檢索需要先執行 pip install -e \".[rag]\"") from exc

    client = chromadb.PersistentClient(path=persist_dir)
    if provider == "openai":
        collection = client.get_or_create_collection(name=law_code)
        raw = collection.query(query_embeddings=[embed_openai([query])[0]], n_results=top_n)
    elif provider == "local":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        collection = client.get_or_create_collection(
            name=law_code, embedding_function=DefaultEmbeddingFunction()
        )
        raw = collection.query(query_texts=[query], n_results=top_n)
    else:
        raise ValueError(f"未知 provider: {provider}")
    ids = raw["ids"][0]
    if not ids:
        raise RuntimeError("向量索引是空的，請先執行 index_rag.py")
    return ids


def retrieve(
    query: str,
    *,
    law_code: str = "D0070115",
    mode: str = "keyword",
    top_k: int = 5,
    provider: str = "local",
    persist_dir: str = "data/rag/chroma",
    chunks_dir: str = DEFAULT_CHUNKS_DIR,
    base_dir: str = ".",
) -> dict[str, Any]:
    if mode not in ("keyword", "semantic", "hybrid"):
        raise ValueError(f"未知 mode: {mode}")
    chunks, bm25 = load_corpus(law_code, chunks_dir, base_dir)
    by_id = {c["chunk_id"]: c for c in chunks}

    rankings: list[list[str]] = []
    coverage = 1.0
    if mode in ("keyword", "hybrid"):
        terms = query_terms(query)
        scores = bm25.scores(terms)
        order = sorted(range(len(chunks)), key=lambda i: (-scores[i], i))
        rankings.append([chunks[i]["chunk_id"] for i in order[: top_k * 8] if scores[i] > 0])
        coverage = bm25.coverage(terms, order[0]) if rankings[0] else 0.0
    if mode in ("semantic", "hybrid"):
        rankings.append(_semantic_ranking(
            query, law_code=law_code, persist_dir=os.path.join(base_dir, persist_dir),
            provider=provider, top_n=top_k * 8,
        ))

    fused = reciprocal_rank_fusion(rankings)
    hits = [
        {**by_id[cid], "score": score}
        for cid, score in sorted(fused.items(), key=lambda x: -x[1])
        if cid in by_id
    ][:top_k]

    reason = ""
    if not hits:
        reason = "no_hits"
    elif coverage < MIN_COVERAGE:
        reason = "low_confidence"
    return {
        "query": query,
        "law_code": law_code,
        "mode": mode,
        "hits": hits,
        "coverage": round(coverage, 3),
        "refused": bool(reason),
        "reason": reason,
    }
