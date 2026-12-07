/* Margin floor: SPY's largest move each week, and a ten-year window the reader slides along it. DATA is written
   by build_page.py from results.json: the weeks, their largest moves, and the ten-year and whole-history
   volatility the study computed for each week. Nothing is computed here but where to draw it. */
(function () {
  "use strict";
  const svg = document.getElementById("win"), out = document.getElementById("readout"), slider = document.getElementById("when");
  const NS = "http://www.w3.org/2000/svg", css = getComputedStyle(document.documentElement);
  const col = (n) => css.getPropertyValue(n).trim();
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    (parent || svg).appendChild(e);
    return e;
  }
  const narrow = (svg.clientWidth || 900) < 600;
  const W = narrow ? 480 : 900, H = narrow ? 360 : 340, L = 40, R = 12, T = 14, B = 30, TOP = 3.5;
  svg.setAttribute("viewBox", "0 0 " + W + " " + H);
  const n = DATA.weeks.length, YEARS = 10;
  const X = (i) => L + (i / (n - 1)) * (W - L - R), Y = (x) => T + (1 - Math.min(x, TOP) / TOP) * (H - T - B);
  const text = (x, y, s, anchor, fill) => {
    const t = el("text", { x: x, y: y, "text-anchor": anchor, "font-size": 12, "font-family": col("--mono"), fill: fill || col("--dim") });
    t.textContent = s;
    return t;
  };
  const shade = el("rect", { y: T, height: H - T - B, fill: col("--line"), opacity: 0.09 });
  for (let g = 0; g <= TOP; g += 1) {
    el("line", { x1: L, x2: W - R, y1: Y(g), y2: Y(g), stroke: col("--rule"), "stroke-width": 1 });
    text(L - 8, Y(g) + 4, g + "%", "end");
  }
  let last = "";
  DATA.weeks.forEach((w, i) => {
    const y = w.slice(0, 4);
    if (y !== last && (+y % (narrow ? 4 : 2) === 0)) text(X(i), H - 8, y, "middle");
    last = y;
  });
  const bars = el("g", {});
  let d = "";
  DATA.move.forEach((m, i) => { d += "M" + X(i).toFixed(1) + " " + Y(0) + "V" + Y(100 * m).toFixed(1); });
  el("path", { d: d, stroke: col("--rule"), "stroke-width": narrow ? 1 : 1.4, fill: "none" }, bars);
  const line = (key, colour) => {
    let p = "", pen = false;
    DATA[key].forEach((v, i) => {
      if (v === null) { pen = false; return; }
      p += (pen ? "L" : "M") + X(i).toFixed(1) + " " + Y(100 * v).toFixed(1);
      pen = true;
    });
    el("path", { d: p, fill: "none", stroke: colour, "stroke-width": 2.2, "stroke-linejoin": "round" });
  };
  line("full", col("--short"));
  line("ten", col("--line"));
  const lv = DATA.weeks.findIndex((w) => w >= DATA.leaves);
  el("line", { x1: X(lv), x2: X(lv), y1: T, y2: H - B, stroke: col("--ink"), "stroke-width": 1, "stroke-dasharray": "3 3" });
  text(X(lv) + 4, T + 12, "2008 leaves", "start", col("--ink"));
  const dot = el("circle", { r: 6, fill: col("--line"), stroke: col("--paper"), "stroke-width": 2 });
  const pct = (x) => (100 * x).toFixed(2) + "%";
  const first = DATA.ten.findIndex((v) => v !== null);

  function draw(i) {
    const end = DATA.weeks[i], start = String(+end.slice(0, 4) - YEARS) + end.slice(4);
    let s = DATA.weeks.findIndex((w) => w >= start);
    if (s < 0) s = 0;
    shade.setAttribute("x", X(s)); shade.setAttribute("width", Math.max(0, X(i) - X(s)));
    dot.setAttribute("cx", X(i)); dot.setAttribute("cy", Y(100 * DATA.ten[i]));
    const has08 = end < DATA.leaves;
    out.textContent = "window ending " + end + ": ten-year volatility " + pct(DATA.ten[i]) + " a day, whole history " +
      pct(DATA.full[i]) + ". " + (has08 ? "October 2008 is still inside." : "October 2008 has left; the floor reads a calmer decade.");
  }
  slider.min = first; slider.max = n - 1;
  const start = DATA.weeks.findIndex((w) => w >= "2020-02-19");
  slider.value = start;
  slider.addEventListener("input", () => draw(+slider.value));
  draw(start);
})();
