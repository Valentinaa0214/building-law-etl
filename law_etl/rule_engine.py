"""Rule Engine：對建築資料做可重現的合規判定，不呼叫 LLM。

每條規則有四種結果：

- pass            符合
- fail            不符合
- needs_review    資料不足，而且缺的資料會影響結論
- not_applicable  規則不適用（不列入 results）

條件用三值邏輯（True / False / None=未知）求值。缺資料時引擎會同時考慮
「條件成立」與「不成立」兩種情形，兩邊結論一致才下判斷，否則回報缺少的欄位。
"""

from __future__ import annotations

import functools
import json
import operator
import os
import re
import unicodedata
from typing import Any

from .config import LAW_SINGLE_URL

DEFAULT_RULES_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "data", "rules", "evac_rules_v1.json"
)

# 量測目標 → context 欄位
TARGET_FIELDS = {
    "exit.width_mm": "exit_width_mm",
    "exit.height_mm": "exit_height_mm",
    "corridor.width_mm": "corridor_width_mm",
    "evac.walking_distance_m": "evac_walking_distance_m",
    "stair.count": "stair_count",
}

# 舊欄位名稱 → 現行名稱
ALIASES = {
    "adjacent_room_floor_area_sqm": "habitable_area_sqm",
    "fire_resistant_structure": "fire_resistant",
}

USE_CODES = {
    "A-1", "A-2", "B-1", "B-2", "B-3", "B-4", "C-1", "C-2",
    "D-1", "D-2", "D-3", "D-4", "D-5", "E", "F-1", "F-2", "F-3", "F-4",
    "G-1", "G-2", "G-3", "H-1", "H-2", "I",
}
_USE_GROUPS = {c[0] for c in USE_CODES}

_OPS = {
    ">=": operator.ge, "<=": operator.le, ">": operator.gt,
    "<": operator.lt, "==": operator.eq, "!=": operator.ne,
}

_RANK = {"fail": 3, "needs_review": 2, "pass": 1}


class InputError(ValueError):
    """輸入資料格式錯誤。"""


# ---------------------------------------------------------------- 載入

