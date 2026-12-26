"""Non-linear differential equations step by step, and the entry point of the ODE steps.

First order, after the linear, separable and Bernoulli cases of :mod:`.ode`: exact equations (as written or after
an integrating factor μ(x) or μ(y)), homogeneous equations y' = F(y/x), equations y' = F(ax + by + c), Riccati
equations (a particular solution is looked for among simple forms) and Clairaut equations. Second order: the order
is reduced when y is absent (p = y') or when x is absent (p = y' as a function of y).

Every method checks its result by substitution and raises :class:`NoSteps` on any doubt. :func:`ode_solve` also
returns the solutions it found, which the engine shows when SymPy's ``dsolve`` fails or answers in complex form.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step
from .ode import m, tex
from .ode import (_bernoulli, _check, _constant_coeff, _first_linear, _initial, _linear, _plain, _separable,
                  _separable_ics)

_SOFT = (NoSteps, NotImplementedError, sp.PolynomialError, ValueError, TypeError, ZeroDivisionError,
         AttributeError, IndexError, KeyError, RecursionError, ArithmeticError)


@dataclass
class Found:
    steps: list
    explicit: list = field(default_factory=list)   # y = … for each branch (after the initial conditions, if any)
    consts: list = field(default_factory=list)     # free constants, in the order C1, C2
    implicit: sp.Eq | None = None                  # F(x, y) = C, with y as Symbol(fn), when no explicit form
    label: str | None = None                       # the method, for the classification (None: SymPy's label)
    ics_done: bool = False
    separable: bool = False
    caption: str | None = None                     # e.g. « si C1 > 0 », shown with the solutions


# ================================================================== helpers

def _shown(e, ys, fn):
    """The plain symbols _y0, _y1 … as y, y' … for display."""
    return e.subs({s: sp.Symbol(fn + "'" * k) for k, s in enumerate(ys)})


def _rhs(G, ys):
    """G = 0 solved for y': the unique h(x, y) with y' = h."""
    sol = sp.solve(G, ys[1])
    if len(sol) != 1 or sol[0].has(ys[1]):
        raise NoSteps()
    return sp.simplify(sol[0])


def _mn(G, ys):
    """G = 0 written M(x, y) + N(x, y) y' = 0, with the denominators cleared."""
    num = sp.expand(sp.fraction(sp.together(G))[0])
    try:
        P = sp.Poly(num, ys[1])
    except sp.PolynomialError:
        raise NoSteps()
    if P.degree() != 1:
        raise NoSteps()
    return sp.expand(P.coeff_monomial(1)), sp.expand(P.coeff_monomial(ys[1]))


def _clean(e):
    """No unevaluated integral, no piecewise, no complex unit: otherwise no readable step."""
    if e.has(sp.Integral, sp.Piecewise, sp.I, sp.zoo, sp.nan):
        raise NoSteps()
    return e


def _ok(G, ys, x, sol, positive=False):
    """Check by substitution, for x > 0 when ``positive``."""
    if positive:
        xp = sp.Symbol(x.name, positive=True)
        return _check(G.subs(x, xp), ys, xp, sol.subs(x, xp))
    return _check(G, ys, x, sol)


def _implicit_ok(R, h, x, y, positive=False):
    """The level curves R(x, y) = C are solutions of y' = h: R_x + R_y h = 0 (for x > 0 when ``positive``)."""
    if positive:
        xp = sp.Symbol(x.name, positive=True)
        R, h, x = R.subs(x, xp), h.subs(x, xp), xp
    try:
        return sp.simplify(sp.diff(R, x) + sp.diff(R, y) * h) == 0
    except Exception:
        return False


def _explicit(R, y, C):
    """Solve R(x, y) = C for y when it is easy (y appears once, or R is at most quadratic in y)."""
    try:
        deg = sp.Poly(R, y).degree()
    except sp.PolynomialError:
        deg = None
    if (deg is None and R.count(y) != 1) or (deg is not None and deg > 2):
        return []
    try:
        sols = sp.solve(sp.Eq(R, C), y)
    except NotImplementedError:
        return []
    return [sp.simplify(s) for s in sols[:2] if not s.has(sp.I)]


def _branches(fn, sols):
    return r",\quad ".join(f"{fn} = {tex(s)}" for s in sols)


# ================================================================== exact equations

