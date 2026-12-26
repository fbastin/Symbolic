"""Numbers in words and letter games: numbers written out (decimals, amounts for a cheque, ordinals, 1990 or traditional
French spelling, Belgian and Swiss variants), Roman numerals asked the other way round and Roman arithmetic, Scrabble
scores, the NATO spelling alphabet, pangrams, letter sums (A = 1) and the longest common subsequence or substring."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from ..i18n import T, pick
from ..numbers import EN_MAX, FR_MAX, english_ordinal, english_words, french_ordinal, french_words, roman
from ..parsing import ParseError, strip_accents
from .common import _roman_parts, item, note


def _sep():
    return pick(" ; ", "; ")


def _quoted(s):
    return pick(f"« {s} »", f"“{s}”")


def _esc(s):
    """Text for \\text{}: LaTeX specials escaped."""
    return "".join("\\" + c if c in "#$%&_{}" else r"\textasciitilde{}" if c == "~" else r"\textasciicircum{}" if c == "^"
                   else r"\textbackslash{}" if c == "\\" else c for c in s)


def _qt(s):
    return r"\text{" + pick("« ", "“") + _esc(s) + pick(" »", "”") + "}"


def _payload(s):
    s = s.strip().rstrip(" ?!.")
    s = re.sub(r"^(?:(?:le|du|au)\s+(?:mot|texte|nom)|(?:la|de\s+la)\s+phrase|(?:the\s+)?(?:word|text|phrase|name|sentence))\s+",
               "", s, flags=re.I).strip()
    if len(s) >= 2 and s[0] in "«\"“'‘" and s[-1] in "»\"”'’":
        s = s[1:-1].strip()
    return s


# ================================================================== numbers in words

_NUM = r"(?P<pre>[$€£]\s?)?[-−]?\d[\d\s\u00a0\u202f'’.,]*"
_SUFFIX = r"(?P<ord>(?:e|è?me|ème|i[eè]me|er|re|ère|st|nd|rd|th)\b)?"
_CUR = (r"(?P<cur>€|\$|£|eur(?:os?)?\b|usd\b|dollars?\b|gbp\b|livres?(?:\s+sterling)?\b|pounds?(?:\s+sterling)?\b|chf\b|"
        r"francs?(?:\s+suisses?)?\b|swiss\s+francs?\b)?")
_IN_WORDS = r"(?:en\s+(?:toutes\s+)?lettres|en\s+mots|in\s+(?:full\s+)?words|written\s+out|spelled\s+out|en\s+ordinal|as\s+(?:an\s+)?ordinal)"
_OPTS = (r"(?P<opts>(?:\s*[,(]?\s*(?:en\s+belge|en\s+suisse|en\s+belgique|en\s+suisse\s+romande|belge|suisse|belgian|swiss|"
         r"(?:en\s+|selon\s+l'|à\s+l'|avec\s+l')?(?:ancienne\s+)?orthographe(?:\s+(?:traditionnelle|ancienne|classique|rectifi[ée]e|"
         r"de\s+1990|r[ée]form[ée]e|nouvelle))?|traditionnel(?:le)?|sans\s+traits?\s+d'union|avec\s+traits?\s+d'union)\s*\)?)*)")

_CURRENCIES = {
    # key: (FR singular, FR plural, FR cent singular, FR cents plural, feminine, EN singular, EN plural, EN cent, EN cents)
    "eur": ("euro", "euros", "centime", "centimes", False, "euro", "euros", "cent", "cents"),
    "usd": ("dollar", "dollars", "cent", "cents", False, "dollar", "dollars", "cent", "cents"),
    "gbp": ("livre", "livres", "penny", "pence", True, "pound", "pounds", "penny", "pence"),
    "chf": ("franc", "francs", "centime", "centimes", False, "franc", "francs", "centime", "centimes"),
}


def _currency(s):
    if not s:
        return None
    s = s.lower()
    if s in ("€",) or s.startswith("eur"):
        return "eur"
    if s == "$" or s.startswith(("usd", "dollar")):
        return "usd"
    if s == "£" or s.startswith(("gbp", "livre", "pound")):
        return "gbp"
    return "chf"


def parse_amount(s, lang):
    """« 1 234,56 », "1,234.56", « 3,75 », « 1'234.5 » -> Decimal (None when it is not a number)."""
    s = s.strip().replace("−", "-")
    neg = s.startswith("-")
    s = re.sub(r"[\s\u00a0\u202f'’]", "", s.lstrip("-"))
    if not s or not re.fullmatch(r"[\d.,]+", s) or not s[0].isdigit() or not s[-1].isdigit():
        return None
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(",", ".")
    elif "," in s:
        if lang == "en" and re.fullmatch(r"\d{1,3}(?:,\d{3})+", s):
            s = s.replace(",", "")
        elif s.count(",") > 1:
            return None
        else:
            s = s.replace(",", ".")
    elif s.count(".") > 1:
        if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
            s = s.replace(".", "")
        elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+\.\d+", s):         # 1,234.56 after the query cleaning: 1.234.56
            head, _, tail = s.rpartition(".")
            s = head.replace(".", "") + "." + tail
        else:
            return None
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    return -v if neg else v


