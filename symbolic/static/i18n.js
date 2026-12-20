/* Symbolic — interface language (French / English).

   The language is, in this order: ?lang=fr|en in the address (remembered), the last choice made
   with the FR/EN button (localStorage "symbolic.lang"), the host page's hint (<html data-host-lang>,
   set by a site that embeds Symbolic), then the browser's language (French if it is French,
   English otherwise).

   Static text of index.html carries data-i18n="key" (text), data-i18n-placeholder,
   data-i18n-aria (aria-label) or data-i18n-html (trusted markup from this file). Elements given by
   a host page can carry data-fr / data-en (text) and data-href-fr / data-href-en (link). */
(function () {
  "use strict";
  const KEY = "symbolic.lang";
  const LANGS = ["fr", "en"];

  const STRINGS = {
    fr: {
      title: "Symbolic — moteur de calcul",
      home: "Symbolic, accueil",
      tagline: "Calcul formel, tracés, unités",
      query: "Requête",
      placeholder: "Ex. : intégrale de 0 à 1 de x^2 dx, résoudre x^2 = 2, 10 km en miles…",
      compute: "Calculer",
      press: "Appuyez sur",
      toType: "pour saisir",
      langs: "français ou anglais",
      help: "aide",
      examples: "Exemples",
      footer: "Symbolic · moteur de calcul formel fondé sur SymPy",
      switchTo: "EN",
      switchTitle: "Switch to English",
      recent: "Récents :",
      steps: "Étapes",
      stepsTitle: "Solution étape par étape",
      nextStep: "Étape suivante",
      showAll: "Tout afficher",
      plain: "Texte brut",
      hide: "Masquer",
      copy: "Copier",
      copied: "Copié ✓",
      failed: "Échec",
      captionSep: " : ",
      noSteps: "Pas de solution étape par étape disponible pour cette requête.",
      unreachable: "Le service de calcul ne répond pas. Réessayez dans un instant.",
      timedOut: "Calculs abandonnés faute de temps : ",
      elapsed: (s) => `Calculé en ${s.toFixed(2).replace(".", ",")} s`,
      plot: "Tracé",
      plotOf: "Tracé de ",
      partialSums: "Sommes partielles",
      densityPlot: "Tracé de densité",
      surfacePlot: "Surface 3D",
      rotateHint: "Faites glisser pour tourner (ou flèches du clavier)",
      implicitPlot: "Tracé implicite",
      undefined: "indéfini",
      plotUnavailable: "Tracé indisponible.",
      helpHTML: `
        <h2>Syntaxe</h2>
        <ul>
          <li>Puissance <code>x^2</code>, multiplication implicite <code>2x sin x</code>, racine <code>sqrt(2)</code> ou <code>√2</code>.</li>
          <li>Constantes : <code>pi</code>, <code>e</code>, <code>i</code>, <code>oo</code> (infini). Fonctions : <code>ln</code>, <code>log_2</code>, <code>|x|</code>, <code>n!</code>, <code>arctan</code>…</li>
          <li>Matrices : <code>[[1,2],[3,4]]</code> ou <code>{{1,2},{3,4}}</code>. Vecteurs : <code>(1,2,3)</code>, produits <code>·</code> et <code>×</code>.</li>
          <li>Listes de nombres : <code>moyenne de 2, 4, 4, 5</code>. Lois : <code>X ~ B(10, 0.5)</code>, <code>N(μ, σ)</code>, <code>Poisson(λ)</code>, <code>Exp(λ)</code>, <code>U(a, b)</code>, <code>G(p)</code>.</li>
          <li>Commandes : dérivée, intégrale, limite, somme, série / DL, résoudre, factoriser, développer, simplifier, tracer, tangente, asymptotes, domaine, réciproque, forme canonique, division, transformée de Laplace ou de Fourier, déterminant, valeurs propres, LU, QR, SVD, Jordan…</li>
          <li>Équations différentielles : <code>y'' + y = 0, y(0) = 1, y'(0) = 0</code> ; systèmes <code>x' = y, y' = -x</code> ; ajoutez « numérique » pour une solution approchée.</li>
          <li>Plusieurs variables : gradient, hessienne, jacobienne, divergence, rotationnel, laplacien, points critiques, intégrales doubles et triples, limites en <code>(x,y) -> (0,0)</code>, tracés « en 3D ».</li>
          <li>Logique : <code>et</code>, <code>ou</code>, <code>non</code>, <code>=></code>, <code><=></code>, <code>xor</code> (ou <code>∧ ∨ ¬ ⇒ ⇔</code>). Ensembles : <code>{1,2}</code>, <code>[0, 1[</code>, <code>∪ ∩ \ ⊂ ∈</code>.</li>
          <li>Aussi : séries de Fourier, régression, dés, bases (<code>255 en base 16</code>), décimales périodiques (<code>0.(3)</code>), aires et volumes, dates.</li>
          <li>Solutions détaillées : bouton <strong>Étapes</strong> sur les résultats, ou ajoutez « étape par étape », « pas à pas » ou « étapes : » à la requête.</li>
          <li>Les requêtes peuvent être écrites en français ou en anglais, quelle que soit la langue de l'interface.</li>
        </ul>`,
    },
    en: {
      title: "Symbolic — computation engine",
      home: "Symbolic, home",
      tagline: "Symbolic math, plots, units",
      query: "Query",
      placeholder: "E.g. integrate x^2 from 0 to 1, solve x^2 = 2, 10 km to miles…",
      compute: "Compute",
      press: "Press",
      toType: "to type",
      langs: "English or French",
      help: "help",
      examples: "Examples",
      footer: "Symbolic · computer algebra engine built on SymPy",
      switchTo: "FR",
      switchTitle: "Passer en français",
      recent: "Recent:",
      steps: "Steps",
      stepsTitle: "Step-by-step solution",
      nextStep: "Next step",
      showAll: "Show all",
      plain: "Plain text",
      hide: "Hide",
      copy: "Copy",
      copied: "Copied ✓",
      failed: "Failed",
      captionSep: ": ",
      noSteps: "No step-by-step solution is available for this query.",
      unreachable: "The computation service is not responding. Try again in a moment.",
      timedOut: "Computations abandoned for lack of time: ",
      elapsed: (s) => `Computed in ${s.toFixed(2)} s`,
      plot: "Plot",
      plotOf: "Plot of ",
      partialSums: "Partial sums",
      densityPlot: "Density plot",
      surfacePlot: "3D surface",
      rotateHint: "Drag to rotate (or use the arrow keys)",
      implicitPlot: "Implicit plot",
      undefined: "undefined",
      plotUnavailable: "Plot unavailable.",
      helpHTML: `
        <h2>Syntax</h2>
        <ul>
          <li>Powers <code>x^2</code>, implicit multiplication <code>2x sin x</code>, roots <code>sqrt(2)</code> or <code>√2</code>.</li>
          <li>Constants: <code>pi</code>, <code>e</code>, <code>i</code>, <code>oo</code> (infinity). Functions: <code>ln</code>, <code>log_2</code>, <code>|x|</code>, <code>n!</code>, <code>arctan</code>…</li>
          <li>Matrices: <code>[[1,2],[3,4]]</code> or <code>{{1,2},{3,4}}</code>. Vectors: <code>(1,2,3)</code>, products <code>·</code> and <code>×</code>.</li>
          <li>Lists of numbers: <code>mean of 2, 4, 4, 5</code>. Distributions: <code>X ~ B(10, 0.5)</code>, <code>N(μ, σ)</code>, <code>Poisson(λ)</code>, <code>Exp(λ)</code>, <code>U(a, b)</code>, <code>G(p)</code>.</li>
          <li>Commands: derivative, integrate, limit, sum, series, solve, factor, expand, simplify, plot, tangent, asymptotes, domain, inverse function, complete the square, divide, Laplace or Fourier transform, determinant, eigenvalues, LU, QR, SVD, Jordan…</li>
          <li>Differential equations: <code>y'' + y = 0, y(0) = 1, y'(0) = 0</code>; systems <code>x' = y, y' = -x</code>; add “numerically” for an approximate solution.</li>
          <li>Several variables: gradient, Hessian, Jacobian, divergence, curl, Laplacian, critical points, double and triple integrals, limits as <code>(x,y) -> (0,0)</code>, plots “in 3D”.</li>
          <li>Logic: <code>and</code>, <code>or</code>, <code>not</code>, <code>=></code>, <code><=></code>, <code>xor</code> (or <code>∧ ∨ ¬ ⇒ ⇔</code>). Sets: <code>{1,2}</code>, <code>[0, 1)</code>, <code>∪ ∩ \ ⊂ ∈</code>.</li>
          <li>Also: Fourier series, regression, dice, bases (<code>255 to base 16</code>), repeating decimals (<code>0.(3)</code>), areas and volumes, dates.</li>
          <li>Detailed solutions: the <strong>Steps</strong> button on results, or add “step by step” or “show steps” to the query.</li>
          <li>Queries can be written in English or French, whatever the interface language.</li>
        </ul>`,
    },
  };

  const EXAMPLES = {
    fr: [
      ["Calcul", ["dérivée de x^2 sin x", "intégrale de 0 à pi de sin(x)^2 dx", "limite de (1+1/n)^n quand n tend vers oo",
        "développement limité de tan x à l'ordre 7", "somme de 1/n^2 pour n de 1 à oo"]],
      ["Algèbre", ["résoudre x^3 - 6x^2 + 11x - 6 = 0", "x + 2y = 5, 3x - y = 1", "factoriser x^4 - 1",
        "x^2 - 3x < 4", "éléments simples (x+1)/(x^3-x)"]],
      ["Fonctions et tracés", ["x^3 - 3x", "tracer sin(x), cos(x) de -pi à pi", "x^2 + y^2 = 4",
        "tangente à ln(x) en x = 1", "asymptotes de (x^2+1)/(x-1)", "courbe polaire r = 1 + cos(theta)",
        "courbe paramétrée (cos t, sin 2t)"]],
      ["Matrices et vecteurs", ["[[2,1],[1,3]]", "valeurs propres {{4,1},{2,3}}", "inverse [[1,2,3],[0,1,4],[5,6,0]]",
        "SVD de [[3,0],[4,5]]", "produit vectoriel de (1,2,3) et (4,5,6)"]],
      ["Probabilités et statistiques", ["P(X = 3) pour X ~ B(10, 0.5)", "loi normale P(X < 1.96)",
        "statistiques de 2, 4, 4, 4, 5, 5, 7, 9", "3 parmi 10"]],
      ["Nombres", ["2^64 + 1", "97 est-il premier", "22/7", "pi avec 100 décimales", "e^(i pi/3)", "1984"]],
      ["Unités et constantes", ["100 km/h en m/s", "72 °F en C", "vitesse de la lumière", "1 année-lumière en km"]],
      ["Équations différentielles", ["y'' + y = 0", "y' = y, y(0) = 1", "y'' + 2y' + y = sin x",
        "transformée de Laplace de t^2 e^t"]],
      ["Pas à pas", ["dérivée de ln(x^2 + 1) étape par étape", "étapes : intégrale de x^2 e^x dx",
        "résoudre x^4 - 5x^2 + 4 = 0 pas à pas", "étapes : x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2",
        "limite de (x^2 - 1)/(x - 1) quand x tend vers 1 étapes"]],
      ["Plusieurs variables", ["gradient de x^2 y au point (1, 2)", "points critiques de x^3 - 3x + y^2",
        "tracer sin(x) cos(y) en 3D", "intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2",
        "limite de x y/(x^2+y^2) quand (x,y) -> (0,0)", "dérivée implicite de x^2 + y^2 = 25"]],
      ["Séries de Fourier et numérique", ["série de Fourier de x sur [-pi, pi]", "x' = y, y' = -sin(x) - 0.5 y, x(0) = 2, y(0) = 0",
        "y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numérique de 0 à 10", "résoudre cos(x) = x sur [0, 2]"]],
      ["Logique et ensembles", ["table de vérité de p et (q ou non r)", "(p => q) <=> (non q => non p)",
        "]0, 1] ∪ [2, +inf[", "ensemble des parties de {a, b, c}"]],
      ["Données et hasard", ["régression linéaire de (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)",
        "somme de deux dés égale à 7", "au moins un six en 4 lancers"]],
      ["Au quotidien", ["combien de secondes dans une année", "5 pieds 10 pouces en cm", "aire d'un cercle de rayon 3 cm",
        "quel jour de la semaine était le 14 juillet 1789", "date dans 100 jours", "0.1666...", "convertir 255 en base 16",
        "énergie d'un photon de 500 nm"]],
    ],
    en: [
      ["Calculus", ["derivative of x^2 sin x", "integrate sin(x)^2 from 0 to pi", "limit of (1+1/n)^n as n -> oo",
        "taylor series of tan x to order 7", "sum of 1/n^2 for n from 1 to oo"]],
      ["Algebra", ["solve x^3 - 6x^2 + 11x - 6 = 0", "x + 2y = 5, 3x - y = 1", "factor x^4 - 1",
        "x^2 - 3x < 4", "partial fractions (x+1)/(x^3-x)"]],
      ["Functions and plots", ["x^3 - 3x", "plot sin(x), cos(x) from -pi to pi", "x^2 + y^2 = 4",
        "tangent line to ln(x) at x = 1", "asymptotes of (x^2+1)/(x-1)", "polar plot r = 1 + cos(theta)",
        "parametric plot (cos t, sin 2t)"]],
      ["Matrices and vectors", ["[[2,1],[1,3]]", "eigenvalues {{4,1},{2,3}}", "inverse [[1,2,3],[0,1,4],[5,6,0]]",
        "SVD of [[3,0],[4,5]]", "cross product of (1,2,3) and (4,5,6)"]],
      ["Probability and statistics", ["P(X = 3) for X ~ B(10, 0.5)", "P(X < 1.96) for X ~ N(0, 1)",
        "statistics of 2, 4, 4, 4, 5, 5, 7, 9", "10 choose 3"]],
      ["Numbers", ["2^64 + 1", "is 97 prime", "22/7", "pi to 100 digits", "e^(i pi/3)", "1984"]],
      ["Units and constants", ["100 km/h to m/s", "72 °F to C", "speed of light", "1 light year to km"]],
      ["Differential equations", ["y'' + y = 0", "y' = y, y(0) = 1", "y'' + 2y' + y = sin x",
        "laplace transform of t^2 e^t"]],
      ["Step by step", ["derivative of ln(x^2 + 1) step by step", "step by step integrate x^2 e^x",
        "solve x^4 - 5x^2 + 4 = 0 step by step", "show steps x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2",
        "limit of (x^2 - 1)/(x - 1) as x -> 1 step by step"]],
      ["Several variables", ["gradient of x^2 y at (1, 2)", "critical points of x^3 - 3x + y^2",
        "plot sin(x) cos(y) in 3D", "double integral of x y dx dy, x from 0 to 1, y from 0 to 2",
        "limit of x y/(x^2+y^2) as (x,y) -> (0,0)", "implicit derivative of x^2 + y^2 = 25"]],
      ["Fourier series and numerics", ["fourier series of x on [-pi, pi]", "x' = y, y' = -sin(x) - 0.5 y, x(0) = 2, y(0) = 0",
        "y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numerically from 0 to 10", "solve cos(x) = x on [0, 2]"]],
      ["Logic and sets", ["truth table of p and (q or not r)", "(p => q) <=> (not q => not p)",
        "(0, 1] ∪ [2, oo)", "power set of {a, b, c}"]],
      ["Data and chance", ["linear regression of (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)",
        "probability of rolling 7 with two dice", "at least one six in 4 rolls"]],
      ["Everyday", ["how many seconds in a year", "5 ft 10 in to cm", "area of a circle of radius 3 cm",
        "what day of the week was July 4, 1776", "100 days from now", "0.1666...", "convert 255 to base 16",
        "energy of a 500 nm photon"]],
    ],
  };

  function pick() {
    const fromUrl = new URLSearchParams(location.search).get("lang");
    if (LANGS.includes(fromUrl)) {
      try { localStorage.setItem(KEY, fromUrl); } catch { /* private mode */ }
      return fromUrl;
    }
    try {
      const stored = localStorage.getItem(KEY);
      if (LANGS.includes(stored)) return stored;
    } catch { /* private mode */ }
    const host = document.documentElement.dataset.hostLang;
    if (LANGS.includes(host)) return host;
    return (navigator.language || "fr").toLowerCase().startsWith("fr") ? "fr" : "en";
  }

  const listeners = [];
  const I18n = {
    lang: pick(),
    t(key) { return (STRINGS[I18n.lang] || STRINGS.fr)[key] ?? STRINGS.fr[key] ?? key; },
    examples() { return EXAMPLES[I18n.lang] || EXAMPLES.fr; },
    onChange(fn) { listeners.push(fn); },
    set(lang) {
      if (!LANGS.includes(lang) || lang === I18n.lang) return;
      I18n.lang = lang;
      try { localStorage.setItem(KEY, lang); } catch { /* private mode */ }
      I18n.apply();
      listeners.forEach((fn) => fn(lang));
    },
    /* Translate the static page (index.html and what a host page added). */
    apply(root = document) {
      const t = I18n.t, lang = I18n.lang;
      document.documentElement.lang = lang;
      root.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
      root.querySelectorAll("[data-i18n-html]").forEach((el) => { el.innerHTML = t(el.dataset.i18nHtml); });
      root.querySelectorAll("[data-i18n-placeholder]").forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
      root.querySelectorAll("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria)));
      root.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = t(el.dataset.i18nTitle); });
      root.querySelectorAll(`[data-${lang}]`).forEach((el) => { el.textContent = el.dataset[lang]; });
      root.querySelectorAll(`[data-href-${lang}]`).forEach((el) => { el.href = el.getAttribute(`data-href-${lang}`); });
    },
  };
  window.SymbolicI18n = I18n;
  document.documentElement.lang = I18n.lang;
})();
