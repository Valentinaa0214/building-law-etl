"""條文 → Rule Spec v0 草稿。

providers：
- heuristic：規則式 baseline，離線、可重現（見 heuristic.py）
- openai：LLM 抽取，需要 OPENAI_API_KEY

兩者產出的都只是草稿，要經過人工覆核並寫成可執行規則（rule_v1.json）後才會進引擎。
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from typing import Any

from .grounding import article_text, is_verbatim
from .heuristic import extract_requirements
from .rule_schema import validate_rule

PROMPT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "prompts", "extract_rule_spec.md"
)
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"

_RE_DELETED = re.compile(r"^（刪除）$|本條刪除")

# 供 rag 等模組使用的舊名稱
article_plain_text = article_text


def render_prompt(law: dict, article: dict) -> str:
    with open(PROMPT_PATH, encoding="utf-8") as f:
        tmpl = f.read()
    return (
        tmpl.replace("{{law_code}}", law["law_code"])
        .replace("{{law_name}}", law["law_name"])
        .replace("{{version}}", str(law.get("amend_date") or ""))
        .replace("{{flno}}", article["flno"])
        .replace("{{chapter}}", article.get("chapter") or "")
        .replace("{{section}}", article.get("section") or "")
        .replace("{{article_text}}", article_text(article))
    )


def _draft(law: dict, article: dict, **fields) -> dict:
    rule = {
        "rule_id": f"BTR-DRAFT-{article['flno']}",
        "law_code": law["law_code"],
        "law_name": law["law_name"],
        "article": article["flno"],
        "article_ref": None,
        "version": law.get("amend_date"),
        "extractable": False,
        "scope": {"building_use": [], "conditions": []},
        "target": None,
        "operator": None,
        "threshold": None,
        "unit": None,
        "severity": "high",
        "exceptions": [],
        "evidence_required": [],
        "source_quote": "",
        "confidence": 0.0,
        "uncertain_fields": [],
        "review_status": "review_required",
        "notes": None,
    }
    rule.update(fields)
    return rule


def extract_heuristic(law: dict, article: dict) -> list[dict]:
    text = article_text(article)
    flno = article["flno"]

    if _RE_DELETED.search(text.strip()):
        return [_draft(
            law, article, rule_id=f"BTR-META-DELETED-{flno}", confidence=1.0,
            source_quote="（刪除）", notes="刪除條文，不產生規則",
        )]

    reqs = extract_requirements(text)
    if not reqs:
        return [_draft(
            law, article, rule_id=f"BTR-META-NONEXEC-{flno}", confidence=0.3,
            source_quote=text[:120].split("\n")[0],
            notes="沒有固定數值要求（定義、程序、引用或公式）",
        )]

    # 規則式方法讀不出適用範圍，因此 scope 一律標為不確定，交由人工覆核
    return [
        _draft(
            law, article,
            rule_id=f"BTR-DRAFT-{r.target.upper().replace('.', '-').replace('_', '-')}-{i:03d}-{flno}",
            extractable=True, target=r.target, operator=r.operator, threshold=r.threshold,
            unit=r.unit, source_quote=r.quote,
            confidence=0.6 if r.from_table else 0.8,
            uncertain_fields=["scope"],
        )
        for i, r in enumerate(reqs, 1)
    ]


def _infer_unit_from_target(target: str | None) -> str | None:
    if not target:
        return None
    if target.endswith(".count"):
        return "count"
    if ".slope" in target:
        return "ratio"
    if target.endswith("_sqm") or ".area_sqm" in target:
        return "sqm"
    if target.endswith("_mm"):
        return "mm"
    if target.endswith("_m"):
        return "m"
    if target.endswith("_cm"):
        return "cm"
    return None


def normalize_llm_rules(law: dict, article: dict, rules: list[dict]) -> list[dict]:
    """OpenAI 輸出後處理：強制 article、補 law 欄位、推斷 unit、修正不可抽取規則。"""
    flno = article["flno"]
    normalized: list[dict] = []

    for i, raw in enumerate(rules):
        rule = dict(raw)
        rule["article"] = flno
        rule.setdefault("law_code", law["law_code"])
        rule.setdefault("law_name", law["law_name"])
        rule.setdefault("version", law.get("amend_date"))
        if not rule.get("severity"):
            rule["severity"] = "high"
        rule.setdefault("scope", {"building_use": [], "conditions": []})
        rule.setdefault("exceptions", [])
        rule.setdefault("evidence_required", [])

        if rule.get("extractable") and rule.get("target") and not rule.get("unit"):
            inferred = _infer_unit_from_target(rule["target"])
            if inferred:
                rule["unit"] = inferred
                uncertain = [f for f in (rule.get("uncertain_fields") or []) if f != "unit"]
                rule["uncertain_fields"] = uncertain

        if rule.get("extractable") and rule.get("threshold") is None:
            rule["extractable"] = False
            rule["review_status"] = "review_required"
            uncertain = list(rule.get("uncertain_fields") or [])
            for field in ("threshold", "unit"):
                if field not in uncertain:
                    uncertain.append(field)
            rule["uncertain_fields"] = uncertain
            note = rule.get("notes") or ""
            rule["notes"] = (note + "; auto:missing_threshold→non_extractable").strip("; ")

        base_rid = rule.get("rule_id") or f"BTR-LLM-{i + 1:03d}"
        rule["rule_id"] = f"{base_rid}-{flno}"

        if rule.get("uncertain_fields") and rule.get("review_status") == "draft":
            rule["review_status"] = "review_required"

        normalized.append(rule)
    return normalized


def extract_openai(law: dict, article: dict) -> list[dict]:
    """呼叫 OpenAI Chat Completions；任何失敗都丟例外。"""
    import requests

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY 未設定")

    resp = requests.post(
        OPENAI_CHAT_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Return a JSON object: {\"rules\": [Rule Spec v0, ...]}"},
                {"role": "user", "content": render_prompt(law, article)},
            ],
        },
        timeout=120,
    )
    resp.raise_for_status()
    data = json.loads(resp.json()["choices"][0]["message"]["content"])
    rules = data.get("rules") if isinstance(data, dict) else data
    if not isinstance(rules, list):
        raise ValueError("LLM 輸出沒有 rules 陣列")
    return rules


def _flag(rule: dict, field: str, note: str) -> None:
    rule["review_status"] = "review_required"
    fields = rule.get("uncertain_fields") or []
    if field not in fields:
        fields.append(field)
    rule["uncertain_fields"] = fields
    rule["notes"] = "; ".join(x for x in (rule.get("notes"), note) if x)


def extract_article(
    law: dict, article: dict, provider: str = "heuristic", fallback: bool = True
) -> list[dict]:
    """抽取單一條文並檢查。

    fallback=False 時 LLM 失敗會直接丟例外；評測一定要用 False，
    否則 heuristic 的結果會混進 LLM 的分數。
    """
    if provider == "openai":
        try:
            rules = normalize_llm_rules(law, article, extract_openai(law, article))
        except Exception as exc:  # noqa: BLE001
            if not fallback:
                raise
            rules = extract_heuristic(law, article)
            for r in rules:
                _flag(r, "provider", f"openai 失敗，改用 heuristic：{type(exc).__name__}")
    else:
        rules = extract_heuristic(law, article)

    text = article_text(article)
    for r in rules:
        if not is_verbatim(r.get("source_quote") or "", text):
            _flag(r, "source_quote", "引文不是條文原文")
        for err in validate_rule(r):
            _flag(r, err.get("field") or "schema", f"{err['field']}: {err['issue']}")
    return rules


def extract_law(
    law: dict,
    *,
    flnos: list[str] | None = None,
    provider: str = "heuristic",
    article_filter: Callable[[dict], bool] | None = None,
) -> dict[str, Any]:
    articles = law.get("articles", [])
    if flnos is not None:
        wanted = set(flnos)
        articles = [a for a in articles if a["flno"] in wanted]
    if article_filter:
        articles = [a for a in articles if article_filter(a)]

    all_rules: list[dict] = []
    for article in articles:
        all_rules.extend(extract_article(law, article, provider=provider))

    return {
        "law_code": law["law_code"],
        "law_name": law["law_name"],
        "version": law.get("amend_date"),
        "provider": provider,
        "article_count": len(articles),
        "rule_count": len(all_rules),
        "rules": all_rules,
    }
