"""Arithmetic and number theory: digits, primes, divisors, gcd, modular arithmetic, equations in integers, bases,
repeating decimals, integer functions, bits.
"""

from __future__ import annotations

import functools
import itertools
import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_relation, split_top, strip_accents
from .common import (colon, eq_item, _exact, HANDLERS, is_simple_number, item, LEAD, note, num_str, _ordinal,
                     parse_display, _strip_solve, _sym_text, tex, txt)
from .generic import expression_pods, number_pods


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
        (r"^(.+?)\s+(?:in|en)\s+(?:hexad[eé]cimal|hex)$", "hex"),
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
                 r"least\s+common\s+multiple|plus\s+petit\s+commun\s+multiple)\s*(?:of|de|des|du|entre)?\s*"
                 r"(.+?\s+(?:and|et)\s+.+|-?\d+(?:\s*[,;]\s*-?\d+|\s+-?\d+)+)$",
                 q, re.I)
    if m:
        name = m.group(1).lower()
        fn = sp.gcd if name.startswith(("gcd", "pgcd", "greatest", "plus grand")) else sp.lcm
        label = pick("pgcd", "gcd") if fn is sp.gcd else pick("ppcm", "lcm")
        args = [parse_math(p) for p in _gcd_operands(m.group(2).strip())]
        if len(args) < 2:
            return False
        res.interpretation(rf"\operatorname{{{label}}}(" + ", ".join(tex(a) for a in args) + ")",
                           f"{label}(" + ", ".join(txt(a) for a in args) + ")")
        pod = res.pod(T("Résultat"), lambda: item(functools.reduce(fn, args)), primary=True)
        if len(args) == 2 and all(a.is_Integer for a in args):
            res.attach_steps(pod, lambda: st.gcd_steps(*args))
        return True
    return False


