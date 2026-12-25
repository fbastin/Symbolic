"""Check digits and identifiers: Luhn (bank cards, IMEI, SIREN/SIRET, Canadian SIN), ISBN-10/13, ISSN, EAN/UPC/GTIN, IBAN,
French RIB key, French social security number (NIR) key, French VAT number, vehicle identification number (VIN).

Each tool validates a complete number (and shows the expected check digit), or computes the check digit of a number
given without it, with the weighted sum laid out digit by digit."""

from __future__ import annotations

import re

from ..i18n import T, pick
from .common import colon, item, note

_SEP = r"[\s\-.]"


def _digits_run(s, extra=""):
    """The longest run of digits (with spaces, hyphens or dots between them) in ``s``; ``extra``: other allowed characters.
    Names such as « EAN-13 », "ISBN-10", "UPC-A" are not part of it."""
    s = re.sub(r"\b(?:isbn[- ]?(?:10|13)|ean[- ]?(?:8|13)|upc[- ]?a|gtin[- ]?(?:8|12|13|14)|sha[- ]?(?:1|224|256|384|512)|crc[- ]?32|"
               r"mod(?:ulo)?\s*(?:10|11|97))\b", " ", s, flags=re.I)
    runs = re.findall(rf"[\d{extra}](?:{_SEP}*[\d{extra}])*", s)
    runs = [re.sub(_SEP, "", r) for r in runs]
    return max(runs, key=len) if runs else ""


def _grouped(s, n=4):
    return " ".join(s[i:i + n] for i in range(0, len(s), n))


def _weights_table(digits, weights, products, chunk=6, luhn=False):
    """Digits, weights and products in columns; on narrow screens, blocks of ``chunk`` columns one under the other.
    ``luhn``: a doubled digit above 9 has lost 9 (7 × 2 = 14 → 5)."""
    labels = (T("chiffre"), T("poids"), T("valeur retenue") if luhn else T("produit"))

    def block(lo, hi):
        cols = "c" * (hi - lo)
        rows = [rf"\text{{{labels[0]}}} & " + " & ".join(str(d) for d in digits[lo:hi]),
                rf"\text{{{labels[1]}}} & " + " & ".join(str(w) for w in weights[lo:hi]),
                rf"\text{{{labels[2]}}} & " + " & ".join(str(p) for p in products[lo:hi])]
        return rf"\begin{{array}}{{l|{cols}}}" + r" \\ ".join(rows) + r"\end{array}"

    n = len(digits)
    wide = block(0, n) if n <= 18 else r"\begin{array}{l}" + r" \\[4pt] ".join(block(i, min(i + 13, n)) for i in range(0, n, 13)) + r"\end{array}"
    narrow = r"\begin{array}{l}" + r" \\[4pt] ".join(block(i, min(i + chunk, n)) for i in range(0, n, chunk)) + r"\end{array}"
    def cell(d, w, p):
        full = d * w if isinstance(d, int) else p
        return f"{d}×{w}={full}" + (f"→{p}" if full != p else "")

    it = item(latex=wide, text=pick(" ; ", "; ").join(cell(d, w, p) for d, w, p in zip(digits, weights, products)))
    it["narrow"] = narrow
    return it


def _mono(s, caption=None, text=None):
    """A number in monospace; on narrow screens, when long, on several lines cut between groups."""
    it = item(latex=rf"\texttt{{{s}}}", text=text if text is not None else s, caption=caption)
    if len(s) > 18:
        parts, line = [], ""
        for g in s.split(" ") if " " in s else [s[i:i + 12] for i in range(0, len(s), 12)]:
            if line and len(line) + 1 + len(g) > 18:
                parts.append(line)
                line = g
            else:
                line = (line + " " + g).strip()
        parts.append(line)
        it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"\texttt{{{x}}}" for x in parts) + r"\end{array}"
    return it


