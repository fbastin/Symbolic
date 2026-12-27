/* Symbolic — query form, result pods, history. */
(function () {
  "use strict";
  const $ = (s, root = document) => root.querySelector(s);
  const form = $("#search"), input = $("#q"), results = $("#results");
  const examples = $("#examples"), recentBox = $("#recent"), help = $("#help");

  const I18n = window.SymbolicI18n;
  const t = I18n.t;
  const langToggle = $("#lang-toggle");

  /* ------------------------------------------------------------ helpers */
  /* More places where a too-wide formula may break, besides "=", "+"…: after a comma, between the words of a
     \text{…}, every ten digits of a long number. Only outside braces: KaTeX breaks lines at the top level only. */
  /* Before breaking: the outermost \left( … \right) pairs become plain (or \Big) delimiters, so that what they
     hold is at the top level too. */
  function opened(latex) {
    let out = "", depth = 0, level = 0, start = -1, open = "", openLen = 0, i = 0;
    while (i < latex.length) {
      const rest = latex.slice(i);
      const lr = depth === 0 && /^\\(left|right)(?![a-zA-Z])\s*(\\[a-zA-Z]+|\\.|.)/.exec(rest);
      if (lr) {
        if (lr[1] === "left") {
          if (level++ === 0) {
            start = out.length; open = lr[2]; openLen = lr[0].length; out += lr[0]; i += lr[0].length;
            continue;
          }
        } else if (--level === 0) {
          const inner = out.slice(start + openLen);
          const tall = /\\(?:frac|dfrac|tfrac|sum|int|prod|binom|begin|sqrt)/.test(inner);
          const delim = (d, side) => d === "." ? "" : (tall ? "\\Big" + side + " " : "") + d;
          out = out.slice(0, start) + delim(open, "l") + " " + inner + delim(lr[2], "r") + " ";
          i += lr[0].length;
          continue;
        }
        out += lr[0];
        i += lr[0].length;
        continue;
      }
      const cmd = /^\\(?:[a-zA-Z]+|.)/.exec(rest);
      if (cmd) { out += cmd[0]; i += cmd[0].length; continue; }
      const c = latex[i++];
      if (c === "{") depth++;
      else if (c === "}") depth--;
      out += c;
    }
    return level === 0 ? out : latex;
  }

  function breakable(latex) {
    latex = opened(latex);
    let out = "", depth = 0, i = 0;
    while (i < latex.length) {
      const rest = latex.slice(i);
      const text = depth === 0 && /^\\text\{([^{}\\$]*)\}/.exec(rest);
      if (text) {
        const words = text[1].match(/[^ ]+ *| +/g) || [""];     // each word with the spaces after it
        out += words.map((w) => "\\text{" + w + "}").join("\\allowbreak ");
        i += text[0].length;
        continue;
      }
      const cmd = /^\\(?:[a-zA-Z]+|.)/.exec(rest);
      if (cmd) { out += cmd[0]; i += cmd[0].length; continue; }
      const digits = depth === 0 && /^\d[\d.]{15,}/.exec(rest);
      if (digits) {
        out += digits[0].match(/.{1,10}/g).join("\\allowbreak ");
        i += digits[0].length;
        continue;
      }
      const c = latex[i++];
      if (c === "{") depth++;
      else if (c === "}") depth--;
      out += c;
      if (c === "," && depth === 0) out += "\\allowbreak ";
    }
    return out;
  }

  /* A formula wider than its box is set again as inline math in display style, which KaTeX may break after "=",
     "+"…; the lines after the first are indented. What still does not fit (a table, a wide matrix) scrolls
     sideways, with a shadow on the side where there is more. Done again whenever the box changes width: rotation,
     steps opened. */
  const fittedWidth = new WeakMap();
  /* The rows of a formula that is one aligned block, each a list of cells (split at &); or null. */
  function alignedRows(latex) {
    const block = /^\\begin\{aligned\}([\s\S]*)\\end\{aligned\}$/.exec(latex.trim());
    if (!block || block[1].includes("\\begin")) return null;
    return block[1].split("\\\\").map((row) => row.replace(/(^|[^\\])&/g, "$1\u0000").split("\u0000")
      .map((cell) => cell.trim()).filter((cell, k) => cell || k === 0));
  }
  function setMath(node, wrap, narrow) {
    const latex = narrow ? node.dataset.narrow : node.dataset.latex;
    const rows = wrap && alignedRows(latex);
    if (rows) {
      // one line per row, its first cell broken like any formula, the next ones each kept whole (f(0) = …)
      node.textContent = "";
      for (const row of rows) {
        const line = document.createElement("div");
        row.forEach((cell, k) => {
          const span = document.createElement("span");
          if (k) {
            span.className = "cell";
            line.appendChild(document.createTextNode(" "));
          }
          katex.render("\\displaystyle " + (k ? cell.replace(/^\\q?quad\s*/, "") : breakable(cell)), span,
                       { displayMode: false, throwOnError: false, output: "html" });
          line.appendChild(span);
        });
        node.appendChild(line);
      }
    } else {
      katex.render(wrap ? "\\displaystyle " + breakable(latex) : latex, node,
                   { displayMode: !wrap, throwOnError: false, output: "html" });
    }
    node.classList.toggle("wrap", wrap);
    node.classList.toggle("narrow", !!narrow);
  }
  /* A formula may come with a narrow form (a table with its rows and columns swapped): shown when the usual one
     does not fit. */
  function fitMath(node) {
    const width = node.clientWidth;
    if (!width || fittedWidth.get(node) === width || !node.isConnected) return;
    fittedWidth.set(node, width);
    try {
      if (node.classList.contains("wrap") || node.classList.contains("narrow")) setMath(node, false, false);
      const narrow = !!node.dataset.narrow && node.scrollWidth > width + 1;
      if (narrow) setMath(node, false, true);
      if (node.scrollWidth > width + 1) setMath(node, true, narrow);
    } catch (e) { /* keep what is there */ }
    node.classList.toggle("scrolls", node.scrollWidth > width + 1);
  }
  // re-rendered on the next frame, outside the observer's callback (its own size change would loop otherwise)
  const fitter = window.ResizeObserver
    ? new ResizeObserver((entries) => requestAnimationFrame(() => entries.forEach((e) => fitMath(e.target))))
    : null;
  // KaTeX's fonts often arrive after the first formulas were measured, and change their width: measure again
  if (fitter && document.fonts && document.fonts.addEventListener) {
    document.fonts.addEventListener("loadingdone", () => {
      document.querySelectorAll(".math[data-latex]").forEach((node) => { fittedWidth.delete(node); fitMath(node); });
    });
  }

  function renderMath(latex, node, narrow) {
    if (window.katex) {
      try {
        katex.render(latex, node, { displayMode: true, throwOnError: false, output: "html" });
        node.dataset.latex = latex;
        if (narrow) node.dataset.narrow = narrow;
        if (fitter) fitter.observe(node);
        return;
      } catch (e) { /* fall back to raw text */ }
    }
    node.textContent = latex;
    node.classList.add("raw");
  }

  /* Prose with inline math written as \( ... \). */
  function renderRich(text, node) {
    const parts = String(text).split(/\\\((.+?)\\\)/s);
    parts.forEach((part, k) => {
      if (k % 2 === 0) {
        if (part) node.appendChild(document.createTextNode(part));
        return;
      }
      const span = document.createElement("span");
      if (window.katex) {
        try { katex.render(part, span, { displayMode: false, throwOnError: false }); }
        catch (e) { span.textContent = part; }
      } else {
        span.textContent = part;
      }
      node.appendChild(span);
    });
  }

  /* ------------------------------------------------------------ step-by-step panel */
  function stepsPanel(steps) {
    const panel = document.createElement("div");
    panel.className = "steps";
    panel.hidden = true;
    const head = document.createElement("div");
    head.className = "steps-head";
    const title = document.createElement("span");
    title.textContent = t("stepsTitle");
    const controls = document.createElement("div");
    controls.className = "steps-controls";
    const next = document.createElement("button");
    next.type = "button";
    next.textContent = t("nextStep");
    const all = document.createElement("button");
    all.type = "button";
    all.textContent = t("showAll");
    controls.append(next, all);
    head.append(title, controls);

    const list = document.createElement("ol");
    list.className = "step-list";
    const items = steps.map((st) => {
      const li = document.createElement("li");
      li.className = "step" + (st.depth === 0 ? " step-main" : " step-sub");
      li.style.setProperty("--depth", st.depth);
      if (st.text) {
        const p = document.createElement("div");
        p.className = "step-text";
        renderRich(st.text, p);
        li.appendChild(p);
      }
      if (st.latex) {
        const mth = document.createElement("div");
        mth.className = "math";
        renderMath(st.latex, mth, st.narrow);
        li.appendChild(mth);
      }
      li.hidden = true;
      list.appendChild(li);
      return li;
    });

    let shown = 0;
    const counter = document.createElement("span");
    counter.className = "steps-count";
    controls.prepend(counter);
    function reveal(n) {
      shown = Math.min(items.length, n);
      items.forEach((li, k) => (li.hidden = k >= shown));
      counter.textContent = `${shown} / ${items.length}`;
      const done = shown >= items.length;
      next.hidden = all.hidden = done;
      if (!done && shown > 0) items[shown - 1].scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    next.addEventListener("click", () => reveal(shown + 1));
    all.addEventListener("click", () => reveal(items.length));
    panel.append(head, list);
    panel.open = (everything) => { panel.hidden = false; reveal(everything ? items.length : Math.max(shown, 1)); };
    return panel;
  }

  function chip(text, onClick) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = text;
    b.addEventListener("click", onClick || (() => go(text)));
    return b;
  }

  /* ------------------------------------------------------------ history */
  const RECENT_KEY = "symbolic.recent";
  const loadRecent = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch { return []; } };
  function saveRecent(q) {
    const list = [q, ...loadRecent().filter((x) => x !== q)].slice(0, 8);
    try { localStorage.setItem(RECENT_KEY, JSON.stringify(list)); } catch { /* private mode */ }
  }
  function showRecent() {
    const list = loadRecent();
    recentBox.replaceChildren();
    if (!list.length) { recentBox.hidden = true; return; }
    const label = document.createElement("span");
    label.className = "label";
    label.textContent = t("recent");
    recentBox.append(label, ...list.map((q) => { const c = chip(q); if (q.length > 40) c.title = q; return c; }));
    recentBox.hidden = false;
  }

  /* ------------------------------------------------------------ pods */
  function podNode(pod) {
    const sec = document.createElement("section");
    sec.className = "pod" + (pod.primary ? " primary" : "") + (pod.warn ? " warn" : "");
    const head = document.createElement("header");
    const h = document.createElement("h2");
    h.textContent = pod.title;
    head.appendChild(h);
    const body = document.createElement("div");
    body.className = "pod-body";

    const texts = [];
    for (const it of pod.items || []) {
      const row = document.createElement("div");
      row.className = "item";
      if (it.caption) {
        const c = document.createElement("span");
        c.className = "caption";
        c.textContent = it.caption;
        row.appendChild(c);
      }
      if (it.plain !== undefined) {
        const p = document.createElement("p");
        p.className = "plain";
        if (it.lang) p.lang = it.lang;
        p.textContent = it.plain;
        row.appendChild(p);
      } else {
        const m = document.createElement("div");
        m.className = "math";
        renderMath(it.latex, m, it.narrow);
        row.appendChild(m);
      }
      texts.push((it.caption ? it.caption + t("captionSep") : "") + (it.text ?? it.plain ?? ""));
      body.appendChild(row);
    }
    // plots need the pod to be in the DOM to measure its width: render on next frame
    if (pod.plot) requestAnimationFrame(() => window.SymbolicPlot.render(body, pod.plot));

    let panel = null;
    const actions = document.createElement("div");
    actions.className = "pod-actions";
    if (pod.steps && pod.steps.length) {
      panel = stepsPanel(pod.steps);
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "steps-btn";
      btn.textContent = t("steps");
      btn.setAttribute("aria-expanded", "false");
      btn.addEventListener("click", () => {
        if (panel.hidden) { panel.open(false); btn.setAttribute("aria-expanded", "true"); btn.classList.add("on"); }
        else { panel.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.classList.remove("on"); }
      });
      sec.openSteps = () => { panel.open(true); btn.setAttribute("aria-expanded", "true"); btn.classList.add("on"); };
      actions.appendChild(btn);
    }
    if (texts.length) {
      const plain = document.createElement("button");
      plain.type = "button";
      plain.textContent = t("plain");
      let pre = null;
      plain.addEventListener("click", () => {
        if (pre) { pre.remove(); pre = null; plain.textContent = t("plain"); return; }
        pre = document.createElement("pre");
        pre.className = "plaintext";
        pre.textContent = texts.join("\n");
        body.appendChild(pre);
        plain.textContent = t("hide");
      });
      const copy = document.createElement("button");
      copy.type = "button";
      copy.textContent = t("copy");
      copy.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(texts.join("\n"));
          copy.textContent = t("copied");
        } catch { copy.textContent = t("failed"); }
        setTimeout(() => (copy.textContent = t("copy")), 1400);
      });
      actions.append(plain, copy);
    }
    if (actions.childElementCount) head.appendChild(actions);
    sec.append(head, body);
    if (panel) sec.appendChild(panel);
    return sec;
  }

  function message(kind, text, hint) {
    const box = document.createElement("div");
    box.className = "message" + (kind === "warn" ? " warn" : "");
    const p = document.createElement("p");
    p.textContent = text;
    box.appendChild(p);
    if (hint) {
      const h = document.createElement("p");
      h.className = "hint";
      h.textContent = hint;
      box.appendChild(h);
    }
    return box;
  }

  /* ------------------------------------------------------------ query */
  let current = 0;
  let currentQuery = null;
  async function run(q) {
    currentQuery = q;
    const ticket = ++current;
    examples.hidden = true;
    help.hidden = true;
    results.replaceChildren(...["", "tall", ""].map((c) => {
      const d = document.createElement("div");
      d.className = "skeleton " + c;
      return d;
    }));
    let data;
    try {
      // Relative URL: works at the root of the local server and under a sub-path (/symbolic/).
      const r = await fetch("api/query?i=" + encodeURIComponent(q) + "&lang=" + I18n.lang);
      data = await r.json();
    } catch (e) {
      data = { pods: [], error: t("unreachable") };
    }
    if (ticket !== current) return;
    lastData = data;
    show(data);
    if (!data.error) { saveRecent(q); showRecent(); }
  }

  let lastData = null;

  function show(data) {
    results.replaceChildren();
    const pods = data.pods || [];
    const nodes = pods.map(podNode);
    nodes.forEach((n) => results.appendChild(n));
    if (data.show_steps) {
      const target = nodes.find((n, k) => n.openSteps && pods[k].primary) || nodes.find((n) => n.openSteps);
      if (target) target.openSteps();
      else results.appendChild(message("warn", t("noSteps")));
    }
    if (data.error) results.appendChild(message("error", data.error, data.hint));
    if (data.warning) results.appendChild(message("warn", data.warning));
    if (data.timed_out && data.timed_out.length)
      results.appendChild(message("warn", t("timedOut") + data.timed_out.join(", ") + "."));
    if (data.elapsed !== undefined) {
      const meta = document.createElement("p");
      meta.className = "meta";
      meta.textContent = t("elapsed")(data.elapsed);
      results.appendChild(meta);
    }
  }

  function go(q, push = true) {
    q = q.trim();
    if (!q) return;
    input.value = q;
    if (push) {
      const lang = new URLSearchParams(location.search).get("lang");
      history.pushState({ q }, "", "?i=" + encodeURIComponent(q) + (lang ? "&lang=" + lang : ""));
    }
    document.title = q + " — Symbolic";
    run(q);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function home() {
    currentQuery = null;
    lastData = null;
    results.replaceChildren();
    examples.hidden = false;
    input.value = "";
    document.title = t("title");
  }

  /* ------------------------------------------------------------ wiring */
  function showExamples() {
    examples.replaceChildren();
    for (const [title, list] of I18n.examples()) {
      const g = document.createElement("div");
      g.className = "group";
      const h = document.createElement("h3");
      h.textContent = title;
      const chips = document.createElement("div");
      chips.className = "chips";
      chips.append(...list.map((q) => chip(q)));
      g.append(h, chips);
      examples.appendChild(g);
    }
  }

  /* Language switch: translate the page, then redo the current query in the new language. */
  langToggle.addEventListener("click", () => I18n.set(I18n.lang === "fr" ? "en" : "fr"));
  I18n.onChange((lang) => {
    const url = new URL(location.href);
    if (url.searchParams.has("lang")) {
      url.searchParams.set("lang", lang);
      history.replaceState(history.state, "", url);
    }
    showExamples();
    showRecent();
    if (currentQuery) run(currentQuery); else document.title = t("title");
  });

  form.addEventListener("submit", (e) => { e.preventDefault(); go(input.value); });
  $("#show-help").addEventListener("click", (e) => { e.preventDefault(); help.hidden = !help.hidden; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && document.activeElement !== input) { e.preventDefault(); input.focus(); input.select(); }
  });
  window.addEventListener("popstate", () => {
    const q = new URLSearchParams(location.search).get("i");
    if (q) go(q, false); else home();
  });

  let resizeTimer;
  let lastWidth = window.innerWidth;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (Math.abs(window.innerWidth - lastWidth) > 60 && lastData && examples.hidden) {
        lastWidth = window.innerWidth;
        show(lastData);   // re-draw the plots at the new width, without a new request
      }
    }, 300);
  });

  I18n.apply();
  showExamples();
  showRecent();
  const initial = new URLSearchParams(location.search).get("i");
  if (initial) go(initial, false); else { document.title = t("title"); input.focus(); }
})();
