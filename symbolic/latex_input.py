r"""LaTeX typed or pasted as a query, rewritten in the calculator's own syntax.

    \prod_{n=1}^{\infty} \frac{n-1}{n}   ->  ∏_{n=1}^{oo} (n-1)/n
    \lim_{x \to 0} \frac{\sin x}{x}      ->  limit of (sin x)/x as x -> 0
    \begin{pmatrix}1&2\\3&4\end{pmatrix} ->  [[1,2],[3,4]]

Only text is produced here: the result goes through the same handlers, and the same safety checks
(parsing.check_safe), as any other query. Words around the formulas (« solve \frac{x}{2} = 3 ») are kept.
A command that is not known is refused by name rather than dropped, which would change the meaning.
"""

import re

from .i18n import T
from .parsing import ParseError

_MAX_DEPTH = 40
_OPEN, _CLOSE = "\ue000", "\ue001"              # parentheses of a fraction, dropped at the end where they are not needed
_LBRACE, _RBRACE = "\ue002", "\ue003"           # \{ and \}: the braces of a set, not of a group

_FUNCTIONS = {name: name for name in (
    "sin cos tan cot sec csc sinh cosh tanh arcsin arccos arctan ln log exp det gcd max min arg").split()}
_FUNCTIONS.update({"coth": "coth", "lg": "log10", "Re": "re", "Im": "im", "Gamma": "gamma", "tg": "tan", "sh": "sinh", "ch": "cosh",
                   "th": "tanh", "arctg": "arctan", "lcm": "lcm", "pgcd": "pgcd", "ppcm": "ppcm"})

_WORDS = {"infty": "oo", "lambda": "λ", "varepsilon": "epsilon", "varphi": "phi", "vartheta": "theta", "varrho": "rho",
          "hbar": "hbar", "bmod": "mod", "mod": "mod"}
_WORDS.update({name: name for name in ("alpha beta gamma delta epsilon zeta eta theta iota kappa mu nu xi pi rho sigma tau "
                                       "upsilon phi chi psi omega Delta Theta Lambda Xi Pi Sigma Phi Psi Omega").split()})

_SYMBOLS = {
    "cdot": "*", "times": "*", "ast": "*", "div": "/", "pm": "±", "le": "<=", "leq": "<=", "leqslant": "<=", "ge": ">=",
    "geq": ">=", "geqslant": ">=", "lt": "<", "gt": ">", "ne": "!=", "neq": "!=", "approx": "≈", "equiv": "≡", "to": "->",
    "rightarrow": "->", "longrightarrow": "->", "in": "∈", "cup": "∪", "cap": "∩", "setminus": "\\", "subset": "⊂",
    "subseteq": "⊆", "emptyset": "∅", "varnothing": "∅", "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "neg": "¬",
    "lnot": "¬", "Rightarrow": "⇒", "implies": "⇒", "Leftrightarrow": "⇔", "iff": "⇔", "mid": "|", "vert": "|", "lvert": "|",
    "rvert": "|", "ldots": "...", "dots": "...", "cdots": "...", "partial": "∂", "nabla": "∇", "colon": ":",
    "lbrace": _LBRACE, "rbrace": _RBRACE, "lbrack": "[", "rbrack": "]",
}

# Layout only: nothing to compute.
_IGNORED = {"displaystyle", "textstyle", "scriptstyle", "limits", "nolimits", "big", "Big", "bigg", "Bigg", "bigl", "bigr",
            "Bigl", "Bigr", "biggl", "biggr", "Biggl", "Biggr", "middle", "nonumber", "hfill", "strut"}
_SPACES = {"quad", "qquad", "enspace", "thinspace", "space"}
_CONTENTS = {"mathrm", "mathit", "mathbf", "mathsf", "mathcal", "boldsymbol", "bm", "vec", "text", "textrm", "textbf", "textit",
             "mbox", "boxed", "operatorname", "mathop"}
_FRACTIONS = {"frac", "dfrac", "tfrac", "cfrac"}
_BINOMIALS = {"binom", "dbinom", "tbinom"}
_BIG = {"sum": "∑", "prod": "∏"}
_INTEGRALS = {"int": 1, "iint": 2, "iiint": 3}
_BARS = {"overline", "bar"}
_SETS = {"R": "ℝ", "C": "ℂ", "Z": "ℤ", "N": "ℕ", "Q": "ℚ"}
_MATRICES = {"matrix", "pmatrix", "bmatrix", "Bmatrix", "smallmatrix", "array"}
_SYSTEMS = {"cases", "aligned", "align", "align*", "gathered", "equation", "equation*"}
_MISC = {"left", "right", "sqrt", "lim", "begin", "mathbb", "pmod", "lfloor", "lceil", "circ", "prime", "degree"}

