"""Probability: distributions, counting, dice, probability trees, conditional probability."""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import _count, _dots, eq_item, _exact, item, LEAD, note, num_str, tex, txt
from .arithmetic import _bounded_int


# ================================================================== probability distributions

_DIST_ALIASES = {
    "binomial": ("b", "bin", "binom", "binomial", "binomiale", "loi binomiale", "binomial distribution"),
    "normal": ("n", "normal", "normale", "gauss", "gaussienne", "gaussian", "loi normale", "normal distribution"),
    "poisson": ("poisson", "pois", "loi de poisson", "poisson distribution"),
    "exponential": ("exp", "expo", "exponential", "exponentielle", "loi exponentielle", "exponential distribution"),
    "uniform": ("u", "unif", "uniform", "uniforme", "loi uniforme", "uniform distribution"),
    "geometric": ("g", "geom", "geometric", "géométrique", "geometrique", "loi géométrique", "loi geometrique",
                  "geometric distribution"),
}
_DIST_ARITY = {"binomial": 2, "normal": 2, "poisson": 1, "exponential": 1, "uniform": 2, "geometric": 1}
_DIST_WORDS = "|".join(sorted({re.escape(a) for v in _DIST_ALIASES.values() for a in v}, key=len, reverse=True))
_NUM = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"


def _dist_kind(name):
    name = name.lower().strip()
    for kind, names in _DIST_ALIASES.items():
        if name in names:
            return kind
    return None


_VAR_NAME = r"(?:σ\s*(?:²|\^\s*2|\*\*\s*2)|sigma\s*(?:²|\^\s*2|\*\*\s*2)|variance|var)"
_SD_NAME = r"(?:σ|sigma|sd|std|[eé]cart[- ]type|standard\s+deviation)"
_MU_NAME = r"(?:μ|mu|mean|moyenne|esp[eé]rance)"


def _normal_scale(text):
    """Second parameter of N(μ, ·) -> (σ, how): how is "sd" or "var" when it is named (« σ = 4 », « σ² = 16 »),
    "square" when it is written as a square (« 4² », read as the variance), "" when it is bare (read as σ)."""
    t = text.strip()
    m = re.fullmatch(_VAR_NAME + r"\s*(?:=|:)?\s*(.+)", t, re.I)
    if m:
        return sp.sqrt(_exact(m.group(1))), "var"
    m = re.fullmatch(_SD_NAME + r"\s*(?:=|:)?\s*(.+)", t, re.I)
    if m:
        return _exact(m.group(1)), "sd"
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?|\(\s*[^()]+\s*\))\s*(?:²|\^\s*2|\*\*\s*2)", t)
    if m:
        return abs(_exact(m.group(1).strip("() "))), "square"
    return _exact(t), ""


def _normal_pair(text):
    """« (50, 16) », « (μ = 50, σ² = 16) » -> (μ, σ, how, second parameter as written), or None."""
    inner = re.search(r"\(([^()]*(?:\([^()]*\)[^()]*)*)\)", text or "")
    parts = split_top(inner.group(1), (",", ";")) if inner else []
    if len(parts) != 2:
        return None
    first, second = (x.strip() for x in parts)
    if re.match(_VAR_NAME + "|" + _SD_NAME, first, re.I) and not re.match(_MU_NAME, first, re.I):
        first, second = second, first            # « N(σ = 2, μ = 10) »
    first = re.sub(r"^" + _MU_NAME + r"\s*(?:=|:)\s*", "", first, flags=re.I)
    sigma, how = _normal_scale(second)
    return _exact(first), sigma, how, second


def _normal_convention(res, mu_text, sigma, how, second, alternative=None):
    """Warn that N(μ, b) reads b as the standard deviation (the convention of R, SciPy, Excel, Mathematica), and give
    the other reading; « 4² » is read as the variance. ``alternative(σ)`` gives the result for another σ, as text."""
    if how == "square":
        msg = T("Le second paramètre est écrit comme un carré, %(b)s : il est lu comme la variance σ² (notation N(μ, σ²)), "
                "donc σ = %(s)s.", b=second, s=txt(sigma))
        other = sigma ** 2
        if alternative:
            msg += " " + T("Lu comme l'écart type σ = %(o)s, il donnerait %(r)s.", o=txt(other), r=alternative(other))
        res.add(T("Avertissement : N(μ, σ) ou N(μ, σ²) ?"), note(msg), warn=True)
        return
    if how or sigma == 1:
        return
    other = sp.sqrt(sigma)
    shown = txt(other) if other.is_Rational else f"√{txt(sigma)} ≈ {num_str(sp.N(other, 12), 4)[0]}"
    msg = T("Le second paramètre est lu comme l'écart type σ = %(b)s, comme dans R, SciPy, Excel ou Mathematica. "
            "Beaucoup de manuels écrivent au contraire N(μ, σ²) : si %(b)s est la variance, l'écart type vaut %(s)s",
            b=second, s=shown)
    msg += (T(" et %(r)s.", r=alternative(other)) if alternative else ".") + " "
    msg += T("Pour lever l'ambiguïté, écrivez N(%(a)s, σ = %(b)s) ou N(%(a)s, σ² = %(b)s).", a=mu_text, b=second)
    res.add(T("Avertissement : N(μ, σ) ou N(μ, σ²) ?"), note(msg), warn=True)


def _dist_params(kind, text):
    """Parameters from "(10, 0.5)", "n = 10, p = 0.5", "de paramètres 10 et 0.5", "mean 100 sd 15"…"""
    named = {}
    if kind == "normal":
        pair = _normal_pair(text)
        if pair:
            return list(pair[:2])
        for val in re.findall(r"(?<![A-Za-zÀ-ÿ])" + _VAR_NAME + r"\s*(?:=|:|of)?\s*(" + _NUM + ")", text, re.I):
            named["sigma"] = sp.sqrt(_exact(val))
        text = re.sub(r"(?<![A-Za-zÀ-ÿ])" + _VAR_NAME + r"\s*(?:=|:|of)?\s*" + _NUM, " ", text, flags=re.I)
    for key, val in re.findall(r"(?<![A-Za-zÀ-ÿ])(n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|rate|taux|[eé]cart[- ]type|"
                               r"esp[eé]rance)\s*(?:=|:)?\s*(" + _NUM + ")", text, re.I):
        key = {"μ": "mu", "mean": "mu", "moyenne": "mu", "espérance": "mu", "esperance": "mu", "σ": "sigma",
               "sd": "sigma", "std": "sigma", "λ": "lambda", "rate": "lambda", "taux": "lambda"}.get(key.lower(), key.lower())
        if key.startswith(("écart", "ecart")):
            key = "sigma"
        named[key] = _exact(val)
    order = {"binomial": ["n", "p"], "normal": ["mu", "sigma"], "poisson": ["lambda"], "exponential": ["lambda"],
             "uniform": ["a", "b"], "geometric": ["p"]}[kind]
    if all(k in named for k in order):
        return [named[k] for k in order]
    inner = re.search(r"\(([^()]*)\)", text)
    raw = split_top(inner.group(1), (",", ";")) if inner else re.findall(_NUM, text)
    if len(raw) == _DIST_ARITY[kind]:
        return [_exact(r) for r in raw]
    if kind == "normal" and not raw:
        return [S.Zero, S.One]          # « loi normale » alone: the standard normal distribution
    raise ParseError(T("Précisez les paramètres de la loi, par ex. « X ~ B(10, 0.5) »."))


def _make_dist(kind, params, name):
    import sympy.stats as ss
    if not all(getattr(v, "is_number", False) and v.is_real for v in params):
        raise ParseError(T("Paramètres invalides pour cette loi."))
    if kind == "binomial":
        n, p = params
        if not (n.is_Integer and n > 0 and 0 <= p <= 1):
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Binomial(name, n, p), rf"\mathcal{{B}}\left({tex(n)},\, {tex(p)}\right)", f"B({n}, {p})"
    if kind == "normal":
        mu, sigma = params
        if not sigma > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return (ss.Normal(name, mu, sigma), rf"\mathcal{{N}}\left(\mu = {tex(mu)},\; \sigma = {tex(sigma)}\right)",
                f"N(μ = {mu}, σ = {sigma})")
    if kind == "poisson":
        (lam,) = params
        if not lam > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Poisson(name, lam), rf"\mathcal{{P}}\left({tex(lam)}\right)", f"Poisson({lam})"
    if kind == "exponential":
        (lam,) = params
        if not lam > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Exponential(name, lam), rf"\mathcal{{E}}\left({tex(lam)}\right)", f"Exp({lam})"
    if kind == "uniform":
        a, b = params
        if not a < b:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Uniform(name, a, b), rf"\mathcal{{U}}\left(\left[{tex(a)},\, {tex(b)}\right]\right)", f"U([{a}, {b}])"
    (p,) = params
    if not 0 < p <= 1:
        raise ParseError(T("Paramètres invalides pour cette loi."))
    return ss.Geometric(name, p), rf"\mathcal{{G}}\left({tex(p)}\right)", f"G({p})"


def _event(text, X, name):
    """'X <= 3', '2 < X < 5', 'X = 3' -> SymPy condition on the random variable X."""
    t = text.replace("≤", "<=").replace("≥", ">=").replace("==", "=")
    sym = Symbol(name)
    m = re.fullmatch(r"\s*(.+?)\s*(<=|<)\s*" + name + r"\s*(<=|<)\s*(.+?)\s*", t)
    if m:
        lo, hi = (_exact(m.group(k)) for k in (1, 4))
        cond = sp.And(sp.Le(lo, sym) if m.group(2) == "<=" else sp.Lt(lo, sym),
                      sp.Le(sym, hi) if m.group(3) == "<=" else sp.Lt(sym, hi))
        ops = {"<=": r"\leq", "<": "<"}
        shown_lo, shown_hi = (tex(parse_math(m.group(k))) for k in (1, 4))
        return cond.xreplace({sym: X}), f"{shown_lo} {ops[m.group(2)]} {name} {ops[m.group(3)]} {shown_hi}"
    else:
        rel = split_relation(t)
        if not rel:
            raise ParseError(T("Événement non compris : « %(e)s ».", e=text))
        cond = make_relation(parse_math(rel[0], local={name: sym}), rel[1], parse_math(rel[2], local={name: sym}))
    if cond.free_symbols != {sym}:
        raise ParseError(T("Événement non compris : « %(e)s ».", e=text))
    shown = tex(cond)
    cond = cond.xreplace({f: sp.nsimplify(f, rational=True) for f in cond.atoms(sp.Float)})
    return cond.xreplace({sym: X}), shown


