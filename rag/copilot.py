"""統一入口：依問題類型走 Rule Engine、條文檢索或兩者。"""

from __future__ import annotations

from typing import Any

from law_etl.rule_engine import check

from .answer import answer
from .router import classify_query

_TITLE = {
    "fail": "檢查結果：有違規",
    "needs_review": "檢查結果：資料不足，需人工確認",
    "pass": "檢查結果：符合",
    "not_applicable": "檢查結果：沒有適用的規則，或缺少可檢查的數值",
}


def format_check(result: dict[str, Any]) -> str:
    lines = [_TITLE[result["overall"]]]
    for r in result["violations"] + result["needs_review"] + result["passes"]:
        lines.append(f"- {r['title']}：{r['message']} [§{r['citation']['article']}]")
    return "\n".join(lines)


def ask(
    query: str,
    *,
    building: dict[str, Any] | None = None,
    force_route: str | None = None,
    use_llm: bool = False,
    **retrieval: Any,
) -> dict[str, Any]:
    routing = classify_query(query)
    route = force_route or routing["route"]
    out: dict[str, Any] = {
        "query": query, "route": route, "answer": "", "citations": [],
        "refused": False, "reason": "", "check": None,
    }
    parts: list[str] = []
    cites: dict[str, dict] = {}

    if route in ("rule", "hybrid"):
        if building is None:
            # 不從問句猜數值；沒有結構化資料就不做合規判定
            out.update(refused=True, reason="missing_building_data")
            parts.append("要判定是否合規，需要提供建築資料（樓層、用途、尺寸等）。以下是相關條文。")
            route = "rag"
        else:
            result = check(building)
            out["check"] = result
            parts.append(format_check(result))
            for r in result["violations"] + result["needs_review"] + result["passes"]:
                c = r["citation"]
                cites.setdefault(c["article"], {
                    "flno": c["article"], "law_name": c["law_name"], "source_url": c["source_url"],
                })

    if route in ("rag", "hybrid"):
        a = answer(query, use_llm=use_llm, **retrieval)
        parts.append(a["answer"])
        for c in a["citations"]:
            cites.setdefault(c["flno"], c)
        if a["refused"] and not out["check"]:
            out.update(refused=True, reason=out["reason"] or a["reason"])

    out["answer"] = "\n\n".join(parts)
    out["citations"] = list(cites.values())
    return out