_KNOWN = (set(_FUNCTIONS) | set(_WORDS) | set(_SYMBOLS) | _IGNORED | _SPACES | _CONTENTS | _FRACTIONS | _BINOMIALS | set(_BIG)
          | set(_INTEGRALS) | _BARS | _MISC)

_COMMAND = re.compile(r"\\([A-Za-z]+)")
_ATOM = re.compile(r"\d+(?:\.\d+)?|[A-Za-z]|oo|pi|theta|phi")
_DERIVATIVE_TOP = re.compile(r"([d∂])\s*(\^\s*\d)?\s*([a-zA-Z]?)")
_DERIVATIVE_BOTTOM = re.compile(r"([d∂])\s*([a-z])\s*(\^\s*\d)?")
_RIGHT = re.compile(r"\\right(?![A-Za-z])")
_DIFFERENTIAL = re.compile(r"(?<![A-Za-z])d\s*(theta|phi|[a-z])\s*$")


def is_latex(q):
    r"""True for a known LaTeX command (\frac, \pi…) or a braced exponent; « ℝ \ {0} » is not LaTeX."""
    return (any(name in _KNOWN for name in _COMMAND.findall(q)) or bool(re.search(r"\\[,;!]\s*\w", q))
            or bool(re.search(r"(?<![_}])\^\s*\{", q) and "_{" not in q))


def _balanced(s):
    depth = 0
    for c in s:
        depth += c in "([" + _OPEN
        depth -= c in ")]" + _CLOSE
        if depth < 0:
            return False
    return depth == 0


def _bare(s):
    """``s`` without parentheses around the whole of it."""
    s = s.strip()
    while len(s) > 1 and s[0] in "(" + _OPEN and s[-1] in ")" + _CLOSE and _balanced(s[1:-1]):
        s = s[1:-1].strip()
    return s


def _group(s):
    """``s`` as one operand: x, 12 and pi as they are, anything else in parentheses."""
    s = _bare(s)
    return s if _ATOM.fullmatch(s) or re.fullmatch(r"[a-z]+[0-9]*\([^()]*\)", s) else f"({s})"


