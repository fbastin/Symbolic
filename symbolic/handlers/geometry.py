"""Geometry: areas and volumes of shapes, triangles, polygons, analytic geometry, lines, planes and spheres."""

from __future__ import annotations

import functools
import math
import re

import sympy as sp
from sympy import Eq, Matrix, Symbol

from .. import plotting
from ..i18n import T
from ..parsing import ParseError, make_relation, parse_math, split_relation, split_top
from .common import colon, eq_item, is_simple_number, item, note, num_str, paren_tex, parse_display, tex, txt, _vector


# ================================================================== geometry formulas

_NUM_RE = r"\d+(?:[.,]\d+)?(?:/\d+)?"
_LENGTH_UNITS = {"mm": "mm", "cm": "cm", "dm": "dm", "m": "m", "km": "km", "in": "in", "inch": "in", "inches": "in",
                 "pouces": "in", "pouce": "in", "ft": "ft", "feet": "ft", "foot": "ft", "pieds": "ft", "pied": "ft",
                 "metres": "m", "mètres": "m", "meters": "m", "metre": "m", "mètre": "m", "meter": "m",
                 "centimetres": "cm", "centimètres": "cm", "centimeters": "cm"}
_UNIT_RE = r"(?:\s*(?P<unit>mm|cm|dm|km|m|in|inch(?:es)?|pouces?|ft|feet|foot|pieds?|m[eè]tres?|meters?|centim[eè]tres?|centimeters?)\b)?"

_PARAMS = {
    "r": r"rayon|radius|r",
    "d": r"diam[eè]tre|diameter|d",
    "a": r"c[oô]t[eé]|side(?:\s+length)?|ar[eê]te|edge|a",
    "h": r"hauteur|height|h",
    "L": r"longueur|length|long|L",
    "l": r"largeur|width|large|wide|l|w",
    "b": r"petite\s+base|small(?:er)?\s+base|base|b",
    "B": r"grande\s+base|large(?:r)?\s+base|B",
}

# shape: (pattern, quantity -> (latex formula, sympy expression in the parameters))
_r, _a, _h, _L, _l, _b, _B = sp.symbols("r a h L l b B", positive=True)
_p, _q, _n = sp.symbols("p q n", positive=True)
_SHAPES = {
    "circle": (r"cercle|disque|circle|disk|disc", ["r"], {
        "area": (sp.pi * _r ** 2), "perimeter": (2 * sp.pi * _r)}),
    "square": (r"carr[eé]|square", ["a"], {
        "area": _a ** 2, "perimeter": 4 * _a, "diagonal": sp.sqrt(2) * _a}),
    "rectangle": (r"rectangle", ["L", "l"], {
        "area": _L * _l, "perimeter": 2 * (_L + _l), "diagonal": sp.sqrt(_L ** 2 + _l ** 2)}),
    "triangle": (r"triangle", ["b", "h"], {"area": _b * _h / 2}),
    "equilateral": (r"triangle\s+[eé]quilat[eé]ral|equilateral\s+triangle", ["a"], {
        "area": sp.sqrt(3) / 4 * _a ** 2, "perimeter": 3 * _a, "height": sp.sqrt(3) / 2 * _a}),
    "hexagon": (r"hexagone(?:\s+r[eé]gulier)?|(?:regular\s+)?hexagon", ["a"], {
        "area": 3 * sp.sqrt(3) / 2 * _a ** 2, "perimeter": 6 * _a}),
    "sphere": (r"sph[eè]re|boule|sphere|ball", ["r"], {
        "volume": sp.Rational(4, 3) * sp.pi * _r ** 3, "area": 4 * sp.pi * _r ** 2}),
    "cube": (r"cube", ["a"], {"volume": _a ** 3, "area": 6 * _a ** 2, "diagonal": sp.sqrt(3) * _a}),
    "cylinder": (r"cylindre|cylinder", ["r", "h"], {
        "volume": sp.pi * _r ** 2 * _h, "area": 2 * sp.pi * _r * (_r + _h), "lateral": 2 * sp.pi * _r * _h}),
    "cone": (r"c[oô]ne|cone", ["r", "h"], {
        "volume": sp.pi * _r ** 2 * _h / 3, "area": sp.pi * _r * (_r + sp.sqrt(_r ** 2 + _h ** 2)),
        "lateral": sp.pi * _r * sp.sqrt(_r ** 2 + _h ** 2)}),
    "box": (r"pav[eé](?:\s+droit)?|parall[eé]l[eé]pip[eè]de(?:\s+rectangle)?|bo[iî]te|(?:rectangular\s+)?box|cuboid|"
            r"rectangular\s+prism", ["L", "l", "h"], {
        "volume": _L * _l * _h, "area": 2 * (_L * _l + _l * _h + _L * _h),
        "diagonal": sp.sqrt(_L ** 2 + _l ** 2 + _h ** 2)}),
    "pyramid": (r"pyramide(?:\s+[aà]\s+base\s+carr[eé]e)?|(?:square\s+)?pyramid", ["a", "h"], {
        "volume": _a ** 2 * _h / 3}),
    "trapezoid": (r"trap[eè]ze|trapezoid|trapezium", ["B", "b", "h"], {"area": (_B + _b) * _h / 2}),
    "parallelogram": (r"parall[eé]logramme|parallelogram", ["b", "h"], {"area": _b * _h}),
    "rhombus": (r"losange|rhombus|rhomb", ["p", "q"], {
        "area": _p * _q / 2, "perimeter": 2 * sp.sqrt(_p ** 2 + _q ** 2), "side": sp.sqrt(_p ** 2 + _q ** 2) / 2}),
    "polygon": (r"polygone\s+r[eé]gulier|regular\s+polygon|polygone|polygon|(?:pentagone|heptagone|octogone|enn[eé]agone|d[eé]cagone|"
                r"dod[eé]cagone)(?:\s+r[eé]gulier)?|(?:regular\s+)?(?:pentagon|heptagon|octagon|nonagon|decagon|dodecagon)", ["n", "a"], {
        "area": _n * _a ** 2 / (4 * sp.tan(sp.pi / _n)), "perimeter": _n * _a, "apothem": _a / (2 * sp.tan(sp.pi / _n)),
        "circumradius": _a / (2 * sp.sin(sp.pi / _n))}),
    "hemisphere": (r"demi[- ]sph[eè]re|h[eé]misph[eè]re|hemisphere|demi[- ]boule", ["r"], {
        "volume": sp.Rational(2, 3) * sp.pi * _r ** 3, "area": 3 * sp.pi * _r ** 2, "lateral": 2 * sp.pi * _r ** 2}),
}
_POLYGON_NAMES = {"pentagon": 5, "heptagon": 7, "octogon": 8, "octagon": 8, "enneagon": 9, "enn": 9, "nonagon": 9, "decagon": 10,
                  "dodecagon": 12}
_SHAPE_ORDER = ["pyramid", "equilateral", "hexagon", "rectangle", "square", "circle", "triangle", "hemisphere", "sphere", "cube",
                "cylinder", "cone", "box", "trapezoid", "parallelogram", "rhombus", "polygon"]
_QUANTITY_WORDS = [
    ("area", r"aire(?:\s+totale)?|surface\s+totale|surface|superficie|(?:total\s+)?surface\s+area|total\s+area|area"),
    ("lateral", r"aire\s+lat[eé]rale|surface\s+lat[eé]rale|lateral\s+(?:surface\s+)?area"),
    ("perimeter", r"p[eé]rim[eè]tre|circonf[eé]rence|perimeter|circumference"),
    ("volume", r"volume"),
    ("diagonal", r"diagonale|diagonal"),
    ("height", r"hauteur|height"),
]
_QUANTITY_LABELS = {"area": (lambda: T("Aire"), "A"), "lateral": (lambda: T("Aire latérale"), "A_\\ell"),
                    "perimeter": (lambda: T("Périmètre"), "P"), "volume": (lambda: T("Volume"), "V"),
                    "diagonal": (lambda: T("Diagonale"), "D"), "height": (lambda: T("Hauteur"), "H"),
                    "side": (lambda: T("Côté"), "a"), "apothem": (lambda: T("Apothème"), "r_i"),
                    "circumradius": (lambda: T("Rayon du cercle circonscrit"), "R")}
_SYMBOL_OF = {"r": _r, "a": _a, "h": _h, "L": _L, "l": _l, "b": _b, "B": _B, "p": _p, "q": _q, "n": _n}


def _nicer_radical(v):
    """Shortest of v, radsimp(v) and √(v²): 45/(4 √(5 − 2√5)) -> 9 √(25 + 10√5)/4."""
    v = sp.simplify(v)
    cands = [v, sp.radsimp(v)]
    try:
        sq = sp.expand(sp.radsimp(sp.expand(v ** 2)))
        if v.is_positive:
            cands.append(sp.sqrt(sq))
    except Exception:            # noqa: BLE001 - keep what we have
        pass
    return min(cands, key=sp.count_ops)


def _geometry_params(text, names):
    """Values of the named parameters found in 'de rayon 3 cm et de hauteur 5'… -> ({name: value}, unit)."""
    vals, unit = {}, None
    if "p" in names:          # losange « de diagonales 6 et 8 »
        mb = re.search(rf"diagonal(?:es|s)\s*(?:de\s+|of\s+|mesurant\s+)?(?P<v1>{_NUM_RE}){_UNIT_RE.replace('unit', 'u1')}\s*(?:et|and|,)\s*"
                       rf"(?P<v2>{_NUM_RE}){_UNIT_RE}", text)
        if mb:
            vals["p"], vals["q"] = (parse_math(mb.group(g).replace(",", ".")) for g in ("v1", "v2"))
            u_ = mb.group("unit") or mb.group("u1")
            unit = u_ and _LENGTH_UNITS.get(u_.lower())
        return vals, unit
    if "n" in names:          # polygone régulier « à 6 côtés de longueur 2 », « pentagone régulier de côté 3 »
        mn = re.search(r"(\d+)\s*(?:c[oô]t[eé]s|sides|-gon)", text)
        named = next((k for k_, k in _POLYGON_NAMES.items() if k_ in text.replace("ô", "o")), None)
        if mn or named:
            vals["n"] = sp.Integer(mn.group(1)) if mn else sp.Integer(named)
            if mn:
                text = text[:mn.start()] + text[mn.end():]
        ma = re.search(rf"(?:longueur|length|c[oô]t[eé]|side(?:\s+length)?|ar[eê]te|edge)\s*(?:de\s+|of\s+|=\s*|:\s*)?(?P<v>{_NUM_RE}){_UNIT_RE}", text)
        if ma:
            vals["a"] = parse_math(ma.group("v").replace(",", "."))
            unit = ma.group("unit") and _LENGTH_UNITS.get(ma.group("unit").lower())
        return vals, unit
    if "B" in names:          # trapèze « de bases 3 et 5 »
        mb = re.search(rf"(?:bases|bases\s+of|parallel\s+sides)\s*(?:de\s+|of\s+)?(?P<v1>{_NUM_RE}){_UNIT_RE}\s*(?:et|and|,)\s*"
                       rf"(?P<v2>{_NUM_RE})", text)
        if mb:
            v1, v2 = (parse_math(mb.group(g).replace(",", ".")) for g in ("v1", "v2"))
            vals["B"], vals["b"] = max(v1, v2), min(v1, v2)
            unit = mb.group("unit") and _LENGTH_UNITS.get(mb.group("unit").lower())
            text = text[:mb.start()] + text[mb.end():]
            names = [n for n in names if n not in ("B", "b")]
    for name in names:
        pat = _PARAMS[name]
        m = (re.search(rf"(?<![A-Za-zÀ-ÿ])(?:{pat})\s*(?:de|of|=|:|égale?\s+à|equal\s+to)?\s*(?P<v>{_NUM_RE}){_UNIT_RE}", text)
             or re.search(rf"(?P<v>{_NUM_RE}){_UNIT_RE}\s+(?:de\s+|d['’]\s*)?(?:{pat})(?![A-Za-zÀ-ÿ])", text))
        if m:
            vals[name] = parse_math(m.group("v").replace(",", "."))
            unit = unit or (m.group("unit") and _LENGTH_UNITS.get(m.group("unit").lower(), m.group("unit")))
    if "d" not in names and "r" in names and "r" not in vals:
        md = _geometry_params(text, ["d"])
        if "d" in md[0]:
            vals["r"] = md[0]["d"] / 2
            unit = unit or md[1]
    if "L" in names and "L" not in vals:
        m = re.search(rf"(?P<v1>{_NUM_RE})\s*{_UNIT_RE.replace('unit', 'u1')}\s*(?:par|sur|by|x|×|\*)\s*(?P<v2>{_NUM_RE}){_UNIT_RE}"
                      rf"(?:\s*(?:par|sur|by|x|×|\*)\s*(?P<v3>{_NUM_RE}))?", text)
        if m:
            vals["L"], vals["l"] = (parse_math(m.group(g).replace(",", ".")) for g in ("v1", "v2"))
            if m.group("v3") and "h" in names:
                vals["h"] = parse_math(m.group("v3").replace(",", "."))
            unit = unit or (m.group("unit") and _LENGTH_UNITS.get(m.group("unit").lower()))
    if names == ["a"] and "a" not in vals:
        m = re.search(rf"(?:de|of|with)\s+(?P<v>{_NUM_RE}){_UNIT_RE}\s*$", text)
        if m:
            vals["a"] = parse_math(m.group("v").replace(",", "."))
            unit = unit or (m.group("unit") and _LENGTH_UNITS.get(m.group("unit").lower()))
    if names == ["r"] and "r" not in vals:
        m = re.search(rf"(?:de|of|with)\s+(?P<v>{_NUM_RE}){_UNIT_RE}\s*$", text)
        if m:
            vals["r"] = parse_math(m.group("v").replace(",", "."))
            unit = unit or (m.group("unit") and _LENGTH_UNITS.get(m.group("unit").lower()))
    return vals, unit


