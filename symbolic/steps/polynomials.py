"""Step-by-step polynomial long division, partial fractions, completing the square and rational simplification."""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step, m, paren, pm, tex

# ================================================================== long division


def poly_division_steps(A, B, x) -> list[Step]:
    """Long division of A by B: one line per new term of the quotient."""
    pa, pb = sp.Poly(sp.expand(A), x), sp.Poly(sp.expand(B), x)
    if pb.is_zero or pb.degree() < 1 or pa.degree() < pb.degree() or pa.degree() > 12:
        raise NoSteps()
    lead_b = pb.LT()
    lead_b = lead_b[1] * x ** lead_b[0][0]
    steps = [Step(T("On divise %(a)s par %(b)s en éliminant à chaque étape le terme de plus haut degré.",
                    a=m(pa.as_expr()), b=m(pb.as_expr())))]
    r, q = pa, sp.Poly(0, x)
    while not r.is_zero and r.degree() >= pb.degree():
        lt = r.LT()
        lead_r = lt[1] * x ** lt[0][0]
        t = sp.simplify(lead_r / lead_b)
        sub = sp.Poly(sp.expand(t * pb.as_expr()), x)
        new = r - sub
        steps.append(Step(T("%(r)s divisé par %(b)s donne %(t)s ; on soustrait %(s)s :",
                            r=m(lead_r), b=m(lead_b), t=m(t), s=r"\(" + pm(t) + r"\," + paren(pb.as_expr()) + r"\)"),
                          rf"{paren(r.as_expr())} - {paren(sub.as_expr())} = {tex(new.as_expr())}"))
        q, r = q + sp.Poly(t, x), new
        if len(steps) > 14:
            raise NoSteps()
    Q, R = q.as_expr(), r.as_expr()
    if sp.expand(Q * B + R - A) != 0:
        raise NoSteps()
    why = T("Le reste %(r)s est de degré inférieur à celui du diviseur : on s'arrête.", r=m(R)) if R != 0 else \
        T("Le reste est nul : la division tombe juste.")
    steps.append(Step(why))
    steps.append(Step(T("Conclusion (dividende = diviseur × quotient + reste) :"),
                      rf"{tex(sp.expand(A))} = {paren(sp.expand(B))}\,{paren(Q)}" + (rf" + {pm(R)}" if R != 0 else "")))
    return steps


# ================================================================== partial fractions

def _factor_terms(D, x):
    """Irreducible factors of D over Q with their multiplicities, as (factor, power) pairs, and the constant."""
    c, fl = sp.factor_list(sp.expand(D), x)
    return c, [(sp.expand(f), k) for f, k in fl]


def partial_fraction_steps(f, x) -> list[Step]:
    f = sp.cancel(sp.together(f))
    N, D = sp.fraction(f)
    if not (N.is_polynomial(x) and D.is_polynomial(x)) or sp.degree(D, x) < 1 or sp.degree(D, x) > 6:
        raise NoSteps()
    steps: list[Step] = []
    E = sp.S.Zero
    if sp.degree(N, x) >= sp.degree(D, x):
        E, R = sp.div(N, D, x)
        steps.append(Step(T("Le degré du numérateur est supérieur ou égal à celui du dénominateur : "
                            "on effectue d'abord la division euclidienne."), sub=poly_division_steps(N, D, x),
                          latex=rf"{tex(f)} = {tex(E)} + \frac{{{tex(R)}}}{{{tex(D)}}}"))
        N = R
    c, factors = _factor_terms(D, x)
    if any(sp.degree(p, x) > 2 for p, _ in factors):
        raise NoSteps()
    Dfact = sp.Mul(*[p**k for p, k in factors])
    steps.append(Step(T("On factorise le dénominateur :"), rf"{tex(D)} = {tex(sp.factor(D))}"))
    scale = sp.S.One / c
    if c != 1:                       # N / (c Π) = (1/c) N / Π
        steps.append(Step(T("On met la constante %(c)s en facteur :", c=m(scale)),
                          rf"\frac{{{tex(N)}}}{{{tex(D)}}} = {tex(scale)} \cdot \frac{{{tex(N)}}}{{{tex(Dfact)}}}"))
    names = iter("ABCDEFGHJKLMNPQRSTUVW")
    unknowns, ansatz_terms = [], []
    for p, k in factors:
        for j in range(1, k + 1):
            if sp.degree(p, x) == 1:
                a = sp.Symbol(next(names))
                unknowns.append(a)
                ansatz_terms.append(a / p**j)
            else:
                a, b = sp.Symbol(next(names)), sp.Symbol(next(names))
                unknowns += [a, b]
                ansatz_terms.append((a * x + b) / p**j)
    if len(unknowns) > 8:
        raise NoSteps()
    ansatz = sp.Add(*ansatz_terms)
    rule = T("À chaque facteur %(l)s correspond un terme %(lt)s ; à chaque facteur irréductible %(q)s, un terme %(qt)s.",
             l=r"\((x - a)^k\)", lt=r"\(\frac{A}{(x - a)^k}\)", q=r"\((x^2 + px + q)^k\)", qt=r"\(\frac{Bx + C}{(x^2 + px + q)^k}\)")
    steps.append(Step(rule, rf"\frac{{{tex(N)}}}{{{tex(Dfact)}}} = " + " + ".join(_frac_tex(t, x) for t in ansatz_terms)))
    # identify the coefficients
    poly_eq = sp.expand(sp.cancel(ansatz * Dfact) - N)
    coeffs = sp.Poly(poly_eq, x).all_coeffs()
    eqs = [sp.Eq(sp.expand(cf), 0) for cf in coeffs if sp.expand(cf) != 0]
    simple_roots = [p for p, k in factors if k == 1 and sp.degree(p, x) == 1]
    sol = sp.solve(eqs, unknowns, dict=True)
    if not sol:
        raise NoSteps()
    sol = sol[0]
    if len(simple_roots) == len(factors):      # distinct linear factors: cover-up rule
        sub = []
        for p, a in zip(simple_roots, unknowns):
            r = sp.solve(p, x)[0]
            other = sp.cancel(Dfact / p)
            sub.append(Step(T("Pour %(a)s : on multiplie par %(p)s puis on pose %(x)s.", a=m(a), p=m(p),
                              x=m(sp.Eq(x, r, evaluate=False))),
                            rf"{tex(a)} = \left.\frac{{{tex(N)}}}{{{tex(sp.factor(other))}}}\right|_{{{tex(x)} = {tex(r)}}} = {tex(sol[a])}"))
        steps.append(Step(T("Méthode de la « couverture » (facteurs simples) :"), sub=sub))
    else:
        num_expr = sp.expand(sp.cancel(ansatz * Dfact))
        powers = sp.Poly(num_expr, x).all_coeffs()
        deg = len(powers) - 1
        terms = [rf"{paren(cf)}{tex(x**(deg - i)) if deg - i else ''}" for i, cf in enumerate(powers) if cf != 0]
        steps.append(Step(T("On réduit au même dénominateur et on identifie les numérateurs :"),
                          rf"{tex(N)} = " + " + ".join(terms)))
        sys_tex = r"\begin{cases}" + r" \\ ".join(f"{tex(e.lhs)} = {tex(e.rhs)}" for e in eqs) + r"\end{cases}"
        steps.append(Step(T("On identifie les coefficients de chaque puissance de %(x)s :", x=m(x)), sys_tex))
        steps.append(Step(T("On résout ce système :"), r",\; ".join(f"{tex(u)} = {tex(sol.get(u, 0))}" for u in unknowns)))
    result = E + scale * ansatz.subs(sol)
    if sp.simplify(result - sp.apart(f, x)) != 0 and sp.simplify(result - f) != 0:
        raise NoSteps()
    steps.append(Step(T("D'où la décomposition :"), rf"{tex(f)} = {tex(sp.apart(f, x))}"))
    return steps


