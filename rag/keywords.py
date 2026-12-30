"""法規檢索：同義詞擴展、條號提示、關鍵字評分（零 API 成本）。"""

from __future__ import annotations

import re
from typing import Iterable

# 查詢同義詞（雙向擴展）
SYNONYMS: dict[str, list[str]] = {
    "走道": ["走廊", "通道"],
    "走廊": ["走道", "通道"],
    "出入口": ["出口", "入口", "門"],
    "出口": ["出入口", "逃生口"],
    "淨寬": ["寬度", "净寬", "淨宽度"],
    "寬度": ["淨寬", "净寬"],
    "淨高": ["高度", "高"],
    "高度": ["淨高"],
    "逃生": ["避難", "疏散"],
    "步行距離": ["逃生距離", "走行距離", "距離"],
    "樓梯": ["直通樓梯", "梯間"],
    "避難層": ["避難樓層"],
    "非避難層": ["一般樓層"],
    "坡度": ["斜度", "高低差"],
    "防火": ["防火避難", "消防"],
}

# 關鍵字 → 優先條號（MVP §90–95）
FLNO_HINTS: list[tuple[str, list[str]]] = [
    (r"走道|走廊|通道|淨寬", ["92"]),
    (r"出入口|出口|入口|淨高|門寬|門高", ["90", "91"]),
    (r"避難層.*出入口|直通樓梯.*出入口", ["90"]),
    (r"非避難|一般樓層.*出入口", ["91"]),
    (r"逃生|步行距離|走行距離|疏散距離", ["93"]),
    (r"樓梯|直通樓梯|幾座", ["95"]),
    (r"坡度|高低差|台階", ["92"]),
    (r"防火.*走廊|走廊.*防火", ["92"]),
    (r"B-2|B－2", ["93"]),
    (r"C類|Ｃ類", ["93"]),
]

RE_FLNO_CITE = re.compile(r"第?\s*(\d+(?:-\d+)?)\s*條")
RE_TOKEN = re.compile(r"[\u4e00-\u9fff]{2,}|[A-Za-z0-9]+(?:-\d+)?")


def expand_query(query: str) -> list[str]:
    """同義詞擴展 + 原查詢分詞。"""
    q = query.strip()
    terms = set(_tokenize(q))
    terms.add(q)

    for key, syns in SYNONYMS.items():
        if key in q:
            terms.add(key)
            terms.update(syns)

    for term in list(terms):
        for syn in SYNONYMS.get(term, []):
            terms.add(syn)
        for key, syns in SYNONYMS.items():
            if term in syns:
                terms.add(key)
                terms.update(syns)

    return [t for t in terms if len(t) >= 2]


def flno_hints(query: str) -> list[str]:
    """從查詢推斷優先條號。"""
    hinted: list[str] = []
    for pattern, flnos in FLNO_HINTS:
        if re.search(pattern, query):
            hinted.extend(flnos)
    m = RE_FLNO_CITE.search(query)
    if m:
        hinted.append(m.group(1))
    return list(dict.fromkeys(hinted))


def _tokenize(text: str) -> list[str]:
    return RE_TOKEN.findall(text)


def keyword_score(query: str, chunk: dict) -> float:
    """關鍵字匹配分數（越高越相關）。"""
    terms = expand_query(query)
    hay = chunk.get("text", "")
    meta = chunk
    score = 0.0

    for term in terms:
        if not term:
            continue
        count = hay.count(term)
        if count:
            score += count * min(len(term), 6)

    # 條號提示加權
    hints = flno_hints(query)
    flno = str(meta.get("flno", ""))
    if flno in hints:
        score += 12.0
        # 越靠前的 hint 加越多
        score += (len(hints) - hints.index(flno)) * 2

    # 查詢直接提到條號
    if flno and flno in query:
        score += 15.0

    # chunk_type：整條優先於碎片（解釋型問題）
    if meta.get("chunk_type") == "article":
        score += 1.5

    return score


def rank_keyword(
    query: str,
    chunks: list[dict],
    *,
    top_n: int,
) -> list[tuple[dict, float]]:
    scored = [(c, keyword_score(query, c)) for c in chunks]
    scored.sort(key=lambda x: (-x[1], x[0].get("chunk_id", "")))
    return [(c, s) for c, s in scored[:top_n] if s > 0]


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    *,
    k: int = 60,
) -> dict[str, float]:
    """RRF 合併多路排序（chunk_id → score）。"""
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return scores


def article_search_terms(article: dict, body: str) -> str:
    """供 chunk 嵌入的檢索關鍵詞行（提升 semantic）。"""
    terms: set[str] = set()
    for key in ("chapter", "section"):
        val = article.get(key) or ""
        terms.update(_tokenize(val))

    body_terms = _tokenize(body)
    for t in body_terms:
        if len(t) >= 2:
            terms.add(t)

    flno = article.get("flno", "")
    theme = {
        "90": ["避難層", "出入口", "淨寬", "淨高", "直通樓梯"],
        "91": ["非避難層", "出入口", "寬度"],
        "92": ["走道", "走廊", "淨寬", "坡度", "防火"],
        "93": ["逃生", "步行距離", "居室"],
        "95": ["樓梯", "直通樓梯", "八層"],
    }.get(flno, [])

    for _pattern, hint_flnos in FLNO_HINTS:
        if flno in hint_flnos:
            terms.update(theme)
            break
    if not terms:
        return ""
    return "關鍵詞：" + "、".join(sorted(terms)[:24])