def handle_probability(q, res):
    """X ~ B(10, 0.5), P(X = 3) · P(X < 1.96) pour X ~ N(0, 1) · loi de Poisson de paramètre 3, P(X >= 2)…"""
    # « X suit une loi normale N(10, 4) », "a normal distribution N(10, 4)": the law's letter repeats its name
    q = re.sub(r"\b((?:loi\s+)?(?:normale|binomiale|de\s+poisson|exponentielle|g[ée]om[ée]trique|uniforme)|"
               r"(?:normal|binomial|poisson|exponential|geometric|uniform)(?:\s+distribution)?)\s+(?:[A-Z]|𝒩|Exp)\s*(?=\(\s*-?\d[^()]*\))",
               r"\1", q, flags=re.I)
    m = re.search(r"\b([A-Z])\s*(?:~|∼|suit(?:\s+une)?(?:\s+la)?(?:\s+loi)?|follows(?:\s+a)?)\s*(" + _DIST_WORDS
                  + r")\s*(\([^()]*\))", q, re.I)
    if m:
        name, kind, ptext, rest = m.group(1), _dist_kind(m.group(2)), m.group(3), q[:m.start()] + q[m.end():]
    else:
        m = re.search(r"(?:^|\s)(" + _DIST_WORDS + r")(?=\s|\(|$)((?:\s*(?:\([^()]*\)|de\s+param[eè]tres?|with|"
                      r"avec|parameters?|param[eè]tre|et|and|,|de|du|d['’]|of|sur|on|over|rate|taux|"
                      r"\[\s*" + _NUM + r"\s*[,;]\s*" + _NUM + r"\s*\]|(?:n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|"
                      r"rate|taux|[eé]cart[- ]type|esp[eé]rance|variance|σ\s*²|sigma\s*²)\s*(?:=|:|of)?\s*" + _NUM + r"|" + _NUM + r"))*)", q, re.I)
        if not m or len(m.group(1)) < 3 or not (re.search(r"\b(?:loi|distribution)\b", q, re.I)
                                                 or re.search(r"(?<![A-Za-z])P\s*\(\s*[A-Z]\b", q)):
            return False
        name, kind, ptext, rest = "X", _dist_kind(m.group(1)), m.group(2), q[:m.start()] + q[m.end():]
    if kind is None:
        return False
    # « approximation normale d'une binomiale », « quantile à 95 % de la loi normale »: other questions, left to later handlers
    if re.search(r"approximation|approximat|\bquantiles?\b|\bfractiles?\b|percentiles?|centiles?|inverse\s+(?:cdf|normal)|"
                 r"valeur\s+critique|critical\s+value", q, re.I):
        return False
    X, dist_tex, dist_txt = _make_dist(kind, _dist_params(kind, ptext), name)
    ev = re.search(r"P\s*\(([^()]*)\)", rest)
    event = _event(ev.group(1), X, name) if ev else None
    shown = rf"{name} \sim {dist_tex}"
    if event:
        shown += rf",\quad P\left({event[1]}\right)"
    res.interpretation(shown, f"{name} ~ {dist_txt}" + (f", P({ev.group(1).strip()})" if ev else ""))
    import sympy.stats as ss
    pair = _normal_pair(ptext) if kind == "normal" else None
    if pair:                # N(10, 4): σ = 4 here, but N(μ, σ²) is the usual notation in textbooks
        mu_text = re.split(r"[,;]", re.search(r"\(([^()]*)", ptext).group(1))[0].strip()
        mu_text = re.sub(r"^" + _MU_NAME + r"\s*(?:=|:)\s*", "", mu_text, flags=re.I)

        def alternative(sig):
            if not event:
                return None
            v = ss.P(event[0].xreplace({X: ss.Normal(name, pair[0], sig)}))
            return f"P({ev.group(1).strip()}) ≈ {num_str(sp.N(v, 12), 4)[0]}"
        _normal_convention(res, mu_text, pair[1], pair[2], pair[3], alternative if event else None)
    if event:
        def prob():
            v = sp.simplify(ss.P(event[0]))
            if v.has(sp.erfc):
                v = sp.simplify(v.rewrite(sp.erf))
            return eq_item(rf"P\left({event[1]}\right)", v, label=f"P({ev.group(1).strip()})")
        res.pod(T("Probabilité"), prob, budget=8, primary=True)
    res.pod(T("Espérance et variance"), lambda: [
        eq_item(Symbol(rf"E({name})"), sp.simplify(ss.E(X))),
        eq_item(Symbol(rf"V({name})"), sp.simplify(ss.variance(X))),
        eq_item(rf"\sigma({name})", sp.simplify(ss.std(X)), label=f"σ({name})")], budget=6, primary=not event)
    res.pod(T("Loi de probabilité"), lambda: _dist_plot(kind, X, name), budget=6)
    return True


def _dist_plot(kind, X, name):
    import sympy.stats as ss
    if kind in ("binomial", "poisson", "geometric"):
        mean, sd = float(ss.E(X)), float(sp.sqrt(ss.variance(X)))
        lo = 0 if kind != "geometric" else 1
        hi = int(X.pspace.distribution.n) if kind == "binomial" else int(mean + 4 * sd + 3)
        lo = max(lo, int(mean - 4 * sd) - 1) if kind != "geometric" else lo
        hi = min(hi, lo + 80)
        ks = list(range(lo, hi + 1))
        pmf = ss.density(X)
        ys = [float(pmf(k)) for k in ks]
        label = rf"P({name} = k)"
        return {"type": "points", "stems": True, "xlabel": "k", "xrange": [lo - 0.5, hi + 0.5], "aria": label,
                "x": ks, "series": [{"label": label, "y": ys}], "yrange": [0, max(ys) * 1.1 or 1]}
    t = Symbol("x")
    pdf = ss.density(X)(t)
    if kind == "normal":
        mu, sd = float(ss.E(X)), float(ss.std(X))
        xr = (mu - 4 * sd, mu + 4 * sd)
    elif kind == "exponential":
        xr = (0.0, 5 * float(ss.E(X)))
    else:
        a, b = (float(v) for v in X.pspace.distribution.args)
        xr = (a - 0.25 * (b - a), b + 0.25 * (b - a))
    return plotting.line_plot(t, [(rf"f_{{{name}}}(x)", pdf)], xrange=xr)


# ================================================================== counting

def handle_counting(q, res):
    pats = [
        (r"^(\d+)\s+choose\s+(\d+)$", "C", (1, 2)),
        (r"^(\d+)\s+parmi\s+(?:les\s+)?(\d+)$", "C", (2, 1)),
        (LEAD + r"(?:nombre\s+de\s+|number\s+of\s+)?(?:combinaisons?|combinations?)\s+(?:de\s+|of\s+)?(\d+)\s+"
         r"(?:parmi|among|from|of|out\s+of)\s+(\d+)(?:\s+\w+)?$", "C", (2, 1)),
        (LEAD + r"(?:nombre\s+d['’]\s*|number\s+of\s+)?(?:arrangements?|permutations?)\s+(?:de\s+|of\s+)?(\d+)\s+"
         r"(?:parmi|among|from|of|out\s+of)\s+(\d+)(?:\s+\w+)?$", "A", (2, 1)),
        (LEAD + r"(?:nombre\s+de\s+|number\s+of\s+)?permutations?\s+(?:de\s+|of\s+)?(\d+)"
         r"(?:\s+(?:[eé]l[eé]ments|objets|objects|elements|items|personnes|people))?$", "P", (1,)),
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+de\s+|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+"
         r"(?:de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+|"
         r"in\s+how\s+many\s+ways\s+can\s+(?:you|we|one)\s+)(?:choisir|s[eé]lectionner|tirer|prendre|choose|select|pick|draw)\s+"
         r"(\d+)\s+(?:[\w-]+\s+)?(?:parmi|among|from|out\s+of|of)\s+(\d+)(?:\s+[\w-]+)?$", "C", (2, 1)),
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*|nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+de\s+|"
         r"combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+(?:d['’]\s*|de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|"
         r"how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+|in\s+how\s+many\s+ways\s+can\s+(?:you|we|one)\s+)"
         r"(?:arranger|ordonner|ranger|classer|placer|asseoir|aligner|arrange|order|line\s+up|seat|permute)\s+(\d+)"
         r"(?:\s+[\w-]+)?$", "P", (1,)),
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+"
         r"(?:d['’]\s*|de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+)"
         r"(?:arranger|ordonner|ranger|classer|placer|arrange|order|seat)\s+(\d+)\s+(?:[\w-]+\s+)?(?:parmi|among|from|out\s+of|of)\s+"
         r"(\d+)(?:\s+[\w-]+)?$", "A", (1, 2)),
    ]
    for pat, kind, idx in pats:
        m = re.match(pat, q, re.I)
        if not m:
            continue
        nums = [int(m.group(i)) for i in idx]
        if max(nums) > 10**5:
            raise ParseError(T("Nombre trop grand."))
        if kind == "P":
            (n,) = nums
            res.interpretation(rf"{n}!", f"{n}!")
            res.add(T("Résultat"), item(sp.factorial(n)), primary=True)
            return True
        n, k = nums
        if k > n:
            value = S.Zero
        elif kind == "C":
            value = sp.binomial(n, k)
        else:
            value = sp.factorial(n) / sp.factorial(n - k)
        if kind == "C":
            res.interpretation(rf"\binom{{{n}}}{{{k}}}", f"C({n}, {k})")
            formula = rf"\binom{{{n}}}{{{k}}} = \frac{{{n}!}}{{{k}!\,{n - k}!}}" if k <= n else None
            formula_text = f"C({n}, {k}) = {n}! / ({k}! {n - k}!)"
        else:
            res.interpretation(rf"A_{{{n}}}^{{{k}}}", f"A({n}, {k})")
            formula = rf"A_{{{n}}}^{{{k}}} = \frac{{{n}!}}{{{n - k}!}}" if k <= n else None
            formula_text = f"A({n}, {k}) = {n}! / {n - k}!"
        res.add(T("Résultat"), item(value), primary=True)
        if formula:
            res.add(T("Formule"), item(latex=formula + f" = {tex(value)}", text=f"{formula_text} = {txt(value)}"))
        return True
    ma = re.match(r"^(?:how\s+many\s+(?:ways|different\s+ways)\s+(?:are\s+there\s+|can\s+you\s+|can\s+one\s+)?(?:to\s+)?"
                  r"(?:arrange|permute|order|rearrange)|(?:le\s+)?nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*(?:arranger|ordonner|"
                  r"permuter)|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+(?:peut-on\s+|de\s+)?(?:arranger|ordonner|permuter)|"
                  r"(?:le\s+)?nombre\s+de\s+permutations\s+(?:des|of\s+the))\s+(?:the\s+|les\s+)?(?:letters|lettres)\s+"
                  r"(?:of|in|de|du\s+mot)\s+(?:the\s+word\s+)?(\S+)\s*\??$", q, re.I)
    if ma:
        q = f"anagrammes de {ma.group(1)}"
    m = re.match(LEAD + r"(?:nombre\s+d['’]\s*|number\s+of\s+)?(?:anagrammes?|anagrams?)\s+(?:de\s+|du\s+mot\s+|of\s+)?"
                 r"[«\"“]?\s*([^\s«»\"“”]+)\s*[»\"”]?$", q, re.I)
    if m:
        word = m.group(1).lower()
        counts = {}
        for c in word:
            counts[c] = counts.get(c, 0) + 1
        value = sp.factorial(len(word))
        for c in counts.values():
            value /= sp.factorial(c)
        res.interpretation(r"\text{" + word + "}", word)
        res.add(T("Résultat"), item(value), primary=True)
        den = r"\,".join(f"{c}!" for c in counts.values() if c > 1)
        den_text = " ".join(f"{c}!" for c in counts.values() if c > 1)
        res.add(T("Formule"), item(latex=rf"\frac{{{len(word)}!}}{{{den or '1'}}} = {tex(value)}",
                                   text=f"{len(word)}! / ({den_text}) = {txt(value)}" if den_text else
                                   f"{len(word)}! = {txt(value)}"))
        return True
    return False


