"""Algebra: simplify, expand, factor, partial fractions, polynomial division and tools, orthogonal polynomials,
trigonometric formulas.
"""

from __future__ import annotations

import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, make_relation, parse_math, pick_var, split_relation, split_top
from .common import (_cmd, colon, eq_item, _function_text, _implicit_window, item, _lead_cmd, note, paren_tex,
                     num_str, parse_display, tex, time_limit, Timeout, txt)
from .generic import alternate_forms, _atan_sum_exact, equation_pods, number_pods
from .everyday import handle_angle_conversion
from .geometry import _points, _points_plot, _pt_texts


# ------------------------------------------------------------------ algebra commands

_TRANSFORMS = [
    (r"factor(?:i[sz]e)?|factoris(?:e|er|ez)", lambda: T("Forme factorisée"), sp.factor),
    (r"expand|d[eé]velopp(?:e|er|ez)", lambda: T("Forme développée"), sp.expand),
    (r"simplif(?:y|ie|ier|iez)|r[eé]duire|r[eé]duis", lambda: T("Forme simplifiée"), lambda e: _simplify(e)),
    (r"partial\s+fractions?(?:\s+decomposition)?|apart|(?:d[eé]compos(?:ition|er|e|ez)\s+en\s+)?[eé]l[eé]ments\s+simples|"
     r"fractions?\s+partielles", lambda: T("Décomposition en éléments simples"), sp.apart),
    (r"together|combine|r[eé]duire\s+au\s+m[eê]me\s+d[eé]nominateur", lambda: T("Même dénominateur"), sp.together),
    (r"trigsimp|simplif(?:y|ier)\s+trig\w*", lambda: T("Simplification trigonométrique"), sp.trigsimp),
    (r"lin[eé]ari(?:ser|se|ze)", lambda: T("Forme linéarisée"), lambda e: _linearize(e)),
    (r"rationalis(?:er|e|ez)|rationali[sz]e(?:\s+the\s+denominator(?:\s+of)?)?|"
     r"rendre\s+rationnel\s+le\s+d[eé]nominateur(?:\s+de)?",
     lambda: T("Dénominateur rationnel"), lambda e: sp.radsimp(e)),
]


def _linearize(e):
    """Products and powers of sines and cosines -> sums of sin(kx), cos(kx)."""
    from sympy.simplify.fu import TR8
    cur = sp.expand(e)
    for _ in range(8):
        nxt = sp.expand(TR8(cur))
        if nxt == cur:
            break
        cur = nxt
    return cur


def _simplify(e):
    """sp.simplify, but a rational function is cancelled even when the count of operations ties."""
    exact = _atan_sum_exact(e) if isinstance(e, sp.Basic) else None
    if exact:
        return exact[0]
    r = sp.simplify(e)
    if isinstance(e, sp.Basic) and r.has(sp.tan, sp.cot, sp.sec, sp.csc, sp.sin, sp.cos) and r != 0:
        try:                                    # tan + cot − sec·csc: in sines and cosines it is 0
            with time_limit(3):
                r2 = sp.simplify(_trig_sides(e))
                r2 = r2 if r2 == 0 else sp.trigsimp(r2)
            if r2 == 0 or sp.count_ops(r2) < sp.count_ops(r):
                r = r2
        except (Timeout, Exception):  # noqa: BLE001
            pass
    gens = sorted(e.free_symbols, key=str)
    if not gens or not e.is_rational_function():
        return r
    try:
        c = sp.cancel(sp.together(e))
        deg = lambda u: sp.Poly(sp.denom(sp.together(u)), *gens).total_degree()
        if deg(c) < deg(r) or (sp.count_ops(c) <= sp.count_ops(r) and sp.denom(c) != sp.denom(sp.together(r))):
            r = c
    except Exception:
        pass
    return r


def handle_transform(q, res):
    for pattern, title, fn in _TRANSFORMS:
        m = _cmd(q, pattern)
        if not m:
            continue
        body = m.group(1)
        e = parse_math(body)
        if fn is sp.factor and e.is_Integer:
            number_pods(e, body, res, primary="factor")
            return True
        if isinstance(e, sp.MatrixBase):
            raise ParseError(T("Cette opération ne s'applique pas aux matrices."))
        res.interpretation(tex(parse_display(body)), body)
        holder = {}

        def compute():
            r = fn(e)
            if fn is sp.expand and r == e:      # cos(a + b), ln(x y): the trigonometric or logarithmic expansion
                r = sp.expand(e, trig=True)
                if r == e:
                    r = sp.expand_log(e, force=True)
            holder["r"] = r
            return item(r)

        pod = res.pod(title(), compute, budget=10, primary=True)
        if pod and fn is sp.expand and holder.get("r") is not None and sp.expand(e) != e:
            res.attach_steps(pod, lambda: st.expand_steps(e))
        elif pod and fn is sp.factor and len(e.free_symbols) == 1:
            res.attach_steps(pod, lambda: st.factor_poly_steps(e, next(iter(e.free_symbols))))
        elif pod and fn is sp.apart and len(e.free_symbols) == 1:
            res.attach_steps(pod, lambda: st.partial_fraction_steps(e, next(iter(e.free_symbols))))
        elif pod and title() == T("Forme simplifiée") and len(e.free_symbols) == 1 and e.is_rational_function():
            res.attach_steps(pod, lambda: st.rational_simplify_steps(e, next(iter(e.free_symbols))))
        if "r" in holder:
            x = pick_var(e)
            if title() == T("Forme simplifiée"):
                res.pod(T("Domaine de validité"), lambda: _validity_note(e, holder["r"]))
            res.pod(T("Formes alternatives"), lambda: alternate_forms(holder["r"], x, exclude=[e]))
        return True
    return False


def _validity_note(e, r):
    """Values excluded by the original expression but not by its simplified form (x ≠ 2)."""
    fs = e.free_symbols
    if len(fs) != 1 or not e.is_rational_function():
        return None
    x = next(iter(fs))
    lost = [v for v in sp.solveset(sp.denom(sp.together(e)), x, S.Reals)
            if not sp.denom(sp.together(r)).subs(x, v) == 0] if isinstance(sp.solveset(sp.denom(sp.together(e)), x, S.Reals),
                                                                           sp.FiniteSet) else []
    if not lost:
        return None
    return item(latex=r",\ ".join(rf"{tex(x)} \neq {tex(v)}" for v in lost),
                text=", ".join(f"{x} ≠ {txt(v)}" for v in lost),
                caption=T("La simplification n'est valable que pour ces valeurs."))


# ================================================================== algebra commands

def handle_algebra_commands(q, res):
    m = _lead_cmd(q, r"division(?:\s+euclidienne)?(?:\s+polynomiale)?|polynomial\s+(?:long\s+)?division|"
                     r"long\s+division|divide|diviser|divise")
    if m:
        parts = split_top(m.group(1), (" par ", " by "))
        if len(parts) == 2:
            return _division_pods(parts[0], parts[1], res)
    m = _lead_cmd(q, r"compl[eé]t(?:er|ez|e)\s+le\s+carr[eé]|complete\s+the\s+square|forme\s+canonique|"
                     r"canonical\s+form|vertex\s+form|(?:mise|mettre)\s+sous\s+forme\s+canonique")
    if m:
        return _complete_square_pods(_function_text(m.group(1)), res)
    m = _lead_cmd(q, r"(?:fonction\s+)?r[eé]ciproque|inverse\s+function|inverse")
    if m and not re.search(r"\bmod(?:ulo)?\b", q, re.I):          # « inverse de 3 modulo 11 » is modular arithmetic
        return _inverse_function_pods(_function_text(m.group(1)), res)
    return False


def _division_pods(a_text, b_text, res):
    a, b = parse_math(a_text), parse_math(b_text)
    if b == 0:
        raise ParseError(T("Division par zéro."))
    if a.is_Integer and b.is_Integer:
        r = a % abs(b)
        qt = (a - r) / b
        res.interpretation(rf"{tex(a)} \div {tex(b)}", f"{a} ÷ {b}")
        qs = f"({qt})" if qt < 0 else f"{qt}"
        res.add(T("Résultat"), item(latex=rf"{tex(a)} = {tex(b)} \times {qs} + {tex(r)}",
                                    text=f"{a} = {b} × {qs} + {r}"), primary=True)
        res.add(T("Quotient"), item(qt))
        res.add(T("Reste"), item(r))
        return True
    if a.is_number and b.is_number:
        number_pods(a / b, f"({a_text})/({b_text})", res)
        return True
    x = pick_var(a + b)
    if not (a.is_polynomial(x) and b.is_polynomial(x)):
        raise ParseError(T("Deux polynômes sont attendus."))
    qt, r = sp.div(a, b, x)
    res.interpretation(rf"\frac{{{tex(parse_display(a_text))}}}{{{tex(parse_display(b_text))}}}",
                       f"({a_text}) / ({b_text})")
    pod = res.add(T("Résultat"), item(latex=rf"{tex(a)} = \left({tex(b)}\right)\left({tex(qt)}\right)"
                                      + ("" if r == 0 else (" - " + tex(-r) if r.could_extract_minus_sign()
                                                            else " + " + tex(r))),
                                text=f"{txt(a)} = ({txt(b)})*({txt(qt)})" + ("" if r == 0 else f" + {txt(r)}")),
            primary=True)
    res.attach_steps(pod, lambda: st.poly_division_steps(a, b, x))
    res.add(T("Quotient"), item(qt))
    res.add(T("Reste"), item(r))
    return True


def _complete_square_pods(text, res):
    f = sp.expand(parse_math(text))
    x = pick_var(f)
    if not (f.is_polynomial(x) and sp.degree(f, x) == 2):
        raise ParseError(T("Un polynôme du second degré est attendu."))
    a, b, c = (f.coeff(x, k) for k in (2, 1, 0))
    h, k = sp.simplify(-b / (2 * a)), sp.simplify(c - b ** 2 / (4 * a))
    sq_tex, sq_txt = rf"\left({tex(x - h)}\right)^{{2}}", f"({txt(x - h)})^2"
    lead_tex = "" if a == 1 else "-" if a == -1 else tex(a)
    lead_txt = "" if a == 1 else "-" if a == -1 else f"{txt(a)}*"
    tail_tex = "" if k == 0 else (" - " + tex(-k) if k.could_extract_minus_sign() else " + " + tex(k))
    tail_txt = "" if k == 0 else (" - " + txt(-k) if k.could_extract_minus_sign() else " + " + txt(k))
    res.interpretation(tex(parse_display(text)), text)
    pod = res.add(T("Forme canonique"), item(latex=lead_tex + sq_tex + tail_tex, text=lead_txt + sq_txt + tail_txt),
                  primary=True)
    res.attach_steps(pod, lambda: st.complete_square_steps(f, x))
    res.add(T("Sommet"), item(latex=rf"\left({tex(h)},\; {tex(k)}\right)", text=f"({txt(h)}, {txt(k)})"))
    return True


