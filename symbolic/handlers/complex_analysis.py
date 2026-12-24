"""Complex analysis: isolated singularities, Laurent series (at a point or on an annulus), residues and the residue
theorem, holomorphy and the Cauchy–Riemann equations, harmonic conjugates, real and imaginary parts of f(z)."""

from __future__ import annotations

import re

import sympy as sp
from sympy import I, Symbol

from .. import plotting
from .. import steps as st
from ..steps.core import paren
from ..i18n import T
from ..parsing import ParseError, parse_math
from .common import colon, eq_item, item, note, parse_display, tex, txt

_Z = Symbol("z")
_X, _Y = Symbol("x", real=True), Symbol("y", real=True)
_N = Symbol("n", integer=True, nonnegative=True)


def _ztext(text):
    """Complex notations the parser does not know: conj(z), z̄, Re(z), Im(z), « iz »."""
    t = text.strip().rstrip("?").strip()
    t = re.sub(r"\bconj\s*\(", "conjugate(", t)
    t = re.sub(r"\\bar\s*\{?\s*z\s*\}?|\bz\s*bar\b|\bzbar\b|z̄|\\overline\s*\{\s*z\s*\}", "conjugate(z)", t)
    t = re.sub(r"\bRe\s*\(", "re(", t)
    t = re.sub(r"\bIm\s*\(", "im(", t)
    t = re.sub(r"(?<![A-Za-z])i(?=[zxy](?![A-Za-z]))", "i*", t)
    return t


def _zexpr(text):
    """f(z) from « f(z) = … », « … » or « la fonction … »; the variable is renamed z."""
    t = re.sub(r"^(?:la\s+fonction\s+|the\s+function\s+)?(?:[fgh]\s*\(\s*z\s*\)\s*=\s*|[fgh]\s*:\s*z\s*(?:↦|->|→)\s*)?", "",
               text.strip(), flags=re.I)
    f = parse_math(_ztext(t))
    if not isinstance(f, sp.Expr):
        raise ParseError(T("Une fonction de z est attendue."))
    free = f.free_symbols
    if len(free) > 1:
        raise ParseError(T("Une fonction de la seule variable z est attendue."))
    if free:
        f = f.subs(next(iter(free)), _Z)
    return f


def _point(text):
    a = parse_math(_ztext(re.sub(r"^\s*z\s*=\s*", "", text.strip().rstrip("?"))))
    if not getattr(a, "is_number", False) or a.has(sp.oo, sp.zoo, -sp.oo):
        raise ParseError(T("Un point du plan complexe est attendu, par ex. 0 ou i."))
    return sp.nsimplify(a) if a.has(sp.Float) else a


# ------------------------------------------------------------------ singular points

def _isolated_zeros(den, disc=None):
    """Zeros of den (in z), as {zero: multiplicity or None}. Within the disc (centre, radius) when given; the periodic
    families of zeros (sin z, e^z − 1…) are listed only inside a disc, or from −2 to 2 periods without one."""
    den = sp.factor(den)
    out = {}
    for fac, k in sp.factor_list(den)[1] if den.is_polynomial(_Z) else [(den, 1)]:
        if not fac.has(_Z):
            continue
        if fac.is_polynomial(_Z):
            for r, mult in sp.roots(sp.Poly(fac, _Z)).items():
                out[sp.simplify(r)] = out.get(r, 0) + mult * k
            if sp.degree(fac, _Z) > sum(sp.roots(sp.Poly(fac, _Z)).values()):
                for r in sp.Poly(fac, _Z).nroots(n=15):
                    out.setdefault(sp.nsimplify(r, tolerance=1e-12), k)
            continue
        if fac.is_Mul or fac.is_Pow:
            for g in (fac.args if fac.is_Mul else [fac]):
                base, e = (g.args if g.is_Pow else (g, 1))
                if base.has(_Z) and e.is_positive:
                    for r in _isolated_zeros(base, disc):
                        out[r] = None
            continue
        sol = sp.solveset(fac, _Z, sp.S.Complexes)
        parts = sol.args if isinstance(sol, sp.Union) else [sol]
        for part in parts:
            if isinstance(part, sp.FiniteSet):
                for r in part:
                    out.setdefault(sp.simplify(r), None)
            elif isinstance(part, sp.ImageSet):
                lam = part.lamda
                k_, expr = lam.variables[0], lam.expr
                slope = sp.diff(expr, k_)
                if not slope.is_number or expr.diff(k_, 2) != 0 or slope == 0:
                    raise ParseError(T("Zéros du dénominateur trop compliqués."))
                if disc:
                    c, r = disc
                    start = expr.subs(k_, 0)
                    big = int(sp.ceiling((abs(sp.N(start - c)) + r) / abs(sp.N(slope)))) + 1
                    rng = range(-big, big + 1)
                else:
                    rng = range(-2, 3)
                for j in rng:
                    out.setdefault(sp.simplify(expr.subs(k_, j)), None)
            else:
                raise ParseError(T("Zéros du dénominateur trop compliqués."))
    return out


def _candidates(f, disc=None):
    """Points where f may be singular: zeros of its denominator, poles of the arguments of exp, sin, cos…"""
    pts = set()
    num, den = sp.fraction(sp.together(f))
    pts |= set(_isolated_zeros(den, disc))
    for g in f.atoms(sp.Function, sp.Pow):
        args = [g.exp] if g.is_Pow and g.base == sp.E else list(g.args) if not g.is_Pow else []
        for a in args:
            if a.has(_Z):
                d = sp.fraction(sp.together(a))[1]
                if d.has(_Z):
                    pts |= set(_isolated_zeros(d, disc))
    return sorted(pts, key=lambda p: (float(sp.re(sp.N(p))), float(sp.im(sp.N(p)))))


def _branch(f, a):
    """True when a is a branch point of f: a logarithm or a non-integer power of something that vanishes at a."""
    for g in f.atoms(sp.log, sp.Pow):
        base = g.args[0] if isinstance(g, sp.log) else g.base
        if isinstance(g, sp.Pow) and (g.exp.is_integer or not base.has(_Z)):
            continue
        if base.has(_Z) and sp.simplify(base.subs(_Z, a)) == 0:
            return True
    return False


def _limits(g, a):
    """Limits of g(a + d t) as t → 0⁺ along the four directions d = 1, −1, i, −i."""
    t = Symbol("t", positive=True)
    out = []
    for d in (1, -1, I, -I):
        try:
            out.append(sp.limit(g.subs(_Z, a + d * t), t, 0, "+"))
        except Exception:
            out.append(None)
    return out


def _finite(v):
    return v is not None and not isinstance(v, sp.AccumBounds) and v.is_finite and not v.has(sp.oo, sp.zoo, sp.nan)


