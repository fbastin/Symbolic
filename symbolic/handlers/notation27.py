"""Round 27 (part A): small questions met in exercises — comparing two numbers (« comparer 2^30 et 10^9 », « plus grand de
3/7 et 5/12 »), ratios « 5:2 », intervals « [1; 5] », lists of integers, tables of values, Chasles' relation for vectors,
Hamilton's quaternions, equilibria of x' = f(x) and their stability, the next perfect number, the Fibonacci sequence,
the permutations of a word or a list, and short definitions (heat and wave equations, orthogonal matrices)."""

from __future__ import annotations

import math
import re
from itertools import islice, permutations

import sympy as sp
from sympy.algebras.quaternion import Quaternion
from sympy.utilities.iterables import multiset_permutations

from ..i18n import T, pick
from ..parsing import ParseError, parse_math
from .common import item, note, tex, txt
from .notation26 import _number


def _approx(v, digits=10):
    return str(sp.N(v, digits))


def _value_item(label_tex, label_txt, v):
    """« 2^30 = 1073741824 », with a decimal value when v is not rational."""
    if v.is_Rational:
        shown = "" if label_txt == txt(v) else f" = {txt(v)}"
        return item(latex=label_tex + ("" if not shown else f" = {tex(v)}"), text=label_txt + shown)
    return item(latex=rf"{label_tex} \approx {_approx(v)}", text=f"{label_txt} ≈ {_approx(v)}")


# ------------------------------------------------------------------ comparing numbers

_SPLIT_AND = re.compile(r"\s*(?:,|;|\bet\b|\bou\b|\band\b|\bor\b|\bavec\b|\bwith\b|\bto\b|\bà\b)\s*", re.I)


def _compare(q, res):
    low = q.strip().lower().replace("’", "'")
    m = (re.match(r"^(?:comparer|compare[rz]?|comparaison\s+(?:de|entre)|comparison\s+of)\s+(?P<l>.+)$", low)
         or re.match(r"^(?:(?:quel\s+est\s+)?le\s+|which\s+is\s+the\s+|the\s+)?(?P<k>plus\s+grand|plus\s+petit|larger|largest|greater|greatest|bigger|"
                     r"smaller|smallest|lesser)(?:\s+(?:nombre|number))?\s+(?:de|des\s+(?:deux\s+)?nombres|entre|of|between)\s+(?P<l>.+)$", low)
         or re.match(r"^(?:which\s+is\s+(?P<k>larger|greater|bigger|smaller)|lequel\s+est\s+le\s+(?P<k2>plus\s+grand|plus\s+petit))\s*,?\s*(?P<l>.+)$",
                     low))
    if not m:
        return False
    kind = (m.groupdict().get("k") or m.groupdict().get("k2") or "").strip()
    parts = [p for p in _SPLIT_AND.split(m.group("l").strip()) if p]
    if len(parts) < 2 or len(parts) > 10:
        return False
    values = [_number(p) for p in parts]
    if any(v is None for v in values):
        return False
    shown = [tex(parse_math(p)) for p in parts]
    order = sorted(range(len(values)), key=lambda i: float(sp.N(values[i], 40)))
    if len(values) == 2:
        a, b = values
        d = sp.simplify(a - b)
        rel_tex, rel_txt = ("=", "=") if d == 0 else (">", ">") if d > 0 else ("<", "<")
        relation = item(latex=f"{shown[0]} {rel_tex} {shown[1]}", text=f"{parts[0]} {rel_txt} {parts[1]}")
    else:
        relation = item(latex=" < ".join(shown[i] for i in order).replace("<", r"\leq") if len(set(values)) < len(values)
                        else " < ".join(shown[i] for i in order),
                        text=" < ".join(parts[i] for i in order) if len(set(values)) == len(values) else " ≤ ".join(parts[i] for i in order))
    res.interpretation(T(r"\text{comparer } %(l)s", l=r",\ ".join(shown)), T("comparer %(l)s", l=", ".join(parts)))
    if kind:
        biggest = not kind.startswith(("plus petit", "small", "less"))
        best = order[-1] if biggest else order[0]
        v = values[best]
        exact = v.is_Integer or (v.is_Rational and parts[best].replace(" ", "") == txt(v).replace(" ", ""))
        res.add(T("Plus grand") if biggest else T("Plus petit"),
                item(latex=shown[best] + ("" if exact and v.is_Integer else rf" \approx {_approx(v)}"),
                     text=parts[best] + ("" if exact and v.is_Integer else f" ≈ {_approx(v)}")), primary=True)
        res.add(T("Comparaison"), relation)
    else:
        res.add(T("Résultat"), relation, primary=True)
    res.add(T("Valeurs"), [_value_item(s, p, v) if not v.is_Rational or v.is_Integer
                           else item(latex=rf"{s} \approx {_approx(v)}", text=f"{p} ≈ {_approx(v)}") for s, p, v in zip(shown, parts, values)])
    if len(values) == 2:
        a, b = values
        if a.is_Rational and b.is_Rational and not (a.is_Integer and b.is_Integer):
            den = sp.ilcm(a.q, b.q)
            res.add(T("Méthode"), item(latex=rf"{tex(a)} = \frac{{{a.p * den // a.q}}}{{{den}}},\quad {tex(b)} = \frac{{{b.p * den // b.q}}}{{{den}}}",
                                       text=f"{txt(a)} = {a.p * den // a.q}/{den}, {txt(b)} = {b.p * den // b.q}/{den}",
                                       caption=T("même dénominateur : on compare les numérateurs")))
        elif d != 0:
            diff = sp.Abs(d)
            res.add(T("Écart"), item(latex=r"\left|" + rf"{shown[0]} - {shown[1]}" + r"\right| = " + (tex(diff) if diff.is_Rational else _approx(diff)),
                                     text=f"|{parts[0]} − {parts[1]}| = " + (txt(diff) if diff.is_Rational else _approx(diff))))
            if b != 0 and a != 0:
                r = sp.simplify(a / b)
                res.add(T("Rapport"), item(latex=rf"\frac{{{shown[0]}}}{{{shown[1]}}} " + (f"= {tex(r)}" if r.is_Rational and r.q < 10**6 else "")
                                           + ("" if r.is_Integer else rf" \approx {_approx(r)}"),
                                           text=f"({parts[0]})/({parts[1]}) ≈ {_approx(r)}"))
    return True


