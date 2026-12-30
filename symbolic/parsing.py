"""Safe parsing of math expressions typed in a "natural" notation.

Accepts things like ``2x sin x``, ``e^x``, ``|x-1|``, ``sqrt 2``, ``5!``,
``{{1,2},{3,4}}``, ``sin(30°)``, ``ln x``, ``log_2(8)``.

Security: SymPy's ``parse_expr`` ends with ``eval``. We therefore
  * reject suspicious characters / words before parsing,
  * evaluate in a namespace that only contains whitelisted SymPy objects
    and an empty ``__builtins__``.
The server additionally runs every query in a separate, time and memory
limited process.
"""

from __future__ import annotations

import keyword
import re
import unicodedata
import warnings

import sympy
from sympy import E, I, Function, Matrix, Symbol, log, oo, pi
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)


warnings.filterwarnings("ignore", category=DeprecationWarning, module=r"sympy\..*")


from .i18n import T

class ParseError(ValueError):
    """Raised when a fragment cannot be understood as mathematics."""


TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)

_ALLOWED_SYMPY = """
sin cos tan cot sec csc asin acos atan acot asec acsc atan2
sinh cosh tanh coth sech csch asinh acosh atanh acoth asech acsch
exp log sqrt cbrt root real_root Abs sign floor ceiling frac re im arg conjugate
factorial factorial2 binomial gamma loggamma lowergamma uppergamma beta zeta
erf erfc erfi erfinv Ei Si Ci Shi Chi li polygamma digamma
besselj bessely besseli besselk airyai airybi LambertW elliptic_k elliptic_e
chebyshevt chebyshevu legendre hermite laguerre
fibonacci lucas catalan bernoulli harmonic prime primepi totient mobius
divisor_sigma divisor_count gcd lcm Max Min Mod Heaviside DiracDelta KroneckerDelta
Piecewise Sum Product Integral Derivative Limit
diff integrate limit factor expand simplify apart together cancel trigsimp expand_trig
Matrix eye zeros ones diag
E I pi oo zoo nan EulerGamma GoldenRatio Catalan
Integer Float Rational Symbol Function Eq Ne Lt Le Gt Ge Add Mul Pow Tuple
""".split()

GLOBALS: dict = {name: getattr(sympy, name) for name in _ALLOWED_SYMPY if hasattr(sympy, name)}
GLOBALS["__builtins__"] = {}


def _logbase(b, x):
    return log(x, b)


ALIASES: dict = {
    "e": E,
    "i": I,
    "ln": log,
    "log10": lambda x: log(x, 10),
    "log2": lambda x: log(x, 2),
    "logbase": _logbase,
    "arcsin": sympy.asin, "arccos": sympy.acos, "arctan": sympy.atan,
    "arccot": sympy.acot, "arcsec": sympy.asec, "arccsc": sympy.acsc,
    "arcsinh": sympy.asinh, "arccosh": sympy.acosh, "arctanh": sympy.atanh,
    "argsh": sympy.asinh, "argch": sympy.acosh, "argth": sympy.atanh,
    "sh": sympy.sinh, "ch": sympy.cosh, "th": sympy.tanh,
    "tg": sympy.tan, "cotan": sympy.cot,
    "abs": sympy.Abs, "sgn": sympy.sign, "arg": sympy.arg, "max": sympy.Max, "min": sympy.Min,
    "pgcd": sympy.gcd, "ppcm": sympy.lcm,
    "lambertw": sympy.LambertW, "ellipk": sympy.elliptic_k, "ellipe": sympy.elliptic_e,
    "inf": oo, "infinity": oo, "infini": oo,
    "C": Symbol("C"), "S": Symbol("S"), "N": Symbol("N"), "O": Symbol("O"), "Q": Symbol("Q"),
}

FUNCTION_NAMES = sorted(
    {n for n in _ALLOWED_SYMPY if n[0].islower() and callable(GLOBALS.get(n))}
    | {n for n, v in ALIASES.items() if callable(v)},
    key=len,
    reverse=True,
)

