"""Statistics: summaries of data, quartiles, regression, confidence intervals, tests."""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_top
from .common import (colon, _count, _decimal, eq_item, _exact, item, _lead_cmd, _named, note, _num_after, _number_list,
                     tex, txt)
from .generic import _median, _mode_values, _stat, _stats, _stats_items
from .probability import _dist_kind, _dist_params, _DIST_WORDS, handle_probability, _NUM


# ================================================================== statistics

_STATS = {
    "mean": r"mean|average|moyenne(?:\s+arithm[eé]tique)?",
    "median": r"median|m[eé]diane",
    "variance": r"variance",
    "std": r"standard\s+deviation|std(?:\s*dev)?|[eé]cart[- ]type",
    "mode": r"mode",
    "range": r"[eé]tendue|range",
    "summary": r"statisti(?:cs|ques)(?:\s+descriptives)?|stats|r[eé]sum[eé]\s+statistique|summary(?:\s+statistics)?|"
               r"descriptive\s+statistics",
}


# « variance de la population … », « écart-type de l'échantillon … », "sample variance of …", "population standard deviation of …"
_STAT_WHICH_FR = re.compile(r"^(?:la\s+|l'|le\s+)?(variance|[eé]cart[- ]type)\s+(?:(?:de\s+la\s+|d'une\s+)?(population)|"
                            r"(?:de\s+l'|d'un\s+|d')?([eé]chantillon)|(empirique)|(corrig[eé]e?|sans\s+biais|non\s+biais[eé]e?|d'estimation))"
                            r"\s*(?:de\s+(?:la\s+s[eé]rie\s+)?|des\s+(?:valeurs\s+|donn[eé]es\s+)?|d'|:)?\s*(.+)$", re.I)
_STAT_WHICH_EN = re.compile(r"^(?:the\s+)?(population|sample|unbiased|corrected)\s+(variance|standard\s+deviation|std(?:\s*dev)?|sd)"
                            r"\s*(?:of\s+(?:the\s+(?:data|values|numbers)\s+)?|for\s+|:)?\s*(.+)$", re.I)


def _stat_which(q):
    """(rewritten query, 'p' or 's') for a variance / standard deviation that says which one, else (q, None)."""
    m = _STAT_WHICH_FR.match(q)
    if m:
        which = "p" if (m.group(2) or m.group(4)) else "s"
        return f"{m.group(1)} {m.group(6)}", which
    m = _STAT_WHICH_EN.match(q)
    if m:
        which = "p" if m.group(1).lower() == "population" else "s"
        word = "variance" if m.group(2).lower() == "variance" else "standard deviation"
        return f"{word} {m.group(3)}", which
    return q, None


def handle_statistics(q, res):
    q, which = _stat_which(q)
    for key, pat in _STATS.items():
        m = _lead_cmd(q, pat)
        if not m:
            continue
        if re.search(r"distribution|\bloi\b|\bN\s*\(|\bP\s*\(", m.group(1), re.I):   # « the mean of a normal distribution N(50, 16), find P(…) »
            return False
        nums = _number_list(m.group(1))
        if nums is None:
            return False
        st_ = _stats(nums)
        res.interpretation(r",\; ".join(tex(v) for v in nums), m.group(1))
        primary = {
            "mean": lambda: [_stat(st_, "mean", T("moyenne"))],
            "median": lambda: [_stat(st_, "median", T("médiane"))],
            "variance": lambda: [_stat(st_, "var_p", T("variance"))]
            + ([_stat(st_, "var_s", T("variance (échantillon)"))] if "var_s" in st_ else []),
            "std": lambda: [_stat(st_, "std_p", T("écart type"))]
            + ([_stat(st_, "std_s", T("écart type (échantillon)"))] if "var_s" in st_ else []),
            "range": lambda: [_stat(st_, "range", T("étendue"))],
            "mode": lambda: [item(latex=_mode_values(st_)[0], text=_mode_values(st_)[1])]
            if "mode" in st_ else note(T("Aucune valeur n'est plus fréquente que les autres.")),
        }.get(key)
        if which and key in ("variance", "std") and (which == "p" or "var_s" in st_):
            kind = ("var_" if key == "variance" else "std_") + which
            label = {"var_p": T("variance de la population"), "var_s": T("variance de l'échantillon"),
                     "std_p": T("écart type de la population"), "std_s": T("écart type de l'échantillon")}[kind]
            res.add(T("Résultat"), [_stat(st_, kind, label)], primary=True)
            other = {"var_p": "var_s", "var_s": "var_p", "std_p": "std_s", "std_s": "std_p"}[kind]
            if other in st_:
                res.add(T("Autre convention"), [_stat(st_, other, {"var_p": T("variance de la population"),
                                                                    "var_s": T("variance de l'échantillon"),
                                                                    "std_p": T("écart type de la population"),
                                                                    "std_s": T("écart type de l'échantillon")}[other])])
            res.add(T("Formule"), note(T("Population : on divise la somme des carrés des écarts à la moyenne par n ; échantillon "
                                         "(estimation sans biais) : par n − 1. Ici n = %(n)s.", n=st_["n"])))
            res.add(T("Statistiques"), _stats_items(st_))
            return True
        if primary:
            res.add(T("Résultat"), primary(), primary=True)
        res.add(T("Statistiques"), _stats_items(st_), primary=primary is None)
        return True
    return False


# ================================================================== regression

_REG_KIND = (r"lin[eé]aire|linear|quadratique|quadratic|exponentielle|exponential|"
             r"polynomiale?\s+de\s+degr[eé]\s+\d|polynomial\s+of\s+degree\s+\d|degree\s+\d|de\s+degr[eé]\s+\d")
_REGRESSION = (r"(?:(?:linear|quadratic|exponential|polynomial)\s+)?"
               r"(?:r[eé]gression|regression|ajustement(?:\s+(?:affine|lin[eé]aire))?|fit|least[- ]squares?(?:\s+(?:regression(?:\s+line)?|fit|line))?|moindres\s+carr[eé]s|"
               r"droite\s+des\s+moindres\s+carr[eé]s|droite\s+de\s+r[eé]gression|regression\s+line|trend\s*line|"
               r"courbe\s+de\s+tendance)")
_PAIR = re.compile(r"[({\[]\s*(" + r"-?\d+(?:[.,]\d+)?(?:/\d+)?" + r")\s*[,;]\s*(" + r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
                   + r")\s*[)}\]]")


def _regression_data(text):
    """'(1, 2), (2, 4)…' or 'x = [1, 2], y = [2, 4]' -> ([x…], [y…]) as exact numbers, or None."""
    m = re.search(r"\bx\s*[=:]\s*([\[{(][^\]})]*[\]})])\s*(?:,|;|\bet\b|\band\b)?\s*\by\s*[=:]\s*([\[{(][^\]})]*[\]})])", text)
    if m:
        xs, ys = _number_list(m.group(1)), _number_list(m.group(2))
        if xs is None or ys is None or len(xs) != len(ys):
            return None
    else:
        stripped = re.sub(r"^\s*[{\[]\s*|\s*[}\]]\s*$", "", text) if re.match(r"^\s*[{\[]\s*[({\[]", text) else text
        pairs = _PAIR.findall(stripped)
        if len(pairs) < 2 or _PAIR.sub("", stripped).strip(" ,;") != "":
            return None
        xs = [parse_math(a.replace(",", ".")) for a, _ in pairs]
        ys = [parse_math(b.replace(",", ".")) for _, b in pairs]
    exact = lambda v: sp.nsimplify(v, rational=True) if v.is_Float else v
    return [exact(v) for v in xs], [exact(v) for v in ys]


