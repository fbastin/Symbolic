"""Several variables: partial derivatives, gradient, critical points, multiple integrals, limits in two variables,
Taylor series, line integrals.
"""

from __future__ import annotations

import re

import sympy as sp
from sympy import Integral, S, Symbol

from .. import plotting
from .. import steps as st
from ..i18n import T
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import (colon, eq_item, extract_range, _implicit_window, _INTEG, item, LEAD, _lead_cmd, note, OF, paren_tex,
                     parse_display, _point, _SERIES, tex, time_limit, Timeout, txt, _VAR_ORDER)
from .generic import _periodic_items, _periodic_pieces


# ================================================================== several variables

def _variables(*exprs):
    free = set()
    for e in exprs:
        free |= getattr(e, "free_symbols", set())
    return sorted(free, key=lambda s: (_VAR_ORDER.index(s.name) if s.name in _VAR_ORDER else 99, s.name))


def _tuple_tex(values):
    return r"\left(" + ",\\, ".join(tex(v) for v in values) + r"\right)"


def _tuple_txt(values):
    return "(" + ", ".join(txt(v) for v in values) + ")"


def _field(text):
    """'(x y, -x, z^2)' -> list of expressions (a vector field)."""
    t = text.strip()
    if t[:1] + t[-1:] not in ("()", "[]") or len(split_top(t[1:-1], (",", ";"))) < 2:
        return None
    return [parse_math(p) for p in split_top(t[1:-1], (",", ";"))]


_AT_POINT = r"\s+(?:at|en|au\s+point)\s+(\([^()]*\))\s*$"

_MULTI_CMDS = [
    ("gradient", r"gradient|grad|∇"),
    ("hessian", r"(?:matrice\s+)?hessienne|hessian(?:\s+matrix)?"),
    ("jacobian", r"(?:matrice\s+)?jacobienne|jacobien|jacobian(?:\s+matrix)?"),
    ("divergence", r"divergence|div"),
    ("curl", r"rotationnel|curl|rot"),
    ("laplacian", r"laplacien|laplacian|Δ"),
    ("critical", r"points?\s+critiques?|critical\s+points?|extr[eé]ma|extr[eé]mums?|extremum|local\s+extrema|"
                 r"points?\s+stationnaires?|stationary\s+points?|points?\s+(?:selles?|cols?)|saddle\s+points?"),
]


def handle_multivariable(q, res):
    for kind, pat in _MULTI_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        rest = m.group(1).strip()
        at = re.search(_AT_POINT, rest, re.I)
        if at:
            rest = rest[:at.start()].strip()
        rest = re.sub(r"^(?:f\s*\([^()]*\)\s*=\s*|f\s*=\s*)", "", rest)
        if kind in ("jacobian", "divergence", "curl"):
            F = _field(rest)
            if F is None:
                raise ParseError(T("Un champ de vecteurs est attendu, par ex. « divergence de (x y, y z, z x) »."))
            return _field_pods(kind, F, rest, at.group(1) if at else None, res)
        f = parse_math(rest)
        if not isinstance(f, sp.Expr):
            raise ParseError(T("Une fonction de plusieurs variables est attendue."))
        V = _variables(f)
        if not V:
            raise ParseError(T("Une fonction de plusieurs variables est attendue."))
        res.interpretation(tex(parse_display(rest)), rest)
        point = _point(at.group(1), len(V)) if at else None
        if at and point is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=len(V)))
        if kind == "gradient":
            g = [sp.simplify(sp.diff(f, v)) for v in V]
            gpod = res.add(T("Gradient"), item(latex=rf"\nabla f = {_tuple_tex(g)}", text=f"∇f = {_tuple_txt(g)}"),
                           primary=not point)
            res.attach_steps(gpod, lambda: st.gradient_steps(f, V))
            if point:
                gp = [sp.simplify(c.subs(dict(zip(V, point)))) for c in g]
                res.add(T("Au point %(p)s", p=_tuple_txt(point)),
                        [item(latex=rf"\nabla f{_tuple_tex(point)} = {_tuple_tex(gp)}", text=f"∇f = {_tuple_txt(gp)}"),
                         eq_item(r"\left\| \nabla f \right\|", sp.sqrt(sum(c ** 2 for c in gp)), label="‖∇f‖")],
                        primary=True)
        elif kind == "hessian":
            H = sp.hessian(f, V).applyfunc(sp.simplify)
            res.add(T("Matrice hessienne"), item(latex=f"H = {tex(H)}", text=txt(H)), primary=not point)
            res.pod(T("Déterminant"), lambda: item(sp.factor(H.det())))
            if point:
                Hp = H.subs(dict(zip(V, point)))
                res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(latex=f"H = {tex(Hp)}", text=txt(Hp)),
                        primary=True)
        elif kind == "laplacian":
            L = sp.simplify(sum(sp.diff(f, v, 2) for v in V))
            res.add(T("Laplacien"), item(latex=rf"\Delta f = {tex(L)}", text=f"Δf = {txt(L)}"), primary=True)
            if L == 0:
                res.add(T("Propriété"), note(T("f est harmonique.")))
        else:
            res.pod(T("Points critiques"), lambda: _critical_items(f, V), budget=10, primary=True)
            if len(V) == 1:
                res.pod(T("Dérivée"), lambda: item(latex=rf"f'({tex(V[0])}) = {tex(sp.diff(f, V[0]))}",
                                                   text=f"f'({V[0]}) = {txt(sp.diff(f, V[0]))}"))
                res.pod(T("Tracé"), lambda: plotting.line_plot(V[0], [(tex(f), f)]), budget=4)
            else:
                res.pod(T("Gradient"), lambda: item(latex=rf"\nabla f = {_tuple_tex([sp.diff(f, v) for v in V])}",
                                                    text=f"∇f = {_tuple_txt([sp.diff(f, v) for v in V])}"))
        if len(V) == 2:
            res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(V[0], V[1], f, "density", (-4, 4), (-4, 4)),
                    budget=6)
        return True
    m = re.match(r"^(?:" + LEAD + r"(?:d[eé]riv[eé]e|d[eé]rivation)\s+implicite|implicit\s+(?:derivative|differentiation)|"
                 r"d[eé]river\s+implicitement|differentiate\s+implicitly)(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I) or \
        re.match(r"^dy\s*/\s*dx\s+(?:si|pour|for|if|where|when|sachant\s+que|given(?:\s+that)?)\s+(.+)$", q, re.I)
    if m:
        return _implicit_pods(m.group(1), res)
    m = re.match(r"^" + LEAD + r"(?:d[eé]riv[eé]e\s+partielle(?:\s+seconde|\s+crois[eé]e)?|partial\s+derivative|"
                 r"mixed\s+partial(?:\s+derivative)?)" + OF + r"(.+?)\s+(?:par\s+rapport\s+[aà]|with\s+respect\s+to|wrt)\s+"
                 r"([a-z])\s*(?:,|puis|then|et|and)\s*(?:[aà]\s+)?([a-z])$", q, re.I)
    if m:
        f = parse_math(m.group(1))
        a, b = Symbol(m.group(2)), Symbol(m.group(3))
        d = sp.simplify(sp.diff(f, a, b))
        op = rf"\frac{{\partial^2}}{{\partial {tex(b)}\, \partial {tex(a)}}}" if a != b else \
            rf"\frac{{\partial^2}}{{\partial {tex(a)}^2}}"
        res.interpretation(rf"{op}\left({tex(parse_display(m.group(1)))}\right)", m.group(1))
        res.add(T("Dérivée"), item(latex=rf"{op}\left({tex(f)}\right) = {tex(d)}", text=txt(d)), primary=True)
        if a != b and sp.simplify(sp.diff(f, b, a) - d) == 0:
            res.add(T("Propriété"), note(T("Les dérivées croisées sont égales (théorème de Schwarz).")))
        return True
    return False


def _field_pods(kind, F, text, at, res):
    V = _variables(*F)
    if kind == "jacobian":
        V = V[:len(F)] if len(V) >= len(F) else V
        J = sp.Matrix(F).jacobian(V).applyfunc(sp.simplify)
        res.interpretation(_tuple_tex(F), text)
        res.add(T("Matrice jacobienne"), item(latex=f"J = {tex(J)}", text=txt(J)), primary=True)
        if J.is_square:
            res.add(T("Déterminant jacobien"), item(sp.factor(sp.simplify(J.det()))))
        return True
    names = [Symbol(n) for n in "xyz"[:len(F)]]
    if len(F) not in (2, 3) or not set(V) <= set(names):
        raise ParseError(T("Un champ de vecteurs en x, y (et z) est attendu."))
    res.interpretation(rf"\vec F = {_tuple_tex(F)}", text)
    point = _point(at, len(F)) if at else None
    if kind == "divergence":
        d = sp.simplify(sum(sp.diff(c, v) for c, v in zip(F, names)))
        res.add(T("Divergence"), item(latex=rf"\nabla \cdot \vec F = {tex(d)}", text=f"div F = {txt(d)}"), primary=True)
        if point:
            res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(d.subs(dict(zip(names, point)))))
        return True
    if len(F) == 2:
        P, Q = F
        x, y = names
        c = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
        res.add(T("Rotationnel"), item(latex=rf"\frac{{\partial Q}}{{\partial x}} - \frac{{\partial P}}{{\partial y}} = {tex(c)}",
                                       text=txt(c)), primary=True)
        return True
    P, Q, R = F
    x, y, z = names
    c = [sp.simplify(sp.diff(R, y) - sp.diff(Q, z)), sp.simplify(sp.diff(P, z) - sp.diff(R, x)),
         sp.simplify(sp.diff(Q, x) - sp.diff(P, y))]
    res.add(T("Rotationnel"), item(latex=rf"\nabla \times \vec F = {_tuple_tex(c)}", text=f"rot F = {_tuple_txt(c)}"),
            primary=True)
    if all(v == 0 for v in c):
        res.add(T("Propriété"), note(T("Le champ est irrotationnel.")))
    if point:
        res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(latex=_tuple_tex([v.subs(dict(zip(names, point))) for v in c]),
                                                              text=_tuple_txt([v.subs(dict(zip(names, point))) for v in c])))
    return True