def _inverse_function_pods(text, res):
    f = parse_math(text)
    if not isinstance(f, sp.Expr):
        return False
    if not f.free_symbols:
        if f == 0:
            raise ParseError(T("Division par zéro."))
        number_pods(1 / f, f"1/({text})", res)
        return True
    if len(f.free_symbols) != 1:
        raise ParseError(T("Une fonction d'une variable est attendue."))
    x = next(iter(f.free_symbols))
    y = sp.Dummy("y")
    res.interpretation(rf"f({tex(x)}) = {tex(parse_display(text))}", f"f({x}) = {text}")

    def real_branch(g):
        """Keep the branches that take real values (e^(2x) + 1 also gives log(-sqrt(x - 1)))."""
        for t in (-2, -0.5, 0.5, 1.5, 3):
            try:
                v = sp.N(f.subs(x, t))
                w = sp.N(g.subs(x, v)) if v.is_real else None
            except Exception:
                continue
            if w is not None and w.is_real:
                return True
        return False

    def compute():
        xr, yr = Symbol(x.name, real=True), sp.Dummy("y", real=True)
        try:       # real unknowns: x^3 + 1 gives only the real cube root
            sols = [sp.simplify(s.subs(yr, x)) for s in sp.solve(sp.Eq(f.subs(x, xr), yr), xr) if not s.has(sp.I)]
            sols = [s.subs(xr, x) for s in sols]
        except NotImplementedError:
            sols = []
        if not sols:
            sols = [sp.simplify(s.subs(y, x)) for s in sp.solve(sp.Eq(f, y), x)]
            sols = [s for s in sols if real_branch(s)] or sols
        if not sols:
            return note(T("Pas de réciproque trouvée."))
        out = [item(latex=rf"f^{{-1}}({tex(x)}) = {tex(s)}", text=f"f^-1({x}) = {txt(s)}") for s in sols[:6]]
        if len(sols) > 1:
            out.append(note(T("f n'est pas injective sur ℝ : chaque expression est la réciproque sur un intervalle "
                              "où f est monotone.")))
        return out

    res.pod(T("Fonction réciproque"), compute, budget=8, primary=True)

    def plot():
        sols = [s.subs(y, x) for s in sp.solve(sp.Eq(f, y), x)]
        if not sols:
            return None
        def positive_at_2(g):
            v = sp.N(g.subs(x, 2))
            return v.is_real and v > 0
        g = next((g for g in sols if positive_at_2(g)), sols[0])
        # a square window, so that the two graphs are mirror images across y = x
        out = plotting.line_plot(x, [("f", f), ("f^{-1}", g), (rf"y = {tex(x)}", x)], xrange=(-5, 5), yrange=(-5, 5))
        if out:
            out["square"] = True
        return out

    res.pod(T("Tracé"), plot, budget=6)
    return True


# ------------------------------------------------------------------ polynomials

def handle_polynomial_tools(q, res):
    low = q.lower().replace("’", "'")
    # remainder of a division (numbers or polynomials)
    m = (re.match(r"^(?:le\s+)?reste\s+(?:de\s+la\s+division\s+(?:euclidienne\s+)?)?de\s+(.+?)\s+par\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?remainder\s+(?:of|when)\s+(.+?)\s+(?:is\s+)?divided\s+by\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?remainder\s+of\s+(.+?)\s+(?:by|mod)\s+(.+)$", q, re.I)
         # « divided by » between numbers has already become « / » (clean_query)
         or re.match(r"^(?:the\s+)?remainder\s+of\s+(.+?)\s+/\s+(.+)$", q, re.I))
    if m:
        a, b = parse_math(m.group(1)), parse_math(m.group(2))
        if a.is_Integer and b.is_Integer:
            if b == 0:
                raise ParseError(T("Division par zéro."))
            r = a % abs(b)
            res.interpretation(rf"{tex(parse_display(m.group(1)))} \bmod {tex(b)}", f"{m.group(1)} mod {b}")
            res.add(T("Reste"), item(r), primary=True)
            if a.is_Pow or len(str(a)) > 30:
                res.add(T("Méthode"), note(T("Exponentiation modulaire : on réduit modulo %(b)s à chaque multiplication.", b=b)))
            else:
                res.add(T("Division euclidienne"), item(latex=rf"{tex(a)} = {tex(b)} \times {tex((a - r) / b)} + {tex(r)}",
                                                        text=f"{a} = {b} × {(a - r) / b} + {r}"))
            return True
        x = pick_var(a + b)
        if not (a.is_polynomial(x) and b.is_polynomial(x)) or b == 0:
            return False
        qt, r = sp.div(a, b, x)
        res.interpretation(rf"\frac{{{tex(a)}}}{{{tex(b)}}}", f"({m.group(1)}) / ({m.group(2)})")
        res.add(T("Reste"), item(r), primary=True)
        res.add(T("Quotient"), item(qt))
        res.add(T("Division euclidienne"), item(latex=rf"{tex(a)} = \left({tex(b)}\right)\left({tex(qt)}\right)"
                                                      + ("" if r == 0 else " + " + tex(r)),
                                                text=f"{txt(a)} = ({txt(b)})({txt(qt)})" + ("" if r == 0 else f" + {txt(r)}")))
        return True
    # multiplicity of a root
    m = (re.match(r"^(?:la\s+)?multiplicit[eé]\s+de\s+(?:la\s+racine\s+)?(.+?)\s+(?:dans|de|pour|comme\s+racine\s+de)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?multiplicity\s+of\s+(?:the\s+root\s+)?(.+?)\s+(?:in|of|as\s+a\s+root\s+of)\s+(.+)$", q, re.I))
    if m:
        r0, P = parse_math(m.group(1)), parse_math(m.group(2))
        x = pick_var(P)
        if not P.is_polynomial(x):
            raise ParseError(T("Un polynôme est attendu."))
        k, D = 0, P
        while k < 50 and sp.simplify(D.subs(x, r0)) == 0:
            k += 1
            D = sp.diff(D, x)
        res.interpretation(T(r"\text{multiplicité de } %(r)s \text{ dans } %(p)s", r=tex(r0), p=tex(P)),
                           T("multiplicité de %(r)s dans %(p)s", r=r0, p=txt(P)))
        res.add(T("Résultat"), note(T("%(r)s n'est pas racine.", r=r0) if k == 0 else
                                    T("%(r)s est racine simple.", r=r0) if k == 1 else
                                    T("%(r)s est racine d'ordre %(k)s.", r=r0, k=k)), primary=True)
        if k:
            res.add(T("Justification"), item(latex=r",\ ".join([rf"P^{{({j})}}({tex(r0)}) = 0" for j in range(k)]
                                                               + [rf"P^{{({k})}}({tex(r0)}) = {tex(sp.simplify(D.subs(x, r0)))} \neq 0"]),
                                             text=T("les %(k)s premières dérivées s'annulent", k=k)))
            res.add(T("Factorisation"), item(sp.factor(P)))
        return True
    # interpolation
    m = (re.match(r"^(?:le\s+)?(?:polyn[oô]me\s+(?:d'interpolation\s+)?(?:de\s+(?:degr[eé]\s+\d+|lagrange)\s+)?(?:passant\s+par|par)|"
                  r"interpolation\s+(?:de\s+lagrange\s+|polynomiale\s+)?(?:de\s+|des\s+points\s+)?)\s*(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:(?:lagrange\s+)?(?:interpolating\s+|interpolation\s+)?(?:lagrange\s+)?polynomial\s+(?:of\s+degree\s+\d+\s+)?(?:through|passing\s+through|for)|"
                     r"(?:lagrange|polynomial)\s+interpolation\s+(?:of\s+|for\s+|through\s+)?)\s*(.+)$", q, re.I))
    if m:
        pts = _points(m.group(1))
        if not pts or len(pts[0]) != 2 or len(pts) < 2 or len({p[0] for p in pts}) != len(pts):
            raise ParseError(T("Donnez des points d'abscisses distinctes, par ex. « (0,1), (1,3), (2,7) »."))
        x = Symbol("x")
        P = sp.expand(sp.interpolate([(p[0], p[1]) for p in pts], x))
        res.interpretation(T(r"\text{polynôme passant par } %(p)s", p=", ".join(_pt_texts(p)[0] for p in pts)),
                           T("polynôme passant par %(p)s", p=", ".join(_pt_texts(p)[1] for p in pts)))
        res.add(T("Polynôme d'interpolation"), item(latex=f"P(x) = {tex(P)}", text=f"P(x) = {txt(P)}",
                                                    caption=T("degré %(d)s", d=sp.degree(P, x) if P.has(x) else 0)), primary=True)
        if len(pts) <= 4:
            basis = []
            for i, (xi, _yi) in enumerate(pts):
                Li = sp.Mul(*[(x - xj) / (xi - xj) for j, (xj, _) in enumerate(pts) if j != i])
                basis.append(rf"{tex(pts[i][1])}\,{paren_tex(sp.factor(Li))}" if pts[i][1] != 0 else None)
            res.add(T("Forme de Lagrange"), item(latex="P(x) = " + " + ".join(b for b in basis if b), text=txt(P)))
        lo, hi = float(min(p[0] for p in pts)), float(max(p[0] for p in pts))
        pad = max(1.0, (hi - lo) / 4)
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [("P", P)], xrange=(lo - pad, hi + pad),
                                                        points=[(float(p[0]), float(p[1]), _pt_texts(p)[1]) for p in pts]))
        return True
    # sum and product of the roots (Vieta)
    m = (re.match(r"^(?:la\s+)?somme\s+et\s+(?:le\s+)?produit\s+des\s+racines\s+(?:de\s+|du\s+polyn[oô]me\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?sum\s+and\s+(?:the\s+)?product\s+of\s+(?:the\s+)?roots\s+of\s+(.+)$", q, re.I))
    if m:
        t = m.group(1)
        rel = split_relation(t)
        P = sp.expand(parse_math(rel[0]) - parse_math(rel[2])) if rel else sp.expand(parse_math(t))
        x = pick_var(P)
        if not P.is_polynomial(x) or sp.degree(P, x) < 1:
            raise ParseError(T("Un polynôme est attendu."))
        poly = sp.Poly(P, x)
        cs, d = poly.all_coeffs(), poly.degree()
        S_, P_ = sp.simplify(-cs[1] / cs[0]), sp.simplify((-1) ** d * cs[-1] / cs[0])
        res.interpretation(tex(P), txt(P))
        res.add(T("Relations coefficients–racines"), [
            item(latex=rf"\sum x_i = -\frac{{a_{{{d - 1}}}}}{{a_{{{d}}}}} = {tex(S_)}", text=f"{T('somme')} = {txt(S_)}",
                 caption=T("Somme des racines")),
            item(latex=rf"\prod x_i = (-1)^{{{d}}}\frac{{a_0}}{{a_{{{d}}}}} = {tex(P_)}", text=f"{T('produit')} = {txt(P_)}",
                 caption=T("Produit des racines"))], primary=True)
        res.pod(T("Racines"), lambda: [eq_item(x, r) for r in sp.solve(P, x)][:8] or None, budget=5)
        return True
    # degree, leading coefficient
    m = (re.match(r"^(?:le\s+)?degr[eé]\s+(?:de\s+|du\s+polyn[oô]me\s+)(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?degree\s+of\s+(?:the\s+polynomial\s+)?(.+)$", q, re.I))
    if m:
        P = sp.expand(parse_math(m.group(1)))
        syms = sorted(P.free_symbols, key=str)
        if not syms or not P.is_polynomial(*syms):
            raise ParseError(T("Un polynôme est attendu."))
        poly = sp.Poly(P, *syms)
        res.interpretation(tex(P), txt(P))
        res.add(T("Degré"), item(latex=str(poly.total_degree()), text=str(poly.total_degree())), primary=True)
        if len(syms) == 1:
            res.add(T("Coefficient dominant"), item(poly.LC()))
            res.add(T("Coefficients"), item(latex=", ".join(tex(c) for c in poly.all_coeffs()),
                                            text=", ".join(txt(c) for c in poly.all_coeffs()), caption=T("du degré le plus haut au plus bas")))
        return True
    # coefficient of x^k in an expansion
    m = (re.match(r"^(?:le\s+)?(?:coefficient\s+(?:de|du\s+terme\s+en|en)|terme\s+en)\s+(.+?)\s+(?:dans|de)\s+(?:le\s+d[eé]veloppement\s+de\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?coefficient\s+of\s+(.+?)\s+in\s+(?:the\s+expansion\s+of\s+)?(.+)$", q, re.I))
    if m:
        mono, E = parse_math(m.group(1)), sp.expand(parse_math(m.group(2)))
        syms = sorted(E.free_symbols | mono.free_symbols, key=str)
        if not syms or not E.is_polynomial(*syms):
            raise ParseError(T("Un polynôme est attendu."))
        c = sp.Poly(E, *syms).coeff_monomial(mono)
        res.interpretation(T(r"\text{coefficient de } %(m)s \text{ dans } %(e)s", m=tex(mono), e=tex(parse_display(m.group(2)))),
                           T("coefficient de %(m)s dans %(e)s", m=m.group(1), e=m.group(2)))
        res.add(T("Résultat"), item(c), primary=True)
        base = parse_math(m.group(2))
        if base.is_Pow and base.base.is_Add and len(base.base.args) == 2 and base.exp.is_Integer:
            res.add(T("Formule du binôme"), item(latex=r"(a + b)^n = \sum_{k=0}^{n} \binom{n}{k} a^{n-k} b^k",
                                                  text="(a + b)^n = Σ C(n, k) a^(n−k) b^k"))
        return True
    # complex roots
    m = (re.match(r"^(?:les\s+)?racines\s+complexes\s+(?:de\s+|du\s+polyn[oô]me\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?complex\s+(?:roots|zeros|solutions)\s+of\s+(.+)$", q, re.I))
    if m:
        t = m.group(1)
        equation_pods(t if split_relation(t) else f"{t} = 0", res)
        return True
    return False


