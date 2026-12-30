"""RAG 評測：retrieval citation、router、可選 answer citation。"""

from __future__ import annotations

import re
from typing import Any

from .retrieve import retrieve
from .router import classify_query

RE_FLNO_IN_TEXT = re.compile(r"§\s*(\d+(?:-\d+)?)")


def _recall_at_k(expected: list[str], predicted: list[str], k: int) -> float:
    if not expected:
        return 1.0
    top = predicted[:k]
    hit = any(e in top for e in expected)
    return 1.0 if hit else 0.0


def _extract_flnos_from_answer(text: str) -> list[str]:
    return list(dict.fromkeys(RE_FLNO_IN_TEXT.findall(text or "")))


def evaluate_retrieval(
    gold_queries: list[dict[str, Any]],
    *,
    law_code: str,
    persist_dir: str,
    provider: str,
    top_k: int = 5,
    flnos: list[str] | None = None,
    chapter_prefix: str = "",
    chunks_dir: str = "data/rag/chunks",
    base_dir: str = ".",
) -> dict[str, Any]:
    rows = []
    recalls = []

    for item in gold_queries:
        q = item["query"]
        expected = [str(x) for x in item.get("expected_flnos", [])]
        result = retrieve(
            q,
            law_code=law_code,
            persist_dir=persist_dir,
            provider=provider,
            top_k=top_k,
            flnos=flnos or item.get("flnos"),
            chapter_prefix=chapter_prefix,
            chunks_dir=chunks_dir,
            base_dir=base_dir,
        )
        pred_flnos = [(h.get("metadata") or {}).get("flno", "") for h in result["hits"]]
        recall = _recall_at_k(expected, pred_flnos, top_k)
        recalls.append(recall)
        rows.append(
            {
                "id": item.get("id"),
                "query": q,
                "expected_flnos": expected,
                "predicted_flnos": pred_flnos[:top_k],
                "recall_at_k": recall,
                "refused": result["refused"],
            }
        )

    n = len(recalls) or 1
    return {
        "count": len(gold_queries),
        "top_k": top_k,
        "recall_at_k": sum(recalls) / n,
        "rows": rows,
    }


def evaluate_router(gold_queries: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    hits = 0
    total = 0

    for item in gold_queries:
        expected = item.get("route")
        if not expected:
            continue
        total += 1
        pred = classify_query(item["query"])["route"]
        ok = pred == expected
        if ok:
            hits += 1
        rows.append(
            {
                "id": item.get("id"),
                "query": item["query"],
                "expected_route": expected,
                "predicted_route": pred,
                "ok": ok,
            }
        )

    return {
        "count": total,
        "accuracy": hits / total if total else None,
        "rows": rows,
    }


def evaluate_answer_citations(
    gold_queries: list[dict[str, Any]],
    answers: list[dict[str, Any]],
) -> dict[str, Any]:
    by_id = {a.get("id"): a for a in answers if a.get("id")}
    rows = []
    hits = 0
    total = 0

    for item in gold_queries:
        if item.get("route") == "rule":
            continue
        qid = item.get("id")
        ans = by_id.get(qid)
        if not ans:
            continue
        total += 1
        expected = [str(x) for x in item.get("expected_flnos", [])]
        cited = _extract_flnos_from_answer(ans.get("answer", ""))
        cite_flnos = [str(c.get("flno", "")) for c in ans.get("citations", [])]
        merged = list(dict.fromkeys(cited + cite_flnos))
        ok = any(e in merged for e in expected)
        if ok:
            hits += 1
        rows.append(
            {
                "id": qid,
                "expected_flnos": expected,
                "predicted_flnos": merged,
                "ok": ok,
            }
        )

    return {
        "count": total,
        "citation_accuracy": hits / total if total else None,
        "rows": rows,
    }


def evaluate_rule_compliance(
    gold_queries: list[dict[str, Any]],
    rule_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """評估 rule route 案例是否有產生 pass/fail 判定。"""
    by_id = {r.get("id"): r for r in rule_results if r.get("id")}
    rows = []
    hits = 0
    total = 0

    for item in gold_queries:
        if item.get("route") not in {"rule", "hybrid"}:
            continue
        qid = item.get("id")
        row = by_id.get(qid)
        if not row:
            continue
        total += 1
        has_check = bool(row.get("violations") or row.get("passes"))
        if has_check:
            hits += 1
        rows.append({"id": qid, "has_check": has_check})

    return {
        "count": total,
        "check_rate": hits / total if total else None,
        "rows": rows,
    }
