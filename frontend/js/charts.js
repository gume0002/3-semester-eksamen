// SVG-grafer til hovedkontorets dashboard – samme former og farver som Tableau-projektmappen
// (analysis/tableau/calculated-fields.md), så dashboard og analyse hænger synligt sammen.
// Ingen grafbibliotek: research.md R4 (HTML, CSS og almindelig JavaScript, intet framework eller CDN).
//
// Tallene kommer fra /api/hq/dashboard. Graferne lægger kun tællerne sammen; konvertering er altid
// SUM(converted) ÷ SUM(denominator) (contracts/analytics.md), aldrig et gennemsnit af procenter.

const NS = "http://www.w3.org/2000/svg";

// Fast farve pr. gruppetype (følger typen, aldrig rangen). Brandfarverne er trinjusteret, så de kan
// skelnes ved farveblindhed; gruppetypen står desuden altid som tekst ved grafen.
export const TYPE_COLORS = {
  lejrskole: "#255a6e",        // Havblå (mørk)
  gruppe: "#e79475",           // Lerrød (lys)
  sport: "#7f7d68",            // Støvgrøn (mørk)
  moede_og_kursus: "#95aecf",  // Himmelblå (mættet)
};
const LINE = "#497d92";        // Havblå: konvertering pr. måned
const INK = "#323a38";         // Svale-sort: tekst og »I alt«-linjer
const MUTED = "#5b625f";
const GRID = "#efe4da";        // Varm ler (lys)
const BASE = "#d1b49e";        // Varm ler: nullinje

const nf = (n) => n.toLocaleString("da-DK");
const pct = (r, digits = 1) => `${(r * 100).toLocaleString("da-DK", { minimumFractionDigits: digits, maximumFractionDigits: digits })} %`;
const monthLong = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("da-DK", { month: "long", year: "numeric" });
const monthShort = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("da-DK", { month: "short", year: "numeric" });

function svg(tag, attrs = {}, ...children) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  for (const c of children) node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return node;
}
const text = (x, y, value, attrs = {}) => svg("text", { x, y, fill: INK, "font-size": 14, ...attrs }, value);
const tip = (node, value) => { node.append(svg("title", {}, value)); return node; };

// Pæn akse: 0 til et rundt tal med 2–4 trin.
function niceScale(max, steps = 3) {
  if (max <= 0) return { top: 1, step: 1 };
  const raw = max / steps;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  return { top: Math.ceil(max / step) * step, step };
}

function frame(width, height, label) {
  return svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label, class: "chart-svg",
    "font-family": "Readex Pro, system-ui, sans-serif" });
}

// --- Data ---------------------------------------------------------------------------------------

export function completeMonths(buckets, generatedAt) {
  // Udtrækkets egen måned er ikke slut og ville ligne et fald (samme regel som Tableau-arket).
  const g = new Date(generatedAt);
  const current = `${g.getFullYear()}-${String(g.getMonth() + 1).padStart(2, "0")}-01`;
  return [...new Set(buckets.map((b) => b.received_month))].filter((m) => m < current).sort();
}

function sum(rows, key) { return rows.reduce((s, r) => s + r[key], 0); }

export function byType(buckets) {
  const out = {};
  for (const b of buckets) (out[b.group_type] ??= []).push(b);
  return Object.entries(out).map(([type, rows]) => {
    const converted = sum(rows, "converted");
    const denominator = sum(rows, "denominator");
    return { type, demand: sum(rows, "demand"), converted, denominator, rate: denominator ? converted / denominator : null };
  });
}

// --- 1. Efterspørgsel pr. måned: små multipler (ét panel pr. gruppetype, fælles y-akse) --------

