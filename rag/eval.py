"""檢索與路由評測。"""

from __future__ import annotations

from typing import Any

from law_etl.rule_engine import check

from .retrieve import retrieve
from .router import classify_query


def evaluate_retrieval(queries: list[dict[str, Any]], **retrieval: Any) -> dict[str, Any]:
    """對整部法規檢索，正確條文的最佳名次。"""
    rows = []
    for q in queries:
        r = retrieve(q["query"], top_k=10, **retrieval)
        hits = [] if r["refused"] else r["hits"]  # 該答卻拒答，算沒找到
        flnos = list(dict.fromkeys(h["flno"] for h in hits))
        ranks = [flnos.index(f) + 1 for f in q["expected_flnos"] if f in flnos]
        rows.append({"id": q["id"], "rank": min(ranks, default=None), "top": flnos[:5]})
    n = len(rows)
    ranks = [r["rank"] for r in rows]
    return {
        "count": n,
        "hit_at_1": round(sum(r == 1 for r in ranks) / n, 3),
        "hit_at_5": round(sum(bool(r) and r <= 5 for r in ranks) / n, 3),
        "mrr_at_10": round(sum(1 / r for r in ranks if r) / n, 3),
        "rows": rows,
    }


def evaluate_router(queries: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [
        {"id": q["id"], "expected": q["route"], "predicted": classify_query(q["query"])["route"]}
        for q in queries if q.get("route")
    ]
    ok = sum(r["expected"] == r["predicted"] for r in rows)
    return {"count": len(rows), "accuracy": round(ok / len(rows), 3), "rows": rows}


def evaluate_verdicts(queries: list[dict[str, Any]]) -> dict[str, Any]:
    """合規題：引擎結論是否等於標註結論（不是只看有沒有輸出）。"""
    rows = [
        {"id": q["id"], "expected": q["expected_verdict"], "predicted": check(q["context"])["overall"]}
        for q in queries if q.get("context")
    ]
    ok = sum(r["expected"] == r["predicted"] for r in rows)
    return {"count": len(rows), "accuracy": round(ok / len(rows), 3), "rows": rows}
