"""Studying a function: domain, zeros, sign, extrema, variations, asymptotes, tangent, inverse, user-defined functions
« f(x) = … ».
"""

from __future__ import annotations

import re

import sympy as sp
from sympy import Eq, Integral, S, Symbol, oo

from .. import plotting
from .. import steps as st
from ..steps.core import transpose_array
from ..i18n import T, pick
from ..parsing import ParseError, make_relation, parse_math, pick_var, split_relation, split_top
from .common import (_bounds, colon, eq_item, extract_range, _function_text, is_simple_number, item, LEAD, _lead_cmd,
                     _named, note, _number_list, _one_var, parse_display, _set_text, tex, time_limit, Timeout, txt)
from .generic import _periodic_pieces, _set_items
from .calculus import handle_derivative, _promote
from .multivariable import _critical_items


# ================================================================== studying a function

_AT = r"(?:en|at|au\s+point(?:\s+d['’]abscisse)?|where|pour|when|quand)"


def handle_function_study(q, res):
    m = re.match(r"^" + LEAD + r"(?:[eé]quation\s+(?:de\s+la\s+|of\s+the\s+)?)?(?:tangente|tangent(?:\s+line)?)\s+"
                 r"(.+?)\s+" + _AT + r"\s+(?:([a-z])\s*=\s*)?(.+)$", q, re.I)
    if m:
        return _tangent_pods(_function_text(m.group(1)), m.group(2), m.group(3), res)
    for kind, pat in (("inflection", r"points?\s+d['’]\s*inflexion|inflection\s+points?|inflexion\s+points?|"
                                     r"points?\s+of\s+inflection"),
                      ("asymptotes", r"asymptotes?"),
                      ("arc", r"longueur\s+d['’]\s*arc|arc\s+length|longueur\s+de\s+(?:la\s+)?courbe|"
                              r"length\s+of\s+(?:the\s+)?curve"),
                      ("domain", r"domaine(?:\s+de\s+d[eé]finition)?|ensemble\s+de\s+d[eé]finition|"
                                 r"domain(?:\s+of\s+definition)?"),
                      ("range", r"ensemble\s+image|image|range")):
        m = _lead_cmd(q, pat)
        if not m:
            continue
        if kind == "arc":
            return _arc_length_pods(m.group(1), res)
        text = _function_text(m.group(1))
        f = parse_math(text)
        if not isinstance(f, sp.Expr) or len(f.free_symbols) != 1:
            raise ParseError(T("Une fonction d'une variable est attendue."))
        x = next(iter(f.free_symbols))
        res.interpretation(tex(parse_display(text)), text)
        if kind == "inflection":
            res.pod(T("Points d'inflexion"), lambda: _inflection_items(f, x), budget=8, primary=True)
            res.pod(T("Dérivée seconde"), lambda: item(latex=rf"f''({tex(x)}) = {tex(sp.simplify(sp.diff(f, x, 2)))}",
                                                         text=txt(sp.simplify(sp.diff(f, x, 2)))))
        elif kind == "asymptotes":
            res.pod(T("Asymptotes"), lambda: _asymptote_items(f, x), budget=10, primary=True)
        elif kind == "domain":
            res.pod(T("Domaine"), lambda: _set_items(sp.calculus.util.continuous_domain(f, x, S.Reals), x),
                    budget=6, primary=True)
            res.pod(T("Image"), lambda: _set_items(sp.calculus.util.function_range(f, x, S.Reals), Symbol("y")),
                    budget=6)
        else:
            res.pod(T("Image"), lambda: _set_items(sp.calculus.util.function_range(f, x, S.Reals), Symbol("y")),
                    budget=8, primary=True)
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(text)), f)]), budget=4)
        return True
    return False


def _tangent_pods(text, var_name, at_text, res):
    f = parse_math(text)
    x = Symbol(var_name) if var_name else pick_var(f)
    a = parse_math(at_text)
    if not (getattr(a, "is_number", False) and a.is_real):
        raise ParseError(T("Le point doit être un nombre réel."))
    fa, d = sp.simplify(f.subs(x, a)), sp.simplify(sp.diff(f, x).subs(x, a))
    res.interpretation(rf"\text{{{T('tangente')}}}\; y = {tex(parse_display(text))}\;\; ({tex(x)} = {tex(a)})",
                       f"{T('tangente')}{colon()}y = {text}, {x} = {a}")
    if not (fa.is_finite and d.is_finite) or fa.has(sp.zoo, sp.nan) or d.has(sp.zoo, sp.nan):
        res.add(T("Résultat"), note(T("La fonction n'est pas dérivable en ce point.")), primary=True)
        return True
    line = sp.expand(d * (x - a) + fa)
    pod = res.add(T("Résultat"), item(latex=rf"y = {tex(line)}", text=f"y = {txt(line)}"), primary=True)
    res.attach_steps(pod, lambda: st.tangent_steps(f, x, a))
    res.add(T("Pente"), eq_item(rf"f'({tex(a)})", d, label=f"f'({txt(a)})"))
    lo, hi = float(a) - 3, float(a) + 3
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(text)), f), (rf"\text{{{T('tangente')}}}", line)],
                                                   xrange=(lo, hi), points=[(float(a), float(fa), "")]), budget=4)
    return True


def _sign_changes(g, x, c):
    eps = sp.Rational(1, 10**4) * max(1, abs(float(c)))
    left, right = sp.N(g.subs(x, c - eps)), sp.N(g.subs(x, c + eps))
    return left.is_real and right.is_real and left * right < 0


def _inflection_items(f, x):
    f2 = sp.simplify(sp.diff(f, x, 2))
    sol = sp.solveset(f2, x, S.Reals)
    if isinstance(sol, sp.FiniteSet):
        pts = []
        for c in sorted(sol, key=lambda v: float(v))[:20]:
            fc = sp.simplify(f.subs(x, c))
            if fc.is_finite and _sign_changes(f2, x, c):
                pts.append(item(latex=rf"\left({tex(c)},\; {tex(fc)}\right)", text=f"({txt(c)}, {txt(fc)})"))
        return pts or note(T("Aucun point d'inflexion."))
    if sol == S.EmptySet:
        return note(T("Aucun point d'inflexion."))
    pieces = _periodic_pieces(sol)
    if pieces:
        kept = [(a, b) for a, b in pieces if _sign_changes(f2, x, b)]
        if not kept:
            return note(T("Aucun point d'inflexion."))
        n = Symbol("n")
        return [item(latex=rf"{tex(x)} = {tex(a * n + b)}", text=f"{x} = {txt(a * n + b)}", caption="n ∈ ℤ")
                for a, b in kept]
    return item(latex=rf"f''({tex(x)}) = 0 \iff {tex(x)} \in {tex(sol)}", text=f"{x} ∈ {txt(sol)}")


