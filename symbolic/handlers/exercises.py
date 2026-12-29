"""Textbook exercises (French lycée and first year): vectors and planes, complex loci, integrals, sums, counting,
probability, rates, auxiliary sequences.
"""

from __future__ import annotations

import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, pick_var, split_relation, split_top
from .common import (colon, _decimal, eq_item, _implicit_window, item, _lang_is_fr, note, paren_tex, parse_display,
                     _subscripts_to_text, tex, txt)
from .calculus import handle_sum
from .probability import _tree_num, _tree_txt
from .sequences import _guess_sequence


# ================================================================== textbook exercises (lycée, first year)

def _ex_tuples(text):
    """Every (a, b) or (a, b, c) in ``text`` as a column vector, or None if one does not parse."""
    out = []
    for m in re.finditer(r"\(([^()]*)\)", text):
        parts = [p.strip() for p in re.split(r"[,;]", m.group(1))]
        if len(parts) in (2, 3) and all(parts):
            try:
                out.append(sp.Matrix([sp.nsimplify(parse_math(p)) for p in parts]))
            except ParseError:
                return None
    return out


def _vt(v):
    return r"\left(" + ", ".join(tex(c) for c in v) + r"\right)", "(" + ", ".join(txt(c) for c in v) + ")"


def _ex_collinear(u, v):
    """(collinear?, latex, text) of the criterion: the cross product in space, the determinant in the plane."""
    if len(u) == 3:
        c = u.cross(v)
        lt, tt = _vt(c)
        return c == sp.zeros(3, 1), rf"\vec u \wedge \vec v = {lt}", f"u ∧ v = {tt}"
    d = u[0] * v[1] - u[1] * v[0]
    return d == 0, rf"\det(\vec u, \vec v) = {tex(u[0])} \times {paren_tex(v[1])} - {paren_tex(u[1])} \times {paren_tex(v[0])} = {tex(d)}", \
        f"det(u, v) = {txt(d)}"


def _ex_vectors(q, low, res):
    m = (re.match(r"^(?:les\s+)?(?:vecteurs\s+)?(.+?)\s+(?:sont-ils\s+|sont\s+ils\s+|sont\s+)?(colin[ée]aires|orthogonaux|perpendiculaires)$", low)
         or re.match(r"^(?:are\s+)?(?:the\s+)?(?:vectors\s+)?(.+?)\s+(?:are\s+)?(collinear|colinear|parallel|orthogonal|perpendicular)$", low))
    if m and m.group(1).count("(") == 2:
        vs = _ex_tuples(m.group(1))
        if not vs or len(vs) != 2 or len(vs[0]) != len(vs[1]):
            raise ParseError(T("Deux vecteurs de même dimension sont attendus, par ex. « (1, 2, 3) et (2, 4, 6) »."))
        u, v = vs
        (ul, ut), (vl, vt) = _vt(u), _vt(v)
        res.interpretation(rf"\vec u = {ul},\quad \vec v = {vl}", f"u = {ut}, v = {vt}")
        if re.match(r"colin|collin|parallel", m.group(2)):
            ok, lt, tt = _ex_collinear(u, v)
            if ok:
                k = next((v[i] / u[i] for i in range(len(u)) if u[i] != 0), None)
                res.add(T("Résultat"), note(T("Oui : les vecteurs sont colinéaires.")), primary=True)
                if k is not None:
                    res.add(T("Relation"), item(latex=rf"\vec v = {tex(k)}\,\vec u", text=f"v = {txt(k)} u"))
            else:
                res.add(T("Résultat"), note(T("Non : les vecteurs ne sont pas colinéaires.")), primary=True)
            res.add(T("Critère"), item(latex=lt, text=tt, caption=T("nul si et seulement si les vecteurs sont colinéaires")))
        else:
            d = u.dot(v)
            res.add(T("Résultat"), note(T("Oui : les vecteurs sont orthogonaux.") if d == 0 else
                                        T("Non : les vecteurs ne sont pas orthogonaux.")), primary=True)
            res.add(T("Produit scalaire"), item(latex=r"\vec u \cdot \vec v = " + " + ".join(f"{paren_tex(a)} \\times {paren_tex(b)}" for a, b in zip(u, v))
                                                + f" = {tex(d)}", text=f"u · v = {txt(d)}",
                                                caption=T("nul si et seulement si les vecteurs sont orthogonaux")))
        return True
    m = (re.match(r"^(?:les\s+)?points\s+(.+?)\s+(?:sont-ils|sont\s+ils|sont)\s+align[ée]s$", low)
         or re.match(r"^(?:are\s+)?(?:the\s+)?points\s+(.+?)\s+(?:are\s+)?(?:collinear|colinear|aligned)$", low))
    if m:
        ps = _ex_tuples(m.group(1))
        if not ps or len(ps) != 3 or len({len(p) for p in ps}) != 1:
            raise ParseError(T("Trois points de même dimension sont attendus, par ex. « (1, 2, 3), (2, 3, 4), (3, 4, 5) »."))
        A, B, C = ps
        res.interpretation(", ".join(_vt(p)[0] for p in ps), ", ".join(_vt(p)[1] for p in ps))
        ok, lt, tt = _ex_collinear(B - A, C - A)
        res.add(T("Résultat"), note(T("Oui : les trois points sont alignés.") if ok else T("Non : les trois points ne sont pas alignés.")),
                primary=True)
        res.add(T("Vecteurs"), [item(latex=rf"\vec u = \overrightarrow{{AB}} = {_vt(B - A)[0]}", text=f"AB = {_vt(B - A)[1]}"),
                                item(latex=rf"\vec v = \overrightarrow{{AC}} = {_vt(C - A)[0]}", text=f"AC = {_vt(C - A)[1]}")])
        res.add(T("Critère"), item(latex=lt, text=tt, caption=T("A, B, C alignés si et seulement si AB et AC sont colinéaires")))
        return True
    return False


def _ex_planes(q, low, res):
    m = (re.match(r"^(?:(?:l'|une\s+)?[ée]quation\s+(?:cart[ée]sienne\s+)?(?:du|d'un)\s+)?plan\s+passant\s+par\s+(?:le\s+point\s+)?(.+?)\s+"
                  r"(?:de|et\s+de|ayant\s+pour|admettant\s+pour|et\s+orthogonal\s+au)\s+(?:vecteur\s+)?normal\s*(?:le\s+vecteur\s+)?(.+)$", low)
         or re.match(r"^(?:(?:the\s+)?equation\s+of\s+)?(?:the\s+|a\s+)?plane\s+(?:through|passing\s+through|containing)\s+(?:the\s+point\s+)?(.+?)\s+"
                     r"(?:with|and)\s+(?:the\s+)?normal(?:\s+vector)?\s+(.+)$", low))
    if m:
        P, N = _ex_tuples(m.group(1)), _ex_tuples(m.group(2))
        if not P or not N or len(P[0]) != 3 or len(N[0]) != 3 or N[0] == sp.zeros(3, 1):
            raise ParseError(T("Un point et un vecteur normal non nul de l'espace sont attendus, par ex. « (1, 0, 0) » et « (1, 2, 3) »."))
        P, N = P[0], N[0]
        x, y, z = sp.symbols("x y z")
        lhs = N[0] * x + N[1] * y + N[2] * z
        d = N.dot(P)
        res.interpretation(T(r"\text{plan passant par } %(p)s \text{ de vecteur normal } %(n)s", p=_vt(P)[0], n=_vt(N)[0]),
                           T("plan passant par %(p)s de vecteur normal %(n)s", p=_vt(P)[1], n=_vt(N)[1]))
        res.add(T("Équation cartésienne"), item(latex=f"{tex(lhs)} = {tex(d)}", text=f"{txt(lhs)} = {txt(d)}"), primary=True)
        res.add(T("Méthode"), [item(latex=r"M(x, y, z) \in \mathcal{P} \iff \overrightarrow{AM} \cdot \vec n = 0",
                                    text="M ∈ P ⟺ AM · n = 0"),
                               item(latex=rf"{tex(N[0])}(x - {paren_tex(P[0])}) + {paren_tex(N[1])}(y - {paren_tex(P[1])}) + "
                                          rf"{paren_tex(N[2])}(z - {paren_tex(P[2])}) = 0",
                                    text=f"{txt(N[0])}(x - {txt(P[0])}) + {txt(N[1])}(y - {txt(P[1])}) + {txt(N[2])}(z - {txt(P[2])}) = 0")])
        return True
    m = (re.match(r"^(?:l'\s*)?intersection\s+(?:de\s+la\s+droite|entre\s+la\s+droite)\s+(.+?)\s+(?:avec|et)\s+(?:le\s+plan\s+)(.+)$", low)
         or re.match(r"^(?:the\s+)?intersection\s+of\s+the\s+line\s+(.+?)\s+(?:with|and)\s+the\s+plane\s+(.+)$", low))
    if m:
        x, y, z = sp.symbols("x y z")
        param = {}
        for part in split_top(m.group(1), (",", ";")):
            mp = re.match(r"^\s*([xyz])\s*=\s*(.+)$", part.strip())
            if not mp:
                return False
            param[Symbol(mp.group(1))] = parse_math(mp.group(2))
        if set(param) != {x, y, z}:
            return False
        ts = set().union(*(e.free_symbols for e in param.values())) - {x, y, z}
        if len(ts) != 1:
            raise ParseError(T("La droite doit dépendre d'un seul paramètre, par ex. « x = 1 + t, y = 2t, z = 3 - t »."))
        t, = ts
        rel = split_relation(m.group(2))
        if not rel or rel[1] != "=":
            return False
        plane = parse_math(rel[0]) - parse_math(rel[2])
        eq_t = sp.expand(plane.subs(param))
        res.interpretation(T(r"\text{droite } %(d)s \text{ et plan } %(p)s", d=r",\ ".join(f"{tex(k)} = {tex(v)}" for k, v in param.items()),
                             p=f"{tex(parse_display(rel[0]))} = {tex(parse_display(rel[2]))}"),
                           T("droite %(d)s et plan %(p)s", d=", ".join(f"{k} = {txt(v)}" for k, v in param.items()), p=m.group(2)))
        res.add(T("Méthode"), item(latex=rf"{tex(eq_t)} = 0", text=f"{txt(eq_t)} = 0",
                                   caption=T("on remplace x, y, z par leurs expressions en %(t)s dans l'équation du plan", t=t)))
        if not eq_t.has(t):
            res.add(T("Résultat"), note(T("La droite est contenue dans le plan.") if eq_t == 0 else
                                        T("La droite est parallèle au plan, sans point commun.")), primary=True)
            return True
        sols = sp.solve(eq_t, t)
        if len(sols) != 1:
            return False
        pt = sp.Matrix([sp.simplify(param[v].subs(t, sols[0])) for v in (x, y, z)])
        res.add(T("Point d'intersection"), [item(latex=_vt(pt)[0], text=_vt(pt)[1]),
                                            item(latex=f"{tex(t)} = {tex(sols[0])}", text=f"{t} = {txt(sols[0])}")], primary=True)
        return True
    return False


