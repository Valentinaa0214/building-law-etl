"""Rule Engine：每個門檻的邊界、例外條款、資料不足與輸入檢查。"""

import json

import pytest

from law_etl.rule_engine import InputError, check, evaluate, normalize_use


def verdict(rule_id=None, **ctx):
    """回傳指定規則的 (status, threshold)；不給 rule_id 時回傳 overall。"""
    r = check(ctx)
    if rule_id is None:
        return r["overall"]
    for row in r["violations"] + r["needs_review"] + r["passes"]:
        if row["rule_id"] == rule_id:
            return row["status"], row["threshold"]
    return None


UPPER = dict(is_evacuation_floor=False, fire_resistant=True, floor_index=5)


# ---- 第93條 步行距離 ----

@pytest.mark.parametrize(
    "use, floor, fire_resistant, limit",
    [
        ("A-1", 5, True, 30), ("A-2", 5, True, 30), ("B-1", 5, True, 30),
        ("B-2", 5, True, 30), ("B-3", 5, True, 30), ("D-1", 5, True, 30),
        ("B-4", 5, True, 50), ("D-3", 5, True, 50), ("G-2", 5, True, 50),
        ("B-2", 14, True, 30), ("B-2", 15, True, 20), ("G-2", 14, True, 50), ("G-2", 15, True, 40),
        ("G-2", 5, False, 30), ("G-2", 15, False, 30), ("B-2", 15, False, 20),
    ],
)
def test_walking_distance_limits(use, floor, fire_resistant, limit):
    ctx = dict(
        building_use=[use], floor_index=floor, fire_resistant=fire_resistant,
        is_evacuation_floor=False,
    )
    assert verdict(evac_walking_distance_m=limit, **ctx) == "pass"
    assert verdict(evac_walking_distance_m=limit + 0.1, **ctx) == "fail"


def test_group_c_is_not_reduced_above_15f():
    ctx = dict(building_use=["C-1"], floor_index=16, fire_resistant=True,
               is_evacuation_floor=False, is_live_audience_studio=False)
    assert verdict("BTR-93-WALK-70", evac_walking_distance_m=70, **ctx) == ("pass", 70)
    ctx["is_live_audience_studio"] = True
    assert verdict("BTR-93-WALK-70", evac_walking_distance_m=25, **ctx) == ("fail", 20)


def test_duplex_collective_housing():
    ctx = dict(UPPER, building_use=["H-2"], evac_walking_distance_m=45, is_collective_housing=True)
    assert verdict(**ctx, is_duplex_inner_level=False) == "pass"
    assert verdict(**ctx, is_duplex_inner_level=True) == "fail"


def test_adjusted_threshold_cites_the_adjusting_clause():
    r = check(dict(UPPER, floor_index=16, building_use=["B-2"], evac_walking_distance_m=28))
    row = r["violations"][0]
    assert row["adjusted_by"] == ["十五層以上"]
    assert "第3目" in row["citation"]["adjustments"][0]["article_ref"]


# ---- 第92條 走廊 ----

@pytest.mark.parametrize(
    "use, both, area, extra, limit",
    [
        ("D-3", True, 500, {"is_classroom_part": True}, 2400),
        ("D-3", False, 500, {"is_classroom_part": True}, 1800),
        ("D-3", True, 500, {"is_classroom_part": False}, 1600),
        ("F-1", True, 50, {}, 1600), ("F-1", False, 50, {}, 1200),
        ("B-2", True, 200, {}, 1600), ("B-2", False, 200, {}, 1200), ("B-2", True, 199, {}, 1200),
        ("B-2", True, 100, {"floor_index": -1}, 1600), ("B-2", True, 99, {"floor_index": -1}, 1200),
    ],
)
def test_corridor_limits(use, both, area, extra, limit):
    ctx = {**UPPER, "building_use": [use], "corridor_both_sides_habitable": both,
           "habitable_area_sqm": area, **extra}
    assert verdict(corridor_width_mm=limit, **ctx) == "pass"
    assert verdict(corridor_width_mm=limit - 1, **ctx) == "fail"


# ---- 第90、90-1、91條 出入口 ----

def test_mall_entrance_needs_two_metres():
    ctx = dict(building_use=["B-2"], is_evacuation_floor=True, exit_width_mm=1500)
    assert verdict(**ctx, exit_kind="building_to_outdoor") == "fail"
    assert verdict(**ctx, exit_kind="stair_to_outdoor") == "pass"
    assert verdict(**ctx) == "needs_review"  # 不知道是哪一種出入口


def test_article_91_only_covers_listed_uses():
    ctx = dict(UPPER, exit_width_mm=900, exit_kind="floor_exit")
    assert verdict(**ctx, building_use=["B-1"]) == "fail"
    assert verdict(**ctx, building_use=["H-2"], is_dwelling=True) == "not_applicable"