def classify(f, a, max_order=8):
    """("regular", f(a)) | ("removable", limit) | ("pole", order) | ("essential", None) | ("branch", None)."""
    if _branch(f, a):
        return "branch", None
    num, den = sp.fraction(sp.together(f))
    if num.is_polynomial(_Z) and den.is_polynomial(_Z):
        # rational: the order of the pole is the multiplicity of a in the denominator minus that in the numerator
        def mult(p):
            k = 0
            p = sp.Poly(p, _Z)
            while not p.is_zero and sp.simplify(p.eval(a)) == 0:
                p, k = sp.Poly(sp.quo(p.as_expr(), _Z - a), _Z), k + 1
            return k
        k = mult(den) - mult(num)
        if k > 0:
            return "pole", k
        v = sp.simplify(sp.limit(f, _Z, a))
        return ("removable" if mult(den) > 0 else "regular"), v
    for k in range(0, max_order + 1):
        g = sp.together((_Z - a) ** k * f)
        L = [v for v in _limits(g, a) if v is not None]
        if len(L) < 2:
            raise ParseError(T("Nature de la singularité introuvable."))
        if all(_finite(v) for v in L) and all(sp.simplify(v - L[0]) == 0 for v in L[1:]):
            v = sp.simplify(L[0])
            if k == 0:
                try:
                    value = f.subs(_Z, a)
                except Exception:
                    value = sp.nan
                if value.has(sp.nan, sp.zoo, sp.oo) or not value.is_finite:
                    return "removable", v
                return "regular", v
            if v != 0:
                return "pole", k
            return "essential", None
        if any(isinstance(v, sp.AccumBounds) for v in L if v is not None) or (
                any(_finite(v) for v in L) and not all(_finite(v) for v in L) and k == 0):
            # bounded but oscillating, or finite along one direction and infinite along another: not a pole
            return "essential", None
    return "essential", None


def _kind_text(kind, value):
    if kind == "regular":
        return T("point régulier : f est holomorphe en ce point")
    if kind == "removable":
        return T("singularité apparente (effaçable) : f se prolonge par %(v)s", v=txt(value))
    if kind == "pole":
        return T("pôle simple") if value == 1 else T("pôle d'ordre %(k)s", k=value)
    if kind == "essential":
        return T("singularité essentielle")
    return T("point de branchement : ce n'est pas une singularité isolée")


def _kind_latex(kind, value):
    if kind == "removable":
        return rf"\text{{{T('singularité apparente, prolongement')}}}\ {tex(value)}"
    return rf"\text{{{_kind_text(kind, value)}}}"


# ------------------------------------------------------------------ Laurent series and residues

def _laurent_outer(f, a, order=6):
    """Laurent series of f on 0 < |z − a| < ∞ by w = 1/(z − a), valid when a is the only finite singular point.
    Returns {power: coefficient} or None."""
    w = Symbol("w")
    try:
        s = sp.series(f.subs(_Z, a + 1 / w), w, 0, order).removeO()
    except Exception:
        return None
    if any(fn.has(w) for fn in s.atoms(sp.Function)):
        return None
    s = sp.expand(s)
    coeffs = {}
    for term in sp.Add.make_args(s):
        c, e = term.as_coeff_exponent(w)
        if c.has(w) or not e.is_integer:
            return None
        coeffs[-int(e)] = coeffs.get(-int(e), 0) + c
    return coeffs


_EXACT = [False]        # whether the last _laurent_at series was exact (no remainder)


def _laurent_at(f, a, kind, value, order=6):
    """Laurent series of f in a punctured disc around a, as {power: coefficient}, or None; for an essential
    singularity, only when a is f's only finite singular point."""
    if kind in ("regular", "removable", "pole"):
        k = value if kind == "pole" else 0
        try:
            full = sp.series(f, _Z, a, order)
        except Exception:
            return None
        s = full.removeO()
        _EXACT[0] = not full.has(sp.Order)
        u = Symbol("u")
        s = sp.expand(s.subs(_Z, a + u))
        coeffs = {}
        for term in sp.Add.make_args(s):
            c, e = term.as_coeff_exponent(u)
            if c.has(u):
                return None
            coeffs[int(e)] = coeffs.get(int(e), 0) + sp.simplify(c)
        return coeffs if coeffs or k == 0 else None
    if kind == "essential":
        _EXACT[0] = False
        others = [p for p in _candidates(f) if sp.simplify(p - a) != 0]
        if others:
            return None
        return _laurent_outer(f, a, order)
    return None


def residue(f, a, kind=None, value=None):
    """Residue of f at a, or None when it cannot be found exactly."""
    if kind is None:
        kind, value = classify(f, a)
    if kind in ("regular", "removable"):
        return sp.Integer(0)
    if kind == "pole":
        try:
            r = sp.residue(f, _Z, a)
            if not r.has(sp.residue):
                return sp.simplify(r)
        except Exception:
            pass
        k = value
        return sp.simplify(sp.limit(sp.diff(sp.together((_Z - a) ** k * f), _Z, k - 1), _Z, a) / sp.factorial(k - 1))
    if kind == "essential":
        c = _laurent_at(f, a, kind, value, order=8)
        if c is not None:
            return sp.simplify(c.get(-1, 0))
    return None


def _term(c, a, k, var=_Z):
    """(negative?, latex, text) of c (z − a)^k, without its sign."""
    neg = c.could_extract_minus_sign()
    c = -c if neg else c
    if a == 0:
        b_tex, b_txt = tex(var), txt(var)
    else:
        b_tex, b_txt = rf"\left({tex(var - a)}\right)", f"({txt(var - a)})"
    if k == 0:
        return neg, tex(c), txt(c) if not c.is_Add else f"({txt(c)})"
    p_tex = b_tex + (f"^{{{abs(k)}}}" if abs(k) != 1 else "")
    p_txt = b_txt + (f"^{abs(k)}" if abs(k) != 1 else "")
    cn, cd = sp.fraction(c)
    simple = c.is_Rational or (c.is_number and not c.is_Add)
    if k > 0:
        if c == 1:
            return neg, p_tex, p_txt
        if c.is_Rational and c.q != 1:
            return neg, rf"\frac{{{tex(cn)}}}{{{tex(cd)}}} {p_tex}", (f"{p_txt}/{c.q}" if c.p == 1 else f"{c.p} {p_txt}/{c.q}")
        return neg, (tex(c) if simple else rf"\left({tex(c)}\right)") + " " + p_tex, \
            (txt(c) if simple else f"({txt(c)})") + " " + p_txt
    if simple:
        den_tex = (tex(cd) + " " if cd != 1 else "") + p_tex
        den_txt = (txt(cd) + " " if cd != 1 else "") + p_txt
        return neg, rf"\frac{{{tex(cn)}}}{{{den_tex}}}", f"{txt(cn)}/({den_txt})" if cd != 1 else f"{txt(cn)}/{den_txt}"
    return neg, rf"\frac{{{tex(c)}}}{{{p_tex}}}", f"({txt(c)})/{p_txt}"