def _ex_complex_locus(q, low, res):
    m = (re.match(r"^(?:l')?ensemble\s+des\s+points\s+(?:m\s+)?(?:d'affixe\s+z\s+)?(?:du\s+plan\s+)?(?:tels?\s+que|v[ée]rifiant)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:set|locus)\s+of\s+(?:the\s+)?points\s+(?:z\s+|m\s+)?(?:such\s+that|satisfying|with)\s+(.+)$", q, re.I))
    if not m:
        return False
    rel = split_relation(m.group(1))
    if not rel or rel[1] != "=" or "|" not in m.group(1):
        return False
    xr, yr = Symbol("x", real=True), Symbol("y", real=True)
    zs = Symbol("z")

    def square(side):
        e0 = parse_math(side)
        modulus = isinstance(e0, sp.Abs)
        e = (e0.args[0] if modulus else e0).subs(zs, xr + sp.I * yr)
        if not (e.free_symbols <= {xr, yr}) or (e.free_symbols and not modulus):
            raise ParseError(T("La condition doit porter sur z, par ex. « |z - 1| = 2 »."))
        return sp.expand(sp.re(e) ** 2 + sp.im(e) ** 2) if modulus else sp.expand(e ** 2)

    F = sp.expand(square(rel[0]) - square(rel[2]))
    if not F.free_symbols:
        return False
    x, y = Symbol("x"), Symbol("y")
    F = F.subs({xr: x, yr: y})
    res.interpretation(rf"\{{ M(z) : {tex(parse_display(rel[0]))} = {tex(parse_display(rel[2]))} \}}", f"{{M(z) : {m.group(1)}}}")
    res.add(T("Méthode"), item(latex=r"z = x + i y,\quad " + rf"{tex(F)} = 0", text=f"z = x + iy{colon()}{txt(F)} = 0",
                               caption=T("on élève au carré les deux modules, positifs")))
    P = sp.Poly(F, x, y)
    a, b = P.coeff_monomial(x ** 2), P.coeff_monomial(y ** 2)
    if P.total_degree() == 2 and a == b and a != 0 and P.coeff_monomial(x * y) == 0:
        cx, cy = -P.coeff_monomial(x) / (2 * a), -P.coeff_monomial(y) / (2 * a)
        r2 = cx ** 2 + cy ** 2 - P.coeff_monomial(1) / a
        if r2 < 0:
            res.add(T("Résultat"), note(T("L'ensemble est vide.")), primary=True)
            return True
        r, w = sp.sqrt(r2), cx + sp.I * cy
        if r2 == 0:
            res.add(T("Résultat"), note(T("L'ensemble est réduit au point d'affixe %(w)s.", w=txt(w))), primary=True)
            return True
        sq = [sp.Pow(v_ - c_, 2, evaluate=False) if c_ != 0 else v_ ** 2 for v_, c_ in ((x, cx), (y, cy))]
        res.add(T("Résultat"), [note(T("Cercle de centre le point d'affixe %(w)s et de rayon %(r)s.", w=txt(w), r=txt(r))),
                                item(latex=rf"{tex(sq[0])} + {tex(sq[1])} = {tex(r2)}",
                                     text=f"{txt(sq[0])} + {txt(sq[1])} = {txt(r2)}")], primary=True)
    elif P.total_degree() == 1:
        G = P.primitive()[1].as_expr()
        G = -G if sp.Poly(G, x, y).coeffs()[0] < 0 else G
        res.add(T("Résultat"), [note(T("Droite (médiatrice du segment joignant les deux points).")),
                                item(latex=rf"{tex(G)} = 0", text=f"{txt(G)} = 0")], primary=True)
    else:
        res.add(T("Résultat"), item(latex=rf"{tex(F)} = 0", text=f"{txt(F)} = 0"), primary=True)
    win = _implicit_window([("", F)], x, y)
    res.pod(T("Tracé"), lambda: plotting.grid_plot(x, y, [(tex(F) + " = 0", F)], "implicit", win, win), budget=6)
    return True


