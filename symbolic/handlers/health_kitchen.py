"""Health, cooking and sizes: due date, blood alcohol and alcohol units, daily water, body fat (US Navy), sleep cycles,
cups and spoons to grams by ingredient, oven thermostat and gas mark, scaling a recipe, egg cooking times, shoe,
clothing and ring sizes. Every answer states its convention: these are estimates and usual tables."""

from __future__ import annotations

import datetime as dt
import math
import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import colon, item, note

_NUM = r"(\d+(?:[.,]\d+)?)"


def _f(s):
    return float(s.replace(",", "."))


def _g(x, nd=2):
    """Short decimal: 2.45, 180, 0.3."""
    s = f"{x:.{nd}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _txt(s, caption=None):
    safe = re.sub(r"([%_#&$])", r"\\\1", s)
    for sym, cmd in (("≈", r"\approx"), ("→", r"\to"), ("×", r"\times")):     # math symbols outside \text (KaTeX strict)
        safe = safe.replace(sym, "}" + cmd + r"\text{")
    latex = (r"\text{" + safe + "}").replace(r"\text{}", "").replace(r"\text{ ", r"\ \text{").replace(r" }", r"}\ ")
    return item(latex=latex, text=s, caption=caption)


def _interp(res, s):
    res.interpretation(_txt(s)["latex"], s)


def _hm(minutes):
    minutes = int(round(minutes)) % (24 * 60)
    return f"{minutes // 60}:{minutes % 60:02d}" if pick("fr", "en") == "en" else f"{minutes // 60} h {minutes % 60:02d}"


# ================================================================== pregnancy: due date

def _due_date(low, res):
    m = (re.search(r"(?:date\s+(?:prevue\s+)?d'accouchement|terme(?:\s+de\s+(?:la\s+)?grossesse)?|date\s+du\s+terme|dpa)\b.*?"
                   r"(?:ddr|(?:dernieres?\s+)?regles|debut\s+des\s+regles)\s*(?:le\s+|du\s+|:\s*|=\s*)?(.+)", low)
         or re.search(r"(?:due\s+date|pregnancy\s+due\s+date|estimated\s+due\s+date|edd)\b.*?(?:lmp|last\s+(?:menstrual\s+)?period)"
                      r"\s*(?:on\s+|of\s+|was\s+|:\s*|=\s*)?(.+)", low)
         or re.search(r"(?:ddr|dernieres\s+regles)\s*(?:le\s+|du\s+|:\s*)?(.+?)\s*,?\s*(?:date\s+d'accouchement|terme)$", low))
    if not m:
        return False
    from .dates import _date_long, _parse_date, _today
    text = m.group(1)
    mc = re.search(r",?\s*(?:cycles?\s+(?:de\s+)?|cycle\s+length\s+(?:of\s+)?)(\d{2})\s*(?:jours|days)?", text)
    cycle = int(mc.group(1)) if mc else 28
    if mc:
        text = text[:mc.start()]
    lmp = _parse_date(text.strip(" ,"), res)
    if lmp is None:
        return False
    if not 21 <= cycle <= 40:
        raise ParseError(T("Cycle entre 21 et 40 jours."))
    shift = cycle - 28
    due = lmp + dt.timedelta(days=280 + shift)
    fr_term = lmp + dt.timedelta(days=287 + shift)
    conception = lmp + dt.timedelta(days=14 + shift)
    res.interpretation(rf"\text{{{T('premier jour des dernières règles')}{colon()}{_date_long(lmp)}}}",
                       f"{T('premier jour des dernières règles')}{colon()}{_date_long(lmp)}")
    res.add(T("Date prévue d'accouchement"), [_txt(_date_long(due), caption=T("40 semaines d'aménorrhée, soit 280 jours (règle de Naegele)"))], primary=True)
    res.add(T("Autres repères"), [_txt(_date_long(fr_term), caption=T("terme à 41 SA, souvent retenu en France")),
                                   _txt(_date_long(conception), caption=T("conception, vers le 14e jour du cycle"))])
    today = _today()
    days = (today - lmp).days
    if 0 <= days <= 300:
        res.volatile = True
        w, d = divmod(days - shift, 7)
        tri = 1 if w < 14 else 2 if w < 28 else 3
        res.add(T("Aujourd'hui"), [_txt(T("%(w)s SA + %(d)s j (%(g)s semaines de grossesse)", w=w, d=d, g=max(w - 2, 0))),
                                    _txt(T("trimestre %(t)s", t=tri))])
    notes = [note(T("Estimation : seule une naissance sur vingt environ a lieu le jour prévu ; la plupart surviennent dans les deux "
                    "semaines autour. L'échographie du premier trimestre fixe le terme plus précisément."))]
    if shift:
        notes.append(note(T("Cycle de %(c)s jours : dates décalées de %(s)s jours par rapport au cycle de 28 jours.", c=cycle, s=shift)))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== alcohol

_ETHANOL = 0.789          # g/mL