def _join(parts, head=False, tail=False):
    """Join (negative?, latex, text) terms with their signs."""
    lat, text = "", ""
    for i, (neg, lt, tt) in enumerate(parts):
        if i == 0 and not head:
            lat, text = ("-" if neg else "") + lt, ("-" if neg else "") + tt
        else:
            lat += (" - " if neg else " + ") + lt
            text += (" - " if neg else " + ") + tt
    if head:
        lat, text = r"\cdots" + lat, "…" + text
    if tail:
        lat += r" + \cdots"
        text += " + …"
    return lat or "0", text or "0"


def _series_latex(coeffs, a, var=_Z, tail=True, head=False, descending=False):
    """Σ c_k (z − a)^k by increasing powers (decreasing with descending), with « ⋯ + » before (an infinite principal
    part) or « + ⋯ » after."""
    ks = sorted((k for k in coeffs if coeffs[k] != 0), reverse=descending)
    return _join([_term(coeffs[k], a, k, var) for k in ks], head=head, tail=tail)


# ------------------------------------------------------------------ Laurent series of a rational function on an annulus

def _annulus(text):
    """« 1 < |z| < 2 », « 0 < |z - 1| < 1 », « |z| > 2 », « |z| < 1 » -> (centre, r1, r2), r2 may be oo."""
    t = text.strip().replace("≤", "<=").replace("≥", ">=")
    num = r"([^<>|=]+?)"
    m = re.fullmatch(num + r"\s*<=?\s*\|\s*z\s*(?:([+-])\s*([^|]+?))?\s*\|\s*<=?\s*" + num, t)
    if m:
        c = _centre(m.group(2), m.group(3))
        return c, parse_math(m.group(1)), parse_math(m.group(4))
    m = re.fullmatch(r"\|\s*z\s*(?:([+-])\s*([^|]+?))?\s*\|\s*(<=?|>=?)\s*" + num, t)
    if m:
        c = _centre(m.group(1), m.group(2))
        r = parse_math(m.group(4))
        return (c, sp.Integer(0), r) if m.group(3).startswith("<") else (c, r, sp.oo)
    return None


def _centre(sign, val):
    if not sign:
        return sp.Integer(0)
    v = parse_math(_ztext(val))
    return -v if sign == "+" else v


def _rational_laurent(f, c, r1, r2):
    """f rational: its Laurent series on r1 < |z − c| < r2, as a list of (term, sum, side) and the partial fractions."""
    num, den = sp.fraction(sp.together(f))
    if not (num.is_polynomial(_Z) and den.is_polynomial(_Z)):
        return None
    w = Symbol("w")
    g = sp.together(f.subs(_Z, w + c))
    poles = _isolated_zeros(sp.fraction(g)[1].subs(w, _Z))
    for p in poles:
        d = abs(sp.N(p))
        if sp.N(r1) + 1e-12 < d < sp.N(r2) - 1e-12:
            raise ParseError(T("La couronne contient un pôle de f (en %(p)s) : choisissez une couronne sans pôle.",
                               p=txt(sp.simplify(p + c))))
    parts = sp.apart(g, w, full=True).doit()
    pieces = []
    k_ = _N
    for term in sp.Add.make_args(sp.expand(parts)):
        if not term.has(w) or (term.is_polynomial(w)):
            pieces.append((term, term, "poly"))
            continue
        coef, rest = term.as_independent(w)
        base, e = rest.as_base_exp()
        if not (e.is_integer and e < 0):
            base, e = 1 / rest, sp.Integer(-1)
            if not base.is_polynomial(w) or sp.degree(base, w) != 1:
                return None
        m = -e
        lead = sp.Poly(base, w).coeff_monomial(w)
        p = -sp.Poly(base, w).coeff_monomial(1) / lead
        coef = coef / lead ** m
        if p == 0:
            pieces.append((term, term, "poly"))
            continue
        # coef / (w − p)^m
        if abs(sp.N(p)) <= sp.N(r1) + 1e-12:
            # |w| > |p|: (w − p)^(−m) = Σ C(m+k−1, k) p^k w^(−m−k)
            general = coef * sp.binomial(m + k_ - 1, k_) * p ** k_ * w ** (-m - k_)
            side = "outer"
        else:
            general = coef * (-1) ** m / p ** m * sp.binomial(m + k_ - 1, k_) * (w / p) ** k_
            side = "inner"
        pieces.append((term, sp.Sum(sp.simplify(general), (k_, 0, sp.oo)), side))
    return parts, pieces, w


# ------------------------------------------------------------------ contour integrals

_CIRCLE = [
    re.compile(r"^(?:le\s+)?(?:cercle\s+)?unit[eé]$|^(?:the\s+)?unit\s+circle$", re.I),
    re.compile(r"^(?:le\s+)?(?:cercle\s+)?(?:de\s+centre|centr[eé]\s+en)\s+(?P<c>.+?)\s+(?:et\s+)?de\s+rayon\s+(?P<r>.+)$", re.I),
    re.compile(r"^(?:the\s+)?(?:circle\s+)?(?:centered|centred|with\s+cent(?:er|re))\s+(?:at\s+)?(?P<c>.+?)\s*,?\s+(?:and\s+|with\s+)?"
               r"radius\s+(?P<r>.+)$", re.I),
    re.compile(r"^(?:le\s+|the\s+)?(?:cercle\s+|circle\s+|contour\s+)?(?:c\s*:\s*)?\|\s*z\s*(?:(?P<s>[+-])\s*(?P<v>[^|]+?))?\s*\|\s*=\s*(?P<r>.+)$",
               re.I),
    re.compile(r"^(?:le\s+|the\s+)?(?:cercle|circle)\s+(?:C\s*)?\(\s*(?P<c>[^,]+?)\s*,\s*(?P<r>[^,]+?)\s*\)$", re.I),
]


def _circle(text):
    t = re.sub(r"\s*,?\s*(?:dans\s+le\s+sens\s+(?:direct|trigonom[eé]trique|positif)|parcouru\s+une\s+fois|"
               r"counter-?clockwise|positively\s+oriented|once)\s*", " ", text.strip().rstrip("?.")).strip()
    for k, pat in enumerate(_CIRCLE):
        m = pat.match(t)
        if not m:
            continue
        if k == 0:
            return sp.Integer(0), sp.Integer(1)
        if k == 3:
            return _centre(m.group("s"), m.group("v")), parse_math(m.group("r"))
        return _point(m.group("c")), parse_math(m.group("r"))
    return None


