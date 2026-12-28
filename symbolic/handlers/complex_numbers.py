"""Complex numbers: algebraic, polar and exponential forms, modulus and argument, n-th roots."""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T
from ..parsing import ParseError, parse_math
from .common import eq_item, item, _lead_cmd, note, parse_display, tex, txt
from .generic import _complex_pods


# ================================================================== complex numbers: modulus, roots of unity

_COMPLEX_PARTS = [
    ("polar", r"module\s+et\s+(?:l['’]\s*)?argument|modulus\s+and\s+argument|argument\s+et\s+module"),
    ("abs", r"module|modulus|absolute\s+value"),
    ("arg", r"argument"),
    ("conj", r"conjugu[eé]|conjugate|complex\s+conjugate"),
    ("re", r"partie\s+r[eé]elle|real\s+part"),
    ("im", r"partie\s+imaginaire|imaginary\s+part"),
]


def handle_complex_parts(q, res):
    for key, pat in _COMPLEX_PARTS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        z = parse_math(m.group(1))
        if isinstance(z, sp.Expr) and z.free_symbols and key in ("re", "im", "conj", "abs") and (z.has(sp.I) or z.has(sp.exp)):
            real = {s_: Symbol(s_.name, real=True) for s_ in z.free_symbols}
            zr = z.subs(real)
            fn = {"abs": sp.Abs, "conj": sp.conjugate, "re": sp.re, "im": sp.im}[key]
            v = sp.simplify(fn(sp.expand_complex(zr)))
            title = {"abs": T("Module"), "conj": T("Conjugué"), "re": T("Partie réelle"), "im": T("Partie imaginaire")}[key]
            res.interpretation(tex(parse_display(m.group(1))), m.group(1))
            res.add(title, item(v), primary=True)
            res.add(T("Hypothèse"), note(T("Les variables %(v)s sont supposées réelles.", v=", ".join(sorted(map(str, real))))))
            if key in ("re", "im"):
                res.add(T("Forme algébrique"), item(sp.simplify(sp.re(sp.expand_complex(zr))) + sp.I * sp.simplify(sp.im(sp.expand_complex(zr)))))
            return True
        if not getattr(z, "is_number", False) or (key == "abs" and z.is_real):
            return False
        if key == "polar":
            res.interpretation(tex(parse_display(m.group(1))), m.group(1))
            r_, th = sp.simplify(sp.Abs(z)), sp.simplify(sp.arg(z))
            res.add(T("Module et argument"), [eq_item(Symbol("|z|"), r_, caption=T("Module")),
                                               eq_item(Symbol("arg z"), th, caption="Argument")], primary=True)
            _complex_pods(z, res)
            for pod in res.pods:
                if pod["title"] == T("Forme algébrique"):
                    pod["primary"] = False
            return True
        fn = {"abs": sp.Abs, "arg": sp.arg, "conj": sp.conjugate, "re": sp.re, "im": sp.im}[key]
        title = {"abs": T("Module"), "arg": "Argument", "conj": T("Conjugué"), "re": T("Partie réelle"),
                 "im": T("Partie imaginaire")}[key]
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        def part():
            v = sp.simplify(fn(z)) if key != "conj" else sp.expand(fn(z))
            exact = sp.re(v).is_Rational and sp.im(v).is_Rational
            return eq_item(Symbol({"abs": "|z|", "arg": "arg z", "conj": "z̄", "re": "Re z", "im": "Im z"}[key]), v,
                           with_approx=not exact)
        res.pod(title, part, primary=True)
        _complex_pods(z, res)
        for pod in res.pods:
            if pod["title"] == T("Forme algébrique"):
                pod["primary"] = False
        return True
    return False


_ROOT_ORDER = {"carr[eé]es?|square": 2, "cubiques?|cube|cubic": 3, "quatri[eè]mes?|fourth|4th": 4, "cinqui[eè]mes?|fifth|5th": 5,
               "sixi[eè]mes?|sixth|6th": 6}


