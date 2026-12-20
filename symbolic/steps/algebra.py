"""Step-by-step equations, linear systems, determinants and inverses."""

from __future__ import annotations

import itertools

import sympy as sp

from ..i18n import T, pick
from .core import NoSteps, Step, m, paren, tex

K = sp.Symbol("k", integer=True)


# ================================================================== helpers

def _sols_text(x, sols) -> str:
    if not sols:
        return T("Aucune solution.")
    return ", ".join(rf"\({tex(x)} = {tex(s)}\)" for s in sols)


def _or(a: str, b: str) -> str:
    """Display formula "a or b"."""
    return T(r"%(a)s \quad\text{ou}\quad %(b)s", a=a, b=b)


def _ordinal(n) -> str:
    """Index of a root as an ordinal: "4-ième" in French, "4th" (but "cube" for 3) in English."""
    n = int(n)
    suffix = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return pick(f"{n}-ième", "cube" if n == 3 else f"{n}{suffix}")


def _uniq(sols):
    out = []
    for s in sols:
        if not any(sp.simplify(s - t) == 0 for t in out):
            out.append(s)
    return out


# ================================================================== polynomial equations

def _linear(P, x, var=None):
    var = var or x
    a, b = P.coeff(x, 1), P.coeff(x, 0)
    sol = sp.simplify(-b / a)
    steps = [Step(T("Équation du premier degré : on isole %(v)s.", v=m(var)),
                  rf"{tex(a * var)} = {tex(-b)}")]
    if a != 1:
        steps.append(Step(T("On divise les deux membres par %(a)s :", a=m(a)), rf"{tex(var)} = {tex(sol)}"))
    return [sol], steps


def _quadratic(P, x, var=None):
    """Solve a x^2 + b x + c = 0 with the discriminant (or a shortcut when b or c is 0)."""
    var = var or x
    a, b, c = P.coeff(x, 2), P.coeff(x, 1), P.coeff(x, 0)
    steps = []
    if c == 0:
        inner = sp.expand(a * x + b)
        steps.append(Step(T("On factorise par %(v)s :", v=m(var)), rf"{tex(var)}\,{paren(inner.subs(x, var))} = 0"))
        steps.append(Step(T("Un produit est nul si et seulement si l'un de ses facteurs est nul :"),
                          _or(rf"{tex(var)} = 0", rf"{tex(inner.subs(x, var))} = 0")))
        sols = _uniq([sp.S.Zero, sp.simplify(-b / a)])
        return sols, steps
    if b == 0:
        r = sp.simplify(-c / a)
        steps.append(Step(T("On isole %(v)s :", v=m(var**2)), rf"{tex(var**2)} = {tex(r)}"))
        if r.is_negative:
            sols = [sp.sqrt(r), -sp.sqrt(r)]
            steps.append(Step(T(r"Un carré réel est positif : pas de solution réelle. Dans \(\mathbb{C}\) :"),
                              rf"{tex(var)} = \pm {tex(sp.sqrt(-r))}\,i"))
        else:
            sols = [-sp.sqrt(r), sp.sqrt(r)]
            steps.append(Step(T("On prend la racine carrée (deux signes possibles) :"),
                              rf"{tex(var)} = \pm {tex(sp.sqrt(r))}"))
        return _uniq(sols), steps
    D = sp.simplify(b**2 - 4 * a * c)
    steps.append(Step(T(r"Équation du second degré \(a%(v)s^2 + b%(v)s + c = 0\) avec "
                        r"\(a = %(a)s\), \(b = %(b)s\), \(c = %(c)s\).",
                        v=tex(var), a=tex(a), b=tex(b), c=tex(c))))
    steps.append(Step(T(r"On calcule le discriminant \(\Delta = b^2 - 4ac\) :"),
                      rf"\Delta = {paren(b)}^2 - 4 \cdot {paren(a)} \cdot {paren(c)} = {tex(D)}"))
    if D.is_positive:
        x1, x2 = sp.simplify((-b - sp.sqrt(D)) / (2 * a)), sp.simplify((-b + sp.sqrt(D)) / (2 * a))
        root = sp.sqrt(D)
        rt = tex(root) if root.is_Rational else rf"\sqrt{{{tex(D)}}}"
        steps.append(Step(T(r"\(\Delta > 0\) : deux solutions réelles distinctes "
                            r"\(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\)."),
                          rf"{tex(var)}_1 = \frac{{{tex(-b)} - {rt}}}{{{tex(2 * a)}}} = {tex(x1)}"
                          rf",\qquad {tex(var)}_2 = \frac{{{tex(-b)} + {rt}}}{{{tex(2 * a)}}} = {tex(x2)}"))
        return [x1, x2], steps
    if D == 0:
        x0 = sp.simplify(-b / (2 * a))
        steps.append(Step(T(r"\(\Delta = 0\) : une solution double \(x_0 = -\frac{b}{2a}\)."),
                          rf"{tex(var)}_0 = \frac{{{tex(-b)}}}{{{tex(2 * a)}}} = {tex(x0)}"))
        return [x0], steps
    if D.is_negative:
        z1, z2 = sp.simplify((-b - sp.I * sp.sqrt(-D)) / (2 * a)), sp.simplify((-b + sp.I * sp.sqrt(-D)) / (2 * a))
        steps.append(Step(T(r"\(\Delta < 0\) : pas de solution réelle ; deux solutions complexes conjuguées "
                            r"\(z_{1,2} = \frac{-b \pm i\sqrt{-\Delta}}{2a}\)."),
                          rf"z_1 = {tex(z1)},\qquad z_2 = {tex(z2)}"))
        return [z1, z2], steps
    sols = [sp.simplify((-b - sp.sqrt(D)) / (2 * a)), sp.simplify((-b + sp.sqrt(D)) / (2 * a))]
    steps.append(Step(T(r"Formule générale \(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\) :"),
                      _or(rf"{tex(var)} = {tex(sols[0])}", rf"{tex(var)} = {tex(sols[1])}")))
    return sols, steps


