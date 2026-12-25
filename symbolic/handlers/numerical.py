"""Numerical methods: numerical requests, ODEs solved numerically, Newton's method, quadrature, linear programming."""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import Derivative, Integral, S, Symbol

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import _bounds, colon, eq_item, extract_range, _function_text, item, note, _one_var, parse_display, tex, time_limit, Timeout, txt


# ================================================================== numerical requests

_NUMERIC_WORDS = re.compile(r"\s*\b(?:num[eé]riquement|numerically|(?:en\s+)?num[eé]rique|numerical(?:ly)?|"
                            r"approximation\s+num[eé]rique\s+(?:de|d['’])|numerical\s+(?:value|approximation)\s+of)\b\s*",
                            re.I)


def split_numeric_request(q):
    new = _NUMERIC_WORDS.sub(" ", q)
    new = re.sub(r"\s+", " ", new).strip()
    return new, new != re.sub(r"\s+", " ", q).strip()


def _numeric_ode(rhs_vec, state_syms, t, t0, y0, t_end):
    """Integrate y' = F(t, y) from t0 to t_end; returns (ts, states) or None."""
    import numpy as np
    from scipy.integrate import solve_ivp

    F = sp.lambdify((t, state_syms), rhs_vec, "numpy")

    def fun(tt, yy):
        return np.asarray(F(tt, yy), dtype=float).ravel()

    def blow_up(tt, yy):
        return 1e6 - np.max(np.abs(yy))
    blow_up.terminal = True

    sol = solve_ivp(fun, (float(t0), float(t_end)), [float(v) for v in y0], method="LSODA", rtol=1e-9, atol=1e-11,
                    dense_output=True, events=blow_up)
    if not sol.success and sol.status != 1:
        return None
    t_hi = sol.t[-1]
    ts = np.linspace(float(t0), float(t_hi), 600)
    return ts, sol.sol(ts)


def _ode_numeric_pods(eq, Y, x, ics, xrange_, res, primary):
    """Numerical solution of one ODE of order n with n initial conditions."""
    order = sp.ode_order(eq.lhs - eq.rhs, Y(x))
    top = Derivative(Y(x), (x, order))
    sol = sp.solve(eq, top)
    if len(sol) != 1:
        return None
    states = [Symbol(f"_s{k}") for k in range(order)]
    rep = {Derivative(Y(x), (x, k)): states[k] for k in range(order - 1, 0, -1)}
    rhs = sol[0].subs(rep).subs(Y(x), states[0])
    if rhs.has(Derivative) or (rhs.free_symbols - set(states) - {x}):
        return None
    x0 = None
    y0 = [None] * order
    for k, v in ics.items():
        if isinstance(k, sp.Subs):
            at, kk = k.args[2][0], k.args[0].derivative_count
        else:
            at, kk = k.args[0], 0
        if x0 is None:
            x0 = at
        if at != x0 or kk >= order:
            return None
        y0[kk] = v
    if x0 is None or any(v is None for v in y0):
        return None
    lo, hi = xrange_ if xrange_ else (x0, x0 + 5)
    if float(lo) > float(x0) or float(hi) < float(x0):
        lo, hi = min(float(lo), float(x0)), max(float(hi), float(x0))
    vec = states[1:] + [rhs]
    parts = []
    for end in (float(lo), float(hi)):
        if abs(end - float(x0)) < 1e-12:
            continue
        r = _numeric_ode(vec, states, x, x0, y0, end)
        if r is None:
            return None
        parts.append(r)
    if not parts:
        return None
    import numpy as np
    ts = np.concatenate([p[0][::-1] if p[0][-1] < float(x0) else p[0] for p in parts])
    ys = np.concatenate([p[1][0][::-1] if p[0][-1] < float(x0) else p[1][0] for p in parts])
    order_idx = np.argsort(ts)
    ts, ys = ts[order_idx], ys[order_idx]
    res.add(T("Solution numérique"), plotting.arrays_line_plot(tex(x), ts, [(f"{Y.__name__}({tex(x)})", ys)]),
            primary=primary)
    sample = np.linspace(ts[0], ts[-1], 6)
    vals = np.interp(sample, ts, ys)
    res.add(T("Valeurs"), [item(latex=rf"{Y.__name__}({_fmt_num(t)}) \approx {_fmt_num(v, 8)}",
                                text=f"{Y.__name__}({_fmt_num(t)}) ≈ {_fmt_num(v, 8)}") for t, v in zip(sample, vals)])
    if ts[-1] < float(hi) - 1e-9 or ts[0] > float(lo) + 1e-9:
        res.add(T("Remarque"), note(T("La solution explose : l'intégration s'arrête en %(x)s ≈ %(v)s.", x=x,
                                      v=_fmt_num(ts[-1] if ts[-1] < float(hi) - 1e-9 else ts[0]))))
    return True


def _fmt_num(v, digits=4):
    v = float(v)
    if v == 0:
        return "0"
    return f"{v:.{digits}g}"


# ================================================================== Newton's method, quadrature, linear programming

def handle_newton(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:m[eé]thode\s+de\s+newton(?:[- ]raphson)?|newton(?:[- ]raphson)?(?:'s)?\s+method|"
                 r"newton(?:[- ]raphson)?)\s+(?:pour|sur|appliqu[eé]e\s+[aà]|for|on|to|de|of)?\s*(?P<b>.+)$", q, re.I)
    if not m:
        return False
    body = m.group("b").strip()
    x0 = None
    mx = re.search(r"\s*,?\s*(?:x_?0\s*=|en\s+partant\s+de\s+(?:x\s*=\s*)?|[aà]\s+partir\s+de\s+(?:x\s*=\s*)?|"
                   r"starting\s+(?:at|from)\s+(?:x_?0?\s*=\s*)?|depuis\s+(?:x_?0?\s*=\s*)?|avec\s+x_?0\s*=|with\s+x_?0\s*=|"
                   r"initial\s+guess\s+)\s*(?P<v>[^,]+)$", body, re.I)
    if mx:
        x0 = parse_math(mx.group("v"))
        body = body[:mx.start()].strip()
    rel = split_relation(body)
    if rel and rel[1] in ("=", "=="):
        f = parse_math(rel[0]) - parse_math(rel[2])
        shown = tex(parse_display(rel[0])) + " = " + tex(parse_display(rel[2]))
    else:
        f = parse_math(_function_text(body))
        shown = tex(parse_display(_function_text(body))) + " = 0"
    fs = f.free_symbols
    if len(fs) != 1:
        raise ParseError(T("Une équation en une variable est attendue."))
    x = next(iter(fs))
    df = sp.diff(f, x)
    F = sp.lambdify(x, f, "mpmath")
    DF = sp.lambdify(x, df, "mpmath")
    import mpmath
    mpmath.mp.dps = 30
    if x0 is None:
        x0 = S.One
        try:
            for guess in (1, 2, 0.5, -1, 3, -2, 0, 5, -5):
                if abs(DF(guess)) > 1e-8:
                    x0 = sp.nsimplify(guess)
                    break
        except Exception:
            pass
    res.interpretation(shown + rf",\quad {tex(x)}_0 = {tex(x0)}", f"{body}, {x}0 = {x0}")
    res.add(T("Formule d'itération"), item(latex=rf"{tex(x)}_{{k+1}} = {tex(x)}_k - \frac{{f({tex(x)}_k)}}{{f'({tex(x)}_k)}},"
                                               rf"\quad f'({tex(x)}) = {tex(df)}", text=f"x_(k+1) = x_k - f(x_k)/f'(x_k), f' = {txt(df)}"))
    xs = [mpmath.mpf(sp.N(x0, 30))]
    rows, converged = [], False
    for k in range(25):
        xk = xs[-1]
        fx, dfx = F(xk), DF(xk)
        rows.append((k, xk, fx))
        if dfx == 0:
            break
        nxt = xk - fx / dfx
        xs.append(nxt)
        if abs(nxt - xk) < mpmath.mpf(10)**-25 * max(1, abs(nxt)):
            rows.append((k + 1, nxt, F(nxt)))
            converged = True
            break
    if not converged:
        res.add(T("Racine approchée"), note(T("La méthode ne converge pas depuis ce point de départ ; essayez une autre valeur "
                                              "de x0.")), primary=True)
    else:
        root = xs[-1]
        res.add(T("Racine approchée"), item(latex=rf"{tex(x)} \approx {mpmath.nstr(root, 20)}", text=f"{x} ≈ {mpmath.nstr(root, 20)}"),
                primary=True)
        res.add(T("Convergence"), note(T("Convergence en %(k)s itérations.", k=len(rows) - 1)))
    def iterations(digits):
        lines = [r"k & " + tex(x) + r"_k & f(" + tex(x) + r"_k) \\ \hline"]
        for k, xk, fx in rows[:15]:
            lines.append(rf"{k} & {mpmath.nstr(xk, digits)} & {mpmath.nstr(fx, 4)} \\")
        return r"\begin{array}{r|l|l}" + " ".join(lines) + r"\end{array}"

    table = item(latex=iterations(16), text=pick(" ; ", "; ").join(f"x{k} = {mpmath.nstr(xk, 16)}" for k, xk, _ in rows[:15]))
    table["narrow"] = iterations(11)
    res.add(T("Itérations"), table)
    pts = [(float(xk), float(fx), "") for _, xk, fx in rows[:6] if abs(float(fx)) < 1e6]
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)], points=pts))
    return True


_QUAD_METHODS = [
    ("trapz", r"(?:m[eé]thode\s+des\s+)?trap[eè]zes|trapezoid(?:al)?(?:\s+rule|\s+method)?|trapeze"),
    ("simpson", r"(?:m[eé]thode\s+de\s+)?simpson|simpson(?:'s)?(?:\s+rule|\s+method)?"),
    ("midpoint", r"(?:m[eé]thode\s+du\s+|m[eé]thode\s+des\s+)?(?:point\s+milieu|points\s+milieux|rectangles?\s+(?:m[eé]dians|"
                 r"milieux)|rectangles?)|midpoint(?:\s+rule|\s+method)?|rectangle\s+(?:rule|method)"),
]


