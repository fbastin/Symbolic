/* Symbolic — SVG / canvas plots for the data returned by /api/query.
 * Plot kinds: line (with optional area + points), points, density, implicit, region, contour, curve, surface, field,
 * map, tree. */
(function () {
  "use strict";
  const L = (key) => (window.SymbolicI18n ? window.SymbolicI18n.t(key) : key);
  const NS = "http://www.w3.org/2000/svg";
  const SERIES = ["--series-1", "--series-2", "--series-3"];
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const color = (k) => css(SERIES[k % SERIES.length]);
  // the room a plot has: the container's width without its padding (0 when it is not laid out)
  const room = (node) => {
    const cs = getComputedStyle(node);
    return Math.max(0, node.clientWidth - parseFloat(cs.paddingLeft || 0) - parseFloat(cs.paddingRight || 0));
  };

  function el(tag, attrs = {}, parent) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
    if (parent) parent.appendChild(node);
    return node;
  }

  function texHTML(latex) {
    if (window.katex) {
      try { return katex.renderToString(latex, { throwOnError: false }); } catch (e) { /* fall through */ }
    }
    const span = document.createElement("span");
    span.textContent = latex;
    return span.innerHTML;
  }

  /* ------------------------------------------------------------ ticks */
  function niceStep(span, target) {
    const raw = span / target;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const r = raw / mag;
    return (r >= 7.5 ? 10 : r >= 3.5 ? 5 : r >= 1.5 ? 2 : 1) * mag;
  }

  function fmt(v) {
    if (v === 0) return "0";
    const a = Math.abs(v);
    if (a >= 1e5 || a < 1e-3) return v.toExponential(2).replace("e+", "e");
    return String(+v.toPrecision(6)).replace("-", "−");
  }

  function fmtPi(k) { // k = multiple of pi/2
    if (k === 0) return "0";
    const sign = k < 0 ? "−" : "";
    k = Math.abs(k);
    if (k % 2 === 0) return sign + (k / 2 === 1 ? "" : k / 2) + "π";
    return sign + (k === 1 ? "" : k) + "π/2";
  }

  function ticks(lo, hi, target) {
    const span = hi - lo;
    const halfPi = Math.PI / 2;
    const isPi = (v) => Math.abs(v / halfPi - Math.round(v / halfPi)) < 1e-9 && Math.round(v / halfPi) !== 0;
    if (isPi(lo) && isPi(hi) && span / halfPi <= 24) {
      let stepK = 1;
      while (span / (stepK * halfPi) > target * 1.6) stepK *= 2;
      const out = [];
      for (let k = Math.ceil(lo / (stepK * halfPi)) * stepK; k * halfPi <= hi + 1e-9; k += stepK)
        out.push({ v: k * halfPi, label: fmtPi(k) });
      return out;
    }
    const step = niceStep(span, target);
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + step * 1e-9; v += step) {
      const r = Math.abs(v) < step * 1e-9 ? 0 : v;
      out.push({ v: r, label: fmt(r) });
    }
    return out;
  }

  /* ------------------------------------------------------------ frame */
  function frame(container, opts) {
    const width = Math.max(280, Math.min(opts.maxWidth || 760, room(container) || 640));
    const height = opts.square ? Math.min(width, 440) : Math.round(Math.min(340, Math.max(230, width * 0.48)));
    const plotW = opts.square ? height : width;
    const m = { l: 52, r: 14, t: 10, b: 30 };
    const box = document.createElement("div");
    box.className = "plot";
    box.style.maxWidth = plotW + "px";
    const svg = el("svg", { viewBox: `0 0 ${plotW} ${height}`, role: "img", "aria-label": opts.aria || L("plot") });
    box.appendChild(svg);
    container.appendChild(box);
    const [x0, x1] = opts.xr, [y0, y1] = opts.yr;
    const W = plotW - m.l - m.r, H = height - m.t - m.b;
    const sx = (x) => m.l + ((x - x0) / (x1 - x0)) * W;
    const sy = (y) => m.t + (1 - (y - y0) / (y1 - y0)) * H;
    const ix = (px) => x0 + ((px - m.l) / W) * (x1 - x0);
    const iy = (py) => y0 + (1 - (py - m.t) / H) * (y1 - y0);

    const clipId = "clip" + Math.random().toString(36).slice(2);
    const defs = el("defs", {}, svg);
    el("rect", { x: m.l, y: m.t, width: W, height: H }, el("clipPath", { id: clipId }, defs));

    const grid = el("g", { class: "grid" }, svg);
    const axis = el("g", { class: "axis" }, svg);
    const tickG = el("g", { class: "tick" }, svg);
    const xt = ticks(x0, x1, Math.max(3, Math.round(W / 90)));
    const yt = ticks(y0, y1, Math.max(3, Math.round(H / 50)));
    for (const t of xt) {
      el("line", { x1: sx(t.v), x2: sx(t.v), y1: m.t, y2: m.t + H }, grid);
      const tx = el("text", { x: sx(t.v), y: m.t + H + 18, "text-anchor": "middle" }, tickG);
      tx.textContent = t.label;
    }
    for (const t of yt) {
      el("line", { x1: m.l, x2: m.l + W, y1: sy(t.v), y2: sy(t.v) }, grid);
      const ty = el("text", { x: m.l - 6, y: sy(t.v) + 4, "text-anchor": "end" }, tickG);
      ty.textContent = t.label;
    }
    if (x0 < 0 && x1 > 0) el("line", { x1: sx(0), x2: sx(0), y1: m.t, y2: m.t + H }, axis);
    if (y0 < 0 && y1 > 0) el("line", { x1: m.l, x2: m.l + W, y1: sy(0), y2: sy(0) }, axis);
    el("rect", { class: "frame", x: m.l, y: m.t, width: W, height: H }, svg);
    const body = el("g", { "clip-path": `url(#${clipId})` }, svg);
    return { box, svg, body, sx, sy, ix, iy, m, W, H, width: plotW, height };
  }

  function legend(container, labels, colors, kind) {
    if (labels.length < 2) return;
    const lg = document.createElement("div");
    lg.className = "legend";
    labels.forEach((lab, k) => {
      const s = document.createElement("span");
      const sw = kind === "dot" ? "border-radius:50%;width:9px;height:9px" : "";
      s.innerHTML = `<span class="sw" style="background:${colors[k]};${sw}"></span>${texHTML(lab)}`;
      lg.appendChild(s);
    });
    container.appendChild(lg);
  }

  function tooltip(box) {
    const tip = document.createElement("div");
    tip.className = "tooltip";
    tip.hidden = true;
    box.appendChild(tip);
    return {
      show(html, px, py) {
        tip.innerHTML = html;
        tip.hidden = false;
        const bw = box.clientWidth, tw = tip.offsetWidth;
        const scale = bw / parseFloat(box.querySelector("svg").getAttribute("viewBox").split(" ")[2]);
        let left = px * scale + 14;
        if (left + tw > bw) left = px * scale - tw - 14;
        tip.style.left = Math.max(0, left) + "px";
        tip.style.top = Math.max(0, py * scale - 10) + "px";
      },
      hide() { tip.hidden = true; },
    };
  }

  function svgPoint(svg, evt) {
    const r = svg.getBoundingClientRect();
    const vb = svg.viewBox.baseVal;
    return { x: (evt.clientX - r.left) * (vb.width / r.width), y: (evt.clientY - r.top) * (vb.height / r.height) };
  }

  /* ------------------------------------------------------------ line */
  function linePlot(container, p) {
    const labels = p.series.map((s) => s.label);
    const colors = p.series.map((_, k) => color(k));
    legend(container, labels, colors);
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: !!p.square, aria: L("plotOf") + labels.join(", ") });
    const xs = p.x;

    if (p.fill && p.series.length) {
      const [a, b] = p.fill, ys = p.series[0].y;
      let d = "", open = false;
      for (let k = 0; k < xs.length; k++) {
        const x = xs[k], y = ys[k];
        if (x < a || x > b || y === null) {
          if (open) { d += `L${f.sx(xs[k - 1])},${f.sy(0)}Z`; open = false; }
          continue;
        }
        if (!open) { d += `M${f.sx(x)},${f.sy(0)}`; open = true; }
        d += `L${f.sx(x)},${f.sy(y)}`;
      }
      if (open) d += `L${f.sx(xs[xs.length - 1])},${f.sy(0)}Z`;
      el("path", { d, class: "area", fill: colors[0] }, f.body);
    }
    if (p.fillBetween && p.series.length >= 2) {
      const [a, b] = p.fillBetween, y0s = p.series[0].y, y1s = p.series[1].y;
      const idx = xs.map((x, k) => k).filter((k) => xs[k] >= a && xs[k] <= b && y0s[k] !== null && y1s[k] !== null);
      if (idx.length > 1) {
        let d = idx.map((k, n) => (n ? "L" : "M") + f.sx(xs[k]).toFixed(2) + "," + f.sy(y0s[k]).toFixed(2)).join("");
        d += idx.slice().reverse().map((k) => "L" + f.sx(xs[k]).toFixed(2) + "," + f.sy(y1s[k]).toFixed(2)).join("") + "Z";
        el("path", { d, class: "area", fill: colors[0] }, f.body);
      }
    }

    p.series.forEach((s, k) => {
      let d = "", pen = false;
      const [lo, hi] = p.yrange, span = hi - lo;
      for (let i = 0; i < xs.length; i++) {
        const y = s.y[i];
        if (y === null || y > hi + 20 * span || y < lo - 20 * span) { pen = false; continue; }
        d += (pen ? "L" : "M") + f.sx(xs[i]).toFixed(2) + "," + f.sy(y).toFixed(2);
        pen = true;
      }
      el("path", { d, class: "series", stroke: colors[k] }, f.body);
    });

    for (const pt of p.points || []) {
      const c = el("circle", { cx: f.sx(pt.x), cy: f.sy(pt.y), r: 5, class: "dot", fill: css("--text-primary") }, f.body);
      const t = el("title", {}, c);
      t.textContent = pt.label;
    }

    // hover layer: crosshair + per-series dots + tooltip
    const cross = el("line", { class: "cross", y1: f.m.t, y2: f.m.t + f.H, visibility: "hidden" }, f.svg);
    const dots = p.series.map((_, k) => el("circle", { r: 4.5, class: "dot", fill: colors[k], visibility: "hidden" }, f.svg));
    const tip = tooltip(f.box);
    const labelHTML = labels.map(texHTML);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    const dx = (xs[xs.length - 1] - xs[0]) / (xs.length - 1);
    const hide = () => { cross.setAttribute("visibility", "hidden"); dots.forEach((d) => d.setAttribute("visibility", "hidden")); tip.hide(); };
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      const i = Math.max(0, Math.min(xs.length - 1, Math.round((f.ix(pt.x) - xs[0]) / dx)));
      const X = f.sx(xs[i]);
      cross.setAttribute("x1", X); cross.setAttribute("x2", X); cross.setAttribute("visibility", "visible");
      let rows = `<div><b>${p.xlabel ? texHTML(p.xlabel) : "x"} = ${fmt(xs[i])}</b></div>`;
      p.series.forEach((s, k) => {
        const y = s.y[i];
        const inside = y !== null && y >= p.yrange[0] && y <= p.yrange[1];
        dots[k].setAttribute("visibility", inside ? "visible" : "hidden");
        if (inside) { dots[k].setAttribute("cx", X); dots[k].setAttribute("cy", f.sy(y)); }
        const name = p.series.length > 1 ? labelHTML[k] + " : " : "";
        rows += `<div class="row"><span class="sw" style="background:${colors[k]}"></span>${name}<b>${y === null ? L("undefined") : fmt(y)}</b></div>`;
      });
      tip.show(rows, X, pt.y);
    });
    hit.addEventListener("pointerleave", hide);
  }

  /* ------------------------------------------------------------ points (partial sums) */
  function pointsPlot(container, p) {
    const f = frame(container, { xr: p.xrange, yr: p.yrange, aria: p.aria || L("partialSums") });
    const s = p.series[0], c = color(0);
    if (p.stems) {      // probability mass function: a stem from 0 to each value
      p.x.forEach((x, i) => {
        if (s.y[i] !== null) el("line", { x1: f.sx(x), x2: f.sx(x), y1: f.sy(0), y2: f.sy(s.y[i]), stroke: c, "stroke-width": 2 }, f.body);
      });
    }
    const circles = p.x.map((x, i) => s.y[i] === null ? null :
      el("circle", { cx: f.sx(x), cy: f.sy(s.y[i]), r: 4, class: "dot", fill: c }, f.body));
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    let active = null;
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      const X = f.ix(pt.x);
      let best = 0;
      p.x.forEach((x, i) => { if (Math.abs(x - X) < Math.abs(p.x[best] - X)) best = i; });
      if (active) active.setAttribute("r", 4);
      active = circles[best];
      if (active) active.setAttribute("r", 6);
      tip.show(`<div>${texHTML(p.xlabel)} = <b>${p.x[best]}</b></div><div>${s.label}${L("captionSep")}<b>${fmt(s.y[best])}</b></div>`,
        f.sx(p.x[best]), f.sy(s.y[best] ?? 0));
    });
    hit.addEventListener("pointerleave", () => { tip.hide(); if (active) active.setAttribute("r", 4); });
  }

  /* ------------------------------------------------------------ density */
  const BLUE = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"];
  const DIV_NEG = ["#0e3d7e", "#2370cd", "#6aabf1", "#b6d5f8"];
  const DIV_POS = ["#f6c0c0", "#ef8a8a", "#d9393a", "#8e1f20"];

  function hexRGB(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function ramp(stops, t) {
    t = Math.max(0, Math.min(1, t));
    const pos = t * (stops.length - 1), k = Math.min(stops.length - 2, Math.floor(pos)), u = pos - k;
    const a = hexRGB(stops[k]), b = hexRGB(stops[k + 1]);
    return a.map((v, i) => Math.round(v + (b[i] - v) * u));
  }
  function densityScale(zr) {
    const [lo, hi] = zr;
    const mid = getComputedStyle(document.documentElement).getPropertyValue("color-scheme").includes("dark") ? "#383838" : "#efefef";
    if (lo < 0 && hi > 0) {
      const M = Math.max(-lo, hi);
      const neg = [...DIV_NEG, mid], pos = [mid, ...DIV_POS];
      return {
        rgb: (z) => z < 0 ? ramp(neg, 1 + z / M) : ramp(pos, z / M),
        gradient: `linear-gradient(90deg, ${neg.join(",")}, ${DIV_POS.join(",")})`,
        lo: -M, hi: M,
      };
    }
    return { rgb: (z) => ramp(BLUE, (z - lo) / (hi - lo || 1)), gradient: `linear-gradient(90deg, ${BLUE.join(",")})`, lo, hi };
  }

  function densityPlot(container, p) {
    const layer = p.layers[0];
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: L("densityPlot") });
    const scale = densityScale(layer.zrange);
    const img = document.createElement("canvas");
    img.width = p.nx; img.height = p.ny;
    const ctx = img.getContext("2d");
    const data = ctx.createImageData(p.nx, p.ny);
    for (let j = 0; j < p.ny; j++) {
      for (let i = 0; i < p.nx; i++) {
        const z = layer.z[j * p.nx + i];
        const o = ((p.ny - 1 - j) * p.nx + i) * 4;
        if (z === null) { data.data[o + 3] = 0; continue; }
        const [r, g, b] = scale.rgb(z);
        data.data[o] = r; data.data[o + 1] = g; data.data[o + 2] = b; data.data[o + 3] = 255;
      }
    }
    ctx.putImageData(data, 0, 0);
    const image = el("image", {
      x: f.m.l, y: f.m.t, width: f.W, height: f.H, preserveAspectRatio: "none", href: img.toDataURL(),
    });
    f.body.insertBefore(image, f.body.firstChild);
    const bar = document.createElement("div");
    bar.className = "colorbar";
    bar.innerHTML = `<span>${fmt(scale.lo)}</span><span class="bar" style="background:${scale.gradient}"></span><span>${fmt(scale.hi)}</span>`;
    container.appendChild(bar);

    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      const X = f.ix(pt.x), Y = f.iy(pt.y);
      const i = Math.round((X - p.xrange[0]) / (p.xrange[1] - p.xrange[0]) * (p.nx - 1));
      const j = Math.round((Y - p.yrange[0]) / (p.yrange[1] - p.yrange[0]) * (p.ny - 1));
      const z = layer.z[j * p.nx + i];
      tip.show(`<div>${texHTML(p.xlabel)} = <b>${fmt(X)}</b>, ${texHTML(p.ylabel)} = <b>${fmt(Y)}</b></div><div>f = <b>${z === null ? L("undefined") : fmt(z)}</b></div>`, pt.x, pt.y);
    });
    hit.addEventListener("pointerleave", () => tip.hide());
  }

  /* ------------------------------------------------------------ implicit (marching squares) */
  function contourPath(layer, p, f) {
    const { nx, ny } = p, z = layer.z;
    const span = (layer.zrange[1] - layer.zrange[0]) || 1;
    const X = (i) => p.xrange[0] + (i / (nx - 1)) * (p.xrange[1] - p.xrange[0]);
    const Y = (j) => p.yrange[0] + (j / (ny - 1)) * (p.yrange[1] - p.yrange[0]);
    let d = "";
    const interp = (i0, j0, a, i1, j1, b) => {
      const t = a / (a - b);
      return [f.sx(X(i0 + (i1 - i0) * t)), f.sy(Y(j0 + (j1 - j0) * t))];
    };
    for (let j = 0; j < ny - 1; j++) {
      for (let i = 0; i < nx - 1; i++) {
        const a = z[j * nx + i], b = z[j * nx + i + 1], c = z[(j + 1) * nx + i + 1], e = z[(j + 1) * nx + i];
        if (a === null || b === null || c === null || e === null) continue;
        const pts = [];
        const edge = (va, vb, ia, ja, ib, jb) => {
          if ((va > 0) !== (vb > 0) && Math.min(Math.abs(va), Math.abs(vb)) < 0.25 * span) pts.push(interp(ia, ja, va, ib, jb, vb));
        };
        edge(a, b, i, j, i + 1, j);
        edge(b, c, i + 1, j, i + 1, j + 1);
        edge(c, e, i + 1, j + 1, i, j + 1);
        edge(e, a, i, j + 1, i, j);
        for (let k = 0; k + 1 < pts.length; k += 2)
          d += `M${pts[k][0].toFixed(2)},${pts[k][1].toFixed(2)}L${pts[k + 1][0].toFixed(2)},${pts[k + 1][1].toFixed(2)}`;
      }
    }
    return d;
  }

  function implicitPlot(container, p) {
    const colors = p.layers.map((_, k) => color(k));
    legend(container, p.layers.map((l) => l.label), colors);
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: L("implicitPlot") });
    p.layers.forEach((layer, k) => el("path", { d: contourPath(layer, p, f), class: "contour", stroke: colors[k] }, f.body));
    markPoints(f, p);
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      tip.show(`${texHTML(p.xlabel)} = <b>${fmt(f.ix(pt.x))}</b>, ${texHTML(p.ylabel)} = <b>${fmt(f.iy(pt.y))}</b>`, pt.x, pt.y);
    });
    hit.addEventListener("pointerleave", () => tip.hide());
  }

  /* region of the plane where z > 0 (inequalities), shaded, with its boundary */
  function regionPlot(container, p) {
    const layer = p.layers[0], c = color(0);
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: L("regionPlot") });
    const img = document.createElement("canvas");
    img.width = p.nx; img.height = p.ny;
    const ctx = img.getContext("2d");
    ctx.fillStyle = c;
    ctx.globalAlpha = 0.3;
    for (let j = 0; j < p.ny; j++) {
      let run = -1;
      for (let i = 0; i <= p.nx; i++) {
        const z = i < p.nx ? layer.z[j * p.nx + i] : null;
        const inside = z !== null && z > 0;
        if (inside && run < 0) run = i;
        if (!inside && run >= 0) { ctx.fillRect(run, p.ny - 1 - j, i - run, 1); run = -1; }
      }
    }
    const image = el("image", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, preserveAspectRatio: "none", href: img.toDataURL() });
    f.body.insertBefore(image, f.body.firstChild);
    el("path", { d: contourPath(layer, p, f), class: "contour", stroke: c }, f.body);
    markPoints(f, p);
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      const X = f.ix(pt.x), Y = f.iy(pt.y);
      const i = Math.round((X - p.xrange[0]) / (p.xrange[1] - p.xrange[0]) * (p.nx - 1));
      const j = Math.round((Y - p.yrange[0]) / (p.yrange[1] - p.yrange[0]) * (p.ny - 1));
      const z = layer.z[j * p.nx + i];
      tip.show(`<div>${texHTML(p.xlabel)} = <b>${fmt(X)}</b>, ${texHTML(p.ylabel)} = <b>${fmt(Y)}</b></div>` +
               `<div>${z !== null && z > 0 ? L("inRegion") : L("outRegion")}</div>`, pt.x, pt.y);
    });
    hit.addEventListener("pointerleave", () => tip.hide());
  }

  /* level curves f = c of one sampled function, coloured from low (light) to high (dark) */
  function contourPlot(container, p) {
    const layer = p.layers[0], levels = p.levels || [];
    const scale = densityScale(layer.zrange);
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: L("contourPlot") });
    // the lightest 35 % of the ramp would vanish on the page: lines start darker; the zero level of a signed function is grey
    const shade = (c) => {
      if (scale.lo < 0 && scale.hi > 0) {
        if (Math.abs(c) < 1e-12 * scale.hi) return [128, 128, 128];
        return scale.rgb(Math.sign(c) * (0.35 + 0.65 * Math.abs(c) / scale.hi) * scale.hi);
      }
      return scale.rgb(scale.lo + (0.35 + 0.65 * (c - scale.lo) / (scale.hi - scale.lo || 1)) * (scale.hi - scale.lo));
    };
    levels.forEach((c) => {
      const [r, g, b] = shade(c);
      const shifted = { z: layer.z.map((v) => (v === null ? null : v - c)), zrange: layer.zrange };
      el("path", { d: contourPath(shifted, p, f), class: "contour", stroke: `rgb(${r},${g},${b})` }, f.body);
    });
    const bar = document.createElement("div");
    bar.className = "colorbar";
    bar.innerHTML = `<span>${fmt(scale.lo)}</span><span class="bar" style="background:${scale.gradient}"></span><span>${fmt(scale.hi)}</span>`;
    container.appendChild(bar);
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      const X = f.ix(pt.x), Y = f.iy(pt.y);
      const i = Math.round((X - p.xrange[0]) / (p.xrange[1] - p.xrange[0]) * (p.nx - 1));
      const j = Math.round((Y - p.yrange[0]) / (p.yrange[1] - p.yrange[0]) * (p.ny - 1));
      const z = layer.z[j * p.nx + i];
      tip.show(`<div>${texHTML(p.xlabel)} = <b>${fmt(X)}</b>, ${texHTML(p.ylabel)} = <b>${fmt(Y)}</b></div><div>f = <b>${z === null ? L("undefined") : fmt(z)}</b></div>`, pt.x, pt.y);
    });
    hit.addEventListener("pointerleave", () => tip.hide());
  }

  /* marked points with labels (geometry, intersections) */
  function markPoints(f, p) {
    if (!p.points) return;
    for (const pt of p.points) {
      el("circle", { cx: f.sx(pt.x), cy: f.sy(pt.y), r: 4.5, class: "dot", fill: css("--text-primary") }, f.body);
      if (pt.label) {
        const t = el("text", { x: f.sx(pt.x) + 7, y: f.sy(pt.y) - 7, class: "point-label" }, f.body);
        t.textContent = pt.label;
      }
    }
  }

  /* ------------------------------------------------------------ vector / slope field */
  function fieldPlot(container, p) {
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: p.aria || L("plot") });
    const ink = color(0);
    const cell = (p.xrange[1] - p.xrange[0]) / Math.sqrt(Math.max(p.arrows.length, 1)) ;
    const mags = p.arrows.map((a) => Math.hypot(a[2], a[3]));
    const big = Math.max(...mags, 1e-12);
    (p.curves || []).forEach((c) => {
      let d = "";
      c.x.forEach((x, i) => { d += (i ? "L" : "M") + f.sx(x).toFixed(2) + "," + f.sy(c.y[i]).toFixed(2); });
      el("path", { d, class: "series", stroke: color(1) }, f.body);
    });
    p.arrows.forEach((a, k) => {
      const m = mags[k];
      if (m === 0) { el("circle", { cx: f.sx(a[0]), cy: f.sy(a[1]), r: 1.5, fill: ink }, f.body); return; }
      const len = p.normalize ? 0.42 * cell : 0.85 * cell * Math.max(m / big, 0.18);
      const ux = a[2] / m, uy = a[3] / m;
      const x0 = a[0] - (p.normalize ? ux * len : 0), y0 = a[1] - (p.normalize ? uy * len : 0);
      const x1 = a[0] + ux * len, y1 = a[1] + uy * len;
      const X0 = f.sx(x0), Y0 = f.sy(y0), X1 = f.sx(x1), Y1 = f.sy(y1);
      el("line", { x1: X0, y1: Y0, x2: X1, y2: Y1, stroke: ink, "stroke-width": 1.4, "stroke-linecap": "round" }, f.body);
      if (!p.normalize) {
        const ang = Math.atan2(Y1 - Y0, X1 - X0), h = 5;
        const pa = `M${X1},${Y1}L${X1 - h * Math.cos(ang - 0.45)},${Y1 - h * Math.sin(ang - 0.45)}L${X1 - h * Math.cos(ang + 0.45)},${Y1 - h * Math.sin(ang + 0.45)}Z`;
        el("path", { d: pa, fill: ink }, f.body);
      }
    });
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      let best = -1, bd = Infinity;
      p.arrows.forEach((a, k) => { const d = (f.sx(a[0]) - pt.x) ** 2 + (f.sy(a[1]) - pt.y) ** 2; if (d < bd) { bd = d; best = k; } });
      if (best < 0 || bd > 900) { tip.hide(); return; }
      const a = p.arrows[best];
      tip.show(`<div>x = <b>${fmt(a[0])}</b>, y = <b>${fmt(a[1])}</b></div><div>${p.normalize ? L("slope") + " = <b>" + fmt(a[3] / a[2]) + "</b>" : "F = (<b>" + fmt(a[2]) + "</b>, <b>" + fmt(a[3]) + "</b>)"}</div>`,
        f.sx(a[0]), f.sy(a[1]));
    });
    hit.addEventListener("pointerleave", () => tip.hide());
  }

  /* ------------------------------------------------------------ parametric / polar curve */
  function curvePlot(container, p) {
    const colors = p.curves.map((c, k) => color(c.color ?? k));
    if (p.curves.some((c) => c.label)) legend(container, p.curves.map((c) => c.label), colors);
    const f = frame(container, { xr: p.xrange, yr: p.yrange, square: true, aria: p.aria || L("plot") });
    p.curves.forEach((c, k) => {
      let d = "", pen = false;
      for (let i = 0; i < c.x.length; i++) {
        if (c.x[i] === null || c.y[i] === null) { pen = false; continue; }
        d += (pen ? "L" : "M") + f.sx(c.x[i]).toFixed(2) + "," + f.sy(c.y[i]).toFixed(2);
        pen = true;
      }
      el("path", { d, class: "series", stroke: colors[k] }, f.body);
    });
    markPoints(f, p);
    const dot = el("circle", { r: 4.5, class: "dot", fill: colors[0], visibility: "hidden" }, f.svg);
    const tip = tooltip(f.box);
    const hit = el("rect", { x: f.m.l, y: f.m.t, width: f.W, height: f.H, fill: "transparent" }, f.svg);
    hit.addEventListener("pointermove", (evt) => {
      const pt = svgPoint(f.svg, evt);
      let best = null, bestD = Infinity;
      p.curves.forEach((c, k) => c.x.forEach((x, i) => {
        if (x === null || c.y[i] === null) return;
        const dd = (f.sx(x) - pt.x) ** 2 + (f.sy(c.y[i]) - pt.y) ** 2;
        if (dd < bestD) { bestD = dd; best = [k, i]; }
      }));
      if (!best || bestD > 900) { tip.hide(); dot.setAttribute("visibility", "hidden"); return; }
      const [k, i] = best, c = p.curves[k];
      dot.setAttribute("cx", f.sx(c.x[i])); dot.setAttribute("cy", f.sy(c.y[i]));
      dot.setAttribute("fill", colors[k]); dot.setAttribute("visibility", "visible");
      tip.show(`<div>${texHTML(p.tlabel)} = <b>${fmt((c.t || p.t)[i])}</b></div><div>${texHTML(p.xlabel || "x")} = <b>${fmt(c.x[i])}</b>, ${texHTML(p.ylabel || "y")} = <b>${fmt(c.y[i])}</b></div>`,
        f.sx(c.x[i]), f.sy(c.y[i]));
    });
    hit.addEventListener("pointerleave", () => { tip.hide(); dot.setAttribute("visibility", "hidden"); });
  }

  /* ------------------------------------------------------------ surface (3D) */
  function surfacePlot(container, p) {
    const width = Math.max(220, Math.min(620, room(container) || 600));
    const height = Math.round(Math.min(width * 0.8, 440));
    const box = document.createElement("div");
    box.className = "plot plot3d";
    box.style.maxWidth = width + "px";
    box.style.height = height + "px";
    const cv = document.createElement("canvas");
    const dpr = window.devicePixelRatio || 1;
    cv.width = Math.round(width * dpr); cv.height = Math.round(height * dpr);
    cv.style.width = width + "px"; cv.style.height = height + "px";
    cv.tabIndex = 0;
    cv.setAttribute("role", "img");
    cv.setAttribute("aria-label", L("surfacePlot") + (p.aria ? " " + p.aria : ""));
    box.appendChild(cv);
    const tip = document.createElement("div");
    tip.className = "tooltip"; tip.hidden = true;
    box.appendChild(tip);
    container.appendChild(box);
    const ctx = cv.getContext("2d");
    ctx.scale(dpr, dpr);

    const dark = getComputedStyle(document.documentElement).getPropertyValue("color-scheme").includes("dark");
    const stops = dark ? [...BLUE].reverse() : BLUE;
    const ink = css("--text-secondary"), axisC = css("--axis"), gridC = css("--grid");
    // vertices in box coordinates: a z = f(x, y) grid, or a parametric mesh (equal aspect)
    const mesh = !!p.mesh;
    const nx = mesh ? p.nu : p.x.length, ny = mesh ? p.nv : p.y.length;
    const [x0, x1] = mesh ? p.xrange : [p.x[0], p.x[nx - 1]], [y0, y1] = mesh ? p.yrange : [p.y[0], p.y[ny - 1]];
    const [z0, z1] = p.zrange;
    let BX = 1, BY = 1, ZH = 0.7;                     // half sizes of the box
    if (mesh) {
      const big = Math.max(x1 - x0, y1 - y0, z1 - z0);
      BX = (x1 - x0) / big; BY = (y1 - y0) / big; ZH = Math.max((z1 - z0) / big, 0.05);
    }
    const N = nx * ny, VX = new Array(N), VY = new Array(N), Z = new Array(N);
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
      const q = j * nx + i, zv = p.z[q];
      if (mesh) {
        const xv = p.X[q], yv = p.Y[q];
        const ok = zv !== null && xv !== null && yv !== null;
        VX[q] = ok ? BX * (2 * (xv - x0) / (x1 - x0) - 1) : null;
        VY[q] = ok ? BY * (2 * (yv - y0) / (y1 - y0) - 1) : null;
        Z[q] = ok ? ZH * (2 * (zv - z0) / (z1 - z0) - 1) : null;
      } else {
        VX[q] = 2 * (p.x[i] - x0) / (x1 - x0) - 1;
        VY[q] = 2 * (p.y[j] - y0) / (y1 - y0) - 1;
        Z[q] = zv === null ? null : 2 * ZH * ((Math.min(Math.max(zv, z0), z1) - z0) / (z1 - z0) - 0.5);
      }
    }
    const T = p.z.map((v) => v === null ? null : (Math.min(Math.max(v, z0), z1) - z0) / (z1 - z0));
    const quads = [];
    for (let j = 0; j < ny - 1; j++) {
      for (let i = 0; i < nx - 1; i++) {
        const k = [j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i];
        if (k.some((q) => Z[q] === null)) continue;
        // world normal of the quad (for shading): cross product of the diagonals
        const d1 = [VX[k[2]] - VX[k[0]], VY[k[2]] - VY[k[0]], Z[k[2]] - Z[k[0]]];
        const d2 = [VX[k[3]] - VX[k[1]], VY[k[3]] - VY[k[1]], Z[k[3]] - Z[k[1]]];
        let n = [d1[1] * d2[2] - d1[2] * d2[1], d1[2] * d2[0] - d1[0] * d2[2], d1[0] * d2[1] - d1[1] * d2[0]];
        const nn = Math.hypot(...n) || 1;
        n = n.map((c) => c / nn);
        const t = (T[k[0]] + T[k[1]] + T[k[2]] + T[k[3]]) / 4;
        quads.push({ k, n, t });
      }
    }
    const light = [-0.35, -0.55, 0.76];
    let az = -0.85, elv = 0.5;
    let proj = [];
    const S = Math.min(width, height) * 0.33, cx = width / 2, cy = height / 2 + 6;

    function project(x, y, z) {
      const ca = Math.cos(az), sa = Math.sin(az), ce = Math.cos(elv), se = Math.sin(elv);
      const xr = x * ca - y * sa, yr = x * sa + y * ca;
      return [cx + S * xr, cy - S * (z * ce + yr * se), yr * ce - z * se];   // screen x, screen y, depth (far = large)
    }

    function label(text, x, y, z, align, dx = 0, dy = 0) {
      const [px, py] = project(x, y, z);
      ctx.fillStyle = ink;
      ctx.font = "11px " + (css("--sans") || "sans-serif");
      ctx.textAlign = align || "center";
      ctx.fillText(text, px + dx, py + 4 + dy);
    }

    function draw() {
      ctx.clearRect(0, 0, width, height);
      proj = new Array(N);
      for (let q = 0; q < N; q++) proj[q] = Z[q] === null ? null : project(VX[q], VY[q], Z[q]);
      // back walls of the box: floor grid
      ctx.strokeStyle = gridC; ctx.lineWidth = 1;
      for (let s = -1; s <= 1.001; s += 0.5) {
        for (const [a, b] of [[[s * BX, -BY, -ZH], [s * BX, BY, -ZH]], [[-BX, s * BY, -ZH], [BX, s * BY, -ZH]]]) {
          const pa = project(...a), pb = project(...b);
          ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]); ctx.stroke();
        }
      }
      // z axis on the leftmost vertical edge of the box
      const corners = [[-BX, -BY], [BX, -BY], [BX, BY], [-BX, BY]];
      const zc = corners.reduce((best, c) => project(c[0], c[1], 0)[0] < project(best[0], best[1], 0)[0] ? c : best);
      ctx.strokeStyle = axisC;
      const pa = project(zc[0], zc[1], -ZH), pb = project(zc[0], zc[1], ZH);
      ctx.beginPath(); ctx.moveTo(pa[0], pa[1]); ctx.lineTo(pb[0], pb[1]); ctx.stroke();
      // surface, far to near
      const order = quads.map((q) => [q, (proj[q.k[0]][2] + proj[q.k[1]][2] + proj[q.k[2]][2] + proj[q.k[3]][2]) / 4]);
      order.sort((a, b) => b[1] - a[1]);
      const shadeL = light;
      for (const [q] of order) {
        const lam = 0.62 + 0.38 * Math.abs(q.n[0] * shadeL[0] + q.n[1] * shadeL[1] + q.n[2] * shadeL[2]);
        const [r, g, b] = ramp(stops, q.t).map((c) => Math.round(Math.min(255, c * lam)));
        ctx.fillStyle = `rgb(${r},${g},${b})`;
        ctx.strokeStyle = `rgba(${r},${g},${b},1)`;
        ctx.lineWidth = 0.6;
        ctx.beginPath();
        q.k.forEach((v, m) => (m ? ctx.lineTo(proj[v][0], proj[v][1]) : ctx.moveTo(proj[v][0], proj[v][1])));
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }
      // axis labels on the edges nearest to the viewer
      const ny_edge = project(0, -BY, -ZH)[2] < project(0, BY, -ZH)[2] ? -1 : 1;
      const nx_edge = project(-BX, 0, -ZH)[2] < project(BX, 0, -ZH)[2] ? -1 : 1;
      label(fmt(x0), -BX, ny_edge * (BY + 0.15), -ZH);
      label(fmt(x1), BX, ny_edge * (BY + 0.15), -ZH);
      label(p.xlabel, 0, ny_edge * (BY + 0.28), -ZH);
      label(fmt(y0), nx_edge * (BX + 0.15), -BY, -ZH);
      label(fmt(y1), nx_edge * (BX + 0.15), BY, -ZH);
      label(p.ylabel, nx_edge * (BX + 0.28), 0, -ZH);
      label(fmt(z0), zc[0], zc[1], -ZH, "right", -8, -14);   // above the floor corner, clear of the x and y labels
      label(fmt(z1), zc[0], zc[1], ZH, "right", -8);
      label("z", zc[0], zc[1], 0, "right", -8);
    }

    draw();
    const bar = document.createElement("div");
    bar.className = "colorbar";
    const grad = `linear-gradient(90deg, ${stops.join(", ")})`;
    bar.innerHTML = `<span>${fmt(z0)}</span><span class="bar" style="background:${grad}"></span><span>${fmt(z1)}</span><span class="plot-hint">${L("rotateHint")}</span>`;
    container.appendChild(bar);

    let drag = null;
    cv.addEventListener("pointerdown", (evt) => { drag = [evt.clientX, evt.clientY]; cv.setPointerCapture(evt.pointerId); tip.hidden = true; });
    cv.addEventListener("pointerup", () => { drag = null; });
    cv.addEventListener("pointercancel", () => { drag = null; });
    cv.addEventListener("pointermove", (evt) => {
      if (drag) {
        az += (evt.clientX - drag[0]) * 0.01;
        elv = Math.min(1.45, Math.max(0.05, elv + (evt.clientY - drag[1]) * 0.01));
        drag = [evt.clientX, evt.clientY];
        requestAnimationFrame(draw);
        return;
      }
      const r = cv.getBoundingClientRect();
      const mx = (evt.clientX - r.left) * (width / r.width), my = (evt.clientY - r.top) * (height / r.height);
      let best = -1, bestDepth = Infinity;
      proj.forEach((pp, q) => {
        if (!pp) return;
        const d2 = (pp[0] - mx) ** 2 + (pp[1] - my) ** 2;
        if (d2 < 100 && pp[2] < bestDepth) { bestDepth = pp[2]; best = q; }
      });
      if (best < 0) { tip.hidden = true; return; }
      const i = best % nx, j = Math.floor(best / nx);
      const bx = mesh ? p.X[best] : p.x[i], by = mesh ? p.Y[best] : p.y[j];
      tip.innerHTML = `<div>${texHTML(p.xlabel)} = <b>${fmt(bx)}</b>, ${texHTML(p.ylabel)} = <b>${fmt(by)}</b></div><div>z = <b>${fmt(p.z[best])}</b></div>`;
      tip.hidden = false;
      const left = proj[best][0] + 14 + tip.offsetWidth > width ? proj[best][0] - tip.offsetWidth - 14 : proj[best][0] + 14;
      tip.style.left = Math.max(0, left) + "px";
      tip.style.top = Math.max(0, proj[best][1] - 10) + "px";
    });
    cv.addEventListener("pointerleave", () => { tip.hidden = true; });
    cv.addEventListener("keydown", (evt) => {
      const step = 0.12;
      if (evt.key === "ArrowLeft") az -= step;
      else if (evt.key === "ArrowRight") az += step;
      else if (evt.key === "ArrowUp") elv = Math.min(1.45, elv + step);
      else if (evt.key === "ArrowDown") elv = Math.max(0.05, elv - step);
      else return;
      evt.preventDefault();
      draw();
    });
  }

  /* ------------------------------------------------------------ map (coastlines and borders from Earth) */
  let world = null;
  function loadWorld() {
    if (!world) world = fetch("world.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    return world;
  }

  function mapPlot(container, p) {
    const DEG = Math.PI / 180;
    const width = Math.max(280, Math.min(760, room(container) || 640));
    let lonC = 0, latC = 12, latSpan = 145, k = 1;          // whole world, from 60° S to 85° N
    let height = Math.round(width / 2.4);
    if (p.view) {
      height = Math.round(Math.min(440, Math.max(220, width / 1.6)));
      latC = p.view.lat; lonC = p.view.lon; latSpan = p.view.span;
      k = Math.max(0.2, Math.cos(latC * DEG));
      if (latSpan * (width / height) / k > 360) { lonC = 0; latC = 12; latSpan = 145; k = 1; height = Math.round(width / 2.4); }
    }
    const scale = height / latSpan;                           // pixels per degree of latitude
    const wrap = (d) => ((d + 540) % 360) - 180;
    const sx = (lon) => width / 2 + wrap(lon - lonC) * k * scale;
    const sy = (lat) => height / 2 - (lat - latC) * scale;
    const box = document.createElement("div");
    box.className = "plot map";
    box.style.maxWidth = width + "px";
    const svg = el("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": p.aria || L("plot") });
    box.appendChild(svg);
    container.appendChild(box);
    el("rect", { class: "sea", x: 0, y: 0, width, height }, svg);
    const grid = el("g", { class: "grid" }, svg);
    const step = latSpan > 90 ? 30 : latSpan > 40 ? 10 : latSpan > 15 ? 5 : latSpan > 6 ? 2 : 1;
    for (let lat = -90; lat <= 90; lat += step) el("line", { x1: 0, x2: width, y1: sy(lat), y2: sy(lat) }, grid);
    for (let lon = -180; lon < 180; lon += step) {
      const x = sx(lon);
      if (x >= 0 && x <= width) el("line", { x1: x, x2: x, y1: 0, y2: height }, grid);
    }
    const base = el("g", {}, svg);
    const over = el("g", {}, svg);
    const path = (lons, lats) => {
      let d = "", pen = false, px = null;
      for (let i = 0; i < lons.length; i++) {
        if (lons[i] === null || lats[i] === null) { pen = false; continue; }
        const x = sx(lons[i]), y = sy(lats[i]);
        if (pen && Math.abs(x - px) > width / 2) pen = false;    // seam of the map
        d += (pen ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1);
        pen = true; px = x;
      }
      return d;
    };
    (p.routes || []).forEach((r) => el("path", { d: path(r.lon, r.lat), class: "route", stroke: color(1) }, over));
    const placed = [];                                       // label boxes, so that labels never overlap
    const free = (b) => placed.every((q) => b.x2 < q.x1 || b.x1 > q.x2 || b.y2 < q.y1 || b.y1 > q.y2);
    const pts = (p.points || []).slice().sort((a, b) => (b.main ? 1 : 0) - (a.main ? 1 : 0));
    pts.forEach((pt) => {
      const x = sx(pt.lon), y = sy(pt.lat);
      const c = el("circle", { cx: x, cy: y, r: pt.main ? 5 : 3.5, class: "dot", fill: pt.main ? color(1) : color(0) }, over);
      el("title", {}, c).textContent = pt.label;
      if (!pt.label || pts.length > 30) return;
      const w = 6.4 * pt.label.length, right = x > width - w - 12;
      const box = { x1: right ? x - 7 - w : x + 7, x2: right ? x - 7 : x + 7 + w, y1: y - 8, y2: y + 6 };
      if (!pt.main && !free(box)) return;
      placed.push(box);
      const t = el("text", { x: right ? x - 7 : x + 7, y: y + 4, class: "point-label" + (pt.main ? " main" : "") }, over);
      if (right) t.setAttribute("text-anchor", "end");
      t.textContent = pt.label;
    });
    loadWorld().then((w) => {
      if (!w) return;
      const draw = (lines, cls) => {
        let d = "";
        for (const line of lines) {
          const lons = [], lats = [];
          for (let i = 0; i < line.length; i += 2) { lons.push(line[i] / 10); lats.push(line[i + 1] / 10); }
          d += path(lons, lats);
        }
        el("path", { d, class: cls }, base);
      };
      draw(w.borders || [], "border");
      draw(w.coast || [], "coast");
    });
  }

  /* ------------------------------------------------------------ probability tree
   * p.root = {children: [{label, plabel, llabel?, hl?, children?}, …]}: labels are LaTeX; the branch weight plabel
   * sits on the branch, the leaf caption llabel to the right of the leaf; hl marks the branches that lead to the answer. */
  function treePlot(container, p, leafWidth) {
    const leaves = [];
    let depth = 0, longest = 0;
    (function walk(n, d) {
      n.depth = d;
      depth = Math.max(depth, d);
      if (n.children && n.children.length) n.children.forEach((c) => walk(c, d + 1));
      else { leaves.push(n); longest = Math.max(longest, (n.llabel || "").replace(/\\[a-z]+|[{}]/g, "").length); }
    })(p.root, 0);
    if (!depth) return;
    const width = Math.max(240, Math.min(720, room(container) || 600));
    const leafW = leafWidth || Math.min(width * 0.42, 16 + 7.5 * longest);
    const rowH = leaves.length > 8 ? 30 : 42;
    const height = leaves.length * rowH + 8;
    const x0 = 12, colW = (width - leafW - x0 - 20) / depth;
    leaves.forEach((n, i) => { n.y = 4 + rowH * (i + 0.5); });
    (function place(n) {
      n.x = x0 + n.depth * colW;
      if (n.children && n.children.length) {
        n.children.forEach(place);
        n.y = (n.children[0].y + n.children[n.children.length - 1].y) / 2;
      }
    })(p.root);
    const box = document.createElement("div");
    box.className = "plot tree";
    box.style.maxWidth = width + "px";
    box.style.height = height + "px";
    const svg = el("svg", { viewBox: `0 0 ${width} ${height}`, width, height, role: "img", "aria-label": p.aria || L("plot") }, box);
    container.appendChild(box);
    const html = (cls, latex, x, y) => {
      const d = document.createElement("div");
      d.className = cls;
      d.style.left = x.toFixed(1) + "px";
      d.style.top = y.toFixed(1) + "px";
      d.innerHTML = texHTML(latex);
      box.appendChild(d);
      return d;
    };
    const plain = el("g", { class: "branch" }, svg);
    const marked = el("g", { class: "branch hl" }, svg);
    (function draw(n) {
      (n.children || []).forEach((c) => {
        el("line", { x1: n.x + (n.depth ? 10 : 0), y1: n.y, x2: c.x - 10, y2: c.y }, c.hl ? marked : plain);
        if (c.plabel) html("tree-p" + (c.hl ? " hl" : ""), c.plabel, (n.x + c.x) / 2, (n.y + c.y) / 2);
        html("tree-node" + (c.hl ? " hl" : ""), c.label, c.x, c.y);
        if (c.llabel) html("tree-leaf", c.llabel, c.x + 18, c.y);
        draw(c);
      });
    })(p.root);
    el("circle", { cx: p.root.x, cy: p.root.y, r: 3.5, class: "tree-root" }, svg);
    // the room for the leaf captions was guessed from their length: measured (again once the fonts are in), the
    // tree is laid out anew with more room when a caption sticks out
    const fit = () => {
      if (!box.isConnected) return;
      const right = Math.max(0, ...[...box.querySelectorAll(".tree-leaf")].map((d) => d.offsetLeft + d.offsetWidth));
      if (right > width - 2 && leafW < width * 0.75) {
        box.remove();
        treePlot(container, p, Math.min(width * 0.75, leafW + right - width + 6));
      }
    };
    fit();
    if (box.isConnected && document.fonts) document.fonts.ready.then(fit);
  }

  window.SymbolicPlot = {
    render(container, p) {
      try {
        if (p.type === "line") return linePlot(container, p);
        if (p.type === "points") return pointsPlot(container, p);
        if (p.type === "density") return densityPlot(container, p);
        if (p.type === "implicit") return implicitPlot(container, p);
        if (p.type === "region") return regionPlot(container, p);
        if (p.type === "contour") return contourPlot(container, p);
        if (p.type === "curve") return curvePlot(container, p);
        if (p.type === "surface") return surfacePlot(container, p);
        if (p.type === "field") return fieldPlot(container, p);
        if (p.type === "map") return mapPlot(container, p);
        if (p.type === "tree") return treePlot(container, p);
      } catch (e) {
        console.error(e);
        container.textContent = L("plotUnavailable");
      }
    },
  };
})();