def _asymptote_items(f, x):
    out = []
    try:
        from sympy.calculus.singularities import singularities
        sing = singularities(f, x, S.Reals)
    except Exception:
        sing = S.EmptySet
    if isinstance(sing, sp.FiniteSet):
        for c in sorted(sing, key=lambda v: float(v))[:20]:
            lims = [sp.limit(f, x, c, d) for d in ("-", "+")]
            if any(v in (oo, -oo) for v in lims):
                out.append(item(latex=rf"{tex(x)} = {tex(c)}", text=f"{x} = {txt(c)}", caption=T("verticale")))
    found = {}
    for side, inf in (("+", oo), ("-", -oo)):
        L = sp.limit(f, x, inf)
        if L.is_finite:
            found[side] = ("h", L, None)
        elif L in (oo, -oo):
            a = sp.limit(f / x, x, inf)
            if a.is_finite and a != 0:
                b = sp.limit(f - a * x, x, inf)
                if b.is_finite:
                    found[side] = ("o", a, b)
    sides = {"+": r"+\infty", "-": r"-\infty"}
    if "+" in found and "-" in found and found["+"] == found["-"]:
        found = {"±": found["+"]}
        sides["±"] = r"\pm\infty"
    for side, (kind, a, b) in found.items():
        line = a if kind == "h" else sp.expand(a * x + b)
        out.append(item(latex=rf"y = {tex(line)} \quad ({tex(x)} \to {sides[side]})",
                        text=f"y = {txt(line)} ({x} → {side}∞)",
                        caption=T("horizontale") if kind == "h" else T("oblique")))
    return out or note(T("Aucune asymptote."))


def _arc_length_pods(text, res):
    body, var_name, lo, hi = extract_range(text)
    if not lo:
        raise ParseError(T("Précisez l'intervalle, par ex. « longueur d'arc de x^2 de 0 à 1 »."))
    body = _function_text(body)
    f = parse_math(body)
    x = Symbol(var_name) if var_name else pick_var(f)
    a, b = parse_math(lo), parse_math(hi)
    integrand = sp.sqrt(1 + sp.diff(f, x) ** 2)
    res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} \sqrt{{1 + \left({tex(sp.diff(f, x))}\right)^{{2}}}}\, d{tex(x)}",
                       f"∫ sqrt(1 + ({txt(sp.diff(f, x))})^2) d{x}, {x} ∈ [{txt(a)}, {txt(b)}]")

    def compute():
        exact = None
        xr = sp.Dummy(x.name, real=True)
        try:
            with time_limit(2):
                g = sp.simplify(integrand.subs(x, xr))
        except Timeout:
            g = integrand.subs(x, xr)
        try:
            with time_limit(6):
                exact = sp.simplify(sp.integrate(g, (xr, a, b)))
            if exact.has(Integral):
                exact = None
        except Timeout:
            exact = None
        num = sp.Integral(integrand, (x, a, b)).evalf(12)
        if exact is not None:
            return eq_item(Symbol("L"), exact)
        return item(latex=rf"L \approx {tex(num)}", text=f"L ≈ {num}")

    res.pod(T("Longueur d'arc"), compute, budget=10, primary=True)
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(body)), f)], xrange=(float(a), float(b))),
            budget=4)
    return True


# ================================================================== function definitions « f(x) = …, f(3) »

_FDEF = re.compile(r"^\s*([a-zA-Z])\s*(?:\(\s*([a-z])\s*\)|_\{?([a-z])\}?)\s*=\s*(.+?)\s*$")
_FQUERY_LEAD = re.compile(r"^(?:(?:calcule[rz]?|compute|find|evaluate|[eé]value[rz]?|donne[rz]?|d[eé]termine[rz]?|"
                          r"que\s+vaut|what\s+is|quelle\s+est\s+la\s+valeur\s+de)\s+)", re.I)
_COMPOSE = re.compile(r"^([a-zA-Z])\s*(?:∘|°|\bo\b)\s*([a-zA-Z])$")


def _definitions(parts):
    """Leading « f(x) = … » parts -> ({name: (var, expr, rhs text)}, remaining parts)."""
    defs = {}
    k = 0
    while k < len(parts):
        m = _FDEF.match(parts[k])
        if not m:
            break
        name, var, rhs = m.group(1), m.group(2) or m.group(3), m.group(4)
        if name == var or re.search(rf"(?<![A-Za-z_]){name}\s*\(", rhs):
            break
        x = Symbol(var)
        expr = parse_math(rhs, exclude={var})
        if not isinstance(expr, sp.Expr) or isinstance(expr, sp.MatrixBase):
            break
        defs[name] = (x, expr, rhs)
        k += 1
    return defs, parts[k:]


def _def_latex(name, x, rhs):
    return rf"{name}({tex(x)}) = {tex(parse_display(rhs, exclude={x.name}))}"