def _gcd_operands(text):
    """« 12, 18 », « 12,18 », « 12 ; 18 », « 12 18 », « 12 et 18 », « 1,000, 18 » -> the operands as strings.
    A comma followed by a space or a semicolon separates them, and then « 1,000 » is a thousands separator;
    with only bare commas, each one separates (« 12,18 »)."""
    spaced = re.search(r",\s|;|\s(?:and|et)\s", text)
    sep = r"\s*;\s*|\s+(?:and|et)\s+|" + (r"\s*,\s+" if spaced else r"\s*,\s*")
    if not re.search(r"[a-z(]", text, re.I):
        sep += r"|\s+"
    parts = [p.strip() for p in re.split(sep, text) if p.strip()]
    return [p.replace(",", "") if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+", p) else p for p in parts]


# ================================================================== modular arithmetic

_MOD = r"(?:mod|modulo)"
_CONGRUENCE = re.compile(r"^(?P<l>.+?)\s*(?:≡|==?)\s*(?P<r>.+?)\s*(?:\(\s*" + _MOD + r"\s+(?P<m1>[^()]+?)\s*\)|"
                         + _MOD + r"\s+(?P<m2>.+?))$", re.I)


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
                method = _euler_reduction(int(a), int(b), n)
                if method:
                    res.add(T("Méthode"), method)
            return True
    a = parse_math(left)
    if not getattr(a, "is_Integer", False):
        return False      # a fraction, a real or an expression: Mod() as parsed (real remainder)
    res.interpretation(rf"{tex(parse_display(left))} \bmod {n}", f"{left} mod {n}")
    res.add(T("Résultat"), item(sp.Integer(int(a) % n)), primary=True)
    return True


def _euler_reduction(a, b, n):
    """2^100 mod 13: Fermat's little theorem (n prime) or Euler's theorem lowers the exponent; items, or None."""
    if n < 2 or math.gcd(a, n) != 1 or b < 2:
        return None
    prime = sp.isprime(n)
    e = n - 1 if prime else int(sp.totient(n))
    if b < e or e < 2:
        return None
    k, r = divmod(b, e)
    v = pow(a, r, n)
    law = (T("Petit théorème de Fermat (%(n)s est premier et ne divise pas %(a)s) :", n=n, a=a) if prime else
           T("Théorème d'Euler (pgcd(%(a)s, %(n)s) = 1 et φ(%(n)s) = %(e)s) :", a=a, n=n, e=e))
    big = rf"{a}^{{{r}}} = {a ** r}" if r and a ** r != v and a ** r < 10**12 else ""
    out = [note(law), item(latex=rf"{a}^{{{e}}} \equiv 1 \pmod{{{n}}}", text=f"{a}^{e} ≡ 1 (mod {n})"),
           note(T("On divise l'exposant par %(e)s :", e=e)), item(latex=rf"{b} = {e} \times {k} + {r}", text=f"{b} = {e} × {k} + {r}"),
           item(latex=rf"{a}^{{{b}}} = \left({a}^{{{e}}}\right)^{{{k}}} \times {a}^{{{r}}} \equiv {a}^{{{r}}}"
                      + (rf" = {a ** r}" if big else "") + rf" \equiv {v} \pmod{{{n}}}",
                text=f"{a}^{b} = ({a}^{e})^{k} × {a}^{r} ≡ {a}^{r}" + (f" = {a ** r}" if big else "") + f" ≡ {v} (mod {n})")]
    return out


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
        # the first 301 primes to show, and π(hi) − π(lo − 1) to count them: listing the 664 579 primes below 10⁷
        # took seconds
        shown = list(itertools.islice(sp.primerange(max(lo, 2), hi + 1), 301))
        count = len(shown) if len(shown) <= 300 else int(sp.primepi(hi) - sp.primepi(max(lo, 2) - 1))
        shown = shown[:300]
        res.interpretation(rf"\{{ p \in \mathbb{{P}} : {tex(lo)} \leq p \leq {tex(hi)} \}}", f"ℙ ∩ [{lo}, {hi}]")
        out = [item(latex=", ".join(map(str, shown)) + (r", \ldots" if count > 300 else ""),
                    text=", ".join(map(str, shown)) + (", …" if count > 300 else ""))] if shown else []
        out.append(note(T("Aucun nombre premier dans cet intervalle.") if not count else T("Un seul nombre premier.")
                        if count == 1 else T("%(n)s nombres premiers.", n=count)))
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


def _large_base(value, num, src, dst, res):
    """255 en base 64: past base 36 there are no usual digit symbols; each digit is written in decimal, (3, 63)_64."""
    if value > 10 ** 60:
        raise ParseError(T("Nombre trop grand."))
    digits, n = [], value
    while n:
        n, r = divmod(n, dst)
        digits.append(r)
    digits = digits[::-1] or [0]
    res.interpretation(rf"{num.upper()}_{{{src}}} \;\to\; \text{{{T('base')}}}\ {dst}", f"{num.upper()} ({T('base')} {src}) → {T('base')} {dst}")
    res.add(T("Résultat"), item(latex=r"(" + r",\ ".join(map(str, digits)) + rf")_{{{dst}}}", text=f"({', '.join(map(str, digits))}) ({T('base')} {dst})",
                                caption=T("chiffres en base %(b)s, chacun écrit en décimal", b=dst)), primary=True)
    k = len(digits) - 1
    res.add(T("Développement"), item(latex=" + ".join(rf"{d} \times {dst}^{{{k - i}}}" for i, d in enumerate(digits) if d) + f" = {value}",
                                     text=" + ".join(f"{d}·{dst}^{k - i}" for i, d in enumerate(digits) if d) + f" = {value}"))
    if dst == 64:
        res.add(T("Remarque"), note(T("À ne pas confondre avec l'encodage Base64 d'un texte, qui code des octets avec les symboles A–Z, a–z, 0–9, + et /.")))
    return True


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
    if 2 <= src <= 36 and 36 < dst <= 10 ** 6 and (src != 10 or re.fullmatch(r"\d+", num)):
        return _large_base(_from_base(num, src), num, src, dst, res)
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


# ================================================================== numbers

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


# ================================================================== number theory: rephrasings, Carmichael, amicable numbers

def _dispatch(q2, res, skip):
    """Hand a rewritten query to the handlers (all but ``skip``)."""
    for h in HANDLERS:
        if h is not skip and h(q2, res):
            return True
    return False


_HOW_MANY = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "two": 2, "three": 3, "four": 4, "five": 5}


