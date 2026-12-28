"""Everyday questions: percentages, rounding, Roman numerals, angle and number conversions, interest and loans, clock
time, sharing, greetings, and phrasings handed to other handlers.
"""

from __future__ import annotations

import math
import re

import sympy as sp
from sympy import S, Symbol

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, strip_accents
from ..units import split_conversion, find_constant, unit_label, unit_text
from .common import (colon, _decimal, examples_hint, _function_text, HANDLERS, item, note, num_str, parse_display,
                     _roman_parts, _sci, sci, _set_text, tex, txt)
from .generic import number_pods, _repeating_decimal, _set_items
from .arithmetic import handle_integer_functions
from .geometry import _NUM_RE, _NUMS3, _QUANTITY_LABELS, _SHAPE_ORDER, _SHAPES, _SYMBOL_OF
from .physics import handle_units, _interp_parts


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
    ("up", rf"^(?:an?\s+)?{_P}\s+(?:increase|rise|raise|more)\s+(?:on|of|over|than|from)\s+{_X}$"),
    ("up", rf"^{_X}\s*(?:\+|plus)\s*{_P}$"),
    # decreases
    ("down", rf"^(?:une\s+)?(?:diminution|baisse|r[eé]duction|remise|rabais|ristourne|d[eé]marque|soldes?)\s+de\s+{_P}\s+"
             rf"(?:de|sur|à|a)\s+{_X}$"),
    ("down", rf"^{_X}\s+(?:diminu[eé]e?s?|r[eé]duite?s?|baiss[eé]e?s?|sold[eé]e?s?|remis[eé]e?s?)\s+de\s+{_P}$"),
    ("down", rf"^(?:diminue[rz]?|r[eé]duire|baisse[rz]?|decrease|reduce)\s+{_X}\s+(?:de|by)\s+{_P}$"),
    ("down", rf"^{_X}\s+(?:decreased|reduced|discounted)\s+by\s+{_P}$"),
    ("down", rf"^(?:an?\s+)?{_P}\s+(?:off|discount\s+(?:on|from)|(?:decrease|reduction|drop)\s+(?:on|of|from)|less\s+than)\s+{_X}$"),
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

# « 40 est 20 % de combien », "40 is 20% of what": the whole from a part and its percentage
_BASE = [
    rf"^{_X}\s+(?:est|repr[eé]sente|fait|font|correspond\s+[àa]|vaut|valent)\s+{_P}\s+(?:de|d')\s*(?:combien|quel\s+(?:nombre|montant|total|prix)|"
    rf"quoi)\s*\??$",
    rf"^{_P}\s+de\s+(?:combien|quel\s+(?:nombre|montant))\s+(?:font|fait|égalent|égale|valent|vaut|donnent|donne)\s+{_X}\s*\??$",
    rf"^{_X}\s+(?:is|are|equals?|represents?)\s+{_P}\s+of\s+(?:what|which\s+number|what\s+(?:number|amount|total))\s*\??$",
    rf"^{_P}\s+of\s+what\s+(?:number\s+|amount\s+)?(?:is|equals|gives)\s+{_X}\s*\??$",
]
# « 7/8 en pourcentage », "0.35 as a percentage"
_AS_PERCENT = (r"^(?:convertir\s+|convert\s+|[eé]crire\s+|write\s+|exprimer\s+|express\s+)?(?P<n>-?\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?)\s+"
               r"(?:en\s+(?:pourcentage|%|pour\s*cent)|as\s+an?\s+percent(?:age)?|in(?:to)?\s+(?:a\s+)?percent(?:age)?|"
               r"to\s+(?:a\s+)?percent(?:age)?)\s*\??$")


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
    for pat in _BASE:
        m = re.match(pat, q, re.I)
        if m:
            p, x = _amount(m.group("p")), _amount(m.group("x"))
            if p is None or x is None or p == 0:
                return False
            whole = x / (p / 100)
            ps, xs = _pct_num(p), _money(x)
            exact, s = _decimal(whole)
            res.interpretation(rf"{ps}\,\% \times x = {xs}", f"{ps} % × x = {xs}")
            res.add(T("Valeur totale (100 %)"), item(latex=rf"x = \frac{{{xs}}}{{{_pct_num(p / 100)}}} " + ("=" if exact else r"\approx") + f" {s}",
                                                    text=f"x = {xs} / {_pct_num(p / 100)} " + ("=" if exact else "≈") + f" {s}"), primary=True)
            res.add(T("Vérification"), item(latex=rf"{ps}\,\% \times {s} = {xs}", text=f"{ps} % × {s} = {xs}"))
            return True
    m = re.match(_AS_PERCENT, q, re.I)
    if m:
        n = m.group("n").replace(" ", "")
        num, _, den = n.partition("/")
        if den and float(den) == 0:
            return False
        v = sp.nsimplify(num) / (sp.nsimplify(den) if den else 1)
        pct = v * 100
        exact, s = _decimal(pct)
        shown = (rf"\frac{{{num}}}{{{den}}}" if den else num)
        res.interpretation(rf"{shown} \times 100", f"{n} × 100")
        res.add(T("Pourcentage"), item(latex=rf"{shown} \times 100 " + ("=" if exact else r"\approx") + rf" {s}\,\%",
                                       text=f"{n} × 100 " + ("=" if exact else "≈") + f" {s} %"), primary=True)
        if den:
            res.add(T("Écriture décimale"), item(latex=rf"{shown} " + ("=" if _decimal(v)[0] else r"\approx") + f" {_decimal(v)[1]}",
                                                text=f"{n} " + ("=" if _decimal(v)[0] else "≈") + f" {_decimal(v)[1]}"))
        else:
            res.add(T("Fraction"), item(v))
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