def _integrating_factor(M, N, x, y, fn, Y):
    """μ(x) when (M_y − N_x)/N depends on x only, μ(y) when (N_x − M_y)/M depends on y only."""
    v = tex(x)
    My, Nx = sp.diff(M, y), sp.diff(N, x)
    steps = [Step(T("Elle n'est pas exacte :"),
                  rf"\frac{{\partial M}}{{\partial {fn}}} = {tex(My.subs(y, Y))} \neq "
                  rf"\frac{{\partial N}}{{\partial {v}}} = {tex(Nx.subs(y, Y))}")]
    r = sp.simplify((My - Nx) / N)
    if r != 0 and not r.has(y):
        var, shown = x, rf"\frac{{1}}{{N}}\left(\frac{{\partial M}}{{\partial {fn}}} - \frac{{\partial N}}{{\partial {v}}}\right)"
    else:
        r = sp.simplify((Nx - My) / M)
        if r == 0 or r.has(x):
            raise NoSteps()
        var, shown = y, rf"\frac{{1}}{{M}}\left(\frac{{\partial N}}{{\partial {v}}} - \frac{{\partial M}}{{\partial {fn}}}\right)"
    I = _clean(sp.integrate(r, var))
    mu = sp.simplify(sp.exp(I))
    _clean(mu)
    w = fn if var == y else v
    steps.append(Step(T("Le rapport %(r)s ne dépend que de %(v)s : un facteur intégrant est", r=r"\(" + shown + " = " + tex(r.subs(y, Y)) + r"\)",
                        v=m(Y if var == y else x)),
                      rf"\mu({w}) = e^{{\int {tex(r.subs(y, Y))}\,d{w}}} = {tex(mu.subs(y, Y))}"))
    return mu, steps


def _exact(G, ys, x, fn, C, K):
    M, N = _mn(G, ys)
    y, Y, v = ys[0], sp.Symbol(fn), tex(x)
    if not (M.has(y) or N.has(y)):
        raise NoSteps()
    S = lambda e: tex(sp.expand(e).subs(y, Y))  # noqa: E731
    head = Step(T("On écrit l'équation sous la forme %(f)s :", f=rf"\(M({v}, {fn}) + N({v}, {fn})\,{fn}' = 0\)"),
                rf"M = {S(M)},\quad N = {S(N)}")
    label = T("Équation exacte")
    steps = [head]
    if sp.simplify(sp.diff(M, y) - sp.diff(N, x)) != 0:
        mu, more = _integrating_factor(M, N, x, y, fn, Y)
        M, N = sp.expand(sp.simplify(mu * M)), sp.expand(sp.simplify(mu * N))
        if sp.simplify(sp.diff(M, y) - sp.diff(N, x)) != 0:
            raise NoSteps()
        steps += more
        steps.append(Step(T("On multiplie l'équation par %(mu)s :", mu=m(mu.subs(y, Y))), rf"M = {S(M)},\quad N = {S(N)}"))
        label = T("Équation rendue exacte par un facteur intégrant")
    My = sp.simplify(sp.diff(M, y))
    steps.append(Step(T("L'équation est exacte :"),
                      rf"\frac{{\partial M}}{{\partial {fn}}} = \frac{{\partial N}}{{\partial {v}}} = {S(My)}"))
    P = _clean(sp.integrate(M, x))
    Py = sp.expand(sp.diff(P, y))
    hp = sp.simplify(N - Py)
    if hp.has(x):
        raise NoSteps()
    H = _clean(sp.integrate(hp, y))
    F = sp.expand(P + H)
    if sp.simplify(sp.diff(F, x) - M) != 0 or sp.simplify(sp.diff(F, y) - N) != 0:
        raise NoSteps()
    steps.append(Step(T("On cherche %(F)s telle que %(a)s et %(b)s. En intégrant M par rapport à %(v)s :",
                        F=rf"\(F({v}, {fn})\)", a=rf"\(\frac{{\partial F}}{{\partial {v}}} = M\)",
                        b=rf"\(\frac{{\partial F}}{{\partial {fn}}} = N\)", v=m(x)),
                      rf"F({v}, {fn}) = {S(P)} + h({fn})"))
    lhs = rf"{S(Py)} + h'({fn})" if Py != 0 else rf"h'({fn})"
    steps.append(Step(T("On dérive par rapport à %(y)s et on identifie avec N :", y=m(Y)),
                      rf"{lhs} = {S(N)} \iff h'({fn}) = {S(hp)}"))
    steps.append(Step(T("On intègre (une primitive suffit) :"), rf"h({fn}) = {S(H)},\qquad F({v}, {fn}) = {S(F)}"))
    steps.append(Step(T("Les solutions sont les courbes de niveau %(f)s :", f=rf"\(F({v}, {fn}) = {tex(C)}\)"),
                      rf"{S(F)} = {tex(C)}"))
    G0 = sp.simplify(-M / N)
    good = [s for s in _explicit(F, y, C) if _check(G, ys, x, s)]
    if good:
        steps.append(Step(T("On exprime %(y)s :", y=m(Y)), _branches(fn, good)))
        return Found(steps, good, [C], label=label)
    if not _implicit_ok(F, G0, x, y):
        raise NoSteps()
    return Found(steps, [], [C], implicit=sp.Eq(F.subs(y, Y), C), label=label)


