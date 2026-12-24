"""Step-by-step Fourier coefficients: the formulas, the parity shortcut, the values of sin(nπ) and cos(nπ), the
linearisation of a product of sines and cosines, repeated integration by parts for a polynomial times a cosine or a
sine, the known primitive of an exponential times a cosine or a sine, and the values at the bounds.

Each coefficient found is compared with the engine's before the steps are shown (otherwise NoSteps).
"""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step, m, paren, pm, tex


def _split_abs(e, x, lo, hi):
    """[(expr, lo, hi)]: every |u(x)| replaced by ±u(x) on the sub-intervals where u keeps its sign."""
    found = [g for g in e.atoms(sp.Abs) if g.has(x)]
    if not found:
        return [(e, lo, hi)]
    cuts = set()
    for g in found:
        roots = sp.solveset(g.args[0], x, sp.Interval.open(lo, hi))
        if roots == sp.S.EmptySet:
            continue
        if not isinstance(roots, sp.FiniteSet):
            raise NoSteps()
        cuts |= set(roots)
    pts = [lo] + sorted(cuts, key=lambda r: float(r)) + [hi]
    out = []
    for left, right in zip(pts, pts[1:]):
        mid = (left + right) / 2
        rep = {}
        for g in found:
            s = sp.sign(sp.N(g.args[0].subs(x, mid)))
            if s == 0:
                raise NoSteps()
            rep[g] = s * g.args[0]
        e2 = e.xreplace(rep)
        if e2.has(sp.Abs):
            raise NoSteps()
        out.append((e2, left, right))
    return out


def _terms(g, x):
    """g as a sum of P(x)·t, t = 1, cos(px), sin(px) or e^(px) with p a number: {(kind, p): P}."""
    out = {}
    for term in sp.Add.make_args(sp.expand(g)):
        poly, key = sp.Integer(1), (None, 0)
        for f in sp.Mul.make_args(term):
            if not f.has(x) or f.is_polynomial(x):
                poly *= f
                continue
            if key[0] is None and isinstance(f, (sp.cos, sp.sin, sp.exp)):
                p = sp.simplify(f.args[0] / x)
                if p.has(x) or not p.is_number or p == 0:
                    raise NoSteps()
                key = (type(f).__name__, p)
                continue
            raise NoSteps()
        if key[0] == "exp" and poly.has(x):
            raise NoSteps()                      # P(x) e^(px) cos(kx): beyond these steps
        out[key] = out.get(key, 0) + poly
    return out


def _trig(kind, arg):
    return sp.cos(arg) if kind == "cos" else sp.sin(arg)


def _parts(P, kind, K, x):
    """A primitive of P(x)·cos(Kx) or P(x)·sin(Kx) by repeated integration by parts, and the number of times."""
    d = sp.degree(P, x) if P.has(x) else 0
    F = sum((-1) ** j * sp.diff(P, x, j) * _trig(kind, K * x - (j + 1) * sp.pi / 2) / K ** (j + 1) for j in range(d + 1))
    return F, d


def _exp_primitive(c, p, kind, K, x):
    """A primitive of c·e^(px)·cos(Kx) or c·e^(px)·sin(Kx)."""
    if kind == "cos":
        return c * sp.exp(p * x) * (p * sp.cos(K * x) + K * sp.sin(K * x)) / (p ** 2 + K ** 2)
    return c * sp.exp(p * x) * (p * sp.sin(K * x) - K * sp.cos(K * x)) / (p ** 2 + K ** 2)


def _linearise(tk, p, kind, K):
    """trig_tk(p x)·trig_kind(K x) = Σ c·trig(K' x): [(c, kind', K')]."""
    h = sp.Rational(1, 2)
    if tk == "cos" and kind == "cos":
        return [(h, "cos", K - p), (h, "cos", K + p)]
    if tk == "sin" and kind == "sin":
        return [(h, "cos", K - p), (-h, "cos", K + p)]
    if tk == "sin" and kind == "cos":
        return [(h, "sin", K + p), (-h, "sin", K - p)]
    return [(h, "sin", K + p), (h, "sin", K - p)]