def _ex_integrals(q, low, res):
    m = (re.match(r"^(?:la\s+|une\s+)?primitive\s+(?:([A-Z])\s+)?(?:de\s+|d')(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s*,?\s+"
                  r"(?:telle\s+que|qui\s+v[ée]rifie|v[ée]rifiant|avec)\s+[A-Z]\s*\(\s*([^()]+?)\s*\)\s*=\s*(.+)$", q, re.I)
         or re.match(r"^(?:the\s+|an\s+)?antiderivative\s+(?:([A-Z])\s+)?of\s+(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s*,?\s+"
                     r"(?:such\s+that|with|satisfying|where)\s+[A-Z]\s*\(\s*([^()]+?)\s*\)\s*=\s*(.+)$", q, re.I))
    m0 = (re.match(r"^(?:la\s+|une\s+)?primitive\s+(?:([A-Z])\s+)?(?:de\s+|d')(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+"
                   r"qui\s+s'annule\s+en\s+(.+)$", q, re.I)
          or re.match(r"^(?:the\s+)?antiderivative\s+(?:([A-Z])\s+)?of\s+(.+?)\s+(?:that\s+)?(?:vanishing|vanishes|which\s+vanishes)\s+at\s+(.+)$", q, re.I))
    if m or m0:
        name = (m or m0).group(1) or "F"
        f = parse_math((m or m0).group(2))
        a = parse_math((m or m0).group(3))
        b = parse_math(m.group(4)) if m else S.Zero
        x = pick_var(f)
        F0 = sp.integrate(f, x)
        if F0.has(sp.Integral):
            raise ParseError(T("Pas de primitive explicite trouvée."))
        C = sp.simplify(b - F0.subs(x, a))
        F = F0 + C
        res.interpretation(rf"{name}' = {tex(f)},\quad {name}({tex(a)}) = {tex(b)}", f"{name}' = {txt(f)}, {name}({txt(a)}) = {txt(b)}")
        res.add(T("Résultat"), item(latex=rf"{name}({tex(x)}) = {tex(F)}", text=f"{name}({x}) = {txt(F)}"), primary=True)
        res.add(T("Méthode"), [item(latex=rf"{name}({tex(x)}) = {tex(F0)} + C", text=f"{name}({x}) = {txt(F0)} + C",
                                    caption=T("les primitives")),
                               item(latex=rf"{name}({tex(a)}) = {tex(F0.subs(x, a))} + C = {tex(b)} \iff C = {tex(C)}",
                                    text=f"{name}({txt(a)}) = {txt(F0.subs(x, a))} + C = {txt(b)} ⟺ C = {txt(C)}")])
        return True
    m = (re.match(r"^(?:effectuer\s+le\s+|faire\s+le\s+|avec\s+le\s+|par\s+le\s+)?changement\s+de\s+variable\s+([a-z])\s*=\s*(.+?)\s+(?:dans|pour)\s+"
                  r"(?:l'\s*)?int[ée]grale\s+(?:(?:de|from)\s+(\S+)\s+(?:à|a|to)\s+(\S+)\s+)?(?:de\s+|d')?(.+?)(?:\s*d([a-z]))?$", q, re.I)
         or re.match(r"^(?:use\s+the\s+|using\s+the\s+)?substitution\s+([a-z])\s*=\s*(.+?)\s+(?:in|for)\s+(?:the\s+)?integral\s+"
                     r"(?:from\s+(\S+)\s+to\s+(\S+)\s+)?(?:of\s+)?(.+?)(?:\s*d([a-z]))?$", q, re.I))
    if m:
        un, g_text, lo, hi, body, dv = m.groups()
        f = parse_math(body)
        x = Symbol(dv) if dv else pick_var(f)
        u = Symbol(un, positive=True)
        g = parse_math(g_text)
        inv = [s_ for s_ in sp.solve(sp.Eq(u, g), x) if not s_.has(sp.I)]
        if not inv:
            raise ParseError(T("Impossible d'exprimer %(x)s en fonction de %(u)s.", x=x, u=un))
        phi = inv[0]
        dphi = sp.simplify(sp.diff(phi, u))
        h = sp.simplify(f.subs(x, phi) * dphi)
        lines = [item(latex=rf"{un} = {tex(g)} \iff {tex(x)} = {tex(phi)},\quad d{tex(x)} = {tex(dphi)}\,d{un}",
                      text=f"{un} = {txt(g)} ⟺ {x} = {txt(phi)}, d{x} = {txt(dphi)} d{un}")]
        if lo is not None:
            a, b = parse_math(lo), parse_math(hi)
            ua, ub = sp.simplify(g.subs(x, a)), sp.simplify(g.subs(x, b))
            val = sp.simplify(sp.integrate(h, (u, ua, ub)))
            lines.append(item(latex=rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{tex(x)} = \int_{{{tex(ua)}}}^{{{tex(ub)}}} {tex(h)}\,d{un}",
                              text=f"∫[{txt(a)}, {txt(b)}] {txt(f)} d{x} = ∫[{txt(ua)}, {txt(ub)}] {txt(h)} d{un}",
                              caption=T("les bornes deviennent %(a)s et %(b)s", a=txt(ua), b=txt(ub))))
            res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{tex(x)},\quad {un} = {tex(g)}", f"∫[{txt(a)}, {txt(b)}] {txt(f)} d{x}, {un} = {txt(g)}")
            res.add(T("Résultat"), eq_item(sp.Integral(f, (x, a, b)), val), primary=True)
        else:
            H = sp.integrate(h, u)
            if H.has(sp.Integral):
                raise ParseError(T("Pas de primitive explicite trouvée après le changement de variable."))
            back = sp.simplify(H.subs(u, g))
            if sp.simplify(sp.diff(back, x) - f) != 0 and abs(complex((sp.diff(back, x) - f).subs(x, sp.Rational(7, 3)))) > 1e-9:
                raise ParseError(T("Le changement de variable ne s'applique pas ici."))
            lines += [item(latex=rf"\int {tex(f)}\,d{tex(x)} = \int {tex(h)}\,d{un} = {tex(H)} + C",
                           text=f"∫ {txt(f)} d{x} = ∫ {txt(h)} d{un} = {txt(H)} + C"),
                      item(latex=rf"= {tex(back)} + C", text=f"= {txt(back)} + C", caption=T("on revient à %(x)s", x=x))]
            res.interpretation(rf"\int {tex(f)}\,d{tex(x)},\quad {un} = {tex(g)}", f"∫ {txt(f)} d{x}, {un} = {txt(g)}")
            res.add(T("Résultat"), item(latex=rf"\int {tex(f)}\,d{tex(x)} = {tex(back)} + C", text=f"∫ {txt(f)} d{x} = {txt(back)} + C"),
                    primary=True)
        res.add(T("Changement de variable"), lines)
        return True
    return False


def _ex_sums(q, low, res):
    m = (re.match(r"^(?:la\s+)?somme\s+de\s+la\s+s[ée]rie\s+(?:enti[eè]re\s+)?(?:de\s+terme\s+g[ée]n[ée]ral\s+)?(?:[a-z]_?\{?n\}?\s*=\s*)?(.+?)"
                  r"(?:\s*,?\s+(?:pour\s+)?n\s*(?:≥|>=)\s*(\d+))?$", q, re.I)
         or re.match(r"^(?:the\s+)?sum\s+of\s+the\s+(?:power\s+)?series\s+(?:with\s+general\s+term\s+)?(.+?)(?:\s*,?\s+(?:for\s+)?n\s*(?:≥|>=)\s*(\d+))?$", q, re.I))
    if m:
        body = m.group(1)
        if m.group(2):
            start = int(m.group(2))
        else:
            n = Symbol("n")
            try:
                v0 = parse_math(body).subs(n, 0)
                start = 0 if v0.is_finite and not v0.has(sp.zoo, sp.nan) else 1
            except (ParseError, ZeroDivisionError, TypeError):
                start = 1
        return handle_sum(f"somme de {body} pour n de {start} à oo", res)
    m = re.match(r"^(?:(?:la\s+)?somme|sum|(?:the\s+)?sum\s+of)?\s*:?\s*(-?[\d\s+/^*().-]+?)\s*\+\s*(?:\.\.\.|…|⋯)\s*\+\s*([\d^()*/+\s.-]+)$", q, re.I)
    if m:
        terms = [t_.strip() for t_ in split_top(m.group(1), ("+",)) if t_.strip()]
        if len(terms) < 2:
            return False
        vals = [sp.nsimplify(parse_math(t_)) for t_ in terms]
        last = sp.nsimplify(parse_math(m.group(2)))
        if not all(v.is_Rational for v in vals + [last]):
            return False
        g = _guess_sequence(vals) if len(vals) >= 3 else {"kind": "arith", "u": vals[0] + (vals[1] - vals[0]) * Symbol("n", integer=True, nonnegative=True)}
        if not g or g.get("u") is None or g["kind"] not in ("arith", "geo", "poly"):
            raise ParseError(T("Je ne reconnais pas de règle simple pour la suite %(s)s.", s=", ".join(txt(v) for v in vals)))
        u = g["u"]
        n = next(iter(u.free_symbols))
        N = None
        for k in range(len(vals) - 1, 10 ** 5):
            if u.subs(n, k) == last:
                N = k
                break
            if g["kind"] != "poly" and abs(u.subs(n, k)) > abs(last) * 10 + 10:
                break
        if N is None:
            raise ParseError(T("Le dernier terme %(l)s n'appartient pas à la suite %(s)s.", l=txt(last), s=", ".join(txt(v) for v in vals)))
        total = sp.summation(u, (n, 0, N))
        res.interpretation(" + ".join(tex(v) for v in vals) + r" + \cdots + " + tex(last), " + ".join(txt(v) for v in vals) + f" + … + {txt(last)}")
        res.add(T("Résultat"), item(sp.Integer(total) if total.is_Integer else total), primary=True)
        kind_txt = {"arith": T("arithmétique"), "geo": T("géométrique")}.get(g["kind"])
        why = g.get("why") or (T("Différence constante entre deux termes consécutifs : %(r)s.", r=txt(vals[1] - vals[0])) if g["kind"] == "arith" else
                               T("Rapport constant entre deux termes consécutifs : %(q)s.", q=txt(vals[1] / vals[0])) if g["kind"] == "geo" else "")
        res.add(T("Méthode"), ([note(why)] if why else []) + [
                               item(latex=rf"\sum_{{k=0}}^{{{N}}} {paren_tex(u.subs(n, Symbol('k')))} = {tex(total)}",
                                    text=f"Σ(k=0..{N}) {('(%s)' if u.is_Add else '%s') % txt(u.subs(n, Symbol('k')))} = {txt(total)}",
                                    caption=T("%(c)s termes", c=N + 1))]
                + ([note(T("Somme des termes d'une suite %(k)s : nombre de termes × (premier + dernier) / 2.", k=kind_txt))]
                   if g["kind"] == "arith" else
                   [note(T("Somme des termes d'une suite %(k)s : premier terme × (1 − q^nombre de termes) / (1 − q).", k=kind_txt))]
                   if g["kind"] == "geo" else []))
        return True
    return False


