"""RAG eval 測試。"""

import json
import os

import pytest

from law_etl.rule_engine import check, load_rules
from rag.eval import evaluate_retrieval, evaluate_router, evaluate_rule_compliance
from rag.index import index_law_json

GOLD_PATH = "data/gold/rag_qa_gold_v0.json"
LAW_JSON = "data/output/D0070115.json"
PERSIST_DIR = "data/rag/chroma_eval_test"


@pytest.fixture(scope="module")
def gold():
    with open(GOLD_PATH, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def eval_index(gold):
    if not os.path.isfile(LAW_JSON):
        pytest.skip(f"missing {LAW_JSON}")
    index_law_json(
        LAW_JSON,
        flnos=gold.get("default_flnos"),
        persist_dir=PERSIST_DIR,
        chunks_dir="data/rag/chunks_eval_test",
        provider="local",
        reset=True,
    )


def test_router_accuracy(gold):
    report = evaluate_router(gold["queries"])
    assert report["accuracy"] >= 0.8


def test_retrieval_recall(gold, eval_index):
    report = evaluate_retrieval(
        gold["queries"],
        law_code=gold["law_code"],
        persist_dir=PERSIST_DIR,
        provider="local",
        top_k=5,
        flnos=gold.get("default_flnos"),
        chapter_prefix="第四章",
        chunks_dir="data/rag/chunks_eval_test",
    )
    assert report["recall_at_k"] >= 0.85


def test_rule_check_rate(gold):
    rows = []
    for item in gold["queries"]:
        ctx = item.get("context")
        if not ctx:
            continue
        rr = check(ctx, load_rules())
        rows.append(
            {
                "id": item.get("id"),
                "violations": rr["violations"],
                "passes": rr["passes"],
            }
        )
    report = evaluate_rule_compliance(gold["queries"], rows)
    assert report["check_rate"] == 1.0