def _critical_items(f, V):
    grad = [sp.diff(f, v) for v in V]
    periodic = f.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc)
    if len(V) == 1:
        sol = sp.solveset(grad[0], V[0], S.Reals)
        if not isinstance(sol, sp.FiniteSet):
            return _periodic_items(sol, V[0]) if _periodic_pieces(sol) else None
        sols, periodic = [{V[0]: v} for v in sol], False
    else:
        sols = sp.solve(grad, V, dict=True)
    H = sp.hessian(f, V)
    out = []
    import numpy as np
    for s in sols[:20]:
        if len(s) < len(V) or any(val.free_symbols or abs(complex(sp.N(val)).imag) > 1e-12 for val in s.values()):
            continue
        pt = [sp.simplify(s[v]) for v in V]
        Hp = np.array(H.subs(dict(zip(V, pt))).evalf(), dtype=float)
        eig = np.linalg.eigvalsh(Hp)
        if any(abs(e) < 1e-12 for e in eig):
            kind = T("indéterminé (hessienne dégénérée)")
        elif all(e > 0 for e in eig):
            kind = T("minimum local")
        elif all(e < 0 for e in eig):
            kind = T("maximum local")
        else:
            kind = T("point selle")
        val = sp.simplify(f.subs(dict(zip(V, pt))))
        where = (rf"{tex(V[0])} = {tex(pt[0])}", f"{V[0]} = {txt(pt[0])}") if len(V) == 1 else \
            (_tuple_tex(pt), _tuple_txt(pt))
        out.append(item(latex=rf"{where[0]},\quad f = {tex(val)}", text=f"{where[1]}, f = {txt(val)}", caption=kind))
    if not out:
        return note(T("Aucun point critique réel trouvé."))
    if periodic:
        out.append(note(T("Fonction périodique : d'autres points critiques se déduisent de ceux-ci par périodicité.")))
    return out


def _implicit_pods(text, res):
    at = re.search(_AT_POINT, text, re.I)
    if at:
        text = text[:at.start()].strip()
    rel = split_relation(text)
    if not rel or rel[1] not in ("=", "=="):
        raise ParseError(T("Une équation en x et y est attendue, par ex. « dérivée implicite de x^2 + y^2 = 25 »."))
    F = parse_math(rel[0]) - parse_math(rel[2])
    x, y = Symbol("x"), Symbol("y")
    if not {x, y} <= F.free_symbols:
        raise ParseError(T("Une équation en x et y est attendue, par ex. « dérivée implicite de x^2 + y^2 = 25 »."))
    res.interpretation(tex(make_relation(parse_display(rel[0]), "=", parse_display(rel[2]))), text)
    d1 = sp.simplify(sp.idiff(F, y, x))
    pod = res.add(T("Dérivée"), item(latex=rf"\frac{{dy}}{{dx}} = {tex(d1)}", text=f"dy/dx = {txt(d1)}"), primary=True)
    res.attach_steps(pod, lambda: st.implicit_steps(F, x, y))
    res.pod(T("Dérivée seconde"), lambda: (lambda d2: item(latex=rf"\frac{{d^2y}}{{dx^2}} = {tex(d2)}",
                                                            text=f"d2y/dx2 = {txt(d2)}"))(sp.simplify(sp.idiff(F, y, x, 2))),
            budget=5)
    if at:
        pt = _point(at.group(1), 2)
        if pt is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=2))
        if sp.simplify(F.subs({x: pt[0], y: pt[1]})) != 0:
            res.add(T("Au point %(p)s", p=_tuple_txt(pt)), note(T("Ce point n'est pas sur la courbe.")))
        else:
            slope = sp.simplify(d1.subs({x: pt[0], y: pt[1]}))
            out = [eq_item(r"\frac{dy}{dx}", slope, label="dy/dx")]
            if slope.is_finite:
                out.append(item(latex=rf"y = {tex(sp.expand(slope * (x - pt[0]) + pt[1]))}",
                                text=f"y = {txt(sp.expand(slope * (x - pt[0]) + pt[1]))}", caption=T("Tangente")))
            res.add(T("Au point %(p)s", p=_tuple_txt(pt)), out)
    if F.free_symbols == {x, y}:
        res.pod(T("Tracé implicite"), lambda: plotting.grid_plot(x, y, [(tex(make_relation(parse_math(rel[0]), "=",
                                                                                           parse_math(rel[2]))), F)],
                                                                 "implicit", _implicit_window([("", F)], x, y),
                                                                 _implicit_window([("", F)], x, y)), budget=6)
    return True


# ------------------------------------------------------------------ multiple integrals

_RANGE_START = re.compile(r"(?<![A-Za-z_])([a-z])\s*(?=(?:de|from|allant\s+de|entre|between|varie\s+de|goes\s+from)\s|"
                          r"∈|\bin\s*[\[\]]|\bdans\s*[\[\]]|=\s*[^=]+?\.\.)", re.I)


def _one_range(chunk):
    chunk = re.sub(r"(?:,|;|\s+(?:et|and|pour|for|with|avec|over|sur))\s*$", "", chunk.strip(), flags=re.I).strip()
    for pat in (r"^([a-z])\s*(?:de|from|allant\s+de|varie\s+de|goes\s+from)\s+(.+?)\s+(?:à|a|to|jusqu'à)\s+(.+)$",
                r"^([a-z])\s*(?:entre|between)\s+(.+?)\s+(?:et|and)\s+(.+)$",
                r"^([a-z])\s*(?:∈|in|dans)\s*[\[\]]\s*(.+?)\s*[,;]\s*(.+?)\s*[\[\]]$",
                r"^([a-z])\s*=\s*(.+?)\s*\.\.\s*(.+)$"):
        m = re.match(pat, chunk, re.I)
        if m:
            return m.group(1), parse_math(m.group(2)), parse_math(m.group(3))
    return None