def _contour(f, c, r, res, label_tex, label_txt):
    if not (r.is_number and r.is_positive):
        raise ParseError(T("Le rayon doit être un nombre positif."))
    pts = _candidates(f, (c, r))
    inside, rows, total = [], [], sp.Integer(0)
    for p in pts:
        d = sp.N(abs(p - c))
        if abs(d - sp.N(r)) < 1e-12:
            raise ParseError(T("f a une singularité sur le cercle (en %(p)s) : l'intégrale n'est pas définie.", p=txt(p)))
        if d < sp.N(r):
            kind, value = classify(f, p)
            if kind == "branch":
                raise ParseError(T("f a un point de branchement dans le disque : le théorème des résidus ne s'applique pas."))
            if kind == "regular":
                continue
            rz = residue(f, p, kind, value)
            if rz is None:
                raise ParseError(T("Résidu en %(p)s introuvable sous forme exacte.", p=txt(p)))
            inside.append((p, kind, value, rz))
            total += rz
    value = sp.simplify(2 * sp.pi * I * total)
    res.interpretation(label_tex, label_txt)
    res.add(T("Résultat"), item(latex=rf"\oint_{{|z{_minus(c)}| = {tex(r)}}} f(z)\,dz = {tex(value)}",
                                text=f"∮ f(z) dz = {txt(value)}"), primary=True)
    sing = [item(latex=rf"z = {tex(p)}\colon\ \text{{{_kind_text(kind, v)}}},\ \operatorname{{Res}} = {tex(rz)}",
                 text=f"z = {txt(p)}{colon()}{_kind_text(kind, v)}, Res = {txt(rz)}") for p, kind, v, rz in inside]
    res.add(T("Singularités dans le disque"), sing or note(T("Aucune : f est holomorphe sur un voisinage du disque.")))
    polynomial = sp.fraction(sp.together(f))[1].is_polynomial(_Z)
    outside = [p for p in pts if polynomial and sp.N(abs(p - c)) > sp.N(r) and classify(f, p)[0] != "regular"]
    if outside:
        res.add(T("Singularités hors du disque"), item(latex=r",\ ".join(f"z = {tex(p)}" for p in outside),
                                                       text=", ".join(f"z = {txt(p)}" for p in outside),
                                                       caption=T("elles ne comptent pas")))
    res.add(T("Théorème des résidus"), item(
        latex=rf"\oint_C f(z)\,dz = 2\pi i \sum \operatorname{{Res}} = 2\pi i \left({tex(total)}\right) = {tex(value)}",
        text=f"∮ f dz = 2πi Σ Res = 2πi ({txt(total)}) = {txt(value)}",
        caption=T("cercle parcouru une fois dans le sens direct")))
    return True


def _minus(c):
    if c == 0:
        return ""
    return f" - {tex(c)}" if not c.could_extract_minus_sign() else f" + {tex(-c)}"


# ------------------------------------------------------------------ holomorphy, Cauchy–Riemann, harmonic functions

def _uv(f):
    """u(x, y), v(x, y) with f(x + iy) = u + iv."""
    F = f.subs(_Z, _X + I * _Y)
    u, v = sp.expand_complex(F).as_real_imag()
    return sp.simplify(u), sp.simplify(v)


def _cauchy_riemann(u, v, res, primary_title, f=None):
    ux, uy, vx, vy = (sp.simplify(sp.diff(u, _X)), sp.simplify(sp.diff(u, _Y)), sp.simplify(sp.diff(v, _X)),
                      sp.simplify(sp.diff(v, _Y)))
    e1, e2 = sp.simplify(ux - vy), sp.simplify(uy + vx)
    rows = [item(latex=rf"\frac{{\partial u}}{{\partial x}} = {tex(ux)},\quad \frac{{\partial v}}{{\partial y}} = {tex(vy)}",
                 text=f"u_x = {txt(ux)}, v_y = {txt(vy)}"),
            item(latex=rf"\frac{{\partial u}}{{\partial y}} = {tex(uy)},\quad \frac{{\partial v}}{{\partial x}} = {tex(vx)}",
                 text=f"u_y = {txt(uy)}, v_x = {txt(vx)}")]
    if e1 == 0 and e2 == 0:
        deriv = sp.simplify((ux + I * vx).subs({_X: _Z, _Y: 0}))
        verdict = [note(T("Oui : les équations de Cauchy-Riemann sont vérifiées partout et les dérivées partielles sont "
                          "continues, donc f est holomorphe là où elle est définie.")),
                   item(latex=rf"f'(z) = \frac{{\partial u}}{{\partial x}} + i\,\frac{{\partial v}}{{\partial x}} = {tex(deriv)}",
                        text=f"f'(z) = {txt(deriv)}")]
        res.add(primary_title, verdict, primary=True)
        res.add(T("Équations de Cauchy-Riemann"), rows + [item(
            latex=r"\frac{\partial u}{\partial x} = \frac{\partial v}{\partial y},\quad \frac{\partial u}{\partial y} = -\frac{\partial v}{\partial x}",
            text="u_x = v_y, u_y = −v_x", caption=T("vérifiées"))])
        return True
    try:
        sol = sp.solve([e1, e2], [_X, _Y], dict=True)
    except Exception:
        sol = None
    where = None
    if sol:
        if all(len(s) == 2 for s in sol):
            pts = [s[_X] + I * s[_Y] for s in sol]
            where = T("f est dérivable au sens complexe seulement en %(p)s, un ensemble sans intérieur : elle n'est "
                      "holomorphe nulle part.", p=", ".join(f"z = {txt(sp.simplify(p))}" for p in pts))
        elif len(sol) == 1:
            s = sol[0]
            eqs = ", ".join(f"{k} = {txt(v_)}" for k, v_ in s.items())
            where = T("Les équations ne sont vérifiées que sur %(s)s, un ensemble sans intérieur : f n'est holomorphe "
                      "nulle part.", s=eqs)
    elif sol == []:
        where = T("Les équations de Cauchy-Riemann ne sont vérifiées en aucun point : f n'est dérivable au sens complexe "
                  "nulle part.")
    res.add(primary_title, note(T("Non.") + " " + (where or T("Les équations de Cauchy-Riemann ne sont pas vérifiées."))),
            primary=True)
    res.add(T("Équations de Cauchy-Riemann"), rows + [
        item(latex=rf"\frac{{\partial u}}{{\partial x}} - \frac{{\partial v}}{{\partial y}} = {tex(e1)},\quad "
                   rf"\frac{{\partial u}}{{\partial y}} + \frac{{\partial v}}{{\partial x}} = {tex(e2)}",
             text=f"u_x − v_y = {txt(e1)}, u_y + v_x = {txt(e2)}", caption=T("il faudrait 0 et 0"))])
    return True


