"""Query engine: a (French or English) query -> a list of result "pods".

``answer(query)`` is the single entry point. Each pod is a dict::

    {"title": str, "items": [{"latex", "text", "caption"?}], "plot": {...}?, "primary": bool}
"""

from __future__ import annotations

import math
import re
import signal
import threading
import time
from contextlib import contextmanager

import sympy as sp
from sympy import Derivative, Eq, Integral, Limit, Matrix, Product, S, Sum, Symbol, oo

from . import plotting
from . import steps as st
from .i18n import T, pick
from .numbers import english_words, french_words, roman
from .parsing import (ParseError, make_relation, parse_math, pick_var, preprocess, split_relation, split_top,
                      strip_accents)
from .units import (convert_temperature, find_constant, related_conversions, try_unit_conversion,
                    unit_label, unit_text)

TOTAL_BUDGET = 20.0


# ================================================================== timeouts

class Timeout(BaseException):  # not caught by generic "except Exception"
    pass


_deadlines: list[float] = []


def _arm():
    if not _deadlines:
        signal.setitimer(signal.ITIMER_REAL, 0)
    else:
        signal.setitimer(signal.ITIMER_REAL, max(_deadlines[-1] - time.monotonic(), 0.001))


def _on_alarm(*_):
    raise Timeout()


@contextmanager
def time_limit(seconds: float):
    """Nestable wall-clock limit (main thread, POSIX only; no-op elsewhere)."""
    if threading.current_thread() is not threading.main_thread() or not hasattr(signal, "SIGALRM"):
        yield
        return
    if signal.getsignal(signal.SIGALRM) is not _on_alarm:
        signal.signal(signal.SIGALRM, _on_alarm)
    deadline = time.monotonic() + seconds
    if _deadlines:
        deadline = min(deadline, _deadlines[-1])
    _deadlines.append(deadline)
    _arm()
    try:
        yield
    finally:
        _deadlines.pop()
        _arm()


# ================================================================== formatting

def tex(e) -> str:
    if isinstance(e, str):
        return e
    out = sp.latex(e, ln_notation=True)
    # artefact of unevaluated parsing: "1 \cdot \frac{1}{2}" -> "\frac{1}{2}"
    return re.sub(r"(?<![\w.}^_])1 \\cdot ", "", out)


def txt(e) -> str:
    if isinstance(e, str):
        return e
    if isinstance(e, sp.Equality):
        return f"{txt(e.lhs)} = {txt(e.rhs)}"
    if isinstance(e, sp.MatrixBase):
        return str(e.tolist()).replace("**", "^")
    return sp.sstr(e).replace("**", "^")


def nice_num(v, digits=10):
    """Exact integers / short terminating decimals as-is, everything else rounded."""
    v = sp.nsimplify(v) if isinstance(v, float) else v
    if v.is_Integer:
        return v, True
    if v.is_Rational:
        q = int(v.q)
        while q % 2 == 0:
            q //= 2
        while q % 5 == 0:
            q //= 5
        if q == 1 and len(str(v.q)) <= 6:
            return sp.Float(v, max(len(str(abs(v.p))), 1)), True
    return sp.Float(sp.N(v, digits), digits), False


def num_str(v, digits=10):
    v = sp.sympify(v)
    if v.is_Rational:
        p, q = int(v.p), int(v.q)
        k = 0
        while (10**k) % q and k < 7:
            k += 1
        if (10**k) % q == 0:
            digits_str = str(abs(p) * (10**k // q)).rjust(k + 1, "0")
            whole, frac = digits_str[: len(digits_str) - k], digits_str[len(digits_str) - k:]
            out = ("-" if p < 0 else "") + whole + ("." + frac if k else "")
            return out, True
    n, exact = nice_num(v, digits)
    s = f"{float(n):.{digits}g}" if abs(float(n)) >= 1e-4 or n == 0 else f"{float(n):.{digits}e}"
    if "e" in s:
        mant, exp = s.split("e")
        return f"{mant}e{int(exp)}", exact
    return s, exact


def sci(v, digits=10):
    """LaTeX and text in scientific notation, e.g. 2.99792458 × 10^8."""
    f = float(sp.N(v, digits + 2))
    if f == 0:
        return "0", "0"
    exp = int(math.floor(math.log10(abs(f))))
    if -3 <= exp < 6:
        s, _ = num_str(v, digits)
        return s, s
    mant = f / 10**exp
    m = f"{mant:.{digits - 1}f}".rstrip("0").rstrip(".")
    if exp == 0:
        return m, m
    return rf"{m} \times 10^{{{exp}}}", f"{m} × 10^{exp}"


def item(e=None, latex=None, text=None, caption=None):
    it = {"latex": latex if latex is not None else tex(e), "text": text if text is not None else txt(e)}
    if caption:
        it["caption"] = caption
    return it


def note(text):
    """A plain-text item (rendered as prose, not math)."""
    return {"plain": text, "text": text}


def is_simple_number(v) -> bool:
    return bool(getattr(v, "is_Rational", False)) and (v.q < 1000) or bool(getattr(v, "is_Float", False))


def approx(v, digits=15):
    return sp.N(v, digits)


def eq_item(lhs, rhs, with_approx=True, caption=None, label=None):
    """« lhs = rhs (≈ decimal) »; label is the plain-text left side when lhs is LaTeX."""
    lt, ltt = (tex(lhs), label or txt(lhs))
    if getattr(rhs, "has", None) and rhs.has(sp.CRootOf):
        a = approx(rhs, 12)
        return item(latex=rf"{lt} \approx {tex(a)}", text=f"{ltt} ≈ {txt(a)}", caption=caption)
    latex, text = f"{lt} = {tex(rhs)}", f"{ltt} = {txt(rhs)}"
    if with_approx and getattr(rhs, "is_number", False) and rhs.is_finite and not is_simple_number(rhs):
        try:
            a = approx(rhs, 12)
            if a.is_number and not a.has(sp.zoo, sp.nan):
                latex += r" \approx " + tex(a)
                text += " ≈ " + txt(a)
        except Exception:
            pass
    return item(latex=latex, text=text, caption=caption)


def different(a, b) -> bool:
    try:
        return tex(a) != tex(b)
    except Exception:
        return True


# ================================================================== result

class Result:
    def __init__(self):
        self.pods: list[dict] = []
        self.timed_out: list[str] = []
        self.numeric = False          # « numériquement »: decimal answers wanted
        self.volatile = False         # depends on today's date: never cached
        self.start = time.monotonic()

    def add(self, title, content, primary=False):
        if content is None or content == [] or content == {}:
            return None
        pod = {"title": title, "items": [], "primary": primary}
        if isinstance(content, dict) and "type" in content:      # a plot
            pod["plot"] = content
        elif isinstance(content, dict) and ("latex" in content or "plain" in content):
            pod["items"] = [content]
        elif isinstance(content, dict):
            pod["items"] = content.get("items", [])
            if content.get("plot"):
                pod["plot"] = content["plot"]
            if not pod["items"] and "plot" not in pod:
                return None
        else:
            pod["items"] = list(content)
        self.pods.append(pod)
        return pod

    def pod(self, title, fn, budget=4.0, primary=False):
        """Compute a pod under a time budget; silently skip it on failure."""
        if time.monotonic() - self.start > TOTAL_BUDGET - 1:
            return None
        try:
            with time_limit(budget):
                content = fn()
        except Timeout:
            self.timed_out.append(title)
            return None
        except (ParseError, ValueError, TypeError, NotImplementedError, ZeroDivisionError,
                AttributeError, IndexError, KeyError, RecursionError, ArithmeticError,
                sp.PolynomialError, sp.CoercionFailed):
            return None
        except Exception:
            return None
        return self.add(title, content, primary=primary)

    def attach_steps(self, pod, fn, budget=5.0):
        """Compute a step-by-step solution for ``pod`` (silently skipped on failure)."""
        if not pod or time.monotonic() - self.start > TOTAL_BUDGET - 2:
            return
        try:
            with time_limit(budget):
                tree = fn()
        except Timeout:
            return
        except Exception:
            return
        if tree:
            pod["steps"] = st.flatten(tree)

    def interpretation(self, latex, text=None):
        self.add(T("Interprétation"), item(latex=latex, text=text or latex))


# ================================================================== query cleanup

_FILLER = re.compile(
    r"^(?:what\s+is|what's|compute|calculate|evaluate|find|give\s+me|"
    r"calcul(?:e|er|ez)|[eé]valu(?:e|er|ez)|combien\s+(?:font|fait|vaut)|que\s+vaut|"
    r"quelle\s+est\s+la\s+valeur\s+de|quel\s+est|quelle\s+est|donne(?:-moi)?|trouve(?:r)?|cherche(?:r)?)\s+",
    re.I)

OF = r"(?:\s+(?:of|de|du|des|of\s+the)\b|\s*d['’]|\s*:)?\s*"


def clean_query(q: str) -> str:
    q = q.strip().replace("’", "'")
    q = re.sub(r"\s+", " ", q)
    if not re.search(r"\d\s*(?:\.\.\.|…)$", q):
        q = re.sub(r"[?.!]+$", lambda m: "" if "!" not in m.group(0) else m.group(0), q).strip()
    prev = None
    while prev != q:
        prev = q
        q = _FILLER.sub("", q).strip()
    return q


def _cmd(q, pattern):
    return re.match(rf"^(?:{pattern})(?![A-Za-zÀ-ÿ]){OF}(.+)$", q, re.I | re.S)


_RANGE_PATTERNS = [
    # x in [a, b] / x ∈ [a ; b]
    r"^(?P<e>.*?)\s*(?:,|\bfor\b|\bpour\b)?\s*\b(?P<v>[a-z]|theta|θ)\s*(?:=|∈|\bin\b|\bdans\b)\s*[\[\]]\s*(?P<a>[^\[\]]+?)\s*[,;]\s*(?P<b>[^\[\]]+?)\s*[\[\]]\s*$",
    # x = a..b
    r"^(?P<e>.*?)\s*(?:,|\bfor\b|\bpour\b)?\s*\b(?P<v>[a-z]|theta|θ)\s*=\s*(?P<a>.+?)\s*\.\.\s*(?P<b>.+?)\s*$",
    # on [a, b] / sur [a, b]
    r"^(?P<e>.*?)\s*(?:\bon\b|\bover\b|\bsur\b|\bin\b|\bdans\b|\bfor\b|\bpour\b|,)\s*\[\s*(?P<a>[^\[\]]+?)\s*[,;]\s*(?P<b>[^\[\]]+?)\s*\]\s*$",
    # (x) from a to b / de a à b / between a and b / entre a et b
    r"^(?P<e>.*?)\s*(?:(?:,|\bfor\b|\bpour\b)\s*(?P<v>[a-z]|theta|θ)\s+)?(?:\bfrom\b|\bde\b|\bbetween\b|\bentre\b|\ballant\s+de\b)\s+(?P<a>.+?)\s+(?:\bto\b|\bà\b|\ba\b|\band\b|\bet\b|\bjusqu'à\b)\s+(?P<b>.+?)\s*$",
]


def extract_range(s):
    """'x^2 from 0 to 1' -> ('x^2', None, '0', '1'); returns (s, None, None, None) if no range."""
    for pat in _RANGE_PATTERNS:
        m = re.match(pat, s, re.I)
        if m and m.group("e").strip():
            v = m.groupdict().get("v")
            return m.group("e").strip(), "theta" if v == "θ" else v, m.group("a"), m.group("b")
    return s, None, None, None


# Plain SymPy functions (not classes) evaluate even with evaluate=False: show them as written.
_DISPLAY_FUNCTIONS = {name: sp.Function(name) for name in ("gcd", "lcm", "pgcd", "ppcm")}


def parse_display(text, **kw):
    """Parse without evaluation for the interpretation pod (falls back to evaluated)."""
    kw["local"] = {**_DISPLAY_FUNCTIONS, **(kw.get("local") or {})}
    try:
        if "log_" in text:
            return parse_math(text, evaluate=False, **kw)
        with sp.evaluate(False):
            return parse_math(text, evaluate=False, **kw)
    except Exception:
        return parse_math(text, **kw)


# ================================================================== handlers

def handle_temperature(q, res):
    r = convert_temperature(q)
    if not r:
        return False
    value, src, dst, results = r
    sym = {"C": r"^\circ\mathrm{C}", "F": r"^\circ\mathrm{F}", "K": r"\,\mathrm{K}"}
    txts = {"C": "°C", "F": "°F", "K": "K"}
    res.interpretation(rf"{tex(value)}{sym[src]} \;\to\; {sym[dst].lstrip('^').lstrip(chr(92)+',')}",
                       f"{value} {txts[src]} → {txts[dst]}")

    def fmt(kind):
        s, exact = num_str(results[kind], 8)
        rel = "" if exact else r"\approx "
        return item(latex=f"{rel}{s}{sym[kind]}", text=f"{'' if exact else '≈ '}{s} {txts[kind]}")

    res.add(T("Résultat"), [fmt(dst)], primary=True)
    res.add(T("Autres unités"), [fmt(k) for k in "CFK" if k not in (src, dst)])
    return True


def handle_constant(q, res):
    c = find_constant(q)
    if not c:
        return False
    name, quantity, symbol, si = c
    value = sp.physics.units.convert_to(quantity, si)
    res.interpretation(rf"\text{{{name}}}\;({symbol})", name)
    ratio = sp.simplify(value / si)
    sl, st = sci(ratio, 12)
    res.add(T("Valeur"), item(latex=f"{symbol} = {sl}\\;{unit_label(si)}", text=f"{symbol} = {st} {unit_text(si)}"),
            primary=True)
    coeff, base = sp.physics.units.convert_to(
        quantity, [sp.physics.units.meter, sp.physics.units.kg, sp.physics.units.second, sp.physics.units.ampere,
                   sp.physics.units.kelvin, sp.physics.units.mol]).as_coeff_Mul()
    if sp.srepr(base) != sp.srepr(si):
        bl, bt = sci(coeff, 12)
        res.add(T("Unités SI de base"), item(latex=f"{bl}\\;{unit_label(base)}", text=f"{bt} {unit_text(base)}"))
    return True


def handle_units(q, res):
    try:
        r = try_unit_conversion(q)
    except ParseError:
        raise
    except Exception:
        return False
    if not r:
        return False
    source, target, ratio = r
    tl, tt = unit_label(target), unit_text(target)
    res.interpretation(rf"{unit_label(source)} \;\to\; {tl}", f"{unit_text(source)} → {tt}")
    s, exact = num_str(ratio, 10)
    items = [item(latex=f"{'' if exact else chr(92) + 'approx '}{s}\\;{tl}", text=f"{'' if exact else '≈ '}{s} {tt}")]
    if ratio.is_Rational and ratio.q != 1 and ratio.q < 10**6:
        items.append(item(latex=f"{tex(ratio)}\\;{tl}", text=f"{ratio} {tt}", caption=T("Valeur exacte")))
    res.add(T("Résultat"), items, primary=True)

    def others():
        out, si = related_conversions(source, exclude=(target, source.as_coeff_Mul()[1]))
        rows = [item(latex=f"{sci(r, 8)[0]}\\;{unit_label(unit)}", text=f"{sci(r, 8)[1]} {unit_text(unit)}")
                for r, unit in out]
        coeff, units_part = si.as_coeff_Mul()
        rows.append(item(latex=f"{sci(coeff, 8)[0]}\\;{unit_label(units_part)}",
                         text=f"{sci(coeff, 8)[1]} {unit_text(units_part)}", caption=T("Unités SI de base")))
        return rows

    res.pod(T("Autres conversions"), others)
    return True


# ------------------------------------------------------------------ ODE

_ODE_TRIGGER = re.compile(r"(?<![A-Za-z_])[yf]\s*'|\bdy\s*/\s*d[xt]|\bd\^?2\s*y\s*/\s*d[xt]\^?2")


def handle_ode(q, res):
    if not _ODE_TRIGGER.search(q):
        return False
    m = _cmd(q, r"solve|r[eé]soudre|r[eé]sous|dsolve|integrate")
    body = m.group(1) if m else q
    body, _, range_lo, range_hi = extract_range(body)
    xrange_ = (parse_math(range_lo), parse_math(range_hi)) if range_lo else None
    parts = split_top(body, (",", ";", " and ", " et "))
    fname = "f" if re.search(r"(?<![A-Za-z_])f\s*'", body) else "y"
    indep = "t" if re.search(r"\bt\b", body) and not re.search(r"\bx\b", body) else "x"
    x = Symbol(indep)
    Y = sp.Function(fname)
    local = {f"{fname}d{k}": Derivative(Y(x), (x, k)) for k in range(1, 5)}
    local[f"{fname}fun"] = Y(x)

    def convert(s):
        s = re.sub(rf"\bd\^?2\s*{fname}\s*/\s*d{indep}\^?2", f"{fname}d2", s)
        s = re.sub(rf"\bd{fname}\s*/\s*d{indep}", f"{fname}d1", s)
        for k in (4, 3, 2, 1):
            primes = "'" * k
            s = re.sub(rf"(?<![A-Za-z_]){fname}\s*{primes}(?:\s*\(\s*{indep}\s*\))?", f"{fname}d{k}", s)
        s = re.sub(rf"(?<![A-Za-z_]){fname}\s*\(\s*{indep}\s*\)", f"{fname}fun", s)
        s = re.sub(rf"(?<![A-Za-z_]){fname}(?![A-Za-z_0-9])", f"{fname}fun", s)
        return s

    eqs, ics = [], {}
    for part in parts:
        ic = re.match(rf"^{fname}\s*('*)\s*\(\s*([^)]+)\)\s*=\s*(.+)$", part)
        if ic and not re.search(indep, ic.group(2)):
            order = len(ic.group(1))
            at = parse_math(ic.group(2))
            val = parse_math(ic.group(3))
            key = Y(at) if order == 0 else Derivative(Y(x), (x, order)).subs(x, at)
            ics[key] = val
            continue
        rel = split_relation(part)
        if rel:
            lhs, rhs = parse_math(convert(rel[0]), local=local), parse_math(convert(rel[2]), local=local)
        else:
            lhs, rhs = parse_math(convert(part), local=local), S.Zero
        eqs.append(Eq(lhs, rhs))
    if not eqs:
        raise ParseError(T("Équation différentielle introuvable."))
    eq = eqs[0]

    def prime_tex(latex):
        for k in (4, 3, 2, 1):
            latex = latex.replace(sp.latex(Derivative(Y(x), (x, k))), fname + "'" * k)
            latex = latex.replace(sp.latex(Derivative(Y(x), (x, k)).subs(x, Symbol("_a")))
                                  .replace("_a", ""), fname + "'" * k)
        latex = latex.replace(sp.latex(Y(x)), fname)
        # y^{2}{\left(x \right)} -> y^{2}
        return re.sub(r"%s\^\{([^{}]+)\}\{\\left\(%s \\right\)\}" % (fname, re.escape(sp.latex(x))),
                      fname + r"^{\1}", latex)

    try:
        main_part = next(p for p in parts if not re.match(rf"^{fname}\s*'*\s*\([^)]*\)\s*=", p) or
                         re.search(indep, p.split("=")[0]))
        rel = split_relation(main_part)
        with sp.evaluate(False):
            lhs_d = parse_math(convert(rel[0] if rel else main_part), local=local, evaluate=False)
            rhs_d = parse_math(convert(rel[2]), local=local, evaluate=False) if rel else S.Zero
        eq_tex = f"{sp.latex(lhs_d, order='none')} = {sp.latex(rhs_d, order='none')}"
    except Exception:
        eq_tex = tex(eq)
    ic_tex = "".join(rf",\quad {fname}{chr(39) * (len(k.args[0].args[1:]) if isinstance(k, sp.Subs) else 0)}"
                     rf"({tex(k.args[2][0] if isinstance(k, sp.Subs) else k.args[0])}) = {tex(v)}"
                     for k, v in ics.items())
    res.interpretation(prime_tex(eq_tex) + ic_tex, body)

    sol_holder = {}

    def solve_ode():
        sol = sp.dsolve(eq, Y(x), ics=ics or None)
        sols = sol if isinstance(sol, list) else [sol]
        sol_holder["sols"] = sols
        return [item(s) for s in sols]

    solved = None
    if not res.numeric:
        solved = res.pod(T("Solution") if ics else T("Solution générale"), solve_ode, budget=10, primary=True)
    if ics and (res.numeric or solved is None):
        try:
            with time_limit(8):
                _ode_numeric_pods(eq, Y, x, ics, xrange_, res, primary=True)
        except (Timeout, ParseError, ValueError, TypeError, ArithmeticError):
            pass

    def kind():
        hints = sp.classify_ode(eq, Y(x))
        labels = {
            "separable": T("Équation à variables séparables"),
            "1st_linear": T("Équation linéaire du premier ordre"),
            "Bernoulli": T("Équation de Bernoulli"),
            "1st_exact": T("Équation exacte"),
            "nth_linear_constant_coeff_homogeneous": T("Linéaire homogène à coefficients constants"),
            "nth_linear_constant_coeff_undetermined_coefficients": T("Linéaire à coefficients constants (avec second membre)"),
            "nth_linear_constant_coeff_variation_of_parameters": T("Linéaire à coefficients constants (avec second membre)"),
            "1st_homogeneous_coeff_best": T("Équation homogène du premier ordre"),
            "Riccati_special_minus2": T("Équation de Riccati"),
            "Liouville": T("Équation de Liouville"),
            "2nd_power_series_ordinary": T("Linéaire du second ordre (séries entières)"),
        }
        order = sp.ode_order(eq.lhs - eq.rhs, Y(x))
        found = [labels[h] for h in hints if h in labels]
        out = [note(T("Équation différentielle d'ordre %(n)s", n=order))]
        if found:
            out.append(note(found[0]))
        return out

    res.pod(T("Classification"), kind, budget=3)

    def plot():
        sols = sol_holder.get("sols")
        if not sols or not ics:
            return None
        series = [(tex(s.lhs), s.rhs) for s in sols if not s.rhs.free_symbols - {x}]
        if not series:
            return None
        return plotting.line_plot(x, series, xrange=tuple(float(v) for v in xrange_) if xrange_ else (-5, 5))

    res.pod(T("Tracé de la solution"), plot)
    return True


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
        m = re.match(r"^d\^?(\d)?\s*/\s*d([a-z])\^?\d?\s*(.+)$", q)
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
    x = Symbol(var_name) if var_name else pick_var(f)
    shown = parse_display(rest)
    D = Derivative(shown, (x, n))
    op_tex = rf"\frac{{d}}{{d{tex(x)}}}" if n == 1 else rf"\frac{{d^{{{n}}}}}{{d{tex(x)}^{{{n}}}}}"
    d_tex = rf"{op_tex}\left({tex(shown)}\right)" if shown.is_Add or shown.is_Mul else f"{op_tex} {tex(shown)}"
    res.interpretation(d_tex, rest)
    holder = {}

    def compute():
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
    res.attach_steps(pod, lambda: st.derivative_steps(f, x, n, target=d))
    if at is not None:
        a = parse_math(at)
        res.pod(T("Valeur en %(x)s = %(a)s", x=x, a=txt(a)), lambda: eq_item(sp.Subs(D, x, a), sp.simplify(d.subs(x, a))))
    res.pod(T("Formes alternatives"), lambda: alternate_forms(d, x))
    if d.free_symbols <= {x}:
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f), (tex(sp.Symbol("f'")) if n == 1 else f"f^{{({n})}}", d)]))
    return True


_INTEG = (r"(?:definite\s+|indefinite\s+)?(?:integrate|integral|int[eé]grale(?:\s+(?:d[eé]finie|ind[eé]finie))?|"
          r"int[eé]grer|int[eé]gre|primitive|antiderivative|anti-derivative|∫)")


def handle_integral(q, res):
    m = _cmd(q, _INTEG)
    if not m:
        return False
    rest = m.group(1).strip()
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
    m = re.match(rf"^{_LIM}\s*_?\{{?\s*([a-z])\s*{_ARROW}\s*([^\s}}]+?)\s*\}}?\s*(?:of\s+|de\s+|,\s*)?(.+)$", q, re.I)
    if m:
        var_name, pt, body = m.group(1), m.group(2), m.group(3)
    else:
        m = re.match(rf"^{_LIM}{OF}(.+?)\s*(?:,|\bas\b|\bwhen\b|\bquand\b|\blorsque\b|\bfor\b|\bpour\b|\ben\b)?\s*"
                     rf"\b([a-z])\s*{_ARROW}\s*(.+)$", q, re.I)
        if m:
            body, var_name, pt = m.group(1), m.group(2), m.group(3)
        else:
            m = re.match(rf"^{_LIM}{OF}(.+?)\s+(?:at|en|in)\s+(.+)$", q, re.I)
            if not m:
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
            v = sp.limit(f, x, a, dir=direction or "+")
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


def handle_sum(q, res):
    m = re.match(r"^(?P<k>sum|Σ|∑|product|Π|∏)_\{?(?P<v>[a-z])\s*=\s*(?P<a>[^}^]+)\}?\^\{?(?P<b>[^}\s]+)\}?\s*(?P<e>.+)$",
                 q, re.I)
    if not m:
        m = re.match(rf"^(?P<k>{_SUM})\s*(?:of|de|des|du)?\s*(?P<e>.+?)\s*(?:,|\bfor\b|\bpour\b)?\s*\b(?P<v>[a-z])\s*"
                     r"(?:=|\bfrom\b|\bde\b|\ballant\s+de\b)\s*(?P<a>.+?)\s*(?:\bto\b|\.\.|\bà\b|\ba\b|\bjusqu'à\b)\s*(?P<b>.+)$",
                     q, re.I)
    if not m:
        return False
    is_prod = m.group("k").lower() in ("product", "produit", "π", "∏")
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
        if r.has(Sum, Product):
            return None
        r = sp.simplify(r)
        holder["r"] = r
        return eq_item(expr, r)

    res.pod(T("Résultat"), compute, budget=10, primary=True)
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