def _rational_root(P, x):
    poly = sp.Poly(P, x)
    if not all(c.is_Rational for c in poly.all_coeffs()):
        return None
    q = sp.ilcm(*[sp.Rational(c).q for c in poly.all_coeffs()])
    coeffs = [int(c * q) for c in poly.all_coeffs()]
    lead, const = abs(coeffs[0]), abs(coeffs[-1])
    if const == 0:
        return sp.S.Zero
    if const > 10**6 or lead > 10**6:
        return None
    ps, qs = sp.divisors(const), sp.divisors(lead)
    for p_, q_ in itertools.product(ps[:60], qs[:20]):
        for sgn in (1, -1):
            r = sp.Rational(sgn * p_, q_)
            if poly.eval(r) == 0:
                return r
    return None


def _poly(P, x, depth=0):
    """Return (solutions, steps) for the polynomial equation P(x) = 0."""
    if depth > 6:
        raise NoSteps()
    P = sp.expand(P)
    deg = sp.degree(P, x)
    if deg <= 0:
        if P == 0:
            return None, [Step(T("L'égalité est toujours vraie : tout nombre est solution."))]
        return [], [Step(T("L'égalité est impossible : aucune solution."))]
    if deg == 1:
        return _linear(P, x)
    if deg == 2:
        return _quadratic(P, x)
    poly = sp.Poly(P, x)
    # common factor x^k
    low = min(mon[0] for mon in poly.monoms())
    if low > 0:
        Q = sp.expand(P / x**low)
        sols, sub = _poly(Q, x, depth + 1)
        return _uniq([sp.S.Zero] + (sols or [])), [
            Step(T("On factorise par %(v)s :", v=m(x**low)), rf"{tex(x**low)}\,{paren(Q)} = 0"),
            Step(T(r"Produit nul : \(%(a)s = 0\) ou \(%(b)s = 0\).", a=tex(x), b=tex(Q)), None, sub)]
    # bi-quadratic a x^4 + b x^2 + c
    if deg == 4 and all(mon[0] % 2 == 0 for mon in poly.monoms()):
        X = sp.Symbol("X")
        Q = sp.expand(P.subs(x**2, X))
        Xs, sub = _quadratic(Q, X)
        steps = [Step(T(r"Équation bicarrée : on pose \(X = %(x)s^2\).", x=tex(x)), rf"{tex(Q)} = 0"),
                 Step(T("On résout en X :"), None, sub)]
        sols = []
        for Xv in Xs:
            roots = [-sp.sqrt(Xv), sp.sqrt(Xv)] if Xv != 0 else [sp.S.Zero]
            sols += roots
            steps.append(Step(T(r"\(%(x)s^2 = %(v)s\) donne %(s)s", x=tex(x), v=tex(Xv), s=_sols_text(x, _uniq(roots)))))
        return _uniq(sols), steps
    r = _rational_root(P, x)
    if r is None:
        raise NoSteps()
    Q = sp.quo(sp.Poly(P, x), sp.Poly(x - r, x)).as_expr()
    sols, sub = _poly(Q, x, depth + 1)
    return _uniq([r] + (sols or [])), [
        Step(T(r"On cherche une racine évidente : \(P(%(r)s) = 0\), donc \(%(x)s = %(r)s\) est solution.",
               r=tex(r), x=tex(x))),
        Step(T(r"On peut factoriser par \((%(f)s)\) (division euclidienne) :", f=tex(x - r)),
             rf"{tex(P)} = {paren(x - r)}{paren(Q)}"),
        Step(T(r"Produit nul : \(%(x)s = %(r)s\) ou \(%(q)s = 0\).", x=tex(x), r=tex(r), q=tex(Q)), None, sub)]


