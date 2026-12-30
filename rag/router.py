"""Query Router — 判斷走 Rule Engine、RAG 或 Hybrid。"""

from __future__ import annotations

import re
from typing import Any

RE_NUMERIC = re.compile(
    r"\d+(?:\.\d+)?\s*(?:mm|MM|公分|cm|m|M|公尺|米)"
)
RE_COMPLIANCE = re.compile(
    r"(夠嗎|夠不夠|合不合|是否符合|有沒有違|能否通過|是否合規|能不能過|合格嗎|可以嗎)"
)
RE_EXPLAIN = re.compile(
    r"(什麼是|如何|怎麼|定義|哪些|例外|說明|規定是什麼|有哪些|為何|為什麼|是指|需要幾|是多少|多少|上限|下限)"
)
RE_CITATION = re.compile(
    r"(依據|哪一條|哪條|引用|法源|條文|根據哪|依照哪)"
)
RE_TARGET_HINT = re.compile(
    r"(走道|走廊|出入口|出口|逃生|步行距離|樓梯|淨寬|淨高|寬度|高度)"
)

Route = str  # "rule" | "rag" | "hybrid"


def classify_query(query: str) -> dict[str, Any]:
    """Heuristic 路由分類（deterministic）。"""
    q = query.strip()
    has_numeric = bool(RE_NUMERIC.search(q))
    has_compliance = bool(RE_COMPLIANCE.search(q))
    has_explain = bool(RE_EXPLAIN.search(q))
    has_citation = bool(RE_CITATION.search(q))
    has_target = bool(RE_TARGET_HINT.search(q))

    signals = {
        "has_numeric": has_numeric,
        "has_compliance": has_compliance,
        "has_explain": has_explain,
        "has_citation": has_citation,
        "has_target": has_target,
    }

    if has_explain and not has_compliance:
        route = "rag"
    elif has_numeric and (has_compliance or has_citation):
        route: Route = "hybrid" if has_explain or has_citation else "rule"
    elif has_numeric and has_target and has_compliance:
        route = "rule"
    elif has_compliance and has_target:
        route = "rule"
    elif has_explain or has_citation or has_target:
        route = "rag"
    else:
        route = "rag"

    return {
        "query": q,
        "route": route,
        "signals": signals,
        "needs_building_ir": route in {"rule", "hybrid"},
    }