def handle_nth_roots(q, res):
    m = re.match(r"^(?:les\s+|the\s+)?(?:racines\s+(?P<o1>[\w-]+)\s+(?:de\s+|du\s+|d['’]\s*)|(?P<o2>[\w-]+)\s+roots\s+of\s+)"
                 r"(?P<z>.+)$", q, re.I)
    if not m:
        return False
    word = (m.group("o1") or m.group("o2")).lower()
    n = None
    for pat, k in _ROOT_ORDER.items():
        if re.fullmatch(pat, word):
            n = k
            break
    if n is None:
        mm = re.fullmatch(r"(\d+)(?:-?i[eè]mes?|es?|[eè]mes?|st|nd|rd|th)", word)
        if not mm:
            return False
        n = int(mm.group(1))
    if not 2 <= n <= 24:
        raise ParseError(T("Ordre non pris en charge."))
    ztext = m.group("z").strip()
    unity = re.fullmatch(r"(?:l['’]\s*)?unit[eé]|unity", ztext, re.I)
    z = S.One if unity else parse_math(ztext)
    if not getattr(z, "is_number", False):
        return False
    w = Symbol("w")
    res.interpretation(rf"w^{{{n}}} = {tex(z)}", f"w^{n} = {txt(z)}")
    r, th = sp.Abs(z), sp.arg(z)

    def roots():
        out = []
        for k in range(n):
            root = sp.root(r, n) * sp.exp(sp.I * (th + 2 * sp.pi * k) / n)
            a = sp.expand_complex(root)
            alg = sp.simplify(sp.re(a)) + sp.I * sp.sqrtdenest(sp.simplify(sp.im(a)))
            polar_tex = rf"{tex(sp.root(r, n)) + ' ' if r != 1 else ''}e^{{i {tex(sp.simplify((th + 2 * sp.pi * k) / n))}}}"
            lt = rf"w_{{{k}}} = {polar_tex}"
            if sp.count_ops(alg) <= 12:
                lt += rf" = {tex(alg)}"
            out.append(item(latex=lt, text=f"w{k} = {txt(alg)}"))
        return out

    res.pod(T("Racines"), roots, budget=8, primary=True)
    res.add(T("Formule"), item(latex=r"w_k = \sqrt[n]{|z|}\; e^{i\,\frac{\arg z + 2k\pi}{n}},\quad k = 0, \ldots, n-1",
                               text="w_k = |z|^(1/n) e^(i (arg z + 2kπ)/n)"))

    def plot():
        import numpy as np
        rr = float(sp.root(r, n))
        pts = [(rr * math.cos((float(th) + 2 * math.pi * k) / n), rr * math.sin((float(th) + 2 * math.pi * k) / n)) for k in range(n)]
        ts = np.linspace(0, 2 * np.pi, 300)
        curves = [{"label": "", "t": ts, "x": rr * np.cos(ts), "y": rr * np.sin(ts)},
                  {"label": "", "t": np.arange(n + 1, dtype=float), "x": np.array([p[0] for p in pts + pts[:1]]),
                   "y": np.array([p[1] for p in pts + pts[:1]]), "color": 1}]
        out = plotting.curves_from_arrays("k", curves, xlabel="Re", ylabel="Im")
        if out:
            out["points"] = [{"x": p[0], "y": p[1], "label": f"w{k}"} for k, p in enumerate(pts)]
        return out

    res.pod(T("Dans le plan complexe"), plot)
    return True


# ================================================================== algebraic, polar and exponential forms

_COMPLEX_FORMS = (r"(?:forme|form)\s+(?:polaire|polar|exponentielle|exponential|trigonom[eé]trique|trigonometric|"
                  r"alg[eé]brique|algebraic|cart[eé]sienne|cartesian|rectangular)|"
                  r"(?:polar|exponential|trigonometric|algebraic|cartesian|rectangular)\s+form|"
                  r"module\s+et\s+argument|modulus\s+and\s+argument|argument|modulus")


def handle_complex_forms(q, res):
    m = _lead_cmd(q, _COMPLEX_FORMS)
    if not m:
        return False
    z = parse_math(m.group(1))
    if not getattr(z, "is_number", False):
        raise ParseError(T("Un nombre complexe est attendu, par ex. « forme polaire de 1 + i »."))
    res.interpretation(tex(parse_display(m.group(1))), m.group(1))
    word = q.lower()[:m.start(1)]
    first = ("exp" if re.search(r"exponenti", word) else "trig" if re.search(r"trigonom", word)
             else "polar" if re.search(r"polaire|polar", word) else None)
    _complex_pods(z, res, first)
    return True