def _verdict(res, ok, expected, given, extra=None, key=False, primary=True):
    """The primary pod of a validation: valid, or invalid with the check digit (or two-digit key) that was expected."""
    if key:
        txt = T("valide : la clé %(c)s est correcte", c=given) if ok else T("invalide : clé %(g)s, %(e)s attendue", g=given, e=expected)
    else:
        txt = T("valide : le chiffre de contrôle %(c)s est correct", c=given) if ok else \
            T("invalide : chiffre de contrôle %(g)s, %(e)s attendu", g=given, e=expected)
    res.add(T("Validité"), item(latex=r"\text{" + txt + "}", text=txt), primary=primary)
    if extra:
        res.add(T("Remarque"), note(extra))


def _interp(res, label, number):
    res.interpretation(rf"\text{{{label}{colon()}{number}}}", f"{label}{colon()}{number}")     # breakable between groups


# ================================================================== Luhn

_CARDS = [  # (prefixes as (lo, hi) on the first k digits, network, lengths)
    ((34, 34), "American Express", (15,)), ((37, 37), "American Express", (15,)),
    ((4, 4), "Visa", (13, 16, 19)),
    ((51, 55), "Mastercard", (16,)), ((2221, 2720), "Mastercard", (16,)),
    ((6011, 6011), "Discover", (16, 19)), ((644, 649), "Discover", (16, 19)), ((65, 65), "Discover", (16, 19)),
    ((3528, 3589), "JCB", (16, 19)),
    ((300, 305), "Diners Club", (14, 16)), ((36, 36), "Diners Club", (14, 16)), ((38, 39), "Diners Club", (14, 16)),
    ((62, 62), "UnionPay", (16, 17, 18, 19)),
]


def _card_network(num):
    for (lo, hi), name, lengths in _CARDS:
        k = len(str(lo))
        if len(num) >= k and lo <= int(num[:k]) <= hi:
            return name, len(num) in lengths
    return None, False


def _luhn_parts(payload):
    """Weights 2, 1, 2, … from the right of ``payload`` (the number without its check digit); a doubled digit above 9
    loses 9."""
    digits = [int(c) for c in payload]
    weights = [2 if (len(digits) - i) % 2 == 1 else 1 for i in range(len(digits))]
    products = [d * w - 9 if d * w > 9 else d * w for d, w in zip(digits, weights)]
    return digits, weights, products


def _luhn_report(res, number, kind, compute):
    payload = number if compute else number[:-1]
    digits, weights, products = _luhn_parts(payload)
    total = sum(products)
    check = (10 - total % 10) % 10
    res.add(T("Calcul"), [_weights_table(digits, weights, products, luhn=True),
                          item(latex=rf"S = {total},\quad c = (10 - S \bmod 10) \bmod 10 = {check}",
                               text=f"S = {total}, c = (10 − S mod 10) mod 10 = {check}",
                               caption=T("de droite à gauche, un chiffre sur deux est doublé (et diminué de 9 s'il dépasse 9)"))])
    if compute:
        res.add(T("Chiffre de contrôle"), item(latex=str(check), text=str(check)), primary=True)
        res.add(T("Numéro complet"), _mono(f"{payload}{check}"))
    else:
        _verdict(res, int(number[-1]) == check, check, number[-1])
    full = payload + str(check) if compute else number
    if kind == "card":
        name, length_ok = _card_network(full)
        if name:
            res.add(T("Réseau"), item(latex=rf"\text{{{name}}}", text=name,
                                      caption=None if length_ok else T("longueur inhabituelle pour ce réseau (%(n)s chiffres)", n=len(full))))
        res.add(T("Remarque"), note(T("La clé de Luhn ne détecte que les fautes de frappe (un chiffre erroné, la plupart des inversions "
                                      "de deux chiffres voisins) ; elle ne dit pas si la carte existe.")))
    elif kind == "siret" and full.startswith("356000000"):
        res.add(T("Remarque"), note(T("Exception : les établissements de La Poste (SIREN 356000000) utilisent une autre règle, "
                                      "la somme des chiffres multiple de 5.")))


