"""Printing, photography, coordinates and curiosities: paper sizes, dpi and pixels, typographic points, exposure value,
depth of field, field of view, crop factor, degrees-minutes-seconds, distance / bearing / midpoint between coordinates,
gold karats, troy ounces and diamond carats, telephone calling codes, zodiac signs, birthstones, wedding anniversaries."""

from __future__ import annotations

import math
import re

from .. import geo
from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import colon, item, note

MM_PER_IN = 25.4


# ================================================================== formatting

def _num(v, dec=2):
    """Plain-text number: decimal comma and thin-space groups in French, trailing zeros dropped."""
    s = f"{abs(v):,.{dec}f}"
    if dec > 0:
        s = s.rstrip("0").rstrip(".")
    if pick("fr", "en") == "fr":
        s = s.replace(",", "\u202f").replace(".", ",")
    return ("-" if v < 0 and s.strip("0,.\u202f") else "") + s


def _lnum(v, dec=2):
    return _num(v, dec).replace(",", "{,}").replace("\u202f", r"\,")


def _esc(text):
    text = re.sub(r"[\\{}~^]", "", text)
    text = re.sub(r"([%&#$_])", r"\\\1", text)
    return text.replace("\u202f", r"\,")


_MATH_CHARS = {"×": r"\times", "′": r"'", "″": r"''", "³": r"^3", "²": r"^2"}


def _tex(text):
    """LaTeX for plain text: \\text, with ×, ′, ″, ², ³ in math mode and zodiac symbols left out."""
    shown = re.sub(r"\s*[\u2648-\u2653]", "", text)
    out = ""
    for k, part in enumerate(re.split(r"([×′″³²])", shown)):
        if k % 2:
            out += _MATH_CHARS[part]
        elif part:
            out += r"\text{" + _esc(part) + "}"
    return out


def _t(text, caption=None):
    """An item that is plain text."""
    return item(latex=_tex(text), text=text, caption=caption)


def _f(s):
    """'2,8' / '2.8' -> 2.8."""
    return float(s.replace(",", "."))


_NUM = r"\d+(?:[.,]\d+)?"


# ================================================================== paper sizes

def _iso_series():
    """ISO 216 (A, B) and ISO 269 (C) sizes in mm, portrait."""
    tables = {
        "A": [(841, 1189), (594, 841), (420, 594), (297, 420), (210, 297), (148, 210), (105, 148), (74, 105), (52, 74), (37, 52), (26, 37)],
        "B": [(1000, 1414), (707, 1000), (500, 707), (353, 500), (250, 353), (176, 250), (125, 176), (88, 125), (62, 88), (44, 62), (31, 44)],
        "C": [(917, 1297), (648, 917), (458, 648), (324, 458), (229, 324), (162, 229), (114, 162), (81, 114), (57, 81), (40, 57), (28, 40)],
    }
    return {f"{name}{n}": (float(w), float(h)) for name, rows in tables.items() for n, (w, h) in enumerate(rows)}


_PAPER = _iso_series()
_PAPER.update({"DL": (110.0, 220.0), "LETTER": (215.9, 279.4), "LEGAL": (215.9, 355.6), "TABLOID": (279.4, 431.8),
               "EXECUTIVE": (184.15, 266.7), "HALF LETTER": (139.7, 215.9)})
_PAPER_CUE = re.compile(r"\b(?:format|papier|paper|feuilles?|sheets?|size|taille|dimensions?|enveloppes?|envelopes?)\b|"
                        r"\ben\s+(?:mm|cm|pouces?|pixels?)\b|\bin\s+(?:mm|cm|inch(?:es)?|pixels?)\b", re.I)


def _paper_name(low):
    m = re.search(r"(?<![\w/.-])([abc])\s?(10|[0-9])(?![\w/.,-])", low)
    if m:
        return f"{m.group(1).upper()}{m.group(2)}"
    if re.search(r"(?:format|papier|feuille)\s+lettre|lettre\s+us|us\s+letter|letter\s+(?:size|paper|format)|(?:format|paper|size)\s+letter|^letter\b", low):
        return "LETTER"
    if re.search(r"(?:format|papier|paper)\s+l[eé]gal|legal\s+(?:size|paper|format)|us\s+legal", low):
        return "LEGAL"
    if re.search(r"tablo[iï]d|\bledger\b", low):
        return "TABLOID"
    if re.search(r"\bexecutive\b", low):
        return "EXECUTIVE"
    if re.search(r"half\s+letter|demi[- ]lettre", low):
        return "HALF LETTER"
    if re.search(r"(?:enveloppe|envelope|format)\s+dl\b|\bdl\s+(?:enveloppe|envelope)", low):
        return "DL"
    return None


def _paper_label(key):
    return {"LETTER": T("Lettre US"), "LEGAL": T("Légal US"), "TABLOID": T("Tabloïd (ledger)"), "EXECUTIVE": T("Executive"),
            "HALF LETTER": T("Demi-lettre US"), "DL": T("DL (enveloppe)")}.get(key, key)


def _paper_answer(low, res):
    if not _PAPER_CUE.search(low):
        return False
    key = _paper_name(low)
    if not key:
        return False
    w, h = _PAPER[key]
    dm = re.search(rf"({_NUM})\s*(?:dpi|ppi|ppp)\b", low)
    dpi = _f(dm.group(1)) if dm else None
    want_in = bool(re.search(r"pouces?|inch|\bin\b(?!\s+(?:mm|cm))", low) and not re.search(r"\bin\s+(?:mm|cm)\b", low))
    want_cm = bool(re.search(r"\bcm\b", low))
    want_px = bool(re.search(r"pixels?|\bpx\b", low) or dpi)
    label = _paper_label(key)
    res.interpretation(rf"\text{{{_esc(T('format %(f)s', f=label))}}}", T("format %(f)s", f=label))
    mm_item = item(latex=rf"{_lnum(w, 2)} \times {_lnum(h, 2)}\ \text{{mm}}", text=f"{_num(w, 2)} × {_num(h, 2)} mm",
                   caption=T("largeur × hauteur, en portrait"))
    cm_item = item(latex=rf"{_lnum(w / 10, 3)} \times {_lnum(h / 10, 3)}\ \text{{cm}}", text=f"{_num(w / 10, 3)} × {_num(h / 10, 3)} cm")
    in_item = item(latex=rf"{_lnum(w / MM_PER_IN, 2)} \times {_lnum(h / MM_PER_IN, 2)}\ \text{{{pick('pouces', 'in')}}}",
                   text=f"{_num(w / MM_PER_IN, 2)} × {_num(h / MM_PER_IN, 2)} {pick('pouces', 'in')}")
    d = dpi or 300
    px_item = item(latex=rf"{round(w / MM_PER_IN * d)} \times {round(h / MM_PER_IN * d)}\ \text{{px}}",
                   text=f"{round(w / MM_PER_IN * d)} × {round(h / MM_PER_IN * d)} px", caption=T("à %(d)s dpi", d=_num(d, 0)))
    order = ([px_item] if dpi else []) + ([in_item] if want_in else []) + ([cm_item] if want_cm else []) + [mm_item]
    rest = [x for x in (mm_item, cm_item, in_item, px_item) if x not in order[:1]]
    res.add(T("Dimensions"), order[0], primary=True)
    area = w * h / 1e6
    rest.append(item(latex=rf"{_lnum(area, 4)}\ \text{{m}}^2", text=f"{_num(area, 4)} m²", caption=T("surface")))
    res.add(T("Autres unités"), rest)
    notes = []
    if key[0] in "ABC" and key[1:].isdigit():
        n = int(key[1:])
        notes.append(note(T("Série %(s)s de la norme ISO 216 : rapport des côtés √2, chaque format est la moitié du précédent "
                            "(%(s)s0 = %(w)s × %(h)s mm).", s=key[0], w=_num(_PAPER[key[0] + "0"][0], 0), h=_num(_PAPER[key[0] + "0"][1], 0))))
        if key[0] == "A":
            notes.append(note(T("A0 mesure 1 m² ; A%(n)s en est 1/%(d)s.", n=n, d=2 ** n)))
        if key[0] == "C":
            notes.append(note(T("Les formats C sont ceux des enveloppes : C%(n)s contient une feuille A%(n)s à plat.", n=n)))
    elif key in ("LETTER", "LEGAL", "TABLOID", "EXECUTIVE", "HALF LETTER"):
        notes.append(note(T("Format nord-américain (ANSI), défini en pouces : 1 pouce = 25,4 mm.")))
    res.add(T("Remarques"), notes or note(T("Format d'enveloppe pour une feuille A4 pliée en trois.")))
    return True


# ================================================================== dpi and pixels

_LEN_UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": MM_PER_IN, "inch": MM_PER_IN, "inches": MM_PER_IN, "pouce": MM_PER_IN,
              "pouces": MM_PER_IN, '"': MM_PER_IN}
_LEN = r"(mm|cm|inches|inch|in|pouces?|\")"