_SERIES = (r"(?:(?:taylor|maclaurin|laurent|power)\s+(?:series|expansion)(?:\s+expansion)?|taylor|maclaurin|"
           r"series(?:\s+expansion)?|s[eé]rie(?:\s+de\s+(?:taylor|maclaurin))?|"
           r"d[eé]veloppement\s+(?:limit[eé]|en\s+s[eé]rie(?:\s+enti[eè]re)?|de\s+taylor)|dl)")


def handle_series(q, res):
    m = _cmd(q, _SERIES)
    if not m:
        return False
    rest = m.group(1)
    order = 5
    mo = re.match(r"^(.+?)\s*,?\s*(?:(?:to|up\s+to|jusqu'à|à|a)\s+)?(?:l'|the\s+)?(?:order|ordre)\s*(\d+)\s*$", rest, re.I)
    if mo:
        rest, order = mo.group(1), int(mo.group(2))
    order = min(order, 30)
    var_name, point = None, "0"
    mp = re.match(r"^(.+?)\s*(?:,|\s(?:at|around|about|near|en|autour\s+de|au\s+voisinage\s+de))\s*(?:([a-z])\s*=\s*)?(.+)$",
                  rest, re.I)
    if mp:
        rest, var_name, point = mp.group(1), mp.group(2), mp.group(3)
    f = parse_math(rest)
    x = Symbol(var_name) if var_name else pick_var(f)
    x0, _ = _parse_point(point)
    res.interpretation(T(r"\text{série de } %(f)s \text{ en } %(x)s = %(x0)s\text{ à l'ordre } %(n)s",
                         f=tex(parse_display(rest)), x=tex(x), x0=tex(x0), n=order),
                       T("série de %(f)s en %(x)s = %(x0)s, ordre %(n)s", f=rest, x=x, x0=x0, n=order))
    holder = {}

    def compute():
        s = sp.series(f, x, x0, order + 1)
        holder["s"] = s
        return item(s)

    pod = res.pod(T("Développement en série"), compute, budget=10, primary=True)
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


_PLOT = (r"(?:plot|graph|draw|sketch|trace[rz]?|dessine[rz]?|repr[eé]sente[rz]?|courbe|graphe|graphique)"
         r"(?:\s+(?:the\s+)?(?:graph|curve|function|la\s+courbe(?:\s+repr[eé]sentative)?|le\s+graphe|la\s+fonction))?")


_3D = r"\s+(?:en|in)\s+3\s*-?d\b|\s+3\s*-?d\b|\s+en\s+trois\s+dimensions|\s+in\s+three\s+dimensions"


def handle_plot(q, res):
    m3 = _lead_cmd(q, r"plot\s*3d|plot\s+3-?d|3-?d\s+plot|surface(?:\s+3d)?|trac[eé]r?\s+(?:en\s+)?3d|graphe?\s+3d")
    m = m3 or _cmd(q, _PLOT)
    if not m:
        return False
    text, n3 = re.subn(_3D, "", m.group(1), flags=re.I)
    want3d = bool(m3) or n3 > 0
    text = re.sub(r"^z\s*=\s*", "", text.strip())
    rest, var_name, lo, hi = extract_range(text)
    parts = split_top(rest, (",", " and ", " et ", ";"))
    rels = [split_relation(p) for p in parts]
    if any(r and r[1] in ("=", "==") for r in rels):
        exprs = []
        for p, r in zip(parts, rels):
            if r:
                exprs.append((tex(make_relation(parse_math(r[0]), "=", parse_math(r[2]))),
                              parse_math(r[0]) - parse_math(r[2])))
            else:
                exprs.append((tex(parse_math(p)), parse_math(p)))
        free = set().union(*(e.free_symbols for _, e in exprs))
        if len(free) == 2:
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


def _implicit_window(exprs, xs, ys, lo=None, hi=None):
    if lo is not None:
        a, b = float(parse_math(lo)), float(parse_math(hi))
        return (a, b)
    pts = []
    try:
        with time_limit(2):
            for _, e in exprs:
                for v, other in ((xs, ys), (ys, xs)):
                    for r in sp.solve(e.subs(other, 0), v):
                        if r.is_real:
                            pts.append(abs(float(r)))
    except Exception:
        pass
    R = max(pts) * 1.5 if pts else 5
    R = min(max(R, 2), 1e6)
    return (-R, R)


# ------------------------------------------------------------------ algebra commands

_TRANSFORMS = [
    (r"factor(?:i[sz]e)?|factoris(?:e|er|ez)", lambda: T("Forme factorisée"), sp.factor),
    (r"expand|d[eé]velopp(?:e|er|ez)", lambda: T("Forme développée"), sp.expand),
    (r"simplif(?:y|ie|ier|iez)|r[eé]duire|r[eé]duis", lambda: T("Forme simplifiée"), sp.simplify),
    (r"partial\s+fractions?(?:\s+decomposition)?|apart|(?:d[eé]composition\s+en\s+)?[eé]l[eé]ments\s+simples|"
     r"fractions?\s+partielles", lambda: T("Décomposition en éléments simples"), sp.apart),
    (r"together|combine|r[eé]duire\s+au\s+m[eê]me\s+d[eé]nominateur", lambda: T("Même dénominateur"), sp.together),
    (r"trigsimp|simplif(?:y|ier)\s+trig\w*", lambda: T("Simplification trigonométrique"), sp.trigsimp),
    (r"lin[eé]ari(?:ser|se|ze)", lambda: T("Forme linéarisée"), lambda e: sp.fu(e)),
]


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
            holder["r"] = r
            return item(r)

        res.pod(title(), compute, budget=10, primary=True)
        if "r" in holder:
            x = pick_var(e)
            res.pod(T("Formes alternatives"), lambda: alternate_forms(holder["r"], x, exclude=[e]))
        return True
    return False


_DIGITS = re.compile(r"^(?:N\s*\(\s*(?P<e1>.+?)\s*,\s*(?P<n1>\d+)\s*\)|(?P<e2>.+?)\s+(?:to|with|à|avec|en)\s+(?P<n2>\d+)\s+"
                     r"(?:digits|significant\s+digits|decimals|decimal\s+places|d[eé]cimales|chiffres(?:\s+significatifs)?))$",
                     re.I)


def handle_digits(q, res):
    m = _DIGITS.match(q)
    if not m:
        return False
    body = m.group("e1") or m.group("e2")
    n = min(int(m.group("n1") or m.group("n2")), 5000)
    e = parse_math(body)
    res.interpretation(tex(parse_display(body)) + T(r"\;\text{ avec %(n)s chiffres}", n=n),
                       T("%(e)s, avec %(n)s chiffres", e=body, n=n))
    res.pod(T("Approximation à %(n)s chiffres", n=n), lambda: item(sp.N(e, n)), budget=10, primary=True)
    return True


_MATRIX_OPS = {
    "det": r"determinant|d[eé]terminant|det",
    "inv": r"inverse|inverser|inverse\s+matrix|matrice\s+inverse",
    "transpose": r"transpose|transpos[eé]e",
    "eigenvals": r"eigenvalues?|valeurs\s+propres",
    "eigenvects": r"eigenvectors?|vecteurs\s+propres",
    "rank": r"rank|rang",
    "trace": r"trace",
    "rref": r"rref|row\s+reduce|[eé]chelonn[eé]e\s+r[eé]duite|[eé]chelonner|forme\s+[eé]chelonn[eé]e",
    "charpoly": r"characteristic\s+polynomial|polyn[oô]me\s+caract[eé]ristique",
    "nullspace": r"kernel|null\s*space|noyau",
    "diag": r"diagonali[sz]e[r]?|diagonalisation|diagonalization",
    "lu": r"(?:d[eé]composition|factori[sz]ation)\s+lu|lu(?:\s+(?:decomposition|factori[sz]ation))?",
    "qr": r"(?:d[eé]composition|factori[sz]ation)\s+qr|qr(?:\s+(?:decomposition|factori[sz]ation))?",
    "svd": r"svd|singular\s+value\s+decomposition|singular\s+values|d[eé]composition\s+en\s+valeurs\s+singuli[eè]res|"
           r"valeurs\s+singuli[eè]res",
    "jordan": r"(?:forme|r[eé]duite|d[eé]composition)\s+de\s+jordan|jordan(?:\s+(?:normal\s+)?(?:form|decomposition))?",
}


def handle_matrix_command(q, res):
    for key, pattern in _MATRIX_OPS.items():
        m = _cmd(q, pattern)
        if m and re.search(r"[\[{]", m.group(1)):
            M = parse_math(m.group(1))
            if not isinstance(M, sp.MatrixBase):
                raise ParseError(T("Une matrice est attendue, par ex. [[1,2],[3,4]]."))
            matrix_pods(M, m.group(1), res, primary=key)
            return True
    return False


# ------------------------------------------------------------------ number theory phrases

def handle_number_phrases(q, res):
    pats = [
        (r"^is\s+(.+?)\s+(?:a\s+)?prime(?:\s+number)?$", "prime"),
        (r"^(.+?)\s+est[- ]il\s+(?:un\s+(?:nombre\s+)?)?premier$", "prime"),
        (r"^(.+?)\s+(?:is\s+)?prime\s*\?$", "prime"),
        (r"^(?:prime\s+factori[sz]ation|factori[sz]ation|d[eé]composition(?:\s+en)?(?:\s+produit\s+de)?\s+facteurs\s+premiers)"
         r"\s*(?:of|de|du)?\s*(.+)$", "factor"),
        (r"^(?:divisors|diviseurs)\s*(?:of|de|du)?\s*(.+)$", "divisors"),
        (r"^(.+?)\s+(?:in|en)\s+(?:binary|binaire)$", "bases"),
        (r"^(.+?)\s+(?:in|en)\s+(?:hexad[eé]cimal|hex)$", "bases"),
        (r"^(.+?)\s+(?:in|en)\s+(?:roman\s+numerals?|chiffres\s+romains)$", "bases"),
        (r"^(.+?)\s+(?:in|en)\s+(?:words|lettres|toutes\s+lettres)$", "bases"),
    ]
    for pat, primary in pats:
        m = re.match(pat, q, re.I)
        if m:
            n = parse_math(m.group(1))
            if n.is_Integer:
                number_pods(n, m.group(1), res, primary=primary)
                return True
            raise ParseError(T("Un nombre entier est attendu."))
    m = re.match(r"^(\d+)\s*(?:st|nd|rd|th|e|[eè]me|i[eè]me)\s+(?:prime(?:\s+number)?|nombre\s+premier)$", q, re.I)
    if m:
        k = int(m.group(1))
        if k > 10**7:
            raise ParseError(T("Rang trop grand."))
        res.interpretation(rf"p_{{{k}}}", T("%(k)s nombre premier", k=_ordinal(k)))
        res.pod(T("Résultat"), lambda: item(sp.prime(k)), primary=True)
        return True
    m = re.match(r"^(gcd|pgcd|lcm|ppcm|greatest\s+common\s+divisor|plus\s+grand\s+commun\s+diviseur|"
                 r"least\s+common\s+multiple|plus\s+petit\s+commun\s+multiple)\s*(?:of|de|des|du|entre)?\s*(.+?)\s+(?:and|et)\s+(.+)$",
                 q, re.I)
    if m:
        name = m.group(1).lower()
        fn = sp.gcd if name.startswith(("gcd", "pgcd", "greatest", "plus grand")) else sp.lcm
        label = pick("pgcd", "gcd") if fn is sp.gcd else pick("ppcm", "lcm")
        a, b = parse_math(m.group(2)), parse_math(m.group(3))
        res.interpretation(rf"\operatorname{{{label}}}({tex(a)}, {tex(b)})", f"{label}({a}, {b})")
        pod = res.pod(T("Résultat"), lambda: item(fn(a, b)), primary=True)
        if a.is_Integer and b.is_Integer:
            res.attach_steps(pod, lambda: st.gcd_steps(a, b))
        return True
    return False


# ================================================================== modular arithmetic

_MOD = r"(?:mod|modulo)"
_CONGRUENCE = re.compile(r"^(?P<l>.+?)\s*(?:≡|==?)\s*(?P<r>.+?)\s*(?:\(\s*" + _MOD + r"\s+(?P<m1>[^()]+?)\s*\)|"
                         + _MOD + r"\s+(?P<m2>.+?))$", re.I)


def _strip_solve(q):
    m = _cmd(q, _SOLVE)
    return m.group(1).strip() if m else q


def _modulus(text):
    n = parse_math(text)
    if not (getattr(n, "is_Integer", False) and n > 0):
        raise ParseError(T("Le module doit être un entier positif."))
    return int(n)


def _not_invertible(a, n):
    return note(T("%(a)s n'est pas inversible modulo %(n)s.", a=a, n=n))


def handle_modular(q, res):
    """a mod n, a^b mod n (b may be huge or negative), modular inverses and congruences."""
    body = _strip_solve(q)
    m = re.match(r"^(?:modular\s+inverse|inverse\s+modulaire|inverse)\s+(?:of|de|du)\s+(.+?)\s+" + _MOD + r"\s+(.+)$",
                 body, re.I)
    if m:
        a, n = parse_math(m.group(1)), _modulus(m.group(2))
        if not a.is_Integer:
            raise ParseError(T("Un nombre entier est attendu."))
        res.interpretation(rf"{tex(a)}^{{-1}} \bmod {n}", f"{a}^-1 mod {n}")
        res.pod(T("Résultat"), lambda: item(sp.Integer(pow(int(a), -1, n))) if math.gcd(int(a), n) == 1
                else _not_invertible(a, n), primary=True)
        return True
    if not ("≡" in body or re.search(r"(?<![A-Za-z])" + _MOD + r"(?![A-Za-z(])", body, re.I)):
        return False
    parts = split_top(body, (",", ";"))
    congruences = [_CONGRUENCE.match(p.strip()) for p in parts]
    if all(congruences):
        _congruence_pods([(c.group("l"), c.group("r"), c.group("m1") or c.group("m2")) for c in congruences], res)
        return True
    if "≡" in body:
        raise ParseError(T("Précisez le module, par ex. « x^2 ≡ 2 mod 7 »."))
    if len(parts) > 1 or split_relation(body):
        return False
    m = re.match(r"^(.+?)\s+" + _MOD + r"\s+(.+)$", body, re.I)
    if not m:
        return False
    left, n = m.group(1).strip(), _modulus(m.group(2))
    # a^b mod n with integers: modular power, without computing a^b (b may be 10^18, or negative)
    mp = re.match(r"^(\(\s*-?\d+\s*\)|\d+)\s*\^\s*(.+)$", left)
    if mp:
        a, b = parse_math(mp.group(1)), parse_math(mp.group(2))
        if a.is_Integer and getattr(b, "is_Integer", False):
            res.interpretation(rf"{tex(parse_display(left))} \bmod {n}", f"{left} mod {n}")
            if b < 0 and math.gcd(int(a), n) != 1:
                res.add(T("Résultat"), _not_invertible(a, n), primary=True)
            else:
                res.add(T("Résultat"), item(sp.Integer(pow(int(a), int(b), n))), primary=True)
            return True
    a = parse_math(left)
    if not getattr(a, "is_Integer", False):
        return False      # a fraction, a real or an expression: Mod() as parsed (real remainder)
    res.interpretation(rf"{tex(parse_display(left))} \bmod {n}", f"{left} mod {n}")
    res.add(T("Résultat"), item(sp.Integer(int(a) % n)), primary=True)
    return True


def _horner(coeffs, v, n):
    acc = 0
    for c in coeffs:
        acc = (acc * v + c) % n
    return acc