def handle_multiple_integral(q, res):
    m = re.match(r"^(?:" + LEAD + r"(?:int[eé]grale\s+(double|triple)|(double|triple)\s+int[eé]grale|"
                 r"(double|triple)\s+integral|integrale\s+(double|triple))|(∬|∭|∫∫∫|∫∫)|(" + _INTEG + r"))"
                 r"(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I | re.S)
    if not m:
        return False
    word = next((g for g in m.groups()[:4] if g), None)
    symbol = m.group(5)
    rest = m.group(7)
    wanted = 3 if (word and word.lower() == "triple") or symbol in ("∭", "∫∫∫") else \
        2 if word or symbol else 0
    starts = [s for s in _RANGE_START.finditer(rest)]
    head = rest[:starts[0].start()] if starts else rest
    chunks = [rest[a.start():b.start() if b else len(rest)] for a, b in zip(starts, starts[1:] + [None])]
    ranges = []
    for c in chunks:
        r = _one_range(c)
        if r is None:
            return False if not wanted else _bad_ranges()
        ranges.append(r)
    head = re.sub(r"(?:,|;|\s+(?:pour|for|with|avec|over|sur|où|where))\s*$", "", head.strip(), flags=re.I).strip()
    diffs = []
    md = re.match(r"^(.*?)((?:\s*(?<![A-Za-z])d[a-z])+)\s*$", head)
    if md and md.group(1).strip():
        head = md.group(1).strip()
        diffs = re.findall(r"d([a-z])", md.group(2))
    names = list(dict.fromkeys(diffs + [r[0] for r in ranges]))
    if len(names) < 2 and not wanted:
        return False
    f = parse_math(head)
    if wanted and len(names) < wanted:
        free = [v.name for v in _variables(f) if v.name not in names]
        names += free[:wanted - len(names)]
    bounds = {name: (a, b) for name, a, b in ranges}
    syms = {n: Symbol(n) for n in names}
    # integration order, innermost first: given by dx dy… when it agrees with the bounds
    order = list(diffs) + [n for n in names if n not in diffs]

    def valid(seq):
        for k, n in enumerate(seq):
            if n in bounds:
                inner = {syms[v] for v in seq[:k + 1]}
                if (bounds[n][0].free_symbols | bounds[n][1].free_symbols) & inner:
                    return False
        return True

    if not valid(order):
        remaining, outer = list(names), []
        while remaining:
            pickable = [n for n in remaining if n not in bounds or not (
                (bounds[n][0].free_symbols | bounds[n][1].free_symbols) & {syms[v] for v in remaining})]
            if not pickable:
                raise ParseError(T("Les bornes dépendent les unes des autres de façon circulaire."))
            outer.append(pickable[0])
            remaining.remove(pickable[0])
        order = outer[::-1]
    limits = [(syms[n], *bounds[n]) if n in bounds else (syms[n],) for n in order]
    J = Integral(parse_display(head), *limits)
    res.interpretation(tex(J), txt(J))
    definite = all(len(lim) == 3 for lim in limits)

    def compute():
        v = sp.integrate(f, *limits)
        if v.has(Integral):
            if not definite:
                return None
            return eq_item(J, Integral(f, *limits).evalf(12))
        v = sp.simplify(v)
        if not definite:
            return item(latex=f"{tex(J)} = {tex(v)} + C", text=f"{txt(v)} + C")
        return eq_item(J, v)

    pod = res.pod(T("Résultat"), compute, budget=14, primary=True)
    if pod is None and definite:
        res.pod(T("Approximation numérique"), lambda: item(latex=rf"{tex(J)} \approx {tex(Integral(f, *limits).evalf(10))}",
                                                         text=f"≈ {Integral(f, *limits).evalf(10)}"), budget=10,
                primary=True)
    if len(limits) > 1 and definite:
        def inner_steps():
            out, g = [], f
            for lim in limits[:-1]:
                g = sp.simplify(sp.integrate(g, lim))
                if g.has(Integral, sp.Piecewise):
                    return None
                out.append(item(latex=rf"\int_{{{tex(lim[1])}}}^{{{tex(lim[2])}}} \ldots \, d{tex(lim[0])} = {tex(g)}",
                                text=f"∫ d{lim[0]} → {txt(g)}"))
            return out
        res.pod(T("Intégrales successives"), inner_steps, budget=8)
    return True


def _bad_ranges():
    raise ParseError(T("Bornes non comprises : écrivez par ex. « intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2 »."))


# ------------------------------------------------------------------ limits in two variables

# (parametrisation near (a, b), the path as an equation in X = x − a, Y = y − b)
_PATHS = [
    (lambda t, a, b: (a + t, b), lambda X, Y: (Y, 0)), (lambda t, a, b: (a, b + t), lambda X, Y: (X, 0)),
    (lambda t, a, b: (a + t, b + t), lambda X, Y: (Y, X)), (lambda t, a, b: (a + t, b - t), lambda X, Y: (Y, -X)),
    (lambda t, a, b: (a + t, b + 2 * t), lambda X, Y: (Y, 2 * X)),
    (lambda t, a, b: (a + t, b + t ** 2), lambda X, Y: (Y, X ** 2)),
    (lambda t, a, b: (a + t ** 2, b + t), lambda X, Y: (X, Y ** 2)),
    (lambda t, a, b: (a + t ** 3, b + t), lambda X, Y: (X, Y ** 3)),
    (lambda t, a, b: (a + t, b + t ** 3), lambda X, Y: (Y, X ** 3)),
]


def _path_label(fmt, a, b):
    """The path as an equation: y = x², x − 1 = (y − 2)²… -> (latex, text)."""
    x, y = Symbol("x"), Symbol("y")
    with sp.evaluate(False):
        lhs, rhs = fmt(x - a if a != 0 else x, y - b if b != 0 else y)
    return tex(lhs) + " = " + tex(rhs), txt(lhs) + " = " + txt(rhs)


def _limit2(f, x, y, a, b, res):
    L2 = rf"\lim_{{({tex(x)},\, {tex(y)}) \to ({tex(a)},\, {tex(b)})}} {tex(f)}"
    res.interpretation(L2, f"lim ({x}, {y}) → ({a}, {b}) {txt(f)}")
    t = Symbol("t", positive=True)

    def compute():
        # continuity: a defined value at the point settles it
        try:
            v = f.subs({x: a, y: b})
            if v.is_finite and not v.has(sp.nan, sp.zoo) and sp.simplify(sp.denom(sp.together(f)).subs({x: a, y: b})) != 0:
                return [eq_item(Symbol("L"), sp.simplify(v)), note(T("La fonction est continue en ce point."))]
        except Exception:
            pass
        found = []
        for path, fmt in _PATHS:
            px, py = path(t, a, b)
            g = f.subs({x: px, y: py})
            if g.has(sp.nan, sp.zoo):
                continue                     # the function is undefined all along this path
            try:
                with time_limit(2):
                    lv = sp.limit(g, t, 0, "+")
            except (Timeout, Exception):
                continue
            label = _path_label(fmt, a, b)
            if lv.has(sp.AccumBounds, sp.nan):
                return [note(T("La limite n'existe pas : le long du chemin %(p)s, f n'a pas de limite.", p=label[1]))]
            for g_fmt, w in found:
                if _differ(w, lv):
                    other = _path_label(g_fmt, a, b)
                    return [note(T("La limite n'existe pas : deux chemins donnent des valeurs différentes.")),
                            item(latex=rf"{other[0]} : \quad f \to {tex(w)}", text=f"{other[1]}{colon()}f → {txt(w)}",
                                 caption=T("chemin")),
                            item(latex=rf"{label[0]} : \quad f \to {tex(lv)}", text=f"{label[1]}{colon()}f → {txt(lv)}",
                                 caption=T("chemin"))]
            found.append((fmt, lv))
        if not found:
            return None
        L = found[0][1]
        if not L.is_finite:
            return [item(latex=rf"L \overset{{?}}{{=}} {tex(L)}", text=f"L = {txt(L)} ?"),
                    note(T("Tous les chemins essayés donnent %(L)s, mais cela ne prouve pas que la limite existe.",
                           L=txt(L)))]
        # every path agrees: look for a proof in polar coordinates, |f − L| ≤ r^k · M
        r, th = Symbol("r", positive=True), Symbol("theta", real=True)
        try:
            with time_limit(4):
                h = sp.simplify(sp.trigsimp(f.subs({x: a + r * sp.cos(th), y: b + r * sp.sin(th)}) - L))
            if h == 0:
                return [eq_item(Symbol("L"), L), note(T("f est constante près du point."))]
            if th not in h.free_symbols:
                with time_limit(3):
                    if sp.limit(h, r, 0, "+") == 0:
                        return [eq_item(Symbol("L"), L),
                                note(T("En coordonnées polaires, f − L ne dépend que de r et tend vers 0."))]
            F, R = h.as_independent(r, as_Add=False)
            base, k = R.as_base_exp()
            if base == r and k.is_positive and not F.has(r) and _bounded_in_theta(F, th):
                return [eq_item(Symbol("L"), L),
                        note(T("En coordonnées polaires, |f − L| ≤ M·%(r)s → 0.", r="r" if k == 1 else f"r^{txt(k)}"))]
        except (Timeout, Exception):
            pass
        return [item(latex=rf"L \overset{{?}}{{=}} {tex(L)}", text=f"L = {txt(L)} ?"),
                note(T("Tous les chemins essayés donnent %(L)s, mais cela ne prouve pas que la limite existe.",
                       L=txt(L)))]

    res.pod(T("Limite"), compute, budget=14, primary=True)
    res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(x, y, f, "density",
                                                           (float(a) - 2, float(a) + 2), (float(b) - 2, float(b) + 2)),
            budget=6)
    return True


def _differ(u, w):
    if u == w:
        return False
    if u.is_finite and w.is_finite:
        return sp.simplify(u - w) != 0
    return True


def _bounded_in_theta(F, th):
    """F(θ) continuous on [0, 2π] (a trig expression whose denominator never vanishes)."""
    if F.free_symbols - {th}:
        return False
    den = sp.denom(sp.together(F))
    if den.free_symbols:
        import numpy as np
        g = sp.lambdify(th, den, "numpy")
        vals = np.abs(np.asarray(g(np.linspace(0, 2 * np.pi, 2001)), dtype=float))
        if not np.all(np.isfinite(vals)) or vals.min() < 1e-9:
            return False
        zeros = sp.solveset(den, th, sp.Interval(0, 2 * sp.pi))
        if zeros != S.EmptySet:
            return False
    return F.is_finite is not False


# ------------------------------------------------------------------ Taylor series in several variables