def _dpi_answer(low, res):
    dm = re.search(rf"({_NUM})\s*(?:dpi|ppi|ppp|pixels?\s+par\s+pouce|points?\s+par\s+pouce|pixels?\s+per\s+inch|dots?\s+per\s+inch)\b", low)
    has_px = re.search(r"pixels?|\bpx\b|megapixels?|mpx", low)
    if not (dm or re.search(r"\b(?:dpi|ppi|ppp|r[ée]solution)\b", low)):
        return False
    pm = re.search(r"(\d+)\s*[x×]\s*(\d+)\s*(?:pixels?|px)?", low)
    raw = re.findall(rf"({_NUM})\s*{_LEN}(?![\w])", low)
    pair = re.search(rf"({_NUM})\s*[x×]\s*({_NUM})\s*{_LEN}(?![\w])", low)
    if pair:
        raw = [(pair.group(1), pair.group(3)), (pair.group(2), pair.group(3))]
    lens = [(_f(a) * _LEN_UNITS[u], "in" if u in ('"', "inch", "inches") else u) for a, u in raw]
    dpi = _f(dm.group(1)) if dm else None
    if dpi is not None and not 1 <= dpi <= 100000:
        return False
    # pixels -> print size
    if dpi and pm and not lens:
        wpx, hpx = int(pm.group(1)), int(pm.group(2))
        wi, hi = wpx / dpi, hpx / dpi
        res.interpretation(rf"{wpx} \times {hpx}\ \text{{px}},\ {_lnum(dpi, 0)}\ \text{{dpi}}", f"{wpx} × {hpx} px, {_num(dpi, 0)} dpi")
        res.add(T("Taille d'impression"), item(latex=rf"{_lnum(wi * 2.54, 2)} \times {_lnum(hi * 2.54, 2)}\ \text{{cm}}",
                                               text=f"{_num(wi * 2.54, 2)} × {_num(hi * 2.54, 2)} cm"), primary=True)
        res.add(T("Autres unités"), [item(latex=rf"{_lnum(wi, 2)} \times {_lnum(hi, 2)}\ \text{{{pick('pouces', 'in')}}}",
                                          text=f"{_num(wi, 2)} × {_num(hi, 2)} {pick('pouces', 'in')}"),
                                     _t(T("%(m)s mégapixels", m=_num(wpx * hpx / 1e6, 2)))])
        res.add(T("Méthode"), item(latex=r"\text{" + _esc(T("taille d'impression")) + r"} = \frac{\text{pixels}}{\text{dpi}}\ \text{" + _esc(pick("pouces", "in")) + "}",
                                   text=T("taille = pixels / dpi (en pouces ; 1 pouce = 2,54 cm)")))
        return True
    if not lens:
        return False
    # length (and dpi) -> pixels
    if dpi and (has_px or re.search(r"\b(?:en|in|to|combien)\b", low)):
        dims = [mm / MM_PER_IN * dpi for mm, _ in lens[:2]]
        shown = " × ".join(_num(_f(v), 3) + " " + u for (_, u), (v, _u) in zip(lens[:2], raw[:2]))
        shown_in = " × ".join(_num(mm / MM_PER_IN, 3) for mm, _ in lens[:2])
        res.interpretation(_tex(shown) + r",\ " + _lnum(dpi, 0) + r"\ \text{dpi}", shown + ", " + _num(dpi, 0) + " dpi")
        res.add(T("Pixels"), item(latex=r" \times ".join(str(round(x)) for x in dims) + r"\ \text{px}",
                                  text=" × ".join(str(round(x)) for x in dims) + " px"), primary=True)
        res.add(T("Méthode"), item(latex=rf"\text{{pixels}} = \frac{{\text{{{_esc(T('longueur'))}}}}}{{2{{,}}54\ \text{{cm}}}} \times \text{{dpi}}",
                                   text=T("pixels = longueur en pouces × dpi ; ici %(i)s pouces × %(d)s", i=shown_in, d=_num(dpi, 0))))
        return True
    # pixels and length -> dpi
    pxm = re.search(r"(\d+)\s*(?:pixels?|px)\b", low)
    if not dpi and pxm and re.search(r"\b(?:dpi|ppi|ppp|r[ée]solution)\b", low):
        px = int(pxm.group(1))
        mm = lens[0][0]
        d = px / (mm / MM_PER_IN)
        res.interpretation(rf"{px}\ \text{{px}} \to {_lnum(mm, 2)}\ \text{{mm}}", f"{px} px → {_num(mm, 2)} mm")
        res.add(T("Résolution d'impression"), item(latex=rf"{_lnum(d, 1)}\ \text{{dpi}}", text=f"{_num(d, 1)} dpi"), primary=True)
        res.add(T("Méthode"), _t(T("dpi = pixels / longueur en pouces (1 pouce = 2,54 cm)")))
        return True
    return False


# ================================================================== typographic points

_TYPO = {"pt": MM_PER_IN / 72, "pica": MM_PER_IN / 6, "didot": 0.376065, "cicero": 12 * 0.376065, "texpt": MM_PER_IN / 72.27,
         "mm": 1.0, "cm": 10.0, "in": MM_PER_IN, "px": MM_PER_IN / 96}
_TYPO_RX = (r"(points?\s+didot|didots?|points?\s+tex|tex\s+points?|cic[eé]ros?|picas?|points?|pts?|mm|cm|millim[eè]tres?|"
            r"centim[eè]tres?|pouces?|inch(?:es)?|in|px|pixels?)")


def _typo_unit(word):
    w = strip_accents(word.lower())
    if "didot" in w:
        return "didot"
    if "tex" in w:
        return "texpt"
    if w.startswith("cicero"):
        return "cicero"
    if w.startswith("pica"):
        return "pica"
    if w.startswith(("point", "pt")):
        return "pt"
    if w.startswith(("mm", "millim")):
        return "mm"
    if w.startswith(("cm", "centim")):
        return "cm"
    if w.startswith(("pouce", "inch")) or w == "in":
        return "in"
    if w.startswith(("px", "pixel")):
        return "px"
    return None


def _typo_name(u):
    return {"pt": T("points (PostScript)"), "pica": T("picas"), "didot": T("points Didot"), "cicero": T("cicéros"),
            "texpt": T("points TeX"), "mm": "mm", "cm": "cm", "in": pick("pouces", "in"), "px": T("pixels CSS")}[u]


def _typo_answer(low, res):
    m = re.fullmatch(rf"(?:convert(?:ir|is)?\s+)?({_NUM})\s*{_TYPO_RX}\s+(?:en|in|to|into|=)\s+{_TYPO_RX}", low)
    if not m:
        return False
    v, a, b = _f(m.group(1)), _typo_unit(m.group(2)), _typo_unit(m.group(3))
    typo = {"pt", "pica", "didot", "cicero", "texpt"}
    if a is None or b is None or a == b or not ({a, b} & typo or {a, b} == {"px", "mm"} or "px" in (a, b) and {a, b} & {"cm", "in"}):
        return False
    if not ({a, b} & typo) and "px" not in (a, b):
        return False
    mm = v * _TYPO[a]
    out = mm / _TYPO[b]
    res.interpretation(rf"\text{{{_esc(_num(v, 3) + ' ' + _typo_name(a))}}} \to \text{{{_esc(_typo_name(b))}}}",
                       f"{_num(v, 3)} {_typo_name(a)} → {_typo_name(b)}")
    res.add(T("Résultat"), _t(f"{_num(out, 4)} {_typo_name(b)}"), primary=True)
    others = [u for u in ("mm", "pt", "didot", "texpt", "pica", "px") if u not in (a, b)]
    res.add(T("Autres unités"), [_t(f"{_num(mm / _TYPO[u], 4)} {_typo_name(u)}") for u in others])
    res.add(T("Remarque"), note(T("Point PostScript (PAO, CSS) = 1/72 pouce = 0,3528 mm ; point Didot (typographie française "
                                  "traditionnelle) = 0,376 mm ; point TeX = 1/72,27 pouce ; pica = 12 points ; cicéro = 12 points Didot ; "
                                  "pixel CSS = 1/96 pouce. « Points » seul est lu comme le point PostScript.")))
    return True


# ================================================================== photography

def _aperture(low):
    m = re.search(rf"\bf\s*/\s*({_NUM})|\bf({_NUM})\b|(?:ouverture|aperture)\s*(?:de\s+|of\s+|=\s*)?(?:f\s*/?\s*)?({_NUM})", low)
    if not m:
        return None
    return _f(next(g for g in m.groups() if g))


def _shutter(low):
    s = re.sub(rf"\bf\s*/\s*{_NUM}", " ", low)
    m = re.search(r"(?<![\d.,])(\d+)\s*/\s*(\d+)\s*(?:s\b|sec\w*|secondes?)?", s)
    if m and int(m.group(2)):
        return int(m.group(1)) / int(m.group(2)), f"{m.group(1)}/{m.group(2)} s"
    m = re.search(rf"({_NUM})\s*(?:s|sec|secondes?|seconds?)\b", s)
    if m:
        return _f(m.group(1)), f"{_num(_f(m.group(1)), 3)} s"
    return None


def _shutter_text(t):
    if t >= 1:
        return f"{_num(t, 1)} s"
    return f"1/{round(1 / t)} s"