# ================================================================== homogeneous: y' = F(y/x)

def _homogeneous(G, ys, x, fn, C, K):
    h = _rhs(G, ys)
    y, Y, v = ys[0], sp.Symbol(fn), tex(x)
    if not h.has(y) or not h.has(x):
        raise NoSteps()
    V = sp.Symbol("v")
    F = sp.simplify(h.subs(y, V * x))
    positive = False
    if F.has(x):
        xp = sp.Symbol(x.name, positive=True)
        F = sp.simplify(h.subs(x, xp).subs(y, V * xp))
        if F.has(xp):
            raise NoSteps()
        positive = True
    g = sp.simplify(F - V)
    if not F.has(V) or g == 0:
        raise NoSteps()
    vs = sp.symbols("_v0:2")
    X = sp.Symbol(x.name, positive=True) if positive else x
    sub, branches, consts, relation = _separable(X * vs[1] - g.subs(V, vs[0]), vs, X, "v", C=C, K=K, tidy=True)
    if positive:
        branches = [b.subs(X, x) for b in branches] if branches else branches
        relation = relation.subs(X, x)
    text = T("On pose %(v)s, soit %(y)s ; alors %(d)s et l'équation devient :",
             v=m(sp.Eq(V, Y / x)), y=m(sp.Eq(Y, V * x)), d=rf"\({fn}' = v + {v}\,v'\)")
    if positive:
        text = T("On se place sur %(i)s.", i=rf"\({v} > 0\)") + " " + text
    steps = [Step(T("Équation homogène : %(f)s ne dépend que du rapport %(r)s.", f=m(sp.Symbol(fn + "'")), r=m(Y / x)),
                  rf"{fn}' = {tex(h.subs(y, Y))}"),
             Step(text, rf"v + {v}\,v' = {tex(F)} \iff {v}\,v' = {tex(g)}")]
    if branches:
        sols = [sp.simplify(x * b) for b in branches]
        good = [s for s in sols if _ok(G, ys, x, s, positive)]
        if not good:
            raise NoSteps()
        steps.append(Step(T("Équation à variables séparables en %(v)s :", v=m(V)), sub=sub,
                          latex=r",\quad ".join(f"v = {tex(b)}" for b in branches)))
        steps.append(Step(T("On revient à %(y)s :", y=m(sp.Eq(Y, V * x))), _branches(fn, good)))
        return Found(steps, good, consts, label=T("Équation homogène du premier ordre"))
    R = (relation.lhs - relation.rhs).subs(V, Y / x)
    if not _implicit_ok(R.subs(Y, y), h, x, y, positive):
        raise NoSteps()
    steps.append(Step(T("Équation à variables séparables en %(v)s :", v=m(V)), sub=sub))
    steps.append(Step(T("On revient à %(v)s ; les solutions vérifient, sous forme implicite :", v=m(sp.Eq(V, Y / x))),
                      rf"{tex(relation.lhs.subs(V, Y / x))} = {tex(relation.rhs)}"))
    return Found(steps, [], consts, implicit=sp.Eq(relation.lhs.subs(V, Y / x), relation.rhs),
                 label=T("Équation homogène du premier ordre"))


# ================================================================== y' = F(ax + by + c)