# ================================================================== isolation (x appears once)

def _isolate(L, R, x, depth=0):
    """Isolate x by applying inverse operations. Returns list of (steps, solution)."""
    if depth > 12:
        raise NoSteps()
    if L == x:
        return [([], R)]

    def go(text, L2, R2, extra=None):
        st = Step(text, rf"{tex(L2)} = {tex(R2)}")
        out = []
        for steps, sol in _isolate(L2, R2, x, depth + 1):
            out.append(([st] + (extra or []) + steps, sol))
        return out

    if L.is_Add:
        indep, dep = L.as_independent(x, as_Add=True)
        if dep.is_Add or indep == 0:
            raise NoSteps()
        if indep.could_extract_minus_sign():
            text = T("On ajoute %(t)s aux deux membres :", t=m(-indep))
        else:
            text = T("On soustrait %(t)s aux deux membres :", t=m(indep))
        return go(text, dep, sp.simplify(R - indep))
    if L.is_Mul:
        indep, dep = L.as_independent(x, as_Add=False)
        if indep == 1:
            raise NoSteps()
        return go(T("On divise les deux membres par %(a)s :", a=m(indep)), dep, sp.simplify(R / indep))
    if L.is_Pow:
        base, ex = L.as_base_exp()
        if not ex.has(x):
            if ex == -1:
                if R == 0:
                    return []
                return go(T("On passe à l'inverse :"), base, sp.simplify(1 / R))
            if ex == sp.Rational(1, 2):
                if R.is_negative:
                    return []
                return go(T(r"On élève au carré (une racine carrée vaut %(r)s \(\geq 0\)) :", r=m(R)),
                          base, sp.simplify(R**2))
            if ex.is_Integer and ex > 0:
                if ex % 2 == 0:
                    if R.is_negative:
                        return []
                    root = sp.simplify(R ** (sp.Rational(1, ex)))
                    if ex == 2:
                        pos, neg = T("Racine carrée positive :"), T("Racine carrée négative :")
                    else:
                        pos = T("Racine %(nth)s positive :", nth=_ordinal(ex))
                        neg = T("Racine %(nth)s négative :", nth=_ordinal(ex))
                    out = go(pos, base, root)
                    if root != 0:
                        out += go(neg, base, -root)
                    return out
                root = sp.simplify(sp.real_root(R, ex)) if R.is_real else R ** sp.Rational(1, ex)
                return go(T("On prend la racine %(nth)s (réelle) :", nth=_ordinal(ex)), base, root)
            if ex.is_Rational:
                return go(T("On élève à la puissance %(p)s :", p=m(1 / ex)), base, sp.simplify(R ** (1 / ex)))
            raise NoSteps()
        if not base.has(x):
            if R.is_positive is False:
                return []
            name = r"\ln" if base == sp.E else rf"\log_{{{tex(base)}}}"
            return go(T(r"On applique \(%(f)s\) aux deux membres :", f=name), ex,
                      sp.simplify(sp.log(R) if base == sp.E else sp.log(R) / sp.log(base)))
        raise NoSteps()
    if isinstance(L, sp.exp):
        if R.is_positive is False:
            return []
        return go(T(r"On applique \(\ln\) aux deux membres (la fonction exponentielle est strictement positive) :"),
                  L.args[0], sp.simplify(sp.log(R)))
    if isinstance(L, sp.log):
        return go(T(r"On applique l'exponentielle aux deux membres :"), L.args[0], sp.simplify(sp.exp(R)))
    if isinstance(L, sp.sin) and R.is_real:
        if abs(R) > 1:
            return []
        u = L.args[0]
        a = sp.asin(R)
        return (go(T(r"\(\sin u = \sin %(pa)s\) : premier cas \(u = %(a)s + 2k\pi\) :", pa=paren(a), a=tex(a)),
                   u, a + 2 * K * sp.pi)
                + go(T(r"Second cas \(u = \pi - %(pa)s + 2k\pi\) :", pa=paren(a)), u, sp.pi - a + 2 * K * sp.pi))
    if isinstance(L, sp.cos) and R.is_real:
        if abs(R) > 1:
            return []
        u = L.args[0]
        a = sp.acos(R)
        out = go(T(r"\(\cos u = \cos %(pa)s\) : premier cas \(u = %(a)s + 2k\pi\) :", pa=paren(a), a=tex(a)),
                 u, a + 2 * K * sp.pi)
        if a != 0 and a != sp.pi:
            out += go(T(r"Second cas \(u = -%(pa)s + 2k\pi\) :", pa=paren(a)), u, -a + 2 * K * sp.pi)
        return out
    if isinstance(L, sp.tan) and R.is_real:
        u = L.args[0]
        a = sp.atan(R)
        return go(T(r"\(\tan u = \tan %(pa)s\) donc \(u = %(a)s + k\pi\) :", pa=paren(a), a=tex(a)),
                  u, a + K * sp.pi)
    raise NoSteps()