def _luhn(q, low, res):
    kinds = [("imei", r"\bimei\b", (15,), T("IMEI")),
             ("siret", r"\bsiret\b", (14,), T("numéro SIRET")),
             ("siren", r"\bsiren\b", (9,), T("numéro SIREN")),
             ("sin", r"\bnas\b|num[ée]ro\s+d'assurance\s+sociale|social\s+insurance\s+number", (9,),
              T("numéro d'assurance sociale (Canada)")),
             ("card", r"carte\s+(?:bancaire|de\s+cr[ée]dit|de\s+paiement|visa|mastercard)|cr[ée]dit\s+card|card\s+number|"
                      r"num[ée]ro\s+de\s+carte|\b(?:visa|mastercard|amex)\b", (13, 14, 15, 16, 17, 18, 19), T("numéro de carte")),
             ("luhn", r"\bluhn\b", None, T("numéro (clé de Luhn)"))]
    for kind, cue, lengths, label in kinds:
        if re.search(cue, low) or kind == "sin" and re.search(r"\bSIN\b", q):      # "SIN" in capitals, not sin(x)
            break
    else:
        return False
    number = _digits_run(q)
    if len(number) < 2:
        return False
    compute = bool(re.search(r"chiffre\s+de\s+contr[ôo]le|cl[ée]\s+de\s+(?:contr[ôo]le|luhn)|check\s+digit|calcul|comput|g[ée]n[ée]r|"
                             r"compl[ée]t|append|ajout", low)) and not re.search(r"valid|v[ée]rifi|correct|check(?!\s+digit)", low)
    if lengths and not compute and len(number) not in lengths:
        if len(number) + 1 in lengths:
            compute = True
        else:
            return False
    shown = {"card": _grouped(number), "siren": _grouped(number, 3), "sin": _grouped(number, 3),
             "siret": _grouped(number[:9], 3) + " " + number[9:]}.get(kind, number)
    _interp(res, label, shown)
    _luhn_report(res, number, kind, compute)
    return True


# ================================================================== ISBN, ISSN, EAN / UPC / GTIN

def _isbn10_check(nine):
    total = sum((10 - i) * int(d) for i, d in enumerate(nine))
    c = (11 - total % 11) % 11
    return ("X" if c == 10 else str(c)), total


def _gtin_check(payload):
    """GS1 (EAN-8, EAN-13, UPC-A, GTIN-14, ISBN-13): weights 3, 1, 3, … from the right of the payload."""
    digits = [int(c) for c in payload]
    weights = [3 if (len(digits) - i) % 2 == 1 else 1 for i in range(len(digits))]
    products = [d * w for d, w in zip(digits, weights)]
    total = sum(products)
    return str((10 - total % 10) % 10), digits, weights, products, total


def _gtin_report(res, payload, check_given, label_full, primary=True):
    c, digits, weights, products, total = _gtin_check(payload)
    res.add(T("Calcul"), [_weights_table(digits, weights, products),
                          item(latex=rf"S = {total},\quad c = (10 - S \bmod 10) \bmod 10 = {c}",
                               text=f"S = {total}, c = (10 − S mod 10) mod 10 = {c}",
                               caption=T("poids 3 et 1 en alternance, en partant de la droite"))])
    if check_given is None:
        res.add(T("Chiffre de contrôle"), item(latex=c, text=c), primary=primary)
        res.add(label_full, _mono(f"{payload}{c}"))
    else:
        _verdict(res, check_given == c, c, check_given, primary=primary)
    return c