def _linear_argument(G, ys, x, fn, C, K):
    h = _rhs(G, ys)
    y, Y = ys[0], sp.Symbol(fn)
    hx, hy = sp.diff(h, x), sp.diff(h, y)
    if hx == 0 or hy == 0:
        raise NoSteps()
    r = sp.simplify(hx / hy)
    if r.free_symbols or r == 0:
        raise NoSteps()
    h = min((h, sp.factor(h)), key=sp.count_ops)          # (x + y + 1)^2 rather than its expansion
    inner = None
    for sub in sp.preorder_traversal(h):
        if isinstance(sub, sp.Add) and sub.has(x) and sub.has(y):
            try:
                P = sp.Poly(sub, x, y)
            except sp.PolynomialError:
                continue
            if P.total_degree() == 1 and P.coeff_monomial(y) != 0 and \
                    sp.simplify(P.coeff_monomial(x) / P.coeff_monomial(y) - r) == 0:
                inner = sub
                break
    if inner is None:
        inner = y + r * x
    P = sp.Poly(inner, x, y)
    if P.coeff_monomial(x).could_extract_minus_sign():     # u = x - y rather than y - x
        inner, P = -inner, -P
    a, b = P.coeff_monomial(x), P.coeff_monomial(y)
    shown = sp.Add(*[t for t in (a * x, b * Y, P.coeff_monomial(1)) if t != 0], evaluate=False)
    U = sp.Symbol("u")
    y_of_u = (U - (inner - b * y)) / b
    Fu = sp.simplify(h.subs(y, y_of_u))
    if Fu.has(x):
        raise NoSteps()
    rhs = sp.simplify(a + b * Fu)
    us = sp.symbols("_u0:2")
    sub, branches, consts, relation = _separable(us[1] - rhs.subs(U, us[0]), us, x, "u", C=C, K=K, tidy=True)
    du = sp.Eq(sp.Symbol("u'"), a + b * sp.Symbol(fn + "'"))
    u_tex = sp.latex(shown, order="none")
    steps = [Step(T("Le second membre ne dépend que de %(u)s :", u=rf"\({u_tex}\)"), rf"{fn}' = {tex(h.subs(y, Y))}"),
             Step(T("On pose %(u)s ; alors %(d)s et l'équation devient :", u=rf"\(u = {u_tex}\)", d=m(du)),
                  rf"u' = {tex(rhs)}")]
    label = T("Équation de la forme %(f)s", f=f"{fn}' = f(a{x} + b{fn} + c)")
    terms = sorted(sp.Add.make_args(sp.expand(y_of_u)), key=lambda t: (t.could_extract_minus_sign(), not t.has(U), not t.has(x)))
    back = rf"{fn} = {sp.latex(sp.Add(*terms, evaluate=False), order='none')}"     # y = x - u, y = u - x - 1
    if branches:
        sols = [min((r, sp.simplify(r)), key=sp.count_ops) for r in (sp.expand(y_of_u).subs(U, s) for s in branches)]
        good = [s for s in sols if _check(G, ys, x, s)]
        if not good:
            raise NoSteps()
        steps.append(Step(T("Équation à variables séparables en %(u)s :", u=m(U)), sub=sub,
                          latex=r",\quad ".join(f"u = {tex(s)}" for s in branches)))
        steps.append(Step(T("On revient à %(y)s :", y=rf"\({back}\)"), _branches(fn, good)))
        return Found(steps, good, consts, label=label)
    R = (relation.lhs - relation.rhs).subs(U, inner)
    if not _implicit_ok(R, h, x, y):
        raise NoSteps()
    steps.append(Step(T("Équation à variables séparables en %(u)s :", u=m(U)), sub=sub))
    implicit = sp.Eq(relation.lhs.subs(U, inner.subs(y, Y)), relation.rhs)
    steps.append(Step(T("On revient à %(v)s ; les solutions vérifient, sous forme implicite :", v=rf"\(u = {u_tex}\)"),
                      rf"{tex(implicit.lhs)} = {tex(implicit.rhs)}"))
    return Found(steps, [], consts, implicit=implicit, label=label)


# ================================================================== Riccati

def _riccati_particular(G, ys, h, x):
    """A particular solution among k, kx + l, k/x, k e^x, k e^(-x): (trial, values, solution)."""
    k, l = sp.symbols("k l")
    E = sp.Symbol("_E")
    for trial in (k, k * x + l, k / x, k * sp.exp(x), k * sp.exp(-x)):
        unknowns = [s for s in (k, l) if trial.has(s)]
        resid = sp.together(sp.diff(trial, x) - h.subs(ys[0], trial))
        num = sp.fraction(sp.together(sp.expand(sp.fraction(resid)[0]).subs(sp.exp(x), E)))[0]
        try:
            eqs = [e for e in sp.Poly(sp.expand(num), x, E).coeffs() if e != 0]
        except sp.PolynomialError:
            continue
        cands = []
        for sol in sp.solve(eqs, unknowns, dict=True):
            if set(sol) != set(unknowns) or not all(val.is_real for val in sol.values()):
                continue
            y1 = sp.simplify(trial.subs(sol))
            if y1 != 0 and _check(G, ys, x, y1):
                cands.append((sp.count_ops(y1), str(y1), trial, sol, y1))
        if cands:
            return min(cands, key=lambda c: c[:2])[2:]
    raise NoSteps()


