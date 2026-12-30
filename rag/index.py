"""chunk → embedding → Chroma vector index。"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import requests

from .chunk import chunk_law

logger = logging.getLogger("rag.index")

OPENAI_EMBED_URL = "https://api.openai.com/v1/embeddings"
DEFAULT_EMBED_MODEL = "text-embedding-3-small"
EMBED_BATCH_SIZE = 100


def load_dotenv(base_dir: str = ".") -> None:
    env_path = os.path.join(base_dir, ".env")
    if not os.path.isfile(env_path):
        return
    with open(env_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def _chunk_metadata(chunk: dict) -> dict[str, str | int]:
    """Chroma metadata 只接受 scalar。"""
    return {
        "law_code": chunk["law_code"],
        "law_name": chunk["law_name"],
        "flno": chunk["flno"],
        "chapter": chunk["chapter"],
        "section": chunk["section"],
        "source_url": chunk["source_url"],
        "amend_date": chunk["amend_date"],
        "chunk_type": chunk["chunk_type"],
        "paragraph_no": int(chunk.get("paragraph_no") or 0),
        "subparagraph_label": chunk.get("subparagraph_label") or "",
        "article_hash": chunk["article_hash"],
    }


def embed_openai(texts: list[str], *, model: str | None = None) -> list[list[float]]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 未設定（可在 .env 填入）")

    model = model or os.environ.get("OPENAI_EMBED_MODEL", DEFAULT_EMBED_MODEL)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    all_embeddings: list[list[float]] = []

    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i : i + EMBED_BATCH_SIZE]
        resp = requests.post(
            OPENAI_EMBED_URL,
            headers=headers,
            json={"model": model, "input": batch},
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        data.sort(key=lambda row: row["index"])
        all_embeddings.extend(row["embedding"] for row in data)

    return all_embeddings


def write_chunks_json(chunks: list[dict], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)


def resolve_provider(provider: str, base_dir: str = ".") -> str:
    """auto：有 OPENAI_API_KEY 用 openai embedding，否則 local。"""
    load_dotenv(base_dir)
    if provider == "auto":
        return "openai" if os.environ.get("OPENAI_API_KEY") else "local"
    return provider


def build_index(
    chunks: list[dict],
    *,
    persist_dir: str,
    collection_name: str,
    provider: str = "openai",
    reset: bool = False,
) -> dict[str, Any]:
    """寫入 Chroma persistent index，回傳摘要統計。"""
    import chromadb  # 選用依賴，只有語意檢索才需要

    os.makedirs(persist_dir, exist_ok=True)
    client = chromadb.PersistentClient(path=persist_dir)

    if reset:
        try:
            client.delete_collection(collection_name)
        except chromadb.errors.NotFoundError:
            pass

    ids = [c["chunk_id"] for c in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [_chunk_metadata(c) for c in chunks]

    if provider == "openai":
        embeddings = embed_openai(documents)
        collection = client.get_or_create_collection(name=collection_name)
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
    elif provider == "local":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        ef = DefaultEmbeddingFunction()
        collection = client.get_or_create_collection(
            name=collection_name,
            embedding_function=ef,
        )
        collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
        )
    else:
        raise ValueError(f"未知 provider: {provider}")

    by_type: dict[str, int] = {}
    for c in chunks:
        by_type[c["chunk_type"]] = by_type.get(c["chunk_type"], 0) + 1

    return {
        "collection": collection_name,
        "persist_dir": persist_dir,
        "provider": provider,
        "count": len(chunks),
        "by_type": by_type,
    }


def index_law_json(
    law_json_path: str,
    *,
    base_dir: str = ".",
    flnos: list[str] | None = None,
    chapter_prefix: str = "",
    max_chars: int = 800,
    persist_dir: str = "data/rag/chroma",
    chunks_dir: str = "data/rag/chunks",
    provider: str = "auto",
    reset: bool = False,
    chunks_only: bool = False,
) -> dict[str, Any]:
    load_dotenv(base_dir)
    provider = resolve_provider(provider, base_dir)

    with open(law_json_path, encoding="utf-8") as f:
        law = json.load(f)

    def chapter_filter(article: dict) -> bool:
        if not chapter_prefix:
            return True
        return (article.get("chapter") or "").startswith(chapter_prefix)

    chunks = chunk_law(
        law,
        flnos=flnos,
        max_chars=max_chars,
        article_filter=chapter_filter if chapter_prefix else None,
    )

    chunks_path = os.path.join(chunks_dir, f"{law['law_code']}.json")
    write_chunks_json(chunks, chunks_path)

    result: dict[str, Any] = {
        "law_code": law["law_code"],
        "chunks_path": chunks_path,
        "chunk_count": len(chunks),
    }

    if chunks_only:
        result["status"] = "chunks_only"
        return result

    summary = build_index(
        chunks,
        persist_dir=persist_dir,
        collection_name=law["law_code"],
        provider=provider,
        reset=reset,
    )
    result.update(summary)
    result["status"] = "indexed"
    return result