export function demandSmallMultiples(buckets, months, labels) {
  const W = 640, LEFT = 172, RIGHT = 12, PANEL = 92, GAP = 30, AXIS = 30;
  const types = byType(buckets.filter((b) => months.includes(b.received_month)))
    .filter((t) => t.demand > 0).sort((a, b) => b.demand - a.demand);
  if (!types.length || !months.length) return null;
  const value = (type, m) => buckets.find((b) => b.group_type === type && b.received_month === m)?.demand ?? 0;
  const { top, step } = niceScale(Math.max(...types.flatMap((t) => months.map((m) => value(t.type, m)))));
  const H = types.length * (PANEL + GAP) + AXIS;
  const x = (i) => LEFT + (months.length === 1 ? (W - LEFT - RIGHT) / 2 : (i * (W - LEFT - RIGHT)) / (months.length - 1));
  const root = frame(W, H, `Efterspørgsel pr. måned for ${types.map((t) => labels[t.type]).join(", ")}`);

  types.forEach((t, row) => {
    const y0 = row * (PANEL + GAP) + 8;
    const y = (v) => y0 + PANEL - (v / top) * PANEL;
    for (let v = 0; v <= top; v += step) {
      root.append(svg("line", { x1: LEFT, x2: W - RIGHT, y1: y(v), y2: y(v), stroke: v ? GRID : BASE, "stroke-width": 1 }));
      root.append(text(LEFT - 8, y(v) + 4, nf(v), { "text-anchor": "end", fill: MUTED, "font-size": 13 }));
    }
    root.append(text(0, y0 + PANEL / 2 + 4, labels[t.type], { "font-size": 15 }));
    const pts = months.map((m, i) => [x(i), y(value(t.type, m))]);
    const color = TYPE_COLORS[t.type];
    if (pts.length > 1) {
      const line = pts.map(([px, py], i) => `${i ? "L" : "M"}${px},${py}`).join("");
      root.append(svg("path", { d: `${line}L${pts.at(-1)[0]},${y(0)}L${pts[0][0]},${y(0)}Z`, fill: color, opacity: 0.92 }));
    }
    months.forEach((m, i) => {
      const v = value(t.type, m);
      // Usynligt, bredt felt pr. måned giver tooltip uden at fylde grafen med punkter.
      const w = months.length === 1 ? 40 : (W - LEFT - RIGHT) / (months.length - 1);
      root.append(tip(svg("rect", { x: x(i) - w / 2, y: y0, width: w, height: PANEL, fill: "transparent" }),
        `${labels[t.type]} · ${monthLong(m)}: ${nf(v)} forespørgsler`));
      if (pts.length === 1) root.append(svg("circle", { cx: x(i), cy: y(v), r: 5, fill: color }));
    });
  });
  const every = Math.max(1, Math.ceil(months.length / 5));
  months.forEach((m, i) => {
    if (i % every === 0) root.append(text(x(i), H - 8, monthShort(m), { "text-anchor": "middle", fill: MUTED, "font-size": 13 }));
  });
  return root;
}

// --- 2. Konvertering pr. gruppetype: rangerede vandrette søjler + »I alt« ---------------------

export function conversionBars(buckets, totalRate, labels) {
  const W = 640, LEFT = 140, RIGHT = 78, ROW = 46, BAR = 20, AXIS = 34;
  const types = byType(buckets).filter((t) => t.demand > 0)
    .sort((a, b) => (b.rate ?? -1) - (a.rate ?? -1));
  if (!types.length) return null;
  const { top, step } = niceScale(Math.max(...types.map((t) => t.rate ?? 0), totalRate ?? 0, 0.1), 5);
  const H = types.length * ROW + AXIS + 6;
  const x = (r) => LEFT + (r / top) * (W - LEFT - RIGHT);
  const root = frame(W, H, `Konvertering pr. gruppetype: ${types.map((t) =>
    `${labels[t.type]} ${t.rate === null ? "kan ikke beregnes" : pct(t.rate)}`).join(", ")}`);

  for (let v = 0; v <= top + 1e-9; v += step) {
    root.append(svg("line", { x1: x(v), x2: x(v), y1: 4, y2: H - AXIS, stroke: v ? GRID : BASE }));
    root.append(text(x(v), H - 12, pct(v, 0), { "text-anchor": "middle", fill: MUTED, "font-size": 13 }));
  }
  types.forEach((t, i) => {
    const cy = 4 + i * ROW + ROW / 2;
    root.append(text(LEFT - 10, cy + 4, labels[t.type], { "text-anchor": "end", "font-size": 15 }));
    if (t.rate === null) {
      root.append(text(LEFT + 6, cy + 4, "Kan ikke beregnes", { fill: MUTED, "font-size": 14 }));
      return;
    }
    root.append(tip(svg("rect", { x: LEFT, y: cy - BAR / 2, width: Math.max(1, x(t.rate) - LEFT), height: BAR,
      rx: 3, fill: TYPE_COLORS[t.type] }), `${labels[t.type]}: ${pct(t.rate)} (${nf(t.converted)} af ${nf(t.denominator)} afgjorte)`));
    root.append(text(x(t.rate) + 6, cy + 4, pct(t.rate), { "font-size": 14 }));
  });
  if (totalRate !== null && totalRate !== undefined) {
    root.append(svg("line", { x1: x(totalRate), x2: x(totalRate), y1: 2, y2: H - AXIS, stroke: INK, "stroke-width": 2,
      "stroke-dasharray": "6 4" }));
    root.append(text(x(totalRate) + 5, H - AXIS - 4, `I alt ${pct(totalRate)}`, { "font-size": 14 }));
  }
  return root;
}