_ROMAN_OK = re.compile(r"^M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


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
    # « combien de radians dans 180 degrés », « radian en degrés 1 »: put the amount first
    m = re.match(rf"^(?:combien\s+(?:de\s+|d['’]\s*)|how\s+many\s+)(?P<dst>{_DEG_WORD}|{_RAD_WORD})\s+(?:dans|en|in|pour|for)\s+"
                 rf"(?:(?:un|une|an|a|one)\s+(?=(?:{_DEG_WORD}|{_RAD_WORD})$))?(?P<v>[^a-zA-Z°]*?)\s*(?P<src>{_DEG_WORD}|{_RAD_WORD})\s*\??$",
                 q, re.I) or \
        re.match(rf"^(?P<src>{_DEG_WORD}|{_RAD_WORD})\s+(?:en|to|in|into)\s+(?P<dst>{_DEG_WORD}|{_RAD_WORD})\s+(?P<v>-?\d+(?:[.,]\d+)?)$",
                 q, re.I)
    if m:
        return handle_angle_conversion(f"{m.group('v').strip() or '1'} {m.group('src')} en {m.group('dst')}", res)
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


def _fmt_money(v, latex=False, cents=True):
    """1234567.891 -> « 1 234 567,89 » (French) or « 1,234,567.89 »; LaTeX-safe separators with latex=True;
    « 1 234 568 » with cents=False."""
    v = float(v)
    whole, frac = f"{abs(v):.2f}".split(".") if cents else (f"{abs(v):.0f}", "")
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
    return ("-" if v < 0 else "") + sep.join(groups) + (dec + frac if cents else "")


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
    if re.search(r"valeur\s+actuelle|present\s+value|\bvan\b|\bnpv\b", q, re.I):
        return False                    # handle_present_value
    if not re.search(r"int[eé]r[eê]ts?\s+(?:compos[eé]s|simples?|continus)|compound\s+interest|simple\s+interest|placement|plac[eé]s?|"
                     r"compounding|compounded|capitalisation\s+continue|"
                     r"[eé]pargne|valeur\s+(?:acquise|future)|future\s+value|capital\s+(?:final|acquis)|invest(?:ed|ment|ir)?|"
                     r"capitalis", q, re.I):
        return False
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    if rate and years and not simple and _PERIODIC.search(q):
        # « épargne de 1000 € par mois pendant 3 ans à 4 % »: regular deposits, not a lump sum
        return _annuity_future_value(q, rate, years, res)
    amt = re.search(r"(?:^|\s|de\s+|of\s+|on\s+)(?P<a>[$€£]?\s*\d[\d\s,.]*?(?:\s*[kKM])?)\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?"
                    r"(?=\s+(?:(?:à|a|at|au|plac[eé]s?|invested|pendant|sur|for|over|with|avec)\b|,)|\s*$)", q, re.I)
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
    # remaining balance after k years / months / payments: « capital restant dû après 5 ans sur un prêt de … »
    after = re.search(r"\b(?:apr[eè]s|after|au\s+bout\s+de)\s+(\d+)\s*(ans?|ann[eé]es?|years?|mois|months?|mensualit[eé]s|"
                      r"(?:monthly\s+)?payments|[eé]ch[eé]ances)\b", q, re.I)
    want_balance = after is not None and re.search(r"restant|remaining|outstanding|solde|balance|reste\s+[aà]\s+(?:payer|rembourser)|"
                                                    r"still\s+owe|left\s+to\s+pay", q, re.I)
    k_after = None
    if want_balance:
        k_after = int(after.group(1)) * (12 if re.match(r"an|ann|year", after.group(2), re.I) else 1)
        q = q[:after.start()] + " " + q[after.end():]
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    amt = re.search(r"(?P<a>[$€£]?\s*\d[\d\s,.]*?(?:\s*[kKM])?)\s*(?:€|\$|£|euros?|dollars?|EUR|USD|CAD)?"
                    r"(?=\s+(?:(?:à|a|at|au|loan|mortgage|sur|over|for|pendant)\b|,|\d+\s*(?:ans?|years?|mois|months?)\b)|\s*$)", q, re.I)
    if not (rate and years and amt):
        return False
    P = _money_amount(amt.group("a"))
    if P is None or P <= 0:
        return False
    r = sp.Rational(rate.group("rate").replace(",", ".")) / 100
    t = _years(years)
    # « annuité d'un prêt », "yearly payment": one payment a year (the default is monthly)
    yearly = bool(re.search(r"annuit[eé]s?|(?:remboursements?|[eé]ch[eé]ances?|paiements?|versements?)\s+annuel(?:le)?s?|"
                            r"(?:yearly|annual)\s+(?:payments?|installments?|instalments?|repayments?)|payable\s+(?:annually|yearly)", q, re.I)) \
        and not re.search(r"mensu|monthly|par\s+mois|per\s+month", q, re.I) and k_after is None
    if yearly:
        return _yearly_loan(P, r, t, res)
    n = int(round(float(t * 12)))
    if not 1 <= n <= 1200:
        raise ParseError(T("Durée non prise en charge."))
    i = r / 12
    M = P / n if i == 0 else P * i / (1 - (1 + i) ** (-n))
    total = M * n
    res.interpretation(rf"P = {_fmt_money(P, True)},\ r = {float(r) * 100:g}\,\%,\ n = {n}" + T(r"\ \text{mois}"),
                       f"P = {_fmt_money(P)}, r = {float(r) * 100:g} %, n = {n}")
    if k_after is not None:
        if not 0 < k_after < n:
            raise ParseError(T("La date demandée doit tomber pendant la durée du prêt."))
        g = (1 + i) ** k_after
        B = P * g - (M * (g - 1) / i if i else M * k_after)
        res.add(T("Capital restant dû après %(k)s mensualités", k=k_after),
                [item(latex=rf"B_{{{k_after}}} = P (1 + i)^{{{k_after}}} - M\,\frac{{(1 + i)^{{{k_after}}} - 1}}{{i}} \approx {_fmt_money(B, True)}",
                      text=f"B_{k_after} = P (1 + i)^{k_after} − M ((1 + i)^{k_after} − 1)/i ≈ {_fmt_money(B)}"),
                 item(latex=rf"\approx {_fmt_money(P - B, True)}", text=f"≈ {_fmt_money(P - B)}", caption=T("capital déjà remboursé")),
                 item(latex=rf"\approx {_fmt_money(M * k_after - (P - B), True)}", text=f"≈ {_fmt_money(M * k_after - (P - B))}",
                      caption=T("intérêts déjà payés"))], primary=True)
    res.add(T("Mensualité"), item(latex=rf"M \approx {_fmt_money(M, True)}", text=f"M ≈ {_fmt_money(M)}"), primary=k_after is None)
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

    def schedule(cents):
        lines = [T(r"\text{année} & \text{intérêts} & \text{capital} & \text{restant dû}") + r" \\ \hline"]
        for k_, (y, a_, b_, c_) in enumerate(shown):
            if len(rows) > 12 and k_ == 5:
                lines.append(r"\vdots & \vdots & \vdots & \vdots \\")
            lines.append(rf"{y} & {_fmt_money(a_, True, cents)} & {_fmt_money(b_, True, cents)} & {_fmt_money(c_, True, cents)} \\")
        return r"\begin{array}{r|r|r|r}" + " ".join(lines) + r"\end{array}"

    table = item(latex=schedule(True), text=pick(" ; ", "; ").join(f"{y}{colon()}{_fmt_money(c_)}" for y, _, _, c_ in rows[:12]))
    table["narrow"] = schedule(False)       # narrow screens: rounded to whole units
    res.add(T("Tableau d'amortissement"), table)
    import numpy as np
    res.add(T("Capital restant dû"), plotting.arrays_line_plot(T("année"), np.arange(0, years_n + 1, dtype=float),
                                                              [(T("capital restant dû"), np.array(balances))]))
    return True


def _yearly_loan(P, r, t, res):
    """Constant yearly payments (annuités constantes)."""
    n = int(round(float(t)))
    if not 1 <= n <= 100 or abs(float(t) - n) > 1e-9:
        raise ParseError(T("Annuités : donnez une durée en années entières (1 à 100 ans)."))
    A = P / n if r == 0 else P * r / (1 - (1 + r) ** (-n))
    total = A * n
    res.interpretation(rf"P = {_fmt_money(P, True)},\ r = {float(r) * 100:g}\,\%,\ n = {n}" + T(r"\ \text{ans}"),
                       f"P = {_fmt_money(P)}, r = {float(r) * 100:g} %, n = {n} " + T("ans"))
    res.add(T("Annuité"), item(latex=rf"A = P\,\frac{{r}}{{1 - (1 + r)^{{-n}}}} \approx {_fmt_money(A, True)}",
                               text=f"A = P r / (1 − (1 + r)^−n) ≈ {_fmt_money(A)}"), primary=True)
    res.add(T("Coût total"), [item(latex=rf"{T(r'\text{total remboursé}')} \approx {_fmt_money(total, True)}",
                                   text=f"{T('total remboursé')} ≈ {_fmt_money(total)}"),
                              item(latex=rf"{T(r'\text{intérêts}')} \approx {_fmt_money(total - P, True)}",
                                   text=f"{T('intérêts')} ≈ {_fmt_money(total - P)}")])
    bal, rows = float(P), []
    for y in range(1, n + 1):
        it = bal * float(r)
        bal -= float(A) - it
        rows.append(f"{y}{colon()}{_fmt_money(max(bal, 0.0))}")
    res.add(T("Capital restant dû"), note(pick(" ; ", "; ").join(rows[:12]) + (" …" if n > 12 else "")))
    res.add(T("Remarque"), note(T("Une échéance par an ; pour des mensualités, écrivez « mensualité ».")))
    return True


_PERIODIC = re.compile(r"(?P<a>\d[\d\s,.]*?)\s*(?:€|\$|£|euros?|dollars?)?\s+(?:par|per|a|each|every|chaque)\s+"
                       r"(?P<p>an|ann[eé]e|year|mois|month|trimestre|quarter)\b", re.I)
_INITIAL = re.compile(r"(?:investissement|mise|co[uû]t|d[eé]pense)\s+initiale?\s+(?:de\s+)?(?P<i>\d[\d\s,.]*?)\s*(?:€|\$|£|euros?|dollars?)?(?=\s|,|$)|"
                      r"initial\s+(?:investment|outlay|cost)\s+(?:of\s+)?[$€£]?\s*(?P<j>\d[\d,.]*)", re.I)


def _annuity_present_value(q, rate, years, res):
    """« valeur actuelle de 1000 € par an pendant 5 ans à 8 % », "net present value 1000 per year 5 years 8%": constant payments at the end
    of each period; an initial investment, when given, is subtracted (net present value)."""
    m = _PERIODIC.search(q)
    if not m:
        return False
    a = _money_amount(m.group("a"))
    if a is None or a <= 0:
        return False
    k = {"an": 1, "annee": 1, "année": 1, "year": 1, "mois": 12, "month": 12, "trimestre": 4, "quarter": 4}[m.group("p").lower()]
    r_year = float(rate.group("rate").replace(",", ".")) / 100
    i = r_year / k
    n = int(round(float(_years(years)) * k))
    if n < 1 or n > 1200:
        raise ParseError(T("Durée de 1 à 100 ans."))
    pv = float(a) * n if i == 0 else float(a) * (1 - (1 + i) ** -n) / i
    mi = _INITIAL.search(q)
    I0 = float(_money_amount(mi.group("i") or mi.group("j"))) if mi else None
    cur = _cur(q)
    res.interpretation(rf"a = {_money_t(a, cur, True)},\ n = {n},\ r = {r_year * 100:g}\,\%\ / \text{{{T('an')}}}"
                       + (rf",\ I_0 = {_money_t(I0, cur, True)}" if I0 else ""),
                       f"a = {_money_t(a, cur)}, n = {n}, r = {r_year * 100:g} % / {T('an')}" + (f", I0 = {_money_t(I0, cur)}" if I0 else ""))
    i_tex = f"{i:.6g}"
    pv_item = item(latex=rf"V_0 = a\,\frac{{1 - (1 + i)^{{-n}}}}{{i}} = {_fmt_money(a, True)} \times \frac{{1 - {1 + i:.6g}^{{-{n}}}}}{{{i_tex}}} \approx {_money_t(pv, cur, True)}",
                   text=f"V0 = a (1 − (1 + i)^−n) / i = {_fmt_money(a)} × (1 − {1 + i:.6g}^−{n}) / {i_tex} ≈ {_money_t(pv, cur)}",
                   caption=T("versements constants en fin de période"))
    if I0:
        npv = pv - I0
        res.add(T("Valeur actuelle nette"), item(latex=rf"\text{{{T('VAN')}}} = V_0 - I_0 \approx {_money_t(npv, cur, True)}", text=f"{T('VAN')} = V0 − I0 ≈ {_money_t(npv, cur)}"),
                primary=True)
        res.add(T("Valeur actuelle des versements"), pv_item)
        res.add(T("Conclusion"), note(T("VAN > 0 : le projet rapporte plus que le taux d'actualisation.") if npv > 0
                                      else T("VAN < 0 : le projet rapporte moins que le taux d'actualisation.")))
    else:
        res.add(T("Valeur actuelle des versements"), pv_item, primary=True)
        res.add(T("Total versé"), item(latex=_money_t(float(a) * n, cur, True), text=_money_t(float(a) * n, cur),
                                      caption=T("sans actualisation")))
        if re.search(r"\bnette?\b|\bnet\b|\bvan\b|\bnpv\b", q, re.I):
            res.add(T("Remarque"), note(T("Sans investissement initial, la VAN est la valeur actuelle des versements ; ajoutez « investissement initial 3000 € » pour la déduire.")))
    return True


def _annuity_future_value(q, rate, years, res):
    """« épargne de 1000 € par mois pendant 3 ans à 4 % », "future value of 100 per month for 20 years at 7%": a deposit at the end of
    each period, interest compounded at the same frequency (r / k per period)."""
    m = _PERIODIC.search(q)
    a = _money_amount(m.group("a"))
    if a is None or a <= 0:
        return False
    k = {"an": 1, "annee": 1, "année": 1, "year": 1, "mois": 12, "month": 12, "trimestre": 4, "quarter": 4}[m.group("p").lower()]
    r_year = float(rate.group("rate").replace(",", ".")) / 100
    i = r_year / k
    n = int(round(float(_years(years)) * k))
    if n < 1 or n > 1200:
        raise ParseError(T("Durée de 1 à 100 ans."))
    fv = float(a) * n if i == 0 else float(a) * ((1 + i) ** n - 1) / i
    paid = float(a) * n
    cur = _cur(q)
    res.interpretation(rf"a = {_money_t(a, cur, True)},\ n = {n},\ r = {r_year * 100:g}\,\%\ / \text{{{T('an')}}}",
                       f"a = {_money_t(a, cur)}, n = {n}, r = {r_year * 100:g} % / {T('an')}")
    res.add(T("Valeur acquise"), item(latex=rf"V_n = a\,\frac{{(1 + i)^n - 1}}{{i}} = {_fmt_money(a, True)} \times \frac{{{1 + i:.6g}^{{{n}}} - 1}}{{{i:.6g}}} \approx {_money_t(fv, cur, True)}",
                                      text=f"Vn = a ((1 + i)^n − 1) / i = {_fmt_money(a)} × ({1 + i:.6g}^{n} − 1) / {i:.6g} ≈ {_money_t(fv, cur)}",
                                      caption=T("versements constants en fin de période")), primary=True)
    res.add(T("Total versé"), item(latex=_money_t(paid, cur, True), text=_money_t(paid, cur)))
    res.add(T("Intérêts gagnés"), item(latex=_money_t(fv - paid, cur, True), text=_money_t(fv - paid, cur)))
    res.add(T("Remarque"), note(T("Taux annuel divisé par le nombre de versements par an (%(k)s), intérêts capitalisés à chaque versement.", k=k)))
    return True


def handle_present_value(q, res):
    npv_word = re.search(r"\bvan\b|\bnpv\b", q, re.I)
    if not (re.search(r"valeur\s+actuelle|valeur\s+actualis[eé]e|present\s+value|discounted\s+value|actualis", q, re.I) or npv_word):
        return False
    rate = re.search(_RATE, q, re.I)
    years = re.search(_YEARS, q, re.I)
    if rate and years and _annuity_present_value(q, rate, years, res):
        return True
    if npv_word and not re.search(r"valeur\s+actuelle|present\s+value|actualis", q, re.I):
        return False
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


# ================================================================== everyday phrasings, BMI, clock time, sharing

_CLOCK = r"(\d{1,2})\s*(?:h|:|heures?)\s*(\d{2})?(?:\s*(?:min(?:utes?)?)?)?"
_DUR = r"(?:(\d+)\s*(?:h|heures?|hours?|hrs?)\s*(?:(\d+)\s*(?:min(?:utes?)?)?)?|(\d+)\s*(?:min(?:utes?)?|minutes?))"
_CLOCK_EN = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"


def _dur_minutes(m, i):
    h, mi, only = m.group(i), m.group(i + 1), m.group(i + 2)
    if only:
        return int(only)
    return int(h or 0) * 60 + int(mi or 0)


def handle_everyday_phrasings(q, res):
    from .sciences_everyday import handle_sciences_everyday     # round 26: science and everyday wordings
    if handle_sciences_everyday(q, res):
        return True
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
        ma = re.search(r"(\d+(?:\.\d+)?)\s*(?:ans|years?(?:\s+old)?|yo\b|y/o)", rest)
        child = re.search(r"\b(?:enfants?|child(?:ren)?|kids?|ado(?:lescent)?e?s?|teen(?:ager)?s?|b[ée]b[ée]s?|toddler|gar[cç]on|fille|boy|girl)\b", low)
        notes = [note(T("Indicateur pour les adultes : il ne distingue pas la masse musculaire de la masse grasse."))]
        if child or (ma and float(ma.group(1)) < 18):
            notes.append(note(T("Enfant ou adolescent (2 à 18 ans) : l'IMC se lit sur les courbes de corpulence par âge et par sexe "
                                "(percentiles de l'OMS ou du carnet de santé) ; les seuils adultes 18,5, 25 et 30 ne s'appliquent pas.")))
        res.add(T("Remarque"), notes)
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


# ================================================================== phrasings routed to existing tools, small additions

_FR_UNITS = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
             "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
             "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
             "septante": 70, "huitante": 80, "octante": 80, "nonante": 90}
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


def handle_rephrasings(q, res):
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
        return _dispatch(f"{_function_text(m.group('f'))} {rel} 0", res, handle_rephrasings)
    # numbers in words: « cent vingt-trois plus quarante-cinq »
    expr = _words_expression(q)
    if expr:
        return _dispatch(expr, res, handle_rephrasings)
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
        return _dispatch(f"{m.group('head')}{m.group('list')}, {m.group('last')}", res, handle_rephrasings, fall_through=True)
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


_PERIODS = {"jour": 365, "journalier": 365, "quotidien": 365, "day": 365, "daily": 365,
            "semaine": 52, "hebdomadaire": 52, "week": 52, "weekly": 52,
            "mois": 12, "mensuel": 12, "month": 12, "monthly": 12,
            "trimestre": 4, "trimestriel": 4, "quarter": 4, "quarterly": 4,
            "an": 1, "annee": 1, "année": 1, "annuel": 1, "year": 1, "yearly": 1, "annual": 1, "annually": 1}
_PERIOD_FR = r"jour|semaine|mois|trimestre|an|ann[ée]e"
_PERIOD_EN = r"day|week|month|quarter|year"