def handle_function_definition(q, res):
    body = re.sub(r"^(?:soit|soient|let|on\s+pose|posons|si|if|given)\s+", "", q, flags=re.I)
    mc = re.match(r"^(?:la\s+|the\s+)?(?:compos[eé]e?s?|composition)\s+(?:de\s+|des\s+fonctions\s+|of\s+)?(.+)$", body, re.I)
    if mc:
        parts = split_top(mc.group(1), (",", ";", " et ", " and "))
        defs, rest = _definitions(parts)
        if len(defs) != 2 or rest:
            return False
        (f, (x, fe, ft)), (g, (y, ge, gt)) = defs.items()
        res.interpretation(r",\quad ".join(_def_latex(n, v, t) for n, (v, _, t) in defs.items()),
                           ", ".join(f"{n}({v}) = {t}" for n, (v, _, t) in defs.items()))
        rows = []
        for (a, (xa, ea, _)), (b, (xb, eb, _)) in (((f, defs[f]), (g, defs[g])), ((g, defs[g]), (f, defs[f]))):
            c = sp.expand(ea.subs(xa, eb))
            raw = ea.subs(xa, eb)
            lat = rf"({a} \circ {b})({tex(xb)}) = {a}({b}({tex(xb)})) = {tex(raw)}"
            if c != raw:
                lat += f" = {tex(c)}"
            rows.append(item(latex=lat, text=f"({a}∘{b})({xb}) = {txt(raw)}" + (f" = {txt(c)}" if c != raw else "")))
        res.add(T("Composées"), rows, primary=True)
        return True
    parts = split_top(body, (",", ";", " puis ", " then ", " alors "))
    if len(parts) < 2:
        return False
    defs, rest = _definitions(parts)
    if not defs or len(rest) != 1:
        return False
    query = _FQUERY_LEAD.sub("", rest[0].strip()).rstrip("?").strip()
    # u_10 -> u(10); f∘g -> f(g(x))
    query = re.sub(r"(?<![A-Za-z_])([a-zA-Z])_\{?([0-9a-z+\-]+)\}?", lambda m: f"{m.group(1)}({m.group(2)})"
                   if m.group(1) in defs else m.group(0), query)
    mc = _COMPOSE.match(query) or re.fullmatch(r"([a-zA-Z])o([a-zA-Z])", query)
    if mc and mc.group(1) in defs and mc.group(2) in defs:
        x = defs[mc.group(2)][0]
        query = f"{mc.group(1)}({mc.group(2)}({x}))"
    defs_tex = r",\quad ".join(_def_latex(n, v, t) for n, (v, _, t) in defs.items())
    defs_txt = ", ".join(f"{n}({v}) = {t}" for n, (v, _, t) in defs.items())
    # f'(x), f''(x), f'(2), f'
    md = re.fullmatch(r"([a-zA-Z])('+)\s*(?:\(\s*(.+?)\s*\))?", query)
    if md and md.group(1) in defs and not (len(defs) > 1 and md.group(3) and re.search(r"[a-zA-Z]\s*\(", md.group(3))):
        name, n = md.group(1), len(md.group(2))
        x, e, rhs = defs[name]
        arg = md.group(3)
        d_text = f"d^{n}/d{x}^{n} ({rhs})" if n > 1 else f"d/d{x} ({rhs})"
        if arg is None or arg.strip() == x.name:
            res.interpretation(defs_tex + rf"\quad\Rightarrow\quad {name}{chr(39) * n}({tex(x)})", f"{defs_txt} ; {query}")
            before = len(res.pods)
            handle_derivative(d_text, res)
            res.pods[before:] = [p for p in res.pods[before:] if p["title"] != T("Interprétation")]
            return True
        a = parse_math(arg)
        v = sp.simplify(sp.diff(e, x, n).subs(x, a))
        res.interpretation(defs_tex + rf"\quad\Rightarrow\quad {name}{chr(39) * n}({tex(a)})", f"{defs_txt} ; {query}")
        res.add(T("Résultat"), eq_item(Symbol(f"{name}{chr(39) * n}({txt(a)})"), v), primary=True)
        before = len(res.pods)
        handle_derivative(d_text, res)
        res.pods[before:] = [p for p in res.pods[before:] if p["title"] != T("Interprétation")]
        for p in res.pods[before:]:
            p["primary"] = False
        return True
    # any expression in the defined functions: f(3), u(10), f(g(x)), f(2) + g(1), f'(1) + f(1)
    local = {}
    for name, (x, e, _) in defs.items():
        local[name] = sp.Lambda(x, e)
        for k in (1, 2, 3):
            local[f"{name}_d{k}"] = sp.Lambda(x, sp.diff(e, x, k))
    expr_text = re.sub(r"(?<![A-Za-z_])([a-zA-Z])('{1,3})\s*\(", lambda m: f"{m.group(1)}_d{len(m.group(2))}("
                       if m.group(1) in defs else m.group(0), query)
    if not re.search(r"(?<![A-Za-z_])(?:" + "|".join(defs) + r")(?:_d\d)?\s*\(", expr_text):
        return False
    v = parse_math(expr_text, local=local)
    if not isinstance(v, sp.Expr):
        return False
    try:
        q_tex = tex(parse_display(query, local={n: sp.Function(n) for n in defs}))
    except Exception:
        q_tex = rf"\text{{{query}}}"
    res.interpretation(defs_tex + rf"\quad\Rightarrow\quad {q_tex}", f"{defs_txt} ; {query}")
    v_s = sp.simplify(v)
    if sp.count_ops(v_s) <= sp.count_ops(v):
        v = v_s
    res.add(T("Résultat"), item(latex=f"{q_tex} = {tex(v)}" + ("" if not v.is_number or v.is_Rational or not v.is_real
                                                              else rf" \approx {tex(sp.N(v, 12))}"),
                                text=f"{query} = {txt(v)}"), primary=True)
    if v.free_symbols:
        alt = sp.expand(v)
        if alt != v:
            res.add(T("Forme développée"), item(alt))
    else:
        mv = re.fullmatch(r"([a-zA-Z])\s*\(\s*([^()]+?)\s*\)", query)
        a = None
        if mv and mv.group(1) in defs:
            try:
                a = parse_math(mv.group(2))
            except ParseError:
                a = None
        if a is not None and getattr(a, "is_number", False):
            x, e, rhs = defs[mv.group(1)]
            with sp.evaluate(False):
                sub_tex = tex(parse_display(rhs, exclude={x.name}).subs(x, sp.Symbol(f"({tex(a)})" if not a.is_Atom or a < 0
                                                                                    else tex(a))))
            res.add(T("Calcul"), item(latex=f"{q_tex} = {sub_tex} = {tex(v)}", text=f"{query} = {txt(v)}"))
            if not e.free_symbols - {x}:
                lo, hi = sorted([float(a) - 5, float(a) + 5]) if a.is_real else (-5, 5)
                res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(f"{mv.group(1)}({tex(x)})", e)], (lo, hi),
                                                                points=[(float(a), float(v), f"{query} = {txt(v)}")])
                        if v.is_real else None, budget=4)
    return True