# ------------------------------------------------------------------ trigonometry

_TRIG_FORMULAS = {
    "duplication": (lambda: T("Formules de duplication"), [
        (r"\sin(2a) = 2\sin a \cos a", "sin(2a) = 2 sin a cos a"),
        (r"\cos(2a) = \cos^2 a - \sin^2 a = 2\cos^2 a - 1 = 1 - 2\sin^2 a", "cos(2a) = cos²a − sin²a = 2cos²a − 1 = 1 − 2sin²a"),
        (r"\tan(2a) = \frac{2\tan a}{1 - \tan^2 a}", "tan(2a) = 2 tan a / (1 − tan²a)")]),
    "addition": (lambda: T("Formules d'addition"), [
        (r"\cos(a + b) = \cos a \cos b - \sin a \sin b", "cos(a + b) = cos a cos b − sin a sin b"),
        (r"\cos(a - b) = \cos a \cos b + \sin a \sin b", "cos(a − b) = cos a cos b + sin a sin b"),
        (r"\sin(a + b) = \sin a \cos b + \cos a \sin b", "sin(a + b) = sin a cos b + cos a sin b"),
        (r"\sin(a - b) = \sin a \cos b - \cos a \sin b", "sin(a − b) = sin a cos b − cos a sin b"),
        (r"\tan(a + b) = \frac{\tan a + \tan b}{1 - \tan a \tan b}", "tan(a + b) = (tan a + tan b)/(1 − tan a tan b)")]),
    "linearisation": (lambda: T("Formules de linéarisation"), [
        (r"\cos^2 a = \frac{1 + \cos 2a}{2}", "cos²a = (1 + cos 2a)/2"), (r"\sin^2 a = \frac{1 - \cos 2a}{2}", "sin²a = (1 − cos 2a)/2"),
        (r"\cos a \cos b = \frac{\cos(a - b) + \cos(a + b)}{2}", "cos a cos b = (cos(a − b) + cos(a + b))/2"),
        (r"\sin a \sin b = \frac{\cos(a - b) - \cos(a + b)}{2}", "sin a sin b = (cos(a − b) − cos(a + b))/2"),
        (r"\sin a \cos b = \frac{\sin(a + b) + \sin(a - b)}{2}", "sin a cos b = (sin(a + b) + sin(a − b))/2")]),
    "pythagore": (lambda: T("Relation fondamentale"), [
        (r"\cos^2 a + \sin^2 a = 1", "cos²a + sin²a = 1"), (r"1 + \tan^2 a = \frac{1}{\cos^2 a}", "1 + tan²a = 1/cos²a")]),
}


def handle_trig_extras(q, res):
    low = q.lower().replace("’", "'")
    m = (re.match(r"^(?:les\s+|la\s+)?formules?\s+(?:de\s+|d'\s*)(duplication|l'angle\s+double|addition|lin[eé]arisation|trigonom[eé]trie)"
                  r"(?:\s+(?:de|du|pour)\s+(sin|cos|tan|sinus|cosinus|tangente))?$", low)
         or re.match(r"^(?:the\s+)?(double[- ]angle|addition|sum|product[- ]to[- ]sum|trig(?:onometric)?|power[- ]reducing|pythagorean\s+trig)"
                     r"\s+(?:formulas?|identit(?:y|ies))(?:\s+(?:for|of)\s+(sin|cos|tan|sine|cosine|tangent))?$", low))
    if m:
        kind = m.group(1)
        key = ("duplication" if re.match(r"dupl|l'angle|double", kind) else "addition" if re.match(r"addi|sum$", kind) else
               "linearisation" if re.match(r"lin|product|power", kind) else "pythagore" if "pythag" in kind else None)
        fn = (m.group(2) or "")[:3]
        keys = [key] if key else list(_TRIG_FORMULAS)
        res.interpretation(T(r"\text{formules de trigonométrie}"), T("formules de trigonométrie"))
        for k_ in keys:
            title, rows = _TRIG_FORMULAS[k_]
            rows = [r for r in rows if not fn or r[1].startswith(fn) or k_ != key] or rows
            res.add(title(), [item(latex=a, text=b) for a, b in rows], primary=k_ == keys[0])
        return True
    m = (re.match(r"^(?:convertir\s+)?(.+?)\s*(?:rad(?:ians?)?)?\s+(?:en|vers)\s+degr[eé]s$", low)
         or re.match(r"^(?:convert\s+)?(.+?)\s*(?:rad(?:ians?)?)?\s+(?:to|in|into)\s+degrees$", low))
    if m and re.search(r"pi|π|\d", m.group(1)) and not re.search(r"°|degr|grad|tour|turn|[a-oq-z]{3,}", m.group(1).replace("pi", "")):
        # a bare angle is taken in radians: same answer as « … rad en degrés »
        return handle_angle_conversion(f"{m.group(1)} rad en degrés", res)
    m = (re.match(r"^(?:le\s+)?cercle\s+trigonom[eé]trique\s+(?:en\s+|pour\s+|avec\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?unit\s+circle\s+(?:at\s+|for\s+)?(.+)$", low))
    if m:
        t = parse_math(m.group(1).replace("π", "pi").replace("°", "*pi/180"))
        if not t.is_number:
            return False
        c, s_ = sp.cos(t), sp.sin(t)
        res.interpretation(rf"\theta = {tex(t)}", f"θ = {m.group(1)}")
        res.add(T("Point du cercle"), item(latex=rf"M = (\cos\theta,\ \sin\theta) = \left({tex(c)},\ {tex(s_)}\right)",
                                           text=f"M = ({txt(c)}, {txt(s_)})"), primary=True)
        rows = [item(latex=rf"\cos\theta = {tex(c)}", text=f"cos θ = {txt(c)}"), item(latex=rf"\sin\theta = {tex(s_)}", text=f"sin θ = {txt(s_)}")]
        if c != 0:
            rows.append(item(latex=rf"\tan\theta = {tex(sp.simplify(s_ / c))}", text=f"tan θ = {txt(sp.simplify(s_ / c))}"))
        res.add(T("Valeurs"), rows)
        res.add(T("En degrés"), item(latex=rf"{tex(sp.nsimplify(t * 180 / sp.pi))}^\circ", text=f"{sp.nsimplify(t * 180 / sp.pi)}°"))
        res.pod(T("Tracé"), lambda: _points_plot([(sp.N(c), sp.N(s_))], segments=[((0, 0), (sp.N(c), sp.N(s_)))], circles=[(0, 0, 1)]))
        return True
    return False


# ================================================================== more algebra

def _two_args(text):
    parts = split_top(text, (" et ", " and ", ";"))
    if len(parts) != 2:
        parts = split_top(text, (",",))
    return parts if len(parts) == 2 else None


def _quadratic_form(text):
    """'x^2 + 2xy + 3y^2' -> (symmetric matrix, variables, expression), or None if not a quadratic form."""
    e = sp.expand(parse_math(text))
    V = sorted(e.free_symbols, key=str)
    if not V or len(V) > 4:
        return None
    P = sp.Poly(e, *V)
    if any(sum(mon) != 2 for mon in P.monoms()):
        return None
    H = sp.hessian(e, V) / 2
    return sp.Matrix(H), V, e


def _sign_word(v):
    return "+" if v > 0 else "-" if v < 0 else "0"