# ================================================================== substitution X = e^(cx), logarithms

def _exp_substitution(lhs, rhs, x):
    """a e^(2x) + b e^x + c = 0 (or 4^x - 3·2^x + 2 = 0): put X = e^(cx), solve in X > 0, go back to x."""
    expr = sp.expand(lhs - rhs)
    exps = [a for a in expr.atoms(sp.exp) if a.has(x)]
    pows = [a for a in expr.atoms(sp.Pow) if a.exp.has(x) and not a.base.has(x)]
    if exps and pows or not (exps or pows):
        return None
    if exps:
        ks = [sp.simplify(a.args[0] / x) for a in exps]
        base = sp.E
    else:
        bases = sorted({a.base for a in pows}, key=lambda b: float(b))
        b0 = bases[0]
        if not (b0.is_Integer and b0 > 1):
            return None
        ks = []
        for a in pows:
            if not a.base.is_Integer:
                return None
            mult, exact = sp.integer_log(int(a.base), int(b0))
            if not exact:
                return None
            ks.append(sp.simplify(mult * a.exp / x))
        base = b0
    if not all(k.is_Rational and k > 0 for k in ks):
        return None
    c = ks[0]
    for k in ks[1:]:
        c = sp.gcd(c, k)
    X = sp.Symbol("X", positive=True)
    u = sp.exp(c * x) if base == sp.E else base**(c * x)
    P = expr
    for a, k in zip(exps or pows, ks):
        P = P.subs(a, X**int(k / c))
    P = sp.expand(P)
    if P.has(x) or not P.is_polynomial(X) or sp.degree(P, X) < 2:
        return None
    Xs = sp.Symbol("X")
    steps = [Step(T("On pose %(u)s, avec %(c)s :", u=m(sp.Eq(Xs, u)), c=r"\(X > 0\)"), rf"{tex(P.subs(X, Xs))} = 0")]
    cands, sub = _poly(P.subs(X, Xs), Xs)
    if cands is None:
        raise NoSteps()
    steps += sub
    sols = []
    for r in cands:
        if not (r.is_real and r > 0):
            steps.append(Step(T("%(r)s est exclue car %(c)s.", r=m(sp.Eq(Xs, r)), c=r"\(X > 0\)")))
            continue
        val = sp.simplify(sp.log(r) / (c * sp.log(base)))
        steps.append(Step(T("On revient à %(x)s :", x=m(x)), rf"{tex(u)} = {tex(r)} \iff {tex(x)} = {tex(val)}"))
        sols.append(val)
    sols = _uniq(sols)
    steps.append(Step(T("Solution(s) : %(s)s", s=_sols_text(x, sols))))
    return steps


def _log_equation(lhs, rhs, x):
    """ln A + ln B = ln C: conditions of existence, combine the logarithms, compare the arguments."""
    logs = [a for a in (lhs - rhs).atoms(sp.log) if a.has(x)]
    if len(logs) < 2 or not all(a.args[0].is_polynomial(x) for a in logs):
        return None
    L, R = sp.logcombine(sp.expand_log(lhs, force=True), force=True), sp.logcombine(sp.expand_log(rhs, force=True), force=True)
    if not isinstance(L, sp.log):
        L, R = sp.logcombine(lhs - rhs, force=True), sp.S.Zero
        if not isinstance(L, sp.log):
            return None
    if R.has(x) and not isinstance(R, sp.log):
        return None
    A = L.args[0]
    B = R.args[0] if isinstance(R, sp.log) else sp.exp(R)
    steps = [Step(T("Conditions d'existence : chaque logarithme doit avoir un argument strictement positif :"),
                  r",\quad ".join(f"{tex(a.args[0])} > 0" for a in sorted(logs, key=str)))]
    steps.append(Step(T("On regroupe les logarithmes avec %(f)s :", f=r"\(\ln a + \ln b = \ln(ab)\)"),
                      rf"\ln\left({tex(A)}\right) = " + (rf"\ln\left({tex(B)}\right)" if isinstance(R, sp.log) else tex(R))))
    P, den = sp.fraction(sp.together(A - B))
    P = sp.expand(P)
    if den.has(x) or not P.is_polynomial(x):
        return None
    steps.append(Step(T("La fonction ln est strictement croissante, donc les arguments sont égaux :"),
                      rf"{tex(A)} = {tex(B)} \iff {tex(P)} = 0"))
    cands, sub = _poly(P, x)
    if cands is None:
        raise NoSteps()
    steps += sub
    good = []
    for c in cands:
        ok = c.is_real and all(sp.simplify(a.args[0].subs(x, c)) > 0 for a in logs)
        steps.append(Step(T(r"Vérification de \(%(x)s = %(c)s\) : elle convient.", x=tex(x), c=tex(c)) if ok else
                          T("%(e)s ne vérifie pas les conditions d'existence : cette valeur est rejetée.",
                            e=m(sp.Eq(x, c)))))
        if ok:
            good.append(c)
    steps.append(Step(T("Solution(s) : %(s)s", s=_sols_text(x, good))))
    return steps