# ================================================================== analysis extras

def handle_full_study(q, res):
    m = re.match(r"^(?:[eé]tudier|[eé]tudie|[eé]tude(?:\s+compl[eè]te)?(?:\s+de)?|study|analy[sz]e|analyse\s+de)\s+"
                 r"(?:(?:la|une|the)\s+)?(?:fonction\s+|function\s+)?(?:f\s*:\s*x\s*(?:↦|->|→)\s*)?(.+)$", q, re.I)
    if not m:
        return False
    body = m.group(1)
    f, x, f_text = _one_var(body)
    if not f.free_symbols:
        return False
    handle_variations(f"variations de {f_text}", res)
    for extra in (f"domaine de {f_text}", f"convexité de {f_text}", f"asymptotes de {f_text}"):
        try:
            (handle_function_extras if extra.startswith("convex") else handle_function_study)(extra, res)
        except (ParseError, NotImplementedError, ValueError, TypeError):
            pass
    seen, kept = set(), []
    for p in res.pods:
        if p["title"] in (T("Interprétation"), T("Tracé")) and p["title"] in seen:
            continue
        seen.add(p["title"])
        if p["title"] != T("Tableau de variations"):
            p["primary"] = False
        kept.append(p)
    order = [T("Interprétation"), T("Domaine"), T("Image"), T("Dérivée"), T("Tableau de variations"), T("Sens de variation"),
             T("Dérivée seconde"), T("Convexité"), T("Points d'inflexion"), T("Asymptotes"), T("Tracé")]
    kept.sort(key=lambda p: order.index(p["title"]) if p["title"] in order else len(order))
    res.pods[:] = kept
    return True