def handle_regression(q, res):
    m = _lead_cmd(q, _REGRESSION)
    if m:
        head, body = q[:m.start(1)], m.group(1)
    elif re.fullmatch(r"\s*x\s*[=:]\s*[\[{(][^\]})]*[\]})]\s*(?:,|;|\bet\b|\band\b)?\s*y\s*[=:]\s*[\[{(][^\]})]*[\]})]\s*", q) \
            and _regression_data(q):
        head, body = "", q           # « x = [1, 2, 3], y = [2, 4, 6] »: data alone, a linear fit
    else:
        return False
    mk = re.match(r"^\s*(?:" + _REG_KIND + r")\b", body, re.I)
    rest = body[mk.end():] if mk else body
    kind_text = (mk.group(0) if mk else re.match(r"^\s*(\w*)", head).group(1)).strip().lower()
    if kind_text.startswith(("r", "f", "a", "l", "m", "d", "c", "t")) and not kind_text.startswith(("lin", "quad")):
        kind_text = ""
    rest = re.sub(r"^\s*(?:(?:de|des|of|for|pour|sur|on|avec|with)\s+)?(?:(?:les|the)\s+)?(?:points?|donn[eé]es|data)?\s*:?\s*",
                  "", rest, flags=re.I)
    data = _regression_data(rest)
    if data is None:
        raise ParseError(T("Donnez des points, par ex. « régression linéaire de (1, 2), (2, 3), (3, 5) »."))
    xs, ys = data
    n = len(xs)
    degree = 1
    md = re.search(r"\d", kind_text)
    if md:
        degree = int(md.group(0))
    elif kind_text.startswith("quadrat"):
        degree = 2
    expo = kind_text.startswith("expo")
    if n < (2 if expo else degree + 1):
        raise ParseError(T("Pas assez de points pour cet ajustement."))
    if len(set(xs)) < (2 if expo else degree + 1):
        raise ParseError(T("Les abscisses doivent être distinctes."))
    x = Symbol("x")
    dec = bool(re.search(r"\d[.]\d", rest))
    show = (lambda v: f"{float(v):g}" if dec and not v.is_integer else txt(v))
    shown_tex = (lambda v: f"{float(v):g}" if dec and not v.is_integer else tex(v))
    res.interpretation(r"\left\{" + ", ".join(rf"({shown_tex(a)},\, {shown_tex(b)})" for a, b in zip(xs, ys))
                       + r"\right\}", ", ".join(f"({show(a)}, {show(b)})" for a, b in zip(xs, ys)))
    if expo:
        if any(v <= 0 for v in ys):
            raise ParseError(T("L'ajustement exponentiel demande des ordonnées strictement positives."))
        import numpy as np
        X = np.array([float(v) for v in xs])
        Y = np.log(np.array([float(v) for v in ys]))
        b, lna = np.polyfit(X, Y, 1)
        a = math.exp(lna)
        model = sp.Float(a, 10) * sp.exp(sp.Float(b, 10) * x)
        res.add(T("Modèle"), item(latex=rf"y \approx {a:.6g}\, e^{{{b:.6g}\, x}}", text=f"y ≈ {a:.6g}·e^({b:.6g}·x)",
                                  caption=T("ajustement de ln y")), primary=True)
        fitted = [a * math.exp(b * float(v)) for v in xs]
    else:
        A = sp.Matrix([[v ** k for k in range(degree, -1, -1)] for v in xs])
        coeffs = (A.T * A).LUsolve(A.T * sp.Matrix(ys))
        model = sp.expand(sum(c * x ** (degree - k) for k, c in enumerate(coeffs)))
        decimal = any(v.q > 1000 for v in coeffs if v.is_Rational)
        shown = model.evalf(6) if decimal else model
        res.add(T("Droite de régression") if degree == 1 else T("Modèle"),
                item(latex=f"y = {tex(shown)}", text=f"y = {txt(shown)}",
                     caption=T("moindres carrés") if degree > 1 else None), primary=True)
        if not decimal and any(not c.is_integer for c in coeffs):
            res.add(T("Forme décimale"), item(latex=rf"y \approx {tex(model.evalf(8))}", text=f"y ≈ {txt(model.evalf(8))}"))
        fitted = [model.subs(x, v) for v in xs]
    mean_y = sum(ys) / n
    ss_tot = sum((v - mean_y) ** 2 for v in ys)
    ss_res = sum((v - f) ** 2 for v, f in zip(ys, fitted))
    stats = []
    if ss_tot != 0:
        r2 = 1 - ss_res / ss_tot
        if degree == 1 and not expo:
            mean_x = sum(xs) / n
            sxy = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys))
            sxx = sum((a - mean_x) ** 2 for a in xs)
            r = sp.nsimplify(sxy / sp.sqrt(sxx * ss_tot))
            stats.append(eq_item("r", sp.Float(float(r), 8) if dec else r, caption=T("coefficient de corrélation")))
        stats.append(eq_item("R^2", sp.nsimplify(r2) if not (expo or dec) else sp.Float(float(r2), 8),
                             caption=T("coefficient de détermination"), label="R²"))
    stats.append(item(latex=rf"n = {n}", text=f"n = {n}", caption=T("nombre de points")))
    res.add(T("Qualité de l'ajustement"), stats)
    lo, hi = float(min(xs)), float(max(xs))
    pad = 0.08 * (hi - lo) or 1
    import numpy as np
    grid = np.linspace(lo - pad, hi + pad, 200)
    curve = plotting.evaluate(x, model, grid)
    values = [float(v) for v in ys] + [float(v) for v in curve if np.isfinite(v)]
    ylo, yhi = min(values), max(values)
    ypad = 0.08 * (yhi - ylo) or 1
    res.pod(T("Tracé"), lambda: plotting.line_plot(
        x, [(r"y" if expo else f"y = {tex(model.evalf(4) if degree > 1 else model)}", model)], (lo - pad, hi + pad),
        points=[(float(a), float(b), "") for a, b in zip(xs, ys)], yrange=(ylo - ypad, yhi + ypad)), budget=4)
    res.pod(T("Résidus"), lambda: [item(latex=rf"({shown_tex(a)},\, {shown_tex(b)})\colon\; {float(b) - float(f):.6g}",
                                        text=f"({show(a)}, {show(b)}){colon()}{float(b) - float(f):.6g}")
                                   for a, b, f in zip(xs, ys, fitted)][:12], budget=2)
    return True


# ================================================================== statistics: quartiles, coins, intervals, covariance

