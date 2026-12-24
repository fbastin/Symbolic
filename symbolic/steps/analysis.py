"""Step-by-step implicit derivatives, tangent lines, extrema, areas between curves,
linear recurrences and Laplace transforms."""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .calculus import derivative_steps, integral_steps
from .core import NoSteps, Step, m, paren, pm, tex

# ================================================================== implicit differentiation


def implicit_steps(F, x, y) -> list[Step]:
    """dy/dx for the curve F(x, y) = 0 (F given as lhs - rhs)."""
    Y = sp.Function(str(y))(x)
    yp = sp.Symbol(f"{y}'")
    G = F.subs(y, Y)
    dG = sp.diff(G, x).subs(sp.Derivative(Y, x), yp).subs(Y, y)
    dG = sp.expand(dG)
    steps = [Step(T("On dérive les deux membres par rapport à %(x)s, en voyant %(y)s comme une fonction de %(x)s "
                    "(dérivée d'une composée : la dérivée de %(g)s est %(gp)s) :",
                    x=m(x), y=m(y), g=m(y**2), gp=m(2 * y * yp)),
                  rf"{tex(dG)} = 0")]
    if sp.Poly(dG, yp).degree() != 1:
        raise NoSteps()
    A = dG.coeff(yp, 1)
    B = sp.expand(dG - A * yp)
    steps.append(Step(T("On regroupe les termes en %(yp)s :", yp=m(yp)), rf"{pm(A)}\,{tex(yp)} = {tex(-B)}"))
    d = sp.simplify(-B / A)
    steps.append(Step(T("On isole %(yp)s :", yp=m(yp)), rf"\frac{{dy}}{{dx}} = {tex(d)}"))
    if sp.simplify(d - sp.idiff(F, y, x)) != 0:
        raise NoSteps()
    return steps


# ================================================================== tangent line

def tangent_steps(f, x, a) -> list[Step]:
    fa = sp.simplify(f.subs(x, a))
    d = sp.diff(f, x)
    da = sp.simplify(d.subs(x, a))
    if not (fa.is_finite and da.is_finite):
        raise NoSteps()
    steps = [Step(T("Équation de la tangente en %(a)s :", a=m(sp.Eq(x, a))), r"y = f'(a)\,(x - a) + f(a)"),
             Step(T("Valeur de la fonction :"), rf"f({tex(a)}) = {tex(fa)}")]
    try:
        sub = derivative_steps(f, x, target=d)
    except NoSteps:
        sub = []
    steps.append(Step(T("Dérivée :"), sub=sub, latex=rf"f'({tex(x)}) = {tex(d)}") if sub else
                 Step(T("Dérivée :"), rf"f'({tex(x)}) = {tex(d)}"))
    steps.append(Step(T("Pente de la tangente :"), rf"f'({tex(a)}) = {tex(da)}"))
    line = sp.expand(da * (x - a) + fa)
    steps.append(Step(T("On remplace et on développe :"),
                      rf"y = {pm(da)}\,{paren(x - a)} + {pm(fa)} = {tex(line)}"))
    return steps


# ================================================================== extrema of one variable

