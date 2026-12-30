"""查詢前處理：把口語說法補上法條用語。

只做詞彙對應，不把關鍵字寫死成條號，否則只會對評測題有效。
"""

from __future__ import annotations

import re

from .bm25 import tokenize

# 口語 → 法條用語（長詞在前，先替換）
FORMAL_TERMS: list[tuple[str, str]] = [
    ("逃生距離", "步行距離"),
    ("走道", "走廊"),
    ("淨寬", "寬度"),
    ("逃生", "避難"),
    ("平台", "平臺"),
    ("欄杆", "欄桿"),
    ("升降機", "昇降機"),
    ("電梯", "昇降機"),
]
ORIGINAL_WEIGHT = 0.5

# 問句本身的用詞，不帶檢索資訊
_RE_QUESTION = re.compile(
    r"規定|是什麼|有什麼|什麼|多少|如何|哪些|哪裡|哪一條|依據|情況|最少|最小|至少|不得|需要|應該|可以|夠嗎|嗎|呢|是否|的"
)


def query_terms(query: str) -> dict[str, float]:
    """詞 → 權重。換成法條用語後的詞為主，原本的說法保留較低權重。"""
    formal = query
    for spoken, legal in FORMAL_TERMS:
        formal = formal.replace(spoken, legal)
    terms = {t: 1.0 for t in tokenize(_RE_QUESTION.sub(" ", formal))}
    for t in tokenize(_RE_QUESTION.sub(" ", query)):
        terms.setdefault(t, ORIGINAL_WEIGHT)
    return terms


def reciprocal_rank_fusion(ranked_lists: list[list[str]], *, k: int = 60) -> dict[str, float]:
    """RRF 合併多路排序（chunk_id → score）。"""
    scores: dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, chunk_id in enumerate(ranked, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return scores
