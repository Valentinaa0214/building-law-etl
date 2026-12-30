"""RAG chunk 切分測試。"""

import json

from law_etl import config
from law_etl.normalize import normalize
from law_etl.segment import segment
from law_etl.rule_extract import article_plain_text
from rag.chunk import chunk_law

FIXTURE = open("data/fixtures/D0070115.txt", encoding="utf-8").read()


def _fixture_law():
    cfg = config.get_source("D0070115")
    meta = {**cfg, "fetch_date": "2026-01-01"}
    articles = segment(FIXTURE, part=cfg.get("part", ""))
    return normalize(meta, articles)


def test_chunk_mvp_articles():
    law = _fixture_law()
    chunks = chunk_law(law, flnos=["90", "91", "92", "93", "95"])
    assert len(chunks) >= 5
    flnos = {c["flno"] for c in chunks}
    assert flnos == {"90", "91", "92", "93", "95"}


def test_chunk_id_and_metadata():
    law = _fixture_law()
    chunks = chunk_law(law, flnos=["92"])
    assert len(chunks) >= 1
    c = chunks[0]
    assert c["chunk_id"] == "D0070115:92"
    assert c["law_code"] == "D0070115"
    assert c["chunk_type"] == "article"
    assert "第92條" in c["text"]
    assert "第四章" in c["text"]
    assert c["source_url"].startswith("https://law.moj.gov.tw/")


def test_long_article_splits_to_subparagraphs():
    with open("data/output/D0070115.json", encoding="utf-8") as f:
        law = json.load(f)
    article = next(a for a in law["articles"] if a["flno"] == "1")
    assert len(article_plain_text(article)) > 800

    chunks = chunk_law(law, flnos=["1"], max_chars=800)
    types = {c["chunk_type"] for c in chunks}
    assert "subparagraph" in types
    assert all(c["flno"] == "1" for c in chunks)
    assert len(chunks) > 1


def test_chunk_full_law_count():
    with open("data/output/D0070115.json", encoding="utf-8") as f:
        law = json.load(f)
    chunks = chunk_law(law)
    assert len(chunks) >= len(law["articles"])