def handle_multivariate_series(q, res):
    m = re.match(r"^(?:" + _SERIES + r"|d[eé]veloppement|expansion)(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I | re.S)
    if not m:
        return False
    rest = m.group(1)
    flag = False
    rest, n_sub = re.subn(r"\s*(?:,\s*)?(?:(?:à|a|in|with|en)\s+)?(?:deux|plusieurs|trois|two|three|several|multiple)\s+"
                          r"variables\b", "", rest, flags=re.I)
    flag = n_sub > 0
    order = 3
    mo = re.search(r"\s*,?\s*(?:(?:to|up\s+to|jusqu'à|à|a)\s+)?(?:l'|the\s+)?(?:order|ordre)\s*(\d+)\s*$", rest, re.I)
    if mo:
        order, rest = min(int(mo.group(1)), 8), rest[:mo.start()]
    point_text = None
    mp = re.search(r"\s*,?\s*(?:at|around|about|en|autour\s+de|au\s+voisinage\s+de)\s+(\([^()]*\))\s*$", rest, re.I)
    if mp:
        point_text, rest = mp.group(1), rest[:mp.start()]
    rest = re.sub(r"\s+en\s+s[eé]rie(?:\s+de\s+taylor|\s+enti[eè]re)?\s*$", "", rest.strip(), flags=re.I)
    if not (flag or point_text):
        return False
    f = parse_math(rest)
    V = _variables(f)
    if len(V) < 2:
        return False
    point = _point(point_text, len(V)) if point_text else [S.Zero] * len(V)
    if point is None:
        raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=len(V)))
    res.interpretation(T(r"\text{série de } %(f)s \text{ en } %(x)s = %(x0)s\text{ à l'ordre } %(n)s",
                         f=tex(parse_display(rest)), x=_tuple_tex(V), x0=_tuple_tex(point), n=order),
                       T("série de %(f)s en %(x)s = %(x0)s, ordre %(n)s", f=rest, x=_tuple_txt(V), x0=_tuple_txt(point),
                         n=order))

    def compute():
        t = sp.Dummy("t")
        W = [sp.Dummy("w") for _ in V]
        g = f.subs({v: p + t * w for v, p, w in zip(V, point, W)}, simultaneous=True)
        s = sp.expand(sp.series(g, t, 0, order + 1).removeO().subs(t, 1))
        terms = sorted(sp.Poly(s, *W).terms(), key=lambda tm: (sum(tm[0]), [-e for e in tm[0]]))
        if not terms:
            return item(latex="0", text="0")
        lat, tx = [], []
        for mon, c in terms:
            fl, ft = [], []
            for v, p, e in zip(V, point, mon):
                if e:
                    bl, bt = (tex(v), txt(v)) if p == 0 else (rf"\left({tex(v - p)}\right)", f"({txt(v - p)})")
                    fl.append(bl if e == 1 else f"{bl}^{{{e}}}")
                    ft.append(bt if e == 1 else f"{bt}^{e}")
            cl = tex(c) if not c.is_Add else rf"\left({tex(c)}\right)"
            ct = txt(c) if not c.is_Add else f"({txt(c)})"
            if not fl:
                lat.append(cl), tx.append(ct)
            elif c == 1:
                lat.append(" ".join(fl)), tx.append("*".join(ft))
            elif c == -1:
                lat.append("-" + " ".join(fl)), tx.append("-" + "*".join(ft))
            else:
                lat.append(cl + " " + " ".join(fl)), tx.append(ct + "*" + "*".join(ft))
        shift = [v - p for v, p in zip(V, point)]
        latex = " + ".join(lat).replace("+ -", "- ")
        text = " + ".join(tx).replace("+ -", "- ")
        return item(latex=latex + rf" + O\left(\left\|{_tuple_tex(shift)}\right\|^{{{order + 1}}}\right)",
                    text=text + f" + O(‖{_tuple_txt(shift)}‖^{order + 1})")

    res.pod(T("Développement en série"), compute, budget=10, primary=True)
    return True


# ================================================================== line integrals

def _line_integral(q, low, res):
    m = (re.match(r"^(?:l'\s*)?int[eé]grale\s+curviligne\s+(?:de\s+)?(?P<f>.+?)\s+(?:sur|le\s+long\s+(?:du|de\s+la|de)|selon)\s+(?P<c>.+)$", low)
         or re.match(r"^(?:the\s+)?line\s+integral\s+(?:of\s+)?(?P<f>.+?)\s+(?:along|over|on|around)\s+(?P<c>.+)$", low))
    if not m:
        return False
    t = Symbol("t", real=True)
    X = [Symbol(v) for v in "xyz"]
    curve = m.group("c").strip()
    path = None                      # (list of coordinates in t, t0, t1, description latex)
    num = r"(-?\d+(?:\.\d+)?(?:/\d+)?)"
    pt = rf"\(\s*{num}\s*,\s*{num}(?:\s*,\s*{num})?\s*\)"
    ms = re.match(rf"^(?:le\s+|the\s+)?(?:segment|line\s+segment|straight\s+line)\s+(?:de|from|joining|entre)\s+{pt}\s+(?:à|a|to|and|et)\s+{pt}$", curve)
    if ms:
        A = [sp.Rational(g) for g in ms.groups()[:3] if g is not None]
        B = [sp.Rational(g) for g in ms.groups()[3:] if g is not None]
        if len(A) != len(B):
            raise ParseError(T("Les deux extrémités doivent avoir le même nombre de coordonnées."))
        path = ([a + (b - a) * t for a, b in zip(A, B)], 0, 1)
    mc = re.match(r"^(?:le\s+|the\s+)?(?:cercle\s+unit[eé]|unit\s+circle|cercle\s+de\s+centre\s+(?:o|\(0,\s*0\))\s+et\s+de\s+rayon\s+(\d+(?:\.\d+)?)|"
                  r"circle\s+(?:of\s+radius|with\s+radius)\s+(\d+(?:\.\d+)?)(?:\s+(?:centered|centred)\s+at\s+(?:the\s+)?origin)?)"
                  r"(?:\s*\((?:sens\s+direct|sens\s+trigonom[eé]trique|counterclockwise|anticlockwise)\))?$", curve)
    if mc:
        R = sp.Rational(mc.group(1) or mc.group(2) or 1)
        path = ([R * sp.cos(t), R * sp.sin(t)], 0, 2 * sp.pi)
    mp_ = re.match(r"^(?:la\s+courbe\s+|the\s+curve\s+)?x\s*=\s*(.+?)\s*,\s*y\s*=\s*(.+?)(?:\s*,\s*z\s*=\s*(.+?))?\s*,?\s*(?:pour\s+|for\s+)?t\s*"
                   r"(?:de|from|=|∈|in)\s*\[?\s*(.+?)\s*(?:à|a|to|\.\.|,|;)\s*(.+?)\]?$", curve)
    if mp_:
        coords = [parse_math(g, exclude={"t"}).subs(Symbol("t"), t) for g in mp_.groups()[:3] if g]
        path = (coords, parse_math(mp_.group(4)), parse_math(mp_.group(5)))
    mg = re.match(rf"^(?:la\s+courbe\s+|the\s+curve\s+|la\s+parabole\s+|the\s+parabola\s+)?y\s*=\s*(.+?)\s+(?:de|from)\s+(?:(?:x\s*=\s*)?{num}|{pt})\s+(?:à|a|to)\s+(?:(?:x\s*=\s*)?{num}|{pt})$", curve)
    if mg and path is None:
        g = parse_math(mg.group(1)).subs(Symbol("x"), t)
        a = sp.Rational(mg.group(2) or mg.group(3))
        b = sp.Rational(mg.group(6) or mg.group(7))
        path = ([t, g], a, b)
    if path is None:
        raise ParseError(T("Chemin non reconnu : un segment « de (0,0) à (1,2) », le cercle unité, une courbe « x = cos t, y = sin t, t de 0 à 2π » "
                           "ou un graphe « y = x^2 de x = 0 à 1 »."))
    coords, t0, t1 = path
    dim = len(coords)
    sub = {X[i]: coords[i] for i in range(dim)}
    body = m.group("f").strip()
    mds = re.match(r"^(.+?)\s*(?:\*\s*)?ds$", body)
    if mds:                                   # scalar: ∫ f ds
        f = parse_math(mds.group(1))
        speed = sp.sqrt(sum(sp.diff(c, t) ** 2 for c in coords))
        integrand = sp.simplify(f.subs(sub) * speed)
        kind_l, kind_t = rf"\int_C {tex(f)}\, ds", f"∫_C {txt(f)} ds"
    else:                                     # vector: ∫ P dx + Q dy (+ R dz)
        comps = [sp.Integer(0)] * 3
        bits = re.split(r"(?<![A-Za-z_])d([xyz])\b", body)
        if len(bits) < 3 or bits[-1].strip():
            raise ParseError(T("Écrivez le champ sous la forme « P dx + Q dy », par ex. « y dx + x dy », ou « f ds »."))
        for k in range(0, len(bits) - 1, 2):
            coef_txt = bits[k].strip().rstrip("*").strip()
            sign = 1
            if k and coef_txt[:1] in "+-":
                sign, coef_txt = (-1 if coef_txt[0] == "-" else 1), coef_txt[1:].strip()
            coef = parse_math(coef_txt) if coef_txt not in ("", "+") else sp.Integer(1)
            if coef_txt == "-":
                coef = sp.Integer(-1)
            comps["xyz".index(bits[k + 1])] += sign * coef
        if any(comps[i] != 0 for i in range(dim, 3)) or dim < 2:
            raise ParseError(T("Le champ et le chemin n'ont pas la même dimension."))
        comps = comps[:dim]
        integrand = sp.simplify(sum(comps[i].subs(sub) * sp.diff(coords[i], t) for i in range(dim)))
        kind_l = r"\int_C " + " + ".join(rf"{paren_tex(comps[i])}\, d{'xyz'[i]}" for i in range(dim) if comps[i] != 0)
        kind_t = "∫_C " + " + ".join(f"{'(' + txt(comps[i]) + ')' if comps[i].is_Add else txt(comps[i])} d{'xyz'[i]}" for i in range(dim) if comps[i] != 0)
    with time_limit(8):
        val = sp.simplify(sp.integrate(integrand, (t, t0, t1)))
    res.interpretation(kind_l + rf"\quad \text{{{T('le long de')} }} C", kind_t + f" {T('le long de')} C")
    res.add(T("Paramétrage de C"), item(latex=r"\begin{cases} " + r" \\ ".join(f"{'xyz'[i]}(t) = {tex(coords[i])}" for i in range(dim)) +
                                         rf" \end{{cases}}\quad t \in [{tex(t0)}, {tex(t1)}]",
                                         text=", ".join(f"{'xyz'[i]}(t) = {txt(coords[i])}" for i in range(dim)) + f", t ∈ [{txt(t0)}, {txt(t1)}]"))
    res.add(T("Intégrande en t"), item(latex=rf"{tex(integrand)}\, dt", text=f"{txt(integrand)} dt"))
    res.add(T("Résultat"), eq_item(Symbol("I"), val), primary=True)
    if not mds:
        F = comps
        curl0 = all(sp.simplify(sp.diff(F[j], X[i]) - sp.diff(F[i], X[j])) == 0 for i in range(dim) for j in range(i + 1, dim))
        if curl0:
            phi = sp.integrate(F[0], X[0])
            for i in range(1, dim):
                phi += sp.integrate(sp.simplify(F[i] - sp.diff(phi, X[i])), X[i])
            phi = sp.simplify(phi)
            res.add(T("Champ conservatif"), [note(T("Le champ dérive d'un potentiel : l'intégrale ne dépend que des extrémités.")),
                                             item(latex=rf"\varphi = {tex(phi)}", text=f"φ = {txt(phi)}")])
    return True