def load_bundle(path: str = DEFAULT_RULES_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.cache
def _fact_labels() -> dict[str, str]:
    return load_bundle()["facts"]


def load_rules(path: str = DEFAULT_RULES_PATH) -> list[dict]:
    """只回傳 active 規則，並帶上規則包的法規代碼與名稱供引用。"""
    bundle = load_bundle(path)
    law = {"law_code": bundle["law_code"], "law_name": bundle["law_name"]}
    return [{**r, **law} for r in bundle["rules"] if r.get("review_status") == "active"]


# ---------------------------------------------------------------- 用途類組

def normalize_use(code: str) -> str:
    """Ａ－１、a1、A_1 → A-1；不認得的代碼丟 InputError。"""
    s = unicodedata.normalize("NFKC", str(code)).strip().upper()
    s = re.sub(r"[\s_‐‑–—−-]+", "-", s).strip("-")
    m = re.fullmatch(r"([A-I])-?(\d)?", s)
    norm = (m.group(1) + (f"-{m.group(2)}" if m.group(2) else "")) if m else s
    if norm not in USE_CODES and norm not in _USE_GROUPS:
        raise InputError(f"未知的用途類組：{code}")
    return norm


def _use_in(use: str | None, wanted: list[str]) -> bool | None:
    """規則寫 A 時涵蓋 A-1、A-2；輸入只寫 B 而規則寫 B-1 時為未知。"""
    if use is None:
        return None
    if any(use == w or use.startswith(w + "-") for w in wanted):
        return True
    if any(w.startswith(use + "-") for w in wanted):
        return None
    return False


# ---------------------------------------------------------------- 條件求值

def evaluate(cond: dict | None, facts: dict[str, Any]) -> tuple[bool | None, set[str]]:
    """回傳 (結果, 造成未知的欄位)。"""
    if cond is None:
        return True, set()
    if "not" in cond:
        v, miss = evaluate(cond["not"], facts)
        return (None if v is None else not v), miss
    if "all" in cond or "any" in cond:
        is_all = "all" in cond
        decisive = not is_all  # all 遇 False 定案；any 遇 True 定案
        missing: set[str] = set()
        for child in cond["all" if is_all else "any"]:
            v, miss = evaluate(child, facts)
            if v is decisive:
                return decisive, set()
            if v is None:
                missing |= miss
        return (None, missing) if missing else (is_all, set())

    fact, op, value = cond["fact"], cond["op"], cond["value"]
    actual = facts.get(fact)
    if op == "in":
        v = _use_in(actual, value)
        return v, ({fact} if v is None else set())
    if actual is None:
        return None, {fact}
    return bool(_OPS[op](actual, value)), set()


# ---------------------------------------------------------------- 單一規則

def _ok(actual: float, op: str, thresholds: list[float]) -> bool:
    """必須同時符合所有門檻，等同採最嚴格者。"""
    return all(_OPS[op](actual, t) for t in thresholds)


def _strictest(op: str, thresholds: list[float]) -> float:
    return min(thresholds) if op in ("<=", "<") else max(thresholds)


def check_rule(
    rule: dict, facts: dict[str, Any], gate: tuple[bool | None, set[str]] = (True, set())
) -> dict | None:
    """不適用時回傳 None。"""
    applies, missing = evaluate(rule["applies_when"], facts)
    if applies is False or gate[0] is False:
        return None
    if gate[0] is None:
        applies, missing = None, missing | gate[1]

    op = rule["operator"]
    certain, possible = [rule["threshold"]], [rule["threshold"]]
    applied: list[dict] = []
    adj_missing: set[str] = set()
    for adj in rule.get("adjustments", []):
        v, miss = evaluate(adj["applies_when"], facts)
        if v is not False:
            possible.append(adj["threshold"])
        if v is True:
            certain.append(adj["threshold"])
            applied.append(adj)
        elif v is None:
            adj_missing |= miss

    threshold = _strictest(op, certain)
    field = TARGET_FIELDS[rule["target"]]
    actual = facts.get(field)

    if actual is None:
        verdict, missing = "needs_review", missing | {field}
    elif _ok(actual, op, possible):
        verdict, missing = "pass", set()  # 未知條件即使全部成立也符合
    elif _ok(actual, op, certain):
        verdict, missing = "needs_review", missing | adj_missing
    elif applies is None:
        verdict = "needs_review"
    else:
        verdict, missing = "fail", set()

    # 只列出真正決定門檻的調整條款
    binding = [a for a in applied if a["threshold"] == threshold != rule["threshold"]]
    return {
        "rule_id": rule["rule_id"],
        "title": rule["title"],
        "status": verdict,
        "target": rule["target"],
        "actual": actual,
        "operator": op,
        "threshold": threshold,
        "unit": rule["unit"],
        "adjusted_by": [a["label"] for a in binding],
        "missing": sorted(missing),
        "message": _message(rule, verdict, actual, threshold, missing),
        "citation": _citation(rule, binding),
    }


def _fmt(v: float) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


_UNIT = {"mm": " mm", "m": " m", "count": " 座"}


def _message(rule: dict, verdict: str, actual: Any, threshold: float, missing: set[str]) -> str:
    unit = _UNIT[rule["unit"]]
    bound = ("至少 " if rule["operator"] == ">=" else "不得超過 ") + _fmt(threshold) + unit
    if verdict == "needs_review":
        return f"需要補充資料才能判定：{'、'.join(_fact_labels()[m] for m in sorted(missing))}"
    word = "符合" if verdict == "pass" else "不符合"
    return f"實測 {_fmt(actual)}{unit}，規定{bound}，{word}"


def _citation(rule: dict, binding: list[dict]) -> dict:
    return {
        "law_code": rule["law_code"],
        "law_name": rule["law_name"],
        "article": rule["article"],
        "article_ref": rule["article_ref"],
        "source_quote": rule["source_quote"],
        "source_url": LAW_SINGLE_URL.format(flno=rule["article"], pcode=rule["law_code"]),
        "adjustments": [
            {"article_ref": a["article_ref"], "source_quote": a["source_quote"]} for a in binding
        ],
    }


# ---------------------------------------------------------------- context

def _derive(ctx: dict[str, Any], use: str | None) -> dict[str, Any]:
    """補上可以由其他欄位確定的事實；無法確定的保持缺漏。"""
    f = dict(ctx)
    f["use"] = use
    if f.get("is_basement") is None and f.get("floor_index") is not None:
        f["is_basement"] = f["floor_index"] < 0
    if f.get("building_floors") is None and (f.get("floor_index") or 0) >= 3:
        f["building_floors"] = f["floor_index"]  # 至少有這麼多層
    if use is not None:
        if use[0] != "H":
            f["is_dwelling"] = False
            f["is_collective_housing"] = False
        if use not in ("D", "D-3", "D-4", "D-5"):
            f["is_classroom_part"] = False
        if use[0] != "C":
            f["is_live_audience_studio"] = False
    if f.get("is_collective_housing") is False:
        f["is_duplex_inner_level"] = False
    return f


def _clean_context(ctx: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in ctx.items():
        k = ALIASES.get(k, k)
        if v is None:
            continue
        if k in TARGET_FIELDS.values() or k in (
            "floor_index", "building_floors", "habitable_area_sqm", "floor_area_sqm",
            "ward_area_sqm", "total_floor_area_sqm",
        ):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise InputError(f"{k} 必須是數字，收到 {v!r}")
            if k != "floor_index" and v < 0:
                raise InputError(f"{k} 不可為負數")
        out[k] = v
    if out.get("floor_index") == 0:
        raise InputError("floor_index 不可為 0：地面層為 1，地下一層為 -1")
    return out


def check_context(
    ctx: dict[str, Any],
    rules: list[dict],
    gate: dict | None = None,
    targets: set[str] | None = None,
) -> list[dict]:
    """檢查單一構件。多重用途逐一檢查，同一規則取最嚴重的結果。"""
    ctx = _clean_context(ctx)
    raw_uses = ctx.pop("building_use", None) or []
    if isinstance(raw_uses, str):
        raw_uses = [raw_uses]
    uses: list[str | None] = [normalize_use(u) for u in raw_uses] or [None]
    if targets is None:
        targets = {t for t, field in TARGET_FIELDS.items() if field in ctx}

    merged: dict[str, dict] = {}
    for use in uses:
        facts = _derive(ctx, use)
        gate_value = evaluate(gate, facts)
        for rule in rules:
            if rule["target"] not in targets:
                continue
            row = check_rule(rule, facts, gate_value)
            if row is None:
                continue
            old = merged.get(rule["rule_id"])
            if old is None or _RANK[row["status"]] > _RANK[old["status"]]:
                merged[rule["rule_id"]] = row
    return list(merged.values())


_FLOOR_KEYS = (
    "floor_index", "is_evacuation_floor", "is_directly_above_evacuation_floor",
    "habitable_area_sqm", "floor_area_sqm", "ward_area_sqm",
)
_BUILDING_KEYS = (
    "fire_resistant", "building_floors", "total_floor_area_sqm",
    "is_dwelling", "is_collective_housing",
)


def _element(base: dict, floor_id: str, obj: dict, suffix: str, fields: dict) -> dict:
    ctx = {**base, "context_id": obj.get("id") or f"{floor_id}-{suffix}", **fields}
    if obj.get("building_use"):
        ctx["building_use"] = obj["building_use"]
    return ctx


def expand_building(ir: dict[str, Any]) -> list[tuple[dict, set[str]]]:
    """Building JSON → [(context, 要檢查的 targets)]。欄位說明見 schemas/building_v1.json。"""
    ir = {ALIASES.get(k, k): v for k, v in ir.items()}
    floors = ir.get("floors")
    if not isinstance(floors, list) or not floors:
        raise InputError("缺少 floors")
    building = {k: ir.get(k) for k in _BUILDING_KEYS}
    if building["building_floors"] is None:
        # 沒給總樓層數時，至少有資料中出現過的最高樓層；不足 3 層則維持未知
        top = max((f.get("floor_index") or 0 for f in floors), default=0)
        building["building_floors"] = top if top >= 3 else None

    out: list[tuple[dict, set[str]]] = []
    for floor in floors:
        floor = {ALIASES.get(k, k): v for k, v in floor.items()}
        fid = floor.get("id") or f"F{floor.get('floor_index', '?')}"
        base = {
            **building,
            **{k: floor.get(k) for k in _FLOOR_KEYS},
            "building_use": floor.get("building_use") or ir.get("building_use"),
        }

        for i, e in enumerate(floor.get("exits") or [], 1):
            fields = {
                "exit_kind": e.get("kind"),
                "exit_width_mm": e.get("width_mm"),
                "exit_height_mm": e.get("height_mm"),
            }
            out.append((_element(base, fid, e, f"exit{i}", fields), {"exit.width_mm", "exit.height_mm"}))
        for i, c in enumerate(floor.get("corridors") or [], 1):
            c = {ALIASES.get(k, k): v for k, v in c.items()}
            fields = {
                "corridor_width_mm": c.get("width_mm"),
                "corridor_both_sides_habitable": c.get("both_sides_habitable"),
                "is_classroom_part": c.get("is_classroom_part"),
            }
            if c.get("habitable_area_sqm") is not None:
                fields["habitable_area_sqm"] = c["habitable_area_sqm"]
            out.append((_element(base, fid, c, f"corridor{i}", fields), {"corridor.width_mm"}))
        for i, r in enumerate(floor.get("rooms") or [], 1):
            fields = {
                "evac_walking_distance_m": (r.get("evac") or {}).get("walking_distance_m"),
                "is_duplex_inner_level": r.get("is_duplex_inner_level"),
                "is_live_audience_studio": r.get("is_live_audience_studio"),
            }
            out.append((_element(base, fid, r, f"room{i}", fields), {"evac.walking_distance_m"}))
        if "stairs" in floor:
            fields = {"stair_count": (floor["stairs"] or {}).get("direct_stair_count")}
            out.append((_element(base, fid, {}, "stairs", fields), {"stair.count"}))
    return out


# ---------------------------------------------------------------- 對外入口

def check(data: dict[str, Any], rules: list[dict] | None = None) -> dict[str, Any]:
    """檢查整棟建築（有 floors）或單一構件的扁平 context。"""
    if not isinstance(data, dict):
        raise InputError("輸入必須是 JSON 物件")
    bundle = load_bundle()
    if rules is None:
        rules = load_rules()
    gate = bundle["applicability"]["applies_when"]

    results: list[dict] = []
    if "floors" in data:
        for ctx, targets in expand_building(data):
            for row in check_context(ctx, rules, gate, targets):
                results.append({"context": ctx["context_id"], **row})
    else:
        ctx_id = data.get("context_id", "input")
        for row in check_context(data, rules, gate):
            results.append({"context": ctx_id, **row})

    groups = {
        "violations": [r for r in results if r["status"] == "fail"],
        "needs_review": [r for r in results if r["status"] == "needs_review"],
        "passes": [r for r in results if r["status"] == "pass"],
    }
    if groups["violations"]:
        overall = "fail"
    elif groups["needs_review"]:
        overall = "needs_review"
    elif groups["passes"]:
        overall = "pass"
    else:
        overall = "not_applicable"
    return {
        "overall": overall,
        "summary": {k: len(v) for k, v in groups.items()},
        "law_version": bundle["version"],
        **groups,
    }