def _ex_numbers(q, low, res):
    m = (re.match(r"^(\d+)\s+est-il\s+premier\s+avec\s+(\d+)$", low)
         or re.match(r"^(\d+)\s+et\s+(\d+)\s+sont-ils\s+premiers\s+entre\s+eux$", low)
         or re.match(r"^(?:are\s+)?(\d+)\s+and\s+(\d+)\s+(?:are\s+)?(?:coprime|relatively\s+prime)$", low)
         or re.match(r"^(?:is\s+)?(\d+)\s+(?:is\s+)?(?:coprime|relatively\s+prime)\s+(?:to|with)\s+(\d+)$", low))
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    d = sp.gcd(a, b)
    res.interpretation(rf"\gcd({a}, {b})", f"gcd({a}, {b})")
    res.add(T("Résultat"), note(T("Oui : %(a)s et %(b)s sont premiers entre eux.", a=a, b=b) if d == 1 else
                                T("Non : %(a)s et %(b)s ont %(d)s comme diviseur commun.", a=a, b=b, d=d)), primary=True)
    res.add(T("PGCD"), item(latex=rf"\operatorname{{pgcd}}({a}, {b}) = {d}" if _lang_is_fr() else rf"\gcd({a}, {b}) = {d}",
                            text=f"{pick('pgcd', 'gcd')}({a}, {b}) = {d}"))
    return True


_CARD_KIND = [(r"as|aces?", 4, 4), (r"rois?|kings?", 4, 4), (r"dames?|reines?|queens?", 4, 4), (r"valets?|jacks?", 4, 4),
              (r"c(?:oe|œ)urs?|hearts?|piques?|spades?|carreaux|diamonds?|tr[èe]fles?|clubs?", 13, 8),
              (r"figures?|face\s+cards?", 12, 12), (r"cartes\s+rouges|red\s+cards|cartes\s+noires|black\s+cards", 26, 16)]


def _ex_counting(q, low, res):
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+mains\s+de\s+(\d+)\s+cartes\s+(?:\(?\s*(?:parmi|d'un\s+jeu\s+de|dans\s+un\s+jeu\s+de)\s+(32|52)\s+cartes\s*\)?\s+)?"
                  r"(?:contenant|avec|ayant|comportant|qui\s+contiennent)\s+exactement\s+(\d+)\s+(.+?)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+(\d+)[- ]card\s+hands\s+(?:from\s+a\s+(32|52)[- ]card\s+deck\s+)?(?:with|containing|having)\s+exactly\s+"
                     r"(\d+)\s+(.+?)$", low))
    if m:
        n_, deck, k_, what = int(m.group(1)), int(m.group(2) or 52), int(m.group(3)), m.group(4).strip()
        kind = next(((K52 if deck == 52 else K32) for pat, K52, K32 in _CARD_KIND if re.fullmatch(pat, what)), None)
        if kind is None or n_ > deck or k_ > n_:
            return False
        ways = sp.binomial(kind, k_) * sp.binomial(deck - kind, n_ - k_)
        total = sp.binomial(deck, n_)
        res.interpretation(T(r"\text{mains de %(n)s cartes (jeu de %(d)s) avec exactement %(k)s %(w)s}", n=n_, d=deck, k=k_, w=what),
                           T("mains de %(n)s cartes (jeu de %(d)s) avec exactement %(k)s %(w)s", n=n_, d=deck, k=k_, w=what))
        res.add(T("Résultat"), item(sp.Integer(ways)), primary=True)
        res.add(T("Formule"), item(latex=rf"\binom{{{kind}}}{{{k_}}} \binom{{{deck - kind}}}{{{n_ - k_}}} = {sp.binomial(kind, k_)} \times "
                                         rf"{sp.binomial(deck - kind, n_ - k_)} = {ways}",
                                   text=f"C({kind}, {k_}) × C({deck - kind}, {n_ - k_}) = {ways}",
                                   caption=T("%(k)s cartes parmi les %(K)s voulues, les autres parmi les %(R)s restantes", k=k_, K=kind, R=deck - kind)))
        res.add(T("Probabilité"), eq_item(Symbol("P"), ways / total, caption=T("sur %(t)s mains possibles", t=total)))
        return True
    # « nombre de mots de 5 lettres (distinctes) (sur un alphabet de 10 lettres) », "how many 5-letter words can be formed":
    # without an alphabet, the 26 Latin letters
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de|combien\s+(?:y\s+a-t-il\s+)?de)\s+mots\s+de\s+(?P<k>\d+)\s+lettres"
                  r"(?P<d1>\s+(?:distinctes|toutes\s+diff[ée]rentes))?(?:\s+(?:avec|sur|form[ée]s\s+avec|[àa]\s+partir\s+de|dans)\s+"
                  r"(?:l'|un\s+)?alphabet\s+(?:de\s+|à\s+)?(?P<n>\d+)\s+lettres)?(?P<d2>\s+sans\s+r[ée]p[ée]tition)?"
                  r"(?:\s+(?:peut-on\s+(?:former|[ée]crire)|existe-t-il|y\s+a-t-il|possibles?))?$", low)
         or re.match(r"^(?:(?:the\s+)?number\s+of|how\s+many)\s+(?:(?P<k>\d+)[- ]letter\s+words|words\s+of\s+(?P<k2>\d+)\s+letters)"
                     r"(?P<d1>\s+with\s+(?:distinct|different)\s+letters)?(?:\s+(?:from|over|with|using)\s+(?:an?\s+|the\s+)?"
                     r"(?P<n>\d+)[- ]letter\s+alphabet)?(?P<d2>\s+without\s+repetition)?"
                     r"(?:\s+(?:can\s+(?:be\s+(?:formed|made|written)|you\s+(?:form|make|write))|are\s+there|are\s+possible|exist))?$", low))
    if m:
        g = m.groupdict()
        k_, n_ = int(g["k"] or g.get("k2")), int(g["n"] or 26)
        distinct = bool(g["d1"] or g["d2"])
        if k_ > 1000 or (distinct and k_ > n_):
            return False
        v = sp.ff(n_, k_) if distinct else sp.Integer(n_) ** k_
        res.interpretation(T(r"\text{mots de %(k)s lettres sur un alphabet de %(n)s lettres}", k=k_, n=n_),
                           T("mots de %(k)s lettres sur un alphabet de %(n)s lettres", k=k_, n=n_))
        res.add(T("Résultat"), item(sp.Integer(v)), primary=True)
        res.add(T("Formule"), item(latex=rf"A_{{{n_}}}^{{{k_}}} = \frac{{{n_}!}}{{{n_ - k_}!}} = {v}" if distinct else rf"{n_}^{{{k_}}} = {v}",
                                   text=f"{n_}!/{n_ - k_}! = {v}" if distinct else f"{n_}^{k_} = {v}",
                                   caption=T("lettres toutes différentes : arrangements") if distinct else
                                   T("chaque lettre se choisit librement : %(n)s possibilités par position", n=n_)))
        if not g["n"]:
            res.add(T("Convention"), note(T("Un mot est ici une suite quelconque de lettres de l'alphabet latin (26 lettres), qu'elle ait un sens ou non.")))
        return True
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+fa[cç]ons\s+(?:de\s+ranger|d'ordonner|de\s+placer|d'aligner|d'asseoir|de\s+disposer)\s+(\d+)\s+(\w+)"
                  r"(\s+(?:sur\s+une\s+[ée]tag[èe]re|en\s+ligne|c[oô]te\s+[àa]\s+c[oô]te|dans\s+une\s+file|sur\s+un\s+banc|"
                  r"autour\s+d'une\s+table(?:\s+ronde)?))?$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+ways\s+to\s+(?:arrange|order|line\s+up|seat)\s+(\d+)\s+(\w+)"
                     r"(\s+(?:on\s+a\s+shelf|in\s+a\s+(?:row|line)|around\s+a\s+(?:round\s+)?table))?$", low))
    if m:
        n_ = int(m.group(1))
        if n_ > 1000:
            return False
        circle = bool(m.group(3) and re.search(r"table|around", m.group(3)))
        v = sp.factorial(n_ - 1) if circle else sp.factorial(n_)
        res.interpretation(rf"{n_ - 1}!" if circle else rf"{n_}!", f"{n_ - 1}!" if circle else f"{n_}!")
        res.add(T("Résultat"), item(sp.Integer(v)), primary=True)
        res.add(T("Formule"), note(T("Autour d'une table ronde, seules les positions relatives comptent : (n − 1)! = %(v)s.", v=v) if circle else
                                   T("Permutations de %(n)s objets : %(n)s! = %(v)s.", n=n_, v=v)))
        return True
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+tirages\s+(successifs\s+|simultan[ée]s\s+)?de\s+(\d+)\s+(?:boules|jetons|cartes|objets|[ée]l[ée]ments)\s+"
                  r"parmi\s+(\d+)\s*,?\s*(.*)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+(successive\s+|simultaneous\s+)?draws\s+of\s+(\d+)\s+(?:balls|tokens|cards|objects|items)\s+"
                     r"(?:from|among|out\s+of)\s+(\d+)\s*,?\s*(.*)$", low))
    if m:
        k_, n_, how = int(m.group(2)), int(m.group(3)), (m.group(1) or "") + " " + m.group(4)
        if k_ > 1000 or n_ > 10 ** 6:
            return False
        repl = bool(re.search(r"avec\s+remise|with\s+replacement", how))
        ordered = bool(re.search(r"avec\s+ordre|ordonn|successi|with\s+order|ordered", how)) and not re.search(r"sans\s+ordre|without\s+order", how)
        if re.search(r"simultan", how) or re.search(r"sans\s+ordre|without\s+order|unordered", how):
            ordered = False
        if repl:
            v, lt, tt, cap = sp.Integer(n_) ** k_, rf"{n_}^{{{k_}}}", f"{n_}^{k_}", T("avec remise : %(k)s-listes", k=k_)
        elif ordered:
            v, lt, tt, cap = sp.ff(n_, k_), rf"A_{{{n_}}}^{{{k_}}} = \frac{{{n_}!}}{{{n_ - k_}!}}", f"{n_}!/{n_ - k_}!", T("sans remise, avec ordre : arrangements")
        else:
            v, lt, tt, cap = sp.binomial(n_, k_), rf"\binom{{{n_}}}{{{k_}}}", f"C({n_}, {k_})", T("sans remise et sans ordre : combinaisons")
        if k_ > n_ and not repl:
            return False
        res.interpretation(tt, tt)
        res.add(T("Résultat"), item(sp.Integer(v)), primary=True)
        res.add(T("Formule"), item(latex=f"{lt} = {v}", text=f"{tt} = {v}", caption=cap))
        return True
    return False