def handle_function_extras(q, res):
    x = Symbol("x")
    m = re.match(r"^(?:le\s+|the\s+)?(?:sommet|vertex)\s+(?:de\s+la\s+parabole\s+|of\s+the\s+parabola\s+|de\s+|of\s+|du\s+)(.+)$", q, re.I)
    if m:
        f, x, f_text = _one_var(m.group(1))
        poly = sp.Poly(f, x) if f.is_polynomial(x) else None
        if not poly or poly.degree() != 2:
            raise ParseError(T("Une fonction du second degré est attendue."))
        a, b, c = poly.all_coeffs()
        h = -b / (2 * a)
        k = sp.simplify(f.subs(x, h))
        res.interpretation(f"y = {tex(parse_display(f_text))}", f"y = {f_text}")
        letter = pick("S", "V")
        res.add(T("Sommet"), item(latex=rf"{letter}\left({tex(h)},\ {tex(k)}\right)", text=f"{letter}({h}, {k})"), primary=True)
        res.add(T("Axe de symétrie"), item(Eq(x, h)))
        canon = a * (x - h) ** 2 + k
        res.add(T("Forme canonique"), item(latex=f"y = {tex(canon)}", text=f"y = {txt(canon)}"))
        res.add(T("Extremum"), note(T("Minimum %(k)s atteint en x = %(h)s (a > 0).", k=k, h=h) if a > 0 else
                                    T("Maximum %(k)s atteint en x = %(h)s (a < 0).", k=k, h=h)))
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)], (float(h) - 5, float(h) + 5),
                                                        points=[(float(h), float(k), letter)]), budget=4)
        return True
    m = (re.match(r"^(?:la\s+|the\s+)?(?:parit[eé]|parity)\s+(?:de\s+|of\s+|d['’]\s*)(.+)$", q, re.I)
         or re.match(r"^(?:is\s+)(.+?)\s+(?:an?\s+)?(?:odd|even)(?:\s+function)?$", q, re.I)
         or re.match(r"^(.+?)\s+est[- ]elle\s+(?:une\s+fonction\s+)?(?:paire|impaire)$", q, re.I)
         or re.match(r"^(?:la\s+fonction\s+)?(.+?)\s+est[- ]elle\s+(?:paire|impaire)$", q, re.I))
    if m:
        f, x, f_text = _one_var(m.group(1))
        fm = f.subs(x, -x)
        even, odd = sp.simplify(fm - f) == 0, sp.simplify(fm + f) == 0
        verdict = (T("Fonction paire : f(−x) = f(x).") if even and not odd else T("Fonction impaire : f(−x) = −f(x).") if odd and not even
                   else T("Fonction à la fois paire et impaire (fonction nulle).") if even and odd
                   else T("Ni paire ni impaire."))
        res.interpretation(f"f({tex(x)}) = {tex(parse_display(f_text))}", f_text)
        res.add(T("Parité"), note(verdict), primary=True)
        res.add(T("Calcul"), item(latex=f"f(-{tex(x)}) = {tex(sp.simplify(fm))}", text=f"f(-{x}) = {txt(sp.simplify(fm))}"))
        if not (even or odd):
            ev, od = sp.simplify((f + fm) / 2), sp.simplify((f - fm) / 2)
            res.add(T("Décomposition"), [item(ev, caption=T("partie paire")), item(od, caption=T("partie impaire"))])
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:convexit[eé]|concavit[eé]|concavity|convexity)(?:\s+et\s+(?:points?\s+d['’]\s*)?inflexion)?\s+"
                 r"(?:de\s+|of\s+|d['’]\s*|du\s+)(.+)$", q, re.I)
    if m:
        f, x, f_text = _one_var(m.group(1))
        f2 = sp.simplify(sp.diff(f, x, 2))
        res.interpretation(f"f({tex(x)}) = {tex(parse_display(f_text))}", f_text)
        res.add(T("Dérivée seconde"), item(latex=f"f''({tex(x)}) = {tex(f2)}", text=f"f''({x}) = {txt(f2)}"))
        convex = sp.solve_univariate_inequality(f2 > 0, x, relational=False)
        concave = sp.solve_univariate_inequality(f2 < 0, x, relational=False)
        rows = []
        if convex is not S.EmptySet:
            rows.append(item(latex=rf"{tex(x)} \in {tex(convex)}", text=f"{x} ∈ {_set_text(convex)}", caption=T("convexe (f'' > 0)")))
        if concave is not S.EmptySet:
            rows.append(item(latex=rf"{tex(x)} \in {tex(concave)}", text=f"{x} ∈ {_set_text(concave)}", caption=T("concave (f'' < 0)")))
        res.add(T("Convexité"), rows or note(T("f'' est nulle : la fonction est affine.")), primary=True)
        zeros = sp.solveset(f2, x, S.Reals)
        if isinstance(zeros, sp.FiniteSet):
            infl = [z for z in zeros if sp.simplify(f2.subs(x, z - sp.Rational(1, 10**6)) * f2.subs(x, z + sp.Rational(1, 10**6))) < 0]
            if infl:
                res.add(T("Points d'inflexion"), [item(latex=rf"\left({tex(z)},\ {tex(sp.simplify(f.subs(x, z)))}\right)",
                                                       text=f"({z}, {sp.simplify(f.subs(x, z))})") for z in infl])
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f), ("f''", f2)]), budget=4)
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:p[eé]riode|period)\s+(?:de\s+|of\s+|d['’]\s*|du\s+)(.+)$", q, re.I)
    if m:
        f, x, f_text = _one_var(m.group(1))
        per = sp.periodicity(f, x)
        res.interpretation(tex(parse_display(f_text)), f_text)
        if per is None:
            res.add(T("Période"), note(T("Cette fonction n'est pas périodique.")), primary=True)
        else:
            res.add(T("Période"), item(latex=f"T = {tex(per)}" + ("" if per.is_Rational else rf" \approx {sp.N(per, 8)}"),
                                       text=f"T = {txt(per)}"), primary=True)
            res.add(T("Fréquence"), item(latex=rf"f = \frac{{1}}{{T}} = {tex(sp.simplify(1 / per))}", text=f"f = {txt(sp.simplify(1 / per))}"))
            res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)], (0, float(2 * per))), budget=4)
        return True
    m = re.match(r"^(?:(?:[eé]crire|mettre|write|express)\s+)?(.+?)\s+(?:sous\s+la\s+forme|as|in\s+the\s+form|en)\s+"
                 r"(?:a\s+)?R\s*(cos|sin)\s*\(\s*([a-z])\s*([+-])\s*(?:phi|φ|alpha|α|theta|θ)\s*\)$", q, re.I)
    if m:
        e = parse_math(m.group(1))
        x = Symbol(m.group(3))
        A = sp.simplify(e.coeff(sp.sin(x)))
        B = sp.simplify(e.coeff(sp.cos(x)))
        if sp.simplify(e - A * sp.sin(x) - B * sp.cos(x)) != 0 or not (A.is_number and B.is_number):
            raise ParseError(T("Une expression de la forme a sin(x) + b cos(x) est attendue."))
        R = sp.sqrt(A ** 2 + B ** 2)
        kind, sign = m.group(2).lower(), m.group(4)
        # a sin x + b cos x = R cos(x − φ): cos φ = b/R, sin φ = a/R ; = R sin(x + φ): cos φ = a/R, sin φ = b/R
        if kind == "cos":
            phi = sp.atan2(A, B) if sign == "-" else sp.atan2(-A, B)
        else:
            phi = sp.atan2(B, A) if sign == "+" else sp.atan2(-B, A)
        phi = sp.simplify(phi)
        fn = sp.cos if kind == "cos" else sp.sin
        result = R * fn(x - phi if sign == "-" else x + phi, evaluate=False)
        res.interpretation(tex(parse_display(m.group(1))) + rf" = R \{kind}({tex(x)} {sign} \varphi)", q)
        res.add(T("Résultat"), item(latex=rf"{tex(parse_display(m.group(1)))} = {tex(R)} \{kind}\left({tex(x)} {sign} {tex(phi)}\right)",
                                    text=f"{m.group(1)} = {txt(R)} {kind}({x} {sign} {txt(phi)})"), primary=True)
        res.add(T("Paramètres"), [item(latex=rf"R = \sqrt{{{tex(A)}^2 + {tex(B)}^2}} = {tex(R)}" +
                                         ("" if R.is_Rational else rf" \approx {sp.N(R, 8)}"), text=f"R = {txt(R)}"),
                                    item(latex=rf"\varphi = {tex(phi)}" + ("" if phi.is_Rational else rf" \approx {sp.N(phi, 8)}"),
                                         text=f"φ = {txt(phi)} ≈ {sp.N(phi, 8)}")])
        res.pod(T("Vérification"), lambda: note(T("Identique : l'écart est nul.")) if sp.simplify(sp.expand_trig(result) - e) == 0 else None)
        return True
    return False


# ================================================================== extrema and variations

_EXTREMUM = (r"(?:valeur\s+)?(?P<k>maximum|minimum|max|min|maximale|minimale|maximi[sz]e[rz]?|minimi[sz]e[rz]?|"
             r"optimi[sz]e[rz]?|extr[eé]mums?|extrema|extremum|extr[eé]ma)(?:\s+(?:global|globale|absolu|absolue|"
             r"local|locale|value|valeur))?")
_CONSTRAINT = (r"\s+(?:sous(?:\s+(?:la\s+|les\s+)?contraintes?)?|subject\s+to(?:\s+the\s+constraints?)?|with\s+(?:the\s+)?constraints?|"
               r"s\.\s*t\.|tel(?:le)?s?\s+que|such\s+that|avec\s+(?:la\s+contrainte\s+)?|on\s+the\s+(?:curve|circle|line)|"
               r"sur\s+(?:la\s+courbe|le\s+cercle|la\s+droite))\s*:?\s*")


