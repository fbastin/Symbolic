"""Step-by-step expansion and factoring of polynomials, gradients and linear differential systems."""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .algebra import _quadratic, _rational_root
from .calculus import derivative_steps
from .core import NoSteps, Step, m, paren, pm, tex

# ================================================================== expansion


def _by_degree(terms):
    """Terms of a sum, highest degree first (x^2, then x, then constants)."""
    def deg(t):
        syms = sorted(t.free_symbols, key=str)
        try:
            return -sp.Poly(t, *syms).total_degree() if syms else 1
        except sp.PolynomialError:
            return 0
    return sorted(terms, key=deg)


def _binomial_step(base, n):
    terms = _by_degree(sp.Add.make_args(base))
    a, b = terms[0], sp.Add(*terms[1:])
    formula = {2: r"(a + b)^2 = a^2 + 2ab + b^2", 3: r"(a + b)^3 = a^3 + 3a^2 b + 3 a b^2 + b^3"}.get(
        n, rf"(a + b)^{{{n}}} = \sum_{{k=0}}^{{{n}}} \binom{{{n}}}{{k}} a^{{{n}-k}} b^k")
    pieces = []
    for k in range(n + 1):
        factors = []
        c = sp.binomial(n, k)
        if c != 1:
            factors.append(str(c))
        if n - k:
            factors.append(paren(a) + (f"^{{{n - k}}}" if n - k > 1 else ""))
        if k:
            factors.append(paren(b) + (f"^{{{k}}}" if k > 1 else ""))
        pieces.append(r" \cdot ".join(factors))
    result = sp.expand(base**n)
    return (Step(T("Formule du binôme avec %(a)s et %(b)s :", a=m(sp.Eq(sp.Symbol("a"), a, evaluate=False)),
                   b=m(sp.Eq(sp.Symbol("b"), b, evaluate=False))), formula),
            Step(T("On remplace :"), rf"{paren(base)}^{{{n}}} = " + " + ".join(pieces)), result)


def expand_steps(e) -> list[Step]:
    e = sp.sympify(e)
    steps = []
    if e.is_Pow and e.base.is_Add and e.exp.is_Integer and 2 <= e.exp <= 8 and len(e.base.args) == 2:
        s1, s2, r = _binomial_step(e.base, int(e.exp))
        steps += [s1, s2, Step(T("On calcule chaque terme :"), rf"{tex(e)} = {tex(r)}")]
        return steps
    if not e.is_Mul:
        if e.is_Add:
            parts = [expand_steps(t) for t in e.args if (t.is_Mul or t.is_Pow) and sp.expand(t) != t]
            if not parts:
                raise NoSteps()
            for t in e.args:
                if sp.expand(t) != t:
                    steps.append(Step(T("On développe %(t)s :", t=m(t)), sub=expand_steps(t),
                                      latex=rf"{tex(t)} = {tex(sp.expand(t))}"))
            steps.append(Step(T("On regroupe les termes semblables :"), rf"{tex(e)} = {tex(sp.expand(e))}"))
            return steps
        raise NoSteps()
    factors = list(e.args)
    # powers of sums become repeated factors first
    expanded_factors = []
    for f in factors:
        if f.is_Pow and f.base.is_Add and f.exp.is_Integer and 2 <= f.exp <= 4:
            inner = sp.expand(f)
            steps.append(Step(T("On développe %(t)s :", t=m(f)), sub=expand_steps(f), latex=rf"{tex(f)} = {tex(inner)}"))
            expanded_factors.append(inner)
        else:
            expanded_factors.append(f)
    sums = [f for f in expanded_factors if f.is_Add]
    others = sp.Mul(*[f for f in expanded_factors if not f.is_Add])
    if not sums:
        raise NoSteps()
    acc = sums[0] * others if others != 1 else sums[0]
    if others != 1:
        acc = sp.expand(acc)
        steps.append(Step(T("On distribue %(c)s :", c=m(others)), rf"{pm(others)}\,{paren(sums[0])} = {tex(acc)}"))
    for s in sums[1:]:
        a_terms, b_terms = _by_degree(sp.Add.make_args(acc)), _by_degree(sp.Add.make_args(s))
        if len(a_terms) * len(b_terms) > 20:
            raise NoSteps()
        raw = " + ".join(rf"{pm(u)} \cdot {pm(v)}" for u in a_terms for v in b_terms)
        new = sp.expand(acc * s)
        steps.append(Step(T("Double distributivité : chaque terme du premier facteur multiplie chaque terme du second."),
                          rf"{paren(acc)}{paren(s)} = {raw}"))
        steps.append(Step(T("On calcule et on regroupe les termes semblables :"), rf"= {tex(new)}"))
        acc = new
    return steps


