"""RAG retrieve / answer 測試。"""

import os

import pytest

from rag.answer import format_citations, render_prompt
from rag.index import index_law_json
from rag.retrieve import retrieve

LAW_JSON = "data/output/D0070115.json"
PERSIST_DIR = "data/rag/chroma_test"


@pytest.fixture(scope="module")
def local_index():
    if not os.path.isfile(LAW_JSON):
        pytest.skip(f"missing {LAW_JSON}")
    index_law_json(
        LAW_JSON,
        flnos=["90", "91", "92", "93", "95"],
        persist_dir=PERSIST_DIR,
        chunks_dir="data/rag/chunks_test",
        provider="local",
        reset=True,
    )
    return "D0070115"


def test_retrieve_corridor_width(local_index):
    result = retrieve(
        "走道淨寬規定",
        law_code=local_index,
        persist_dir=PERSIST_DIR,
        provider="local",
        top_k=5,
    )
    assert not result["refused"]
    flnos = {h["metadata"]["flno"] for h in result["hits"]}
    assert "92" in flnos


def test_retrieve_flno_filter(local_index):
    result = retrieve(
        "出口寬度",
        law_code=local_index,
        persist_dir=PERSIST_DIR,
        provider="local",
        flnos=["90"],
        top_k=3,
    )
    assert result["hits"]
    assert all(h["metadata"]["flno"] == "90" for h in result["hits"])


def test_render_prompt_includes_flno(local_index):
    result = retrieve(
        "樓梯規定",
        law_code=local_index,
        persist_dir=PERSIST_DIR,
        provider="local",
        top_k=2,
    )
    prompt = render_prompt("樓梯規定", result["hits"])
    assert "§" in prompt
    assert "參考條文" in prompt or "走" in prompt or "樓" in prompt


def test_format_citations_dedup():
    hits = [
        {
            "chunk_id": "D0070115:92:p1:s一",
            "metadata": {
                "flno": "92",
                "law_name": "建築技術規則建築設計施工編",
                "source_url": "https://example/92",
            },
        },
        {
            "chunk_id": "D0070115:92:p1:s二",
            "metadata": {
                "flno": "92",
                "law_name": "建築技術規則建築設計施工編",
                "source_url": "https://example/92",
            },
        },
    ]
    cites = format_citations(hits)
    assert len(cites) == 1
    assert cites[0]["flno"] == "92"
