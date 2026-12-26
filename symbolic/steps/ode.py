"""Step-by-step solutions of scalar differential equations.

Covered: first-order linear equations (homogeneous solution, then a constant
solution or variation of the constant), separable equations, and linear
equations with constant coefficients (characteristic equation, particular
solution by undetermined coefficients, superposition), followed by the
initial conditions. Every general solution is checked by substitution before
it is shown: on any doubt :class:`NoSteps` is raised and no panel appears.
"""

from __future__ import annotations

import re

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step, tidy_floats
from .core import paren as _paren
from .core import pm as _pm
from .core import tex as _tex


def tex(e) -> str:
    """LaTeX without floating-point noise (float coefficients: 1.0 P + 7.1e-15 -> P)."""
    return _tex(tidy_floats(e))


def m(e) -> str:
    return r"\(" + tex(e) + r"\)"


def paren(e) -> str:
    return _paren(tidy_floats(sp.sympify(e)))


def pm(e) -> str:
    return _pm(tidy_floats(sp.sympify(e)))


_R = sp.Symbol("r")
_LETTERS = "abcdfghk"          # unknown coefficients of a particular solution (no e)


# ================================================================== helpers

def _plain(F, Y, x, order):
    """Replace y, y', y'' … by plain symbols, highest derivative first."""
    ys = sp.symbols(f"_y0:{order + 1}")
    G = F
    for k in range(order, 0, -1):
        G = G.subs(sp.Derivative(Y(x), (x, k)), ys[k])
    G = G.subs(Y(x), ys[0])
    if G.has(Y):
        raise NoSteps()
    return sp.expand(G), ys


def _linear(G, ys):
    """G = Σ a_k y^(k) − g  ->  ([a_0 … a_n], g), or None when G is not linear in y."""
    try:
        P = sp.Poly(G, *ys)
    except sp.PolynomialError:
        return None
    if P.total_degree() > 1:
        return None
    return [sp.simplify(P.coeff_monomial(y)) for y in ys], sp.simplify(-P.coeff_monomial(1))


def _names(fn, n):
    return [fn + "'" * k for k in range(n + 1)]


def _lin_tex(coeffs, names, rhs=None):
    """a_2 y'' + a_1 y' + a_0 y (= rhs), highest order first."""
    out = ""
    for c, nm in reversed(list(zip(coeffs, names))):
        c = sp.simplify(c)
        if c == 0:
            continue
        neg = c.could_extract_minus_sign()
        a = -c if neg else c
        term = nm if a == 1 else (rf"\left({tex(a)}\right) {nm}" if a.is_Add else f"{tex(a)}\\,{nm}")
        out += ("-" if neg else "") + term if not out else (" - " if neg else " + ") + term
    out = out or "0"
    return out if rhs is None else f"{out} = {tex(rhs)}"


def _check(G, ys, x, sol):
    """True when ``sol`` satisfies G(x, y, y', …) = 0 (the constants C, K, C1… taken real if needed)."""
    if _vanishes(G, ys, x, sol):
        return True
    real = {c: sp.Symbol(c.name, real=True) for c in sol.free_symbols | G.free_symbols
            if re.fullmatch(r"[CK]\d*", c.name) and not c.is_real}
    return bool(real) and _vanishes(G.xreplace(real), ys, x, sol.xreplace(real))


def _vanishes(G, ys, x, sol):
    subs = {ys[k]: sp.diff(sol, x, k) for k in range(len(ys))}
    r = G.subs(subs)
    try:
        return sp.simplify(r) == 0 or sp.simplify(sp.expand(sp.powsimp(sp.expand(r)))) == 0
    except Exception:
        return False


def _std(fn, x):
    v = tex(x)
    return rf"\({fn}' + p({v})\,{fn} = q({v})\)"


def _ctex(C):
    """C1 -> "C_1" (the form the steps always used), other constants as SymPy prints them."""
    return re.sub(r"_\{(\d)\}", r"_\1", tex(C))


def _consts(n):
    return list(sp.symbols(f"C1:{n + 1}"))


# ================================================================== initial conditions