def _q_halves(vals):
    """Quartiles as medians of the lower and upper halves (the median itself excluded when n is odd)."""
    n = len(vals)
    lower, upper = vals[: n // 2], vals[(n + 1) // 2:]
    return _median(lower), _median(vals), _median(upper)


def _q_rank(vals):
    """French school convention: Q1 is the value of rank ⌈n/4⌉, Q3 the value of rank ⌈3n/4⌉."""
    n = len(vals)
    return vals[math.ceil(n / 4) - 1], _median(vals), vals[math.ceil(3 * n / 4) - 1]


def _q_linear(vals, p):
    """Linear interpolation between order statistics (spreadsheets, NumPy)."""
    n = len(vals)
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = min(lo + 1, n - 1)
    return vals[lo] + (h - lo) * (vals[hi] - vals[lo])


_ONE_QUARTILE = re.compile(r"^(?:le\s+|the\s+)?(premier|1er|first|1st|troisi[eè]me|3e|3[eè]me|third|3rd)\s+quartile\s+"
                           r"(?:de\s+(?:la\s+s[eé]rie\s+)?|des\s+|d'|of\s+(?:the\s+data\s+)?|for\s+|:)?\s*(.+)$", re.I)


def handle_quartiles(q, res):
    one = _ONE_QUARTILE.match(q)
    if one:
        q = "quartiles " + one.group(2)
        one = 1 if one.group(1).lower() in ("premier", "1er", "first", "1st") else 3
    m = _lead_cmd(q, r"quartiles?|[eé]cart\s+interquartile|interquartile\s+range|iqr|r[eé]sum[eé]\s+(?:en\s+)?cinq\s+nombres|"
                     r"five[- ]number\s+summary|bo[iî]te\s+[aà]\s+moustaches|box(?:\s+and\s+whisker)?\s*plot|"
                     r"(?P<pc>\d{1,2})(?:e|[eè]me|th|st|nd|rd)?\s+(?:centile|percentile)|d[eé]ciles?")
    if not m:
        return False
    nums = _number_list(m.groups()[-1])
    if not nums or len(nums) < 4:
        return False
    vals = sorted((sp.nsimplify(v, rational=True) if v.is_Float else v for v in nums), key=float)
    decimal = any(v.is_Float for v in nums)
    res.interpretation(r",\; ".join(tex(v) for v in nums), m.groups()[-1])

    def named(label, v):
        return _named(label, v, False, decimal)

    pc = m.groupdict().get("pc")
    if pc:
        p = int(pc)
        v = _q_linear(vals, sp.Rational(p, 100))
        res.add(T("Centile"), named(f"P{p}", v), primary=True)
        res.add(T("Méthode"), note(T("Interpolation linéaire entre les valeurs ordonnées.")))
        return True
    if re.match(r"(?:le\s+|les\s+|the\s+)?d[eé]ciles?", q, re.I):
        res.add(T("Déciles"), [named(f"D{k}", _q_linear(vals, sp.Rational(k, 10))) for k in range(1, 10)], primary=True)
        res.add(T("Méthode"), note(T("Interpolation linéaire entre les valeurs ordonnées.")))
        return True
    q1, med, q3 = _q_halves(vals)
    if one:
        res.add(T("Résultat"), named(f"Q{one}", q1 if one == 1 else q3), primary=True)
    res.add(T("Quartiles"), [named("Q1", q1), named(T("médiane"), med), named("Q3", q3)], primary=not one)
    res.add(T("Écart interquartile"), named("Q3 - Q1", q3 - q1))
    res.add(T("Résumé en cinq nombres"), [named("min", vals[0]), named("Q1", q1), named(T("médiane"), med), named("Q3", q3),
                                          named("max", vals[-1])])
    lo_fence, hi_fence = q1 - sp.Rational(3, 2) * (q3 - q1), q3 + sp.Rational(3, 2) * (q3 - q1)
    outliers = [v for v in vals if v < lo_fence or v > hi_fence]
    if outliers:
        res.add(T("Valeurs atypiques"), note(T("Hors de [Q1 - 1,5 IQR ; Q3 + 1,5 IQR] : %(v)s.",
                                               v=", ".join(_decimal(v)[1] if decimal else txt(v) for v in outliers))))
    r1, _, r3 = _q_rank(vals)
    l1, l3 = _q_linear(vals, sp.Rational(1, 4)), _q_linear(vals, sp.Rational(3, 4))
    res.add(T("Autres conventions"), [
        item(latex=rf"Q_1 = {_decimal(r1)[1] if decimal else tex(r1)},\ Q_3 = {_decimal(r3)[1] if decimal else tex(r3)}",
             text=f"Q1 = {txt(r1)}, Q3 = {txt(r3)}", caption=T("rang ⌈n/4⌉ et ⌈3n/4⌉ (lycée en France)")),
        item(latex=rf"Q_1 = {_decimal(l1)[1]},\ Q_3 = {_decimal(l3)[1]}", text=f"Q1 = {_decimal(l1)[1]}, Q3 = {_decimal(l3)[1]}",
             caption=T("interpolation linéaire (tableurs, NumPy)")),
        note(T("Les quartiles principaux sont les médianes des deux moitiés de la série."))])
    return True


_COIN_FACE = r"(?:piles?|faces?|heads?|tails?)"


def handle_coins(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:probabilit[eé]|probability|chances?)\s+(?:d['’]\s*obtenir|de\s+faire|d['’]\s*avoir|de|"
                 r"of\s+(?:getting\s+|flipping\s+)?|to\s+get\s+)?\s*(?P<c>exactement|au\s+moins|au\s+plus|plus\s+de|moins\s+de|"
                 r"exactly|at\s+least|at\s+most|more\s+than|fewer\s+than|less\s+than)?\s*(?P<k>\d+)\s+(?P<f>" + _COIN_FACE + r")\s+"
                 r"(?:sur|en|in|out\s+of|with|from|avec)\s+(?P<n>\d+)\s+(?:lancers?|lanc[eé]s|jets?|tirages?|flips?|tosses|throws|"
                 r"coin\s+(?:flips|tosses)|pi[eè]ces?|coins?)(?:\s+(?:d['’]\s*une\s+pi[eè]ce(?:\s+[eé]quilibr[eé]e)?|"
                 r"of\s+a\s+(?:fair\s+)?coin|de\s+pi[eè]ce))?$", q, re.I)
    if not m:
        return False
    k, n = int(m.group("k")), int(m.group("n"))
    if n > 10000 or k > n:
        raise ParseError(T("Valeurs incohérentes."))
    cond = (m.group("c") or "exactly").lower()
    kind = "ge" if cond in ("au moins", "at least") else "le" if cond in ("au plus", "at most") else \
        "gt" if cond in ("plus de", "more than") else "lt" if cond in ("moins de", "fewer than", "less than") else "eq"
    ks = {"eq": [k], "ge": range(k, n + 1), "le": range(0, k + 1), "gt": range(k + 1, n + 1), "lt": range(0, k)}[kind]
    ways = sum(sp.binomial(n, j) for j in ks)
    P = sp.Rational(ways, 2**n)
    face = m.group("f").lower()
    sym = {"eq": "=", "ge": r"\geq", "le": r"\leq", "gt": ">", "lt": "<"}[kind]
    res.interpretation(rf"X \sim \mathcal{{B}}({n},\ \tfrac{{1}}{{2}}),\quad P(X {sym} {k})",
                       f"X ~ B({n}, 1/2), P(X {sym.replace(chr(92) + 'geq', '≥').replace(chr(92) + 'leq', '≤')} {k})")
    res.add(T("Probabilité"), item(latex=rf"P(X {sym} {k}) = {tex(P)} \approx {float(P):.6g}",
                                   text=f"P = {P} ≈ {float(P):.6g}"), primary=True)
    res.add(T("Dénombrement"), item(latex=(rf"\frac{{\binom{{{n}}}{{{k}}}}}{{2^{{{n}}}}} = \frac{{{ways}}}{{{2**n}}}" if kind == "eq" else
                                           rf"\frac{{{ways}}}{{2^{{{n}}}}} = \frac{{{ways}}}{{{2**n}}}"),
                                    text=f"{ways}/{2**n}"))
    res.add(T("Modèle"), note(T("X compte les « %(f)s » en %(n)s lancers indépendants d'une pièce équilibrée : loi binomiale "
                                "de paramètres n = %(n)s et p = 1/2.", f=face, n=n)))
    if n <= 40:
        xs = list(range(n + 1))
        ys = [float(sp.Rational(sp.binomial(n, j), 2**n)) for j in xs]
        res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "k", "aria": T("Distribution"),
                                             "xrange": [-0.5, n + 0.5], "x": xs, "series": [{"label": "P(X = k)", "y": ys}],
                                             "yrange": [0, max(ys) * 1.1]}})
    return True


def handle_confidence_interval(q, res):
    if not re.match(r"^(?:l['’]\s*|un\s+|the\s+|a\s+)?(?:\d+(?:[.,]\d+)?\s*%\s+)?(?:intervalle\s+de\s+confiance|confidence\s+interval|IC)\b",
                    q, re.I):
        return False
    from scipy import stats as sst
    level = None
    ml = re.search(r"(\d+(?:[.,]\d+)?)\s*%", q)
    if ml:
        level = sp.Rational(ml.group(1).replace(",", ".")) / 100
    level = level or sp.Rational(95, 100)
    if not 0 < level < 1:
        raise ParseError(T("Niveau de confiance invalide."))
    n = _num_after(r"\bn|taille(?:\s+de\s+l['’]\s*[eé]chantillon)?|effectif|sample\s+size", q)
    p_hat = _num_after(r"proportion|fr[eé]quence|p̂|p\s*chapeau|\bp\b", q)
    mean = _num_after(r"moyenne|mean|x̄|x\s*barre|\bm\b", q)
    sd = _num_after(r"[eé]cart[- ]type|standard\s+deviation|\bsd\b|\bs\b|σ|sigma", q)
    known = re.search(r"σ|sigma|connu|known|population", q, re.I) is not None
    mk = re.search(r"(\d+)\s+(?:sur|out\s+of|/)\s*(\d+)\b", q)
    if n is None and mk and mean is None and int(mk.group(1)) <= int(mk.group(2)):
        n, p_hat = sp.Integer(mk.group(2)), sp.Rational(int(mk.group(1)), int(mk.group(2)))
    if n is None or not n.is_Integer or n < 2:
        raise ParseError(T("Précisez la taille de l'échantillon, par ex. « n = 25 »."))
    alpha = 1 - level
    if p_hat is not None and mean is None:
        if not 0 <= p_hat <= 1:
            p_hat = p_hat / 100
        z = sst.norm.ppf(1 - float(alpha) / 2)
        se = math.sqrt(float(p_hat) * (1 - float(p_hat)) / int(n))
        lo, hi = float(p_hat) - z * se, float(p_hat) + z * se
        res.interpretation(rf"\hat p = {_decimal(p_hat)[1]},\ n = {n},\ {float(level) * 100:g}\,\%", f"p = {p_hat}, n = {n}")
        res.add(T("Intervalle de confiance"), item(latex=rf"\left[{lo:.4f},\ {hi:.4f}\right]", text=f"[{lo:.4f}, {hi:.4f}]"),
                primary=True)
        res.add(T("Formule"), item(latex=rf"\hat p \pm z_{{{1 - float(alpha) / 2:g}}} \sqrt{{\frac{{\hat p(1-\hat p)}}{{n}}}},"
                                         rf"\quad z \approx {z:.4f}", text=f"p ± z √(p(1-p)/n), z ≈ {z:.4f}"))
        if int(n) * float(p_hat) < 5 or int(n) * (1 - float(p_hat)) < 5:
            res.add(T("Remarque"), note(T("n p ou n (1 - p) est inférieur à 5 : l'approximation normale est peu fiable.")))
        return True
    if mean is None or sd is None:
        raise ParseError(T("Précisez la moyenne et l'écart type, par ex. « moyenne 10 écart type 2 n = 25 »."))
    if known:
        crit = sst.norm.ppf(1 - float(alpha) / 2)
        law, crit_tex = T("loi normale (écart type connu)"), rf"z \approx {crit:.4f}"
    else:
        crit = sst.t.ppf(1 - float(alpha) / 2, int(n) - 1)
        law, crit_tex = T("loi de Student à %(d)s degrés de liberté", d=int(n) - 1), rf"t_{{{int(n) - 1}}} \approx {crit:.4f}"
    se = float(sd) / math.sqrt(int(n))
    lo, hi = float(mean) - crit * se, float(mean) + crit * se
    res.interpretation(rf"\bar x = {_decimal(mean)[1]},\ s = {_decimal(sd)[1]},\ n = {n},\ {float(level) * 100:g}\,\%",
                       f"x̄ = {mean}, s = {sd}, n = {n}")
    res.add(T("Intervalle de confiance"), item(latex=rf"\left[{lo:.6g},\ {hi:.6g}\right]", text=f"[{lo:.6g}, {hi:.6g}]"),
            primary=True)
    res.add(T("Formule"), item(latex=rf"\bar x \pm {crit_tex} \cdot \frac{{s}}{{\sqrt{{n}}}},\quad \frac{{s}}{{\sqrt n}} \approx {se:.6g}",
                               text=f"x̄ ± {crit:.4f} × s/√n"))
    res.add(T("Méthode"), note(T("Quantile de la %(l)s.", l=law)))
    res.add(T("Marge d'erreur"), item(latex=rf"\pm {crit * se:.6g}", text=f"± {crit * se:.6g}"))
    return True