def handle_geometry(q, res):
    low = q.lower().strip().rstrip("?")
    qty = None
    for key, pat in _QUANTITY_WORDS:
        m = re.match(rf"^(?:(?:quel(?:le)?\s+est\s+|what\s+is\s+|calcul(?:er|ate)?\s+)?(?:l['’]\s*|la\s+|le\s+|the\s+)?)"
                     rf"(?:{pat})\s+(?:d['’]\s*|de\s+|du\s+|of\s+)(?:(?:une|un|la|le|an|a|the)\s+|l['’]\s*)?(.+)$", low)
        if m:
            qty, rest = key, m.group(1)
            if key == "area" and re.match(r"^(?:aire|surface)\s+lat", low):
                continue
            break
    if not qty:
        return False
    mdim = re.match(rf"^(?P<d>{_NUM_RE}\s*(?:[a-z]{{1,2}}\s+)?(?:by|x|×|sur|par)\s*{_NUM_RE}(?:\s*[a-z]{{1,2}})?"
                    rf"(?:\s+(?:by|x|×|sur|par)\s*{_NUM_RE}(?:\s*[a-z]{{1,2}})?)?)\s+(?P<s>[a-zà-ÿ].*)$", rest)
    if mdim:                             # "area of a 5 by 2 rectangle" -> "rectangle 5 by 2"
        rest = f"{mdim.group('s')} {mdim.group('d')}"
    shape = next((s_ for s_ in _SHAPE_ORDER if re.match(rf"^(?:{_SHAPES[s_][0]})(?![A-Za-zÀ-ÿ])", rest)), None)
    if not shape:
        return False
    _, names, formulas = _SHAPES[shape]
    if qty not in formulas:
        if qty == "perimeter" and shape in ("triangle",):
            return False
        raise ParseError(T("Cette grandeur n'est pas disponible pour cette figure."))
    vals, unit = _geometry_params(rest, names)
    md = re.search(rf"diagonale?\s+(?:de\s+|of\s+|=\s*)?(?P<v>{_NUM_RE})", rest)
    if md and shape in ("square", "cube") and not vals:      # « carré de diagonale 10 »: a = d/√2 (cube: d/√3)
        vals = {"a": parse_math(md.group("v").replace(",", ".")) / sp.sqrt(2 if shape == "square" else 3)}
    elif md and not vals:
        return False
    if not vals and re.search(r"\d", rest):
        return False                     # numbers this handler cannot place: no bare formula that ignores them
    label, sym = _QUANTITY_LABELS[qty]
    formula = formulas[qty]
    res.interpretation(rf"\text{{{label()}}}\;(\text{{{rest}}})", f"{label()}{colon()}{rest}")
    res.add(T("Formule"), item(latex=f"{sym} = {tex(formula)}", text=f"{sym.replace(chr(92) + 'ell', 'ℓ')} = {txt(formula)}"),
            primary=not vals)
    if not vals:
        return True
    missing = [n for n in names if n not in vals]
    if missing:
        raise ParseError(T("Il manque une dimension : %(p)s.", p=", ".join(missing)))
    subs = {_SYMBOL_OF[k]: v for k, v in vals.items()}
    power = {"area": 2, "lateral": 2, "volume": 3}.get(qty, 1)
    unit_tex = (rf"\;\text{{{unit}}}" + (f"^{power}" if power > 1 else "")) if unit else ""
    unit_txt = (f" {unit}" + {1: "", 2: "²", 3: "³"}[power]) if unit else ""
    value = sp.nsimplify(formula.subs(subs))
    if shape == "polygon":
        value = _nicer_radical(formula.subs(subs))               # 45/(4 √(5 − 2√5)) -> 9 √(25 + 10√5)/4
    exact = tex(value)
    approx = "" if value.is_Integer else rf" \approx {sp.N(value, 8)}"
    res.add(T("Résultat"), item(latex=f"{sym} = {exact}{approx}{unit_tex}",
                                text=f"{sym.replace(chr(92) + 'ell', 'ℓ')} = {value}{' ≈ ' + str(sp.N(value, 8)) if approx else ''}{unit_txt}"),
            primary=True)
    others = []
    for key, f in formulas.items():
        if key == qty:
            continue
        v = _nicer_radical(f.subs(subs)) if shape == "polygon" else sp.nsimplify(f.subs(subs))
        lab, s2 = _QUANTITY_LABELS[key]
        pw = {"area": 2, "lateral": 2, "volume": 3}.get(key, 1)
        ut = (rf"\;\text{{{unit}}}" + (f"^{pw}" if pw > 1 else "")) if unit else ""
        others.append(item(latex=f"{s2} = {tex(v)}" + ("" if v.is_Integer else rf" \approx {sp.N(v, 6)}") + ut,
                           text=f"{s2.replace(chr(92) + 'ell', 'ℓ')} = {v}" + ("" if v.is_Integer else f" ≈ {sp.N(v, 6)}")
                           + ((f" {unit}" + {1: "", 2: "²", 3: "³"}[pw]) if unit else ""), caption=lab()))
    res.add(T("Autres grandeurs"), others)
    return True


# ================================================================== analytic geometry

_PT = r"(?:[A-Z]\s*)?[(\[][^()\[\]]+[)\]]"


def _geo_point(text):
    """'(1, 2)', 'A(1,2)', '[1,2,3]' -> tuple of exact numbers (2 or 3 coordinates), else None."""
    t = re.sub(r"^[A-Z]\s*(?=[(\[])", "", text.strip())
    if len(t) < 3 or t[0] + t[-1] not in ("()", "[]"):
        return None
    parts = split_top(t[1:-1], (",", ";"))
    if len(parts) not in (2, 3):
        return None
    try:
        vals = [parse_math(p) for p in parts]
    except ParseError:
        return None
    if not all(getattr(v, "is_number", False) and v.is_real for v in vals):
        return None
    return tuple(sp.nsimplify(v, rational=True) if v.is_Float else v for v in vals)


def _points(text, k=None):
    """'(0,0), (4,0) et (0,3)' -> list of points (None when the text is not only points)."""
    t = re.sub(r"\s+(?:et|and)\s+", ", ", text.strip())
    t = re.sub(r"^(?:de\s+sommets|with\s+vertices|of\s+vertices|aux\s+sommets|sommets|vertices|points|les\s+points|"
               r"the\s+points|[A-Z]{2,4}\s+(?:avec|with)|[A-Z]{2,4})\s*:?\s*", "", t, flags=re.I)
    parts = split_top(t, (",", ";"))
    pts, buf = [], []
    # split_top keeps (1, 2) together because commas inside parentheses are not at top level
    for p in parts:
        pt = _geo_point(p)
        if pt is None:
            return None
        pts.append(pt)
    if k is not None and len(pts) != k:
        return None
    if len({len(p) for p in pts}) != 1:
        return None
    return pts


def _pt_texts(p):
    return "(" + ", ".join(tex(c) for c in p) + ")", "(" + ", ".join(txt(c) for c in p) + ")"


def _points_plot(pts, segments=(), lines=(), circles=()):
    import numpy as np
    curves = []
    for seg in segments:
        xs = np.array([float(seg[0][0]), float(seg[1][0])])
        ys = np.array([float(seg[0][1]), float(seg[1][1])])
        curves.append({"label": "", "t": np.array([0.0, 1.0]), "x": xs, "y": ys})
    for (cx, cy, r) in circles:
        ts = np.linspace(0, 2 * np.pi, 400)
        curves.append({"label": "", "t": ts, "x": float(cx) + float(r) * np.cos(ts), "y": float(cy) + float(r) * np.sin(ts)})
    allx = [float(p[0]) for p in pts] + [float(c[0]) + s * float(c[2]) for c in circles for s in (-1, 1)]
    ally = [float(p[1]) for p in pts] + [float(c[1]) + s * float(c[2]) for c in circles for s in (-1, 1)]
    span = max(max(allx) - min(allx), max(ally) - min(ally), 1.0)
    cx, cy = (max(allx) + min(allx)) / 2, (max(ally) + min(ally)) / 2
    half = 0.65 * span
    for (p0, d) in lines:
        ts = np.linspace(-4 * span, 4 * span, 50)
        curves.append({"label": "", "t": ts, "x": float(p0[0]) + ts * float(d[0]), "y": float(p0[1]) + ts * float(d[1])})
    for p in pts:
        ts = np.array([0.0])
        curves.append({"label": "", "t": ts, "x": np.array([float(p[0])]), "y": np.array([float(p[1])]), "color": 1})
    out = plotting.curves_from_arrays("t", [c for c in curves if len(c["x"]) > 1] or curves[:1])
    if not out:
        return None
    out["xrange"], out["yrange"] = [cx - half, cx + half], [cy - half, cy + half]
    out["points"] = [{"x": float(p[0]), "y": float(p[1]), "label": _pt_texts(p)[1]} for p in pts]
    return out


