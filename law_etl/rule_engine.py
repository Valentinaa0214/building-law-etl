"""MVP Rule Engine — deterministic 合規判定。

載入 `review_status=active` 規則，對 Building IR / 檢核 context 輸出 violations。
"""

from __future__ import annotations

import json
import os
from typing import Any

from .config import LAW_SINGLE_URL

DEFAULT_RULES_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data",
    "mvp",
    "mvp_rules_active_v0.json",
)

TARGET_FIELDS = {
    "exit.width_mm": "exit_width_mm",
    "exit.height_mm": "exit_height_mm",
    "corridor.width_mm": "corridor_width_mm",
    "evac.walking_distance_m": "evac_walking_distance_m",
    "stair.count": "stair_count",
}


def load_rules(path: str = DEFAULT_RULES_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        bundle = json.load(f)
    rules = bundle["rules"] if isinstance(bundle, dict) and "rules" in bundle else bundle
    return [r for r in rules if r.get("review_status") == "active"]


def _compare(actual: float, operator: str, threshold: float) -> bool:
    if operator == ">=":
        return actual >= threshold
    if operator == "<=":
        return actual <= threshold
    if operator == ">":
        return actual > threshold
    if operator == "<":
        return actual < threshold
    if operator == "==":
        return actual == threshold
    if operator == "!=":
        return actual != threshold
    raise ValueError(f"未知 operator: {operator}")


def _normalize_uses(uses: list[str] | None) -> set[str]:
    if not uses:
        return set()
    return {u.strip().upper().replace("_", "-") for u in uses}


def _match_building_use(rule_uses: list[str], ctx_uses: list[str]) -> bool:
    if not rule_uses:
        return True
    rule_set = _normalize_uses(rule_uses)
    ctx_set = _normalize_uses(ctx_uses)
    if not ctx_set:
        return False
    return bool(rule_set.intersection(ctx_set))


def _parse_exclude(condition: str) -> set[str]:
    raw = condition.split("=", 1)[1]
    return _normalize_uses([x.strip() for x in raw.split(",") if x.strip()])


def _match_condition(condition: str, ctx: dict[str, Any]) -> bool:
    if condition == "location=evacuation_floor":
        return ctx.get("is_evacuation_floor") is True
    if condition == "location=non_evacuation_floor":
        return ctx.get("is_evacuation_floor") is False
    if condition == "floor!=evacuation_floor":
        return ctx.get("is_evacuation_floor") is False
    if condition.startswith("floor_index>="):
        need = int(condition.split(">=", 1)[1])
        return int(ctx.get("floor_index") or 0) >= need
    if condition == "corridor.both_sides_habitable":
        return ctx.get("corridor_both_sides_habitable") is True
    if condition == "corridor.other":
        return ctx.get("corridor_both_sides_habitable") is not True
    if condition.startswith("room_floor_area_sqm>="):
        need = float(condition.split(">=", 1)[1])
        return float(ctx.get("adjacent_room_floor_area_sqm") or 0) >= need
    if condition.startswith("exclude="):
        excluded = _parse_exclude(condition)
        ctx_set = _normalize_uses(ctx.get("building_use"))
        return not ctx_set.intersection(excluded)
    # MVP：未實作的 condition 不阻擋規則（由 notes/S2 細化）
    return True


def matches_scope(rule: dict, ctx: dict[str, Any]) -> bool:
    scope = rule.get("scope") or {}
    if not _match_building_use(scope.get("building_use") or [], ctx.get("building_use") or []):
        return False
    for cond in scope.get("conditions") or []:
        if not _match_condition(cond, ctx):
            return False
    return True


def _citation(rule: dict) -> dict[str, str]:
    flno = str(rule.get("article", ""))
    law_code = rule.get("law_code", "")
    return {
        "law_code": law_code,
        "law_name": rule.get("law_name", ""),
        "article": flno,
        "source_quote": rule.get("source_quote", ""),
        "source_url": LAW_SINGLE_URL.format(flno=flno, pcode=law_code),
    }


def _actual_from_ctx(rule: dict, ctx: dict[str, Any]) -> float | None:
    target = rule.get("target", "")
    key = TARGET_FIELDS.get(target, target.replace(".", "_"))
    if key not in ctx and target not in ctx:
        return None
    val = ctx.get(key, ctx.get(target))
    if val is None:
        return None
    return float(val)


def check_context(ctx: dict[str, Any], rules: list[dict]) -> dict[str, Any]:
    """對單一檢核 context 跑所有 applicable 規則。"""
    violations: list[dict] = []
    passes: list[dict] = []
    skipped: list[dict] = []

    for rule in rules:
        if not matches_scope(rule, ctx):
            skipped.append({"rule_id": rule["rule_id"], "reason": "scope_mismatch"})
            continue

        actual = _actual_from_ctx(rule, ctx)
        if actual is None:
            skipped.append({"rule_id": rule["rule_id"], "reason": "missing_target"})
            continue

        threshold = float(rule["threshold"])
        ok = _compare(actual, rule["operator"], threshold)
        row = {
            "rule_id": rule["rule_id"],
            "target": rule["target"],
            "actual": actual,
            "threshold": threshold,
            "operator": rule["operator"],
            "unit": rule.get("unit", ""),
            "severity": rule.get("severity", "medium"),
            "citation": _citation(rule),
        }
        if ok:
            row["status"] = "pass"
            passes.append(row)
        else:
            row["status"] = "fail"
            row["message"] = (
                f"{rule['target']} {actual}{rule.get('unit', '')} "
                f"未滿足 {rule['operator']} {threshold}{rule.get('unit', '')}"
            )
            violations.append(row)

    return {
        "violations": violations,
        "passes": passes,
        "skipped": skipped,
    }


def check(building_ir: dict[str, Any], rules: list[dict] | None = None) -> dict[str, Any]:
    """對 Building IR 檢核；若 IR 已是 flat check context 則直接檢查。"""
    rules = rules or load_rules()

    if any(k in building_ir for k in TARGET_FIELDS.values()) or any(
        k in building_ir for k in TARGET_FIELDS
    ):
        return check_context(building_ir, rules)

    contexts = expand_ir_contexts(building_ir)
    all_violations: list[dict] = []
    all_passes: list[dict] = []
    all_skipped: list[dict] = []

    for ctx in contexts:
        result = check_context(ctx, rules)
        for v in result["violations"]:
            v["context"] = ctx.get("context_id", "")
            all_violations.append(v)
        for p in result["passes"]:
            p["context"] = ctx.get("context_id", "")
            all_passes.append(p)
        all_skipped.extend(result["skipped"])

    return {
        "violations": all_violations,
        "passes": all_passes,
        "skipped": all_skipped,
    }


def expand_ir_contexts(building_ir: dict[str, Any]) -> list[dict[str, Any]]:
    """將 floors[] IR 展開成多個檢核 context。"""
    contexts: list[dict[str, Any]] = []
    meta = {
        "building_use": building_ir.get("building_use") or [],
        "fire_resistant_structure": building_ir.get("fire_resistant_structure"),
    }

    for floor in building_ir.get("floors") or []:
        floor_index = floor.get("floor_index")
        is_evac = floor.get("is_evacuation_floor")
        base = {
            **meta,
            "floor_index": floor_index,
            "is_evacuation_floor": is_evac,
            "context_id": floor.get("id") or f"F-{floor_index}",
        }

        for exit_obj in floor.get("exits") or []:
            ctx = {
                **base,
                "context_id": exit_obj.get("id") or base["context_id"],
                "exit_width_mm": exit_obj.get("width_mm"),
                "exit_height_mm": exit_obj.get("height_mm"),
            }
            contexts.append(ctx)

        for corridor in floor.get("corridors") or []:
            ctx = {
                **base,
                "context_id": corridor.get("id") or base["context_id"],
                "corridor_width_mm": corridor.get("width_mm"),
                "corridor_both_sides_habitable": corridor.get("both_sides_habitable"),
                "adjacent_room_floor_area_sqm": corridor.get("adjacent_room_floor_area_sqm"),
            }
            contexts.append(ctx)

        for room in floor.get("rooms") or []:
            evac = room.get("evac") or {}
            if "walking_distance_m" not in evac:
                continue
            ctx = {
                **base,
                "context_id": room.get("id") or base["context_id"],
                "evac_walking_distance_m": evac.get("walking_distance_m"),
            }
            contexts.append(ctx)

        stairs = floor.get("stairs") or {}
        if "direct_stair_count" in stairs:
            ctx = {
                **base,
                "stair_count": stairs.get("direct_stair_count"),
            }
            contexts.append(ctx)

    return contexts or [{**meta, "context_id": "default"}]