def _harmonic_conjugate(u, res):
    lap = sp.simplify(sp.diff(u, _X, 2) + sp.diff(u, _Y, 2))
    res.add(T("Laplacien"), item(latex=rf"\Delta u = \frac{{\partial^2 u}}{{\partial x^2}} + \frac{{\partial^2 u}}{{\partial y^2}} = {tex(lap)}",
                                 text=f"Δu = {txt(lap)}"))
    if lap != 0:
        res.add(T("Conjuguée harmonique"), note(T("u n'est pas harmonique (Δu ≠ 0) : elle n'est la partie réelle d'aucune "
                                                  "fonction holomorphe.")), primary=True)
        return True
    ux, uy = sp.diff(u, _X), sp.diff(u, _Y)
    v0 = sp.integrate(ux, _Y)                       # ∂v/∂y = ∂u/∂x
    phi_p = sp.simplify(-uy - sp.diff(v0, _X))      # ∂v/∂x = −∂u/∂y
    if phi_p.has(_Y):
        raise ParseError(T("Calcul de la conjuguée harmonique impossible."))
    phi = sp.integrate(phi_p, _X)
    v = sp.simplify(v0 + phi)
    C = Symbol("C", real=True)
    f = sp.simplify(sp.expand((u + I * v).subs({_X: _Z, _Y: 0})))
    pod = res.add(T("Conjuguée harmonique"), item(latex=rf"v(x, y) = {tex(v)} + C", text=f"v(x, y) = {txt(v)} + C",
                                                  caption=T("C constante réelle")), primary=True)
    res.add(T("Fonction holomorphe"), item(latex=rf"f(z) = u + i v = {tex(f)} + iC", text=f"f(z) = {txt(f)} + iC"))
    steps = [st.Step(T("Comme f = u + iv doit être holomorphe, les équations de Cauchy-Riemann donnent "
                       r"\(\frac{\partial v}{\partial y} = \frac{\partial u}{\partial x}\) et "
                       r"\(\frac{\partial v}{\partial x} = -\frac{\partial u}{\partial y}\)."),
                     rf"\frac{{\partial v}}{{\partial y}} = {tex(ux)},\quad \frac{{\partial v}}{{\partial x}} = {tex(-uy)}"),
             st.Step(T("On intègre la première égalité par rapport à y, avec une constante φ(x) :"),
                     rf"v = {tex(v0)} + \varphi(x)"),
             st.Step(T("On dérive par rapport à x et on compare avec la seconde :"),
                     rf"\frac{{\partial v}}{{\partial x}} = {tex(sp.diff(v0, _X))} + \varphi'(x) = {tex(-uy)}"
                     rf"\ \Rightarrow\ \varphi'(x) = {tex(phi_p)}"),
             st.Step(T("Donc φ(x) = %(p)s + C, et :", p=r"\(" + tex(phi) + r"\)"), rf"v(x, y) = {tex(v)} + C"),
             st.Step(T("En faisant y = 0 et x = z (f est déterminée par ses valeurs sur l'axe réel) :"),
                     rf"f(z) = {tex(f)} + iC")]
    res.attach_steps(pod, lambda: steps)
    return True


# ------------------------------------------------------------------ the handler

def _ask(q, fr, en):
    return re.match(fr, q, re.I) or re.match(en, q, re.I)


