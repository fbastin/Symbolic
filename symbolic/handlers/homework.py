"""Homework wording (US, UK and French classes): lines and graphs, functions, identities, triangles, polar coordinates,
conics, formulas, calculus and statistics questions.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import Eq, S, Symbol, oo

from ..i18n import T, pick
from ..parsing import ParseError, make_relation, parse_math, split_relation
from .common import (colon, _decimal, item, _lang_is_fr, note, num_str, paren_tex, parse_display, tex, _TextPrinter,
                     time_limit, Timeout, txt)
from .generic import equation_pods, _interval_solve
from .algebra import _trig_sides


# ================================================================== homework wording (US, UK and French classes)

_FX = r"(?:(?:the\s+)?(?:function\s+|line\s+|curve\s+|graph\s+(?:of\s+)?|la\s+fonction\s+|la\s+droite\s+|la\s+courbe\s+)?(?:[fgh]\s*\(\s*x\s*\)\s*=\s*|y\s*=\s*)?)"
_THETA = r"(?:θ|theta|α|alpha|β|beta|x|t)"


def _hw_expr(text, var="x"):
    """Parse « y = … » or « f(x) = … » or an expression; returns the expression."""
    text = re.sub(r"^\s*(?:y|[fgh]\s*\(\s*[a-zθ]\s*\))\s*=\s*", "", text.strip(), flags=re.I)
    return parse_math(text)


def _hw_var(e, default="x"):
    fs = sorted(e.free_symbols, key=lambda s_: s_.name)
    if not fs:
        return Symbol(default)
    for nm in (default, "x", "t", "theta", "θ"):
        for s_ in fs:
            if s_.name == nm:
                return s_
    return fs[0]


def _hw_num(s_):
    return sp.nsimplify(parse_math(s_.replace(",", ".") if re.fullmatch(r"\s*-?\d+,\d+\s*", s_) else s_), rational=True)


def _hw_relation(text):
    """« 2x + 3y = 6 » -> 2x + 3y - 6 (an expression equal to zero); « y = 2x + 1 » too; a bare expression means y = expr."""
    rel = split_relation(text)
    if rel:
        lhs, op, rhs = rel
        if op != "=":
            return None
        return sp.expand(parse_math(lhs) - parse_math(rhs))
    return sp.expand(Symbol("y") - parse_math(text))


# ---------------------------------------------------------------------------------------------------- lines and graphs

def _hw_intercepts(q, low, res):
    m = (re.match(r"^(?:the\s+)?(?:(?:(x|y)[- ]intercepts?|intercepts?)(?:\s+and\s+(?:the\s+)?(?:x|y)[- ]intercepts?)?)\s+(?:of\s+)?" + _FX.replace("=\\s*)?)", "=\\s*)?)")
                  + r"(.+)$", q, re.I)
         or re.match(r"^(?:les\s+)?points?\s+d'intersection\s+(?:de\s+(?:la\s+courbe\s+|la\s+droite\s+)?(.+?)\s+)?avec\s+les\s+axes(?:\s+de\s+(.+))?$()", q, re.I)
         or re.match(r"^(?:l')?(ordonn[ée]e|abscisses?)\s+(?:[àa]\s+l'origine|des\s+points\s+d'intersection\s+avec\s+l'axe\s+des\s+abscisses)\s+de\s+"
                     r"(?:la\s+droite\s+|la\s+courbe\s+)?(.+)$", q, re.I))
    if not m:
        return False
    which = "" if re.search(r"intercepts?\s+and\s+", low) else (m.group(1) or "").lower()
    body = m.group(2) or (m.group(3) if m.lastindex and m.lastindex >= 3 else None)
    if not body:
        return False
    if which.startswith("ordonn"):
        which = "y"
    elif which.startswith("absciss"):
        which = "x"
    x, y = Symbol("x"), Symbol("y")
    F = _hw_relation(body)
    if F is None or F.free_symbols - {x, y} or not F.has(x, y):
        return False
    rel_ = split_relation(body)
    res.interpretation(rf"{tex(parse_math(rel_[0]))} = {tex(parse_math(rel_[2]))}" if rel_ else rf"y = {tex(parse_math(body))}", body)
    out = []
    if which in ("", "x"):
        xs = [s_ for s_ in sp.solve(F.subs(y, 0), x) if s_.is_real] if F.subs(y, 0) != 0 else None
        if xs is None:
            out.append(item(latex=r"y = 0", text="y = 0", caption=T("la courbe contient tout l'axe des abscisses")))
        else:
            out.append(item(latex=", ".join(rf"({tex(s_)}, 0)" for s_ in xs) or r"\varnothing",
                            text=", ".join(f"({txt(s_)}, 0)" for s_ in xs) or "∅",
                            caption=T("intersection avec l'axe des abscisses (y = 0)")))
    if which in ("", "y"):
        ys = [s_ for s_ in sp.solve(F.subs(x, 0), y) if s_.is_real] if F.subs(x, 0) != 0 else None
        if ys is None:
            out.append(item(latex=r"x = 0", text="x = 0", caption=T("la courbe contient tout l'axe des ordonnées")))
        else:
            out.append(item(latex=", ".join(rf"(0, {tex(s_)})" for s_ in ys) or r"\varnothing",
                            text=", ".join(f"(0, {txt(s_)})" for s_ in ys) or "∅",
                            caption=T("intersection avec l'axe des ordonnées (x = 0)")))
    res.add(T("Points d'intersection avec les axes"), out, primary=True)
    return True


def _hw_line_slope(text):
    """Slope of a line given by an equation or y = expression; None for a vertical line."""
    x, y = Symbol("x"), Symbol("y")
    F = _hw_relation(text)
    if F is None or F.free_symbols - {x, y} or sp.Poly(F, x, y).total_degree() != 1:
        raise _HomeworkError(T("Je n'ai pas reconnu l'équation d'une droite."))
    a, b = F.coeff(x), F.coeff(y)
    return None if b == 0 else sp.simplify(-a / b)


def _hw_perp_slope(q, low, res):
    m = (re.match(r"^(?:the\s+)?(?:slope|gradient)\s+of\s+(?:a|the|any)\s+line\s+(perpendicular|parallel)\s+to\s+(?:the\s+line\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:la\s+)?(?:pente|coefficient\s+directeur)\s+d'une\s+droite\s+(perpendiculaire|parall[èe]le)\s+[àa]\s+(?:la\s+droite\s+)?(.+)$",
                     q, re.I))
    if not m:
        return False
    mm = _hw_line_slope(m.group(2))
    perp = m.group(1).lower().startswith("perp")
    res.interpretation(rf"\text{{{T('droite perpendiculaire à') if perp else T('droite parallèle à')}}}\ " + tex(Eq(*map(parse_math, split_relation(m.group(2))[::2])))
                       if split_relation(m.group(2)) else tex(parse_math(m.group(2))), m.group(2))
    if mm is None:
        ans = (item(latex="0", text="0", caption=T("la droite donnée est verticale : une perpendiculaire est horizontale")) if perp else
               note(T("La droite donnée est verticale : une parallèle est verticale aussi, sa pente n'est pas définie.")))
    elif perp:
        ans = (note(T("La droite donnée est horizontale : une perpendiculaire est verticale, sa pente n'est pas définie.")) if mm == 0 else
               item(latex=rf"m_\perp = -\frac{{1}}{{m}} = -\frac{{1}}{{{tex(mm)}}} = {tex(-1 / mm)}", text=f"m⊥ = -1/m = {txt(-1 / mm)}",
                    caption=T("deux droites non verticales sont perpendiculaires si le produit de leurs pentes vaut −1")))
    else:
        ans = item(latex=rf"m = {tex(mm)}", text=f"m = {txt(mm)}", caption=T("des droites parallèles ont la même pente"))
    res.add(T("Pente"), ans, primary=True)
    if mm is not None:
        res.add(T("Pente de la droite donnée"), item(latex=rf"m = {tex(mm)}", text=f"m = {txt(mm)}"))
    return True


def _hw_variation(q, low, res):
    """« y varies directly with x and y = 12 when x = 3, find y when x = 5 », « y est inversement proportionnel à x … »."""
    m = (re.match(r"^([a-z])\s+(?:varies|is)\s+(directly|inversely)?\s*(?:as|with|proportional\s+to)\s+(?:the\s+(square|cube|square\s+root)\s+of\s+)?"
                  r"([a-z])\s*(?:,|and|\.)?\s*(?:if\s+)?\1\s*=\s*(-?[\d./]+)\s+(?:when|if)\s+\4\s*=\s*(-?[\d./]+)\s*[,.;]?\s*"
                  r"(?:find|what\s+is|calculate|determine)\s+\1\s+(?:when|if)\s+\4\s*=\s*(-?[\d./]+)\s*\??$", low)
         or re.match(r"^([a-z])\s+est\s+(?:(inversement)\s+)?proportionnel(?:le)?\s+(?:[àa]\s+|au\s+(carr[ée]|cube)\s+de\s+)([a-z])\s*(?:,|et|\.)?\s*"
                     r"\1\s*=\s*(-?[\d.,/]+)\s+(?:quand|lorsque|si|pour)\s+\4\s*=\s*(-?[\d.,/]+)\s*[,.;]?\s*(?:calculer|d[ée]terminer|trouver|que\s+vaut)\s+"
                     r"\1\s+(?:quand|lorsque|si|pour)\s+\4\s*=\s*(-?[\d.,/]+)\s*\??$", low))
    if not m:
        return False
    yv, kind, power, xv = m.group(1), (m.group(2) or "directly").lower(), (m.group(3) or "").lower(), m.group(4)
    inverse = kind.startswith("invers")
    y1, x1, x2 = (_hw_num(m.group(i).replace(",", ".")) for i in (5, 6, 7))
    p = {"square": 2, "carré": 2, "carre": 2, "cube": 3, "square root": sp.Rational(1, 2)}.get(power, 1)
    X, Y = Symbol(xv), Symbol(yv)
    law = (X ** p if not inverse else 1 / X ** p)
    k = sp.nsimplify(y1 / law.subs(X, x1))
    y2 = sp.simplify(k * law.subs(X, x2))
    res.interpretation(rf"{yv} = k\,{tex(law)}", f"{yv} = k·{txt(law)}")
    res.add(T("Résultat"), item(latex=rf"{yv} = {tex(y2)}", text=f"{yv} = {txt(y2)}"), primary=True)
    res.add(T("Méthode"), [item(latex=rf"k = \frac{{{tex(y1)}}}{{{tex(law.subs(X, x1))}}} = {tex(k)}" if not inverse else
                                rf"k = {tex(y1)} \times {tex(1 / law.subs(X, x1))} = {tex(k)}",
                                text=f"k = {txt(k)}", caption=T("constante de proportionnalité, d'après la donnée")),
                           item(latex=rf"{yv} = {tex(k * law)}", text=f"{yv} = {txt(k * law)}"),
                           item(latex=rf"{yv}({tex(x2)}) = {tex(y2)}", text=f"{yv}({txt(x2)}) = {txt(y2)}")])
    return True


def _hw_is_solution(q, low, res):
    m = (re.match(r"^is\s+(?:the\s+point\s+)?(?:[A-Z]\s*)?\(\s*([^()]+?)\s*,\s*([^()]+?)\s*\)\s+(?:a\s+solution\s+(?:of|to)|on)\s+"
                  r"(?:the\s+(?:line|graph|curve|equation|system)\s+(?:of\s+)?)?(.+?)\s*\??$", q, re.I)
         or re.match(r"^(?:le\s+point\s+)?(?:[A-Z]\s*)?\(\s*([^()]+?)\s*[,;]\s*([^()]+?)\s*\)\s+(?:est-il\s+(?:une\s+)?solution\s+(?:de|du\s+syst[èe]me)|"
                     r"appartient-il\s+[àa])\s+(?:la\s+(?:droite|courbe)\s+(?:d'[ée]quation\s+)?|l'[ée]quation\s+)?(.+?)\s*\??$", q, re.I))
    point = None
    if m:
        point = {Symbol("x"): _hw_num(m.group(1)), Symbol("y"): _hw_num(m.group(2))}
        body = m.group(3)
    else:
        m = (re.match(r"^is\s+([a-z])\s*=\s*([^\s]+)\s+a\s+(?:solution|root)\s+(?:of|to)\s+(?:the\s+(?:equation|inequality)\s+)?(.+?)\s*\??$", q, re.I)
             or re.match(r"^([a-z])\s*=\s*([^\s]+)\s+est-il\s+(?:une\s+)?(?:solution|racine)\s+de\s+(?:l'[ée]quation\s+|l'in[ée]quation\s+)?(.+?)\s*\??$", q, re.I))
        if not m:
            return False
        point = {Symbol(m.group(1)): _hw_num(m.group(2))}
        body = m.group(3)
    rels = [r_.strip() for r_ in re.split(r"\s+(?:and|et)\s+|\s*;\s*", body) if r_.strip()]
    rows, ok_all = [], True
    for r_ in rels:
        rel = split_relation(r_)
        if not rel:
            return False
        lhs, op, rhs = rel
        L, R = parse_math(lhs), parse_math(rhs)
        if (L.free_symbols | R.free_symbols) - set(point):
            return False
        Lv, Rv = sp.simplify(L.subs(point)), sp.simplify(R.subs(point))
        good = bool(make_relation(Lv, op, Rv)) if op != "=" else sp.simplify(Lv - Rv) == 0
        ok_all &= good
        rows.append(item(latex=rf"{tex(L.subs(point, simultaneous=True) if False else L)}\big|_{{{', '.join(f'{k} = {tex(v)}' for k, v in point.items())}}}"
                               rf" = {tex(Lv)},\quad {tex(R)} = {tex(Rv)}" if R.free_symbols else
                               rf"{tex(L)}\big|_{{{', '.join(f'{k} = {tex(v)}' for k, v in point.items())}}} = {tex(Lv)}",
                         text=f"{txt(Lv)} {op} {txt(Rv)}" + ("" if good else " ✗"),
                         caption=T("vrai") if good else T("faux")))
    pt_tex = ", ".join(f"{k} = {tex(v)}" for k, v in point.items())
    res.interpretation(pt_tex + r" \;\text{?}\; " + r",\ ".join(rels), f"{', '.join(f'{k} = {txt(v)}' for k, v in point.items())} ; {', '.join(rels)}")
    res.add(T("Résultat"), note(T("Oui : les valeurs vérifient l'équation.") if ok_all and len(rels) == 1 else
                                T("Oui : les valeurs vérifient toutes les relations.") if ok_all else
                                T("Non : au moins une relation n'est pas vérifiée.")), primary=True)
    res.add(T("Vérification"), rows)
    return True


def _hw_logcombine(q, low, res):
    m = (re.match(r"^(?:condense|combine(?:\s+the\s+logarithms?)?|write\s+(.+?)\s+as\s+a\s+single\s+logarithm|express\s+(.+?)\s+as\s+a\s+single\s+logarithm|"
                  r"(?:write|express)\s+as\s+a\s+single\s+logarithm)\s*:?\s*(.*)$", q, re.I)
         or re.match(r"^(?:[ée]crire|exprimer)\s+(.+?)\s+(?:sous\s+la\s+forme\s+d'un\s+seul\s+logarithme|avec\s+un\s+seul\s+logarithme)()()$", q, re.I))
    if not m:
        return False
    body = next((g for g in m.groups() if g), None)
    if not body or not re.search(r"\b(?:ln|log)", body):
        return False
    e = parse_math(body)
    syms = {s_: Symbol(s_.name, positive=True) for s_ in e.free_symbols}
    c = sp.logcombine(sp.expand_log(e.subs(syms), force=True), force=True)
    c = c.subs({v: k for k, v in syms.items()})
    res.interpretation(tex(e), txt(e))
    res.add(T("Un seul logarithme"), item(c), primary=True)
    res.add(T("Méthode"), [note(T("ln a + ln b = ln(ab), ln a − ln b = ln(a/b), k ln a = ln(a^k), pour a, b > 0."))])
    return True


_GROWTH_WORDS = {"doubles": 2, "double": 2, "triples": 3, "triple": 3, "quadruples": 4, "halves": sp.Rational(1, 2), "est divisée par deux": sp.Rational(1, 2)}


def _hw_growth(q, low, res):
    """« a population of 2000 doubles every 3 years, how many after 10 years », half-lives, percentage growth."""
    num = r"(\d[\d,\s]*(?:\.\d+)?)"
    m = (re.match(r"^(?:an?|the)\s+(?:[\w-]+\s+){0,3}?(?:of\s+)?" + num + r"\s*(?:[a-z]+\s+){0,2}?(doubles|triples|quadruples|halves)\s+every\s+([\d.]+)\s+(\w+)"
                  r"\s*[,.;]?\s*(?:how\s+(?:many|much)|what\s+(?:is|will)|find)\b.*?\bafter\s+([\d.]+)\s+\w+\s*\??$", low)
         or re.match(r"^(?:une?|la|le)\s+(?:[\w'-]+\s+){0,3}?(?:de\s+)?" + num + r"\s*(?:[a-z]+\s+){0,2}?(double|triple|quadruple)\s+tou(?:te)?s\s+les\s+([\d.,]+)\s+(\w+)"
                     r"\s*[,.;]?\s*(?:combien|quelle|que\s+vaut|calculer)\b.*?\b(?:apr[èe]s|au\s+bout\s+de|dans)\s+([\d.,]+)\s+\w+\s*\??$", low))
    if m:
        p0 = sp.nsimplify(m.group(1).replace(",", "").replace(" ", ""))
        f = _GROWTH_WORDS[m.group(2)] if m.group(2) in _GROWTH_WORDS else {"quadruple": 4}.get(m.group(2), 2)
        T_, t_ = sp.nsimplify(m.group(3).replace(",", ".")), sp.nsimplify(m.group(5).replace(",", "."))
        unit = m.group(4)
        t = Symbol("t")
        law = p0 * f ** (t / T_)
        v = law.subs(t, t_)
        res.interpretation(rf"N(t) = {tex(p0)} \times {tex(f)}^{{t/{tex(T_)}}}", f"N(t) = {txt(p0)} × {txt(f)}^(t/{txt(T_)})")
        res.add(T("Résultat"), item(latex=rf"N({tex(t_)}) = {tex(sp.simplify(v))} \approx {num_str(sp.N(v, 12), 6)[0]}",
                                    text=f"N({txt(t_)}) ≈ {num_str(sp.N(v, 12), 6)[0]}"), primary=True)
        res.add(T("Modèle"), [item(latex=rf"N(t) = N_0 \times {tex(f)}^{{t/T}}", text=f"N(t) = N0 × {txt(f)}^(t/T)",
                                   caption=T("multiplié par %(f)s toutes les %(T)s unités de temps (%(u)s)", f=txt(f), T=txt(T_), u=unit)),
                              item(latex=rf"N({tex(t_)}) = {tex(p0)} \times {tex(f)}^{{{tex(t_ / T_)}}}",
                                   text=f"N({txt(t_)}) = {txt(p0)} × {txt(f)}^({txt(t_ / T_)})")])
        return True
    m = (re.match(r"^(?:an?|the)\s+(?:[\w-]+\s+){0,3}?(?:has\s+a\s+)?half[- ]life\s+(?:of\s+|is\s+)?([\d.]+)\s+(\w+)\s*[,.;]?\s*(?:how\s+much|what\s+(?:amount|mass|fraction|percentage))"
                  r"(?:\s+of)?(?:\s+(?:an?\s+)?(?:initial\s+)?(?:sample\s+of\s+)?" + num + r"\s*(\w+)?)?.*?\bafter\s+([\d.]+)\s+\w+\s*\??$", low)
         or re.match(r"^(?:la\s+)?demi-vie\s+(?:d'une?\s+[\w\s-]+?\s+)?(?:est\s+de|vaut|de)\s+([\d.,]+)\s+(\w+)\s*[,.;]?\s*(?:quelle|combien|que\s+reste-t-il)"
                     r".*?(?:de\s+|sur\s+)?" + num + r"?\s*(\w+)?.*?(?:apr[èe]s|au\s+bout\s+de)\s+([\d.,]+)\s+\w+\s*\??$", low))
    if m:
        hl = sp.nsimplify(m.group(1).replace(",", "."))
        p0 = sp.nsimplify(m.group(3).replace(",", "").replace(" ", "")) if m.group(3) else None
        t_ = sp.nsimplify(m.group(5).replace(",", "."))
        frac = sp.Rational(1, 2) ** (t_ / hl)
        res.interpretation(rf"N(t) = N_0 \left(\tfrac{{1}}{{2}}\right)^{{t/{tex(hl)}}}", f"N(t) = N0 × (1/2)^(t/{txt(hl)})")
        out = [item(latex=rf"\frac{{N({tex(t_)})}}{{N_0}} = \left(\tfrac{{1}}{{2}}\right)^{{{tex(t_ / hl)}}} \approx {num_str(sp.N(frac, 12), 6)[0]}",
                    text=f"N/N0 ≈ {num_str(sp.N(frac, 12), 6)[0]}", caption=T("fraction restante"))]
        if p0 is not None:
            v = p0 * frac
            out.insert(0, item(latex=rf"N({tex(t_)}) \approx {num_str(sp.N(v, 12), 6)[0]}" + (rf"\ \text{{{m.group(4)}}}" if m.group(4) else ""),
                               text=f"N({txt(t_)}) ≈ {num_str(sp.N(v, 12), 6)[0]}" + (f" {m.group(4)}" if m.group(4) else "")))
        res.add(T("Résultat"), out, primary=True)
        return True
    m = (re.match(r"^(?:an?|the)\s+(?:[\w-]+\s+){0,3}?(?:of\s+)?" + num + r"\s*(?:[a-z]+\s+){0,2}?(grows|increases|decreases|decays|declines|depreciates|appreciates)"
                  r"\s+(?:by|at(?:\s+a\s+rate\s+of)?)\s+([\d.]+)\s*%\s+(?:per|a|each|every)\s+(\w+)\s*[,.;]?\s*(?:how\s+(?:many|much)|what\s+(?:is|will)|find)\b.*?"
                  r"\bafter\s+([\d.]+)\s+\w+\s*\??$", low)
         or re.match(r"^(?:une?|la|le)\s+(?:[\w'-]+\s+){0,3}?(?:de\s+)?" + num + r"\s*(?:[a-z]+\s+){0,2}?(augmente|diminue|cro[iî]t|d[ée]cro[iî]t|baisse)"
                     r"\s+de\s+([\d.,]+)\s*%\s+par\s+(\w+)\s*[,.;]?\s*(?:combien|quelle|que\s+vaut|calculer)\b.*?\b(?:apr[èe]s|au\s+bout\s+de|dans)\s+([\d.,]+)\s+\w+\s*\??$", low))
    if m:
        p0 = sp.nsimplify(m.group(1).replace(",", "").replace(" ", ""))
        down = m.group(2) in ("decreases", "decays", "declines", "depreciates", "diminue", "décroît", "décroit", "decroit", "baisse")
        r = sp.nsimplify(m.group(3).replace(",", ".")) / 100
        t_ = sp.nsimplify(m.group(5).replace(",", "."))
        f = 1 - r if down else 1 + r
        v = p0 * f ** t_
        res.interpretation(rf"N(t) = {tex(p0)} \times {_decimal(f)[1]}^t", f"N(t) = {txt(p0)} × {_decimal(f)[1]}^t")
        res.add(T("Résultat"), item(latex=rf"N({tex(t_)}) \approx {num_str(sp.N(v, 12), 6)[0]}", text=f"N({txt(t_)}) ≈ {num_str(sp.N(v, 12), 6)[0]}"),
                primary=True)
        res.add(T("Modèle"), item(latex=rf"N(t) = N_0 (1 {'-' if down else '+'} r)^t,\quad r = {_decimal(r)[1]}",
                                  text=f"N(t) = N0 (1 {'-' if down else '+'} r)^t, r = {_decimal(r)[1]}",
                                  caption=T("coefficient multiplicateur %(f)s par %(u)s", f=_decimal(f)[1], u=m.group(4))))
        return True
    return False


# ---------------------------------------------------------------------------------------------------- functions

def _hw_end_behavior(q, low, res):
    m = (re.match(r"^(?:the\s+)?end\s+behaviou?r\s+(?:of\s+)?" + _FX + r"(.+)$", q, re.I)
         or re.match(r"^(?:le\s+)?comportement\s+(?:aux\s+bornes|en\s+(?:l'infini|±\s*∞|\+?-?\s*(?:∞|l'infini))|[àa]\s+l'infini|asymptotique)\s+de\s+" + _FX + r"(.+)$", q, re.I))
    if not m:
        return False
    f = _hw_expr(m.group(1))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    lm, lp = sp.limit(f, x, -oo), sp.limit(f, x, oo)
    res.interpretation(tex(f), txt(f))
    inf_txt = lambda v: "+∞" if v == oo else "-∞" if v == -oo else txt(v)   # noqa: E731
    res.add(T("Comportement aux bornes"), [item(latex=rf"\lim_{{x \to -\infty}} {paren_tex(f)} = {tex(lm)}", text=f"lim(x→-∞) = {inf_txt(lm)}"),
                                            item(latex=rf"\lim_{{x \to +\infty}} {paren_tex(f)} = {tex(lp)}", text=f"lim(x→+∞) = {inf_txt(lp)}")],
            primary=True)
    if f.is_polynomial(x) and sp.degree(f, x) >= 1:
        lead = sp.LT(sp.Poly(f, x))
        res.add(T("Méthode"), item(latex=rf"{tex(lead)}", text=txt(lead),
                                   caption=T("un polynôme se comporte en ±∞ comme son terme de plus haut degré")))
    return True


def _hw_discontinuities(q, low, res):
    m = (re.match(r"^(?:the\s+)?(holes?|removable\s+discontinuit(?:y|ies)|discontinuit(?:y|ies)|points\s+of\s+discontinuity)\s+(?:in|of|for)\s+"
                  r"(?:the\s+graph\s+of\s+)?" + _FX + r"(.+)$", q, re.I)
         or re.match(r"^(?:les\s+)?(discontinuit[ée]s|points\s+de\s+discontinuit[ée]|trous|discontinuit[ée]s\s+r[ée]parables)\s+de\s+" + _FX + r"(.+)$", q, re.I))
    if not m:
        return False
    f = _hw_expr(m.group(2))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    num, den = sp.fraction(sp.together(f))
    if not den.has(x):
        cand = sp.S.EmptySet
    else:
        cand = sp.solveset(den, x, sp.S.Reals)
    if not isinstance(cand, sp.FiniteSet):
        dom = sp.calculus.util.continuous_domain(f, x, sp.S.Reals)
        cand = sp.Complement(sp.S.Reals, dom)
        if not isinstance(cand, sp.FiniteSet):
            return False
    rows = []
    for a in sorted(cand, key=float):
        lm, lp = sp.limit(f, x, a, "-"), sp.limit(f, x, a, "+")
        if lm == lp and lm.is_finite:
            rows.append(item(latex=rf"x = {tex(a)} :\ \text{{{T('trou')}}}\ \left({tex(a)},\ {tex(lm)}\right)",
                             text=f"x = {txt(a)}{colon()}{T('trou')} ({txt(a)}, {txt(lm)})", caption=T("discontinuité réparable : la limite existe")))
        elif lm.is_infinite or lp.is_infinite:
            rows.append(item(latex=rf"x = {tex(a)} :\ \text{{{T('asymptote verticale')}}}", text=f"x = {txt(a)}{colon()}{T('asymptote verticale')}",
                             caption=T("limite infinie")))
        else:
            rows.append(item(latex=rf"x = {tex(a)} :\ \lim_{{x\to {tex(a)}^-}} = {tex(lm)},\ \lim_{{x\to {tex(a)}^+}} = {tex(lp)}",
                             text=f"x = {txt(a)}{colon()}{txt(lm)} ≠ {txt(lp)}", caption=T("saut")))
    res.interpretation(tex(f), txt(f))
    res.add(T("Discontinuités"), rows or note(T("Aucune : la fonction est continue sur ℝ.")), primary=True)
    if den.has(x):
        res.add(T("Forme simplifiée"), item(sp.cancel(f), caption=T("après simplification des facteurs communs")))
    return True


def _hw_is_zero(d):
    for f in (sp.simplify, sp.trigsimp, lambda e: sp.simplify(sp.fu(e)), lambda e: sp.simplify(sp.expand_trig(e)),
              lambda e: sp.simplify(_trig_sides(e).rewrite(sp.exp))):
        try:
            if f(d) == 0:
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _hw_same(a, b):
    """Same written expression, up to expansion (not up to trigonometric identities)."""
    if a == b:
        return True
    try:
        return sp.expand(a - b) == 0
    except Exception:  # noqa: BLE001
        return False


def _hw_pyth(e, to, raw=False):
    """Replace cos² by 1 − sin² (to = sin), or sin² by 1 − cos² (to = cos), then expand each factor (unless raw)."""
    other = sp.cos if to is sp.sin else sp.sin
    e = e.replace(lambda t: t.is_Pow and t.exp.is_Integer and t.exp >= 2 and t.exp % 2 == 0 and isinstance(t.base, other),
                  lambda t: (1 - to(t.base.args[0]) ** 2) ** (t.exp // 2))
    if raw:
        return e
    num, den = sp.fraction(e)
    tidy = lambda u: sp.Mul(*[sp.expand(f_) for f_ in sp.Mul.make_args(u)])   # noqa: E731
    return tidy(num) / tidy(den)


def _hw_factor_shown(num, den):
    """(1 − cos²)/(1 − cos) -> (1 − cos)(cos + 1)/(1 − cos), the common factor written alike."""
    f = sp.factor(num)
    coeff, facs = f.as_coeff_mul()
    facs = list(facs)
    dens = list(sp.Mul.make_args(den))
    if coeff == -1:
        for i, fa in enumerate(facs):
            d = next((d for d in dens if sp.expand(fa + d) == 0), None)
            if d is not None:
                facs[i], coeff = d, 1
                break
    shown = sp.Mul(*([coeff] if coeff != 1 else []), *facs, evaluate=False) if len(facs) + (coeff != 1) > 1 else f
    return sp.Mul(shown, sp.Pow(den, -1, evaluate=False), evaluate=False)


def _hw_chain(L, R):
    """Steps (expression, caption) turning L into R, or None."""
    targets = [R, _trig_sides(R)]
    if R.has(sp.sin, sp.cos, sp.tan):
        targets.append(sp.expand(sp.expand_trig(targets[1])))
    cur, steps = L, []
    done = lambda: bool(steps) and any(_hw_same(cur, t_) for t_ in targets)   # noqa: E731

    def push(e, cap):
        nonlocal cur
        if e != cur:
            steps.append((e, cap))
            cur = e
        return done()

    multiple = lambda e: {a for a in e.atoms(sp.sin, sp.cos, sp.tan) if not a.args[0].is_Symbol}   # noqa: E731
    want_multiple = multiple(R)
    for _ in range(2):
        if multiple(cur) - want_multiple and push(sp.expand_trig(cur), T("formules d'angle double et d'addition")):
            return steps
        if push(_trig_sides(cur), T("en sinus et cosinus")):
            return steps
        if sp.together(cur) != cur and any(sp.fraction(t)[1] != 1 for t in sp.preorder_traversal(cur) if t.is_Add or t.is_Pow) \
                and push(sp.together(cur), T("au même dénominateur")):
            return steps
        if cur.has(sp.sin, sp.cos):
            target = targets[-1]
            cands = [_hw_pyth(cur, sp.cos), _hw_pyth(cur, sp.sin)]
            best = next((c for c in cands if any(_hw_same(c, t_) for t_ in targets)), None)
            if best is None:
                if not target.has(sp.sin) and target.has(sp.cos):
                    best = cands[0]
                elif not target.has(sp.cos) and target.has(sp.sin):
                    best = cands[1]
                else:
                    best = min(cands, key=sp.count_ops)
                    best = best if sp.count_ops(best) < sp.count_ops(cur) else cur
            if best != cur:
                raw = _hw_pyth(cur, sp.cos if best is cands[0] else sp.sin, raw=True)
                if raw != best and sp.count_ops(raw) <= 2 * sp.count_ops(cur) + 6:
                    if push(raw, T("sin² + cos² = 1")) or push(best, T("on développe")):
                        return steps
                elif push(best, T("sin² + cos² = 1")):
                    return steps
        num, den = sp.fraction(cur)
        if den != 1:
            shown = _hw_factor_shown(num, den)
            if sp.fraction(sp.factor(num))[0] != num and sp.cancel(sp.together(cur)) != cur:
                steps.append((shown, T("on factorise")))
                cur = shown
            if push(sp.cancel(sp.together(cur)), T("on simplifie")):
                return steps
        elif push(sp.expand(cur), T("on développe")):
            return steps
    return None


def _hw_identity(q, low, res):
    m = (re.match(r"^(?:verify|prove|show|check|confirm|establish)\s+(?:that\s+)?(?:the\s+(?:trigonometric\s+|trig\s+)?identity\s*:?\s*)?(.+?=.+?)"
                  r"(?:\s+is\s+an\s+identity)?\s*\.?$", q, re.I)
         or re.match(r"^is\s+(.+?=.+?)\s+an\s+identity\s*\??$", q, re.I)
         or re.match(r"^(?:montrer|d[ée]montrer|v[ée]rifier|prouver|justifier)\s+(?:que\s+|l'identit[ée]\s*:?\s*)(?:pour\s+tout\s+(?:r[ée]el\s+)?[a-zθ]\s*"
                     r"(?:∈\s*ℝ\s*)?,?\s*)?(.+?=.+?)\s*\.?$", q, re.I))
    if not m or re.search(r"r[ée]currence|induction|divis|factor|facteur|solution|appartient|g[ée]om[ée]trique|arithm[ée]tique|croissante|born[ée]e", low):
        return False
    rel = split_relation(m.group(1))
    if not rel or rel[1] != "=":
        return False
    L, R = parse_math(rel[0]), parse_math(rel[2])
    syms = (L.free_symbols | R.free_symbols)
    if not syms or (L - R).atoms(sp.core.function.AppliedUndef, sp.Derivative, sp.Integral) or len(syms) > 3:
        return False
    d = L - R
    _wt = _TextPrinter({"order": "none"})
    try:
        Ld, Rd = parse_display(rel[0]), parse_display(rel[2])
    except ParseError:
        Ld, Rd = L, R
    wtxt = lambda e: re.sub(r"(?<=- )1\*(?=[\w(])", "", _wt.doprint(e)).replace("**", "^")   # noqa: E731
    wtex = lambda e: re.sub(r"(?<![\d.}])1 \\cdot ", "", sp.latex(e, order="none"))   # noqa: E731   (1/tan x, unevaluated: 1·1/tan x)
    res.interpretation(rf"{wtex(Ld)} = {wtex(Rd)}", f"{wtxt(Ld)} = {wtxt(Rd)}")
    trig = (L - R).has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc)
    if _hw_is_zero(d):
        res.add(T("Résultat"), note(T("L'identité est vraie pour toutes les valeurs où les deux membres sont définis.")), primary=True)
        chain = None
        try:
            with time_limit(4):
                chain = _hw_chain(L, R)
        except (Timeout, Exception):  # noqa: BLE001
            chain = None
        if chain:
            out = [item(latex=rf"{tex(L)} = {tex(chain[0][0])}", text=f"{txt(L)} = {txt(chain[0][0])}", caption=chain[0][1])]
            out += [item(latex=rf"= {tex(e)}", text=f"= {txt(e)}", caption=c) for e, c in chain[1:]]
            if chain[-1][0] != R:
                last = chain[-1][0]
                exp_target = sp.expand(sp.expand_trig(_trig_sides(R)))
                if not _hw_same(last, R) and not _hw_same(last, _trig_sides(R)) and last != exp_target and R.has(sp.sin, sp.cos, sp.tan):
                    out.append(item(latex=rf"= {tex(exp_target)}", text=f"= {txt(exp_target)}", caption=T("on développe")))
                out.append(item(latex=rf"= {tex(R)}", text=f"= {txt(R)}",
                                caption=T("on développe") if _hw_same(last, R) else T("membre de droite") if _hw_same(last, _trig_sides(R))
                                else T("formules d'angle double et d'addition")))
            res.add(T("Démonstration"), out)
            return True
        try:                                    # otherwise L − R = … = 0
            with time_limit(4):
                diff = sp.Add(L, -R, evaluate=False)
                chain = _hw_chain(sp.together(_trig_sides(L - R)) if trig else sp.together(L - R), S.Zero)
        except (Timeout, Exception):  # noqa: BLE001
            chain = None
        if chain is not None:
            first = sp.together(_trig_sides(L - R)) if trig else sp.together(L - R)
            out = [item(latex=rf"{tex(L)} - {paren_tex(R)} = {tex(first)}", text=f"{txt(L)} - {'(' + txt(R) + ')' if R.is_Add else txt(R)} = {txt(first)}",
                        caption=T("on étudie la différence des deux membres, au même dénominateur"))]
            out += [item(latex=rf"= {tex(e)}", text=f"= {txt(e)}", caption=c) for e, c in chain]
            if not chain or chain[-1][0] != 0:
                out.append(item(latex="= 0", text="= 0", caption=T("on développe")))
            out.append(note(T("La différence est nulle : les deux membres sont égaux.")))
            res.add(T("Démonstration"), out)
            return True
        steps = []
        for side, e in ((T("membre de gauche"), L), (T("membre de droite"), R)):
            e1 = _trig_sides(e) if trig else e
            e2 = sp.trigsimp(sp.together(e1)) if trig else sp.simplify(e1)
            if e1 != e:
                steps.append(item(latex=rf"{tex(e)} = {tex(e1)}", text=f"{txt(e)} = {txt(e1)}",
                                  caption=T("%(s)s, en sinus et cosinus", s=side)))
            if e2 != e1:
                steps.append(item(latex=rf"= {tex(e2)}", text=f"= {txt(e2)}",
                                  caption=T("%(s)s, simplifié (sin² + cos² = 1)", s=side) if trig else T("%(s)s, simplifié", s=side)))
        steps.append(note(T("Les deux membres se réduisent à la même expression.")))
        res.add(T("Démonstration"), steps)
        return True
    v = _hw_var(d)
    import random
    rng = random.Random(1)
    bad = None
    nice = ([sp.pi / 4, sp.pi / 3, sp.pi / 6, sp.pi / 2, 1, 2] if trig else [1, 2, -1, 3, sp.Rational(1, 2)])
    for k in range(40 + len(nice)):
        pt = ({s_: nice[(k + i) % len(nice)] for i, s_ in enumerate(sorted(syms, key=str))} if k < len(nice) else
              {s_: sp.Rational(rng.randint(-300, 300), 97) for s_ in syms})
        try:
            lv, rv = complex(sp.N(L.subs(pt))), complex(sp.N(R.subs(pt)))
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        if any(map(math.isinf, (lv.real, rv.real))) or any(map(math.isnan, (lv.real, rv.real))):
            continue
        if abs(lv - rv) > 1e-8 * (1 + abs(lv)):
            bad = (pt, lv, rv)
            break
    if bad is None:
        res.add(T("Résultat"), note(T("Les deux membres coïncident en 40 points pris au hasard : l'identité semble vraie, sans démonstration symbolique.")),
                primary=True)
        return True
    pt, lv, rv = bad
    res.add(T("Résultat"), note(T("L'égalité n'est pas une identité : elle est fausse en général.")), primary=True)
    lx, rx = sp.nsimplify(L.subs(pt)), sp.nsimplify(R.subs(pt))
    if all(len(txt(v_)) < 18 for v_ in (lx, rx)) and not lx.has(sp.sin, sp.cos, sp.tan) and not rx.has(sp.sin, sp.cos, sp.tan):
        lvs, rvs = (f"{tex(v_)}" + ("" if v_.is_Rational else rf" \approx {num_str(complex(sp.N(v_)).real, 6)[0]}") for v_ in (lx, rx))
        lvt, rvt = (txt(v_) for v_ in (lx, rx))
    else:
        lvs, rvs = num_str(lv.real, 6)[0], num_str(rv.real, 6)[0]
        lvt, rvt = lvs, rvs
    res.add(T("Contre-exemple"), item(latex=", ".join(f"{tex(k)} = {tex(val)}" for k, val in pt.items())
                                      + rf" :\quad {lvs} \neq {rvs}",
                                      text=", ".join(f"{k} = {txt(val)}" for k, val in pt.items()) + f"{colon()}{lvt} ≠ {rvt}"))
    return True


def _hw_amplitude(q, low, res):
    m = (re.match(r"^(?:the\s+)?(?:amplitude|period|phase\s+shift|vertical\s+shift|midline|frequency)(?:\s*(?:,|and)\s*(?:the\s+)?(?:amplitude|period|phase\s+shift|"
                  r"vertical\s+shift|midline|frequency))*\s+of\s+(?:the\s+(?:graph|function)\s+(?:of\s+)?)?" + _FX + r"(.+)$", q, re.I)
         or re.match(r"^(?:l')?amplitude(?:\s*(?:,|et)\s*(?:la\s+|le\s+)?(?:p[ée]riode|d[ée]phasage|d[ée]calage))*\s+de\s+" + _FX + r"(.+)$", q, re.I))
    if not m or not re.search(r"\b(?:sin|cos)", m.group(1)):
        return False
    e = _hw_expr(m.group(1))
    x = _hw_var(e)
    A, B, C, D = (sp.Wild(n_, exclude=[x]) for n_ in "ABCD")
    for fn in (sp.sin, sp.cos):
        mt = sp.expand(e).match(A * fn(B * x + C) + D) or e.match(A * fn(B * x + C) + D)
        if mt and mt[B] != 0 and mt[A] != 0:
            break
    else:
        return False
    a, b, c, d = (sp.simplify(mt[k]) for k in (A, B, C, D))
    res.interpretation(tex(e), txt(e))
    res.add(T("Amplitude"), item(latex=rf"|{tex(a)}| = {tex(abs(a))}", text=f"|{txt(a)}| = {txt(abs(a))}"), primary=True)
    res.add(T("Période"), item(latex=rf"T = \frac{{2\pi}}{{|{tex(b)}|}} = {tex(2 * sp.pi / abs(b))}", text=f"T = 2π/|{txt(b)}| = {txt(2 * sp.pi / abs(b))}"))
    shift = sp.simplify(-c / b)
    res.add(T("Décalages"), [item(latex=rf"{tex(shift)}", text=txt(shift), caption=T("déphasage (décalage horizontal), −C/B")),
                             item(latex=rf"y = {tex(d)}", text=f"y = {txt(d)}", caption=T("ligne médiane (décalage vertical)")),
                             item(latex=rf"{tex(d - abs(a))} \le y \le {tex(d + abs(a))}", text=f"{txt(d - abs(a))} ≤ y ≤ {txt(d + abs(a))}",
                                  caption=T("minimum et maximum"))])
    return True


_QUAD_WORDS = {"i": 1, "1": 1, "first": 1, "ii": 2, "2": 2, "second": 2, "iii": 3, "3": 3, "third": 3, "iv": 4, "4": 4, "fourth": 4,
               "premier": 1, "deuxième": 2, "second ": 2, "troisième": 3, "quatrième": 4}


def _hw_trig_given(q, low, res):
    """« find tan(2θ) if tan θ = 3/4 », « cos(2x) sachant que sin x = 1/3 et x ∈ [π/2, π] »."""
    m = (re.match(r"^(.+?)\s+(?:if|given\s+that|given|when|where|sachant\s+que|si)\s+(sin|cos|tan|sec|csc|cot)\s*\(?\s*(" + _THETA[3:-1] +
                  r")\s*\)?\s*=\s*([^,;]+?)\s*(?:(?:,|;|and|et)\s*(.+))?$", q, re.I))
    if not m or not re.search(r"\b(?:sin|cos|tan|sec|csc|cot)\b", m.group(1)):
        return False
    vname = {"θ": "theta", "α": "alpha", "β": "beta"}.get(m.group(3), m.group(3).lower())
    th = Symbol(vname)
    E = parse_math(m.group(1).replace(m.group(3), vname) if m.group(3) in "θαβ" else m.group(1))
    if E.free_symbols - {th}:
        return False
    fn, v = m.group(2).lower(), _hw_num(m.group(4))
    base = {"sec": "cos", "csc": "sin", "cot": "tan"}.get(fn, fn)
    if fn in ("sec", "csc", "cot"):
        v = 1 / v
    if (base in ("sin", "cos") and abs(v) > 1):
        raise _HomeworkError(T("Un sinus ou un cosinus est compris entre −1 et 1."))
    c1 = {"sin": sp.asin(v), "cos": sp.acos(v), "tan": sp.atan(v)}[base]
    c2 = {"sin": sp.pi - c1, "cos": -c1, "tan": c1 + sp.pi}[base]
    cands = [c1, c2]
    cond = (m.group(5) or "").lower()
    mq = re.search(r"quadrant\s+(iv|iii|ii|i|[1-4])\b|(?:the\s+)?(first|second|third|fourth)\s+quadrant|(premier|deuxième|troisième|quatrième)\s+quadrant", cond)
    keep = cands
    if mq:
        qd = _QUAD_WORDS[next(g for g in mq.groups() if g)]
        lo_, hi_ = (qd - 1) * sp.pi / 2, qd * sp.pi / 2
        keep = [c_ for c_ in cands if lo_ <= (c_ % (2 * sp.pi)) <= hi_]
    elif cond:
        mi = re.search(r"\[\s*([^,]+?)\s*,\s*([^\]]+?)\s*\]|(\S+)\s*(?:<|≤|<=)\s*(?:θ|theta|x|t|α|alpha)\s*(?:<|≤|<=)\s*(\S+)", cond)
        if mi:
            lo_, hi_ = (parse_math(g) for g in ((mi.group(1), mi.group(2)) if mi.group(1) else (mi.group(3), mi.group(4))))
            keep = [c_ + k * 2 * sp.pi for c_ in cands for k in (-1, 0, 1) if lo_ <= c_ + k * 2 * sp.pi <= hi_]
        elif re.search(r"(sin|cos|tan)\s*\(?\s*\w+\s*\)?\s*([<>])\s*0", cond):
            mc = re.search(r"(sin|cos|tan)\s*\(?\s*\w+\s*\)?\s*([<>])\s*0", cond)
            g_ = {"sin": sp.sin, "cos": sp.cos, "tan": sp.tan}[mc.group(1)]
            keep = [c_ for c_ in cands if (g_(c_) > 0) == (mc.group(2) == ">")]
    vals = []
    for c_ in keep:
        val = sp.nsimplify(sp.simplify(sp.expand_trig(E.subs(th, c_))))
        if val not in vals:
            vals.append(val)
    res.interpretation(rf"{tex(E)},\quad \{fn}\,{tex(th)} = {tex(v if fn not in ('sec', 'csc', 'cot') else 1 / v)}", f"{txt(E)}, {fn}({th}) = {m.group(4)}")
    if not vals:
        raise _HomeworkError(T("Aucun angle ne vérifie ces conditions."))
    if len(vals) == 1:
        res.add(T("Résultat"), item(vals[0]), primary=True)
    else:
        res.add(T("Résultat"), [item(latex=tex(val), text=txt(val), caption=T("si %(t)s = %(a)s", t=str(th), a=txt(c_))) for val, c_ in zip(vals, keep)],
                primary=True)
        res.add(T("Remarque"), note(T("Le signe dépend du quadrant de l'angle : précisez-le (par ex. « θ dans le quadrant II »).")))
    other = {"sin": "cos", "cos": "sin", "tan": "cos"}[base]
    res.add(T("Méthode"), [item(latex=rf"\{base}\,{tex(th)} = {tex(v)}", text=f"{base}({th}) = {txt(v)}"),
                           note(T("On en déduit %(o)s par sin² + cos² = 1 (signe selon le quadrant), puis l'expression par les formules d'addition.",
                                  o=f"{other}({th})"))])
    return True


# ---------------------------------------------------------------------------------------------------- triangles (laws of sines and cosines)

def _hw_triangle(q, low, res):
    m = (re.match(r"^(?:(?:use\s+the\s+)?law\s+of\s+(?:sines|cosines)|solve\s+(?:the\s+)?triangle|(?:the\s+)?triangle(?:\s+abc)?|"
                  r"r[ée]soudre\s+le\s+triangle(?:\s+abc)?|loi\s+des\s+(?:sinus|cosinus)|(?:th[ée]or[èe]me\s+d'|formule\s+d')?al[- ]kashi|"
                  r"le\s+triangle(?:\s+abc)?)\s*(?:with|avec|tel\s+que|:|,)?\s*(.+)$", q, re.I))
    if not m:
        return False
    data = {}
    for mm in re.finditer(r"(?:\bangle\s+)?\b([abcABC])\s*=\s*([\d.,/]+)\s*(°|degrees?|degr[ée]s?)?", m.group(1)):
        k, val = mm.group(1), sp.nsimplify(mm.group(2).replace(",", "."))
        data[k] = val
    sides = {k: v for k, v in data.items() if k.islower()}
    angles = {k.lower(): v * sp.pi / 180 for k, v in data.items() if k.isupper()}
    if len(data) != 3 or not sides or len(m.group(1).split("=")) - 1 != 3:
        return False
    if sum(angles.values()) >= sp.pi:
        raise _HomeworkError(T("La somme des angles donnés dépasse 180°."))
    names = "abc"
    sols, law = [], None

    def complete(sd, an):
        """Two angles known -> third; all sides by the law of sines."""
        if len(an) == 2:
            last = next(k for k in names if k not in an)
            an = dict(an, **{last: sp.pi - sum(an.values())})
        k0 = next(k for k in names if k in sd and k in an)
        ratio = sd[k0] / sp.sin(an[k0])
        sd = {k: sp.nsimplify(sp.simplify(ratio * sp.sin(an[k]))) if k not in sd else sd[k] for k in names}
        return sd, an

    if len(sides) == 3:
        law = "cos"
        a, b, c = (sides[k] for k in names)
        if a + b <= c or a + c <= b or b + c <= a:
            raise _HomeworkError(T("Ces longueurs ne vérifient pas l'inégalité triangulaire."))
        an = {k: sp.acos(sp.nsimplify((sides[o1] ** 2 + sides[o2] ** 2 - sides[k] ** 2) / (2 * sides[o1] * sides[o2])))
              for k, o1, o2 in (("a", "b", "c"), ("b", "a", "c"), ("c", "a", "b"))}
        sols.append((sides, an))
    elif len(sides) == 2 and len(angles) == 1:
        (k_ang, ang), = angles.items()
        if k_ang not in sides:                                   # SAS: the angle between the two sides
            law = "cos"
            o1, o2 = sorted(sides)
            third = sp.sqrt(sp.nsimplify(sides[o1] ** 2 + sides[o2] ** 2 - 2 * sides[o1] * sides[o2] * sp.cos(ang)))
            third = sp.simplify(third)
            sd = dict(sides, **{k_ang: third})
            an = {k: (sp.acos(sp.simplify((sd[[n_ for n_ in names if n_ != k][0]] ** 2 + sd[[n_ for n_ in names if n_ != k][1]] ** 2 - sd[k] ** 2) /
                                          (2 * sd[[n_ for n_ in names if n_ != k][0]] * sd[[n_ for n_ in names if n_ != k][1]]))) if k != k_ang else ang)
                  for k in names}
            sols.append((sd, an))
        else:                                                    # SSA: the ambiguous case
            law = "sin"
            other = next(k for k in sides if k != k_ang)
            s_ = sp.nsimplify(sides[other] * sp.sin(ang) / sides[k_ang])
            if s_ > 1:
                raise _HomeworkError(T("Aucun triangle : sin %(k)s vaudrait %(v)s > 1.", k=other.upper(), v=txt(sp.N(s_, 6))))
            for B_ in ([sp.asin(s_)] + ([sp.pi - sp.asin(s_)] if s_ != 1 else [])):
                if ang + B_ < sp.pi - sp.Rational(1, 10 ** 12):
                    sols.append(complete(sides, {k_ang: ang, other: B_}))
    elif len(sides) == 1 and len(angles) == 2:
        law = "sin"
        sols.append(complete(sides, angles))
    else:
        raise _HomeworkError(T("Il faut au moins un côté parmi les trois données."))

    def deg(r_):
        v = sp.nsimplify(r_ * 180 / sp.pi)
        return v if v.is_Rational and v.q <= 100 else sp.N(r_ * 180 / sp.pi, 8)

    res.interpretation(r",\ ".join(f"{k} = {tex(v)}" + (r"^\circ" if k.isupper() else "") for k, v in data.items()),
                       ", ".join(f"{k} = {txt(v)}" + ("°" if k.isupper() else "") for k, v in data.items()))
    for i, (sd, an) in enumerate(sols):
        rows = [item(latex=rf"{k} = {tex(sd[k])}" + ("" if sd[k].is_Rational else rf" \approx {num_str(sp.N(sd[k], 12), 6)[0]}"),
                     text=f"{k} = {txt(sd[k])}" + ("" if sd[k].is_Rational else f" ≈ {num_str(sp.N(sd[k], 12), 6)[0]}")) for k in names]
        rows += [item(latex=rf"{k.upper()} = {tex(deg(an[k]))}^\circ" if deg(an[k]).is_Rational else rf"{k.upper()} \approx {num_str(deg(an[k]), 6)[0]}^\circ",
                      text=f"{k.upper()} = {txt(deg(an[k]))}°" if deg(an[k]).is_Rational else f"{k.upper()} ≈ {num_str(deg(an[k]), 6)[0]}°") for k in names]
        area = sp.simplify(sd["a"] * sd["b"] * sp.sin(an["c"]) / 2)
        rows.append(item(latex=rf"\mathcal{{A}} = \tfrac12 ab\sin C \approx {num_str(sp.N(area, 12), 6)[0]}", text=f"{T('Aire')} ≈ {num_str(sp.N(area, 12), 6)[0]}",
                         caption=T("aire")))
        res.add(T("Triangle") if len(sols) == 1 else T("Triangle n° %(i)s", i=i + 1), rows, primary=i == 0)
    if len(sols) == 2:
        res.add(T("Remarque"), note(T("Cas ambigu (deux côtés et un angle non compris) : deux triangles conviennent.")))
    res.add(T("Méthode"), note(T("Loi des cosinus (Al-Kashi) : c² = a² + b² − 2ab cos C.") if law == "cos" else
                               T("Loi des sinus : a / sin A = b / sin B = c / sin C ; la somme des angles vaut 180°.")))
    return True


# ---------------------------------------------------------------------------------------------------- polar coordinates

def _hw_polar_point(q, low, res):
    m = (re.match(r"^(?:convert\s+)?(?:the\s+point\s+)?\(\s*([^()]+?(?:\([^()]*\))?[^()]*?)\s*,\s*([^()]+?(?:\([^()]*\))?[^()]*?)\s*\)\s+(?:from\s+(?:polar|rectangular|cartesian)\s+)?"
                  r"(?:to|into|in)\s+(polar|rectangular|cartesian)(?:\s+(?:coordinates|form))?$", q, re.I)
         or re.match(r"^(polar|rectangular|cartesian)\s+coordinates\s+of\s+(?:the\s+point\s+)?\(\s*(.+?)\s*,\s*(.+?)\s*\)$()", q, re.I)
         or re.match(r"^(?:les\s+)?coordonn[ée]es\s+(polaires|cart[ée]siennes)\s+(?:du\s+point\s+|de\s+)?(?:[A-Z]\s*)?\(\s*(.+?)\s*[,;]\s*(.+?)\s*\)$()", q, re.I)
         or re.match(r"^convertir\s+(?:le\s+point\s+)?\(\s*(.+?)\s*[,;]\s*(.+?)\s*\)\s+en\s+coordonn[ée]es\s+(polaires|cart[ée]siennes)$", q, re.I))
    if not m:
        return False
    g = m.groups()
    if g[0].lower() in ("polar", "rectangular", "cartesian", "polaires", "cartésiennes", "cartesiennes"):
        target, a_, b_ = g[0].lower(), g[1], g[2]
    else:
        a_, b_, target = g[0], g[1], g[2].lower()
    A, B = parse_math(a_), parse_math(b_)
    if A.free_symbols or B.free_symbols:
        return False
    if target.startswith("pol"):
        r = sp.sqrt(sp.nsimplify(A ** 2 + B ** 2))
        th = sp.atan2(B, A)
        res.interpretation(rf"({tex(A)},\ {tex(B)})", f"({txt(A)}, {txt(B)})")
        res.add(T("Coordonnées polaires"), item(latex=rf"(r,\ \theta) = \left({tex(r)},\ {tex(th)}\right)", text=f"(r, θ) = ({txt(r)}, {txt(th)})"),
                primary=True)
        res.add(T("Méthode"), [item(latex=rf"r = \sqrt{{x^2 + y^2}} = {tex(r)}", text=f"r = √(x² + y²) = {txt(r)}"),
                               item(latex=rf"\theta = \operatorname{{atan2}}(y, x) = {tex(th)}" + (rf" = {tex(sp.nsimplify(th * 180 / sp.pi))}^\circ"
                                                                                                   if sp.nsimplify(th * 180 / sp.pi).is_Rational else ""),
                                    text=f"θ = atan2(y, x) = {txt(th)}", caption=T("angle choisi dans ]−π, π], selon le quadrant du point"))])
    else:
        x_, y_ = sp.simplify(A * sp.cos(B)), sp.simplify(A * sp.sin(B))
        res.interpretation(rf"(r,\ \theta) = ({tex(A)},\ {tex(B)})", f"(r, θ) = ({txt(A)}, {txt(B)})")
        res.add(T("Coordonnées cartésiennes"), item(latex=rf"(x,\ y) = \left({tex(x_)},\ {tex(y_)}\right)", text=f"(x, y) = ({txt(x_)}, {txt(y_)})"),
                primary=True)
        res.add(T("Méthode"), item(latex=r"x = r\cos\theta,\quad y = r\sin\theta", text="x = r cos θ, y = r sin θ"))
    return True


def _hw_polar_to_cartesian(fr, th):
    """r = fr(θ) -> F(x, y) = 0, a polynomial when possible."""
    x, y, r = Symbol("x"), Symbol("y"), Symbol("r", positive=True)
    e = sp.expand_trig(_trig_sides(fr))
    e = e.subs({sp.cos(th): x / r, sp.sin(th): y / r})
    if e.has(th):
        return None
    G = sp.numer(sp.together(r - e))
    G = sp.expand(G)
    P = sp.Poly(G, r)
    even = sum(c * (x ** 2 + y ** 2) ** (k // 2) for (k,), c in P.terms() if k % 2 == 0)
    odd = sum(c * (x ** 2 + y ** 2) ** (k // 2) for (k,), c in P.terms() if k % 2 == 1)
    F = sp.expand(even) if odd == 0 else sp.expand(even ** 2 - (x ** 2 + y ** 2) * odd ** 2)
    F = sp.factor_terms(F)
    if F.is_Mul:
        F = sp.Mul(*[f_ for f_ in F.args if f_.has(x, y)])
    return sp.expand(F)


def _hw_polar_equation(q, low, res):
    m = (re.match(r"^(?:(?:convert|write|rewrite)\s+)?(?:the\s+polar\s+equation\s+)?r\s*=\s*(.+?)\s+(?:in|into|to)\s+(?:rectangular|cartesian)(?:\s+(?:form|coordinates|equation))?$",
                  q, re.I)
         or re.match(r"^(?:the\s+)?(?:rectangular|cartesian)\s+(?:equation|form)\s+(?:of|for)\s+(?:the\s+polar\s+(?:curve|equation)\s+)?r\s*=\s*(.+)$", q, re.I)
         or re.match(r"^(?:l')?[ée]quation\s+cart[ée]sienne\s+de\s+(?:la\s+courbe\s+(?:polaire\s+)?)?(?:d'[ée]quation\s+polaire\s+)?r\s*=\s*(.+)$", q, re.I))
    if not m:
        return False
    body = m.group(1).replace("θ", "theta")
    fr = parse_math(body)
    th = next((s_ for s_ in fr.free_symbols if s_.name in ("theta", "t", "x")), Symbol("theta"))
    if fr.free_symbols - {th}:
        return False
    F = _hw_polar_to_cartesian(fr, th)
    if F is None:
        raise _HomeworkError(T("Je ne sais pas éliminer θ de cette équation polaire."))
    x, y = Symbol("x"), Symbol("y")
    res.interpretation(rf"r = {tex(fr)}", f"r = {txt(fr)}")
    res.add(T("Équation cartésienne"), item(latex=rf"{tex(F)} = 0", text=f"{txt(F)} = 0"), primary=True)
    res.add(T("Méthode"), note(T("x = r cos θ, y = r sin θ, r² = x² + y² : on multiplie par une puissance de r pour faire apparaître x, y et r², "
                                 "puis on élève au carré si un r isolé subsiste.")))
    if sp.Poly(F, x, y).total_degree() == 2:
        _hw_conic_pods(F, res, primary=False)
    return True


# ---------------------------------------------------------------------------------------------------- conics

def _hw_conic_pods(F, res, primary=True, want=None):
    """Axis-aligned conic A x² + C y² + D x + E y + F0 = 0: nature, reduced equation, centre or vertex, foci, vertices, asymptotes, directrix."""
    x, y = Symbol("x"), Symbol("y")
    P = sp.Poly(sp.expand(F), x, y)
    if P.total_degree() != 2 or P.coeff_monomial(x * y) != 0:
        return False
    A, C = P.coeff_monomial(x ** 2), P.coeff_monomial(y ** 2)
    D, E, F0 = P.coeff_monomial(x), P.coeff_monomial(y), P.coeff_monomial(1)
    rows, kind = [], None
    if A == 0 or C == 0:                                         # parabola
        if A == 0:                                               # C y² + D x + E y + F0 = 0 -> (y - k)² = 4p (x - h)
            A, C, D, E, x, y = C, A, E, D, y, x
            swap = True
        else:
            swap = False
        if E == 0:
            return False
        h = -D / (2 * A)
        p4 = -E / A
        k = sp.simplify((A * h ** 2 + D * h + F0) / -E)
        p = p4 / 4
        X, Y = (Symbol("y"), Symbol("x")) if swap else (Symbol("x"), Symbol("y"))
        pt = (lambda u, v: (v, u)) if swap else (lambda u, v: (u, v))
        kind = T("parabole")
        V, Fo = pt(h, k), pt(h, k + p)
        sq_l, sq_t = ((rf"\left({tex(X - h)}\right)^2", f"({txt(X - h)})^2") if h != 0 else (rf"{tex(X)}^2", f"{X}^2"))
        li_l, li_t = ((rf"\left({tex(Y - k)}\right)", f" ({txt(Y - k)})") if k != 0 else (tex(Y), f"{Y}"))
        rows = [item(latex=rf"{sq_l} = {tex(p4)}{li_l}", text=f"{sq_t} = {txt(p4)}{li_t}" if k != 0 else f"{sq_t} = {txt(p4 * Y)}",
                     caption=T("forme réduite")),
                item(latex=rf"{pick('S', 'V')} = \left({tex(V[0])},\ {tex(V[1])}\right)", text=f"{pick('S', 'V')} = ({txt(V[0])}, {txt(V[1])})",
                     caption=T("sommet")),
                item(latex=rf"F = \left({tex(Fo[0])},\ {tex(Fo[1])}\right)", text=f"F = ({txt(Fo[0])}, {txt(Fo[1])})", caption=T("foyer")),
                item(latex=rf"{tex(Y)} = {tex(k - p)}", text=f"{Y} = {txt(k - p)}", caption=T("directrice")),
                item(latex=rf"{tex(X)} = {tex(h)}", text=f"{X} = {txt(h)}", caption=T("axe de symétrie"))]
    else:
        h, k = -D / (2 * A), -E / (2 * C)
        Rr = sp.simplify(A * h ** 2 + C * k ** 2 - F0)          # A (x - h)² + C (y - k)² = Rr
        if Rr == 0:
            return False
        a2, b2 = Rr / A, Rr / C
        cen = item(latex=rf"\Omega = \left({tex(h)},\ {tex(k)}\right)", text=f"Ω = ({txt(h)}, {txt(k)})", caption=T("centre"))
        sx, sy = (rf"\left(x - {paren_tex(h)}\right)^2" if h else "x^2"), (rf"\left(y - {paren_tex(k)}\right)^2" if k else "y^2")
        tx_, ty_ = (f"(x - {txt(h)})^2" if h else "x^2"), (f"(y - {txt(k)})^2" if k else "y^2")
        if a2 > 0 and b2 > 0:
            if a2 == b2:
                kind = T("cercle")
                rows = [item(latex=rf"{sx} + {sy} = {tex(a2)}", text=f"{tx_} + {ty_} = {txt(a2)}", caption=T("forme réduite")), cen,
                        item(latex=rf"r = {tex(sp.sqrt(a2))}", text=f"r = {txt(sp.sqrt(a2))}", caption=T("rayon"))]
            else:
                kind = T("ellipse")
                c = sp.sqrt(abs(a2 - b2))
                big_x = a2 > b2
                a, b = sp.sqrt(max(a2, b2)), sp.sqrt(min(a2, b2))
                foci = [(h - c, k), (h + c, k)] if big_x else [(h, k - c), (h, k + c)]
                verts = [(h - a, k), (h + a, k)] if big_x else [(h, k - a), (h, k + a)]
                rows = [item(latex=rf"\frac{{{sx}}}{{{tex(a2)}}} + \frac{{{sy}}}{{{tex(b2)}}} = 1", text=f"{tx_}/{txt(a2)} + {ty_}/{txt(b2)} = 1",
                             caption=T("forme réduite")), cen,
                        item(latex=", ".join(rf"\left({tex(u)},\ {tex(v)}\right)" for u, v in foci), text=", ".join(f"({txt(u)}, {txt(v)})" for u, v in foci),
                             caption=T("foyers (c² = a² − b²)")),
                        item(latex=", ".join(rf"\left({tex(u)},\ {tex(v)}\right)" for u, v in verts), text=", ".join(f"({txt(u)}, {txt(v)})" for u, v in verts),
                             caption=T("sommets du grand axe")),
                        item(latex=rf"a = {tex(a)},\ b = {tex(b)},\ c = {tex(c)}", text=f"a = {txt(a)}, b = {txt(b)}, c = {txt(c)}", caption=T("demi-axes")),
                        item(latex=rf"e = \frac{{c}}{{a}} = {tex(sp.simplify(c / a))}", text=f"e = c/a = {txt(sp.simplify(c / a))}", caption=T("excentricité"))]
        elif a2 < 0 and b2 < 0:
            res.add(T("Nature"), note(T("Aucun point réel : l'équation n'a pas de solution.")), primary=primary)
            return True
        else:
            kind = T("hyperbole")
            horiz = a2 > 0
            a, b = sp.sqrt(abs(a2)), sp.sqrt(abs(b2))
            if not horiz:
                a, b = sp.sqrt(abs(b2)), sp.sqrt(abs(a2))
            c = sp.sqrt(a ** 2 + b ** 2)
            foci = [(h - c, k), (h + c, k)] if horiz else [(h, k - c), (h, k + c)]
            verts = [(h - a, k), (h + a, k)] if horiz else [(h, k - a), (h, k + a)]
            slope = b / a if horiz else a / b
            x_, y_ = Symbol("x"), Symbol("y")
            asym = [sp.expand(k + s_ * slope * (x_ - h)) for s_ in (1, -1)]
            red_l = (rf"\frac{{{sx}}}{{{tex(a ** 2)}}} - \frac{{{sy}}}{{{tex(b ** 2)}}} = 1" if horiz else
                     rf"\frac{{{sy}}}{{{tex(a ** 2)}}} - \frac{{{sx}}}{{{tex(b ** 2)}}} = 1")
            red_t = f"{tx_}/{txt(a ** 2)} - {ty_}/{txt(b ** 2)} = 1" if horiz else f"{ty_}/{txt(a ** 2)} - {tx_}/{txt(b ** 2)} = 1"
            rows = [item(latex=red_l, text=red_t, caption=T("forme réduite")), cen,
                    item(latex=", ".join(rf"\left({tex(u)},\ {tex(v)}\right)" for u, v in foci), text=", ".join(f"({txt(u)}, {txt(v)})" for u, v in foci),
                         caption=T("foyers (c² = a² + b²)")),
                    item(latex=", ".join(rf"\left({tex(u)},\ {tex(v)}\right)" for u, v in verts), text=", ".join(f"({txt(u)}, {txt(v)})" for u, v in verts),
                         caption=T("sommets")),
                    item(latex=r",\quad ".join(f"y = {tex(a_)}" for a_ in asym), text=", ".join(f"y = {txt(a_)}" for a_ in asym), caption=T("asymptotes")),
                    item(latex=rf"e = \frac{{c}}{{a}} = {tex(sp.simplify(c / a))}", text=f"e = c/a = {txt(sp.simplify(c / a))}", caption=T("excentricité"))]
    res.add(T("Nature"), note(T("C'est une %(k)s.", k=kind) if kind not in (T("cercle"),) else T("C'est un cercle.")), primary=primary)
    res.add(T("Éléments caractéristiques"), rows)
    return True


def _hw_conic(q, low, res):
    words = r"(?:foci|focus|vertices|vertex|asymptotes?|directrix|eccentricity|cent(?:er|re)|axes|axis|foyers?|sommets?|directrice|excentricit[ée]|centre|nature|[ée]l[ée]ments\s+caract[ée]ristiques)"
    m = (re.match(r"^(?:(?:the\s+|les?\s+|la\s+|l')?" + words + r"(?:\s*(?:,|and|et)\s*(?:the\s+|les?\s+|la\s+|l')?" + words + r")*\s+(?:of|de)\s+)?"
                  r"(?:the\s+|la\s+|l'|une?\s+)?(ellipse|hyperbola|hyperbole|parabola|parabole|conic(?:\s+section)?|conique)\s+(?:d'[ée]quation\s+|with\s+equation\s+)?(.+=.+)$", q, re.I))
    if not m:
        return False
    rel = split_relation(m.group(2))
    if not rel or rel[1] != "=":
        return False
    F = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
    x, y = Symbol("x"), Symbol("y")
    if F.free_symbols - {x, y}:
        return False
    if re.match(r"^(?:the\s+|le\s+)?(?:vertex|sommet|axis\s+of\s+symmetry|axe\s+de\s+sym[ée]trie)\s+", q, re.I) and re.match(r"^\s*y\s*$", rel[0]) \
            and not parse_math(rel[2]).has(y):
        return False                            # y = ax² + bx + c: the function's vertex has its own pods
    res.interpretation(rf"{tex(parse_math(rel[0]))} = {tex(parse_math(rel[2]))}", m.group(2))
    if not _hw_conic_pods(F, res):
        raise _HomeworkError(T("Je ne traite que les coniques d'axes parallèles aux axes de coordonnées (sans terme en xy)."))
    return True


# ---------------------------------------------------------------------------------------------------- formulas and equations

_KEEP_WORDS = {"sin", "cos", "tan", "cot", "sec", "csc", "sqrt", "ln", "log", "exp", "pi", "abs", "sinh", "cosh", "tanh", "asin", "acos", "atan", "arcsin",
               "arccos", "arctan", "oo", "inf"}


def _hw_split_letters(text):
    """« v = u + at » -> « v = u + a t » (single-letter variables in physics formulas)."""
    return re.sub(r"(?<![A-Za-z_])([A-Za-z]{2,})(?![A-Za-z_(])", lambda m_: m_.group(1) if m_.group(1).lower() in _KEEP_WORDS else " ".join(m_.group(1)), text)


def _hw_subject(q, low, res):
    m = (re.match(r"^make\s+([a-zA-Z])\s+the\s+subject\s+(?:of\s+)?(?:the\s+formula\s+)?(.+?=.+)$", q, re.I)
         or re.match(r"^rearrange\s+(?:the\s+formula\s+)?(.+?=.+?)\s+(?:to\s+make|making|for)\s+([a-zA-Z])(?:\s+the\s+subject)?$()", q, re.I)
         or re.match(r"^(?:isoler|exprimer)\s+([a-zA-Z])\s+(?:dans|de|à\s+partir\s+de)\s+(?:la\s+formule\s+)?(.+?=.+)$", q, re.I))
    if not m:
        return False
    if m.lastindex == 3:
        formula, v = m.group(1), m.group(2)
    else:
        v, formula = m.group(1), m.group(2)
    fixed = _hw_split_letters(formula)
    if fixed == formula and re.match(r"^(?:isoler|exprimer)", q, re.I):
        return False
    equation_pods(fixed, res, vars_text=v)
    return True


def _hw_solve_interval(q, low, res):
    """« solve 2 sin x = 1 for 0 ≤ x ≤ 360° » (degrees), « solve 2 sin x − 1 = 0 on [0, 2π) », « for 0 ≤ x < 2π » (half-open intervals)."""
    m = re.match(r"^(?:solve|r[ée]soudre)\s+(.+?=.+?)\s*,?\s*(?:for|on|where|pour|sur|avec)\s+(-?[^\s≤<]+?)\s*(°)?\s*(≤|<=|<)\s*([a-zθ])\s*(≤|<=|<)\s*"
                 r"([^\s≤<]+?)\s*(°)?\s*$", q, re.I)
    if m:
        eq, lo_t, lo_open, v, hi_open, hi_t = m.group(1), m.group(2), m.group(4) == "<", m.group(5), m.group(6) == "<", m.group(7)
        degrees = bool(m.group(3) or m.group(8))
    else:
        m = re.match(r"^(?:solve|r[ée]soudre)\s+(.+?=.+?)\s+(?:on|in|over|for\s+[a-zθ]\s+in|for\s+[a-zθ]\s*∈|sur|dans|pour\s+[a-zθ]\s*∈)\s+([\[(\]])\s*"
                     r"(-?[^,\[\]]+?)\s*°?\s*[,;]\s*([^,\[\]]+?)\s*(°)?\s*([\])\[])\s*$", q, re.I)
        if not m or ("(" not in (m.group(2) + m.group(6)) and ")" not in (m.group(2) + m.group(6)) and not m.group(5)):
            return False
        eq, lo_t, lo_open, hi_t, hi_open = m.group(1), m.group(3), m.group(2) in "(]", m.group(4), m.group(6) in ")["
        degrees, v = bool(m.group(5)), None
    if not degrees:
        return _interval_solve(f"{eq} sur {']' if lo_open else '['}{lo_t}, {hi_t}{'[' if hi_open else ']'}", res)
    rel = split_relation(eq.replace("θ", "theta"))
    if not rel or rel[1] != "=":
        return False
    L, R = parse_math(rel[0]), parse_math(rel[2])
    fs = (L.free_symbols | R.free_symbols)
    if len(fs) != 1:
        return False
    X, = fs
    vn = X.name
    eq_rad = (L - R).subs(X, X * sp.pi / 180)
    lo, hi = sp.nsimplify(parse_math(lo_t.replace("°", ""))), sp.nsimplify(parse_math(hi_t.replace("°", "")))
    I = sp.Interval(lo, hi, lo_open, hi_open)
    sols = sp.solveset(eq_rad, X, I)
    if not isinstance(sols, sp.FiniteSet):
        sols = sp.solveset(sp.expand_trig(eq_rad), X, I)
    if not isinstance(sols, sp.FiniteSet):
        return False
    sols = sorted(sols, key=float)
    vt = r"\theta" if vn == "theta" else vn
    res.interpretation(rf"{tex(L)} = {tex(R)},\quad {tex(lo)}^\circ {'<' if lo_open else r'\le'} {vt} {'<' if hi_open else r'\le'} {tex(hi)}^\circ",
                       f"{txt(L)} = {txt(R)}, {txt(lo)}° {'<' if lo_open else '≤'} {vn} {'<' if hi_open else '≤'} {txt(hi)}°")
    res.add(T("Solutions"), [item(latex=rf"{vt} = {tex(s_)}^\circ" if s_.is_Rational else rf"{vt} \approx {num_str(sp.N(s_, 12), 6)[0]}^\circ",
                                  text=f"{vn} = {txt(s_)}°" if s_.is_Rational else f"{vn} ≈ {num_str(sp.N(s_, 12), 6)[0]}°") for s_ in sols]
            or note(T("Aucune solution dans cet intervalle.")), primary=True)
    res.add(T("Nombre de solutions"), item(sp.Integer(len(sols))))
    res.add(T("Méthode"), note(T("Angles en degrés : on résout avec x° = x·π/180, puis on garde les solutions de l'intervalle.")))
    return True


def _hw_factor_theorem(q, low, res):
    m = (re.match(r"^(?:show|prove|verify)\s+that\s+\(?\s*([^()]+?)\s*\)?\s+is\s+a\s+factor\s+of\s+(.+)$", q, re.I)
         or re.match(r"^is\s+\(?\s*([^()]+?)\s*\)?\s+a\s+factor\s+of\s+(.+?)\s*\??$", q, re.I)
         or re.match(r"^(?:montrer|d[ée]montrer|v[ée]rifier)\s+que\s+\(?\s*([^()]+?)\s*\)?\s+(?:est\s+un\s+facteur\s+de|divise)\s+(.+)$", q, re.I)
         or re.match(r"^\(?\s*([^()]+?)\s*\)?\s+(?:est-il\s+un\s+facteur\s+de|divise-t-il)\s+(.+?)\s*\??$", q, re.I))
    if not m:
        return False
    d, P = parse_math(m.group(1)), parse_math(m.group(2))
    x = _hw_var(P)
    if (d.free_symbols | P.free_symbols) - {x} or not d.is_polynomial(x) or sp.degree(d, x) != 1 or not P.is_polynomial(x):
        return False
    a = sp.solve(d, x)[0]
    val = sp.expand(P.subs(x, a))
    Q, Rm = sp.div(sp.Poly(P, x), sp.Poly(d, x))
    res.interpretation(rf"{paren_tex(d)} \mid {tex(P)}\ ?", f"({txt(d)}) | {txt(P)} ?")
    res.add(T("Résultat"), note(T("Oui : P(%(a)s) = 0, donc %(d)s est un facteur.", a=txt(a), d=f"({txt(d)})") if val == 0 else
                                T("Non : P(%(a)s) = %(v)s ≠ 0.", a=txt(a), v=txt(val))), primary=True)
    res.add(T("Théorème du facteur"), [item(latex=rf"P({tex(a)}) = {tex(P.subs(x, sp.UnevaluatedExpr(a)) if False else P.subs(x, a))} = {tex(val)}",
                                            text=f"P({txt(a)}) = {txt(val)}", caption=T("(x − a) divise P si et seulement si P(a) = 0"))]
            + ([item(latex=rf"{tex(P)} = {paren_tex(d)}\left({tex(Q.as_expr())}\right)", text=f"{txt(P)} = ({txt(d)})({txt(Q.as_expr())})",
                     caption=T("factorisation"))] if val == 0 else
               [item(latex=rf"{tex(P)} = {paren_tex(d)}\left({tex(Q.as_expr())}\right) + {paren_tex(Rm.as_expr())}",
                     text=f"{txt(P)} = ({txt(d)})({txt(Q.as_expr())}) + {txt(Rm.as_expr())}", caption=T("division euclidienne"))]))
    return True


# ---------------------------------------------------------------------------------------------------- calculus

def _hw_normal_line(q, low, res):
    m = (re.match(r"^(?:the\s+)?(?:equation\s+of\s+(?:the\s+)?)?normal(?:\s+line)?\s+(?:to|of)\s+(?:the\s+curve\s+|the\s+graph\s+of\s+)?" + _FX +
                  r"(.+?)\s+at\s+(?:the\s+point\s+)?(?:x\s*=\s*([^,()]+?)|\(\s*([^,()]+?)\s*,\s*[^()]+?\))\s*$", q, re.I)
         or re.match(r"^(?:l')?(?:[ée]quation\s+de\s+la\s+)?normale\s+[àa]\s+(?:la\s+courbe\s+(?:de\s+)?)?" + _FX +
                     r"(.+?)\s+(?:en|au\s+point)\s+(?:x\s*=\s*|d'abscisse\s+)?(?:([^,()\s]+)|\(\s*([^,()]+?)\s*[,;]\s*[^()]+?\))\s*$", q, re.I))
    if not m:
        return False
    f = _hw_expr(m.group(1))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    a = _hw_num(m.group(2) or m.group(3))
    fa, d = sp.simplify(f.subs(x, a)), sp.simplify(sp.diff(f, x).subs(x, a))
    y = Symbol("y")
    res.interpretation(rf"y = {tex(f)},\ x = {tex(a)}", f"y = {txt(f)}, x = {txt(a)}")
    if d == 0:
        res.add(T("Normale"), item(latex=rf"x = {tex(a)}", text=f"x = {txt(a)}", caption=T("tangente horizontale : la normale est verticale")), primary=True)
    else:
        line = sp.expand(fa - (x - a) / d)
        res.add(T("Normale"), item(latex=rf"y = {tex(line)}", text=f"y = {txt(line)}"), primary=True)
    res.add(T("Méthode"), [item(latex=rf"f({tex(a)}) = {tex(fa)},\quad f'({tex(a)}) = {tex(d)}", text=f"f({txt(a)}) = {txt(fa)}, f'({txt(a)}) = {txt(d)}"),
                           item(latex=r"y - f(a) = -\frac{1}{f'(a)}\,(x - a)", text="y - f(a) = -(x - a)/f'(a)",
                                caption=T("la normale est perpendiculaire à la tangente"))])
    return True


def _hw_linear_approx(q, low, res):
    m = (re.match(r"^(?:(?:use\s+)?(?:a|the)\s+)?(?:linear\s+approximation|linearization|linearisation|tangent\s+line\s+approximation|local\s+linearization)\s+"
                  r"(?:of|for|to)\s+" + _FX + r"(.+?)\s+(?:at|near|about|around)\s+(?:x\s*=\s*|a\s*=\s*)?([^\s,]+)"
                  r"(?:\s*,?\s*(?:and\s+)?(?:to\s+)?(?:estimate|approximate)\s+(.+?))?\s*$", q, re.I)
         or re.match(r"^(?:l')?approximation\s+affine\s+de\s+" + _FX + r"(.+?)\s+(?:en|au\s+voisinage\s+de)\s+(?:x\s*=\s*)?([^\s,]+)"
                     r"(?:\s*,?\s*(?:pour\s+)?(?:estimer|approcher|calculer)\s+(.+?))?\s*$", q, re.I))
    if not m:
        return False
    f = _hw_expr(m.group(1))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    a = _hw_num(m.group(2))
    fa, d = sp.simplify(f.subs(x, a)), sp.simplify(sp.diff(f, x).subs(x, a))
    L = fa + d * (x - a)
    res.interpretation(rf"{tex(f)},\ x = {tex(a)}", f"{txt(f)}, x = {txt(a)}")
    res.add(T("Approximation affine"), item(latex=rf"L(x) = {tex(fa)} + {paren_tex(d)}\left(x - {paren_tex(a)}\right) = {tex(sp.expand(L))}",
                                            text=f"L(x) = {txt(sp.expand(L))}"), primary=True)
    if m.group(3):
        target = parse_math(m.group(3))
        tv = float(sp.N(target))
        try:
            shown = parse_display(m.group(3))
        except ParseError:
            shown = target
        target = shown
        b = None
        if f.has(x):
            try:
                b = sp.nsimplify(sp.nsolve(f - tv, x, float(a)), rational=True, tolerance=1e-12)
            except (ValueError, ZeroDivisionError, TypeError):
                b = None
        if b is not None:
            Lb = sp.nsimplify(L.subs(x, b))
            dec = _decimal(b)
            b_l, b_t = (dec[1], dec[1]) if dec[0] and not b.is_Integer else (tex(b), txt(b))
            res.add(T("Estimation"), [item(latex=rf"{tex(target)} \approx L({b_l}) = {tex(Lb)}" + ("" if Lb.is_Integer else rf" \approx {num_str(sp.N(Lb, 12), 8)[0]}"),
                                           text=f"{txt(target)} ≈ L({b_t}) = {txt(Lb)}" + ("" if Lb.is_Integer else f" ≈ {num_str(sp.N(Lb, 12), 8)[0]}")),
                                      item(latex=rf"{tex(target)} \approx {num_str(tv, 10)[0]}", text=f"{txt(target)} ≈ {num_str(tv, 10)[0]}",
                                           caption=T("valeur exacte, pour comparaison"))])
    return True


def _hw_differentiable(q, low, res):
    m = (re.match(r"^is\s+(?:the\s+function\s+)?" + _FX + r"(.+?)\s+(differentiable|continuous)\s+at\s+(?:x\s*=\s*)?(.+?)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+fonction\s+)?" + _FX + r"(.+?)\s+est-elle\s+(d[ée]rivable|continue)\s+en\s+(?:x\s*=\s*)?(.+?)\s*\??$", q, re.I))
    if not m:
        return False
    f = _hw_expr(m.group(1))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    a = _hw_num(m.group(3))
    h = Symbol("h")
    res.interpretation(rf"{tex(f)},\ x = {tex(a)}", f"{txt(f)}, x = {txt(a)}")
    fa = f.subs(x, a)
    lm, lp = sp.limit(f, x, a, "-"), sp.limit(f, x, a, "+")
    cont = fa.is_finite and lm == lp == sp.simplify(fa)
    rows = [item(latex=rf"\lim_{{x \to {tex(a)}^-}} f = {tex(lm)},\quad \lim_{{x \to {tex(a)}^+}} f = {tex(lp)},\quad f({tex(a)}) = {tex(fa)}",
                 text=f"lim⁻ = {txt(lm)}, lim⁺ = {txt(lp)}, f({txt(a)}) = {txt(fa)}", caption=T("continuité"))]
    want_diff = m.group(2).lower().startswith(("diff", "dér", "der"))
    if want_diff and cont:
        quo = (f.subs(x, a + h) - fa) / h
        dm, dp = sp.limit(quo, h, 0, "-"), sp.limit(quo, h, 0, "+")
        rows.append(item(latex=rf"\lim_{{h \to 0^-}} \frac{{f({tex(a)} + h) - f({tex(a)})}}{{h}} = {tex(dm)},\quad \lim_{{h \to 0^+}} \ldots = {tex(dp)}",
                         text=f"left derivative = {txt(dm)}, right derivative = {txt(dp)}" if not _lang_is_fr() else
                         f"dérivée à gauche = {txt(dm)}, dérivée à droite = {txt(dp)}", caption=T("taux d'accroissement")))
        ok = dm == dp and dm.is_finite
        verdict = (T("Oui : f est dérivable en %(a)s et f'(%(a)s) = %(d)s.", a=txt(a), d=txt(dm)) if ok else
                   T("Non : les dérivées à gauche et à droite diffèrent (point anguleux).") if dm.is_finite and dp.is_finite else
                   T("Non : le taux d'accroissement n'a pas de limite finie (tangente verticale ou rupture)."))
    elif want_diff:
        verdict = T("Non : f n'est pas continue en %(a)s, donc pas dérivable.", a=txt(a))
    else:
        verdict = T("Oui : f est continue en %(a)s.", a=txt(a)) if cont else T("Non : f n'est pas continue en %(a)s.", a=txt(a))
    res.add(T("Résultat"), note(verdict), primary=True)
    res.add(T("Méthode"), rows)
    return True


def _hw_mvt(q, low, res):
    m = (re.match(r"^(?:(?:the\s+)?(?:value|values|number|all\s+values|a\s+number)\s+(?:of\s+)?)?(?:c\s+(?:that\s+(?:satisf(?:y|ies)|is\s+guaranteed\s+by)|guaranteed\s+by|"
                  r"which\s+satisf(?:y|ies)|from|in)\s+)?(?:the\s+)?(mean\s+value|rolle'?s?)\s+theorem\s+(?:for|on|to|applied\s+to)\s+" + _FX +
                  r"(.+?)\s+(?:on|over|in)\s+\[\s*(.+?)\s*,\s*(.+?)\s*\]\s*$", q, re.I)
         or re.match(r"^(?:le\s+|l')?(?:th[ée]or[èe]me\s+|[ée]galit[ée]\s+)?((?:des\s+)?accroissements\s+finis|(?:de\s+)?rolle)\s+(?:pour|appliqu[ée]\s+[àa]|sur)\s+" + _FX +
                     r"(.+?)\s+sur\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]\s*$", q, re.I))
    if not m:
        return False
    rolle = "rolle" in m.group(1).lower()
    f = _hw_expr(m.group(2))
    x = _hw_var(f)
    if f.free_symbols - {x}:
        return False
    a, b = _hw_num(m.group(3)), _hw_num(m.group(4))
    fa, fb = sp.simplify(f.subs(x, a)), sp.simplify(f.subs(x, b))
    slope = sp.simplify((fb - fa) / (b - a))
    dom = sp.calculus.util.continuous_domain(f, x, sp.Interval(a, b))
    res.interpretation(rf"{tex(f)},\ [{tex(a)}, {tex(b)}]", f"{txt(f)}, [{txt(a)}, {txt(b)}]")
    if dom != sp.Interval(a, b):
        res.add(T("Résultat"), note(T("Hypothèse non vérifiée : f n'est pas continue sur tout l'intervalle.")), primary=True)
        return True
    if rolle and fa != fb:
        res.add(T("Résultat"), note(T("Le théorème de Rolle ne s'applique pas : f(a) ≠ f(b).")), primary=True)
        return True
    cs = sp.solveset(sp.diff(f, x) - slope, x, sp.Interval.open(a, b))
    if not isinstance(cs, sp.FiniteSet):
        return False
    cs = sorted(cs, key=float)
    res.add(T("Valeurs de c"), [item(latex=rf"c = {tex(c_)}" + ("" if c_.is_Rational else rf" \approx {num_str(sp.N(c_, 12), 6)[0]}"),
                                     text=f"c = {txt(c_)}" + ("" if c_.is_Rational else f" ≈ {num_str(sp.N(c_, 12), 6)[0]}")) for c_ in cs]
            or note(T("Aucune valeur trouvée.")), primary=True)
    res.add(T("Méthode"), [item(latex=rf"\frac{{f(b) - f(a)}}{{b - a}} = \frac{{{tex(fb)} - {paren_tex(fa)}}}{{{tex(b)} - {paren_tex(a)}}} = {tex(slope)}",
                                text=f"(f(b) - f(a))/(b - a) = {txt(slope)}", caption=T("pente de la corde")),
                           item(latex=rf"f'(c) = {tex(sp.diff(f, x).subs(x, Symbol('c')))} = {tex(slope)}", text=f"f'(c) = {txt(slope)}",
                                caption=T("on résout f'(c) = pente de la corde, avec a < c < b"))])
    return True


def _hw_polar_area(q, low, res):
    m = (re.match(r"^(?:the\s+)?area\s+(?:inside|enclosed\s+by|bounded\s+by|of\s+the\s+region\s+(?:inside|enclosed\s+by|bounded\s+by)|of|within)\s+"
                  r"(?:the\s+(?:polar\s+)?(?:curve|graph|cardioid|rose|circle|lima[cç]on)\s+|one\s+(?:petal|loop|leaf)\s+of\s+)?r\s*=\s*(.+?)"
                  r"(?:\s+(?:from|for|between)\s+(?:θ|theta|t)\s*=\s*(.+?)\s+(?:to|and)\s+(?:θ|theta|t)\s*=\s*(.+?))?\s*$", q, re.I)
         or re.match(r"^(?:l')?aire\s+(?:int[ée]rieure\s+[àa]|d[ée]limit[ée]e\s+par|du\s+domaine\s+d[ée]limit[ée]\s+par|de)\s+(?:la\s+courbe\s+(?:polaire\s+)?|la\s+cardio[iï]de\s+)?"
                     r"r\s*=\s*(.+?)(?:\s+(?:pour|entre)\s+(?:θ|theta|t)\s*(?:=|allant\s+de)\s*(.+?)\s+(?:et|à)\s+(?:θ|theta|t)?\s*=?\s*(.+?))?\s*$", q, re.I))
    if not m:
        return False
    fr = parse_math(m.group(1).replace("θ", "theta"))
    th = next((s_ for s_ in fr.free_symbols if s_.name in ("theta", "t")), Symbol("theta"))
    if fr.free_symbols - {th}:
        return False
    note_ = None
    if m.group(2):
        a, b = parse_math(m.group(2).replace("θ", "theta")), parse_math(m.group(3).replace("θ", "theta"))
    else:
        a, b = 0, 2 * sp.pi
        if sp.simplify(fr.subs(th, th + sp.pi) + fr) == 0:
            b = sp.pi
            note_ = T("r(θ + π) = −r(θ) : la courbe est entièrement parcourue quand θ décrit [0, π].")
        mn = sp.N(sp.Min(*[fr.subs(th, sp.pi * k / 24) for k in range(48)]))
        if mn < 0 and b == 2 * sp.pi:
            note_ = T("r change de signe : les boucles intérieures sont comptées deux fois ; précisez les bornes pour une seule boucle.")
    A = sp.simplify(sp.integrate(fr ** 2, (th, a, b)) / 2)
    res.interpretation(rf"r = {tex(fr)},\ \theta \in [{tex(a)}, {tex(b)}]", f"r = {txt(fr)}, θ ∈ [{txt(a)}, {txt(b)}]")
    res.add(T("Aire"), item(latex=rf"\mathcal{{A}} = {tex(A)}" + ("" if A.is_Rational else rf" \approx {num_str(sp.N(A, 12), 8)[0]}"),
                            text=f"A = {txt(A)}" + ("" if A.is_Rational else f" ≈ {num_str(sp.N(A, 12), 8)[0]}")), primary=True)
    res.add(T("Méthode"), [item(latex=rf"\mathcal{{A}} = \frac12 \int_{{{tex(a)}}}^{{{tex(b)}}} r^2\,d\theta = \frac12 \int_{{{tex(a)}}}^{{{tex(b)}}} {paren_tex(fr)}^2\,d\theta",
                                text=f"A = 1/2 ∫ r² dθ, θ from {txt(a)} to {txt(b)}" if not _lang_is_fr() else f"A = 1/2 ∫ r² dθ, θ de {txt(a)} à {txt(b)}")]
            + ([note(note_)] if note_ else []))
    return True


def _hw_param_parts(text):
    mx = re.search(r"\bx\s*(?:\(\s*t\s*\))?\s*=\s*(.+?)\s*(?:,|;|\band\b|\bet\b)\s*y\s*(?:\(\s*t\s*\))?\s*=\s*(.+?)\s*$", text, re.I)
    if not mx:
        return None
    X, Y = parse_math(mx.group(1)), parse_math(mx.group(2))
    t = next((s_ for s_ in (X.free_symbols | Y.free_symbols) if s_.name in ("t", "theta", "s", "u")), Symbol("t"))
    if (X.free_symbols | Y.free_symbols) - {t}:
        return None
    return X, Y, t


def _hw_eliminate(X, Y, t):
    """Cartesian equation F(x, y) = 0 of x = X(t), y = Y(t)."""
    x, y = Symbol("x"), Symbol("y")
    if X.is_polynomial(t) and Y.is_polynomial(t):
        sol = sp.solve(sp.Eq(x, X), t)
        if len(sol) == 1:
            return sp.expand(sp.numer(sp.together(y - Y.subs(t, sol[0]))))
        return sp.factor(sp.resultant(sp.Poly(X - x, t), sp.Poly(Y - y, t)).as_expr())
    S_, C_ = Symbol("S"), Symbol("C")
    Xe, Ye = sp.expand_trig(X), sp.expand_trig(Y)
    if Xe.has(sp.sin(t), sp.cos(t)) or Ye.has(sp.sin(t), sp.cos(t)):
        Xs, Ys = Xe.subs({sp.sin(t): S_, sp.cos(t): C_}), Ye.subs({sp.sin(t): S_, sp.cos(t): C_})
        if not (Xs.has(t) or Ys.has(t)):
            G = sp.groebner([sp.numer(sp.together(x - Xs)), sp.numer(sp.together(y - Ys)), S_ ** 2 + C_ ** 2 - 1], S_, C_, x, y, order="lex")
            elim = [g for g in G.exprs if not g.has(S_, C_)]
            if elim:
                return sp.expand(elim[0])
    sol = sp.solve(sp.Eq(x, X), t)
    if sol:
        return sp.simplify(y - Y.subs(t, sol[0]))
    return None


def _hw_parametric(q, low, res):
    m = (re.match(r"^(?:dy\s*/\s*dx|the\s+derivative|derivative|slope|d2y\s*/\s*dx2|second\s+derivative)\s+(?:for|of|if|given)\s+(?:the\s+)?(?:parametric\s+(?:curve|equations?)\s+)?"
                  r"(x\s*(?:\(\s*t\s*\))?\s*=.+?)(?:\s+at\s+t\s*=\s*(.+?))?\s*$", q, re.I)
         or re.match(r"^(?:la\s+)?d[ée]riv[ée]e\s+(?:dy/dx\s+)?(?:de\s+la\s+courbe\s+param[ée]tr[ée]e\s+|pour\s+)(x\s*(?:\(\s*t\s*\))?\s*=.+?)(?:\s+en\s+t\s*=\s*(.+?))?\s*$", q, re.I))
    mc = (re.match(r"^(?:the\s+)?(?:cartesian|rectangular)\s+(?:equation|form)\s+(?:of|for)\s+(?:the\s+(?:parametric\s+)?(?:curve|equations?)\s+)?(x\s*(?:\(\s*t\s*\))?\s*=.+)$", q, re.I)
          or re.match(r"^(?:the\s+)?parametric\s+equations?\s+(x\s*=.+?)\s*[,.;]\s*(?:find|give|determine|write)\s+(?:the\s+|a\s+)?(?:cartesian|rectangular)\s+equation$", q, re.I)
          or re.match(r"^(?:l')?[ée]quation\s+cart[ée]sienne\s+de\s+(?:la\s+courbe\s+(?:param[ée]tr[ée]e\s+)?)?(x\s*(?:\(\s*t\s*\))?\s*=.+)$", q, re.I))
    if not (m or mc):
        return False
    parts = _hw_param_parts((m or mc).group(1))
    if not parts:
        return False
    X, Y, t = parts
    res.interpretation(rf"x = {tex(X)},\ y = {tex(Y)}", f"x = {txt(X)}, y = {txt(Y)}")
    if mc:
        F = _hw_eliminate(X, Y, t)
        if F is None:
            raise _HomeworkError(T("Je ne sais pas éliminer le paramètre."))
        x, y = Symbol("x"), Symbol("y")
        ys = sp.solve(F, y) if F.has(y) and sp.degree(F, y) == 1 else None
        res.add(T("Équation cartésienne"), item(latex=rf"y = {tex(ys[0])}" if ys else rf"{tex(F)} = 0", text=f"y = {txt(ys[0])}" if ys else f"{txt(F)} = 0"),
                primary=True)
        res.add(T("Méthode"), note(T("On exprime t en fonction de x (ou on utilise cos² t + sin² t = 1), puis on remplace dans y.")))
        if F.is_polynomial(x, y) and sp.Poly(F, x, y).total_degree() == 2:
            _hw_conic_pods(F, res, primary=False)
        return True
    dx, dy = sp.diff(X, t), sp.diff(Y, t)
    d1 = sp.simplify(dy / dx)
    d2 = sp.simplify(sp.diff(d1, t) / dx)
    res.add(T("Dérivée"), item(latex=rf"\frac{{dy}}{{dx}} = \frac{{dy/dt}}{{dx/dt}} = \frac{{{tex(dy)}}}{{{tex(dx)}}} = {tex(d1)}", text=f"dy/dx = ({txt(dy)})/({txt(dx)}) = {txt(d1)}"),
            primary=True)
    res.add(T("Dérivée seconde"), item(latex=rf"\frac{{d^2y}}{{dx^2}} = \frac{{\frac{{d}}{{dt}}\left(\frac{{dy}}{{dx}}\right)}}{{dx/dt}} = {tex(d2)}",
                                       text=f"d2y/dx2 = {txt(d2)}"))
    if m.group(2):
        t0 = _hw_num(m.group(2))
        x0, y0, s0 = (sp.simplify(e.subs(t, t0)) for e in (X, Y, d1))
        xs = Symbol("x")
        res.add(T("En t = %(t)s", t=txt(t0)), [item(latex=rf"\left({tex(x0)},\ {tex(y0)}\right)", text=f"({txt(x0)}, {txt(y0)})", caption=T("point")),
                                               item(latex=rf"\frac{{dy}}{{dx}} = {tex(s0)}", text=f"dy/dx = {txt(s0)}", caption=T("pente")),
                                               *([item(latex=rf"y = {tex(sp.expand(y0 + s0 * (xs - x0)))}", text=f"y = {txt(sp.expand(y0 + s0 * (xs - x0)))}",
                                                       caption=T("tangente"))] if s0.is_finite else [])])
    return True


def _hw_ftc(q, low, res):
    m = (re.match(r"^(?:d\s*/\s*dx|the\s+derivative)\s+(?:of\s+)?(?:the\s+)?(?:integral|∫)\s+(?:from\s+(.+?)\s+to\s+(.+?)\s+of\s+(.+?)|of\s+(.+?)\s+from\s+(.+?)\s+to\s+(.+?))"
                  r"(?:\s+d\s*([a-z]))?\s*$", q, re.I)
         or re.match(r"^(?:la\s+)?d[ée]riv[ée]e\s+de\s+(?:l'|la\s+fonction\s+x\s*↦\s*(?:l')?)?int[ée]grale\s+(?:de\s+(.+?)\s+[àa]\s+(.+?)\s+de\s+(.+?)|de\s+(.+?)\s+de\s+(.+?)\s+[àa]\s+(.+?))"
                     r"(?:\s+d\s*([a-z]))?\s*$", q, re.I))
    if not m:
        return False
    g = m.groups()
    lo, hi, body = (g[0], g[1], g[2]) if g[0] else (g[4], g[5], g[3])
    body = re.sub(r"\s*d\s*([a-z])\s*$", "", body)
    f = parse_math(body)
    x = Symbol("x")
    t = next((s_ for s_ in f.free_symbols if s_ != x), Symbol("t"))
    if f.free_symbols - {t, x}:
        return False
    a, b = parse_math(lo), parse_math(hi)
    if not (a.has(x) or b.has(x)):
        return False
    d = sp.simplify(f.subs(t, b) * sp.diff(b, x) - f.subs(t, a) * sp.diff(a, x))
    res.interpretation(rf"\frac{{d}}{{dx}} \int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{t}", f"d/dx ∫[{txt(a)}, {txt(b)}] {txt(f)} d{t}")
    res.add(T("Résultat"), item(d), primary=True)
    res.add(T("Méthode"), item(latex=r"\frac{d}{dx}\int_{a(x)}^{b(x)} f(t)\,dt = f(b(x))\,b'(x) - f(a(x))\,a'(x)",
                               text="d/dx ∫[a(x), b(x)] f(t) dt = f(b(x)) b'(x) - f(a(x)) a'(x)", caption=T("théorème fondamental de l'analyse")))
    return True


def _hw_kinematics(q, low, res):
    m = re.match(r"^(?:[sxph]|position)\s*\(\s*t\s*\)\s*=\s*(.+?)\s*[,.;]\s*(?:find\s+|give\s+|calculer\s+|d[ée]terminer\s+)?(?:the\s+|la\s+|l')?"
                 r"(velocity|speed|acceleration|vitesse|acc[ée]l[ée]ration)(?:\s+(?:and|et)\s+(?:the\s+|l')?(?:velocity|acceleration|speed|vitesse|acc[ée]l[ée]ration))?"
                 r"(?:\s+(?:at|en|à|a)\s+t\s*=\s*(.+?))?\s*$", q, re.I)
    if m:
        s = parse_math(m.group(1))
        t = Symbol("t")
        if s.free_symbols - {t}:
            return False
        v, a = sp.diff(s, t), sp.diff(s, t, 2)
        res.interpretation(rf"s(t) = {tex(s)}", f"s(t) = {txt(s)}")
        res.add(pick("Vitesse", "Velocity"), item(latex=rf"v(t) = s'(t) = {tex(v)}", text=f"v(t) = s'(t) = {txt(v)}"), primary=True)
        res.add(T("Accélération"), item(latex=rf"a(t) = v'(t) = {tex(a)}", text=f"a(t) = v'(t) = {txt(a)}"))
        if m.group(3):
            t0 = _hw_num(m.group(3))
            res.add(T("En t = %(t)s", t=txt(t0)), [item(latex=rf"s({tex(t0)}) = {tex(s.subs(t, t0))},\quad v({tex(t0)}) = {tex(v.subs(t, t0))},\quad a({tex(t0)}) = {tex(a.subs(t, t0))}",
                                                        text=f"s = {txt(s.subs(t, t0))}, v = {txt(v.subs(t, t0))}, a = {txt(a.subs(t, t0))}")])
        rest = sp.solveset(v, t, sp.Interval(0, oo))
        if isinstance(rest, sp.FiniteSet) and rest:
            res.add(T("Arrêts"), item(latex=", ".join(f"t = {tex(r_)}" for r_ in sorted(rest, key=float)), text=", ".join(f"t = {txt(r_)}" for r_ in sorted(rest, key=float)),
                                      caption=T("instants où la vitesse s'annule (t ≥ 0)")))
        return True
    m = re.match(r"^v\s*\(\s*t\s*\)\s*=\s*(.+?)\s*[,.;]\s*(?:find\s+|calculer\s+|d[ée]terminer\s+)?(?:the\s+|le\s+|la\s+)?(displacement|(?:total\s+)?distance(?:\s+traveled|\s+travelled)?|"
                 r"d[ée]placement|distance(?:\s+parcourue)?)\s+(?:from|between|entre|de)\s+t\s*=\s*(.+?)\s+(?:to|and|et|à)\s+t\s*=\s*(.+?)\s*$", q, re.I)
    if not m:
        return False
    v = parse_math(m.group(1))
    t = Symbol("t")
    if v.free_symbols - {t}:
        return False
    a, b = _hw_num(m.group(3)), _hw_num(m.group(4))
    disp = sp.simplify(sp.integrate(v, (t, a, b)))
    roots = sorted([r_ for r_ in sp.solveset(v, t, sp.Interval.open(a, b)) if r_.is_real], key=float) if isinstance(sp.solveset(v, t, sp.Interval.open(a, b)), sp.FiniteSet) else []
    pts = [a] + roots + [b]
    dist = sp.simplify(sum(abs(sp.integrate(v, (t, pts[i], pts[i + 1]))) for i in range(len(pts) - 1)))
    res.interpretation(rf"v(t) = {tex(v)},\ t \in [{tex(a)}, {tex(b)}]", f"v(t) = {txt(v)}, t ∈ [{txt(a)}, {txt(b)}]")
    res.add(T("Déplacement"), item(latex=rf"\int_{{{tex(a)}}}^{{{tex(b)}}} v(t)\,dt = {tex(disp)}", text=f"∫ v dt = {txt(disp)}"), primary=True)
    res.add(T("Distance parcourue"), item(latex=rf"\int_{{{tex(a)}}}^{{{tex(b)}}} |v(t)|\,dt = {tex(dist)}", text=f"∫ |v| dt = {txt(dist)}",
                                          caption=T("la vitesse change de signe en t = %(r)s", r=", ".join(txt(r_) for r_ in roots)) if roots else None))
    return True


_SUVAT = {"s": "s", "u": "u", "v": "v", "a": "a", "t": "t"}


def _hw_suvat(q, low, res):
    m = re.match(r"^(?:suvat\s*:?\s*)?((?:[suvat]\s*=\s*-?[\d.]+\s*(?:m/s²|m/s\^2|m\s*s\^-2|m/s|ms\^-1|m|s)?\s*(?:,|;|and)?\s*){3})\s*,?\s*(?:find|calculate|what\s+is|work\s+out|trouver|calculer)\s+([suvat])\s*\??$",
                 q, re.I)
    if not m:
        return False
    known = {mm.group(1).lower(): sp.nsimplify(mm.group(2)) for mm in re.finditer(r"\b([suvat])\s*=\s*(-?[\d.]+)", m.group(1), re.I)}
    target = m.group(2).lower()
    if len(known) != 3 or target in known:
        return False
    missing = next(k for k in "suvat" if k not in known and k != target)
    s, u, v, a, t = sp.symbols("s u v a t")
    eqs = {"s": (Eq(v, u + a * t), "v = u + at"), "v": (Eq(s, u * t + a * t ** 2 / 2), "s = ut + ½at²"), "a": (Eq(s, (u + v) * t / 2), "s = ½(u + v)t"),
           "t": (Eq(v ** 2, u ** 2 + 2 * a * s), "v² = u² + 2as"), "u": (Eq(s, v * t - a * t ** 2 / 2), "s = vt − ½at²")}
    eq, name = eqs[missing]
    sym = Symbol(target)
    sols = [s_ for s_ in sp.solve(eq.subs({Symbol(k): val for k, val in known.items()}), sym) if s_.is_real]
    if target == "t":
        sols = [s_ for s_ in sols if s_ >= 0]
    if not sols:
        raise _HomeworkError(T("Aucune solution réelle avec ces données."))
    unit = {"s": "m", "u": "m/s", "v": "m/s", "a": "m/s²", "t": "s"}[target]
    res.interpretation(", ".join(f"{k} = {tex(val)}" for k, val in known.items()) + rf",\ {target} = ?", ", ".join(f"{k} = {txt(val)}" for k, val in known.items()))
    res.add(T("Résultat"), [item(latex=rf"{target} = {tex(s_)}" + ("" if s_.is_Rational else rf" \approx {num_str(sp.N(s_, 12), 6)[0]}") + rf"\ \text{{{unit}}}",
                                 text=f"{target} = {txt(s_)}" + ("" if s_.is_Rational else f" ≈ {num_str(sp.N(s_, 12), 6)[0]}") + f" {unit}") for s_ in sols],
            primary=True)
    res.add(T("Méthode"), item(latex=sp.latex(eq), text=name, caption=T("équation du mouvement uniformément accéléré sans %(m)s", m=missing)))
    return True


# ---------------------------------------------------------------------------------------------------- statistics

def _hw_find(pat, text):
    mm = re.search(pat, text, re.I)
    return sp.nsimplify(mm.group(1).replace(",", ".")) if mm else None


def _hw_tails(text, stat):
    if re.search(r"one[- ]tailed|one[- ]sided|unilat[ée]ral", text, re.I):
        return "greater" if stat > 0 else "less"
    if re.search(r"greater|more\s+than|>|sup[ée]rieure?", text, re.I):
        return "greater"
    if re.search(r"less\s+than|smaller|<|inf[ée]rieure?", text, re.I):
        return "less"
    return "two"


def _hw_stats_tests(q, low, res):
    from scipy import stats as sst
    num = r"(-?\d+(?:[.,]\d+)?)"
    if re.search(r"\bt[- ]test\b|\btest\s+t\b|test\s+de\s+student", low) and re.search(r"\bn\s*=", low) and not re.search(r"[\[{]", q):
        xbar = _hw_find(r"(?:sample\s+)?(?:mean|moyenne(?:\s+de\s+l'[ée]chantillon)?|x̄)\s*(?:=|of|de)?\s*" + num, q)
        mu0 = _hw_find(r"(?:hypothesi[sz]ed\s+mean|null\s+mean|claimed\s+mean|μ0|μ₀|mu0|against|vs\.?|contre|moyenne\s+(?:th[ée]orique|de\s+r[ée]f[ée]rence))\s*(?:=|of|de)?\s*" + num, q)
        sd = _hw_find(r"(?:\bs\b|\bsd\b|standard\s+deviation|[ée]cart[- ]type)\s*(?:=|of|de)?\s*" + num, q)
        n = _hw_find(r"\bn\s*=\s*(\d+)", q)
        if None in (xbar, mu0, sd, n):
            return False
        tstat = float((xbar - mu0) / (sd / sp.sqrt(n)))
        df = int(n) - 1
        kind = _hw_tails(re.sub(r"(?:hypothesi[sz]ed\s+)?mean\s*\d", "", low), tstat)
        p = (2 * sst.t.sf(abs(tstat), df) if kind == "two" else sst.t.sf(tstat, df) if kind == "greater" else sst.t.cdf(tstat, df))
        alpha = (_hw_find(r"(\d+(?:\.\d+)?)\s*%\s*(?:significance|level|signification|seuil)", q) or sp.Integer(5)) / 100
        res.interpretation(rf"\bar x = {tex(xbar)},\ \mu_0 = {tex(mu0)},\ s = {tex(sd)},\ n = {n}", f"x̄ = {txt(xbar)}, μ0 = {txt(mu0)}, s = {txt(sd)}, n = {n}")
        res.add(T("Statistique de test"), item(latex=rf"t = \frac{{\bar x - \mu_0}}{{s/\sqrt n}} \approx {tstat:.6g},\quad \text{{ddl}} = {df}" if _lang_is_fr() else
                                               rf"t = \frac{{\bar x - \mu_0}}{{s/\sqrt n}} \approx {tstat:.6g},\quad \text{{df}} = {df}", text=f"t ≈ {tstat:.6g}, df = {df}"),
                primary=True)
        res.add(T("p-valeur"), item(latex=rf"p \approx {p:.6g}", text=f"p ≈ {p:.6g}", caption={"two": T("test bilatéral"), "greater": T("test unilatéral à droite"),
                                                                                                "less": T("test unilatéral à gauche")}[kind]))
        res.add(T("Conclusion"), note(T("p < %(a)s : on rejette H₀ au seuil de %(a)s.", a=_decimal(alpha)[1]) if p < alpha else
                                      T("p ≥ %(a)s : on ne rejette pas H₀ au seuil de %(a)s.", a=_decimal(alpha)[1])))
        return True
    m = re.search(r"(?:two[- ]proportions?\s+z[- ]test|z[- ]test\s+for\s+two\s+proportions|test\s+de\s+comparaison\s+de\s+deux\s+proportions|comparer\s+deux\s+proportions)\s*:?\s*"
                  r"(\d+)\s*(?:out\s+of|/|sur)\s*(\d+)\s*(?:vs\.?|versus|and|et|,)\s*(\d+)\s*(?:out\s+of|/|sur)\s*(\d+)", low)
    if m:
        x1, n1, x2, n2 = (int(g) for g in m.groups())
        p1, p2, pp = x1 / n1, x2 / n2, (x1 + x2) / (n1 + n2)
        z = (p1 - p2) / math.sqrt(pp * (1 - pp) * (1 / n1 + 1 / n2))
        kind = _hw_tails(low[m.end():], z)
        p = 2 * sst.norm.sf(abs(z)) if kind == "two" else sst.norm.sf(z) if kind == "greater" else sst.norm.cdf(z)
        res.interpretation(rf"\hat p_1 = {x1}/{n1},\ \hat p_2 = {x2}/{n2}", f"p1 = {x1}/{n1}, p2 = {x2}/{n2}")
        res.add(T("Statistique de test"), item(latex=rf"z = \frac{{\hat p_1 - \hat p_2}}{{\sqrt{{\hat p(1-\hat p)\left(\frac1{{n_1}} + \frac1{{n_2}}\right)}}}} \approx {z:.6g}",
                                               text=f"z ≈ {z:.6g}"), primary=True)
        res.add(T("p-valeur"), item(latex=rf"p \approx {p:.6g}", text=f"p ≈ {p:.6g}", caption={"two": T("test bilatéral"), "greater": T("test unilatéral à droite"),
                                                                                                "less": T("test unilatéral à gauche")}[kind]))
        res.add(T("Détails"), item(latex=rf"\hat p_1 \approx {p1:.4g},\ \hat p_2 \approx {p2:.4g},\ \hat p \approx {pp:.4g}",
                                   text=f"p1 ≈ {p1:.4g}, p2 ≈ {p2:.4g}, pooled p ≈ {pp:.4g}" if not _lang_is_fr() else f"p1 ≈ {p1:.4g}, p2 ≈ {p2:.4g}, p commun ≈ {pp:.4g}",
                                   caption=T("proportion commune sous H₀")))
        res.add(T("Conclusion"), note(T("p < %(a)s : on rejette H₀ au seuil de %(a)s.", a="0.05") if p < 0.05 else
                                      T("p ≥ %(a)s : on ne rejette pas H₀ au seuil de %(a)s.", a="0.05")))
        return True
    m = re.search(r"(?:hypothesis\s+test|test\s+d'hypoth[èe]se|binomial\s+test|test\s+binomial).*?B\s*\(\s*(\d+)\s*,\s*([\d.,]+)\s*\).*?X\s*=\s*(\d+)", q, re.I)
    if m:
        n, p0, xo = int(m.group(1)), float(m.group(2).replace(",", ".")), int(m.group(3))
        alpha = float(_hw_find(r"(\d+(?:\.\d+)?)\s*%", q) or 5) / 100
        two = re.search(r"two[- ]tailed|two[- ]sided|bilat[ée]ral", low) is not None
        upper = xo > n * p0
        tail = sst.binom.sf(xo - 1, n, p0) if upper else sst.binom.cdf(xo, n, p0)
        thr = alpha / 2 if two else alpha
        res.interpretation(rf"X \sim \mathcal{{B}}({n},\ {_decimal(sp.nsimplify(p0))[1]}),\ x = {xo}", f"X ~ B({n}, {p0}), x = {xo}")
        res.add(T("p-valeur"), item(latex=rf"P(X {'\\ge' if upper else '\\le'} {xo}) \approx {tail:.6g}", text=f"P(X {'≥' if upper else '≤'} {xo}) ≈ {tail:.6g}",
                                    caption=T("test bilatéral : on compare à α/2") if two else T("test unilatéral")), primary=True)
        res.add(T("Conclusion"), note(T("%(p)s < %(a)s : résultat significatif, on rejette H₀.", p=f"{tail:.4g}", a=f"{thr:g}") if tail < thr else
                                      T("%(p)s ≥ %(a)s : résultat non significatif, on ne rejette pas H₀.", p=f"{tail:.4g}", a=f"{thr:g}")))
        if upper:
            c = next(k for k in range(n + 2) if sst.binom.sf(k - 1, n, p0) <= thr)
            crit = rf"X \ge {c}"
            ct = f"X ≥ {c}"
        else:
            c = max(k for k in range(-1, n + 1) if k < 0 or sst.binom.cdf(k, n, p0) <= thr)
            crit, ct = (rf"X \le {c}", f"X ≤ {c}") if c >= 0 else (r"\varnothing", "∅")
        res.add(T("Région critique"), item(latex=crit, text=ct, caption=T("au seuil %(a)s", a=f"{thr:g}")))
        return True
    m = re.match(r"^(?:the\s+)?margin\s+of\s+error\s+(?:for|of|with)\s+(.+)$|^(?:la\s+)?marge\s+d'erreur\s+(?:pour|de|avec)\s+(.+)$", q, re.I)
    if m:
        body = m.group(1) or m.group(2)
        level = _hw_find(r"(\d+(?:\.\d+)?)\s*%\s*(?:confidence|confiance|level|niveau)?", body) or 95
        n = _hw_find(r"\bn\s*=\s*(\d+)", body)
        p = _hw_find(r"(?<![a-z])p\s*(?:̂|hat)?\s*=\s*(\d+(?:[.,]\d+)?)", body)
        sd = _hw_find(r"(?:σ|sigma|\bsd\b|\bs\b|standard\s+deviation|[ée]cart[- ]type)\s*=?\s*(\d+(?:[.,]\d+)?)", body)
        if n is None or (p is None and sd is None):
            return False
        z = sst.norm.ppf(1 - (1 - float(level) / 100) / 2)
        E = z * (math.sqrt(float(p) * (1 - float(p)) / int(n)) if p is not None else float(sd) / math.sqrt(int(n)))
        res.interpretation((rf"\hat p = {tex(p)}" if p is not None else rf"\sigma = {tex(sd)}") + rf",\ n = {n},\ {tex(level)}\,\%", body)
        res.add(T("Marge d'erreur"), item(latex=rf"E \approx {E:.6g}", text=f"E ≈ {E:.6g}"), primary=True)
        res.add(T("Formule"), item(latex=(rf"E = z\sqrt{{\frac{{\hat p(1-\hat p)}}{{n}}}},\ z \approx {z:.4f}" if p is not None else rf"E = z\,\frac{{\sigma}}{{\sqrt n}},\ z \approx {z:.4f}"),
                                   text=(f"E = z √(p(1-p)/n), z ≈ {z:.4f}" if p is not None else f"E = z σ/√n, z ≈ {z:.4f}")))
        return True
    m = re.match(r"^(?:the\s+)?(?:minimum\s+)?sample\s+size\s+(?:needed\s+|required\s+)?(?:for|to\s+(?:get|obtain|have))\s+(?:a\s+)?margin\s+of\s+error\s+(?:of\s+)?(.+)$|"
                 r"^(?:la\s+)?taille\s+(?:minimale\s+)?(?:d'|de\s+l')[ée]chantillon\s+(?:n[ée]cessaire\s+)?pour\s+une\s+marge\s+d'erreur\s+de\s+(.+)$", q, re.I)
    if m:
        body = m.group(1) or m.group(2)
        mE = re.match(r"\s*([\d.,]+)\s*(%?)", body)
        if not mE:
            return False
        E = float(mE.group(1).replace(",", ".")) / (100 if mE.group(2) else 1)
        rest = body[mE.end():]
        level = float(_hw_find(r"(\d+(?:\.\d+)?)\s*%", rest) or 95)
        p = _hw_find(r"(?<![a-z])p\s*=\s*(\d+(?:[.,]\d+)?)", rest)
        sd = _hw_find(r"(?:σ|sigma|\bsd\b|standard\s+deviation|[ée]cart[- ]type)\s*=?\s*(\d+(?:[.,]\d+)?)", rest)
        z = sst.norm.ppf(1 - (1 - level / 100) / 2)
        if sd is not None:
            nn = (z * float(sd) / E) ** 2
            form_l, form_t = rf"n \ge \left(\frac{{z\sigma}}{{E}}\right)^2 \approx {nn:.6g}", f"n ≥ (zσ/E)² ≈ {nn:.6g}"
        else:
            pv = float(p) if p is not None else 0.5
            nn = z ** 2 * pv * (1 - pv) / E ** 2
            form_l, form_t = rf"n \ge \frac{{z^2 \hat p(1-\hat p)}}{{E^2}} \approx {nn:.6g}", f"n ≥ z² p(1-p)/E² ≈ {nn:.6g}"
        res.interpretation(rf"E = {E:g},\ {level:g}\,\%", body)
        res.add(T("Taille d'échantillon"), item(latex=rf"n = {math.ceil(nn - 1e-9)}", text=f"n = {math.ceil(nn - 1e-9)}"), primary=True)
        res.add(T("Formule"), [item(latex=form_l, text=form_t, caption=T("z ≈ %(z)s ; arrondi à l'entier supérieur", z=f"{z:.4f}"))]
                + ([note(T("Sans estimation de p, on prend p = 0,5 (cas le plus défavorable)."))] if sd is None and p is None else []))
        return True
    return False


def _hw_discrete_rv(q, low, res):
    m = (re.match(r"^(?:the\s+)?(?:expected\s+value|expectation|mean|variance|standard\s+deviation)(?:\s*(?:,|and)\s*(?:the\s+)?(?:variance|standard\s+deviation|mean))*\s+of\s+"
                  r"(?:a\s+(?:discrete\s+)?random\s+variable\s+)?X\s*(?:,\s*)?(?:with|taking|that\s+takes|which\s+takes)\s+(?:the\s+)?values?\s+(.+?)\s*,?\s+(?:and|with)\s+(?:the\s+)?"
                  r"(?:respective\s+|corresponding\s+)?probabilit(?:y|ies)\s+(.+?)(?:\s+respectively)?\s*$", q, re.I)
         or re.match(r"^(?:l')?(?:esp[ée]rance|variance|[ée]cart[- ]type)(?:\s*(?:,|et)\s*(?:la\s+|l')?(?:variance|[ée]cart[- ]type))*\s+de\s+(?:la\s+variable\s+al[ée]atoire\s+)?X\s+"
                     r"(?:prenant|qui\s+prend|avec)\s+(?:les\s+)?valeurs\s+(.+?)\s*,?\s+(?:et|avec)\s+(?:les\s+)?probabilit[ée]s\s+(?:respectives\s+)?(.+?)\s*$", q, re.I))
    if not m:
        return False
    sep = r"\s*;\s*|,\s+" if _lang_is_fr() else r"\s*[,;]\s*"
    xs = [_hw_num(v) for v in re.split(sep, m.group(1).strip().rstrip(",")) if v.strip()]
    ps = [_hw_num(v) for v in re.split(sep, m.group(2).strip().rstrip(",")) if v.strip()]
    if len(xs) != len(ps) or len(xs) < 2:
        raise _HomeworkError(T("Il faut autant de valeurs que de probabilités."))
    tot = sum(ps)
    E = sum(x_ * p_ for x_, p_ in zip(xs, ps))
    V = sum(p_ * (x_ - E) ** 2 for x_, p_ in zip(xs, ps))
    res.interpretation(r",\ ".join(rf"P(X = {tex(x_)}) = {tex(p_)}" for x_, p_ in zip(xs, ps)), ", ".join(f"P(X = {txt(x_)}) = {txt(p_)}" for x_, p_ in zip(xs, ps)))
    if tot != 1:
        res.add(T("Remarque"), note(T("La somme des probabilités vaut %(s)s, pas 1.", s=txt(tot))))
    res.add(T("Espérance"), item(latex=rf"E(X) = \sum x_i p_i = {tex(E)}" + ("" if _decimal(E)[0] else rf" \approx {_decimal(E)[1]}"),
                                 text=f"E(X) = {txt(E)}" + (f" = {_decimal(E)[1]}" if E.is_Rational and not E.is_Integer and _decimal(E)[0] else "")), primary=True)
    res.add(T("Variance et écart type"), [item(latex=rf"V(X) = \sum p_i (x_i - E(X))^2 = {tex(V)}", text=f"V(X) = {txt(V)}"),
                                           item(latex=rf"\sigma(X) = \sqrt{{V(X)}} = {tex(sp.sqrt(V))} \approx {num_str(sp.N(sp.sqrt(V), 12), 6)[0]}",
                                                text=f"σ(X) ≈ {num_str(sp.N(sp.sqrt(V), 12), 6)[0]}")])
    return True


def _hw_independence(q, low, res):
    m = (re.match(r"^(?:are\s+)?(?:the\s+events\s+)?A\s+and\s+B\s+(?:are\s+)?independent\s*\??\s*(?:if|given(?:\s+that)?|when|with|:)\s*(.+)$", q, re.I)
         or re.match(r"^(.+?)\s*[,.;]\s*(?:are\s+(?:the\s+events\s+)?A\s+and\s+B\s+independent|A\s+et\s+B\s+sont-ils\s+ind[ée]pendants|"
                     r"les\s+[ée]v[ée]nements\s+A\s+et\s+B\s+sont-ils\s+ind[ée]pendants)\s*\??$", q, re.I)
         or re.match(r"^(?:les\s+[ée]v[ée]nements\s+)?A\s+et\s+B\s+sont-ils\s+ind[ée]pendants\s*\??\s*(?:si|sachant\s+que|avec|:)\s*(.+)$", q, re.I))
    if not m:
        return False
    body = m.group(1)
    num = r"\s*=\s*(\d+(?:[.,]\d+)?(?:/\d+)?)"
    pa = _hw_find(r"P\s*\(\s*A\s*\)" + num, body)
    pb = _hw_find(r"P\s*\(\s*B\s*\)" + num, body)
    pab = _hw_find(r"P\s*\(\s*A\s*(?:∩|and|et|\\cap|n)\s*B\s*\)" + num, body)
    pou = _hw_find(r"P\s*\(\s*A\s*(?:∪|or|ou|\\cup|u)\s*B\s*\)" + num, body)
    if pa is None or pb is None or (pab is None and pou is None):
        return False
    derived = pab is None
    if derived:
        pab = pa + pb - pou
    prod = pa * pb
    res.interpretation(rf"P(A) = {tex(pa)},\ P(B) = {tex(pb)},\ P(A \cap B) = {tex(pab)}", f"P(A) = {txt(pa)}, P(B) = {txt(pb)}, P(A ∩ B) = {txt(pab)}")
    res.add(T("Résultat"), note(T("Oui : P(A ∩ B) = P(A) × P(B), les événements sont indépendants.") if pab == prod else
                                T("Non : P(A ∩ B) ≠ P(A) × P(B), les événements ne sont pas indépendants.")), primary=True)
    res.add(T("Vérification"), ([item(latex=rf"P(A \cap B) = P(A) + P(B) - P(A \cup B) = {tex(pab)}", text=f"P(A ∩ B) = {txt(pab)}")] if derived else [])
            + [item(latex=rf"P(A) \times P(B) = {tex(pa)} \times {tex(pb)} = {tex(prod)}", text=f"P(A) × P(B) = {txt(prod)}"),
               item(latex=rf"P(A \cap B) = {tex(pab)} {'=' if pab == prod else r'\neq'} {tex(prod)}", text=f"P(A ∩ B) = {txt(pab)} {'=' if pab == prod else '≠'} {txt(prod)}")])
    return True


def _hw_sum_infinity(q, low, res):
    m = (re.match(r"^(?:the\s+)?sum\s+to\s+infinity\s+(?:of\s+)?(?:the\s+(?:geometric\s+)?(?:series|sequence)\s+)?(.+?)\s*[+,]?\s*(?:\.\.\.|…)?$", q, re.I)
         or re.match(r"^(?:la\s+)?somme\s+(?:de\s+la\s+s[ée]rie\s+g[ée]om[ée]trique\s+(?:infinie\s+)?|infinie\s+de\s+|des\s+termes\s+de\s+la\s+suite\s+infinie\s+)"
                     r"(.+?)\s*[+,]?\s*(?:\.\.\.|…)?$", q, re.I))
    if not m:
        return False
    body = m.group(1).strip().rstrip("+,").strip()
    if "+" in body or re.search(r"\s-\s", body):
        parts = [p_.strip() for p_ in re.sub(r"\s+-\s*", " + -", body).split("+") if p_.strip()]
    else:
        parts = [p_.strip() for p_ in re.split(r"\s*[,;]\s+|\s*;\s*|(?<=\d),(?=\s)", body) if p_.strip()]
    try:
        vals = [sp.nsimplify(parse_math(p_)) for p_ in parts]
    except ParseError:
        return False
    if len(vals) < 2 or not all(v.is_Rational for v in vals) or vals[0] == 0:
        return False
    qr = vals[1] / vals[0]
    if any(vals[i + 1] != vals[i] * qr for i in range(len(vals) - 1)):
        raise _HomeworkError(T("Les termes %(t)s ne forment pas une suite géométrique.", t=", ".join(txt(v) for v in vals)))
    res.interpretation(" + ".join(tex(v) for v in vals) + r" + \cdots", " + ".join(txt(v) for v in vals) + " + …")
    if abs(qr) >= 1:
        res.add(T("Résultat"), note(T("La série diverge : la raison %(q)s vérifie |q| ≥ 1.", q=txt(qr))), primary=True)
        return True
    S_ = vals[0] / (1 - qr)
    res.add(T("Résultat"), item(latex=tex(S_) + ("" if _decimal(S_)[0] and S_.is_Integer else rf" \approx {_decimal(S_)[1]}"), text=txt(S_)), primary=True)
    res.add(T("Méthode"), [item(latex=rf"q = \frac{{{tex(vals[1])}}}{{{tex(vals[0])}}} = {tex(qr)}", text=f"q = {txt(qr)}", caption=T("raison ; |q| < 1, la série converge")),
                           item(latex=rf"S = \frac{{a}}{{1 - q}} = \frac{{{tex(vals[0])}}}{{1 - {paren_tex(qr)}}} = {tex(S_)}", text=f"S = a/(1 - q) = {txt(S_)}")])
    return True


class _HomeworkError(ParseError):
    """A homework sub-handler's message meant for the reader; a mere parse failure lets the later handlers try."""