def _ex_probability(q, low, res):
    m = (re.match(r"^(?:l'\s*|un\s+)?arbre\s+(?:pond[ée]r[ée]\s+|de\s+probabilit[ée]s?\s+)?(?:pour\s+|de\s+|d'\s*)?(?:un\s+sch[ée]ma\s+de\s+bernoulli\s+(?:de\s+|à\s+)?)?"
                  r"(\d+)\s+(?:[ée]preuves(?:\s+de\s+bernoulli)?(?:\s+identiques\s+et\s+ind[ée]pendantes)?|r[ée]p[ée]titions|lancers?|jets?|tirages?(?:\s+avec\s+remise)?|essais)"
                  r"(\s+d'une\s+pi[èe]ce(?:\s+[ée]quilibr[ée]e)?)?(?:\s*,?\s*(?:de\s+param[èe]tre|avec|o[uù]|et)?\s*(?:p\s*=\s*)?([\d.,/]+))?$", low)
         or re.match(r"^(?:a\s+|the\s+)?(?:probability\s+)?tree(?:\s+diagram)?\s+(?:for|of)\s+(\d+)\s+(?:independent\s+)?(?:bernoulli\s+trials|trials|"
                     r"(coin\s+)?(?:tosses|flips)|draws\s+with\s+replacement)(?:\s*,?\s*(?:with\s+)?(?:p\s*=\s*|probability\s+of\s+success\s+)?([\d./]+))?$", low))
    if m:
        n_ = int(m.group(1))
        coin = bool(m.group(2)) or bool(re.search(r"lancers?\s+d'une\s+pi|coin", low))
        if not 1 <= n_ <= 4:
            raise ParseError(T("L'arbre est dessiné pour 1 à 4 épreuves ; au-delà, utilisez la loi binomiale B(n, p)."))
        if m.group(3):
            p = sp.nsimplify(m.group(3).replace(",", "."), rational=True)
        elif coin:
            p = S.Half
        else:
            raise ParseError(T("Précisez la probabilité de succès, par ex. « arbre pour 3 épreuves de Bernoulli de paramètre 0,3 »."))
        if not 0 < p < 1:
            return False
        succ, fail = (pick("P", "H"), pick("F", "T")) if coin else ("S", r"\bar{S}")

        def grow(path, depth):
            kids = []
            for ok, lab, w in ((True, succ, p), (False, fail, 1 - p)):
                node = {"label": lab, "plabel": _tree_num(w)}
                seq = path + [ok]
                if depth + 1 < n_:
                    node["children"] = grow(seq, depth + 1)
                else:
                    k_ = sum(seq)
                    word = "".join(succ if b else (fail if not coin else fail) for b in seq)
                    node["llabel"] = rf"{word} : {_tree_num(p ** k_ * (1 - p) ** (n_ - k_))}" if _lang_is_fr() else \
                        rf"{word}: {_tree_num(p ** k_ * (1 - p) ** (n_ - k_))}"
                kids.append(node)
            return kids

        res.interpretation(T(r"\text{%(n)s épreuves de Bernoulli indépendantes},\ p = %(p)s", n=n_, p=_tree_num(p)),
                           T("%(n)s épreuves de Bernoulli indépendantes, p = %(p)s", n=n_, p=_tree_txt(p)))
        pw = lambda v: _tree_num(v) if "frac" not in _tree_num(v) else rf"\left({_tree_num(v)}\right)"
        res.add(T("Arbre pondéré"), {"type": "tree", "aria": T("Arbre pondéré"), "root": {"children": grow([], 0)}}, primary=True)
        law = [item(latex=rf"P(X = {k_}) = \binom{{{n_}}}{{{k_}}} \times {pw(p)}^{{{k_}}} \times {pw(1 - p)}^{{{n_ - k_}}} = "
                          rf"{_tree_num(sp.binomial(n_, k_) * p ** k_ * (1 - p) ** (n_ - k_))}",
                    text=f"P(X = {k_}) = {_tree_txt(sp.binomial(n_, k_) * p ** k_ * (1 - p) ** (n_ - k_))}")
               for k_ in range(n_ + 1)]
        res.add(T("Loi du nombre de succès X"), law)
        res.add(T("Méthode"), note(T("Chaque chemin a pour probabilité le produit des poids de ses branches ; %(k)s chemins à k succès "
                                     "ont tous la même probabilité, d'où le coefficient binomial : X suit la loi B(%(n)s, %(p)s).",
                                     k="C(n, k)", n=n_, p=_tree_txt(p))))
        return True
    m = (re.match(r"^(?:le\s+)?nombre\s+(?:minimal\s+)?de\s+(?:tirages|lancers|essais|r[ée]p[ée]titions|parties)\s+(?:n[ée]cessaires?\s+)?pour\s+que\s+"
                  r"(?:la\s+)?(?:p\s*\(\s*au\s+moins\s+un\s+succ[èe]s\s*\)|probabilit[ée]\s+d'(?:avoir|obtenir)\s+au\s+moins\s+un\s+succ[èe]s)\s*"
                  r"(?:>|≥|>=|d[ée]passe|soit\s+sup[ée]rieure\s+[àa])\s*([\d.]+)\s*(%?)\s*,?\s*(?:avec|sachant\s+que|si|quand)\s+p\s*=\s*([\d.]+)$", low)
         or re.match(r"^(?:the\s+)?(?:minimum\s+)?number\s+of\s+(?:trials|draws|tosses|attempts)\s+(?:needed\s+)?(?:so\s+that|for)\s+"
                     r"(?:the\s+)?(?:p\s*\(\s*at\s+least\s+one\s+success\s*\)|probability\s+of\s+at\s+least\s+one\s+success)\s*"
                     r"(?:>|≥|>=|exceeds|to\s+exceed|is\s+above)\s*([\d.]+)\s*(%?)\s*,?\s*(?:with|if|when)\s+p\s*=\s*([\d.]+)$", low))
    if m:
        s_ = sp.nsimplify(m.group(1)) / (100 if m.group(2) else 1)
        p = sp.nsimplify(m.group(3))
        if not (0 < s_ < 1 and 0 < p < 1):
            return False
        bound = sp.log(1 - s_) / sp.log(1 - p)
        n_ = int(sp.floor(bound)) + 1
        res.interpretation(rf"1 - (1 - {tex(p)})^n > {tex(s_)}", f"1 - (1 - {txt(p)})^n > {txt(s_)}")
        res.add(T("Résultat"), item(latex=rf"n \geq {n_}", text=f"n ≥ {n_}"), primary=True)
        res.add(T("Méthode"), [item(latex=rf"P(\text{{{T('au moins un succès')}}}) = 1 - (1 - p)^n", text=f"P = 1 - (1 - p)^n",
                                    caption=T("événement contraire : aucun succès")),
                               item(latex=rf"(1 - {tex(p)})^n < 1 - {tex(s_)} \iff n > \frac{{\ln(1 - {tex(s_)})}}{{\ln(1 - {tex(p)})}} \approx {float(bound):.6g}",
                                    text=f"(1 - {txt(p)})^n < {txt(1 - s_)} ⟺ n > ln({txt(1 - s_)})/ln({txt(1 - p)}) ≈ {float(bound):.6g}",
                                    caption=T("ln(1 − p) < 0 : le sens de l'inégalité change"))])
        return True
    m = (re.match(r"^x\s+(?:uniforme|suit\s+(?:la|une)\s+loi\s+uniforme|est\s+uniforme)\s+sur\s+\{\s*(-?\d+)\s*,\s*(?:\.\.\.|…)\s*,\s*(-?\d+)\s*\}\s*,?\s*"
                  r"(?:calculer\s+)?(e|v|esp[ée]rance\s+de|variance\s+de)\s*\(?\s*(.+?)\s*\)?$", q, re.I)
         or re.match(r"^x\s+(?:is\s+)?uniform(?:ly\s+distributed)?\s+on\s+\{\s*(-?\d+)\s*,\s*(?:\.\.\.|…)\s*,\s*(-?\d+)\s*\}\s*,?\s*(?:find\s+)?"
                     r"(e|v|mean\s+of|variance\s+of)\s*\(?\s*(.+?)\s*\)?$", q, re.I))
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        if not a <= b or b - a > 10 ** 4:
            return False
        X = Symbol("X")
        g = parse_math(m.group(4), local={"X": X})
        if g.free_symbols - {X}:
            return False
        vals = [g.subs(X, k) for k in range(a, b + 1)]
        mean = sp.nsimplify(sum(vals, S.Zero) / len(vals))
        is_var = m.group(3).lower().startswith("v")
        if is_var:
            mean = sp.nsimplify(sum(((v - mean) ** 2 for v in vals), S.Zero) / len(vals))
        lbl = rf"V({tex(g)})" if is_var else rf"E({tex(g)})"
        res.interpretation(rf"X \sim \mathcal{{U}}(\{{{a}, \ldots, {b}\}}),\quad {lbl}", f"X ~ U({{{a}, …, {b}}}), {'V' if is_var else 'E'}({txt(g)})")
        res.add(T("Résultat"), eq_item(lbl, mean, label=f"{'V' if is_var else 'E'}({txt(g)})"), primary=True)
        if not is_var:
            res.add(T("Calcul"), item(latex=rf"\frac{{1}}{{{b - a + 1}}} \sum_{{k={a}}}^{{{b}}} {tex(g.subs(X, Symbol('k')))}",
                                      text=f"(1/{b - a + 1}) Σ(k={a}..{b}) {txt(g.subs(X, Symbol('k')))}",
                                      caption=T("transfert : chaque valeur a la probabilité 1/%(n)s", n=b - a + 1)))
        return True
    m = (re.match(r"^(?:la\s+)?covariance\s+de\s+X\s+et\s+(?:de\s+)?Y\s+(?:si|sachant\s+que|avec|lorsque)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?covariance\s+of\s+X\s+and\s+Y\s+(?:if|given|with|when)\s+(.+)$", q, re.I))
    if m:
        vals = {re.sub(r"\s+", "", k).upper(): sp.nsimplify(parse_math(v)) for k, v in
                re.findall(r"E\s*\(\s*([XY]\s*\*?\s*[XY]?)\s*\)\s*=\s*(-?[\d./]+)", m.group(1))}
        vals = {k.replace("*", ""): v for k, v in vals.items()}
        if "YX" in vals:
            vals["XY"] = vals.pop("YX")
        if not {"XY", "X", "Y"} <= set(vals):
            raise ParseError(T("Donnez E(XY), E(X) et E(Y), par ex. « E(XY) = 3, E(X) = 1, E(Y) = 2 »."))
        c = vals["XY"] - vals["X"] * vals["Y"]
        res.interpretation(r"\operatorname{Cov}(X, Y)", "Cov(X, Y)")
        res.add(T("Résultat"), item(latex=rf"\operatorname{{Cov}}(X, Y) = {tex(c)}", text=f"Cov(X, Y) = {txt(c)}"), primary=True)
        res.add(T("Formule"), item(latex=rf"\operatorname{{Cov}}(X, Y) = E(XY) - E(X)\,E(Y) = {tex(vals['XY'])} - {paren_tex(vals['X'])} \times {paren_tex(vals['Y'])}",
                                   text=f"Cov(X, Y) = E(XY) - E(X) E(Y) = {txt(vals['XY'])} - {txt(vals['X'])} × {txt(vals['Y'])}"))
        if c != 0:
            res.add(T("Remarque"), note(T("Une covariance non nulle montre que X et Y ne sont pas indépendantes.")))
        return True
    m = (re.match(r"^(?:l')?in[ée]galit[ée]\s+de\s+(?:bienaym[ée][- ])?tch[ée]bych(?:e|ev)f?\s+(?:avec|pour|si)?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:bienaym[ée][- ])?chebyshev(?:'s)?\s+inequality\s+(?:with|for|if)?\s*(.+)$", low))
    if m:
        txt_ = m.group(1)
        # « V(X) = 25 », « standard deviation 5 », « mean of 50 », and the deviation as « a = 10 » or P(|X − 50| ≥ 10)
        mv = re.search(r"(?:v\s*\(\s*x\s*\)|var\s*\(\s*x\s*\)|variance)\s*(?:=|of|de)?\s*([\d./]+)", txt_)
        ms = re.search(r"(?:σ|sigma|[ée]cart[- ]type|standard\s+deviation)\s*(?:=|of|de)?\s*([\d./]+)", txt_)
        ma = (re.search(r"(?:\ba|\bt|\bε|epsilon|\bk)\s*=\s*([\d./]+)", txt_)
              or re.search(r"p\s*\(\s*\|\s*x\s*-\s*[^|]+\|\s*(?:>=|≥|>)\s*([\d./]+)\s*\)", txt_))
        me = re.search(r"(?:e\s*\(\s*x\s*\)|esp[ée]rance|mean|moyenne|μ|mu)\s*(?:=|of|de)?\s*(-?[\d./]+)", txt_)
        mk = re.fullmatch(r"\s*k\s*=\s*([\d./]+)\s*", txt_)
        if mk and not (mv or ms):            # the k σ form: P(|X − μ| ≥ k σ) ≤ 1/k²
            k = sp.nsimplify(mk.group(1))
            if k <= 0:
                return False
            bound = 1 / k ** 2
            res.interpretation(rf"P(|X - \mu| \geq {tex(k)}\,\sigma)", f"P(|X - μ| ≥ {txt(k)} σ)")
            res.add(T("Résultat"), item(latex=rf"P(|X - \mu| \geq {tex(k)}\,\sigma) \leq \frac{{1}}{{k^2}} = {tex(bound)}"
                                              + ("" if bound.is_Integer else rf" \approx {float(bound):.4g}"),
                                        text=f"P(|X - μ| ≥ {txt(k)} σ) ≤ 1/k² = {txt(bound)}" + ("" if bound.is_Integer else f" ≈ {float(bound):.4g}")), primary=True)
            if bound < 1:
                res.add(T("Conséquence"), item(latex=rf"P(|X - \mu| < {tex(k)}\,\sigma) \geq {tex(1 - bound)}",
                                               text=f"P(|X - μ| < {txt(k)} σ) ≥ {txt(1 - bound)}",
                                               caption=T("pour toute loi de variance finie")))
            res.add(T("Comparaison avec la loi normale"), note(T("Pour une loi normale, P(|X − μ| ≥ %(k)s σ) ≈ %(p)s : la borne de Tchebychev "
                                                                 "est valable pour toute loi, mais souvent large.", k=txt(k),
                                                                 p=f"{float(sp.erfc(k / sp.sqrt(2))):.4g}")))
            return True
        if not (mv or ms) or not ma:
            raise ParseError(T("Donnez la variance et l'écart a, par ex. « V(X) = 4 et a = 3 »."))
        V = sp.nsimplify(mv.group(1)) if mv else sp.nsimplify(ms.group(1)) ** 2
        a = sp.nsimplify(ma.group(1))
        if a <= 0:
            return False
        mu = me.group(1) if me else "E(X)"
        res.interpretation(rf"P(|X - {mu}| \geq {tex(a)})", f"P(|X - {mu}| ≥ {txt(a)})")
        bound = V / a ** 2
        res.add(T("Résultat"), item(latex=rf"P(|X - {mu}| \geq {tex(a)}) \leq \frac{{V(X)}}{{a^2}} = {tex(bound)}" +
                                          ("" if bound.is_Integer else rf" \approx {float(bound):.4g}"),
                                    text=f"P(|X - {mu}| ≥ {txt(a)}) ≤ V(X)/a² = {txt(bound)}" + ("" if bound.is_Integer else f" ≈ {float(bound):.4g}")),
                primary=True)
        if bound >= 1:
            res.add(T("Remarque"), note(T("La borne vaut au moins 1 : l'inégalité n'apprend rien ici.")))
        else:
            res.add(T("Conséquence"), item(latex=rf"P(|X - {mu}| < {tex(a)}) \geq {tex(1 - bound)}", text=f"P(|X - {mu}| < {txt(a)}) ≥ {txt(1 - bound)}"))
        return True
    return False


