"""Step-by-step sums: geometric sums and series, telescoping sums, and
polynomial sums through the usual formulas Σk, Σk², Σk³.

Each result is compared with SymPy's before the steps are shown.
"""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step, m, paren, tex

_FORMULAS = {
    0: lambda n: n,
    1: lambda n: n * (n + 1) / 2,
    2: lambda n: n * (n + 1) * (2 * n + 1) / 6,
    3: lambda n: (n * (n + 1) / 2) ** 2,
}
_FORMULA_TEX = {
    0: r"\sum_{k=1}^{n} 1 = n",
    1: r"\sum_{k=1}^{n} k = \frac{n(n+1)}{2}",
    2: r"\sum_{k=1}^{n} k^2 = \frac{n(n+1)(2n+1)}{6}",
    3: r"\sum_{k=1}^{n} k^3 = \left(\frac{n(n+1)}{2}\right)^2",
}


def _sum_tex(f, k, a, b) -> str:
    return tex(sp.Sum(f, (k, a, b)))


def _same(u, v) -> bool:
    try:
        return sp.simplify(u - v) == 0
    except Exception:
        return False


# ================================================================== geometric

def _geometric(f, k, a, b):
    q = sp.simplify(sp.powsimp(f.subs(k, k + 1) / f))
    if q.has(k) or q == 1 or q == 0:
        return None
    u0 = sp.simplify(f.subs(k, a))
    steps = [Step(T("Le quotient de deux termes consécutifs est constant : c'est une somme géométrique de raison %(q)s.", q=m(q)),
                  rf"\frac{{u_{{{tex(k)}+1}}}}{{u_{{{tex(k)}}}}} = {tex(q)}"),
             Step(T("Premier terme :"), rf"u_{{{tex(a)}}} = {tex(u0)}")]
    if b == sp.oo:
        if not q.is_number:
            raise NoSteps()
        if sp.Abs(q) >= 1:
            steps.append(Step(T("Comme %(c)s, le terme général ne tend pas vers 0 : la série diverge.", c=r"\(|q| \geq 1\)")))
            return steps, sp.oo
        r = sp.simplify(u0 / (1 - q))
        steps.append(Step(T("Comme %(c)s, la série géométrique converge et sa somme vaut « premier terme / (1 − raison) » :",
                            c=r"\(|q| < 1\)"),
                          rf"{_sum_tex(f, k, a, b)} = \frac{{{tex(u0)}}}{{1 - {paren(q)}}} = {tex(r)}"))
        return steps, r
    N = sp.simplify(b - a + 1)
    r = sp.simplify(u0 * (1 - q**N) / (1 - q))
    steps.append(Step(T("Nombre de termes :"), rf"N = {tex(b)} - {paren(a)} + 1 = {tex(N)}"))
    steps.append(Step(T("Somme de %(n)s termes consécutifs d'une suite géométrique :", n=m(N)),
                      rf"S = u_{{{tex(a)}}}\,\frac{{1 - q^{{N}}}}{{1 - q}} = {tex(u0)} \cdot \frac{{1 - {paren(q)}^{{{tex(N)}}}}}{{1 - {paren(q)}}}"
                      rf" = {tex(r)}"))
    return steps, r


# ================================================================== polynomial sums