def _congruence_pods(rels, res):
    exprs, mods, xs = [], [], set()
    for l, r, mtext in rels:
        e = sp.expand(parse_math(l) - parse_math(r))
        exprs.append(e)
        mods.append(_modulus(mtext))
        xs |= e.free_symbols
    if len(xs) != 1:
        raise ParseError(T("Une congruence à une seule inconnue est attendue."))
    x = xs.pop()
    coeffs = []
    for e in exprs:
        try:
            p = sp.Poly(e, x)
        except sp.PolynomialError:
            p = None
        if p is None or not all(c.is_Integer for c in p.all_coeffs()):
            raise ParseError(T("Une congruence polynomiale à coefficients entiers est attendue."))
        coeffs.append([int(c) for c in p.all_coeffs()])
    res.interpretation(
        r",\quad ".join(rf"{tex(parse_display(l))} \equiv {tex(parse_display(r))} \pmod{{{n}}}"
                        for (l, r, _), n in zip(rels, mods)),
        ", ".join(f"{l} ≡ {r} (mod {n})" for (l, r, _), n in zip(rels, mods)))

    def compute():
        modulus = sp.ilcm(*mods) if len(mods) > 1 else mods[0]
        if modulus <= 10**6:
            sols = [v for v in range(modulus) if all(_horner(c, v, n) == 0 for c, n in zip(coeffs, mods))]
        elif all(len(c) <= 2 for c in coeffs):
            # linear: a x + b ≡ 0 (mod n) -> x ≡ r (mod n/g), then the Chinese remainder theorem
            pairs = []
            for c, n in zip(coeffs, mods):
                a, b = (c[0], c[1]) if len(c) == 2 else (0, c[0])
                g = math.gcd(a, n)
                if b % g:
                    return note(T("Aucune solution."))
                pairs.append(((-b // g) * pow(a // g, -1, n // g) % (n // g), n // g))
            from sympy.ntheory.modular import solve_congruence
            found = solve_congruence(*pairs)
            if found is None:
                return note(T("Aucune solution."))
            sols, modulus = [int(found[0])], int(found[1])
        elif len(exprs) == 1:
            from sympy.ntheory.residue_ntheory import polynomial_congruence
            sols = sorted(int(v) for v in polynomial_congruence(exprs[0], modulus))
        else:
            raise ParseError(T("Module trop grand pour cette congruence."))
        if not sols:
            return note(T("Aucune solution."))
        out = [item(latex=rf"{tex(x)} \equiv {v} \pmod{{{modulus}}}", text=f"{x} ≡ {v} (mod {modulus})")
               for v in sols[:30]]
        if len(sols) > 30:
            out.append(note(T("… %(n)s solutions en tout.", n=len(sols))))
        return out

    res.pod(T("Solutions"), compute, budget=10, primary=True)


# ================================================================== equations in integers

_IN_INTEGERS = (r"(?:en\s+(?:nombres\s+)?entiers(?:\s+relatifs)?|(?:dans|sur)\s+(?:ℤ|z)|"
                r"(?:in|over)\s+(?:the\s+)?(?:integers|ℤ|z))")


def handle_integer_equation(q, res):
    """Diophantine equations: « 3x + 5y = 1 en entiers », « integer solutions of x^2 + y^2 = 25 »."""
    body = _strip_solve(q)
    m = (re.match(rf"^(.+?)\s+{_IN_INTEGERS}$", body, re.I)
         or re.match(r"^(?:solutions?\s+enti[eè]res?|integer\s+solutions?|[eé]quation\s+diophantienne|"
                     r"diophantine(?:\s+equation)?)\s*(?:de|of|du|:)?\s+(.+)$", body, re.I))
    if not m:
        return False
    text = m.group(1).strip()
    if len(split_top(text, (",", ";"))) > 1:
        raise ParseError(T("Une seule équation à la fois est prise en charge ici."))
    rel = split_relation(text)
    if not rel or rel[1] != "=":
        raise ParseError(T("Une équation est attendue, par ex. « 3x + 5y = 1 en entiers »."))
    e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
    syms = sorted(e.free_symbols, key=str)
    try:
        p = sp.Poly(e, *syms) if syms else None
    except sp.PolynomialError:
        p = None
    if p is None or not all(c.is_Rational for c in p.coeffs()):
        raise ParseError(T("Une équation polynomiale à coefficients entiers est attendue."))
    e = sp.expand(e * sp.ilcm(*[c.q for c in p.coeffs()]))
    res.interpretation(rf"{tex(parse_display(rel[0]))} = {tex(parse_display(rel[2]))},\quad "
                       + ", ".join(tex(s) for s in syms) + r" \in \mathbb{Z}",
                       f"{text}, {', '.join(map(str, syms))} ∈ ℤ")

    def compute():
        from sympy.solvers.diophantine import diophantine
        sols = diophantine(e, syms=syms)
        if not sols:
            return note(T("Aucune solution entière."))
        params = sorted(set().union(*(sp.Tuple(*s).free_symbols for s in sols)) - set(syms), key=str)
        names = [n for n in "kmpqrs" if Symbol(n) not in syms]
        ren = {t: Symbol(names[i]) for i, t in enumerate(params[:len(names)])}
        caption = ", ".join(str(v) for v in ren.values()) + " ∈ ℤ" if ren else None
        out = []
        for s in sorted(sols, key=sp.default_sort_key)[:40]:
            vals = [sp.sympify(v).xreplace(ren) for v in s]
            out.append(item(latex=r",\; ".join(f"{tex(v)} = {tex(val)}" for v, val in zip(syms, vals)),
                            text=", ".join(f"{v} = {txt(val)}" for v, val in zip(syms, vals)), caption=caption))
        if len(sols) > 40:
            out.append(note(T("… %(n)s solutions en tout.", n=len(sols))))
        return out

    res.pod(T("Solutions entières"), compute, budget=10, primary=True)
    return True


# ================================================================== recurrences

def _subscripts_to_calls(s):
    """u_{n+1} -> u(n+1), u_(n-1) -> u(n-1), u_n -> u(n), u_0 -> u(0)."""
    s = re.sub(r"(?<![A-Za-z_])([a-zA-Z])_\{([^{}]+)\}", r"\1(\2)", s)
    s = re.sub(r"(?<![A-Za-z_])([a-zA-Z])_\(([^()]+)\)", r"\1(\2)", s)
    return re.sub(r"(?<![A-Za-z_])([a-zA-Z])_(\d+|[nk])(?![A-Za-z0-9])", r"\1(\2)", s)


def handle_recurrence(q, res):
    """u(n+1) = 2u(n) + 1, u(0) = 0  ->  closed form (rsolve) and first terms."""
    body = _strip_solve(q)
    body = re.sub(r"^(?:suite|s[eé]quence|r[eé]currence|relation\s+de\s+r[eé]currence|recurrence(?:\s+relation)?)"
                  r"\s*(?:d[eé]finie\s+par|defined\s+by|:)?\s*", "", body, flags=re.I)
    s = _subscripts_to_calls(body)
    parts = [p.strip() for p in split_top(s, (",", ";"))]
    term = re.compile(r"(?<![A-Za-z_])([a-zA-Z])\s*\(\s*([nk])\s*(?:([+-])\s*(\d+))?\s*\)")
    main = None
    for k, p in enumerate(parts):
        found = {}
        for f, var, sign, c in term.findall(p):
            found.setdefault((f, var), set()).add(int(c or 0) * (-1 if sign == "-" else 1))
        for (f, var), shifts in found.items():
            if len(shifts) >= 2 and split_relation(p) and split_relation(p)[1] == "=":
                main = (k, f, var, sorted(shifts))
    if main is None:
        return False
    k_main, f, var, shifts = main
    n = Symbol(var, integer=True)
    u = sp.Function(f)
    loc = {f: u, var: n}
    lhs, _, rhs = split_relation(parts[k_main])
    eq = parse_math(lhs, local=loc) - parse_math(rhs, local=loc)
    inits = {}
    for k, p in enumerate(parts):
        if k == k_main:
            continue
        mi = re.match(rf"^{f}\s*\(\s*(-?\d+)\s*\)\s*=\s*(.+)$", p)
        if not mi:
            raise ParseError(T("Conditions initiales attendues sous la forme u(0) = 1."))
        inits[int(mi.group(1))] = parse_math(mi.group(2))
    shown = [rf"{tex(parse_display(lhs, local=loc))} = {tex(parse_display(rhs, local=loc))}"]
    shown += [rf"{f}({i}) = {tex(v)}" for i, v in sorted(inits.items())]
    res.interpretation(r",\quad ".join(shown), ", ".join(parts))
    order = shifts[-1] - shifts[0]

    closed = {}

    def solution():
        try:
            sol = sp.rsolve(eq, u(n), {u(i): v for i, v in inits.items()} or None)
        except (ValueError, NotImplementedError, TypeError):
            sol = None
        if sol is None:
            return note(T("Pas de forme close trouvée."))
        sol = sp.simplify(sol)
        closed["sol"] = sol
        return item(latex=rf"{f}({var}) = {tex(sol)}", text=f"{f}({var}) = {txt(sol)}")

    general = len(inits) < order
    res.pod(T("Solution générale") if general else T("Solution"), solution, budget=8, primary=True)
    if general:
        return True

    def first_terms():
        start = min(inits) if inits else 0
        sol = closed.get("sol")
        if sol is not None and not (sol.free_symbols - {n}):
            vals = [sp.nsimplify(sp.simplify(sol.subs(n, i))) for i in range(start, start + 10)]
        else:
            top = sp.solve(eq, u(n + shifts[-1]))
            if len(top) != 1:
                return None
            known, vals = dict(inits), []
            for i in range(start, start + 10):
                if i not in known:
                    m0 = i - shifts[-1]
                    need = {m0 + c: None for c in shifts[:-1]}
                    if any(j not in known for j in need):
                        return None
                    v = sp.simplify(top[0].subs({u(n + c): known[m0 + c] for c in shifts[:-1]}).subs(n, m0))
                    if v.is_number and v.is_Integer and abs(v) > 10**60:
                        break
                    known[i] = v
                vals.append(known[i])
        return item(latex=r",\; ".join(tex(v) for v in vals) + r",\; \ldots",
                    text=", ".join(txt(v) for v in vals) + ", …")

    res.pod(T("Premiers termes"), first_terms, budget=6)
    return True


# ================================================================== shared helpers for commands

LEAD = r"(?:the\s+|la\s+|le\s+|les\s+|l['’]\s*)?"


def _lead_cmd(q, pattern):
    return _cmd(q, LEAD + "(?:" + pattern + ")")


def _decimal(v):
    """(exact?, string) for a value shown as a decimal: 2.5 stays 2.5, 14/3 becomes ≈ 4.666666667."""
    v = sp.nsimplify(v, rational=True) if getattr(v, "is_Float", False) else v
    if v.is_Rational:
        q = v.q
        while q % 2 == 0:
            q //= 2
        while q % 5 == 0:
            q //= 5
        if q == 1 and len(str(v.p)) < 16:
            text = f"{sp.Float(v, 20):.15f}".rstrip("0").rstrip(".")
            return True, text
    return False, f"{float(v):.10g}"


def _named(label, value, approx_=True, decimal=False):
    """An item « label = value (≈ decimal) », the label set as text in the LaTeX."""
    if decimal and getattr(value, "is_number", False):
        exact, shown = _decimal(value)
        sign = ("=", "=") if exact else (r"\approx", "≈")
        return item(latex=rf"\text{{{label}}} {sign[0]} {shown}", text=f"{label} {sign[1]} {shown}")
    latex, text = rf"\text{{{label}}} = {tex(value)}", f"{label} = {txt(value)}"
    if approx_ and getattr(value, "is_number", False) and value.is_finite and not is_simple_number(value):
        a = approx(value, 10)
        latex += r" \approx " + tex(a)
        text += f" ≈ {txt(a)}"
    return item(latex=latex, text=text)


# ================================================================== vectors

def _vector(text):
    """(1, 2, 3) or [1, 2, 3] -> column Matrix; None when the text is not one bracketed tuple."""
    t = text.strip()
    if len(t) < 5 or t[0] + t[-1] not in ("()", "[]"):
        return None
    depth = 0
    for c in t[1:-1]:
        depth += c in "(["
        depth -= c in ")]"
        if depth < 0:
            return None
    parts = split_top(t[1:-1], (",", ";"))
    if len(parts) < 2:
        return None
    comps = [parse_math(p) for p in parts]
    if any(not isinstance(c, sp.Expr) for c in comps):
        return None
    return sp.Matrix(comps)


def _two_vectors(text):
    for seps in ((" and ", " et ", " & "), (",", ";")):
        parts = split_top(text, seps)
        if len(parts) == 2:
            u, v = _vector(parts[0]), _vector(parts[1])
            if u is not None and v is not None:
                return u, v
    return None


def _vtex(u):
    return r"\left(" + ", ".join(tex(c) for c in u) + r"\right)"


def _vtxt(u):
    return "(" + ", ".join(txt(c) for c in u) + ")"


def _infix_vectors(q):
    """(1,2,3) · (4,5,6) -> ("dot", u, v); × or ∧ or ^ or x -> "cross"."""
    t = q.strip()
    if not t or t[0] not in "([":
        return None
    depth = 0
    for k, c in enumerate(t):
        depth += c in "(["
        depth -= c in ")]"
        if depth == 0:
            break
    m = re.match(r"^\s*(·|•|\.|dot|×|∧|\^|x|cross)\s*(.+)$", t[k + 1:], re.I)
    if not m:
        return None
    u, v = _vector(t[:k + 1]), _vector(m.group(2))
    if u is None or v is None:
        return None
    return ("dot" if m.group(1).lower() in ("·", "•", ".", "dot") else "cross"), u, v


def _angle_item(u, v):
    nu, nv = sp.sqrt(u.dot(u)), sp.sqrt(v.dot(v))
    if nu == 0 or nv == 0:
        return None
    theta = sp.simplify(sp.acos(sp.simplify(u.dot(v) / (nu * nv))))
    deg = sp.N(theta * 180 / sp.pi, 8)
    latex = rf"\theta = {tex(theta)}"
    if not is_simple_number(theta):
        latex += rf" \approx {tex(sp.N(theta, 8))}"
    return item(latex=latex + rf" \;\text{{rad}} \approx {tex(deg)}^\circ", text=f"θ = {txt(theta)} rad ≈ {deg}°")


def _cross(u, v):
    if u.shape[0] == 2:
        u, v = u.col_join(sp.Matrix([0])), v.col_join(sp.Matrix([0]))
    if u.shape[0] != 3 or v.shape[0] != 3:
        raise ParseError(T("Le produit vectoriel demande deux vecteurs de dimension 3."))
    return u, v, u.cross(v)


def handle_vectors(q, res):
    infix = _infix_vectors(q)
    if infix:
        kind, u, v = infix
    else:
        kind = None
        for key, pat in (("dot", r"dot\s+product|scalar\s+product|inner\s+product|produit\s+scalaire"),
                         ("cross", r"cross\s+product|vector\s+product|produit\s+vectoriel"),
                         ("angle", r"angle")):
            m = _lead_cmd(q, pat)
            if m:
                rest = re.sub(r"^(?:between|entre)\s+", "", m.group(1), flags=re.I)
                pair = _two_vectors(rest)
                if pair:
                    kind, (u, v) = key, pair
                    break
        if kind is None:
            for key, pat in (("unit", r"unit\s+vector|vecteur\s+unitaire|normali[sz]e[rz]?"),
                             ("norm", r"norm|magnitude|length|norme|longueur")):
                m = _lead_cmd(q, pat)
                if m and _vector(m.group(1)) is not None:
                    u = _vector(m.group(1))
                    _norm_pods(u, res, primary=key)
                    return True
            return False
    if u.shape != v.shape:
        raise ParseError(T("Les deux vecteurs doivent avoir la même dimension."))
    if kind == "dot":
        res.interpretation(rf"{_vtex(u)} \cdot {_vtex(v)}", f"{_vtxt(u)} · {_vtxt(v)}")
        res.add(T("Résultat"), item(sp.simplify(u.dot(v))), primary=True)
        res.pod(T("Angle entre les vecteurs"), lambda: _angle_item(u, v))
    elif kind == "cross":
        u3, v3, w = _cross(u, v)
        res.interpretation(rf"{_vtex(u3)} \times {_vtex(v3)}", f"{_vtxt(u3)} × {_vtxt(v3)}")
        res.add(T("Résultat"), item(latex=_vtex(w), text=_vtxt(w)), primary=True)
        res.pod(T("Norme"), lambda: eq_item(r"\left\| u \times v \right\|", sp.sqrt(w.dot(w)), label="‖u × v‖"))
    else:
        res.interpretation(rf"\angle\left({_vtex(u)}, {_vtex(v)}\right)", f"angle({_vtxt(u)}, {_vtxt(v)})")
        res.pod(T("Angle entre les vecteurs"), lambda: _angle_item(u, v), primary=True)
    return True


def _norm_pods(u, res, primary):
    n = sp.sqrt(sp.simplify(u.dot(u)))
    res.interpretation(_vtex(u), _vtxt(u))
    res.add(T("Norme"), eq_item(r"\left\| v \right\|", n, label="‖v‖"), primary=(primary == "norm"))

    def unit():
        if n == 0:
            return None
        w = (u / n).applyfunc(sp.simplify)
        return item(latex=rf"\frac{{v}}{{\left\| v \right\|}} = {_vtex(w)}", text=_vtxt(w))

    res.pod(T("Vecteur unitaire"), unit, primary=(primary == "unit"))


# ================================================================== statistics

_STATS = {
    "mean": r"mean|average|moyenne(?:\s+arithm[eé]tique)?",
    "median": r"median|m[eé]diane",
    "variance": r"variance",
    "std": r"standard\s+deviation|std(?:\s*dev)?|[eé]cart[- ]type",
    "mode": r"mode",
    "summary": r"statisti(?:cs|ques)(?:\s+descriptives)?|stats|r[eé]sum[eé]\s+statistique|summary(?:\s+statistics)?|"
               r"descriptive\s+statistics",
}


def _number_list(text):
    t = text.strip()
    if len(t) > 1 and t[0] + t[-1] in ("{}", "[]", "()"):
        t = t[1:-1]
    parts = split_top(t, (",", ";"))
    if len(parts) < 2:
        return None
    vals = [parse_math(p) for p in parts]
    if all(getattr(v, "is_number", False) and v.is_real for v in vals):
        return vals
    return None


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


def handle_statistics(q, res):
    for key, pat in _STATS.items():
        m = _lead_cmd(q, pat)
        if not m:
            continue
        nums = _number_list(m.group(1))
        if nums is None:
            return False
        st_ = _stats(nums)
        res.interpretation(r",\; ".join(tex(v) for v in nums), m.group(1))
        primary = {
            "mean": lambda: [_stat(st_, "mean", T("moyenne"))],
            "median": lambda: [_stat(st_, "median", T("médiane"))],
            "variance": lambda: [_stat(st_, "var_p", T("variance"))]
            + ([_stat(st_, "var_s", T("variance (échantillon)"))] if "var_s" in st_ else []),
            "std": lambda: [_stat(st_, "std_p", T("écart type"))]
            + ([_stat(st_, "std_s", T("écart type (échantillon)"))] if "var_s" in st_ else []),
            "mode": lambda: [item(latex=_mode_values(st_)[0], text=_mode_values(st_)[1])]
            if "mode" in st_ else note(T("Aucune valeur n'est plus fréquente que les autres.")),
        }.get(key)
        if primary:
            res.add(T("Résultat"), primary(), primary=True)
        res.add(T("Statistiques"), _stats_items(st_), primary=primary is None)
        return True
    return False


# ================================================================== probability distributions

_DIST_ALIASES = {
    "binomial": ("b", "bin", "binom", "binomial", "binomiale", "loi binomiale", "binomial distribution"),
    "normal": ("n", "normal", "normale", "gauss", "gaussienne", "gaussian", "loi normale", "normal distribution"),
    "poisson": ("poisson", "pois", "loi de poisson", "poisson distribution"),
    "exponential": ("exp", "expo", "exponential", "exponentielle", "loi exponentielle", "exponential distribution"),
    "uniform": ("u", "unif", "uniform", "uniforme", "loi uniforme", "uniform distribution"),
    "geometric": ("g", "geom", "geometric", "géométrique", "geometrique", "loi géométrique", "loi geometrique",
                  "geometric distribution"),
}
_DIST_ARITY = {"binomial": 2, "normal": 2, "poisson": 1, "exponential": 1, "uniform": 2, "geometric": 1}
_DIST_WORDS = "|".join(sorted({re.escape(a) for v in _DIST_ALIASES.values() for a in v}, key=len, reverse=True))
_NUM = r"-?\d+(?:[.,]\d+)?(?:/\d+)?"


def _dist_kind(name):
    name = name.lower().strip()
    for kind, names in _DIST_ALIASES.items():
        if name in names:
            return kind
    return None


def _exact(text):
    v = parse_math(text.replace(",", ".") if re.fullmatch(r"-?\d+,\d+", text.strip()) else text)
    return sp.nsimplify(v) if v.is_Float else v


def _dist_params(kind, text):
    """Parameters from "(10, 0.5)", "n = 10, p = 0.5", "de paramètres 10 et 0.5", "mean 100 sd 15"…"""
    named = {}
    for key, val in re.findall(r"(n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|[eé]cart[- ]type|"
                               r"esp[eé]rance)\s*(?:=|:)?\s*(" + _NUM + ")", text, re.I):
        key = {"μ": "mu", "mean": "mu", "moyenne": "mu", "espérance": "mu", "esperance": "mu", "σ": "sigma",
               "sd": "sigma", "std": "sigma", "λ": "lambda"}.get(key.lower(), key.lower())
        if key.startswith(("écart", "ecart")):
            key = "sigma"
        named[key] = _exact(val)
    order = {"binomial": ["n", "p"], "normal": ["mu", "sigma"], "poisson": ["lambda"], "exponential": ["lambda"],
             "uniform": ["a", "b"], "geometric": ["p"]}[kind]
    if all(k in named for k in order):
        return [named[k] for k in order]
    inner = re.search(r"\(([^()]*)\)", text)
    raw = split_top(inner.group(1), (",", ";")) if inner else re.findall(_NUM, text)
    if len(raw) == _DIST_ARITY[kind]:
        return [_exact(r) for r in raw]
    if kind == "normal" and not raw:
        return [S.Zero, S.One]          # « loi normale » alone: the standard normal distribution
    raise ParseError(T("Précisez les paramètres de la loi, par ex. « X ~ B(10, 0.5) »."))


def _make_dist(kind, params, name):
    import sympy.stats as ss
    if not all(getattr(v, "is_number", False) and v.is_real for v in params):
        raise ParseError(T("Paramètres invalides pour cette loi."))
    if kind == "binomial":
        n, p = params
        if not (n.is_Integer and n > 0 and 0 <= p <= 1):
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Binomial(name, n, p), rf"\mathcal{{B}}\left({tex(n)},\, {tex(p)}\right)", f"B({n}, {p})"
    if kind == "normal":
        mu, sigma = params
        if not sigma > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return (ss.Normal(name, mu, sigma), rf"\mathcal{{N}}\left(\mu = {tex(mu)},\; \sigma = {tex(sigma)}\right)",
                f"N(μ = {mu}, σ = {sigma})")
    if kind == "poisson":
        (lam,) = params
        if not lam > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Poisson(name, lam), rf"\mathcal{{P}}\left({tex(lam)}\right)", f"Poisson({lam})"
    if kind == "exponential":
        (lam,) = params
        if not lam > 0:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Exponential(name, lam), rf"\mathcal{{E}}\left({tex(lam)}\right)", f"Exp({lam})"
    if kind == "uniform":
        a, b = params
        if not a < b:
            raise ParseError(T("Paramètres invalides pour cette loi."))
        return ss.Uniform(name, a, b), rf"\mathcal{{U}}\left(\left[{tex(a)},\, {tex(b)}\right]\right)", f"U([{a}, {b}])"
    (p,) = params
    if not 0 < p <= 1:
        raise ParseError(T("Paramètres invalides pour cette loi."))
    return ss.Geometric(name, p), rf"\mathcal{{G}}\left({tex(p)}\right)", f"G({p})"


def _event(text, X, name):
    """'X <= 3', '2 < X < 5', 'X = 3' -> SymPy condition on the random variable X."""
    t = text.replace("≤", "<=").replace("≥", ">=").replace("==", "=")
    sym = Symbol(name)
    m = re.fullmatch(r"\s*(.+?)\s*(<=|<)\s*" + name + r"\s*(<=|<)\s*(.+?)\s*", t)
    if m:
        lo, hi = (_exact(m.group(k)) for k in (1, 4))
        cond = sp.And(sp.Le(lo, sym) if m.group(2) == "<=" else sp.Lt(lo, sym),
                      sp.Le(sym, hi) if m.group(3) == "<=" else sp.Lt(sym, hi))
        ops = {"<=": r"\leq", "<": "<"}
        shown_lo, shown_hi = (tex(parse_math(m.group(k))) for k in (1, 4))
        return cond.xreplace({sym: X}), f"{shown_lo} {ops[m.group(2)]} {name} {ops[m.group(3)]} {shown_hi}"
    else:
        rel = split_relation(t)
        if not rel:
            raise ParseError(T("Événement non compris : « %(e)s ».", e=text))
        cond = make_relation(parse_math(rel[0], local={name: sym}), rel[1], parse_math(rel[2], local={name: sym}))
    if cond.free_symbols != {sym}:
        raise ParseError(T("Événement non compris : « %(e)s ».", e=text))
    shown = tex(cond)
    cond = cond.xreplace({f: sp.nsimplify(f, rational=True) for f in cond.atoms(sp.Float)})
    return cond.xreplace({sym: X}), shown


def handle_probability(q, res):
    """X ~ B(10, 0.5), P(X = 3) · P(X < 1.96) pour X ~ N(0, 1) · loi de Poisson de paramètre 3, P(X >= 2)…"""
    m = re.search(r"\b([A-Z])\s*(?:~|∼|suit(?:\s+une)?(?:\s+la)?(?:\s+loi)?|follows(?:\s+a)?)\s*(" + _DIST_WORDS
                  + r")\s*(\([^()]*\))", q, re.I)
    if m:
        name, kind, ptext, rest = m.group(1), _dist_kind(m.group(2)), m.group(3), q[:m.start()] + q[m.end():]
    else:
        m = re.search(r"(?:^|\s)(" + _DIST_WORDS + r")(?=\s|\(|$)((?:\s*(?:\([^()]*\)|de\s+param[eè]tres?|with|"
                      r"avec|parameters?|et|and|,|(?:n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|"
                      r"[eé]cart[- ]type|esp[eé]rance)\s*(?:=|:)?\s*" + _NUM + r"|" + _NUM + r"))*)", q, re.I)
        if not m or len(m.group(1)) < 3 or not (re.search(r"\b(?:loi|distribution)\b", q, re.I)
                                                 or re.search(r"(?<![A-Za-z])P\s*\(\s*[A-Z]\b", q)):
            return False
        name, kind, ptext, rest = "X", _dist_kind(m.group(1)), m.group(2), q[:m.start()] + q[m.end():]
    if kind is None:
        return False
    X, dist_tex, dist_txt = _make_dist(kind, _dist_params(kind, ptext), name)
    ev = re.search(r"P\s*\(([^()]*)\)", rest)
    event = _event(ev.group(1), X, name) if ev else None
    shown = rf"{name} \sim {dist_tex}"
    if event:
        shown += rf",\quad P\left({event[1]}\right)"
    res.interpretation(shown, f"{name} ~ {dist_txt}" + (f", P({ev.group(1).strip()})" if ev else ""))
    import sympy.stats as ss
    if event:
        def prob():
            v = sp.simplify(ss.P(event[0]))
            if v.has(sp.erfc):
                v = sp.simplify(v.rewrite(sp.erf))
            return eq_item(rf"P\left({event[1]}\right)", v, label=f"P({ev.group(1).strip()})")
        res.pod(T("Probabilité"), prob, budget=8, primary=True)
    res.pod(T("Espérance et variance"), lambda: [
        eq_item(Symbol(rf"E({name})"), sp.simplify(ss.E(X))),
        eq_item(Symbol(rf"V({name})"), sp.simplify(ss.variance(X))),
        eq_item(rf"\sigma({name})", sp.simplify(ss.std(X)), label=f"σ({name})")], budget=6, primary=not event)
    res.pod(T("Loi de probabilité"), lambda: _dist_plot(kind, X, name), budget=6)
    return True


def _dist_plot(kind, X, name):
    import sympy.stats as ss
    if kind in ("binomial", "poisson", "geometric"):
        mean, sd = float(ss.E(X)), float(sp.sqrt(ss.variance(X)))
        lo = 0 if kind != "geometric" else 1
        hi = int(X.pspace.distribution.n) if kind == "binomial" else int(mean + 4 * sd + 3)
        lo = max(lo, int(mean - 4 * sd) - 1) if kind != "geometric" else lo
        hi = min(hi, lo + 80)
        ks = list(range(lo, hi + 1))
        pmf = ss.density(X)
        ys = [float(pmf(k)) for k in ks]
        label = rf"P({name} = k)"
        return {"type": "points", "stems": True, "xlabel": "k", "xrange": [lo - 0.5, hi + 0.5], "aria": label,
                "x": ks, "series": [{"label": label, "y": ys}], "yrange": [0, max(ys) * 1.1 or 1]}
    t = Symbol("x")
    pdf = ss.density(X)(t)
    if kind == "normal":
        mu, sd = float(ss.E(X)), float(ss.std(X))
        xr = (mu - 4 * sd, mu + 4 * sd)
    elif kind == "exponential":
        xr = (0.0, 5 * float(ss.E(X)))
    else:
        a, b = (float(v) for v in X.pspace.distribution.args)
        xr = (a - 0.25 * (b - a), b + 0.25 * (b - a))
    return plotting.line_plot(t, [(rf"f_{{{name}}}(x)", pdf)], xrange=xr)


# ================================================================== counting

def handle_counting(q, res):
    pats = [
        (r"^(\d+)\s+choose\s+(\d+)$", "C", (1, 2)),
        (r"^(\d+)\s+parmi\s+(?:les\s+)?(\d+)$", "C", (2, 1)),
        (LEAD + r"(?:nombre\s+de\s+|number\s+of\s+)?(?:combinaisons?|combinations?)\s+(?:de\s+|of\s+)?(\d+)\s+"
         r"(?:parmi|among|from|of|out\s+of)\s+(\d+)(?:\s+\w+)?$", "C", (2, 1)),
        (LEAD + r"(?:nombre\s+d['’]\s*|number\s+of\s+)?(?:arrangements?|permutations?)\s+(?:de\s+|of\s+)?(\d+)\s+"
         r"(?:parmi|among|from|of|out\s+of)\s+(\d+)(?:\s+\w+)?$", "A", (2, 1)),
        (LEAD + r"(?:nombre\s+de\s+|number\s+of\s+)?permutations?\s+(?:de\s+|of\s+)?(\d+)"
         r"(?:\s+(?:[eé]l[eé]ments|objets|objects|elements|items|personnes|people))?$", "P", (1,)),
    ]
    for pat, kind, idx in pats:
        m = re.match(pat, q, re.I)
        if not m:
            continue
        nums = [int(m.group(i)) for i in idx]
        if max(nums) > 10**5:
            raise ParseError(T("Nombre trop grand."))
        if kind == "P":
            (n,) = nums
            res.interpretation(rf"{n}!", f"{n}!")
            res.add(T("Résultat"), item(sp.factorial(n)), primary=True)
            return True
        n, k = nums
        if k > n:
            value = S.Zero
        elif kind == "C":
            value = sp.binomial(n, k)
        else:
            value = sp.factorial(n) / sp.factorial(n - k)
        if kind == "C":
            res.interpretation(rf"\binom{{{n}}}{{{k}}}", f"C({n}, {k})")
            formula = rf"\binom{{{n}}}{{{k}}} = \frac{{{n}!}}{{{k}!\,{n - k}!}}" if k <= n else None
        else:
            res.interpretation(rf"A_{{{n}}}^{{{k}}}", f"A({n}, {k})")
            formula = rf"A_{{{n}}}^{{{k}}} = \frac{{{n}!}}{{{n - k}!}}" if k <= n else None
        res.add(T("Résultat"), item(value), primary=True)
        if formula:
            res.add(T("Formule"), item(latex=formula + f" = {tex(value)}", text=txt(value)))
        return True
    m = re.match(LEAD + r"(?:nombre\s+d['’]\s*|number\s+of\s+)?(?:anagrammes?|anagrams?)\s+(?:de\s+|du\s+mot\s+|of\s+)?"
                 r"[«\"“]?\s*([^\s«»\"“”]+)\s*[»\"”]?$", q, re.I)
    if m:
        word = m.group(1).lower()
        counts = {}
        for c in word:
            counts[c] = counts.get(c, 0) + 1
        value = sp.factorial(len(word))
        for c in counts.values():
            value /= sp.factorial(c)
        res.interpretation(r"\text{" + word + "}", word)
        res.add(T("Résultat"), item(value), primary=True)
        den = r"\,".join(f"{c}!" for c in counts.values() if c > 1)
        res.add(T("Formule"), item(latex=rf"\frac{{{len(word)}!}}{{{den or '1'}}} = {tex(value)}", text=txt(value)))
        return True
    return False


# ================================================================== integral transforms

_TRANSFORM_CMDS = [
    ("ilaplace", r"transform[eé]e\s+de\s+laplace\s+inverse|transform[eé]e\s+inverse\s+de\s+laplace|"
                 r"inverse\s+laplace(?:\s+transform)?|laplace\s+inverse"),
    ("laplace", r"transform[eé]e\s+de\s+laplace|laplace\s+transform|laplace"),
    ("ifourier", r"transform[eé]e\s+de\s+fourier\s+inverse|transform[eé]e\s+inverse\s+de\s+fourier|"
                 r"inverse\s+fourier(?:\s+transform)?|fourier\s+inverse"),
    ("fourier", r"transform[eé]e\s+de\s+fourier|fourier\s+transform|fourier"),
]


def handle_integral_transforms(q, res):
    for kind, pat in _TRANSFORM_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        text = m.group(1)
        f = parse_math(text)
        shown = tex(parse_display(text))
        names = {s.name for s in f.free_symbols}
        if kind == "laplace":
            t = Symbol("t") if "t" in names else pick_var(f)
            s = Symbol("s") if "s" not in names else Symbol("p")
            res.interpretation(rf"\mathcal{{L}}\left\{{{shown}\right\}}({tex(s)})", f"laplace({text})")

            def compute(f=f, t=t, s=s, shown=shown):
                out = sp.laplace_transform(f, t, s)
                if not isinstance(out, tuple) or out[0].has(sp.LaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                F, a = out[0], out[1]
                if F.has(sp.LaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                out = [item(latex=rf"\mathcal{{L}}\left\{{{shown}\right\}}({tex(s)}) = {tex(sp.simplify(F))}",
                            text=txt(sp.simplify(F)))]
                if a.is_finite:
                    out.append(item(latex=rf"\operatorname{{Re}}({tex(s)}) > {tex(a)}",
                                    text=f"Re({s}) > {a}", caption=T("Domaine de convergence")))
                return out
        elif kind == "ilaplace":
            s = Symbol("s") if "s" in names else pick_var(f)
            t = Symbol("t")
            res.interpretation(rf"\mathcal{{L}}^{{-1}}\left\{{{shown}\right\}}({tex(t)})", f"ilaplace({text})")

            def compute(f=f, s=s, t=t, shown=shown):
                g = sp.inverse_laplace_transform(f, s, t)
                if g.has(sp.InverseLaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                g = sp.simplify(g.subs(sp.Heaviside(t), 1))
                return item(latex=rf"\mathcal{{L}}^{{-1}}\left\{{{shown}\right\}}({tex(t)}) = {tex(g)}",
                            text=txt(g), caption=T("pour t > 0"))
        else:
            fwd = kind == "fourier"
            x = pick_var(f, ("x", "t", "k", "w")) if fwd else pick_var(f, ("k", "w", "x", "t"))
            out_var = Symbol("k" if fwd else "x") if (("k" if fwd else "x") not in names) else Symbol("w")
            op = r"\mathcal{F}" if fwd else r"\mathcal{F}^{-1}"
            res.interpretation(rf"{op}\left\{{{shown}\right\}}({tex(out_var)})", f"{kind}({text})")

            def compute(f=f, x=x, k=out_var, shown=shown, fwd=fwd, op=op):
                F = _fourier(f, x, Symbol(k.name, real=True), fwd)
                if F is None:
                    return note(T("Pas de forme close trouvée."))
                return item(latex=rf"{op}\left\{{{shown}\right\}}({tex(k)}) = {tex(F)}", text=txt(F),
                            caption=T("convention : F(k) = ∫ f(x) e^(−2iπkx) dx") if fwd
                            else T("convention : f(x) = ∫ F(k) e^(2iπkx) dk"))
        res.pod(T("Résultat"), compute, budget=12, primary=True)
        return True
    return False


def _fourier(f, x, k, forward=True):
    """SymPy's Fourier transform silently assumes k > 0 for some inputs (1/(1+x²) gives π e^(−2πk)):
    the transform is computed for k > 0 and, from f(−x), for k < 0, then put back together."""
    tr = sp.fourier_transform if forward else sp.inverse_fourier_transform
    kp = Symbol(k.name, positive=True)
    Fp, Fn = tr(f, x, kp), tr(f.subs(x, -x), x, kp)
    if any(F.has(sp.FourierTransform, sp.InverseFourierTransform) for F in (Fp, Fn)):
        return None
    pos, neg = sp.simplify(Fp.subs(kp, k)), sp.simplify(Fn.subs(kp, -k))
    if sp.simplify(pos - neg) == 0:
        return pos
    if sp.simplify(Fp - Fn) == 0:
        return sp.simplify(Fp.subs(kp, sp.Abs(k)))
    return sp.Piecewise((pos, k > 0), (neg, True))


# ================================================================== studying a function

_AT = r"(?:en|at|au\s+point(?:\s+d['’]abscisse)?|where|pour|when|quand)"


def _function_text(text):
    """Strip « la courbe », « y = », « f(x) = » before a function."""
    text = re.sub(r"^(?:(?:à|a|to|de|of|du|for)\s+)?(?:la\s+courbe\s+(?:de\s+)?|the\s+curve\s+|the\s+graph\s+of\s+|"
                  r"la\s+fonction\s+|the\s+function\s+|f\s*:\s*x\s*(?:↦|->|→)\s*)?", "", text.strip(), flags=re.I)
    return re.sub(r"^(?:y|[fgh]\s*\(\s*[a-z]\s*\))\s*=\s*", "", text).strip()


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


def _set_text(s):
    if s in _SET_NAMES:
        return _SET_NAMES[s][1]
    if isinstance(s, sp.Complement):
        return f"{_set_text(s.args[0])} ∖ {_set_text(s.args[1])}"
    if isinstance(s, sp.Union):
        return " ∪ ".join(_set_text(a) for a in s.args)
    if isinstance(s, sp.Interval):
        lo = "-∞" if s.start == -oo else txt(s.start)
        hi = "∞" if s.end == oo else txt(s.end)
        return ("(" if s.left_open else "[") + f"{lo}, {hi}" + (")" if s.right_open else "]")
    if isinstance(s, sp.FiniteSet):
        return "{" + ", ".join(txt(a) for a in s.args) + "}"
    return txt(s)


def _set_items(s, x):
    out = [item(latex=rf"{tex(x)} \in {tex(s)}", text=f"{x} ∈ {_set_text(s)}")]
    if isinstance(s, (sp.Interval, sp.Union)) and s != S.Reals:
        try:
            out.append(_interval_relational(s, x))
        except Exception:
            pass
    return out


def _tangent_pods(text, var_name, at_text, res):
    f = parse_math(text)
    x = Symbol(var_name) if var_name else pick_var(f)
    a = parse_math(at_text)
    if not (getattr(a, "is_number", False) and a.is_real):
        raise ParseError(T("Le point doit être un nombre réel."))
    fa, d = sp.simplify(f.subs(x, a)), sp.simplify(sp.diff(f, x).subs(x, a))
    res.interpretation(rf"\text{{{T('tangente')}}}\; y = {tex(parse_display(text))}\;\; ({tex(x)} = {tex(a)})",
                       f"{T('tangente')} : y = {text}, {x} = {a}")
    if not (fa.is_finite and d.is_finite) or fa.has(sp.zoo, sp.nan) or d.has(sp.zoo, sp.nan):
        res.add(T("Résultat"), note(T("La fonction n'est pas dérivable en ce point.")), primary=True)
        return True
    line = sp.expand(d * (x - a) + fa)
    res.add(T("Résultat"), item(latex=rf"y = {tex(line)}", text=f"y = {txt(line)}"), primary=True)
    res.add(T("Pente"), eq_item(rf"f'({tex(a)})", d, label=f"f'({txt(a)})"))
    lo, hi = float(a) - 3, float(a) + 3
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(text)), f), (rf"\text{{{T('tangente')}}}", line)],
                                                   xrange=(lo, hi), points=[(float(a), float(fa), "")]), budget=4)
    return True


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
    if m:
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
    res.add(T("Résultat"), item(latex=rf"{tex(a)} = \left({tex(b)}\right)\left({tex(qt)}\right)"
                                      + ("" if r == 0 else (" - " + tex(-r) if r.could_extract_minus_sign()
                                                            else " + " + tex(r))),
                                text=f"{txt(a)} = ({txt(b)})*({txt(qt)})" + ("" if r == 0 else f" + {txt(r)}")),
            primary=True)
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
    res.add(T("Forme canonique"), item(latex=lead_tex + sq_tex + tail_tex, text=lead_txt + sq_txt + tail_txt),
            primary=True)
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

    def compute():
        sols = [sp.simplify(s.subs(y, x)) for s in sp.solve(sp.Eq(f, y), x)]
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


# ================================================================== parametric and polar curves

_COMPLEX_FORMS = (r"(?:forme|form)\s+(?:polaire|polar|exponentielle|exponential|trigonom[eé]trique|trigonometric|"
                  r"alg[eé]brique|algebraic|cart[eé]sienne|cartesian|rectangular)|"
                  r"(?:polar|exponential|trigonometric|algebraic|cartesian|rectangular)\s+form|"
                  r"module\s+et\s+argument|modulus\s+and\s+argument|argument|modulus")


def handle_complex_forms(q, res):
    m = _lead_cmd(q, _COMPLEX_FORMS)
    if not m:
        return False
    z = parse_math(m.group(1))
    if not getattr(z, "is_number", False):
        raise ParseError(T("Un nombre complexe est attendu, par ex. « forme polaire de 1 + i »."))
    res.interpretation(tex(parse_display(m.group(1))), m.group(1))
    _complex_pods(z, res)
    return True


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


# ================================================================== more about numbers

def _set_interpretation(res, latex, text):
    for pod in res.pods:
        if pod["title"] == T("Interprétation"):
            pod["items"] = [item(latex=latex, text=text)]


def handle_number_extras(q, res):
    """Primes in a range, n-th roots in words, percentages."""
    m = re.match(LEAD + r"(?:liste\s+des\s+|list\s+of\s+(?:the\s+)?|all\s+(?:the\s+)?)?"
                 r"(?:nombres\s+premiers|prime\s+numbers|primes)\s+(?:(?:between|entre|from|de)\s+(\S+)\s+"
                 r"(?:and|et|to|à|a)\s+(\S+)|(less\s+than|below|under|<|up\s+to|<=|inf[eé]rieurs?\s+"
                 r"(?:ou\s+[eé]gaux\s+)?[aà]|jusqu['’]\s*[aà])\s*(\S+))$", q, re.I)
    if m:
        if m.group(1):
            lo, hi = parse_math(m.group(1)), parse_math(m.group(2))
        else:
            lo, hi = S(2), parse_math(m.group(4))
            if re.match(r"less|below|under|<$", m.group(3), re.I):
                hi -= 1
        if not (lo.is_Integer and hi.is_Integer) or hi - lo > 10**7:
            raise ParseError(T("Un nombre entier est attendu."))
        primes = list(sp.primerange(max(lo, 2), hi + 1))
        res.interpretation(rf"\{{ p \in \mathbb{{P}} : {tex(lo)} \leq p \leq {tex(hi)} \}}", f"ℙ ∩ [{lo}, {hi}]")
        shown = primes[:300]
        out = [item(latex=", ".join(map(str, shown)) + (r", \ldots" if len(primes) > 300 else ""),
                    text=", ".join(map(str, shown)) + (", …" if len(primes) > 300 else ""))] if primes else []
        out.append(note(T("Aucun nombre premier dans cet intervalle.") if not primes else T("Un seul nombre premier.")
                        if len(primes) == 1 else T("%(n)s nombres premiers.", n=len(primes))))
        res.add(T("Résultat"), out, primary=True)
        return True
    root = None
    m = re.match(LEAD + r"(?:racine\s+cubique|cube\s+root|cubic\s+root)\s+(?:de\s+|du\s+|of\s+|d['’]\s*)?(.+)$", q, re.I)
    if m:
        root, body = 3, m.group(1)
    m = m or re.match(LEAD + r"(?:racine\s+carr[eé]e|square\s+root)\s+(?:de\s+|du\s+|of\s+|d['’]\s*)(.+)$", q, re.I)
    if m and root is None:
        root, body = 2, m.group(1)
    m = m or re.match(LEAD + r"(?:racine\s+(\d+)\s*(?:-?i[eè]me|e|ème)|(\d+)(?:st|nd|rd|th)\s+root)\s+"
                             r"(?:de\s+|du\s+|of\s+|d['’]\s*)?(.+)$", q, re.I)
    if m and root is None:
        root, body = int(m.group(1) or m.group(2)), m.group(3)
    if root:
        if root < 2:
            raise ParseError(T("Un nombre entier est attendu."))
        text = f"sqrt({body})" if root == 2 else f"real_root({body}, {root})" if root % 2 else f"root({body}, {root})"
        v = parse_math(text)
        if v.free_symbols:
            expression_pods(v, text, res)
        else:
            number_pods(v, text, res)
        index = "" if root == 2 else f"[{root}]"
        _set_interpretation(res, rf"\sqrt{index}{{{tex(parse_display(body))}}}",
                            f"sqrt({body})" if root == 2 else f"({body})^(1/{root})")
        return True
    m = re.match(r"^(-?\d+(?:[.,]\d+)?)\s*%\s*(?:de\s+|du\s+|of\s+|d['’]\s*)(.+)$", q, re.I)
    if m:
        p, base = _exact(m.group(1)), parse_math(m.group(2))
        value = sp.nsimplify(p * base / 100) if base.is_number else p * base / 100
        shown = m.group(1).replace(",", ".")
        res.interpretation(rf"{shown}\,\% \times {tex(parse_display(m.group(2)))}", f"{shown} % × {m.group(2)}")
        it = item(value)
        if getattr(value, "is_number", False) and not is_simple_number(value) and not value.is_Integer:
            it = item(latex=tex(value) + r" \approx " + tex(sp.N(value, 10)), text=f"{txt(value)} ≈ {sp.N(value, 10)}")
        res.add(T("Résultat"), it, primary=True)
        return True
    return False


# ================================================================== several variables

_VAR_ORDER = ["x", "y", "z", "r", "rho", "theta", "t", "phi", "u", "v", "w", "s"]


def _variables(*exprs):
    free = set()
    for e in exprs:
        free |= getattr(e, "free_symbols", set())
    return sorted(free, key=lambda s: (_VAR_ORDER.index(s.name) if s.name in _VAR_ORDER else 99, s.name))


def _tuple_tex(values):
    return r"\left(" + ",\\, ".join(tex(v) for v in values) + r"\right)"


def _tuple_txt(values):
    return "(" + ", ".join(txt(v) for v in values) + ")"


def _point(text, n):
    """'(1, 2)' -> [1, 2] (n coordinates)."""
    t = text.strip()
    if t[:1] + t[-1:] not in ("()", "[]"):
        return None
    parts = split_top(t[1:-1], (",", ";"))
    if len(parts) != n:
        return None
    return [parse_math(p) for p in parts]


def _field(text):
    """'(x y, -x, z^2)' -> list of expressions (a vector field)."""
    t = text.strip()
    if t[:1] + t[-1:] not in ("()", "[]") or len(split_top(t[1:-1], (",", ";"))) < 2:
        return None
    return [parse_math(p) for p in split_top(t[1:-1], (",", ";"))]


_AT_POINT = r"\s+(?:at|en|au\s+point)\s+(\([^()]*\))\s*$"

_MULTI_CMDS = [
    ("gradient", r"gradient|grad|∇"),
    ("hessian", r"(?:matrice\s+)?hessienne|hessian(?:\s+matrix)?"),
    ("jacobian", r"(?:matrice\s+)?jacobienne|jacobian(?:\s+matrix)?"),
    ("divergence", r"divergence|div"),
    ("curl", r"rotationnel|curl|rot"),
    ("laplacian", r"laplacien|laplacian|Δ"),
    ("critical", r"points?\s+critiques?|critical\s+points?|extr[eé]ma|extr[eé]mums?|extremum|local\s+extrema|"
                 r"points?\s+stationnaires?|stationary\s+points?"),
]


def handle_multivariable(q, res):
    for kind, pat in _MULTI_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        rest = m.group(1).strip()
        at = re.search(_AT_POINT, rest, re.I)
        if at:
            rest = rest[:at.start()].strip()
        rest = re.sub(r"^(?:f\s*\([^()]*\)\s*=\s*|f\s*=\s*)", "", rest)
        if kind in ("jacobian", "divergence", "curl"):
            F = _field(rest)
            if F is None:
                raise ParseError(T("Un champ de vecteurs est attendu, par ex. « divergence de (x y, y z, z x) »."))
            return _field_pods(kind, F, rest, at.group(1) if at else None, res)
        f = parse_math(rest)
        if not isinstance(f, sp.Expr):
            raise ParseError(T("Une fonction de plusieurs variables est attendue."))
        V = _variables(f)
        if not V:
            raise ParseError(T("Une fonction de plusieurs variables est attendue."))
        res.interpretation(tex(parse_display(rest)), rest)
        point = _point(at.group(1), len(V)) if at else None
        if at and point is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=len(V)))
        if kind == "gradient":
            g = [sp.simplify(sp.diff(f, v)) for v in V]
            res.add(T("Gradient"), item(latex=rf"\nabla f = {_tuple_tex(g)}", text=f"∇f = {_tuple_txt(g)}"),
                    primary=not point)
            if point:
                gp = [sp.simplify(c.subs(dict(zip(V, point)))) for c in g]
                res.add(T("Au point %(p)s", p=_tuple_txt(point)),
                        [item(latex=rf"\nabla f{_tuple_tex(point)} = {_tuple_tex(gp)}", text=f"∇f = {_tuple_txt(gp)}"),
                         eq_item(r"\left\| \nabla f \right\|", sp.sqrt(sum(c ** 2 for c in gp)), label="‖∇f‖")],
                        primary=True)
        elif kind == "hessian":
            H = sp.hessian(f, V).applyfunc(sp.simplify)
            res.add(T("Matrice hessienne"), item(latex=f"H = {tex(H)}", text=txt(H)), primary=not point)
            res.pod(T("Déterminant"), lambda: item(sp.factor(H.det())))
            if point:
                Hp = H.subs(dict(zip(V, point)))
                res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(latex=f"H = {tex(Hp)}", text=txt(Hp)),
                        primary=True)
        elif kind == "laplacian":
            L = sp.simplify(sum(sp.diff(f, v, 2) for v in V))
            res.add(T("Laplacien"), item(latex=rf"\Delta f = {tex(L)}", text=f"Δf = {txt(L)}"), primary=True)
            if L == 0:
                res.add(T("Propriété"), note(T("f est harmonique.")))
        else:
            res.pod(T("Points critiques"), lambda: _critical_items(f, V), budget=10, primary=True)
            if len(V) == 1:
                res.pod(T("Dérivée"), lambda: item(latex=rf"f'({tex(V[0])}) = {tex(sp.diff(f, V[0]))}",
                                                   text=f"f'({V[0]}) = {txt(sp.diff(f, V[0]))}"))
                res.pod(T("Tracé"), lambda: plotting.line_plot(V[0], [(tex(f), f)]), budget=4)
            else:
                res.pod(T("Gradient"), lambda: item(latex=rf"\nabla f = {_tuple_tex([sp.diff(f, v) for v in V])}",
                                                    text=f"∇f = {_tuple_txt([sp.diff(f, v) for v in V])}"))
        if len(V) == 2:
            res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(V[0], V[1], f, "density", (-4, 4), (-4, 4)),
                    budget=6)
        return True
    m = re.match(r"^(?:" + LEAD + r"(?:d[eé]riv[eé]e|d[eé]rivation)\s+implicite|implicit\s+(?:derivative|differentiation)|"
                 r"d[eé]river\s+implicitement|differentiate\s+implicitly)(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I) or \
        re.match(r"^dy\s*/\s*dx\s+(?:si|pour|for|if|where|when|sachant\s+que|given(?:\s+that)?)\s+(.+)$", q, re.I)
    if m:
        return _implicit_pods(m.group(1), res)
    m = re.match(r"^" + LEAD + r"(?:d[eé]riv[eé]e\s+partielle(?:\s+seconde|\s+crois[eé]e)?|partial\s+derivative|"
                 r"mixed\s+partial(?:\s+derivative)?)" + OF + r"(.+?)\s+(?:par\s+rapport\s+[aà]|with\s+respect\s+to|wrt)\s+"
                 r"([a-z])\s*(?:,|puis|then|et|and)\s*(?:[aà]\s+)?([a-z])$", q, re.I)
    if m:
        f = parse_math(m.group(1))
        a, b = Symbol(m.group(2)), Symbol(m.group(3))
        d = sp.simplify(sp.diff(f, a, b))
        op = rf"\frac{{\partial^2}}{{\partial {tex(b)}\, \partial {tex(a)}}}" if a != b else \
            rf"\frac{{\partial^2}}{{\partial {tex(a)}^2}}"
        res.interpretation(rf"{op}\left({tex(parse_display(m.group(1)))}\right)", m.group(1))
        res.add(T("Dérivée"), item(latex=rf"{op}\left({tex(f)}\right) = {tex(d)}", text=txt(d)), primary=True)
        if a != b and sp.simplify(sp.diff(f, b, a) - d) == 0:
            res.add(T("Propriété"), note(T("Les dérivées croisées sont égales (théorème de Schwarz).")))
        return True
    return False


def _field_pods(kind, F, text, at, res):
    V = _variables(*F)
    if kind == "jacobian":
        V = V[:len(F)] if len(V) >= len(F) else V
        J = sp.Matrix(F).jacobian(V).applyfunc(sp.simplify)
        res.interpretation(_tuple_tex(F), text)
        res.add(T("Matrice jacobienne"), item(latex=f"J = {tex(J)}", text=txt(J)), primary=True)
        if J.is_square:
            res.add(T("Déterminant jacobien"), item(sp.factor(sp.simplify(J.det()))))
        return True
    names = [Symbol(n) for n in "xyz"[:len(F)]]
    if len(F) not in (2, 3) or not set(V) <= set(names):
        raise ParseError(T("Un champ de vecteurs en x, y (et z) est attendu."))
    res.interpretation(rf"\vec F = {_tuple_tex(F)}", text)
    point = _point(at, len(F)) if at else None
    if kind == "divergence":
        d = sp.simplify(sum(sp.diff(c, v) for c, v in zip(F, names)))
        res.add(T("Divergence"), item(latex=rf"\nabla \cdot \vec F = {tex(d)}", text=f"div F = {txt(d)}"), primary=True)
        if point:
            res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(d.subs(dict(zip(names, point)))))
        return True
    if len(F) == 2:
        P, Q = F
        x, y = names
        c = sp.simplify(sp.diff(Q, x) - sp.diff(P, y))
        res.add(T("Rotationnel"), item(latex=rf"\frac{{\partial Q}}{{\partial x}} - \frac{{\partial P}}{{\partial y}} = {tex(c)}",
                                       text=txt(c)), primary=True)
        return True
    P, Q, R = F
    x, y, z = names
    c = [sp.simplify(sp.diff(R, y) - sp.diff(Q, z)), sp.simplify(sp.diff(P, z) - sp.diff(R, x)),
         sp.simplify(sp.diff(Q, x) - sp.diff(P, y))]
    res.add(T("Rotationnel"), item(latex=rf"\nabla \times \vec F = {_tuple_tex(c)}", text=f"rot F = {_tuple_txt(c)}"),
            primary=True)
    if all(v == 0 for v in c):
        res.add(T("Propriété"), note(T("Le champ est irrotationnel.")))
    if point:
        res.add(T("Au point %(p)s", p=_tuple_txt(point)), item(latex=_tuple_tex([v.subs(dict(zip(names, point))) for v in c]),
                                                              text=_tuple_txt([v.subs(dict(zip(names, point))) for v in c])))
    return True