def _isbn(q, low, res):
    if not re.search(r"\bisbn\b|\bisbn-?1[03]\b", low):
        return False
    number = _digits_run(q, "Xx").upper()
    if "X" in number[:-1] or len(number) not in (9, 10, 12, 13):
        return False
    to13 = re.search(r"(?:en|to|vers|into)\s+isbn-?13|isbn-?13\s+(?:de|of|from)\s+(?:l'|the\s+)?isbn-?10", low)
    to10 = re.search(r"(?:en|to|vers|into)\s+isbn-?10", low)
    if len(number) in (9, 10):
        _interp(res, "ISBN-10", number)
        c, total = _isbn10_check(number[:9])
        digits = [int(d) for d in number[:9]]
        res.add(T("Calcul"), [_weights_table(digits, list(range(10, 1, -1)), [(10 - i) * d for i, d in enumerate(digits)]),
                              item(latex=rf"S = {total},\quad c = (11 - S \bmod 11) \bmod 11 = {'10 = X' if c == 'X' else c}",
                                   text=f"S = {total}, c = (11 − S mod 11) mod 11 = {c}",
                                   caption=T("poids 10 à 2 ; un reste de 10 s'écrit X"))])
        if len(number) == 9:
            res.add(T("Chiffre de contrôle"), item(latex=r"\text{X}" if c == "X" else c, text=c), primary=not to13)
            res.add(T("ISBN complet"), item(latex=rf"\texttt{{{number}{c}}}", text=number + c))
            full10 = number + c
        else:
            _verdict(res, number[9] == c, c, number[9], primary=not to13)
            full10 = number[:9] + c
        if to13 or len(number) == 10:
            c13 = _gtin_check("978" + full10[:9])[0]
            res.add(T("ISBN-13"), item(latex=rf"\texttt{{978{full10[:9]}{c13}}}", text=f"978{full10[:9]}{c13}",
                                       caption=T("préfixe 978, puis nouvelle clé GS1 (le X disparaît)")), primary=bool(to13))
        return True
    _interp(res, "ISBN-13", number)
    if not number.startswith(("978", "979")):
        res.add(T("Remarque"), note(T("Un ISBN-13 commence par 978 ou 979.")))
    _gtin_report(res, number[:12], number[12] if len(number) == 13 else None, T("ISBN complet"), primary=not to10)
    if (to10 or len(number) == 13) and number.startswith("978"):
        c10 = _isbn10_check(number[3:12])[0]
        res.add(T("ISBN-10"), item(latex=rf"\texttt{{{number[3:12]}{c10}}}", text=f"{number[3:12]}{c10}",
                                   caption=T("sans le préfixe 978, avec la clé modulo 11")), primary=bool(to10))
    return True


def _issn(q, low, res):
    if not re.search(r"\bissn\b", low):
        return False
    number = _digits_run(q, "Xx").upper()
    if "X" in number[:-1] or len(number) not in (7, 8):
        return False
    digits = [int(d) for d in number[:7]]
    total = sum((8 - i) * d for i, d in enumerate(digits))
    c = (11 - total % 11) % 11
    c = "X" if c == 10 else str(c)
    _interp(res, "ISSN", number[:4] + "-" + number[4:])
    res.add(T("Calcul"), [_weights_table(digits, list(range(8, 1, -1)), [(8 - i) * d for i, d in enumerate(digits)]),
                          item(latex=rf"S = {total},\quad c = (11 - S \bmod 11) \bmod 11 = {'10 = X' if c == 'X' else c}",
                               text=f"S = {total}, c = (11 − S mod 11) mod 11 = {c}", caption=T("poids 8 à 2 ; un reste de 10 s'écrit X"))])
    if len(number) == 7:
        res.add(T("Chiffre de contrôle"), item(latex=r"\text{X}" if c == "X" else c, text=c), primary=True)
        res.add(T("ISSN complet"), item(latex=rf"\texttt{{{number[:4]}-{number[4:]}{c}}}", text=f"{number[:4]}-{number[4:]}{c}"))
    else:
        _verdict(res, number[7] == c, c, number[7])
    return True


