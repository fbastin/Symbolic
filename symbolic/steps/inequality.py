"""Step-by-step inequalities in one variable.

Linear inequalities (isolate the unknown, flip the sign when dividing by a
negative number), absolute values |a x + b| compared with a constant, and
rational inequalities by a sign table. The set read from the steps is checked
against SymPy before anything is shown.
"""

from __future__ import annotations

import sympy as sp

from ..i18n import T
from .algebra import _or
from .core import NoSteps, Step, m, tex, transpose_array

_FLIP = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
_TEX = {"<": "<", ">": ">", "<=": r"\leq", ">=": r"\geq"}


def _rel(lhs, op, rhs) -> str:
    return f"{tex(lhs)} {_TEX[op]} {tex(rhs)}"


def _half_line(c, op):
    return {"<": sp.Interval.open(-sp.oo, c), "<=": sp.Interval(-sp.oo, c),
            ">": sp.Interval.open(c, sp.oo), ">=": sp.Interval(c, sp.oo)}[op]


def _set_step(S, x) -> Step:
    if S == sp.S.EmptySet:
        return Step(T("Ensemble des solutions :"), r"S = \varnothing")
    if S == sp.S.Reals:
        return Step(T("Ensemble des solutions :"), r"S = \mathbb{R}")
    return Step(T("Ensemble des solutions :"), rf"S = {tex(S)}")


# ================================================================== linear

def _solve_linear(F, op, x, steps, show_move=True):
    """F op 0 with F = a x + b: append the steps, return the solution set."""
    a, b = F.coeff(x, 1), F.coeff(x, 0)
    if show_move:
        steps.append(Step(T("On regroupe les termes en %(x)s dans le membre de gauche et les constantes à droite :", x=m(x)),
                          _rel(a * x, op, -b)))
    c = sp.simplify(-b / a)
    if a == 1:
        return _half_line(c, op)
    if a > 0:
        steps.append(Step(T("On divise par %(a)s, qui est positif : le sens de l'inégalité ne change pas.", a=m(a)), _rel(x, op, c)))
        return _half_line(c, op)
    steps.append(Step(T("On divise par %(a)s, qui est négatif : le sens de l'inégalité change.", a=m(a)), _rel(x, _FLIP[op], c)))
    return _half_line(c, _FLIP[op])


# ================================================================== absolute value

def _abs_steps(u, op, c, x):
    u = sp.expand(u)
    if not (u.is_polynomial(x) and sp.degree(u, x) == 1):
        raise NoSteps()
    a, b = u.coeff(x, 1), u.coeff(x, 0)
    root = sp.simplify(-b / a)
    steps = []
    if op in ("<", "<="):
        if c < 0 or (c == 0 and op == "<"):
            steps.append(Step(T("Une valeur absolue est toujours positive ou nulle : aucune solution.")))
            return steps, sp.S.EmptySet
        if c == 0:
            steps.append(Step(T("Une valeur absolue est nulle seulement quand son contenu est nul :"), rf"{tex(u)} = 0 \iff {tex(x)} = {tex(root)}"))
            return steps, sp.FiniteSet(root)
        o = _TEX[op]
        steps.append(Step(T("Être à distance au plus %(c)s de 0, c'est être compris entre %(m)s et %(c)s :", c=m(c), m=m(-c)),
                          rf"{_rel(sp.Abs(u), op, c)} \iff {tex(-c)} {o} {tex(u)} {o} {tex(c)}"))
        lo, hi = -c - b, c - b
        if b != 0:
            steps.append(Step(T("On ajoute %(b)s aux trois membres :", b=m(-b)), rf"{tex(lo)} {o} {tex(a * x)} {o} {tex(hi)}"))
        lo, hi = sp.simplify(lo / a), sp.simplify(hi / a)
        if a < 0:
            lo, hi = hi, lo
            steps.append(Step(T("On divise par %(a)s, qui est négatif : les inégalités changent de sens.", a=m(a)),
                              rf"{tex(lo)} {o} {tex(x)} {o} {tex(hi)}"))
        elif a != 1:
            steps.append(Step(T("On divise par %(a)s, qui est positif :", a=m(a)), rf"{tex(lo)} {o} {tex(x)} {o} {tex(hi)}"))
        strict = op == "<"
        return steps, sp.Interval(lo, hi, strict, strict)
    # > or >=
    if c < 0 or (c == 0 and op == ">="):
        steps.append(Step(T("Une valeur absolue est toujours positive ou nulle : tout réel convient.")))
        return steps, sp.S.Reals
    if c == 0:
        steps.append(Step(T("Une valeur absolue est strictement positive sauf quand son contenu est nul :"),
                          rf"{tex(u)} \neq 0 \iff {tex(x)} \neq {tex(root)}"))
        return steps, sp.S.Reals - sp.FiniteSet(root)
    lo_op = "<" if op == ">" else "<="
    steps.append(Step(T("Être à distance plus de %(c)s de 0, c'est être en dessous de %(m)s ou au-dessus de %(c)s :", c=m(c), m=m(-c)),
                      rf"{_rel(sp.Abs(u), op, c)} \iff " + _or(_rel(u, lo_op, -c), _rel(u, op, c))))
    s1, s2 = [], []
    S1 = _solve_linear(u + c, lo_op, x, s1)
    S2 = _solve_linear(u - c, op, x, s2)
    steps.append(Step(T("Première inéquation %(e)s :", e=r"\(" + _rel(u, lo_op, -c) + r"\)"), sub=s1,
                      latex=rf"{tex(x)} \in {tex(S1)}"))
    steps.append(Step(T("Seconde inéquation %(e)s :", e=r"\(" + _rel(u, op, c) + r"\)"), sub=s2,
                      latex=rf"{tex(x)} \in {tex(S2)}"))
    steps.append(Step(T("On réunit les deux ensembles.")))
    return steps, sp.Union(S1, S2)