# ---- 第95條 樓梯座數 ----

@pytest.mark.parametrize(
    "ctx, needs_two",
    [
        (dict(building_use=["G-2"], floor_index=8, floor_area_sqm=100), True),
        (dict(building_use=["G-2"], floor_index=7, floor_area_sqm=240), False),
        (dict(building_use=["G-2"], floor_index=7, floor_area_sqm=241), True),
        (dict(building_use=["G-2"], floor_index=2, floor_area_sqm=400,
              is_directly_above_evacuation_floor=True), False),
        (dict(building_use=["G-2"], floor_index=2, floor_area_sqm=401,
              is_directly_above_evacuation_floor=True), True),
        (dict(building_use=["G-2"], floor_index=3, floor_area_sqm=150, fire_resistant=False), True),
        (dict(building_use=["A-1"], floor_index=2, floor_area_sqm=50), True),
        (dict(building_use=["F-1"], floor_index=3, floor_area_sqm=300, ward_area_sqm=100), False),
        (dict(building_use=["F-1"], floor_index=3, floor_area_sqm=300, ward_area_sqm=101), True),
        (dict(building_use=["G-2"], floor_index=-1, floor_area_sqm=200), True),
    ],
)
def test_two_stairs_required(ctx, needs_two):
    ctx = {"is_evacuation_floor": False, "fire_resistant": True,
           "is_directly_above_evacuation_floor": False, "is_collective_housing": False, **ctx}
    assert verdict(stair_count=2, **ctx) == "pass"
    assert verdict(stair_count=1, **ctx) == ("fail" if needs_two else "pass")


# ---- 第89條 適用範圍 ----

def test_small_factory_is_outside_scope():
    ctx = dict(building_use=["C-2"], floor_index=2, is_evacuation_floor=False, stair_count=0)
    assert verdict(**ctx, building_floors=2, total_floor_area_sqm=800) == "not_applicable"
    assert verdict(**ctx, building_floors=3) == "fail"
    assert verdict(**ctx) == "needs_review"


# ---- 三值邏輯 ----

def test_missing_fact_only_matters_when_it_changes_the_verdict():
    ctx = dict(building_use=["G-2"], floor_index=5, is_evacuation_floor=False)
    # 沒說是不是防火構造：30m 以內怎樣都過、超過 50m 怎樣都不過
    assert verdict(evac_walking_distance_m=30, **ctx) == "pass"
    assert verdict(evac_walking_distance_m=51, **ctx) == "fail"
    r = check(dict(ctx, evac_walking_distance_m=40))
    assert r["overall"] == "needs_review"
    assert r["needs_review"][0]["missing"] == ["fire_resistant"]


def test_evaluate_short_circuits_unknown():
    yes, no, unk = ({"fact": f, "op": "==", "value": True} for f in ("y", "n", "u"))
    facts = {"y": True, "n": False}
    assert evaluate({"all": [unk, no]}, facts) == (False, set())
    assert evaluate({"any": [unk, yes]}, facts) == (True, set())
    assert evaluate({"all": [unk, yes]}, facts) == (None, {"u"})
    assert evaluate({"not": unk}, facts) == (None, {"u"})


def test_mixed_use_takes_the_strictest():
    ctx = dict(UPPER, evac_walking_distance_m=40, is_collective_housing=False)
    assert verdict(**ctx, building_use=["G-2"]) == "pass"
    assert verdict(**ctx, building_use=["G-2", "B-2"]) == "fail"


# ---- 輸入 ----

@pytest.mark.parametrize("raw, norm", [
    ("Ａ－１", "A-1"), ("b2", "B-2"), ("D_3", "D-3"), ("F–1", "F-1"), ("c", "C"),
])
def test_normalize_use(raw, norm):
    assert normalize_use(raw) == norm


@pytest.mark.parametrize(
    "bad",
    [
        {"building_use": ["Z-9"], "stair_count": 1},
        {"stair_count": "2"},
        {"floor_index": 0, "stair_count": 1},
        {"exit_width_mm": -1},
        {"floors": []},
        [],
    ],
)
def test_bad_input_raises(bad):
    with pytest.raises(InputError):
        check(bad)


def test_missing_measurement_in_building_is_reported():
    door = {"kind": "building_to_outdoor", "width_mm": 2200}
    r = check({"building_use": ["B-2"], "floors": [
        {"floor_index": 1, "is_evacuation_floor": True, "exits": [door]},
    ]})
    assert [x["missing"] for x in r["needs_review"]] == [["exit_height_mm"]]


@pytest.mark.parametrize("name, counts", [
    ("mall_violations", (2, 1)), ("apartment_ok", (0, 0)),
])
def test_examples(name, counts):
    with open(f"examples/{name}.json", encoding="utf-8") as f:
        s = check(json.load(f))["summary"]
    assert (s["violations"], s["needs_review"]) == counts
