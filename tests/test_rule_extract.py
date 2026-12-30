"""Rule Spec 抽取 / 驗證 / 覆核格式測試。"""

from __future__ import annotations

import json

import jsonschema
import pytest

from law_etl import rule_extract
from law_etl.extract_eval import key_of, score
from law_etl.grounding import article_text, is_verbatim
from law_etl.heuristic import extract_requirements, parse_number
from law_etl.review import apply_review_decisions, rules_to_review_rows
from law_etl.rule_extract import extract_article, extract_law, normalize_llm_rules
from law_etl.rule_schema import validate_rule, validate_rules


def _mini_law():
    return {
        "law_code": "D0070115",
        "law_name": "建築技術規則建築設計施工編",
        "amend_date": "2026-02-23",
    }


def test_validate_extractable_requires_fields():
    bad = {
        "rule_id": "BTR-TEST-X-001",
        "law_code": "D0070115",
        "law_name": "x",
        "article": "90",
        "version": "2026-02-23",
        "extractable": True,
        "review_status": "draft",
        "confidence": 0.9,
        "source_quote": "寬度不得小於一‧二公尺",
        # missing target/operator/threshold/unit
    }
    errs = validate_rule(bad)
    assert any(e["issue"] == "required_when_extractable" for e in errs)


def test_uncertain_forces_review_required():
    rule = {
        "rule_id": "BTR-TEST-X-002",
        "law_code": "D0070115",
        "law_name": "x",
        "article": "92",
        "version": "2026-02-23",
        "extractable": False,
        "review_status": "draft",
        "confidence": 0.4,
        "source_quote": "走廊寬度依其規定",
        "uncertain_fields": ["threshold"],
    }
    errs = validate_rule(rule)
    assert any(e["issue"] == "must_be_review_required_when_uncertain" for e in errs)


def _article(text, flno="1"):
    paragraphs = [{"no": 1, "text": text, "subparagraphs": []}]
    return {"flno": flno, "chapter": "", "section": "", "paragraphs": paragraphs}


def _keys(text):
    return [(r.target, r.operator, r.threshold, r.unit) for r in extract_requirements(text)]


def test_requirements_before_and_after_the_number():
    assert _keys("出入口寬度不得小於一‧二公尺，高度不得小於一‧八公尺。") == [
        ("exit.width_mm", ">=", 1200, "mm"), ("exit.height_mm", ">=", 1800, "mm"),
    ]
    assert _keys("走廊寬度應為一‧六公尺以上。") == [("corridor.width_mm", ">=", 1600, "mm")]


def test_conditions_and_formulas_are_not_requirements():
    assert _keys("樓地板面積超過五百平方公尺者，應設置排煙設備。") == []
    assert _keys("寬度不得小於每一○○平方公尺寬三十六公分之計算值。") == []


def test_one_stair_is_not_extracted_as_two(articles):
    counts = [r for r in extract_requirements(article_text(articles["93"])) if r.unit == "count"]
    assert [(r.operator, r.threshold) for r in counts] == [(">=", 1)]


@pytest.mark.parametrize("raw, value", [
    ("一‧二", 1.2), ("一．八", 1.8), ("一點四零", 1.4), ("五○○", 500),
    ("十五", 15), ("二百", 200), ("1.5", 1.5),
])
def test_parse_number(raw, value):
    assert parse_number(raw) == value


def test_ungrounded_llm_quote_is_flagged(monkeypatch):
    fake = {"rule_id": "BTR-X", "extractable": True, "target": "exit.width_mm", "operator": ">=",
            "threshold": 1200, "unit": "mm", "confidence": 0.9, "review_status": "draft",
            "source_quote": "出入口寬度應大於 1.2 公尺"}
    monkeypatch.setattr(rule_extract, "extract_openai", lambda law, article: [fake])
    rule = extract_article(_mini_law(), _article("出入口寬度不得小於一‧二公尺。"), provider="openai")[0]
    assert "source_quote" in rule["uncertain_fields"]
    assert rule["review_status"] == "review_required"


def test_llm_failure_falls_back_only_when_allowed(monkeypatch):
    def boom(law, article):
        raise RuntimeError("no key")

    monkeypatch.setattr(rule_extract, "extract_openai", boom)
    art = _article("出入口寬度不得小於一‧二公尺。")
    rule = extract_article(_mini_law(), art, provider="openai")[0]
    assert "provider" in rule["uncertain_fields"]
    with pytest.raises(RuntimeError):
        extract_article(_mini_law(), art, provider="openai", fallback=False)


