"""Calendars and clocks: business days and public holidays, other calendars (Julian, Hebrew, Islamic, French
Republican, Chinese), religious feasts, the time and time zone of a city, a time converted between two cities."""

from __future__ import annotations

import datetime as dt
import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import colon, item, note
from .dates import _DAYS_EN, _DAYS_FR, _MONTHS_EN, _MONTHS_FR, _date_long, _easter, _parse_date

D = dt.timedelta


# ================================================================== helpers

def _nth_weekday(y, month, weekday, n):
    """The n-th ``weekday`` (0 = Monday) of the month; n = -1: the last one."""
    if n > 0:
        d = dt.date(y, month, 1)
        d += D(days=(weekday - d.weekday()) % 7)
        return d + D(weeks=n - 1)
    d = (dt.date(y, month, 28) + D(days=4)).replace(day=1) - D(days=1)
    return d - D(days=(d.weekday() - weekday) % 7)


def _monday_before(d):
    """The Monday strictly before ``d`` (Victoria Day, Journée nationale des patriotes: the Monday before May 25)."""
    return d - D(days=(d.weekday() - 0) % 7 or 7)


def _short(d):
    """'lun. 1er mars 2027' / 'Mon, Mar 1, 2027'."""
    if pick("fr", "en") == "fr":
        return f"{_DAYS_FR[d.weekday()][:3]}. {'1er' if d.day == 1 else d.day} {_MONTHS_FR[d.month - 1]} {d.year}"
    return f"{_DAYS_EN[d.weekday()][:3]}, {_MONTHS_EN[d.month - 1].capitalize()[:3]} {d.day}, {d.year}"


def _txt(latex_text, caption=None):
    safe = re.sub(r"([%_#&$])", r"\\\1", latex_text)
    return item(latex=r"\text{" + safe + "}", text=latex_text, caption=caption)


# ================================================================== public holidays

def _orthodox_easter(y):
    """Orthodox Easter (Julian computus), as a Gregorian date."""
    a, b, c = y % 4, y % 7, y % 19
    d = (19 * c + 15) % 30
    e = (2 * a + 4 * b - d + 34) % 7
    month, day = divmod(d + e + 114, 31)
    return _from_jdn(_jdn_julian(y, month, day + 1))


def _holidays(country, y):
    """[(date, name)] of the public holidays of ``country`` in year ``y``, current rules."""
    e = _easter(y)
    out = []
    if country == "fr":
        out = [(dt.date(y, 1, 1), T("Jour de l'an")), (e + D(days=1), T("Lundi de Pâques")), (dt.date(y, 5, 1), T("Fête du Travail")),
               (dt.date(y, 5, 8), T("Victoire 1945")), (e + D(days=39), T("Ascension")), (e + D(days=50), T("Lundi de Pentecôte")),
               (dt.date(y, 7, 14), T("Fête nationale")), (dt.date(y, 8, 15), T("Assomption")), (dt.date(y, 11, 1), T("Toussaint")),
               (dt.date(y, 11, 11), T("Armistice 1918")), (dt.date(y, 12, 25), T("Noël"))]
    elif country == "be":
        out = [(dt.date(y, 1, 1), T("Jour de l'an")), (e + D(days=1), T("Lundi de Pâques")), (dt.date(y, 5, 1), T("Fête du Travail")),
               (e + D(days=39), T("Ascension")), (e + D(days=50), T("Lundi de Pentecôte")), (dt.date(y, 7, 21), T("Fête nationale")),
               (dt.date(y, 8, 15), T("Assomption")), (dt.date(y, 11, 1), T("Toussaint")), (dt.date(y, 11, 11), T("Armistice 1918")),
               (dt.date(y, 12, 25), T("Noël"))]
    elif country == "qc":
        sj, cd = dt.date(y, 6, 24), dt.date(y, 7, 1)
        out = [(dt.date(y, 1, 1), T("Jour de l'an")), (e - D(days=2), T("Vendredi saint (ou lundi de Pâques, au choix de l'employeur)")),
               (_monday_before(dt.date(y, 5, 25)), T("Journée nationale des patriotes")),
               (sj + D(days=1) if sj.weekday() == 6 else sj, T("Fête nationale du Québec")),
               (cd + D(days=1) if cd.weekday() == 6 else cd, T("Fête du Canada")),
               (_nth_weekday(y, 9, 0, 1), T("Fête du Travail")), (_nth_weekday(y, 10, 0, 2), T("Action de grâce")),
               (dt.date(y, 12, 25), T("Noël"))]
    elif country == "ca":
        cd = dt.date(y, 7, 1)
        out = [(dt.date(y, 1, 1), T("Jour de l'an")), (e - D(days=2), T("Vendredi saint")),
               (_monday_before(dt.date(y, 5, 25)), T("Fête de Victoria")), (cd + D(days=1) if cd.weekday() == 6 else cd, T("Fête du Canada")),
               (_nth_weekday(y, 9, 0, 1), T("Fête du Travail")), (dt.date(y, 9, 30), T("Journée nationale de la vérité et de la réconciliation")),
               (_nth_weekday(y, 10, 0, 2), T("Action de grâce")), (dt.date(y, 11, 11), T("Jour du Souvenir")),
               (dt.date(y, 12, 25), T("Noël")), (dt.date(y, 12, 26), T("Lendemain de Noël"))]
    elif country == "us":
        def observed(d):
            return d - D(days=1) if d.weekday() == 5 else d + D(days=1) if d.weekday() == 6 else d
        out = [(observed(dt.date(y, 1, 1)), T("Jour de l'an")), (_nth_weekday(y, 1, 0, 3), T("Jour de Martin Luther King")),
               (_nth_weekday(y, 2, 0, 3), T("Jour des présidents")), (_nth_weekday(y, 5, 0, -1), T("Memorial Day")),
               (observed(dt.date(y, 6, 19)), T("Juneteenth")), (observed(dt.date(y, 7, 4)), T("Fête de l'Indépendance")),
               (_nth_weekday(y, 9, 0, 1), T("Fête du Travail")), (_nth_weekday(y, 10, 0, 2), T("Columbus Day")),
               (observed(dt.date(y, 11, 11)), T("Jour des anciens combattants")), (_nth_weekday(y, 11, 3, 4), T("Action de grâce (Thanksgiving)")),
               (observed(dt.date(y, 12, 25)), T("Noël"))]
    elif country == "uk":
        def sub(d, taken):
            while d.weekday() >= 5 or d in taken:
                d += D(days=1)
            return d
        ny = sub(dt.date(y, 1, 1), ())
        xmas = sub(dt.date(y, 12, 25), ())
        boxing = sub(dt.date(y, 12, 26), (xmas,))
        out = [(ny, T("Jour de l'an")), (e - D(days=2), T("Vendredi saint")), (e + D(days=1), T("Lundi de Pâques")),
               (_nth_weekday(y, 5, 0, 1), T("Jour férié de début mai")), (_nth_weekday(y, 5, 0, -1), T("Jour férié de printemps")),
               (_nth_weekday(y, 8, 0, -1), T("Jour férié d'été")), (xmas, T("Noël")), (boxing, T("Lendemain de Noël"))]
    return sorted(out)