def _riccati(G, ys, x, fn, C, K):
    h = sp.expand(_rhs(G, ys))
    y, Y, v = ys[0], sp.Symbol(fn), tex(x)
    try:
        P = sp.Poly(h, y)
    except sp.PolynomialError:
        raise NoSteps()
    if P.degree() != 2:
        raise NoSteps()
    c, b, a = (sp.simplify(P.coeff_monomial(y**k)) for k in (2, 1, 0))
    if a == 0 or not any(t.has(x) for t in (a, b, c)):
        raise NoSteps()
    trial, values, y1 = _riccati_particular(G, ys, h, x)
    Y1 = sp.Symbol(fn + "_1")
    z = sp.Symbol("z")
    zs = sp.symbols("_z0:2")
    bz = sp.simplify(b + 2 * c * y1)
    Gz = sp.expand(zs[1] + bz * zs[0] + c)
    lin = _linear(Gz, zs)
    if not lin:
        raise NoSteps()
    sub, zgen, consts = _first_linear(Gz, zs, *lin, x, "z", C=C)
    general = sp.simplify(y1 + 1 / zgen)
    if not _check(G, ys, x, general):
        raise NoSteps()
    vals = r",\quad ".join(f"{tex(u)} = {tex(w)}" for u, w in values.items())
    steps = [Step(T("Équation de Riccati %(f)s :", f=rf"\({fn}' = a({v}) + b({v})\,{fn} + c({v})\,{fn}^2\)"),
                  rf"{fn}' = {tex(h.subs(y, Y))}"),
             Step(T("On cherche une solution particulière simple, de la forme %(t)s. En remplaçant et en identifiant :",
                    t=m(sp.Eq(Y1, trial))), rf"{vals}\qquad {fn}_1 = {tex(y1)}"),
             Step(T("On pose %(s)s : les termes sans %(z)s se simplifient et %(z)s vérifie une équation linéaire :",
                    s=m(sp.Eq(Y, Y1 + 1 / z)), z=m(z)), rf"z' = {tex(sp.expand(-bz * z - c))}"),
             Step(T("Équation linéaire du premier ordre en %(z)s :", z=m(z)), sub=sub, latex=rf"z = {tex(zgen)}"),
             Step(T("On revient à %(y)s (la solution particulière %(y1)s est aussi solution) :",
                    y=m(sp.Eq(Y, Y1 + 1 / z)), y1=m(sp.Eq(Y1, y1))), rf"{fn} = {tex(general)}")]
    return Found(steps, [general], consts, label=T("Équation de Riccati"))


# ================================================================== Clairaut: y = x y' + f(y')

def _clairaut(G, ys, x, fn, C, K):
    y, p = ys
    try:
        P = sp.Poly(G, y)
    except sp.PolynomialError:
        raise NoSteps()
    if P.degree() != 1:
        raise NoSteps()
    f = sp.expand(-P.coeff_monomial(1) / P.coeff_monomial(y) - x * p)
    if f.has(x) or f.has(y) or not f.has(p):
        raise NoSteps()
    fp = sp.diff(f, p)
    if not fp.has(p):
        raise NoSteps()
    general = sp.expand(C * x + f.subs(p, C))
    if not _check(G, ys, x, general):
        raise NoSteps()
    Y, Yp, Ypp, v = sp.Symbol(fn), sp.Symbol(fn + "'"), sp.Symbol(fn + "''"), tex(x)
    steps = [Step(T("Équation de Clairaut %(f)s, avec %(g)s :", f=rf"\({fn} = {v}\,{fn}' + f({fn}')\)",
                    g=rf"\(f(p) = {tex(f.subs(p, sp.Symbol('p')))}\)"), rf"{fn} = {tex(x * Yp + f.subs(p, Yp))}"),
             Step(T("On dérive les deux membres :"),
                  rf"{fn}' = {fn}' + {v}\,{fn}'' + f'({fn}')\,{fn}'' \iff {fn}''\left({tex(x + fp.subs(p, Yp))}\right) = 0"),
             Step(T("Si %(c)s, %(d)s est une constante %(C)s : on obtient une famille de droites.",
                    c=m(sp.Eq(Ypp, 0)), d=m(Yp), C=m(C)), rf"{fn} = {tex(general)}")]
    singular = []
    try:
        roots = sp.solve(x + fp, p)
    except NotImplementedError:
        roots = []
    for r in roots[:2]:
        ys_ = sp.simplify(x * r + f.subs(p, r))
        if not ys_.has(sp.I) and _check(G, ys, x, ys_):
            singular.append((r, ys_))
    if singular:
        steps.append(Step(T("Sinon, %(c)s donne %(p)s : c'est la solution singulière, enveloppe de ces droites.",
                            c=m(sp.Eq(x + fp.subs(p, Yp), 0)), p=r",\ ".join(m(sp.Eq(Yp, r)) for r, _ in singular)),
                          _branches(fn, [s for _, s in singular])))
    return Found(steps, [general] + [s for _, s in singular], [C], label=T("Équation de Clairaut"))