def _critical_items(f, V):
    grad = [sp.diff(f, v) for v in V]
    periodic = f.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc)
    if len(V) == 1:
        sol = sp.solveset(grad[0], V[0], S.Reals)
        if not isinstance(sol, sp.FiniteSet):
            return _periodic_items(sol, V[0]) if _periodic_pieces(sol) else None
        sols, periodic = [{V[0]: v} for v in sol], False
    else:
        sols = sp.solve(grad, V, dict=True)
    H = sp.hessian(f, V)
    out = []
    import numpy as np
    for s in sols[:20]:
        if len(s) < len(V) or any(val.free_symbols or abs(complex(sp.N(val)).imag) > 1e-12 for val in s.values()):
            continue
        pt = [sp.simplify(s[v]) for v in V]
        Hp = np.array(H.subs(dict(zip(V, pt))).evalf(), dtype=float)
        eig = np.linalg.eigvalsh(Hp)
        if any(abs(e) < 1e-12 for e in eig):
            kind = T("indéterminé (hessienne dégénérée)")
        elif all(e > 0 for e in eig):
            kind = T("minimum local")
        elif all(e < 0 for e in eig):
            kind = T("maximum local")
        else:
            kind = T("point selle")
        val = sp.simplify(f.subs(dict(zip(V, pt))))
        where = (rf"{tex(V[0])} = {tex(pt[0])}", f"{V[0]} = {txt(pt[0])}") if len(V) == 1 else \
            (_tuple_tex(pt), _tuple_txt(pt))
        out.append(item(latex=rf"{where[0]},\quad f = {tex(val)}", text=f"{where[1]}, f = {txt(val)}", caption=kind))
    if not out:
        return note(T("Aucun point critique réel trouvé."))
    if periodic:
        out.append(note(T("Fonction périodique : d'autres points critiques se déduisent de ceux-ci par périodicité.")))
    return out


def _implicit_pods(text, res):
    at = re.search(_AT_POINT, text, re.I)
    if at:
        text = text[:at.start()].strip()
    rel = split_relation(text)
    if not rel or rel[1] not in ("=", "=="):
        raise ParseError(T("Une équation en x et y est attendue, par ex. « dérivée implicite de x^2 + y^2 = 25 »."))
    F = parse_math(rel[0]) - parse_math(rel[2])
    x, y = Symbol("x"), Symbol("y")
    if not {x, y} <= F.free_symbols:
        raise ParseError(T("Une équation en x et y est attendue, par ex. « dérivée implicite de x^2 + y^2 = 25 »."))
    res.interpretation(tex(make_relation(parse_display(rel[0]), "=", parse_display(rel[2]))), text)
    d1 = sp.simplify(sp.idiff(F, y, x))
    res.add(T("Dérivée"), item(latex=rf"\frac{{dy}}{{dx}} = {tex(d1)}", text=f"dy/dx = {txt(d1)}"), primary=True)
    res.pod(T("Dérivée seconde"), lambda: (lambda d2: item(latex=rf"\frac{{d^2y}}{{dx^2}} = {tex(d2)}",
                                                            text=f"d2y/dx2 = {txt(d2)}"))(sp.simplify(sp.idiff(F, y, x, 2))),
            budget=5)
    if at:
        pt = _point(at.group(1), 2)
        if pt is None:
            raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=2))
        if sp.simplify(F.subs({x: pt[0], y: pt[1]})) != 0:
            res.add(T("Au point %(p)s", p=_tuple_txt(pt)), note(T("Ce point n'est pas sur la courbe.")))
        else:
            slope = sp.simplify(d1.subs({x: pt[0], y: pt[1]}))
            out = [eq_item(r"\frac{dy}{dx}", slope, label="dy/dx")]
            if slope.is_finite:
                out.append(item(latex=rf"y = {tex(sp.expand(slope * (x - pt[0]) + pt[1]))}",
                                text=f"y = {txt(sp.expand(slope * (x - pt[0]) + pt[1]))}", caption=T("Tangente")))
            res.add(T("Au point %(p)s", p=_tuple_txt(pt)), out)
    if F.free_symbols == {x, y}:
        res.pod(T("Tracé implicite"), lambda: plotting.grid_plot(x, y, [(tex(make_relation(parse_math(rel[0]), "=",
                                                                                           parse_math(rel[2]))), F)],
                                                                 "implicit", _implicit_window([("", F)], x, y),
                                                                 _implicit_window([("", F)], x, y)), budget=6)
    return True


# ------------------------------------------------------------------ multiple integrals

_RANGE_START = re.compile(r"(?<![A-Za-z_])([a-z])\s*(?=(?:de|from|allant\s+de|entre|between|varie\s+de|goes\s+from)\s|"
                          r"∈|\bin\s*[\[\]]|\bdans\s*[\[\]]|=\s*[^=]+?\.\.)", re.I)


def _one_range(chunk):
    chunk = re.sub(r"(?:,|;|\s+(?:et|and|pour|for|with|avec|over|sur))\s*$", "", chunk.strip(), flags=re.I).strip()
    for pat in (r"^([a-z])\s*(?:de|from|allant\s+de|varie\s+de|goes\s+from)\s+(.+?)\s+(?:à|a|to|jusqu'à)\s+(.+)$",
                r"^([a-z])\s*(?:entre|between)\s+(.+?)\s+(?:et|and)\s+(.+)$",
                r"^([a-z])\s*(?:∈|in|dans)\s*[\[\]]\s*(.+?)\s*[,;]\s*(.+?)\s*[\[\]]$",
                r"^([a-z])\s*=\s*(.+?)\s*\.\.\s*(.+)$"):
        m = re.match(pat, chunk, re.I)
        if m:
            return m.group(1), parse_math(m.group(2)), parse_math(m.group(3))
    return None