# ================================================================== sign table

def _test_point(a, b):
    if a == -sp.oo and b == sp.oo:
        return sp.S.Zero
    if a == -sp.oo:
        return b - 1
    if b == sp.oo:
        return a + 1
    return (a + b) / 2


def _sign_table(F, op, x, steps):
    N, D = sp.fraction(sp.together(F))
    N, D = sp.expand(N), sp.expand(D)
    if not (N.is_polynomial(x) and D.is_polynomial(x)) or not N.has(x) and not D.has(x):
        raise NoSteps()
    cN, fN = sp.factor_list(N, x)
    cD, fD = sp.factor_list(D, x)
    coeff = sp.simplify(cN / cD)
    if coeff == -1 and any(k == 1 and sp.degree(f, x) == 1 for f, k in fN):      # -(x - 1) -> (1 - x)
        i = next(i for i, (f, k) in enumerate(fN) if k == 1 and sp.degree(f, x) == 1)
        fN = list(fN)
        fN[i] = (sp.expand(-fN[i][0]), 1)
        coeff = sp.S.One
    factors = [(f, k, False) for f, k in fN] + [(f, k, True) for f, k in fD]
    if not factors or len(factors) > 5:
        raise NoSteps()
    zeros, poles, first = set(), set(), {}
    for f, _k, den in factors:
        poly = sp.Poly(f, x)
        rts = [r for r in sp.solve(f, x) if r.is_real]
        if len(set(rts)) != poly.count_roots():
            raise NoSteps()
        (poles if den else zeros).update(rts)
        first[f] = min((float(r) for r in rts), default=float("inf"))
    factors.sort(key=lambda t: first[t[0]])
    zeros -= poles
    crit = sorted(zeros | poles, key=lambda v: float(v))
    if len(crit) > 6:
        raise NoSteps()
    factored = coeff * sp.Mul(*[f**k for f, k, d in factors if not d]) / sp.Mul(*[f**k for f, k, d in factors if d])
    if sp.srepr(factored) != sp.srepr(F):
        steps.append(Step(T("On factorise :"), rf"{tex(factored)} {_TEX[op]} 0"))
    if crit:
        lines = []
        if zeros:
            v = ", ".join(m(z) for z in sorted(zeros, key=float))
            lines.append(T("%(v)s : zéros du numérateur", v=v) if len(zeros) > 1 else T("%(v)s : zéro du numérateur", v=v))
        if poles:
            v = ", ".join(m(z) for z in sorted(poles, key=float))
            lines.append(T("%(v)s : valeurs interdites", v=v) if len(poles) > 1 else T("%(v)s : valeur interdite", v=v))
        steps.append(Step(T("Valeurs critiques — %(l)s.", l=" ; ".join(lines))))
    pts = [-sp.oo] + crit + [sp.oo]
    gaps = [_test_point(a, b) for a, b in zip(pts, pts[1:])]

    def sign(v):
        return "+" if v > 0 else "-" if v < 0 else "0"

    def fmt(v):
        return r"-\infty" if v == -sp.oo else r"+\infty" if v == sp.oo else tex(v)

    head = []
    for i, p in enumerate(pts):
        head.append(fmt(p))
        if i < len(gaps):
            head.append("")
    rows = []
    shown = list(factors)
    if coeff.is_number and coeff < 0:
        rows.append(tex(coeff) + " & " + " & ".join("-" if i % 2 else "" for i in range(len(head))))
    for f, k, den in shown:
        cells = []
        for i, p in enumerate(pts):
            cells.append("0" if p in crit and f.subs(x, p) == 0 else "")
            if i < len(gaps):
                cells.append(sign(sp.N((f**k).subs(x, gaps[i]))))
        label = tex(f**k) if k > 1 else tex(f)
        rows.append(label + " & " + " & ".join(cells))
    final, good = [], []
    for i, p in enumerate(pts):
        final.append(r"\|" if p in poles else "0" if p in zeros else "")
        if i < len(gaps):
            s_ = sign(sp.N(F.subs(x, gaps[i])))
            final.append(s_)
            if (s_ == "+" and op in (">", ">=")) or (s_ == "-" and op in ("<", "<=")):
                good.append(sp.Interval.open(pts[i], pts[i + 1]))
    rows.append(rf"\text{{{T('signe')}}} & " + " & ".join(final))
    table = (r"\begin{array}{c|" + "c" * len(head) + "}" + tex(x) + " & " + " & ".join(head) + r" \\ \hline "
             + r" \\ ".join(rows[:-1]) + r" \\ \hline " + rows[-1] + r"\end{array}")
    steps.append(Step(T("Tableau de signes (règle des signes d'un produit ou d'un quotient) :"), table, narrow=transpose_array(table)))
    S = sp.Union(*good) if good else sp.S.EmptySet
    if op in ("<=", ">="):
        S = sp.Union(S, sp.FiniteSet(*zeros))
    want = {">": T("strictement positive"), ">=": T("positive ou nulle"), "<": T("strictement négative"),
            "<=": T("négative ou nulle")}[op]
    steps.append(Step(T("On garde les intervalles où l'expression est %(w)s.", w=want)))
    return S


