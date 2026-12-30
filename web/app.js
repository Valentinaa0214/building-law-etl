(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const has = (v) => v !== undefined && v !== null;
  const round = (n) => +n.toFixed(1);

  // ---- 選項 ----
  // [選項值, 用途類組, 名稱, 額外事實]
  const HOME = { is_dwelling: true };
  const USES = [
    ["A-1", "A-1", "戲院"], ["A-2", "A-2", "車站"], ["B-1", "B-1", "娛樂場所"], ["B-2", "B-2", "商場"],
    ["B-3", "B-3", "餐廳"], ["B-4", "B-4", "旅館"], ["C-1", "C-1", "特殊廠庫"], ["C-2", "C-2", "一般廠庫"],
    ["D-1", "D-1", "健身休閒場所"], ["D-2", "D-2", "文教設施"], ["D-3", "D-3", "國小校舍"], ["D-4", "D-4", "國中以上校舍"],
    ["D-5", "D-5", "補習班"], ["E", "E", "宗教場所"], ["F-1", "F-1", "醫院"], ["F-2", "F-2", "社福機構"],
    ["F-3", "F-3", "托兒場所"], ["F-4", "F-4", "戒護場所"], ["G-1", "G-1", "銀行"], ["G-2", "G-2", "辦公室"],
    ["G-3", "G-3", "店舖診所"], ["H-1", "H-1", "宿舍"], ["H-2a", "H-2", "集合住宅", { ...HOME, is_collective_housing: true }],
    ["H-2b", "H-2", "獨棟住宅", { ...HOME, is_collective_housing: false }], ["H-2", "H-2", "住宅（不確定類型）"], ["I", "I", "危險物品場所"],
  ];
  const CHOICES = ["fire", "both", "classroom", "studio", "duplex"];
  const KINDS = [["building_to_outdoor", "大門"], ["stair_to_outdoor", "樓梯通往戶外的門"], ["", "不確定"]];
  const NUMBERS = { floor: "樓層", total: "總樓層", walk: "步行距離", stairs: "樓梯座數", corridor: "走廊寬度", exit: "出入口寬度", area: "樓地板面積", room: "居室面積", ward: "病房面積" };
  const STEP = { corridor: 50, exit: 50, area: 10, room: 10, ward: 10 };
  const WHOLE = new Set(["floor", "total", "stairs"]);
  const UNIT = { mm: "mm", m: "公尺", count: "座" };

  const EMPTY = {
    use: "B-2", floor: "", total: "", fire: "", kind: "building_to_outdoor", walk: "", stairs: "", corridor: "", exit: "",
    area: "", room: "", ward: "", both: "", classroom: "", studio: "", duplex: "",
  };
  const MALL = { floor: 14, fire: "yes", walk: 28, stairs: 2, corridor: 1800, exit: 1200, area: 1200, room: 900, both: "yes" };
  // [名稱, 說明, 數值]
  const EXAMPLES = [
    ["14 樓商場", "全部合格的例子。試試把樓層改成 15，看結果怎麼變。", MALL],
    ["15 樓商場", "尺寸和 14 樓完全一樣，但 15 樓以上的步行距離上限會從 30 公尺減為 20 公尺。", { ...MALL, floor: 15 }],
    ["1 樓大門", "商場大門至少要 2 公尺寬，這裡只有 1.5 公尺。", { ...MALL, floor: 1, exit: 1500, corridor: 2000 }],
    ["國小教室", "兩側都有教室的走廊至少要 2.4 公尺寬，這裡只有 2.2 公尺。", { use: "D-3", floor: 3, fire: "yes", walk: 40, stairs: 2, corridor: 2200, exit: 1200, area: 900, room: 700, both: "yes", classroom: "yes" }],
    ["老辦公室", "不知道是不是防火構造，上限可能是 50 或 30 公尺，所以還不能判定。", { use: "G-2", floor: 6, fire: "", walk: 42, stairs: 2, corridor: 1600, exit: 1000, area: 500, room: 380, both: "yes" }],
  ];

  const form = $("form");
  const examples = () => EXAMPLES.map(([name, tip, values]) => ({ name, tip, values: { ...EMPTY, ...values } }));
  let items = examples(), file = null, picked = 0, edited = false, notes = [];

  const options = (list) => list.map(([v, t]) => `<option value="${v}">${t}</option>`).join("");
  $("use").innerHTML = options(USES.map(([v, code, name]) => [v, name]));
  $("kind").innerHTML = options(KINDS);
  for (const id of CHOICES) $(id).innerHTML = options([["yes", "是"], ["no", "不是"], ["", "不確定"]]);
  $("n").textContent = RULE_BUNDLE.rule_count;
  $("ver").textContent = RULE_BUNDLE.version;
  $("nc").innerHTML = RULE_BUNDLE.not_covered.map((x) => {
    const [a, b] = x.article.split("-");
    return `<li>第${esc(a)}條${b ? `之${esc(b)}` : ""}：${esc(x.text)}</li>`;
  }).join("");

  // 欄位平常顯示說明，填錯時換成錯誤
  for (const id in NUMBERS) {
    const f = $(id).parentElement;
    if (!f.querySelector("small")) f.append(document.createElement("small"));
    f.dataset.hint = f.querySelector("small").textContent;
  }

  const floorText = (n) => (n === "" ? "" : Number(n) < 0 ? `B${-n}` : String(n));

  function fill(v) {
    for (const el of form.elements) el.value = el.id === "floor" ? floorText(v.floor) : v[el.id];
  }

  function formValues() {
    const v = {};
    for (const el of form.elements) v[el.id] = el.tagName === "SELECT" ? el.value : el.value.normalize("NFKC").replace(/,/g, "").trim();
    if (v.floor !== "") { const f = FloorTable.floorOf(v.floor); v.floor = f === null ? v.floor : f; }
    return v;
  }

  // 表單值 → [引擎用的值, 錯誤]。空白 = 不知道
  function parse(values) {
    const v = {}, errors = {};
    for (const id in NUMBERS) {
      const raw = String(values[id]);
      if (raw === "") continue;
      const n = Number(raw);
      if (Number.isNaN(n)) errors[id] = id === "floor" ? "請填數字，地下一樓填 B1" : "請填數字";
      else if (WHOLE.has(id) && !Number.isInteger(n)) errors[id] = "請填整數";
      else if (id !== "floor" && n < 0) errors[id] = "不能是負數";
      else if ((id === "corridor" || id === "exit") && n > 0 && n < 100) errors[id] = "單位是 mm，1.8 公尺請填 1800";
      else v[id] = n;
    }
    if (v.floor === 0) { errors.floor = "地面層填 1，地下一樓填 B1"; delete v.floor; }
    if (has(v.room) && has(v.area) && v.room > v.area) { errors.room = "不能大於整層面積"; delete v.room; }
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
      fire_resistant: v.fire, is_classroom_part: v.classroom, is_live_audience_studio: v.studio,
      is_duplex_inner_level: v.duplex, corridor_both_sides_habitable: v.both, ...v.extra,
    };
    const kind = !known ? undefined : v.ground ? v.kind : "floor_exit";
    const list = [];
    if (!v.ground) list.push({ ...base, evac_walking_distance_m: v.walk });
    list.push({ ...base, exit_width_mm: v.exit, exit_kind: kind }, { ...base, corridor_width_mm: v.corridor });
    if (!v.ground) list.push({ ...base, stair_count: v.stairs });
    return list;
  }

  function evaluate(values) {
    const [v, errors] = parse(values);
    const rows = contexts(v).flatMap((c) => RuleEngine.checkContext(c, RULE_BUNDLE));
    const state = ["fail", "needs_review", "pass"].find((s) => rows.some((r) => r.status === s)) || "empty";
    return { v, errors, rows, state };
  }

  // ---- 更新畫面 ----
  function update() {
    const values = formValues();
    if (file) items[picked].values = { ...items[picked].values, ...values };
    const { v, errors, rows, state } = evaluate(values);
    for (const el of form.querySelectorAll("[data-show]")) {
      el.hidden = !el.dataset.show.split(" ").some((k) =>
        k === "ground" ? v.ground : k === "upper" ? !v.ground
          : k === "collective" ? v.code === "H-2" && !(v.extra && !v.extra.is_collective_housing) && !v.ground
            : v.code === k || v.code.startsWith(k + "-"));
    }
    for (const id in NUMBERS) {
      const f = $(id).parentElement;
      f.classList.toggle("bad", Boolean(errors[id]));
      f.querySelector("small").textContent = errors[id] || f.dataset.hint;
      $(id).setAttribute("aria-invalid", Boolean(errors[id]));
    }
    const lines = notes.map((t) => `<li>${esc(t)}</li>`).join("");
    if ($("err").innerHTML !== lines) $("err").innerHTML = lines;
    $("sign").className = `sign ${state}`;
    picker();
    details(rows);
    stage(v, rows, state);
  }

  // 範例；上傳檔案後換成檔案裡的每層樓
  function picker() {
    const WORD = { pass: "符合", empty: "沒有尺寸" };
    let bad = 0, ask = 0;
    const buttons = items.map((it, i) => {
      let name = it.name, tail = "", cls = "";
      if (file) {
        const r = evaluate(it.values), n = r.rows.filter((x) => x.status === r.state).length;
        bad += r.state === "fail";
        ask += r.state === "needs_review";
        cls = r.state;
        name = (floorText(it.values.floor) || "？") + " 樓";
        tail = `<small>${Object.keys(r.errors).length ? "要修正" : r.state === "fail" ? `${n} 項不符合` : r.state === "needs_review" ? `${n} 項缺資料` : WORD[r.state]}</small>`;
      }
      return `<button type="button" class="${cls}" data-i="${i}" aria-pressed="${i === picked}">${esc(name)}${tail}</button>`;
    }).join("");
    $("lead").textContent = file ? `${file}：${items.length} 層${bad ? `，${bad} 層不符合` : ""}${ask ? `，${ask} 層缺資料` : ""}${bad || ask ? "" : "，都符合"}` : "手邊沒有資料？先套用一個例子";
    $("tip").textContent = file ? "點一層樓，看那一層的結果。也可以直接在下面修改。"
      : picked === -1 ? "填你自己的數字。不知道的先空著，沒填的尺寸不會檢查。"
        : edited ? `你正在修改「${items[picked].name}」。再按一次可以還原。` : items[picked].tip;
    $("reset").textContent = file ? "關閉檔案" : "清空，自己填";
    const html = buttons;
    const box = $("chips");
    if (box.dataset.html === html) return;
    const active = box.contains(document.activeElement) ? document.activeElement : null, sel = active && `[data-i="${active.dataset.i}"]`;
    box.innerHTML = box.dataset.html = html;
    if (sel) box.querySelector(sel)?.focus({ preventScroll: true });
  }

  const limitText = (r) => (r.rule.operator === ">=" ? "至少 " : "上限 ")
    + (r.status === "needs_review" && r.worstCase !== r.threshold ? `${r.worstCase} 或 ` : "") + r.threshold;

  function details(rows) {
    const order = { fail: 0, needs_review: 1, pass: 2 };
    const list = [...rows].sort((a, b) => order[a.status] - order[b.status]);
    const n = (s) => rows.filter((r) => r.status === s).length;
    $("list").hidden = !rows.length;
    $("count").textContent = [`檢查了 ${rows.length} 項`, n("fail") && `${n("fail")} 項不符合`, n("needs_review") && `${n("needs_review")} 項缺資料`].filter(Boolean).join("，");
    const WORD = { pass: "符合", fail: "不符合", needs_review: "還不能判定" };
    $("rows").innerHTML = list.map((r) => {
      const max = Math.max(r.actual, r.threshold) * 1.12 || 1, at = (r.threshold / max) * 100;
      return `<details class="row ${r.status}"${r.status === "pass" ? "" : " open"}><summary>
          <h3>${esc(r.rule.title)}<small>${WORD[r.status]}</small></h3>
          <div class="gauge" aria-hidden="true"><b style="width:${(r.actual / max) * 100}%"></b><em style="left:${at}%"></em><span style="${at > 60 ? `right:${100 - at}%` : `left:${at}%`}">${limitText(r)} ${UNIT[r.rule.unit]}</span></div>
          <p class="big">${r.actual}<i>${UNIT[r.rule.unit]}</i></p></summary>
        <div class="law">${r.status === "needs_review" ? `<p>要先知道${r.missing.map((m) => esc(RULE_BUNDLE.facts[m])).join("、")}。</p>` : ""}
          ${[r.rule, ...r.binding].map((q) => `<blockquote>${esc(q.source_quote)}<cite><a href="https://law.moj.gov.tw/LawClass/LawSingle.aspx?flno=${r.rule.article}&pcode=${RULE_BUNDLE.law_code}">${esc(q.article_ref)}</a></cite></blockquote>`).join("")}</div>
      </details>`;
    }).join("");
  }

  // ---- 大字與小綠人 ----
  const PRIORITY = ["evac.walking_distance_m", "exit.width_mm", "corridor.width_mm", "stair.count"];
  const NAME = { "evac.walking_distance_m": "步行距離", "exit.width_mm": "出入口寬度", "corridor.width_mm": "走廊寬度", "stair.count": "直通樓梯座數" };
  const svg = $("run");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let scene = null, frame = 0;

  function stage(v, rows, state) {
    const first = (s) => PRIORITY.map((t) => rows.filter((r) => r.rule.target === t && r.status === s)
      .sort((a, b) => Math.abs(b.actual - b.threshold) - Math.abs(a.actual - a.threshold))[0]).filter(Boolean);
    const walk = rows.find((r) => r.rule.target === PRIORITY[0]);
    const fails = first("fail"), asks = first("needs_review");
    const why = (r) => (r.binding.length ? `（${r.binding.map((b) => b.label).join("、")}）` : "");
    let head, sub, stop = 1, mark = null;

    if (state === "fail") {
      const r = fails[0], gap = round(Math.abs(r.actual - r.threshold));
      if (r === walk) {
        head = `還差 ${gap} 公尺`;
        sub = `走到 ${r.threshold} 公尺就是法定上限${why(r)}，樓梯口在 ${r.actual} 公尺外。`;
        stop = r.threshold / r.actual;
        mark = `上限 ${r.threshold}`;
      } else {
        head = { "exit.width_mm": `門窄了 ${gap} mm`, "corridor.width_mm": `走廊窄了 ${gap} mm`, "stair.count": `少了 ${gap} 座樓梯` }[r.rule.target];
        sub = `現在是 ${r.actual} ${UNIT[r.rule.unit]}，規定至少 ${r.threshold} ${UNIT[r.rule.unit]}。`;
        stop = 0;
      }
      if (fails.length > 1) sub += `另外${fails.slice(1).map((x) => NAME[x.rule.target]).join("、")}也不符合。`;
    } else if (state === "needs_review") {
      const r = asks[0], facts = [...new Set(asks.flatMap((x) => x.missing))].map((m) => RULE_BUNDLE.facts[m].replace(/^是否為?/, "是不是"));
      head = "還缺資料";
      sub = `要先知道${facts.slice(0, 3).join("、")}${facts.length > 3 ? "等" : ""}。`;
      if (r === walk && r.worstCase < r.actual) {
        sub += `最嚴的情況，上限只有 ${r.worstCase} 公尺。`;
        stop = r.worstCase / r.actual;
        mark = `可能的上限 ${r.worstCase}`;
      } else stop = 0;
    } else if (state === "pass") {
      const blank = ["walk", "stairs", "corridor", "exit"].filter((id) => !has(v[id]) && !(v.ground && (id === "walk" || id === "stairs")));
      head = blank.length ? "填的都符合" : walk ? "走得到樓梯" : "都符合";
      sub = walk ? `最遠處走 ${walk.actual} 公尺到樓梯口，上限是 ${walk.threshold} 公尺${why(walk)}。檢查的 ${rows.length} 項都符合。` : `一共檢查了 ${rows.length} 項。`;
      if (blank.length) sub += `${blank.map((id) => NUMBERS[id]).join("、")}沒有填，所以沒檢查。`;
    } else {
      head = "等你填尺寸";
      sub = "填步行距離、樓梯、出入口或走廊寬度其中一項，就會開始檢查。";
      stop = -1;
    }
    $("verdict").textContent = { pass: "檢查結果：符合", fail: "檢查結果：不符合", needs_review: "檢查結果：還不能判定", empty: "檢查結果" }[state];
    $("head").innerHTML = esc(head).replace(/(\d) (公尺|mm|座樓梯)/, "$1&nbsp;$2");
    $("sub").innerHTML = sub.split(/(?<=[。，])/).map((t) => `<span>${esc(t)}</span>`).join("");
    $("more").hidden = !rows.length;
    $("more").textContent = `看 ${rows.length} 項檢查和法條原文`;
    $("bar").className = state + ($("bar").classList.contains("off") ? " off" : "");
    $("bar").firstChild.textContent = head;
    svg.setAttribute("aria-label", `小綠人${state === "pass" ? "跑進門裡" : "停在半路"}。${head}`);

    const next = { key: [state, head, walk && walk.actual].join(), stop, mark, state, metres: walk && has(walk.actual) ? walk.actual : 0 };
    const replay = !scene || scene.key !== next.key;
    scene = next;
    cancelAnimationFrame(frame);
    scene.box = measure();
    if (!replay || still.matches || stop === -1) return paint(1);
    const t0 = performance.now(), ms = 800 + 1200 * (stop || 0.9);
    const tick = (t) => {
      const p = Math.min(1, (t - t0) / ms);
      paint(p);
      if (p < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
  }

  // 以關節角度算出姿勢，往左跑；stride 0 為站立
  function figure(x, y, s, phase, stride) {
    const at = (p, len, ang) => [p[0] - len * Math.sin(ang), p[1] + len * Math.cos(ang)];
    const path = (...pts) => "M" + pts.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L");
    const hip = [0, -42], neck = [-10 * stride, -71], rest = 1 - stride;
    const leg = (ph) => {
      const side = Math.sin(ph) > 0 ? -1 : 1, top = [hip[0] + 5.5 * side * rest, hip[1]];
      const a = stride * (0.28 + 0.8 * Math.sin(ph)) - rest * 0.04 * side, knee = at(top, 21, a);
      return path(top, knee, at(knee, 21, a - stride * (0.45 + 0.65 * Math.max(0, Math.cos(ph - 0.4)))));
    };
    const arm = (ph) => {
      const side = Math.sin(ph) > 0 ? -1 : 1, a = stride * -0.95 * Math.sin(ph) - rest * 0.22 * side;
      const top = [neck[0] + 7.5 * side * rest, neck[1] + 3], elbow = at(top, 15, a);
      return path(top, elbow, at(elbow, 14, a + stride * 1.35));
    };
    return `<g transform="translate(${x.toFixed(1)} ${y}) scale(${s})" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
      <g stroke-width="7.5"><path d="${arm(phase)}"/><path d="${arm(phase + Math.PI)}"/></g>
      <g stroke-width="10"><path d="${leg(phase)}"/><path d="${leg(phase + Math.PI)}"/></g>
      <path d="${path([neck[0], neck[1] + 6 * rest], hip)}" stroke-width="14"/>${rest ? `<path d="${path([-7.5 * rest, neck[1] + 3], [7.5 * rest, neck[1] + 3])}" stroke-width="7.5"/>` : ""}<circle cx="${(neck[0] - 5 * stride).toFixed(1)}" cy="${neck[1] - 17 + 4 * rest}" r="9.5" fill="currentColor" stroke="none"/></g>`;
  }

  // 大小與位置只看畫面寬高，動畫每一格共用
  function measure() {
    const W = $("sign").clientWidth, stacked = innerWidth <= 900, small = W <= 560;
    const free = stacked ? Infinity : Math.max(innerHeight, 560) - document.querySelector(".word").offsetHeight - 24;
    const s = Math.max(1.2, Math.min(W / 275, 3.2, (free - 62) / 121)), man = 101 * s;
    const pad = Math.max(20, Math.min(48, innerWidth * 0.034)), dh = man * 1.2, dw = dh * 0.6;
    const H = Math.round(dh + 58), base = H - 52, door = pad + dw / 2 + man * 0.05, start = W - pad - man * 0.28, len = start - door;
    const min = 1 - (dw / 2 + man * 0.36) / len; // 停下來的位置至少離門一步，才看得出沒走到
    const go = scene.stop === 1 ? 1 : scene.stop === -1 ? 0 : scene.stop === 0 ? min : Math.min(scene.stop, min);
    return { W, small, s, man, pad, dh, dw, H, base, door, start, len, go, end: start - len * go };
  }

  function paint(p) {
    const { W, small, s, man, pad, dh, dw, H, base, door, start, len, go, end } = scene.box;
    const eased = p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p);
    const x = start - len * go * eased;
    const stride = go === 0 ? 0 : go < 1 ? 1 - Math.max(0, (p - 0.88) / 0.12) : 1;
    const phase = Math.PI * 0.5 + (1 - eased) * go * len / (s * 15);
    const body = figure(x, base - 5 * s, s, phase, stride);
    const fs = small ? 14 : 17, ty = H - (small ? 14 : 18);
    const label = (tx, t, a) => `<text x="${tx.toFixed(1)}" y="${ty}" font-size="${fs}" text-anchor="${a}">${esc(t)}</text>`;
    const half = scene.mark ? (scene.mark.length + 3) * fs * 0.42 : 0;
    const rest = go < 1 && scene.mark && end - (door + dw / 2) > man * 0.5;
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.style.height = `${H}px`;
    svg.innerHTML = `<defs><clipPath id="dr"><rect x="${pad}" y="${base - dh}" width="${dw}" height="${dh}"/></clipPath></defs>
      <rect y="${base}" width="${W}" height="${H - base}" fill="#000" fill-opacity=".14"/>
      <path d="M${pad} ${base}H${pad + dw}L${pad + dw + man * 0.75} ${H}H${pad - man * 0.35}Z" fill="var(--on)" fill-opacity=".2"/>
      <rect x="${pad}" y="${base - dh}" width="${dw}" height="${dh}" fill="var(--on)"/>
      ${rest ? `<path d="M${pad + dw + 14} ${base - 9}H${end - man * 0.24}" stroke="var(--on)" stroke-width="5" stroke-dasharray="0.1 15" stroke-linecap="round"/>` : ""}
      ${start - x > man * 0.6 ? `<path d="M${Math.max(pad + dw + 14, x + man * 0.34).toFixed(1)} ${base - 9}H${start}" stroke="var(--on)" stroke-width="5"/>` : ""}
      ${scene.mark ? `<path d="M${end} ${base}v${small ? 9 : 12}" stroke="var(--on)" stroke-width="4"/>` : ""}
      <g color="var(--on)">${body}</g><g color="var(--bg)" clip-path="url(#dr)">${body}</g>
      ${label(pad, scene.metres ? "樓梯口" : "出口", "start")}
      ${scene.mark && end + half < W - pad - fs * 7.5 && end - half > pad + fs * 3.4 ? label(end, `${scene.mark} 公尺`, "middle") : ""}
      ${scene.metres ? label(W - pad, `最遠處 ${scene.metres} 公尺`, "end") : ""}`;
  }

  // ---- 上傳 ----
  function useOf(raw, collective) {
    const s = String(raw).normalize("NFKC").toUpperCase().replace(/[\s_‐‑–—−-]+/g, "-");
    const m = /^([A-I])-?(\d)?/.exec(s), code = m ? m[1] + (m[2] ? "-" + m[2] : "") : null;
    if (code === "H-2") return collective === "yes" ? "H-2a" : collective === "no" ? "H-2b" : "H-2";
    const byCode = USES.find((u) => u[0] === code), byName = USES.filter((u) => String(raw).includes(u[2]));
    return byCode ? byCode[0] : byName.length === 1 ? byName[0][0] : null;
  }

  function openFloors(name, { floors, problems }) {
    const list = [], said = [...problems];
    for (const { line, collective, use, ...rest } of floors) {
      const known = useOf(use, collective);
      if (known === null) said.push(`第 ${line} 列的用途「${use}」不認得，已略過。請填類組代碼，例如 B-2`);
      else list.push({ values: { ...EMPTY, kind: "", ...rest, use: known } });
    }
    if (!list.length) throw new Error(said.join("；") || "沒有可以檢查的樓層。");
    items = list;
    file = name;
    notes = said;
    select(Math.max(0, items.findIndex((it) => evaluate(it.values).state === "fail")));
    scrollTo({ top: 0 });
  }

  async function load(f) {
    try {
      openFloors(f.name, await FloorTable.readFile(f));
    } catch (e) {
      notes = [e instanceof Error && /[\u4e00-\u9fff]/.test(e.message) ? e.message : "檔案讀不出來，請確認是 .xlsx 或 .csv。"];
      update();
      scrollTo({ top: 0 });
    }
  }

  function select(i) {
    picked = i;
    edited = false;
    scene = null; // 重跑一次
    fill(i === -1 ? EMPTY : items[i].values);
    update();
  }

  // ---- 事件 ----
  form.addEventListener("input", () => { edited = true; update(); });
  form.addEventListener("submit", (e) => e.preventDefault());
  form.addEventListener("focusin", (e) => { if (e.target.select) e.target.select(); });
  form.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); e.target.blur(); }
    if (!(e.target.id in NUMBERS) || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
    e.preventDefault();
    const id = e.target.id, now = Number(formValues()[id]) || 0, dir = e.key === "ArrowUp" ? 1 : -1;
    let next = now + dir * (STEP[id] || 1);
    if (id === "floor" && next === 0) next = dir;
    if (id !== "floor") next = Math.max(0, next);
    e.target.value = id === "floor" ? floorText(next) : String(round(next));
    e.target.dispatchEvent(new Event("input", { bubbles: true }));
  });
  $("chips").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    notes = [];
    select(Number(b.dataset.i));
  });
  $("reset").addEventListener("click", () => {
    notes = [];
    if (file) { file = null; items = examples(); select(0); } else { select(-1); $("floor").focus(); }
  });
  $("file").addEventListener("change", (e) => { if (e.target.files[0]) load(e.target.files[0]); e.target.value = ""; });
  $("try").addEventListener("click", () => openFloors("範例檔", FloorTable.toFloors(FloorTable.parseCSV(FloorTable.SAMPLE))));
  $("tpl").href = URL.createObjectURL(new Blob(["\ufeff" + FloorTable.SAMPLE], { type: "text/csv" }));
  const root = document.documentElement;
  addEventListener("dragover", (e) => { e.preventDefault(); root.classList.add("drop"); });
  addEventListener("dragleave", (e) => { if (!e.relatedTarget) root.classList.remove("drop"); });
  addEventListener("drop", (e) => { e.preventDefault(); root.classList.remove("drop"); if (e.dataTransfer.files[0]) load(e.dataTransfer.files[0]); });
  let size = "";
  addEventListener("resize", () => {
    const now = `${innerWidth}x${innerHeight}`;
    if (now === size) return;
    size = now;
    cancelAnimationFrame(frame);
    scene.box = measure();
    paint(1);
  });
  if (document.fonts) document.fonts.ready.then(() => { scene.box = measure(); paint(1); });

  new IntersectionObserver(([e]) => $("bar").classList.toggle("off", e.isIntersecting || e.boundingClientRect.top < 0), { threshold: 0.25 }).observe($("sign"));

  select(0);
})();
