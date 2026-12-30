"""BM25（中文字元 bigram）。不需要斷詞器、向量庫或 API。"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

_RE_LATIN = re.compile(r"[a-z]-?\d+|[a-z]+|\d+(?:\.\d+)?")
_RE_HAN = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    s = unicodedata.normalize("NFKC", text).lower()
    s = re.sub(r"[‐‑–—−]", "-", s)
    tokens = _RE_LATIN.findall(s)
    for run in _RE_HAN.findall(s):
        tokens += [run[i : i + 2] for i in range(len(run) - 1)] or [run]
    return tokens


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(d)) for d in docs]
        self.length = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.length) / max(len(docs), 1) or 1.0
        df = Counter(t for c in self.tf for t in c)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, terms: dict[str, float]) -> list[float]:
        """terms：詞 → 權重。"""
        out = []
        for tf, length in zip(self.tf, self.length, strict=True):
            norm = self.k1 * (1 - self.b + self.b * length / self.avg)
            out.append(sum(
                w * self.idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + norm)
                for t, w in terms.items() if t in tf
            ))
        return out

    def coverage(self, terms: dict[str, float], doc: int) -> float:
        """文件涵蓋了查詢多少比例的資訊量（以 IDF 加權；語料裡沒有的詞算最稀有）。"""
        rarest = math.log(1 + (len(self.tf) + 0.5) / 0.5)
        weight = {t: w * self.idf.get(t, rarest) for t, w in terms.items() if w == 1.0}
        total = sum(weight.values())
        return sum(v for t, v in weight.items() if t in self.tf[doc]) / total if total else 0.0
