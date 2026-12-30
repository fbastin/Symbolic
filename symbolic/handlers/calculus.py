"""Calculus: derivatives, integrals, limits, sums and series, convergence, Taylor expansions, areas and volumes,
equivalents.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import Derivative, Integral, Limit, Product, S, Sum, Symbol, oo

from .. import plotting
from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, pick_var, split_relation, split_top
from .common import (_bounds, _cmd, colon, eq_item, extract_range, _function_text, _INTEG, is_simple_number, item, note,
                     num_str, _number_list, OF, _one_var, parse_display, _point, _SERIES, tex, time_limit, Timeout, txt)
from .generic import alternate_forms, handle_generic
from .linear_algebra import handle_linear_algebra_more
from .multivariable import _limit2


# ------------------------------------------------------------------ calculus commands

_DERIV = (r"(?P<ord>second|seconde|2nd|third|troisi[eè]me|3rd)?\s*(?:partial\s+)?"
          r"(?:derivative|d[eé]riv[eé]e(?:\s+(?P<ord2>seconde|troisi[eè]me|partielle))?|differentiate|"
          r"diff[eé]rentier|d[eé]river|d[eé]rive)")


def _order(word):
    if not word:
        return 1
    word = word.lower()
    if word.startswith(("second", "2")):
        return 2
    if word.startswith(("third", "troisi", "3")):
        return 3
    return 1


def handle_derivative(q, res):
    m = _cmd(q, _DERIV)
    n, var_name = 1, None
    if m:
        n = max(_order(m.group("ord")), _order(m.group("ord2")))
        rest = m.group(m.lastindex)
    else:
        m = re.match(r"^d\^?(\d{1,3})?\s*/\s*d([a-z])\^?\d{0,3}\s*(.+)$", q)
        if not m:
            return False
        n, var_name, rest = int(m.group(1) or 1), m.group(2), m.group(3)
    at = None
    ma = re.match(r"^(.+?)\s+(?:at|en(?!\s+fonction)|au\s+point)\s+(?:([a-z])\s*=\s*)?(.+)$", rest, re.I)
    if ma:
        rest, at = ma.group(1), ma.group(3)
        var_name = ma.group(2) or var_name
    mw = re.match(r"^(.+?)\s+(?:with\s+respect\s+to|wrt|par\s+rapport\s+[aà]|selon|en\s+fonction\s+de)\s+([a-z])$",
                  rest, re.I)
    if mw:
        rest, var_name = mw.group(1), mw.group(2)
    f = parse_math(rest)
    if not isinstance(f, sp.Expr):
        raise ParseError(T("Une seule expression est attendue, pas une liste de valeurs séparées par des virgules."))
    x = Symbol(var_name) if var_name else pick_var(f)
    shown = parse_display(rest)
    D = Derivative(shown, (x, n))
    op_tex = rf"\frac{{d}}{{d{tex(x)}}}" if n == 1 else rf"\frac{{d^{{{n}}}}}{{d{tex(x)}^{{{n}}}}}"
    d_tex = rf"{op_tex}\left({tex(shown)}\right)" if shown.is_Add or shown.is_Mul else f"{op_tex} {tex(shown)}"
    res.interpretation(d_tex, rest)
    holder = {}

    def compute():
        if f.has(sp.Abs, sp.sign):          # |x|' = sign(x) for a real variable
            xr = Symbol(x.name, real=True)
            d = sp.diff(f.subs(x, xr), xr, n).subs(xr, x)
        elif n > 3:                         # one order at a time, expanded: SymPy's diff(tan(x), x, 20) takes 100 s
            d = f
            for _ in range(n):
                d = sp.expand(sp.diff(d, x))
        else:
            d = sp.diff(f, x, n)
        try:
            with time_limit(3):
                ds = sp.simplify(d)
                if sp.count_ops(ds) <= sp.count_ops(d):
                    d = ds
        except Timeout:
            pass
        holder["d"] = d
        op = f"d/d{x}" if n == 1 else f"d^{n}/d{x}^{n}"
        return item(latex=f"{d_tex} = {tex(d)}", text=f"{op} {txt(f)} = {txt(d)}")

    pod = res.pod(T("Dérivée"), compute, budget=8, primary=True)
    if "d" not in holder:
        return True
    d = holder["d"]
    if n <= 6:                 # twenty orders written out one by one are no help, and take the whole time budget
        res.attach_steps(pod, lambda: st.derivative_steps(f, x, n, target=d))
    if at is not None:
        a = parse_math(at)
        def value_at():
            v = sp.simplify(d.subs(x, a))
            name = "f" + "'" * n if n <= 3 else f"f^({n})"
            approx_ = "" if v.is_Rational or not v.is_number else f" ≈ {sp.N(v, 12)}"
            return item(latex=f"{tex(sp.Subs(D, x, a))} = {tex(v)}" + (rf" \approx {tex(sp.N(v, 12))}" if approx_ else ""),
                        text=f"{name}({txt(a)}) = {txt(v)}{approx_}")
        res.pod(T("Valeur en %(x)s = %(a)s", x=x, a=txt(a)), value_at)
    res.pod(T("Formes alternatives"), lambda: alternate_forms(d, x))
    if d.free_symbols <= {x}:
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f), (tex(sp.Symbol("f'")) if n == 1 else f"f^{{({n})}}", d)]))
    return True


def handle_integral(q, res):
    m = _cmd(q, _INTEG)
    if not m:
        return False
    rest = re.sub(r"\s+(?:par\s+parties|by\s+parts|par\s+(?:un\s+)?changement\s+de\s+variables?|by\s+substitution|"
                  r"using\s+(?:integration\s+by\s+parts|substitution))$", "", m.group(1).strip(), flags=re.I)
    lo = hi = var_name = None
    ml = re.match(r"^_\{?([^\s{}^]+)\}?\s*\^\{?([^\s{}]+)\}?\s*(.+)$", rest)
    # "de 0 à pi de f(x) dx" / "from 0 to 1 of f": bounds before the integrand
    mb = re.match(r"^(?:(?:from|de|entre|between)\s+)?(\S+)\s+(?:to|à|a|and|et)\s+(\S+)\s+(?:of|de|du|d')\s*(.+)$",
                  rest, re.I)
    if ml:
        lo, hi, rest = ml.group(1), ml.group(2), ml.group(3)
    elif mb:
        lo, hi, rest = mb.group(1), mb.group(2), mb.group(3)
    else:
        rest, var_name, lo, hi = extract_range(rest)
    mw = re.match(r"^(.+?)\s+(?:with\s+respect\s+to|wrt|par\s+rapport\s+[aà]|selon)\s+([a-z])$", rest, re.I)
    if mw:
        rest, var_name = mw.group(1), mw.group(2)
    md = re.match(r"^(.*?)\s*(?<![A-Za-z])d([a-z])\s*$", rest)
    if md and md.group(1).strip():
        rest, var_name = md.group(1).strip(), var_name or md.group(2)
    rest = rest.strip().rstrip(",")
    f = parse_math(rest)
    x = Symbol(var_name) if var_name else pick_var(f)
    fd = parse_display(rest)
    definite = lo is not None
    if definite:
        a, b = parse_math(lo), parse_math(hi)
        J = Integral(fd, (x, a, b))
    else:
        J = Integral(fd, x)
    res.interpretation(tex(J), txt(J))
    holder = {}
    if definite and res.numeric:
        res.pod(T("Approximation numérique"), lambda: item(latex=rf"{tex(J)} \approx {tex(Integral(f, (x, a, b)).evalf(15))}",
                                                         text=f"≈ {Integral(f, (x, a, b)).evalf(15)}"),
                budget=10, primary=True)

    def compute():
        if definite:
            v = sp.integrate(f, (x, a, b))
            if v.has(Integral):
                v = Integral(f, (x, a, b)).evalf(20)
            else:
                v = sp.simplify(v)
            holder["v"] = v
            return eq_item(J, v)
        F = sp.integrate(f, x)
        if F.has(Integral):
            return None
        Fs = sp.simplify(F)
        if sp.count_ops(Fs) < sp.count_ops(F):
            F = Fs
        holder["F"] = F
        return item(latex=f"{tex(J)} = {tex(F)} + C", text=f"∫ {txt(f)} d{x} = {txt(F)} + C")

    ok = res.pod(T("Résultat"), compute, budget=12, primary=not res.numeric)
    if definite:
        res.attach_steps(ok, lambda: st.integral_steps(f, x, a, b), budget=6)
    else:
        res.attach_steps(ok, lambda: st.integral_steps(f, x, target=holder.get("F")), budget=6)
    if definite and not ok:
        # numerical fallback
        res.pod(T("Approximation numérique"), lambda: eq_item(J, Integral(f, (x, a, b)).evalf(15)), budget=8,
                primary=True)
    if definite:
        v = holder.get("v")
        if v is not None and v.is_number and not v.is_Float and not is_simple_number(v):
            res.pod(T("Approximation décimale"), lambda: item(latex=r"\approx " + tex(sp.N(v, 30)), text=f"≈ {sp.N(v, 30)}"))

        def area():
            if not f.free_symbols <= {x}:
                return None
            fa, fb = float(a) if a.is_finite else None, float(b) if b.is_finite else None
            if fa is None and fb is None:
                xr = (-8, 8)
            elif fa is None:
                xr = (fb - 10, fb + 2)
            elif fb is None:
                xr = (fa - 2, fa + 10)
            else:
                pad = 0.25 * (fb - fa) or 1
                xr = (min(fa, fb) - pad, max(fa, fb) + pad)
            fill = (fa if fa is not None else xr[0], fb if fb is not None else xr[1])
            return plotting.line_plot(x, [(tex(f), f)], xrange=xr, fill=fill)

        res.pod(T("Interprétation graphique"), area)
        res.pod(T("Primitive"), lambda: (lambda F: None if F.has(Integral) else
                                      item(latex=f"{tex(Integral(fd, x))} = {tex(F)} + C",
                                           text=f"{txt(F)} + C"))(sp.integrate(f, x)), budget=5)
    else:
        F = holder.get("F")
        if F is not None:
            res.pod(T("Formes alternatives"), lambda: alternate_forms(F, x))
            if F.free_symbols <= {x}:
                res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f), ("F(" + tex(x) + ")", F)]))
    return True


_LIM = r"(?:limite|limit|lim)(?![A-Za-zÀ-ÿ])"
_ARROW = r"(?:->|→|=>|\btends?\s+(?:to|towards)\b|\bapproaches\b|\bgoes\s+to\b|\btend\s+vers\b|\btendant\s+vers\b|\bto\b)"


def _parse_point(p):
    p = p.strip().replace("^", "")
    p = re.sub(r"^(?:moins|minus|negative)\s+(?:l['’]\s*)?(?:infini(?:ty|e)?|∞)$", "-oo", p, flags=re.I)
    p = re.sub(r"^(?:(?:plus|positive)\s+)?(?:l['’]\s*)?(?:infini(?:ty|e)?|∞)$", "oo", p, flags=re.I)
    direction = None
    if re.search(r".[+-]$", p) and not re.fullmatch(r"[+-]?\s*(?:oo|∞|inf\w*)", p):
        direction, p = p[-1], p[:-1]
    p = p.replace("∞", "oo")
    p = re.sub(r"\b(?:infinity|infini|inf)\b", "oo", p)
    return parse_math(p), direction


def handle_limit(q, res):
    if not re.match(rf"^{_LIM}", q, re.I):
        return False
    m2 = re.match(rf"^{_LIM}{OF}(.+?)\s*(?:,|\bas\b|\bwhen\b|\bquand\b|\blorsque\b|\bfor\b|\bpour\b|\ben\b)?\s*"
                  rf"\(\s*([a-z])\s*,\s*([a-z])\s*\)\s*{_ARROW}\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*\)\s*$", q, re.I)
    if m2:
        return _limit2(parse_math(m2.group(1)), Symbol(m2.group(2)), Symbol(m2.group(3)),
                       parse_math(m2.group(4)), parse_math(m2.group(5)), res)
    m = re.match(rf"^{_LIM}\s*_?\{{?\s*([a-z])\s*{_ARROW}\s*([^\s}}]+)\s*\}}?\s*(?:of\s+|de\s+|,\s*)?(.+)$", q, re.I)
    if m:
        var_name, pt, body = m.group(1), m.group(2), m.group(3)
    else:
        m = re.match(rf"^{_LIM}{OF}(.+?)\s*(?:,|\bas\b|\bwhen\b|\bquand\b|\blorsque\b|\bfor\b|\bpour\b|\ben\b)?\s*"
                     rf"\b([a-z])\s*{_ARROW}\s*(.+)$", q, re.I)
        if m:
            body, var_name, pt = m.group(1), m.group(2), m.group(3)
        else:
            m = re.match(rf"^{_LIM}{OF}(.+?)\s+(?:at|en|in)\s+(.+)$", q, re.I)
            ms = re.match(rf"^{_LIM}\s+(?:de\s+la\s+suite|of\s+the\s+sequence)\s+(?:[a-z]_?\{{?n\}}?\s*=\s*|"
                          rf"[a-z]\s*\(\s*n\s*\)\s*=\s*)?(.+)$", q, re.I)
            if not m and ms:
                m, seq_body = None, ms.group(1)
                f_ = parse_math(seq_body)
                n_ = Symbol("n") if Symbol("n") in f_.free_symbols else pick_var(f_)
                return handle_limit(f"limit {seq_body} as {n_} -> oo", res)
            if not m:
                mn = re.match(rf"^{_LIM}{OF}(.+)$", q, re.I)
                if mn:
                    try:
                        fn_ = parse_math(mn.group(1))
                    except ParseError:
                        fn_ = None
                    if fn_ is not None and {s_.name for s_ in fn_.free_symbols} == {"n"}:   # a sequence: n -> oo
                        return handle_limit(f"limit {mn.group(1)} as n -> oo", res)
                raise ParseError(T("Précisez le point, par ex. « limite de sin(x)/x quand x -> 0 »."))
            body, var_name, pt = m.group(1), None, m.group(2)
    f = parse_math(body)
    x = Symbol(var_name) if var_name else pick_var(f)
    a, direction = _parse_point(pt)
    L = Limit(parse_display(body), x, a, dir=direction or ("+-" if a.is_finite else "+"))
    res.interpretation(tex(L), txt(L))
    holder = {}

    def compute():
        if direction or not a.is_finite:
            try:
                v = sp.limit(f, x, a, dir=direction or "+")
            except NotImplementedError:             # (-1)^n/n: "depends on the sign of I"
                if not (x.name == "n" and a is S.Infinity):
                    raise
                v = sp.Limit(f, x, a)
            if x.name == "n" and a is S.Infinity and (v.has(sp.AccumBounds) or isinstance(v, sp.Limit)):
                n_ = Symbol("n", integer=True, positive=True)     # a sequence: (-1)^n/n -> 0
                vs = sp.limit_seq(f.subs(x, n_), n_)
                if vs is not None and not vs.has(sp.AccumBounds):
                    v = vs
        else:
            try:
                v = sp.limit(f, x, a, dir="+-")
            except ValueError:
                holder["split"] = True
                return None
            if v.has(sp.zoo, sp.nan):
                holder["split"] = True
                return None
        holder["v"] = v
        return eq_item(L, v)

    pod = res.pod(T("Limite"), compute, budget=10, primary=True)
    if "v" in holder:
        res.attach_steps(pod, lambda: st.limit_steps(f, x, a, direction, holder["v"]))
    if holder.get("split") or (a.is_finite and not direction):
        def sides():
            r = sp.limit(f, x, a, dir="+")
            lft = sp.limit(f, x, a, dir="-")
            if r == lft and not holder.get("split"):
                return None
            items = [eq_item(Limit(f, x, a, dir="-"), lft, caption=T("À gauche")),
                     eq_item(Limit(f, x, a, dir="+"), r, caption=T("À droite"))]
            if holder.get("split"):
                items.insert(0, note(T("La limite bilatérale n'existe pas.")))
            return items

        res.pod(T("Limites à gauche et à droite"), sides, budget=8, primary=bool(holder.get("split")))

    def plot():
        if not f.free_symbols <= {x}:
            return None
        if a.is_finite:
            fa = float(a)
            return plotting.line_plot(x, [(tex(f), f)], xrange=(fa - 3, fa + 3))
        return plotting.line_plot(x, [(tex(f), f)], xrange=(0.1, 60) if a == oo else (-60, -0.1))

    res.pod(T("Tracé"), plot)
    return True


_SUM = r"sum|somme|Σ|∑|product|produit|Π|∏"


def _cond_txt(cond):
    """Abs(x) < 1 & Ne(x, 1) -> « |x| < 1 et x ≠ 1 »."""
    parts = sorted(sp.And.make_args(cond), key=lambda c: isinstance(c, sp.Ne))
    out = []
    for c in parts:
        if isinstance(c, sp.Ne):
            out.append(f"{txt(c.lhs)} ≠ {txt(c.rhs)}")
            continue
        s_ = txt(c)
        s_ = re.sub(r"Abs\(([^()]+)\)", r"|\1|", s_).replace("<=", "≤").replace(">=", "≥")
        out.append(s_)
    return pick(" et ", " and ").join(out)


def handle_sum(q, res):
    if re.search(r"\b(?:suite|s[eé]rie|sequence|series|progression)\s+(?:arithm|g[eé]om)|\bpremier\s+terme\b|\bfirst\s+term\b", q, re.I):
        return False                                   # « somme de la série géométrique de premier terme … »: handle_sequences
    m = re.match(r"^(?P<k>sum|Σ|∑|product|prod|Π|∏)_\{?(?P<v>[a-z])\s*=\s*(?P<a>[^}^]+)\}?\^\{?(?P<b>[^}\s]+)\}?\s*(?P<e>.+)$",
                 q, re.I)
    if not m:
        m = re.match(rf"^(?P<k>{_SUM})\s*(?:of|de|des|du)?\s*(?P<e>.+?)\s*(?:,|\bfor\b|\bpour\b|\bfrom\b|\bde\b(?=\s+[a-z]\s*=))?\s*\b(?P<v>[a-z])\s*"
                     r"(?:=|\bfrom\b|\bde\b|\ballant\s+de\b)\s*(?P<a>[^=]+?)\s*(?:\bto\b|\.\.|\bà\b|\ba\b|\bjusqu'à\b)\s*(?P<b>.+)$",
                     q, re.I)                      # no « = » in the bound: « (n-1)/n from n=1 to … » ends with n too
    if not m:
        return False
    is_prod = m.group("k").lower() in ("product", "produit", "prod", "π", "∏")
    v = m.group("v")
    excl = {v}
    k = Symbol(v)
    bound = lambda s: parse_math(re.sub(r"\b(?:infinity|infini|inf)\b|∞", "oo", s), exclude=excl)
    a, b = bound(m.group("a")), bound(m.group("b"))
    body = parse_math(m.group("e"), exclude=excl)
    Op = Product if is_prod else Sum
    expr = Op(parse_display(m.group("e"), exclude=excl), (k, a, b))
    res.interpretation(tex(expr), txt(expr))
    holder = {}

    def compute():
        r = Op(body, (k, a, b)).doit()
        if r.has(Product) and is_prod and b == oo:      # an infinite product: the limit of the partial products
            N = Symbol("N", integer=True, positive=True)
            partial = sp.simplify(Product(body, (k, a, N)).doit())
            if not partial.has(Product):
                r = sp.limit(partial, N, oo)
                if r.has(sp.Limit) or r.has(sp.AccumBounds):
                    return None
        if isinstance(r, sp.Piecewise) and not is_prod and not r.args[0][0].has(Sum, Product) and r.args[0][1] is not S.true:
            val, cond = sp.simplify(r.args[0][0]), r.args[0][1]     # a power series: its sum where it converges
            holder["r"] = val
            return item(latex=rf"{tex(expr)} = {tex(val)}", text=f"{txt(expr)} = {txt(val)}", caption=T("pour %(c)s", c=_cond_txt(cond)))
        if r.has(Sum, Product):
            return None
        r = sp.simplify(r)
        holder["r"] = r
        return eq_item(expr, r)

    pod = res.pod(T("Résultat"), compute, budget=10, primary=True)
    if not is_prod:
        res.attach_steps(pod, lambda: st.sum_steps(body, k, a, b), budget=5)
    r = holder.get("r")
    if r is None and not body.free_symbols - {k}:
        res.pod(T("Approximation numérique"), lambda: eq_item(expr, Op(body, (k, a, b)).evalf(15)), budget=8,
                primary=True)
    if r is not None and r.is_number and not is_simple_number(r):
        res.pod(T("Approximation décimale"), lambda: item(latex=r"\approx " + tex(sp.N(r, 30)), text=f"≈ {sp.N(r, 30)}"))
    if b == oo and not is_prod:
        def conv():
            c = Sum(body, (k, a, b)).is_convergent()
            if c is S.true or c is True:
                return note(T("La série converge."))
            if c is S.false or c is False:
                return note(T("La série diverge."))
            return None

        res.pod(T("Convergence"), conv)

    def partial():
        if body.free_symbols - {k} or not a.is_integer or not a.is_finite:
            return None
        start = int(a)
        stop = start + 40 if not b.is_finite else min(int(b), start + 200)
        vals, acc = [], (S.One if is_prod else S.Zero)
        for n in range(start, stop + 1):
            term = body.subs(k, n)
            acc = acc * term if is_prod else acc + term
            vals.append((n, float(sp.N(acc))))
        if len(vals) < 2:
            return None
        label = T("produit partiel") if is_prod else T("somme partielle")
        return {"type": "points", "xlabel": tex(k), "xrange": [vals[0][0] - 0.5, vals[-1][0] + 0.5], "aria": label,
                "x": [p[0] for p in vals], "series": [{"label": label, "y": [p[1] for p in vals]}],
                "yrange": plotting._robust_range([plotting.np.array([p[1] for p in vals])])}

    res.pod(T("Sommes partielles") if not is_prod else T("Produits partiels"), partial)
    return True


def _ring_series(f, x, n):
    """The Taylor series at 0 up to x^(n−1) by SymPy's ring series, which computes exp(sin(x)) to order 40 in
    hundredths of a second where series() takes minutes; None for a function it does not handle or a pole."""
    from sympy.polys.ring_series import rs_series
    if f.free_symbols != {x}:
        return None
    try:
        with time_limit(2):
            p = rs_series(f, x, n)
            p = sp.expand(p.as_expr() if hasattr(p, "as_expr") else p)
    except Timeout:
        return None
    except Exception:
        return None
    if not p.is_polynomial(x) or p.has(sp.log) or sp.degree(p, x) >= n:
        return None
    return p + sp.O(x ** n)


def _shifted_series_item(f, x, x0, order):
    """The Taylor polynomial at x0 ≠ 0 written in powers of (x − x0), as in textbooks, or None."""
    h = sp.Dummy("h")
    try:
        sh = sp.expand(sp.series(f.subs(x, x0 + h), h, 0, order + 1).removeO())
    except (ValueError, NotImplementedError, TypeError):
        return None
    if sh.has(sp.log) or not sh.is_polynomial(h):
        return None
    u = x - x0
    ul, ut = rf"\left({tex(u)}\right)", f"({txt(u)})"
    lat, tx = [], []
    for k in range(order + 1):
        c = sp.simplify(sh.coeff(h, k))
        if c.has(sp.Float):       # nsimplify only decimals: it rounds e/30! (≈ 10⁻³²) to 0
            c = sp.nsimplify(c)
        if c == 0:
            continue
        neg = c.could_extract_minus_sign()
        a = -c if neg else c
        pl = "" if k == 0 else (ul if k == 1 else rf"{ul}^{{{k}}}")
        pt = "" if k == 0 else (ut if k == 1 else f"{ut}^{k}")
        if k == 0:
            cl, ct = tex(a), txt(a)
        elif a == 1:
            cl, ct = pl, pt
        elif a.is_Rational and a.p == 1:
            cl, ct = rf"\frac{{{pl}}}{{{a.q}}}", f"{pt}/{a.q}"
        else:
            cl, ct = rf"{tex(a)}\,{pl}", f"{txt(a)}*{pt}"
        lat.append(("-" if neg else "+", cl))
        tx.append(("-" if neg else "+", ct))
    if not lat:
        return None
    def join(parts):
        first_sign, first = parts[0]
        return ("-" if first_sign == "-" else "") + first + "".join(f" {sg} {t}" for sg, t in parts[1:])
    return item(latex=join(lat) + rf" + O\left({ul}^{{{order + 1}}}\right)", text=join(tx) + f" + O({ut}^{order + 1})")


def handle_series(q, res):
    m = _cmd(q, _SERIES)
    if not m:
        return False
    rest = m.group(1)
    mr = (re.match(r"^(?:à|a|to)\s+(?:l'|the\s+)?(?:ordre|order)\s+(\d+)\s+(?:en|at|around)\s+(\S+)\s+(?:de|of|d')\s*(.+)$", rest, re.I))
    if mr:
        rest = f"{mr.group(3)} en {mr.group(2)} à l'ordre {mr.group(1)}"
    mr = re.match(r"^(.+?)\s*,?\s*(?:à|a|to|up\s+to|jusqu'à)\s+(?:l'|the\s+)?(?:ordre|order)\s+(\d+)\s+(?:en|at|around|au\s+voisinage\s+de)\s+(.+)$",
                  rest, re.I)
    if mr:
        rest = f"{mr.group(1)} en {mr.group(3)} à l'ordre {mr.group(2)}"
    order = 5
    mo = re.match(r"^(.+?)\s*,?\s*(?:(?:to|up\s+to|jusqu'à|à|a|of|de)\s+)?(?:l'|the\s+)?(?:order|ordre|degree|degr[eé])\s*(\d+)\s*$",
                  rest, re.I)
    if mo:
        rest, order = mo.group(1), int(mo.group(2))
    asked = order
    order = min(order, 60)
    var_name, point = None, "0"
    mp = re.match(r"^(.+?)\s*(?:,|\s(?:at|around|about|near|en|autour\s+de|au\s+voisinage\s+de))\s*(?:([a-z])\s*=\s*)?(.+)$",
                  rest, re.I)
    if mp:
        rest, var_name, point = mp.group(1), mp.group(2), mp.group(3)
    f = parse_math(rest)
    x = Symbol(var_name) if var_name else pick_var(f)
    x0, _ = _parse_point(point)
    ring = _ring_series(f, x, order + 1) if x0 == 0 and order >= 10 else None
    if ring is None:
        order = min(order, 30)    # beyond order 30, only the ring series is fast enough
    res.interpretation(T(r"\text{série de } %(f)s \text{ en } %(x)s = %(x0)s\text{ à l'ordre } %(n)s",
                         f=tex(parse_display(rest)), x=tex(x), x0=tex(x0), n=order),
                       T("série de %(f)s en %(x)s = %(x0)s, ordre %(n)s", f=rest, x=x, x0=x0, n=order))
    holder = {}

    if asked > order:
        res.add(T("Remarque"), note(T("Ordre limité à %(n)s (au lieu de %(m)s).", n=order, m=asked)))

    def compute():
        s = ring if ring is not None else sp.series(f, x, x0, order + 1)
        holder["s"] = s
        if x0.is_finite and x0 != 0:
            shifted = _shifted_series_item(f, x, x0, order)
            if shifted is not None:
                return shifted
        return item(s)

    pod = res.pod(T("Développement en série"), compute, budget=10, primary=True)
    if order <= 10:            # thirty successive derivatives are no help, and take the whole steps budget
        res.attach_steps(pod, lambda: st.series_steps(f, x, x0, order))
    s = holder.get("s")
    if s is not None:
        poly = s.removeO()

        def plot():
            if not f.free_symbols <= {x} or not x0.is_finite:
                return None
            c = float(x0)
            return plotting.line_plot(x, [(tex(f), f), (T(r"\text{approximation d'ordre } %(n)s", n=order), poly)],
                                      xrange=(c - 3, c + 3))

        res.pod(T("Approximation polynomiale"), plot)
        if x0 == 0:
            def general_term():
                t = sp.fps(f, x)
                if not isinstance(t, sp.FormalPowerSeries):
                    return None
                return item(latex=tex(t.infinite), text=txt(t.infinite))
            res.pod(T("Série entière"), general_term, budget=4)
    return True


# ================================================================== analysis: extrema, areas, series, methods

def _pt_tex(x, v):
    return rf"{tex(x)} = {tex(v)}", f"{x} = {txt(v)}"


_BETWEEN = re.compile(r"^(?:l['’]\s*|the\s+)?(?:aire|area|surface)\s+(?:comprise\s+|situ[eé]e\s+|d[eé]limit[eé]e\s+par\s+|"
                      r"bounded\s+by\s+|enclosed\s+by\s+)?(?:entre|between|by)?\s*(?:les\s+courbes\s+|the\s+curves\s+|"
                      r"les\s+graphes\s+de\s+)?(?P<body>.+)$", re.I)


def handle_area_between(q, res):
    m = _BETWEEN.match(q)
    if not m or not re.match(r"^(?:l['’]\s*|the\s+)?(?:aire|area|surface)\s+(?:comprise\s+|situ[eé]e\s+)?(?:entre|between|"
                             r"d[eé]limit[eé]e\s+par|bounded\s+by|enclosed\s+by)\b", q, re.I):
        return False
    body, var_name, lo, hi = extract_range(m.group("body"))
    parts = split_top(body, (" et ", " and ", ","))
    if len(parts) != 2:
        return False
    fs = []
    for p in parts:
        p = re.sub(r"^(?:y|[fgh]\s*\(\s*[a-z]\s*\))\s*=\s*", "", p.strip())
        fs.append(parse_math(p))
    f, g = fs
    syms = (f.free_symbols | g.free_symbols)
    if len(syms) > 1:
        raise ParseError(T("Deux fonctions d'une même variable sont attendues."))
    x = Symbol(var_name) if var_name else (next(iter(syms)) if syms else Symbol("x"))
    d = sp.simplify(f - g)
    if lo is not None:
        a, b = _bounds(lo, hi)
    else:
        roots = sp.solveset(d, x, S.Reals)
        if not isinstance(roots, sp.FiniteSet) or len(roots) < 2:
            raise ParseError(T("Les courbes ne délimitent pas de domaine borné : précisez les bornes, par ex. « de 0 à 1 »."))
        rs = sorted(roots, key=lambda v: float(v))
        a, b = rs[0], rs[-1]
    inner = sp.solveset(d, x, sp.Interval.open(a, b))
    cuts = sorted(inner, key=lambda v: float(v)) if isinstance(inner, sp.FiniteSet) else []
    bare = [re.sub(r"^(?:y|[fgh]\s*\(\s*[a-z]\s*\))\s*=\s*", "", p.strip()) for p in parts]
    shown = [tex(parse_display(b_)) for b_ in bare]
    if isinstance(parse_display(bare[1]), sp.Add) or bare[1].lstrip().startswith("-"):
        shown[1], bare[1] = rf"\left({shown[1]}\right)", f"({bare[1]})"
    if bare[1].strip() == "0":
        res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} \left| {shown[0]} \right| \, d{tex(x)}", f"∫ |{bare[0]}| d{x}, {x} = {a}..{b}")
    else:
        res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} \left| {shown[0]} - {shown[1]} \right| \, d{tex(x)}",
                           f"∫ |{bare[0]} - {bare[1]}| d{x}, {x} = {a}..{b}")
    holder = {}

    def area():
        pieces = [a] + cuts + [b]
        total = S.Zero
        for u, w in zip(pieces, pieces[1:]):
            total += sp.Abs(sp.integrate(d, (x, u, w)))
        total = sp.simplify(total)
        holder["A"] = total
        return eq_item(Symbol("A"), total)

    apod = res.pod(T("Aire"), area, budget=12, primary=True)

    def area_tree():
        tree = st.area_between_steps(f, g, x, a, b)
        if lo is None:
            tree.insert(0, st.Step(T("Les courbes se coupent quand %(e)s, c'est-à-dire en %(p)s : ce sont les bornes.",
                                     e=st.m(sp.Eq(d, 0)), p=", ".join(st.m(sp.Eq(x, r)) for r in [a] + cuts + [b]))))
        return tree

    res.attach_steps(apod, area_tree, budget=6)
    if "A" not in holder:
        res.pod(T("Approximation numérique"), lambda: eq_item(Symbol("A"), Integral(sp.Abs(d), (x, a, b)).evalf(15)),
                budget=8, primary=True)
    if lo is None or cuts:
        res.pod(T("Points d'intersection"), lambda: [item(latex=rf"({tex(r)},\ {tex(sp.simplify(f.subs(x, r)))})",
                                                           text=f"({txt(r)}, {txt(sp.simplify(f.subs(x, r)))})")
                                                      for r in ([a] if lo is None else []) + cuts + ([b] if lo is None else [])])
    res.add(T("Méthode"), note(T("On intègre la valeur absolue de la différence, en coupant l'intervalle aux points où les "
                                 "courbes se croisent.")))

    def plot():
        fa, fb = float(a), float(b)
        pad = 0.15 * (fb - fa) or 1
        p = plotting.line_plot(x, [(shown[0], f), (shown[1], g)], xrange=(fa - pad, fb + pad))
        if p:
            p["fillBetween"] = [fa, fb]
        return p

    res.pod(T("Tracé"), plot)
    return True


def handle_revolution(q, res):
    m = re.match(r"^(?:le\s+|the\s+)?volume\s+(?:du\s+solide\s+)?(?:de\s+r[eé]volution|of\s+(?:the\s+)?(?:solid\s+of\s+)?revolution|"
                 r"engendr[eé]\s+par\s+la\s+rotation|of\s+the\s+solid\s+obtained\s+by\s+rotating)\s+"
                 r"(?:de\s+|of\s+|du\s+graphe\s+de\s+|engendr[eé]\s+par\s+|generated\s+by\s+)?(?P<body>.+)$", q, re.I)
    if not m:
        return False
    body = m.group("body")
    axis = "x"
    ma = re.search(r"\s*,?\s*(?:autour\s+de\s+l['’]\s*axe\s+(?:des\s+)?|(?:around|about)\s+(?:the\s+)?)"
                   r"(?P<a>x|y|abscisses|ordonn[eé]es)(?:[- ]axis)?", body, re.I)
    if ma:
        axis = "y" if ma.group("a").lower().startswith(("y", "ord")) else "x"
        body = (body[:ma.start()] + " " + body[ma.end():]).strip()
    fbody, var_name, lo, hi = extract_range(body)
    if lo is None:
        raise ParseError(T("Précisez les bornes, par ex. « volume de révolution de sqrt(x) de 0 à 4 »."))
    f, x, f_text = _one_var(fbody)
    a, b = _bounds(lo, hi)
    if axis == "y" and a < 0:
        raise ParseError(T("Rotation autour de l'axe des ordonnées : l'intervalle doit être dans x ≥ 0."))
    integrand = sp.pi * f**2 if axis == "x" else 2 * sp.pi * x * sp.Abs(f)
    J = Integral(sp.pi * Symbol("f")**2, (x, a, b))
    formula = (rf"V = \pi \int_{{{tex(a)}}}^{{{tex(b)}}} \left({tex(parse_display(f_text))}\right)^2 d{tex(x)}"
               if axis == "x" else
               rf"V = 2\pi \int_{{{tex(a)}}}^{{{tex(b)}}} {tex(x)} \left|{tex(parse_display(f_text))}\right| d{tex(x)}")
    res.interpretation(formula, f"V, {f_text}, {x} = {a}..{b}, " + T("axe %(a)s", a=axis))
    holder = {}

    def vol():
        v = sp.simplify(sp.integrate(integrand, (x, a, b)))
        if v.has(Integral):
            v = Integral(integrand, (x, a, b)).evalf(15)
        holder["v"] = v
        return eq_item(Symbol("V"), v)

    res.pod(T("Volume"), vol, budget=12, primary=True)
    res.add(T("Méthode"), note(T("Méthode des disques : chaque tranche est un disque de rayon |f(x)|.") if axis == "x" else
                               T("Méthode des coquilles cylindriques : rayon x, hauteur |f(x)|.")))
    res.pod(T("Tracé"), lambda: (lambda p: p and {**p, "fill": [float(a), float(b)]})(
        plotting.line_plot(x, [(tex(parse_display(f_text)), f)], xrange=(float(a) - 0.1 * float(b - a), float(b) + 0.1 * float(b - a))))
        if a.is_finite and b.is_finite else None)
    return True


def handle_mean_value(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:valeur\s+moyenne|moyenne)\s+(?:de\s+(?:la\s+fonction\s+)?|du\s+|d['’]\s*)(?P<b>.+)$", q, re.I) or \
        re.match(r"^(?:the\s+)?(?:average|mean)\s+value\s+of\s+(?:the\s+function\s+)?(?P<b>.+)$", q, re.I)
    if not m:
        return False
    body, var_name, lo, hi = extract_range(m.group("b"))
    if lo is None or _number_list(m.group("b")):
        return False
    f, x, f_text = _one_var(body)
    if not f.free_symbols:
        return False
    a, b = _bounds(lo, hi)
    if not (a.is_finite and b.is_finite):
        raise ParseError(T("Intervalle invalide."))
    res.interpretation(rf"\frac{{1}}{{{tex(b)} - {tex(a)}}} \int_{{{tex(a)}}}^{{{tex(b)}}} {tex(parse_display(f_text))} \, d{tex(x)}",
                       f"1/({b} - {a}) ∫ {f_text} d{x}")
    holder = {}

    def mean():
        v = sp.simplify(sp.integrate(f, (x, a, b)) / (b - a))
        if v.has(Integral):
            v = (Integral(f, (x, a, b)) / (b - a)).evalf(15)
        holder["m"] = v
        return eq_item(Symbol("mu"), v, label="μ")

    res.pod(T("Valeur moyenne"), mean, budget=10, primary=True)

    def plot():
        mv = holder.get("m")
        series = [(tex(parse_display(f_text)), f)]
        if mv is not None and mv.is_real:
            series.append((r"\mu", mv + 0 * x))
        pad = 0.1 * float(b - a)
        return plotting.line_plot(x, series, xrange=(float(a) - pad, float(b) + pad), fill=(float(a), float(b)))

    res.pod(T("Tracé"), plot)
    return True


def _leading(f, x, a):
    """Simplest equivalent of f near a (a finite or ±oo)."""
    t = Symbol("t", positive=True)
    if a == oo:
        g = f.subs(x, 1 / t)
        lead = g.as_leading_term(t)
        return sp.simplify(lead.subs(t, 1 / x))
    if a == -oo:
        g = f.subs(x, -1 / t)
        lead = g.as_leading_term(t)
        return sp.simplify(lead.subs(t, -1 / x))
    u = Symbol("u")
    lead = f.subs(x, a + u).as_leading_term(u)
    return sp.simplify(lead.subs(u, x - a))


def handle_equivalent(q, res):
    m = re.match(r"^(?:un\s+)?[eé]quivalent\s+(?:simple\s+)?(?:de\s+|du\s+|d['’]\s*)?(?P<f>.+?)\s+(?:en|au\s+voisinage\s+de|quand\s+"
                 r"[a-z]\s+tend\s+vers|lorsque\s+[a-z]\s+tend\s+vers)\s+(?P<a>.+)$", q, re.I) or \
        re.match(r"^(?:the\s+|an\s+)?(?:asymptotic(?:ally)?\s+equivalent|equivalent|leading\s+(?:term|behaviou?r))\s+(?:of\s+)?(?P<f>.+?)\s+"
                 r"(?:at|near|as\s+[a-z]\s*(?:->|→|tends\s+to|goes\s+to))\s+(?P<a>.+)$", q, re.I)
    if not m:
        return False
    f, x, f_text = _one_var(m.group("f"))
    a, _ = _parse_point(m.group("a"))
    g = _leading(f, x, a)
    if g == 0 or g.has(sp.Order):
        raise ParseError(T("Pas d'équivalent simple trouvé."))
    shown = tex(parse_display(f_text))
    where = tex(a) if a.is_finite else (r"+\infty" if a == oo else r"-\infty")
    res.interpretation(shown + rf"\quad\text{{{T('au voisinage de')}}}\ " + where, f"{f_text}, {x} → {a}")
    res.add(T("Équivalent"), item(latex=rf"{shown} \underset{{{tex(x)} \to {where}}}{{\sim}} {tex(g)}",
                                  text=f"{f_text} ~ {txt(g)} ({x} → {a})"), primary=True)
    res.pod(T("Vérification"), lambda: item(latex=rf"\lim_{{{tex(x)} \to {where}}} \frac{{{shown}}}{{{tex(g)}}} = "
                                                  rf"{tex(sp.limit(f / g, x, a))}",
                                            text=f"lim f/g = {txt(sp.limit(f / g, x, a))}"), budget=8)
    if a.is_finite:
        res.pod(T("Développement en série"), lambda: item(sp.series(f, x, a, 4)), budget=6)
    return True


def _series_term(text):
    """'sum 1/n^2', '1/n^2 pour n de 1 à oo', 'sum_{n=1}^oo 1/n' -> (term, var, start)."""
    t = text.strip()
    t = re.sub(r"^(?:de\s+terme\s+g[eé]n[eé]ral|with\s+(?:general\s+)?term)\s+", "", t, flags=re.I)
    m = re.match(r"^(?:sum|somme|Σ|∑)_\{?\s*([a-z])\s*(?:=|>=|≥)\s*([^}^]+)\}?(?:\^\{?[^}\s]+\}?)?\s*(.+)$", t, re.I)
    if m:
        return parse_math(m.group(3), exclude={m.group(1)}), Symbol(m.group(1)), parse_math(m.group(2))
    t = re.sub(r"^(?:sum|somme|Σ|∑)\s*(?:of\s+|de\s+|des\s+)?", "", t, flags=re.I)
    m = re.match(r"^(.+?)\s*(?:,|\bfor\b|\bpour\b)?\s*\b([a-z])\s*(?:=|\bfrom\b|\bde\b|>=|≥)\s*(\S+?)(?:\s*(?:\bto\b|\.\.|\bà\b|\ba\b)\s*\S+)?$",
                 t, re.I)
    if m:
        return parse_math(m.group(1), exclude={m.group(2)}), Symbol(m.group(2)), parse_math(m.group(3))
    e = parse_math(t, exclude={"n", "k"})
    fs = e.free_symbols
    n = next((s for s in fs if str(s) in ("n", "k")), None) or (next(iter(fs)) if len(fs) == 1 else None)
    if n is None:
        raise ParseError(T("Un terme général en n est attendu, par ex. « 1/n^2 »."))
    start = 1
    for k in range(1, 5):
        v = e.subs(n, k)
        if v.is_finite and not v.has(sp.zoo, sp.nan):
            start = k
            break
    return e, n, sp.Integer(start)


def _alternating_abs(u, n, start):
    """|u(n)| when u(n) = ±(-1)^n b(n) with b ≥ 0, else None."""
    if not any(a.base == -1 and a.exp.has(n) for a in u.atoms(sp.Pow)):
        return None
    N = Symbol(n.name, integer=True, positive=True)
    b = sp.powsimp(sp.expand_power_base(u.subs(n, N) * (-1) ** N, force=True), force=True).subs(N, n)
    if any(a.base == -1 and a.exp.has(n) for a in b.atoms(sp.Pow)):
        return None
    vals = [b.subs(n, k) for k in range(int(start), int(start) + 6)]
    if all((v <= 0) == True for v in vals):  # noqa: E712
        b = -b
    elif not all((v >= 0) == True for v in vals):  # noqa: E712
        return None
    return b


def _convergence_reason(u, n, start):
    """(verdict, reason) for the series of term u(n), or None."""
    b = _alternating_abs(u, n, start)
    if b is not None:
        Lb = sp.limit(b, n, oo)
        if Lb != 0:
            return False, T("Le terme général ne tend pas vers 0 (|u(n)| tend vers %(l)s) : la série diverge grossièrement.",
                            l=txt(Lb))
        k0 = int(start) + 10
        seq = [float(sp.N(b.subs(n, k))) for k in range(k0, k0 + 60)]
        if all(x2 <= x1 for x1, x2 in zip(seq, seq[1:])):
            return True, T("Série alternée dont la valeur absolue du terme décroît vers 0 : elle converge (critère des "
                           "séries alternées).")
        return None
    L = sp.limit(u, n, oo)
    if L != 0:
        return False, T("Le terme général ne tend pas vers 0 (sa limite vaut %(l)s) : la série diverge grossièrement.", l=txt(L))
    t = Symbol("t", positive=True)
    c, p = None, None
    try:
        lead = sp.simplify(u.subs(n, 1 / t).as_leading_term(t).subs(t, 1 / n))
        pw = sp.powsimp(lead)
        coeff, rest = pw.as_independent(n)
        if rest == 1:
            p = S.Zero
        elif rest.is_Pow and rest.base == n:
            p = -rest.exp
        c = coeff
    except Exception:
        p = None
    sign_ok = all((u.subs(n, k) >= 0) == True for k in range(int(start), int(start) + 6)) or \
        all((u.subs(n, k) <= 0) == True for k in range(int(start), int(start) + 6))  # noqa: E712
    if p is not None and p.is_number and sign_ok and c != 0:
        conv = bool(p > 1)
        return conv, T("Le terme général est équivalent à %(g)s, de signe constant : par comparaison avec une série de "
                       "Riemann (exposant %(p)s), la série %(v)s.", g=txt(lead), p=txt(p),
                       v=T("converge") if conv else T("diverge"))
    N = Symbol(n.name, integer=True, positive=True)
    ratio = sp.limit(sp.Abs(sp.combsimp(sp.simplify(u.subs(n, N + 1) / u.subs(n, N)))), N, oo)
    if ratio.is_number and ratio != 1:
        conv = bool(ratio < 1)
        return conv, T("Règle de d'Alembert : |u(n+1)/u(n)| tend vers %(l)s, %(c)s 1 : la série %(v)s.", l=txt(ratio),
                       c="<" if conv else ">", v=T("converge") if conv else T("diverge"))
    return None


def handle_series_convergence(q, res):
    pats = [
        r"^(?:la\s+)?s[eé]rie\s+(?:de\s+(?:terme\s+g[eé]n[eé]ral\s+)?)?(?P<b>.+?)\s+(?:converge(?:-t-elle)?|diverge(?:-t-elle)?|est-elle\s+(?:convergente|divergente))$",
        r"^(?:est-ce\s+que\s+)?(?:la\s+)?s[eé]rie\s+(?:de\s+(?:terme\s+g[eé]n[eé]ral\s+)?)?(?P<b>.+?)\s+(?:converge|diverge)$",
        r"^(?:la\s+)?(?:nature|convergence)\s+de\s+(?:la\s+)?s[eé]rie\s+(?:de\s+(?:terme\s+g[eé]n[eé]ral\s+)?)?(?P<b>.+)$",
        r"^(?:does|is)\s+(?:the\s+)?(?:series\s+)?(?P<b>.+?)\s+(?:converge|diverge|convergent|divergent)$",
        r"^(?:the\s+)?convergence\s+of\s+(?:the\s+series\s+)?(?P<b>.+)$",
        r"^(?P<b>(?:sum|somme|Σ|∑).+?)\s+(?:converge(?:-t-elle)?|diverge|convergent|convergente|divergente)$",
    ]
    m = None
    for pat in pats:
        m = re.match(pat, q, re.I)
        if m:
            break
    if not m:
        return False
    u, n, start = _series_term(m.group("b"))
    if u.free_symbols - {n}:
        raise ParseError(T("Le terme général ne doit dépendre que de %(n)s.", n=n))
    S_ = Sum(u, (n, start, oo))
    res.interpretation(tex(S_), txt(S_))
    holder = {}

    def nature():
        r = _convergence_reason(u, n, start)
        if r is None:
            c = S_.is_convergent()
            if c in (S.true, True):
                r = (True, None)
            elif c in (S.false, False):
                r = (False, None)
            else:
                return None
        holder["conv"] = r[0]
        out = [note(T("La série converge.") if r[0] else T("La série diverge."))]
        if r[1]:
            out.append(note(r[1]))
        return out

    res.pod(T("Nature"), nature, budget=10, primary=True)
    if holder.get("conv"):
        def total():
            v = S_.doit()
            if v.has(Sum):
                return eq_item(S_, S_.evalf(15))
            return eq_item(S_, sp.simplify(v))
        res.pod(T("Somme"), total, budget=8)

    def partial():
        s0 = int(start)
        vals, acc = [], S.Zero
        for k in range(s0, s0 + 40):
            acc += u.subs(n, k)
            vals.append((k, float(sp.N(acc))))
        return {"type": "points", "xlabel": tex(n), "xrange": [vals[0][0] - 0.5, vals[-1][0] + 0.5],
                "aria": T("somme partielle"), "x": [p[0] for p in vals],
                "series": [{"label": T("somme partielle"), "y": [p[1] for p in vals]}],
                "yrange": plotting._robust_range([plotting.np.array([p[1] for p in vals])])}

    res.pod(T("Sommes partielles"), partial)
    return True


def handle_radius(q, res):
    m = re.match(r"^(?:le\s+|the\s+)?(?P<k>rayon|radius|intervalle|interval|domaine)\s+(?:de\s+|of\s+)convergence\s+"
                 r"(?:de\s+(?:la\s+(?:s[eé]rie(?:\s+enti[eè]re)?|somme)\s+(?:de\s+)?)?|du\s+|of\s+(?:the\s+(?:power\s+)?series\s+)?)?(?P<b>.+)$", q, re.I)
    if not m:
        return False
    text = m.group("b").strip()
    e = None
    mm = re.match(r"^(?:sum|somme|Σ|∑)_\{?\s*([a-z])\s*(?:=|>=|≥)\s*([^}^]+)\}?(?:\^\{?[^}\s]+\}?)?\s*(.+)$", text, re.I)
    if mm:
        n, start, e = Symbol(mm.group(1)), parse_math(mm.group(2)), parse_math(mm.group(3), exclude={mm.group(1)})
    else:
        text = re.sub(r"^(?:sum|somme|Σ|∑)\s*(?:of\s+|de\s+|des\s+)?", "", text, flags=re.I)
        text = re.sub(r"\s*(?:,|\bfor\b|\bpour\b)?\s*\b[nk]\s*(?:=|\bfrom\b|\bde\b|>=|≥)\s*\S+(?:\s*(?:\bto\b|\.\.|\bà\b)\s*\S+)?$",
                      "", text, flags=re.I)
        e = parse_math(text, exclude={"n", "k"})
        n = next((s for s in e.free_symbols if str(s) in ("n", "k")), None)
        start = S.Zero
    if n is None:
        raise ParseError(T("Une série entière en n est attendue, par ex. « sum x^n/n »."))
    xs = [s for s in e.free_symbols if s != n]
    if len(xs) != 1:
        raise ParseError(T("Une série entière en n est attendue, par ex. « sum x^n/n »."))
    x = xs[0]
    if e.subs(n, start).has(sp.zoo, sp.nan) or not e.subs(n, start).is_finite:
        start = S.One
    S_ = Sum(e, (n, start, oo))
    res.interpretation(tex(S_), txt(S_))
    xp = Symbol("X", positive=True)
    holder = {}
    # centre: Σ (x - 2)^n / n is a power series in x - 2
    center = S.Zero
    bases = [p_.base for p_ in e.atoms(sp.Pow) if p_.exp.has(n) and p_.base.has(x)]
    roots = {sp.solve(b_, x)[0] for b_ in bases if b_.is_polynomial(x) and sp.degree(b_, x) == 1}
    if len(roots) == 1 and len(bases) >= 1 and all(b_.is_polynomial(x) and sp.degree(b_, x) == 1 for b_ in bases):
        center = roots.pop()
    ec = sp.expand_power_base(e.subs(x, x + center), force=False) if center != 0 else e
    xc = x - center

    def radius():
        ratio = sp.simplify(sp.Abs(ec.subs(n, n + 1) / ec).subs(x, xp))
        L = sp.simplify(sp.limit(ratio, n, oo))
        if L.has(sp.Limit) or L.has(n):
            raise ValueError
        if L == 0:
            R = oo
        elif not L.has(xp):
            R = S.Zero if L == oo else (oo if L < 1 else None)
            if R is None:
                raise ValueError
        else:
            sols = [s for s in sp.solve(sp.Eq(L, 1), xp) if s.is_positive]
            if L.subs(xp, 1) == oo or not sols:
                R = S.Zero if L.subs(xp, sp.Rational(1, 1000)) == oo else None
                if R is None:
                    raise ValueError
            else:
                R = sols[0]
        holder["R"] = R
        return [eq_item(Symbol("R"), R),
                note(T("Règle de d'Alembert : la série converge quand %(l)s < 1.", l=txt(L.subs(xp, sp.Abs(xc)))))]

    res.pod(T("Rayon de convergence"), radius, budget=10, primary=True)
    R = holder.get("R")
    if R is not None and R not in (0, oo) and R.is_number:
        def interval():
            ends = []
            lo, hi = center - R, center + R
            for pt in (lo, hi):
                c = Sum(sp.simplify(e.subs(x, pt)), (n, start, oo)).is_convergent()
                ends.append(True if c in (S.true, True) else False if c in (S.false, False) else None)
            if None in ends:
                return item(latex=rf"\left] {tex(lo)}, {tex(hi)} \right[ \subset I \subset \left[{tex(lo)}, {tex(hi)}\right]",
                            text=f"]{txt(lo)}, {txt(hi)}[ ⊂ I ⊂ [{txt(lo)}, {txt(hi)}]")
            lb, rb = ("[" if ends[0] else "]"), ("]" if ends[1] else "[")
            return [item(latex=rf"I = \left{lb} {tex(lo)}, {tex(hi)} \right{rb}", text=f"I = {lb}{txt(lo)}, {txt(hi)}{rb}"),
                    note(T("En x = %(a)s la série %(u)s ; en x = %(b)s elle %(v)s.", a=txt(lo), b=txt(hi),
                           u=T("converge") if ends[0] else T("diverge"), v=T("converge") if ends[1] else T("diverge")))]
        res.pod(T("Intervalle de convergence"), interval, budget=8)
    elif R == oo:
        res.add(T("Intervalle de convergence"), item(latex=r"I = \mathbb{R}", text="I = ℝ"))
    res.pod(T("Somme"), lambda: (lambda v: None if v.has(Sum) else item(latex=rf"{tex(S_)} = {tex(v)}", text=txt(v)))(
        sp.simplify(S_.doit())), budget=6)
    return True


def _nth_derivative(f, x, n):
    """A closed form of d^n f/dx^n for common functions (None when unknown)."""
    if f.is_Add:
        parts = [_nth_derivative(t, x, n) for t in f.args]
        return None if any(p is None for p in parts) else sp.Add(*parts)
    c, g = f.as_independent(x, as_Add=False)
    if c != 1:
        r = _nth_derivative(g, x, n)
        return None if r is None else c * r
    if not g.has(x):
        return S.Zero
    lin = lambda arg: sp.Poly(arg, x).degree() == 1 if arg.is_polynomial(x) else False  # noqa: E731
    if g.func == sp.exp and lin(g.args[0]):
        a = sp.Poly(g.args[0], x).LC()
        return a**n * g
    if g.func in (sp.sin, sp.cos) and lin(g.args[0]):
        a = sp.Poly(g.args[0], x).LC()
        return a**n * g.func(g.args[0] + n * sp.pi / 2)
    if g.func == sp.log and lin(g.args[0]):
        a = sp.Poly(g.args[0], x).LC()
        return (-1)**(n - 1) * sp.factorial(n - 1) * a**n / g.args[0]**n
    if g.is_Pow and lin(g.base) and not g.exp.has(x) and not (g.exp.is_Integer and g.exp >= 0):
        a, p = sp.Poly(g.base, x).LC(), g.exp
        if p == -1:
            return (-1)**n * sp.factorial(n) * a**n / g.base**(n + 1)
        return a**n * sp.FallingFactorial(p, n) * g.base**(p - n)
    if g.is_Pow and g.base == x and g.exp.is_Integer and g.exp > 0:
        p = g.exp
        return sp.Piecewise((sp.FallingFactorial(p, n) * x**(p - n), n <= p), (0, True))
    if g == x:
        return sp.Piecewise((x, sp.Eq(n, 0)), (1, sp.Eq(n, 1)), (0, True))
    if g.is_Mul:
        # polynomial × e^(ax): Leibniz
        P, E = S.One, None
        for fac in g.args:
            if fac.func == sp.exp and lin(fac.args[0]):
                E = fac
            elif fac.is_polynomial(x):
                P *= fac
            else:
                return None
        if E is not None and P.is_polynomial(x):
            a = sp.Poly(E.args[0], x).LC()
            deg = sp.Poly(P, x).degree()
            return E * sp.Add(*[sp.binomial(n, k) * a**(n - k) * sp.diff(P, x, k) for k in range(deg + 1)])
    return None


def handle_nth_derivative(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:d[eé]riv[eé]e\s+(?:n-?i[eè]me|n[eè]me|ne|d['’]\s*ordre\s+n)|n-?th\s+derivative|"
                 r"nth\s+derivative|derivative\s+of\s+order\s+n)\s+(?:de\s+|du\s+|of\s+|d['’]\s*)?(?P<f>.+)$", q, re.I)
    if not m:
        return False
    f, x, f_text = _one_var(m.group("f"))
    n = Symbol("n", integer=True, nonnegative=True)
    shown = tex(parse_display(f_text))
    res.interpretation(rf"\frac{{d^n}}{{d{tex(x)}^n}} \left({shown}\right)", f"d^n/d{x}^n {f_text}")
    r = _nth_derivative(f, x, n)
    if r is not None:
        ok = all(sp.simplify(r.subs(n, k) - sp.diff(f, x, k)) == 0 for k in range(1, 6))
        if ok:
            res.add(T("Dérivée n-ième"), item(latex=rf"f^{{(n)}}({tex(x)}) = {tex(sp.simplify(r))}",
                                              text=f"f^(n)({x}) = {txt(sp.simplify(r))}"), primary=True)
            res.add(T("Vérification"), note(T("La formule redonne les dérivées calculées directement pour n = 1 à 5 ; "
                                              "elle se démontre par récurrence.")))
        else:
            r = None
    if r is None:
        res.add(T("Dérivée n-ième"), note(T("Pas de formule générale trouvée ; voici les premières dérivées.")),
                primary=True)
    res.pod(T("Premières dérivées"), lambda: [item(latex=rf"f^{{({k})}}({tex(x)}) = {tex(sp.simplify(sp.diff(f, x, k)))}",
                                                    text=f"f^({k}) = {txt(sp.simplify(sp.diff(f, x, k)))}") for k in range(1, 5)],
            budget=6)
    return True


# ================================================================== sums of the first integers, area under a curve

def handle_area_under(q, res):
    m = re.match(r"^(?:l['’]\s*|the\s+)?(?:aire|area|surface)\s+(?:sous|under(?:neath)?|below)\s+(?:la\s+courbe\s+(?:de\s+)?|"
                 r"le\s+graphe\s+de\s+|the\s+curve\s+(?:of\s+)?|the\s+graph\s+of\s+)?(.+)$", q, re.I)
    if not m:
        return False
    body, var_name, lo, hi = extract_range(m.group(1))
    if lo is None:
        raise ParseError(T("Précisez les bornes, par ex. « de 0 à 2 »."))
    body = re.sub(r"^(?:y|[fgh]\s*\(\s*[a-z]\s*\))\s*=\s*", "", body.strip())
    f = parse_math(body)
    x = Symbol(var_name) if var_name else pick_var(f)
    a, b = parse_math(lo), parse_math(hi)
    if a.is_number and b.is_number and f.free_symbols <= {x}:
        try:
            import numpy as np
            xs = np.linspace(float(a), float(b), 401)
            ys = plotting.evaluate(x, f, xs)
            if np.all(np.isfinite(ys)) and ys.min() >= -1e-12:
                return handle_integral(f"integral of {body} d{x} from {lo} to {hi}", res)
        except Exception:
            pass
    return handle_area_between(f"aire entre {body} et 0 de {lo} à {hi}" if not var_name else
                               f"aire entre {body} et 0 pour {var_name} de {lo} à {hi}", res)


# ------------------------------------------------------------------ analysis

def handle_analysis_extras(q, res):
    low = q.lower().replace("’", "'")
    # convergence of an improper integral
    m = (re.match(r"^(?:l'\s*)?int[eé]grale\s+(?:impropre\s+|g[eé]n[eé]ralis[eé]e\s+)?(?:de\s+)?(.+?)\s+(?:de|entre)\s+(.+?)\s+(?:à|a|et)\s+(.+?)"
                  r"\s+(?:converge[- ]t[- ]elle|est[- ]elle\s+convergente|converge)\s*\??$", q, re.I)
         or re.match(r"^does\s+the\s+(?:improper\s+)?integral\s+of\s+(.+?)\s+from\s+(.+?)\s+to\s+(.+?)\s+converge\s*\??$", q, re.I)
         or re.match(r"^is\s+the\s+(?:improper\s+)?integral\s+of\s+(.+?)\s+from\s+(.+?)\s+to\s+(.+?)\s+convergent\s*\??$", q, re.I))
    if m:
        f = parse_math(m.group(1))
        x = pick_var(f)
        a, b = (parse_math(re.sub(r"\b(?:infinity|infini|inf)\b|∞", "oo", t)) for t in (m.group(2), m.group(3)))
        res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(parse_display(m.group(1)))}\,d{tex(x)}", f"∫[{a}, {b}] {m.group(1)} d{x}")

        def verdict():
            v = sp.integrate(f, (x, a, b))
            if v.has(Integral):
                v = sp.Integral(f, (x, a, b)).evalf(15)
                if not v.is_finite:
                    return None
            if v in (oo, -oo, sp.zoo) or v.has(oo, -oo, sp.zoo, sp.nan):
                return note(T("L'intégrale diverge."))
            return [note(T("L'intégrale converge.")), eq_item(sp.Integral(f, (x, a, b)), v)]

        res.pod(T("Convergence"), verdict, budget=10, primary=True)
        p = None
        if f.is_Pow and f.base == x and f.exp.is_number and f.exp < 0:
            p = -f.exp
        if p is not None:
            res.add(T("Critère de Riemann"), note(T("∫ 1/x^p converge en +∞ si et seulement si p > 1, et en 0 si et seulement si p < 1.")))
        return True
    # Riemann sums
    m = (re.match(r"^(?:la\s+)?somme\s+de\s+riemann\s+(?:de\s+)?(.+?)\s+(?:sur|entre)\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]\s+(?:avec|pour|en)\s+(\d+)\s+"
                  r"(?:rectangles|subdivisions|intervalles|sous-intervalles)(?:\s+[aà]\s+(gauche|droite|milieu))?$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:(left|right|midpoint)\s+)?riemann\s+sum\s+(?:of\s+)?(.+?)\s+on\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]\s+with\s+(\d+)\s+"
                     r"(?:rectangles|subintervals|intervals)$()", q, re.I))
    if m:
        if m.lastindex == 6:
            side, ft, at, bt, nt = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        else:
            ft, at, bt, nt, side = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        f, a, b, n = parse_math(ft), parse_math(at), parse_math(bt), int(nt)
        if n < 1 or n > 10000:
            raise ParseError(T("Nombre de rectangles entre 1 et 10000."))
        x = pick_var(f)
        h = (b - a) / n
        left = sp.nsimplify(sum(f.subs(x, a + k * h) for k in range(n)) * h)
        right = sp.nsimplify(sum(f.subs(x, a + (k + 1) * h) for k in range(n)) * h)
        mid = sp.nsimplify(sum(f.subs(x, a + (k + sp.Rational(1, 2)) * h) for k in range(n)) * h)
        exact = sp.integrate(f, (x, a, b))
        res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{tex(x)},\quad n = {n}", f"∫[{a}, {b}] {ft} d{x}, n = {n}")

        def row(label, v):
            s_ = sp.simplify(v)
            return item(latex=rf"{tex(s_)}" + ("" if s_.is_Integer else rf" \approx {num_str(s_, 8)[0]}"), text=f"{num_str(s_, 8)[0]}",
                        caption=label)
        rows = [("gauche", T("rectangles à gauche"), left), ("droite", T("rectangles à droite"), right), ("milieu", T("point milieu"), mid)]
        wanted = {"left": "gauche", "right": "droite", "midpoint": "milieu"}.get((side or "").lower(), (side or "").lower())
        res.add(T("Sommes de Riemann"), [row(lbl, v) for key, lbl, v in rows if not wanted or key == wanted] +
                [row(lbl, v) for key, lbl, v in rows if wanted and key != wanted], primary=True)
        res.add(T("Valeur exacte de l'intégrale"), eq_item(sp.Integral(f, (x, a, b)), exact))
        res.add(T("Formule"), item(latex=rf"h = \frac{{b - a}}{{n}} = {tex(h)},\quad S_g = h \sum_{{k=0}}^{{n-1}} f(a + k h)",
                                   text=f"h = {h}, S = h Σ f(a + k h)"))
        return True
    # logarithmic derivative
    m = (re.match(r"^(?:la\s+)?d[eé]riv[eé]e\s+logarithmique\s+(?:de\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?logarithmic\s+derivative\s+of\s+(.+)$", q, re.I))
    if m:
        f = parse_math(m.group(1))
        x = pick_var(f)
        d = sp.simplify(sp.diff(f, x) / f)
        res.interpretation(rf"\frac{{f'({tex(x)})}}{{f({tex(x)})}},\quad f({tex(x)}) = {tex(parse_display(m.group(1)))}", f"f'/f, f = {m.group(1)}")
        res.add(T("Résultat"), item(latex=rf"\frac{{f'}}{{f}} = {tex(sp.expand(d)) if sp.count_ops(sp.expand(d)) <= sp.count_ops(d) else tex(d)}",
                                    text=f"f'/f = {txt(d)}"), primary=True)
        res.add(T("Méthode"), note(T("C'est la dérivée de ln|f| : un produit devient une somme.")))
        return True
    # continuity at a point
    m1 = re.match(r"^(?:la\s+fonction\s+)?f\s+est[- ]elle\s+continue\s+en\s+(.+?)\s+(?:avec|pour|où)\s+f\s*\(\s*x\s*\)\s*=\s*(.+)$", q, re.I)
    m2 = (re.match(r"^(?:la\s+fonction\s+)?(?:f\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+est[- ]elle\s+continue\s+en\s+(?:x\s*=\s*)?(.+)$", q, re.I)
          or re.match(r"^is\s+(?:f\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+continuous\s+at\s+(?:x\s*=\s*)?(.+?)\s*\??$", q, re.I))
    if m1 or m2:
        at, ft = (m1.group(1), m1.group(2)) if m1 else (m2.group(2), m2.group(1))
        f = parse_math(ft)
        x = pick_var(f)
        a = parse_math(re.sub(r"^[a-z]\s*=\s*", "", at))
        left, right = sp.limit(f, x, a, "-"), sp.limit(f, x, a, "+")
        try:
            val = f.subs(x, a)
        except Exception:
            val = sp.nan
        defined = val.is_finite and not val.has(sp.nan, sp.zoo)
        res.interpretation(rf"f({tex(x)}) = {tex(parse_display(ft))},\quad {tex(x)} = {tex(a)}", f"f({x}) = {ft}, {x} = {a}")
        items = [item(latex=rf"\lim_{{{tex(x)} \to {tex(a)}^-}} f = {tex(left)}", text=f"lim⁻ = {txt(left)}"),
                 item(latex=rf"\lim_{{{tex(x)} \to {tex(a)}^+}} f = {tex(right)}", text=f"lim⁺ = {txt(right)}")]
        if defined:
            items.append(item(latex=rf"f({tex(a)}) = {tex(val)}", text=f"f({a}) = {txt(val)}"))
        if defined and left == right == val:
            verdict = T("Oui : f est continue en %(a)s.", a=a)
        elif not defined and left == right and left.is_finite:
            verdict = T("f n'est pas définie en %(a)s, mais elle se prolonge par continuité en posant f(%(a)s) = %(l)s.", a=a, l=txt(left))
        elif left != right:
            verdict = T("Non : les limites à gauche et à droite diffèrent.")
        else:
            verdict = T("Non : f n'est pas continue en %(a)s.", a=a)
        res.add(T("Résultat"), note(verdict), primary=True)
        res.add(T("Limites et valeur"), items)
        return True
    # intermediate value theorem
    m = (re.match(r"^(?:le\s+)?(?:th[eé]or[eè]me\s+des\s+valeurs\s+interm[eé]diaires|tvi)\s+(?:pour\s+|avec\s+)?(.+?)\s+sur\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]$",
                  q, re.I)
         or re.match(r"^(?:the\s+)?(?:intermediate\s+value\s+theorem|ivt)\s+(?:for\s+)?(.+?)\s+on\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]$", q, re.I))
    if m:
        f, a, b = parse_math(m.group(1)), parse_math(m.group(2)), parse_math(m.group(3))
        x = pick_var(f)
        fa, fb = sp.simplify(f.subs(x, a)), sp.simplify(f.subs(x, b))
        res.interpretation(rf"f({tex(x)}) = {tex(f)},\quad [{tex(a)}, {tex(b)}]", f"f({x}) = {m.group(1)}, [{a}, {b}]")
        res.add(T("Valeurs aux bornes"), [item(latex=rf"f({tex(a)}) = {tex(fa)}", text=f"f({a}) = {fa}"),
                                          item(latex=rf"f({tex(b)}) = {tex(fb)}", text=f"f({b}) = {fb}")])
        cont = sp.calculus.util.continuous_domain(f, x, sp.Interval(a, b))
        if cont != sp.Interval(a, b):
            res.add(T("Conclusion"), note(T("f n'est pas continue sur tout l'intervalle : le théorème ne s'applique pas.")), primary=True)
            return True
        if fa * fb < 0:
            try:
                r = sp.nsolve(f, x, (float(a), float(b)), solver="bisect")
                rtxt = num_str(r, 10)[0]
            except Exception:
                rtxt = None
            res.add(T("Conclusion"), [note(T("f est continue sur [%(a)s, %(b)s] et f(%(a)s), f(%(b)s) sont de signes contraires : "
                                             "f s'annule au moins une fois sur ]%(a)s, %(b)s[.", a=a, b=b))]
                    + ([item(latex=rf"{tex(x)} \approx {rtxt}", text=f"{x} ≈ {rtxt}", caption=T("une solution (dichotomie)"))] if rtxt else []),
                    primary=True)
            d = sp.diff(f, x)
            sgn = {sp.sign(sp.N(d.subs(x, a + (b - a) * k / 20))) for k in range(21)}
            if sgn <= {1} or sgn <= {-1}:
                res.add(T("Unicité"), note(T("f est strictement monotone sur l'intervalle : la solution est unique.")))
        else:
            res.add(T("Conclusion"), note(T("f(%(a)s) et f(%(b)s) sont de même signe : le théorème ne permet pas de conclure à l'existence d'un zéro.",
                                            a=a, b=b)), primary=True)
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)], xrange=(float(a), float(b))))
        return True
    # one-sided limits
    m = (re.match(r"^(?:la\s+)?limite\s+[aà]\s+(gauche|droite)\s+de\s+(.+?)\s+(?:en|quand\s+[a-z]\s+tend\s+vers)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(left|right)(?:-hand(?:ed)?)?\s+limit\s+of\s+(.+?)\s+(?:at|as\s+[a-z]\s*(?:->|→|approaches)\s*)\s*(.+)$", q, re.I))
    if m:
        side = "-" if m.group(1).lower() in ("gauche", "left") else "+"
        f = parse_math(m.group(2))
        x = pick_var(f)
        a = parse_math(m.group(3))
        v = sp.limit(f, x, a, side)
        res.interpretation(rf"\lim_{{{tex(x)} \to {tex(a)}^{{{side}}}}} {tex(parse_display(m.group(2)))}",
                           f"lim({x}→{a}{'⁻' if side == '-' else '⁺'}) {m.group(2)}")
        res.add(T("Limite"), item(latex=rf"\lim_{{{tex(x)} \to {tex(a)}^{{{side}}}}} {tex(f)} = {tex(v)}", text=txt(v)), primary=True)
        other = sp.limit(f, x, a, "+" if side == "-" else "-")
        res.add(T("Autre côté"), item(latex=rf"\lim_{{{tex(x)} \to {tex(a)}^{{{'+' if side == '-' else '-'}}}}} {tex(f)} = {tex(other)}",
                                      text=txt(other)))
        return True
    # comparative growth
    m = re.match(r"^(?:croissances?\s+compar[eé]es?|comparative\s+growth)\s+(?:de\s+)?(.+?)\s+(?:en|at|quand\s+[a-z]\s+tend\s+vers)\s+(.+)$", q, re.I)
    if m:
        f = parse_math(m.group(1))
        x = pick_var(f)
        a = parse_math(m.group(2).replace("+oo", "oo").replace("+∞", "oo"))
        v = sp.limit(f, x, a)
        res.interpretation(rf"\lim_{{{tex(x)} \to {tex(a)}}} {tex(parse_display(m.group(1)))}", f"lim({x}→{a}) {m.group(1)}")
        res.add(T("Limite"), item(latex=tex(v), text=txt(v)), primary=True)
        res.add(T("Règle"), note(T("En +∞, l'exponentielle l'emporte sur toute puissance, et toute puissance sur le logarithme.")))
        return True
    return False


# ================================================================== analysis, numerical methods, optimisation problems

def _real_eval(f, x, v):
    return float(sp.N(f.subs(x, v), 17))


def _discrete_convolution(f, g, m, res):
    """Convolution of two finite sequences: (x * h)[n] = Σ x[k] h[n − k]."""
    xs = list(f) if isinstance(f, (tuple, list)) else [f]
    hs = list(g) if isinstance(g, (tuple, list)) else [g]
    if not all(isinstance(v, sp.Basic) and v.is_number for v in xs + hs) or len(xs) + len(hs) > 40:
        raise ParseError(T("Deux suites finies de nombres sont attendues, par ex. « convolution de 1, 2, 3 et 1, 1 »."))
    xs, hs = [sp.nsimplify(v) for v in xs], [sp.nsimplify(v) for v in hs]
    N = len(xs) + len(hs) - 1
    ys = [sum((xs[k] * hs[n - k] for k in range(len(xs)) if 0 <= n - k < len(hs)), sp.Integer(0)) for n in range(N)]
    res.interpretation(rf"x = ({', '.join(tex(v) for v in xs)}),\quad h = ({', '.join(tex(v) for v in hs)})",
                       f"x = ({', '.join(txt(v) for v in xs)}), h = ({', '.join(txt(v) for v in hs)})")
    res.add(T("Convolution discrète"), item(latex=r"x * h = (" + ", ".join(tex(v) for v in ys) + ")", text="x * h = (" + ", ".join(txt(v) for v in ys) + ")"),
            primary=True)
    rows = []
    for n in range(N):
        terms = [(k, n - k) for k in range(len(xs)) if 0 <= n - k < len(hs)]
        rows.append(item(latex=rf"y_{{{n}}} = " + " + ".join(rf"{tex(xs[k])} \cdot {tex(hs[j])}" for k, j in terms) + rf" = {tex(ys[n])}",
                         text=f"y{n} = " + " + ".join(f"{txt(xs[k])}·{txt(hs[j])}" for k, j in terms) + f" = {txt(ys[n])}"))
    res.add(T("Calcul"), rows + [note(T("y[n] = Σ x[k] h[n − k] ; la longueur du résultat est %(a)s + %(b)s − 1 = %(n)s, comme pour le produit des polynômes "
                                        "de coefficients x et h.", a=len(xs), b=len(hs), n=N))])
    return True


def handle_analysis_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # curvature of y = f(x) at a point
    m = (re.match(r"^(?:la\s+)?(?:courbure|rayon\s+de\s+courbure)\s+(?:de\s+|du\s+graphe\s+de\s+)?(.+?)\s+(?:en|au\s+point)\s+(?:x\s*=\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:curvature|radius\s+of\s+curvature)\s+of\s+(.+?)\s+at\s+(?:x\s*=\s*)?(.+)$", q, re.I))
    if m:
        f, x, text = _one_var(m.group(1))
        a = parse_math(m.group(2))
        if not (getattr(a, "is_number", False) and a.is_real):
            return False
        d1, d2 = sp.diff(f, x), sp.diff(f, x, 2)
        k = sp.simplify(sp.Abs(d2) / (1 + d1**2) ** sp.Rational(3, 2))
        ka = sp.nsimplify(sp.simplify(k.subs(x, a)))
        res.interpretation(rf"\kappa\ \text{{{T('de')}}}\ y = {tex(parse_display(text))},\quad {tex(x)} = {tex(a)}", f"κ, y = {text}, {x} = {a}")
        res.add(T("Courbure"), eq_item(Symbol("κ"), ka), primary=True)
        if ka != 0:
            res.add(T("Rayon de courbure"), eq_item(Symbol("R"), sp.nsimplify(1 / ka)))
        res.add(T("Formule"), item(latex=r"\kappa = \frac{|y''|}{\left(1 + y'^2\right)^{3/2}} = " + tex(k),
                                   text=f"κ = |y''| / (1 + y'²)^(3/2) = {txt(k)}"))
        return True
    # residues and poles
    m = (re.match(r"^(?:le\s+)?r[eé]sidus?\s+(?:de\s+)?(.+?)\s+(?:en|au\s+point)\s+(?:z\s*=\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?residues?\s+of\s+(.+?)\s+at\s+(?:z\s*=\s*)?(.+)$", q, re.I))
    if m:
        f = parse_math(m.group(1))
        z = pick_var(f, ("z", "x"))
        a = parse_math(m.group(2))
        r = sp.simplify(sp.residue(f, z, a))
        res.interpretation(rf"\operatorname{{Res}}\left({tex(f)},\ {tex(a)}\right)", f"Res({m.group(1)}, {m.group(2)})")
        res.add(T("Résidu"), item(r), primary=True)
        try:
            ser = sp.series(f, z, a, 2)
            res.add(T("Développement de Laurent"), item(latex=tex(ser), text=txt(ser)))
        except Exception:
            pass
        res.add(T("Définition"), note(T("Le résidu est le coefficient de 1/(z − a) dans le développement de Laurent en a.")))
        return True
    m = (re.match(r"^(?:the\s+)?poles\s+of\s+(.+)$", q, re.I) or re.match(r"^(?:les\s+)?p[oô]les\s+(?:de\s+)?(.+)$", q, re.I))
    if m:
        f = parse_math(m.group(1))
        z = pick_var(f, ("z", "x"))
        num, den = sp.fraction(sp.together(f))
        if not den.has(z):
            res.interpretation(tex(f), m.group(1))
            res.add(T("Pôles"), note(T("Aucun pôle.")), primary=True)
            return True
        if not den.is_polynomial(z):
            return False
        roots = sp.roots(sp.Poly(den, z))
        rows = []
        for r_, k in roots.items():
            mult = k - (sp.roots(sp.Poly(num, z)).get(r_, 0) if num.is_polynomial(z) and num.has(z) else 0)
            if mult <= 0:
                continue
            resid = sp.simplify(sp.residue(f, z, r_))
            rows.append(item(latex=rf"{tex(z)} = {tex(r_)}:\ \text{{{T('ordre')}}}\ {mult},\ \operatorname{{Res}} = {tex(resid)}",
                             text=f"{z} = {txt(r_)}{colon()}{T('ordre')} {mult}, Res = {txt(resid)}"))
        res.interpretation(tex(f), m.group(1))
        res.add(T("Pôles"), rows or note(T("Aucun pôle.")), primary=True)
        return True
    # Euler's beta function
    m = re.match(r"^(?:la\s+fonction\s+)?b[eê]ta\s*\(\s*(.+?)\s*,\s*(.+?)\s*\)$", q, re.I)
    if m:
        a, b = parse_math(m.group(1)), parse_math(m.group(2))
        v = sp.simplify(sp.gamma(a) * sp.gamma(b) / sp.gamma(a + b))
        res.interpretation(rf"\mathrm{{B}}\left({tex(a)}, {tex(b)}\right)", f"B({a}, {b})")
        res.add(T("Résultat"), eq_item(sp.Symbol("B"), v), primary=True)
        res.add(T("Formule"), item(latex=r"\mathrm{B}(a, b) = \frac{\Gamma(a)\,\Gamma(b)}{\Gamma(a + b)} = \int_0^1 t^{a-1} (1 - t)^{b-1}\,dt",
                                   text="B(a, b) = Γ(a)Γ(b)/Γ(a + b)"))
        return True
    # Z-transform
    m = (re.match(r"^(?:la\s+)?transform[eé]e\s+en\s+z\s+(?:de\s+|d'\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?z[- ]transform\s+(?:of\s+)?(.+)$", q, re.I))
    if m:
        f = parse_math(m.group(1))
        n = Symbol("n", integer=True, nonnegative=True)
        fs = f.free_symbols
        if Symbol("n") in fs:            # other letters are parameters: a^n, sin(w n)
            f = f.subs(Symbol("n"), n)
        elif len(fs) > 1:
            raise ParseError(T("Une suite de la variable n est attendue."))
        elif fs:
            f = f.subs(next(iter(fs)), n)
        z = Symbol("z")
        Fz = sp.summation(f * z**(-n), (n, 0, oo))
        if isinstance(Fz, sp.Piecewise):
            Fz = Fz.args[0][0]
        if Fz.has(sp.Sum):
            res.interpretation(rf"\mathcal{{Z}}\{{{tex(f)}\}}", f"Z({m.group(1)})")
            res.add(T("Résultat"), note(T("Pas de forme close trouvée.")), primary=True)
            return True
        Fz = sp.simplify(Fz)
        res.interpretation(rf"\mathcal{{Z}}\left\{{{tex(f)}\right\}}(z) = \sum_{{n=0}}^{{\infty}} {tex(f)}\, z^{{-n}}", f"Z({m.group(1)})")
        res.add(T("Résultat"), item(latex=rf"\mathcal{{Z}}\left\{{{tex(f)}\right\}}(z) = {tex(Fz)}", text=txt(Fz)), primary=True)
        res.add(T("Remarque"), note(T("Transformée unilatérale ; la série converge pour |z| assez grand (à l'extérieur du plus grand pôle).")))
        return True
    # convolution
    m = (re.match(r"^(?:le\s+)?(?:produit\s+de\s+)?convolution\s+(?:de\s+)?(.+?)\s+(?:et|par|\*)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?convolution\s+(?:of\s+)?(.+?)\s+(?:and|with|\*)\s+(.+)$", q, re.I))
    if m:
        f, g = parse_math(m.group(1)), parse_math(m.group(2))
        if isinstance(f, (tuple, list)) or isinstance(g, (tuple, list)):
            return _discrete_convolution(f, g, m, res)
        t = pick_var(f + g, ("t", "x"))
        tau = Symbol("tau")
        integrand = f.subs(t, tau) * g.subs(t, t - tau)
        c = sp.integrate(integrand, (tau, 0, t))
        if c.has(Integral):
            raise ParseError(T("Pas de forme close trouvée."))
        c = sp.simplify(c)
        c2 = sp.expand(sp.expand_trig(c))
        if sp.count_ops(c2) <= sp.count_ops(c) + 2:
            c = c2
        res.interpretation(rf"({tex(f)}) * ({tex(g)})", f"({m.group(1)}) * ({m.group(2)})")
        res.add(T("Résultat"), item(latex=rf"(f * g)({tex(t)}) = \int_0^{{{tex(t)}}} {tex(integrand)}\, d\tau = {tex(c)}", text=txt(c)),
                primary=True)
        res.add(T("Convention"), note(T("Convolution causale (fonctions nulles pour t < 0), celle de la transformée de Laplace : "
                                        "L(f * g) = L(f) · L(g).")))
        res.pod(T("Tracé"), lambda: plotting.line_plot(t, [(tex(c), c)], xrange=(0, 6)), budget=4)
        return True
    # fixed point
    m = (re.match(r"^(?:le\s+)?points?\s+fixes?\s+(?:de\s+|d'\s*)?(.+?)(?:\s+(?:en\s+partant\s+de|avec)\s+(?:x0?\s*=\s*)?(.+))?$", q, re.I)
         or re.match(r"^(?:the\s+)?fixed\s+points?\s+(?:of\s+)?(.+?)(?:\s+(?:starting\s+(?:at|from)|with)\s+(?:x0?\s*=\s*)?(.+))?$", q, re.I))
    if m:
        f, x, text = _one_var(m.group(1))
        x0 = float(parse_math(m.group(2))) if m.group(2) else 1.0
        res.interpretation(rf"{tex(parse_display(text))} = {tex(x)}", f"{text} = {x}")
        exact = None
        try:
            sols = sp.solveset(sp.Eq(f, x), x, S.Reals)
            if isinstance(sols, sp.FiniteSet) and len(sols) <= 6:
                exact = sorted(sols, key=lambda v: float(v))
        except Exception:
            pass
        rows, xn, ok = [], x0, False
        for k in range(60):
            nxt = _real_eval(f, x, xn)
            if not math.isfinite(nxt):
                break
            if k < 12:
                rows.append((k + 1, nxt))
            if abs(nxt - xn) < 1e-13:
                ok = True
                xn = nxt
                break
            xn = nxt
        if exact:
            res.add(T("Points fixes"), [item(latex=rf"{tex(x)} = {tex(v)}" + ("" if v.is_Rational else rf" \approx {float(v):.12g}"),
                                             text=f"{x} = {txt(v)}") for v in exact], primary=True)
        else:
            try:
                root = sp.nsolve(f - x, x, x0 if not ok else xn)
                res.add(T("Point fixe"), item(latex=rf"{tex(x)} \approx {float(root):.15g}", text=f"{x} ≈ {float(root):.15g}"), primary=True)
                xn, ok = float(root), True
            except Exception:
                if not ok:
                    raise ParseError(T("Aucun point fixe trouvé."))
                res.add(T("Point fixe"), item(latex=rf"{tex(x)} \approx {xn:.15g}", text=f"{x} ≈ {xn:.15g}"), primary=True)
        res.add(T("Itérations x_{n+1} = f(x_n)"), [item(latex=rf"x_{{{k}}} = {v:.12g}", text=f"x{k} = {v:.12g}") for k, v in rows],)
        if ok:
            dv = abs(_real_eval(sp.diff(f, x), x, xn))
            res.add(T("Stabilité"), note(T("|f'(x*)| ≈ %(d)s < 1 : point fixe attractif.", d=f"{dv:.4g}") if dv < 1 else
                                         T("|f'(x*)| ≈ %(d)s ≥ 1 : point fixe répulsif ou neutre.", d=f"{dv:.4g}")))
        return True
    # Euler's method
    m = (re.match(r"^(?:la\s+)?m[eé]thode\s+d'\s*euler\s+(?:pour\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?euler(?:'s)?\s+method\s+(?:for\s+)?(.+)$", q, re.I))
    if m:
        body = m.group(1)
        body = re.sub(r"\bdy\s*/\s*dx\b", "y'", body)
        mh = re.search(r"\bh\s*=\s*([0-9.,/]+?)(?=\s*(?:,|;|$|\s+(?:to|jusqu|until|up|and|et|with|avec)\b))", body)
        mend = re.search(r"(?:jusqu'[aà]|to|until|up\s+to)\s+(?:x\s*=\s*)?(-?[0-9.,/]+)\s*$", body, re.I)
        msteps = re.search(r"[,;]?\s*(?:(?:with|avec|in|en)\s+)?(\d+)\s+(?:steps|pas|it[ée]rations?|iterations?)\s*$", body, re.I)
        if mh and not mend and msteps:
            body = body[:msteps.start()]
            mx0 = re.search(r"\by\s*\(\s*(-?[0-9.,/]+)\s*\)\s*=", body)
            x_end_val = (sp.nsimplify(mx0.group(1)) if mx0 else 0) + int(msteps.group(1)) * sp.nsimplify(mh.group(1).replace(",", "."))
            body = body.rstrip(" ,;") + f" to {x_end_val}"
            mh = re.search(r"\bh\s*=\s*([0-9.,/]+?)(?=\s*(?:,|;|$|\s+(?:to|jusqu|until|up|and|et|with|avec)\b))", body)
            mend = re.search(r"(?:jusqu'[aà]|to|until|up\s+to)\s+(?:x\s*=\s*)?(-?[0-9.,/]+)\s*$", body, re.I)
        if not mh or not mend:
            raise ParseError(T("Précisez le pas et la fin, par ex. « méthode d'Euler y' = y, y(0) = 1, h = 0.1 jusqu'à 1 »."))
        h = float(parse_math(mh.group(1).replace(",", ".")))
        x_end = float(parse_math(mend.group(1).replace(",", ".")))
        core = body[:min(mh.start(), mend.start())].strip().rstrip(",;")
        parts = [p.strip() for p in split_top(core, (",", ";")) if p.strip()]
        mi = next((re.match(r"^y\s*\(\s*(.+?)\s*\)\s*=\s*(.+)$", p) for p in parts if re.match(r"^y\s*\(", p)), None)
        eqp = next((p for p in parts if "'" in p), None)
        if not mi or not eqp:
            raise ParseError(T("Précisez l'équation et la condition initiale, par ex. « y' = y, y(0) = 1 »."))
        rhs = eqp.split("=", 1)[1]
        x, y = Symbol("x"), Symbol("y")
        F = parse_math(rhs)
        x0, y0 = float(parse_math(mi.group(1))), float(parse_math(mi.group(2)))
        nsteps = int(round((x_end - x0) / h))
        if h <= 0 or nsteps <= 0 or nsteps > 2000:
            raise ParseError(T("Pas invalide (au plus 2000 pas)."))
        fn = sp.lambdify((x, y), F, "math")
        xs, ys = [x0], [y0]
        for k in range(nsteps):
            ys.append(ys[-1] + h * fn(xs[-1], ys[-1]))
            xs.append(x0 + (k + 1) * h)
        res.interpretation(rf"y' = {tex(F)},\quad y({tex(sp.nsimplify(x0))}) = {tex(sp.nsimplify(y0))},\quad h = {tex(sp.nsimplify(h))}",
                           f"y' = {txt(F)}, y({x0:g}) = {y0:g}, h = {h:g}")
        res.add(T("Valeur approchée"), item(latex=rf"y({x_end:g}) \approx {ys[-1]:.10g}", text=f"y({x_end:g}) ≈ {ys[-1]:.10g}"), primary=True)
        res.add(T("Schéma"), item(latex=r"y_{n+1} = y_n + h\, f(x_n, y_n),\quad x_{n+1} = x_n + h", text="y_{n+1} = y_n + h f(x_n, y_n)"))
        shown = list(range(min(len(xs), 11))) if len(xs) <= 11 else list(range(6)) + list(range(len(xs) - 3, len(xs)))
        res.add(T("Itérations"), [item(latex=rf"x_{{{k}}} = {xs[k]:.6g},\quad y_{{{k}}} \approx {ys[k]:.8g}",
                                       text=f"x{k} = {xs[k]:.6g}, y{k} ≈ {ys[k]:.8g}") for k in shown])
        exact = {}

        def compare():
            Y = sp.Function("y")
            sol = sp.dsolve(sp.Eq(Y(x).diff(x), F.subs(y, Y(x))), Y(x), ics={Y(sp.nsimplify(x0)): sp.nsimplify(y0)})
            ex = sol.rhs
            exact["f"] = ex
            v = float(sp.N(ex.subs(x, sp.nsimplify(x_end))))
            return [item(latex=rf"y = {tex(ex)},\quad y({x_end:g}) = {v:.10g}", text=f"y = {txt(ex)}, y({x_end:g}) = {v:.10g}"),
                    item(latex=rf"\text{{{T('erreur')}}} \approx {abs(v - ys[-1]):.3g}", text=f"{T('erreur')} ≈ {abs(v - ys[-1]):.3g}")]

        res.pod(T("Comparaison avec la solution exacte"), compare, budget=6)

        def plot():
            series = [(rf"\text{{{T('Euler')}}}", ys)]
            if "f" in exact:
                fx = sp.lambdify(x, exact["f"], "math")
                series.append((rf"\text{{{T('exacte')}}}", [fx(v) for v in xs]))
            return plotting.arrays_line_plot("x", xs, series)

        res.pod(T("Tracé"), plot, budget=4)
        return True
    # bisection
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode\s+de\s+(?:la\s+)?)?dichotomie\s+(?:pour\s+|sur\s+)?(.+?)\s+(?:sur|dans|entre)\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]$", q, re.I)
         or re.match(r"^(?:the\s+)?bisection(?:\s+method)?\s+(?:for\s+|on\s+)?(.+?)\s+(?:on|in|over)\s+\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]$", q, re.I))
    if m:
        text = m.group(1)
        rel = split_relation(text)
        f = parse_math(rel[0]) - parse_math(rel[2]) if rel else parse_math(_function_text(text))
        fs = f.free_symbols
        if len(fs) != 1:
            raise ParseError(T("Une fonction d'une variable est attendue."))
        x = next(iter(fs))
        a, b = float(parse_math(m.group(2))), float(parse_math(m.group(3)))
        fa, fb = _real_eval(f, x, a), _real_eval(f, x, b)
        res.interpretation(rf"{tex(f)} = 0,\quad {tex(x)} \in [{a:g}, {b:g}]", f"{txt(f)} = 0, {x} ∈ [{a:g}, {b:g}]")
        if fa * fb > 0:
            res.add(T("Résultat"), note(T("f(a) et f(b) ont le même signe : la dichotomie ne s'applique pas sur cet intervalle.")), primary=True)
            return True
        rows = []
        for k in range(60):
            mid = (a + b) / 2
            fm = _real_eval(f, x, mid)
            rows.append((k + 1, a, b, mid, fm))
            if fm == 0 or (b - a) / 2 < 1e-12:
                break
            if fa * fm < 0:
                b, fb = mid, fm
            else:
                a, fa = mid, fm
        res.add(T("Racine approchée"), item(latex=rf"{tex(x)} \approx {rows[-1][3]:.12g}", text=f"{x} ≈ {rows[-1][3]:.12g}"), primary=True)
        res.add(T("Itérations"), [item(latex=rf"{k}:\ [{a_:.8g},\ {b_:.8g}],\ m = {m_:.10g},\ f(m) \approx {fm_:.3g}",
                                       text=f"{k}{colon()}[{a_:.8g}, {b_:.8g}], m = {m_:.10g}, f(m) ≈ {fm_:.3g}") for k, a_, b_, m_, fm_ in rows[:12]])
        res.add(T("Principe"), note(T("À chaque étape, on coupe l'intervalle en deux et on garde la moitié où f change de signe ; "
                                      "l'erreur est divisée par 2 à chaque itération (%(n)s itérations ici).", n=len(rows))))
        return True
    # integrals over R^2, R^3, or a box [a, b]^n
    m = (re.match(r"^(?:l'\s*)?int[eé]grale\s+(double\s+|triple\s+)?(?:de\s+)?(.+?)\s+sur\s+(r\s*\^\s*[23]|ℝ\s*\^?\s*[²³23]|\[.+?\]\s*\^\s*[23]|"
                  r"\[.+?\](?:\s*[x×]\s*\[.+?\])+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(double\s+|triple\s+)?integral\s+(?:of\s+)?(.+?)\s+over\s+(r\s*\^\s*[23]|ℝ\s*\^?\s*[²³23]|\[.+?\]\s*\^\s*[23]|"
                     r"\[.+?\](?:\s*[x×]\s*\[.+?\])+)$", q, re.I))
    if m:
        f = parse_math(m.group(2))
        dom = m.group(3).strip()
        if re.match(r"^(?:r|ℝ)", dom, re.I):
            n = 3 if re.search(r"[3³]", dom) else 2
            box = [(-oo, oo)] * n
        elif re.search(r"\]\s*\^\s*([23])$", dom):
            n = int(re.search(r"\]\s*\^\s*([23])$", dom).group(1))
            inner = re.match(r"^\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]", dom)
            box = [(parse_math(inner.group(1)), parse_math(inner.group(2)))] * n
        else:
            box = [(parse_math(a), parse_math(b)) for a, b in re.findall(r"\[\s*(.+?)\s*[,;]\s*(.+?)\s*\]", dom)]
            n = len(box)
        V = [Symbol(v) for v in ("x", "y", "z")[:n]]
        if n not in (2, 3) or not f.free_symbols <= set(V):
            raise ParseError(T("Variables attendues : x, y (et z)."))
        val = sp.integrate(f, *[(v, a, b) for v, (a, b) in zip(V, box)])
        sign = r"\iint" if n == 2 else r"\iiint"
        dom_tex = (r"\mathbb{R}^{" + str(n) + "}") if box[0][0] == -oo else r" \times ".join(f"[{tex(a)}, {tex(b)}]" for a, b in box)
        res.interpretation(rf"{sign}_{{{dom_tex}}} {tex(f)}\, " + r"\,".join(f"d{v}" for v in V), T("∫ %(f)s sur %(d)s", f=m.group(2), d=dom))
        if val.has(Integral):
            num = sp.Integral(f, *[(v, a, b) for v, (a, b) in zip(V, box)]).evalf(12)
            res.add(T("Valeur approchée"), item(latex=rf"\approx {tex(num)}", text=f"≈ {num}"), primary=True)
        else:
            res.add(T("Résultat"), eq_item(Symbol("I"), sp.simplify(val)), primary=True)
        if box[0][0] == -oo and n == 2 and sp.simplify(f - sp.exp(-V[0]**2 - V[1]**2)) == 0:
            res.add(T("Méthode"), note(T("En coordonnées polaires : ∫∫ e^(−r²) r dr dθ = 2π · 1/2 = π ; c'est le carré de l'intégrale de Gauss.")))
        return True
    # tangent plane
    m = (re.match(r"^(?:le\s+|l'\s*[eé]quation\s+du\s+)?plan\s+tangent\s+(?:[aà]\s+|de\s+)?(?:la\s+surface\s+)?(.+?)\s+(?:en|au\s+point)\s+(\(.+\))$", q, re.I)
         or re.match(r"^(?:the\s+)?tangent\s+plane\s+(?:to|of)\s+(?:the\s+surface\s+)?(.+?)\s+at\s+(?:the\s+point\s+)?(\(.+\))$", q, re.I))
    if m:
        text = m.group(1)
        x, y, z = Symbol("x"), Symbol("y"), Symbol("z")
        rel = split_relation(text)
        if rel and rel[0].strip() == "z":
            f = parse_math(rel[2])
            P = _point(m.group(2), 2) or (_point(m.group(2), 3) or [None, None])[:2]
            if P is None or None in P:
                raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=2))
            a, b = P
            c = sp.simplify(f.subs({x: a, y: b}))
            fx, fy = sp.simplify(sp.diff(f, x).subs({x: a, y: b})), sp.simplify(sp.diff(f, y).subs({x: a, y: b}))
            plane = sp.expand(c + fx * (x - a) + fy * (y - b))
            res.interpretation(rf"z = {tex(f)},\quad ({tex(a)}, {tex(b)})", f"z = {txt(f)}, ({a}, {b})")
            res.add(T("Plan tangent"), item(latex=rf"z = {tex(plane)}", text=f"z = {txt(plane)}"), primary=True)
            res.add(T("Formule"), item(latex=rf"z = f(a, b) + f_x(a, b)(x - a) + f_y(a, b)(y - b),\quad f({tex(a)}, {tex(b)}) = {tex(c)},\ "
                                             rf"f_x = {tex(fx)},\ f_y = {tex(fy)}",
                                       text=f"z = f(a,b) + fx (x − a) + fy (y − b), f = {c}, fx = {fx}, fy = {fy}"))
            res.add(T("Vecteur normal"), item(latex=tex(sp.Tuple(fx, fy, -1)), text=str((fx, fy, -1))))
            return True
        F = parse_math(rel[0]) - parse_math(rel[2]) if rel else parse_math(text)
        P = _point(m.group(2), 3)
        if P is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=3))
        sub = dict(zip((x, y, z), P))
        if sp.simplify(F.subs(sub)) != 0:
            raise ParseError(T("Le point n'est pas sur la surface."))
        grad = [sp.simplify(sp.diff(F, v).subs(sub)) for v in (x, y, z)]
        plane = sp.expand(sum((g * (v - p) for g, v, p in zip(grad, (x, y, z), P)), S.Zero))
        res.interpretation(rf"{tex(F)} = 0,\quad {tex(sp.Tuple(*P))}", f"{txt(F)} = 0, {tuple(P)}")
        res.add(T("Plan tangent"), item(latex=rf"{tex(plane)} = 0", text=f"{txt(plane)} = 0"), primary=True)
        res.add(T("Vecteur normal"), item(latex=rf"\nabla F = {tex(sp.Tuple(*grad))}", text=str(tuple(grad))))
        return True
    # directional derivative
    m = (re.match(r"^(?:la\s+)?d[eé]riv[eé]e\s+directionnelle\s+(?:de\s+)?(.+?)\s+(?:en|au\s+point)\s+(\(.+?\))\s+(?:selon|dans\s+la\s+direction(?:\s+de)?|suivant)\s+(\(.+?\))$", q, re.I)
         or re.match(r"^(?:the\s+)?directional\s+derivative\s+of\s+(.+?)\s+at\s+(\(.+?\))\s+(?:along|in\s+(?:the\s+)?direction(?:\s+of)?|towards)\s+(\(.+?\))$", q, re.I))
    if m:
        f = parse_math(_function_text(m.group(1)))
        V = sorted(f.free_symbols, key=str)
        n = len(V)
        P, U = _point(m.group(2), n), _point(m.group(3), n)
        if P is None or U is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=n))
        grad = [sp.simplify(sp.diff(f, v).subs(dict(zip(V, P)))) for v in V]
        normU = sp.sqrt(sum(u**2 for u in U))
        val = sp.nsimplify(sp.simplify(sum((g * u for g, u in zip(grad, U)), S.Zero) / normU))
        res.interpretation(rf"D_{{u}} f\,{tex(sp.Tuple(*P))},\quad f = {tex(f)},\ u = {tex(sp.Tuple(*U))}", f"D_u f, f = {txt(f)}")
        res.add(T("Dérivée directionnelle"), eq_item(Symbol("D_u f"), val), primary=True)
        res.add(T("Calcul"), item(latex=rf"\nabla f = {tex(sp.Tuple(*grad))},\quad D_u f = \nabla f \cdot \frac{{u}}{{\|u\|}} = "
                                        rf"\frac{{{tex(sum((g * u for g, u in zip(grad, U)), S.Zero))}}}{{{tex(normU)}}}",
                                  text=f"∇f = {tuple(grad)}, D_u f = ∇f · u/‖u‖"))
        gmax = sp.sqrt(sum(g**2 for g in grad))
        res.add(T("Pente maximale"), note(T("La dérivée directionnelle est maximale dans la direction du gradient : ‖∇f‖ = %(g)s.", g=txt(gmax))))
        return True
    # Gaussian integral
    if re.match(r"^(?:l'\s*)?int[eé]grale\s+de\s+gauss$|^(?:the\s+)?gaussian\s+integral$", low):
        x = Symbol("x")
        res.interpretation(r"\int_{-\infty}^{\infty} e^{-x^2}\,dx", "∫ e^(−x²) dx")
        res.add(T("Résultat"), item(latex=r"\int_{-\infty}^{\infty} e^{-x^2}\,dx = \sqrt{\pi}", text="√π"), primary=True)
        res.add(T("Approximation décimale"), item(latex=r"\approx 1.7724538509055160273", text="≈ 1.7724538509"))
        res.add(T("Démonstration"), note(T("On calcule I² = ∫∫ e^(−x² − y²) dx dy en coordonnées polaires : "
                                           "∫₀^{2π} ∫₀^∞ e^(−r²) r dr dθ = π, donc I = √π.")))
        res.add(T("Forme générale"), item(latex=r"\int_{-\infty}^{\infty} e^{-a x^2}\,dx = \sqrt{\frac{\pi}{a}}", text="√(π/a)"))
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [("e^{-x^2}", sp.exp(-x**2))], xrange=(-3, 3), fill=(-3, 3)), budget=4)
        return True
    # closest point on a line / plane
    m = (re.match(r"^(?:le\s+)?point\s+(?:le\s+plus\s+proche\s+de|de\s+la\s+droite\s+le\s+plus\s+proche\s+de)\s+(\(.+?\))\s+sur\s+(?:la\s+droite|le\s+plan)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:closest|nearest)\s+point\s+(?:to|from)\s+(\(.+?\))\s+on\s+the\s+(?:line|plane)\s+(.+)$", q, re.I))
    if m:
        return handle_linear_algebra_more(f"distance du point {m.group(1)} à la droite {m.group(2)}", res) and _promote(res, T("Projeté orthogonal"))
    # word problems: rectangle of given perimeter, open box from a square sheet
    m = (re.match(r"^(?:le\s+)?rectangle\s+d'aire\s+maximale?\s+(?:de|pour\s+un|avec\s+un)\s+p[eé]rim[eè]tre\s+(?:de\s+|donn[eé]\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?rectangle\s+(?:of|with)\s+(?:the\s+)?maximum\s+area\s+(?:with|for|of)\s+(?:a\s+)?perimeter\s+(?:of\s+)?(.+)$", q, re.I))
    if m:
        P = parse_math(m.group(1))
        x = Symbol("x", positive=True)
        A = x * (P / 2 - x)
        res.interpretation(rf"A(x) = x\left(\frac{{{tex(P)}}}{{2}} - x\right),\quad 0 < x < {tex(P / 2)}", f"A(x) = x({P}/2 − x)")
        res.add(T("Résultat"), note(T("Le rectangle optimal est un carré de côté %(c)s, d'aire %(a)s.", c=txt(P / 4), a=txt(P**2 / 16))),
                primary=True)
        res.add(T("Calcul"), item(latex=rf"A'(x) = {tex(sp.diff(A, x))} = 0 \iff x = {tex(P / 4)},\quad A = {tex(P**2 / 16)}",
                                  text=f"A'(x) = {txt(sp.diff(A, x))} = 0 ⇒ x = {txt(P / 4)}"))
        return True
    m = (re.match(r"^(?:la\s+)?bo[iî]te\s+(?:sans\s+couvercle\s+)?de\s+volume\s+maxim(?:al|um)\s+(?:d[eé]coup[eé]e\s+)?dans\s+un\s+carr[eé]\s+de\s+(?:c[oô]t[eé]\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:open\s+)?box\s+of\s+maximum\s+volume\s+(?:made\s+)?from\s+a\s+(?:square\s+(?:sheet\s+)?(?:of\s+side\s+)?)?(.+?)(?:\s+by\s+.+?)?(?:\s+square)?$", q, re.I))
    if m:
        a = parse_math(m.group(1))
        x = Symbol("x", positive=True)
        V = x * (a - 2 * x) ** 2
        xo = a / 6
        res.interpretation(rf"V(x) = x\,({tex(a)} - 2x)^2,\quad 0 < x < {tex(a / 2)}", f"V(x) = x({a} − 2x)²")
        res.add(T("Résultat"), note(T("On découpe des carrés de côté %(x)s aux coins : volume maximal %(v)s.", x=txt(xo), v=txt(V.subs(x, xo)))),
                primary=True)
        res.add(T("Calcul"), item(latex=rf"V'(x) = {tex(sp.factor(sp.diff(V, x)))} = 0 \iff x = {tex(xo)}",
                                  text=f"V'(x) = {txt(sp.factor(sp.diff(V, x)))} = 0 ⇒ x = {txt(xo)}"))
        res.pod(T("Tracé"), lambda: plotting.line_plot(Symbol("x"), [("V(x)", V.subs(x, Symbol("x")))], xrange=(0, float(a / 2))), budget=4)
        return True
    return False


def _promote(res, title):
    """Make the pod called ``title`` the primary one (first after the interpretation)."""
    for p in res.pods:
        p["primary"] = p["title"] == title
    idx = next((i for i, p in enumerate(res.pods) if p["title"] == title), None)
    if idx is not None:
        res.pods.insert(1, res.pods.pop(idx))
    return True


# ================================================================== special functions, infinite products

def _special_function_value(low, res):
    """« fonction de Bessel J0(2) », « W de Lambert de 1 », « intégrale elliptique K(1/2) »: rewritten as functions."""
    expr = None
    m = re.match(r"^(?:la\s+|the\s+)?(?:fonction\s+de\s+bessel|bessel(?:\s+function)?)\s+(?:de\s+premi[eè]re\s+esp[eè]ce\s+|of\s+the\s+first\s+kind\s+)?"
                 r"([jyik])_?\{?(\d+)\}?\s*\((.+)\)$", low)
    if m:
        expr = f"bessel{m.group(1)}({m.group(2)}, {m.group(3)})"
    m = m or re.match(r"^(?:la\s+)?(?:fonction\s+)?(?:w\s+de\s+lambert|lambert\s*w|lambert\s+w\s+function)\s*(?:de\s+|d'\s*|of\s+|en\s+|at\s+)?(.+)$", low)
    if m and expr is None:
        expr = f"LambertW({m.group(1)})"
    m2 = re.match(r"^(?:l'\s*|the\s+)?(?:int[eé]grale\s+elliptique(?:\s+compl[eè]te)?(?:\s+de\s+(?:premi[eè]re|seconde|deuxi[eè]me)\s+esp[eè]ce)?|"
                  r"(?:complete\s+)?elliptic(?:\s+integral)?(?:\s+of\s+the\s+(?:first|second)\s+kind)?)\s+([ke])\s*\((.+)\)$", low)
    if m2:
        expr = f"elliptic_{m2.group(1)}({m2.group(2)})"
    if expr is None:
        return False
    return handle_generic(expr, res)


def _infinite_product(low, res):
    m = (re.match(r"^(?:le\s+)?produit\s+infini\s+(?:de\s+|des\s+)?(.+?)\s+pour\s+([a-z])\s+(?:de|allant\s+de|=)\s+(.+?)(?:\s+(?:à|a|jusqu'à)\s+(?:oo|infini|∞))?$", low)
         or re.match(r"^(?:the\s+)?infinite\s+product\s+(?:of\s+)?(.+?)\s+(?:for\s+)?(?:from\s+)?([a-z])\s*(?:from|=)\s*(.+?)(?:\s+to\s+(?:oo|infinity|∞))?$", low))
    if not m:
        return False
    return handle_sum(f"{pick('produit de', 'product of')} {m.group(1)} {pick('pour', 'for')} {m.group(2)} {pick('de', 'from')} {m.group(3)} "
                      f"{pick('à', 'to')} oo", res)


# ================================================================== calculus methods asked by name: integration by parts, (trigonometric)
# substitution, L'Hôpital's rule, Taylor remainder bound, surface of revolution, centroid of a region, power series sums, Wallis integrals,
# second implicit derivative, related rates (balloon, ladder), integrals with a parameter

_X = Symbol("x")
_TS = Symbol("t")


def _liate_rank(f, x):
    if f.has(sp.log):
        return 0
    if f.has(sp.asin, sp.acos, sp.atan):
        return 1
    if f.is_polynomial(x):
        return 2
    if f.has(sp.sin, sp.cos):
        return 3
    return 4


def _by_parts(f, x, depth=0):
    """Repeated integration by parts with the LIATE choice. Returns (steps, antiderivative) or None."""
    factors = sp.Mul.make_args(sp.factor_terms(f))
    if len(factors) < 2 and not f.has(sp.log, sp.atan, sp.asin, sp.acos):
        return None
    if len(factors) < 2:
        factors = (f, sp.Integer(1))
    consts = [c for c in factors if not c.has(x)]
    var = [c for c in factors if c.has(x)]
    if not var:
        return None
    u = min(var, key=lambda g: _liate_rank(g, x))
    dv = sp.Mul(*[g for g in var if g is not u]) * sp.Mul(*consts)
    if dv == 0:
        return None
    v = sp.integrate(dv, x)
    if v.has(sp.Integral):
        return None
    du = sp.diff(u, x)
    rest = sp.simplify(v * du)
    step = (u, dv, du, v, rest)
    if rest == 0:
        return [step], sp.simplify(u * v)
    if depth < 4 and rest.has(x) and any(_liate_rank(g, x) <= 2 for g in sp.Mul.make_args(rest) if g.has(x)) and len(sp.Mul.make_args(sp.factor_terms(rest))) > 1 \
            and not rest.is_polynomial(x):
        sub = _by_parts(rest, x, depth + 1)
        if sub:
            steps, F = sub
            return [step] + steps, sp.expand(u * v - F)
    F = sp.integrate(rest, x)
    if F.has(sp.Integral):
        return None
    return [step], sp.expand(u * v - F)


def _trig_sub_for(f, x):
    """sqrt(a² − x²) -> x = a sin t, sqrt(a² + x²) -> x = a tan t, sqrt(x² − a²) -> x = a sec t."""
    for r in f.atoms(sp.Pow):
        if r.exp in (S.Half, -S.Half) and r.base.is_polynomial(x) and sp.degree(r.base, x) == 2:
            p = sp.Poly(r.base, x)
            a2, b, c = p.coeff_monomial(x ** 2), p.coeff_monomial(x), p.coeff_monomial(1)
            if b != 0 or abs(a2) != 1:
                continue
            a = sp.sqrt(abs(c))
            if a2 == -1 and c > 0:
                return a * sp.sin(_TS), sp.asin(x / a)
            if a2 == 1 and c > 0:
                return a * sp.tan(_TS), sp.atan(x / a)
            if a2 == 1 and c < 0:
                return a / sp.cos(_TS), sp.acos(a / x)
    return None


def _substitution(f, x, g, back):
    """∫ f(x) dx with x = g(t): integrand in t, antiderivative, back to x; checked by differentiation."""
    dg = sp.diff(g, _TS)
    ft = sp.trigsimp(sp.simplify(f.subs(x, g) * dg))
    ft = ft.replace(lambda e: isinstance(e, sp.Abs) and e.args[0].has(sp.cos), lambda e: e.args[0])
    ft = ft.replace(lambda e: e.is_Pow and e.exp == S.Half and isinstance(e.base, sp.Pow) and e.base.exp == 2, lambda e: e.base.base)
    ft = sp.trigsimp(sp.simplify(ft))
    Ft = sp.integrate(ft, _TS)
    if Ft.has(sp.Integral):
        raise ParseError(T("Intégrale non calculée exactement."))
    Fx = sp.simplify(sp.expand_trig(Ft).subs(_TS, back))
    check = sp.simplify(sp.diff(Fx, x) - f)
    if check != 0 and not sp.simplify(check.rewrite(sp.sqrt)) == 0:
        num = [complex(check.subs(x, v)).real for v in (0.1, 0.3, 0.7) if check.subs(x, v).is_finite]
        if any(abs(z) > 1e-9 for z in num):
            raise ParseError(T("Intégrale non calculée exactement."))
    steps = [item(latex=rf"x = {tex(g)},\quad dx = {tex(dg)}\,dt", text=f"x = {txt(g)}, dx = {txt(dg)} dt"),
             item(latex=rf"\int {tex(f)}\,dx = \int {tex(ft)}\,dt", text=f"∫ {txt(f)} dx = ∫ {txt(ft)} dt"),
             item(latex=rf"= {tex(Ft)} + C", text=f"= {txt(Ft)} + C"),
             item(latex=rf"t = {tex(back)} \;\Rightarrow\; {tex(Fx)} + C", text=f"t = {txt(back)} ⇒ {txt(Fx)} + C", caption=T("retour à la variable x")) ]
    return steps, Fx


def _lhopital(num, den, x, a):
    rows, k = [], 0
    n, d = num, den
    while k < 6:
        nv, dv = sp.limit(n, x, a), sp.limit(d, x, a)
        form = "0/0" if nv == 0 and dv == 0 else ("∞/∞" if nv.is_infinite and dv.is_infinite else None)
        rows.append((n, d, nv, dv, form))
        if not form:
            break
        n, d = sp.simplify(sp.diff(n, x)), sp.simplify(sp.diff(d, x))
        k += 1
    return rows


def _region_centroid(f, x, a, b):
    A = sp.integrate(f, (x, a, b))
    if A == 0 or A.has(sp.Integral):
        return None
    mx = sp.integrate(x * f, (x, a, b))
    my = sp.integrate(f ** 2, (x, a, b)) / 2
    return A, sp.simplify(mx / A), sp.simplify(my / A), mx, my


def handle_calculus_methods(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # integration by parts
    m = (re.match(r"^(?:int[eé]grer|int[eé]grale\s+de|primitive\s+de|calculer\s+l'int[eé]grale\s+de)\s+(.+?)\s+(?:par\s+parties|en\s+int[eé]grant\s+par\s+parties)$", low)
         or re.match(r"^(?:int[eé]gration\s+par\s+parties|ipp)\s+(?:de\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:integrate|integral\s+of|antiderivative\s+of)\s+(.+?)\s+(?:by|using)\s+(?:integration\s+by\s+)?parts$", low)
         or re.match(r"^(?:integrate\s+by\s+parts|integration\s+by\s+parts|by\s+parts)\s*(?:of\s+|:\s*)?(.+)$", low))
    if m:
        body = re.sub(r"\s*d([a-z])\s*$", "", re.sub(r"^\s*(?:∫|\\int)\s*", "", m.group(1))).strip()
        body, v, lo, hi = extract_range(body)
        f = parse_math(body)
        x = pick_var(f)
        out = _by_parts(f, x)
        if not out:
            raise ParseError(T("L'intégration par parties ne s'applique pas simplement à cette fonction."))
        steps, F = out
        res.interpretation(rf"\int {tex(f)}\,d{x}", f"∫ {txt(f)} d{x}")
        if lo is not None:
            a, b = _bounds(lo, hi)
            val = sp.simplify(F.subs(x, b) - F.subs(x, a))
            res.add(T("Résultat"), item(latex=rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{x} = {tex(val)}" + ("" if val.is_Rational else rf" \approx {sp.N(val, 10)}"),
                                        text=f"{txt(val)}"), primary=True)
        else:
            res.add(T("Résultat"), item(latex=rf"\int {tex(f)}\,d{x} = {tex(F)} + C", text=f"∫ {txt(f)} d{x} = {txt(F)} + C"), primary=True)
        items = [item(latex=r"\int u\,v'\,dx = u\,v - \int u'\,v\,dx", text="∫ u v' = u v − ∫ u' v", caption=T("formule d'intégration par parties"))]
        for k, (u, dv, du, vv, rest) in enumerate(steps):
            items += [item(latex=rf"u = {tex(u)},\ v' = {tex(dv)} \;\Rightarrow\; u' = {tex(du)},\ v = {tex(vv)}", text=f"u = {txt(u)}, v' = {txt(dv)} ⇒ u' = {txt(du)}, v = {txt(vv)}",
                           caption=T("intégration par parties n° %(k)s", k=k + 1) if len(steps) > 1 else None),
                      item(latex=rf"\int {tex(u * dv)}\,d{x} = {tex(u * vv)} - \int {tex(rest)}\,d{x}", text=f"∫ {txt(u * dv)} d{x} = {txt(u * vv)} − ∫ {txt(rest)} d{x}")]
        res.add(T("Étapes"), items)
        res.add(T("Choix de u"), note(T("On dérive le facteur qui se simplifie (logarithme, arc tangente, polynôme) et on intègre l'autre (règle LIATE).")))
        return True
    # (trigonometric) substitution
    m = (re.match(r"^(?:l')?int[eé]grale\s+de\s+(.+?)\s+(?:par\s+(?:le\s+)?changement\s+de\s+variable|en\s+posant|avec)\s+x\s*=\s*(.+)$", low)
         or re.match(r"^(?:integrate|integral\s+of)\s+(.+?)\s+(?:by\s+substitution|using\s+(?:the\s+substitution\s+)?|with)\s+x\s*=\s*(.+)$", low)
         or re.match(r"^(?:trig(?:onometric)?\s+substitution|substitution\s+trigonom[eé]trique|changement\s+de\s+variable\s+trigonom[eé]trique)\s+(?:for\s+|pour\s+)?(?:the\s+)?(?:integral\s+of\s+|l'int[eé]grale\s+de\s+|int[eé]grale\s+de\s+)?(.+?)()$", low))
    if m:
        body = re.sub(r"\s*d([a-z])\s*$", "", m.group(1)).strip()
        body, v, lo, hi = extract_range(body)
        f = parse_math(body)
        x = _X if _X in f.free_symbols else pick_var(f)
        if m.group(2):
            g = parse_math(m.group(2).strip()).subs(Symbol("t"), _TS)
            if _TS not in g.free_symbols:
                raise ParseError(T("Écrivez la substitution avec t, par ex. « x = sin t »."))
            a_sin = sp.simplify(g / sp.sin(_TS))
            if _TS not in a_sin.free_symbols:          # x = a sin t: t = asin(x/a), taken in [−π/2, π/2]
                back = sp.asin(x / a_sin)
            else:
                inv = sp.solve(sp.Eq(Symbol("w"), g), _TS)
                if not inv:
                    raise ParseError(T("Substitution non inversible."))
                back = inv[-1].subs(Symbol("w"), x)
        else:
            sub = _trig_sub_for(f, x)
            if not sub:
                raise ParseError(T("Pas de substitution trigonométrique évidente (racine de a² − x², a² + x² ou x² − a²)."))
            g, back = sub
        steps, F = _substitution(f, x, g, back)
        res.interpretation(rf"\int {tex(f)}\,dx,\quad x = {tex(g)}", f"∫ {txt(f)} dx, x = {txt(g)}")
        if lo is not None:
            a, b = _bounds(lo, hi)
            val = sp.simplify(F.subs(x, b) - F.subs(x, a))
            res.add(T("Résultat"), item(latex=rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,dx = {tex(val)}", text=txt(val)), primary=True)
        else:
            res.add(T("Résultat"), item(latex=rf"\int {tex(f)}\,dx = {tex(F)} + C", text=f"∫ {txt(f)} dx = {txt(F)} + C"), primary=True)
        res.add(T("Changement de variable"), steps)
        if g.has(sp.sin) or g.has(sp.cos):
            res.add(T("Remarque"), note(T("On prend t dans [−π/2, π/2], où cos t ≥ 0 : √(1 − sin² t) = cos t.")))
        return True
    # L'Hôpital's rule
    if re.search(r"l'?\s*h[oô]pital|hospital'?s?\s+rule", low):
        body = re.sub(r"(?:avec\s+|en\s+utilisant\s+|par\s+|using\s+|with\s+|by\s+)?(?:la\s+)?(?:r[eè]gle\s+de\s+)?l'?\s*h[oô]pital(?:'s)?(?:\s+rule)?\s*(?:pour\s+|for\s+|:\s*|,\s*)?", " ", t, flags=re.I).strip(" ,:")
        mm = (re.match(r"^(?:la\s+)?(?:limite\s+de\s+|lim\s+)?(.+?)\s+(?:en|quand\s+x\s+tend\s+vers|lorsque\s+x\s+tend\s+vers|as\s+x\s*(?:->|→|approaches)|at)\s+(.+)$", body, re.I)
              or re.match(r"^(?:limit\s+of\s+|lim\s+)?x\s*(?:->|→)\s*(\S+)\s+(.+)$", body, re.I))
        if mm:
            if re.match(r"^(?:limit\s+of\s+|lim\s+)?x\s*(?:->|→)", body, re.I):
                expr_s, pt = mm.group(2), mm.group(1)
            else:
                expr_s, pt = mm.group(1), mm.group(2)
            expr_s = re.sub(r"^(?:lim\s+|limit\s+(?:of\s+)?|limite\s+(?:de\s+)?)", "", expr_s.strip(), flags=re.I)
            a = parse_math(re.sub(r"\b(?:infinity|infini|inf)\b|∞|\+\s*oo", "oo", pt.strip()))
            f = parse_math(expr_s)
            x = pick_var(f)
            num, den = sp.fraction(sp.together(f))
            if den == 1:
                raise ParseError(T("La règle de L'Hôpital s'applique à un quotient f/g de forme 0/0 ou ∞/∞."))
            rows = _lhopital(num, den, x, a)
            lim = sp.limit(f, x, a)
            res.interpretation(rf"\lim_{{{x} \to {tex(a)}}} {tex(f)}", f"lim {x}→{txt(a)} {txt(f)}")
            res.add(T("Limite"), item(latex=rf"\lim_{{{x} \to {tex(a)}}} {tex(f)} = {tex(lim)}", text=f"{txt(lim)}"), primary=True)
            items = []
            for k, (n, d, nv, dv, form) in enumerate(rows):
                if form:
                    items.append(item(latex=rf"\frac{{{tex(n)}}}{{{tex(d)}}} \to \frac{{{tex(nv)}}}{{{tex(dv)}}}", text=f"{txt(n)} / {txt(d)} → {txt(nv)}/{txt(dv)}",
                                      caption=T("forme indéterminée %(f)s : on dérive numérateur et dénominateur", f=form)))
                else:
                    items.append(item(latex=rf"\frac{{{tex(n)}}}{{{tex(d)}}} \to \frac{{{tex(nv)}}}{{{tex(dv)}}} = {tex(lim)}", text=f"{txt(n)} / {txt(d)} → {txt(lim)}",
                                      caption=T("la forme n'est plus indéterminée") if k else T("pas de forme indéterminée : la règle ne s'applique pas")))
            res.add(T("Règle de L'Hôpital"), items)
            res.add(T("Énoncé"), note(T("Si f/g est de forme 0/0 ou ∞/∞ en a et si f'/g' a une limite L, alors f/g tend aussi vers L.")))
            return True
    # Taylor remainder bound
    m = (re.match(r"^(?:le\s+)?(?:reste|majoration\s+du\s+reste|erreur)\s+(?:de\s+taylor(?:[- ]lagrange)?\s+)?(?:de\s+|pour\s+)?(.+?)\s+(?:à|a)\s+l'ordre\s+(\d+)\s+(?:sur|en)\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?taylor\s+(?:remainder|error)(?:\s+bound)?\s+(?:for|of)\s+(.+?)\s+(?:of\s+)?(?:degree|order)\s+(\d+)\s+(?:at|on|for)\s+(.+)$", low))
    if m:
        f = parse_math(m.group(1))
        x = pick_var(f)
        n = int(m.group(2))
        where = m.group(3).strip()
        center = sp.Integer(0)
        mc = re.search(r"(?:centr[eé]\s+en|autour\s+de|about|centered\s+at|around)\s+(\S+)", where)
        if mc:
            center = parse_math(mc.group(1))
            where = where[:mc.start()].strip(" ,")
        mi = re.match(r"^\[\s*(.+?)\s*,\s*(.+?)\s*\]$", where)
        mx_ = re.match(r"^x\s*=\s*(.+)$", where)
        if mi:
            a, b = sp.nsimplify(parse_math(mi.group(1))), sp.nsimplify(parse_math(mi.group(2)))
            lo, hi = sp.Min(a, center), sp.Max(b, center)
            dist = sp.Max(abs(b - center), abs(a - center))
        elif mx_:
            xv = sp.nsimplify(parse_math(mx_.group(1)))
            lo, hi = sp.Min(center, xv), sp.Max(center, xv)
            dist = abs(xv - center)
        else:
            raise ParseError(T("Précisez l'intervalle ou le point, par ex. « sur [0, 1] » ou « en x = 0,5 »."))
        d = sp.diff(f, x, n + 1)
        if d.has(sp.sin, sp.cos) and not d.has(x ** 2):
            M = sp.Integer(1) if sp.simplify(d ** 2 - sp.sin(x) ** 2) == 0 or sp.simplify(d ** 2 - sp.cos(x) ** 2) == 0 else None
        else:
            M = None
        if M is None:
            cands = [abs(d.subs(x, lo)), abs(d.subs(x, hi))] + [abs(d.subs(x, c)) for c in sp.solve(sp.diff(d, x), x) if c.is_real and lo <= c <= hi]
            M = sp.Max(*[sp.simplify(c) for c in cands])
        bound = sp.simplify(M * dist ** (n + 1) / sp.factorial(n + 1))
        P = sp.series(f, x, center, n + 1).removeO()
        res.interpretation(rf"{tex(f)},\ n = {n},\ a = {tex(center)}", f"{txt(f)}, n = {n}, a = {txt(center)}")
        res.add(T("Majoration du reste"), item(latex=rf"|R_{{{n}}}(x)| \le \frac{{M}}{{{n + 1}!}}\,|x - {tex(center)}|^{{{n + 1}}} \le {tex(bound)}" + ("" if bound.is_Integer else rf" \approx {sp.N(bound, 6)}"),
                                               text=f"|R{n}| ≤ {txt(bound)}" + ("" if bound.is_Integer else f" ≈ {sp.N(bound, 6)}")), primary=True)
        res.add(T("Détail"), [item(latex=rf"f^{{({n + 1})}}(x) = {tex(d)},\quad M = \max |f^{{({n + 1})}}| = {tex(M)}", text=f"f^({n + 1})(x) = {txt(d)}, M = {txt(M)}"),
                              item(latex=rf"P_{{{n}}}(x) = {tex(P)}", text=f"P{n}(x) = {txt(P)}", caption=T("polynôme de Taylor"))])
        res.add(T("Inégalité de Taylor-Lagrange"), note(T("R_n(x) = f^(n+1)(c) (x − a)^(n+1) / (n+1)! pour un c entre a et x.")))
        return True
    # surface of revolution
    m = (re.match(r"^(?:l')?aire\s+(?:de\s+la\s+surface\s+)?(?:de\s+r[eé]volution\s+)?(?:engendr[eé]e\s+par\s+|de\s+)?(?:la\s+courbe\s+)?y\s*=\s*(.+?)\s+(?:de|entre|pour\s+x\s+de)\s+(\S+)\s+(?:à|a|et)\s+(\S+)\s+(?:en\s+tournant\s+)?autour\s+de\s+l'axe\s+(?:des\s+)?(?:x|abscisses|\(ox\))$", low)
         or re.match(r"^(?:the\s+)?surface\s+area\s+of\s+(?:the\s+)?(?:solid\s+of\s+)?revolution\s+(?:of\s+|for\s+)?y\s*=\s*(.+?)\s+(?:from|between)\s+(\S+)\s+(?:to|and)\s+(\S+)\s+(?:rotated\s+)?(?:about|around)\s+the\s+x[- ]axis$", low))
    if m:
        f = parse_math(m.group(1))
        x = _X
        a, b = _bounds(m.group(2), m.group(3))
        integrand = f * sp.sqrt(1 + sp.diff(f, x) ** 2)
        S_ = sp.simplify(2 * sp.pi * sp.integrate(sp.simplify(integrand), (x, a, b)))
        res.interpretation(rf"y = {tex(f)},\ x \in [{tex(a)}, {tex(b)}]", f"y = {txt(f)}, x ∈ [{txt(a)}, {txt(b)}]")
        if S_.has(sp.Integral):
            val = 2 * sp.pi * sp.Integral(integrand, (x, a, b)).evalf(12)
            res.add(T("Aire de la surface"), item(latex=rf"S \approx {sp.N(val, 10)}", text=f"S ≈ {sp.N(val, 10)}"), primary=True)
        else:
            res.add(T("Aire de la surface"), item(latex=rf"S = {tex(S_)} \approx {sp.N(S_, 10)}", text=f"S = {txt(S_)} ≈ {sp.N(S_, 10)}"), primary=True)
        res.add(T("Formule"), item(latex=rf"S = 2\pi \int_{{{tex(a)}}}^{{{tex(b)}}} f(x)\sqrt{{1 + f'(x)^2}}\,dx = 2\pi \int_{{{tex(a)}}}^{{{tex(b)}}} {tex(sp.simplify(integrand))}\,dx",
                                   text=f"S = 2π ∫ f √(1 + f'²) dx"))
        return True
    # centroid of the region under a curve
    m = (re.match(r"^(?:le\s+)?(?:centre\s+de\s+(?:gravit[eé]|masse)|centro[iï]de|barycentre)\s+(?:de\s+la\s+r[eé]gion\s+|du\s+domaine\s+|de\s+la\s+surface\s+)?(?:situ[eé]e?\s+)?sous\s+(?:la\s+courbe\s+)?y\s*=\s*(.+?)\s+(?:entre|de|pour\s+x\s+de)\s+(\S+)\s+(?:et|à|a)\s+(\S+)$", low)
         or re.match(r"^(?:the\s+)?(?:centroid|center\s+of\s+mass)\s+of\s+the\s+region\s+(?:under|below|bounded\s+by)\s+(?:the\s+curve\s+)?y\s*=\s*(.+?)\s+(?:from|between)\s+(?:x\s*=\s*)?(\S+)\s+(?:to|and)\s+(?:x\s*=\s*)?(\S+)$", low))
    if m:
        f = parse_math(m.group(1))
        a, b = _bounds(m.group(2), m.group(3))
        out = _region_centroid(f, _X, a, b)
        if not out:
            raise ParseError(T("Aire nulle ou non calculable."))
        A, xg, yg, mx, my = out
        res.interpretation(rf"0 \le y \le {tex(f)},\ x \in [{tex(a)}, {tex(b)}]", f"0 ≤ y ≤ {txt(f)}, x ∈ [{txt(a)}, {txt(b)}]")
        res.add(T("Centre de gravité"), item(latex=rf"G = \left({tex(xg)},\ {tex(yg)}\right) \approx ({sp.N(xg, 6)},\ {sp.N(yg, 6)})", text=f"G = ({txt(xg)}, {txt(yg)})"), primary=True)
        res.add(T("Calcul"), [item(latex=rf"A = \int_{{{tex(a)}}}^{{{tex(b)}}} f\,dx = {tex(A)}", text=f"A = {txt(A)}"),
                              item(latex=rf"\bar x = \frac{{1}}{{A}}\int x f\,dx = \frac{{{tex(mx)}}}{{{tex(A)}}} = {tex(xg)}", text=f"x̄ = {txt(mx)} / {txt(A)} = {txt(xg)}"),
                              item(latex=rf"\bar y = \frac{{1}}{{2A}}\int f^2\,dx = \frac{{{tex(my)}}}{{{tex(A)}}} = {tex(yg)}", text=f"ȳ = {txt(my)} / {txt(A)} = {txt(yg)}")])
        res.add(T("Remarque"), note(T("Plaque homogène ; on suppose f ≥ 0 sur l'intervalle.")))
        return True
    # Wallis integrals
    if re.match(r"^(?:les\s+)?int[eé]grales?\s+de\s+wallis$|^(?:the\s+)?wallis(?:'s)?\s+integrals?$", low) or re.match(r"^(?:int[eé]grale\s+de\s+wallis|wallis\s+integral)\s+(?:w_?)?(\d+)$", low):
        mn = re.search(r"(\d+)$", low)
        n_ = Symbol("n")
        res.interpretation(r"W_n = \int_0^{\pi/2} \sin^n x\,dx", "Wn = ∫[0, π/2] sinⁿ x dx")
        vals = [sp.integrate(sp.sin(_X) ** k, (_X, 0, sp.pi / 2)) for k in range(0, 9)]
        if mn:
            k = int(mn.group(1))
            if k > 200:
                raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=0, b=200))
            v = sp.integrate(sp.sin(_X) ** k, (_X, 0, sp.pi / 2))
            res.add(T("Valeur"), item(latex=rf"W_{{{k}}} = {tex(v)} \approx {sp.N(v, 10)}", text=f"W{k} = {txt(v)}"), primary=True)
        res.add(T("Relation de récurrence"), item(latex=r"W_{n+2} = \frac{n+1}{n+2}\,W_n,\quad W_0 = \frac{\pi}{2},\ W_1 = 1", text="W(n+2) = (n+1)/(n+2) Wn, W0 = π/2, W1 = 1",
                                                caption=T("par intégration par parties")), primary=not mn)
        res.add(T("Premières valeurs"), item(latex=r",\; ".join(rf"W_{{{k}}} = {tex(v)}" for k, v in enumerate(vals)), text=", ".join(f"W{k} = {txt(v)}" for k, v in enumerate(vals))))
        res.add(T("Formules"), [item(latex=r"W_{2p} = \frac{(2p)!}{2^{2p}(p!)^2}\,\frac{\pi}{2},\quad W_{2p+1} = \frac{2^{2p}(p!)^2}{(2p+1)!}", text="W2p = (2p)! π / (2^(2p+1) (p!)²), W2p+1 = 2^(2p) (p!)² / (2p+1)!"),
                                item(latex=r"W_n \sim \sqrt{\frac{\pi}{2n}},\qquad n\,W_n W_{n-1} = \frac{\pi}{2}", text="Wn ~ √(π/(2n)), n Wn W(n−1) = π/2")])
        return True
    # second derivative of an implicit function
    m = (re.match(r"^(?:la\s+)?d[eé]riv[eé]e\s+seconde\s+(?:implicite\s+)?(?:de\s+y\s+)?(?:pour\s+|de\s+|d[eé]finie\s+par\s+)?(.+?=.+)$", low)
         or re.match(r"^(?:the\s+)?(?:second\s+derivative|d2y/dx2)\s+(?:by\s+implicit\s+differentiation\s+)?(?:of\s+|for\s+)?(.+?=.+)$", low)
         or re.match(r"^(?:the\s+)?implicit\s+second\s+derivative\s+(?:of\s+|for\s+)?(.+?=.+)$", low))
    if m and re.search(r"\by\b", m.group(1)) and re.search(r"\bx\b", m.group(1)):
        r_ = split_relation(m.group(1))
        if not r_:
            return False
        F = parse_math(r_[0]) - parse_math(r_[2])
        Y = Symbol("y")
        if not F.has(Y):
            return False
        Fx, Fy = sp.diff(F, _X), sp.diff(F, Y)
        y1 = sp.simplify(-Fx / Fy)
        y2 = sp.simplify(sp.diff(y1, _X) + sp.diff(y1, Y) * y1)
        sol_c = None
        try:
            red = sp.simplify(sp.factor(y2))
            cst = sp.solve(F, _X ** 2) if F.has(_X ** 2) else []
            if cst:
                alt = sp.simplify(red.subs(_X ** 2, cst[0]))
                if sp.count_ops(alt) < sp.count_ops(red):
                    sol_c = alt
        except Exception:
            red = y2
        res.interpretation(tex(sp.Eq(parse_math(r_[0]), parse_math(r_[2]), evaluate=False)), m.group(1))
        res.add(T("Dérivée seconde"), [item(latex=rf"y'' = {tex(red)}", text=f"y'' = {txt(red)}")] + ([item(latex=rf"= {tex(sol_c)}", text=f"= {txt(sol_c)}", caption=T("en utilisant l'équation de la courbe"))] if sol_c is not None else []),
                primary=True)
        res.add(T("Dérivée première"), item(latex=rf"y' = -\frac{{F_x}}{{F_y}} = {tex(y1)}", text=f"y' = {txt(y1)}"))
        res.add(T("Méthode"), note(T("On dérive y' par rapport à x en traitant y comme une fonction de x, puis on remplace y' par son expression.")))
        return True
    # related rates: inflating sphere (balloon), sliding ladder
    if re.search(r"ballon|balloon|sph[eè]re|sphere|bulle|bubble", low) and re.search(r"cm³\s*/\s*s|cm3\s*/\s*s|m³\s*/\s*s|in³\s*/\s*s|ft³\s*/\s*s|cm\^3\s*/\s*s|cubic", low) and re.search(r"\br\s*=\s*\d|rayon\s+(?:est\s+)?(?:de\s+)?\d|radius\s+(?:is\s+)?\d", low):
        mv = re.search(r"(\d+(?:\.\d+)?)\s*(cm³|cm3|cm\^3|m³|in³|ft³|cubic\s+(?:cm|centimeters|inches|feet))\s*(?:/|par|per)\s*(s|sec|min)", low)
        mr = re.search(r"(?:\br\s*=\s*|rayon\s+(?:est\s+)?(?:de\s+|vaut\s+)?|radius\s+(?:is\s+)?)(\d+(?:\.\d+)?)\s*(cm|m|in|inches|ft)?", low)
        if mv and mr:
            dV, r = sp.nsimplify(mv.group(1)), sp.nsimplify(mr.group(1))
            lu = (mr.group(2) or "cm").replace("inches", "in")
            tu = mv.group(3).replace("sec", "s")
            dr = dV / (4 * sp.pi * r ** 2)
            res.interpretation(rf"\frac{{dV}}{{dt}} = {tex(dV)},\ r = {tex(r)}", f"dV/dt = {dV}, r = {r}")
            res.add(T("Vitesse de variation du rayon"), item(latex=rf"\frac{{dr}}{{dt}} = \frac{{dV/dt}}{{4\pi r^2}} = \frac{{{tex(dV)}}}{{4\pi \times {tex(r ** 2)}}} = {tex(dr)} \approx {sp.N(dr, 6)}\ \text{{{lu}/{tu}}}",
                                                             text=f"dr/dt = {txt(dr)} ≈ {sp.N(dr, 6)} {lu}/{tu}"), primary=True)
            res.add(T("Méthode"), [item(latex=r"V = \tfrac43 \pi r^3 \;\Rightarrow\; \frac{dV}{dt} = 4\pi r^2\,\frac{dr}{dt}", text="V = 4/3 π r³ ⇒ dV/dt = 4π r² dr/dt", caption=T("dérivation par rapport au temps"))])
            res.add(T("Aire"), note(T("dS/dt = 8π r dr/dt = %(s)s", s=f"{sp.N(8 * sp.pi * r * dr, 6)} {lu}²/{tu}")))
            return True
    if re.search(r"[eé]chelle|ladder", low) and re.search(r"(?:glisse|slides?|slipping|sliding)", low):
        nums = re.findall(r"(\d+(?:\.\d+)?)\s*(ft|m|feet|meters|metres|mètres)?\s*(?:/\s*s|per\s+second|par\s+seconde)?", low)
        mL = re.search(r"(\d+(?:\.\d+)?)\s*[- ]?(?:ft|m|feet|foot|meters?|m[eè]tres?)\s*(?:long\s+)?(?:ladder|[eé]chelle)|(?:ladder|[eé]chelle)\s+(?:de\s+|of\s+)?(\d+(?:\.\d+)?)\s*(?:ft|m|feet|m[eè]tres?)", low)
        mrate = re.search(r"(\d+(?:\.\d+)?)\s*(?:ft|m|feet|m[eè]tres?)?\s*(?:/\s*s|per\s+second|par\s+seconde|/sec)", low)
        mpos = re.search(r"(?:when|quand|lorsque)\s+(?:the\s+)?(?:bottom|top|base|pied|haut|sommet)?.*?(\d+(?:\.\d+)?)\s*(?:ft|m|feet|m[eè]tres?)\s*(?:from|du|de\s+la|above|au-dessus|of)", low)
        if mL and mrate and mpos:
            L_ = sp.nsimplify(mL.group(1) or mL.group(2))
            rate, pos = sp.nsimplify(mrate.group(1)), sp.nsimplify(mpos.group(1))
            _TOP, _BOTTOM = r"\b(?:top|haut|sommet)\b", r"\b(?:bottom|base|pied|foot)\b"
            before = low[:mrate.start()]
            last_top = max([mm_.end() for mm_ in re.finditer(_TOP, before)], default=-1)
            last_bottom = max([mm_.end() for mm_ in re.finditer(_BOTTOM, before)], default=-1)
            top_moves = last_top > last_bottom
            when = low[mpos.start():mpos.end()]
            bottom_pos = not re.search(_TOP, when) and not re.search(r"above|au-dessus|hauteur|high", when)
            if pos >= L_:
                raise ParseError(T("La position doit être inférieure à la longueur de l'échelle."))
            other = sp.sqrt(L_ ** 2 - pos ** 2)
            xw, yw = (pos, other) if bottom_pos else (other, pos)
            if top_moves:
                dy = -rate
                dx = sp.simplify(-yw * dy / xw)
                ans_l, ans_t, cap = rf"\frac{{dx}}{{dt}} = -\frac{{y}}{{x}}\,\frac{{dy}}{{dt}} = -\frac{{{tex(yw)}}}{{{tex(xw)}}} \times ({tex(dy)}) = {tex(dx)}", f"dx/dt = {txt(dx)}", T("le pied s'éloigne du mur")
            else:
                dxv = rate
                dyv = sp.simplify(-xw * dxv / yw)
                ans_l, ans_t, cap = rf"\frac{{dy}}{{dt}} = -\frac{{x}}{{y}}\,\frac{{dx}}{{dt}} = -\frac{{{tex(xw)}}}{{{tex(yw)}}} \times {tex(dxv)} = {tex(dyv)}", f"dy/dt = {txt(dyv)}", T("le haut descend")
            res.interpretation(rf"x^2 + y^2 = {tex(L_)}^2,\ x = {tex(xw)},\ y = {tex(yw)}", f"x² + y² = {L_}², x = {xw}, y = {yw}")
            res.add(T("Résultat"), item(latex=ans_l, text=ans_t, caption=cap), primary=True)
            res.add(T("Méthode"), [item(latex=rf"x^2 + y^2 = {tex(L_ ** 2)} \;\Rightarrow\; 2x\,\frac{{dx}}{{dt}} + 2y\,\frac{{dy}}{{dt}} = 0", text="x² + y² = L² ⇒ x dx/dt + y dy/dt = 0",
                                        caption=T("x : distance du pied au mur, y : hauteur du haut de l'échelle"))])
            return True
    # integrals with a parameter (1/x^p, x^n e^(-x)…)
    m = (re.match(r"^(?:l')?int[eé]grale\s+(?:impropre\s+|g[eé]n[eé]ralis[eé]e\s+)?de\s+(.+?)\s+(?:de|entre)\s+(\S+)\s+(?:à|a|et)\s+(\S+?)(?:\s+(?:selon|en\s+fonction\s+de|suivant)\s+(?:les\s+valeurs\s+de\s+)?([a-z]))?$", low)
         or re.match(r"^(?:the\s+)?(?:improper\s+)?integral\s+of\s+(.+?)\s+from\s+(\S+)\s+to\s+(\S+?)(?:\s+(?:depending\s+on|for\s+all|in\s+terms\s+of)\s+([a-z]))?$", low))
    if m:
        body = re.sub(r"\s*d([a-z])\s*$", "", m.group(1)).strip()
        try:
            f = parse_math(body)
        except ParseError:
            return False
        x = _X if _X in f.free_symbols else pick_var(f)
        params = sorted(f.free_symbols - {x}, key=lambda s: s.name)
        if len(params) != 1:
            return False
        p = params[0]
        try:
            a, b = _bounds(m.group(2), m.group(3))
        except ParseError:
            return False
        pr = Symbol(p.name, real=True)
        fr = f.subs(p, pr)
        val = sp.integrate(fr, (x, a, b), conds="piecewise")
        if val.has(Integral) and not isinstance(val, sp.Piecewise):
            return False
        res.interpretation(rf"\int_{{{tex(a)}}}^{{{tex(b)}}} {tex(f)}\,d{x},\quad {p} \in \mathbb{{R}}", f"∫[{txt(a)}, {txt(b)}] {txt(f)} d{x}, {p} ∈ ℝ")
        if isinstance(val, sp.Piecewise):
            rows = []
            for k, (expr, cond) in enumerate(val.args):
                c = sp.simplify(cond)
                if c is sp.true and k:
                    cl, ct = rf"\quad \text{{{T('sinon')}}}", f" {T('sinon')}"
                elif c is sp.true:
                    cl, ct = "", ""
                else:
                    cl, ct = rf"\quad \text{{{T('si')}}}\ {tex(c)}", f" {T('si')} {_cond_txt(c)}"
                head = (rf"\text{{{T('diverge')}}}", T("diverge")) if expr.has(Integral) else (tex(sp.simplify(expr)), txt(sp.simplify(expr)))
                rows.append(item(latex=head[0] + cl, text=head[1] + ct))
            res.add(T("Résultat"), rows, primary=True)
            if val.has(sp.gamma):
                res.add(T("Fonction gamma"), note(T("Γ(s) = ∫₀^∞ x^(s−1) e^(−x) dx ; pour n entier naturel, Γ(n + 1) = n!.")))
        else:
            res.add(T("Résultat"), item(latex=tex(sp.simplify(val)), text=txt(sp.simplify(val))), primary=True)
        if sp.simplify(f - x ** -p) == 0 and a == 1 and b == oo:
            res.add(T("Intégrale de Riemann"), note(T("∫₁^∞ dx/x^p converge si et seulement si p > 1, et vaut alors 1/(p − 1).")))
        return True
    return False