_FR_FRACTIONS = ["dixième", "centième", "millième", "dix-millième", "cent-millième", "millionième"]
_EN_FRACTIONS = ["tenth", "hundredth", "thousandth", "ten-thousandth", "hundred-thousandth", "millionth"]


def _decimal_parts(v):
    """Decimal -> (sign, integer part, digits after the point as typed)."""
    sign, digits, exp = v.as_tuple()
    s = format(abs(v), "f")
    whole, _, frac = s.partition(".")
    return ("-" if sign else ""), int(whole), frac


def _fr_number(v, reform, variant):
    sign, whole, frac = _decimal_parts(v)
    words = french_words(whole, reform, variant)
    if sign:
        words = "moins " + words
    if not frac:
        return words, None
    zeros = len(frac) - len(frac.lstrip("0"))
    rest = frac.lstrip("0")
    after = " ".join(["zéro"] * zeros + ([french_words(int(rest), reform, variant)] if rest else []))
    read = f"{words} virgule {after}"
    frac_read = None
    if len(frac) <= 6 and int(frac):
        k = int(frac)
        name = _FR_FRACTIONS[len(frac) - 1] + ("s" if k > 1 else "")
        unit = "unité" if whole == 1 else "unités"
        head = (("moins " if sign else "") + f"{french_words(whole, reform, variant)} {unit} et ") if whole else ("moins " if sign else "")
        frac_read = f"{head}{french_words(k, reform, variant)} {name}"
    return read, frac_read


def _en_number(v):
    sign, whole, frac = _decimal_parts(v)
    words = ("minus " if sign else "") + english_words(whole)
    if not frac:
        return words, None
    digits = " ".join(english_words(int(d)) for d in frac)
    read = f"{words} point {digits}"
    frac_read = None
    if len(frac) <= 6 and int(frac):
        k = int(frac)
        name = _EN_FRACTIONS[len(frac) - 1] + ("s" if k > 1 else "")
        head = (("minus " if sign else "") + f"{english_words(whole)} and ") if whole else ("minus " if sign else "")
        frac_read = f"{head}{english_words(k)} {name}"
    return read, frac_read


def _feminine(words):
    """vingt-et-un -> vingt-et-une, un -> une (before a feminine noun: livre)."""
    return re.sub(r"(^|[\s-])un$", r"\1une", words)


def _fr_amount(v, cur, reform, variant):
    fs, fp, cs, cp, fem, *_ = _CURRENCIES[cur]
    sign, whole, frac = _decimal_parts(v)
    cents = int((frac + "00")[:2]) if frac else 0
    parts = []
    if whole or not cents:
        w = french_words(whole, reform, variant)
        if fem:
            w = _feminine(w)
        noun = fs if whole in (0, 1) else fp
        if whole >= 10**6 and whole % 10**6 == 0:
            noun = (" d'" if noun[0] in "aeiou" else " de ") + noun      # un million d'euros
        else:
            noun = " " + noun
        parts.append(w + noun)
    if cents:
        c = french_words(cents, reform, variant)
        parts.append(f"{c} {cs if cents == 1 else cp}")
    return ("moins " if sign else "") + " et ".join(parts)


def _en_amount(v, cur):
    *_, es, ep, cs, cp = _CURRENCIES[cur]
    sign, whole, frac = _decimal_parts(v)
    cents = int((frac + "00")[:2]) if frac else 0
    parts = []
    if whole or not cents:
        parts.append(f"{english_words(whole)} {es if whole == 1 else ep}")
    if cents:
        parts.append(f"{english_words(cents)} {cs if cents == 1 else cp}")
    words = ("minus " if sign else "") + " and ".join(parts)
    cheque = f"{english_words(whole)[0].upper() + english_words(whole)[1:]} and {cents:02d}/100 {ep}"
    return words, cheque


def _options(opts, q):
    low = (opts or "").lower() + " " + q.lower()
    variant = "ch" if re.search(r"suisse|swiss", low) else "be" if re.search(r"belg", low) else "fr"
    reform = not re.search(r"traditionnel|ancienne|classique|sans\s+traits?", low)
    return reform, variant