# ================================================================== dice

_DICE_WORDS = r"(?:dés|dice|die)\b"


def _dice_distribution(n, k):
    """Number of ways to reach each sum with n dice of k faces."""
    ways = {0: 1}
    for _ in range(n):
        nxt = {}
        for s_, c in ways.items():
            for f in range(1, k + 1):
                nxt[s_ + f] = nxt.get(s_ + f, 0) + c
        ways = nxt
    return ways


def handle_dice(q, res):
    low = q.lower()
    w = r"(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|a|one|two|three|four|five|six|seven|eight|nine|ten)"
    # at least one six in n rolls
    m = re.search(r"(?:au\s+moins\s+un|at\s+least\s+one)\s+(\d|six|1|un|one)\s+(?:en\s+lan[cç]ant|en|in|sur|with|avec|"
                  r"(?:when\s+)?rolling)\s+" + w + r"\s+(?:lancers?|rolls?|jets?|throws?|d[ée]s|dice)", low)
    if m:
        n = _count(m.group(2))
        if not n or n > 1000:
            return False
        p = 1 - sp.Rational(5, 6) ** n
        res.interpretation(rf"P(\text{{{T('au moins un 6 en %(n)s lancers', n=n)}}})",
                           T("au moins un 6 en %(n)s lancers", n=n))
        res.add(T("Probabilité"), eq_item("P", p, label="P"), primary=True)
        res.add(T("Calcul"), item(latex=rf"1 - \left(\tfrac{{5}}{{6}}\right)^{{{n}}}", text=f"1 - (5/6)^{n}",
                                  caption=T("événement contraire : aucun 6")))
        return True
    m = re.search(r"\b(\d+)d(\d+)\b", low)
    if m:
        n, k = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(w + r"\s+" + _DICE_WORDS + r"(?:\s+(?:à|a|de|with|of)\s+(\d+)\s+(?:faces|sides|c[oô]t[eé]s))?", low)
        m2 = re.search(r"\bun\s+dé(?![\w-])|\b(?:a|one)\s+(?:fair\s+|six-sided\s+|6-sided\s+)?die\b", low)
        if m:
            n, k = _count(m.group(1)), int(m.group(2) or 6)
        elif m2:
            n, k = 1, 6
        else:
            return False
    if not n or not (1 <= n <= 30) or not (2 <= k <= 100):
        return False
    ways = _dice_distribution(n, k)
    total = k ** n
    cond = (re.search(r"(?:[eé]gale?\s+[aà]|equal\s+to|equals|=|de|of|is|vaut|soit)\s*(\d+)\s*(?:\?|$)", low)
            or re.search(r"(?:obtenir|faire|avoir|get(?:ting)?|roll(?:ing)?|throw(?:ing)?)\s+(?:une\s+somme\s+de\s+|"
                         r"un\s+total\s+de\s+|a\s+(?:sum|total)\s+of\s+|an?\s+)?(\d+)\b(?!\s*(?:dés|dice|faces|sides))", low)
            or re.search(r"(?:somme|sum|total)\s+(?:de\s+|of\s+|is\s+|=\s*|[eé]gale?\s+[aà]\s+)?(\d+)\b"
                         r"(?!\s*(?:dés|dice|faces|sides|d\d))", low))
    cmp_ = re.search(r"(au\s+moins|at\s+least|≥|>=|plus\s+de|more\s+than|sup[eé]rieure?\s+[aà]|greater\s+than|>|"
                     r"au\s+plus|at\s+most|≤|<=|moins\s+de|less\s+than|inf[eé]rieure?\s+[aà]|<)\s*(\d+)", low)
    name = f"{n}d{k}"
    label = T("somme de %(n)s dés à %(k)s faces", n=n, k=k) if n > 1 else T("un dé à %(k)s faces", k=k)
    test = None
    if cmp_:
        op, v = cmp_.group(1), int(cmp_.group(2))
        if re.match(r"au\s+moins|at\s+least|≥|>=", op):
            test, sym = (lambda s_: s_ >= v), (r"\ge", "≥")
        elif re.match(r"plus\s+de|more\s+than|sup|greater|>", op):
            test, sym = (lambda s_: s_ > v), (">", ">")
        elif re.match(r"au\s+plus|at\s+most|≤|<=", op):
            test, sym = (lambda s_: s_ <= v), (r"\le", "≤")
        else:
            test, sym = (lambda s_: s_ < v), ("<", "<")
    elif cond:
        v = int(cond.group(1))
        test, sym = (lambda s_: s_ == v), ("=", "=")
    S_ = "S" if n > 1 else "X"
    if test:
        hits = sum(c for s_, c in ways.items() if test(s_))
        p = sp.Rational(hits, total)
        res.interpretation(rf"P({S_} {sym[0]} {v}),\quad \text{{{label}}}", f"P({S_} {sym[1]} {v}), {label}")
        res.add(T("Probabilité"), eq_item("P", p, label="P"), primary=True)
        res.add(T("Dénombrement"), item(latex=rf"\frac{{{hits}}}{{{total}}}",
                                       text=f"{hits}/{total}", caption=T("issues favorables / issues possibles")))
    else:
        res.interpretation(rf"\text{{{label}}}", label)
    mean = sp.Rational(n * (k + 1), 2)
    var = sp.Rational(n * (k * k - 1), 12)
    res.add(T("Loi de la somme") if n > 1 else T("Loi"), [
        item(latex=rf"{S_} \in \{{{n}, \ldots, {n * k}\}}", text=f"{S_} ∈ {{{n}, …, {n * k}}}"),
        eq_item(rf"E({S_})", mean, label=f"E({S_})"),
        eq_item(rf"V({S_})", var, label=f"V({S_})")], primary=not test)
    if n * k - n <= 120:
        ks = sorted(ways)
        ys = [ways[s_] / total for s_ in ks]
        lbl = rf"P({S_} = s)"
        res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "s", "aria": lbl,
                                             "xrange": [ks[0] - 0.5, ks[-1] + 0.5], "x": ks,
                                             "series": [{"label": lbl, "y": ys}], "yrange": [0, max(ys) * 1.1]}})
        if n <= 3 and len(ks) <= 19:
            res.add(T("Probabilités"), [item(latex=rf"P({S_} = {s_}) = {tex(sp.Rational(ways[s_], total))}",
                                             text=f"P({S_} = {s_}) = {sp.Rational(ways[s_], total)}") for s_ in ks])
    return True


# ------------------------------------------------------------------ probability

_EVENT = r"([A-Z](?:\s*(?:∩|∪|\||et|ou|and|or|inter|union)\s*[A-Z])?|[A-Z]\s*(?:barre|bar|')?)"


def _event_key(e):
    e = re.sub(r"\s+", " ", e.strip())
    e = re.sub(r"\b(?:non|not)\s*([A-Z])\b|([A-Z])\u0304|\\bar\s*\{?([A-Z])\}?|([A-Z])\s*barre", lambda m_: "¬" + next(g for g in m_.groups() if g), e)
    e = e.replace("Ā", "¬A").replace("B̄", "¬B")
    e = re.sub(r"\s*(?:∩|\bet\b|\band\b|\binter\b)\s*", "∩", e)
    e = re.sub(r"\s*(?:∪|\bou\b|\bor\b|\bunion\b)\s*", "∪", e)
    e = re.sub(r"\s*\|\s*", "|", e)
    return e.replace(" ", "")


def _tree_num(v):
    """A branch weight: a short decimal when it terminates (0.3, 0.125), a fraction otherwise (1/3)."""
    v = sp.nsimplify(v)
    if v.is_Rational and (v * 10 ** 6).is_Integer:
        from decimal import Decimal
        return format((Decimal(int(v.p)) / Decimal(int(v.q))).normalize(), "f")
    return tex(v)


def _prob_decimal(v):
    """' = 0.41' after 41/100, ' ≈ 0.658537' after 27/41, nothing after an integer: (latex, text)."""
    if v.is_Integer:
        return "", ""
    if (v * 10 ** 6).is_Integer:
        return f" = {_tree_num(v)}", f" = {_tree_num(v)}"
    return rf" \approx {num_str(v, 6)[0]}", f" ≈ {num_str(v, 6)[0]}"


def _tree_txt(v):
    """Plain-text twin of _tree_num."""
    v = sp.nsimplify(v)
    return _tree_num(v) if v.is_Rational and (v * 10 ** 6).is_Integer else txt(v)


def _ev_tex(key):
    """LaTeX of an event named by _event_key: '¬A∩B' gives Ā ∩ B."""
    key = re.sub(r"¬(\w+)", r"\\bar{\1}", key)
    return key.replace("∩", r" \cap ").replace("∪", r" \cup ").replace("|", r" \mid ")


def _event_holds(key, atoms):
    """Whether the event ``key`` (∪ of ∩ of literals, ¬ allowed) holds for the outcome ``atoms`` (name -> bool)."""
    def lit(t):
        neg = t.startswith("¬")
        v = atoms.get(t.lstrip("¬"))
        return None if v is None else v != neg
    vals = [[lit(t) for t in part.split("∩")] for part in key.split("∪")]
    if any(v is None for part in vals for v in part):
        return False
    return any(all(part) for part in vals)


def _two_event_tree(A, B, pA, pBA, pBnA, target):
    """The weighted tree A / Ā, then B / B̄; the leaves that make up the target event (or its condition) are marked."""
    cond = target.split("|")[1] if "|" in target else target
    kids = []
    for a_in, first, p1, pb in ((True, A, pA, pBA), (False, rf"\bar{{{A}}}", 1 - pA, pBnA)):
        sub = []
        for b_in, second, p2 in ((True, B, pb), (False, rf"\bar{{{B}}}", 1 - pb)):
            sub.append({"label": second, "plabel": _tree_num(p2), "hl": _event_holds(cond, {A: a_in, B: b_in}),
                        "llabel": rf"P({first} \cap {second}) = {_tree_num(p1 * p2)}"})
        kids.append({"label": first, "plabel": _tree_num(p1), "hl": any(c["hl"] for c in sub), "children": sub})
    return {"type": "tree", "aria": T("Arbre pondéré"), "root": {"children": kids}}