def handle_covariance(q, res):
    m = re.match(r"^(?:la\s+|le\s+|the\s+)?(?P<k>covariance|corr[eé]lation|coefficient\s+de\s+corr[eé]lation(?:\s+lin[eé]aire)?|"
                 r"correlation(?:\s+coefficient)?|pearson(?:\s+correlation)?)\s+(?:de\s+|entre\s+|of\s+|between\s+|des\s+s[eé]ries\s+)?"
                 r"(?P<a>[\[{(][^\]})]+[\]})])\s*(?:et|and|,)\s*(?P<b>[\[{(][^\]})]+[\]})])$", q, re.I)
    if not m:
        return False
    xs, ys = _number_list(m.group("a")), _number_list(m.group("b"))
    if not xs or not ys or len(xs) != len(ys):
        raise ParseError(T("Deux séries de même longueur sont attendues."))
    xs = [sp.nsimplify(v, rational=True) if v.is_Float else v for v in xs]
    ys = [sp.nsimplify(v, rational=True) if v.is_Float else v for v in ys]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    res.interpretation(rf"x = ({', '.join(tex(v) for v in xs)}),\ y = ({', '.join(tex(v) for v in ys)})",
                       f"x = {m.group('a')}, y = {m.group('b')}")
    cov_p, cov_s = cxy / n, cxy / (n - 1)
    r = sp.simplify(cxy / sp.sqrt(sxx * syy)) if sxx and syy else None
    first = m.group("k").lower().startswith("cov")
    res.add(T("Covariance"), [_named(T("covariance"), cov_p), _named(T("covariance (échantillon)"), cov_s)], primary=first)
    if r is not None:
        rv = float(r)
        strength = T("très forte") if abs(rv) >= 0.9 else T("forte") if abs(rv) >= 0.7 else T("modérée") if abs(rv) >= 0.4 else \
            T("faible")
        res.add(T("Corrélation"), [_named("r", r), _named("R²", sp.simplify(r**2)),
                                   note(T("Corrélation linéaire %(s)s, %(d)s.", s=strength,
                                          d=T("positive") if rv > 0 else T("négative") if rv < 0 else T("nulle")))],
                primary=not first)
    res.add(T("Moyennes"), [_named("x̄", mx), _named("ȳ", my)])
    return True


# ================================================================== statistics and probability extras

_NUM_P = r"(-?\d+(?:[.,]\d+)?)"