# ================================================================== first order: dispatch

def _first_order(G, ys, x, fn, C=None, K=None, tidy=False) -> Found:
    lin = _linear(G, ys)
    if lin:
        steps, general, consts = _first_linear(G, ys, *lin, x, fn, C=C)
        return Found(steps, [general], consts)          # no label: SymPy's classification is as precise
    try:
        steps, branches, consts, relation = _separable(G, ys, x, fn, C=C, K=K, tidy=tidy)
        return Found(steps, branches or [], consts, implicit=None if branches else relation, separable=True)
    except _SOFT:
        pass
    try:
        steps, general, consts = _bernoulli(G, ys, x, fn, C=C)
        return Found(steps, [general], consts)
    except _SOFT:
        pass
    for method in (_linear_argument, _exact, _homogeneous, _riccati, _clairaut):
        try:
            return method(G, ys, x, fn, C or sp.Symbol("C"), K)
        except _SOFT:
            continue
    raise NoSteps()


# ================================================================== second order: reduction of the order

def _missing_y(G, ys, x, fn) -> Found:
    """y absent: z = y' satisfies a first-order equation, then y = ∫ z."""
    if G.has(ys[0]):
        raise NoSteps()
    zs = sp.symbols("_r0:2")
    Gz = G.subs({ys[2]: zs[1], ys[1]: zs[0]})
    C1, C2 = sp.symbols("C1 C2")
    inner = _first_order(Gz, zs, x, "z", C=C1, K=sp.Symbol("K1"), tidy=True)
    if not inner.explicit:
        raise NoSteps()
    Y, Z, Yp = sp.Symbol(fn), sp.Symbol("z"), sp.Symbol(fn + "'")
    try:
        shown = rf"z' = {tex(_rhs(Gz, zs).subs(zs[0], Z))}"
    except NoSteps:
        shown = rf"{tex(_shown(Gz, zs, 'z'))} = 0"
    prims, caption = [], None
    for z in inner.explicit:
        I = _clean(sp.integrate(z, x))
        c = next((c for c in inner.consts if I.has(sp.sqrt(-1 / c))), None)
        if c is not None:                       # ∫ dx/(x² + 2C1): the usual form needs C1 > 0
            cp = sp.Symbol(c.name, positive=True)
            I = _clean(sp.integrate(z.subs(c, cp), x)).subs(cp, c)
            caption = T("si %(c)s", c=f"{c} > 0")
        prims.append(min((I, sp.simplify(I)), key=sp.count_ops))
    sols = [I + C2 for I in prims]
    if not all(_check(G, ys, x, s) for s in sols):
        raise NoSteps()
    steps = [Step(T("%(y)s n'apparaît pas : on pose %(p)s, et l'équation devient du premier ordre en %(q)s :",
                    y=m(Y), p=m(sp.Eq(Z, Yp)), q=m(Z)), shown),
             Step(T("On résout cette équation du premier ordre :"), sub=inner.steps,
                  latex=r",\quad ".join(f"z = {tex(z)}" for z in inner.explicit)),
             Step(T("On intègre %(p)s :", p=m(sp.Eq(Yp, Z))) if caption is None else
                  T("On intègre %(p)s, en se plaçant dans le cas %(c)s :", p=m(sp.Eq(Yp, Z)), c=m(inner.consts[0] > 0)),
                  _branches(fn, sols))]
    return Found(steps, sols, inner.consts + [C2], caption=caption, label=T("Équation d'ordre 2 sans %(y)s : on pose %(p)s", y=fn, p=f"z = {fn}'"))


