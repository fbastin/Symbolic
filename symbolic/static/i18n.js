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
      regionPlot: "Région du plan",
      contourPlot: "Courbes de niveau",
      inRegion: "dans la région",
      outRegion: "hors de la région",
      slope: "pente",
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
      regionPlot: "Region of the plane",
      contourPlot: "Contour plot",
      inRegion: "inside the region",
      outRegion: "outside the region",
      slope: "slope",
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
        "développement limité de tan x à l'ordre 7", "somme de 1/n^2 pour n de 1 à oo", "f(x) = x^3 - 2x, f'(2)",
        "aire sous la courbe de x^2 entre 0 et 2"]],
      ["Algèbre", ["résoudre x^3 - 6x^2 + 11x - 6 = 0", "x + 2y = 5, 3x - y = 1", "factoriser x^4 - 1",
        "x^2 - 3x < 4", "éléments simples (x+1)/(x^3-x)", "simplifier (x^3 - 8)/(x - 2)", "linéariser cos(x)^3"]],
      ["Suites et polynômes", ["terme suivant de 1, 1, 2, 3, 5, 8", "polynôme de Tchebychev T5", "suite géométrique de premier terme 5 et de raison 1/2", "suite de Syracuse de 27",
        "u_n = 3n - 1, somme des 20 premiers termes", "polynôme de degré 2 passant par (0,1), (1,3), (2,7)",
        "reste de 2^100 par 7", "coefficient de x^3 dans (1 + x)^7"]],
      ["Étude de fonctions", ["tableau de variations de x^3 - 3x", "maximum de x e^(-x)",
        "maximiser x y sous la contrainte x + y = 10", "aire entre x^2 et x de 0 à 1", "la série (-1)^n/n converge-t-elle",
        "rayon de convergence de sum x^n/n", "méthode de Newton pour x^3 - 2 = 0",
        "théorème des valeurs intermédiaires x^3 + x - 1 sur [0, 1]"]],
      ["Exercices (lycée, L1)", ["Soit f(x) = x^3 - 3x + 1. Calculer f'(x).", "u_0 = 2, u_{n+1} = sqrt(u_n + 6), limite",
        "v_n = u_n - 4 avec u_{n+1} = 0.5 u_n + 2, montrer que v est géométrique", "ensemble des points M tels que |z - 1| = 2",
        "équation du plan passant par A(1, 0, 0) de vecteur normal n(1, 2, 3)", "P(A|B) avec P(A) = 0.3, P(B|A) = 0.9, P(B|non A) = 0.2",
        "P(M1) = 0.5, P(M2) = 0.3, P(M3) = 0.2, P(D|M1) = 0.01, P(D|M2) = 0.02, P(D|M3) = 0.03, P(M2|D)",
        "arbre pour 3 épreuves de Bernoulli de paramètre 0,3",
        "Montrer par récurrence que pour tout n ≥ 1, 1 + 2 + ... + n = n(n+1)/2",
        "montrer par récurrence que 7^n - 1 est divisible par 6", "montrer par récurrence que pour tout n ≥ 4, 2^n ≥ n^2",
        "montrer que sin(x)^2/(1 - cos(x)) = 1 + cos(x)", "résoudre le triangle a = 7, b = 10, A = 30°", "foyers de l'ellipse x^2/25 + y^2/9 = 1",
        "nombre de mains de 5 cartes avec exactement 2 as", "taux d'évolution moyen annuel pour une hausse de 50 % en 5 ans",
        "changement de variable u = sqrt(x) dans l'intégrale de 1/(1 + sqrt(x))", "factoriser x^4 + 1 dans R"]],
      ["Fonctions et tracés", ["tracer x^2 + y^2 < 4 et y > 0", "courbes de niveau de x^2 - y^2", "x^3 - 3x", "tracer sin(x), cos(x) de -pi à pi", "x^2 + y^2 = 4",
        "tangente à ln(x) en x = 1", "asymptotes de (x^2+1)/(x-1)", "courbe polaire r = 1 + cos(theta)",
        "courbe paramétrée (cos t, sin 2t)"]],
      ["Matrices et vecteurs", ["[[2,1],[1,3]]", "valeurs propres {{4,1},{2,3}}", "inverse [[1,2,3],[0,1,4],[5,6,0]]",
        "SVD de [[3,0],[4,5]]", "produit vectoriel de (1,2,3) et (4,5,6)", "résoudre [[1,2],[3,4]] X = [5,6]",
        "les vecteurs (1,2,3), (4,5,6), (7,8,9) sont-ils libres", "base du noyau de [[1,1,1],[1,2,3]]"]],
      ["Algèbre bilinéaire", ["signature de la forme quadratique x^2 + 2xy + 3y^2", "réduction de Gauss de x^2 + 4xy + y^2",
        "diagonaliser en base orthonormée [[2,1],[1,2]]", "projection orthogonale de (1,2,3) sur le plan x + y + z = 0",
        "produit scalaire de x et x^2 sur [0,1]", "Gram-Schmidt de 1, x, x^2 sur [-1, 1]"]],
      ["Géométrie analytique", ["intersection des plans x + y = 1 et y + z = 2", "sphère de centre (1,2,3) et de rayon 2", "distance entre (1,2) et (4,6)", "droite passant par (1,2) et (3,4)",
        "aire du triangle (0,0), (4,0), (0,3)", "cercle passant par (0,0), (1,0), (0,1)", "intersection de y = x^2 et y = x + 2",
        "aire d'un triangle de côtés 3, 4 et 5", "plan passant par (1,0,0), (0,1,0) et (0,0,1)",
        "sommet de la parabole y = x^2 - 4x + 3", "centre et rayon du cercle x^2 + y^2 - 4x + 6y = 3"]],
      ["Probabilités et statistiques", ["quantile 0,975 de la loi de Student à 10 degrés de liberté", "P(X = 3) pour X ~ B(10, 0.5)", "loi normale P(X < 1.96)",
        "statistiques de 2, 4, 4, 4, 5, 5, 7, 9", "3 parmi 10", "quartiles de 1, 2, 3, 4, 5, 6, 7, 8, 100",
        "intervalle de confiance à 95 % moyenne 10 écart type 2 n = 25", "P(A|B) avec P(A et B) = 0.2 et P(B) = 0.5",
        "paradoxe des anniversaires 23 personnes"]],
      ["Nombres", ["0b1011 xor 0b0110", "complément à deux de -5 sur 8 bits", "2^64 + 1", "97 est-il premier", "22/7", "pi avec 100 décimales", "e^(i pi/3)", "1984",
        "racines cinquièmes de 1", "MMXXVI", "15e nombre de Fibonacci", "triangle de Pascal jusqu'à la ligne 6", "nombre d'or",
        "indicatrice d'Euler de 100", "coefficients de Bézout de 240 et 46"]],
      ["Unités et constantes", ["100 km/h en m/s", "72 °F en C", "vitesse de la lumière", "1 année-lumière en km"]],
      ["Équations différentielles", ["y'' + y = 0", "y' = y, y(0) = 1", "y'' + 2y' + y = sin x",
        "y' = (x + y)^2", "2xy + (x^2 + 3y^2) y' = 0", "y y'' = y'^2", "transformée de Laplace de t^2 e^t"]],
      ["Pas à pas", ["dérivée de ln(x^2 + 1) étape par étape", "étapes : intégrale de x^2 e^x dx",
        "résoudre x^4 - 5x^2 + 4 = 0 pas à pas", "étapes : x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2",
        "limite de (x^2 - 1)/(x - 1) quand x tend vers 1 étapes", "y' + y = x étape par étape", "(x-1)/(x+2) >= 0 pas à pas",
        "somme de 1/(n(n+1)) pour n de 1 à oo étapes", "résoudre e^(2x) - 3e^x + 2 = 0 pas à pas"]],
      ["Plusieurs variables", ["intégrale curviligne de y dx + x dy sur le segment de (0,0) à (1,2)", "gradient de x^2 y au point (1, 2)", "points critiques de x^3 - 3x + y^2",
        "tracer sin(x) cos(y) en 3D", "intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2",
        "limite de x y/(x^2+y^2) quand (x,y) -> (0,0)", "dérivée implicite de x^2 + y^2 = 25",
        "champ de vecteurs (y, -x)", "champ de pentes y' = x - y", "surface paramétrée (cos u sin v, sin u sin v, cos v)",
        "intégrale double de x^2 + y^2 sur le disque unité"]],
      ["Analyse complexe", ["résidus de 1/(z^2+1)", "série de Laurent de 1/((z-1)(z-2)) sur 1 < |z| < 2",
        "intégrale de 1/(z^2+1) sur le cercle |z| = 2", "nature de la singularité de sin(z)/z en 0", "f(z) = z^2 est-elle holomorphe",
        "conjuguée harmonique de u = x^2 - y^2"]],
      ["Séries de Fourier et numérique", ["série de Fourier de x sur [-pi, pi]", "série de Fourier du signal carré",
        "égalité de Parseval pour f(x) = x sur [-pi, pi]", "série de Fourier en cosinus de x sur [0, pi]", "x' = y, y' = -sin(x) - 0.5 y, x(0) = 2, y(0) = 0",
        "y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numérique de 0 à 10", "résoudre cos(x) = x sur [0, 2]"]],
      ["Logique et ensembles", ["table de vérité de p et (q ou non r)", "(p => q) <=> (non q => non p)",
        "]0, 1] ∪ [2, +inf[", "ensemble des parties de {a, b, c}"]],
      ["Données et hasard", ["régression linéaire de (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)",
        "somme de deux dés égale à 7", "au moins un six en 4 lancers"]],
      ["Au quotidien", ["combien de secondes dans une année", "5 pieds 10 pouces en cm", "aire d'un cercle de rayon 3 cm",
        "quel jour de la semaine était le 14 juillet 1789", "date dans 100 jours", "0.1666...", "convertir 255 en base 16",
        "énergie d'un photon de 500 nm", "pourboire de 15 % sur 80 €", "arrondir 3.14159 à 2 décimales",
        "convertir 45 degrés en radians", "TVA de 20 % sur 150 €", "3h20 + 2h55", "IMC pour 70 kg et 1,75 m",
        "quelle heure sera-t-il 3 h 20 après 22 h 50", "3 kg coûtent 7,5 €, combien coûtent 5 kg ?"]],
      ["Finance et chimie", ["intérêts composés 1000 € à 5 % pendant 10 ans", "mensualité d'un prêt de 200000 € à 3 % sur 20 ans",
        "valeur actuelle de 1000 € dans 5 ans à 4 %", "masse molaire de CuSO4·5H2O", "équilibrer C6H12O6 + O2 -> CO2 + H2O",
        "masse de 2 mol d'eau", "pH d'une solution d'acide chlorhydrique à 0,01 mol/L", "configuration électronique du fer",
        "réactif limitant de 2H2 + O2 -> 2H2O avec 3 mol de H2 et 1 mol de O2", "volume de solution mère à 0,1 mol/L pour préparer 100 mL à 0,01 mol/L",
        "équivalence du titrage de 10 mL d'acide à 0,1 mol/L par de la soude à 0,05 mol/L", "pH d'un tampon avec pKa = 4,8, [A-] = 0,1 et [AH] = 0,2"]],
      ["Physique", ["énergie cinétique de 2 kg à 3 m/s", "poids de 70 kg sur la Lune", "période d'un pendule de 1 m",
        "chute libre de 20 m", "loi d'Ohm U = 12 V et R = 4 ohms", "E = mc^2 pour 1 g", "temps pour parcourir 100 km à 80 km/h",
        "force gravitationnelle entre la Terre et la Lune", "résistances de 10 Ω et 20 Ω en parallèle",
        "chaleur pour chauffer 1 kg d'eau de 20 °C à 100 °C", "fraction de carbone 14 restante après 1000 ans",
        "longueur d'onde d'un son de 440 Hz dans l'air", "niveau sonore de deux sources de 60 dB", "vergence d'une lentille de focale 20 cm",
        "champ électrique d'une charge de 1 µC à 10 cm"]],
      ["Calendrier", ["vendredis 13 en 2026", "date de Pâques 2027", "2028 est-elle bissextile", "âge d'une personne née le 3 mars 1990",
        "numéro de semaine du 15 mars 2027", "durée entre 8h15 et 17h40"]],
      ["Arithmétique et dénombrement", ["inverse de 7 modulo 26 étape par étape", "équation de Pell x^2 - 2y^2 = 1",
        "racine primitive modulo 7", "écrire 65 comme somme de deux carrés", "nombre de partitions de 10",
        "permutation (1 2 3)(2 3)", "graphe complet à 5 sommets", "nombre de zéros à la fin de 100!"]],
      ["Analyse et méthodes numériques", ["résidu de 1/(z^2 + 1) en i", "transformée en Z de 2^n", "point fixe de cos(x)",
        "méthode d'Euler y' = y, y(0) = 1, h = 0.1 jusqu'à 1", "dichotomie x^3 - 2 sur [1, 2]", "plan tangent à z = x^2 + y^2 en (1, 1)",
        "intégrale de e^(-x^2 - y^2) sur R^2", "courbure de y = x^2 en 0"]],
      ["Statistiques et optimisation", ["test du khi-deux observés 10, 20, 30 attendus 20, 20, 20",
        "distribution stationnaire de [[0.9, 0.1], [0.5, 0.5]]", "probabilité d'un full au poker",
        "maximiser 3x + 2y sous x + y <= 4, x + 3y <= 6, x >= 0, y >= 0", "minimum de x^x pour x > 0",
        "forme quadratique x^2 + 2xy + 3y^2", "base de Gröbner de x^2 + y, x y - 1", "décomposer en éléments simples (x + 1)/(x^2 (x - 1))"]],
      ["Géographie (données d'Earth)", ["capitale de l'Australie", "population du Nigeria en 2050", "distance entre Paris et Tokyo",
        "plus grandes villes du Brésil", "espérance de vie au Japon", "PIB par habitant de l'Allemagne", "pays les plus peuplés",
        "où se trouve Tombouctou", "Canada", "pays les plus peuplés d'Afrique",
        "comparer la population de la France et de l'Allemagne", "superficie du Canada",
        "densité de population du Japon en 2050", "pays les plus densément peuplés", "les plus grands pays d'Afrique"]],
    ],
    en: [
      ["Calculus", ["derivative of x^2 sin x", "integrate sin(x)^2 from 0 to pi", "limit of (1+1/n)^n as n -> oo",
        "taylor series of tan x to order 7", "sum of 1/n^2 for n from 1 to oo", "f(x) = x^3 - 2x, f'(2)",
        "area under x^2 from 0 to 2"]],
      ["Algebra", ["solve x^3 - 6x^2 + 11x - 6 = 0", "x + 2y = 5, 3x - y = 1", "factor x^4 - 1",
        "x^2 - 3x < 4", "partial fractions (x+1)/(x^3-x)", "simplify (x^3 - 8)/(x - 2)", "linearize cos(x)^3"]],
      ["Sequences and polynomials", ["next term 1, 1, 2, 3, 5, 8", "chebyshev polynomial T5", "geometric sequence with first term 5 and ratio 1/2", "collatz sequence of 27",
        "sum of the first 20 terms of 3n - 1", "polynomial through (0,1), (1,3), (2,7)",
        "remainder of 2^100 divided by 7", "coefficient of x^3 in (1 + x)^7"]],
      ["Studying functions", ["table of variations of x^3 - 3x", "maximum of x e^(-x)",
        "maximize x y subject to x + y = 10", "area between x^2 and x from 0 to 1", "does the series (-1)^n/n converge",
        "radius of convergence of sum x^n/n", "newton's method for x^3 - 2 = 0",
        "intermediate value theorem x^3 + x - 1 on [0, 1]"]],
      ["Homework (high school, first year)", ["find the derivative of f(x) = (2x + 1)/(x - 3)", "u_0 = 2, u_{n+1} = sqrt(u_n + 6), limit",
        "v_n = u_n - 4 where u_{n+1} = 0.5 u_n + 2, show that v is geometric", "locus of points z such that |z - 1| = |z + i|",
        "equation of the plane through (1, 0, 0) with normal vector (1, 2, 3)", "P(A|B) with P(A) = 0.3, P(B|A) = 0.9, P(B|not A) = 0.2",
        "P(M1) = 0.5, P(M2) = 0.3, P(M3) = 0.2, P(D|M1) = 0.01, P(D|M2) = 0.02, P(D|M3) = 0.03, P(M2|D)",
        "tree diagram for 3 coin tosses",
        "prove by induction that 1^2 + 2^2 + ... + n^2 = n(n+1)(2n+1)/6", "prove by induction that 3 divides n^3 - n",
        "verify the identity tan(x) + cot(x) = sec(x)csc(x)", "solve the triangle a = 7, b = 10, A = 30°", "convert r = 2 sin(theta) to rectangular form",
        "one sample t test with mean 52, hypothesized mean 50, s = 5, n = 25", "Euler's method for dy/dx = x + y, y(0) = 1, h = 0.1, 3 steps",
        "number of 5-card hands with exactly 2 aces", "average annual growth rate for a 50 % increase over 5 years",
        "substitution u = sqrt(x) in the integral of 1/(1 + sqrt(x))", "factor x^4 + 1 over the reals"]],
      ["Functions and plots", ["plot x^2 + y^2 < 4 and y > 0", "contour plot of x^2 - y^2", "x^3 - 3x", "plot sin(x), cos(x) from -pi to pi", "x^2 + y^2 = 4",
        "tangent line to ln(x) at x = 1", "asymptotes of (x^2+1)/(x-1)", "polar plot r = 1 + cos(theta)",
        "parametric plot (cos t, sin 2t)"]],
      ["Matrices and vectors", ["[[2,1],[1,3]]", "eigenvalues {{4,1},{2,3}}", "inverse [[1,2,3],[0,1,4],[5,6,0]]",
        "SVD of [[3,0],[4,5]]", "cross product of (1,2,3) and (4,5,6)", "solve [[1,2],[3,4]] X = [5,6]",
        "are (1,2,3), (4,5,6), (7,8,9) linearly independent", "null space basis of [[1,1,1],[1,2,3]]"]],
      ["Bilinear algebra", ["signature of the quadratic form x^2 + 2xy + 3y^2", "is the quadratic form x^2 - 2xy + 2y^2 positive definite",
        "orthogonally diagonalize [[2,1],[1,2]]", "orthogonal complement of span{(1,1,0)}", "inner product of x and x^2 on [0,1]",
        "Gram-Schmidt on 1, x, x^2 on [-1, 1]"]],
      ["Analytic geometry", ["intersection of the planes x + y = 1 and y + z = 2", "sphere with center (1,2,3) and radius 2", "distance from (1,2) to (4,6)", "line through (1,2) and (3,4)",
        "area of the triangle (0,0), (4,0), (0,3)", "circle through (0,0), (1,0), (0,1)", "intersection of y = x^2 and y = x + 2",
        "area of a triangle with sides 3, 4, 5", "plane through (1,0,0), (0,1,0) and (0,0,1)", "vertex of y = x^2 - 4x + 3",
        "center and radius of x^2 + y^2 - 4x + 6y = 3"]],
      ["Probability and statistics", ["0.975 quantile of the t distribution with 10 degrees of freedom", "P(X = 3) for X ~ B(10, 0.5)", "P(X < 1.96) for X ~ N(0, 1)",
        "statistics of 2, 4, 4, 4, 5, 5, 7, 9", "10 choose 3", "quartiles of 1, 2, 3, 4, 5, 6, 7, 8, 100",
        "95% confidence interval mean 10 sd 2 n = 25", "P(A|B) with P(A and B) = 0.2 and P(B) = 0.5",
        "birthday problem 23 people"]],
      ["Numbers", ["0b1011 xor 0b0110", "two's complement of -5 in 8 bits", "2^64 + 1", "is 97 prime", "22/7", "pi to 100 digits", "e^(i pi/3)", "1984",
        "fifth roots of 1", "MMXXVI", "15th fibonacci number", "pascal's triangle 6", "golden ratio",
        "euler totient of 100", "bezout coefficients for 240 and 46"]],
      ["Units and constants", ["100 km/h to m/s", "72 °F to C", "speed of light", "1 light year to km"]],
      ["Differential equations", ["y'' + y = 0", "y' = y, y(0) = 1", "y'' + 2y' + y = sin x",
        "y' = (x + y)^2", "2xy + (x^2 + 3y^2) y' = 0", "y y'' = y'^2", "laplace transform of t^2 e^t"]],
      ["Step by step", ["derivative of ln(x^2 + 1) step by step", "step by step integrate x^2 e^x",
        "solve x^4 - 5x^2 + 4 = 0 step by step", "show steps x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2",
        "limit of (x^2 - 1)/(x - 1) as x -> 1 step by step", "y' + y = x step by step", "(x-1)/(x+2) >= 0 step by step",
        "sum of 1/(n(n+1)) from n = 1 to oo step by step", "solve e^(2x) - 3e^x + 2 = 0 step by step"]],
      ["Several variables", ["line integral of y dx + x dy along the segment from (0,0) to (1,2)", "gradient of x^2 y at (1, 2)", "critical points of x^3 - 3x + y^2",
        "plot sin(x) cos(y) in 3D", "double integral of x y dx dy, x from 0 to 1, y from 0 to 2",
        "limit of x y/(x^2+y^2) as (x,y) -> (0,0)", "implicit derivative of x^2 + y^2 = 25",
        "vector field (y, -x)", "slope field y' = x - y", "parametric surface (cos u sin v, sin u sin v, cos v)",
        "double integral of x^2 + y^2 over the unit disk"]],
      ["Complex analysis", ["residues of 1/(z^2+1)", "Laurent series of 1/((z-1)(z-2)) on 1 < |z| < 2",
        "contour integral of 1/z around the unit circle", "type of singularity of sin(z)/z at 0", "is f(z) = conj(z) analytic",
        "harmonic conjugate of u = e^x cos y"]],
      ["Fourier series and numerics", ["fourier series of x on [-pi, pi]", "Fourier series of a square wave",
        "Parseval's identity for f(x) = x on [-pi, pi]", "Fourier sine series of 1 on [0, pi]", "x' = y, y' = -sin(x) - 0.5 y, x(0) = 2, y(0) = 0",
        "y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numerically from 0 to 10", "solve cos(x) = x on [0, 2]"]],
      ["Logic and sets", ["truth table of p and (q or not r)", "(p => q) <=> (not q => not p)",
        "(0, 1] ∪ [2, oo)", "power set of {a, b, c}"]],
      ["Data and chance", ["linear regression of (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)",
        "probability of rolling 7 with two dice", "at least one six in 4 rolls"]],
      ["Everyday", ["how many seconds in a year", "5 ft 10 in to cm", "area of a circle of radius 3 cm",
        "what day of the week was July 4, 1776", "100 days from now", "0.1666...", "convert 255 to base 16",
        "energy of a 500 nm photon", "15% tip on 80", "round 3.14159 to 2 decimals", "convert 45 degrees to radians",
        "20% VAT on 150", "3h20 + 2h55", "BMI for 70 kg and 1.75 m", "what time will it be 3 hours 20 minutes after 10:50 pm",
        "price after a 20% discount on $45"]],
      ["Finance and chemistry", ["compound interest 1000 at 5% for 10 years", "monthly payment on a 200000 loan at 3% for 20 years",
        "present value of 1000 in 5 years at 4%", "molar mass of CuSO4·5H2O", "balance C6H12O6 + O2 -> CO2 + H2O",
        "mass of 2 mol of water", "pH of 0.01 M HCl", "electron configuration of iron",
        "limiting reagent of N2 + 3H2 -> 2NH3 with 14 g N2 and 4 g H2", "dilute a 0.1 mol/L solution 10 times",
        "titration equivalence: 10 mL of 0.1 M HCl with 0.05 M NaOH", "pH of a buffer with pKa 4.8, [A-] = 0.1 and [HA] = 0.2"]],
      ["Physics", ["kinetic energy of a 2 kg mass at 3 m/s", "weight of 70 kg on the moon", "period of a pendulum of 1 m",
        "free fall from 20 m", "ohm's law U = 12 V and R = 4 ohms", "E = mc^2 for 1 g", "time to travel 100 km at 80 km/h",
        "gravitational force between the Earth and the Moon", "resistors 10 ohms and 20 ohms in parallel",
        "heat needed to warm 1 kg of water from 20 °C to 100 °C", "what fraction of carbon 14 remains after 1000 years",
        "wavelength of a 440 Hz sound in air", "sound level of two 60 dB sources", "speed of light in glass",
        "momentum of a 2 kg mass at 3 m/s"]],
      ["Calendar", ["friday the 13ths in 2026", "easter 2027", "is 2028 a leap year", "how old is someone born on March 3, 1990",
        "week number of March 15, 2027", "time between 8:15 and 17:40"]],
      ["Number theory and counting", ["inverse of 7 mod 26 step by step", "pell equation x^2 - 2y^2 = 1",
        "primitive root mod 7", "65 as a sum of two squares", "partitions of 10",
        "permutation (1 2 3)(2 3)", "complete graph on 5 vertices", "trailing zeros of 100!"]],
      ["Analysis and numerical methods", ["residue of 1/(z^2 + 1) at i", "z-transform of 2^n", "fixed point of cos(x)",
        "euler method y' = y, y(0) = 1, h = 0.1 to 1", "bisection x^3 - 2 on [1, 2]", "tangent plane to z = x^2 + y^2 at (1, 1)",
        "integral of e^(-x^2 - y^2) over R^2", "curvature of y = x^2 at 0"]],
      ["Statistics and optimization", ["chi-square test observed 10, 20, 30 expected 20, 20, 20",
        "stationary distribution of [[0.9, 0.1], [0.5, 0.5]]", "probability of a full house in poker",
        "maximize 3x + 2y subject to x + y <= 4, x + 3y <= 6, x >= 0, y >= 0", "minimum of x^x for x > 0",
        "quadratic form x^2 + 2xy + 3y^2", "groebner basis of x^2 + y, x y - 1", "partial fractions of (x + 1)/(x^2 (x - 1))"]],
      ["Geography (Earth data)", ["capital of Australia", "population of Nigeria in 2050", "distance from Paris to Tokyo",
        "largest cities in Brazil", "life expectancy in Japan", "GDP per capita of Germany", "most populous countries",
        "where is Timbuktu", "Canada", "most populous countries in Africa",
        "compare the population of France and Germany", "area of Canada",
        "population density of Japan in 2050", "most densely populated countries", "largest countries in Africa"]],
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