def handle_extremum(q, res):
    m = re.match(rf"^{LEAD}{_EXTREMUM}\s+(?:de\s+|du\s+|des\s+|of\s+|d['’]\s*)?(?P<body>.+)$", q, re.I)
    if not m:
        return False
    kind = m.group("k").lower()
    want = "max" if kind.startswith("max") else "min" if kind.startswith("min") else "both"
    body = m.group("body").strip()
    nums = _number_list(body)
    if nums:
        v = max(nums) if want == "max" else min(nums)
        res.interpretation(r",\; ".join(tex(n) for n in nums), body)
        if want == "both":
            res.add(T("Résultat"), [_named("min", sp.Min(*nums), False), _named("max", sp.Max(*nums), False)], primary=True)
        else:
            res.add(T("Résultat"), item(v), primary=True)
        return True
    cond = None
    md = re.search(r"\s*,?\s*(?:avec|pour|for|when|where|o[uù]|with|sur)\s+(?P<c>[a-z]\s*(?:>=|<=|>|<|≥|≤)\s*.+)$", body, re.I)
    if md:
        cond, body = md.group("c"), body[:md.start()].strip()
    mc = re.search(_CONSTRAINT, body, re.I)
    if mc:
        return _lagrange_pods(body[:mc.start()], body[mc.end():], want, res)
    fbody, var_name, lo, hi = extract_range(body)
    f_text = _function_text(fbody)
    f = parse_math(f_text)
    if not isinstance(f, sp.Expr):
        return False
    fs = sorted(f.free_symbols, key=str)
    if len(fs) >= 2:
        if lo is not None:
            raise ParseError(T("Un intervalle n'a de sens que pour une fonction d'une variable."))
        V = fs
        res.interpretation(tex(parse_display(f_text)), f_text)
        res.pod(T("Points critiques"), lambda: _critical_items(f, V), budget=10, primary=True)
        res.pod(T("Remarque"), lambda: note(T("Sans contrainte, une fonction de plusieurs variables n'atteint pas toujours "
                                               "un maximum ou un minimum global ; les points critiques sont les candidats.")))
        if len(V) == 2:
            res.pod(T("Surface 3D"), lambda: plotting.surface_plot(V[0], V[1], f), budget=5)
        return True
    if not fs:
        return False
    x = fs[0]
    dom = S.Reals
    if lo is not None:
        a, b = _bounds(lo, hi)
        dom = sp.Interval(a, b)
    if cond:
        rel = split_relation(cond)
        dom = sp.solveset(make_relation(parse_math(rel[0]), rel[1], parse_math(rel[2])), x, S.Reals)
        if not isinstance(dom, (sp.Interval, sp.Union)):
            raise ParseError(T("Intervalle invalide."))
    shown = tex(parse_display(f_text))
    res.interpretation(shown + (rf",\quad {tex(x)} \in {tex(dom)}" if dom != S.Reals else ""), f_text)
    holder = {}

    def where(value):
        sol = sp.solveset(sp.Eq(f, value), x, dom)
        if isinstance(sol, sp.FiniteSet) and len(sol) <= 6:
            return list(sol)
        return None

    def fallback(which):
        """Global extremum from the critical points and the limits at the ends of the domain."""
        crit = set()
        for fac in sp.Mul.make_args(sp.factor(sp.diff(f, x))):
            if not fac.has(x):
                continue
            sol = sp.solveset(fac, x, dom)
            if isinstance(sol, sp.ConditionSet):
                if isinstance(fac, sp.exp) or (fac.is_Pow and (fac.base.is_positive or
                                                               (fac.base == x and dom.is_subset(sp.Interval.open(0, oo))))):
                    continue           # x^x, e^u: never zero
                raise ValueError("no closed form")
            if not isinstance(sol, sp.FiniteSet) and sol != S.EmptySet:
                raise ValueError("no closed form")
            crit |= set(sol)
        if len(crit) > 12:
            raise ValueError("too many critical points")
        cands = [sp.simplify(f.subs(x, c)) for c in crit]
        holder["fb_" + which] = [(c, v_) for c, v_ in zip(crit, cands)]
        ends = []
        for part in (dom.args if isinstance(dom, sp.Union) else [dom]):
            if not isinstance(part, sp.Interval):
                raise ValueError("domain")
            for e_, side in ((part.start, "+"), (part.end, "-")):
                v_ = sp.limit(f, x, e_, side) if e_.is_infinite or (e_ == part.start and part.left_open) or \
                    (e_ == part.end and part.right_open) else sp.simplify(f.subs(x, e_))
                ends.append(v_)
        allv = cands + ends
        if any(v_ in (oo,) for v_ in allv) and which == "max":
            return oo
        if any(v_ in (-oo,) for v_ in allv) and which == "min":
            return -oo
        pick_ = max if which == "max" else min
        return pick_(allv, key=lambda v_: float(sp.N(v_)))

    def glob(which):
        def compute():
            fn = sp.maximum if which == "max" else sp.minimum
            try:
                v = sp.simplify(fn(f, x, dom))
            except (NotImplementedError, ValueError, TypeError):
                v = fallback(which)
            holder[which] = v
            if v in (oo, -oo):
                return note(T("La fonction n'est pas majorée : pas de maximum.") if which == "max" else
                            T("La fonction n'est pas minorée : pas de minimum."))
            pts = where(v)
            if not pts and holder.get("fb_" + which):
                pts = [c for c, v_ in holder["fb_" + which] if sp.simplify(v_ - v) == 0] or None
            if not pts:
                return [eq_item(Symbol("M" if which == "max" else "m"), v),
                        note(T("Cette valeur est une borne qui n'est pas atteinte.") if pts == [] else
                             T("Valeur extrême de la fonction."))]
            out = [eq_item(Symbol("M" if which == "max" else "m"), v)]
            out.append(note(T("Atteint en %(p)s.", p=", ".join(f"{x} = {txt(p)}" for p in pts))))
            holder[which + "_pts"] = [(p, v) for p in pts]
            return out
        return compute

    if want in ("max", "both"):
        res.pod(T("Maximum global"), glob("max"), budget=10, primary=True)
    if want in ("min", "both"):
        res.pod(T("Minimum global"), glob("min"), budget=10, primary=want == "min" or "max" not in holder)
    lpod = res.pod(T("Extremums locaux"), lambda: _critical_items(f, [x]) if dom == S.Reals else _local_on(f, x, dom), budget=8)
    if dom == S.Reals:
        res.attach_steps(lpod, lambda: st.extrema_steps(f, x))
    if want == "both" and holder.get("max") == oo and holder.get("min") == -oo:
        _promote(res, T("Extremums locaux"))         # no global extremum: the local ones are the answer

    def plot():
        pts = [(float(p), float(v), "") for key in ("max_pts", "min_pts") for p, v in holder.get(key, [])
               if p.is_real and v.is_real]
        if lo is not None and a.is_finite and b.is_finite:
            pad = 0.1 * float(b - a)
            xr = (float(a) - pad, float(b) + pad)
        else:
            xr = None
        return plotting.line_plot(x, [(shown, f)], xrange=xr, points=pts or None)

    res.pod(T("Tracé"), plot)
    return True