def handle_complex_analysis(q, res):
    q = q.strip().rstrip("?").strip()
    low = q.lower().replace("’", "'")

    # ---- nature of a singularity, order of a pole
    m = _ask(q, r"^(?:la\s+|quelle\s+est\s+la\s+)?(?:nature|type)\s+(?:de\s+la\s+singularit[eé]|du\s+point\s+singulier|de\s+la\s+singularit[eé]\s+isol[eé]e)\s+"
                r"(?:de\s+)?(?P<f>.+?)\s+(?:en|au\s+point)\s+(?P<a>.+)$|"
                r"^(?:classer|classifier|d[eé]terminer\s+la\s+nature\s+de)\s+la\s+singularit[eé]\s+(?:de\s+)?(?P<f2>.+?)\s+(?:en|au\s+point)\s+(?P<a2>.+)$",
             r"^(?:the\s+|what\s+is\s+the\s+)?(?:type|nature|kind|classification)\s+of\s+(?:the\s+)?singularity\s+of\s+(?P<f>.+?)\s+at\s+(?P<a>.+)$|"
             r"^classify\s+the\s+singularity\s+of\s+(?P<f2>.+?)\s+at\s+(?P<a2>.+)$")
    mo = _ask(q, r"^(?:l')?ordre\s+du\s+p[oô]le\s+(?:de\s+)?(?P<f>.+?)\s+(?:en|au\s+point)\s+(?P<a>.+)$",
              r"^(?:the\s+)?order\s+of\s+the\s+pole\s+of\s+(?P<f>.+?)\s+at\s+(?P<a>.+)$")
    if m or mo:
        g = (m or mo).groupdict()
        ftext = g.get("f") or g.get("f2")
        f, a = _zexpr(ftext), _point(g.get("a") or g.get("a2"))
        kind, value = classify(f, a)
        res.interpretation(rf"\text{{{T('singularité de')}}}\ {_shown(ftext, f)}\ \text{{{T('en')}}}\ z = {tex(a)}",
                           f"{T('singularité de')} {ftext.strip()} {T('en')} z = {txt(a)}")
        if mo and kind != "pole":
            res.add(T("Ordre du pôle"), note(T("Ce point n'est pas un pôle : %(k)s.", k=_kind_text(kind, value))), primary=True)
        else:
            res.add(T("Ordre du pôle") if mo else T("Nature"), note(_kind_text(kind, value)[:1].upper() + _kind_text(kind, value)[1:] + "."),
                    primary=True)
        _singularity_details(f, a, kind, value, res)
        return True

    # ---- all singularities, poles and residues
    m = _ask(q, r"^(?:les\s+)?(?:singularit[eé]s|points\s+singuliers|p[oô]les\s+et\s+r[eé]sidus|r[eé]sidus)\s+(?:de\s+)?(?P<f>.+)$",
             r"^(?:the\s+|classify\s+the\s+|find\s+the\s+)?(?:singularities|singular\s+points|poles\s+and\s+residues|residues)\s+of\s+(?P<f>.+)$")
    if m and not re.search(r"\s(?:en|at|au\s+point)\s", m.group("f")) and not re.search(r"\bmod(?:ulo)?\b", m.group("f")):
        try:
            f = _zexpr(m.group("f"))
        except ParseError:
            return False
        if not f.has(_Z):
            return False
        pts = _candidates(f)
        rows = []
        for p in pts:
            kind, value = classify(f, p)
            if kind == "regular":
                continue
            rz = residue(f, p, kind, value) if kind != "branch" else None
            rows.append(item(latex=rf"z = {tex(p)}\colon\ \text{{{_kind_text(kind, value)}}}" +
                                   (rf",\ \operatorname{{Res}} = {tex(rz)}" if rz is not None else ""),
                             text=f"z = {txt(p)}{colon()}{_kind_text(kind, value)}" + (f", Res = {txt(rz)}" if rz is not None else "")))
        res.interpretation(rf"\text{{{T('singularités de')}}}\ {tex(f)}", f"{T('singularités de')} {txt(f)}")
        periodic = not sp.fraction(sp.together(f))[1].is_polynomial(_Z)
        res.add(T("Singularités"), rows or note(T("Aucune singularité : f est entière.")), primary=True)
        if periodic and rows:
            res.add(T("Remarque"), note(T("Les zéros du dénominateur forment une famille infinie : seuls les premiers sont listés.")))
        return True

    # ---- residue at an essential singularity (SymPy's residue() does not know them)
    m = _ask(q, r"^(?:le\s+)?r[eé]sidu\s+(?:de\s+)?(?P<f>.+?)\s+(?:en|au\s+point)\s+(?P<a>.+)$",
             r"^(?:the\s+)?residue\s+of\s+(?P<f>.+?)\s+at\s+(?P<a>.+)$")
    if m:
        try:
            f, a = _zexpr(m.group("f")), _point(m.group("a"))
        except ParseError:
            return False
        try:
            sp.residue(f, _Z, a)
            return False                      # handled with the poles in calculus
        except Exception:
            pass
        kind, value = classify(f, a)
        rz = residue(f, a, kind, value)
        if rz is None:
            return False
        res.interpretation(rf"\operatorname{{Res}}\left({tex(f)},\ {tex(a)}\right)", f"Res({txt(f)}, {txt(a)})")
        res.add(T("Résidu"), item(rz), primary=True)
        _singularity_details(f, a, kind, value, res)
        return True

    # ---- Laurent series: at a point, or on an annulus
    m = _ask(q, r"^(?:la\s+|le\s+)?(?:s[eé]rie|d[eé]veloppement(?:\s+en\s+s[eé]rie)?)\s+de\s+laurent\s+(?:de\s+)?(?P<f>.+?)\s+"
                r"(?:(?:en|au\s+voisinage\s+de|autour\s+de)\s+(?:z\s*=\s*)?(?P<a>[^<>|]+?)|(?:pour|sur|dans)\s+(?:la\s+couronne\s+|l'anneau\s+)?(?P<ann>.*\|.+))$",
             r"^(?:the\s+)?laurent\s+(?:series|expansion)\s+(?:of\s+)?(?P<f>.+?)\s+"
             r"(?:(?:at|about|around|near)\s+(?:z\s*=\s*)?(?P<a>[^<>|]+?)|(?:for|on|in|valid\s+for)\s+(?:the\s+annulus\s+)?(?P<ann>.*\|.+))$")
    if m:
        f = _zexpr(m.group("f"))
        if m.group("ann"):
            ann = _annulus(m.group("ann"))
            if ann is None:
                raise ParseError(T("Couronne non comprise : écrivez par ex. « 1 < |z| < 2 »."))
            return _laurent_annulus(f, *ann, res)
        a = _point(m.group("a"))
        kind, value = classify(f, a)
        coeffs = _laurent_at(f, a, kind, value, order=7)
        if coeffs is None:
            return False
        res.interpretation(rf"\text{{{T('série de Laurent de')}}}\ {tex(f)}\ \text{{{T('en')}}}\ z = {tex(a)}",
                           f"{T('série de Laurent de')} {txt(f)} {T('en')} z = {txt(a)}")
        lat, text = _series_latex(coeffs, a, tail=not _EXACT[0] and kind != "essential", head=kind == "essential")
        res.add(T("Série de Laurent"), item(latex=f"f(z) = {lat}", text=f"f(z) = {text}"), primary=True)
        principal = {k: c for k, c in coeffs.items() if k < 0}
        if principal:
            pl, pt = _series_latex(principal, a, tail=False, head=kind == "essential")
            res.add(T("Partie principale"), item(latex=pl, text=pt))
        res.add(T("Résidu"), item(latex=rf"\operatorname{{Res}}(f, {tex(a)}) = c_{{-1}} = {tex(coeffs.get(-1, 0))}",
                                  text=f"Res = {txt(coeffs.get(-1, 0))}"))
        res.add(T("Nature"), note(_kind_text(kind, value)[:1].upper() + _kind_text(kind, value)[1:] + "."))
        res.pod(T("Sur l'axe réel"), lambda: _real_axis_plot(f, a, coeffs))
        return True

    # ---- contour integral by the residue theorem
    m = _ask(q, r"^(?:l')?int[eé]grale\s+(?:curviligne\s+|de\s+contour\s+)?(?:de\s+)?(?P<f>.+?)\s+(?:sur|le\s+long\s+(?:de|du)|autour\s+(?:de|du))\s+"
                r"(?P<c>(?:le\s+)?(?:cercle|contour|\|).*)$|^∮\s*(?P<f2>.+?)\s+(?:sur|le\s+long\s+(?:de|du))\s+(?P<c2>.+)$",
             r"^(?:the\s+)?(?:contour\s+|complex\s+|line\s+)?integral\s+(?:of\s+)?(?P<f>.+?)\s+(?:over|around|along|on)\s+"
             r"(?P<c>(?:the\s+)?(?:unit\s+circle|circle|contour|\|).*)$|^∮\s*(?P<f2>.+?)\s+(?:over|around|along|on)\s+(?P<c2>.+)$")
    if m:
        g = m.groupdict()
        ftext = re.sub(r"\s*,?\s*d\s*z\s*$", "", g.get("f") or g.get("f2"))
        circle = _circle(g.get("c") or g.get("c2"))
        if circle is None:
            return False
        try:
            f = _zexpr(ftext)
        except ParseError:
            return False
        c, r = circle
        return _contour(f, c, r, res, rf"\oint_{{|z{_minus(c)}| = {tex(r)}}} {tex(f)}\,dz",
                        f"∮ {txt(f)} dz, |z{' - ' + txt(c) if c != 0 else ''}| = {txt(r)}")

    # ---- holomorphy of f(z)
    m = _ask(q, r"^(?:est-ce\s+que\s+)?(?:la\s+fonction\s+)?(?P<f>.+?)\s+(?:est[- ]elle|est)\s+(?:holomorphe|analytique|d[eé]rivable\s+au\s+sens\s+complexe|"
                r"[mC]-d[eé]rivable)(?:\s+sur\s+C)?$|^(?:holomorphie|analyticit[eé])\s+de\s+(?P<f2>.+)$|"
                r"^(?:o[uù]\s+)?(?P<f3>.+?)\s+est[- ]elle\s+d[eé]rivable\s+au\s+sens\s+complexe$",
             r"^is\s+(?:the\s+function\s+)?(?P<f>.+?)\s+(?:analytic|holomorphic|complex[- ]differentiable|entire)(?:\s+(?:on|in)\s+C)?$|"
             r"^(?:where\s+is\s+)(?P<f2>.+?)\s+(?:analytic|holomorphic|complex[- ]differentiable)$|^(?:analyticity|holomorphy)\s+of\s+(?P<f3>.+)$")
    if m:
        g = m.groupdict()
        ftext = g.get("f") or g.get("f2") or g.get("f3")
        if re.search(r"\bu\s*=|\bv\s*=", ftext):
            return False
        try:
            f = _zexpr(ftext)
        except ParseError:
            return False
        if not f.has(_Z):
            return False
        u, v = _uv(f)
        res.interpretation(rf"f(z) = {tex(f)}", f"f(z) = {txt(f)}")
        res.add(T("Parties réelle et imaginaire"), [item(latex=rf"u(x, y) = {tex(u)}", text=f"u = {txt(u)}"),
                                                     item(latex=rf"v(x, y) = {tex(v)}", text=f"v = {txt(v)}",
                                                          caption=T("avec z = x + iy"))])
        return _cauchy_riemann(u, v, res, T("Holomorphe ?"), f)

    # ---- Cauchy–Riemann for a given u, v
    m = _ask(q, r"^(?:les\s+)?(?:conditions|[eé]quations|relations)\s+de\s+cauchy[- ]riemann\s+(?:pour|avec)\s+(?P<uv>.+)$|"
                r"^v[eé]rifier\s+(?:les\s+(?:conditions|[eé]quations)\s+de\s+)?cauchy[- ]riemann\s+(?:pour|avec)\s+(?P<uv2>.+)$",
             r"^(?:the\s+)?cauchy[- ]riemann\s+(?:equations|conditions)\s+(?:for|with)\s+(?P<uv>.+)$|"
             r"^(?:check|verify)\s+(?:the\s+)?cauchy[- ]riemann\s+(?:equations\s+)?(?:for|with)\s+(?P<uv2>.+)$")
    if m:
        uv = m.group("uv") or m.group("uv2")
        mu = re.search(r"\bu\s*(?:\(\s*x\s*,\s*y\s*\))?\s*=\s*(.+?)\s*(?:,|;|\bet\b|\band\b)\s*v\s*(?:\(\s*x\s*,\s*y\s*\))?\s*=\s*(.+)$", uv)
        if not mu:
            raise ParseError(T("Donnez u et v, par ex. « u = x^2 - y^2, v = 2xy »."))
        u, v = _xy(mu.group(1)), _xy(mu.group(2))
        res.interpretation(rf"u(x, y) = {tex(u)},\quad v(x, y) = {tex(v)}", f"u = {txt(u)}, v = {txt(v)}")
        return _cauchy_riemann(u, v, res, T("Cauchy-Riemann vérifiées ?"))

    # ---- harmonic function, harmonic conjugate
    m = _ask(q, r"^(?:la\s+|une\s+)?(?:fonction\s+)?(?:harmonique\s+)?conjugu[eé]e\s+(?:harmonique\s+)?(?:de\s+)?(?P<u>.+)$|"
                r"^(?P<h>.+?)\s+est[- ]elle\s+harmonique$",
             r"^(?:the\s+|a\s+)?harmonic\s+conjugate\s+(?:of\s+)?(?P<u>.+)$|^is\s+(?P<h>.+?)\s+harmonic$")
    if m:
        text = m.group("u") or m.group("h")
        u = _xy(re.sub(r"^u\s*(?:\(\s*x\s*,\s*y\s*\))?\s*=\s*", "", text.strip()))
        res.interpretation(rf"u(x, y) = {tex(u)}", f"u = {txt(u)}")
        if m.group("h"):
            lap = sp.simplify(sp.diff(u, _X, 2) + sp.diff(u, _Y, 2))
            res.add(T("Harmonique ?"), note(T("Oui : Δu = 0.") if lap == 0 else T("Non : Δu = %(l)s ≠ 0.", l=txt(lap))), primary=True)
            res.add(T("Laplacien"), item(latex=rf"\Delta u = {tex(lap)}", text=f"Δu = {txt(lap)}"))
            return True
        return _harmonic_conjugate(u, res)

    # ---- real and imaginary parts of f(z)
    m = _ask(q, r"^(?:les\s+)?parties?\s+r[eé]elle\s+et\s+(?:partie\s+)?imaginaire\s+(?:de\s+)?(?P<f>.+)$|"
                r"^(?:la\s+)?partie\s+(?P<which>r[eé]elle|imaginaire)\s+(?:de\s+)?(?P<f2>.+)$",
             r"^(?:the\s+)?real\s+and\s+imaginary\s+parts?\s+of\s+(?P<f>.+)$|^(?:the\s+)?(?P<which>real|imaginary)\s+part\s+of\s+(?P<f2>.+)$")
    if m:
        ftext = m.group("f") or m.group("f2")
        try:
            f = parse_math(_ztext(re.sub(r"^[fgh]\s*\(\s*z\s*\)\s*=\s*", "", ftext.strip())))
        except ParseError:
            return False
        if not isinstance(f, sp.Expr) or f.free_symbols != {_Z}:
            return False
        u, v = _uv(f)
        res.interpretation(rf"f(z) = {tex(f)},\quad z = x + iy", f"f(z) = {txt(f)}, z = x + iy")
        which = (m.group("which") or "").lower()
        ru = item(latex=rf"\operatorname{{Re}} f = {tex(u)}", text=f"Re f = {txt(u)}")
        rv = item(latex=rf"\operatorname{{Im}} f = {tex(v)}", text=f"Im f = {txt(v)}")
        if which.startswith(("r", "R")):
            res.add(T("Partie réelle"), ru, primary=True)
            res.add(T("Partie imaginaire"), rv)
        elif which:
            res.add(T("Partie imaginaire"), rv, primary=True)
            res.add(T("Partie réelle"), ru)
        else:
            res.add(T("Parties réelle et imaginaire"), [ru, rv], primary=True)
        res.add(T("Méthode"), note(T("On remplace z par x + iy (x, y réels) et on sépare les termes réels des termes en i.")))
        return True

    # ---- principal value: Log, square root, power
    m = _ask(q, r"^(?:la\s+)?(?:valeur|d[eé]termination)\s+principale\s+(?:de\s+|du\s+|d')?(?P<e>.+)$",
             r"^(?:the\s+)?principal\s+(?:value|branch|determination)\s+of\s+(?P<e>.+)$")
    if m:
        etext = _ztext(re.sub(r"^(?:logarithme|log(?:arithm)?)\s+(?:de\s+|of\s+)?", "log ", m.group("e")))
        e = parse_math(etext)
        if not getattr(e, "is_number", False):
            return False
        v = sp.simplify(sp.expand_complex(e))
        shown = parse_display(etext)
        res.interpretation(rf"\text{{{T('valeur principale de')}}}\ {tex(shown)}", f"{T('valeur principale de')} {etext}")
        res.add(T("Valeur principale"), eq_item(shown, v), primary=True)
        res.add(T("Convention"), note(T("Détermination principale : argument dans ]−π, π], Log z = ln|z| + i Arg z, "
                                        "z^a = e^(a Log z).")))
        return True
    return False