def handle_multiple_integral(q, res):
    m = re.match(r"^(?:" + LEAD + r"(?:int[eé]grale\s+(double|triple)|(double|triple)\s+int[eé]grale|"
                 r"(double|triple)\s+integral|integrale\s+(double|triple))|(∬|∭|∫∫∫|∫∫)|(" + _INTEG + r"))"
                 r"(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I | re.S)
    if not m:
        return False
    word = next((g for g in m.groups()[:4] if g), None)
    symbol = m.group(5)
    rest = m.group(7)
    wanted = 3 if (word and word.lower() == "triple") or symbol in ("∭", "∫∫∫") else \
        2 if word or symbol else 0
    starts = [s for s in _RANGE_START.finditer(rest)]
    head = rest[:starts[0].start()] if starts else rest
    chunks = [rest[a.start():b.start() if b else len(rest)] for a, b in zip(starts, starts[1:] + [None])]
    ranges = []
    for c in chunks:
        r = _one_range(c)
        if r is None:
            return False if not wanted else _bad_ranges()
        ranges.append(r)
    head = re.sub(r"(?:,|;|\s+(?:pour|for|with|avec|over|sur|où|where))\s*$", "", head.strip(), flags=re.I).strip()
    diffs = []
    md = re.match(r"^(.*?)((?:\s*(?<![A-Za-z])d[a-z])+)\s*$", head)
    if md and md.group(1).strip():
        head = md.group(1).strip()
        diffs = re.findall(r"d([a-z])", md.group(2))
    names = list(dict.fromkeys(diffs + [r[0] for r in ranges]))
    if len(names) < 2 and not wanted:
        return False
    f = parse_math(head)
    if wanted and len(names) < wanted:
        free = [v.name for v in _variables(f) if v.name not in names]
        names += free[:wanted - len(names)]
    bounds = {name: (a, b) for name, a, b in ranges}
    syms = {n: Symbol(n) for n in names}
    # integration order, innermost first: given by dx dy… when it agrees with the bounds
    order = list(diffs) + [n for n in names if n not in diffs]

    def valid(seq):
        for k, n in enumerate(seq):
            if n in bounds:
                inner = {syms[v] for v in seq[:k + 1]}
                if (bounds[n][0].free_symbols | bounds[n][1].free_symbols) & inner:
                    return False
        return True

    if not valid(order):
        remaining, outer = list(names), []
        while remaining:
            pickable = [n for n in remaining if n not in bounds or not (
                (bounds[n][0].free_symbols | bounds[n][1].free_symbols) & {syms[v] for v in remaining})]
            if not pickable:
                raise ParseError(T("Les bornes dépendent les unes des autres de façon circulaire."))
            outer.append(pickable[0])
            remaining.remove(pickable[0])
        order = outer[::-1]
    limits = [(syms[n], *bounds[n]) if n in bounds else (syms[n],) for n in order]
    J = Integral(parse_display(head), *limits)
    res.interpretation(tex(J), txt(J))
    definite = all(len(lim) == 3 for lim in limits)

    def compute():
        v = sp.integrate(f, *limits)
        if v.has(Integral):
            if not definite:
                return None
            return eq_item(J, Integral(f, *limits).evalf(12))
        v = sp.simplify(v)
        if not definite:
            return item(latex=f"{tex(J)} = {tex(v)} + C", text=f"{txt(v)} + C")
        return eq_item(J, v)

    pod = res.pod(T("Résultat"), compute, budget=14, primary=True)
    if pod is None and definite:
        res.pod(T("Approximation numérique"), lambda: item(latex=rf"{tex(J)} \approx {tex(Integral(f, *limits).evalf(10))}",
                                                         text=f"≈ {Integral(f, *limits).evalf(10)}"), budget=10,
                primary=True)
    if len(limits) > 1 and definite:
        def inner_steps():
            out, g = [], f
            for lim in limits[:-1]:
                g = sp.simplify(sp.integrate(g, lim))
                if g.has(Integral, sp.Piecewise):
                    return None
                out.append(item(latex=rf"\int_{{{tex(lim[1])}}}^{{{tex(lim[2])}}} \ldots \, d{tex(lim[0])} = {tex(g)}",
                                text=f"∫ d{lim[0]} → {txt(g)}"))
            return out
        res.pod(T("Intégrales successives"), inner_steps, budget=8)
    return True


def _bad_ranges():
    raise ParseError(T("Bornes non comprises : écrivez par ex. « intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2 »."))


# ------------------------------------------------------------------ limits in two variables

# (parametrisation near (a, b), the path as an equation in X = x − a, Y = y − b)
_PATHS = [
    (lambda t, a, b: (a + t, b), lambda X, Y: (Y, 0)), (lambda t, a, b: (a, b + t), lambda X, Y: (X, 0)),
    (lambda t, a, b: (a + t, b + t), lambda X, Y: (Y, X)), (lambda t, a, b: (a + t, b - t), lambda X, Y: (Y, -X)),
    (lambda t, a, b: (a + t, b + 2 * t), lambda X, Y: (Y, 2 * X)),
    (lambda t, a, b: (a + t, b + t ** 2), lambda X, Y: (Y, X ** 2)),
    (lambda t, a, b: (a + t ** 2, b + t), lambda X, Y: (X, Y ** 2)),
    (lambda t, a, b: (a + t ** 3, b + t), lambda X, Y: (X, Y ** 3)),
    (lambda t, a, b: (a + t, b + t ** 3), lambda X, Y: (Y, X ** 3)),
]


def _path_label(fmt, a, b):
    """The path as an equation: y = x², x − 1 = (y − 2)²… -> (latex, text)."""
    x, y = Symbol("x"), Symbol("y")
    with sp.evaluate(False):
        lhs, rhs = fmt(x - a if a != 0 else x, y - b if b != 0 else y)
    return tex(lhs) + " = " + tex(rhs), txt(lhs) + " = " + txt(rhs)


def _limit2(f, x, y, a, b, res):
    L2 = rf"\lim_{{({tex(x)},\, {tex(y)}) \to ({tex(a)},\, {tex(b)})}} {tex(f)}"
    res.interpretation(L2, f"lim ({x}, {y}) → ({a}, {b}) {txt(f)}")
    t = Symbol("t", positive=True)

    def compute():
        # continuity: a defined value at the point settles it
        try:
            v = f.subs({x: a, y: b})
            if v.is_finite and not v.has(sp.nan, sp.zoo) and sp.simplify(sp.denom(sp.together(f)).subs({x: a, y: b})) != 0:
                return [eq_item(Symbol("L"), sp.simplify(v)), note(T("La fonction est continue en ce point."))]
        except Exception:
            pass
        found = []
        for path, fmt in _PATHS:
            px, py = path(t, a, b)
            g = f.subs({x: px, y: py})
            if g.has(sp.nan, sp.zoo):
                continue                     # the function is undefined all along this path
            try:
                with time_limit(2):
                    lv = sp.limit(g, t, 0, "+")
            except (Timeout, Exception):
                continue
            label = _path_label(fmt, a, b)
            if lv.has(sp.AccumBounds, sp.nan):
                return [note(T("La limite n'existe pas : le long du chemin %(p)s, f n'a pas de limite.", p=label[1]))]
            for g_fmt, w in found:
                if _differ(w, lv):
                    other = _path_label(g_fmt, a, b)
                    return [note(T("La limite n'existe pas : deux chemins donnent des valeurs différentes.")),
                            item(latex=rf"{other[0]} : \quad f \to {tex(w)}", text=f"{other[1]} : f → {txt(w)}",
                                 caption=T("chemin")),
                            item(latex=rf"{label[0]} : \quad f \to {tex(lv)}", text=f"{label[1]} : f → {txt(lv)}",
                                 caption=T("chemin"))]
            found.append((fmt, lv))
        if not found:
            return None
        L = found[0][1]
        if not L.is_finite:
            return [item(latex=rf"L \overset{{?}}{{=}} {tex(L)}", text=f"L = {txt(L)} ?"),
                    note(T("Tous les chemins essayés donnent %(L)s, mais cela ne prouve pas que la limite existe.",
                           L=txt(L)))]
        # every path agrees: look for a proof in polar coordinates, |f − L| ≤ r^k · M
        r, th = Symbol("r", positive=True), Symbol("theta", real=True)
        try:
            with time_limit(4):
                h = sp.simplify(sp.trigsimp(f.subs({x: a + r * sp.cos(th), y: b + r * sp.sin(th)}) - L))
            if h == 0:
                return [eq_item(Symbol("L"), L), note(T("f est constante près du point."))]
            if th not in h.free_symbols:
                with time_limit(3):
                    if sp.limit(h, r, 0, "+") == 0:
                        return [eq_item(Symbol("L"), L),
                                note(T("En coordonnées polaires, f − L ne dépend que de r et tend vers 0."))]
            F, R = h.as_independent(r, as_Add=False)
            base, k = R.as_base_exp()
            if base == r and k.is_positive and not F.has(r) and _bounded_in_theta(F, th):
                return [eq_item(Symbol("L"), L),
                        note(T("En coordonnées polaires, |f − L| ≤ M·%(r)s → 0.", r="r" if k == 1 else f"r^{txt(k)}"))]
        except (Timeout, Exception):
            pass
        return [item(latex=rf"L \overset{{?}}{{=}} {tex(L)}", text=f"L = {txt(L)} ?"),
                note(T("Tous les chemins essayés donnent %(L)s, mais cela ne prouve pas que la limite existe.",
                       L=txt(L)))]

    res.pod(T("Limite"), compute, budget=14, primary=True)
    res.pod(T("Tracé de densité"), lambda: plotting.grid_plot(x, y, f, "density",
                                                           (float(a) - 2, float(a) + 2), (float(b) - 2, float(b) + 2)),
            budget=6)
    return True


def _differ(u, w):
    if u == w:
        return False
    if u.is_finite and w.is_finite:
        return sp.simplify(u - w) != 0
    return True


def _bounded_in_theta(F, th):
    """F(θ) continuous on [0, 2π] (a trig expression whose denominator never vanishes)."""
    if F.free_symbols - {th}:
        return False
    den = sp.denom(sp.together(F))
    if den.free_symbols:
        import numpy as np
        g = sp.lambdify(th, den, "numpy")
        vals = np.abs(np.asarray(g(np.linspace(0, 2 * np.pi, 2001)), dtype=float))
        if not np.all(np.isfinite(vals)) or vals.min() < 1e-9:
            return False
        zeros = sp.solveset(den, th, sp.Interval(0, 2 * sp.pi))
        if zeros != S.EmptySet:
            return False
    return F.is_finite is not False


# ------------------------------------------------------------------ Taylor series in several variables

def handle_multivariate_series(q, res):
    m = re.match(r"^(?:" + _SERIES + r"|d[eé]veloppement|expansion)(?![A-Za-zÀ-ÿ])" + OF + r"(.+)$", q, re.I | re.S)
    if not m:
        return False
    rest = m.group(1)
    flag = False
    rest, n_sub = re.subn(r"\s*(?:,\s*)?(?:(?:à|a|in|with|en)\s+)?(?:deux|plusieurs|trois|two|three|several|multiple)\s+"
                          r"variables\b", "", rest, flags=re.I)
    flag = n_sub > 0
    order = 3
    mo = re.search(r"\s*,?\s*(?:(?:to|up\s+to|jusqu'à|à|a)\s+)?(?:l'|the\s+)?(?:order|ordre)\s*(\d+)\s*$", rest, re.I)
    if mo:
        order, rest = min(int(mo.group(1)), 8), rest[:mo.start()]
    point_text = None
    mp = re.search(r"\s*,?\s*(?:at|around|about|en|autour\s+de|au\s+voisinage\s+de)\s+(\([^()]*\))\s*$", rest, re.I)
    if mp:
        point_text, rest = mp.group(1), rest[:mp.start()]
    rest = re.sub(r"\s+en\s+s[eé]rie(?:\s+de\s+taylor|\s+enti[eè]re)?\s*$", "", rest.strip(), flags=re.I)
    if not (flag or point_text):
        return False
    f = parse_math(rest)
    V = _variables(f)
    if len(V) < 2:
        return False
    point = _point(point_text, len(V)) if point_text else [S.Zero] * len(V)
    if point is None:
        raise ParseError(T("Le point doit avoir %(n)s coordonnées.", n=len(V)))
    res.interpretation(T(r"\text{série de } %(f)s \text{ en } %(x)s = %(x0)s\text{ à l'ordre } %(n)s",
                         f=tex(parse_display(rest)), x=_tuple_tex(V), x0=_tuple_tex(point), n=order),
                       T("série de %(f)s en %(x)s = %(x0)s, ordre %(n)s", f=rest, x=_tuple_txt(V), x0=_tuple_txt(point),
                         n=order))

    def compute():
        t = sp.Dummy("t")
        W = [sp.Dummy("w") for _ in V]
        g = f.subs({v: p + t * w for v, p, w in zip(V, point, W)}, simultaneous=True)
        s = sp.expand(sp.series(g, t, 0, order + 1).removeO().subs(t, 1))
        terms = sorted(sp.Poly(s, *W).terms(), key=lambda tm: (sum(tm[0]), [-e for e in tm[0]]))
        if not terms:
            return item(latex="0", text="0")
        lat, tx = [], []
        for mon, c in terms:
            fl, ft = [], []
            for v, p, e in zip(V, point, mon):
                if e:
                    bl, bt = (tex(v), txt(v)) if p == 0 else (rf"\left({tex(v - p)}\right)", f"({txt(v - p)})")
                    fl.append(bl if e == 1 else f"{bl}^{{{e}}}")
                    ft.append(bt if e == 1 else f"{bt}^{e}")
            cl = tex(c) if not c.is_Add else rf"\left({tex(c)}\right)"
            ct = txt(c) if not c.is_Add else f"({txt(c)})"
            if not fl:
                lat.append(cl), tx.append(ct)
            elif c == 1:
                lat.append(" ".join(fl)), tx.append("*".join(ft))
            elif c == -1:
                lat.append("-" + " ".join(fl)), tx.append("-" + "*".join(ft))
            else:
                lat.append(cl + " " + " ".join(fl)), tx.append(ct + "*" + "*".join(ft))
        shift = [v - p for v, p in zip(V, point)]
        latex = " + ".join(lat).replace("+ -", "- ")
        text = " + ".join(tx).replace("+ -", "- ")
        return item(latex=latex + rf" + O\left(\left\|{_tuple_tex(shift)}\right\|^{{{order + 1}}}\right)",
                    text=text + f" + O(‖{_tuple_txt(shift)}‖^{order + 1})")

    res.pod(T("Développement en série"), compute, budget=10, primary=True)
    return True


# ================================================================== Fourier series

_FOURIER_SERIES = (r"(?:d[eé]veloppement\s+en\s+)?s[eé]ries?\s+de\s+fourier|fourier\s+series(?:\s+expansion)?|"
                   r"fourier\s+expansion")


def handle_fourier_series(q, res):
    m = _lead_cmd(q, _FOURIER_SERIES)
    if not m:
        return False
    rest = m.group(1)
    terms = 5
    mt = re.search(r"\s*,?\s*(?:(?:avec|with|to|jusqu'à|à)\s+)?(\d+)\s+(?:termes|terms|harmoniques|harmonics)\s*$",
                   rest, re.I)
    if mt:
        terms, rest = max(1, min(int(mt.group(1)), 30)), rest[:mt.start()]
    period = None
    mp = re.search(r"\s*,?\s*(?:de\s+|of\s+|with\s+|avec\s+)?(?:p[eé]riode|period)\s+(.+?)\s*$", rest, re.I)
    if mp:
        period, rest = parse_math(mp.group(1)), rest[:mp.start()]
    body, var_name, lo, hi = extract_range(rest)
    body = _function_text(body)
    f = parse_math(body)
    x = Symbol(var_name) if var_name else pick_var(f)
    if lo is not None:
        a, b = parse_math(lo), parse_math(hi)
    elif period is not None:
        a, b = -period / 2, period / 2
    else:
        a, b = -sp.pi, sp.pi
    if not (a.is_real and b.is_real and b > a):
        raise ParseError(T("Intervalle invalide."))
    L = (b - a) / 2
    w = sp.pi / L
    n = Symbol("n", integer=True, positive=True)
    res.interpretation(T(r"\text{série de Fourier de } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]",
                         f=tex(parse_display(body)), a=tex(a), b=tex(b)),
                       T("série de Fourier de %(f)s sur [%(a)s, %(b)s]", f=body, a=txt(a), b=txt(b)))
    holder = {}

    def coefficients():
        a0 = sp.simplify(sp.integrate(f, (x, a, b)) / (2 * L))
        an = sp.simplify(sp.integrate(f * sp.cos(n * w * x), (x, a, b)) / L)
        bn = sp.simplify(sp.integrate(f * sp.sin(n * w * x), (x, a, b)) / L)
        if any(c.has(Integral) for c in (a0, an, bn)):
            return None
        holder.update(a0=a0, an=an, bn=bn)
        return [item(latex=rf"a_0 = {tex(a0)}", text=f"a0 = {txt(a0)}"),
                item(latex=rf"a_n = {tex(an)}", text=f"a_n = {txt(an)}"),
                item(latex=rf"b_n = {tex(bn)}", text=f"b_n = {txt(bn)}")]

    res.pod(T("Coefficients"), coefficients, budget=12)
    if "a0" not in holder:
        res.add(T("Résultat"), note(T("Coefficients introuvables sous forme exacte.")), primary=True)
        return True
    a0, an, bn = holder["a0"], holder["an"], holder["bn"]
    general = sp.simplify(an * sp.cos(n * w * x) + bn * sp.sin(n * w * x))
    series_tex = (tex(a0) + " + " if a0 != 0 else "") + rf"\sum_{{n=1}}^{{\infty}} {_paren(general)}"
    res.add(T("Série de Fourier"), item(latex=rf"f({tex(x)}) \sim {series_tex}",
                                        text=f"f({x}) ~ " + (f"{txt(a0)} + " if a0 != 0 else "") +
                                        f"Σ_(n≥1) {txt(general)}"), primary=True)

    def partial(N):
        return a0 + sum(general.subs(n, k) for k in range(1, N + 1))

    def first_terms():
        s = partial(terms)
        return item(latex=rf"S_{{{terms}}}({tex(x)}) = {tex(s)}", text=f"S_{terms}({x}) = {txt(s)}")

    res.pod(T("Premiers termes"), first_terms, budget=4)
    notes = []
    if an == 0 and a0 == 0:
        notes.append(note(T("Série en sinus : f est impaire sur l'intervalle.")))
    elif bn == 0:
        notes.append(note(T("Série en cosinus : f est paire sur l'intervalle.")))
    if notes:
        res.add(T("Propriété"), notes)

    def plot():
        fa, fb = float(a), float(b)
        out = plotting.line_plot(x, [(tex(f), f), ("S_{5}", partial(5)), ("S_{20}", partial(20))], xrange=(fa, fb))
        return out

    res.pod(T("Tracé"), plot, budget=8)
    return True


def _paren(e):
    return rf"\left({tex(e)}\right)" if e.is_Add else tex(e)


# ================================================================== numerical requests

_NUMERIC_WORDS = re.compile(r"\s*\b(?:num[eé]riquement|numerically|(?:en\s+)?num[eé]rique|numerical(?:ly)?|"
                            r"approximation\s+num[eé]rique\s+(?:de|d['’])|numerical\s+(?:value|approximation)\s+of)\b\s*",
                            re.I)


def split_numeric_request(q):
    new = _NUMERIC_WORDS.sub(" ", q)
    new = re.sub(r"\s+", " ", new).strip()
    return new, new != re.sub(r"\s+", " ", q).strip()


def _numeric_ode(rhs_vec, state_syms, t, t0, y0, t_end):
    """Integrate y' = F(t, y) from t0 to t_end; returns (ts, states) or None."""
    import numpy as np
    from scipy.integrate import solve_ivp

    F = sp.lambdify((t, state_syms), rhs_vec, "numpy")

    def fun(tt, yy):
        return np.asarray(F(tt, yy), dtype=float).ravel()

    def blow_up(tt, yy):
        return 1e6 - np.max(np.abs(yy))
    blow_up.terminal = True

    sol = solve_ivp(fun, (float(t0), float(t_end)), [float(v) for v in y0], method="LSODA", rtol=1e-9, atol=1e-11,
                    dense_output=True, events=blow_up)
    if not sol.success and sol.status != 1:
        return None
    t_hi = sol.t[-1]
    ts = np.linspace(float(t0), float(t_hi), 600)
    return ts, sol.sol(ts)


def _ode_numeric_pods(eq, Y, x, ics, xrange_, res, primary):
    """Numerical solution of one ODE of order n with n initial conditions."""
    order = sp.ode_order(eq.lhs - eq.rhs, Y(x))
    top = Derivative(Y(x), (x, order))
    sol = sp.solve(eq, top)
    if len(sol) != 1:
        return None
    states = [Symbol(f"_s{k}") for k in range(order)]
    rep = {Derivative(Y(x), (x, k)): states[k] for k in range(order - 1, 0, -1)}
    rhs = sol[0].subs(rep).subs(Y(x), states[0])
    if rhs.has(Derivative) or (rhs.free_symbols - set(states) - {x}):
        return None
    x0 = None
    y0 = [None] * order
    for k, v in ics.items():
        if isinstance(k, sp.Subs):
            at, kk = k.args[2][0], k.args[0].derivative_count
        else:
            at, kk = k.args[0], 0
        if x0 is None:
            x0 = at
        if at != x0 or kk >= order:
            return None
        y0[kk] = v
    if x0 is None or any(v is None for v in y0):
        return None
    lo, hi = xrange_ if xrange_ else (x0, x0 + 5)
    if float(lo) > float(x0) or float(hi) < float(x0):
        lo, hi = min(float(lo), float(x0)), max(float(hi), float(x0))
    vec = states[1:] + [rhs]
    parts = []
    for end in (float(lo), float(hi)):
        if abs(end - float(x0)) < 1e-12:
            continue
        r = _numeric_ode(vec, states, x, x0, y0, end)
        if r is None:
            return None
        parts.append(r)
    if not parts:
        return None
    import numpy as np
    ts = np.concatenate([p[0][::-1] if p[0][-1] < float(x0) else p[0] for p in parts])
    ys = np.concatenate([p[1][0][::-1] if p[0][-1] < float(x0) else p[1][0] for p in parts])
    order_idx = np.argsort(ts)
    ts, ys = ts[order_idx], ys[order_idx]
    res.add(T("Solution numérique"), plotting.arrays_line_plot(tex(x), ts, [(f"{Y.__name__}({tex(x)})", ys)]),
            primary=primary)
    sample = np.linspace(ts[0], ts[-1], 6)
    vals = np.interp(sample, ts, ys)
    res.add(T("Valeurs"), [item(latex=rf"{Y.__name__}({_fmt_num(t)}) \approx {_fmt_num(v, 8)}",
                                text=f"{Y.__name__}({_fmt_num(t)}) ≈ {_fmt_num(v, 8)}") for t, v in zip(sample, vals)])
    if ts[-1] < float(hi) - 1e-9 or ts[0] > float(lo) + 1e-9:
        res.add(T("Remarque"), note(T("La solution explose : l'intégration s'arrête en %(x)s ≈ %(v)s.", x=x,
                                      v=_fmt_num(ts[-1] if ts[-1] < float(hi) - 1e-9 else ts[0]))))
    return True


def _fmt_num(v, digits=4):
    v = float(v)
    if v == 0:
        return "0"
    return f"{v:.{digits}g}"


# ================================================================== systems of differential equations

# x' = …, but not the French elision in « l'ordre », « d'un »
_PRIMED = re.compile(r"(?<![A-Za-z_])([a-z])\s*('+)(?!\s*[A-Za-zÀ-ÿ])")
_DDT = re.compile(r"(?<![A-Za-z_])d([a-z])\s*/\s*d([a-z])")


def handle_ode_system(q, res):
    m = _cmd(q, r"solve|r[eé]soudre|r[eé]sous|dsolve|syst[eè]me(?:\s+diff[eé]rentiel)?|system")
    body = m.group(1) if m else q
    body, var_name, lo, hi = extract_range(body)
    names = {mm.group(1) for mm in _PRIMED.finditer(body)} | {mm.group(1) for mm in _DDT.finditer(body)}
    if len(names) < 2:
        return False
    indeps = {mm.group(2) for mm in _DDT.finditer(body)}
    t = Symbol(indeps.pop() if len(indeps) == 1 else "t")
    names = sorted(names - {t.name}, key=lambda s_: (_VAR_ORDER.index(s_) if s_ in _VAR_ORDER else 99, s_))
    if len(names) < 2:
        return False
    funcs = {nm: sp.Function(nm) for nm in names}
    local = {}
    for nm, F in funcs.items():
        local[f"{nm}fun"] = F(t)
        for k in range(1, 4):
            local[f"{nm}d{k}"] = Derivative(F(t), (t, k))
    alt = "|".join(names)

    def convert(s_):
        s_ = re.sub(rf"(?<![A-Za-z_])d\^?2\s*({alt})\s*/\s*d{t.name}\^?2", r"\1d2", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])d({alt})\s*/\s*d{t.name}", r"\1d1", s_)
        for k in (3, 2, 1):
            s_ = re.sub(rf"(?<![A-Za-z_])({alt})\s*{chr(39) * k}(?:\s*\(\s*{t.name}\s*\))?", rf"\1d{k}", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])({alt})\s*\(\s*{t.name}\s*\)", r"\1fun", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])({alt})(?![A-Za-z_0-9(])", r"\1fun", s_)
        return s_

    eqs, ics = [], {}
    for part in split_top(body, (",", ";", " and ", " et ")):
        ic = re.match(rf"^({alt})\s*('*)\s*\(\s*([^)]+)\)\s*=\s*(.+)$", part.strip())
        if ic and not re.search(rf"\b{t.name}\b", ic.group(3)):
            F, order = funcs[ic.group(1)], len(ic.group(2))
            at = parse_math(ic.group(3))
            key = F(at) if order == 0 else Derivative(F(t), (t, order)).subs(t, at)
            ics[key] = parse_math(ic.group(4))
            continue
        rel = split_relation(part)
        if not rel or rel[1] not in ("=", "=="):
            return False
        eqs.append(Eq(parse_math(convert(rel[0]), local=local), parse_math(convert(rel[2]), local=local)))
    if len(eqs) < 2:
        return False
    F_list = [funcs[nm](t) for nm in names]

    def shown(e):
        out = tex(e)
        for nm, F in funcs.items():
            for k in (3, 2, 1):
                out = out.replace(sp.latex(Derivative(F(t), (t, k))), nm + "'" * k)
            out = out.replace(sp.latex(F(t)), nm)
        return out

    def shown_ic(k):
        if isinstance(k, sp.Subs):
            return f"{k.args[0].expr.func.__name__}{chr(39) * k.args[0].derivative_count}({tex(k.args[2][0])})"
        return f"{k.func.__name__}({tex(k.args[0])})"

    res.interpretation(r"\begin{cases}" + r"\\".join(shown(e) for e in eqs) + r"\end{cases}" +
                       "".join(rf",\; {shown_ic(k)} = {tex(v)}" for k, v in ics.items()), body)
    holder = {}

    def solve():
        sol = sp.dsolve(eqs, F_list, ics=ics or None)
        sol = sol if isinstance(sol, list) else [sol]
        holder["sol"] = sol
        return [item(latex=shown(s_.lhs) + " = " + tex(sp.simplify(s_.rhs)), text=f"{shown(s_.lhs)} = {txt(sp.simplify(s_.rhs))}")
                for s_ in sol]

    # first-order explicit system x' = F(t, x): equilibrium type and phase portrait
    first = {}
    for e in eqs:
        d = e.lhs if isinstance(e.lhs, Derivative) and e.lhs.derivative_count == 1 else None
        if d is None or d.expr not in F_list or d.expr in first:
            first = None
            break
        first[d.expr] = e.rhs
    rhs = state = None
    if first and len(first) == len(F_list):
        state = [Symbol(f"_u{k}") for k in range(len(F_list))]
        rhs = [first[F].subs(dict(zip(F_list, state))) for F in F_list]
        if any(r.has(Derivative) for r in rhs):
            rhs = None
    linear = rhs is None or not (sp.Matrix(rhs).jacobian(state).free_symbols & set(state))
    if not res.numeric and linear:
        res.pod(T("Solution") if ics else T("Solution générale"), solve, budget=12, primary=True)
    elif not linear and not res.numeric:
        res.add(T("Solution"), note(T("Système non linéaire : pas de solution exacte, voir le portrait de phase.")))
    if rhs is None:
        return True
    if len(F_list) == 2 and not any(r.has(t) for r in rhs):
        res.pod(T("Point d'équilibre"), lambda: _equilibrium_items(rhs, state, names), budget=5)
        res.pod(T("Portrait de phase"), lambda: _phase_portrait(rhs, state, t, names, ics, F_list), budget=10,
                primary=getattr(res, "numeric", False) or "sol" not in holder)
    return True


