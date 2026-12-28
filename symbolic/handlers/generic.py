"""The pods of a bare expression, number, matrix, equation or inequality, and the solve command: what is shown when no
specific command matches.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import Eq, Integral, Limit, S, Symbol, oo

from .. import plotting
from .. import steps as st
from ..i18n import T, pick
from ..numbers import english_words, french_words, roman
from ..parsing import ParseError, make_relation, parse_math, pick_var, preprocess, split_relation, split_top
from .common import (_cmd, colon, _decimal, different, eq_item, extract_range, _implicit_window, is_simple_number, item,
                     _named, note, num_str, _ordinal, parse_display, _roman_parts, _set_text, _SOLVE, tex, time_limit,
                     Timeout, txt)


# ================================================================== generic pods

def alternate_forms(e, x=None, exclude=()):
    seen = {sp.srepr(e)} | {sp.srepr(z) for z in exclude}
    out = []
    cands = [sp.factor, sp.expand, sp.cancel, sp.together]
    if e.has(sp.sin, sp.cos, sp.tan):
        cands += [sp.trigsimp, lambda z: sp.expand_trig(z)]
    if x is not None and e.is_rational_function(x):
        cands.append(lambda z: sp.apart(z, x))
    if e.has(sp.exp, sp.log):
        cands += [sp.expand_log, sp.powsimp]
    for fn in cands:
        try:
            with time_limit(1.5):
                r = fn(e)
        except Exception:
            continue
        key = sp.srepr(r)
        if key not in seen and sp.count_ops(r) < 60:
            seen.add(key)
            out.append(item(r))
        if len(out) >= 4:
            break
    return out


def _series_item(f, x):
    ser = sp.series(f, x, 0, 6)
    return None if ser.has(sp.Subs, sp.Derivative) else item(ser)


def _quick_simplify(e, seconds=1.0):
    """simplify(e) when it is quicker than ``seconds`` and shorter; else e (a product of twelve nested cosines)."""
    try:
        with time_limit(seconds):
            s_ = sp.simplify(e)
    except Timeout:
        return e
    return s_ if sp.count_ops(s_) <= sp.count_ops(e) else e


def expression_pods(f, text, res, label=None):
    shown = parse_display(text)
    res.interpretation((label + " = " if label else "") + tex(shown), text)
    syms = sorted(f.free_symbols, key=lambda s: s.name)

    def result():
        s = sp.simplify(f)
        best = s if sp.count_ops(s) < sp.count_ops(f) else f
        if not different(best, shown) or not different(f, shown) and best is f:
            return None
        return item(best)

    res.pod(T("Résultat"), result, primary=True)

    if len(syms) == 1:
        x = syms[0]
        roots_holder = {}

        def roots():
            if f.is_polynomial(x) and sp.degree(f, x) > 4 or f.has(sp.Abs, sp.floor):
                sols = [r for r in sp.Poly(f, x).nroots(n=12)] if f.is_polynomial(x) else []
            else:
                sols = sp.solve(f, x)
            sols = sols[:12]
            roots_holder["r"] = [r for r in sols if r.is_real]
            return [eq_item(x, r) for r in sols]

        pod = res.pod(T("Racines"), roots, budget=4)
        res.attach_steps(pod, lambda: st.equation_steps(f, S.Zero, x), budget=3)

        def plot():
            return plotting.line_plot(x, [(tex(shown), f)],
                                      xrange=plotting.default_xrange(x, [f], roots_holder.get("r", [])))

        res.pod(T("Tracé"), plot, budget=4)
        res.pod(T("Formes alternatives"), lambda: alternate_forms(f, x, exclude=[shown]))

        def domain():
            d = sp.calculus.util.continuous_domain(f, x, S.Reals)
            if d == S.Reals:
                return None
            return item(latex=rf"{tex(x)} \in {tex(d)}", text=f"{x} ∈ {txt(d)}",
                        caption=T("Domaine de continuité (réel)"))

        res.pod(T("Domaine"), domain, budget=2)
        res.pod(T("Image"), lambda: item(sp.calculus.util.function_range(f, x, S.Reals),
                                      caption=T("Valeurs prises sur ℝ")), budget=2)
        res.pod(T("Parité"), lambda: _parity(f, x), budget=1.5)

        def deriv():
            d = sp.diff(f, x)
            if d.has(sp.Subs, sp.Derivative):
                return None        # not differentiable in closed form (Mod, floor…): no pod rather than noise
            d = _quick_simplify(d)
            return item(latex=rf"\frac{{d}}{{d{tex(x)}}}\left({tex(shown)}\right) = {tex(d)}", text=txt(d))

        pod = res.pod(T("Dérivée"), deriv, budget=3)
        res.attach_steps(pod, lambda: st.derivative_steps(f, x), budget=3)

        def integ():
            F = sp.integrate(f, x)
            if F.has(Integral):
                return None
            body = rf"\left({tex(shown)}\right)" if shown.is_Add else tex(shown)
            return item(latex=rf"\int {body}\, d{tex(x)} = {tex(F)} + C", text=f"{txt(F)} + C")

        pod = res.pod(T("Primitive"), integ, budget=4)
        res.attach_steps(pod, lambda: st.integral_steps(f, x), budget=4)
        res.pod(T("Extremums locaux"), lambda: _extrema(f, x), budget=4)
        if not f.is_polynomial(x):
            res.pod(T("Développement en série en 0"), lambda: _series_item(f, x), budget=3)

            def limits():
                lp, lm = sp.limit(f, x, oo), sp.limit(f, x, -oo)
                if any(v.has(sp.AccumBounds, sp.sign, Limit) for v in (lp, lm)):
                    return None
                return [eq_item(Limit(f, x, oo), lp, with_approx=False),
                        eq_item(Limit(f, x, -oo), lm, with_approx=False)]

            res.pod(T("Limites à l'infini"), limits, budget=3)
    elif len(syms) == 2:
        x, y = syms
        res.pod(T("Surface 3D"), lambda: plotting.surface_plot(x, y, f), budget=4)
        res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(x, y, f, "density"), budget=4)
        res.pod(T("Formes alternatives"), lambda: alternate_forms(f, exclude=[shown]))
        res.pod(T("Dérivées partielles"), lambda: [
            item(latex=rf"\frac{{\partial}}{{\partial {tex(v)}}} = {tex(sp.simplify(sp.diff(f, v)))}",
                 text=txt(sp.diff(f, v))) for v in syms], budget=3)
        res.pod(T("Zéros (résolution en %(y)s)", y=y), lambda: [eq_item(y, r) for r in sp.solve(f, y)][:8], budget=3)
    else:
        res.pod(T("Formes alternatives"), lambda: alternate_forms(f, exclude=[shown]))
        res.pod(T("Dérivées partielles"), lambda: [
            item(latex=rf"\frac{{\partial}}{{\partial {tex(v)}}} = {tex(sp.diff(f, v))}", text=txt(sp.diff(f, v)))
            for v in syms[:5]], budget=3)


def _median(nums):
    v = sorted(nums, key=lambda z: float(z))
    k = len(v) // 2
    return v[k] if len(v) % 2 else (v[k - 1] + v[k]) / 2


def _parity(f, x):
    if sp.simplify(f.subs(x, -x) - f) == 0:
        return note(T("Fonction paire : f(−x) = f(x)"))
    if sp.simplify(f.subs(x, -x) + f) == 0:
        return note(T("Fonction impaire : f(−x) = −f(x)"))
    return None


def _extrema(f, x):
    d1 = sp.diff(f, x)
    crit = sp.solve(d1, x)
    if not crit or len(crit) > 8:
        return None
    d2 = sp.diff(d1, x)
    out = []
    for c in crit:
        if not c.is_real:
            continue
        s = d2.subs(x, c)
        sv = sp.N(s)
        if not sv.is_real or sv == 0:
            continue
        val = sp.simplify(f.subs(x, c))
        if sv > 0:
            latex = T(r"\text{minimum local en } %(x)s = %(c)s : \; f = %(v)s", x=tex(x), c=tex(c), v=tex(val))
            text = T("minimum local en %(x)s = %(c)s : f = %(v)s", x=x, c=c, v=val)
        else:
            latex = T(r"\text{maximum local en } %(x)s = %(c)s : \; f = %(v)s", x=tex(x), c=tex(c), v=tex(val))
            text = T("maximum local en %(x)s = %(c)s : f = %(v)s", x=x, c=c, v=val)
        if not is_simple_number(val):
            latex += r" \approx " + tex(sp.N(val, 8))
        out.append(item(latex=latex, text=text))
    return out


_HUGE_DIGITS = 4000            # Python will not write an integer of more than 4300 digits: above this, it is described
_POWER_DIGITS = 10 ** 6        # a power with more digits than this is not computed: its digits come from logarithms


def _digit_count(n):
    """Number of decimal digits of the positive integer ``n``, without writing it out."""
    d = int(n.bit_length() * 0.30102999566398120) + 1
    while d > 1 and n < 10 ** (d - 1):
        d -= 1
    while n >= 10 ** d:
        d += 1
    return d


def _grouped(n):
    """12 345 678 (narrow spaces) in French, 12,345,678 in English."""
    return f"{n:,}".replace(",", pick("\u202f", ","))


def _huge_number_pods(res, digits, lead, last, zeros=None):
    """Pods for an integer too big to write: its size, scientific form, first and last digits. ``lead`` is a decimal
    string of its first digits, ``last`` its last ones (or None)."""
    mant = f"{lead[0]}.{lead[1:16]}"
    res.add(T("Résultat"), [item(latex=rf"\approx {mant} \times 10^{{{digits - 1}}}", text=f"≈ {mant} × 10^{digits - 1}"),
                           note(T("Ce nombre a %(n)s chiffres : trop pour les écrire tous.", n=_grouped(digits)))],
            primary=True)
    lines = [item(latex=rf"\mathtt{{{lead[:30]}\ldots}}", text=f"{lead[:30]}…", caption=T("premiers chiffres"))]
    if last is not None:
        lines.append(item(latex=rf"\mathtt{{\ldots{last}}}", text=f"…{last}", caption=T("derniers chiffres")))
    if zeros:
        lines.append(note(T("Il se termine par un zéro.") if zeros == 1 else T("Il se termine par %(n)s zéros.", n=_grouped(zeros))))
    res.add(T("Chiffres"), lines)


def _huge_integer(n, text, res):
    """An exact integer too long to write (100000!, binomial(100000, 50000), 2^(2^20))."""
    res.interpretation(tex(parse_display(text)) if len(text) < 200 else text, text)
    a = abs(int(n))
    digits = _digit_count(a)
    zeros, m = 0, a
    for k in (10 ** 1000, 10 ** 100, 10 ** 10, 10):
        while m % k == 0:
            m //= k
            zeros += len(str(k)) - 1
    lead = str(a // 10 ** (digits - 30))
    _huge_number_pods(res, digits, lead, str(a % 10 ** 30).zfill(30), zeros)
    if n < 0:
        res.add(T("Signe"), note(T("Négatif.")))


def _power_size(e):
    """(base, exponent) as Python integers when ``e`` (unevaluated) is a power of positive integers whose exponent is
    itself small enough to compute; None otherwise."""
    if not isinstance(e, sp.Pow) or not e.base.is_Integer or e.base <= 1:
        return None
    x = e.exp
    if not x.is_number or x.free_symbols or not (x.is_Integer or isinstance(x, sp.Pow)):
        return None
    if isinstance(x, sp.Pow):
        inner = _power_size(x)
        if inner is None or inner[1] * math.log10(inner[0]) > 30:
            return None
        x = sp.Integer(inner[0] ** inner[1])
    return (int(e.base), int(x)) if x > 0 else None


def huge_power(text, res):
    """9^9^9, 10^10^10: too long to compute, but the number of digits and the first and last ones come from logarithms
    and modular powers."""
    mf = re.fullmatch(r"\s*(\d{6,9})\s*!\s*", text)
    if mf and int(mf.group(1)) >= 200000:       # 1000000!: Stirling, through log Γ
        import mpmath
        n = int(mf.group(1))
        with mpmath.workdps(60):
            lg = mpmath.loggamma(n + 1) / mpmath.ln(10)
            digits = int(mpmath.floor(lg)) + 1
            lead = mpmath.nstr(mpmath.power(10, lg - mpmath.floor(lg) + 29), 40, strip_zeros=False).split(".")[0]
        zeros, k = 0, 5
        while k <= n:
            zeros, k = zeros + n // k, k * 5
        res.interpretation(f"{n}!", text)
        _huge_number_pods(res, digits, lead[:30], None, zeros)
        return True
    if "^" not in text and "**" not in text:
        return False
    try:
        e = parse_math(text, evaluate=False)
    except Exception:
        return False
    size = _power_size(e)
    if not size:
        return _scientific_power(e, text, res) or _power_tower(e, text, res)
    b, x = size
    log10 = x * math.log10(b)
    if log10 < _POWER_DIGITS:
        return False
    import mpmath
    with mpmath.workdps(40 + len(str(x))):
        lg = x * mpmath.log10(b)
        digits = int(mpmath.floor(lg)) + 1
        lead = mpmath.nstr(mpmath.power(10, lg - mpmath.floor(lg) + 29), 40, strip_zeros=False).split(".")[0]
    last = str(pow(b, x, 10 ** 30)).zfill(30)
    res.interpretation(tex(e), text)
    zeros = None
    if b % 10 == 0:
        last, zeros = None, x * (len(str(b)) - len(str(b).rstrip("0")))
    _huge_number_pods(res, digits, lead[:30], last, zeros)
    return True


def _scientific_power(e, text, res):
    """2.5^(10^7), 2^-(10^7): a positive base other than an integer, or a negative exponent; too long to write exactly,
    shown in scientific notation from its logarithm."""
    if not isinstance(e, sp.Pow) or not e.base.is_number or not e.exp.is_number or e.exp.free_symbols:
        return False
    try:
        b = sp.nsimplify(sp.sympify(str(e.base)), rational=True)
        if not (b.is_Rational and b > 0 and b != 1):
            return False
        lx = float(sp.N(sp.log(sp.Abs(e.exp), 10)))
        if lx > 15:
            return False
        x = int(sp.sympify(e.exp).doit())
    except Exception:           # noqa: BLE001 - not a power of this kind
        return False
    if b.is_Integer and x > 0:
        return False
    import mpmath
    with mpmath.workdps(40 + len(str(abs(x)))):
        lg = x * (mpmath.log10(int(b.p)) - mpmath.log10(int(b.q)))
        if abs(lg) < _HUGE_DIGITS:
            return False
        k = int(mpmath.floor(lg))
        mant = mpmath.nstr(mpmath.power(10, lg - k), 16, strip_zeros=False)
    base_tex = tex(e.base) if e.base.is_Atom and not e.base.is_Rational or e.base.is_Integer else rf"\left({tex(e.base)}\right)"
    res.interpretation(rf"{base_tex}^{{{tex(e.exp)}}}", text)       # tex(e) would write out 1/2^20000
    res.add(T("Résultat"), item(latex=rf"\approx {mant} \times 10^{{{k}}}", text=f"≈ {mant} × 10^{k}"), primary=True)
    res.add(T("Taille"), note(T("Nombre strictement positif mais très proche de 0 : %(n)s zéros après la virgule avant le premier chiffre non nul.",
                                n=_grouped(-k - 1)) if k < 0 else T("Sa partie entière a %(n)s chiffres.", n=_grouped(k + 1))))
    return True


def _log10_log10(e):
    """log10(log10(e)) for a tower of positive integer powers (2^2^2^2^2^2), as an mpmath number; None if not one."""
    import mpmath
    if not isinstance(e, sp.Pow) or not e.base.is_Integer or e.base <= 1:
        return None
    x = e.exp
    if x.is_Integer and x > 0:
        return mpmath.log10(int(x)) + mpmath.log10(mpmath.log10(int(e.base)))
    inner = _power_size(x)
    if inner:                       # log10(x) = f log10(c)
        return inner[1] * mpmath.log10(inner[0]) + mpmath.log10(mpmath.log10(int(e.base)))
    return None


def _power_tower(e, text, res):
    """A power whose exponent is itself too long to compute: only the order of magnitude of its number of digits."""
    import mpmath
    with mpmath.workdps(30):
        ll = _log10_log10(e)
        if ll is None or ll < 15:
            return False
        k = int(mpmath.floor(ll))
        mant = mpmath.nstr(mpmath.power(10, ll - k), 6)
    res.interpretation(tex(e), text)
    res.add(T("Résultat"), [item(latex=rf"\approx 10^{{{mant} \times 10^{{{k}}}}}", text=f"≈ 10^({mant} × 10^{k})"),
                           note(T("Ce nombre a environ %(m)s × 10^%(k)s chiffres : bien trop pour être calculé.", m=mant, k=k))],
            primary=True)
    return True


def number_pods(v, text, res, primary=None):
    if v.is_Integer and abs(v).p.bit_length() > _HUGE_DIGITS * 3.33:
        _huge_integer(v, text, res)
        return
    shown = parse_display(text)
    mlog = re.fullmatch(r"\s*log_\{?(\w+)\}?\s*\((.+)\)\s*", text)
    if mlog:                                   # log_2(64): show the logarithm, then its value
        res.interpretation(rf"\log_{{{mlog.group(1)}}}\left({tex(parse_display(mlog.group(2)))}\right)", text)
        res.add(T("Résultat"), item(v), primary=True)
        primary = primary or "props"
    else:
        res.interpretation(tex(shown), text)
    if v.is_number and v.has(sp.I) and not v.has(sp.Float):
        v = sp.expand(v)                       # (2+3i)(4-i) -> 11 + 10i
    ml = re.fullmatch(r"\s*log\s*\(?\s*(\d+(?:\.\d+)?)\s*\)?\s*", text)
    if ml and float(ml.group(1)) > 0:
        a = sp.Rational(ml.group(1))
        d = sp.simplify(sp.log(a, 10))
        res.add(T("Logarithme décimal"), [note(T("log désigne ici le logarithme népérien ln ; en base 10 :")),
                                          item(latex=rf"\log_{{10}}({tex(a)}) = {tex(d)}" + ("" if d.is_Rational else rf" \approx {sp.N(d, 12)}"),
                                               text=f"log10({a}) = {txt(d)}")])
    is_int = bool(v.is_Integer)
    if v.has(sp.zoo, sp.nan):
        res.add(T("Résultat"), note(T("Indéterminé ou infini complexe (par exemple une division par zéro).")),
                primary=True)
        return
    if v.is_Float or (v.is_number and v.atoms(sp.Float)):
        a = sp.N(v, 15)
        if a.is_real:
            s = f"{float(a):.15g}"
            res.add(T("Résultat"), item(latex=s.replace("e", r" \times 10^{") + ("}" if "e" in s else ""), text=s),
                    primary=True)
        else:
            res.add(T("Résultat"), item(a), primary=True)
        return

    if v.is_number and any(a.exp.has(sp.I) for a in v.atoms(sp.Pow)):
        try:
            w = sp.simplify(v.rewrite(sp.exp))
            if w != v and sp.count_ops(w) <= sp.count_ops(v) + 3:
                v = w
        except Exception:
            pass
    exact = _atan_sum_exact(v)
    if exact:
        v, t = exact
    if different(v, shown) and not v.is_Float:
        res.pod(T("Résultat"), lambda: item(v), primary=primary is None)
    if exact:
        res.add(T("Justification"), [item(latex=(r"\tan S = \infty" if t is sp.zoo else rf"\tan S = {tex(t)}"),
                                          text="tan S = ∞" if t is sp.zoo else f"tan S = {txt(t)}",
                                          caption=T("formule d'addition tan(a + b) = (tan a + tan b) / (1 − tan a tan b), appliquée terme à terme")),
                                     item(latex=rf"S \approx {num_str(sp.N(v, 15), 10)[0]} \implies S = {tex(v)}",
                                          text=f"S ≈ {num_str(sp.N(v, 15), 10)[0]} ⟹ S = {txt(v)}",
                                          caption=T("la valeur approchée fixe le multiple de π"))])
    if not is_int and not v.is_Rational and v.is_real is not False:
        def decimal():
            a = sp.N(v, 50)
            if not a.is_number:
                return None
            return item(latex=r"\approx " + tex(a), text=f"≈ {a}")
        res.pod(T("Approximation décimale"), decimal, primary=primary is None and not different(v, shown))

    if is_int:
        _integer_pods(v, res, primary)
    elif v.is_Rational:
        _rational_pods(v, res)
    elif v.is_real:
        res.pod(T("Fraction continue"), lambda: _continued_fraction(v), budget=2)
    elif v.is_number and v.is_finite:
        _complex_pods(v, res)


def _integer_pods(n, res, primary):
    n_int = int(n)
    big = abs(n_int) >= 10**40

    def factorization():
        if abs(n_int) < 2:
            return None
        fac = sp.factorint(abs(n_int), limit=None if not big else 10**6)
        parts = sorted(fac.items())
        latex = r" \cdot ".join(f"{p}^{{{e}}}" if e > 1 else f"{p}" for p, e in parts)
        text = " × ".join(f"{p}^{e}" if e > 1 else f"{p}" for p, e in parts)
        if n_int < 0:
            latex, text = "-" + latex, "-" + text
        if len(parts) == 1 and parts[0][1] == 1:
            return item(latex=latex + T(r"\quad\text{(nombre premier)}"), text=text + T(" (premier)"))
        return item(latex=latex, text=text)

    def primality():
        label = str(n_int) if len(str(n_int)) <= 24 else T("Ce nombre")
        if n_int < 2:
            return note(T("%(n)s n'est pas un nombre premier.", n=n_int))
        if sp.isprime(n_int):
            if n_int < 10**8:
                k = sp.primepi(n_int)
                return note(T("%(n)s est un nombre premier (le %(k)s).", n=label, k=_ordinal(k)))
            return note(T("%(n)s est un nombre premier.", n=label))
        return note(T("%(n)s n'est pas un nombre premier.", n=label))

    def divisors():
        if n_int == 0 or abs(n_int) > 10**30:
            return None
        cnt = sp.divisor_count(abs(n_int))
        items = []
        if cnt <= 64:
            ds = sp.divisors(abs(n_int))
            items.append(item(latex=", ".join(map(str, ds)), text=", ".join(map(str, ds))))
        items.append(note(T("%(n)s diviseurs — somme : %(s)s", n=cnt, s=sp.divisor_sigma(abs(n_int)))))
        return items

    def bases():
        a = abs(n_int)
        sign = "-" if n_int < 0 else ""
        rows = [
            item(latex=rf"{sign}{bin(a)[2:]}_{{2}}", text=f"{sign}{bin(a)[2:]}", caption=T("Binaire")),
            item(latex=rf"{sign}{oct(a)[2:]}_{{8}}", text=f"{sign}{oct(a)[2:]}", caption="Octal"),
            item(latex=rf"{sign}\mathrm{{{hex(a)[2:].upper()}}}_{{16}}", text=f"{sign}{hex(a)[2:].upper()}",
                 caption=T("Hexadécimal")),
        ]
        if 0 < n_int < 4000:
            r = roman(n_int)
            rows.append(item(latex=rf"\mathrm{{{r}}}", text=r, caption=T("Chiffres romains")))
        if abs(n_int) < 10**15:
            w = pick(french_words(n_int), english_words(n_int))
            rows.append(note(w) | {"caption": T("En toutes lettres")})
        return rows

    def properties():
        a = abs(n_int)
        props = [T("pair") if n_int % 2 == 0 else T("impair")]
        if n_int >= 0 and math.isqrt(n_int) ** 2 == n_int:
            props.append(T("carré parfait (%(r)s²)", r=math.isqrt(n_int)))
        r = round(a ** (1 / 3)) if a < 10**45 else None
        if r is not None and r**3 == a and a > 1:
            props.append(T("cube parfait (%(r)s³)", r=("-" if n_int < 0 else "") + str(r)))
        if 1 < n_int < 10**20 and sp.divisor_sigma(n_int) == 2 * n_int:
            props.append(T("nombre parfait"))
        if n_int >= 0:
            t = (math.isqrt(8 * n_int + 1) - 1) // 2
            if t * (t + 1) // 2 == n_int and n_int > 0:
                props.append(T("nombre triangulaire (T%(t)s)", t=t))
            if any(math.isqrt(5 * n_int * n_int + s) ** 2 == 5 * n_int * n_int + s for s in (4, -4)) and n_int > 0:
                props.append(T("nombre de Fibonacci"))
        f, k = 1, 1
        while f < n_int:
            k += 1
            f *= k
        if f == n_int and n_int > 2:
            props.append(T("factorielle (%(k)s!)", k=k))
        sentence = ", ".join(props)
        return note(sentence[0].upper() + sentence[1:] + ".")

    if primary == "roman":
        if not 0 < n_int < 4000:
            raise ParseError(T("Les chiffres romains ne s'écrivent que de 1 à 3999."))
        r = roman(n_int)
        parts = _roman_parts(r)
        res.add(T("Chiffres romains"), item(latex=rf"\mathrm{{{r}}}", text=r), primary=True)
        res.add(T("Décomposition"), item(latex=" + ".join(rf"\mathrm{{{sym}}}" for sym, _ in parts) + " = "
                                         + " + ".join(str(v) for _, v in parts),
                                         text=" + ".join(sym for sym, _ in parts) + " = " + " + ".join(str(v) for _, v in parts)))
        primary = "bases"
    if primary == "hex":                 # « 255 en hexadécimal »: the hexadecimal form first, not the binary row
        a_ = abs(n_int)
        sign = "-" if n_int < 0 else ""
        res.add(T("Hexadécimal"), item(latex=rf"{sign}\mathrm{{{hex(a_)[2:].upper()}}}_{{16}}", text=f"{sign}{hex(a_)[2:].upper()}"), primary=True)
        primary = "bases"
    if primary == "words" and abs(n_int) < 10**18:
        words = [note(pick(french_words(n_int), english_words(n_int)))]
        trad = french_words(n_int, reform=False)
        if pick("fr", "en") == "fr" and trad != words[0]["text"]:      # 1990 spelling first, then the traditional one
            words = [words[0] | {"caption": T("orthographe rectifiée (1990)")}, note(trad) | {"caption": T("orthographe traditionnelle")}]
        res.add(T("En toutes lettres"), words, primary=True)
        primary = "bases"
    order = [("factor", T("Décomposition en facteurs premiers"), factorization, 4),
             ("prime", T("Primalité"), primality, 3),
             ("divisors", T("Diviseurs"), divisors, 3),
             ("bases", T("Représentations"), bases, 2),
             ("props", T("Propriétés"), properties, 2)]
    if primary:
        order.sort(key=lambda t: t[0] != primary)
    if len(str(abs(n_int))) > 20:
        res.pod(T("Taille"), lambda: [note(T("%(n)s chiffres", n=len(str(abs(n_int))))),
                                   item(latex=r"\approx " + tex(sp.N(n, 15)), text=str(sp.N(n, 15)))])
    for key, title, fn, budget in order:
        pod = res.pod(title, fn, budget=budget, primary=(key == primary))
        if key == "factor":
            res.attach_steps(pod, lambda: st.factor_steps(n_int), budget=2)


def _repeating_decimal(r):
    p, q = abs(int(r.p)), int(r.q)
    whole, rem = divmod(p, q)
    digits, seen = [], {}
    while rem and rem not in seen and len(digits) < 300:
        seen[rem] = len(digits)
        rem *= 10
        digits.append(str(rem // q))
        rem %= q
    sign = "-" if r < 0 else ""
    if not rem:
        s = "".join(digits)
        return item(latex=f"{sign}{whole}" + (f".{s}" if s else ""), text=f"{sign}{whole}" + (f".{s}" if s else ""))
    if rem not in seen:
        return None
    k = seen[rem]
    pre, rep = "".join(digits[:k]), "".join(digits[k:])
    return item(latex=rf"{sign}{whole}.{pre}\overline{{{rep}}}", text=f"{sign}{whole}.{pre}({rep})",
                caption=T("Développement décimal périodique"))


def _continued_fraction(v):
    terms = []
    for t in sp.continued_fraction_iterator(v):
        terms.append(t)
        if len(terms) >= 15:
            break
    if not terms:
        return None
    body = ", ".join(str(t) for t in terms[1:])
    ell = r", \ldots" if len(terms) >= 15 else ""
    return item(latex=rf"[{terms[0]}; {body}{ell}]", text=f"[{terms[0]}; {body}{'...' if ell else ''}]")


def _rational_pods(r, res):
    res.pod(T("Développement décimal"), lambda: _repeating_decimal(r), primary=True)
    if abs(r) > 1:
        def mixed():
            sign = -1 if r < 0 else 1
            w, rem = divmod(abs(r.p), r.q)
            return item(latex=("-" if sign < 0 else "") + rf"{w}\tfrac{{{rem}}}{{{r.q}}}",
                        text=f"{'-' if sign < 0 else ''}{w} {rem}/{r.q}")
        res.pod(T("Fraction mixte"), mixed)
    res.pod(T("Fraction continue"), lambda: _continued_fraction(r))
    if 0 < r < 1 and r.q < 10**6:
        def egypt():
            fr = sp.egyptian_fraction(r)
            if len(fr) > 8:
                return None
            return item(latex=" + ".join(rf"\frac{{1}}{{{d}}}" for d in fr), text=" + ".join(f"1/{d}" for d in fr))
        res.pod(T("Fractions égyptiennes"), egypt, budget=2)


def _complex_pods(z, res, first=None):
    """Algebraic, polar (exponential and trigonometric) forms of z; ``first`` ("exp", "trig", "polar") puts the
    requested form first, as the primary result."""
    def alg():
        a, b = sp.re(z), sp.im(z)
        return item(sp.simplify(a) + sp.I * sp.simplify(b))
    if not first:
        res.pod(T("Forme algébrique"), alg, primary=True)

    def polar():
        r, th = sp.simplify(sp.Abs(z)), sp.simplify(sp.arg(z))
        lead_tex, lead_txt = ("", "") if r == 1 else (tex(r), txt(r) + " ")
        trig_tex = rf"\cos{{\left({tex(th)}\right)}} + i \sin{{\left({tex(th)}\right)}}"
        # e^{-i π/3}, not e^{i -π/3}
        sign, mag = ("-", -th) if th.could_extract_minus_sign() else ("", th)
        expo_tex, expo_txt = rf"e^{{{sign}i {tex(mag)}}}", f"e^({sign}i {txt(mag)})"
        return [item(latex=rf"{lead_tex}\, {expo_tex}" if r != 1 else expo_tex,
                     text=f"{lead_txt}{expo_txt}", caption=T("Forme exponentielle")),
                item(latex=rf"{lead_tex} \left({trig_tex}\right)" if r != 1 else trig_tex,
                     text=f"{lead_txt}(cos({txt(th)}) + i sin({txt(th)}))" if r != 1
                     else f"cos({txt(th)}) + i sin({txt(th)})", caption=T("Forme trigonométrique")),
                eq_item(Symbol("|z|"), r, caption=T("Module")), eq_item(Symbol("arg z"), th, caption="Argument")]
    if first:
        def chosen():
            items = polar()
            return [items[1], items[0]] + items[2:] if first == "trig" else items
        res.pod({"exp": T("Forme exponentielle"), "trig": T("Forme trigonométrique")}.get(first, T("Forme polaire")), chosen, primary=True)
        res.pod(T("Forme algébrique"), alg)
        return _complex_decimal(z, res)
    res.pod(T("Forme polaire"), polar)
    _complex_decimal(z, res)


def _complex_decimal(z, res):
    if not (sp.re(z).is_Rational and sp.im(z).is_Rational):
        res.pod(T("Approximation décimale"), lambda: item(latex=r"\approx " + tex(sp.N(z, 20)), text=str(sp.N(z, 20))))


def _matrix_expression_latex(text):
    """LaTeX of an expression of matrix literals, unevaluated ([[1,2],[3,4]] * [[0,1],[1,0]] stays a
    product); None for a single literal. Matrices would multiply even with evaluate=False, so each one
    is replaced by a non-commutative placeholder symbol, rendered, then put back."""
    s = preprocess(text)
    spans, k = [], 0
    while (i := s.find("Matrix(", k)) >= 0:
        depth, j = 0, i + len("Matrix")
        while j < len(s):
            depth += s[j] == "("
            depth -= s[j] == ")"
            j += 1
            if depth == 0:
                break
        spans.append((i, j))
        k = j
    if not spans or len(spans) > 8 or (len(spans) == 1 and s.strip() == s[spans[0][0]:spans[0][1]]):
        return None
    mats, out, last = {}, [], 0
    for idx, (i, j) in enumerate(spans):
        name = "ZMAT" + "ABCDEFGH"[idx]
        mats[name] = parse_math(s[i:j], raw=True)
        out.append(s[last:i] + name)
        last = j
    out.append(s[last:])
    local = {name: Symbol(name, commutative=False) for name in mats}
    with sp.evaluate(False):
        latex = tex(parse_math("".join(out), raw=True, local=local, evaluate=False))
    for name, M in mats.items():
        latex = latex.replace(name, tex(M))
    return latex


def _mat_eq(*pairs):
    """pairs of (name, matrix); the name may be (latex name, text name)."""
    pairs = [((n, n) if isinstance(n, str) else n, m) for n, m in pairs]
    return item(latex=r",\quad ".join(f"{n[0]} = {tex(m)}" for n, m in pairs),
                text=", ".join(f"{n[1]} = {txt(m)}" for n, m in pairs))


def _decompositions(M):
    """LU, QR, SVD, Jordan: shown only when the query asks for one."""
    def lu():
        L, U, perm = M.LUdecomposition()
        out = [_mat_eq(("L", L), ("U", U))]
        if perm:
            out.append(note(T("Avec permutation des lignes : %(p)s.", p=perm)))
        return out

    def qr():
        Q, R = M.QRdecomposition()
        return _mat_eq(("Q", Q.applyfunc(sp.simplify)), ("R", R.applyfunc(sp.simplify)))

    def svd():
        values = [sp.simplify(v) for v in M.singular_values() if v != 0]
        out = [item(latex=r",\; ".join(rf"\sigma_{{{k}}} = {tex(v)}" for k, v in enumerate(values, 1)),
                    text=", ".join(f"σ{k} = {txt(v)}" for k, v in enumerate(values, 1)), caption=T("Valeurs singulières"))]
        try:
            with time_limit(4):
                U, S_, V = M.singular_value_decomposition()
                order = sorted(range(S_.rows), key=lambda i: -float(S_[i, i]))
                U = U.extract(list(range(U.rows)), order)
                V = V.extract(list(range(V.rows)), order)
                S_ = sp.diag(*[S_[i, i] for i in order])
                ok = (U * S_ * V.H - M).applyfunc(sp.simplify) == sp.zeros(*M.shape)
            if ok:
                if max(sp.count_ops(m) for m in (U, S_, V)) > 120:
                    U, S_, V = (m.evalf(6) for m in (U, S_, V))
                out.append(_mat_eq(("U", U), ((r"\Sigma", "Σ"), S_), ("V", V)))
                out.append(note("M = U Σ Vᵀ"))
        except Exception:
            pass
        return out

    def jordan():
        P, J = M.jordan_form()
        return [_mat_eq(("J", J), ("P", P)), note("M = P J P⁻¹")]

    return [("lu", T("Décomposition LU"), lu), ("qr", T("Décomposition QR"), qr),
            ("svd", T("Décomposition en valeurs singulières"), svd), ("jordan", T("Forme de Jordan"), jordan)]


def matrix_pods(M, text, res, primary=None):
    try:
        expression = _matrix_expression_latex(text)
    except Exception:
        expression = None
    if expression:
        res.interpretation(expression, text)
        res.add(T("Résultat"), item(M), primary=primary is None)
    else:
        shown = parse_display(text)
        res.interpretation(tex(shown), text)
        if different(M, shown):
            res.add(T("Résultat"), item(M), primary=primary is None)
    rows, cols = M.shape
    square = rows == cols
    # many letters (a 4×4 of a…p): simplify, eigenvalues and row reduction take minutes; the determinant expanded and
    # the inverse as adjugate / determinant take milliseconds
    letters = rows >= 4 and len(M.free_symbols) >= rows
    det = (lambda: sp.expand(M.det(method="berkowitz"))) if letters else (lambda: sp.simplify(M.det()))

    def inverse():
        d = det()
        if d == 0:
            return note(T("La matrice n'est pas inversible (déterminant nul)."))
        if letters:
            return item(latex=rf"\frac{{1}}{{{tex(d)}}} {tex(M.adjugate(method='berkowitz').applyfunc(sp.expand))}",
                        text=f"(1/({txt(d)})) * {txt(M.adjugate(method='berkowitz').applyfunc(sp.expand))}")
        return item(sp.simplify(M.inv()))

    ops = []
    ops.append(("dims", T("Dimensions"), lambda: note(f"{rows} × {cols}" + (T(" (matrice carrée)") if square else ""))))
    if square:
        ops += [
            ("det", T("Déterminant"), lambda: item(latex=rf"\det = {tex(det())}", text=txt(det()))),
            ("trace", T("Trace"), lambda: item(latex=rf"\operatorname{{tr}} = {tex(M.trace())}", text=txt(M.trace()))),
            ("inv", T("Inverse"), inverse),
        ]
        if not letters or rows <= 4:
            ops.append(("charpoly", T("Polynôme caractéristique"), lambda: item(M.charpoly(Symbol("lambda")).as_expr())))
        if not letters:
            ops[-1:-1] = [("eigenvals", T("Valeurs propres"), lambda: _eigenvals(M)),
                          ("eigenvects", T("Vecteurs propres"), lambda: _eigenvects(M))]
            ops.append(("diag", T("Diagonalisation"), lambda: _diag(M)))
    ops += [("transpose", T("Transposée"), lambda: item(M.T))]
    if not letters:
        ops[-1:-1] = [("rank", T("Rang"), lambda: item(M.rank()))]
        ops += [("rref", T("Forme échelonnée réduite"), lambda: item(M.rref()[0])),
                ("nullspace", T("Noyau"), lambda: [item(v) for v in M.nullspace()] or
                 note(T("Noyau réduit au vecteur nul.")))]
    ops += [(key, title, fn) for key, title, fn in _decompositions(M) if key == primary]
    if primary:
        ops.sort(key=lambda t: t[0] != primary)
    for key, title, fn in ops:
        pod = res.pod(title, fn, budget=4 if rows <= 4 else 2, primary=(key == primary))
        if letters:
            continue           # steps for a 4×4 of sixteen letters: pages of cofactors, and minutes
        if key == "det" and rows <= 6:
            res.attach_steps(pod, lambda: st.det_steps(M))
        elif key == "inv" and rows <= 5:
            res.attach_steps(pod, lambda: st.inverse_steps(M))
        elif key in ("eigenvals", "eigenvects", "charpoly") and rows <= 3 and key == primary:
            res.attach_steps(pod, lambda: st.eigen_steps(M), budget=6)
        elif key == "rank" and rows <= 6:
            res.attach_steps(pod, lambda: st.rank_steps(M))
        elif key == "nullspace" and rows <= 5:
            res.attach_steps(pod, lambda: st.kernel_steps(M))
    if primary is not None:            # « trace de A^2 »: the trace before the matrix A^2 itself
        tgt = next((p for p in res.pods if p.get("primary") and p["title"] != T("Résultat")), None)
        i0 = next((i for i, p in enumerate(res.pods) if p["title"] == T("Résultat")), None)
        if tgt is not None and i0 is not None and res.pods.index(tgt) > i0:
            res.pods.remove(tgt)
            res.pods.insert(i0, tgt)


def _messy(v) -> bool:
    """Closed forms nobody wants to read (Cardano formulas, nested radicals ...)."""
    if sp.count_ops(v) > 15:
        return True
    if v.has(sp.I):
        im = sp.N(sp.im(v), 15)
        return abs(im) < 1e-12  # a real number written with complex radicals
    return False


def _eigenvals(M):
    ev = M.eigenvals()
    out = []
    for val, mult in ev.items():
        if _messy(val):
            a = sp.N(val, 12).as_real_imag()
            val = sp.Float(a[0], 12) + (sp.I * sp.Float(a[1], 12) if abs(a[1]) > 1e-12 else 0)
            lab = rf"\lambda \approx {tex(val)}"
            out.append(item(latex=lab, text=f"λ ≈ {txt(val)}"))
            continue
        lab = rf"\lambda = {tex(val)}"
        if not is_simple_number(val) and val.is_number:
            lab += r" \approx " + tex(sp.N(val, 8))
        if mult > 1:
            lab += T(r"\quad(\text{multiplicité } %(m)s)", m=mult)
        out.append(item(latex=lab, text=f"λ = {val}" + (f" (×{mult})" if mult > 1 else "")))
    return out


def _eigenvects(M):
    out = []
    if any(_messy(v) for v in M.eigenvals()):
        return None
    for val, mult, vecs in M.eigenvects():
        for v in vecs:
            out.append(item(latex=rf"\lambda = {tex(val)} :\; {tex(v.T)}", text=f"λ = {val}{colon()}{list(v)}"))
    return out


def _diag(M):
    if any(_messy(v) for v in M.eigenvals()):
        return None
    if not M.is_diagonalizable():
        return note(T("La matrice n'est pas diagonalisable."))
    P, D = M.diagonalize()
    return item(latex=rf"P = {tex(P)},\quad D = {tex(D)},\quad M = P D P^{{-1}}", text=f"P = {txt(P)}, D = {txt(D)}")


# ------------------------------------------------------------------ equations

def _nicer(e):
    """A shorter equivalent form of a solution: log(2)/log(3/2) rather than -log(2)/(-log(3) + log(2))."""
    if not getattr(e, "is_number", False) or not e.has(sp.log):
        return e
    cands = [e]
    try:
        with time_limit(2):
            s1 = sp.simplify(e)
            cands += [s1, sp.logcombine(s1, force=True), -sp.logcombine(sp.simplify(-e), force=True),
                      sp.simplify(sp.numer(e) * -1) / sp.simplify(sp.denom(e) * -1)]
    except Exception:
        pass
    ok = [c for c in cands if c.is_number and abs(complex(sp.N(c - e))) < 1e-12]
    return min(ok, key=lambda c: (sp.count_ops(c), len(str(c))))


def equation_pods(text, res, vars_text=None, reals=False):
    parts = split_top(text, (",", ";", " and ", " et "))
    rels = []
    for p in parts:
        r = split_relation(p)
        if r:
            lhs, rhs = parse_math(r[0]), parse_math(r[2])
            if isinstance(lhs, sp.MatrixBase) or isinstance(rhs, sp.MatrixBase):
                raise ParseError(T("Les équations matricielles ne sont pas prises en charge."))
            rels.append((r[1], lhs, rhs, r[0], r[2]))
        else:
            rels.append(("=", parse_math(p), S.Zero, p, "0"))
    variables = None
    if vars_text:
        variables = [Symbol(v) for v in re.findall(r"[a-z]", vars_text)]

    if any(op not in ("=", "==") for op, *_ in rels):
        return inequality_pods(rels, res, variables)

    eqs = [Eq(l, r) for _, l, r, *_ in rels]
    shown = [make_relation(parse_display(lt), "=", parse_display(rt)) for _, _, _, lt, rt in rels]
    res.interpretation(r",\quad ".join(tex(e) for e in shown), text)
    if not any(l.free_symbols or r.free_symbols for _, l, r, *_ in rels):    # 2 = 3, 0 = 0: no unknown
        ok = all(e is sp.true or (e is not sp.false and sp.simplify(e.lhs - e.rhs) == 0) for e in eqs)
        res.add(T("Résultat"), note(T("Vrai") if ok else T("Faux")), primary=True)
        return
    if any(e is sp.false for e in eqs):         # x = x + 1 reduces to 0 = 1
        res.add(T("Résultat"), note(T("Aucune solution : l'équation se réduit à une égalité toujours fausse.")),
                primary=True)
        return
    if eqs and all(e is sp.true for e in eqs):  # 0 = 0, x + 1 = 1 + x
        res.add(T("Résultat"), note(T("Toute valeur est solution : l'équation se réduit à une égalité toujours vraie.")),
                primary=True)
        return
    eqs = [e for e in eqs if e is not sp.true]
    free = set().union(*(e.free_symbols for e in eqs)) if eqs else set()
    if not free:
        ok = all(sp.simplify(e.lhs - e.rhs) == 0 for e in eqs)
        res.add(T("Résultat"), note(T("Vrai") if ok else T("Faux")), primary=True)
        return

    if len(eqs) == 1:
        e = eqs[0]
        expr = e.lhs - e.rhs
        if variables is None and len(free) == 2 and {s.name for s in free} == {"x", "y"}:
            x, y = Symbol("x"), Symbol("y")
            res.pod(T("Tracé implicite"), lambda: plotting.grid_plot(
                x, y, [(tex(shown[0]), expr)], "implicit", *(lambda w: (w, w))(_implicit_window([("", expr)], x, y))),
                budget=6, primary=True)
            res.pod(T("Solutions pour y"), lambda: [eq_item(y, s, with_approx=False) for s in sp.solve(expr, y)][:6] or None)
            res.pod(T("Forme alternative"), lambda: _alt_eq(expr))
            return
        x = variables[0] if variables else pick_var(expr)
        sol_holder = {}

        def solutions():
            domain = S.Reals if reals else S.Complexes
            if expr.has(sp.Abs):            # |x - 2| = 3: x is real
                xr = Symbol(x.name, real=True)
                sols = [s.subs(xr, x) for s in sp.solve(expr.subs(x, xr), xr)]
            else:
                try:
                    sols = [_nicer(s) for s in sp.solve(expr, x)]
                except NotImplementedError:          # ln(x - 1) - ln(x + 1): solveset decides below
                    sols = None
            if sols and not any(isinstance(s, sp.Piecewise) for s in sols):
                periodic = expr.has(sp.exp) or any(p_.exp.has(x) for p_ in expr.atoms(sp.Pow))
                if reals or (periodic and any(s_.is_real for s_ in sols)):
                    sols = [s for s in sols if s.is_real is not False]
                sol_holder["real"] = [s for s in sols if s.is_real]
                real = [eq_item(x, s, caption=T("Réelle") if s.is_real else None) for s in sols if s.is_real]
                comp = [eq_item(x, s, caption=T("Complexe")) for s in sols if s.is_real is not True]
                out = real + comp
                if out:
                    return out
            ss = sp.solveset(expr, x, domain)
            if isinstance(ss, sp.ConditionSet) and domain is S.Complexes and sols == []:
                ss = sp.solveset(expr, x, S.Reals)          # ln(x - 1) = ln(x + 1): nothing over the reals
                if ss is S.EmptySet:
                    return note(T("Aucune solution réelle."))
            if isinstance(ss, sp.ConditionSet):
                return None
            if ss is S.EmptySet:
                return note(T("Aucune solution réelle.") if reals else T("Aucune solution."))
            return item(latex=rf"{tex(x)} \in {tex(ss)}", text=f"{x} ∈ {ss}")

        pod = res.pod(T("Solutions"), solutions, budget=8, primary=True)
        res.attach_steps(pod, lambda: st.equation_steps(e.lhs, e.rhs, x))
        if "real" not in sol_holder and expr.free_symbols == {x}:
            res.pod(T("Solutions numériques"), lambda: _numeric_roots(expr, x, sol_holder), budget=5, primary=True)

        def general():
            if not expr.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc):
                return None
            ss = sp.solveset(expr, x, S.Reals)
            if isinstance(ss, (sp.ConditionSet, sp.FiniteSet)):
                return None
            return _periodic_items(ss, x) or item(latex=rf"{tex(x)} \in {tex(ss)}", text=f"{x} ∈ {ss}",
                                                  caption="n ∈ ℤ")

        res.pod(T("Solution générale réelle"), general, budget=4)

        def plot():
            if not expr.free_symbols <= {x}:
                return None
            real = [float(s) for s in sol_holder.get("real", []) if s.is_number]
            xr = plotting.default_xrange(x, [e.lhs, e.rhs], real)
            series = [(tex(shown[0].lhs), e.lhs), (tex(shown[0].rhs), e.rhs)]
            if e.rhs == 0:
                series = series[:1]
            pts = []
            for s in real[:12]:
                pts.append((s, float(sp.N(e.lhs.subs(x, s))), f"{x} ≈ {s:.6g}"))
            return plotting.line_plot(x, series, xrange=xr, points=pts)

        res.pod(T("Tracé"), plot)
        res.pod(T("Forme alternative"), lambda: _alt_eq(expr))
        return

    # systems
    vs = variables or sorted(free, key=lambda s: s.name)

    def system():
        sols = sp.solve(eqs, vs, dict=True)
        if not sols:
            return note(T("Aucune solution."))
        out = []
        for s in sols[:8]:
            out.append(item(latex=r",\quad ".join(f"{tex(k)} = {tex(v)}" for k, v in s.items()),
                            text=", ".join(f"{k} = {v}" for k, v in s.items())))
        return out

    pod = res.pod(T("Solutions"), system, budget=10, primary=True)
    res.attach_steps(pod, lambda: st.system_steps(eqs, vs))
    if len(vs) == 2 and free == set(vs):
        x, y = vs
        layers = [(tex(sh), e.lhs - e.rhs) for sh, e in zip(shown, eqs)]
        res.pod(T("Tracé"), lambda: plotting.grid_plot(
            x, y, layers, "implicit", *(lambda w: (w, w))(_implicit_window(layers, x, y))), budget=6)


def _alt_eq(expr):
    out, seen = [], set()
    for fn in (sp.factor, sp.expand):
        r = fn(expr)
        if different(r, expr) and r.free_symbols and sp.srepr(r) not in seen:
            seen.add(sp.srepr(r))
            out.append(item(latex=f"{tex(r)} = 0", text=f"{txt(r)} = 0"))
    return out or None


def _numeric_roots(expr, x, holder):
    import numpy as np
    xs = np.linspace(-20, 20, 2001)
    ys = plotting.evaluate(x, expr, xs)
    roots = []
    for k in range(len(xs) - 1):
        if np.isfinite(ys[k]) and np.isfinite(ys[k + 1]) and ys[k] * ys[k + 1] <= 0:
            try:
                r = sp.nsolve(expr, x, (float(xs[k]), float(xs[k + 1])), solver="bisect")
            except Exception:
                continue
            if abs(float(sp.N(expr.subs(x, r)))) < 1e-6 and not any(abs(float(r) - q) < 1e-8 for q in roots):
                roots.append(float(r))
        if len(roots) >= 10:
            break
    if not roots:
        return None
    holder["real"] = [sp.Float(r, 15) for r in roots]
    return [item(latex=rf"{tex(x)} \approx {r:.12g}", text=f"{x} ≈ {r:.12g}") for r in roots] + \
        [note(T("Racines réelles trouvées numériquement dans [−20, 20]."))]


def _interval_relational(s, x):
    pieces = list(s.args) if isinstance(s, sp.Union) else [s]
    lat, tx = [], []
    for iv in pieces:
        if isinstance(iv, sp.FiniteSet):
            for v in iv:
                lat.append(f"{tex(x)} = {tex(v)}")
                tx.append(f"{x} = {v}")
            continue
        if not isinstance(iv, sp.Interval):
            return None
        lt_lo = "<" if iv.left_open else r"\le"
        lt_hi = "<" if iv.right_open else r"\le"
        lo = "" if iv.start == -oo else f"{tex(iv.start)} {lt_lo} "
        hi = "" if iv.end == oo else f" {lt_hi} {tex(iv.end)}"
        lat.append(f"{lo}{tex(x)}{hi}" if lo or hi else rf"{tex(x)} \in \mathbb{{R}}")
        tlo = "" if iv.start == -oo else f"{iv.start} {'<' if iv.left_open else '≤'} "
        thi = "" if iv.end == oo else f" {'<' if iv.right_open else '≤'} {iv.end}"
        tx.append(f"{tlo}{x}{thi}")
    return item(latex=T(r"\quad\text{ou}\quad ").join(lat), text=T(" ou ").join(tx), caption=T("Forme relationnelle"))


def inequality_pods(rels, res, variables):
    shown = [make_relation(parse_display(lt), op, parse_display(rt)) for op, _, _, lt, rt in rels]
    res.interpretation(r",\quad ".join(tex(e) for e in shown), ", ".join(f"{lt} {op} {rt}" for op, _, _, lt, rt in rels))
    exprs = [make_relation(l, op if op != "==" else "=", r) for op, l, r, *_ in rels]
    exprs = [e.xreplace({fl: sp.nsimplify(fl, rational=True) for fl in e.atoms(sp.Float)}) for e in exprs]
    free = set().union(*(e.free_symbols for e in exprs))
    if len(free) != 1:
        raise ParseError(T("Seules les inéquations à une variable sont prises en charge."))
    x = next(iter(free))

    def solve_ineq():
        if len(exprs) == 1:
            s = sp.solve_univariate_inequality(exprs[0], x, relational=False)
        else:
            s = sp.reduce_inequalities(exprs, x).as_set()
        out = [item(latex=rf"{tex(x)} \in {tex(s)}", text=f"{x} ∈ {_set_text(s)}", caption=T("Intervalle")),
               _interval_relational(s, x)]
        if isinstance(s, sp.Interval):
            ends = [e_ for e_ in (s.start, s.end) if e_.is_finite and not e_.is_Rational]
            if ends:
                out.append(note(", ".join(f"{txt(e_)} ≈ {float(e_):.6g}" for e_ in ends)))
            holder["set"] = s
        return out

    holder = {}
    pod = res.pod(T("Solution"), solve_ineq, budget=8, primary=True)
    st_ = holder.get("set")
    if x.name in ("n", "k") and st_ is not None and (st_.start.is_finite or st_.end.is_finite):
        def integers():         # « à partir de quel n » : the integers in the solution set
            if st_.end is S.Infinity:
                k = sp.ceiling(st_.start) + (1 if st_.left_open and st_.start.is_integer else 0)
                return item(latex=rf"{tex(x)} \geq {k}", text=f"{x} ≥ {k}", caption=T("Plus petit entier : %(k)s", k=k))
            if st_.start is S.NegativeInfinity:
                k = sp.floor(st_.end) - (1 if st_.right_open and st_.end.is_integer else 0)
                return item(latex=rf"{tex(x)} \leq {k}", text=f"{x} ≤ {k}", caption=T("Plus grand entier : %(k)s", k=k))
            return None
        res.pod(T("Valeurs entières"), integers, primary=True)
    if len(exprs) == 1:
        res.attach_steps(pod, lambda: st.inequality_steps(exprs[0], x), budget=5)
        e = exprs[0]
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(shown[0].lhs), e.lhs), (tex(shown[0].rhs), e.rhs)]))


# ------------------------------------------------------------------ solve command / generic

def handle_solve(q, res):
    mi = re.match(r"^(?:isoler|isole|exprimer|exprime|express|isolate)\s+([a-z])\s+(?:dans|de|à\s+partir\s+de|from|in)\s+(.+?)"
                  r"(?:\s+en\s+fonction\s+de\s+[a-z](?:\s*(?:,|et)\s*[a-z])*)?$", q, re.I)
    if mi and split_relation(mi.group(2)):
        equation_pods(mi.group(2), res, vars_text=mi.group(1))
        return True
    m = _cmd(q, _SOLVE)
    if not m:
        return False
    body, reals = m.group(1), False
    body = re.sub(r"^(?:le\s+|the\s+|ce\s+|this\s+)?(?:syst[eè]me|system)(?:\s+d['’]\s*[eé]quations|\s+of\s+equations|"
                  r"\s+lin[eé]aire|\s+linear)?\s*:?\s*", "", body, flags=re.I)
    mr = re.match(r"^(.+?)\s+(?:over\s+the\s+reals|in\s+(?:the\s+)?reals|dans\s+r|sur\s+r|in\s+r|dans\s+ℝ|sur\s+ℝ|in\s+ℝ)$",
                  body, re.I)
    if mr:
        body, reals = mr.group(1), True
    mc = re.match(r"^(.+?)\s+(?:over\s+the\s+complex(?:es|\s+numbers)?|in\s+(?:the\s+)?complex(?:es|\s+numbers)?|"
                  r"dans\s+c|sur\s+c|in\s+c|dans\s+ℂ|sur\s+ℂ|in\s+ℂ)$", body, re.I)
    if mc:
        body = mc.group(1)
    mf = re.match(r"^(?:for|pour)\s+([a-z](?:\s*,\s*[a-z])*)\s*:\s*(.+)$", body, re.I)
    if mf:
        body = f"{mf.group(2)} for {mf.group(1)}"
    if _interval_solve(body, res):
        return True
    vars_text = None
    mv = _FOR_VARS.match(body)
    if mv:
        body, vars_text = mv.group(1), mv.group(2)
    equation_pods(body, res, vars_text=vars_text, reals=reals)
    return True


def _interval_solve(text, res):
    """'sin x = 0 sur [0, 2pi]': the solutions in an interval, exact or numerical; ]a, b] and [a, b[ are open at a or b."""
    lopen = ropen = False
    mo = re.search(r"([\[\]])\s*([^\[\]]+?)\s*[,;]\s*([^\[\]]+?)\s*([\[\]])\s*$", text)
    if mo and (mo.group(1) == "]" or mo.group(4) == "["):
        lopen, ropen = mo.group(1) == "]", mo.group(4) == "["
        text = text[:mo.start()] + f"[{mo.group(2)}, {mo.group(3)}]"
    body, var_name, lo, hi = extract_range(text)
    if lo is None or not re.search(r"\[|\]", text):
        return False
    r = split_relation(body)
    if not r:
        return False
    if r[1] not in ("=", "=="):
        return _interval_inequality(r, var_name, lo, hi, res)
    sides = parse_math(r[0]), parse_math(r[2])
    if not all(isinstance(v, sp.Expr) for v in sides):
        return False
    expr = sides[0] - sides[1]
    # sin(x) = 0.5: SymPy's solveset finds nothing with a float on [0, 2π]; 0.5 is meant as 1/2
    expr = expr.xreplace({f: sp.Rational(str(f)) for f in expr.atoms(sp.Float)})
    a, b = parse_math(lo), parse_math(hi)
    if not (a.is_extended_real and b.is_extended_real and a.is_number and b.is_number and a < b):
        raise ParseError(T("Intervalle invalide."))
    # ]0, +∞[ (« x^2 = 4 si x > 0 »): an infinite end is open; the numerical search and the plot keep a finite window
    lopen, ropen = lopen or a is S.NegativeInfinity, ropen or b is S.Infinity
    wa = float(a) if a.is_finite else (float(b) - 10 if b.is_finite else -10.0)
    wb = float(b) if b.is_finite else (float(a) + 10 if a.is_finite else 10.0)
    x = Symbol(var_name) if var_name else pick_var(expr)
    if expr.free_symbols - {x}:
        return False
    shown = make_relation(parse_display(r[0]), "=", parse_display(r[2]))
    lb, rb = "]" if lopen else "[", "[" if ropen else "]"
    res.interpretation(rf"{tex(shown)},\quad {tex(x)} \in \left{lb}{tex(a)},\, {tex(b)}\right{rb}",
                       f"{r[0]} = {r[2]}, {x} ∈ {lb}{lo.replace('oo', '∞')}, {hi.replace('oo', '∞')}{rb}")
    found = {}
    keep = lambda v: not ((lopen and abs(v - float(a)) < 1e-9) or (ropen and abs(v - float(b)) < 1e-9))

    def solutions():
        ss = None
        dom = sp.Interval(a, b, lopen, ropen)
        try:
            with time_limit(5):
                if a.is_finite and b.is_finite:
                    ss = sp.solveset(expr, x, dom)
                else:                       # SymPy answers EmptySet for sin(x) = 0 on ]0, oo[: solve on ℝ, then keep the interval
                    ss = sp.solveset(expr, x, S.Reals)
                    if isinstance(ss, sp.FiniteSet):
                        ss = sp.FiniteSet(*[v for v in ss if v.is_real and dom.contains(v) is S.true])
                        ss = ss if ss else S.EmptySet
                    elif ss is not S.EmptySet:
                        found["general"] = ss
                        ss = None
        except Exception:
            ss = None
        if isinstance(ss, sp.FiniteSet) and all(v.is_real for v in ss):
            vals = sorted(ss, key=lambda v: float(v))
            found["x"] = [float(v) for v in vals]
            return [eq_item(x, v) for v in vals][:24]
        if ss is S.EmptySet:
            found["x"] = []
            return note(T("Aucune solution sur cet intervalle."))
        roots = [v for v in _roots_in_interval(expr, x, wa, wb) if keep(v)]
        if "general" in found:              # infinitely many: the general form (x = nπ, n ∈ ℤ), then the first ones in the interval
            general = _periodic_items(found["general"], x) or [item(latex=tex(found["general"]), text=txt(found["general"]))]
            general.append(note(T("Une infinité de solutions : on garde celles de l'intervalle ; les premières :")))
            return general + [item(latex=rf"{tex(x)} \approx {v:.10g}", text=f"{x} ≈ {v:.10g}", caption=T("numérique"))
                              for v in roots][:12]
        found["x"] = roots
        if not roots:
            return note(T("Aucune solution trouvée numériquement sur cet intervalle."))
        return [item(latex=rf"{tex(x)} \approx {v:.10g}", text=f"{x} ≈ {v:.10g}", caption=T("numérique"))
                for v in roots][:24]

    res.pod(T("Solutions sur l'intervalle"), solutions, budget=8, primary=True)
    if "x" in found:
        res.add(T("Nombre de solutions"), item(latex=str(len(found["x"])), text=str(len(found["x"]))))
    res.pod(T("Tracé"), lambda: plotting.line_plot(
        x, [(tex(shown.lhs - shown.rhs) if shown.rhs != 0 else tex(shown.lhs), expr)], (wa, wb),
        points=[(v, 0.0, "") for v in found.get("x", [])]), budget=4)
    return True


def _interval_inequality(r, var_name, lo, hi, res):
    """'sin(x) > 1/2 sur [0, 2pi]'."""
    lhs, rhs = parse_math(r[0]), parse_math(r[2])
    lhs, rhs = (v.xreplace({f: sp.Rational(str(f)) for f in v.atoms(sp.Float)}) for v in (lhs, rhs))
    a, b = parse_math(lo), parse_math(hi)
    if not (a.is_real and b.is_real and a.is_number and b.is_number and a < b):
        raise ParseError(T("Intervalle invalide."))
    rel = make_relation(lhs, r[1], rhs)
    x = Symbol(var_name) if var_name else pick_var(lhs - rhs)
    if (lhs - rhs).free_symbols - {x}:
        return False
    shown = make_relation(parse_display(r[0]), r[1], parse_display(r[2]))
    res.interpretation(rf"{tex(shown)},\quad {tex(x)} \in \left[{tex(a)},\, {tex(b)}\right]",
                       f"{r[0]} {r[1]} {r[2]}, {x} ∈ [{lo}, {hi}]")

    def solve_():
        s = sp.solve_univariate_inequality(rel, x, relational=False, domain=sp.Interval(a, b))
        if s is S.EmptySet:
            return note(T("Aucune solution sur cet intervalle."))
        return _set_items(s, x)

    res.pod(T("Solution"), solve_, budget=8, primary=True)
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(shown.lhs), lhs), (tex(shown.rhs), rhs)], (float(a), float(b))),
            budget=4)
    return True


def _roots_in_interval(expr, x, a, b, n=4000):
    """Sign changes of expr on [a, b], refined with brentq (poles are rejected)."""
    import numpy as np
    from scipy.optimize import brentq
    xs = np.linspace(a, b, n)
    ys = plotting.evaluate(x, expr, xs)
    f = sp.lambdify(x, expr, "mpmath")
    roots = []
    for i in range(n - 1):
        y0, y1 = ys[i], ys[i + 1]
        if not (np.isfinite(y0) and np.isfinite(y1)):
            continue
        if y0 == 0:
            r = xs[i]
        elif y0 * y1 < 0:
            try:
                r = brentq(lambda t: float(sp.re(f(t))), xs[i], xs[i + 1], xtol=1e-14)
            except Exception:
                continue
            if abs(float(sp.re(f(r)))) > 1e-6 * (1 + abs(y0) + abs(y1)):
                continue                              # a pole, not a root
        else:
            continue
        if not roots or abs(r - roots[-1]) > 1e-9:
            roots.append(float(r))
    return roots[:50]


_FOR_VARS = re.compile(r"^(.+?)\s+(?:for|pour|en|with\s+respect\s+to|par\s+rapport\s+[aà]|d'inconnues?)\s+"
                       r"([a-z](?:\s*(?:,|and|et)\s*[a-z])*)$", re.I)


_MATRIX_POWER = re.compile(r"^\s*(\[\[[-\d\s,\[\]]+\]\])\s*(?:\^|\*\*)\s*\(?\s*(\d+)\s*\)?\s*$")


def _integer_matrix_power(q, res):
    """[[1,2],[3,4]]^1000000: SymPy diagonalizes large powers into radicals (√33); an integer matrix to an integer
    power is computed exactly by squaring, and described when its entries are too long to write."""
    m = _MATRIX_POWER.match(q)
    if not m or int(m.group(2)) <= 50:
        return False
    from sympy.polys.matrices import DomainMatrix
    M = parse_math(m.group(1))
    n = int(m.group(2))
    if not isinstance(M, sp.MatrixBase) or M.rows != M.cols or not all(v.is_Integer for v in M):
        return False
    a = max((abs(int(v)) for v in M), default=0)
    if a > 1 and n * M.rows * math.log10(a * M.rows) > 5 * 10 ** 6:
        return False           # entries of millions of digits: too long even to compute
    P = DomainMatrix.from_Matrix(M).convert_to(sp.ZZ) ** n
    entries = [[int(v) for v in row] for row in P.to_list()]
    digits = max(_digit_count(abs(v)) if v else 1 for row in entries for v in row)
    if digits <= 300:
        matrix_pods(sp.Matrix(entries), q, res)
        return True
    res.interpretation(tex(parse_display(m.group(1))) + f"^{{{n}}}", q)

    def sci(v):
        if not v:
            return "0", "0"
        d = _digit_count(abs(v))
        lead = str(abs(v) // 10 ** max(d - 10, 0))
        mant = ("-" if v < 0 else "") + lead[0] + "." + lead[1:]
        return rf"{mant} \times 10^{{{d - 1}}}", f"{mant} × 10^{d - 1}"
    cells = [[sci(v) for v in row] for row in entries]
    body = r" \\ ".join(" & ".join(c[0] for c in row) for row in cells)
    res.add(T("Résultat"), [item(latex=r"\approx \begin{pmatrix} " + body + r" \end{pmatrix}",
                                 text="≈ [" + ", ".join("[" + ", ".join(c[1] for c in row) + "]" for row in cells) + "]"),
                            note(T("Coefficients entiers exacts de %(n)s chiffres au plus : trop pour les écrire tous.",
                                   n=_grouped(digits)))], primary=True)
    d0 = M.det()
    res.add(T("Déterminant"), item(latex=rf"\det = ({tex(d0)})^{{{n}}}" if d0 < 0 else rf"\det = {tex(d0)}^{{{n}}}",
                                   text=f"({d0})^{n}" if d0 < 0 else f"{d0}^{n}"))
    return True


def handle_generic(q, res):
    if _interval_solve(q, res):
        return True
    mv = _FOR_VARS.match(q)
    if mv and split_relation(mv.group(1)):
        equation_pods(mv.group(1), res, vars_text=mv.group(2))
        return True
    parts = split_top(q, (",", ";"))
    if any(split_relation(p) for p in parts):
        # f(x) = expression  -> treat as a function definition
        if len(parts) == 1:
            lhs, op, rhs = split_relation(parts[0])
            mf = re.match(r"^([a-zA-Z])\s*\(\s*([a-z])\s*\)$", lhs.strip())
            if op == "=" and (mf and mf.group(1) not in rhs or lhs.strip() == "y" and not re.search(r"\by\b", rhs)):
                expr = parse_math(rhs)
                expression_pods(expr, rhs, res, label=tex(parse_display(lhs)) if mf else "y")
                return True
        equation_pods(q, res)
        return True
    if len(parts) > 1:
        values = [parse_math(p) for p in parts]
        res.interpretation(r",\; ".join(tex(parse_display(p)) for p in parts), q)
        res.add(T("Valeurs"), [item(v) for v in values], primary=True)
        nums = [v for v in values if getattr(v, "is_number", False) and v.is_real]
        if len(nums) == len(values):
            res.pod(T("Statistiques"), lambda: _stats_items(_stats(nums)))
        return True
    if huge_power(q, res):
        return True
    if _integer_matrix_power(q, res):
        return True
    e = parse_math(q)
    if isinstance(e, sp.MatrixBase):
        matrix_pods(e, q, res)
    elif isinstance(e, (bool, sp.logic.boolalg.BooleanAtom)):
        res.interpretation(tex(parse_display(q)), q)
        res.add(T("Résultat"), note(T("Vrai") if bool(e) else T("Faux")), primary=True)
    elif isinstance(e, (list, tuple)):
        raise ParseError(T("Les listes ne sont pas prises en charge ici."))
    elif not e.free_symbols:
        number_pods(e, q, res)
        terms = _FRACTION_SUM.findall(q) if _FRACTION_SUM_FULL.match(q) else []
        if len(terms) >= 2 and any(d for _, _, d in terms):
            fr = [sp.Rational(int(n_) * (-1 if sg.strip() == "-" else 1), int(d or 1)) for sg, n_, d in terms]
            pod = next((p for p in res.pods if p["title"] == T("Résultat")), None)
            res.attach_steps(pod, lambda: st.fraction_steps(fr))
    else:
        expression_pods(e, q, res)
    return True


_FRACTION_SUM_FULL = re.compile(r"^\s*-?\s*\d+(?:\s*/\s*\d+)?(?:\s*[+-]\s*\d+(?:\s*/\s*\d+)?){1,4}\s*$")
_FRACTION_SUM = re.compile(r"(^\s*-?|[+-])\s*(\d+)(?:\s*/\s*(\d+))?")


# ================================================================== exact sums of arctangents, summaries of data, sets, periodic functions

def _atan_sum_exact(e):
    """Σ c·arctan(r) + qπ (c integer, r exact) in closed form, or None. tan of the sum is exact by the addition formula
    tan(a + b) = (tan a + tan b) / (1 − tan a tan b), kept as a pair (numerator, denominator) so that tan = ∞ is allowed;
    the multiple of π then comes from the numerical value. Returns (value, tan of the sum as an expression or zoo)."""
    if not (e.is_number and e.has(sp.atan)) or e.has(sp.I):
        return None
    pairs = []
    for term in sp.Add.make_args(sp.expand(e)):
        c, rest = term.as_coeff_Mul()
        if isinstance(rest, sp.atan) and c.is_Integer and 0 < abs(c) <= 24 and rest.args[0].is_number:
            pairs += [(rest.args[0], 1 if c > 0 else -1)] * abs(int(c))
        elif rest == sp.pi and c.is_Rational and c.q in (1, 2, 3, 4, 6):
            t = sp.tan(c * sp.pi)
            pairs.append((S.One, S.Zero) if t is sp.zoo else (t, 1))
        else:
            return None
    if len(pairs) < 2:
        return None
    n, d = S.Zero, S.One
    for a, sgn in pairs:
        if isinstance(sgn, sp.Basic) and sgn == 0:          # tan = ∞ (a multiple of π/2): tan(x + π/2) = −1/tan x
            n, d = -d, n
            continue
        a = a * sgn
        n, d = sp.radsimp(n + a * d), sp.radsimp(d - a * n)
    if d == 0:
        base, t = sp.pi / 2, sp.zoo
    else:
        t = sp.radsimp(sp.nsimplify(n / d)) if (n / d).is_Rational else sp.radsimp(n / d)
        base = sp.atan(t)
    k = int(round(float((sp.N(e, 30) - sp.N(base, 30)) / sp.pi)))
    v = sp.nsimplify(base + k * sp.pi) if base.has(sp.pi) or base == 0 else base + k * sp.pi
    if abs(sp.N(e - v, 60)) > 1e-45 or sp.count_ops(v) >= sp.count_ops(e):
        return None
    return v, t


def _stats(nums):
    decimal = any(v.has(sp.Float) for v in nums)
    nums = [sp.nsimplify(v, rational=True) if v.is_Float else v for v in nums]
    n = len(nums)
    mean = sp.Add(*nums) / n
    dev2 = sp.Add(*[(v - mean) ** 2 for v in nums])
    out = {"n": n, "sum": sp.Add(*nums), "mean": mean, "median": _median(nums),
           "min": sp.Min(*nums), "max": sp.Max(*nums), "var_p": sp.simplify(dev2 / n), "decimal": decimal}
    out["range"] = out["max"] - out["min"]
    out["std_p"] = sp.sqrt(out["var_p"])
    if n > 1:
        out["var_s"] = sp.simplify(dev2 / (n - 1))
        out["std_s"] = sp.sqrt(out["var_s"])
    counts = {}
    for v in nums:
        counts[v] = counts.get(v, 0) + 1
    top = max(counts.values())
    if top > 1 and len(set(counts.values())) > 1:
        out["mode"] = sorted((v for v, c in counts.items() if c == top), key=float)
    return out


def _stat(st_, key, label):
    return _named(label, st_[key], key not in ("min", "max", "range"), st_["decimal"])


def _mode_values(st_):
    vals = [_decimal(v)[1] if st_["decimal"] else None for v in st_["mode"]]
    return (", ".join(vals) if st_["decimal"] else ", ".join(tex(v) for v in st_["mode"]),
            ", ".join(vals) if st_["decimal"] else ", ".join(txt(v) for v in st_["mode"]))


def _stats_items(st_):
    rows = [_named(T("effectif"), sp.Integer(st_["n"]), False), _stat(st_, "sum", T("somme")),
            _stat(st_, "mean", T("moyenne")), _stat(st_, "median", T("médiane"))]
    if "mode" in st_:
        lt, tx = _mode_values(st_)
        rows.append(item(latex=rf"\text{{{T('mode')}}} = " + lt, text=f"{T('mode')} = " + tx))
    rows += [_stat(st_, "min", "min"), _stat(st_, "max", "max"), _stat(st_, "range", T("étendue")),
             _stat(st_, "var_p", T("variance")), _stat(st_, "std_p", T("écart type"))]
    if "var_s" in st_:
        rows += [_stat(st_, "var_s", T("variance (échantillon)")), _stat(st_, "std_s", T("écart type (échantillon)"))]
    return rows


def _set_items(s, x):
    out = [item(latex=rf"{tex(x)} \in {tex(s)}", text=f"{x} ∈ {_set_text(s)}")]
    if isinstance(s, (sp.Interval, sp.Union)) and s != S.Reals:
        try:
            out.append(_interval_relational(s, x))
        except Exception:
            pass
    return out


def _periodic_pieces(ss):
    """Union of {a·n + b | n ∈ ℤ} -> [(a, b)], merged when the offsets are evenly spaced; None otherwise."""
    sets = list(ss.args) if isinstance(ss, sp.Union) else [ss]
    pieces = []
    for st_ in sets:
        if not (isinstance(st_, sp.ImageSet) and st_.base_sets == (S.Integers,)):
            return None
        lam = st_.lamda
        (n,) = lam.variables
        e = sp.expand(lam.expr)
        a, b = e.coeff(n, 1), e.coeff(n, 0)
        if a == 0 or sp.expand(a * n + b - e) != 0 or a.free_symbols or b.free_symbols:
            return None
        pieces.append((abs(a), b))
    periods = {a for a, _ in pieces}
    if len(periods) == 1 and len(pieces) > 1:
        a = periods.pop()
        m = len(pieces)
        offs = sorted((sp.Mod(b, a) for _, b in pieces), key=float)
        if all(sp.simplify(offs[i + 1] - offs[i] - a / m) == 0 for i in range(m - 1)):
            return [(a / m, offs[0])]
    return pieces


def _periodic_items(ss, x):
    pieces = _periodic_pieces(ss)
    if not pieces:
        return None
    n = Symbol("n")
    out = []
    for a, b in pieces:
        e = a * n + b
        out.append(item(latex=rf"{tex(x)} = {tex(e)}", text=f"{x} = {txt(e)}", caption="n ∈ ℤ"))
    return out