def _missing_x(G, ys, x, fn) -> Found:
    """x absent: z = y' as a function of y, y'' = z dz/dy; then y' = z(y) is of the first order."""
    if G.has(x) or not G.has(ys[0]):
        raise NoSteps()
    Y, Z, Yp, v = sp.Symbol(fn), sp.Symbol("z"), sp.Symbol(fn + "'"), tex(x)
    zs = sp.symbols("_r0:2")
    Gz = G.subs({ys[2]: zs[0] * zs[1], ys[1]: zs[0], ys[0]: Y})
    h1 = _rhs(Gz, zs)
    C1, C2 = sp.symbols("C1 C2")
    inner = _first_order(zs[1] - h1, zs, Y, "z", C=C1, K=sp.Symbol("K1"), tidy=True)
    if not inner.explicit or len(inner.explicit) > 2:
        raise NoSteps()
    chain = dict(x=m(x), p=m(sp.Eq(Z, Yp)), y=m(Y), d=rf"\({fn}'' = \frac{{dz}}{{d{fn}}}\,\frac{{d{fn}}}{{d{v}}} = z\,z'\)",
                 q=rf"\(z' = \frac{{dz}}{{d{fn}}}\)")
    if sp.simplify(Gz.subs({zs[0]: 0})) == 0:
        text = T("%(x)s n'apparaît pas : on pose %(p)s, vue comme fonction de %(y)s, d'où %(d)s (avec %(q)s). "
                 "Hors des fonctions constantes (%(z)s), qui sont solutions, l'équation devient :", z=m(sp.Eq(Z, 0)), **chain)
    else:
        text = T("%(x)s n'apparaît pas : on pose %(p)s, vue comme fonction de %(y)s, d'où %(d)s (avec %(q)s). "
                 "L'équation devient :", **chain)
    steps = [Step(text, rf"z' = {tex(h1.subs(zs[0], Z))}"),
             Step(T("On résout cette équation du premier ordre :"), sub=inner.steps,
                  latex=r",\quad ".join(f"z = {tex(z)}" for z in inner.explicit))]
    sols, consts, caption = [], None, None
    for z in inner.explicit:
        second, text = None, T("Il reste l'équation du premier ordre %(e)s :", e=m(sp.Eq(Yp, z)))
        prim = sp.integrate(1 / z, Y) if z.has(Y) else sp.S.Zero          # quick look before the costly solve
        if not any(prim.has(sp.sqrt(-1 / c), sp.Piecewise) for c in inner.consts):
            try:
                second = _first_order(ys[1] - z.subs(Y, ys[0]), ys[:2], x, fn, C=C2, K=sp.Symbol("K2"), tidy=True)
                if not second.explicit or any(e.has(sp.I) or e.has(sp.sqrt(-1 / c)) for e in second.explicit for c in inner.consts):
                    second = None
            except _SOFT:
                pass
        if second is None:                      # y' = y² + C1: the usual family needs C1 > 0
            c = inner.consts[0]
            cp = sp.Symbol(c.name, positive=True)
            second = _first_order(ys[1] - z.subs({Y: ys[0], c: cp}), ys[:2], x, fn, C=C2, K=sp.Symbol("K2"), tidy=True)
            if not second.explicit:
                raise NoSteps()
            second.explicit = [e.subs(cp, c) for e in second.explicit]
            text = T("Il reste l'équation du premier ordre %(e)s ; on se place dans le cas %(c)s :", e=m(sp.Eq(Yp, z)), c=m(c > 0))
            caption = T("si %(c)s", c=f"{c} > 0")
        steps.append(Step(text, sub=second.steps, latex=_branches(fn, second.explicit)))
        sols += second.explicit
        consts = inner.consts + [c for c in second.consts if c not in inner.consts]
    if not all(_check(G, ys, x, _clean(s)) for s in sols):
        raise NoSteps()
    if len(inner.explicit) > 1:
        steps.append(Step(T("Solutions :"), _branches(fn, sols)))
    return Found(steps, sols, consts, caption=caption,
                 label=T("Équation autonome d'ordre 2 : on pose %(p)s, fonction de %(y)s", p=f"z = {fn}'", y=fn))


# ================================================================== initial conditions

def _real_form(e, x, at):
    """-ln(x − 1) + iπ  ->  -ln(1 − x): the logarithms of quantities that are negative at the initial point."""
    logs = [g for g in e.atoms(sp.log) if g.args[0].subs(x, at).is_negative]
    if not logs:
        return None, []
    r = sp.expand(e.xreplace({g: sp.log(sp.expand(-g.args[0])) + sp.I * sp.pi for g in logs}))
    return (None, []) if r.has(sp.I) else (r, logs)


