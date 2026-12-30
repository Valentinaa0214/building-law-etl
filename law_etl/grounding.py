"""引文驗證：確認規則的 source_quote 逐字出自條文。

表格引文以「欄位｜欄位」表示，每一段都必須出現在同一個表格列。
比對前只去除空白，不做任何模糊比對。
"""

from __future__ import annotations

import re

from .tables import parse_tables, strip_tables


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def article_text(article: dict) -> str:
    parts: list[str] = []
    for para in article.get("paragraphs", []):
        if para.get("text"):
            parts.append(para["text"])
        for sub in para.get("subparagraphs", []):
            parts.append(f'{sub.get("label", "")}、{sub.get("text", "")}')
            for item in sub.get("items", []):
                parts.append(f'{item.get("label", "")}{item.get("text", "")}')
    return "\n".join(parts)


def is_verbatim(quote: str, text: str) -> bool:
    q = _squash(quote)
    if not q:
        return False
    if q in _squash(strip_tables(text)):
        return True
    cells = [c for c in q.split("｜") if c]
    return any(
        all(any(c in cell for cell in row) for c in cells) for row in parse_tables(text)
    )


def ungrounded_quotes(bundle: dict, law: dict) -> list[dict]:
    """回傳規則包裡找不到原文的引文；空 list 代表全部逐字吻合。"""
    texts = {a["flno"]: article_text(a) for a in law["articles"]}
    bad: list[dict] = []
    gate = bundle.get("applicability")
    if gate and not is_verbatim(gate["source_quote"], texts.get(gate["article"], "")):
        bad.append({"rule_id": "applicability", "quote": gate["source_quote"]})
    for r in bundle["rules"]:
        text = texts.get(r["article"], "")
        for quote in [r["source_quote"], *(a["source_quote"] for a in r["adjustments"])]:
            if not is_verbatim(quote, text):
                bad.append({"rule_id": r["rule_id"], "quote": quote})
    return bad