def _initial(general, consts, ics, Y, x, fn):
    """Steps that fix the constants from the initial conditions."""
    if not ics:
        return [], general
    eqs, lines = [], []
    for key, val in ics.items():
        if isinstance(key, sp.Subs):
            k, at = key.args[0].derivative_count, key.args[2][0]
        else:
            k, at = 0, key.args[0]
        lhs = sp.simplify(sp.diff(general, x, k).subs(x, at))
        eqs.append(sp.Eq(lhs, val))
        lines.append(rf"{fn}{chr(39) * k}({tex(at)}) = {tex(lhs)} = {tex(val)}")
    free = [c for c in consts if any(e.has(c) for e in eqs)]
    sol = sp.solve(eqs, free, dict=True)
    if len(sol) != 1:
        raise NoSteps()
    final = sp.simplify(general.subs(sol[0]))
    steps = []
    if any(isinstance(k, sp.Subs) for k in ics):
        steps.append(Step(T("On dérive la solution générale :"),
                          rf"{fn}' = {tex(sp.simplify(sp.diff(general, x)))}"))
    steps.append(Step(T("On écrit les conditions initiales :"), r" \\ ".join(lines)))
    steps.append(Step(T("On résout pour les constantes :"),
                      r",\quad ".join(f"{tex(c)} = {tex(v)}" for c, v in sol[0].items())))
    steps.append(Step(T("Solution du problème de Cauchy :"), rf"{fn}({tex(x)}) = {tex(final)}"))
    return steps, final


# ================================================================== first order, linear

def _first_linear(G, ys, coeffs, g, x, fn, C=None):
    a0, a1 = coeffs
    if a1 == 0:
        raise NoSteps()
    p, q = sp.simplify(a0 / a1), sp.simplify(g / a1)
    steps = []
    if a1 != 1:
        steps.append(Step(T("On divise par %(a)s pour obtenir la forme %(f)s :", a=m(a1), f=_std(fn, x)),
                          _lin_tex([p, 1], _names(fn, 1), q)))
    else:
        v = tex(x)
        steps.append(Step(T("Équation linéaire du premier ordre, de la forme %(f)s, avec :", f=_std(fn, x)),
                          rf"p({v}) = {tex(p)},\quad q({v}) = {tex(q)}"))
    C = C or sp.Symbol("C1")
    if p == 0:
        Q = sp.integrate(q, x)
        if Q.has(sp.Integral):
            raise NoSteps()
        general = Q + C
        steps.append(Step(T("Il suffit d'intégrer %(q)s :", q=m(q)), rf"{fn} = {tex(general)}"))
        if not _check(G, ys, x, general):
            raise NoSteps()
        return steps, general, [C]
    P = sp.simplify(sp.integrate(p, x))
    if P.has(sp.Integral):
        raise NoSteps()
    h = sp.simplify(sp.exp(-P))
    shown = rf"{fn}_h = {_ctex(C)} e^{{{tex(-P)}}}"
    if not isinstance(h, sp.exp):
        shown += rf" = {tex(C * h)}"
    steps.append(Step(T("Équation homogène %(e)s : une primitive de %(p)s est %(P)s, d'où",
                        e=r"\(" + _lin_tex([p, 1], _names(fn, 1), 0) + r"\)", p=m(p), P=m(sp.Eq(sp.Symbol("P"), P))), shown))
    if q == 0:
        general = C * h
    elif not p.has(x) and not q.has(x):
        yp = sp.simplify(q / p)
        steps.append(Step(T("Le second membre est constant : on cherche une solution constante %(f)s.", f=m(sp.Symbol(f"{fn}_p"))),
                          rf"{tex(p)}\,{fn}_p = {tex(q)} \iff {fn}_p = {tex(yp)}"))
        general = C * h + yp
    else:
        Cx = sp.Function("C")(x)
        v = tex(x)
        dC = sp.simplify(q / h)
        I = sp.integrate(dC, x)
        if I.has(sp.Integral):
            raise NoSteps()
        I = sp.simplify(I)
        yp = sp.simplify(I * h)
        steps.append(Step(T("Variation de la constante : on cherche %(f)s. En remplaçant, les termes en %(c)s se simplifient :",
                            f=m(sp.Eq(sp.Symbol(fn), Cx * h)), c=m(Cx)),
                          rf"C'({v})\,{pm(h)} = {tex(q)} \iff C'({v}) = {tex(dC)}"))
        steps.append(Step(T("On intègre (une primitive suffit) :"), rf"C({v}) = {tex(I)}"))
        steps.append(Step(T("Solution particulière :"), rf"{fn}_p = {tex(yp)}"))
        general = C * h + yp
    general = sp.expand(general) if sp.count_ops(sp.expand(general)) <= sp.count_ops(general) else general
    if q != 0:
        steps.append(Step(T("Solution générale : solution homogène + solution particulière :"),
                          rf"{fn} = {tex(general)},\quad {_ctex(C)} \in \mathbb{{R}}"))
    else:
        steps.append(Step(T("Solution générale :"), rf"{fn} = {tex(general)},\quad {_ctex(C)} \in \mathbb{{R}}"))
    if not _check(G, ys, x, general):
        raise NoSteps()
    return steps, general, [C]