# ================================================================== double integrals over discs, in polar coordinates

_DISC_FR = (r"(?P<D>le\s+disque(?:\s+unit[eé])?(?:\s+de\s+centre\s+O)?(?:\s+(?:et\s+)?de\s+rayon\s+(?P<R>[^\s,]+))?|"
            r"le\s+demi-disque(?:\s+sup[eé]rieur)?(?:\s+unit[eé])?(?:\s+de\s+rayon\s+(?P<R2>[^\s,]+))?(?:\s*\(?\s*y\s*(?:>=|≥)\s*0\s*\)?)?|"
            r"le\s+quart\s+de\s+disque(?:\s+unit[eé])?(?:\s+de\s+rayon\s+(?P<R3>[^\s,]+))?(?:\s*\(?\s*x\s*,\s*y\s*(?:>=|≥)\s*0\s*\)?)?|"
            r"la\s+couronne\s+(?P<a1>[^\s≤<]+)\s*(?:<=|≤|<)\s*r\s*(?:<=|≤|<)\s*(?P<b1>[^\s,]+)|"
            r"(?:le\s+domaine\s+)?(?P<a2>[^\s≤<]+\s*(?:<=|≤|<)\s*)?x\s*\^?\s*2\s*\+\s*y\s*\^?\s*2\s*(?:<=|≤|<)\s*(?P<R2sq>[^\s,]+))$")
_DISC_EN = (r"(?P<D>the\s+(?:closed\s+)?(?:unit\s+)?dis[ck](?:\s+centered\s+at\s+(?:the\s+)?origin)?(?:\s+(?:of|with)\s+radius\s+(?P<R>[^\s,]+))?|"
            r"the\s+upper\s+half[- ]dis[ck](?:\s+of\s+radius\s+(?P<R2>[^\s,]+))?|"
            r"the\s+(?:first\s+)?quarter[- ]dis[ck](?:\s+of\s+radius\s+(?P<R3>[^\s,]+))?|"
            r"the\s+annulus\s+(?P<a1>[^\s≤<]+)\s*(?:<=|≤|<)\s*r\s*(?:<=|≤|<)\s*(?P<b1>[^\s,]+)|"
            r"(?:the\s+region\s+)?(?P<a2>[^\s≤<]+\s*(?:<=|≤|<)\s*)?x\s*\^?\s*2\s*\+\s*y\s*\^?\s*2\s*(?:<=|≤|<)\s*(?P<R2sq>[^\s,]+))$")


def handle_polar_integral(q, res):
    m = (re.match(r"^(?:l'\s*)?int[eé]grale\s+double\s+(?:de\s+)?(?P<f>.+?)\s+sur\s+" + _DISC_FR, q.strip(), re.I)
         or re.match(r"^(?:the\s+)?double\s+integral\s+of\s+(?P<f>.+?)\s+over\s+" + _DISC_EN, q.strip(), re.I)
         or re.match(r"^(?:∬|∫∫)\s*(?P<f>.+?)\s+(?:sur|over)\s+" + _DISC_FR, q.strip(), re.I)
         or re.match(r"^(?:∬|∫∫)\s*(?P<f>.+?)\s+(?:sur|over)\s+" + _DISC_EN, q.strip(), re.I))
    if not m:
        return False
    g = m.groupdict()
    ftext = re.sub(r"\s*(?:,\s*)?d\s*[xy]\s*d\s*[xy]\s*$|\s*(?:,\s*)?d\s*A\s*$", "", g["f"].strip())
    f = parse_math(ftext)
    x, y = Symbol("x"), Symbol("y")
    if f.free_symbols - {x, y}:
        raise ParseError(T("Une fonction de x et y est attendue."))
    r, th = Symbol("r", nonnegative=True), Symbol("theta", real=True)
    t0, t1 = sp.Integer(0), 2 * sp.pi
    region = g["D"].lower()
    if g.get("a1"):
        r0, r1 = parse_math(g["a1"]), parse_math(g["b1"])
    elif g.get("R2sq"):
        r1 = sp.sqrt(parse_math(g["R2sq"]))
        r0 = sp.sqrt(parse_math(re.sub(r"\s*(?:<=|≤|<)\s*$", "", g["a2"]))) if g.get("a2") else sp.Integer(0)
    else:
        R = g.get("R") or g.get("R2") or g.get("R3")
        r0, r1 = sp.Integer(0), parse_math(R) if R else sp.Integer(1)
        if re.search(r"demi|half", region):
            t1 = sp.pi
        elif re.search(r"quart|quarter", region):
            t1 = sp.pi / 2
    if not (r1.is_positive and r0.is_nonnegative is not False and r1 > r0):
        raise ParseError(T("Domaine invalide."))
    integrand = sp.simplify(f.subs({x: r * sp.cos(th), y: r * sp.sin(th)}) * r)
    inner = sp.factor_terms(sp.expand(sp.simplify(sp.integrate(integrand, (r, r0, r1)))))
    total = sp.factor_terms(sp.expand(sp.simplify(sp.integrate(inner, (th, t0, t1)))))
    D_tex = (rf"{tex(r0)} \le r \le {tex(r1)},\ {tex(t0)} \le \theta \le {tex(t1)}")
    res.interpretation(rf"\iint_D {tex(f)}\,dx\,dy,\quad D\colon\ {D_tex}", f"∬ {txt(f)} dx dy, D{colon()}{txt(r0)} ≤ r ≤ {txt(r1)}, "
                                                                              f"{txt(t0)} ≤ θ ≤ {txt(t1)}")
    if total.has(sp.Integral):
        val = sp.N(sp.Integral(integrand, (r, r0, r1), (th, t0, t1)), 12)
        res.add(T("Résultat"), item(latex=rf"\iint_D {tex(f)}\,dx\,dy \approx {tex(val)}", text=f"≈ {txt(val)}"), primary=True)
        return True
    res.add(T("Résultat"), item(latex=rf"\iint_D {tex(f)}\,dx\,dy = {tex(total)}" + (rf" \approx {tex(sp.N(total, 12))}" if not total.is_Rational else ""),
                 text=f"∬ f dx dy = {txt(total)}"), primary=True)
    res.add(T("Coordonnées polaires"), [
        item(latex=r"x = r\cos\theta,\quad y = r\sin\theta,\quad dx\,dy = r\,dr\,d\theta", text="x = r cos θ, y = r sin θ, dx dy = r dr dθ"),
        item(latex=rf"\iint_D {tex(f)}\,dx\,dy = \int_{{{tex(t0)}}}^{{{tex(t1)}}} \int_{{{tex(r0)}}}^{{{tex(r1)}}} {paren_tex(integrand)}\,dr\,d\theta",
             text=f"∫ dθ ∫ {txt(integrand)} dr")])
    res.add(T("Intégrales successives"), [
        item(latex=rf"\int_{{{tex(r0)}}}^{{{tex(r1)}}} {paren_tex(integrand)}\,dr = {tex(inner)}", text=f"∫ dr → {txt(inner)}"),
        item(latex=rf"\int_{{{tex(t0)}}}^{{{tex(t1)}}} {paren_tex(inner)}\,d\theta = {tex(total)}", text=f"∫ dθ → {txt(total)}")])
    return True


