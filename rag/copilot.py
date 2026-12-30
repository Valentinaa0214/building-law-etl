"""Hybrid Copilot — Router + Rule Engine + RAG 統一編排。"""

from __future__ import annotations

import json
from typing import Any

from law_etl.rule_engine import check, load_rules

from .answer import answer
from .index import _maybe_load_dotenv
from .router import classify_query

MVP_FLNOS = ["90", "91", "92", "93", "95"]


def _format_rule_result(result: dict[str, Any]) -> str:
    if result["violations"]:
        lines = ["合規檢查結果：未通過"]
        for v in result["violations"]:
            cite = v["citation"]
            lines.append(
                f"- {v['message']} [{cite['article']}] "
                f"({cite['source_url']})"
            )
        return "\n".join(lines)

    if result["passes"]:
        lines = ["合規檢查結果：通過"]
        for p in result["passes"][:5]:
            cite = p["citation"]
            lines.append(
                f"- {p['target']} {p['actual']}{p['unit']} "
                f"符合 {p['operator']} {p['threshold']}{p['unit']} "
                f"[§{cite['article']}]"
            )
        return "\n".join(lines)

    return "合規檢查：無 applicable 規則（可能缺少 Building IR 欄位或 scope 不符）。"


def _merge_citations(*groups: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    out: list[dict[str, str]] = []
    for group in groups:
        for c in group:
            flno = c.get("flno") or c.get("article", "")
            if not flno or flno in seen:
                continue
            seen.add(flno)
            out.append(c)
    return out


def ask(
    query: str,
    *,
    law_code: str = "D0070115",
    building_ir: dict[str, Any] | None = None,
    rules_path: str | None = None,
    persist_dir: str = "data/rag/chroma",
    provider: str = "openai",
    top_k: int = 5,
    flnos: list[str] | None = None,
    chapter_prefix: str = "第四章",
    min_score: float = 0.25,
    base_dir: str = ".",
    force_route: str | None = None,
) -> dict[str, Any]:
    """Hybrid 問答：自動路由 → Rule / RAG / 兩者合併。"""
    _maybe_load_dotenv(base_dir)

    routing = classify_query(query)
    route = force_route or routing["route"]
    flnos = flnos or MVP_FLNOS

    result: dict[str, Any] = {
        "query": query,
        "law_code": law_code,
        "route": route,
        "routing": routing,
        "answer": "",
        "citations": [],
        "rule_result": None,
        "rag_result": None,
    }

    if route in {"rule", "hybrid"}:
        if building_ir is None:
            result["answer"] = (
                "此問題需要 Building IR 才能做數值合規判定。"
                "請提供 --context-json 或改用解釋型問法。"
            )
            result["refused"] = True
            result["reason"] = "missing_building_ir"
            if route == "rule":
                return result
        else:
            rules = load_rules(rules_path) if rules_path else load_rules()
            rule_result = check(building_ir, rules)
            result["rule_result"] = rule_result

    if route in {"rag", "hybrid"}:
        rag_result = answer(
            query,
            law_code=law_code,
            persist_dir=persist_dir,
            provider=provider,
            top_k=top_k,
            flnos=flnos,
            chapter_prefix=chapter_prefix,
            min_score=min_score,
            base_dir=base_dir,
        )
        result["rag_result"] = {
            "answer": rag_result.get("answer", ""),
            "citations": rag_result.get("citations", []),
            "refused": rag_result.get("refused", False),
            "reason": rag_result.get("reason", ""),
            "hits": rag_result.get("hits", []),
        }

    parts: list[str] = []
    citations: list[dict[str, str]] = []

    if result.get("rule_result"):
        parts.append(_format_rule_result(result["rule_result"]))
        for v in result["rule_result"]["violations"] + result["rule_result"]["passes"]:
            c = v["citation"]
            citations.append(
                {
                    "flno": c["article"],
                    "law_name": c["law_name"],
                    "source_url": c["source_url"],
                    "chunk_id": f"rule:{v['rule_id']}",
                }
            )

    if result.get("rag_result") and not result["rag_result"].get("refused"):
        if parts:
            parts.append("")
            parts.append("---")
            parts.append("")
        parts.append(result["rag_result"]["answer"])
        citations = _merge_citations(citations, result["rag_result"]["citations"])

    if parts:
        result["answer"] = "\n".join(parts)
        result["citations"] = citations
        result["refused"] = False
        result["reason"] = ""
    elif result.get("rag_result"):
        result["answer"] = result["rag_result"]["answer"]
        result["citations"] = result["rag_result"]["citations"]
        result["refused"] = result["rag_result"]["refused"]
        result["reason"] = result["rag_result"]["reason"]

    return result


def ask_to_json(result: dict[str, Any]) -> str:
    slim = {
        "query": result["query"],
        "route": result["route"],
        "answer": result["answer"],
        "citations": result["citations"],
        "refused": result.get("refused", False),
        "reason": result.get("reason", ""),
    }
    if result.get("rule_result"):
        slim["rule_summary"] = {
            "violations": len(result["rule_result"]["violations"]),
            "passes": len(result["rule_result"]["passes"]),
        }
    if result.get("rag_result"):
        slim["rag_hits"] = [
            {
                "chunk_id": h["chunk_id"],
                "score": round(h["score"], 4),
                "flno": (h.get("metadata") or {}).get("flno", ""),
            }
            for h in result["rag_result"].get("hits", [])
        ]
    return json.dumps(slim, ensure_ascii=False, indent=2)