_BAD_WORDS = set(keyword.kwlist) | {
    "eval", "exec", "open", "compile", "globals", "locals", "getattr", "setattr",
    "delattr", "vars", "dir", "input", "breakpoint", "exit", "quit", "help",
    "sympify", "lambdify", "parse_expr", "__import__", "chr", "ord", "type",
}
_BAD_WORDS -= {"True", "False", "None"}

_FORBIDDEN_CHARS = re.compile(r"[;`'\"\\@$#?:&~]")
# Any letter, in any script, next to a dot: Python reads identifiers in NFKC, so « ２ .ｒｅａｌ » is an attribute too.
_ATTRIBUTE = re.compile(r"(?:[^\W\d]|[)\]}])\s*\.|\.\s*(?:[^\W\d]|\()")


_STOPWORDS = {
    "de", "du", "des", "le", "la", "les", "et", "ou", "pour", "quand", "avec", "sur", "dans", "par", "vers",
    "of", "to", "from", "the", "at", "on", "when", "then", "with", "what", "how", "un", "une", "est",
}


def check_safe(text: str) -> None:
    if len(text) > 800:
        raise ParseError(T("Saisie trop longue."))
    if re.search(r"[À-ÿ]", text):
        raise ParseError(T("Requête non comprise : « %(t)s ».", t=text))
    for word in re.findall(r"[A-Za-z]+", text):
        if word.lower() in _STOPWORDS and word != "To":      # To: téraoctet
            raise ParseError(T("Requête non comprise (mot « %(w)s »).", w=word))
    if "__" in text or _FORBIDDEN_CHARS.search(text) or _ATTRIBUTE.search(text):
        raise ParseError(T("Caractères non pris en charge dans « %(t)s ».", t=text))
    for word in re.findall(r"[A-Za-z_]+", text):
        if word in _BAD_WORDS:
            raise ParseError(T("Mot non pris en charge : « %(w)s ».", w=word))


# ---------------------------------------------------------------- preprocessing

_UNICODE = {
    "×": "*", "·": "*", "⋅": "*", "÷": "/", "−": "-", "–": "-", "—": "-",
    "π": "pi", "∞": "oo", "√": "sqrt", "∛": "cbrt", "²": "^2", "³": "^3",
    "⁴": "^4", "⁵": "^5", "⁻¹": "^(-1)", "≤": "<=", "≥": ">=", "≠": "!=",
    "**": "^", "θ": "theta", "α": "alpha", "β": "beta", "λ": "lambda_",
    "φ": "phi", "ω": "omega", "μ": "mu", "σ": "sigma", "τ": "tau",
}


def _find_matching(s: str, start: int, open_c: str, close_c: str) -> int:
    depth = 0
    for k in range(start, len(s)):
        if s[k] == open_c:
            depth += 1
        elif s[k] == close_c:
            depth -= 1
            if depth == 0:
                return k
    raise ParseError(T("Parenthèses ou crochets non équilibrés."))


def _find_matching_back(s: str, end: int) -> int:
    depth = 0
    for k in range(end, -1, -1):
        if s[k] == ")":
            depth += 1
        elif s[k] == "(":
            depth -= 1
            if depth == 0:
                return k
    raise ParseError(T("Parenthèses non équilibrées."))


def _wrap_matrices(s: str) -> str:
    """``[[1,2],[3,4]]`` / ``{{1,2},{3,4}}`` / ``[1,2,3]`` -> ``Matrix(...)``."""
    s = s.replace("{", "[").replace("}", "]")
    out, k = [], 0
    while k < len(s):
        if s[k] == "[" and not (out and re.match(r"[A-Za-z0-9_]", out[-1][-1:] or " ")):
            j = _find_matching(s, k, "[", "]")
            inner = s[k : j + 1]
            out.append(f"Matrix({inner})")
            k = j + 1
        else:
            out.append(s[k])
            k += 1
    return "".join(out)