def _real_axis_plot(f, a, coeffs):
    """f and its truncated Laurent series for real z near a real point a, when f is real there. The window
    reaches past the nearest other singularity, where the series stops converging."""
    if not a.is_real or f.has(I) or f.free_symbols != {_Z}:
        return None
    x = Symbol("x", real=True)
    g = f.subs(_Z, x)
    others = [abs(complex(sp.N(p)) - float(a)) for p in _candidates(f) if p != a]
    R = min(others, default=None)
    half = 3.0 if not R else min(3.0, max(1.5 * R, 0.5))
    partial = sum(c * (x - a) ** k for k, c in coeffs.items())
    c = float(a)
    out = plotting.line_plot(x, [(rf"f(x) = {tex(g)}", g),
                                 (T(r"\text{série de Laurent tronquée}"), partial)], xrange=(c - half, c + half))
    if out is None or not R:
        return out
    r = txt(sp.Integer(round(R))) if abs(R - round(R)) < 1e-12 else f"{R:.3g}"
    disc = f"|z − {txt(a)}|" if a != 0 else "|z|"
    return {"items": [note(T("La série converge pour 0 < %(d)s < %(r)s : au-delà, la somme tronquée s'écarte de f.",
                             d=disc, r=r))], "plot": out}


def _shown(text, f):
    """LaTeX of f as typed (unevaluated), else of f."""
    try:
        e = parse_display(_ztext(re.sub(r"^[fgh]\s*\(\s*z\s*\)\s*=\s*", "", text.strip())))
        return tex(e) if isinstance(e, sp.Expr) else tex(f)
    except Exception:
        return tex(f)