def _frac_tex(t, x):
    n, d = sp.fraction(t)
    return rf"\frac{{{tex(n)}}}{{{tex(d)}}}"


# ================================================================== completing the square

def complete_square_steps(P, x) -> list[Step]:
    P = sp.expand(P)
    try:
        poly = sp.Poly(P, x)
    except sp.PolynomialError:
        raise NoSteps()
    if poly.degree() != 2:
        raise NoSteps()
    a, b, c = poly.all_coeffs()
    h = sp.simplify(b / (2 * a))
    k = sp.simplify(c - b**2 / (4 * a))
    steps = []
    if a != 1:
        steps.append(Step(T("On met le coefficient dominant %(a)s en facteur :", a=m(a)),
                          rf"{tex(P)} = {pm(a)}\left({tex(sp.expand(P / a))}\right)"))
    inner_b = sp.simplify(b / a)
    steps.append(Step(T("On reconnaît le début du carré %(sq)s :",
                        sq=m(sp.Eq(sp.Pow(x + h, 2, evaluate=False), x**2 + inner_b * x + h**2, evaluate=False))),
                      rf"{tex(x**2 + inner_b * x)} = {paren(x + h)}^2 - {pm(h**2)}"))
    steps.append(Step(T("On remplace et on regroupe les constantes :"),
                      (rf"{tex(P)} = {pm(a)}\left[{paren(x + h)}^2 - {pm(h**2)}" + (rf" + {pm(sp.simplify(c / a))}" if c != 0 else "") + r"\right]"
                       if a != 1 else rf"{tex(P)} = {paren(x + h)}^2 - {pm(h**2)}" + (rf" + {pm(c)}" if c != 0 else ""))))
    final = sp.Mul(a, sp.Pow(x + h, 2, evaluate=False), evaluate=False) + k if a != 1 else sp.Pow(x + h, 2, evaluate=False) + k
    if sp.expand(final - P) != 0:
        raise NoSteps()
    steps.append(Step(T("Forme canonique :"), rf"{tex(P)} = {tex(final)}"))
    steps.append(Step(T("Le sommet de la parabole est %(s)s.", s=m(sp.Tuple(-h, k)))))
    return steps


# ================================================================== rational simplification

def rational_simplify_steps(f, x) -> list[Step]:
    N, D = sp.fraction(sp.together(f))
    N, D = sp.expand(N), sp.expand(D)
    if not (N.is_polynomial(x) and D.is_polynomial(x)) or not D.has(x):
        raise NoSteps()
    fN, fD = sp.factor(N), sp.factor(D)
    g = sp.gcd(N, D)
    if g.is_number:
        raise NoSteps()
    steps = [Step(T("On factorise le numérateur et le dénominateur :"),
                  rf"\frac{{{tex(N)}}}{{{tex(D)}}} = \frac{{{tex(fN)}}}{{{tex(fD)}}}")]
    excluded = sorted({r for r in sp.solve(D, x) if r.is_real}, key=lambda v: float(v))
    if excluded:
        steps.append(Step(T("Valeurs interdites (le dénominateur s'annule) : %(v)s.",
                            v=", ".join(m(sp.Eq(x, r, evaluate=False)) for r in excluded))))
    result = sp.cancel(N / D)
    steps.append(Step(T("On simplifie par le facteur commun %(g)s, non nul sur le domaine :", g=m(sp.factor(g))),
                      rf"\frac{{{tex(fN)}}}{{{tex(fD)}}} = {tex(sp.factor(result))}"))
    if sp.simplify(result - N / D) != 0:
        raise NoSteps()
    return steps