def handle_quadrature(q, res):
    method = None
    for key, pat in _QUAD_METHODS:
        mm = re.search(rf"\s+(?:par|avec|selon|using|by|with|via)\s+(?:la\s+|the\s+)?(?:{pat})(?P<n>\s+(?:avec\s+|with\s+)?"
                       r"(?:n\s*=\s*\d+|\d+\s+(?:sous-intervalles|intervalles|subdivisions|subintervals|intervals|pas|steps|trap[eè]zes|"
                       r"rectangles|points)))?\s*$", q, re.I)
        if mm:
            method, rest, ntext = key, q[:mm.start()], mm.group("n")
            break
        mm = re.match(rf"^(?:la\s+|the\s+)?(?:{pat})\s+(?:pour|for|on|de|of|appliqu[eé]e?\s+[aà])?\s*(?P<r>.+)$", q, re.I)
        if mm:
            method, rest, ntext = key, mm.group("r"), None
            mn = (re.search(r"\s*,?\s*(?:avec\s+|with\s+)?n\s*=\s*(\d+)\s*$", rest, re.I)
                  or re.search(r"\s*,?\s*(?:avec\s+|with\s+|en\s+|in\s+)?(\d+)\s+(?:subdivisions|sous-intervalles|intervalles|subintervals|intervals|"
                               r"pas|steps|rectangles|trap[eè]zes|trapezoids)\s*$", rest, re.I))
            if mn:
                ntext, rest = mn.group(0), rest[:mn.start()]
            break
    if not method:
        return False
    rest = re.sub(r"^(?:l['’]\s*)?(?:int[eé]grale|integral|integrate|∫)\s*(?:de\s+|of\s+)?", "", rest.strip(), flags=re.I)
    rest = re.sub(r"\s*d([a-z])\s*$", "", rest)
    body, var_name, lo, hi = extract_range(rest)
    if lo is None:
        raise ParseError(T("Précisez les bornes, par ex. « intégrale de x^2 de 0 à 1 par la méthode des trapèzes »."))
    f, x, f_text = _one_var(body)
    a, b = _bounds(lo, hi)
    if not (a.is_finite and b.is_finite):
        raise ParseError(T("Intervalle invalide."))
    n = int(re.search(r"\d+", ntext).group(0)) if ntext else 10
    if method == "simpson" and n % 2:
        n += 1
    n = max(1, min(n, 100000))
    import numpy as np
    fa, fb = float(a), float(b)
    xs = np.linspace(fa, fb, n + 1)
    fv = sp.lambdify(x, f, "numpy")
    ys = np.asarray(fv(xs), dtype=float) * np.ones_like(xs)
    h = (fb - fa) / n
    if method == "trapz":
        approx_ = h * (ys[0] / 2 + ys[1:-1].sum() + ys[-1] / 2)
        formula = r"T_n = h\left[\frac{f(a) + f(b)}{2} + \sum_{k=1}^{n-1} f(a + k h)\right]"
        name = T("Méthode des trapèzes")
    elif method == "simpson":
        approx_ = h / 3 * (ys[0] + ys[-1] + 4 * ys[1:-1:2].sum() + 2 * ys[2:-1:2].sum())
        formula = r"S_n = \frac{h}{3}\left[f(a) + 4\sum_{k\ \mathrm{impair}} f(x_k) + 2\sum_{k\ \mathrm{pair}} f(x_k) + f(b)\right]"
        name = T("Méthode de Simpson")
    else:
        mids = (xs[:-1] + xs[1:]) / 2
        approx_ = h * np.asarray(fv(mids), dtype=float).sum()
        formula = r"M_n = h \sum_{k=0}^{n-1} f\left(a + \left(k + \tfrac{1}{2}\right) h\right)"
        name = T("Méthode du point milieu")
    if not math.isfinite(approx_):
        raise ParseError(T("La fonction n'est pas définie sur tout l'intervalle."))
    J = Integral(parse_display(f_text), (x, a, b))
    res.interpretation(tex(J) + rf",\quad \text{{{name}}},\ n = {n}", f"{txt(J)}, {name}, n = {n}")
    res.add(T("Approximation"), item(latex=rf"\approx {float(approx_):.12g}", text=f"≈ {float(approx_):.12g}",
                                     caption=f"{name}, n = {n}, h = {h:.6g}"), primary=True)
    holder = {}

    def exact():
        v = sp.integrate(f, (x, a, b))
        if v.has(Integral):
            v = Integral(f, (x, a, b)).evalf(20)
        holder["v"] = v
        return eq_item(J, sp.simplify(v))

    res.pod(T("Valeur exacte"), exact, budget=8)
    if "v" in holder:
        err = abs(float(sp.N(holder["v"], 20)) - approx_)
        res.add(T("Erreur"), item(latex=rf"\left| I - I_n \right| \approx {err:.3g}", text=f"|I - I_n| ≈ {err:.3g}"))
    res.add(T("Formule"), item(latex=formula + rf",\quad h = \frac{{b - a}}{{n}}", text=name))
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(f_text)), f)],
                                                   xrange=(fa - 0.1 * (fb - fa), fb + 0.1 * (fb - fa)), fill=(fa, fb),
                                                   points=[(float(u), float(v), "") for u, v in zip(xs, ys)][:41]))
    return True


def handle_linear_programming(q, res):
    m = re.match(r"^(maximi[sz]e[rz]?|minimi[sz]e[rz]?|maximum\s+de|minimum\s+de|maximum\s+of|minimum\s+of|max|min)\s+(.+?)\s*,?\s+"
                 r"(?:sous(?:\s+(?:les|la)\s+contraintes?)?|subject\s+to(?:\s+the\s+constraints?)?|s\.\s*t\.|with\s+(?:the\s+)?constraints?|"
                 r"avec\s+(?:les\s+)?contraintes?)\s*:?\s*(.+)$", q, re.I)
    if not m:
        return False
    parts = split_top(m.group(3), (",", ";", " et ", " and "))
    rels = [split_relation(p) for p in parts]
    if not rels or any(r is None for r in rels) or not any(r[1] in ("<=", ">=", "<", ">", "≤", "≥") for r in rels):
        return False
    obj = sp.expand(parse_math(m.group(2)))
    cons, shown_rels = [], []
    for lhs, op, rhs in rels:
        e = sp.expand(parse_math(lhs) - parse_math(rhs))
        op = {"≤": "<=", "≥": ">=", "<": "<=", ">": ">="}.get(op, op)
        cons.append((e, op))
        shown_rels.append((lhs, op, rhs))
    V = sorted(obj.free_symbols.union(*[e.free_symbols for e, _ in cons]), key=str)
    if not 1 <= len(V) <= 4:
        return False
    for e in [obj] + [e for e, _ in cons]:
        if not e.is_polynomial(*V) or (e.free_symbols and sp.Poly(e, *V).total_degree() > 1):
            return False      # not linear: Lagrange or other tools
    maximize = m.group(1).lower().startswith("max")
    n = len(V)
    from itertools import combinations
    lines = [e for e, _ in cons]

    def feasible(pt):
        sub = dict(zip(V, pt))
        for e, op in cons:
            v = e.subs(sub)
            if (op == "<=" and v > 0) or (op == ">=" and v < 0) or (op == "=" and v != 0):
                return False
        return True

    def vertices(extra=()):
        allc = lines + list(extra)
        pts = set()
        for combo in combinations(allc, n):
            sol = sp.solve(list(combo), V, dict=True)
            if len(sol) == 1 and len(sol[0]) == n:
                pt = tuple(sp.nsimplify(sol[0][v]) for v in V)
                if feasible(pt) and all(e.subs(dict(zip(V, pt))) <= 0 for e in extra):
                    pts.add(pt)
        return sorted(pts, key=lambda p: tuple(float(c) for c in p))

    verts = vertices()
    shown = r",\quad ".join(tex(make_relation(parse_display(l_), op, parse_display(r_))) for l_, op, r_ in shown_rels)
    res.interpretation((r"\max\ " if maximize else r"\min\ ") + tex(obj) + r"\quad \text{" + T("sous") + r"}\quad " + shown,
                       f"{'max' if maximize else 'min'} {txt(obj)} | " + ", ".join(f"{l_} {op} {r_}" for l_, op, r_ in shown_rels))
    # boundedness and feasibility with scipy, then the exact optimum among the vertices
    import numpy as np
    from scipy.optimize import linprog
    c = np.array([float(obj.coeff(v)) for v in V]) * (-1 if maximize else 1)
    A_ub, b_ub, A_eq, b_eq = [], [], [], []
    for e, op in cons:
        row = [float(e.coeff(v)) for v in V]
        const = float(e.subs({v: 0 for v in V}))
        if op == "<=":
            A_ub.append(row), b_ub.append(-const)
        elif op == ">=":
            A_ub.append([-r for r in row]), b_ub.append(const)
        else:
            A_eq.append(row), b_eq.append(-const)
    lp = linprog(c, A_ub=A_ub or None, b_ub=b_ub or None, A_eq=A_eq or None, b_eq=b_eq or None, bounds=[(None, None)] * n, method="highs")
    if lp.status == 2:
        res.add(T("Résultat"), note(T("Les contraintes sont incompatibles : le domaine réalisable est vide.")), primary=True)
        return True
    if lp.status == 3:
        res.add(T("Résultat"), note(T("Le problème n'est pas borné : l'objectif peut devenir arbitrairement grand.") if maximize else
                                    T("Le problème n'est pas borné : l'objectif peut devenir arbitrairement petit.")), primary=True)
        return True
    if not verts:
        raise ParseError(T("Domaine sans sommet : précisez davantage de contraintes."))
    vals = [(p, sp.nsimplify(obj.subs(dict(zip(V, p))))) for p in verts]
    best = (max if maximize else min)(vals, key=lambda t: float(t[1]))
    ties = [p for p, v in vals if v == best[1]]
    if abs(float(best[1]) - float(-lp.fun if maximize else lp.fun)) > 1e-6 * (1 + abs(float(best[1]))):
        raise ParseError(T("Résolution impossible."))
    pt_tex = lambda p: ", ".join(f"{tex(v)} = {tex(c_)}" for v, c_ in zip(V, p))
    op_tex = r"\max" if maximize else r"\min"
    res.add(T("Optimum"), [item(latex=rf"{op_tex} = {tex(best[1])}", text=f"{'max' if maximize else 'min'} = {txt(best[1])}"),
                           item(latex=pt_tex(best[0]), text=", ".join(f"{v} = {txt(c_)}" for v, c_ in zip(V, best[0])),
                                caption=T("atteint au sommet") if len(ties) == 1 else T("atteint sur toute l'arête entre ces sommets"))],
            primary=True)
    res.add(T("Sommets du domaine réalisable"), [item(latex=rf"\left({', '.join(tex(c_) for c_ in p)}\right) \mapsto {tex(v)}",
                                                      text=f"({', '.join(txt(c_) for c_ in p)}) → {txt(v)}") for p, v in vals])
    res.add(T("Méthode"), note(T("Pour un programme linéaire, l'optimum, s'il existe, est atteint en un sommet du domaine réalisable : "
                                 "on évalue l'objectif en chaque sommet.")))
    if n == 2:
        def plot():
            xs_ = [float(p[0]) for p in verts]
            ys_ = [float(p[1]) for p in verts]
            span = max(max(xs_) - min(xs_), max(ys_) - min(ys_), 1.0)
            x0, x1 = min(xs_) - 0.3 * span, max(xs_) + 0.6 * span
            y0, y1 = min(ys_) - 0.3 * span, max(ys_) + 0.6 * span
            box = [V[0] - x1, x0 - V[0], V[1] - y1, y0 - V[1]]
            poly = vertices(extra=box)
            if len(poly) < 3:
                return None
            cx, cy = sum(float(p[0]) for p in poly) / len(poly), sum(float(p[1]) for p in poly) / len(poly)
            poly.sort(key=lambda p: math.atan2(float(p[1]) - cy, float(p[0]) - cx))
            px = [float(p[0]) for p in poly] + [float(poly[0][0])]
            py = [float(p[1]) for p in poly] + [float(poly[0][1])]
            half = max(x1 - x0, y1 - y0) / 2
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            curves = [{"label": rf"\text{{{T('domaine réalisable')}}}", "t": list(range(len(px))), "x": px, "y": py}]
            # level line of the objective through the optimum
            a, b = float(obj.coeff(V[0])), float(obj.coeff(V[1]))
            k = float(best[1]) - float(obj.subs({V[0]: 0, V[1]: 0}))
            if abs(b) > 1e-12:
                lx = [mx - half, mx + half]
                curves.append({"label": rf"\text{{{T('ligne de niveau optimale')}}}", "t": [0, 1], "x": lx,
                               "y": [(k - a * v) / b for v in lx]})
            elif abs(a) > 1e-12:
                curves.append({"label": rf"\text{{{T('ligne de niveau optimale')}}}", "t": [0, 1], "x": [k / a, k / a],
                               "y": [my - half, my + half]})
            return {"type": "curve", "xlabel": str(V[0]), "ylabel": str(V[1]), "tlabel": "",
                    "xrange": [mx - half, mx + half], "yrange": [my - half, my + half], "curves": curves,
                    "points": [{"x": float(p[0]), "y": float(p[1]), "label": f"({txt(p[0])}, {txt(p[1])})"} for p in verts]}
        res.pod(T("Domaine réalisable"), plot, budget=6)
    return True


# ================================================================== numerical analysis courses (round 16)

def _g(v, d=10):
    """A float with d significant digits, without trailing noise."""
    v = float(v)
    if v == 0:
        return "0"
    return f"{v:.{d}g}"


def _num_pairs(text):
    """« (0, 1), (1, 3) » -> [(Rational, Rational)]."""
    pts = re.findall(r"\(\s*(-?[\d.]+(?:/\d+)?)\s*[,;]\s*(-?[\d.]+(?:/\d+)?)\s*\)", text)
    return [(sp.nsimplify(a), sp.nsimplify(b)) for a, b in pts]


def _linear_system(text):
    """« 4x + y = 9, x + 3y = 7 » -> (A, b, variables) with exact entries, or None."""
    parts = [p.strip() for p in split_top(text, (",", ";", " et ", " and ")) if p.strip()]
    rels = [split_relation(p) for p in parts]
    if len(rels) < 2 or any(r is None or r[1] not in ("=", "==") for r in rels):
        return None
    eqs = [sp.nsimplify(sp.expand(parse_math(l_) - parse_math(r_))) for l_, _, r_ in rels]
    V = sorted(set().union(*[e.free_symbols for e in eqs]), key=lambda s: (_VAR_RANK.get(str(s), 99), str(s)))
    if not V or len(V) > 6:
        return None
    for e in eqs:
        if not e.is_polynomial(*V) or sp.Poly(e, *V).total_degree() > 1:
            return None
    A, b = sp.linear_eq_to_matrix(eqs, V)
    return A, b, V


_VAR_RANK = {n: i for i, n in enumerate(["x", "y", "z", "t", "u", "v", "w", "x1", "x2", "x3", "x4", "x5", "x6"])}