def handle_analytic_geometry(q, res):
    # distance between two points, or from a point to a line
    m = re.match(r"^(?:la\s+|the\s+)?distance\s+(?:entre|between|from|de|du\s+point)\s+(?P<a>.+?)\s+(?:et|and|to|à|a|au)\s+"
                 r"(?:la\s+droite\s+|the\s+line\s+)?(?P<b>.+)$", q, re.I)
    if m:
        A = _geo_point(m.group("a"))
        if A is None:
            return False
        B = _geo_point(m.group("b"))
        if B is not None and len(A) == len(B):
            d = sp.sqrt(sum((u - v) ** 2 for u, v in zip(A, B)))
            ta, tb = _pt_texts(A), _pt_texts(B)
            res.interpretation(rf"d\left({ta[0]},\ {tb[0]}\right)", f"d({ta[1]}, {tb[1]})")
            res.add(T("Distance"), eq_item(Symbol("d"), sp.simplify(d)), primary=True)
            terms = " + ".join(rf"\left({tex(v)} - {paren_tex(u)}\right)^2" for u, v in zip(A, B))
            res.add(T("Formule"), item(latex=rf"d = \sqrt{{{terms}}}", text="d = √(Σ (b_i - a_i)²)"))
            res.add(T("Milieu"), item(latex=_pt_texts(tuple((u + v) / 2 for u, v in zip(A, B)))[0],
                                      text=_pt_texts(tuple((u + v) / 2 for u, v in zip(A, B)))[1]))
            if len(A) == 2:
                res.pod(T("Tracé"), lambda: _points_plot([A, B], segments=[(A, B)]))
            return True
        rel = split_relation(re.sub(r"^(?:la\s+droite\s+|the\s+line\s+)", "", m.group("b"), flags=re.I))
        if rel and rel[1] in ("=", "==") and len(A) == 2:
            X, Y = Symbol("x"), Symbol("y")
            L = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
            try:
                P = sp.Poly(L, X, Y)
            except sp.PolynomialError:
                return False
            if P.total_degree() != 1:
                return False
            a_, b_, c_ = P.coeff_monomial(X), P.coeff_monomial(Y), P.coeff_monomial(1)
            d = sp.simplify(sp.Abs(a_ * A[0] + b_ * A[1] + c_) / sp.sqrt(a_**2 + b_**2))
            res.interpretation(rf"d\left({_pt_texts(A)[0]},\ {tex(sp.Eq(L, 0))}\right)", f"d({_pt_texts(A)[1]}, {txt(L)} = 0)")
            res.add(T("Distance"), eq_item(Symbol("d"), d), primary=True)
            res.add(T("Formule"), item(latex=r"d = \frac{|a x_0 + b y_0 + c|}{\sqrt{a^2 + b^2}}", text="d = |a x0 + b y0 + c| / √(a² + b²)"))
            return True
        return False
    # midpoint
    m = re.match(r"^(?:le\s+|the\s+)?(?:milieu|midpoint|middle)\s+(?:du\s+segment\s+|de\s+|of\s+|between\s+|entre\s+)?\[?"
                 r"(?P<a>.+?)\s*(?:,|;|\bet\b|\band\b)\s*(?P<b>[A-Z]?\s*[(\[][^()\[\]]+[)\]])\]?$", q, re.I)
    if m:
        A, B = _geo_point(m.group("a")), _geo_point(m.group("b"))
        if A is None or B is None or len(A) != len(B):
            return False
        M = tuple((u + v) / 2 for u, v in zip(A, B))
        res.interpretation(rf"\text{{{T('milieu')}}}\left({_pt_texts(A)[0]},\ {_pt_texts(B)[0]}\right)",
                           f"{T('milieu')}({_pt_texts(A)[1]}, {_pt_texts(B)[1]})")
        res.add(T("Milieu"), item(latex="M = " + _pt_texts(M)[0], text="M = " + _pt_texts(M)[1]), primary=True)
        res.add(T("Formule"), item(latex=r"M = \left(\frac{x_A + x_B}{2},\ \frac{y_A + y_B}{2}\right)", text="M = ((xA + xB)/2, (yA + yB)/2)"))
        if len(A) == 2:
            res.pod(T("Tracé"), lambda: _points_plot([A, B, M], segments=[(A, B)]))
        return True
    # line through two points / with a slope
    m = re.match(r"^(?:l['’]\s*|the\s+|une\s+|an\s+)?(?:[eé]quation\s+(?:de\s+la\s+|d['’]\s*une\s+|cart[eé]sienne\s+de\s+la\s+|"
                 r"r[eé]duite\s+de\s+la\s+)?|equation\s+of\s+(?:the\s+|a\s+)?)?(?:droite|line)\s+(?:passant\s+par|qui\s+passe\s+par|"
                 r"through|passing\s+through|joining|par|reliant|containing)\s+(?P<a>.+?)\s+(?:et|and)\s+(?P<b>.+)$", q, re.I)
    if m:
        A, B = _geo_point(m.group("a")), _geo_point(m.group("b"))
        if A is None or B is None or len(A) != len(B) or A == B:
            return False
        return _line_pods(A, B, res)
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:[eé]quation\s+(?:de\s+la\s+)?|equation\s+of\s+(?:the\s+)?)?(?:droite|line)\s+(?:de\s+pente|"
                 r"(?:with|of)\s+slope|de\s+coefficient\s+directeur)\s+(?P<m>.+?)\s+(?:passant\s+par|qui\s+passe\s+par|through|"
                 r"passing\s+through|et\s+passant\s+par|and\s+through)\s+(?P<a>.+)$", q, re.I)
    if m:
        A = _geo_point(m.group("a"))
        k = parse_math(m.group("m"))
        if A is None or len(A) != 2 or not k.is_number:
            return False
        return _line_pods(A, (A[0] + 1, A[1] + k), res)
    # area of a triangle or polygon from its vertices
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:aire|area|surface)\s+(?:du|d['’]\s*un|of\s+(?:the\s+|a\s+)?)\s*(?P<k>triangle|polygone|polygon|"
                 r"quadrilat[eè]re|quadrilateral)\s+(?P<p>.+)$", q, re.I)
    if m:
        pts = _points(m.group("p"))
        if not pts or len(pts) < 3 or (m.group("k").lower() == "triangle" and len(pts) != 3):
            return False
        return _polygon_pods(pts, res)
    # circle through three points
    m = re.match(r"^(?:le\s+|the\s+)?(?:cercle\s+(?:passant\s+par|circonscrit\s+(?:au\s+triangle\s+)?(?:de\s+sommets\s+)?)|"
                 r"circle\s+(?:through|passing\s+through)|circumcircle\s+(?:of\s+)?(?:the\s+triangle\s+)?)\s*(?P<p>.+)$", q, re.I)
    if m:
        pts = _points(m.group("p"), 3)
        if not pts or len(pts[0]) != 2:
            return False
        return _circle3_pods(pts, res)
    # intersection of two curves or lines
    m = re.match(r"^(?:les?\s+|the\s+)?(?:points?\s+d['’]\s*)?intersections?\s+(?:points?\s+)?(?:de\s+|des\s+(?:courbes|droites)\s+|"
                 r"entre\s+|of\s+(?:the\s+(?:curves|lines)\s+)?|between\s+)?(?P<a>.+?)\s+(?:et|and|avec|with)\s+(?P<b>.+)$", q, re.I)
    if m and (split_relation(m.group("a")) or split_relation(m.group("b"))):
        return _intersection_pods(m.group("a"), m.group("b"), res)
    # hypotenuse / Pythagoras
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:hypot[eé]nuse|hypotenuse)\s+(?:d['’]\s*un\s+triangle\s+rectangle\s+|of\s+a\s+right\s+triangle\s+)?"
                 r"(?:de\s+|of\s+|with\s+|dont\s+les\s+|pour\s+(?:des\s+|les\s+)?|for\s+)?(?:c[oô]t[eé]s|cath[eè]tes|legs|sides)?\s*(?:de\s+|of\s+|mesurent\s+)?"
                 r"(?P<a>[\d.,/]+(?:\s*\w+)?)\s+(?:et|and|,)\s+(?P<b>[\d.,/]+)(?:\s*(?P<u>[a-zA-Zµ]+))?$", q, re.I) or \
        re.match(r"^(?:un\s+|a\s+)?(?:triangle\s+rectangle|right\s+triangle)\s+(?:de\s+|with\s+)?(?:c[oô]t[eé]s|cath[eè]tes|legs|sides)\s+"
                 r"(?P<a>[\d.,/]+)\s+(?:et|and|,)\s+(?P<b>[\d.,/]+)(?:\s*(?P<u>[a-zA-Zµ]+))?$", q, re.I)
    if m:
        a_txt = re.sub(r"\s*[a-zA-Zµ]+$", "", m.group("a"))
        a, b = parse_math(a_txt.replace(",", ".")), parse_math(m.group("b").replace(",", "."))
        unit = m.group("u") or ""
        c = sp.sqrt(a**2 + b**2)
        res.interpretation(rf"c = \sqrt{{{tex(a)}^2 + {tex(b)}^2}}", f"c = √({a}² + {b}²)")
        res.add(T("Hypoténuse"), item(latex=rf"c = {tex(sp.simplify(c))}" + (rf" \approx {sp.N(c, 10)}" if not c.is_Rational else "")
                                      + (rf"\ \text{{{unit}}}" if unit else ""),
                                      text=f"c = {txt(sp.simplify(c))}" + (f" ≈ {sp.N(c, 10)}" if not c.is_Rational else "")
                                      + (f" {unit}" if unit else "")), primary=True)
        res.add(T("Théorème de Pythagore"), item(latex=r"c^2 = a^2 + b^2", text="c² = a² + b²"))
        res.add(T("Autres grandeurs"), [
            item(latex=rf"\text{{{T('aire')}}} = \frac{{a b}}{{2}} = {tex(a * b / 2)}", text=f"{T('aire')} = {txt(a * b / 2)}"),
            item(latex=rf"\alpha = \arctan\frac{{a}}{{b}} \approx {float(sp.atan(a / b)) * 180 / math.pi:.6g}^\circ",
                 text=f"α ≈ {float(sp.atan(a / b)) * 180 / math.pi:.6g}°"),
            item(latex=rf"\beta = \arctan\frac{{b}}{{a}} \approx {float(sp.atan(b / a)) * 180 / math.pi:.6g}^\circ",
                 text=f"β ≈ {float(sp.atan(b / a)) * 180 / math.pi:.6g}°")])
        return True
    return False


def _line_pods(A, B, res):
    ta, tb = _pt_texts(A), _pt_texts(B)
    res.interpretation(rf"\text{{{T('droite passant par')}}}\ {ta[0]}\ \text{{{T('et')}}}\ {tb[0]}",
                       f"{T('droite passant par')} {ta[1]} {T('et')} {tb[1]}")
    d = tuple(v - u for u, v in zip(A, B))
    if len(A) == 3:
        t = Symbol("t")
        res.add(T("Représentation paramétrique"), item(latex=r"\begin{cases}" + r" \\ ".join(
            rf"{n} = {tex(a + t * c)}" for n, a, c in zip("xyz", A, d)) + r"\end{cases}", text=", ".join(
            f"{n} = {txt(a + t * c)}" for n, a, c in zip("xyz", A, d))), primary=True)
        res.add(T("Vecteur directeur"), item(latex=_pt_texts(d)[0], text=_pt_texts(d)[1]))
        return True
    X, Y = Symbol("x"), Symbol("y")
    if d[0] == 0:
        res.add(T("Équation"), item(latex=rf"x = {tex(A[0])}", text=f"x = {txt(A[0])}"), primary=True)
        res.add(T("Remarque"), note(T("Droite verticale : pas de pente.")))
    else:
        k = sp.simplify(d[1] / d[0])
        p = sp.simplify(A[1] - k * A[0])
        res.add(T("Équation réduite"), item(latex=rf"y = {tex(k * X + p)}", text=f"y = {txt(k * X + p)}"), primary=True)
        res.add(T("Pente et ordonnée à l'origine"), [eq_item(Symbol("m"), k), eq_item(Symbol("p"), p)])
    a_, b_ = d[1], -d[0]
    c_ = -(a_ * A[0] + b_ * A[1])
    g = sp.gcd_list([a_, b_, c_]) if all(v.is_Rational for v in (a_, b_, c_)) else 1
    if g and g != 0:
        a_, b_, c_ = a_ / g, b_ / g, c_ / g
    if a_ < 0 or (a_ == 0 and b_ < 0):
        a_, b_, c_ = -a_, -b_, -c_
    res.add(T("Équation cartésienne"), item(sp.Eq(a_ * X + b_ * Y + c_, 0)))
    res.add(T("Vecteur directeur"), item(latex=_pt_texts(d)[0], text=_pt_texts(d)[1]))
    res.pod(T("Tracé"), lambda: _points_plot([A, B], lines=[(A, d)]))
    return True


def _polygon_pods(pts, res):
    n = len(pts)
    shown = ", ".join(_pt_texts(p)[0] for p in pts)
    res.interpretation(shown, ", ".join(_pt_texts(p)[1] for p in pts))
    if len(pts[0]) == 3:
        if n != 3:
            raise ParseError(T("En dimension 3, seule l'aire d'un triangle est prise en charge."))
        u = sp.Matrix([b - a for a, b in zip(pts[0], pts[1])])
        v = sp.Matrix([b - a for a, b in zip(pts[0], pts[2])])
        A = sp.simplify(u.cross(v).norm() / 2)
        res.add(T("Aire"), eq_item(Symbol("A"), A), primary=True)
        res.add(T("Formule"), item(latex=r"A = \frac{1}{2}\left\| \overrightarrow{AB} \wedge \overrightarrow{AC} \right\|",
                                   text="A = ||AB × AC|| / 2"))
        return True
    s = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    A = sp.Abs(s) / 2
    res.add(T("Aire"), eq_item(Symbol("A"), sp.simplify(A)), primary=True)
    res.add(T("Formule"), item(latex=r"A = \frac{1}{2}\left|\sum_{i} (x_i\, y_{i+1} - x_{i+1}\, y_i)\right| = "
                                     rf"\frac{{1}}{{2}}\left|{tex(s)}\right|", text=f"A = |Σ (x_i y_(i+1) - x_(i+1) y_i)| / 2 = |{txt(s)}|/2"))
    sides = [sp.sqrt((pts[(i + 1) % n][0] - pts[i][0]) ** 2 + (pts[(i + 1) % n][1] - pts[i][1]) ** 2) for i in range(n)]
    res.add(T("Périmètre"), eq_item(Symbol("P"), sp.simplify(sum(sides))))
    res.add(T("Longueurs des côtés"), [eq_item(Symbol(f"c{i + 1}"), sp.simplify(c)) for i, c in enumerate(sides)])
    res.pod(T("Tracé"), lambda: _points_plot(pts, segments=[(pts[i], pts[(i + 1) % n]) for i in range(n)]))
    return True


def _circle3_pods(pts, res):
    (x1, y1), (x2, y2), (x3, y3) = pts
    D = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    shown = ", ".join(_pt_texts(p)[0] for p in pts)
    res.interpretation(rf"\text{{{T('cercle passant par')}}}\ " + shown, ", ".join(_pt_texts(p)[1] for p in pts))
    if D == 0:
        res.add(T("Résultat"), note(T("Les trois points sont alignés : aucun cercle ne passe par eux.")), primary=True)
        return True
    ux = sp.simplify(((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / D)
    uy = sp.simplify(((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / D)
    r2 = sp.simplify((x1 - ux) ** 2 + (y1 - uy) ** 2)
    X, Y = Symbol("x"), Symbol("y")
    res.add(T("Équation"), item(latex=rf"\left(x - {paren_tex(ux)}\right)^2 + \left(y - {paren_tex(uy)}\right)^2 = {tex(r2)}",
                                text=f"(x - {txt(ux)})² + (y - {txt(uy)})² = {txt(r2)}"), primary=True)
    res.add(T("Centre et rayon"), [item(latex=rf"\Omega = \left({tex(ux)},\ {tex(uy)}\right)", text=f"Ω = ({txt(ux)}, {txt(uy)})"),
                                   eq_item(Symbol("r"), sp.sqrt(r2))])
    res.add(T("Forme développée"), item(sp.Eq(sp.expand((X - ux) ** 2 + (Y - uy) ** 2 - r2), 0)))
    res.pod(T("Tracé"), lambda: _points_plot(pts + [(ux, uy)], circles=[(ux, uy, sp.sqrt(r2))]))
    return True


def _intersection_pods(a_text, b_text, res):
    X, Y = Symbol("x"), Symbol("y")
    rels = []
    for t in (a_text, b_text):
        t = re.sub(r"^(?:la\s+droite|la\s+courbe|the\s+line|the\s+curve|la\s+parabole|le\s+cercle|the\s+circle)\s+", "",
                   t.strip(), flags=re.I)
        r = split_relation(t)
        if r and r[1] in ("=", "=="):
            rels.append((parse_math(r[0]) - parse_math(r[2]), t))
        else:
            rels.append((Y - parse_math(t), "y = " + t))
    (e1, t1), (e2, t2) = rels
    syms = e1.free_symbols | e2.free_symbols
    if not syms <= {X, Y} or Y not in syms:
        return False
    res.interpretation(tex(parse_display_relation(t1)) + r",\quad " + tex(parse_display_relation(t2)), f"{t1} ; {t2}")
    holder = {}

    def compute():
        sols = sp.solve([e1, e2], [X, Y], dict=True)
        pts = []
        for s in sols:
            if X in s and Y in s and not (s[X].free_symbols or s[Y].free_symbols) and s[X].is_real and s[Y].is_real:
                pts.append((sp.simplify(s[X]), sp.simplify(s[Y])))
        holder["pts"] = pts
        if not pts:
            if all(isinstance(v, dict) and len(v) < 2 for v in sols) and sols:
                return note(T("Les deux équations décrivent la même courbe (ou des courbes confondues sur une partie)."))
            return note(T("Aucun point d'intersection réel."))
        return [item(latex=_pt_texts(p)[0] + (rf" \approx ({float(p[0]):.6g},\ {float(p[1]):.6g})" if not all(
            is_simple_number(c) for c in p) else ""), text=_pt_texts(p)[1]) for p in pts]

    res.pod(T("Points d'intersection"), compute, budget=10, primary=True)

    def plot():
        import numpy as np
        pts = holder.get("pts") or []
        lo = min([float(p[0]) for p in pts] + [-3]) - 2
        hi = max([float(p[0]) for p in pts] + [3]) + 2
        lo2 = min([float(p[1]) for p in pts] + [-3]) - 2
        hi2 = max([float(p[1]) for p in pts] + [3]) + 2
        cx, cy, half = (lo + hi) / 2, (lo2 + hi2) / 2, max(hi - lo, hi2 - lo2) / 2
        out = plotting.grid_plot(X, Y, [(tex(parse_display_relation(t1)), e1), (tex(parse_display_relation(t2)), e2)],
                                 "implicit", (cx - half, cx + half), (cy - half, cy + half))
        if out is not None:
            out["points"] = [{"x": float(p[0]), "y": float(p[1]), "label": _pt_texts(p)[1]} for p in pts]
        return out

    res.pod(T("Tracé"), plot)
    return True


def parse_display_relation(t):
    r = split_relation(t)
    if r:
        return make_relation(parse_display(r[0]), r[1] if r[1] != "==" else "=", parse_display(r[2]))
    return parse_display(t)


# ================================================================== geometry extras

_NUMS3 = rf"({_NUM_RE})\s*(?:cm|mm|m|km)?\s*(?:,|;|et|and)?\s*({_NUM_RE})\s*(?:cm|mm|m|km)?\s*(?:,|;|et|and)\s*({_NUM_RE})"


def handle_triangle_sides(q, res):
    low = q.lower().replace("’", "'")
    m = re.search(r"triangle\s+(?:de\s+|dont\s+les\s+|with\s+|having\s+|of\s+)?(?:c[oô]t[eé]s|sides(?:\s+of\s+length)?|longueurs|"
                  r"side\s+lengths|lengths)\s*(?:de\s+|of\s+|:|=)?\s*" + _NUMS3, low)
    if not m:
        return False
    a, b, c = (sp.Rational(m.group(k).replace(",", ".")) for k in (1, 2, 3))
    s_ = sorted([a, b, c])
    if s_[0] + s_[1] <= s_[2]:
        raise ParseError(T("Ces longueurs ne forment pas un triangle (inégalité triangulaire)."))
    want = "angles" if re.search(r"\bangles?\b", low) else "perimeter" if re.search(r"p[eé]rim[eè]tre|perimeter", low) else \
        "kind" if re.search(r"nature|type|rectangle\s*\?|right\s+triangle|est[- ]il", low) else "area"
    res.interpretation(T(r"\text{triangle de côtés } %(a)s,\ %(b)s,\ %(c)s", a=tex(a), b=tex(b), c=tex(c)),
                       T("triangle de côtés %(a)s, %(b)s, %(c)s", a=a, b=b, c=c))
    p = (a + b + c) / 2
    area = sp.sqrt(sp.nsimplify(p * (p - a) * (p - b) * (p - c)))
    area_item = item(latex=rf"A = \sqrt{{p(p-a)(p-b)(p-c)}} = \sqrt{{{tex(p)} \cdot {tex(p - a)} \cdot {tex(p - b)} \cdot {tex(p - c)}}} = "
                           f"{tex(area)}" + ("" if area.is_Rational else rf" \approx {sp.N(area, 8)}"),
                     text=f"A = {txt(area)}" + ("" if area.is_Rational else f" ≈ {sp.N(area, 8)}"),
                     caption=T("Formule de Héron, p = %(p)s", p=p))

    def angle(opp, u, v):
        cosv = sp.nsimplify((u ** 2 + v ** 2 - opp ** 2) / (2 * u * v))
        rad = sp.acos(cosv)
        deg = sp.nsimplify(rad * 180 / sp.pi)
        return cosv, rad, deg

    angles = []
    for name, (opp, u, v) in (("A", (a, b, c)), ("B", (b, a, c)), ("C", (c, a, b))):
        cosv, rad, deg = angle(opp, u, v)
        exact_deg = deg.is_Rational
        angles.append(item(latex=rf"\widehat{{{name}}} = \arccos\left({tex(cosv)}\right) " +
                             (rf"= {tex(deg)}^\circ" if exact_deg else rf"\approx {sp.N(deg, 6)}^\circ"),
                             text=f"{name} = arccos({cosv}) " + (f"= {deg}°" if exact_deg else f"≈ {sp.N(deg, 6)}°"),
                             caption=T("angle opposé au côté %(s)s", s=opp)))
    kinds = []
    if a == b == c:
        kinds.append(T("équilatéral"))
    elif a == b or b == c or a == c:
        kinds.append(T("isocèle"))
    sq = sorted([a, b, c])
    big = sq[0] ** 2 + sq[1] ** 2 - sq[2] ** 2
    kinds.append(T("rectangle") if big == 0 else T("acutangle (trois angles aigus)") if big > 0 else T("obtusangle (un angle obtus)"))
    kind_note = note(T("Triangle %(k)s.", k=", ".join(kinds) + (T(" (%(a)s² + %(b)s² = %(c)s²)", a=sq[0], b=sq[1], c=sq[2])
                                                                  if big == 0 else "")))
    order = {"area": [(T("Aire"), area_item)], "angles": [(T("Angles"), angles)],
             "perimeter": [(T("Périmètre"), item(latex=f"P = {tex(a)} + {tex(b)} + {tex(c)} = {tex(2 * p)}", text=f"P = {2 * p}"))],
             "kind": [(T("Nature"), kind_note)]}
    first = order.pop(want)
    res.add(first[0][0], first[0][1], primary=True)
    for rows in order.values():
        res.add(rows[0][0], rows[0][1])
    R = a * b * c / (4 * area)
    r = area / p
    res.add(T("Cercles"), [item(latex=rf"R = \frac{{abc}}{{4A}} = {tex(sp.radsimp(R))}" + ("" if R.is_Rational else rf" \approx {sp.N(R, 6)}"),
                                text=f"R = {txt(sp.radsimp(R))}", caption=T("rayon du cercle circonscrit")),
                           item(latex=rf"r = \frac{{A}}{{p}} = {tex(sp.radsimp(r))}" + ("" if r.is_Rational else rf" \approx {sp.N(r, 6)}"),
                                text=f"r = {txt(sp.radsimp(r))}", caption=T("rayon du cercle inscrit"))])
    return True


_POLYGONS = [(r"triangles?", 3), (r"quadrilat[eè]res?|quadrilaterals?", 4), (r"pentagones?|pentagons?", 5),
             (r"hexagones?|hexagons?", 6), (r"heptagones?|heptagons?", 7), (r"octogones?|octagons?", 8),
             (r"enn[eé]agones?|nonagones?|nonagons?|enneagons?", 9), (r"d[eé]cagones?|decagons?", 10),
             (r"hend[eé]cagones?|hendecagons?", 11), (r"dod[eé]cagones?|dodecagons?", 12), (r"icosagones?|icosagons?", 20)]


def _polygon_sides(text):
    m = re.search(r"polygone\s+(?:r[eé]gulier\s+)?(?:[aà]|de)\s+(\d+)\s+c[oô]t[eé]s|polygon\s+with\s+(\d+)\s+sides|(\d+)[- ]gon", text, re.I)
    if m:
        return int(next(g for g in m.groups() if g))
    for pat, n in _POLYGONS:
        if re.search(rf"\b(?:{pat})\b", text, re.I):
            return n
    return None


_RT_NUM = r"(\d+(?:[.,]\d+)?)"


def handle_right_triangle(q, res):
    """Right triangle from two of its sides: missing side, area, perimeter, acute angles.
    « côté d'un triangle rectangle d'hypoténuse 10 et de côté 6 », « aire d'un triangle rectangle de côtés 6 et 8 »,
    « angle d'un triangle rectangle de côté opposé 3 et d'hypoténuse 6 », "angle with opposite 5 and adjacent 5"."""
    low = q.lower().replace("’", "'").strip().rstrip("?").strip()
    right = re.search(r"triangle\s+rectangle|right(?:[- ]angled)?\s+triangle", low)
    trig = re.search(r"oppos[eé]|opposite|adjacent|hypot[eé]nuse|hypotenuse", low)
    if not (right or trig):
        return False
    ask = ("angle" if re.match(r"^(?:l'\s*|the\s+|quel\s+est\s+l'\s*|what\s+is\s+the\s+)?(?:angle|mesure\s+de\s+l'angle)\b", low) else
           "area" if re.match(r"^(?:l'\s*|the\s+)?(?:aire|surface|area)\b", low) else
           "perimeter" if re.match(r"^(?:le\s+|the\s+)?(?:p[eé]rim[eè]tre|perimeter)\b", low) else
           "side" if re.match(r"^(?:le\s+|la\s+|the\s+)?(?:(?:troisi[eè]me\s+|third\s+|other\s+|missing\s+|autre\s+)?(?:c[oô]t[eé]|side|leg|cath[eè]te)"
                              r"(?:\s+manquant)?|longueur\s+du\s+(?:troisi[eè]me\s+)?c[oô]t[eé])\b", low) else None)
    if not ask or (ask != "angle" and not right):
        return False
    num = lambda t: sp.nsimplify(parse_math(t.replace(",", ".")))       # noqa: E731
    hyp = re.search(r"(?:hypot[eé]nuse|hypotenuse)\s*(?:de\s+|of\s+|=\s*|:\s*|mesurant\s+)?" + _RT_NUM, low)
    opp = re.search(r"(?:c[oô]t[eé]\s+)?(?:oppos[eé]|opposite)(?:\s+(?:side|leg|c[oô]t[eé]))?\s*(?:de\s+|of\s+|=\s*|:\s*)?" + _RT_NUM, low)
    adj = re.search(r"(?:c[oô]t[eé]\s+)?adjacent(?:\s+(?:side|leg|c[oô]t[eé]))?\s*(?:de\s+|of\s+|=\s*|:\s*)?" + _RT_NUM, low)
    legs = re.search(r"(?:c[oô]t[eé]s|cath[eè]tes|legs|sides)\s+(?:de\s+l'angle\s+droit\s+)?(?:de\s+|of\s+)?" + _RT_NUM +
                     r"\s*(?:[a-z]{1,2}\s+)?(?:et|and|,)\s+" + _RT_NUM, low)
    leg = re.search(r"(?:(?:de|d'un|and|with|et)\s+(?:l'autre\s+|other\s+|un\s+|a\s+)?(?:c[oô]t[eé]|leg|side|cath[eè]te))\s*(?:de\s+|of\s+|=\s*)?"
                    + _RT_NUM, low)
    unit_m = re.search(_RT_NUM + r"\s*(mm|cm|dm|km|m)\b", low)
    unit = unit_m.group(2) if unit_m else ""
    a = b = c = None             # a opposite the angle α, b adjacent, c hypotenuse
    if hyp:
        c = num(hyp.group(1))
    if opp:
        a = num(opp.group(1))
    if adj:
        b = num(adj.group(1))
    if legs and a is None and b is None and c is None:
        a, b = num(legs.group(1)), num(legs.group(2))
    elif leg and c is not None and a is None and b is None:
        a = num(leg.group(1))
    known = sum(x is not None for x in (a, b, c))
    if known != 2:
        return False
    if c is not None and any(x is not None and x >= c for x in (a, b)):
        raise ParseError(T("L'hypoténuse doit être le plus grand côté."))
    if any(x is not None and x <= 0 for x in (a, b, c)):
        raise ParseError(T("Les longueurs doivent être positives."))
    if c is None:
        c = sp.sqrt(a ** 2 + b ** 2)
        missing = "c"
    elif a is None:
        a = sp.sqrt(c ** 2 - b ** 2)
        missing = "a"
    else:
        b = sp.sqrt(c ** 2 - a ** 2) if b is None else b
        missing = "b"
    a, b, c = (sp.nsimplify(sp.simplify(x)) for x in (a, b, c))
    alpha = sp.asin(a / c) * 180 / sp.pi
    beta = 90 - alpha
    u2 = f" {unit}²" if unit else ""
    u1 = f" {unit}" if unit else ""
    ul1 = rf"\;\text{{{unit}}}" if unit else ""
    ul2 = rf"\;\text{{{unit}}}^2" if unit else ""

    def val(x, d=8):
        x = sp.nsimplify(sp.simplify(x))
        if x.is_Integer:
            return tex(x), txt(x)
        if x.is_Rational:                      # 15/2 = 7.5
            return f"{tex(x)} = {num_str(x, d)[0]}", f"{txt(x)} = {num_str(x, d)[0]}"
        return tex(x) + rf" \approx {num_str(x, d)[0]}", txt(x) + f" ≈ {num_str(x, d)[0]}"

    def deg(x):
        x = sp.simplify(x)
        if x.is_Rational:
            return rf"= {tex(x)}^\circ", f"= {x}°"
        return rf"\approx {num_str(x, 6)[0]}^\circ", f"≈ {num_str(x, 6)[0]}°"

    res.interpretation(rf"\text{{{T('triangle rectangle')}}}\colon\ a = {tex(a)},\ b = {tex(b)},\ c = {tex(c)}",
                       f"{T('triangle rectangle')}{colon()}a = {txt(a)}, b = {txt(b)}, c = {txt(c)}")
    side_l = {"a": T("côté opposé à α"), "b": T("côté adjacent à α"), "c": T("hypoténuse")}
    pyth = {"c": (rf"c = \sqrt{{a^2 + b^2}} = {val(c)[0]}{ul1}", f"c = √(a² + b²) = {val(c)[1]}{u1}"),
            "a": (rf"a = \sqrt{{c^2 - b^2}} = {val(a)[0]}{ul1}", f"a = √(c² − b²) = {val(a)[1]}{u1}"),
            "b": (rf"b = \sqrt{{c^2 - a^2}} = {val(b)[0]}{ul1}", f"b = √(c² − a²) = {val(b)[1]}{u1}")}[missing]
    area = a * b / 2
    rows = {
        "side": (T("Côté manquant"), item(latex=pyth[0], text=pyth[1], caption=side_l[missing])),
        "area": (T("Aire"), item(latex=rf"A = \frac{{a\,b}}{{2}} = {val(area)[0]}{ul2}", text=f"A = a b / 2 = {val(area)[1]}{u2}")),
        "perimeter": (T("Périmètre"), item(latex=rf"P = a + b + c = {val(a + b + c)[0]}{ul1}", text=f"P = a + b + c = {val(a + b + c)[1]}{u1}")),
        "angle": (T("Angle α"), item(latex=rf"\alpha = \arctan\frac{{a}}{{b}} {deg(alpha)[0]}",
                                     text=f"α = arctan(a/b) {deg(alpha)[1]}")),
    }
    if ask == "angle" and not (opp or adj):
        return False            # which angle? the legs alone don't say
    title, it = rows.pop(ask)
    res.add(title, it, primary=True)
    others = [it_ for _, it_ in rows.values()]
    others.append(item(latex=rf"\beta = 90^\circ - \alpha {deg(beta)[0]}", text=f"β = 90° − α {deg(beta)[1]}", caption=T("autre angle aigu")))
    res.add(T("Autres grandeurs"), others)
    if ask == "area" and legs and not opp:
        res.add(T("Remarque"), note(T("Les deux côtés donnés sont pris comme les côtés de l'angle droit.")))
    return True


def handle_polygon_angles(q, res):
    low = q.lower().replace("’", "'")
    kind = ("sum" if re.search(r"somme\s+des\s+angles|sum\s+of\s+(?:the\s+)?(?:interior\s+)?angles", low) else
            "diag" if re.search(r"nombre\s+de\s+diagonales|number\s+of\s+diagonals|how\s+many\s+diagonals", low) else
            "angle" if re.search(r"(?:angle|interior\s+angle|angle\s+int[eé]rieur)\s+(?:d'un|of\s+an?|of\s+a\s+regular|in\s+an?)", low) else None)
    if not kind:
        return False
    # « angle d'un triangle rectangle de côté opposé 3 et d'hypoténuse 6 »: not the angle of a regular polygon
    if kind == "angle" and re.search(r"hypot[eé]nuse|oppos[eé]|opposite|adjacent|isoc[eè]le|isosceles|scal[eè]ne|triangle\s+rectangle|"
                                     r"right(?:[- ]angled)?\s+triangle|c[oô]t[eé]s?\s+(?:de\s+)?\d|sides?\s+(?:of\s+)?\d", low):
        return False
    n = _polygon_sides(low)
    if not n or n < 3 or n > 10**6:
        return False
    s = (n - 2) * 180
    res.interpretation(T(r"\text{polygone à } %(n)s \text{ côtés}", n=n), T("polygone à %(n)s côtés", n=n))
    rows = {"sum": (T("Somme des angles intérieurs"), item(latex=rf"(n-2) \times 180^\circ = {n - 2} \times 180^\circ = {s}^\circ",
                                                            text=f"({n} − 2) × 180° = {s}°")),
            "angle": (T("Angle intérieur (polygone régulier)"),
                      item(latex=rf"\frac{{(n-2) \times 180^\circ}}{{n}} = \frac{{{s}^\circ}}{{{n}}} = {tex(sp.Rational(s, n))}^\circ"
                                 + ("" if sp.Rational(s, n).is_Integer else rf" \approx {sp.N(sp.Rational(s, n), 6)}^\circ"),
                           text=f"{s}°/{n} = {sp.Rational(s, n)}°")),
            "diag": (T("Nombre de diagonales"), item(latex=rf"\frac{{n(n-3)}}{{2}} = {n * (n - 3) // 2}", text=str(n * (n - 3) // 2)))}
    title, it = rows.pop(kind)
    res.add(title, it, primary=True)
    for title, it in rows.values():
        res.add(title, it)
    res.add(T("Angle extérieur (polygone régulier)"), item(latex=rf"\frac{{360^\circ}}{{{n}}} = {tex(sp.Rational(360, n))}^\circ",
                                                           text=f"360°/{n} = {sp.Rational(360, n)}°"))
    return True


def _line_coeffs(text):
    """'2x + 3y = 6' or 'y = 2x + 1' -> (a, b, c) with a x + b y = c, else None."""
    x, y = Symbol("x"), Symbol("y")
    r = split_relation(text)
    if not r or r[1] not in ("=", "=="):
        return None
    e = sp.expand(parse_math(r[0]) - parse_math(r[2]))
    if not e.free_symbols <= {x, y}:
        return None
    try:
        poly = sp.Poly(e, x, y)
    except sp.PolynomialError:
        return None
    if poly.total_degree() != 1:
        return None
    a, b = poly.coeff_monomial(x), poly.coeff_monomial(y)
    return a, b, -poly.coeff_monomial(1)


def _line_text(a, b, c):
    """Readable forms of a x + b y = c: y = m x + p, or x = k."""
    x, y = Symbol("x"), Symbol("y")
    if b == 0:
        return Eq(x, c / a)
    return Eq(y, sp.expand((c - a * x) / b))


def handle_line_tools(q, res):
    low = q.lower().replace("’", "'")
    x, y = Symbol("x"), Symbol("y")
    m = re.match(r"^(?:la\s+|the\s+)?(?:pente|coefficient\s+directeur|slope|gradient)\s+(?:de\s+la\s+droite\s+|of\s+the\s+line\s+|"
                 r"de\s+|of\s+|d'\s*)(?:d['’]\s*[eé]quation\s+|with\s+equation\s+)?(.+)$", q, re.I)
    if m:
        coeffs = _line_coeffs(m.group(1))
        if coeffs:
            a, b, c = coeffs
            res.interpretation(tex(parse_display(split_relation(m.group(1))[0])) + " = " +
                               tex(parse_display(split_relation(m.group(1))[2])), m.group(1))
            if b == 0:
                res.add(T("Pente"), note(T("Droite verticale : pente non définie.")), primary=True)
                return True
            slope = -a / b
            res.add(T("Pente"), item(latex=f"m = {tex(slope)}", text=f"m = {slope}"), primary=True)
            res.add(T("Équation réduite"), item(_line_text(a, b, c)))
            pts = [item(latex=rf"\left(0,\ {tex(c / b)}\right)", text=f"(0, {c / b})", caption=T("ordonnée à l'origine"))]
            if a != 0:
                pts.append(item(latex=rf"\left({tex(c / a)},\ 0\right)", text=f"({c / a}, 0)", caption=T("abscisse à l'origine")))
            res.add(T("Intersections avec les axes"), pts)
            res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(_line_text(a, b, c).rhs), _line_text(a, b, c).rhs)]))
            return True
        pts = re.findall(_PT, m.group(1))
        if len(pts) == 2:
            P, Q = _geo_point(pts[0]), _geo_point(pts[1])
            if P and Q and len(P) == len(Q) == 2:
                if P[0] == Q[0]:
                    raise ParseError(T("Droite verticale : pente non définie."))
                slope = (Q[1] - P[1]) / (Q[0] - P[0])
                res.interpretation(rf"\text{{{T('pente')}}}\;\left({tex(P[0])}, {tex(P[1])}\right),\ \left({tex(Q[0])}, {tex(Q[1])}\right)",
                                   m.group(1))
                res.add(T("Pente"), item(latex=rf"m = \frac{{{tex(Q[1])} - {tex(P[1])}}}{{{tex(Q[0])} - {tex(P[0])}}} = {tex(slope)}",
                                         text=f"m = {slope}"), primary=True)
                res.add(T("Équation de la droite"), item(Eq(y, sp.expand(slope * (x - P[0]) + P[1]))))
                return True
        return False
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:[eé]quation\s+(?:du\s+|d['’]\s*un\s+)?cercle|equation\s+of\s+(?:the\s+|a\s+)?circle|cercle|circle)\s+"
                 r"(?:de\s+centre|centr[eé]\s+(?:en|sur)|with\s+cent(?:er|re)|cent(?:er|re)d\s+at|of\s+cent(?:er|re))\s*"
                 rf"({_PT})\s*(?:,|et|and)?\s*(?:de\s+|of\s+|with\s+)?(?:rayon|radius)\s*(?:=|de|of)?\s*(.+)$", q, re.I)
    if m:
        C = _geo_point(m.group(1))
        r = parse_math(m.group(2))
        if not C or len(C) != 2 or not (r.is_number and r.is_positive):
            raise ParseError(T("Un centre (a, b) et un rayon positif sont attendus."))
        a, b = C
        eq_ = Eq((x - a) ** 2 + (y - b) ** 2, r ** 2)
        res.interpretation(T(r"\text{cercle de centre } (%(a)s, %(b)s) \text{ et de rayon } %(r)s", a=tex(a), b=tex(b), r=tex(r)),
                           T("cercle de centre (%(a)s, %(b)s) et de rayon %(r)s", a=a, b=b, r=r))
        res.add(T("Équation"), item(eq_), primary=True)
        res.add(T("Forme développée"), item(Eq(sp.expand(eq_.lhs - eq_.rhs), 0)))
        res.add(T("Grandeurs"), [item(latex=rf"P = 2\pi r = {tex(2 * sp.pi * r)}", text=f"P = {2 * sp.pi * r}", caption=T("Périmètre")),
                                 item(latex=rf"A = \pi r^2 = {tex(sp.pi * r ** 2)}", text=f"A = {sp.pi * r ** 2}", caption=T("Aire"))])
        t = Symbol("t")
        res.pod(T("Tracé"), lambda: plotting.curve_plot(t, [(tex(eq_), a + r * sp.cos(t), b + r * sp.sin(t))], (0, 2 * float(sp.pi))),
                budget=4)
        return True
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:[eé]quation\s+(?:du\s+)?|equation\s+of\s+(?:the\s+)?)?(?:plan|plane)\s+(?:passant\s+par|"
                 r"(?:passing\s+)?through|containing|contenant)\s+(.+)$", q, re.I)
    if m:
        pts = [_geo_point(p) for p in re.findall(_PT, m.group(1))]
        if len(pts) != 3 or not all(p and len(p) == 3 for p in pts):
            return False
        A, B, C = (Matrix(p) for p in pts)
        n = (B - A).cross(C - A)
        if n == Matrix([0, 0, 0]):
            raise ParseError(T("Les trois points sont alignés : ils ne définissent pas un plan."))
        g = functools.reduce(sp.gcd, list(n)) or 1
        n = n / g
        if next(v for v in n if v != 0) < 0:
            n = -n
        X, Y, Z = sp.symbols("x y z")
        lhs = n[0] * X + n[1] * Y + n[2] * Z
        d = (n.T * A)[0]
        res.interpretation(T(r"\text{plan passant par } ") + r",\ ".join(
            r"\left(" + ", ".join(tex(v) for v in p) + r"\right)" for p in pts), m.group(1))
        res.add(T("Équation cartésienne"), item(Eq(lhs, d)), primary=True)
        res.add(T("Vecteur normal"), item(latex=r"\vec n = \left(" + ", ".join(tex(v) for v in n) + r"\right)",
                                          text="n = (" + ", ".join(str(v) for v in n) + ")",
                                          caption=r"AB × AC"))
        return True
    m = re.match(r"^(?:la\s+|the\s+|une\s+|a\s+)?(?:droite|line)\s+(perpendiculaire|parall[eè]le|perpendicular|parallel)\s+(?:[aà]|to)\s+"
                 rf"(?:la\s+droite\s+|the\s+line\s+)?(.+?)\s+(?:passant\s+par|(?:passing\s+)?through|par)\s+({_PT})$", q, re.I)
    if m:
        coeffs = _line_coeffs(m.group(2))
        P = _geo_point(m.group(3))
        if not coeffs or not P or len(P) != 2:
            return False
        a, b, _ = coeffs
        perp = m.group(1).lower().startswith("perp")
        na, nb = (b, -a) if perp else (a, b)
        c = na * P[0] + nb * P[1]
        line = _line_text(na, nb, c)
        res.interpretation(rf"\text{{{T('droite perpendiculaire à') if perp else T('droite parallèle à')}}}\ {tex(parse_display(split_relation(m.group(2))[0]))} = "
                           rf"{tex(parse_display(split_relation(m.group(2))[2]))}\ \text{{{T('passant par')}}}\ "
                           rf"\left({tex(P[0])}, {tex(P[1])}\right)", q)
        res.add(T("Équation"), item(line), primary=True)
        if nb != 0:
            res.add(T("Pente"), item(latex=f"m = {tex(-na / nb)}", text=f"m = {-na / nb}"))
        orig = _line_text(*coeffs)
        if orig.lhs == y and line.lhs == y:
            res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(orig.rhs), orig.rhs), (tex(line.rhs), line.rhs)],
                                                            points=[(float(P[0]), float(P[1]), "")]), budget=4)
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:m[eé]diatrice|perpendicular\s+bisector)\s+(?:de\s+|du\s+segment\s+|of\s+(?:the\s+segment\s+)?)?"
                 rf"\[?\s*({_PT})\s*(?:,|et|and|;)?\s*({_PT})\s*\]?$", q, re.I)
    if m:
        P, Q = _geo_point(m.group(1)), _geo_point(m.group(2))
        if not P or not Q or len(P) != 2 or len(Q) != 2 or P == Q:
            return False
        a, b = Q[0] - P[0], Q[1] - P[1]
        M = ((P[0] + Q[0]) / 2, (P[1] + Q[1]) / 2)
        c = a * M[0] + b * M[1]
        line = _line_text(a, b, c)
        res.interpretation(T(r"\text{médiatrice de } ") + rf"\left({tex(P[0])}, {tex(P[1])}\right),\ \left({tex(Q[0])}, {tex(Q[1])}\right)", q)
        res.add(T("Équation"), item(line), primary=True)
        res.add(T("Milieu"), item(latex=rf"I = \left({tex(M[0])}, {tex(M[1])}\right)", text=f"I = ({M[0]}, {M[1]})"))
        res.add(T("Équation cartésienne"), item(Eq(sp.expand(a * x + b * y), c)))
        return True
    return False