def _quadratic_form_pods(Q, V, e, res, primary="matrix"):
    evs = Q.eigenvals()
    if not all(v.is_real for v in evs):
        raise ParseError(T("Forme quadratique à coefficients réels attendue."))
    pos = sum(k for v, k in evs.items() if sp.N(v) > 1e-12)
    neg = sum(k for v, k in evs.items() if sp.N(v) < -1e-12)
    n = len(V)
    nature = (T("définie positive") if pos == n else T("définie négative") if neg == n else
              T("positive (non définie)") if neg == 0 else T("négative (non définie)") if pos == 0 else T("non définie (indéfinie)"))
    pods = {
        "matrix": (T("Matrice de la forme quadratique"), item(latex=rf"A = {tex(Q)},\quad q(X) = X^T A X", text=txt(Q))),
        "signature": (T("Signature"), item(latex=rf"({pos}, {neg})", text=f"({pos}, {neg})",
                                           caption=T("(nombre de valeurs propres > 0, nombre < 0)"))),
        "nature": (T("Nature"), note(T("La forme est %(n)s.", n=nature))),
    }
    order = [primary] + [k for k in ("matrix", "signature", "nature") if k != primary]
    for k in order:
        res.add(pods[k][0], pods[k][1], primary=k == primary)
    res.add(T("Valeurs propres"), [item(latex=rf"\lambda = {tex(v)}" + (rf"\ (\times {k})" if k > 1 else ""),
                                        text=f"λ = {txt(v)}") for v, k in evs.items()])
    # Gauss reduction from an LDL^T factorisation (when the leading minors do not vanish)
    try:
        L, D = Q.LDLdecomposition(hermitian=False)
        X = sp.Matrix(V)
        forms = [(D[i, i], (L[:, i].T * X)[0]) for i in range(n) if D[i, i] != 0]
        red = sp.Add(*[d * sp.Pow(sp.expand(f), 2, evaluate=False) for d, f in forms], evaluate=False)
        if forms and sp.expand(sum(d * f**2 for d, f in forms) - e) == 0:
            res.add(T("Réduction de Gauss (somme de carrés)"), item(latex=rf"q = {tex(red)}", text=f"q = {txt(red)}"))
    except Exception:
        pass


