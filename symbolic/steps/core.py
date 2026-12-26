"""Common data structure for step-by-step solutions.

A solution is a tree of :class:`Step`. Each step has an explanation (prose
in the current language, see ``symbolic.i18n``, inline math written as
``\\( ... \\)``), an optional display formula and optional sub-steps. :func:`flatten` turns the tree into the flat list sent to
the browser: ``[{"depth": int, "text": str, "latex": str | None}, ...]``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp

from ..i18n import T

MAX_ITEMS = 120


def tex(e) -> str:
    if isinstance(e, str):
        return e
    out = sp.latex(e, ln_notation=True)
    return re.sub(r"(?<![\w.}^_])1 \\cdot ", "", out)


def tidy_floats(e):
    """Floating-point rounding noise out of an expression, for display: a Float far below the largest one (7.1e-15
    beside 100.0) is dropped, and a whole Float is shown as an integer (1.0 P - 100.0 -> P - 100). Other decimals stay
    as written (0.1 is not turned into 1/10)."""
    if isinstance(e, str) or not isinstance(e, sp.Basic):
        return e
    floats = e.atoms(sp.Float)
    if not floats:
        return e
    big = max(abs(f) for f in floats)
    rep = {}
    for f in floats:
        if abs(f) < 1e-13 * big:
            rep[f] = sp.S.Zero
        elif abs(f) < 1e15 and f == int(f):
            rep[f] = sp.Integer(int(f))
    return e.xreplace(rep) if rep else e


def m(e) -> str:
    """Inline math for step texts."""
    return r"\(" + tex(e) + r"\)"


def paren(e) -> str:
    """LaTeX of ``e`` wrapped in parentheses when it is not atomic."""
    e = sp.sympify(e)
    if e.is_Atom and not (e.is_Number and e < 0):
        return tex(e)
    return rf"\left({tex(e)}\right)"


def pm(e) -> str:
    """LaTeX of a factor in a product: parentheses only for sums and negative terms."""
    e = sp.sympify(e)
    if e.is_Add or e.could_extract_minus_sign():
        return rf"\left({tex(e)}\right)"
    return tex(e)


@dataclass
class Step:
    text: str = ""
    latex: str | None = None
    sub: list = field(default_factory=list)
    conclusion: str | None = None   # text before ``latex`` after the sub-steps; default T("D'où :")
    narrow: str | None = None       # the same formula for narrow screens (a table with rows and columns swapped)


def transpose_array(latex):
    """The same table with its rows and columns swapped, the first row becoming the first column: the narrow form of a
    wide table whose columns are positions on an axis (variation and sign tables). None when ``latex`` is not a plain
    \\begin{array}…\\end{array}."""
    found = re.fullmatch(r"\\begin\{array\}\{([lcr|]+)\}(.*)\\end\{array\}", latex.strip(), re.S)
    if not found or "\\begin" in found.group(2):
        return None
    spec, body = found.groups()
    cols, rules_after = [], set()
    for ch in spec:
        if ch == "|":
            rules_after.add(len(cols) - 1)
        else:
            cols.append(ch)
    rows, rules_before = [], set()
    for raw in body.split("\\\\"):
        r = raw.strip()
        if r.startswith("\\hline"):
            rules_before.add(len(rows))
            r = r[len("\\hline"):].strip()
        if r:
            rows.append([c.strip() for c in re.split(r"(?<!\\)&", r)])
    if not rows or any(len(r) != len(cols) for r in rows):
        return None
    new_spec = "".join(("|" if j in rules_before else "") + ("l" if j == 0 else "c") for j in range(len(rows)))
    out = [("\\hline " if i - 1 in rules_after else "") + " & ".join(r[i] for r in rows) for i in range(len(cols))]
    return "\\begin{array}{" + new_spec + "}" + " \\\\ ".join(out) + "\\end{array}"


def flatten(steps, depth: int = 0) -> list[dict]:
    out: list[dict] = []
    for s in steps:
        if s is None:
            continue
        if s.sub:
            if s.text:
                out.append({"depth": depth, "text": s.text, "latex": None})
            out.extend(flatten(s.sub, depth + 1))
            if s.latex:
                out.append({"depth": depth, "text": s.conclusion or T("D'où :"), "latex": s.latex})
        elif s.text or s.latex:
            out.append({"depth": depth, "text": s.text, "latex": s.latex})
        else:
            continue
        if s.narrow and s.latex:
            out[-1]["narrow"] = s.narrow
    if depth == 0 and len(out) > MAX_ITEMS:
        out = out[:MAX_ITEMS] + [{"depth": 0, "text": T("… (étapes suivantes omises)"), "latex": None}]
    return out


class NoSteps(Exception):
    """Raised when no readable step-by-step solution is available."""
