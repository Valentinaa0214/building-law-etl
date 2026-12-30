"""門檻抽取評測：以 (條文, 運算子, 數值, 單位) 計算 precision / recall / F1。"""

from __future__ import annotations

import re

from .grounding import article_text, is_verbatim
from .heuristic import _NUM, _UNIT, parse_number

_TO_SI = {"mm": ("m", 0.001), "cm": ("m", 0.01), "m": ("m", 1), "sqm": ("sqm", 1), "count": ("count", 1)}


def key_of(operator: str, value: float, unit: str) -> tuple:
    """單位統一為 m、sqm、count；其他單位（時效、流量…）回傳 None，不在任務範圍內。"""
    si, factor = _TO_SI.get(unit, (None, 1))
    return operator, round(float(value) * factor, 4), si


def _find(gold: dict[tuple, dict], key: tuple) -> tuple | None:
    """gold 標 == 代表條文沒寫明上下限，此時不比較運算子。"""
    if key in gold:
        return key
    loose = ("==", *key[1:])
    return loose if loose in gold else None


def naive_baseline(article: dict) -> list[dict]:
    """把每個「數字＋單位」都當成要求，方向只看「超過／以下／以內」。"""
    text = article_text(article)
    out = []
    for m in re.finditer(rf"({_NUM})({_UNIT})", text):
        value = parse_number(m.group(1))
        if value is None:
            continue
        around = text[max(0, m.start() - 6):m.start()] + text[m.end():m.end() + 2]
        op = "<=" if re.search("超過|大於|以下|以內", around) else ">="
        unit = {"公尺": "m", "公分": "cm", "平方公尺": "sqm"}.get(m.group(2), "count")
        out.append({"extractable": True, "operator": op, "threshold": value, "unit": unit,
                    "target": None, "source_quote": m.group(0)})
    return out


def score(split: dict, articles: dict[str, dict], extract) -> dict:
    """extract(article) → Rule Spec 草稿 list。"""
    tp = fp = fn = exact = 0
    target_ok = target_n = quotes_ok = quotes_n = out_of_scope = 0
    errors: list[dict] = []
    for item in split["articles"]:
        flno = item["article"]
        rules = [
            r for r in extract(articles[flno])
            if r.get("extractable") and isinstance(r.get("threshold"), (int, float))
        ]
        text = article_text(articles[flno])
        quotes_n += len(rules)
        quotes_ok += sum(is_verbatim(r.get("source_quote") or "", text) for r in rules)

        gold = {key_of(g["operator"], g["value"], g["unit"]): g for g in item["requirements"]}
        pred: dict[tuple, dict] = {}
        for r in rules:
            key = key_of(r.get("operator"), r["threshold"], r.get("unit"))
            if key[2] is None:
                out_of_scope += 1
                continue
            pred.setdefault(_find(gold, key) or key, r)

        hit = gold.keys() & pred.keys()
        tp += len(hit)
        fp += len(pred.keys() - gold.keys())
        fn += len(gold.keys() - pred.keys())
        exact += gold.keys() == pred.keys()
        for k in hit:
            if "target" in gold[k]:
                target_n += 1
                target_ok += gold[k]["target"] == pred[k].get("target")
        errors += [{"article": flno, "type": "missed", "key": list(k)} for k in gold.keys() - pred.keys()]
        errors += [{"article": flno, "type": "spurious", "key": list(k)} for k in pred.keys() - gold.keys()]

    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {
        "articles": len(split["articles"]),
        "gold": tp + fn,
        "predicted": tp + fp,
        "precision": round(p, 3),
        "recall": round(r, 3),
        "f1": round(2 * p * r / (p + r), 3) if p + r else 0.0,
        "article_exact_match": round(exact / len(split["articles"]), 3),
        "target_accuracy": round(target_ok / target_n, 3) if target_n else None,
        "verbatim_quote_rate": round(quotes_ok / quotes_n, 3) if quotes_n else None,
        "out_of_scope": out_of_scope,
        "errors": sorted(errors, key=lambda e: (e["article"], e["type"], str(e["key"]))),
    }


def agreement(first, second):
    """只保留兩種方法都抽到的門檻。"""

    def extract(article: dict) -> list[dict]:
        def keyed(rules: list[dict]) -> dict[tuple, dict]:
            return {
                key_of(r.get("operator"), r["threshold"], r.get("unit")): r
                for r in rules
                if r.get("extractable") and isinstance(r.get("threshold"), (int, float))
            }

        a, b = keyed(first(article)), keyed(second(article))
        return [r for k, r in a.items() if k in b]

    return extract