def _periodic_amount(low, res):
    """« salaire 3000 € par mois en annuel », "50 per week per year": an amount per period converted to another period."""
    m = (re.match(r"^(?:(?:un\s+|le\s+|mon\s+)?(?P<w>salaire|revenu|loyer|budget|abonnement|d[ée]pense|co[uû]t|gain|[ée]pargne)s?\s+"
                  r"(?:de\s+)?)?(?P<x>\d[\d\s]*(?:[.,]\d+)?)\s*(?P<c>€|euros?|\$|dollars?)?\s*(?:par|/|chaque)\s*(?P<a>" + _PERIOD_FR + r")"
                  r"\s*,?\s+(?:en|par|sur\s+(?:un|une)|combien\s+par|converti\s+en|soit\s+combien\s+par)\s+"
                  r"(?P<b>annuel|mensuel|hebdomadaire|journalier|quotidien|trimestriel|" + _PERIOD_FR + r")\s*\??$", low)
         or re.match(r"^(?:(?:a\s+|my\s+)?(?P<w>salary|income|rent|budget|subscription|cost|spending|wage|savings?)\s+(?:of\s+)?)?"
                     r"(?P<c>[$€£])?\s*(?P<x>\d[\d,]*(?:\.\d+)?)\s*(?:€|euros?|dollars?)?\s*(?:per|a|/|each|every)\s*(?P<a>" + _PERIOD_EN + r")"
                     r"\s*,?\s+(?:in|per|to|into|as|a|over\s+a|how\s+much\s+(?:per|a))\s+"
                     r"(?P<b>yearly|annual|annually|monthly|weekly|daily|quarterly|" + _PERIOD_EN + r")(?:\s+terms)?\s*\??$", low))
    if not m:
        return False
    x = _amount(m.group("x"))
    a, b = m.group("a"), m.group("b")
    fa, fb = _PERIODS.get(a), _PERIODS.get(b)
    if x is None or not fa or not fb or fa == fb:
        return False
    cur = m.group("c") or ""
    cur = "€" if cur.startswith("eur") else "$" if cur.startswith("dollar") else cur

    def amt(v, latex=False):
        v = sp.nsimplify(v)
        out = _fmt_money(v, latex=latex, cents=not v.is_integer)
        return out + ((r"\ \text{" + cur.replace("$", r"\$") + "}" if latex else " " + cur) if cur else "")

    names = {365: (T("par jour"), "jour"), 52: (T("par semaine"), "semaine"), 12: (T("par mois"), "mois"), 4: (T("par trimestre"), "trimestre"),
             1: (T("par an"), "an")}
    val = x * fa / fb
    op = (rf"\times {fa // fb}" if fa % fb == 0 else rf"\div {fb // fa}" if fb % fa == 0 else rf"\times \frac{{{fa}}}{{{fb}}}")
    op_t = (f"× {fa // fb}" if fa % fb == 0 else f"÷ {fb // fa}" if fb % fa == 0 else f"× {fa}/{fb}")
    res.interpretation(rf"{amt(x, True)}\ \text{{{names[fa][0]}}} \to \text{{{names[fb][0]}}}", f"{amt(x)} {names[fa][0]} → {names[fb][0]}")
    res.add(T("Montant %(p)s", p=names[fb][0]), item(latex=rf"{amt(x, True)} {op} " + ("=" if (val * 100).is_integer else r"\approx") + f" {amt(val, True)}",
                                                     text=f"{amt(x)} {op_t} " + ("=" if (val * 100).is_integer else "≈") + f" {amt(val)}"),
            primary=True)
    rows = [item(latex=rf"\text{{{names[f][0]}}}\colon\ {amt(x * fa / f, True)}", text=f"{names[f][0]}{colon()}{amt(x * fa / f)}")
            for f in (365, 52, 12, 1)]
    res.add(T("Tous les rythmes"), rows)
    notes = [note(T("1 an = 12 mois = 52 semaines (52,14 exactement, soit 365/7) = 365 jours."))]
    if 52 in (fa, fb):
        exact_week = x * fa / fb * (sp.Rational(365, 7 * 52) if fa == 52 else sp.Rational(52 * 7, 365))
        notes.append(note(T("Avec 365/7 semaines par an : %(v)s.", v=amt(exact_week))))
    if m.group("w") and re.match(r"salaire|revenu|salary|income|wage", m.group("w")):
        notes.append(note(T("Brut ou net selon le montant saisi ; un 13e mois ou des primes s'ajoutent.")))
    res.add(T("Remarque"), notes)
    return True


def handle_everyday_extras(q, res):
    low = q.lower().replace("’", "'")
    if _periodic_amount(low, res):
        return True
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
        # « remise de 15 % puis 10 % sur 200 € »: a base amount (the one number not followed by %) gives the final value
        bases = list(re.finditer(r"(?<![\d.,])(\d+(?:[.,]\d+)?)(?![\d.,]*\s*%)", low))
        base = sp.nsimplify(bases[0].group(1).replace(",", ".")) if len(bases) == 1 else None
        res.interpretation(r" \times ".join(_pct_num(f) for f, _ in factors), " × ".join(_pct_num(f) for f, _ in factors))
        if base is not None:
            final = base * mult
            res.add(T("Valeur finale"), item(latex=rf"{_pct_num(base)} \times {_pct_num(mult)} = {_money(final)}",
                                             text=f"{_pct_num(base)} × {_pct_num(mult)} = {_money(final)}"), primary=True)
        res.add(T("Variation globale"), item(latex=rf"{'+' if change > 0 else ''}{_pct_num(change)}\,\%", text=f"{'+' if change > 0 else ''}{_pct_num(change)} %"),
                primary=base is None)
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


# ================================================================== fractions of a quantity, questions out of scope, more everyday questions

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


# ================================================================== kitchen measures and fuel economy

# grams per millilitre (average, spooned and levelled): cooking measures are volumes
_KITCHEN_DENSITY = {
    "farine": 0.53, "flour": 0.53, "sucre en poudre": 0.85, "sucre glace": 0.5, "powdered sugar": 0.5, "icing sugar": 0.5,
    "sucre roux": 0.93, "brown sugar": 0.93, "sucre": 0.85, "sugar": 0.85, "beurre": 0.96, "butter": 0.96, "eau": 1.0, "water": 1.0,
    "lait": 1.03, "milk": 1.03, "huile": 0.92, "oil": 0.92, "miel": 1.42, "honey": 1.42, "riz": 0.78, "rice": 0.78,
    "sel": 1.2, "salt": 1.2, "cacao": 0.42, "cocoa": 0.42, "flocons d'avoine": 0.38, "oats": 0.38, "rolled oats": 0.38,
    "crème": 1.0, "cream": 1.0, "amandes en poudre": 0.42, "almond flour": 0.42,
}
_KITCHEN_VOLUME = {   # millilitres
    "tasse": (250, "tasse"), "tasses": (250, "tasse"), "cup": (236.5882365, "cup"), "cups": (236.5882365, "cup"),
    "cuillère à soupe": (15, "c. à soupe"), "cuillères à soupe": (15, "c. à soupe"), "cuillere a soupe": (15, "c. à soupe"),
    "cuillère à café": (5, "c. à café"), "cuillères à café": (5, "c. à café"), "cuillere a cafe": (5, "c. à café"),
    "tablespoon": (14.78676478125, "tbsp"), "tablespoons": (14.78676478125, "tbsp"), "tbsp": (14.78676478125, "tbsp"),
    "teaspoon": (4.92892159375, "tsp"), "teaspoons": (4.92892159375, "tsp"), "tsp": (4.92892159375, "tsp"),
}
_KITCHEN_COUNT = {"une": 1, "un": 1, "a": 1, "an": 1, "one": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "demi": 0.5, "half": 0.5}