def _local_on(f, x, dom):
    crit = sp.solveset(sp.diff(f, x), x, dom)
    if not isinstance(crit, sp.FiniteSet):
        return None
    out = []
    for c in sorted(crit, key=lambda v: float(v))[:12]:
        out.append(item(latex=rf"{tex(x)} = {tex(c)},\quad f = {tex(sp.simplify(f.subs(x, c)))}",
                        text=f"{x} = {txt(c)}, f = {txt(sp.simplify(f.subs(x, c)))}", caption=T("point critique")))
    for end in (dom.inf, dom.sup):
        if end.is_finite:
            out.append(item(latex=rf"{tex(x)} = {tex(end)},\quad f = {tex(sp.simplify(f.subs(x, end)))}",
                            text=f"{x} = {txt(end)}, f = {txt(sp.simplify(f.subs(x, end)))}", caption=T("borne")))
    return out or note(T("Aucun point critique réel trouvé."))


def _lagrange_pods(f_text, g_text, want, res):
    f = parse_math(_function_text(f_text))
    cons = []
    for part in split_top(g_text, (",", ";", " et ", " and ")):
        rel = split_relation(part)
        if not rel or rel[1] not in ("=", "=="):
            raise ParseError(T("La contrainte doit être une égalité, par ex. « x + y = 10 »."))
        cons.append(parse_math(rel[0]) - parse_math(rel[2]))
    V = sorted(f.free_symbols.union(*[c.free_symbols for c in cons]), key=str)
    if not 2 <= len(V) <= 4 or len(cons) >= len(V):
        raise ParseError(T("Optimisation sous contrainte : deux à quatre variables et moins de contraintes que de variables."))
    lams = [Symbol("lambda") if len(cons) == 1 else Symbol(f"lambda{i + 1}") for i in range(len(cons))]
    res.interpretation(tex(parse_display(_function_text(f_text))) + r"\quad\text{" + T("sous la contrainte") + "}\\quad " +
                       r",\; ".join(tex(sp.Eq(c, 0)) for c in cons), f"{f_text} | {g_text}")
    eqs = [sp.diff(f, v) - sum(l * sp.diff(c, v) for l, c in zip(lams, cons)) for v in V] + cons
    res.add(T("Système de Lagrange"), [item(latex=rf"\nabla f = \lambda \nabla g" if len(cons) == 1 else
                                            r"\nabla f = \sum_i \lambda_i \nabla g_i", text="∇f = λ ∇g")] +
            [item(sp.Eq(e, 0)) for e in eqs])
    holder = {}

    def candidates():
        sols = sp.solve(eqs, V + lams, dict=True)
        pts = []
        for s in sols:
            if any(s.get(v) is None or s[v].free_symbols or not s[v].is_real for v in V):
                continue
            pt = tuple(sp.simplify(s[v]) for v in V)
            val = sp.simplify(f.subs(dict(zip(V, pt))))
            pts.append((pt, val))
        holder["pts"] = pts
        if not pts:
            return note(T("Aucun point candidat réel."))
        return [item(latex=rf"({', '.join(tex(c) for c in pt)}),\quad f = {tex(val)}" +
                     (rf" \approx {tex(sp.N(val, 10))}" if not is_simple_number(val) else ""),
                     text=f"({', '.join(txt(c) for c in pt)}), f = {txt(val)}") for pt, val in pts]

    res.pod(T("Points candidats"), candidates, budget=12)
    pts = holder.get("pts") or []
    if not pts:
        return True
    bounded = _constraint_bounded(cons, V)

    def best(which):
        def compute():
            pick_ = max if which == "max" else min
            pt, val = pick_(pts, key=lambda p: float(sp.N(p[1])))
            same = [p for p, v in pts if sp.simplify(v - val) == 0]
            out = [item(latex=rf"f = {tex(val)}" + (rf" \approx {tex(sp.N(val, 10))}" if not is_simple_number(val) else ""),
                        text=f"f = {txt(val)}"),
                   note(T("Atteint en %(p)s.", p=" ; ".join("(" + ", ".join(txt(c) for c in p) + ")" for p in same)))]
            if not bounded:
                h = _restricted(f, cons, V)
                if h is not None:
                    fn = sp.maximum if which == "max" else sp.minimum
                    try:
                        glob = fn(h[0], h[1], h[2])
                    except Exception:
                        glob = None
                    if glob in (oo, -oo):
                        return note(T("Pas de maximum : f n'est pas majorée sur la contrainte.") if which == "max" else
                                    T("Pas de minimum : f n'est pas minorée sur la contrainte."))
                    if glob is not None and sp.simplify(glob - val) == 0:
                        return out
                out.append(note(T("La contrainte n'est pas bornée : cette valeur est extrême parmi les candidats, "
                                  "sans garantie d'extremum global.")))
            return out
        return compute

    if want in ("max", "both"):
        res.pod(T("Maximum"), best("max"), budget=8, primary=True)
    if want in ("min", "both"):
        res.pod(T("Minimum"), best("min"), budget=8, primary=want == "min")
    if bounded:
        res.add(T("Remarque"), note(T("La contrainte définit un ensemble fermé borné : f y atteint son maximum et son "
                                      "minimum, parmi les points candidats.")))
    return True


def _constraint_bounded(cons, V):
    """True when the constraint set is a compact quadric like x^2 + y^2 = 1 or an ellipse (one constraint)."""
    if len(cons) != 1:
        return False
    try:
        P = sp.Poly(cons[0], *V)
    except sp.PolynomialError:
        return False
    if P.total_degree() != 2:
        return False
    Q = sp.Matrix(len(V), len(V), lambda i, j: P.coeff_monomial(V[i] * V[j]) if i == j else
                  P.coeff_monomial(V[i] * V[j]) / 2)
    ev = [complex(sp.N(e)).real for e in Q.eigenvals(multiple=True)]
    return all(e > 1e-12 for e in ev) or all(e < -1e-12 for e in ev)


