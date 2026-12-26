"""Small number-formatting helpers: Roman numerals, French and English number words (cardinals and ordinals)."""

from __future__ import annotations

_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
          (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def roman(n: int) -> str:
    if not 0 < n < 4000:
        raise ValueError("hors de l'intervalle 1–3999")
    out = []
    for value, sym in _ROMAN:
        while n >= value:
            out.append(sym)
            n -= value
    return "".join(out)


# ------------------------------------------------------------------ French

_UNITS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
          "onze", "douze", "treize", "quatorze", "quinze", "seize"]
_TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}
# million, milliard… are nouns, not numerals: they take an s, and stay apart even in the 1990 spelling
_FR_SCALES = [(10**15, "billiard"), (10**12, "billion"), (10**9, "milliard"), (10**6, "million")]
FR_MAX = 10**18


def _below_100(n: int, variant: str = "fr") -> list[str]:
    """The words of 0 < n < 100; "et" is a word of its own (vingt et un)."""
    if n <= 16:
        return [_UNITS[n]]
    if n < 20:
        return ["dix", _UNITS[n - 10]]
    tens, unit = divmod(n, 10)
    if tens == 7 and variant == "fr":           # soixante-dix, soixante et onze
        return ["soixante", "et", "onze"] if unit == 1 else ["soixante"] + _below_100(10 + unit)
    if tens == 9 and variant == "fr":           # quatre-vingt-dix
        return ["quatre", "vingt"] + _below_100(10 + unit)
    if tens == 8 and variant != "ch":           # quatre-vingts, quatre-vingt-un (no "et")
        return ["quatre", "vingts"] if unit == 0 else ["quatre", "vingt", _UNITS[unit]]
    word = _TENS.get(tens) or {7: "septante", 8: "huitante", 9: "nonante"}[tens]
    if unit == 0:
        return [word]
    if unit == 1:
        return [word, "et", "un"]
    return [word, _UNITS[unit]]


def _compound(words: list[str], reform: bool) -> str:
    """Words of a number below 100, joined: hyphens, but spaces around "et" in the traditional spelling."""
    if reform:
        return "-".join(words)
    return "-".join(words).replace("-et-", " et ")


def _below_1000(n: int, last: bool, reform: bool, variant: str) -> list[str]:
    """Chunks (joined later by spaces or hyphens) of 0 < n < 1000. ``last``: nothing but a noun (million…) or
    nothing at all follows, so that "cents" and "vingts" keep their s."""
    hundreds, rest = divmod(n, 100)
    chunks = []
    if hundreds:
        if hundreds > 1:
            chunks.append(_UNITS[hundreds])
        chunks.append("cents" if hundreds > 1 and rest == 0 and last else "cent")
    if rest:
        words = _below_100(rest, variant)
        if words[-1] == "vingts" and not last:
            words = words[:-1] + ["vingt"]
        chunks.append(_compound(words, reform))
    return chunks


def french_words(n: int, reform: bool = True, variant: str = "fr") -> str:
    """An integer in French words. ``reform``: 1990 spelling, hyphens between all numerals (deux-cent-trois,
    vingt-et-un) — million and milliard, nouns, stay apart; otherwise the traditional spelling (deux cent trois,
    vingt et un). ``variant``: "fr", "be" (septante, nonante) or "ch" (septante, huitante, nonante)."""
    if n == 0:
        return "zéro"
    if n < 0:
        return "moins " + french_words(-n, reform, variant)
    if n >= FR_MAX:
        raise ValueError("trop grand")
    parts = []                                  # (text, joined to the previous by a hyphen in the 1990 spelling)
    for value, name in _FR_SCALES:
        q, n = divmod(n, value)
        if q:
            parts.append((_join(_below_1000(q, True, reform, variant), reform), False))
            parts.append((name + ("s" if q > 1 else ""), False))
    q, n = divmod(n, 1000)
    if q:
        if q > 1:
            parts.append((_join(_below_1000(q, False, reform, variant), reform), True))
        parts.append(("mille", True))
    if n:
        parts.append((_join(_below_1000(n, True, reform, variant), reform), True))
    out = parts[0][0]
    for i in range(1, len(parts)):
        text, hyph = parts[i]
        glue = "-" if reform and hyph and parts[i - 1][1] else " "
        out += glue + text
    return out


def _join(chunks, reform):
    return ("-" if reform else " ").join(chunks)


def french_ordinal(n: int, reform: bool = True, variant: str = "fr", feminine: bool = False) -> str:
    """1 -> premier (première), 21 -> vingt-et-unième, 80 -> quatre-vingtième, 1000 -> millième."""
    if n <= 0:
        raise ValueError("ordinal")
    if n == 1:
        return "première" if feminine else "premier"
    w = french_words(n, reform, variant)
    if w.startswith("un ") and n >= 10**6:      # un million -> millionième
        w = w[3:]
    cut = max(w.rfind(" "), w.rfind("-")) + 1
    head, last = w[:cut], w[cut:]
    if last in ("cents", "vingts", "millions", "milliards", "billions", "billiards"):
        last = last[:-1]
    if last == "cinq":
        last = "cinqu"
    elif last == "neuf":
        last = "neuv"
    elif last.endswith("e"):
        last = last[:-1]
    return head + last + "ième"


# ------------------------------------------------------------------ English

_EN_UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
             "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
             "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_EN_SCALES = [(10**15, "quadrillion"), (10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand")]
EN_MAX = 10**18


def _en_below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    words = []
    if hundreds:
        words.append(_EN_UNITS[hundreds] + " hundred")
    if rest:
        if rest < 20:
            words.append(_EN_UNITS[rest])
        else:
            tens, unit = divmod(rest, 10)
            words.append(_EN_TENS[tens] + ("-" + _EN_UNITS[unit] if unit else ""))
    return " ".join(words)


def english_words(n: int) -> str:
    """Short-scale English number words: 1984 -> 'one thousand nine hundred eighty-four'."""
    if n < 0:
        return "minus " + english_words(-n)
    if n == 0:
        return "zero"
    words = []
    for value, name in _EN_SCALES:
        if n >= value:
            words.append(english_words(n // value) + " " + name)
            n %= value
    if n:
        words.append(_en_below_1000(n))
    return " ".join(words)


_EN_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth",
           "twelve": "twelfth"}


def english_ordinal(n: int) -> str:
    """21 -> twenty-first, 40 -> fortieth, 100 -> one hundredth."""
    if n <= 0:
        raise ValueError("ordinal")
    w = english_words(n)
    cut = max(w.rfind(" "), w.rfind("-")) + 1
    head, last = w[:cut], w[cut:]
    if last in _EN_ORD:
        last = _EN_ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return head + last