# ================================================================== vector calculus: potentials, Green, divergence theorem, lengths, areas

_XYZ = [Symbol(v) for v in "xyz"]
_NUMV = r"([-+]?[\w.π/()*^√]+?)"


def _ptxt(e):
    return f"({txt(e)})" if e.is_Add else txt(e)


def _vfield(text, dims=(2, 3)):
    """'(2xy, x^2)' -> its components, of dimension 2 or 3 in x, y (, z); or a ParseError."""
    F = _field(text)
    if F is None or len(F) not in dims:
        raise ParseError(T("Donnez un champ entre parenthèses, par ex. « (2xy, x^2) » ou « (x, y, z) »."))
    allowed = set(_XYZ[:len(F)])
    if any(not e.free_symbols <= allowed for e in F):
        raise ParseError(T("Les composantes du champ doivent dépendre de %(v)s.", v=", ".join(str(v) for v in allowed)))
    return F


def _potential(F):
    X = _XYZ[:len(F)]
    phi = sp.integrate(F[0], X[0])
    for i in range(1, len(F)):
        phi += sp.integrate(sp.simplify(F[i] - sp.diff(phi, X[i])), X[i])
    return sp.simplify(phi)


def _closed_conditions(F):
    """∂F_j/∂x_i = ∂F_i/∂x_j for i < j: list of (i, j, left, right)."""
    X = _XYZ[:len(F)]
    return [(i, j, sp.diff(F[j], X[i]), sp.diff(F[i], X[j])) for i in range(len(F)) for j in range(i + 1, len(F))]


def _comp_name(F, k):
    return ("P", "Q", "R")[k] if len(F) <= 3 else f"F_{k + 1}"


def _conditions_items(F):
    X = _XYZ[:len(F)]
    out = []
    for i, j, a, b in _closed_conditions(F):
        pj, pi_ = _comp_name(F, j), _comp_name(F, i)
        ok = sp.simplify(a - b) == 0
        out.append(item(latex=rf"\frac{{\partial {pj}}}{{\partial {X[i]}}} = {tex(a)},\quad \frac{{\partial {pi_}}}{{\partial {X[j]}}} = {tex(b)}"
                              + (r"\quad \checkmark" if ok else r"\quad \neq"),
                        text=f"∂{pj}/∂{X[i]} = {txt(a)}, ∂{pi_}/∂{X[j]} = {txt(b)}" + (" ✓" if ok else " ≠")))
    return out


def _plane_domain(text):
    """« le disque unité », "the disk of radius 2", « x^2 + y^2 <= 4 », « [0,1] x [0,2] », "the unit square" ->
    ("disk", R) or ("rect", a, b, c, d); or None."""
    t = text.strip().rstrip(".")
    if re.match(r"^(?:le\s+|the\s+)?(?:disque\s+unit[eé]|unit\s+dis[ck]|closed\s+unit\s+dis[ck])$", t, re.I):
        return ("disk", sp.Integer(1))
    m = (re.match(r"^(?:le\s+)?disque\s+(?:de\s+centre\s+(?:O|\(0\s*,\s*0\))\s+)?(?:et\s+)?de\s+rayon\s+(\S+)$", t, re.I)
         or re.match(r"^(?:the\s+)?dis[ck]\s+(?:of|with)\s+radius\s+(\S+)(?:\s+(?:centered|centred)\s+at\s+(?:the\s+)?origin)?$", t, re.I))
    if m:
        return ("disk", parse_math(m.group(1)))
    m = re.match(r"^(?:le\s+domaine\s+|the\s+region\s+)?x\s*\^\s*2\s*\+\s*y\s*\^\s*2\s*(?:<=|≤|<)\s*(\S+)$", t, re.I)
    if m:
        return ("disk", sp.sqrt(parse_math(m.group(1))))
    if re.match(r"^(?:le\s+|the\s+)?(?:carr[eé]\s+unit[eé]|unit\s+square)$", t, re.I):
        return ("rect", 0, 1, 0, 1)
    m = re.match(r"^(?:le\s+|the\s+)?(?:rectangle|carr[eé]|square|pav[eé])?\s*\[\s*([^,\]]+)\s*,\s*([^\]]+)\]\s*(?:\^\s*2|(?:x|×|\*)\s*\[\s*([^,\]]+)\s*,\s*([^\]]+)\])$", t, re.I)
    if m:
        a, b = parse_math(m.group(1)), parse_math(m.group(2))
        c, d = (parse_math(m.group(3)), parse_math(m.group(4))) if m.group(3) else (a, b)
        return ("rect", a, b, c, d)
    return None


def _space_domain(text):
    """« la sphère unité », "the sphere of radius 2", « le cube [0,1]^3 », "the box [0,1]x[0,2]x[0,3]" ->
    ("ball", R) or ("box", a, b, c, d, e, f); or None."""
    t = text.strip().rstrip(".")
    if re.match(r"^(?:la\s+|the\s+)?(?:sph[eè]re\s+unit[eé]|unit\s+sphere|boule\s+unit[eé]|unit\s+ball)$", t, re.I):
        return ("ball", sp.Integer(1))
    m = (re.match(r"^(?:la\s+)?(?:sph[eè]re|boule)\s+(?:de\s+centre\s+(?:O|\(0\s*,\s*0\s*,\s*0\))\s+)?(?:et\s+)?de\s+rayon\s+(\S+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:sphere|ball)\s+(?:of|with)\s+radius\s+(\S+)(?:\s+(?:centered|centred)\s+at\s+(?:the\s+)?origin)?$", t, re.I))
    if m:
        return ("ball", parse_math(m.group(1)))
    m = re.match(r"^(?:la\s+sph[eè]re\s+|the\s+sphere\s+)?x\s*\^\s*2\s*\+\s*y\s*\^\s*2\s*\+\s*z\s*\^\s*2\s*=\s*(\S+)$", t, re.I)
    if m:
        return ("ball", sp.sqrt(parse_math(m.group(1))))
    if re.match(r"^(?:le\s+|the\s+)?(?:cube\s+unit[eé]|unit\s+cube)$", t, re.I):
        return ("box", 0, 1, 0, 1, 0, 1)
    iv = r"\[\s*([^,\]]+)\s*,\s*([^\]]+)\]"
    m = re.match(rf"^(?:le\s+|the\s+|la\s+surface\s+du\s+|the\s+surface\s+of\s+the\s+)?(?:cube|pav[eé]|box)?\s*{iv}\s*(?:\^\s*3|(?:x|×|\*)\s*{iv}\s*(?:x|×|\*)\s*{iv})$", t, re.I)
    if m:
        g = m.groups()
        a, b = parse_math(g[0]), parse_math(g[1])
        if g[2] is None:
            return ("box", a, b, a, b, a, b)
        return ("box", a, b, parse_math(g[2]), parse_math(g[3]), parse_math(g[4]), parse_math(g[5]))
    return None


def _domain_tex(D):
    if D[0] == "disk":
        return rf"x^2 + y^2 \leq {tex(D[1] ** 2)}"
    if D[0] == "rect":
        return rf"[{tex(D[1])}, {tex(D[2])}] \times [{tex(D[3])}, {tex(D[4])}]"
    if D[0] == "ball":
        return rf"x^2 + y^2 + z^2 \leq {tex(D[1] ** 2)}"
    return r" \times ".join(rf"[{tex(D[k])}, {tex(D[k + 1])}]" for k in (1, 3, 5))


def _domain_txt(D):
    if D[0] == "disk":
        return f"x² + y² ≤ {txt(D[1] ** 2)}"
    if D[0] == "rect":
        return f"[{txt(D[1])}, {txt(D[2])}] × [{txt(D[3])}, {txt(D[4])}]"
    if D[0] == "ball":
        return f"x² + y² + z² ≤ {txt(D[1] ** 2)}"
    return " × ".join(f"[{txt(D[k])}, {txt(D[k + 1])}]" for k in (1, 3, 5))


def _integrate_plane(g, D):
    """∬_D g dA, in polar coordinates on a disk; (value, how) with how a (latex, text) description."""
    x, y = _XYZ[:2]
    r, th = Symbol("r", positive=True), Symbol("theta", real=True)
    with time_limit(8):
        if D[0] == "disk":
            h = sp.simplify(g.subs({x: r * sp.cos(th), y: r * sp.sin(th)}) * r)
            v = sp.integrate(h, (r, 0, D[1]), (th, 0, 2 * sp.pi))
            how = (rf"\int_0^{{2\pi}}\!\!\int_0^{{{tex(D[1])}}} {paren_tex(h)}\, dr\, d\theta", f"∫∫ {_ptxt(h)} dr dθ, r ∈ [0, {txt(D[1])}], θ ∈ [0, 2π]")
        else:
            v = sp.integrate(g, (x, D[1], D[2]), (y, D[3], D[4]))
            how = (rf"\int_{{{tex(D[3])}}}^{{{tex(D[4])}}}\!\!\int_{{{tex(D[1])}}}^{{{tex(D[2])}}} {paren_tex(g)}\, dx\, dy",
                   f"∫∫ {_ptxt(g)} dx dy")
        v = sp.simplify(v)
    if v.has(Integral):
        raise ParseError(T("Intégrale non calculée exactement."))
    return v, how