def _ex_rates(q, low, res):
    up = r"(hausse|augmentation|baisse|diminution|remise|r[ée]duction|increase|rise|decrease|drop|discount)"
    m = (re.match(r"^(?:le\s+)?taux\s+(?:d'[ée]volution\s+)?moyen(?:\s+annuel|\s+mensuel)?\s+(?:pour|correspondant\s+[àa]|d'|de)\s*(?:une\s+)?" + up +
                  r"\s+(?:globale\s+|totale\s+)?de\s+([\d.]+)\s*%\s+en\s+(\d+)\s+(ans|ann[ée]es|mois|jours|semaines|p[ée]riodes)$", low)
         or re.match(r"^(?:the\s+)?average\s+(?:annual\s+|monthly\s+)?(?:growth\s+)?rate\s+(?:for|of)\s+(?:an?\s+)?(?:overall\s+)?(?:([\d.]+)\s*%\s+" + up +
                     r"|" + up + r"\s+of\s+([\d.]+)\s*%)\s+(?:over|in)\s+(\d+)\s+(years|months|days|weeks|periods)$", low))
    if m:
        g = [x_ for x_ in m.groups() if x_]
        word = next(x_ for x_ in g if re.fullmatch(up, x_))
        pct = sp.nsimplify(next(x_ for x_ in g if re.fullmatch(r"[\d.]+", x_) and x_ != g[-2]))
        n_ = int(g[-2])
        sign = -1 if re.match(r"baisse|diminution|remise|r[ée]duction|decrease|drop|discount", word) else 1
        cm = 1 + sign * pct / 100
        t = cm ** sp.Rational(1, n_) - 1
        res.interpretation(rf"\left({tex(cm)}\right)^{{1/{n_}}} - 1", f"({txt(cm)})^(1/{n_}) - 1")
        res.add(T("Résultat"), item(latex=rf"t \approx {float(t) * 100:.4g}\ \%", text=f"t ≈ {float(t) * 100:.4g} %"), primary=True)
        res.add(T("Méthode"), [item(latex=rf"(1 + t)^{{{n_}}} = {tex(cm)}", text=f"(1 + t)^{n_} = {txt(cm)}",
                                    caption=T("même coefficient multiplicateur à chaque période")),
                               item(latex=rf"t = {paren_tex(cm)}^{{1/{n_}}} - 1", text=f"t = ({txt(cm)})^(1/{n_}) - 1")])
        return True
    m = (re.match(r"^(?:le\s+)?coefficient\s+multiplicateur\s+(?:associ[ée]\s+[àa]\s+|d'|de\s+|pour\s+|correspondant\s+[àa]\s+)?(?:une\s+)?" + up +
                  r"\s+de\s+([\d.]+)\s*%$", low)
         or re.match(r"^(?:the\s+)?multiplier\s+(?:for|of)\s+(?:an?\s+)?(?:([\d.]+)\s*%\s+" + up + r"|" + up + r"\s+of\s+([\d.]+)\s*%)$", low))
    if m:
        g = [x_ for x_ in m.groups() if x_]
        word = next(x_ for x_ in g if re.fullmatch(up, x_))
        pct = sp.nsimplify(next(x_ for x_ in g if re.fullmatch(r"[\d.]+", x_)))
        sign = -1 if re.match(r"baisse|diminution|remise|r[ée]duction|decrease|drop|discount", word) else 1
        cm = 1 + sign * pct / 100
        res.interpretation(rf"1 {'-' if sign < 0 else '+'} \frac{{{tex(pct)}}}{{100}}", f"1 {'-' if sign < 0 else '+'} {txt(pct)}/100")
        res.add(T("Résultat"), item(latex=_decimal(cm)[1], text=_decimal(cm)[1]), primary=True)
        return True
    m = (re.match(r"^(?:le\s+|la\s+)?(?:prix|valeur|montant)\s+(?:initial|initiale|de\s+d[ée]part|avant)\s+(?:si|sachant\s+que|quand)\s+(?:le\s+|la\s+)?"
                  r"(?:prix|valeur|montant)\s+apr[èe]s\s+(?:une\s+)?" + up + r"\s+de\s+([\d.]+)\s*%\s+(?:est\s+de|est|vaut)\s+([\d.]+)\s*(€|\$|euros?)?$", low)
         or re.match(r"^(?:the\s+)?(?:original|initial)\s+(?:price|value|amount)\s+(?:if|when|given\s+that)\s+(?:the\s+)?(?:price|value|amount)\s+after\s+"
                     r"(?:an?\s+)?([\d.]+)\s*%\s+" + up + r"\s+is\s+\$?([\d.]+)\s*(\$|€|dollars?|euros?)?$", low))
    if m:
        g = list(m.groups())
        if re.fullmatch(r"[\d.]+", g[0]):          # English order: percent, word, value
            pct, word, final, unit = g[0], g[1], g[2], g[3]
        else:
            word, pct, final, unit = g[0], g[1], g[2], g[3]
        pct, final = sp.nsimplify(pct), sp.nsimplify(final)
        sign = -1 if re.match(r"baisse|diminution|remise|r[ée]duction|decrease|drop|discount", word) else 1
        cm = 1 + sign * pct / 100
        v0 = final / cm
        u = f" {unit}" if unit else ""
        res.interpretation(rf"\frac{{{tex(final)}}}{{{_decimal(cm)[1]}}}", f"{txt(final)} / {_decimal(cm)[1]}")
        res.add(T("Résultat"), item(latex=f"{_decimal(v0)[1]}{u}", text=f"{_decimal(v0)[1]}{u}"), primary=True)
        res.add(T("Méthode"), note(T("On divise par le coefficient multiplicateur %(c)s (et non on retire %(p)s %%).", c=_decimal(cm)[1], p=txt(pct))))
        return True
    return False