# ------------------------------------------------------------------ geometry

def _angle_value(text):
    """'pi/3', '60°', '60 degrés', '60 degrees' -> angle in radians."""
    t = text.strip().replace("π", "pi")
    md = re.match(r"^(.+?)\s*(?:°|degr[eé]s?|degrees?|deg)$", t, re.I)
    if md:
        return parse_math(md.group(1)) * sp.pi / 180
    return parse_math(re.sub(r"\s*(?:rad(?:ians?)?)$", "", t))


def handle_geometry_extras(q, res):
    low = q.lower().replace("’", "'")
    m = (re.match(r"^(?:le\s+)?th[eé]or[eè]me\s+de\s+pythagore\s*(?:avec|pour)?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?pythagorean\s+theorem\s*(?:with|for)?\s*(.+)$", low))
    if m:
        vals = dict((k, sp.nsimplify(parse_math(v.replace(",", "."))))
                    for k, v in re.findall(r"\b([abc])\s*=\s*(\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s*\*?\s*sqrt\(\d+\))?|sqrt\(\d+\))",
                                           m.group(1)))
        res.interpretation(", ".join(f"{k} = {tex(v)}" for k, v in vals.items()), ", ".join(f"{k} = {v}" for k, v in vals.items()))
        res.add(T("Théorème de Pythagore"), item(latex=r"c^2 = a^2 + b^2", text="c² = a² + b²", caption=T("c : hypoténuse")))
        if {"a", "b"} <= set(vals) and "c" not in vals:
            r = sp.sqrt(vals["a"] ** 2 + vals["b"] ** 2)
            res.add(T("Hypoténuse"), item(latex=rf"c = \sqrt{{{tex(vals['a'])}^2 + {tex(vals['b'])}^2}} = {tex(r)}"
                                          + ("" if r.is_Integer else rf" \approx {num_str(r, 8)[0]}"), text=f"c = {txt(r)}"), primary=True)
        elif "c" in vals and len(vals) == 2:
            known = next(k for k in vals if k != "c")
            other = "b" if known == "a" else "a"
            if vals["c"] <= vals[known]:
                raise ParseError(T("L'hypoténuse doit être le plus grand côté."))
            r = sp.sqrt(vals["c"] ** 2 - vals[known] ** 2)
            res.add(T("Côté manquant"), item(latex=rf"{other} = \sqrt{{{tex(vals['c'])}^2 - {tex(vals[known])}^2}} = {tex(r)}"
                                             + ("" if r.is_Integer else rf" \approx {num_str(r, 8)[0]}"), text=f"{other} = {txt(r)}"), primary=True)
        else:
            raise ParseError(T("Donnez deux longueurs, par ex. « théorème de Pythagore a = 3, b = 4 »."))
        return True
    # arc length and sector area
    m = (re.match(r"^(?:la\s+)?(longueur|aire|surface)\s+d'un\s+(?:arc|secteur)(?:\s+(?:de\s+cercle|circulaire|angulaire))?\s+de\s+rayon\s+(.+?)\s+et\s+"
                  r"d'angle\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?(arc\s+length|area)\s+(?:of\s+(?:an?\s+)?(?:arc|(?:circular\s+)?sector)\s+)?(?:of|with)\s+radius\s+(.+?)\s+and\s+"
                     r"(?:central\s+)?angle\s+(.+)$", low))
    if m:
        is_len = m.group(1).startswith(("long", "arc"))
        if not is_len and not re.search(r"secteur|sector", low):
            return False
        r, th = parse_math(m.group(2).replace(",", ".")), _angle_value(m.group(3))
        res.interpretation(rf"r = {tex(r)},\ \theta = {tex(th)}\ \text{{rad}}", f"r = {r}, θ = {txt(th)} rad")
        if is_len:
            v = sp.simplify(r * th)
            res.add(T("Longueur de l'arc"), item(latex=rf"L = r\theta = {tex(v)}" + ("" if v.is_Rational else rf" \approx {num_str(v, 8)[0]}"),
                                                 text=f"L = {txt(v)} ≈ {num_str(v, 8)[0]}"), primary=True)
        else:
            v = sp.simplify(r ** 2 * th / 2)
            res.add(T("Aire du secteur"), item(latex=rf"A = \frac{{r^2\theta}}{{2}} = {tex(v)}" + ("" if v.is_Rational else rf" \approx {num_str(v, 8)[0]}"),
                                               text=f"A = {txt(v)} ≈ {num_str(v, 8)[0]}"), primary=True)
        res.add(T("Angle"), item(latex=rf"\theta = {tex(th)}\ \text{{rad}} = {tex(sp.nsimplify(th * 180 / sp.pi))}^\circ",
                                 text=f"{txt(th)} rad = {sp.nsimplify(th * 180 / sp.pi)}°"))
        return True
    # ellipse
    m = (re.match(r"^(?:l'\s*|la\s+)?(aire|surface|p[eé]rim[eè]tre)\s+d'une\s+ellipse\s+de\s+(?:demi-?\s*axes|demi-grand\s+axe)\s+(.+?)\s+(?:et|,)\s+"
                  r"(?:de\s+demi-petit\s+axe\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(area|perimeter|circumference)\s+of\s+an\s+ellipse\s+with\s+semi-?\s*axes\s+(.+?)\s+(?:and|,)\s+(.+)$", low))
    if m:
        a, b = sorted([parse_math(m.group(2).replace(",", ".")), parse_math(m.group(3).replace(",", "."))], key=lambda v: -float(v))
        area = sp.pi * a * b
        h = (a - b) ** 2 / (a + b) ** 2
        per = sp.pi * (a + b) * (1 + 3 * h / (10 + sp.sqrt(4 - 3 * h)))
        e = sp.sqrt(1 - b ** 2 / a ** 2)
        res.interpretation(rf"a = {tex(a)},\ b = {tex(b)}", f"a = {a}, b = {b}")
        want_area = m.group(1).startswith(("aire", "surf", "area"))
        pa = item(latex=rf"A = \pi a b = {tex(area)} \approx {num_str(area, 8)[0]}", text=f"A = {txt(area)} ≈ {num_str(area, 8)[0]}")
        pp = item(latex=rf"P \approx {num_str(per, 8)[0]}", text=f"P ≈ {num_str(per, 8)[0]}", caption=T("formule de Ramanujan"))
        res.add(T("Aire") if want_area else T("Périmètre"), pa if want_area else pp, primary=True)
        res.add(T("Périmètre") if want_area else T("Aire"), pp if want_area else pa)
        res.add(T("Excentricité"), item(latex=rf"e = \sqrt{{1 - \frac{{b^2}}{{a^2}}}} = {tex(e)}" + ("" if e.is_Rational else rf" \approx {num_str(e, 8)[0]}"),
                                        text=f"e = {txt(e)}"))
        return True
    # line through a point with a given slope
    m = (re.match(r"^(?:l'\s*)?(?:[eé]quation\s+de\s+)?(?:la\s+)?droite\s+(?:passant\s+par|par)\s+(" + _PT + r")\s+(?:de|et\s+de|avec\s+une|ayant\s+pour)\s+"
                  r"(?:pente|coefficient\s+directeur)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:equation\s+of\s+the\s+)?line\s+(?:through|passing\s+through)\s+(" + _PT + r")\s+with\s+slope\s+(.+)$", q, re.I))
    if m:
        P = _geo_point(m.group(1))
        k = parse_math(m.group(2))
        if not P or len(P) != 2:
            return False
        x, y = Symbol("x"), Symbol("y")
        line = sp.expand(k * (x - P[0]) + P[1])
        res.interpretation(T(r"\text{droite passant par } %(p)s \text{ de pente } %(k)s", p=_pt_texts(P)[0], k=tex(k)),
                           T("droite passant par %(p)s de pente %(k)s", p=_pt_texts(P)[1], k=k))
        res.add(T("Équation réduite"), item(latex=f"y = {tex(line)}", text=f"y = {txt(line)}"), primary=True)
        lhs_ps = y - P[1]
        rhs_ps = sp.Mul(k, x - P[0], evaluate=False) if k not in (0, 1, -1) and P[0] != 0 else k * (x - P[0])
        res.add(T("Forme point-pente"), item(latex=f"{tex(lhs_ps)} = {tex(rhs_ps)}", text=f"{txt(lhs_ps)} = {txt(rhs_ps)}"))
        res.pod(T("Tracé"), lambda: _points_plot([P], lines=[(P, (1, k))]))
        return True
    # angle between two lines
    m = (re.match(r"^(?:l'\s*)?angle\s+(?:entre|form[eé]\s+par)\s+(?:les\s+droites\s+)?(.+?)\s+et\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?angle\s+between\s+(?:the\s+lines\s+)?(.+?)\s+and\s+(.+)$", q, re.I))
    if m and "=" in m.group(1) and "=" in m.group(2):
        l1, l2 = _line_coeffs(m.group(1)), _line_coeffs(m.group(2))
        if not (l1 and l2):
            return False
        n1, n2 = sp.Matrix([l1[0], l1[1]]), sp.Matrix([l2[0], l2[1]])
        cosv = sp.simplify(abs(n1.dot(n2)) / (n1.norm() * n2.norm()))
        th = sp.simplify(sp.acos(cosv))
        res.interpretation(rf"{tex(_line_text(*l1))},\quad {tex(_line_text(*l2))}", f"{m.group(1)} ; {m.group(2)}")
        deg = sp.N(th * 180 / sp.pi, 10)
        res.add(T("Angle"), item(latex=rf"\theta = {tex(th)} \approx {num_str(deg, 8)[0]}^\circ", text=f"θ ≈ {num_str(deg, 8)[0]}°"),
                primary=True)
        res.add(T("Méthode"), item(latex=rf"\cos\theta = \frac{{|\vec n_1 \cdot \vec n_2|}}{{\|\vec n_1\|\,\|\vec n_2\|}} = {tex(cosv)}",
                                   text=f"cos θ = {txt(cosv)}", caption=T("avec les vecteurs normaux")))
        return True
    # parallelogram spanned by two vectors
    m = (re.match(r"^(?:l'\s*)?aire\s+du\s+parall[eé]logramme\s+(?:engendr[eé]|construit|form[eé]|d[eé]fini)\s+(?:par|sur)\s+(.+?)\s+et\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?area\s+of\s+the\s+parallelogram\s+(?:spanned|formed|defined)\s+by\s+(.+?)\s+and\s+(.+)$", q, re.I))
    if m:
        u, v = _vector(m.group(1).strip()), _vector(m.group(2).strip())
        if u is None or v is None or u.rows != v.rows or u.rows not in (2, 3):
            return False
        if u.rows == 2:
            d = sp.Matrix.hstack(u, v).det()
            area, how = abs(d), rf"|\det(\vec u, \vec v)| = |{tex(d)}|"
        else:
            cr = u.cross(v)
            area, how = sp.sqrt(cr.dot(cr)), rf"\|\vec u \wedge \vec v\| = \|{tex(cr.T)}\|"
        res.interpretation(rf"\vec u = {tex(u.T)},\ \vec v = {tex(v.T)}", f"u = {list(u)}, v = {list(v)}")
        res.add(T("Aire"), item(latex=f"{how} = {tex(area)}", text=txt(area)), primary=True)
        res.add(T("Aire du triangle correspondant"), item(sp.simplify(area / 2)))
        return True
    # tetrahedron from four points
    m = (re.match(r"^(?:le\s+)?volume\s+du\s+t[eé]tra[eè]dre\s+(?:de\s+sommets\s+|ABCD\s+(?:avec\s+)?)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?volume\s+of\s+the\s+tetrahedron\s+(?:with\s+vertices\s+)?(.+)$", q, re.I))
    if m:
        pts = _points(m.group(1))
        if not pts or len(pts) != 4 or len(pts[0]) != 3:
            raise ParseError(T("Quatre points de l'espace sont attendus."))
        A = sp.Matrix(pts[0])
        M = sp.Matrix.hstack(*[sp.Matrix(p) - A for p in pts[1:]])
        d = M.det()
        res.interpretation(", ".join(_pt_texts(p)[0] for p in pts), ", ".join(_pt_texts(p)[1] for p in pts))
        res.add(T("Volume"), item(latex=rf"V = \frac{{|\det(\vec{{AB}}, \vec{{AC}}, \vec{{AD}})|}}{{6}} = \frac{{{tex(abs(d))}}}{{6}} = {tex(abs(d) / 6)}",
                                  text=f"V = {abs(d) / 6}"), primary=True)
        if d == 0:
            res.add(T("Remarque"), note(T("Les quatre points sont coplanaires.")))
        return True
    # centre and radius of a circle given by its equation
    m = (re.match(r"^(?:le\s+)?centre\s+et\s+(?:le\s+)?rayon\s+(?:du\s+cercle\s+|de\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?cent(?:er|re)\s+and\s+radius\s+of\s+(?:the\s+circle\s+)?(.+)$", q, re.I))
    if m:
        rel = split_relation(m.group(1))
        if not rel:
            return False
        x, y = Symbol("x"), Symbol("y")
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
        try:
            P = sp.Poly(e, x, y)
        except sp.PolynomialError:
            return False
        A, C = P.coeff_monomial(x ** 2), P.coeff_monomial(y ** 2)
        if A == 0 or A != C or P.coeff_monomial(x * y) != 0 or P.total_degree() != 2:
            raise ParseError(T("Ce n'est pas l'équation d'un cercle."))
        D, E, F = P.coeff_monomial(x) / A, P.coeff_monomial(y) / A, P.coeff_monomial(1) / A
        cx, cy = -D / 2, -E / 2
        r2 = cx ** 2 + cy ** 2 - F
        res.interpretation(f"{tex(parse_math(rel[0]))} = {tex(parse_math(rel[2]))}", m.group(1))
        if r2 <= 0:
            res.add(T("Résultat"), note(T("Aucun cercle : l'ensemble est vide ou réduit à un point.")), primary=True)
            return True
        r = sp.sqrt(r2)
        res.add(T("Centre et rayon"), [item(latex=rf"\Omega = \left({tex(cx)},\ {tex(cy)}\right)", text=f"Ω = ({cx}, {cy})", caption=T("centre")),
                                       item(latex=rf"r = {tex(r)}" + ("" if r.is_Rational else rf" \approx {num_str(r, 8)[0]}"), text=f"r = {txt(r)}",
                                            caption=T("rayon"))], primary=True)
        sq = [sp.Pow(v - c, 2, evaluate=False) if c != 0 else v ** 2 for v, c in ((x, cx), (y, cy))]
        res.add(T("Équation centre-rayon"), item(latex=f"{tex(sq[0])} + {tex(sq[1])} = {tex(r2)}",
                                           text=f"{txt(sq[0])} + {txt(sq[1])} = {txt(r2)}", caption=T("en complétant les carrés")))
        res.pod(T("Tracé"), lambda: _points_plot([(cx, cy)], circles=[(cx, cy, sp.N(r))]))
        return True
    return False