_START_RE = (r"\s*,?\s*(?:en\s+partant\s+de|[aà]\s+partir\s+de|depuis|starting\s+(?:at|from)|from|with\s+x_?0\s*=|avec\s+x_?0\s*=|"
             r"x_?0\s*=|x\^\(0\)\s*=)\s*(\([^()]*\))\s*$")


def _start_vector(text, n):
    """« depuis (0, 0) », « from (1, 1) », « x0 = (0, 0) » -> (rest, vector or None)."""
    m = re.search(_START_RE, text, re.I)
    if not m:
        return text, None
    vals = [sp.nsimplify(v) for v in re.split(r"\s*[,;]\s*", m.group(1).strip("() ")) if v]
    if len(vals) != n:
        raise ParseError(T("Le vecteur de départ doit avoir %(n)s composantes.", n=n))
    return text[:m.start()], vals


def _aug_tex(M, ncols_left):
    cols = "c" * ncols_left + "|" + "c" * (M.cols - ncols_left)
    rows = [" & ".join(tex(M[i, j]) for j in range(M.cols)) for i in range(M.rows)]
    return r"\left(\begin{array}{" + cols + "}" + r" \\ ".join(rows) + r"\end{array}\right)"


def _row_name(i):
    return f"{pick('L', 'R')}{i + 1}"


def _gauss(res, A, b, V):
    M = A.row_join(b)
    n, m = A.rows, A.cols
    steps, r = [], 0
    pivots = []
    for c in range(m):
        if r >= n:
            break
        p = next((i for i in range(r, n) if M[i, c] != 0), None)
        if p is None:
            continue
        ops = []
        if p != r:
            M.row_swap(p, r)
            ops.append((f"{_row_name(r)} ↔ {_row_name(p)}", rf"{_row_name(r)[0]}_{{{r + 1}}} \leftrightarrow {_row_name(p)[0]}_{{{p + 1}}}"))
        for i in range(r + 1, n):
            if M[i, c] != 0:
                f = M[i, c] / M[r, c]
                M[i, :] = M[i, :] - f * M[r, :]
                M[i, :] = M[i, :].applyfunc(sp.nsimplify)
                coef = "" if abs(f) == 1 else f"{txt(abs(f))} "
                coef_tex = "" if abs(f) == 1 else _paren_coef(abs(f))
                sign = "−" if f > 0 else "+"
                L = _row_name(0)[0]
                ops.append((f"{_row_name(i)} ← {_row_name(i)} {sign} {coef}{_row_name(r)}",
                            rf"{L}_{{{i + 1}}} \leftarrow {L}_{{{i + 1}}} {'-' if f > 0 else '+'} {coef_tex}{L}_{{{r + 1}}}"))
        if ops:
            steps.append((ops, M.copy()))
        pivots.append(c)
        r += 1
    return M, steps, pivots


def _paren_coef(v):
    s = tex(v)
    return (rf"\left({s}\right) " if not v.is_Integer else s + " ")


def _gauss_pod(res, A, b, V):
    n = A.cols
    shown = r",\quad ".join(tex(sp.Eq(sum(A[i, j] * V[j] for j in range(n)), b[i], evaluate=False)) for i in range(A.rows))
    res.interpretation(shown, ", ".join(f"{txt(sum(A[i, j] * V[j] for j in range(n)))} = {txt(b[i])}" for i in range(A.rows)))
    M, steps, pivots = _gauss(res, A, b, V)
    inconsistent = any(all(M[i, j] == 0 for j in range(n)) and M[i, n] != 0 for i in range(M.rows))
    sol = sp.linsolve((A, b), *V)
    if inconsistent or sol == sp.EmptySet:
        res.add(T("Solution"), note(T("Le système n'a pas de solution : une ligne donne 0 = %(c)s.",
                                      c=txt(next(M[i, n] for i in range(M.rows) if all(M[i, j] == 0 for j in range(n)))))), primary=True)
    else:
        s = list(sol)[0]
        free = [v for v, e in zip(V, s) if e == v]
        res.add(T("Solution"), [item(latex=r",\quad ".join(f"{tex(v)} = {tex(e)}" for v, e in zip(V, s) if e != v),
                                     text=", ".join(f"{v} = {txt(e)}" for v, e in zip(V, s) if e != v),
                                     caption=(T("%(v)s libre(s) : infinité de solutions", v=", ".join(map(str, free))) if free else T("solution unique")))],
                primary=True)
    items = [item(latex=_aug_tex(A.row_join(b), n), text=txt(A.row_join(b)), caption=T("matrice augmentée (A | b)"))]
    for ops, Mk in steps:
        items.append(item(latex=_aug_tex(Mk, n), text=txt(Mk), caption=pick(" ; ", "; ").join(o for o, _ in ops)))
    res.add(T("Élimination (forme échelonnée)"), items)
    if not inconsistent and sol != sp.EmptySet and len(pivots) == n:
        back = []
        vals = {}
        for i in reversed(range(len(pivots))):
            c = pivots[i]
            rhs = M[i, n] - sum(M[i, j] * vals.get(V[j], V[j]) for j in range(c + 1, n))
            val = sp.nsimplify(rhs / M[i, c])
            row_expr = sum(M[i, j] * V[j] for j in range(c, n))
            back.append(item(latex=rf"{tex(row_expr)} = {tex(M[i, n])} \;\Rightarrow\; {tex(V[c])} = {tex(val)}",
                             text=f"{txt(row_expr)} = {txt(M[i, n])} ⇒ {V[c]} = {txt(val)}"))
            vals[V[c]] = val
        res.add(T("Remontée (substitution arrière)"), back)
    res.add(T("Méthode"), note(T("On annule les coefficients sous chaque pivot par des opérations sur les lignes, qui ne changent pas "
                                 "l'ensemble des solutions, puis on résout le système triangulaire de bas en haut.")))
    return True


def _iterative(res, A, b, V, x0, seidel):
    import numpy as np
    n = len(V)
    if any(A[i, i] == 0 for i in range(n)):
        raise ParseError(T("Un coefficient diagonal est nul : réordonnez les équations."))
    name = T("Méthode de Gauss-Seidel") if seidel else T("Méthode de Jacobi")
    Af = np.array(A.tolist(), dtype=float)
    bf = np.array([float(v) for v in b], dtype=float)
    x = np.array([float(v) for v in x0], dtype=float)
    rows = [(0, x.copy(), None)]
    conv = False
    for k in range(1, 201):
        new = x.copy()
        for i in range(n):
            src = new if seidel else x
            s = sum(Af[i, j] * src[j] for j in range(n) if j != i)
            new[i] = (bf[i] - s) / Af[i, i]
        d = float(np.max(np.abs(new - x)))
        x = new
        rows.append((k, x.copy(), d))
        if not np.all(np.isfinite(x)) or d > 1e12:
            break
        if d < 1e-12:
            conv = True
            break
    shown_V = [tex(v) for v in V]
    res.interpretation(r",\quad ".join(tex(sp.Eq(sum(A[i, j] * V[j] for j in range(n)), b[i], evaluate=False)) for i in range(n))
                       + rf",\quad \text{{{name}}}",
                       ", ".join(f"{txt(sum(A[i, j] * V[j] for j in range(n)))} = {txt(b[i])}" for i in range(n)) + f", {name}")
    exact = sp.linsolve((A, b), *V)
    if conv:
        res.add(T("Solution approchée"), item(latex=r",\quad ".join(rf"{v} \approx {_g(c, 10)}" for v, c in zip(shown_V, x)),
                                              text=", ".join(f"{v} ≈ {_g(c, 10)}" for v, c in zip(V, x)),
                                              caption=T("après %(k)s itérations", k=rows[-1][0])), primary=True)
    else:
        res.add(T("Solution approchée"), note(T("Les itérations divergent (ou convergent trop lentement) pour ce système.")), primary=True)
    # the iteration formulas
    forms = []
    for i in range(n):
        terms = []
        for j in range(n):
            if j != i and A[i, j] != 0:
                k_ = "k+1" if (seidel and j < i) else "k"
                terms.append((A[i, j], rf"{tex(V[j])}^{{({k_})}}", f"{V[j]}({k_})"))
        num_tex = tex(b[i]) + "".join((" - " if c > 0 else " + ") + ("" if abs(c) == 1 else tex(abs(c))) + " " + t_ for c, t_, _ in terms)
        num_txt = txt(b[i]) + "".join((" − " if c > 0 else " + ") + ("" if abs(c) == 1 else txt(abs(c))) + s_ for c, _, s_ in terms)
        forms.append(item(latex=rf"{tex(V[i])}^{{(k+1)}} = \frac{{{num_tex}}}{{{tex(A[i, i])}}}",
                          text=f"{V[i]}(k+1) = ({num_txt}) / {txt(A[i, i])}"))
    res.add(T("Formules d'itération"), forms)
    show = rows if len(rows) <= 12 else rows[:9] + rows[-2:]

    def table(digits):
        head = "k & " + " & ".join(rf"{v}^{{(k)}}" for v in shown_V) + r" & \|\Delta\|_\infty \\ \hline "
        body = r" \\ ".join(f"{k} & " + " & ".join(_g(c, digits) for c in xv) + f" & {'' if d is None else _g(d, 3)}" for k, xv, d in show)
        return r"\begin{array}{r|" + "l" * n + "|l}" + head + body + r"\end{array}"

    tab = item(latex=table(10), text=pick(" ; ", "; ").join(f"k = {k}{colon()}" + ", ".join(_g(c, 10) for c in xv) for k, xv, _ in show))
    tab["narrow"] = table(6)
    res.add(T("Itérations"), tab)
    D = np.diag(np.diag(Af))
    L, U = np.tril(Af, -1), np.triu(Af, 1)
    Mit = -np.linalg.solve(D + L, U) if seidel else -np.linalg.solve(D, L + U)
    rho = float(max(abs(np.linalg.eigvals(Mit))))
    dom = all(abs(Af[i, i]) > sum(abs(Af[i, j]) for j in range(n) if j != i) for i in range(n))
    notes = [item(latex=rf"\rho(M) \approx {_g(rho, 6)}", text=f"ρ(M) ≈ {_g(rho, 6)}",
                  caption=(T("rayon spectral de la matrice d'itération < 1 : la méthode converge") if rho < 1 else
                           T("rayon spectral de la matrice d'itération ≥ 1 : la méthode diverge")))]
    notes.append(note(T("La matrice est à diagonale strictement dominante : convergence garantie.") if dom else
                      T("La matrice n'est pas à diagonale strictement dominante.")))
    res.add(T("Convergence"), notes)
    if exact != sp.EmptySet and len(exact) == 1:
        s = list(exact)[0]
        if all(e.is_number for e in s):
            res.add(T("Solution exacte"), item(latex=r",\quad ".join(f"{v} = {tex(e)}" for v, e in zip(shown_V, s)),
                                               text=", ".join(f"{v} = {txt(e)}" for v, e in zip(V, s))))
    return True


