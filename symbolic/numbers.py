"""Small number-formatting helpers: Roman numerals, French and English number words."""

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


_UNITS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
          "onze", "douze", "treize", "quatorze", "quinze", "seize"]
_TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def _below_100(n: int) -> str:
    if n <= 16:
        return _UNITS[n]
    if n < 20:
        return "dix-" + _UNITS[n - 10]
    tens, unit = divmod(n, 10)
    if tens in (7, 9):  # soixante-dix, quatre-vingt-dix
        base = "soixante" if tens == 7 else "quatre-vingt"
        rest = 10 + unit
        if tens == 7 and unit == 1:
            return "soixante-et-onze"
        return f"{base}-{_below_100(rest)}"
    if tens == 8:
        return "quatre-vingts" if unit == 0 else f"quatre-vingt-{_UNITS[unit]}"
    word = _TENS[tens]
    if unit == 0:
        return word
    if unit == 1:
        return f"{word}-et-un"
    return f"{word}-{_UNITS[unit]}"


def _below_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        if hundreds == 1:
            parts.append("cent")
        else:
            parts.append(f"{_UNITS[hundreds]}-cent" + ("s" if rest == 0 else ""))
    if rest:
        parts.append(_below_100(rest))
    return "-".join(parts)


_SCALES = [(10**12, "billion"), (10**9, "milliard"), (10**6, "million"), (1000, "mille")]


def french_words(n: int) -> str:
    """Write an integer in French words (1990 spelling reform: hyphens everywhere)."""
    if n == 0:
        return "zéro"
    if n < 0:
        return "moins " + french_words(-n)
    parts = []
    for value, name in _SCALES:
        q, n = divmod(n, value)
        if not q:
            continue
        if name == "mille":
            parts.append("mille" if q == 1 else f"{_group(q)}-mille")
        else:
            parts.append(f"{_group(q)}-{name}{'s' if q > 1 else ''}")
    if n:
        parts.append(_below_1000(n))
    words = "-".join(parts)
    # "quatre-vingts" and "deux-cents" lose their s when followed by another number word
    words = words.replace("quatre-vingts-mille", "quatre-vingt-mille")
    for k in range(2, 10):
        words = words.replace(f"{_UNITS[k]}-cents-mille", f"{_UNITS[k]}-cent-mille")
    return words


def _group(q: int) -> str:
    if q >= 1000:
        return french_words(q)
    return _below_1000(q)


_EN_UNITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
             "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
             "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_EN_SCALES = [(10**12, "trillion"), (10**9, "billion"), (10**6, "million"), (1000, "thousand")]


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
