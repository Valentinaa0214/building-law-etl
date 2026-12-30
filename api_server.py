#!/usr/bin/env python3
"""法規 RAG HTTP API（FastAPI）。

啟動：
  source .venv/bin/activate
  pip install -r requirements.txt
  uvicorn api_server:app --reload --port 8000

端點：
  GET  /health
  POST /v1/ask       — Hybrid（Router + Rule + RAG）
  POST /v1/retrieve  — 只檢索
  POST /v1/route     — 只路由分類
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from rag.answer import answer
from rag.copilot import ask
from rag.index import _maybe_load_dotenv
from rag.retrieve import retrieve
from rag.router import classify_query

app = FastAPI(
    title="Building Law RAG API",
    description="建築法規 Hybrid Copilot — RAG + Rule Engine",
    version="0.1.0",
)

_maybe_load_dotenv(".")


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, description="使用者問題")
    law_code: str = "D0070115"
    building_ir: dict[str, Any] | None = Field(
        default=None,
        description="Building IR 或 flat check context（rule/hybrid 用）",
    )
    provider: Literal["local", "openai", "auto"] = "local"
    top_k: int = Field(default=5, ge=1, le=20)
    flnos: list[str] | None = None
    chapter_prefix: str = "第四章"
    min_score: float = 0.08
    persist_dir: str = "data/rag/chroma"
    chunks_dir: str = "data/rag/chunks"
    force_route: Literal["rule", "rag", "hybrid"] | None = None


class RetrieveRequest(BaseModel):
    query: str = Field(..., min_length=1)
    law_code: str = "D0070115"
    provider: Literal["local", "openai", "auto"] = "local"
    top_k: int = Field(default=5, ge=1, le=20)
    flnos: list[str] | None = None
    chapter_prefix: str = ""
    min_score: float = 0.08
    persist_dir: str = "data/rag/chroma"
    chunks_dir: str = "data/rag/chunks"
    mode: Literal["hybrid", "semantic"] = "hybrid"


class RouteRequest(BaseModel):
    query: str = Field(..., min_length=1)


def _resolve_provider(provider: str) -> str:
    if provider == "auto":
        import os

        return "openai" if os.environ.get("OPENAI_API_KEY") else "local"
    return provider


def _slim_hits(hits: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "chunk_id": h.get("chunk_id"),
            "score": round(float(h.get("score", 0)), 4),
            "flno": (h.get("metadata") or {}).get("flno", ""),
            "source_url": (h.get("metadata") or {}).get("source_url", ""),
            "method": h.get("method", ""),
        }
        for h in hits
    ]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/route")
def route(req: RouteRequest) -> dict[str, Any]:
    return classify_query(req.query)


@app.post("/v1/retrieve")
def retrieve_api(req: RetrieveRequest) -> dict[str, Any]:
    try:
        result = retrieve(
            req.query,
            law_code=req.law_code,
            persist_dir=req.persist_dir,
            chunks_dir=req.chunks_dir,
            provider=_resolve_provider(req.provider),
            top_k=req.top_k,
            flnos=req.flnos,
            chapter_prefix=req.chapter_prefix,
            min_score=req.min_score,
            mode=req.mode,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return {
        "query": result["query"],
        "law_code": result["law_code"],
        "refused": result["refused"],
        "reason": result["reason"],
        "mode": result.get("mode"),
        "hits": _slim_hits(result["hits"]),
    }


@app.post("/v1/ask")
def ask_api(req: AskRequest) -> dict[str, Any]:
    try:
        if req.force_route == "rag":
            rag = answer(
                req.query,
                law_code=req.law_code,
                persist_dir=req.persist_dir,
                provider=_resolve_provider(req.provider),
                top_k=req.top_k,
                flnos=req.flnos,
                chapter_prefix=req.chapter_prefix,
                min_score=req.min_score,
            )
            return {
                "query": req.query,
                "law_code": req.law_code,
                "route": "rag",
                "answer": rag.get("answer", ""),
                "citations": rag.get("citations", []),
                "refused": rag.get("refused", False),
                "reason": rag.get("reason", ""),
                "rag_hits": _slim_hits(rag.get("hits", [])),
            }

        result = ask(
            req.query,
            law_code=req.law_code,
            building_ir=req.building_ir,
            persist_dir=req.persist_dir,
            provider=_resolve_provider(req.provider),
            top_k=req.top_k,
            flnos=req.flnos,
            chapter_prefix=req.chapter_prefix,
            min_score=req.min_score,
            force_route=req.force_route,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    out: dict[str, Any] = {
        "query": result["query"],
        "law_code": result["law_code"],
        "route": result["route"],
        "answer": result.get("answer", ""),
        "citations": result.get("citations", []),
        "refused": result.get("refused", False),
        "reason": result.get("reason", ""),
    }
    if result.get("rule_result"):
        out["rule_summary"] = {
            "violations": len(result["rule_result"]["violations"]),
            "passes": len(result["rule_result"]["passes"]),
        }
        out["violations"] = result["rule_result"]["violations"]
    if result.get("rag_result"):
        out["rag_hits"] = _slim_hits(result["rag_result"].get("hits", []))
    return out