def _numbers_in_words(q, low, res):
    s = q.strip().rstrip(" ?.").replace("’", "'")
    m = (re.match(rf"^(?:[eé]crire|écris|ecris|[eé]crivez|write(?:\s+out)?|spell(?:\s+out)?|comment\s+(?:s'[eé]crit|[eé]crire|écrit-on))\s+"
                  rf"(?:le\s+nombre\s+|the\s+number\s+|la\s+somme\s+(?:de\s+)?|the\s+amount\s+(?:of\s+)?)?(?P<num>{_NUM}?)\s*{_SUFFIX}\s*{_CUR}"
                  rf"(?:\s+{_IN_WORDS})?{_OPTS}$", s, re.I)
         or re.match(rf"^(?P<num>{_NUM}?)\s*{_SUFFIX}\s*{_CUR}\s+{_IN_WORDS}{_OPTS}$", s, re.I)
         or re.match(rf"^(?:le\s+)?(?:nombre|montant|somme|chiffre|amount|number)\s+{_IN_WORDS}\s*(?:de\s+|of\s+|:\s*)?(?P<num>{_NUM}?)\s*"
                     rf"{_SUFFIX}\s*{_CUR}{_OPTS}$", s, re.I)
         or re.match(rf"^(?:(?:the\s+)?ordinal\s+(?:of\s+|for\s+)?|(?:l')?ordinal\s+de\s+)(?P<num>\d+){_SUFFIX}\s*{_CUR}{_OPTS}$", s, re.I))
    if not m:
        return False
    lang = pick("fr", "en")
    explicit_words = bool(re.search(_IN_WORDS, s, re.I)) or bool(re.match(r"^(?:[eé]cri|écri|write|spell|comment)", s, re.I))
    ordinal_asked = bool(m.group("ord")) or bool(re.search(r"ordinal", s, re.I))
    if not explicit_words and not ordinal_asked:
        return False
    raw = m.group("num")
    if not raw or not raw.strip():
        return False
    raw = re.sub(r"^[$€£]\s?", "", raw)
    v = parse_amount(raw, lang)
    if v is None:
        return False
    cur_raw = m.group("cur") or (m.groupdict().get("pre") or "").strip()
    cur = _currency(cur_raw)
    opts = m.group("opts") or ""
    reform, variant = _options(opts, "")
    has_opts = bool(opts.strip())
    integer = v == v.to_integral_value() and "." not in format(v, "f")
    big = FR_MAX if lang == "fr" else EN_MAX
    if abs(v) >= big:
        raise ParseError(T("Nombre trop grand : jusqu'à 10^18 − 1."))
    shown = _fmt(v, lang)
    if ordinal_asked:
        if not integer or v <= 0:
            raise ParseError(T("Un ordinal se forme sur un entier positif."))
        return _ordinal_answer(res, int(v), m.group("ord") or "", reform, variant, lang)
    if cur:
        return _amount_answer(res, v, cur, shown, cur_raw, reform, variant, lang)
    if integer and not has_opts:
        if re.match(r"^(?:le\s+)?(?:nombre|montant|somme|chiffre|amount|number)\s", s, re.I) or abs(v) >= 10**15:
            from .generic import number_pods       # « nombre en lettres 1984 »: the same answer as « 1984 en lettres »
            import sympy as sp
            number_pods(sp.Integer(int(v)), str(int(v)), res, primary="words")
            return True
        return False                             # « 1984 en lettres »: the number tools answer
    return _number_answer(res, v, shown, reform, variant, has_opts, lang)


def _fmt(v, lang):
    """1234.56 -> « 1 234,56 » (French: narrow spaces, decimal comma) or "1,234.56"."""
    sign, whole, frac = _decimal_parts(v)
    grouped = f"{whole:,}"
    if lang == "fr":
        return sign + grouped.replace(",", "\u202f") + ("," + frac if frac else "")
    return sign + grouped + ("." + frac if frac else "")


def _convention_note(reform, variant):
    parts = []
    if reform:
        parts.append(T("Orthographe rectifiée de 1990 : traits d'union entre tous les numéraux (million et milliard, des noms, "
                       "restent séparés) ; l'orthographe traditionnelle reste correcte."))
    else:
        parts.append(T("Orthographe traditionnelle : traits d'union entre dizaines et unités seulement, sauf autour de « et »."))
    if variant == "be":
        parts.append(T("Usage belge : septante (70) et nonante (90) ; quatre-vingts (80) comme en France."))
    elif variant == "ch":
        parts.append(T("Usage suisse romand : septante, huitante et nonante (huitante surtout dans les cantons de Vaud, du Valais "
                       "et de Fribourg)."))
    return note(" ".join(parts))


def _number_answer(res, v, shown, reform, variant, has_opts, lang):
    res.interpretation(r"\text{" + _esc(T("%(n)s en toutes lettres", n=shown)) + "}", T("%(n)s en toutes lettres", n=shown))
    if lang == "en":
        read, frac_read = _en_number(v)
        items = [note(read)]
        if frac_read:
            items.append(note(frac_read) | {"caption": "read as a fraction"})
        res.add("In words", items, primary=True)
        res.add("Conventions", note("Digits after the point are read one by one; in American usage \"and\" is kept for the "
                                    "decimal point (three and seventy-five hundredths)."))
        return True
    read, frac_read = _fr_number(v, reform, variant)
    items = [note(read)]
    if frac_read:
        items.append(note(frac_read) | {"caption": T("lecture en fractions décimales")})
    res.add(T("En toutes lettres"), items, primary=True)
    other = _fr_number(v, not reform, variant)[0]
    if other != read:
        res.add(T("Autre orthographe"), note(other) | {"caption": T("orthographe traditionnelle") if reform else T("orthographe rectifiée (1990)")})
    if variant == "fr" and not has_opts:
        be = _fr_number(v, reform, "be")[0]
        ch = _fr_number(v, reform, "ch")[0]
        if be != read or ch != read:
            rows = [note(be) | {"caption": T("en Belgique")}]
            if ch != be:
                rows.append(note(ch) | {"caption": T("en Suisse romande")})
            res.add(T("Variantes régionales"), rows)
    res.add(T("Convention"), _convention_note(reform, variant))
    return True