def _drink_grams(low):
    """(grams of alcohol, description) from « 3 verres », "4 drinks", « 2 bières de 50 cl à 5 % »."""
    total, parts = 0.0, []
    for m in re.finditer(rf"(\d+)\s*(?:x\s*)?(?:verres?|bieres?|biere|demis?|pintes?|coupes?|ballons?|shots?|bouteilles?|canettes?|"
                         rf"glass(?:es)?|beers?|pints?|cans?|bottles?|shots?)?\s*(?:de\s+|of\s+)?{_NUM}\s*(cl|ml|l|dl)\s*"
                         rf"(?:a|de|of|at)?\s*{_NUM}\s*(?:%|degres|°|abv)", low):
        n, vol, unit, pct = int(m.group(1)), _f(m.group(2)), m.group(3), _f(m.group(4))
        ml = vol * {"cl": 10, "ml": 1, "l": 1000, "dl": 100}[unit]
        g = n * ml * pct / 100 * _ETHANOL
        total += g
        parts.append(f"{n} × {_g(ml, 0)} mL {pick('à', 'at')} {_g(pct, 1)} %")
    if parts:
        return total, ", ".join(parts)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(verres?\s+standards?|verres?|unites?\s+d'alcool|standard\s+drinks?|drinks?|units?|consos?|consommations?)", low)
    if not m:
        return None, None
    n, kind = _f(m.group(1)), m.group(2)
    if kind.startswith(("unit", "unite")) and pick("fr", "en") == "en" or kind.startswith("units"):
        per = 8.0
    elif kind.startswith(("standard", "drink")):
        per = 14.0
    else:
        per = 10.0
    return n * per, T("%(n)s × %(g)s g d'alcool pur", n=_g(n, 1), g=_g(per, 0))


def _blood_alcohol(low, res):
    if not re.search(r"alcoolemie|taux\s+d'alcool(?:\s+dans\s+le\s+sang)?|blood\s+alcohol|\bbac\b|alcool\s+dans\s+le\s+sang", low):
        return False
    grams, desc = _drink_grams(low)
    mw = re.search(rf"{_NUM}\s*(?:kg|kilos?)\b", low)
    mlb = re.search(rf"{_NUM}\s*(?:lbs?|pounds?)\b", low)
    male = re.search(r"\bhomme\b|\bmale\b|\bman\b|\bmasculin\b", low)
    female = re.search(r"\bfemme\b|\bfemale\b|\bwoman\b|\bfeminin\b", low)
    if grams is None or not (mw or mlb) or not (male or female):
        if not re.search(r"\d", low):
            return False
        raise ParseError(T("Donnez le sexe, la masse et les verres, par ex. « alcoolémie homme 80 kg 3 verres après 1 h »."))
    mass = _f(mw.group(1)) if mw else _f(mlb.group(1)) * 0.45359237
    mh = re.search(rf"(?:apres|after|en|in|over|pendant|depuis|since)\s+{_NUM}\s*(?:h|heures?|hours?|hrs?)\b|{_NUM}\s*(?:h|heures?|hours?)\s+(?:apres|plus\s+tard|later)", low)
    hours = _f(mh.group(1) or mh.group(2)) if mh else 0.0
    r = 0.7 if male else 0.6
    beta = 0.15
    peak = grams / (r * mass)
    now = max(peak - beta * hours, 0.0)
    sex = pick("homme", "man") if male else pick("femme", "woman")
    res.interpretation(rf"\text{{{sex}, {_g(mass, 1)} kg, {_g(grams, 1)} g {T('d’alcool')}, t = {_g(hours, 1)} h}}",
                       f"{sex}, {_g(mass, 1)} kg, {_g(grams, 1)} g {T('d’alcool')}, t = {_g(hours, 1)} h")
    res.add(T("Alcoolémie estimée"), [item(latex=rf"\frac{{{_g(grams, 1)}}}{{{r} \times {_g(mass, 1)}}} - {beta} \times {_g(hours, 1)} \approx {_g(now)}\ \mathrm{{g/L}}",
                                           text=f"{_g(grams, 1)} / ({r} × {_g(mass, 1)}) − {beta} × {_g(hours, 1)} ≈ {_g(now)} g/L",
                                           caption=T("formule de Widmark")),
                                      _txt(f"≈ {_g(now / 10, 3)} % BAC ({_g(now * 100, 0)} mg/100 mL)")], primary=True)
    lines = [_txt(desc, caption=T("alcool bu")), _txt(f"{_g(peak)} g/L", caption=T("pic, sans élimination"))]
    if now > 0:
        lines.append(_txt(T("%(h)s h", h=_g(now / beta, 1)), caption=T("pour revenir à 0, à %(b)s g/L par heure", b=beta)))
    if now > 0.5:
        lines.append(_txt(T("%(h)s h", h=_g((now - 0.5) / beta, 1)), caption=T("pour descendre sous 0,5 g/L")))
    res.add(T("Détails"), lines)
    res.add(T("Limites légales de conduite"), [note(T("France : 0,5 g/L (0,2 g/L en permis probatoire)")),
                                                note(T("Canada et Québec : 0,08 % (0,8 g/L) au Code criminel ; zéro pour les jeunes conducteurs au Québec")),
                                                note(T("États-Unis : 0,08 %"))])
    res.add(T("Avertissement"), note(T("Estimation grossière : l'alcoolémie réelle dépend du repas, de la vitesse de consommation, du foie, "
                                       "des médicaments… (élimination de 0,10 à 0,20 g/L par heure). Ne vous en servez jamais pour décider de "
                                       "conduire : seul un éthylotest le dit, et le plus sûr est de ne pas conduire après avoir bu.")))
    return True


def _alcohol_units(low, res):
    if not re.search(r"unites?\s+d'alcool|alcohol\s+units?|units?\s+of\s+alcohol|verres?\s+standards?|standard\s+drinks?|"
                     r"grammes?\s+d'alcool|grams?\s+of\s+alcohol|degre\s+d'alcool", low):
        return False
    if re.search(r"alcoolemie|blood\s+alcohol|\bbac\b", low):
        return False
    mv = re.search(rf"{_NUM}\s*(cl|ml|l|dl)\b", low)
    mp = re.search(rf"{_NUM}\s*(?:%|degres|°|abv)", low)
    named = {"bouteille de vin": (75, 12), "bottle of wine": (750 / 10, 12), "pinte": (56.8, 5), "pint": (56.8, 5), "demi": (25, 5),
             "canette": (33, 5), "can of beer": (35.5, 5)}
    if mv:
        ml = _f(mv.group(1)) * {"cl": 10, "ml": 1, "l": 1000, "dl": 100}[mv.group(2)]
    else:
        key = next((k for k in named if k in low), None)
        if not key:
            if not re.search(r"\d", low):
                return False
            raise ParseError(T("Donnez le volume et le degré, par ex. « unités d'alcool 75 cl à 12 % »."))
        ml = named[key][0] * 10
    if not mp:
        raise ParseError(T("Donnez le degré d'alcool, par ex. « 50 cl à 5 % »."))
    pct = _f(mp.group(1))
    if not 0 < pct <= 100:
        raise ParseError(T("Degré entre 0 et 100 %."))
    pure_ml = ml * pct / 100
    grams = pure_ml * _ETHANOL
    res.interpretation(rf"{_g(ml, 1)}\ \mathrm{{mL}}\ \text{{{T('à')}}}\ {_g(pct, 1)}\,\%", f"{_g(ml, 1)} mL {T('à')} {_g(pct, 1)} %")
    res.add(T("Alcool pur"), [item(latex=rf"{_g(ml, 1)} \times {_g(pct / 100, 4)} \times 0.789 \approx {_g(grams, 1)}\ \mathrm{{g}}",
                                   text=f"{_g(ml, 1)} × {_g(pct / 100, 4)} × 0.789 ≈ {_g(grams, 1)} g",
                                   caption=T("volume × degré × masse volumique de l'éthanol (0,789 g/mL)"))], primary=True)
    res.add(T("En unités"), [_txt(_g(grams / 10, 1), caption=T("verres standard français (10 g)")),
                             _txt(_g(pure_ml / 10, 1), caption=T("unités britanniques (10 mL, environ 8 g)")),
                             _txt(_g(grams / 14, 1), caption=T("standard drinks américains (14 g)")),
                             _txt(_g(grams / 13.45, 1), caption=T("verres standard canadiens (13,45 g)"))])
    res.add(T("Repère"), note(T("Repères à moindre risque : en France, pas plus de 10 verres standard (10 g) par semaine ni plus de 2 par jour ; au Royaume-Uni, "
                                "pas plus de 14 unités par semaine.")))
    return True


# ================================================================== water, body fat, sleep

def _water(low, res):
    if not re.search(r"besoins?\s+(?:en\s+|d')eau|combien\s+(?:de\s+litres\s+)?d'eau\s+(?:boire|par\s+jour|faut-il)|quantite\s+d'eau|"
                     r"how\s+much\s+water|daily\s+water|water\s+(?:intake|needs?)", low):
        return False
    mw = re.search(rf"{_NUM}\s*(?:kg|kilos?)\b", low)
    mlb = re.search(rf"{_NUM}\s*(?:lbs?|pounds?)\b", low)
    if not (mw or mlb):
        if not re.search(r"\d", low):
            rest = re.sub(r"besoins?\s+(?:quotidiens?\s+)?(?:en\s+|d')eau|combien\s+(?:de\s+litres\s+)?d'eau|how\s+much\s+water|daily\s+water|"
                          r"water\s+(?:intake|needs?)|quantite\s+d'eau|\b(?:quels?|sont|les|mes|mon|ma|faut-il|faut|il|boire|par|jour|"
                          r"quotidiens?|recommandee?s?|un|adulte|should|do|i|we|you|drink|per|a|day|daily|for|an|adult|recommended|"
                          r"what|is|the|my|how|much|de|d'|en|eau|water)\b", " ", low)
            if rest.strip(" ,.?"):
                return False
            res.interpretation(rf"\text{{{T('besoins quotidiens en eau')}}}", T("besoins quotidiens en eau"))
            res.add(T("Repères"), [_txt(T("femme : environ 2,0 L par jour"), caption=T("eau totale, aliments compris (EFSA)")),
                                   _txt(T("homme : environ 2,5 L par jour"), caption=T("eau totale, aliments compris (EFSA)"))], primary=True)
            res.add(T("Remarque"), note(T("Les aliments en apportent environ 20 % ; le reste vient des boissons. Plus par temps chaud et pendant "
                                          "un effort.")))
            return True
        raise ParseError(T("Donnez la masse, par ex. « besoin en eau 70 kg »."))
    kg = _f(mw.group(1)) if mw else _f(mlb.group(1)) * 0.45359237
    lo, hi = 0.030 * kg, 0.035 * kg
    res.interpretation(rf"{_g(kg, 1)}\ \mathrm{{kg}}", f"{_g(kg, 1)} kg")
    res.add(T("Eau par jour"), [item(latex=rf"30\text{{ à }}35\ \mathrm{{mL/kg}} \times {_g(kg, 1)}\ \mathrm{{kg}} \approx {_g(lo, 1)}\text{{ à }}{_g(hi, 1)}\ \mathrm{{L}}"
                                     if pick(True, False) else
                                     rf"30\text{{ to }}35\ \mathrm{{mL/kg}} \times {_g(kg, 1)}\ \mathrm{{kg}} \approx {_g(lo, 1)}\text{{ to }}{_g(hi, 1)}\ \mathrm{{L}}",
                                     text=f"30–35 mL/kg × {_g(kg, 1)} kg ≈ {_g(lo, 1)}–{_g(hi, 1)} L",
                                     caption=T("eau totale, aliments compris"))], primary=True)
    res.add(T("À boire"), _txt(f"≈ {_g(0.8 * lo, 1)}–{_g(0.8 * hi, 1)} L", caption=T("les aliments apportent environ 20 %")))
    res.add(T("Remarque"), note(T("Repère usuel de 30 à 35 mL par kg et par jour pour un adulte ; plus par temps chaud, en cas d'effort ou de "
                                  "fièvre. Avis médical en cas de maladie cardiaque ou rénale.")))
    return True


# ================================================================== ideal weight, protein, steps

_MALE = r"\b(?:homme|male|man|masculin|men|garcon)\b"
_FEMALE = r"\b(?:femme|female|woman|feminin|women|fille)\b"


def _height_cm(low):
    """Height in cm from « 180 cm », « 1,80 m », « 1 m 80 », « 5'11" », "5 ft 11 in" (None when absent)."""
    m = re.search(r"(\d)\s*m\s*(\d{2})\b", low)
    if m:
        return int(m.group(1)) * 100 + int(m.group(2))
    m = re.search(rf"{_NUM}\s*(cm|m)\b(?!\s*\d)", low)
    if m:
        return _f(m.group(1)) * (100 if m.group(2) == "m" else 1)
    m = re.search(r"(\d)\s*(?:ft|'|feet|foot)\s*(?:(\d{1,2})\s*(?:in|\"|inches?)?)?", low)
    if m:
        return (int(m.group(1)) * 12 + int(m.group(2) or 0)) * 2.54
    return None


def _ideal_weight(low, res):
    if not re.search(r"poids\s+(?:ideal|de\s+forme|sante)|ideal\s+(?:body\s+)?weight|healthy\s+weight\s+(?:for|range)", low):
        return False
    h = _height_cm(low)
    if h is None:
        raise ParseError(T("Donnez la taille, par ex. « poids idéal homme 175 cm »."))
    if not 120 <= h <= 230:
        raise ParseError(T("Taille non plausible : donnez-la en centimètres (120 à 230 cm)."))
    male, female = re.search(_MALE, low), re.search(_FEMALE, low)
    sexes = ["m"] if male and not female else ["f"] if female and not male else ["m", "f"]
    sex_word = {"m": T("homme"), "f": T("femme")}
    inch = h / 2.54
    over = inch - 60
    _interp(res, f"{T('poids idéal')}{colon()}" + (f"{sex_word[sexes[0]]}, " if len(sexes) == 1 else "") + f"{_g(h, 1)} cm")
    rows = []
    for s in sexes:
        tag = f" ({sex_word[s]})" if len(sexes) > 1 else ""
        for name, (a, b) in (("Devine (1974)", (50, 2.3) if s == "m" else (45.5, 2.3)),
                             ("Robinson (1983)", (52, 1.9) if s == "m" else (49, 1.7)),
                             ("Miller (1983)", (56.2, 1.41) if s == "m" else (53.1, 1.36))):
            v = a + b * over
            rows.append(item(latex=rf"{_g(a, 1)} + {_g(b, 2)} \times ({_g(inch, 1)} - 60) \approx {_g(v, 1)}\ \mathrm{{kg}}",
                             text=f"{_g(a, 1)} + {_g(b, 2)} × ({_g(inch, 1)} − 60) ≈ {_g(v, 1)} kg", caption=name + tag))
        d = 4 if s == "m" else 2.5
        v = h - 100 - (h - 150) / d
        rows.append(item(latex=rf"{_g(h, 1)} - 100 - \frac{{{_g(h, 1)} - 150}}{{{_g(d, 1)}}} \approx {_g(v, 1)}\ \mathrm{{kg}}",
                         text=f"{_g(h, 1)} − 100 − ({_g(h, 1)} − 150) / {_g(d, 1)} ≈ {_g(v, 1)} kg", caption="Lorentz (1929)" + tag))
    res.add(T("Poids idéal (formules)"), rows, primary=True)
    m2 = (h / 100) ** 2
    res.add(T("Fourchette d'IMC normal (18,5 à 25)"),
            item(latex=rf"18.5 \times {_g(h / 100, 2)}^2 \approx {_g(18.5 * m2, 1)}\ \mathrm{{kg}},\quad 25 \times {_g(h / 100, 2)}^2 \approx {_g(25 * m2, 1)}\ \mathrm{{kg}}",
                 text=f"18.5 × {_g(h / 100, 2)}² ≈ {_g(18.5 * m2, 1)} kg ; 25 × {_g(h / 100, 2)}² ≈ {_g(25 * m2, 1)} kg"
                 if pick(True, False) else f"18.5 × {_g(h / 100, 2)}² ≈ {_g(18.5 * m2, 1)} kg; 25 × {_g(h / 100, 2)}² ≈ {_g(25 * m2, 1)} kg"))
    res.add(T("Formules"), [note(T("Devine, Robinson et Miller : une base (en kg) plus un nombre de kg par pouce (2,54 cm) au-delà de 5 pieds "
                                   "(152,4 cm) ; homme 50 + 2,3, 52 + 1,9, 56,2 + 1,41 ; femme 45,5 + 2,3, 49 + 1,7, 53,1 + 1,36.")),
                            note(T("Lorentz : taille − 100 − (taille − 150) / 4 pour un homme, / 2,5 pour une femme (taille en cm).")),
                            note(T("Repères conçus pour des adultes (à l'origine pour doser des médicaments) ; ils ne tiennent compte ni de la "
                                   "morphologie ni de la masse musculaire."))])
    return True


def _protein(low, res):
    if not re.search(r"\bproteines?\b|\bproteins?\b", low) or re.search(r"g/mol|molaire|molar|sequence|adn|\bdna\b|acides?\s+amines|amino", low):
        return False
    mw = re.search(rf"{_NUM}\s*(?:kg|kilos?)\b", low)
    mlb = re.search(rf"{_NUM}\s*(?:lbs?|pounds?)\b", low)
    if not (mw or mlb):
        return False
    kg = _f(mw.group(1)) if mw else _f(mlb.group(1)) * 0.45359237
    profiles = [("sed", T("sédentaire"), 0.8, 0.8), ("old", T("plus de 65 ans"), 1.0, 1.2), ("end", T("endurance, activité régulière"), 1.2, 1.4),
                ("str", T("musculation, sports de force"), 1.6, 2.0)]
    if re.search(r"musculation|force|strength|bodybuild|prise\s+de\s+masse|muscle|weightlift|resistance", low):
        key, label, lo, hi = "str", T("musculation, sports de force"), 1.6, 2.0
    elif re.search(r"endurance|running|course|coureur|runner|cycl|velo|actif|active", low):
        key, label, lo, hi = "end", T("endurance, activité régulière"), 1.2, 1.4
    elif re.search(r"athlete|sporti(?:f|ve)|\bsport|training|entrainement", low):
        key, label, lo, hi = "ath", T("sportif"), 1.2, 2.0
    elif re.search(r"\bage(?:e|s)?\b|senior|elderly|older|personne\s+agee|(?:6[5-9]|[7-9]\d)\s*(?:ans|years?)", low):
        key, label, lo, hi = "old", T("plus de 65 ans"), 1.0, 1.2
    else:
        key, label, lo, hi = "sed", T("sédentaire"), 0.8, 0.8
    unit = pick("g/j", "g/day")
    _interp(res, f"{T('besoins en protéines')}{colon()}{_g(kg, 1)} kg, {label}")
    if lo == hi:
        main = item(latex=rf"{_g(lo, 1)}\ \mathrm{{g/kg}} \times {_g(kg, 1)}\ \mathrm{{kg}} \approx {_g(lo * kg, 0)}\ \mathrm{{g}}",
                    text=f"{_g(lo, 1)} g/kg × {_g(kg, 1)} kg ≈ {_g(lo * kg, 0)} {unit}", caption=label)
    else:
        to = T("à")
        main = item(latex=rf"{_g(lo, 1)}\text{{ {to} }}{_g(hi, 1)}\ \mathrm{{g/kg}} \times {_g(kg, 1)}\ \mathrm{{kg}} \approx {_g(lo * kg, 0)}\text{{ {to} }}"
                          rf"{_g(hi * kg, 0)}\ \mathrm{{g}}",
                    text=f"{_g(lo, 1)}–{_g(hi, 1)} g/kg × {_g(kg, 1)} kg ≈ {_g(lo * kg, 0)}–{_g(hi * kg, 0)} {unit}", caption=label)
    res.add(T("Protéines par jour"), main, primary=True)
    rows = [item(latex=rf"\text{{{name}}}\colon\ {_g(a, 1)}" + (rf"-{_g(b, 1)}" if b != a else "") + r"\ \mathrm{g/kg}",
                 text=f"{name}{colon()}{_g(a, 1)}" + (f"–{_g(b, 1)}" if b != a else "") + f" g/kg ≈ {_g(a * kg, 0)}"
                 + (f"–{_g(b * kg, 0)}" if b != a else "") + " g") for k, name, a, b in profiles if k != key]
    res.add(T("Autres repères"), rows)
    res.add(T("Remarque"), [note(T("Apport de référence 0,8 g/kg par jour pour un adulte (OMS, EFSA) ; 1,2 à 2,0 g/kg pour les sportifs "
                                   "(ACSM, ISSN), en répartissant sur les repas (20 à 40 g par repas).")),
                            note(T("1 g de protéines apporte 4 kcal. Avis médical en cas de maladie rénale."))])
    return True


_DIST_U = r"(km|kilometres?|kilometers?|miles?|mi|m|metres?|meters?)"


def _steps(low, res):
    if not re.search(r"\bpas\b|\bsteps?\b", low):
        return False
    low2 = re.sub(r"(?<=\d) (?=\d{3}\b)", "", low)                     # 10 000 pas
    d = re.match(rf"^(?:combien\s+(?:de\s+)?pas|nombre\s+de\s+pas|how\s+many\s+steps|number\s+of\s+steps|steps?)\s+"
                 rf"(?:(?:faut-il\s+)?(?:pour|dans|en|sur)|in|for|per|to\s+(?:walk|cover|do)|are\s+in|is)\s+"
                 rf"(?:faire\s+|parcourir\s+|marcher\s+|a\s+|un\s+)?{_NUM}\s*{_DIST_U}\b(.*)$", low2)
    n = (re.match(rf"^(\d+)\s*(?:pas|steps?)\s*,?\s+(?:en|=|a|in|to|into|is|are|equals?|correspond(?:ent)?\s+a|combien\s+de|how\s+many|font)"
                  rf"(?:\s+combien\s+de|\s+how\s+many)?\s+{_DIST_U}\b(.*)$", low2)
         or re.match(rf"^(?:convertir\s+|convert\s+)?(?:pas|steps?)\s+(?:en|to|in)\s+{_DIST_U}\s+(\d+)\s*(?:pas|steps?)?\b(.*)$", low2))
    if not d and not n:
        return False
    rest = (d or n).group((d or n).lastindex)
    stride, why = None, None
    ms = re.search(rf"(?:foulee|stride|longueur\s+(?:de\s+|du\s+)?pas|pas\s+de|step\s+length)\s*(?:de\s+|of\s+|=\s*)?{_NUM}\s*(cm|m)\b", rest)
    if ms:
        stride = _f(ms.group(1)) / (100 if ms.group(2) == "cm" else 1)
        why = T("longueur de pas donnée")
        rest = rest[:ms.start()] + rest[ms.end():]
    h = _height_cm(rest) if stride is None else None
    female = re.search(_FEMALE, rest)
    if stride is None and h and 120 <= h <= 230:
        k = 0.413 if female else 0.415
        stride = k * h / 100
        why = T("pas ≈ %(k)s × taille (%(h)s cm)", k=_g(k, 3), h=_g(h, 1))
    if stride is None:
        stride, why = 0.75, T("longueur de pas moyenne d'un adulte qui marche : 0,75 m")
    if not 0.2 <= stride <= 2.5:
        raise ParseError(T("Longueur de pas non plausible (0,2 à 2,5 m)."))
    to_m = {"km": 1000, "mi": 1609.344, "m": 1}

    def unit_key(u):
        return "km" if u.startswith("k") else "mi" if u.startswith("mi") else "m"

    def big(v, latex=False):
        return f"{v:,}".replace(",", (pick(r"\,", "{,}") if latex else pick("\u202f", ",")))

    if d:
        dist, u = _f(d.group(1)), unit_key(d.group(2))
        meters = dist * to_m[u]
        steps = round(meters / stride)
        _interp(res, f"{T('nombre de pas')}{colon()}{_g(dist, 3)} {u}, {T('pas de %(s)s m', s=_g(stride, 2))}")
        res.add(T("Nombre de pas"), item(latex=rf"\frac{{{_g(meters, 1)}\ \mathrm{{m}}}}{{{_g(stride, 3)}\ \mathrm{{m}}}} \approx {big(steps, True)}",
                                         text=f"{_g(meters, 1)} m / {_g(stride, 3)} m ≈ {big(steps)} {T('pas')}", caption=why),
                primary=True)
        res.add(T("Repère"), _txt(T("10 000 pas ≈ %(d)s km avec ce pas", d=_g(10000 * stride / 1000, 2))))
    else:
        if n.group(1).isdigit():
            count, u = int(n.group(1)), unit_key(n.group(2))
        else:
            count, u = int(n.group(2)), unit_key(n.group(1))
        val = count * stride / to_m[u]
        res.interpretation(rf"{big(count, True)}\ \text{{{T('pas')}, {T('pas de %(s)s m', s=_g(stride, 2))}}}",
                           f"{big(count)} {T('pas')}, {T('pas de %(s)s m', s=_g(stride, 2))}")
        res.add(T("Distance"), item(latex=rf"{big(count, True)} \times {_g(stride, 3)}\ \mathrm{{m}} \approx {_g(val, 2)}\ \mathrm{{{u}}}",
                                    text=f"{big(count)} × {_g(stride, 3)} m ≈ {_g(val, 2)} {u}", caption=why), primary=True)
    res.add(T("Remarque"), note(T("Longueur de pas en marchant : environ 0,415 × la taille pour un homme, 0,413 × la taille pour une femme "
                                  "(0,75 m par défaut) ; en courant, le pas est plus long. Précisez « foulée 70 cm » ou la taille.")))
    return True


def _cm(m):
    """cm from a match (value, unit)."""
    v, u = _f(m.group(1)), (m.group(2) or "cm")
    return v * {"cm": 1, "m": 100, "in": 2.54, "inches": 2.54, "inch": 2.54, "pouces": 2.54, "po": 2.54, "mm": 0.1}.get(u, 1)


def _navy_body_fat(low, res):
    if not re.search(r"masse\s+grasse|taux\s+de\s+graisse|pourcentage\s+de\s+graisse|body\s+fat|navy", low):
        return False
    U = r"\s*(cm|mm|m|in|inches|inch|pouces|po)?\b"
    waist = re.search(rf"(?:tour\s+de\s+taille|waist)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}{U}", low)
    neck = re.search(rf"(?:tour\s+de\s+cou|cou|neck)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}{U}", low)
    if not (waist and neck):
        return False                                       # Deurenberg (from the BMI) in handlers.sport
    hip = re.search(rf"(?:tour\s+de\s+hanches?|hanches?|hips?)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}{U}", low)
    height = re.search(rf"(?:(?<!tour\sde\s)\btaille|hauteur|height|mesure|tall)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}{U}", low)
    male = re.search(r"\bhomme\b|\bmale\b|\bman\b|\bmasculin\b", low)
    female = re.search(r"\bfemme\b|\bfemale\b|\bwoman\b|\bfeminin\b", low)
    if not height or not (male or female) or (female and not hip):
        raise ParseError(T("Donnez le sexe, la taille, le tour de taille et le tour de cou (et le tour de hanches pour une femme), par ex. "
                           "« masse grasse homme taille 180 cm tour de taille 90 cm tour de cou 40 cm »."))
    w, n, h = _cm(waist), _cm(neck), _cm(height)
    if h < 100 and (height.group(2) or "") in ("", "m") and _f(height.group(1)) < 3:
        h = _f(height.group(1)) * 100
    if male:
        if w <= n:
            raise ParseError(T("Le tour de taille doit dépasser le tour de cou."))
        bf = 495 / (1.0324 - 0.19077 * math.log10(w - n) + 0.15456 * math.log10(h)) - 450
        lat = rf"\frac{{495}}{{1.0324 - 0.19077 \log_{{10}}({_g(w, 1)} - {_g(n, 1)}) + 0.15456 \log_{{10}} {_g(h, 1)}}} - 450"
        txt = f"495 / (1.0324 − 0.19077 log({_g(w, 1)} − {_g(n, 1)}) + 0.15456 log {_g(h, 1)}) − 450"
        interp = f"{pick('homme', 'man')}, {T('taille')} {_g(h, 1)} cm, {T('taille (tour)')} {_g(w, 1)} cm, {T('cou')} {_g(n, 1)} cm"
    else:
        hp = _cm(hip)
        bf = 495 / (1.29579 - 0.35004 * math.log10(w + hp - n) + 0.22100 * math.log10(h)) - 450
        lat = rf"\frac{{495}}{{1.29579 - 0.35004 \log_{{10}}({_g(w, 1)} + {_g(hp, 1)} - {_g(n, 1)}) + 0.221 \log_{{10}} {_g(h, 1)}}} - 450"
        txt = f"495 / (1.29579 − 0.35004 log({_g(w, 1)} + {_g(hp, 1)} − {_g(n, 1)}) + 0.221 log {_g(h, 1)}) − 450"
        interp = (f"{pick('femme', 'woman')}, {T('taille')} {_g(h, 1)} cm, {T('taille (tour)')} {_g(w, 1)} cm, {T('hanches')} {_g(hp, 1)} cm, "
                  f"{T('cou')} {_g(n, 1)} cm")
    if not 2 <= bf <= 70:
        raise ParseError(T("Mesures incohérentes (résultat hors de 2 à 70 %)."))
    res.interpretation(rf"\text{{{interp}}}", interp)
    narrow = (lat.replace(r"\frac{495}{", r"\frac{495}{\begin{gathered}").replace(r") + 0.", r") \\ + 0.").replace(r"} - 450", r"\end{gathered}} - 450"))
    it = item(latex=rf"{lat} \approx {_g(bf, 1)}\,\%", text=f"{txt} ≈ {_g(bf, 1)} %", caption=T("formule de la US Navy (Hodgdon et Beckett), mesures en cm"))
    it["narrow"] = rf"{narrow} \approx {_g(bf, 1)}\,\%"
    res.add(T("Masse grasse"), [it], primary=True)
    res.add(T("Repères"), [note(T("Repères adultes : environ 10–20 % chez l'homme et 20–30 % chez la femme.")),
                           note(T("Estimation (erreur typique de 3 à 4 points) ; mesurer le tour de taille au nombril, le cou sous la pomme d'Adam."))])
    return True


def _sleep(low, res):
    wake = (re.search(r"(?:me\s+|se\s+)?(?:lever|reveiller|reveil)\s+(?:a\s+)?(\d{1,2})\s*(?:h|:)\s*(\d{2})?", low)
            if re.search(r"coucher|dormir|sommeil|endormir", low) else None)
    if not wake and re.search(r"sleep|bed|asleep|cycles?\b", low):
        wake = re.search(r"(?:wake\s+up|get\s+up|waking\s+up|alarm)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", low)
    bed = (re.search(r"(?:je\s+me\s+couche|me\s+coucher|couche|coucher|m'endors|endormi)\s+(?:a\s+)?(\d{1,2})\s*(?:h|:)\s*(\d{2})?", low)
           if re.search(r"(?:quelle\s+heure|heure)\s+(?:me\s+|de\s+)?(?:lever|reveil)|reveiller|reveil\s+(?:si|pour)", low) else None)
    bed = bed or (re.search(r"(?:go\s+to\s+bed|fall\s+asleep|bedtime\s+(?:is|at)|sleep)\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", low)
                  if re.search(r"wake|get\s+up", low) and not re.search(r"wake\s+up\s+at|get\s+up\s+at", low) else None)
    if not (wake or bed) or not re.search(r"sommeil|coucher|dormir|reveil|lever|sleep|bed|wake|asleep", low):
        return False
    m = wake or bed
    hh, mm = int(m.group(1)), int(m.group(2) or 0)
    ampm = m.group(3) if m.lastindex and m.lastindex >= 3 else None
    if ampm:
        if not 1 <= hh <= 12:
            return False
        hh = hh % 12 + (12 if ampm == "pm" else 0)
    if hh > 23 or mm > 59:
        return False
    t = hh * 60 + mm
    cycles = (6, 5, 4)
    if wake:
        res.interpretation(rf"\text{{{T('réveil à')} {_hm(t)}}}", f"{T('réveil à')} {_hm(t)}")
        res.add(T("Heures de coucher"), [_txt(_hm(t - n * 90 - 15), caption=T("%(n)s cycles, %(h)s de sommeil", n=n, h=_hm(n * 90).replace(" h 00", " h").replace(":00", " h")))
                                         for n in cycles], primary=True)
    else:
        res.interpretation(rf"\text{{{T('coucher à')} {_hm(t)}}}", f"{T('coucher à')} {_hm(t)}")
        res.add(T("Heures de réveil"), [_txt(_hm(t + n * 90 + 15), caption=T("%(n)s cycles, %(h)s de sommeil", n=n, h=_hm(n * 90).replace(" h 00", " h").replace(":00", " h")))
                                        for n in cycles], primary=True)
    res.add(T("Méthode"), note(T("Cycles de 90 minutes en moyenne, plus environ 15 minutes pour s'endormir : se réveiller à la fin d'un cycle "
                                 "évite la somnolence. La durée des cycles varie (70 à 120 min) ; un adulte a besoin de 7 à 9 heures.")))
    return True


# ================================================================== cooking

# grams per millilitre, spooned and levelled: the same averages as everyday._KITCHEN_DENSITY (which answers the simple
# « 1 cup of sugar » first); this table adds ingredients, fractions and grams -> cups
_INGREDIENTS = [
    # key, regex (FR|EN), g/mL
    ("flour", r"farine(?:\s+de\s+ble)?|(?:all[- ]purpose\s+)?flour", 0.53),
    ("almond", r"poudre\s+d'amandes?|amandes\s+en\s+poudre|farine\s+d'amandes?|almond\s+(?:flour|meal)", 0.42),
    ("cornstarch", r"fecule(?:\s+de\s+mais)?|maizena|corn\s*starch", 0.54),
    ("icing", r"sucre\s+glace|(?:icing|powdered|confectioners'?)\s+sugar", 0.5),
    ("brown", r"cassonade|sucre\s+(?:roux|brun|complet)|brown\s+sugar", 0.93),
    ("sugar", r"sucre(?:\s+en\s+poudre|\s+semoule)?|(?:granulated\s+|white\s+)?sugar", 0.85),
    ("butter", r"beurre|butter", 0.96),
    ("oil", r"huile|(?:vegetable\s+|olive\s+)?oil", 0.92),
    ("rice", r"riz|rice", 0.78),
    ("oats", r"flocons\s+d'avoine|(?:rolled\s+)?oats", 0.38),
    ("cocoa", r"cacao(?:\s+en\s+poudre)?|cocoa(?:\s+powder)?", 0.42),
    ("chips", r"pepites\s+de\s+chocolat|chocolate\s+chips", 0.72),
    ("honey", r"miel|honey", 1.42),
    ("maple", r"sirop\s+d'erable|maple\s+syrup", 1.36),
    ("milk", r"lait|milk", 1.03),
    ("cream", r"creme(?:\s+liquide|\s+fraiche)?|(?:heavy\s+|whipping\s+)?cream", 1.0),
    ("yogurt", r"yaourt|yogourt|yogurt|yoghurt", 1.03),
    ("water", r"eau|water", 1.0),
    ("salt", r"sel|salt", 1.2),
    ("cheese", r"fromage\s+rape|(?:grated|shredded)\s+cheese", 0.42),
]
_US_CUP = 236.588
_METRIC_CUP = 250.0
_SPOONS = {"tbsp": (14.787, 15.0), "tsp": (4.929, 5.0)}


def _ingredient_name(key):
    return {"flour": T("farine"), "almond": T("poudre d'amandes"), "cornstarch": T("fécule de maïs"), "icing": T("sucre glace"),
            "brown": T("sucre roux"), "sugar": T("sucre"), "butter": T("beurre"), "oil": T("huile"), "rice": T("riz cru"),
            "oats": T("flocons d'avoine"), "cocoa": T("cacao en poudre"), "chips": T("pépites de chocolat"), "honey": T("miel"),
            "maple": T("sirop d'érable"), "milk": T("lait"), "cream": T("crème liquide"), "yogurt": T("yaourt"), "water": T("eau"),
            "salt": T("sel fin"), "cheese": T("fromage râpé")}[key]


_VOL_UNITS = (r"(tasses?(?:\s+americaines?|\s+metriques?)?|(?:us\s+|metric\s+)?cups?|cuilleres?\s+a\s+(?:soupe|cafe|the)|c\.?\s*a\s*\.?\s*[sc]\.?|"
              r"cas|cac|tbsp|tablespoons?|tsp|teaspoons?|ml|cl|dl|l|litres?|liters?)")
_QTY = r"(\d+(?:[.,]\d+)?|\d+\s*/\s*\d+|\d+\s+\d+/\d+|une?|a|one|half\s+a|demi(?:e)?|½|¼|¾|⅓|⅔)"


def _qty(s):
    s = s.strip()
    words = {"un": 1, "une": 1, "a": 1, "one": 1, "half a": 0.5, "demi": 0.5, "demie": 0.5, "½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}
    if s in words:
        return words[s]
    m = re.fullmatch(r"(\d+)\s+(\d+)\s*/\s*(\d+)", s)
    if m:
        return int(m.group(1)) + int(m.group(2)) / int(m.group(3))
    m = re.fullmatch(r"(\d+)\s*/\s*(\d+)", s)
    if m:
        return int(m.group(1)) / int(m.group(2))
    return _f(s)


def _unit_ml(u, low):
    """(mL per unit, label) of a volume unit; cups: US in English, metric (250 mL) in French unless stated."""
    u = u.strip()
    if u.startswith(("tasse", "cup", "us cup", "metric cup")):
        metric = "metri" in u or (pick("fr", "en") == "fr" and "americ" not in u and "us cup" not in u)
        if u.startswith("us "):
            metric = False
        return (_METRIC_CUP, T("tasse de 250 mL")) if metric else (_US_CUP, T("tasse américaine de 236,6 mL"))
    if re.match(r"cuilleres?\s+a\s+soupe|c\.?\s*a\s*\.?\s*s|cas$|tbsp|tablespoon", u):
        return (_SPOONS["tbsp"][1], T("cuillère à soupe de 15 mL")) if pick("fr", "en") == "fr" else (_SPOONS["tbsp"][0], T("cuillère à soupe américaine de 14,8 mL"))
    if re.match(r"cuilleres?\s+a\s+(?:cafe|the)|c\.?\s*a\s*\.?\s*c|cac$|tsp|teaspoon", u):
        return (_SPOONS["tsp"][1], T("cuillère à café de 5 mL")) if pick("fr", "en") == "fr" else (_SPOONS["tsp"][0], T("cuillère à café américaine de 4,9 mL"))
    return ({"ml": 1, "cl": 10, "dl": 100, "l": 1000}.get(u[:2] if u[:2] in ("ml", "cl", "dl") else "l", 1000), u)


def _find_ingredient(text):
    for key, rx, grams in _INGREDIENTS:
        if re.search(rf"(?<![\w-])(?:{rx})(?![\w-])", text):
            return key, grams
    return None, None


def _cups_grams(low, res):
    m = re.search(rf"^{_QTY}\s*{_VOL_UNITS}\s+(?:de\s+|d'|of\s+)?(.+?)\s+(?:en|in|to)\s+(?:grammes?|g|grams?)$", low)
    rev = re.search(rf"^{_NUM}\s*(?:g|grammes?|grams?)\s+(?:de\s+|d'|of\s+)?(.+?)\s+(?:en|in|to)\s+{_VOL_UNITS}$", low)
    if not (m or rev):
        return False
    if m:
        q, unit, ing = _qty(m.group(1)), m.group(2), m.group(3)
    else:
        q, ing, unit = _f(rev.group(1)), rev.group(2), rev.group(3)
    key, dens = _find_ingredient(ing)
    if key is None:
        if re.search(r"\b(?:ml|cl|dl|l)\b", unit):
            return False
        raise ParseError(T("Ingrédient inconnu ; connus : farine, sucre, sucre glace, sucre roux, beurre, huile, riz, flocons d'avoine, "
                           "cacao, miel, lait, crème, eau, sel…"))
    per_ml, label = _unit_ml(unit, low)
    name = _ingredient_name(key)
    if m:
        grams = q * per_ml * dens
        _interp(res, f"{_g(q, 3)} × {label}, {name}")
        res.add(T("Masse"), [item(latex=rf"{_g(q, 3)} \times {_g(per_ml, 1)}\ \mathrm{{mL}} \times {_g(dens, 3)}\ \mathrm{{g/mL}} \approx {_g(grams, 0)}\ \mathrm{{g}}",
                                  text=f"{_g(q, 3)} × {_g(per_ml, 1)} mL × {_g(dens, 3)} g/mL ≈ {_g(grams, 0)} g")], primary=True)
    else:
        vol = q / dens / per_ml
        _interp(res, f"{_g(q, 1)} g, {name} → {label}")
        res.add(T("Volume"), [item(latex=rf"\frac{{{_g(q, 1)}\ \mathrm{{g}}}}{{{_g(dens, 3)}\ \mathrm{{g/mL}} \times {_g(per_ml, 1)}\ \mathrm{{mL}}}} \approx {_g(vol, 2)}",
                                   text=f"{_g(q, 1)} g / ({_g(dens, 3)} g/mL × {_g(per_ml, 1)} mL) ≈ {_g(vol, 2)}")], primary=True)
    res.add(T("Pour 1 tasse"), [_txt(f"{_g(dens * _US_CUP, 0)} g", caption=T("tasse américaine (236,6 mL)")),
                                _txt(f"{_g(dens * _METRIC_CUP, 0)} g", caption=T("tasse de 250 mL"))])
    res.add(T("Remarque"), note(T("Masses volumiques moyennes des tableaux de pâtisserie : la farine tassée ou tamisée varie de ±15 %. "
                                  "Pour être précis, pesez.")))
    return True


_THERMO_RX = r"thermostat|\bth\.?\s*\d|\bth\b"


def _oven(low, res):
    th = re.search(r"(?:thermostat|\bth\.?)\s*(\d{1,2}(?:[.,]5)?)", low)
    gas = re.search(r"gas\s+mark\s*(\d{1,2}|1/2|1/4|½|¼)|(?:position|marque)\s+gaz\s*(\d{1,2})", low)
    deg = re.search(r"(\d{2,3})\s*(?:°|degres?|degrees?)\s*(c|f|celsius|fahrenheit)?", low)
    to_th = re.search(r"(?:en|in|to)\s+(?:thermostat|th\b)", low)
    to_gas = re.search(r"(?:en|in|to)\s+gas\s+mark|(?:en|in|to)\s+(?:position\s+)?gaz", low)
    table = {0.25: (225, 110), 0.5: (250, 120), 1: (275, 140), 2: (300, 150), 3: (325, 170), 4: (350, 180), 5: (375, 190),
             6: (400, 200), 7: (425, 220), 8: (450, 230), 9: (475, 240), 10: (500, 260)}
    if th and not th.group(0).startswith("thermostat") and not (re.fullmatch(r"th\.?\s*\d{1,2}(?:[.,]5)?(?:\s+(?:en|in|to)\s+(?:degres|°c|celsius|°f))?", low)
                                                           or re.search(r"\bfour\b|\boven\b|°|degres|celsius", low)):
        th = None
    if th and not to_th:
        n = _f(th.group(1))
        if not 1 <= n <= 10:
            raise ParseError(T("Thermostat de 1 à 10."))
        c = 30 * n
        res.interpretation(rf"\text{{{T('thermostat')} {_g(n, 1)}}}", f"{T('thermostat')} {_g(n, 1)}")
        res.add(T("Température"), [_txt(f"{_g(c, 0)} °C", caption=T("thermostat × 30 °C")), _txt(f"≈ {_g(c * 9 / 5 + 32, 0)} °F")], primary=True)
        gm = min(table, key=lambda k: abs(table[k][1] - c))
        res.add(T("Gas mark"), _txt(_g(gm, 2).replace("0.25", "1/4").replace("0.5", "1/2")))
        res.add(T("Remarque"), note(T("Graduation des fours français : chaque cran vaut 30 °C (th 6 = 180 °C). Les fours varient ; un "
                                      "thermomètre de four lève le doute.")))
        return True
    if gas and not to_gas:
        g_ = gas.group(1) or gas.group(2)
        n = {"1/2": 0.5, "½": 0.5, "1/4": 0.25, "¼": 0.25}.get(g_) or _f(g_)
        if n not in table:
            raise ParseError(T("Gas mark de 1/4 à 10."))
        f_, c = table[n]
        res.interpretation(rf"\text{{gas mark {g_}}}", f"gas mark {g_}")
        res.add(T("Température"), [_txt(f"{c} °C"), _txt(f"{f_} °F")], primary=True)
        res.add(T("Thermostat"), _txt(_g(c / 30, 1), caption=T("four français, °C / 30")))
        res.add(T("Remarque"), note(T("Graduation des fours à gaz britanniques : 275 °F au repère 1, puis 25 °F par repère ; °C arrondis comme "
                                      "dans les recettes.")))
        return True
    if deg and (to_th or to_gas):
        v = _f(deg.group(1))
        unit = (deg.group(2) or "c")[0]
        c = (v - 32) * 5 / 9 if unit == "f" else v
        res.interpretation(rf"{_g(v, 0)}\ ^\circ\mathrm{{{unit.upper()}}}", f"{_g(v, 0)} °{unit.upper()}")
        thn = c / 30
        gm = min(table, key=lambda k: abs(table[k][1] - c))
        main, other = ([_txt(T("thermostat %(n)s", n=_g(round(thn * 2) / 2, 1)), caption=T("°C / 30, au demi-cran près"))],
                       [_txt(_g(gm, 2).replace("0.25", "1/4").replace("0.5", "1/2"), caption="gas mark")])
        if to_gas:
            main, other = other, main
        res.add(T("Réglage"), main, primary=True)
        res.add(T("Autre graduation"), other)
        return True
    return False


def _scale_recipe(q, low, res):
    low = re.sub(r"\s+", " ", q.lower().strip().replace("’", "'")).rstrip("?").strip()      # accents kept: « œufs » shown as typed
    m = (re.search(r"(?:adapter|ajuster|convertir|recalculer)\s+(?:une\s+|la\s+|ma\s+)?recette\s+(?:de\s+|pour\s+)?(\d+)\s*(?:personnes?|parts?|portions?)\s+"
                   r"(?:[aà]|pour|en)\s+(\d+)\s*(?:personnes?|parts?|portions?)\s*[:,]?\s*(.+)", low)
         or re.search(r"(?:scale|adjust|convert)\s+(?:a\s+|the\s+|my\s+)?recipe\s+(?:from\s+|for\s+)?(\d+)\s*(?:people|persons|servings?|portions?)?\s+"
                      r"to\s+(\d+)\s*(?:people|persons|servings?|portions?)\s*[:,]?\s*(.+)", low))
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    if not (0 < a <= 1000 and 0 < b <= 1000):
        raise ParseError(T("Nombre de personnes invalide."))
    k = b / a
    parts = [p.strip(" .") for p in re.split(r",|;|\bet\b|\band\b|\+", m.group(3)) if p.strip(" .")]
    rows = []
    for p in parts:
        mq = re.match(rf"{_QTY}\s*(g|kg|mg|ml|cl|dl|l|tasses?|cups?|cuill[eè]res?\s+[aà]\s+(?:soupe|caf[eé])|c\.?\s*[aà]\s*\.?\s*[sc]\.?|tbsp|tsp|oz|lb|pinc[eé]es?|pinch(?:es)?|sachets?)?\b\s*(.*)", p)
        if not mq:
            continue
        try:
            qv = _qty(mq.group(1))
        except ValueError:
            continue
        unit, rest = (mq.group(2) or ""), mq.group(3).strip()
        if pick("fr", "en") == "en":
            rest = re.sub(r"^(?:de\s+|d')", "", rest)             # « 250 g de farine » asked in the English interface
        new = qv * k
        if unit:
            shown = f"{_g(new, 2)} {unit} {rest}".strip()
        else:
            shown = f"{_g(new, 2)} {rest}".strip()
            if abs(new - round(new)) > 1e-9:
                shown += pick(f" (≈ {round(new)})", f" (≈ {round(new)})")
        rows.append(_txt(shown, caption=f"{T('au lieu de')} {_g(qv, 2)}"))
    if not rows:
        return False
    _interp(res, T("recette pour %(a)s → pour %(b)s", a=a, b=b))
    res.add(T("Quantités pour %(b)s", b=b), rows, primary=True)
    res.add(T("Facteur"), item(latex=rf"\frac{{{b}}}{{{a}}} = {_g(k, 4)}", text=f"{b}/{a} = {_g(k, 4)}"))
    res.add(T("Remarque"), note(T("Les temps de cuisson ne suivent pas les quantités : ils dépendent surtout de l'épaisseur (moule plus grand, "
                                  "même hauteur : temps voisin). Le sel et les épices s'ajustent au goût.")))
    return True


def _eggs(low, res):
    if not re.search(r"(?:cuisson|cuire|faire)\s+(?:d'\s*)?(?:un|des|les)?\s*oeufs?|oeufs?\s+(?:dur|mollet|a\s+la\s+coque|poche)s?|"
                     r"(?:boil|cook)\s+(?:an?\s+)?eggs?|(?:hard|soft)[- ]boiled\s+eggs?|poached\s+eggs?", low.replace("œ", "oe")):
        return False
    rows = [(T("à la coque"), 3, T("blanc pris, jaune coulant")), (T("mollet"), 6, T("blanc ferme, jaune crémeux")),
            (T("dur"), 10, T("jaune cuit ; 9 min pour un jaune encore tendre")), (T("poché"), 3, T("cassé dans une eau frémissante vinaigrée"))]
    res.interpretation(rf"\text{{{T('cuisson des œufs')}}}", T("cuisson des œufs"))
    want = None
    l2 = low.replace("œ", "oe")
    for key, rx in (("dur", r"\bdurs?\b|hard"), ("mollet", r"mollets?|soft"), ("coque", r"coque|runny|dippy"), ("poche", r"poche|poached")):
        if re.search(rx, l2):
            want = key
            break
    idx = {"coque": 0, "mollet": 1, "dur": 2, "poche": 3}.get(want)
    if idx is not None:
        name, mins, desc = rows[idx]
        res.add(T("Temps de cuisson"), _txt(T("%(n)s min", n=mins), caption=f"{T('œuf')} {name}{colon()}{desc}"), primary=True)
    res.add(T("Tous les temps") if idx is not None else T("Temps de cuisson"),
            [_txt(T("%(n)s min", n=mn), caption=f"{nm}{colon()}{d}") for nm, mn, d in rows], primary=idx is None)
    res.add(T("Conventions"), note(T("Œuf moyen (55 à 60 g) sorti du réfrigérateur, plongé dans l'eau déjà bouillante ; à température "
                                     "ambiante, retirer une minute ; gros œuf, ajouter une minute. Refroidir aussitôt dans l'eau froide.")))
    return True


# ================================================================== sizes

def _shoe(low, res):
    if not re.search(r"pointure|shoe\s+size|taille\s+de\s+chaussures?|chaussures?\s+(?:taille|en)|longueur\s+(?:du\s+)?pied|foot\s+length", low):
        return False
    women = bool(re.search(r"femmes?|women|woman|ladies|female", low))
    src = None
    m = re.search(rf"{_NUM}\s*(?:cm)\b", low) if re.search(r"pied|foot|cm", low) else None
    if m:
        src, v = "cm", _f(m.group(1))
    for sys_, rx in (("us", r"\bus\b|americaine?s?|usa"), ("uk", r"\buk\b|anglaise?s?|britanni|royaume"), ("eu", r"\beu\b|europeenne?s?|fran[cç]aise?s?|\bfr\b")):
        mm = re.search(rf"(?:{rx})\s*{_NUM}|{_NUM}\s*(?:{rx})", low)
        if mm and src is None:
            src, v = sys_, _f(mm.group(1) or mm.group(2))
            break
    if src is None:
        mm = re.search(rf"(?:pointure|shoe\s+size|size)\D{{0,20}}?{_NUM}", low)
        if not mm:
            return False
        v = _f(mm.group(1))
        src = "eu" if v >= 30 else ("us" if pick("fr", "en") == "en" else "uk")
    # last length L (cm): EU = 1.5 L (Paris point 2/3 cm); UK = 3 L(in) - 25; US men = UK + 1; US women = US men + 1.5;
    # foot length ≈ L - 1.5 cm
    if src == "eu":
        L = v / 1.5
    elif src == "cm":
        L = v + 1.5
    else:
        uk = v if src == "uk" else v - 1 - (1.5 if women else 0)
        L = (uk + 25) / 3 * 2.54
    eu = 1.5 * L
    uk = 3 * L / 2.54 - 25
    us_m, us_w = uk + 1, uk + 2.5

    def half(x):
        return _g(round(x * 2) / 2, 1)
    if not 15 <= eu <= 55:
        raise ParseError(T("Pointure hors des tailles adultes usuelles."))
    label = {"eu": "EU", "uk": "UK", "us": "US", "cm": pick("pied", "foot")}[src]
    res.interpretation(rf"\text{{{label} {_g(v, 1)}" + (r" cm" if src == "cm" else "") + "}", f"{label} {_g(v, 1)}" + (" cm" if src == "cm" else ""))
    rows = {"eu": _txt(f"EU {half(eu)}"), "uk": _txt(f"UK {half(uk)}"), "usm": _txt(f"US {half(us_m)}", caption=T("homme")),
            "usw": _txt(f"US {half(us_w)}", caption=T("femme")), "cm": _txt(f"≈ {_g(L - 1.5, 1)} cm", caption=T("longueur du pied"))}
    order = ["eu", "uk", "usm", "usw", "cm"]
    tgt = re.search(r"(?:en|in|to|vers)\s+(?:pointure\s+|taille\s+)?(us|uk|eu|europeenne|americaine|anglaise|cm)\b", low)
    if tgt:
        t_ = {"europeenne": "eu", "americaine": "us", "anglaise": "uk"}.get(tgt.group(1), tgt.group(1))
        first = ["usw", "usm"] if t_ == "us" and women else ["usm", "usw"] if t_ == "us" else [t_]
        order = first + [k for k in order if k not in first]
    res.add(T("Correspondances"), [rows[k] for k in order], primary=True)
    res.add(T("Conventions"), note(T("Point de Paris (EU = 1,5 × longueur de la forme en cm), pointure anglaise en tiers de pouce (UK = 3 × "
                                     "longueur en pouces − 25), US homme = UK + 1, US femme = UK + 2,5 ; forme ≈ pied + 1,5 cm. Les marques "
                                     "s'écartent souvent d'une demi-pointure : essayez.")))
    return True


_WOMEN = [(34, 2, 6, 38, "XS"), (36, 4, 8, 40, "S"), (38, 6, 10, 42, "M"), (40, 8, 12, 44, "L"), (42, 10, 14, 46, "XL"),
          (44, 12, 16, 48, "XXL"), (46, 14, 18, 50, "3XL"), (48, 16, 20, 52, "4XL"), (50, 18, 22, 54, "5XL")]
_MEN = [(44, 34, 44, "XS"), (46, 36, 46, "S"), (48, 38, 48, "M"), (50, 40, 50, "L"), (52, 42, 52, "XL"), (54, 44, 54, "XXL"),
        (56, 46, 56, "3XL"), (58, 48, 58, "4XL")]


def _clothing(low, res):
    if not re.search(r"taille\s+(?:de\s+)?(?:vetements?|robe|pantalon|veste|chemisier|jupe)|clothing\s+size|dress\s+size|"
                     r"(?:taille|size)\s+\d+\s+(?:fr|us|uk|it|eu|francaise|americaine|anglaise|italienne)|"
                     r"(?:taille|size)\s+(?:fr|us|uk|it|eu)\s*\d+|(?:taille|size)\s+\d+\s+(?:(?:hommes?|femmes?|men|women)\s+)?(?:en|in|to)\s+"
                     r"(?:taille\s+)?(?:us|uk|it|fr|eu)", low):
        return False
    men = bool(re.search(r"\bhommes?\b|\bmen\b|\bman\b|\bmale\b|costume|suit|veste\s+homme", low))
    m = (re.search(r"(fr|us|uk|it|eu|francaise|americaine|anglaise|italienne)\s*(\d{1,2})\b", low)
         or re.search(r"(\d{1,2})\s*(fr|us|uk|it|eu|francaise|americaine|anglaise|italienne)\b", low))
    if m:
        a, b = m.group(1), m.group(2)
        sys_, v = (a, int(b)) if not a.isdigit() else (b, int(a))
    else:
        mm = re.search(r"(?:taille|size)\s+(?:de\s+vetements?\s+)?(\d{1,2})\b", low)
        if not mm:
            return False
        sys_, v = ("fr" if pick("fr", "en") == "fr" else "us"), int(mm.group(1))
    sys_ = {"francaise": "fr", "eu": "fr", "americaine": "us", "anglaise": "uk", "italienne": "it"}.get(sys_, sys_)
    if men:
        col = {"fr": 0, "us": 1, "uk": 1, "it": 2}[sys_]
        row = next((r for r in _MEN if r[col] == v), None)
        if not row:
            raise ParseError(T("Taille homme (veste) inconnue : FR/IT de 44 à 58, US/UK de 34 à 48 (tour de poitrine en pouces)."))
        items = [_txt(f"FR {row[0]}"), _txt(f"US/UK {row[1]}", caption=T("tour de poitrine en pouces")), _txt(f"IT {row[2]}"), _txt(row[3], caption=T("lettre, à peu près"))]
        who = T("homme (vestes et costumes)")
    else:
        col = {"fr": 0, "us": 1, "uk": 2, "it": 3}[sys_]
        row = next((r for r in _WOMEN if r[col] == v), None)
        if not row:
            raise ParseError(T("Taille femme inconnue : FR de 34 à 50, US de 2 à 18, UK de 6 à 22, IT de 38 à 54."))
        items = [_txt(f"FR {row[0]}"), _txt(f"US {row[1]}"), _txt(f"UK {row[2]}"), _txt(f"IT {row[3]}"), _txt(row[4], caption=T("lettre, à peu près"))]
        who = T("femme")
    tgt = re.search(r"(?:en|in|to|vers)\s+(?:taille\s+)?(fr|us|uk|it|eu)\b", low)
    if tgt:
        t_ = {"eu": "fr"}.get(tgt.group(1), tgt.group(1))
        first = [it for it in items if it["text"].startswith(t_.upper()) or (t_ in ("us", "uk") and it["text"].startswith("US/UK"))]
        items = first + [it for it in items if it not in first]
    res.interpretation(rf"\text{{{sys_.upper()} {v}, {who}}}", f"{sys_.upper()} {v}, {who}")
    res.add(T("Correspondances"), items, primary=True)
    notes = [note(T("Tableau de correspondance usuel ; les coupes varient beaucoup selon les marques et les pays : fiez-vous aux mesures "
                    "(tour de poitrine, de taille, de hanches) du guide de la marque."))]
    if not men:
        notes.append(note(T("Tailles femme par défaut ; pour une veste d'homme : « taille 50 homme en US ».")))
    res.add(T("Remarques"), notes)
    return True


def _ring(low, res):
    if not re.search(r"taille\s+de\s+bague|bague|ring\s+size|tour\s+de\s+doigt|finger", low):
        return False
    mfr = re.search(r"(?:taille(?:\s+de\s+bague)?|bague|tour\s+de\s+doigt|fr)\s*(\d{2}(?:[.,]\d)?)\b", low) if not re.search(r"\bus\b|american", low) else None
    mus = re.search(r"(?:us|american|size)\s*(\d{1,2}(?:[.,]\d+)?)\b|(\d{1,2}(?:[.,]\d+)?)\s*(?:us)\b", low)
    md = re.search(r"diametre\s*(?:de\s+)?(\d{2}(?:[.,]\d+)?)\s*mm|(\d{2}(?:[.,]\d+)?)\s*mm\s+(?:de\s+)?diam|diameter\s*(?:of\s+)?(\d{2}(?:[.,]\d+)?)\s*mm", low)
    mc = re.search(r"(?:circonference|tour)\s*(?:de\s+)?(\d{2}(?:[.,]\d+)?)\s*mm|circumference\s*(?:of\s+)?(\d{2}(?:[.,]\d+)?)\s*mm", low)
    if md:
        d = _f(next(g for g in md.groups() if g))
        src = T("diamètre %(d)s mm", d=_g(d, 2))
    elif mc:
        d = _f(next(g for g in mc.groups() if g)) / math.pi
        src = T("circonférence %(c)s mm", c=_g(d * math.pi, 1))
    elif mfr and 38 <= _f(mfr.group(1)) <= 76:
        d = _f(mfr.group(1)) / math.pi
        src = f"FR {_g(_f(mfr.group(1)), 1)}"
    elif mus and 1 <= _f(mus.group(1) or mus.group(2)) <= 16:
        us = _f(mus.group(1) or mus.group(2))
        d = 11.63 + 0.8128 * us
        src = f"US {_g(us, 2)}"
    else:
        return False
    circ = d * math.pi
    us = (d - 11.63) / 0.8128
    if not 12 <= d <= 25:
        raise ParseError(T("Taille de bague hors des tailles usuelles."))
    res.interpretation(rf"\text{{{src}}}", src)
    res.add(T("Correspondances"), [_txt(f"FR {_g(round(circ), 0)}", caption=T("taille française = tour intérieur en mm")),
                                   _txt(f"US {_g(round(us * 4) / 4, 2)}", caption=T("au quart de taille près")),
                                   _txt(f"{_g(d, 2)} mm", caption=T("diamètre intérieur")), _txt(f"{_g(circ, 1)} mm", caption=T("tour intérieur"))], primary=True)
    res.add(T("Conventions"), note(T("Taille française = circonférence intérieure en millimètres ; taille américaine : diamètre = 11,63 mm + "
                                     "0,8128 mm par taille. Mesurez le doigt en fin de journée, à température ambiante.")))
    return True


# ================================================================== entry point

_CUE = re.compile(r"accouchement|terme|grossesse|\bddr\b|regles|due\s+date|pregnan|lmp|last\s+(?:menstrual\s+)?period|alcool|alcohol|\bbac\b|"
                  r"drinks?|eau|water|masse\s+grasse|graisse|body\s+fat|navy|sommeil|coucher|dormir|reveil|lever|sleep|bed|wake|asleep|"
                  r"tasses?|cups?|cuilleres?|tbsp|tsp|tablespoon|teaspoon|grammes?|grams?|thermostat|\bth\.?\s*\d|gas\s+mark|gaz|"
                  r"recette|recipe|oeufs?|eggs?|pointure|shoe|chaussure|pied|foot|taille|size|bague|ring|doigt|finger|poids\s+(?:ideal|de\s+forme|sante)|"
                  r"ideal\s+(?:body\s+)?weight|healthy\s+weight|proteines?|proteins?|\bpas\b|\bsteps?\b", re.I)


def handle_health_kitchen(q, res):
    low = strip_accents(q.lower().strip().replace("’", "'").replace("œ", "oe")).rstrip("?").strip()
    low = re.sub(r"\s+", " ", low)
    if not _CUE.search(low):
        return False
    for f in (_due_date, _blood_alcohol, _alcohol_units, _water, _navy_body_fat, _ideal_weight, _protein, _steps, _sleep, _cups_grams, _oven,
              _eggs, _ring, _shoe, _clothing):
        if f(low, res):
            return True
    return _scale_recipe(q, low, res)