def handle_stats_extras(q, res):
    low = q.lower().replace("’", "'")
    m = re.search(r"(?:z[- ]?score|cote\s+z|score\s+z|score\s+standard|standard\s+score)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(?:x\s*=\s*)?"
                  + _NUM_P, low)
    if m:
        x = sp.Rational(m.group(1).replace(",", "."))
        mu = _num_after(r"moyenne|mean|μ|mu", low)
        sd = _num_after(r"[eé]cart[- ]type|standard\s+deviation|sd|σ|sigma", low)
        if mu is None or sd is None or sd <= 0:
            raise ParseError(T("Précisez la moyenne et l'écart type (positif)."))
        z = (x - mu) / sd
        res.interpretation(rf"z = \frac{{x - \mu}}{{\sigma}},\quad x = {tex(x)},\ \mu = {tex(mu)},\ \sigma = {tex(sd)}",
                           f"z = (x − μ)/σ, x = {x}, μ = {mu}, σ = {sd}")
        res.add(T("Score z"), item(latex=rf"z = \frac{{{tex(x)} - {tex(mu)}}}{{{tex(sd)}}} = {tex(z)}" +
                                         ("" if z.is_Integer else rf" \approx {float(z):.6g}"),
                                   text=f"z = {z}" + ("" if z.is_Integer else f" ≈ {float(z):.6g}")), primary=True)
        phi = (1 + math.erf(float(z) / math.sqrt(2))) / 2
        res.add(T("Loi normale"), [item(latex=rf"P(Z \leq {tex(z)}) \approx {phi:.6f}", text=f"P(Z ≤ {z}) ≈ {phi:.6f}",
                                        caption=T("rang centile ≈ %(p)s %%", p=f"{100 * phi:.2f}")),
                                   item(latex=rf"P(Z > {tex(z)}) \approx {1 - phi:.6f}", text=f"P(Z > {z}) ≈ {1 - phi:.6f}")])
        return True
    # cards
    ranks = {"as": "A", "ace": "A", "aces": "A", "roi": "K", "king": "K", "kings": "K", "dame": "Q", "reine": "Q", "queen": "Q",
             "queens": "Q", "valet": "J", "jack": "J", "jacks": "J"}
    suits = {"coeur": "h", "cœur": "h", "heart": "h", "hearts": "h", "pique": "s", "spade": "s", "spades": "s",
             "carreau": "d", "diamond": "d", "diamonds": "d", "trefle": "c", "trèfle": "c", "club": "c", "clubs": "c"}
    m = re.search(r"(?:probabilit[eé]|probability|chances?)\s+(?:de\s+tirer|d'obtenir|de\s+piocher|of\s+(?:drawing|getting|picking)|"
                  r"to\s+draw)\s+(?:un|une|le|la|an?|the)\s+(as|aces?|roi|kings?|dame|reine|queens?|valet|jacks?|c(?:oe|œ|o)ur|hearts?|pique|"
                  r"spades?|carreau|diamonds?|tr[eè]fle|clubs?|figure|face\s+card|carte\s+rouge|red\s+card|carte\s+noire|black\s+card)"
                  r"(?:\s+(?:de|of)\s+(c(?:oe|œ|o)ur|hearts?|pique|spades?|carreau|diamonds?|tr[eè]fle|clubs?))?"
                  r"(?:.*?(52|32|54)\s+(?:cartes|cards))?", low)
    if m:
        deck = int(m.group(3) or 52)
        if deck == 54:
            deck = 52
        per_suit = 13 if deck == 52 else 8
        what, suit = m.group(1), m.group(2)
        if what in ranks:
            fav = 1 if suit else 4
        elif what in suits:
            fav = per_suit
        elif what in ("figure", "face card"):
            fav = 12
        else:
            fav = deck // 2
        P = sp.Rational(fav, deck)
        res.interpretation(T(r"\text{tirage d'une carte dans un jeu de %(n)s cartes}", n=deck),
                           T("tirage d'une carte dans un jeu de %(n)s cartes", n=deck))
        res.add(T("Probabilité"), item(latex=rf"P = \frac{{{fav}}}{{{deck}}} = {tex(P)} \approx {float(P):.6g}",
                                       text=f"P = {fav}/{deck} = {P} ≈ {float(P):.6g}"), primary=True)
        res.add(T("En pourcentage"), item(latex=rf"{float(P) * 100:.4g}\,\%", text=f"{float(P) * 100:.4g} %"))
        return True
    # dice: exactly / at least / at most k sixes in n rolls
    words = r"(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|one|two|three|four|five|six|seven|eight|nine|ten)"
    m = re.search(r"(exactement|au\s+moins|au\s+plus|plus\s+de|moins\s+de|exactly|at\s+least|at\s+most|more\s+than|fewer\s+than|less\s+than)\s+"
                  + words + r"\s+(?:fois\s+(?:le\s+)?)?(six|sixes|6|as|ones|1|cinq|fives|5|quatre|fours|4|trois|threes|3|deux|twos|2)\s+"
                  r"(?:en|sur|in|with|out\s+of)\s+" + words + r"\s+(?:lancers?|rolls?|jets?|throws?)", low)
    if m:
        k, n = _count(m.group(2)), _count(m.group(4))
        if k is None or n is None or n > 2000 or k > n:
            return False
        cond = m.group(1)
        kind = "ge" if cond in ("au moins", "at least") else "le" if cond in ("au plus", "at most") else \
            "gt" if cond in ("plus de", "more than") else "lt" if cond in ("moins de", "fewer than", "less than") else "eq"
        ks = {"eq": [k], "ge": range(k, n + 1), "le": range(0, k + 1), "gt": range(k + 1, n + 1), "lt": range(0, k)}[kind]
        p = sp.Rational(1, 6)
        P = sum(sp.binomial(n, j) * p ** j * (1 - p) ** (n - j) for j in ks)
        sym = {"eq": "=", "ge": r"\geq", "le": r"\leq", "gt": ">", "lt": "<"}[kind]
        sym_t = {"eq": "=", "ge": "≥", "le": "≤", "gt": ">", "lt": "<"}[kind]
        res.interpretation(rf"X \sim \mathcal{{B}}\left({n},\ \tfrac{{1}}{{6}}\right),\quad P(X {sym} {k})", f"X ~ B({n}, 1/6), P(X {sym_t} {k})")
        res.add(T("Probabilité"), item(latex=rf"P(X {sym} {k}) = {tex(P)} \approx {float(P):.6g}", text=f"P = {P} ≈ {float(P):.6g}"),
                primary=True)
        if kind == "ge" and k >= 1:
            res.add(T("Calcul"), item(latex=rf"1 - \sum_{{j=0}}^{{{k - 1}}} \binom{{{n}}}{{j}} \left(\tfrac{{1}}{{6}}\right)^j "
                                            rf"\left(\tfrac{{5}}{{6}}\right)^{{{n}-j}}", text=f"1 − Σ_(j<{k}) C({n}, j) (1/6)^j (5/6)^({n}−j)"))
        res.add(T("Modèle"), note(T("X compte les résultats voulus en %(n)s lancers indépendants d'un dé équilibré : loi binomiale "
                                    "de paramètres n = %(n)s et p = 1/6.", n=n)))
        if n <= 40:
            xs = list(range(n + 1))
            ys = [float(sp.binomial(n, j) * p ** j * (1 - p) ** (n - j)) for j in xs]
            res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "k", "aria": T("Distribution"),
                                                 "xrange": [-0.5, n + 0.5], "x": xs, "series": [{"label": "P(X = k)", "y": ys}],
                                                 "yrange": [0, max(ys) * 1.1]}})
        return True
    # lottery
    m = (re.search(r"(?:loto|lotto|lottery|loterie)\b.*?(\d+)\s*(?:num[eé]ros\s+)?(?:parmi|of|out\s+of|sur|/|among|from)\s*(\d+)", low)
         or re.search(r"(\d+)\s*(?:num[eé]ros\s+)?(?:parmi|of|out\s+of|sur|/|among|from)\s*(\d+)\b.*?(?:loto|lotto|lottery|loterie)", low))
    if m:
        k, n = int(m.group(1)), int(m.group(2))
        if not (0 < k <= n <= 10**4):
            raise ParseError(T("Valeurs incohérentes."))
        N = sp.binomial(n, k)
        res.interpretation(rf"\binom{{{n}}}{{{k}}}", f"C({n}, {k})")
        res.add(T("Nombre de combinaisons"), item(latex=rf"\binom{{{n}}}{{{k}}} = {N}", text=f"C({n}, {k}) = {N}"), primary=True)
        res.add(T("Probabilité de gagner (une grille)"), item(latex=rf"\frac{{1}}{{{N}}} \approx {float(1 / N):.4g}",
                                                             text=f"1/{N} ≈ {float(1 / N):.4g}"))
        if n <= 200:
            rows = []
            for j in range(k, max(-1, k - 4), -1):
                Pj = sp.binomial(k, j) * sp.binomial(n - k, k - j) / N
                rows.append(item(latex=rf"P(\text{{{j} {T('bons numéros')}}}) \approx {float(Pj):.4g}",
                                 text=f"P({j}) ≈ {float(Pj):.4g}", caption=f"1 / {float(1 / Pj):.4g}" if Pj else None))
            res.add(T("Bons numéros (loi hypergéométrique)"), rows)
        return True
    # frequency table
    m = re.match(r"^(?:le\s+|la\s+|les\s+|the\s+)?(?:tableau\s+(?:des\s+)?(?:effectifs|fr[eé]quences)|fr[eé]quences?|effectifs?|"
                 r"frequency\s+(?:table|distribution)|frequencies|frequency|counts)\s+(?:de\s+|des\s+|of\s+|for\s+|du\s+)?(.+)$", q, re.I)
    if m:
        nums = _number_list(m.group(1))
        if nums is None:
            return False
        counts = {}
        for v in nums:
            counts[v] = counts.get(v, 0) + 1
        n = len(nums)
        keys = sorted(counts, key=lambda v: float(v))
        body = r" \\ ".join(rf"{tex(v)} & {counts[v]} & {tex(sp.Rational(counts[v], n))} & {100 * counts[v] / n:.4g}\,\%" for v in keys)
        head = T(r"\text{valeur} & \text{effectif} & \text{fréquence} & \%")
        res.interpretation(r",\; ".join(tex(v) for v in nums), m.group(1))
        table = item(latex=r"\def\arraystretch{1.5}\begin{array}{c|c|c|c}" + head + r" \\ \hline " + body + r"\end{array}",
                     text=pick(" ; ", "; ").join(f"{v}{colon()}{counts[v]} ({100 * counts[v] / n:.4g} %)" for v in keys))
        # narrow screens: the usual short headers x_i, n_i, f_i
        table["narrow"] = r"\def\arraystretch{1.5}\begin{array}{c|c|c|c}x_i & n_i & f_i & \% \\ \hline " + body + r"\end{array}"
        res.add(T("Tableau des fréquences"), table, primary=True)
        res.add(T("Effectif total"), item(latex=str(n), text=str(n)))
        return True
    return False


# ================================================================== more statistics

_POKER = [
    ("royal", lambda: T("Quinte flush royale"), 4, r"quinte\s+flush\s+royale|royal\s+flush"),
    ("straight_flush", lambda: T("Quinte flush"), 36, r"quinte\s+flush|straight\s+flush"),
    ("four", lambda: T("Carré"), 624, r"carr[eé]|four\s+of\s+a\s+kind|quads"),
    ("full", lambda: T("Full"), 3744, r"full(?:\s+house)?|main\s+pleine"),
    ("flush", lambda: T("Couleur"), 5108, r"couleur|flush"),
    ("straight", lambda: T("Quinte"), 10200, r"quinte|suite|straight"),
    ("three", lambda: T("Brelan"), 54912, r"brelan|three\s+of\s+a\s+kind|trips"),
    ("two_pair", lambda: T("Double paire"), 123552, r"double\s+paire|deux\s+paires|two\s+pairs?"),
    ("pair", lambda: T("Paire"), 1098240, r"(?:une\s+)?paire|(?:one\s+)?pair"),
    ("high", lambda: T("Carte haute (rien)"), 1302540, r"carte\s+haute|rien|high\s+card|nothing"),
]


def _floats_list(text):
    vals = [v for v in re.split(r"[,;]\s*|\s+(?:et|and)\s+|\s+", text.strip()) if v]
    out = []
    for v in vals:
        out.append(sp.nsimplify(parse_math(v.replace(",", "."))))
    return out