def _equilibrium_items(rhs, state, names):
    A = sp.Matrix(rhs).jacobian(state)
    if A.free_symbols or sp.expand(sp.Matrix(rhs) - A * sp.Matrix(state)) != sp.zeros(len(state), 1):
        return None                      # nonlinear or not homogeneous: no global classification
    eig = list(A.eigenvals(multiple=True))
    re_, im_ = [sp.re(e) for e in eig], [sp.im(e) for e in eig]
    if any(e == 0 for e in eig):
        kind = T("équilibres non isolés (valeur propre nulle)")
    elif all(v != 0 for v in im_):
        kind = T("centre") if all(v == 0 for v in re_) else T("foyer stable") if re_[0] < 0 else T("foyer instable")
    elif re_[0] * re_[1] < 0:
        kind = T("col (instable)")
    elif eig[0] == eig[1]:
        kind = T("nœud dégénéré stable") if re_[0] < 0 else T("nœud dégénéré instable")
    else:
        kind = T("nœud stable") if re_[0] < 0 else T("nœud instable")
    return [item(latex=rf"A = {tex(A)}", text=f"A = {txt(A)}", caption=T("Matrice du système")),
            item(latex=r"\lambda \in \left\{" + ", ".join(tex(e) for e in eig) + r"\right\}",
                 text="λ ∈ {" + ", ".join(txt(e) for e in eig) + "}", caption=T("Valeurs propres")),
            note(T("Nature de l'équilibre à l'origine : %(k)s.", k=kind))]


def _phase_portrait(rhs, state, t, names, ics, F_list):
    import numpy as np
    curves = []
    start_ic = None
    if all(F.func(0) in ics for F in F_list):
        start_ic = tuple(float(ics[F.func(0)]) for F in F_list)
    R = max(4.0, 1.3 * max(abs(v) for v in start_ic)) if start_ic else 4.0
    starts = [(np.cos(a_) * r_, np.sin(a_) * r_) for r_ in (R / 8, 3 * R / 8) for a_ in np.linspace(0, 2 * np.pi, 7)[:-1]]
    for k, y0 in enumerate(([start_ic] if start_ic else []) + starts):
        pieces = []
        for end in (-4.0, 4.0):
            r = _numeric_ode(rhs, state, t, 0, y0, end)
            if r is not None:
                pieces.append(r)
        if not pieces:
            continue
        ts = np.concatenate([pieces[0][0][::-1], pieces[1][0]]) if len(pieces) == 2 else pieces[0][0]
        xs = np.concatenate([pieces[0][1][0][::-1], pieces[1][1][0]]) if len(pieces) == 2 else pieces[0][1][0]
        ys = np.concatenate([pieces[0][1][1][::-1], pieces[1][1][1]]) if len(pieces) == 2 else pieces[0][1][1]
        far = np.hypot(xs, ys) > 2 * R
        xs, ys = xs.copy(), ys.copy()
        xs[far], ys[far] = np.nan, np.nan
        curves.append({"label": "", "t": ts, "x": xs, "y": ys, "color": 1 if (start_ic and k == 0) else 0})
    out = plotting.curves_from_arrays(tex(t), curves, xlabel=names[0], ylabel=names[1])
    if out:
        out["xrange"], out["yrange"] = [-R, R], [-R, R]
        out["aria"] = T("Portrait de phase")
    return out


# ================================================================== propositional logic

_LOGIC_TOKENS = [
    ("EQV", r"<=>|<->|⇔|↔|≡|\bssi\b|\biff\b|\bsi\s+et\s+seulement\s+si\b|\b[eé]quivaut\s+[aà]\b|\bequivalent\s+to\b"),
    ("IMP", r"=>|->|⇒|→|\bimplique\b|\bimplies\b"),
    ("XOR", r"\bxor\b|⊕|⊻|\bou\s+exclusif\b"),
    ("OR", r"\|\||\||∨|\bou\b|\bor\b"),
    ("AND", r"&&|&|∧|\bet\b|\band\b"),
    ("NOT", r"¬|!|~|\bnon\b|\bnot\b"),
    ("TRUE", r"\bvrai\b|\btrue\b|⊤"),
    ("FALSE", r"\bfaux\b|\bfalse\b|⊥"),
    ("LP", r"\("), ("RP", r"\)"),
    ("VAR", r"\b[A-Za-z]\b"),
    ("WS", r"\s+"),
]
_LOGIC_RE = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in _LOGIC_TOKENS), re.I)


def parse_logic(text):
    """Propositional formula -> SymPy boolean, or None if the text is not one."""
    tokens, pos = [], 0
    while pos < len(text):
        m = _LOGIC_RE.match(text, pos)
        if not m:
            return None
        if m.lastgroup != "WS":
            tokens.append((m.lastgroup, m.group(0)))
        pos = m.end()
    if not any(k in ("AND", "OR", "NOT", "IMP", "EQV", "XOR") for k, _ in tokens):
        return None
    k = [0]

    def peek():
        return tokens[k[0]][0] if k[0] < len(tokens) else None

    def take(kind):
        if peek() != kind:
            raise ValueError
        k[0] += 1
        return tokens[k[0] - 1][1]

    def equiv():
        left = implies()
        while peek() == "EQV":
            take("EQV")
            left = sp.Equivalent(left, implies())
        return left

    def implies():
        left = disj()
        if peek() == "IMP":
            take("IMP")
            return sp.Implies(left, implies())
        return left

    def disj():
        left = xor()
        while peek() == "OR":
            take("OR")
            left = sp.Or(left, xor())
        return left

    def xor():
        left = conj()
        while peek() == "XOR":
            take("XOR")
            left = sp.Xor(left, conj())
        return left

    def conj():
        left = neg()
        while peek() == "AND":
            take("AND")
            left = sp.And(left, neg())
        return left

    def neg():
        if peek() == "NOT":
            take("NOT")
            return sp.Not(neg())
        if peek() == "LP":
            take("LP")
            e = equiv()
            take("RP")
            return e
        if peek() == "TRUE":
            take("TRUE")
            return sp.true
        if peek() == "FALSE":
            take("FALSE")
            return sp.false
        return Symbol(take("VAR"))

    try:
        with sp.evaluate(False):
            e = equiv()
    except ValueError:
        return None
    if k[0] != len(tokens):
        return None
    return e


_LOGIC_OPS = [(sp.Equivalent, " ⇔ "), (sp.Implies, " ⇒ "), (sp.Xor, " ⊕ "), (sp.Or, " ∨ "), (sp.And, " ∧ ")]


def _logic_text(e, top=True):
    if e is sp.true or e is sp.false:
        return pick("vrai", "true") if e is sp.true else pick("faux", "false")
    if isinstance(e, Symbol):
        return e.name
    if isinstance(e, sp.Not):
        return "¬" + _logic_text(e.args[0], False)
    for cls, sym in _LOGIC_OPS:
        if isinstance(e, cls):
            inner = sym.join(_logic_text(a, False) for a in e.args)
            return inner if top else f"({inner})"
    return txt(e)


def _logic_tex(e):
    if e is sp.true or e is sp.false:
        return r"	ext{%s}" % (pick("vrai", "true") if e is sp.true else pick("faux", "false"))
    return tex(e)


def _logic_item(e):
    return item(latex=_logic_tex(e), text=_logic_text(e))


_LOGIC_CMDS = [
    ("table", r"table\s+de\s+v[eé]rit[eé]|truth\s+table"),
    ("cnf", r"forme\s+normale\s+conjonctive|fnc|cnf|conjunctive\s+normal\s+form"),
    ("dnf", r"forme\s+normale\s+disjonctive|fnd|dnf|disjunctive\s+normal\s+form"),
    ("taut", r"(?:est[- ]ce\s+(?:que\s+)?|is\s+)?(?:une\s+|a\s+)?tautologie|tautology|valide|valid"),
    ("sat", r"satisfiab(?:le|ilit[eé]|ility)|satisfaisable"),
    ("simp", r"simplif(?:y|ie|ier|iez)|r[eé]duire|simplification\s+(?:de|of)"),
]


def handle_logic(q, res):
    kind, body = None, q
    for key, pat in _LOGIC_CMDS:
        m = _lead_cmd(q, pat)
        if m:
            kind, body = key, m.group(1)
            break
    m = re.match(r"^\s*(?:is\s+(.+?)\s+(?:a\s+tautology|valid|satisfiable)|est[- ]ce\s+que\s+(.+?)\s+est\s+"
                 r"(?:une\s+tautologie|valide|satisfaisable)|(.+?)\s+est[- ]elle\s+(?:une\s+tautologie|valide|"
                 r"satisfaisable))\s*\??\s*$", q, re.I)
    if m:
        kind, body = "taut", next(g for g in m.groups() if g)
    e = parse_logic(body.strip().rstrip("?"))
    if e is None:
        return False
    vars_ = sorted(e.free_symbols, key=lambda s_: s_.name)
    if len(vars_) > 8:
        raise ParseError(T("Trop de variables (8 au plus)."))
    res.interpretation(_logic_tex(e), _logic_text(e))
    import itertools
    rows = []
    for values in itertools.product([True, False], repeat=len(vars_)):
        v = e.subs(dict(zip(vars_, values)))
        rows.append((values, bool(v)))
    taut, contra = all(r for _, r in rows), not any(r for _, r in rows)
    yes, no = pick("V", "T"), "F"
    if taut:
        status = T("Tautologie : la formule est toujours vraie.")
    elif contra:
        status = T("Contradiction : la formule est toujours fausse.")
    else:
        n_true = sum(1 for _, r in rows if r)
        status = T("Satisfaisable : vraie dans %(k)s cas sur %(n)s.", k=n_true, n=len(rows))
    res.add(T("Nature"), note(status), primary=kind in ("taut", "sat"))
    simple = sp.simplify_logic(e) if len(vars_) <= 8 else e
    res.add(T("Forme simplifiée"), _logic_item(simple), primary=kind in (None, "simp"))
    if len(vars_) <= 6:
        head = " & ".join(tex(v) for v in vars_) + r" & " + _logic_tex(e)
        body_rows = r" \\ ".join(" & ".join(yes if b else no for b in vals) + " & " + (yes if r else no)
                                 for vals, r in rows)
        table = r"\begin{array}{" + "c" * len(vars_) + r"|c}" + head + r" \\ \hline " + body_rows + r"\end{array}"
        text = "\n".join(" ".join(yes if b else no for b in vals) + " | " + (yes if r else no) for vals, r in rows)
        res.add(T("Table de vérité"), item(latex=table, text=" ".join(v.name for v in vars_) + " | f\n" + text),
                primary=kind == "table")
    small = len(vars_) <= 6
    res.pod(T("Forme normale conjonctive"), lambda: _logic_item(sp.to_cnf(e, simplify=small)),
            budget=4, primary=kind == "cnf")
    res.pod(T("Forme normale disjonctive"), lambda: _logic_item(sp.to_dnf(e, simplify=small)),
            budget=4, primary=kind == "dnf")
    if not taut and not contra:
        model = next(vals for vals, r in rows if r)
        counter = next(vals for vals, r in rows if not r)
        res.add(T("Exemples"), [
            item(latex=r",\; ".join(f"{tex(v)} = {yes if b else no}" for v, b in zip(vars_, model)),
                 text=", ".join(f"{v} = {yes if b else no}" for v, b in zip(vars_, model)), caption=T("vraie pour")),
            item(latex=r",\; ".join(f"{tex(v)} = {yes if b else no}" for v, b in zip(vars_, counter)),
                 text=", ".join(f"{v} = {yes if b else no}" for v, b in zip(vars_, counter)), caption=T("fausse pour"))])
    return True


# ================================================================== sets and intervals

_SET_OPS = [("∪", r"∪|\bunion\b|\bU\b(?=\s*[\[\]{ℝℤℕℚ∅])"), ("∩", r"∩|\binter(?:section)?\b"),
            ("∖", r"∖|\\\\|\\|\bpriv[eé]\s+de\b|\bminus\b|\bsauf\b"), ("Δ", r"Δ|△")]
_SPECIAL_SETS = {"ℝ": S.Reals, "ℤ": S.Integers, "ℕ": S.Naturals0, "ℚ": S.Rationals, "∅": S.EmptySet}


def _set_atom(text):
    t = text.strip()
    if t in _SPECIAL_SETS:
        return _SPECIAL_SETS[t]
    if t.startswith("{") and t.endswith("}"):
        inner = t[1:-1].strip()
        if not inner:
            return S.EmptySet
        return sp.FiniteSet(*[parse_math(p) for p in split_top(inner, (",", ";"))])
    m = re.fullmatch(r"([\[\](])\s*([^\[\](),;]+?)\s*[,;]\s*([^\[\](),;]+?)\s*([\[\])])", t)
    if m:
        def bound(b):
            b = re.sub(r"\binf(?:ini|inity)?\b|∞", "oo", b.strip())
            v = parse_math(b)
            if v.free_symbols or not v.is_extended_real:
                raise ParseError("bound")
            return v
        try:
            a, b = bound(m.group(2)), bound(m.group(3))
        except Exception:
            return None
        if a > b:
            return None
        left_open, right_open = m.group(1) in "](", m.group(4) in "[)"
        return sp.Interval(a, b, left_open or a == -oo, right_open or b == oo)
    return None


def parse_set_expression(text, with_latex=False):
    """'{1,2} ∪ [3, 4[ ∩ ℝ' -> SymPy set (left to right, ∩ binds tighter), or None."""
    pieces, ops, pos, depth, start = [], [], 0, 0, 0
    t = text.strip()
    op_re = re.compile("|".join(f"(?P<o{i}>{pat})" for i, (_, pat) in enumerate(_SET_OPS)), re.I)
    while pos < len(t):
        c = t[pos]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        if depth == 0:
            m = op_re.match(t, pos)
            if m and t[start:pos].strip():
                pieces.append(t[start:pos])
                ops.append(_SET_OPS[int(m.lastgroup[1:])][0])
                pos = start = m.end()
                continue
        pos += 1
    pieces.append(t[start:])
    if not ops:
        return None
    atoms = [_set_atom(p) for p in pieces]
    if any(a is None for a in atoms):
        return None
    op_tex = {"∪": r"\cup", "∩": r"\cap", "∖": r"\setminus", "Δ": r"\,\Delta\,"}
    latex = _set_tex(atoms[0]) + "".join(f" {op_tex[o]} {_set_tex(a)}" for o, a in zip(ops, atoms[1:]))
    # ∩ and × first, then ∪, ∖, Δ from left to right
    vals, rest_ops = [atoms[0]], []
    for op, a in zip(ops, atoms[1:]):
        if op == "∩":
            vals[-1] = sp.Intersection(vals[-1], a)
        else:
            vals.append(a)
            rest_ops.append(op)
    result = vals[0]
    for op, a in zip(rest_ops, vals[1:]):
        result = sp.Union(result, a) if op == "∪" else sp.Complement(result, a) if op == "∖" else \
            sp.SymmetricDifference(result, a)
    return (result, latex) if with_latex else result


_SET_NAMES = {S.Reals: (r"\mathbb{R}", "ℝ"), S.Integers: (r"\mathbb{Z}", "ℤ"), S.Naturals0: (r"\mathbb{N}", "ℕ"),
              S.Rationals: (r"\mathbb{Q}", "ℚ"), S.EmptySet: (r"\emptyset", "∅")}


def _set_tex(s_):
    if s_ in _SET_NAMES:
        return _SET_NAMES[s_][0]
    if isinstance(s_, sp.Union):
        return r" \cup ".join(_set_tex(a) for a in s_.args)
    if isinstance(s_, sp.Complement):
        return rf"{_set_tex(s_.args[0])} \setminus {_set_tex(s_.args[1])}"
    if isinstance(s_, sp.FiniteSet):
        return r"\left\{" + ", ".join(tex(a) for a in s_.args) + r"\right\}"
    return tex(s_)


_SET_CMDS = [
    ("card", r"cardinal(?:it[eé])?|card|nombre\s+d['’]\s*[eé]l[eé]ments|number\s+of\s+elements|size"),
    ("power", r"ensemble\s+des\s+parties|parties|power\s*set|powerset"),
    ("union", r"(?:r[eé]union|union)"),
    ("inter", r"intersection"),
]


def handle_sets(q, res):
    for key, pat in _SET_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        rest = m.group(1).strip()
        if key in ("union", "inter"):
            parts = split_top(rest, (" et ", " and ", ","))
            if len(parts) < 2 or any(_set_atom(p) is None for p in parts):
                return False
            sets = [_set_atom(p) for p in parts]
            value = sp.Union(*sets) if key == "union" else sp.Intersection(*sets)
            shown = (r" \cup " if key == "union" else r" \cap ").join(_set_tex(s_) for s_ in sets)
            return _set_result(value, shown, rest, res)
        A = _try_set(rest)
        if A is None:
            return False
        res.interpretation(_set_tex(A), rest)
        if key == "card":
            if isinstance(A, sp.FiniteSet):
                res.add(T("Cardinal"), item(latex=rf"\left|{_set_tex(A)}\right| = {len(A)}", text=str(len(A))),
                        primary=True)
            else:
                res.add(T("Cardinal"), note(T("Ensemble infini.")), primary=True)
            return True
        if not isinstance(A, sp.FiniteSet) or len(A) > 6:
            raise ParseError(T("L'ensemble des parties n'est calculé que pour un ensemble fini d'au plus 6 éléments."))
        import itertools
        subsets = [sp.FiniteSet(*c) for r_ in range(len(A) + 1) for c in itertools.combinations(sorted(A, key=str), r_)]
        res.add(T("Ensemble des parties"), item(latex=r"\left\{" + ", ".join(
            _set_tex(s_) for s_ in subsets) + r"\right\}",
            text="{" + ", ".join(_set_text(s_) for s_ in subsets) + "}"), primary=True)
        res.add(T("Cardinal"), item(latex=rf"2^{{{len(A)}}} = {2 ** len(A)}", text=str(2 ** len(A))))
        return True
    rel = re.match(r"^(.+?)\s*(⊂|⊆|⊄|⊊|⊃|⊇|∈|∉|\bsubset\s+of\b|\binclus\s+dans\b|\bin\b|\bdans\b)\s*(.+)$", q, re.I)
    if rel and re.search(r"[{\[\]ℝℤℕℚ∅]", rel.group(3)):
        B = _try_set(rel.group(3))
        op = rel.group(2).lower()
        if B is None:
            return False
        if op in ("∈", "∉", "in", "dans"):
            try:
                x = parse_math(rel.group(1))
            except Exception:
                return False
            if x.free_symbols or _set_atom(rel.group(1)) is not None:
                return False
            truth = bool(B.contains(x) == sp.true)
            if op == "∉":
                truth = not truth
            symbol = r"\notin" if op == "∉" else r"\in"
            res.interpretation(f"{tex(x)} {symbol} {_set_tex(B)}", q)
        else:
            A = _try_set(rel.group(1))
            if A is None:
                return False
            if op in ("⊃", "⊇"):
                A, B = B, A
            truth = bool(A.is_subset(B))
            if op == "⊊":
                truth = truth and A != B
            if op == "⊄":
                truth = not truth
            symbol = r"\not\subset" if op == "⊄" else r"\subsetneq" if op == "⊊" else r"\subseteq"
            res.interpretation(f"{_set_tex(A)} {symbol} {_set_tex(B)}", q)
        res.add(T("Résultat"), note(T("Vrai") if truth else T("Faux")), primary=True)
        return True
    if not re.search(r"[{\[\]ℝℤℕℚ∅]", q) and not (re.search(r"[∪∩∖]", q) and "(" in q):
        return False
    try:
        parsed = parse_set_expression(q, with_latex=True)
    except Exception:
        return False
    if parsed is None:
        return False
    return _set_result(parsed[0], parsed[1], q, res)


def _try_set(text):
    try:
        return parse_set_expression(text) or _set_atom(text)
    except Exception:
        return None


def _set_result(value, shown, text, res):
    res.interpretation(shown, text)
    res.add(T("Résultat"), item(latex=_set_tex(value), text=_set_text(value)), primary=True)
    if isinstance(value, sp.FiniteSet):
        res.add(T("Cardinal"), item(latex=str(len(value)), text=str(len(value))))
    elif value != S.EmptySet and isinstance(value, (sp.Interval, sp.Union)) and value.is_subset(S.Reals):
        rel = _interval_relational(value, Symbol("x"))
        if rel:
            rel.pop("caption", None)
            res.add(T("Forme relationnelle"), rel)
    return True


# ================================================================== regression

_REG_KIND = (r"lin[eé]aire|linear|quadratique|quadratic|exponentielle|exponential|"
             r"polynomiale?\s+de\s+degr[eé]\s+\d|polynomial\s+of\s+degree\s+\d|degree\s+\d|de\s+degr[eé]\s+\d")
_REGRESSION = (r"(?:(?:linear|quadratic|exponential|polynomial)\s+)?"
               r"(?:r[eé]gression|regression|ajustement|fit|least\s+squares|moindres\s+carr[eé]s|"
               r"droite\s+des\s+moindres\s+carr[eé]s|droite\s+de\s+r[eé]gression|regression\s+line|trend\s*line|"
               r"courbe\s+de\s+tendance)")
_PAIR = re.compile(r"[({\[]\s*(" + r"-?\d+(?:[.,]\d+)?(?:/\d+)?" + r")\s*[,;]\s*(" + r"-?\d+(?:[.,]\d+)?(?:/\d+)?"
                   + r")\s*[)}\]]")


def _regression_data(text):
    """'(1, 2), (2, 4)…' or 'x = [1, 2], y = [2, 4]' -> ([x…], [y…]) as exact numbers, or None."""
    m = re.search(r"\bx\s*[=:]\s*([\[{(][^\]})]*[\]})])\s*(?:,|;|\bet\b|\band\b)?\s*\by\s*[=:]\s*([\[{(][^\]})]*[\]})])", text)
    if m:
        xs, ys = _number_list(m.group(1)), _number_list(m.group(2))
        if xs is None or ys is None or len(xs) != len(ys):
            return None
    else:
        stripped = re.sub(r"^\s*[{\[]\s*|\s*[}\]]\s*$", "", text) if re.match(r"^\s*[{\[]\s*[({\[]", text) else text
        pairs = _PAIR.findall(stripped)
        if len(pairs) < 2 or _PAIR.sub("", stripped).strip(" ,;") != "":
            return None
        xs = [parse_math(a.replace(",", ".")) for a, _ in pairs]
        ys = [parse_math(b.replace(",", ".")) for _, b in pairs]
    exact = lambda v: sp.nsimplify(v, rational=True) if v.is_Float else v
    return [exact(v) for v in xs], [exact(v) for v in ys]