def _factorials(s: str) -> str:
    """``5!``, ``n!``, ``(n+1)!`` -> ``factorial(...)`` (``!=`` untouched)."""
    k = 0
    while True:
        k = s.find("!", k)
        if k < 0:
            return s
        if k + 1 < len(s) and s[k + 1] == "=":
            k += 2
            continue
        if k > 0 and s[k - 1] == ")":
            start = _find_matching_back(s, k - 1)
            # include a function name glued to the parenthesis, e.g. f(x)!
            m = re.search(r"[A-Za-z_][A-Za-z0-9_]*$", s[:start])
            if m:
                start = m.start()
        else:
            m = re.search(r"(\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*)\s*$", s[:k])
            if not m:
                raise ParseError(T("Factorielle mal placée."))
            start = m.start()
        arg = s[start:k]
        s = s[:start] + f"factorial({arg})" + s[k + 1 :]
        k = start


_KNOWN_WORDS = set(GLOBALS) | set(ALIASES) | {
    "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa",
    "lambda_", "mu", "nu", "xi", "omicron", "rho", "sigma", "tau", "upsilon", "phi", "chi",
    "psi", "omega", "factorial", "Matrix",
}


# What may follow a function name glued to its argument: sinx, sin2x, sqrt2, cospi, sinxy.
_GLUED_ARGUMENT = re.compile(r"\d*(?:[a-z]{1,3})?\d*")


def _split_glued_function(m: re.Match, extra=frozenset()) -> str:
    """``sinx`` -> ``sin x``, ``sqrt2`` -> ``sqrt 2``, ``sinhx`` -> ``sinh x``.

    Only when the rest reads as an argument: ``tangente`` stays a (refused) word, not ``tan gente``."""
    word = m.group(0)
    if word in _KNOWN_WORDS or word in extra:
        return word
    for name in FUNCTION_NAMES:  # longest first
        if len(name) > 2 and word.startswith(name) and len(word) > len(name):
            rest = word[len(name):]
            if rest in _KNOWN_WORDS or (_GLUED_ARGUMENT.fullmatch(rest) and _splittable(rest)):
                return name + " " + rest
            return word
    return word


# A word that is no known name is read as a product of one-letter variables only in the usual
# shapes: a group of variables (xy, xyz, abc, uv) or a coefficient times a variable (mx, kt, ax).
# Any other word ("mod", "suite", "entiers") is refused: splitting it into letters would compute
# with variables the user never wrote.
_VARIABLE_GROUPS = (set("xyz"), set("abc"), set("uvw"))
_COEFFICIENTS = set("abcghkmnpqrsuvw")
_SHORT_WORDS = {"by", "my", "st", "nd", "rd"}


def _splittable(word: str) -> bool:
    letters = re.sub(r"\d", "", word)
    if len(letters) <= 1:
        return True
    if letters.lower() in _SHORT_WORDS:
        return False
    if len(letters) <= 3 and any(set(letters) <= group for group in _VARIABLE_GROUPS):
        return True
    return len(letters) == 2 and letters[0] in _COEFFICIENTS and letters[1] in "xyzt"


def check_words(s: str, names) -> None:
    """Refuse identifiers that are neither known names nor short groups of variables (see _splittable)."""
    for word in re.findall(r"(?<![A-Za-z0-9_])[A-Za-z][A-Za-z0-9_]*", s):
        if "_" in word or word in names or word in GLOBALS or word in _KNOWN_WORDS:
            continue
        if not _splittable(word):
            raise ParseError(T("Requête non comprise (mot « %(w)s »).", w=word))


def _mod_operator(s: str) -> str:
    """``a mod n`` -> ``Mod(a, n)``. ``mod`` binds loosest: ``x^2 + 1 mod 7`` is ``Mod(x^2 + 1, 7)``;
    the left operand runs back to the enclosing bracket, comma or relation sign."""
    while True:
        m = re.search(r"(?<![A-Za-z0-9_])mod(?:ulo)?(?![A-Za-z0-9_])", s)
        if not m:
            return s
        # left operand
        depth, k = 0, m.start() - 1
        while k >= 0:
            c = s[k]
            if c in ")]}":
                depth += 1
            elif c in "([{":
                if depth == 0:
                    break
                depth -= 1
            elif depth == 0 and c in ",=<>!":
                break
            k -= 1
        left = s[k + 1:m.start()].strip()
        # right operand: a number, a name (with its call) or a bracketed group
        rest = s[m.end():]
        r = re.match(r"\s*(-?\s*(?:\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*)(?:\s*\^\s*\d+)?)", rest)
        j = r.end() if r else len(rest) - len(rest.lstrip())
        if j < len(rest) and rest[j] in "([":
            depth, t = 0, j
            while t < len(rest):
                depth += rest[t] in "(["
                depth -= rest[t] in ")]"
                t += 1
                if depth == 0:
                    break
            j = t
        right = rest[:j].strip()
        if not left or not right:
            raise ParseError(T("Requête non comprise (mot « %(w)s »).", w=m.group(0)))
        s = s[:k + 1] + f"Mod({left}, {right})" + rest[j:]