def _ev_answer(low, res):
    if not (re.search(r"exposition|exposure|\bev\b|\bil\b|lumination", low) or
            (re.search(r"ouverture|aperture|\bf\s*/", low) and re.search(r"vitesse|shutter|\d+\s*/\s*\d+\s*s\b", low))):
        return False
    if re.search(r"profondeur|depth|hyperfocal", low):
        return False
    N = _aperture(low)
    sh = _shutter(low)
    if N is None or sh is None:
        return False
    t, t_text = sh
    if not (0.5 <= N <= 128 and 0 < t <= 3600):
        return False
    im = re.search(r"\biso\s*(\d+)", low)
    iso = int(im.group(1)) if im else 100
    ev = math.log2(N * N / t)
    ev100 = ev - math.log2(iso / 100)
    res.interpretation(rf"f/{_lnum(N, 2)},\ \text{{{_esc(t_text)}}},\ \text{{ISO}}\ {iso}", f"f/{_num(N, 2)}, {t_text}, ISO {iso}")
    res.add(T("Valeur d'exposition"), item(latex=rf"\text{{EV}} = \log_2\frac{{N^2}}{{t}} = \log_2\frac{{{_lnum(N, 2)}^2}}{{{_lnum(t, 6) if t >= 1 else "1/" + str(round(1 / t))}}} \approx {_lnum(ev, 2)}",
                                          text=f"EV = log2(N²/t) = log2({_num(N, 2)}²/({t_text[:-2]})) ≈ {_num(ev, 2)}"), primary=True)
    if iso != 100:
        res.add(T("Luminosité de la scène (ISO 100)"), item(latex=rf"\text{{EV}}_{{100}} = \text{{EV}} - \log_2\frac{{{iso}}}{{100}} \approx {_lnum(ev100, 2)}",
                                                          text=f"EV100 = EV − log2({iso}/100) ≈ {_num(ev100, 2)}"))
    rows = []
    for n in (1.4, 2, 2.8, 4, 5.6, 8, 11, 16, 22):
        tt = n * n / 2 ** ev
        if 1 / 8000 <= tt <= 60:
            rows.append(_t(f"f/{_num(n, 1)} — {_shutter_text(tt)}"))
    res.add(T("Expositions équivalentes"), rows + [note(T("même quantité de lumière, à la même sensibilité"))])
    res.add(T("Repères"), note(T("À ISO 100 : plein soleil ≈ EV 15 (règle du f/16), ciel couvert ≈ EV 12, intérieur éclairé ≈ EV 7, "
                                 "rue la nuit ≈ EV 4. Un EV de plus = deux fois moins de lumière admise.")))
    return True


_SENSORS = [  # pattern, key, width, height, crop, circle of confusion
    (r"plein\s+format|full[- ]frame|24\s*[x×]\s*36|35\s*mm\s+(?:sensor|capteur)", "ff", 36.0, 24.0, 1.0, 0.03),
    (r"aps[- ]?c\s+canon|canon\s+aps[- ]?c", "canon", 22.3, 14.9, 1.6, 0.019),
    (r"aps[- ]?c", "apsc", 23.6, 15.6, 1.5, 0.02),
    (r"micro\s*4\s*/\s*3|micro\s+quatre\s+tiers|\bm4/3\b|\bm43\b|\bmft\b|four\s+thirds", "m43", 17.3, 13.0, 2.0, 0.015),
    (r"\b1\s*(?:pouce|inch|\")(?:\s+type)?\b|1-inch", "one", 13.2, 8.8, 2.7, 0.011),
    (r"moyen\s+format|medium\s+format", "mf", 43.8, 32.9, 0.79, 0.04),
]


def _sensor(low):
    for rx, key, w, h, crop, coc in _SENSORS:
        if re.search(rx, low):
            return key, w, h, crop, coc
    return None


def _sensor_name(key):
    return {"ff": T("plein format 24 × 36"), "canon": T("APS-C Canon"), "apsc": T("APS-C"), "m43": T("Micro 4/3"),
            "one": T("capteur 1 pouce"), "mf": T("moyen format 44 × 33")}[key]


def _focal(low):
    m = re.search(rf"(?:focale\s+(?:de\s+)?|focal\s+length\s+(?:of\s+)?)?({_NUM})\s*mm\b(?!\s*(?:de\s+)?(?:cercle|circle|coc))", low)
    return _f(m.group(1)) if m else None


def _meters(text):
    """Subject distance in mm, from '3 m', '250 cm', '10 ft'."""
    m = re.search(rf"(?:distance|sujet|subject|focus(?:ed)?\s+at|mise\s+au\s+point|[àa]|at)\s*(?:de\s+|of\s+|=\s*)?({_NUM})\s*(m|cm|mm|ft|feet|pieds?)\b", text)
    if not m:
        m = re.search(rf"({_NUM})\s*(m|cm|ft|feet|pieds?)\b", text)
    if not m:
        return None
    v, u = _f(m.group(1)), m.group(2)
    return v * {"m": 1000, "cm": 10, "mm": 1, "ft": 304.8, "feet": 304.8, "pied": 304.8, "pieds": 304.8}[u]


def _dof_answer(low, res):
    hyper_only = re.search(r"hyperfocal", low) and not re.search(r"profondeur|depth", low)
    if not (re.search(r"profondeur\s+de\s+champ|depth\s+of\s+field|\bdof\b|\bpdc\b", low) or hyper_only):
        return False
    f = _focal(low)
    N = _aperture(low)
    if f is None or N is None or not (1 <= f <= 2000 and 0.5 <= N <= 128):
        return False
    sens = _sensor(low)
    cm = re.search(rf"(?:cercle\s+de\s+confusion|circle\s+of\s+confusion|\bcoc\b)\s*(?:de\s+|of\s+|=\s*)?({_NUM})\s*mm", low)
    c = _f(cm.group(1)) if cm else (sens[4] if sens else 0.03)
    H = f * f / (N * c) + f
    if hyper_only:
        res.interpretation(rf"f = {_lnum(f, 1)}\ \text{{mm}},\ f/{_lnum(N, 2)},\ c = {_lnum(c, 3)}\ \text{{mm}}",
                           f"f = {_num(f, 1)} mm, f/{_num(N, 2)}, c = {_num(c, 3)} mm")
    hyp = item(latex=rf"H = \frac{{f^2}}{{N c}} + f \approx {_lnum(H / 1000, 2)}\ \text{{m}}", text=f"H = f²/(N c) + f ≈ {_num(H / 1000, 2)} m")
    if hyper_only:
        res.add(T("Distance hyperfocale"), hyp, primary=True)
        res.add(T("Mise au point à l'hyperfocale"), _t(T("net de %(a)s m à l'infini", a=_num(H / 2000, 2))))
    else:
        s = _meters(re.sub(rf"{_NUM}\s*mm", " ", low))
        if s is None:
            raise ParseError(T("Donnez la distance du sujet, par ex. « profondeur de champ 50 mm f/1,8 distance 3 m »."))
        if s <= f:
            raise ParseError(T("Le sujet doit être plus loin que la focale."))
        near = s * (H - f) / (H + s - 2 * f)
        far = s * (H - f) / (H - s) if s < H else math.inf
        res.interpretation(rf"f = {_lnum(f, 1)}\ \text{{mm}},\ f/{_lnum(N, 2)},\ s = {_lnum(s / 1000, 2)}\ \text{{m}},\ c = {_lnum(c, 3)}\ \text{{mm}}",
                           f"f = {_num(f, 1)} mm, f/{_num(N, 2)}, s = {_num(s / 1000, 2)} m, c = {_num(c, 3)} mm")
        total = far - near
        res.add(T("Profondeur de champ"), item(latex=(rf"\approx {_lnum(total / 1000, 3)}\ \text{{m}}" if far != math.inf else r"\infty"),
                                              text=(f"≈ {_num(total / 1000, 3)} m" if far != math.inf else "∞")), primary=True)
        res.add(T("Zone de netteté"), [_t(T("de %(a)s m à %(b)s", a=_num(near / 1000, 3),
                                             b=(_num(far / 1000, 3) + " m") if far != math.inf else T("l'infini"))),
                                        _t(f"{T('devant')}{colon()}{_num((s - near) / 1000, 3)} m, {T('derrière')}{colon()}" +
                                           (f"{_num((far - s) / 1000, 3)} m" if far != math.inf else "∞"))])
        res.add(T("Distance hyperfocale"), hyp)
        res.add(T("Formules"), item(latex=r"D_{\text{p}} = \frac{s(H - f)}{H + s - 2f},\quad D_{\text{l}} = \frac{s(H - f)}{H - s}",
                                    text="Dp = s(H − f)/(H + s − 2f), Dl = s(H − f)/(H − s)"))
    res.add(T("Remarque"), note(T("Cercle de confusion c = %(c)s mm (%(s)s) ; précisez « APS-C », « micro 4/3 » ou « cercle de confusion 0,02 mm ».",
                                  c=_num(c, 3), s=_sensor_name(sens[0]) if sens and not cm else (T("valeur donnée") if cm else _sensor_name("ff")))))
    return True