def handle_regression(q, res):
    m = _lead_cmd(q, _REGRESSION)
    if not m:
        return False
    head = q[:m.start(1)]
    mk = re.match(r"^\s*(?:" + _REG_KIND + r")\b", m.group(1), re.I)
    rest = m.group(1)[mk.end():] if mk else m.group(1)
    kind_text = (mk.group(0) if mk else re.match(r"^\s*(\w*)", head).group(1)).strip().lower()
    if kind_text.startswith(("r", "f", "a", "l", "m", "d", "c", "t")) and not kind_text.startswith(("lin", "quad")):
        kind_text = ""
    rest = re.sub(r"^\s*(?:de|des|of|for|pour|sur|on|avec|with)\s+(?:(?:les|the)\s+)?(?:points?|donn[eé]es|data)?\s*:?\s*",
                  "", rest, flags=re.I)
    data = _regression_data(rest)
    if data is None:
        raise ParseError(T("Donnez des points, par ex. « régression linéaire de (1, 2), (2, 3), (3, 5) »."))
    xs, ys = data
    n = len(xs)
    degree = 1
    md = re.search(r"\d", kind_text)
    if md:
        degree = int(md.group(0))
    elif kind_text.startswith("quadrat"):
        degree = 2
    expo = kind_text.startswith("expo")
    if n < (2 if expo else degree + 1):
        raise ParseError(T("Pas assez de points pour cet ajustement."))
    if len(set(xs)) < (2 if expo else degree + 1):
        raise ParseError(T("Les abscisses doivent être distinctes."))
    x = Symbol("x")
    dec = bool(re.search(r"\d[.]\d", rest))
    show = (lambda v: f"{float(v):g}" if dec and not v.is_integer else txt(v))
    shown_tex = (lambda v: f"{float(v):g}" if dec and not v.is_integer else tex(v))
    res.interpretation(r"\left\{" + ", ".join(rf"({shown_tex(a)},\, {shown_tex(b)})" for a, b in zip(xs, ys))
                       + r"\right\}", ", ".join(f"({show(a)}, {show(b)})" for a, b in zip(xs, ys)))
    if expo:
        if any(v <= 0 for v in ys):
            raise ParseError(T("L'ajustement exponentiel demande des ordonnées strictement positives."))
        import numpy as np
        X = np.array([float(v) for v in xs])
        Y = np.log(np.array([float(v) for v in ys]))
        b, lna = np.polyfit(X, Y, 1)
        a = math.exp(lna)
        model = sp.Float(a, 10) * sp.exp(sp.Float(b, 10) * x)
        res.add(T("Modèle"), item(latex=rf"y \approx {a:.6g}\, e^{{{b:.6g}\, x}}", text=f"y ≈ {a:.6g}·e^({b:.6g}·x)",
                                  caption=T("ajustement de ln y")), primary=True)
        fitted = [a * math.exp(b * float(v)) for v in xs]
    else:
        A = sp.Matrix([[v ** k for k in range(degree, -1, -1)] for v in xs])
        coeffs = (A.T * A).LUsolve(A.T * sp.Matrix(ys))
        model = sp.expand(sum(c * x ** (degree - k) for k, c in enumerate(coeffs)))
        decimal = any(v.q > 1000 for v in coeffs if v.is_Rational)
        shown = model.evalf(6) if decimal else model
        res.add(T("Droite de régression") if degree == 1 else T("Modèle"),
                item(latex=f"y = {tex(shown)}", text=f"y = {txt(shown)}",
                     caption=T("moindres carrés") if degree > 1 else None), primary=True)
        if not decimal and any(not c.is_integer for c in coeffs):
            res.add(T("Forme décimale"), item(latex=rf"y \approx {tex(model.evalf(8))}", text=f"y ≈ {txt(model.evalf(8))}"))
        fitted = [model.subs(x, v) for v in xs]
    mean_y = sum(ys) / n
    ss_tot = sum((v - mean_y) ** 2 for v in ys)
    ss_res = sum((v - f) ** 2 for v, f in zip(ys, fitted))
    stats = []
    if ss_tot != 0:
        r2 = 1 - ss_res / ss_tot
        if degree == 1 and not expo:
            mean_x = sum(xs) / n
            sxy = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys))
            sxx = sum((a - mean_x) ** 2 for a in xs)
            r = sp.nsimplify(sxy / sp.sqrt(sxx * ss_tot))
            stats.append(eq_item("r", sp.Float(float(r), 8) if dec else r, caption=T("coefficient de corrélation")))
        stats.append(eq_item("R^2", sp.nsimplify(r2) if not (expo or dec) else sp.Float(float(r2), 8),
                             caption=T("coefficient de détermination"), label="R²"))
    stats.append(item(latex=rf"n = {n}", text=f"n = {n}", caption=T("nombre de points")))
    res.add(T("Qualité de l'ajustement"), stats)
    lo, hi = float(min(xs)), float(max(xs))
    pad = 0.08 * (hi - lo) or 1
    import numpy as np
    grid = np.linspace(lo - pad, hi + pad, 200)
    curve = plotting.evaluate(x, model, grid)
    values = [float(v) for v in ys] + [float(v) for v in curve if np.isfinite(v)]
    ylo, yhi = min(values), max(values)
    ypad = 0.08 * (yhi - ylo) or 1
    res.pod(T("Tracé"), lambda: plotting.line_plot(
        x, [(r"y" if expo else f"y = {tex(model.evalf(4) if degree > 1 else model)}", model)], (lo - pad, hi + pad),
        points=[(float(a), float(b), "") for a, b in zip(xs, ys)], yrange=(ylo - ypad, yhi + ypad)), budget=4)
    res.pod(T("Résidus"), lambda: [item(latex=rf"({shown_tex(a)},\, {shown_tex(b)})\colon\; {float(b) - float(f):.6g}",
                                        text=f"({show(a)}, {show(b)}): {float(b) - float(f):.6g}")
                                   for a, b, f in zip(xs, ys, fitted)][:12], budget=2)
    return True


# ================================================================== dice

_DICE_WORDS = r"(?:dés|dice|die)\b"
_NUMBER_WORDS = {"un": 1, "une": 1, "one": 1, "a": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4,
                 "four": 4, "cinq": 5, "five": 5, "six": 6, "sept": 7, "seven": 7, "huit": 8, "eight": 8,
                 "neuf": 9, "nine": 9, "dix": 10, "ten": 10}


def _count(word):
    word = word.lower()
    return int(word) if word.isdigit() else _NUMBER_WORDS.get(word)


def _dice_distribution(n, k):
    """Number of ways to reach each sum with n dice of k faces."""
    ways = {0: 1}
    for _ in range(n):
        nxt = {}
        for s_, c in ways.items():
            for f in range(1, k + 1):
                nxt[s_ + f] = nxt.get(s_ + f, 0) + c
        ways = nxt
    return ways


def handle_dice(q, res):
    low = q.lower()
    w = r"(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|a|one|two|three|four|five|six|seven|eight|nine|ten)"
    # at least one six in n rolls
    m = re.search(r"(?:au\s+moins\s+un|at\s+least\s+one)\s+(\d|six|1|un|one)\s+(?:en|in|sur|with)\s+" + w +
                  r"\s+(?:lancers?|rolls?|jets?|throws?)", low)
    if m:
        n = _count(m.group(2))
        if not n or n > 1000:
            return False
        p = 1 - sp.Rational(5, 6) ** n
        res.interpretation(rf"P(\text{{{T('au moins un 6 en %(n)s lancers', n=n)}}})",
                           T("au moins un 6 en %(n)s lancers", n=n))
        res.add(T("Probabilité"), eq_item("P", p, label="P"), primary=True)
        res.add(T("Calcul"), item(latex=rf"1 - \left(\tfrac{{5}}{{6}}\right)^{{{n}}}", text=f"1 - (5/6)^{n}",
                                  caption=T("événement contraire : aucun 6")))
        return True
    m = re.search(r"\b(\d+)d(\d+)\b", low)
    if m:
        n, k = int(m.group(1)), int(m.group(2))
    else:
        m = re.search(w + r"\s+" + _DICE_WORDS + r"(?:\s+(?:à|a|de|with|of)\s+(\d+)\s+(?:faces|sides|c[oô]t[eé]s))?", low)
        m2 = re.search(r"\bun\s+dé(?![\w-])|\b(?:a|one)\s+die\b", low)
        if m:
            n, k = _count(m.group(1)), int(m.group(2) or 6)
        elif m2:
            n, k = 1, 6
        else:
            return False
    if not n or not (1 <= n <= 30) or not (2 <= k <= 100):
        return False
    ways = _dice_distribution(n, k)
    total = k ** n
    cond = (re.search(r"(?:[eé]gale?\s+[aà]|equal\s+to|equals|=|de|of|is|vaut|soit)\s*(\d+)\s*(?:\?|$)", low)
            or re.search(r"(?:obtenir|faire|avoir|get(?:ting)?|roll(?:ing)?|throw(?:ing)?)\s+(?:une\s+somme\s+de\s+|"
                         r"un\s+total\s+de\s+|a\s+(?:sum|total)\s+of\s+|an?\s+)?(\d+)\b(?!\s*(?:dés|dice|faces|sides))", low)
            or re.search(r"(?:somme|sum|total)\s+(?:de\s+|of\s+|is\s+|=\s*|[eé]gale?\s+[aà]\s+)?(\d+)\b"
                         r"(?!\s*(?:dés|dice|faces|sides|d\d))", low))
    cmp_ = re.search(r"(au\s+moins|at\s+least|≥|>=|plus\s+de|more\s+than|sup[eé]rieure?\s+[aà]|greater\s+than|>|"
                     r"au\s+plus|at\s+most|≤|<=|moins\s+de|less\s+than|inf[eé]rieure?\s+[aà]|<)\s*(\d+)", low)
    name = f"{n}d{k}"
    label = T("somme de %(n)s dés à %(k)s faces", n=n, k=k) if n > 1 else T("un dé à %(k)s faces", k=k)
    test = None
    if cmp_:
        op, v = cmp_.group(1), int(cmp_.group(2))
        if re.match(r"au\s+moins|at\s+least|≥|>=", op):
            test, sym = (lambda s_: s_ >= v), (r"\ge", "≥")
        elif re.match(r"plus\s+de|more\s+than|sup|greater|>", op):
            test, sym = (lambda s_: s_ > v), (">", ">")
        elif re.match(r"au\s+plus|at\s+most|≤|<=", op):
            test, sym = (lambda s_: s_ <= v), (r"\le", "≤")
        else:
            test, sym = (lambda s_: s_ < v), ("<", "<")
    elif cond:
        v = int(cond.group(1))
        test, sym = (lambda s_: s_ == v), ("=", "=")
    S_ = "S" if n > 1 else "X"
    if test:
        hits = sum(c for s_, c in ways.items() if test(s_))
        p = sp.Rational(hits, total)
        res.interpretation(rf"P({S_} {sym[0]} {v}),\quad \text{{{label}}}", f"P({S_} {sym[1]} {v}), {label}")
        res.add(T("Probabilité"), eq_item("P", p, label="P"), primary=True)
        res.add(T("Dénombrement"), item(latex=rf"\frac{{{hits}}}{{{total}}}",
                                       text=f"{hits}/{total}", caption=T("issues favorables / issues possibles")))
    else:
        res.interpretation(rf"\text{{{label}}}", label)
    mean = sp.Rational(n * (k + 1), 2)
    var = sp.Rational(n * (k * k - 1), 12)
    res.add(T("Loi de la somme") if n > 1 else T("Loi"), [
        item(latex=rf"{S_} \in \{{{n}, \ldots, {n * k}\}}", text=f"{S_} ∈ {{{n}, …, {n * k}}}"),
        eq_item(rf"E({S_})", mean, label=f"E({S_})"),
        eq_item(rf"V({S_})", var, label=f"V({S_})")], primary=not test)
    if n * k - n <= 120:
        ks = sorted(ways)
        ys = [ways[s_] / total for s_ in ks]
        lbl = rf"P({S_} = s)"
        res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "s", "aria": lbl,
                                             "xrange": [ks[0] - 0.5, ks[-1] + 0.5], "x": ks,
                                             "series": [{"label": lbl, "y": ys}], "yrange": [0, max(ys) * 1.1]}})
        if n <= 3 and len(ks) <= 19:
            res.add(T("Probabilités"), [item(latex=rf"P({S_} = {s_}) = {tex(sp.Rational(ways[s_], total))}",
                                             text=f"P({S_} = {s_}) = {sp.Rational(ways[s_], total)}") for s_ in ks])
    return True


# ================================================================== bases

_BASE_DIGITS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_BASE_WORDS = {"binaire": 2, "binary": 2, "bin": 2, "octal": 8, "oct": 8, "decimal": 10, "decimale": 10, "dec": 10,
               "hexadecimal": 16, "hexa": 16, "hex": 16}


def _base_spec(name):
    return (rf"(?:(?:la\s+|the\s+)?base\s*(?P<{name}n>\d{{1,2}})|(?P<{name}w>binaire|binary|bin|octal|oct|"
            rf"d[eé]cimale?|decimal|dec|hexad[eé]cimal|hexadecimal|hexa|hex))")


def _base_of(m, name):
    if m.group(name + "n"):
        return int(m.group(name + "n"))
    if m.group(name + "w"):
        return _BASE_WORDS[strip_accents(m.group(name + "w").lower())]
    return None


_BASES_FULL = re.compile(
    r"^(?:(?:convert(?:ir)?|[eé]crire|write|exprimer|express)\s+)?(?:(?:le\s+nombre|the\s+number)\s+)?"
    r"(?P<num>-?[0-9A-Za-z]+)(?:_(?P<sub>\d{1,2})|\s*\(\s*base\s*(?P<sub2>\d{1,2})\s*\))?"
    r"(?:\s+(?:(?:en|in|from|de)\s+)?" + _base_spec("src") + r")?"
    r"\s+(?:en|in|to|into|vers|->|→)\s+" + _base_spec("dst") + r"\s*$", re.I)
_BASES_VALUE = re.compile(r"^(?:(?:valeur\s+(?:de|d['’])\s*|value\s+of\s+))?(?P<num>-?[0-9A-Za-z]+)"
                          r"(?:_(?P<sub>\d{1,2})|\s*\(\s*base\s*(?P<sub2>\d{1,2})\s*\)|\s+base\s+(?P<sub3>\d{1,2}))\s*$", re.I)


def _to_base(n, b):
    if n == 0:
        return "0"
    sign, n = ("-", -n) if n < 0 else ("", n)
    out = []
    while n:
        n, r = divmod(n, b)
        out.append(_BASE_DIGITS[r])
    return sign + "".join(reversed(out))


def _from_base(text, b):
    t = text.upper()
    sign = -1 if t.startswith("-") else 1
    t = t.lstrip("-")
    if not t or any(c not in _BASE_DIGITS[:b] for c in t):
        raise ParseError(T("« %(n)s » n'est pas un nombre valide en base %(b)s.", n=text, b=b))
    return sign * int(t, b)


def handle_bases(q, res):
    m = _BASES_FULL.match(q.strip())
    if m:
        dst = _base_of(m, "dst")
        src = _base_of(m, "src") or int(m.group("sub") or m.group("sub2") or 0) or None
    else:
        m = _BASES_VALUE.match(q.strip())
        if not m:
            return False
        src, dst = int(m.group("sub") or m.group("sub2") or m.group("sub3")), 10
    num = m.group("num")
    prefix = re.match(r"^(-?)0([bxo])([0-9A-Fa-f]+)$", num)
    if prefix and src is None:
        src = {"b": 2, "x": 16, "o": 8}[prefix.group(2).lower()]
        num = prefix.group(1) + prefix.group(3)
    src = src or 10
    if not (2 <= src <= 36 and 2 <= dst <= 36):
        raise ParseError(T("Les bases vont de 2 à 36."))
    if src == 10 and not re.fullmatch(r"-?\d+", num):
        return False
    value = _from_base(num, src)
    if abs(value) > 10 ** 60:
        raise ParseError(T("Nombre trop grand."))
    out = _to_base(value, dst)
    res.interpretation(rf"{num.upper()}_{{{src}}} \;\to\; \text{{{T('base')}}}\ {dst}",
                       f"{num.upper()} ({T('base')} {src}) → {T('base')} {dst}")
    res.add(T("Résultat"), item(latex=rf"{out}_{{{dst}}}", text=f"{out} ({T('base')} {dst})"), primary=True)
    if 10 not in (src, dst):
        res.add(T("Valeur décimale"), item(latex=str(value), text=str(value)))
    others = [(2, T("binaire")), (8, T("octal")), (10, T("décimal")), (16, T("hexadécimal"))]
    res.add(T("Autres bases"), [item(latex=rf"{_to_base(value, b)}_{{{b}}}", text=_to_base(value, b), caption=label)
                                for b, label in others if b not in (src, dst)])
    if 0 < abs(value) < 10 ** 9:
        rows, n = [], abs(value)
        if src != 10:
            terms = [(d, len(num.lstrip("-")) - 1 - k) for k, d in enumerate(num.lstrip("-").upper())]
            res.add(T("Développement en base %(b)s", b=src), item(
                latex=" + ".join(rf"{int(d, 36)} \cdot {src}^{{{e}}}" for d, e in terms if d != "0") + f" = {abs(value)}",
                text=" + ".join(f"{int(d, 36)}·{src}^{e}" for d, e in terms if d != "0") + f" = {abs(value)}"))
        if dst != 10:
            while n and len(rows) < 40:
                qn, r = divmod(n, dst)
                digit = f" ({_BASE_DIGITS[r]})" if r >= 10 else ""
                rows.append(item(latex=rf"{n} = {qn} \times {dst} + {r}" + (rf"\quad({_BASE_DIGITS[r]})" if digit else ""),
                                 text=f"{n} = {qn} × {dst} + {r}{digit}"))
                n = qn
            rows.append(note(T("On lit les restes de bas en haut : %(out)s.", out=out.lstrip("-"))))
            res.add(T("Divisions successives"), rows)
    return True


# ================================================================== repeating decimals

_REPEATING = re.compile(
    r"^(?:(?:convert(?:ir)?|[eé]crire|write)\s+)?(?P<sign>-?)(?P<int>\d*)[.,](?P<frac>\d*)"
    r"(?:\((?P<per>\d+)\)|\[(?P<per2>\d+)\]|\\overline\{(?P<per3>\d+)\}|(?P<dots>\s*(?:\.\.\.|…)))"
    r"(?:\s+(?:en|in|to|as|sous\s+forme\s+de)\s+(?:une\s+|a\s+)?(?:fraction|rationnel|rational(?:\s+number)?))?\s*$", re.I)


def handle_repeating(q, res):
    m = _REPEATING.match(q.strip())
    if not m:
        return False
    whole, frac = m.group("int") or "0", m.group("frac")
    period = m.group("per") or m.group("per2") or m.group("per3")
    guessed = period is None
    if guessed:
        digits = frac
        if not digits:
            return False
        best = None
        if len(digits) == 1:
            best = (0, 1)
        for p in range(1, len(digits) // 2 + 1):
            for k in range(0, len(digits) - 2 * p + 1):
                tail = digits[k:]
                if all(tail[i] == tail[i - p] for i in range(p, len(tail))):
                    if best is None or (k + p, p) < (best[0] + best[1], best[1]):
                        best = (k, p)
                    break
        if best is None:
            raise ParseError(T("Période ambiguë : écrivez par exemple 0.1(6) ou 0.(16)."))
        k, p = best
        pre, period = digits[:k], digits[k:k + p]
    else:
        pre = frac
    k, p = len(pre), len(period)
    big = int(whole + pre + period)
    small = int(whole + pre)
    value = sp.Rational(big - small, 10 ** (k + p) - 10 ** k)
    if m.group("sign"):
        value = -value
    shown = rf"{m.group('sign')}{whole}.{pre}\overline{{{period}}}"
    shown_txt = f"{m.group('sign')}{whole}.{pre}({period})"
    res.interpretation(shown, shown_txt)
    res.add(T("Fraction"), item(latex=rf"{shown} = {tex(value)}", text=f"{shown_txt} = {value}"), primary=True)
    if guessed:
        res.add(T("Période"), note(T("Période lue : %(p)s (répété indéfiniment).", p=period)))
    a, b = 10 ** (k + p), 10 ** k
    lhs = rf"{a}x - {b}x" if b > 1 else rf"{a}x - x"
    res.add(T("Méthode"), [
        item(latex=rf"x = {shown}", text=f"x = {shown_txt}"),
        item(latex=rf"{lhs} = {big} - {small}", text=f"{a}x - {b if b > 1 else ''}x = {big} - {small}".replace(" - 1x", " - x")),
        item(latex=rf"x = \frac{{{big - small}}}{{{a - b}}} = {tex(abs(value))}",
             text=f"x = {big - small}/{a - b} = {abs(value)}")])
    if value.is_integer:
        res.add(T("Remarque"), note(T("Un développement décimal qui se termine par des 9 répétés est égal à un nombre décimal fini.")))
    return True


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
    "b": r"base|b",
}

# shape: (pattern, quantity -> (latex formula, sympy expression in the parameters))
_r, _a, _h, _L, _l, _b = sp.symbols("r a h L l b", positive=True)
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
}
_SHAPE_ORDER = ["equilateral", "hexagon", "rectangle", "square", "circle", "triangle", "sphere", "cube", "cylinder",
                "cone", "box", "pyramid"]
_QUANTITY_WORDS = [
    ("area", r"aire(?:\s+totale)?|surface|superficie|area|surface\s+area"),
    ("lateral", r"aire\s+lat[eé]rale|surface\s+lat[eé]rale|lateral\s+(?:surface\s+)?area"),
    ("perimeter", r"p[eé]rim[eè]tre|circonf[eé]rence|perimeter|circumference"),
    ("volume", r"volume"),
    ("diagonal", r"diagonale|diagonal"),
    ("height", r"hauteur|height"),
]
_QUANTITY_LABELS = {"area": (lambda: T("Aire"), "A"), "lateral": (lambda: T("Aire latérale"), "A_\\ell"),
                    "perimeter": (lambda: T("Périmètre"), "P"), "volume": (lambda: T("Volume"), "V"),
                    "diagonal": (lambda: T("Diagonale"), "D"), "height": (lambda: T("Hauteur"), "H")}
_SYMBOL_OF = {"r": _r, "a": _a, "h": _h, "L": _L, "l": _l, "b": _b}


def _geometry_params(text, names):
    """Values of the named parameters found in 'de rayon 3 cm et de hauteur 5'… -> ({name: value}, unit)."""
    vals, unit = {}, None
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
        m = re.search(rf"(?P<v1>{_NUM_RE})\s*{_UNIT_RE.replace('unit', 'u1')}\s*(?:par|by|x|×|\*)\s*(?P<v2>{_NUM_RE}){_UNIT_RE}"
                      rf"(?:\s*(?:par|by|x|×|\*)\s*(?P<v3>{_NUM_RE}))?", text)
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
    shape = next((s_ for s_ in _SHAPE_ORDER if re.match(rf"^(?:{_SHAPES[s_][0]})(?![A-Za-zÀ-ÿ])", rest)), None)
    if not shape:
        return False
    _, names, formulas = _SHAPES[shape]
    if qty not in formulas:
        if qty == "perimeter" and shape in ("triangle",):
            return False
        raise ParseError(T("Cette grandeur n'est pas disponible pour cette figure."))
    vals, unit = _geometry_params(rest, names)
    label, sym = _QUANTITY_LABELS[qty]
    formula = formulas[qty]
    res.interpretation(rf"\text{{{label()}}}\;(\text{{{rest}}})", f"{label()} : {rest}")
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
    exact = tex(value)
    approx = "" if value.is_Integer else rf" \approx {sp.N(value, 8)}"
    res.add(T("Résultat"), item(latex=f"{sym} = {exact}{approx}{unit_tex}",
                                text=f"{sym.replace(chr(92) + 'ell', 'ℓ')} = {value}{' ≈ ' + str(sp.N(value, 8)) if approx else ''}{unit_txt}"),
            primary=True)
    others = []
    for key, f in formulas.items():
        if key == qty:
            continue
        v = sp.nsimplify(f.subs(subs))
        lab, s2 = _QUANTITY_LABELS[key]
        pw = {"area": 2, "lateral": 2, "volume": 3}.get(key, 1)
        ut = (rf"\;\text{{{unit}}}" + (f"^{pw}" if pw > 1 else "")) if unit else ""
        others.append(item(latex=f"{s2} = {tex(v)}" + ("" if v.is_Integer else rf" \approx {sp.N(v, 6)}") + ut,
                           text=f"{s2.replace(chr(92) + 'ell', 'ℓ')} = {v}" + ("" if v.is_Integer else f" ≈ {sp.N(v, 6)}")
                           + ((f" {unit}" + {1: "", 2: "²", 3: "³"}[pw]) if unit else ""), caption=lab()))
    res.add(T("Autres grandeurs"), others)
    return True


# ================================================================== photons

_PHOTON = re.compile(
    r"^(?:(?:l['’]\s*)?[eé]nergie\s+(?:d['’]\s*un|du|of\s+an?|of\s+the)\s+photon|photon\s+energy|energy\s+of\s+(?:an?|the)\s+photon|"
    r"photon)\s*(?:de|of|at|à|a|with|avec|d['’]\s*une?|for)?\s*(?:(?:la\s+|une\s+|a\s+)?(?:longueur\s+d['’]\s*onde|wavelength|"
    r"fr[eé]quence|frequency)\s*)?(?:de|of|=|:)?\s*(?P<v>.+?)\s*\??$", re.I)
_PHOTON_EN = re.compile(r"^(?:the\s+)?energy\s+of\s+an?\s+(?P<v>.+?)\s+photon\s*\??$", re.I)
_BANDS = [(1e-11, lambda: T("rayons gamma")), (1e-8, lambda: T("rayons X")), (3.8e-7, lambda: T("ultraviolet")),
          (4.5e-7, lambda: T("lumière visible (violet)")), (4.95e-7, lambda: T("lumière visible (bleu)")),
          (5.7e-7, lambda: T("lumière visible (vert)")), (5.9e-7, lambda: T("lumière visible (jaune)")),
          (6.2e-7, lambda: T("lumière visible (orange)")), (7.5e-7, lambda: T("lumière visible (rouge)")),
          (1e-3, lambda: T("infrarouge")), (1.0, lambda: T("micro-ondes")), (float("inf"), lambda: T("ondes radio"))]