# ================================================================== separable

def _separable(G, ys, x, fn, C=None, K=None, tidy=False):
    """-> steps, explicit branches (or None), [constant], implicit relation G(y) = F(x) + C.

    ``tidy`` keeps the simpler of each explicit branch and its simplified form.
    """
    sol = sp.solve(G, ys[1])
    if len(sol) != 1:
        raise NoSteps()
    h = sp.simplify(sol[0])
    sep = sp.separatevars(h, symbols=[x, ys[0]], dict=True)
    if not sep:
        raise NoSteps()
    y = sp.Symbol(fn)
    f = sp.simplify(sep[x] * sep["coeff"])
    g = sp.simplify(sep[ys[0]].subs(ys[0], y))
    if not g.has(y):
        raise NoSteps()
    steps = [Step(T("Équation à variables séparables, de la forme %(f)s :", f=rf"\({fn}' = f({tex(x)})\,g({fn})\)"),
                  rf"{fn}' = {tex(f * g) if f != 1 else tex(g)}")]
    zeros = [z for z in sp.solve(g, y) if z.is_real]
    if zeros:
        steps.append(Step(T("Les zéros de %(g)s donnent des solutions constantes :", g=m(g)),
                          r",\quad ".join(f"{fn} = {tex(z)}" for z in zeros)))
    num, den = sp.fraction(sp.together(g))
    left = rf"\frac{{d{fn}}}{{{tex(g)}}}" if den == 1 else rf"{tex(den / num) if den / num != 1 else ''}\,d{fn}"
    steps.append(Step(T("Ailleurs, on sépare les variables :"),
                      left + " = " + (rf"{tex(f)}\,d{tex(x)}" if f != 1 else rf"d{tex(x)}")))
    Gy, Fx = sp.integrate(1 / g, y), sp.integrate(f, x)
    if Gy.has(sp.Integral) or Fx.has(sp.Integral):
        raise NoSteps()
    C = C or sp.Symbol("C")
    relation = sp.Eq(Gy, Fx + C)
    steps.append(Step(T("On intègre chaque membre :"), rf"{tex(Gy)} = {tex(Fx)} + {_ctex(C)}"))
    try:
        explicit = sp.solve(sp.Eq(Gy, Fx + C), y)
    except NotImplementedError:
        explicit = []
    K = K or sp.Symbol("K")
    good = []
    for s in explicit[:2]:
        s2 = sp.powsimp(sp.expand(s, power_exp=True))
        if s2.has(sp.exp(C)):
            s2 = sp.simplify(s2.subs(sp.exp(C), K))
        if tidy:
            s2 = min((s2, sp.simplify(s2)), key=sp.count_ops)
        if _check(G, ys, x, s2.subs(y, ys[0])):
            good.append(s2)
    if not good:
        steps.append(Step(T("La solution reste sous forme implicite.")))
        return steps, None, [C], relation
    names = r",\quad ".join(f"{fn} = {tex(s)}" for s in good)
    const = K if good[0].has(K) else C
    if const == K:
        steps.append(Step(T("On exprime %(y)s, en posant %(k)s :", y=m(y), k=m(sp.Eq(K, sp.exp(C)))), names))
    else:
        steps.append(Step(T("On exprime %(y)s :", y=m(y)), names))
    return steps, good, [const], relation


def _separable_ics(branches, const, ics, x, fn):
    """-> (steps, particular solution), or ([], None) when the condition cannot be used."""
    if not ics or len(ics) != 1:
        return [], None
    (key, val), = ics.items()
    if isinstance(key, sp.Subs):
        return [], None
    at = key.args[0]
    for b in branches:
        for c in sp.solve(sp.Eq(b.subs(x, at), val), const):
            final = sp.simplify(b.subs(const, c))
            if sp.simplify(final.subs(x, at) - val) == 0:
                return [Step(T("Condition initiale %(c)s :", c=m(sp.Eq(sp.Symbol(f"{fn}({tex(at)})"), val))),
                             rf"{tex(const)} = {tex(c)}"),
                        Step(T("Solution du problème de Cauchy :"), rf"{fn}({tex(x)}) = {tex(final)}")], final
    return [], None