def handle_number_theory_more(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    # « décomposition de 2024 en facteurs premiers », « développement en fraction continue de 415/93 »
    m = (re.match(r"^(?:la\s+)?d[eé]composition\s+(?:de\s+|du\s+nombre\s+)(.+?)\s+en\s+(?:produit\s+de\s+)?facteurs\s+premiers$", low)
         or re.match(r"^(?:d[eé]composer|factoriser)\s+(.+?)\s+en\s+(?:produit\s+de\s+)?facteurs\s+premiers$", low)
         or re.match(r"^(?:write\s+|express\s+)?(.+?)\s+as\s+a\s+product\s+of\s+primes$", low))
    if m and re.fullmatch(r"[\d\s^*+()-]+", m.group(1)):
        return _dispatch(pick(f"décomposition en facteurs premiers de {m.group(1)}", f"prime factorization of {m.group(1)}"),
                         res, handle_number_theory_more)
    m = re.match(r"^(?:le\s+)?d[eé]veloppement\s+en\s+fraction\s+continue\s+(?:de\s+|d'\s*)(.+)$", q.strip(), re.I)
    if m:
        return _dispatch(f"fraction continue de {m.group(1)}", res, handle_number_theory_more)
    # « petit théorème de Fermat pour 2^100 mod 13 », « Fermat's little theorem 2^100 mod 13 »
    m = (re.match(r"^(?:(?:avec|par)\s+)?(?:le\s+)?(?:petit\s+)?th[eé]or[eè]me\s+(?:de\s+fermat|d'euler)\s*(?:pour|appliqu[eé]\s+[aà]|:)?\s*(.+)$", low)
         or re.match(r"^(?:(?:using|with|by)\s+)?(?:fermat'?s\s+little|euler'?s)\s+theorem\s*(?:for|on|to|:)?\s*(.+)$", low))
    if m and re.search(r"\bmod", m.group(1)):
        return _dispatch(m.group(1), res, handle_number_theory_more)
    # last k digits of a^b
    m = (re.match(r"^(?:les\s+)?(\d+|deux|trois|quatre|cinq|six)\s+derniers\s+chiffres\s+(?:de\s+|d'\s*)(.+)$", low)
         or re.match(r"^(?:the\s+)?last\s+(\d+|two|three|four|five|six)\s+digits\s+of\s+(.+)$", low))
    if m:
        k = _HOW_MANY.get(m.group(1)) or int(m.group(1))
        raw = parse_display(m.group(2))
        if not 1 <= k <= 50:
            raise ParseError(T("Nombre de chiffres trop grand."))
        if raw.is_Pow and raw.base.is_Integer and raw.exp.is_Integer and raw.exp > 0:
            a, b = int(raw.base), int(raw.exp)
            v = pow(a, b, 10 ** k)
        else:
            e = parse_math(m.group(2))
            if not getattr(e, "is_Integer", False):
                raise ParseError(T("Un nombre entier est attendu."))
            a = b = None
            v = abs(int(e)) % 10 ** k
        digits = str(v).zfill(k)
        res.interpretation(rf"{tex(raw)} \bmod 10^{{{k}}}", f"{m.group(2)} mod 10^{k}")
        res.add(T("Résultat"), item(latex=digits, text=digits,
                                    caption=T("%(k)s derniers chiffres", k=k)), primary=True)
        res.add(T("Calcul"), item(latex=rf"{tex(raw)} \equiv {v} \pmod{{{10 ** k}}}", text=f"{m.group(2)} ≡ {v} (mod {10 ** k})"))
        if a is not None:
            method = _euler_reduction(a, b, 10 ** k)
            if method:
                res.add(T("Méthode"), method)
        return True
    # Carmichael numbers (Korselt's criterion)
    m = (re.match(r"^(\d+)\s+est[- ]il\s+un\s+nombre\s+de\s+carmichael$", low)
         or re.match(r"^(?:est[- ]ce\s+que\s+)?(\d+)\s+est\s+un\s+nombre\s+de\s+carmichael$", low)
         or re.match(r"^is\s+(\d+)\s+a\s+carmichael\s+number$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**15)
        res.interpretation(T(r"%(n)s\ \text{nombre de Carmichael ?}", n=n), T("%(n)s nombre de Carmichael ?", n=n))
        fac = sp.factorint(n)
        ok = n > 2 and not sp.isprime(n) and n % 2 and all(k == 1 for k in fac.values()) and all((n - 1) % (p_ - 1) == 0 for p_ in fac)
        res.add(T("Résultat"), note(T("Oui : %(n)s est un nombre de Carmichael.", n=n) if ok else
                                    T("Non : %(n)s n'est pas un nombre de Carmichael.", n=n)), primary=True)
        res.add(T("Critère de Korselt"), note(T("n est un nombre de Carmichael si et seulement s'il est composé, sans facteur carré, "
                                                "et si p − 1 divise n − 1 pour chaque facteur premier p.")))
        rows = [item(latex=rf"{n} = {sp.latex(sp.factorint(n, visual=True))}", text=f"{n} = " + " × ".join(
            f"{p_}^{k}" if k > 1 else str(p_) for p_, k in fac.items()))] if n > 1 else []
        if sp.isprime(n):
            rows.append(note(T("%(n)s est premier.", n=n)))
        elif any(k > 1 for k in fac.values()):
            rows.append(note(T("%(n)s a un facteur carré.", n=n)))
        else:
            for p_ in fac:
                d, r = divmod(n - 1, p_ - 1)
                rows.append(item(latex=rf"{n - 1} = {p_ - 1} \times {d}" if r == 0 else rf"{p_ - 1} \nmid {n - 1}",
                                 text=f"{n - 1} = {p_ - 1} × {d}" if r == 0 else f"{p_ - 1} ∤ {n - 1}"))
        res.add(T("Vérification"), rows)
        if ok:
            res.add(T("Conséquence"), note(T("Pour tout a premier avec %(n)s, a^%(m)s ≡ 1 (mod %(n)s) : %(n)s passe le test de Fermat "
                                             "sans être premier.", n=n, m=n - 1)))
        return True
    m = (re.match(r"^(?:les\s+)?nombres\s+de\s+carmichael\s+(?:inf[eé]rieurs\s+[aà]|jusqu'[aà]|plus\s+petits\s+que)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?carmichael\s+numbers\s+(?:below|under|less\s+than|up\s+to)\s+(\d+)$", low))
    if m:
        n = _bounded_int(m.group(1), 1, 10**6)
        found = [k for k in range(3, n + 1, 2) if not sp.isprime(k) and _korselt(k)]
        res.interpretation(T(r"\text{nombres de Carmichael} \leq %(n)s", n=n), T("nombres de Carmichael ≤ %(n)s", n=n))
        res.add(T("Résultat"), item(latex=", ".join(map(str, found)) or r"\emptyset", text=", ".join(map(str, found)) or "∅"), primary=True)
        return True
    # amicable numbers
    m = (re.match(r"^(\d+)\s+et\s+(\d+)\s+sont[- ]ils\s+(?:des\s+nombres\s+)?amicaux$", low)
         or re.match(r"^(?:les\s+)?nombres\s+amicaux\s+(\d+)\s+et\s+(\d+)$", low)
         or re.match(r"^are\s+(\d+)\s+and\s+(\d+)\s+(?:an\s+)?amicable(?:\s+(?:pair|numbers))?$", low)
         or re.match(r"^(?:the\s+)?amicable\s+(?:pair|numbers)\s+(\d+)\s+and\s+(\d+)$", low))
    if m:
        a, b = _bounded_int(m.group(1), 1, 10**12), _bounded_int(m.group(2), 1, 10**12)
        sa, sb = int(sp.divisor_sigma(a)) - a, int(sp.divisor_sigma(b)) - b
        ok = sa == b and sb == a and a != b
        res.interpretation(T(r"%(a)s,\ %(b)s\ \text{amicaux ?}", a=a, b=b), T("%(a)s et %(b)s amicaux ?", a=a, b=b))
        res.add(T("Résultat"), note(T("Oui : %(a)s et %(b)s sont amicaux.", a=a, b=b) if ok else
                                    T("Non : %(a)s et %(b)s ne sont pas amicaux.", a=a, b=b)), primary=True)
        res.add(T("Définition"), note(T("Deux nombres sont amicaux si chacun est la somme des diviseurs stricts de l'autre.")))
        res.add(T("Sommes des diviseurs stricts"), [_proper_sum_item(a, sa), _proper_sum_item(b, sb)])
        return True
    return False


def _korselt(n):
    fac = sp.factorint(n)
    return len(fac) > 1 and all(k == 1 for k in fac.values()) and all((n - 1) % (p_ - 1) == 0 for p_ in fac)


def _proper_sum_item(n, total):
    divs = sp.divisors(n)[:-1]
    if len(divs) <= 14:
        return item(latex=" + ".join(map(str, divs)) + rf" = {total}", text=" + ".join(map(str, divs)) + f" = {total}",
                    caption=T("diviseurs stricts de %(n)s", n=n))
    return item(latex=rf"\sigma({n}) - {n} = {total}", text=f"σ({n}) − {n} = {total}")


# ================================================================== more number theory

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
        for _ in range(5):                  # (x_2, y_2) … (x_6, y_6): the fundamental solution is shown above
            xk, yk = x1 * xk + D * y1 * yk, x1 * yk + y1 * xk
            sols.append((xk, yk))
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
         or re.match(r"^(?:le\s+)?nombre\s+de\s+catalan\s+(?:c\s*_?\s*\{?\(?\s*)?(\d+)\s*[)}]?$", low)
         or re.match(rf"^(?:the\s+)?{_NTH}\s+catalan\s+number$", low)
         or re.match(r"^(?:the\s+)?catalan\s+number\s+(?:c\s*_?\s*\{?\(?\s*)?(\d+)\s*[)}]?$", low))
    ml = (re.match(r"^(?:les\s+)?(?:(\d+)\s+premiers\s+)?nombres\s+de\s+catalan(?:\s+(?:jusqu'[aà]|de\s+0\s+[aà])\s+(?:c\s*_?\s*)?(\d+))?$", low)
          or re.match(r"^(?:the\s+)?(?:first\s+(\d+)\s+)?catalan\s+numbers(?:\s+(?:up\s+to|to|through)\s+(?:c\s*_?\s*)?(\d+))?$", low))
    if ml and not m:
        last = int(ml.group(2)) if ml.group(2) else (int(ml.group(1)) - 1 if ml.group(1) else 10)
        if not 0 <= last <= 500:
            raise ParseError(T("Nombre trop grand."))
        vals = [sp.catalan(k) for k in range(last + 1)]
        res.interpretation(rf"C_0, \ldots, C_{{{last}}}", f"C_0, …, C_{last}")
        res.add(T("Nombres de Catalan"), item(latex=", ".join(map(str, vals)), text=", ".join(map(str, vals)), caption=f"C_0, …, C_{last}"), primary=True)
        res.add(T("Formule"), item(latex=r"C_n = \frac{1}{n + 1}\binom{2n}{n},\quad C_{n+1} = \sum_{k=0}^{n} C_k\, C_{n-k}",
                                   text="C_n = C(2n, n)/(n + 1), C_(n+1) = Σ C_k C_(n−k)"))
        return True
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
    m = (re.match(r"^(?:les?\s+)?nombres?\s+de\s+stirling\s+(?:de\s+(premi[eè]re|seconde|deuxi[eè]me)\s+(?:esp[eè]ce|sorte)\s+)?"
                  r"(?:s\s*)?\(\s*(\d+)\s*[,;]\s*(\d+)\s*\)(?:\s+de\s+(premi[eè]re|seconde|deuxi[eè]me)\s+(?:esp[eè]ce|sorte))?$", low)
         or re.match(r"^(?:the\s+)?stirling\s+numbers?\s+(?:of\s+the\s+(first|second)\s+kind\s+)?(?:s\s*)?\(\s*(\d+)\s*[,;]\s*(\d+)\s*\)"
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


# ================================================================== digits, properties of a number, bits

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


def _bit_operations(q, low, res):
    # bitwise operations: « 0b1011 xor 0b0110 », « 12 and 5 », « 12 ou exclusif 5 »
    ops = [(r"xor|ou\s+exclusif|⊕", "xor", "⊕"), (r"nand", "nand", "NAND"), (r"nor", "nor", "NOR"),
           (r"and|et\s+(?:bit\s+[aà]\s+bit|logique)|&", "and", "∧"), (r"or|ou\s+(?:bit\s+[aà]\s+bit|logique)|\|", "or", "∨"),
           (r"<<|shl|d[eé]calage\s+[aà]\s+gauche\s+de", "shl", "≪"), (r">>|shr|d[eé]calage\s+[aà]\s+droite\s+de", "shr", "≫")]
    tok = r"(0b[01]+|0x[0-9a-f]+|0o[0-7]+|\d+)"
    # shifts in words: « décalage à gauche de 5 de 3 bits », « décaler 5 de 3 bits vers la droite », "5 left shift 3", "shift 5 left by 3"
    sh = (re.match(rf"^(?:le\s+)?d[eé]calage\s+(?:binaire\s+)?[aà]\s+(gauche|droite)\s+(?:de\s+)?{tok}\s+(?:de|par)\s+{tok}(?:\s+bits?)?$", low)
          or re.match(rf"^d[eé]caler\s+{tok}\s+de\s+{tok}\s+bits?\s+(?:vers\s+la\s+|[aà]\s+)(gauche|droite)$", low)
          or re.match(rf"^{tok}\s+d[eé]cal[eé]\s+de\s+{tok}\s+bits?\s+(?:vers\s+la\s+|[aà]\s+)(gauche|droite)$", low)
          or re.match(rf"^{tok}\s+(left|right)\s+shift(?:ed)?\s+(?:by\s+)?{tok}(?:\s+bits?)?$", low)
          or re.match(rf"^{tok}\s+shifted\s+(left|right)\s+by\s+{tok}(?:\s+bits?)?$", low)
          or re.match(rf"^(?:bit\s+)?shift\s+{tok}\s+(left|right)\s+by\s+{tok}(?:\s+bits?)?$", low)
          or re.match(rf"^(left|right)\s+shift\s+(?:of\s+)?{tok}\s+by\s+{tok}(?:\s+bits?)?$", low))
    if sh:
        g = sh.groups()
        word = next(x for x in g if x in ("gauche", "droite", "left", "right"))
        nums = [x for x in g if x not in ("gauche", "droite", "left", "right")]
        low = f"{nums[0]} {'<<' if word in ('gauche', 'left') else '>>'} {nums[1]}"
        q = low
    for pat, op, sym in ops:
        m = re.match(rf"^{tok}\s*(?:{pat})\s*{tok}(?:\s+(?:bit\s+[aà]\s+bit|bitwise|en\s+binaire|in\s+binary))?$", low)
        if not m:
            continue
        a, b = _int_token(m.group(1)), _int_token(m.group(2))
        if op in ("and", "or") and not re.search(r"0b|0x|bit|binaire|binary|&|\|", low) and not re.search(r"\d\s+(?:AND|OR)\s+\d", q):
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