def handle_photon(q, res):
    m = _PHOTON.match(q.strip()) or _PHOTON_EN.match(q.strip())
    if not m:
        return False
    import sympy.physics.units as u
    from .units import parse_quantity
    try:
        qty = parse_quantity(m.group("v"))
    except ParseError:
        return False
    h, c, eV = u.planck, u.speed_of_light, u.electronvolt

    def pure(expr, unit):
        v = sp.simplify(u.convert_to(expr, unit) / unit)
        return v if not v.atoms(u.Quantity) else None

    lam = pure(qty, u.meter)
    if lam is None:
        f = pure(qty, u.hertz)
        if f is not None:
            lam = pure(c / (f * u.hertz), u.meter)
        else:
            e = pure(qty, u.joule)
            if e is None:
                return False
            lam = pure(h * c / (e * u.joule), u.meter)
    if lam is None or not lam.is_positive:
        raise ParseError(T("Donnez une longueur d'onde, une fréquence ou une énergie positive."))
    lam_m = float(lam)
    E_J = float(pure(h * c / (lam * u.meter), u.joule))
    E_eV = float(pure(h * c / (lam * u.meter), eV))
    f_Hz = float(pure(c / (lam * u.meter), u.hertz))
    res.interpretation(rf"\text{{{T('photon')} ({m.group('v')})}}", f"{T('photon')} ({m.group('v')})")
    el, et = sci(E_J, 6)
    vl, vt = sci(E_eV, 6)
    res.add(T("Énergie"), [item(latex=rf"E = \frac{{hc}}{{\lambda}} = {el}\;\text{{J}}", text=f"E = hc/λ = {et} J"),
                            item(latex=rf"E = {vl}\;\text{{eV}}", text=f"E = {vt} eV")], primary=True)
    ll, lt = sci(lam_m * 1e9, 6)
    fl, ft = sci(f_Hz, 6)
    res.add(T("Onde associée"), [item(latex=rf"\lambda = {ll}\;\text{{nm}}", text=f"λ = {lt} nm"),
                                 item(latex=rf"f = \frac{{c}}{{\lambda}} = {fl}\;\text{{Hz}}", text=f"f = c/λ = {ft} Hz")])
    band = next(name for limit, name in _BANDS if lam_m < limit)
    res.add(T("Domaine"), note(band()))
    return True


# ================================================================== dates

_MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
              "novembre", "décembre"]
_MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
              "november", "december"]
_DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTH_RE = "|".join(sorted({*_MONTHS_FR, *(strip_accents(m) for m in _MONTHS_FR), *_MONTHS_EN,
                             *(m[:3] for m in _MONTHS_EN), "sept"}, key=len, reverse=True))


def _today():
    import datetime as dt
    return dt.date.today()


def _date_long(d):
    if pick("fr", "en") == "fr":
        day = "1er" if d.day == 1 else str(d.day)
        return f"{_DAYS_FR[d.weekday()]} {day} {_MONTHS_FR[d.month - 1]} {d.year}"
    return f"{_DAYS_EN[d.weekday()]}, {_MONTHS_EN[d.month - 1].capitalize()} {d.day}, {d.year}"


def _month_index(word):
    w = strip_accents(word.lower())
    for names in (_MONTHS_FR, _MONTHS_EN):
        for k, n in enumerate(names):
            n = strip_accents(n)
            if w == n or (len(w) >= 3 and n.startswith(w)):
                return k + 1
    return None


def _parse_date(text, res, future=False):
    """'14 juillet 1789', 'July 14, 1789', '1789-07-14', '14/07/1789', "aujourd'hui", 'Noël'… -> date or None."""
    import datetime as dt
    t = strip_accents(text.lower().strip()).rstrip("?").strip()
    t = re.sub(r"^(?:le|la|the|du|au|on)\s+", "", t)
    t = re.sub(r"^(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|monday|tuesday|wednesday|thursday|friday|"
               r"saturday|sunday),?\s+", "", t)
    rel = {"aujourd'hui": 0, "aujourd’hui": 0, "today": 0, "maintenant": 0, "now": 0, "demain": 1, "tomorrow": 1,
           "hier": -1, "yesterday": -1, "apres-demain": 2, "avant-hier": -2}
    if t in rel:
        res.volatile = True
        return _today() + dt.timedelta(days=rel[t])
    named = {"noel": (12, 25), "christmas": (12, 25), "jour de l'an": (1, 1), "nouvel an": (1, 1),
             "new year": (1, 1), "new year's day": (1, 1), "14 juillet": (7, 14), "halloween": (10, 31),
             "saint-valentin": (2, 14), "la saint-valentin": (2, 14), "valentine's day": (2, 14)}
    year = None
    my = re.match(r"^(.+?)\s+(\d{3,4})$", t)
    if my and my.group(1) in named:
        t, year = my.group(1), int(my.group(2))
    if t in named:
        mo, da = named[t]
        res.volatile = res.volatile or year is None
        today = _today()
        y = year or today.year
        d = dt.date(y, mo, da)
        if year is None and future and d < today:
            d = dt.date(y + 1, mo, da)
        return d
    try:
        m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
        if m:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", t)
        if m:
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if a > 12 or (pick("fr", "en") == "fr" and b <= 12):
                return dt.date(y, b, a)
            return dt.date(y, a, b)
        m = re.fullmatch(rf"(\d{{1,2}})(?:er|re|st|nd|rd|th)?\s+(?:de\s+|of\s+)?({_MONTH_RE})\.?,?(?:\s+(\d{{1,4}}))?", t)
        if m:
            da, mo, y = int(m.group(1)), _month_index(m.group(2)), m.group(3)
        else:
            m = re.fullmatch(rf"({_MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?(?:\s+(\d{{1,4}}))?", t)
            if not m:
                return None
            mo, da, y = _month_index(m.group(1)), int(m.group(2)), m.group(3)
        if y is None:
            res.volatile = True
            today = _today()
            d = dt.date(today.year, mo, da)
            if future and d < today:
                d = dt.date(today.year + 1, mo, da)
            return d
        return dt.date(int(y), mo, da)
    except ValueError:
        raise ParseError(T("Date invalide : « %(d)s ».", d=text.strip()))


_SPAN_UNITS = {"jour": "days", "jours": "days", "day": "days", "days": "days", "semaine": "weeks", "semaines": "weeks",
               "week": "weeks", "weeks": "weeks", "mois": "months", "month": "months", "months": "months",
               "an": "years", "ans": "years", "annee": "years", "annees": "years", "year": "years", "years": "years"}


def _shift(d, n, unit):
    import calendar
    import datetime as dt
    if unit == "days":
        return d + dt.timedelta(days=n)
    if unit == "weeks":
        return d + dt.timedelta(weeks=n)
    months = n if unit == "months" else 12 * n
    y, mth = divmod(d.month - 1 + months, 12)
    y += d.year
    return dt.date(y, mth + 1, min(d.day, calendar.monthrange(y, mth + 1)[1]))


def _date_items(d, res):
    import calendar
    today = _today()
    out = [item(latex=rf"\text{{{T('jour de l’année')}}}\colon\; {d.timetuple().tm_yday}",
                text=f"{T('jour de l’année')} : {d.timetuple().tm_yday}"),
           item(latex=rf"\text{{{T('semaine ISO')}}}\colon\; {d.isocalendar()[1]}",
                text=f"{T('semaine ISO')} : {d.isocalendar()[1]}")]
    if calendar.isleap(d.year):
        out.append(note(T("%(y)s est une année bissextile.", y=d.year)))
    res.volatile = True
    delta = (d - today).days
    if delta:
        out.append(note(T("dans %(n)s jours", n=delta) if delta > 0 else T("il y a %(n)s jours", n=-delta)))
    return out


def handle_dates(q, res):
    low = strip_accents(q.lower().strip()).rstrip("?").strip()
    num = r"(\d+|un|une|a|one|deux|two|trois|three|dix|ten|cent|hundred)"
    units = r"(jours?|semaines?|mois|ans?|annees?|days?|weeks?|months?|years?)"
    m = (re.fullmatch(rf"(?:(?:quelle\s+(?:est\s+la\s+|sera\s+la\s+)?)?date\s+|(?:quel\s+jour\s+(?:serons-nous|sera-t-il|sera-t-on)\s+))?"
                      rf"dans\s+{num}\s+{units}", low)
         or re.fullmatch(rf"(?:(?:what\s+(?:is\s+the\s+|will\s+be\s+the\s+)?)?date\s+|what\s+day\s+(?:is\s+it|will\s+it\s+be)\s+)?"
                         rf"in\s+{num}\s+{units}", low)
         or re.fullmatch(rf"(?:date\s+)?{num}\s+{units}\s+(?:from\s+(?:now|today)|apres\s+aujourd'hui|a\s+partir\s+d'aujourd'hui)", low))
    back = re.fullmatch(rf"(?:date\s+|quel\s+jour\s+etions-nous\s+)?il\s+y\s+a\s+{num}\s+{units}|(?:date\s+)?{num}\s+{units}\s+ago", low)
    if m or back:
        g = (m or back).groups()
        g = [x for x in g if x]
        n_word, unit_word = g[0], g[1]
        n = _count(n_word) if not n_word.isdigit() else int(n_word)
        n = n if n is not None else {"cent": 100, "hundred": 100}.get(n_word)
        unit = _SPAN_UNITS.get(unit_word)
        if n is None or unit is None or n > 100000:
            return False
        res.volatile = True
        start = _today()
        d = _shift(start, -n if back else n, unit)
        span = f"{'-' if back else '+'}{n} " + {"days": T("jours"), "weeks": T("semaines"), "months": T("mois"),
                                                 "years": T("ans")}[unit]
        res.interpretation(rf"\text{{{_date_long(start)} {span}}}", f"{_date_long(start)} {span}")
        res.add(T("Date"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    m = (re.fullmatch(r"(?:quel\s+jour\s+(?:de\s+la\s+semaine\s+)?(?:etait|sera|est|tombe|tombait)(?:-t-il|-il)?|"
                      r"jour\s+de\s+la\s+semaine\s+(?:du|de)|quel\s+jour\s+de\s+la\s+semaine\s+pour)\s+(.+)", low)
         or re.fullmatch(r"(?:what\s+day\s+(?:of\s+the\s+week\s+)?(?:was|is|will\s+be|falls\s+on)|day\s+of\s+the\s+week\s+(?:for|of|on))"
                         r"\s+(.+?)(?:\s+(?:fall\s+on|be))?", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        res.interpretation(rf"\text{{{T('jour de la semaine')}}}\;({d.isoformat()})", f"{T('jour de la semaine')} ({d.isoformat()})")
        res.add(T("Résultat"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    m = (re.fullmatch(r"(?:(?:le\s+)?nombre\s+de\s+jours|combien\s+de\s+jours|(?:number\s+of\s+)?days|how\s+many\s+days)\s+"
                      r"(?:y\s+a-t-il\s+)?(?:entre|between|from|du|de)\s+(.+?)\s+(?:et|and|to|au|a|until|jusqu'au)\s+(.+)", low)
         or re.fullmatch(r"(?:combien\s+de\s+jours|how\s+many\s+days|days)\s+(?:(?:reste-t-il|left|remain|are\s+left)\s+)?"
                         r"(?:avant|jusqu'(?:a|au)|until|till|to|before)\s+(.+)", low))
    if m:
        if m.lastindex == 2:
            d1 = _parse_date(m.group(1), res)
            d2 = _parse_date(m.group(2), res)
        else:
            res.volatile = True
            d1, d2 = _today(), _parse_date(m.group(1), res, future=True)
        if d1 is None or d2 is None:
            return False
        days = (d2 - d1).days
        res.interpretation(rf"\text{{{_date_long(d1)} → {_date_long(d2)}}}", f"{_date_long(d1)} → {_date_long(d2)}")
        res.add(T("Durée"), item(latex=rf"{days}\;\text{{{T('jours')}}}", text=f"{days} {T('jours')}"), primary=True)
        w, r = divmod(abs(days), 7)
        wk = T("semaine") if w == 1 else T("semaines")
        dy = T("jour") if r == 1 else T("jours")
        res.add(T("Autres unités"), ([
            item(latex=rf"{w}\;\text{{{wk}}}" + (rf"\;{r}\;\text{{{dy}}}" if r else ""),
                 text=f"{w} {wk}" + (f" {r} {dy}" if r else ""))] if w else []) + [
            item(latex=rf"\approx {abs(days) / 365.2425:.4f}\;\text{{{T('ans')}}}", text=f"≈ {abs(days) / 365.2425:.4f} {T('ans')}"),
            item(latex=rf"{abs(days) * 24}\;\text{{h}}", text=f"{abs(days) * 24} h")])
        return True
    if re.fullmatch(r"(?:quelle\s+est\s+la\s+)?date\s+(?:d'aujourd'hui|du\s+jour)|(?:quel\s+jour\s+sommes-nous|"
                    r"on\s+est\s+quel\s+jour)(?:\s+aujourd'hui)?|(?:what\s+is\s+)?today'?s\s+date|what\s+day\s+is\s+(?:it\s+)?today|"
                    r"date\s+today|aujourd'hui|today", low):
        res.volatile = True
        d = _today()
        res.interpretation(rf"\text{{{T('date du jour')}}}", T("date du jour"))
        res.add(T("Date"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    return False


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
            ds = sp.simplify(d)
            d = ds if sp.count_ops(ds) <= sp.count_ops(d) else d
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


def number_pods(v, text, res, primary=None):
    shown = parse_display(text)
    res.interpretation(tex(shown), text)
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

    if different(v, shown) and not v.is_Float:
        res.pod(T("Résultat"), lambda: item(v), primary=primary is None)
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
    body = "; ".join(str(t) for t in terms[1:])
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


def _complex_pods(z, res):
    def alg():
        a, b = sp.re(z), sp.im(z)
        return item(sp.simplify(a) + sp.I * sp.simplify(b))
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
    res.pod(T("Forme polaire"), polar)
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
    ops = []
    ops.append(("dims", T("Dimensions"), lambda: note(f"{rows} × {cols}" + (T(" (matrice carrée)") if square else ""))))
    if square:
        ops += [
            ("det", T("Déterminant"), lambda: item(latex=rf"\det = {tex(sp.simplify(M.det()))}", text=txt(M.det()))),
            ("trace", T("Trace"), lambda: item(latex=rf"\operatorname{{tr}} = {tex(M.trace())}", text=txt(M.trace()))),
            ("inv", T("Inverse"), lambda: item(sp.simplify(M.inv())) if M.det() != 0 else
             note(T("La matrice n'est pas inversible (déterminant nul)."))),
            ("eigenvals", T("Valeurs propres"), lambda: _eigenvals(M)),
            ("eigenvects", T("Vecteurs propres"), lambda: _eigenvects(M)),
            ("charpoly", T("Polynôme caractéristique"), lambda: item(M.charpoly(Symbol("lambda")).as_expr())),
            ("diag", T("Diagonalisation"), lambda: _diag(M)),
        ]
    ops += [
        ("rank", T("Rang"), lambda: item(M.rank())),
        ("transpose", T("Transposée"), lambda: item(M.T)),
        ("rref", T("Forme échelonnée réduite"), lambda: item(M.rref()[0])),
        ("nullspace", T("Noyau"), lambda: [item(v) for v in M.nullspace()] or note(T("Noyau réduit au vecteur nul."))),
    ]
    ops += [(key, title, fn) for key, title, fn in _decompositions(M) if key == primary]
    if primary:
        ops.sort(key=lambda t: t[0] != primary)
    for key, title, fn in ops:
        pod = res.pod(title, fn, budget=4 if rows <= 4 else 2, primary=(key == primary))
        if key == "det" and rows <= 6:
            res.attach_steps(pod, lambda: st.det_steps(M))
        elif key == "inv" and rows <= 5:
            res.attach_steps(pod, lambda: st.inverse_steps(M))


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
            out.append(item(latex=rf"\lambda = {tex(val)} :\; {tex(v.T)}", text=f"λ = {val}: {list(v)}"))
    return out


def _diag(M):
    if any(_messy(v) for v in M.eigenvals()):
        return None
    if not M.is_diagonalizable():
        return note(T("La matrice n'est pas diagonalisable."))
    P, D = M.diagonalize()
    return item(latex=rf"P = {tex(P)},\quad D = {tex(D)},\quad M = P D P^{{-1}}", text=f"P = {P}, D = {D}")


# ------------------------------------------------------------------ equations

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
            sols = sp.solve(expr, x)
            if sols and not any(isinstance(s, sp.Piecewise) for s in sols):
                if reals:
                    sols = [s for s in sols if s.is_real is not False]
                sol_holder["real"] = [s for s in sols if s.is_real]
                real = [eq_item(x, s, caption=T("Réelle") if s.is_real else None) for s in sols if s.is_real]
                comp = [eq_item(x, s, caption=T("Complexe")) for s in sols if s.is_real is not True]
                out = real + comp
                if out:
                    return out
            ss = sp.solveset(expr, x, domain)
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
    out = []
    for fn in (sp.factor, sp.expand):
        r = fn(expr)
        if different(r, expr):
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
    free = set().union(*(e.free_symbols for e in exprs))
    if len(free) != 1:
        raise ParseError(T("Seules les inéquations à une variable sont prises en charge."))
    x = next(iter(free))

    def solve_ineq():
        if len(exprs) == 1:
            s = sp.solve_univariate_inequality(exprs[0], x, relational=False)
        else:
            s = sp.reduce_inequalities(exprs, x).as_set()
        return [item(latex=rf"{tex(x)} \in {tex(s)}", text=f"{x} ∈ {s}", caption=T("Intervalle")),
                _interval_relational(s, x)]

    res.pod(T("Solution"), solve_ineq, budget=8, primary=True)
    if len(exprs) == 1:
        e = exprs[0]
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(shown[0].lhs), e.lhs), (tex(shown[0].rhs), e.rhs)]))


# ------------------------------------------------------------------ solve command / generic

_SOLVE = (r"solve|r[eé]soudre|r[eé]sous|resolve|find\s+(?:the\s+)?(?:roots|zeros|solutions)\s+of|"
          r"roots?|zeros|racines|z[eé]ros|solutions")


def handle_solve(q, res):
    m = _cmd(q, _SOLVE)
    if not m:
        return False
    body, reals = m.group(1), False
    mr = re.match(r"^(.+?)\s+(?:over\s+the\s+reals|in\s+(?:the\s+)?reals|dans\s+r|sur\s+r|in\s+r|dans\s+ℝ|sur\s+ℝ|in\s+ℝ)$",
                  body, re.I)
    if mr:
        body, reals = mr.group(1), True
    if _interval_solve(body, res):
        return True
    vars_text = None
    mv = _FOR_VARS.match(body)
    if mv:
        body, vars_text = mv.group(1), mv.group(2)
    equation_pods(body, res, vars_text=vars_text, reals=reals)
    return True


def _interval_solve(text, res):
    """'sin x = 0 sur [0, 2pi]': the solutions in a closed interval, exact or numerical."""
    body, var_name, lo, hi = extract_range(text)
    if lo is None or not re.search(r"\[|\]", text):
        return False
    r = split_relation(body)
    if not r or r[1] not in ("=", "=="):
        return False
    expr = parse_math(r[0]) - parse_math(r[2])
    a, b = parse_math(lo), parse_math(hi)
    if not (a.is_real and b.is_real and a.is_number and b.is_number and a < b):
        raise ParseError(T("Intervalle invalide."))
    x = Symbol(var_name) if var_name else pick_var(expr)
    if expr.free_symbols - {x}:
        return False
    shown = make_relation(parse_display(r[0]), "=", parse_display(r[2]))
    res.interpretation(rf"{tex(shown)},\quad {tex(x)} \in \left[{tex(a)},\, {tex(b)}\right]",
                       f"{r[0]} = {r[2]}, {x} ∈ [{lo}, {hi}]")
    found = {}

    def solutions():
        ss = None
        try:
            with time_limit(5):
                ss = sp.solveset(expr, x, sp.Interval(a, b))
        except Exception:
            ss = None
        if isinstance(ss, sp.FiniteSet) and all(v.is_real for v in ss):
            vals = sorted(ss, key=lambda v: float(v))
            found["x"] = [float(v) for v in vals]
            return [eq_item(x, v) for v in vals][:24]
        if ss is S.EmptySet:
            found["x"] = []
            return note(T("Aucune solution sur cet intervalle."))
        roots = _roots_in_interval(expr, x, float(a), float(b))
        found["x"] = roots
        if not roots:
            return note(T("Aucune solution trouvée numériquement sur cet intervalle."))
        return [item(latex=rf"{tex(x)} \approx {v:.10g}", text=f"{x} ≈ {v:.10g}", caption=T("numérique"))
                for v in roots][:24]

    res.pod(T("Solutions sur l'intervalle"), solutions, budget=8, primary=True)
    if "x" in found:
        res.add(T("Nombre de solutions"), item(latex=str(len(found["x"])), text=str(len(found["x"]))))
    res.pod(T("Tracé"), lambda: plotting.line_plot(
        x, [(tex(shown.lhs - shown.rhs) if shown.rhs != 0 else tex(shown.lhs), expr)], (float(a), float(b)),
        points=[(v, 0.0, "") for v in found.get("x", [])]), budget=4)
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
    else:
        expression_pods(e, q, res)
    return True


HANDLERS = [
    handle_temperature,
    handle_constant,
    handle_logic,
    handle_sets,
    handle_repeating,
    handle_dates,
    handle_geometry,
    handle_photon,
    handle_multivariable,
    handle_multiple_integral,
    handle_multivariate_series,
    handle_fourier_series,
    handle_ode_system,
    handle_ode,
    handle_recurrence,
    handle_digits,
    handle_derivative,
    handle_integral,
    handle_limit,
    handle_sum,
    handle_series,
    handle_complex_forms,
    handle_curves,
    handle_plot,
    handle_modular,
    handle_integer_equation,
    handle_vectors,
    handle_regression,
    handle_dice,
    handle_statistics,
    handle_probability,
    handle_counting,
    handle_integral_transforms,
    handle_function_study,
    handle_matrix_command,
    handle_bases,
    handle_number_phrases,
    handle_number_extras,
    handle_algebra_commands,
    handle_transform,
    handle_solve,
    handle_units,
    handle_generic,
]

def examples_hint() -> str:
    return T("Essayez par exemple : « dérivée de x^2 sin x », « intégrale de 0 à 1 de x^2 dx », "
             "« résoudre x^2 - 5x + 6 = 0 », « 10 km en miles », « det [[1,2],[3,4]] ».")


def _ordinal(k) -> str:
    """1er, 2e… / 1st, 2nd…"""
    k = int(k)
    fr = "1er" if k == 1 else f"{k}e"
    suffix = "th" if 10 <= k % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(k % 10, "th")
    return pick(fr, f"{k}{suffix}")


_STEPS_WORDS = (r"(?:step[- ]by[- ]step|show(?:\s+the)?\s+steps|with\s+steps|steps?|"
                r"[eé]tapes?\s+par\s+[eé]tapes?|pas\s+[aà]\s+pas|avec\s+(?:les\s+)?[eé]tapes|[eé]tapes|"
                r"en\s+d[eé]tail|d[eé]taill?(?:e|é|ée|er|ez)?|explique(?:r|z)?|explain)")
_STEPS_PREFIX = re.compile(rf"^{_STEPS_WORDS}\s*[:,]?\s+(?:(?:la|le|les|l')\s*)?", re.I)
_STEPS_SUFFIX = re.compile(rf"\s*[,:(]?\s*{_STEPS_WORDS}\s*\)?$", re.I)


def split_steps_request(q: str):
    """'étapes dérivée de x^2' -> ('dérivée de x^2', True)."""
    new = _STEPS_PREFIX.sub("", q, count=1)
    new = _STEPS_SUFFIX.sub("", new, count=1)
    return new.strip(), new.strip() != q.strip()


def answer(query: str, lang: str = "fr") -> dict:
    """Pods for ``query``; titles, messages and steps in ``lang`` ("fr" or "en")."""
    from . import i18n

    with i18n.using(lang):
        return _answer(query)


_SUFFIX_CMDS = [
    (r"simplifi[eé]e?s?|sous\s+forme\s+simplifi[eé]e|simplified|in\s+simplest\s+form", "simplifier"),
    (r"factoris[eé]e?s?|factored|factori[sz]ed", "factoriser"),
    (r"d[eé]velopp[eé]e?s?|expanded", "développer"),
]


def _suffix_command(q):
    """'sqrt(8) simplifié' -> 'simplifier sqrt(8)'."""
    for pat, cmd in _SUFFIX_CMDS:
        m = re.match(rf"^(.+?)[\s,]+(?:{pat})\s*$", q, re.I)
        if m and not re.match(r"^\s*(?:simplif|factor|d[eé]velop|expand)", m.group(1), re.I):
            return f"{cmd} {m.group(1)}"
    return q


def _answer(query: str) -> dict:
    t0 = time.monotonic()
    q = clean_query(query or "")
    q, wants_steps = split_steps_request(q)
    q, numeric = split_numeric_request(q)
    q = clean_query(q)
    out = {"query": query, "pods": []}
    if wants_steps:
        out["show_steps"] = True
    if not q:
        out["error"] = T("Saisissez une requête.")
        return out
    res = Result()
    res.numeric = numeric
    q = _suffix_command(q)
    try:
        with time_limit(TOTAL_BUDGET):
            for handler in HANDLERS:
                if handler(q, res):
                    break
    except ParseError as exc:
        out["error"] = str(exc)
        out["hint"] = examples_hint()
    except Timeout:
        out["warning"] = T("Le calcul a été interrompu car il prenait trop de temps.")
    except RecursionError:
        out["error"] = T("Expression trop complexe.")
    except Exception as exc:  # pragma: no cover - last resort
        out["error"] = T("Erreur interne : %(e)s", e=type(exc).__name__)
        out["hint"] = examples_hint()
    out["pods"] = res.pods
    if res.volatile:
        out["volatile"] = True
    if res.timed_out:
        out["timed_out"] = res.timed_out
    if not out.get("error") and not out.get("warning") and \
            len([p for p in res.pods if p["title"] != T("Interprétation")]) == 0:
        out["error"] = T("Aucun résultat n'a pu être calculé pour cette requête.")
        out["hint"] = examples_hint()
    out["elapsed"] = round(time.monotonic() - t0, 3)
    return out