def _ex_factor_over(q, low, res):
    m = re.match(r"^(?:factori[sz]e[rz]?|factor)\s+(.+?)\s+(?:dans|sur|over|in)\s+(?:the\s+)?(ℝ|r|ℂ|c|reals|real\s+numbers|complex(?:es|\s+numbers)?)$", q, re.I)
    if not m:
        return False
    f = parse_math(m.group(1))
    if len(f.free_symbols) != 1 or not f.is_polynomial():
        return False
    x = next(iter(f.free_symbols))
    real = m.group(2).lower() in ("ℝ", "r", "reals", "real numbers")
    P = sp.Poly(f, x)
    rts = sp.roots(P)
    if sum(rts.values()) != P.degree():
        raise ParseError(T("Les racines de ce polynôme ne s'expriment pas simplement."))
    factors, done = [], set()
    for r, k in rts.items():
        if r in done:
            continue
        if real and not r.is_real:
            c = sp.conjugate(r)
            done |= {r, c}
            quad = sp.expand(x ** 2 - sp.radsimp(2 * sp.re(r)) * x + sp.radsimp(sp.expand(sp.re(r) ** 2 + sp.im(r) ** 2)))
            factors.append(quad if k == 1 else sp.Pow(quad, k, evaluate=False))
        else:
            done.add(r)
            lin = x - r
            factors.append(lin if k == 1 else sp.Pow(lin, k, evaluate=False))
    lc = P.LC()
    prod = sp.Mul(*([lc] if lc != 1 else []), *factors, evaluate=False)
    if sp.expand(sp.Mul(*([lc] if lc != 1 else []), *factors) - f) != 0:
        raise ParseError(T("Les racines de ce polynôme ne s'expriment pas simplement."))
    res.interpretation(rf"{tex(f)}\quad ({pick('dans', 'over')}\ {'\\mathbb{R}' if real else '\\mathbb{C}'})", f"{txt(f)} ({'ℝ' if real else 'ℂ'})")
    res.add(T("Factorisation"), item(latex=f"{tex(f)} = {tex(prod)}", text=f"{txt(f)} = {txt(prod)}"), primary=True)
    res.add(T("Racines"), [eq_item(x, r_, caption=T("multiplicité %(k)s", k=k) if k > 1 else None) for r_, k in rts.items()])
    if real:
        res.add(T("Méthode"), note(T("Dans ℝ, chaque paire de racines complexes conjuguées r, r̄ donne le facteur x² − 2 Re(r) x + |r|², sans racine réelle.")))
    return True


