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
    ["H-2", "H-2", "住宅，類型不確定"],
    ["I", "I", "危險物品"],
  ];
  const EMPTY = {
    use: "B-2", floor: "", total: "", fire: "", kind: "building_to_outdoor", walk: "", stairs: "", corridor: "", exit: "",
    area: "", room: "", ward: "", both: "", classroom: "", studio: "", duplex: "",
  };
  const EXAMPLES = [
    ["16 樓商場", "樓層高，距離上限變嚴", { floor: 16, fire: "yes", walk: 28, stairs: 2, corridor: 1800, exit: 1200, area: 1200, room: 900, both: "yes" }],
    ["商場大門", "1.5 公尺寬，夠嗎", { floor: 1, fire: "yes", corridor: 2000, exit: 1500, area: 1200, room: 900, both: "yes" }],
    ["7 樓公寓", "全部符合的樣子", { use: "H-2a", floor: 7, fire: "yes", walk: 32, stairs: 1, corridor: 1200, exit: 900, area: 220, room: 180, both: "yes" }],
    ["國小教室", "走廊標準和別人不同", { use: "D-3", floor: 3, fire: "yes", walk: 40, stairs: 2, corridor: 2200, exit: 1200, area: 900, room: 700, both: "yes", classroom: "yes" }],
    ["老舊辦公室", "不知道構造時怎麼判", { use: "G-2", floor: 6, fire: "", walk: 42, stairs: 2, corridor: 1600, exit: 1000, area: 500, room: 380, both: "yes" }],
  ];
  const NUMBERS = ["floor", "total", "walk", "stairs", "corridor", "exit", "area", "room", "ward"];
  const CHOICES = ["fire", "both", "classroom", "studio", "duplex"];
  const WHOLE = new Set(["floor", "total", "stairs"]);
  const UNIT = { mm: " mm", m: " m", count: " 座" };
  const ICON = {
    pass: '<circle cx="11" cy="11" r="9.5"/><path d="M6.5 11.3l3 3 6-6.4"/>',
    fail: '<circle cx="11" cy="11" r="9.5"/><path d="M7.5 7.5l7 7m0-7l-7 7"/>',
    needs_review: '<circle cx="11" cy="11" r="9.5"/><path d="M8.2 8.6a2.8 2.8 0 1 1 4 2.6c-.8.4-1.2.9-1.2 1.8M11 15.8v.1"/>',
  };
  const WORD = { pass: "符合", fail: "不符合", needs_review: "需人工確認" };

  const form = $("form");
  const examples = () => EXAMPLES.map(([name, note, values]) => ({ name, note, values: { ...EMPTY, ...values } }));
  let items = examples();
  let file = null; // 上傳後為檔名，items 換成檔案裡的樓層
  let picked = 0;

  $("use").innerHTML = USES.map(([v, code, name]) => `<option value="${v}">${name}（${code}）</option>`).join("");
  for (const el of form.querySelectorAll(".seg")) {
    el.innerHTML = [["yes", "是"], ["no", "不是"], ["", "不確定"]].map(([v, t]) =>
      `<label><input type="radio" name="${el.dataset.name}" value="${v}">${t}</label>`).join("");
  }
  $("n").textContent = RULE_BUNDLE.rule_count;
  $("ver").textContent = RULE_BUNDLE.version;
  $("nc").innerHTML = RULE_BUNDLE.not_covered.map((x) => {
    const [a, b] = x.article.split("-");
    return `<li>第${esc(a)}條${b ? `之${esc(b)}` : ""}：${esc(x.text)}</li>`;
  }).join("");

  function fill(v) {
    for (const id of [...NUMBERS, "use", "kind"]) $(id).value = v[id];
    for (const id of CHOICES) for (const r of form.elements[id]) r.checked = r.value === v[id];
  }

  function formValues() {
    const v = {};
    for (const id of NUMBERS) v[id] = $(id).validity.badInput ? "?" : $(id).value.trim();
    for (const id of ["use", "kind"]) v[id] = $(id).value;
    for (const id of CHOICES) v[id] = form.elements[id].value;
    return v;
  }

  // 表單值 → [引擎用的值, 錯誤]。空白 = 不知道
  function parse(values) {
    const v = {}, errors = {};
    for (const id of NUMBERS) {
      const raw = String(values[id]);
      if (raw === "") continue;
      const n = Number(raw);
      if (Number.isNaN(n)) errors[id] = "請輸入數字";
      else if (WHOLE.has(id) && !Number.isInteger(n)) errors[id] = "請輸入整數";
      else if (id !== "floor" && n < 0) errors[id] = "不能是負數";
      else if ((id === "corridor" || id === "exit") && n > 0 && n < 100) errors[id] = "單位是 mm，1.8 公尺請填 1800";
      else v[id] = n;
    }
    if (v.floor === 0) { errors.floor = "地面層填 1，地下一樓填 -1"; delete v.floor; }
    if (has(v.room) && has(v.area) && v.room > v.area) { errors.room = "不能大於樓地板面積"; delete v.room; }
    if (has(v.total) && has(v.floor) && v.floor > v.total) { errors.total = "不能小於所在樓層"; delete v.total; }
    for (const id of CHOICES) v[id] = values[id] === "" ? undefined : values[id] === "yes";
    v.kind = values.kind || undefined;
    [, v.code, v.name, v.extra] = USES.find((u) => u[0] === values.use);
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
      fire_resistant: v.fire,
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

  const stateOf = (rows) => (rows.some((r) => r.status === "fail") ? "fail"
    : rows.some((r) => r.status === "needs_review") ? "needs_review" : rows.length ? "pass" : "empty");

  function evaluate(values) {
    const [v, errors] = parse(values);
    const rows = contexts(v).flatMap((c) => RuleEngine.checkContext(c, RULE_BUNDLE));
    return { v, errors, rows, state: stateOf(rows) };
  }

  function update() {
    const values = formValues();
    if (file && picked >= 0) items[picked].values = { ...items[picked].values, ...values };
    const { v, errors, rows, state } = evaluate(values);
    for (const el of form.querySelectorAll("[data-show]")) {
      el.hidden = !el.dataset.show.split(" ").some((k) =>
        k === "ground" ? v.ground : k === "upper" ? !v.ground
          : k === "collective" ? v.code === "H-2" && !(v.extra && !v.extra.is_collective_housing) && !v.ground
            : v.code === k || v.code.startsWith(k + "-"));
    }
    for (const id of NUMBERS) {
      const bad = errors[id] || "";
      if ($(id + "-e").textContent !== bad) $(id + "-e").textContent = bad;
      $(id).closest(".f").classList.toggle("bad", Boolean(bad));
      $(id).setAttribute("aria-invalid", Boolean(bad));
    }
    cards();
    render(v, rows, state);
  }

  // 上方卡片：平常是範例，上傳後是檔案裡的每層樓
  const floorName = (n) => (n === "" ? "樓層未填" : Number(n) < 0 ? `地下 ${-n} 樓` : `${n} 樓`);
  function cards() {
    const NOTE = { pass: "符合", empty: "沒有可檢查的尺寸" };
    let bad = 0, ask = 0;
    const html = items.map((it, i) => {
      let name = it.name, note = it.note, cls = "";
      if (file) {
        const r = evaluate(it.values), n = (s) => r.rows.filter((x) => x.status === s).length;
        cls = r.state;
        bad += r.state === "fail";
        ask += r.state === "needs_review";
        name = `${floorName(it.values.floor)} ${r.v.name}`;
        note = Object.keys(r.errors).length ? "有欄位要修正" : r.state === "fail" ? `${n("fail")} 項不符合`
          : r.state === "needs_review" ? `${n("needs_review")} 項要補資料` : NOTE[r.state];
      }
      return `<button type="button" data-i="${i}" aria-pressed="${i === picked}"><b>${esc(name)}</b><span class="${cls}">${esc(note)}</span></button>`;
    }).join("");
    if ($("ex").dataset.html !== html) {
      const at = $("ex").contains(document.activeElement) ? document.activeElement.dataset.i : null, x = $("ex").scrollLeft;
      $("ex").innerHTML = $("ex").dataset.html = html;
      $("ex").scrollLeft = x;
      if (at !== null) $("ex").querySelector(`[data-i="${at}"]`)?.focus({ preventScroll: true });
    }
    if (file) {
      $("up-s").textContent = `${file}：共 ${items.length} 層，` + ([bad && `${bad} 層不符合`, ask && `${ask} 層要補資料`].filter(Boolean).join("，") || "檢查的項目都符合");
    }
  }

  function render(v, rows, state) {
    const by = (s) => rows.filter((r) => r.status === s);
    const fail = by("fail"), ask = by("needs_review"), pass = by("pass");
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

  // ---- 上傳 ----
  function useOf(raw, collective) {
    const s = String(raw).normalize("NFKC").toUpperCase().replace(/[\s_‐‑–—−-]+/g, "-");
    const m = /^([A-I])-?(\d)?/.exec(s);
    const code = m ? m[1] + (m[2] ? "-" + m[2] : "") : null;
    if (code === "H-2") return collective === "yes" ? "H-2a" : collective === "no" ? "H-2b" : "H-2";
    const byCode = USES.find((u) => u[0] === code);
    const byName = USES.filter((u) => u[2].split("、").some((n) => String(raw).includes(n)));
    return byCode ? byCode[0] : byName.length === 1 ? byName[0][0] : null;
  }

  function openFloors(name, { floors, problems }) {
    const list = [], notes = [...problems];
    for (const { line, collective, use, ...rest } of floors) {
      const known = useOf(use, collective);
      if (known === null) notes.push(`第 ${line} 列的用途「${use}」不認得，已略過。請填類組代碼，例如 B-2`);
      else list.push({ values: { ...EMPTY, kind: "", ...rest, use: known } });
    }
    if (!list.length) throw new Error(notes.join("；") || "沒有可以檢查的樓層。");
    items = list;
    file = name;
    picked = Math.max(0, items.findIndex((it) => evaluate(it.values).state === "fail"));
    $("ex").className = "ex floors";
    $("ex").setAttribute("aria-label", "檔案裡的樓層");
    $("back").hidden = false;
    $("try").hidden = true;
    $("up-h").textContent = "點一層樓看細節，也可以直接在下面改數字。1 樓視為避難層。";
    problemsList(notes);
    select(picked);
  }

  function showExamples() {
    items = examples();
    file = null;
    $("ex").className = "ex";
    $("ex").setAttribute("aria-label", "範例");
    $("back").hidden = true;
    $("try").hidden = false;
    $("up-s").textContent = "有整棟的資料？";
    $("up-h").textContent = "一列填一層樓。檔案只在你的瀏覽器裡讀取，不會傳到任何地方。";
    problemsList([]);
    select(0);
  }

  const problemsList = (list) => { $("up-e").innerHTML = list.map((t) => `<li>${esc(t)}</li>`).join(""); };

  async function load(f) {
    try {
      openFloors(f.name, await FloorTable.readFile(f));
    } catch (e) {
      problemsList([e instanceof Error && /[\u4e00-\u9fff]/.test(e.message) ? e.message : "檔案讀不出來，請確認是 .xlsx 或 .csv。"]);
    }
  }

  function select(i) {
    picked = i;
    scene = null; // 換樓層時重跑一次
    fill(items[i].values);
    update();
    $("ex").querySelector(`[data-i="${i}"]`)?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }

  // ---- 事件 ----
  form.addEventListener("input", () => { if (!file) picked = -1; update(); });
  form.addEventListener("submit", (e) => e.preventDefault());
  $("ex").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) select(Number(b.dataset.i)); });
  $("clear").addEventListener("click", () => { if (!file) picked = -1; fill(EMPTY); update(); $("floor").focus(); });
  $("file").addEventListener("change", (e) => { if (e.target.files[0]) load(e.target.files[0]); e.target.value = ""; });
  $("try").addEventListener("click", () => openFloors("範例檔", FloorTable.toFloors(FloorTable.parseCSV(FloorTable.SAMPLE))));
  $("tpl").href = URL.createObjectURL(new Blob(["\ufeff" + FloorTable.SAMPLE], { type: "text/csv" }));
  $("back").addEventListener("click", showExamples);
  const root = document.documentElement;
  addEventListener("dragover", (e) => { e.preventDefault(); root.classList.add("drop"); });
  addEventListener("dragleave", (e) => { if (!e.relatedTarget) root.classList.remove("drop"); });
  addEventListener("drop", (e) => { e.preventDefault(); root.classList.remove("drop"); if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]); });
  new ResizeObserver(() => {
    if (svg.parentNode.clientWidth === width) return;
    width = svg.parentNode.clientWidth;
    if (scene) paint(1);
  }).observe(svg.parentNode);

  new IntersectionObserver(([e]) => { $("bar").hidden = e.isIntersecting; }, { threshold: 0.4 }).observe($("sign"));

  select(0);
})();