def _take_logs(lhs, rhs, x):
    """a^f(x) = b^g(x) with different numeric bases a, b > 0: take ln of both sides, the equation becomes linear."""
    def parts(e):
        c, rest = e.as_independent(x, as_Add=False)
        if isinstance(rest, sp.exp):
            return c, sp.E, rest.args[0]
        if rest.is_Pow and rest.base.is_number and rest.base.is_positive and rest.exp.has(x):
            return c, rest.base, rest.exp
        return None
    pl, pr = parts(sp.sympify(lhs)), parts(sp.sympify(rhs))
    if not pl or not pr or pl[1] == pr[1] or not (pl[0].is_positive and pr[0].is_positive):
        return None
    (cl, a, f), (cr, b, g) = pl, pr
    if not (f.is_polynomial(x) and g.is_polynomial(x) and sp.degree(f, x) <= 1 and sp.degree(g, x) <= 1):
        return None
    def ln(v):
        return sp.S.One if v == sp.E else sp.log(v)
    L = (sp.log(cl) if cl != 1 else 0) + f * ln(a)
    R = (sp.log(cr) if cr != 1 else 0) + g * ln(b)
    steps = [Step(T("Les deux membres sont strictement positifs : on prend le logarithme népérien de chaque membre "
                    "(%(r)s) :", r=r"\(\ln(a^u) = u \ln a\)"),
                  rf"{tex(L)} = {tex(R)}")]
    E = sp.expand(L - R)
    A = E.coeff(x, 1)
    B = sp.expand(E - A * x)
    if A == 0 or B.has(x):
        return None
    if A.is_number and sp.N(A) < 0:
        A, B = -A, -B
    steps.append(Step(T("On regroupe les termes en %(x)s : l'équation est du premier degré.", x=m(x)),
                      rf"x\,{paren(sp.collect(A, sp.log(a) if a != sp.E else x))} = {tex(-B)}"))
    sol = sp.Mul(-B, sp.Pow(A, -1), evaluate=False) if (-B).is_Atom or isinstance(-B, sp.log) else sp.simplify(-B / A)
    steps.append(Step(T("On divise :"), rf"{tex(x)} = {tex(sol)} \approx {sp.N(sol, 6)}"))
    if sp.N(sp.sympify(lhs).subs(x, sol) - sp.sympify(rhs).subs(x, sol), 15) > 1e-9 * (1 + abs(sp.N(sp.sympify(lhs).subs(x, sol)))):
        raise NoSteps()
    steps.append(Step(T("Solution(s) : %(s)s", s=_sols_text(x, [sol]))))
    return steps