def _fov_answer(low, res):
    if not re.search(r"angle\s+de\s+champ|champ\s+de\s+vision|angle\s+de\s+vue|field\s+of\s+view|angle\s+of\s+view|\bfov\b", low):
        return False
    f = _focal(low)
    if f is None or not 1 <= f <= 5000:
        return False
    sens = _sensor(low) or ("ff", 36.0, 24.0, 1.0, 0.03)
    key, w, h = sens[0], sens[1], sens[2]
    d = math.hypot(w, h)

    def ang(x):
        return math.degrees(2 * math.atan(x / (2 * f)))
    res.interpretation(rf"f = {_lnum(f, 1)}\ \text{{mm}},\ " + _tex(_sensor_name(key)), f"f = {_num(f, 1)} mm, {_sensor_name(key)}")
    res.add(T("Angle de champ (diagonale)"), item(latex=rf"2\arctan\frac{{{_lnum(d, 2)}}}{{2 \times {_lnum(f, 1)}}} \approx {_lnum(ang(d), 1)}^\circ",
                                                text=f"2 arctan({_num(d, 2)}/(2 × {_num(f, 1)})) ≈ {_num(ang(d), 1)}°"), primary=True)
    res.add(T("Horizontal et vertical"), [item(latex=rf"{_lnum(ang(w), 1)}^\circ \times {_lnum(ang(h), 1)}^\circ",
                                               text=f"{_num(ang(w), 1)}° × {_num(ang(h), 1)}°",
                                               caption=T("capteur de %(w)s × %(h)s mm", w=_num(w, 1), h=_num(h, 1)))])
    res.add(T("Remarque"), note(T("Mise au point à l'infini ; la formule vaut pour un objectif rectilinéaire (pas un fish-eye).")))
    return True


def _crop_answer(low, res):
    if not re.search(r"crop|facteur\s+de\s+recadrage|coefficient\s+multiplicateur|[ée]quivalent|equivalent", low):
        return False
    f = _focal(low)
    if f is None:
        return False
    m = re.search(rf"(?:crop(?:\s+factor)?|facteur(?:\s+de\s+recadrage)?|coefficient(?:\s+multiplicateur)?)\s*(?:de\s+|of\s+|x\s*|×\s*|=\s*)?({_NUM})", low)
    sens = _sensor(low)
    if m:
        crop = _f(m.group(1))
    elif sens and sens[0] != "ff":
        crop = sens[3]
    else:
        return False
    if not 0.3 <= crop <= 10:
        return False
    N = _aperture(low)
    res.interpretation(rf"f = {_lnum(f, 1)}\ \text{{mm}},\ \times {_lnum(crop, 2)}", f"f = {_num(f, 1)} mm, × {_num(crop, 2)}")
    res.add(T("Focale équivalente (24 × 36)"), item(latex=rf"{_lnum(f, 1)} \times {_lnum(crop, 2)} = {_lnum(f * crop, 1)}\ \text{{mm}}",
                                                   text=f"{_num(f, 1)} × {_num(crop, 2)} = {_num(f * crop, 1)} mm"), primary=True)
    if N:
        res.add(T("Ouverture équivalente"), item(latex=rf"f/{_lnum(N, 2)} \times {_lnum(crop, 2)} \approx f/{_lnum(N * crop, 1)}",
                                                text=f"f/{_num(N, 2)} × {_num(crop, 2)} ≈ f/{_num(N * crop, 1)}",
                                                caption=T("pour la profondeur de champ, pas pour l'exposition")))
    res.add(T("Remarque"), note(T("Même angle de champ qu'un objectif de cette focale sur un capteur 24 × 36. Facteurs usuels : "
                                  "APS-C 1,5 (1,6 chez Canon), Micro 4/3 2, capteur 1 pouce 2,7.")))
    return True


# ================================================================== coordinates

_HEMI = {"n": 1, "s": -1, "e": 1, "w": -1, "o": -1}
_DMS_RX = (rf"(-?\d{{1,3}}(?:[.,]\d+)?)\s*°\s*(?:(\d{{1,2}}(?:[.,]\d+)?)\s*['′m]\s*)?(?:(\d{{1,2}}(?:[.,]\d+)?)\s*(?:\"|''|″|s(?![a-z]))\s*)?"
           r"([nsewo](?![a-z]))?")


def _dms_values(text):
    """[(decimal degrees, hemisphere letter or None)] for each D°M'S" in ``text``."""
    out = []
    for m in re.finditer(_DMS_RX, text):
        d = _f(m.group(1))
        v = abs(d) + (_f(m.group(2)) / 60 if m.group(2) else 0) + (_f(m.group(3)) / 3600 if m.group(3) else 0)
        if m.group(2) and _f(m.group(2)) >= 60 or m.group(3) and _f(m.group(3)) >= 60:
            raise ParseError(T("Minutes et secondes vont de 0 à 59."))
        hemi = m.group(4)
        sign = -1 if d < 0 else _HEMI.get(hemi, 1)
        out.append((sign * v, hemi))
    return out


def _dms_text(v, lat=None):
    """48.8566 -> 48° 51′ 23,76″ N (lat True/False picks N/S or E/W; None: sign)."""
    a = abs(v)
    d = int(a)
    mf = (a - d) * 60
    mi = int(mf)
    s = (mf - mi) * 60
    if round(s, 2) >= 60:
        s, mi = 0.0, mi + 1
    if mi >= 60:
        mi, d = mi - 60, d + 1
    hemi = "" if lat is None else " " + ((("N" if v >= 0 else "S") if lat else ("E" if v >= 0 else pick("O", "W"))))
    sign = "-" if v < 0 and lat is None else ""
    return f"{sign}{d}° {mi:02d}′ {_num(s, 2)}″{hemi}"


def _dmm_text(v, lat=None):
    a = abs(v)
    d = int(a)
    hemi = "" if lat is None else " " + ((("N" if v >= 0 else "S") if lat else ("E" if v >= 0 else pick("O", "W"))))
    return f"{'-' if v < 0 and lat is None else ''}{d}° {_num((a - d) * 60, 3)}′{hemi}"


def _coord_conv_answer(q, low, res):
    to_dec = re.search(r"d[ée]cima|decimal|\bdd\b", low)
    to_dms = re.search(r"\bdms\b|sexag[ée]simal|(?:degr[ée]s?|degrees?|°)\W*(?:et\s+|and\s+)?minutes?", low)
    if re.search(r"radian|\brad\b|grad", low):
        return False
    if "°" in q and re.search(r"\d\s*°\s*\d", q) and not to_dms:
        vals = _dms_values(low.replace("’", "'"))
        if not vals:
            return False
        lat_flags = [(h in ("n", "s")) if h else (k == 0 if len(vals) == 2 else None) for k, (_, h) in enumerate(vals)]
        for (v, h), is_lat in zip(vals, lat_flags):
            if is_lat and abs(v) > 90 or abs(v) > 180:
                raise ParseError(T("Latitude entre -90° et 90°, longitude entre -180° et 180°."))
        res.interpretation(_tex(", ".join(_dms_text(v, f) for (v, _), f in zip(vals, lat_flags))),
                           ", ".join(_dms_text(v, f) for (v, _), f in zip(vals, lat_flags)))
        dec = ", ".join(_num(v, 6) for v, _ in vals)
        res.add(T("Degrés décimaux"), item(latex=", ".join(rf"{_lnum(v, 6)}^\circ" for v, _ in vals), text=", ".join(f"{_num(v, 6)}°" for v, _ in vals)),
                primary=True)
        res.add(T("Degrés et minutes décimales"), _t(", ".join(_dmm_text(v, f) for (v, _), f in zip(vals, lat_flags))))
        m0 = re.search(_DMS_RX, low)
        res.add(T("Calcul"), item(latex=r"d + \frac{m}{60} + \frac{s}{3600}", text="d + m/60 + s/3600",
                                  caption=T("sud et ouest : valeurs négatives") if any(v < 0 for v, _ in vals) else None))
        del dec, m0
        return True
    if not to_dms or to_dec:
        return False
    nums = re.findall(r"(-?\d{1,3}[.,]\d+)\s*°?\s*([nsewo](?![a-z]))?", low)
    if not nums or len(nums) > 2:
        return False
    vals = [(-1 if h in ("s", "w", "o") else 1) * _f(n) for n, h in nums]
    lat_flags = [(h in ("n", "s")) if h else (k == 0 if len(vals) == 2 else None) for k, (_, h) in enumerate(nums)]
    if any(abs(v) > 180 for v in vals):
        return False
    res.interpretation(_tex(", ".join(_num(v, 6) + "°" for v in vals)), ", ".join(_num(v, 6) + "°" for v in vals))
    res.add(T("Degrés, minutes, secondes"), _t(", ".join(_dms_text(v, f) for v, f in zip(vals, lat_flags))), primary=True)
    res.add(T("Degrés et minutes décimales"), _t(", ".join(_dmm_text(v, f) for v, f in zip(vals, lat_flags))))
    res.add(T("Calcul"), _t(T("minutes = partie décimale × 60, secondes = reste des minutes × 60")))
    return True