def _gtin(q, low, res):
    m = re.search(r"\b(ean|upc|gtin)(?:[- ]?(8|12|13|14|a))?\b|code[- ]?barres?|bar[- ]?code", low)
    if not m:
        return False
    number = _digits_run(q)
    want = {"8": 8, "12": 12, "a": 12, "13": 13, "14": 14}.get(m.group(2) or "", 12 if m.group(1) == "upc" else None)
    if want:
        if len(number) not in (want - 1, want):
            return False
        complete = len(number) == want
    elif len(number) in (8, 12, 13, 14):
        complete = not re.search(r"chiffre\s+de\s+contr[ôo]le|cl[ée]|check\s+digit", low) or len(number) == 13 and re.search(r"valid|v[ée]rifi", low)
        complete = bool(complete)
        if not complete and len(number) == 8:          # « clé de 1234567 » has 7 digits; 8 given with « clé »: EAN-8 to check
            complete = True
    elif len(number) in (7, 11):
        complete = False
    else:
        return False
    full_len = len(number) if complete else len(number) + 1
    name = {8: "EAN-8", 12: "UPC-A", 13: "EAN-13", 14: "GTIN-14"}.get(full_len, "GTIN")
    _interp(res, name, number)
    _gtin_report(res, number[:-1] if complete else number, number[-1] if complete else None, T("Code complet"))
    if full_len == 13 and number[:3] in ("978", "979"):
        res.add(T("Remarque"), note(T("Préfixe 978 ou 979 : c'est aussi un ISBN-13.")))
    elif full_len == 12:
        res.add(T("Remarque"), note(T("Un UPC-A précédé d'un 0 donne l'EAN-13 correspondant, avec la même clé.")))
    return True


# ================================================================== IBAN, RIB

_IBAN_LEN = {"AD": 24, "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "EE": 20, "ES": 24,
             "FI": 18, "FR": 27, "GB": 22, "GR": 27, "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20,
             "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28, "PT": 25, "RO": 24, "SE": 24, "SI": 19,
             "SK": 24, "SM": 27, "TN": 24, "TR": 26, "MA": 28, "SA": 24, "AE": 23, "BR": 29}


def _iban_numeric(s):
    return "".join(str(int(c, 36)) for c in s)


def _mod97_steps(numstr):
    """Piecewise remainder by 97, 9 digits at a time (what a calculator with 10 digits can do)."""
    steps, r, i = [], 0, 0
    first = True
    while i < len(numstr):
        take = 9 if first else 7
        chunk = (str(r) if not first else "") + numstr[i:i + take]
        i += take
        r = int(chunk) % 97
        steps.append((chunk, r))
        first = False
    return steps, r