def equation_steps(lhs, rhs, x) -> list[Step]:
    lhs, rhs = sp.sympify(lhs), sp.sympify(rhs)
    steps: list[Step] = []
    # 1) x appears on one side only, in a single "branch": isolate it
    L, R = (lhs, rhs) if lhs.has(x) else (rhs, lhs)
    if not R.has(x):
        try:
            branches = _isolate(L, R, x)
        except NoSteps:
            branches = None
        if branches:   # no branch left (x^2 = -4, e^x = -1…): let the other strategies explain why
            if len(branches) == 1:
                steps += branches[0][0]
            else:
                steps.append(Step(T("Deux cas sont possibles :") if len(branches) == 2 else
                                  T("%(n)s cas sont possibles :", n=len(branches))))
                for k, (bs, sol) in enumerate(branches, 1):
                    steps.append(Step(T("Cas %(k)s :", k=k), None, bs))
            sols = []
            for _, sol in branches:
                if sol.has(K) or sp.simplify((lhs - rhs).subs(x, sol)) == 0:
                    sols.append(sol)
                else:
                    steps.append(Step(T("Vérification : %(x)s = %(s)s ne convient pas (solution parasite).",
                                        x=m(x), s=m(sol))))
            sols = _uniq(sols)
            general = any(s.has(K) for s in sols)
            if general:
                final = T(r"Solution(s) : %(s)s, avec \(k \in \mathbb{Z}\).", s=_sols_text(x, sols))
            else:
                final = T("Solution(s) : %(s)s", s=_sols_text(x, sols))
            steps.append(Step(final))
            return steps
    # 2) one square root, x on both sides: isolate the root, square, solve, check
    roots_ = [a for a in (lhs - rhs).atoms(sp.Pow) if a.exp == sp.Rational(1, 2) and a.has(x)]
    if len(roots_) == 1:
        root = roots_[0]
        expr = sp.expand(lhs - rhs)
        coef = expr.coeff(root)
        rest = sp.expand(expr - coef * root)
        if coef != 0 and not coef.has(x) and not rest.has(root):
            other = sp.simplify(-rest / coef)
            squared = sp.expand(root.base - other**2)
            steps.append(Step(T("On isole la racine carrée :"), rf"{tex(root)} = {tex(other)}"))
            steps.append(Step(T(r"Condition : une racine carrée est positive, donc il faut \(%(o)s \geq 0\). "
                                "On élève au carré :", o=tex(other)),
                              rf"{tex(root.base)} = {tex(sp.expand(other**2))}"))
            if not squared.is_polynomial(x):
                raise NoSteps()
            label = T("On regroupe les termes :")
            if sp.Poly(squared, x).LC().is_negative:
                squared = sp.expand(-squared)
                label = T("On regroupe les termes (et on multiplie par −1) :")
            steps.append(Step(label, rf"{tex(squared)} = 0"))
            cands, sub = _poly(squared, x)
            steps += sub
            good = []
            for c in cands or []:
                ok = c.is_real and sp.simplify((lhs - rhs).subs(x, c)) == 0
                if ok:
                    text = T(r"Vérification de \(%(x)s = %(c)s\) : elle convient.", x=tex(x), c=tex(c))
                else:
                    text = T(r"Vérification de \(%(x)s = %(c)s\) : elle ne convient pas (solution parasite "
                             "introduite par l'élévation au carré).", x=tex(x), c=tex(c))
                steps.append(Step(text))
                if ok:
                    good.append(c)
            steps.append(Step(T("Solution(s) : %(s)s", s=_sols_text(x, good))))
            return steps
    # 3) exponentials of the same base, logarithms
    for special in (_take_logs, _exp_substitution, _log_equation):
        out = special(lhs, rhs, x)
        if out:
            return out
    # 4) rational equations: forbidden values, then multiply by the common denominator
    expr = sp.together(lhs - rhs)
    num, den = sp.fraction(expr)
    forbidden = []
    if den.has(x):
        forbidden = [r for r in sp.solve(den, x)]
        steps.append(Step(T("Valeurs interdites : le dénominateur %(d)s ne doit pas s'annuler, donc %(v)s.",
                            d=m(sp.factor(den)),
                            v=", ".join(rf"\({tex(x)} \neq {tex(r)}\)" for r in forbidden))))
        steps.append(Step(T("On réduit au même dénominateur et on garde le numérateur :"),
                          rf"{tex(sp.expand(num))} = 0"))
        P = sp.expand(num)
    else:
        P = sp.expand(lhs - rhs)
    if not P.is_polynomial(x):
        raise NoSteps()
    if not den.has(x):
        if sp.degree(P, x) == 1 and (lhs.has(x) and rhs.has(x) or lhs.is_Add and rhs != 0):
            pass  # _linear below already shows "a x = b"
        elif sp.srepr(P) != sp.srepr(lhs - rhs) or rhs != 0:
            steps.append(Step(T("On regroupe tous les termes dans le membre de gauche :"), rf"{tex(P)} = 0"))
    sols, sub = _poly(P, x)
    steps += sub
    if sols is None:
        return steps
    if forbidden:
        bad = [s for s in sols if any(sp.simplify(s - f) == 0 for f in forbidden)]
        if bad:
            steps.append(Step(T("On écarte les valeurs interdites : %(v)s.", v=", ".join(m(b) for b in bad))))
        sols = [s for s in sols if s not in bad]
    real = [s for s in sols if s.is_real]
    comp = [s for s in sols if s.is_real is False]
    if real and comp:
        text = T(r"Solution(s) : %(s)s (et dans \(\mathbb{C}\) : %(c)s)",
                 s=_sols_text(x, real), c=_sols_text(x, comp))
    else:
        text = T("Solution(s) : %(s)s", s=_sols_text(x, real or comp))
    steps.append(Step(text))
    return steps