def _xy(text):
    e = parse_math(_ztext(text))
    if not isinstance(e, sp.Expr):
        raise ParseError(T("Une expression en x et y est attendue."))
    return e.subs({Symbol("x"): _X, Symbol("y"): _Y})


def _singularity_details(f, a, kind, value, res):
    if kind == "branch":
        res.add(T("Explication"), note(T("Un logarithme ou une racine s'annule en ce point : f n'est holomorphe sur aucun "
                                         "disque épointé autour, il faut une coupure.")))
        return
    coeffs = _laurent_at(f, a, kind, value, order=6)
    if coeffs:
        lat, text = _series_latex(coeffs, a, tail=not _EXACT[0] and kind != "essential", head=kind == "essential")
        res.add(T("Série de Laurent"), item(latex=f"f(z) = {lat}", text=f"f(z) = {text}"))
    if kind == "pole":
        k = value
        c = sp.simplify(sp.limit(sp.together((_Z - a) ** k * f), _Z, a))
        res.add(T("Justification"), item(latex=rf"\lim_{{z \to {tex(a)}}} (z{_minus(a)})^{{{k}}} f(z) = {tex(c)} \neq 0",
                                         text=f"lim (z − a)^{k} f(z) = {txt(c)} ≠ 0",
                                         caption=T("l'ordre est le plus petit k qui rend cette limite finie")))
        rz = residue(f, a, kind, value)
        if rz is not None:
            res.add(T("Résidu"), item(latex=rf"\operatorname{{Res}}(f, {tex(a)}) = {tex(rz)}", text=f"Res = {txt(rz)}"))
    elif kind == "removable":
        res.add(T("Justification"), item(latex=rf"\lim_{{z \to {tex(a)}}} f(z) = {tex(value)}",
                                         text=f"lim f(z) = {txt(value)}", caption=T("limite finie : la singularité s'efface")))
    elif kind == "essential":
        res.add(T("Justification"), note(T("Aucune puissance (z − a)^k ne rend f bornée près de a : la partie principale "
                                           "de la série de Laurent a une infinité de termes.")))
        rz = residue(f, a, kind, value)
        if rz is not None:
            res.add(T("Résidu"), item(latex=rf"\operatorname{{Res}}(f, {tex(a)}) = c_{{-1}} = {tex(rz)}", text=f"Res = {txt(rz)}"))


def _laurent_annulus(f, c, r1, r2, res):
    out = _rational_laurent(f, c, r1, r2)
    if out is None:
        raise ParseError(T("Développement sur une couronne : seulement pour une fraction rationnelle."))
    parts, pieces, w = out
    zc = _Z - c
    ann_tex = rf"|z{_minus(c)}| > {tex(r1)}" if r2 == sp.oo else rf"{tex(r1)} < |z{_minus(c)}| < {tex(r2)}"
    ann_txt = ann_tex.replace(r"\infty", "∞")
    res.interpretation(rf"\text{{{T('série de Laurent de')}}}\ {tex(f)}\ \text{{{T('pour')}}}\ {ann_tex}",
                       f"{T('série de Laurent de')} {txt(f)}, {ann_txt}")
    u = Symbol("u")
    lat_terms, txt_terms, coeffs = [], [], {}

    def collect(e):
        for t_ in sp.Add.make_args(sp.expand(e.subs(w, u))):
            c_, k = t_.as_coeff_exponent(u)
            coeffs[int(k)] = coeffs.get(int(k), 0) + c_

    shown = []
    for term, s, side in sorted(pieces, key=lambda p_: p_[2] != "poly"):
        if side == "poly":
            e = term.subs(w, zc)
            shown.append((e.could_extract_minus_sign(), tex(-e if e.could_extract_minus_sign() else e),
                          txt(-e if e.could_extract_minus_sign() else e)))
            collect(term)
            continue
        g = sp.simplify(s.function.subs(w, zc))
        neg = g.could_extract_minus_sign()
        g = -g if neg else g
        shown.append((neg, rf"\sum_{{n=0}}^{{\infty}} {paren(g) if g.is_Add else tex(g)}", f"Σ_(n≥0) {txt(g)}"))
        for j in range(0, 4):
            collect(s.function.subs(_N, j))
    lat, text = _join(shown)
    res.add(T("Série de Laurent"), item(latex=f"f(z) = {lat}", text=f"f(z) = {text}"), primary=True)
    sides = {side for _, _, side in pieces}
    fl, ft = _series_latex({k: sp.simplify(v_) for k, v_ in coeffs.items()}, c, head="outer" in sides and "inner" in sides,
                           tail=True, descending="inner" not in sides)
    res.add(T("Premiers termes"), item(latex=fl, text=ft, caption=T("les premiers termes de chaque somme")))
    res.add(T("Décomposition en éléments simples"), item(latex=f"f(z) = {tex(parts.subs(w, zc))}", text=f"f(z) = {txt(parts.subs(w, zc))}"))
    expl = []
    for term, s, side in pieces:
        if side == "poly":
            continue
        e = term.subs(w, zc)
        expl.append(item(latex=tex(e), text=txt(e),
                         caption=T("pôle à l'intérieur du petit cercle : puissances négatives") if side == "outer" else
                         T("pôle hors du grand cercle : série entière")))
    res.add(T("Méthode"), expl + [note(T("Pour |u| < 1 : 1/(1 − u) = Σ uⁿ ; on l'applique avec u = z/p quand |z| < |p|, "
                                         "avec u = p/z quand |z| > |p|."))])
    return True
