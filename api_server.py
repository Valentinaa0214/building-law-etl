#!/usr/bin/env python3
"""HTTP API（FastAPI）。

啟動：
    pip install -e ".[api]"
    uvicorn api_server:app --port 8000      # 文件在 http://localhost:8000/docs
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from law_etl.env import load_dotenv
from law_etl.rule_engine import InputError, check
from rag.copilot import ask
from rag.retrieve import retrieve

app = FastAPI(
    title="Building Law API",
    description="建築法規合規檢查與條文檢索。僅供展示，不構成法規審查意見。",
    version="1.0.0",
)
load_dotenv()


class AskRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    building: dict[str, Any] | None = Field(None, description="格式見 schemas/building_v1.json")
    route: Literal["rule", "rag", "hybrid"] | None = None
    use_llm: bool = False


class RetrieveRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(5, ge=1, le=20)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/check")
def check_api(building: dict[str, Any]) -> dict[str, Any]:
    """檢查整棟建築或單一構件，回傳違規、需人工確認與符合的項目。"""
    try:
        return check(building)
    except InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/v1/retrieve")
def retrieve_api(req: RetrieveRequest) -> dict[str, Any]:
    return retrieve(req.query, top_k=req.top_k)


@app.post("/v1/ask")
def ask_api(req: AskRequest) -> dict[str, Any]:
    try:
        return ask(req.query, building=req.building, force_route=req.route, use_llm=req.use_llm)
    except InputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
