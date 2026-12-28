"""What every handler shares: time limits, formatting of numbers and formulas, the Result being built, query cleanup
and small parsing helpers.
"""

from __future__ import annotations

import os
import re
import signal
import threading
import time
from contextlib import contextmanager

import sympy as sp
from sympy.printing.latex import LatexPrinter
from sympy import S, Symbol, oo

from .. import i18n
from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_top


TOTAL_BUDGET = 20.0


# ================================================================== timeouts

class Timeout(BaseException):  # not caught by generic "except Exception"
    pass


_deadlines: list[float] = []


def _time_scale():
    """SYMBOLIC_TIME_SCALE (1 to 10, default 1) multiplies every time limit. The limits are wall-clock ones: tools/run_tests.py
    sets 3, as its parallel test classes slow each other down; the server and the reference answers keep 1."""
    try:
        return min(max(float(os.environ.get("SYMBOLIC_TIME_SCALE", "1")), 1.0), 10.0)
    except ValueError:
        return 1.0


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
    deadline = time.monotonic() + seconds * _time_scale()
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

def _is_fraction(b):
    """An unevaluated quotient such as 3/4 or x/(y + 1): a product with a factor to a negative power."""
    return (b.is_Mul and any(a.is_Pow and a.exp.is_negative for a in b.args)) or (b.is_Pow and b.exp.is_negative)


class _LatexPrinter(LatexPrinter):
    """SymPy prints an unevaluated 2/(3/4) as \\frac{2}{3 \\cdot \\frac{1}{4}}: keep a fraction under a fraction bar whole."""

    def _print_Mul(self, expr):
        nested = [a for a in expr.args if a.is_Pow and a.exp == -1 and _is_fraction(a.base)]
        if not nested:
            return super()._print_Mul(expr)
        num = [a for a in expr.args if a not in nested]
        num = sp.S.One if not num else num[0] if len(num) == 1 else sp.Mul(*num, evaluate=False)
        den = nested[0].base if len(nested) == 1 else sp.Mul(*[a.base for a in nested], evaluate=False)
        return r"\frac{%s}{%s}" % (self._print(num), self._print(den))


def tex(e) -> str:
    if isinstance(e, str):
        return e
    out = _LatexPrinter({"ln_notation": True}).doprint(e)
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

    def add(self, title, content, primary=False, warn=False):
        if content is None or content == [] or content == {}:
            return None
        pod = {"title": title, "items": [], "primary": primary}
        if warn:
            pod["warn"] = True          # shown as a warning (orange border)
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

    def _budget(self, budget):
        """Once two computations have run out of time, the expression is hard for SymPy: the next ones get one second
        and a half each, so that a dozen nested sines answers in seconds rather than at the total time limit."""
        return min(budget, 1.5) if len(self.timed_out) + getattr(self, "steps_timed_out", 0) >= 2 else budget

    def pod(self, title, fn, budget=4.0, primary=False):
        """Compute a pod under a time budget; silently skip it on failure."""
        if time.monotonic() - self.start > (TOTAL_BUDGET - 1) * _time_scale():
            return None
        try:
            with time_limit(self._budget(budget)):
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
        if not pod or time.monotonic() - self.start > (TOTAL_BUDGET - 2) * _time_scale():
            return
        try:
            with time_limit(self._budget(budget)):
                tree = fn()
        except Timeout:
            self.steps_timed_out = getattr(self, "steps_timed_out", 0) + 1
            return
        except Exception:
            return
        if tree:
            pod["steps"] = st.flatten(tree)

    def interpretation(self, latex, text=None):
        self.add(T("Interprétation"), item(latex=_text_powers(latex), text=text or latex))


_SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_SUP_TEXT = re.compile(r"(?<=[A-Za-zµΩ°)])\^\(?(-?\d+)\)?")


def _sup(m):
    return m.group(1).translate(_SUP)