_ELEMENTARY = (r"arcsin|arccos|arctan|asin|acos|atan|sinh|cosh|tanh|sin|cos|tan|cot|sec|csc|ln|log|exp|sqrt")
_NEXT_FUNCTION = re.compile(rf"\b({_ELEMENTARY})\s+([^\s()+\-*/,;=<>]+)\s+(?=(?:{_ELEMENTARY})\b)")


_FUNC_POWER = re.compile(r"(?<![A-Za-z_])(sinh|cosh|tanh|sin|cos|tan|cot|sec|csc|ln|log)\s*\^\s*\{?(\d+)\}?\s*")


def _function_powers(s: str) -> str:
    out, pos = [], 0
    for m in _FUNC_POWER.finditer(s):
        if m.start() < pos:
            continue
        rest = s[m.end():]
        if rest.startswith("("):
            j = _find_matching(s, m.end(), "(", ")")
            if j < 0:
                continue
            arg, end = s[m.end() + 1:j], j + 1
        else:
            ma = re.match(r"[A-Za-z0-9.]+", rest)
            if not ma:
                continue
            arg, end = ma.group(0), m.end() + ma.end()
        out.append(s[pos:m.start()] + f"{m.group(1)}({arg})^{m.group(2)}")
        pos = end
    return "".join(out) + s[pos:]