// --- 3. Konvertering pr. modtagelsesmåned: én linje + »I alt« ---------------------------------

export function conversionLine(buckets, months, totalRate) {
  const W = 640, LEFT = 58, RIGHT = 16, TOP = 34, PLOT = 200, AXIS = 30;
  const points = months.map((m) => {
    const rows = buckets.filter((b) => b.received_month === m);
    const d = sum(rows, "denominator");
    return { m, rate: d ? sum(rows, "converted") / d : null, converted: sum(rows, "converted"), denominator: d };
  });
  if (!points.some((p) => p.rate !== null)) return null;
  const { top, step } = niceScale(Math.max(...points.map((p) => p.rate ?? 0), totalRate ?? 0, 0.1), 3);
  const H = TOP + PLOT + AXIS;
  const x = (i) => LEFT + (months.length === 1 ? (W - LEFT - RIGHT) / 2 : (i * (W - LEFT - RIGHT)) / (months.length - 1));
  const y = (r) => TOP + PLOT - (r / top) * PLOT;
  const root = frame(W, H, `Konvertering pr. modtagelsesmåned: ${points.map((p) =>
    `${monthLong(p.m)} ${p.rate === null ? "kan ikke beregnes" : pct(p.rate)}`).join(", ")}`);

  for (let v = 0; v <= top + 1e-9; v += step) {
    root.append(svg("line", { x1: LEFT, x2: W - RIGHT, y1: y(v), y2: y(v), stroke: v ? GRID : BASE }));
    root.append(text(LEFT - 8, y(v) + 4, pct(v, 0), { "text-anchor": "end", fill: MUTED, "font-size": 13 }));
  }
  if (totalRate !== null && totalRate !== undefined) {
    root.append(svg("line", { x1: LEFT, x2: W - RIGHT, y1: y(totalRate), y2: y(totalRate), stroke: INK, "stroke-width": 2,
      "stroke-dasharray": "6 4" }));
    // Forklaring over plottet, så den aldrig dækker linjen.
    root.append(svg("line", { x1: W - RIGHT - 150, x2: W - RIGHT - 122, y1: 12, y2: 12, stroke: INK, "stroke-width": 2, "stroke-dasharray": "6 4" }));
    root.append(text(W - RIGHT, 17, `I alt ${pct(totalRate)}`, { "text-anchor": "end", "font-size": 14 }));
  }
  // Linjen brydes ved måneder uden afgjorte forespørgsler (ingen nævner = ingen konvertering).
  let d = "";
  points.forEach((p, i) => { if (p.rate !== null) d += `${d && points[i - 1]?.rate !== null ? "L" : "M"}${x(i)},${y(p.rate)}`; });
  root.append(svg("path", { d, fill: "none", stroke: LINE, "stroke-width": 2.5, "stroke-linejoin": "round" }));
  points.forEach((p, i) => {
    if (p.rate === null) return;
    root.append(tip(svg("circle", { cx: x(i), cy: y(p.rate), r: 4.5, fill: LINE, stroke: "#fff", "stroke-width": 2 }),
      `${monthLong(p.m)}: ${pct(p.rate)} (${nf(p.converted)} af ${nf(p.denominator)} afgjorte)`));
  });
  const every = Math.max(1, Math.ceil(months.length / 5));
  months.forEach((m, i) => {
    if (i % every === 0) root.append(text(x(i), H - 8, monthShort(m), { "text-anchor": "middle", fill: MUTED, "font-size": 13 }));
  });
  return root;
}