class _Reader:
    def __init__(self, text):
        self.s, self.i, self.depth, self.integrals = text, 0, 0, 0

    # ------------------------------------------------------------ reading

    def spaces(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def peek(self, text):
        self.spaces()
        return self.s.startswith(text, self.i)

    def accept(self, text):
        if self.peek(text):
            self.i += len(text)
            return True
        return False

    def raw_group(self):
        """The text between braces, unread (names of environments, column formats)."""
        self.spaces()
        j = self.s.find("}", self.i)
        if not self.peek("{") or j < 0:
            raise ParseError(T("Accolades LaTeX non équilibrées."))
        text, self.i = self.s[self.i + 1:j], j + 1
        return text.strip()

    def argument(self):
        r"""The next argument, rewritten: {…}, a command or a single character (\frac12)."""
        self.spaces()
        if self.i >= len(self.s):
            raise ParseError(T("Commande LaTeX incomplète."))
        if self.accept("{"):
            return self.until("}")
        if self.s[self.i] == "\\":
            self.depth += 1
            if self.depth > _MAX_DEPTH:                         # \\sqrt\\sqrt\\sqrt…
                raise ParseError(T("Expression trop complexe."))
            out = []
            self.command(out)
            self.depth -= 1
            return "".join(out).strip()
        self.i += 1
        return self.s[self.i - 1]

    def until(self, end):
        r"""Rewrite up to ``end`` ("}", a command such as "\rfloor", or None for the end of the text), which is consumed."""
        self.depth += 1
        if self.depth > _MAX_DEPTH:
            raise ParseError(T("Expression trop complexe."))
        out = []
        while self.i < len(self.s):
            if end and self.s.startswith(end, self.i):
                self.i += len(end)
                break
            self.token(out)
        else:
            if end:
                raise ParseError(T("Accolades LaTeX non équilibrées."))
        self.depth -= 1
        return "".join(out).strip()

    def rest(self):
        """Rewrite what an operator (limit, integral) applies to: up to the end of the enclosing group."""
        self.depth += 1
        if self.depth > _MAX_DEPTH:
            raise ParseError(T("Expression trop complexe."))
        out = []
        while self.i < len(self.s) and self.s[self.i] != "}" and not _RIGHT.match(self.s, self.i):
            self.token(out)
        self.depth -= 1
        return "".join(out).strip()

    def bounds(self):
        r"""(lower, upper) after an operator, in either order; None when absent."""
        low = high = None
        while True:
            m = re.compile(r"\s*\\(?:no)?limits(?![A-Za-z])").match(self.s, self.i)
            if m:
                self.i = m.end()
            elif low is None and self.accept("_"):
                low = self.argument()
            elif high is None and self.accept("^"):
                high = self.argument()
            else:
                return low, high

    # ------------------------------------------------------------ writing

    @staticmethod
    def word(out, text):
        """Append a name, kept apart from the letters and digits before it."""
        last = out[-1][-1:] if out else ""
        out.append((" " if last.isalnum() or last in (")", "]", _CLOSE, "'") else "") + text)

    def after_word(self, out):
        r"""A space where the text goes on with a letter or a digit: \pi r, \cos 2x."""
        skipped = self.i
        self.spaces()
        if self.i < len(self.s) and (self.s[self.i].isalnum() or self.s[self.i] == "\\" or (skipped < self.i and self.s[self.i] not in "^_(")):
            out.append(" ")

    def token(self, out):
        c = self.s[self.i]
        if c == "\\":
            self.command(out)
        elif c == "{":
            self.i += 1
            inner = self.until("}")
            if inner == ",":                                    # 3{,}14: a decimal comma
                out.append(".")
            elif inner:
                self.word(out, _group(inner))
        elif c == "}":
            raise ParseError(T("Accolades LaTeX non équilibrées."))
        elif c == "^":
            self.i += 1
            self.exponent(out)
        elif c == "_":
            self.i += 1
            braces = self.peek("{")
            index = self.argument()
            out.append(f"_{index}" if re.fullmatch(r"\w+", index) or not braces else f"_{{{index}}}")
        elif c == "&":
            self.i += 1
        elif c in "~$":
            self.i += 1
            out.append(" " if c == "~" else "")
        else:
            self.i += 1
            out.append(c)

    def exponent(self, out):
        braces = self.peek("{")
        if not braces and self.i < len(self.s) and self.s[self.i] != "\\":
            out.append("^")                                     # x^10, x^(n+1): as in the calculator's own syntax
            return
        e = self.argument()
        if e in ("°", "'", "''", "'''"):
            out.append(e)
            return
        out.append("^" + _group(e))
        if self.i < len(self.s) and self.s[self.i].isalnum():
            out.append(" ")

    def fraction(self, out):
        top, bottom = self.argument(), self.argument()
        a, b = _DERIVATIVE_TOP.fullmatch(top), _DERIVATIVE_BOTTOM.fullmatch(bottom)
        if a and b and a.group(1) == b.group(1):                # d/dx, dy/dx, d^2y/dx^2
            self.word(out, re.sub(r"\s+", "", f"{top}/{bottom}"))
            out.append(" ")
            return
        m = _DIFFERENTIAL.search(top) if self.integrals else None
        if m:                                                   # ∫ dx/(1 + x^2)
            self.integrals -= 1
            top = top[:m.start()].strip() or "1"
        out.append(f"{_OPEN}{_group(top)}/{_group(bottom)}{_CLOSE}")
        if m:
            out.append(f" d{m.group(1)}")

    def function(self, out, name):
        low, high = None, None
        if name in ("log", "sin", "cos", "tan", "sinh", "cosh", "tanh", "cot", "sec", "csc", "ln"):
            low, high = self.bounds()
        if high is not None and _bare(high) == "-1" and name in ("sin", "cos", "tan", "sinh", "cosh", "tanh"):
            name, high = "arc" + name, None                     # \sin^{-1}: the inverse function
        if low is not None:
            name += f"_{_bare(low)}"
        self.word(out, name)
        if high is not None:
            out.append("^" + _group(high))
        if self.accept("{"):
            out.append(f"({_bare(self.until('}'))})")
            return
        if low is not None and not self.peek("(") and not re.match(r"\\left", self.s[self.i:]):
            m = re.compile(r"[A-Za-z0-9.]+").match(self.s, self.i)
            if m:
                self.i = m.end()
                out.append(f"({m.group(0)})")
            else:
                out.append(f"({_bare(self.argument())})")
            return
        self.after_word(out)

    def big_operator(self, out, sign):
        low, high = self.bounds()
        m = re.fullmatch(r"\s*([a-zA-Z])\s*(=|>=|>)\s*(.+)", low or "")
        if not m:
            raise ParseError(T("Indiquez la variable et les bornes de la somme ou du produit, par exemple \\sum_{n=1}^{\\infty}."))
        start = _bare(m.group(3)) + (" + 1" if m.group(2) == ">" else "")
        end = re.sub(r"\s+", "", _bare(high if high is not None else "oo"))
        body = _strip_question(self.rest())
        if re.search(r"[{}^]", start) or re.search(r"[{}]", end):
            kind = "product" if sign == "∏" else "sum"
            self.word(out, f"{kind} of {body} for {m.group(1)} from {start} to {end}")
        else:
            self.word(out, f"{sign}_{{{m.group(1)}={start}}}^{{{end}}} {body}")

    def integral(self, out, count):
        bounds = [self.bounds()] + [(None, None)] * (count - 1)
        while True:
            m = re.compile(r"(?:\s|\\[,!;: ])*\\int(?![A-Za-z])").match(self.s, self.i)
            if not m:
                break
            self.i = m.end()
            bounds.append(self.bounds())
        self.integrals += len(bounds)
        body = _strip_question(self.rest())
        if len(bounds) == 1:
            (low, high), = bounds
            head = "∫" if low is None or high is None else f"∫_{_group(low)}^{_group(high)}"
            self.word(out, f"{head} {body}")
            return
        variables = []
        while len(variables) < len(bounds):
            m = _DIFFERENTIAL.search(body)
            if not m:
                raise ParseError(T("Indiquez les variables d'intégration (dx dy) de l'intégrale multiple."))
            variables.insert(0, m.group(1))
            body = body[:m.start()].strip()
        if all(low is None for low, _ in bounds):
            self.word(out, {2: "∬", 3: "∭"}.get(len(bounds), "∫") + f" {body or 1} " + " ".join(f"d{v}" for v in variables))
            return
        if any(low is None or high is None for low, high in bounds) or len(bounds) > 3:
            raise ParseError(T("Indiquez les deux bornes de chaque intégrale."))
        ranges = [f"{v} from {_bare(low)} to {_bare(high)}" for v, (low, high) in zip(variables, reversed(bounds))]
        self.word(out, f"{'double' if len(bounds) == 2 else 'triple'} integral of {body or 1} for {' and '.join(ranges)}")

    def environment(self, out):
        name = self.raw_group()
        if name == "array":
            self.raw_group()
        if name not in _MATRICES | _SYSTEMS | {"vmatrix", "Vmatrix"}:
            raise ParseError(T("Commande LaTeX non prise en charge : « %(c)s ».", c=rf"\begin{{{name}}}"))
        rows, cells, cell = [], [], []
        while True:
            if self.i >= len(self.s):
                raise ParseError(T("Accolades LaTeX non équilibrées."))
            if re.match(rf"\\end\s*\{{\s*{re.escape(name)}\s*\}}", self.s[self.i:]):
                self.i = self.s.index("}", self.i) + 1
                break
            if self.s.startswith("\\\\", self.i):
                self.i += 2
                cells.append("".join(cell).strip())
                rows.append(cells)
                cells, cell = [], []
            elif self.s[self.i] == "&":
                self.i += 1
                cells.append("".join(cell).strip())
                cell = []
            elif re.match(r"\\hline(?![A-Za-z])", self.s[self.i:]):
                self.i += 6
            else:
                self.token(cell)
        cells.append("".join(cell).strip())
        rows.append(cells)
        rows = [r for r in rows if any(r)]
        if name in _SYSTEMS:
            self.word(out, ", ".join(" ".join(c for c in r if c).strip(" ,") for r in rows))
            return
        if not rows or any(not c for r in rows for c in r):
            raise ParseError(T("Une case de la matrice est vide."))
        self.word(out, ("det " if name == "vmatrix" else "") + "[" + ",".join("[" + ",".join(_bare(c) for c in r) + "]" for r in rows) + "]")

    def command(self, out):
        m = _COMMAND.match(self.s, self.i)
        if not m:                                               # \, \; \{ \% \\ …
            c = self.s[self.i + 1:self.i + 2]
            self.i += 2
            out.append({"{": _LBRACE, "}": _RBRACE, "%": "%", "$": "$", "#": "#", "&": "&", "_": "_", "|": "‖", "\\": ", ",
                        "(": " ", ")": " ", "[": " ", "]": " "}.get(c, " "))
            if c == " " and self.s[:self.i].endswith("\\ ") and re.match(r"\s*\{", self.s[self.i:]):
                out[-1] = "\\ "                                 # ℝ \ {0}
            return
        name, self.i = m.group(1), m.end()
        if name in _FRACTIONS:
            self.fraction(out)
        elif name in _BINOMIALS:
            n, k = self.argument(), self.argument()
            self.word(out, f"binomial({_bare(n)}, {_bare(k)})")
        elif name == "sqrt":
            index = None
            if self.accept("["):
                index = _bare(self.until("]"))
            arg = _bare(self.argument())
            self.word(out, f"sqrt({arg})" if index in (None, "2") else f"{_group(arg)}^(1/{_group(index)})")
        elif name in _BIG:
            self.big_operator(out, _BIG[name])
        elif name in _INTEGRALS:
            self.integral(out, _INTEGRALS[name])
        elif name == "lim":
            low, _ = self.bounds()
            if not low or "->" not in low:
                raise ParseError(T("Indiquez la variable et le point de la limite, par exemple \\lim_{x \\to 0}."))
            var, point = (p.strip() for p in low.split("->", 1))
            point = re.sub(r"\^\s*\(?([+-])\)?$", r"\1", point)
            self.word(out, f"limit of {_strip_question(self.rest())} as {var} -> {point}")
        elif name in _FUNCTIONS:
            self.function(out, _FUNCTIONS[name])
        elif name in _WORDS:
            self.word(out, _WORDS[name])
            self.after_word(out)
        elif name == "left":
            if not self.accept("."):                            # « . »: an invisible delimiter
                self.spaces()
                if self.i < len(self.s):
                    self.token(out)
            inner = self.rest()
            m = _RIGHT.match(self.s, self.i)
            if not m:
                raise ParseError(T("« \\left » sans « \\right » dans la formule LaTeX."))
            self.i = m.end()
            out.append(inner)
            self.accept(".")
        elif name == "right":
            raise ParseError(T("« \\right » sans « \\left » dans la formule LaTeX."))
        elif name in ("lfloor", "lceil"):
            inner = self.until("\\r" + name[1:])
            self.word(out, f"{'floor' if name == 'lfloor' else 'ceiling'}({_bare(inner.removesuffix('\\'))})")
        elif name in _BARS:
            self.word(out, f"conjugate({_bare(self.argument())})")
        elif name == "mathbb":
            letter = self.argument()
            self.word(out, _SETS.get(letter, letter))
        elif name == "pmod":
            out.append(f" (mod {_bare(self.argument())})")
        elif name in ("circ", "degree"):
            out.append("°")
        elif name == "prime":
            out.append("'")
            while self.accept("\\prime"):
                out.append("'")
        elif name == "begin":
            self.environment(out)
        elif name in _CONTENTS:
            if name in ("text", "textrm", "mbox") and self.peek("{"):
                out.append(" " + self.raw_group() + " ")
            else:
                self.word(out, self.argument())
                if name == "operatorname":
                    self.after_word(out)
        elif name in _SYMBOLS:
            sign = _SYMBOLS[name]
            out.append(sign if sign in ("|", _LBRACE, _RBRACE, "[", "]", "∂") else f" {sign} ")
            self.spaces()
        elif name in _SPACES:
            out.append(" ")
        elif name not in _IGNORED:
            raise ParseError(T("Commande LaTeX non prise en charge : « %(c)s ».", c="\\" + name))


def _strip_question(s):
    """« … = ? », « … = »: the question mark of an exercise."""
    return re.sub(r"\s*=\s*\??\s*$", "", s).strip()


def _drop_parentheses(s):
    """Write the fractions without parentheses where no operator needs them: 1/2 + 1/3, but (1/2) x and 2^(1/3)."""
    while True:
        k = s.rfind(_OPEN)                                      # the last opening one has no other inside
        if k < 0:
            return s
        j = s.index(_CLOSE, k)
        before, after = s[:k].rstrip(), s[j + 1:].lstrip()
        keep = (before and before[-1] not in "+-=,([<>" + _LBRACE) or (after and after[0] not in "+-=,)]<>" + _RBRACE)
        s = s[:k] + ("(" if keep else "") + s[k + 1:j] + (")" if keep else "") + s[j + 1:]


def from_latex(q):
    """The query with its LaTeX rewritten; unchanged when it holds none."""
    if not is_latex(q):
        return q
    s = _strip_question(_drop_parentheses(_Reader(q.strip()).until(None)))
    s = s.replace(_LBRACE, "{").replace(_RBRACE, "}")
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"(?<=[(\[]) | (?=[)\],])", "", s).strip()
    m = re.match(r"^∂(\^\d)?/∂([a-z])(\^\d)?\s*(?=[^\s=])(.+)$", s)
    if m and m.group(1) == m.group(3) and m.group(1) in (None, "^2"):
        return f"{'second ' if m.group(1) else ''}derivative of {_bare(m.group(4))} with respect to {m.group(2)}"
    return s