def handle_everyday_conversions(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    vol = "|".join(sorted((re.escape(k) for k in _KITCHEN_VOLUME), key=len, reverse=True))
    ing = "|".join(sorted((re.escape(k) for k in _KITCHEN_DENSITY), key=len, reverse=True))
    m = (re.match(rf"^(?:combien\s+(?:de\s+)?(?:grammes|g)\s+(?:dans|pour|fait|font|pèse|pèsent)?\s*|(?:poids|masse)\s+(?:d'|de\s+)?)?(?:une?\s+|(\d+(?:\.\d+)?|deux|trois|demi)\s+)?"
                  rf"(?:tasse|tasses|{vol})\s+(?:de\s+|d')({ing})(?:\s+en\s+grammes)?$", low)
         or re.match(rf"^(?:how\s+many\s+grams\s+(?:are\s+)?(?:in|is)\s+|grams\s+(?:in|of)\s+|weight\s+of\s+)?(?:an?\s+|(\d+(?:\.\d+)?|one|two|three|half\s+a)\s+)?"
                     rf"({vol})\s+of\s+({ing})(?:\s+in\s+grams)?$", low))
    if m:
        groups = m.groups()
        count_txt = groups[0]
        if len(groups) == 2:     # French pattern: the measure is in the text
            unit_word = re.search(rf"\b({vol}|tasses?)\b", low).group(1)
            ingredient = groups[1]
        else:
            unit_word, ingredient = groups[1], groups[2]
        count = _KITCHEN_COUNT.get((count_txt or "1").replace("half a", "half"), None) or float(count_txt or 1)
        ml, short = _KITCHEN_VOLUME[unit_word]
        rho = _KITCHEN_DENSITY[ingredient]
        g = count * ml * rho
        res.interpretation(T(r"\text{%(n)s %(u)s de %(i)s}", n=f"{count:g}", u=short, i=ingredient),
                           T("%(n)s %(u)s de %(i)s", n=f"{count:g}", u=short, i=ingredient))
        res.add(T("Masse"), item(latex=rf"\approx {g:.0f}\ \mathrm{{g}}", text=f"≈ {g:.0f} g"), primary=True)
        res.add(T("Calcul"), item(latex=rf"{count:g} \times {ml:g}\ \mathrm{{mL}} \times {rho:g}\ \mathrm{{g/mL}}",
                                  text=f"{count:g} × {ml:g} mL × {rho:g} g/mL"))
        res.add(T("Remarque"), note(T("Valeur moyenne : la masse d'un volume de poudre dépend du tassement. Tasse française = 250 mL, "
                                      "cup américaine ≈ 236,6 mL.")))
        return True
    # fuel economy from a distance and a volume
    m = (re.match(r"^(?:miles\s+per\s+gallon|mpg|fuel\s+(?:economy|consumption))\s*(?:for|with|:)?\s*(\d+(?:\.\d+)?)\s*miles\s*(?:on|with|and|using|,)?\s*(\d+(?:\.\d+)?)\s*gallons?$", low)
         or re.match(r"^(\d+(?:\.\d+)?)\s*miles\s+(?:on|with|using)\s+(\d+(?:\.\d+)?)\s*gallons?(?:\s*,?\s*(?:mpg|miles\s+per\s+gallon|fuel\s+economy))?$", low))
    if m:
        miles, gal = float(m.group(1)), float(m.group(2))
        if gal == 0:
            raise ParseError(T("Le volume ne peut pas être nul."))
        mpg = miles / gal
        l100 = 235.214583 / mpg
        res.interpretation(rf"{miles:g}\ \text{{miles}},\ {gal:g}\ \text{{gallons}}", f"{miles:g} miles, {gal:g} gallons")
        res.add(T("Consommation"), item(latex=rf"{mpg:.4g}\ \text{{mpg}}", text=f"{mpg:.4g} mpg", caption=T("miles par gallon (US)")), primary=True)
        res.add(T("Équivalences"), [item(latex=rf"\approx {l100:.3g}\ \text{{L/100 km}}", text=f"≈ {l100:.3g} L/100 km"),
                                    item(latex=rf"\approx {mpg * 0.425144:.3g}\ \text{{km/L}}", text=f"≈ {mpg * 0.425144:.3g} km/L")])
        return True
    m = (re.match(r"^(?:la\s+)?consommation\s+(?:aux\s+100\s+km\s+|moyenne\s+)?(?:pour|sur)\s+(\d+(?:\.\d+)?)\s*km\s+(?:avec|pour)\s+(\d+(?:\.\d+)?)\s*(?:l|litres?)$", low)
         or re.match(r"^(?:fuel\s+consumption|consumption)\s+(?:for|over)\s+(\d+(?:\.\d+)?)\s*km\s+(?:with|using|on)\s+(\d+(?:\.\d+)?)\s*(?:l|liters?|litres?)$", low))
    if m:
        km, litres = float(m.group(1)), float(m.group(2))
        if km == 0:
            raise ParseError(T("La distance ne peut pas être nulle."))
        l100 = litres / km * 100
        res.interpretation(rf"{km:g}\ \text{{km}},\ {litres:g}\ \text{{L}}", f"{km:g} km, {litres:g} L")
        res.add(T("Consommation"), item(latex=rf"{l100:.4g}\ \text{{L/100 km}}", text=f"{l100:.4g} L/100 km"), primary=True)
        res.add(T("Calcul"), item(latex=rf"\frac{{{litres:g}}}{{{km:g}}} \times 100", text=f"{litres:g} / {km:g} × 100"))
        res.add(T("Équivalences"), item(latex=rf"\approx {235.214583 / l100:.3g}\ \text{{mpg}}", text=f"≈ {235.214583 / l100:.3g} mpg"))
        return True
    return False


# ================================================================== more finance: NPV, IRR, annuities, sinking funds, effective rate, rule of 72,
# depreciation, break-even point, margins, inflation

def _cur(q):
    m = re.search(r"[€$£]|\beuros?\b|\bdollars?\b", q, re.I)
    if not m:
        return ""
    return {"€": " €", "$": " $", "£": " £"}.get(m.group(0), " €" if m.group(0).lower().startswith("euro") else " $")


def _money_t(v, cur, latex=False):
    s = _fmt_money(v, latex)
    if not cur:
        return s
    if cur.strip() == "$" and pick("fr", "en") == "en":
        return ("-" if v < 0 else "") + (r"\$" if latex else "$") + s.lstrip("-")
    return s + (r"\ \text{" + cur.strip().replace("$", r"\$") + "}" if latex else cur)


def _cash_flows(text):
    m = re.search(r"(-?\s*\d+(?:\.\d+)?(?:\s*,\s*-?\s*\d+(?:\.\d+)?){1,40})", text)
    if not m:
        return None
    return [float(v.replace(" ", "")) for v in m.group(1).split(",")]


def _irr(flows):
    def npv(r):
        return sum(c / (1 + r) ** k for k, c in enumerate(flows))
    lo, hi = -0.99, 10.0
    if npv(lo) * npv(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def _declining_depreciation(low, cur, res):
    """« amortissement dégressif 10000 sur 5 ans » (French tax coefficients) and "double declining balance 10000 5 years": a fixed rate on
    the net book value, switching to straight-line on the remaining life when that gives more; full years, no salvage value."""
    fr = re.search(r"amortissement\s+d[eé]gressif\s+(?:d'un\s+bien\s+de\s+|de\s+)?([\d\s.,]+?)\s*(?:€|\$|£|euros?)?\s+(?:sur|en|pendant)\s+(\d+)\s+ans?", low)
    en = re.search(r"(?:(double|150\s*%)\s+)?declining[- ]balance(?:\s+depreciation)?\s+(?:of\s+)?[$€£]?\s*([\d,.]+)\s*(?:€|\$|£|dollars?)?\s*(?:over|for|/|in)?\s*(\d+)\s+years?", low)
    if not (fr or en):
        return False
    if fr:
        C, N = float(_money_amount(fr.group(1))), int(fr.group(2))
        if N < 3:
            raise ParseError(T("L'amortissement dégressif fiscal demande une durée d'au moins 3 ans."))
        coef = 1.25 if N <= 4 else (1.75 if N <= 6 else 2.25)
        why = T("coefficient fiscal %(c)s pour %(n)s ans (1,25 pour 3 ou 4 ans, 1,75 pour 5 ou 6 ans, 2,25 au-delà)", c=f"{coef:g}", n=N)
    else:
        C, N = float(_money_amount(en.group(2))), int(en.group(3))
        coef = 1.5 if en.group(1) and en.group(1).startswith("150") else 2.0
        why = T("%(c)s fois le taux linéaire", c=f"{coef:g}")
    if N < 1 or N > 50 or C <= 0:
        raise ParseError(T("Durée de 1 à 50 ans et valeur résiduelle inférieure au coût."))
    rate = coef / N
    rows, vnc, linear_from = [], C, None
    for k in range(1, N + 1):
        dec, lin = vnc * rate, vnc / (N - k + 1)
        if linear_from is None and lin >= dec:
            linear_from = k
        a = lin if linear_from is not None else dec
        vnc -= a
        rows.append((k, a, C - vnc, max(vnc, 0.0)))
    res.interpretation(rf"C = {_money_t(C, cur, True)},\ n = {N},\ t = \frac{{{coef:g}}}{{{N}}} = {rate * 100:.4g}\,\%",
                       f"C = {_money_t(C, cur)}, n = {N}, t = {coef:g}/{N} = {rate * 100:.4g} %")
    res.add(T("Première annuité"), item(latex=rf"{_money_t(C, '', True)} \times {rate * 100:.4g}\,\% = {_money_t(rows[0][1], cur, True)}",
                                        text=f"{_money_t(C, '')} × {rate * 100:.4g} % = {_money_t(rows[0][1], cur)}", caption=why), primary=True)
    plan = item(latex=r"\begin{array}{c|r|r|r}\text{" + T("année") + r"} & \text{" + T("annuité") + r"} & \text{" + T("cumul") + r"} & \text{"
                + T("valeur nette") + r"} \\ \hline " + r" \\ ".join(rf"{k} & {_money_t(x, '', True)} & {_money_t(c, '', True)} & {_money_t(v, '', True)}" for k, x, c, v in rows) + r"\end{array}",
                text=pick(" ; ", "; ").join(f"{k}{colon()}{_money_t(x, '')}" for k, x, _, _ in rows))
    plan["narrow"] = (r"\begin{array}{c|r|r}\text{" + T("année") + r"} & \text{" + T("annuité") + r"} & \text{" + T("valeur nette") + r"} \\ \hline "
                      + r" \\ ".join(rf"{k} & {_fmt_money(x, True, False)} & {_fmt_money(v, True, False)}" for k, x, _, v in rows) + r"\end{array}")
    res.add(T("Plan d'amortissement"), plan)
    notes = [note(T("Chaque année, annuité = valeur nette × taux ; dès que l'annuité linéaire sur la durée restante est plus forte, on passe au linéaire "
                    "(ici à partir de l'année %(k)s).", k=linear_from) if linear_from else
                  T("Chaque année, annuité = valeur nette × taux ; dès que l'annuité linéaire sur la durée restante est plus forte, on passe au linéaire."))]
    if fr:
        notes.append(note(T("Années entières : en France, la première annuité est calculée au prorata des mois à partir du mois d'acquisition.")))
    res.add(T("Remarques"), notes)
    return True


def handle_finance_more(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    cur = _cur(t)
    rate = re.search(_RATE, t, re.I)
    years = re.search(_YEARS, t, re.I)
    # net present value
    m = (re.match(r"^(?:la\s+)?(?:valeur\s+actuelle\s+nette|van)\s+(?:des\s+flux\s+|de\s+|du\s+projet\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:net\s+present\s+value|npv)\s+(?:of\s+(?:the\s+)?(?:cash\s+flows\s+)?)?(.+)$", low))
    if m and rate and _cash_flows(re.sub(_RATE, "", m.group(1), flags=re.I)):
        flows = _cash_flows(re.sub(_RATE, "", m.group(1), flags=re.I))
        r = float(rate.group("rate").replace(",", ".")) / 100
        terms = [c / (1 + r) ** k for k, c in enumerate(flows)]
        v = sum(terms)
        res.interpretation(rf"\text{{{T('VAN')}}},\ r = {r * 100:g}\,\%,\ \text{{{T('flux')}}} : " + ", ".join(f"{c:g}" for c in flows),
                           f"{T('VAN')}, r = {r * 100:g} %, {T('flux')}{colon()}" + ", ".join(f"{c:g}" for c in flows))
        res.add(T("Valeur actuelle nette"), item(latex=rf"\text{{{T('VAN')}}} \approx {_money_t(v, cur, True)}", text=f"{T('VAN')} ≈ {_money_t(v, cur)}"), primary=True)
        res.add(T("Calcul"), [item(latex=r"\text{" + T("VAN") + r"} = \sum_{k=0}^{" + str(len(flows) - 1) + r"} \frac{F_k}{(1 + r)^k} = "
                                   + " + ".join((rf"\frac{{{c:g}}}{{{1 + r:g}^{{{k}}}}}" if k else f"{c:g}") for k, c in enumerate(flows)).replace("+ -", "- "),
                                   text=f"{T('VAN')} = Σ F_k / (1 + r)^k"),
                              item(latex=" + ".join(f"{x:.2f}" for x in terms).replace("+ -", "- ") + rf" \approx {v:.2f}",
                                   text=" + ".join(f"{x:.2f}" for x in terms).replace("+ -", "− ") + f" ≈ {v:.2f}")])
        res.add(T("Conclusion"), note(T("VAN > 0 : le projet rapporte plus que le taux d'actualisation.") if v > 0
                                                         else T("VAN < 0 : le projet rapporte moins que le taux d'actualisation.")))
        irr = _irr(flows)
        if irr is not None:
            res.add(T("Taux de rendement interne"), item(latex=rf"\text{{TRI}} \approx {irr * 100:.4g}\,\%", text=f"{T('TRI')} ≈ {irr * 100:.4g} %"))
        return True
    # internal rate of return
    m = (re.match(r"^(?:le\s+)?(?:taux\s+de\s+rendement\s+interne|tri)\s+(?:des\s+flux\s+|de\s+|du\s+projet\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:internal\s+rate\s+of\s+return|irr)\s+(?:of\s+(?:the\s+)?(?:cash\s+flows\s+)?)?(.+)$", low))
    if m and _cash_flows(m.group(1)):
        flows = _cash_flows(m.group(1))
        irr = _irr(flows)
        res.interpretation(rf"\text{{{T('TRI')}}},\ \text{{{T('flux')}}} : " + ", ".join(f"{c:g}" for c in flows), f"{T('TRI')}, {T('flux')}{colon()}" + ", ".join(f"{c:g}" for c in flows))
        if irr is None:
            res.add(T("Résultat"), note(T("Pas de taux de rendement interne : la VAN ne change pas de signe.")), primary=True)
            return True
        res.add(T("Taux de rendement interne"), item(latex=rf"\text{{{T('TRI')}}} \approx {irr * 100:.4f}\,\%", text=f"{T('TRI')} ≈ {irr * 100:.4f} %"), primary=True)
        res.add(T("Définition"), item(latex=r"\sum_k \frac{F_k}{(1 + \text{" + T("TRI") + r"})^k} = 0", text=f"Σ F_k / (1 + {T('TRI')})^k = 0",
                                      caption=T("taux qui annule la valeur actuelle nette, trouvé par dichotomie")))
        return True
    per_month = re.search(r"par\s+mois|mensuel|chaque\s+mois|per\s+month|a\s+month|monthly|each\s+month|every\s+month", low) is not None
    per_k = 12 if per_month else (4 if re.search(r"trimestr|quarter", low) else 1)
    # future value of regular payments (annuity)
    m = (re.search(r"(?:valeur\s+(?:future|acquise)|capital\s+(?:final|acquis))\s+(?:de\s+|des\s+|d')?(?:versements?|d[eé]p[oô]ts?|placements?\s+r[eé]guliers?|mensualit[eé]s|annuit[eé]s)\s+(?:r[eé]guliers?\s+)?(?:de\s+)?([\d\s.,]+?)\s*(?:€|\$|£|euros?)?\s+(?:par|chaque)", low)
         or re.search(r"(?:future\s+value|fv)\s+of\s+(?:an?\s+)?(?:annuity|regular\s+(?:payments|deposits)|payments|deposits)\s+(?:of\s+)?[$€£]?\s*([\d,.]+)\s*(?:€|\$|£|dollars?)?\s+(?:per|a|each|every)", low)
         or re.search(r"(?:versements?|d[eé]p[oô]ts?)\s+(?:r[eé]guliers?\s+)?de\s+([\d\s.,]+?)\s*(?:€|\$|£|euros?)?\s+par\s+mois.*(?:valeur\s+(?:future|acquise)|capital\s+final|combien)", low))
    if m and rate and years:
        P = _money_amount(m.group(1))
        r = float(rate.group("rate").replace(",", ".")) / 100 / per_k
        n = int(round(float(_years(years)) * per_k))
        fv = P * n if r == 0 else float(P) * ((1 + r) ** n - 1) / r
        paid = float(P) * n
        res.interpretation(rf"{_money_t(P, cur, True)}\ \times {n},\ r = {float(rate.group('rate').replace(',', '.')):g}\,\%\ / \text{{{T('an')}}}",
                           f"{_money_t(P, cur)} × {n}, r = {float(rate.group('rate').replace(',', '.')):g} % / {T('an')}")
        res.add(T("Valeur acquise"), item(latex=rf"V_n \approx {_money_t(fv, cur, True)}", text=f"Vn ≈ {_money_t(fv, cur)}"), primary=True)
        res.add(T("Formule"), item(latex=rf"V_n = a\,\frac{{(1 + i)^n - 1}}{{i}},\quad i = \frac{{{float(rate.group('rate').replace(',', '.')):g}\,\%}}{{{per_k}}},\ n = {n}",
                                   text=f"Vn = a ((1 + i)^n − 1)/i, i = {r:.6g}, n = {n}", caption=T("versements en fin de période")))
        res.add(T("Détail"), [item(latex=rf"\text{{{T('total versé')}}} = {_money_t(paid, cur, True)}", text=f"{T('total versé')} = {_money_t(paid, cur)}"),
                              item(latex=rf"\text{{{T('intérêts')}}} \approx {_money_t(fv - paid, cur, True)}", text=f"{T('intérêts')} ≈ {_money_t(fv - paid, cur)}")])
        return True
    # payment needed to reach a target (sinking fund)
    m = (re.search(r"(?:[eé]pargne|versement|d[eé]p[oô]t|somme)\s+(?:mensuel(?:le)?|annuel(?:le)?|trimestriel(?:le)?|par\s+mois|par\s+an)\s+(?:n[eé]cessaire\s+)?pour\s+(?:atteindre|obtenir|avoir|r[eé]unir)\s+([\d\s.,]+?)\s*(?:€|\$|£|euros?)?(?=\s+(?:en|dans|sur|au\s+bout))", low)
         or re.search(r"(?:monthly|annual|yearly|quarterly)\s+(?:savings|deposit|payment|contribution)\s+(?:needed\s+|required\s+)?to\s+(?:reach|get|have|save)\s+[$€£]?\s*([\d,.]+)", low)
         or re.search(r"combien\s+(?:faut-il\s+)?(?:[eé]pargner|mettre\s+de\s+c[oô]t[eé]|verser)\s+(?:par\s+mois|chaque\s+mois)\s+pour\s+(?:atteindre|avoir)\s+([\d\s.,]+?)\s*(?:€|\$|£|euros?)?(?=\s)", low))
    if m and rate and years:
        F = float(_money_amount(m.group(1)))
        if not per_month and re.search(r"mensuel|monthly", low):
            per_k = 12
        r = float(rate.group("rate").replace(",", ".")) / 100 / per_k
        n = int(round(float(_years(years)) * per_k))
        pmt = F / n if r == 0 else F * r / ((1 + r) ** n - 1)
        res.interpretation(rf"V_n = {_money_t(F, cur, True)},\ n = {n},\ r = {float(rate.group('rate').replace(',', '.')):g}\,\%\ / \text{{{T('an')}}}",
                           f"Vn = {_money_t(F, cur)}, n = {n}, r = {float(rate.group('rate').replace(',', '.')):g} % / {T('an')}")
        res.add(T("Versement périodique"), item(latex=rf"a \approx {_money_t(pmt, cur, True)}", text=f"a ≈ {_money_t(pmt, cur)}",
                                               caption=T("par mois") if per_k == 12 else (T("par trimestre") if per_k == 4 else T("par an"))), primary=True)
        res.add(T("Formule"), item(latex=rf"a = V_n\,\frac{{i}}{{(1 + i)^n - 1}},\quad i = {r:.6g},\ n = {n}", text=f"a = Vn i / ((1 + i)^n − 1), i = {r:.6g}, n = {n}"))
        res.add(T("Détail"), [item(latex=rf"\text{{{T('total versé')}}} \approx {_money_t(pmt * n, cur, True)}", text=f"{T('total versé')} ≈ {_money_t(pmt * n, cur)}"),
                              item(latex=rf"\text{{{T('intérêts')}}} \approx {_money_t(F - pmt * n, cur, True)}", text=f"{T('intérêts')} ≈ {_money_t(F - pmt * n, cur)}")])
        return True
    # effective annual rate
    if re.search(r"taux\s+(?:annuel\s+)?(?:effectif|actuariel)|taux\s+[eé]quivalent\s+annuel|effective\s+annual\s+(?:rate|yield)|\bear\b|\bapy\b", low) and rate:
        r = float(rate.group("rate").replace(",", ".")) / 100
        k = _freq(t)
        cont = re.search(r"contin", low)
        ear = math.exp(r) - 1 if cont else (1 + r / k) ** k - 1
        res.interpretation(rf"r = {r * 100:g}\,\%," + (r"\ \text{" + T("capitalisation continue") + "}" if cont else rf"\ m = {k}"),
                           f"r = {r * 100:g} %, " + (T("capitalisation continue") if cont else f"m = {k}"))
        res.add(T("Taux annuel effectif"), item(latex=rf"\left(1 + \frac{{{r * 100:g}\,\%}}{{{k}}}\right)^{{{k}}} - 1 \approx {ear * 100:.4f}\,\%" if not cont
                                                else rf"e^{{{r:g}}} - 1 \approx {ear * 100:.4f}\,\%", text=f"≈ {ear * 100:.4f} %"), primary=True)
        res.add(T("Formule"), item(latex=r"\text{" + T("TAE") + r"} = \left(1 + \frac{r}{m}\right)^m - 1", text=f"{T('TAE')} = (1 + r/m)^m − 1",
                                   caption=T("m capitalisations par an")))
        return True
    # rule of 72
    if re.search(r"r[eè]gle\s+(?:de|des)\s+72|rule\s+of\s+72", low) and rate:
        r = float(rate.group("rate").replace(",", "."))
        approx, exact = 72 / r, math.log(2) / math.log(1 + r / 100)
        res.interpretation(rf"r = {r:g}\,\%", f"r = {r:g} %")
        res.add(T("Temps de doublement"), [item(latex=rf"\frac{{72}}{{{r:g}}} = {approx:.4g}\ \text{{{T('ans')}}}", text=f"72 / {r:g} = {approx:.4g} {T('ans')}",
                                                caption=T("règle de 72"))], primary=True)
        res.add(T("Valeur exacte"), item(latex=rf"\frac{{\ln 2}}{{\ln(1 + {r / 100:g})}} \approx {exact:.4g}\ \text{{{T('ans')}}}", text=f"ln 2 / ln(1 + {r / 100:g}) ≈ {exact:.4g} {T('ans')}"))
        res.add(T("Remarque"), note(T("La règle de 72 est précise pour des taux de 6 à 10 % environ.")))
        return True
    # straight-line depreciation
    m = (re.search(r"amortissement\s+lin[eé]aire\s+(?:d'un\s+bien\s+de\s+|de\s+)?([\d\s.,]+?)\s*(?:€|\$|£|euros?)?\s+(?:sur|en|pendant)\s+(\d+)\s+ans?(?:.*?valeur\s+r[eé]siduelle\s+(?:de\s+)?([\d\s.,]+))?", low)
         or re.search(r"(?:straight[- ]line\s+depreciation|depreciation\s+(?:\(?straight[- ]line\)?|straight[- ]line))\s+(?:of\s+)?[$€£]?\s*([\d,.]+)\s*(?:€|\$|£|dollars?)?\s*(?:over|for|/|in)?\s*(\d+)\s+years?(?:.*?salvage(?:\s+value)?\s+(?:of\s+)?[$€£]?\s*([\d,.]+))?", low))
    if not m and _declining_depreciation(low, cur, res):
        return True
    if m:
        C, N = float(_money_amount(m.group(1))), int(m.group(2))
        S_ = float(_money_amount(m.group(3))) if m.group(3) else 0.0
        if N < 1 or N > 50 or S_ >= C:
            raise ParseError(T("Durée de 1 à 50 ans et valeur résiduelle inférieure au coût."))
        a = (C - S_) / N
        rows = [(k, a, a * k, C - a * k) for k in range(1, N + 1)]
        res.interpretation(rf"C = {_money_t(C, cur, True)},\ n = {N}" + (rf",\ V_r = {_money_t(S_, cur, True)}" if S_ else ""),
                           f"C = {_money_t(C, cur)}, n = {N}" + (f", Vr = {_money_t(S_, cur)}" if S_ else ""))
        num_l = f"{_money_t(C, '', True)} - {_money_t(S_, '', True)}" if S_ else _money_t(C, '', True)
        num_t = f"({_money_t(C, '')} − {_money_t(S_, '')})" if S_ else _money_t(C, '')
        res.add(T("Annuité d'amortissement"), item(latex=rf"\frac{{{num_l}}}{{{N}}} = {_money_t(a, cur, True)}",
                                                  text=f"{num_t} / {N} = {_money_t(a, cur)}", caption=T("par an")), primary=True)
        plan = item(latex=r"\begin{array}{c|r|r|r}\text{" + T("année") + r"} & \text{" + T("annuité") + r"} & \text{" + T("cumul") + r"} & \text{"
                    + T("valeur nette") + r"} \\ \hline " + r" \\ ".join(rf"{k} & {_money_t(x, '', True)} & {_money_t(c, '', True)} & {_money_t(v, '', True)}" for k, x, c, v in rows) + r"\end{array}",
                    text=pick(" ; ", "; ").join(f"{k}{colon()}{_money_t(v, '')}" for k, _, _, v in rows))
        # narrow screens: the constant annuity column dropped, whole units
        plan["narrow"] = (r"\begin{array}{c|r|r}\text{" + T("année") + r"} & \text{" + T("cumul") + r"} & \text{" + T("valeur nette") + r"} \\ \hline "
                          + r" \\ ".join(rf"{k} & {_fmt_money(c, True, False)} & {_fmt_money(v, True, False)}" for k, _, c, v in rows) + r"\end{array}")
        res.add(T("Plan d'amortissement"), plan)
        return True
    # break-even point
    if re.search(r"seuil\s+de\s+rentabilit[eé]|point\s+mort|break[- ]even", low):
        def amount(pat):
            mm = re.search(r"(?:" + pat + r")\s*(?:de\s+|of\s+|:|=)?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", low)
            return float(_money_amount(mm.group(1))) if mm else None
        F = amount(r"(?:co[uû]ts?|charges?|frais)\s+fix(?:es?)?|fixed\s+costs?")
        pv = amount(r"prix(?:\s+de\s+vente)?(?:\s+unitaire)?|(?:selling\s+)?price(?:\s+per\s+unit)?")
        cv = amount(r"co[uû]ts?\s+variables?(?:\s+unitaires?)?|charges?\s+variables?(?:\s+unitaires?)?|variable\s+costs?(?:\s+per\s+unit)?")
        if not re.search(r"\d", low):
            return False                # « point mort et seuil de rentabilité »: explained by handle_economics
        if F is None or pv is None or cv is None:
            raise ParseError(T("Donnez les coûts fixes, le prix de vente et le coût variable unitaires, par ex. « seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 € »."))
        if pv <= cv:
            raise ParseError(T("Le prix doit dépasser le coût variable unitaire."))
        mcv = pv - cv
        q_ = F / mcv
        res.interpretation(rf"CF = {_money_t(F, cur, True)},\ p = {_money_t(pv, cur, True)},\ c_v = {_money_t(cv, cur, True)}", f"CF = {_money_t(F, cur)}, p = {_money_t(pv, cur)}, cv = {_money_t(cv, cur)}")
        res.add(T("Seuil de rentabilité"), [item(latex=rf"q^* = \frac{{CF}}{{p - c_v}} = \frac{{{F:g}}}{{{pv:g} - {cv:g}}} = {q_:.6g}\ \text{{{T('unités')}}}", text=f"q* = {F:g} / ({pv:g} − {cv:g}) = {q_:.6g} {T('unités')}"),
                                            item(latex=rf"\text{{{T("chiffre d'affaires")}}} = {_money_t(q_ * pv, cur, True)}", text=f"{T("chiffre d'affaires")} = {_money_t(q_ * pv, cur)}")], primary=True)
        res.add(T("Marge sur coût variable"), item(latex=rf"p - c_v = {_money_t(mcv, cur, True)}\ \text{{{T('par unité')}}}\quad ({mcv / pv * 100:.4g}\,\%)", text=f"{_money_t(mcv, cur)} {T('par unité')} ({mcv / pv * 100:.4g} %)"))
        return True
    # margin and markup
    if re.search(r"taux\s+de\s+marque|taux\s+de\s+marge|\bmarge\b|markup|mark-up|profit\s+margin|gross\s+margin", low):
        mc = re.search(r"(?:achat|co[uû]t(?:\s+d'achat)?|prix\s+d'achat|cost)\s*(?:de\s+|of\s+|:|=)?\s*[$€£]?\s*([\d.,]+)", low)
        mp = re.search(r"(?:vente|prix\s+de\s+vente|selling\s+price|price|sale)\s*(?:de\s+|of\s+|:|=)?\s*[$€£]?\s*([\d.,]+)", low)
        if mc and mp:
            c, p = float(_money_amount(mc.group(1))), float(_money_amount(mp.group(1)))
            if c <= 0 or p <= 0:
                raise ParseError(T("Les prix doivent être positifs."))
            mg = p - c
            cost_label = T("coût d'achat")
            res.interpretation(rf"\text{{{T('achat')}}} = {_money_t(c, cur, True)},\ \text{{{T('vente')}}} = {_money_t(p, cur, True)}", f"{T('achat')} = {_money_t(c, cur)}, {T('vente')} = {_money_t(p, cur)}")
            res.add(T("Marge"), item(latex=rf"{_money_t(p, '', True)} - {_money_t(c, '', True)} = {_money_t(mg, cur, True)}", text=f"{_money_t(mg, cur)}"), primary=True)
            res.add(T("Taux"), [item(latex=rf"\frac{{\text{{{T('marge')}}}}}{{\text{{{cost_label}}}}} = \frac{{{mg:g}}}{{{c:g}}} \approx {mg / c * 100:.4g}\,\%", text=f"{mg:g}/{c:g} ≈ {mg / c * 100:.4g} %",
                                      caption=T("taux de marge (markup, sur le coût)")),
                                 item(latex=rf"\frac{{\text{{{T('marge')}}}}}{{\text{{{T('prix de vente')}}}}} = \frac{{{mg:g}}}{{{p:g}}} \approx {mg / p * 100:.4g}\,\%", text=f"{mg:g}/{p:g} ≈ {mg / p * 100:.4g} %",
                                      caption=T("taux de marque (marge sur le prix de vente)"))])
            return True
    # purchasing power under inflation
    m = re.search(r"pouvoir\s+d'achat|valeur\s+r[eé]elle|purchasing\s+power|real\s+value|in\s+today'?s\s+money|en\s+euros\s+constants", low)
    if m and rate and years and re.search(r"inflation", low):
        amt = re.search(r"[$€£]?\s*(\d[\d\s.,]*?)\s*(?:€|\$|£|euros?|dollars?)", t) or re.search(r"(?:de|of)\s+[$€£]?\s*(\d[\d,.]*)", low)
        if amt:
            A = float(_money_amount(amt.group(1)))
            r = float(rate.group("rate").replace(",", ".")) / 100
            n = float(_years(years))
            real = A / (1 + r) ** n
            res.interpretation(rf"{_money_t(A, cur, True)},\ \text{{inflation}}\ {r * 100:g}\,\%,\ {n:g}\ \text{{{T('ans')}}}", f"{_money_t(A, cur)}, inflation {r * 100:g} %, {n:g} {T('ans')}")
            res.add(T("Pouvoir d'achat"), item(latex=rf"\frac{{{_money_t(A, '', True)}}}{{(1 + {r:g})^{{{n:g}}}}} \approx {_money_t(real, cur, True)}", text=f"≈ {_money_t(real, cur)}",
                                               caption=T("en monnaie d'aujourd'hui")), primary=True)
            res.add(T("Hausse des prix"), item(latex=rf"(1 + {r:g})^{{{n:g}}} - 1 \approx {((1 + r) ** n - 1) * 100:.4g}\,\%", text=f"≈ {((1 + r) ** n - 1) * 100:.4g} %",
                                               caption=T("sur toute la période")))
            return True
    return False


# ================================================================== everyday word problems: pace, salary, trip cost, bill splitting, unit prices,
# paint, tiles, concrete, average speed there and back, work rates, two numbers from their sum and difference, mixtures, time zones

_CITY_TZ = {
    "paris": "Europe/Paris", "londres": "Europe/London", "london": "Europe/London", "new york": "America/New_York", "new-york": "America/New_York",
    "los angeles": "America/Los_Angeles", "san francisco": "America/Los_Angeles", "chicago": "America/Chicago", "montreal": "America/Toronto",
    "montréal": "America/Toronto", "toronto": "America/Toronto", "ottawa": "America/Toronto", "quebec": "America/Toronto", "québec": "America/Toronto",
    "vancouver": "America/Vancouver", "halifax": "America/Halifax", "washington": "America/New_York", "boston": "America/New_York",
    "miami": "America/New_York", "denver": "America/Denver", "houston": "America/Chicago", "mexico": "America/Mexico_City",
    "sao paulo": "America/Sao_Paulo", "são paulo": "America/Sao_Paulo", "rio de janeiro": "America/Sao_Paulo", "rio": "America/Sao_Paulo",
    "buenos aires": "America/Argentina/Buenos_Aires", "lima": "America/Lima", "bogota": "America/Bogota", "bogotá": "America/Bogota",
    "santiago": "America/Santiago", "honolulu": "Pacific/Honolulu", "anchorage": "America/Anchorage", "reykjavik": "Atlantic/Reykjavik",
    "dublin": "Europe/Dublin", "lisbonne": "Europe/Lisbon", "lisbon": "Europe/Lisbon", "madrid": "Europe/Madrid", "barcelone": "Europe/Madrid",
    "barcelona": "Europe/Madrid", "bruxelles": "Europe/Brussels", "brussels": "Europe/Brussels", "amsterdam": "Europe/Amsterdam",
    "berlin": "Europe/Berlin", "rome": "Europe/Rome", "genève": "Europe/Zurich", "geneve": "Europe/Zurich", "geneva": "Europe/Zurich",
    "zurich": "Europe/Zurich", "vienne": "Europe/Vienna", "vienna": "Europe/Vienna", "prague": "Europe/Prague", "varsovie": "Europe/Warsaw",
    "warsaw": "Europe/Warsaw", "stockholm": "Europe/Stockholm", "oslo": "Europe/Oslo", "copenhague": "Europe/Copenhagen",
    "copenhagen": "Europe/Copenhagen", "helsinki": "Europe/Helsinki", "athènes": "Europe/Athens", "athenes": "Europe/Athens",
    "athens": "Europe/Athens", "istanbul": "Europe/Istanbul", "moscou": "Europe/Moscow", "moscow": "Europe/Moscow", "kiev": "Europe/Kyiv",
    "kyiv": "Europe/Kyiv", "le caire": "Africa/Cairo", "cairo": "Africa/Cairo", "casablanca": "Africa/Casablanca", "alger": "Africa/Algiers",
    "algiers": "Africa/Algiers", "tunis": "Africa/Tunis", "dakar": "Africa/Dakar", "abidjan": "Africa/Abidjan", "lagos": "Africa/Lagos",
    "kinshasa": "Africa/Kinshasa", "nairobi": "Africa/Nairobi", "johannesburg": "Africa/Johannesburg", "le cap": "Africa/Johannesburg",
    "cape town": "Africa/Johannesburg", "tel aviv": "Asia/Jerusalem", "jérusalem": "Asia/Jerusalem", "jerusalem": "Asia/Jerusalem",
    "riyad": "Asia/Riyadh", "riyadh": "Asia/Riyadh", "dubaï": "Asia/Dubai", "dubai": "Asia/Dubai", "téhéran": "Asia/Tehran", "tehran": "Asia/Tehran",
    "karachi": "Asia/Karachi", "mumbai": "Asia/Kolkata", "bombay": "Asia/Kolkata", "new delhi": "Asia/Kolkata", "delhi": "Asia/Kolkata",
    "calcutta": "Asia/Kolkata", "kolkata": "Asia/Kolkata", "dacca": "Asia/Dhaka", "dhaka": "Asia/Dhaka", "bangkok": "Asia/Bangkok",
    "hanoï": "Asia/Bangkok", "hanoi": "Asia/Bangkok", "singapour": "Asia/Singapore", "singapore": "Asia/Singapore", "jakarta": "Asia/Jakarta",
    "manille": "Asia/Manila", "manila": "Asia/Manila", "hong kong": "Asia/Hong_Kong", "pékin": "Asia/Shanghai", "pekin": "Asia/Shanghai",
    "beijing": "Asia/Shanghai", "shanghai": "Asia/Shanghai", "taipei": "Asia/Taipei", "séoul": "Asia/Seoul", "seoul": "Asia/Seoul",
    "tokyo": "Asia/Tokyo", "sydney": "Australia/Sydney", "melbourne": "Australia/Melbourne", "perth": "Australia/Perth",
    "auckland": "Pacific/Auckland", "nouméa": "Pacific/Noumea", "noumea": "Pacific/Noumea", "papeete": "Pacific/Tahiti",
    "la réunion": "Indian/Reunion", "saint-denis de la réunion": "Indian/Reunion", "fort-de-france": "America/Martinique",
    "pointe-à-pitre": "America/Guadeloupe", "cayenne": "America/Cayenne",
}


def _h_min(hours):
    """2.5 -> « 2 h 30 »."""
    total = round(hours * 60)
    h, mnt = divmod(total, 60)
    return (f"{h} h {mnt:02d}" if mnt else f"{h} h") if h else f"{mnt} min"


def _mmss(minutes):
    total = round(minutes * 60)
    m_, s_ = divmod(total, 60)
    return f"{m_}:{s_:02d}"


def handle_word_problems(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    cur = _cur(t)
    # running pace
    m = (re.match(r"^(?:l')?allure\s+(?:pour|d'un|de)\s+(?:un\s+|une\s+course\s+de\s+)?(\d+(?:\.\d+)?)\s*(km|m|miles?)\s+(?:en|courus?\s+en)\s+(.+)$", low)
         or re.match(r"^(?:the\s+)?pace\s+(?:for|of)\s+(?:an?\s+)?(\d+(?:\.\d+)?)\s*(km|k|m|miles?|mi)\b(?:\s+run|\s+race)?\s+in\s+(.+)$", low))
    if m:
        d = float(m.group(1)) * {"m": 0.001, "mile": 1.609344, "miles": 1.609344, "mi": 1.609344}.get(m.group(2), 1)
        tm = m.group(3)
        hh = re.search(r"(\d+)\s*h(?:eures?|ours?|rs?)?", tm)
        mm_ = (re.search(r"(\d+(?:\.\d+)?)\s*(?:min(?:utes?)?|mn|')", tm)
               or re.search(r"(?<=h)\s*(\d{1,2})\s*$", tm))           # « 1 h 45 »: the minutes after h, unit left out
        ss = re.search(r"(\d+)\s*(?:s(?:ec(?:onds?|ondes?)?)?|\")(?!\w)", tm)
        hms = re.match(r"^(\d+):(\d{2})(?::(\d{2}))?$", tm.strip())
        if hms:
            minutes = (int(hms.group(1)) * 60 + int(hms.group(2)) + int(hms.group(3) or 0) / 60) if hms.group(3) else int(hms.group(1)) + int(hms.group(2)) / 60
        else:
            minutes = (int(hh.group(1)) * 60 if hh else 0) + (float(mm_.group(1)) if mm_ else 0) + (int(ss.group(1)) / 60 if ss and not mm_ or ss and mm_ and ss.start() > mm_.end() else 0)
        if minutes <= 0 or d <= 0:
            raise ParseError(T("Donnez la distance et la durée, par ex. « allure pour un 10 km en 50 minutes »."))
        per_km = minutes / d
        res.interpretation(rf"d = {d:g}\ \mathrm{{km}},\ t = {minutes:g}\ \mathrm{{min}}", f"d = {d:g} km, t = {minutes:g} min")
        res.add(T("Allure"), [item(latex=rf"{_mmss(per_km)}\ \text{{min/km}}", text=f"{_mmss(per_km)} min/km"),
                              item(latex=rf"{_mmss(per_km * 1.609344)}\ \text{{min/mile}}", text=f"{_mmss(per_km * 1.609344)} min/mile")], primary=True)
        res.add(T("Vitesse moyenne"), [item(latex=rf"\frac{{{d:g}}}{{{minutes:g}/60}} = {d / minutes * 60:.4g}\ \mathrm{{km/h}}", text=f"{d / minutes * 60:.4g} km/h"),
                                       item(latex=rf"{d / minutes * 60 / 1.609344:.4g}\ \mathrm{{mph}}", text=f"{d / minutes * 60 / 1.609344:.4g} mph")])
        return True
    # hourly wage -> annual salary
    m = (re.search(r"salaire\s+(?:annuel|mensuel|par\s+an|par\s+mois)\s+(?:pour|avec|à|de)\s+([\d.,]+)\s*(?:€|\$|£|euros?)?\s*(?:de\s+l'heure|par\s+heure|/\s*h(?:eure)?|brut\s+de\s+l'heure)\s*(?:à|a|pour|et|,)?\s*([\d.,]+)\s*h(?:eures?)?\s*(?:par|/)\s*semaine", low)
         or re.search(r"(?:annual|yearly|monthly)\s+(?:salary|income|pay)\s+(?:for|at|of|with)\s+[$€£]?\s*([\d.,]+)\s*(?:€|\$|£|dollars?)?\s*(?:an|per|/|a)\s*hour\s*,?\s*(?:at|for|and|with|,)?\s*([\d.,]+)\s*hours?\s*(?:a|per|/)\s*week", low))
    if m:
        wage, hours = float(m.group(1)), float(m.group(2))
        year = wage * hours * 52
        res.interpretation(rf"{_money_t(wage, cur, True)}/\mathrm{{h}},\ {hours:g}\ \mathrm{{h}}/\text{{{T('semaine')}}}", f"{_money_t(wage, cur)}/h, {hours:g} h/{T('semaine')}")
        res.add(T("Salaire annuel"), item(latex=rf"{wage:g} \times {hours:g} \times 52 = {_money_t(year, cur, True)}", text=f"{wage:g} × {hours:g} × 52 = {_money_t(year, cur)}"), primary=True)
        res.add(T("Autres périodes"), [item(latex=rf"{_money_t(year / 12, cur, True)}\ /\ \text{{{T('mois')}}}", text=f"{_money_t(year / 12, cur)} / {T('mois')}"),
                                       item(latex=rf"{_money_t(wage * hours, cur, True)}\ /\ \text{{{T('semaine')}}}", text=f"{_money_t(wage * hours, cur)} / {T('semaine')}")])
        res.add(T("Hypothèse"), note(T("52 semaines payées par an, sans heures supplémentaires ni retenues (montant brut).")))
        return True
    # fuel cost of a trip
    m = (re.search(r"co[uû]t\s+(?:du\s+carburant|de\s+l'essence|du\s+trajet|d'un\s+trajet|en\s+carburant)\s+(?:pour\s+)?([\d.,]+)\s*km\s+(?:à|a|avec)\s+([\d.,]+)\s*l\s*(?:/|aux|pour)\s*100\s*(?:km)?\s*(?:et|à|a|,)\s*([\d.,]+)\s*(?:€|\$)?\s*(?:/|le|par)\s*(?:l\b|litre)", low)
         or re.search(r"(?:fuel|gas|petrol)\s+cost\s+(?:for|of)\s+(?:a\s+)?([\d.,]+)\s*(miles?|km)\s+(?:trip\s+)?(?:at|with)\s+([\d.,]+)\s*(mpg|l\s*/\s*100\s*km)\s*(?:and|at|,)\s*[$€£]?\s*([\d.,]+)\s*(?:€|\$)?\s*(?:per|a|/)\s*(gallon|gal|l\b|liter|litre)", low))
    if m:
        if len(m.groups()) == 3:
            d, cons, price = float(m.group(1)), float(m.group(2)), float(m.group(3))
            litres = d * cons / 100
            cost = litres * price
            res.interpretation(rf"{d:g}\ \mathrm{{km}},\ {cons:g}\ \mathrm{{L/100\,km}},\ {_money_t(price, cur or ' €', True)}/\mathrm{{L}}", f"{d:g} km, {cons:g} L/100 km, {_money_t(price, cur or ' €')}/L")
            res.add(T("Coût du carburant"), item(latex=rf"{litres:g}\ \mathrm{{L}} \times {price:g} = {_money_t(cost, cur or ' €', True)}", text=f"{litres:g} L × {price:g} = {_money_t(cost, cur or ' €')}"), primary=True)
            res.add(T("Carburant consommé"), item(latex=rf"\frac{{{d:g} \times {cons:g}}}{{100}} = {litres:g}\ \mathrm{{L}}", text=f"{litres:g} L"))
        else:
            d, du, cons, cu, price, pu = float(m.group(1)), m.group(2), float(m.group(3)), m.group(4), float(m.group(5)), m.group(6)
            miles = d if du.startswith("mile") else d / 1.609344
            if cu == "mpg":
                gallons = miles / cons
                qty, unit = gallons, "gal"
                if pu.startswith(("l", "lit")):
                    qty, unit = gallons * 3.785411784, "L"
            else:
                litres = miles * 1.609344 * cons / 100
                qty, unit = (litres, "L") if pu.startswith(("l", "lit")) else (litres / 3.785411784, "gal")
            cost = qty * price
            res.interpretation(rf"{d:g}\ \text{{{du}}},\ {cons:g}\ \text{{{cu}}},\ {_money_t(price, cur or ' $', True)}/\text{{{pu}}}", f"{d:g} {du}, {cons:g} {cu}, {_money_t(price, cur or ' $')}/{pu}")
            res.add(T("Coût du carburant"), item(latex=rf"{qty:.4g}\ \text{{{unit}}} \times {price:g} = {_money_t(cost, cur or ' $', True)}", text=f"{qty:.4g} {unit} × {price:g} = {_money_t(cost, cur or ' $')}"), primary=True)
            res.add(T("Carburant consommé"), item(latex=rf"{qty:.4g}\ \text{{{unit}}}", text=f"{qty:.4g} {unit}"))
        return True
    # splitting a bill with a tip
    m = (re.search(r"(?:partager|diviser|r[eé]partir)\s+(?:une\s+|l')?(?:addition|note|facture|d[eé]pense)\s+de\s+([\d.,]+)\s*(?:€|\$|£|euros?)?\s+(?:entre|en|pour)\s+(\d+)\s*(?:personnes|convives|amis)?(?:\s*,?\s*(?:avec|plus|et)\s+([\d.,]+)\s*%\s*(?:de\s+)?(?:pourboire|service))?", low)
         or re.search(r"split\s+(?:a|the)\s+[$€£]?\s*([\d.,]+)\s*(?:€|\$|£|dollars?)?\s*(?:bill|check|tab)\s+(?:among|between|for|by)\s+(\d+)\s*(?:people|persons|ways|friends)?(?:\s*,?\s*(?:with|plus|and|including)\s+(?:a\s+)?([\d.,]+)\s*%\s*tip)?", low))
    if m:
        total, n = float(m.group(1)), int(m.group(2))
        tip = float(m.group(3)) if m.group(3) else 0.0
        if n < 1:
            raise ParseError(T("Le nombre de personnes doit être au moins 1."))
        with_tip = total * (1 + tip / 100)
        res.interpretation(rf"{_money_t(total, cur, True)},\ {n}\ \text{{{T('personnes')}}}" + (rf",\ {T('pourboire')}\ {tip:g}\,\%" if tip else ""),
                           f"{_money_t(total, cur)}, {n} {T('personnes')}" + (f", {T('pourboire')} {tip:g} %" if tip else ""))
        res.add(T("Part de chacun"), item(latex=rf"\frac{{{_money_t(with_tip, '', True)}}}{{{n}}} = {_money_t(with_tip / n, cur, True)}", text=f"{_money_t(with_tip, '')} / {n} = {_money_t(with_tip / n, cur)}"), primary=True)
        if tip:
            res.add(T("Total avec pourboire"), item(latex=rf"{_money_t(total, '', True)} \times {1 + tip / 100:g} = {_money_t(with_tip, cur, True)}", text=f"{_money_t(with_tip, cur)}",
                                                    caption=T("pourboire : %(t)s", t=_money_t(with_tip - total, cur))))
        return True
    # which is cheaper (unit prices)
    if re.search(r"moins\s+cher|plus\s+avantageux|meilleur\s+prix|cheaper|better\s+(?:deal|buy|value)|best\s+(?:deal|buy|value)|prix\s+au\s+kilo|unit\s+price", low):
        offers = [(float(a), u, float(p)) for a, u, p in re.findall(r"(\d+(?:\.\d+)?)\s*(kg|g|l|ml|cl|lb|oz)\b\s*(?:à|a|pour|for|at|:|=)\s*[$€£]?\s*(\d+(?:\.\d+)?)", low)]
        if len(offers) >= 2:
            base = {"kg": ("kg", 1), "g": ("kg", 0.001), "l": ("L", 1), "ml": ("L", 0.001), "cl": ("L", 0.01), "lb": ("lb", 1), "oz": ("lb", 1 / 16)}
            units = {base[u][0] for _, u, _ in offers}
            if len(units) == 1:
                bu = units.pop()
                rows = [(a, u, p, p / (a * base[u][1])) for a, u, p in offers]
                best = min(range(len(rows)), key=lambda k: rows[k][3])
                res.interpretation(" ; ".join(rf"{a:g}\ \text{{{u}}} \to {_money_t(p, cur, True)}" for a, u, p, _ in rows), pick(" ; ", "; ").join(f"{a:g} {u} → {_money_t(p, cur)}" for a, u, p, _ in rows))
                res.add(T("Le moins cher"), note(T("L'offre %(k)s : %(a)s pour %(p)s, soit %(u)s le %(b)s.", k=best + 1, a=f"{rows[best][0]:g} {rows[best][1]}",
                                                   p=_money_t(rows[best][2], cur), u=_money_t(rows[best][3], cur), b=bu)), primary=True)
                res.add(T("Prix unitaires"), [item(latex=rf"\frac{{{_money_t(p, '', True)}}}{{{a * base[u][1]:g}\ \mathrm{{{bu}}}}} = {_money_t(v, cur, True)}/\mathrm{{{bu}}}",
                                                   text=f"{_money_t(p, '')} / {a * base[u][1]:g} {bu} = {_money_t(v, cur)}/{bu}") for a, u, p, v in rows])
                return True
    # paint
    m = (re.search(r"(?:litres?|quantit[eé])\s+de\s+peinture\s+pour\s+(?:un\s+mur|une\s+surface|une\s+pi[eè]ce)\s+de\s+([\d.]+)\s*m\s*(?:sur|x|×|par)\s*([\d.]+)\s*m\b.*?(\d+(?:\.\d+)?)\s*m²?\s*(?:par|/|au)\s*(?:litre|l\b)(?:.*?(\d+)\s*couches?)?", low)
         or re.search(r"(?:gallons?|liters?|litres?)\s+of\s+paint\s+(?:for|to\s+cover)\s+([\d.,]+)\s*(square\s+feet|sq\.?\s*ft|ft²|square\s+meters|m²)\s+(?:at|with|if)\s+(?:one\s+gallon\s+covers\s+)?([\d.,]+)\s*(?:square\s+feet|sq\.?\s*ft|ft²|m²|square\s+meters)?\s*(?:per|/|a)\s*(gallon|liter|litre)(?:.*?(\d+)\s*coats?)?", low))
    if m:
        if len(m.groups()) == 4:
            area, cover, coats = float(m.group(1)) * float(m.group(2)), float(m.group(3)), int(m.group(4) or 1)
            unit_a, unit_p = "m²", "L"
        else:
            area, cover, coats = float(m.group(1).replace(",", "")), float(m.group(3).replace(",", "")), int(m.group(5) or 1)
            unit_a, unit_p = ("ft²" if "f" in m.group(2) else "m²"), ("gal" if m.group(4).startswith("gal") else "L")
        need = area * coats / cover
        res.interpretation(rf"{area:g}\ \mathrm{{{unit_a}}},\ {cover:g}\ \mathrm{{{unit_a}}}/\mathrm{{{unit_p}}}" + (rf",\ {coats}\ \text{{{T('couches')}}}" if coats > 1 else ""),
                           f"{area:g} {unit_a}, {cover:g} {unit_a}/{unit_p}" + (f", {coats} {T('couches')}" if coats > 1 else ""))
        res.add(T("Peinture nécessaire"), [item(latex=rf"\frac{{{area:g}" + (rf" \times {coats}" if coats > 1 else "") + rf"}}{{{cover:g}}} \approx {need:.3g}\ \mathrm{{{unit_p}}}", text=f"≈ {need:.3g} {unit_p}"),
                                           note(T("arrondi au contenant entier : %(n)s %(u)s", n=math.ceil(need - 1e-9), u=unit_p))], primary=True)
        if coats == 1:
            res.add(T("Remarque"), note(T("Pour une seule couche ; deux couches sont souvent recommandées (%(n)s %(u)s).", n=f"{2 * need:.3g}", u=unit_p)))
        return True
    # tiles
    m = (re.search(r"(?:nombre\s+de\s+)?carreaux\s+(?:de\s+)?([\d.]+)\s*(cm|m)(?:\s*(?:x|×|sur)\s*([\d.]+)\s*(cm|m))?\s+pour\s+(?:une\s+pi[eè]ce|un\s+sol|une\s+surface|un\s+mur)\s+de\s+([\d.]+)\s*m\s*(?:sur|x|×|par)\s*([\d.]+)\s*m\b", low)
         or re.search(r"(?:how\s+many|number\s+of)\s+([\d.]+)\s*(cm|in(?:ch(?:es)?)?|ft)(?:\s*(?:x|×|by)\s*([\d.]+)\s*(cm|in(?:ch(?:es)?)?|ft))?\s+tiles\s+(?:for|to\s+cover)\s+(?:a\s+)?([\d.]+)\s*(?:ft|m)\s*(?:by|x|×)\s*([\d.]+)\s*(ft|m)\b", low))
    if m:
        f = {"cm": 0.01, "m": 1, "in": 0.0254, "inch": 0.0254, "inches": 0.0254, "ft": 0.3048}
        a = float(m.group(1)) * f[m.group(2)]
        b = float(m.group(3)) * f[m.group(4)] if m.group(3) else a
        room_unit = m.group(7) if len(m.groups()) >= 7 and m.group(7) else "m"
        L_, W_ = float(m.group(5)) * f[room_unit], float(m.group(6)) * f[room_unit]
        n_ = L_ * W_ / (a * b)
        grid = math.ceil(L_ / a - 1e-9) * math.ceil(W_ / b - 1e-9)
        res.interpretation(rf"\text{{{T('carreaux')}}}\ {m.group(1)}" + (rf" \times {m.group(3)}" if m.group(3) else rf" \times {m.group(1)}") + rf"\ \text{{{m.group(2)}}},\ \text{{{T('surface')}}}\ {m.group(5)} \times {m.group(6)}\ \text{{{room_unit}}}",
                           f"{T('carreaux')} {m.group(1)} × {m.group(3) or m.group(1)} {m.group(2)}, {T('surface')} {m.group(5)} × {m.group(6)} {room_unit}")
        res.add(T("Nombre de carreaux"), [item(latex=rf"\frac{{{L_ * W_:.4g}\ \mathrm{{m^2}}}}{{{a * b:.4g}\ \mathrm{{m^2}}}} \approx {n_:.4g} \;\to\; {math.ceil(n_ - 1e-9)}", text=f"{L_ * W_:.4g} / {a * b:.4g} ≈ {n_:.4g} → {math.ceil(n_ - 1e-9)}"),
                                          item(latex=rf"{grid}", text=str(grid), caption=T("en posant des carreaux entiers ou coupés, rangée par rangée"))], primary=True)
        res.add(T("Conseil"), note(T("Prévoir environ 10 %% de plus pour les coupes et la casse : %(n)s carreaux.", n=math.ceil(grid * 1.1 - 1e-9))))
        return True
    # concrete
    m = (re.search(r"(?:volume\s+de\s+b[eé]ton|b[eé]ton)\s+(?:pour|n[eé]cessaire\s+pour)\s+une\s+dalle\s+de\s+([\d.]+)\s*m\s*(?:sur|x|×|par)\s*([\d.]+)\s*m\s*(?:et|,|sur)?\s*(?:de\s+)?([\d.]+)\s*(cm|m)\s*(?:d'[eé]paisseur|d'[eé]pais|[eé]paisseur)?", low)
         or re.search(r"(?:cubic\s+(?:yards|meters|metres)|yards|volume)\s+of\s+concrete\s+for\s+(?:a\s+)?([\d.]+)\s*(ft|m)\s*(?:by|x|×)\s*([\d.]+)\s*(?:ft|m)\s+slab\s*,?\s*([\d.]+)\s*(inches|inch|in|cm|ft|m)\s*(?:thick|deep)?", low))
    if m:
        if m.lastindex == 4 and m.group(4) in ("cm", "m") and "concrete" not in low:
            Lm, Wm, th = float(m.group(1)), float(m.group(2)), float(m.group(3)) * (0.01 if m.group(4) == "cm" else 1)
            vol = Lm * Wm * th
            res.interpretation(rf"{Lm:g} \times {Wm:g}\ \mathrm{{m}},\ e = {m.group(3)}\ \text{{{m.group(4)}}}", f"{Lm:g} × {Wm:g} m, e = {m.group(3)} {m.group(4)}")
            res.add(T("Volume de béton"), item(latex=rf"{Lm:g} \times {Wm:g} \times {th:g} = {vol:.4g}\ \mathrm{{m^3}}", text=f"{vol:.4g} m³"), primary=True)
            res.add(T("Conseil"), note(T("Commander 5 à 10 %% de plus : environ %(v)s m³.", v=f"{vol * 1.1:.3g}")))
        else:
            f = {"ft": 1, "m": 3.28084, "inches": 1 / 12, "inch": 1 / 12, "in": 1 / 12, "cm": 0.0328084}
            Lf, Wf = float(m.group(1)) * f[m.group(2)], float(m.group(3)) * f[m.group(2)]
            th = float(m.group(4)) * f[m.group(5)]
            ft3 = Lf * Wf * th
            res.interpretation(rf"{m.group(1)} \times {m.group(3)}\ \text{{{m.group(2)}}},\ {m.group(4)}\ \text{{{m.group(5)}}}", f"{m.group(1)} × {m.group(3)} {m.group(2)}, {m.group(4)} {m.group(5)}")
            res.add(T("Volume de béton"), [item(latex=rf"{ft3:.4g}\ \mathrm{{ft^3}} = \frac{{{ft3:.4g}}}{{27}} \approx {ft3 / 27:.3g}\ \mathrm{{yd^3}}", text=f"≈ {ft3 / 27:.3g} yd³"),
                                           item(latex=rf"\approx {ft3 * 0.0283168:.3g}\ \mathrm{{m^3}}", text=f"≈ {ft3 * 0.0283168:.3g} m³")], primary=True)
            res.add(T("Conseil"), note(T("Commander 5 à 10 %% de plus : environ %(v)s m³.", v=f"{ft3 / 27 * 1.1:.3g} yd³ / {ft3 * 0.0283168 * 1.1:.3g}")))
        return True
    # average speed there and back
    m = (re.search(r"vitesse\s+moyenne\s+(?:d'un\s+)?aller\s+(?:à|a)\s+([\d.]+)\s*km\s*/\s*h\s*(?:et\s+|,\s*)?(?:d'un\s+)?retour\s+(?:à|a)\s+([\d.]+)\s*km\s*/\s*h", low)
         or re.search(r"average\s+speed\s+(?:of\s+a\s+round\s+trip\s+)?([\d.]+)\s*(mph|km\s*/\s*h|kph)\s+(?:there|going|out)\s+and\s+([\d.]+)\s*(?:mph|km\s*/\s*h|kph)\s+(?:back|returning)", low))
    if m:
        if len(m.groups()) == 2:
            v1, v2, u = float(m.group(1)), float(m.group(2)), "km/h"
        else:
            v1, v2, u = float(m.group(1)), float(m.group(3)), m.group(2).replace(" ", "")
        vm = 2 * v1 * v2 / (v1 + v2)
        res.interpretation(rf"v_1 = {v1:g}\ \text{{{u}}},\ v_2 = {v2:g}\ \text{{{u}}}", f"v1 = {v1:g} {u}, v2 = {v2:g} {u}")
        res.add(T("Vitesse moyenne"), item(latex=rf"\frac{{2 v_1 v_2}}{{v_1 + v_2}} = \frac{{2 \times {v1:g} \times {v2:g}}}{{{v1 + v2:g}}} = {vm:.4g}\ \text{{{u}}}", text=f"2 v1 v2 / (v1 + v2) = {vm:.4g} {u}"), primary=True)
        res.add(T("Explication"), note(T("Sur une même distance d, la durée totale est d/v₁ + d/v₂ : la vitesse moyenne est la moyenne harmonique, pas %(a)s.", a=f"{(v1 + v2) / 2:g} {u}")))
        return True
    # work rates
    m = (re.search(r"(?:un|le\s+premier)\s+(?:robinet|ouvrier|peintre|tuyau|pompe)\s+(?:remplit|fait|peint|vide|termine)\s+.*?en\s+([\d.]+)\s*(h|heures?|min|minutes?|jours?)\s*,?\s*(?:un\s+autre|le\s+second|l'autre|le\s+deuxi[eè]me)\s+(?:en\s+)?([\d.]+)\s*(h|heures?|min|minutes?|jours?)", low)
         or re.search(r"(?:pipe|tap|worker|painter|pump)\s+a\s+(?:fills|does|paints|empties|finishes|can\s+\w+)\s+.*?in\s+([\d.]+)\s*(hours?|h|minutes?|min|days?)\s*,?\s*(?:and\s+)?(?:pipe|tap|worker|painter|pump)\s+b\s+(?:\w+\s+)*?in\s+([\d.]+)\s*(hours?|h|minutes?|min|days?)", low))
    if m:
        a, b = float(m.group(1)), float(m.group(3))
        unit = m.group(2)
        together = a * b / (a + b)
        uname = {"h": T("h"), "heure": "h", "heures": "h", "hour": "h", "hours": "h", "min": "min", "minute": "min", "minutes": "min",
                 "jour": T("jours"), "jours": T("jours"), "day": T("jours"), "days": T("jours")}.get(unit, unit)
        res.interpretation(rf"t_1 = {a:g},\ t_2 = {b:g}\ \text{{({uname})}}", f"t1 = {a:g}, t2 = {b:g} ({uname})")
        res.add(T("Ensemble"), [item(latex=rf"\frac{{1}}{{t}} = \frac{{1}}{{{a:g}}} + \frac{{1}}{{{b:g}}} \;\Rightarrow\; t = \frac{{{a:g} \times {b:g}}}{{{a:g} + {b:g}}} = {together:.4g}\ \text{{{uname}}}",
                                     text=f"1/t = 1/{a:g} + 1/{b:g} ⇒ t = {together:.4g} {uname}")] + ([note(_h_min(together))] if uname == "h" and together != int(together) else []), primary=True)
        res.add(T("Méthode"), note(T("On additionne les débits (fractions du travail faites par unité de temps), pas les durées.")))
        return True
    # two numbers from their sum and difference (or product)
    m = (re.search(r"(?:la\s+)?somme\s+de\s+deux\s+nombres\s+(?:est|vaut|fait)\s+(-?[\d.]+)\s*(?:,|et)\s*(?:leur\s+)?(diff[eé]rence|produit)\s+(?:est|vaut|fait|de)\s+(-?[\d.]+)", low)
         or re.search(r"(?:the\s+)?sum\s+of\s+two\s+numbers\s+is\s+(-?[\d.]+)\s*(?:,|and)\s*(?:their\s+)?(difference|product)\s+is\s+(-?[\d.]+)", low))
    if m:
        s_, kind, v = sp.nsimplify(m.group(1)), m.group(2), sp.nsimplify(m.group(3))
        x, y = sp.symbols("x y")
        if kind.startswith(("diff", "dif")):
            sol = [((s_ + v) / 2, (s_ - v) / 2)]
            eqs_l, eqs_t = rf"x + y = {tex(s_)},\quad x - y = {tex(v)}", f"x + y = {s_}, x − y = {v}"
            how = item(latex=rf"2x = {tex(s_)} + {tex(v)} \Rightarrow x = {tex(sol[0][0])},\quad y = {tex(s_)} - {tex(sol[0][0])} = {tex(sol[0][1])}",
                       text=f"2x = {s_} + {v} ⇒ x = {sol[0][0]}, y = {sol[0][1]}", caption=T("en additionnant les deux équations"))
        else:
            roots = sp.solve(sp.Symbol("t") ** 2 - s_ * sp.Symbol("t") + v, sp.Symbol("t"))
            if not all(r.is_real for r in roots):
                res.interpretation(rf"x + y = {tex(s_)},\quad x y = {tex(v)}", f"x + y = {s_}, x y = {v}")
                res.add(T("Résultat"), note(T("Aucune solution réelle : le discriminant de t² − S t + P est négatif.")), primary=True)
                return True
            sol = [(max(roots), min(roots))]
            eqs_l, eqs_t = rf"x + y = {tex(s_)},\quad x y = {tex(v)}", f"x + y = {s_}, x y = {v}"
            how = item(latex=rf"t^2 - {tex(s_)}\,t + {tex(v)} = 0", text=f"t² − {s_} t + {v} = 0", caption=T("x et y sont les racines de t² − S t + P"))
        res.interpretation(eqs_l, eqs_t)
        res.add(T("Les deux nombres"), item(latex=rf"{tex(sol[0][0])}\ \text{{{T('et')}}}\ {tex(sol[0][1])}", text=f"{sol[0][0]} {T('et')} {sol[0][1]}"), primary=True)
        res.add(T("Méthode"), how)
        return True
    # mixtures
    m = (re.search(r"m[eé]lang(?:e|er)\s+(?:de\s+)?([\d.]+)\s*(l|ml|kg|g)\s+(?:d'une\s+solution\s+)?(?:à|a)\s+([\d.]+)\s*%\s+(?:et|avec)\s+([\d.]+)\s*(?:l|ml|kg|g)\s+(?:d'une\s+solution\s+)?(?:à|a)\s+([\d.]+)\s*%", low)
         or re.search(r"mix(?:ing|ture\s+of)?\s+([\d.]+)\s*(l|ml|kg|g|gallons?|oz)\s+of\s+(?:an?\s+)?([\d.]+)\s*%\s*(?:solution\s+)?(?:with|and)\s+([\d.]+)\s*(?:l|ml|kg|g|gallons?|oz)\s+of\s+(?:an?\s+)?([\d.]+)\s*%", low))
    if m:
        v1, u, c1, v2, c2 = float(m.group(1)), {"l": "L", "ml": "mL"}.get(m.group(2), m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5))
        c = (v1 * c1 + v2 * c2) / (v1 + v2)
        res.interpretation(rf"{v1:g}\ \text{{{u}}}\ \text{{{T('à')}}}\ {c1:g}\,\% + {v2:g}\ \text{{{u}}}\ \text{{{T('à')}}}\ {c2:g}\,\%", f"{v1:g} {u} {T('à')} {c1:g} % + {v2:g} {u} {T('à')} {c2:g} %")
        res.add(T("Concentration du mélange"), item(latex=rf"\frac{{{v1:g} \times {c1:g}\,\% + {v2:g} \times {c2:g}\,\%}}{{{v1:g} + {v2:g}}} = \frac{{{v1 * c1 / 100:g} + {v2 * c2 / 100:g}}}{{{v1 + v2:g}}} = {c:.4g}\,\%",
                                                    text=f"({v1 * c1 / 100:g} + {v2 * c2 / 100:g}) / {v1 + v2:g} = {c:.4g} %"), primary=True)
        res.add(T("Quantités"), item(latex=rf"\text{{{T('soluté')}}} : {(v1 * c1 + v2 * c2) / 100:g}\ \text{{{u}}},\quad \text{{{T('total')}}} : {v1 + v2:g}\ \text{{{u}}}",
                                     text=f"{T('soluté')}{colon()}{(v1 * c1 + v2 * c2) / 100:g} {u}, {T('total')}{colon()}{v1 + v2:g} {u}"))
        return True
    # time difference between two cities
    m = (re.search(r"d[eé]calage\s+horaire\s+(?:entre\s+)?(.+?)\s+(?:et|avec)\s+(.+)$", low)
         or re.search(r"(?:time\s+difference|time\s+zone\s+difference)\s+(?:between\s+)?(.+?)\s+(?:and|vs\.?)\s+(.+)$", low))
    if m:
        a_, b_ = m.group(1).strip(" ?"), m.group(2).strip(" ?")
        a_ = re.sub(r"^(?:la\s+ville\s+de\s+)", "", a_)
        za, zb = _CITY_TZ.get(a_), _CITY_TZ.get(b_)
        if not za or not zb:
            raise ParseError(T("Ville inconnue : %(v)s.", v=a_ if not za else b_))
        import datetime as dt
        from zoneinfo import ZoneInfo
        now = dt.datetime.now(dt.timezone.utc)
        oa, ob = now.astimezone(ZoneInfo(za)).utcoffset(), now.astimezone(ZoneInfo(zb)).utcoffset()
        diff = (oa - ob).total_seconds() / 3600
        res.volatile = True
        name_a, name_b = m.group(1).strip().title(), m.group(2).strip(" ?").title()
        res.interpretation(rf"\text{{{name_a}}} - \text{{{name_b}}}", f"{name_a} − {name_b}")
        h = abs(diff)
        hs = (f"{int(h)} h" if h == int(h) else _h_min(h))
        verdict = (T("%(a)s a %(h)s d'avance sur %(b)s.", a=name_a, h=hs, b=name_b) if diff > 0 else
                   T("%(a)s a %(h)s de retard sur %(b)s.", a=name_a, h=hs, b=name_b) if diff < 0 else T("Même heure à %(a)s et à %(b)s.", a=name_a, b=name_b))
        res.add(T("Décalage horaire"), note(verdict), primary=True)
        def fmt(o):
            hh = o.total_seconds() / 3600
            return "UTC" + ("+" if hh >= 0 else "−") + (f"{abs(hh):g}" if hh == int(hh) else _h_min(abs(hh)).replace(" ", ""))
        res.add(T("Heure locale"), [item(latex=rf"\text{{{name_a}}} : {now.astimezone(ZoneInfo(za)):%H:%M}\ (\text{{{fmt(oa)}}})", text=f"{name_a}{colon()}{now.astimezone(ZoneInfo(za)):%H:%M} ({fmt(oa)})"),
                                    item(latex=rf"\text{{{name_b}}} : {now.astimezone(ZoneInfo(zb)):%H:%M}\ (\text{{{fmt(ob)}}})", text=f"{name_b}{colon()}{now.astimezone(ZoneInfo(zb)):%H:%M} ({fmt(ob)})")])
        res.add(T("Remarque"), note(T("Décalage à la date d'aujourd'hui : il peut changer d'une heure avec l'heure d'été, qui ne commence pas partout le même jour.")))
        return True
    return False