def _power_sums(f, k, a, b):
    if not f.is_polynomial(k) or b == sp.oo or a not in (0, 1):
        return None
    P = sp.Poly(sp.expand(f), k)
    if P.degree() > 3:
        return None
    n = b
    coeffs = {d: P.coeff_monomial(k**d) for d in range(P.degree() + 1)}
    steps = []
    extra = sp.S.Zero
    if a == 0:
        extra = f.subs(k, 0)
        steps.append(Step(T("On isole le terme %(t)s :", t=m(sp.Eq(k, 0))),
                          rf"{_sum_tex(f, k, 0, b)} = {tex(extra)} + {_sum_tex(f, k, 1, b)}"))
    parts = []
    for d in sorted(coeffs, reverse=True):
        c = coeffs[d]
        if c == 0:
            continue
        body = r"\sum_{" + tex(k) + "=1}^{" + tex(n) + "} " + (tex(k**d) if d else "1")
        parts.append((tex(c) + r"\," if c != 1 else "") + body)
    if len(parts) > 1 or coeffs.get(P.degree()) != 1:
        steps.append(Step(T("Par linéarité, on se ramène aux sommes usuelles :"),
                          rf"{_sum_tex(f, k, 1, b)} = " + " + ".join(parts).replace("+ -", "- ")))
    used = [d for d in sorted(coeffs) if coeffs[d] != 0]
    steps.append(Step(T("Formules usuelles :"), r" \qquad ".join(_FORMULA_TEX[d] for d in used)))
    total = extra + sp.Add(*[coeffs[d] * _FORMULAS[d](n) for d in used])
    r = sp.factor(sp.simplify(total))
    steps.append(Step(T("On remplace et on simplifie :"), rf"{_sum_tex(f, k, a, b)} = {tex(r)}"))
    return steps, r


# ================================================================== telescoping

def _telescoping(f, k, a, b):
    if not f.is_rational_function(k):
        return None
    dec = sp.apart(sp.together(f), k)
    terms = sp.Add.make_args(dec)
    if len(terms) != 2:
        return None
    g = None
    for t1, t2 in (terms, terms[::-1]):
        for shift in range(1, 4):
            if _same(t2, -t1.subs(k, k + shift)):
                g, sh = t1, shift
                break
        if g is not None:
            break
    if g is None:
        return None
    Nn = sp.Symbol("N", integer=True, positive=True)
    steps = [Step(T("Décomposition en éléments simples :"), rf"{tex(f)} = {tex(dec)}"),
             Step(T("Chaque terme %(g)s est compensé par le terme opposé un rang plus loin : la somme est télescopique.", g=m(g))
                  if sh == 1 else
                  T("Chaque terme %(g)s est compensé par le terme opposé %(s)s rangs plus loin : la somme est télescopique.",
                    g=m(g), s=sh))]
    first = sp.Add(*[g.subs(k, a + j) for j in range(sh)])
    last = sp.Add(*[g.subs(k, Nn + 1 + j) for j in range(sh)])
    SN = sp.simplify(first - last)
    steps.append(Step(T("Il ne reste que les premiers et les derniers termes :"),
                      rf"S_N = {_sum_tex(f, k, a, Nn)} = {tex(first)} - \left({tex(last)}\right) = {tex(SN)}"))
    if b == sp.oo:
        r = sp.limit(SN, Nn, sp.oo)
        steps.append(Step(T("On fait tendre %(n)s vers l'infini :", n=m(Nn)), rf"\lim_{{N \to \infty}} S_N = {tex(r)}"))
    else:
        r = sp.simplify(SN.subs(Nn, b))
        steps.append(Step(T("Pour %(n)s :", n=m(sp.Eq(Nn, b))), rf"S = {tex(r)}"))
    return steps, r


# ================================================================== entry point

def sum_steps(f, k, a, b) -> list[Step]:
    f = sp.sympify(f)
    if f.free_symbols - {k}:
        raise NoSteps()
    if not f.has(k):
        if b == sp.oo:
            raise NoSteps()
        N = sp.simplify(b - a + 1)
        return [Step(T("Somme de %(n)s termes tous égaux à %(c)s :", n=m(N), c=m(f)),
                     rf"{_sum_tex(f, k, a, b)} = {tex(N)} \times {paren(f)} = {tex(sp.expand(N * f))}")]
    for method in (_geometric, _power_sums, _telescoping):
        try:
            out = method(f, k, a, b)
        except (NotImplementedError, ValueError, TypeError, ZeroDivisionError, sp.PolynomialError):
            out = None
        if out:
            steps, r = out
            ref = sp.Sum(f, (k, a, b)).doit()
            if r == sp.oo:
                if ref.has(sp.Sum) or ref in (sp.oo, -sp.oo, sp.zoo):
                    return steps
                raise NoSteps()
            if ref.has(sp.Sum) or not _same(r, ref):
                raise NoSteps()
            return steps
    raise NoSteps()