def _iban(q, low, res):
    if not re.search(r"\biban\b", low):
        return False
    m = re.search(r"\b([A-Za-z]{2})\s*([0-9]{2}|\?\?|[xX]{2})((?:\s*[A-Za-z0-9]){8,32})", q)
    if not m:
        return False
    country = m.group(1).upper()
    bban = re.sub(r"\s", "", m.group(3)).upper()
    given = m.group(2) if m.group(2).isdigit() else None
    compute = given is None or given == "00" and re.search(r"cl[ée]|check\s+digits?|chiffres?\s+de\s+contr[ôo]le|calcul|comput", low)
    full = country + (given or "00") + bban
    _interp(res, "IBAN", _grouped(full if not compute else country + "??" + bban))
    expected = _IBAN_LEN.get(country)
    rearranged = bban + country + "00"
    numeric = _iban_numeric(rearranged)
    steps, r = _mod97_steps(numeric)
    check = 98 - r
    letters = ", ".join(f"{c} = {int(c, 36)}" for c in dict.fromkeys(c for c in rearranged if c.isalpha()))
    shown = _grouped(bban) + " " + country + "00"
    table = item(latex=r"\begin{array}{r|l}" + r" \\ ".join(rf"{c} \bmod 97 & {v}" for c, v in steps) + r"\end{array}",
                 text=pick(" ; ", "; ").join(f"{c} mod 97 = {v}" for c, v in steps),
                 caption=T("reste par morceaux : on reporte le reste devant les chiffres suivants"))
    table["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"{c} \bmod 97 = {v}" for c, v in steps) + r"\end{array}"
    rows = [_mono(shown, caption=T("les quatre premiers caractères passent à la fin, la clé remplacée par 00")),
            _mono(_grouped(numeric, 6), text=numeric, caption=T("lettres remplacées par des nombres : %(l)s", l=letters)),
            table,
            item(latex=rf"\text{{{T('clé')}}} = 98 - {r} = {check:02d}", text=f"{T('clé')} = 98 − {r} = {check:02d}")]
    res.add(T("Calcul"), rows)
    if compute:
        res.add(T("Clé IBAN"), item(latex=f"{check:02d}", text=f"{check:02d}"), primary=True)
        res.add(T("IBAN complet"), _mono(_grouped(country + f"{check:02d}" + bban)))
    else:
        _verdict(res, int(given) == check, f"{check:02d}", given, key=True)
    if expected and len(full) != expected:
        res.add(T("Longueur"), note(T("%(n)s caractères au lieu des %(e)s attendus pour ce pays.", n=len(full), e=expected)))
    elif expected:
        res.add(T("Longueur"), note(T("%(n)s caractères, la longueur attendue pour ce pays.", n=len(full))))
    return True


_RIB_LETTERS = {c: str((i % 9) + 1) for i, c in enumerate("ABCDEFGHI")}
_RIB_LETTERS.update({c: str((i % 9) + 1) for i, c in enumerate("JKLMNOPQR")})
_RIB_LETTERS.update({c: str((i % 8) + 2) for i, c in enumerate("STUVWXYZ")})


def _rib(q, low, res):
    if not re.search(r"\brib\b|relev[ée]\s+d'identit[ée]\s+bancaire", low):
        return False
    lab = {k: re.search(rf"{k}\s*:?\s*([0-9A-Za-z]+)", q, re.I) for k in ("banque", "guichet", "compte", "bank", "branch", "account")}
    if lab["banque"] or lab["bank"]:
        try:
            b = (lab["banque"] or lab["bank"]).group(1)
            g = (lab["guichet"] or lab["branch"]).group(1)
            c = (lab["compte"] or lab["account"]).group(1).upper()
        except AttributeError:
            return False
        given = None
        mk = re.search(r"cl[ée]\s*:?\s*(\d{2})\b|key\s*:?\s*(\d{2})\b", q, re.I)
        if mk:
            given = mk.group(1) or mk.group(2)
    else:
        m = re.search(r"\b(\d{5})\s*(\d{5})\s*([0-9A-Za-z]{11})\s*(\d{2})?\b", q)
        if not m:
            return False
        b, g, c, given = m.group(1), m.group(2), m.group(3).upper(), m.group(4)
    if not (len(b) == 5 and len(g) == 5 and len(c) == 11 and b.isdigit() and g.isdigit()):
        return False
    cnum = "".join(_RIB_LETTERS.get(ch, ch) for ch in c)
    total = 89 * int(b) + 15 * int(g) + 3 * int(cnum)
    key = 97 - total % 97
    _interp(res, T("RIB"), f"{b} {g} {c}" + (f" {given}" if given else ""))
    calc = [item(latex=rf"89 \times {b} + 15 \times {g} + 3 \times {cnum} = {total}", text=f"89 × {b} + 15 × {g} + 3 × {cnum} = {total}",
                 caption=T("code banque, code guichet, numéro de compte")),
            item(latex=rf"\text{{{T('clé')}}} = 97 - ({total} \bmod 97) = 97 - {total % 97} = {key:02d}",
                 text=f"{T('clé')} = 97 − ({total} mod 97) = {key:02d}")]
    if cnum != c:
        calc.insert(0, item(latex=rf"\texttt{{{c}}} \to \texttt{{{cnum}}}", text=f"{c} → {cnum}",
                            caption=T("lettres du compte : A, J → 1 ; B, K, S → 2 ; … ; I, R, Z → 9")))
    res.add(T("Calcul"), calc)
    if given:
        _verdict(res, int(given) == key, f"{key:02d}", given, key=True)
    else:
        res.add(T("Clé RIB"), item(latex=f"{key:02d}", text=f"{key:02d}"), primary=True)
    bban = f"{b}{g}{c}{key:02d}"
    ib = 98 - int(_iban_numeric(bban + "FR00")) % 97
    res.add(T("IBAN correspondant"), _mono(_grouped("FR" + f"{ib:02d}" + bban)))
    return True


# ================================================================== French identifiers: NIR, VAT number

_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
_MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _nir(q, low, res):
    if not re.search(r"s[ée]curit[ée]\s+sociale|\bnir\b|num[ée]ro\s+(?:insee|de\s+s[ée]cu)|social\s+security\s+number", low):
        return False
    m = re.search(r"\b([1-478])\s*(\d{2})\s*(\d{2})\s*(\d{2}|2[ABab]|\d{3})\s*(\d{3}|\d{2})\s*(\d{3})\s*(\d{2})?\b", q)
    if not m:
        return False
    raw = re.sub(r"\s", "", m.group(0)).upper()
    if len(raw) not in (13, 15):
        return False
    body, given = raw[:13], (raw[13:] or None)
    num = int(body.replace("2A", "19").replace("2B", "18"))
    key = 97 - num % 97
    _interp(res, T("numéro de sécurité sociale"), " ".join([body[0], body[1:3], body[3:5], body[5:7], body[7:10], body[10:13]] + ([given] if given else [])))
    corsica = "2A" in body[5:7] or "2B" in body[5:7]
    res.add(T("Calcul"), [item(latex=rf"\text{{{T('clé')}}} = 97 - ({num} \bmod 97) = 97 - {num % 97} = {key:02d}",
                               text=f"{T('clé')} = 97 − ({num} mod 97) = {key:02d}",
                               caption=T("Corse : 2A est remplacé par 19 et 2B par 18 avant le calcul") if corsica else None)])
    if given:
        _verdict(res, int(given) == key, f"{key:02d}", given, key=True)
    else:
        res.add(T("Clé"), item(latex=f"{key:02d}", text=f"{key:02d}"), primary=True)
    sex = {"1": T("homme"), "2": T("femme"), "3": T("homme (étranger, numéro provisoire)"), "4": T("femme (étrangère, numéro provisoire)"),
           "7": T("homme (numéro provisoire)"), "8": T("femme (numéro provisoire)")}[body[0]]
    month = int(body[3:5])
    mon = (pick(_MONTHS[month - 1], _MONTHS_EN[month - 1]) if 1 <= month <= 12 else T("inconnu ou fictif (%(m)s)", m=body[3:5]))
    dept = body[5:7]
    if dept in ("97", "98"):
        dept, commune = body[5:8], body[8:10]
    else:
        commune = body[7:10]
    rows = [(T("sexe"), sex), (T("année de naissance"), T("%(y)s (deux derniers chiffres)", y=body[1:3])), (T("mois de naissance"), mon),
            (T("département de naissance"), T("né(e) à l'étranger") if dept == "99" else dept),
            (T("commune") if dept != "99" else T("pays (code INSEE)"), commune), (T("numéro d'ordre"), body[10:13])]
    it = item(latex=r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{a}}} & \text{{{b}}}" for a, b in rows) + r"\end{array}",
              text=pick(" ; ", "; ").join(f"{a}{colon()}{b}" for a, b in rows))
    it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"\text{{{a}}} \\ \quad \text{{{b}}}" for a, b in rows) + r"\end{array}"
    res.add(T("Lecture du numéro"), it)
    return True