# ================================================================== Bernoulli

def _bernoulli(G, ys, x, fn, C=None):
    """y' = a(x) y + b(x) y^n (n ≠ 0, 1): z = y^(1-n) turns it into a linear equation."""
    sol = sp.solve(G, ys[1])
    if len(sol) != 1:
        raise NoSteps()
    h = sp.expand(sol[0])
    y = ys[0]
    groups = {}
    for t in sp.Add.make_args(h):
        c, k = t.as_coeff_exponent(y)
        rest = sp.simplify(t / y**k)
        if rest.has(y):
            raise NoSteps()
        groups[k] = groups.get(k, 0) + rest
    powers = set(groups)
    if not powers <= {1} | powers or len(powers) != 2 or 1 not in powers:
        raise NoSteps()
    n = next(k for k in powers if k != 1)
    if not n.is_Rational or n in (0, 1):
        raise NoSteps()
    a, b = sp.simplify(groups[1]), sp.simplify(groups[n])
    Y = sp.Symbol(fn)
    steps = [Step(T("Équation de Bernoulli %(f)s avec %(n)s :", f=rf"\({fn}' = a({tex(x)})\,{fn} + b({tex(x)})\,{fn}^n\)",
                    n=m(sp.Eq(sp.Symbol("n"), n))),
                  rf"{fn}' = {tex(a * Y + b * Y**n)}")]
    k = 1 - n
    zn = "w" if fn == "z" else "z"
    z = sp.Symbol(zn)
    steps.append(Step(T("On pose %(z)s, donc %(dz)s. En divisant l'équation par %(yn)s :",
                        z=m(sp.Eq(z, Y**k)), dz=m(sp.Eq(sp.Symbol("z'"), k * Y**(-n) * sp.Symbol(fn + "'"))),
                        yn=m(Y**n)),
                      rf"{zn}' = {tex(sp.expand(k * a) * z + sp.expand(k * b))}"))
    zs = sp.symbols("_z0:2")
    Gz = sp.expand(zs[1] - k * a * zs[0] - k * b)
    lin = _linear(Gz, zs)
    if not lin:
        raise NoSteps()
    sub, zgen, consts = _first_linear(Gz, zs, *lin, x, zn, C=C)
    steps.append(Step(T("Équation linéaire du premier ordre en %(z)s :", z=m(z)), sub=sub, latex=rf"{zn} = {tex(zgen)}"))
    general = sp.simplify(zgen ** (1 / k))
    back = T("On revient à %(y)s (la fonction nulle est aussi solution) :", y=m(Y)) if n > 0 else T("On revient à %(y)s :", y=m(Y))
    steps.append(Step(back,
                      rf"{fn} = {zn}^{{{tex(1 / k)}}} = {tex(general)}"))
    if not _check(G, ys, x, general):
        raise NoSteps()
    return steps, general, consts


# ================================================================== constant coefficients