def _restricted(f, cons, V):
    """(h, t, domain): f restricted to a single constraint solved for one variable (two variables only)."""
    if len(cons) != 1 or len(V) != 2:
        return None
    for solve_for, keep in ((V[1], V[0]), (V[0], V[1])):
        sols = sp.solve(cons[0], solve_for)
        if len(sols) == 1:
            h = sp.simplify(f.subs(solve_for, sols[0]))
            return h, keep, sp.calculus.util.continuous_domain(h, keep, S.Reals)
    return None


def _variation_table(f, x):
    """LaTeX array of the variations of f, plus the monotonicity intervals."""
    dom = sp.calculus.util.continuous_domain(f, x, S.Reals)
    df = sp.simplify(sp.diff(f, x))
    if df.is_rational_function(x):
        df = sp.factor(sp.cancel(sp.together(df)))
    crit = sp.solveset(df, x, dom)
    if crit is S.EmptySet:          # FiniteSet() evaluates to EmptySet
        crit = []
    elif not isinstance(crit, sp.FiniteSet) or len(crit) > 8:
        return None
    pieces = list(dom.args) if isinstance(dom, sp.Union) else [dom]
    if not all(isinstance(p, sp.Interval) for p in pieces) or len(pieces) > 4:
        return None
    pts = {-oo, oo}
    for p in pieces:
        pts.update([p.left, p.right])
    pts.update(c for c in crit if c.is_real)
    pts = sorted(pts, key=lambda v: float(v) if v.is_finite else (-1e300 if v == -oo else 1e300))
    # drop ±oo when the domain does not reach it
    if not any(p.left == -oo for p in pieces):
        pts = pts[1:]
    if not any(p.right == oo for p in pieces):
        pts = pts[:-1]
    gaps = []
    inc, dec = [], []
    for a, b in zip(pts, pts[1:]):
        mid = S.Zero if (a == -oo and b == oo) else (b - 1 if a == -oo else a + 1 if b == oo else (a + b) / 2)
        if dom.contains(mid) != True:  # noqa: E712
            gaps.append(None)
            continue
        s_ = sp.sign(sp.N(df.subs(x, mid)))
        gaps.append(s_)
        (inc if s_ > 0 else dec if s_ < 0 else []).append(sp.Interval(a, b, True, True))

    def fmt(v):
        return r"{+\infty}" if v == oo else r"{-\infty}" if v == -oo else tex(v)

    head, srow, frow = [], [], []
    for k, c in enumerate(pts):
        left_in = k > 0 and gaps[k - 1] is not None
        right_in = k < len(gaps) and gaps[k] is not None
        head.append(fmt(c))
        try:
            if not c.is_finite:
                frow.append(fmt(sp.limit(f, x, c)) if (left_in or right_in) else "")
                srow.append("")
            elif dom.contains(c) == True:  # noqa: E712
                frow.append(tex(sp.simplify(f.subs(x, c))))
                srow.append("0" if c in crit else "")
            else:
                vl = fmt(sp.limit(f, x, c, dir="-")) if left_in else ""
                vr = fmt(sp.limit(f, x, c, dir="+")) if right_in else ""
                frow.append(vl + r"\;\|\;" + vr if vl and vr else (vl + r"\;\|" if vl else r"\|\;" + vr))
                srow.append(r"\|")
        except Exception:
            frow.append("")
            srow.append("")
        if k < len(gaps):
            s_ = gaps[k]
            head.append("")
            srow.append("" if s_ is None else "+" if s_ > 0 else "-" if s_ < 0 else "0")
            frow.append("" if s_ is None else r"\nearrow" if s_ > 0 else r"\searrow" if s_ < 0 else r"\rightarrow")
    xl = tex(x)
    rows = [rf"{xl} & " + " & ".join(head), rf"f'({xl}) & " + " & ".join(srow), rf"f({xl}) & " + " & ".join(frow)]
    latex = r"\begin{array}{c|" + "c" * len(head) + "}" + r" \\ \hline ".join(rows) + r"\end{array}"
    return latex, inc, dec, df


def handle_variations(q, res):
    m = re.match(r"^(?:le\s+|the\s+)?(?:tableau\s+de\s+variations?|variations?|sens\s+de\s+variations?|monotonie|"
                 r"monotonicity|intervals?\s+of\s+(?:increase|decrease)(?:\s+and\s+(?:increase|decrease))?|"
                 r"variations?\s+table|table\s+of\s+variations?|sign\s+chart)\s+(?:de\s+|du\s+|of\s+|for\s+|d['’]\s*)?(?P<f>.+)$",
                 q, re.I)
    if not m:
        return False
    f, x, f_text = _one_var(m.group("f"))
    shown = tex(parse_display(f_text))
    res.interpretation(shown, f_text)
    holder = {}

    def table():
        r = _variation_table(f, x)
        if r is None:
            return None
        holder["r"] = r
        return dict(item(latex=r[0], text=T("Tableau de variations de %(f)s", f=f_text)), narrow=transpose_array(r[0]))

    res.pod(T("Tableau de variations"), table, budget=12, primary=True)
    r = holder.get("r")
    if r:
        _, inc, dec, df = r
        out = []
        # « croissante sur I et sur J », not I ∪ J: a function can increase on each piece without increasing on the union
        also = T("et sur")
        if inc:
            out.append(item(latex=r"\text{" + T("croissante sur") + "}\\ " + (r"\ \text{" + also + r"}\ ").join(tex(i) for i in inc),
                            text=T("croissante sur") + " " + f" {also} ".join(_set_text(i) for i in inc)))
        if dec:
            out.append(item(latex=r"\text{" + T("décroissante sur") + "}\\ " + (r"\ \text{" + also + r"}\ ").join(tex(i) for i in dec),
                            text=T("décroissante sur") + " " + f" {also} ".join(_set_text(i) for i in dec)))
        res.add(T("Sens de variation"), out)
        res.add(T("Dérivée"), item(latex=rf"f'({tex(x)}) = {tex(df)}", text=f"f'({x}) = {txt(df)}"))
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(shown, f)]))
    return True