# ================================================================== matrices / linear systems

def mat_tex(M, split=None) -> str:
    rows, cols = M.shape
    spec = "c" * cols if split is None else "c" * split + "|" + "c" * (cols - split)
    body = r" \\ ".join(" & ".join(tex(M[i, j]) for j in range(cols)) for i in range(rows))
    return rf"\left(\begin{{array}}{{{spec}}} {body} \end{{array}}\right)"


def _row(i):
    """Name of row i (0-based) in the row operations: L for "ligne", R for "row"."""
    return T("L_{%(i)s}", i=i + 1)


def gauss_jordan(M, n_left, split=None):
    """Reduced row echelon form of M on its n_left first columns, with explanations."""
    M = sp.Matrix(M)
    rows = M.shape[0]
    steps = []
    r = 0
    for c in range(n_left):
        if r >= rows:
            break
        piv = next((i for i in range(r, rows) if sp.simplify(M[i, c]) != 0), None)
        if piv is None:
            continue
        ops = []
        if piv != r:
            M.row_swap(r, piv)
            ops.append(rf"{_row(r)} \leftrightarrow {_row(piv)}")
        p = M[r, c]
        if p != 1:
            M[r, :] = (M[r, :] / p).applyfunc(sp.simplify)
            ops.append(rf"{_row(r)} \leftarrow {tex(1 / p)}\,{_row(r)}")
        if ops:
            steps.append(Step(T("Pivot de la colonne %(c)s : %(ops)s.", c=c + 1,
                                ops=", ".join(rf"\({o}\)" for o in ops)),
                              mat_tex(M, split)))
        ops = []
        for i in range(rows):
            f = M[i, c]
            if i != r and f != 0:
                M[i, :] = (M[i, :] - f * M[r, :]).applyfunc(sp.simplify)
                sign = "-" if not f.could_extract_minus_sign() else "+"
                coef = tex(-f if f.could_extract_minus_sign() else f)
                coef = "" if coef == "1" else coef + r"\,"
                ops.append(rf"{_row(i)} \leftarrow {_row(i)} {sign} {coef}{_row(r)}")
        if ops:
            steps.append(Step(T("On annule les autres coefficients de la colonne %(c)s : %(ops)s.", c=c + 1,
                                ops=", ".join(rf"\({o}\)" for o in ops)), mat_tex(M, split)))
        r += 1
    return M, steps


def system_steps(eqs, variables) -> list[Step]:
    exprs = [sp.expand(e.lhs - e.rhs) for e in eqs]
    for e in exprs:
        if not e.is_polynomial(*variables) or sp.Poly(e, *variables).total_degree() > 1:
            raise NoSteps()
    A, b = sp.linear_eq_to_matrix(exprs, variables)
    n = len(variables)
    Mb = A.row_join(b)
    steps = [Step(T(r"On écrit le système sous forme de matrice augmentée \((A \mid b)\) :"), mat_tex(Mb, n)),
             Step(T("Méthode du pivot de Gauss-Jordan :"), None)]
    R, ops = gauss_jordan(Mb, n, split=n)
    steps[-1].sub = ops
    steps[-1].latex = mat_tex(R, n)
    steps[-1].conclusion = T("Matrice échelonnée réduite :")
    for i in range(R.shape[0]):
        if all(R[i, j] == 0 for j in range(n)) and R[i, n] != 0:
            steps.append(Step(T(r"La ligne %(i)s se lit \(0 = %(c)s\) : le système est incompatible, "
                                "il n'a aucune solution.", i=i + 1, c=tex(R[i, n]))))
            return steps
    rank = sum(1 for i in range(R.shape[0]) if any(R[i, j] != 0 for j in range(n)))
    if rank < n:
        sol = sp.linsolve((A, b), *variables)
        steps.append(Step(T("Rang %(r)s < %(n)s inconnues : infinité de solutions, "
                            "les variables sans pivot sont libres.", r=rank, n=n),
                          tex(sol)))
        return steps
    values = [R[i, n] for i in range(n)]
    steps.append(Step(T("On lit la solution :"),
                      r",\quad ".join(f"{tex(v)} = {tex(val)}" for v, val in zip(variables, values))))
    return steps


