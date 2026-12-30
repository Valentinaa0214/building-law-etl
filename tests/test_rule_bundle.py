"""規則包本身的品質：格式、引文逐字、法規版本、欄位都有定義。"""

import json

import jsonschema

from law_etl.grounding import is_verbatim, ungrounded_quotes


def test_bundle_matches_schema(bundle):
    with open("schemas/rule_v1.json", encoding="utf-8") as f:
        jsonschema.validate(bundle, json.load(f))
    ids = [r["rule_id"] for r in bundle["rules"]]
    assert bundle["rule_count"] == len(ids) == len(set(ids))


def test_every_quote_is_verbatim(bundle, law):
    assert ungrounded_quotes(bundle, law) == []


def test_bundle_was_written_for_this_law_version(bundle, law):
    assert bundle["version"] == law["amend_date"]


def test_every_fact_has_a_label(bundle):
    used = set()

    def walk(c):
        if not c:
            return
        for key in ("all", "any"):
            for child in c.get(key, []):
                walk(child)
        walk(c.get("not"))
        if "fact" in c:
            used.add(c["fact"])

    walk(bundle["applicability"]["applies_when"])
    for r in bundle["rules"]:
        walk(r["applies_when"])
        for a in r["adjustments"]:
            walk(a["applies_when"])
    assert used <= set(bundle["facts"])


def test_examples_match_building_schema():
    with open("schemas/building_v1.json", encoding="utf-8") as f:
        schema = json.load(f)
    for name in ("mall_violations", "apartment_ok"):
        with open(f"examples/{name}.json", encoding="utf-8") as f:
            jsonschema.validate(json.load(f), schema)


def test_is_verbatim_rejects_paraphrase_and_mixed_rows():
    text = "寬度不得小於一‧二公尺。\n┌─┬─┐\n│甲│一公尺│\n├─┼─┤\n│乙│二公尺│\n└─┴─┘"
    assert is_verbatim("寬度 不得小於一‧二公尺", text)
    assert is_verbatim("甲｜一公尺", text)
    assert not is_verbatim("甲｜二公尺", text)
    assert not is_verbatim("寬度應大於一‧二公尺", text)
    assert not is_verbatim("", text)