def _power_method(res, A, x0):
    import numpy as np
    n = A.rows
    Af = np.array(A.tolist(), dtype=float)
    x = np.array([float(v) for v in x0], dtype=float) if x0 else np.ones(n)
    rows, lam_prev, lam, conv = [(0, x.copy(), None)], None, None, False
    for k in range(1, 301):
        y = Af @ x
        i = int(np.argmax(np.abs(y)))
        if y[i] == 0:
            raise ParseError(T("Le vecteur de départ est dans le noyau : choisissez-en un autre."))
        lam = float(y[i])
        x = y / lam
        rows.append((k, x.copy(), lam))
        if lam_prev is not None and abs(lam - lam_prev) < 1e-13 * max(1, abs(lam)):
            conv = True
            break
        lam_prev = lam
    ray = float(x @ (Af @ x) / (x @ x))
    start = list(x0) if x0 else [1] * n
    res.interpretation(tex(A) + rf",\quad x_0 = \left({', '.join(tex(v) for v in start)}\right)", f"{txt(A)}, x0 = ({', '.join(txt(v) for v in start)})")
    if not conv:
        res.add(T("Valeur propre dominante"), note(T("Pas de convergence après %(k)s itérations : il y a sans doute plusieurs valeurs propres "
                                                    "dominantes de même module (par exemple complexes conjuguées).", k=rows[-1][0])), primary=True)
    res.add(T("Valeur propre dominante") if conv else T("Dernière itération"), [item(latex=rf"\lambda_1 \approx {_g(lam, 12)}", text=f"λ1 ≈ {_g(lam, 12)}",
                                                caption=T("après %(k)s itérations", k=rows[-1][0]) if conv else T("sans convergence nette après %(k)s itérations", k=rows[-1][0])),
                                           item(latex=r"v_1 \approx \left(" + ", ".join(_g(c, 8) for c in x) + r"\right)",
                                                text="v1 ≈ (" + ", ".join(_g(c, 8) for c in x) + ")", caption=T("vecteur propre associé (plus grande composante = 1)"))],
            primary=conv)
    res.add(T("Schéma"), item(latex=r"y_{k} = A x_{k-1},\quad \lambda_k = (y_k)_{i_{\max}},\quad x_k = \frac{y_k}{\lambda_k}",
                              text="y_k = A x_(k−1), λ_k = largest component of y_k, x_k = y_k / λ_k" if not _fr() else
                              "y_k = A x_(k−1), λ_k = plus grande composante de y_k, x_k = y_k / λ_k"))
    show = rows if len(rows) <= 10 else rows[:8] + rows[-2:]

    def table(d):
        return (r"\begin{array}{r|l|l}k & x_k & \lambda_k \\ \hline "
                + r" \\ ".join(rf"{k} & ({', '.join(_g(c, d) for c in xv)}) & {'' if lv is None else _g(lv, d + 2)}" for k, xv, lv in show) + r"\end{array}")

    tab = item(latex=table(6), text=pick(" ; ", "; ").join(f"k = {k}{colon()}λ ≈ {_g(lv, 8)}" for k, _, lv in show if lv is not None))
    tab["narrow"] = table(4)
    res.add(T("Itérations"), tab)
    res.add(T("Quotient de Rayleigh"), item(latex=rf"\frac{{x^T A x}}{{x^T x}} \approx {_g(ray, 12)}", text=f"xᵀAx / xᵀx ≈ {_g(ray, 12)}"))
    try:
        ev = list(A.eigenvals())
        ev.sort(key=lambda v: -abs(complex(sp.N(v))))
        if len(ev) >= 1 and sp.im(sp.N(ev[0])) == 0:
            items = [eq_item(Symbol("λ_1"), sp.nsimplify(sp.simplify(ev[0])), caption=T("valeur exacte"))]
            if len(ev) >= 2 and abs(complex(sp.N(ev[0]))) > 0:
                r = abs(complex(sp.N(ev[1]))) / abs(complex(sp.N(ev[0])))
                items.append(item(latex=rf"\left|\frac{{\lambda_2}}{{\lambda_1}}\right| \approx {_g(r, 6)}", text=f"|λ2/λ1| ≈ {_g(r, 6)}",
                                  caption=T("l'erreur est multipliée par ce rapport à chaque itération")))
            res.add(T("Comparaison"), items)
    except Exception:
        pass
    return True


def _fr():
    from .common import _lang_is_fr
    return _lang_is_fr()


def _divided_differences(res, pts):
    x = Symbol("x")
    n = len(pts)
    xs, table = [p[0] for p in pts], [[p[1] for p in pts]]
    for k in range(1, n):
        prev = table[-1]
        table.append([sp.nsimplify((prev[i + 1] - prev[i]) / (xs[i + k] - xs[i])) for i in range(n - k)])
    coefs = [col[0] for col in table]
    terms, prod = [], S.One
    P = S.Zero
    for k, c in enumerate(coefs):
        P += c * prod
        terms.append((c, prod))
        prod = prod * (x - xs[k])
    P = sp.expand(P)
    ltx, ttx = "", ""
    for k, (c, _) in enumerate(terms):
        if c == 0:
            continue
        facs = [(x - xs[j]) for j in range(k)]
        f_tex = "".join(tex(v) if v == x else rf"({tex(v)})" for v in facs)
        f_txt = "".join(str(v) if v == x else f"({txt(v)})" for v in facs)
        a = abs(c)
        c_tex = "" if (a == 1 and facs) else tex(a) + (r"\," if facs else "")
        c_txt = "" if (a == 1 and facs) else txt(a) + (" " if facs else "")
        if not ltx:
            ltx, ttx = ("-" if c < 0 else "") + c_tex + f_tex, ("−" if c < 0 else "") + c_txt + f_txt
        else:
            ltx += (" - " if c < 0 else " + ") + c_tex + f_tex
            ttx += (" − " if c < 0 else " + ") + c_txt + f_txt
    newton_tex, newton_txt = ltx or "0", ttx or "0"
    pts_txt = ", ".join(f"({txt(a)}, {txt(b)})" for a, b in pts)
    res.interpretation(T(r"\text{différences divisées : } %(p)s", p=", ".join(rf"({tex(a)}, {tex(b)})" for a, b in pts)),
                       T("différences divisées : %(p)s", p=pts_txt))
    res.add(T("Polynôme de Newton"), [item(latex=f"P(x) = {newton_tex}", text=f"P(x) = {newton_txt}"),
                                       item(latex=f"P(x) = {tex(P)}", text=f"P(x) = {txt(P)}", caption=T("forme développée"))], primary=True)
    header = r"x_i & f[x_i]" + "".join(rf" & f[\ldots]_{{{k}}}" for k in range(1, n))
    lines = []
    for i in range(n):
        cells = [tex(xs[i])] + [tex(table[k][i]) if i < len(table[k]) else "" for k in range(n)]
        lines.append(" & ".join(cells))
    res.add(T("Tableau des différences divisées"), item(latex=r"\begin{array}{c|" + "c" * n + "}" + header + r" \\ \hline " + r" \\ ".join(lines) + r"\end{array}",
                                                       text=pick(" ; ", "; ").join(", ".join(txt(v) for v in col) for col in table),
                                                       caption=T("la première ligne donne les coefficients de la forme de Newton")))
    formula = item(latex=r"f[x_i, \ldots, x_{i+k}] = \frac{f[x_{i+1}, \ldots, x_{i+k}] - f[x_i, \ldots, x_{i+k-1}]}{x_{i+k} - x_i}",
                   text="f[x_i, …, x_(i+k)] = (f[x_(i+1), …, x_(i+k)] − f[x_i, …, x_(i+k−1)]) / (x_(i+k) − x_i)")
    formula["narrow"] = r"f[x_{i..i+k}] = \frac{f[x_{i+1..i+k}] - f[x_{i..i+k-1}]}{x_{i+k} - x_i}"      # narrow screens: short index ranges
    res.add(T("Formule"), formula)
    lo, hi = float(min(xs)), float(max(xs))
    pad = max(0.5, (hi - lo) / 6)
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [("P", P)], xrange=(lo - pad, hi + pad),
                                                    points=[(float(a), float(b), f"({txt(a)}, {txt(b)})") for a, b in pts]))
    return True


def _natural_spline(res, pts):
    x = Symbol("x")
    pts = sorted(pts, key=lambda p: p[0])
    n = len(pts) - 1
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    h = [xs[i + 1] - xs[i] for i in range(n)]
    Ms = sp.symbols(f"M0:{n + 1}")
    eqs = [sp.Eq(Ms[0], 0), sp.Eq(Ms[n], 0)]
    for i in range(1, n):
        eqs.append(sp.Eq(h[i - 1] * Ms[i - 1] + 2 * (h[i - 1] + h[i]) * Ms[i] + h[i] * Ms[i + 1],
                         6 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])))
    sol = sp.solve(eqs, Ms, dict=True)[0]
    M = [sp.nsimplify(sol[m_]) for m_ in Ms]
    pieces = []
    for i in range(n):
        S_i = (M[i] * (xs[i + 1] - x) ** 3 / (6 * h[i]) + M[i + 1] * (x - xs[i]) ** 3 / (6 * h[i])
               + (ys[i] / h[i] - M[i] * h[i] / 6) * (xs[i + 1] - x) + (ys[i + 1] / h[i] - M[i + 1] * h[i] / 6) * (x - xs[i]))
        pieces.append(sp.expand(S_i))
    pts_tex = ", ".join(rf"({tex(a)}, {tex(b)})" for a, b in pts)
    res.interpretation(T(r"\text{spline cubique naturelle par } %(p)s", p=pts_tex),
                       T("spline cubique naturelle par %(p)s", p=", ".join(f"({txt(a)}, {txt(b)})" for a, b in pts)))
    res.add(T("Spline"), [item(latex=rf"S(x) = {tex(P)}", text=f"S(x) = {txt(P)}",
                               caption=T("sur [%(a)s, %(b)s]", a=txt(xs[i]), b=txt(xs[i + 1]))) for i, P in enumerate(pieces)], primary=True)
    res.add(T("Dérivées secondes aux nœuds"), [item(latex=r",\quad ".join(rf"M_{{{i}}} = {tex(v)}" for i, v in enumerate(M)),
                                                    text=", ".join(f"M{i} = {txt(v)}" for i, v in enumerate(M)),
                                                    caption=T("M₀ = Mₙ = 0 (spline naturelle)"))] +
            [item(latex=tex(e), text=txt(e.lhs) + " = " + txt(e.rhs)) for e in eqs[2:]])
    res.add(T("Conditions"), note(T("Sur chaque intervalle, S est un polynôme de degré 3 ; S, S′ et S″ sont continues aux nœuds, "
                                    "et S″ = 0 aux extrémités.")))
    expr = sp.Piecewise(*[(P, x <= xs[i + 1]) for i, P in enumerate(pieces[:-1])], (pieces[-1], True))
    lo, hi = float(xs[0]), float(xs[-1])
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [("S", expr)], xrange=(lo, hi),
                                                    points=[(float(a), float(b), f"({txt(a)}, {txt(b)})") for a, b in pts]))
    return True


# ---- IEEE 754

def _ieee_round(v, mbits, ebits):
    """Round the Fraction v to binary floating point (round to nearest, ties to even): (sign, exponent field, mantissa field, stored Fraction)."""
    from fractions import Fraction
    bias = 2 ** (ebits - 1) - 1
    emin, emax = 1 - bias, bias
    if v == 0:
        return 0, 0, 0, Fraction(0)
    s = 1 if v < 0 else 0
    a = abs(v)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    if Fraction(2) ** (e + 1) <= a:
        e += 1
    e = max(e, emin)
    Mi = round(a / Fraction(2) ** e * 2 ** mbits)
    if Mi >= 2 ** (mbits + 1):
        Mi //= 2
        e += 1
    if e > emax:
        return s, 2 ** ebits - 1, 0, None
    sign = -1 if s else 1
    if Mi >= 2 ** mbits:
        return s, e + bias, Mi - 2 ** mbits, sign * Fraction(Mi) * Fraction(2) ** (e - mbits)
    return s, 0, Mi, sign * Fraction(Mi) * Fraction(2) ** (e - mbits)


