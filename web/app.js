(function () {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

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
  const BASE = {
    use: "B-2", floor: 16, kind: "building_to_outdoor", exit: 1200, corridor: 1600, walk: 25, stairs: 2,
    area: 1200, room: 900, ward: 200, total: 16, fire: "yes",
    both: true, classroom: true, studio: false, duplex: false,
  };
  const PRESETS = [
    ["16 樓商場", {}],
    ["商場大門", { floor: 1, exit: 1500, corridor: 2000 }],
    ["7 樓集合住宅", { use: "H-2a", floor: 7, total: 7, exit: 900, corridor: 1200, walk: 32, stairs: 1, area: 220, room: 180 }],
    ["國小教室", { use: "D-3", floor: 3, total: 4, exit: 1200, corridor: 2200, walk: 40, area: 900, room: 700 }],
  ];
  const UNIT = { exit: " mm", corridor: " mm", walk: " m", stairs: " 座", area: " ㎡", room: " ㎡", ward: " ㎡", total: " 層" };

  let pick = 0;
  const form = $("form");
  const fields = [...form.elements].filter((e) => e.id && e.tagName !== "OUTPUT");

  $("use").innerHTML = USES.map(([v, code, name]) => `<option value="${v}">${code} ${name}</option>`).join("");
  $("presets").innerHTML = PRESETS.map(([name], i) => `<button type="button" data-i="${i}">${name}</button>`).join("");
  $("n").textContent = RULE_BUNDLE.rule_count;
  $("ver").textContent = RULE_BUNDLE.version;
  $("nc").innerHTML = RULE_BUNDLE.not_covered.map((x) => `<li>第${esc(x.article.replace("-", "條之"))}${x.article.includes("-") ? "" : "條"}：${esc(x.text)}</li>`).join("");

  function apply(i) {
    pick = i;
    const values = { ...BASE, ...PRESETS[i][1] };
    for (const el of fields) {
      if (el.type === "checkbox") el.checked = values[el.id];
      else el.value = values[el.id];
    }
    update();
  }

  function read() {
    const v = {};
    for (const el of fields) v[el.id] = el.type === "checkbox" ? el.checked : el.type === "range" ? Number(el.value) : el.value;
    if (v.floor === 0) v.floor = 1; // 沒有 0 樓：滑桿經過時視為地面層
    [, v.code, v.name, v.extra] = USES.find((u) => u[0] === v.use);
    v.ground = v.floor === 1;
    return v;
  }

  function contexts(v) {
    const shared = {
      building_use: [v.code], floor_index: v.floor,
      is_evacuation_floor: v.ground, is_directly_above_evacuation_floor: v.floor === 2,
      floor_area_sqm: v.area, habitable_area_sqm: v.room, ward_area_sqm: v.ward,
      building_floors: "CI".includes(v.code[0]) ? Math.max(v.total, v.floor) : undefined,
      fire_resistant: v.fire === "" ? undefined : v.fire === "yes",
      is_classroom_part: v.classroom, is_live_audience_studio: v.studio, is_duplex_inner_level: v.duplex,
      corridor_both_sides_habitable: v.both,
      ...v.extra,
    };
    const list = [
      { ...shared, exit_width_mm: v.exit, exit_kind: v.ground ? v.kind : "floor_exit" },
      { ...shared, corridor_width_mm: v.corridor },
    ];
    if (!v.ground) list.push({ ...shared, evac_walking_distance_m: v.walk }, { ...shared, stair_count: v.stairs });
    return list;
  }

  const unitOf = { mm: " mm", m: " m", count: " 座" };
  const bound = (r) => (r.rule.operator === ">=" ? "至少 " : "不得超過 ") + r.threshold + unitOf[r.rule.unit];

  function update() {
    const v = read();
    $("floor-o").textContent = v.floor < 0 ? `地下 ${-v.floor} 樓` : v.ground ? "1 樓（避難層）" : `${v.floor} 樓`;
    for (const id in UNIT) $(id + "-o").textContent = v[id] + UNIT[id];
    for (const el of form.querySelectorAll("[data-show]")) {
      const keys = el.dataset.show.split(" ");
      el.hidden = !keys.some((k) =>
        k === "ground" ? v.ground : k === "upper" ? !v.ground
          : k === "collective" ? v.extra && v.extra.is_collective_housing && !v.ground
            : v.code === k || v.code.startsWith(k + "-"));
    }
    document.querySelectorAll("#presets button").forEach((b, i) => b.setAttribute("aria-pressed", i === pick));

    const rows = contexts(v).flatMap((c) => RuleEngine.checkContext(c, RULE_BUNDLE));
    render(rows);
    draw(v, rows);
  }

  function render(rows) {
    const by = (s) => rows.filter((r) => r.status === s);
    const fail = by("fail"), ask = by("needs_review"), pass = by("pass");
    const sum = $("sum");
    sum.className = fail.length ? "fail" : ask.length ? "needs_review" : "pass";
    sum.textContent = fail.length ? `${fail.length} 項不符合規定`
      : ask.length ? `${ask.length} 項需人工確認` : pass.length ? "已檢查的項目都符合" : "沒有適用的規則";
    const card = (r) => {
      const quotes = [r.rule, ...r.binding];
      return `<article class="${r.status}"><h3>${esc(r.rule.title)}</h3>
        <p>${r.status === "fail"
          ? `現況 <span class="v">${r.actual}${unitOf[r.rule.unit]}</span>，規定${bound(r)}`
          : `缺少資料：${r.missing.map((m) => esc(RULE_BUNDLE.facts[m])).join("、")}`}</p>
        ${quotes.map((q) => `<blockquote>「${esc(q.source_quote)}」<br><a class="ref" href="https://law.moj.gov.tw/LawClass/LawSingle.aspx?flno=${r.rule.article}&pcode=${RULE_BUNDLE.law_code}">${esc(q.article_ref)}</a></blockquote>`).join("")}
      </article>`;
    };
    $("res").innerHTML = [...fail, ...ask].map(card).join("") + (pass.length
      ? `<details${fail.length + ask.length ? "" : " open"}><summary>${pass.length} 項符合</summary><ul>${pass.map((r) => `<li>${esc(r.rule.title)}：${r.actual}${unitOf[r.rule.unit]}（規定${bound(r)}，${esc(r.rule.article_ref)}）</li>`).join("")}</ul></details>` : "");
  }

  // ---- 平面圖 ----
  const svg = $("plan");

  function draw(v, rows) {
    const W = Math.max(svg.parentNode.clientWidth, 280), small = W < 560;
    const H = small ? 330 : 400, fs = small ? 13 : 15, pen = small ? 17 : 22;
    const L = 6, R = W - 6, T = 34, B = H - 34, mid = (T + B) / 2;
    const ch = 26 + ((v.corridor - 900) / 1900) * 58; // 走廊在圖上的高度
    const c1 = mid - ch / 2, c2 = mid + ch / 2;
    const sw = small ? 46 : 74; // 樓梯間寬
    const worst = (target) => {
      const list = rows.filter((r) => r.rule.target === target && r.status !== "pass");
      return list.find((r) => r.status === "fail") || list[0];
    };
    const color = (t) => { const r = worst(t); return !r ? "var(--ink)" : r.status === "fail" ? "var(--red)" : "var(--amber)"; };
    const out = [];
    const line = (x1, y1, x2, y2, c = "var(--ink)", w = 1.5, extra = "") => out.push(`<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}" ${extra}/>`);
    const rect = (x, y, w, h, fill, stroke = "none", sW = 0) => out.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" stroke="${stroke}" stroke-width="${sW}"/>`);
    const text = (x, y, s, o = {}) => out.push(`<text x="${x}" y="${y}" font-size="${o.size || fs}" text-anchor="${o.anchor || "middle"}" ${o.cls ? `class="${o.cls}"` : ""} ${o.fill ? `style="fill:${o.fill}"` : ""} ${o.rot ? `transform="rotate(${o.rot} ${x} ${y})"` : ""} paint-order="stroke" stroke="var(--paper)" stroke-width="${o.halo === undefined ? 5 : o.halo}" stroke-linejoin="round">${esc(s)}</text>`);
    // 手繪感的圈：兩圈略為錯開的橢圓
    const circle = (x, y, rx, ry, c) => out.push(
      `<path d="M${x - rx} ${y + 3}C${x - rx} ${y - ry * 1.25},${x + rx * 0.9} ${y - ry * 1.35},${x + rx} ${y - 2}S${x - rx * 0.6} ${y + ry * 1.5},${x - rx * 1.04} ${y - 3}S${x - rx * 0.2} ${y - ry * 1.3},${x + rx * 0.5} ${y - ry * 0.95}" fill="none" stroke="${c}" stroke-width="2.6" stroke-linecap="round"/>`);
    const markup = (target, x, y, rx, ry, nx, ny, anchor = "middle") => {
      const r = worst(target);
      if (!r) return;
      const bad = r.status === "fail";
      circle(x, y, rx, ry, bad ? "var(--red)" : "var(--amber)");
      text(nx, ny, bad ? bound(r) : "資料不足", { size: pen, cls: bad ? "pen" : "penq", anchor });
    };

    // 樓梯間位置：左、右、中
    const stairN = v.ground ? 1 : v.stairs;
    const sx = [L, R - sw, (L + R) / 2 - sw / 2].slice(0, stairN);
    // 居室
    const x0 = L + sw, x1 = stairN > 1 ? R - sw : R;
    const n = small ? 4 : 6, rw = (x1 - x0) / n;
    for (let i = 0; i < n; i++) {
      const x = x0 + i * rw;
      rect(x, T, rw, c1 - T, "var(--room)", "var(--ink)", 1.5);
      line(x + rw * 0.4, c1, x + rw * 0.62, c1, "var(--paper)", 4);
      if (v.both) {
        rect(x, c2, rw, B - c2, "var(--room)", "var(--ink)", 1.5);
        line(x + rw * 0.4, c2, x + rw * 0.62, c2, "var(--paper)", 4);
      }
    }
    if (!v.both) line(x0, c2, x1, c2, "var(--ink)", 1.5, 'stroke-dasharray="10 5"');
    for (const x of sx) {
      const bottom = x === L || x === R - sw ? B : c1;
      rect(x, T, sw, bottom - T, "var(--paper)", "var(--ink)", 1.5);
      const y0 = T + 12, y1 = c1 - 12;
      for (let y = y0; y < y1; y += 9) line(x + 8, y, x + sw - 8, y, "var(--soft)", 1);
      line(x + sw / 2, y0, x + sw / 2, y1, "var(--soft)", 1);
    }
    // 外牆
    const edge = v.both ? B : c2;
    out.push(`<path d="M${L} ${T}H${R}V${stairN > 1 ? B : edge}${stairN > 1 ? `H${R - sw}V${edge}` : ""}H${x0}V${B}H${L}Z" fill="none" stroke="var(--ink)" stroke-width="5"/>`);

    // 出入口：開口大小隨寬度改變
    const dh = 12 + ((v.exit - 800) / 1800) * (Math.max(ch, 40) - 8);
    const dx = v.ground ? L : x0;
    line(dx, mid - dh / 2, dx, mid + dh / 2, "var(--paper)", 8);
    line(dx, mid - dh / 2, dx, mid + dh / 2, color("exit.width_mm"), 3, 'stroke-dasharray="4 3"');
    // 出入口標註放在圖面下方，拉引線
    line(dx, mid + dh / 2 + 2, dx, B + 8, color("exit.width_mm"), 1);
    text(dx + 6, B + 24, `出入口 ${v.exit}`, { anchor: "start", fill: color("exit.width_mm"), halo: 0 });
    const er = worst("exit.width_mm");
    if (er) {
      circle(dx, mid, 17, Math.max(dh / 2 + 8, 18), color("exit.width_mm"));
      text(dx + 6 + (small ? 92 : 112), B + 25, er.status === "fail" ? bound(er) : "資料不足", { size: pen, anchor: "start", cls: er.status === "fail" ? "pen" : "penq", halo: 0 });
    }

    // 步行路徑
    if (!v.ground) {
      const pc = color("evac.walking_distance_m");
      const px = x0 + 30 + ((v.walk - 10) / 70) * (x1 - x0 - 60);
      const py = T + (c1 - T) * 0.42;
      const i = Math.min(n - 1, Math.floor((px - x0) / rw)), door = x0 + i * rw + rw * 0.51;
      out.push(`<path d="M${px} ${py}L${door} ${c1}L${door - 6} ${mid}H${x0 + 4}" fill="none" stroke="${pc}" stroke-width="2.5" stroke-dasharray="7 5"/>`);
      out.push(`<path d="M${x0 + 12} ${mid - 6}L${x0 + 3} ${mid}L${x0 + 12} ${mid + 6}" fill="none" stroke="${pc}" stroke-width="2.5"/>`);
      out.push(`<circle cx="${px}" cy="${py}" r="5" fill="${pc}"/>`);
      const right = px > W * 0.6, lx = right ? px - 12 : px + 12;
      text(lx, py + 5, `步行 ${v.walk} m`, { anchor: right ? "end" : "start", fill: pc });
      const mx = lx + (right ? -36 : 36);
      markup("evac.walking_distance_m", mx, py, small ? 46 : 52, 18, lx, py - (small ? 24 : 30), right ? "end" : "start");
    }

    // 走廊寬度標註
    const cx = x1 - (small ? 26 : 44);
    const cc = color("corridor.width_mm");
    line(cx, c1, cx, c2, cc, 1.5);
    line(cx - 5, c1 + 5, cx + 5, c1 - 5, cc, 1.5);
    line(cx - 5, c2 + 5, cx + 5, c2 - 5, cc, 1.5);
    text(cx - 10, mid + 5, `走廊 ${v.corridor}`, { anchor: "end", fill: cc });
    markup("corridor.width_mm", cx - (small ? 38 : 44), mid, small ? 52 : 62, Math.max(ch / 2, 20), cx + 14, c1 - 14, "end");

    // 樓梯座數
    if (!v.ground) {
      const sc = color("stair.count"), sr = worst("stair.count");
      text(L, 22, `直通樓梯 ${v.stairs} 座`, { anchor: "start", fill: sc, halo: 0 });
      if (sr) {
        circle(L + sw / 2, (T + c1) / 2, sw / 2 + 4, (c1 - T) / 2 - 4, sc);
        text(L + (small ? 112 : 132), 23, sr.status === "fail" ? bound(sr) : "資料不足", { size: pen, anchor: "start", cls: sr.status === "fail" ? "pen" : "penq", halo: 0 });
      }
    }
    text(R, 22, `${v.name}　${$("floor-o").textContent}`, { anchor: "end", halo: 0 });

    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = out.join("");
    svg.setAttribute("aria-label", `${v.name}${$("floor-o").textContent}平面示意圖。走廊 ${v.corridor} mm，出入口 ${v.exit} mm${v.ground ? "" : `，步行距離 ${v.walk} m，直通樓梯 ${v.stairs} 座`}。${$("sum").textContent}`);
  }

  form.addEventListener("input", () => { pick = -1; update(); });
  form.addEventListener("submit", (e) => e.preventDefault());
  $("presets").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) apply(Number(b.dataset.i)); });
  let lastW = 0;
  new ResizeObserver(() => { const w = svg.parentNode.clientWidth; if (w !== lastW) { lastW = w; update(); } }).observe(svg.parentNode);
  apply(0);
})();