# ================================================================== planes and spheres

def _plane(text):
    """a x + b y + c z = d as (normal vector, d), or None."""
    r = split_relation(text)
    if not r or r[1] != "=":
        return None
    e = sp.expand(parse_math(r[0]) - parse_math(r[2]))
    X = [Symbol(v) for v in "xyz"]
    if not e.free_symbols or not e.free_symbols <= set(X) or not e.is_polynomial(*X) or sp.Poly(e, *X).total_degree() != 1:
        return None
    return sp.Matrix([e.coeff(v) for v in X]), -e.subs({v: 0 for v in X})


def _planes_intersection(low, res):
    m = (re.match(r"^(?:l'\s*)?intersection\s+(?:des|entre\s+les|de\s+la\s+droite\s+et\s+du)\s+plans?\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?intersection\s+(?:of|between)\s+(?:the\s+)?planes\s+(.+)$", low))
    if not m:
        return False
    parts = split_top(m.group(1), (",", ";", " et ", " and "))
    planes = [_plane(p) for p in parts]
    if len(planes) < 2 or any(p is None for p in planes):
        return False
    X = [Symbol(v) for v in "xyz"]
    eqs = [sum(nv[i] * X[i] for i in range(3)) - d for nv, d in planes]
    shown = [tex(make_relation(parse_display(split_relation(p)[0]), "=", parse_display(split_relation(p)[2]))) for p in parts]
    res.interpretation(r"\ \cap\ ".join(rf"\{{{s_}\}}" for s_ in shown), " ∩ ".join(parts))
    sol = sp.linsolve(eqs, X)
    if sol == sp.EmptySet:
        res.add(T("Intersection"), note(T("Les plans n'ont aucun point commun (des plans parallèles distincts, ou trois plans sans point commun).")),
                primary=True)
        return True
    (pt,) = tuple(sol)
    free = sorted(set().union(*[c.free_symbols for c in pt]), key=str)
    if not free:
        res.add(T("Intersection"), item(latex=rf"\left({', '.join(tex(c) for c in pt)}\right)", text=f"({', '.join(txt(c) for c in pt)})",
                                        caption=T("un point")), primary=True)
        return True
    if len(free) == 2:
        res.add(T("Intersection"), note(T("Les plans sont confondus.")), primary=True)
        return True
    t = Symbol("t")
    p = [sp.expand(c.subs(free[0], t)) for c in pt]
    origin = [c.subs(t, 0) for c in p]
    direc = [sp.diff(c, t) for c in p]
    g = sp.gcd_list([c for c in direc if c != 0]) if all(c.is_Rational for c in direc) else 1
    if g and g != 1:
        direc = [c / g for c in direc]
        p = [o + c * t for o, c in zip(origin, direc)]
    res.add(T("Intersection"), [item(latex=rf"\begin{{cases}} x = {tex(p[0])} \\ y = {tex(p[1])} \\ z = {tex(p[2])} \end{{cases}}\quad t \in \mathbb{{R}}",
                                     text=f"x = {txt(p[0])}, y = {txt(p[1])}, z = {txt(p[2])}, t ∈ ℝ", caption=T("une droite"))], primary=True)
    n1, n2 = planes[0][0], planes[1][0]
    res.add(T("Vecteur directeur"), item(latex=rf"\vec u = \vec n_1 \times \vec n_2 \parallel ({', '.join(tex(c) for c in direc)})",
                                         text=f"u = n1 × n2 ∥ ({', '.join(txt(c) for c in direc)})"))
    res.add(T("Point de la droite"), item(latex=rf"({', '.join(tex(c) for c in origin)})", text=f"({', '.join(txt(c) for c in origin)})"))
    return True