_POINT_RX = (rf"\(?\s*(-?\d{{1,3}}(?:[.,]\d+)?)\s*°?\s*([ns])?\s*[,;]?\s+(-?\d{{1,3}}(?:[.,]\d+)?)\s*°?\s*([ewo])?\s*\)?"
             rf"|\(?\s*(-?\d{{1,3}}(?:\.\d+)?)\s*,\s*(-?\d{{1,3}}(?:\.\d+)?)\s*\)?")


def _point(text):
    t = text.strip(" .")
    dms = _dms_values(t) if "°" in t and re.search(r"\d\s*°\s*\d", t) else []
    if len(dms) == 2:
        return dms[0][0], dms[1][0]
    m = re.fullmatch(_POINT_RX, t)
    if not m:
        return None
    if m.group(1):
        lat = _f(m.group(1)) * (-1 if m.group(2) == "s" else 1)
        lon = _f(m.group(3)) * (-1 if m.group(4) in ("w", "o") else 1)
    else:
        lat, lon = float(m.group(5)), float(m.group(6))
    if abs(lat) > 90 or abs(lon) > 180:
        return None
    return lat, lon


def _two_points(rest):
    for sep in (r"\s+(?:et|and|to|vers|jusqu'[àa])\s+", r"\s+[àa]\s+", r"\s*;\s*", r"\s+-\s+"):
        parts = re.split(sep, rest, maxsplit=1)
        if len(parts) == 2:
            a, b = _point(parts[0]), _point(parts[1])
            if a and b:
                return ({"lat": a[0], "lon": a[1], "label": None}, {"lat": b[0], "lon": b[1], "label": None})
    return None


def _midpoint(a, b):
    p1, l1, p2, l2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    bx, by = math.cos(p2) * math.cos(l2 - l1), math.cos(p2) * math.sin(l2 - l1)
    pm = math.atan2(math.sin(p1) + math.sin(p2), math.hypot(math.cos(p1) + bx, by))
    lm = l1 + math.atan2(by, math.cos(p1) + bx)
    return math.degrees(pm), (math.degrees(lm) + 540) % 360 - 180


def _coord_txt(lat, lon):
    return f"{_num(abs(lat), 4)}° {'N' if lat >= 0 else 'S'}, {_num(abs(lon), 4)}° {'E' if lon >= 0 else pick('O', 'W')}"


def _route_answer(low, res):
    kind = ("bearing" if re.search(r"\bcap\b|bearing|azimut|heading|rel[eè]vement|direction", low) else
            "mid" if re.search(r"point\s+(?:du\s+)?milieu|mi-chemin|midpoint|halfway|milieu", low) else
            "dist" if re.search(r"distance|orthodrom|great[- ]circle|how\s+far", low) else None)
    if not kind:
        return False
    m = re.search(r"(?:entre|between|from|de|du|d'|des)\s+(.+)$", low)
    if not m:
        return False
    rest = m.group(1).strip()
    pair = _two_points(rest)
    if pair and not (re.search(r"°|\d\s*[nsewo]\b", rest) or
                     re.search(r"orthodrom|great[- ]circle|\bgps\b|coordonn|coordinat|latitude|\bcap\b|bearing|azimut|heading", low)):
        return False                            # « distance entre (1, 2) et (3, 4) »: plane geometry
    if pair is None:
        if kind == "dist":
            return False                        # place names: the geography handler answers distances
        from ..geography import _split_two
        pair = _split_two(rest)
        if not pair:
            return False
    a, b = pair
    if abs(a["lat"] - b["lat"]) < 1e-9 and abs(a["lon"] - b["lon"]) < 1e-9:
        raise ParseError(T("Les deux points sont confondus."))
    from ..geography import _compass
    d, _h = geo.haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
    b0 = geo.bearing_deg(a["lat"], a["lon"], b["lat"], b["lon"])
    b1 = (geo.bearing_deg(b["lat"], b["lon"], a["lat"], a["lon"]) + 180) % 360
    la = a["label"] or _coord_txt(a["lat"], a["lon"])
    lb = b["label"] or _coord_txt(b["lat"], b["lon"])
    res.interpretation(rf"\text{{{_esc(la)}}} \to \text{{{_esc(lb)}}}", f"{la} → {lb}")
    dist = item(latex=rf"\approx {_lnum(d, 0 if d >= 100 else 1)}\ \text{{km}}", text=f"≈ {_num(d, 0 if d >= 100 else 1)} km",
                caption=T("orthodromie (grand cercle), Terre sphérique de rayon %(r)s km", r=_num(geo.R_EARTH_KM, 1)))
    cap = item(latex=rf"{_lnum(b0, 1)}^\circ\ (\text{{{_compass(b0)}}})", text=f"{_num(b0, 1)}° ({_compass(b0)})",
               caption=T("cap initial, compté depuis le nord dans le sens des aiguilles d'une montre"))
    lm, om = _midpoint(a, b)
    mid = _t(_coord_txt(lm, om), caption=T("à mi-distance sur le grand cercle"))
    first = {"dist": (T("Distance orthodromique"), dist), "bearing": (T("Cap initial"), cap), "mid": (T("Point milieu"), mid)}[kind]
    res.add(first[0], first[1], primary=True)
    if kind != "dist":
        res.add(T("Distance orthodromique"), dist)
    if kind != "bearing":
        res.add(T("Cap initial"), cap)
    res.add(T("Cap final"), item(latex=rf"{_lnum(b1, 1)}^\circ\ (\text{{{_compass(b1)}}})", text=f"{_num(b1, 1)}° ({_compass(b1)})",
                                 caption=T("à l'arrivée : sur un grand cercle, le cap change en route")))
    if kind != "mid":
        res.add(T("Point milieu"), mid)
    res.add(T("Autres unités"), [_t(f"{_num(d / 1.852, 0 if d >= 100 else 1)} {pick('milles marins', 'nautical miles')}"),
                                 _t(f"{_num(d / 1.609344, 0 if d >= 100 else 1)} {pick('milles', 'miles')}")])
    res.add(T("Formules"), item(latex=r"\theta = \operatorname{atan2}\left(\sin\Delta\lambda\cos\varphi_2,\ \cos\varphi_1\sin\varphi_2 - \sin\varphi_1\cos\varphi_2\cos\Delta\lambda\right)",
                                text="θ = atan2(sin Δλ cos φ2, cos φ1 sin φ2 − sin φ1 cos φ2 cos Δλ)", caption=T("cap initial")))
    return True


# ================================================================== precious metals

TROY_G = 31.1034768
AVDP_OZ_G = 28.349523125
_HALLMARK = {9: 375, 10: 417, 14: 585, 18: 750, 22: 916, 24: 999}
_DENSITY = {"or": 19.32, "argent": 10.49, "platine": 21.45, "palladium": 12.02}
_METAL_RX = {"or": r"\bl'or\b|\bd'or\b|\ben\s+or\b|\bor\s+(?:\d+(?:[.,]\d+)?\s*(?:carats?|k\b|millièmes)|pur|fin|jaune|blanc|rose|massif)|\bgold\b|^or\s+\d+\s*(?:carats?|k\b|millièmes)",
             "argent": r"\bl'argent\b|\bd'argent\b|\bsilver\b", "platine": r"\bplatine\b|\bplatinum\b", "palladium": r"\bpalladium\b"}


def _metal(low):
    for k, rx in _METAL_RX.items():
        if re.search(rx, low):
            return k
    return None


def _metal_name(k):
    """« de l'or » / « of gold »."""
    return {"or": T("de l'or"), "argent": T("de l'argent"), "platine": T("du platine"), "palladium": T("du palladium")}[k]


