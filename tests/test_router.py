"""Router 分類測試。"""

from rag.router import classify_query


def test_route_rag_explain():
    r = classify_query("走道淨寬規定是什麼？")
    assert r["route"] == "rag"


def test_route_rule_numeric():
    r = classify_query("1500mm 走道寬度夠嗎？")
    assert r["route"] == "rule"


def test_route_hybrid():
    r = classify_query("1500mm 走道夠嗎？依據哪一條？")
    assert r["route"] == "hybrid"


def test_route_rag_stair():
    r = classify_query("八層以上需要幾座直通樓梯？")
    assert r["route"] == "rag"
