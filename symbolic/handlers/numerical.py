"""Numerical methods: numerical requests, ODEs solved numerically, Newton's method, quadrature, linear programming."""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import Derivative, Integral, S, Symbol

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import _bounds, eq_item, extract_range, _function_text, item, note, _one_var, parse_display, tex, txt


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
                   r"starting\s+(?:at|from)\s+(?:x\s*=\s*)?|depuis\s+(?:x\s*=\s*)?|avec\s+x_?0\s*=|with\s+x_?0\s*=|"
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
                       r"(?:n\s*=\s*\d+|\d+\s+(?:sous-intervalles|intervalles|subintervals|intervals|pas|steps|trap[eè]zes|"
                       r"rectangles|points)))?\s*$", q, re.I)
        if mm:
            method, rest, ntext = key, q[:mm.start()], mm.group("n")
            break
        mm = re.match(rf"^(?:la\s+|the\s+)?(?:{pat})\s+(?:pour|for|on|de|of|appliqu[eé]e?\s+[aà])?\s*(?P<r>.+)$", q, re.I)
        if mm:
            method, rest, ntext = key, mm.group("r"), None
            mn = re.search(r"\s*,?\s*(?:avec\s+|with\s+)?n\s*=\s*(\d+)\s*$", rest, re.I)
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