def _partition_probability(known, target, res, tree):
    """P(D) by total probability over a partition A1, …, An given P(Ai) and P(D|Ai), Bayes P(Ai|D), and the tree."""
    conds = {}
    for key, v in known.items():
        m_ = re.fullmatch(r"(¬?\w+)\|(\w+)", key)
        if m_:
            conds.setdefault(m_.group(1), {})[m_.group(2)] = v
    if not conds:
        return False
    D, given = max(conds.items(), key=lambda kv: len(kv[1]))
    if len(given) < 2:
        return False
    if D.startswith("¬"):                                   # P(D̄|Ai) given: work with D
        D, given = D[1:], {a: 1 - v for a, v in given.items()}
    parts = sorted(given, key=lambda a: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", a)])
    prior = {a: known[a] for a in parts if a in known}
    missing = [a for a in parts if a not in prior]
    if len(missing) > 1:
        return False
    if missing:
        prior[missing[0]] = 1 - sum(prior.values(), S.Zero)
    if sum(prior.values(), S.Zero) != 1 or any(not (0 <= v <= 1) for v in list(prior.values()) + list(given.values())):
        return False
    pD = sum((prior[a] * given[a] for a in parts), S.Zero)
    terms_tex = " + ".join(rf"{_tree_num(prior[a])} \times {_tree_num(given[a])}" for a in parts)
    total_item = [item(latex=rf"P({D}) = " + " + ".join(rf"P({a})\,P({D} \mid {a})" for a in parts),
                       text=f"P({D}) = " + " + ".join(f"P({a}) P({D}|{a})" for a in parts), caption=T("probabilités totales")),
                  item(latex=rf"\phantom{{P({D})}} = {terms_tex} = {_tree_num(pD)}", text=f"P({D}) = {txt(pD)}")]
    m_ = re.fullmatch(r"(\w+)\|(¬?)(\w+)", target) or re.fullmatch(r"(\w+)∩(¬?)(\w+)", target)
    swap = re.fullmatch(r"(¬?)(\w+)∩(\w+)", target)
    steps = list(total_item)
    if target in (D, f"¬{D}"):
        v = pD if target == D else 1 - pD
        if target != D:
            steps.append(item(latex=rf"P(\bar{{{D}}}) = 1 - P({D}) = {_tree_num(v)}", text=f"P(¬{D}) = 1 - P({D}) = {txt(v)}"))
        hl = lambda a, d_in: d_in == (target == D)
    elif m_ and m_.group(1) in parts and m_.group(3) == D:
        a, neg = m_.group(1), m_.group(2) == "¬"
        joint = prior[a] * (1 - given[a] if neg else given[a])
        dl = rf"\bar{{{D}}}" if neg else D
        if "|" in target:
            den = 1 - pD if neg else pD
            if den == 0:
                raise ParseError(T("Données insuffisantes pour calculer P(%(t)s).", t=target))
            v = joint / den
            steps.append(item(latex=rf"P({a} \mid {dl}) = \frac{{P({a} \cap {dl})}}{{P({dl})}} = \frac{{{_tree_num(joint)}}}{{{_tree_num(den)}}} = {tex(v)}",
                              text=f"P({a}|{'¬' if neg else ''}{D}) = P({a} ∩ {'¬' if neg else ''}{D}) / P({'¬' if neg else ''}{D}) = {txt(v)}"))
            hl = lambda a_, d_in: d_in != neg
        else:
            v = joint
            steps = [item(latex=rf"P({a} \cap {dl}) = P({a})\,P({dl} \mid {a}) = {_tree_num(v)}", text=f"P({a} ∩ {dl}) = {txt(v)}")]
            hl = lambda a_, d_in: a_ == a and d_in != neg
    elif swap and swap.group(3) in parts and swap.group(2) == D:
        return _partition_probability(known, f"{swap.group(3)}∩{swap.group(1)}{D}", res, tree)
    elif target in parts:
        v = prior[target]
        hl = lambda a_, d_in: a_ == target
    else:
        return False
    res.interpretation(rf"P({_ev_tex(target)})", f"P({target})")
    dec_l, dec_t = _prob_decimal(v)
    res.add(T("Résultat"), item(latex=rf"P({_ev_tex(target)}) = {tex(v)}{dec_l}", text=f"P({target}) = {txt(v)}{dec_t}"), primary=True)
    res.add(T("Calcul"), steps)
    res.add(T("Méthode"), note(T("Formule des probabilités totales sur la partition %(p)s, puis formule de Bayes pour inverser le conditionnement.",
                                 p=", ".join(parts)) if "|" in target else
                               T("Formule des probabilités totales sur la partition %(p)s.", p=", ".join(parts))))
    kids = []
    for a in parts:
        sub = [{"label": D, "plabel": _tree_num(given[a]), "hl": hl(a, True),
                "llabel": rf"P({a} \cap {D}) = {_tree_num(prior[a] * given[a])}"},
               {"label": rf"\bar{{{D}}}", "plabel": _tree_num(1 - given[a]), "hl": hl(a, False),
                "llabel": rf"P({a} \cap \bar{{{D}}}) = {_tree_num(prior[a] * (1 - given[a]))}"}]
        kids.append({"label": a, "plabel": _tree_num(prior[a]), "hl": sub[0]["hl"] or sub[1]["hl"], "children": sub})
    res.add(T("Arbre pondéré"), {"type": "tree", "aria": T("Arbre pondéré"), "root": {"children": kids}})
    return True


_STAT_NUM = r"(-?\d+(?:\.\d+)?)"


def handle_p_value(q, res):
    """p-value of a z, t (with its degrees of freedom) or χ² statistic."""
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    kinds = r"(z|t|χ\s*²|χ\s*\^?\s*2|chi\s*\^?\s*2|khi\s*\^?\s*2|khi[- ]deux|chi[- ]deux|chi[- ]squared?)"
    m = (re.match(r"^(?:la\s+)?(?:p[- ]valeur|valeur[- ]p|p[- ]value)\s+(?:pour|de|associ[ée]e\s+[aà])\s+(?:une?\s+)?(?:statistique\s+(?:de\s+test\s+)?|score\s+)?"
                  + kinds + r"\s*=\s*" + _STAT_NUM + r"(?:\s*(?:,|avec|et|pour)\s*(?:ddl\s*=\s*)?(\d+)\s*(?:degr[ée]s?\s+de\s+libert[ée]|ddl)?)?"
                  r"(?:\s*,?\s*(?:test\s+)?(bilat[ée]ral|unilat[ée]ral(?:\s+[aà]\s+(?:droite|gauche))?))?$", low)
         or re.match(r"^(?:the\s+)?p[- ]value\s+(?:for|of)\s+(?:a\s+)?" + kinds + r"\s*(?:score|statistic)?\s*(?:=|of)\s*" + _STAT_NUM
                     + r"(?:\s*(?:,|with|and)\s*(?:df\s*=\s*)?(\d+)\s*(?:degrees\s+of\s+freedom|df)?)?"
                       r"(?:\s*,?\s*(two[- ]sided|two[- ]tailed|one[- ]sided|one[- ]tailed|right[- ]tailed|left[- ]tailed))?$", low))
    if not m:
        return False
    from scipy import stats as sst
    kind = "z" if m.group(1) == "z" else "t" if m.group(1) == "t" else "chi2"
    v, df = float(m.group(2)), int(m.group(3)) if m.group(3) else None
    side = (m.group(4) or "").replace("é", "e")
    if kind != "z" and not df:
        raise ParseError(T("Précisez le nombre de degrés de liberté, par ex. « p-valeur pour t = 2,1 avec 10 degrés de liberté »."))
    law = sst.norm() if kind == "z" else sst.t(df) if kind == "t" else sst.chi2(df)
    sym = {"z": "Z", "t": "T", "chi2": r"\chi^2"}[kind]
    sym_t = {"z": "Z", "t": "T", "chi2": "χ²"}[kind]
    law_tex = {"z": r"Z \sim \mathcal{N}(0, 1)", "t": rf"T \sim t({df})", "chi2": rf"\chi^2 \sim \chi^2({df})"}[kind]
    law_txt = {"z": "Z ~ N(0, 1)", "t": f"T ~ t({df})", "chi2": f"χ² ~ χ²({df})"}[kind]
    vs = f"{v:g}"
    res.interpretation(rf"{'z' if kind == 'z' else kind if kind == 't' else r'\chi^2'} = {vs},\quad {law_tex}", f"{sym_t.lower() if kind != 'chi2' else 'χ²'} = {vs}, {law_txt}")
    right, left = float(law.sf(v)), float(law.cdf(v))
    two = float(2 * law.sf(abs(v))) if kind != "chi2" else None
    rows = []
    if kind == "chi2":
        rows.append(item(latex=rf"p = P({sym} \geq {vs}) \approx {right:.6g}", text=f"p = P({sym_t} ≥ {vs}) ≈ {right:.6g}", caption=T("test unilatéral à droite")))
    else:
        chosen = "two" if not side or side.startswith(("bilat", "two")) else "left" if ("gauche" in side or "left" in side) else "right"
        entries = {"two": (rf"P(|{sym}| \geq {abs(v):g})", f"P(|{sym_t}| ≥ {abs(v):g})", two, T("test bilatéral")),
                   "right": (rf"P({sym} \geq {vs})", f"P({sym_t} ≥ {vs})", right, T("test unilatéral à droite")),
                   "left": (rf"P({sym} \leq {vs})", f"P({sym_t} ≤ {vs})", left, T("test unilatéral à gauche"))}
        for key in [chosen] + [k for k in ("two", "right", "left") if k != chosen]:
            lt, tt, val, cap = entries[key]
            pre = "p = " if key == chosen else ""
            rows.append(item(latex=rf"{pre}{lt} \approx {val:.6g}", text=f"{pre}{tt} ≈ {val:.6g}", caption=cap))
    res.add(T("p-valeur"), rows, primary=True)
    p_main = right if kind == "chi2" else (two if (not side or side.startswith(("bilat", "two"))) else (left if ("gauche" in side or "left" in side) else right))
    res.add(T("Décision"), [note(T("Au seuil de 5 % : on rejette H₀ (p < 0,05).") if p_main < 0.05 else T("Au seuil de 5 % : on ne rejette pas H₀ (p ≥ 0,05).")),
                            note(T("Au seuil de 1 % : on rejette H₀ (p < 0,01).") if p_main < 0.01 else T("Au seuil de 1 % : on ne rejette pas H₀ (p ≥ 0,01)."))])
    crit = {"z": (sst.norm.ppf(0.975), sst.norm.ppf(0.995)), "t": (sst.t.ppf(0.975, df or 1), sst.t.ppf(0.995, df or 1)),
            "chi2": (sst.chi2.ppf(0.95, df or 1), sst.chi2.ppf(0.99, df or 1))}[kind]
    res.add(T("Valeurs critiques"), item(latex=(rf"{'|' + sym + '|' if kind != 'chi2' else sym}_{{5\%}} \approx {crit[0]:.4g},\quad "
                                                rf"{'|' + sym + '|' if kind != 'chi2' else sym}_{{1\%}} \approx {crit[1]:.4g}"),
                                         text=f"5 % : {crit[0]:.4g} ; 1 % : {crit[1]:.4g}",
                                         caption=T("test bilatéral") if kind != "chi2" else T("test unilatéral à droite")))
    return True


def handle_probability_extras(q, res):
    low = q.lower().replace("’", "'")
    # Bayes' formula on its own
    if re.match(r"^(?:la\s+|the\s+)?(?:formule|th[eé]or[eè]me)\s+de\s+bayes$|^bayes(?:'s?)?\s+(?:formula|theorem|rule)$", low):
        res.interpretation(T(r"\text{formule de Bayes}"), T("formule de Bayes"))
        res.add(T("Formule de Bayes"), item(latex=r"P(A \mid B) = \frac{P(B \mid A)\,P(A)}{P(B)}", text="P(A|B) = P(B|A) P(A) / P(B)"),
                primary=True)
        res.add(T("Probabilités totales"), item(latex=r"P(B) = P(B \mid A)\,P(A) + P(B \mid \bar A)\,P(\bar A)",
                                                text="P(B) = P(B|A) P(A) + P(B|Ā) P(Ā)"))
        res.add(T("Probabilité conditionnelle"), item(latex=r"P(A \mid B) = \frac{P(A \cap B)}{P(B)}", text="P(A|B) = P(A∩B) / P(B)"))
        return True
    # P(target) with P(...) = value, ...; also « P(A) = 0,3, P(B) = 0,5, A et B indépendants, calculer P(A ∩ B) »
    q = re.sub(r"\bP_\{?([A-Z¬]+|non\s*[A-Z])\}?\s*\(([^()]+)\)", lambda m_: f"P({m_.group(2)}|{m_.group(1)})", q)   # P_A(B) = P(B|A)
    indep = bool(re.search(r"\bind[ée]pendants?\b|\bindependent\b", q, re.I))
    total = bool(re.search(r"probabilit[ée]s\s+totales|total\s+probability", q, re.I))
    tree = bool(re.search(r"\barbre\b|\btree\b", q, re.I))
    if re.search(r"\bP\s*\(", q) and (re.search(r"\b(?:avec|with|sachant(?:\s+que)?|given|si|if)\b", q, re.I) or indep or total or tree
                                       or re.search(r"\bP\s*\([^()=]+\)\s*=.*,.*\bP\s*\([^()=]+\)\s*$", q)):
        mt = re.match(r"^(?:(?:la\s+)?probabilit[eé]\s+(?:conditionnelle\s+)?|(?:the\s+)?(?:conditional\s+)?probability\s+)?"
                      r"P\s*\(([^()=]+)\)\s*(?:avec|with|sachant(?:\s+que)?|given|si|if)\s+(.+)$", q, re.I)
        if mt:
            target, given = _event_key(mt.group(1)), mt.group(2)
        else:
            asked = [m_ for m_ in re.finditer(r"\bP\s*\(([^()=]+)\)(?!\s*=)", q)]
            if asked:
                target, given = _event_key(asked[-1].group(1)), q[:asked[-1].start()] + q[asked[-1].end():]
            elif total or tree:
                conds = re.findall(r"P\s*\(\s*(\w+)\s*\|", q)
                if not conds:
                    return False
                target, given = conds[0].lstrip("¬"), q
            else:
                return False
        known = {}
        for k, v in re.findall(r"P\s*\(([^()=]+)\)\s*=\s*(\d*[.,]?\d+(?:\s*/\s*\d+)?\s*%?)", given):
            val = v.replace(",", ".").strip()
            known[_event_key(k)] = sp.nsimplify(parse_math(val.rstrip("%")) / (100 if val.endswith("%") else 1), rational=True)
        if not known:
            return False
        if _partition_probability(known, target, res, tree):
            return True
        A, B = "A", "B"
        names = sorted({c for key in list(known) + [target] for c in re.findall(r"[A-Z]", key)})
        if len(names) == 2:
            A, B = names
        alias = {f"{B}∩{A}": f"{A}∩{B}", f"{B}∪{A}": f"{A}∪{B}"}
        known = {alias.get(key, key): v for key, v in known.items()}
        target = alias.get(target, target)
        AB, AuB, AgB, BgA = f"{A}∩{B}", f"{A}∪{B}", f"{A}|{B}", f"{B}|{A}"
        BgnA, nA = f"{B}|¬{A}", f"¬{A}"
        k = dict(known)
        made = {}

        def put(key, val, latex, deps):
            if key not in k:
                k[key] = sp.nsimplify(val)
                made[key] = (item(latex=latex + f" = {tex(k[key])}", text=f"P({key}) = {txt(k[key])}"), deps)

        for _ in range(4):
            if A in k and nA not in k and BgnA in k:
                put(nA, 1 - k[A], rf"P(\bar {A}) = 1 - P({A})", (A,))
            if B not in k and BgA in k and A in k and BgnA in k:
                put(B, k[A] * k[BgA] + (1 - k[A]) * k[BgnA],
                    rf"P({B}) = P({A})\,P({B} \mid {A}) + P(\bar {A})\,P({B} \mid \bar {A})", (A, BgA, BgnA))
            if AB not in k and indep and A in k and B in k:
                put(AB, k[A] * k[B], rf"P({A} \cap {B}) = P({A})\,P({B})", (A, B))
            if AB not in k:
                if AgB in k and B in k:
                    put(AB, k[AgB] * k[B], rf"P({A} \cap {B}) = P({A} \mid {B})\,P({B})", (AgB, B))
                elif BgA in k and A in k:
                    put(AB, k[BgA] * k[A], rf"P({A} \cap {B}) = P({B} \mid {A})\,P({A})", (BgA, A))
                elif AuB in k and A in k and B in k:
                    put(AB, k[A] + k[B] - k[AuB], rf"P({A} \cap {B}) = P({A}) + P({B}) - P({A} \cup {B})", (A, B, AuB))
            if AB in k:
                if B not in k and AgB in k and k[AgB] != 0:
                    put(B, k[AB] / k[AgB], rf"P({B}) = \frac{{P({A} \cap {B})}}{{P({A} \mid {B})}}", (AB, AgB))
                if A not in k and BgA in k and k[BgA] != 0:
                    put(A, k[AB] / k[BgA], rf"P({A}) = \frac{{P({A} \cap {B})}}{{P({B} \mid {A})}}", (AB, BgA))
                if B in k and k[B] != 0:
                    put(AgB, k[AB] / k[B], rf"P({A} \mid {B}) = \frac{{P({A} \cap {B})}}{{P({B})}}", (AB, B))
                if A in k and k[A] != 0:
                    put(BgA, k[AB] / k[A], rf"P({B} \mid {A}) = \frac{{P({A} \cap {B})}}{{P({A})}}", (AB, A))
                if A in k and B in k:
                    put(AuB, k[A] + k[B] - k[AB], rf"P({A} \cup {B}) = P({A}) + P({B}) - P({A} \cap {B})", (A, B, AB))
            if target in k:
                break
        if target not in k:
            raise ParseError(T("Données insuffisantes pour calculer P(%(t)s).", t=target))
        # keep only the steps that lead to the target, in the order they were made
        needed, todo = set(), [target]
        while todo:
            key = todo.pop()
            if key in made and key not in needed:
                needed.add(key)
                todo.extend(made[key][1])
        steps = [made[key][0] for key in made if key in needed]
        res.interpretation(rf"P({target.replace('∩', r' \cap ').replace('∪', r' \cup ').replace('|', r' \mid ').replace('¬', r'\bar ')})",
                           f"P({target})")
        v = k[target]
        dec_l, dec_t = _prob_decimal(v)
        res.add(T("Résultat"), item(latex=rf"P({target.replace('∩', r' \cap ').replace('∪', r' \cup ').replace('|', r' \mid ').replace('¬', r'\bar ')}) = {tex(v)}"
                                          + dec_l, text=f"P({target}) = {v}{dec_t}"), primary=True)
        if steps:
            res.add(T("Calcul"), steps)
        # the weighted tree, when the data are conditional or a tree is asked for
        if tree or total or any("|" in key for key in known):
            pA = k[A] if A in k else (1 - k[nA] if nA in k else None)
            pBA = k[BgA] if BgA in k else (k[AB] / pA if AB in k and pA else None)
            pBnA = (k[BgnA] if BgnA in k else
                    (k[B] - k[AB]) / (1 - pA) if B in k and AB in k and pA is not None and pA != 1 else None)
            if all(v is not None and 0 <= v <= 1 for v in (pA, pBA, pBnA)):
                res.add(T("Arbre pondéré"), _two_event_tree(A, B, sp.nsimplify(pA), sp.nsimplify(pBA), sp.nsimplify(pBnA), target))
        if A in k and B in k and AB in k:
            indep = k[AB] == k[A] * k[B]
            res.add(T("Indépendance"), note(T("%(a)s et %(b)s sont indépendants : P(%(a)s ∩ %(b)s) = P(%(a)s) P(%(b)s).", a=A, b=B) if indep else
                                            T("%(a)s et %(b)s ne sont pas indépendants : P(%(a)s ∩ %(b)s) ≠ P(%(a)s) P(%(b)s).", a=A, b=B)))
        return True
    # girls / boys among children
    m = (re.match(r"^(?:la\s+)?probabilit[eé]\s+d'avoir\s+(?:exactement\s+)?(\d+)\s+(filles?|gar[cç]ons?)\s+(?:sur|parmi|pour)\s+(\d+)\s+enfants$", low)
         or re.match(r"^(?:the\s+)?probability\s+of\s+(?:having\s+)?(?:exactly\s+)?(\d+)\s+(girls?|boys?)\s+(?:in|among|out\s+of|with)\s+(\d+)\s+children$", low))
    if m:
        k_, n_ = int(m.group(1)), int(m.group(3))
        p = sp.binomial(n_, k_) / sp.Integer(2) ** n_
        res.interpretation(T(r"X \sim \mathcal{B}(%(n)s,\ 1/2),\ P(X = %(k)s)", n=n_, k=k_), f"X ~ B({n_}, 1/2), P(X = {k_})")
        res.add(T("Probabilité"), item(latex=rf"\binom{{{n_}}}{{{k_}}} \left(\frac{{1}}{{2}}\right)^{{{n_}}} = {tex(p)} \approx {num_str(p, 6)[0]}",
                                       text=f"{p} ≈ {num_str(p, 6)[0]}"), primary=True)
        res.add(T("Hypothèse"), note(T("Naissances indépendantes, fille et garçon équiprobables.")))
        return True
    # urn: drawing without replacement
    colors = (r"rouges?|bleues?|blanches?|noires?|vertes?|jaunes?|red|blue|white|black|green|yellow")
    if re.search(r"\burne\b|\burn\b|\bboules?\b|\bballs?\b", low) and re.search(colors, low):
        mdraw = re.search(r"(?:tire|tirer|tirage\s+de|draws?|drawing|pick(?:ing)?)\s+(\d+)", low)
        comp = re.search(r"(?:urne\s+(?:de|contenant|avec)|from|urn\s+(?:with|containing|of))\s+(.+?)(?:,|\s+probabilit|\s+what|$)", low)
        mwant = re.search(r"(?:probabilit[eé]\s+(?:de|d'avoir|d'obtenir|de\s+tirer)|probability\s+of(?:\s+getting|\s+drawing)?)\s+(\d+)\s+(" + colors + ")", low)
        if mwant is None:
            mwant = re.search(r"probability\s+of\s+(\d+)\s+(" + colors + r")\s+balls?", low)
        if not (mdraw and comp and mwant):
            return False
        stems = {"rouge": "r", "red": "r", "bleu": "b", "blue": "b", "blanc": "w", "white": "w", "noir": "k", "black": "k",
                 "vert": "g", "green": "g", "jaune": "y", "yellow": "y"}

        def norm(c):
            return next((v for k_, v in stems.items() if c.startswith(k_)), None)
        counts = {}
        for num, col in re.findall(r"(\d+)\s+(?:boules?\s+)?(" + colors + ")", comp.group(1)):
            counts[norm(col)] = int(num)
        if len(counts) < 2:
            return False
        want_col, want_k, draws = norm(mwant.group(2)), int(mwant.group(1)), int(mdraw.group(1))
        if want_col not in counts:
            return False
        N = sum(counts.values())
        K = counts[want_col]
        replace = bool(re.search(r"avec\s+remise|with\s+replacement", low))
        if replace:
            p = sp.binomial(draws, want_k) * sp.Rational(K, N) ** want_k * sp.Rational(N - K, N) ** (draws - want_k)
            formula = rf"\binom{{{draws}}}{{{want_k}}} \left(\frac{{{K}}}{{{N}}}\right)^{{{want_k}}} \left(\frac{{{N - K}}}{{{N}}}\right)^{{{draws - want_k}}}"
            model = T("Tirages avec remise : loi binomiale.")
        else:
            if draws > N:
                raise ParseError(T("On ne peut pas tirer plus de boules que l'urne n'en contient."))
            p = sp.binomial(K, want_k) * sp.binomial(N - K, draws - want_k) / sp.binomial(N, draws)
            formula = rf"\frac{{\binom{{{K}}}{{{want_k}}}\binom{{{N - K}}}{{{draws - want_k}}}}}{{\binom{{{N}}}{{{draws}}}}}"
            model = T("Tirages simultanés (sans remise) : loi hypergéométrique.")
        res.interpretation(T(r"\text{%(d)s tirages, %(n)s boules dont %(k)s de la couleur voulue}", d=draws, n=N, k=K),
                           T("%(d)s tirages, %(n)s boules dont %(k)s de la couleur voulue", d=draws, n=N, k=K))
        res.add(T("Probabilité"), item(latex=f"{formula} = {tex(p)} \\approx {num_str(p, 6)[0]}", text=f"{p} ≈ {num_str(p, 6)[0]}"),
                primary=True)
        res.add(T("Modèle"), note(model))
        return True
    # birthday problem
    m = (re.match(r"^(?:le\s+)?(?:paradoxe|probl[eè]me)\s+des\s+anniversaires\s*(?:avec|pour|de)?\s*(\d+)(?:\s+personnes)?$", low)
         or re.match(r"^(?:the\s+)?birthday\s+(?:problem|paradox)\s*(?:with|for)?\s*(\d+)(?:\s+people|\s+persons)?$", low)
         or re.match(r"^(?:la\s+)?probabilit[eé]\s+que\s+deux\s+personnes\s+(?:parmi|sur)\s+(\d+)\s+aient\s+(?:le\s+)?m[eê]me\s+anniversaire$", low)
         or re.match(r"^(?:la\s+)?probabilit[eé]\s+(?:que\s+deux\s+personnes\s+aient|qu'au\s+moins\s+deux\s+personnes\s+aient|d'avoir\s+deux\s+personnes\s+avec)\s+"
                     r"(?:le\s+)?m[eê]me\s+(?:date\s+d')?anniversaire\s+(?:parmi|sur|dans\s+un\s+groupe\s+de)\s+(\d+)(?:\s+personnes)?$", low)
         or re.match(r"^(?:the\s+)?probability\s+(?:that\s+)?(?:two|at\s+least\s+two)\s+(?:people|persons)\s+(?:share|have)\s+(?:the\s+same|a)\s+birthday\s+"
                     r"(?:among|in\s+a\s+group\s+of|out\s+of)\s+(\d+)(?:\s+people)?$", low))
    if m:
        n_ = int(m.group(1))
        if n_ > 365:
            p = sp.Integer(1)
        else:
            p = 1 - sp.ff(365, n_) / sp.Integer(365) ** n_
        res.interpretation(T(r"\text{%(n)s personnes, au moins deux le même jour}", n=n_), T("%(n)s personnes", n=n_))
        res.add(T("Probabilité"), item(latex=rf"1 - \frac{{365 \times 364 \times \cdots \times {366 - n_}}}{{365^{{{n_}}}}} \approx {num_str(p, 6)[0]}"
                                       if n_ <= 365 else "1",
                                       text=f"≈ {num_str(p, 6)[0]}"), primary=True)
        res.add(T("Hypothèse"), note(T("365 jours équiprobables, années non bissextiles.")))
        res.add(T("Repères"), note(T("Dès 23 personnes, la probabilité dépasse 1/2 ; avec 57 personnes, elle dépasse 99 %.")))
        return True
    # hypergeometric distribution
    m = re.match(r"^(?:la\s+)?(?:loi\s+hyperg[eé]om[eé]trique|hypergeometric(?:\s+distribution)?)\s*(.*)$", q, re.I)
    if m:
        args = dict((k.strip(), int(v)) for k, v in re.findall(r"\b(N|K|n|k)\s*=\s*(\d+)", m.group(1)))
        mt = re.search(r"P\s*\(\s*X\s*(=|<=|>=|<|>|≤|≥)\s*(\d+)\s*\)", m.group(1))
        if mt is None and "k" in args:           # « N = 20, K = 5, n = 4, k = 2 »: P(X = k)
            mt = re.match(r"(=)\s*(\d+)", f"= {args['k']}")
        if not {"N", "K", "n"} <= set(args):
            raise ParseError(T("Précisez N (population), K (succès) et n (tirages), par ex. « loi hypergéométrique N = 20, K = 5, n = 4 »."))
        N_, K_, n_ = args["N"], args["K"], args["n"]
        import sympy.stats as ss
        X = ss.Hypergeometric("X", N_, K_, n_)
        res.interpretation(rf"X \sim \mathcal{{H}}(N = {N_},\ K = {K_},\ n = {n_})", f"X ~ H({N_}, {K_}, {n_})")
        if mt:
            op = {"≤": "<=", "≥": ">="}.get(mt.group(1), mt.group(1))
            kv = int(mt.group(2))
            rel = {"=": sp.Eq, "<=": sp.Le, ">=": sp.Ge, "<": sp.Lt, ">": sp.Gt}[op](X, kv)
            pv = sp.simplify(ss.P(rel))
            op_tex = {"<=": r"\leq", ">=": r"\geq"}.get(op, op)
            res.add(T("Probabilité"), item(latex=rf"P(X {op_tex} {kv}) = {tex(pv)} \approx {num_str(pv, 6)[0]}",
                                           text=f"P(X {op} {kv}) = {pv} ≈ {num_str(pv, 6)[0]}"), primary=True)
        E, V = ss.E(X), sp.simplify(ss.variance(X))
        res.add(T("Espérance et variance"), [item(latex=rf"E(X) = n\frac{{K}}{{N}} = {tex(E)}", text=f"E(X) = {E}"),
                                             item(latex=f"V(X) = {tex(V)}", text=f"V(X) = {V}")])
        ks = list(range(max(0, n_ - (N_ - K_)), min(n_, K_) + 1))
        res.add(T("Distribution"), {"plot": _dots(ks, [ss.density(X)(k) for k in ks], "P(X = k)", T("Distribution"),
                                                  stems=True, xlabel="k")})
        return True
    # quantiles of the normal distribution
    m = (re.match(r"^(?:le\s+)?(?:quantile|fractile|centile|percentile)\s+(?:d'ordre\s+|à\s+|a\s+)?(\d+(?:[.,]\d+)?)\s*(%?)\s*(?:de\s+la\s+loi\s+normale"
                  r"(?:\s+centr[eé]e\s+r[eé]duite)?|de\s+N\s*\(\s*([^,]+),\s*([^)]+)\))?$", q, re.I)
         or re.match(r"^(?:the\s+)?(\d+(?:\.\d+)?)(?:st|nd|rd|th)?\s*(%?)\s*(?:percentile|quantile)\s+of\s+(?:the\s+|an?\s+)?(?:standard\s+)?normal"
                     r"(?:\s+distribution)?(?:\s+N\s*\(\s*([^,]+),\s*([^)]+)\)|\s+with\s+(?:a\s+)?mean\s+(?:of\s+)?(-?[\d.]+)\s*,?\s*(?:and\s+)?(?:a\s+)?"
                     r"(?:sd|standard\s+deviation|σ)\s+(?:of\s+)?([\d.]+))?$", q, re.I))
    if m:
        p = sp.nsimplify(m.group(1).replace(",", "."))
        if m.group(2) or p > 1:
            p = p / 100
        if not 0 < p < 1:
            raise ParseError(T("L'ordre du quantile doit être strictement entre 0 et 1."))
        g3 = m.group(3) or (m.group(5) if m.lastindex and m.lastindex >= 5 else None)
        g4 = m.group(4) or (m.group(6) if m.lastindex and m.lastindex >= 6 else None)
        mu = parse_math(re.sub(r"^" + _MU_NAME + r"\s*(?:=|:)\s*", "", g3.strip(), flags=re.I)) if g3 else S.Zero
        sigma, how = _normal_scale(g4) if g4 else (S.One, "sd")
        if m.group(4) is None:          # « with mean 100 and sd 15 »: named
            how = "sd"
        z = sp.sqrt(2) * sp.erfinv(2 * p - 1)
        zv = sp.N(z, 12)
        ps = f"{float(p):g}"            # the order as typed (0.95), not 19/20
        res.interpretation(rf"q_{{{ps}}},\quad X \sim \mathcal{{N}}({tex(mu)},\ {tex(sigma)}^2)", f"q({ps}), X ~ N({txt(mu)}, {txt(sigma)}²)")
        val = sp.N(mu + sigma * z, 12)
        if g4:
            _normal_convention(res, g3.strip(), sigma, how, g4.strip(),
                               lambda sig: "q ≈ " + num_str(sp.N(mu + sig * z, 12), 6)[0])
        res.add(T("Quantile"), item(latex=rf"q \approx {num_str(val, 8)[0]}", text=f"≈ {num_str(val, 8)[0]}",
                                    caption=T("P(X ≤ q) = %(p)s", p=ps)), primary=True)
        if mu != 0 or sigma != 1:
            res.add(T("Quantile de la loi normale centrée réduite"), item(latex=rf"z \approx {num_str(zv, 8)[0]},\quad q = \mu + \sigma z",
                                                                         text=f"z ≈ {num_str(zv, 8)[0]}"))
        if p in (sp.Rational(95, 100), sp.Rational(975, 1000)):
            res.add(T("Repère"), note(T("Intervalle bilatéral à 95 % : ±1,96 ; unilatéral à 95 % : 1,645.")))
        return True
    return False


# ================================================================== more counting, quantiles

def handle_counting_extras(q, res):
    low = q.lower().replace("’", "'").strip()
    # lattice paths
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+chemins\s+(?:monotones\s+)?(?:dans|sur)\s+(?:une\s+)?(?:grille|quadrillage)\s+(?:de\s+)?(\d+)\s*(?:[x×*]|par)\s*(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?(?:lattice\s+|monotone\s+)?paths\s+(?:in|on|through)\s+(?:an?\s+)?(\d+)\s*(?:[x×*]|by)\s*(\d+)\s+grid$", low))
    if m:
        a, b = _bounded_int(m.group(1), 0, 2000), _bounded_int(m.group(2), 0, 2000)
        v = sp.binomial(a + b, a)
        res.interpretation(rf"\binom{{{a} + {b}}}{{{a}}}", f"C({a + b}, {a})")
        res.add(T("Résultat"), item(latex=rf"\binom{{{a + b}}}{{{a}}} = {v}", text=f"C({a + b}, {a}) = {v}"), primary=True)
        res.add(T("Explication"), note(T("Un chemin du coin inférieur gauche au coin supérieur droit, en avançant seulement vers "
                                         "la droite ou vers le haut, compte %(a)s pas horizontaux et %(b)s pas verticaux : on "
                                         "choisit la position des pas horizontaux.", a=a, b=b)))
        return True
    # number of subsets of a set, cartesian product
    m = (re.match(r"^(?:le\s+)?nombre\s+(?:de\s+sous[- ]ensembles|de\s+parties)\s+(?:de|d'un\s+ensemble\s+[aà])\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+subsets\s+of\s+(.+)$", low))
    if m:
        arg = m.group(1).strip()
        mm = re.match(r"^\{(.*)\}$", arg)
        if mm:
            elems = [e.strip() for e in mm.group(1).split(",") if e.strip()]
            n = len(set(elems))
        else:
            mn = re.match(r"^(\d+)\s*(?:[eé]l[eé]ments|elements)?$", arg)
            if not mn:
                return False
            n = int(mn.group(1))
        if n > 10000:
            raise ParseError(T("Nombre trop grand."))
        res.interpretation(rf"\left|\mathcal{{P}}(E)\right| = 2^{{{n}}}", f"2^{n}")
        res.add(T("Résultat"), item(latex=rf"2^{{{n}}} = {2**n}", text=f"2^{n} = {2**n}"), primary=True)
        res.add(T("Explication"), note(T("Chaque élément est dans la partie ou n'y est pas : 2 choix par élément.")))
        return True
    m = (re.match(r"^(?:le\s+)?produit\s+cart[eé]sien\s+(?:de\s+)?\{(.*?)\}\s+(?:et|par|×|x)\s+\{(.*?)\}$", low)
         or re.match(r"^(?:the\s+)?cartesian\s+product\s+(?:of\s+)?\{(.*?)\}\s+(?:and|×|x)\s+\{(.*?)\}$", low)
         or re.match(r"^\{(.*?)\}\s*(?:×|\*)\s*\{(.*?)\}$", low))
    if m:
        A = [e.strip() for e in q[q.index("{") + 1:q.index("}")].split(",") if e.strip()]
        rest = q[q.index("}") + 1:]
        B = [e.strip() for e in rest[rest.index("{") + 1:rest.index("}")].split(",") if e.strip()]
        if len(A) * len(B) > 400:
            raise ParseError(T("Ensemble trop grand."))
        res.interpretation(r"\{" + ", ".join(A) + r"\} \times \{" + ", ".join(B) + r"\}", "{" + ", ".join(A) + "} × {" + ", ".join(B) + "}")
        pairs = [f"({a}, {b})" for a in A for b in B]
        res.add(T("Résultat"), item(latex=r"\{" + ", ".join(pairs) + r"\}", text="{" + ", ".join(pairs) + "}"), primary=True)
        res.add(T("Cardinal"), item(latex=f"{len(A)} \\times {len(B)} = {len(pairs)}", text=f"{len(A)} × {len(B)} = {len(pairs)}"))
        return True
    # multiplication table
    m = (re.match(r"^(?:la\s+)?table\s+(?:de\s+multiplication\s+)?(?:de|du)\s+(-?\d+)$", low)
         or re.match(r"^(?:la\s+)?table\s+de\s+multiplication\s+(-?\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:multiplication\s+table|times\s+table)\s+(?:of|for)\s+(-?\d+)$", low)
         or re.match(r"^(?:the\s+)?(-?\d+)\s+times\s+table$", low))
    if m:
        n = _bounded_int(m.group(1).lstrip("-"), 0, 10**6) * (-1 if m.group(1).startswith("-") else 1)
        res.interpretation(rf"{n} \times k,\quad k = 1, \ldots, 10", f"{n} × k")
        res.add(T("Table de %(n)s", n=n), [item(latex=rf"{n} \times {k} = {n * k}", text=f"{n} × {k} = {n * k}") for k in range(1, 11)],
                primary=True)
        return True
    # permutations: cycle notation, one-line notation
    m = (re.match(r"^(?:la\s+)?permutation\s+((?:\(\s*\d+(?:[\s,]+\d+)*\s*\)\s*)+)$", low)
         or re.match(r"^(?:the\s+)?permutation\s+((?:\(\s*\d+(?:[\s,]+\d+)*\s*\)\s*)+)$", low)
         or re.match(r"^((?:\(\s*\d+(?:\s+\d+)+\s*\)\s*){2,})$", low))
    mo = (re.match(r"^(?:la\s+)?(signature|cycles|ordre|inverse|d[eé]composition\s+en\s+cycles)\s+(?:de\s+)?(?:la\s+)?permutation\s+\[(.+)\]$", low)
          or re.match(r"^(?:the\s+)?(sign|signature|cycles|order|inverse|cycle\s+decomposition)\s+(?:of\s+)?(?:the\s+)?permutation\s+\[(.+)\]$", low)
          or re.match(r"^()(?:la\s+|the\s+)?permutation\s+\[(.+)\]$", low))
    if m or mo:
        from sympy.combinatorics import Permutation
        if m:
            cycles = [[int(v) for v in re.split(r"[\s,]+", c.strip())] for c in re.findall(r"\(([^()]*)\)", m.group(1))]
            if any(len(set(c)) != len(c) for c in cycles):
                raise ParseError(T("Un cycle ne peut pas répéter un élément."))
            n = max(max(c) for c in cycles)
            if n > 60:
                raise ParseError(T("Permutation trop grande."))
            # σ = c1 ∘ c2 ∘ … (the right-most cycle acts first); SymPy's p*q applies p first
            P = Permutation(n)
            for c in reversed(cycles):
                P = P * Permutation([c], size=n + 1)
            want = None
            shown = "".join("(" + " ".join(map(str, c)) + ")" for c in cycles)
        else:
            want = mo.group(1)
            vals = [int(v) for v in re.split(r"[\s,;]+", mo.group(2).strip()) if v]
            n = len(vals)
            if sorted(vals) != list(range(1, n + 1)) or n > 60:
                raise ParseError(T("Une permutation de 1, 2, …, n est attendue, par ex. [3, 1, 2]."))
            P = Permutation([0] + vals)
            shown = "[" + ", ".join(map(str, vals)) + "]"
        res.interpretation(r"\sigma = " + shown, "σ = " + shown)
        image = [P(i) for i in range(1, n + 1)]
        cyc = [c for c in P.cyclic_form]
        cyc_tex = "".join("(" + r"\ ".join(map(str, c)) + ")" for c in cyc) or r"\mathrm{id}"
        cyc_txt = "".join("(" + " ".join(map(str, c)) + ")" for c in cyc) or "id"
        sign = P.signature()
        two_line = (r"\begin{pmatrix} " + " & ".join(map(str, range(1, n + 1))) + r" \\ " + " & ".join(map(str, image))
                    + r" \end{pmatrix}")
        main = {"signature": "sign", "sign": "sign", "cycles": "cycles", "ordre": "order", "order": "order",
                "inverse": "inverse"}.get((want or "").split()[0] if want else "", "cycles")
        rows = {
            "cycles": (T("Décomposition en cycles disjoints"), item(latex=cyc_tex, text=cyc_txt)),
            "sign": (T("Signature"), item(latex=rf"\varepsilon(\sigma) = {sign}", text=f"ε(σ) = {sign}",
                                         caption=T("permutation paire") if sign == 1 else T("permutation impaire"))),
            "order": (T("Ordre"), item(latex=rf"{P.order()}", text=str(P.order()),
                                       caption=T("ppcm des longueurs des cycles"))),
            "inverse": (T("Inverse"), item(latex="[" + ", ".join(str((~P)(i)) for i in range(1, n + 1)) + "]",
                                           text="[" + ", ".join(str((~P)(i)) for i in range(1, n + 1)) + "]")),
        }
        res.add(rows[main][0], rows[main][1], primary=True)
        res.add(T("Notation à deux lignes"), item(latex=two_line, text="[" + ", ".join(map(str, image)) + "]"))
        for k in ("cycles", "sign", "order", "inverse"):
            if k != main:
                res.add(rows[k][0], rows[k][1])
        inv = P.inversions()
        res.add(T("Nombre d'inversions"), item(latex=str(inv), text=str(inv), caption=T("la signature vaut (−1)^inversions")))
        if m and len(cycles) > 1:
            res.add(T("Convention"), note(T("Les cycles sont composés de droite à gauche (le cycle de droite s'applique en premier).")))
        return True
    # complete graph
    m = (re.match(r"^(?:le\s+)?graphe\s+complet\s+(?:[aà]\s+)?(?:k\s*_?\s*)?(\d+)(?:\s+sommets)?$", low)
         or re.match(r"^(?:the\s+)?complete\s+graph\s+(?:on\s+|with\s+)?(?:k\s*_?\s*)?(\d+)(?:\s+vertices)?$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**6)
        res.interpretation(rf"K_{{{n}}}", f"K_{n}")
        res.add(T("Propriétés"), [item(latex=rf"\text{{{T('sommets')}}} = {n}", text=f"{T('sommets')} = {n}"),
                                  item(latex=rf"\text{{{T('arêtes')}}} = \binom{{{n}}}{{2}} = {n * (n - 1) // 2}",
                                       text=f"{T('arêtes')} = {n * (n - 1) // 2}"),
                                  item(latex=rf"\text{{{T('degré de chaque sommet')}}} = {n - 1}", text=f"{T('degré de chaque sommet')} = {n - 1}"),
                                  item(latex=rf"\chi(K_{{{n}}}) = {n}", text=f"χ = {n}", caption=T("nombre chromatique"))],
                primary=True)
        if 3 <= n <= 12:
            pts = [(round(math.cos(2 * math.pi * k / n + math.pi / 2), 6), round(math.sin(2 * math.pi * k / n + math.pi / 2), 6))
                   for k in range(n)]
            xs, ys = [], []
            for i in range(n):
                for j in range(i + 1, n):
                    xs += [pts[i][0], pts[j][0], None]
                    ys += [pts[i][1], pts[j][1], None]
            res.add(T("Dessin"), {"type": "curve", "xlabel": "", "ylabel": "", "tlabel": "", "xrange": [-1.3, 1.3], "yrange": [-1.3, 1.3],
                                  "curves": [{"label": "", "t": list(range(len(xs))), "x": xs, "y": ys}],
                                  "points": [{"x": a, "y": b, "label": str(k + 1)} for k, (a, b) in enumerate(pts)],
                                  "aria": T("Graphe complet à %(n)s sommets", n=n)})
        res.add(T("Autres propriétés"), note(T("K_n est planaire si et seulement si n ≤ 4 ; il possède un cycle eulérien si et "
                                               "seulement si n est impair ; (n − 1)!/2 cycles hamiltoniens pour n ≥ 3.")))
        return True
    return False


def _surjections_multisets(low, res):
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de\s+)?surjections\s+(?:d'un\s+ensemble\s+)?(?:de\s+|à\s+)?(\d+)(?:\s+[eé]l[eé]ments)?\s+"
                  r"(?:dans|sur|vers)\s+(?:un\s+ensemble\s+(?:de|à)\s+)?(\d+)(?:\s+[eé]l[eé]ments)?$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?surjections\s+from\s+(?:a\s+set\s+of\s+)?(\d+)(?:\s+elements)?\s+(?:to|onto)\s+"
                     r"(?:a\s+set\s+of\s+)?(\d+)(?:\s+elements)?$", low))
    if m:
        n, k = int(m.group(1)), int(m.group(2))
        if n > 500 or k > 500:
            raise ParseError(T("Nombres trop grands."))
        total = sum((-1) ** j * sp.binomial(k, j) * (k - j) ** n for j in range(k + 1))
        res.interpretation(T(r"\text{surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments}", n=n, k=k),
                           T("surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments", n=n, k=k))
        res.add(T("Résultat"), item(latex=tex(total), text=str(total)), primary=True)
        terms = [f"{'-' if j % 2 else '+' if j else ''} {sp.binomial(k, j)} \\cdot {k - j}^{{{n}}}".strip() for j in range(min(k, 6) + 1)]
        res.add(T("Formule"), [item(latex=rf"\sum_{{j=0}}^{{k}} (-1)^j \binom{{k}}{{j}} (k-j)^n = " + " ".join(terms) +
                                   (r" \cdots" if k > 6 else "") + f" = {total}",
                                   text=f"Σ (−1)^j C(k, j) (k − j)^n = {total}", caption=T("inclusion-exclusion")),
                              item(latex=rf"k!\,S(n, k) = {k}! \times {sp.functions.combinatorial.numbers.stirling(n, k)} = {total}",
                                   text=f"k! S(n, k) = {k}! × {sp.functions.combinatorial.numbers.stirling(n, k)} = {total}",
                                   caption=T("avec les nombres de Stirling de seconde espèce"))])
        return True
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de\s+)?combinaisons\s+avec\s+r[eé]p[eé]titions?\s+de\s+(\d+)\s+(?:[eé]l[eé]ments\s+)?(?:parmi|dans|pris\s+parmi)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?combinations\s+with\s+repetitions?\s+(?:of\s+)?(\d+)\s+(?:from|out\s+of|among)\s+(\d+)$", low))
    mm = re.match(r"^multichoose\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", low)
    if m or mm:
        k, n = (int(m.group(1)), int(m.group(2))) if m else (int(mm.group(2)), int(mm.group(1)))
        if n > 10000 or k > 10000:
            raise ParseError(T("Nombres trop grands."))
        total = sp.binomial(n + k - 1, k)
        res.interpretation(T(r"\text{combinaisons avec répétition de %(k)s éléments parmi %(n)s}", k=k, n=n),
                           T("combinaisons avec répétition de %(k)s éléments parmi %(n)s", k=k, n=n))
        res.add(T("Résultat"), item(latex=tex(total), text=str(total)), primary=True)
        res.add(T("Formule"), item(latex=rf"\binom{{n + k - 1}}{{k}} = \binom{{{n + k - 1}}}{{{k}}} = {total}",
                                   text=f"C(n + k − 1, k) = C({n + k - 1}, {k}) = {total}"))
        res.add(T("Explication"), note(T("Choisir %(k)s éléments parmi %(n)s, avec répétition et sans ordre, revient à placer %(k)s étoiles "
                                         "et %(b)s barres : C(%(t)s, %(k)s) façons.", k=k, n=n, b=n - 1, t=n + k - 1)))
        return True
    return False


def _distribution_quantile(low, res):
    num = r"(?P<p>\d+(?:\.\d+)?)\s*(?P<pct>%)?"
    m = (re.match(r"^(?:le\s+)?quantile\s+(?:d'ordre\s+|à\s+)?" + num + r"\s+(?:de\s+la\s+|d'une\s+)?loi\s+(?P<d>.+)$", low)
         or re.match(r"^(?:the\s+)?" + num + r"\s+quantile\s+of\s+(?:the\s+|a\s+)?(?P<d>.+)$", low)
         or re.match(r"^(?P<d>.+?)\s+(?:distribution\s+)?" + num + r"\s+quantile(?P<rest>.*)$", low)
         or re.match(r"^(?:the\s+)?(?:inverse\s+)?(?P<d>student\s+t|t|normal|chi[- ]?square[d]?)\s+(?:distribution\s+)?quantile\s+(?:of\s+)?" + num + r"(?P<rest>.*)$", low))
    if not m:
        return False
    dist = (m.group("d") + " " + (m.groupdict().get("rest") or "")).strip()
    p = sp.Rational(m.group("p")) / (100 if m.group("pct") else 1)
    if not 0 < p < 1:
        raise ParseError(T("L'ordre d'un quantile est strictement compris entre 0 et 1."))
    df = re.search(r"(\d+)\s*(?:degr[eé]s?(?:\s+de\s+libert[eé])?|°|ddl|degrees?(?:\s+of\s+freedom)?|df|d\.f\.)", dist) or re.search(r"(?:à|with|,)\s*(\d+)\s*$", dist)
    from scipy import stats as sst
    if re.search(r"student|\bt\b", dist):
        if not df:
            raise ParseError(T("Précisez le nombre de degrés de liberté, par ex. « à 10 degrés de liberté »."))
        nu = int(df.group(1))
        v, sym, name = sst.t.ppf(float(p), nu), rf"t_{{{tex(p)};\,{nu}}}", T("loi de Student à %(n)s degrés de liberté", n=nu)
        prob = rf"P(T \leq {v:.6g}) = {tex(p)}"
    elif re.search(r"khi|chi", dist):
        if not df:
            raise ParseError(T("Précisez le nombre de degrés de liberté, par ex. « à 10 degrés de liberté »."))
        nu = int(df.group(1))
        v, sym, name = sst.chi2.ppf(float(p), nu), rf"\chi^2_{{{tex(p)};\,{nu}}}", T("loi du khi-deux à %(n)s degrés de liberté", n=nu)
        prob = rf"P(\chi^2 \leq {v:.6g}) = {tex(p)}"
    elif re.search(r"normal", dist):
        mu = re.search(r"(?:moyenne|mean|μ|mu)\s*(?:=|de|of)?\s*(-?\d+(?:\.\d+)?)", dist)
        sd = re.search(r"(?:[eé]cart[- ]type|standard\s+deviation|sd|σ|sigma)\s*(?:=|de|of)?\s*(\d+(?:\.\d+)?)", dist)
        if not (mu or sd):
            return False                # the standard normal and N(μ, σ) are handled by handle_probability_extras
        mu, sd = (float(mu.group(1)) if mu else 0.0), (float(sd.group(1)) if sd else 1.0)
        v = sst.norm.ppf(float(p), mu, sd)
        sym, name = (rf"z_{{{tex(p)}}}" if (mu, sd) == (0.0, 1.0) else rf"q_{{{tex(p)}}}"), T("loi normale N(%(m)s, %(s)s²)", m=f"{mu:g}", s=f"{sd:g}")
        prob = rf"P(X \leq {v:.6g}) = {tex(p)}"
    else:
        return False
    ps = f"{float(p):g}"
    sym = sym.replace(tex(p), ps)
    res.interpretation(rf"{sym}\quad \text{{({name})}}", f"{T('quantile')} {ps} ({name})")
    res.add(T("Quantile"), item(latex=rf"{sym} \approx {num_str(v, 8)[0]}", text=f"≈ {num_str(v, 8)[0]}"), primary=True)
    res.add(T("Signification"), item(latex=prob.replace(tex(p), ps),
                                     text=prob.replace(tex(p), ps).replace(r"\leq", "≤").replace(r"\chi^2", "χ²")))
    if p in (sp.Rational(975, 1000), sp.Rational(995, 1000), sp.Rational(95, 100)) and "khi" not in dist and "chi" not in dist:
        two = {sp.Rational(975, 1000): 95, sp.Rational(995, 1000): 99, sp.Rational(95, 100): 90}[p]
        res.add(T("Usage"), note(T("C'est la valeur critique d'un intervalle de confiance ou d'un test bilatéral à %(c)s %%.", c=two)))
    return True