def _text_powers(latex):
    """« \\text{200 cm^3} » is a KaTeX error (no ^ in text mode): typed units with powers become « 200 cm³ »."""
    if "^" not in latex or r"\text{" not in latex:
        return latex
    return re.sub(r"\\text\{([^{}]*\^[^{}]*)\}", lambda m: r"\text{" + _SUP_TEXT.sub(_sup, m.group(1)) + "}", latex)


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


# words that mark a query written in French, whatever the interface language: its « 3,5 » are decimal numbers
_FRENCH_WORDS = re.compile(r"(?<![\w'])(?:de|des|du|à|au|aux|un|une|avec|dans|pour|sur|fois|est|et|les|le|la|quel|quelle|"
                           r"combien|calcule|calculer|calculez)(?![\w'])|(?<!\w)d'|[éèêàùç]")


def _english_numbers(q: str) -> str:
    """English number formats: « 1,000,000 », « 12,345.67 » (groups of three digits after commas); « 0,5 » typed
    for 0.5 next to an operator or stuck to a variable (« 0,5x + 1 », « 2^0,5 »). Numeric tuples such as
    gcd(12,180), (1,500) or [[1,2],[3,4]], runs such as 3,1,4 and lists such as « mean of 3,5 » stay as typed."""
    def in_tuple(pos):
        group = _enclosing_group(q, pos)
        return group is not None and _PURE_TUPLE.fullmatch(group) and not (
            re.fullmatch(r"\s*\d+,\d+\s*", group) and re.search(_UNARY_BEFORE, q[:pos]))

    q = re.sub(r"(?<![\w.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])",
               lambda m: m.group(0) if in_tuple(m.start()) else m.group(0).replace(",", ""), q)
    out, last = [], 0
    for m in re.finditer(r"(?<![\w.,])\d+(,)\d+(?![\d,.])", q):
        if in_tuple(m.start()):
            continue
        before, after = q[:m.start()].rstrip(), q[m.end():]
        if (before[-1:] and before[-1] in "+-*/^=<>") or re.match(r"\s*[+\-*/^=<>]|[a-zA-Z(]", after) or \
                re.search(_UNARY_BEFORE, q[:m.start()]):
            out.append(q[last:m.start(1)] + ".")
            last = m.end(1)
    return "".join(out) + q[last:]


def normalize_numbers(q: str) -> str:
    """French number formats: « 1 000 000 » -> 1000000 (groups of three digits); in French (interface or query),
    « 3,5 » -> 3.5 when the comma stands alone between two digits, outside numeric tuples such as (1,2), pgcd(12,18)
    or [[1,2],[3,4]] and runs such as 3,1,4,1; English formats otherwise (_english_numbers); « 30 degrés » -> 30°
    (not before Celsius or Fahrenheit)."""
    q = re.sub(r"(?<![\w.,])\d{1,3}(?: \d{3})+(?![\d])(?!\s*[,.]\d{3}\b)", lambda m: m.group(0).replace(" ", ""), q)
    if i18n.get_lang() != "fr" and not _FRENCH_WORDS.search(q):
        q = _english_numbers(q)
    else:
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
    # PGCD(48, 180), GCD(…), SIN(x): function names typed in capitals
    q = re.sub(r"\b(PGCD|PPCM|GCD|LCM|SIN|COS|TAN|LN|LOG|EXP|SQRT|ABS|ARCSIN|ARCCOS|ARCTAN)(?=\s*\()", lambda m: m.group(1).lower(), q)
    if re.search(r"morse|sudoku", q, re.I):
        q = re.sub(r"\s*\?+$", "", q)          # Morse code and sudoku grids end with dots: keep them
    elif not re.search(r"\d\s*(?:\.\.\.|…)$", q):
        q = re.sub(r"[?.!]+$", lambda m: "" if "!" not in m.group(0) else m.group(0), q).strip()
    prev = None
    while prev != q:
        prev = q
        q = _FILLER.sub("", q).strip()
    # « 17 fois 23 », « 12 plus 5 », « 100 divisé par 8 »: words between numbers
    q = re.sub(r"^(?:combien\s+(?:font|fait|vaut|valent)|que\s+vaut|how\s+much\s+is)\s+", "", q, flags=re.I)
    # a fraction next to a word operator is one operand: « 2 divisé par 3/4 » is 2/(3/4), not 2/3/4
    ops = r"fois|times|multipli[eé]\s+par|multiplied\s+by|divis[eé]\s+par|divided\s+by|over|plus|moins|minus"
    frac = r"\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?"
    q = re.sub(rf"(?<![\w.)/^])({frac})(?=\s+(?:{ops})\s+[\d(-])", r"(\1)", q, flags=re.I)
    q = re.sub(rf"(?<=[\d)])(\s+(?:{ops})\s+)({frac})(?![\w.(/^])", r"\1(\2)", q, flags=re.I)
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