def _vat(q, low, res):
    if not re.search(r"tva\s+intra(?:communautaire)?|num[ée]ro\s+de\s+tva|\bvat\s+(?:number|id)|n°\s*tva", low):
        return False
    m = re.search(r"\b(?:FR\s*([0-9A-Z]{2})\s*)?(\d{3}\s*\d{3}\s*\d{3})(?:\s*\d{5})?\b", q, re.I)
    if not m:
        return False
    siren = re.sub(r"\s", "", m.group(2))
    key = (12 + 3 * (int(siren) % 97)) % 97
    given = m.group(1)
    _interp(res, T("numéro de TVA intracommunautaire"), ("FR" + given + " " if given else "SIREN ") + siren)
    res.add(T("Calcul"), item(latex=rf"\text{{{T('clé')}}} = (12 + 3 \times ({siren} \bmod 97)) \bmod 97 = (12 + 3 \times {int(siren) % 97}) \bmod 97 = {key:02d}",
                              text=f"{T('clé')} = (12 + 3 × ({siren} mod 97)) mod 97 = {key:02d}"))
    if given and given.isdigit():
        _verdict(res, int(given) == key, f"{key:02d}", given, key=True)
    else:
        res.add(T("Numéro de TVA"), item(latex=rf"\texttt{{FR{key:02d}{siren}}}", text=f"FR{key:02d}{siren}"), primary=True)
    digits, weights, products = _luhn_parts(siren[:-1])
    luhn_ok = (sum(products) + int(siren[-1])) % 10 == 0
    res.add(T("SIREN"), note(T("Le SIREN %(s)s passe la clé de Luhn.", s=siren) if luhn_ok else
                             T("Attention : le SIREN %(s)s ne passe pas la clé de Luhn.", s=siren)))
    return True