def _metals_answer(low, res):
    metal = _metal(low)
    gem = re.search(r"diamant|diamond|pierres?\s+pr[ée]cieuses?|gemmes?|gems?(?:tones?)?|rubis|ruby|saphir|sapphire|[ée]meraude|emerald", low)
    # live prices
    if metal and re.search(r"\b(?:prix|cours|price|cost|combien\s+vaut|how\s+much\s+is)\b", low) and \
            not re.search(r"carat|karat|\bk\b|millièmes", low):
        res.interpretation(rf"\text{{{_esc(T('cours %(m)s', m=_metal_name(metal)))}}}", T("cours %(m)s", m=_metal_name(metal)))
        res.add(T("Cours"), note(T("Pas de données en direct : le cours des métaux précieux change à chaque instant. Il se donne en "
                                   "général par once troy (31,1035 g).")), primary=True)
        res.add(T("Conversions utiles"), [_t(T("prix au gramme = prix de l'once troy / 31,1035")),
                                          _t(T("prix au kilo = prix de l'once troy × 32,1507"))])
        return True
    # diamond carats
    m = re.search(rf"({_NUM})\s*(?:carats?|ct|cts)\b", low)
    if gem and m:
        ct = _f(m.group(1))
        res.interpretation(rf"\text{{{_esc(_num(ct, 3) + ' ' + T('carat(s)'))}}}", f"{_num(ct, 3)} {T('carat(s)')}")
        res.add(T("Masse"), item(latex=rf"{_lnum(ct, 3)} \times {_lnum(0.2, 1)}\ \text{{g}} = {_lnum(ct * 0.2, 4)}\ \text{{g}}",
                                 text=f"{_num(ct, 3)} × 0{pick(',', '.')}2 g = {_num(ct * 0.2, 4)} g"), primary=True)
        res.add(T("Autres unités"), [_t(f"{_num(ct * 200, 1)} mg"), _t(T("%(p)s points", p=_num(ct * 100, 1)))])
        res.add(T("Remarque"), note(T("Le carat métrique des pierres précieuses vaut exactement 200 mg ; le carat de l'or est autre "
                                      "chose : une proportion d'or pur (sur 24).")))
        return True
    m = re.search(rf"({_NUM})\s*(?:g|grammes?|mg)\b.*?(?:en|in|to)\s+carats?", low)
    if gem and m:
        g = _f(m.group(1)) / (1000 if re.search(r"\d\s*mg\b", low) else 1)
        res.interpretation(rf"{_lnum(g, 4)}\ \text{{g}} \to \text{{ct}}", f"{_num(g, 4)} g → ct")
        res.add(T("Carats"), _t(f"{_num(g / 0.2, 3)} ct"), primary=True)
        res.add(T("Remarque"), note(T("1 carat = 0,2 g exactement.")))
        return True
    # gold karats and fineness
    km = re.search(rf"({_NUM})\s*(?:carats?|karats?|kt|k)\b", low)
    mm = re.search(r"(\d{3})\s*(?:millièmes|milliemes|‰|/1000)|(?:or|gold)\s+(\d{3})\b|\b(\d{3})\s+(?:fine|fineness)", low)
    if (metal == "or" or re.search(r"karat|millièmes|milliemes|pureté|purete|purity|titre|fineness", low)) and (km or mm) and not gem:
        if km:
            k = _f(km.group(1))
            if not 0 < k <= 24:
                raise ParseError(T("Un titre en carats va de 0 à 24."))
            mil = k / 24 * 1000
        else:
            mil = float(next(g for g in mm.groups() if g))
            if not 0 < mil <= 1000:
                return False
            k = mil * 24 / 1000
        res.interpretation(rf"\text{{{_esc(T('or %(k)s carats', k=_num(k, 2)))}}}", T("or %(k)s carats", k=_num(k, 2)))
        main = item(latex=rf"\frac{{{_lnum(k, 2)}}}{{24}} = {_lnum(mil / 10, 2)}\,\%", text=f"{_num(k, 2)}/24 = {_num(mil / 10, 2)} %",
                    caption=T("proportion d'or pur en masse"))
        if km:
            res.add(T("Pureté"), main, primary=True)
            res.add(T("Titre"), _t(T("%(m)s millièmes", m=_num(mil, 1)) + (f" ({T('poinçon')} {_HALLMARK[int(k)]})" if k == int(k) and int(k) in _HALLMARK else "")))
        else:
            res.add(T("Carats"), _t(T("%(k)s carats", k=_num(k, 2))), primary=True)
            res.add(T("Pureté"), main)
        wm = re.search(rf"({_NUM})\s*(g|grammes?|kg)\b", low)
        if wm:
            w = _f(wm.group(1)) * (1000 if wm.group(2) == "kg" else 1)
            res.add(T("Or pur contenu"), _t(f"{_num(w * mil / 1000, 3)} g", caption=T("dans %(w)s g d'alliage", w=_num(w, 3))))
        res.add(T("Repères"), note(T("9 carats = 375 ‰, 14 carats = 585 ‰, 18 carats = 750 ‰ (or « 18 carats » des bijoux en France), "
                                     "22 carats = 916 ‰, 24 carats = or fin (999 ‰).")))
        return True
    # troy ounces
    tm = re.search(rf"({_NUM})\s*(onces?\s+troy|troy\s+ounces?|oz\s*t\b|ozt\b|onces?\s+d'or)", low)
    gm = re.search(rf"({_NUM})\s*(kg|kilos?|kilogrammes?|kilograms?|g|grammes?|grams?)\b", low)
    to_troy = re.search(r"(?:en|in|to|=)\s+(?:onces?\s+troy|troy\s+ounces?|oz\s*t\b|ozt)", low)
    if tm or (gm and to_troy) or re.fullmatch(r"(?:une?\s+|1\s+|an?\s+|the\s+)?(?:once\s+troy|troy\s+ounce)(?:\s+(?:en|in)\s+(?:g|grammes?|grams?))?", low):
        if tm and not to_troy:
            oz = _f(tm.group(1))
            g = oz * TROY_G
            res.interpretation(rf"{_lnum(oz, 4)}\ \text{{oz t}} \to \text{{g}}", f"{_num(oz, 4)} oz t → g")
            res.add(T("Masse"), _t(f"{_num(g, 4)} g" if g < 10000 else f"{_num(g / 1000, 4)} kg"), primary=True)
            res.add(T("Méthode"), _t(f"{_num(oz, 4)} × {_num(TROY_G, 7)} g"))
        elif gm:
            g = _f(gm.group(1)) * (1000 if gm.group(2).startswith("k") else 1)
            res.interpretation(rf"{_lnum(g, 4)}\ \text{{g}} \to \text{{oz t}}", f"{_num(g, 4)} g → oz t")
            res.add(T("Onces troy"), _t(f"{_num(g / TROY_G, 4)} oz t"), primary=True)
            res.add(T("Méthode"), _t(f"{_num(g, 4)} g / {_num(TROY_G, 7)} g"))
        else:
            res.interpretation(r"1\ \text{oz t}", "1 oz t")
            res.add(T("Masse"), _t(f"{_num(TROY_G, 7)} g"), primary=True)
        res.add(T("Remarque"), note(T("Once troy (métaux précieux) = 31,1034768 g, plus lourde que l'once courante (avoirdupois) "
                                      "de 28,3495 g. Lingot standard de banque centrale : environ 400 onces troy (12,4 kg).")))
        return True
    # density
    if metal and re.search(r"densit[ée]|masse\s+volumique|density", low):
        rho = _DENSITY[metal]
        res.interpretation(rf"\text{{{_esc(T('masse volumique %(m)s', m=_metal_name(metal)))}}}", T("masse volumique %(m)s", m=_metal_name(metal)))
        res.add(T("Masse volumique"), item(latex=rf"{_lnum(rho, 2)}\ \text{{g/cm}}^3", text=f"{_num(rho, 2)} g/cm³"), primary=True)
        res.add(T("Autres formes"), [_t(f"{_num(rho * 1000, 0)} kg/m³"), _t(T("densité %(d)s (par rapport à l'eau)", d=_num(rho, 2))),
                                     _t(T("1 kg occupe %(v)s cm³", v=_num(1000 / rho, 2)))])
        return True
    return False


# ================================================================== telephone calling codes

_CALLING = {
    "FRA": "33", "BEL": "32", "CHE": "41", "LUX": "352", "MCO": "377", "AND": "376", "DEU": "49", "AUT": "43", "ITA": "39", "ESP": "34",
    "PRT": "351", "GBR": "44", "IRL": "353", "NLD": "31", "DNK": "45", "SWE": "46", "NOR": "47", "FIN": "358", "ISL": "354", "POL": "48",
    "CZE": "420", "SVK": "421", "HUN": "36", "ROU": "40", "BGR": "359", "GRC": "30", "TUR": "90", "RUS": "7", "KAZ": "7", "UKR": "380",
    "HRV": "385", "SVN": "386", "SRB": "381", "MLT": "356", "CYP": "357", "EST": "372", "LVA": "371", "LTU": "370", "USA": "1", "CAN": "1",
    "MEX": "52", "BRA": "55", "ARG": "54", "CHL": "56", "COL": "57", "PER": "51", "VEN": "58", "CUB": "53", "HTI": "509", "MAR": "212",
    "DZA": "213", "TUN": "216", "EGY": "20", "SEN": "221", "CIV": "225", "CMR": "237", "COD": "243", "MDG": "261", "NGA": "234",
    "KEN": "254", "ZAF": "27", "ETH": "251", "MUS": "230", "JPN": "81", "CHN": "86", "KOR": "82", "PRK": "850", "IND": "91", "PAK": "92",
    "BGD": "880", "VNM": "84", "THA": "66", "IDN": "62", "PHL": "63", "MYS": "60", "SGP": "65", "HKG": "852", "TWN": "886", "AUS": "61",
    "NZL": "64", "ISR": "972", "LBN": "961", "SAU": "966", "ARE": "971", "IRN": "98", "IRQ": "964", "QAT": "974", "NCL": "687", "PYF": "689",
}
# French overseas departments and territories missing from the country list: code, French name, English name, folded aliases
_OVERSEAS = [("262", "La Réunion", "Reunion", ("reunion", "lareunion")), ("262", "Mayotte", "Mayotte", ("mayotte",)),
             ("590", "Guadeloupe", "Guadeloupe", ("guadeloupe",)), ("590", "Saint-Martin", "Saint Martin", ("saintmartin",)),
             ("590", "Saint-Barthélemy", "Saint Barthelemy", ("saintbarthelemy", "saintbarth")),
             ("596", "Martinique", "Martinique", ("martinique",)), ("594", "Guyane", "French Guiana", ("guyane", "frenchguiana", "guyanefrancaise")),
             ("508", "Saint-Pierre-et-Miquelon", "Saint Pierre and Miquelon", ("saintpierreetmiquelon", "saintpierreandmiquelon"))]