# ================================================================== helpers shared by several topics

_SYM_TEXT = [(r"\\text\{([^{}]*)\}", r"\1"), (r"\\varepsilon", "ε"), (r"\\varphi", "φ"), (r"\\gamma", "γ"), (r"\\zeta", "ζ"),
             (r"\\sigma", "σ"), (r"\\hbar", "ħ"), (r"\\rho", "ρ"), (r"\\mu", "μ"), (r"\\oplus", "⊕"), (r"\\odot", "☉"),
             (r"\\infty", "∞"), (r"_\{([^{}]*)\}", r"_\1")]


def _sym_text(latex):
    """Plain-text form of a constant's LaTeX symbol: \\varepsilon_0 -> ε_0."""
    for a, b in _SYM_TEXT:
        latex = re.sub(a, b, latex)
    return latex


_INTEG = (r"(?:definite\s+|indefinite\s+)?(?:integrate|integral|int[eé]grale(?:\s+(?:d[eé]finie|ind[eé]finie))?|"
          r"int[eé]grer|int[eé]gre|primitive|antiderivative|anti-derivative|∫)")


_SERIES = (r"(?:(?:taylor|maclaurin|laurent|power)\s+(?:series|expansion|polynomial)(?:\s+expansion)?|taylor|maclaurin|"
           r"polyn[oô]me\s+de\s+(?:taylor|maclaurin)|"
           r"series(?:\s+expansion)?|s[eé]rie(?:\s+de\s+(?:taylor|maclaurin|laurent))?|"
           r"d[eé]veloppement\s+(?:limit[eé]|en\s+s[eé]rie(?:\s+enti[eè]re)?|de\s+taylor)|dl)")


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


def _strip_solve(q):
    m = _cmd(q, _SOLVE)
    return m.group(1).strip() if m else q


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


def _exact(text):
    v = parse_math(text.replace(",", ".") if re.fullmatch(r"-?\d+,\d+", text.strip()) else text)
    return sp.nsimplify(v) if v.is_Float else v


def _function_text(text):
    """Strip « la courbe », « y = », « f(x) = » before a function."""
    text = re.sub(r"^(?:(?:à|a|to|de|of|du|for)\s+)?(?:la\s+courbe\s+(?:de\s+)?|the\s+curve\s+|the\s+graph\s+of\s+|"
                  r"la\s+fonction\s+|the\s+function\s+|f\s*:\s*x\s*(?:↦|->|→)\s*)?", "", text.strip(), flags=re.I)
    return re.sub(r"^(?:y|[fgh]\s*\(\s*[a-z]\s*\))\s*=\s*", "", text).strip()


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


_VAR_ORDER = ["x", "y", "z", "r", "rho", "theta", "t", "phi", "u", "v", "w", "s"]


def _point(text, n):
    """'(1, 2)' -> [1, 2] (n coordinates)."""
    t = text.strip()
    if t[:1] + t[-1:] not in ("()", "[]"):
        return None
    parts = split_top(t[1:-1], (",", ";"))
    if len(parts) != n:
        return None
    return [parse_math(p) for p in parts]