def _integrate_space(g, D):
    x, y, z = _XYZ
    rho, ph, th = Symbol("rho", positive=True), Symbol("phi", real=True), Symbol("theta", real=True)
    with time_limit(10):
        if D[0] == "ball":
            h = sp.simplify(g.subs({x: rho * sp.sin(ph) * sp.cos(th), y: rho * sp.sin(ph) * sp.sin(th), z: rho * sp.cos(ph)}) * rho ** 2 * sp.sin(ph))
            v = sp.integrate(h, (rho, 0, D[1]), (ph, 0, sp.pi), (th, 0, 2 * sp.pi))
            how = (rf"\int_0^{{2\pi}}\!\!\int_0^{{\pi}}\!\!\int_0^{{{tex(D[1])}}} {paren_tex(h)}\, d\rho\, d\varphi\, d\theta",
                   f"∫∫∫ {_ptxt(h)} dρ dφ dθ")
        else:
            v = sp.integrate(g, (x, D[1], D[2]), (y, D[3], D[4]), (z, D[5], D[6]))
            how = (rf"\iiint {paren_tex(g)}\, dx\, dy\, dz", f"∫∫∫ {_ptxt(g)} dx dy dz")
        v = sp.simplify(v)
    if v.has(Integral):
        raise ParseError(T("Intégrale non calculée exactement."))
    return v, how


def _boundary_circulation(P, Q, D):
    """∮ P dx + Q dy along the positively oriented boundary of D."""
    x, y = _XYZ[:2]
    t = Symbol("t", real=True)
    with time_limit(6):
        if D[0] == "disk":
            R = D[1]
            X_, Y_ = R * sp.cos(t), R * sp.sin(t)
            return sp.simplify(sp.integrate((P.subs({x: X_, y: Y_}) * sp.diff(X_, t) + Q.subs({x: X_, y: Y_}) * sp.diff(Y_, t)), (t, 0, 2 * sp.pi)))
        a, b, c, d = D[1:]
        tot = (sp.integrate(P.subs(y, c), (x, a, b)) + sp.integrate(Q.subs(x, b), (y, c, d))
               - sp.integrate(P.subs(y, d), (x, a, b)) - sp.integrate(Q.subs(x, a), (y, c, d)))
        return sp.simplify(tot)


def _curve_tuple(text):
    """'(cos t, sin t, t)' or 'x = cos t, y = sin t, z = t' -> coordinates in t, or None."""
    t = text.strip()
    m = re.match(r"^x\s*=\s*(.+?)\s*,\s*y\s*=\s*(.+?)(?:\s*,\s*z\s*=\s*(.+?))?$", t)
    parts = [g for g in m.groups() if g] if m else None
    if parts is None and t[:1] + t[-1:] in ("()", "[]"):
        parts = split_top(t[1:-1], (",", ";"))
    if not parts or len(parts) not in (2, 3):
        return None
    tt = Symbol("t", real=True)
    return [parse_math(p, exclude={"t"}).subs(Symbol("t"), tt) for p in parts]


