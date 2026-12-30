"""query → top-k retrieval（Hybrid：semantic + keyword + RRF）。"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import chromadb

from .index import _maybe_load_dotenv, embed_openai
from .keywords import flno_hints, rank_keyword, reciprocal_rank_fusion

logger = logging.getLogger("rag.retrieve")

DEFAULT_TOP_K = 5
DEFAULT_MIN_SCORE = 0.08
DEFAULT_CHUNKS_DIR = "data/rag/chunks"
SEMANTIC_POOL_MULT = 8


def _distance_to_score(distance: float) -> float:
    return 1.0 / (1.0 + max(0.0, distance))


def get_collection(
    *,
    persist_dir: str,
    collection_name: str,
    provider: str = "openai",
):
    client = chromadb.PersistentClient(path=persist_dir)
    if provider == "local":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        ef = DefaultEmbeddingFunction()
        return client.get_or_create_collection(
            name=collection_name,
            embedding_function=ef,
        )
    if provider == "openai":
        return client.get_or_create_collection(name=collection_name)
    raise ValueError(f"未知 provider: {provider}")


def load_chunks(
    law_code: str,
    *,
    chunks_dir: str = DEFAULT_CHUNKS_DIR,
) -> list[dict]:
    path = os.path.join(chunks_dir, f"{law_code}.json")
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _filter_chunks(
    chunks: list[dict],
    *,
    flnos: list[str] | None,
    chapter_prefix: str,
) -> list[dict]:
    out = chunks
    if flnos:
        flno_set = set(flnos)
        out = [c for c in out if c.get("flno") in flno_set]
    if chapter_prefix:
        out = [
            c for c in out
            if (c.get("chapter") or "").startswith(chapter_prefix)
        ]
    return out


def _build_where(flnos: list[str] | None) -> dict[str, Any] | None:
    if not flnos:
        return None
    if len(flnos) == 1:
        return {"flno": flnos[0]}
    return {"flno": {"$in": flnos}}


def _rows_from_chroma(raw: dict[str, Any]) -> list[dict[str, Any]]:
    ids = raw.get("ids", [[]])[0]
    documents = raw.get("documents", [[]])[0]
    metadatas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0]

    rows: list[dict[str, Any]] = []
    for i, chunk_id in enumerate(ids):
        distance = float(distances[i]) if i < len(distances) else 1.0
        meta = metadatas[i] if i < len(metadatas) else {}
        rows.append(
            {
                "chunk_id": chunk_id,
                "text": documents[i] if i < len(documents) else "",
                "metadata": meta,
                "distance": distance,
                "score": _distance_to_score(distance),
                "flno": meta.get("flno", ""),
                "law_code": meta.get("law_code", ""),
                "law_name": meta.get("law_name", ""),
                "chapter": meta.get("chapter", ""),
                "section": meta.get("section", ""),
                "source_url": meta.get("source_url", ""),
                "chunk_type": meta.get("chunk_type", ""),
            }
        )
    return rows


def _chunk_by_id(chunks: list[dict]) -> dict[str, dict]:
    return {c["chunk_id"]: c for c in chunks}


def _hit_from_chunk(chunk: dict, score: float, *, method: str) -> dict[str, Any]:
    return {
        "chunk_id": chunk["chunk_id"],
        "text": chunk.get("text", ""),
        "metadata": {
            "law_code": chunk.get("law_code", ""),
            "law_name": chunk.get("law_name", ""),
            "flno": chunk.get("flno", ""),
            "chapter": chunk.get("chapter", ""),
            "section": chunk.get("section", ""),
            "source_url": chunk.get("source_url", ""),
            "amend_date": chunk.get("amend_date", ""),
            "chunk_type": chunk.get("chunk_type", ""),
            "paragraph_no": chunk.get("paragraph_no", 0),
            "subparagraph_label": chunk.get("subparagraph_label", ""),
            "article_hash": chunk.get("article_hash", ""),
        },
        "score": score,
        "method": method,
    }


def retrieve_semantic(
    query: str,
    *,
    law_code: str,
    persist_dir: str,
    provider: str,
    top_n: int,
    flnos: list[str] | None,
    base_dir: str,
) -> list[dict[str, Any]]:
    _maybe_load_dotenv(base_dir)
    collection = get_collection(
        persist_dir=persist_dir,
        collection_name=law_code,
        provider=provider,
    )
    where = _build_where(flnos)
    if provider == "openai":
        query_embedding = embed_openai([query])[0]
        raw = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_n,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
    else:
        raw = collection.query(
            query_texts=[query],
            n_results=top_n,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
    return _rows_from_chroma(raw)


def retrieve_hybrid(
    query: str,
    *,
    law_code: str,
    pool: list[dict],
    persist_dir: str,
    provider: str,
    top_k: int,
    flnos: list[str] | None,
    base_dir: str,
) -> list[dict[str, Any]]:
    pool_ids = {c["chunk_id"] for c in pool}
    n_sem = min(max(top_k * SEMANTIC_POOL_MULT, top_k), max(len(pool), top_k))

    semantic = retrieve_semantic(
        query,
        law_code=law_code,
        persist_dir=persist_dir,
        provider=provider,
        top_n=n_sem,
        flnos=flnos,
        base_dir=base_dir,
    )
    sem_ranked = [h["chunk_id"] for h in semantic if h["chunk_id"] in pool_ids]

    kw_ranked = [c["chunk_id"] for c, _ in rank_keyword(query, pool, top_n=n_sem)]

    # 條號提示：直接注入 hint 條文 chunks
    hint_ranked: list[str] = []
    hints = flno_hints(query)
    if hints:
        for flno in hints:
            for c in pool:
                if c.get("flno") == flno and c["chunk_id"] not in hint_ranked:
                    hint_ranked.append(c["chunk_id"])

    rrf = reciprocal_rank_fusion([hint_ranked, kw_ranked, sem_ranked])
    if not rrf:
        return []

    by_id = _chunk_by_id(pool)
    max_rrf = max(rrf.values()) or 1.0
    merged: list[dict[str, Any]] = []
    for chunk_id, rrf_score in sorted(rrf.items(), key=lambda x: -x[1]):
        chunk = by_id.get(chunk_id)
        if not chunk:
            continue
        norm = rrf_score / max_rrf
        merged.append(_hit_from_chunk(chunk, norm, method="hybrid"))

    return merged[:top_k]


def retrieve(
    query: str,
    *,
    law_code: str,
    persist_dir: str = "data/rag/chroma",
    chunks_dir: str = DEFAULT_CHUNKS_DIR,
    provider: str = "openai",
    top_k: int = DEFAULT_TOP_K,
    flnos: list[str] | None = None,
    chapter_prefix: str = "",
    min_score: float = DEFAULT_MIN_SCORE,
    base_dir: str = ".",
    mode: str = "hybrid",
) -> dict[str, Any]:
    """檢索相關條文 chunks。預設 hybrid（semantic + keyword + 條號提示）。"""
    _maybe_load_dotenv(base_dir)

    all_chunks = load_chunks(law_code, chunks_dir=chunks_dir)
    pool = _filter_chunks(all_chunks, flnos=flnos, chapter_prefix=chapter_prefix)

    if mode == "hybrid" and pool:
        hits = retrieve_hybrid(
            query,
            law_code=law_code,
            pool=pool,
            persist_dir=persist_dir,
            provider=provider,
            top_k=top_k,
            flnos=flnos,
            base_dir=base_dir,
        )
    else:
        n_fetch = top_k * 3 if chapter_prefix else top_k
        sem = retrieve_semantic(
            query,
            law_code=law_code,
            persist_dir=persist_dir,
            provider=provider,
            top_n=n_fetch,
            flnos=flnos,
            base_dir=base_dir,
        )
        if chapter_prefix:
            sem = [
                h for h in sem
                if (h.get("metadata", {}).get("chapter") or "").startswith(chapter_prefix)
            ]
        hits = sem[:top_k]

    refused = False
    reason = ""
    if not hits:
        refused = True
        reason = "no_hits"
    elif hits[0]["score"] < min_score:
        refused = True
        reason = "low_confidence"

    return {
        "query": query,
        "law_code": law_code,
        "hits": hits,
        "refused": refused,
        "reason": reason,
        "mode": mode,
    }