_HOMEWORK_SUBS = (_hw_identity, _hw_trig_given, _hw_triangle, _hw_conic, _hw_polar_point, _hw_polar_equation, _hw_parametric, _hw_polar_area,
             _hw_intercepts, _hw_perp_slope, _hw_variation, _hw_is_solution, _hw_logcombine, _hw_growth, _hw_end_behavior,
             _hw_discontinuities, _hw_amplitude, _hw_subject, _hw_solve_interval, _hw_factor_theorem, _hw_normal_line, _hw_linear_approx,
             _hw_differentiable, _hw_mvt, _hw_ftc, _hw_kinematics, _hw_suvat, _hw_stats_tests, _hw_discrete_rv, _hw_independence,
             _hw_sum_infinity)


def handle_homework(q, res):
    """Homework wording (US, UK and French classes): the sub-handlers of _HOMEWORK_SUBS, in turn."""
    low = q.lower().replace("’", "'").strip()
    for sub in _HOMEWORK_SUBS:
        saved = {k: (list(v) if isinstance(v, list) else v) for k, v in vars(res).items()}
        try:
            if sub(q, low, res):
                return True
        except _HomeworkError:
            raise
        except ParseError:                      # « f est-elle continue en 0 avec f(x) = … »: not ours after all
            res.__dict__.clear()
            res.__dict__.update(saved)
    return False
