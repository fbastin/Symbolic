"""Step-by-step prime factorisation and Euclid's algorithm."""

from __future__ import annotations

import math

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step


def factor_steps(n: int) -> list[Step]:
    n = abs(int(n))
    if n < 2 or n > 10**15:
        raise NoSteps()
    lines, cur, p, factors = [], n, 2, []
    while p * p <= cur:
        while cur % p == 0:
            lines.append(rf"{cur} = {p} \times {cur // p}")
            factors.append(p)
            cur //= p
        p = 3 if p == 2 else p + 2
        if len(lines) > 40:
            raise NoSteps()
    steps = [Step(T(r"On divise successivement par les nombres premiers 2, 3, 5, 7… tant que c'est possible."),
                  r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}" if lines else None)]
    if cur > 1 and cur < 100:
        factors.append(cur)
        steps.append(Step(T(r"Le dernier quotient \(%(q)s\) est un nombre premier.", q=cur)))
    elif cur > 1:
        factors.append(cur)
        bound = math.isqrt(cur)
        steps.append(Step(T(r"Le quotient restant \(%(q)s\) n'a aucun diviseur premier \(\leq \sqrt{%(q)s} \approx "
                            r"%(b)s\) : il est premier.", q=cur, b=bound)))
    counts = sp.factorint(n)
    result = r" \cdot ".join(f"{q}^{{{e}}}" if e > 1 else str(q) for q, e in sorted(counts.items()))
    steps.append(Step(T("On regroupe les facteurs identiques :"), rf"{n} = {result}"))
    return steps


def gcd_steps(a: int, b: int) -> list[Step]:
    a, b = abs(int(a)), abs(int(b))
    if a == 0 or b == 0:
        raise NoSteps()
    if a < b:
        a, b = b, a
    lines = []
    x, y = a, b
    while y:
        q, r = divmod(x, y)
        lines.append(rf"{x} = {q} \times {y} + {r}")
        x, y = y, r
        if len(lines) > 40:
            raise NoSteps()
    g = x
    lcm = a * b // g
    return [
        Step(T(r"Algorithme d'Euclide : on remplace \((a, b)\) par \((b, r)\) où \(r\) est le reste de la division "
               r"de \(a\) par \(b\), jusqu'à obtenir un reste nul."),
             r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}"),
        Step(T("Le pgcd est le dernier reste non nul :"),
             T(r"\operatorname{pgcd}(%(a)s, %(b)s) = %(g)s", a=a, b=b, g=g)),
        Step(T(r"Et \(\operatorname{ppcm}(a, b) = \frac{ab}{\operatorname{pgcd}(a, b)}\) :"),
             T(r"\operatorname{ppcm}(%(a)s, %(b)s) = \frac{%(a)s \times %(b)s}{%(g)s} = %(l)s", a=a, b=b, g=g, l=lcm)),
    ]
