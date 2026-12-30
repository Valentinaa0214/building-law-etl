"""MVP Rule Engine 測試（interface doc §6）。"""

from law_etl.rule_engine import check, load_rules


def _ctx(**kwargs):
    return kwargs


def test_t1_exit_width_pass():
    rules = load_rules()
    r = check(
        _ctx(exit_width_mm=1500, is_evacuation_floor=True, building_use=["B-2"]),
        rules,
    )
    assert any(p["rule_id"] == "MVP-EXIT-WIDTH-90" for p in r["passes"])


def test_t2_exit_width_fail():
    rules = load_rules()
    r = check(
        _ctx(exit_width_mm=1100, is_evacuation_floor=True, building_use=["B-2"]),
        rules,
    )
    assert any(v["rule_id"] == "MVP-EXIT-WIDTH-90" for v in r["violations"])


def test_t3_corridor_pass():
    rules = load_rules()
    r = check(
        _ctx(
            corridor_width_mm=1200,
            corridor_both_sides_habitable=False,
            building_use=["B-2"],
        ),
        rules,
    )
    assert any(p["rule_id"] == "MVP-CORRIDOR-WIDTH-92-DEFAULT-OTHER" for p in r["passes"])


def test_t4_corridor_fail():
    rules = load_rules()
    r = check(
        _ctx(
            corridor_width_mm=980,
            corridor_both_sides_habitable=False,
            building_use=["B-2"],
        ),
        rules,
    )
    assert any(v["rule_id"] == "MVP-CORRIDOR-WIDTH-92-DEFAULT-OTHER" for v in r["violations"])


def test_t5_evac_pass():
    rules = load_rules()
    r = check(
        _ctx(
            evac_walking_distance_m=28,
            is_evacuation_floor=False,
            building_use=["B-2"],
        ),
        rules,
    )
    assert any(p["rule_id"] == "MVP-EVAC-WALK-93-ABD1" for p in r["passes"])


def test_t6_evac_fail():
    rules = load_rules()
    r = check(
        _ctx(
            evac_walking_distance_m=35,
            is_evacuation_floor=False,
            building_use=["B-2"],
        ),
        rules,
    )
    assert any(v["rule_id"] == "MVP-EVAC-WALK-93-ABD1" for v in r["violations"])


def test_t7_stair_pass():
    rules = load_rules()
    r = check(_ctx(floor_index=10, stair_count=2, building_use=["B-2"]), rules)
    assert any(p["rule_id"] == "MVP-STAIR-COUNT-95-FLOOR8" for p in r["passes"])


def test_t8_stair_fail():
    rules = load_rules()
    r = check(_ctx(floor_index=10, stair_count=1, building_use=["B-2"]), rules)
    assert any(v["rule_id"] == "MVP-STAIR-COUNT-95-FLOOR8" for v in r["violations"])