_COUNTRIES = [
    ("qc", r"(?:au\s+)?quebec|in\s+quebec"),
    ("ca", r"(?:au\s+)?canada(?:\s+\(?federal\)?)?|in\s+canada|(?:au\s+niveau\s+)?federal"),
    ("be", r"(?:en\s+)?belgique|in\s+belgium|belgium"),
    ("us", r"(?:aux\s+)?etats-unis|(?:in\s+the\s+)?(?:us|usa|united\s+states)|(?:in\s+)?america"),
    ("uk", r"(?:au\s+)?royaume-uni|(?:en\s+)?angleterre|(?:in\s+the\s+)?(?:uk|united\s+kingdom)|(?:in\s+)?england"),
    ("fr", r"(?:en\s+)?france|in\s+france"),
]


def _country_name(c):
    return {"fr": T("France"), "be": T("Belgique"), "qc": T("Québec"), "ca": T("Canada (fédéral)"), "us": T("États-Unis (fédéral)"),
            "uk": T("Angleterre et pays de Galles")}[c]


def _country_note(c):
    return {"fr": T("Règles actuelles. En Alsace-Moselle, le Vendredi saint et le 26 décembre sont aussi fériés ; le lundi de "
                    "Pentecôte peut être la journée de solidarité, travaillée."),
            "be": T("Les dix jours fériés légaux ; un jour férié qui tombe un dimanche ou un jour habituel d'inactivité est remplacé "
                    "par un autre jour, fixé dans l'entreprise."),
            "qc": T("Les huit jours fériés de la Loi sur les normes du travail ; le 24 juin et le 1er juillet tombant un dimanche sont "
                    "reportés au lundi."),
            "ca": T("Les dix jours fériés du Code canadien du travail (entreprises de compétence fédérale). Les provinces ont leurs "
                    "propres listes."),
            "us": T("Jours fériés fédéraux, avec leur date observée (samedi -> vendredi, dimanche -> lundi)."),
            "uk": T("Jours fériés ordinaires, avec les reports au lundi ; les jours exceptionnels (couronnement, jubilé…) n'y sont pas.")}[c]


def _find_country(text, default):
    t = strip_accents(text.lower())
    for code, rx in _COUNTRIES:
        if re.search(rf"(?<![\w-])(?:{rx})(?![\w-])", t):
            return code
    return default