def _amount_answer(res, v, cur, shown, cur_raw, reform, variant, lang):
    sign, whole, frac = _decimal_parts(v)
    if len(frac) > 2 and int(frac[2:]):
        raise ParseError(T("Une somme d'argent a au plus deux chiffres après la virgule."))
    label = f"{cur_raw}{shown}" if lang == "en" and cur_raw in ("$", "€", "£") else f"{shown} {cur_raw}".strip()
    res.interpretation(r"\text{" + _esc(T("%(n)s en toutes lettres", n=label)) + "}", T("%(n)s en toutes lettres", n=label))
    if lang == "en":
        words, cheque = _en_amount(v, cur)
        res.add("In words", note(words), primary=True)
        res.add("On a check", note(cheque) | {"caption": "the usual check format, cents as a fraction of 100"})
        res.add("Note", note("On a check, the amount in words prevails if it differs from the amount in figures."))
        return True
    words = _fr_amount(v, cur, reform, variant)
    res.add(T("En toutes lettres"), note(words), primary=True)
    other = _fr_amount(v, cur, not reform, variant)
    if other != words:
        res.add(T("Autre orthographe"), note(other) | {"caption": T("orthographe traditionnelle") if reform else T("orthographe rectifiée (1990)")})
    res.add(T("Sur un chèque"), note(T("En cas de différence, la somme écrite en toutes lettres l'emporte sur la somme en chiffres.")))
    res.add(T("Convention"), _convention_note(reform, variant))
    return True


def _ordinal_answer(res, n, suffix, reform, variant, lang):
    if lang == "en":
        w = english_ordinal(n)
        abbr = f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
        res.interpretation(rf"\text{{ordinal of {n}}}", f"ordinal of {n}")
        res.add("Ordinal in words", note(w), primary=True)
        res.add("Abbreviation", item(latex=rf"\text{{{abbr}}}", text=abbr))
        res.add("Cardinal", note(english_words(n)))
        return True
    fem = suffix.lower() in ("re", "ère") and n == 1
    w = french_ordinal(n, reform, variant, feminine=fem)
    abbr_tex = (r"1^{\text{re}}" if fem else r"1^{\text{er}}") if n == 1 else rf"{n}^{{\text{{e}}}}"
    abbr = ("1re" if fem else "1er") if n == 1 else f"{n}e"
    res.interpretation(r"\text{" + T("ordinal de %(n)s", n=n) + "}", T("ordinal de %(n)s", n=n))
    res.add(T("Ordinal en toutes lettres"), note(w), primary=True)
    other = french_ordinal(n, not reform, variant, feminine=fem)
    if other != w:
        res.add(T("Autre orthographe"), note(other) | {"caption": T("orthographe traditionnelle") if reform else T("orthographe rectifiée (1990)")})
    res.add(T("Abréviation"), item(latex=abbr_tex, text=abbr,
                                   caption=T("et non « %(a)s » ni « %(b)s »", a=f"{n}ème", b=f"{n}ième") if n > 1 else None))
    res.add(T("Cardinal"), note(french_words(n, reform, variant)))
    return True


# ================================================================== Roman numerals: the other way round, arithmetic