def test_eval_survives_messy_llm_output(monkeypatch, law, tmp_path, capsys):
    import eval_extract

    path = tmp_path / "law.json"
    path.write_text(json.dumps(law, ensure_ascii=False), encoding="utf-8")
    messy = [
        {"extractable": True, "threshold": "約二公尺"},
        {"extractable": True, "threshold": 1200, "unit": "mm"},
    ]
    monkeypatch.setattr(rule_extract, "extract_openai", lambda law, article: messy)
    args = ["--law-json", str(path), "--provider", "openai"]
    assert eval_extract.main(args) == 0

    def no_key(law, article):
        raise RuntimeError("OPENAI_API_KEY 未設定")

    monkeypatch.setattr(rule_extract, "extract_openai", no_key)
    assert eval_extract.main(args) == 1
    assert "OPENAI_API_KEY 未設定" in capsys.readouterr().err


def test_every_draft_is_schema_valid(law):
    with open("schemas/rule_spec_v0.json", encoding="utf-8") as f:
        validator = jsonschema.Draft202012Validator(json.load(f))
    rules = extract_law(law)["rules"]
    assert len(rules) >= 389
    assert [e.message for r in rules for e in validator.iter_errors(r)] == []


def test_deleted_article_review_required():
    law = _mini_law()
    article = {
        "flno": "103",
        "chapter": "第四章",
        "section": "",
        "paragraphs": [{"no": 1, "text": "（刪除）", "subparagraphs": []}],
    }
    rules = extract_article(law, article)
    assert len(rules) == 1
    assert rules[0]["extractable"] is False
    assert rules[0]["review_status"] == "review_required"


def test_review_sheet_and_apply():
    rules = [
        {
            "rule_id": "BTR-EVAC-EXIT-WIDTH-001-90",
            "article": "90",
            "extractable": True,
            "target": "exit.width_mm",
            "operator": ">=",
            "threshold": 1200,
            "unit": "mm",
            "confidence": 0.9,
            "review_status": "draft",
            "uncertain_fields": [],
            "source_quote": "寬度不得小於一‧二公尺",
            "notes": None,
        }
    ]
    rows = rules_to_review_rows(rules)
    assert rows[0]["reviewer_decision"] == ""
    rows[0]["reviewer_decision"] = "approve"
    updated = apply_review_decisions(rules, rows)
    assert updated[0]["review_status"] == "reviewed"


def test_gold_quotes_are_verbatim(articles):
    with open("data/gold/requirements_gold_v1.json", encoding="utf-8") as f:
        gold = json.load(f)
    for split in gold["splits"].values():
        for item in split["articles"]:
            for g in item["requirements"]:
                assert is_verbatim(g["quote"], article_text(articles[item["article"]])), g


def test_extraction_scores_do_not_regress(law, articles):
    with open("data/gold/requirements_gold_v1.json", encoding="utf-8") as f:
        splits = json.load(f)["splits"]
    result = {k: score(v, articles, lambda a: extract_article(law, a)) for k, v in splits.items()}
    assert result["dev"]["f1"] >= 0.95
    assert result["test"]["f1"] >= 0.84
    assert result["test2"]["f1"] >= 0.66


def test_units_outside_the_task_are_not_scored():
    assert key_of(">=", 60, "min")[2] is None
    assert key_of(">=", 1200, "mm") == key_of(">=", 1.2, "m")


def test_normalize_llm_rules_forces_article_and_unit():
    law = _mini_law()
    article = {"flno": "92", "chapter": "第四章", "section": "", "paragraphs": []}
    raw = [
        {
            "rule_id": "BTR-EVAC-STAIR-COUNT-001",
            "law_code": "D0070115",
            "law_name": "建築技術規則建築設計施工編",
            "article": "90",
            "version": "2026-02-23",
            "extractable": True,
            "target": "stair.count",
            "operator": ">=",
            "threshold": 2,
            "unit": None,
            "review_status": "draft",
            "confidence": 0.9,
            "source_quote": "二座以上之直通樓梯",
            "uncertain_fields": ["unit"],
        },
        {
            "rule_id": "BTR-REF-RULE",
            "law_code": "D0070115",
            "law_name": "建築技術規則建築設計施工編",
            "article": "90",
            "version": "2026-02-23",
            "extractable": True,
            "target": "evac.walking_distance_m",
            "operator": "<=",
            "threshold": None,
            "unit": None,
            "review_status": "draft",
            "confidence": 0.7,
            "source_quote": "不得大於第九十三條規定",
            "uncertain_fields": [],
        },
    ]
    fixed = normalize_llm_rules(law, article, raw)
    assert fixed[0]["article"] == "92"
    assert fixed[0]["unit"] == "count"
    assert fixed[0]["rule_id"].endswith("-92")
    assert "unit" not in (fixed[0].get("uncertain_fields") or [])
    assert fixed[1]["extractable"] is False
    assert fixed[1]["review_status"] == "review_required"
    assert validate_rules(fixed) == []
