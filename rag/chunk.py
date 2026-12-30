"""law JSON → 結構化 chunks（供 embedding / retrieval）。

粒度策略：
- 預設整條（article）
- 超過 max_chars → 拆成項（paragraph）
- 項仍過長 → 拆成款（subparagraph）
"""

from __future__ import annotations

from typing import Callable

from law_etl.rule_extract import article_plain_text

from .keywords import article_search_terms

DEFAULT_MAX_CHARS = 800


def _header(law: dict, article: dict) -> str:
    parts = [law["law_name"]]
    if article.get("chapter"):
        parts.append(article["chapter"])
    if article.get("section"):
        parts.append(article["section"])
    return " / ".join(parts)


def _para_text(para: dict) -> str:
    parts: list[str] = []
    if para.get("text"):
        parts.append(para["text"])
    for sub in para.get("subparagraphs", []):
        parts.append(f'{sub.get("label", "")}、{sub.get("text", "")}')
        for item in sub.get("items", []):
            parts.append(f'{item.get("label", "")}{item.get("text", "")}')
    return "\n".join(parts)


def _sub_text(sub: dict) -> str:
    parts = [f'{sub.get("label", "")}、{sub.get("text", "")}']
    for item in sub.get("items", []):
        parts.append(f'{item.get("label", "")}{item.get("text", "")}')
    return "\n".join(parts)


def _make_chunk(
    law: dict,
    article: dict,
    *,
    chunk_type: str,
    body: str,
    chunk_id: str,
    paragraph_no: int = 0,
    subparagraph_label: str = "",
) -> dict:
    header = _header(law, article)
    kw_line = article_search_terms(article, body)
    parts = [header, f"第{article['flno']}條"]
    if kw_line:
        parts.append(kw_line)
    parts.append(body)
    text = "\n".join(parts).strip()
    return {
        "chunk_id": chunk_id,
        "text": text,
        "law_code": law["law_code"],
        "law_name": law["law_name"],
        "flno": article["flno"],
        "chapter": article.get("chapter") or "",
        "section": article.get("section") or "",
        "source_url": article.get("source_url") or "",
        "amend_date": str(law.get("amend_date") or ""),
        "chunk_type": chunk_type,
        "paragraph_no": paragraph_no,
        "subparagraph_label": subparagraph_label,
        "article_hash": article.get("article_hash") or "",
    }


def _chunk_article(law: dict, article: dict, max_chars: int) -> list[dict]:
    law_code = law["law_code"]
    flno = article["flno"]
    full = article_plain_text(article)
    if len(full) <= max_chars:
        return [
            _make_chunk(
                law,
                article,
                chunk_type="article",
                body=full,
                chunk_id=f"{law_code}:{flno}",
            )
        ]

    chunks: list[dict] = []
    for para in article.get("paragraphs", []):
        pno = para.get("no", 0)
        ptext = _para_text(para)
        if len(ptext) <= max_chars:
            chunks.append(
                _make_chunk(
                    law,
                    article,
                    chunk_type="paragraph",
                    body=ptext,
                    chunk_id=f"{law_code}:{flno}:p{pno}",
                    paragraph_no=pno,
                )
            )
            continue

        if para.get("text"):
            chunks.append(
                _make_chunk(
                    law,
                    article,
                    chunk_type="paragraph",
                    body=para["text"],
                    chunk_id=f"{law_code}:{flno}:p{pno}",
                    paragraph_no=pno,
                )
            )

        for sub in para.get("subparagraphs", []):
            label = sub.get("label", "")
            stext = _sub_text(sub)
            chunks.append(
                _make_chunk(
                    law,
                    article,
                    chunk_type="subparagraph",
                    body=stext,
                    chunk_id=f"{law_code}:{flno}:p{pno}:s{label}",
                    paragraph_no=pno,
                    subparagraph_label=label,
                )
            )

    return chunks


def chunk_law(
    law: dict,
    *,
    flnos: list[str] | None = None,
    max_chars: int = DEFAULT_MAX_CHARS,
    article_filter: Callable[[dict], bool] | None = None,
) -> list[dict]:
    """將 normalized law JSON 切成 chunks。"""
    flno_set = set(flnos) if flnos else None
    chunks: list[dict] = []

    for article in law.get("articles", []):
        if flno_set is not None and article["flno"] not in flno_set:
            continue
        if article_filter is not None and not article_filter(article):
            continue
        chunks.extend(_chunk_article(law, article, max_chars))

    return chunks