def _rows_by_iso():
    return {r[0]: i for i, r in enumerate(geo.places()["countries"])}


def _phone_answer(low, res):
    if not re.search(r"indicatif|calling\s+code|dial(?:l?ing)?\s+code|phone\s+code|telephone\s+code|country\s+code|pr[ée]fixe\s+t[ée]l[ée]phonique", low):
        return False
    lang = pick("fr", "en")
    rows = _rows_by_iso()
    nm = re.search(r"(?:\+|00)?\s*(\d{1,4})\b", low)
    rest = re.sub(r"(?:quel\s+est\s+l'|l'|le\s+|the\s+|what\s+is\s+the\s+|which\s+country\s+(?:has|uses)\s+(?:the\s+)?|quel\s+pays\s+a\s+l'|"
                  r"international\s+|internationaux\s+|t[ée]l[ée]phonique\s+|telephone\s+|phone\s+|country\s+|calling\s+|dial(?:l?ing)?\s+|"
                  r"indicatif\s+|code\s+|pr[ée]fixe\s+|du\s+pays\s+|for\s+|of\s+|de\s+la\s+|de\s+l'|du\s+|des\s+|de\s+|d'|pour\s+|en\s+|au\s+|aux\s+)",
                  " ", low)
    rest = re.sub(r"\s+", " ", rest).strip(" ?")
    note_dial = note(T("Depuis l'étranger : préfixe international (00 en Europe, 011 depuis l'Amérique du Nord, ou « + » sur un mobile), "
                       "puis l'indicatif, puis le numéro sans le 0 initial (France, Belgique, Suisse, Royaume-Uni…) ; en Italie, le 0 se garde."))
    if nm and not re.search(r"[a-z]{3,}", re.sub(r"indicatif|t[ée]l[ée]phonique|calling|code|country|dial\w*|phone|telephone|quel|pays|which|has|uses|the|international\w*|what|is|est|l'|pour|for|of|de|du|le", "", low)):
        code = nm.group(1)
        found = [geo.country_name(rows[iso], lang) for iso, c in _CALLING.items() if c == code and iso in rows]
        found += [pick(fr, en) for c, fr, en, _ in _OVERSEAS if c == code]
        if not found:
            raise ParseError(T("Indicatif +%(c)s absent de la table (environ 90 pays et territoires).", c=code))
        res.interpretation(rf"\text{{{_esc(T('indicatif +%(c)s', c=code))}}}", T("indicatif +%(c)s", c=code))
        res.add(T("Pays"), _t(", ".join(found)), primary=True)
        if code == "1":
            res.add(T("Plan de numérotation nord-américain"), note(T("+1 est partagé par les États-Unis, le Canada et une vingtaine de pays "
                                                                     "et territoires des Caraïbes et du Pacifique, distingués par l'indicatif régional.")))
        res.add(T("Remarque"), note_dial)
        return True
    key = geo.fold(rest)
    for c, fr, en, aliases in _OVERSEAS:
        if key in aliases:
            res.interpretation(rf"\text{{{_esc(pick(fr, en))}}}", pick(fr, en))
            res.add(T("Indicatif téléphonique"), _t(f"+{c}"), primary=True)
            res.add(T("Remarque"), note_dial)
            return True
    row = geo.find_country(rest) if rest else None
    if row is None:
        return False
    iso = geo.iso_of(row)
    name = geo.country_name(row, lang)
    code = _CALLING.get(iso)
    res.interpretation(rf"\text{{{_esc(name)}}}", name)
    if code is None:
        res.add(T("Indicatif téléphonique"), note(T("Absent de la table (environ 90 pays et territoires principaux).")), primary=True)
    else:
        res.add(T("Indicatif téléphonique"), _t(f"+{code}"), primary=True)
        shared = [geo.country_name(rows[i], lang) for i, c in _CALLING.items() if c == code and i != iso and i in rows]
        if shared:
            res.add(T("Partagé avec"), _t(", ".join(shared)))
    res.add(T("Code pays ISO 3166"), _t(iso, caption=T("alpha-3 (codes des pays, pas un indicatif)")))
    res.add(T("Remarque"), note_dial)
    return True


# ================================================================== zodiac, birthstones, wedding anniversaries

_ZODIAC = [  # start (month, day), French, English, symbol, element
    ((3, 21), "Bélier", "Aries", "♈", "fire"), ((4, 20), "Taureau", "Taurus", "♉", "earth"), ((5, 21), "Gémeaux", "Gemini", "♊", "air"),
    ((6, 21), "Cancer", "Cancer", "♋", "water"), ((7, 23), "Lion", "Leo", "♌", "fire"), ((8, 23), "Vierge", "Virgo", "♍", "earth"),
    ((9, 23), "Balance", "Libra", "♎", "air"), ((10, 23), "Scorpion", "Scorpio", "♏", "water"), ((11, 22), "Sagittaire", "Sagittarius", "♐", "fire"),
    ((12, 22), "Capricorne", "Capricorn", "♑", "earth"), ((1, 20), "Verseau", "Aquarius", "♒", "air"), ((2, 19), "Poissons", "Pisces", "♓", "water"),
]


def _zodiac_of(month, day):
    best = None
    for k, (start, *_rest) in enumerate(_ZODIAC):
        if (month, day) >= start:
            if best is None or start > _ZODIAC[best][0]:
                best = k
    if best is None:                                  # 1 to 19 January
        best = 9
    return best


def _element(e):
    return {"fire": T("feu"), "earth": T("terre"), "air": T("air"), "water": T("eau")}[e]


def _md_text(month, day):
    from .dates import _MONTHS_EN, _MONTHS_FR
    if pick("fr", "en") == "fr":
        return f"{'1er' if day == 1 else day} {_MONTHS_FR[month - 1]}"
    return f"{_MONTHS_EN[month - 1].capitalize()} {day}"


def _zodiac_answer(low, res):
    if re.search(r"chinois|chinese", low):
        return False
    m = re.fullmatch(r"(?:quel\s+est\s+(?:le\s+|mon\s+)?|what(?:'s|\s+is)\s+(?:the\s+|my\s+)?|which\s+)?"
                     r"(?:signe\s+(?:astrologique|du\s+zodiaque|zodiacal)|signe|zodiac\s+sign|star\s+sign|astrological\s+sign|sun\s+sign|zodiac)\s+"
                     r"(?:de\s+quelqu'un\s+|d'une\s+personne\s+)?(?:ne\s+|nee\s+|born\s+)?(?:pour\s+|du\s+|de\s+|le\s+|for\s+|of\s+|on\s+|the\s+|au\s+)*(.+)",
                     strip_accents(low))
    if not m:
        return False
    from .dates import _parse_date

    class _Probe:
        volatile = False
    d = _parse_date(m.group(1), _Probe())
    if d is None:
        return False
    k = _zodiac_of(d.month, d.day)
    (sm, sd), fr, en, sym, el = _ZODIAC[k]
    nm, nd = _ZODIAC[(k + 1) % 12][0]
    import datetime as dt
    end = dt.date(2001, nm, nd) - dt.timedelta(days=1)
    res.interpretation(rf"\text{{{_esc(_md_text(d.month, d.day))}}}", _md_text(d.month, d.day))
    res.add(T("Signe du zodiaque"), _t(f"{pick(fr, en)} {sym}"), primary=True)
    res.add(T("Période"), _t(T("du %(a)s au %(b)s", a=_md_text(sm, sd), b=_md_text(end.month, end.day))))
    res.add(T("Élément"), _t(_element(el)))
    res.add(T("Remarque"), note(T("Zodiaque tropical de l'astrologie occidentale ; les dates limites varient d'un jour selon les années. "
                                  "Les signes ne correspondent plus aux constellations (précession) et n'ont aucune valeur prédictive.")))
    return True


_BIRTHSTONES = [  # French, English (modern list, Jewelers of America 1912, updated), alternatives
    ("grenat", "garnet", ""), ("améthyste", "amethyst", ""), ("aigue-marine", "aquamarine", "bloodstone"), ("diamant", "diamond", ""),
    ("émeraude", "emerald", ""), ("perle", "pearl", "alexandrite, moonstone"), ("rubis", "ruby", ""), ("péridot", "peridot", "spinel, sardonyx"),
    ("saphir", "sapphire", ""), ("opale", "opal", "tourmaline"), ("topaze", "topaz", "citrine"), ("turquoise", "turquoise", "tanzanite, zircon"),
]
_ALT_FR = {"bloodstone": "héliotrope", "alexandrite, moonstone": "alexandrite, pierre de lune", "spinel, sardonyx": "spinelle, sardonyx",
           "tourmaline": "tourmaline", "citrine": "citrine", "tanzanite, zircon": "tanzanite, zircon"}