def handle_statistics_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # chi-square goodness of fit
    m = (re.match(r"^(?:le\s+)?test\s+(?:d'ad[eé]quation\s+)?du\s+(?:khi|chi)[- ]?(?:deux|2|²|carr[eé])\s+(?:d'ad[eé]quation\s+)?(?:avec\s+)?(?:les\s+)?"
                  r"(?:effectifs\s+)?(?:observ[eé]s?\s*:?\s*|sur\s+|de\s+|pour\s+|:\s*)?(?=[\d(\[])(.+?)(?:\s*[;,]?\s+(?:et\s+)?(?:les\s+effectifs\s+)?"
                  r"(?:attendus?|th[eé]oriques?|contre)\s*:?\s*(.+))?$", low)
         or re.match(r"^(?:the\s+)?(?:chi[- ]?squared?|χ2|χ²)\s+(?:goodness[- ]of[- ]fit\s+)?test\s+(?:with\s+|of\s+|on\s+|for\s+)?(?:observed\s*:?\s*)?"
                     r"(?=[\d(\[])(.+?)(?:\s*[;,]?\s+(?:and\s+)?(?:expected|vs\.?|versus|against)\s*:?\s*(.+))?$", low))
    if m:
        O = _floats_list(m.group(1))
        E = _floats_list(m.group(2)) if m.group(2) else [sum(O, S.Zero) / len(O)] * len(O)
        if len(O) != len(E) or len(O) < 2 or any(e <= 0 for e in E):
            raise ParseError(T("Donnez autant d'effectifs observés que d'effectifs attendus (positifs)."))
        if sum(E, S.Zero) != sum(O, S.Zero):            # proportions, or another total: scaled to the observed total
            E = [e * sum(O, S.Zero) / sum(E, S.Zero) for e in E]
        chi2 = sum(((o - e) ** 2 / e for o, e in zip(O, E)), S.Zero)
        df = len(O) - 1
        from scipy import stats as sst
        p = float(sst.chi2.sf(float(chi2), df))
        crit = float(sst.chi2.ppf(0.95, df))
        res.interpretation(rf"\chi^2 = \sum \frac{{(O_i - E_i)^2}}{{E_i}},\quad O = ({', '.join(map(tex, O))}),\ E = ({', '.join(map(tex, E))})",
                           f"χ², O = {O}, E = {E}")
        res.add(T("Statistique du khi-deux"), item(latex=rf"\chi^2 = {tex(chi2)}" + ("" if chi2.is_Integer else rf" \approx {float(chi2):.6g}"),
                                                   text=f"χ² = {txt(chi2)}" + ("" if chi2.is_Integer else f" ≈ {float(chi2):.6g}")),
                primary=True)
        res.add(T("Degrés de liberté"), item(sp.Integer(df)))
        res.add(T("p-valeur"), item(latex=f"p \\approx {p:.4g}", text=f"p ≈ {p:.4g}"))
        res.add(T("Conclusion au seuil de 5 %"), note(
            T("χ² = %(c)s > %(k)s (valeur critique) : on rejette l'hypothèse d'adéquation.", c=f"{float(chi2):.4g}", k=f"{crit:.4g}") if p < 0.05 else
            T("χ² = %(c)s ≤ %(k)s (valeur critique) : on ne rejette pas l'hypothèse d'adéquation.", c=f"{float(chi2):.4g}", k=f"{crit:.4g}")))
        return True
    # one-sample t test
    m = (re.match(r"^(?:le\s+)?test\s+(?:t|de\s+student)\s+(?:de\s+|sur\s+|pour\s+)?(.+?)\s+(?:contre|avec\s+(?:μ|mu|moyenne)\s*=|μ\s*=|mu\s*=|"
                  r"moyenne\s+(?:th[eé]orique\s+)?=?)\s*(-?[\d.,]+)$", low)
         or re.match(r"^(?:the\s+)?(?:one[- ]sample\s+)?(?:t[- ]test|student'?s?\s+t[- ]test)\s+(?:of\s+|on\s+|for\s+)?(.+?)\s+(?:against|vs\.?|versus|"
                     r"with\s+(?:μ|mu|mean)\s*=|μ\s*=|mu\s*=)\s*(-?[\d.]+)$", low))
    if m:
        xs = _floats_list(m.group(1))
        mu0 = sp.nsimplify(parse_math(m.group(2).replace(",", ".")))
        n = len(xs)
        if n < 2:
            raise ParseError(T("Au moins deux valeurs sont attendues."))
        mean = sum(xs, S.Zero) / n
        s2 = sum(((v - mean) ** 2 for v in xs), S.Zero) / (n - 1)
        if s2 == 0:
            raise ParseError(T("Les valeurs ne doivent pas être toutes égales."))
        tval = float((mean - mu0) / sp.sqrt(s2 / n))
        from scipy import stats as sst
        p = float(2 * sst.t.sf(abs(tval), n - 1))
        tc = float(sst.t.ppf(0.975, n - 1))
        half = tc * math.sqrt(float(s2) / n)
        res.interpretation(rf"H_0 : \mu = {tex(mu0)},\quad n = {n}", f"H0{colon()}μ = {mu0}, n = {n}")
        res.add(T("Statistique t"), item(latex=rf"t = \frac{{\bar x - \mu_0}}{{s / \sqrt{{n}}}} \approx {tval:.6g}", text=f"t ≈ {tval:.6g}"),
                primary=True)
        res.add(T("Résumé"), [item(latex=rf"\bar x = {tex(mean)}" + ("" if mean.is_Integer else rf" \approx {float(mean):.6g}"),
                                   text=f"x̄ = {float(mean):.6g}"),
                              item(latex=rf"s \approx {math.sqrt(float(s2)):.6g}", text=f"s ≈ {math.sqrt(float(s2)):.6g}"),
                              item(latex=rf"\text{{ddl}} = {n - 1}", text=f"ddl = {n - 1}")])
        res.add(T("p-valeur (bilatérale)"), item(latex=f"p \\approx {p:.4g}", text=f"p ≈ {p:.4g}"))
        res.add(T("Intervalle de confiance à 95 %"), item(latex=rf"[{float(mean) - half:.6g},\ {float(mean) + half:.6g}]",
                                                         text=f"[{float(mean) - half:.6g}, {float(mean) + half:.6g}]"))
        res.add(T("Conclusion au seuil de 5 %"), note(T("p < 0,05 : on rejette H₀.") if p < 0.05 else T("p ≥ 0,05 : on ne rejette pas H₀.")))
        return True
    # Markov chain: stationary distribution
    m = (re.match(r"^(?:la\s+)?(?:cha[iî]ne\s+de\s+markov\s+(?:de\s+matrice\s+)?(\[\[.+\]\])\s*,?\s*(?:[eé]tat|distribution|loi|probabilit[eé])\s+(?:stationnaire|invariante|limite)"
                  r"|(?:[eé]tat|distribution|loi|probabilit[eé])\s+(?:stationnaire|invariante|limite)\s+(?:de\s+(?:la\s+cha[iî]ne\s+de\s+markov\s+)?)?(\[\[.+\]\]))$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:markov\s+chain\s+(\[\[.+\]\])\s*,?\s*(?:steady[- ]state|stationary\s+distribution|limiting\s+distribution)"
                     r"|(?:steady[- ]state|stationary\s+distribution|limiting\s+distribution)\s+of\s+(?:the\s+markov\s+chain\s+)?(\[\[.+\]\]))$", q, re.I))
    if m:
        P = parse_math(m.group(1) or m.group(2))
        if not isinstance(P, sp.MatrixBase) or P.rows != P.cols:
            raise ParseError(T("Une matrice de transition carrée est attendue."))
        P = P.applyfunc(sp.nsimplify)
        n = P.rows
        if any(v < 0 for v in P) or any(sp.simplify(sum(P.row(i)) - 1) != 0 for i in range(n)):
            raise ParseError(T("Chaque ligne d'une matrice de transition doit être positive et de somme 1."))
        pis = sp.symbols(f"p1:{n + 1}")
        eqs = list((sp.Matrix([pis]) * P - sp.Matrix([pis]))) + [sum(pis) - 1]
        sol = sp.solve(eqs, pis, dict=True)
        res.interpretation(rf"P = {tex(P)}", m.group(1) or m.group(2))
        if not sol or any(sol[0].get(v) is None for v in pis):
            res.add(T("Distribution stationnaire"), note(T("Pas de distribution stationnaire unique (chaîne non irréductible).")), primary=True)
            return True
        pi = [sol[0][v] for v in pis]
        res.add(T("Distribution stationnaire"), item(latex=rf"\pi = \left({', '.join(tex(v) for v in pi)}\right)",
                                                    text="π = (" + ", ".join(txt(v) for v in pi) + ")",
                                                    caption=", ".join(f"{float(v):.6g}" for v in pi)), primary=True)
        res.add(T("Équations"), item(latex=r"\pi P = \pi,\quad \sum_i \pi_i = 1", text="π P = π, Σ πi = 1"))
        res.add(T("P^10"), item((P ** 10).applyfunc(lambda v: sp.Float(v, 6))))
        return True
    # fluctuation interval
    m = (re.match(r"^(?:l'\s*)?intervalle\s+de\s+fluctuation\s+(?:asymptotique\s+)?(?:au\s+seuil\s+de\s+|[aà]\s+)?(\d+(?:[.,]\d+)?)?\s*%?\s*"
                  r"(?:pour|avec)\s+p\s*=\s*([\d.,/]+)\s*(?:et|,)\s*n\s*=\s*(\d+)$", low)
         or re.match(r"^(?:the\s+)?(\d+(?:\.\d+)?)?\s*%?\s*fluctuation\s+interval\s+(?:for|with)\s+p\s*=\s*([\d./]+)\s*(?:and|,)\s*n\s*=\s*(\d+)$", low))
    if m:
        level = float(m.group(1).replace(",", ".")) if m.group(1) else 95.0
        p = sp.nsimplify(parse_math(m.group(2).replace(",", ".")))
        n = int(m.group(3))
        if not (0 < p < 1) or not (0 < level < 100):
            raise ParseError(T("Paramètres invalides pour cette loi."))
        from scipy import stats as sst
        z = float(sst.norm.ppf(0.5 + level / 200))
        half = z * math.sqrt(float(p * (1 - p)) / n)
        res.interpretation(rf"p = {tex(p)},\quad n = {n},\quad {level:g}\,\%", f"p = {p}, n = {n}, {level:g} %")
        res.add(T("Intervalle de fluctuation"), item(latex=rf"\left[{float(p) - half:.4f},\ {float(p) + half:.4f}\right]",
                                                     text=f"[{float(p) - half:.4f}, {float(p) + half:.4f}]"), primary=True)
        res.add(T("Formule"), item(latex=rf"\left[p - {z:.3f}\sqrt{{\frac{{p(1-p)}}{{n}}}},\ p + {z:.3f}\sqrt{{\frac{{p(1-p)}}{{n}}}}\right]",
                                   text=f"p ± {z:.3f} √(p(1 − p)/n)"))
        if abs(level - 95) < 1e-9:
            res.add(T("Version simplifiée"), item(latex=rf"\left[p - \frac{{1}}{{\sqrt{{n}}}},\ p + \frac{{1}}{{\sqrt{{n}}}}\right] = "
                                                       rf"\left[{float(p) - 1 / math.sqrt(n):.4f},\ {float(p) + 1 / math.sqrt(n):.4f}\right]",
                                                  text=f"[{float(p) - 1 / math.sqrt(n):.4f}, {float(p) + 1 / math.sqrt(n):.4f}]"))
        return True
    # standard normal shorthand: P(Z < 1.96), P(-1.96 < Z < 1.96)
    m = re.match(r"^p\s*\(\s*(?:(-?[\d.,]+)\s*(<|<=|≤)\s*)?z\s*(<|<=|≤|>|>=|≥)\s*(-?[\d.,]+)\s*\)$", low)
    if m:
        return handle_probability(f"{q.strip()} pour Z ~ N(0, 1)", res)
    # poker
    m = (re.match(r"^(?:le\s+)?(nombre|probabilit[eé])\s+(?:de\s+mains\s+de\s+poker\s+(?:avec|contenant)\s+(?:un\s+|une\s+)?|d'(?:avoir\s+)?(?:un\s+|une\s+)?|"
                  r"de\s+(?:faire\s+)?(?:un\s+|une\s+)?)(.+?)(?:\s+au\s+poker)?$", low)
         or re.match(r"^(?:the\s+)?(number|probability)\s+of\s+(?:poker\s+hands\s+with\s+)?(?:a\s+|an\s+|one\s+)?(.+?)(?:\s+(?:in|at)\s+poker)?$", low))
    if m and ("poker" in low):
        want = m.group(2).strip()
        hit = next((h for h in _POKER if re.fullmatch(h[3], want)), None)
        if hit is None:
            return False
        total = 2598960
        res.interpretation(rf"\text{{{hit[1]()}}}\ ({T('poker, 5 cartes')})", f"{hit[1]()} ({T('poker, 5 cartes')})")
        prob = sp.Rational(hit[2], total)
        if m.group(1).startswith(("nombre", "number")):
            res.add(T("Nombre de mains"), item(latex=rf"{hit[2]}", text=str(hit[2])), primary=True)
            res.add(T("Probabilité"), eq_item(Symbol("p"), prob))
        else:
            res.add(T("Probabilité"), eq_item(Symbol("p"), prob), primary=True)
            res.add(T("Nombre de mains"), item(latex=rf"{hit[2]}", text=str(hit[2])))
        res.add(T("Toutes les mains (sur 2 598 960)"), [item(latex=rf"\text{{{lab()}}} : {c}\ \ ({100 * c / total:.4f}\,\%)",
                                                             text=f"{lab()}{colon()}{c} ({100 * c / total:.4f} %)") for _k, lab, c, _p in _POKER])
        return True
    # generating functions of the usual laws
    m = re.match(r"^(?:la\s+|the\s+)?(fonction\s+g[eé]n[eé]ratrice(?:\s+des\s+(?:moments|probabilit[eé]s))?|"
                 r"(?:probability\s+|moment[- ])?generating\s+function|pgf|mgf)\s+(?:de\s+la\s+|de\s+|of\s+the\s+|of\s+(?:a\s+)?)?"
                 r"(.+)$", q, re.I)
    if m:
        lawtext = m.group(2).strip()
        mk = re.match(r"^(?:loi\s+)?(?:de\s+)?(" + _DIST_WORDS + r"|bernoulli)(?:\s+(?:law|distribution))?\b(.*)$", lawtext, re.I)
        if not mk:
            return False
        kind = "bernoulli" if mk.group(1).lower() == "bernoulli" else _dist_kind(mk.group(1))
        if kind is None:
            return False
        moments = bool(re.search(r"moments?|mgf", m.group(1), re.I))
        s_, t_ = Symbol("s"), Symbol("t")
        n_, p_, lam, mu, sig, a_, b_ = sp.symbols("n p lambda mu sigma a b", positive=True)
        syms = {"binomial": [n_, p_], "bernoulli": [p_], "poisson": [lam], "geometric": [p_], "exponential": [lam],
                "normal": [mu, sig], "uniform": [a_, b_]}[kind]
        if re.search(_NUM, mk.group(2) or "") and kind != "bernoulli":
            vals = _dist_params(kind, mk.group(2))
        elif kind == "bernoulli" and re.search(_NUM, mk.group(2) or ""):
            vals = [_exact(re.search(_NUM, mk.group(2)).group(0))]
        else:
            vals = syms
        sub = dict(zip(syms, vals))
        q_ = 1 - p_
        pgf = {"binomial": (q_ + p_ * s_) ** n_, "bernoulli": q_ + p_ * s_, "poisson": sp.exp(lam * (s_ - 1)),
               "geometric": p_ * s_ / (1 - q_ * s_)}.get(kind)
        mgf = {"binomial": (q_ + p_ * sp.exp(t_)) ** n_, "bernoulli": q_ + p_ * sp.exp(t_), "poisson": sp.exp(lam * (sp.exp(t_) - 1)),
               "geometric": p_ * sp.exp(t_) / (1 - q_ * sp.exp(t_)), "exponential": lam / (lam - t_),
               "normal": sp.exp(mu * t_ + sig**2 * t_**2 / 2), "uniform": (sp.exp(b_ * t_) - sp.exp(a_ * t_)) / (t_ * (b_ - a_))}[kind]
        if pgf is None:
            moments = True

        def tidy(v):
            v = sp.factor(sp.simplify(v))
            args = sp.Mul.make_args(v)
            if (p_ - 1) in args and v.could_extract_minus_sign():
                v = sp.Mul(*[(1 - p_) if a == p_ - 1 else a for a in sp.Mul.make_args(-v)], evaluate=False)
            return v

        def mgf_of():
            return sp.simplify(mgf.subs(sub)) if vals is not syms else mgf
        names = {"binomial": r"\mathcal{B}(n, p)", "bernoulli": r"\mathcal{B}(p)", "poisson": r"\mathcal{P}(\lambda)",
                 "geometric": r"\mathcal{G}(p)", "exponential": r"\mathcal{E}(\lambda)", "normal": r"\mathcal{N}(\mu, \sigma^2)",
                 "uniform": r"\mathcal{U}([a, b])"}
        res.interpretation(rf"X \sim {names[kind]}" + ("" if vals is syms else r",\ " + ", ".join(
            f"{tex(k)} = {tex(v)}" for k, v in sub.items())), f"X ~ {kind}")
        if moments:
            M = mgf_of()
            res.add(T("Fonction génératrice des moments"), item(latex=rf"M_X(t) = E\left(e^{{tX}}\right) = {tex(M)}", text=f"M(t) = {txt(M)}"),
                    primary=True)
            if kind != "uniform":
                d1 = sp.simplify(sp.diff(M, t_).subs(t_, 0))
                d2 = sp.simplify(sp.diff(M, t_, 2).subs(t_, 0))
                res.add(T("Moments"), [item(latex=rf"E(X) = M'(0) = {tex(d1)}", text=f"E(X) = {txt(d1)}"),
                                       item(latex=rf"V(X) = M''(0) - M'(0)^2 = {tex(tidy(d2 - d1**2))}",
                                            text=f"V(X) = {txt(tidy(d2 - d1**2))}")])
            if kind == "exponential":
                res.add(T("Domaine"), note(T("Définie pour t < λ.")))
        else:
            G = sp.simplify(pgf.subs(sub))
            res.add(T("Fonction génératrice"), item(latex=rf"G_X(s) = E\left(s^{{X}}\right) = {tex(G)}", text=f"G(s) = {txt(G)}"), primary=True)
            d1 = sp.simplify(sp.diff(G, s_).subs(s_, 1))
            d2 = sp.simplify(sp.diff(G, s_, 2).subs(s_, 1))
            res.add(T("Moments"), [item(latex=rf"E(X) = G'(1) = {tex(d1)}", text=f"E(X) = {txt(d1)}"),
                                   item(latex=rf"V(X) = G''(1) + G'(1) - G'(1)^2 = {tex(tidy(d2 + d1 - d1**2))}",
                                        text=f"V(X) = {txt(tidy(d2 + d1 - d1**2))}")])
            M = mgf_of()
            res.add(T("Fonction génératrice des moments"), item(latex=rf"M_X(t) = G_X(e^t) = {tex(M)}", text=f"M(t) = {txt(M)}"))
        return True
    # geometric / harmonic / quadratic means
    m = (re.match(r"^(?:la\s+)?moyenne\s+(g[eé]om[eé]trique|harmonique|quadratique|arithm[eé]tique)\s+(?:de\s+|des\s+(?:nombres\s+|valeurs\s+)?)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(geometric|harmonic|quadratic|arithmetic|root[- ]mean[- ]square)\s+mean\s+(?:of\s+)?(.+)$", low))
    if m:
        kind = m.group(1)
        xs = [parse_math(p_) for p_ in split_top(m.group(2), (",", ";", " et ", " and "))]
        if len(xs) < 2 or not all(getattr(v, "is_number", False) and v.is_real for v in xs):
            return False
        n = len(xs)
        if kind.startswith(("g",)):
            if any(v <= 0 for v in xs):
                raise ParseError(T("La moyenne géométrique demande des nombres positifs."))
            v = sp.nsimplify(sp.root(sp.Mul(*xs), n))
            formula, label = rf"\sqrt[{n}]{{{r' \cdot '.join(tex(x_) for x_ in xs)}}}", T("Moyenne géométrique")
        elif kind.startswith("h"):
            if any(v == 0 for v in xs):
                raise ParseError(T("Division par zéro."))
            v = sp.nsimplify(n / sum(1 / x_ for x_ in xs))
            formula, label = rf"\frac{{{n}}}{{{' + '.join(rf'\frac{{1}}{{{tex(x_)}}}' for x_ in xs)}}}", T("Moyenne harmonique")
        elif kind.startswith(("q", "r")):
            v = sp.nsimplify(sp.sqrt(sum(x_**2 for x_ in xs) / n))
            formula, label = rf"\sqrt{{\frac{{{' + '.join(tex(x_**2) for x_ in xs)}}}{{{n}}}}}", T("Moyenne quadratique")
        else:
            v = sp.nsimplify(sum(xs, S.Zero) / n)
            formula, label = rf"\frac{{{' + '.join(tex(x_) for x_ in xs)}}}{{{n}}}", T("Moyenne arithmétique")
        res.interpretation(", ".join(tex(x_) for x_ in xs), ", ".join(txt(x_) for x_ in xs))
        res.add(label, item(latex=rf"{formula} = {tex(v)}" + ("" if v.is_Rational else rf" \approx {float(v):.10g}"),
                            text=f"{txt(v)}" + ("" if v.is_Rational else f" ≈ {float(v):.10g}")), primary=True)
        if all(x_ > 0 for x_ in xs):
            hm = n / sum(1 / x_ for x_ in xs)
            gm = sp.root(sp.Mul(*xs), n)
            am = sum(xs, S.Zero) / n
            qm = sp.sqrt(sum(x_**2 for x_ in xs) / n)
            res.add(T("Comparaison"), item(latex=rf"H = {float(hm):.6g} \leq G = {float(gm):.6g} \leq A = {float(am):.6g} \leq Q = {float(qm):.6g}",
                                           text=f"H ≤ G ≤ A ≤ Q{colon()}{float(hm):.6g} ≤ {float(gm):.6g} ≤ {float(am):.6g} ≤ {float(qm):.6g}"))
        return True
    return False