def _ex_approx_root(q, low, res):
    m = (re.match(r"^(?:une\s+|donner\s+une\s+)?valeur\s+approch[ée]e\s+(?:de\s+la\s+solution|des\s+solutions|de\s+la\s+racine|des\s+racines|du\s+r[ée]el\s+\w+)"
                  r"\s+(?:de\s+(?:l'\s*[ée]quation\s+)?|d'\s*)(.+?=.+?)(?:\s+(?:à|a)\s+(.+?)\s+pr[èe]s)?$", q, re.I)
         or re.match(r"^(?:approximate|an\s+approximate\s+value\s+of)\s+(?:the\s+)?(?:solutions?|roots?)\s+of\s+(.+?=.+?)"
                     r"(?:\s+(?:to\s+within|within|to\s+an\s+accuracy\s+of)\s+(.+))?$", q, re.I))
    if not m:
        return False
    rel = split_relation(m.group(1))
    if not rel or rel[1] != "=":
        return False
    e = parse_math(rel[0]) - parse_math(rel[2])
    if len(e.free_symbols) != 1:
        return False
    x = next(iter(e.free_symbols))
    eps = sp.nsimplify(parse_math(m.group(2))) if m.group(2) else sp.Rational(1, 1000)
    if not (0 < eps < 1):
        return False
    k = max(0, int(sp.ceiling(-sp.log(eps, 10))))
    if e.is_polynomial(x):
        roots = [sp.N(r_, 30) for r_ in sp.Poly(e, x).real_roots()]
    else:
        roots = sorted({round(float(r_), 12) for r_ in _numeric_roots_list(e, x)})
        roots = [sp.Float(r_, 15) for r_ in roots]
    if not roots:
        res.interpretation(rf"{tex(parse_display(rel[0]))} = {tex(parse_display(rel[2]))}", m.group(1))
        res.add(T("Résultat"), note(T("Aucune solution réelle trouvée.")), primary=True)
        return True
    res.interpretation(rf"{tex(parse_display(rel[0]))} = {tex(parse_display(rel[2]))}", m.group(1))
    out = []
    for r_ in roots:
        lo = sp.floor(r_ * 10 ** k) / sp.Integer(10) ** k
        hi = lo + sp.Rational(1, 10 ** k)
        fmt = lambda v: f"{float(v):.{k}f}"
        out.append(item(latex=rf"{fmt(lo)} < {tex(x)} < {fmt(hi)}", text=f"{fmt(lo)} < {x} < {fmt(hi)}",
                        caption=f"{x} ≈ {float(r_):.{k + 3}g}"))
    res.add(T("Encadrement"), out, primary=True)
    res.add(T("Méthode"), note(T("Encadrement d'amplitude %(e)s obtenu par balayage ou dichotomie : la fonction change de signe entre les deux bornes.",
                                 e=txt(eps))))
    return True


def _numeric_roots_list(e, x):
    f = sp.lambdify(x, e, "math")
    out = []
    grid = [i / 10 for i in range(-1000, 1001)]
    prev = None
    for a in grid:
        try:
            v = f(a)
        except (ValueError, ZeroDivisionError, OverflowError):
            prev = None
            continue
        if prev is not None and (v == 0 or (prev[1] < 0) != (v < 0)):
            try:
                out.append(sp.nsolve(e, x, (prev[0], a), solver="bisect"))
            except (ValueError, ZeroDivisionError, TypeError):
                pass
        prev = (a, v)
    return out


def _ex_aux_sequence(q, low, res):
    """« v_n = u_n - 4 avec u_{n+1} = 0,5 u_n + 2 : montrer que v est géométrique » (or arithmetic)."""
    m = re.match(r"^(?:soit\s+)?([a-z])_?\{?n\}?\s*=\s*(.+?)\s*(?:,|avec|où|where|with)\s+(?:la\s+suite\s+)?([a-z])_?\{?n\s*\+\s*1\}?\s*=\s*(.+?)\s*"
                 r"[,.;]?\s*(?:montrer\s+que|d[ée]montrer\s+que|prouver\s+que|show\s+that|prove\s+that)\s+(?:la\s+suite\s+)?\(?\1(?:_?n)?\)?\s+"
                 r"(?:est|is)\s+(?:une\s+suite\s+|an?\s+)?(g[ée]om[ée]trique|arithm[ée]tique|geometric|arithmetic)(?:\s+sequence)?$",
                 _subscripts_to_text(q), re.I)
    if not m:
        return False
    vname, vexpr, uname, rec, kind = m.groups()
    U, V = Symbol(uname), Symbol(vname)
    loc = {uname: U, vname: V}
    exact = lambda e_: e_.xreplace({fl: sp.nsimplify(fl, rational=True) for fl in e_.atoms(sp.Float)})
    vu = exact(parse_math(re.sub(rf"\b{uname}_?n\b", uname, vexpr), local=loc))          # v in terms of u
    g = exact(parse_math(re.sub(rf"\b{uname}_?n\b", uname, rec), local=loc))            # u_{n+1} in terms of u_n
    if vu.free_symbols - {U} or g.free_symbols - {U}:
        return False
    v_next = sp.simplify(vu.subs(U, g))                   # v_{n+1} = vu(g(u_n))
    geo = kind.lower().startswith(("g",))
    res.interpretation(rf"{vname}_n = {tex(vu.subs(U, Symbol(uname + '_n')))},\quad {uname}_{{n+1}} = {tex(g.subs(U, Symbol(uname + '_n')))}",
                       f"{vname}_n = {txt(vu.subs(U, Symbol(uname + '_n')))}, {uname}_(n+1) = {txt(g.subs(U, Symbol(uname + '_n')))}")
    un = Symbol(uname + "_n")
    hole = Symbol("zzhole")
    expanded = sp.expand(vu.subs(U, g)).subs(U, un)
    v_of_un = vu.subs(U, un)
    steps = [item(latex=rf"{vname}_{{n+1}} = {tex(vu.subs(U, Symbol(uname + '_{n+1}')))}",
                  text=f"{vname}_(n+1) = {txt(vu.subs(U, Symbol(uname + '_(n+1)')))}", caption=T("définition au rang n + 1")),
             item(latex="= " + tex(vu.subs(U, hole)).replace("zzhole", rf"\left({tex(g.subs(U, un))}\right)"),
                  text="= " + txt(vu.subs(U, hole)).replace("zzhole", f"({txt(g.subs(U, un))})"),
                  caption=T("on remplace %(u)s_(n+1) par son expression", u=uname)),
             item(latex=rf"= {tex(expanded)}", text=f"= {txt(expanded)}")]
    if geo:
        ratio = sp.simplify(v_next / vu)
        if ratio.has(U):
            res.add(T("Résultat"), note(T("La suite %(v)s n'est pas géométrique : le quotient %(v)s_(n+1) / %(v)s_n = %(e)s dépend de n.",
                                          v=vname, e=txt(ratio.subs(U, Symbol(uname + '_n'))))), primary=True)
            return True
        rt = txt(ratio) if ratio.is_Integer else f"({txt(ratio)})"
        if v_of_un != un and ratio != 1:
            steps.append(item(latex=rf"= {tex(ratio)}\left({tex(v_of_un)}\right)", text=f"= {rt} × ({txt(v_of_un)})",
                              caption=T("on met %(q)s en facteur", q=txt(ratio))))
        steps.append(item(latex=rf"= {tex(ratio)}\,{vname}_n", text=f"= {rt} {vname}_n",
                          caption=T("on reconnaît %(v)s_n", v=vname)))
        res.add(T("Résultat"), note(T("La suite %(v)s est géométrique de raison %(q)s.", v=vname, q=txt(ratio))), primary=True)
    else:
        diff_ = sp.simplify(v_next - vu)
        if diff_.has(U):
            res.add(T("Résultat"), note(T("La suite %(v)s n'est pas arithmétique : %(v)s_(n+1) − %(v)s_n = %(e)s dépend de n.",
                                          v=vname, e=txt(diff_.subs(U, Symbol(uname + '_n'))))), primary=True)
            return True
        if v_of_un != un and f"{txt(v_of_un)} + {txt(diff_)}" != txt(expanded):
            steps.append(item(latex=rf"= {tex(v_of_un)} + {paren_tex(diff_)}", text=f"= {txt(v_of_un)} + {txt(diff_)}"))
        steps.append(item(latex=rf"= {vname}_n + {paren_tex(diff_)}", text=f"= {vname}_n + {txt(diff_)}",
                          caption=T("on reconnaît %(v)s_n", v=vname)))
        res.add(T("Résultat"), note(T("La suite %(v)s est arithmétique de raison %(r)s.", v=vname, r=txt(diff_))), primary=True)
    res.add(T("Démonstration"), steps)
    return True


# ================================================================== trying the exercises in turn

def handle_exercises(q, res):
    """Textbook exercises (French lycée and first year), each sub-handler strictly anchored."""
    low = q.lower().replace("’", "'").strip()
    return bool(_ex_vectors(q, low, res) or _ex_planes(q, low, res) or _ex_complex_locus(q, low, res) or _ex_integrals(q, low, res)
                or _ex_sums(q, low, res) or _ex_numbers(q, low, res) or _ex_counting(q, low, res) or _ex_probability(q, low, res)
                or _ex_rates(q, low, res) or _ex_factor_over(q, low, res) or _ex_approx_root(q, low, res)
                or _ex_aux_sequence(q, low, res))