def extrema_steps(f, x) -> list[Step]:
    d = sp.simplify(sp.diff(f, x))
    steps = [Step(T("On calcule la dérivée :"), rf"f'({tex(x)}) = {tex(d)}")]
    try:
        crit = sp.solveset(sp.Eq(d, 0), x, sp.S.Reals)
    except Exception:
        raise NoSteps()
    if not isinstance(crit, sp.FiniteSet) or len(crit) > 6:
        raise NoSteps()
    crit = sorted(crit, key=lambda v: float(v))
    if not crit:
        steps.append(Step(T("La dérivée ne s'annule pas : pas d'extremum local.")))
        return steps
    steps.append(Step(T("Points critiques (f' = 0) :"), r",\quad ".join(f"{tex(x)} = {tex(c)}" for c in crit)))
    d2 = sp.simplify(sp.diff(d, x))
    steps.append(Step(T("Dérivée seconde :"), rf"f''({tex(x)}) = {tex(d2)}"))
    lines = []
    for c in crit:
        v2 = sp.simplify(d2.subs(x, c))
        fc = sp.simplify(f.subs(x, c))
        if v2.is_positive:
            kind = T("minimum local")
            rel = ">"
        elif v2.is_negative:
            kind = T("maximum local")
            rel = "<"
        else:
            eps = sp.Rational(1, 1000)
            left, right = d.subs(x, c - eps), d.subs(x, c + eps)
            if left > 0 > right:
                kind = T("maximum local (changement de signe de f')")
            elif left < 0 < right:
                kind = T("minimum local (changement de signe de f')")
            else:
                kind = T("pas d'extremum (f' ne change pas de signe)")
            rel = None
        test = rf"f''({tex(c)}) = {tex(v2)}" + (rf" {rel} 0" if rel else "")
        lines.append(rf"{test} \;\Rightarrow\; \text{{{kind}}},\; f({tex(c)}) = {tex(fc)}")
    steps.append(Step(T("Test de la dérivée seconde en chaque point critique :"),
                      r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}"))
    return steps


# ================================================================== area between two curves

def area_between_steps(f, g, x, a, b) -> list[Step]:
    h = sp.simplify(f - g)
    if h.is_polynomial(x):
        h = sp.expand(h)
    zs = sp.solveset(sp.Eq(h, 0), x, sp.Interval.open(a, b))
    if zs != sp.S.EmptySet and (not isinstance(zs, sp.FiniteSet) or len(zs) > 6):
        raise NoSteps()
    cuts = [] if zs == sp.S.EmptySet else list(zs)
    pts = [a] + sorted(cuts, key=float) + [b]
    steps = [Step(T("L'aire entre les courbes est l'intégrale de l'écart en valeur absolue :"),
                  rf"A = \int_{{{tex(a)}}}^{{{tex(b)}}} \left|{tex(h)}\right|\,d{tex(x)}")]
    if cuts:
        steps.append(Step(T("L'écart s'annule en %(c)s : on découpe l'intervalle.", c=", ".join(m(c) for c in cuts))))
    F = sp.integrate(h, x)
    if F.has(sp.Integral):
        raise NoSteps()
    try:
        sub = integral_steps(h, x, target=F)
    except NoSteps:
        sub = []
    steps.append(Step(T("Une primitive de l'écart :"), sub=sub, latex=rf"F({tex(x)}) = {tex(F)}") if sub else
                 Step(T("Une primitive de l'écart :"), rf"F({tex(x)}) = {tex(F)}"))
    total, lines = sp.S.Zero, []
    for u, v in zip(pts, pts[1:]):
        mid = (u + v) / 2
        sign = 1 if h.subs(x, mid) >= 0 else -1
        part = sp.simplify(F.subs(x, v) - F.subs(x, u))
        total += sign * part
        rel = r"\geq" if sign > 0 else r"\leq"
        lines.append(rf"[{tex(u)}, {tex(v)}]:\quad {tex(h)} {rel} 0 \;\Rightarrow\; "
                     rf"{'' if sign > 0 else '-'}\left(F({tex(v)}) - F({tex(u)})\right) = {tex(sign * part)}")
    steps.append(Step(T("Sur chaque morceau, on intègre l'écart avec son signe :"),
                      r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}"))
    total = sp.simplify(total)
    steps.append(Step(T("On additionne :"), rf"A = {tex(total)}"))
    return steps


# ================================================================== linear recurrences

def _base(a) -> str:
    """LaTeX of the base of a power a^n: parentheses unless a is a natural number or a symbol."""
    a = sp.sympify(a)
    return tex(a) if (a.is_Integer and a >= 0) or a.is_Symbol else rf"\left({tex(a)}\right)"


def recurrence_steps(coeffs, rhs, n, ics, name="u") -> list[Step]:
    """u(n+k) = c_{k-1} u(n+k-1) + … + c_0 u(n) + rhs, with k = 1 or 2 and constant coefficients.

    ``coeffs`` is [c_0, …, c_{k-1}]; ``ics`` maps index -> value.
    """
    k = len(coeffs)
    if k not in (1, 2) or any(not sp.sympify(c).is_number for c in coeffs):
        raise NoSteps()
    u = name
    r = sp.Symbol("r")
    steps = []
    C = sp.symbols("A B")
    if k == 1:
        a = sp.sympify(coeffs[0])
        b = sp.sympify(rhs)
        if b.has(n):
            raise NoSteps()
        if b == 0:
            steps.append(Step(T("Suite géométrique de raison %(q)s :", q=m(a)), rf"{u}_n = A\,{_base(a)}^n"))
            general = C[0] * a**n
        elif a == 1:
            steps.append(Step(T("Suite arithmétique de raison %(r)s :", r=m(b)), rf"{u}_n = A + {pm(b)}\,n"))
            general = C[0] + b * n
        else:
            ell = sp.simplify(b / (1 - a))
            steps.append(Step(T("Suite arithmético-géométrique : on cherche le point fixe %(l)s :", l=r"\(\ell\)"),
                              rf"\ell = {pm(a)}\,\ell + {pm(b)} \iff \ell = {tex(ell)}"))
            steps.append(Step(T("La suite %(v)s est géométrique de raison %(q)s :", v=rf"\(v_n = {u}_n - \ell\)", q=m(a)),
                              rf"{u}_n = {tex(ell)} + A\,{_base(a)}^n"))
            general = ell + C[0] * a**n
    else:
        if sp.sympify(rhs) != 0:
            raise NoSteps()
        p, q = sp.sympify(coeffs[1]), sp.sympify(coeffs[0])
        char = r**2 - p * r - q
        steps.append(Step(T("Récurrence linéaire d'ordre 2 : on cherche des solutions %(f)s. Équation caractéristique :",
                            f=m(sp.Symbol("r") ** n)), rf"{tex(char)} = 0"))
        roots = sp.roots(sp.Poly(char, r))
        if sum(roots.values()) != 2:
            raise NoSteps()
        rs = list(roots)
        if len(rs) == 2:
            r1, r2 = rs
            if not (r1.is_real and r2.is_real):
                raise NoSteps()
            steps.append(Step(T("Deux racines distinctes :"), rf"r_1 = {tex(r1)},\quad r_2 = {tex(r2)}"))
            general = C[0] * r1**n + C[1] * r2**n
            steps.append(Step(T("Forme générale :"), rf"{u}_n = A\,{_base(r1)}^n + B\,{_base(r2)}^n"))
        else:
            r1 = rs[0]
            steps.append(Step(T("Racine double :"), rf"r = {tex(r1)}"))
            general = (C[0] + C[1] * n) * r1**n
            steps.append(Step(T("Forme générale :"), rf"{u}_n = (A + B n)\,{_base(r1)}^n"))
    if not ics:
        return steps
    eqs = [sp.Eq(general.subs(n, i), v) for i, v in sorted(ics.items())]
    unknown = [c for c in C if general.has(c)]
    sol = sp.solve(eqs, unknown, dict=True)
    if len(sol) != 1:
        raise NoSteps()
    sol = sol[0]
    steps.append(Step(T("Conditions initiales :"), r",\quad ".join(f"{tex(e.lhs)} = {tex(e.rhs)}" for e in eqs)))
    steps.append(Step(T("On résout :"), r",\quad ".join(f"{tex(c)} = {tex(v)}" for c, v in sol.items())))
    final = sp.simplify(general.subs(sol))
    if any(p_.exp == -n for p_ in final.atoms(sp.Pow)):
        # 2^(-n) √5 (…)/5: keep the sum A r1^n + B r2^n, which can be broken across lines
        final = sp.powsimp(sp.expand(general.subs(sol)), combine="base", force=True)
    steps.append(Step(T("D'où :"), rf"{u}_n = {tex(final)}"))
    # check the first terms
    vals = dict(ics)
    for i in range(max(vals) + 1, max(vals) + 5):
        if k == 1:
            vals[i] = coeffs[0] * vals[i - 1] + rhs
        else:
            vals[i] = coeffs[1] * vals[i - 1] + coeffs[0] * vals[i - 2]
    if any(sp.simplify(final.subs(n, i) - v) != 0 for i, v in vals.items()):
        raise NoSteps()
    return steps


# ================================================================== Laplace transform

_LAPLACE_TABLE = r"\mathcal{L}\{t^n\} = \frac{n!}{s^{n+1}},\quad \mathcal{L}\{e^{at}\} = \frac{1}{s - a},\quad " \
                 r"\mathcal{L}\{\sin bt\} = \frac{b}{s^2 + b^2},\quad \mathcal{L}\{\cos bt\} = \frac{s}{s^2 + b^2}"


def _laplace_term(t_expr, t, s):
    """(steps, F) for c t^n e^{at} [sin bt | cos bt]."""
    c, rest = t_expr.as_independent(t, as_Add=False)
    a, nn, trig = sp.S.Zero, 0, None
    for fct in sp.Mul.make_args(rest):
        if fct == t:
            nn += 1
        elif fct.is_Pow and fct.base == t and fct.exp.is_Integer and fct.exp > 0:
            nn += int(fct.exp)
        elif isinstance(fct, sp.exp):
            co = sp.Poly(fct.args[0], t)
            if co.degree() != 1 or co.coeff_monomial(1) != 0:
                raise NoSteps()
            a += co.coeff_monomial(t)
        elif isinstance(fct, (sp.sin, sp.cos)) and trig is None:
            co = sp.Poly(fct.args[0], t)
            if co.degree() != 1 or co.coeff_monomial(1) != 0:
                raise NoSteps()
            trig = (type(fct), co.coeff_monomial(t))
        elif fct != 1:
            raise NoSteps()
    sub = []
    if trig is None:
        base = sp.factorial(nn) / s ** (nn + 1)
        base_tex = rf"\mathcal{{L}}\{{{tex(t**nn) if nn else '1'}\}} = {tex(base)}"
    else:
        kind, b = trig
        base = b / (s**2 + b**2) if kind is sp.sin else s / (s**2 + b**2)
        base_tex = rf"\mathcal{{L}}\{{{tex(kind(b * t))}\}} = {tex(base)}"
        if nn:
            base = sp.simplify((-1) ** nn * sp.diff(base, s, nn))
            base_tex += rf",\quad \mathcal{{L}}\{{t^{{{nn}}} g(t)\}} = (-1)^{{{nn}}} G^{{({nn})}}(s) = {tex(base)}"
    sub.append(base_tex)
    F = base
    if a != 0:
        F = sp.simplify(base.subs(s, s - a))
        sub.append(rf"\mathcal{{L}}\{{e^{{{tex(a * t)}}} g(t)\}} = G({tex(s - a)}) = {tex(F)}")
    return sub, sp.simplify(c * F), c


def laplace_steps(f, t, s) -> list[Step]:
    f = sp.expand(f)
    terms = list(sp.Add.make_args(f))
    if len(terms) > 5:
        raise NoSteps()
    steps = [Step(T("Transformées usuelles :"), _LAPLACE_TABLE)]
    if len(terms) > 1:
        steps.append(Step(T("Linéarité : on transforme chaque terme séparément.")))
    total = sp.S.Zero
    for term in terms:
        sub, F, c = _laplace_term(term, t, s)
        txt = T("Terme %(t)s (décalage en fréquence pour %(e)s) :", t=m(term), e=m(sp.exp(sp.Symbol("a") * t))) \
            if len(sub) > 1 else T("Terme %(t)s :", t=m(term))
        steps.append(Step(txt, r" \\ ".join(sub) + (rf" \\ \Rightarrow {tex(c)} \cdot (\ldots) = {tex(F)}" if c != 1 else "")))
        total += F
    total = sp.simplify(total)
    ref = sp.laplace_transform(f, t, s, noconds=True)
    if sp.simplify(total - ref) != 0:
        raise NoSteps()
    steps.append(Step(T("Résultat :"), rf"\mathcal{{L}}\{{{tex(f)}\}}(s) = {tex(total)}"))
    return steps