def handle_vector_calculus(q, res):
    t = q.strip().rstrip(" ?").replace("’", "'")
    # ---- is the field conservative?
    m = (re.match(r"^(?:le\s+champ\s+(?:de\s+vecteurs\s+|vectoriel\s+)?(?:F\s*=\s*)?)?(?P<F>\(.+\))\s+(?:d[eé]rive[- ]t[- ]il\s+d'un\s+potentiel(?:\s+scalaire)?|"
                  r"est[- ]il\s+(?:conservatif|un\s+champ\s+de\s+gradients?|un\s+gradient|irrotationnel))$", t, re.I)
         or re.match(r"^is\s+(?:the\s+(?:vector\s+)?field\s+)?(?:F\s*=\s*)?(?P<F>\(.+\))\s+(?:conservative|a\s+gradient(?:\s+field)?|path[- ]independent)$", t, re.I))
    if m:
        F = _vfield(m.group("F"))
        conds = _closed_conditions(F)
        ok = all(sp.simplify(a - b) == 0 for _, _, a, b in conds)
        res.interpretation(rf"\vec F = {_tuple_tex(F)}", f"F = {_tuple_txt(F)}")
        res.add(T("Résultat"), note(T("Oui : le champ dérive d'un potentiel (il est conservatif).") if ok else
                                    T("Non : le champ ne dérive pas d'un potentiel.")), primary=True)
        res.add(T("Critère"), [note(T("Sur ℝ² ou ℝ³ (un ouvert étoilé), F dérive d'un potentiel si et seulement si ses dérivées croisées "
                                      "sont égales (rot F = 0) :"))] + _conditions_items(F))
        if ok:
            phi = _potential(F)
            res.add(T("Potentiel"), [item(latex=rf"\varphi({', '.join(str(v) for v in _XYZ[:len(F)])}) = {tex(phi)} + C",
                                          text=f"φ = {txt(phi)} + C"), note(T("On vérifie que ∇φ = F."))])
        return True
    # ---- potential of a field
    m = (re.match(r"^(?:un\s+|le\s+)?potentiel\s+(?:scalaire\s+)?(?:du\s+champ\s+(?:de\s+vecteurs\s+|vectoriel\s+)?|de\s+)(?:F\s*=\s*)?(?P<F>\(.+\))$", t, re.I)
         or re.match(r"^(?:a\s+|the\s+)?(?:scalar\s+)?potential(?:\s+function)?\s+(?:of|for)\s+(?:the\s+(?:vector\s+)?field\s+)?(?:F\s*=\s*)?(?P<F>\(.+\))$", t, re.I))
    if m:
        F = _vfield(m.group("F"))
        res.interpretation(rf"\nabla \varphi = {_tuple_tex(F)}", f"∇φ = {_tuple_txt(F)}")
        conds = _closed_conditions(F)
        if not all(sp.simplify(a - b) == 0 for _, _, a, b in conds):
            res.add(T("Résultat"), note(T("Ce champ ne dérive d'aucun potentiel : ses dérivées croisées diffèrent.")), primary=True)
            res.add(T("Critère"), _conditions_items(F))
            return True
        phi = _potential(F)
        X = _XYZ[:len(F)]
        res.add(T("Potentiel"), item(latex=rf"\varphi({', '.join(map(str, X))}) = {tex(phi)} + C", text=f"φ = {txt(phi)} + C"), primary=True)
        steps = [item(latex=rf"\varphi = \int {paren_tex(F[0])}\, dx = {tex(sp.integrate(F[0], X[0]))} + g({', '.join(map(str, X[1:]))})",
                      text=f"φ = ∫ {txt(F[0])} dx = {txt(sp.integrate(F[0], X[0]))} + g")]
        res.add(T("Méthode"), steps + [note(T("On dérive par rapport aux autres variables et on identifie avec les autres composantes."))]
                + _conditions_items(F))
        return True
    # ---- Green's theorem
    m = (re.match(r"^(?:le\s+)?(?:th[eé]or[eè]me\s+de\s+green(?:[- ]riemann)?|formule\s+de\s+green(?:[- ]riemann)?)\s+(?:pour|avec)\s+"
                  r"P\s*=\s*(?P<P>.+?)\s*(?:,|et)\s*Q\s*=\s*(?P<Q>.+?)\s+(?:sur|dans)\s+(?P<D>.+)$", t, re.I)
         or re.match(r"^(?:green'?s\s+theorem)\s+(?:for|with)\s+P\s*=\s*(?P<P>.+?)\s*(?:,|and)\s*Q\s*=\s*(?P<Q>.+?)\s+(?:on|over|in|for)\s+(?P<D>.+)$", t, re.I))
    if m:
        P, Q = parse_math(m.group("P")), parse_math(m.group("Q"))
        D = _plane_domain(m.group("D"))
        if D is None:
            raise ParseError(T("Domaine non reconnu : le disque unité, un disque de rayon R ou un rectangle [a,b] x [c,d]."))
        x, y = _XYZ[:2]
        g = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
        val, how = _integrate_plane(g, D)
        res.interpretation(rf"\oint_{{\partial D}} {paren_tex(P)}\, dx + {paren_tex(Q)}\, dy,\quad D : {_domain_tex(D)}",
                           f"∮ {txt(P)} dx + {txt(Q)} dy, D : {_domain_txt(D)}")
        res.add(T("Résultat"), eq_item(Symbol("I"), val), primary=True)
        res.add(T("Formule de Green-Riemann"), [item(latex=r"\oint_{\partial D} P\, dx + Q\, dy = \iint_D \left(\frac{\partial Q}{\partial x} - \frac{\partial P}{\partial y}\right) dA",
                                                     text="∮ P dx + Q dy = ∬ (∂Q/∂x − ∂P/∂y) dA"),
                                                note(T("le bord étant parcouru dans le sens direct"))])
        res.add(T("Calcul"), [item(latex=rf"\frac{{\partial Q}}{{\partial x}} - \frac{{\partial P}}{{\partial y}} = {tex(g)}", text=f"∂Q/∂x − ∂P/∂y = {txt(g)}"),
                              item(latex=rf"\iint_D {paren_tex(g)}\, dA = {how[0]} = {tex(val)}", text=f"∬ {_ptxt(g)} dA = {how[1]} = {txt(val)}")])
        try:
            circ = _boundary_circulation(P, Q, D)
            if sp.simplify(circ - val) == 0:
                res.add(T("Vérification sur le bord"), item(latex=rf"\oint_{{\partial D}} P\, dx + Q\, dy = {tex(circ)}", text=f"∮ = {txt(circ)}",
                                                             caption=T("intégrale curviligne calculée directement")))
        except (Timeout, Exception):  # noqa: BLE001 - the check is optional
            pass
        if sp.simplify(g - 2) == 0:
            res.add(T("Aire"), note(T("Avec P = −y, Q = x, l'intégrale vaut deux fois l'aire de D.")))
        return True
    # ---- flux through a closed surface (divergence theorem)
    m = (re.match(r"^(?:le\s+)?flux\s+(?:sortant\s+)?(?:du\s+champ\s+(?:de\s+vecteurs\s+)?)?(?:de\s+)?(?:F\s*=\s*)?(?P<F>\(.+\))\s+"
                  r"(?:[aà]\s+travers|au\s+travers\s+de|sortant\s+de|hors\s+de)\s+(?P<S>.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:outward\s+)?flux\s+of\s+(?:the\s+(?:vector\s+)?field\s+)?(?:F\s*=\s*)?(?P<F>\(.+\))\s+(?:through|across|out\s+of)\s+(?P<S>.+)$", t, re.I))
    if m:
        F = _vfield(m.group("F"), dims=(3,))
        D = _space_domain(m.group("S"))
        if D is None:
            raise ParseError(T("Surface non reconnue : la sphère unité, une sphère de rayon R ou le bord d'un pavé [a,b] x [c,d] x [e,f]."))
        x, y, z = _XYZ
        div = sp.simplify(sum(sp.diff(F[i], _XYZ[i]) for i in range(3)))
        val, how = _integrate_space(div, D)
        res.interpretation(rf"\iint_{{\partial V}} \vec F \cdot \vec n\, dS,\ \vec F = {_tuple_tex(F)},\ V : {_domain_tex(D)}",
                           T("flux de F = %(F)s, V : %(V)s", F=_tuple_txt(F), V=_domain_txt(D)))
        res.add(T("Flux sortant"), eq_item(Symbol("Phi"), val), primary=True)
        res.add(T("Théorème de la divergence (Green-Ostrogradski)"),
                item(latex=r"\iint_{\partial V} \vec F \cdot \vec n\, dS = \iiint_V \operatorname{div} \vec F\, dV", text="∯ F·n dS = ∭ div F dV"))
        res.add(T("Calcul"), [item(latex=rf"\operatorname{{div}} \vec F = {tex(div)}", text=f"div F = {txt(div)}"),
                              item(latex=rf"\iiint_V {paren_tex(div)}\, dV = {how[0]} = {tex(val)}", text=f"∭ {_ptxt(div)} dV = {how[1]} = {txt(val)}")])
        if D[0] == "ball":
            res.add(T("Coordonnées sphériques"), item(latex=r"x = \rho \sin\varphi \cos\theta,\ y = \rho \sin\varphi \sin\theta,\ z = \rho \cos\varphi,\ "
                                                            r"dV = \rho^2 \sin\varphi\, d\rho\, d\varphi\, d\theta",
                                                      text="x = ρ sin φ cos θ, y = ρ sin φ sin θ, z = ρ cos φ, dV = ρ² sin φ dρ dφ dθ"))
        return True
    # ---- length of a parametrised curve
    m = (re.match(r"^(?:la\s+)?longueur\s+(?:d'arc\s+)?(?:de\s+(?:la\s+courbe|l'h[eé]lice|l'arc|la\s+trajectoire)|du\s+chemin)\s+(?:param[eé]tr[eé]e\s+(?:par\s+)?)?(?P<C>.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:arc\s+)?length\s+of\s+(?:the\s+)?(?:(?:parametric\s+)?curve|helix|path|arc)?\s*(?P<C>.+)$", t, re.I))
    if m:
        c = re.sub(r",?\s+(?:(?:pour|for|with|avec)\s+)?t\s+(?=(?:de|from|entre|between)\b)", " ", m.group("C").strip())
        c = re.sub(r",?\s+(?:(?:pour|for|with|avec)\s+)?t\s*(?:∈|in)\s*\[\s*(.+?)\s*,\s*(.+?)\s*\]$", r" de \1 à \2", c)
        body, _, lo, hi = extract_range(c)
        coords = _curve_tuple(re.sub(r"\s*,\s*$", "", body.strip()))
        if coords is not None and lo is not None:
            tt = Symbol("t", real=True)
            a, b = parse_math(lo), parse_math(hi)
            speed2 = sp.simplify(sum(sp.diff(c, tt) ** 2 for c in coords))
            speed = sp.sqrt(speed2)
            speed_s = sp.simplify(sp.trigsimp(speed))
            if (a >= 0) == True:                    # t > 0 on the interval: |t| = t  # noqa: E712
                tp = Symbol("t", positive=True)
                speed_s = sp.simplify(speed_s.subs(tt, tp)).subs(tp, tt)
            res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} \lVert \gamma'(t) \rVert\, dt,\ \gamma(t) = {_tuple_tex(coords)}",
                               f"∫ ‖γ'(t)‖ dt, γ(t) = {_tuple_txt(coords)}, t ∈ [{txt(a)}, {txt(b)}]")
            exact = None
            try:
                with time_limit(6):
                    exact = sp.simplify(sp.integrate(speed_s, (tt, a, b)))
                if exact.has(Integral):
                    exact = None
            except Timeout:
                exact = None
            if exact is not None:
                res.add(T("Longueur"), eq_item(Symbol("L"), exact), primary=True)
            else:
                num = sp.Integral(speed_s, (tt, a, b)).evalf(12)
                res.add(T("Longueur"), item(latex=rf"L \approx {tex(num)}", text=f"L ≈ {num}"), primary=True)
            d = [sp.diff(c, tt) for c in coords]
            res.add(T("Calcul"), [item(latex=rf"\gamma'(t) = {_tuple_tex(d)}", text=f"γ'(t) = {_tuple_txt(d)}"),
                                  item(latex=rf"\lVert \gamma'(t) \rVert = {tex(speed_s)}", text=f"‖γ'(t)‖ = {txt(speed_s)}"),
                                  item(latex=rf"L = \int_{{{tex(a)}}}^{{{tex(b)}}} {paren_tex(speed_s)}\, dt", text=f"L = ∫ {_ptxt(speed_s)} dt")])
            return True
    # ---- area of a graph surface z = f(x, y) over a plane domain
    m = (re.match(r"^(?:l'\s*)?aire\s+(?:de\s+la\s+(?:portion\s+de\s+)?surface|du\s+graphe)\s+(?:z\s*=\s*)?(?P<f>.+?)\s+(?:au[- ]dessus\s+d[ue]|sur|pour)\s+(?P<D>.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:surface\s+)?area\s+of\s+(?:the\s+(?:surface|graph|part\s+of\s+the\s+surface)\s+)?z\s*=\s*(?P<f>.+?)\s+(?:over|above|for|on|inside)\s+(?P<D>.+)$", t, re.I))
    if m:
        D = _plane_domain(m.group("D"))
        if D is None:
            return False
        f = parse_math(m.group("f"))
        x, y = _XYZ[:2]
        if not f.free_symbols <= {x, y}:
            return False
        g = sp.simplify(sp.sqrt(1 + sp.diff(f, x) ** 2 + sp.diff(f, y) ** 2))
        res.interpretation(rf"\iint_D \sqrt{{1 + f_x^2 + f_y^2}}\, dA,\ z = {tex(f)},\ D : {_domain_tex(D)}", T("aire de z = %(f)s, D : %(D)s", f=txt(f), D=_domain_txt(D)))
        try:
            val, how = _integrate_plane(g, D)
            res.add(T("Aire"), eq_item(Symbol("A"), val), primary=True)
        except (ParseError, Timeout):
            how = None
            xr, yr = Symbol("r", positive=True), Symbol("theta")
            if D[0] == "disk":
                h = g.subs({x: xr * sp.cos(yr), y: xr * sp.sin(yr)}) * xr
                num = sp.Integral(h, (xr, 0, D[1]), (yr, 0, 2 * sp.pi)).evalf(10)
            else:
                num = sp.Integral(g, (x, D[1], D[2]), (y, D[3], D[4])).evalf(10)
            res.add(T("Aire"), item(latex=rf"A \approx {tex(num)}", text=f"A ≈ {num}"), primary=True)
        rows = [item(latex=rf"\sqrt{{1 + f_x^2 + f_y^2}} = {tex(g)}", text=f"√(1 + f_x² + f_y²) = {txt(g)}")]
        if how:
            rows.append(item(latex=rf"A = {how[0]}", text=f"A = {how[1]}"))
        res.add(T("Calcul"), rows)
        return True
    return False