def handle_algebra_extras(q, res):
    low = q.lower().replace("’", "'").strip()
    # resultant
    m = (re.match(r"^(?:the\s+)?resultant\s+of\s+(.+?)(?:\s+(?:with\s+respect\s+to|in|wrt)\s+([a-z]))?$", q, re.I)
         or re.match(r"^(?:le\s+)?r[eé]sultant\s+(?:de\s+)?(.+?)(?:\s+(?:par\s+rapport\s+[aà]|en)\s+([a-z]))?$", q, re.I))
    if m:
        parts = _two_args(m.group(1))
        if not parts:
            raise ParseError(T("Deux polynômes sont attendus, par ex. « résultant de x^2 - 1 et x - 2 »."))
        A, B = parse_math(parts[0]), parse_math(parts[1])
        x = Symbol(m.group(2)) if m.group(2) else pick_var(A + B)
        r = sp.resultant(A, B, x)
        res.interpretation(rf"\operatorname{{Res}}_{{{tex(x)}}}\left({tex(A)},\ {tex(B)}\right)", f"Res({parts[0]}, {parts[1]})")
        res.add(T("Résultat"), item(sp.factor(r) if r.free_symbols else r), primary=True)
        res.add(T("Signification"), note(T("Le résultant est nul si et seulement si les deux polynômes ont une racine commune "
                                           "(ou si leurs coefficients dominants s'annulent tous les deux).")))
        try:
            pa, pb = sp.Poly(A, x), sp.Poly(B, x)
            if pa.degree() + pb.degree() <= 6:
                Sy = sp.Matrix(sp.polys.subresultants_qq_zz.sylvester(A, B, x))
                res.add(T("Matrice de Sylvester"), item(latex=tex(Sy), text=txt(Sy)))
        except Exception:
            pass
        return True
    # minimal polynomial
    m = (re.match(r"^(?:le\s+)?polyn[oô]me\s+minimal\s+(?:de\s+|d'\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?minimal\s+polynomial\s+(?:of\s+)?(.+)$", q, re.I))
    if m:
        v = parse_math(m.group(1))
        if isinstance(v, sp.MatrixBase):
            if v.rows != v.cols or v.rows > 6:
                raise ParseError(T("Une matrice carrée est attendue."))
            lam = Symbol("lambda")
            cp = sp.factor(v.charpoly(lam).as_expr())
            fl = sp.factor_list(cp)[1]
            # smallest product of the factors (powers ≤ multiplicity) that annihilates v
            from itertools import product as _prod
            best = None
            for ks in _prod(*[range(1, k + 1) for _, k in fl]):
                P = sp.Mul(*[f**k for (f, _), k in zip(fl, ks)])
                poly = sp.Poly(P, lam)
                Mv = sp.zeros(v.rows)
                for c in poly.all_coeffs():
                    Mv = Mv * v + c * sp.eye(v.rows)
                if Mv.is_zero_matrix and (best is None or poly.degree() < sp.degree(best, lam)):
                    best = P
            res.interpretation(tex(v), m.group(1))
            res.add(T("Polynôme minimal"), item(best if best is not None else cp), primary=True)
            res.add(T("Polynôme caractéristique"), item(cp))
            return True
        if not getattr(v, "is_number", False):
            raise ParseError(T("Un nombre algébrique ou une matrice est attendu."))
        x = Symbol("x")
        mp = sp.minimal_polynomial(v, x)
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        res.add(T("Polynôme minimal"), item(latex=rf"{tex(mp)}", text=txt(mp)), primary=True)
        res.add(T("Degré"), item(sp.Integer(sp.degree(mp, x)), ), )
        res.add(T("Vérification"), item(latex=rf"P\left({tex(v)}\right) = 0", text=f"P({m.group(1)}) = 0"))
        roots = sp.Poly(mp, x).nroots(n=12)
        res.add(T("Racines (conjugués)"), [item(latex=tex(r_), text=txt(r_)) for r_ in roots[:8]])
        return True
    # Gröbner basis
    m = (re.match(r"^(?:la\s+)?base\s+de\s+(?:gr[oö]bner|groebner)\s+(?:de\s+|du\s+syst[eè]me\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:gr[oö]bner|groebner)\s+basis\s+(?:of\s+)?(.+)$", q, re.I))
    if m:
        polys = [parse_math(p) for p in split_top(m.group(1), (",", ";", " et ", " and "))]
        gens = sorted(set().union(*[p.free_symbols for p in polys]), key=str)
        if not gens or len(polys) > 6:
            raise ParseError(T("Une liste de polynômes est attendue, par ex. « base de Gröbner de x^2 + y, x y - 1 »."))
        G = sp.groebner(polys, *gens, order="lex")
        res.interpretation(r",\ ".join(tex(p) for p in polys), ", ".join(txt(p) for p in polys))
        res.add(T("Base de Gröbner (ordre lexicographique)"), [item(g) for g in G.exprs], primary=True)
        res.add(T("Ordre des variables"), item(latex=" > ".join(tex(g) for g in gens), text=" > ".join(map(str, gens))))
        if len(gens) <= 3:
            res.pod(T("Solutions du système"), lambda: [item(latex=", ".join(f"{tex(k)} = {tex(v_)}" for k, v_ in s_.items()),
                                                             text=", ".join(f"{k} = {txt(v_)}" for k, v_ in s_.items()))
                                                        for s_ in sp.solve(G.exprs, gens, dict=True)[:12]], budget=6)
        return True
    # discussion according to a parameter
    m = (re.match(r"^(?:r[eé]soudre\s+|discuter\s+)?(.+?=.+?)\s+(?:selon|suivant|en\s+fonction\s+de)\s+(?:les\s+valeurs\s+de\s+)?([a-z])$", q, re.I)
         or re.match(r"^(?:solve\s+|discuss\s+)?(.+?=.+?)\s+(?:depending\s+on|according\s+to|in\s+terms\s+of)\s+(?:the\s+(?:value|parameter)\s+)?([a-z])$",
                     q, re.I))
    if m:
        rel = split_relation(m.group(1))
        if not rel or rel[1] not in ("=", "=="):
            return False
        prm = Symbol(m.group(2))
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
        others = sorted(e.free_symbols - {prm}, key=str)
        if len(others) != 1 or prm not in e.free_symbols:
            raise ParseError(T("Une équation en une inconnue avec un paramètre est attendue."))
        x = others[0]
        if not e.is_polynomial(x) or sp.degree(e, x) > 2:
            raise ParseError(T("Seules les équations de degré 1 ou 2 en l'inconnue sont discutées."))
        res.interpretation(tex(make_relation(parse_display(rel[0]), "=", parse_display(rel[2]))) +
                           rf",\quad \text{{{T('paramètre')}}}\ {tex(prm)}", f"{m.group(1)}, {T('paramètre')} {prm}")
        cases = []
        P = sp.Poly(e, x)
        if P.degree() == 1:
            a, b = P.coeff_monomial(x), P.coeff_monomial(1)
            crit = [c for c in sp.solve(a, prm)]
            cases.append(item(latex=rf"{tex(a)} \neq 0 \;\Rightarrow\; {tex(x)} = {tex(sp.simplify(-b / a))}",
                              text=f"{txt(a)} ≠ 0 ⇒ {x} = {txt(sp.simplify(-b / a))}"))
            for c in crit:
                bc = sp.simplify(b.subs(prm, c))
                verdict = T("tout réel est solution") if bc == 0 else T("aucune solution")
                cases.append(item(latex=rf"{tex(prm)} = {tex(c)} \;\Rightarrow\; {tex(sp.expand(e.subs(prm, c)))} = 0 :\ \text{{{verdict}}}",
                                  text=f"{prm} = {txt(c)} ⇒ {verdict}"))
        else:
            a, b, c0 = P.coeff_monomial(x**2), P.coeff_monomial(x), P.coeff_monomial(1)
            disc = sp.factor(b**2 - 4 * a * c0)
            cases.append(item(latex=rf"\Delta = {tex(disc)}", text=f"Δ = {txt(disc)}", caption=T("discriminant")))
            for c in [c for c in sp.solve(a, prm) if c.is_real]:
                lin = sp.expand(e.subs(prm, c))
                cases.append(item(latex=rf"{tex(prm)} = {tex(c)}:\ {tex(lin)} = 0 \;\Rightarrow\; " +
                                  (", ".join(f"{tex(x)} = {tex(s_)}" for s_ in sp.solve(lin, x)) or r"\emptyset"),
                                  text=f"{prm} = {txt(c)}{colon()}{txt(lin)} = 0"))
            try:
                pos = sp.solveset(disc > 0, prm, S.Reals)
                zero = sp.solveset(sp.Eq(disc, 0), prm, S.Reals)
                negs = sp.solveset(disc < 0, prm, S.Reals)
                cases.append(item(latex=rf"{tex(prm)} \in {tex(pos)}:\ \text{{{T('deux solutions réelles')}}}",
                                  text=f"{prm} ∈ {txt(pos)}{colon()}{T('deux solutions réelles')}"))
                if zero != S.EmptySet:
                    cases.append(item(latex=rf"{tex(prm)} \in {tex(zero)}:\ \text{{{T('une solution double')}}}",
                                      text=f"{prm} ∈ {txt(zero)}{colon()}{T('une solution double')}"))
                if negs != S.EmptySet:
                    cases.append(item(latex=rf"{tex(prm)} \in {tex(negs)}:\ \text{{{T('aucune solution réelle')}}}",
                                      text=f"{prm} ∈ {txt(negs)}{colon()}{T('aucune solution réelle')}"))
            except Exception:
                pass
            sols = sp.solve(e, x)
            cases.append(item(latex=", ".join(f"{tex(x)} = {tex(s_)}" for s_ in sols), text=", ".join(f"{x} = {txt(s_)}" for s_ in sols),
                              caption=T("formules générales (Δ ≥ 0)")))
        res.add(T("Discussion"), cases, primary=True)
        return True
    # locus |z - a| = r, |z - a| = |z - b|
    m = (re.match(r"^(?:le\s+)?(?:lieu|ensemble)\s+(?:des\s+(?:points\s+)?|g[eé]om[eé]trique\s+des\s+)?(?:z|m\(z\))\s+(?:tels?\s+que|v[eé]rifiant)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:locus|set)\s+of\s+(?:points\s+)?z\s+(?:such\s+that|with|satisfying)\s+(.+)$", q, re.I))
    if m:
        rel = split_relation(m.group(1))
        if not rel or rel[1] not in ("=", "=="):
            raise ParseError(T("Une égalité en z est attendue, par ex. |z - 1| = 2."))
        z = Symbol("z")
        x, y = Symbol("x", real=True), Symbol("y", real=True)
        L, R = parse_math(rel[0]), parse_math(rel[2])
        if not (L.has(z) or R.has(z)):
            raise ParseError(T("Une égalité en z est attendue, par ex. |z - 1| = 2."))
        sub = {z: x + sp.I * y}
        Lr, Rr = L.subs(sub), R.subs(sub)
        eq = sp.expand(sp.simplify(Lr**2 - Rr**2)) if (L.has(sp.Abs) or R.has(sp.Abs)) else sp.expand(Lr - Rr)
        if eq.has(sp.I):
            eq = sp.expand(sp.re(eq))
        eq = sp.expand(eq)
        res.interpretation(tex(make_relation(parse_display(rel[0]), "=", parse_display(rel[2]))) + r",\quad z = x + iy",
                           f"{m.group(1)}, z = x + iy")
        res.add(T("Équation cartésienne"), item(latex=rf"{tex(eq)} = 0", text=f"{txt(eq)} = 0"), primary=True)
        P = sp.Poly(eq, x, y)
        a2, b2 = P.coeff_monomial(x**2), P.coeff_monomial(y**2)
        if P.total_degree() == 2 and a2 == b2 and a2 != 0 and not P.coeff_monomial(x * y):
            cx, cy = -P.coeff_monomial(x) / (2 * a2), -P.coeff_monomial(y) / (2 * a2)
            r2 = sp.simplify(cx**2 + cy**2 - P.coeff_monomial(1) / a2)
            if r2.is_positive:
                res.add(T("Nature"), note(T("Cercle de centre %(c)s et de rayon %(r)s.", c=txt(cx + sp.I * cy) if cy else txt(cx),
                                            r=txt(sp.sqrt(r2)))))
        elif P.total_degree() == 1:
            res.add(T("Nature"), note(T("Droite (la médiatrice des deux points).")))
        res.pod(T("Tracé implicite"), lambda: plotting.grid_plot(x, y, [(tex(eq) + " = 0", eq)], "implicit",
                                                                 *(lambda w: (w, w))(_implicit_window([("", eq)], x, y))), budget=6)
        return True
    # number of real solutions / roots
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+(?:solutions?|racines?)\s+(r[eé]elles?\s+)?(?:de\s+(?:l'[eé]quation\s+)?|du\s+polyn[oô]me\s+)?(.+?)$", q, re.I)
         or re.match(r"^combien\s+(?:de\s+solutions?|de\s+racines?)\s+(r[eé]elles?\s+)?(?:a|poss[eè]de|admet)\s+(.+?)\s*\??$", q, re.I)
         or re.match(r"^(?:the\s+)?number\s+of\s+(real\s+)?(?:solutions?|roots?|zeros?)\s+(?:of\s+)?(.+)$", q, re.I)
         or re.match(r"^how\s+many\s+(real\s+)?(?:solutions?|roots?|zeros?)\s+(?:does\s+)?(.+?)(?:\s+have)?\s*\??$", q, re.I))
    if m:
        text = m.group(2)
        rel = split_relation(text)
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2])) if rel else sp.expand(parse_math(text))
        fs = sorted(e.free_symbols, key=str)
        if len(fs) != 1:
            raise ParseError(T("Une équation à une inconnue est attendue."))
        x = fs[0]
        res.interpretation(tex(e) + " = 0", f"{txt(e)} = 0")
        if e.is_polynomial(x):
            P = sp.Poly(e, x)
            nreal = P.count_roots()
            distinct = len(set(sp.real_roots(P)))
            res.add(T("Nombre de solutions réelles"), item(sp.Integer(distinct)), primary=True)
            if distinct != nreal:
                res.add(T("Avec multiplicité"), item(sp.Integer(nreal)))
            res.add(T("Nombre de racines complexes (avec multiplicité)"), item(sp.Integer(P.degree())))
            res.pod(T("Valeurs approchées"), lambda: [item(latex=rf"{tex(x)} \approx {r_:.10g}", text=f"{x} ≈ {r_:.10g}")
                                                      for r_ in sorted({float(v) for v in sp.real_roots(P)})], budget=5)
            if P.degree() == 3:
                a, b, c, d = P.all_coeffs()
                disc = sp.simplify(18 * a * b * c * d - 4 * b**3 * d + b**2 * c**2 - 4 * a * c**3 - 27 * a**2 * d**2)
                res.add(T("Discriminant"), item(latex=rf"\Delta = {tex(disc)}", text=f"Δ = {disc}",
                                                caption=T("Δ > 0 : trois racines réelles distinctes ; Δ < 0 : une seule")))
        else:
            sols = sp.solveset(e, x, S.Reals)
            if isinstance(sols, sp.FiniteSet):
                res.add(T("Nombre de solutions réelles"), item(sp.Integer(len(sols))), primary=True)
                res.add(T("Solutions"), [item(latex=rf"{tex(x)} = {tex(s_)}", text=f"{x} = {txt(s_)}") for s_ in sols])
            else:
                return False
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(e), e)]), budget=4)
        return True
    # sign of an expression (sign table)
    m = (re.match(r"^(?:le\s+)?(?:signe|tableau\s+de\s+signes?)\s+(?:de\s+|du\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:sign\s+(?:table|chart)|sign)\s+(?:of\s+)?(.+)$", q, re.I))
    if m and not re.match(r"^(?:de\s+)?(?:la\s+)?permutation", m.group(1), re.I):
        text = _function_text(m.group(1))
        f = parse_math(text)
        if not isinstance(f, sp.Expr) or len(f.free_symbols) != 1:
            return False
        x = next(iter(f.free_symbols))
        from ..steps.inequality import _sign_table
        tree = []
        pos = _sign_table(f, ">", x, tree)
        neg = sp.solveset(f < 0, x, S.Reals)
        zeros = sp.solveset(sp.Eq(f, 0), x, S.Reals)
        table_step = next((s_ for s_ in tree if s_.latex and "array" in s_.latex), None)
        table = table_step.latex if table_step else None
        res.interpretation(tex(parse_display(text)), text)
        if table:
            res.add(T("Tableau de signes"), dict(item(latex=table, text=txt(f)), narrow=table_step.narrow), primary=True)
        res.add(T("Positif sur"), item(latex=tex(pos), text=txt(pos)), primary=not table)
        res.add(T("Négatif sur"), item(latex=tex(neg), text=txt(neg)))
        if zeros != S.EmptySet:
            res.add(T("S'annule en"), item(latex=tex(zeros), text=txt(zeros)))
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)]), budget=4)
        return True
    return False


# ================================================================== discriminants, orthogonal polynomials

def handle_discriminant(q, res):
    m = _lead_cmd(q, r"discriminant")
    if not m:
        return False
    text = re.sub(r"^(?:du\s+)?(?:polyn[oô]me|trin[oô]me|polynomial)\s+", "", m.group(1).strip(), flags=re.I)
    rel = split_relation(text)
    if rel and rel[1] in ("=", "=="):
        P = parse_math(rel[0]) - parse_math(rel[2])
    else:
        P = parse_math(text)
    x = pick_var(P)
    try:
        poly = sp.Poly(P, x)
    except sp.PolynomialError:
        raise ParseError(T("Un polynôme est attendu."))
    if poly.degree() < 2:
        raise ParseError(T("Le discriminant concerne les polynômes de degré au moins 2."))
    res.interpretation(tex(parse_display(text)), text)
    D = sp.simplify(sp.discriminant(poly))
    res.add(T("Discriminant"), item(latex=rf"\Delta = {tex(D)}", text=f"Δ = {txt(D)}"), primary=True)
    if poly.degree() == 2:
        a, b, c = poly.all_coeffs()
        bsq = rf"{tex(b)}^2" if (b.is_Integer and b >= 0) or b.is_Symbol else rf"\left({tex(b)}\right)^2"
        res.add(T("Calcul"), item(latex=rf"\Delta = b^2 - 4ac = {bsq}"
                                        rf" - 4 \cdot {paren_tex(a)} \cdot {paren_tex(c)} = {tex(D)}",
                                  text=f"Δ = b² - 4ac = {txt(D)}"))
    if D.is_number:
        if D > 0:
            msg = T("Δ > 0 : %(n)s racines réelles distinctes.", n=poly.degree()) if poly.degree() == 2 else \
                T("Δ > 0 : racines toutes distinctes.")
        elif D == 0:
            msg = T("Δ = 0 : une racine multiple.")
        else:
            msg = T("Δ < 0 : deux racines complexes conjuguées, pas de racine réelle.") if poly.degree() == 2 else \
                T("Δ < 0 : racines distinctes, dont des racines complexes non réelles.")
        res.add(T("Interprétation du signe"), note(msg))
        res.pod(T("Racines"), lambda: [item(sp.Eq(x, r)) for r in sp.roots(poly, x)] or None, budget=5)
    return True