_ROMAN_OK = re.compile(r"^M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


def _roman_requests(q, low, res):
    s = low.strip().rstrip(" ?.")
    m = (re.match(r"^(?:(?:en\s+)?chiffres\s+romains|(?:en\s+)?num[ée]ration\s+romaine|(?:in\s+)?roman\s+numerals?|roman)\s*(?:de\s+|du\s+nombre\s+|pour\s+|"
                  r"for\s+|of\s+|:\s*)?(\d+)$", s)
         or re.match(r"^(\d+)\s+(?:roman\s+numerals?|as\s+(?:a\s+)?roman\s+numerals?)$", s)
         or re.match(r"^(?:comment\s+(?:s'[eé]crit|[eé]crire|écrit-on)|how\s+(?:do\s+you\s+write|to\s+write|is)|write)\s+(\d+)\s+"
                     r"(?:en\s+chiffres\s+romains|en\s+romain|in\s+roman\s+numerals?|written\s+in\s+roman\s+numerals?)$", s))
    if m:
        n = int(m.group(1))
        if not 0 < n < 4000:
            raise ParseError(T("Les chiffres romains ne s'écrivent que de 1 à 3999."))
        from .generic import number_pods
        import sympy as sp
        number_pods(sp.Integer(n), str(n), res, primary="roman")
        return True
    m = re.match(r"^\s*([MDCLXVI]+)\s*([+\-*×/÷]|fois|plus|moins|times|minus)\s*([MDCLXVI]+)\s*(?:=\s*\??)?$", q.strip().rstrip(" ?"))
    if not m:
        return False
    a, op, b = m.group(1), m.group(2), m.group(3)
    if max(len(a), len(b)) < 2 or not (_ROMAN_OK.match(a) and _ROMAN_OK.match(b)):
        return False
    x, y = sum(v for _, v in _roman_parts(a)), sum(v for _, v in _roman_parts(b))
    sym = {"fois": "*", "times": "*", "×": "*", "plus": "+", "moins": "-", "minus": "-", "÷": "/"}.get(op, op)
    shown = {"*": r"\times", "/": r"\div", "+": "+", "-": "-"}[sym]
    shown_t = {"*": "×", "/": "÷", "+": "+", "-": "−"}[sym]
    if sym == "+":
        r, rem = x + y, None
    elif sym == "-":
        r, rem = x - y, None
    elif sym == "*":
        r, rem = x * y, None
    else:
        r, rem = divmod(x, y)
    res.interpretation(rf"\mathrm{{{a}}} {shown} \mathrm{{{b}}}", f"{a} {shown_t} {b}")
    calc = f"{x} {shown_t} {y} = {r}" + ((pick(" reste ", " remainder ") + str(rem)) if rem else "")
    calc_t = rf"{x} {shown} {y} = {r}" + (rf"\ \text{{{T('reste')}}}\ {rem}" if rem else "")
    if 0 < r < 4000:
        rr = roman(r)
        res.add(T("Résultat"), item(latex=rf"\mathrm{{{rr}}}" + (rf"\ \text{{{T('reste')}}}\ \mathrm{{{roman(rem)}}}" if rem else ""),
                                    text=rr + ((pick(" reste ", " remainder ") + roman(rem)) if rem else "")), primary=True)
    else:
        res.add(T("Résultat"), item(latex=str(r), text=str(r)), primary=True)
        res.add(T("Remarque"), note(T("Le résultat n'a pas d'écriture romaine usuelle (seulement de 1 à 3999 ; pas de zéro ni de "
                                      "nombres négatifs).")))
    res.add(T("Calcul"), [item(latex=rf"\mathrm{{{a}}} = {x},\quad \mathrm{{{b}}} = {y}", text=f"{a} = {x}, {b} = {y}"),
                          item(latex=calc_t, text=calc)])
    return True


def _letter_items(letters, vals, tail_tex="", tail_text=""):
    """A letter-value table (8 columns, 4 on a phone) and the sum of the values (on several lines on a phone)."""
    def table(width):
        rows = [range(i, min(i + width, len(letters))) for i in range(0, len(letters), width)]
        return r"\begin{array}{" + "c" * min(len(letters), width) + "}" + r" \\ ".join(
            " & ".join(rf"\mathrm{{{letters[k]}}}_{{{vals[k]}}}" for k in row) for row in rows) + r"\end{array}"
    tab = item(latex=table(8), text=" ".join(f"{c}{v}" for c, v in zip(letters, vals)))
    tab["narrow"] = table(4)
    total = sum(vals)
    terms = " + ".join(map(str, vals))
    line = item(latex=terms + (f" = {total}" if len(vals) > 1 else "") + tail_tex, text=terms + f" = {total}" + tail_text)
    if len(vals) > 5 or tail_tex:
        groups = [" + ".join(map(str, vals[i:i + 5])) for i in range(0, len(vals), 5)]
        line["narrow"] = r"\begin{aligned}&" + r" \\ &+ ".join(groups) + rf" \\ &= {total}" + \
            (r" \\ &" + tail_tex.lstrip(",").replace(r"\quad", "").strip() if tail_tex else "") + r"\end{aligned}"
    return [tab, line]


# ================================================================== Scrabble

_SCRABBLE_FR = {**dict.fromkeys("AEILNORSTU", 1), **dict.fromkeys("DGM", 2), **dict.fromkeys("BCP", 3), **dict.fromkeys("FHV", 4),
                **dict.fromkeys("JQ", 8), **dict.fromkeys("KWXYZ", 10)}
_SCRABBLE_EN = {**dict.fromkeys("AEILNORSTU", 1), **dict.fromkeys("DG", 2), **dict.fromkeys("BCMP", 3),
                **dict.fromkeys("FHVWY", 4), "K": 5, **dict.fromkeys("JX", 8), **dict.fromkeys("QZ", 10)}
_TILES_FR = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [9, 2, 2, 3, 15, 2, 2, 2, 8, 1, 1, 5, 3, 6, 6, 2, 1, 6, 6, 6, 6, 2, 1, 1, 1, 1]))
_TILES_EN = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", [9, 2, 2, 4, 12, 2, 3, 2, 9, 1, 1, 4, 2, 6, 8, 2, 1, 6, 4, 6, 4, 2, 2, 1, 2, 1]))