# ================================================================== factoring

def factor_poly_steps(P, x) -> list[Step]:
    P = sp.expand(P)
    poly = sp.Poly(P, x)
    if poly.degree() < 2:
        raise NoSteps()
    steps = []
    # common factor: content and a power of x
    content, prim = poly.primitive()
    low = min(mon[0] for mon in prim.monoms())
    common = content * x**low
    rest = sp.expand(P / common)
    if common != 1:
        steps.append(Step(T("On met en facteur %(c)s, commun à tous les termes :", c=m(common)),
                          rf"{tex(P)} = {pm(common)}\,{paren(rest)}"))
    rpoly = sp.Poly(rest, x)
    deg = rpoly.degree()
    factored = None
    if deg == 2:
        a, b, c = rpoly.all_coeffs()
        # remarkable identities
        if b == 0 and a.is_positive and c.is_negative and sp.sqrt(a).is_Rational and sp.sqrt(-c).is_Rational:
            u, v = sp.sqrt(a) * x, sp.sqrt(-c)
            steps.append(Step(T("Identité remarquable %(f)s :", f=r"\(a^2 - b^2 = (a - b)(a + b)\)"),
                              rf"{tex(rest)} = {paren(u)}^2 - {paren(v)}^2 = {paren(u - v)}{paren(u + v)}"))
            factored = (u - v) * (u + v)
        elif sp.sqrt(a).is_Rational and sp.sqrt(c).is_Rational and c != 0 and b**2 == 4 * a * c:
            u, v = sp.sqrt(a) * x, sp.sign(b) * sp.sqrt(c)
            steps.append(Step(T("Identité remarquable %(f)s :", f=r"\(a^2 \pm 2ab + b^2 = (a \pm b)^2\)"),
                              rf"{tex(rest)} = {paren(u + v)}^2"))
            factored = (u + v) ** 2
        else:
            sols, sub = _quadratic(rest, x)
            if not all(s.is_real for s in sols):
                steps.append(Step(T("On cherche les racines du trinôme :"), sub=sub))
                steps.append(Step(T("Pas de racine réelle : le trinôme ne se factorise pas sur ℝ.")))
                factored = rest
            else:
                steps.append(Step(T("On cherche les racines du trinôme :"), sub=sub))
                x1, x2 = sols[0], sols[-1]
                factored = a * (x - x1) * (x - x2) if len(sols) == 2 else a * (x - x1) ** 2
                steps.append(Step(T(r"Un trinôme de racines \(x_1\) et \(x_2\) s'écrit \(a(x - x_1)(x - x_2)\) :"),
                                  rf"{tex(rest)} = {tex(factored)}"))
    elif deg >= 3:
        r = _rational_root(rest, x)
        if r is None:
            raise NoSteps()
        q, rem = sp.div(sp.Poly(rest, x), sp.Poly(x - r, x))
        steps.append(Step(T("%(r)s est une racine évidente :", r=m(r)), rf"P({tex(r)}) = 0"))
        steps.append(Step(T("On divise par %(d)s :", d=m(x - r)), rf"{tex(rest)} = {paren(x - r)}\,{paren(q.as_expr())}"))
        inner = sp.factor(q.as_expr())
        if q.degree() >= 2 and inner != q.as_expr():
            steps.append(Step(T("On factorise %(q)s :", q=m(q.as_expr())), sub=factor_poly_steps(q.as_expr(), x),
                              latex=rf"{tex(q.as_expr())} = {tex(inner)}"))
        factored = (x - r) * inner
    else:
        factored = rest
    result = sp.factor(P)
    steps.append(Step(T("Forme factorisée :"), rf"{tex(P)} = {tex(result)}"))
    return steps


# ================================================================== gradient