def _exact_decimal(fr):
    """A dyadic Fraction written exactly in decimal."""
    from decimal import Decimal, getcontext
    getcontext().prec = 1200
    d = Decimal(fr.numerator) / Decimal(fr.denominator)
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _to_fraction(text):
    from fractions import Fraction
    t = text.strip().replace(" ", "")
    if re.fullmatch(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", t):
        return Fraction(t), t
    if re.fullmatch(r"[-+]?\d+/\d+", t):
        return Fraction(t), t
    e = parse_math(text)
    if not e.is_number or not e.is_real:
        raise ParseError(T("Un nombre réel est attendu."))
    if e.is_Rational:
        return Fraction(int(e.p), int(e.q)), txt(e)
    return Fraction(str(sp.N(e, 60))), txt(e)


def _ieee754(res, text, double):
    v, shown = _to_fraction(text)
    mbits, ebits = (52, 11) if double else (23, 8)
    bias = 2 ** (ebits - 1) - 1
    s, E, F, stored = _ieee_round(v, mbits, ebits)
    fmt = T("double précision (64 bits)") if double else T("simple précision (32 bits)")
    res.interpretation(rf"{shown}\ \text{{{T('en IEEE 754')}, {fmt}}}", f"{shown}, IEEE 754, {fmt}")
    eb, mb = f"{E:0{ebits}b}", f"{F:0{mbits}b}"
    word = int(f"{s}{eb}{mb}", 2)
    hexw = f"{word:0{(1 + ebits + mbits) // 4}X}"
    bits = item(latex=rf"\texttt{{{s}\ {eb}\ {mb}}}", text=f"{s} {eb} {mb}", caption=T("signe, exposant, mantisse"))
    cut = 26 if double else 12      # narrow screens: sign and exponent, then the mantissa on two lines
    bits["narrow"] = rf"\begin{{array}}{{l}}\texttt{{{s}\ {eb}}} \\ \texttt{{{mb[:cut]}}} \\ \texttt{{{mb[cut:]}}}\end{{array}}"
    res.add(T("Représentation"), [bits, item(latex=rf"\texttt{{0x{hexw}}}", text=f"0x{hexw}", caption=T("hexadécimal"))], primary=True)
    if stored is None:
        res.add(T("Valeur stockée"), note(T("Dépassement de capacité : le nombre est arrondi à l'infini.")))
        return True
    normal = E != 0
    e_val = (E - bias) if normal else 1 - bias
    lead = "1" if normal else "0"
    frac_bits = mb.rstrip("0") or "0"

    def fields(m_shown, narrow=False):
        sep = r" \\ & " if narrow else r",\ "
        return (r"\begin{array}{l|l}" + rf"\text{{{T('signe')}}} & s = {s} \\ "
                + rf"\text{{{T('exposant')}}} & \texttt{{{eb}}} = {E}" + (rf"{sep}e = {E} - {bias} = {e_val}" if normal else rf"\ ({T('dénormalisé')})")
                + rf" \\ \text{{{T('mantisse')}}} & {m_shown} \end{{array}}")

    tab = item(latex=fields(rf"\texttt{{{mb}}}"), text=f"s = {s}{pick(' ; ', '; ')}E = {eb} = {E}, e = {e_val}{pick(' ; ', '; ')}f = {mb}")
    tab["narrow"] = fields(r"\texttt{" + mb[:cut] + r"} \\ & \texttt{" + mb[cut:] + r"}", narrow=True)
    res.add(T("Champs"), [tab, item(latex=rf"x = (-1)^{{{s}}} \times ({lead}.{frac_bits})_2 \times 2^{{{e_val}}}",
                                    text=f"x = (−1)^{s} × ({lead}.{frac_bits})₂ × 2^{e_val}")])
    exact = _exact_decimal(stored)
    err = abs(stored - v)
    res.add(T("Valeur stockée"), [item(latex=exact, text=exact, caption=T("valeur exacte du nombre machine"))]
            + ([item(latex=rf"|\tilde x - x| \approx {sp.latex(sp.Float(float(err), 4))}", text=f"|x̃ − x| ≈ {float(err):.4g}",
                     caption=T("erreur d'arrondi absolue"))] if err else [note(T("Le nombre est représenté exactement."))])
            + ([item(latex=rf"\frac{{|\tilde x - x|}}{{|x|}} \approx {sp.latex(sp.Float(float(err / abs(v)), 4))} \le u = 2^{{-{mbits + 1}}} \approx {sp.latex(sp.Float(2.0 ** -(mbits + 1), 4))}",
                     text=f"|x̃ − x| / |x| ≈ {float(err / abs(v)):.4g} ≤ u = 2^-{mbits + 1}", caption=T("erreur relative et précision unité"))] if err and v else []))
    res.add(T("Méthode"), note(T("On écrit |x| = 1,f × 2^e en binaire, on stocke e + %(b)s sur %(eb)s bits et les %(mb)s premiers bits de f, "
                                 "arrondis au plus proche (à égalité, vers le bit pair).", b=bias, eb=ebits, mb=mbits)))
    return True


def _machine_epsilon(res, double):
    mbits = 52 if double else 23
    fmt = T("double précision (64 bits)") if double else T("simple précision (32 bits)")
    eps = 2.0 ** -mbits
    res.interpretation(rf"\varepsilon_{{\text{{mach}}}},\ \text{{{fmt}}}", f"ε_mach, {fmt}")
    res.add(T("Epsilon machine"), item(latex=rf"\varepsilon = 2^{{-{mbits}}} \approx {sp.latex(sp.Float(eps, 16 if double else 8))}",
                                       text=f"ε = 2^-{mbits} ≈ {eps:.16g}" if double else f"ε = 2^-{mbits} ≈ {eps:.8g}",
                                       caption=T("écart entre 1 et le nombre machine suivant")), primary=True)
    u = 2.0 ** -(mbits + 1)
    ebits = 11 if double else 8
    bias = 2 ** (ebits - 1) - 1
    big = (2 - 2.0 ** -mbits) * 2.0 ** bias
    small = 2.0 ** (1 - bias)
    res.add(T("Valeurs liées"), [item(latex=rf"u = \frac{{\varepsilon}}{{2}} = 2^{{-{mbits + 1}}} \approx {sp.latex(sp.Float(u, 6))}",
                                      text=f"u = ε/2 = 2^-{mbits + 1} ≈ {u:.6g}", caption=T("précision unité : borne de l'erreur relative d'arrondi")),
                                 item(latex=rf"x_{{\max}} = (2 - 2^{{-{mbits}}}) \times 2^{{{bias}}} \approx {sp.latex(sp.Float(big, 6))}",
                                      text=f"x_max ≈ {big:.6g}", caption=T("plus grand nombre fini")),
                                 item(latex=rf"x_{{\min}} = 2^{{{1 - bias}}} \approx {sp.latex(sp.Float(small, 6))}",
                                      text=f"x_min ≈ {small:.6g}", caption=T("plus petit nombre normalisé positif"))])
    res.add(T("Remarque"), note(T("En arrondi au plus proche, 1 + x est arrondi à 1 dès que x ≤ u ; chiffres significatifs décimaux ≈ %(d)s.",
                                  d=16 if double else 7)))
    return True


# ---- quadrature error bounds, Gauss-Legendre, Richardson, finite differences

def _max_abs(expr, x, a, b):
    """max of |expr| on [a, b]: exact at an endpoint or critical point when possible, else numeric."""
    import numpy as np
    fn = sp.lambdify(x, expr, "numpy")
    grid = np.linspace(float(a), float(b), 4001)
    vals = np.abs(np.asarray(fn(grid), dtype=float) * np.ones_like(grid))
    gmax = float(np.nanmax(vals))
    cands = [a, b]
    try:
        with time_limit(3):
            crit = sp.solveset(sp.diff(expr, x), x, sp.Interval(a, b))
        if isinstance(crit, sp.FiniteSet) and len(crit) <= 10:
            cands += list(crit)
    except (Timeout, Exception):  # noqa: BLE001
        pass
    best = max(cands, key=lambda c: abs(float(expr.subs(x, c))))
    bval = sp.nsimplify(sp.simplify(sp.Abs(expr.subs(x, best))))
    if float(bval) >= gmax * (1 - 1e-9):
        return bval, best
    return sp.Float(gmax, 8), None


def _rule_of(low):
    if re.search(r"simpson", low):
        return "simpson"
    if re.search(r"point\s+milieu|points\s+milieux|midpoint|rectangles?", low):
        return "midpoint"
    if re.search(r"trap[eè]z|trapezoid|trapeze", low):
        return "trapz"
    return None


def _error_bound(res, rule, f, x, a, b, n=None, eps=None):
    k, c = {"trapz": (2, 12), "midpoint": (2, 24), "simpson": (4, 180)}[rule]
    name = {"trapz": T("Méthode des trapèzes"), "midpoint": T("Méthode du point milieu"), "simpson": T("Méthode de Simpson")}[rule]
    dk = sp.diff(f, x, k)
    Mk, where = _max_abs(dk, x, a, b)
    L = b - a
    Msym = rf"M_{k}"
    formula = rf"|E| \le \frac{{(b - a)^{{{k + 1}}}}}{{{c}\, n^{{{k}}}}}\, {Msym},\quad {Msym} = \max_{{[a, b]}} |f^{{({k})}}|"
    J = Integral(f, (x, a, b))
    lead = rf"{tex(J)},\ \text{{{name}}}"
    if eps is not None:
        need = (L ** (k + 1) * Mk / (c * eps)) ** sp.Rational(1, k)
        nv = math.ceil(float(need) - 1e-12)
        nv = max(nv, 1)
        if rule == "simpson" and nv % 2:
            nv += 1
        k10 = math.log10(eps)
        eps_tex, eps_txt = (rf"10^{{{round(k10)}}}", f"10^{round(k10)}") if abs(k10 - round(k10)) < 1e-12 else (_g(eps), _g(eps))
        res.interpretation(lead + rf",\ |E| \le {eps_tex}", f"{txt(J)}, {name}, |E| ≤ {eps_txt}")
        res.add(T("Nombre de subdivisions"), item(latex=rf"n = {nv}", text=f"n = {nv}",
                                                  caption=T("n pair pour Simpson") if rule == "simpson" else T("plus petit entier qui convient")), primary=True)
        res.add(T("Calcul"), [item(latex=rf"f^{{({k})}}(x) = {tex(dk)},\quad {Msym} = {tex(Mk)}" + (rf" \approx {_g(Mk, 6)}" if not Mk.is_Rational else ""),
                                   text=f"f^({k})(x) = {txt(dk)}, M{k} = {txt(Mk)}"),
                              item(latex=rf"n \ge \left(\frac{{(b - a)^{{{k + 1}}} {Msym}}}{{{c}\, \varepsilon}}\right)^{{1/{k}}} \approx {_g(need, 6)}",
                                   text=f"n ≥ ((b − a)^{k + 1} M{k} / ({c} ε))^(1/{k}) ≈ {_g(need, 6)}")])
        n = nv
    else:
        bound = sp.nsimplify(L ** (k + 1) * Mk / (c * n ** k))
        res.interpretation(lead + rf",\ n = {n}", f"{txt(J)}, {name}, n = {n}")
        res.add(T("Majoration de l'erreur"), item(latex=rf"|E| \le \frac{{{tex(L)}^{{{k + 1}}} \times {tex(Mk)}}}{{{c} \times {n}^{{{k}}}}} = {tex(bound)}"
                                                         + (rf" \approx {_g(bound, 6)}" if not bound.is_Integer else ""),
                                                   text=f"|E| ≤ {txt(bound)} ≈ {_g(bound, 6)}"), primary=True)
        res.add(T("Calcul"), item(latex=rf"f^{{({k})}}(x) = {tex(dk)},\quad {Msym} = {tex(Mk)}" + (rf"\ \text{{({T('atteint en')} x = {tex(where)})}}" if where is not None else ""),
                                  text=f"f^({k})(x) = {txt(dk)}, M{k} = {txt(Mk)}"))
    res.add(T("Formule"), item(latex=formula, text=f"|E| ≤ (b − a)^{k + 1} M{k} / ({c} n^{k})"))
    # the actual error for comparison
    import numpy as np
    fv = sp.lambdify(x, f, "numpy")
    fa, fb = float(a), float(b)
    xs = np.linspace(fa, fb, n + 1)
    ys = np.asarray(fv(xs), dtype=float) * np.ones_like(xs)
    hh = (fb - fa) / n
    if rule == "trapz":
        ap = hh * (ys[0] / 2 + ys[1:-1].sum() + ys[-1] / 2)
    elif rule == "simpson":
        ap = hh / 3 * (ys[0] + ys[-1] + 4 * ys[1:-1:2].sum() + 2 * ys[2:-1:2].sum())
    else:
        ap = hh * np.asarray(fv((xs[:-1] + xs[1:]) / 2), dtype=float).sum()
    try:
        with time_limit(4):
            ex = sp.integrate(f, (x, a, b))
        exv = float(ex) if not ex.has(Integral) else None
    except (Timeout, Exception):  # noqa: BLE001
        exv = None
    if exv is None:
        exv = float(Integral(f, (x, a, b)).evalf(20))
    res.add(T("Vérification"), item(latex=rf"I_{{{n}}} \approx {_g(ap, 12)},\quad |I - I_{{{n}}}| \approx {_g(abs(ap - exv), 4)}",
                                    text=f"I_{n} ≈ {_g(ap, 12)}, |I − I_{n}| ≈ {_g(abs(ap - exv), 4)}", caption=T("erreur effective, sous la borne")))
    return True


def _gauss_legendre(res, npts, f, x, a, b):
    t = Symbol("t")
    if npts <= 4:
        P = sp.legendre(npts, t)
        nodes = sorted(sp.solve(P, t), key=lambda v: float(v))
        dP = sp.diff(P, t)
        weights = [sp.nsimplify(sp.radsimp(sp.simplify(2 / ((1 - r ** 2) * dP.subs(t, r) ** 2)))) for r in nodes]
        nodes = [sp.radsimp(sp.simplify(r)) for r in nodes]
    else:
        from sympy.integrals.quadrature import gauss_legendre
        nodes, weights = gauss_legendre(npts, 20)
        nodes, weights = [sp.Float(v, 15) for v in nodes], [sp.Float(v, 15) for v in weights]
    half, mid = (b - a) / 2, (a + b) / 2
    approx_ = half * sum(w * f.subs(x, half * r + mid) for r, w in zip(nodes, weights))
    approx_ = sp.nsimplify(sp.simplify(approx_)) if all(v.is_algebraic for v in nodes) and f.is_polynomial(x) else sp.N(approx_, 15)
    J = Integral(f, (x, a, b))
    res.interpretation(rf"{tex(J)},\ \text{{Gauss-Legendre}},\ n = {npts}", f"{txt(J)}, Gauss-Legendre, n = {npts}")
    res.add(T("Approximation"), eq_item(Symbol("I_" + str(npts)), approx_) if approx_.is_Rational or not approx_.is_Float else
            item(latex=rf"I_{{{npts}}} \approx {_g(approx_, 12)}", text=f"I_{npts} ≈ {_g(approx_, 12)}"), primary=True)
    res.add(T("Nœuds et poids sur [−1, 1]"), item(latex=r"\begin{array}{c|c}t_i & w_i \\ \hline " + r" \\ ".join(f"{tex(r)} & {tex(w)}" for r, w in zip(nodes, weights)) + r"\end{array}",
                                                   text=pick(" ; ", "; ").join(f"t = {txt(r)}, w = {txt(w)}" for r, w in zip(nodes, weights)),
                                                   caption=T("racines du polynôme de Legendre P_%(n)s", n=npts)))
    if (a, b) != (-1, 1):
        res.add(T("Changement de variable"), item(latex=rf"x = {tex(half)}\, t + {tex(mid)},\quad \int_a^b f(x)\,dx = {tex(half)} \sum_i w_i\, f(x_i)",
                                                  text=f"x = {txt(half)} t + {txt(mid)}"))
    try:
        with time_limit(4):
            ex = sp.integrate(f, (x, a, b))
        if not ex.has(Integral):
            err = abs(float(ex) - float(approx_))
            res.add(T("Valeur exacte"), [eq_item(J, sp.simplify(ex)), item(latex=rf"|I - I_{{{npts}}}| \approx {_g(err, 4)}", text=f"|I − I_{npts}| ≈ {_g(err, 4)}")])
    except (Timeout, Exception):  # noqa: BLE001
        pass
    res.add(T("Propriété"), note(T("La quadrature de Gauss à n points est exacte pour les polynômes de degré au plus 2n − 1 = %(d)s.", d=2 * npts - 1)))
    return True


def _richardson(res, f, x, x0, h):
    import mpmath
    mpmath.mp.dps = 30
    F = sp.lambdify(x, f, "mpmath")
    x0m, hm = mpmath.mpf(sp.N(x0, 30)), mpmath.mpf(sp.N(h, 30))
    D = lambda hh: (F(x0m + hh) - F(x0m - hh)) / (2 * hh)
    d1, d2 = D(hm), D(hm / 2)
    R = (4 * d2 - d1) / 3
    exact = sp.diff(f, x).subs(x, x0)
    exv = mpmath.mpf(sp.N(exact, 30))
    res.interpretation(rf"f(x) = {tex(f)},\quad f'({tex(x0)}),\quad h = {_g(h)}", f"f(x) = {txt(f)}, f'({txt(x0)}), h = {_g(h)}")
    res.add(T("Extrapolation de Richardson"), item(latex=rf"R = \frac{{4 D(h/2) - D(h)}}{{3}} \approx {mpmath.nstr(R, 15)}",
                                                     text=f"R = (4 D(h/2) − D(h)) / 3 ≈ {mpmath.nstr(R, 15)}"), primary=True)
    res.add(T("Différences centrées"), [item(latex=rf"D(h) = \frac{{f(x + h) - f(x - h)}}{{2h}} \approx {mpmath.nstr(d1, 15)}", text=f"D(h) ≈ {mpmath.nstr(d1, 15)}"),
                                         item(latex=rf"D(h/2) \approx {mpmath.nstr(d2, 15)}", text=f"D(h/2) ≈ {mpmath.nstr(d2, 15)}")])
    res.add(T("Erreurs"), [item(latex=rf"f'({tex(x0)}) = {tex(exact)}" + ("" if exact.is_Rational else rf" \approx {mpmath.nstr(exv, 15)}"), text=f"f'({txt(x0)}) = {txt(exact)}"),
                           item(latex=rf"|D(h) - f'| \approx {mpmath.nstr(abs(d1 - exv), 3)},\quad |D(h/2) - f'| \approx {mpmath.nstr(abs(d2 - exv), 3)},\quad |R - f'| \approx {mpmath.nstr(abs(R - exv), 3)}",
                                text=f"|D(h) − f'| ≈ {mpmath.nstr(abs(d1 - exv), 3)}, |D(h/2) − f'| ≈ {mpmath.nstr(abs(d2 - exv), 3)}, |R − f'| ≈ {mpmath.nstr(abs(R - exv), 3)}")])
    res.add(T("Principe"), note(T("D(h) = f′(x) + c h² + O(h⁴) : la combinaison (4 D(h/2) − D(h)) / 3 élimine le terme en h² et donne une erreur en O(h⁴).")))
    return True


def _finite_differences(res, f, x, x0, h, kind, second):
    import mpmath
    mpmath.mp.dps = 30
    F = sp.lambdify(x, f, "mpmath")
    a, hm = mpmath.mpf(sp.N(x0, 30)), mpmath.mpf(sp.N(h, 30))
    res.interpretation(rf"f(x) = {tex(f)},\quad x = {tex(x0)},\quad h = {_g(h)}", f"f(x) = {txt(f)}, x = {txt(x0)}, h = {_g(h)}")
    if second:
        v = (F(a + hm) - 2 * F(a) + F(a - hm)) / hm ** 2
        ex = sp.diff(f, x, 2).subs(x, x0)
        exv = mpmath.mpf(sp.N(ex, 30))
        res.add(T("Dérivée seconde approchée"), item(latex=rf"\frac{{f(x + h) - 2 f(x) + f(x - h)}}{{h^2}} \approx {mpmath.nstr(v, 12)}",
                                                    text=f"(f(x + h) − 2 f(x) + f(x − h)) / h² ≈ {mpmath.nstr(v, 12)}", caption=T("erreur en O(h²)")), primary=True)
        res.add(T("Valeur exacte"), item(latex=rf"f''({tex(x0)}) = {tex(ex)}" + ("" if ex.is_Rational else rf" \approx {mpmath.nstr(exv, 12)}")
                                         + rf",\quad |\text{{{T('erreur')}}}| \approx {mpmath.nstr(abs(v - exv), 3)}",
                                         text=f"f''({txt(x0)}) = {txt(ex)}, |{T('erreur')}| ≈ {mpmath.nstr(abs(v - exv), 3)}"))
        return True
    ex = sp.diff(f, x).subs(x, x0)
    exv = mpmath.mpf(sp.N(ex, 30))
    rows = {"forward": (T("différence avant"), r"\frac{f(x + h) - f(x)}{h}", "(f(x + h) − f(x)) / h", (F(a + hm) - F(a)) / hm, "O(h)"),
            "backward": (T("différence arrière"), r"\frac{f(x) - f(x - h)}{h}", "(f(x) − f(x − h)) / h", (F(a) - F(a - hm)) / hm, "O(h)"),
            "central": (T("différence centrée"), r"\frac{f(x + h) - f(x - h)}{2h}", "(f(x + h) − f(x − h)) / (2h)", (F(a + hm) - F(a - hm)) / (2 * hm), "O(h²)")}
    name, ltx, tx, v, order = rows[kind]
    res.add(T("Dérivée approchée"), item(latex=rf"{ltx} \approx {mpmath.nstr(v, 12)}", text=f"{tx} ≈ {mpmath.nstr(v, 12)}",
                                         caption=f"{name}, {T('erreur en %(o)s', o=order)}"), primary=True)
    res.add(T("Comparaison des formules"), [item(latex=rf"\text{{{nm}}} : {mpmath.nstr(vv, 12)},\quad |\text{{{T('erreur')}}}| \approx {mpmath.nstr(abs(vv - exv), 3)}",
                                                 text=f"{nm}{colon()}{mpmath.nstr(vv, 12)}, |{T('erreur')}| ≈ {mpmath.nstr(abs(vv - exv), 3)}", caption=T("erreur en %(o)s", o=o))
                                            for nm, _, _, vv, o in rows.values()])
    res.add(T("Valeur exacte"), item(latex=rf"f'({tex(x0)}) = {tex(ex)}" + ("" if ex.is_Rational else rf" \approx {mpmath.nstr(exv, 12)}"),
                                     text=f"f'({txt(x0)}) = {txt(ex)}" + ("" if ex.is_Rational else f" ≈ {mpmath.nstr(exv, 12)}")))
    return True


# ---- one-dimensional root finding and ODE schemes

def _equation_function(body):
    rel = split_relation(body)
    if rel and rel[1] in ("=", "=="):
        f = parse_math(rel[0]) - parse_math(rel[2])
        shown = tex(parse_display(rel[0])) + " = " + tex(parse_display(rel[2]))
    else:
        f = parse_math(_function_text(body))
        shown = tex(parse_display(_function_text(body))) + " = 0"
    fs = f.free_symbols
    if len(fs) != 1:
        raise ParseError(T("Une équation en une variable est attendue."))
    return f, next(iter(fs)), shown


def _secant(res, body):
    import mpmath
    mpmath.mp.dps = 30
    m = (re.search(r"\s*,?\s*(?:entre|between)\s+(-?[\d./]+)\s+(?:et|and)\s+(-?[\d./]+)\s*$", body, re.I)
         or re.search(r"\s*,?\s*(?:sur|on|in|dans)\s+\[\s*(-?[\d./]+)\s*[,;]\s*(-?[\d./]+)\s*\]\s*$", body, re.I)
         or re.search(r"\s*,?\s*(?:avec\s+|with\s+)?x_?0\s*=\s*(-?[\d./]+)\s*(?:,|et|and)\s*x_?1\s*=\s*(-?[\d./]+)\s*$", body, re.I))
    if not m:
        raise ParseError(T("Donnez deux valeurs de départ, par ex. « méthode de la sécante pour x^3 - 2x - 5 entre 2 et 3 »."))
    f, x, shown = _equation_function(body[:m.start()])
    x0, x1 = sp.nsimplify(m.group(1)), sp.nsimplify(m.group(2))
    F = sp.lambdify(x, f, "mpmath")
    xs = [mpmath.mpf(sp.N(x0, 30)), mpmath.mpf(sp.N(x1, 30))]
    conv = False
    for _ in range(60):
        a, b = xs[-2], xs[-1]
        fa, fb = F(a), F(b)
        if fb == fa:
            break
        c = b - fb * (b - a) / (fb - fa)
        xs.append(c)
        if abs(c - b) < mpmath.mpf(10) ** -25 * max(1, abs(c)):
            conv = True
            break
    res.interpretation(shown + rf",\quad {tex(x)}_0 = {tex(x0)},\ {tex(x)}_1 = {tex(x1)}", f"{txt(f)} = 0, x0 = {txt(x0)}, x1 = {txt(x1)}")
    if conv:
        res.add(T("Racine approchée"), item(latex=rf"{tex(x)} \approx {mpmath.nstr(xs[-1], 15)}", text=f"{x} ≈ {mpmath.nstr(xs[-1], 15)}",
                                            caption=T("après %(k)s itérations", k=len(xs) - 2)), primary=True)
    else:
        res.add(T("Racine approchée"), note(T("La méthode ne converge pas depuis ces valeurs de départ.")), primary=True)
    res.add(T("Formule d'itération"), item(latex=r"x_{k+1} = x_k - f(x_k)\,\frac{x_k - x_{k-1}}{f(x_k) - f(x_{k-1})}",
                                           text="x_(k+1) = x_k − f(x_k) (x_k − x_(k−1)) / (f(x_k) − f(x_(k−1)))"))
    show = xs[:12]

    def table(d):
        return (r"\begin{array}{r|l|l}k & x_k & f(x_k) \\ \hline " + r" \\ ".join(rf"{k} & {mpmath.nstr(v, d)} & {mpmath.nstr(F(v), 4)}" for k, v in enumerate(show))
                + r"\end{array}")

    tab = item(latex=table(15), text=pick(" ; ", "; ").join(f"x{k} = {mpmath.nstr(v, 15)}" for k, v in enumerate(show)))
    tab["narrow"] = table(10)
    res.add(T("Itérations"), tab)
    res.add(T("Remarque"), note(T("La sécante remplace f′ par le taux d'accroissement entre les deux derniers points : convergence d'ordre (1 + √5)/2 ≈ 1,618, sans calcul de dérivée.")))
    return True


def _fixed_point(res, body):
    m = re.search(r"\s*,?\s*(?:depuis|en\s+partant\s+de|[aà]\s+partir\s+de|starting\s+(?:at|from)|from|avec|with)\s+(?:x_?0\s*=\s*)?(-?[\d./]+)\s*$|"
                  r"\s*,?\s*x_?0\s*=\s*(-?[\d./]+)\s*$", body, re.I)
    x0 = sp.nsimplify((m.group(1) or m.group(2))) if m else S.One
    core = body[:m.start()] if m else body
    rel = split_relation(core)
    if rel and rel[1] in ("=", "==") and re.fullmatch(r"\s*[a-z]\s*", rel[0]):
        g, xs_ = parse_math(rel[2]), Symbol(rel[0].strip())
    elif rel and rel[1] in ("=", "==") and re.fullmatch(r"\s*g\s*\(\s*([a-z])\s*\)\s*", rel[0]):
        xs_ = Symbol(re.fullmatch(r"\s*g\s*\(\s*([a-z])\s*\)\s*", rel[0]).group(1))
        g = parse_math(rel[2])
    else:
        g = parse_math(_function_text(core))
        fs = g.free_symbols
        if len(fs) != 1:
            raise ParseError(T("Donnez l'équation sous la forme x = g(x), par ex. « méthode du point fixe pour x = cos x depuis 1 »."))
        xs_ = next(iter(fs))
    x = xs_
    G = sp.lambdify(x, g, "math")
    vals, conv = [float(x0)], False
    for _ in range(200):
        try:
            nv = float(G(vals[-1]))
        except (ValueError, OverflowError, ZeroDivisionError):
            break
        vals.append(nv)
        if not math.isfinite(nv) or abs(nv) > 1e100:
            break
        if abs(nv - vals[-2]) < 1e-14 * max(1.0, abs(nv)):
            conv = True
            break
    res.interpretation(rf"{tex(x)} = {tex(g)},\quad {tex(x)}_0 = {tex(x0)}", f"{x} = {txt(g)}, {x}0 = {txt(x0)}")
    if conv:
        res.add(T("Point fixe"), item(latex=rf"{tex(x)}^* \approx {vals[-1]:.15g}", text=f"{x}* ≈ {vals[-1]:.15g}",
                                      caption=T("après %(k)s itérations", k=len(vals) - 1)), primary=True)
    else:
        res.add(T("Point fixe"), note(T("Les itérations ne convergent pas depuis ce point de départ.")), primary=True)
    res.add(T("Schéma"), item(latex=rf"{tex(x)}_{{k+1}} = g({tex(x)}_k),\quad g({tex(x)}) = {tex(g)}", text=f"x_(k+1) = g(x_k), g(x) = {txt(g)}"))
    show = list(enumerate(vals))
    show = show if len(show) <= 12 else show[:10] + show[-2:]
    res.add(T("Itérations"), item(latex=r"\begin{array}{r|l}k & " + tex(x) + r"_k \\ \hline " + r" \\ ".join(f"{k} & {v:.12g}" for k, v in show) + r"\end{array}",
                                  text=pick(" ; ", "; ").join(f"x{k} = {v:.12g}" for k, v in show)))
    if conv:
        try:
            d = abs(float(sp.diff(g, x).subs(x, vals[-1])))
            res.add(T("Convergence"), note(T("|g′(x*)| ≈ %(d)s < 1 : point fixe attractif, convergence linéaire de rapport ≈ %(d)s.", d=f"{d:.4g}") if d < 1 else
                                           T("|g′(x*)| ≈ %(d)s ≥ 1 : convergence non garantie.", d=f"{d:.4g}")))
        except Exception:
            pass
    return True


def _runge_kutta(res, body, order):
    body = re.sub(r"\bdy\s*/\s*d([a-z])\b", "y'", body)
    mh = re.search(r"\bh\s*=\s*([0-9.]+(?:/\d+)?)", body)
    mend = re.search(r"(?:jusqu'?\s*[aà]|to|until|up\s+to)\s+(?:[a-z]\s*=\s*)?(-?[0-9.]+(?:/\d+)?)", body, re.I)
    msteps = re.search(r"(?:(?:with|avec|in|en)\s+)?(\d+)\s+(?:steps|pas|it[eé]rations?|iterations?)\b|\bn\s*=\s*(\d+)", body, re.I)
    parts = [p.strip() for p in split_top(re.split(r"\s*,?\s*\bh\s*=", body)[0], (",", ";")) if p.strip()]
    mi = next((re.match(r"^y\s*\(\s*(.+?)\s*\)\s*=\s*(.+)$", p) for p in parts if re.match(r"^y\s*\(", p)), None)
    eqp = next((p for p in parts if "'" in p and "=" in p), None)
    if not mh or not mi or not eqp or not (mend or msteps):
        raise ParseError(T("Précisez l'équation, la condition initiale, le pas et la fin, par ex. « RK4 pour y' = y, y(0) = 1, h = 0.1 jusqu'à 0.5 »."))
    xv = Symbol("t") if re.search(r"\bt\b", eqp.split("=", 1)[1]) and not re.search(r"\bx\b", eqp.split("=", 1)[1]) else Symbol("x")
    y = Symbol("y")
    F = parse_math(eqp.split("=", 1)[1])
    h = sp.nsimplify(mh.group(1))
    x0, y0 = sp.nsimplify(parse_math(mi.group(1))), sp.nsimplify(parse_math(mi.group(2)))
    nsteps = int(msteps.group(1) or msteps.group(2)) if msteps else int(round(float((sp.nsimplify(mend.group(1)) - x0) / h)))
    if h <= 0 or not 1 <= nsteps <= 1000:
        raise ParseError(T("Pas invalide (au plus 1000 pas)."))
    fn = sp.lambdify((xv, y), F, "math")
    hf = float(h)
    xs, ys, ks = [float(x0)], [float(y0)], []
    for k in range(nsteps):
        xn, yn = xs[-1], ys[-1]
        if order == 4:
            k1 = fn(xn, yn)
            k2 = fn(xn + hf / 2, yn + hf / 2 * k1)
            k3 = fn(xn + hf / 2, yn + hf / 2 * k2)
            k4 = fn(xn + hf, yn + hf * k3)
            ys.append(yn + hf / 6 * (k1 + 2 * k2 + 2 * k3 + k4))
            ks.append((k1, k2, k3, k4))
        else:
            k1 = fn(xn, yn)
            k2 = fn(xn + hf / 2, yn + hf / 2 * k1)
            ys.append(yn + hf * k2)
            ks.append((k1, k2))
        xs.append(float(x0) + (k + 1) * hf)
    X = tex(xv)
    hs = mh.group(1)
    res.interpretation(rf"y' = {tex(F)},\quad y({tex(x0)}) = {tex(y0)},\quad h = {hs}", f"y' = {txt(F)}, y({txt(x0)}) = {txt(y0)}, h = {hs}")
    res.add(T("Valeur approchée"), item(latex=rf"y({_g(xs[-1], 10)}) \approx {_g(ys[-1], 12)}", text=f"y({_g(xs[-1], 10)}) ≈ {_g(ys[-1], 12)}",
                                        caption=T("Runge-Kutta d'ordre %(o)s, %(n)s pas", o=order, n=nsteps)), primary=True)
    if order == 4:
        scheme = [item(latex=rf"k_1 = f({X}_n, y_n),\quad k_2 = f\!\left({X}_n + \tfrac{{h}}{{2}},\ y_n + \tfrac{{h}}{{2}} k_1\right)", text="k1 = f(x_n, y_n), k2 = f(x_n + h/2, y_n + h/2 k1)"),
                  item(latex=rf"k_3 = f\!\left({X}_n + \tfrac{{h}}{{2}},\ y_n + \tfrac{{h}}{{2}} k_2\right),\quad k_4 = f({X}_n + h,\ y_n + h k_3)", text="k3 = f(x_n + h/2, y_n + h/2 k2), k4 = f(x_n + h, y_n + h k3)"),
                  item(latex=r"y_{n+1} = y_n + \frac{h}{6}\,(k_1 + 2k_2 + 2k_3 + k_4)", text="y_(n+1) = y_n + h/6 (k1 + 2 k2 + 2 k3 + k4)")]
    else:
        scheme = [item(latex=rf"k_1 = f({X}_n, y_n),\quad k_2 = f\!\left({X}_n + \tfrac{{h}}{{2}},\ y_n + \tfrac{{h}}{{2}} k_1\right),\quad y_{{n+1}} = y_n + h k_2",
                       text="k1 = f(x_n, y_n), k2 = f(x_n + h/2, y_n + h/2 k1), y_(n+1) = y_n + h k2", caption=T("méthode du point milieu"))]
    res.add(T("Schéma"), scheme)
    show = list(range(len(ks)))
    show = show if len(show) <= 10 else show[:7] + show[-2:]

    def table(d, with_x=True):
        kcols = " & ".join(f"k_{i + 1}" for i in range(order))
        xcol = rf"{X}_n & " if with_x else ""
        head = rf"n & {xcol}y_n & {kcols} \\ \hline "
        body_ = r" \\ ".join(f"{n} & " + (f"{_g(xs[n], 6)} & " if with_x else "") + f"{_g(ys[n], d)} & " + " & ".join(_g(kk, d) for kk in ks[n]) for n in show)
        last = rf" \\ {len(ks)} & " + (f"{_g(xs[-1], 6)} & " if with_x else "") + f"{_g(ys[-1], d)} & " + " & ".join("" for _ in range(order))
        return r"\begin{array}{r|" + ("l|" if with_x else "") + "l|" + "l" * order + "}" + head + body_ + last + r"\end{array}"

    tab = item(latex=table(8), text=pick(" ; ", "; ").join(f"y{n} ≈ {_g(ys[n], 10)}" for n in range(len(ys)) if n < 12))
    tab["narrow"] = table(4, with_x=False)      # narrow screens: x_n = x_0 + n h is implied
    res.add(T("Itérations"), tab)
    holder = {}

    def exact():
        yy = sp.Function("y")
        sol = sp.dsolve(sp.Eq(yy(xv).diff(xv), F.subs(y, yy(xv))), yy(xv), ics={yy(x0): y0})
        ex = sol.rhs
        v = float(ex.subs(xv, sp.nsimplify(xs[-1])))
        holder["v"] = v
        return [item(latex=rf"y = {tex(ex)}", text=f"y = {txt(ex)}"),
                item(latex=rf"y({_g(xs[-1], 10)}) \approx {_g(v, 12)},\quad |\text{{{T('erreur')}}}| \approx {_g(abs(v - ys[-1]), 3)}",
                     text=f"y({_g(xs[-1], 10)}) ≈ {_g(v, 12)}, |{T('erreur')}| ≈ {_g(abs(v - ys[-1]), 3)}")]

    res.pod(T("Solution exacte"), exact, budget=5)
    res.add(T("Remarque"), note(T("Erreur globale en O(h⁴) pour RK4 (en O(h²) pour la méthode d'ordre 2), contre O(h) pour Euler.") if order == 4 else
                                T("Erreur globale en O(h²), contre O(h) pour Euler.")))
    return True


def handle_numerical_methods(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # secant method
    m = (re.match(r"^(?:la\s+)?m[eé]thode\s+de\s+la\s+s[eé]cante\s+(?:pour|sur|appliqu[eé]e\s+[aà]|de)?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?secant\s+method\s+(?:for|on|to|of|applied\s+to)?\s*(.+)$", t, re.I))
    if m:
        return _secant(res, m.group(1))
    # fixed-point iteration
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode\s+(?:du|de)\s+point\s+fixe|it[eé]rations?\s+(?:de|du)\s+point\s+fixe)\s+(?:pour|sur|de|appliqu[eé]e\s+[aà])?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?fixed[- ]point\s+(?:iteration|method)\s+(?:for|on|of|to)?\s*(.+)$", t, re.I))
    if m:
        return _fixed_point(res, m.group(1))
    # Runge-Kutta
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode\s+(?:de\s+)?)?(?:runge[- ]kutta|rk\s*([24]))(?:\s+(?:d'ordre|d'\s*ordre|of\s+order|order)\s+([24])|\s+([24])\b|\s+classique|\s+classical)?"
                  r"(?:\s+(?:method|m[eé]thode))?\s+(?:pour|for|on|to|de|of|sur)?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:classical\s+)?(?:(fourth|second)[- ]order\s+)?(?:runge[- ]kutta|rk)(?:\s+method)?\s+(?:for|on|to|of)?\s*(.+)$", t, re.I))
    if m and "'" in m.group(m.lastindex):
        g = [v for v in m.groups()[:-1] if v]
        order = 2 if any(v in ("2", "second") for v in g) else 4
        return _runge_kutta(res, m.group(m.lastindex), order)
    # Gaussian elimination
    m = (re.match(r"^(?:l'\s*)?(?:[eé]limination|m[eé]thode|pivot)\s+(?:de\s+gauss(?![- ]?seidel)(?:[- ]jordan)?|du\s+pivot(?:\s+de\s+gauss)?)\s*(?:pour|sur|de|du|appliqu[eé]e\s+au)?\s*(?:syst[eè]me\s+)?:?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:gaussian\s+elimination|gauss(?:[- ]jordan)?\s+elimination|row\s+reduction)\s+(?:for|on|of|to)?\s*(?:the\s+)?(?:system\s+)?:?\s*(.+)$", t, re.I))
    if m:
        sysm = _linear_system(m.group(1))
        if not sysm:
            raise ParseError(T("Donnez un système linéaire, par ex. « élimination de Gauss pour x + y = 3, x - y = 1 »."))
        return _gauss_pod(res, *sysm)
    # Jacobi / Gauss-Seidel
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode|it[eé]rations?)\s+de\s+(jacobi|gauss[- ]seidel)\s+(?:pour|sur|appliqu[eé]e\s+au)?\s*(?:syst[eè]me\s+)?:?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(jacobi|gauss[- ]seidel)(?:\s+(?:iterations?|method))?\s+(?:for|on|of|to)?\s*(?:the\s+)?(?:system\s+)?:?\s*(.+)$", t, re.I))
    if m and "=" in m.group(2):
        seidel = "seidel" in m.group(1).lower()
        sysm = _linear_system(re.sub(_START_RE, "", m.group(2), flags=re.I))
        if not sysm:
            raise ParseError(T("Donnez un système linéaire carré, par ex. « méthode de Jacobi pour 4x + y = 9, x + 3y = 7 »."))
        A, b, V = sysm
        if A.rows != A.cols:
            raise ParseError(T("Le système doit avoir autant d'équations que d'inconnues."))
        _, x0 = _start_vector(m.group(2), len(V))
        return _iterative(res, A, b, V, x0 or [0] * len(V), seidel)
    # power method
    m = (re.match(r"^(?:la\s+)?m[eé]thode\s+(?:de\s+la\s+puissance|des\s+puissances)(?:\s+it[eé]r[eé]es?)?\s+(?:pour|sur|de|appliqu[eé]e\s+[aà])?\s*(?:la\s+matrice\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?power\s+(?:method|iteration)\s+(?:for|on|of|to)?\s*(?:the\s+matrix\s+)?(.+)$", t, re.I))
    if m:
        body = m.group(1)
        mv = re.search(r"\s*,?\s*(?:depuis|en\s+partant\s+de|starting\s+(?:at|from)|from|avec|with)\s+(?:x_?0\s*=\s*)?(\([^()]*\))\s*$", body, re.I)
        A = parse_math(body[:mv.start()] if mv else body)
        if not isinstance(A, sp.MatrixBase) or A.rows != A.cols or A.rows < 2:
            raise ParseError(T("Une matrice carrée est attendue, par ex. « méthode de la puissance pour [[2, 1], [1, 3]] »."))
        x0 = [sp.nsimplify(v) for v in mv.group(1).strip("() ").split(",")] if mv else None
        if x0 and len(x0) != A.rows:
            raise ParseError(T("Le vecteur de départ doit avoir %(n)s composantes.", n=A.rows))
        return _power_method(res, A.applyfunc(sp.nsimplify), x0)
    # Newton's divided differences
    m = (re.match(r"^(?:les\s+)?(?:diff[eé]rences\s+divis[eé]es(?:\s+de\s+newton)?|(?:polyn[oô]me|forme)\s+(?:d'interpolation\s+)?de\s+newton)\s+(?:pour|de|des|par|passant\s+par|sur)?\s*(?:les\s+points\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:newton(?:'s)?\s+)?(?:divided[- ]differences?|interpolating\s+polynomial|form|interpolation)(?:\s+(?:table|polynomial|interpolation))?\s+(?:for|of|through)?\s*(?:the\s+points\s+)?(\(.+)$", t, re.I))
    if m and (re.match(r"^(?:the\s+)?newton|^(?:les\s+)?diff|^(?:the\s+)?divided|^(?:polyn|forme)", t, re.I)):
        pts = _num_pairs(m.group(1))
        if len(pts) < 2 or len({p[0] for p in pts}) != len(pts) or len(pts) > 8:
            raise ParseError(T("Donnez de 2 à 8 points d'abscisses distinctes, par ex. « (0, 1), (1, 3), (2, 2) »."))
        return _divided_differences(res, pts)
    # natural cubic spline
    m = (re.match(r"^(?:la\s+)?spline\s+cubique(?:\s+naturelle)?\s+(?:passant\s+)?(?:par|pour|de|des|sur)?\s*(?:les\s+points\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+|a\s+)?(?:natural\s+)?cubic\s+spline\s+(?:interpolation\s+)?(?:through|for|of|passing\s+through)?\s*(?:the\s+points\s+)?(.+)$", t, re.I))
    if m:
        pts = _num_pairs(m.group(1))
        if len(pts) < 3 or len({p[0] for p in pts}) != len(pts) or len(pts) > 8:
            raise ParseError(T("Donnez de 3 à 8 points d'abscisses distinctes, par ex. « (0, 0), (1, 1), (2, 0) »."))
        return _natural_spline(res, pts)
    # IEEE 754
    if re.search(r"ieee[- ]?754|virgule\s+flottante|floating[- ]point\s+representation|float32|float64", low) and not re.search(r"epsilon", low):
        double = bool(re.search(r"double|64|float64|binary64", low)) and not re.search(r"simple|single|32\s*bits|float32|binary32", low)
        rest = re.sub(r"ieee[- ]?754|\b(?:en|in|of|de|la|le|du|des|the|a|an)\b|repr[eé]sentation|representation|codage|encoding|[eé]criture|"
                      r"virgule\s+flottante|floating[- ]point|simple|single|double|pr[eé]cision|precision|\(?\s*(?:32|64)\s*bits?\s*\)?|"
                      r"float(?:32|64)|binary(?:32|64)|norme|standard|format|nombre|number", " ", t, flags=re.I)
        rest = rest.strip(" ,:")
        if not re.fullmatch(r"[-+]?[\w./()+*^ -]+", rest or "§") or not rest:
            raise ParseError(T("Donnez un nombre, par ex. « représentation IEEE 754 simple précision de 0.1 »."))
        return _ieee754(res, rest, double)
    if re.search(r"epsilon\s+(?:de\s+la\s+)?machine|machine\s+epsilon|pr[eé]cision\s+machine|machine\s+precision|unit\s+roundoff", low):
        double = not re.search(r"simple|single|32|float32", low)
        return _machine_epsilon(res, double)
    # quadrature error bound / number of subdivisions
    rule = _rule_of(low)
    if rule and re.search(r"\berreur|\berror|nombre\s+de\s+(?:subdivisions|sous-intervalles|intervalles|pas)|number\s+of\s+(?:subintervals|intervals|steps)|"
                          r"how\s+many\s+(?:subintervals|intervals)|combien\s+de\s+(?:subdivisions|sous-intervalles)", low):
        body = t
        meps = re.search(r"(?:erreur|error|pr[eé]cision|accuracy|tol[eé]rance|tolerance)\s+(?:inf[eé]rieure\s+[aà]\s+|(?:of\s+)?(?:at\s+most|less\s+than|below)\s+|de\s+|of\s+|<\s*|≤\s*|<=\s*)?"
                         r"(\d+(?:\.\d+)?(?:e-?\d+)?|10\^\(?-?\d+\)?)", low)
        mn = re.search(r"\bn\s*=\s*(\d+)|(?:avec|with)\s+(\d+)\s+(?:subdivisions|sous-intervalles|intervalles|subintervals|intervals)", low)
        mr = (re.search(r"\s+(?:sur|on|over|in|dans)\s+\[\s*([^\],;]+?)\s*[,;]\s*([^\]]+?)\s*\]", body, re.I)
              or re.search(r"\s+(?:de|from|entre|between)\s+(-?[\w./]+)\s+(?:[aà]|to|et|and)\s+(-?[\w./]+)", body, re.I))
        if mr and (mn or meps):
            prefix = body[:mr.start()]
            fpart = re.split(r"(?:^|(?<=\s))(?:pour|for|of|de|du|rule|method|simpson(?:'s)?|trap[eè]zes|trapezoidal|trapezoid|milieu|midpoint|"
                             r"rectangles?|subdivisions|sous-intervalles|subintervals|intervals)(?=\s|$)", prefix, flags=re.I)[-1]
            f, x, _ = _one_var(fpart)
            a, b = _bounds(mr.group(1), mr.group(2))
            if mn and not meps:
                return _error_bound(res, rule, f, x, a, b, n=int(mn.group(1) or mn.group(2)))
            ev = meps.group(1)
            ev = float(sp.N(parse_math(ev))) if "^" in ev else float(ev)
            if not 0 < ev < 1e6:
                raise ParseError(T("Précision invalide."))
            return _error_bound(res, rule, f, x, a, b, eps=ev)
    # Gauss-Legendre quadrature
    m = (re.match(r"^(?:la\s+)?(?:quadrature|formule|m[eé]thode)\s+de\s+gauss(?:[- ]legendre)?\s+[aà]\s+(\d+)\s+points?\s+(?:pour|de|sur)?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(\d+)[- ]point\s+gauss(?:ian)?(?:[- ]legendre)?\s+(?:quadrature|rule)\s+(?:of|for|on)?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?gauss(?:ian)?(?:[- ]legendre)?\s+quadrature\s+(?:with\s+)?(\d+)\s+(?:points|nodes)\s+(?:of|for|on)?\s*(.+)$", t, re.I))
    if m:
        npts = int(m.group(1))
        if not 1 <= npts <= 10:
            raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=10))
        rest = re.sub(r"^(?:l['’]\s*)?(?:int[eé]grale|integral|∫)\s*(?:de\s+|of\s+)?", "", m.group(2).strip(), flags=re.I)
        body, _, lo, hi = extract_range(rest)
        if lo is None:
            lo, hi = "-1", "1"
            body = rest
        f, x, _ = _one_var(re.sub(r"\s*d([a-z])\s*$", "", body))
        a, b = _bounds(lo, hi)
        return _gauss_legendre(res, npts, f, x, a, b)
    # Richardson extrapolation / finite differences
    rich = re.search(r"richardson", low)
    fd = re.search(r"diff[eé]rences?\s+(?:finies?\s+)?(centr[eé]es?|avant|arri[eè]re|progressives?|r[eé]gressives?|finies?)|"
                   r"(central|forward|backward|finite)\s+differences?|d[eé]riv[eé]e\s+(?:seconde\s+)?num[eé]rique|numerical\s+(?:second\s+)?derivative|"
                   r"^(?:la\s+|the\s+)?(?:d[eé]riv[eé]e|(?:second\s+)?derivative)\b.*\b(?:avec|with)\s+h\s*=", low)
    if rich or fd:
        mfun = (re.search(r"d[eé]riv[eé]e\s+(?:seconde\s+)?(?:num[eé]rique\s+)?(?:de\s+|d')(.+?)\s+en\s+(?:x\s*=\s*)?(-?[\w./]+)", t, re.I)
                or re.search(r"derivative\s+of\s+(.+?)\s+at\s+(?:x\s*=\s*)?(-?[\w./]+)", t, re.I)
                or re.search(r"(?:de|of|pour|for)\s+(.+?)\s+(?:en|at)\s+(?:x\s*=\s*)?(-?[\w./]+)", t, re.I))
        mh = re.search(r"\bh\s*=\s*([\d.]+(?:e-?\d+)?)", low)
        if mfun and mh:
            f, x, _ = _one_var(mfun.group(1))
            x0 = sp.nsimplify(parse_math(mfun.group(2)))
            h = sp.nsimplify(mh.group(1))
            if rich:
                return _richardson(res, f, x, x0, h)
            kind = "central"
            if re.search(r"avant|progressive|forward", low):
                kind = "forward"
            elif re.search(r"arri[eè]re|r[eé]gressive|backward", low):
                kind = "backward"
            return _finite_differences(res, f, x, x0, h, kind, bool(re.search(r"seconde|second", low)))
    return False
