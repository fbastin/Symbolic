"""Plots: graphs of functions and curves, parametric and polar curves, level curves, vector fields, slope fields,
parametric surfaces.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import (_cmd, extract_range, _implicit_window, item, _lead_cmd, note, parse_display, tex, time_limit, txt,
                     _VAR_ORDER)
from .multivariable import _field


# ================================================================== parametric and polar curves

def handle_curves(q, res):
    m = _lead_cmd(q, r"(?:tracer\s+(?:la\s+)?)?courbe\s+param[eé]tr[eé]e|param[eé]tri(?:que|c)(?:\s+(?:plot|curve))?|"
                     r"plot\s+parametric|courbe\s+param[eé]trique")
    if m:
        return _parametric_pods(m.group(1), res)
    m = _lead_cmd(q, r"(?:tracer\s+(?:la\s+)?)?courbe\s+polaire|polar(?:\s+(?:plot|curve|graph))?|"
                     r"(?:plot|tracer)\s+(?:in\s+|en\s+)?(?:polar|polaire)")
    if m:
        return _polar_pods(m.group(1), res)
    m = re.match(r"^(?:plot|tracer|trace|graph)\s+r\s*=\s*(.+)$", q, re.I)
    if m and re.search(r"theta|θ|\bt\b", m.group(1)):
        return _polar_pods("r = " + m.group(1), res)
    return False


def _curve_range(text, default):
    body, var_name, lo, hi = extract_range(text)
    if lo:
        return body, var_name, (float(parse_math(lo)), float(parse_math(hi)))
    return body, var_name, default


def _parametric_pods(text, res):
    body, var_name, trange = _curve_range(text, (0, 2 * math.pi))
    body = body.strip()
    mx = re.match(r"^x\s*(?:\(\s*\w+\s*\))?\s*=\s*(.+?)\s*[,;]\s*y\s*(?:\(\s*\w+\s*\))?\s*=\s*(.+)$", body, re.I)
    if mx:
        xs_text, ys_text = mx.group(1), mx.group(2)
    else:
        if not (body[:1] + body[-1:] in ("()", "[]")):
            raise ParseError(T("Une courbe paramétrée s'écrit (x(t), y(t)) ou x = …, y = …"))
        parts = split_top(body[1:-1], (",", ";"))
        if len(parts) != 2:
            raise ParseError(T("Une courbe paramétrée s'écrit (x(t), y(t)) ou x = …, y = …"))
        xs_text, ys_text = parts
    xe, ye = parse_math(xs_text), parse_math(ys_text)
    free = (xe.free_symbols | ye.free_symbols)
    t = Symbol(var_name) if var_name else (next(iter(free)) if len(free) == 1 else Symbol("t"))
    if free - {t}:
        raise ParseError(T("Une courbe paramétrée s'écrit (x(t), y(t)) ou x = …, y = …"))
    res.interpretation(rf"\left(x, y\right) = \left({tex(parse_display(xs_text))},\; {tex(parse_display(ys_text))}\right),"
                       rf"\quad {tex(t)} \in \left[{tex(sp.nsimplify(trange[0], [sp.pi]))},\, "
                       rf"{tex(sp.nsimplify(trange[1], [sp.pi]))}\right]",
                       f"(x, y) = ({xs_text}, {ys_text}), {t} ∈ [{trange[0]:.4g}, {trange[1]:.4g}]")
    res.pod(T("Tracé"), lambda: plotting.curve_plot(t, [("", xe, ye)], trange), budget=8, primary=True)
    res.pod(T("Pente de la tangente"), lambda: item(
        latex=rf"\frac{{dy}}{{dx}} = {tex(sp.simplify(sp.diff(ye, t) / sp.diff(xe, t)))}",
        text=f"dy/dx = {txt(sp.simplify(sp.diff(ye, t) / sp.diff(xe, t)))}"), budget=3)
    return True


def _polar_pods(text, res):
    body, var_name, trange = _curve_range(text, (0, 2 * math.pi))
    body = re.sub(r"^r\s*(?:\(\s*\w+\s*\))?\s*=\s*", "", body.strip(), flags=re.I)
    r = parse_math(body)
    free = r.free_symbols
    if len(free) > 1:
        raise ParseError(T("Une fonction d'une variable est attendue."))
    th = Symbol(var_name) if var_name else (next(iter(free)) if free else Symbol("theta"))
    res.interpretation(rf"r = {tex(parse_display(body))},\quad {tex(th)} \in \left[{tex(sp.nsimplify(trange[0], [sp.pi]))},\, "
                       rf"{tex(sp.nsimplify(trange[1], [sp.pi]))}\right]", f"r = {body}")
    res.pod(T("Tracé"), lambda: plotting.curve_plot(th, [("", r * sp.cos(th), r * sp.sin(th))], trange),
            budget=8, primary=True)
    res.add(T("Équations paramétriques"), [
        item(latex=rf"x = {tex(r * sp.cos(th))}", text=f"x = {txt(r * sp.cos(th))}"),
        item(latex=rf"y = {tex(r * sp.sin(th))}", text=f"y = {txt(r * sp.sin(th))}")])
    return True


# ================================================================== vector fields, slope fields, parametric surfaces

def _field_grid(P, Q, X, Y, R=3.0, n=15):
    import numpy as np
    fP = plotting._vectorize([X, Y], P)
    fQ = plotting._vectorize([X, Y], Q)
    xs = np.linspace(-R, R, n)
    arrows = []
    with np.errstate(all="ignore"):
        for yv in xs:
            for xv in xs:
                u, v = complex(fP(xv, yv)), complex(fQ(xv, yv))
                if abs(u.imag) > 1e-9 or abs(v.imag) > 1e-9 or not (math.isfinite(u.real) and math.isfinite(v.real)):
                    continue
                arrows.append([round(float(xv), 6), round(float(yv), 6), round(u.real, 6), round(v.real, 6)])
    return arrows


def handle_vector_field(q, res):
    m = re.match(r"^(?:tracer\s+|plot\s+|dessiner\s+)?(?:le\s+|un\s+|the\s+|a\s+)?(?:champ\s+(?:de\s+vecteurs|vectoriel)|vector\s+field)\s*"
                 r"(?:de\s+|of\s+|F\s*(?:\(\s*x\s*,\s*y\s*\))?\s*=\s*)?(?P<f>.+)$", q, re.I)
    slope = None
    if not m:
        slope = re.match(r"^(?:tracer\s+|plot\s+)?(?:le\s+|un\s+|the\s+|a\s+)?(?:champ\s+(?:de\s+(?:directions|pentes|tangentes))|"
                         r"slope\s+field|direction\s+field)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(?:l['’]\s*[eé]quation\s+|the\s+equation\s+)?"
                         r"(?P<e>.+)$", q, re.I)
        if not slope:
            return False
    X, Y = Symbol("x"), Symbol("y")
    if slope:
        text = slope.group("e").strip()
        mm = re.match(r"^(?:y'|dy/dx|y\s*'|\\frac\{dy\}\{dx\})\s*=\s*(.+)$", text)
        if not mm:
            raise ParseError(T("Une équation de la forme y' = f(x, y) est attendue."))
        F = parse_math(mm.group(1))
        if not F.free_symbols <= {X, Y}:
            raise ParseError(T("Une équation de la forme y' = f(x, y) est attendue."))
        res.interpretation(rf"y' = {tex(F)}", f"y' = {txt(F)}")

        def plot():
            import numpy as np
            arrows = _field_grid(S.One + 0 * X, F, X, Y, R=3, n=17)
            curves = []
            f_num = sp.lambdify((X, Y), F, "numpy")
            for y0 in np.linspace(-2.5, 2.5, 6):
                for direction in (1, -1):
                    xs, ys = [0.0], [float(y0)]
                    h = 0.02 * direction
                    for _ in range(160):
                        xk, yk = xs[-1], ys[-1]
                        try:
                            k1 = f_num(xk, yk)
                            k2 = f_num(xk + h / 2, yk + h / 2 * k1)
                            k3 = f_num(xk + h / 2, yk + h / 2 * k2)
                            k4 = f_num(xk + h, yk + h * k3)
                            yn = yk + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
                        except (ZeroDivisionError, OverflowError, ValueError):
                            break
                        if not math.isfinite(float(yn)) or abs(yn) > 6:
                            break
                        xs.append(xk + h)
                        ys.append(float(yn))
                    if direction < 0:
                        xs, ys = xs[::-1], ys[::-1]
                    curves.append({"x": [round(v, 5) for v in xs], "y": [round(v, 5) for v in ys]})
            return {"type": "field", "xlabel": "x", "ylabel": "y", "xrange": [-3.3, 3.3], "yrange": [-3.3, 3.3],
                    "arrows": arrows, "normalize": True, "curves": curves, "aria": T("Champ de pentes")}

        res.pod(T("Champ de pentes"), plot, budget=8, primary=True)
        res.add(T("Lecture"), note(T("En chaque point, le segment a pour pente f(x, y) ; les courbes sont des solutions "
                                     "approchées (méthode de Runge-Kutta).")))
        return True
    comps = _field(m.group("f").strip())
    if not comps or len(comps) != 2:
        raise ParseError(T("Un champ du plan est attendu, par ex. « champ de vecteurs (y, -x) »."))
    P, Q = comps
    if not (P.free_symbols | Q.free_symbols) <= {X, Y}:
        raise ParseError(T("Les composantes doivent dépendre de x et y."))
    res.interpretation(rf"\vec F(x, y) = \left({tex(P)},\ {tex(Q)}\right)", f"F = ({txt(P)}, {txt(Q)})")
    res.pod(T("Champ de vecteurs"), lambda: {"type": "field", "xlabel": "x", "ylabel": "y", "xrange": [-3.4, 3.4],
                                             "yrange": [-3.4, 3.4], "arrows": _field_grid(P, Q, X, Y, R=3, n=13),
                                             "aria": T("Champ de vecteurs")}, budget=6, primary=True)
    div = sp.simplify(sp.diff(P, X) + sp.diff(Q, Y))
    rot = sp.simplify(sp.diff(Q, X) - sp.diff(P, Y))
    res.add(T("Divergence et rotationnel"), [item(latex=rf"\nabla \cdot \vec F = {tex(div)}", text=f"div F = {txt(div)}"),
                                             item(latex=rf"\frac{{\partial Q}}{{\partial x}} - \frac{{\partial P}}{{\partial y}} = {tex(rot)}",
                                                  text=f"rot F = {txt(rot)}")])
    if rot == 0:
        def potential():
            phi = sp.integrate(P, X)
            phi += sp.integrate(sp.simplify(Q - sp.diff(phi, Y)), Y)
            return [item(latex=rf"\varphi(x, y) = {tex(sp.simplify(phi))} + C", text=f"φ = {txt(sp.simplify(phi))} + C"),
                    note(T("Le rotationnel est nul : le champ dérive d'un potentiel (sur un domaine simplement connexe)."))]
        res.pod(T("Potentiel"), potential, budget=6)
    return True


def handle_parametric_surface(q, res):
    m = re.match(r"^(?:tracer\s+|plot\s+|dessiner\s+|draw\s+)?(?:la\s+|une\s+|the\s+|a\s+)?(?:surface\s+param[eé]tr[eé]e|"
                 r"parametric\s+surface|surface\s+param[eé]trique|(?:parametric\s+)?plot3d)\s*(?:de\s+|of\s+)?(?P<f>\(.+\))"
                 r"(?P<r>.*)$", q, re.I)
    if not m:
        return False
    comps = _field(m.group("f"))
    if not comps or len(comps) != 3:
        raise ParseError(T("Trois composantes (x(u,v), y(u,v), z(u,v)) sont attendues."))
    syms = sorted(set().union(*(c.free_symbols for c in comps)), key=str)
    if len(syms) != 2:
        raise ParseError(T("Deux paramètres sont attendus, par ex. u et v."))
    u, v = syms
    ranges = {str(u): (0, 2 * sp.pi), str(v): (0, sp.pi)}
    if str(u) in ("s", "t") or str(v) in ("s", "t"):
        ranges = {str(u): (-2, 2), str(v): (-2, 2)}
    for mm in re.finditer(r"\b([a-z])\s*(?:=|∈|in|dans|de|from)\s*\[?\s*([^,\]]+?)\s*(?:,|\.\.|à|to)\s*([^,\]]+?)\s*\]?(?=\s*(?:,|et|and|$))",
                          m.group("r"), re.I):
        if mm.group(1) in ranges:
            ranges[mm.group(1)] = (parse_math(mm.group(2)), parse_math(mm.group(3)))
    res.interpretation(rf"\left({', '.join(tex(c) for c in comps)}\right),\quad " +
                       rf"{tex(u)} \in \left[{tex(ranges[str(u)][0])}, {tex(ranges[str(u)][1])}\right],\ "
                       rf"{tex(v)} \in \left[{tex(ranges[str(v)][0])}, {tex(ranges[str(v)][1])}\right]",
                       f"({', '.join(txt(c) for c in comps)})")
    res.pod(T("Surface 3D"), lambda: plotting.parametric_surface(u, v, comps, ranges[str(u)], ranges[str(v)]), budget=8,
            primary=True)
    return True


# ================================================================== graphs of functions, level curves

_PLOT = (r"(?:plot|graph|draw|sketch|trace[rz]?|dessine[rz]?|repr[eé]sente[rz]?|courbe|graphe|graphique)"
         r"(?:\s+(?:the\s+)?(?:graph|curve|function|region|la\s+courbe(?:\s+repr[eé]sentative)?|le\s+graphe|la\s+fonction|la\s+r[eé]gion))?")


_3D = r"\s+(?:en|in)\s+3\s*-?d\b|\s+3\s*-?d\b|\s+en\s+trois\s+dimensions|\s+in\s+three\s+dimensions"


def handle_plot(q, res):
    m3 = _lead_cmd(q, r"plot\s*3d|plot\s+3-?d|3-?d\s+plot|surface(?:\s+3d)?|trac[eé]r?\s+(?:en\s+)?3d|graphe?\s+3d")
    m = m3 or _cmd(q, _PLOT)
    if not m:
        return False
    if not m3 and re.match(r"^\s*trace\b", q, re.I) and re.search(r"[\[{]\s*[\[{]", m.group(1)):
        return False  # « trace de [[1,2],[3,4]] » : la trace d'une matrice
    text, n3 = re.subn(_3D, "", m.group(1), flags=re.I)
    want3d = bool(m3) or n3 > 0
    text = re.sub(r"^z\s*=\s*", "", text.strip())
    rest, var_name, lo, hi = extract_range(text)
    parts = split_top(rest, (",", " and ", " et ", ";"))
    rels = [split_relation(p) for p in parts]
    if rels and all(r and r[1] in ("<", ">", "<=", ">=") for r in rels):
        # « tracer y > x^2 »: the region of the plane where the inequalities hold, as g > 0
        gs = []
        for r in rels:
            lhs, rhs = parse_math(r[0]), parse_math(r[2])
            gs.append((tex(make_relation(parse_display(r[0]), r[1], parse_display(r[2]))), lhs - rhs if r[1] in (">", ">=") else rhs - lhs))
        free = set().union(*(g.free_symbols for _, g in gs))
        if len(free) == 2 and not want3d:
            xs, ys = sorted(free, key=lambda s_: (_VAR_ORDER.index(s_.name) if s_.name in _VAR_ORDER else 99, s_.name))
            res.interpretation(r",\quad ".join(lbl for lbl, _ in gs), rest)
            win = _implicit_window(gs, xs, ys, lo, hi)
            res.pod(T("Région"), lambda: plotting.grid_plot(xs, ys, gs, "region", win, win), budget=8, primary=True)
            return True
    if any(r and r[1] in ("=", "==") for r in rels):
        exprs = []
        for p, r in zip(parts, rels):
            if r:
                exprs.append((tex(make_relation(parse_math(r[0]), "=", parse_math(r[2]))),
                              parse_math(r[0]) - parse_math(r[2])))
            else:
                exprs.append((tex(parse_math(p)), parse_math(p)))
        free = set().union(*(e.free_symbols for _, e in exprs))
        explicit = all(r and r[1] in ("=", "==") and re.fullmatch(r"y|[fgh]\(x\)", r[0].strip())
                       and Symbol("y") not in parse_math(r[2]).free_symbols for r in rels)
        if len(free) == 2 and not explicit:
            xs, ys = sorted(free, key=lambda s: s.name)
            res.interpretation(r",\quad ".join(lbl for lbl, _ in exprs), rest)
            win = _implicit_window(exprs, xs, ys, lo, hi)
            res.pod(T("Tracé implicite"), lambda: plotting.grid_plot(xs, ys, exprs, "implicit", win, win),
                    budget=8, primary=True)
            return True
        # y = f(x): plot right-hand sides
        exprs = [(lbl, parse_math(r[2]) if r and r[0].strip() in ("y", "f(x)") else e)
                 for (lbl, e), r in zip(exprs, rels)]
    else:
        exprs = [(tex(parse_display(p)), parse_math(p)) for p in parts]
    free = set().union(*(e.free_symbols for _, e in exprs))
    res.interpretation(r",\quad ".join(lbl for lbl, _ in exprs), rest)
    if len(free) >= 2:
        xs, ys = sorted(free, key=lambda s: s.name)[:2]
        win = (parse_math(lo), parse_math(hi)) if lo else (-4, 4)
        w = (float(win[0]), float(win[1]))
        res.pod(T("Surface 3D"), lambda: plotting.surface_plot(xs, ys, exprs[0][1], w, w), budget=8, primary=True)
        res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(xs, ys, exprs[0][1], "density", w, w), budget=8)
        return True
    if want3d:
        raise ParseError(T("Un tracé 3D demande une fonction de deux variables, par ex. « tracer x^2 + y^2 en 3D »."))
    x = Symbol(var_name) if var_name else (next(iter(free)) if free else Symbol("x"))
    xr = (float(parse_math(lo)), float(parse_math(hi))) if lo else None
    if xr is None:
        hints = []
        for _, e in exprs:
            try:
                with time_limit(2):
                    hints += [r for r in sp.solve(e, x) if r.is_real]
            except Exception:
                pass
        xr = plotting.default_xrange(x, [e for _, e in exprs], hints)
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, exprs, xrange=xr), budget=8, primary=True)
    return True


def _contour_plot(q, low, res):
    m = (re.match(r"^(?:trace[rz]?\s+|tracer\s+|dessine[rz]?\s+)?(?:les\s+)?(?:courbes|lignes)\s+de\s+niveau\s+(?:de\s+|d'\s*|du\s+)?(?:la\s+fonction\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:plot\s+|draw\s+)?(?:the\s+)?(?:contour\s+plot|contour\s+lines|contours|level\s+curves|level\s+sets)\s+(?:of\s+)?(?:the\s+function\s+)?(.+)$", q, re.I))
    if not m:
        return False
    rest, var_name, lo, hi = extract_range(m.group(1).strip())
    rest = re.sub(r"^(?:f\s*\(\s*x\s*,\s*y\s*\)|z)\s*=\s*", "", rest)
    f = parse_math(rest)
    free = sorted(f.free_symbols, key=lambda s_: (_VAR_ORDER.index(s_.name) if s_.name in _VAR_ORDER else 99, s_.name))
    if len(free) != 2:
        raise ParseError(T("Les courbes de niveau demandent une fonction de deux variables, par ex. « courbes de niveau de x^2 - y^2 »."))
    xs, ys = free
    w = (float(parse_math(lo)), float(parse_math(hi))) if lo else (-3.0, 3.0)
    res.interpretation(tex(parse_display(rest)), rest)
    res.pod(T("Courbes de niveau"), lambda: plotting.grid_plot(xs, ys, f, "contour", w, w), budget=8, primary=True)
    res.add(T("Lecture"), note(T("Chaque courbe relie les points où %(f)s prend la même valeur ; l'échelle sous le tracé donne cette valeur "
                                 "d'après la couleur.", f=txt(f))))
    return True
