"""retrieve + LLM → 帶引用的法規回答。"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import requests

from .index import _maybe_load_dotenv
from .retrieve import retrieve

logger = logging.getLogger("rag.answer")

PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "prompts",
    "rag_answer.md",
)
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"


def load_prompt_template() -> str:
    with open(PROMPT_PATH, encoding="utf-8") as f:
        return f.read()


def format_context(hits: list[dict[str, Any]]) -> str:
    blocks: list[str] = []
    for i, hit in enumerate(hits, start=1):
        meta = hit.get("metadata") or {}
        flno = meta.get("flno", "?")
        source_url = meta.get("source_url", "")
        blocks.append(
            f"### [{i}] §{flno}\n"
            f"來源：{source_url}\n\n"
            f"{hit.get('text', '')}"
        )
    return "\n\n---\n\n".join(blocks)


def format_citations(hits: list[dict[str, Any]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    citations: list[dict[str, str]] = []
    for hit in hits:
        meta = hit.get("metadata") or {}
        flno = str(meta.get("flno", ""))
        if not flno or flno in seen:
            continue
        seen.add(flno)
        citations.append(
            {
                "flno": flno,
                "law_name": str(meta.get("law_name", "")),
                "source_url": str(meta.get("source_url", "")),
                "chunk_id": str(hit.get("chunk_id", "")),
            }
        )
    return citations


def render_prompt(query: str, hits: list[dict[str, Any]]) -> str:
    tmpl = load_prompt_template()
    return (
        tmpl.replace("{{query}}", query)
        .replace("{{context}}", format_context(hits))
    )


def call_openai(prompt: str, *, model: str | None = None) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 未設定（可在 .env 填入）")

    model = model or os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)
    resp = requests.post(
        OPENAI_CHAT_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": "你是台灣建築法規助理，只根據提供的條文回答。",
                },
                {"role": "user", "content": prompt},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _answer_from_hits(query: str, hits: list[dict[str, Any]]) -> str:
    """無 LLM 時，直接整理 retrieval 結果。"""
    lines = [f"（離線模式）以下為與「{query}」最相關的條文摘要：", ""]
    for hit in hits[:3]:
        meta = hit.get("metadata") or {}
        flno = meta.get("flno", "?")
        body = hit.get("text", "").split("\n", 2)
        snippet = body[-1][:240] if body else hit.get("text", "")[:240]
        lines.append(f"[§{flno}] {snippet}")
    return "\n".join(lines)


def answer(
    query: str,
    *,
    law_code: str,
    persist_dir: str = "data/rag/chroma",
    provider: str = "openai",
    top_k: int = 5,
    flnos: list[str] | None = None,
    chapter_prefix: str = "",
    min_score: float = 0.25,
    base_dir: str = ".",
    model: str | None = None,
) -> dict[str, Any]:
    """完整 RAG 問答：retrieve → LLM → citations。"""
    _maybe_load_dotenv(base_dir)

    retrieval = retrieve(
        query,
        law_code=law_code,
        persist_dir=persist_dir,
        provider=provider,
        top_k=top_k,
        flnos=flnos,
        chapter_prefix=chapter_prefix,
        min_score=min_score,
        base_dir=base_dir,
    )

    if retrieval["refused"]:
        return {
            "query": query,
            "law_code": law_code,
            "answer": _refusal_message(retrieval["reason"]),
            "citations": [],
            "hits": retrieval["hits"],
            "refused": True,
            "reason": retrieval["reason"],
        }

    if not os.environ.get("OPENAI_API_KEY"):
        return {
            "query": query,
            "law_code": law_code,
            "answer": _answer_from_hits(query, retrieval["hits"]),
            "citations": format_citations(retrieval["hits"]),
            "hits": retrieval["hits"],
            "refused": False,
            "reason": "offline_no_llm",
        }

    prompt = render_prompt(query, retrieval["hits"])
    try:
        text = call_openai(prompt, model=model)
        reason = ""
    except Exception as exc:  # noqa: BLE001 — 離線 fallback
        logger.warning("LLM unavailable (%s); using retrieval fallback", exc)
        text = _answer_from_hits(query, retrieval["hits"])
        reason = "offline_llm_fallback"

    return {
        "query": query,
        "law_code": law_code,
        "answer": text,
        "citations": format_citations(retrieval["hits"]),
        "hits": retrieval["hits"],
        "refused": False,
        "reason": reason,
    }


def _refusal_message(reason: str) -> str:
    if reason == "low_confidence":
        return "依目前檢索到的條文無法確定，請改用更明確的條號或關鍵字再試。"
    return "找不到相關條文，請確認已建立 index 或調整查詢條件。"


def answer_to_json(result: dict[str, Any]) -> str:
    """供 CLI 輸出；hits 只保留摘要。"""
    slim = dict(result)
    slim["hits"] = [
        {
            "chunk_id": h["chunk_id"],
            "score": round(h["score"], 4),
            "flno": (h.get("metadata") or {}).get("flno", ""),
        }
        for h in result.get("hits", [])
    ]
    return json.dumps(slim, ensure_ascii=False, indent=2)