# ------------------------------------------------------------------ ratios « 5:2 »

_RATIO = r"\d+(?:\.\d+)?(?:\s*:\s*\d+(?:\.\d+)?)+"


def _ratio(q, res):
    s = q.strip()
    m = (re.match(rf"^(?:(?:le\s+)?(?:rapport|ratio)|(?:la\s+)?proportion|(?:the\s+)?ratio(?:\s+of)?|(?P<scale>(?:l')?[ée]chelle|(?:the\s+|a\s+)?(?:map\s+)?scale))"
                  rf"\s+(?:de\s+|of\s+)?({_RATIO})$", s, re.I)
         or re.match(rf"^({_RATIO})\s+ratio$", s, re.I))
    if not m:
        m = re.match(rf"^({_RATIO})$", s)
        if not m or re.fullmatch(r"(?:[01]?\d|2[0-3])\s*:\s*[0-5]\d(?:\s*:\s*[0-5]\d)?", s):     # 12:30 is a time
            return False
    body = m.group(m.lastindex)
    terms = [sp.nsimplify(t) for t in re.split(r"\s*:\s*", body)]
    if any(t == 0 for t in terms) or len(terms) > 8:
        return False
    written = ":".join(re.split(r"\s*:\s*", body))
    scale = len(terms) == 2 and terms[0] == 1 and terms[1].is_Integer and (terms[1] >= 100 or m.groupdict().get("scale"))
    if scale:
        n = int(terms[1])
        res.interpretation(T(r"\text{échelle } %(r)s", r=written.replace(":", r"{:}")), T("échelle %(r)s", r=written))
        real = sp.Integer(n) / 100
        res.add(T("Échelle"), note(T("1 cm sur la carte représente %(n)s cm, soit %(d)s, en réalité.", n=f"{n:,}".replace(",", pick(" ", ",")),
                                     d=f"{txt(real)} m" if real < 1000 else f"{txt(real / 1000)} km")), primary=True)
        res.add(T("Inversement"), note(T("1 km en réalité mesure %(c)s cm sur la carte.", c=txt(sp.Integer(100000) / n) if (100000 % n == 0)
                                         else f"{float(100000 / n):.4g}")))
        return True
    res.interpretation(T(r"\text{rapport } %(r)s", r=written.replace(":", r"{:}")), T("rapport %(r)s", r=written))
    if len(terms) == 2:
        v = terms[0] / terms[1]
        exact = v.is_Rational and sp.factorint(v.q).keys() <= {2, 5} and len(str(sp.N(v, 30)).rstrip("0")) < 14
        dec = str(sp.N(v, 30)).rstrip("0").rstrip(".") if exact else None
        same = txt(v) == f"{txt(terms[0])}/{txt(terms[1])}"
        res.add(T("Valeur"), item(latex=rf"\frac{{{tex(terms[0])}}}{{{tex(terms[1])}}} " + (f"= {dec}" if dec else ("" if same else f"= {tex(v)} ") + rf"\approx {_approx(v)}"),
                                  text=f"{txt(terms[0])}/{txt(terms[1])} " + (f"= {dec}" if dec else ("" if same else f"= {txt(v)} ") + f"≈ {_approx(v)}")),
                primary=True)
    if all(t.is_Integer for t in terms):
        g = math.gcd(*[int(t) for t in terms])
        if g > 1:
            simple = ":".join(str(int(t) // g) for t in terms)
            res.add(T("Forme simplifiée"), item(latex=f"{written.replace(':', '{:}')} = {simple.replace(':', '{:}')}", text=f"{written} = {simple}",
                                                caption=T("on divise chaque terme par %(g)s", g=g)))
    total = sum(terms)

    def share(t):
        frac_tex, frac_txt = rf"\frac{{{tex(t)}}}{{{tex(total)}}}", f"{txt(t)}/{txt(total)}"
        pct = f"{float(100 * t / total):.4g}"
        return item(latex=frac_tex + ("" if tex(t / total) == frac_tex else f" = {tex(t / total)}") + rf" \approx {pct}\,\%",
                    text=frac_txt + ("" if txt(t / total) == frac_txt else f" = {txt(t / total)}") + f" ≈ {pct} %")
    res.add(T("Parts du total"), [share(t) for t in terms], primary=len(terms) > 2)
    if len(terms) == 2:
        res.add(T("Remarque"), note(T("Le signe « : » note aussi la division (5 : 2 = 2,5). Pour partager une somme, essayez « partager 70 dans le rapport 5:2 ».")))
    return True


# ------------------------------------------------------------------ intervals « [1; 5] »

def _bound(text):
    t = text.strip().replace("∞", "oo").replace("+oo", "oo").replace("+ oo", "oo")
    try:
        v = parse_math(t)
    except Exception:           # noqa: BLE001 - not a bound
        return None
    if not isinstance(v, sp.Expr) or v.free_symbols or not (v.is_real or v in (sp.oo, -sp.oo)):
        return None
    return v


def _interval(q, res):
    s = q.strip()
    m = re.match(r"^(?:(?:l')?intervalle|(?:the\s+)?interval)\s+(?P<i>.+)$", s, re.I)
    body = m.group("i").strip() if m else s
    mi = re.fullmatch(r"([\[\]\(])\s*([^,;\[\]()]+?)\s*([;,])\s*([^,;\[\]()]+?)\s*([\[\]\)])", body)
    if not mi:
        return False
    if not m and not (mi.group(3) == ";" or mi.group(1) == "]" or mi.group(5) == "["):
        return False                                   # [1, 5] alone is a vector or a list
    a, b = _bound(mi.group(2)), _bound(mi.group(4))
    if a is None or b is None or a == sp.oo or b == -sp.oo:
        return False
    if (a - b).is_positive:
        raise ParseError(T("La borne inférieure doit être plus petite que la borne supérieure, par ex. « intervalle [1; 5] »."))
    lo = mi.group(1) in "](" or a == -sp.oo
    ro = mi.group(5) in "[)" or b == sp.oo
    iv = sp.Interval(a, b, lo, ro)
    left_b, right_b = (("]" if lo else "["), ("[" if ro else "]")) if pick("fr", "en") == "fr" else (("(" if lo else "["), (")" if ro else "]"))
    shown_tex = left_b + f"{tex(a)}, {tex(b)}" + right_b
    shown_txt = left_b + f"{txt(a)}, {txt(b)}".replace("oo", "∞") + right_b
    res.interpretation(T(r"\text{intervalle } %(i)s", i=shown_tex), T("intervalle %(i)s", i=shown_txt))
    left = "" if a == -sp.oo else (tex(a) + (" < " if lo else r" \leq "))
    right = "" if b == sp.oo else ((" < " if ro else r" \leq ") + tex(b))
    left_t = "" if a == -sp.oo else (txt(a) + (" < " if lo else " ≤ "))
    right_t = "" if b == sp.oo else ((" < " if ro else " ≤ ") + txt(b))
    if a == b:
        res.add(T("Notation ensembliste"), item(latex=rf"\{{{tex(a)}\}}" if not (lo or ro) else r"\varnothing", text="{" + txt(a) + "}" if not (lo or ro) else "∅"),
                primary=True)
        return True
    res.add(T("Inégalités"), item(latex=rf"{left}x{right}", text=f"{left_t}x{right_t}",
                                  caption=T("ensemble des réels x tels que")), primary=True)
    res.add(T("Notation ensembliste"), item(latex=rf"\{{x \in \mathbb{{R}} \mid {left}x{right}\}}", text=f"{{x ∈ ℝ | {left_t}x{right_t}}}"))
    bounded = a != -sp.oo and b != sp.oo
    nature = (T("intervalle fermé et borné (un segment)") if bounded and not lo and not ro else
              T("intervalle ouvert et borné") if bounded and lo and ro else
              T("intervalle semi-ouvert et borné") if bounded else
              T("intervalle non borné, fermé") if not (lo and a != -sp.oo) and not (ro and b != sp.oo) else T("intervalle non borné, ouvert"))
    res.add(T("Nature"), note(nature))
    if bounded:
        res.add(T("Longueur"), item(latex=rf"{tex(b)} - {tex(a)} = {tex(b - a)}" if a >= 0 else rf"{tex(b)} - ({tex(a)}) = {tex(b - a)}",
                                    text=f"{txt(b)} − ({txt(a)}) = {txt(b - a)}" if a < 0 else f"{txt(b)} − {txt(a)} = {txt(b - a)}"))
        c, r = (a + b) / 2, (b - a) / 2
        res.add(T("Centre et rayon"), [item(latex=rf"c = \frac{{a + b}}{{2}} = {tex(c)}", text=f"c = (a + b)/2 = {txt(c)}", caption=T("centre")),
                                       item(latex=rf"r = \frac{{b - a}}{{2}} = {tex(r)}", text=f"r = (b − a)/2 = {txt(r)}", caption=T("rayon"))])
        ints = list(range(int(sp.ceiling(a)), int(sp.floor(b)) + 1)) if (b - a) <= 40 else None
        if ints is not None:
            ints = [k for k in ints if iv.contains(k) == sp.true]
            res.add(T("Entiers de l'intervalle"), note(pick(" ; ", ", ").join(str(k) for k in ints) if ints else T("aucun")))
    return True


# ------------------------------------------------------------------ the integers from a to b

def _integers(q, res):
    low = q.strip().lower().replace("’", "'")
    m = (re.match(r"^(?:les\s+|liste\s+des\s+)?(?:nombres\s+)?entiers\s+(?:naturels\s+|relatifs\s+)?(?:de|compris\s+entre|entre|allant\s+de)\s+(-?\d+)\s+"
                  r"(?:à|a|et|jusqu'à)\s+(-?\d+)(?:\s+inclus)?$", low)
         or re.match(r"^(?:the\s+|list\s+(?:of\s+)?(?:the\s+)?)?(?:integers|whole\s+numbers)\s+(?:from|between)\s+(-?\d+)\s+(?:to|and|through)\s+(-?\d+)"
                     r"(?:\s+inclusive)?$", low))
    kind = "int"
    if not m:
        m = re.match(r"^(?:the\s+)?range\s+(?:of|from)\s+(-?\d+)\s+(?:to|through)\s+(-?\d+)$", low)
        kind = "range"
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    if a > b:
        a, b = b, a
    n = b - a + 1
    if n > 100000:
        return False
    res.interpretation(T(r"\text{entiers de } %(a)s \text{ à } %(b)s", a=a, b=b), T("entiers de %(a)s à %(b)s", a=a, b=b))
    values = list(range(a, b + 1))
    shown = values if n <= 60 else values[:20] + ["…"] + values[-5:]
    res.add(T("Entiers"), note(pick(" ; ", ", ").join(str(v) for v in shown)), primary=True)
    res.add(T("Nombre d'entiers"), item(latex=rf"{b} - ({a}) + 1 = {n}" if a < 0 else rf"{b} - {a} + 1 = {n}", text=f"{b} − ({a}) + 1 = {n}" if a < 0 else f"{b} − {a} + 1 = {n}"))
    res.add(T("Somme"), item(latex=rf"\frac{{({a} + {b}) \times {n}}}{{2}} = {(a + b) * n // 2}", text=f"({a} + {b}) × {n}/2 = {(a + b) * n // 2}"))
    if kind == "range":
        res.add(T("Autres lectures"), [note(T("range(%(a)s, %(b)s) en Python : %(l)s (%(b)s exclu).", a=a, b=b,
                                              l=", ".join(str(v) for v in values[:-1][:12]) + (", …" if n > 13 else ""))),
                                       note(T("Étendue (statistique) : %(b)s − %(a)s = %(d)s.", a=a, b=b, d=b - a))])
    return True


# ------------------------------------------------------------------ tables of values

def _table_values(q, res):
    s = q.strip()
    rng = (r"(?:\s*,?\s*(?:pour\s+|for\s+)?(?:(?P<v>[a-z])\s+)?(?:de|allant\s+de|entre|from|between)\s+(?P<a>-?[\d.]+)\s+(?:à|a|et|to|and)\s+(?P<b>-?[\d.]+))?"
           r"(?:\s*,?\s*(?:avec\s+|with\s+)?(?:un\s+|a\s+)?(?:pas|step)\s+(?:de\s+|of\s+|size\s+)?(?P<h>[\d.]+))?$")
    m = (re.match(r"^(?:(?:le|un)\s+)?(?:tableau|table)\s+de\s+valeurs\s+(?:de\s+|du\s+|d'|pour\s+)?(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?"
                  r"(?P<f>.+?)" + rng, s, re.I)
         or re.match(r"^(?:(?:the|a)\s+)?table\s+of\s+values\s+(?:of\s+|for\s+)?(?:the\s+function\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(?P<f>.+?)" + rng, s, re.I))
    if not m:
        return False
    f = parse_math(m.group("f"))
    if not isinstance(f, sp.Expr) or len(f.free_symbols) > 1:
        return False
    x = next(iter(f.free_symbols)) if f.free_symbols else sp.Symbol(m.group("v") or "x")
    a = sp.nsimplify(m.group("a")) if m.group("a") else sp.Integer(-3)
    b = sp.nsimplify(m.group("b")) if m.group("b") else sp.Integer(3)
    h = sp.nsimplify(m.group("h")) if m.group("h") else sp.Integer(1)
    if h <= 0 or b < a:
        raise ParseError(T("Donnez un intervalle et un pas positifs, par ex. « tableau de valeurs de x^2 pour x de 0 à 5 »."))
    n = int(sp.floor((b - a) / h)) + 1
    if n > 41:
        raise ParseError(T("Trop de valeurs (41 au plus) : augmentez le pas, par ex. « … de 0 à 100 avec un pas de 5 »."))
    xs = [a + k * h for k in range(n)]
    rows = []
    for v in xs:
        try:
            y = sp.simplify(f.subs(x, v))
        except Exception:           # noqa: BLE001 - undefined value
            y = sp.nan
        if y.has(sp.zoo, sp.nan, sp.oo, -sp.oo) or y.is_real is False:
            rows.append((v, None))
        else:
            rows.append((v, y))

    def cell(y):
        if y is None:
            return r"\text{" + T("non définie") + "}"
        return tex(y) if y.is_Rational and len(str(y)) <= 12 else (tex(y) + (rf" \approx {_approx(y, 6)}" if not y.is_Rational else ""))

    def cell_t(y):
        if y is None:
            return T("non définie")
        return txt(y) if y.is_Rational else f"{txt(y)} ≈ {_approx(y, 6)}"
    xl, fl = tex(x), tex(f)
    wide = r"\begin{array}{c|" + "c" * n + "}" + rf"{xl} & " + " & ".join(tex(v) for v, _ in rows) + r" \\ \hline " + \
        rf"{fl} & " + " & ".join(cell(y) for _, y in rows) + r"\end{array}"
    tall = r"\begin{array}{c|c}" + rf"{xl} & {fl} \\ \hline " + r" \\ ".join(f"{tex(v)} & {cell(y)}" for v, y in rows) + r"\end{array}"
    res.interpretation(T(r"\text{tableau de valeurs de } %(f)s \text{ pour } %(x)s \text{ de } %(a)s \text{ à } %(b)s", f=fl, x=xl, a=tex(a), b=tex(b))
                       + (T(r"\text{, pas } %(h)s", h=tex(h)) if h != 1 else ""),
                       T("tableau de valeurs de %(f)s pour %(x)s de %(a)s à %(b)s", f=m.group("f").strip(), x=x, a=txt(a), b=txt(b))
                       + (T(", pas %(h)s", h=txt(h)) if h != 1 else ""))
    table = item(latex=wide if n <= 11 else tall, text=pick(" ; ", "; ").join(f"{txt(v)} → {cell_t(y)}" for v, y in rows))
    table["narrow"] = tall
    res.add(T("Tableau de valeurs"), table, primary=True)
    return True


# ------------------------------------------------------------------ Chasles' relation: « vecteur AB + BC »

def _chasles(q, res):
    m = re.match(r"^(?:(?:les\s+|la\s+somme\s+des\s+)?vecteurs?|(?:the\s+)?vectors?|(?:la\s+)?relation\s+de\s+chasles|chasles(?:'s\s+relation)?|"
                 r"(?:simplifier|simplify)\s+(?:les\s+vecteurs|the\s+vectors|(?:le\s+)?vecteur|vector))\s*:?\s*(.+)$", q.strip(), re.I)
    if not m:
        return False
    body = m.group(1).replace("−", "-").replace("→", "")
    body = re.sub(r"\\?(?:vec|overrightarrow)\s*\{?\(?\s*([A-Z]{2})\s*\)?\}?", r"\1", body)
    if not re.fullmatch(r"\s*[+-]?\s*(?:\d+\s*\*?\s*)?[A-Z]{2}(?:\s*[+-]\s*(?:\d+\s*\*?\s*)?[A-Z]{2})+\s*", body):
        return False
    coeff, terms = {}, []
    for sign, k, p, r in re.findall(r"([+-]?)\s*(?:(\d+)\s*\*?\s*)?([A-Z])([A-Z])", body):
        c = (-1 if sign == "-" else 1) * int(k or 1)
        terms.append((c, p, r))
        coeff[r] = coeff.get(r, 0) + c
        coeff[p] = coeff.get(p, 0) - c
    coeff = {k: v for k, v in coeff.items() if v}

    def vt(c, p, r, first):
        mag = abs(c)
        lead = ("-" if c < 0 else "") if first else (" - " if c < 0 else " + ")
        lead_t = ("−" if c < 0 else "") if first else (" − " if c < 0 else " + ")
        return (lead + ("" if mag == 1 else str(mag)) + rf"\overrightarrow{{{p}{r}}}",
                lead_t + ("" if mag == 1 else str(mag)) + f"{p}{r}→")
    lhs = [vt(c, p, r, i == 0) for i, (c, p, r) in enumerate(terms)]
    lhs_tex, lhs_txt = "".join(t for t, _ in lhs), "".join(t for _, t in lhs)
    res.interpretation(lhs_tex, lhs_txt)
    if not coeff:
        rhs_tex, rhs_txt = r"\vec{0}", "0→"
    elif len(coeff) == 2:
        (p1, c1), (p2, c2) = coeff.items()
        start, end, k = (p1, p2, c2) if c1 < 0 else (p2, p1, c1)
        rhs_tex, rhs_txt = vt(k, start, end, True)
    else:
        rhs_tex = rhs_txt = None
    if rhs_tex is None:
        res.add(T("Résultat"), note(T("Pas de simplification par la relation de Chasles : aucune extrémité ne se raccorde à une origine.")), primary=True)
    else:
        res.add(T("Résultat"), item(latex=f"{lhs_tex} = {rhs_tex}", text=f"{lhs_txt} = {rhs_txt}"), primary=True)
    res.add(T("Relation de Chasles"), item(latex=r"\overrightarrow{AB} + \overrightarrow{BC} = \overrightarrow{AC}", text="AB→ + BC→ = AC→",
                                           caption=T("l'extrémité du premier vecteur est l'origine du second ; et BA→ = −AB→")))
    return True


# ------------------------------------------------------------------ Hamilton's quaternions

_QUNITS = {"i": Quaternion(0, 1, 0, 0), "j": Quaternion(0, 0, 1, 0), "k": Quaternion(0, 0, 0, 1)}


def _qparse(text):
    """Value of an expression in 1, i, j, k with + − * / ^ and parentheses (implicit products allowed)."""
    tokens = re.findall(r"\d+(?:\.\d+)?|[ijk]|\*\*|[-+*/^()]|\S", text.replace("−", "-").replace("×", "*").replace("·", "*"))
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def take():
        pos[0] += 1
        return tokens[pos[0] - 1]

    def scalar(v):
        return Quaternion(v, 0, 0, 0)

    def expr():
        v = term()
        while peek() in ("+", "-"):
            op = take()
            w = term()
            v = v + w if op == "+" else v - w
        return v

    def term():
        v = unary()
        while peek() is not None and (peek() in ("*", "/") or peek() in ("(", "i", "j", "k") or re.match(r"\d", peek())):
            if peek() in ("*", "/"):
                op = take()
            else:
                op = "*"
            w = unary()
            v = v * w if op == "*" else v * _qinv(w)
        return v

    def unary():
        if peek() == "-":
            take()
            return scalar(-1) * unary()
        if peek() == "+":
            take()
            return unary()
        return power()

    def power():
        v = atom()
        if peek() in ("^", "**"):
            take()
            sign = -1 if peek() == "-" and take() else 1
            e = take()
            if e is None or not e.isdigit() or int(e) > 50:
                raise ParseError(T("Exposant entier attendu."))
            n = int(e)
            out = scalar(1)
            for _ in range(n):
                out = out * v
            v = _qinv(out) if sign < 0 else out
        return v

    def atom():
        t = take() if peek() is not None else None
        if t is None:
            raise ParseError(T("Expression incomplète."))
        if t == "(":
            v = expr()
            if take() != ")":
                raise ParseError(T("Parenthèse non fermée."))
            return v
        if t in _QUNITS:
            return _QUNITS[t]
        if re.match(r"\d", t):
            return scalar(sp.nsimplify(t))
        raise ParseError(T("Symbole inattendu : %(s)s", s=t))
    v = expr()
    if pos[0] != len(tokens):
        raise ParseError(T("Symbole inattendu : %(s)s", s=tokens[pos[0]]))
    return v


def _qinv(w):
    n2 = w.a ** 2 + w.b ** 2 + w.c ** 2 + w.d ** 2
    if n2 == 0:
        raise ParseError(T("Division par le quaternion nul."))
    return Quaternion(w.a / n2, -w.b / n2, -w.c / n2, -w.d / n2)


def _qshow(v, latex):
    parts = []
    for c, u in ((v.a, ""), (v.b, "i"), (v.c, "j"), (v.d, "k")):
        c = sp.nsimplify(sp.simplify(c))
        if c == 0:
            continue
        mag = -c if c.could_extract_minus_sign() else c
        body = (tex(mag) if latex else txt(mag)) if (mag != 1 or not u) else ""
        if u and body and not mag.is_Atom:
            body = f"({body})"
        parts.append(("-" if c.could_extract_minus_sign() else "+", body + u))
    if not parts:
        return "0"
    out = ("-" if parts[0][0] == "-" else "") + parts[0][1]
    for s, b in parts[1:]:
        out += f" {s} {b}"
    return out


def _quaternions(q, res):
    m = (re.match(r"^(?:(?:the\s+)?hamilton(?:'s)?\s+)?(?:les\s+)?(?:produit\s+de\s+)?quaternions?(?:\s+de\s+hamilton)?\s*:?\s*(.*)$", q.strip(), re.I)
         or re.match(r"^(?:quaternion\s+product|product\s+of\s+quaternions)\s*:?\s*(.*)$", q.strip(), re.I))
    if not m:
        return False
    body = m.group(1).strip()
    rules = [item(latex=r"i^2 = j^2 = k^2 = ijk = -1", text="i² = j² = k² = ijk = −1"),
             item(latex=r"ij = k,\ jk = i,\ ki = j", text="ij = k, jk = i, ki = j"),
             item(latex=r"ji = -k,\ kj = -i,\ ik = -j", text="ji = −k, kj = −i, ik = −j", caption=T("le produit n'est pas commutatif"))]
    if not body:
        res.interpretation(r"\mathbb{H}", T("quaternions de Hamilton"))
        res.add(T("Règles de Hamilton"), rules, primary=True)
        res.add(T("Exemple"), note(T("Essayez « quaternions (1 + 2i)(3 - j + k) » ou « quaternions i*j »")))
        return True
    if not re.fullmatch(r"[ijk\d\s+\-−*×·/^().]+", body) or not re.search(r"[ijk]", body):
        return False
    v = _qparse(body)
    shown = body.replace("**", "^")
    res.interpretation(T(r"\text{quaternions : } %(e)s", e=shown.replace("*", r" \cdot ")), T("quaternions : %(e)s", e=shown))
    res.add(T("Résultat"), item(latex=_qshow(v, True), text=_qshow(v, False)), primary=True)
    n = sp.sqrt(sp.simplify(v.a ** 2 + v.b ** 2 + v.c ** 2 + v.d ** 2))
    res.add(T("Norme"), item(latex=rf"\lVert q \rVert = {tex(n)}" + ("" if n.is_Rational else rf" \approx {_approx(n)}"),
                             text=f"‖q‖ = {txt(n)}"))
    res.add(T("Règles de Hamilton"), rules)
    return True


# ------------------------------------------------------------------ equilibria of x' = f(x)

def _equilibria(q, res):
    low = q.strip().replace("’", "'")
    m = (re.match(r"^(?:(?:la\s+)?stabilit[ée]\s+(?:de\s+l'|des\s+|du\s+)?(?:[ée]quilibres?|points?\s+d'[ée]quilibre|points?\s+fixes?)|"
                  r"(?:les\s+|le\s+)?(?:points?\s+d'[ée]quilibre|[ée]quilibres?|points?\s+fixes?|points?\s+stationnaires?|solutions?\s+stationnaires?)"
                  r"(?:\s+et\s+(?:leur\s+)?stabilit[ée])?)\s+(?:de\s+|du\s+syst[eè]me\s+|d'|pour\s+)(?:l'[ée]quation\s+)?(?:diff[ée]rentielle\s+)?(?P<e>.+)$",
                  low, re.I)
         or re.match(r"^(?:(?:the\s+)?stability\s+of\s+(?:the\s+)?(?:equilibri(?:um|a)(?:\s+points?)?|fixed\s+points?)|"
                     r"(?:the\s+)?(?:equilibri(?:um|a)(?:\s+points?|\s+solutions?)?|fixed\s+points?|stationary\s+points?)(?:\s+and\s+(?:their\s+)?stability)?)"
                     r"\s+(?:of|for)\s+(?:the\s+)?(?:differential\s+)?(?:equation\s+)?(?P<e>.+)$", low, re.I))
    if not m:
        return False
    e = m.group("e").strip()
    me = re.fullmatch(r"([a-z])\s*(?:'|′|d1)\s*=\s*(.+)", e) or re.fullmatch(r"d([a-z])\s*/\s*dt\s*=\s*(.+)", e)
    if not me or "," in me.group(2) or ";" in me.group(2):
        return False
    name = me.group(1)
    f = parse_math(me.group(2))
    x = sp.Symbol(name)
    if not isinstance(f, sp.Expr) or not f.free_symbols <= {x} or not f.free_symbols:
        return False
    eqs = sp.solveset(f, x, sp.S.Reals)
    if not isinstance(eqs, sp.FiniteSet):
        raise ParseError(T("Infinité de points d'équilibre : essayez une équation plus simple, par ex. « stabilité de l'équilibre de x' = x(1 - x) »."))
    pts = sorted(eqs, key=lambda v: float(v))
    if len(pts) > 12:
        return False
    df = sp.diff(f, x)
    xl = tex(x)
    res.interpretation(rf"{xl}' = {tex(f)}", f"{name}' = {txt(f)}")
    if not pts:
        res.add(T("Points d'équilibre"), note(T("Aucun : %(f)s ne s'annule pas sur ℝ.", f=txt(f))), primary=True)
        return True
    lines = []
    for k, p in enumerate(pts):
        s = sp.simplify(df.subs(x, p))
        if s.is_negative:
            verdict, why_tex, why = T("stable"), rf"f'({tex(p)}) = {tex(s)} < 0", f"f'({txt(p)}) = {txt(s)} < 0"
        elif s.is_positive:
            verdict, why_tex, why = T("instable"), rf"f'({tex(p)}) = {tex(s)} > 0", f"f'({txt(p)}) = {txt(s)} > 0"
        else:
            lo = pts[k - 1] if k else p - 2
            hi = pts[k + 1] if k + 1 < len(pts) else p + 2
            sl = float(f.subs(x, (lo + p) / 2))
            sr = float(f.subs(x, (p + hi) / 2))
            verdict = T("stable") if sl > 0 > sr else T("instable") if sl < 0 < sr else T("semi-stable")
            why_tex, why = rf"f'({tex(p)}) = 0", f"f'({txt(p)}) = 0"
        lines.append(item(latex=rf"{xl}^* = {tex(p)} : \text{{{verdict}}}\quad ({why_tex})", text=f"{name}* = {txt(p)}{pick(' : ', ': ')}{verdict} ({why})"))
    res.add(T("Points d'équilibre"), lines, primary=True)
    res.add(T("Méthode"), [note(T("Les équilibres sont les solutions de f(x) = 0 (solutions constantes).")),
                           note(T("Linéarisation : f'(x*) < 0, l'équilibre est stable (attractif) ; f'(x*) > 0, il est instable."))])
    cuts = [-sp.oo] + pts + [sp.oo]
    flow = []
    for lo, hi in zip(cuts, cuts[1:]):
        mid = (lo + hi) / 2 if lo != -sp.oo and hi != sp.oo else (hi - 1 if lo == -sp.oo else lo + 1)
        if lo == -sp.oo and hi == sp.oo:
            mid = 0
        sgn = float(f.subs(x, mid))
        iv = sp.Interval.open(lo, hi)
        flow.append(item(latex=rf"{tex(iv)} : " + (r"f > 0,\ " + xl + r"\ \nearrow" if sgn > 0 else r"f < 0,\ " + xl + r"\ \searrow"),
                         text=f"{txt(iv)}{pick(' : ', ': ')}" + (T("f > 0, %(x)s croît", x=name) if sgn > 0 else T("f < 0, %(x)s décroît", x=name))))
    res.add(T("Sens d'évolution"), flow)
    return True


# ------------------------------------------------------------------ the next perfect number

_MERSENNE_EXPONENTS = [2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107, 127, 521, 607, 1279]


def _perfect_next(q, res):
    low = q.strip().lower().replace("’", "'")
    m = (re.match(r"^(?:le\s+)?(?:prochain\s+)?(?:nombre\s+)?parfait\s+(suivant|apr[eè]s|pr[ée]c[ée]dent|pr[ée]c[ée]dant|avant)\s+(\d+)$", low)
         or re.match(r"^(?:le\s+)?(?:nombre\s+parfait\s+)?(suivant|pr[ée]c[ée]dent)\s+(?:le\s+nombre\s+parfait\s+)?(\d+)\s+parfait$", low)
         or re.match(r"^(?:le\s+)?prochain\s+nombre\s+parfait\s+(apr[eè]s)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:(?:next|previous)\s+)?perfect\s+number\s+(after|before|following|preceding)\s+(\d+)$", low))
    if not m:
        return False
    after = not re.match(r"pr[ée]c|avant|before|preceding", m.group(1))
    n = int(m.group(2))
    perfect = [(p, 2 ** (p - 1) * (2 ** p - 1)) for p in _MERSENNE_EXPONENTS]
    cands = [t for t in perfect if (t[1] > n if after else t[1] < n)]
    if not cands:
        if after:
            return False
        res.interpretation(T(r"\text{nombre parfait précédant } %(n)s", n=n), T("nombre parfait précédant %(n)s", n=n))
        res.add(T("Résultat"), note(T("Aucun : 6 est le plus petit nombre parfait.")), primary=True)
        return True
    p, v = cands[0] if after else cands[-1]
    label = T("nombre parfait suivant") if after else T("nombre parfait précédant")
    res.interpretation(rf"\text{{{label}}}\ {n}", f"{label} {n}")
    res.add(T("Résultat"), item(latex=rf"{v} = 2^{{{p - 1}}} \cdot (2^{{{p}}} - 1)", text=f"{v} = 2^{p - 1}·(2^{p} − 1)"), primary=True)
    if v < 10 ** 9:
        divs = sp.divisors(v)[:-1]
        res.add(T("Diviseurs stricts"), item(latex=" + ".join(str(d) for d in divs) + f" = {v}", text=" + ".join(str(d) for d in divs) + f" = {v}"))
    res.add(T("Nombres parfaits"), note(pick(" ; ", ", ").join(str(t[1]) for t in perfect[:7]) + " …"))
    res.add(T("Définition"), note(T("Un nombre parfait est égal à la somme de ses diviseurs stricts. Les nombres parfaits pairs sont les 2^(p−1)·(2^p − 1) "
                                    "où 2^p − 1 est premier (Euclide–Euler).")))
    return True


# ------------------------------------------------------------------ the Fibonacci sequence

def _fibonacci(q, res):
    if not re.match(r"^(?:la\s+|les\s+|the\s+)?(?:suite\s+de\s+fibonacci|nombres\s+de\s+fibonacci|fibonacci\s+(?:sequence|numbers)|"
                    r"(?:premiers\s+)?termes\s+de\s+la\s+suite\s+de\s+fibonacci)$", q.strip(), re.I):
        return False
    res.interpretation(T(r"\text{suite de Fibonacci}"), T("suite de Fibonacci"))
    res.add(T("Premiers termes"), item(latex=", ".join(str(sp.fibonacci(n)) for n in range(21)) + r", \ldots",
                                       text=", ".join(str(sp.fibonacci(n)) for n in range(21)) + ", …", caption="F₀, F₁, …, F₂₀"), primary=True)
    res.add(T("Définition"), item(latex=r"F_0 = 0,\ F_1 = 1,\ F_{n+2} = F_{n+1} + F_n", text="F₀ = 0, F₁ = 1, F(n+2) = F(n+1) + F(n)"))
    res.add(T("Formule de Binet"), item(latex=r"F_n = \frac{\varphi^n - (1 - \varphi)^n}{\sqrt{5}},\quad \varphi = \frac{1 + \sqrt{5}}{2}",
                                        text="F(n) = (φ^n − (1 − φ)^n)/√5, φ = (1 + √5)/2"))
    res.add(T("Rapport de deux termes consécutifs"), item(latex=r"\frac{F_{n+1}}{F_n} \to \varphi \approx 1.6180339887",
                                                          text="F(n+1)/F(n) → φ ≈ 1.6180339887", caption=T("le nombre d'or")))
    res.add(T("Exemple"), note(T("Un terme précis : « fibonacci(50) » ou « 30e nombre de Fibonacci ».")))
    return True


# ------------------------------------------------------------------ permutations of a word or a list

def _permutations(q, res):
    m = (re.match(r"^(?:les\s+|toutes\s+les\s+)?permutations\s+(?:des\s+lettres\s+)?(?:de\s+|du\s+mot\s+|des\s+(?:éléments|elements)\s+|d')(.+)$", q.strip(), re.I)
         or re.match(r"^(?:(?:all\s+)?(?:the\s+)?)?permutations\s+of\s+(?:the\s+(?:letters\s+(?:of\s+|in\s+)?|word\s+|elements\s+|list\s+))?(.+)$", q.strip(), re.I))
    if not m:
        return False
    body = m.group(1).strip()
    if re.search(r"[,;]", body) or re.fullmatch(r"\{.*\}|\(.*\)|\[.*\]", body):
        elems = [e.strip() for e in re.split(r"\s*[,;]\s*", body.strip("{}()[] ")) if e.strip()]
        sep = ", "
    elif re.fullmatch(r"[A-Z]{2,10}|[a-z]{2,4}", body):
        elems = list(body)
        sep = ""
    else:
        return False
    if len(elems) < 2 or len(elems) > 10 or any(len(e) > 12 for e in elems):
        return False
    perms = list(islice(multiset_permutations(elems) if len(set(elems)) < len(elems) else permutations(elems), 721))
    total = math.factorial(len(elems))
    for c in set(elems):
        total //= math.factorial(elems.count(c))
    shown = body if not sep else "{" + ", ".join(elems) + "}"
    res.interpretation(T(r"\text{permutations de } %(s)s", s=r"\mathrm{" + shown.replace("{", r"\{").replace("}", r"\}") + "}"),
                       T("permutations de %(s)s", s=shown))
    limit = 120
    listed = [f"({', '.join(p)})" if sep else "".join(p) for p in perms[:limit]]
    res.add(T("Permutations"), note(pick(" ; ", ", ").join(listed) + (" …" if total > limit else "")), primary=True)
    reps = [elems.count(c) for c in dict.fromkeys(elems) if elems.count(c) > 1]
    den = r"\,".join(f"{r}!" for r in reps)
    res.add(T("Nombre"), item(latex=rf"{len(elems)}! = {total}" if not reps else rf"\frac{{{len(elems)}!}}{{{den}}} = {total}",
                              text=f"{len(elems)}! = {total}" if not reps else f"{len(elems)}!/({' × '.join(f'{r}!' for r in reps)}) = {total}",
                              caption=T("éléments répétés : on divise par les permutations des éléments identiques") if reps else None))
    if total > limit:
        res.add(T("Remarque"), note(T("Seules les %(k)s premières permutations sont affichées.", k=limit)))
    return True


# ------------------------------------------------------------------ short definitions

def _definitions(q, res):
    low = q.strip().lower().replace("’", "'").rstrip(" ?")
    low = re.sub(r"^(?:qu'est-ce\s+qu(?:e|')\s*(?:une?\s+)?|c'est\s+quoi\s+(?:une?\s+)?|d[ée]finition\s+(?:de\s+(?:la\s+|l')?|d'une?\s+)|what\s+is\s+(?:an?\s+|the\s+)?|"
                 r"definition\s+of\s+(?:an?\s+|the\s+)?)", "", low)
    low = re.sub(r"^(?:la\s+|l'|une?\s+|the\s+|an?\s+)", "", low)
    if re.fullmatch(r"[ée]quation\s+de\s+la\s+chaleur|heat\s+equation|[ée]quation\s+de\s+diffusion|diffusion\s+equation", low):
        res.interpretation(T(r"\text{équation de la chaleur}"), T("équation de la chaleur"))
        res.add(T("Équation"), item(latex=r"\frac{\partial u}{\partial t} = \alpha\,\frac{\partial^2 u}{\partial x^2}", text="∂u/∂t = α ∂²u/∂x²",
                                    caption=T("u(x, t) : température, α > 0 : diffusivité thermique")), primary=True)
        res.add(T("Solutions"), [
            item(latex=r"u(x, t) = e^{-\alpha k^2 t}\,\sin(kx)", text="u(x, t) = e^(−α k² t) sin(kx)",
                 caption=T("solution à variables séparées : chaque mode s'amortit exponentiellement")),
            item(latex=r"u(x, t) = \frac{1}{\sqrt{4\pi\alpha t}}\,e^{-x^2/(4\alpha t)}", text="u(x, t) = e^(−x²/(4αt))/√(4παt)",
                 caption=T("solution fondamentale (noyau de la chaleur), sur toute la droite"))])
        res.add(T("En dimension n"), item(latex=r"\frac{\partial u}{\partial t} = \alpha\,\Delta u", text="∂u/∂t = α Δu"))
        res.add(T("Exemple"), note(T("Une équation différentielle ordinaire se résout directement, par ex. « y' = -2y » ou « y'' + y = 0 ».")))
        return True
    if re.fullmatch(r"[ée]quation\s+des\s+ondes|[ée]quation\s+d'onde|wave\s+equation", low):
        res.interpretation(T(r"\text{équation des ondes}"), T("équation des ondes"))
        res.add(T("Équation"), item(latex=r"\frac{\partial^2 u}{\partial t^2} = c^2\,\frac{\partial^2 u}{\partial x^2}", text="∂²u/∂t² = c² ∂²u/∂x²",
                                    caption=T("c : vitesse de propagation")), primary=True)
        res.add(T("Solution de d'Alembert"), item(latex=r"u(x, t) = f(x - ct) + g(x + ct)", text="u(x, t) = f(x − ct) + g(x + ct)",
                                                  caption=T("deux ondes qui se déplacent en sens contraires")))
        res.add(T("Ondes stationnaires"), item(latex=r"u(x, t) = \sin(kx)\cos(ckt)", text="u(x, t) = sin(kx) cos(ckt)"))
        return True
    if re.fullmatch(r"matrices?\s+orthogonales?|orthogonal\s+matri(?:x|ces)", low):
        res.interpretation(T(r"\text{matrice orthogonale}"), T("matrice orthogonale"))
        res.add(T("Définition"), item(latex=r"Q^{\mathsf{T}} Q = Q\,Q^{\mathsf{T}} = I \iff Q^{-1} = Q^{\mathsf{T}}", text="QᵀQ = QQᵀ = I, Q⁻¹ = Qᵀ",
                                      caption=T("matrice carrée réelle")), primary=True)
        res.add(T("Propriétés"), [note(T("Ses colonnes (et ses lignes) forment une base orthonormée.")),
                                  note(T("det Q = 1 (rotation) ou −1 (réflexion).")),
                                  note(T("Elle conserve les longueurs et les angles : ‖Qx‖ = ‖x‖."))])
        res.add(T("Exemple"), item(latex=r"\begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}",
                                   text="[[cos θ, −sin θ], [sin θ, cos θ]]", caption=T("rotation d'angle θ")))
        res.add(T("Vérifier une matrice"), note(T("Essayez « [[0,-1],[1,0]] est-elle orthogonale ».")))
        return True
    return False


def handle_notation27(q, res):
    return (_compare(q, res) or _ratio(q, res) or _interval(q, res) or _integers(q, res) or _table_values(q, res) or _chasles(q, res)
            or _quaternions(q, res) or _equilibria(q, res) or _perfect_next(q, res) or _fibonacci(q, res) or _permutations(q, res)
            or _definitions(q, res))