def gradient_steps(f, V) -> list[Step]:
    steps = []
    for v in V:
        others = [w for w in V if w != v]
        d = sp.diff(f, v)
        txt_others = ", ".join(m(w) for w in others)
        try:
            sub = derivative_steps(f, v)
        except Exception:
            sub = []
        steps.append(Step(T("Dérivée partielle par rapport à %(v)s (%(o)s traité comme une constante) :", v=m(v), o=txt_others),
                          sub=sub, latex=rf"\frac{{\partial f}}{{\partial {tex(v)}}} = {tex(sp.simplify(d))}"))
    grad = [sp.simplify(sp.diff(f, v)) for v in V]
    steps.append(Step(T("On rassemble les dérivées partielles :"), r"\nabla f = \left(" + ",\\ ".join(tex(g) for g in grad) + r"\right)"))
    return steps


# ================================================================== linear systems x' = A x

def linear_system_steps(A, names, t) -> list[Step]:
    A = sp.Matrix(A)
    if A.shape != (2, 2):
        raise NoSteps()
    lam = sp.Symbol("lambda")
    steps = [Step(T("On écrit le système sous forme matricielle %(f)s :", f=r"\(X' = A X\)"),
                  rf"A = {tex(A)}")]
    cp = sp.expand((A - lam * sp.eye(2)).det())
    steps.append(Step(T("Polynôme caractéristique :"), rf"\det(A - \lambda I) = {tex(cp)}"))
    eig = sp.roots(sp.Poly(cp, lam))
    vals = list(eig.keys())
    steps.append(Step(T("Valeurs propres :"), r",\quad ".join(rf"\lambda = {tex(v)}" for v in vals)))
    C1, C2 = sp.symbols("C1 C2")
    if len(vals) == 2 and all(v.is_real for v in vals):
        vecs = []
        for v in vals:
            ns = (A - v * sp.eye(2)).nullspace()[0]
            ns = ns / sp.gcd(list(ns)) if all(c.is_Rational for c in ns) else ns
            vecs.append(ns)
            steps.append(Step(T("Vecteur propre pour %(l)s :", l=m(sp.Eq(lam, v))), rf"(A - {paren(v)} I)\,v = 0 \Rightarrow v = {tex(ns)}"))
        sol = C1 * sp.exp(vals[0] * t) * vecs[0] + C2 * sp.exp(vals[1] * t) * vecs[1]
        steps.append(Step(T("Solution générale : combinaison des solutions propres %(f)s :", f=r"\(e^{\lambda t} v\)"),
                          rf"X(t) = C_1 e^{{{tex(vals[0] * t)}}} {tex(vecs[0])} + C_2 e^{{{tex(vals[1] * t)}}} {tex(vecs[1])}"))
        steps.append(Step(T("Composante par composante :"), r" \\ ".join(
            rf"{n}(t) = {tex(sp.expand(sol[i]))}" for i, n in enumerate(names))))
        return steps
    if len(vals) == 2 and not vals[0].is_real:
        lam1 = vals[0] if sp.im(vals[0]) > 0 else vals[1]
        a_, b_ = sp.re(lam1), sp.im(lam1)
        v = (A - lam1 * sp.eye(2)).nullspace()[0]
        v = v.applyfunc(sp.simplify)
        re_v, im_v = v.applyfunc(sp.re), v.applyfunc(sp.im)
        steps.append(Step(T("Valeurs propres complexes %(l)s : on prend un vecteur propre complexe pour %(l1)s :",
                            l=m(sp.Symbol("alpha") + sp.I * sp.Symbol("beta")), l1=m(lam1)), rf"v = {tex(v)}"))
        sol1 = sp.exp(a_ * t) * (re_v * sp.cos(b_ * t) - im_v * sp.sin(b_ * t))
        sol2 = sp.exp(a_ * t) * (re_v * sp.sin(b_ * t) + im_v * sp.cos(b_ * t))
        steps.append(Step(T("Les parties réelle et imaginaire de %(f)s donnent deux solutions réelles indépendantes :",
                            f=m(sp.exp(lam1 * t) * sp.Symbol("v"))),
                          rf"X_1 = {tex(sol1.applyfunc(sp.simplify))},\quad X_2 = {tex(sol2.applyfunc(sp.simplify))}"))
        sol = C1 * sol1 + C2 * sol2
        steps.append(Step(T("Solution générale %(f)s :", f=r"\(X = C_1 X_1 + C_2 X_2\)"), r" \\ ".join(
            rf"{n}(t) = {tex(sp.simplify(sol[i]))}" for i, n in enumerate(names))))
        return steps
    raise NoSteps()