# ================================================================== χ² tests of independence

def _chi_square_independence(q, low, res):
    """Chi-square test of independence on a contingency table (the goodness-of-fit test is in handle_statistics_more)."""
    m = (re.match(r"^(?:le\s+)?test\s+(?:d'ind[eé]pendance\s+)?(?:du\s+)?(?:khi|chi)[- ]?(?:deux|2|²|carr[eé])\s*(?:d'ind[eé]pendance\s+)?"
                  r"(?:sur\s+|de\s+|pour\s+|:)?\s*(\[\[.+)$", low)
         or re.match(r"^(?:the\s+)?(?:chi[- ]?squared?|χ²)\s+(?:test\s+of\s+independence|independence\s+test|test)\s*(?:of\s+|on\s+|for\s+|:)?\s*(\[\[.+)$", low))
    if not m:
        return False
    body = m.group(1).strip()
    from scipy import stats as sst
    M = parse_math(body)
    if not isinstance(M, sp.MatrixBase) or M.rows < 2 or M.cols < 2:
        raise ParseError(T("Un tableau de contingence est attendu, par ex. [[10, 20], [30, 40]]."))
    obs = [[float(v) for v in M.row(i)] for i in range(M.rows)]
    chi2, pval, dof, expected = sst.chi2_contingency(obs, correction=False)
    res.interpretation(rf"\chi^2\ \text{{{T("d'indépendance")}}}\ {tex(M)}", f"χ² {T("d'indépendance")} {body}")
    exp_rows = [[float(e) for e in row] for row in expected]
    res.add(T("Effectifs attendus"), item(latex=tex(sp.Matrix([[sp.Float(e, 4) for e in row] for row in exp_rows])),
                                          text=pick(" ; ", "; ").join(", ".join(f"{e:.4g}" for e in row) for row in exp_rows)))
    res.add(T("Résultat"), [item(latex=rf"\chi^2 \approx {float(chi2):.6g}", text=f"χ² ≈ {float(chi2):.6g}"),
                            item(latex=rf"\text{{{T('ddl')}}} = {dof}", text=f"{T('ddl')} = {dof}"),
                            item(latex=rf"p \approx {pval:.4g}", text=f"p ≈ {pval:.4g}")], primary=True)
    res.add(T("Conclusion"), note(T("p < 0,05 : on rejette l'hypothèse d'indépendance au seuil de 5 %.") if pval < 0.05 else
                                  T("p ≥ 0,05 : on ne rejette pas l'hypothèse d'indépendance au seuil de 5 %.")))
    if min(min(r) for r in exp_rows) < 5:
        res.add(T("Attention"), note(T("Un effectif attendu est inférieur à 5 : l'approximation du khi-deux est peu fiable.")))
    return True