def _homogeneous_cc(coeffs, x, fn):
    n = len(coeffs) - 1
    char = sp.Add(*[c * _R**k for k, c in enumerate(coeffs)])
    steps = [Step(T("Équation homogène associée :"), _lin_tex(coeffs, _names(fn, n), 0)),
             Step(T("Équation caractéristique :"), rf"{tex(char)} = 0")]
    consts = _consts(n)
    basis = []
    if n == 2:
        c, b, a = coeffs
        D = sp.simplify(b**2 - 4 * a * c)
        steps.append(Step(T("Discriminant :"), rf"\Delta = {paren(b)}^2 - 4 \cdot {paren(a)} \cdot {paren(c)} = {tex(D)}"))
        if D > 0:
            r1, r2 = sp.simplify((-b - sp.sqrt(D)) / (2 * a)), sp.simplify((-b + sp.sqrt(D)) / (2 * a))
            steps.append(Step(T("%(d)s : deux racines réelles distinctes.", d=r"\(\Delta > 0\)"),
                              rf"r_1 = {tex(r1)},\quad r_2 = {tex(r2)}"))
            basis = [sp.exp(r1 * x), sp.exp(r2 * x)]
            form = r"C_1 e^{r_1 x} + C_2 e^{r_2 x}"
        elif D == 0:
            r0 = sp.simplify(-b / (2 * a))
            steps.append(Step(T("%(d)s : une racine double.", d=r"\(\Delta = 0\)"), rf"r_0 = {tex(r0)}"))
            basis = [sp.exp(r0 * x), x * sp.exp(r0 * x)]
            form = r"(C_1 + C_2 x)\, e^{r_0 x}"
        elif D < 0:
            al, be = sp.simplify(-b / (2 * a)), sp.simplify(sp.sqrt(-D) / (2 * sp.Abs(a)))
            steps.append(Step(T("%(d)s : deux racines complexes conjuguées %(r)s.", d=r"\(\Delta < 0\)", r=r"\(\alpha \pm i\beta\)"),
                              rf"r = {tex(al + sp.I * be)},\quad \bar r = {tex(al - sp.I * be)}"))
            basis = [sp.exp(al * x) * sp.cos(be * x), sp.exp(al * x) * sp.sin(be * x)]
            form = r"e^{\alpha x}\left(C_1 \cos(\beta x) + C_2 \sin(\beta x)\right)"
        else:
            raise NoSteps()
        yh = sp.Add(*[c_ * b_ for c_, b_ in zip(consts, basis)])
        if D == 0:
            yh = (consts[0] + consts[1] * x) * sp.exp(basis[0].args[0]) if basis[0] != 1 else consts[0] + consts[1] * x
        elif D < 0 and al != 0:
            yh = sp.exp(al * x) * (consts[0] * sp.cos(be * x) + consts[1] * sp.sin(be * x))
        steps.append(Step(T("Solutions de l'équation homogène %(f)s :", f=r"\(" + f"{fn}_h = " + form + r"\)"),
                          rf"{fn}_h = {tex(yh)}"))
        return steps, yh, consts, char
    rts = sp.roots(sp.Poly(char, _R))
    if sum(rts.values()) != n:
        raise NoSteps()
    steps.append(Step(T("On factorise :"), rf"{tex(sp.factor(char))} = 0"))
    steps.append(Step(T("Racines (avec leur multiplicité) :"),
                      r",\quad ".join(rf"{tex(r)}\ (\times {k})" if k > 1 else tex(r) for r, k in rts.items())))
    done = set()
    for r, k in rts.items():
        if r in done:
            continue
        if r.is_real:
            basis += [x**j * sp.exp(r * x) for j in range(k)]
        else:
            al, be = sp.re(r), sp.Abs(sp.im(r))
            done.add(sp.conjugate(r))
            basis += [x**j * sp.exp(al * x) * sp.cos(be * x) for j in range(k)]
            basis += [x**j * sp.exp(al * x) * sp.sin(be * x) for j in range(k)]
    if len(basis) != n:
        raise NoSteps()
    yh = sp.Add(*[c_ * b_ for c_, b_ in zip(consts, basis)])
    steps.append(Step(T("Solutions de l'équation homogène (une fonction de base par racine) :"), rf"{fn}_h = {tex(yh)}"))
    return steps, yh, consts, char


def _signature(t, x):
    """t = P(x) e^(αx) cos(βx) or sin(βx)  ->  (α, β, kind, P), or None."""
    alpha, beta, kind, rest = sp.S.Zero, sp.S.Zero, None, []
    for f in sp.Mul.make_args(t):
        if isinstance(f, sp.exp):
            u = sp.expand(f.args[0])
            if not u.is_polynomial(x) or sp.degree(u, x) > 1:
                return None
            alpha += u.coeff(x, 1)
            rest.append(sp.exp(u.coeff(x, 0)))
        elif isinstance(f, (sp.cos, sp.sin)):
            u = sp.expand(f.args[0])
            if kind is not None or not u.is_polynomial(x) or sp.degree(u, x) != 1 or u.coeff(x, 0) != 0:
                return None
            beta, kind = u.coeff(x, 1), ("cos" if isinstance(f, sp.cos) else "sin")
            if beta.could_extract_minus_sign():
                beta = -beta
                if kind == "sin":
                    rest.append(-1)
        elif f.is_polynomial(x):
            rest.append(f)
        else:
            return None
    return alpha, beta, kind, sp.Mul(*rest)


def _multiplicity(char, z):
    k = 0
    P = char
    while k < 4 and sp.simplify(P.subs(_R, z)) == 0:
        k += 1
        P = sp.diff(P, _R)
    return k