def _strip_country(text):
    t = strip_accents(text.lower())
    for _, rx in _COUNTRIES:
        t = re.sub(rf"(?<![\w-])(?:{rx})(?![\w-])", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,")


def _holidays_answer(low, res):
    m = (re.fullmatch(r"(?:(?:liste\s+des|les|quels\s+sont\s+les)\s+)?jours?\s+feries\s+(.*?)\s*(?:en\s+|de\s+|pour\s+)?(\d{4})(.*)", low)
         or re.fullmatch(r"(?:(?:list\s+of\s+)?(?:the\s+)?)?(?:public|bank|federal|statutory)\s+holidays\s+(.*?)\s*(?:in\s+|for\s+|of\s+)?(\d{4})(.*)", low)
         or re.fullmatch(r"(.*?)\s*(?:public|bank|federal|statutory)\s+holidays\s+(?:in\s+|for\s+)?(\d{4})()", low))
    if not m:
        return False
    rest = (m.group(1) + " " + m.group(3)).strip()
    country = _find_country(rest, pick("fr", "us") if "federal" not in low else "us")
    if _strip_country(rest) not in ("", "en", "in", "au", "aux", "pour", "for", "the", "de"):
        return False
    y = int(m.group(2))
    if not 1900 <= y <= 2200:
        raise ParseError(T("Année hors limites (1900 à 2200)."))
    hol = _holidays(country, y)
    res.interpretation(rf"\text{{{T('jours fériés')}, {_country_name(country)}, {y}}}", f"{T('jours fériés')}, {_country_name(country)}, {y}")
    res.add(T("Liste"), [item(latex=rf"\text{{{_short(d)}}}", text=_short(d), caption=name) for d, name in hol], primary=True)
    res.add(T("Nombre de jours fériés"), item(latex=str(len(hol)), text=str(len(hol))))
    weekend = [d for d, _ in hol if d.weekday() >= 5]
    if weekend:
        res.add(T("Un samedi ou un dimanche"), note(T("%(n)s sur %(t)s", n=len(weekend), t=len(hol))))
    res.add(T("Remarque"), note(_country_note(country)))
    return True


def _business_days_answer(low, q, res):
    m = (re.fullmatch(r"(?:(?:le\s+)?nombre\s+de\s+|combien\s+(?:de\s+|y\s+a-t-il\s+de\s+))?jours\s+(ouvres|ouvrables)\s+(?:y\s+a-t-il\s+)?"
                      r"(?:entre\s+|du\s+|de\s+)(.+?)\s+(?:et|au|a|jusqu'au)\s+(.+)", low)
         or re.fullmatch(r"(?:(?:the\s+)?number\s+of\s+|how\s+many\s+)?(business|working|work)\s+days\s+(?:are\s+there\s+)?"
                         r"(?:between\s+|from\s+)(.+?)\s+(?:and|to|until|through)\s+(.+)", low))
    if not m:
        return False
    kind, a, b = m.groups()
    country = _find_country(b, None) or _find_country(a, None)
    b = _strip_country(b)
    explicit = country is not None
    if country is None:
        country = pick("fr", None)
    d1, d2 = _parse_date(a, res), _parse_date(b, res)
    if d1 is None or d2 is None:
        return False
    if d2 < d1:
        d1, d2 = d2, d1
    if (d2 - d1).days > 366 * 50:
        raise ParseError(T("Intervalle trop long (50 ans au plus)."))
    saturday_works = kind == "ouvrables"
    hol = {}
    if country:
        for y in range(d1.year, d2.year + 1):
            hol.update({d: n for d, n in _holidays(country, y)})
    total = (d2 - d1).days + 1
    days = [d1 + D(days=k) for k in range(total)]
    off_week = [d for d in days if d.weekday() == 6 or (d.weekday() == 5 and not saturday_works)]
    off_hol = [d for d in days if d in hol and d not in off_week]
    n = total - len(off_week) - len(off_hol)
    res.interpretation(rf"\text{{{_short(d1)} → {_short(d2)}}}", f"{_short(d1)} → {_short(d2)}")
    label = T("Jours ouvrables (lundi à samedi)") if saturday_works else T("Jours ouvrés")
    res.add(label, item(latex=str(n), text=str(n)), primary=True)
    lines = [_txt(T("%(n)s jours au total, bornes comprises", n=total)),
             _txt((T("%(n)s dimanches", n=len(off_week)) if saturday_works else T("%(n)s jours de week-end", n=len(off_week))))]
    if country:
        lines.append(_txt(T("%(n)s jours fériés en semaine (%(c)s)", n=len(off_hol), c=_country_name(country))))
    res.add(T("Décompte"), lines)
    if off_hol:
        res.add(T("Jours fériés retirés"), [item(latex=rf"\text{{{_short(d)}}}", text=_short(d), caption=hol[d]) for d in off_hol])
    notes = [note(T("Les deux dates sont comptées (comme NETWORKDAYS dans un tableur)."))]
    if not country:
        notes.append(note(T("Aucun jour férié retiré : précisez le pays (in France, in Quebec, in Canada, in the US, in the UK).")))
    elif not explicit:
        notes.append(note(T("Jours fériés de France ; pour un autre pays : « … au Québec », « … en Belgique », « … au Canada »…")))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== other calendars

def _jdn_greg(d):
    return d.toordinal() + 1721425


def _from_jdn(j):
    return dt.date.fromordinal(j - 1721425)


def _jdn_julian(y, m, d):
    a = (14 - m) // 12
    y2, m2 = y + 4800 - a, m + 12 * a - 3
    return d + (153 * m2 + 2) // 5 + 365 * y2 + y2 // 4 - 32083


def _julian_from_jdn(j):
    c = j + 32082
    d = (4 * c + 3) // 1461
    e = c - 1461 * d // 4
    m = (5 * e + 2) // 153
    return d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1


def _weekday_of_jdn(j):
    return j % 7          # 0 = Monday


def _julian_text(y, m, d):
    wd = _weekday_of_jdn(_jdn_julian(y, m, d))
    if pick("fr", "en") == "fr":
        return f"{_DAYS_FR[wd]} {'1er' if d == 1 else d} {_MONTHS_FR[m - 1]} {y}"
    return f"{_DAYS_EN[wd]}, {_MONTHS_EN[m - 1].capitalize()} {d}, {y}"


# ---- Hebrew (arithmetic calendar, Reingold and Dershowitz)

_HEBREW_EPOCH = -1373427            # R.D. of 1 Tishri AM 1


def _h_leap(y):
    return (7 * y + 1) % 19 < 7


def _h_elapsed(y):
    months = (235 * y - 234) // 19
    parts = 12084 + 13753 * months
    day = 29 * months + parts // 25920
    return day + 1 if (3 * (day + 1)) % 7 < 3 else day


def _h_new_year(y):
    ny0, ny1, ny2 = _h_elapsed(y - 1), _h_elapsed(y), _h_elapsed(y + 1)
    corr = 2 if ny2 - ny1 == 356 else 1 if ny1 - ny0 == 382 else 0
    return _HEBREW_EPOCH + ny1 + corr


def _h_month_days(y, m):
    length = _h_new_year(y + 1) - _h_new_year(y)
    if m in (2, 4, 6, 10, 13) or (m == 12 and not _h_leap(y)) or (m == 8 and length not in (355, 385)) or \
            (m == 9 and length in (353, 383)):
        return 29
    return 30


def _h_fixed(y, m, d):
    last = 13 if _h_leap(y) else 12
    if m < 7:
        days = sum(_h_month_days(y, k) for k in range(7, last + 1)) + sum(_h_month_days(y, k) for k in range(1, m))
    else:
        days = sum(_h_month_days(y, k) for k in range(7, m))
    return _h_new_year(y) + days + d - 1


def _h_from_fixed(r):
    approx = (r - _HEBREW_EPOCH) * 98496 // 35975351 + 1
    y = approx - 1 if _h_new_year(approx) > r else approx
    if _h_new_year(y + 1) <= r:
        y += 1
    m = 7 if r < _h_fixed(y, 1, 1) else 1
    while r > _h_fixed(y, m, _h_month_days(y, m)):
        m += 1
    return y, m, r - _h_fixed(y, m, 1) + 1


_H_MONTHS_FR = ["nissan", "iyar", "sivan", "tamouz", "av", "eloul", "tichri", "hechvan", "kislev", "tevet", "chevat", "adar", "adar II"]
_H_MONTHS_EN = ["Nisan", "Iyar", "Sivan", "Tammuz", "Av", "Elul", "Tishrei", "Cheshvan", "Kislev", "Tevet", "Shevat", "Adar", "Adar II"]


def _h_month_name(y, m):
    name = pick(_H_MONTHS_FR, _H_MONTHS_EN)[m - 1]
    if m == 12 and _h_leap(y):
        name += " I"
    return name


def _hebrew_text(r):
    y, m, d = _h_from_fixed(r)
    return f"{d} {_h_month_name(y, m)} {y}"


# ---- Islamic (tabular calendar, civil epoch)

_ISLAMIC_EPOCH = 227015             # R.D. of 1 Muharram AH 1 = 16 July 622 (Julian)


def _i_fixed(y, m, d):
    return d + 29 * (m - 1) + (6 * m - 1) // 11 + (y - 1) * 354 + (3 + 11 * y) // 30 + _ISLAMIC_EPOCH - 1


def _i_from_fixed(r):
    y = (30 * (r - _ISLAMIC_EPOCH) + 10646) // 10631
    m = min(12, (11 * (r - _i_fixed(y, 1, 1)) + 330) // 325)
    return y, m, r - _i_fixed(y, m, 1) + 1


_I_MONTHS_FR = ["mouharram", "safar", "rabia al-awal", "rabia ath-thani", "joumada al-oula", "joumada ath-thania", "rajab", "chaabane",
                "ramadan", "chawwal", "dhou al-qi'da", "dhou al-hijja"]
_I_MONTHS_EN = ["Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani", "Jumada al-Awwal", "Jumada al-Thani", "Rajab", "Sha'ban",
                "Ramadan", "Shawwal", "Dhu al-Qi'dah", "Dhu al-Hijjah"]


def _islamic_text(r):
    y, m, d = _i_from_fixed(r)
    return f"{d} {pick(_I_MONTHS_FR, _I_MONTHS_EN)[m - 1]} {y}"


# ---- French Republican calendar (as used, years I to XIV)

_REP_START = {1: (1792, 9, 22), 2: (1793, 9, 22), 3: (1794, 9, 22), 4: (1795, 9, 23), 5: (1796, 9, 22), 6: (1797, 9, 22), 7: (1798, 9, 22),
              8: (1799, 9, 23), 9: (1800, 9, 23), 10: (1801, 9, 23), 11: (1802, 9, 23), 12: (1803, 9, 24), 13: (1804, 9, 23),
              14: (1805, 9, 23), 15: (1806, 9, 23)}
_REP_MONTHS = ["vendémiaire", "brumaire", "frimaire", "nivôse", "pluviôse", "ventôse", "germinal", "floréal", "prairial", "messidor",
               "thermidor", "fructidor"]
_REP_DECADE = ["primidi", "duodi", "tridi", "quartidi", "quintidi", "sextidi", "septidi", "octidi", "nonidi", "décadi"]
_REP_EXTRA = ["jour de la Vertu", "jour du Génie", "jour du Travail", "jour de l'Opinion", "jour des Récompenses", "jour de la Révolution"]


def _roman(n):
    out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                 (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            out, n = out + s, n - v
    return out


def _republican(d):
    """(text, None) for a date of 22 Sept 1792 to 31 Dec 1805, else None."""
    if not dt.date(1792, 9, 22) <= d <= dt.date(1805, 12, 31):
        return None
    year = max(y for y, s in _REP_START.items() if dt.date(*s) <= d)
    k = (d - dt.date(*_REP_START[year])).days
    month, day = divmod(k, 30)
    an = T("an %(y)s", y=_roman(year))
    if month == 12:
        return f"{_REP_EXTRA[day]} {an}"
    return f"{_REP_DECADE[day % 10]} {day + 1 if day else '1er'} {_REP_MONTHS[month]} {an}"


def _republican_to_greg(day, month_name, year):
    month = next((k for k, n in enumerate(_REP_MONTHS) if strip_accents(n) == strip_accents(month_name)), None)
    if month is None or year not in _REP_START or year > 14 or not 1 <= day <= 30:
        return None
    return dt.date(*_REP_START[year]) + D(days=30 * month + day - 1)


# ---- Chinese year

_ANIMALS_FR = ["Rat", "Bœuf", "Tigre", "Lapin", "Dragon", "Serpent", "Cheval", "Chèvre", "Singe", "Coq", "Chien", "Cochon"]
_ANIMALS_EN = ["Rat", "Ox", "Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat", "Monkey", "Rooster", "Dog", "Pig"]
_ELEMENTS_FR = ["bois", "feu", "terre", "métal", "eau"]
_ELEMENTS_EN = ["Wood", "Fire", "Earth", "Metal", "Water"]
_STEMS = [("甲", "jia"), ("乙", "yi"), ("丙", "bing"), ("丁", "ding"), ("戊", "wu"), ("己", "ji"), ("庚", "geng"), ("辛", "xin"),
          ("壬", "ren"), ("癸", "gui")]          # pinyin without the tone marks (read as accents by the language checks)
_BRANCHES = [("子", "zi"), ("丑", "chou"), ("寅", "yin"), ("卯", "mao"), ("辰", "chen"), ("巳", "si"), ("午", "wu"), ("未", "wei"),
             ("申", "shen"), ("酉", "you"), ("戌", "xu"), ("亥", "hai")]


def _chinese_new_year(y):
    """Gregorian date of the Chinese New Year of ``y``: the second new moon (Beijing date) after the winter solstice of
    ``y`` - 1, and always between 21 January and 20 February: a leap month after the 11th (2033) makes the rule give
    20 January 2034, and the next new moon (19 February) is the right one."""
    from .ephemerides import _phase_utc, _season
    bj = dt.timezone(D(hours=8))
    solstice = _season(y - 1, 3).astimezone(bj).date()
    k = int(((dt.datetime(y - 1, 12, 1, tzinfo=dt.timezone.utc) - dt.datetime(2000, 1, 6, tzinfo=dt.timezone.utc)).days) / 29.530588861) - 1
    found = []
    while len(found) < 2 or found[-1] < dt.date(y, 1, 21):
        t = _phase_utc(k).astimezone(bj).date()
        if t > solstice:
            found.append(t)
        k += 1
    return found[-1]


def _chinese_year(y):
    stem, branch = (y - 4) % 10, (y - 4) % 12
    animal = pick(_ANIMALS_FR, _ANIMALS_EN)[branch]
    element = pick(_ELEMENTS_FR, _ELEMENTS_EN)[stem // 2]
    yin = stem % 2 == 1
    return animal, element, yin, f"{_STEMS[stem][0]}{_BRANCHES[branch][0]} ({_STEMS[stem][1]}-{_BRANCHES[branch][1]})"


def _chinese_label(y):
    animal, element, yin, _ = _chinese_year(y)
    return T("%(a)s de %(e)s", a=animal, e=element) if pick("fr", "en") == "fr" else f"{element} {animal}"


# ================================================================== answers: conversions

_CAL_WORDS = {
    "julian": r"(?:calendrier\s+)?julien|(?:the\s+)?julian(?:\s+calendar)?",
    "hebrew": r"(?:calendrier\s+)?(?:hebreu|hebraique|juif)|(?:the\s+)?(?:hebrew|jewish)(?:\s+calendar)?",
    "islamic": r"(?:calendrier\s+)?(?:musulman|hegirien|islamique)|(?:the\s+)?(?:islamic|hijri|muslim)(?:\s+calendar)?",
    "republican": r"(?:calendrier\s+)?(?:republicain|revolutionnaire)|(?:the\s+)?(?:french\s+)?(?:republican|revolutionary)(?:\s+calendar)?",
    "chinese": r"(?:calendrier\s+)?chinois|(?:the\s+)?chinese(?:\s+calendar)?",
    "all": r"tous\s+les\s+calendriers|(?:les\s+)?autres\s+calendriers|all\s+calendars|other\s+calendars",
}


def _which_calendar(text):
    for k, rx in _CAL_WORDS.items():
        if re.fullmatch(rx, text.strip()):
            return k
    return None


def _calendar_rows(d, which):
    r = d.toordinal()
    rows = []
    if which in ("julian", "all"):
        y, m, dd = _julian_from_jdn(_jdn_greg(d))
        rows.append((T("Calendrier julien"), _julian_text(y, m, dd)))
    if which in ("hebrew", "all"):
        rows.append((T("Calendrier hébreu"), _hebrew_text(r)))
    if which in ("islamic", "all"):
        rows.append((T("Calendrier musulman (tabulaire)"), _islamic_text(r)))
    if which in ("republican", "all"):
        rep = _republican(d)
        if rep or which == "republican":
            rows.append((T("Calendrier républicain"), rep or T("hors de la période d'usage (22 septembre 1792 au 31 décembre 1805)")))
    if which in ("chinese", "all"):
        cny = _chinese_new_year(d.year) if 1900 <= d.year <= 2100 else None
        cy = d.year if cny is None or d >= cny else d.year - 1
        rows.append((T("Année chinoise"), _chinese_label(cy) + (f" ({T('avant le Nouvel An chinois du %(d)s', d=_short(cny))})"
                                                                 if cny and d < cny else "")))
    if which == "all":
        rows.append((T("Jour julien (à midi)"), str(_jdn_greg(d))))
    return rows


def _calendar_notes(which):
    notes = []
    if which in ("islamic", "all"):
        notes.append(note(T("Calendrier musulman arithmétique (tabulaire) : le début réel des mois dépend de l'observation du croissant "
                            "et peut différer d'un ou deux jours selon les pays.")))
    if which in ("hebrew", "all"):
        notes.append(note(T("Le jour hébreu commence au coucher du soleil, la veille au soir.")))
    if which == "julian":
        notes.append(note(T("Écart julien–grégorien : 10 jours de 1582 à 1700, 13 jours de 1900 à 2100.")))
    return notes


def _conversion_answer(low, res):
    # « 1er janvier 2000 en calendrier julien », « calendrier hébreu aujourd'hui », "July 4 1776 in the Hebrew calendar"
    cal = "|".join(f"(?:{rx})" for rx in _CAL_WORDS.values())
    m = (re.fullmatch(rf"(.+?)\s+(?:en|dans\s+le|dans\s+les|dans|selon\s+le|au)\s+({cal})", low)
         or re.fullmatch(rf"(.+?)\s+(?:in|on|to)\s+({cal})", low))
    date_text, which = (m.group(1), _which_calendar(m.group(2))) if m else (None, None)
    if not m:
        m = re.fullmatch(rf"(?:date\s+(?:dans\s+le\s+|du\s+)?)?({cal})\s+(?:de\s+|du\s+|pour\s+|for\s+|of\s+|le\s+|on\s+)?(.+)", low)
        if m:
            which, date_text = _which_calendar(m.group(1)), m.group(2)
    if not which:
        return False
    # the reverse direction: « 26 messidor an II en grégorien », "15 Nisan 5786 to gregorian" — handled by _reverse_answer
    d = _parse_date(date_text, res)
    if d is None:
        return False
    rows = _calendar_rows(d, which)
    res.interpretation(rf"\text{{{_date_long(d)}}}", _date_long(d))
    first, rest = rows[0], rows[1:]
    if which == "all":
        res.add(T("Dans les autres calendriers"), [_txt(v, caption=k) for k, v in rows], primary=True)
        rest = []
    else:
        res.add(first[0], _txt(first[1]), primary=True)
    if rest:
        res.add(T("Autres calendriers"), [_txt(v, caption=k) for k, v in rest])
    notes = _calendar_notes(which)
    if notes:
        res.add(T("Remarques"), notes)
    return True


_GREG = r"(?:en|au|dans\s+le|to|in(?:to)?|in\s+the)\s+(?:calendrier\s+)?(?:gregorien|gregorian)(?:\s+calendar)?"


def _reverse_answer(low, res):
    # Republican -> Gregorian: « 26 messidor an II », « 18 brumaire an VIII en grégorien »
    reps = "|".join(strip_accents(n) for n in _REP_MONTHS)
    m = re.fullmatch(rf"(?:(?:quelle\s+est\s+la\s+)?date\s+(?:du\s+)?)?(1er|\d{{1,2}})\s+({reps})\s+(?:an\s+)?([ivx]+|\d{{1,2}})(?:\s+{_GREG})?", low)
    if m:
        day = 1 if m.group(1) == "1er" else int(m.group(1))
        yr = m.group(3)
        year = int(yr) if yr.isdigit() else _from_roman(yr.upper())
        d = _republican_to_greg(day, m.group(2), year)
        if d is None:
            raise ParseError(T("Date républicaine invalide (an I à an XIV, jours 1 à 30)."))
        txt = _republican(d)
        res.interpretation(rf"\text{{{txt}}}", txt)
        res.add(T("Calendrier grégorien"), _txt(_date_long(d)), primary=True)
        return True
    # Julian -> Gregorian: « 4 octobre 1582 julien en grégorien », "October 4 1582 Julian to Gregorian"
    m = re.fullmatch(rf"(.+?)\s+(?:\(?(?:calendrier\s+)?julien\)?|\(?julian\)?(?:\s+calendar)?|(?:du|in\s+the)\s+calendrier\s+julien)\s+{_GREG}", low)
    if m:
        probe = type("R", (), {"volatile": False})()
        g = _parse_date(m.group(1), probe)          # read as y, m, d only
        if g is None:
            return False
        jd = _jdn_julian(g.year, g.month, g.day)
        d = _from_jdn(jd)
        res.interpretation(rf"\text{{{_julian_text(g.year, g.month, g.day)} ({T('julien')})}}", f"{_julian_text(g.year, g.month, g.day)} ({T('julien')})")
        res.add(T("Calendrier grégorien"), _txt(_date_long(d)), primary=True)
        res.add(T("Écart"), _txt(T("%(n)s jours", n=(d - g).days)))
        return True
    # Hebrew -> Gregorian: « 15 nissan 5786 », "1 Tishrei 5787"
    hm = {strip_accents(n.lower()): k + 1 for names in (_H_MONTHS_FR, _H_MONTHS_EN) for k, n in enumerate(names)}
    hm.update({"tishri": 7, "nisan": 1, "nissan": 1, "heshvan": 8, "marheshvan": 8, "tamuz": 7 - 3, "iyyar": 2, "adar i": 12, "shvat": 11,
               "chevat": 11, "tevet": 10, "elul": 6, "eloul": 6})
    names = "|".join(sorted((re.escape(k) for k in hm), key=len, reverse=True))
    m = re.fullmatch(rf"(\d{{1,2}})\s+({names})\s+(\d{{4}})(?:\s+{_GREG})?", low)
    if m and int(m.group(3)) > 3760:
        d_, mo, y = int(m.group(1)), hm[m.group(2)], int(m.group(3))
        if mo == 13 and not _h_leap(y):
            raise ParseError(T("L'année %(y)s n'est pas embolismique : pas de mois d'adar II.", y=y))
        if not 1 <= d_ <= _h_month_days(y, mo):
            raise ParseError(T("Ce mois n'a que %(n)s jours.", n=_h_month_days(y, mo)))
        g = dt.date.fromordinal(_h_fixed(y, mo, d_))
        res.interpretation(rf"\text{{{d_} {_h_month_name(y, mo)} {y}}}", f"{d_} {_h_month_name(y, mo)} {y}")
        res.add(T("Calendrier grégorien"), _txt(_date_long(g)), primary=True)
        res.add(T("Remarque"), note(T("Le jour hébreu commence au coucher du soleil, la veille au soir.")))
        return True
    # Islamic -> Gregorian: « 1 ramadan 1448 », "1 Muharram 1448"
    im = {strip_accents(n.lower()).replace("'", ""): k + 1 for names in (_I_MONTHS_FR, _I_MONTHS_EN) for k, n in enumerate(names)}
    im.update({"chaabane": 8, "shaban": 8, "chawal": 10, "shawal": 10, "muharram": 1, "moharram": 1})
    names = "|".join(sorted((re.escape(k) for k in im), key=len, reverse=True))
    m = re.fullmatch(rf"(\d{{1,2}})\s+({names})\s+(\d{{3,4}})(?:\s+(?:ah|h|de\s+l'hegire))?(?:\s+{_GREG})?", low.replace("'", ""))
    if m and 1 <= int(m.group(1)) <= 30:
        d_, mo, y = int(m.group(1)), im[m.group(2)], int(m.group(3))
        g = dt.date.fromordinal(_i_fixed(y, mo, d_))
        res.interpretation(rf"\text{{{d_} {pick(_I_MONTHS_FR, _I_MONTHS_EN)[mo - 1]} {y}}}", f"{d_} {pick(_I_MONTHS_FR, _I_MONTHS_EN)[mo - 1]} {y}")
        res.add(T("Calendrier grégorien"), _txt(_date_long(g)), primary=True)
        res.add(T("Remarque"), note(T("Calendrier musulman arithmétique (tabulaire) : le début réel des mois dépend de l'observation du croissant "
                                      "et peut différer d'un ou deux jours selon les pays.")))
        return True
    return False


def _from_roman(s):
    vals = {"I": 1, "V": 5, "X": 10}
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = vals.get(a, 0)
        total += -v if vals.get(b, 0) > v else v
    return total


def _chinese_answer(low, res):
    m = (re.fullmatch(r"(?:(?:l'|quelle\s+)?annee\s+chinoise|signe\s+(?:astrologique\s+)?chinois|horoscope\s+chinois|zodiaque\s+chinois|"
                      r"nouvel\s+an\s+chinois|animal\s+chinois)\s+(?:de\s+|en\s+|pour\s+|du\s+)?(.+)", low)
         or re.fullmatch(r"(?:the\s+)?(?:chinese\s+(?:zodiac|year|new\s+year|sign|animal)|chinese\s+zodiac\s+sign)\s+(?:of\s+|for\s+|in\s+)?(.+)", low)
         or re.fullmatch(r"(.+?)\s+(?:chinese\s+zodiac|chinese\s+new\s+year|annee\s+chinoise|nouvel\s+an\s+chinois)", low))
    if not m:
        return False
    arg = m.group(1).strip()
    d = None
    if re.fullmatch(r"\d{4}", arg):
        y = int(arg)
    else:
        d = _parse_date(arg, res)
        if d is None:
            return False
        y = d.year
    if not 1900 <= y <= 2100:
        raise ParseError(T("Année hors limites (1900 à 2100)."))
    cny = _chinese_new_year(y)
    cy = y if d is None or d >= cny else y - 1
    animal, element, yin, name = _chinese_year(cy)
    res.interpretation(rf"\text{{{T('année chinoise')} {y}}}" if d is None else rf"\text{{{_date_long(d)}}}",
                       f"{T('année chinoise')} {y}" if d is None else _date_long(d))
    new_year_q = d is None and re.search(r"nouvel\s+an|new\s+year", low)
    if new_year_q:
        res.add(T("Nouvel An chinois"), _txt(_date_long(cny)), primary=True)
    res.add(T("Signe"), _txt(_chinese_label(cy)), primary=not new_year_q)
    res.add(T("Cycle sexagésimal"), [_txt(name, caption=T("tronc céleste et branche terrestre")),
                                      _txt(T("yin") if yin else T("yang"))])
    nxt = _chinese_new_year(cy + 1) if cy + 1 <= 2100 else None
    span = [_txt(_short(_chinese_new_year(cy)) + (f" → {_short(nxt - D(days=1))}" if nxt else ""), caption=T("année %(a)s", a=_chinese_label(cy)))]
    res.add(T("Année chinoise"), span)
    notes = [note(T("L'année chinoise commence à la deuxième nouvelle lune après le solstice d'hiver (heure de Pékin), entre le 21 janvier "
                    "et le 20 février : une naissance en janvier ou début février relève souvent de l'année précédente."))]
    if d is not None and d < cny:
        notes.insert(0, note(T("Avant le Nouvel An chinois du %(d)s : année précédente.", d=_short(cny))))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== religious feasts

_FEASTS = [
    # key, regex, kind
    ("orthodox", r"paques\s+orthodoxes?|orthodox\s+easter", "orth"),
    ("ash", r"mercredi\s+des\s+cendres|ash\s+wednesday", "e-46"),
    ("mardi", r"mardi\s+gras|shrove\s+tuesday", "e-47"),
    ("palm", r"(?:dimanche\s+des\s+)?rameaux|palm\s+sunday", "e-7"),
    ("good", r"vendredi\s+saint|good\s+friday", "e-2"),
    ("asc", r"(?:l'|jeudi\s+de\s+l')?ascension|ascension\s+day", "e+39"),
    ("pent", r"(?:la\s+)?pentecote|pentecost|whitsun", "e+49"),
    ("advent", r"(?:premier\s+dimanche\s+de\s+l')?avent|(?:first\s+sunday\s+of\s+)?advent", "advent"),
    ("rosh", r"ro(?:s|ch)h?\s+ha-?ch?ana|rosh\s+hashanah?", "h:7:1:+1"),
    ("kippur", r"yom\s+kipp?(?:o|ou|u)r", "h:7:10:+1"),
    ("sukkot", r"souccot|soukkot|sukkot|souccoth", "h:7:15:+1"),
    ("hanukkah", r"hanouc?ca|hanouk?ka|hanukk?ah|chanukk?ah", "h:9:25:+1"),
    ("purim", r"pourim|purim", "h:purim:0"),
    ("pesach", r"pessah|pessa'h|pesach|paque\s+juive|passover", "h:1:15:0"),
    ("shavuot", r"chavouot|shavuot", "h:3:6:0"),
    ("ramadan", r"(?:debut\s+du\s+)?ramadan|(?:start\s+of\s+)?ramadan", "i:9:1"),
    ("fitr", r"a[iï]d\s+el[- ]fitr|eid\s+al[- ]fitr", "i:10:1"),
    ("adha", r"a[iï]d\s+el[- ](?:adha|kebir)|eid\s+al[- ]adha", "i:12:10"),
    ("hijri", r"nouvel\s+an\s+(?:musulman|hegirien)|islamic\s+new\s+year|hijri\s+new\s+year", "i:1:1"),
    ("mawlid", r"mawlid|mouloud|al[- ]mawlid", "i:3:12"),
]


def _feast_name(key):
    return {"orthodox": T("Pâques orthodoxe"), "ash": T("Mercredi des Cendres"), "mardi": T("Mardi gras"), "palm": T("Rameaux"),
            "good": T("Vendredi saint"), "asc": T("Ascension"), "pent": T("Pentecôte"), "advent": T("Premier dimanche de l'Avent"),
            "rosh": T("Roch Hachana"), "kippur": T("Yom Kippour"), "sukkot": T("Souccot"), "hanukkah": T("Hanoucca"),
            "purim": T("Pourim"), "pesach": T("Pessah"), "shavuot": T("Chavouot"), "ramadan": T("Début du ramadan"),
            "fitr": T("Aïd el-Fitr"), "adha": T("Aïd el-Adha"), "hijri": T("Nouvel An de l'hégire"), "mawlid": T("Mawlid")}[key]


def _feast_dates(kind, y):
    """[date] of the feast in Gregorian year ``y``."""
    if kind == "orth":
        return [_orthodox_easter(y)]
    if kind.startswith("e"):
        return [_easter(y) + D(days=int(kind[1:]))]
    if kind == "advent":
        xmas = dt.date(y, 12, 25)
        return [xmas - D(days=(xmas.weekday() + 1) % 7 or 7) - D(weeks=3)]
    if kind.startswith("h:"):
        parts = kind.split(":")
        out = []
        for hy in (y + 3760, y + 3761):
            if parts[1] == "purim":
                m, d_ = (13 if _h_leap(hy) else 12), 14
            else:
                m, d_ = int(parts[1]), int(parts[2])
            g = dt.date.fromordinal(_h_fixed(hy, m, d_))
            if g.year == y:
                out.append(g)
        return sorted(set(out))
    if kind.startswith("i:"):
        _, m, d_ = kind.split(":")
        out = []
        for iy in range(int((y - 622) * 1.0307) - 1, int((y - 622) * 1.0307) + 3):
            g = dt.date.fromordinal(_i_fixed(iy, int(m), int(d_)))
            if g.year == y:
                out.append((g, iy))
        return out
    return []


def _feast_answer(low, res):
    for key, rx, kind in _FEASTS:
        m = (re.fullmatch(rf"(?:(?:quelle\s+est\s+la\s+)?date\s+(?:de\s+|du\s+|des\s+|d')?|quand\s+(?:tombe|est|sera|commence)\s+|"
                          rf"(?:the\s+)?date\s+of\s+|when\s+(?:is|does)\s+)?(?:la\s+|le\s+|l')?(?:{rx})(?:\s+(?:en|in))?\s+(\d{{4}})(?:\s+(?:start|begin))?", low))
        if not m:
            continue
        y = int(m.group(1))
        if not 1900 <= y <= 2200:
            raise ParseError(T("Année hors limites (1900 à 2200)."))
        found = _feast_dates(kind, y)
        name = _feast_name(key)
        res.interpretation(rf"\text{{{name} {y}}}", f"{name} {y}")
        if kind.startswith("i:"):
            res.add(T("Date"), [_txt(_date_long(g), caption=_islamic_text(g.toordinal())) for g, _ in found], primary=True)
            if key == "ramadan" and found:
                end = dt.date.fromordinal(_i_fixed(found[0][1], 10, 1) - 1)
                res.add(T("Fin du ramadan"), _txt(_date_long(end), caption=T("veille de l'Aïd el-Fitr")))
            res.add(T("Remarque"), note(T("Calendrier musulman arithmétique (tabulaire) : le début réel des mois dépend de l'observation du "
                                          "croissant et peut différer d'un ou deux jours selon les pays. La fête commence la veille au soir.")))
            return True
        res.add(T("Date"), [_txt(_date_long(g)) for g in found], primary=True)
        if kind.startswith("h:"):
            res.add(T("Calendrier hébreu"), [_txt(_hebrew_text(g.toordinal())) for g in found])
            res.add(T("Remarque"), note(T("La fête commence au coucher du soleil, la veille au soir. Calendrier hébreu arithmétique, celui qui "
                                          "est en usage.")))
        if kind == "orth":
            west = _easter(y)
            res.add(T("Pâques (catholique et protestante)"), _txt(_date_long(west)))
            res.add(T("Méthode"), note(T("Comput julien (date de Pâques dans le calendrier julien), puis conversion au calendrier grégorien.")))
        return True
    return False


# ================================================================== clocks

def _city_zone(text):
    from .ephemerides import _city_label, _find_city, _time_zone, _zone
    ci, _, written = _find_city(text)
    if ci is None:
        return None
    zname, guessed = _time_zone(ci)
    z = _zone(zname)
    if z is None:
        return None
    name, country = _city_label(ci)
    return name, country, zname, z, guessed


def _clock_answer(low, q, res):
    from .ephemerides import _offset_txt
    clean = q.strip().rstrip("?").strip()
    m = (re.fullmatch(r"(?:quelle\s+heure\s+est-il|(?:l')?heure(?:\s+(?:actuelle|locale|qu'il\s+est))?|il\s+est\s+quelle\s+heure)\s+(?:à|a|au|aux|en)\s+(.+)", clean, re.I)
         or re.fullmatch(r"(?:what\s+time\s+is\s+it|(?:the\s+)?(?:current\s+|local\s+)?time)\s+(?:now\s+)?in\s+(.+?)(?:\s+(?:now|right\s+now))?", clean, re.I))
    zone_q = (re.fullmatch(r"(?:quel\s+est\s+le\s+)?fuseau\s+horaire\s+(?:de|d'|du|à|a|en|au)\s*(.+)", clean, re.I)
              or re.fullmatch(r"(?:what\s+is\s+the\s+)?time\s*zone\s+(?:of|in|for)\s+(.+)", clean, re.I)
              or re.fullmatch(r"(.+?)\s+time\s*zone", clean, re.I))
    conv = (re.fullmatch(r"(?:quand\s+il\s+est\s+)?(\d{1,2})\s*h\s*(\d{2})?\s+(?:à|a)\s+(.+?)\s*,?\s+(?:quelle\s+heure\s+est-il|(?:quelle\s+)?heure|"
                         r"combien)\s+(?:à|a|au|en)\s+(.+)", clean, re.I)
            or re.fullmatch(r"(\d{1,2})\s*h\s*(\d{2})?\s+(?:à|a)\s+(.+?)\s+en\s+heure\s+(?:de|d')\s*(.+)", clean, re.I)
            or re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?\s+(?:in\s+)?(.+?)\s+(?:to|in)\s+(.+?)(?:\s+time)?", clean, re.I))
    if not (m or zone_q or conv):
        return False
    now = dt.datetime.now(dt.timezone.utc)
    res.volatile = True                  # the current time, and summer time, depend on today
    if conv:
        g = conv.groups()
        if len(g) == 4:
            hh, mm, ampm, a, b = int(g[0]), int(g[1] or 0), None, g[2], g[3]
        else:
            hh, mm, ampm, a, b = int(g[0]), int(g[1] or 0), g[2], g[3], g[4]
        if ampm:
            if not 1 <= hh <= 12:
                return False
            hh = hh % 12 + (12 if ampm.lower().startswith("p") else 0)
        if hh > 23 or mm > 59:
            return False
        za, zb = _city_zone(a), _city_zone(b)
        if not za or not zb:
            return False
        res.volatile = True
        local = now.astimezone(za[3])
        start = dt.datetime(local.year, local.month, local.day, hh, mm, tzinfo=za[3])
        there = start.astimezone(zb[3])
        shift = (there.date() - start.date()).days
        day = "" if not shift else (T(" (lendemain)") if shift > 0 else T(" (veille)"))
        res.interpretation(rf"\text{{{hh}:{mm:02d} {za[0]} → {zb[0]}}}", f"{hh}:{mm:02d} {za[0]} → {zb[0]}")
        res.add(T("Heure à %(v)s", v=zb[0]), _txt(f"{there:%H:%M}{day}"), primary=True)
        res.add(T("Fuseaux"), [_txt(f"{za[0]}{colon()}{_offset_txt(start)}", caption=za[2]), _txt(f"{zb[0]}{colon()}{_offset_txt(there)}", caption=zb[2])])
        res.add(T("Remarque"), note(T("Calcul pour la date d'aujourd'hui (heure d'été comprise).")))
        return True
    target = (m or zone_q).group(1)
    z = _city_zone(target)
    if not z:
        return False
    name, country, zname, tz, guessed = z
    res.volatile = True
    local = now.astimezone(tz)
    res.interpretation(rf"\text{{{name}, {country}}}", f"{name}, {country}")
    dst = bool(local.dst())
    zone_items = [_txt(zname, caption=T("fuseau IANA")), _txt(_offset_txt(local) + (f" ({T('heure d’été')})" if dst else ""))]
    if m:
        res.add(T("Heure locale"), _txt(f"{local:%H:%M}" + f" — {_date_long(local.date())}"), primary=True)
        res.add(T("Fuseau horaire"), zone_items)
    else:
        res.add(T("Fuseau horaire"), zone_items, primary=True)
        res.add(T("Heure locale"), _txt(f"{local:%H:%M}" + f" — {_date_long(local.date())}"))
    paris = now.astimezone(_city_zone("Paris")[3]) if pick("fr", "en") == "fr" else now
    diff = ((local.utcoffset() - paris.utcoffset()).total_seconds() / 3600)
    ref = pick("Paris", "UTC")
    if diff:
        h = f"{abs(diff):g} h" if diff == int(diff) else f"{int(abs(diff))} h {int(round(abs(diff) % 1 * 60)):02d}"
        res.add(T("Écart"), note(T("%(h)s d'avance sur %(r)s", h=h, r=ref) if diff > 0 else T("%(h)s de retard sur %(r)s", h=h, r=ref)))
    if guessed:
        res.add(T("Remarque"), note(T("Fuseau déduit de la position de la ville (pays à plusieurs fuseaux).")))
    return True


# ================================================================== entry point

_CUE = re.compile(r"ouvr[eé]s|ouvrables|business\s+days|working\s+days|work\s+days|f[eé]ri[eé]s|holidays|julien|julian|h[eé]breu|"
                  r"hebrew|jewish|juif|musulman|islamic|hijri|h[eé]girien|r[eé]publicain|republican|revolutionary|r[eé]volutionnaire|"
                  r"chinois|chinese|calendrier|calendar|calendars|heure|time|fuseau|orthodox|cendres|ash\s+wed|mardi\s+gras|shrove|"
                  r"rameaux|palm\s+sun|vendredi\s+saint|good\s+fri|ascension|pentec|whitsun|avent|advent|ro[sc]h|yom|kipp|souc+ot|soukkot|"
                  r"sukkot|hanou|hanuk|chanuk|pourim|purim|pessa|pesach|p[aâ]que\s+juive|passover|chavouot|shavuot|ramadan|a[iï]d|eid|"
                  r"mawlid|mouloud|nouvel\s+an|new\s+year|zodia|horoscope|signe|messidor|thermidor|fructidor|vend[eé]miaire|brumaire|"
                  r"frimaire|niv[oô]se|pluvi[oô]se|vent[oô]se|germinal|flor[eé]al|prairial|nissan|nisan|tishr|tichri|kislev|tevet|"
                  r"chevat|shevat|adar|iyar|sivan|tamou?z|eloul|elul|hechvan|cheshvan|mouharram|muharram|safar|rabi|joumada|jumada|"
                  r"rajab|cha[a]?bane|sha'?ban|chaww?al|shaww?al|dhou|dhu|\d\s*(?:h|am|pm)\b", re.I)


def handle_calendars(q, res):
    if not _CUE.search(q):
        return False
    low = strip_accents(q.lower().strip().replace("’", "'")).rstrip("?").strip()
    low = re.sub(r"\s+", " ", low)
    for f in (_business_days_answer,):
        if f(low, q, res):
            return True
    for f in (_holidays_answer, _feast_answer, _chinese_answer, _reverse_answer, _conversion_answer):
        if f(low, res):
            return True
    return _clock_answer(low, q, res)