_ORTHO = {   # name: (letter, sympy function, interval, weight latex, weight text, recurrence latex, recurrence text, plot range)
    "tchebychev": ("T", sp.chebyshevt, r"[-1, 1]", r"\frac{1}{\sqrt{1 - x^2}}", "1/√(1 − x²)",
                   r"T_{n+1} = 2x\,T_n - T_{n-1}", "T(n+1) = 2x T(n) − T(n−1)", (-1, 1)),
    "tchebychev2": ("U", sp.chebyshevu, r"[-1, 1]", r"\sqrt{1 - x^2}", "√(1 − x²)",
                    r"U_{n+1} = 2x\,U_n - U_{n-1}", "U(n+1) = 2x U(n) − U(n−1)", (-1, 1)),
    "legendre": ("P", sp.legendre, r"[-1, 1]", "1", "1",
                 r"(n+1)\,P_{n+1} = (2n+1)\,x\,P_n - n\,P_{n-1}", "(n+1) P(n+1) = (2n+1) x P(n) − n P(n−1)", (-1, 1)),
    "hermite": ("H", sp.hermite, r"\mathbb{R}", r"e^{-x^2}", "e^(−x²)",
                r"H_{n+1} = 2x\,H_n - 2n\,H_{n-1}", "H(n+1) = 2x H(n) − 2n H(n−1)", (-2.5, 2.5)),
    "laguerre": ("L", sp.laguerre, r"[0, +\infty[", r"e^{-x}", "e^(−x)",
                 r"(n+1)\,L_{n+1} = (2n+1-x)\,L_n - n\,L_{n-1}", "(n+1) L(n+1) = (2n+1−x) L(n) − n L(n−1)", (0, 15)),
}
_ORTHO_NAMES = r"(?P<f>t?ch[eé]by(?:ch|sh|sch)?e[vf]f?|legendre|hermite|laguerre)"


def _orthogonal_polynomial(low, res):
    m = (re.match(r"^(?:le\s+)?(?:(?P<k1>\d+)\s*(?:e|ème|eme)\s+)?polyn[oô]me\s+(?:de\s+|d'\s*)" + _ORTHO_NAMES +
                  r"(?:\s+de\s+(?P<kind>premi[eè]re|seconde|deuxi[eè]me)\s+esp[eè]ce)?\s*(?:d'ordre\s+|de\s+degr[eé]\s+|n\s*=\s*|num[eé]ro\s+)?"
                  r"(?:[tuphl]_?\{?)?(?P<n>\d+)?\}?(?:\s*\(\s*x\s*\))?$", low)
         or re.match(r"^(?:the\s+)?(?:(?P<k1>\d+)(?:st|nd|rd|th)\s+)?" + _ORTHO_NAMES + r"(?:\s+polynomial)?"
                     r"(?:\s+of\s+the\s+(?P<kind>first|second)\s+kind)?\s*(?:of\s+(?:degree|order)\s+|n\s*=\s*|number\s+)?"
                     r"(?:[tuphl]_?\{?)?(?P<n>\d+)?\}?(?:\s*\(\s*x\s*\))?$", low))
    if not m or not (m.group("n") or m.group("k1")):
        return False
    name = m.group("f")
    key = ("tchebychev" if name.startswith(("t", "c")) else name)
    if key == "tchebychev" and (re.search(r"\bu_?\{?\d", low) or (m.group("kind") or "").startswith(("s", "d"))):
        key = "tchebychev2"
    deg = int(m.group("n") or m.group("k1"))
    if deg > 40:
        raise ParseError(T("Degré trop grand (40 au plus)."))
    letter, fn, interval, wl, wt, rl, rt, xr = _ORTHO[key]
    x = Symbol("x")
    poly = sp.expand(fn(deg, x))
    title = {"tchebychev": T("polynôme de Tchebychev"), "tchebychev2": T("polynôme de Tchebychev de seconde espèce"),
             "legendre": T("polynôme de Legendre"), "hermite": T("polynôme d'Hermite"), "laguerre": T("polynôme de Laguerre")}[key]
    res.interpretation(rf"{letter}_{{{deg}}}(x)\ \text{{({title})}}", f"{letter}{deg}(x) ({title})")
    res.add(T("Polynôme"), item(latex=rf"{letter}_{{{deg}}}(x) = {tex(poly)}", text=f"{letter}{deg}(x) = {txt(poly)}"), primary=True)
    if deg >= 1:
        if key in ("tchebychev", "tchebychev2"):
            if key == "tchebychev":
                rl_, rt_ = rf"\cos\frac{{(2k - 1)\pi}}{{{2 * deg}}}", f"cos((2k − 1)π/{2 * deg})"
            else:
                rl_, rt_ = rf"\cos\frac{{k\pi}}{{{deg + 1}}}", f"cos(kπ/{deg + 1})"
            roots = [item(latex=rf"x_k = {rl_},\quad k = 1, \ldots, {deg}", text=f"x_k = {rt_}, k = 1…{deg}")]
        else:
            rs = sorted(sp.Poly(poly, x).nroots(n=12), key=lambda r_: float(sp.re(r_)))
            vals_ = [f"{float(sp.re(r_)) + 0.0:.8g}".replace("-0", "0") if abs(float(sp.re(r_))) < 1e-12 else f"{float(sp.re(r_)):.8g}"
                     for r_ in rs[:12]]
            roots = [item(latex=", ".join(vals_), text=", ".join(vals_),
                          caption=T("%(n)s racines réelles et simples", n=deg))]
        res.add(T("Racines"), roots)
    res.add(T("Relation de récurrence"), item(latex=rl, text=rt))
    res.add(T("Orthogonalité"), note(T("Les polynômes %(l)s_n sont orthogonaux sur %(i)s pour le poids %(w)s.",
                                         l=letter, i=interval.replace(r"\mathbb{R}", "ℝ").replace(r"+\infty", "+∞"), w=wt)))
    if key == "tchebychev":
        res.add(T("Propriété"), item(latex=rf"T_{{{deg}}}(\cos\theta) = \cos({deg}\theta)", text=f"T{deg}(cos θ) = cos({deg}θ)"))
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(rf"{letter}_{{{deg}}}(x)", poly)], xr), budget=4)
    return True


def _trig_sides(e):
    """Write e with sin and cos only."""
    e = e.replace(sp.tan, lambda a: sp.sin(a) / sp.cos(a)).replace(sp.cot, lambda a: sp.cos(a) / sp.sin(a))
    return e.replace(sp.sec, lambda a: 1 / sp.cos(a)).replace(sp.csc, lambda a: 1 / sp.sin(a))


# ================================================================== linear systems with a parameter, Vandermonde determinants, exponential
# model through two points, roots of unity, measurement: uncertainty propagation, relative and percent error

def _dec(v, digits=6):
    """Short decimal text of a number (French comma handled by the front end)."""
    v = sp.nsimplify(v) if isinstance(v, float) else sp.sympify(v)
    s, exact = num_str(v, digits)
    return s if exact else f"{float(v):.{digits}g}"


def _param_system(res, eqs_txt, param_name):
    rels = []
    for e in eqs_txt:
        r = split_relation(e)
        if not r or r[1] not in ("=", "=="):
            return False
        rels.append(parse_math(r[0]) - parse_math(r[2]))
    p = Symbol(param_name)
    unknowns = [Symbol(v) for v in "xyzt" if any(Symbol(v) in f.free_symbols for f in rels) and v != param_name][:len(rels)]
    if len(unknowns) != len(rels) or any(not f.is_polynomial(*unknowns) or sp.Poly(f, *unknowns).total_degree() > 1 for f in rels):
        return False
    if any(f.free_symbols - set(unknowns) - {p} for f in rels):
        return False
    A, B = sp.linear_eq_to_matrix(rels, unknowns)
    det = sp.factor(A.det())
    res.interpretation(r"\begin{cases} " + r" \\ ".join(tex(sp.Eq(sp.expand(sum(A[k, j] * unknowns[j] for j in range(len(unknowns)))), B[k], evaluate=False))
                                                       for k in range(len(rels))) + r" \end{cases}",
                       pick(" ; ", "; ").join(eqs_txt) + f" ({T('paramètre')} {param_name})")
    items = [item(latex=rf"\det A = {tex(det)}", text=f"det A = {txt(det)}")]
    special = [r for r in sp.solve(det, p) if r.is_real] if det.has(p) else []
    if det == 0:
        special = []
    if det != 0:
        sol = A.LUsolve(B).applyfunc(sp.factor)
        cond = (pick(" et ", " and ").join(f"{param_name} ≠ {txt(r)}" for r in special)) if special else T("pour tout %(p)s", p=param_name)
        cond_l = (r",\ ".join(rf"{param_name} \ne {tex(r)}" for r in special)) if special else rf"\forall {param_name}"
        items.append(item(latex=rf"{cond_l} :\quad " + r",\ ".join(rf"{u} = {tex(sp.simplify(v))}" for u, v in zip(unknowns, sol)),
                          text=f"{cond}{colon()}" + ", ".join(f"{u} = {txt(sp.simplify(v))}" for u, v in zip(unknowns, sol)),
                          caption=T("solution unique (formules de Cramer)")))
    for r in special:
        sub = [f.subs(p, r) for f in rels]
        sol = sp.linsolve(sub, unknowns)
        if sol == sp.EmptySet:
            items.append(item(latex=rf"{param_name} = {tex(r)} :\quad \text{{{T('aucune solution')}}}", text=f"{param_name} = {txt(r)}{colon()}{T('aucune solution')}",
                              caption=T("système incompatible")))
        else:
            tup = list(sol)[0]
            free = sorted(set().union(*[c.free_symbols for c in tup]) & set(unknowns), key=lambda s_: s_.name)
            items.append(item(latex=rf"{param_name} = {tex(r)} :\quad " + r",\ ".join(rf"{u} = {tex(v)}" for u, v in zip(unknowns, tup)) +
                              (rf",\ {', '.join(str(f_) for f_ in free)} \in \mathbb{{R}}" if free else ""),
                              text=f"{param_name} = {txt(r)}{colon()}" + ", ".join(f"{u} = {txt(v)}" for u, v in zip(unknowns, tup)),
                              caption=T("infinité de solutions") if free else None))
    res.add(T("Discussion selon %(p)s", p=param_name), items, primary=True)
    res.add(T("Matrice du système"), item(latex=rf"A = {tex(A)},\quad B = {tex(B)}", text=f"A = {txt(A.tolist())}, B = {txt(B.T.tolist())}"))
    return True


