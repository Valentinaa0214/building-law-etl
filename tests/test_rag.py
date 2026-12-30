"""檢索、路由、問答與 HTTP API（全部離線）。"""

import json

import pytest

from rag import answer as answer_mod
from rag.answer import answer
from rag.bm25 import tokenize
from rag.chunk import chunk_law
from rag.copilot import ask
from rag.eval import evaluate_retrieval, evaluate_router, evaluate_verdicts
from rag.keywords import query_terms
from rag.retrieve import retrieve
from rag.router import classify_query


@pytest.fixture(scope="module")
def queries():
    with open("data/gold/rag_qa_gold_v1.json", encoding="utf-8") as f:
        return json.load(f)["queries"]


def test_scores_do_not_regress(queries):
    rag = [q for q in queries if q["route"] == "rag"]
    dev = evaluate_retrieval([q for q in rag if q["split"] == "dev"])
    test = evaluate_retrieval([q for q in rag if q["split"] == "test"])
    assert dev["hit_at_5"] >= 0.9
    assert test["hit_at_5"] >= 0.9
    assert evaluate_router(queries)["accuracy"] == 1.0
    assert evaluate_verdicts(queries)["accuracy"] == 1.0


def test_full_width_use_codes_match_half_width():
    assert tokenize("Ａ－１組")[0] == tokenize("A-1 組")[0] == "a-1"


def test_spoken_terms_map_to_legal_terms():
    assert "走廊" in query_terms("走道淨寬規定是什麼？")


@pytest.mark.parametrize("q", ["今天台北天氣如何？", "推薦好吃的餐廳", "所得稅怎麼報"])
def test_unrelated_question_is_refused(q):
    assert retrieve(q)["refused"]
    assert answer(q)["citations"] == []


def test_long_article_is_split(law):
    chunks = chunk_law(law, flnos=["1"], max_chars=800)
    assert len(chunks) > 1
    assert "subparagraph" in {c["chunk_type"] for c in chunks}
    assert len(chunk_law(law)) >= len(law["articles"])


@pytest.mark.parametrize("q, route", [
    ("走道淨寬規定是什麼？", "rag"),
    ("1500mm 走道寬度夠嗎？", "rule"),
    ("1500mm 走道夠嗎？依據哪一條？", "hybrid"),
])
def test_router(q, route):
    assert classify_query(q)["route"] == route


def test_compliance_question_without_data_is_not_guessed():
    r = ask("1500mm 走道夠嗎？")
    assert r["refused"] and r["reason"] == "missing_building_data"
    assert r["check"] is None


def test_hybrid_combines_verdict_and_articles():
    ctx = {"building_use": ["B-2"], "is_evacuation_floor": False, "evac_walking_distance_m": 35}
    r = ask("35 公尺逃生距離合格嗎？依據哪一條？", building=ctx)
    assert r["route"] == "hybrid"
    assert r["check"]["overall"] == "fail"
    assert r["citations"][0]["flno"] == "93"


def test_llm_citing_unsupplied_article_is_reported(monkeypatch):
    monkeypatch.setattr(answer_mod, "call_openai", lambda prompt: "依 [§92] 與 [§999] 規定…")
    r = answer("走道淨寬規定是什麼？", use_llm=True)
    assert r["generated_by"] == "llm"
    assert r["unsupported_citations"] == ["999"]


def test_llm_is_never_called_by_default(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setattr(answer_mod, "call_openai", lambda prompt: pytest.fail("不應呼叫 LLM"))
    assert answer("走道淨寬規定是什麼？")["generated_by"] == "excerpt"


# ---- HTTP API ----

@pytest.fixture(scope="module")
def client():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api_server import app

    return TestClient(app)


def test_api(client):
    assert client.get("/health").json() == {"status": "ok"}
    with open("examples/mall_violations.json", encoding="utf-8") as f:
        r = client.post("/v1/check", json=json.load(f))
    assert r.status_code == 200 and r.json()["overall"] == "fail"
    assert client.post("/v1/check", json={"building_use": ["Z-9"], "stair_count": 1}).status_code == 422
    assert client.post("/v1/retrieve", json={"query": "走道淨寬"}).json()["hits"][0]["flno"] == "92"
    assert client.post("/v1/ask", json={"query": "走道淨寬規定是什麼？"}).json()["route"] == "rag"