def _sphere_questions(low, res):
    num = r"(-?\d+(?:\.\d+)?(?:/\d+)?)"
    pt = rf"\(\s*{num}\s*,\s*{num}\s*,\s*{num}\s*\)"
    m = (re.match(rf"^(?:l'\s*)?(?:[eé]quation\s+(?:cart[eé]sienne\s+)?(?:de\s+la\s+|d'une\s+)?)?sph[eè]re\s+de\s+centre\s+{pt}\s*,?\s*(?:et\s+)?(?:de\s+)?rayon\s*(?:=\s*)?{num}$", low)
         or re.match(rf"^(?:the\s+)?(?:equation\s+of\s+(?:the\s+|a\s+)?)?sphere\s+(?:with\s+|of\s+)?(?:cent(?:er|re)\s+(?:at\s+)?){pt}\s*,?\s*(?:and\s+)?(?:with\s+)?radius\s*(?:=\s*)?{num}$", low))
    if m:
        a, b, c, r = (sp.Rational(m.group(i)) for i in range(1, 5))
        if r <= 0:
            raise ParseError(T("Le rayon doit être positif."))
        x, y, z = sp.symbols("x y z")
        lhs = (x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2
        lhs_l, lhs_t = (" + ".join(f(sp.Pow(v - c_, 2, evaluate=False)) for v, c_ in ((x, a), (y, b), (z, c))) for f in (tex, txt))
        res.interpretation(T(r"\text{sphère de centre } (%(a)s, %(b)s, %(c)s) \text{ et de rayon } %(r)s", a=tex(a), b=tex(b), c=tex(c), r=tex(r)),
                           T("sphère de centre (%(a)s, %(b)s, %(c)s) et de rayon %(r)s", a=a, b=b, c=c, r=r))
        res.add(T("Équation"), item(latex=f"{lhs_l} = {tex(r ** 2)}", text=f"{lhs_t} = {txt(r ** 2)}"), primary=True)
        dev = sp.expand(lhs - r ** 2)
        res.add(T("Forme développée"), item(latex=f"{tex(dev)} = 0", text=f"{txt(dev)} = 0"))
        res.add(T("Mesures"), [eq_item(Symbol("V"), sp.Rational(4, 3) * sp.pi * r ** 3, caption=T("volume")),
                               eq_item(Symbol("A"), 4 * sp.pi * r ** 2, caption=T("aire"))])
        return True
    m = (re.match(r"^(?:le\s+)?(?:centre\s+et\s+(?:le\s+)?rayon\s+de\s+(?:la\s+sph[eè]re\s+)?|sph[eè]re\s+)(.+=.+)$", low)
         or re.match(r"^(?:the\s+)?(?:cent(?:er|re)\s+and\s+radius\s+of\s+(?:the\s+sphere\s+)?|sphere\s+)(.+=.+)$", low))
    if not m:
        return False
    r_ = split_relation(m.group(1))
    if not r_ or r_[1] != "=":
        return False
    x, y, z = sp.symbols("x y z")
    e = sp.expand(parse_math(r_[0]) - parse_math(r_[2]))
    if not e.free_symbols <= {x, y, z} or len(e.free_symbols) != 3 or not e.is_polynomial(x, y, z):
        return False
    P = sp.Poly(e, x, y, z)
    k = P.coeff_monomial(x ** 2)
    if P.total_degree() != 2 or k == 0 or P.coeff_monomial(y ** 2) != k or P.coeff_monomial(z ** 2) != k or \
            any(P.coeff_monomial(mo) != 0 for mo in (x * y, y * z, x * z)):
        return False
    e = sp.expand(e / k)
    centre = [-e.coeff(v, 1).subs({w: 0 for w in (x, y, z)}) / 2 for v in (x, y, z)]
    r2 = sum(c_ ** 2 for c_ in centre) - e.subs({x: 0, y: 0, z: 0})
    res.interpretation(tex(make_relation(parse_display(r_[0]), "=", parse_display(r_[2]))), m.group(1))
    if r2 <= 0:
        res.add(T("Nature"), note(T("Ce n'est pas une sphère : l'ensemble est un point.") if r2 == 0 else T("Ce n'est pas une sphère : l'ensemble est vide.")),
                primary=True)
        return True
    lhs_l, lhs_t = (" + ".join(f(sp.Pow(v - c_, 2, evaluate=False)) for v, c_ in zip((x, y, z), centre)) for f in (tex, txt))
    res.add(T("Forme canonique"), item(latex=f"{lhs_l} = {tex(r2)}", text=f"{lhs_t} = {txt(r2)}"), primary=True)
    res.add(T("Centre et rayon"), [item(latex=rf"\Omega = ({', '.join(tex(c_) for c_ in centre)})", text=f"Ω = ({', '.join(txt(c_) for c_ in centre)})"),
                                   eq_item(Symbol("R"), sp.sqrt(r2))])
    return True


# ================================================================== triangle radii and box diagonals asked directly

_N = r"(\d+(?:\.\d+)?)"


def handle_geometry_radii(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    m = (re.match(r"^(?:le\s+)?rayon\s+du\s+cercle\s+(inscrit|circonscrit)\s+(?:dans|à|au)\s+(?:le\s+|un\s+)?triangle\s+(?:de\s+c[oô]t[eé]s\s+)?"
                  + _N + r"\s*[,;]\s*" + _N + r"\s*(?:,|;|et)\s*" + _N + "$", low)
         or re.match(r"^(?:the\s+)?(inradius|circumradius|radius\s+of\s+the\s+(?:inscribed|circumscribed)\s+circle)\s+(?:of|for)\s+(?:an?\s+|the\s+)?"
                     r"(?:triangle\s+with\s+sides\s+)?" + _N + r"\s*(?:-|,)\s*" + _N + r"\s*(?:-|,|and)\s*" + _N + r"(?:\s+triangle)?$", low))
    if m:
        kind = "in" if m.group(1).startswith(("inscrit", "inradius", "radius of the inscribed")) else "circ"
        a, b, c = (sp.nsimplify(m.group(k)) for k in (2, 3, 4))
        if not (a + b > c and a + c > b and b + c > a):
            raise ParseError(T("Ces longueurs ne vérifient pas l'inégalité triangulaire."))
        p = (a + b + c) / 2
        A = sp.sqrt(sp.nsimplify(p * (p - a) * (p - b) * (p - c)))
        res.interpretation(T(r"\text{triangle de côtés } %(a)s,\ %(b)s,\ %(c)s", a=tex(a), b=tex(b), c=tex(c)),
                           T("triangle de côtés %(a)s, %(b)s, %(c)s", a=txt(a), b=txt(b), c=txt(c)))
        if kind == "in":
            r = sp.simplify(A / p)
            res.add(T("Rayon du cercle inscrit"), eq_item(Symbol("r"), r), primary=True)
            res.add(T("Formule"), item(latex=rf"r = \frac{{\mathcal{{A}}}}{{p}} = \frac{{{tex(A)}}}{{{tex(p)}}}", text=f"r = A/p = {txt(A)}/{txt(p)}",
                                       caption=T("p : demi-périmètre ; A : aire (formule de Héron)")))
        else:
            R = sp.simplify(a * b * c / (4 * A))
            res.add(T("Rayon du cercle circonscrit"), eq_item(Symbol("R"), R), primary=True)
            res.add(T("Formule"), item(latex=rf"R = \frac{{abc}}{{4\mathcal{{A}}}} = \frac{{{tex(a * b * c)}}}{{4 \times {tex(A)}}}",
                                       text=f"R = abc/(4A) = {txt(a * b * c)}/(4 × {txt(A)})", caption=T("A : aire (formule de Héron)")))
        res.add(T("Aire"), item(latex=rf"\mathcal{{A}} = \sqrt{{p(p-a)(p-b)(p-c)}} = {tex(A)},\quad p = {tex(p)}", text=f"A = {txt(A)}, p = {txt(p)}"))
        return True
    m = (re.match(r"^(?:la\s+)?(?:grande\s+)?diagonale\s+(?:d'un\s+|du\s+)?(?:pav[eé](?:\s+droit)?|parall[eé]l[eé]pip[eè]de(?:\s+rectangle)?|bo[iî]te)\s+(?:de\s+(?:dimensions\s+)?)?"
                  + _N + r"\s*(?:x|×|\*|par)\s*" + _N + r"\s*(?:x|×|\*|par)\s*" + _N + r"(?:\s*(cm|mm|m|km))?$", low)
         or re.match(r"^(?:the\s+)?(?:space\s+)?diagonal\s+of\s+(?:an?\s+|the\s+)?(?:(?:rectangular\s+)?box|cuboid|rectangular\s+prism)?\s*"
                     + _N + r"\s*(?:x|×|\*|by)\s*" + _N + r"\s*(?:x|×|\*|by)\s*" + _N + r"(?:\s*(cm|mm|m|km|in|ft))?(?:\s+(?:box|cuboid|rectangular\s+prism))?$", low))
    if m:
        a, b, c = (sp.nsimplify(m.group(k)) for k in (1, 2, 3))
        unit = m.group(4) or ""
        D = sp.sqrt(a ** 2 + b ** 2 + c ** 2)
        res.interpretation(T(r"\text{diagonale d'un pavé } %(a)s \times %(b)s \times %(c)s", a=tex(a), b=tex(b), c=tex(c)),
                           T("diagonale d'un pavé %(a)s × %(b)s × %(c)s", a=txt(a), b=txt(b), c=txt(c)))
        val = tex(D) + (rf" \approx {float(D):.6g}" if not D.is_Rational else "")
        res.add(T("Diagonale"), item(latex=rf"D = {val}" + (rf"\ \mathrm{{{unit}}}" if unit else ""),
                                     text=f"D = {txt(D)}" + ("" if D.is_Rational else f" ≈ {float(D):.6g}") + (f" {unit}" if unit else "")), primary=True)
        res.add(T("Formule"), item(latex=rf"D = \sqrt{{L^2 + \ell^2 + h^2}} = \sqrt{{{tex(a ** 2)} + {tex(b ** 2)} + {tex(c ** 2)}}}",
                                   text=f"D = √(L² + ℓ² + h²) = √({a ** 2} + {b ** 2} + {c ** 2})"))
        return True
    return False


# ================================================================== solids (cone by its slant height, frustum, cap, torus), circle chords
# and segments; space geometry: skew lines, angle between planes, projection on a line, reflections, triangle centres, tangent lines

def _approx(v):
    v = sp.nsimplify(v)
    if v.is_Rational:
        return item(latex=tex(v), text=txt(v))
    return item(latex=rf"{tex(v)} \approx {sp.N(v, 8)}", text=f"{txt(v)} ≈ {sp.N(v, 8)}")


def _dims(text, names):
    """« rayon 3 et génératrice 5 » -> {'rayon': 3, …} for the given name patterns (dict key -> regex)."""
    out = {}
    for key, pat in names.items():
        m = re.search(r"(?:" + pat + r")\s*(?:de\s+|of\s+|=\s*|:\s*)?(\d+(?:\.\d+)?)", text, re.I)
        if m:
            out[key] = sp.nsimplify(m.group(1))
    return out


def _param_line(text):
    """« (1 + t, 2, 3t) » -> (point, direction, parameter) as Matrices, or None."""
    v = _vector(text)
    if v is None:
        return None
    syms = set().union(*[c.free_symbols for c in v]) - {Symbol("x"), Symbol("y"), Symbol("z")}
    if len(syms) != 1:
        return None
    s = syms.pop()
    d = v.diff(s)
    if any(sp.diff(c, s, 2) != 0 for c in v) or all(c == 0 for c in d):
        return None
    return v.subs(s, 0), d, s


def _eq(text):
    """« x^2 + y^2 = 25 » -> Eq (unevaluated), or None."""
    r = split_relation(text.strip())
    if not r or r[1] not in ("=", "=="):
        return None
    try:
        return Eq(parse_math(r[0]), parse_math(r[2]), evaluate=False)
    except Exception:
        return None


def _tuple_points(text):
    out = []
    for m in re.finditer(r"\(([^()]+)\)", text):
        v = _vector("(" + m.group(1) + ")")
        if v is not None:
            out.append(v)
    return out


def _vt(v):
    return "(" + ", ".join(txt(c) for c in v) + ")"


def _vl(v):
    return r"\left(" + ", ".join(tex(c) for c in v) + r"\right)"


def handle_solids_space(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # cone given by its slant height
    if re.search(r"c[oô]ne|cone", low) and re.search(r"g[eé]n[eé]ratrice|apoth[eè]me|slant", low):
        d = _dims(t, {"r": r"rayon|radius|r", "g": r"g[eé]n[eé]ratrice|apoth[eè]me|slant\s+height|slant|g|l"})
        if "r" not in d or "g" not in d:
            raise ParseError(T("Donnez le rayon et la génératrice, par ex. « aire latérale d'un cône de rayon 3 et de génératrice 5 »."))
        r, g = d["r"], d["g"]
        if g <= r:
            raise ParseError(T("La génératrice doit être plus longue que le rayon."))
        h = sp.sqrt(g ** 2 - r ** 2)
        res.interpretation(rf"\text{{{T('cône')}}} : r = {tex(r)},\ g = {tex(g)}", f"{T('cône')}{colon()}r = {r}, g = {g}")
        lat, tot, vol = sp.pi * r * g, sp.pi * r * (r + g), sp.pi * r ** 2 * h / 3
        want_v = re.search(r"volume", low) is not None
        res.add(T("Aire latérale"), [item(latex=rf"A_\ell = \pi r g = \pi \times {tex(r)} \times {tex(g)} = {tex(lat)} \approx {sp.N(lat, 8)}", text=f"Aℓ = π r g = {txt(lat)} ≈ {sp.N(lat, 8)}")],
                primary=not want_v)
        res.add(T("Aire totale"), item(latex=rf"A = \pi r (r + g) = {tex(tot)} \approx {sp.N(tot, 8)}", text=f"A = π r (r + g) = {txt(tot)} ≈ {sp.N(tot, 8)}"))
        res.add(T("Hauteur et volume"), [item(latex=rf"h = \sqrt{{g^2 - r^2}} = {tex(h)}", text=f"h = √(g² − r²) = {txt(h)}"),
                                         item(latex=rf"V = \tfrac13 \pi r^2 h = {tex(vol)} \approx {sp.N(vol, 8)}", text=f"V = ⅓ π r² h = {txt(vol)} ≈ {sp.N(vol, 8)}")], primary=want_v)
        return True
    # frustum
    if re.search(r"tronc\s+de\s+c[oô]ne|frustum|truncated\s+cone", low):
        nums = [sp.nsimplify(x) for x in re.findall(r"(\d+(?:\.\d+)?)", t)]
        d = _dims(t, {"h": r"hauteur|height|h"})
        if len(nums) < 3 or "h" not in d:
            raise ParseError(T("Donnez les deux rayons et la hauteur, par ex. « volume d'un tronc de cône de rayons 2 et 4 et de hauteur 3 »."))
        rs = [x for x in nums if x != d["h"]][:2] if nums.count(d["h"]) == 1 else nums[:2]
        r1, r2, h = min(rs), max(rs), d["h"]
        vol = sp.pi * h * (r1 ** 2 + r1 * r2 + r2 ** 2) / 3
        g = sp.sqrt(h ** 2 + (r2 - r1) ** 2)
        res.interpretation(rf"\text{{{T('tronc de cône')}}} : r = {tex(r1)},\ R = {tex(r2)},\ h = {tex(h)}", f"{T('tronc de cône')}{colon()}r = {r1}, R = {r2}, h = {h}")
        res.add(T("Volume"), item(latex=rf"V = \frac{{\pi h}}{{3}}(R^2 + R r + r^2) = \frac{{\pi \times {tex(h)}}}{{3}}({tex(r2 ** 2)} + {tex(r1 * r2)} + {tex(r1 ** 2)}) = {tex(vol)} \approx {sp.N(vol, 8)}",
                                  text=f"V = π h (R² + R r + r²)/3 = {txt(vol)} ≈ {sp.N(vol, 8)}"), primary=True)
        res.add(T("Aire latérale"), item(latex=rf"A_\ell = \pi (R + r) g,\ g = \sqrt{{h^2 + (R - r)^2}} = {tex(g)} \;\Rightarrow\; A_\ell = {tex(sp.simplify(sp.pi * (r1 + r2) * g))} \approx {sp.N(sp.pi * (r1 + r2) * g, 8)}",
                                         text=f"Aℓ = π (R + r) g = {txt(sp.simplify(sp.pi * (r1 + r2) * g))} ≈ {sp.N(sp.pi * (r1 + r2) * g, 8)}"))
        return True
    # spherical cap
    if re.search(r"calotte\s+sph[eé]rique|spherical\s+cap", low):
        d = _dims(t, {"R": r"rayon\s+de\s+la\s+sph[eè]re|rayon|sphere\s+radius|radius|R", "h": r"hauteur|height|h"})
        if "R" not in d or "h" not in d:
            raise ParseError(T("Donnez le rayon de la sphère et la hauteur, par ex. « volume d'une calotte sphérique de rayon 5 et de hauteur 2 »."))
        R, h = d["R"], d["h"]
        if h > 2 * R:
            raise ParseError(T("La hauteur ne peut pas dépasser le diamètre."))
        vol = sp.pi * h ** 2 * (3 * R - h) / 3
        area = 2 * sp.pi * R * h
        res.interpretation(rf"\text{{{T('calotte sphérique')}}} : R = {tex(R)},\ h = {tex(h)}", f"{T('calotte sphérique')}{colon()}R = {R}, h = {h}")
        res.add(T("Volume"), item(latex=rf"V = \frac{{\pi h^2 (3R - h)}}{{3}} = {tex(vol)} \approx {sp.N(vol, 8)}", text=f"V = π h² (3R − h)/3 = {txt(vol)} ≈ {sp.N(vol, 8)}"), primary=True)
        res.add(T("Aire de la calotte"), item(latex=rf"A = 2\pi R h = {tex(area)} \approx {sp.N(area, 8)}", text=f"A = 2π R h = {txt(area)} ≈ {sp.N(area, 8)}"))
        return True
    # torus
    if re.search(r"\btore\b|\btorus\b", low):
        mR, mr = re.search(r"\bR\s*=\s*(\d+(?:\.\d+)?)", t), re.search(r"\br\s*=\s*(\d+(?:\.\d+)?)", t)
        nums = [sp.nsimplify(x) for x in re.findall(r"(\d+(?:\.\d+)?)", t)]
        if mR and mr:
            R, r = sp.nsimplify(mR.group(1)), sp.nsimplify(mr.group(1))
        elif len(nums) >= 2:
            R, r = max(nums[:2]), min(nums[:2])
        else:
            raise ParseError(T("Donnez les deux rayons, par ex. « volume d'un tore de rayons 3 et 1 »."))
        vol, area = 2 * sp.pi ** 2 * R * r ** 2, 4 * sp.pi ** 2 * R * r
        res.interpretation(rf"\text{{{T('tore')}}} : R = {tex(R)},\ r = {tex(r)}", f"{T('tore')}{colon()}R = {R}, r = {r}")
        res.add(T("Volume"), item(latex=rf"V = 2\pi^2 R r^2 = {tex(vol)} \approx {sp.N(vol, 8)}", text=f"V = 2π² R r² = {txt(vol)} ≈ {sp.N(vol, 8)}"), primary=not re.search(r"aire|surface|area", low))
        res.add(T("Aire"), item(latex=rf"A = 4\pi^2 R r = {tex(area)} \approx {sp.N(area, 8)}", text=f"A = 4π² R r = {txt(area)} ≈ {sp.N(area, 8)}"), primary=bool(re.search(r"aire|surface|area", low)))
        res.add(T("Théorème de Guldin"), note(T("R : distance du centre du tube à l'axe ; r : rayon du tube. Volume = aire du disque × longueur du cercle décrit par son centre.")))
        return True
    # chord length
    if re.search(r"\bcorde\b|\bchord\b", low):
        d = _dims(t, {"r": r"rayon|radius|r", "d": r"distance|[aà]\s+distance|d"})
        ang = re.search(r"(?:angle|interceptant\s+un\s+arc\s+de|subtending)\s*(?:au\s+centre\s+)?(?:de\s+|of\s+)?(\d+(?:\.\d+)?)\s*(?:°|degr)", low)
        if "r" in d and ang:
            th = sp.nsimplify(ang.group(1)) * sp.pi / 180
            c = sp.simplify(2 * d["r"] * sp.sin(th / 2))
            res.interpretation(rf"r = {tex(d['r'])},\ \theta = {ang.group(1)}^\circ", f"r = {d['r']}, θ = {ang.group(1)}°")
            res.add(T("Longueur de la corde"), [item(latex=rf"c = 2 r \sin\frac{{\theta}}{{2}} = {tex(c)}" + ("" if c.is_Rational else rf" \approx {sp.N(c, 8)}"), text=f"c = 2 r sin(θ/2) = {txt(c)}")], primary=True)
            return True
        if "r" in d and "d" in d:
            r, dd = d["r"], d["d"]
            if dd >= r:
                raise ParseError(T("La distance au centre doit être inférieure au rayon."))
            c = 2 * sp.sqrt(r ** 2 - dd ** 2)
            res.interpretation(rf"r = {tex(r)},\ d = {tex(dd)}", f"r = {r}, d = {dd}")
            res.add(T("Longueur de la corde"), item(latex=rf"c = 2\sqrt{{r^2 - d^2}} = 2\sqrt{{{tex(r ** 2)} - {tex(dd ** 2)}}} = {tex(c)}" + ("" if c.is_Rational else rf" \approx {sp.N(c, 8)}"),
                                                     text=f"c = 2 √(r² − d²) = {txt(c)}"), primary=True)
            res.add(T("Explication"), note(T("La perpendiculaire menée du centre coupe la corde en son milieu : Pythagore dans le demi-triangle.")))
            return True
    # circular segment
    if re.search(r"segment\s+circulaire|circular\s+segment|segment\s+of\s+a\s+circle", low):
        d = _dims(t, {"r": r"rayon|radius|r"})
        ang = re.search(r"(?:angle|θ)\s*(?:au\s+centre\s+)?(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)\s*(°|degr|rad)?", low)
        if "r" not in d or not ang:
            raise ParseError(T("Donnez le rayon et l'angle au centre, par ex. « aire d'un segment circulaire de rayon 2 et d'angle 90° »."))
        th = sp.nsimplify(ang.group(1)) * (1 if ang.group(2) == "rad" else sp.pi / 180)
        r = d["r"]
        A = sp.simplify(r ** 2 / 2 * (th - sp.sin(th)))
        res.interpretation(rf"r = {tex(r)},\ \theta = {tex(th)}", f"r = {r}, θ = {txt(th)}")
        res.add(T("Aire du segment"), item(latex=rf"A = \frac{{r^2}}{{2}}(\theta - \sin\theta) = {tex(A)} \approx {sp.N(A, 8)}", text=f"A = r²(θ − sin θ)/2 = {txt(A)} ≈ {sp.N(A, 8)}"), primary=True)
        res.add(T("Décomposition"), item(latex=rf"\text{{{T('secteur')}}}\ \frac{{r^2 \theta}}{{2}} = {tex(r ** 2 * th / 2)},\quad \text{{{T('triangle')}}}\ \frac{{r^2 \sin\theta}}{{2}} = {tex(sp.simplify(r ** 2 * sp.sin(th) / 2))}",
                                         text=f"{T('secteur')} {txt(r ** 2 * th / 2)} − {T('triangle')} {txt(sp.simplify(r ** 2 * sp.sin(th) / 2))}"))
        return True
    # distance between two lines in space
    m = (re.match(r"^(?:la\s+)?distance\s+entre\s+(?:les\s+)?(?:deux\s+)?droites\s+(?:gauches\s+|non\s+coplanaires\s+)?(\(.+?\))\s+(?:et|,)\s+(\(.+\))$", t, re.I)
         or re.match(r"^(?:the\s+)?distance\s+between\s+(?:the\s+)?(?:two\s+)?(?:skew\s+)?lines\s+(\(.+?\))\s+(?:and|,)\s+(\(.+\))$", t, re.I))
    if m:
        L1, L2 = _param_line(m.group(1)), _param_line(m.group(2))
        if not L1 or not L2 or len(L1[0]) != 3 or len(L2[0]) != 3:
            raise ParseError(T("Donnez deux droites paramétrées de l'espace, par ex. « (t, 0, 0) et (0, s, 1) »."))
        (A, u, s1), (B, v, s2) = L1, L2
        w = u.cross(v)
        AB = B - A
        res.interpretation(rf"D_1 : {_vl(A + u * s1)},\quad D_2 : {_vl(B + v * s2)}", f"D1{colon()}{_vt(A + u * s1)}, D2{colon()}{_vt(B + v * s2)}")
        if all(c == 0 for c in w):
            dist = sp.sqrt(sp.simplify(AB.cross(u).dot(AB.cross(u)) / u.dot(u)))
            res.add(T("Distance"), _approx(dist), primary=True)
            res.add(T("Remarque"), note(T("Les droites sont parallèles : distance d'un point de l'une à l'autre.")))
            return True
        dist = sp.simplify(abs(AB.dot(w)) / sp.sqrt(w.dot(w)))
        res.add(T("Distance"), _approx(dist), primary=True)
        res.add(T("Méthode"), [item(latex=rf"\vec n = \vec u \wedge \vec v = {_vl(u)} \wedge {_vl(v)} = {_vl(w)}", text=f"n = u × v = {_vt(w)}"),
                               item(latex=rf"d = \frac{{|\overrightarrow{{AB}} \cdot \vec n|}}{{\|\vec n\|}} = \frac{{|{tex(AB.dot(w))}|}}{{{tex(sp.sqrt(w.dot(w)))}}} = {tex(dist)}",
                                    text=f"d = |AB · n| / ‖n‖ = {txt(dist)}", caption=T("A = %(a)s, B = %(b)s", a=_vt(A), b=_vt(B)))])
        res.add(T("Position relative"), note(T("Droites sécantes (d = 0).") if dist == 0 else T("Droites non coplanaires (gauches).")))
        return True
    # angle between two planes
    m = (re.match(r"^(?:l')?angle\s+(?:entre\s+)?(?:les\s+)?(?:deux\s+)?plans\s+(.+?)\s+(?:et|,)\s+(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?angle\s+between\s+(?:the\s+)?(?:two\s+)?planes\s+(.+?)\s+(?:and|,)\s+(.+)$", t, re.I))
    if m:
        P1, P2 = _plane(m.group(1)), _plane(m.group(2))
        if not P1 or not P2:
            raise ParseError(T("Donnez deux plans par leurs équations, par ex. « x + y = 1 et y + z = 2 »."))
        n1, n2 = P1[0], P2[0]
        c = sp.simplify(abs(n1.dot(n2)) / sp.sqrt(n1.dot(n1) * n2.dot(n2)))
        ang = sp.acos(c)
        deg = sp.simplify(ang * 180 / sp.pi)
        res.interpretation(rf"P_1 : {tex(_eq(m.group(1)))},\quad P_2 : {tex(_eq(m.group(2)))}", f"P1{colon()}{m.group(1)}, P2{colon()}{m.group(2)}")
        res.add(T("Angle"), item(latex=rf"\theta = {tex(ang)} = {tex(deg)}^\circ" if deg.is_Rational else rf"\theta \approx {sp.N(deg, 8)}^\circ",
                                 text=f"θ = {txt(ang)} = {txt(deg)}°" if deg.is_Rational else f"θ ≈ {sp.N(deg, 8)}°"), primary=True)
        res.add(T("Méthode"), item(latex=rf"\cos\theta = \frac{{|\vec n_1 \cdot \vec n_2|}}{{\|\vec n_1\|\,\|\vec n_2\|}} = \frac{{{tex(abs(n1.dot(n2)))}}}{{{tex(sp.sqrt(n1.dot(n1)))} \times {tex(sp.sqrt(n2.dot(n2)))}}} = {tex(c)}",
                                   text=f"cos θ = |n1 · n2| / (‖n1‖ ‖n2‖) = {txt(c)}", caption=T("n₁ = %(a)s, n₂ = %(b)s", a=_vt(n1), b=_vt(n2))))
        return True
    # orthogonal projection of a point on a line
    m = (re.match(r"^(?:le\s+)?(?:projet[eé]|projection)\s+(?:orthogonal(?:e)?\s+)?(?:du\s+point\s+|de\s+)?(\(.+?\))\s+sur\s+la\s+droite\s+(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:orthogonal\s+)?projection\s+of\s+(?:the\s+point\s+)?(\(.+?\))\s+(?:on|onto)\s+the\s+line\s+(.+)$", t, re.I))
    if m:
        P = _vector(m.group(1))
        L = _param_line(m.group(2).strip())
        if P is not None and L and len(P) == len(L[0]):
            A, u, s = L
            k = sp.simplify((P - A).dot(u) / u.dot(u))
            H = A + k * u
            dist = sp.sqrt(sp.simplify((P - H).dot(P - H)))
            res.interpretation(rf"M = {_vl(P)},\quad D : {_vl(A + u * s)}", f"M = {_vt(P)}, D{colon()}{_vt(A + u * s)}")
            res.add(T("Projeté orthogonal"), item(latex=rf"H = {_vl(H)}", text=f"H = {_vt(H)}"), primary=True)
            res.add(T("Méthode"), item(latex=rf"{s} = \frac{{\overrightarrow{{AM}} \cdot \vec u}}{{\|\vec u\|^2}} = {tex(k)},\quad A = {_vl(A)},\ \vec u = {_vl(u)}", text=f"{s} = AM · u / ‖u‖² = {txt(k)}"))
            res.add(T("Distance du point à la droite"), _approx(dist))
            return True
    # reflection of a point across a line y = a x + b (or a x + b y = c)
    m = (re.match(r"^(?:le\s+)?sym[eé]trique\s+(?:orthogonal\s+)?(?:du\s+point\s+|de\s+)?(\(.+?\))\s+(?:par\s+rapport\s+[aà]|relativement\s+[aà])\s+la\s+droite\s+(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:reflection|mirror\s+image|image)\s+of\s+(?:the\s+point\s+)?(\(.+?\))\s+(?:across|in|over|about)\s+(?:the\s+line\s+)?(.+)$", t, re.I))
    if m:
        P = _vector(m.group(1))
        rel = _eq(m.group(2))
        X, Y = Symbol("x"), Symbol("y")
        if P is not None and len(P) == 2 and isinstance(rel, Eq):
            f = sp.expand(rel.lhs - rel.rhs)
            if f.free_symbols <= {X, Y} and sp.Poly(f, X, Y).total_degree() == 1:
                a, b, c = f.coeff(X), f.coeff(Y), f.subs({X: 0, Y: 0})
                k = (a * P[0] + b * P[1] + c) / (a ** 2 + b ** 2)
                R = Matrix([P[0] - 2 * a * k, P[1] - 2 * b * k]).applyfunc(sp.simplify)
                Hm = (P + R) / 2
                res.interpretation(rf"M = {_vl(P)},\quad D : {tex(rel)}", f"M = {_vt(P)}, D{colon()}{m.group(2).strip()}")
                res.add(T("Symétrique"), item(latex=rf"M' = {_vl(R)}", text=f"M' = {_vt(R)}"), primary=True)
                res.add(T("Méthode"), [item(latex=rf"H = {_vl(Hm)}", text=f"H = {_vt(Hm)}", caption=T("projeté orthogonal de M sur la droite, milieu de [MM']")),
                                       item(latex=r"M' = 2H - M", text="M' = 2H − M")])
                return True
    # centroid / orthocentre / circumcentre / incentre of a triangle
    m = (re.match(r"^(?:le\s+|l')?(centre\s+de\s+gravit[eé]|barycentre|orthocentre|centre\s+du\s+cercle\s+circonscrit|centre\s+du\s+cercle\s+inscrit|centre\s+de\s+gravité)\s+(?:du\s+triangle\s+|de\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(centroid|orthocenter|orthocentre|circumcenter|circumcentre|incenter|incentre)\s+of\s+(?:the\s+)?(?:triangle\s+)?(.+)$", t, re.I))
    if m:
        pts = _tuple_points(m.group(2))
        if len(pts) == 3 and all(len(p) == 2 for p in pts):
            A, B, C = pts
            kind = m.group(1).lower()
            if re.search(r"gravit|barycentre|centroid", kind):
                G = (A + B + C) / 3
                title, val, how = T("Centre de gravité"), G, item(latex=rf"G = \frac{{A + B + C}}{{3}} = {_vl(G)}", text=f"G = (A + B + C)/3 = {_vt(G)}")
            elif re.search(r"ortho", kind):
                X, Y = Symbol("x"), Symbol("y")
                sol = sp.solve([(Matrix([X, Y]) - A).dot(C - B), (Matrix([X, Y]) - B).dot(C - A)], [X, Y], dict=True)
                if not sol:
                    raise ParseError(T("Les trois points sont alignés."))
                Hh = Matrix([sol[0][X], sol[0][Y]])
                title, val, how = T("Orthocentre"), Hh, item(latex=r"\overrightarrow{AH} \cdot \overrightarrow{BC} = 0,\quad \overrightarrow{BH} \cdot \overrightarrow{AC} = 0",
                                                             text="AH · BC = 0, BH · AC = 0", caption=T("intersection de deux hauteurs"))
            elif re.search(r"circonscrit|circum", kind):
                X, Y = Symbol("x"), Symbol("y")
                M_ = Matrix([X, Y])
                sol = sp.solve([(M_ - A).dot(M_ - A) - (M_ - B).dot(M_ - B), (M_ - A).dot(M_ - A) - (M_ - C).dot(M_ - C)], [X, Y], dict=True)
                if not sol:
                    raise ParseError(T("Les trois points sont alignés."))
                O = Matrix([sol[0][X], sol[0][Y]])
                title, val, how = T("Centre du cercle circonscrit"), O, item(latex=rf"OA = OB = OC = {tex(sp.sqrt(sp.simplify((O - A).dot(O - A))))}",
                                                                             text=f"OA = OB = OC = {txt(sp.sqrt(sp.simplify((O - A).dot(O - A))))}", caption=T("intersection des médiatrices"))
            else:
                a, b, c = [sp.sqrt(sp.simplify((P2 - P1).dot(P2 - P1))) for P1, P2 in ((B, C), (A, C), (A, B))]
                I = ((a * A + b * B + c * C) / (a + b + c)).applyfunc(sp.simplify)
                title, val, how = T("Centre du cercle inscrit"), I, item(latex=rf"I = \frac{{a A + b B + c C}}{{a + b + c}},\ a = {tex(a)},\ b = {tex(b)},\ c = {tex(c)}",
                                                                         text=f"I = (a A + b B + c C)/(a + b + c), a = {txt(a)}, b = {txt(b)}, c = {txt(c)}")
            res.interpretation(rf"A {_vl(A)},\ B {_vl(B)},\ C {_vl(C)}", f"A {_vt(A)}, B {_vt(B)}, C {_vt(C)}")
            res.add(title, item(latex=_vl(val.applyfunc(sp.nsimplify)), text=_vt(val.applyfunc(sp.nsimplify))), primary=True)
            res.add(T("Méthode"), how)
            return True
    # tangent line to an implicit curve at a point
    m = (re.match(r"^(?:la\s+)?tangente\s+(?:au\s+cercle\s+|[aà]\s+la\s+courbe\s+|[aà]\s+l'ellipse\s+|[aà]\s+)?(.+?=.+?)\s+(?:au\s+point|en)\s+(\(.+?\))$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:equation\s+of\s+the\s+)?tangent\s+(?:line\s+)?(?:to\s+)?(?:the\s+(?:circle|curve|ellipse)\s+)?(.+?=.+?)\s+at\s+(?:the\s+point\s+)?(\(.+?\))$", t, re.I))
    if m:
        rel = _eq(m.group(1))
        P = _vector(m.group(2))
        X, Y = Symbol("x"), Symbol("y")
        if isinstance(rel, Eq) and P is not None and len(P) == 2 and (rel.lhs - rel.rhs).free_symbols <= {X, Y} and {X, Y} & (rel.lhs - rel.rhs).free_symbols == {X, Y}:
            F = sp.expand(rel.lhs - rel.rhs)
            if sp.simplify(F.subs({X: P[0], Y: P[1]})) != 0:
                raise ParseError(T("Le point %(p)s n'est pas sur la courbe.", p=_vt(P)))
            gx, gy = [sp.simplify(sp.diff(F, v).subs({X: P[0], Y: P[1]})) for v in (X, Y)]
            if gx == 0 and gy == 0:
                raise ParseError(T("Point singulier : pas de tangente définie par le gradient."))
            tan = sp.expand(gx * (X - P[0]) + gy * (Y - P[1]))
            tan = sp.primitive(tan)[1] if tan.is_polynomial(X, Y) else tan
            if sp.expand(tan).coeff(X) < 0 or (sp.expand(tan).coeff(X) == 0 and sp.expand(tan).coeff(Y) < 0):
                tan = -tan
            cst = -tan.subs({X: 0, Y: 0})
            lhs = sp.expand(tan + cst)
            res.interpretation(rf"{tex(rel)},\quad M_0 = {_vl(P)}", f"{m.group(1).strip()}, M0 = {_vt(P)}")
            eq = Eq(lhs, cst)
            res.add(T("Tangente"), [item(latex=tex(eq), text=f"{txt(lhs)} = {txt(cst)}")] + ([item(latex=rf"y = {tex(sp.solve(eq, Y)[0])}", text=f"y = {txt(sp.solve(eq, Y)[0])}")] if gy != 0 else []),
                    primary=True)
            res.add(T("Méthode"), item(latex=rf"\nabla F(M_0) = ({tex(gx)}, {tex(gy)}),\quad \nabla F(M_0) \cdot (X - M_0) = 0", text=f"∇F(M0) = ({txt(gx)}, {txt(gy)}), ∇F(M0) · (X − M0) = 0",
                                       caption=T("le gradient est normal à la courbe")))
            return True
    return False


# ================================================================== golden rectangle

def handle_golden_rectangle(q, res):
    """« rectangle d'or de largeur 10 cm », "golden ratio rectangle 10 cm", "golden rectangle with length 16"."""
    low = q.lower().replace("’", "'").strip().rstrip(" ?.")
    if not re.search(r"rectangle\s+d'or|golden\s+(?:ratio\s+)?rectangle|rectangle\s+(?:au\s+|du\s+)?nombre\s+d'or|golden\s+ratio\s+(?:of|for)\s+(?:a\s+)?rectangle", low):
        return False
    m = re.search(r"(\d+(?:\.\d+)?)\s*(mm|cm|dm|km|m|in|ft|px|pouces?|inches)?\b", low)
    if not m:
        return False
    v = float(m.group(1))
    if v <= 0:
        return False
    unit = m.group(2) or ""
    long_given = bool(re.search(r"longueur|length|long\s+side|c[ôo]t[ée]\s+long|grand\s+c[ôo]t[ée]|longest", low))
    phi = (1 + math.sqrt(5)) / 2
    short, long_ = (v / phi, v) if long_given else (v, v * phi)
    u = rf"\ \text{{{unit}}}" if unit else ""
    ut = f" {unit}" if unit else ""
    f = lambda x: f"{x:.6g}"
    res.interpretation(rf"\text{{{T('rectangle d’or')}}},\ " + (rf"L = {f(v)}{u}" if long_given else rf"\ell = {f(v)}{u}"),
                       f"{T('rectangle d’or')}, " + (f"L = {f(v)}{ut}" if long_given else f"ℓ = {f(v)}{ut}"))
    if long_given:
        main = item(latex=rf"\ell = \frac{{L}}{{\varphi}} = \frac{{{f(v)}}}{{1.618034}} \approx {f(short)}{u}", text=f"ℓ = L/φ ≈ {f(short)}{ut}")
    else:
        main = item(latex=rf"L = \ell\,\varphi = {f(v)} \times 1.618034 \approx {f(long_)}{u}", text=f"L = ℓ φ ≈ {f(long_)}{ut}")
    res.add(T("Dimensions"), [main, item(latex=rf"{f(short)}{u} \times {f(long_)}{u}", text=f"{f(short)}{ut} × {f(long_)}{ut}")], primary=True)
    res.add(T("Nombre d'or"), item(latex=r"\varphi = \frac{1 + \sqrt{5}}{2} \approx 1.6180340", text="φ = (1 + √5)/2 ≈ 1.6180340",
                                   caption=T("L/ℓ = (L + ℓ)/L = φ")))
    sq = rf"^2" if unit else ""
    res.add(T("Mesures"), [item(latex=rf"A = {f(short)} \times {f(long_)} \approx {f(short * long_)}{u}{sq}", text=f"A ≈ {f(short * long_)}{ut}{'²' if unit else ''}",
                                caption=T("aire")),
                           item(latex=rf"d = \ell\sqrt{{1 + \varphi^2}} \approx {f(short * math.sqrt(1 + phi * phi))}{u}",
                                text=f"d ≈ {f(short * math.sqrt(1 + phi * phi))}{ut}", caption=T("diagonale")),
                           item(latex=rf"{f(long_ - short)}{u} \times {f(short)}{u}", text=f"{f(long_ - short)}{ut} × {f(short)}{ut}",
                                caption=T("rectangle d'or restant après avoir retiré le carré de côté ℓ"))])
    return True
