"""瀏覽器版引擎必須與 Python 版逐筆一致。"""

import json
import random
import shutil
import subprocess

import pytest

from law_etl.rule_engine import USE_CODES, check

FIELDS = {
    "floor_index": [-2, -1, 1, 2, 5, 7, 8, 14, 15, 20],
    "is_evacuation_floor": [True, False, False, False],
    "is_directly_above_evacuation_floor": [True, False],
    "fire_resistant": [True, False],
    "building_floors": [1, 2, 3, 20],
    "total_floor_area_sqm": [500, 1000, 1001],
    "floor_area_sqm": [50, 100, 101, 200, 240, 241, 400, 401],
    "habitable_area_sqm": [50, 99, 100, 199, 200, 500],
    "ward_area_sqm": [50, 51, 100, 101],
    "exit_kind": ["stair_to_outdoor", "building_to_outdoor", "floor_exit"],
    "is_dwelling": [True, False],
    "is_collective_housing": [True, False],
    "is_classroom_part": [True, False],
    "corridor_both_sides_habitable": [True, False],
    "is_live_audience_studio": [True, False],
    "is_duplex_inner_level": [True, False],
    "exit_width_mm": [900, 1199, 1200, 1999, 2000],
    "exit_height_mm": [1799, 1800],
    "corridor_width_mm": [1199, 1200, 1599, 1600, 1799, 1800, 2399, 2400],
    "evac_walking_distance_m": [20, 21, 30, 31, 40, 41, 50, 51, 70, 71],
    "stair_count": [0, 1, 2],
}


def _cases(n=3000):
    rng = random.Random(20261231)
    uses = sorted(USE_CODES) + ["B", "C", "D"]
    for _ in range(n):
        ctx = {k: rng.choice(v) for k, v in FIELDS.items() if rng.random() < 0.8}
        if rng.random() < 0.95:
            ctx["building_use"] = rng.sample(uses, rng.choice([1, 1, 1, 2]))
        yield ctx


@pytest.mark.skipif(shutil.which("node") is None, reason="需要 Node.js")
def test_python_and_js_agree():
    cases = list(_cases())
    script = """
      const { checkContext } = require('./web/engine.js');
      const bundle = require('./data/rules/evac_rules_v1.json');
      const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const out = cases.map(c => checkContext(c, bundle).map(r =>
        [r.rule.rule_id, r.status, r.threshold, r.missing, r.binding.map(b => b.label)]));
      process.stdout.write(JSON.stringify(out));
    """
    proc = subprocess.run(["node", "-e", script], input=json.dumps(cases),
                          capture_output=True, text=True, check=True)
    seen = set()
    for ctx, js in zip(cases, json.loads(proc.stdout), strict=True):
        r = check(ctx)
        py = [[x["rule_id"], x["status"], x["threshold"], x["missing"], x["adjusted_by"]]
              for x in r["violations"] + r["needs_review"] + r["passes"]]
        assert sorted(py) == sorted(js), ctx
        seen |= {(row[0], row[1]) for row in js}
    # 確認隨機輸入真的有測到每條規則的合格與違規
    with open("data/rules/evac_rules_v1.json", encoding="utf-8") as f:
        ids = [x["rule_id"] for x in json.load(f)["rules"]]
    assert {(i, s) for i in ids for s in ("pass", "fail")} <= seen


def test_web_rules_are_in_sync():
    """改了規則包卻忘記重跑 scripts/build_web.py 時會失敗。"""
    import runpy

    expected = runpy.run_path("scripts/build_web.py")["render"]()
    with open("web/rules.js", encoding="utf-8") as f:
        assert f.read() == expected
