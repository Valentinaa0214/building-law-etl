// law_etl/rule_engine.py 的瀏覽器版。兩邊讀同一份規則檔，
// tests/test_web_parity.py 會用上千組輸入確認結果一致。
(function (root) {
  "use strict";

  const TARGET_FIELDS = {
    "exit.width_mm": "exit_width_mm",
    "exit.height_mm": "exit_height_mm",
    "corridor.width_mm": "corridor_width_mm",
    "evac.walking_distance_m": "evac_walking_distance_m",
    "stair.count": "stair_count",
  };
  const RANK = { fail: 3, needs_review: 2, pass: 1 };
  const compare = {
    ">=": (a, b) => a >= b, "<=": (a, b) => a <= b, ">": (a, b) => a > b,
    "<": (a, b) => a < b, "==": (a, b) => a === b, "!=": (a, b) => a !== b,
  };
  const known = (v) => v !== undefined && v !== null;

  function useIn(use, wanted) {
    if (!known(use)) return null;
    if (wanted.some((w) => use === w || use.startsWith(w + "-"))) return true;
    if (wanted.some((w) => w.startsWith(use + "-"))) return null;
    return false;
  }

  // 三值邏輯：回傳 [true | false | null, 造成未知的欄位]
  function evaluate(cond, facts) {
    if (!known(cond)) return [true, []];
    if (cond.not) {
      const [v, miss] = evaluate(cond.not, facts);
      return [v === null ? null : !v, miss];
    }
    if (cond.all || cond.any) {
      const isAll = Boolean(cond.all);
      const decisive = !isAll;
      let missing = [];
      for (const child of cond.all || cond.any) {
        const [v, miss] = evaluate(child, facts);
        if (v === decisive) return [decisive, []];
        if (v === null) missing = missing.concat(miss);
      }
      return missing.length ? [null, missing] : [isAll, []];
    }
    const actual = facts[cond.fact];
    if (cond.op === "in") {
      const v = useIn(actual, cond.value);
      return [v, v === null ? [cond.fact] : []];
    }
    if (!known(actual)) return [null, [cond.fact]];
    return [compare[cond.op](actual, cond.value), []];
  }

  function checkRule(rule, facts, gate) {
    let [applies, missing] = evaluate(rule.applies_when, facts);
    if (applies === false || gate[0] === false) return null;
    if (gate[0] === null) {
      applies = null;
      missing = missing.concat(gate[1]);
    }
    const certain = [rule.threshold], possible = [rule.threshold], applied = [];
    let adjMissing = [];
    for (const adj of rule.adjustments || []) {
      const [v, miss] = evaluate(adj.applies_when, facts);
      if (v !== false) possible.push(adj.threshold);
      if (v === true) {
        certain.push(adj.threshold);
        applied.push(adj);
      } else if (v === null) adjMissing = adjMissing.concat(miss);
    }
    const strictest = rule.operator[0] === "<" ? (l) => Math.min(...l) : (l) => Math.max(...l);
    const threshold = strictest(certain);
    const field = TARGET_FIELDS[rule.target];
    const actual = facts[field];
    const ok = (list) => list.every((t) => compare[rule.operator](actual, t));

    let status;
    if (!known(actual)) {
      status = "needs_review";
      missing = missing.concat(field);
    } else if (ok(possible)) {
      status = "pass";
      missing = [];
    } else if (ok(certain)) {
      status = "needs_review";
      missing = missing.concat(adjMissing);
    } else if (applies === null) {
      status = "needs_review";
    } else {
      status = "fail";
      missing = [];
    }
    const binding = applied.filter((a) => a.threshold === threshold && threshold !== rule.threshold);
    return {
      rule, status, threshold, binding,
      worstCase: strictest(possible), // 未知條件全部成立時的門檻，供畫面顯示
      actual: known(actual) ? actual : null,
      missing: [...new Set(missing)].sort(),
    };
  }

  function derive(ctx, use) {
    const f = { ...ctx, use };
    if (!known(f.is_basement) && known(f.floor_index)) f.is_basement = f.floor_index < 0;
    if (!known(f.building_floors) && f.floor_index >= 3) f.building_floors = f.floor_index;
    if (known(use)) {
      if (use[0] !== "H") {
        f.is_dwelling = false;
        f.is_collective_housing = false;
      }
      if (!["D", "D-3", "D-4", "D-5"].includes(use)) f.is_classroom_part = false;
      if (use[0] !== "C") f.is_live_audience_studio = false;
    }
    if (f.is_collective_housing === false) f.is_duplex_inner_level = false;
    return f;
  }

  // ctx 為扁平欄位；building_use 必須是已正規化的代碼（如 "B-2"）
  function checkContext(ctx, bundle) {
    const { building_use: raw, ...rest } = ctx;
    const uses = raw && raw.length ? raw : [null];
    const targets = Object.keys(TARGET_FIELDS).filter((t) => known(rest[TARGET_FIELDS[t]]));
    const merged = new Map();
    for (const use of uses) {
      const facts = derive(rest, use);
      const gate = evaluate(bundle.applicability.applies_when, facts);
      for (const rule of bundle.rules) {
        if (rule.review_status !== "active" || !targets.includes(rule.target)) continue;
        const row = checkRule(rule, facts, gate);
        if (!row) continue;
        const old = merged.get(rule.rule_id);
        if (!old || RANK[row.status] > RANK[old.status]) merged.set(rule.rule_id, row);
      }
    }
    return [...merged.values()];
  }

  const api = { checkContext, evaluate, TARGET_FIELDS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RuleEngine = api;
})(typeof self !== "undefined" ? self : this);
