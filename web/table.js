// 把 Excel（.xlsx）或 CSV 轉成每層樓一筆的表單資料。全部在瀏覽器裡完成，不使用外部套件。
(function (root) {
  "use strict";

  // [表單欄位, 範本標題, 其他可接受的標題]
  const COLUMNS = [
    ["floor", "樓層"], ["use", "用途類組", "用途", "使用類組"],
    ["fire", "防火構造", "防火構造或不燃材料"],
    ["walk", "步行距離m", "步行距離", "最遠步行距離"], ["stairs", "直通樓梯數", "直通樓梯", "樓梯數"],
    ["corridor", "走廊寬度mm", "走廊寬度", "走道寬度"], ["both", "走廊兩側有居室", "兩側有居室"],
    ["exit", "出入口寬度mm", "出入口寬度"], ["kind", "一樓出入口類型", "出入口類型"],
    ["area", "樓地板面積", "該層樓地板面積"], ["room", "居室面積", "該層居室面積"],
    ["collective", "集合住宅"], ["classroom", "供教室使用", "教室"], ["ward", "病房面積"], ["total", "建築總樓層", "總樓層"],
    ["studio", "有現場觀眾的電視攝影場"], ["duplex", "複層住宅內沒有出入口的樓層"],
  ];
  const YESNO = new Set(["fire", "both", "collective", "classroom", "studio", "duplex"]);
  const SAMPLE = [
    "樓層,用途類組,防火構造,步行距離(m),直通樓梯數,走廊寬度(mm),走廊兩側有居室,出入口寬度(mm),一樓出入口類型,樓地板面積(㎡),居室面積(㎡),集合住宅",
    "16F,G-2,是,38,2,1600,是,1000,,900,700,", "15F,B-3,是,26,2,1800,是,1200,,900,650,",
    "8F,G-2,是,42,1,1600,是,1000,,900,700,", "3F,B-2,是,28,2,1800,是,1200,,1500,1100,",
    "2F,B-2,,,2,1500,是,1200,,1500,,", "1F,B-2,是,,,2400,是,2200,大門,1500,1000,", "B1,B-2,是,24,2,1700,是,1200,,1500,900,",
  ].join("\r\n");
  const MAX_ROWS = 200;

  const clean = (s) => String(s === undefined || s === null ? "" : s).normalize("NFKC").trim();
  const heading = (s) => clean(s).replace(/\(.*?\)/g, "").replace(/\s|㎡|m²|m2|mm$|m$/gi, "");

  function parseCSV(text) {
    const src = text.replace(/^\ufeff/, "");
    const first = src.split(/\r?\n/, 1)[0];
    const sep = ["\t", ";", ","].find((c) => first.includes(c)) || ",";
    const rows = [[]];
    let cell = "", quoted = false;
    for (let i = 0; i < src.length; i++) {
      const c = src[i];
      if (quoted) {
        if (c !== '"') cell += c;
        else if (src[i + 1] === '"') { cell += '"'; i++; } else quoted = false;
      } else if (c === '"' && cell === "") quoted = true;
      else if (c === sep || c === "\n") {
        rows[rows.length - 1].push(cell.replace(/\r$/, ""));
        cell = "";
        if (c === "\n") rows.push([]);
      } else cell += c;
    }
    rows[rows.length - 1].push(cell.replace(/\r$/, ""));
    return rows;
  }

  // ---- xlsx = ZIP + XML ----
  async function unzip(buffer, wanted) {
    const view = new DataView(buffer), bytes = new Uint8Array(buffer), out = {};
    let end = buffer.byteLength - 22;
    while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
    if (end < 0) throw new Error("這不是有效的 Excel 檔");
    let p = view.getUint32(end + 16, true);
    for (let n = view.getUint16(end + 10, true); n > 0; n--) {
      const method = view.getUint16(p + 10, true), size = view.getUint32(p + 20, true), full = view.getUint32(p + 24, true);
      const nameLen = view.getUint16(p + 28, true), at = view.getUint32(p + 42, true);
      const name = new TextDecoder().decode(bytes.subarray(p + 46, p + 46 + nameLen));
      if (wanted(name)) {
        if (full > 20e6) throw new Error("檔案內容太大");
        const start = at + 30 + view.getUint16(at + 26, true) + view.getUint16(at + 28, true);
        let data = bytes.subarray(start, start + size);
        if (method === 8) {
          const stream = new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
          data = await new Response(stream).arrayBuffer();
        }
        out[name] = new TextDecoder().decode(data);
      }
      p += 46 + nameLen + view.getUint16(p + 30, true) + view.getUint16(p + 32, true);
    }
    return out;
  }

  const unescapeXml = (s) => s.replace(/&(?:#x([\da-f]+)|#(\d+)|(\w+));/gi, (m, hex, dec, name) =>
    hex ? String.fromCodePoint(parseInt(hex, 16)) : dec ? String.fromCodePoint(Number(dec))
      : { lt: "<", gt: ">", amp: "&", quot: '"', apos: "'" }[name] || m);
  const texts = (xml) => [...xml.matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map((m) => unescapeXml(m[1])).join("");

  async function parseXlsx(buffer) {
    const files = await unzip(buffer, (n) => n === "xl/sharedStrings.xml" || /^xl\/worksheets\/sheet\d+\.xml$/.test(n));
    const sheet = Object.keys(files).filter((n) => n.includes("worksheets")).sort((a, b) => a.length - b.length || (a < b ? -1 : 1))[0];
    if (!sheet) throw new Error("Excel 檔裡沒有工作表");
    const shared = [...(files["xl/sharedStrings.xml"] || "").matchAll(/<si>([\s\S]*?)<\/si>/g)]
      .map((m) => texts(m[1].replace(/<rPh[\s\S]*?<\/rPh>/g, "")));
    return [...files[sheet].matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)].map((row) => {
      const out = [];
      for (const [, attrs, body = ""] of row[1].matchAll(/<c\s([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
        const col = [.../r="([A-Z]+)/.exec(attrs)[1]].reduce((n, c) => n * 26 + c.charCodeAt(0) - 64, 0) - 1;
        const type = (/t="(\w+)"/.exec(attrs) || [])[1], v = (/<v>([\s\S]*?)<\/v>/.exec(body) || [])[1];
        out[col] = type === "s" ? shared[Number(v)] : type === "inlineStr" ? texts(body)
          : type === "b" ? (v === "1" ? "是" : "否") : v === undefined ? "" : unescapeXml(v);
      }
      return Array.from(out, (x) => x || "");
    });
  }

  // 台灣的 Excel 另存 CSV 常是 Big5，先試 UTF-8，不合法再改用 Big5
  function decode(buffer) {
    try { return new TextDecoder("utf-8", { fatal: true }).decode(buffer); } catch { return new TextDecoder("big5").decode(buffer); }
  }

  // ---- 儲存格 → 表單值 ----
  function floorOf(s) {
    let m = /^(?:B|地下)(\d+)(?:F|樓|層)?$/i.exec(s);
    if (m) return String(-Number(m[1]));
    m = /^(-?\d+)(?:\.0+)?(?:F|樓|層)?$/i.exec(s);
    return m ? m[1] : null;
  }

  function numberOf(s, key) {
    const m = /^(-?[\d,]*\.?\d+)\s*(mm|cm|m|公厘|公分|公尺|米|㎡|m2|平方公尺|座|層)?$/i.exec(s);
    if (!m) return null;
    const n = Number(m[1].replace(/,/g, "")), unit = (m[2] || "").toLowerCase();
    if (key !== "corridor" && key !== "exit") return String(n);
    const scale = { cm: 10, 公分: 10, m: 1000, 公尺: 1000, 米: 1000 }[unit] || 1;
    return String(Math.round(n * scale * 100) / 100);
  }

  function yesNoOf(s) {
    if (/^(是|有|y|yes|true|1|v|✓|o)$/i.test(s)) return "yes";
    if (/^(否|不是|無|沒有|n|no|false|0|x)$/i.test(s)) return "no";
    return /^(不確定|不知道|未知|-|\?)$/.test(s) ? "" : null;
  }

  // 回傳 { floors: [表單值], problems: [文字] }
  function toFloors(table) {
    const names = new Map(COLUMNS.flatMap(([key, ...heads]) => heads.map((h) => [heading(h), key])));
    const top = table.findIndex((r) => {
      const keys = r.map((c) => names.get(heading(c)));
      return keys.includes("floor") && keys.includes("use");
    });
    if (top < 0) throw new Error("找不到標題列。第一列至少要有「樓層」和「用途類組」，可以下載範本來填。");
    const keys = table[top].map((c) => names.get(heading(c)));
    const problems = [], floors = [];
    const ignored = table[top].filter((c, i) => clean(c) && !keys[i]).map(clean);
    if (ignored.length) problems.push(`沒有用到的欄位：${ignored.join("、")}`);
    const body = table.slice(top + 1);
    body.forEach((cells, i) => {
      if (!cells.some((c) => clean(c)) || floors.length >= MAX_ROWS) return;
      const v = {}, bad = [];
      keys.forEach((key, c) => {
        const s = clean(cells[c]);
        if (!key || s === "") return;
        let x;
        if (key === "floor") x = floorOf(s);
        else if (key === "use") x = s;
        else if (key === "kind") x = /梯/.test(s) ? "stair_to_outdoor" : /大門|建築/.test(s) ? "building_to_outdoor" : null;
        else x = YESNO.has(key) ? yesNoOf(s) : numberOf(s, key);
        if (x === null) bad.push(`${clean(table[top][c])}「${s}」`);
        else v[key] = x;
      });
      const line = top + i + 2;
      if (bad.length) problems.push(`第 ${line} 列看不懂：${bad.join("、")}，這些格子當作沒填`);
      if (v.use === undefined) problems.push(`第 ${line} 列沒有用途類組，已略過`);
      else floors.push({ ...v, line });
    });
    if (body.filter((r) => r.some((c) => clean(c))).length > MAX_ROWS) problems.push(`一次最多檢查 ${MAX_ROWS} 列，後面的沒有讀取`);
    if (!floors.length) throw new Error("標題列下面沒有可以檢查的資料。");
    return { floors, problems };
  }

  async function readFile(file) {
    if (file.size > 5e6) throw new Error("檔案超過 5 MB，請只保留樓層資料。");
    const buffer = await file.arrayBuffer(), head = new Uint8Array(buffer.slice(0, 4));
    if (head[0] === 0x50 && head[1] === 0x4b) return toFloors(await parseXlsx(buffer));
    if (head[0] === 0xd0 && head[1] === 0xcf) throw new Error("這是舊版 .xls，請在 Excel 另存成 .xlsx 再上傳。");
    if ((head[0] === 0x25 && head[1] === 0x50) || head[0] === 0x89 || head[0] === 0xff) throw new Error("目前不能讀 PDF 或圖片，請把尺寸填進範本再上傳。");
    return toFloors(parseCSV(decode(buffer)));
  }

  const api = { parseCSV, parseXlsx, decode, toFloors, readFile, floorOf, SAMPLE };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FloorTable = api;
})(typeof self !== "undefined" ? self : this);