def _uncertainty(res, f, values, unit="", unit_tex=None):
    """Propagate x = v ± u (independent): quadratic sum (GUM) and the worst-case linear bound."""
    syms = sorted(values, key=lambda s_: s_.name)
    val = f.subs({s_: values[s_][0] for s_ in syms})
    parts = [(s_, sp.diff(f, s_), sp.diff(f, s_).subs({t_: values[t_][0] for t_ in syms})) for s_ in syms]
    quad = sp.sqrt(sum((d_v * values[s_][1]) ** 2 for s_, _, d_v in parts))
    lin = sum(abs(d_v) * values[s_][1] for s_, _, d_v in parts)
    rel = quad / abs(val) if val != 0 else None
    u_txt = f" {unit}" if unit else ""
    unit_tex = unit_tex or unit
    res.add(T("Résultat"), [item(latex=rf"{_dec(val)} \pm {_dec(quad, 2)}" + (rf"\ \mathrm{{{unit_tex}}}" if unit else ""), text=f"{_dec(val)} ± {_dec(quad, 2)}{u_txt}",
                                 caption=T("incertitude relative : %(r)s %%", r=_dec(100 * rel, 3)) if rel is not None else None)], primary=True)
    if len(syms) == 1:
        s_, d_, d_v = parts[0]
        how = [item(latex=rf"\Delta f = |f'({s_})|\,\Delta {s_} = |{tex(d_)}| \times {_dec(values[s_][1])} = {_dec(quad, 4)}", text=f"Δf = |f'({s_})| Δ{s_} = {_dec(quad, 4)}")]
        if f.is_Pow or (f.is_Mul and len([a for a in f.args if a.has(s_)]) == 1):
            k = sp.degree(f, s_) if f.is_polynomial(s_) else None
            if k:
                how.append(item(latex=rf"\frac{{\Delta f}}{{f}} = {k}\,\frac{{\Delta {s_}}}{{{s_}}} = {k} \times {_dec(sp.nsimplify(values[s_][1]) / sp.nsimplify(values[s_][0]), 4)} = {_dec(100 * rel, 3)}\,\%",
                                text=f"Δf/f = {k} Δ{s_}/{s_} = {_dec(100 * rel, 3)} %", caption=T("pour une puissance, les incertitudes relatives sont multipliées par l'exposant")))
    else:
        how = [item(latex=r"u(f) = \sqrt{" + " + ".join(rf"\left(\frac{{\partial f}}{{\partial {s_}}}\,u({s_})\right)^2" for s_, _, _ in parts) + "}",
                    text="u(f) = √(Σ (∂f/∂xi · u(xi))²)", caption=T("grandeurs indépendantes (somme quadratique)")),
               item(latex=r",\ ".join(rf"\frac{{\partial f}}{{\partial {s_}}} = {tex(d_)} = {_dec(d_v)}" for s_, d_, d_v in parts), text=", ".join(f"∂f/∂{s_} = {txt(d_)} = {_dec(d_v)}" for s_, d_, d_v in parts)),
               item(latex=rf"u(f) = {_dec(quad, 4)}", text=f"u(f) = {_dec(quad, 4)}")]
        if f.is_Mul and all(sp.Poly(f, s_).degree() == 1 for s_ in syms if f.is_polynomial(s_)):
            how.append(item(latex=r"\frac{u(f)}{|f|} = \sqrt{" + " + ".join(rf"\left(\frac{{u({s_})}}{{{s_}}}\right)^2" for s_ in syms) + rf"}} = {_dec(rel, 4)}",
                            text=f"u(f)/|f| = √(Σ (u(xi)/xi)²) = {_dec(rel, 4)}", caption=T("produit : les incertitudes relatives s'ajoutent en quadrature")))
    res.add(T("Propagation"), how)
    if len(syms) > 1:
        res.add(T("Majoration"), item(latex=rf"\Delta f \le \sum \left|\frac{{\partial f}}{{\partial x_i}}\right| \Delta x_i = {_dec(lin, 4)}", text=f"Δf ≤ Σ |∂f/∂xi| Δxi = {_dec(lin, 4)}",
                                      caption=T("pire cas, plus prudent que la somme quadratique")))


_SHAPES_U = [  # (regex, formula in s, French name, English name)
    (r"aire\s+d'un\s+carr[eé]\s+de\s+c[oô]t[eé]|area\s+of\s+a\s+square\s+(?:of\s+|with\s+)?side", lambda s_: s_ ** 2, "aire du carré", "area of the square", 2),
    (r"p[eé]rim[eè]tre\s+d'un\s+carr[eé]\s+de\s+c[oô]t[eé]|perimeter\s+of\s+a\s+square\s+(?:of\s+|with\s+)?side", lambda s_: 4 * s_, "périmètre du carré", "perimeter of the square", 1),
    (r"volume\s+d'un\s+cube\s+d'ar[eê]te|volume\s+d'un\s+cube\s+de\s+c[oô]t[eé]|volume\s+of\s+a\s+cube\s+(?:of\s+|with\s+)?(?:side|edge)", lambda s_: s_ ** 3, "volume du cube", "volume of the cube", 3),
    (r"aire\s+d'un\s+disque\s+de\s+rayon|area\s+of\s+a\s+(?:disk|disc|circle)\s+(?:of\s+|with\s+)?radius", lambda s_: sp.pi * s_ ** 2, "aire du disque", "area of the disc", 2),
    (r"volume\s+d'une\s+sph[eè]re\s+de\s+rayon|volume\s+of\s+a\s+sphere\s+(?:of\s+|with\s+)?radius", lambda s_: sp.Rational(4, 3) * sp.pi * s_ ** 3, "volume de la sphère", "volume of the sphere", 3),
]
_PM = r"(-?\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)\s*([a-zA-Zµ°]{1,3}\b)?"