# ================================================================== VIN

_VIN_VAL = {**{str(d): d for d in range(10)},
            **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
            **dict(zip("STUVWXYZ", range(2, 10)))}
_VIN_W = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]


def _vin(q, low, res):
    if not re.search(r"\bvin\b|vehicle\s+identification|num[ée]ro\s+(?:de\s+s[ée]rie\s+du\s+v[ée]hicule|d'identification\s+du\s+v[ée]hicule)", low):
        return False
    m = re.search(r"\b([A-HJ-NPR-Z0-9]{17})\b", q.upper())
    if not m:
        return False
    vin = m.group(1)
    vals = [_VIN_VAL[c] for c in vin]
    products = [v * w for v, w in zip(vals, _VIN_W)]
    total = sum(products)
    c = total % 11
    c = "X" if c == 10 else str(c)
    _interp(res, T("numéro VIN"), vin)
    tab = _weights_table(list(vin), _VIN_W, products, chunk=6)
    res.add(T("Calcul"), [tab, item(latex=rf"S = {total},\quad S \bmod 11 = {'10 = X' if c == 'X' else c}",
                                    text=f"S = {total}, S mod 11 = {c}",
                                    caption=T("lettres converties (A = 1, B = 2, …, J = 1, …, S = 2, …) ; le 9e caractère a un poids nul"))])
    _verdict(res, vin[8] == c, c, vin[8], T("Le chiffre de contrôle (9e caractère) est obligatoire en Amérique du Nord ; "
                                            "les VIN européens ne l'utilisent pas toujours."))
    return True


_SUBS = (_iban, _rib, _nir, _vat, _vin, _issn, _isbn, _gtin, _luhn)
_CUE = re.compile(r"\b(?:iban|rib|nir|siren|siret|isbn(?:-?1[03])?|issn|ean(?:-?(?:8|13))?|upc(?:-?a)?|gtin(?:-?\d+)?|imei|vin|nas|sin|luhn|"
                  r"tva|vat)\b|s[ée]curit[ée]\s+sociale|social\s+security|code[- ]?barres?|bar[- ]?code|carte\s+(?:bancaire|de\s+cr[ée]dit)|"
                  r"credit\s+card|card\s+number|num[ée]ro\s+de\s+carte|assurance\s+sociale|social\s+insurance|vehicle\s+identification|"
                  r"\b(?:visa|mastercard|amex)\b", re.I)


def handle_check_digits(q, res):
    if not _CUE.search(q) or not re.search(r"\d", q):
        return False
    low = q.lower().replace("’", "'")
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