def _k(c):
    """LaTeX of a constant factor before an integral: nothing for 1."""
    return "" if c == 1 else tex(c) + " "


def _iv(a, b):
    return rf"\(\left[{tex(sp.sympify(a))}, {tex(sp.sympify(b))}\right]\)"


def _bracket(F, x, lo, hi):
    return sp.simplify(F.subs(x, hi) - F.subs(x, lo))


def _integral_tex(g, lo, hi, x):
    return rf"\int_{{{tex(lo)}}}^{{{tex(hi)}}} {pm(g)}\,d{tex(x)}"


def _primitive_step(P, kind, K, x, lo, hi):
    """(step, value) of ∫ P(x)·trig(Kx) dx over [lo, hi]."""
    F, d = _parts(P, kind, K, x)
    v = _bracket(F, x, lo, hi)
    g = P * _trig(kind, K * x)
    latex = rf"{_integral_tex(g, lo, hi, x)} = \left[{tex(F)}\right]_{{{tex(lo)}}}^{{{tex(hi)}}} = {tex(v)}"
    if d == 0:
        text = T("Primitive usuelle de %(f)s :", f=m(g))
    elif d == 1:
        text = T(r"Intégration par parties avec \(u = %(u)s\) et \(dv = %(dv)s\,dx\) :", u=tex(P), dv=tex(_trig(kind, K * x)))
    else:
        text = T("Intégration par parties %(k)s fois : on dérive %(u)s jusqu'à une constante et on intègre %(dv)s autant de fois :",
                 k=d, u=m(P), dv=m(_trig(kind, K * x)))
    return Step(text, latex), v


def _term_step(P, tk, p, kind, K, x, lo, hi, w):
    """(step, value) of ∫ P(x)·t(x)·trig(Kx) dx over [lo, hi], t = 1, cos(px), sin(px) or e^(px)."""
    if tk is None:
        return _primitive_step(P, kind, K, x, lo, hi)
    g = P * (sp.exp(p * x) if tk == "exp" else _trig(tk, p * x)) * _trig(kind, K * x)
    if tk == "exp":
        F = _exp_primitive(P, p, kind, K, x)
        v = _bracket(F, x, lo, hi)
        return Step(T("Deux intégrations par parties redonnent l'intégrale de départ ; on en tire une primitive :"),
                    rf"{_integral_tex(g, lo, hi, x)} = \left[{tex(F)}\right]_{{{tex(lo)}}}^{{{tex(hi)}}} = {tex(v)}"), v
    parts = _linearise(tk, p, kind, K)
    sub, total = [], 0
    for c, k2, K2 in parts:
        s, v = _primitive_step(c * P, k2, K2, x, lo, hi)
        sub.append(s)
        total += v
    total = sp.simplify(total)
    rhs = " ".join((("+ " if i and c > 0 else "- " if c < 0 else "") + rf"\frac{{1}}{{2}} {pm(P * _trig(k2, K2 * x))}")
                   for i, (c, k2, K2) in enumerate(parts))
    n = next(iter(K.free_symbols))
    bad = [j for c, k2, K2 in parts for j in [sp.solve(K2, n)] for j in j if j.is_integer and j > 0]
    text = T("On linéarise le produit :") if not bad else \
        T("On linéarise le produit (pour n ≠ %(j)s, sinon une fréquence est nulle) :", j=", ".join(str(j) for j in sorted(bad)))
    lin = rf"{pm(P * _trig(tk, p * x))} {pm(_trig(kind, K * x))} = {rhs}"
    step = Step(text + r" \(" + lin + r"\)", rf"{_integral_tex(g, lo, hi, x)} = {tex(total)}", sub)
    step.conclusion = T("On additionne :")
    return step, total