def _birthstone_answer(low, res):
    if not re.search(r"pierres?\s+(?:de\s+naissance|du\s+mois|porte-bonheur\s+du\s+mois)|birth\s*stones?", low):
        return False
    from .dates import _MONTHS_EN, _MONTHS_FR, _month_index
    mo = None
    for w in re.findall(r"[a-zéû]+", low):
        if len(w) >= 3 and w not in ("des", "pierre", "pierres", "naissance", "mois", "birthstone", "birthstones", "for", "the", "pour", "quelle", "est",
                                     "what", "stone", "stones", "birth", "porte", "bonheur", "list", "liste", "les", "all", "toutes"):
            mo = _month_index(w) or mo
    if mo is None:
        m = re.search(r"\b(\d{1,2})\s*/\s*(\d{1,2})\b", low)
        if m:
            mo = int(m.group(2))
    lang = pick("fr", "en")

    def stone(k):
        fr, en, alt = _BIRTHSTONES[k]
        main = fr if lang == "fr" else en
        alt_t = (_ALT_FR.get(alt, alt) if lang == "fr" else alt)
        return main + (f" ({T('ou')} {alt_t})" if alt else "")
    if mo is None:
        res.interpretation(rf"\text{{{_esc(T('pierres de naissance'))}}}", T("pierres de naissance"))
        res.add(T("Pierres de naissance"), [_t(stone(k), caption=pick(_MONTHS_FR, [x.capitalize() for x in _MONTHS_EN])[k]) for k in range(12)], primary=True)
    else:
        name = pick(_MONTHS_FR[mo - 1], _MONTHS_EN[mo - 1].capitalize())
        res.interpretation(rf"\text{{{_esc(name)}}}", name)
        res.add(T("Pierre de naissance"), _t(stone(mo - 1)), primary=True)
    res.add(T("Remarque"), note(T("Liste moderne la plus répandue (bijoutiers américains, 1912, mise à jour depuis) ; d'autres traditions existent.")))
    return True


_NOCES_FR = {1: "coton", 2: "cuir", 3: "froment", 4: "cire", 5: "bois", 6: "chypre", 7: "laine", 8: "coquelicot", 9: "faïence", 10: "étain",
             11: "corail", 12: "soie", 13: "muguet", 14: "plomb", 15: "cristal", 16: "saphir", 17: "rose", 18: "turquoise", 19: "cretonne",
             20: "porcelaine", 21: "opale", 22: "bronze", 23: "béryl", 24: "satin", 25: "argent", 26: "jade", 27: "acajou", 28: "nickel",
             29: "velours", 30: "perle", 31: "basane", 32: "cuivre", 33: "porphyre", 34: "ambre", 35: "rubis", 36: "mousseline", 37: "papier",
             38: "mercure", 39: "crêpe", 40: "émeraude", 41: "fer", 42: "nacre", 43: "flanelle", 44: "topaze", 45: "vermeil", 46: "lavande",
             47: "cachemire", 48: "améthyste", 49: "cèdre", 50: "or", 55: "orchidée", 60: "diamant", 65: "palissandre", 70: "platine",
             75: "albâtre", 80: "chêne"}
_ANNIV_EN = {1: "paper", 2: "cotton", 3: "leather", 4: "linen (or fruit and flowers)", 5: "wood", 6: "sugar (or iron)", 7: "wool (or copper)",
             8: "bronze", 9: "pottery", 10: "tin (or aluminium)", 11: "steel", 12: "silk", 13: "lace", 14: "ivory", 15: "crystal", 20: "china",
             25: "silver", 30: "pearl", 35: "coral", 40: "ruby", 45: "sapphire", 50: "gold", 55: "emerald", 60: "diamond", 65: "blue sapphire",
             70: "platinum"}


def _noces_word(name):
    """« noces d'or » / « noces de coton »."""
    return ("noces d'" if name[0] in "aeéèiouyâê" else "noces de ") + name


def _wedding_answer(low, res):
    fr = re.search(r"\bnoces\b|anniversaires?\s+de\s+mariage", low)
    en = re.search(r"wedding\s+anniversar|anniversary\s+(?:gift|name|material)|(?:\w+)\s+anniversary$", low)
    if not (fr or en):
        return False
    lang = pick("fr", "en")
    table = _NOCES_FR if lang == "fr" else _ANNIV_EN
    m = re.search(r"\b(\d{1,2})\s*(?:ans?|years?|e|ème|eme|th|st|nd|rd)?\b", low)
    if m:
        n = int(m.group(1))
        if not 1 <= n <= 99:
            return False
        res.interpretation(rf"\text{{{_esc(T('%(n)s ans de mariage', n=n))}}}", T("%(n)s ans de mariage", n=n))
        if n in table:
            name = table[n]
            res.add(T("Nom"), _t(_noces_word(name) if lang == "fr" else f"{name} anniversary"), primary=True)
        else:
            res.add(T("Nom"), note(T("Pas de nom traditionnel pour %(n)s ans dans cette liste.", n=n)), primary=True)
        nxt = min((k for k in table if k > n), default=None)
        if nxt:
            res.add(T("Prochain"), _t(f"{nxt} : " + (_noces_word(table[nxt]) if lang == "fr" else table[nxt])))
    else:
        found = None
        if fr:                                          # « noces d'or », even on the English page
            for k, name in _NOCES_FR.items():
                if re.search(rf"\bnoces\s+(?:de\s+|d')?{re.escape(strip_accents(name))}\b", strip_accents(low)):
                    found = k
                    break
        if found is None and en:
            for k, name in _ANNIV_EN.items():
                base = name.split(" (")[0]
                if re.search(rf"\b(?:{re.escape(base)}|{re.escape(base)}en)\b", low):
                    found = k
                    break
        if found is None:
            if re.search(r"liste|list|tous|all", low) or re.fullmatch(r"(?:les\s+)?noces|(?:the\s+)?wedding\s+anniversar(?:y|ies)(?:\s+names)?|anniversaires?\s+de\s+mariage", low):
                res.interpretation(rf"\text{{{_esc(T('anniversaires de mariage'))}}}", T("anniversaires de mariage"))
                keys = [1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 70]
                res.add(T("Anniversaires de mariage"), [_t(_noces_word(table[k]) if lang == "fr" else table[k], caption=T("%(n)s ans", n=k))
                                                        for k in keys if k in table], primary=True)
            else:
                return False
        else:
            if fr:
                shown = _noces_word(_NOCES_FR[found]) if lang == "fr" else T("%(n)s ans de mariage", n=found)
            else:
                shown = _ANNIV_EN[found].split(" (")[0] + " anniversary"
            res.interpretation(rf"\text{{{_esc(shown)}}}", shown)
            res.add(T("Années de mariage"), _t(T("%(n)s ans", n=found)), primary=True)
    res.add(T("Remarque"), note(T("Liste traditionnelle française ; elle varie selon les sources et les pays.") if lang == "fr" else
                                T("Liste traditionnelle anglo-saxonne (Royaume-Uni et États-Unis diffèrent parfois) ; elle varie selon les sources.")))
    return True


# ================================================================== entry point

_CUE = re.compile(r"format|papier|paper|feuille|sheet|enveloppe|envelope|dpi|ppi|\bppp\b|pixels?|\bpx\b|r[ée]solution|points?|\bpt\b|pica|didot|"
                  r"cic[ée]ro|ouverture|aperture|f\s*/\s*\d|exposition|exposure|\bev\b|\bil\b|profondeur|depth|hyperfocal|angle\s+de|champ|"
                  r"field\s+of|angle\s+of|\bfov\b|crop|recadrage|multiplicateur|[ée]quivalent|°|d[ée]cima|minutes|\bdms\b|sexag|orthodrom|"
                  r"great[- ]circle|\bcap\b|bearing|azimut|heading|rel[eè]vement|direction|milieu|midpoint|halfway|mi-chemin|distance|"
                  r"carats?|karats?|\d\s*k\b|kt\b|millièmes|milliemes|once|ounce|troy|ozt|oz\s*t|lingot|diamant|diamond|gem|densit|density|"
                  r"masse\s+volumique|\bor\b|gold|argent|silver|platin|palladium|indicatif|calling|dial|phone|country\s+code|pr[ée]fixe|"
                  r"signe|zodia|astrolog|star\s+sign|sun\s+sign|pierre|birth\s*stone|noces|anniversa|tablo[iï]d|ledger|letter|lettre|legal", re.I)


def handle_print_photo_geo(q, res):
    if not _CUE.search(q):
        return False
    low = q.lower().replace("’", "'").replace("′", "'").replace("″", '"').strip().rstrip("?").strip()
    low = re.sub(r"\s+", " ", low)
    if _coord_conv_answer(q, low, res):
        return True
    for f in (_route_answer, _ev_answer, _dof_answer, _fov_answer, _crop_answer, _paper_answer, _dpi_answer, _typo_answer,
              _metals_answer, _phone_answer, _zodiac_answer, _birthstone_answer, _wedding_answer):
        if f(low, res):
            return True
    return False