def _particular(coeffs, g, char, x, fn, n_groups):
    """Undetermined coefficients for one group of terms sharing e^(αx) and β."""
    terms = sp.Add.make_args(sp.expand(g))
    sigs = [_signature(t, x) for t in terms]
    if any(s is None for s in sigs):
        raise NoSteps()
    al, be = sigs[0][0], sigs[0][1]
    if any(s[0] != al or s[1] != be for s in sigs):
        raise NoSteps()
    d = max(sp.degree(s[3], x) if s[3].has(x) else 0 for s in sigs)
    s_mult = _multiplicity(char, al + sp.I * be)
    width = (d + 1) * (2 if be != 0 else 1)
    if width > len(_LETTERS):
        raise NoSteps()
    unk = [sp.Symbol(c) for c in _LETTERS[:width]]
    A = sp.Add(*[unk[d - j] * x**j for j in range(d + 1)])
    if be != 0:
        B = sp.Add(*[unk[2 * d + 1 - j] * x**j for j in range(d + 1)])
        core = A * sp.cos(be * x) + B * sp.sin(be * x)
    else:
        core = A
    trial = x**s_mult * sp.exp(al * x) * core
    steps = []
    why = ""
    if s_mult:
        why = T("%(z)s est racine d'ordre %(k)s de l'équation caractéristique : on multiplie par %(xk)s.",
                z=m(al + sp.I * be), k=s_mult, xk=m(x**s_mult))
    steps.append(Step((T("On cherche une solution particulière de la même forme que le second membre :") + (" " + why if why else "")),
                      rf"{fn}_p = {tex(trial)}"))
    L = sp.Add(*[c * sp.diff(trial, x, k) for k, c in enumerate(coeffs)])
    resid = sp.expand(sp.simplify((L - g) * sp.exp(-al * x)))
    cs, sn = sp.Symbol("_cos"), sp.Symbol("_sin")
    if be != 0:
        resid = sp.expand(resid.subs({sp.cos(be * x): cs, sp.sin(be * x): sn}))
        gens = (x, cs, sn)
    else:
        gens = (x,)
    try:
        eqs = [e for e in sp.Poly(resid, *gens).coeffs() if e != 0]
    except sp.PolynomialError:
        raise NoSteps()
    sol = sp.solve(eqs, unk, dict=True)
    if len(sol) != 1 or set(sol[0]) != set(unk):
        raise NoSteps()
    yp = sp.simplify(trial.subs(sol[0]))
    steps.append(Step(T("On remplace dans l'équation et on identifie les coefficients :"),
                      r"\begin{cases}" + r" \\ ".join(f"{tex(e)} = 0" for e in eqs) + r"\end{cases}"))
    steps.append(Step(T("D'où :"), r",\quad ".join(f"{tex(u)} = {tex(sol[0][u])}" for u in unk)
                      + rf"\qquad {fn}_p = {tex(yp)}"))
    return steps, yp


def _groups(g, x):
    """Split the right-hand side into groups sharing e^(αx) and β (superposition)."""
    out = {}
    for t in sp.Add.make_args(sp.expand(g)):
        s = _signature(t, x)
        if s is None:
            raise NoSteps()
        out.setdefault((s[0], s[1]), []).append(t)
    return [sp.Add(*ts) for ts in out.values()]


def _constant_coeff(G, ys, coeffs, g, x, fn):
    n = len(coeffs) - 1
    steps = [Step(T("Équation différentielle linéaire d'ordre %(n)s à coefficients constants.", n=n),
                  _lin_tex(coeffs, _names(fn, n), g))]
    hsteps, yh, consts, char = _homogeneous_cc(coeffs, x, fn)
    steps += hsteps
    general = yh
    if g != 0:
        if g.has(sp.cosh, sp.sinh):
            g = sp.expand(g.rewrite(sp.exp))
        groups = _groups(g, x)
        yp_total = sp.S.Zero
        if len(groups) > 1:
            steps.append(Step(T("Principe de superposition : on traite séparément chaque terme du second membre :"),
                              r",\quad ".join(tex(gr) for gr in groups)))
        for gr in groups:
            ps, yp = _particular(coeffs, gr, char, x, fn, len(groups))
            if len(groups) > 1:
                steps.append(Step(T("Pour le second membre %(g)s :", g=m(gr)), sub=ps))
            else:
                steps += ps
            yp_total += yp
        if len(groups) > 1:
            steps.append(Step(T("Solution particulière totale :"), rf"{fn}_p = {tex(yp_total)}"))
        general = yh + yp_total
        steps.append(Step(T("Solution générale : solution homogène + solution particulière :"),
                          rf"{fn} = {tex(general)}"))
    if not _check(G, ys, x, general):
        raise NoSteps()
    return steps, general, consts
