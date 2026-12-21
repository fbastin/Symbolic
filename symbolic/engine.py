"""Query engine: a (French or English) query -> a list of result "pods".

``answer(query)`` is the single entry point. Each pod is a dict::

    {"title": str, "items": [{"latex", "text", "caption"?}], "plot": {...}?, "primary": bool}
"""

from __future__ import annotations

import functools
import math
import re
import signal
import threading
import time
from contextlib import contextmanager

import sympy as sp
from sympy import Derivative, Eq, Integral, Limit, Matrix, Product, S, Sum, Symbol, oo

from . import chemistry as chem
from .geography import handle_geography, handle_place_card
from . import plotting
from . import i18n
from . import steps as st
from .i18n import T, pick
from .numbers import english_words, french_words, roman
from .parsing import (ParseError, make_relation, parse_math, pick_var, preprocess, split_relation, split_top,
                      strip_accents)
from .units import (split_conversion, convert_temperature, find_constant, related_conversions, try_unit_conversion,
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


class _TextPrinter(sp.printing.str.StrPrinter):
    """Plain-text forms that read like the input syntax: ∫, lim, Σ, d/dx and e instead of SymPy constructors."""

    def _print_Exp1(self, e):
        return "e"

    def _print_EulerGamma(self, e):
        return "γ"

    def _print_factorial(self, e):
        a = e.args[0]
        return (self._print(a) if a.is_Symbol or (a.is_Integer and a >= 0) else f"({self._print(a)})") + "!"

    def _print_Limit(self, e):
        f, z, z0, d = e.args
        side = "" if str(d) == "+-" or not z0.is_finite else ("⁺" if str(d) == "+" else "⁻")
        body = self._print(f)
        return f"lim({self._print(z)}→{self._print(z0)}{side}) " + (f"({body})" if f.is_Add else body)

    def _print_Integral(self, e):
        out = self._print(e.function)
        if e.function.is_Add:
            out = f"({out})"
        for lim in e.limits:
            v = self._print(lim[0])
            out = (f"∫[{self._print(lim[1])}, {self._print(lim[2])}] " if len(lim) == 3 else "∫ ") + f"{out} d{v}"
        return out

    def _sum_like(self, e, sign):
        f = self._print(e.function)
        if e.function.is_Add:
            f = f"({f})"
        for v, a, b in e.limits:
            f = f"{sign}({self._print(v)}={self._print(a)}..{self._print(b)}) {f}"
        return f

    def _print_Sum(self, e):
        return self._sum_like(e, "Σ")

    def _print_Product(self, e):
        return self._sum_like(e, "Π")

    def _print_Derivative(self, e):
        out = []
        for v, n in e.variable_count:
            out.append(f"d/d{self._print(v)}" if n == 1 else f"d^{n}/d{self._print(v)}^{n}")
        return " ".join(out) + f" ({self._print(e.expr)})"


_TEXT_PRINTER = _TextPrinter({"order": None})


def colon() -> str:
    """« : » in French, ": " in English."""
    return pick(" : ", ": ")


def txt(e) -> str:
    if isinstance(e, str):
        return e
    if isinstance(e, sp.Equality):
        return f"{txt(e.lhs)} = {txt(e.rhs)}"
    if isinstance(e, sp.MatrixBase):
        return str(e.tolist()).replace("**", "^")
    if isinstance(e, (sp.Interval, sp.Union, sp.FiniteSet, sp.Complement)) or \
            (isinstance(e, sp.Basic) and e in _SET_NAMES):     # Union(Interval.open(-oo, -2), …) -> (-∞, -2) ∪ …
        return _set_text(e)
    try:
        out = _TEXT_PRINTER.doprint(e)
    except Exception:
        out = sp.sstr(e)
    return re.sub(r"(?<=- )1\*(?=[\w(])", "", out).replace("**", "^")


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
    m, exp = f"{f:.{digits - 1}e}".split("e")          # rounded first: 1e-5 is not 10 × 10^-6
    exp = int(exp)
    if -3 <= exp < 6:
        s, _ = num_str(v, digits)
        return s, s
    m = m.rstrip("0").rstrip(".")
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
    if getattr(rhs, "is_number", False) and rhs.has(sp.I) and sp.re(rhs).is_Rational and sp.im(rhs).is_Rational:
        with_approx = False                     # 1 - 2i: nothing to approximate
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
    r"^(?:what\s+is(?:\s+the(?=\s+(?:limit|derivative|integral|sum|value|area|volume|mean|average)\b))?|what's|"
    r"(?:the\s+)?exact\s+values?\s+of|(?:la\s+|les\s+)?valeurs?\s+exactes?\s+de|compute|calculate|evaluate|find|give\s+me|"
    r"calcul(?:e|er|ez)|[eé]valu(?:e|er|ez)|combien\s+(?:font|fait|vaut)|que\s+vaut|"
    r"quelle\s+est\s+la\s+valeur\s+de|quel\s+est|quelle\s+est|donne(?:-moi)?|trouve(?:r)?|cherche(?:r)?|"
    r"[eé]cri(?:re|s|vez)|write|convert(?:ir|is|issez)?)\s+",
    re.I)

OF = r"(?:\s+(?:of|de|du|des|of\s+the)\b|\s*d['’]|\s*:)?\s*"


_PURE_TUPLE = re.compile(r"\s*-?\d+(?:,-?\d+)+\s*")
# a function of one argument just before « ( »: its « 0,5 » is a decimal number
_UNARY_BEFORE = (r"\b(?:sin|cos|tan|cot|sec|csc|sinh|cosh|tanh|asin|acos|atan|arcsin|arccos|arctan|sh|ch|th|exp|ln|log|log10|log2|"
                 r"sqrt|cbrt|erf|erfc|gamma|zeta|digamma|abs|floor|ceil|ceiling|LambertW|lambertw)\s*\(\s*$")


def _enclosing_group(q, pos):
    """Content of the innermost (…), […] or {…} around ``pos``, or None at top level."""
    depth, start = 0, None
    for i in range(pos - 1, -1, -1):
        c = q[i]
        if c in ")]}":
            depth += 1
        elif c in "([{":
            if depth == 0:
                start = i + 1
                break
            depth -= 1
    if start is None:
        return None
    depth = 0
    for j in range(start, len(q)):
        c = q[j]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return q[start:j]
            depth -= 1
    return q[start:]


def normalize_numbers(q: str) -> str:
    """French number formats: « 1 000 000 » -> 1000000 (groups of three digits); in French, « 3,5 » -> 3.5 when
    the comma stands alone between two digits, outside numeric tuples such as (1,2), pgcd(12,18) or [[1,2],[3,4]]
    and runs such as 3,1,4,1; « 30 degrés » -> 30° (not before Celsius or Fahrenheit)."""
    q = re.sub(r"(?<![\w.,])\d{1,3}(?: \d{3})+(?![\d])(?!\s*[,.]\d{3}\b)", lambda m: m.group(0).replace(" ", ""), q)
    if i18n.get_lang() == "fr":
        out, last = [], 0
        for m in re.finditer(r"(?<![\d.])(?<!\d,)\d+(,)\d+(?!\d|,\d)", q):
            group = _enclosing_group(q, m.start())
            if group is not None and _PURE_TUPLE.fullmatch(group) and not (
                    re.fullmatch(r"\s*\d+,\d+\s*", group) and re.search(_UNARY_BEFORE, q[:m.start()])):
                continue
            out.append(q[last:m.start(1)] + ".")
            last = m.end(1)
        q = "".join(out) + q[last:]
    q = re.sub(r"(\d(?:[.,]\d+)?)\s*(?:degr[eé]s?|degrees?)(?![A-Za-zÀ-ÿ])(?!\s*(?:celsius|fahrenheit|[CF](?![A-Za-z])|de\s+libert|of\s+freedom))",
               r"\1°", q, flags=re.I)
    return q


def clean_query(q: str) -> str:
    q = q.strip().replace("’", "'").replace("œ", "oe").replace("Œ", "Oe").replace("æ", "ae").replace("Æ", "Ae")
    q = re.sub(r"\s+", " ", q)
    q = normalize_numbers(q)
    if not re.search(r"\d\s*(?:\.\.\.|…)$", q):
        q = re.sub(r"[?.!]+$", lambda m: "" if "!" not in m.group(0) else m.group(0), q).strip()
    prev = None
    while prev != q:
        prev = q
        q = _FILLER.sub("", q).strip()
    # « 17 fois 23 », « 12 plus 5 », « 100 divisé par 8 »: words between numbers
    q = re.sub(r"^(?:combien\s+(?:font|fait|vaut|valent)|que\s+vaut|how\s+much\s+is)\s+", "", q, flags=re.I)
    for words, op in ((r"fois|times|multipli[eé]\s+par|multiplied\s+by", "*"), (r"divis[eé]\s+par|divided\s+by|over", "/"),
                      (r"plus", "+"), (r"moins|minus", "-")):
        q = re.sub(rf"(?<=[\d)])\s+(?:{words})\s+(?=[\d(-])", f" {op} ", q, flags=re.I)
    # « l'infini », « moins l'infini » -> oo, -oo (bounds, limits, sums)
    q = re.sub(r"(?:moins|minus|-)\s*l'\s*infini|(?:minus|negative)\s+infinity", "-oo", q, flags=re.I)
    q = re.sub(r"(?:plus\s+|\+\s*)?l'\s*infini|(?:plus|positive)\s+infinity", "oo", q, flags=re.I)
    # log base 2 de 64 -> log_2(64)
    q = re.sub(r"\blog(?:arithme)?\s+(?:en\s+)?base\s+(\d+|e)\s+(?:de\s+|of\s+|d'\s*)?(\d+(?:\.\d+)?|\([^()]*\)|[a-z])",
               r"log_\1(\2)", q, flags=re.I)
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
    vs = tex(value) if value.is_Integer else num_str(value, 8)[0]          # 98.6 °F, not 493/5 °F
    res.interpretation(rf"{vs}{sym[src]} \;\to\; {sym[dst].lstrip('^').lstrip(chr(92)+',')}",
                       f"{vs} {txts[src]} → {txts[dst]}")

    def fmt(kind):
        s, exact = num_str(results[kind], 8)
        rel = "" if exact else r"\approx "
        return item(latex=f"{rel}{s}{sym[kind]}", text=f"{'' if exact else '≈ '}{s} {txts[kind]}")

    res.add(T("Résultat"), [fmt(dst)], primary=True)
    res.add(T("Autres unités"), [fmt(k) for k in "CFK" if k not in (src, dst)])
    return True


_SYM_TEXT = [(r"\\text\{([^{}]*)\}", r"\1"), (r"\\varepsilon", "ε"), (r"\\varphi", "φ"), (r"\\gamma", "γ"), (r"\\zeta", "ζ"),
             (r"\\sigma", "σ"), (r"\\hbar", "ħ"), (r"\\rho", "ρ"), (r"\\mu", "μ"), (r"\\oplus", "⊕"), (r"\\odot", "☉"),
             (r"\\infty", "∞"), (r"_\{([^{}]*)\}", r"_\1")]


def _sym_text(latex):
    """Plain-text form of a constant's LaTeX symbol: \\varepsilon_0 -> ε_0."""
    for a, b in _SYM_TEXT:
        latex = re.sub(a, b, latex)
    return latex


def handle_constant(q, res):
    c = find_constant(q)
    if not c:
        return False
    name, quantity, symbol, si = c
    value = sp.physics.units.convert_to(quantity, si)
    res.interpretation(rf"\text{{{name}}}\;({symbol})", name)
    ratio = sp.simplify(value / si)
    sl, st = sci(ratio, 12)
    res.add(T("Valeur"), item(latex=f"{symbol} = {sl}\\;{unit_label(si)}", text=f"{_sym_text(symbol)} = {st} {unit_text(si)}"),
            primary=True)
    conv = sp.physics.units.convert_to(
        quantity, [sp.physics.units.meter, sp.physics.units.kg, sp.physics.units.second, sp.physics.units.ampere,
                   sp.physics.units.kelvin, sp.physics.units.mol])
    coeff, base = conv.as_independent(*conv.atoms(sp.physics.units.Quantity), as_Add=False)   # π stays in the number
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
    raw = split_conversion(q)
    coeff = source.as_coeff_Mul()[0]
    if raw and (coeff == 1 or str(coeff) not in raw[0]):        # 1 cal = 523/125 J, 1 To = 10^12 o: as written
        # 1 cal -> J would read "523/125 J"; 2.5 jours -> "2.50000 j": show the quantity as written
        res.interpretation(rf"\text{{{raw[0]}}} \;\to\; {tl}", f"{raw[0]} → {tt}")
    else:
        res.interpretation(rf"{unit_label(source)} \;\to\; {tl}", f"{unit_text(source)} → {tt}")
    s, exact = num_str(ratio, 10)
    items = [item(latex=f"{'' if exact else chr(92) + 'approx '}{s}\\;{tl}", text=f"{'' if exact else '≈ '}{s} {tt}")]
    if ratio.is_Rational and ratio.q != 1 and ratio.q < 10**6:
        items.append(item(latex=f"{tex(ratio)}\\;{tl}", text=f"{ratio} {tt}", caption=T("Valeur exacte")))
    res.add(T("Résultat"), items, primary=True)

    def others():
        excluded = [target, source.as_coeff_Mul()[1]]
        amount = re.match(r"\s*(\d+(?:\.\d+)?)\s*[^\d\s.]", raw[0]) if raw else None
        if amount and float(amount.group(1)) != 0:                 # 1 acre: not "1 acres" again
            excluded.append(source / sp.Rational(amount.group(1)))
        out, si = related_conversions(source, exclude=tuple(excluded))
        rows = [item(latex=f"{sci(r, 8)[0]}\\;{unit_label(unit)}", text=f"{sci(r, 8)[1]} {unit_text(unit)}")
                for r, unit in out]
        coeff, units_part = si.as_coeff_Mul()
        rows.append(item(latex=f"{sci(coeff, 8)[0]}\\;{unit_label(units_part)}",
                         text=f"{sci(coeff, 8)[1]} {unit_text(units_part)}", caption=T("Unités SI de base")))
        seen, unique = {items[0]["text"].lstrip("≈ ")}, []
        for row in rows:                                           # 1000 kg listed, then again as SI base units
            if row["text"] not in seen:
                seen.add(row["text"])
                unique.append(row)
        return unique

    res.pod(T("Autres conversions"), others)
    return True


# ------------------------------------------------------------------ ODE

_ODE_TRIGGER = re.compile(r"(?<![A-Za-z_])[yf]\s*'|\bdy\s*/\s*d[xt]|\bd\^?2\s*y\s*/\s*d[xt]\^?2")


def _expanded_solution(sol):
    """y = (C1 + C2 e^x) e^x  ->  y = C1 e^x + C2 e^(2x), when that reads better."""
    if not isinstance(sol, Eq):
        return sol
    rhs = sol.rhs
    try:
        alt = sp.expand(rhs)
    except Exception:
        return sol
    consts = [c for c in rhs.free_symbols if re.fullmatch(r"C\d+", c.name)]
    if alt != rhs and alt.is_Add and len(alt.args) <= 6 and consts and \
            all(sum(1 for c in consts if t.has(c)) <= 1 for t in alt.args) and sp.count_ops(alt) <= sp.count_ops(rhs) + 4:
        return Eq(sol.lhs, alt)
    return sol


def handle_ode(q, res):
    if not _ODE_TRIGGER.search(q):
        return False
    m = _cmd(q, r"solve|r[eé]soudre|r[eé]sous|dsolve|integrate")
    body = m.group(1) if m else q
    body = re.sub(r"^(?:l['’]\s*)?(?:[eé]quation\s+(?:diff[eé]rentielle\s+)?(?:logistique|de\s+[A-Z][a-z]+|lin[eé]aire)?|"
                  r"(?:the\s+)?(?:logistic|differential)\s+equation|ode|edo)\s*:?\s*", "", body, flags=re.I)
    body, _, range_lo, range_hi = extract_range(body)
    xrange_ = (parse_math(range_lo), parse_math(range_hi)) if range_lo else None
    parts = split_top(body, (",", ";", " and ", " et "))
    fname = "f" if re.search(r"(?<![A-Za-z_])f\s*'", body) else "y"
    indep = "t" if (re.search(r"\bt\b|\bd[a-z]\s*/\s*dt\b", body) and not re.search(r"\bx\b|/\s*dx\b", body)) else "x"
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
        s = re.sub(rf"(?<![A-Za-z_]){fname}\s*\(", f"{fname}*(", s)           # y(1 - y) is a product
        s = re.sub(rf"(?<![A-Za-z_]){fname}(?![A-Za-z_0-9])", f"{fname}fun", s)
        return s

    def as_function(e):
        """« 2xy » : the y glued to x is read as a plain symbol, but it is the unknown function."""
        return e.subs({s_: Y(x) for s_ in e.free_symbols if s_.name == fname})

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
        eqs.append(Eq(as_function(lhs), as_function(rhs)))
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

    def found():
        """The step-by-step solution, computed once (None when no method applies)."""
        if "found" not in sol_holder:
            sol_holder["found"] = None          # an interrupted attempt is not retried
            try:
                sol_holder["found"] = st.ode_solve(eq, Y, x, ics)
            except Exception:
                pass
        return sol_holder["found"]

    def solve_ode():
        sols = None
        try:
            with time_limit(6):
                sol = sp.dsolve(eq, Y(x), ics=ics or None)
            sols = list(dict.fromkeys(_expanded_solution(s) for s in (sol if isinstance(sol, list) else [sol])))
        except Exception:                       # NotImplementedError, and SymPy's own bugs (Riccati: TypeError)
            pass
        except Timeout:                         # dsolve's share is spent: the steps' own method may still succeed
            pass
        caption = None
        general = lambda e: any(re.fullmatch(r"C\d+", c.name) for c in e.free_symbols)   # noqa: E731
        if sols is None or (not eq.has(sp.I) and any(s.has(sp.I) for s in sols)) or \
                (not ics and not any(general(s) for s in sols)):         # a particular solution only (Riccati)
            mine = found() and st.ode_equations(found(), Y, x, ics)
            if mine:
                sols, caption = mine, found().caption
        if not sols:
            raise NotImplementedError
        sol_holder["sols"] = sols
        return [item(s, caption=caption) for s in sols]

    def steps_tree():
        f = found()
        return f.steps if f else None

    solved = None
    if not res.numeric:
        solved = res.pod(T("Solution") if ics else T("Solution générale"), solve_ode, budget=10, primary=True)
        res.attach_steps(solved, steps_tree, budget=8)
    if ics and (res.numeric or solved is None):
        try:
            with time_limit(8):
                _ode_numeric_pods(eq, Y, x, ics, xrange_, res, primary=True)
        except (Timeout, ParseError, ValueError, TypeError, ArithmeticError):
            pass

    def kind():
        order = sp.ode_order(eq.lhs - eq.rhs, Y(x))
        mine = sol_holder.get("found")
        if mine and mine.label:                 # the method the steps use (classify_ode may be slow)
            return [note(T("Équation différentielle d'ordre %(n)s", n=order)), note(mine.label)]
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
            "1st_rational_riccati": T("Équation de Riccati"),
            "Liouville": T("Équation de Liouville"),
            "2nd_power_series_ordinary": T("Linéaire du second ordre (séries entières)"),
        }
        preferred = ["nth_linear_constant_coeff_homogeneous", "nth_linear_constant_coeff_undetermined_coefficients",
                     "nth_linear_constant_coeff_variation_of_parameters", "1st_linear", "separable", "Bernoulli",
                     "Riccati_special_minus2", "1st_rational_riccati", "1st_homogeneous_coeff_best", "1st_exact", "Liouville", "2nd_power_series_ordinary"]
        named = [labels[h] for h in preferred if h in hints]
        out = [note(T("Équation différentielle d'ordre %(n)s", n=order))]
        if named:
            out.append(note(named[0]))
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
        if f.has(sp.Abs, sp.sign):          # |x|' = sign(x) for a real variable
            xr = Symbol(x.name, real=True)
            d = sp.diff(f.subs(x, xr), xr, n).subs(xr, x)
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


_INTEG = (r"(?:definite\s+|indefinite\s+)?(?:integrate|integral|int[eé]grale(?:\s+(?:d[eé]finie|ind[eé]finie))?|"
          r"int[eé]grer|int[eé]gre|primitive|antiderivative|anti-derivative|∫)")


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


def handle_sum(q, res):
    m = re.match(r"^(?P<k>sum|Σ|∑|product|Π|∏)_\{?(?P<v>[a-z])\s*=\s*(?P<a>[^}^]+)\}?\^\{?(?P<b>[^}\s]+)\}?\s*(?P<e>.+)$",
                 q, re.I)
    if not m:
        m = re.match(rf"^(?P<k>{_SUM})\s*(?:of|de|des|du)?\s*(?P<e>.+?)\s*(?:,|\bfor\b|\bpour\b|\bfrom\b)?\s*\b(?P<v>[a-z])\s*"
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
        if r.has(Product) and is_prod and b == oo:      # an infinite product: the limit of the partial products
            N = Symbol("N", integer=True, positive=True)
            partial = sp.simplify(Product(body, (k, a, N)).doit())
            if not partial.has(Product):
                r = sp.limit(partial, N, oo)
                if r.has(sp.Limit) or r.has(sp.AccumBounds):
                    return None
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


_SERIES = (r"(?:(?:taylor|maclaurin|laurent|power)\s+(?:series|expansion|polynomial)(?:\s+expansion)?|taylor|maclaurin|"
           r"polyn[oô]me\s+de\s+(?:taylor|maclaurin)|"
           r"series(?:\s+expansion)?|s[eé]rie(?:\s+de\s+(?:taylor|maclaurin|laurent))?|"
           r"d[eé]veloppement\s+(?:limit[eé]|en\s+s[eé]rie(?:\s+enti[eè]re)?|de\s+taylor)|dl)")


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
        c = sp.nsimplify(sp.simplify(sh.coeff(h, k)))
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
        if x0.is_finite and x0 != 0:
            shifted = _shifted_series_item(f, x, x0, order)
            if shifted is not None:
                return shifted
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
         r"(?:\s+(?:the\s+)?(?:graph|curve|function|region|la\s+courbe(?:\s+repr[eé]sentative)?|le\s+graphe|la\s+fonction|la\s+r[eé]gion))?")


_3D = r"\s+(?:en|in)\s+3\s*-?d\b|\s+3\s*-?d\b|\s+en\s+trois\s+dimensions|\s+in\s+three\s+dimensions"


def handle_plot(q, res):
    m3 = _lead_cmd(q, r"plot\s*3d|plot\s+3-?d|3-?d\s+plot|surface(?:\s+3d)?|trac[eé]r?\s+(?:en\s+)?3d|graphe?\s+3d")
    m = m3 or _cmd(q, _PLOT)
    if not m:
        return False
    if not m3 and re.match(r"^\s*trace\b", q, re.I) and re.search(r"[\[{]\s*[\[{]", m.group(1)):
        return False  # « trace de [[1,2],[3,4]] » : la trace d'une matrice
    text, n3 = re.subn(_3D, "", m.group(1), flags=re.I)
    want3d = bool(m3) or n3 > 0
    text = re.sub(r"^z\s*=\s*", "", text.strip())
    rest, var_name, lo, hi = extract_range(text)
    parts = split_top(rest, (",", " and ", " et ", ";"))
    rels = [split_relation(p) for p in parts]
    if rels and all(r and r[1] in ("<", ">", "<=", ">=") for r in rels):
        # « tracer y > x^2 »: the region of the plane where the inequalities hold, as g > 0
        gs = []
        for r in rels:
            lhs, rhs = parse_math(r[0]), parse_math(r[2])
            gs.append((tex(make_relation(parse_display(r[0]), r[1], parse_display(r[2]))), lhs - rhs if r[1] in (">", ">=") else rhs - lhs))
        free = set().union(*(g.free_symbols for _, g in gs))
        if len(free) == 2 and not want3d:
            xs, ys = sorted(free, key=lambda s_: (_VAR_ORDER.index(s_.name) if s_.name in _VAR_ORDER else 99, s_.name))
            res.interpretation(r",\quad ".join(lbl for lbl, _ in gs), rest)
            win = _implicit_window(gs, xs, ys, lo, hi)
            res.pod(T("Région"), lambda: plotting.grid_plot(xs, ys, gs, "region", win, win), budget=8, primary=True)
            return True
    if any(r and r[1] in ("=", "==") for r in rels):
        exprs = []
        for p, r in zip(parts, rels):
            if r:
                exprs.append((tex(make_relation(parse_math(r[0]), "=", parse_math(r[2]))),
                              parse_math(r[0]) - parse_math(r[2])))
            else:
                exprs.append((tex(parse_math(p)), parse_math(p)))
        free = set().union(*(e.free_symbols for _, e in exprs))
        explicit = all(r and r[1] in ("=", "==") and re.fullmatch(r"y|[fgh]\(x\)", r[0].strip())
                       and Symbol("y") not in parse_math(r[2]).free_symbols for r in rels)
        if len(free) == 2 and not explicit:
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


def _simplify(e):
    """sp.simplify, but a rational function is cancelled even when the count of operations ties."""
    exact = _atan_sum_exact(e) if isinstance(e, sp.Basic) else None
    if exact:
        return exact[0]
    r = sp.simplify(e)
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


_DIGITS = re.compile(r"^(?:N\s*\(\s*(?P<e1>.+?)\s*,\s*(?P<n1>\d+)\s*\)|(?P<e2>.+?)\s+(?:to|with|à|avec|en)\s+(?P<n2>\d+)\s+"
                     r"(?:digits|significant\s+digits|decimals|decimal\s+places|d[eé]cimales|chiffres(?:\s+significatifs)?))$",
                     re.I)


def _fixed_decimals(e, n):
    """``e`` rounded to ``n`` digits after the decimal point (half up), whatever its size."""
    from decimal import Decimal, localcontext, ROUND_HALF_UP
    v = sp.N(e, 30)
    if not v.is_real:
        return item(sp.N(e, n + 1))
    lead = int(sp.floor(sp.log(abs(v), 10))) + 1 if v != 0 else 0
    digits = n + max(lead, 0) + 15
    with localcontext() as ctx:
        ctx.prec = digits + 5
        d = Decimal(str(sp.N(e, digits))).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP)
    out = format(d, "f")
    return item(latex=out, text=out)


def handle_digits(q, res):
    m = _DIGITS.match(q)
    if not m:
        return False
    body = m.group("e1") or m.group("e2")
    body = re.sub(r"^(?:la\s+)?(?:racine\s+(?:carr[eé]e\s+)?(?:de\s+|d['’]\s*)|square\s+root\s+of\s+)(.+)$", r"sqrt(\1)", body, flags=re.I)
    body = re.sub(r"^(?:la\s+)?(?:racine\s+cubique\s+(?:de\s+|d['’]\s*)|cube\s+root\s+of\s+)(.+)$", r"cbrt(\1)", body, flags=re.I)
    body = re.sub(r"^(?:le\s+)?(?:nombre\s+d['’]\s*or|golden\s+ratio)$", "GoldenRatio", body, flags=re.I)
    n = min(int(m.group("n1") or m.group("n2")), 5000)
    e = parse_math(body)
    decimals = bool(re.search(r"d[eé]cimales|decimals|decimal\s+places", q, re.I))
    if decimals:
        res.interpretation(tex(parse_display(body)) + T(r"\;\text{ avec %(n)s décimales}", n=n),
                           T("%(e)s, avec %(n)s décimales", e=body, n=n))
        res.pod(T("Approximation à %(n)s décimales", n=n), lambda: _fixed_decimals(e, n), budget=10, primary=True)
        return True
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
        (r"^(?:est[- ]ce\s+que\s+)(.+?)\s+est\s+(?:un\s+(?:nombre\s+)?)?premier$", "prime"),
        (r"^(\d[\d\s^*+-]*?)\s+est\s+(?:un\s+(?:nombre\s+)?)?premier$", "prime"),
        (r"^(.+?)\s+(?:is\s+)?prime\s*\?$", "prime"),
        (r"^(?:prime\s+factori[sz]ation|factori[sz]ation|d[eé]composition(?:\s+en)?(?:\s+produit\s+de)?\s+facteurs\s+premiers)"
         r"\s*(?:of|de|du)?\s*(.+)$", "factor"),
        (r"^(?:divisors|diviseurs)\s*(?:of|de|du)?\s*(.+)$", "divisors"),
        (r"^(.+?)\s+(?:in|en)\s+(?:binary|binaire)$", "bases"),
        (r"^(.+?)\s+(?:in|en)\s+(?:hexad[eé]cimal|hex)$", "bases"),
        (r"^(.+?)\s+(?:in|en|to|into)\s+(?:roman(?:\s+numerals?)?|chiffres\s+romains|romain)$", "roman"),
        (r"^(.+?)\s+(?:in|en)\s+(?:words|lettres|toutes\s+lettres)$", "words"),
        (r"^(?:[eé]crire\s+|write\s+)?(.+?)\s+(?:in|en)\s+(?:words|lettres|toutes\s+lettres)$", "words"),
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
                 r"least\s+common\s+multiple|plus\s+petit\s+commun\s+multiple)\s*(?:of|de|des|du|entre)?\s*(.+?\s+(?:and|et)\s+.+)$",
                 q, re.I)
    if m:
        name = m.group(1).lower()
        fn = sp.gcd if name.startswith(("gcd", "pgcd", "greatest", "plus grand")) else sp.lcm
        label = pick("pgcd", "gcd") if fn is sp.gcd else pick("ppcm", "lcm")
        args = [parse_math(p) for p in re.split(r"\s*,\s*|\s+(?:and|et)\s+", m.group(2).strip()) if p.strip()]
        if len(args) < 2:
            return False
        res.interpretation(rf"\operatorname{{{label}}}(" + ", ".join(tex(a) for a in args) + ")",
                           f"{label}(" + ", ".join(txt(a) for a in args) + ")")
        pod = res.pod(T("Résultat"), lambda: item(functools.reduce(fn, args)), primary=True)
        if len(args) == 2 and all(a.is_Integer for a in args):
            res.attach_steps(pod, lambda: st.gcd_steps(*args))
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
        pod = res.pod(T("Résultat"), lambda: item(sp.Integer(pow(int(a), -1, n))) if math.gcd(int(a), n) == 1
                      else _not_invertible(a, n), primary=True)
        res.attach_steps(pod, lambda: st.modinv_steps(int(a), n))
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
                pod = res.add(T("Résultat"), item(sp.Integer(pow(int(a), int(b), n))), primary=True)
                if b == -1:
                    res.attach_steps(pod, lambda: st.modinv_steps(int(a), n))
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

    pod = res.pod(T("Solutions"), compute, budget=10, primary=True)
    if len(coeffs) == 1 and len(coeffs[0]) == 2 and coeffs[0][0] % mods[0]:
        a_, b_ = coeffs[0]
        res.attach_steps(pod, lambda: st.congruence_steps(a_, -b_, mods[0]))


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
    exact = lambda e: e.xreplace({fl: sp.nsimplify(fl, rational=True) for fl in e.atoms(sp.Float)})   # 0.5 -> 1/2
    eq = exact(parse_math(lhs, local=loc) - parse_math(rhs, local=loc))
    inits, asked = {}, {"terms": []}
    for k, p in enumerate(parts):
        if k == k_main:
            continue
        mi = re.match(rf"^{f}\s*\(\s*(-?\d+)\s*\)\s*=\s*(.+)$", p)
        if mi:
            inits[int(mi.group(1))] = exact(parse_math(mi.group(2)))
            continue
        p_ = re.sub(r"^(?:calcule[rz]?|d[ée]termine[rz]?|donne[rz]?|compute|find)\s+(?:la\s+|le\s+|les\s+|the\s+)?", "", p.strip(), flags=re.I)
        if re.fullmatch(r"(?:limite|limit|convergence|(?:la\s+suite\s+)?converge(?:-t-elle)?|does\s+it\s+converge)", p_, re.I):
            asked["limit"] = True
        elif re.fullmatch(r"(?:sens\s+de\s+variation|variations?|monotonie|monotonicity|(?:est-elle\s+)?(?:croissante|d[ée]croissante)"
                          r"|is\s+it\s+(?:increasing|decreasing))", p_, re.I):
            asked["monotone"] = True
        elif re.fullmatch(rf"(?:termes?\s+|terms?\s+)?{f}\s*\(\s*\d+\s*\)", p_, re.I):
            asked["terms"].append(int(re.search(r"\d+", p_).group(0)))
        else:
            raise ParseError(T("Conditions initiales attendues sous la forme u(0) = 1."))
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
    pod = res.pod(T("Solution générale") if general else T("Solution"), solution, budget=8, primary=True)

    def rec_steps():
        solved = sp.solve(eq, u(n + shifts[-1]))
        if len(solved) != 1:
            raise st.NoSteps()
        rest, cs = sp.expand(solved[0]), []
        for j in range(order):
            t = u(n + shifts[0] + j)
            c = rest.coeff(t)
            cs.append(c)
            rest = sp.expand(rest - c * t)
        if rest.has(u) or rest.has(n):
            raise st.NoSteps()
        return st.recurrence_steps(cs, rest, n, inits, f)

    res.attach_steps(pod, rec_steps)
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
        if any(v.is_number and sp.count_ops(v) > 6 for v in vals):     # nested radicals: decimals read better
            return item(latex=r",\; ".join(f"{float(v):.8g}" for v in vals) + r",\; \ldots",
                        text=", ".join(f"{float(v):.8g}" for v in vals) + ", …", caption=T("valeurs approchées"))
        return item(latex=r",\; ".join(tex(v) for v in vals) + r",\; \ldots",
                    text=", ".join(txt(v) for v in vals) + ", …")

    res.pod(T("Premiers termes"), first_terms, budget=6)
    if order == 1 and len(inits) == 1 and (asked["terms"] or asked.get("limit") or asked.get("monotone")):
        _recurrence_requests(eq, u, n, shifts, inits, closed, asked, f, res)
    return True


def _recurrence_requests(eq, u, n, shifts, inits, closed, asked, f, res):
    """Terms, limit and monotonicity asked after a first-order recurrence (« …, limite », « …, u_10 »)."""
    top = sp.solve(eq, u(n + shifts[-1]))
    if len(top) != 1:
        return
    t = Symbol("t")
    g = sp.simplify(top[0].subs(u(n + shifts[0]), t))
    if g.has(n):
        g = None                         # u(n+1) depends on n itself: no fixed-point reading
    start, = inits
    sol = closed.get("sol")
    sol = sol if sol is not None and not (sol.free_symbols - {n}) else None

    def term(k):
        if sol is not None:
            return sp.nsimplify(sp.simplify(sol.subs(n, k)))
        v = inits[start]
        for i in range(start, k):          # u(i+1) from u(i): n + shifts[0] = i
            v = sp.simplify(top[0].subs(u(n + shifts[0]), v).subs(n, i - shifts[0]))
        return v

    if asked["terms"]:
        ks = [k for k in asked["terms"] if start <= k <= start + 200]
        if ks:
            def terms():
                out = []
                for k in ks:
                    v = term(k)
                    ap = "" if v.is_Rational and (v.is_Integer or v.q < 1000) else f" ≈ {float(v):.10g}"
                    out.append(item(latex=rf"{f}_{{{k}}} = {tex(v)}" + (rf" \approx {ap[3:]}" if ap else ""),
                                    text=f"{f}_{k} = {txt(v)}{ap}"))
                return out
            res.pod(T("Termes demandés"), terms, budget=6, primary=True)

    def floats(count):
        fn = sp.lambdify(t, g, "math") if g is not None else None
        v, vals = float(inits[start]), [float(inits[start])]
        for _ in range(count):
            try:
                v = float(fn(v)) if fn is not None else float(term(len(vals) + start))
            except (ValueError, OverflowError, ZeroDivisionError, TypeError):
                break
            vals.append(v)
        return vals

    if asked.get("limit"):
        def limit():
            if sol is not None:
                L = sp.limit(sol, n, S.Infinity)
                if isinstance(L, sp.Limit) or L.has(sp.AccumBounds):
                    m_ = Symbol("n", integer=True, positive=True)
                    L = sp.limit_seq(sol.subs(n, m_), m_)
                if L is None:
                    return note(T("La suite n'a pas de limite."))
                if L.has(sp.AccumBounds):
                    return note(T("La suite n'a pas de limite."))
                return item(latex=rf"\lim_{{n \to +\infty}} {f}_n = {tex(L)}", text=f"lim {f}(n) = {txt(L)}",
                            caption=T("d'après la forme explicite"))
            if g is None:
                return None
            vals = floats(3000)
            fixed = [p_ for p_ in sp.solve(sp.Eq(g, t), t) if p_.is_real]
            if len(vals) < 3000 or abs(vals[-1] - vals[-2]) > 1e-10:
                return note(T("Les termes calculés ne semblent pas converger."))
            near = [p_ for p_ in fixed if abs(float(p_) - vals[-1]) < 1e-7]
            L = near[0] if near else sp.Float(vals[-1], 12)
            return [item(latex=rf"\lim_{{n \to +\infty}} {f}_n = {tex(L)}", text=f"lim {f}(n) = {txt(L)}",
                         caption=T("observé sur les termes calculés")),
                    note(T("Si la suite converge vers ℓ, alors ℓ = g(ℓ) avec g(t) = %(g)s (g continue) : ℓ est un point fixe de g. "
                           "Points fixes réels : %(p)s.", g=txt(g), p=", ".join(txt(p_) for p_ in fixed) or "—"))]
        res.pod(T("Limite"), limit, budget=8, primary=True)

    if asked.get("monotone"):
        def monotone():
            if sol is not None:
                m_ = Symbol("n", integer=True, nonnegative=True)
                d = sp.simplify(sol.subs(n, m_ + 1) - sol.subs(n, m_))
                shown = item(latex=rf"{f}_{{n+1}} - {f}_n = {tex(d)}", text=f"{f}(n+1) - {f}(n) = {txt(d)}")
                if d.is_positive:
                    return [note(T("La suite est strictement croissante.")), shown]
                if d.is_negative:
                    return [note(T("La suite est strictement décroissante.")), shown]
                if d == 0:
                    return [note(T("La suite est constante.")), shown]
            vals = floats(60)
            diffs = [b - a for a, b in zip(vals, vals[1:]) if abs(b - a) > 1e-12 * max(1.0, abs(b))]   # past convergence: equal floats
            if diffs and all(d_ > 0 for d_ in diffs):
                return note(T("Les %(k)s premiers termes sont croissants (observation, à démontrer par récurrence).", k=len(diffs) + 1))
            if diffs and all(d_ < 0 for d_ in diffs):
                return note(T("Les %(k)s premiers termes sont décroissants (observation, à démontrer par récurrence).", k=len(diffs) + 1))
            return note(T("La suite n'est pas monotone."))
        res.pod(T("Sens de variation"), monotone, budget=6, primary=True)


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
    deg_exact = sp.nsimplify(sp.simplify(theta * 180 / sp.pi))
    if deg_exact.is_Rational:
        dl, dt, rel = tex(deg_exact), txt(deg_exact), "="
    else:
        dl = dt = _sci(sp.N(theta * 180 / sp.pi, 15))[1]
        rel = r"\approx"
    latex = rf"\theta = {tex(theta)}"
    text = f"θ = {txt(theta)}"
    if not is_simple_number(theta):
        latex += rf" \approx {tex(sp.N(theta, 8))}"
        text += f" ≈ {sp.N(theta, 8)}"
    return item(latex=latex + rf" \;\text{{rad}} {rel} {dl}^\circ", text=f"{text} rad {'=' if rel == '=' else '≈'} {dt}°")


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
                rest = re.sub(r"^(?:(?:between|entre)\s+)?(?:(?:les|des|the)\s+)?(?:vecteurs|vectors)?\s*", "", m.group(1), flags=re.I)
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
    "range": r"[eé]tendue|range",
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
            "range": lambda: [_stat(st_, "range", T("étendue"))],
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
    for key, val in re.findall(r"(?<![A-Za-zÀ-ÿ])(n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|rate|taux|[eé]cart[- ]type|"
                               r"esp[eé]rance)\s*(?:=|:)?\s*(" + _NUM + ")", text, re.I):
        key = {"μ": "mu", "mean": "mu", "moyenne": "mu", "espérance": "mu", "esperance": "mu", "σ": "sigma",
               "sd": "sigma", "std": "sigma", "λ": "lambda", "rate": "lambda", "taux": "lambda"}.get(key.lower(), key.lower())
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
    # « X suit une loi normale N(10, 4) », "a normal distribution N(10, 4)": the law's letter repeats its name
    q = re.sub(r"\b((?:loi\s+)?(?:normale|binomiale|de\s+poisson|exponentielle|g[ée]om[ée]trique|uniforme)|"
               r"(?:normal|binomial|poisson|exponential|geometric|uniform)(?:\s+distribution)?)\s+(?:[A-Z]|𝒩|Exp)\s*(?=\(\s*-?\d[^()]*\))",
               r"\1", q, flags=re.I)
    m = re.search(r"\b([A-Z])\s*(?:~|∼|suit(?:\s+une)?(?:\s+la)?(?:\s+loi)?|follows(?:\s+a)?)\s*(" + _DIST_WORDS
                  + r")\s*(\([^()]*\))", q, re.I)
    if m:
        name, kind, ptext, rest = m.group(1), _dist_kind(m.group(2)), m.group(3), q[:m.start()] + q[m.end():]
    else:
        m = re.search(r"(?:^|\s)(" + _DIST_WORDS + r")(?=\s|\(|$)((?:\s*(?:\([^()]*\)|de\s+param[eè]tres?|with|"
                      r"avec|parameters?|param[eè]tre|et|and|,|de|du|d['’]|of|sur|on|over|rate|taux|"
                      r"\[\s*" + _NUM + r"\s*[,;]\s*" + _NUM + r"\s*\]|(?:n|p|mu|μ|sigma|σ|lambda|λ|a|b|mean|moyenne|sd|std|"
                      r"rate|taux|[eé]cart[- ]type|esp[eé]rance)\s*(?:=|:)?\s*" + _NUM + r"|" + _NUM + r"))*)", q, re.I)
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
    mpos = re.fullmatch(r"\s*\(\s*([^,()=]+?)\s*[,;]\s*([^,()=]+?)\s*\)\s*", ptext or "")
    if kind == "normal" and mpos:        # N(10, 4): σ = 4 here, but N(μ, σ²) is the usual notation in textbooks
        try:
            second = parse_math(mpos.group(2))
        except ParseError:
            second = None
        if second is not None and second.is_positive and second != 1:
            res.add(T("Convention"), note(T("Le second paramètre est lu comme l'écart type σ = %(b)s. Si c'est la variance σ² "
                                            "(notation N(μ, σ²)), l'écart type vaut %(s)s : écrivez N(%(a)s, %(s)s).",
                                            a=mpos.group(1).strip(), b=mpos.group(2).strip(), s=txt(sp.sqrt(second)))))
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
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+de\s+|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+"
         r"(?:de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+|"
         r"in\s+how\s+many\s+ways\s+can\s+(?:you|we|one)\s+)(?:choisir|s[eé]lectionner|tirer|prendre|choose|select|pick|draw)\s+"
         r"(\d+)\s+(?:[\w-]+\s+)?(?:parmi|among|from|out\s+of|of)\s+(\d+)(?:\s+[\w-]+)?$", "C", (2, 1)),
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*|nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+de\s+|"
         r"combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+(?:d['’]\s*|de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|"
         r"how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+|in\s+how\s+many\s+ways\s+can\s+(?:you|we|one)\s+)"
         r"(?:arranger|ordonner|ranger|classer|placer|asseoir|aligner|arrange|order|line\s+up|seat|permute)\s+(\d+)"
         r"(?:\s+[\w-]+)?$", "P", (1,)),
        (r"^(?:le\s+)?(?:nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+"
         r"(?:d['’]\s*|de\s+|peut-on\s+)?|(?:the\s+)?number\s+of\s+ways\s+to\s+|how\s+many\s+ways\s+(?:are\s+there\s+)?to\s+)"
         r"(?:arranger|ordonner|ranger|classer|placer|arrange|order|seat)\s+(\d+)\s+(?:[\w-]+\s+)?(?:parmi|among|from|out\s+of|of)\s+"
         r"(\d+)(?:\s+[\w-]+)?$", "A", (1, 2)),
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
            formula_text = f"C({n}, {k}) = {n}! / ({k}! {n - k}!)"
        else:
            res.interpretation(rf"A_{{{n}}}^{{{k}}}", f"A({n}, {k})")
            formula = rf"A_{{{n}}}^{{{k}}} = \frac{{{n}!}}{{{n - k}!}}" if k <= n else None
            formula_text = f"A({n}, {k}) = {n}! / {n - k}!"
        res.add(T("Résultat"), item(value), primary=True)
        if formula:
            res.add(T("Formule"), item(latex=formula + f" = {tex(value)}", text=f"{formula_text} = {txt(value)}"))
        return True
    ma = re.match(r"^(?:how\s+many\s+(?:ways|different\s+ways)\s+(?:are\s+there\s+|can\s+you\s+|can\s+one\s+)?(?:to\s+)?"
                  r"(?:arrange|permute|order|rearrange)|(?:le\s+)?nombre\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+d['’]\s*(?:arranger|ordonner|"
                  r"permuter)|combien\s+de\s+(?:fa[cç]ons|mani[eè]res)\s+(?:peut-on\s+|de\s+)?(?:arranger|ordonner|permuter)|"
                  r"(?:le\s+)?nombre\s+de\s+permutations\s+(?:des|of\s+the))\s+(?:the\s+|les\s+)?(?:letters|lettres)\s+"
                  r"(?:of|in|de|du\s+mot)\s+(?:the\s+word\s+)?(\S+)\s*\??$", q, re.I)
    if ma:
        q = f"anagrammes de {ma.group(1)}"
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
        den_text = " ".join(f"{c}!" for c in counts.values() if c > 1)
        res.add(T("Formule"), item(latex=rf"\frac{{{len(word)}!}}{{{den or '1'}}} = {tex(value)}",
                                   text=f"{len(word)}! / ({den_text}) = {txt(value)}" if den_text else
                                   f"{len(word)}! = {txt(value)}"))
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
        pod = res.pod(T("Résultat"), compute, budget=12, primary=True)
        if kind == "laplace":
            res.attach_steps(pod, lambda: st.laplace_steps(f, t, s))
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
    ("jacobian", r"(?:matrice\s+)?jacobienne|jacobien|jacobian(?:\s+matrix)?"),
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
            gpod = res.add(T("Gradient"), item(latex=rf"\nabla f = {_tuple_tex(g)}", text=f"∇f = {_tuple_txt(g)}"),
                           primary=not point)
            res.attach_steps(gpod, lambda: st.gradient_steps(f, V))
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
    pod = res.add(T("Dérivée"), item(latex=rf"\frac{{dy}}{{dx}} = {tex(d1)}", text=f"dy/dx = {txt(d1)}"), primary=True)
    res.attach_steps(pod, lambda: st.implicit_steps(F, x, y))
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
                            item(latex=rf"{other[0]} : \quad f \to {tex(w)}", text=f"{other[1]}{colon()}f → {txt(w)}",
                                 caption=T("chemin")),
                            item(latex=rf"{label[0]} : \quad f \to {tex(lv)}", text=f"{label[1]}{colon()}f → {txt(lv)}",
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
        spod = res.pod(T("Solution") if ics else T("Solution générale"), solve, budget=12, primary=True)
        if rhs is not None and len(F_list) == 2 and not ics:
            A_ = sp.Matrix(rhs).jacobian(state)
            if not A_.free_symbols and sp.expand(sp.Matrix(rhs) - A_ * sp.Matrix(state)) == sp.zeros(2, 1):
                res.attach_steps(spod, lambda: st.linear_system_steps(A_, names, t))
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
        return r"\text{%s}" % (pick("vrai", "true") if e is sp.true else pick("faux", "false"))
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
    ("power", r"ensemble\s+des\s+parties|parties|power\s*set|powerset|(?:all\s+(?:the\s+)?)?subsets|(?:tous\s+les\s+)?sous[- ]ensembles"),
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
    rest = re.sub(r"^\s*(?:(?:de|des|of|for|pour|sur|on|avec|with)\s+)?(?:(?:les|the)\s+)?(?:points?|donn[eé]es|data)?\s*:?\s*",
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
                                        text=f"({show(a)}, {show(b)}){colon()}{float(b) - float(f):.6g}")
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
    m = re.search(r"(?:au\s+moins\s+un|at\s+least\s+one)\s+(\d|six|1|un|one)\s+(?:en\s+lan[cç]ant|en|in|sur|with|avec|"
                  r"(?:when\s+)?rolling)\s+" + w + r"\s+(?:lancers?|rolls?|jets?|throws?|d[ée]s|dice)", low)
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
        m2 = re.search(r"\bun\s+dé(?![\w-])|\b(?:a|one)\s+(?:fair\s+|six-sided\s+|6-sided\s+)?die\b", low)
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
    pod = res.add(T("Résultat"), item(latex=rf"{out}_{{{dst}}}", text=f"{out} ({T('base')} {dst})"), primary=True)
    if 0 < value < 10 ** 15:
        def base_tree():
            tree = []
            if src != 10:
                tree.append(st.Step(T("Passage en base 10 :"), sub=st.to_decimal_steps(num, src)))
            if dst != 10:
                tree.append(st.Step(T("Passage de la base 10 à la base %(b)s :", b=dst), sub=st.base_steps(value, dst)))
            return tree
        res.attach_steps(pod, base_tree)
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
    "b": r"petite\s+base|small(?:er)?\s+base|base|b",
    "B": r"grande\s+base|large(?:r)?\s+base|B",
}

# shape: (pattern, quantity -> (latex formula, sympy expression in the parameters))
_r, _a, _h, _L, _l, _b, _B = sp.symbols("r a h L l b B", positive=True)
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
}
_SHAPE_ORDER = ["pyramid", "equilateral", "hexagon", "rectangle", "square", "circle", "triangle", "sphere", "cube", "cylinder",
                "cone", "box", "trapezoid", "parallelogram"]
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
_SYMBOL_OF = {"r": _r, "a": _a, "h": _h, "L": _L, "l": _l, "b": _b, "B": _B}


def _geometry_params(text, names):
    """Values of the named parameters found in 'de rayon 3 cm et de hauteur 5'… -> ({name: value}, unit)."""
    vals, unit = {}, None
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
_PHOTON_EN = re.compile(r"^(?:the\s+)?(?P<ask>energy|frequency|wavelength)\s+of\s+(?:an?\s+)?(?P<v>\d.+?)\s+(?:photon|light|radiation)\s*\??$", re.I)
_PHOTON_ASK = re.compile(
    r"^(?:la\s+|l'\s*|the\s+)?(?P<ask>fr[eé]quence|longueur\s+d'\s*onde|[eé]nergie|frequency|wavelength|energy)\s+"
    r"(?:d'\s*une?|du|de\s+la|of\s+(?:an?|the)?)\s*(?:lumi[eè]re|photon|rayonnement|onde|light|radiation|wave)\s+"
    r"(?:de|of|at|à|with|avec)?\s*(?:(?:longueur\s+d'\s*onde|wavelength|fr[eé]quence|frequency|[eé]nergie|energy)\s*)?(?:de|of|=|:)?\s*"
    r"(?P<v>\d.+?)\s*\??$", re.I)
_BANDS = [(1e-11, lambda: T("rayons gamma")), (1e-8, lambda: T("rayons X")), (3.8e-7, lambda: T("ultraviolet")),
          (4.5e-7, lambda: T("lumière visible (violet)")), (4.95e-7, lambda: T("lumière visible (bleu)")),
          (5.7e-7, lambda: T("lumière visible (vert)")), (5.9e-7, lambda: T("lumière visible (jaune)")),
          (6.2e-7, lambda: T("lumière visible (orange)")), (7.5e-7, lambda: T("lumière visible (rouge)")),
          (1e-3, lambda: T("infrarouge")), (1.0, lambda: T("micro-ondes")), (float("inf"), lambda: T("ondes radio"))]


def handle_photon(q, res):
    m = _PHOTON_ASK.match(q.strip()) or _PHOTON.match(q.strip()) or _PHOTON_EN.match(q.strip())
    if not m:
        return False
    ask = strip_accents((m.groupdict().get("ask") or "energie").lower())
    ask = "f" if ask.startswith("fr") else "l" if ask.startswith(("longueur", "wave")) else "E"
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
    energy = [item(latex=rf"E = \frac{{hc}}{{\lambda}} = {el}\;\text{{J}}", text=f"E = hc/λ = {et} J"),
              item(latex=rf"E = {vl}\;\text{{eV}}", text=f"E = {vt} eV")]
    ll, lt = sci(lam_m * 1e9, 6)
    fl, ft = sci(f_Hz, 6)
    lam_item = item(latex=rf"\lambda = {ll}\;\text{{nm}}", text=f"λ = {lt} nm")
    f_item = item(latex=rf"f = \frac{{c}}{{\lambda}} = {fl}\;\text{{Hz}}", text=f"f = c/λ = {ft} Hz")
    if ask == "f":
        res.add(T("Fréquence"), f_item, primary=True)
        res.add(T("Longueur d'onde"), lam_item)
        res.add(T("Énergie du photon"), energy)
    elif ask == "l":
        res.add(T("Longueur d'onde"), [lam_item, item(latex=rf"\lambda = \frac{{hc}}{{E}}", text="λ = hc/E")], primary=True)
        res.add(T("Fréquence"), f_item)
        res.add(T("Énergie du photon"), energy)
    else:
        res.add(T("Énergie"), energy, primary=True)
        res.add(T("Onde associée"), [lam_item, f_item])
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
                text=f"{T('jour de l’année')}{colon()}{d.timetuple().tm_yday}"),
           item(latex=rf"\text{{{T('semaine ISO')}}}\colon\; {d.isocalendar()[1]}",
                text=f"{T('semaine ISO')}{colon()}{d.isocalendar()[1]}")]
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
    # a shift from a given date: « 100 jours après le 20 décembre 2026 », « December 20 2026 + 100 days »
    lead = r"(?:(?:quelle\s+(?:est\s+la\s+|sera\s+la\s+)?)?date\s+|(?:what\s+(?:is\s+the\s+)?)?date\s+)?(?:dans\s+|in\s+)?"
    m = re.fullmatch(lead + rf"{num}\s+{units}\s+(apres|avant|after|from|before)\s+(?:le\s+|the\s+)?(.+)", low)
    if m:
        n_word, unit_word, way, when = m.groups()
    else:
        m = re.fullmatch(rf"(?:(?:la\s+)?date\s+(?:du\s+)?|the\s+date\s+)?(?:le\s+)?(.+?)\s*(\+|-|plus|moins|minus)\s*{num}\s+{units}", low)
        if m:
            when, op, n_word, unit_word = m.groups()
            way = "avant" if op in ("-", "moins", "minus") else "apres"
    if m:
        n = _count(n_word) if not n_word.isdigit() else int(n_word)
        n = n if n is not None else {"cent": 100, "hundred": 100}.get(n_word)
        unit = _SPAN_UNITS.get(unit_word)
        start = _parse_date(when.strip(), res)
        if n is not None and unit is not None and start is not None and n <= 100000:
            back = way in ("avant", "before")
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
    if primary == "words" and abs(n_int) < 10**15:
        res.add(T("En toutes lettres"), note(pick(french_words(n_int), english_words(n_int))), primary=True)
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

_SOLVE = (r"solve|r[eé]soudre|r[eé]sous|resolve|find\s+(?:the\s+)?(?:roots|zeros|solutions)\s+of|"
          r"roots?|zeros|racines|z[eé]ros|solutions")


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
    expr = parse_math(r[0]) - parse_math(r[2])
    a, b = parse_math(lo), parse_math(hi)
    if not (a.is_real and b.is_real and a.is_number and b.is_number and a < b):
        raise ParseError(T("Intervalle invalide."))
    x = Symbol(var_name) if var_name else pick_var(expr)
    if expr.free_symbols - {x}:
        return False
    shown = make_relation(parse_display(r[0]), "=", parse_display(r[2]))
    lb, rb = "]" if lopen else "[", "[" if ropen else "]"
    res.interpretation(rf"{tex(shown)},\quad {tex(x)} \in \left{lb}{tex(a)},\, {tex(b)}\right{rb}",
                       f"{r[0]} = {r[2]}, {x} ∈ {lb}{lo}, {hi}{rb}")
    found = {}
    keep = lambda v: not ((lopen and abs(v - float(a)) < 1e-9) or (ropen and abs(v - float(b)) < 1e-9))

    def solutions():
        ss = None
        try:
            with time_limit(5):
                ss = sp.solveset(expr, x, sp.Interval(a, b, lopen, ropen))
        except Exception:
            ss = None
        if isinstance(ss, sp.FiniteSet) and all(v.is_real for v in ss):
            vals = sorted(ss, key=lambda v: float(v))
            found["x"] = [float(v) for v in vals]
            return [eq_item(x, v) for v in vals][:24]
        if ss is S.EmptySet:
            found["x"] = []
            return note(T("Aucune solution sur cet intervalle."))
        roots = [v for v in _roots_in_interval(expr, x, float(a), float(b)) if keep(v)]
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


def _interval_inequality(r, var_name, lo, hi, res):
    """'sin(x) > 1/2 sur [0, 2pi]'."""
    lhs, rhs = parse_math(r[0]), parse_math(r[2])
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


# ================================================================== everyday numbers: percentages, rounding, roman

def _amount(s):
    """« 1 000 € », « 12,5 », « $1,250.75 » -> exact Rational (None if not a plain number)."""
    s = re.sub(r"(?i)[€$£\s\u202f\u00a0]|\b(?:euros?|dollars?|eur|usd|cad|chf)\b", "", s or "")
    if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?", s):
        s = s.replace(",", "")
    s = s.replace(",", ".")
    if not re.fullmatch(r"-?\d+(?:\.\d*)?|-?\.\d+", s):
        return None
    return sp.Rational(s)


def _money(v):
    """A short decimal string: 2 decimals for money-like values, more when needed."""
    v = sp.nsimplify(v) if isinstance(v, float) else v
    exact, s = _decimal(v)
    if exact:
        if "." in s and len(s.split(".")[1]) == 1:
            s += "0"
        return s
    return f"{float(v):.2f}"


def _pct_num(v):
    exact, s = _decimal(v)
    return s if exact else f"{float(v):.6g}"


_P = r"(?P<p>-?\d+(?:[.,]\d+)?)\s*(?:%|pour\s*cent|percent|pct)"
_X = r"(?P<x>[-$€£]?\s*\d[\d\s,.]*\s*(?:€|\$|£|euros?|dollars?)?)"
_PERCENT_PATTERNS = [
    # increases
    ("up", rf"^(?:une\s+)?(?:augmentation|hausse|majoration)\s+de\s+{_P}\s+(?:de|sur|à|a)\s+{_X}$"),
    ("up", rf"^{_X}\s+(?:augment[eé]e?s?|major[eé]e?s?)\s+de\s+{_P}$"),
    ("up", rf"^(?:augmente[rz]?|increase)\s+{_X}\s+(?:de|by)\s+{_P}$"),
    ("up", rf"^{_X}\s+increased\s+by\s+{_P}$"),
    ("up", rf"^{_P}\s+(?:increase|more)\s+(?:on|of|over|than)\s+{_X}$"),
    ("up", rf"^{_X}\s*(?:\+|plus)\s*{_P}$"),
    # decreases
    ("down", rf"^(?:une\s+)?(?:diminution|baisse|r[eé]duction|remise|rabais|ristourne|d[eé]marque|soldes?)\s+de\s+{_P}\s+"
             rf"(?:de|sur|à|a)\s+{_X}$"),
    ("down", rf"^{_X}\s+(?:diminu[eé]e?s?|r[eé]duite?s?|baiss[eé]e?s?|sold[eé]e?s?|remis[eé]e?s?)\s+de\s+{_P}$"),
    ("down", rf"^(?:diminue[rz]?|r[eé]duire|baisse[rz]?|decrease|reduce)\s+{_X}\s+(?:de|by)\s+{_P}$"),
    ("down", rf"^{_X}\s+(?:decreased|reduced|discounted)\s+by\s+{_P}$"),
    ("down", rf"^{_P}\s+(?:off|discount\s+on|decrease\s+(?:on|of)|less\s+than)\s+{_X}$"),
    ("down", rf"^{_P}\s+de\s+(?:r[eé]duction|remise|rabais)\s+sur\s+{_X}$"),
    ("down", rf"^{_X}\s*(?:-|minus|moins)\s*{_P}$"),
    # tips
    ("tip", rf"^(?:un\s+)?pourboire\s+de\s+{_P}\s+(?:sur|de|pour)\s+{_X}$"),
    ("tip", rf"^{_P}\s+(?:tip|gratuity)\s+(?:on|for|of)\s+{_X}$"),
    ("tip", rf"^(?:tip|gratuity)\s+(?:of\s+)?{_P}\s+(?:on|for)\s+{_X}$"),
    # taxes
    ("tax", rf"^{_X}\s+(?:\+\s*|plus\s+|avec\s+(?:une\s+)?)?(?:tva|taxe|taxes|tax|sales\s+tax)\s+(?:de\s+|à\s+|of\s+|at\s+)?{_P}$"),
    ("tax", rf"^{_X}\s+(?:\+\s*|plus\s+|with\s+)?{_P}\s+(?:tva|taxe|taxes|tax|sales\s+tax)$"),
]
_CHANGE = [
    rf"^(?:la\s+)?(?:variation|[eé]volution|taux\s+d['’]\s*[eé]volution|taux\s+de\s+variation|augmentation|diminution)"
    rf"(?:\s+en\s+pourcentage)?\s+(?:de|entre)\s+{_X.replace('<x>', '<a>')}\s+(?:à|a|et)\s+{_X.replace('<x>', '<b>')}"
    rf"(?:\s+en\s+(?:pourcentage|%))?$",
    rf"^(?:the\s+)?percent(?:age)?\s+(?:change|increase|decrease|difference)\s+(?:from|between)\s+"
    rf"{_X.replace('<x>', '<a>')}\s+(?:to|and)\s+{_X.replace('<x>', '<b>')}$",
]
_SHARE = [
    rf"^{_X.replace('<x>', '<a>')}\s+(?:est|repr[eé]sente)\s+quel\s+pourcentage\s+de\s+{_X.replace('<x>', '<b>')}$",
    rf"^quel\s+pourcentage\s+de\s+{_X.replace('<x>', '<b>')}\s+(?:est|repr[eé]sente|fait)\s+{_X.replace('<x>', '<a>')}$",
    rf"^quel\s+pourcentage\s+(?:repr[eé]sente|est|fait)\s+{_X.replace('<x>', '<a>')}\s+(?:de|sur|par\s+rapport\s+[aà])\s+"
    rf"{_X.replace('<x>', '<b>')}$",
    rf"^{_X.replace('<x>', '<a>')}\s+(?:en\s+pourcentage\s+de|sur)\s+{_X.replace('<x>', '<b>')}\s+en\s+pourcentage$",
    rf"^{_X.replace('<x>', '<a>')}\s+en\s+pourcentage\s+de\s+{_X.replace('<x>', '<b>')}$",
    rf"^what\s+percent(?:age)?\s+of\s+{_X.replace('<x>', '<b>')}\s+is\s+{_X.replace('<x>', '<a>')}$",
    rf"^{_X.replace('<x>', '<a>')}\s+is\s+what\s+percent(?:age)?\s+of\s+{_X.replace('<x>', '<b>')}$",
    rf"^{_X.replace('<x>', '<a>')}\s+as\s+a\s+percent(?:age)?\s+of\s+{_X.replace('<x>', '<b>')}$",
]


def handle_percentages(q, res):
    for kind, pat in _PERCENT_PATTERNS:
        m = re.match(pat, q, re.I)
        if not m:
            continue
        p, x = _amount(m.group("p")), _amount(m.group("x"))
        if p is None or x is None:
            return False
        r = p / 100
        delta = x * r
        new = x - delta if kind == "down" else x + delta
        ps, xs = _pct_num(p), _money(x)
        sign = "-" if kind == "down" else "+"
        res.interpretation(rf"{xs} {sign} {ps}\,\%", f"{xs} {sign} {ps} %")
        if kind == "tip":
            res.add(T("Pourboire"), item(latex=rf"{ps}\,\% \times {xs} = {_money(delta)}", text=f"{ps} % × {xs} = {_money(delta)}"),
                    primary=True)
            res.add(T("Total à payer"), item(latex=rf"{xs} + {_money(delta)} = {_money(new)}",
                                              text=f"{xs} + {_money(delta)} = {_money(new)}"))
            rows = [item(latex=rf"{k}\,\% : {_money(x * k / 100)}\ \to\ {_money(x * (100 + k) / 100)}",
                         text=f"{k}{pick(' % : ', '%: ')}{_money(x * k / 100)} → {_money(x * (100 + k) / 100)}") for k in (10, 15, 18, 20, 25)]
            res.add(T("Autres pourboires"), rows)
            return True
        title = {"up": T("Valeur après augmentation"), "down": T("Valeur après réduction"),
                 "tax": T("Montant toutes taxes comprises")}[kind]
        factor = 1 - r if kind == "down" else 1 + r
        res.add(title, item(latex=rf"{xs} \times {_pct_num(factor)} = {_money(new)}",
                            text=f"{xs} × {_pct_num(factor)} = {_money(new)}"), primary=True)
        res.add(T("Montant de la variation") if kind != "tax" else T("Montant de la taxe"),
                item(latex=rf"{ps}\,\% \times {xs} = {_money(delta)}", text=f"{ps} % × {xs} = {_money(delta)}"))
        res.add(T("Coefficient multiplicateur"), [
            item(latex=rf"1 {sign} \frac{{{ps}}}{{100}} = {_pct_num(factor)}", text=f"1 {sign} {ps}/100 = {_pct_num(factor)}"),
            note(T("Pour revenir à la valeur de départ, il faut multiplier par %(c)s, soit une variation de %(v)s %%.",
                   c=f"{float(1 / factor):.6g}", v=f"{float((1 / factor - 1) * 100):+.4g}"))] if factor else None)
        return True
    for pat in _CHANGE:
        m = re.match(pat, q, re.I)
        if m:
            a, b = _amount(m.group("a")), _amount(m.group("b"))
            if a is None or b is None or a == 0:
                return False
            rate = (b - a) / a * 100
            res.interpretation(rf"\frac{{{_money(b)} - {_money(a)}}}{{{_money(a)}}} \times 100",
                               f"({_money(b)} - {_money(a)}) / {_money(a)} × 100")
            exact, s = _decimal(rate)
            res.add(T("Variation en pourcentage"), item(latex=("" if exact else r"\approx ") + rf"{float(rate):+.6g}\,\%",
                                                       text=("" if exact else "≈ ") + f"{float(rate):+.6g} %"), primary=True)
            res.add(T("Variation absolue"), item(latex=f"{_money(b)} - {_money(a)} = {_money(b - a)}",
                                                 text=f"{_money(b)} - {_money(a)} = {_money(b - a)}"))
            res.add(T("Coefficient multiplicateur"), item(latex=rf"\frac{{{_money(b)}}}{{{_money(a)}}} = {_pct_num(b / a)}",
                                                          text=f"{_money(b)} / {_money(a)} = {_pct_num(b / a)}"))
            return True
    for pat in _SHARE:
        m = re.match(pat, q, re.I)
        if m:
            a, b = _amount(m.group("a")), _amount(m.group("b"))
            if a is None or b is None or b == 0:
                return False
            share = a / b * 100
            exact, s = _decimal(share)
            res.interpretation(rf"\frac{{{_money(a)}}}{{{_money(b)}}} \times 100", f"{_money(a)} / {_money(b)} × 100")
            res.add(T("Pourcentage"), item(latex=("" if exact else r"\approx ") + rf"{s}\,\%", text=("" if exact else "≈ ") + f"{s} %"),
                    primary=True)
            res.add(T("Fraction"), item(a / b))
            return True
    return False


_ROUND_WORDS = {
    "dixi[eè]me|tenths?": 1, "centi[eè]me|hundredths?": 2, "milli[eè]me|thousandths?": 3,
    "unit[eé]|entier|integer|whole(?:\\s+number)?|one": 0, "dizaine|tens?": -1, "centaine|hundreds?": -2,
    "millier|thousands?": -3,
}


def handle_rounding(q, res):
    from decimal import ROUND_HALF_UP, Decimal, localcontext
    m = re.match(r"^(?:arrondi(?:r|s|ssez)?|round(?:ed)?|arrondi\s+de)\s+(?P<x>.+?)\s+(?:au|aux|à|a|to(?:\s+the)?(?:\s+nearest)?|"
                 r"[aà]\s+l['’]\s*)\s*(?P<spec>.+)$", q, re.I) or \
        re.match(r"^(?P<x>.+?)\s+(?:arrondie?|rounded)\s+(?:au|aux|à|a|to(?:\s+the)?(?:\s+nearest)?|[aà]\s+l['’]\s*)\s*(?P<spec>.+)$",
                 q, re.I)
    if not m:
        return False
    spec = m.group("spec").strip().lower()
    sig = False
    mm = re.match(r"^(\d+)\s*(?:d[eé]cimales?|chiffres?\s+apr[eè]s\s+la\s+virgule|decimal\s+places?|decimals?|"
                  r"places?|digits?\s+after\s+the\s+decimal\s+point|dp)$", spec)
    if mm:
        n = int(mm.group(1))
    else:
        mm = re.match(r"^(\d+)\s*(?:chiffres?\s+significatifs?|significant\s+(?:figures?|digits?)|sig\.?\s*figs?|"
                      r"s\.?f\.?|cs)$", spec)
        if mm:
            n, sig = int(mm.group(1)), True
        else:
            n = None
            for pat, k in _ROUND_WORDS.items():
                if re.fullmatch(rf"(?:la\s+|le\s+|l['’]\s*|the\s+)?(?:plus\s+proche\s+)?(?:{pat})(?:\s+(?:le\s+)?plus\s+proche)?", spec):
                    n = k
                    break
            if n is None:
                return False
    if (sig and not 1 <= n <= 100) or (not sig and not -15 <= n <= 100):
        raise ParseError(T("Nombre de chiffres non pris en charge."))
    e = parse_math(m.group("x"))
    if not (getattr(e, "is_number", False) and e.is_real):
        raise ParseError(T("Un nombre réel est attendu."))
    with localcontext() as ctx:
        ctx.prec = 120
        d = Decimal(str(sp.N(e, 110)))
        if sig:
            if d == 0:
                places = n - 1
            else:
                places = n - 1 - d.adjusted()
        else:
            places = n
        q_ = Decimal(1).scaleb(-places)
        r = d.quantize(q_, rounding=ROUND_HALF_UP) if places >= 0 else \
            (d.scaleb(places).quantize(Decimal(1), rounding=ROUND_HALF_UP)).scaleb(-places)
    shown = format(r, "f") if places >= 0 else str(int(r))
    res.interpretation(tex(parse_display(m.group("x"))) + rf"\;\to\;" +
                       (T(r"\text{%(n)s chiffres significatifs}", n=n) if sig else
                        T(r"\text{%(n)s décimales}", n=n) if n > 0 else T(r"\text{l'unité}") if n == 0 else
                        rf"10^{{{-n}}}"),
                       m.group("x"))
    res.add(T("Valeur arrondie"), item(latex=shown, text=shown), primary=True)
    exact_digits = str(sp.N(e, max(places + 8, 12) if places >= 0 else 15))
    approx_ = getattr(e, "is_Rational", False) and len(_decimal(e)[1]) <= 30 and _decimal(e)[0]
    res.add(T("Valeur de départ"), item(latex=("" if approx_ else r"\approx ") + (_decimal(e)[1] if approx_ else exact_digits),
                                         text=("" if approx_ else "≈ ") + (_decimal(e)[1] if approx_ else exact_digits)))
    # the rule: look at the first digit that is dropped
    try:
        digits = format(abs(d), "f")
        whole, _, frac = digits.partition(".")
        pos = len(whole) + places if places >= 0 else len(whole) + places
        all_digits = whole + frac
        nxt = all_digits[pos] if 0 <= pos < len(all_digits) else "0"
        rule = T("Le premier chiffre supprimé est %(d)s ≥ 5 : on arrondit au-dessus.", d=nxt) if int(nxt) >= 5 else \
            T("Le premier chiffre supprimé est %(d)s < 5 : on arrondit au-dessous.", d=nxt)
        res.add(T("Règle"), note(rule))
    except (ValueError, IndexError):
        pass
    return True


_ROMAN_VALUES = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                 (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
_ROMAN_OK = re.compile(r"^M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


def _roman_parts(s):
    parts, i = [], 0
    for v, sym in _ROMAN_VALUES:
        while s.startswith(sym, i):
            parts.append((sym, v))
            i += len(sym)
    return parts if i == len(s) else None


def handle_roman_input(q, res):
    m = re.match(r"^(?:convert(?:ir)?\s+|[eé]crire\s+|write\s+)?(?P<r>[MDCLXVImdclxvi]+)(?P<suf>\s+(?:en|in|to|into|vers)\s+"
                 r"(?:chiffres\s+arabes|nombre(?:\s+d[eé]cimal)?|[eé]criture\s+d[eé]cimale|d[eé]cimal|arabic(?:\s+numerals?)?|"
                 r"decimal|numbers?|integer))?$", q)
    if not m:
        return False
    s = m.group("r")
    explicit = bool(m.group("suf")) or q.lower().startswith(("convert", "écrire", "ecrire", "write"))
    if not explicit and (s != s.upper() or len(s) < 2):
        return False
    s = s.upper()
    if not _ROMAN_OK.match(s):
        if explicit:
            raise ParseError(T("« %(s)s » n'est pas un nombre romain valide.", s=s))
        return False
    parts = _roman_parts(s)
    value = sum(v for _, v in parts)
    res.interpretation(rf"\mathrm{{{s}}}", T("%(s)s en chiffres romains", s=s))
    res.add(T("Valeur"), item(sp.Integer(value)), primary=True)
    res.add(T("Décomposition"), item(latex=" + ".join(rf"\mathrm{{{sym}}}" for sym, _ in parts) + " = " +
                                     " + ".join(str(v) for _, v in parts) + f" = {value}",
                                     text=" + ".join(sym for sym, _ in parts) + " = " + " + ".join(str(v) for _, v in parts)
                                     + f" = {value}"))
    return True


_DEG_WORD = r"(?:°|degr[eé]s?|degrees?|deg)"
_RAD_WORD = r"(?:radians?|rad)"


def handle_angle_conversion(q, res):
    """45 degrés en radians -> pi/4 ; pi/3 rad en degrés -> 60°."""
    m = re.match(rf"^(?:convert(?:ir|is|issez)?\s+)?(?:(?:un\s+|l'\s*|an\s+|the\s+)?angle\s+(?:de\s+|of\s+)?)?"
                 rf"(?P<v>.+?)\s*(?P<src>{_DEG_WORD}|{_RAD_WORD})\s+"
                 rf"(?:en|to|in|into)\s+(?P<dst>{_DEG_WORD}|{_RAD_WORD})$", q, re.I)
    if not m:
        return False
    to_rad = bool(re.fullmatch(_DEG_WORD, m.group("src"), re.I))
    if to_rad == bool(re.fullmatch(_DEG_WORD, m.group("dst"), re.I)):
        return False
    v = parse_math(m.group("v"))
    if not v.is_number or not v.is_real:
        return False
    shown = tex(parse_display(m.group("v")))
    if to_rad:
        r = sp.nsimplify(v) * sp.pi / 180
        res.interpretation(rf"{shown}^\circ \;\to\; \text{{rad}}", f"{m.group('v')}° → rad")
        res.add(T("Résultat"), item(latex=rf"{shown}^\circ = {tex(r)} \;\text{{rad}} \approx {tex(sp.N(r, 10))} \;\text{{rad}}",
                                    text=f"{m.group('v')}° = {txt(r)} rad ≈ {sp.N(r, 10)} rad"), primary=True)
        res.add(T("Formule"), item(latex=r"\alpha_{\text{rad}} = \alpha_{\text{deg}} \times \dfrac{\pi}{180}",
                                   text="α(rad) = α(°) × π/180"))
        deg = sp.nsimplify(v)
    else:
        deg = sp.nsimplify(v * 180 / sp.pi)
        res.interpretation(rf"{shown} \;\text{{rad}} \;\to\; {{}}^\circ", f"{m.group('v')} rad → °")
        exact = deg.is_Rational
        res.add(T("Résultat"), item(latex=rf"{shown} \;\text{{rad}} = {tex(deg)}^\circ" + (
            rf" \approx {tex(sp.N(deg, 10))}^\circ" if not exact else ""),
            text=f"{m.group('v')} rad = {txt(deg) if exact else '(' + txt(deg) + ')'}°" + (
                f" ≈ {sp.N(deg, 10)}°" if not exact else "")), primary=True)
        res.add(T("Formule"), item(latex=r"\alpha_{\text{deg}} = \alpha_{\text{rad}} \times \dfrac{180}{\pi}",
                                   text="α(°) = α(rad) × 180/π"))
    turns = deg / 360
    grads = deg * sp.Rational(10, 9)
    res.add(T("Autres unités"), [
        item(latex=rf"{tex(turns)} \;\text{{{T('tour')}}}", text=f"{txt(turns)} {T('tour')}"),
        item(latex=rf"{tex(grads)} \;\text{{grad}}", text=f"{txt(grads)} grad"),
    ])
    return True


def handle_number_conversions(q, res):
    """« 1/7 en décimal », « 0.75 en fraction »."""
    m = re.match(r"^(?:(?:[eé]criture|d[eé]veloppement|forme)\s+d[eé]cimale?\s+(?:de\s+|du\s+|d['’]\s*)|"
                 r"decimal\s+(?:expansion|representation|form)\s+of\s+)(.+)$", q, re.I) or \
        re.match(r"^(.+?)\s+(?:en|in|to|as\s+a|as|into|sous\s+forme)\s+(?:d[eé]cimale?|decimal(?:\s+form)?|"
                 r"nombre\s+d[eé]cimal|[eé]criture\s+d[eé]cimale)$", q, re.I)
    if m and re.search(r"\b(?:binaire|binary|octal|hexa(?:d[eé]cimal)?|hex|base\s+\d+)\b|_\d", m.group(1), re.I):
        return False                                   # « 1010 binary to decimal »: a base conversion
    if m:
        v = parse_math(m.group(1))
        if not getattr(v, "is_number", False):
            return False
        if v.is_Rational:
            res.interpretation(tex(parse_display(m.group(1))), m.group(1))
            res.pod(T("Développement décimal"), lambda: _repeating_decimal(v), primary=True)
            if not v.is_Integer:
                res.add(T("Fraction"), item(v))
            return True
        number_pods(v, m.group(1), res)
        return True
    m = re.match(r"^(?P<x>.+?)\s+(?:en|in|to|as|into|sous\s+forme\s+de)\s+(?:une\s+|a\s+)?(?:fraction(?:\s+irr[eé]ductible)?|"
                 r"rationnel|rational(?:\s+number)?|simplest\s+fraction)$", q, re.I)
    if m:
        body = m.group("x").strip()
        dec = re.fullmatch(r"-?\d*[.,]\d+", body)
        v = sp.Rational(body.replace(",", ".")) if dec else parse_math(body)
        if not getattr(v, "is_number", False):
            return False
        if v.is_Float:
            v = sp.nsimplify(v, rational=True)
        if not v.is_Rational:
            raise ParseError(T("Ce nombre est irrationnel : il ne s'écrit pas comme une fraction."))
        res.interpretation(tex(parse_display(body)) if not dec else body.replace(",", "."), body)
        res.add(T("Fraction irréductible"), item(v), primary=True)
        if dec:
            frac = body.replace(",", ".").lstrip("-").split(".")[1]
            k = len(frac)
            num = int(body.replace(",", ".").replace(".", "").replace("-", "") or 0)
            g = math.gcd(num, 10**k)
            sign = "-" if body.startswith("-") else ""
            res.add(T("Méthode"), [
                item(latex=rf"{body.replace(',', '.')} = \frac{{{sign}{num}}}{{{10**k}}}", text=f"{body} = {sign}{num}/{10**k}"),
                note(T("On simplifie par le PGCD %(g)s du numérateur et du dénominateur.", g=g)) if g > 1 else
                note(T("La fraction est déjà irréductible."))])
        if abs(v) > 1 and not v.is_Integer:
            w, rem = divmod(abs(v.p), v.q)
            sign = "-" if v < 0 else ""
            res.add(T("Fraction mixte"), item(latex=rf"{sign}{w}\tfrac{{{rem}}}{{{v.q}}}", text=f"{sign}{w} {rem}/{v.q}"))
        return True
    return False


_GREETING = re.compile(r"^(?:bonjour|bonsoir|salut|coucou|hello|hi|hey|merci|thanks|thank\s+you|"
                       r"qui\s+es[- ]tu|who\s+are\s+you|aide|help)(?:\s+symbolic)?\s*!*$", re.I)


def handle_greeting(q, res):
    if not _GREETING.match(q):
        return False
    res.add(T("Symbolic"), [note(T("Bonjour ! Je suis un moteur de calcul : posez une question de mathématiques, de "
                                   "sciences ou d'unités, en français ou en anglais.")),
                            note(examples_hint())], primary=True)
    return True


# ================================================================== analysis: extrema, areas, series, methods

def _one_var(text):
    """A function of one variable from text -> (f, x)."""
    text = _function_text(text)
    f = parse_math(text)
    if not isinstance(f, sp.Expr) or isinstance(f, sp.MatrixBase):
        raise ParseError(T("Une fonction d'une variable est attendue."))
    fs = f.free_symbols
    if len(fs) > 1:
        raise ParseError(T("Une fonction d'une variable est attendue."))
    x = next(iter(fs)) if fs else Symbol("x")
    return f, x, text


def _bounds(lo, hi):
    a = parse_math(re.sub(r"\b(?:infinity|infini|inf)\b|∞", "oo", lo))
    b = parse_math(re.sub(r"\b(?:infinity|infini|inf)\b|∞", "oo", hi))
    if not (a.is_real or a in (oo, -oo)) or not (b.is_real or b in (oo, -oo)) or not (a < b) == True:  # noqa: E712
        raise ParseError(T("Intervalle invalide."))
    return a, b


def _pt_tex(x, v):
    return rf"{tex(x)} = {tex(v)}", f"{x} = {txt(v)}"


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

    def radius():
        ratio = sp.simplify(sp.Abs(e.subs(n, n + 1) / e).subs(x, xp))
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
                note(T("Règle de d'Alembert : la série converge quand %(l)s < 1.", l=txt(L.subs(xp, sp.Abs(x)))))]

    res.pod(T("Rayon de convergence"), radius, budget=10, primary=True)
    R = holder.get("R")
    if R is not None and R not in (0, oo) and R.is_number:
        def interval():
            ends = []
            for pt in (-R, R):
                c = Sum(e.subs(x, pt), (n, start, oo)).is_convergent()
                ends.append(True if c in (S.true, True) else False if c in (S.false, False) else None)
            if None in ends:
                return item(latex=rf"\left] {tex(-R)}, {tex(R)} \right[ \subset I \subset \left[{tex(-R)}, {tex(R)}\right]",
                            text=f"]{txt(-R)}, {txt(R)}[ ⊂ I ⊂ [{txt(-R)}, {txt(R)}]")
            lb, rb = ("[" if ends[0] else "]"), ("]" if ends[1] else "[")
            return [item(latex=rf"I = \left{lb} {tex(-R)}, {tex(R)} \right{rb}", text=f"I = {lb}{txt(-R)}, {txt(R)}{rb}"),
                    note(T("En x = %(a)s la série %(u)s ; en x = %(b)s elle %(v)s.", a=txt(-R), b=txt(R),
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
        return item(latex=r[0], text=T("Tableau de variations de %(f)s", f=f_text))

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


def handle_newton(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:m[eé]thode\s+de\s+newton(?:[- ]raphson)?|newton(?:[- ]raphson)?(?:'s)?\s+method|"
                 r"newton(?:[- ]raphson)?)\s+(?:pour|sur|appliqu[eé]e\s+[aà]|for|on|to|de|of)?\s*(?P<b>.+)$", q, re.I)
    if not m:
        return False
    body = m.group("b").strip()
    x0 = None
    mx = re.search(r"\s*,?\s*(?:x_?0\s*=|en\s+partant\s+de\s+(?:x\s*=\s*)?|[aà]\s+partir\s+de\s+(?:x\s*=\s*)?|"
                   r"starting\s+(?:at|from)\s+(?:x\s*=\s*)?|depuis\s+(?:x\s*=\s*)?|avec\s+x_?0\s*=|with\s+x_?0\s*=|"
                   r"initial\s+guess\s+)\s*(?P<v>[^,]+)$", body, re.I)
    if mx:
        x0 = parse_math(mx.group("v"))
        body = body[:mx.start()].strip()
    rel = split_relation(body)
    if rel and rel[1] in ("=", "=="):
        f = parse_math(rel[0]) - parse_math(rel[2])
        shown = tex(parse_display(rel[0])) + " = " + tex(parse_display(rel[2]))
    else:
        f = parse_math(_function_text(body))
        shown = tex(parse_display(_function_text(body))) + " = 0"
    fs = f.free_symbols
    if len(fs) != 1:
        raise ParseError(T("Une équation en une variable est attendue."))
    x = next(iter(fs))
    df = sp.diff(f, x)
    F = sp.lambdify(x, f, "mpmath")
    DF = sp.lambdify(x, df, "mpmath")
    import mpmath
    mpmath.mp.dps = 30
    if x0 is None:
        x0 = S.One
        try:
            for guess in (1, 2, 0.5, -1, 3, -2, 0, 5, -5):
                if abs(DF(guess)) > 1e-8:
                    x0 = sp.nsimplify(guess)
                    break
        except Exception:
            pass
    res.interpretation(shown + rf",\quad {tex(x)}_0 = {tex(x0)}", f"{body}, {x}0 = {x0}")
    res.add(T("Formule d'itération"), item(latex=rf"{tex(x)}_{{k+1}} = {tex(x)}_k - \frac{{f({tex(x)}_k)}}{{f'({tex(x)}_k)}},"
                                               rf"\quad f'({tex(x)}) = {tex(df)}", text=f"x_(k+1) = x_k - f(x_k)/f'(x_k), f' = {txt(df)}"))
    xs = [mpmath.mpf(sp.N(x0, 30))]
    rows, converged = [], False
    for k in range(25):
        xk = xs[-1]
        fx, dfx = F(xk), DF(xk)
        rows.append((k, xk, fx))
        if dfx == 0:
            break
        nxt = xk - fx / dfx
        xs.append(nxt)
        if abs(nxt - xk) < mpmath.mpf(10)**-25 * max(1, abs(nxt)):
            rows.append((k + 1, nxt, F(nxt)))
            converged = True
            break
    if not converged:
        res.add(T("Racine approchée"), note(T("La méthode ne converge pas depuis ce point de départ ; essayez une autre valeur "
                                              "de x0.")), primary=True)
    else:
        root = xs[-1]
        res.add(T("Racine approchée"), item(latex=rf"{tex(x)} \approx {mpmath.nstr(root, 20)}", text=f"{x} ≈ {mpmath.nstr(root, 20)}"),
                primary=True)
        res.add(T("Convergence"), note(T("Convergence en %(k)s itérations.", k=len(rows) - 1)))
    lines = [r"k & " + tex(x) + r"_k & f(" + tex(x) + r"_k) \\ \hline"]
    for k, xk, fx in rows[:15]:
        lines.append(rf"{k} & {mpmath.nstr(xk, 16)} & {mpmath.nstr(fx, 4)} \\")
    res.add(T("Itérations"), item(latex=r"\begin{array}{r|l|l}" + " ".join(lines) + r"\end{array}",
                                  text=pick(" ; ", "; ").join(f"x{k} = {mpmath.nstr(xk, 16)}" for k, xk, _ in rows[:15])))
    pts = [(float(xk), float(fx), "") for _, xk, fx in rows[:6] if abs(float(fx)) < 1e6]
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)], points=pts))
    return True


_QUAD_METHODS = [
    ("trapz", r"(?:m[eé]thode\s+des\s+)?trap[eè]zes|trapezoid(?:al)?(?:\s+rule|\s+method)?|trapeze"),
    ("simpson", r"(?:m[eé]thode\s+de\s+)?simpson|simpson(?:'s)?(?:\s+rule|\s+method)?"),
    ("midpoint", r"(?:m[eé]thode\s+du\s+|m[eé]thode\s+des\s+)?(?:point\s+milieu|points\s+milieux|rectangles?\s+(?:m[eé]dians|"
                 r"milieux)|rectangles?)|midpoint(?:\s+rule|\s+method)?|rectangle\s+(?:rule|method)"),
]


def handle_quadrature(q, res):
    method = None
    for key, pat in _QUAD_METHODS:
        mm = re.search(rf"\s+(?:par|avec|selon|using|by|with|via)\s+(?:la\s+|the\s+)?(?:{pat})(?P<n>\s+(?:avec\s+|with\s+)?"
                       r"(?:n\s*=\s*\d+|\d+\s+(?:sous-intervalles|intervalles|subintervals|intervals|pas|steps|trap[eè]zes|"
                       r"rectangles|points)))?\s*$", q, re.I)
        if mm:
            method, rest, ntext = key, q[:mm.start()], mm.group("n")
            break
        mm = re.match(rf"^(?:la\s+|the\s+)?(?:{pat})\s+(?:pour|for|on|de|of|appliqu[eé]e?\s+[aà])?\s*(?P<r>.+)$", q, re.I)
        if mm:
            method, rest, ntext = key, mm.group("r"), None
            mn = re.search(r"\s*,?\s*(?:avec\s+|with\s+)?n\s*=\s*(\d+)\s*$", rest, re.I)
            if mn:
                ntext, rest = mn.group(0), rest[:mn.start()]
            break
    if not method:
        return False
    rest = re.sub(r"^(?:l['’]\s*)?(?:int[eé]grale|integral|integrate|∫)\s*(?:de\s+|of\s+)?", "", rest.strip(), flags=re.I)
    rest = re.sub(r"\s*d([a-z])\s*$", "", rest)
    body, var_name, lo, hi = extract_range(rest)
    if lo is None:
        raise ParseError(T("Précisez les bornes, par ex. « intégrale de x^2 de 0 à 1 par la méthode des trapèzes »."))
    f, x, f_text = _one_var(body)
    a, b = _bounds(lo, hi)
    if not (a.is_finite and b.is_finite):
        raise ParseError(T("Intervalle invalide."))
    n = int(re.search(r"\d+", ntext).group(0)) if ntext else 10
    if method == "simpson" and n % 2:
        n += 1
    n = max(1, min(n, 100000))
    import numpy as np
    fa, fb = float(a), float(b)
    xs = np.linspace(fa, fb, n + 1)
    fv = sp.lambdify(x, f, "numpy")
    ys = np.asarray(fv(xs), dtype=float) * np.ones_like(xs)
    h = (fb - fa) / n
    if method == "trapz":
        approx_ = h * (ys[0] / 2 + ys[1:-1].sum() + ys[-1] / 2)
        formula = r"T_n = h\left[\frac{f(a) + f(b)}{2} + \sum_{k=1}^{n-1} f(a + k h)\right]"
        name = T("Méthode des trapèzes")
    elif method == "simpson":
        approx_ = h / 3 * (ys[0] + ys[-1] + 4 * ys[1:-1:2].sum() + 2 * ys[2:-1:2].sum())
        formula = r"S_n = \frac{h}{3}\left[f(a) + 4\sum_{k\ \mathrm{impair}} f(x_k) + 2\sum_{k\ \mathrm{pair}} f(x_k) + f(b)\right]"
        name = T("Méthode de Simpson")
    else:
        mids = (xs[:-1] + xs[1:]) / 2
        approx_ = h * np.asarray(fv(mids), dtype=float).sum()
        formula = r"M_n = h \sum_{k=0}^{n-1} f\left(a + \left(k + \tfrac{1}{2}\right) h\right)"
        name = T("Méthode du point milieu")
    if not math.isfinite(approx_):
        raise ParseError(T("La fonction n'est pas définie sur tout l'intervalle."))
    J = Integral(parse_display(f_text), (x, a, b))
    res.interpretation(tex(J) + rf",\quad \text{{{name}}},\ n = {n}", f"{txt(J)}, {name}, n = {n}")
    res.add(T("Approximation"), item(latex=rf"\approx {float(approx_):.12g}", text=f"≈ {float(approx_):.12g}",
                                     caption=f"{name}, n = {n}, h = {h:.6g}"), primary=True)
    holder = {}

    def exact():
        v = sp.integrate(f, (x, a, b))
        if v.has(Integral):
            v = Integral(f, (x, a, b)).evalf(20)
        holder["v"] = v
        return eq_item(J, sp.simplify(v))

    res.pod(T("Valeur exacte"), exact, budget=8)
    if "v" in holder:
        err = abs(float(sp.N(holder["v"], 20)) - approx_)
        res.add(T("Erreur"), item(latex=rf"\left| I - I_n \right| \approx {err:.3g}", text=f"|I - I_n| ≈ {err:.3g}"))
    res.add(T("Formule"), item(latex=formula + rf",\quad h = \frac{{b - a}}{{n}}", text=name))
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(f_text)), f)],
                                                   xrange=(fa - 0.1 * (fb - fa), fb + 0.1 * (fb - fa)), fill=(fa, fb),
                                                   points=[(float(u), float(v), "") for u, v in zip(xs, ys)][:41]))
    return True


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


def paren_tex(v):
    """LaTeX of v, in parentheses when it is a sum or carries a minus sign: 4 · (−4), 6 − (−2), (n − 1) r, but 3 · 2x."""
    v = sp.sympify(v)
    if v.is_Add or (isinstance(v, sp.Expr) and v.could_extract_minus_sign()):
        return rf"\left({tex(v)}\right)"
    return tex(v)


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


# ================================================================== matrices: equations, projection, identity

def handle_matrix_equation(q, res):
    body = _strip_solve(q)
    m = re.match(r"^(?P<A>[\[{]\s*[\[{].+?[\]}]\s*[\]}])\s*\*?\s*(?P<X>[A-Za-z])\s*=\s*(?P<B>.+)$", body)
    side = "left"
    if not m:
        m = re.match(r"^(?P<X>[A-Za-z])\s*\*?\s*(?P<A>[\[{]\s*[\[{].+?[\]}]\s*[\]}])\s*=\s*(?P<B>.+)$", body)
        side = "right"
    if not m:
        return False
    A = parse_math(m.group("A"))
    B = parse_math(m.group("B"))
    if not isinstance(A, sp.MatrixBase):
        return False
    if not isinstance(B, sp.MatrixBase):
        vec = _vector(m.group("B"))
        if vec is None:
            raise ParseError(T("Le second membre doit être un vecteur ou une matrice."))
        B = vec
    if side == "left" and B.rows != A.rows and B.cols == A.rows and B.rows == 1:
        B = B.T
    name = m.group("X")
    res.interpretation((rf"{tex(A)}\, {name} = {tex(B)}" if side == "left" else rf"{name}\, {tex(A)} = {tex(B)}"),
                       f"{txt(A)} {name} = {txt(B)}" if side == "left" else f"{name} {txt(A)} = {txt(B)}")
    if side == "right":
        At, Bt = A.T, B.T
    else:
        At, Bt = A, B
    if At.rows != Bt.rows:
        raise ParseError(T("Dimensions incompatibles."))
    holder = {}

    def solve():
        if At.is_square and At.det() != 0:
            X = At.inv() * Bt
            holder["unique"] = True
            X = X.T if side == "right" else X
            return item(latex=rf"{name} = {tex(X)}", text=f"{name} = {txt(X)}")
        try:
            sol, params = At.gauss_jordan_solve(Bt)
        except ValueError:
            return note(T("Le système n'a pas de solution."))
        sol = sol.T if side == "right" else sol
        out = [item(latex=rf"{name} = {tex(sol)}", text=f"{name} = {txt(sol)}")]
        if params.shape[0]:
            out.append(note(T("Infinité de solutions : %(p)s sont des paramètres libres.", p=", ".join(str(p) for p in params))))
        return out

    res.pod(T("Solution"), solve, budget=8, primary=True)
    if holder.get("unique"):
        res.add(T("Méthode"), item(latex=(rf"{name} = A^{{-1}} B" if side == "left" else rf"{name} = B A^{{-1}}") +
                                   rf",\quad \det A = {tex(A.det())} \neq 0",
                                   text=(f"{name} = A⁻¹ B" if side == "left" else f"{name} = B A⁻¹") + f", det A = {txt(A.det())}"))
    if side == "left" and Bt.cols == 1 and At.cols <= 6:
        xs = sp.symbols(f"x1:{At.cols + 1}")
        eqs = [sp.Eq(sum(At[i, j] * xs[j] for j in range(At.cols)), Bt[i]) for i in range(At.rows)]
        pod = res.add(T("Système équivalent"), [item(e) for e in eqs])
        res.attach_steps(pod, lambda: st.system_steps(eqs, list(xs)))
    return True


def handle_projection(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:projection|projet[eé])\s+(?:orthogonale?\s+)?(?:de\s+|du\s+vecteur\s+|of\s+(?:the\s+vector\s+)?)?"
                 r"(?P<u>.+?)\s+(?:sur|onto|on)\s+(?:le\s+vecteur\s+|the\s+vector\s+)?(?P<v>.+)$", q, re.I)
    if not m:
        return False
    u, v = _vector(m.group("u")), _vector(m.group("v"))
    if u is None or v is None or u.shape != v.shape:
        return False
    vv = v.dot(v)
    if vv == 0:
        raise ParseError(T("On ne peut pas projeter sur le vecteur nul."))
    k = sp.simplify(u.dot(v) / vv)
    p = (k * v).applyfunc(sp.simplify)
    res.interpretation(rf"\operatorname{{proj}}_{{{tex(v.T)}}} {tex(u.T)}", f"proj_{txt(v.T)} {txt(u.T)}")
    res.add(T("Projection"), item(latex=tex(p.T), text=txt(p.T)), primary=True)
    res.add(T("Formule"), item(latex=rf"\operatorname{{proj}}_v u = \frac{{u \cdot v}}{{v \cdot v}}\, v = \frac{{{tex(u.dot(v))}}}"
                                     rf"{{{tex(vv)}}}\, v", text=f"proj = (u·v / v·v) v = {txt(u.dot(v))}/{txt(vv)} v"))
    res.add(T("Projection scalaire"), eq_item(Symbol("s"), sp.simplify(u.dot(v) / sp.sqrt(vv))))
    res.add(T("Composante orthogonale"), item(latex=tex((u - p).T.applyfunc(sp.simplify)), text=txt((u - p).T)))
    return True


def handle_special_matrix(q, res):
    m = re.match(r"^(?:la\s+|the\s+|an?\s+)?(?:matrice\s+(?P<fr>identit[eé]|unit[eé]|nulle|z[eé]ro)|(?P<en>identity|unit|zero|null)\s+matrix)"
                 r"\s*(?:de\s+taille\s+|d['’]\s*ordre\s+|of\s+(?:size|order)\s+|size\s+|order\s+)?(?P<n>\d+)(?:\s*[x×*]\s*(?P<m>\d+))?$",
                 q, re.I)
    if not m:
        return False
    n = int(m.group("n"))
    k = int(m.group("m") or n)
    if not (1 <= n <= 12 and 1 <= k <= 12):
        raise ParseError(T("Taille non prise en charge (12 au plus)."))
    word = (m.group("fr") or m.group("en")).lower()
    M = sp.zeros(n, k) if word.startswith(("nul", "z", "null")) else sp.eye(n, k)
    matrix_pods(M, txt(M), res)
    return True


# ================================================================== complex numbers: modulus, roots of unity

_COMPLEX_PARTS = [
    ("polar", r"module\s+et\s+(?:l['’]\s*)?argument|modulus\s+and\s+argument|argument\s+et\s+module"),
    ("abs", r"module|modulus|absolute\s+value"),
    ("arg", r"argument"),
    ("conj", r"conjugu[eé]|conjugate|complex\s+conjugate"),
    ("re", r"partie\s+r[eé]elle|real\s+part"),
    ("im", r"partie\s+imaginaire|imaginary\s+part"),
]


def handle_complex_parts(q, res):
    for key, pat in _COMPLEX_PARTS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        z = parse_math(m.group(1))
        if isinstance(z, sp.Expr) and z.free_symbols and key in ("re", "im", "conj", "abs") and (z.has(sp.I) or z.has(sp.exp)):
            real = {s_: Symbol(s_.name, real=True) for s_ in z.free_symbols}
            zr = z.subs(real)
            fn = {"abs": sp.Abs, "conj": sp.conjugate, "re": sp.re, "im": sp.im}[key]
            v = sp.simplify(fn(sp.expand_complex(zr)))
            title = {"abs": T("Module"), "conj": T("Conjugué"), "re": T("Partie réelle"), "im": T("Partie imaginaire")}[key]
            res.interpretation(tex(parse_display(m.group(1))), m.group(1))
            res.add(title, item(v), primary=True)
            res.add(T("Hypothèse"), note(T("Les variables %(v)s sont supposées réelles.", v=", ".join(sorted(map(str, real))))))
            if key in ("re", "im"):
                res.add(T("Forme algébrique"), item(sp.simplify(sp.re(sp.expand_complex(zr))) + sp.I * sp.simplify(sp.im(sp.expand_complex(zr)))))
            return True
        if not getattr(z, "is_number", False) or (key == "abs" and z.is_real):
            return False
        if key == "polar":
            res.interpretation(tex(parse_display(m.group(1))), m.group(1))
            r_, th = sp.simplify(sp.Abs(z)), sp.simplify(sp.arg(z))
            res.add(T("Module et argument"), [eq_item(Symbol("|z|"), r_, caption=T("Module")),
                                               eq_item(Symbol("arg z"), th, caption="Argument")], primary=True)
            _complex_pods(z, res)
            for pod in res.pods:
                if pod["title"] == T("Forme algébrique"):
                    pod["primary"] = False
            return True
        fn = {"abs": sp.Abs, "arg": sp.arg, "conj": sp.conjugate, "re": sp.re, "im": sp.im}[key]
        title = {"abs": T("Module"), "arg": "Argument", "conj": T("Conjugué"), "re": T("Partie réelle"),
                 "im": T("Partie imaginaire")}[key]
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        def part():
            v = sp.simplify(fn(z)) if key != "conj" else sp.expand(fn(z))
            exact = sp.re(v).is_Rational and sp.im(v).is_Rational
            return eq_item(Symbol({"abs": "|z|", "arg": "arg z", "conj": "z̄", "re": "Re z", "im": "Im z"}[key]), v,
                           with_approx=not exact)
        res.pod(title, part, primary=True)
        _complex_pods(z, res)
        for pod in res.pods:
            if pod["title"] == T("Forme algébrique"):
                pod["primary"] = False
        return True
    return False


_ROOT_ORDER = {"carr[eé]es?|square": 2, "cubiques?|cube|cubic": 3, "quatri[eè]mes?|fourth|4th": 4, "cinqui[eè]mes?|fifth|5th": 5,
               "sixi[eè]mes?|sixth|6th": 6}


def handle_nth_roots(q, res):
    m = re.match(r"^(?:les\s+|the\s+)?(?:racines\s+(?P<o1>[\w-]+)\s+(?:de\s+|du\s+|d['’]\s*)|(?P<o2>[\w-]+)\s+roots\s+of\s+)"
                 r"(?P<z>.+)$", q, re.I)
    if not m:
        return False
    word = (m.group("o1") or m.group("o2")).lower()
    n = None
    for pat, k in _ROOT_ORDER.items():
        if re.fullmatch(pat, word):
            n = k
            break
    if n is None:
        mm = re.fullmatch(r"(\d+)(?:-?i[eè]mes?|es?|[eè]mes?|st|nd|rd|th)", word)
        if not mm:
            return False
        n = int(mm.group(1))
    if not 2 <= n <= 24:
        raise ParseError(T("Ordre non pris en charge."))
    ztext = m.group("z").strip()
    unity = re.fullmatch(r"(?:l['’]\s*)?unit[eé]|unity", ztext, re.I)
    z = S.One if unity else parse_math(ztext)
    if not getattr(z, "is_number", False):
        return False
    w = Symbol("w")
    res.interpretation(rf"w^{{{n}}} = {tex(z)}", f"w^{n} = {txt(z)}")
    r, th = sp.Abs(z), sp.arg(z)

    def roots():
        out = []
        for k in range(n):
            root = sp.root(r, n) * sp.exp(sp.I * (th + 2 * sp.pi * k) / n)
            a = sp.expand_complex(root)
            alg = sp.simplify(sp.re(a)) + sp.I * sp.sqrtdenest(sp.simplify(sp.im(a)))
            polar_tex = rf"{tex(sp.root(r, n)) + ' ' if r != 1 else ''}e^{{i {tex(sp.simplify((th + 2 * sp.pi * k) / n))}}}"
            lt = rf"w_{{{k}}} = {polar_tex}"
            if sp.count_ops(alg) <= 12:
                lt += rf" = {tex(alg)}"
            out.append(item(latex=lt, text=f"w{k} = {txt(alg)}"))
        return out

    res.pod(T("Racines"), roots, budget=8, primary=True)
    res.add(T("Formule"), item(latex=r"w_k = \sqrt[n]{|z|}\; e^{i\,\frac{\arg z + 2k\pi}{n}},\quad k = 0, \ldots, n-1",
                               text="w_k = |z|^(1/n) e^(i (arg z + 2kπ)/n)"))

    def plot():
        import numpy as np
        rr = float(sp.root(r, n))
        pts = [(rr * math.cos((float(th) + 2 * math.pi * k) / n), rr * math.sin((float(th) + 2 * math.pi * k) / n)) for k in range(n)]
        ts = np.linspace(0, 2 * np.pi, 300)
        curves = [{"label": "", "t": ts, "x": rr * np.cos(ts), "y": rr * np.sin(ts)},
                  {"label": "", "t": np.arange(n + 1, dtype=float), "x": np.array([p[0] for p in pts + pts[:1]]),
                   "y": np.array([p[1] for p in pts + pts[:1]]), "color": 1}]
        out = plotting.curves_from_arrays("k", curves, xlabel="Re", ylabel="Im")
        if out:
            out["points"] = [{"x": p[0], "y": p[1], "label": f"w{k}"} for k, p in enumerate(pts)]
        return out

    res.pod(T("Dans le plan complexe"), plot)
    return True


# ================================================================== statistics: quartiles, coins, intervals, covariance

def _q_halves(vals):
    """Quartiles as medians of the lower and upper halves (the median itself excluded when n is odd)."""
    n = len(vals)
    lower, upper = vals[: n // 2], vals[(n + 1) // 2:]
    return _median(lower), _median(vals), _median(upper)


def _q_rank(vals):
    """French school convention: Q1 is the value of rank ⌈n/4⌉, Q3 the value of rank ⌈3n/4⌉."""
    n = len(vals)
    return vals[math.ceil(n / 4) - 1], _median(vals), vals[math.ceil(3 * n / 4) - 1]


def _q_linear(vals, p):
    """Linear interpolation between order statistics (spreadsheets, NumPy)."""
    n = len(vals)
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = min(lo + 1, n - 1)
    return vals[lo] + (h - lo) * (vals[hi] - vals[lo])


def handle_quartiles(q, res):
    m = _lead_cmd(q, r"quartiles?|[eé]cart\s+interquartile|interquartile\s+range|iqr|r[eé]sum[eé]\s+(?:en\s+)?cinq\s+nombres|"
                     r"five[- ]number\s+summary|bo[iî]te\s+[aà]\s+moustaches|box(?:\s+and\s+whisker)?\s*plot|"
                     r"(?P<pc>\d{1,2})(?:e|[eè]me|th|st|nd|rd)?\s+(?:centile|percentile)|d[eé]ciles?")
    if not m:
        return False
    nums = _number_list(m.groups()[-1])
    if not nums or len(nums) < 4:
        return False
    vals = sorted((sp.nsimplify(v, rational=True) if v.is_Float else v for v in nums), key=float)
    decimal = any(v.is_Float for v in nums)
    res.interpretation(r",\; ".join(tex(v) for v in nums), m.groups()[-1])

    def named(label, v):
        return _named(label, v, False, decimal)

    pc = m.groupdict().get("pc")
    if pc:
        p = int(pc)
        v = _q_linear(vals, sp.Rational(p, 100))
        res.add(T("Centile"), named(f"P{p}", v), primary=True)
        res.add(T("Méthode"), note(T("Interpolation linéaire entre les valeurs ordonnées.")))
        return True
    if re.match(r"(?:le\s+|les\s+|the\s+)?d[eé]ciles?", q, re.I):
        res.add(T("Déciles"), [named(f"D{k}", _q_linear(vals, sp.Rational(k, 10))) for k in range(1, 10)], primary=True)
        res.add(T("Méthode"), note(T("Interpolation linéaire entre les valeurs ordonnées.")))
        return True
    q1, med, q3 = _q_halves(vals)
    res.add(T("Quartiles"), [named("Q1", q1), named(T("médiane"), med), named("Q3", q3)], primary=True)
    res.add(T("Écart interquartile"), named("Q3 - Q1", q3 - q1))
    res.add(T("Résumé en cinq nombres"), [named("min", vals[0]), named("Q1", q1), named(T("médiane"), med), named("Q3", q3),
                                          named("max", vals[-1])])
    lo_fence, hi_fence = q1 - sp.Rational(3, 2) * (q3 - q1), q3 + sp.Rational(3, 2) * (q3 - q1)
    outliers = [v for v in vals if v < lo_fence or v > hi_fence]
    if outliers:
        res.add(T("Valeurs atypiques"), note(T("Hors de [Q1 - 1,5 IQR ; Q3 + 1,5 IQR] : %(v)s.",
                                               v=", ".join(_decimal(v)[1] if decimal else txt(v) for v in outliers))))
    r1, _, r3 = _q_rank(vals)
    l1, l3 = _q_linear(vals, sp.Rational(1, 4)), _q_linear(vals, sp.Rational(3, 4))
    res.add(T("Autres conventions"), [
        item(latex=rf"Q_1 = {_decimal(r1)[1] if decimal else tex(r1)},\ Q_3 = {_decimal(r3)[1] if decimal else tex(r3)}",
             text=f"Q1 = {txt(r1)}, Q3 = {txt(r3)}", caption=T("rang ⌈n/4⌉ et ⌈3n/4⌉ (lycée en France)")),
        item(latex=rf"Q_1 = {_decimal(l1)[1]},\ Q_3 = {_decimal(l3)[1]}", text=f"Q1 = {_decimal(l1)[1]}, Q3 = {_decimal(l3)[1]}",
             caption=T("interpolation linéaire (tableurs, NumPy)")),
        note(T("Les quartiles principaux sont les médianes des deux moitiés de la série."))])
    return True


_COIN_FACE = r"(?:piles?|faces?|heads?|tails?)"


def handle_coins(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:probabilit[eé]|probability|chances?)\s+(?:d['’]\s*obtenir|de\s+faire|d['’]\s*avoir|de|"
                 r"of\s+(?:getting\s+|flipping\s+)?|to\s+get\s+)?\s*(?P<c>exactement|au\s+moins|au\s+plus|plus\s+de|moins\s+de|"
                 r"exactly|at\s+least|at\s+most|more\s+than|fewer\s+than|less\s+than)?\s*(?P<k>\d+)\s+(?P<f>" + _COIN_FACE + r")\s+"
                 r"(?:sur|en|in|out\s+of|with|from|avec)\s+(?P<n>\d+)\s+(?:lancers?|lanc[eé]s|jets?|tirages?|flips?|tosses|throws|"
                 r"coin\s+(?:flips|tosses)|pi[eè]ces?|coins?)(?:\s+(?:d['’]\s*une\s+pi[eè]ce(?:\s+[eé]quilibr[eé]e)?|"
                 r"of\s+a\s+(?:fair\s+)?coin|de\s+pi[eè]ce))?$", q, re.I)
    if not m:
        return False
    k, n = int(m.group("k")), int(m.group("n"))
    if n > 10000 or k > n:
        raise ParseError(T("Valeurs incohérentes."))
    cond = (m.group("c") or "exactly").lower()
    kind = "ge" if cond in ("au moins", "at least") else "le" if cond in ("au plus", "at most") else \
        "gt" if cond in ("plus de", "more than") else "lt" if cond in ("moins de", "fewer than", "less than") else "eq"
    ks = {"eq": [k], "ge": range(k, n + 1), "le": range(0, k + 1), "gt": range(k + 1, n + 1), "lt": range(0, k)}[kind]
    ways = sum(sp.binomial(n, j) for j in ks)
    P = sp.Rational(ways, 2**n)
    face = m.group("f").lower()
    sym = {"eq": "=", "ge": r"\geq", "le": r"\leq", "gt": ">", "lt": "<"}[kind]
    res.interpretation(rf"X \sim \mathcal{{B}}({n},\ \tfrac{{1}}{{2}}),\quad P(X {sym} {k})",
                       f"X ~ B({n}, 1/2), P(X {sym.replace(chr(92) + 'geq', '≥').replace(chr(92) + 'leq', '≤')} {k})")
    res.add(T("Probabilité"), item(latex=rf"P(X {sym} {k}) = {tex(P)} \approx {float(P):.6g}",
                                   text=f"P = {P} ≈ {float(P):.6g}"), primary=True)
    res.add(T("Dénombrement"), item(latex=(rf"\frac{{\binom{{{n}}}{{{k}}}}}{{2^{{{n}}}}} = \frac{{{ways}}}{{{2**n}}}" if kind == "eq" else
                                           rf"\frac{{{ways}}}{{2^{{{n}}}}} = \frac{{{ways}}}{{{2**n}}}"),
                                    text=f"{ways}/{2**n}"))
    res.add(T("Modèle"), note(T("X compte les « %(f)s » en %(n)s lancers indépendants d'une pièce équilibrée : loi binomiale "
                                "de paramètres n = %(n)s et p = 1/2.", f=face, n=n)))
    if n <= 40:
        xs = list(range(n + 1))
        ys = [float(sp.Rational(sp.binomial(n, j), 2**n)) for j in xs]
        res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "k", "aria": T("Distribution"),
                                             "xrange": [-0.5, n + 0.5], "x": xs, "series": [{"label": "P(X = k)", "y": ys}],
                                             "yrange": [0, max(ys) * 1.1]}})
    return True


def _num_after(words, text):
    m = re.search(rf"(?:{words})\s*(?:=|:|de|of|est|is)?\s*(-?\d+(?:[.,]\d+)?)", text, re.I)
    return sp.Rational(m.group(1).replace(",", ".")) if m else None


def handle_confidence_interval(q, res):
    if not re.match(r"^(?:l['’]\s*|un\s+|the\s+|a\s+)?(?:\d+(?:[.,]\d+)?\s*%\s+)?(?:intervalle\s+de\s+confiance|confidence\s+interval|IC)\b",
                    q, re.I):
        return False
    from scipy import stats as sst
    level = None
    ml = re.search(r"(\d+(?:[.,]\d+)?)\s*%", q)
    if ml:
        level = sp.Rational(ml.group(1).replace(",", ".")) / 100
    level = level or sp.Rational(95, 100)
    if not 0 < level < 1:
        raise ParseError(T("Niveau de confiance invalide."))
    n = _num_after(r"\bn|taille(?:\s+de\s+l['’]\s*[eé]chantillon)?|effectif|sample\s+size", q)
    p_hat = _num_after(r"proportion|fr[eé]quence|p̂|p\s*chapeau|\bp\b", q)
    mean = _num_after(r"moyenne|mean|x̄|x\s*barre|\bm\b", q)
    sd = _num_after(r"[eé]cart[- ]type|standard\s+deviation|\bsd\b|\bs\b|σ|sigma", q)
    known = re.search(r"σ|sigma|connu|known|population", q, re.I) is not None
    if n is None or not n.is_Integer or n < 2:
        raise ParseError(T("Précisez la taille de l'échantillon, par ex. « n = 25 »."))
    alpha = 1 - level
    if p_hat is not None and mean is None:
        if not 0 <= p_hat <= 1:
            p_hat = p_hat / 100
        z = sst.norm.ppf(1 - float(alpha) / 2)
        se = math.sqrt(float(p_hat) * (1 - float(p_hat)) / int(n))
        lo, hi = float(p_hat) - z * se, float(p_hat) + z * se
        res.interpretation(rf"\hat p = {_decimal(p_hat)[1]},\ n = {n},\ {float(level) * 100:g}\,\%", f"p = {p_hat}, n = {n}")
        res.add(T("Intervalle de confiance"), item(latex=rf"\left[{lo:.4f},\ {hi:.4f}\right]", text=f"[{lo:.4f}, {hi:.4f}]"),
                primary=True)
        res.add(T("Formule"), item(latex=rf"\hat p \pm z_{{{1 - float(alpha) / 2:g}}} \sqrt{{\frac{{\hat p(1-\hat p)}}{{n}}}},"
                                         rf"\quad z \approx {z:.4f}", text=f"p ± z √(p(1-p)/n), z ≈ {z:.4f}"))
        if int(n) * float(p_hat) < 5 or int(n) * (1 - float(p_hat)) < 5:
            res.add(T("Remarque"), note(T("n p ou n (1 - p) est inférieur à 5 : l'approximation normale est peu fiable.")))
        return True
    if mean is None or sd is None:
        raise ParseError(T("Précisez la moyenne et l'écart type, par ex. « moyenne 10 écart type 2 n = 25 »."))
    if known:
        crit = sst.norm.ppf(1 - float(alpha) / 2)
        law, crit_tex = T("loi normale (écart type connu)"), rf"z \approx {crit:.4f}"
    else:
        crit = sst.t.ppf(1 - float(alpha) / 2, int(n) - 1)
        law, crit_tex = T("loi de Student à %(d)s degrés de liberté", d=int(n) - 1), rf"t_{{{int(n) - 1}}} \approx {crit:.4f}"
    se = float(sd) / math.sqrt(int(n))
    lo, hi = float(mean) - crit * se, float(mean) + crit * se
    res.interpretation(rf"\bar x = {_decimal(mean)[1]},\ s = {_decimal(sd)[1]},\ n = {n},\ {float(level) * 100:g}\,\%",
                       f"x̄ = {mean}, s = {sd}, n = {n}")
    res.add(T("Intervalle de confiance"), item(latex=rf"\left[{lo:.6g},\ {hi:.6g}\right]", text=f"[{lo:.6g}, {hi:.6g}]"),
            primary=True)
    res.add(T("Formule"), item(latex=rf"\bar x \pm {crit_tex} \cdot \frac{{s}}{{\sqrt{{n}}}},\quad \frac{{s}}{{\sqrt n}} \approx {se:.6g}",
                               text=f"x̄ ± {crit:.4f} × s/√n"))
    res.add(T("Méthode"), note(T("Quantile de la %(l)s.", l=law)))
    res.add(T("Marge d'erreur"), item(latex=rf"\pm {crit * se:.6g}", text=f"± {crit * se:.6g}"))
    return True


def handle_covariance(q, res):
    m = re.match(r"^(?:la\s+|le\s+|the\s+)?(?P<k>covariance|corr[eé]lation|coefficient\s+de\s+corr[eé]lation(?:\s+lin[eé]aire)?|"
                 r"correlation(?:\s+coefficient)?|pearson(?:\s+correlation)?)\s+(?:de\s+|entre\s+|of\s+|between\s+|des\s+s[eé]ries\s+)?"
                 r"(?P<a>[\[{(][^\]})]+[\]})])\s*(?:et|and|,)\s*(?P<b>[\[{(][^\]})]+[\]})])$", q, re.I)
    if not m:
        return False
    xs, ys = _number_list(m.group("a")), _number_list(m.group("b"))
    if not xs or not ys or len(xs) != len(ys):
        raise ParseError(T("Deux séries de même longueur sont attendues."))
    xs = [sp.nsimplify(v, rational=True) if v.is_Float else v for v in xs]
    ys = [sp.nsimplify(v, rational=True) if v.is_Float else v for v in ys]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    res.interpretation(rf"x = ({', '.join(tex(v) for v in xs)}),\ y = ({', '.join(tex(v) for v in ys)})",
                       f"x = {m.group('a')}, y = {m.group('b')}")
    cov_p, cov_s = cxy / n, cxy / (n - 1)
    r = sp.simplify(cxy / sp.sqrt(sxx * syy)) if sxx and syy else None
    first = m.group("k").lower().startswith("cov")
    res.add(T("Covariance"), [_named(T("covariance"), cov_p), _named(T("covariance (échantillon)"), cov_s)], primary=first)
    if r is not None:
        rv = float(r)
        strength = T("très forte") if abs(rv) >= 0.9 else T("forte") if abs(rv) >= 0.7 else T("modérée") if abs(rv) >= 0.4 else \
            T("faible")
        res.add(T("Corrélation"), [_named("r", r), _named("R²", sp.simplify(r**2)),
                                   note(T("Corrélation linéaire %(s)s, %(d)s.", s=strength,
                                          d=T("positive") if rv > 0 else T("négative") if rv < 0 else T("nulle")))],
                primary=not first)
    res.add(T("Moyennes"), [_named("x̄", mx), _named("ȳ", my)])
    return True


# ================================================================== finance: interest, loans, present value

_RATE = r"(?P<rate>\d+(?:[.,]\d+)?)\s*(?:%|pour\s*cent|percent)"
_YEARS = r"(?P<t>\d+(?:[.,]\d+)?)\s*(?P<tu>ans?|ann[eé]es?|years?|yrs?|mois|months?)"
_FREQ = {
    r"mensuel(?:le)?(?:ment)?|monthly|par\s+mois|chaque\s+mois|every\s+month": 12,
    r"trimestriel(?:le)?(?:ment)?|quarterly|par\s+trimestre": 4,
    r"semestriel(?:le)?(?:ment)?|semi-?annual(?:ly)?|twice\s+a\s+year": 2,
    r"annuel(?:le)?(?:ment)?|annually|yearly|par\s+an|chaque\s+ann[eé]e": 1,
    r"quotidien(?:ne)?(?:ment)?|daily|par\s+jour|chaque\s+jour": 365,
    r"hebdomadaire(?:ment)?|weekly|par\s+semaine": 52,
    r"continu(?:e|ment)?|continuously|en\s+continu": 0,
}


def _money_amount(s):
    s = s.strip()
    mult = 1
    mk = re.search(r"\s*([kKM])\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?\s*$", s)
    if mk:
        mult = 1000 if mk.group(1).lower() == "k" else 10**6
        s = s[:mk.start()] + s[mk.end():]
    v = _amount(s)
    return None if v is None else v * mult


def _fmt_money(v, latex=False):
    """1234567.891 -> « 1 234 567,89 » (French) or « 1,234,567.89 »; LaTeX-safe separators with latex=True."""
    v = float(v)
    whole, frac = f"{abs(v):.2f}".split(".")
    groups = []
    while len(whole) > 3:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    groups.insert(0, whole)
    fr = pick("fr", "en") == "fr"
    if latex:
        sep, dec = (r"\,", "{,}") if fr else ("{,}", ".")
    else:
        sep, dec = ("\u202f", ",") if fr else (",", ".")
    return ("-" if v < 0 else "") + sep.join(groups) + dec + frac


def _years(m):
    t = sp.Rational(m.group("t").replace(",", "."))
    return t / 12 if re.match(r"mois|months?", m.group("tu"), re.I) else t


def _freq(text):
    for pat, k in _FREQ.items():
        if re.search(pat, text, re.I):
            return k
    return 1


def handle_compound_interest(q, res):
    simple = re.search(r"int[eé]r[eê]ts?\s+simples?|simple\s+interest", q, re.I) is not None
    if not re.search(r"int[eé]r[eê]ts?\s+(?:compos[eé]s|simples?|continus)|compound\s+interest|simple\s+interest|placement|plac[eé]s?|"
                     r"compounding|compounded|capitalisation\s+continue|"
                     r"[eé]pargne|valeur\s+(?:acquise|future)|future\s+value|capital\s+(?:final|acquis)|invest(?:ed|ment|ir)?|"
                     r"capitalis", q, re.I):
        return False
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    amt = re.search(r"(?:^|\s|de\s+|of\s+|on\s+)(?P<a>[$€£]?\s*\d[\d\s,.]*?(?:\s*[kKM])?)\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?"
                    r"(?=\s+(?:à|a|at|au|plac[eé]s?|invested|pendant|sur|for|over|with|avec|,)|\s*$)", q, re.I)
    if not (rate and years and amt):
        return False
    P = _money_amount(amt.group("a"))
    if P is None or P <= 0:
        return False
    r = sp.Rational(rate.group("rate").replace(",", ".")) / 100
    t = _years(years)
    k = _freq(q)
    if simple:
        A = P * (1 + r * t)
        formula = r"A = P\,(1 + r\,t)"
    elif k == 0:
        A = P * sp.exp(r * t)
        formula = r"A = P\,e^{r t}"
    else:
        A = P * (1 + r / k) ** (k * t)
        formula = rf"A = P\left(1 + \frac{{r}}{{{k}}}\right)^{{{k} t}}" if k > 1 else r"A = P\,(1 + r)^{t}"
    res.interpretation(rf"P = {_fmt_money(P, True)},\ r = {float(r) * 100:g}\,\%,\ t = {float(t):g}",
                       f"P = {_fmt_money(P)}, r = {float(r) * 100:g} %, t = {float(t):g}")
    res.add(T("Valeur acquise"), item(latex=rf"A \approx {_fmt_money(A, True)}", text=f"A ≈ {_fmt_money(A)}"), primary=True)
    res.add(T("Intérêts gagnés"), item(latex=rf"A - P \approx {_fmt_money(A - P, True)}", text=f"A - P ≈ {_fmt_money(A - P)}"))
    res.add(T("Formule"), item(latex=formula + rf",\quad r = {_decimal(r)[1]},\ t = {float(t):g}", text=formula))
    if not simple:
        eff = (sp.exp(r) - 1) if k == 0 else (1 + r / k) ** k - 1
        if k != 1:
            res.add(T("Taux effectif annuel"), item(latex=rf"\approx {float(eff) * 100:.4f}\,\%", text=f"≈ {float(eff) * 100:.4f} %"))
        dbl = math.log(2) / math.log(1 + float(eff))
        res.add(T("Temps de doublement"), [item(latex=rf"\approx {dbl:.2f}" + T(r"\ \text{ans}"), text=f"≈ {dbl:.2f} " + T("ans")),
                                           note(T("Règle de 72 : 72 / %(r)s ≈ %(v)s ans.", r=f"{float(r) * 100:g}",
                                                  v=f"{72 / (float(r) * 100):.1f}"))])
    years_n = int(math.ceil(float(t)))
    if 1 <= years_n <= 60:
        step = 1 if years_n <= 12 else 5
        def value(y):
            y = sp.Integer(y)
            return P * (1 + r * y) if simple else (P * sp.exp(r * y) if k == 0 else P * (1 + r / k) ** (k * y))
        rows = [item(latex=rf"{T(r'\text{Année}')}\ {y} : {_fmt_money(value(y), True)}", text=f"{y}{colon()}{_fmt_money(value(y))}")
                for y in list(range(step, years_n + 1, step)) + ([years_n] if years_n % step else [])]
        res.add(T("Évolution"), rows[:15])
        import numpy as np
        ys = np.linspace(0, float(t), 200)
        if simple:
            vals = float(P) * (1 + float(r) * ys)
        elif k == 0:
            vals = float(P) * np.exp(float(r) * ys)
        else:
            vals = float(P) * (1 + float(r) / k) ** (k * ys)
        series = [(T("valeur acquise"), vals)]
        if not simple:
            series.append((T("intérêts simples"), float(P) * (1 + float(r) * ys)))
        res.add(T("Tracé"), plotting.arrays_line_plot("t", ys, series))
    return True


def handle_loan(q, res):
    if not re.search(r"mensualit[eé]s?|pr[eê]t|emprunt|cr[eé]dit|hypoth[eè]que|loan|mortgage|monthly\s+payment|amortissement|"
                     r"amortization", q, re.I):
        return False
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    amt = re.search(r"(?P<a>[$€£]?\s*\d[\d\s,.]*?(?:\s*[kKM])?)\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?"
                    r"(?=\s+(?:à|a|at|au|loan|mortgage|sur|over|for|pendant|,)|\s*$)", q, re.I)
    if not (rate and years and amt):
        return False
    P = _money_amount(amt.group("a"))
    if P is None or P <= 0:
        return False
    r = sp.Rational(rate.group("rate").replace(",", ".")) / 100
    t = _years(years)
    n = int(round(float(t * 12)))
    if not 1 <= n <= 1200:
        raise ParseError(T("Durée non prise en charge."))
    i = r / 12
    M = P / n if i == 0 else P * i / (1 - (1 + i) ** (-n))
    total = M * n
    res.interpretation(rf"P = {_fmt_money(P, True)},\ r = {float(r) * 100:g}\,\%,\ n = {n}" + T(r"\ \text{mois}"),
                       f"P = {_fmt_money(P)}, r = {float(r) * 100:g} %, n = {n}")
    res.add(T("Mensualité"), item(latex=rf"M \approx {_fmt_money(M, True)}", text=f"M ≈ {_fmt_money(M)}"), primary=True)
    res.add(T("Coût total"), [item(latex=rf"{T(r'\text{total remboursé}')} \approx {_fmt_money(total, True)}",
                                   text=f"{T('total remboursé')} ≈ {_fmt_money(total)}"),
                              item(latex=rf"{T(r'\text{intérêts}')} \approx {_fmt_money(total - P, True)}",
                                   text=f"{T('intérêts')} ≈ {_fmt_money(total - P)}")])
    res.add(T("Formule"), item(latex=r"M = P\,\frac{i}{1 - (1 + i)^{-n}},\quad i = \frac{r}{12} = " + f"{float(i):.6g}",
                               text="M = P i / (1 - (1 + i)^-n), i = r/12"))
    bal, rows, years_n = float(P), [], int(math.ceil(n / 12))
    fi, fM = float(i), float(M)
    balances, interest_cum = [bal], []
    for y in range(1, years_n + 1):
        int_y = princ_y = 0.0
        for _ in range(min(12, n - (y - 1) * 12)):
            it = bal * fi
            int_y += it
            princ_y += fM - it
            bal -= fM - it
        balances.append(max(bal, 0.0))
        rows.append((y, int_y, princ_y, max(bal, 0.0)))
    shown = rows if len(rows) <= 12 else rows[:5] + rows[-5:]
    lines = [T(r"\text{année} & \text{intérêts} & \text{capital} & \text{restant dû}") + r" \\ \hline"]
    for k_, (y, a_, b_, c_) in enumerate(shown):
        if len(rows) > 12 and k_ == 5:
            lines.append(r"\vdots & \vdots & \vdots & \vdots \\")
        lines.append(rf"{y} & {_fmt_money(a_, True)} & {_fmt_money(b_, True)} & {_fmt_money(c_, True)} \\")
    res.add(T("Tableau d'amortissement"), item(latex=r"\begin{array}{r|r|r|r}" + " ".join(lines) + r"\end{array}",
                                               text=pick(" ; ", "; ").join(f"{y}{colon()}{_fmt_money(c_)}" for y, _, _, c_ in rows[:12])))
    import numpy as np
    res.add(T("Capital restant dû"), plotting.arrays_line_plot(T("année"), np.arange(0, years_n + 1, dtype=float),
                                                              [(T("capital restant dû"), np.array(balances))]))
    return True


def handle_present_value(q, res):
    if not re.search(r"valeur\s+actuelle|valeur\s+actualis[eé]e|present\s+value|discounted\s+value|actualis", q, re.I):
        return False
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    amt = re.search(r"(?:de|of|d['’])\s*(?P<a>[$€£]?\s*\d[\d\s,.]*?(?:\s*[kKM])?)\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?(?=\s)", q, re.I)
    if not (rate and years and amt):
        return False
    F = _money_amount(amt.group("a"))
    if F is None:
        return False
    r = sp.Rational(rate.group("rate").replace(",", ".")) / 100
    t = _years(years)
    k = _freq(q) if re.search("|".join(_FREQ), q, re.I) else 1
    PV = F * sp.exp(-r * t) if k == 0 else F / (1 + r / k) ** (k * t)
    res.interpretation(rf"F = {_fmt_money(F, True)},\ r = {float(r) * 100:g}\,\%,\ t = {float(t):g}",
                       f"F = {_fmt_money(F)}, r = {float(r) * 100:g} %, t = {float(t):g}")
    res.add(T("Valeur actuelle"), item(latex=rf"V_0 \approx {_fmt_money(PV, True)}", text=f"V0 ≈ {_fmt_money(PV)}"), primary=True)
    res.add(T("Formule"), item(latex=r"V_0 = \frac{F}{(1 + r)^{t}}" if k == 1 else
                               (r"V_0 = F e^{-r t}" if k == 0 else rf"V_0 = F \left(1 + \frac{{r}}{{{k}}}\right)^{{-{k} t}}"),
                               text="V0 = F / (1 + r)^t"))
    res.add(T("Facteur d'actualisation"), item(latex=rf"\approx {float(PV / F):.6f}", text=f"≈ {float(PV / F):.6f}"))
    return True


# ================================================================== chemistry

def _species(text):
    """A formula or a common name -> (formula, counts), or None."""
    t = text.strip()
    t0 = re.sub(r"^(?:l['’]\s*|le\s+|la\s+|les\s+|du\s+|de\s+l['’]\s*|de\s+la\s+|d['’]\s*|the\s+)", "", t, flags=re.I).strip()
    name = chem.NAMES.get(t0.lower())
    formula = name or t0
    if not re.match(r"^[A-Z(\[]", formula):
        return None
    try:
        return formula, chem.parse_formula(formula)
    except chem.FormulaError:
        return None


def _mass_items(formula, counts):
    order = chem.element_order(counts, formula)
    M = chem.molar_mass(counts)
    rows = []
    for e in order:
        n = counts[e]
        part = chem.ATOMIC_WEIGHTS[e] * n
        rows.append(item(latex=rf"\mathrm{{{e}}}\ :\ {n} \times {chem.ATOMIC_WEIGHTS[e]:g} = {part:.3f}\ \text{{g/mol}}\quad "
                               rf"({100 * part / M:.2f}\,\%)",
                         text=f"{e}{colon()}{n} × {chem.ATOMIC_WEIGHTS[e]:g} = {part:.3f} g/mol ({100 * part / M:.2f} %)"))
    return rows


def handle_chemistry(q, res):
    # balance a reaction
    m = re.match(r"^(?:[eé]quilibr(?:er|e|ez)|ajust(?:er|e|ez)|balance(?:r)?|pond[eé]rer)\s+(?:l['’]\s*[eé]quation\s+(?:chimique\s+|"
                 r"de\s+(?:la\s+)?r[eé]action\s+)?|la\s+r[eé]action\s+|the\s+(?:chemical\s+)?(?:equation|reaction)\s+)?:?\s*(?P<r>.+)$", q, re.I)
    bare = False
    if not m and re.search(r"->|→|⟶|=>|⇌", q) and re.search(r"[A-Z][a-z]|[A-Z]\d|\d[A-Z]|[A-Z]{2}", q):
        m, bare = re.match(r"^(?P<r>.+)$", q), True
    if m and re.search(r"->|→|⟶|=>|⇌|<=>|=", m.group("r")):
        sides = chem.split_reaction(m.group("r"))
        if not sides:
            return False
        try:
            counts = [chem.parse_formula(s) for s in sides[0] + sides[1]]
        except chem.FormulaError:
            if bare:
                return False
            raise ParseError(T("Formule chimique non reconnue."))
        coeffs, dim = chem.balance(*sides)
        lhs = " + ".join(chem.formula_latex(s) for s in sides[0])
        rhs = " + ".join(chem.formula_latex(s) for s in sides[1])
        res.interpretation(rf"{lhs} \longrightarrow {rhs}", " + ".join(sides[0]) + " → " + " + ".join(sides[1]))
        if coeffs is None:
            res.add(T("Équation équilibrée"), note(T("Aucun équilibrage n'existe : vérifiez les formules.") if dim == 0 else
                                                  T("Plusieurs équilibrages indépendants existent : la réaction est une "
                                                    "combinaison de réactions plus simples.")), primary=True)
            return True
        nr = len(sides[0])

        def side(names, cs):
            return " + ".join((str(c) if c != 1 else "") + chem.formula_latex(s) for s, c in zip(names, cs))

        def side_t(names, cs):
            return " + ".join((f"{c} " if c != 1 else "") + s for s, c in zip(names, cs))

        res.add(T("Équation équilibrée"), item(latex=rf"{side(sides[0], coeffs[:nr])} \longrightarrow {side(sides[1], coeffs[nr:])}",
                                               text=f"{side_t(sides[0], coeffs[:nr])} → {side_t(sides[1], coeffs[nr:])}"),
                primary=True)
        elements = []
        for s, c in zip(sides[0] + sides[1], counts):
            for e in chem.element_order(c, s):
                if e not in elements:
                    elements.append(e)
        rows = []
        for e in elements:
            left = sum(k * c.get(e, 0) for k, c in zip(coeffs[:nr], counts[:nr]))
            right = sum(k * c.get(e, 0) for k, c in zip(coeffs[nr:], counts[nr:]))
            rows.append(item(latex=rf"\mathrm{{{e}}}\ :\ {left} = {right}", text=f"{e}{colon()}{left} = {right}"))
        res.add(T("Bilan des atomes"), rows)
        masses = [chem.molar_mass(c) for c in counts]
        ml = sum(k * mm for k, mm in zip(coeffs[:nr], masses[:nr]))
        mr = sum(k * mm for k, mm in zip(coeffs[nr:], masses[nr:]))
        res.add(T("Masses molaires"), [item(latex=rf"M({chem.formula_latex(s)}) = {mm:.3f}\ \text{{g/mol}}",
                                            text=f"M({s}) = {mm:.3f} g/mol") for s, mm in zip(sides[0] + sides[1], masses)]
                + [note(T("Conservation de la masse : %(a)s g = %(b)s g.", a=f"{ml:.3f}", b=f"{mr:.3f}"))])
        return True
    # amount of substance: moles <-> grams
    m = re.match(r"^(?:combien\s+de\s+moles?\s+(?:dans|y\s+a-t-il\s+dans)|nombre\s+de\s+moles?\s+(?:dans|de)|quantit[eé]\s+de\s+"
                 r"mati[eè]re\s+(?:dans|de)|how\s+many\s+moles?\s+(?:are\s+)?(?:in|of)|moles?\s+(?:in|of))\s+(?P<g>\d+(?:[.,]\d+)?)\s*"
                 r"(?P<u>g|kg|mg|grammes?|grams?)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+)$", q, re.I) or \
        re.match(r"^(?P<g>\d+(?:[.,]\d+)?)\s*(?P<u>g|kg|mg|grammes?|grams?)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+?)\s+"
                 r"(?:en|in|to|into)\s+(?:moles?|mol)$", q, re.I)
    if m:
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        g = float(m.group("g").replace(",", ".")) * {"kg": 1000, "mg": 0.001}.get(m.group("u").lower(), 1)
        M = chem.molar_mass(counts)
        n = g / M
        res.interpretation(rf"n = \frac{{m}}{{M}},\quad m = {g:g}\ \text{{g}},\ {chem.formula_latex(formula)}", f"n = m/M, {g:g} g {formula}")
        res.add(T("Quantité de matière"), item(latex=rf"n \approx {n:.6g}\ \text{{mol}}", text=f"n ≈ {n:.6g} mol"), primary=True)
        res.add(T("Calcul"), item(latex=rf"n = \frac{{{g:g}}}{{{M:.3f}}}", text=f"n = {g:g} / {M:.3f}"))
        res.add(T("Nombre d'entités"), item(latex=rf"N = n\, N_A \approx {n * 6.02214076e23:.4e}".replace("e+", r" \times 10^{") + "}",
                                            text=f"N ≈ {n * 6.02214076e23:.4e}"))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:masse|mass)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<n>\d+(?:[.,]\d+)?)\s*(?:moles?|mol)\s+"
                 r"(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+)$", q, re.I) or \
        re.match(r"^(?P<n>\d+(?:[.,]\d+)?)\s*(?:moles?|mol)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+?)\s+(?:en|in|to|into)\s+"
                 r"(?:grammes?|grams?|g)$", q, re.I)
    if m:
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        n = float(m.group("n").replace(",", "."))
        M = chem.molar_mass(counts)
        res.interpretation(rf"m = n\,M,\quad n = {n:g}\ \text{{mol}},\ {chem.formula_latex(formula)}", f"m = n M, {n:g} mol {formula}")
        res.add(T("Masse"), item(latex=rf"m \approx {n * M:.6g}\ \text{{g}}", text=f"m ≈ {n * M:.6g} g"), primary=True)
        res.add(T("Calcul"), item(latex=rf"m = {n:g} \times {M:.3f}", text=f"m = {n:g} × {M:.3f}"))
        return True
    # molar mass / composition
    m = re.match(r"^(?:la\s+|the\s+)?(?:masse\s+molaire(?:\s+mol[eé]culaire)?|masse\s+mol[eé]culaire|molar\s+mass|molecular\s+(?:weight|mass)|"
                 r"formula\s+weight|M|composition(?:\s+(?:massique|[eé]l[eé]mentaire|centésimale|en\s+masse))?|"
                 r"(?:mass\s+)?percent(?:age)?\s+composition|elemental\s+composition)\s*(?:de\s+|du\s+|des\s+|d['’]\s*|of\s+)?"
                 r"\(?(?P<s>[^()]+(?:\([^()]*\)\d*[^()]*)*)\)?$", q, re.I)
    if m:
        if m.group(0).strip().startswith("M") and not re.match(r"^M\s*\(", q):
            if not re.match(r"^(?:masse|molar|molecular|formula|composition|percent|mass|elemental|la\s|the\s)", q, re.I):
                return False
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        M = chem.molar_mass(counts)
        radio = [e for e in counts if e in chem.RADIOACTIVE]
        res.interpretation(rf"M\left({chem.formula_latex(formula)}\right)", f"M({formula})")
        res.add(T("Masse molaire"), item(latex=rf"M \approx {M:.3f}\ \text{{g/mol}}", text=f"M ≈ {M:.3f} g/mol"), primary=True)
        res.add(T("Composition"), _mass_items(formula, counts))
        hill = sorted(counts, key=lambda e: (e != "C", e != "H" if "C" in counts else False, e))
        res.add(T("Formule brute"), item(latex=r"\mathrm{" + "".join(e + (f"_{{{counts[e]}}}" if counts[e] > 1 else "") for e in hill) + "}",
                                         text="".join(e + (str(counts[e]) if counts[e] > 1 else "") for e in hill)))
        notes = [note(T("Masses atomiques standard (IUPAC, valeurs abrégées)."))]
        if radio:
            notes.append(note(T("Pour %(e)s, sans isotope stable, on prend le nombre de masse de l'isotope le plus stable.",
                                e=", ".join(radio))))
        res.add(T("Remarque"), notes)
        return True
    return False


# ================================================================== vector fields, slope fields, parametric surfaces

def _field_grid(P, Q, X, Y, R=3.0, n=15):
    import numpy as np
    fP = plotting._vectorize([X, Y], P)
    fQ = plotting._vectorize([X, Y], Q)
    xs = np.linspace(-R, R, n)
    arrows = []
    with np.errstate(all="ignore"):
        for yv in xs:
            for xv in xs:
                u, v = complex(fP(xv, yv)), complex(fQ(xv, yv))
                if abs(u.imag) > 1e-9 or abs(v.imag) > 1e-9 or not (math.isfinite(u.real) and math.isfinite(v.real)):
                    continue
                arrows.append([round(float(xv), 6), round(float(yv), 6), round(u.real, 6), round(v.real, 6)])
    return arrows


def handle_vector_field(q, res):
    m = re.match(r"^(?:tracer\s+|plot\s+|dessiner\s+)?(?:le\s+|un\s+|the\s+|a\s+)?(?:champ\s+(?:de\s+vecteurs|vectoriel)|vector\s+field)\s*"
                 r"(?:de\s+|of\s+|F\s*(?:\(\s*x\s*,\s*y\s*\))?\s*=\s*)?(?P<f>.+)$", q, re.I)
    slope = None
    if not m:
        slope = re.match(r"^(?:tracer\s+|plot\s+)?(?:le\s+|un\s+|the\s+|a\s+)?(?:champ\s+(?:de\s+(?:directions|pentes|tangentes))|"
                         r"slope\s+field|direction\s+field)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(?:l['’]\s*[eé]quation\s+|the\s+equation\s+)?"
                         r"(?P<e>.+)$", q, re.I)
        if not slope:
            return False
    X, Y = Symbol("x"), Symbol("y")
    if slope:
        text = slope.group("e").strip()
        mm = re.match(r"^(?:y'|dy/dx|y\s*'|\\frac\{dy\}\{dx\})\s*=\s*(.+)$", text)
        if not mm:
            raise ParseError(T("Une équation de la forme y' = f(x, y) est attendue."))
        F = parse_math(mm.group(1))
        if not F.free_symbols <= {X, Y}:
            raise ParseError(T("Une équation de la forme y' = f(x, y) est attendue."))
        res.interpretation(rf"y' = {tex(F)}", f"y' = {txt(F)}")

        def plot():
            import numpy as np
            arrows = _field_grid(S.One + 0 * X, F, X, Y, R=3, n=17)
            curves = []
            f_num = sp.lambdify((X, Y), F, "numpy")
            for y0 in np.linspace(-2.5, 2.5, 6):
                for direction in (1, -1):
                    xs, ys = [0.0], [float(y0)]
                    h = 0.02 * direction
                    for _ in range(160):
                        xk, yk = xs[-1], ys[-1]
                        try:
                            k1 = f_num(xk, yk)
                            k2 = f_num(xk + h / 2, yk + h / 2 * k1)
                            k3 = f_num(xk + h / 2, yk + h / 2 * k2)
                            k4 = f_num(xk + h, yk + h * k3)
                            yn = yk + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
                        except (ZeroDivisionError, OverflowError, ValueError):
                            break
                        if not math.isfinite(float(yn)) or abs(yn) > 6:
                            break
                        xs.append(xk + h)
                        ys.append(float(yn))
                    if direction < 0:
                        xs, ys = xs[::-1], ys[::-1]
                    curves.append({"x": [round(v, 5) for v in xs], "y": [round(v, 5) for v in ys]})
            return {"type": "field", "xlabel": "x", "ylabel": "y", "xrange": [-3.3, 3.3], "yrange": [-3.3, 3.3],
                    "arrows": arrows, "normalize": True, "curves": curves, "aria": T("Champ de pentes")}

        res.pod(T("Champ de pentes"), plot, budget=8, primary=True)
        res.add(T("Lecture"), note(T("En chaque point, le segment a pour pente f(x, y) ; les courbes sont des solutions "
                                     "approchées (méthode de Runge-Kutta).")))
        return True
    comps = _field(m.group("f").strip())
    if not comps or len(comps) != 2:
        raise ParseError(T("Un champ du plan est attendu, par ex. « champ de vecteurs (y, -x) »."))
    P, Q = comps
    if not (P.free_symbols | Q.free_symbols) <= {X, Y}:
        raise ParseError(T("Les composantes doivent dépendre de x et y."))
    res.interpretation(rf"\vec F(x, y) = \left({tex(P)},\ {tex(Q)}\right)", f"F = ({txt(P)}, {txt(Q)})")
    res.pod(T("Champ de vecteurs"), lambda: {"type": "field", "xlabel": "x", "ylabel": "y", "xrange": [-3.4, 3.4],
                                             "yrange": [-3.4, 3.4], "arrows": _field_grid(P, Q, X, Y, R=3, n=13),
                                             "aria": T("Champ de vecteurs")}, budget=6, primary=True)
    div = sp.simplify(sp.diff(P, X) + sp.diff(Q, Y))
    rot = sp.simplify(sp.diff(Q, X) - sp.diff(P, Y))
    res.add(T("Divergence et rotationnel"), [item(latex=rf"\nabla \cdot \vec F = {tex(div)}", text=f"div F = {txt(div)}"),
                                             item(latex=rf"\frac{{\partial Q}}{{\partial x}} - \frac{{\partial P}}{{\partial y}} = {tex(rot)}",
                                                  text=f"rot F = {txt(rot)}")])
    if rot == 0:
        def potential():
            phi = sp.integrate(P, X)
            phi += sp.integrate(sp.simplify(Q - sp.diff(phi, Y)), Y)
            return [item(latex=rf"\varphi(x, y) = {tex(sp.simplify(phi))} + C", text=f"φ = {txt(sp.simplify(phi))} + C"),
                    note(T("Le rotationnel est nul : le champ dérive d'un potentiel (sur un domaine simplement connexe)."))]
        res.pod(T("Potentiel"), potential, budget=6)
    return True


def handle_parametric_surface(q, res):
    m = re.match(r"^(?:tracer\s+|plot\s+|dessiner\s+|draw\s+)?(?:la\s+|une\s+|the\s+|a\s+)?(?:surface\s+param[eé]tr[eé]e|"
                 r"parametric\s+surface|surface\s+param[eé]trique|(?:parametric\s+)?plot3d)\s*(?:de\s+|of\s+)?(?P<f>\(.+\))"
                 r"(?P<r>.*)$", q, re.I)
    if not m:
        return False
    comps = _field(m.group("f"))
    if not comps or len(comps) != 3:
        raise ParseError(T("Trois composantes (x(u,v), y(u,v), z(u,v)) sont attendues."))
    syms = sorted(set().union(*(c.free_symbols for c in comps)), key=str)
    if len(syms) != 2:
        raise ParseError(T("Deux paramètres sont attendus, par ex. u et v."))
    u, v = syms
    ranges = {str(u): (0, 2 * sp.pi), str(v): (0, sp.pi)}
    if str(u) in ("s", "t") or str(v) in ("s", "t"):
        ranges = {str(u): (-2, 2), str(v): (-2, 2)}
    for mm in re.finditer(r"\b([a-z])\s*(?:=|∈|in|dans|de|from)\s*\[?\s*([^,\]]+?)\s*(?:,|\.\.|à|to)\s*([^,\]]+?)\s*\]?(?=\s*(?:,|et|and|$))",
                          m.group("r"), re.I):
        if mm.group(1) in ranges:
            ranges[mm.group(1)] = (parse_math(mm.group(2)), parse_math(mm.group(3)))
    res.interpretation(rf"\left({', '.join(tex(c) for c in comps)}\right),\quad " +
                       rf"{tex(u)} \in \left[{tex(ranges[str(u)][0])}, {tex(ranges[str(u)][1])}\right],\ "
                       rf"{tex(v)} \in \left[{tex(ranges[str(v)][0])}, {tex(ranges[str(v)][1])}\right]",
                       f"({', '.join(txt(c) for c in comps)})")
    res.pod(T("Surface 3D"), lambda: plotting.parametric_surface(u, v, comps, ranges[str(u)], ranges[str(v)]), budget=8,
            primary=True)
    return True


# ================================================================== p5: function definitions « f(x) = …, f(3) »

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


# ================================================================== p5: sums of the first integers, area under a curve

_FIRST_KIND = [
    (r"entiers?\s+(?:naturels?\s+)?impairs|nombres?\s+impairs|odd\s+(?:numbers|integers)", lambda k: 2 * k - 1),
    (r"entiers?\s+(?:naturels?\s+)?pairs|nombres?\s+pairs|even\s+(?:numbers|integers)", lambda k: 2 * k),
    (r"carr[eé]s(?:\s+parfaits)?|squares|perfect\s+squares", lambda k: k ** 2),
    (r"cubes", lambda k: k ** 3),
    (r"entiers(?:\s+naturels)?(?:\s+non\s+nuls)?|nombres(?:\s+entiers)?|naturels|(?:positive\s+|natural\s+)?integers|"
     r"(?:natural|counting|whole)\s+numbers|numbers", lambda k: k),
]


def handle_first_sums(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|of\s+the|of)\s+(\d+)\s+(?:premiers?|first)\s+(.+?)$", q, re.I)
    if not m:
        m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|of\s+the|of)\s+(?:premiers?|first)\s+(\d+)\s+(.+?)$", q, re.I)
    if m:
        n, kind = int(m.group(1)), m.group(2)
        for pat, fn in _FIRST_KIND:
            if re.fullmatch(pat, kind, re.I):
                k = Symbol("k")
                return handle_sum(f"sum {fn(k)} for k from 1 to {n}", res)
        return False
    # sum of i from 1 to 100 (the summation variable is the only letter)
    m = re.match(r"^(?:la\s+|the\s+)?(somme|sum|produit|product)\s+(?:of|de|des|du)\s+(.+?)\s+(?:from|de|entre|pour\s+[a-z]\s+de)\s+"
                 r"(\S+)\s+(?:to|à|a|et|and|jusqu'à)\s+(\S+)$", q, re.I)
    if m and not re.search(r"\b(?:for|pour)\b|,", m.group(2)):
        letters = set(re.findall(r"(?<![A-Za-z])[a-z](?![A-Za-z])", m.group(2)))
        cands = [c for c in letters if c in "ijkmnpqrstx"]
        e = parse_math(m.group(2), exclude=set(cands[:1]))           # « sum of i »: i is the index, not √−1
        syms = sorted(e.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return False
        return handle_sum(f"{m.group(1)} {m.group(2)} for {syms[0]} from {m.group(3)} to {m.group(4)}", res)
    return False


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


# ================================================================== p5: numbers

_FRACTION_WORDS = {"moitie": sp.Rational(1, 2), "half": sp.Rational(1, 2), "tiers": sp.Rational(1, 3),
                   "third": sp.Rational(1, 3), "quart": sp.Rational(1, 4), "quarter": sp.Rational(1, 4),
                   "double": S(2), "triple": S(3), "twice": S(2)}


def handle_fraction_of(q, res):
    """« 2/3 de 90 », « la moitié de 45 », « a third of 90 »."""
    low = strip_accents(q.lower())
    m = re.match(r"^(?:(?:la|le|un|une|a|the)\s+)?(moitie|half|tiers|third|quart|quarter|double|triple|twice)\s+(?:de\s+|d'\s*|of\s+)?"
                 r"(\d+(?:[.,]\d+)?)$", low)
    if m:
        frac, value = _FRACTION_WORDS[m.group(1)], sp.Rational(m.group(2).replace(",", "."))
        label = m.group(1)
    else:
        m = re.match(r"^(\d+\s*/\s*\d+|\d+[.,]\d+)\s+(?:de|of|d')\s*(\d+(?:[.,]\d+)?)$", low)
        if not m:
            return False
        frac, value = sp.Rational(m.group(1).replace(",", ".").replace(" ", "")), sp.Rational(m.group(2).replace(",", "."))
        label = None
    r = frac * value
    res.interpretation(rf"{tex(frac)} \times {tex(value)}", f"{frac} × {value}")
    res.add(T("Résultat"), item(latex=tex(r) + ("" if r.is_Integer else rf" \approx {num_str(r, 10)[0]}"),
                                text=str(r) + ("" if r.is_Integer else f" ≈ {num_str(r, 10)[0]}")), primary=True)
    return True


def _int_arg(text):
    v = parse_math(text)
    if not getattr(v, "is_Integer", False):
        raise ParseError(T("Un nombre entier est attendu."))
    return v


def handle_integer_functions(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:factorielle|factorial)\s+(?:de\s+|of\s+|d'\s*)?(.+)$", q, re.I)
    if m:
        n = _int_arg(m.group(1))
        if n < 0 or n > 5000:
            raise ParseError(T("Factorielle définie ici pour 0 ≤ n ≤ 5000."))
        number_pods(sp.factorial(n), f"{n}!", res)
        return True
    m = re.match(r"^(?:le\s+|the\s+)?(?:nombre\s+de\s+chiffres|number\s+of\s+digits)\s+(?:de\s+|of\s+|in\s+|d'\s*|du\s+nombre\s+)?(.+)$",
                 q, re.I)
    if m:
        n = _int_arg(m.group(1))
        k = len(str(abs(int(n))))
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        res.add(T("Nombre de chiffres"), item(latex=str(k), text=str(k)), primary=True)
        if k > 30:
            res.add(T("Ordre de grandeur"), item(latex=r"\approx " + tex(sp.N(n, 15)), text=str(sp.N(n, 15))))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:somme\s+des\s+chiffres|sum\s+of\s+(?:the\s+)?digits|digit\s+sum)\s+(?:de\s+|of\s+|in\s+|d'\s*|du\s+nombre\s+)?"
                 r"(.+)$", q, re.I)
    if m:
        n = _int_arg(m.group(1))
        digits = [int(c) for c in str(abs(int(n)))]
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        res.add(T("Somme des chiffres"), item(latex=str(sum(digits)), text=str(sum(digits))), primary=True)
        if len(digits) <= 40:
            res.add(T("Calcul"), item(latex=" + ".join(map(str, digits)) + f" = {sum(digits)}",
                                      text=" + ".join(map(str, digits)) + f" = {sum(digits)}"))
        return True
    m = (re.match(r"^(?:les\s+)?(\d+)\s+premiers\s+nombres\s+premiers$", q, re.I)
         or re.match(r"^(?:the\s+)?first\s+(\d+)\s+primes?(?:\s+numbers)?$", q, re.I)
         or re.match(r"^(?:liste\s+des\s+)?nombres\s+premiers\s+(?:inf[eé]rieurs\s+[aà]|jusqu'à|plus\s+petits\s+que)\s+(\d+)$()",
                     q, re.I)
         or re.match(r"^(?:list\s+of\s+)?primes?(?:\s+numbers)?\s+(?:less\s+than|below|under|up\s+to)\s+(\d+)$()", q, re.I))
    if m:
        n = int(m.group(1))
        if n > 2000 and m.lastindex == 1 or n > 10**6:
            raise ParseError(T("Nombre trop grand."))
        ps = list(sp.primerange(2, n + 1)) if m.lastindex == 2 else [sp.prime(k) for k in range(1, n + 1)]
        shown = ps[:300]
        res.interpretation(T(r"\text{%(n)s premiers nombres premiers}", n=n) if m.lastindex == 1
                           else T(r"\text{nombres premiers} \leq %(n)s", n=n),
                           T("%(n)s premiers nombres premiers", n=n) if m.lastindex == 1 else T("nombres premiers ≤ %(n)s", n=n))
        res.add(T("Résultat"), item(latex=", ".join(map(str, shown)) + (r", \ldots" if len(ps) > 300 else ""),
                                    text=", ".join(map(str, shown)) + (", …" if len(ps) > 300 else "")), primary=True)
        if m.lastindex == 2:
            res.add(T("Nombre de nombres premiers"), item(latex=str(len(ps)), text=str(len(ps))))
        return True
    m = (re.match(r"^(?:le\s+)?(\d+)\s*(?:e|[eè]me|i[eè]me)\s+(?:nombre|terme)\s+de\s+(?:la\s+suite\s+de\s+)?fibonacci$", q, re.I)
         or re.match(r"^(?:the\s+)?(\d+)(?:st|nd|rd|th)\s+fibonacci(?:\s+number)?$", q, re.I)
         or re.match(r"^fibonacci\s*(?:\(\s*(\d+)\s*\)|\s+(?:de\s+|of\s+)?(\d+))$", q, re.I))
    if m:
        n = int(m.group(1) or m.group(2))
        if n > 20000:
            raise ParseError(T("Rang trop grand."))
        F = sp.fibonacci(n)
        res.interpretation(rf"F_{{{n}}}", T("%(k)s nombre de Fibonacci", k=_ordinal(n)))
        res.add(T("Résultat"), item(latex=f"F_{{{n}}} = {F}", text=f"F({n}) = {F}"), primary=True)
        if n <= 30:
            seq = [sp.fibonacci(k) for k in range(n + 1)]
            res.add(T("Suite"), item(latex=", ".join(map(str, seq)), text=", ".join(map(str, seq)),
                                     caption=T("F₀ à F%(n)s", n=n)))
        res.add(T("Formule de Binet"), item(latex=r"F_n = \frac{\varphi^n - (1-\varphi)^n}{\sqrt{5}},\quad "
                                                  r"\varphi = \frac{1+\sqrt{5}}{2}", text="F(n) = (φ^n − (1 − φ)^n)/√5"))
        return True
    m = (re.match(r"^(.+?)\s+est[- ]il\s+(?:un\s+)?(?:nombre\s+)?parfait$", q, re.I)
         or re.match(r"^is\s+(.+?)\s+a\s+perfect\s+number$", q, re.I))
    if m:
        n = _int_arg(m.group(1))
        if n <= 0 or n > 10**15:
            raise ParseError(T("Un entier positif est attendu."))
        ds = sp.divisors(n)[:-1]
        s = sum(ds)
        verdict = T("Oui : %(n)s est un nombre parfait.", n=n) if s == n else T("Non : %(n)s n'est pas un nombre parfait.", n=n)
        res.interpretation(tex(n), str(n))
        res.add(T("Résultat"), note(verdict), primary=True)
        if len(ds) <= 40:
            res.add(T("Diviseurs stricts"), item(latex=" + ".join(map(str, ds)) + f" = {s}", text=" + ".join(map(str, ds)) + f" = {s}"))
        res.add(T("Définition"), note(T("Un nombre est parfait s'il est égal à la somme de ses diviseurs stricts "
                                       "(6, 28, 496, 8128…).")))
        return True
    m = re.match(r"^(?:(?:le\s+|the\s+)?triangle\s+de\s+pascal|pascal(?:'s)?\s+triangle)(?:\s+(?:jusqu'à\s+la\s+ligne|"
                 r"(?:à|a|avec|with|de|of)\s+|up\s+to\s+row|to\s+row|rows?|lignes?)?\s*(\d+)?\s*(?:lignes|rows)?)?$", q, re.I)
    if m:
        n = int(m.group(1) or 6)
        if n > 20:
            raise ParseError(T("Au plus 20 lignes."))
        rows = [[sp.binomial(i, j) for j in range(i + 1)] for i in range(n + 1)]
        res.interpretation(T(r"\text{Triangle de Pascal, lignes 0 à %(n)s}", n=n), T("Triangle de Pascal, lignes 0 à %(n)s", n=n))
        body = r" \\ ".join(r"\quad ".join(map(str, r)) for r in rows)
        res.add(T("Triangle de Pascal"), item(latex=r"\begin{array}{c}" + body + r"\end{array}",
                                             text="\n".join(" ".join(map(str, r)) for r in rows)), primary=True)
        res.add(T("Propriété"), item(latex=r"\binom{n}{k} = \binom{n-1}{k-1} + \binom{n-1}{k}",
                                     text="C(n, k) = C(n−1, k−1) + C(n−1, k)", caption=T("Formule de Pascal")))
        return True
    m = (re.match(r"^(?:la\s+)?notation\s+scientifique\s+(?:de\s+|du\s+nombre\s+|d'\s*)?(.+)$", q, re.I)
         or re.match(r"^(.+?)\s+(?:en|in|to)\s+(?:notation\s+scientifique|scientific\s+notation|[eé]criture\s+scientifique)$", q, re.I)
         or re.match(r"^scientific\s+notation\s+(?:of|for)\s+(.+)$", q, re.I))
    if m:
        raw = m.group(1).strip().replace(" ", "")
        v = sp.Rational(raw.replace(",", ".")) if re.fullmatch(r"-?\d*[.,]?\d+(?:e-?\d+)?", raw, re.I) else parse_math(m.group(1))
        if not (getattr(v, "is_number", False) and v.is_real) or v == 0:
            raise ParseError(T("Un nombre réel non nul est attendu."))
        from decimal import Decimal
        d = Decimal(str(v.p)) / Decimal(str(v.q)) if v.is_Rational else Decimal(str(sp.N(v, 20)))
        sign, digits, exp = d.normalize().as_tuple()
        k = len(digits) + exp - 1
        mant = d.normalize().scaleb(-k)
        mant_s = format(mant.normalize(), "f")[:20]
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        res.add(T("Notation scientifique"), item(latex=rf"{mant_s} \times 10^{{{k}}}", text=f"{mant_s} × 10^{k}"), primary=True)
        res.add(T("Ingénieur"), item(latex=rf"{format(d.scaleb(-(3 * (k // 3))).normalize(), 'f')} \times 10^{{{3 * (k // 3)}}}",
                                     text=f"{format(d.scaleb(-(3 * (k // 3))).normalize(), 'f')} × 10^{3 * (k // 3)}"))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:moyenne\s+pond[eé]r[eé]e|weighted\s+(?:mean|average))\s+(?:de\s+|des\s+(?:notes\s+)?|of\s+)?(.+?)\s+"
                 r"(?:avec\s+(?:les\s+)?(?:coefficients?|poids)|with\s+(?:the\s+)?(?:weights?|coefficients?)|coefficients?|weights?)\s+(.+)$",
                 q, re.I)
    if m:
        vals = [parse_math(p) for p in re.split(r"\s*[,;]\s*|\s+(?:et|and)\s+", m.group(1).strip()) if p]
        ws = [parse_math(p) for p in re.split(r"\s*[,;]\s*|\s+(?:et|and)\s+", m.group(2).strip()) if p]
        if len(vals) != len(ws) or len(vals) < 2:
            raise ParseError(T("Il faut autant de coefficients que de valeurs."))
        vals = [sp.nsimplify(v, rational=True) for v in vals]
        ws = [sp.nsimplify(w, rational=True) for w in ws]
        if sum(ws) == 0:
            raise ParseError(T("La somme des coefficients est nulle."))
        r = sum(v * w for v, w in zip(vals, ws)) / sum(ws)
        num = " + ".join(f"{tex(w)} \\times {tex(v)}" for v, w in zip(vals, ws))
        res.interpretation(T(r"\text{moyenne pondérée}"), T("moyenne pondérée"))
        res.add(T("Résultat"), item(latex=tex(r) + ("" if r.is_Integer else rf" \approx {num_str(r, 10)[0]}"),
                                    text=str(r) + ("" if r.is_Integer else f" ≈ {num_str(r, 10)[0]}")), primary=True)
        res.add(T("Calcul"), item(latex=rf"\frac{{{num}}}{{{' + '.join(tex(w) for w in ws)}}} = \frac{{{tex(sum(v * w for v, w in zip(vals, ws)))}}}"
                                        rf"{{{tex(sum(ws))}}}", text=f"({' + '.join(f'{w}×{v}' for v, w in zip(vals, ws))}) / {sum(ws)}"))
        return True
    return False


_MATH_CONSTANTS = [
    (r"(?:le\s+)?nombre\s+d'or|golden\s+ratio|(?:the\s+)?golden\s+(?:number|mean)|phi|φ|divine\s+proportion",
     lambda: T("Nombre d'or"), sp.GoldenRatio, r"\varphi",
     lambda: [item(latex=r"\varphi = \frac{1+\sqrt{5}}{2}", text="φ = (1 + √5)/2", caption=T("Forme exacte")),
              item(latex=r"\varphi^2 = \varphi + 1,\qquad \frac{1}{\varphi} = \varphi - 1", text="φ² = φ + 1, 1/φ = φ − 1",
                   caption=T("Propriétés")),
              item(latex=r"\lim_{n\to\infty} \frac{F_{n+1}}{F_n} = \varphi", text="lim F(n+1)/F(n) = φ",
                   caption=T("Suite de Fibonacci"))]),
    (r"(?:la\s+)?constante\s+d'euler(?:[- ]mascheroni)?|euler[- ]mascheroni(?:\s+constant)?|(?:the\s+)?euler's\s+constant|"
     r"(?:the\s+)?euler(?:[- ]gamma)?\s+constant|(?:le\s+)?gamma\s+d'euler|euler[- ]?gamma",
     lambda: T("Constante d'Euler-Mascheroni"), sp.EulerGamma, r"\gamma",
     lambda: [item(latex=r"\gamma = \lim_{n\to\infty}\left(\sum_{k=1}^{n} \frac{1}{k} - \ln n\right)",
                   text="γ = lim (1 + 1/2 + … + 1/n − ln n)", caption=T("Définition")),
              note(T("À ne pas confondre avec le nombre d'Euler e ≈ 2,71828 (base du logarithme népérien)."))]),
    (r"(?:le\s+)?nombre\s+d'euler|euler's\s+number|(?:the\s+)?number\s+e|(?:le\s+)?nombre\s+e|constante\s+de\s+n[eé]per",
     lambda: T("Nombre d'Euler e"), sp.E, "e",
     lambda: [item(latex=r"e = \lim_{n\to\infty}\left(1+\frac{1}{n}\right)^n = \sum_{k=0}^{\infty} \frac{1}{k!}",
                   text="e = lim (1 + 1/n)^n = Σ 1/k!", caption=T("Définition"))]),
    (r"(?:la\s+)?constante\s+de\s+catalan|catalan(?:'s)?\s+constant",
     lambda: T("Constante de Catalan"), sp.Catalan, "G",
     lambda: [item(latex=r"G = \sum_{k=0}^{\infty} \frac{(-1)^k}{(2k+1)^2}", text="G = Σ (−1)^k/(2k+1)²",
                   caption=T("Définition"))]),
    (r"(?:la\s+)?constante\s+d'ap[eé]ry|ap[eé]ry(?:'s)?\s+constant",
     lambda: T("Constante d'Apéry"), sp.zeta(3), r"\zeta(3)",
     lambda: [item(latex=r"\zeta(3) = \sum_{k=1}^{\infty} \frac{1}{k^3}", text="ζ(3) = Σ 1/k³", caption=T("Définition"))]),
]


def handle_math_constant(q, res):
    low = re.sub(r"^(?:what\s+is\s+|quelle\s+est\s+|quel\s+est\s+|valeur\s+(?:de\s+|du\s+)?|value\s+of\s+)", "", q.lower().strip().rstrip("?"))
    low = low.replace("’", "'")
    for pat, name, value, sym, extra in _MATH_CONSTANTS:
        if re.fullmatch(pat, low):
            res.interpretation(rf"\text{{{name()}}}\;({sym})", name())
            res.add(T("Valeur"), item(latex=rf"{sym} \approx {sp.N(value, 50)}", text=f"{_sym_text(sym)} ≈ {sp.N(value, 50)}"),
                    primary=True)
            res.add(T("Propriétés"), extra())
            return True
    return False


_OUT_OF_SCOPE = re.compile(
    r"^(?:(?:quelle?\s+est\s+|what\s+is\s+|who\s+is\s+|qui\s+est\s+)?(?:la\s+|le\s+|l'\s*|the\s+)?)?"
    r"(?:superficie\s+(?:du|de\s+la|de\s+l'|des)|pr[eé]sident|president|"
    r"m[eé]t[eé]o|weather|temp[eé]rature\s+[aà]|monnaie|currency|langue\s+officielle|official\s+language|"
    r"hauteur\s+de\s+la\s+tour|height\s+of\s+the\s+(?:eiffel|empire)|altitude\s+du|date\s+de\s+naissance|birthday\s+of|"
    r"cours\s+(?:de\s+l'|du)\s*(?:action|euro|dollar|bitcoin)|stock\s+price|prix\s+du|"
    r"plus\s+haute?s?\s+(?:sommets?|montagnes?|pics?)|(?:sommet|montagne|pic)s?\s+(?:le|la|les)\s+plus\s+haute?s?|"
    r"(?:highest|tallest)\s+(?:mountains?|peaks?|summits?)|plus\s+longs?\s+(?:fleuves?|rivi[eè]res?)|longest\s+rivers?|"
    r"plus\s+grands?\s+(?:lacs?|d[eé]serts?|oc[eé]ans?|[iî]les?)|(?:largest|biggest)\s+(?:lakes?|deserts?|oceans?|islands?))\b", re.I)


def handle_out_of_scope(q, res):
    if _OUT_OF_SCOPE.match(q.strip()):
        raise ParseError(T("Symbolic est un moteur de calcul : en dehors de la géographie (pays, villes, population, "
                           "PIB, distances), il ne contient pas de données encyclopédiques (météo, actualité, "
                           "dirigeants, monnaies…)."))
    return False


# ================================================================== p5: everyday physics

_G0 = sp.Rational("9.80665")
_GRAVITY = {"lune": sp.Rational("1.62"), "moon": sp.Rational("1.62"), "mars": sp.Rational("3.71"),
            "jupiter": sp.Rational("24.79"), "venus": sp.Rational("8.87"), "vénus": sp.Rational("8.87"),
            "mercure": sp.Rational("3.7"), "mercury": sp.Rational("3.7"), "soleil": sp.Rational(274), "sun": sp.Rational(274)}
_PHYS_UNITS = {
    "kg": ("m", 1), "g": ("m", sp.Rational(1, 1000)), "mg": ("m", sp.Rational(1, 10**6)), "t": ("m", 1000),
    "tonnes": ("m", 1000), "tonne": ("m", 1000),
    "m": ("l", 1), "cm": ("l", sp.Rational(1, 100)), "mm": ("l", sp.Rational(1, 1000)), "km": ("l", 1000),
    "mètres": ("l", 1), "metres": ("l", 1), "meters": ("l", 1), "mètre": ("l", 1), "meter": ("l", 1),
    "s": ("t", 1), "ms": ("t", sp.Rational(1, 1000)), "min": ("t", 60), "h": ("t", 3600), "secondes": ("t", 1),
    "seconds": ("t", 1), "heures": ("t", 3600), "hours": ("t", 3600), "minutes": ("t", 60),
    "m/s": ("v", 1), "km/h": ("v", sp.Rational(5, 18)), "km/s": ("v", 1000), "mph": ("v", sp.Rational("0.44704")),
    "m/s^2": ("a", 1), "m/s²": ("a", 1), "m/s2": ("a", 1),
    "v": ("U", 1), "kv": ("U", 1000), "mv": ("U", sp.Rational(1, 1000)), "volts": ("U", 1), "volt": ("U", 1),
    "a": ("I", 1), "ma": ("I", sp.Rational(1, 1000)), "ampères": ("I", 1), "amperes": ("I", 1), "amps": ("I", 1),
    "ω": ("R", 1), "ohm": ("R", 1), "ohms": ("R", 1), "kω": ("R", 1000), "kohm": ("R", 1000), "kohms": ("R", 1000),
    "w": ("P", 1), "kw": ("P", 1000), "watts": ("P", 1),
    "j": ("E", 1), "kj": ("E", 1000), "kwh": ("E", 3600000),
    "n": ("F", 1),
}
_PHYS_TOKEN = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*"
                         r"(m\s*/\s*s(?:\^?2|²)|km\s*/\s*h|km\s*/\s*s|kwh|kw|kv|kohms?|kω|mph|kg|mg|ms|ma|mv|min|"
                         r"tonnes?|m[eè]tres?|meters?|secondes|seconds|heures|hours|minutes|volts?|amp[eè]res|amps|ohms?|watts|"
                         r"cm|mm|km|kj|m\s*/\s*s|g|t|m|s|h|v|a|ω|w|j|n)(?![A-Za-zÀ-ÿ/²^])", re.I)


def _phys_interp(res, label, raw, pairs, extra=None):
    """« énergie cinétique : m = 2 kg, v = 3 m/s », with the quantities as typed."""
    shown = [(sym, raw[kind][0]) for sym, kind in pairs if raw.get(kind)]
    lat = r",\; ".join(rf"{sym} = \text{{{v}}}" for sym, v in shown)
    res.interpretation(rf"\text{{{label}}}\colon\; {lat}" + (rf"\ (\text{{{extra}}})" if extra else ""),
                       label + pick(" : ", ": ") + ", ".join(f"{sym} = {v}" for sym, v in shown) + (f" ({extra})" if extra else ""))


def _phys_values(text):
    """« 2 kg à 3 m/s » -> ({'m': [2], 'v': [3]} in SI units (exact), {'m': ['2 kg'], 'v': ['3 m/s']})."""
    out, raw = {}, {}
    for m in _PHYS_TOKEN.finditer(text):
        num = m.group(1).replace(",", ".").replace(" ", "")
        num = re.sub(r"(?:[×x*]10\^|[eE])(-?\d+)$", r"e\1", num)
        unit = re.sub(r"\s+", "", m.group(2).lower()).replace("mètre", "metre")
        unit = {"metre": "m", "metres": "m"}.get(unit, unit)
        if unit not in _PHYS_UNITS:
            continue
        kind, factor = _PHYS_UNITS[unit]
        out.setdefault(kind, []).append(sp.Rational(num) * factor)
        raw.setdefault(kind, []).append(re.sub(r"\s+", " ", m.group(0).strip()))
    return out, raw


def _sci(v, digits=6):
    """Exact short decimals as they are, others with 6 significant digits; large and small in powers of ten."""
    v = sp.nsimplify(v) if isinstance(v, float) else sp.sympify(v)
    s, exact = num_str(v, digits) if v.is_Rational else (None, False)
    if exact and len(s.replace("-", "").replace(".", "")) <= 10:
        return s, s, True
    f = float(v)
    g = f"{f:.{digits}g}"
    if "e" in g:
        mant, exp = g.split("e")
        exp = int(exp)
        return rf"{mant} \times 10^{{{exp}}}", f"{mant} × 10^{exp}", False
    return g, g, False


def _phys_pods(res, title, formula_tex, formula_txt, numeric_tex, value, unit_tex, unit_txt, extra=()):
    lt, tt, exact = _sci(value)
    rel = "=" if exact else r"\approx"
    res.add(T("Formule"), item(latex=formula_tex, text=formula_txt))
    res.add(title, item(latex=rf"{numeric_tex} {rel} {lt}\;{unit_tex}", text=f"{tt} {unit_txt}" if exact else f"≈ {tt} {unit_txt}"),
            primary=True)
    if extra:
        res.add(T("Autres valeurs"), list(extra))


def _q(v, unit_tex, unit_txt, caption=None):
    lt, tt, exact = _sci(v)
    sep = "" if unit_txt == "°" else " "
    return item(latex=("" if exact else r"\approx ") + ((lt + ("" if unit_txt == "°" else r"\;") + unit_tex) if unit_tex else lt),
                text=("" if exact else "≈ ") + (f"{tt}{sep}{unit_txt}" if unit_txt else tt), caption=caption)


def _one(vals, kind, label):
    if kind not in vals:
        raise ParseError(T("Il manque une donnée : %(p)s.", p=label))
    return vals[kind][0]


def handle_physics(q, res):
    low = q.lower().replace("’", "'")
    if re.fullmatch(r"(?:le\s+|the\s+)?(?:z[eé]ro\s+absolu|absolute\s+zero)\s*\??", low):
        res.interpretation(T(r"\text{zéro absolu}"), T("zéro absolu"))
        res.add(T("Valeur"), [item(latex=r"0\;\mathrm{K}", text="0 K"),
                              item(latex=r"-273{,}15\;^\circ\mathrm{C}" if pick("fr", "en") == "fr" else r"-273.15\;^\circ\mathrm{C}",
                                   text=pick("−273,15 °C", "−273.15 °C")),
                              item(latex=r"-459{,}67\;^\circ\mathrm{F}" if pick("fr", "en") == "fr" else r"-459.67\;^\circ\mathrm{F}",
                                   text=pick("−459,67 °F", "−459.67 °F"))], primary=True)
        res.add(T("Définition"), note(T("Température la plus basse possible : l'agitation thermique y est minimale.")))
        return True
    vals, raw = _phys_values(q)
    g, where = _G0, None
    mg = re.search(r"\b(?:sur|on)\s+(?:la\s+|the\s+)?(lune|moon|mars|jupiter|v[eé]nus|mercure|mercury|soleil|sun)\b", low)
    if mg:
        where = mg.group(1)
        g = _GRAVITY.get(where, _G0)
    g_tex = tex(g)
    # kinetic energy
    if re.search(r"[eé]nergie\s+cin[eé]tique|kinetic\s+energy", low):
        m, v = _one(vals, "m", T("masse")), _one(vals, "v", T("vitesse"))
        E = m * v ** 2 / 2
        _phys_interp(res, T("énergie cinétique"), raw, [('m', 'm'), ('v', 'v')])
        _phys_pods(res, T("Énergie cinétique"), r"E_c = \tfrac{1}{2}\, m\, v^2", "Ec = ½ m v²",
                   rf"E_c = \tfrac{{1}}{{2}} \times {_sci(m)[0]} \times {_sci(v)[0]}^2", E, r"\mathrm{J}", "J",
                   [_q(E / 1000, r"\mathrm{kJ}", "kJ"), _q(E / 3600, r"\mathrm{Wh}", "Wh")])
        return True
    if re.search(r"[eé]nergie\s+potentielle|potential\s+energy", low):
        m, h = _one(vals, "m", T("masse")), _one(vals, "l", T("hauteur"))
        E = m * g * h
        _phys_interp(res, T("énergie potentielle"), raw, [('m', 'm'), ('h', 'l')])
        _phys_pods(res, T("Énergie potentielle"), r"E_p = m\, g\, h", "Ep = m g h",
                   rf"E_p = {_sci(m)[0]} \times {g_tex} \times {_sci(h)[0]}", E, r"\mathrm{J}", "J",
                   [note(T("g = %(g)s m/s²", g=_sci(g)[1]))])
        return True
    if re.search(r"\b(?:poids|weight)\b", low) and "m" in vals:
        m = vals["m"][0]
        P = m * g
        place = {"lune": T("sur la Lune"), "moon": T("sur la Lune"), "mars": T("sur Mars"), "jupiter": T("sur Jupiter")}.get(
            where, T("sur Terre"))
        _phys_interp(res, T("poids"), raw, [("m", "m")], place)
        _phys_pods(res, T("Poids"), r"P = m\, g", "P = m g", rf"P = {_sci(m)[0]} \times {g_tex}", P, r"\mathrm{N}", "N",
                   [note(T("g = %(g)s m/s² %(p)s", g=_sci(g)[1], p=place)),
                    _q(P / _G0, r"\mathrm{kgf}", "kgf", caption=T("équivalent en kilogrammes-force"))])
        return True
    if re.search(r"pendule|pendulum", low):
        L = _one(vals, "l", T("longueur"))
        Tp = 2 * sp.pi * sp.sqrt(L / g)
        _phys_interp(res, T("pendule simple"), raw, [('L', 'l')])
        _phys_pods(res, T("Période"), r"T = 2\pi \sqrt{\frac{L}{g}}", "T = 2π √(L/g)",
                   rf"T = 2\pi\sqrt{{\frac{{{_sci(L)[0]}}}{{{g_tex}}}}}", sp.N(Tp, 15), r"\mathrm{s}", "s",
                   [_q(sp.N(1 / Tp, 15), r"\mathrm{Hz}", "Hz", caption=T("fréquence")),
                    note(T("Petites oscillations, g = %(g)s m/s².", g=_sci(g)[1]))])
        return True
    if re.search(r"chute\s+libre|free\s+fall|tomb(?:er|e)\s+(?:de|d'une\s+hauteur\s+de)|(?:falls?|drop(?:ped)?)\s+from|"
                 r"time\s+to\s+(?:fall|drop)|how\s+long\s+(?:does\s+it\s+take\s+)?(?:for\s+\w+\s+)?to\s+fall|fall(?:ing)?\s+time|"
                 r"(?:temps|dur[eé]e)\s+de\s+(?:la\s+)?chute", low):
        if "l" in vals:
            h = vals["l"][0]
            t = sp.sqrt(2 * h / g)
            v = sp.sqrt(2 * g * h)
            _phys_interp(res, T("chute libre"), raw, [('h', 'l')])
            _phys_pods(res, T("Durée de la chute"), r"t = \sqrt{\frac{2h}{g}}", "t = √(2h/g)",
                       rf"t = \sqrt{{\frac{{2 \times {_sci(h)[0]}}}{{{g_tex}}}}}", sp.N(t, 15), r"\mathrm{s}", "s",
                       [_q(sp.N(v, 15), r"\mathrm{m/s}", "m/s", caption=T("vitesse à l'arrivée")),
                        _q(sp.N(v * sp.Rational(18, 5), 15), r"\mathrm{km/h}", "km/h", caption=T("vitesse à l'arrivée")),
                        note(T("Sans frottement de l'air, g = %(g)s m/s².", g=_sci(g)[1]))])
            return True
        t = _one(vals, "t", T("durée"))
        h = g * t ** 2 / 2
        _phys_interp(res, T("chute libre"), raw, [('t', 't')])
        _phys_pods(res, T("Hauteur de chute"), r"h = \tfrac{1}{2}\, g\, t^2", "h = ½ g t²",
                   rf"h = \tfrac{{1}}{{2}} \times {g_tex} \times {_sci(t)[0]}^2", h, r"\mathrm{m}", "m",
                   [_q(g * t, r"\mathrm{m/s}", "m/s", caption=T("vitesse atteinte"))])
        return True
    if re.search(r"loi\s+d'ohm|ohm'?s\s+law", low) or (
            re.search(r"\b(?:r[eé]sistance|tension|intensit[eé]|courant|current|voltage|resistance)\b", low)
            and len({"U", "R", "I"} & set(vals)) == 2):
        known = {k: vals[k][0] for k in ("U", "R", "I") if k in vals}
        if len(known) != 2:
            raise ParseError(T("Donnez deux grandeurs parmi U (V), R (Ω) et I (A)."))
        U, R, I = known.get("U"), known.get("R"), known.get("I")
        _phys_interp(res, T("loi d'Ohm"), raw, [(k, k) for k in ("U", "R", "I") if k in known])
        if U is None:
            U = R * I
            _phys_pods(res, T("Tension"), r"U = R\, I", "U = R I", rf"U = {_sci(R)[0]} \times {_sci(I)[0]}", U, r"\mathrm{V}", "V")
        elif R is None:
            if I == 0:
                raise ParseError(T("Le courant ne peut pas être nul."))
            R = U / I
            _phys_pods(res, T("Résistance"), r"R = \frac{U}{I}", "R = U / I", rf"R = \frac{{{_sci(U)[0]}}}{{{_sci(I)[0]}}}", R,
                       r"\Omega", "Ω")
        else:
            if R == 0:
                raise ParseError(T("La résistance ne peut pas être nulle."))
            I = U / R
            _phys_pods(res, T("Intensité"), r"I = \frac{U}{R}", "I = U / R", rf"I = \frac{{{_sci(U)[0]}}}{{{_sci(R)[0]}}}", I,
                       r"\mathrm{A}", "A")
        res.add(T("Puissance dissipée"), _q(U * I, r"\mathrm{W}", "W", caption="P = U I"))
        return True
    if re.search(r"\be\s*=\s*m\s*c\s*(?:\^\s*2|²|2)|\bmc\s*(?:\^\s*2|²|2)\b|mass[- ]energy|[eé]quivalence\s+masse", low):
        m = _one(vals, "m", T("masse"))
        c = sp.Integer(299792458)
        E = m * c ** 2
        _phys_interp(res, T("équivalence masse-énergie"), raw, [('m', 'm')])
        _phys_pods(res, T("Énergie"), r"E = m\, c^2", "E = m c²", rf"E = {_sci(m)[0]} \times (299\,792\,458)^2", E,
                   r"\mathrm{J}", "J", [_q(E / 3600000, r"\mathrm{kWh}", "kWh"),
                                        _q(E / sp.Rational("4.184e12"), r"\text{kt TNT}", "kt TNT",
                                           caption=T("équivalent en kilotonnes de TNT"))])
        return True
    if re.search(r"\bforce\b|newton'?s\s+second\s+law|deuxi[eè]me\s+loi\s+de\s+newton|principe\s+fondamental", low) and "m" in vals \
            and "a" in vals:
        m, a = vals["m"][0], vals["a"][0]
        _phys_interp(res, T("force"), raw, [('m', 'm'), ('a', 'a')])
        _phys_pods(res, T("Force"), r"F = m\, a", "F = m a", rf"F = {_sci(m)[0]} \times {_sci(a)[0]}", m * a, r"\mathrm{N}", "N")
        return True
    # distance, speed, time
    if re.search(r"(?:temps|dur[eé]e)\s+(?:n[eé]cessaire\s+)?(?:pour|de)\s+parcourir|time\s+(?:to|needed\s+to)\s+(?:travel|drive|cover|go)|"
                 r"how\s+long\s+(?:to|does\s+it\s+take\s+to)\s+(?:travel|drive|cover|go)", low):
        d, v = _one(vals, "l", T("distance")), _one(vals, "v", T("vitesse"))
        if v == 0:
            raise ParseError(T("La vitesse ne peut pas être nulle."))
        t = d / v
        _phys_interp(res, T("durée"), raw, [('d', 'l'), ('v', 'v')])
        total = int(round(float(t)))
        hms = f"{total // 3600} h {total % 3600 // 60:02d} min {total % 60:02d} s"
        res.add(T("Formule"), item(latex=r"t = \frac{d}{v}", text="t = d / v"))
        res.add(T("Durée"), [item(latex=rf"\text{{{hms}}}", text=hms), _q(t / 3600, r"\mathrm{h}", "h"), _q(t, r"\mathrm{s}", "s")],
                primary=True)
        return True
    if re.search(r"vitesse\s+moyenne|average\s+speed|mean\s+speed", low):
        d, t = _one(vals, "l", T("distance")), _one(vals, "t", T("durée"))
        if t == 0:
            raise ParseError(T("La durée ne peut pas être nulle."))
        v = d / t
        _phys_interp(res, T("vitesse moyenne"), raw, [('d', 'l'), ('t', 't')])
        _phys_pods(res, T("Vitesse moyenne"), r"v = \frac{d}{t}", "v = d / t", rf"v = \frac{{{_sci(d)[0]}}}{{{_sci(t)[0]}}}", v,
                   r"\mathrm{m/s}", "m/s", [_q(v * sp.Rational(18, 5), r"\mathrm{km/h}", "km/h"),
                                           _q(v / sp.Rational("0.44704"), r"\mathrm{mph}", "mph")])
        return True
    if re.search(r"distance\s+(?:parcourue|travell?ed|covered)", low):
        v, t = _one(vals, "v", T("vitesse")), _one(vals, "t", T("durée"))
        d = v * t
        _phys_interp(res, T("distance"), raw, [('v', 'v'), ('t', 't')])
        if d >= 1000:
            _phys_pods(res, T("Distance"), r"d = v\, t", "d = v t", rf"d = {_sci(v)[0]}\,\mathrm{{m/s}} \times {_sci(t)[0]}\,\mathrm{{s}}",
                       d / 1000, r"\mathrm{km}", "km", [_q(d, r"\mathrm{m}", "m")])
        else:
            _phys_pods(res, T("Distance"), r"d = v\, t", "d = v t", rf"d = {_sci(v)[0]} \times {_sci(t)[0]}", d, r"\mathrm{m}", "m")
        return True
    return False


# ================================================================== round 9: more physics formulas

_PV_UNITS = dict(_PHYS_UNITS)
_PV_UNITS.update({
    "tonne": ("m", 1000), "tonnes": ("m", 1000), "nm": ("l", sp.Rational(1, 10**9)), "µm": ("l", sp.Rational(1, 10**6)),
    "μm": ("l", sp.Rational(1, 10**6)), "um": ("l", sp.Rational(1, 10**6)), "mètres": ("l", 1), "mètre": ("l", 1),
    "ans": ("t", 31557600), "an": ("t", 31557600), "années": ("t", 31557600), "année": ("t", 31557600),
    "years": ("t", 31557600), "year": ("t", 31557600), "jours": ("t", 86400), "days": ("t", 86400), "day": ("t", 86400),
    "ampère": ("I", 1), "ampere": ("I", 1), "Ω": ("R", 1), "kΩ": ("R", 1000), "wh": ("E", 3600), "ev": ("E", sp.Rational("1.602176634e-19")),
    "kev": ("E", sp.Rational("1.602176634e-16")), "mev": ("E", sp.Rational("1.602176634e-13")), "cal": ("E", sp.Rational("4.184")),
    "kcal": ("E", 4184), "kn": ("F", 1000), "newtons": ("F", 1), "newton": ("F", 1),
    "m²": ("S", 1), "m^2": ("S", 1), "m2": ("S", 1), "cm²": ("S", sp.Rational(1, 10**4)), "cm^2": ("S", sp.Rational(1, 10**4)),
    "cm2": ("S", sp.Rational(1, 10**4)), "mm²": ("S", sp.Rational(1, 10**6)), "km²": ("S", 10**6), "dm²": ("S", sp.Rational(1, 100)),
    "m³": ("V", 1), "m^3": ("V", 1), "m3": ("V", 1), "cm³": ("V", sp.Rational(1, 10**6)), "cm^3": ("V", sp.Rational(1, 10**6)),
    "cm3": ("V", sp.Rational(1, 10**6)), "dm³": ("V", sp.Rational(1, 1000)), "dm3": ("V", sp.Rational(1, 1000)),
    "l": ("V", sp.Rational(1, 1000)), "litre": ("V", sp.Rational(1, 1000)), "litres": ("V", sp.Rational(1, 1000)),
    "liter": ("V", sp.Rational(1, 1000)), "liters": ("V", sp.Rational(1, 1000)), "ml": ("V", sp.Rational(1, 10**6)),
    "cl": ("V", sp.Rational(1, 10**5)), "dl": ("V", sp.Rational(1, 10**4)),
    "c": ("q", 1), "mc": ("q", sp.Rational(1, 1000)), "µc": ("q", sp.Rational(1, 10**6)), "μc": ("q", sp.Rational(1, 10**6)),
    "uc": ("q", sp.Rational(1, 10**6)), "nc": ("q", sp.Rational(1, 10**9)), "pc": ("q", sp.Rational(1, 10**12)),
    "pa": ("p", 1), "hpa": ("p", 100), "kpa": ("p", 1000), "bar": ("p", 10**5), "bars": ("p", 10**5), "mbar": ("p", 100),
    "atm": ("p", 101325), "mol": ("n", 1), "mmol": ("n", sp.Rational(1, 1000)), "moles": ("n", 1), "k": ("K", 1),
    "kelvin": ("K", 1), "kelvins": ("K", 1), "°": ("ang", 1), "deg": ("ang", 1),
    "hz": ("f", 1), "khz": ("f", 1000), "mhz": ("f", 10**6), "ghz": ("f", 10**9),
})
_PV_TOKEN = re.compile(
    r"(?<![A-Za-z0-9.,_])(-?\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*("
    + "|".join(re.escape(k) for k in sorted(_PV_UNITS, key=len, reverse=True)).replace(r"m/s\^2", r"m\s*/\s*s\s*\^?\s*2")
    + r")(?![A-Za-zÀ-ÿ0-9²³^/])", re.I)
_TEMP_TOKEN = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:°\s*([CF])|degr[eé]s?\s+(celsius|fahrenheit)|(celsius|fahrenheit)|"
                         r"([CFK])(?![A-Za-z]))", re.I)


def _interp_parts(res, label, parts, extra=None):
    """« loi de Coulomb : q₁ = 1 µC, q₂ = 2 µC, d = 10 cm », from (symbol, text as typed) pairs."""
    lat = r",\; ".join(rf"{sym} = \text{{{v}}}" for sym, v in parts)
    res.interpretation(rf"\text{{{label}}}\colon\; {lat}" + (rf"\ (\text{{{extra}}})" if extra else ""),
                       label + pick(" : ", ": ") + ", ".join(f"{sym} = {v}" for sym, v in parts) + (f" ({extra})" if extra else ""))


def _pv(text):
    """Quantities with their units, in SI (exact): {'m': [2], 'v': [25]}, and as typed: {'m': ['2 kg'], …}."""
    out, raw = {}, {}
    for m in _PV_TOKEN.finditer(text):
        unit = re.sub(r"\s+", "", m.group(2))
        key = unit if unit in _PV_UNITS else unit.lower()
        if key not in _PV_UNITS:
            continue
        kind, factor = _PV_UNITS[key]
        num = re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", m.group(1).replace(" ", ""))
        out.setdefault(kind, []).append(sp.Rational(num) * factor)
        raw.setdefault(kind, []).append(re.sub(r"\s+", " ", m.group(0).strip()))
    return out, raw


def _temperatures(text):
    """Temperatures in kelvins (exact), in reading order: « de 20 °C à 100 °C » -> [293.15, 373.15]."""
    out = []
    for m in _TEMP_TOKEN.finditer(text):
        v = sp.Rational(m.group(1))
        u = (m.group(2) or m.group(3) or m.group(4) or m.group(5) or "").lower()
        if u.startswith("c"):
            out.append((v + sp.Rational("273.15"), m.group(0).strip()))
        elif u.startswith("f"):
            out.append(((v - 32) * sp.Rational(5, 9) + sp.Rational("273.15"), m.group(0).strip()))
        elif u == "k":
            out.append((v, m.group(0).strip()))
    return out


_G_NEWTON = sp.Rational("6.67430e-11")
_BODIES = {   # mass (kg), mean radius (m)
    "terre": ("Terre", sp.Rational("5.9722e24"), sp.Rational("6.371e6")), "earth": ("Terre", sp.Rational("5.9722e24"), sp.Rational("6.371e6")),
    "lune": ("Lune", sp.Rational("7.342e22"), sp.Rational("1.7374e6")), "moon": ("Lune", sp.Rational("7.342e22"), sp.Rational("1.7374e6")),
    "mars": ("Mars", sp.Rational("6.4171e23"), sp.Rational("3.3895e6")),
    "jupiter": ("Jupiter", sp.Rational("1.89813e27"), sp.Rational("6.9911e7")),
    "saturne": ("Saturne", sp.Rational("5.6834e26"), sp.Rational("5.8232e7")), "saturn": ("Saturne", sp.Rational("5.6834e26"), sp.Rational("5.8232e7")),
    "venus": ("Vénus", sp.Rational("4.8675e24"), sp.Rational("6.0518e6")), "vénus": ("Vénus", sp.Rational("4.8675e24"), sp.Rational("6.0518e6")),
    "mercure": ("Mercure", sp.Rational("3.3011e23"), sp.Rational("2.4397e6")), "mercury": ("Mercure", sp.Rational("3.3011e23"), sp.Rational("2.4397e6")),
    "soleil": ("Soleil", sp.Rational("1.98847e30"), sp.Rational("6.957e8")), "sun": ("Soleil", sp.Rational("1.98847e30"), sp.Rational("6.957e8")),
}
_BODY_NAMES = {"Terre": ("la Terre", "Earth"), "Lune": ("la Lune", "the Moon"), "Mars": ("Mars", "Mars"), "Jupiter": ("Jupiter", "Jupiter"),
               "Saturne": ("Saturne", "Saturn"), "Vénus": ("Vénus", "Venus"), "Mercure": ("Mercure", "Mercury"),
               "Soleil": ("le Soleil", "the Sun")}
_BODY_DISTANCES = {frozenset({"Terre", "Lune"}): sp.Rational("3.844e8"), frozenset({"Terre", "Soleil"}): sp.Rational("1.495978707e11"),
                   frozenset({"Soleil", "Mars"}): sp.Rational("2.279e11"), frozenset({"Soleil", "Jupiter"}): sp.Rational("7.785e11")}
_BODY_RE = r"\b(terre|earth|lune|moon|mars|jupiter|saturne|saturn|v[eé]nus|mercure|mercury|soleil|sun)\b"


def _bodies(low):
    found = []
    for m in re.finditer(_BODY_RE, low):
        b = _BODIES[m.group(1).replace("é", "e") if m.group(1).replace("é", "e") in _BODIES else m.group(1)]
        if b[0] not in [x[0] for x in found]:
            found.append(b)
    return found


def _body_name(b):
    fr, en = _BODY_NAMES[b[0]]
    return pick(fr, en)


_SPECIFIC_HEAT = {   # J/(kg·K)
    "eau": 4186, "water": 4186, "glace": 2090, "ice": 2090, "fer": 449, "iron": 449, "cuivre": 385, "copper": 385,
    "aluminium": 897, "aluminum": 897, "air": 1005, "huile": 1970, "oil": 1970, "plomb": 129, "lead": 129, "or": 129,
    "gold": 129, "argent": 235, "silver": 235, "verre": 840, "glass": 840, "acier": 490, "steel": 490,
}
_FLUID_DENSITY = {"eau de mer": 1025, "sea water": 1025, "seawater": 1025, "eau": 1000, "water": 1000, "huile": 920,
                  "oil": 920, "air": sp.Rational("1.225"), "mercure": 13534, "mercury": 13534, "alcool": 789, "ethanol": 789}
_REFRACTION = {"vide": 1, "vacuum": 1, "air": 1, "eau": sp.Rational("1.333"), "water": sp.Rational("1.333"),
               "verre": sp.Rational("1.5"), "glass": sp.Rational("1.5"), "diamant": sp.Rational("2.417"),
               "diamond": sp.Rational("2.417"), "glace": sp.Rational("1.31"), "ice": sp.Rational("1.31")}
_HALF_LIVES = {   # seconds
    "carbone 14": ("carbone 14", 5730 * 31557600), "carbon 14": ("carbone 14", 5730 * 31557600), "c14": ("carbone 14", 5730 * 31557600),
    "c 14": ("carbone 14", 5730 * 31557600), "uranium 238": ("uranium 238", sp.Rational("4.468e9") * 31557600),
    "u238": ("uranium 238", sp.Rational("4.468e9") * 31557600), "uranium 235": ("uranium 235", sp.Rational("7.04e8") * 31557600),
    "iode 131": ("iode 131", sp.Rational("8.02") * 86400), "iodine 131": ("iode 131", sp.Rational("8.02") * 86400),
    "cobalt 60": ("cobalt 60", sp.Rational("5.27") * 31557600), "radium 226": ("radium 226", 1600 * 31557600),
    "plutonium 239": ("plutonium 239", 24110 * 31557600), "radon 222": ("radon 222", sp.Rational("3.8235") * 86400),
    "tritium": ("tritium", sp.Rational("12.32") * 31557600), "potassium 40": ("potassium 40", sp.Rational("1.248e9") * 31557600),
}


def _duration_text(seconds, caption=None):
    s = float(seconds)
    if s >= 2 * 31557600:
        return _q(seconds / 31557600, r"\text{" + T("ans") + "}", T("ans"), caption)
    if s >= 2 * 86400:
        return _q(seconds / 86400, r"\text{" + T("jours") + "}", T("jours"), caption)
    if s >= 2 * 3600:
        return _q(seconds / 3600, r"\mathrm{h}", "h", caption)
    if s >= 120:
        return _q(seconds / 60, r"\mathrm{min}", "min", caption)
    return _q(seconds, r"\mathrm{s}", "s", caption)


def handle_physics_more(q, res):
    low = q.lower().replace("’", "'")
    vals, raw = _pv(q)

    def one(kind, label):
        if kind not in vals:
            raise ParseError(T("Il manque une donnée : %(p)s.", p=label))
        return vals[kind][0]

    # ---- gravitation between two bodies: named (Terre, Lune) or two masses and a distance
    if re.search(r"(?:force\s+(?:de\s+)?(?:gravitation|gravitationnelle|d'attraction(?:\s+gravitationnelle)?)|attraction\s+"
                 r"gravitationnelle|gravitational\s+(?:force|attraction)|newton'?s\s+law\s+of\s+gravitation|loi\s+de\s+la\s+gravitation)", low):
        bodies = _bodies(low)
        if len(bodies) >= 2 and len(vals.get("m", [])) < 2:
            b1, b2 = bodies[:2]
            m1, m2 = b1[1], b2[1]
            d = vals["l"][0] if "l" in vals else _BODY_DISTANCES.get(frozenset({b1[0], b2[0]}))
            if d is None:
                raise ParseError(T("Précisez la distance entre les deux corps."))
            names = f"{_body_name(b1)}, {_body_name(b2)}"
            res.interpretation(rf"\text{{{T('force gravitationnelle')} ({names})}}", f"{T('force gravitationnelle')} ({names})")
            res.add(T("Données"), [_q(m1, r"\mathrm{kg}", "kg", caption=pick(f"masse de {_body_name(b1)}", f"mass of {_body_name(b1)}")),
                                   _q(m2, r"\mathrm{kg}", "kg", caption=pick(f"masse de {_body_name(b2)}", f"mass of {_body_name(b2)}")),
                                   _q(d / 1000, r"\mathrm{km}", "km", caption=T("distance moyenne entre les centres"))])
        else:
            ms = vals.get("m", [])
            if len(ms) < 2 or "l" not in vals:
                if len(ms) == 1 and "l" in vals:
                    ms = [ms[0], ms[0]]
                else:
                    raise ParseError(T("Donnez deux masses et une distance, ou deux astres (la Terre et la Lune)."))
            m1, m2, d = ms[0], ms[1], vals["l"][0]
            mraw = (raw["m"] * 2)[:2]
            _interp_parts(res, T("force gravitationnelle"), [("m₁", mraw[0]), ("m₂", mraw[1]), ("d", raw["l"][0])])
        if d == 0:
            raise ParseError(T("La distance ne peut pas être nulle."))
        F = _G_NEWTON * m1 * m2 / d ** 2
        _phys_pods(res, T("Force gravitationnelle"), r"F = G\,\frac{m_1 m_2}{d^2}", "F = G m₁ m₂ / d²",
                   r"F = 6{,}674 \times 10^{-11}\,\frac{m_1 m_2}{d^2}" if pick("fr", "en") == "fr" else
                   r"F = 6.674 \times 10^{-11}\,\frac{m_1 m_2}{d^2}", F, r"\mathrm{N}", "N",
                   [note(T("G = 6,674 × 10⁻¹¹ N·m²/kg²"))])
        return True
    # ---- escape velocity, surface gravity of a body
    if re.search(r"vitesse\s+de\s+lib[eé]ration|escape\s+(?:velocity|speed)|deuxi[eè]me\s+vitesse\s+cosmique", low):
        bodies = _bodies(low) or [_BODIES["terre"]]
        b = bodies[0]
        v = sp.sqrt(2 * _G_NEWTON * b[1] / b[2])
        res.interpretation(rf"\text{{{T('vitesse de libération')} ({_body_name(b)})}}", f"{T('vitesse de libération')} ({_body_name(b)})")
        _phys_pods(res, T("Vitesse de libération"), r"v_\ell = \sqrt{\frac{2\,G\,M}{R}}", "v = √(2 G M / R)",
                   r"v_\ell = \sqrt{\frac{2\,G\,M}{R}}", sp.N(v / 1000, 15), r"\mathrm{km/s}", "km/s",
                   [_q(sp.N(v * sp.Rational(18, 5), 15), r"\mathrm{km/h}", "km/h"),
                    _q(b[1], r"\mathrm{kg}", "kg", caption=T("masse M")), _q(b[2] / 1000, r"\mathrm{km}", "km", caption=T("rayon R")),
                    note(T("Sans atmosphère ni rotation."))])
        return True
    # ---- orbit: period and speed of a satellite at an altitude
    if re.search(r"satellite|orbite|orbit", low) and re.search(r"altitude|au[- ]dessus|above|hauteur|height", low) and "l" in vals:
        b = (_bodies(low) or [_BODIES["terre"]])[0]
        h = vals["l"][0]
        r = b[2] + h
        GM = _G_NEWTON * b[1]
        Tp = 2 * sp.pi * sp.sqrt(r ** 3 / GM)
        v = sp.sqrt(GM / r)
        _phys_interp(res, T("orbite circulaire"), raw, [("h", "l")], _body_name(b))
        _phys_pods(res, T("Période de révolution"), r"T = 2\pi\sqrt{\frac{(R + h)^3}{G\,M}}", "T = 2π √((R + h)³ / (G M))",
                   r"T = 2\pi\sqrt{\frac{(R + h)^3}{G\,M}}", sp.N(Tp / 60, 15), r"\mathrm{min}", "min",
                   [_q(sp.N(Tp / 3600, 15), r"\mathrm{h}", "h"),
                    _q(sp.N(v / 1000, 15), r"\mathrm{km/s}", "km/s", caption=T("vitesse orbitale")),
                    _q(r / 1000, r"\mathrm{km}", "km", caption=T("rayon de l'orbite R + h"))])
        return True
    # ---- Coulomb's law
    if re.search(r"coulomb|force\s+(?:[eé]lectrique|[eé]lectrostatique)|electrostatic\s+force|electric\s+force", low) and "q" in vals:
        qs = vals["q"]
        if len(qs) < 2 or "l" not in vals:
            raise ParseError(T("Donnez deux charges et une distance, par ex. « force de Coulomb entre 1 µC et 2 µC à 10 cm »."))
        q1, q2, d = qs[0], qs[1], vals["l"][0]
        if d == 0:
            raise ParseError(T("La distance ne peut pas être nulle."))
        k = sp.Rational("8.9875517923e9")
        F = k * q1 * q2 / d ** 2
        _interp_parts(res, T("loi de Coulomb"), [("q₁", raw["q"][0]), ("q₂", raw["q"][1]), ("d", raw["l"][0])])
        _phys_pods(res, T("Force électrique"), r"F = k\,\frac{|q_1 q_2|}{d^2}", "F = k |q₁ q₂| / d²",
                   r"F = 8{,}99 \times 10^{9}\,\frac{|q_1 q_2|}{d^2}" if pick("fr", "en") == "fr" else
                   r"F = 8.99 \times 10^{9}\,\frac{|q_1 q_2|}{d^2}", abs(F), r"\mathrm{N}", "N",
                   [note(T("Répulsive : charges de même signe.") if F > 0 else T("Attractive : charges de signes opposés."))])
        return True
    # ---- resistors in series / parallel
    if re.search(r"r[eé]sistances?|resistors?|resistances?", low) and re.search(r"parall[eè]le|s[eé]rie|series|parallel|[eé]quivalente?|equivalent", low) \
            and len(vals.get("R", [])) >= 2:
        Rs = vals["R"]
        parallel = bool(re.search(r"parall[eè]le|parallel|d[eé]rivation", low))
        _interp_parts(res, T("résistances en parallèle") if parallel else T("résistances en série"),
                      [(f"R{chr(0x2081 + i)}" if i < 9 else f"R{i + 1}", r) for i, r in enumerate(raw["R"])])
        shown = ", ".join(raw["R"])
        if parallel:
            if any(r == 0 for r in Rs):
                raise ParseError(T("Une résistance nulle court-circuite le montage."))
            Req = 1 / sum(1 / r for r in Rs)
            _phys_pods(res, T("Résistance équivalente"), r"\frac{1}{R_{eq}} = \sum_i \frac{1}{R_i}", "1/Req = Σ 1/Ri",
                       r"\frac{1}{R_{eq}} = " + " + ".join(rf"\frac{{1}}{{{_sci(r)[0]}}}" for r in Rs), Req, r"\Omega", "Ω",
                       [note(T("En parallèle, la résistance équivalente est plus petite que la plus petite résistance (%(r)s).", r=shown))])
        else:
            Req = sum(Rs)
            _phys_pods(res, T("Résistance équivalente"), r"R_{eq} = \sum_i R_i", "Req = Σ Ri",
                       r"R_{eq} = " + " + ".join(_sci(r)[0] for r in Rs), Req, r"\Omega", "Ω")
        return True
    # ---- projectile: range, maximum height, flight time
    if re.search(r"projectile|port[eé]e\s+(?:d'un|du|of)|\brange\s+of\s+a|tir\s+(?:oblique|parabolique)|lanc[eé]", low) and "v" in vals \
            and "ang" in vals:
        v, a = vals["v"][0], vals["ang"][0] * sp.pi / 180
        R_ = v ** 2 * sp.sin(2 * a) / _G0
        H = (v * sp.sin(a)) ** 2 / (2 * _G0)
        tf = 2 * v * sp.sin(a) / _G0
        _phys_interp(res, T("tir d'un projectile"), raw, [("v₀", "v"), ("α", "ang")])
        _phys_pods(res, T("Portée"), r"R = \frac{v_0^2 \sin(2\alpha)}{g}", "R = v₀² sin(2α) / g",
                   rf"R = \frac{{{_sci(v)[0]}^2 \sin({_sci(2 * vals['ang'][0])[0]}^\circ)}}{{{tex(_G0)}}}", sp.N(R_, 15), r"\mathrm{m}", "m",
                   [_q(sp.N(H, 15), r"\mathrm{m}", "m", caption=T("hauteur maximale")),
                    _q(sp.N(tf, 15), r"\mathrm{s}", "s", caption=T("durée du vol")),
                    note(T("Départ et arrivée à la même hauteur, sans frottement de l'air."))])
        return True
    # ---- refraction (Snell-Descartes)
    if re.search(r"snell|descartes|r[eé]fraction|refraction|angle\s+r[eé]fract[eé]|refracted\s+angle", low) and "ang" in vals:
        n1, n2 = _num_after(r"\bn\s*_?\s*1\b", low), _num_after(r"\bn\s*_?\s*2\b", low)
        mats = [(m.group(1), _REFRACTION[m.group(1)]) for m in re.finditer(r"\b(vide|vacuum|air|eau|water|verre|glass|diamant|diamond|glace|ice)\b", low)]
        if n1 is None and mats:
            n1 = mats[0][1]
        if n2 is None and len(mats) >= 2:
            n2 = mats[1][1]
        if n1 is None or n2 is None:
            raise ParseError(T("Donnez les deux indices, par ex. « loi de Snell n1 = 1, n2 = 1,5, angle 30° »."))
        i1 = vals["ang"][0]
        s2 = n1 * sp.sin(i1 * sp.pi / 180) / n2
        _interp_parts(res, T("réfraction"), [("n₁", _sci(n1)[1]), ("n₂", _sci(n2)[1]), ("i₁", f"{_sci(i1)[1]}°")])
        res.add(T("Formule"), item(latex=r"n_1 \sin i_1 = n_2 \sin i_2", text="n1 sin i1 = n2 sin i2"))
        if s2 > 1:
            crit = sp.asin(n2 / n1) * 180 / sp.pi
            res.add(T("Résultat"), [note(T("Réflexion totale : pas de rayon réfracté.")),
                                    _q(sp.N(crit, 15), r"^\circ", "°", caption=T("angle critique"))], primary=True)
            return True
        i2 = sp.asin(s2) * 180 / sp.pi
        res.add(T("Angle de réfraction"), _q(sp.N(i2, 15), r"^\circ", "°"), primary=True)
        if n1 > n2:
            res.add(T("Angle critique"), _q(sp.N(sp.asin(n2 / n1) * 180 / sp.pi, 15), r"^\circ", "°",
                                           caption=T("au-delà, réflexion totale")))
        return True
    # ---- thin lens
    if re.search(r"lentille|lens", low) and re.search(r"focale|focal", low) and len(vals.get("l", [])) >= 2:
        mf = re.search(r"(?:focale|focal\s+length)\s*(?:de|of|=|:|f\s*=)?\s*(-?\d+(?:\.\d+)?)\s*(cm|mm|m)\b", low)
        mo = re.search(r"(?:objet|object)\s*(?:situ[eé]\s+)?(?:à|a|at|placed\s+at|plac[eé]\s+à)?\s*(-?\d+(?:\.\d+)?)\s*(cm|mm|m)\b", low)
        if not mf or not mo:
            raise ParseError(T("Donnez la focale et la distance de l'objet, par ex. « lentille de focale 10 cm, objet à 30 cm »."))
        conv = {"cm": sp.Rational(1, 100), "mm": sp.Rational(1, 1000), "m": 1}
        unit = mo.group(2)
        f, do = sp.Rational(mf.group(1)) * conv[mf.group(2)], sp.Rational(mo.group(1)) * conv[mo.group(2)]
        res.interpretation(rf"\text{{{T('lentille mince')}}}\colon\; f = \text{{{mf.group(1)} {mf.group(2)}}},\; d_o = \text{{{mo.group(1)} {unit}}}",
                           f"{T('lentille mince')}{colon()}f = {mf.group(1)} {mf.group(2)}, do = {mo.group(1)} {unit}")
        res.add(T("Formule"), item(latex=r"\frac{1}{d_o} + \frac{1}{d_i} = \frac{1}{f},\qquad \gamma = -\frac{d_i}{d_o}",
                                   text="1/do + 1/di = 1/f, γ = −di/do"))
        if do == f:
            res.add(T("Image"), note(T("L'objet est au foyer : l'image est à l'infini.")), primary=True)
            return True
        di = 1 / (1 / f - 1 / do)
        g = -di / do
        back = 1 / conv[unit]
        kind = T("réelle, renversée") if di > 0 and g < 0 else T("virtuelle, droite") if di < 0 else T("réelle, droite")
        res.add(T("Position de l'image"), _q(di * back, rf"\mathrm{{{unit}}}", unit, caption=T("après la lentille") if di > 0 else
                                             T("du même côté que l'objet")), primary=True)
        res.add(T("Grandissement"), [_q(g, "", ""), note(kind + pick(f", {abs(float(g)):.3g} fois la taille de l'objet.",
                                                                       f", {abs(float(g)):.3g} times the size of the object."))])
        return True
    # ---- Archimedes' buoyancy
    if re.search(r"archim[eè]de|pouss[eé]e\s+d'archim|buoyan(?:cy|t\s+force)|upthrust", low) and "V" in vals:
        fluid = next((k for k in _FLUID_DENSITY if re.search(rf"\b{k}\b", low)), "eau" if pick("fr", "en") == "fr" else "water")
        rho, V = _FLUID_DENSITY[fluid], vals["V"][0]
        F = rho * V * _G0
        _phys_interp(res, T("poussée d'Archimède"), raw, [("V", "V")], fluid)
        _phys_pods(res, T("Poussée d'Archimède"), r"F_A = \rho_{fluide}\, V\, g", "Fa = ρ V g",
                   rf"F_A = {tex(rho)} \times {_sci(V)[0]} \times {tex(_G0)}", F, r"\mathrm{N}", "N",
                   [_q(rho * V, r"\mathrm{kg}", "kg", caption=T("masse de fluide déplacée")),
                    note(T("ρ = %(r)s kg/m³ (%(f)s)", r=_sci(rho)[1], f=fluid))])
        return True
    # ---- ideal gas law, molar volume
    if re.search(r"gaz\s+parfaits?|ideal\s+gas|\bpv\s*=\s*nrt|volume\s+molaire|molar\s+volume", low):
        Rg = sp.Rational("8.314462618")
        temps = _temperatures(q)
        Tk = temps[0][0] if temps else None
        p = vals["p"][0] if "p" in vals else None
        V = vals["V"][0] if "V" in vals else None
        n = vals["n"][0] if "n" in vals else None
        if re.search(r"volume\s+molaire|molar\s+volume", low):
            n = n or 1
            p = p or 101325
            Tk = Tk if Tk is not None else sp.Rational("273.15")
            V = None
        given = {k: v for k, v in (("p", p), ("V", V), ("n", n), ("T", Tk)) if v is not None}
        if len(given) != 3:
            raise ParseError(T("Donnez trois grandeurs parmi p (Pa, bar, atm), V (L, m³), n (mol) et T (K, °C)."))
        shown = []
        if p is not None:
            shown.append(f"p = {_sci(p)[1]} Pa")
        if V is not None:
            shown.append(f"V = {_sci(V * 1000)[1]} L")
        if n is not None:
            shown.append(f"n = {_sci(n)[1]} mol")
        if Tk is not None:
            shown.append(f"T = {_sci(Tk)[1]} K")
        sep = pick(" : ", ": ")
        res.interpretation(rf"\text{{{T('gaz parfait')}{sep}{', '.join(shown)}}}", f"{T('gaz parfait')}{sep}{', '.join(shown)}")
        res.add(T("Formule"), item(latex=r"p\,V = n\,R\,T,\quad R = 8{,}314\ \mathrm{J\,mol^{-1}\,K^{-1}}" if pick("fr", "en") == "fr"
                                   else r"p\,V = n\,R\,T,\quad R = 8.314\ \mathrm{J\,mol^{-1}\,K^{-1}}", text="p V = n R T"))
        if V is None:
            V = n * Rg * Tk / p
            res.add(T("Volume"), [_q(V * 1000, r"\mathrm{L}", "L"), _q(V, r"\mathrm{m^3}", "m³")], primary=True)
            if n != 1:
                res.add(T("Volume molaire"), _q(V * 1000 / n, r"\mathrm{L/mol}", "L/mol"))
        elif p is None:
            p = n * Rg * Tk / V
            res.add(T("Pression"), [_q(p, r"\mathrm{Pa}", "Pa"), _q(p / 10**5, r"\mathrm{bar}", "bar"), _q(p / 101325, r"\mathrm{atm}", "atm")],
                    primary=True)
        elif n is None:
            n = p * V / (Rg * Tk)
            res.add(T("Quantité de matière"), _q(n, r"\mathrm{mol}", "mol"), primary=True)
        else:
            Tk = p * V / (n * Rg)
            res.add(T("Température"), [_q(Tk, r"\mathrm{K}", "K"), _q(Tk - sp.Rational("273.15"), r"^\circ\mathrm{C}", "°C")], primary=True)
        return True
    # ---- heat: Q = m c ΔT
    if re.search(r"chaleur|[eé]nergie\s+(?:n[eé]cessaire\s+)?pour\s+(?:chauffer|r[eé]chauffer|porter)|chauffer|\bheat\b|warm|"
                 r"capacit[eé]\s+thermique", low) and "m" in vals:
        temps = _temperatures(re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s+(?=(?:à|a|to)\s+-?\d+(?:\.\d+)?\s*°)", r"\1 °C ", q))
        mdt = re.search(r"(?:de|by|d'un\s+[eé]cart\s+de|of)\s+(\d+(?:\.\d+)?)\s*(?:°\s*C|K|degr[eé]s?|degrees?)\b", low)
        if len(temps) >= 2:
            dT = temps[1][0] - temps[0][0]
        elif mdt and len(temps) <= 1:
            dT = sp.Rational(mdt.group(1))
        else:
            raise ParseError(T("Donnez les températures de départ et d'arrivée, par ex. « de 20 °C à 100 °C »."))
        subst = next((k for k in sorted(_SPECIFIC_HEAT, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
        if subst is None:
            raise ParseError(T("Précisez la substance (eau, fer, cuivre, aluminium…)."))
        c, m = _SPECIFIC_HEAT[subst], vals["m"][0]
        Q = m * c * dT
        _phys_interp(res, T("chaleur"), raw, [("m", "m")], f"{subst}, ΔT = {_sci(dT)[1]} K")
        _phys_pods(res, T("Énergie thermique"), r"Q = m\, c\, \Delta T", "Q = m c ΔT",
                   rf"Q = {_sci(m)[0]} \times {c} \times {_sci(dT)[0]}", Q, r"\mathrm{J}", "J",
                   [_q(Q / 1000, r"\mathrm{kJ}", "kJ"), _q(Q / 3600000, r"\mathrm{kWh}", "kWh"),
                    _q(Q / 4184, r"\mathrm{kcal}", "kcal"), note(T("c = %(c)s J/(kg·K) (%(s)s)", c=c, s=subst))])
        return True
    # ---- radioactive decay
    if re.search(r"demi[- ]vie|half[- ]life|radioacti|d[eé]croissance|decay|carbone\s*14|carbon\s*14", low):
        iso = next((v for k, v in _HALF_LIVES.items() if re.search(rf"\b{k}\b", low.replace("-", " "))), None)
        ts = vals.get("t", [])
        if iso:
            name, half = iso
            t = ts[0] if ts else None
        else:
            mh = re.search(r"(?:demi[- ]vie|half[- ]life)\s*(?:de|of|=|:)?\s*(\d+(?:\.\d+)?)\s*(ans?|ann[eé]es?|years?|jours?|days?|h|heures?|hours?|s)\b", low)
            if not mh or len(ts) < 2:
                raise ParseError(T("Donnez l'isotope (carbone 14…) ou la demi-vie, et la durée écoulée."))
            name, half = None, sp.Rational(mh.group(1)) * _PV_UNITS.get(mh.group(2), _PV_UNITS.get(mh.group(2) + "s", ("t", 1)))[1]
            t = next((x for x in ts if x != half), ts[-1])
        if t is None:
            raise ParseError(T("Précisez la durée écoulée, par ex. « après 1000 ans »."))
        frac = sp.Rational(1, 2) ** (t / half)
        label = name or T("demi-vie donnée")
        res.interpretation(rf"\text{{{T('décroissance radioactive')} ({label})}}", f"{T('décroissance radioactive')} ({label})")
        res.add(T("Formule"), item(latex=r"\frac{N(t)}{N_0} = \left(\frac{1}{2}\right)^{t / T_{1/2}}", text="N/N0 = (1/2)^(t / T½)"))
        res.add(T("Fraction restante"), [_q(sp.N(frac * 100, 15), r"\%", "%"),
                                         _q(sp.N(frac, 15), "", "", caption=T("N(t)/N₀"))], primary=True)
        res.add(T("Données"), [_duration_text(half, T("demi-vie")), _duration_text(t, T("durée écoulée")),
                               _q(sp.N((1 - frac) * 100, 15), r"\%", "%", caption=T("fraction désintégrée"))])
        return True
    # ---- torque
    if re.search(r"moment\s+(?:d'une\s+force|de\s+(?:la\s+)?force)|\btorque\b|couple\s+de\s+(?:la\s+)?force", low) and "F" in vals and "l" in vals:
        F, d = vals["F"][0], vals["l"][0]
        _phys_interp(res, T("moment d'une force"), raw, [("F", "F"), ("d", "l")])
        _phys_pods(res, T("Moment"), r"M = F\, d", "M = F d", rf"M = {_sci(F)[0]} \times {_sci(d)[0]}", F * d, r"\mathrm{N\,m}", "N·m",
                   [note(T("Force perpendiculaire au bras de levier."))])
        return True
    # ---- work of a force
    if re.search(r"\btravail\b|\bwork\s+(?:done|of)\b|^work\b", low) and "F" in vals and "l" in vals:
        F, d = vals["F"][0], vals["l"][0]
        ang = vals["ang"][0] if "ang" in vals else 0
        W = F * d * sp.cos(ang * sp.pi / 180)
        _phys_interp(res, T("travail d'une force"), raw, [("F", "F"), ("d", "l")] + ([("θ", "ang")] if ang else []))
        _phys_pods(res, T("Travail"), r"W = F\, d\, \cos\theta", "W = F d cos θ",
                   rf"W = {_sci(F)[0]} \times {_sci(d)[0]}" + (rf" \times \cos {tex(ang)}^\circ" if ang else ""), sp.nsimplify(W) if ang else W,
                   r"\mathrm{J}", "J", [] if ang else [note(T("Force parallèle au déplacement (θ = 0)."))])
        return True
    # ---- electric power, energy consumed, mechanical power
    if re.search(r"[eé]nergie\s+(?:consomm[eé]e|[eé]lectrique\s+consomm[eé]e)|energy\s+(?:used|consumed)|consommation\s+d'[eé]nergie", low) \
            and "P" in vals and "t" in vals:
        P, t = vals["P"][0], vals["t"][0]
        E = P * t
        _phys_interp(res, T("énergie consommée"), raw, [("P", "P"), ("t", "t")])
        _phys_pods(res, T("Énergie"), r"E = P\, t", "E = P t", rf"E = {_sci(P)[0]} \times {_sci(t)[0]}", E / 3600, r"\mathrm{Wh}", "Wh",
                   [_q(E / 3600000, r"\mathrm{kWh}", "kWh"), _q(E, r"\mathrm{J}", "J")])
        return True
    if re.search(r"\bpuissance\b|\bpower\b", low):
        if "U" in vals and "I" in vals:
            U, I = vals["U"][0], vals["I"][0]
            _phys_interp(res, T("puissance électrique"), raw, [("U", "U"), ("I", "I")])
            _phys_pods(res, T("Puissance"), r"P = U\, I", "P = U I", rf"P = {_sci(U)[0]} \times {_sci(I)[0]}", U * I, r"\mathrm{W}", "W",
                       [_q(U / I, r"\Omega", "Ω", caption=T("résistance équivalente U / I"))] if I else [])
            return True
        if "E" in vals and "t" in vals:
            E, t = vals["E"][0], vals["t"][0]
            if t == 0:
                raise ParseError(T("La durée ne peut pas être nulle."))
            _phys_interp(res, T("puissance"), raw, [("E", "E"), ("t", "t")])
            _phys_pods(res, T("Puissance"), r"P = \frac{E}{t}", "P = E / t", rf"P = \frac{{{_sci(E)[0]}}}{{{_sci(t)[0]}}}", E / t,
                       r"\mathrm{W}", "W")
            return True
        if "F" in vals and "v" in vals:
            F, v = vals["F"][0], vals["v"][0]
            _phys_interp(res, T("puissance"), raw, [("F", "F"), ("v", "v")])
            _phys_pods(res, T("Puissance"), r"P = F\, v", "P = F v", rf"P = {_sci(F)[0]} \times {_sci(v)[0]}", F * v, r"\mathrm{W}", "W")
            return True
    # ---- pressure: force over area, or depth in a fluid
    if re.search(r"\bpression\b|\bpressure\b", low):
        if "F" in vals and "S" in vals:
            F, S_ = vals["F"][0], vals["S"][0]
            if S_ == 0:
                raise ParseError(T("La surface ne peut pas être nulle."))
            p = F / S_
            _phys_interp(res, T("pression"), raw, [("F", "F"), ("S", "S")])
            _phys_pods(res, T("Pression"), r"p = \frac{F}{S}", "p = F / S", rf"p = \frac{{{_sci(F)[0]}}}{{{_sci(S_)[0]}}}", p,
                       r"\mathrm{Pa}", "Pa", [_q(p / 100, r"\mathrm{hPa}", "hPa"), _q(p / 10**5, r"\mathrm{bar}", "bar")])
            return True
        if re.search(r"profondeur|depth|sous\s+l'eau|under\s*water|deep", low) and "l" in vals:
            fluid = next((k for k in _FLUID_DENSITY if re.search(rf"\b{k}\b", low)), "eau" if pick("fr", "en") == "fr" else "water")
            rho, h = _FLUID_DENSITY[fluid], vals["l"][0]
            p = rho * _G0 * h
            _phys_interp(res, T("pression hydrostatique"), raw, [("h", "l")], fluid)
            _phys_pods(res, T("Pression due au fluide"), r"p = \rho\, g\, h", "p = ρ g h", rf"p = {tex(rho)} \times {tex(_G0)} \times {_sci(h)[0]}",
                       p, r"\mathrm{Pa}", "Pa", [_q(p / 10**5, r"\mathrm{bar}", "bar"),
                                                 _q(p + 101325, r"\mathrm{Pa}", "Pa", caption=T("pression totale, avec l'atmosphère")),
                                                 _q((p + 101325) / 101325, r"\mathrm{atm}", "atm", caption=T("pression totale"))])
            return True
    # ---- density
    if re.search(r"masse\s+volumique|\bdensit[eé]\b|\bdensity\b", low) and "m" in vals and "V" in vals:
        m, V = vals["m"][0], vals["V"][0]
        if V == 0:
            raise ParseError(T("Le volume ne peut pas être nul."))
        rho = m / V
        _phys_interp(res, T("masse volumique"), raw, [("m", "m"), ("V", "V")])
        _phys_pods(res, T("Masse volumique"), r"\rho = \frac{m}{V}", "ρ = m / V", rf"\rho = \frac{{{_sci(m)[0]}}}{{{_sci(V)[0]}}}", rho,
                   r"\mathrm{kg/m^3}", "kg/m³",
                   [_q(rho / 1000, r"\mathrm{g/cm^3}", "g/cm³"),
                    note(T("Plus dense que l'eau : coule dans l'eau.") if rho > 1000 else
                         T("Moins dense que l'eau : flotte sur l'eau.") if rho < 1000 else T("Aussi dense que l'eau."))])
        return True
    # ---- acceleration from a change of speed
    if re.search(r"acc[eé]l[eé]ration|accelerat", low) and "t" in vals:
        mv = re.search(r"(?:de|from)\s+(\d+(?:\.\d+)?)\s*(km\s*/\s*h|m\s*/\s*s|mph)?\s*(?:à|a|to)\s+(\d+(?:\.\d+)?)\s*(km\s*/\s*h|m\s*/\s*s|mph)", low)
        if mv:
            u = re.sub(r"\s+", "", mv.group(4))
            f = _PHYS_UNITS[u][1]
            v1 = sp.Rational(mv.group(1)) * (_PHYS_UNITS[re.sub(r"\s+", "", mv.group(2))][1] if mv.group(2) else f)
            v2 = sp.Rational(mv.group(3)) * f
        elif "v" in vals:
            v1, v2 = 0, vals["v"][0]
        else:
            return False
        t = vals["t"][0]
        if t == 0:
            raise ParseError(T("La durée ne peut pas être nulle."))
        a = (v2 - v1) / t
        vshown = (f"{mv.group(1)} → {mv.group(3)} {re.sub(r'\s+', '', mv.group(4))}" if mv else raw["v"][0])
        _interp_parts(res, T("accélération moyenne"), [("v", vshown), ("Δt", raw["t"][0])])
        _phys_pods(res, T("Accélération moyenne"), r"a = \frac{\Delta v}{\Delta t}", "a = Δv / Δt",
                   rf"a = \frac{{{_sci(v2 - v1)[0]}\ \mathrm{{m/s}}}}{{{_sci(t)[0]}\ \mathrm{{s}}}}", a, r"\mathrm{m/s^2}", "m/s²",
                   [_q(a / _G0, "g", "g", caption=T("en multiples de g"))])
        return True
    return False


# ================================================================== round 9: element card, pH, concentration

_Z_SYMBOLS = list(chem.ATOMIC_WEIGHTS)          # in order of atomic number, H = 1 … No = 102
_ELEMENT_BY_NAME = {k: re.sub(r"\d+$", "", v) for k, v in chem.ELEMENT_NAMES.items()}
_ELEMENT_BY_NAME.update({"hydrogène": "H", "hydrogen": "H", "oxygène": "O", "oxygen": "O", "azote": "N", "nitrogen": "N",
                         "chlore": "Cl", "chlorine": "Cl", "fluor": "F", "brome": "Br", "iode": "I", "néon": "Ne",
                         "gallium": "Ga", "germanium": "Ge", "arsenic": "As", "sélénium": "Se", "selenium": "Se",
                         "rubidium": "Rb", "yttrium": "Y", "zirconium": "Zr", "niobium": "Nb", "molybdène": "Mo",
                         "molybdenum": "Mo", "palladium": "Pd", "cadmium": "Cd", "indium": "In", "antimoine": "Sb",
                         "antimony": "Sb", "tellure": "Te", "tellurium": "Te", "francium": "Fr", "astate": "At",
                         "astatine": "At", "osmium": "Os", "iridium": "Ir", "rhodium": "Rh", "ruthénium": "Ru",
                         "ruthenium": "Ru", "scandium": "Sc", "vanadium": "V", "néodyme": "Nd", "neodymium": "Nd",
                         "lanthane": "La", "lanthanum": "La", "cérium": "Ce", "cerium": "Ce", "europium": "Eu",
                         "gadolinium": "Gd", "hafnium": "Hf", "tantale": "Ta", "tantalum": "Ta", "rhénium": "Re",
                         "rhenium": "Re", "thallium": "Tl", "actinium": "Ac", "protactinium": "Pa", "neptunium": "Np",
                         "américium": "Am", "americium": "Am", "curium": "Cm", "technétium": "Tc", "technetium": "Tc",
                         "prométhium": "Pm", "promethium": "Pm"})
_ELEMENT_LABEL = {}
for _k, _v in _ELEMENT_BY_NAME.items():
    _ELEMENT_LABEL.setdefault(_v, {})
    _lang = "en" if _k in {"helium", "beryllium", "boron", "carbon", "fluorine", "neon", "magnesium", "aluminum",
                           "silicon", "phosphorus", "sulfur", "sulphur", "titanium", "chromium", "manganese", "iron",
                           "copper", "bromine", "silver", "tin", "iodine", "xenon", "cesium", "caesium", "barium",
                           "tungsten", "platinum", "gold", "mercury", "lead", "hydrogen", "oxygen", "nitrogen",
                           "chlorine", "selenium", "molybdenum", "antimony", "tellurium", "astatine", "ruthenium",
                           "neodymium", "lanthanum", "cerium", "tantalum", "rhenium", "americium", "technetium",
                           "promethium"} else "fr"
    _ELEMENT_LABEL[_v].setdefault(_lang, _k)
_MADELUNG = ["1s", "2s", "2p", "3s", "3p", "4s", "3d", "4p", "5s", "4d", "5p", "6s", "4f", "5d", "6p", "7s", "5f", "6d", "7p"]
_CAPACITY = {"s": 2, "p": 6, "d": 10, "f": 14}
_CONFIG_EXCEPTIONS = {
    "Cr": {"4s": 1, "3d": 5}, "Cu": {"4s": 1, "3d": 10}, "Nb": {"5s": 1, "4d": 4}, "Mo": {"5s": 1, "4d": 5},
    "Ru": {"5s": 1, "4d": 7}, "Rh": {"5s": 1, "4d": 8}, "Pd": {"5s": 0, "4d": 10}, "Ag": {"5s": 1, "4d": 10},
    "Pt": {"6s": 1, "5d": 9}, "Au": {"6s": 1, "5d": 10}, "La": {"4f": 0, "5d": 1}, "Ce": {"4f": 1, "5d": 1},
    "Gd": {"4f": 7, "5d": 1}, "Ac": {"5f": 0, "6d": 1}, "Th": {"5f": 0, "6d": 2}, "Pa": {"5f": 2, "6d": 1},
    "U": {"5f": 3, "6d": 1}, "Np": {"5f": 4, "6d": 1}, "Cm": {"5f": 7, "6d": 1},
}
_NOBLE = [(2, "He"), (10, "Ne"), (18, "Ar"), (36, "Kr"), (54, "Xe"), (86, "Rn")]
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _configuration(z):
    """Ground-state electron configuration as [(subshell, electrons)], in filling order, exceptions included."""
    left, occ = z, []
    for sub in _MADELUNG:
        if left <= 0:
            break
        k = min(left, _CAPACITY[sub[-1]])
        occ.append([sub, k])
        left -= k
    sym = _Z_SYMBOLS[z - 1]
    for sub, k in _CONFIG_EXCEPTIONS.get(sym, {}).items():
        for row in occ:
            if row[0] == sub:
                row[1] = k
                break
        else:
            occ.append([sub, k])
    occ.sort(key=lambda r: _MADELUNG.index(r[0]))
    return [(s, k) for s, k in occ if k > 0]


def _config_text(occ):
    return " ".join(f"{s}{str(k).translate(_SUP)}" for s, k in occ), r"\,".join(rf"\mathrm{{{s}}}^{{{k}}}" for s, k in occ)


def _element_symbol(text):
    t = text.strip().rstrip("?").strip()
    t = re.sub(r"^(?:l'\s*|le\s+|la\s+|du\s+|de\s+l'\s*|de\s+la\s+|de\s+|d'\s*|the\s+|of\s+(?:the\s+)?)", "", t, flags=re.I).strip()
    t = re.sub(r"^(?:[eé]l[eé]ment|element)\s+", "", t, flags=re.I).strip()
    if re.fullmatch(r"\d{1,3}", t) and 1 <= int(t) <= len(_Z_SYMBOLS):
        return _Z_SYMBOLS[int(t) - 1]
    if t in chem.ATOMIC_WEIGHTS:
        return t
    if t.capitalize() in chem.ATOMIC_WEIGHTS and len(t) <= 2 and t.lower() not in {"or", "as", "in", "no", "be", "he", "at"}:
        return t.capitalize()
    return _ELEMENT_BY_NAME.get(t.lower())


def handle_element(q, res):
    low = q.lower().replace("’", "'")
    m = re.match(r"^(?:quel(?:le)?\s+est\s+|what\s+is\s+|donne(?:r)?\s+)?(?:le\s+|la\s+|l'\s*|the\s+)?(?P<ask>num[eé]ro\s+atomique|"
                 r"configuration\s+[eé]lectronique|structure\s+[eé]lectronique|masse\s+atomique|nombre\s+d'[eé]lectrons|"
                 r"atomic\s+number|electron(?:ic)?\s+configuration|atomic\s+(?:mass|weight)|number\s+of\s+electrons|"
                 r"fiche|[eé]l[eé]ment|element)\s+(?:chimique\s+)?(?:de\s+l'\s*|du\s+|de\s+la\s+|de\s+|d'\s*|of\s+(?:the\s+)?|for\s+)?"
                 r"(?:l'[eé]l[eé]ment\s+|the\s+element\s+)?(?P<e>[\w'éèêàç-]+)\s*\??$", low)
    if not m:
        return False
    raw_e = q.strip().rstrip("?").strip().split()[-1].replace("’", "'").split("'")[-1]
    sym = _element_symbol(raw_e) or _element_symbol(m.group("e"))
    if not sym:
        return False
    z = _Z_SYMBOLS.index(sym) + 1
    ask = m.group("ask")
    labels = _ELEMENT_LABEL.get(sym, {})
    name = labels.get(pick("fr", "en")) or labels.get("fr") or labels.get("en") or sym
    occ = _configuration(z)
    full_t, full_l = _config_text(occ)
    core = next(((n, s) for n, s in reversed(_NOBLE) if n < z), None)
    short_t = short_l = None
    if core:
        core_occ = _configuration(core[0])
        rest = [r for r in occ if r not in core_occ]
        if sum(k for _, k in occ) - sum(k for _, k in rest) == core[0]:
            rt, rl = _config_text(rest)
            short_t, short_l = f"[{core[1]}] {rt}", rf"[\mathrm{{{core[1]}}}]\," + rl
    period = 1 + sum(1 for n, _ in _NOBLE if n < z)
    last = occ[-1][0] if sym not in _CONFIG_EXCEPTIONS else max(occ, key=lambda r: _MADELUNG.index(r[0]))[0]
    block = _configuration(z)[-1][0][-1] if sym not in _CONFIG_EXCEPTIONS else {"La": "f", "Ac": "f"}.get(sym, last[-1])
    if 57 <= z <= 71:
        group = T("lanthanide")
        block = "f"
    elif 89 <= z <= 103:
        group = T("actinide")
        block = "f"
    elif z == 2:
        group = "18"
    else:
        ns = sum(k for s, k in occ if s == f"{period}s")
        if block == "s":
            group = str(ns)
        elif block == "p":
            group = str(12 + sum(k for s, k in occ if s == f"{period}p"))
        else:
            group = str(ns + sum(k for s, k in occ if s == f"{period - 1}d"))
    shells = {}
    for s, k in occ:
        shells[int(s[0])] = shells.get(int(s[0]), 0) + k
    shells_t = " ".join(f"{'KLMNOPQ'[n - 1]}{str(k).translate(_SUP)}" for n, k in sorted(shells.items()))
    w = chem.ATOMIC_WEIGHTS[sym]
    res.interpretation(rf"\text{{{name}}}\ (\mathrm{{{sym}}})", f"{name} ({sym})")
    z_item = item(latex=rf"Z = {z}", text=f"Z = {z}")
    w_item = item(latex=rf"{w:g}\ \mathrm{{u}}", text=f"{w:g} u", caption=T("isotope le plus stable") if sym in chem.RADIOACTIVE else None)
    conf = [item(latex=full_l, text=full_t)] + ([item(latex=short_l, text=short_t)] if short_t else [])
    if sym in _CONFIG_EXCEPTIONS:
        conf.append(note(T("Exception à la règle de Klechkowski.")))
    if re.search(r"configuration|structure|electron", ask):
        res.add(T("Configuration électronique"), conf, primary=True)
        res.add(T("Numéro atomique"), z_item)
    elif re.search(r"masse|mass|weight", ask):
        res.add(T("Masse atomique"), w_item, primary=True)
        res.add(T("Numéro atomique"), z_item)
    else:
        res.add(T("Numéro atomique"), [z_item, note(T("%(z)s protons et %(z)s électrons dans l'atome neutre.", z=z))], primary=True)
        res.add(T("Configuration électronique"), conf)
    res.add(T("Position dans le tableau périodique"),
            [item(latex=rf"\text{{{T('période')} {period}, {T('groupe')} {group}, {T('bloc')} {block}}}",
                  text=f"{T('période')} {period}, {T('groupe')} {group}, {T('bloc')} {block}"),
             item(latex=rf"\text{{{shells_t}}}", text=shells_t, caption=T("électrons par couche"))])
    if not re.search(r"masse|mass|weight", ask):
        res.add(T("Masse atomique"), w_item)
    return True


_STRONG_ACIDS = {"HCl": 1, "HNO3": 1, "HBr": 1, "HI": 1, "HClO4": 1, "H2SO4": 2}
_STRONG_BASES = {"NaOH": 1, "KOH": 1, "LiOH": 1, "Ca(OH)2": 2, "Ba(OH)2": 2}
_WEAK = {"CH3COOH": ("acid", sp.Rational("4.76")), "HCOOH": ("acid", sp.Rational("3.75")), "HF": ("acid", sp.Rational("3.17")),
         "NH3": ("base", sp.Rational("9.25")), "HCN": ("acid", sp.Rational("9.21")), "C6H5COOH": ("acid", sp.Rational("4.20"))}
_EXTRA_SPECIES = {"acide fluorhydrique": "HF", "hydrofluoric acid": "HF", "acide formique": "HCOOH", "formic acid": "HCOOH",
                  "acide méthanoïque": "HCOOH", "acide éthanoïque": "CH3COOH", "acide bromhydrique": "HBr",
                  "acide iodhydrique": "HI", "acide perchlorique": "HClO4", "hydroxyde de calcium": "Ca(OH)2", "chaux": "Ca(OH)2",
                  "acide benzoïque": "C6H5COOH", "benzoic acid": "C6H5COOH", "acide cyanhydrique": "HCN",
                  "hydroxyde de lithium": "LiOH", "vinaigre": "CH3COOH", "vinegar": "CH3COOH"}
_CONC = r"(?P<c>\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*(?P<cu>mol\s*/\s*l|mol\s*\.\s*l\s*\^?\s*-1|mol\s*l\s*\^?\s*-1|mmol\s*/\s*l|m(?![a-z]))"


def _solute(text):
    t = re.sub(r"^(?:une\s+solution\s+(?:aqueuse\s+)?|a\s+solution\s+of\s+|solution\s+)?(?:d'\s*|de\s+|du\s+|of\s+)?", "", text.strip(),
               flags=re.I).strip()
    t = re.sub(r"^(?:l'\s*|la\s+|le\s+|the\s+)", "", t, flags=re.I).strip()
    f = _EXTRA_SPECIES.get(t.lower())
    if f:
        return f
    s = _species(t)
    return s[0] if s else None


def handle_solutions(q, res):
    low = q.lower().replace("’", "'")
    # pH of an acid or base solution
    m = re.match(r"^(?:quel\s+est\s+|calcule(?:r)?\s+|what\s+is\s+)?(?:le\s+|the\s+)?ph\s+(?:d'\s*une\s+solution\s+(?:aqueuse\s+)?|"
                 r"de\s+|du\s+|d'\s*|of\s+(?:an?\s+)?(?:solution\s+of\s+)?)?(?P<s>.+?)\s*(?:à|a|at|de|of|,|:)?\s*" + _CONC + r"\s*\??$", low) \
        or re.match(r"^(?:le\s+|the\s+)?ph\s+(?:d'\s*une\s+solution\s+|of\s+(?:an?\s+)?)?(?:à|at|de|of)?\s*" + _CONC +
                    r"\s+(?:d'\s*|de\s+|du\s+|of\s+)?(?P<s>.+?)\s*\??$", low)
    if m:
        orig = q[m.start("s"):m.end("s")]
        f = _solute(orig)
        if not f:
            return False
        c = sp.Rational(re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", m.group("c").replace(" ", "")))
        if m.group("cu").startswith("mmol"):
            c /= 1000
        if c <= 0:
            raise ParseError(T("La concentration doit être positive."))
        Kw = sp.Rational(1, 10**14)
        res.interpretation(rf"\mathrm{{pH}}\ ({chem.formula_latex(f)},\ c = {tex(c)}\ \mathrm{{mol/L}})",
                           f"pH ({f}, c = {_sci(c)[1]} mol/L)")
        if f in _STRONG_ACIDS or f in _STRONG_BASES:
            acid = f in _STRONG_ACIDS
            k = (_STRONG_ACIDS if acid else _STRONG_BASES)[f]
            ck = c * k
            x = ck / 2 + sp.sqrt(ck ** 2 / 4 + Kw)       # [H3O+] (acid) or [OH-] (base), water included
            pH = -sp.log(x, 10) if acid else 14 + sp.log(x, 10)
            exact = ck >= sp.Rational(1, 10**5)
            pH_simple = -sp.log(ck, 10) if acid else 14 + sp.log(ck, 10)
            if exact:
                x = ck
            formula = (r"\mathrm{pH} = -\log_{10} c" if acid else r"\mathrm{pH} = 14 + \log_{10} c") if k == 1 else \
                (rf"\mathrm{{pH}} = -\log_{{10}} ({k}c)" if acid else rf"\mathrm{{pH}} = 14 + \log_{{10}} ({k}c)")
            res.add(T("Formule"), item(latex=formula, text=formula.replace(r"\mathrm{pH}", "pH").replace(r"\log_{10}", "log₁₀")
                                       .replace("{", "").replace("}", "")))
            val = sp.nsimplify(pH_simple) if exact else pH
            res.add(T("pH"), _q(sp.N(val, 15) if not val.is_Rational else val, "", ""), primary=True)
            notes = [note(T("Acide fort : totalement dissocié dans l'eau.") if acid else T("Base forte : totalement dissociée dans l'eau."))]
            if f == "H2SO4":
                notes.append(note(T("Les deux acidités comptées comme fortes : approximation.")))
            if not exact:
                notes.append(note(T("Solution très diluée : l'autoprotolyse de l'eau est prise en compte.")))
            res.add(T("Remarques"), notes)
            conc = [x if acid else Kw / x, Kw / x if acid else x]
            conc = [v if v.is_Rational else sp.N(v, 15) for v in conc]
            res.add(T("Concentrations"), [_q(conc[0], r"\mathrm{mol/L}", "mol/L", caption="[H₃O⁺]"),
                                          _q(conc[1], r"\mathrm{mol/L}", "mol/L", caption="[OH⁻]")])
            return True
        if f in _WEAK:
            kind, pKa = _WEAK[f]
            Ka = 10 ** (-pKa)
            K = Ka if kind == "acid" else Kw / Ka
            x = (-K + sp.sqrt(K ** 2 + 4 * K * c)) / 2
            pH = -sp.log(x, 10) if kind == "acid" else 14 + sp.log(x, 10)
            res.add(T("Formule"), item(latex=r"K_a = \frac{x^2}{c - x},\quad \mathrm{pH} = -\log_{10} x" if kind == "acid" else
                                       r"K_b = \frac{x^2}{c - x},\quad \mathrm{pH} = 14 + \log_{10} x",
                                       text="Ka = x²/(c − x), pH = −log₁₀ x" if kind == "acid" else "Kb = x²/(c − x), pH = 14 + log₁₀ x"))
            res.add(T("pH"), _q(sp.N(pH, 15), "", ""), primary=True)
            res.add(T("Remarques"), [note(T("Acide faible, pKa = %(p)s.", p=_sci(pKa)[1]) if kind == "acid" else
                                          T("Base faible, pKa du couple = %(p)s.", p=_sci(pKa)[1])),
                                     _q(sp.N(100 * x / c, 15), r"\%", "%", caption=T("taux de dissociation"))])
            return True
        raise ParseError(T("pH connu pour les acides et bases fortes (HCl, NaOH…) et quelques acides faibles (acide acétique…)."))
    # concentration of a solution
    m = re.match(r"^(?:la\s+|the\s+)?(?:concentration|molarit[eé]|molarity)(?:\s+(?P<kind>massique|molaire|mass|molar))?\s+"
                 r"(?:de\s+|d'\s*|of\s+|when\s+dissolving\s+|en\s+dissolvant\s+)?(?P<g>\d+(?:\.\d+)?)\s*(?P<gu>mg|kg|g)\s+"
                 r"(?:de\s+|d'\s*|of\s+)?(?P<s>.+?)\s+(?:dans|in|pour|for)\s+(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|m3|m³|litres?|liters?)"
                 r"(?:\s+(?:d'eau|of\s+water|de\s+solution|of\s+solution))?\s*\??$", low) \
        or re.match(r"^(?:dissoudre|dissolve|on\s+dissout)\s+(?P<g>\d+(?:\.\d+)?)\s*(?P<gu>mg|kg|g)\s+(?:de\s+|d'\s*|of\s+)?(?P<s>.+?)\s+"
                    r"(?:dans|in)\s+(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|litres?|liters?)(?:\s+(?:d'eau|of\s+water))?\s*\??$", low)
    if m:
        orig = q[m.start("s"):m.end("s")]
        f = _solute(orig)
        if not f:
            return False
        g = sp.Rational(m.group("g")) * {"mg": sp.Rational(1, 1000), "kg": 1000}.get(m.group("gu"), 1)
        V = sp.Rational(m.group("v")) * {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10),
                                         "m3": 1000, "m³": 1000}.get(m.group("vu"), 1)
        if V == 0:
            raise ParseError(T("Le volume ne peut pas être nul."))
        M = sp.Rational(str(round(chem.molar_mass(chem.parse_formula(f)), 3)))
        cm, n = g / V, g / M
        of, sep = pick("de", "of"), pick(" : ", ": ")
        res.interpretation(rf"\text{{{T('solution')}}}\colon\; m = {_sci(g)[0]}\ \mathrm{{g}}\ \text{{{of}}}\ {chem.formula_latex(f)},\; "
                           rf"V = {_sci(V)[0]}\ \mathrm{{L}}", f"{T('solution')}{sep}m = {_sci(g)[1]} g {of} {f}, V = {_sci(V)[1]} L")
        res.add(T("Formule"), item(latex=r"C_m = \frac{m}{V},\quad c = \frac{n}{V} = \frac{m}{M\,V}", text="Cm = m / V, c = n / V = m / (M V)"))
        massic = _q(cm, r"\mathrm{g/L}", "g/L")
        molar = _q(n / V, r"\mathrm{mol/L}", "mol/L")
        if m.groupdict().get("kind") in ("massique", "mass"):
            res.add(T("Concentration massique"), massic, primary=True)
            res.add(T("Concentration molaire"), molar)
        else:
            res.add(T("Concentration molaire"), molar, primary=True)
            res.add(T("Concentration massique"), massic)
        res.add(T("Données"), [_q(M, r"\mathrm{g/mol}", "g/mol", caption=T("masse molaire de %(f)s", f=f)),
                               _q(n, r"\mathrm{mol}", "mol", caption=T("quantité de matière"))])
        return True
    return False


# ================================================================== round 9: everyday phrasings, BMI, clock time, sharing

_CLOCK = r"(\d{1,2})\s*(?:h|:|heures?)\s*(\d{2})?(?:\s*(?:min(?:utes?)?)?)?"
_DUR = r"(?:(\d+)\s*(?:h|heures?|hours?|hrs?)\s*(?:(\d+)\s*(?:min(?:utes?)?)?)?|(\d+)\s*(?:min(?:utes?)?|minutes?))"
_CLOCK_EN = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"


def _dur_minutes(m, i):
    h, mi, only = m.group(i), m.group(i + 1), m.group(i + 2)
    if only:
        return int(only)
    return int(h or 0) * 60 + int(mi or 0)


def handle_everyday_r9(q, res):
    low = q.lower().replace("’", "'").strip()
    # « prix après une remise de 20 % sur 45 € », « price after a 20% discount on $45 »
    m = re.match(r"^(?:quel\s+est\s+|what\s+is\s+)?(?:le\s+|the\s+)?(?:nouveau\s+|new\s+|final\s+)?(?:prix|price|montant|amount)\s+(?:final\s+|sold[eé]\s+)?"
                 r"(?:apr[eè]s|avec|after|with)\s+(?:une\s+|un\s+|a\s+|an\s+)?(.+)$", q, re.I)
    if m and re.search(r"%|pour\s*cent|percent", m.group(1)):
        if handle_percentages(m.group(1), res):
            return True
        if handle_everyday_extras(m.group(1), res):
            return True
    # « sales tax 8% on $250 », « TVA 20 % sur 100 € »
    m = re.match(r"^(?:the\s+|la\s+)?(sales\s+tax|vat|tva|tax|taxe)\s+(?:of\s+|de\s+|à\s+|at\s+)?(-?\d+(?:[.,]\d+)?\s*%)\s+(on|sur|pour|for)\s+(.+)$", q, re.I)
    if m:
        return handle_everyday_extras(f"{m.group(2)} {m.group(1) if m.group(1).lower() != 'taxe' else 'tva'} on {m.group(4)}", res)
    # « prix HT de 120 € TTC » (French standard rate when none is given)
    m = re.match(r"^(?:le\s+)?prix\s+ht\s+(?:de|d'un\s+(?:article|produit)\s+(?:de|à))\s+(.+?)\s+ttc$", q, re.I)
    if m and _amount(m.group(1)) is not None:
        if handle_everyday_extras(f"prix HT de {m.group(1)} TTC à 20 %", res):
            res.add(T("Remarque"), note(T("Taux de TVA non précisé : taux normal de 20 % (France).")))
            return True
    # rule of three in plain words: « 3 kg coûtent 7,5 €, combien coûtent 5 kg ? »
    m = re.match(r"^(?:si\s+)?(\d+(?:\.\d+)?)\s*([^\d,;]*?)\s+(?:co[uû]tent|co[uû]te|valent|vaut|p[eè]sent|p[eè]se|font|fait|=)\s+"
                 r"(\d+(?:\.\d+)?)\s*([^\d,;]*?)\s*[,;]\s*(?:alors\s+)?combien\s+(?:co[uû]tent|co[uû]te|valent|vaut|p[eè]sent|p[eè]se|font|fait|pour)\s+"
                 r"(\d+(?:\.\d+)?)\s*([^\d,;?]*?)\s*$", q, re.I)
    if m:
        a, ua, b, ub, c, uc = (m.group(i) for i in range(1, 7))
        return handle_everyday_extras(f"règle de trois {a} {ua} coûtent {b} {ub}, {c} {uc}".replace("  ", " "), res)
    # BMI
    m = re.match(r"^(?:l'\s*|the\s+|mon\s+|my\s+)?(?:imc|bmi|indice\s+de\s+masse\s+corporelle|body\s+mass\s+index)\s*(?:pour|de|for|of|with|avec|:)?\s*(.+)$",
                 low)
    if m:
        rest = m.group(1)
        mw = re.search(r"(\d+(?:\.\d+)?)\s*(kg|lbs?|livres|pounds)\b", rest)
        mh = re.search(r"(\d+(?:\.\d+)?)\s*(m|cm)\b(?!\s*\d)", rest) or re.search(r"(\d)\s*m\s*(\d{2})\b", rest)
        mft = re.search(r"(\d)\s*(?:ft|'|feet|foot)\s*(?:(\d{1,2})\s*(?:in|\"|inches?))?", rest)
        if not mw or not (mh or mft):
            raise ParseError(T("Donnez la masse et la taille, par ex. « IMC 70 kg 1,75 m »."))
        w = sp.Rational(mw.group(1)) * (sp.Rational("0.45359237") if mw.group(2).startswith(("lb", "liv", "pou")) else 1)
        if mft and not mh:
            h = (int(mft.group(1)) * 12 + int(mft.group(2) or 0)) * sp.Rational("0.0254")
            shown_h = mft.group(0).strip()
        elif mh.re.pattern.startswith(r"(\d)\s*m"):
            h = int(mh.group(1)) + sp.Rational(int(mh.group(2)), 100)
            shown_h = mh.group(0)
        else:
            h = sp.Rational(mh.group(1)) / (100 if mh.group(2) == "cm" else 1)
            shown_h = mh.group(0)
        if h <= 0 or h > 3:
            raise ParseError(T("Taille non plausible : donnez-la en mètres ou en centimètres."))
        bmi = w / h ** 2
        _interp_parts(res, T("indice de masse corporelle"), [(T("masse"), mw.group(0)), (T("taille"), shown_h)])
        res.add(T("Formule"), item(latex=r"\mathrm{IMC} = \frac{m}{t^2}" if pick("fr", "en") == "fr" else r"\mathrm{BMI} = \frac{m}{h^2}",
                                   text=pick("IMC = m / t²", "BMI = m / h²")))
        lt, tt, _ = _sci(sp.Float(round(float(bmi), 1)), 4)
        res.add(T("IMC"), item(latex=rf"{lt}\ \mathrm{{kg/m^2}}", text=f"{tt} kg/m²"), primary=True)
        b = float(bmi)
        cat = (T("maigreur") if b < 18.5 else T("corpulence normale") if b < 25 else T("surpoids") if b < 30 else
               T("obésité modérée") if b < 35 else T("obésité sévère") if b < 40 else T("obésité morbide"))
        lo, hi = sp.Rational(185, 10) * h ** 2, 25 * h ** 2
        res.add(T("Catégorie (OMS)"), [note(cat),
                                       item(latex=rf"{float(lo):.1f} - {float(hi):.1f}\ \mathrm{{kg}}", text=f"{float(lo):.1f} – {float(hi):.1f} kg",
                                            caption=T("masses correspondant à un IMC de 18,5 à 25 pour cette taille"))])
        res.add(T("Remarque"), note(T("Indicateur pour les adultes : il ne distingue pas la masse musculaire de la masse grasse.")))
        return True
    # clock time after a duration: « quelle heure sera-t-il 3 h 20 après 22 h 50 », « 22 h 50 + 3 h 20 heure »
    m = (re.match(r"^(?:quelle\s+heure\s+(?:sera-t-il|sera\s+t\s*-?\s*il|il\s+sera|est-il)\s+)?(?:dans\s+)?" + _DUR +
                  r"\s+(?:apr[eè]s|après)\s+" + _CLOCK + r"$", low)
         or re.match(r"^(?:il\s+est\s+)?" + _CLOCK + r"\s*[,;]?\s*(?:quelle\s+heure\s+(?:sera-t-il|sera\s+t\s*-?\s*il|il\s+sera)\s+)?(?:dans|\+|plus)\s+" +
                     _DUR + r"$", low))
    if m and not re.search(r"il\s+est|quelle\s+heure|\bdans\b|apr[eè]s", low):
        m = None          # « 3h20 + 2h55 » is a sum of durations
    if m:
        if low.startswith(("quelle", "dans")) or re.match(r"^\d+\s*(?:h|heures?|min)", low) and "après" in low or "apres" in low:
            dur = _dur_minutes(m, 1)
            start = int(m.group(4)) * 60 + int(m.group(5) or 0)
        else:
            start = int(m.group(1)) * 60 + int(m.group(2) or 0)
            dur = _dur_minutes(m, 3)
        return _clock_answer(res, start, dur, 1)
    m = re.match(r"^(?:what\s+time\s+(?:will\s+it\s+be|is\s+it)\s+)?(?:in\s+)?" + _DUR + r"\s+(?:after|from)\s+" + _CLOCK_EN + r"$", low) \
        or re.match(r"^(?:what\s+time\s+(?:will\s+it\s+be|is\s+it)\s+)?(?:in\s+)?" + _DUR + r"\s+(?:before)\s+" + _CLOCK_EN + r"$", low)
    if m and (m.group(5) or m.group(6)):
        hh = int(m.group(4)) % 12 + (12 if m.group(6) == "pm" else 0) if m.group(6) else int(m.group(4))
        start = hh * 60 + int(m.group(5) or 0)
        return _clock_answer(res, start, _dur_minutes(m, 1), -1 if " before " in low else 1)
    m = re.match(r"^(?:quelle\s+heure\s+[eé]tait-il\s+)?(?:il\s+y\s+a\s+)?" + _DUR + r"\s+avant\s+" + _CLOCK + r"$", low)
    if m:
        return _clock_answer(res, int(m.group(4)) * 60 + int(m.group(5) or 0), _dur_minutes(m, 1), -1)
    # proportional sharing: « partager 120 € en parts proportionnelles à 2, 3 et 5 »
    m = (re.match(r"^(?:partager|r[eé]partir|diviser)\s+(.+?)\s+(?:en\s+parts\s+)?(?:proportionnel(?:le)?s?|proportionnellement)\s+(?:à|a|aux)\s+(.+)$", q, re.I)
         or re.match(r"^(?:share|split|divide)\s+(.+?)\s+(?:in\s+the\s+)?(?:ratio|proportion(?:ally)?)\s+(?:of\s+|to\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:partager|r[eé]partir|share|split|divide)\s+(.+?)\s+(?:selon\s+(?:le\s+)?rapport|dans\s+le\s+rapport|in\s+the\s+ratio)\s+(.+)$", q, re.I))
    if m:
        total = _amount(m.group(1))
        parts = [sp.Rational(v.replace(",", ".")) for v in re.findall(r"\d+(?:[.,]\d+)?", re.sub(r"(\d),\s(?=\d)", r"\1 ; ", m.group(2)))]
        if total is None or len(parts) < 2:
            return False
        if any(p <= 0 for p in parts):
            raise ParseError(T("Les parts doivent être positives."))
        cur = re.search(r"€|\$|£|euros?|dollars?", m.group(1))
        unit = cur.group(0) if cur else ""
        S = sum(parts)
        shown = f"{_money(total)} {unit}".rstrip()
        res.interpretation(rf"\text{{{T('partage proportionnel')}}}\colon\; \text{{{shown}}},\ " + ":".join(tex(p) for p in parts),
                           f"{T('partage proportionnel')}{pick(' : ', ': ')}{shown}, " + ":".join(_pct_num(p) for p in parts))
        res.add(T("Parts"), [item(latex=rf"\frac{{{tex(p)}}}{{{tex(S)}}} \times {_money(total)} = {_money(total * p / S)}\ \text{{{unit}}}",
                                  text=f"{_pct_num(p)}/{_pct_num(S)} × {_money(total)} = {_money(total * p / S)} {unit}".rstrip())
                             for p in parts], primary=True)
        res.add(T("Valeur d'une part"), item(latex=rf"\frac{{{_money(total)}}}{{{tex(S)}}} = {_money(total / S)}\ \text{{{unit}}}",
                                             text=f"{_money(total)} / {_pct_num(S)} = {_money(total / S)} {unit}".rstrip()))
        return True
    # weighted mean « 12 coefficient 2 et 15 coefficient 3 »
    m = re.match(r"^(?:la\s+)?(?:moyenne(?:\s+pond[eé]r[eé]e)?|weighted\s+(?:mean|average))\s+(?:de\s+|des\s+notes\s+|of\s+)?(.+)$", low)
    if m and re.search(r"coef(?:ficient)?|poids|weight", m.group(1)):
        pairs = re.findall(r"(\d+(?:\.\d+)?)\s*(?:\(\s*)?(?:coef(?:ficient)?s?\.?|poids|weights?|avec\s+un\s+poids\s+de|with\s+weight)\s*(?:de\s+|of\s+)?(\d+(?:\.\d+)?)\s*\)?",
                           m.group(1))
        if len(pairs) >= 2:
            return handle_integer_functions("moyenne pondérée de " + ", ".join(a for a, _ in pairs) + " avec coefficients "
                                            + ", ".join(b for _, b in pairs), res)
    return False


def _clock_answer(res, start, dur, sign):
    if start >= 24 * 60:
        raise ParseError(T("Heure non valide."))
    end = start + sign * dur
    days, minute = divmod(end, 24 * 60)

    def hm(t):
        return pick(f"{t // 60} h {t % 60:02d}", f"{t // 60}:{t % 60:02d}")

    def dur_t(t):
        return pick(f"{t // 60} h {t % 60:02d}", f"{t // 60} h {t % 60:02d} min") if t >= 60 else f"{t} min"

    op = "+" if sign > 0 else "−"
    res.interpretation(rf"\text{{{hm(start)} {op} {dur_t(dur)}}}", f"{hm(start)} {op} {dur_t(dur)}")
    shift = "" if days == 0 else (T("le lendemain") if days == 1 else T("la veille") if days == -1 else
                                  T("%(n)s jours plus tard", n=days) if days > 0 else T("%(n)s jours plus tôt", n=-days))
    res.add(T("Heure"), item(latex=rf"\text{{{hm(minute)}}}" + (rf"\ \text{{({shift})}}" if shift else ""),
                             text=hm(minute) + (f" ({shift})" if shift else "")), primary=True)
    if pick("fr", "en") == "en":
        h12 = minute // 60 % 12 or 12
        res.add(T("Format 12 heures"), item(latex=rf"\text{{{h12}:{minute % 60:02d} {'AM' if minute < 720 else 'PM'}}}",
                                            text=f"{h12}:{minute % 60:02d} {'AM' if minute < 720 else 'PM'}"))
    tot = f"{'−' if end < 0 else ''}{abs(end) // 60} h {abs(end) % 60:02d}"
    calc = f"{hm(start)} {op} {dur_t(dur)} = {tot}" + (f" → {hm(minute)}" if days else "")
    res.add(T("Calcul"), item(latex=rf"\text{{{calc}}}", text=calc))
    return True


# ================================================================== round 9: phrasings routed to existing tools, small additions

_FR_UNITS = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
             "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
             "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}
_EN_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
             "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
             "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
             "eighty": 80, "ninety": 90}
_SCALES = {"cent": 100, "cents": 100, "hundred": 100, "mille": 1000, "thousand": 1000, "million": 10**6, "millions": 10**6,
           "milliard": 10**9, "milliards": 10**9, "billion": 10**9}
_NUMBER_WORD = r"(?:" + "|".join(sorted({*_FR_UNITS, *_EN_UNITS, *_SCALES, "et", "and"}, key=len, reverse=True)) + r")"
_OPS = [(r"multipli[eé]e?s?\s+par|multiplied\s+by|fois|times", "*"), (r"divis[eé]e?s?\s+par|divided\s+by", "/"),
        (r"plus", "+"), (r"moins|minus", "-"), (r"au\s+carr[eé]|squared", "^2"), (r"au\s+cube|cubed", "^3")]


def _words_to_int(words):
    """« cent vingt-trois » -> 123, « quatre-vingt-dix-sept » -> 97, « two thousand twenty six » -> 2026 (None if not a number)."""
    toks = [t for t in re.split(r"[\s-]+", words.lower().strip()) if t]
    if not toks or all(t in ("et", "and") for t in toks):
        return None
    total = current = 0
    prev = None
    for t in toks:
        if t in ("et", "and"):
            prev = t
            continue
        if t in ("vingt", "vingts") and prev == "quatre":
            current += 76
        elif t in _FR_UNITS or t in _EN_UNITS:
            current += _FR_UNITS.get(t, _EN_UNITS.get(t))
        elif t in ("cent", "cents", "hundred"):
            current = (current or 1) * 100
        elif t in _SCALES:
            total += (current or 1) * _SCALES[t]
            current = 0
        else:
            return None
        prev = t
    return total + current


def _words_expression(q):
    """« cent vingt-trois plus quarante-cinq » -> '123 + 45', or None when the query is not only number words and operators."""
    low = re.sub(r"^(?:combien\s+(?:font|fait)|calcule[rz]?|how\s+much\s+is|what\s+is|what's)\s+", "", q.lower().strip())
    low = re.sub(r"\s*(?:=\s*)?\??$", "", low)
    ops = "|".join(f"(?:{p})" for p, _ in _OPS)
    parts = re.split(rf"\s+({ops})(?=\s|$)", low)
    out, words_seen = [], False
    for i, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        if i % 2 == 1:
            out.append(next(sym for p, sym in _OPS if re.fullmatch(p, part)))
            continue
        if re.fullmatch(r"-?\d+(?:\.\d+)?", part):
            out.append(part)
            continue
        if not re.fullmatch(rf"{_NUMBER_WORD}(?:[\s-]+{_NUMBER_WORD})*", part):
            return None
        v = _words_to_int(part)
        if v is None:
            return None
        out.append(str(v))
        words_seen = True
    if not words_seen or not out:
        return None
    return " ".join(out).replace(" ^", "^")


def _dispatch(q2, res, skip, fall_through=False):
    """Answer the rewritten query q2 with the other handlers. With fall_through, a failure leaves res as it was and
    returns False, so that the original query goes on to the handlers after ``skip``."""
    n, volatile = len(res.pods), res.volatile
    try:
        for handler in HANDLERS:
            if handler is skip:
                continue
            if handler(q2, res):
                return True
    except ParseError:
        if not fall_through:
            raise
    del res.pods[n:]
    res.volatile = volatile
    return False


_INVERSE_UNKNOWN = [("a", r"c[oô]t[eé]|side(?:\s+length)?|ar[eê]te|edge"), ("r", r"rayon|radius"), ("d", r"diam[eè]tre|diameter"),
                    ("h", r"hauteur|height")]
_INVERSE_KNOWN = [("area", r"aire|surface|superficie|area|surface\s+area"), ("perimeter", r"p[eé]rim[eè]tre|circonf[eé]rence|perimeter|circumference"),
                  ("volume", r"volume"), ("diagonal", r"diagonale|diagonal")]
_CARD_RANKS = {r"as|aces?": ("as", "aces", 4, 4), r"rois?|kings?": ("rois", "kings", 4, 4), r"dames?|reines?|queens?": ("dames", "queens", 4, 4),
               r"valets?|jacks?": ("valets", "jacks", 4, 4), r"c(?:œ|oe)urs?|hearts?": ("cœurs", "hearts", 13, 8),
               r"piques?|spades?": ("piques", "spades", 13, 8), r"carreaux?|diamonds?": ("carreaux", "diamonds", 13, 8),
               r"tr[eè]fles?|clubs?": ("trèfles", "clubs", 13, 8), r"figures?|face\s+cards?|t[eê]tes?": ("figures", "face cards", 12, 12),
               r"cartes?\s+rouges?|red\s+cards?|rouges?|reds?": ("cartes rouges", "red cards", 26, 16),
               r"cartes?\s+noires?|black\s+cards?|noires?|blacks?": ("cartes noires", "black cards", 26, 16)}


_EMPTY_COMMANDS = {
    r"d[eé]riv[eé]e|d[eé]river|derivative|differentiate": ("dérivée de x^2 sin(x)", "derivative of x^2 sin(x)"),
    r"int[eé]grale|int[eé]grer|integral|integrate|primitive|antiderivative": ("intégrale de x e^x", "integral of x e^x"),
    r"limite|limit": ("limite de sin(x)/x en 0", "limit of sin(x)/x as x -> 0"),
    r"r[eé]soudre|solve": ("résoudre x^2 - 5x + 6 = 0", "solve x^2 - 5x + 6 = 0"),
    r"factoriser|factor(?:ise|ize)?": ("factoriser x^2 - 4", "factor x^2 - 4"),
    r"d[eé]velopper|expand": ("développer (x + 1)^3", "expand (x + 1)^3"),
    r"simplifier|simplify": ("simplifier (x^2 - 1)/(x - 1)", "simplify (x^2 - 1)/(x - 1)"),
    r"tracer|plot|graph": ("tracer sin(x)", "plot sin(x)"),
}


def handle_r9_misc(q, res):
    low = q.lower().replace("’", "'").strip()
    for pat, (fr, en) in _EMPTY_COMMANDS.items():
        m = re.fullmatch(rf"(?:la\s+|le\s+|l'\s*|the\s+)?({pat})(?:\s+(?:de|du|des|d'|of|for))?\s*:?", low)
        if m:
            raise ParseError(T("Il manque l'expression après « %(c)s » : par exemple « %(e)s ».", c=m.group(1), e=pick(fr, en)))
    # « le triangle 5, 12, 13 est-il rectangle », « is a 5, 12, 13 triangle right-angled »
    m = (re.match(r"^(?:le\s+)?triangle\s+(?:de\s+c[oô]t[eé]s\s+|dont\s+les\s+c[oô]t[eé]s\s+(?:sont|mesurent)\s+)?" + _NUMS3 +
                  r"\s+(?:est[- ]il|est)\s+(?:un\s+triangle\s+)?rectangle$", low)
         or re.match(r"^(?:is\s+)?(?:a\s+|the\s+)?(?:triangle\s+(?:with\s+sides\s+)?)?" + _NUMS3 + r"(?:\s+triangle)?\s+(?:is\s+)?(?:a\s+)?"
                     r"right(?:[- ]angled)?(?:\s+triangle)?$", low)
         or re.match(r"^(?:is\s+)?(?:a\s+|the\s+)?triangle\s+(?:with\s+sides\s+)?" + _NUMS3 + r"\s+(?:a\s+)?right(?:[- ]angled)?(?:\s+triangle)?$", low))
    if m:
        a, b, c = sorted(sp.Rational(m.group(k)) for k in (1, 2, 3))
        if a + b <= c:
            raise ParseError(T("Ces longueurs ne forment pas un triangle (inégalité triangulaire)."))
        res.interpretation(rf"\text{{{T('triangle de côtés')}}}\ {tex(a)},\ {tex(b)},\ {tex(c)}", f"{T('triangle de côtés')} {a}, {b}, {c}")
        lhs, rhs = a ** 2 + b ** 2, c ** 2
        rel = "=" if lhs == rhs else r"\neq"
        res.add(T("Réponse"), note(T("Oui : le triangle est rectangle (réciproque du théorème de Pythagore).") if lhs == rhs else
                                   T("Non : le triangle n'est pas rectangle.")), primary=True)
        res.add(T("Vérification"), item(latex=rf"{tex(a)}^2 + {tex(b)}^2 = {tex(lhs)}\ {rel}\ {tex(rhs)} = {tex(c)}^2",
                                        text=f"{a}² + {b}² = {lhs} {'=' if lhs == rhs else '≠'} {rhs} = {c}²"))
        if lhs != rhs:
            res.add(T("Nature"), note(T("Acutangle : tous les angles sont aigus.") if lhs > rhs else T("Obtusangle : un angle est obtus.")))
        return True
    # inverse problems: « côté d'un carré d'aire 50 », « radius of a circle with area 10 »
    for unk, upat in _INVERSE_UNKNOWN:
        m = re.match(rf"^(?:quel(?:le)?\s+est\s+|what\s+is\s+|find\s+)?(?:le\s+|la\s+|l'\s*|the\s+)?(?:{upat})\s+(?:d'\s*|de\s+|du\s+|of\s+)"
                     rf"(?:une?\s+|la\s+|le\s+|l'\s*|an?\s+|the\s+)?(?P<shape>.+?)\s+(?:d'\s*|de\s+|dont\s+l'\s*|dont\s+la\s+|dont\s+le\s+|with\s+(?:an?\s+)?|"
                     rf"of\s+|having\s+(?:an?\s+)?)(?P<known>{'|'.join(p for _, p in _INVERSE_KNOWN)})\s*(?:est\s+|is\s+|de\s+|of\s+|=|:)?\s*"
                     rf"(?:[eé]gale?\s+[aà]\s+)?(?P<v>{_NUM_RE})\s*(?P<unit>[a-zµ]+[²³23]?)?$", low)
        if not m:
            continue
        shape = next((s_ for s_ in _SHAPE_ORDER if re.fullmatch(rf"(?:{_SHAPES[s_][0]})", m.group("shape").strip())), None)
        known = next(k for k, p in _INVERSE_KNOWN if re.fullmatch(p, m.group("known")))
        if not shape:
            return False
        _, names, formulas = _SHAPES[shape]
        target = "r" if unk == "d" else unk
        if known not in formulas or names != [target]:
            return False
        value = parse_math(m.group("v").replace(",", "."))
        sym = _SYMBOL_OF[target]
        sols = [s_ for s_ in sp.solve(sp.Eq(formulas[known], value), sym) if s_.is_positive]
        if not sols:
            raise ParseError(T("Aucune dimension positive ne correspond."))
        sol = sp.nsimplify(sols[0]) * (2 if unk == "d" else 1)
        unit = m.group("unit") or ""
        lu = re.sub(r"[²³23]$", "", unit)
        label = {"a": T("Côté"), "r": T("Rayon"), "d": T("Diamètre"), "h": T("Hauteur")}[unk]
        qlabel, qsym = _QUANTITY_LABELS[known]
        res.interpretation(rf"\text{{{label} ({m.group('shape').strip()}, {qlabel().lower()} = {m.group('v')}{(' ' + unit) if unit else ''})}}",
                           f"{label} ({m.group('shape').strip()}, {qlabel().lower()} = {m.group('v')}{(' ' + unit) if unit else ''})")
        res.add(T("Formule"), item(latex=f"{qsym} = {tex(formulas[known])}", text=f"{qsym} = {txt(formulas[known])}"))
        approx = "" if sol.is_Rational else f" ≈ {_sci(sp.N(sol, 15))[1]}"
        res.add(label, item(latex=rf"{'d' if unk == 'd' else tex(sym)} = {tex(sol)}" + (rf" \approx {_sci(sp.N(sol, 15))[0]}" if approx else "")
                            + (rf"\ \text{{{lu}}}" if lu else ""),
                            text=f"{'d' if unk == 'd' else sym} = {txt(sol)}{approx}" + (f" {lu}" if lu else "")), primary=True)
        return True
    # pyramid, cone, prism or cylinder from the area of the base: « volume d'une pyramide de base 9 m² et hauteur 4 m »
    m = re.match(r"^(?:le\s+|the\s+)?volume\s+(?:d'\s*une?\s+|du\s+|de\s+la\s+|of\s+an?\s+)?(?P<s>pyramide|c[oô]ne|prisme|cylindre|pyramid|cone|prism|cylinder)"
                 r"\s+(?:de\s+|d'\s*|with\s+(?:a\s+)?|dont\s+la\s+)?(?:base|aire\s+de\s+(?:la\s+)?base|base\s+area|surface\s+de\s+base)\s*(?:de\s+|of\s+|=|:)?\s*"
                 rf"(?P<B>{_NUM_RE})\s*(?P<bu>[a-z]+(?:²|\^2|2))?\s*(?:,|et|and)?\s*(?:de\s+|d'\s*|a\s+|an\s+)?(?:hauteur|height)\s*(?:de\s+|of\s+|=|:)?\s*"
                 rf"(?P<h>{_NUM_RE})\s*(?P<hu>[a-z]+)?$", low)
    if m:
        B, h = parse_math(m.group("B").replace(",", ".")), parse_math(m.group("h").replace(",", "."))
        third = m.group("s").startswith(("pyram", "c"))
        V = B * h / 3 if third else B * h
        unit = m.group("hu") or ""
        res.interpretation(rf"\text{{{T('Volume')} ({m.group('s')}, {T('base')} {m.group('B')}{' ' + m.group('bu') if m.group('bu') else ''}, "
                           rf"{T('hauteur')} {m.group('h')}{' ' + unit if unit else ''})}}",
                           f"{T('Volume')} ({m.group('s')}, {T('base')} {m.group('B')}{' ' + m.group('bu') if m.group('bu') else ''}, "
                           f"{T('hauteur')} {m.group('h')}{' ' + unit if unit else ''})")
        res.add(T("Formule"), item(latex=r"V = \frac{\mathcal{B}\, h}{3}" if third else r"V = \mathcal{B}\, h",
                                   text="V = B h / 3" if third else "V = B h"))
        res.add(T("Volume"), item(latex=rf"V = {tex(V)}" + (rf"\ \mathrm{{{unit}^3}}" if unit else ""),
                                  text=f"V = {txt(V)}" + (f" {unit}³" if unit else "")), primary=True)
        return True
    # range of a function on an interval: « image de [0, 2] par x^2 - 1 », « range of x^2 - 1 on [0, 2] »
    m = (re.match(r"^(?:l'\s*)?(?:ensemble\s+)?image\s+de\s+(?P<I>[\[\]][^\]\[]+[\[\]])\s+par\s+(?:la\s+fonction\s+)?(?:f\s*:\s*x\s*(?:->|↦|→)\s*)?(?P<f>.+)$", low)
         or re.match(r"^(?:l'\s*)?(?:ensemble\s+)?image\s+de\s+(?:la\s+fonction\s+)?(?P<f>.+?)\s+sur\s+(?P<I>[\[\]][^\]\[]+[\[\]])$", low)
         or re.match(r"^(?:the\s+)?range\s+of\s+(?:the\s+function\s+)?(?P<f>.+?)\s+(?:on|over|for\s+x\s+in)\s+(?P<I>[\[\]][^\]\[]+[\[\]])$", low))
    if m:
        mi = re.fullmatch(r"([\[\]])\s*([^,;]+?)\s*[,;]\s*([^,;]+?)\s*([\[\]])", m.group("I").strip())
        if not mi:
            return False
        a, b = parse_math(mi.group(2)), parse_math(mi.group(3))
        text = _function_text(m.group("f"))
        f = parse_math(text)
        if not isinstance(f, sp.Expr) or len(f.free_symbols) != 1:
            raise ParseError(T("Une fonction d'une variable est attendue."))
        x = next(iter(f.free_symbols))
        I = sp.Interval(a, b, left_open=mi.group(1) == "]", right_open=mi.group(4) == "[")
        res.interpretation(rf"f({tex(x)}) = {tex(parse_display(text))},\quad {tex(x)} \in {sp.latex(I)}",
                           f"f({x}) = {text}, {x} ∈ {_set_text(I)}")
        res.pod(T("Image"), lambda: _set_items(sp.calculus.util.function_range(f, x, I), Symbol("y")), budget=8, primary=True)
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(parse_display(text)), f)], xrange=(float(a), float(b))), budget=4)
        return True
    # sign of a function: « where is x^3 - x positive », « quand x^2 - 4 est-elle négative »
    m = (re.match(r"^(?:where|when|for\s+which\s+x)\s+is\s+(?P<f>.+?)\s+(?P<s>positive|negative|non-?negative|non-?positive|zero)$", low)
         or re.match(r"^(?:o[uù]|quand|pour\s+quel(?:le)?s\s+valeurs\s+de\s+x)\s+(?:la\s+fonction\s+)?(?P<f>.+?)\s+est[- ](?:il|elle)\s+"
                     r"(?:strictement\s+)?(?P<s>positi(?:f|ve)|n[eé]gati(?:f|ve)|nulle?)$", low))
    if m:
        s_ = m.group("s")
        rel = (">" if s_.startswith("posit") else "<" if s_.startswith(("negat", "négat", "negat")) else ">=" if s_.startswith("non-neg") or
               s_.startswith("nonneg") else "<=" if s_.startswith(("non-pos", "nonpos")) else "=")
        if s_.startswith("n") and s_[1:3] in ("ég", "eg"):
            rel = "<"
        return _dispatch(f"{_function_text(m.group('f'))} {rel} 0", res, handle_r9_misc)
    # numbers in words: « cent vingt-trois plus quarante-cinq »
    expr = _words_expression(q)
    if expr:
        return _dispatch(expr, res, handle_r9_misc)
    m = re.match(r"^(?P<w>.+?)\s+(?:en\s+chiffres|in\s+(?:digits|figures|numbers))$", low)
    if m and re.fullmatch(rf"{_NUMBER_WORD}(?:[\s-]+{_NUMBER_WORD})*", m.group("w")):
        v = _words_to_int(m.group("w"))
        if v is not None:
            res.interpretation(rf"\text{{{m.group('w')}}}", m.group("w"))
            res.add(T("En chiffres"), item(sp.Integer(v)), primary=True)
            return True
    # cards: « tirer 2 as dans un jeu de 52 cartes », « probability of drawing 2 aces »
    m = re.match(r"^(?:(?:la\s+)?probabilit[eé]\s+de\s+|(?:the\s+)?probability\s+of\s+)?(?:tirer|piocher|obtenir|avoir|drawing|getting|draw)\s+"
                 r"(?P<k>\d+|deux|trois|quatre|un|une|two|three|four|one|an?)\s+(?P<what>[a-zœéèêû ]+?)"
                 r"(?:\s+(?:en\s+(?:tirant|piochant)|(?:when\s+)?drawing|in|parmi|sur|out\s+of|from)\s+(?P<n>\d+|deux|trois|quatre|cinq|two|three|four|five)\s+cartes?|"
                 r"\s+(?:in|from|out\s+of)\s+(?P<n2>\d+)\s+(?:cards?|draws?))?"
                 r"(?:\s+(?:dans|d'|from|in|with)\s*(?:un|une|le|a|the)?\s*(?:jeu|paquet|deck)\s+(?:de\s+|of\s+)?(?P<N>52|32|54)\s*(?:cartes|cards)?|"
                 r"\s+(?:from|in)\s+(?:a\s+)?(?P<N2>52|32)[- ]card\s+deck|\s+(?:from|in|dans)\s+(?:a|un)\s+(?:deck|jeu)(?:\s+of\s+cards)?)?$", low)
    if m:
        words = {"un": 1, "une": 1, "one": 1, "a": 1, "an": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4, "four": 4, "cinq": 5, "five": 5}
        k = int(m.group("k")) if m.group("k").isdigit() else words[m.group("k")]
        nraw = m.group("n") or m.group("n2")
        n = (int(nraw) if nraw.isdigit() else words[nraw]) if nraw else k
        N = int(m.group("N") or m.group("N2") or 52)
        what = m.group("what").strip()
        found = next((v for p, v in _CARD_RANKS.items() if re.fullmatch(rf"(?:{p})", what)), None)
        if not found:
            return False
        fr, en, K52, K32 = found
        if k == 1 and n == 1 and not (m.group("N") or m.group("N2")):
            return False          # a single card: the card handler further down
        K = K52 if N in (52, 54) else K32
        if k > n or n > N or k > K:
            raise ParseError(T("Tirage impossible avec ce jeu."))
        P = sp.binomial(K, k) * sp.binomial(N - K, n - k) / sp.binomial(N, n)
        plural = pick(fr, en)
        label = plural if k != 1 else " ".join(w if w == "as" else "ace" if w == "aces" else re.sub(r"(?<=[a-zœèé])[sx]$", "", w)
                                                for w in plural.split())
        cards = T("%(n)s carte parmi %(N)s", n=n, N=N) if n == 1 else T("%(n)s cartes parmi %(N)s", n=n, N=N)
        res.interpretation(rf"\text{{{T('tirage sans remise')}{pick(' : ', ': ')}{k} {label}, {cards}}}",
                           f"{T('tirage sans remise')}{pick(' : ', ': ')}{k} {label}, {cards}")
        res.add(T("Probabilité"), [item(latex=rf"P = \frac{{\binom{{{K}}}{{{k}}} \binom{{{N - K}}}{{{n - k}}}}}{{\binom{{{N}}}{{{n}}}}} = {tex(P)}"
                                           + (rf" \approx {_sci(sp.N(P, 15))[0]}" if P not in (0, 1) else ""),
                                           text=f"P = C({K},{k}) C({N - K},{n - k}) / C({N},{n}) = {txt(P)}"
                                           + (f" ≈ {_sci(sp.N(P, 15))[1]}" if P not in (0, 1) else "")),
                                      item(latex=rf"{_sci(sp.N(100 * P, 15))[0]}\,\%", text=f"{_sci(sp.N(100 * P, 15))[1]} %")], primary=True)
        res.add(T("Loi hypergéométrique"), note(T("%(K)s %(w)s dans un jeu de %(N)s cartes ; probabilité d'en obtenir exactement %(k)s "
                                                    "en tirant %(n)s cartes sans remise.", K=K, w=plural, N=N, n=n, k=k)))
        if n > k or k > 1:
            atl = 1 - sp.binomial(N - K, n) / sp.binomial(N, n)
            res.add(T("Au moins un"), item(latex=rf"1 - \frac{{\binom{{{N - K}}}{{{n}}}}}{{\binom{{{N}}}{{{n}}}}} = {tex(atl)} \approx {_sci(sp.N(atl, 15))[0]}",
                                           text=f"{txt(atl)} ≈ {_sci(sp.N(atl, 15))[1]}"))
        return True
    # lists ending with « et » / « and »: « moyenne de 12, 15, 9 et 20 »
    m = re.match(r"^(?P<head>.+?\b(?:de|des|du|of)\s+)(?P<list>-?\d+(?:\.\d+)?(?:\s*[,;]\s*-?\d+(?:\.\d+)?)+)\s+(?:et|and)\s+(?P<last>-?\d+(?:\.\d+)?)$", q, re.I)
    if m:
        return _dispatch(f"{m.group('head')}{m.group('list')}, {m.group('last')}", res, handle_r9_misc, fall_through=True)
    return False


def handle_number_property(q, res):
    """« 15 est-il un nombre triangulaire ? », « is 28 a perfect number »: late, after the richer number tools."""
    low = q.lower().replace("’", "'").strip()
    m = (re.match(r"^(?P<n>\d+)\s+est[- ]il\s+(?:un\s+)?(?:nombre\s+)?(?P<k>triangulaire|carr[eé](?:\s+parfait)?|cube(?:\s+parfait)?|parfait|"
                  r"de\s+fibonacci|pair|impair|premier|pentagonal|hexagonal)$", low)
         or re.match(r"^is\s+(?P<n>\d+)\s+(?:a\s+|an\s+)?(?P<k>triangular|(?:perfect\s+)?square|(?:perfect\s+)?cube|perfect|fibonacci|even|odd|"
                     r"prime|pentagonal|hexagonal)(?:\s+number)?$", low))
    if m:
        n, k = int(m.group("n")), m.group("k")
        if n > 10**15:
            return False
        def tri(n_):
            t = (math.isqrt(8 * n_ + 1) - 1) // 2
            return t if t * (t + 1) // 2 == n_ else None
        if re.match(r"triang", k):
            t = tri(n)
            ok, why = t is not None, (f"{n} = T{t} = 1 + 2 + … + {t} = {t}×{t + 1}/2" if t else
                                      T("8n + 1 = %(v)s n'est pas un carré parfait.", v=8 * n + 1))
            name = T("nombre triangulaire")
        elif re.match(r"(?:perfect\s+)?square|carr", k):
            r_ = math.isqrt(n)
            ok, why, name = r_ * r_ == n, f"{n} = {r_}²" if r_ * r_ == n else f"{r_}² = {r_ * r_} < {n} < {(r_ + 1) ** 2} = {r_ + 1}²", T("carré parfait")
        elif re.match(r"(?:perfect\s+)?cube|cube", k):
            r_ = round(n ** (1 / 3))
            r_ = next((c for c in (r_ - 1, r_, r_ + 1) if c >= 0 and c ** 3 == n), None)
            ok, why, name = r_ is not None, f"{n} = {r_}³" if r_ is not None else T("%(n)s n'est la puissance troisième d'aucun entier.", n=n), T("cube parfait")
        elif re.match(r"parfait|perfect", k):
            sd = sum(sp.divisors(n)) - n if n > 0 else 0
            ok, why, name = sd == n, T("somme des diviseurs propres : %(s)s", s=sd), T("nombre parfait")
        elif re.match(r"(?:de\s+)?fibonacci", k):
            ok = any(math.isqrt(5 * n * n + e) ** 2 == 5 * n * n + e for e in (4, -4) if 5 * n * n + e >= 0)
            why, name = T("5n² + 4 ou 5n² − 4 est un carré parfait.") if ok else T("Ni 5n² + 4 ni 5n² − 4 n'est un carré parfait."), T("nombre de Fibonacci")
        elif re.match(r"pentag", k):
            t = (1 + math.isqrt(1 + 24 * n)) // 6
            ok = math.isqrt(1 + 24 * n) ** 2 == 1 + 24 * n and (1 + math.isqrt(1 + 24 * n)) % 6 == 0
            why, name = (f"{n} = P{t} = {t}(3×{t} − 1)/2" if ok else T("Pas de la forme k(3k − 1)/2.")), T("nombre pentagonal")
        elif re.match(r"hexag", k):
            t = (1 + math.isqrt(1 + 8 * n)) // 4
            ok = math.isqrt(1 + 8 * n) ** 2 == 1 + 8 * n and (1 + math.isqrt(1 + 8 * n)) % 4 == 0
            why, name = (f"{n} = H{t} = {t}(2×{t} − 1)" if ok else T("Pas de la forme k(2k − 1).")), T("nombre hexagonal")
        elif re.match(r"pair|even", k) and not k.startswith("im"):
            ok, why, name = n % 2 == 0, f"{n} = 2 × {n // 2}" + ("" if n % 2 == 0 else " + 1"), T("nombre pair")
        elif re.match(r"impair|odd", k):
            ok, why, name = n % 2 == 1, f"{n} = 2 × {n // 2}" + (" + 1" if n % 2 else ""), T("nombre impair")
        else:
            ok = sp.isprime(n)
            why = T("aucun diviseur autre que 1 et lui-même") if ok else " × ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in sp.factorint(n).items()) if n > 1 else T("1 n'est pas premier par convention.")
            name = T("nombre premier")
        question = f"{n}{colon()}{name}{pick(' ?', '?')}"
        res.interpretation(rf"\text{{{question}}}", question)
        res.add(T("Réponse"), note(T("Oui, %(n)s est un %(k)s.", n=n, k=name) if ok else T("Non, %(n)s n'est pas un %(k)s.", n=n, k=name)),
                primary=True)
        res.add(T("Justification"), note(why))
        return True
    return False


# ================================================================== p5: geometry extras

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


def handle_polygon_angles(q, res):
    low = q.lower().replace("’", "'")
    kind = ("sum" if re.search(r"somme\s+des\s+angles|sum\s+of\s+(?:the\s+)?(?:interior\s+)?angles", low) else
            "diag" if re.search(r"nombre\s+de\s+diagonales|number\s+of\s+diagonals|how\s+many\s+diagonals", low) else
            "angle" if re.search(r"(?:angle|interior\s+angle|angle\s+int[eé]rieur)\s+(?:d'un|of\s+an?|of\s+a\s+regular|in\s+an?)", low) else None)
    if not kind:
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


# ================================================================== p5: analysis extras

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


# ================================================================== p5: statistics and probability extras

_NUM_P = r"(-?\d+(?:[.,]\d+)?)"


def handle_stats_extras(q, res):
    low = q.lower().replace("’", "'")
    m = re.search(r"(?:z[- ]?score|cote\s+z|score\s+z|score\s+standard|standard\s+score)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(?:x\s*=\s*)?"
                  + _NUM_P, low)
    if m:
        x = sp.Rational(m.group(1).replace(",", "."))
        mu = _num_after(r"moyenne|mean|μ|mu", low)
        sd = _num_after(r"[eé]cart[- ]type|standard\s+deviation|sd|σ|sigma", low)
        if mu is None or sd is None or sd <= 0:
            raise ParseError(T("Précisez la moyenne et l'écart type (positif)."))
        z = (x - mu) / sd
        res.interpretation(rf"z = \frac{{x - \mu}}{{\sigma}},\quad x = {tex(x)},\ \mu = {tex(mu)},\ \sigma = {tex(sd)}",
                           f"z = (x − μ)/σ, x = {x}, μ = {mu}, σ = {sd}")
        res.add(T("Score z"), item(latex=rf"z = \frac{{{tex(x)} - {tex(mu)}}}{{{tex(sd)}}} = {tex(z)}" +
                                         ("" if z.is_Integer else rf" \approx {float(z):.6g}"),
                                   text=f"z = {z}" + ("" if z.is_Integer else f" ≈ {float(z):.6g}")), primary=True)
        phi = (1 + math.erf(float(z) / math.sqrt(2))) / 2
        res.add(T("Loi normale"), [item(latex=rf"P(Z \leq {tex(z)}) \approx {phi:.6f}", text=f"P(Z ≤ {z}) ≈ {phi:.6f}",
                                        caption=T("rang centile ≈ %(p)s %%", p=f"{100 * phi:.2f}")),
                                   item(latex=rf"P(Z > {tex(z)}) \approx {1 - phi:.6f}", text=f"P(Z > {z}) ≈ {1 - phi:.6f}")])
        return True
    # cards
    ranks = {"as": "A", "ace": "A", "aces": "A", "roi": "K", "king": "K", "kings": "K", "dame": "Q", "reine": "Q", "queen": "Q",
             "queens": "Q", "valet": "J", "jack": "J", "jacks": "J"}
    suits = {"coeur": "h", "cœur": "h", "heart": "h", "hearts": "h", "pique": "s", "spade": "s", "spades": "s",
             "carreau": "d", "diamond": "d", "diamonds": "d", "trefle": "c", "trèfle": "c", "club": "c", "clubs": "c"}
    m = re.search(r"(?:probabilit[eé]|probability|chances?)\s+(?:de\s+tirer|d'obtenir|de\s+piocher|of\s+(?:drawing|getting|picking)|"
                  r"to\s+draw)\s+(?:un|une|le|la|an?|the)\s+(as|aces?|roi|kings?|dame|reine|queens?|valet|jacks?|c(?:oe|œ|o)ur|hearts?|pique|"
                  r"spades?|carreau|diamonds?|tr[eè]fle|clubs?|figure|face\s+card|carte\s+rouge|red\s+card|carte\s+noire|black\s+card)"
                  r"(?:\s+(?:de|of)\s+(c(?:oe|œ|o)ur|hearts?|pique|spades?|carreau|diamonds?|tr[eè]fle|clubs?))?"
                  r"(?:.*?(52|32|54)\s+(?:cartes|cards))?", low)
    if m:
        deck = int(m.group(3) or 52)
        if deck == 54:
            deck = 52
        per_suit = 13 if deck == 52 else 8
        what, suit = m.group(1), m.group(2)
        if what in ranks:
            fav = 1 if suit else 4
        elif what in suits:
            fav = per_suit
        elif what in ("figure", "face card"):
            fav = 12
        else:
            fav = deck // 2
        P = sp.Rational(fav, deck)
        res.interpretation(T(r"\text{tirage d'une carte dans un jeu de %(n)s cartes}", n=deck),
                           T("tirage d'une carte dans un jeu de %(n)s cartes", n=deck))
        res.add(T("Probabilité"), item(latex=rf"P = \frac{{{fav}}}{{{deck}}} = {tex(P)} \approx {float(P):.6g}",
                                       text=f"P = {fav}/{deck} = {P} ≈ {float(P):.6g}"), primary=True)
        res.add(T("En pourcentage"), item(latex=rf"{float(P) * 100:.4g}\,\%", text=f"{float(P) * 100:.4g} %"))
        return True
    # dice: exactly / at least / at most k sixes in n rolls
    words = r"(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|one|two|three|four|five|six|seven|eight|nine|ten)"
    m = re.search(r"(exactement|au\s+moins|au\s+plus|plus\s+de|moins\s+de|exactly|at\s+least|at\s+most|more\s+than|fewer\s+than|less\s+than)\s+"
                  + words + r"\s+(?:fois\s+(?:le\s+)?)?(six|sixes|6|as|ones|1|cinq|fives|5|quatre|fours|4|trois|threes|3|deux|twos|2)\s+"
                  r"(?:en|sur|in|with|out\s+of)\s+" + words + r"\s+(?:lancers?|rolls?|jets?|throws?)", low)
    if m:
        k, n = _count(m.group(2)), _count(m.group(4))
        if k is None or n is None or n > 2000 or k > n:
            return False
        cond = m.group(1)
        kind = "ge" if cond in ("au moins", "at least") else "le" if cond in ("au plus", "at most") else \
            "gt" if cond in ("plus de", "more than") else "lt" if cond in ("moins de", "fewer than", "less than") else "eq"
        ks = {"eq": [k], "ge": range(k, n + 1), "le": range(0, k + 1), "gt": range(k + 1, n + 1), "lt": range(0, k)}[kind]
        p = sp.Rational(1, 6)
        P = sum(sp.binomial(n, j) * p ** j * (1 - p) ** (n - j) for j in ks)
        sym = {"eq": "=", "ge": r"\geq", "le": r"\leq", "gt": ">", "lt": "<"}[kind]
        sym_t = {"eq": "=", "ge": "≥", "le": "≤", "gt": ">", "lt": "<"}[kind]
        res.interpretation(rf"X \sim \mathcal{{B}}\left({n},\ \tfrac{{1}}{{6}}\right),\quad P(X {sym} {k})", f"X ~ B({n}, 1/6), P(X {sym_t} {k})")
        res.add(T("Probabilité"), item(latex=rf"P(X {sym} {k}) = {tex(P)} \approx {float(P):.6g}", text=f"P = {P} ≈ {float(P):.6g}"),
                primary=True)
        if kind == "ge" and k >= 1:
            res.add(T("Calcul"), item(latex=rf"1 - \sum_{{j=0}}^{{{k - 1}}} \binom{{{n}}}{{j}} \left(\tfrac{{1}}{{6}}\right)^j "
                                            rf"\left(\tfrac{{5}}{{6}}\right)^{{{n}-j}}", text=f"1 − Σ_(j<{k}) C({n}, j) (1/6)^j (5/6)^({n}−j)"))
        res.add(T("Modèle"), note(T("X compte les résultats voulus en %(n)s lancers indépendants d'un dé équilibré : loi binomiale "
                                    "de paramètres n = %(n)s et p = 1/6.", n=n)))
        if n <= 40:
            xs = list(range(n + 1))
            ys = [float(sp.binomial(n, j) * p ** j * (1 - p) ** (n - j)) for j in xs]
            res.add(T("Distribution"), {"plot": {"type": "points", "stems": True, "xlabel": "k", "aria": T("Distribution"),
                                                 "xrange": [-0.5, n + 0.5], "x": xs, "series": [{"label": "P(X = k)", "y": ys}],
                                                 "yrange": [0, max(ys) * 1.1]}})
        return True
    # lottery
    m = (re.search(r"(?:loto|lotto|lottery|loterie)\b.*?(\d+)\s*(?:num[eé]ros\s+)?(?:parmi|of|out\s+of|sur|/|among|from)\s*(\d+)", low)
         or re.search(r"(\d+)\s*(?:num[eé]ros\s+)?(?:parmi|of|out\s+of|sur|/|among|from)\s*(\d+)\b.*?(?:loto|lotto|lottery|loterie)", low))
    if m:
        k, n = int(m.group(1)), int(m.group(2))
        if not (0 < k <= n <= 10**4):
            raise ParseError(T("Valeurs incohérentes."))
        N = sp.binomial(n, k)
        res.interpretation(rf"\binom{{{n}}}{{{k}}}", f"C({n}, {k})")
        res.add(T("Nombre de combinaisons"), item(latex=rf"\binom{{{n}}}{{{k}}} = {N}", text=f"C({n}, {k}) = {N}"), primary=True)
        res.add(T("Probabilité de gagner (une grille)"), item(latex=rf"\frac{{1}}{{{N}}} \approx {float(1 / N):.4g}",
                                                             text=f"1/{N} ≈ {float(1 / N):.4g}"))
        if n <= 200:
            rows = []
            for j in range(k, max(-1, k - 4), -1):
                Pj = sp.binomial(k, j) * sp.binomial(n - k, k - j) / N
                rows.append(item(latex=rf"P(\text{{{j} {T('bons numéros')}}}) \approx {float(Pj):.4g}",
                                 text=f"P({j}) ≈ {float(Pj):.4g}", caption=f"1 / {float(1 / Pj):.4g}" if Pj else None))
            res.add(T("Bons numéros (loi hypergéométrique)"), rows)
        return True
    # frequency table
    m = re.match(r"^(?:le\s+|la\s+|les\s+|the\s+)?(?:tableau\s+(?:des\s+)?(?:effectifs|fr[eé]quences)|fr[eé]quences?|effectifs?|"
                 r"frequency\s+(?:table|distribution)|frequencies|frequency|counts)\s+(?:de\s+|des\s+|of\s+|for\s+|du\s+)?(.+)$", q, re.I)
    if m:
        nums = _number_list(m.group(1))
        if nums is None:
            return False
        counts = {}
        for v in nums:
            counts[v] = counts.get(v, 0) + 1
        n = len(nums)
        keys = sorted(counts, key=lambda v: float(v))
        body = r" \\ ".join(rf"{tex(v)} & {counts[v]} & {tex(sp.Rational(counts[v], n))} & {100 * counts[v] / n:.4g}\,\%" for v in keys)
        head = T(r"\text{valeur} & \text{effectif} & \text{fréquence} & \%")
        res.interpretation(r",\; ".join(tex(v) for v in nums), m.group(1))
        res.add(T("Tableau des fréquences"), item(latex=r"\def\arraystretch{1.5}\begin{array}{c|c|c|c}" + head + r" \\ \hline " + body
                                                        + r"\end{array}",
                                                  text=pick(" ; ", "; ").join(f"{v}{colon()}{counts[v]} ({100 * counts[v] / n:.4g} %)" for v in keys)),
                primary=True)
        res.add(T("Effectif total"), item(latex=str(n), text=str(n)))
        return True
    return False


# ================================================================== p5: matrices extras

_MAT = r"(\[\s*\[.+\]\s*\]|\{\s*\{.+\}\s*\})"


def handle_matrix_extras(q, res):
    low = q.lower().replace("’", "'")
    m = re.match(r"^(?:l'\s*|the\s+)?(?:exponentielle|exponential|matrix\s+exponential)\s+(?:de\s+(?:la\s+matrice\s+)?|of\s+(?:the\s+matrix\s+)?|"
                 r"matricielle\s+de\s+)?" + _MAT + "$", q, re.I)
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        E = M.exp().applyfunc(lambda e: sp.simplify(sp.expand_complex(e)) if e.has(sp.I) else sp.simplify(e))
        res.interpretation(rf"\exp\left({tex(M)}\right)", f"exp({m.group(1)})")
        res.add(T("Exponentielle de la matrice"), item(E), primary=True)
        if not E.free_symbols:
            res.add(T("Approximation décimale"), item(E.evalf(8)))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:puissance\s+n(?:-?i[eè]me)?|n-?th\s+power|power\s+n)\s+(?:de\s+|of\s+)" + _MAT + "$", q, re.I)
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        n = Symbol("n", integer=True, nonnegative=True)
        P = (M ** n).applyfunc(sp.simplify)
        res.interpretation(rf"{tex(M)}^{{n}}", f"{m.group(1)}^n")
        res.add(T("Résultat"), item(latex=rf"{tex(M)}^{{n}} = {tex(P)}", text=f"M^n = {P.tolist()}"), primary=True)
        return True
    m = re.match(r"^" + _MAT + r"\s*(?:\*|·|×|x)?\s*\(([^()\[\]]+)\)$", q)
    if m:
        M = parse_math(m.group(1))
        v = [parse_math(p) for p in split_top(m.group(2), (",", ";"))]
        if not isinstance(M, sp.MatrixBase) or M.cols != len(v):
            raise ParseError(T("Dimensions incompatibles pour le produit matrice-vecteur."))
        V = Matrix(v)
        R = M * V
        res.interpretation(rf"{tex(M)} {tex(V)}", q)
        res.add(T("Résultat"), item(latex=rf"{tex(M)} {tex(V)} = {tex(R)}", text=str(list(R))), primary=True)
        return True
    m = (re.match(r"^" + _MAT + r"\s+est[- ]elle\s+(?:une\s+matrice\s+)?(sym[eé]trique|antisym[eé]trique|orthogonale|inversible|"
                  r"diagonalisable|nilpotente|idempotente|triangulaire)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+matrice\s+)?" + _MAT + r"\s+est[- ]elle\s+(sym[eé]trique|antisym[eé]trique|orthogonale|inversible|"
                     r"diagonalisable|nilpotente|idempotente|triangulaire)\s*\??$", q, re.I)
         or re.match(r"^is\s+(?:the\s+matrix\s+)?" + _MAT + r"\s+(?:a\s+)?(symmetric|skew[- ]symmetric|antisymmetric|orthogonal|invertible|"
                     r"diagonali[sz]able|nilpotent|idempotent|triangular)(?:\s+matrix)?\s*\??$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        prop = strip_accents(m.group(2).lower())
        Mt = M.T
        if prop in ("symetrique", "symmetric"):
            ok, why = M == Mt, T("ᵗM = M") if M == Mt else T("ᵗM ≠ M")
        elif prop in ("antisymetrique", "skew-symmetric", "skew symmetric", "antisymmetric"):
            ok, why = M == -Mt, T("ᵗM = −M") if M == -Mt else T("ᵗM ≠ −M")
        elif prop in ("orthogonale", "orthogonal"):
            ok = (Mt * M).applyfunc(sp.simplify) == sp.eye(M.rows)
            why = T("ᵗM M = I") if ok else T("ᵗM M ≠ I")
        elif prop in ("inversible", "invertible"):
            d = sp.simplify(M.det())
            ok, why = d != 0, T("det M = %(d)s", d=d)
        elif prop.startswith("diagonali"):
            ok = M.is_diagonalizable()
            why = T("une base de vecteurs propres existe") if ok else T("pas assez de vecteurs propres indépendants")
        elif prop.startswith("nilpot"):
            ok = (M ** M.rows).is_zero_matrix
            why = T("M^%(n)s = 0", n=M.rows) if ok else T("M^%(n)s ≠ 0", n=M.rows)
        elif prop.startswith("idempot"):
            ok = (M * M).applyfunc(sp.simplify) == M
            why = T("M² = M") if ok else T("M² ≠ M")
        else:
            ok = M.is_upper or M.is_lower
            why = T("triangulaire supérieure") if M.is_upper else T("triangulaire inférieure") if M.is_lower else T("ni supérieure ni inférieure")
        res.interpretation(tex(M), m.group(1))
        res.add(T("Résultat"), note((T("Oui") if ok else T("Non")) + f" ({why})"), primary=True)
        matrix_pods(M, m.group(1), res)
        res.pods[:] = [p for i, p in enumerate(res.pods) if not (p["title"] == T("Interprétation") and i > 0)]
        return True
    m = re.match(r"^(?:orthonormali[sz](?:er|e|ez)|orthonormalisation\s+(?:de\s+)?|gram[- ]schmidt(?:\s+(?:de|of|on))?|"
                 r"proc[eé]d[eé]\s+de\s+gram[- ]schmidt\s+(?:sur|de)?|orthonormal(?:ize|ise))\s+(?:de\s+|of\s+|la\s+famille\s+|the\s+vectors\s+)?(.+)$",
                 q, re.I)
    if m:
        pts = re.findall(r"[(\[][^()\[\]]+[)\]]", m.group(1))
        vecs = [Matrix([parse_math(c) for c in split_top(p[1:-1], (",", ";"))]) for p in pts]
        if len(vecs) < 2 or len({v.rows for v in vecs}) != 1:
            raise ParseError(T("Au moins deux vecteurs de même dimension sont attendus."))
        if Matrix.hstack(*vecs).rank() < len(vecs):
            raise ParseError(T("Les vecteurs sont liés : la famille n'est pas libre."))
        ortho = sp.GramSchmidt(vecs, True)
        res.interpretation(r",\ ".join(r"\left(" + ", ".join(tex(c) for c in v) + r"\right)" for v in vecs), m.group(1))
        res.add(T("Base orthonormée"), [item(latex=rf"e_{{{k + 1}}} = " + tex(v.T.applyfunc(sp.radsimp)).replace(r"\left[\begin{matrix}", r"\left(\begin{matrix}")
                                             .replace(r"\end{matrix}\right]", r"\end{matrix}\right)"),
                                             text=f"e{k + 1} = (" + ", ".join(txt(sp.radsimp(c)) for c in v) + ")")
                                        for k, v in enumerate(ortho)], primary=True)
        orth = sp.GramSchmidt(vecs, False)
        res.add(T("Base orthogonale (avant normalisation)"), [item(latex=rf"u_{{{k + 1}}} = \left(" + ", ".join(tex(c) for c in v) + r"\right)",
                                                                   text=f"u{k + 1} = (" + ", ".join(txt(c) for c in v) + ")")
                                                              for k, v in enumerate(orth)])
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:matrice\s+de\s+(?:la\s+)?rotation|rotation\s+matrix)\s+(?:d['’]\s*angle|de\s+(?:l'\s*)?angle|"
                 r"(?:de|of|for|by|with|through)(?:\s+(?:an\s+|the\s+)?angle)?)?\s*(?:θ\s*=\s*)?(.+?)$", q, re.I)
    if m:
        th = parse_math(re.sub(r"\s*(?:radians?|rad)$", "", m.group(1).strip()))
        if not isinstance(th, sp.Expr) or isinstance(th, sp.MatrixBase):
            return False
        R = Matrix([[sp.cos(th), -sp.sin(th)], [sp.sin(th), sp.cos(th)]])
        res.interpretation(T(r"\text{rotation d'angle } %(t)s", t=tex(th)), T("rotation d'angle %(t)s", t=m.group(1)))
        res.add(T("Matrice de rotation"), item(R), primary=True)
        res.add(T("Forme générale"), item(latex=r"R(\theta) = \begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}",
                                          text="R(θ) = [[cos θ, −sin θ], [sin θ, cos θ]]"))
        if th.is_number and not all(e.is_Rational for e in R):
            res.add(T("Approximation décimale"), item(R.evalf(8)))
        return True
    return False


# ================================================================== p5: dates extras

def _easter(y):
    """Gregorian Easter Sunday (anonymous algorithm)."""
    import datetime as dt
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def handle_date_extras(q, res):
    import calendar
    import datetime as dt
    low = strip_accents(q.lower().strip().replace("’", "'")).rstrip("?").strip()
    m = (re.fullmatch(r"(?:(?:quelle\s+est\s+la\s+)?date\s+de\s+|quand\s+(?:tombe|est|sera)\s+|jour\s+de\s+)?paques\s+(?:en\s+)?(\d{4})", low)
         or re.fullmatch(r"(?:(?:the\s+)?date\s+of\s+|when\s+is\s+|what\s+(?:day|date)\s+is\s+)?easter(?:\s+sunday)?\s+(?:in\s+)?(\d{4})", low))
    if m:
        y = int(m.group(1))
        if not 1583 <= y <= 9999:
            raise ParseError(T("Année hors du calendrier grégorien (1583 à 9999)."))
        d = _easter(y)
        res.interpretation(T(r"\text{Pâques %(y)s}", y=y), T("Pâques %(y)s", y=y))
        res.add(T("Date"), note(_date_long(d)), primary=True)
        res.add(T("Fêtes liées"), [note(f"{T('Lundi de Pâques')}{colon()}{_date_long(d + dt.timedelta(days=1))}"),
                                    note(f"{T('Ascension')}{colon()}{_date_long(d + dt.timedelta(days=39))}"),
                                    note(f"{T('Pentecôte')}{colon()}{_date_long(d + dt.timedelta(days=49))}")])
        return True
    m = (re.fullmatch(r"(?:l'annee\s+)?(\d{1,4})\s+(?:est[- ](?:elle|il)|est)\s+(?:une\s+annee\s+)?bissextile", low)
         or re.fullmatch(r"(?:est[- ]ce\s+que\s+)?(\d{1,4})\s+est\s+(?:une\s+annee\s+)?bissextile", low)
         or re.fullmatch(r"(?:annee\s+)?bissextile\s+(\d{1,4})", low)
         or re.fullmatch(r"is\s+(?:the\s+year\s+)?(\d{1,4})\s+a\s+leap\s+year", low)
         or re.fullmatch(r"(\d{1,4})\s+leap\s+year", low))
    if m:
        y = int(m.group(1))
        leap = calendar.isleap(y)
        res.interpretation(T(r"\text{année %(y)s}", y=y), T("année %(y)s", y=y))
        res.add(T("Résultat"), note(T("Oui, %(y)s est une année bissextile (366 jours).", y=y) if leap else
                                    T("Non, %(y)s n'est pas une année bissextile (365 jours).", y=y)), primary=True)
        why = (T("divisible par 400") if y % 400 == 0 else T("divisible par 100 mais pas par 400") if y % 100 == 0
               else T("divisible par 4 et pas par 100") if y % 4 == 0 else T("non divisible par 4"))
        res.add(T("Règle"), note(T("Une année est bissextile si elle est divisible par 4, sauf les années séculaires non divisibles "
                                   "par 400. %(y)s : %(w)s.", y=y, w=why)))
        nxt = next(k for k in range(y + 1, y + 9) if calendar.isleap(k))
        res.add(T("Prochaine année bissextile"), note(str(nxt)))
        return True
    m = (re.fullmatch(r"(?:quel\s+est\s+l')?age\s+(?:d'une\s+personne\s+|de\s+quelqu'un\s+)?ne(?:e)?\s+(?:le\s+|en\s+)?(.+)", low)
         or re.fullmatch(r"(?:how\s+old\s+is\s+|age\s+of\s+)(?:someone|somebody|a\s+person|a\s+child)\s+born\s+(?:on\s+|in\s+)?(.+)", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        res.volatile = True
        today = _today()
        if d > today:
            raise ParseError(T("Cette date est dans le futur."))
        years = today.year - d.year - ((today.month, today.day) < (d.month, d.day))
        last = _shift(d, years, "years")
        months = (today.year - last.year) * 12 + today.month - last.month - (today.day < last.day)
        mid = _shift(last, months, "months")
        days = (today - mid).days
        res.interpretation(T(r"\text{âge, né le %(d)s}", d=_date_long(d)), T("âge, né le %(d)s", d=_date_long(d)))
        res.add(T("Âge"), note(T("%(y)s ans, %(m)s mois et %(d)s jours", y=years, m=months, d=days)), primary=True)
        res.add(T("En jours"), note(T("%(n)s jours", n=(today - d).days)))
        nb = _shift(d, years + 1, "years")
        res.add(T("Prochain anniversaire"), note(T("%(d)s (dans %(n)s jours)", d=_date_long(nb), n=(nb - today).days)))
        return True
    m = (re.fullmatch(r"(?:combien\s+(?:de\s+jours\s+)?(?:y\s+a[- ]t[- ]il\s+)?(?:de\s+jours\s+)?(?:en|dans)|nombre\s+de\s+jours\s+(?:en|dans|du\s+mois\s+de))\s+"
                      rf"(?:le\s+mois\s+de\s+)?({_MONTH_RE})(?:\s+(\d{{1,4}}))?", low)
         or re.fullmatch(rf"(?:how\s+many\s+days\s+(?:are\s+there\s+)?in|number\s+of\s+days\s+in)\s+({_MONTH_RE})(?:\s+(\d{{1,4}}))?", low))
    if m:
        mo = _month_index(m.group(1))
        if not mo:
            return False
        y = int(m.group(2)) if m.group(2) else None
        if y is None:
            res.volatile = True
            y = _today().year
        n = calendar.monthrange(y, mo)[1]
        name = pick(_MONTHS_FR[mo - 1], _MONTHS_EN[mo - 1].capitalize())
        res.interpretation(rf"\text{{{name} {y}}}", f"{name} {y}")
        res.add(T("Nombre de jours"), note(str(n)), primary=True)
        if mo == 2:
            res.add(T("Remarque"), note(T("%(y)s est bissextile.", y=y) if calendar.isleap(y) else T("%(y)s n'est pas bissextile.", y=y)))
        return True
    m = (re.fullmatch(r"(?:(?:le\s+)?numero\s+de\s+(?:la\s+)?semaine|semaine\s+iso|(?:quelle\s+)?semaine)\s+(?:du|de|pour\s+le|le)\s+(.+)", low)
         or re.fullmatch(r"(?:(?:the\s+)?(?:iso\s+)?week\s+number|which\s+week\s+is)\s+(?:of|for|on)?\s*(.+)", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        iso = d.isocalendar()
        res.interpretation(rf"\text{{{_date_long(d)}}}", _date_long(d))
        res.add(T("Semaine ISO"), note(T("semaine %(w)s de %(y)s", w=iso[1], y=iso[0])), primary=True)
        res.add(T("Jour de l'année"), note(str(d.timetuple().tm_yday)))
        return True
    m = re.fullmatch(r"(?:(?:la\s+)?duree|(?:le\s+)?temps|combien\s+de\s+temps|time|duration|how\s+long|(?:the\s+)?time\s+elapsed)\s+"
                     r"(?:ecoule\s+)?(?:entre|between|de|from)\s+(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(?:min)?\s+(?:et|and|a|to|jusqu'a)\s+"
                     r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(?:min)?", low)
    if m:
        h1, m1, h2, m2 = int(m.group(1)), int(m.group(2) or 0), int(m.group(3)), int(m.group(4) or 0)
        if h1 > 24 or h2 > 24 or m1 > 59 or m2 > 59:
            raise ParseError(T("Heure invalide."))
        mins = (h2 * 60 + m2) - (h1 * 60 + m1)
        next_day = mins < 0
        mins %= 24 * 60
        res.interpretation(rf"{h1}\text{{h}}{m1:02d} \to {h2}\text{{h}}{m2:02d}", f"{h1}h{m1:02d} → {h2}h{m2:02d}")
        res.add(T("Durée"), note(T("%(h)s h %(m)s min", h=mins // 60, m=f"{mins % 60:02d}")), primary=True)
        res.add(T("Autres unités"), [note(T("%(n)s minutes", n=mins)), note(T("%(n)s heures", n=num_str(sp.Rational(mins, 60), 6)[0]))])
        if next_day:
            res.add(T("Remarque"), note(T("La seconde heure est comprise comme celle du lendemain.")))
        return True
    return False



# ================================================================== sixth round: sequences, polynomials, linear algebra

_NUMTOK = r"(-?\s*\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?)"


def _num_tok(s):
    return sp.nsimplify(parse_math(s.replace(",", ".").replace(" ", "")), rational=True)


def _dots(xs, ys, label, aria, stems=False, xlabel="n"):
    """A « points » plot (terms of a sequence, probability mass function) with its ranges."""
    ys = [float(v) for v in ys]
    lo, hi = min(0.0, min(ys)), max(0.0, max(ys))
    pad = (hi - lo) * 0.08 or 1.0
    return {"type": "points", "stems": stems, "xlabel": xlabel, "aria": aria, "x": list(xs),
            "xrange": [xs[0] - 0.5, xs[-1] + 0.5], "yrange": [lo - (pad if lo < 0 else 0), hi + pad],
            "series": [{"label": label, "y": ys}]}


def handle_sequences(q, res):
    low = q.lower().replace("’", "'")
    # arithmetic / geometric sequence given by its first term and its common difference / ratio
    m = (re.match(r"^(?:la\s+|une\s+)?(?:somme\s+(?:des\s+termes\s+)?(?:d'une|de\s+la)\s+)?suite\s+(arithm[eé]tique|g[eé]om[eé]trique)\b(.*)$", low)
         or re.match(r"^(?:the\s+|an?\s+)?(?:sum\s+of\s+(?:the\s+terms\s+of\s+)?(?:an?|the)\s+)?(arithmetic|geometric)\s+(?:sequence|progression|series)\b(.*)$",
                     low))
    if m:
        geo = m.group(1).startswith(("g", "G"))
        rest = m.group(2)
        mf = re.search(r"(?:premier\s+terme|first\s+term|terme\s+initial|initial\s+term|\b([ua])_?\{?([01])\}?)\s*(?:=|est|is|de|of|:)?\s*"
                       + _NUMTOK, rest)
        mr = re.search((r"(?:raison|common\s+ratio|ratio|\bq\b)" if geo else
                        r"(?:raison|common\s+difference|difference|\br\b|\bd\b)") + r"\s*(?:=|est|is|de|of|:)?\s*" + _NUMTOK, rest)
        given = None
        _ORD = r"(?:e|ème|eme|th|st|nd|rd)\s+(?:term|terme)"
        if not (mf and mr):
            ml = re.search(r"(-?\d+(?:\.\d+)?(?:/\d+)?(?:\s*[,;]\s*-?\d+(?:\.\d+)?(?:/\d+)?(?!\d|\s*" + _ORD + r")){2,})(?:\s*,?\s*(?:\.\.\.|…))?", rest)
            given = _r10_number_list(ml.group(1)) if ml else None
            if given is None:
                raise ParseError(T("Précisez le premier terme et la raison, par ex. « suite arithmétique de premier terme 2 et de raison 3 »."))
            g = _guess_sequence(given)
            if not g or g["kind"] != ("geo" if geo else "arith"):
                raise ParseError(T("Les termes %(t)s ne forment pas une suite géométrique.", t=", ".join(txt(v) for v in given)) if geo else
                                 T("Les termes %(t)s ne forment pas une suite arithmétique.", t=", ".join(txt(v) for v in given)))
            u0, r = given[0], (given[1] / given[0] if geo else given[1] - given[0])
            start, letter = pick(0, 1), pick("u", "a")
            rest = rest[:ml.start()] + rest[ml.end():]
        else:
            u0, r = _num_tok(mf.group(3)), _num_tok(mr.group(1))
            start = int(mf.group(2)) if mf.group(2) else pick(0, 1)
            letter = mf.group(1) or pick("u", "a")
            rest = rest[:min(mf.start(), mr.start())] + " " + rest[max(mf.end(), mr.end()):] if mf.end() <= mr.start() or mr.end() <= mf.start() else rest
        n = Symbol("n", integer=True)
        un = u0 * r ** (n - start) if geo else u0 + (n - start) * r
        un = sp.simplify(un) if not geo else un
        name = T("géométrique") if geo else T("arithmétique")
        res.interpretation(T(r"\text{suite %(k)s : } %(u)s_{%(s)s} = %(a)s,\ %(q)s = %(r)s", k=name, u=letter, s=start, a=tex(u0),
                             q="q" if geo else "r", r=tex(r)),
                           (T("suite géométrique, %(u)s%(s)s = %(a)s, raison %(r)s", u=letter, s=start, a=u0, r=r) if geo else
                            T("suite arithmétique, %(u)s%(s)s = %(a)s, raison %(r)s", u=letter, s=start, a=u0, r=r)))
        if geo:
            formula = rf"{letter}_n = {letter}_{{{start}}} \times q^{{{tex(n - start)}}}"
            ftext = f"{letter}_n = {letter}_{start} × q^" + ("n" if start == 0 else f"(n − {start})")
        else:
            formula = rf"{letter}_n = {letter}_{{{start}}} + {paren_tex(n - start)}\,r"
            ftext = f"{letter}_n = {letter}_{start} + " + ("n r" if start == 0 else f"(n − {start}) r")
        res.add(T("Terme général"), [item(latex=rf"{letter}_n = {tex(un)}", text=f"{letter}_n = {txt(un)}"),
                                     item(latex=formula, text=ftext, caption=T("Formule"))], primary=True)
        mk = (re.search(r"\bterme\s+(?:n°\s*|num[eé]ro\s+|d'indice\s+|de\s+rang\s+)?(\d+)|(\d+)\s*(?:e|ème|eme|th|st|nd|rd)\s+(?:term|terme)|"
                        r"\bterm\s+(?:number\s+)?(\d+)|\b" + letter + r"_?\{?(\d+)\}?(?!\s*=)", rest))
        if mk:
            kq = int(next(g_ for g_ in mk.groups() if g_))
            # « 10e terme » / « 10th term » counts from the first term; « terme 10 » and « u10 » are indices
            caption = None
            if mk.group(2) and start != 1:
                caption = T("%(k)se terme en comptant %(u)s comme le premier", k=kq, u=f"{letter}_{start}")
                kq = start + kq - 1
            if kq < start or kq > 10 ** 6:
                raise ParseError(T("Indice hors limites."))
            vq = sp.simplify(un.subs(n, kq))
            approx_ = "" if vq.is_Integer or not vq.is_number or (vq.is_Rational and vq.q < 1000) else f"{float(vq):.10g}"
            res.add(T("Terme demandé"), item(latex=rf"{letter}_{{{kq}}} = {tex(vq)}" + (rf" \approx {approx_}" if approx_ else ""),
                                             text=f"{letter}_{kq} = {txt(vq)}" + (f" ≈ {approx_}" if approx_ else ""),
                                             caption=caption), primary=True)
        terms = [un.subs(n, k) for k in range(start, start + 10)]
        res.add(T("Premiers termes"), item(latex=", ".join(tex(t) for t in terms) + r",\ \ldots",
                                           text=", ".join(txt(t) for t in terms) + ", …"))
        N = Symbol("N", integer=True, positive=True)
        if geo:
            SN = u0 * N if r == 1 else u0 * (1 - r ** N) / (1 - r)
            sform = rf"S_N = {letter}_{{{start}}}\,\frac{{1 - q^N}}{{1 - q}}"
        else:
            SN = sp.expand(N * (2 * u0 + (N - 1) * r) / 2)
            sform = rf"S_N = N\,\frac{{{letter}_{{{start}}} + {letter}_{{{start}+N-1}}}}{{2}}"
        sums = [item(latex=rf"{sform} = {tex(sp.simplify(SN))}", text=f"S_N = {txt(sp.simplify(SN))}",
                     caption=T("Somme des N premiers termes"))]
        mcount = re.search(r"(\d+)\s+premiers\s+termes|first\s+(\d+)\s+terms", rest)
        Nv = int(mcount.group(1) or mcount.group(2)) if mcount else 10
        sums.append(item(latex=rf"S_{{{Nv}}} = {tex(sp.simplify(SN.subs(N, Nv)))}", text=f"S_{Nv} = {txt(sp.simplify(SN.subs(N, Nv)))}"))
        if geo and abs(r) < 1:
            sums.append(item(latex=rf"\sum_{{n \geq {start}}} {letter}_n = \frac{{{letter}_{{{start}}}}}{{1 - q}} = {tex(u0 / (1 - r))}",
                             text=f"Σ {letter}_n = {txt(u0 / (1 - r))}", caption=T("Somme de tous les termes (|q| < 1)")))
        res.add(T("Sommes"), sums)
        if geo:
            beh = (T("La suite est constante.") if r == 1 else T("La suite tend vers 0.") if abs(r) < 1 else
                   T("La suite alterne et diverge.") if r <= -1 else
                   (T("La suite tend vers +∞.") if u0 > 0 else T("La suite tend vers −∞.") if u0 < 0 else T("La suite est nulle.")))
        else:
            beh = (T("La suite est croissante et tend vers +∞.") if r > 0 else T("La suite est décroissante et tend vers −∞.") if r < 0
                   else T("La suite est constante."))
        res.add(T("Comportement"), note(beh))
        res.add(T("Tracé"), {"plot": _dots(list(range(start, start + 10)), terms, letter + "_n", T("Premiers termes"))})
        return True
    # Syracuse / Collatz
    m = re.match(r"^(?:la\s+|the\s+)?(?:suite\s+de\s+syracuse|syracuse|collatz(?:\s+sequence)?|suite\s+de\s+collatz)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(\d+)$", low)
    if m:
        v = int(m.group(1))
        if v < 1 or v > 10**12:
            raise ParseError(T("Un entier positif est attendu."))
        seq = [v]
        while seq[-1] != 1 and len(seq) < 5000:
            seq.append(seq[-1] // 2 if seq[-1] % 2 == 0 else 3 * seq[-1] + 1)
        res.interpretation(T(r"\text{suite de Syracuse de } %(n)s", n=v), T("suite de Syracuse de %(n)s", n=v))
        shown = seq if len(seq) <= 150 else seq[:150]
        res.add(T("Suite"), item(latex=", ".join(map(str, shown)) + (r", \ldots" if len(seq) > 150 else ""),
                                 text=", ".join(map(str, shown)) + (", …" if len(seq) > 150 else "")), primary=True)
        res.add(T("Propriétés"), [item(latex=str(len(seq) - 1), text=str(len(seq) - 1), caption=T("temps de vol (étapes jusqu'à 1)")),
                                  item(latex=str(max(seq)), text=str(max(seq)), caption=T("altitude maximale"))])
        res.add(T("Règle"), item(latex=pick(r"u_{n+1} = \begin{cases} u_n / 2 & \text{si } u_n \text{ pair} \\ 3u_n + 1 & \text{sinon}\end{cases}",
                                            r"u_{n+1} = \begin{cases} u_n / 2 & \text{if } u_n \text{ is even} \\ 3u_n + 1 & \text{otherwise}\end{cases}"),
                                  text=T("pair : n/2 ; impair : 3n + 1")))
        res.add(T("Tracé"), {"plot": _dots(list(range(len(seq))), seq, "u_n", T("Suite"))})
        return True
    # monotonicity of a sequence
    m = (re.match(r"^(?:la\s+)?suite\s+(?:u_?n\s*=\s*|de\s+terme\s+g[eé]n[eé]ral\s+)?(.+?)\s+est[- ]elle\s+(croissante|d[eé]croissante|monotone)$", low)
         or re.match(r"^(?:sens\s+de\s+variation|monotonie)\s+de\s+la\s+suite\s+(?:u_?n\s*=\s*)?(.+?)()$", low)
         or re.match(r"^is\s+the\s+sequence\s+(?:a_?n\s*=\s*)?(.+?)\s+(increasing|decreasing|monotonic|monotone)$", low))
    if m:
        n = Symbol("n", integer=True, nonnegative=True)
        u = parse_math(m.group(1), local={"n": n})
        if u.free_symbols - {n}:
            u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if not u.has(n):
            raise ParseError(T("Le terme général doit dépendre de n."))
        d = sp.simplify(sp.factor(sp.together(u.subs(n, n + 1) - u)))
        res.interpretation(rf"u_n = {tex(u)}", f"u_n = {txt(u)}")
        start = 1 if sp.simplify(u.subs(n, 0)).has(sp.zoo, sp.nan) else 0
        vals = [sp.N(d.subs(n, k)) for k in range(start, start + 200)]
        if all(v > 0 for v in vals) and (d.is_positive or d.is_positive is None):
            verdict = T("La suite est strictement croissante (u(n+1) − u(n) > 0).")
        elif all(v < 0 for v in vals):
            verdict = T("La suite est strictement décroissante (u(n+1) − u(n) < 0).")
        elif all(v >= 0 for v in vals):
            verdict = T("La suite est croissante.")
        elif all(v <= 0 for v in vals):
            verdict = T("La suite est décroissante.")
        else:
            verdict = T("La suite n'est pas monotone.")
            last = max(k for k, v in enumerate(vals) if v != 0 and (v < 0) != (vals[-1] < 0)) + start + 1
            if last < start + 150:
                verdict = [note(verdict),
                           note(T("Elle est strictement croissante à partir du rang %(k)s.", k=last) if vals[-1] > 0 else
                                T("Elle est strictement décroissante à partir du rang %(k)s.", k=last))]
        res.add(T("Sens de variation"), verdict if isinstance(verdict, list) else note(verdict), primary=True)
        res.add(T("Différence de deux termes consécutifs"), item(latex=rf"u_{{n+1}} - u_n = {tex(d)}", text=f"u(n+1) - u(n) = {txt(d)}"))
        lim = sp.limit(u, n, oo)
        res.add(T("Limite"), item(latex=rf"\lim_{{n\to\infty}} u_n = {tex(lim)}", text=f"lim u_n = {txt(lim)}"))
        res.add(T("Premiers termes"), item(latex=", ".join(tex(u.subs(n, k)) for k in range(start, start + 8)) + r",\ \ldots",
                                           text=", ".join(txt(u.subs(n, k)) for k in range(start, start + 8)) + ", …"))
        return True
    # first terms of u_n = …
    m = (re.match(r"^(?:les\s+)?(?:(\d+)\s+)?premiers\s+termes\s+(?:de\s+(?:la\s+suite\s+)?)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?first\s+(?:(\d+)\s+)?terms\s+of\s+(?:the\s+sequence\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$", low))
    if m:
        n = Symbol("n", integer=True)
        u = parse_math(m.group(3))
        u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if not u.has(n) or u.free_symbols != {n}:
            return False
        count = min(int(m.group(1) or 10), 60)
        letter = m.group(2) or pick("u", "a")
        start = 0 if letter == "u" else 1
        if sp.simplify(u.subs(n, start)).has(sp.zoo, sp.nan):
            start += 1
        terms = [sp.simplify(u.subs(n, k)) for k in range(start, start + count)]
        res.interpretation(rf"{letter}_n = {tex(u)}", f"{letter}_n = {txt(u)}")
        res.add(T("Premiers termes"), [item(latex=rf"{letter}_{{{start + i}}} = {tex(t)}", text=f"{letter}_{start + i} = {txt(t)}")
                                       for i, t in enumerate(terms[:12])] +
                ([item(latex=", ".join(tex(t) for t in terms), text=", ".join(txt(t) for t in terms), caption=T("Liste"))]
                 if count > 12 else []), primary=True)
        if all(t.is_real for t in terms):
            res.add(T("Tracé"), {"plot": _dots(list(range(start, start + count)), terms, letter + "_n", T("Premiers termes"))})
        return True
    # sum of the first N terms of u_n = …
    m = (re.match(r"^(?:([ua])_?\{?n\}?\s*=\s*)?(.+?)\s*[,;]?\s+(?:la\s+)?somme\s+des\s+(\d+)\s+premiers\s+termes$", low)
         or re.match(r"^(?:la\s+)?somme\s+des\s+(\d+)\s+premiers\s+termes\s+de\s+(?:la\s+suite\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$()", low)
         or re.match(r"^(?:the\s+)?sum\s+of\s+the\s+first\s+(\d+)\s+terms\s+of\s+(?:the\s+sequence\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$()", low))
    if m:
        if m.lastindex == 3:
            letter, body, cnt = m.group(1), m.group(2), int(m.group(3))
        else:
            cnt, letter, body = int(m.group(1)), m.group(2), m.group(3)
        n = Symbol("n", integer=True)
        body = re.sub(r"^(?:arithm[eé]tique|g[eé]om[eé]trique|arithmetic|geometric)\s+", "", body.strip())
        listed = _r10_number_list(body)
        if listed is not None:                  # « somme des 10 premiers termes de 2, 6, 18 »: the rule behind the terms
            g = _guess_sequence(listed)
            if g is None or g.get("u") is None:
                raise ParseError(T("Je ne reconnais pas de règle simple pour la suite %(s)s.", s=", ".join(txt(v) for v in listed)))
            nn = Symbol("n", integer=True, nonnegative=True)
            start0 = 0 if (letter or pick("u", "a")) == "u" else 1
            u = sp.simplify(g["u"].subs(nn, n - start0))
        else:
            u = parse_math(body)
        u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if u.free_symbols - {n}:
            return False
        letter = letter or pick("u", "a")
        start = 0 if letter == "u" else 1
        total = sp.simplify(sp.Sum(u, (n, start, start + cnt - 1)).doit())
        res.interpretation(rf"\sum_{{n={start}}}^{{{start + cnt - 1}}} {tex(u)}", f"Σ(n={start}..{start + cnt - 1}) " + (f"({txt(u)})" if u.is_Add else txt(u)))
        pod = res.add(T("Résultat"), item(latex=rf"\sum_{{n={start}}}^{{{start + cnt - 1}}} {tex(u)} = {tex(total)}",
                                          text=f"{total}"), primary=True)
        res.attach_steps(pod, lambda: st.sum_steps(u, n, start, start + cnt - 1))
        if sp.Poly(u, n).degree() == 1 if u.is_polynomial(n) else False:
            first, last = u.subs(n, start), u.subs(n, start + cnt - 1)
            res.add(T("Méthode"), item(latex=rf"S = \frac{{N\,({letter}_{{{start}}} + {letter}_{{{start + cnt - 1}}})}}{{2}} = "
                                             rf"\frac{{{cnt}\,({tex(first)} + {tex(last)})}}{{2}} = {tex(total)}",
                                       text=f"S = {cnt}·({first} + {last})/2 = {total}", caption=T("suite arithmétique")))
        return True
    return False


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
         or re.match(r"^(?:the\s+)?(?:(?:interpolating\s+|lagrange\s+)?polynomial\s+(?:of\s+degree\s+\d+\s+)?(?:through|passing\s+through)|"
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
    m = (re.match(r"^(?:le\s+)?coefficient\s+(?:de|du\s+terme\s+en|en)\s+(.+?)\s+(?:dans|de)\s+(?:le\s+d[eé]veloppement\s+de\s+)?(.+)$", q, re.I)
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


# ------------------------------------------------------------------ linear algebra

def _vectors_arg(text):
    pts = _points(re.sub(r"^(?:les\s+vecteurs|la\s+famille|the\s+vectors|vectors)\s+", "", text.strip(), flags=re.I))
    if pts:
        return [sp.Matrix(p) for p in pts]
    vs = [_vector(p) for p in split_top(re.sub(r"\s+(?:et|and)\s+", ", ", text), (",", ";"))]
    return vs if vs and all(v is not None for v in vs) else None


def handle_linear_algebra_extras(q, res):
    m = (re.match(r"^(?:l'\s*)?image\s+(?:de\s+(?:la\s+matrice\s+)?)" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:column\s+space|range|image)\s+of\s+(?:the\s+matrix\s+)?" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase):
            return False
        basis = M.columnspace()
        res.interpretation(rf"\operatorname{{Im}} {tex(M)}", f"Im {m.group(1)}")
        res.add(T("Base de l'image"), [item(b) for b in basis] or note(T("Image réduite à {0}.")), primary=True)
        res.add(T("Rang"), item(latex=str(M.rank()), text=str(M.rank()), caption=T("dimension de l'image")))
        return True
    m = (re.match(r"^(?:une\s+)?base\s+du\s+noyau\s+(?:de\s+(?:la\s+matrice\s+)?)" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+|a\s+)?(?:null\s*space|kernel)\s+basis\s+(?:of\s+|for\s+)?(?:the\s+matrix\s+)?" + _MAT + "$", q, re.I)
         or re.match(r"^(?:a\s+|the\s+)?basis\s+(?:of|for)\s+the\s+(?:null\s*space|kernel)\s+of\s+" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        ns = M.nullspace()
        res.interpretation(rf"\ker {tex(M)}", f"ker {m.group(1)}")
        res.add(T("Base du noyau"), [item(v) for v in ns] or note(T("Le noyau est réduit au vecteur nul.")), primary=True)
        res.add(T("Dimension"), item(latex=str(len(ns)), text=str(len(ns)),
                                     caption=T("théorème du rang : %(n)s = %(r)s + %(k)s", n=M.cols, r=M.rank(), k=len(ns))))
        return True
    # linear independence of a family
    m = (re.match(r"^(?:les\s+vecteurs\s+|la\s+famille\s+)?(.+?)\s+(?:sont[- ]ils|est[- ]elle|forment[- ]ils\s+une\s+famille)\s+(libres?|li[eé]e?s?|"
                  r"lin[eé]airement\s+ind[eé]pendants)$", q, re.I)
         or re.match(r"^are\s+(?:the\s+vectors\s+)?(.+?)\s+linearly\s+(independent|dependent)$", q, re.I)
         or re.match(r"^(?:is\s+the\s+(?:set|family)\s+)?(.+?)\s+linearly\s+(independent|dependent)\??$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs or len({v.rows for v in vs}) != 1:
            raise ParseError(T("Donnez des vecteurs de même taille, par ex. « (1,2,3), (4,5,6) »."))
        A = sp.Matrix.hstack(*vs)
        r = A.rank()
        free = r == len(vs)
        res.interpretation(", ".join(tex(sp.Matrix(v).T) for v in vs), ", ".join(str(list(v)) for v in vs))
        res.add(T("Résultat"), note(T("Oui : la famille est libre (linéairement indépendante).") if free else
                                    T("Non : la famille est liée (linéairement dépendante).")), primary=True)
        res.add(T("Rang"), item(latex=f"{r}", text=str(r), caption=T("rang de la matrice des vecteurs (%(n)s vecteurs)", n=len(vs))))
        if not free:
            c = A.nullspace()[0]
            c = c * sp.lcm([sp.fraction(t)[1] for t in c])
            names = [f"v_{i + 1}" for i in range(len(vs))]
            rel = ""
            for ci, nm in zip(c, names):
                if ci == 0:
                    continue
                body = nm if abs(ci) == 1 else f"{tex(abs(ci))}\\,{nm}"
                rel += (f" - {body}" if ci < 0 else f" + {body}") if rel else (f"-{body}" if ci < 0 else body)
            res.add(T("Relation de dépendance"), item(latex=rel + " = 0", text=txt(c.T)))
        if A.is_square:
            res.add(T("Déterminant"), item(A.det()))
        return True
    m = (re.match(r"^(?:le\s+)?rang\s+de\s+(?:la\s+famille|des\s+vecteurs)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?rank\s+of\s+(?:the\s+(?:vectors|family)\s+)(.+)$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs:
            return False
        A = sp.Matrix.hstack(*vs)
        res.interpretation(", ".join(tex(v.T) for v in vs), m.group(1))
        res.add(T("Rang"), item(latex=str(A.rank()), text=str(A.rank())), primary=True)
        res.add(T("Base extraite"), [item(v) for v in A.columnspace()])
        return True
    # coordinates in a basis
    m = (re.match(r"^(?:les\s+)?coordonn[eé]es\s+(?:de\s+|du\s+vecteur\s+)(.+?)\s+dans\s+la\s+base\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?coordinates\s+of\s+(.+?)\s+(?:in|with\s+respect\s+to)\s+the\s+basis\s+(.+)$", q, re.I))
    if m:
        v = _vector(m.group(1).strip())
        B = _vectors_arg(m.group(2))
        if v is None or not B or len(B) != v.rows or any(b.rows != v.rows for b in B):
            raise ParseError(T("Donnez un vecteur et une base de même dimension."))
        P = sp.Matrix.hstack(*B)
        if P.det() == 0:
            raise ParseError(T("Ces vecteurs ne forment pas une base."))
        c = P.solve(v)
        res.interpretation(T(r"%(v)s \text{ dans la base } %(b)s", v=tex(v.T), b=", ".join(tex(b.T) for b in B)), q)
        res.add(T("Coordonnées"), item(latex=tex(c.T), text=str(list(c))), primary=True)
        res.add(T("Vérification"), item(latex=" + ".join(f"{paren_tex(ci)}\\,{tex(b.T)}" for ci, b in zip(c, B)) + f" = {tex(v.T)}",
                                        text=" + ".join(f"{ci}·{list(b)}" for ci, b in zip(c, B))))
        res.add(T("Matrice de passage"), item(latex=f"P = {tex(P)}", text=str(P.tolist()), caption=T("les vecteurs de la base en colonnes")))
        return True
    # scalar triple product
    m = (re.match(r"^(?:le\s+)?produit\s+mixte\s+(?:de\s+|des\s+vecteurs\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:scalar\s+)?triple\s+product\s+of\s+(.+)$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs or len(vs) != 3 or any(v.rows != 3 for v in vs):
            raise ParseError(T("Trois vecteurs de dimension 3 sont attendus."))
        u, v, w = vs
        d = sp.Matrix.hstack(u, v, w).det()
        res.interpretation(rf"[{tex(u.T)}, {tex(v.T)}, {tex(w.T)}]", m.group(1))
        res.add(T("Résultat"), item(latex=rf"\vec u \cdot (\vec v \wedge \vec w) = {tex(d)}", text=str(d)), primary=True)
        res.add(T("Interprétation géométrique"), note(T("Volume du parallélépipède construit sur ces vecteurs : %(v)s.", v=abs(d))
                                                      if d != 0 else T("Les trois vecteurs sont coplanaires.")))
        return True
    # cofactor matrix / adjugate
    m = (re.match(r"^(?:la\s+)?(?:comatrice|matrice\s+des\s+cofacteurs)\s+(?:de\s+)?" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:cofactor\s+matrix|matrix\s+of\s+cofactors|comatrix)\s+of\s+" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        C = M.cofactor_matrix()
        res.interpretation(rf"\operatorname{{com}} {tex(M)}", f"com {m.group(1)}")
        res.add(T("Comatrice"), item(C), primary=True)
        res.add(T("Adjointe (transposée de la comatrice)"), item(C.T))
        d = M.det()
        if d != 0:
            res.add(T("Inverse"), item(latex=rf"A^{{-1}} = \frac{{1}}{{\det A}}\,{{}}^t\!\operatorname{{com}}(A) = {tex(M.inv())}",
                                       text=str(M.inv().tolist())))
        return True
    return False


# ------------------------------------------------------------------ probability

_EVENT = r"([A-Z](?:\s*(?:∩|∪|\||et|ou|and|or|inter|union)\s*[A-Z])?|[A-Z]\s*(?:barre|bar|')?)"


def _event_key(e):
    e = re.sub(r"\s+", " ", e.strip())
    e = re.sub(r"\b(?:non|not)\s*([A-Z])\b|([A-Z])\u0304|\\bar\s*\{?([A-Z])\}?|([A-Z])\s*barre", lambda m_: "¬" + next(g for g in m_.groups() if g), e)
    e = e.replace("Ā", "¬A").replace("B̄", "¬B")
    e = re.sub(r"\s*(?:∩|\bet\b|\band\b|\binter\b)\s*", "∩", e)
    e = re.sub(r"\s*(?:∪|\bou\b|\bor\b|\bunion\b)\s*", "∪", e)
    e = re.sub(r"\s*\|\s*", "|", e)
    return e.replace(" ", "")


def _tree_num(v):
    """A branch weight: a short decimal when it terminates (0.3, 0.125), a fraction otherwise (1/3)."""
    v = sp.nsimplify(v)
    if v.is_Rational and (v * 10 ** 6).is_Integer:
        from decimal import Decimal
        return format((Decimal(int(v.p)) / Decimal(int(v.q))).normalize(), "f")
    return tex(v)


def _prob_decimal(v):
    """' = 0.41' after 41/100, ' ≈ 0.658537' after 27/41, nothing after an integer: (latex, text)."""
    if v.is_Integer:
        return "", ""
    if (v * 10 ** 6).is_Integer:
        return f" = {_tree_num(v)}", f" = {_tree_num(v)}"
    return rf" \approx {num_str(v, 6)[0]}", f" ≈ {num_str(v, 6)[0]}"


def _tree_txt(v):
    """Plain-text twin of _tree_num."""
    v = sp.nsimplify(v)
    return _tree_num(v) if v.is_Rational and (v * 10 ** 6).is_Integer else txt(v)


def _ev_tex(key):
    """LaTeX of an event named by _event_key: '¬A∩B' gives Ā ∩ B."""
    key = re.sub(r"¬(\w+)", r"\\bar{\1}", key)
    return key.replace("∩", r" \cap ").replace("∪", r" \cup ").replace("|", r" \mid ")


def _event_holds(key, atoms):
    """Whether the event ``key`` (∪ of ∩ of literals, ¬ allowed) holds for the outcome ``atoms`` (name -> bool)."""
    def lit(t):
        neg = t.startswith("¬")
        v = atoms.get(t.lstrip("¬"))
        return None if v is None else v != neg
    vals = [[lit(t) for t in part.split("∩")] for part in key.split("∪")]
    if any(v is None for part in vals for v in part):
        return False
    return any(all(part) for part in vals)


def _two_event_tree(A, B, pA, pBA, pBnA, target):
    """The weighted tree A / Ā, then B / B̄; the leaves that make up the target event (or its condition) are marked."""
    cond = target.split("|")[1] if "|" in target else target
    kids = []
    for a_in, first, p1, pb in ((True, A, pA, pBA), (False, rf"\bar{{{A}}}", 1 - pA, pBnA)):
        sub = []
        for b_in, second, p2 in ((True, B, pb), (False, rf"\bar{{{B}}}", 1 - pb)):
            sub.append({"label": second, "plabel": _tree_num(p2), "hl": _event_holds(cond, {A: a_in, B: b_in}),
                        "llabel": rf"P({first} \cap {second}) = {_tree_num(p1 * p2)}"})
        kids.append({"label": first, "plabel": _tree_num(p1), "hl": any(c["hl"] for c in sub), "children": sub})
    return {"type": "tree", "aria": T("Arbre pondéré"), "root": {"children": kids}}


def _partition_probability(known, target, res, tree):
    """P(D) by total probability over a partition A1, …, An given P(Ai) and P(D|Ai), Bayes P(Ai|D), and the tree."""
    conds = {}
    for key, v in known.items():
        m_ = re.fullmatch(r"(¬?\w+)\|(\w+)", key)
        if m_:
            conds.setdefault(m_.group(1), {})[m_.group(2)] = v
    if not conds:
        return False
    D, given = max(conds.items(), key=lambda kv: len(kv[1]))
    if len(given) < 2:
        return False
    if D.startswith("¬"):                                   # P(D̄|Ai) given: work with D
        D, given = D[1:], {a: 1 - v for a, v in given.items()}
    parts = sorted(given, key=lambda a: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", a)])
    prior = {a: known[a] for a in parts if a in known}
    missing = [a for a in parts if a not in prior]
    if len(missing) > 1:
        return False
    if missing:
        prior[missing[0]] = 1 - sum(prior.values(), S.Zero)
    if sum(prior.values(), S.Zero) != 1 or any(not (0 <= v <= 1) for v in list(prior.values()) + list(given.values())):
        return False
    pD = sum((prior[a] * given[a] for a in parts), S.Zero)
    terms_tex = " + ".join(rf"{_tree_num(prior[a])} \times {_tree_num(given[a])}" for a in parts)
    total_item = [item(latex=rf"P({D}) = " + " + ".join(rf"P({a})\,P({D} \mid {a})" for a in parts),
                       text=f"P({D}) = " + " + ".join(f"P({a}) P({D}|{a})" for a in parts), caption=T("probabilités totales")),
                  item(latex=rf"\phantom{{P({D})}} = {terms_tex} = {_tree_num(pD)}", text=f"P({D}) = {txt(pD)}")]
    m_ = re.fullmatch(r"(\w+)\|(¬?)(\w+)", target) or re.fullmatch(r"(\w+)∩(¬?)(\w+)", target)
    swap = re.fullmatch(r"(¬?)(\w+)∩(\w+)", target)
    steps = list(total_item)
    if target in (D, f"¬{D}"):
        v = pD if target == D else 1 - pD
        if target != D:
            steps.append(item(latex=rf"P(\bar{{{D}}}) = 1 - P({D}) = {_tree_num(v)}", text=f"P(¬{D}) = 1 - P({D}) = {txt(v)}"))
        hl = lambda a, d_in: d_in == (target == D)
    elif m_ and m_.group(1) in parts and m_.group(3) == D:
        a, neg = m_.group(1), m_.group(2) == "¬"
        joint = prior[a] * (1 - given[a] if neg else given[a])
        dl = rf"\bar{{{D}}}" if neg else D
        if "|" in target:
            den = 1 - pD if neg else pD
            if den == 0:
                raise ParseError(T("Données insuffisantes pour calculer P(%(t)s).", t=target))
            v = joint / den
            steps.append(item(latex=rf"P({a} \mid {dl}) = \frac{{P({a} \cap {dl})}}{{P({dl})}} = \frac{{{_tree_num(joint)}}}{{{_tree_num(den)}}} = {tex(v)}",
                              text=f"P({a}|{'¬' if neg else ''}{D}) = P({a} ∩ {'¬' if neg else ''}{D}) / P({'¬' if neg else ''}{D}) = {txt(v)}"))
            hl = lambda a_, d_in: d_in != neg
        else:
            v = joint
            steps = [item(latex=rf"P({a} \cap {dl}) = P({a})\,P({dl} \mid {a}) = {_tree_num(v)}", text=f"P({a} ∩ {dl}) = {txt(v)}")]
            hl = lambda a_, d_in: a_ == a and d_in != neg
    elif swap and swap.group(3) in parts and swap.group(2) == D:
        return _partition_probability(known, f"{swap.group(3)}∩{swap.group(1)}{D}", res, tree)
    elif target in parts:
        v = prior[target]
        hl = lambda a_, d_in: a_ == target
    else:
        return False
    res.interpretation(rf"P({_ev_tex(target)})", f"P({target})")
    dec_l, dec_t = _prob_decimal(v)
    res.add(T("Résultat"), item(latex=rf"P({_ev_tex(target)}) = {tex(v)}{dec_l}", text=f"P({target}) = {txt(v)}{dec_t}"), primary=True)
    res.add(T("Calcul"), steps)
    res.add(T("Méthode"), note(T("Formule des probabilités totales sur la partition %(p)s, puis formule de Bayes pour inverser le conditionnement.",
                                 p=", ".join(parts)) if "|" in target else
                               T("Formule des probabilités totales sur la partition %(p)s.", p=", ".join(parts))))
    kids = []
    for a in parts:
        sub = [{"label": D, "plabel": _tree_num(given[a]), "hl": hl(a, True),
                "llabel": rf"P({a} \cap {D}) = {_tree_num(prior[a] * given[a])}"},
               {"label": rf"\bar{{{D}}}", "plabel": _tree_num(1 - given[a]), "hl": hl(a, False),
                "llabel": rf"P({a} \cap \bar{{{D}}}) = {_tree_num(prior[a] * (1 - given[a]))}"}]
        kids.append({"label": a, "plabel": _tree_num(prior[a]), "hl": sub[0]["hl"] or sub[1]["hl"], "children": sub})
    res.add(T("Arbre pondéré"), {"type": "tree", "aria": T("Arbre pondéré"), "root": {"children": kids}})
    return True


def handle_probability_extras(q, res):
    low = q.lower().replace("’", "'")
    # Bayes' formula on its own
    if re.match(r"^(?:la\s+|the\s+)?(?:formule|th[eé]or[eè]me)\s+de\s+bayes$|^bayes(?:'s?)?\s+(?:formula|theorem|rule)$", low):
        res.interpretation(T(r"\text{formule de Bayes}"), T("formule de Bayes"))
        res.add(T("Formule de Bayes"), item(latex=r"P(A \mid B) = \frac{P(B \mid A)\,P(A)}{P(B)}", text="P(A|B) = P(B|A) P(A) / P(B)"),
                primary=True)
        res.add(T("Probabilités totales"), item(latex=r"P(B) = P(B \mid A)\,P(A) + P(B \mid \bar A)\,P(\bar A)",
                                                text="P(B) = P(B|A) P(A) + P(B|Ā) P(Ā)"))
        res.add(T("Probabilité conditionnelle"), item(latex=r"P(A \mid B) = \frac{P(A \cap B)}{P(B)}", text="P(A|B) = P(A∩B) / P(B)"))
        return True
    # P(target) with P(...) = value, ...; also « P(A) = 0,3, P(B) = 0,5, A et B indépendants, calculer P(A ∩ B) »
    q = re.sub(r"\bP_\{?([A-Z¬]+|non\s*[A-Z])\}?\s*\(([^()]+)\)", lambda m_: f"P({m_.group(2)}|{m_.group(1)})", q)   # P_A(B) = P(B|A)
    indep = bool(re.search(r"\bind[ée]pendants?\b|\bindependent\b", q, re.I))
    total = bool(re.search(r"probabilit[ée]s\s+totales|total\s+probability", q, re.I))
    tree = bool(re.search(r"\barbre\b|\btree\b", q, re.I))
    if re.search(r"\bP\s*\(", q) and (re.search(r"\b(?:avec|with|sachant(?:\s+que)?|given|si|if)\b", q, re.I) or indep or total or tree
                                       or re.search(r"\bP\s*\([^()=]+\)\s*=.*,.*\bP\s*\([^()=]+\)\s*$", q)):
        mt = re.match(r"^(?:(?:la\s+)?probabilit[eé]\s+(?:conditionnelle\s+)?|(?:the\s+)?(?:conditional\s+)?probability\s+)?"
                      r"P\s*\(([^()=]+)\)\s*(?:avec|with|sachant(?:\s+que)?|given|si|if)\s+(.+)$", q, re.I)
        if mt:
            target, given = _event_key(mt.group(1)), mt.group(2)
        else:
            asked = [m_ for m_ in re.finditer(r"\bP\s*\(([^()=]+)\)(?!\s*=)", q)]
            if asked:
                target, given = _event_key(asked[-1].group(1)), q[:asked[-1].start()] + q[asked[-1].end():]
            elif total or tree:
                conds = re.findall(r"P\s*\(\s*(\w+)\s*\|", q)
                if not conds:
                    return False
                target, given = conds[0].lstrip("¬"), q
            else:
                return False
        known = {}
        for k, v in re.findall(r"P\s*\(([^()=]+)\)\s*=\s*(\d*[.,]?\d+(?:\s*/\s*\d+)?\s*%?)", given):
            val = v.replace(",", ".").strip()
            known[_event_key(k)] = sp.nsimplify(parse_math(val.rstrip("%")) / (100 if val.endswith("%") else 1), rational=True)
        if not known:
            return False
        if _partition_probability(known, target, res, tree):
            return True
        A, B = "A", "B"
        names = sorted({c for key in list(known) + [target] for c in re.findall(r"[A-Z]", key)})
        if len(names) == 2:
            A, B = names
        alias = {f"{B}∩{A}": f"{A}∩{B}", f"{B}∪{A}": f"{A}∪{B}"}
        known = {alias.get(key, key): v for key, v in known.items()}
        target = alias.get(target, target)
        AB, AuB, AgB, BgA = f"{A}∩{B}", f"{A}∪{B}", f"{A}|{B}", f"{B}|{A}"
        BgnA, nA = f"{B}|¬{A}", f"¬{A}"
        k = dict(known)
        made = {}

        def put(key, val, latex, deps):
            if key not in k:
                k[key] = sp.nsimplify(val)
                made[key] = (item(latex=latex + f" = {tex(k[key])}", text=f"P({key}) = {txt(k[key])}"), deps)

        for _ in range(4):
            if A in k and nA not in k and BgnA in k:
                put(nA, 1 - k[A], rf"P(\bar {A}) = 1 - P({A})", (A,))
            if B not in k and BgA in k and A in k and BgnA in k:
                put(B, k[A] * k[BgA] + (1 - k[A]) * k[BgnA],
                    rf"P({B}) = P({A})\,P({B} \mid {A}) + P(\bar {A})\,P({B} \mid \bar {A})", (A, BgA, BgnA))
            if AB not in k and indep and A in k and B in k:
                put(AB, k[A] * k[B], rf"P({A} \cap {B}) = P({A})\,P({B})", (A, B))
            if AB not in k:
                if AgB in k and B in k:
                    put(AB, k[AgB] * k[B], rf"P({A} \cap {B}) = P({A} \mid {B})\,P({B})", (AgB, B))
                elif BgA in k and A in k:
                    put(AB, k[BgA] * k[A], rf"P({A} \cap {B}) = P({B} \mid {A})\,P({A})", (BgA, A))
                elif AuB in k and A in k and B in k:
                    put(AB, k[A] + k[B] - k[AuB], rf"P({A} \cap {B}) = P({A}) + P({B}) - P({A} \cup {B})", (A, B, AuB))
            if AB in k:
                if B not in k and AgB in k and k[AgB] != 0:
                    put(B, k[AB] / k[AgB], rf"P({B}) = \frac{{P({A} \cap {B})}}{{P({A} \mid {B})}}", (AB, AgB))
                if A not in k and BgA in k and k[BgA] != 0:
                    put(A, k[AB] / k[BgA], rf"P({A}) = \frac{{P({A} \cap {B})}}{{P({B} \mid {A})}}", (AB, BgA))
                if B in k and k[B] != 0:
                    put(AgB, k[AB] / k[B], rf"P({A} \mid {B}) = \frac{{P({A} \cap {B})}}{{P({B})}}", (AB, B))
                if A in k and k[A] != 0:
                    put(BgA, k[AB] / k[A], rf"P({B} \mid {A}) = \frac{{P({A} \cap {B})}}{{P({A})}}", (AB, A))
                if A in k and B in k:
                    put(AuB, k[A] + k[B] - k[AB], rf"P({A} \cup {B}) = P({A}) + P({B}) - P({A} \cap {B})", (A, B, AB))
            if target in k:
                break
        if target not in k:
            raise ParseError(T("Données insuffisantes pour calculer P(%(t)s).", t=target))
        # keep only the steps that lead to the target, in the order they were made
        needed, todo = set(), [target]
        while todo:
            key = todo.pop()
            if key in made and key not in needed:
                needed.add(key)
                todo.extend(made[key][1])
        steps = [made[key][0] for key in made if key in needed]
        res.interpretation(rf"P({target.replace('∩', r' \cap ').replace('∪', r' \cup ').replace('|', r' \mid ').replace('¬', r'\bar ')})",
                           f"P({target})")
        v = k[target]
        dec_l, dec_t = _prob_decimal(v)
        res.add(T("Résultat"), item(latex=rf"P({target.replace('∩', r' \cap ').replace('∪', r' \cup ').replace('|', r' \mid ').replace('¬', r'\bar ')}) = {tex(v)}"
                                          + dec_l, text=f"P({target}) = {v}{dec_t}"), primary=True)
        if steps:
            res.add(T("Calcul"), steps)
        # the weighted tree, when the data are conditional or a tree is asked for
        if tree or total or any("|" in key for key in known):
            pA = k[A] if A in k else (1 - k[nA] if nA in k else None)
            pBA = k[BgA] if BgA in k else (k[AB] / pA if AB in k and pA else None)
            pBnA = (k[BgnA] if BgnA in k else
                    (k[B] - k[AB]) / (1 - pA) if B in k and AB in k and pA is not None and pA != 1 else None)
            if all(v is not None and 0 <= v <= 1 for v in (pA, pBA, pBnA)):
                res.add(T("Arbre pondéré"), _two_event_tree(A, B, sp.nsimplify(pA), sp.nsimplify(pBA), sp.nsimplify(pBnA), target))
        if A in k and B in k and AB in k:
            indep = k[AB] == k[A] * k[B]
            res.add(T("Indépendance"), note(T("%(a)s et %(b)s sont indépendants : P(%(a)s ∩ %(b)s) = P(%(a)s) P(%(b)s).", a=A, b=B) if indep else
                                            T("%(a)s et %(b)s ne sont pas indépendants : P(%(a)s ∩ %(b)s) ≠ P(%(a)s) P(%(b)s).", a=A, b=B)))
        return True
    # girls / boys among children
    m = (re.match(r"^(?:la\s+)?probabilit[eé]\s+d'avoir\s+(?:exactement\s+)?(\d+)\s+(filles?|gar[cç]ons?)\s+(?:sur|parmi|pour)\s+(\d+)\s+enfants$", low)
         or re.match(r"^(?:the\s+)?probability\s+of\s+(?:having\s+)?(?:exactly\s+)?(\d+)\s+(girls?|boys?)\s+(?:in|among|out\s+of|with)\s+(\d+)\s+children$", low))
    if m:
        k_, n_ = int(m.group(1)), int(m.group(3))
        p = sp.binomial(n_, k_) / sp.Integer(2) ** n_
        res.interpretation(T(r"X \sim \mathcal{B}(%(n)s,\ 1/2),\ P(X = %(k)s)", n=n_, k=k_), f"X ~ B({n_}, 1/2), P(X = {k_})")
        res.add(T("Probabilité"), item(latex=rf"\binom{{{n_}}}{{{k_}}} \left(\frac{{1}}{{2}}\right)^{{{n_}}} = {tex(p)} \approx {num_str(p, 6)[0]}",
                                       text=f"{p} ≈ {num_str(p, 6)[0]}"), primary=True)
        res.add(T("Hypothèse"), note(T("Naissances indépendantes, fille et garçon équiprobables.")))
        return True
    # urn: drawing without replacement
    colors = (r"rouges?|bleues?|blanches?|noires?|vertes?|jaunes?|red|blue|white|black|green|yellow")
    if re.search(r"\burne\b|\burn\b|\bboules?\b|\bballs?\b", low) and re.search(colors, low):
        mdraw = re.search(r"(?:tire|tirer|tirage\s+de|draws?|drawing|pick(?:ing)?)\s+(\d+)", low)
        comp = re.search(r"(?:urne\s+(?:de|contenant|avec)|from|urn\s+(?:with|containing|of))\s+(.+?)(?:,|\s+probabilit|\s+what|$)", low)
        mwant = re.search(r"(?:probabilit[eé]\s+(?:de|d'avoir|d'obtenir|de\s+tirer)|probability\s+of(?:\s+getting|\s+drawing)?)\s+(\d+)\s+(" + colors + ")", low)
        if mwant is None:
            mwant = re.search(r"probability\s+of\s+(\d+)\s+(" + colors + r")\s+balls?", low)
        if not (mdraw and comp and mwant):
            return False
        stems = {"rouge": "r", "red": "r", "bleu": "b", "blue": "b", "blanc": "w", "white": "w", "noir": "k", "black": "k",
                 "vert": "g", "green": "g", "jaune": "y", "yellow": "y"}

        def norm(c):
            return next((v for k_, v in stems.items() if c.startswith(k_)), None)
        counts = {}
        for num, col in re.findall(r"(\d+)\s+(?:boules?\s+)?(" + colors + ")", comp.group(1)):
            counts[norm(col)] = int(num)
        if len(counts) < 2:
            return False
        want_col, want_k, draws = norm(mwant.group(2)), int(mwant.group(1)), int(mdraw.group(1))
        if want_col not in counts:
            return False
        N = sum(counts.values())
        K = counts[want_col]
        replace = bool(re.search(r"avec\s+remise|with\s+replacement", low))
        if replace:
            p = sp.binomial(draws, want_k) * sp.Rational(K, N) ** want_k * sp.Rational(N - K, N) ** (draws - want_k)
            formula = rf"\binom{{{draws}}}{{{want_k}}} \left(\frac{{{K}}}{{{N}}}\right)^{{{want_k}}} \left(\frac{{{N - K}}}{{{N}}}\right)^{{{draws - want_k}}}"
            model = T("Tirages avec remise : loi binomiale.")
        else:
            if draws > N:
                raise ParseError(T("On ne peut pas tirer plus de boules que l'urne n'en contient."))
            p = sp.binomial(K, want_k) * sp.binomial(N - K, draws - want_k) / sp.binomial(N, draws)
            formula = rf"\frac{{\binom{{{K}}}{{{want_k}}}\binom{{{N - K}}}{{{draws - want_k}}}}}{{\binom{{{N}}}{{{draws}}}}}"
            model = T("Tirages simultanés (sans remise) : loi hypergéométrique.")
        res.interpretation(T(r"\text{%(d)s tirages, %(n)s boules dont %(k)s de la couleur voulue}", d=draws, n=N, k=K),
                           T("%(d)s tirages, %(n)s boules dont %(k)s de la couleur voulue", d=draws, n=N, k=K))
        res.add(T("Probabilité"), item(latex=f"{formula} = {tex(p)} \\approx {num_str(p, 6)[0]}", text=f"{p} ≈ {num_str(p, 6)[0]}"),
                primary=True)
        res.add(T("Modèle"), note(model))
        return True
    # birthday problem
    m = (re.match(r"^(?:le\s+)?(?:paradoxe|probl[eè]me)\s+des\s+anniversaires\s*(?:avec|pour|de)?\s*(\d+)(?:\s+personnes)?$", low)
         or re.match(r"^(?:the\s+)?birthday\s+(?:problem|paradox)\s*(?:with|for)?\s*(\d+)(?:\s+people|\s+persons)?$", low)
         or re.match(r"^(?:la\s+)?probabilit[eé]\s+que\s+deux\s+personnes\s+(?:parmi|sur)\s+(\d+)\s+aient\s+(?:le\s+)?m[eê]me\s+anniversaire$", low))
    if m:
        n_ = int(m.group(1))
        if n_ > 365:
            p = sp.Integer(1)
        else:
            p = 1 - sp.ff(365, n_) / sp.Integer(365) ** n_
        res.interpretation(T(r"\text{%(n)s personnes, au moins deux le même jour}", n=n_), T("%(n)s personnes", n=n_))
        res.add(T("Probabilité"), item(latex=rf"1 - \frac{{365 \times 364 \times \cdots \times {366 - n_}}}{{365^{{{n_}}}}} \approx {num_str(p, 6)[0]}"
                                       if n_ <= 365 else "1",
                                       text=f"≈ {num_str(p, 6)[0]}"), primary=True)
        res.add(T("Hypothèse"), note(T("365 jours équiprobables, années non bissextiles.")))
        res.add(T("Repères"), note(T("Dès 23 personnes, la probabilité dépasse 1/2 ; avec 57 personnes, elle dépasse 99 %.")))
        return True
    # hypergeometric distribution
    m = re.match(r"^(?:la\s+)?(?:loi\s+hyperg[eé]om[eé]trique|hypergeometric(?:\s+distribution)?)\s*(.*)$", q, re.I)
    if m:
        args = dict((k.strip(), int(v)) for k, v in re.findall(r"\b(N|K|n)\s*=\s*(\d+)", m.group(1)))
        mt = re.search(r"P\s*\(\s*X\s*(=|<=|>=|<|>|≤|≥)\s*(\d+)\s*\)", m.group(1))
        if not {"N", "K", "n"} <= set(args):
            raise ParseError(T("Précisez N (population), K (succès) et n (tirages), par ex. « loi hypergéométrique N = 20, K = 5, n = 4 »."))
        N_, K_, n_ = args["N"], args["K"], args["n"]
        import sympy.stats as ss
        X = ss.Hypergeometric("X", N_, K_, n_)
        res.interpretation(rf"X \sim \mathcal{{H}}(N = {N_},\ K = {K_},\ n = {n_})", f"X ~ H({N_}, {K_}, {n_})")
        if mt:
            op = {"≤": "<=", "≥": ">="}.get(mt.group(1), mt.group(1))
            kv = int(mt.group(2))
            rel = {"=": sp.Eq, "<=": sp.Le, ">=": sp.Ge, "<": sp.Lt, ">": sp.Gt}[op](X, kv)
            pv = sp.simplify(ss.P(rel))
            op_tex = {"<=": r"\leq", ">=": r"\geq"}.get(op, op)
            res.add(T("Probabilité"), item(latex=rf"P(X {op_tex} {kv}) = {tex(pv)} \approx {num_str(pv, 6)[0]}",
                                           text=f"P(X {op} {kv}) = {pv} ≈ {num_str(pv, 6)[0]}"), primary=True)
        E, V = ss.E(X), sp.simplify(ss.variance(X))
        res.add(T("Espérance et variance"), [item(latex=rf"E(X) = n\frac{{K}}{{N}} = {tex(E)}", text=f"E(X) = {E}"),
                                             item(latex=f"V(X) = {tex(V)}", text=f"V(X) = {V}")])
        ks = list(range(max(0, n_ - (N_ - K_)), min(n_, K_) + 1))
        res.add(T("Distribution"), {"plot": _dots(ks, [ss.density(X)(k) for k in ks], "P(X = k)", T("Distribution"),
                                                  stems=True, xlabel="k")})
        return True
    # quantiles of the normal distribution
    m = (re.match(r"^(?:le\s+)?(?:quantile|fractile|centile|percentile)\s+(?:d'ordre\s+|à\s+|a\s+)?(\d+(?:[.,]\d+)?)\s*(%?)\s*(?:de\s+la\s+loi\s+normale"
                  r"(?:\s+centr[eé]e\s+r[eé]duite)?|de\s+N\s*\(\s*([^,]+),\s*([^)]+)\))?$", q, re.I)
         or re.match(r"^(?:the\s+)?(\d+(?:\.\d+)?)(?:st|nd|rd|th)?\s*(%?)\s*(?:percentile|quantile)\s+of\s+(?:the\s+)?(?:standard\s+)?normal"
                     r"(?:\s+distribution)?(?:\s+N\s*\(\s*([^,]+),\s*([^)]+)\))?$", q, re.I))
    if m:
        p = sp.nsimplify(m.group(1).replace(",", "."))
        if m.group(2) or p > 1:
            p = p / 100
        if not 0 < p < 1:
            raise ParseError(T("L'ordre du quantile doit être strictement entre 0 et 1."))
        mu = parse_math(m.group(3)) if m.group(3) else S.Zero
        sigma = parse_math(m.group(4)) if m.group(4) else S.One
        z = sp.sqrt(2) * sp.erfinv(2 * p - 1)
        zv = sp.N(z, 12)
        ps = f"{float(p):g}"            # the order as typed (0.95), not 19/20
        res.interpretation(rf"q_{{{ps}}},\quad X \sim \mathcal{{N}}({tex(mu)},\ {tex(sigma)}^2)", f"q({ps}), X ~ N({txt(mu)}, {txt(sigma)}²)")
        val = sp.N(mu + sigma * z, 12)
        res.add(T("Quantile"), item(latex=rf"q \approx {num_str(val, 8)[0]}", text=f"≈ {num_str(val, 8)[0]}",
                                    caption=T("P(X ≤ q) = %(p)s", p=ps)), primary=True)
        if mu != 0 or sigma != 1:
            res.add(T("Quantile de la loi normale centrée réduite"), item(latex=rf"z \approx {num_str(zv, 8)[0]},\quad q = \mu + \sigma z",
                                                                         text=f"z ≈ {num_str(zv, 8)[0]}"))
        if p in (sp.Rational(95, 100), sp.Rational(975, 1000)):
            res.add(T("Repère"), note(T("Intervalle bilatéral à 95 % : ±1,96 ; unilatéral à 95 % : 1,645.")))
        return True
    return False


# ------------------------------------------------------------------ arithmetic

def handle_arithmetic_extras(q, res):
    low = q.lower().replace("’", "'")
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+diviseurs\s+(?:de\s+|d'\s*)(.+)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+divisors\s+of\s+(.+)$", low))
    if m:
        n = _int_arg(m.group(1))
        f = sp.factorint(abs(n))
        res.interpretation(T(r"\text{nombre de diviseurs de } %(n)s", n=n), T("nombre de diviseurs de %(n)s", n=n))
        res.add(T("Résultat"), item(sp.divisor_count(n)), primary=True)
        if f:
            res.add(T("Calcul"), item(latex=" \\times ".join(f"{p}^{{{e}}}" if e > 1 else str(p) for p, e in f.items()) + r" \Rightarrow "
                                      + " \\times ".join(f"({e} + 1)" for e in f.values()) + f" = {sp.divisor_count(n)}",
                                      text=" × ".join(f"({e} + 1)" for e in f.values()) + f" = {sp.divisor_count(n)}",
                                      caption=T("à partir de la décomposition en facteurs premiers")))
        if sp.divisor_count(n) <= 64:
            res.add(T("Diviseurs"), item(latex=", ".join(map(str, sp.divisors(n))), text=", ".join(map(str, sp.divisors(n)))))
        return True
    m = (re.match(r"^(?:la\s+)?somme\s+des\s+diviseurs\s+(?:propres\s+|stricts\s+)?(?:de\s+|d'\s*)(.+)$", low)
         or re.match(r"^(?:the\s+)?sum\s+of\s+(?:the\s+)?(?:proper\s+)?divisors\s+of\s+(.+)$", low))
    if m:
        n = _int_arg(m.group(1))
        if n <= 0:
            raise ParseError(T("Un entier positif est attendu."))
        s_all = sp.divisor_sigma(n)
        res.interpretation(T(r"\sigma(%(n)s)", n=n), f"σ({n})")
        res.add(T("Somme de tous les diviseurs"), item(s_all), primary=True)
        res.add(T("Somme des diviseurs stricts"), item(latex=str(s_all - n), text=str(s_all - n),
                                                       caption=T("nombre parfait") if s_all - n == n else
                                                       T("nombre abondant") if s_all - n > n else T("nombre déficient")))
        if sp.divisor_count(n) <= 64:
            res.add(T("Diviseurs"), item(latex=" + ".join(map(str, sp.divisors(n))) + f" = {s_all}",
                                         text=" + ".join(map(str, sp.divisors(n))) + f" = {s_all}"))
        return True
    m = (re.match(r"^(?:l'\s*)?indicatrice\s+d'euler\s+(?:de\s+|d'\s*)(.+)$", low)
         or re.match(r"^(?:the\s+)?euler(?:'s)?\s+(?:totient|phi)(?:\s+function)?\s+(?:of\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?totient\s+of\s+(.+)$", low))
    if m:
        n = _int_arg(m.group(1))
        if n <= 0:
            raise ParseError(T("Un entier positif est attendu."))
        f = sp.factorint(n)
        phi = sp.totient(n)
        res.interpretation(rf"\varphi({n})", f"φ({n})")
        res.add(T("Résultat"), item(phi), primary=True)
        if f:
            res.add(T("Formule"), item(latex=rf"\varphi(n) = n \prod_{{p \mid n}} \left(1 - \frac{{1}}{{p}}\right) = {n}"
                                       + "".join(rf"\left(1 - \frac{{1}}{{{p}}}\right)" for p in f) + f" = {phi}",
                                       text=f"φ({n}) = {n}" + "".join(f"(1 − 1/{p})" for p in f) + f" = {phi}"))
        res.add(T("Signification"), note(T("Nombre d'entiers de 1 à %(n)s premiers avec %(n)s.", n=n)))
        return True
    m = (re.match(r"^(.+?)\s+est[- ]il\s+divisible\s+par\s+(.+)$", low)
         or re.match(r"^is\s+(.+?)\s+divisible\s+by\s+(.+)$", low)
         or re.match(r"^(.+?)\s+divise[- ]t[- ]il\s+(.+)$()", low))
    if m:
        if m.lastindex == 3:
            d, n = _int_arg(m.group(1)), _int_arg(m.group(2))
        else:
            n, d = _int_arg(m.group(1)), _int_arg(m.group(2))
        if d == 0:
            raise ParseError(T("Division par zéro."))
        r = n % abs(d)
        res.interpretation(rf"{n} \bmod {d}", f"{n} mod {d}")
        res.add(T("Résultat"), note(T("Oui : %(n)s = %(d)s × %(q)s.", n=n, d=d, q=n // d) if r == 0 else
                                    T("Non : le reste de la division de %(n)s par %(d)s est %(r)s.", n=n, d=d, r=r)), primary=True)
        return True
    m = (re.match(r"^(?:le\s+)?(?:chiffre\s+des\s+unit[eé]s|dernier\s+chiffre)\s+(?:de\s+|d'\s*)(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:last|units?)\s+digit\s+of\s+(.+)$", low))
    if m:
        e = parse_math(m.group(1))
        raw = parse_display(m.group(1))
        if raw.is_Pow and raw.base.is_Integer and raw.exp.is_Integer and raw.exp > 0:
            b, k = int(raw.base), int(raw.exp)
            d = pow(b, k, 10)
            cycle, seen = [], set()
            v = b % 10
            while v not in seen:
                seen.add(v)
                cycle.append(v)
                v = (v * b) % 10
            res.interpretation(tex(raw), m.group(1))
            res.add(T("Résultat"), item(latex=str(d), text=str(d)), primary=True)
            res.add(T("Méthode"), note(T("Les derniers chiffres des puissances de %(b)s se répètent avec une période %(p)s : %(c)s.",
                                         b=b, p=len(cycle), c=", ".join(map(str, cycle)))))
            return True
        if not e.is_Integer:
            raise ParseError(T("Un nombre entier est attendu."))
        res.interpretation(tex(raw), m.group(1))
        res.add(T("Résultat"), item(latex=str(abs(int(e)) % 10), text=str(abs(int(e)) % 10)), primary=True)
        return True
    m = (re.match(r"^(?:les\s+)?(?:nombres\s+)?premiers\s+jumeaux\s+(?:inf[eé]rieurs\s+[aà]|jusqu'à|plus\s+petits\s+que|de\s+1\s+[aà])\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?twin\s+primes\s+(?:below|under|less\s+than|up\s+to)\s+(\d+)$", low))
    if m:
        n = int(m.group(1))
        if n > 10**6:
            raise ParseError(T("Nombre trop grand."))
        pairs = [(p, p + 2) for p in sp.primerange(2, n - 1) if sp.isprime(p + 2) and p + 2 <= n]
        res.interpretation(T(r"\text{nombres premiers jumeaux} \leq %(n)s", n=n), T("nombres premiers jumeaux ≤ %(n)s", n=n))
        res.add(T("Résultat"), item(latex=", ".join(f"({a}, {b})" for a, b in pairs[:200]),
                                    text=", ".join(f"({a}, {b})" for a, b in pairs[:200])), primary=True)
        res.add(T("Nombre de couples"), item(latex=str(len(pairs)), text=str(len(pairs))))
        return True
    # Bézout
    m = (re.match(r"^(?:pgcd\s*\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)\s+et\s+)?(?:les\s+)?(?:coefficients|identit[eé])\s+de\s+b[eé]zout"
                  r"(?:\s+(?:de|pour|entre)\s+(-?\d+)\s+(?:et|,)\s+(-?\d+))?$", low)
         or re.match(r"^(?:the\s+)?b[eé]zout\s+(?:coefficients|identity)\s+(?:for|of)\s+(-?\d+)\s+(?:and|,)\s+(-?\d+)()()$", low)
         or re.match(r"^(?:extended\s+euclid(?:ean\s+algorithm)?|algorithme\s+d'euclide\s+[eé]tendu)\s+(?:for|of|de|pour)?\s*(-?\d+)\s+(?:and|et|,)\s+(-?\d+)()()$",
                     low))
    if m:
        nums = [g for g in m.groups() if g]
        if len(nums) != 2:
            raise ParseError(T("Donnez deux entiers, par ex. « coefficients de Bézout de 240 et 46 »."))
        a, b = int(nums[0]), int(nums[1])
        u, v, d = sp.gcdex(a, b)
        u, v, d = int(u), int(v), int(d)
        res.interpretation(T(r"\text{identité de Bézout pour } %(a)s \text{ et } %(b)s", a=a, b=b), f"Bézout {a}, {b}")
        res.add(T("Résultat"), item(latex=rf"{a} \times ({u}) + {b} \times ({v}) = {d}", text=f"{a}·({u}) + {b}·({v}) = {d}"), primary=True)
        res.add(T("PGCD"), item(sp.Integer(d)))
        res.add(T("Toutes les solutions"), item(latex=rf"u = {u} + {b // d}k,\quad v = {v} - {a // d}k,\quad k \in \mathbb{{Z}}",
                                                text=f"u = {u} + {b // d}k, v = {v} − {a // d}k"))
        return True
    m = re.match(r"^(?:le\s+)?(?:th[eé]or[eè]me\s+des\s+restes\s+chinois|chinese\s+remainder\s+theorem|restes\s+chinois|crt)\s*:?\s*(.+)$", q, re.I)
    if m:
        body = re.sub(r"(?<![<>=!])=(?!=)", "≡", m.group(1))
        return handle_modular(body, res)
    m = (re.match(r"^(-?\d+)\s+et\s+(-?\d+)\s+sont[- ]ils\s+premiers\s+entre\s+eux$", low)
         or re.match(r"^are\s+(-?\d+)\s+and\s+(-?\d+)\s+(?:co-?prime|relatively\s+prime)$", low)
         or re.match(r"^(-?\d+)\s+(?:and|et)\s+(-?\d+)\s+(?:co-?prime|premiers\s+entre\s+eux)\s*\??$", low))
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        g = math.gcd(a, b)
        res.interpretation(rf"\gcd({a}, {b})", f"pgcd({a}, {b})")
        res.add(T("Résultat"), note(T("Oui : pgcd(%(a)s, %(b)s) = 1, ils sont premiers entre eux.", a=a, b=b) if g == 1 else
                                    T("Non : pgcd(%(a)s, %(b)s) = %(g)s.", a=a, b=b, g=g)), primary=True)
        res.add(T("Décompositions"), [item(latex=rf"{a} = {sp.latex(sp.factorint(abs(a), visual=True))}", text=f"{a}"),
                                      item(latex=rf"{b} = {sp.latex(sp.factorint(abs(b), visual=True))}", text=f"{b}")])
        return True
    m = (re.match(r"^(?:la\s+)?fraction\s+continue\s+(?:de\s+|d'\s*)(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?continued\s+fraction\s+(?:expansion\s+)?(?:of|for)\s+(.+)$", q, re.I))
    if m:
        v = parse_math(m.group(1))
        if not v.is_number or not v.is_real:
            raise ParseError(T("Un nombre réel est attendu."))
        res.interpretation(tex(parse_display(m.group(1))), m.group(1))
        if v.is_Rational:
            cf = sp.continued_fraction(v)
            res.add(T("Fraction continue"), item(latex="[" + str(cf[0]) + "; " + ", ".join(map(str, cf[1:])) + "]", text=str(cf)), primary=True)
            return True
        try:
            cf = sp.continued_fraction(v)
        except (ValueError, TypeError, NotImplementedError):
            cf = None
        if cf and isinstance(cf[-1], list):
            head, per = cf[:-1], cf[-1]
            lat = "[" + str(head[0]) + "; " + ", ".join(map(str, head[1:])) + (", " if len(head) > 1 else "") + r"\overline{" + ", ".join(map(str, per)) + "}]"
            res.add(T("Fraction continue"), item(latex=lat, text=f"[{head[0]}; " + ", ".join(map(str, head[1:] + per)) + ", …]",
                                                 caption=T("périodique (irrationnel quadratique)")), primary=True)
        else:
            it = sp.continued_fraction_iterator(v)
            terms = [next(it) for _ in range(20)]
            res.add(T("Fraction continue"), item(latex="[" + str(terms[0]) + "; " + ", ".join(map(str, terms[1:])) + r", \ldots]",
                                                 text=f"[{terms[0]}; " + ", ".join(map(str, terms[1:])) + ", …]",
                                                 caption=T("20 premiers termes")), primary=True)
        it = sp.continued_fraction_convergents(sp.continued_fraction_iterator(v))
        reduites = [next(it) for _ in range(8)]
        res.add(T("Réduites"), item(latex=", ".join(tex(c) for c in reduites), text=", ".join(map(str, reduites))))
        return True
    m = (re.match(r"^(?:convertir\s+|conversion\s+(?:de\s+)?)?([0-9a-f]+)\s+(?:de\s+|du\s+|en\s+)?(binaire|octal|d[eé]cimal|hexad[eé]cimal|hexa)\s+"
                  r"(?:en|vers|à)\s+(binaire|octal|d[eé]cimal|hexad[eé]cimal|hexa)$", low)
         or re.match(r"^(?:convert\s+)?([0-9a-f]+)\s+(?:from\s+)?(binary|octal|decimal|hexadecimal|hex)\s+(?:to|into|in)\s+(binary|octal|decimal|hexadecimal|hex)$",
                     low))
    if m:
        base = {"bin": 2, "oct": 8, "d": 10, "hex": 16}
        def b(word):
            return next(v for k, v in base.items() if word.startswith(k) or (k == "d" and word.startswith(("dé", "de"))))
        return handle_bases(f"{m.group(1)} en base {b(m.group(2))} vers base {b(m.group(3))}", res)
    return False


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


# ------------------------------------------------------------------ everyday

def _duration_minutes(text):
    """'1h45', '1 h 45', '2:30', '90 min', '1.5 h' -> minutes (exact)."""
    t = text.strip().lower()
    m = re.fullmatch(r"(\d+)\s*h(?:eures?|ours?|rs?)?\s*(?:(\d{1,2})\s*(?:min(?:utes?)?)?)?", t) or re.fullmatch(r"(\d+):(\d{2})", t)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2) or 0)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(h|heures?|hours?|hrs?|min|minutes?|s|secondes?|seconds?)", t)
    if m:
        v = sp.nsimplify(m.group(1).replace(",", "."))
        unit = m.group(2)
        return v * 60 if unit.startswith("h") else v if unit.startswith("m") else v / 60
    return None


def _hm(minutes):
    minutes = sp.nsimplify(minutes)
    sign = "−" if minutes < 0 else ""
    minutes = abs(minutes)
    h = int(minutes // 60)
    mn = minutes - 60 * h
    if mn == int(mn):
        return f"{sign}{h} h {int(mn):02d}"
    return f"{sign}{h} h {num_str(mn, 4)[0]} min"


def handle_everyday_extras(q, res):
    low = q.lower().replace("’", "'")
    # VAT
    m = (re.match(r"^(?:la\s+)?tva\s+(?:de\s+)?" + _P + r"\s+(?:sur|pour)\s+" + _X + r"(?:\s+ht)?$", q, re.I)
         or re.match(r"^" + _P + r"\s+(?:vat|tva|sales\s+tax|tax)\s+on\s+" + _X + r"$", q, re.I))
    if m:
        p, x = sp.nsimplify(m.group("p").replace(",", ".")), _amount(m.group("x"))
        if x is None:
            return False
        vat = x * p / 100
        res.interpretation(T(r"\text{TVA de } %(p)s\,\%% \text{ sur } %(x)s", p=tex(p), x=_money(x)), T("TVA de %(p)s %% sur %(x)s", p=p, x=_money(x)))
        res.add(T("Prix TTC"), item(latex=rf"{_money(x)} \times {_pct_num(1 + p / 100)} = {_money(x + vat)}",
                                    text=f"{_money(x)} × {_pct_num(1 + p / 100)} = {_money(x + vat)}"), primary=True)
        res.add(T("Montant de la TVA"), item(latex=_money(vat), text=_money(vat)))
        return True
    m = (re.match(r"^(?:le\s+)?prix\s+ht\s+(?:de|d'un\s+(?:article|produit)\s+(?:de|à))\s+" + _X + r"\s+ttc\s+(?:avec\s+(?:une\s+)?(?:tva|taxe)\s+(?:de\s+)?|"
                  r"[aà]\s+)" + _P + r"(?:\s+de\s+tva)?$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:price\s+(?:before|excluding|without)\s+(?:tax|vat)|pre-tax\s+price)\s+(?:of|for)\s+" + _X +
                     r"\s+(?:with|including|at)\s+" + _P + r"\s*(?:vat|tax)?$", q, re.I))
    if m:
        p, x = sp.nsimplify(m.group("p").replace(",", ".")), _amount(m.group("x"))
        if x is None:
            return False
        ht = x / (1 + p / 100)
        res.interpretation(T(r"%(x)s \text{ TTC, TVA } %(p)s\,\%%", x=_money(x), p=tex(p)), T("%(x)s TTC, TVA %(p)s %%", x=_money(x), p=p))
        res.add(T("Prix HT"), item(latex=rf"\frac{{{_money(x)}}}{{{_pct_num(1 + p / 100)}}} = {_money(ht)}", text=f"{_money(x)} / {_pct_num(1 + p / 100)} = {_money(ht)}"),
                primary=True)
        res.add(T("Montant de la TVA"), item(latex=_money(x - ht), text=_money(x - ht)))
        return True
    # rule of three
    m = (re.match(r"^(?:r[eè]gle\s+de\s+trois|proportionnalit[eé])\s*:?\s*(\d+(?:[.,]\d+)?)\s*([^\d,;]*?)\s+(?:pour|co[uû]tent|=|->|→)\s+"
                  r"(\d+(?:[.,]\d+)?)\s*([^\d,;]*?)\s*[,;]\s*(\d+(?:[.,]\d+)?)\s*([^\d,;?]*?)\s*(?:\?|=\s*\?|->\s*\?|→\s*\?)?$", q, re.I)
         or re.match(r"^if\s+(\d+(?:\.\d+)?)\s*([a-z ]*?)\s+costs?\s+\$?(\d+(?:\.\d+)?)\s*([a-z$€£]*)\s*,\s*how\s+much\s+(?:do|does|will)\s+"
                     r"(\d+(?:\.\d+)?)\s*([a-z ]*?)\s+cost\s*\??$", q, re.I))
    if m:
        a, ua, b, ub, c, uc = (m.group(i) for i in range(1, 7))
        a, b, c = (sp.nsimplify(v.replace(",", ".")) for v in (a, b, c))
        if a == 0:
            raise ParseError(T("Division par zéro."))
        r = b * c / a
        ub = (ub or "").strip()
        res.interpretation(rf"{tex(a)} \to {tex(b)},\quad {tex(c)} \to\ ?", f"{a} → {b}, {c} → ?")
        res.add(T("Résultat"), item(latex=rf"\frac{{{tex(b)} \times {tex(c)}}}{{{tex(a)}}} = {num_str(r, 8)[0]}" + (rf"\ \text{{{ub}}}" if ub else ""),
                                    text=f"{num_str(r, 8)[0]} {ub}".strip()), primary=True)
        unit = (ua or "").strip()
        rate = num_str(b / a, 8)[0] + (f" {ub}" if ub else "")
        if unit:
            rate += f"/{unit}" if ub else f" {pick('par', 'per')} {unit}"
        res.add(T("Valeur unitaire"), item(latex=rf"\text{{{rate}}}", text=rate))
        return True
    # durations: conversion and arithmetic
    m = (re.match(r"^(?:convertir\s+)?(\d+\s*h\s*\d{1,2}|\d+:\d{2})\s+(?:en|to|in)\s+(minutes?|min|heures?|hours?|h|secondes?|seconds?|s)$", low)
         or re.match(r"^(?:convert\s+)?(\d+\s*h\s*\d{1,2}|\d+:\d{2})\s+(?:to|in|into)\s+(minutes?|min|hours?|h|seconds?|s)$", low))
    if m:
        mins = _duration_minutes(m.group(1))
        unit = m.group(2)
        if unit.startswith(("min",)) or unit == "min":
            v, lab = mins, "min"
        elif unit.startswith(("h",)):
            v, lab = mins / 60, "h"
        else:
            v, lab = mins * 60, "s"
        res.interpretation(rf"\text{{{m.group(1)}}} \to \text{{{lab}}}", f"{m.group(1)} → {lab}")
        res.add(T("Résultat"), item(latex=rf"{num_str(v, 8)[0]}\ \text{{{lab}}}", text=f"{num_str(v, 8)[0]} {lab}"), primary=True)
        return True
    if re.fullmatch(r"\s*(?:\d+\s*h\s*\d{0,2}|\d+:\d{2})(?:\s*[-+]\s*(?:\d+\s*h\s*\d{0,2}|\d+:\d{2}))+\s*", low):
        toks = re.findall(r"([-+]?)\s*(\d+\s*h\s*\d{0,2}|\d+:\d{2})", low)
        total = sum((-1 if sgn == "-" else 1) * _duration_minutes(t) for sgn, t in toks)
        res.interpretation(" ".join((s_ or "") + " " + t for s_, t in toks).strip(), low)
        res.add(T("Résultat"), item(latex=rf"\text{{{_hm(total)}}}", text=_hm(total)), primary=True)
        res.add(T("En minutes"), item(latex=f"{total}", text=f"{total} min"))
        if total >= 24 * 60:
            days = f"{int(total // 1440)} {pick('j', 'd')} {_hm(total % 1440)}"
            res.add(T("En jours"), item(latex=rf"\text{{{days}}}", text=days))
        return True
    # speed from distance and duration
    m = (re.match(r"^(?:la\s+)?vitesse\s+(?:moyenne\s+)?(?:de|pour|d'un\s+trajet\s+de|si\s+on\s+parcourt)\s+(\d+(?:[.,]\d+)?)\s*(km|m)\s+en\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:average\s+)?speed\s+(?:for|of|to\s+(?:cover|travel))\s+(\d+(?:\.\d+)?)\s*(km|m|miles?|mi)\s+in\s+(.+)$", low))
    if m:
        dist = sp.nsimplify(m.group(1).replace(",", "."))
        mins = _duration_minutes(m.group(3))
        if mins is None or mins == 0:
            return False
        unit = m.group(2)
        hours = mins / 60
        if unit == "m":
            v = dist / (mins * 60)
            res.interpretation(rf"{tex(dist)}\ \text{{m}},\ {tex(mins * 60)}\ \text{{s}}", f"{dist} m, {mins * 60} s")
            res.add(T("Vitesse"), [item(latex=rf"{num_str(v, 8)[0]}\ \text{{m/s}}", text=f"{num_str(v, 8)[0]} m/s"),
                                   item(latex=rf"{num_str(v * sp.Rational(18, 5), 8)[0]}\ \text{{km/h}}", text=f"{num_str(v * sp.Rational(18, 5), 8)[0]} km/h")],
                    primary=True)
        else:
            lab = "km/h" if unit == "km" else "mph"
            v = dist / hours
            res.interpretation(rf"{tex(dist)}\ \text{{{unit}}},\ \text{{{_hm(mins)}}}", f"{dist} {unit}, {_hm(mins)}")
            rows = [item(latex=rf"\frac{{{tex(dist)}}}{{{tex(hours)}}} = {num_str(v, 8)[0]}\ \text{{{lab}}}", text=f"{num_str(v, 8)[0]} {lab}")]
            if unit == "km":
                rows.append(item(latex=rf"{num_str(v * sp.Rational(5, 18), 8)[0]}\ \text{{m/s}}", text=f"{num_str(v * sp.Rational(5, 18), 8)[0]} m/s"))
            res.add(T("Vitesse"), rows, primary=True)
        res.add(T("Formule"), item(latex=r"v = \frac{d}{t}", text="v = d / t"))
        return True
    # weighted mean in plain words
    m = (re.match(r"^(?:la\s+)?moyenne\s+(?!pond)(?:de\s+|des\s+notes\s+)?(.+?)\s+avec\s+(?:les\s+)?(?:coefficients?|poids)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:mean|average)\s+of\s+(.+?)\s+with\s+(?:the\s+)?(?:weights?|coefficients?)\s+(.+)$", q, re.I))
    if m:
        return handle_integer_functions(f"moyenne pondérée de {m.group(1)} avec coefficients {m.group(2)}", res)
    # a out of b as a percentage
    m = (re.match(r"^(?:le\s+)?pourcentage\s+(?:de\s+)?(\d+(?:[.,]\d+)?)\s+sur\s+(\d+(?:[.,]\d+)?)$", low)
         or re.match(r"^(\d+(?:[.,]\d+)?)\s+sur\s+(\d+(?:[.,]\d+)?)\s+en\s+pourcentage$", low)
         or re.match(r"^(\d+(?:\.\d+)?)\s+out\s+of\s+(\d+(?:\.\d+)?)(?:\s+as\s+a\s+percent(?:age)?|\s+in\s+percent)?$", low))
    if m:
        a, b = sp.nsimplify(m.group(1).replace(",", ".")), sp.nsimplify(m.group(2).replace(",", "."))
        if b == 0:
            raise ParseError(T("Division par zéro."))
        pct = a / b * 100
        res.interpretation(rf"\frac{{{tex(a)}}}{{{tex(b)}}} \times 100", f"{a}/{b} × 100")
        res.add(T("Résultat"), item(latex=rf"{_pct_num(pct)}\,\%", text=f"{_pct_num(pct)} %"), primary=True)
        res.add(T("Fraction"), item(sp.Rational(a, b) if a.is_Rational and b.is_Rational else a / b))
        return True
    # successive percentage changes
    if re.search(r"\b(?:puis|then|followed\s+by)\b", low) and low.count("%") >= 2:
        parts = re.split(r"\s+(?:puis|then|followed\s+by)\s+", low)
        factors = []
        for part in parts:
            mp_ = re.search(r"(-?\d+(?:[.,]\d+)?)\s*%", part)
            if not mp_:
                return False
            v = sp.nsimplify(mp_.group(1).replace(",", "."))
            down = re.search(r"r[eé]duction|remise|baisse|diminution|rabais|soldes?|off|discount|decrease|down|moins", part)
            up = re.search(r"hausse|augmentation|majoration|increase|up|plus", part)
            if not down and not up:
                down_prev = factors and factors[-1][1]
                down = down_prev
            sign = -1 if down else 1
            factors.append((1 + sign * v / 100, bool(down)))
        mult = sp.Mul(*[f for f, _ in factors])
        change = (mult - 1) * 100
        res.interpretation(r" \times ".join(_pct_num(f) for f, _ in factors), " × ".join(_pct_num(f) for f, _ in factors))
        res.add(T("Variation globale"), item(latex=rf"{'+' if change > 0 else ''}{_pct_num(change)}\,\%", text=f"{'+' if change > 0 else ''}{_pct_num(change)} %"),
                primary=True)
        res.add(T("Coefficient multiplicateur global"), item(latex=r" \times ".join(_pct_num(f) for f, _ in factors) + f" = {_pct_num(mult)}",
                                                             text=" × ".join(_pct_num(f) for f, _ in factors) + f" = {_pct_num(mult)}"))
        res.add(T("Remarque"), note(T("Les pourcentages successifs se multiplient : ils ne s'additionnent pas.")))
        return True
    # fuel consumption
    m = (re.match(r"^(?:la\s+)?consommation\s+(?:de\s+)?(\d+(?:[.,]\d+)?)\s*l(?:itres?)?\s*(?:aux|/|pour)\s*100\s*km\s+(?:pour|sur)\s+(\d+(?:[.,]\d+)?)\s*km$", low)
         or re.match(r"^(?:the\s+)?fuel\s+(?:needed\s+)?for\s+(\d+(?:\.\d+)?)\s*km\s+at\s+(\d+(?:\.\d+)?)\s*l\s*/\s*100\s*km$()", low))
    if m:
        if m.lastindex == 3:
            dist, cons = sp.nsimplify(m.group(1)), sp.nsimplify(m.group(2))
        else:
            cons, dist = sp.nsimplify(m.group(1).replace(",", ".")), sp.nsimplify(m.group(2).replace(",", "."))
        fuel = cons * dist / 100
        res.interpretation(rf"{tex(cons)}\ \text{{L/100 km}},\ {tex(dist)}\ \text{{km}}", f"{cons} L/100 km, {dist} km")
        res.add(T("Carburant nécessaire"), item(latex=rf"\frac{{{tex(cons)} \times {tex(dist)}}}{{100}} = {num_str(fuel, 8)[0]}\ \text{{L}}",
                                                text=f"{num_str(fuel, 8)[0]} L"), primary=True)
        return True
    # n-th roots in words
    m = re.match(r"^(?:the\s+)?(fourth|fifth|sixth|seventh|eighth|ninth|tenth|(\d+)(?:st|nd|rd|th))\s+root\s+of\s+(.+)$", low)
    if m:
        k = {"square": 2, "cube": 3, "cubic": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}.get(
            m.group(1)) or int(m.group(2))
        v = parse_math(m.group(3))
        if not v.is_number:
            return False
        r = sp.real_root(v, k) if v.is_real and v < 0 and k % 2 else sp.root(v, k)
        number_pods(sp.nsimplify(r) if r.is_number else r, f"({m.group(3)})^(1/{k})", res)
        return True
    return False


# ================================================================== round 7: number theory and combinatorics

_NTH = r"(\d+)\s*(?:e|[eè]me|er|[eè]re|th|st|nd|rd|-th)"


def _bounded_int(text, lo=0, hi=10**12):
    v = parse_math(text)
    if not getattr(v, "is_Integer", False) or not lo <= int(v) <= hi:
        raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=lo, b=hi))
    return int(v)


def _residues_items(n):
    sq = sorted({k * k % n for k in range(n)})
    return [item(latex=r"\{" + ", ".join(map(str, sq)) + r"\}", text="{" + ", ".join(map(str, sq)) + "}",
                 caption=T("%(k)s carrés distincts modulo %(n)s", k=len(sq), n=n))]


def handle_number_theory_extras(q, res):
    low = q.lower().replace("’", "'").strip()
    # gcd / lcm "of 3 numbers 12, 18 and 30": drop the count and hand the query back
    m = re.match(r"^(pgcd|ppcm|gcd|lcm)\s+(?:de\s+|des\s+|of\s+)?(?:\d+|deux|trois|quatre|cinq|two|three|four|five)\s+"
                 r"(?:nombres|entiers|numbers|integers)\s*:?\s+(.+)$", low)
    if m:
        q2 = f"{m.group(1)} {m.group(2)}"
        for h in HANDLERS:
            if h is not handle_number_theory_extras and h(q2, res):
                return True
        return False
    # Legendre / Jacobi symbol
    m = (re.match(r"^(?:le\s+)?symbole\s+de\s+(legendre|jacobi)\s*(?:de\s+)?\(?\s*(-?\d+)\s*(?:/|,|\|)\s*(\d+)\s*\)?$", low)
         or re.match(r"^(?:the\s+)?(legendre|jacobi)\s+symbol\s*(?:of\s+)?\(?\s*(-?\d+)\s*(?:/|,|\|)\s*(\d+)\s*\)?$", low))
    if m:
        kind, a, p = m.group(1), int(m.group(2)), int(m.group(3))
        if p > 10**12:
            raise ParseError(T("Nombre trop grand."))
        res.interpretation(rf"\left(\frac{{{a}}}{{{p}}}\right)", f"({a}/{p})")
        if kind == "legendre":
            if not (sp.isprime(p) and p > 2):
                raise ParseError(T("Le symbole de Legendre demande un nombre premier impair en bas."))
            v = sp.legendre_symbol(a % p, p)
            res.add(T("Résultat"), item(latex=rf"\left(\frac{{{a}}}{{{p}}}\right) = {v}", text=f"({a}/{p}) = {v}"), primary=True)
            meaning = {1: T("%(a)s est un carré non nul modulo %(p)s.", a=a, p=p),
                       -1: T("%(a)s n'est pas un carré modulo %(p)s.", a=a, p=p),
                       0: T("%(p)s divise %(a)s.", a=a, p=p)}[int(v)]
            res.add(T("Signification"), note(meaning))
            e = (p - 1) // 2
            res.add(T("Critère d'Euler"), item(latex=rf"{a}^{{{e}}} \equiv {pow(a, e, p) if pow(a, e, p) <= 1 else -1} \pmod{{{p}}}",
                                               text=f"{a}^{e} ≡ {pow(a, e, p) if pow(a, e, p) <= 1 else -1} (mod {p})"))
            if p <= 200:
                res.add(T("Carrés modulo %(p)s", p=p), _residues_items(p))
        else:
            if p % 2 == 0 or p < 1:
                raise ParseError(T("Le symbole de Jacobi demande un entier impair positif en bas."))
            v = sp.jacobi_symbol(a % p, p)
            res.add(T("Résultat"), item(latex=rf"\left(\frac{{{a}}}{{{p}}}\right) = {v}", text=f"({a}/{p}) = {v}"), primary=True)
            fac = sp.factorint(p)
            res.add(T("Produit de symboles de Legendre"), item(
                latex=r" \cdot ".join(rf"\left(\frac{{{a}}}{{{q_}}}\right)^{{{k}}}" if k > 1 else rf"\left(\frac{{{a}}}{{{q_}}}\right)"
                                      for q_, k in fac.items()),
                text=" · ".join(f"({a}/{q_})^{k}" if k > 1 else f"({a}/{q_})" for q_, k in fac.items())))
        return True
    # primitive roots
    m = (re.match(r"^(?:la\s+(?:plus\s+petite\s+)?|les\s+)?(racines?)\s+primitives?\s+(?:modulo|mod)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:smallest\s+)?(primitive\s+roots?)\s+(?:modulo|mod)\s+(\d+)$", low))
    if m:
        n = _bounded_int(m.group(2), 2, 10**9)
        res.interpretation(rf"\text{{{T('racine primitive')}}} \bmod {n}", f"{T('racine primitive')} mod {n}")
        g = sp.primitive_root(n)
        if g is None:
            res.add(T("Résultat"), note(T("Il n'y a pas de racine primitive modulo %(n)s (il en existe seulement modulo "
                                          "1, 2, 4, p^k et 2p^k, p premier impair).", n=n)), primary=True)
            return True
        phi = int(sp.totient(n))
        res.add(T("Plus petite racine primitive"), item(sp.Integer(g)), primary=True)
        if n <= 2000:
            roots = [k for k in range(1, n) if math.gcd(k, n) == 1 and sp.n_order(k, n) == phi]
            shown = ", ".join(map(str, roots[:40])) + (" …" if len(roots) > 40 else "")
            res.add(T("Toutes les racines primitives"), item(latex=r"\{" + shown + r"\}", text="{" + shown + "}",
                                                             caption=T("%(k)s racines = φ(φ(%(n)s))", k=len(roots), n=n)))
        res.add(T("Définition"), note(T("g est une racine primitive modulo n si ses puissances donnent tous les inversibles "
                                        "modulo n, c'est-à-dire si son ordre vaut φ(n) = %(p)s.", p=phi)))
        if n <= 40:
            pw = [pow(g, k, n) for k in range(1, phi + 1)]
            res.add(T("Puissances de %(g)s", g=g), item(latex=", ".join(rf"{g}^{{{k}}} \equiv {v}" for k, v in enumerate(pw, 1)),
                                                     text=", ".join(f"{g}^{k} ≡ {v}" for k, v in enumerate(pw, 1))))
        return True
    # multiplicative order
    m = (re.match(r"^(?:l'\s*)?ordre\s+(?:multiplicatif\s+)?(?:de\s+)?(-?\d+)\s+(?:modulo|mod)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:multiplicative\s+)?order\s+of\s+(-?\d+)\s+(?:modulo|mod)\s+(\d+)$", low))
    if m:
        a, n = int(m.group(1)), _bounded_int(m.group(2), 2, 10**12)
        res.interpretation(rf"\operatorname{{ord}}_{{{n}}}({a})", f"ord_{n}({a})")
        if math.gcd(a, n) != 1:
            res.add(T("Résultat"), note(T("%(a)s n'est pas premier avec %(n)s : il n'a pas d'ordre multiplicatif.", a=a, n=n)),
                    primary=True)
            return True
        k = sp.n_order(a % n, n)
        res.add(T("Résultat"), item(latex=rf"\operatorname{{ord}}_{{{n}}}({a}) = {k}", text=f"ord = {k}"), primary=True)
        res.add(T("Signification"), note(T("%(k)s est le plus petit exposant k > 0 tel que %(a)s^k ≡ 1 (mod %(n)s) ; "
                                           "il divise φ(%(n)s) = %(p)s.", k=k, a=a, n=n, p=sp.totient(n))))
        if k <= 30:
            res.add(T("Puissances successives"), item(
                latex=", ".join(rf"{a}^{{{j}}} \equiv {pow(a, j, n)}" for j in range(1, k + 1)),
                text=", ".join(f"{a}^{j} ≡ {pow(a, j, n)}" for j in range(1, k + 1))))
        return True
    # quadratic residues
    m = (re.match(r"^(?:les\s+)?(?:carr[eé]s|r[eé]sidus\s+quadratiques)\s+(?:modulo|mod)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:squares|quadratic\s+residues)\s+(?:modulo|mod)\s+(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 2, 5000)
        res.interpretation(rf"\{{k^2 \bmod {n}\}}", f"k^2 mod {n}")
        res.add(T("Carrés modulo %(p)s", p=n), _residues_items(n), primary=True)
        if n <= 30:
            res.add(T("Table"), item(latex=", ".join(rf"{k}^2 \equiv {k * k % n}" for k in range(n)),
                                     text=", ".join(f"{k}² ≡ {k * k % n}" for k in range(n))))
        return True
    # Pell equation
    m = (re.match(r"^(?:l'\s*)?[eé]quation\s+de\s+pell(?:[- ]fermat)?\s*:?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?pell(?:'s)?\s+equation\s*:?\s*(.+)$", low))
    if m:
        rel = split_relation(m.group(1))
        if not rel or rel[1] not in ("=", "=="):
            raise ParseError(T("Une équation x^2 - D y^2 = 1 est attendue."))
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
        x, y = Symbol("x"), Symbol("y")
        P = sp.Poly(e, x, y)
        D = -P.coeff_monomial(y**2)
        N = -P.coeff_monomial(1)
        if P.coeff_monomial(x**2) != 1 or P.coeff_monomial(x * y) or P.coeff_monomial(x) or P.coeff_monomial(y) \
                or not D.is_Integer or D <= 1 or sp.sqrt(D).is_Integer or N != 1:
            raise ParseError(T("Une équation x^2 - D y^2 = 1 est attendue (D entier positif non carré)."))
        D = int(D)
        res.interpretation(rf"x^2 - {D} y^2 = 1,\quad x, y \in \mathbb{{N}}", f"x^2 - {D}y^2 = 1")
        from sympy.solvers.diophantine.diophantine import diop_DN
        fund = diop_DN(D, 1)
        x1, y1 = (int(v) for v in fund[0])
        res.add(T("Solution fondamentale"), item(latex=rf"(x_1, y_1) = ({x1}, {y1})", text=f"({x1}, {y1})"), primary=True)
        sols, xk, yk = [], x1, y1
        for _ in range(5):
            sols.append((xk, yk))
            xk, yk = x1 * xk + D * y1 * yk, x1 * yk + y1 * xk
        res.add(T("Solutions suivantes"), [item(latex=f"({a}, {b})", text=f"({a}, {b})") for a, b in sols])
        res.add(T("Formule"), item(latex=rf"x_k + y_k\sqrt{{{D}}} = \left({x1} + {y1}\sqrt{{{D}}}\right)^k",
                                   text=f"x_k + y_k √{D} = ({x1} + {y1}√{D})^k"))
        cf = sp.continued_fraction_periodic(0, 1, D)
        res.add(T("Fraction continue de √%(d)s", d=D), item(latex=f"[{cf[0]}; \\overline{{{', '.join(map(str, cf[1]))}}}]",
                                                         text=f"[{cf[0]}; ({', '.join(map(str, cf[1]))})]"))
        return True
    # perfect numbers
    m = (re.match(r"^(?:les\s+)?nombres\s+parfaits(?:\s+(?:inf[eé]rieurs?\s+[aà]|jusqu'[aà]|plus\s+petits?\s+que|<=?|≤)\s*(.+))?$", low)
         or re.match(r"^(?:the\s+)?perfect\s+numbers(?:\s+(?:below|under|up\s+to|less\s+than|<=?|≤)\s*(.+))?$", low))
    if m:
        N = _bounded_int(m.group(1), 1, 10**12) if m.group(1) else 10**8
        res.interpretation(rf"\text{{{T('nombres parfaits')}}} \leq {N}", f"{T('nombres parfaits')} ≤ {N}")
        found = []
        for p in sp.primerange(2, 64):
            if sp.isprime(2**p - 1):
                v = 2 ** (p - 1) * (2**p - 1)
                if v <= N:
                    found.append((p, v))
        res.add(T("Résultat"), [item(latex=rf"{v} = 2^{{{p - 1}}}\,(2^{{{p}}} - 1)", text=f"{v} = 2^{p - 1}·(2^{p} − 1)")
                                for p, v in found] or note(T("Aucun.")), primary=True)
        res.add(T("Définition"), note(T("Un nombre parfait est égal à la somme de ses diviseurs stricts (6 = 1 + 2 + 3). "
                                        "Les nombres parfaits pairs sont exactement les 2^(p−1)(2^p − 1) avec 2^p − 1 premier "
                                        "(Euclide–Euler) ; on ne connaît aucun nombre parfait impair.")))
        return True
    m = (re.match(r"^(\d+)\s+est[- ]il\s+(?:un\s+nombre\s+)?parfait\s*\??$", low)
         or re.match(r"^is\s+(\d+)\s+(?:a\s+)?perfect(?:\s+number)?\s*\??$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**15)
        s_ = int(sp.divisor_sigma(n)) - n
        res.interpretation(str(n), str(n))
        verdict = T("Oui : %(n)s est parfait.", n=n) if s_ == n else \
            (T("Non : %(n)s est abondant (somme des diviseurs stricts %(s)s > %(n)s).", n=n, s=s_) if s_ > n else
             T("Non : %(n)s est déficient (somme des diviseurs stricts %(s)s < %(n)s).", n=n, s=s_))
        res.add(T("Résultat"), note(verdict), primary=True)
        if n <= 10**6:
            dv = sp.divisors(n)[:-1]
            res.add(T("Diviseurs stricts"), item(latex=" + ".join(map(str, dv)) + f" = {s_}", text=" + ".join(map(str, dv)) + f" = {s_}"))
        return True
    # Mersenne primes
    m = (re.match(r"^(?:les\s+)?(?:nombres\s+(?:premiers\s+)?de\s+mersenne(?:\s+premiers)?|premiers\s+de\s+mersenne)$", low)
         or re.match(r"^(?:the\s+)?mersenne\s+(?:primes|numbers)$", low))
    if m:
        res.interpretation(r"M_p = 2^p - 1", "M_p = 2^p − 1")
        ps = [p for p in sp.primerange(2, 130) if sp.isprime(2**p - 1)]
        res.add(T("Nombres premiers de Mersenne"), [item(latex=rf"M_{{{p}}} = 2^{{{p}}} - 1" + (rf" = {2**p - 1}" if p <= 31 else ""),
                                                         text=f"M_{p} = 2^{p} − 1" + (f" = {2**p - 1}" if p <= 31 else ""))
                                                    for p in ps], primary=True)
        res.add(T("Remarque"), note(T("Si 2^p − 1 est premier, alors p est premier ; la réciproque est fausse "
                                      "(2^11 − 1 = 2047 = 23 × 89).")))
        return True
    # partitions
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+partitions\s+(?:de\s+(?:l'entier\s+)?)?(\d+)$", low)
         or re.match(r"^(?:les\s+)?partitions\s+(?:de\s+(?:l'entier\s+)?)?(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?(?:integer\s+)?partitions\s+of\s+(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 5000)
        res.interpretation(rf"p({n})", f"p({n})")
        res.add(T("Nombre de partitions"), item(sp.Integer(sp.npartitions(n))), primary=True)
        if n <= 8:
            from sympy.utilities.iterables import partitions
            parts = [" + ".join(str(k) for k, c in sorted(pp.items(), reverse=True) for _ in range(c))
                     for pp in partitions(n)]
            res.add(T("Liste des partitions"), item(latex=", ".join(f"({p_})" for p_ in parts),
                                                    text=", ".join(f"({p_})" for p_ in parts)))
        res.add(T("Premières valeurs"), item(latex=", ".join(str(sp.npartitions(k)) for k in range(12)) + r", \ldots",
                                             text=", ".join(str(sp.npartitions(k)) for k in range(12)) + ", …",
                                             caption="p(0), p(1), …"))
        return True
    # Catalan, Bell, derangements, Stirling
    m = (re.match(rf"^(?:le\s+)?{_NTH}\s+nombre\s+de\s+catalan$", low)
         or re.match(r"^(?:le\s+)?nombre\s+de\s+catalan\s+(?:c\s*\(?\s*)?(\d+)\s*\)?$", low)
         or re.match(rf"^(?:the\s+)?{_NTH}\s+catalan\s+number$", low)
         or re.match(r"^(?:the\s+)?catalan\s+number\s+(?:c\s*\(?\s*)?(\d+)\s*\)?$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 5000)
        v = sp.catalan(n)
        res.interpretation(rf"C_{{{n}}}", f"C_{n}")
        res.add(T("Résultat"), item(latex=rf"C_{{{n}}} = \frac{{1}}{{{n + 1}}}\binom{{{2 * n}}}{{{n}}} = {v}" if n <= 200 else str(v),
                                    text=f"C_{n} = {v}"), primary=True)
        res.add(T("Premières valeurs"), item(latex=", ".join(str(sp.catalan(k)) for k in range(12)) + r", \ldots",
                                             text=", ".join(str(sp.catalan(k)) for k in range(12)) + ", …", caption="C_0, C_1, …"))
        res.add(T("Signification"), note(T("Nombre de façons de parenthéser un produit de n + 1 facteurs, de chemins de Dyck "
                                            "de longueur 2n, d'arbres binaires à n nœuds…")))
        return True
    m = (re.match(rf"^(?:le\s+)?{_NTH}\s+nombre\s+de\s+bell$", low)
         or re.match(r"^(?:le\s+)?nombre\s+de\s+bell\s+(?:b\s*\(?\s*)?(\d+)\s*\)?$", low)
         or re.match(rf"^(?:the\s+)?{_NTH}\s+bell\s+number$", low)
         or re.match(r"^(?:the\s+)?bell\s+number\s+(?:b\s*\(?\s*)?(\d+)\s*\)?$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 1000)
        v = sp.bell(n)
        res.interpretation(rf"B_{{{n}}}", f"B_{n}")
        res.add(T("Résultat"), item(latex=rf"B_{{{n}}} = {v}", text=f"B_{n} = {v}"), primary=True)
        res.add(T("Signification"), note(T("Nombre de partitions d'un ensemble à %(n)s éléments.", n=n)))
        if n <= 12:
            res.add(T("Formule"), item(latex=rf"B_{{{n}}} = \sum_{{k=0}}^{{{n}}} S({n}, k) = " +
                                       " + ".join(str(sp.functions.combinatorial.numbers.stirling(n, k)) for k in range(n + 1)),
                                       text=f"B_{n} = Σ S({n}, k)"))
        return True
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+d[eé]rangements\s+(?:de\s+)?(\d+)(?:\s+[eé]l[eé]ments)?$", low)
         or re.match(r"^(?:les\s+)?d[eé]rangements\s+de\s+(\d+)(?:\s+[eé]l[eé]ments)?$", low)
         or re.match(r"^(?:la\s+)?sous[- ]?factorielle\s+(?:de\s+)?(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?derangements\s+of\s+(\d+)(?:\s+elements)?$", low)
         or re.match(r"^(?:the\s+)?subfactorial\s+(?:of\s+)?(\d+)$", low)
         or re.match(r"^!\s*(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 2000)
        v = sp.subfactorial(n)
        res.interpretation(rf"!{n}", f"!{n}")
        res.add(T("Résultat"), item(latex=rf"!{n} = {v}", text=f"!{n} = {v}"), primary=True)
        res.add(T("Formule"), item(latex=rf"!n = n! \sum_{{k=0}}^{{n}} \frac{{(-1)^k}}{{k!}} \approx \frac{{n!}}{{e}}",
                                   text="!n = n! Σ (−1)^k/k! ≈ n!/e"))
        if n >= 1:
            res.add(T("Probabilité qu'une permutation n'ait aucun point fixe"),
                    eq_item(Symbol("p"), sp.Rational(int(v), int(sp.factorial(n)))))
        return True
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+stirling\s+(?:de\s+(premi[eè]re|seconde|deuxi[eè]me)\s+(?:esp[eè]ce|sorte)\s+)?"
                  r"(?:s\s*)?\(\s*(\d+)\s*[,;]\s*(\d+)\s*\)(?:\s+de\s+(premi[eè]re|seconde|deuxi[eè]me)\s+(?:esp[eè]ce|sorte))?$", low)
         or re.match(r"^(?:the\s+)?stirling\s+number\s+(?:of\s+the\s+(first|second)\s+kind\s+)?(?:s\s*)?\(\s*(\d+)\s*[,;]\s*(\d+)\s*\)"
                     r"(?:\s+of\s+the\s+(first|second)\s+kind)?$", low))
    if m:
        kind = (m.group(1) or m.group(4) or "second")
        first = kind.startswith(("prem", "first"))
        n, k = _bounded_int(m.group(2), 0, 500), _bounded_int(m.group(3), 0, 500)
        from sympy.functions.combinatorial.numbers import stirling
        v = stirling(n, k, kind=1, signed=False) if first else stirling(n, k)
        res.interpretation(rf"\left[{{{n} \atop {k}}}\right]" if first else rf"\left\{{{{{n} \atop {k}}}\right\}}",
                           f"s({n}, {k})" if first else f"S({n}, {k})")
        res.add(T("Résultat"), item(sp.Integer(v)), primary=True)
        res.add(T("Signification"), note(T("Nombre de permutations de %(n)s éléments ayant %(k)s cycles.", n=n, k=k) if first else
                                          T("Nombre de façons de partager un ensemble de %(n)s éléments en %(k)s parties non vides.",
                                            n=n, k=k)))
        return True
    # Möbius
    m = (re.match(r"^(?:la\s+)?fonction\s+(?:de\s+)?m[oö]bius\s+(?:de\s+)?(\d+)$", low)
         or re.match(r"^(?:the\s+)?m[oö]bius\s+(?:function\s+)?(?:of\s+)?(\d+)$", low)
         or re.match(r"^(?:mu|μ|m[oö]e?bius)\s*\(\s*(\d+)\s*\)$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**15)
        v = sp.mobius(n)
        fac = sp.factorint(n)
        res.interpretation(rf"\mu({n})", f"μ({n})")
        res.add(T("Résultat"), item(latex=rf"\mu({n}) = {v}", text=f"μ({n}) = {v}"), primary=True)
        res.add(T("Décomposition en facteurs premiers"), item(latex=r" \cdot ".join(f"{p}^{{{e}}}" if e > 1 else str(p)
                                                                                     for p, e in fac.items()) or "1",
                                                              text=" · ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in fac.items()) or "1"))
        res.add(T("Règle"), note(T("μ(n) = 0 si n a un facteur carré ; sinon μ(n) = (−1)^k, où k est le nombre de facteurs premiers.")))
        return True
    # next / previous prime
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+)?premier\s+(suivant|pr[eé]c[eé]dant|apr[eè]s|avant)\s+(.+)$", low)
         or re.match(r"^(?:le\s+)?(?:plus\s+petit\s+nombre\s+premier\s+(sup[eé]rieur)\s+[aà]|plus\s+grand\s+nombre\s+premier\s+"
                     r"(inf[eé]rieur)\s+[aà])\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?(next|previous)\s+prime\s+(?:after|before|number\s+after|number\s+before)?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?prime\s+(after|before)\s+(.+)$", low))
    if m:
        groups = [g for g in m.groups() if g]
        word, arg = groups[0], groups[-1]
        n = _bounded_int(arg, 0, 10**30)
        nxt = word.startswith(("suiv", "apr", "sup", "next", "after"))
        if not nxt and n <= 2:
            raise ParseError(T("Aucun nombre premier avant 2."))
        p = sp.nextprime(n) if nxt else sp.prevprime(n)
        res.interpretation(rf"\text{{{T('nombre premier suivant') if nxt else T('nombre premier précédent')}}}\ {n}",
                           f"{T('nombre premier suivant') if nxt else T('nombre premier précédent')} {n}")
        res.add(T("Résultat"), item(sp.Integer(p)), primary=True)
        res.add(T("Écart"), item(latex=f"|{p} - {n}| = {abs(p - n)}", text=str(abs(p - n))))
        return True
    # prime counting
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de|combien\s+(?:de|y\s+a-t-il\s+de))\s+nombres\s+premiers\s+(?:inf[eé]rieurs?\s+(?:ou\s+[eé]gaux\s+)?"
                  r"[aà]|jusqu'[aà]|plus\s+petits\s+que|entre\s+1\s+et|<=?|≤)\s*(.+?)\s*\??$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of|how\s+many)\s+primes?\s+(?:numbers\s+)?(?:are\s+there\s+)?(?:below|under|up\s+to|less\s+than|"
                     r"<=?|≤)\s*(.+?)\s*\??$", low)
         or re.match(r"^(?:prime\s*pi|primepi|π)\s*\(\s*(.+)\s*\)$", low))
    if m:
        N = _bounded_int(m.group(1), 0, 10**10)
        v = sp.primepi(N)
        res.interpretation(rf"\pi({N})", f"π({N})")
        res.add(T("Résultat"), item(latex=rf"\pi({N}) = {v}", text=f"π({N}) = {v}"), primary=True)
        if N >= 10:
            approx = N / math.log(N)
            res.add(T("Théorème des nombres premiers"), item(latex=rf"\frac{{N}}{{\ln N}} \approx {approx:.1f},\quad "
                                                               rf"\operatorname{{li}}(N) \approx {float(sp.li(N)):.1f}",
                                                         text=f"N/ln N ≈ {approx:.1f}, li(N) ≈ {float(sp.li(N)):.1f}"))
        if N <= 200:
            ps = list(sp.primerange(2, N + 1))
            res.add(T("Liste"), item(latex=", ".join(map(str, ps)), text=", ".join(map(str, ps))))
        return True
    # Pythagorean triples
    m = (re.match(r"^(?:les\s+)?triplets?\s+pythagoriciens?(?:\s+(primitifs?))?(?:\s+(?:jusqu'[aà]|avec\s+c\s*(?:<=?|≤)|inf[eé]rieurs?\s+[aà]|<=?|≤)\s*(.+))?$", low)
         or re.match(r"^(?:the\s+)?(primitive\s+)?pythagorean\s+triples?(?:\s+(?:up\s+to|below|under|with\s+c\s*(?:<=?|≤)|<=?|≤)\s*(.+))?$", low))
    if m:
        N = _bounded_int(m.group(2), 5, 2000) if m.group(2) else 50
        prim_only = bool(m.group(1))
        out = []
        for c in range(5, N + 1):
            for a in range(3, c):
                b2 = c * c - a * a
                b = math.isqrt(b2)
                if b < a:
                    break
                if b * b == b2:
                    prim = math.gcd(a, math.gcd(b, c)) == 1
                    if prim or not prim_only:
                        out.append((a, b, c, prim))
        res.interpretation(rf"a^2 + b^2 = c^2,\quad c \leq {N}", f"a² + b² = c², c ≤ {N}")
        res.add(T("Triplets"), [item(latex=f"({a}, {b}, {c})", text=f"({a}, {b}, {c})",
                                     caption=T("primitif") if prim else None) for a, b, c, prim in out[:60]] or note(T("Aucun.")),
                primary=True)
        if len(out) > 60:
            res.add(T("Remarque"), note(T("… %(n)s triplets en tout.", n=len(out))))
        res.add(T("Formule d'Euclide"), item(latex=r"a = m^2 - n^2,\quad b = 2mn,\quad c = m^2 + n^2",
                                             text="a = m² − n², b = 2mn, c = m² + n²"))
        return True
    # sum of two squares
    m = (re.match(r"^(?:[eé]crire\s+|d[eé]composer\s+)?(\d+)\s+(?:comme|en)\s+(?:une\s+)?somme\s+de\s+deux\s+carr[eé]s$", low)
         or re.match(r"^(?:write\s+)?(\d+)\s+as\s+(?:a\s+)?sum\s+of\s+two\s+squares$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 10**12)
        reps = []
        a = 0
        while 2 * a * a <= n:
            b2 = n - a * a
            b = math.isqrt(b2)
            if b * b == b2:
                reps.append((a, b))
            a += 1
            if a > 10**6:
                break
        res.interpretation(rf"{n} = a^2 + b^2", f"{n} = a² + b²")
        res.add(T("Écritures"), [item(latex=rf"{n} = {a}^2 + {b}^2", text=f"{n} = {a}² + {b}²") for a, b in reps]
                or note(T("%(n)s ne s'écrit pas comme somme de deux carrés.", n=n)), primary=True)
        fac = sp.factorint(n) if n else {}
        res.add(T("Théorème des deux carrés"), note(T("Un entier est somme de deux carrés si et seulement si chaque facteur premier "
                                                      "de la forme 4k + 3 y apparaît avec un exposant pair.")))
        if fac:
            res.add(T("Décomposition en facteurs premiers"), item(latex=r" \cdot ".join(f"{p}^{{{e}}}" if e > 1 else str(p)
                                                                                         for p, e in fac.items()),
                                                                  text=" · ".join(f"{p}^{e}" if e > 1 else str(p) for p, e in fac.items())))
        return True
    # Goldbach
    m = (re.match(r"^(?:[eé]crire\s+|d[eé]composer\s+)?(\d+)\s+(?:comme|en)\s+(?:une\s+)?somme\s+de\s+deux\s+(?:nombres\s+)?premiers$", low)
         or re.match(r"^(?:conjecture\s+de\s+)?goldbach\s+(?:pour\s+)?(\d+)$", low)
         or re.match(r"^(?:write\s+)?(\d+)\s+as\s+(?:a\s+)?sum\s+of\s+two\s+primes$", low)
         or re.match(r"^goldbach(?:'s)?\s+(?:conjecture\s+)?(?:for\s+)?(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 4, 10**9)
        pairs = [(p, n - p) for p in sp.primerange(2, n // 2 + 1) if sp.isprime(n - p)]
        res.interpretation(rf"{n} = p + q", f"{n} = p + q")
        if not pairs:
            res.add(T("Résultat"), note(T("%(n)s n'est pas somme de deux nombres premiers.", n=n)), primary=True)
        else:
            res.add(T("Sommes de deux nombres premiers"), [item(latex=f"{n} = {p} + {q}", text=f"{n} = {p} + {q}") for p, q in pairs[:30]], primary=True)
            res.add(T("Nombre de décompositions"), item(sp.Integer(len(pairs))))
        if n % 2 == 0:
            res.add(T("Conjecture de Goldbach"), note(T("Tout entier pair supérieur à 2 serait somme de deux nombres premiers "
                                                        "(vérifié jusqu'à 4 × 10^18, non démontré).")))
        return True
    # Armstrong (narcissistic) numbers
    m = (re.match(r"^(\d+)\s+est[- ]il\s+(?:un\s+)?nombre\s+(?:d'armstrong|narcissique)\s*\??$", low)
         or re.match(r"^nombre\s+(?:d'armstrong|narcissique)\s+(\d+)$", low)
         or re.match(r"^is\s+(\d+)\s+(?:an?\s+)?(?:armstrong|narcissistic)\s+number\s*\??$", low)
         or re.match(r"^(?:armstrong|narcissistic)\s+number\s+(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 0, 10**30)
        ds = str(n)
        k = len(ds)
        total = sum(int(d) ** k for d in ds)
        res.interpretation(str(n), str(n))
        res.add(T("Résultat"), note(T("Oui : %(n)s est un nombre d'Armstrong.", n=n) if total == n else
                                    T("Non : %(n)s n'est pas un nombre d'Armstrong.", n=n)), primary=True)
        res.add(T("Calcul"), item(latex=" + ".join(f"{d}^{{{k}}}" for d in ds) + f" = {total}",
                                  text=" + ".join(f"{d}^{k}" for d in ds) + f" = {total}"))
        res.add(T("Définition"), note(T("Un nombre à k chiffres est un nombre d'Armstrong s'il est égal à la somme des puissances "
                                        "k-ièmes de ses chiffres.")))
        return True
    # trailing zeros of n!
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+z[eé]ros\s+(?:[aà]\s+la\s+fin\s+de|terminant|de)\s+(.+?)\s*$", low)
         or re.match(r"^combien\s+de\s+z[eé]ros\s+(?:[aà]\s+la\s+fin\s+de|termine(?:nt)?|terminent)\s+(.+?)\s*\??$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?trailing\s+zeros\s+(?:of|in)\s+(.+?)\s*$", low))
    if m:
        arg = m.group(1).strip()
        mf = re.match(r"^(\d+)\s*!$|^(?:factorielle\s+(?:de\s+)?|factorial\s+(?:of\s+)?)(\d+)$", arg)
        if mf:
            n = _bounded_int(mf.group(1) or mf.group(2), 0, 10**15)
            terms, p = [], 5
            while p <= n:
                terms.append((p, n // p))
                p *= 5
            z = sum(v for _, v in terms)
            res.interpretation(rf"{n}!", f"{n}!")
            res.add(T("Résultat"), item(sp.Integer(z)), primary=True)
            res.add(T("Formule de Legendre"), item(
                latex=" + ".join(rf"\left\lfloor \frac{{{n}}}{{{p}}} \right\rfloor" for p, _ in terms) +
                (" = " + " + ".join(str(v) for _, v in terms) if terms else "") + f" = {z}" if terms else "0",
                text=" + ".join(f"⌊{n}/{p}⌋" for p, _ in terms) + f" = {z}"))
            res.add(T("Explication"), note(T("Chaque zéro final vient d'un facteur 10 = 2 × 5 ; les facteurs 5 sont les moins "
                                             "nombreux, on les compte.")))
            return True
        v = parse_math(arg)
        if getattr(v, "is_Integer", False):
            s_ = str(abs(int(v)))
            z = len(s_) - len(s_.rstrip("0"))
            res.interpretation(tex(parse_display(arg)), arg)
            res.add(T("Résultat"), item(sp.Integer(z)), primary=True)
            return True
        return False
    return False


def handle_counting_extras(q, res):
    low = q.lower().replace("’", "'").strip()
    # lattice paths
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+chemins\s+(?:monotones\s+)?(?:dans|sur)\s+(?:une\s+)?(?:grille|quadrillage)\s+(?:de\s+)?(\d+)\s*[x×*]\s*(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?(?:lattice\s+|monotone\s+)?paths\s+(?:in|on|through)\s+(?:an?\s+)?(\d+)\s*[x×*]\s*(\d+)\s+grid$", low))
    if m:
        a, b = _bounded_int(m.group(1), 0, 2000), _bounded_int(m.group(2), 0, 2000)
        v = sp.binomial(a + b, a)
        res.interpretation(rf"\binom{{{a} + {b}}}{{{a}}}", f"C({a + b}, {a})")
        res.add(T("Résultat"), item(latex=rf"\binom{{{a + b}}}{{{a}}} = {v}", text=f"C({a + b}, {a}) = {v}"), primary=True)
        res.add(T("Explication"), note(T("Un chemin du coin inférieur gauche au coin supérieur droit, en avançant seulement vers "
                                         "la droite ou vers le haut, compte %(a)s pas horizontaux et %(b)s pas verticaux : on "
                                         "choisit la position des pas horizontaux.", a=a, b=b)))
        return True
    # number of subsets of a set, cartesian product
    m = (re.match(r"^(?:le\s+)?nombre\s+(?:de\s+sous[- ]ensembles|de\s+parties)\s+(?:de|d'un\s+ensemble\s+[aà])\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+subsets\s+of\s+(.+)$", low))
    if m:
        arg = m.group(1).strip()
        mm = re.match(r"^\{(.*)\}$", arg)
        if mm:
            elems = [e.strip() for e in mm.group(1).split(",") if e.strip()]
            n = len(set(elems))
        else:
            mn = re.match(r"^(\d+)\s*(?:[eé]l[eé]ments|elements)?$", arg)
            if not mn:
                return False
            n = int(mn.group(1))
        if n > 10000:
            raise ParseError(T("Nombre trop grand."))
        res.interpretation(rf"\left|\mathcal{{P}}(E)\right| = 2^{{{n}}}", f"2^{n}")
        res.add(T("Résultat"), item(latex=rf"2^{{{n}}} = {2**n}", text=f"2^{n} = {2**n}"), primary=True)
        res.add(T("Explication"), note(T("Chaque élément est dans la partie ou n'y est pas : 2 choix par élément.")))
        return True
    m = (re.match(r"^(?:le\s+)?produit\s+cart[eé]sien\s+(?:de\s+)?\{(.*?)\}\s+(?:et|par|×|x)\s+\{(.*?)\}$", low)
         or re.match(r"^(?:the\s+)?cartesian\s+product\s+(?:of\s+)?\{(.*?)\}\s+(?:and|×|x)\s+\{(.*?)\}$", low)
         or re.match(r"^\{(.*?)\}\s*(?:×|\*)\s*\{(.*?)\}$", low))
    if m:
        A = [e.strip() for e in q[q.index("{") + 1:q.index("}")].split(",") if e.strip()]
        rest = q[q.index("}") + 1:]
        B = [e.strip() for e in rest[rest.index("{") + 1:rest.index("}")].split(",") if e.strip()]
        if len(A) * len(B) > 400:
            raise ParseError(T("Ensemble trop grand."))
        res.interpretation(r"\{" + ", ".join(A) + r"\} \times \{" + ", ".join(B) + r"\}", "{" + ", ".join(A) + "} × {" + ", ".join(B) + "}")
        pairs = [f"({a}, {b})" for a in A for b in B]
        res.add(T("Résultat"), item(latex=r"\{" + ", ".join(pairs) + r"\}", text="{" + ", ".join(pairs) + "}"), primary=True)
        res.add(T("Cardinal"), item(latex=f"{len(A)} \\times {len(B)} = {len(pairs)}", text=f"{len(A)} × {len(B)} = {len(pairs)}"))
        return True
    # multiplication table
    m = (re.match(r"^(?:la\s+)?table\s+(?:de\s+multiplication\s+)?(?:de|du)\s+(-?\d+)$", low)
         or re.match(r"^(?:la\s+)?table\s+de\s+multiplication\s+(-?\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:multiplication\s+table|times\s+table)\s+(?:of|for)\s+(-?\d+)$", low)
         or re.match(r"^(?:the\s+)?(-?\d+)\s+times\s+table$", low))
    if m:
        n = _bounded_int(m.group(1).lstrip("-"), 0, 10**6) * (-1 if m.group(1).startswith("-") else 1)
        res.interpretation(rf"{n} \times k,\quad k = 1, \ldots, 10", f"{n} × k")
        res.add(T("Table de %(n)s", n=n), [item(latex=rf"{n} \times {k} = {n * k}", text=f"{n} × {k} = {n * k}") for k in range(1, 11)],
                primary=True)
        return True
    # permutations: cycle notation, one-line notation
    m = (re.match(r"^(?:la\s+)?permutation\s+((?:\(\s*\d+(?:[\s,]+\d+)*\s*\)\s*)+)$", low)
         or re.match(r"^(?:the\s+)?permutation\s+((?:\(\s*\d+(?:[\s,]+\d+)*\s*\)\s*)+)$", low)
         or re.match(r"^((?:\(\s*\d+(?:\s+\d+)+\s*\)\s*){2,})$", low))
    mo = (re.match(r"^(?:la\s+)?(signature|cycles|ordre|inverse|d[eé]composition\s+en\s+cycles)\s+(?:de\s+)?(?:la\s+)?permutation\s+\[(.+)\]$", low)
          or re.match(r"^(?:the\s+)?(sign|signature|cycles|order|inverse|cycle\s+decomposition)\s+(?:of\s+)?(?:the\s+)?permutation\s+\[(.+)\]$", low)
          or re.match(r"^()(?:la\s+|the\s+)?permutation\s+\[(.+)\]$", low))
    if m or mo:
        from sympy.combinatorics import Permutation
        if m:
            cycles = [[int(v) for v in re.split(r"[\s,]+", c.strip())] for c in re.findall(r"\(([^()]*)\)", m.group(1))]
            if any(len(set(c)) != len(c) for c in cycles):
                raise ParseError(T("Un cycle ne peut pas répéter un élément."))
            n = max(max(c) for c in cycles)
            if n > 60:
                raise ParseError(T("Permutation trop grande."))
            # σ = c1 ∘ c2 ∘ … (the right-most cycle acts first); SymPy's p*q applies p first
            P = Permutation(n)
            for c in reversed(cycles):
                P = P * Permutation([c], size=n + 1)
            want = None
            shown = "".join("(" + " ".join(map(str, c)) + ")" for c in cycles)
        else:
            want = mo.group(1)
            vals = [int(v) for v in re.split(r"[\s,;]+", mo.group(2).strip()) if v]
            n = len(vals)
            if sorted(vals) != list(range(1, n + 1)) or n > 60:
                raise ParseError(T("Une permutation de 1, 2, …, n est attendue, par ex. [3, 1, 2]."))
            P = Permutation([0] + vals)
            shown = "[" + ", ".join(map(str, vals)) + "]"
        res.interpretation(r"\sigma = " + shown, "σ = " + shown)
        image = [P(i) for i in range(1, n + 1)]
        cyc = [c for c in P.cyclic_form]
        cyc_tex = "".join("(" + r"\ ".join(map(str, c)) + ")" for c in cyc) or r"\mathrm{id}"
        cyc_txt = "".join("(" + " ".join(map(str, c)) + ")" for c in cyc) or "id"
        sign = P.signature()
        two_line = (r"\begin{pmatrix} " + " & ".join(map(str, range(1, n + 1))) + r" \\ " + " & ".join(map(str, image))
                    + r" \end{pmatrix}")
        main = {"signature": "sign", "sign": "sign", "cycles": "cycles", "ordre": "order", "order": "order",
                "inverse": "inverse"}.get((want or "").split()[0] if want else "", "cycles")
        rows = {
            "cycles": (T("Décomposition en cycles disjoints"), item(latex=cyc_tex, text=cyc_txt)),
            "sign": (T("Signature"), item(latex=rf"\varepsilon(\sigma) = {sign}", text=f"ε(σ) = {sign}",
                                         caption=T("permutation paire") if sign == 1 else T("permutation impaire"))),
            "order": (T("Ordre"), item(latex=rf"{P.order()}", text=str(P.order()),
                                       caption=T("ppcm des longueurs des cycles"))),
            "inverse": (T("Inverse"), item(latex="[" + ", ".join(str((~P)(i)) for i in range(1, n + 1)) + "]",
                                           text="[" + ", ".join(str((~P)(i)) for i in range(1, n + 1)) + "]")),
        }
        res.add(rows[main][0], rows[main][1], primary=True)
        res.add(T("Notation à deux lignes"), item(latex=two_line, text="[" + ", ".join(map(str, image)) + "]"))
        for k in ("cycles", "sign", "order", "inverse"):
            if k != main:
                res.add(rows[k][0], rows[k][1])
        inv = P.inversions()
        res.add(T("Nombre d'inversions"), item(latex=str(inv), text=str(inv), caption=T("la signature vaut (−1)^inversions")))
        if m and len(cycles) > 1:
            res.add(T("Convention"), note(T("Les cycles sont composés de droite à gauche (le cycle de droite s'applique en premier).")))
        return True
    # complete graph
    m = (re.match(r"^(?:le\s+)?graphe\s+complet\s+(?:[aà]\s+)?(?:k\s*_?\s*)?(\d+)(?:\s+sommets)?$", low)
         or re.match(r"^(?:the\s+)?complete\s+graph\s+(?:on\s+|with\s+)?(?:k\s*_?\s*)?(\d+)(?:\s+vertices)?$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**6)
        res.interpretation(rf"K_{{{n}}}", f"K_{n}")
        res.add(T("Propriétés"), [item(latex=rf"\text{{{T('sommets')}}} = {n}", text=f"{T('sommets')} = {n}"),
                                  item(latex=rf"\text{{{T('arêtes')}}} = \binom{{{n}}}{{2}} = {n * (n - 1) // 2}",
                                       text=f"{T('arêtes')} = {n * (n - 1) // 2}"),
                                  item(latex=rf"\text{{{T('degré de chaque sommet')}}} = {n - 1}", text=f"{T('degré de chaque sommet')} = {n - 1}"),
                                  item(latex=rf"\chi(K_{{{n}}}) = {n}", text=f"χ = {n}", caption=T("nombre chromatique"))],
                primary=True)
        if 3 <= n <= 12:
            pts = [(round(math.cos(2 * math.pi * k / n + math.pi / 2), 6), round(math.sin(2 * math.pi * k / n + math.pi / 2), 6))
                   for k in range(n)]
            xs, ys = [], []
            for i in range(n):
                for j in range(i + 1, n):
                    xs += [pts[i][0], pts[j][0], None]
                    ys += [pts[i][1], pts[j][1], None]
            res.add(T("Dessin"), {"type": "curve", "xlabel": "", "ylabel": "", "tlabel": "", "xrange": [-1.3, 1.3], "yrange": [-1.3, 1.3],
                                  "curves": [{"label": "", "t": list(range(len(xs))), "x": xs, "y": ys}],
                                  "points": [{"x": a, "y": b, "label": str(k + 1)} for k, (a, b) in enumerate(pts)],
                                  "aria": T("Graphe complet à %(n)s sommets", n=n)})
        res.add(T("Autres propriétés"), note(T("K_n est planaire si et seulement si n ≤ 4 ; il possède un cycle eulérien si et "
                                               "seulement si n est impair ; (n − 1)!/2 cycles hamiltoniens pour n ≥ 3.")))
        return True
    return False


# ================================================================== round 7: algebra and linear algebra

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
        from .steps.inequality import _sign_table
        tree = []
        pos = _sign_table(f, ">", x, tree)
        neg = sp.solveset(f < 0, x, S.Reals)
        zeros = sp.solveset(sp.Eq(f, 0), x, S.Reals)
        table = next((s_.latex for s_ in tree if s_.latex and "array" in s_.latex), None)
        res.interpretation(tex(parse_display(text)), text)
        if table:
            res.add(T("Tableau de signes"), item(latex=table, text=txt(f)), primary=True)
        res.add(T("Positif sur"), item(latex=tex(pos), text=txt(pos)), primary=not table)
        res.add(T("Négatif sur"), item(latex=tex(neg), text=txt(neg)))
        if zeros != S.EmptySet:
            res.add(T("S'annule en"), item(latex=tex(zeros), text=txt(zeros)))
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(tex(f), f)]), budget=4)
        return True
    return False


def handle_linear_algebra_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # « trace de A^2 avec A = [[1,2],[3,4]] »: substitute capital-letter matrices, then answer the rewritten query
    m = re.match(r"^(.+?)\s*,?\s+(?:avec|o[uù]|pour|with|where|for)\s+((?:[A-Z]\s*=\s*\[\[.+?\]\]\s*(?:,|\s+et\s+|\s+and\s+)?\s*)+)$", q)
    if m:
        body, defs = m.group(1), m.group(2)
        pairs = re.findall(r"([A-Z])\s*=\s*(\[\[.*?\]\])", defs)
        if pairs:
            for name, val in pairs:
                body = re.sub(rf"(?<![A-Za-z]){name}(?![A-Za-z])", f"({val})", body)
            for h in HANDLERS:
                if h is not handle_linear_algebra_more and h(body, res):
                    return True
            return False
    # FR « équation de la droite de régression des points … », « coefficient de corrélation de … »
    m = re.match(r"^(?:l'\s*)?[eé]quation\s+de\s+la\s+(droite\s+de\s+r[eé]gression.+)$", low)
    if m:
        return handle_regression(m.group(1), res)
    m = (re.match(r"^(?:le\s+)?coefficient\s+de\s+corr[eé]lation\s+(?:lin[eé]aire\s+)?(?:de\s+|des\s+points\s+|entre\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:pearson\s+)?correlation(?:\s+coefficient)?\s+(?:of|between|for)\s+(?:the\s+points\s+)?(.+)$", q, re.I))
    if m:
        pts = [_point(p.strip(), 2) for p in split_top(m.group(1), (",", ";"))]
        if not pts or any(p is None for p in pts) or len(pts) < 3:
            return False
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        mx, my = sum(xs, S.Zero) / n, sum(ys, S.Zero) / n
        sxy = sum(((a - mx) * (b - my) for a, b in zip(xs, ys)), S.Zero)
        sxx = sum(((a - mx) ** 2 for a in xs), S.Zero)
        syy = sum(((b - my) ** 2 for b in ys), S.Zero)
        if sxx == 0 or syy == 0:
            raise ParseError(T("Les valeurs ne doivent pas être toutes égales."))
        r = sp.nsimplify(sxy / sp.sqrt(sxx * syy))
        res.interpretation(", ".join(f"({tex(a)}, {tex(b)})" for a, b in pts), m.group(1))
        res.add(T("Coefficient de corrélation"), eq_item(Symbol("r"), r), primary=True)
        res.add(T("Coefficient de détermination"), eq_item(Symbol("r^2"), sp.nsimplify(r**2)))
        res.add(T("Covariance"), eq_item(Symbol("cov"), sp.nsimplify(sxy / n), caption=T("population")))
        strength = abs(float(r))
        res.add(T("Signification"), note(T("Corrélation forte.") if strength >= 0.8 else
                                          T("Corrélation modérée.") if strength >= 0.5 else T("Corrélation faible.")))
        res.pod(T("Nuage de points"), lambda: _dots([float(a) for a in xs], [float(b) for b in ys], "y", T("Nuage de points"), xlabel="x"),
                budget=4)
        return True
    # distance from a point to a plane (3D) or to a line (2D)
    m = (re.match(r"^(?:la\s+)?distance\s+(?:du\s+point\s+|de\s+)?(\(.+?\))\s+(?:au\s+plan|[aà]\s+la\s+droite|au\s+plan\s+d'[eé]quation|"
                  r"[aà]\s+la\s+droite\s+d'[eé]quation)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?distance\s+(?:from|between)\s+(?:the\s+point\s+)?(\(.+?\))\s+(?:to|and)\s+(?:the\s+)?(?:plane|line)\s+(.+)$", q, re.I))
    if m:
        rel = split_relation(m.group(2))
        if not rel or rel[1] not in ("=", "=="):
            return False
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
        V = [v for v in (Symbol("x"), Symbol("y"), Symbol("z")) if v in e.free_symbols]
        dim = 3 if Symbol("z") in e.free_symbols else 2
        P = _point(m.group(1), dim)
        if P is None or not e.is_polynomial(*V) or sp.Poly(e, *V).total_degree() != 1:
            return False
        names = [Symbol("x"), Symbol("y"), Symbol("z")][:dim]
        coeffs = [e.coeff(v) for v in names]
        c0 = e.subs({v: 0 for v in names})
        num = sp.Abs(sum((a * p for a, p in zip(coeffs, P)), S.Zero) + c0)
        den = sp.sqrt(sum(a**2 for a in coeffs))
        d = sp.nsimplify(sp.simplify(num / den))
        res.interpretation(rf"d\left({tex(sp.Tuple(*P))},\ {tex(e)} = 0\right)", f"d({m.group(1)}, {txt(e)} = 0)")
        res.add(T("Distance"), eq_item(Symbol("d"), d), primary=True)
        abc = "a x_0 + b y_0 + c z_0 + d" if dim == 3 else "a x_0 + b y_0 + c"
        res.add(T("Formule"), item(latex=rf"d = \frac{{|{abc}|}}{{\sqrt{{a^2 + b^2{' + c^2' if dim == 3 else ''}}}}} = "
                                         rf"\frac{{{tex(num)}}}{{{tex(den)}}}",
                                   text=f"d = |{abc}| / √(a² + b²{' + c²' if dim == 3 else ''})"))
        t_ = (sum((a * p for a, p in zip(coeffs, P)), S.Zero) + c0) / (den**2)
        H = [sp.nsimplify(p - a * t_) for a, p in zip(coeffs, P)]
        res.add(T("Projeté orthogonal"), item(latex=tex(sp.Tuple(*H)), text=str(tuple(H))))
        return True
    # matrices: norms, condition number, Kronecker, positive definite, Cholesky, pseudo-inverse
    m = (re.match(r"^(?:la\s+)?(normes?|conditionnement|pseudo[- ]?inverse|d[eé]composition\s+de\s+cholesky|cholesky)\s+(?:de\s+(?:la\s+matrice\s+)?)?(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(?:the\s+)?(norms?|condition\s+number|pseudo[- ]?inverse|moore[- ]penrose\s+inverse|cholesky(?:\s+decomposition)?)\s+(?:of\s+(?:the\s+matrix\s+)?)?(\[\[.+\]\])$", q, re.I))
    if m:
        kind = m.group(1).lower()
        M = parse_math(m.group(2))
        if not isinstance(M, sp.MatrixBase):
            return False
        res.interpretation(tex(M), m.group(2))
        if kind.startswith("norm"):
            fro = sp.sqrt(sum(sp.Abs(v) ** 2 for v in M))
            one = max(sum(sp.Abs(M[i, j]) for i in range(M.rows)) for j in range(M.cols))
            inf = max(sum(sp.Abs(M[i, j]) for j in range(M.cols)) for i in range(M.rows))
            ev = (M.H * M).eigenvals()
            two = sp.sqrt(max(ev, key=lambda v: sp.N(v)))
            res.add(T("Normes"), [eq_item(Symbol("‖A‖_F"), sp.simplify(fro), caption=T("norme de Frobenius")),
                                   eq_item(Symbol("‖A‖_2"), sp.simplify(two), caption=T("norme spectrale (plus grande valeur singulière)")),
                                   eq_item(Symbol("‖A‖_1"), one, caption=T("max des sommes des colonnes")),
                                   eq_item(Symbol("‖A‖_∞"), inf, caption=T("max des sommes des lignes"))], primary=True)
            return True
        if kind.startswith(("conditionnement", "condition")):
            if M.rows != M.cols or M.det() == 0:
                res.add(T("Conditionnement"), note(T("La matrice n'est pas inversible : conditionnement infini.")), primary=True)
                return True
            lams = list((M.H * M).eigenvals())
            k2 = sp.simplify(sp.sqrt(sp.radsimp(max(lams, key=lambda v: sp.N(v)) / min(lams, key=lambda v: sp.N(v)))))
            Mi = M.inv()
            norm1 = lambda A: max(sum(sp.Abs(A[i, j]) for i in range(A.rows)) for j in range(A.cols))
            norminf = lambda A: max(sum(sp.Abs(A[i, j]) for j in range(A.cols)) for i in range(A.rows))
            res.add(T("Conditionnement"), [eq_item(Symbol("κ_2"), k2, caption=T("σ_max / σ_min")),
                                           eq_item(Symbol("κ_1"), sp.nsimplify(norm1(M) * norm1(Mi))),
                                           eq_item(Symbol("κ_∞"), sp.nsimplify(norminf(M) * norminf(Mi)))], primary=True)
            res.add(T("Signification"), note(T("Plus le conditionnement est grand, plus la résolution de A X = B est sensible aux erreurs "
                                                "sur les données.")))
            return True
        if "inverse" in kind:
            Pm = sp.simplify(M.pinv())
            res.add(T("Pseudo-inverse de Moore-Penrose"), item(Pm), primary=True)
            res.add(T("Propriétés"), note(T("A A⁺ A = A et A⁺ A A⁺ = A⁺ ; si A est inversible, A⁺ = A⁻¹.")))
            return True
        if M.rows != M.cols or not M.is_symmetric():
            res.add(T("Décomposition de Cholesky"), note(T("La décomposition de Cholesky demande une matrice symétrique définie positive.")),
                    primary=True)
            return True
        if not all(sp.N(v) > 0 for v in M.eigenvals()):
            res.add(T("Décomposition de Cholesky"), note(T("La matrice n'est pas définie positive : pas de décomposition de Cholesky.")),
                    primary=True)
            return True
        Lc = M.cholesky()
        res.add(T("Décomposition de Cholesky"), item(latex=rf"L = {tex(Lc)},\quad A = L L^T", text=txt(Lc)), primary=True)
        res.add(T("Vérification"), item(latex=rf"L L^T = {tex(sp.simplify(Lc * Lc.T))}", text=txt(sp.simplify(Lc * Lc.T))))
        return True
    m = (re.match(r"^(?:le\s+)?produit\s+(?:de\s+)?kronecker\s+(?:de\s+)?(\[\[.+?\]\])\s+(?:et|par)\s+(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(?:the\s+)?kronecker\s+product\s+(?:of\s+)?(\[\[.+?\]\])\s+(?:and|with)\s+(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(\[\[.+?\]\])\s*⊗\s*(\[\[.+\]\])$", q))
    if m:
        A, B = parse_math(m.group(1)), parse_math(m.group(2))
        if not (isinstance(A, sp.MatrixBase) and isinstance(B, sp.MatrixBase)):
            return False
        from sympy.physics.quantum import TensorProduct
        K = sp.Matrix(TensorProduct(A, B))
        res.interpretation(rf"{tex(A)} \otimes {tex(B)}", f"{m.group(1)} ⊗ {m.group(2)}")
        res.add(T("Produit de Kronecker"), item(K), primary=True)
        res.add(T("Dimensions"), note(f"{K.rows} × {K.cols}"))
        return True
    # (symmetric, orthogonal…: the matrix-property questions of handle_matrix_extras, with all the matrix pods)
    m = (re.match(r"^(\[\[.+\]\])\s+est[- ]elle\s+(d[eé]finie\s+positive|d[eé]finie\s+n[eé]gative|positive|semi[- ]d[eé]finie\s+positive)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+matrice\s+)?(\[\[.+\]\])\s+est[- ]elle\s+(d[eé]finie\s+positive)\s*\??$", q, re.I)
         or re.match(r"^is\s+(?:the\s+matrix\s+)?(\[\[.+\]\])\s+(positive\s+definite|negative\s+definite|positive\s+semi[- ]?definite)\s*\??$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        what = m.group(2).lower()
        if not isinstance(M, sp.MatrixBase) or M.rows != M.cols:
            raise ParseError(T("Une matrice carrée est attendue."))
        res.interpretation(tex(M), m.group(1))
        if not M.is_symmetric():
            res.add(T("Résultat"), note(T("La matrice n'est pas symétrique : la question porte sur sa partie symétrique (A + A^T)/2.")),
                    primary=True)
            M = (M + M.T) / 2
        evs = M.eigenvals()
        vals = [sp.N(v) for v in evs]
        semi = "semi" in what
        neg_def = ("négative" in what or "negative" in what or "negative" in what.replace("é", "e")) and not semi
        if neg_def:
            ok = all(v < 0 for v in vals)
        elif semi:
            ok = all(v >= -1e-12 for v in vals)
        else:
            ok = all(v > 0 for v in vals)
        res.add(T("Résultat"), note(T("Oui.") if ok else T("Non.")), primary=True)
        res.add(T("Valeurs propres"), [item(latex=rf"\lambda = {tex(v)}", text=f"λ = {txt(v)}") for v in evs])
        minors = [sp.simplify(M[:k, :k].det()) for k in range(1, M.rows + 1)]
        res.add(T("Mineurs principaux dominants"), item(latex=r",\ ".join(rf"\Delta_{{{k}}} = {tex(d)}" for k, d in enumerate(minors, 1)),
                                                        text=", ".join(f"Δ{k} = {txt(d)}" for k, d in enumerate(minors, 1)),
                                                        caption=T("critère de Sylvester : tous > 0 ⇔ définie positive")))
        return True
    # quadratic forms
    m = (re.match(r"^(?:la\s+)?(signature|matrice|nature|r[eé]duction(?:\s+de\s+gauss)?)?\s*(?:de\s+la\s+)?forme\s+quadratique\s+(?:q\s*\(.*?\)\s*=\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(signature|matrix|nature)?\s*(?:of\s+the\s+)?quadratic\s+form\s+(?:q\s*\(.*?\)\s*=\s*)?(.+)$", q, re.I))
    if m:
        qf = _quadratic_form(m.group(2))
        if qf is None:
            raise ParseError(T("Une forme quadratique est attendue, par ex. x^2 + 2xy + 3y^2."))
        Q, V, e = qf
        kind = (m.group(1) or "matrice").lower()
        primary = "signature" if kind.startswith("sign") else "nature" if kind.startswith("nat") else "matrix"
        res.interpretation(tex(e), txt(e))
        _quadratic_form_pods(Q, V, e, res, primary)
        return True
    return False


# ================================================================== round 7: analysis, numerical methods, optimisation problems

def _real_eval(f, x, v):
    return float(sp.N(f.subs(x, v), 17))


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
        if len(fs) > 1:
            raise ParseError(T("Une suite de la variable n est attendue."))
        if fs:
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
        mh = re.search(r"\bh\s*=\s*([0-9.,/]+)", body)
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


# ================================================================== round 7: statistics, linear programming, everyday

_POKER = [
    ("royal", lambda: T("Quinte flush royale"), 4, r"quinte\s+flush\s+royale|royal\s+flush"),
    ("straight_flush", lambda: T("Quinte flush"), 36, r"quinte\s+flush|straight\s+flush"),
    ("four", lambda: T("Carré"), 624, r"carr[eé]|four\s+of\s+a\s+kind|quads"),
    ("full", lambda: T("Full"), 3744, r"full(?:\s+house)?|main\s+pleine"),
    ("flush", lambda: T("Couleur"), 5108, r"couleur|flush"),
    ("straight", lambda: T("Quinte"), 10200, r"quinte|suite|straight"),
    ("three", lambda: T("Brelan"), 54912, r"brelan|three\s+of\s+a\s+kind|trips"),
    ("two_pair", lambda: T("Double paire"), 123552, r"double\s+paire|deux\s+paires|two\s+pairs?"),
    ("pair", lambda: T("Paire"), 1098240, r"(?:une\s+)?paire|(?:one\s+)?pair"),
    ("high", lambda: T("Carte haute (rien)"), 1302540, r"carte\s+haute|rien|high\s+card|nothing"),
]


def _floats_list(text):
    vals = [v for v in re.split(r"[,;]\s*|\s+(?:et|and)\s+|\s+", text.strip()) if v]
    out = []
    for v in vals:
        out.append(sp.nsimplify(parse_math(v.replace(",", "."))))
    return out


def handle_statistics_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # chi-square goodness of fit
    m = (re.match(r"^(?:le\s+)?test\s+(?:d'ad[eé]quation\s+)?du\s+(?:khi|chi)[- ]?(?:deux|2|²|carr[eé])\s+(?:d'ad[eé]quation\s+)?(?:avec\s+)?(?:les\s+)?"
                  r"(?:effectifs\s+)?(?:observ[eé]s?\s*:?\s*|sur\s+|de\s+|pour\s+|:\s*)?(?=[\d(\[])(.+?)(?:\s*[;,]?\s+(?:et\s+)?(?:les\s+effectifs\s+)?"
                  r"(?:attendus?|th[eé]oriques?|contre)\s*:?\s*(.+))?$", low)
         or re.match(r"^(?:the\s+)?(?:chi[- ]?squared?|χ2|χ²)\s+(?:goodness[- ]of[- ]fit\s+)?test\s+(?:with\s+|of\s+|on\s+|for\s+)?(?:observed\s*:?\s*)?"
                     r"(?=[\d(\[])(.+?)(?:\s*[;,]?\s+(?:and\s+)?(?:expected|vs\.?|versus|against)\s*:?\s*(.+))?$", low))
    if m:
        O = _floats_list(m.group(1))
        E = _floats_list(m.group(2)) if m.group(2) else [sum(O, S.Zero) / len(O)] * len(O)
        if len(O) != len(E) or len(O) < 2 or any(e <= 0 for e in E):
            raise ParseError(T("Donnez autant d'effectifs observés que d'effectifs attendus (positifs)."))
        if sum(E, S.Zero) != sum(O, S.Zero):            # proportions, or another total: scaled to the observed total
            E = [e * sum(O, S.Zero) / sum(E, S.Zero) for e in E]
        chi2 = sum(((o - e) ** 2 / e for o, e in zip(O, E)), S.Zero)
        df = len(O) - 1
        from scipy import stats as sst
        p = float(sst.chi2.sf(float(chi2), df))
        crit = float(sst.chi2.ppf(0.95, df))
        res.interpretation(rf"\chi^2 = \sum \frac{{(O_i - E_i)^2}}{{E_i}},\quad O = ({', '.join(map(tex, O))}),\ E = ({', '.join(map(tex, E))})",
                           f"χ², O = {O}, E = {E}")
        res.add(T("Statistique du khi-deux"), item(latex=rf"\chi^2 = {tex(chi2)}" + ("" if chi2.is_Integer else rf" \approx {float(chi2):.6g}"),
                                                   text=f"χ² = {txt(chi2)}" + ("" if chi2.is_Integer else f" ≈ {float(chi2):.6g}")),
                primary=True)
        res.add(T("Degrés de liberté"), item(sp.Integer(df)))
        res.add(T("p-valeur"), item(latex=f"p \\approx {p:.4g}", text=f"p ≈ {p:.4g}"))
        res.add(T("Conclusion au seuil de 5 %"), note(
            T("χ² = %(c)s > %(k)s (valeur critique) : on rejette l'hypothèse d'adéquation.", c=f"{float(chi2):.4g}", k=f"{crit:.4g}") if p < 0.05 else
            T("χ² = %(c)s ≤ %(k)s (valeur critique) : on ne rejette pas l'hypothèse d'adéquation.", c=f"{float(chi2):.4g}", k=f"{crit:.4g}")))
        return True
    # one-sample t test
    m = (re.match(r"^(?:le\s+)?test\s+(?:t|de\s+student)\s+(?:de\s+|sur\s+|pour\s+)?(.+?)\s+(?:contre|avec\s+(?:μ|mu|moyenne)\s*=|μ\s*=|mu\s*=|"
                  r"moyenne\s+(?:th[eé]orique\s+)?=?)\s*(-?[\d.,]+)$", low)
         or re.match(r"^(?:the\s+)?(?:one[- ]sample\s+)?(?:t[- ]test|student'?s?\s+t[- ]test)\s+(?:of\s+|on\s+|for\s+)?(.+?)\s+(?:against|vs\.?|versus|"
                     r"with\s+(?:μ|mu|mean)\s*=|μ\s*=|mu\s*=)\s*(-?[\d.]+)$", low))
    if m:
        xs = _floats_list(m.group(1))
        mu0 = sp.nsimplify(parse_math(m.group(2).replace(",", ".")))
        n = len(xs)
        if n < 2:
            raise ParseError(T("Au moins deux valeurs sont attendues."))
        mean = sum(xs, S.Zero) / n
        s2 = sum(((v - mean) ** 2 for v in xs), S.Zero) / (n - 1)
        if s2 == 0:
            raise ParseError(T("Les valeurs ne doivent pas être toutes égales."))
        tval = float((mean - mu0) / sp.sqrt(s2 / n))
        from scipy import stats as sst
        p = float(2 * sst.t.sf(abs(tval), n - 1))
        tc = float(sst.t.ppf(0.975, n - 1))
        half = tc * math.sqrt(float(s2) / n)
        res.interpretation(rf"H_0 : \mu = {tex(mu0)},\quad n = {n}", f"H0{colon()}μ = {mu0}, n = {n}")
        res.add(T("Statistique t"), item(latex=rf"t = \frac{{\bar x - \mu_0}}{{s / \sqrt{{n}}}} \approx {tval:.6g}", text=f"t ≈ {tval:.6g}"),
                primary=True)
        res.add(T("Résumé"), [item(latex=rf"\bar x = {tex(mean)}" + ("" if mean.is_Integer else rf" \approx {float(mean):.6g}"),
                                   text=f"x̄ = {float(mean):.6g}"),
                              item(latex=rf"s \approx {math.sqrt(float(s2)):.6g}", text=f"s ≈ {math.sqrt(float(s2)):.6g}"),
                              item(latex=rf"\text{{ddl}} = {n - 1}", text=f"ddl = {n - 1}")])
        res.add(T("p-valeur (bilatérale)"), item(latex=f"p \\approx {p:.4g}", text=f"p ≈ {p:.4g}"))
        res.add(T("Intervalle de confiance à 95 %"), item(latex=rf"[{float(mean) - half:.6g},\ {float(mean) + half:.6g}]",
                                                         text=f"[{float(mean) - half:.6g}, {float(mean) + half:.6g}]"))
        res.add(T("Conclusion au seuil de 5 %"), note(T("p < 0,05 : on rejette H₀.") if p < 0.05 else T("p ≥ 0,05 : on ne rejette pas H₀.")))
        return True
    # Markov chain: stationary distribution
    m = (re.match(r"^(?:la\s+)?(?:cha[iî]ne\s+de\s+markov\s+(?:de\s+matrice\s+)?(\[\[.+\]\])\s*,?\s*(?:[eé]tat|distribution|loi|probabilit[eé])\s+(?:stationnaire|invariante|limite)"
                  r"|(?:[eé]tat|distribution|loi|probabilit[eé])\s+(?:stationnaire|invariante|limite)\s+(?:de\s+(?:la\s+cha[iî]ne\s+de\s+markov\s+)?)?(\[\[.+\]\]))$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:markov\s+chain\s+(\[\[.+\]\])\s*,?\s*(?:steady[- ]state|stationary\s+distribution|limiting\s+distribution)"
                     r"|(?:steady[- ]state|stationary\s+distribution|limiting\s+distribution)\s+of\s+(?:the\s+markov\s+chain\s+)?(\[\[.+\]\]))$", q, re.I))
    if m:
        P = parse_math(m.group(1) or m.group(2))
        if not isinstance(P, sp.MatrixBase) or P.rows != P.cols:
            raise ParseError(T("Une matrice de transition carrée est attendue."))
        P = P.applyfunc(sp.nsimplify)
        n = P.rows
        if any(v < 0 for v in P) or any(sp.simplify(sum(P.row(i)) - 1) != 0 for i in range(n)):
            raise ParseError(T("Chaque ligne d'une matrice de transition doit être positive et de somme 1."))
        pis = sp.symbols(f"p1:{n + 1}")
        eqs = list((sp.Matrix([pis]) * P - sp.Matrix([pis]))) + [sum(pis) - 1]
        sol = sp.solve(eqs, pis, dict=True)
        res.interpretation(rf"P = {tex(P)}", m.group(1) or m.group(2))
        if not sol or any(sol[0].get(v) is None for v in pis):
            res.add(T("Distribution stationnaire"), note(T("Pas de distribution stationnaire unique (chaîne non irréductible).")), primary=True)
            return True
        pi = [sol[0][v] for v in pis]
        res.add(T("Distribution stationnaire"), item(latex=rf"\pi = \left({', '.join(tex(v) for v in pi)}\right)",
                                                    text="π = (" + ", ".join(txt(v) for v in pi) + ")",
                                                    caption=", ".join(f"{float(v):.6g}" for v in pi)), primary=True)
        res.add(T("Équations"), item(latex=r"\pi P = \pi,\quad \sum_i \pi_i = 1", text="π P = π, Σ πi = 1"))
        res.add(T("P^10"), item((P ** 10).applyfunc(lambda v: sp.Float(v, 6))))
        return True
    # fluctuation interval
    m = (re.match(r"^(?:l'\s*)?intervalle\s+de\s+fluctuation\s+(?:asymptotique\s+)?(?:au\s+seuil\s+de\s+|[aà]\s+)?(\d+(?:[.,]\d+)?)?\s*%?\s*"
                  r"(?:pour|avec)\s+p\s*=\s*([\d.,/]+)\s*(?:et|,)\s*n\s*=\s*(\d+)$", low)
         or re.match(r"^(?:the\s+)?(\d+(?:\.\d+)?)?\s*%?\s*fluctuation\s+interval\s+(?:for|with)\s+p\s*=\s*([\d./]+)\s*(?:and|,)\s*n\s*=\s*(\d+)$", low))
    if m:
        level = float(m.group(1).replace(",", ".")) if m.group(1) else 95.0
        p = sp.nsimplify(parse_math(m.group(2).replace(",", ".")))
        n = int(m.group(3))
        if not (0 < p < 1) or not (0 < level < 100):
            raise ParseError(T("Paramètres invalides pour cette loi."))
        from scipy import stats as sst
        z = float(sst.norm.ppf(0.5 + level / 200))
        half = z * math.sqrt(float(p * (1 - p)) / n)
        res.interpretation(rf"p = {tex(p)},\quad n = {n},\quad {level:g}\,\%", f"p = {p}, n = {n}, {level:g} %")
        res.add(T("Intervalle de fluctuation"), item(latex=rf"\left[{float(p) - half:.4f},\ {float(p) + half:.4f}\right]",
                                                     text=f"[{float(p) - half:.4f}, {float(p) + half:.4f}]"), primary=True)
        res.add(T("Formule"), item(latex=rf"\left[p - {z:.3f}\sqrt{{\frac{{p(1-p)}}{{n}}}},\ p + {z:.3f}\sqrt{{\frac{{p(1-p)}}{{n}}}}\right]",
                                   text=f"p ± {z:.3f} √(p(1 − p)/n)"))
        if abs(level - 95) < 1e-9:
            res.add(T("Version simplifiée"), item(latex=rf"\left[p - \frac{{1}}{{\sqrt{{n}}}},\ p + \frac{{1}}{{\sqrt{{n}}}}\right] = "
                                                       rf"\left[{float(p) - 1 / math.sqrt(n):.4f},\ {float(p) + 1 / math.sqrt(n):.4f}\right]",
                                                  text=f"[{float(p) - 1 / math.sqrt(n):.4f}, {float(p) + 1 / math.sqrt(n):.4f}]"))
        return True
    # standard normal shorthand: P(Z < 1.96), P(-1.96 < Z < 1.96)
    m = re.match(r"^p\s*\(\s*(?:(-?[\d.,]+)\s*(<|<=|≤)\s*)?z\s*(<|<=|≤|>|>=|≥)\s*(-?[\d.,]+)\s*\)$", low)
    if m:
        return handle_probability(f"{q.strip()} pour Z ~ N(0, 1)", res)
    # poker
    m = (re.match(r"^(?:le\s+)?(nombre|probabilit[eé])\s+(?:de\s+mains\s+de\s+poker\s+(?:avec|contenant)\s+(?:un\s+|une\s+)?|d'(?:avoir\s+)?(?:un\s+|une\s+)?|"
                  r"de\s+(?:faire\s+)?(?:un\s+|une\s+)?)(.+?)(?:\s+au\s+poker)?$", low)
         or re.match(r"^(?:the\s+)?(number|probability)\s+of\s+(?:poker\s+hands\s+with\s+)?(?:a\s+|an\s+|one\s+)?(.+?)(?:\s+(?:in|at)\s+poker)?$", low))
    if m and ("poker" in low):
        want = m.group(2).strip()
        hit = next((h for h in _POKER if re.fullmatch(h[3], want)), None)
        if hit is None:
            return False
        total = 2598960
        res.interpretation(rf"\text{{{hit[1]()}}}\ ({T('poker, 5 cartes')})", f"{hit[1]()} ({T('poker, 5 cartes')})")
        prob = sp.Rational(hit[2], total)
        if m.group(1).startswith(("nombre", "number")):
            res.add(T("Nombre de mains"), item(latex=rf"{hit[2]}", text=str(hit[2])), primary=True)
            res.add(T("Probabilité"), eq_item(Symbol("p"), prob))
        else:
            res.add(T("Probabilité"), eq_item(Symbol("p"), prob), primary=True)
            res.add(T("Nombre de mains"), item(latex=rf"{hit[2]}", text=str(hit[2])))
        res.add(T("Toutes les mains (sur 2 598 960)"), [item(latex=rf"\text{{{lab()}}} : {c}\ \ ({100 * c / total:.4f}\,\%)",
                                                             text=f"{lab()}{colon()}{c} ({100 * c / total:.4f} %)") for _k, lab, c, _p in _POKER])
        return True
    # generating functions of the usual laws
    m = re.match(r"^(?:la\s+|the\s+)?(fonction\s+g[eé]n[eé]ratrice(?:\s+des\s+(?:moments|probabilit[eé]s))?|"
                 r"(?:probability\s+|moment[- ])?generating\s+function|pgf|mgf)\s+(?:de\s+la\s+|de\s+|of\s+the\s+|of\s+(?:a\s+)?)?"
                 r"(.+)$", q, re.I)
    if m:
        lawtext = m.group(2).strip()
        mk = re.match(r"^(?:loi\s+)?(?:de\s+)?(" + _DIST_WORDS + r"|bernoulli)(?:\s+(?:law|distribution))?\b(.*)$", lawtext, re.I)
        if not mk:
            return False
        kind = "bernoulli" if mk.group(1).lower() == "bernoulli" else _dist_kind(mk.group(1))
        if kind is None:
            return False
        moments = bool(re.search(r"moments?|mgf", m.group(1), re.I))
        s_, t_ = Symbol("s"), Symbol("t")
        n_, p_, lam, mu, sig, a_, b_ = sp.symbols("n p lambda mu sigma a b", positive=True)
        syms = {"binomial": [n_, p_], "bernoulli": [p_], "poisson": [lam], "geometric": [p_], "exponential": [lam],
                "normal": [mu, sig], "uniform": [a_, b_]}[kind]
        if re.search(_NUM, mk.group(2) or "") and kind != "bernoulli":
            vals = _dist_params(kind, mk.group(2))
        elif kind == "bernoulli" and re.search(_NUM, mk.group(2) or ""):
            vals = [_exact(re.search(_NUM, mk.group(2)).group(0))]
        else:
            vals = syms
        sub = dict(zip(syms, vals))
        q_ = 1 - p_
        pgf = {"binomial": (q_ + p_ * s_) ** n_, "bernoulli": q_ + p_ * s_, "poisson": sp.exp(lam * (s_ - 1)),
               "geometric": p_ * s_ / (1 - q_ * s_)}.get(kind)
        mgf = {"binomial": (q_ + p_ * sp.exp(t_)) ** n_, "bernoulli": q_ + p_ * sp.exp(t_), "poisson": sp.exp(lam * (sp.exp(t_) - 1)),
               "geometric": p_ * sp.exp(t_) / (1 - q_ * sp.exp(t_)), "exponential": lam / (lam - t_),
               "normal": sp.exp(mu * t_ + sig**2 * t_**2 / 2), "uniform": (sp.exp(b_ * t_) - sp.exp(a_ * t_)) / (t_ * (b_ - a_))}[kind]
        if pgf is None:
            moments = True

        def tidy(v):
            v = sp.factor(sp.simplify(v))
            args = sp.Mul.make_args(v)
            if (p_ - 1) in args and v.could_extract_minus_sign():
                v = sp.Mul(*[(1 - p_) if a == p_ - 1 else a for a in sp.Mul.make_args(-v)], evaluate=False)
            return v

        def mgf_of():
            return sp.simplify(mgf.subs(sub)) if vals is not syms else mgf
        names = {"binomial": r"\mathcal{B}(n, p)", "bernoulli": r"\mathcal{B}(p)", "poisson": r"\mathcal{P}(\lambda)",
                 "geometric": r"\mathcal{G}(p)", "exponential": r"\mathcal{E}(\lambda)", "normal": r"\mathcal{N}(\mu, \sigma^2)",
                 "uniform": r"\mathcal{U}([a, b])"}
        res.interpretation(rf"X \sim {names[kind]}" + ("" if vals is syms else r",\ " + ", ".join(
            f"{tex(k)} = {tex(v)}" for k, v in sub.items())), f"X ~ {kind}")
        if moments:
            M = mgf_of()
            res.add(T("Fonction génératrice des moments"), item(latex=rf"M_X(t) = E\left(e^{{tX}}\right) = {tex(M)}", text=f"M(t) = {txt(M)}"),
                    primary=True)
            if kind != "uniform":
                d1 = sp.simplify(sp.diff(M, t_).subs(t_, 0))
                d2 = sp.simplify(sp.diff(M, t_, 2).subs(t_, 0))
                res.add(T("Moments"), [item(latex=rf"E(X) = M'(0) = {tex(d1)}", text=f"E(X) = {txt(d1)}"),
                                       item(latex=rf"V(X) = M''(0) - M'(0)^2 = {tex(tidy(d2 - d1**2))}",
                                            text=f"V(X) = {txt(tidy(d2 - d1**2))}")])
            if kind == "exponential":
                res.add(T("Domaine"), note(T("Définie pour t < λ.")))
        else:
            G = sp.simplify(pgf.subs(sub))
            res.add(T("Fonction génératrice"), item(latex=rf"G_X(s) = E\left(s^{{X}}\right) = {tex(G)}", text=f"G(s) = {txt(G)}"), primary=True)
            d1 = sp.simplify(sp.diff(G, s_).subs(s_, 1))
            d2 = sp.simplify(sp.diff(G, s_, 2).subs(s_, 1))
            res.add(T("Moments"), [item(latex=rf"E(X) = G'(1) = {tex(d1)}", text=f"E(X) = {txt(d1)}"),
                                   item(latex=rf"V(X) = G''(1) + G'(1) - G'(1)^2 = {tex(tidy(d2 + d1 - d1**2))}",
                                        text=f"V(X) = {txt(tidy(d2 + d1 - d1**2))}")])
            M = mgf_of()
            res.add(T("Fonction génératrice des moments"), item(latex=rf"M_X(t) = G_X(e^t) = {tex(M)}", text=f"M(t) = {txt(M)}"))
        return True
    # geometric / harmonic / quadratic means
    m = (re.match(r"^(?:la\s+)?moyenne\s+(g[eé]om[eé]trique|harmonique|quadratique|arithm[eé]tique)\s+(?:de\s+|des\s+(?:nombres\s+|valeurs\s+)?)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(geometric|harmonic|quadratic|arithmetic|root[- ]mean[- ]square)\s+mean\s+(?:of\s+)?(.+)$", low))
    if m:
        kind = m.group(1)
        xs = [parse_math(p_) for p_ in split_top(m.group(2), (",", ";", " et ", " and "))]
        if len(xs) < 2 or not all(getattr(v, "is_number", False) and v.is_real for v in xs):
            return False
        n = len(xs)
        if kind.startswith(("g",)):
            if any(v <= 0 for v in xs):
                raise ParseError(T("La moyenne géométrique demande des nombres positifs."))
            v = sp.nsimplify(sp.root(sp.Mul(*xs), n))
            formula, label = rf"\sqrt[{n}]{{{r' \cdot '.join(tex(x_) for x_ in xs)}}}", T("Moyenne géométrique")
        elif kind.startswith("h"):
            if any(v == 0 for v in xs):
                raise ParseError(T("Division par zéro."))
            v = sp.nsimplify(n / sum(1 / x_ for x_ in xs))
            formula, label = rf"\frac{{{n}}}{{{' + '.join(rf'\frac{{1}}{{{tex(x_)}}}' for x_ in xs)}}}", T("Moyenne harmonique")
        elif kind.startswith(("q", "r")):
            v = sp.nsimplify(sp.sqrt(sum(x_**2 for x_ in xs) / n))
            formula, label = rf"\sqrt{{\frac{{{' + '.join(tex(x_**2) for x_ in xs)}}}{{{n}}}}}", T("Moyenne quadratique")
        else:
            v = sp.nsimplify(sum(xs, S.Zero) / n)
            formula, label = rf"\frac{{{' + '.join(tex(x_) for x_ in xs)}}}{{{n}}}", T("Moyenne arithmétique")
        res.interpretation(", ".join(tex(x_) for x_ in xs), ", ".join(txt(x_) for x_ in xs))
        res.add(label, item(latex=rf"{formula} = {tex(v)}" + ("" if v.is_Rational else rf" \approx {float(v):.10g}"),
                            text=f"{txt(v)}" + ("" if v.is_Rational else f" ≈ {float(v):.10g}")), primary=True)
        if all(x_ > 0 for x_ in xs):
            hm = n / sum(1 / x_ for x_ in xs)
            gm = sp.root(sp.Mul(*xs), n)
            am = sum(xs, S.Zero) / n
            qm = sp.sqrt(sum(x_**2 for x_ in xs) / n)
            res.add(T("Comparaison"), item(latex=rf"H = {float(hm):.6g} \leq G = {float(gm):.6g} \leq A = {float(am):.6g} \leq Q = {float(qm):.6g}",
                                           text=f"H ≤ G ≤ A ≤ Q{colon()}{float(hm):.6g} ≤ {float(gm):.6g} ≤ {float(am):.6g} ≤ {float(qm):.6g}"))
        return True
    return False


def handle_everyday_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # chained percentages: « 10 % de 10 % de 1000 »
    m = re.match(r"^((?:\s*\d+(?:[.,]\d+)?\s*%\s*(?:de|of|du|d')\s*){2,})(.+)$", low)
    if m:
        pcts = [sp.nsimplify(v.replace(",", ".")) for v in re.findall(r"(\d+(?:[.,]\d+)?)\s*%", m.group(1))]
        base = parse_math(m.group(2))
        if not getattr(base, "is_number", False):
            return False
        v = base
        for p in reversed(pcts):
            v = v * p / 100
        res.interpretation(r" \times ".join(rf"{tex(p)}\,\%" for p in pcts) + rf" \times {tex(base)}", q)
        res.add(T("Résultat"), item(sp.nsimplify(v)), primary=True)
        res.add(T("Pourcentage global"), item(latex=rf"{tex(sp.nsimplify(sp.Mul(*pcts) / 100 ** (len(pcts) - 1)))}\,\%",
                                              text=f"{txt(sp.nsimplify(sp.Mul(*pcts) / 100 ** (len(pcts) - 1)))} %"))
        return True
    # a physical constant converted: « vitesse de la lumière en km/h »
    m = re.match(r"^(.+?)\s+(?:en|in|to|into)\s+(.+)$", q, re.I)
    if m:
        c = find_constant(m.group(1))
        if c:
            name, quantity, symbol, si = c
            found = split_conversion(f"1 {unit_text(si)} en {m.group(2)}")
            if found:
                target = found[3]
                ratio = sp.simplify(sp.physics.units.convert_to(quantity, target) / target)
                if ratio.free_symbols or ratio.atoms(sp.physics.units.Quantity):
                    raise ParseError(T("Unités incompatibles : les dimensions ne correspondent pas."))
                sl, stx = sci(ratio, 12)
                res.interpretation(rf"\text{{{name}}}\;({symbol}) \;\to\; {unit_label(target)}", f"{name} → {m.group(2)}")
                res.add(T("Résultat"), item(latex=f"{symbol} = {sl}\\;{unit_label(target)}", text=f"{stx} {unit_text(target)}"), primary=True)
                return True
    # « seconds in a year », « secondes dans une année »
    m = (re.match(r"^(?:how\s+many\s+)?([a-z]+)\s+(?:are\s+there\s+)?in\s+(?:a|an|one)\s+([a-z]+)\s*\??$", low)
         or re.match(r"^(?:combien\s+(?:de\s+|d')\s*)?([a-zéèû]+)\s+(?:y\s+a-t-il\s+)?(?:dans|en)\s+(?:un|une)\s+([a-zéèû]+)\s*\??$", low))
    if m:
        q2 = f"1 {m.group(2)} en {m.group(1)}"
        try:
            if handle_units(q2, res):
                return True
        except ParseError:
            return False
    return False


def handle_linear_programming(q, res):
    m = re.match(r"^(maximi[sz]e[rz]?|minimi[sz]e[rz]?|maximum\s+de|minimum\s+de|maximum\s+of|minimum\s+of|max|min)\s+(.+?)\s*,?\s+"
                 r"(?:sous(?:\s+(?:les|la)\s+contraintes?)?|subject\s+to(?:\s+the\s+constraints?)?|s\.\s*t\.|with\s+(?:the\s+)?constraints?|"
                 r"avec\s+(?:les\s+)?contraintes?)\s*:?\s*(.+)$", q, re.I)
    if not m:
        return False
    parts = split_top(m.group(3), (",", ";", " et ", " and "))
    rels = [split_relation(p) for p in parts]
    if not rels or any(r is None for r in rels) or not any(r[1] in ("<=", ">=", "<", ">", "≤", "≥") for r in rels):
        return False
    obj = sp.expand(parse_math(m.group(2)))
    cons, shown_rels = [], []
    for lhs, op, rhs in rels:
        e = sp.expand(parse_math(lhs) - parse_math(rhs))
        op = {"≤": "<=", "≥": ">=", "<": "<=", ">": ">="}.get(op, op)
        cons.append((e, op))
        shown_rels.append((lhs, op, rhs))
    V = sorted(obj.free_symbols.union(*[e.free_symbols for e, _ in cons]), key=str)
    if not 1 <= len(V) <= 4:
        return False
    for e in [obj] + [e for e, _ in cons]:
        if not e.is_polynomial(*V) or (e.free_symbols and sp.Poly(e, *V).total_degree() > 1):
            return False      # not linear: Lagrange or other tools
    maximize = m.group(1).lower().startswith("max")
    n = len(V)
    from itertools import combinations
    lines = [e for e, _ in cons]

    def feasible(pt):
        sub = dict(zip(V, pt))
        for e, op in cons:
            v = e.subs(sub)
            if (op == "<=" and v > 0) or (op == ">=" and v < 0) or (op == "=" and v != 0):
                return False
        return True

    def vertices(extra=()):
        allc = lines + list(extra)
        pts = set()
        for combo in combinations(allc, n):
            sol = sp.solve(list(combo), V, dict=True)
            if len(sol) == 1 and len(sol[0]) == n:
                pt = tuple(sp.nsimplify(sol[0][v]) for v in V)
                if feasible(pt) and all(e.subs(dict(zip(V, pt))) <= 0 for e in extra):
                    pts.add(pt)
        return sorted(pts, key=lambda p: tuple(float(c) for c in p))

    verts = vertices()
    shown = r",\quad ".join(tex(make_relation(parse_display(l_), op, parse_display(r_))) for l_, op, r_ in shown_rels)
    res.interpretation((r"\max\ " if maximize else r"\min\ ") + tex(obj) + r"\quad \text{" + T("sous") + r"}\quad " + shown,
                       f"{'max' if maximize else 'min'} {txt(obj)} | " + ", ".join(f"{l_} {op} {r_}" for l_, op, r_ in shown_rels))
    # boundedness and feasibility with scipy, then the exact optimum among the vertices
    import numpy as np
    from scipy.optimize import linprog
    c = np.array([float(obj.coeff(v)) for v in V]) * (-1 if maximize else 1)
    A_ub, b_ub, A_eq, b_eq = [], [], [], []
    for e, op in cons:
        row = [float(e.coeff(v)) for v in V]
        const = float(e.subs({v: 0 for v in V}))
        if op == "<=":
            A_ub.append(row), b_ub.append(-const)
        elif op == ">=":
            A_ub.append([-r for r in row]), b_ub.append(const)
        else:
            A_eq.append(row), b_eq.append(-const)
    lp = linprog(c, A_ub=A_ub or None, b_ub=b_ub or None, A_eq=A_eq or None, b_eq=b_eq or None, bounds=[(None, None)] * n, method="highs")
    if lp.status == 2:
        res.add(T("Résultat"), note(T("Les contraintes sont incompatibles : le domaine réalisable est vide.")), primary=True)
        return True
    if lp.status == 3:
        res.add(T("Résultat"), note(T("Le problème n'est pas borné : l'objectif peut devenir arbitrairement grand.") if maximize else
                                    T("Le problème n'est pas borné : l'objectif peut devenir arbitrairement petit.")), primary=True)
        return True
    if not verts:
        raise ParseError(T("Domaine sans sommet : précisez davantage de contraintes."))
    vals = [(p, sp.nsimplify(obj.subs(dict(zip(V, p))))) for p in verts]
    best = (max if maximize else min)(vals, key=lambda t: float(t[1]))
    ties = [p for p, v in vals if v == best[1]]
    if abs(float(best[1]) - float(-lp.fun if maximize else lp.fun)) > 1e-6 * (1 + abs(float(best[1]))):
        raise ParseError(T("Résolution impossible."))
    pt_tex = lambda p: ", ".join(f"{tex(v)} = {tex(c_)}" for v, c_ in zip(V, p))
    op_tex = r"\max" if maximize else r"\min"
    res.add(T("Optimum"), [item(latex=rf"{op_tex} = {tex(best[1])}", text=f"{'max' if maximize else 'min'} = {txt(best[1])}"),
                           item(latex=pt_tex(best[0]), text=", ".join(f"{v} = {txt(c_)}" for v, c_ in zip(V, best[0])),
                                caption=T("atteint au sommet") if len(ties) == 1 else T("atteint sur toute l'arête entre ces sommets"))],
            primary=True)
    res.add(T("Sommets du domaine réalisable"), [item(latex=rf"\left({', '.join(tex(c_) for c_ in p)}\right) \mapsto {tex(v)}",
                                                      text=f"({', '.join(txt(c_) for c_ in p)}) → {txt(v)}") for p, v in vals])
    res.add(T("Méthode"), note(T("Pour un programme linéaire, l'optimum, s'il existe, est atteint en un sommet du domaine réalisable : "
                                 "on évalue l'objectif en chaque sommet.")))
    if n == 2:
        def plot():
            xs_ = [float(p[0]) for p in verts]
            ys_ = [float(p[1]) for p in verts]
            span = max(max(xs_) - min(xs_), max(ys_) - min(ys_), 1.0)
            x0, x1 = min(xs_) - 0.3 * span, max(xs_) + 0.6 * span
            y0, y1 = min(ys_) - 0.3 * span, max(ys_) + 0.6 * span
            box = [V[0] - x1, x0 - V[0], V[1] - y1, y0 - V[1]]
            poly = vertices(extra=box)
            if len(poly) < 3:
                return None
            cx, cy = sum(float(p[0]) for p in poly) / len(poly), sum(float(p[1]) for p in poly) / len(poly)
            poly.sort(key=lambda p: math.atan2(float(p[1]) - cy, float(p[0]) - cx))
            px = [float(p[0]) for p in poly] + [float(poly[0][0])]
            py = [float(p[1]) for p in poly] + [float(poly[0][1])]
            half = max(x1 - x0, y1 - y0) / 2
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            curves = [{"label": rf"\text{{{T('domaine réalisable')}}}", "t": list(range(len(px))), "x": px, "y": py}]
            # level line of the objective through the optimum
            a, b = float(obj.coeff(V[0])), float(obj.coeff(V[1]))
            k = float(best[1]) - float(obj.subs({V[0]: 0, V[1]: 0}))
            if abs(b) > 1e-12:
                lx = [mx - half, mx + half]
                curves.append({"label": rf"\text{{{T('ligne de niveau optimale')}}}", "t": [0, 1], "x": lx,
                               "y": [(k - a * v) / b for v in lx]})
            elif abs(a) > 1e-12:
                curves.append({"label": rf"\text{{{T('ligne de niveau optimale')}}}", "t": [0, 1], "x": [k / a, k / a],
                               "y": [my - half, my + half]})
            return {"type": "curve", "xlabel": str(V[0]), "ylabel": str(V[1]), "tlabel": "",
                    "xrange": [mx - half, mx + half], "yrange": [my - half, my + half], "curves": curves,
                    "points": [{"x": float(p[0]), "y": float(p[1]), "label": f"({txt(p[0])}, {txt(p[1])})"} for p in verts]}
        res.pod(T("Domaine réalisable"), plot, budget=6)
    return True


# ------------------------------------------------------------------ round 10: sequences, special polynomials,
# counting, quantiles, chi-square tests, calendar, bits, planes, spheres, line integrals

def _r10_number_list(text, least=3):
    """« 1, 4, 9, 16 » -> [1, 4, 9, 16] as exact numbers (at least ``least``), else None."""
    text = re.sub(r"\s*(?:,\s*)?(?:\.\.\.|…)\s*$", "", text.strip())
    parts = [p.strip() for p in re.split(r"\s*[,;]\s*", text) if p.strip()]
    if len(parts) < least or not all(re.fullmatch(r"-?\s*\d+(?:\.\d+)?(?:\s*/\s*\d+)?", p) for p in parts):
        return None
    return [sp.nsimplify(sp.Rational(p.replace(" ", ""))) for p in parts]


def _guess_sequence(vals):
    """The simplest rule behind the terms, with n counted from 0: a dict with kind, u (a formula in n or None),
    rec (the recurrence as (latex, text) or None), more (a function giving the next terms) and why (an explanation)."""
    n = Symbol("n", integer=True, nonnegative=True)
    k = len(vals)
    d = [vals[i + 1] - vals[i] for i in range(k - 1)]
    if len(set(d)) == 1:
        return {"kind": "arith", "u": vals[0] + d[0] * n, "rec": None,
                "why": T("Différence constante entre deux termes consécutifs : %(r)s.", r=txt(d[0]))}
    if all(v != 0 for v in vals):
        r = [vals[i + 1] / vals[i] for i in range(k - 1)]
        if len(set(r)) == 1:
            return {"kind": "geo", "u": vals[0] * r[0] ** n, "rec": None,
                    "why": T("Rapport constant entre deux termes consécutifs : %(q)s.", q=txt(r[0]))}
    diffs = d
    for order in range(2, k - 1):
        diffs = [diffs[i + 1] - diffs[i] for i in range(len(diffs) - 1)]
        if len(diffs) >= 2 and len(set(diffs)) == 1:
            u = sp.expand(sp.interpolate(list(zip(range(k), vals)), n))
            return {"kind": "poly", "u": u, "rec": None,
                    "why": T("Les différences d'ordre %(k)s sont constantes (%(c)s) : le terme général est un polynôme de degré %(k)s.",
                             k=order, c=txt(diffs[0]))}
    if k >= 4 and vals[1] != vals[0]:
        a = (vals[2] - vals[1]) / (vals[1] - vals[0])
        b = vals[1] - a * vals[0]
        if a != 1 and all(vals[i + 1] == a * vals[i] + b for i in range(k - 1)):
            c = b / (1 - a)
            return {"kind": "affine", "u": sp.simplify(a ** n * (vals[0] - c) + c),
                    "rec": (rf"u_{{n+1}} = {tex(a * Symbol('u_n') + b)}", f"u(n+1) = {txt(a * Symbol('u_n') + b)}"),
                    "why": T("Chaque terme vaut %(a)s fois le précédent, plus %(b)s.", a=txt(a), b=txt(b))}
    if k >= 5:
        A, B = sp.symbols("A B")
        sol = sp.solve([vals[2] - A * vals[1] - B * vals[0], vals[3] - A * vals[2] - B * vals[1]], [A, B], dict=True)
        if sol and len(sol[0]) == 2:
            a, b = sol[0][A], sol[0][B]
            if all(vals[i + 2] == a * vals[i + 1] + b * vals[i] for i in range(k - 2)):
                un1, un = Symbol("u_{n+1}"), Symbol("u_n")
                rec = (rf"u_{{n+2}} = {tex(a * un1 + b * un)}", f"u(n+2) = {txt(a * Symbol('u(n+1)') + b * Symbol('u(n)'))}")
                f = sp.Function("u")
                u = None
                try:
                    with time_limit(3):
                        u = sp.simplify(sp.rsolve(f(n + 2) - a * f(n + 1) - b * f(n), f(n), {f(0): vals[0], f(1): vals[1]}))
                    if u is not None and sp.count_ops(u) > 40:
                        u = None
                except Exception:
                    u = None
                why = (T("Chaque terme est la somme des deux précédents (comme la suite de Fibonacci).") if (a, b) == (1, 1) else
                       T("Chaque terme se calcule à partir des deux précédents."))
                return {"kind": "rec2", "u": u, "rec": rec, "why": why, "ab": (a, b)}
    if all(v.is_Integer and v > 1 for v in vals):
        i0 = int(sp.primepi(vals[0]))
        if sp.isprime(int(vals[0])) and all(int(v) == sp.prime(i0 + j) for j, v in enumerate(vals)):
            return {"kind": "primes", "u": None, "rec": None, "i0": i0, "why": T("Ce sont les nombres premiers successifs.")}
    for s0 in range(0, 21):
        if all(v == sp.factorial(s0 + j) for j, v in enumerate(vals)):
            return {"kind": "fact", "u": sp.factorial(n + s0), "rec": None, "why": T("Ce sont les factorielles successives.")}
    return None


def _sequence_terms(g, vals, count):
    """The ``count`` terms that follow ``vals`` under the rule ``g``."""
    n = Symbol("n", integer=True, nonnegative=True)
    k = len(vals)
    if g["kind"] == "rec2":
        a, b = g["ab"]
        out = list(vals)
        while len(out) < k + count:
            out.append(a * out[-1] + b * out[-2])
        return out[k:]
    if g["kind"] == "primes":
        return [sp.Integer(sp.prime(g["i0"] + k + j)) for j in range(count)]
    return [sp.simplify(g["u"].subs(n, k + j)) for j in range(count)]


def _sequence_formula(g):
    """(latex, text) of the general term, its index starting at 0 or 1, whichever reads simpler; or None."""
    if g.get("u") is None:
        return None
    n = Symbol("n", integer=True, nonnegative=True)
    best = None
    for start in (pick(0, 1), pick(1, 0)):
        u = g["u"].subs(n, n - start)
        u = min((sp.expand(u), sp.factor(u), sp.simplify(u)), key=sp.count_ops)
        if best is None or sp.count_ops(u) < sp.count_ops(best[1]):
            best = (start, u)
    start, u = best
    letter = pick("u", "a")
    return (rf"{letter}_n = {tex(u)},\quad n \geq {start}", f"{letter}_n = {txt(u)}, n ≥ {start}")


def _r10_sequences(q, low, res):
    m = (re.match(r"^(?:quels?\s+sont\s+)?(?:le\s+|les\s+)?(?:\d+\s+)?(?:termes?|nombres?)\s+suivants?\s*(?:de\s+(?:la\s+suite\s+)?|dans\s+(?:la\s+suite\s+)?|:)?\s*(.+)$", low)
         or re.match(r"^(?:continuer|compl[eé]ter|prolonger|continue|complete|extend)\s+(?:la\s+suite\s+|the\s+sequence\s+)?:?\s*(.+)$", low)
         or re.match(r"^(?:la\s+)?suite\s+:?\s*(-?\d.*)$", low)
         or re.match(r"^(?:what\s+(?:comes|is)\s+next(?:\s+in)?|(?:the\s+)?next\s+(?:\d+\s+)?(?:terms?|numbers?)(?:\s+(?:of|in|after))?)\s*(?:the\s+sequence\s+)?:?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?sequence\s+:?\s*(-?\d.*)$", low)
         or re.match(r"^((?:-?\d+(?:\.\d+)?\s*,\s*){3,}-?\d+(?:\.\d+)?)\s*(?:,\s*)?(?:\.\.\.|…|\?|,)$", low))
    if not m:
        return False
    vals = _r10_number_list(m.group(1), least=3)
    if vals is None:
        return False
    if len(vals) < 4 and not low.startswith(("suite", "sequence", "the sequence", "la suite")):
        raise ParseError(T("Donnez au moins quatre termes pour deviner la suite."))
    g = _guess_sequence(vals)
    shown = ", ".join(txt(v) for v in vals)
    res.interpretation(", ".join(tex(v) for v in vals) + r",\ \ldots", shown + ", …")
    if g is None:
        raise ParseError(T("Je ne reconnais pas de règle simple pour la suite %(s)s.", s=shown))
    nxt = _sequence_terms(g, vals, 3)
    res.add(T("Termes suivants"), item(latex=", ".join(tex(v) for v in nxt) + r",\ \ldots", text=", ".join(txt(v) for v in nxt) + ", …"),
            primary=True)
    form = _sequence_formula(g)
    if form:
        res.add(T("Terme général"), item(latex=form[0], text=form[1]))
    rule = [note(g["why"])]
    if g.get("rec"):
        rule.append(item(latex=g["rec"][0], text=g["rec"][1]))
    res.add(T("Règle"), rule)
    res.add(T("Remarque"), note(T("Une suite finie se prolonge de bien des façons : voici la règle la plus simple trouvée.")))
    allv = vals + nxt
    if all(v.is_real for v in allv):
        res.add(T("Tracé"), {"plot": _dots(list(range(len(allv))), allv, pick("u", "a") + "_n", T("Termes de la suite"))})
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


def _r10_orthogonal(low, res):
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


def _r10_special_values(low, res):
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


def _r10_counting(low, res):
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de\s+)?surjections\s+(?:d'un\s+ensemble\s+)?(?:de\s+|à\s+)?(\d+)(?:\s+[eé]l[eé]ments)?\s+"
                  r"(?:dans|sur|vers)\s+(?:un\s+ensemble\s+(?:de|à)\s+)?(\d+)(?:\s+[eé]l[eé]ments)?$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?surjections\s+from\s+(?:a\s+set\s+of\s+)?(\d+)(?:\s+elements)?\s+(?:to|onto)\s+"
                     r"(?:a\s+set\s+of\s+)?(\d+)(?:\s+elements)?$", low))
    if m:
        n, k = int(m.group(1)), int(m.group(2))
        if n > 500 or k > 500:
            raise ParseError(T("Nombres trop grands."))
        total = sum((-1) ** j * sp.binomial(k, j) * (k - j) ** n for j in range(k + 1))
        res.interpretation(T(r"\text{surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments}", n=n, k=k),
                           T("surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments", n=n, k=k))
        res.add(T("Résultat"), item(latex=tex(total), text=str(total)), primary=True)
        terms = [f"{'-' if j % 2 else '+' if j else ''} {sp.binomial(k, j)} \\cdot {k - j}^{{{n}}}".strip() for j in range(min(k, 6) + 1)]
        res.add(T("Formule"), [item(latex=rf"\sum_{{j=0}}^{{k}} (-1)^j \binom{{k}}{{j}} (k-j)^n = " + " ".join(terms) +
                                   (r" \cdots" if k > 6 else "") + f" = {total}",
                                   text=f"Σ (−1)^j C(k, j) (k − j)^n = {total}", caption=T("inclusion-exclusion")),
                              item(latex=rf"k!\,S(n, k) = {k}! \times {sp.functions.combinatorial.numbers.stirling(n, k)} = {total}",
                                   text=f"k! S(n, k) = {k}! × {sp.functions.combinatorial.numbers.stirling(n, k)} = {total}",
                                   caption=T("avec les nombres de Stirling de seconde espèce"))])
        return True
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de\s+)?combinaisons\s+avec\s+r[eé]p[eé]titions?\s+de\s+(\d+)\s+(?:[eé]l[eé]ments\s+)?(?:parmi|dans|pris\s+parmi)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(?:number\s+of\s+)?combinations\s+with\s+repetitions?\s+(?:of\s+)?(\d+)\s+(?:from|out\s+of|among)\s+(\d+)$", low))
    mm = re.match(r"^multichoose\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", low)
    if m or mm:
        k, n = (int(m.group(1)), int(m.group(2))) if m else (int(mm.group(2)), int(mm.group(1)))
        if n > 10000 or k > 10000:
            raise ParseError(T("Nombres trop grands."))
        total = sp.binomial(n + k - 1, k)
        res.interpretation(T(r"\text{combinaisons avec répétition de %(k)s éléments parmi %(n)s}", k=k, n=n),
                           T("combinaisons avec répétition de %(k)s éléments parmi %(n)s", k=k, n=n))
        res.add(T("Résultat"), item(latex=tex(total), text=str(total)), primary=True)
        res.add(T("Formule"), item(latex=rf"\binom{{n + k - 1}}{{k}} = \binom{{{n + k - 1}}}{{{k}}} = {total}",
                                   text=f"C(n + k − 1, k) = C({n + k - 1}, {k}) = {total}"))
        res.add(T("Explication"), note(T("Choisir %(k)s éléments parmi %(n)s, avec répétition et sans ordre, revient à placer %(k)s étoiles "
                                         "et %(b)s barres : C(%(t)s, %(k)s) façons.", k=k, n=n, b=n - 1, t=n + k - 1)))
        return True
    return False


def _r10_quantile(low, res):
    num = r"(?P<p>\d+(?:\.\d+)?)\s*(?P<pct>%)?"
    m = (re.match(r"^(?:le\s+)?quantile\s+(?:d'ordre\s+|à\s+)?" + num + r"\s+(?:de\s+la\s+|d'une\s+)?loi\s+(?P<d>.+)$", low)
         or re.match(r"^(?:the\s+)?" + num + r"\s+quantile\s+of\s+(?:the\s+|a\s+)?(?P<d>.+)$", low)
         or re.match(r"^(?P<d>.+?)\s+(?:distribution\s+)?" + num + r"\s+quantile(?P<rest>.*)$", low)
         or re.match(r"^(?:the\s+)?(?:inverse\s+)?(?P<d>student\s+t|t|normal|chi[- ]?square[d]?)\s+(?:distribution\s+)?quantile\s+(?:of\s+)?" + num + r"(?P<rest>.*)$", low))
    if not m:
        return False
    dist = (m.group("d") + " " + (m.groupdict().get("rest") or "")).strip()
    p = sp.Rational(m.group("p")) / (100 if m.group("pct") else 1)
    if not 0 < p < 1:
        raise ParseError(T("L'ordre d'un quantile est strictement compris entre 0 et 1."))
    df = re.search(r"(\d+)\s*(?:degr[eé]s?(?:\s+de\s+libert[eé])?|°|ddl|degrees?(?:\s+of\s+freedom)?|df|d\.f\.)", dist) or re.search(r"(?:à|with|,)\s*(\d+)\s*$", dist)
    from scipy import stats as sst
    if re.search(r"student|\bt\b", dist):
        if not df:
            raise ParseError(T("Précisez le nombre de degrés de liberté, par ex. « à 10 degrés de liberté »."))
        nu = int(df.group(1))
        v, sym, name = sst.t.ppf(float(p), nu), rf"t_{{{tex(p)};\,{nu}}}", T("loi de Student à %(n)s degrés de liberté", n=nu)
        prob = rf"P(T \leq {v:.6g}) = {tex(p)}"
    elif re.search(r"khi|chi", dist):
        if not df:
            raise ParseError(T("Précisez le nombre de degrés de liberté, par ex. « à 10 degrés de liberté »."))
        nu = int(df.group(1))
        v, sym, name = sst.chi2.ppf(float(p), nu), rf"\chi^2_{{{tex(p)};\,{nu}}}", T("loi du khi-deux à %(n)s degrés de liberté", n=nu)
        prob = rf"P(\chi^2 \leq {v:.6g}) = {tex(p)}"
    elif re.search(r"normal", dist):
        mu = re.search(r"(?:moyenne|mean|μ|mu)\s*(?:=|de|of)?\s*(-?\d+(?:\.\d+)?)", dist)
        sd = re.search(r"(?:[eé]cart[- ]type|standard\s+deviation|sd|σ|sigma)\s*(?:=|de|of)?\s*(\d+(?:\.\d+)?)", dist)
        if not (mu or sd):
            return False                # the standard normal and N(μ, σ) are handled by handle_probability_extras
        mu, sd = (float(mu.group(1)) if mu else 0.0), (float(sd.group(1)) if sd else 1.0)
        v = sst.norm.ppf(float(p), mu, sd)
        sym, name = (rf"z_{{{tex(p)}}}" if (mu, sd) == (0.0, 1.0) else rf"q_{{{tex(p)}}}"), T("loi normale N(%(m)s, %(s)s²)", m=f"{mu:g}", s=f"{sd:g}")
        prob = rf"P(X \leq {v:.6g}) = {tex(p)}"
    else:
        return False
    ps = f"{float(p):g}"
    sym = sym.replace(tex(p), ps)
    res.interpretation(rf"{sym}\quad \text{{({name})}}", f"{T('quantile')} {ps} ({name})")
    res.add(T("Quantile"), item(latex=rf"{sym} \approx {num_str(v, 8)[0]}", text=f"≈ {num_str(v, 8)[0]}"), primary=True)
    res.add(T("Signification"), item(latex=prob.replace(tex(p), ps),
                                     text=prob.replace(tex(p), ps).replace(r"\leq", "≤").replace(r"\chi^2", "χ²")))
    if p in (sp.Rational(975, 1000), sp.Rational(995, 1000), sp.Rational(95, 100)) and "khi" not in dist and "chi" not in dist:
        two = {sp.Rational(975, 1000): 95, sp.Rational(995, 1000): 99, sp.Rational(95, 100): 90}[p]
        res.add(T("Usage"), note(T("C'est la valeur critique d'un intervalle de confiance ou d'un test bilatéral à %(c)s %%.", c=two)))
    return True


def _r10_chi_square(q, low, res):
    """Chi-square test of independence on a contingency table (the goodness-of-fit test is in handle_statistics_more)."""
    m = (re.match(r"^(?:le\s+)?test\s+(?:d'ind[eé]pendance\s+)?(?:du\s+)?(?:khi|chi)[- ]?(?:deux|2|²|carr[eé])\s*(?:d'ind[eé]pendance\s+)?"
                  r"(?:sur\s+|de\s+|pour\s+|:)?\s*(\[\[.+)$", low)
         or re.match(r"^(?:the\s+)?(?:chi[- ]?squared?|χ²)\s+(?:test\s+of\s+independence|independence\s+test|test)\s*(?:of\s+|on\s+|for\s+|:)?\s*(\[\[.+)$", low))
    if not m:
        return False
    body = m.group(1).strip()
    from scipy import stats as sst
    M = parse_math(body)
    if not isinstance(M, sp.MatrixBase) or M.rows < 2 or M.cols < 2:
        raise ParseError(T("Un tableau de contingence est attendu, par ex. [[10, 20], [30, 40]]."))
    obs = [[float(v) for v in M.row(i)] for i in range(M.rows)]
    chi2, pval, dof, expected = sst.chi2_contingency(obs, correction=False)
    res.interpretation(rf"\chi^2\ \text{{{T("d'indépendance")}}}\ {tex(M)}", f"χ² {T("d'indépendance")} {body}")
    exp_rows = [[float(e) for e in row] for row in expected]
    res.add(T("Effectifs attendus"), item(latex=tex(sp.Matrix([[sp.Float(e, 4) for e in row] for row in exp_rows])),
                                          text=pick(" ; ", "; ").join(", ".join(f"{e:.4g}" for e in row) for row in exp_rows)))
    res.add(T("Résultat"), [item(latex=rf"\chi^2 \approx {float(chi2):.6g}", text=f"χ² ≈ {float(chi2):.6g}"),
                            item(latex=rf"\text{{{T('ddl')}}} = {dof}", text=f"{T('ddl')} = {dof}"),
                            item(latex=rf"p \approx {pval:.4g}", text=f"p ≈ {pval:.4g}")], primary=True)
    res.add(T("Conclusion"), note(T("p < 0,05 : on rejette l'hypothèse d'indépendance au seuil de 5 %.") if pval < 0.05 else
                                  T("p ≥ 0,05 : on ne rejette pas l'hypothèse d'indépendance au seuil de 5 %.")))
    if min(min(r) for r in exp_rows) < 5:
        res.add(T("Attention"), note(T("Un effectif attendu est inférieur à 5 : l'approximation du khi-deux est peu fiable.")))
    return True


def _r10_friday13(low, res):
    m = (re.match(r"^(?:combien\s+(?:de|y\s+a-t-il\s+de)\s+|les\s+|liste\s+des\s+)?vendredis?\s+13\s+(?:en|de|dans|pour)\s+(?:l'ann[eé]e\s+)?(\d{4})$", low)
         or re.match(r"^(?:how\s+many\s+|list\s+(?:of\s+)?(?:the\s+)?|the\s+)?friday\s+(?:the\s+)?13(?:th)?s?\s+(?:in|of|for)\s+(\d{4})$", low))
    mn = re.match(r"^(?:le\s+)?prochain\s+vendredi\s+13$|^(?:the\s+)?next\s+friday\s+(?:the\s+)?13(?:th)?$", low)
    if not (m or mn):
        return False
    import datetime as dt
    if m:
        year = int(m.group(1))
        if not 1 <= year <= 9999:
            raise ParseError(T("Année hors limites."))
        days = [dt.date(year, mo, 13) for mo in range(1, 13) if dt.date(year, mo, 13).weekday() == 4]
        res.interpretation(T(r"\text{vendredis 13 en %(y)s}", y=year), T("vendredis 13 en %(y)s", y=year))
        res.add(T("Nombre"), item(latex=str(len(days)), text=str(len(days))), primary=True)
        res.add(T("Dates"), [note(_date_long(d_)) for d_ in days])
        res.add(T("Remarque"), note(T("Chaque année compte entre un et trois vendredis 13.")))
        return True
    res.volatile = True
    d_ = dt.date.today()
    d_ = d_.replace(day=13) if d_.day < 13 else (d_.replace(day=1) + dt.timedelta(days=32)).replace(day=13)
    while d_.weekday() != 4:
        d_ = (d_.replace(day=1) + dt.timedelta(days=32)).replace(day=13)
    res.interpretation(T(r"\text{prochain vendredi 13}"), T("prochain vendredi 13"))
    res.add(T("Date"), note(_date_long(d_)), primary=True)
    res.add(T("Dans"), note(T("%(n)s jours", n=(d_ - dt.date.today()).days)))
    return True


def _bits(v, width):
    return format(v & ((1 << width) - 1), f"0{width}b")


def _int_token(tok):
    tok = tok.strip().lower()
    if re.fullmatch(r"0b[01]+", tok):
        return int(tok, 2)
    if re.fullmatch(r"0x[0-9a-f]+", tok):
        return int(tok, 16)
    if re.fullmatch(r"0o[0-7]+", tok):
        return int(tok, 8)
    if re.fullmatch(r"-?\d+", tok):
        return int(tok)
    return None


def _r10_bits(q, low, res):
    # bitwise operations: « 0b1011 xor 0b0110 », « 12 and 5 », « 12 ou exclusif 5 »
    ops = [(r"xor|ou\s+exclusif|⊕", "xor", "⊕"), (r"nand", "nand", "NAND"), (r"nor", "nor", "NOR"),
           (r"and|et\s+(?:bit\s+[aà]\s+bit|logique)|&", "and", "∧"), (r"or|ou\s+(?:bit\s+[aà]\s+bit|logique)|\|", "or", "∨"),
           (r"<<|shl|d[eé]calage\s+[aà]\s+gauche\s+de", "shl", "≪"), (r">>|shr|d[eé]calage\s+[aà]\s+droite\s+de", "shr", "≫")]
    tok = r"(0b[01]+|0x[0-9a-f]+|0o[0-7]+|\d+)"
    for pat, op, sym in ops:
        m = re.match(rf"^{tok}\s*(?:{pat})\s*{tok}(?:\s+(?:bit\s+[aà]\s+bit|bitwise|en\s+binaire|in\s+binary))?$", low)
        if not m:
            continue
        a, b = _int_token(m.group(1)), _int_token(m.group(2))
        if op in ("and", "or") and not re.search(r"0b|0x|bit|binaire|binary|&|\|", low):
            return False                     # « 12 and 5 » is not obviously bitwise: leave it to the other handlers
        if op in ("shl", "shr"):
            if b > 4096:
                raise ParseError(T("Décalage trop grand."))
            r = a << b if op == "shl" else a >> b
        else:
            r = {"xor": a ^ b, "and": a & b, "or": a | b}.get(op)
            if op in ("nand", "nor"):
                w = max(a.bit_length(), b.bit_length(), 1)
                r = (~(a & b) if op == "nand" else ~(a | b)) & ((1 << w) - 1)
        w = max(a.bit_length(), (b if op not in ("shl", "shr") else 0).bit_length(), r.bit_length(), 1)
        res.interpretation(rf"\mathtt{{{m.group(1)}}}\ \mathrm{{{op.upper()}}}\ \mathtt{{{m.group(2)}}}", f"{m.group(1)} {op.upper()} {m.group(2)}")
        res.add(T("Résultat"), [item(latex=str(r), text=str(r)),
                                item(latex=rf"{format(r, 'b')}_2", text=f"{format(r, 'b')} (base 2)"),
                                item(latex=rf"\mathrm{{{format(r, 'X')}}}_{{16}}", text=f"{format(r, 'X')} (base 16)")], primary=True)
        if op in ("shl", "shr"):
            res.add(T("Calcul"), item(latex=rf"{format(a, 'b')}_2\ {'≪' if op == 'shl' else '≫'}\ {b} = {format(r, 'b')}_2",
                                      text=f"{format(a, 'b')} {sym} {b} = {format(r, 'b')}"))
        else:
            rows = [_bits(a, w), _bits(b, w), _bits(r, w)]
            res.add(T("Calcul bit à bit"), item(latex=r"\begin{array}{rl} & \mathtt{" + rows[0] + r"} \\ \mathrm{" + op.upper() + r"} & \mathtt{"
                                                + rows[1] + r"} \\ \hline = & \mathtt{" + rows[2] + r"} \end{array}",
                                                text=f"{rows[0]} {op.upper()} {rows[1]} = {rows[2]}"))
        return True
    # two's complement: « complément à deux de -5 sur 8 bits », « two's complement of -5 in 8 bits »
    m = (re.match(r"^(?:le\s+)?compl[eé]ment\s+[aà]\s+(?:deux|2)\s+(?:de\s+|d'\s*)?(-?\d+)(?:\s+(?:sur|en|avec)\s+(\d+)\s*bits?)?$", low)
         or re.match(r"^(-?\d+)\s+en\s+compl[eé]ment\s+[aà]\s+(?:deux|2)(?:\s+(?:sur|en|avec)\s+(\d+)\s*bits?)?$", low)
         or re.match(r"^(?:the\s+)?two'?s[- ]complement\s+(?:of\s+|representation\s+of\s+)?(-?\d+)(?:\s+(?:in|on|with|using)\s+(\d+)[- ]?bits?)?$", low)
         or re.match(r"^(-?\d+)\s+(?:in|as)\s+two'?s[- ]complement(?:\s+(?:in|on|with|using)\s+(\d+)[- ]?bits?)?$", low))
    if m:
        v = int(m.group(1))
        width = int(m.group(2)) if m.group(2) else next((w for w in (8, 16, 32, 64, 128) if -(1 << (w - 1)) <= v < (1 << (w - 1))), None)
        if width is None or width > 256 or not -(1 << (width - 1)) <= v < (1 << (width - 1)):
            raise ParseError(T("%(v)s ne tient pas sur %(w)s bits en complément à deux (de %(lo)s à %(hi)s).", v=v, w=width or "?",
                               lo=-(1 << ((width or 8) - 1)), hi=(1 << ((width or 8) - 1)) - 1))
        code = _bits(v, width)
        res.interpretation(T(r"\text{complément à deux de } %(v)s \text{ sur %(w)s bits}", v=v, w=width),
                           T("complément à deux de %(v)s sur %(w)s bits", v=v, w=width))
        res.add(T("Résultat"), [item(latex=rf"\mathtt{{{code}}}", text=code),
                                item(latex=rf"\mathrm{{{format(v & ((1 << width) - 1), 'X').zfill(width // 4)}}}_{{16}}",
                                     text=f"{format(v & ((1 << width) - 1), 'X').zfill(width // 4)} (base 16)")], primary=True)
        if v < 0:
            pos = _bits(-v, width)
            inv = "".join("1" if c == "0" else "0" for c in pos)
            res.add(T("Méthode"), [item(latex=rf"|{v}| = {-v} = \mathtt{{{pos}}}", text=f"|{v}| = {pos}", caption=T("valeur absolue en binaire")),
                                   item(latex=rf"\mathtt{{{inv}}}", text=inv, caption=T("on inverse tous les bits")),
                                   item(latex=rf"\mathtt{{{inv}}} + 1 = \mathtt{{{code}}}", text=f"{inv} + 1 = {code}", caption=T("on ajoute 1"))])
            res.add(T("Vérification"), item(latex=rf"2^{{{width}}} - {-v} = {(1 << width) + v}", text=f"2^{width} − {-v} = {(1 << width) + v}",
                                            caption=T("valeur du code lu sans signe")))
        res.add(T("Plage"), note(T("Sur %(w)s bits : de %(lo)s à %(hi)s.", w=width, lo=-(1 << (width - 1)), hi=(1 << (width - 1)) - 1)))
        return True
    # hexadecimal arithmetic: « FF + 1 en hexadécimal »
    m = re.match(r"^(.+?)\s+(?:en\s+hexad[eé]cimal|en\s+hexa|en\s+base\s+16|in\s+hex(?:adecimal)?|in\s+base\s+16)$", q, re.I)
    if m and re.fullmatch(r"[0-9A-Fa-f\s+\-*/()]+", m.group(1)) and re.search(r"[A-Fa-f]", m.group(1)) and re.search(r"[+\-*/]", m.group(1)):
        expr = re.sub(r"[0-9A-Fa-f]+", lambda t: str(int(t.group(0), 16)), m.group(1))
        v = parse_math(expr)
        if not v.is_Integer:
            raise ParseError(T("Le résultat n'est pas entier."))
        shown = m.group(1).upper()
        res.interpretation(rf"\mathrm{{{shown}}}\ (\text{{{T('base 16')}}})", f"{shown} ({T('base 16')})")
        sign, a = ("-" if v < 0 else ""), abs(int(v))
        res.add(T("Résultat"), [item(latex=rf"\mathrm{{{sign}{format(a, 'X')}}}_{{16}}", text=f"{sign}{format(a, 'X')} (base 16)"),
                                item(latex=rf"{v}_{{10}}", text=f"{v} (base 10)"),
                                item(latex=rf"{sign}{format(a, 'b')}_2", text=f"{sign}{format(a, 'b')} (base 2)")], primary=True)
        res.add(T("En base 10"), item(latex=tex(parse_display(expr)) + f" = {v}", text=f"{expr} = {v}"))
        return True
    return False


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


def _r10_planes(low, res):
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
    res.interpretation(r"\cap\ ".join(rf"\{{{s_}\}}\ " for s_ in shown).strip(), " ∩ ".join(parts))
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


def _r10_sphere(low, res):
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


def _r10_line_integral(q, low, res):
    m = (re.match(r"^(?:l'\s*)?int[eé]grale\s+curviligne\s+(?:de\s+)?(?P<f>.+?)\s+(?:sur|le\s+long\s+(?:du|de\s+la|de)|selon)\s+(?P<c>.+)$", low)
         or re.match(r"^(?:the\s+)?line\s+integral\s+(?:of\s+)?(?P<f>.+?)\s+(?:along|over|on|around)\s+(?P<c>.+)$", low))
    if not m:
        return False
    t = Symbol("t", real=True)
    X = [Symbol(v) for v in "xyz"]
    curve = m.group("c").strip()
    path = None                      # (list of coordinates in t, t0, t1, description latex)
    num = r"(-?\d+(?:\.\d+)?(?:/\d+)?)"
    pt = rf"\(\s*{num}\s*,\s*{num}(?:\s*,\s*{num})?\s*\)"
    ms = re.match(rf"^(?:le\s+|the\s+)?(?:segment|line\s+segment|straight\s+line)\s+(?:de|from|joining|entre)\s+{pt}\s+(?:à|a|to|and|et)\s+{pt}$", curve)
    if ms:
        A = [sp.Rational(g) for g in ms.groups()[:3] if g is not None]
        B = [sp.Rational(g) for g in ms.groups()[3:] if g is not None]
        if len(A) != len(B):
            raise ParseError(T("Les deux extrémités doivent avoir le même nombre de coordonnées."))
        path = ([a + (b - a) * t for a, b in zip(A, B)], 0, 1)
    mc = re.match(r"^(?:le\s+|the\s+)?(?:cercle\s+unit[eé]|unit\s+circle|cercle\s+de\s+centre\s+(?:o|\(0,\s*0\))\s+et\s+de\s+rayon\s+(\d+(?:\.\d+)?)|"
                  r"circle\s+(?:of\s+radius|with\s+radius)\s+(\d+(?:\.\d+)?)(?:\s+(?:centered|centred)\s+at\s+(?:the\s+)?origin)?)"
                  r"(?:\s*\((?:sens\s+direct|sens\s+trigonom[eé]trique|counterclockwise|anticlockwise)\))?$", curve)
    if mc:
        R = sp.Rational(mc.group(1) or mc.group(2) or 1)
        path = ([R * sp.cos(t), R * sp.sin(t)], 0, 2 * sp.pi)
    mp_ = re.match(r"^(?:la\s+courbe\s+|the\s+curve\s+)?x\s*=\s*(.+?)\s*,\s*y\s*=\s*(.+?)(?:\s*,\s*z\s*=\s*(.+?))?\s*,?\s*(?:pour\s+|for\s+)?t\s*"
                   r"(?:de|from|=|∈|in)\s*\[?\s*(.+?)\s*(?:à|a|to|\.\.|,|;)\s*(.+?)\]?$", curve)
    if mp_:
        coords = [parse_math(g, exclude={"t"}).subs(Symbol("t"), t) for g in mp_.groups()[:3] if g]
        path = (coords, parse_math(mp_.group(4)), parse_math(mp_.group(5)))
    mg = re.match(rf"^(?:la\s+courbe\s+|the\s+curve\s+|la\s+parabole\s+|the\s+parabola\s+)?y\s*=\s*(.+?)\s+(?:de|from)\s+(?:(?:x\s*=\s*)?{num}|{pt})\s+(?:à|a|to)\s+(?:(?:x\s*=\s*)?{num}|{pt})$", curve)
    if mg and path is None:
        g = parse_math(mg.group(1)).subs(Symbol("x"), t)
        a = sp.Rational(mg.group(2) or mg.group(3))
        b = sp.Rational(mg.group(6) or mg.group(7))
        path = ([t, g], a, b)
    if path is None:
        raise ParseError(T("Chemin non reconnu : un segment « de (0,0) à (1,2) », le cercle unité, une courbe « x = cos t, y = sin t, t de 0 à 2π » "
                           "ou un graphe « y = x^2 de x = 0 à 1 »."))
    coords, t0, t1 = path
    dim = len(coords)
    sub = {X[i]: coords[i] for i in range(dim)}
    body = m.group("f").strip()
    mds = re.match(r"^(.+?)\s*(?:\*\s*)?ds$", body)
    if mds:                                   # scalar: ∫ f ds
        f = parse_math(mds.group(1))
        speed = sp.sqrt(sum(sp.diff(c, t) ** 2 for c in coords))
        integrand = sp.simplify(f.subs(sub) * speed)
        kind_l, kind_t = rf"\int_C {tex(f)}\, ds", f"∫_C {txt(f)} ds"
    else:                                     # vector: ∫ P dx + Q dy (+ R dz)
        comps = [sp.Integer(0)] * 3
        bits = re.split(r"(?<![A-Za-z_])d([xyz])\b", body)
        if len(bits) < 3 or bits[-1].strip():
            raise ParseError(T("Écrivez le champ sous la forme « P dx + Q dy », par ex. « y dx + x dy », ou « f ds »."))
        for k in range(0, len(bits) - 1, 2):
            coef_txt = bits[k].strip().rstrip("*").strip()
            sign = 1
            if k and coef_txt[:1] in "+-":
                sign, coef_txt = (-1 if coef_txt[0] == "-" else 1), coef_txt[1:].strip()
            coef = parse_math(coef_txt) if coef_txt not in ("", "+") else sp.Integer(1)
            if coef_txt == "-":
                coef = sp.Integer(-1)
            comps["xyz".index(bits[k + 1])] += sign * coef
        if any(comps[i] != 0 for i in range(dim, 3)) or dim < 2:
            raise ParseError(T("Le champ et le chemin n'ont pas la même dimension."))
        comps = comps[:dim]
        integrand = sp.simplify(sum(comps[i].subs(sub) * sp.diff(coords[i], t) for i in range(dim)))
        kind_l = r"\int_C " + " + ".join(rf"{paren_tex(comps[i])}\, d{'xyz'[i]}" for i in range(dim) if comps[i] != 0)
        kind_t = "∫_C " + " + ".join(f"{'(' + txt(comps[i]) + ')' if comps[i].is_Add else txt(comps[i])} d{'xyz'[i]}" for i in range(dim) if comps[i] != 0)
    with time_limit(8):
        val = sp.simplify(sp.integrate(integrand, (t, t0, t1)))
    res.interpretation(kind_l + rf"\quad \text{{{T('le long de')} }} C", kind_t + f" {T('le long de')} C")
    res.add(T("Paramétrage de C"), item(latex=r"\begin{cases} " + r" \\ ".join(f"{'xyz'[i]}(t) = {tex(coords[i])}" for i in range(dim)) +
                                         rf" \end{{cases}}\quad t \in [{tex(t0)}, {tex(t1)}]",
                                         text=", ".join(f"{'xyz'[i]}(t) = {txt(coords[i])}" for i in range(dim)) + f", t ∈ [{txt(t0)}, {txt(t1)}]"))
    res.add(T("Intégrande en t"), item(latex=rf"{tex(integrand)}\, dt", text=f"{txt(integrand)} dt"))
    res.add(T("Résultat"), eq_item(Symbol("I"), val), primary=True)
    if not mds:
        F = comps
        curl0 = all(sp.simplify(sp.diff(F[j], X[i]) - sp.diff(F[i], X[j])) == 0 for i in range(dim) for j in range(i + 1, dim))
        if curl0:
            phi = sp.integrate(F[0], X[0])
            for i in range(1, dim):
                phi += sp.integrate(sp.simplify(F[i] - sp.diff(phi, X[i])), X[i])
            phi = sp.simplify(phi)
            res.add(T("Champ conservatif"), [note(T("Le champ dérive d'un potentiel : l'intégrale ne dépend que des extrémités.")),
                                             item(latex=rf"\varphi = {tex(phi)}", text=f"φ = {txt(phi)}")])
    return True


def _r10_infinite_product(low, res):
    m = (re.match(r"^(?:le\s+)?produit\s+infini\s+(?:de\s+|des\s+)?(.+?)\s+pour\s+([a-z])\s+(?:de|allant\s+de|=)\s+(.+?)(?:\s+(?:à|a|jusqu'à)\s+(?:oo|infini|∞))?$", low)
         or re.match(r"^(?:the\s+)?infinite\s+product\s+(?:of\s+)?(.+?)\s+(?:for\s+)?(?:from\s+)?([a-z])\s*(?:from|=)\s*(.+?)(?:\s+to\s+(?:oo|infinity|∞))?$", low))
    if not m:
        return False
    return handle_sum(f"{pick('produit de', 'product of')} {m.group(1)} {pick('pour', 'for')} {m.group(2)} {pick('de', 'from')} {m.group(3)} "
                      f"{pick('à', 'to')} oo", res)


def _r10_contour(q, low, res):
    m = (re.match(r"^(?:trace[rz]?\s+|tracer\s+|dessine[rz]?\s+)?(?:les\s+)?(?:courbes|lignes)\s+de\s+niveau\s+(?:de\s+|d'\s*|du\s+)?(?:la\s+fonction\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:plot\s+|draw\s+)?(?:the\s+)?(?:contour\s+plot|contour\s+lines|contours|level\s+curves|level\s+sets)\s+(?:of\s+)?(?:the\s+function\s+)?(.+)$", q, re.I))
    if not m:
        return False
    rest, var_name, lo, hi = extract_range(m.group(1).strip())
    rest = re.sub(r"^(?:f\s*\(\s*x\s*,\s*y\s*\)|z)\s*=\s*", "", rest)
    f = parse_math(rest)
    free = sorted(f.free_symbols, key=lambda s_: (_VAR_ORDER.index(s_.name) if s_.name in _VAR_ORDER else 99, s_.name))
    if len(free) != 2:
        raise ParseError(T("Les courbes de niveau demandent une fonction de deux variables, par ex. « courbes de niveau de x^2 - y^2 »."))
    xs, ys = free
    w = (float(parse_math(lo)), float(parse_math(hi))) if lo else (-3.0, 3.0)
    res.interpretation(tex(parse_display(rest)), rest)
    res.pod(T("Courbes de niveau"), lambda: plotting.grid_plot(xs, ys, f, "contour", w, w), budget=8, primary=True)
    res.add(T("Lecture"), note(T("Chaque courbe relie les points où %(f)s prend la même valeur ; l'échelle sous le tracé donne cette valeur "
                                 "d'après la couleur.", f=txt(f))))
    return True


def handle_round10(q, res):
    low = q.lower().replace("’", "'").strip()
    return (_r10_infinite_product(low, res) or _r10_sequences(q, low, res) or _r10_orthogonal(low, res) or _r10_special_values(low, res) or _r10_counting(low, res)
            or _r10_quantile(low, res) or _r10_chi_square(q, low, res) or _r10_friday13(low, res) or _r10_bits(q, low, res)
            or _r10_planes(low, res) or _r10_sphere(low, res) or _r10_line_integral(q, low, res) or _r10_contour(q, low, res))



# ================================================================== round 11: textbook exercises (lycée, first year)

def _r11_tuples(text):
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


def _r11_collinear(u, v):
    """(collinear?, latex, text) of the criterion: the cross product in space, the determinant in the plane."""
    if len(u) == 3:
        c = u.cross(v)
        lt, tt = _vt(c)
        return c == sp.zeros(3, 1), rf"\vec u \wedge \vec v = {lt}", f"u ∧ v = {tt}"
    d = u[0] * v[1] - u[1] * v[0]
    return d == 0, rf"\det(\vec u, \vec v) = {tex(u[0])} \times {paren_tex(v[1])} - {paren_tex(u[1])} \times {paren_tex(v[0])} = {tex(d)}", \
        f"det(u, v) = {txt(d)}"


def _r11_vectors(q, low, res):
    m = (re.match(r"^(?:les\s+)?(?:vecteurs\s+)?(.+?)\s+(?:sont-ils\s+|sont\s+ils\s+|sont\s+)?(colin[ée]aires|orthogonaux|perpendiculaires)$", low)
         or re.match(r"^(?:are\s+)?(?:the\s+)?(?:vectors\s+)?(.+?)\s+(?:are\s+)?(collinear|colinear|parallel|orthogonal|perpendicular)$", low))
    if m and m.group(1).count("(") == 2:
        vs = _r11_tuples(m.group(1))
        if not vs or len(vs) != 2 or len(vs[0]) != len(vs[1]):
            raise ParseError(T("Deux vecteurs de même dimension sont attendus, par ex. « (1, 2, 3) et (2, 4, 6) »."))
        u, v = vs
        (ul, ut), (vl, vt) = _vt(u), _vt(v)
        res.interpretation(rf"\vec u = {ul},\quad \vec v = {vl}", f"u = {ut}, v = {vt}")
        if re.match(r"colin|collin|parallel", m.group(2)):
            ok, lt, tt = _r11_collinear(u, v)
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
        ps = _r11_tuples(m.group(1))
        if not ps or len(ps) != 3 or len({len(p) for p in ps}) != 1:
            raise ParseError(T("Trois points de même dimension sont attendus, par ex. « (1, 2, 3), (2, 3, 4), (3, 4, 5) »."))
        A, B, C = ps
        res.interpretation(", ".join(_vt(p)[0] for p in ps), ", ".join(_vt(p)[1] for p in ps))
        ok, lt, tt = _r11_collinear(B - A, C - A)
        res.add(T("Résultat"), note(T("Oui : les trois points sont alignés.") if ok else T("Non : les trois points ne sont pas alignés.")),
                primary=True)
        res.add(T("Vecteurs"), [item(latex=rf"\vec u = \overrightarrow{{AB}} = {_vt(B - A)[0]}", text=f"AB = {_vt(B - A)[1]}"),
                                item(latex=rf"\vec v = \overrightarrow{{AC}} = {_vt(C - A)[0]}", text=f"AC = {_vt(C - A)[1]}")])
        res.add(T("Critère"), item(latex=lt, text=tt, caption=T("A, B, C alignés si et seulement si AB et AC sont colinéaires")))
        return True
    return False


def _r11_planes(q, low, res):
    m = (re.match(r"^(?:(?:l'|une\s+)?[ée]quation\s+(?:cart[ée]sienne\s+)?(?:du|d'un)\s+)?plan\s+passant\s+par\s+(?:le\s+point\s+)?(.+?)\s+"
                  r"(?:de|et\s+de|ayant\s+pour|admettant\s+pour|et\s+orthogonal\s+au)\s+(?:vecteur\s+)?normal\s*(?:le\s+vecteur\s+)?(.+)$", low)
         or re.match(r"^(?:(?:the\s+)?equation\s+of\s+)?(?:the\s+|a\s+)?plane\s+(?:through|passing\s+through|containing)\s+(?:the\s+point\s+)?(.+?)\s+"
                     r"(?:with|and)\s+(?:the\s+)?normal(?:\s+vector)?\s+(.+)$", low))
    if m:
        P, N = _r11_tuples(m.group(1)), _r11_tuples(m.group(2))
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


def _r11_complex_locus(q, low, res):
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


def _r11_integrals(q, low, res):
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


def _r11_sums(q, low, res):
    m = (re.match(r"^(?:la\s+)?somme\s+de\s+la\s+s[ée]rie\s+(?:de\s+terme\s+g[ée]n[ée]ral\s+)?(?:[a-z]_?\{?n\}?\s*=\s*)?(.+?)"
                  r"(?:\s*,?\s+(?:pour\s+)?n\s*(?:≥|>=)\s*(\d+))?$", q, re.I)
         or re.match(r"^(?:the\s+)?sum\s+of\s+the\s+series\s+(?:with\s+general\s+term\s+)?(.+?)(?:\s*,?\s+(?:for\s+)?n\s*(?:≥|>=)\s*(\d+))?$", q, re.I))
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
        res.add(T("Méthode"), [note(g.get("why") or ""),
                               item(latex=rf"\sum_{{k=0}}^{{{N}}} {paren_tex(u.subs(n, Symbol('k')))} = {tex(total)}",
                                    text=f"Σ(k=0..{N}) {('(%s)' if u.is_Add else '%s') % txt(u.subs(n, Symbol('k')))} = {txt(total)}",
                                    caption=T("%(c)s termes", c=N + 1))]
                + ([note(T("Somme des termes d'une suite %(k)s : nombre de termes × (premier + dernier) / 2.", k=kind_txt))]
                   if g["kind"] == "arith" else
                   [note(T("Somme des termes d'une suite %(k)s : premier terme × (1 − q^nombre de termes) / (1 − q).", k=kind_txt))]
                   if g["kind"] == "geo" else []))
        return True
    return False


def _r11_numbers(q, low, res):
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


def _lang_is_fr():
    return pick(True, False)


_CARD_KIND = [(r"as|aces?", 4, 4), (r"rois?|kings?", 4, 4), (r"dames?|reines?|queens?", 4, 4), (r"valets?|jacks?", 4, 4),
              (r"c(?:oe|œ)urs?|hearts?|piques?|spades?|carreaux|diamonds?|tr[èe]fles?|clubs?", 13, 8),
              (r"figures?|face\s+cards?", 12, 12), (r"cartes\s+rouges|red\s+cards|cartes\s+noires|black\s+cards", 26, 16)]


def _r11_counting(q, low, res):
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
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+mots\s+de\s+(\d+)\s+lettres(\s+distinctes)?\s+(?:avec|sur|form[ée]s\s+avec|[àa]\s+partir\s+de|dans)\s+"
                  r"(?:l'|un\s+)?alphabet\s+(?:de\s+|à\s+)?(\d+)\s+lettres(\s+sans\s+r[ée]p[ée]tition)?$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+(\d+)[- ]letter\s+words(\s+with\s+distinct\s+letters)?\s+(?:from|over|with|using)\s+(?:an?\s+|the\s+)?"
                     r"(\d+)[- ]letter\s+alphabet(\s+without\s+repetition)?$", low))
    if m:
        k_, n_ = int(m.group(1)), int(m.group(3))
        distinct = bool(m.group(2) or m.group(4))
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


def _r11_probability(q, low, res):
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
    m = (re.match(r"^(?:l')?in[ée]galit[ée]\s+de\s+bienaym[ée][- ]tch[ée]bych(?:e|ev)f?\s+(?:avec|pour|si)\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:bienaym[ée][- ])?chebyshev(?:'s)?\s+inequality\s+(?:with|for|if)\s+(.+)$", low))
    if m:
        txt_ = m.group(1)
        mv = re.search(r"(?:v\s*\(\s*x\s*\)|var\s*\(\s*x\s*\)|variance)\s*=\s*([\d./]+)", txt_)
        ms = re.search(r"(?:σ|sigma|[ée]cart[- ]type|standard\s+deviation)\s*=\s*([\d./]+)", txt_)
        ma = re.search(r"(?:\ba|\bt|\bε|epsilon|\bk)\s*=\s*([\d./]+)", txt_)
        me = re.search(r"(?:e\s*\(\s*x\s*\)|esp[ée]rance|mean|μ|mu)\s*=\s*(-?[\d./]+)", txt_)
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


def _r11_rates(q, low, res):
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


def _r11_factor_over(q, low, res):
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


def _r11_approx_root(q, low, res):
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


def _r11_aux_sequence(q, low, res):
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


def _subscripts_to_text(q):
    """u_{n+1} -> u_n+1 written as « u_{n+1} » kept, u(n) -> u_n: one spelling for the regexes above."""
    q = re.sub(r"(?<![A-Za-z_])([a-z])\s*\(\s*n\s*\+\s*1\s*\)", r"\1_{n+1}", q)
    return re.sub(r"(?<![A-Za-z_])([a-z])\s*\(\s*n\s*\)", r"\1_n", q)


def handle_round11(q, res):
    low = q.lower().replace("’", "'").strip()
    return bool(_r11_vectors(q, low, res) or _r11_planes(q, low, res) or _r11_complex_locus(q, low, res) or _r11_integrals(q, low, res)
                or _r11_sums(q, low, res) or _r11_numbers(q, low, res) or _r11_counting(q, low, res) or _r11_probability(q, low, res)
                or _r11_rates(q, low, res) or _r11_factor_over(q, low, res) or _r11_approx_root(q, low, res)
                or _r11_aux_sequence(q, low, res))


HANDLERS = [
    handle_temperature,
    handle_greeting,
    handle_geography,
    handle_out_of_scope,
    handle_round10,
    handle_round11,
    handle_number_theory_extras,
    handle_counting_extras,
    handle_statistics_more,
    handle_everyday_r9,
    handle_r9_misc,
    handle_everyday_more,
    handle_everyday_extras,
    handle_probability_extras,
    handle_math_constant,
    handle_physics,
    handle_physics_more,
    handle_element,
    handle_solutions,
    handle_constant,
    handle_chemistry,
    handle_roman_input,
    handle_trig_extras,
    handle_angle_conversion,
    handle_logic,
    handle_sets,
    handle_repeating,
    handle_number_conversions,
    handle_date_extras,
    handle_dates,
    handle_geometry_extras,
    handle_analytic_geometry,
    handle_triangle_sides,
    handle_polygon_angles,
    handle_line_tools,
    handle_geometry,
    handle_photon,
    handle_compound_interest,
    handle_loan,
    handle_present_value,
    handle_fraction_of,
    handle_percentages,
    handle_rounding,
    handle_vector_field,
    handle_parametric_surface,
    handle_linear_programming,
    handle_analysis_more,
    handle_extremum,
    handle_area_under,
    handle_area_between,
    handle_revolution,
    handle_mean_value,
    handle_equivalent,
    handle_analysis_extras,
    handle_series_convergence,
    handle_radius,
    handle_nth_derivative,
    handle_variations,
    handle_newton,
    handle_quadrature,
    handle_algebra_extras,
    handle_discriminant,
    handle_linear_algebra_more,
    handle_matrix_equation,
    handle_projection,
    handle_special_matrix,
    handle_linear_algebra_extras,
    handle_matrix_extras,
    handle_complex_parts,
    handle_nth_roots,
    handle_quartiles,
    handle_coins,
    handle_confidence_interval,
    handle_covariance,
    handle_multivariable,
    handle_multiple_integral,
    handle_multivariate_series,
    handle_fourier_series,
    handle_sequences,
    handle_polynomial_tools,
    handle_function_definition,
    handle_ode_system,
    handle_ode,
    handle_recurrence,
    handle_arithmetic_extras,
    handle_integer_functions,
    handle_digits,
    handle_derivative,
    handle_integral,
    handle_limit,
    handle_first_sums,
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
    handle_stats_extras,
    handle_statistics,
    handle_probability,
    handle_counting,
    handle_integral_transforms,
    handle_full_study,
    handle_function_extras,
    handle_function_study,
    handle_matrix_command,
    handle_bases,
    handle_number_phrases,
    handle_number_extras,
    handle_algebra_commands,
    handle_transform,
    handle_solve,
    handle_units,
    handle_number_property,
    handle_place_card,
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
    (r"sous\s+(?:sa\s+)?forme\s+canonique|in\s+vertex\s+form", "forme canonique"),
    (r"simplifi[eé]e?s?|sous\s+forme\s+simplifi[eé]e|simplified|in\s+simplest\s+form", "simplifier"),
    (r"factoris[eé]e?s?|factored|factori[sz]ed|en\s+facteurs(?:\s+premiers)?|in\s+factored\s+form", "factoriser"),
    (r"d[eé]velopp[eé]e?s?|expanded", "développer"),
]


def _suffix_command(q):
    """'sqrt(8) simplifié' -> 'simplifier sqrt(8)'."""
    for pat, cmd in _SUFFIX_CMDS:
        m = re.match(rf"^(.+?)[\s,]+(?:{pat})\s*$", q, re.I)
        if m and not re.match(r"^\s*(?:simplif|factor|d[eé]velop|expand)", m.group(1), re.I):
            body = re.sub(r"^(?:mettre|mets|mettez|[eé]crire|put|write)\s+", "", m.group(1), flags=re.I)
            return f"{cmd} {body}"
    return q


def _run_handlers(q, res):
    """Run the handlers on ``q``; returns the error, hint or warning to report (empty if none)."""
    status = {}
    try:
        with time_limit(TOTAL_BUDGET):
            for handler in HANDLERS:
                if handler(q, res):
                    break
    except ParseError as exc:
        status["error"] = str(exc)
        status["hint"] = examples_hint()
    except Timeout:
        status["warning"] = T("Le calcul a été interrompu car il prenait trop de temps.")
    except RecursionError:
        status["error"] = T("Expression trop complexe.")
    except Exception as exc:  # pragma: no cover - last resort
        status["error"] = T("Erreur interne : %(e)s", e=type(exc).__name__)
        status["hint"] = examples_hint()
    return status


def _has_result(res):
    return any(p["title"] != T("Interprétation") for p in res.pods)


# Textbook wording, tried only when the query as typed is not understood. Order matters: each rule sees the previous ones' output.
_EXERCISE_RULES = [
    # « Soit f la fonction définie sur R par f(x) = … », « Soit (u_n) la suite définie par … », « Soit f(x) = … »
    (r"^soit\s+(?:la\s+fonction\s+)?[a-z]\s+(?:la\s+fonction\s+)?d[ée]finie\s+(?:sur\s+\S+\s+)?par\s*:?\s*", ""),
    (r"^soit\s+(?:la\s+suite\s+)?\(?\s*[a-z]\s*(?:_\s*\{?\s*n\s*\}?|\(\s*n\s*\))\s*\)?\s+(?:la\s+suite\s+)?d[ée]finie\s+"
     r"(?:pour\s+tout\s+(?:entier\s+)?(?:naturel\s+)?n\s+)?(?:par\s*)?:?\s*", ""),
    (r"^soit\s+", ""),
    # « … . Calculer f'(x) » -> « …, f'(x) »
    (r"^(.+?=.+?)\s*[.;]\s+(?:(?:calcule[rz]?|d[ée]termine[rz]?|donne[rz]?|en\s+d[ée]duire|compute|find)\s+)?"
     r"(?:la\s+|le\s+|les\s+|the\s+)?(.+)$", r"\1, \2"),
    # « u_0 = 1 et u_{n+1} = … »
    (r"\s+(?:et|and)\s+(?=[a-zA-Z](?:_\{?[\w+\-]+\}?|\s*\([^()]*\))\s*=)", ", "),
    (r"\s+(?:with|avec)\s+(?=[a-z]'*\s*\(\s*-?\d)", ", "),
    # « résoudre dans R l'équation … » -> « résoudre … dans R »
    (r"^(r[ée]soudre|solve|factori[sz]e[rz]?|factor)\s+(?:dans|sur|over|in)\s+(ℝ|ℂ|ℤ|ℕ|R|C|Z|N)\b\s*:?\s*(.+)$", r"\1 \3 dans \2"),
    (r"^(r[ée]soudre|solve|factori[sz]e[rz]?|factor|d[ée]velopper|expand|simplifier|simplify|d[ée]river|differentiate)\s+"
     r"(?:l'\s*(?:[ée]quation|in[ée]quation|expression)|le\s+(?:trin[ôo]me|polyn[ôo]me)|la\s+fonction|"
     r"the\s+(?:equation|inequality|polynomial|expression|function))\s*:?\s*", r"\1 "),
    (r"\b(de|of)\s+(?:la\s+matrice|the\s+matrix)\s+", r"\1 "),
    (r"\bdu\s+(?:vecteur|trin[ôo]me|polyn[ôo]me)\s+", "de "),
    # leading verbs and articles
    (r"^(?:d[ée]termine[rz]?|dresse[rz]?|donne[rz]?|calcule[rz]?|trouve[rz]?|[ée]tablir|exprime[rz]?|"
     r"find|determine|compute|evaluate|calculate|give)\s+", ""),
    (r"^[ée]tudie[rz]?\s+(?=(?:la\s+|les\s+|le\s+|l')?(?:variations?|convexit|signe|parit|sens|limite|d[ée]riv|continuit))", ""),
    (r"^(?:(?:la|le|les|une?|des|the|an?|all(?:\s+the)?)\s+|l'\s*)", ""),
    (r"^montre[rz]?\s+que\s+(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+est\s+(?:strictement\s+)?"
     r"(?:croissante|d[ée]croissante|monotone)(?:\s+sur\s+.+)?$", r"variations de \1"),
    # « dérivée de f(x) = … », « variations de f définie sur R par f(x) = … »
    (r"^((?:d[ée]riv[ée]e|d[ée]river|derivative|differentiate|primitive|antiderivative|int[ée]grale|integral|limite|limit|"
     r"variations|tableau\s+de\s+variations|convexit[ée]|racines|roots|z[ée]ros|zeros|sens\s+de\s+variation|signe|"
     r"(?:ensemble|domaine)\s+de\s+d[ée]finition|domain|range|parit[ée]|p[ée]riode|period|(?:fonction\s+)?r[ée]ciproque|inverse|"
     r"maximum|minimum|extrema|extremums?|critical\s+points|points\s+critiques|inflection\s+points|points?\s+d'inflexion)"
     r"(?:\s+(?:de|of|d'))?)\s*(?:la\s+fonction\s+|the\s+function\s+)?[a-z]\s*\(\s*x\s*\)\s*=\s*", r"\1 "),
    (r"\b[a-z]\s+(?:la\s+fonction\s+)?d[ée]finie\s+(?:sur\s+\S+\s+)?par\s+[a-z]\s*\(\s*x\s*\)\s*=\s*", ""),
    (r"\s+(?:selon|suivant|en\s+fonction\s+de)\s+les\s+valeurs\s+de\s+[a-z]$", ""),
    (r"\s+avec\s+les\s+formules\s+d'euler$", ""),
    # « sur ]-π, π] »: the interval solver reads brackets the usual way
    (r"\b(sur|dans|on|in|over)\s+\]\s*", r"\1 ["),
    (r"(\[[^\[\]]+)\[\s*$", r"\1]"),
    # integrals
    (r"^int[ée]grale\s+impropre\b", "intégrale"),
    (r"^(int[ée]grale\s+.+?)\s+converge(?:-t-elle)?$", r"\1"),
    (r"^int[ée]gration\s+par\s+parties\s+(?:de\s+|d')?(.+)$", r"primitive de \1 étape par étape"),
    # sequences
    (r"^([a-z])_?\{?n\}?\s*=\s*(.+?)\s*,\s*(?:limite|limit)$", r"limite de \2 quand n tend vers oo"),
    (r"^([a-z])_?\{?n\}?\s*=\s*(.+?)\s*,\s*(?:sens\s+de\s+variation|variations?|monotonie)$", r"la suite \1_n = \2 est-elle croissante"),
    (r"^somme\s+des\s+entiers(?:\s+naturels)?\s+de\s+(\S+)\s+(?:à|a)\s+(\S+)$", r"somme de k pour k de \1 à \2"),
    (r"^somme\s+des\s+(\S+)\s+premiers\s+entiers(?:\s+naturels)?(?:\s+non\s+nuls)?$", r"somme de k pour k de 1 à \1"),
    (r"^sum\s+of\s+(?:the\s+)?integers\s+from\s+(\S+)\s+to\s+(\S+)$", r"sum of k for k from \1 to \2"),
    # probability and statistics
    (r"^on\s+lance\s+(\d+)\s+fois\s+une\s+pi[èe]ce(?:\s+(?:de\s+monnaie|[ée]quilibr[ée]e))*\s*,?\s*(?:quelle\s+est\s+la\s+)?"
     r"probabilit[ée]\s+d'obtenir\s+(?:exactement\s+)?(\d+)\s+(piles?|faces?)$", r"probabilité d'obtenir \2 \3 sur \1 lancers"),
    (r"^(?:esp[ée]rance|variance|[ée]cart[- ]type|mean|expected\s+value|standard\s+deviation)\s+(?:de\s+|of\s+)"
     r"(?:la\s+loi\s+(?:binomiale|normale|de\s+poisson|g[ée]om[ée]trique)\s+|(?:the\s+)?(?:binomial|normal|poisson)\s+(?:distribution\s+)?)?"
     r"(?:X\s*~\s*)?([BNPG])\s*(\(.+\))$", r"X ~ \1\2"),
    (r"^ajustement\s+affine\s+(?:par\s+(?:la\s+m[ée]thode\s+des\s+)?moindres\s+carr[ée]s\s+)?(?:de|des\s+points)\s+", "régression linéaire de "),
    # algebra
    (r"^produit\s+(?=\[\[)", ""),
    (r"^base\s+de\s+l'image\s+de\s+", "image de "),
    (r"^formule\s+du\s+bin[ôo]me\s+(?:pour|de)\s+", "développer "),
    (r"^ant[ée]c[ée]dents?\s+de\s+(.+?)\s+par\s+(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+)$", r"résoudre \2 = \1"),
    (r"^valeur\s+approch[ée]e\s+(?:de\s+la\s+solution|des\s+solutions|de\s+la\s+racine)\s+(?:de\s+|d')(.+?=.+?)"
     r"(?:\s+(?:à|a)\s+.+?\s+pr[èe]s)?$", r"résoudre numériquement \1"),
    (r"^(?:à|a)\s+partir\s+de\s+quel(?:le)?\s+(?:rang|entier|valeur\s+de\s+n|n)\s*(?:n\s*)?,?\s*(?:a-t-on\s+)?(.+)$", r"résoudre \1"),
    (r"^(?:solutions?|roots?|zeros?)\s+of\s+(.+)$", r"solve \1"),
    (r"^(?:une\s+)?repr[ée]sentation\s+param[ée]trique\s+(?:de\s+la\s+|d'une\s+)droite\b", "droite"),
    (r"^(?:a\s+)?parametric\s+(?:equations?|representation)\s+(?:of\s+)?(?:the\s+)?line\b", "line"),
    (r"^pour\s+quelles\s+valeurs\s+de\s+([a-z])\s*,?\s*(?:l'\s*[ée]quation\s+)?(.+?=.+?)\s+(?:a-t-elle|admet-elle|poss[èe]de-t-elle|"
     r"a|admet|poss[èe]de)\s+.*$", r"\2 selon \1"),
    (r"^for\s+which\s+values\s+of\s+([a-z])\s+does\s+(?:the\s+equation\s+)?(.+?=.+?)\s+have\s+.*$", r"\2 depending on \1"),
    (r"^gcd\s+of\s+(\d+)\s+and\s+(\d+)\s+and\s+(?:the\s+)?b[ée]zout\s+coefficients$", r"bezout coefficients of \1 and \2"),
]
_GEOMETRY_WORDS = re.compile(r"vecteur|vector|scalaire|vectoriel|colin[ée]aire|orthogon|align|plan\b|plane\b|droite|line\b|"
                             r"point|distance|milieu|midpoint|norme|norm\b|t[ée]tra[èe]dre|triangle|angle|projet|project", re.I)


def _exercise_rewrite(q):
    """« Résoudre dans R l'équation x^2 = 4 » -> « résoudre x^2 = 4 dans R », and similar textbook wordings."""
    s = q
    for _ in range(4):
        before = s
        for pat, rep_ in _EXERCISE_RULES:
            s = re.sub(pat, rep_, s, flags=re.I).strip()
        if _GEOMETRY_WORDS.search(s):          # u(1, 2, -1), A(1, 0, 0): named vectors and points
            s = re.sub(r"(?<![A-Za-z_])[A-Za-z](?:_?\d)?\s*(?=\(\s*-?[\d.]+(?:\s*[,;]\s*-?[\d./]+){1,2}\s*\))", "", s)
        if s == before:
            break
    return s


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
    status = _run_handlers(_suffix_command(q), res)
    if status.get("error") or (not status.get("warning") and not _has_result(res)):
        # textbook wording (« Résoudre dans R l'équation … », « Soit f(x) = … . Calculer f'(x) »): a second try, reworded
        q2 = _exercise_rewrite(q)
        if q2 != q:
            q2, steps2 = split_steps_request(q2)
            q2, numeric2 = split_numeric_request(q2)
            res2 = Result()
            res2.numeric = numeric or numeric2
            status2 = _run_handlers(_suffix_command(clean_query(q2)), res2)
            if not status2.get("error") and _has_result(res2):
                res, status = res2, status2
                if steps2:
                    out["show_steps"] = True
    out.update(status)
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