def preprocess(text: str, known=frozenset()) -> str:
    s = text.strip()
    for a, b in _UNICODE.items():
        if b[0].isalpha():   # θx -> theta x, πr -> pi r (not "thetax", a word); iπ, i√3 -> i pi, i sqrt3 (not "ipi")
            s = re.sub(r"(?<=[A-Za-z])" + re.escape(a), " " + a, s)
            s = re.sub(re.escape(a) + r"(?=[A-Za-z0-9])", b + " ", s)
        s = s.replace(a, b)
    # cos^2(x), sin^3 x -> cos(x)^2, sin(x)^3 (the textbook notation for powers of a function)
    s = _function_powers(s)
    s = unicodedata.normalize("NFKC", s)
    # degrees: 30° -> 30*pi/180
    s = re.sub(r"\b(sin|cos|tan|cot|sec|csc)\s+(\d+(?:\.\d+)?\s*°)", r"\1(\2)", s)       # sin 30° -> sin(30°)
    s = re.sub(r"(\d+(?:\.\d+)?|\))\s*°(?!\s*[CF](?![A-Za-z]))", r"\1*(pi/180)", s)   # not 20 °C, 98 °F
    # |x| -> Abs(x)  (non nested)
    s = re.sub(r"\|([^|]+)\|", r"Abs(\1)", s)
    # log_2(8), log_2 8 -> logbase(2, 8)
    s = re.sub(r"\blog_\{?(\w+)\}?\s*\(", r"logbase(\1, ", s)
    # sinx -> sin x, sin2x -> sin 2x (only for known function names)
    s = re.sub(r"\b[A-Za-z_][A-Za-z0-9_]*", lambda m: _split_glued_function(m, known), s)
    # sin x cos x -> sin(x) cos x: an unparenthesized argument ends before the next function name
    prev = None
    while prev != s:
        prev = s
        s = _NEXT_FUNCTION.sub(r"\1(\2) ", s)
    # phi(36): Euler's totient (phi alone stays a variable)
    s = re.sub(r"\bphi\s*\(\s*(\d+)\s*\)", r"totient(\1)", s)
    s = _mod_operator(s)
    s = _factorials(s)
    # C(10, 3): number of combinations
    s = re.sub(r"(?<![A-Za-z_])C\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)", r"binomial(\1, \2)", s)
    s = _wrap_matrices(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def parse_math(text: str, *, local: dict | None = None, exclude: set | None = None,
               evaluate: bool = True, raw: bool = False):
    """Parse ``text`` into a SymPy object.

    ``local`` adds names (e.g. unit symbols); ``exclude`` removes aliases
    (so that ``i`` can be a summation index rather than the imaginary unit).
    """
    if text is None or not str(text).strip():
        raise ParseError(T("Expression vide."))
    s = unicodedata.normalize("NFKC", str(text)) if raw else preprocess(str(text), frozenset(local or ()))
    check_safe(s)
    local_dict = {k: v for k, v in ALIASES.items() if not exclude or k not in exclude}
    for name in ("beta", "gamma", "zeta"):                 # α² + β: a letter, unless it is called as a function
        if re.search(rf"\b{name}\b(?!\s*\()", s) and not re.search(rf"\b{name}\s*\(", s):
            local_dict[name] = Symbol(name)
    if exclude:
        for name in exclude:
            local_dict[name] = Symbol(name)
    if local:
        local_dict.update(local)
    check_words(s, local_dict)
    try:
        return parse_expr(s, local_dict=local_dict, global_dict=dict(GLOBALS),
                          transformations=TRANSFORMS, evaluate=evaluate)
    except ParseError:
        raise
    except Exception as exc:  # SyntaxError, TypeError, TokenError ...
        t = str(text)
        for o, c in ("()", "[]", "{}"):
            if t.count(o) != t.count(c):
                raise ParseError(T("Parenthèses non équilibrées dans « %(t)s » : %(a)s « %(o)s » pour %(b)s « %(c)s ».",
                                   t=text, a=t.count(o), o=o, b=t.count(c), c=c)) from exc
        raise ParseError(T("Impossible d'interpréter « %(t)s ».", t=text)) from exc


# ------------------------------------------------------------ top-level split

def split_top(s: str, seps=(",",)) -> list[str]:
    """Split on separators that are not nested in () or []."""
    parts, depth, cur, k = [], 0, [], 0
    while k < len(s):
        c = s[k]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if depth == 0:
            hit = next((sep for sep in seps if s.startswith(sep, k)), None)
            if hit:
                parts.append("".join(cur).strip())
                cur = []
                k += len(hit)
                continue
        cur.append(c)
        k += 1
    parts.append("".join(cur).strip())
    return [p for p in parts if p]


_REL_OPS = ["<=", ">=", "!=", "==", "=", "<", ">", "≤", "≥", "≠"]
_ASCII_OP = {"≤": "<=", "≥": ">=", "≠": "!="}


def split_relation(s: str):
    """Return (lhs, op, rhs) for the first top-level relational operator, or None."""
    depth = 0
    for k, c in enumerate(s):
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif depth == 0:
            for op in _REL_OPS:
                if s.startswith(op, k):
                    return s[:k].strip(), _ASCII_OP.get(op, op), s[k + len(op):].strip()
    return None


def make_relation(lhs, op, rhs):
    return {
        "=": sympy.Eq, "==": sympy.Eq, "!=": sympy.Ne, "<": sympy.Lt,
        "<=": sympy.Le, ">": sympy.Gt, ">=": sympy.Ge,
    }[op](lhs, rhs, evaluate=False)


def pick_var(expr, preferred=("x", "t", "y", "z", "n", "k")):
    syms = sorted(getattr(expr, "free_symbols", set()), key=lambda s: s.name)
    for p in preferred:
        for s in syms:
            if s.name == p:
                return s
    return syms[0] if syms else Symbol("x")


strip_accents = _strip_accents
__all__ = ["ParseError", "parse_math", "check_words", "preprocess", "split_top", "split_relation",
           "make_relation", "pick_var", "strip_accents", "Function", "Matrix"]