def det_steps(M) -> list[Step]:
    n = M.shape[0]
    if n == 1:
        return [Step(T("Matrice 1×1 :"), rf"\det = {tex(M[0, 0])}")]
    if n == 2:
        a, b, c, d = M[0, 0], M[0, 1], M[1, 0], M[1, 1]
        val = sp.simplify(a * d - b * c)
        return [Step(T(r"Pour une matrice 2×2 : \(\det\begin{pmatrix} a & b \\ c & d \end{pmatrix} = ad - bc\)."),
                     rf"\det = {paren(a)} \cdot {paren(d)} - {paren(b)} \cdot {paren(c)} = {tex(val)}")]
    if n == 3:
        terms, sub = [], []
        for j in range(3):
            minor = M.minor_submatrix(0, j)
            md = sp.simplify(minor.det())
            sign = (-1) ** j
            sub.append(Step(T(r"Mineur \(M_{1%(j)s}\) (on supprime la ligne 1 et la colonne %(j)s) :", j=j + 1),
                            rf"\det {mat_tex(minor)} = {paren(minor[0, 0])} \cdot {paren(minor[1, 1])} - "
                            rf"{paren(minor[0, 1])} \cdot {paren(minor[1, 0])} = {tex(md)}"))
            terms.append((sign, M[0, j], md))
        val = sp.simplify(M.det())
        expansion = " ".join(("+ " if s > 0 and k else ("- " if s < 0 else "")) + f"{paren(a)} \\cdot {paren(md)}"
                             for k, (s, a, md) in enumerate(terms))
        return [Step(T(r"Développement selon la première ligne : "
                       r"\(\det A = a_{11} M_{11} - a_{12} M_{12} + a_{13} M_{13}\)."), None, sub),
                Step(T("On assemble :"), rf"\det A = {expansion} = {tex(val)}")]
    # n >= 4: triangularisation
    A = sp.Matrix(M)
    swaps = 0
    steps = [Step(T(r"On triangularise par le pivot de Gauss : \(L_i \leftarrow L_i - \lambda L_j\) ne change pas "
                    r"le déterminant, un échange de lignes change son signe."))]
    for c in range(n):
        piv = next((i for i in range(c, n) if A[i, c] != 0), None)
        if piv is None:
            steps.append(Step(T("Colonne %(c)s sans pivot : le déterminant est nul.", c=c + 1), r"\det A = 0"))
            return steps
        ops = []
        if piv != c:
            A.row_swap(c, piv)
            swaps += 1
            ops.append(rf"{_row(c)} \leftrightarrow {_row(piv)}")
        for i in range(c + 1, n):
            f = sp.simplify(A[i, c] / A[c, c])
            if f != 0:
                A[i, :] = (A[i, :] - f * A[c, :]).applyfunc(sp.simplify)
                ops.append(rf"{_row(i)} \leftarrow {_row(i)} - {paren(f)}\,{_row(c)}")
        if ops:
            steps.append(Step(", ".join(rf"\({o}\)" for o in ops), mat_tex(A)))
    diag = [A[i, i] for i in range(n)]
    val = sp.simplify((-1) ** swaps * sp.Mul(*diag))
    sign = "" if swaps % 2 == 0 else "-"
    steps.append(Step(T("Produit des coefficients diagonaux (%(n)s échange(s) de lignes) :", n=swaps),
                      rf"\det A = {sign}" + r" \cdot ".join(paren(d) for d in diag) + f" = {tex(val)}"))
    return steps


def inverse_steps(M) -> list[Step]:
    n = M.shape[0]
    det = sp.simplify(M.det())
    if det == 0:
        return [Step(T(r"\(\det A = 0\) : la matrice n'est pas inversible."))]
    if n == 2:
        a, b, c, d = M[0, 0], M[0, 1], M[1, 0], M[1, 1]
        adj = sp.Matrix([[d, -b], [-c, a]])
        inv = (adj / det).applyfunc(sp.simplify)
        return [Step(T(r"Pour une matrice 2×2 : \(A^{-1} = \frac{1}{ad - bc}\begin{pmatrix} d & -b \\ -c & a "
                       r"\end{pmatrix}\)."), None),
                Step(T("Déterminant :"), rf"ad - bc = {tex(det)}"),
                Step(T("D'où :"), rf"A^{{-1}} = \frac{{1}}{{{tex(det)}}}{tex(adj)} = {tex(inv)}")]
    aug = sp.Matrix(M).row_join(sp.eye(n))
    R, ops = gauss_jordan(aug, n, split=n)
    return [Step(T(r"Méthode de Gauss-Jordan sur \((A \mid I)\) : quand la partie gauche devient \(I\), "
                   r"la partie droite est \(A^{-1}\)."), mat_tex(aug, n)),
            Step(T("Opérations sur les lignes :"), None, ops),
            Step(T("On lit l'inverse dans la partie droite :"), rf"A^{{-1}} = {tex(R[:, n:])}")]