def _piece_block(g, lo, hi, kind, K, x, w):
    """(steps, value) of ∫ g(x)·trig(Kx) dx over [lo, hi] (kind None: ∫ g dx)."""
    if kind is None:
        F = sp.integrate(g, x)
        if F.has(sp.Integral):
            raise NoSteps()
        v = _bracket(F, x, lo, hi)
        return [Step(T("Une primitive de %(f)s est %(F)s :", f=m(g), F=m(F)),
                     rf"{_integral_tex(g, lo, hi, x)} = \left[{tex(F)}\right]_{{{tex(lo)}}}^{{{tex(hi)}}} = {tex(v)}")], v
    steps, total = [], 0
    terms = _terms(g, x)
    for (tk, p), P in terms.items():
        s, v = _term_step(P, tk, p, kind, K, x, lo, hi, w)
        steps.append(s)
        total += v
    total = sp.simplify(total)
    if len(steps) > 1:
        return [Step(T("Linéarité : on intègre chaque terme de %(f)s.", f=m(g)),
                     rf"{_integral_tex(g * _trig(kind, K * x), lo, hi, x)} = {tex(total)}", steps)], total
    return steps, total


def _parity(f, x, L):
    """'even', 'odd' or None, from values of f at points of ]0, L[ that are not usual break points."""
    vals = []
    for k in (1, 2, 3, 5, 6):
        t = sp.Rational(k, 7) * L
        try:
            vals.append((complex(sp.N(f.subs(x, t))), complex(sp.N(f.subs(x, -t)))))
        except (TypeError, ValueError):
            return None
    if all(abs(u - v) < 1e-9 for u, v in vals):
        return "even"
    if all(abs(u + v) < 1e-9 for u, v in vals) and any(abs(u) > 1e-9 for u, _ in vals):
        return "odd"
    return None


def _same(mine, ref, n, first):
    if sp.simplify(mine - ref) == 0:
        return True
    try:
        return all(abs(complex(sp.N((mine - ref).subs(n, j)))) < 1e-9 for j in range(first, first + 6))
    except (TypeError, ValueError):
        return False