# ================================================================== entry point

def inequality_steps(rel, x) -> list[Step]:
    op = getattr(rel, "rel_op", None)
    if op not in _TEX:
        raise NoSteps()
    lhs, rhs = rel.lhs, rel.rhs
    if rhs.has(sp.Abs) and not lhs.has(sp.Abs):
        lhs, rhs, op = rhs, lhs, _FLIP[op]
    steps = []
    if isinstance(lhs, sp.Abs) and rhs.is_number and rhs.is_real:
        more, S = _abs_steps(lhs.args[0], op, rhs, x)
        steps += more
    else:
        F = lhs if rhs == 0 else sp.expand(lhs - rhs)
        if F.has(sp.Abs) or not F.is_rational_function(x):
            raise NoSteps()
        Ft = sp.together(F)
        if Ft.is_polynomial(x) and sp.degree(sp.expand(Ft), x) == 1:
            S = _solve_linear(sp.expand(Ft), op, x, steps, show_move=True)
        else:
            if rhs != 0:
                steps.append(Step(T("On se ramène à une comparaison avec 0 :"), rf"{tex(Ft)} {_TEX[op]} 0"))
            S = _sign_table(Ft, op, x, steps)
    ref = sp.solve_univariate_inequality(rel, x, relational=False, domain=sp.S.Reals)
    if sp.Complement(S, ref) != sp.S.EmptySet or sp.Complement(ref, S) != sp.S.EmptySet:
        raise NoSteps()
    steps.append(_set_step(S, x))
    return steps
