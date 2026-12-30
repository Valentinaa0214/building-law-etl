"""關鍵字檢索測試。"""

from rag.keywords import expand_query, flno_hints, keyword_score


def test_expand_query_walkway():
    terms = expand_query("走道淨寬")
    assert "走廊" in terms or "走道" in terms


def test_flno_hints_corridor():
    assert "92" in flno_hints("走道淨寬規定")


def test_flno_hints_stair():
    assert "95" in flno_hints("八層以上直通樓梯")


def test_keyword_score_prefers_hinted_flno():
    chunk92 = {
        "chunk_id": "D0070115:92",
        "flno": "92",
        "chunk_type": "article",
        "text": "建築技術規則\n第92條\n走廊寬度",
    }
    chunk1 = {
        "chunk_id": "D0070115:1",
        "flno": "1",
        "chunk_type": "article",
        "text": "建築技術規則\n第1條\n用詞定義",
    }
    s92 = keyword_score("走道淨寬規定", chunk92)
    s1 = keyword_score("走道淨寬規定", chunk1)
    assert s92 > s1