def _initial_branches(found, ics, Y, x, fn, G, ys):
    """Fix the constants on the first branch that satisfies the conditions."""
    for b in found.explicit:
        try:
            more, final = _initial(b, found.consts, ics, Y, x, fn)
        except _SOFT:
            continue
        if final.has(sp.I):
            key = next(iter(ics))
            at = key.args[2][0] if isinstance(key, sp.Subs) else key.args[0]
            real, logs = _real_form(final, x, at)
            if real is None or not _check(G, ys, x, real):
                continue
            more.append(Step(T("Pour rester dans les réels près de %(x)s, on écrit %(l)s :",
                               x=m(sp.Eq(x, at)),
                               l=", ".join(m(sp.Eq(g, sp.log(sp.expand(-g.args[0])) + sp.I * sp.pi, evaluate=False)) for g in logs)),
                             rf"{fn}({tex(x)}) = {tex(real)}"))
            final = real
        if _meets(final, ics, x):
            found.steps += more
            # a solution without constant (Clairaut's singular solution) may meet the conditions too
            others = [o for o in found.explicit if o is not b and not any(o.has(c) for c in found.consts) and _meets(o, ics, x)]
            for o in others:
                found.steps.append(Step(T("%(s)s vérifie aussi ces conditions : la solution n'est pas unique.",
                                          s=m(sp.Eq(sp.Symbol(fn), o)))))
            found.explicit, found.consts, found.ics_done = [final] + others, [], True
            return found
    return found


def _meets(sol, ics, x):
    for key, val in ics.items():
        k, at = (key.args[0].derivative_count, key.args[2][0]) if isinstance(key, sp.Subs) else (0, key.args[0])
        if sp.simplify(sp.diff(sol, x, k).subs(x, at) - val) != 0:
            return False
    return True


def _initial_implicit(found, ics, x, fn):
    """F(x, y) = C: the condition y(x0) = y0 gives C = F(x0, y0)."""
    if len(ics) != 1 or len(found.consts) != 1:
        return found
    (key, val), = ics.items()
    if isinstance(key, sp.Subs):
        return found
    at, C, Y = key.args[0], found.consts[0], sp.Symbol(fn)
    c = sp.simplify(found.implicit.lhs.subs({x: at, Y: val}) - (found.implicit.rhs - C).subs(x, at))
    rel = sp.Eq(found.implicit.lhs, found.implicit.rhs.subs(C, c))
    found.steps.append(Step(T("Condition initiale %(c)s :", c=m(sp.Eq(sp.Symbol(f"{fn}({tex(at)})"), val))),
                            rf"{tex(C)} = {tex(c)}"))
    found.steps.append(Step(T("Solution du problème de Cauchy, sous forme implicite :"), rf"{tex(rel.lhs)} = {tex(rel.rhs)}"))
    found.implicit, found.consts, found.ics_done = rel, [], True
    return found


# ================================================================== entry point

def ode_solve(eq, Y, x, ics=None) -> Found:
    F = eq.lhs - eq.rhs
    order = sp.ode_order(F, Y(x))
    if order < 1 or order > 4:
        raise NoSteps()
    fn = Y.__name__
    G, ys = _plain(F, Y, x, order)
    lin = _linear(G, ys)
    ics = ics or {}
    if order == 1:
        found = _first_order(G, ys, x, fn)
        if found.separable:
            if found.explicit and ics:
                more, final = _separable_ics(found.explicit, found.consts[0], ics, x, fn)
                found.steps += more
                if final is not None:
                    found.explicit, found.consts, found.ics_done = [final], [], True
            return found
    elif lin and all(not c.has(x) and c.is_number for c in lin[0]):
        steps, general, consts = _constant_coeff(G, ys, *lin, x, fn)
        found = Found(steps, [general], consts)
    elif order == 2:
        try:
            found = _missing_y(G, ys, x, fn)
        except _SOFT:
            found = _missing_x(G, ys, x, fn)
    else:
        raise NoSteps()
    if not ics:
        return found
    if found.label is None:                     # linear, Bernoulli, constant coefficients: as before, NoSteps on failure
        more, final = _initial(found.explicit[0], found.consts, ics, Y, x, fn)
        found.steps += more
        found.explicit, found.consts, found.ics_done = [final], [], True
        return found
    if found.explicit:
        return _initial_branches(found, ics, Y, x, fn, G, ys)
    if found.implicit is not None:
        return _initial_implicit(found, ics, x, fn)
    return found


def ode_steps(eq, Y, x, ics=None) -> list[Step]:
    return ode_solve(eq, Y, x, ics).steps


def ode_equations(found, Y, x, ics=None):
    """The solutions found, as equations with the constants named C1, C2 (None when unusable)."""
    if ics and not found.ics_done:
        return None
    names = {c: sp.Symbol(f"C{i + 1}") for i, c in enumerate(found.consts)}
    Ys = sp.Symbol(Y.__name__)
    if found.explicit:
        return [sp.Eq(Y(x), e.xreplace(names)) for e in found.explicit]
    if found.implicit is not None:
        return [sp.Eq(found.implicit.lhs.xreplace(names).subs(Ys, Y(x)), found.implicit.rhs.xreplace(names))]
    return None