def _scrabble(q, low, res):
    if "scrabble" not in low:
        return False
    s = q.strip().rstrip(" ?.")
    m = (re.match(r"^(?:quel\s+est\s+le\s+)?(?:score|valeur|points?|nombre\s+de\s+points)\s+(?:au\s+|du\s+|de\s+)?scrabble"
                  r"(?:\s+(?:fran[cç]ais|anglais|en\s+fran[cç]ais|en\s+anglais))?\s+(?:de|du\s+mot|pour|d')\s*(?P<w>.+?)(?P<opt>\s*[,(].*)?$", s, re.I)
         or re.match(r"^(?:combien\s+(?:vaut|rapporte|fait)|how\s+much\s+is|how\s+many\s+points\s+is|what\s+is)\s+(?P<w>.+?)\s+"
                     r"(?:au\s+scrabble|worth\s+in\s+scrabble|in\s+scrabble|worth\s+at\s+scrabble)(?P<opt>\s*[,(].*)?$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:(?:english|french)\s+)?scrabble\s+(?:score|value|points)\s+(?:of|for)\s+(?:the\s+word\s+)?(?P<w>.+?)"
                     r"(?P<opt>\s*[,(].*)?$", s, re.I)
         or re.match(r"^(?P<w>[^\s,()]+)\s+(?:au\s+scrabble|scrabble\s+score|en\s+points\s+au\s+scrabble)(?P<opt>\s*[,(].*)?$", s, re.I))
    if not m:
        return False
    word = _payload(m.group("w"))
    opt = (m.group("opt") or "").lower() + " " + low
    letters = re.sub(r"[^A-Z]", "", strip_accents(word.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae")).upper())
    if not letters or len(letters) > 30:
        raise ParseError(T("Donnez un mot de 30 lettres au plus, par ex. « score au Scrabble de whisky »."))
    english = bool(re.search(r"anglais|english", opt)) or (pick("fr", "en") == "en" and not re.search(r"fran[cç]ais|french", opt))
    values, tiles = (_SCRABBLE_EN, _TILES_EN) if english else (_SCRABBLE_FR, _TILES_FR)
    mult = 3 if re.search(r"triple|compte\s+triple|mot\s+triple|×\s*3|x\s*3", opt) else 2 if re.search(r"double|compte\s+double|×\s*2|x\s*2", opt) else 1
    pts = [values[c] for c in letters]
    base = sum(pts)
    total = base * mult
    edition = pick("valeurs anglaises", "English values") if english else pick("valeurs françaises", "French values")
    res.interpretation(r"\text{" + _esc(T("score au Scrabble de %(w)s", w=_quoted(word))) + "}",
                       T("score au Scrabble de %(w)s", w=_quoted(word)))
    res.add(T("Score"), item(latex=rf"{total}\ \text{{{T('points')}}}", text=T("%(n)s points", n=total),
                             caption=edition + (pick(", mot compte ", ", word score ×") + (pick("double", "2") if mult == 2 else pick("triple", "3"))
                                                if mult > 1 else "")), primary=True)
    res.add(T("Lettre par lettre"), _letter_items(letters, pts, rf",\quad {base} \times {mult} = {total}" if mult > 1 else "",
                                                  f", {base} × {mult} = {total}" if mult > 1 else ""))
    notes = []
    need = {c: letters.count(c) - tiles[c] for c in set(letters) if letters.count(c) > tiles[c]}
    if need:
        k = sum(need.values())
        notes.append(T("Le sac ne contient pas assez de %(l)s : il faudrait %(k)s joker(s) (valeur 0), sur 2.",
                       l=", ".join(sorted(need)), k=k) if k <= 2 else T("Mot impossible à poser avec un seul sac (%(l)s en trop).", l=", ".join(sorted(need))))
    if len(letters) >= 7:
        notes.append(T("Bonus de 50 points (non compté) si les 7 lettres du chevalet sont posées en un coup."))
    notes.append(T("Sans les cases lettre compte double ou triple ; ajoutez « mot compte double » ou « mot compte triple » pour une case mot."))
    res.add(T("Remarques"), [note(n) for n in notes])
    return True


# ================================================================== NATO spelling alphabet

_NATO = {"A": "Alfa", "B": "Bravo", "C": "Charlie", "D": "Delta", "E": "Echo", "F": "Foxtrot", "G": "Golf", "H": "Hotel",
         "I": "India", "J": "Juliett", "K": "Kilo", "L": "Lima", "M": "Mike", "N": "November", "O": "Oscar", "P": "Papa",
         "Q": "Quebec", "R": "Romeo", "S": "Sierra", "T": "Tango", "U": "Uniform", "V": "Victor", "W": "Whiskey", "X": "X-ray",
         "Y": "Yankee", "Z": "Zulu", "0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six",
         "7": "Seven", "8": "Eight", "9": "Nine"}


def _nato(q, low, res):
    if not re.search(r"otan|nato|alphabet\s+(?:radio|phon[ée]tique|international|a[ée]ronautique|icao|oaci)|phonetic\s+alphabet|"
                     r"radio\s+alphabet|spelling\s+alphabet|[ée]pel", low):
        return False
    s = q.strip().rstrip(" ?.")
    alpha = (r"(?:l'|the\s+)?(?:alphabet\s+(?:de\s+l'otan|otan|radio|phon[ée]tique(?:\s+(?:de\s+l'otan|otan|international|de\s+l'oaci))?|"
             r"international|a[ée]ronautique|icao|oaci)|(?:nato|icao|radio|spelling|international)\s+(?:phonetic\s+|spelling\s+)?alphabet|"
             r"phonetic\s+alphabet|nato|otan)")
    m = (re.match(rf"^{alpha}\s*(?:de|du\s+mot|pour|for|of|:)?\s*(?P<w>.+)$", s, re.I)
         or re.match(rf"^(?:[ée]peler|épelle[rz]?|spell(?:\s+out)?|[eé]crire|write|convert(?:ir)?|traduire|translate)\s+(?P<w>.+?)\s+"
                     rf"(?:en|in|with|avec|using|into|to|dans)\s+{alpha}$", s, re.I)
         or re.match(rf"^(?P<w>.+?)\s+(?:en|in|into|to|dans)\s+{alpha}$", s, re.I))
    if not m:
        return False
    word = _payload(m.group("w"))
    if re.fullmatch(alpha, word, re.I) or not word:
        return False
    chars = [c for c in strip_accents(word.replace("œ", "oe").replace("æ", "ae")).upper() if not c.isspace()]
    if not chars or len(chars) > 40 or not all(c in _NATO or c in "-'’." for c in chars):
        return False
    codes = [(c, _NATO[c]) for c in chars if c in _NATO]
    res.interpretation(r"\text{" + _esc(T("alphabet de l'OTAN : %(w)s", w=_quoted(word))) + "}",
                       T("alphabet de l'OTAN : %(w)s", w=_quoted(word)))
    line = " ".join(w for _, w in codes)
    res.add(T("Épellation"), item(latex=r"\text{" + line + "}", text=line), primary=True)
    rows = r"\begin{array}{c|l}" + r" \\ ".join(rf"\mathrm{{{c}}} & \text{{{w}}}" for c, w in dict.fromkeys(codes)) + r"\end{array}"
    res.add(T("Lettre par lettre"), item(latex=rows, text=_sep().join(f"{c} {w}" for c, w in dict.fromkeys(codes))))
    res.add(T("Remarques"), note(T("Graphies officielles de l'OACI : « Alfa » et « Juliett » ; les chiffres se prononcent aussi "
                                   "« Tree », « Fower », « Fife » et « Niner » à la radio.")))
    return True


# ================================================================== pangrams

def _pangram(q, low, res):
    if not re.search(r"pangram", low):
        return False
    s = q.strip().rstrip(" ?.").strip()
    m = (re.match(r"^(?:is|est[- ]ce\s+que)\s+(?P<w>.+?)\s+(?:is\s+)?(?:est\s+)?(?:a|un)\s+pangram(?:me)?$", s, re.I)
         or re.match(r"^(?P<w>.+?)\s+(?:est[- ](?:il|elle|ce)|is\s+(?:it|this))\s+(?:a|un)\s+pangram(?:me)?$", s, re.I)
         or re.match(r"^(?:est[- ]ce\s+un\s+pangramme|is\s+(?:this|it)\s+a\s+pangram|pangram(?:me)?|v[ée]rifier\s+(?:le\s+)?pangramme|"
                     r"check\s+(?:the\s+)?pangram)(?![a-zà-ÿ])\s*:?\s*(?P<w>.+)$", s, re.I))
    if not m:
        return False
    text = _payload(m.group("w"))
    letters = set(re.sub(r"[^A-Z]", "", strip_accents(text.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae")).upper()))
    if not letters:
        return False
    missing = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in letters]
    n = sum(1 for c in text if c.isalpha())
    res.interpretation(r"\text{" + _esc(T("%(w)s est-il un pangramme ?", w=_quoted(text))) + "}",
                       T("%(w)s est-il un pangramme ?", w=_quoted(text)))
    if missing:
        res.add(T("Réponse"), note(T("Non : il manque %(k)s lettre(s) : %(l)s.", k=len(missing), l=", ".join(missing))), primary=True)
    else:
        res.add(T("Réponse"), note(T("Oui : les 26 lettres y sont, en %(n)s lettres.", n=n)), primary=True)
    res.add(T("Remarque"), note(T("Un pangramme contient chacune des 26 lettres au moins une fois ; accents et ligatures comptent "
                                  "pour la lettre de base (é pour e, œ pour o et e).")))
    return True


# ================================================================== letter sums (A = 1 … Z = 26)

def _letter_sum(q, low, res):
    s = q.strip().rstrip(" ?.")
    m = (re.match(r"^(?:la\s+)?(?:somme|valeur)\s+(?:des\s+lettres|alphab[ée]tique|alphanum[ée]rique|num[ée]rique\s+des\s+lettres)\s+"
                  r"(?:de|du\s+mot|d')\s*(?P<w>.+?)(?:\s*\(\s*a\s*=\s*1\s*\))?$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:letter\s+(?:sum|value)|alphabet(?:ic)?\s+(?:sum|value)|alphanumeric\s+value|word\s+value|"
                     r"sum\s+of\s+(?:the\s+)?letters)\s+(?:of|for|in)\s+(?:the\s+word\s+)?(?P<w>.+?)(?:\s*\(\s*a\s*=\s*1\s*\))?$", s, re.I)
         or re.match(r"^(?:(?:la\s+)?valeur\s+(?:num[ée]rique\s+)?(?:de|du\s+mot|d')|(?:the\s+)?(?:numeric(?:al)?\s+)?value\s+of)\s*"
                     r"(?P<w>.+?)\s*\(\s*a\s*=\s*1\s*\)$", s, re.I))
    if not m:
        return False
    word = _payload(m.group("w"))
    letters = re.sub(r"[^A-Z]", "", strip_accents(word.replace("œ", "oe").replace("æ", "ae")).upper())
    if not letters or len(letters) > 60:
        return False
    vals = [ord(c) - 64 for c in letters]
    total = sum(vals)
    res.interpretation(r"\text{" + _esc(T("somme des lettres de %(w)s (A = 1, …, Z = 26)", w=_quoted(word))) + "}",
                       T("somme des lettres de %(w)s (A = 1, …, Z = 26)", w=_quoted(word)))
    res.add(T("Somme"), item(latex=str(total), text=str(total)), primary=True)
    res.add(T("Lettre par lettre"), _letter_items(letters, vals))
    res.add(T("Autres mesures"), note(T("Racine numérique de la somme : %(r)s ; nombre de lettres : %(n)s.",
                                        r=(total - 1) % 9 + 1, n=len(letters))))
    return True


# ================================================================== longest common subsequence and substring

def _lcs(q, low, res):
    s = q.strip().rstrip(" ?.")
    m = (re.match(r"^(?:la\s+)?plus\s+longue\s+(?P<k>sous[- ]s[ée]quence|sous[- ]cha[iî]ne|sous[- ]mot)\s+commune\s+(?:de|à|a|entre)\s+"
                  r"(?P<a>\S+?),?\s+(?:et\s+|,\s*)?(?P<b>\S+)$", s, re.I)
         or re.match(r"^(?:the\s+)?longest\s+common\s+(?P<k>subsequence|substring|subword)\s+(?:of|between|for)\s+(?P<a>\S+?),?\s+"
                     r"(?:and\s+|,\s*)?(?P<b>\S+)$", s, re.I)
         or re.match(r"^(?P<k>lcs|plsc)\s*(?:\(\s*(?P<a2>[^,()\s]+)\s*,\s*(?P<b2>[^,()\s]+)\s*\)|\s+(?:de\s+|of\s+)?(?P<a3>\S+?),?\s+"
                     r"(?:et\s+|and\s+)?(?P<b3>\S+))$", s, re.I))
    if not m:
        return False
    a = _payload(m.groupdict().get("a") or m.groupdict().get("a2") or m.groupdict().get("a3") or "")
    b = _payload(m.groupdict().get("b") or m.groupdict().get("b2") or m.groupdict().get("b3") or "")
    if not a or not b:
        return False
    if len(a) > 200 or len(b) > 200:
        raise ParseError(T("Donnez deux mots de 200 caractères au plus."))
    substring = bool(re.search(r"cha[iî]ne|mot|string|word", m.group("k"), re.I))
    if substring:
        best, end = 0, 0
        prev = [0] * (len(b) + 1)
        for i in range(1, len(a) + 1):
            cur = [0] * (len(b) + 1)
            for j in range(1, len(b) + 1):
                if a[i - 1] == b[j - 1]:
                    cur[j] = prev[j - 1] + 1
                    if cur[j] > best:
                        best, end = cur[j], i
            prev = cur
        found = a[end - best:end]
        title = T("plus longue sous-chaîne commune")
    else:
        L = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
        for i in range(len(a) - 1, -1, -1):
            for j in range(len(b) - 1, -1, -1):
                L[i][j] = L[i + 1][j + 1] + 1 if a[i] == b[j] else max(L[i + 1][j], L[i][j + 1])
        out, i, j = [], 0, 0
        while i < len(a) and j < len(b):
            if a[i] == b[j]:
                out.append(a[i])
                i, j = i + 1, j + 1
            elif L[i + 1][j] >= L[i][j + 1]:
                i += 1
            else:
                j += 1
        found, best = "".join(out), L[0][0]
        title = T("plus longue sous-séquence commune")
    res.interpretation(r"\text{" + _esc(title) + r"}\left(" + _qt(a) + r",\ " + _qt(b) + r"\right)",
                       f"{title}({_quoted(a)}, {_quoted(b)})")
    res.add(T("Longueur"), item(latex=str(best), text=str(best)), primary=True)
    if best:
        res.add(T("Exemple"), item(latex=r"\texttt{" + _esc(found) + "}", text=found,
                                   caption=None if substring else T("une solution parmi d'autres possibles")))
    if substring:
        res.add(T("Définition"), note(T("Une sous-chaîne est faite de caractères consécutifs ; une sous-séquence garde l'ordre mais "
                                        "peut sauter des caractères.")))
    else:
        res.add(T("Méthode"), note(T("Programmation dynamique : L(i, j) = L(i+1, j+1) + 1 si les caractères sont égaux, "
                                     "sinon max(L(i+1, j), L(i, j+1)) ; %(n)s × %(p)s cases.", n=len(a), p=len(b))))
    return True


_SUBS = (_numbers_in_words, _roman_requests, _scrabble, _nato, _pangram, _letter_sum, _lcs)


def handle_wordplay(q, res):
    low = q.lower().replace("’", "'").strip()
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