_SET_NAMES = {S.Reals: (r"\mathbb{R}", "ℝ"), S.Integers: (r"\mathbb{Z}", "ℤ"), S.Naturals0: (r"\mathbb{N}", "ℕ"),
              S.Rationals: (r"\mathbb{Q}", "ℚ"), S.EmptySet: (r"\emptyset", "∅")}


_NUMBER_WORDS = {"un": 1, "une": 1, "one": 1, "a": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4,
                 "four": 4, "cinq": 5, "five": 5, "six": 6, "sept": 7, "seven": 7, "huit": 8, "eight": 8,
                 "neuf": 9, "nine": 9, "dix": 10, "ten": 10}


def _count(word):
    word = word.lower()
    return int(word) if word.isdigit() else _NUMBER_WORDS.get(word)


_SOLVE = (r"solve|r[eé]soudre|r[eé]sous|resolve|find\s+(?:the\s+)?(?:roots|zeros|solutions)\s+of|"
          r"roots?|zeros|racines|z[eé]ros|solutions")


_ROMAN_VALUES = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                 (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def _roman_parts(s):
    parts, i = [], 0
    for v, sym in _ROMAN_VALUES:
        while s.startswith(sym, i):
            parts.append((sym, v))
            i += len(sym)
    return parts if i == len(s) else None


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


def paren_tex(v):
    """LaTeX of v, in parentheses when it is a sum or carries a minus sign: 4 · (−4), 6 − (−2), (n − 1) r, but 3 · 2x."""
    v = sp.sympify(v)
    if v.is_Add or (isinstance(v, sp.Expr) and v.could_extract_minus_sign()):
        return rf"\left({tex(v)}\right)"
    return tex(v)


def _num_after(words, text):
    m = re.search(rf"(?:{words})\s*(?:=|:|de|of|est|is)?\s*(-?\d+(?:[.,]\d+)?)", text, re.I)
    return sp.Rational(m.group(1).replace(",", ".")) if m else None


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


def _dots(xs, ys, label, aria, stems=False, xlabel="n"):
    """A « points » plot (terms of a sequence, probability mass function) with its ranges."""
    ys = [float(v) for v in ys]
    lo, hi = min(0.0, min(ys)), max(0.0, max(ys))
    pad = (hi - lo) * 0.08 or 1.0
    return {"type": "points", "stems": stems, "xlabel": xlabel, "aria": aria, "x": list(xs),
            "xrange": [xs[0] - 0.5, xs[-1] + 0.5], "yrange": [lo - (pad if lo < 0 else 0), hi + pad],
            "series": [{"label": label, "y": ys}]}


def _lang_is_fr():
    return pick(True, False)


def _subscripts_to_text(q):
    """u_{n+1} -> u_n+1 written as « u_{n+1} » kept, u(n) -> u_n: one spelling for the regexes above."""
    q = re.sub(r"(?<![A-Za-z_])([a-z])\s*\(\s*n\s*\+\s*1\s*\)", r"\1_{n+1}", q)
    return re.sub(r"(?<![A-Za-z_])([a-z])\s*\(\s*n\s*\)", r"\1_n", q)


def examples_hint() -> str:
    return T("Essayez par exemple : « dérivée de x^2 sin x », « intégrale de 0 à 1 de x^2 dx », "
             "« résoudre x^2 - 5x + 6 = 0 », « 10 km en miles », « det [[1,2],[3,4]] ».")


def _ordinal(k) -> str:
    """1er, 2e… / 1st, 2nd…"""
    k = int(k)
    fr = "1er" if k == 1 else f"{k}e"
    suffix = "th" if 10 <= k % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(k % 10, "th")
    return pick(fr, f"{k}{suffix}")


# The handlers, in order of priority: filled in by symbolic.engine. Handlers that hand a rewritten query back to
# the others read it from here.
HANDLERS = []
