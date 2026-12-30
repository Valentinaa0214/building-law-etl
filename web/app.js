(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const has = (v) => v !== undefined && v !== null;

  // [選項值, 用途類組, 名稱, 額外事實]
  const USES = [
    ["A-1", "A-1", "戲院、集會場所"], ["A-2", "A-2", "車站、候機室"],
    ["B-1", "B-1", "娛樂場所"], ["B-2", "B-2", "商場、百貨"], ["B-3", "B-3", "餐飲場所"], ["B-4", "B-4", "旅館"],
    ["C-1", "C-1", "特殊廠庫"], ["C-2", "C-2", "一般廠庫"],
    ["D-1", "D-1", "健身休閒"], ["D-2", "D-2", "文教設施"], ["D-3", "D-3", "國小校舍"],
    ["D-4", "D-4", "國中以上校舍"], ["D-5", "D-5", "補教托育"], ["E", "E", "宗教、殯葬"],
    ["F-1", "F-1", "醫療照護"], ["F-2", "F-2", "社會福利"], ["F-3", "F-3", "兒童福利"], ["F-4", "F-4", "戒護場所"],
    ["G-1", "G-1", "金融證券"], ["G-2", "G-2", "辦公場所"], ["G-3", "G-3", "店舖診所"],
    ["H-1", "H-1", "宿舍安養"],
    ["H-2a", "H-2", "集合住宅", { is_dwelling: true, is_collective_housing: true }],
    ["H-2b", "H-2", "獨棟、連棟住宅", { is_dwelling: true, is_collective_housing: false }],
    ["I", "I", "危險物品"],
  ];
  const EMPTY = {
    use: "B-2", floor: "", total: "", fire: "", kind: "building_to_outdoor", walk: "", stairs: "", corridor: "", exit: "",
    area: "", room: "", ward: "", both: false, classroom: false, studio: false, duplex: false,
  };
  const EXAMPLES = [
    ["16 樓商場", "樓層高，距離上限變嚴", { floor: 16, fire: "yes", walk: 28, stairs: 2, corridor: 1800, exit: 1200, area: 1200, room: 900, both: true }],
    ["商場大門", "1.5 公尺寬，夠嗎", { floor: 1, fire: "yes", corridor: 2000, exit: 1500, area: 1200, room: 900, both: true }],
    ["7 樓公寓", "全部符合的樣子", { use: "H-2a", floor: 7, fire: "yes", walk: 32, stairs: 1, corridor: 1200, exit: 900, area: 220, room: 180, both: true }],
    ["國小教室", "走廊標準和別人不同", { use: "D-3", floor: 3, fire: "yes", walk: 40, stairs: 2, corridor: 2200, exit: 1200, area: 900, room: 700, both: true, classroom: true }],
    ["老舊辦公室", "不知道構造時怎麼判", { use: "G-2", floor: 6, fire: "", walk: 42, stairs: 2, corridor: 1600, exit: 1000, area: 500, room: 380, both: true }],
  ];
  const NUMBERS = ["floor", "total", "walk", "stairs", "corridor", "exit", "area", "room", "ward"];
  const CHECKS = ["both", "classroom", "studio", "duplex"];
  const WHOLE = new Set(["floor", "total", "stairs"]);
  const UNIT = { mm: " mm", m: " m", count: " 座" };
  const ICON = {
    pass: '<circle cx="11" cy="11" r="9.5"/><path d="M6.5 11.3l3 3 6-6.4"/>',
    fail: '<circle cx="11" cy="11" r="9.5"/><path d="M7.5 7.5l7 7m0-7l-7 7"/>',
    needs_review: '<circle cx="11" cy="11" r="9.5"/><path d="M8.2 8.6a2.8 2.8 0 1 1 4 2.6c-.8.4-1.2.9-1.2 1.8M11 15.8v.1"/>',
  };
  const WORD = { pass: "符合", fail: "不符合", needs_review: "需人工確認" };

  const form = $("form");
  let picked = 0;

  $("use").innerHTML = USES.map(([v, code, name]) => `<option value="${v}">${name}（${code}）</option>`).join("");
  $("ex").innerHTML = EXAMPLES.map(([name, note], i) => `<button type="button" data-i="${i}"><b>${name}</b><span>${note}</span></button>`).join("");
  $("n").textContent = RULE_BUNDLE.rule_count;
  $("ver").textContent = RULE_BUNDLE.version;
  $("nc").innerHTML = RULE_BUNDLE.not_covered.map((x) => {
    const [a, b] = x.article.split("-");
    return `<li>第${esc(a)}條${b ? `之${esc(b)}` : ""}：${esc(x.text)}</li>`;
  }).join("");

  function fill(values) {
    const v = { ...EMPTY, ...values };
    for (const id of [...NUMBERS, "use", "kind"]) $(id).value = v[id];
    for (const id of CHECKS) $(id).checked = v[id];
    for (const r of form.elements.fire) r.checked = r.value === v.fire;
  }

  // 讀表單；空白 = 不知道，格式錯誤另外標示
  function read() {
    const v = {}, errors = {};
    for (const id of NUMBERS) {
      const el = $(id);
      if (el.validity.badInput) { errors[id] = "請輸入數字"; continue; }
      if (el.value.trim() === "") continue;
      const n = Number(el.value);
      if (WHOLE.has(id) && !Number.isInteger(n)) errors[id] = "請輸入整數";
      else if (id !== "floor" && n < 0) errors[id] = "不能是負數";
      else v[id] = n;
    }
    if (v.floor === 0) { errors.floor = "地面層填 1，地下一樓填 -1"; delete v.floor; }
    if (has(v.room) && has(v.area) && v.room > v.area) { errors.room = "不能大於樓地板面積"; delete v.room; }
    if (has(v.total) && has(v.floor) && v.floor > v.total) { errors.total = "不能小於所在樓層"; delete v.total; }
    for (const id of CHECKS) v[id] = $(id).checked;
    v.kind = $("kind").value || undefined;
    v.fire = form.elements.fire.value;
    [, v.code, v.name, v.extra] = USES.find((u) => u[0] === $("use").value);
    v.ground = v.floor === 1;
    return [v, errors];
  }

  function contexts(v) {
    const known = has(v.floor);
    const base = {
      building_use: [v.code], floor_index: v.floor,
      is_evacuation_floor: known ? v.ground : undefined,
      is_directly_above_evacuation_floor: known ? v.floor === 2 : undefined,
      floor_area_sqm: v.area, habitable_area_sqm: v.room, ward_area_sqm: v.ward,
      building_floors: "CI".includes(v.code[0]) ? v.total : undefined,
      fire_resistant: v.fire === "" ? undefined : v.fire === "yes",
      is_classroom_part: v.classroom, is_live_audience_studio: v.studio, is_duplex_inner_level: v.duplex,
      corridor_both_sides_habitable: v.both, ...v.extra,
    };
    const kind = !known ? undefined : v.ground ? v.kind : "floor_exit";
    const list = [];
    if (!v.ground) list.push({ ...base, evac_walking_distance_m: v.walk });
    list.push({ ...base, exit_width_mm: v.exit, exit_kind: kind }, { ...base, corridor_width_mm: v.corridor });
    if (!v.ground) list.push({ ...base, stair_count: v.stairs });
    return list;
  }

  const limitText = (r) => (r.rule.operator === ">=" ? "至少 " : "上限 ")
    + (r.status === "needs_review" && r.worstCase !== r.threshold ? `${r.worstCase} 或 ` : "") + r.threshold + UNIT[r.rule.unit];
  const SHORT = { "exit.width_mm": "出入口寬度", "corridor.width_mm": "走廊寬度", "stair.count": "直通樓梯數" };

  function update() {
    const [v, errors] = read();
    for (const el of form.querySelectorAll("[data-show]")) {
      el.hidden = !el.dataset.show.split(" ").some((k) =>
        k === "ground" ? v.ground : k === "upper" ? !v.ground
          : k === "collective" ? v.extra && v.extra.is_collective_housing && !v.ground
            : v.code === k || v.code.startsWith(k + "-"));
    }
    for (const id of NUMBERS) {
      const bad = errors[id] || "";
      if ($(id + "-e").textContent !== bad) $(id + "-e").textContent = bad;
      $(id).closest(".f").classList.toggle("bad", Boolean(bad));
      $(id).setAttribute("aria-invalid", Boolean(bad));
    }
    document.querySelectorAll("#ex button").forEach((b, i) => b.setAttribute("aria-pressed", i === picked));

    const rows = contexts(v).flatMap((c) => RuleEngine.checkContext(c, RULE_BUNDLE));
    render(v, rows);
  }

  function render(v, rows) {
    const by = (s) => rows.filter((r) => r.status === s);
    const fail = by("fail"), ask = by("needs_review"), pass = by("pass");
    const state = fail.length ? "fail" : ask.length ? "needs_review" : pass.length ? "pass" : "empty";
    const sum = state === "fail" ? `${fail.length} 項不符合`
      : state === "needs_review" ? `${ask.length} 項需要更多資料`
        : state === "pass" ? "檢查的項目都符合" : "填入尺寸，開始檢查";
    $("sum").textContent = $("bar-s").textContent = sum;
    $("sign").className = "sign " + state;
    $("bar").className = "bar " + state;

    $("list").innerHTML = [...fail, ...ask, ...pass].map((r) => {
      const quotes = [r.rule, ...r.binding];
      return `<details class="row ${r.status}"${r.status === "pass" ? "" : " open"}>
        <summary><svg viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" role="img" aria-label="${WORD[r.status]}">${ICON[r.status]}</svg>
          <span class="t">${esc(r.rule.title)}</span>
          <span class="n"><b>${r.actual}${UNIT[r.rule.unit]}</b><span>${limitText(r)}</span></span></summary>
        <div class="q">${r.status === "needs_review" ? `<p>要先知道：${r.missing.map((m) => esc(RULE_BUNDLE.facts[m])).join("、")}</p>` : ""}
          ${quotes.map((q) => `<p>「${esc(q.source_quote)}」<br><a href="https://law.moj.gov.tw/LawClass/LawSingle.aspx?flno=${r.rule.article}&pcode=${RULE_BUNDLE.law_code}">${esc(q.article_ref)}</a></p>`).join("")}</div>
      </details>`;
    }).join("") || (state === "empty" ? "" : '<p class="none">沒有適用的規則。</p>');

    stage(v, rows, state);
  }

  // ---- 小綠人 ----
  const svg = $("run");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let scene = null, frame = 0, width = 0;

  // 以關節角度算出跑步姿勢。往左跑；stride 0 為站立
  function figure(x, y, s, phase, stride) {
    const at = (p, len, ang) => [p[0] - len * Math.sin(ang), p[1] + len * Math.cos(ang)];
    const hip = [0, -42], neck = [-9 * stride, -71], rest = 1 - stride;
    const path = (...pts) => "M" + pts.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L");
    const leg = (ph) => {
      const side = Math.sin(ph) > 0 ? -1 : 1, top = [hip[0] + 5.5 * side * rest, hip[1]];
      const a = stride * (0.28 + 0.8 * Math.sin(ph)) - rest * 0.04 * side;
      const knee = at(top, 21, a);
      return path(top, knee, at(knee, 21, a - stride * (0.45 + 0.65 * Math.max(0, Math.cos(ph - 0.4)))));
    };
    const arm = (ph) => {
      const side = Math.sin(ph) > 0 ? -1 : 1;
      const a = stride * -0.95 * Math.sin(ph) - rest * 0.22 * side;
      const top = [neck[0] + 7.5 * side * rest, neck[1] + 3], elbow = at(top, 15, a);
      return path(top, elbow, at(elbow, 14, a + stride * 1.35));
    };
    return `<g transform="translate(${x.toFixed(1)} ${y}) scale(${s})" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
      <g stroke-width="7.5"><path d="${arm(phase)}"/><path d="${arm(phase + Math.PI)}"/></g>
      <g stroke-width="10"><path d="${leg(phase)}"/><path d="${leg(phase + Math.PI)}"/></g>
      <path d="${path(neck, hip)}" stroke-width="14"/><circle cx="${(neck[0] - 5 * stride).toFixed(1)}" cy="${neck[1] - 17}" r="9.5" fill="currentColor" stroke="none"/></g>`;
  }

  function stage(v, rows, state) {
    const walk = rows.find((r) => r.rule.target === "evac.walking_distance_m" && r.actual !== null);
    const exit = rows.filter((r) => r.rule.target === "exit.width_mm").sort((a, b) => (a.status === "fail" ? -1 : 1))[0];
    let say = "", next;
    if (walk) {
      const over = walk.actual - walk.threshold, unsure = walk.status === "needs_review";
      const maybe = unsure && walk.worstCase < walk.actual;
      const stop = walk.status === "fail" ? walk.threshold / walk.actual : maybe ? walk.worstCase / walk.actual : 1;
      const why = walk.binding.length ? `（${walk.binding.map((b) => b.label).join("、")}）` : "";
      say = walk.status === "fail" ? `走到 ${walk.threshold} m 就到上限${why}，離樓梯還有 ${+over.toFixed(1)} m。`
        : unsure ? `走 ${walk.actual} m 能不能過，要看${walk.missing.map((m) => RULE_BUNDLE.facts[m].replace(/^是否為?/, "是不是")).join("、")}。${maybe ? `最嚴的情況，上限只有 ${walk.worstCase} m。` : ""}`
          : `${walk.actual} m 走到樓梯口，在 ${walk.threshold} m 上限內${why}。`;
      next = { key: `w${walk.actual}|${walk.threshold}|${walk.status}`, stop, unsure, from: `最遠處 ${walk.actual} m`, to: "樓梯口" };
      if (walk.status === "fail") next.mark = `上限 ${walk.threshold} m`;
      if (maybe) next.mark = `可能的上限 ${walk.worstCase} m`;
    } else if (v.ground && exit) {
      const bad = exit.status !== "pass";
      say = exit.status === "fail" ? `大門寬 ${exit.actual} mm，規定至少 ${exit.threshold} mm。`
        : bad ? "要先知道出入口類型，才能判定寬度。" : `出入口寬 ${exit.actual} mm，達到至少 ${exit.threshold} mm。`;
      if (exit.status === "fail" && v.kind === "stair_to_outdoor") say = say.replace("大門", "樓梯出口");
      next = { key: `e${exit.actual}|${exit.threshold}|${exit.status}`, stop: bad ? 0.86 : 1, from: "室內", to: "屋外" };
    } else {
      say = state === "empty" ? "" : "填入步行距離，就能看到逃生路線。";
      next = { key: "none", stop: 0, from: "", to: v.ground ? "屋外" : "樓梯口" };
    }
    // 小綠人走得到，但其他項目不合格時，說清楚是哪一項
    const others = [...new Set(rows.filter((r) => r.status === "fail").map((r) => SHORT[r.rule.target]).filter(Boolean))];
    if (walk && walk.status !== "fail" && others.length) say += `不符合的是${others.join("、")}。`;
    $("say").textContent = say;
    next.lit = state === "pass";
    const replay = !scene || scene.key !== next.key;
    scene = next;
    svg.setAttribute("aria-label", say || "逃生路線示意");
    cancelAnimationFrame(frame);
    if (!replay || still.matches || next.stop === 0) return paint(1);
    const t0 = performance.now(), ms = 700 + 1300 * next.stop;
    const tick = (t) => {
      const p = Math.min(1, (t - t0) / ms);
      paint(p);
      if (p < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
  }

  function paint(p) {
    const W = Math.max(svg.clientWidth || svg.parentNode.clientWidth - 40, 240), small = W < 480;
    const H = small ? 184 : 220, base = H - 44, s = small ? 0.98 : 1.22;
    const dw = small ? 64 : 84, dh = small ? 114 : 142, dx = small ? 8 : 14;
    const door = dx + dw / 2, start = W - (small ? 26 : 40), len = start - door;
    const eased = p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p);
    const x = start - len * scene.stop * eased;
    const done = p >= 1, blocked = scene.stop < 1;
    const stride = scene.stop === 0 ? 0 : blocked ? 1 - Math.max(0, (p - 0.88) / 0.12) : 1;
    const phase = done ? Math.PI * 0.5 : Math.PI * 0.5 + (1 - eased) * scene.stop * len / (small ? 15 : 18);
    const bg = scene.lit ? "var(--lit)" : "var(--unlit)";
    const fs = small ? 13 : 15, end = start - len * scene.stop;
    const body = figure(x, base - 5, s, phase, stride);
    const label = (tx, t, a) => `<text x="${tx}" y="${H - 14}" font-size="${fs}" text-anchor="${a}">${esc(t)}</text>`;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = `<defs><clipPath id="dr"><rect x="${dx}" y="${base - dh}" width="${dw}" height="${dh}"/></clipPath></defs>
      <rect x="${dx}" y="${base - dh}" width="${dw}" height="${dh}" fill="#fff"/>
      <path d="M0 ${base}H${W}" stroke="#fff" stroke-width="3"/>
      ${scene.mark ? `<path d="M${dx + dw + 10} ${base - 14}H${end - (small ? 20 : 30)}" stroke="${scene.unsure ? "#ffd27a" : "#ff9a92"}" stroke-width="4" stroke-dasharray="0.1 12" stroke-linecap="round"/>
        <path d="M${end} ${base}v10" stroke="#fff" stroke-width="3"/>` : ""}
      ${scene.stop > 0 && start - x > 50 ? `<path d="M${start} ${base - 14}H${Math.max(x + (small ? 30 : 40), dx + dw + 12)}" stroke="#fff" stroke-opacity=".45" stroke-width="4" stroke-dasharray="0.1 12" stroke-linecap="round"/>` : ""}
      <g color="#fff">${body}</g><g style="color:${bg};transition:color .35s" clip-path="url(#dr)">${body}</g>
      ${label(dx, scene.to, "start")}${label(W, scene.from, "end")}
      ${scene.mark && end > dx + 130 && end < W - 190 ? label(end, scene.mark, "middle") : ""}`;
  }

  // ---- 事件 ----
  form.addEventListener("input", () => { picked = -1; update(); });
  form.addEventListener("submit", (e) => e.preventDefault());
  $("ex").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    picked = Number(b.dataset.i);
    scene = null; // 換範例時重跑一次
    fill(EXAMPLES[picked][2]);
    update();
  });
  $("clear").addEventListener("click", () => { picked = -1; fill({}); update(); $("floor").focus(); });
  new ResizeObserver(() => {
    if (svg.parentNode.clientWidth === width) return;
    width = svg.parentNode.clientWidth;
    if (scene) paint(1);
  }).observe(svg.parentNode);

  new IntersectionObserver(([e]) => { $("bar").hidden = e.isIntersecting; }, { threshold: 0.4 }).observe($("sign"));

  fill(EXAMPLES[0][2]);
  update();
})();
