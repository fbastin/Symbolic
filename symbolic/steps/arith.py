"""Step-by-step prime factorisation and Euclid's algorithm."""

from __future__ import annotations

import math

import sympy as sp

from ..i18n import T
from .core import NoSteps, Step, m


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


# ================================================================== extended Euclid, modular inverse, congruences

def _bezout_lines(a: int, b: int):
    """Euclid's divisions of a by b and the back substitution giving u a + v b = gcd."""
    rows, x, y = [], a, b
    while y:
        q, r = divmod(x, y)
        rows.append((x, q, y, r))
        x, y = y, r
        if len(rows) > 30:
            raise NoSteps()
    return rows, x


def modinv_steps(a: int, n: int) -> list[Step]:
    a, n = int(a), int(n)
    if n < 2:
        raise NoSteps()
    a0 = a % n
    if a0 == 1:
        return [Step(T(r"\(%(a)s \equiv 1 \pmod{%(n)s}\) est son propre inverse.", a=a, n=n))]
    rows, g = _bezout_lines(n, a0)
    steps = []
    if a0 != a:
        steps.append(Step(T(r"On réduit d'abord \(%(a)s\) modulo \(%(n)s\) :", a=a, n=n), rf"{a} \equiv {a0} \pmod{{{n}}}"))
    steps.append(Step(T(r"Algorithme d'Euclide sur \(%(n)s\) et \(%(a)s\) :", n=n, a=a0),
                      r"\begin{aligned}" + r" \\ ".join(rf"{x} &= {q} \times {y} + {r}" for x, q, y, r in rows) + r"\end{aligned}"))
    if g != 1:
        steps.append(Step(T(r"Le pgcd vaut \(%(g)s \neq 1\) : \(%(a)s\) n'est pas inversible modulo \(%(n)s\).", g=g, a=a0, n=n)))
        return steps
    # back substitution: keep r_i = s_i n + t_i a
    s0, t0, s1, t1 = 1, 0, 0, 1
    lines = []
    for x, q, y, r in rows[:-1]:
        s0, t0, s1, t1 = s1, t1, s0 - q * s1, t0 - q * t1
        lines.append(rf"{r} &= {x} - {q} \times {y} = {s1} \times {n} {'+' if t1 >= 0 else '-'} {abs(t1)} \times {a0}")
    steps.append(Step(T("On remonte les calculs pour écrire 1 comme combinaison de %(n)s et %(a)s (identité de Bézout) :",
                        n=m(n), a=m(a0)),
                      r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}" if lines else rf"1 = 0 \times {n} + 1 \times 1"))
    inv = t1 % n
    if (inv * a) % n != 1:
        raise NoSteps()
    steps.append(Step(T(r"Modulo \(%(n)s\), le terme en \(%(n)s\) disparaît : \(%(t)s \times %(a)s \equiv 1\), "
                        r"donc l'inverse est \(%(i)s\).", n=n, t=t1, a=a0, i=inv if t1 == inv else rf"{t1} \equiv {inv}"),
                      rf"{a}^{{-1}} \equiv {inv} \pmod{{{n}}}"))
    steps.append(Step(T("Vérification :"), rf"{a0} \times {inv} = {a0 * inv} = {(a0 * inv) // n} \times {n} + 1"))
    return steps


def congruence_steps(a: int, b: int, n: int) -> list[Step]:
    """Steps for a x ≡ b (mod n)."""
    a, b, n = int(a) % int(n), int(b) % int(n), int(n)
    if n < 2 or a == 0:
        raise NoSteps()
    g = math.gcd(a, n)
    steps = [Step(T(r"On calcule \(\operatorname{pgcd}(%(a)s, %(n)s) = %(g)s\).", a=a, n=n, g=g))]
    if b % g:
        steps.append(Step(T(r"\(%(g)s\) ne divise pas \(%(b)s\) : la congruence n'a pas de solution.", g=g, b=b)))
        return steps
    if g > 1:
        a2, b2, n2 = a // g, b // g, n // g
        steps.append(Step(T(r"\(%(g)s\) divise \(%(b)s\) : on divise tout par \(%(g)s\).", g=g, b=b),
                          rf"{a2}x \equiv {b2} \pmod{{{n2}}}"))
    else:
        a2, b2, n2 = a, b, n
    if a2 % n2 == 1:
        x0 = b2 % n2
        steps.append(Step(T("Le coefficient de x vaut 1 :"), rf"x \equiv {x0} \pmod{{{n2}}}"))
    else:
        inv = pow(a2, -1, n2)
        steps.append(Step(T(r"On cherche l'inverse de \(%(a)s\) modulo \(%(n)s\) :", a=a2, n=n2), sub=modinv_steps(a2, n2),
                          latex=rf"{a2}^{{-1}} \equiv {inv} \pmod{{{n2}}}"))
        x0 = (inv * b2) % n2
        steps.append(Step(T(r"On multiplie les deux membres par \(%(i)s\) :", i=inv),
                          rf"x \equiv {inv} \times {b2} = {inv * b2} \equiv {x0} \pmod{{{n2}}}"))
    if g > 1:
        sols = ", ".join(str(x0 + k * n2) for k in range(g))
        steps.append(Step(T(r"Modulo \(%(n)s\), cela donne \(%(g)s\) solutions :", n=n, g=g), rf"x \equiv {sols} \pmod{{{n}}}"))
    return steps


# ================================================================== bases

_DIG = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def base_steps(n: int, base: int) -> list[Step]:
    """Conversion of a decimal integer to ``base`` by successive divisions."""
    n, base = int(n), int(base)
    if n < 0 or not 2 <= base <= 36:
        raise NoSteps()
    if n == 0:
        return [Step(T("Zéro s'écrit 0 dans toute base."))]
    rows, x = [], n
    while x:
        q, r = divmod(x, base)
        rows.append((x, q, r))
        x = q
        if len(rows) > 40:
            raise NoSteps()
    digits = "".join(_DIG[r] for _, _, r in reversed(rows))
    lines = [rf"{x} &= {base} \times {q} + {r}" + (rf" \quad (\text{{{_DIG[r]}}})" if r >= 10 else "") for x, q, r in rows]
    return [Step(T(r"On divise successivement par \(%(b)s\) jusqu'à obtenir un quotient nul ; on note les restes :", b=base),
                 r"\begin{aligned}" + r" \\ ".join(lines) + r"\end{aligned}"),
            Step(T("On lit les restes de bas en haut :"), rf"{n} = {digits}_{{{base}}}")]


def to_decimal_steps(digits: str, base: int) -> list[Step]:
    """Conversion of a numeral written in ``base`` to decimal (positional expansion)."""
    digits = digits.upper().lstrip("0") or "0"
    base = int(base)
    if not 2 <= base <= 36 or len(digits) > 40:
        raise NoSteps()
    k = len(digits)
    terms = [rf"{_DIG.index(d)} \times {base}^{{{k - 1 - i}}}" for i, d in enumerate(digits)]
    values = [_DIG.index(d) * base ** (k - 1 - i) for i, d in enumerate(digits)]
    total = sum(values)
    return [Step(T(r"Chaque chiffre est multiplié par une puissance de \(%(b)s\) selon sa position :", b=base),
                 rf"{digits}_{{{base}}} = " + " + ".join(terms)),
            Step(T("On calcule :"), " + ".join(str(v) for v in values) + f" = {total}")]


# ================================================================== fractions

def fraction_steps(terms) -> list[Step]:
    """a/b ± c/d (± …): ``terms`` are the rational numbers in the order written; common denominator, then reduce."""
    terms = [sp.Rational(t) for t in terms]
    if not 2 <= len(terms) <= 5:
        raise NoSteps()
    e = sum(terms, sp.S.Zero)
    dens = [t.q for t in terms]
    if all(d == 1 for d in dens):
        raise NoSteps()
    L = math.lcm(*dens)
    steps = [Step(T(r"Dénominateur commun : \(\operatorname{ppcm}(%(d)s) = %(l)s\).", d=", ".join(map(str, dens)), l=L))]
    pieces, nums = [], []
    for t in terms:
        k = L // t.q
        nums.append(t.p * k)
        pieces.append(rf"\frac{{{t.p}" + (rf" \times {k}" if k != 1 else "") + rf"}}{{{t.q}" + (rf" \times {k}" if k != 1 else "") + "}")
    joined = " + ".join(pieces).replace("+ \\frac{-", "- \\frac{")
    steps.append(Step(T("On écrit chaque fraction avec ce dénominateur :"),
                      joined + " = " + " + ".join(rf"\frac{{{n}}}{{{L}}}" for n in nums).replace("+ \\frac{-", "- \\frac{")))
    total = sum(nums)
    steps.append(Step(T("On additionne les numérateurs :"), rf"\frac{{{total}}}{{{L}}}"))
    r = sp.Rational(total, L)
    g = math.gcd(total, L)
    if g > 1:
        steps.append(Step(T(r"On simplifie par \(%(g)s\) :", g=g), rf"\frac{{{total}}}{{{L}}} = \frac{{{total // g} \times {g}}}"
                          rf"{{{L // g} \times {g}}} = {sp.latex(r)}"))
    if r != e:
        raise NoSteps()
    return steps