def fourier_steps(pieces, x, kind, a, b, L, n, coeffs, exceptions, first) -> list[Step]:
    """pieces: [(expr in x, lo, hi)] covering [a, b]; kind: 'full', 'cos' or 'sin'; coeffs: {'a0', 'an', 'bn'} as
    found by the engine (an, bn: their form for n ≥ first); exceptions: {'an': {j: value}, 'bn': {...}}."""
    w = sp.pi / L
    K = n * w
    f = pieces[0][0] if len(pieces) == 1 else \
        sp.Piecewise(*[(e, x < hi) for e, lo, hi in pieces[:-1]], (pieces[-1][0], True))
    nx = K * x
    steps = []
    two_l = 2 * L
    if kind == "full":
        steps.append(Step(T("Formules des coefficients sur %(i)s (période %(p)s) :", i=_iv(a, b), p=m(two_l)),
                          rf"a_0 = {_k(1 / two_l)}\int_{{{tex(a)}}}^{{{tex(b)}}} f(x)\,dx,\quad "
                          rf"a_n = {_k(1 / L)}\int_{{{tex(a)}}}^{{{tex(b)}}} f(x) \cos({tex(nx)})\,dx,\quad "
                          rf"b_n = {_k(1 / L)}\int_{{{tex(a)}}}^{{{tex(b)}}} f(x) \sin({tex(nx)})\,dx"))
    elif kind == "cos":
        steps.append(Step(T("Formules de la série en cosinus sur %(i)s (f prolongée en fonction paire) :", i=_iv(0, L)),
                          rf"a_0 = {_k(1 / L)}\int_0^{{{tex(L)}}} f(x)\,dx,\quad "
                          rf"a_n = {_k(2 / L)}\int_0^{{{tex(L)}}} f(x) \cos({tex(nx)})\,dx"))
    else:
        steps.append(Step(T("Formule de la série en sinus sur %(i)s (f prolongée en fonction impaire) :", i=_iv(0, L)),
                          rf"b_n = {_k(2 / L)}\int_0^{{{tex(L)}}} f(x) \sin({tex(nx)})\,dx"))
    # which integrals, over which pieces, with which factor
    todo = []                                   # (name, factor, trig kind or None, pieces)
    parity = _parity(f, x, L) if kind == "full" and sp.simplify(a + b) == 0 else None
    if kind == "full" and parity is None:
        todo = [("a_0", 1 / two_l, None, pieces), ("a_n", 1 / L, "cos", pieces), ("b_n", 1 / L, "sin", pieces)]
    else:
        half = [(e, lo if lo >= 0 else sp.Integer(0), hi) for e, lo, hi in pieces if hi > 0]
        half = [(e, lo, hi) for e, lo, hi in half if hi != lo]
        if parity == "even" or kind == "cos":
            todo = [("a_0", 1 / L, None, half), ("a_n", 2 / L, "cos", half)]
        else:
            todo = [("b_n", 2 / L, "sin", half)]
        if parity == "even":
            steps.append(Step(T("f est paire : les b_n sont nuls, et on intègre sur %(i)s en doublant :", i=_iv(0, L)),
                              rf"a_0 = {_k(1 / L)}\int_0^{{{tex(L)}}} f(x)\,dx,\quad "
                              rf"a_n = {_k(2 / L)}\int_0^{{{tex(L)}}} f(x) \cos({tex(nx)})\,dx"))
        elif parity == "odd":
            steps.append(Step(T("f est impaire : a_0 et les a_n sont nuls, et on intègre sur %(i)s en doublant :", i=_iv(0, L)),
                              rf"b_n = {_k(2 / L)}\int_0^{{{tex(L)}}} f(x) \sin({tex(nx)})\,dx"))
    steps.append(Step(T(r"Pour n entier : \(\sin(n\pi) = 0\) et \(\cos(n\pi) = (-1)^n\).")))
    ref = {"a_0": coeffs["a0"], "a_n": coeffs["an"], "b_n": coeffs["bn"]}
    for name, factor, tk, ps in todo:
        sub, vals = [], []
        for e, lo, hi in ps:
            for g, lo2, hi2 in _split_abs(e, x, lo, hi):
                if g == 0:
                    continue
                s, v = _piece_block(g, lo2, hi2, tk, K, x, w)
                if len(ps) > 1 or lo2 != lo or hi2 != hi:
                    s = [Step(T("Sur %(i)s, f(x) = %(f)s :", i=_iv(lo2, hi2), f=m(g)), None, s)]
                sub += s
                vals.append(v)
        total = sp.simplify(factor * sum(vals))
        if not _same(total, ref[name], n, first):
            raise NoSteps()
        if len(vals) == 1:
            latex = rf"{name} = {tex(factor)} \cdot {paren(vals[0])} = {tex(ref[name])}" if factor != 1 else \
                rf"{name} = {tex(ref[name])}"
        else:
            inner = " + ".join(paren(v) for v in vals) if vals else "0"
            latex = rf"{name} = {tex(factor)} \left({inner}\right) = {tex(ref[name])}"
        letter = name[0] + "n"
        title = T("Calcul de %(c)s :", c=m(sp.Symbol(name)))
        if name != "a_0" and first > 1:
            title = T("Calcul de %(c)s pour n ≥ %(m)s :", c=m(sp.Symbol(name)), m=first)
        st = Step(title, latex, sub)
        steps.append(st)
        for j, v in sorted(exceptions.get(letter, {}).items() if name != "a_0" else []):
            c = sp.Symbol(f"{name[0]}_{j}")
            steps.append(Step(T("Pour n = %(j)s, la formule générale ne s'applique pas : on calcule directement %(c)s.", j=j, c=m(c)),
                              rf"{tex(c)} = {tex(v)}"))
    return steps