def handle_algebra_measurement(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # linear system with a parameter
    m = (re.match(r"^(?:r[eé]soudre|discuter)\s+(?:le\s+syst[eè]me\s+)?(.+?)\s+(?:selon|en\s+fonction\s+de|suivant)\s+(?:les\s+valeurs\s+(?:du\s+param[eè]tre\s+|de\s+)?)?([a-z])$", t, re.I)
         or re.match(r"^(?:solve|discuss)\s+(?:the\s+system\s+)?(.+?)\s+(?:for\s+all|depending\s+on|in\s+terms\s+of|according\s+to)\s+(?:the\s+(?:values\s+of\s+(?:the\s+parameter\s+)?|parameter\s+))?([a-z])$", t, re.I))
    if m:
        eqs = [e.strip() for e in split_top(re.sub(r"\s+(?:et|and)\s+", ", ", m.group(1)), (",", ";")) if e.strip()]
        if len(eqs) >= 2 and all("=" in e for e in eqs) and _param_system(res, eqs, m.group(2)):
            return True
    # Vandermonde determinant
    if re.search(r"vandermonde", low):
        rest = re.sub(r"^.*?vandermonde\s*(?:determinant\s+|matrix\s+)?(?:de\s+|of\s+|pour\s+|for\s+|:\s*)?", "", t, flags=re.I)
        rows = re.findall(r"\(([^()]+)\)", rest)
        if rows:
            M = sp.Matrix([[parse_math(c) for c in split_top(r_, (",",))] for r_ in rows])
            if M.shape[0] != M.shape[1]:
                raise ParseError(T("La matrice doit être carrée."))
            nodes = [M[i, 1] for i in range(M.shape[0])]
        else:
            nodes = [parse_math(c) for c in split_top(re.sub(r"\s+(?:et|and)\s+", ", ", rest), (",",)) if c.strip()]
            if len(nodes) < 2:
                raise ParseError(T("Donnez les nœuds, par ex. « déterminant de Vandermonde de a, b, c »."))
            M = sp.Matrix([[x_ ** j for j in range(len(nodes))] for x_ in nodes])
        n_ = len(nodes)
        if n_ > 6:
            raise ParseError(T("Au plus %(n)s lignes.", n=6))
        pairs = [(i, j) for i in range(n_) for j in range(i + 1, n_)]
        prod_l = "".join(rf"\left({tex(nodes[j])} - {paren_tex(nodes[i])}\right)" for i, j in pairs)
        prod_t = "".join(f"({txt(nodes[j])} − {txt(nodes[i])})" for i, j in pairs)
        det = M.det()
        if sp.expand(det - sp.Mul(*[(nodes[j] - nodes[i]) for i in range(n_) for j in range(i + 1, n_)])) != 0:
            raise ParseError(T("Ce n'est pas une matrice de Vandermonde (lignes 1, x, x², …)."))
        res.interpretation(rf"\det {tex(M)}", f"det {txt(M.tolist())}")
        res.add(T("Déterminant"), [item(latex=prod_l, text=prod_t), item(latex=rf"= {tex(sp.expand(det))}", text=f"= {txt(sp.expand(det))}")]
                if any(not v.is_number for v in nodes) else item(latex=rf"{prod_l} = {tex(det)}", text=f"{prod_t} = {txt(det)}"), primary=True)
        res.add(T("Formule"), [item(latex=r"V(x_1, \dots, x_n) = \prod_{1 \le i < j \le n} (x_j - x_i)", text="V = Π(i<j) (xj − xi)"),
                               note(T("Non nul si et seulement si les nœuds sont distincts : c'est ce qui garantit l'existence et l'unicité du polynôme d'interpolation de Lagrange."))])
        return True
    # exponential model through two points
    m = (re.match(r"^(?:le\s+)?(?:mod[eè]le|fonction|courbe)\s+exponentiel(?:le)?\s+(?:passant\s+par|par)\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?exponential\s+(?:model|function|curve)\s+(?:through|passing\s+through)\s+(?:the\s+points\s+)?(.+)$", low))
    if m:
        pts = re.findall(r"\(\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?)\s*\)", m.group(1))
        if len(pts) == 2:
            (x1, y1), (x2, y2) = [(sp.nsimplify(a), sp.nsimplify(b)) for a, b in pts]
            if y1 <= 0 or y2 <= 0 or x1 == x2:
                raise ParseError(T("Il faut deux points d'abscisses distinctes et d'ordonnées strictement positives."))
            b = (y2 / y1) ** (1 / (x2 - x1))
            A = sp.simplify(y1 / b ** x1)
            k = sp.simplify(sp.log(y2 / y1) / (x2 - x1))
            res.interpretation(rf"y = A\,b^x,\ ({tex(x1)}, {tex(y1)}),\ ({tex(x2)}, {tex(y2)})", f"y = A b^x, ({x1}, {y1}), ({x2}, {y2})")
            res.add(T("Modèle"), [item(latex=rf"y = {tex(A)} \times {tex(b)}^{{x}}" + ("" if b.is_Rational else rf" \approx {_dec(A)} \times {_dec(b)}^x"), text=f"y = {txt(A)} × ({txt(b)})^x ≈ {_dec(A)} × {_dec(b)}^x"),
                                  item(latex=rf"y = {tex(A)}\,e^{{{tex(k)}\,x}} \approx {_dec(A)}\,e^{{{_dec(k)}\,x}}", text=f"y = {txt(A)} e^({txt(k)} x) ≈ {_dec(A)} e^({_dec(k)} x)")], primary=True)
            res.add(T("Calcul"), [item(latex=rf"b^{{{tex(x2 - x1)}}} = \frac{{{tex(y2)}}}{{{tex(y1)}}} \;\Rightarrow\; b = {tex(b)}", text=f"b^{x2 - x1} = {y2}/{y1} ⇒ b = {txt(b)}"),
                                  item(latex=rf"A = \frac{{{tex(y1)}}}{{b^{{{tex(x1)}}}}} = {tex(A)}", text=f"A = {txt(A)}")])
            rate = b - 1
            extra = [item(latex=rf"{T('taux de variation par unité')} : {_dec(100 * rate, 4)}\,\%", text=f"{T('taux de variation par unité')}{colon()}{_dec(100 * rate, 4)} %")]
            if k > 0:
                extra.append(item(latex=rf"T_2 = \frac{{\ln 2}}{{k}} = {tex(sp.simplify(sp.log(2) / k))} \approx {_dec(sp.log(2) / k)}", text=f"{T('temps de doublement')} = {_dec(sp.log(2) / k)}", caption=T("temps de doublement")))
            elif k < 0:
                extra.append(item(latex=rf"T_{{1/2}} = \frac{{\ln 2}}{{|k|}} \approx {_dec(sp.log(2) / -k)}", text=f"{T('demi-vie')} = {_dec(sp.log(2) / -k)}", caption=T("demi-vie")))
            res.add(T("Croissance"), extra)
            return True
    # sum / product of the n-th roots of unity
    m = (re.match(r"^(?:la\s+)?(somme|produit)\s+des\s+racines\s+(\d+|n)(?:-?i[eè]mes|-?es|e)\s+de\s+l'unit[eé]$", low)
         or re.match(r"^(?:the\s+)?(sum|product)\s+of\s+(?:all\s+)?(?:the\s+)?(\d+|n)(?:-?th|st|nd|rd)?\s+roots\s+of\s+unity$", low))
    if m:
        kind = "sum" if m.group(1) in ("somme", "sum") else "prod"
        nn = m.group(2)
        last = "n - 1" if nn == "n" else str(int(nn) - 1)
        res.interpretation(rf"\omega_k = e^{{2 i \pi k/{nn}}},\ k = 0, \dots, {last}", f"ωk = e^(2iπk/{nn}), k = 0…{last.replace('-', '−')}")
        if kind == "sum":
            if nn == "n":
                res.add(T("Somme"), [item(latex=r"\sum_{k=0}^{n-1} \omega^k = 0 \quad (n \ge 2)", text="Σ ω^k = 0 (n ≥ 2)"), item(latex=r"= 1 \quad (n = 1)", text="= 1 (n = 1)")], primary=True)
            else:
                v = 0 if int(nn) >= 2 else 1
                res.add(T("Somme"), item(latex=rf"\sum_{{k=0}}^{{{int(nn) - 1}}} e^{{2 i \pi k/{nn}}} = {v}", text=f"{v}"), primary=True)
            res.add(T("Démonstration"), [item(latex=r"\omega = e^{2 i \pi / n} \ne 1:\quad \sum_{k=0}^{n-1} \omega^k = \frac{1 - \omega^n}{1 - \omega} = \frac{1 - 1}{1 - \omega} = 0",
                                              text="Σ ω^k = (1 − ωⁿ)/(1 − ω) = 0", caption=T("somme géométrique de raison ω, avec ωⁿ = 1"))])
        else:
            if nn == "n":
                res.add(T("Produit"), item(latex=r"\prod_{k=0}^{n-1} \omega^k = (-1)^{n+1}", text="(−1)^(n+1)"), primary=True)
            else:
                res.add(T("Produit"), item(latex=rf"\prod_{{k=0}}^{{{int(nn) - 1}}} e^{{2 i \pi k/{nn}}} = {(-1) ** (int(nn) + 1)}", text=str((-1) ** (int(nn) + 1))), primary=True)
            res.add(T("Démonstration"), item(latex=r"z^n - 1 = \prod (z - \omega_k) \;\Rightarrow\; \prod \omega_k = (-1)^{n+1}", text="zⁿ − 1 = Π(z − ωk) ⇒ Π ωk = (−1)^(n+1)",
                                             caption=T("terme constant du polynôme zⁿ − 1")))
        res.add(T("Interprétation géométrique"), note(T("Les racines n-ièmes de l'unité sont les sommets d'un polygone régulier inscrit dans le cercle unité : leur centre de gravité est l'origine.")))
        return True
    # uncertainty of a shape measure: « aire d'un carré de côté 10 ± 0,1 cm »
    for pat, fn, fr, en, _k in _SHAPES_U:
        mm = re.search(r"(?:" + pat + r")\s*(?:de\s+|of\s+|=\s*)?" + _PM, t, re.I)
        if mm and re.search(r"incertitude|erreur|pr[eé]cision|uncertainty|error|±|\+/-", low):
            v, u, unit = sp.nsimplify(mm.group(1)), sp.nsimplify(mm.group(2)), mm.group(3) or ""
            s_ = Symbol("c")
            f = fn(s_)
            res.interpretation(rf"\text{{{pick(fr, en)}}},\ c = {_dec(v)} \pm {_dec(u)}" + (rf"\ \mathrm{{{unit}}}" if unit else ""), f"{pick(fr, en)}, c = {_dec(v)} ± {_dec(u)} {unit}".strip())
            power = sp.degree(f, s_)
            _uncertainty(res, f, {s_: (v, u)}, unit + {1: "", 2: "²", 3: "³"}[power] if unit else "", f"{unit}^{power}" if unit and power > 1 else unit)
            return True
    # general propagation: « propagation de l'incertitude pour x y avec x = 2 ± 0,1 et y = 3 ± 0,2 »
    m = (re.match(r"^(?:la\s+)?(?:propagation\s+(?:des\s+|de\s+l')?incertitudes?|incertitude)\s+(?:pour|sur|de)\s+(.+?)\s+(?:avec|où|pour)\s+(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:propagation\s+of\s+(?:uncertainty|uncertainties|errors?)|(?:uncertainty|error)\s+propagation|uncertainty)\s+(?:for|of|in)\s+(.+?)\s+(?:with|where|given)\s+(.+)$", t, re.I))
    if m:
        vals = {}
        for name, v, u in re.findall(r"\b([a-zA-Z])\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)", m.group(2)):
            vals[Symbol(name)] = (sp.nsimplify(v), sp.nsimplify(u))
        f = parse_math(m.group(1))
        if not vals or not f.free_symbols <= set(vals):
            raise ParseError(T("Donnez chaque grandeur sous la forme x = valeur ± incertitude."))
        res.interpretation(rf"f = {tex(f)},\ " + r",\ ".join(rf"{s_} = {_dec(v)} \pm {_dec(u)}" for s_, (v, u) in vals.items()),
                           f"f = {txt(f)}, " + ", ".join(f"{s_} = {_dec(v)} ± {_dec(u)}" for s_, (v, u) in vals.items()))
        _uncertainty(res, f, {s_: vals[s_] for s_ in f.free_symbols})
        return True
    # relative / percent error
    m = (re.match(r"^(?:l')?(?:erreur|[eé]cart)\s+(relative?|relatif|en\s+pourcentage|absolue?)\s+(?:entre\s+)?(-?\d+(?:\.\d+)?)\s+(?:et|par\s+rapport\s+[aà])\s+(-?\d+(?:\.\d+)?)$", low)
         or re.match(r"^(?:l')?(?:erreur|[eé]cart)\s+(relative?|relatif|en\s+pourcentage)\s+(?:pour\s+)?(?:une\s+)?(?:valeur\s+)?mesur[eé]e?\s+(-?\d+(?:\.\d+)?)\s*,?\s*(?:et\s+)?(?:valeur\s+)?(?:th[eé]orique|exacte|de\s+r[eé]f[eé]rence|vraie|attendue)\s+(-?\d+(?:\.\d+)?)$", low)
         or re.match(r"^(?:the\s+)?(percent(?:age)?|relative|absolute)\s+error\s+(?:between\s+)?(-?\d+(?:\.\d+)?)\s+(?:and|vs\.?)\s+(-?\d+(?:\.\d+)?)$", low)
         or re.match(r"^(?:the\s+)?(percent(?:age)?|relative|absolute)\s+error\s+(?:for\s+)?(?:a\s+)?(?:measured|experimental|observed)\s+(?:value\s+)?(?:of\s+)?(-?\d+(?:\.\d+)?)\s*,?\s*(?:and\s+)?(?:actual|true|accepted|theoretical|expected|exact)\s+(?:value\s+)?(?:of\s+)?(-?\d+(?:\.\d+)?)$", low))
    if m:
        meas, ref = sp.nsimplify(m.group(2)), sp.nsimplify(m.group(3))
        if ref == 0:
            raise ParseError(T("La valeur de référence ne doit pas être nulle."))
        ab = abs(meas - ref)
        rel = ab / abs(ref)
        res.interpretation(rf"\text{{{T('valeur mesurée')}}} = {_dec(meas)},\ \text{{{T('valeur de référence')}}} = {_dec(ref)}", f"{T('valeur mesurée')} = {_dec(meas)}, {T('valeur de référence')} = {_dec(ref)}")
        want_abs = m.group(1).startswith(("abs",))
        res.add(T("Erreur relative"), [item(latex=rf"\frac{{|{_dec(meas)} - {_dec(ref)}|}}{{|{_dec(ref)}|}} = \frac{{{_dec(ab)}}}{{{_dec(abs(ref))}}} \approx {_dec(rel, 4)}", text=f"|{_dec(meas)} − {_dec(ref)}| / |{_dec(ref)}| ≈ {_dec(rel, 4)}"),
                                       item(latex=rf"\approx {_dec(100 * rel, 4)}\,\%", text=f"≈ {_dec(100 * rel, 4)} %")], primary=not want_abs)
        res.add(T("Erreur absolue"), item(latex=rf"|{_dec(meas)} - {_dec(ref)}| = {_dec(ab)}", text=f"{_dec(ab)}"), primary=want_abs)
        if not re.search(r"mesur|measured|actual|true|accepted|th[eé]orique|exacte|r[eé]f[eé]rence|expected|experimental|observed|par\s+rapport", low):
            res.add(T("Hypothèse"), note(T("La seconde valeur est prise comme référence.")))
        return True
    return False
