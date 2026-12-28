"""Round 27 (part C): everyday sciences, dates and screens.

Some queries are rewritten into a phrasing another handler already answers (« décalage horaire Paris Tokyo » →
« décalage horaire entre Paris et Tokyo », « réaction de combustion du méthane » → « équilibrer CH4 + O2 -> CO2 + H2O »);
the others are answered here: decimal hours in hours and minutes, clock times around midnight and noon, Julian dates,
ISO weeks, month calendars, the age of the universe, the periodic table, molecular formulas, screen sizes, pixel counts
and densities, letter occurrences, English verb conjugation, and hints for clothing sizes and VO2max without data."""

from __future__ import annotations

import calendar
import datetime as dt
import math
import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import item, note

_NUM = r"(\d+(?:[.,]\d+)?)"


def _n(s):
    return float(s.replace(",", "."))


def _g(x, d=4):
    """``d`` significant digits, decimal comma in French."""
    s = f"{x:.{d}g}"
    if "e" in s:
        s = f"{x:.{d}f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") if pick("fr", "en") == "fr" else s


def _int(n):
    """2 073 600 (thin spaces in French), 2,073,600 in English."""
    return f"{n:,}".replace(",", "\u202f" if pick("fr", "en") == "fr" else ",")


def _tex_int(n):
    return f"{n:,}".replace(",", r"\," if pick("fr", "en") == "fr" else "{,}")


def _txt(text, caption=None):
    """A short line of text (plain: \\text{} would not take ≈, × or √)."""
    it = {"plain": text, "text": text}
    if caption:
        it["caption"] = caption
    return it


def _dispatch(q2, res):
    """Answer ``q2`` with the other handlers, in their usual order."""
    from .common import HANDLERS
    for h in HANDLERS:
        if h is handle_round27c:
            continue
        if h(q2, res):
            return True
    return False


# ================================================================== rewrites into phrasings already understood

_MONTHS = (r"janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre|january|february|"
           r"march|april|may|june|july|august|september|october|november|december")
_DATE = rf"\d{{1,2}}(?:er|re|st|nd|rd|th)?\s+(?:{_MONTHS})\s+\d{{3,4}}|(?:{_MONTHS})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{3,4}}"


def _rewrite(t, low, raw=None):
    """[(new query, extra note or None)], tried in order, or []."""
    m = re.fullmatch(rf"(?:le\s+)?({_DATE})", low)
    if m:                                                       # « 1er janvier 2027 »: the day card
        return [(pick("jour de la semaine du ", "day of the week of ") + m.group(1), None)]
    m = re.fullmatch(rf"(?:quel\s+)?jour\s+de\s+la\s+semaine\s+(?:de\s+ma\s+naissance|(?:o[uù]\s+)?je\s+suis\s+n[ée]e?)\s*,?\s*(?:le\s+|du\s+)?({_DATE})", low)
    if m:
        return [("jour de la semaine du " + m.group(1), None)]
    m = re.fullmatch(rf"(?:what\s+)?day\s+of\s+the\s+week\s+(?:of\s+my\s+birth|(?:was\s+)?i\s+was\s+born)\s*,?\s*(?:on\s+)?({_DATE})", low)
    if m:
        return [("day of the week of " + m.group(1), None)]
    m = re.fullmatch(rf"quel\s+[âa]ge\s+(?:a|aurait|a-t-(?:il|elle))\s+(?:une\s+personne|quelqu'un|un\s+enfant)\s+n[ée]e?\s+(?:le\s+)?({_DATE})", low)
    if m:
        return [("âge d'une personne née le " + m.group(1), None)]
    m = re.fullmatch(r"(?:la\s+)?semaine\s+(?:num[ée]ro|n°|no)\s+(?:du|de\s+la\s+date\s+du|de)\s+(.+)", low)
    if m:
        return [("numéro de semaine du " + m.group(1), None)]
    m = (re.fullmatch(r"(?:le\s+)?d[ée]calage\s+horaire\s+(?!entre\b)(.+)", low)
         or re.fullmatch(r"(?:the\s+)?time\s+difference\s+(?!between\b)(.+)", low))
    if m:
        words = re.sub(r"\s*(?:[-–/,]|\bet\b|\band\b|\bvs\.?)\s*", " ", m.group(1)).split()
        fr = low.startswith(("le ", "d"))
        return [((f"décalage horaire entre {' '.join(words[:k])} et {' '.join(words[k:])}" if fr else
                  f"time difference between {' '.join(words[:k])} and {' '.join(words[k:])}"), None) for k in range(1, len(words))]
    m = re.fullmatch(r"(?:la\s+)?(?:r[ée]action\s+de\s+|[ée]quation\s+(?:de\s+(?:la\s+)?)?)?combustion\s+(?:compl[eè]te\s+)?"
                     r"(?:du|de\s+l'|de\s+la|de|d')\s*(.+)", low) or \
        re.fullmatch(r"(?:the\s+)?(?:complete\s+)?combustion\s+(?:reaction\s+|equation\s+)?of\s+(?:the\s+)?(.+?)(?:\s+equation)?", low)
    if m:
        from .chemistry import _species
        sp_ = _species(t[m.start(1):m.end(1)]) or _species(m.group(1))
        if sp_:
            formula, counts = sp_
            if set(counts) <= {"C", "H", "O"} and "H" in counts and formula not in ("H2O", "H2O2"):
                products = "CO2 + H2O" if "C" in counts else "H2O"
                return [(f"équilibrer {formula} + O2 -> {products}",
                         T("Combustion complète dans le dioxygène : il se forme du dioxyde de carbone et de l'eau.") if "C" in counts
                         else T("Combustion du dihydrogène dans le dioxygène : il se forme de l'eau."))]
    m = re.fullmatch(r"(?:quel\s+est\s+le\s+|the\s+)?volume\s+(?:occup[ée]\s+par\s+|of\s+|de\s+)?(\d+(?:[.,]\d+)?)\s*(mol(?:es?)?)\s+"
                     r"(?:de\s+gaz(?:\s+parfait)?|d'un\s+gaz(?:\s+parfait)?|of\s+(?:an?\s+)?(?:ideal\s+)?gas)\s+(?:à|aux?|at|in)\s+"
                     r"(?:les\s+)?(?:tpn|cntp|stp|conditions\s+normales(?:\s+de\s+temp[ée]rature\s+et\s+de\s+pression)?|"
                     r"standard\s+(?:temperature\s+and\s+pressure|conditions))", low)
    if m:
        return [(pick(f"volume de {m.group(1)} mol de gaz parfait à 0 °C et 1 atm", f"volume of {m.group(1)} mol of ideal gas at 0 °C and 1 atm"),
                 T("Conditions normales (TPN) : 0 °C et 1 atm, d'où 22,414 L/mol. Les conditions standard de l'IUPAC (0 °C et "
                   "100 kPa) donnent 22,711 L/mol."))]
    m = re.fullmatch(r"vitesse\s+(?:moyenne\s+)?(?:en\s+(km\s*/\s*h|m\s*/\s*s|mph)\s+)?(?:pour|de|sur)\s+(.+?)\s+en\s+(.+?)(?:\s+en\s+(km\s*/\s*h|m\s*/\s*s|mph))?",
                     low)
    if m and (m.group(1) or m.group(4)) and re.fullmatch(r"\d+(?:[.,]\d+)?\s*(?:km|m|mi|miles?|kilom[eè]tres?|m[eè]tres?)", m.group(2)) \
            and re.search(r"\d", m.group(3)):                     # « vitesse en km/h pour 100 m en 10 s »: the unit asked first
        unit = (m.group(1) or m.group(4) or "").replace(" ", "")
        return [(f"vitesse moyenne {('en ' + unit + ' ') if unit else ''}{m.group(2)} en {m.group(3)}", None)]
    m = re.fullmatch(rf"(?:combien\s+de\s+)?litres?\s+d'eau\s+(?:à\s+boire\s+)?par\s+jour\s+(?:pour\s+)?{_NUM}\s*kg", low) or \
        re.fullmatch(rf"(?:how\s+many\s+)?(?:liters|litres)\s+of\s+water\s+(?:to\s+drink\s+)?(?:per|a)\s+day\s+(?:for\s+)?{_NUM}\s*kg", low)
    if m:
        return [(pick(f"besoin en eau {m.group(1)} kg", f"water intake {m.group(1)} kg"), None)]
    m = re.fullmatch(rf"(?:la\s+)?(?:surface|superficie|aire)\s+(?:d'une|de\s+la|de\s+ma)\s+(?:pi[eè]ce|chambre|salle|cuisine|terrasse|salon|garage)\s+"
                     rf"(?:de\s+)?{_NUM}\s*(m|cm)?\s*(?:x|×|par|sur)\s*{_NUM}\s*(m|cm)", low) or \
        re.fullmatch(rf"(?:the\s+)?(?:area|floor\s+area|surface)\s+of\s+an?\s+(?:room|bedroom|kitchen|garage)\s+{_NUM}\s*(m|ft)?\s*(?:x|×|by)\s*{_NUM}\s*(m|ft)", low)
    if m:
        u = m.group(4)
        return [(pick(f"aire d'un rectangle {m.group(1)} {m.group(2) or u} sur {m.group(3)} {u}",
                      f"area of a rectangle {m.group(1)} {m.group(2) or u} by {m.group(3)} {u}"), None)]
    raw = (raw or t).strip().rstrip("?").strip()          # the trailing dots of « ... --- ... » are Morse
    m = re.fullmatch(r"(?:traduire|d[ée]coder|decode|translate)\s+(.+?)\s+(?:du|from|en\s+partant\s+du)\s+morse", raw, re.I) or \
        re.fullmatch(r"(?:traduire|d[ée]coder|decode|translate)\s+(?:du\s+|from\s+)?morse\s+(.+)", raw, re.I)
    if m and re.fullmatch(r"[.\-·−_/ ]+", m.group(1)):
        return [("morse " + m.group(1), None)]
    m = re.fullmatch(r"(?:les\s+)?lettres\s+(?:de|du\s+mot|d')\s*(?:«\s*)?([a-zàâçéèêëîïôûùüÿœ'-]+)(?:\s*»)?", low) or \
        re.fullmatch(r"(?:the\s+)?letters\s+(?:of|in)\s+(?:the\s+word\s+)?([a-z'-]+)", low)
    if m:
        return [(pick(f"nombre de lettres de {m.group(1)}", f"number of letters in {m.group(1)}"), None)]
    return []


# ================================================================== hours and minutes, clock times

def _hours_minutes(low, res):
    m = re.fullmatch(rf"(?:convertir\s+|convert\s+)?{_NUM}\s*(h|heures?|hours?|hrs?|min(?:utes?)?)\s+(?:en|in|to|into)\s+"
                     r"(?:h(?:eures?)?|hours?)\s*(?:et\s+|and\s+|,\s*)?(?:min(?:utes?)?)(?:\s*(?:et\s+|and\s+|,\s*)?(?:s(?:econdes?)?|seconds?))?|"
                     rf"(?:convertir\s+|convert\s+)?{_NUM}\s*(h|heures?|hours?|hrs?|min(?:utes?)?)\s+(?:en|in|to|into)\s+h\s*:\s*min", low)
    if not m:
        return False
    v, u = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    x = _n(v)
    secs = round(x * (60 if u.startswith("m") else 3600))
    h, rest = divmod(secs, 3600)
    mi, s = divmod(rest, 60)
    shown = f"{h} h {mi:02d} min" + (f" {s:02d} s" if s else "")
    hhmm = f"{h}:{mi:02d}" + (f":{s:02d}" if s else "")
    unit = "h" if not u.startswith("m") else "min"
    res.interpretation(rf"\text{{{v.replace(',', '.')} {unit}}}", f"{v.replace(',', '.')} {unit}")
    res.add(T("Résultat"), [_txt(shown), _txt(hhmm, caption=T("format h:min"))], primary=True)
    if unit == "h":
        frac = x - int(x)
        res.add(T("Calcul"), _txt(f"{_g(frac, 6)} h × 60 = {_g(frac * 60, 6)} min"))
    res.add(T("En minutes"), _txt(f"{_g(secs / 60, 8)} min"))
    return True


def _clock_word(low, res):
    m = re.fullmatch(r"(minuit|midi|midnight|noon)\s*(moins|plus|minus|\+|-|−)\s*(\d{1,4})\s*(min(?:utes?)?|mn|h(?:eures?)?|hours?)"
                     r"(?:\s*(\d{1,2})\s*(?:min(?:utes?)?)?)?", low)
    if not m:
        return False
    base = 0 if m.group(1) in ("minuit", "midnight") else 12 * 60
    k = int(m.group(3))
    delta = k * 60 + int(m.group(5) or 0) if m.group(4).startswith("h") else k
    sign = -1 if m.group(2) in ("moins", "minus", "-", "−") else 1
    tot = base + sign * delta
    day, mins = divmod(tot, 24 * 60)
    hh, mm = divmod(mins, 60)
    shown = pick(f"{hh} h {mm:02d}", f"{hh:02d}:{mm:02d}")
    if pick("fr", "en") == "en":
        h12 = hh % 12 or 12
        shown12 = f"{h12}:{mm:02d} {'a.m.' if hh < 12 else 'p.m.'}"
    res.interpretation(rf"\text{{{m.group(0)}}}", m.group(0))
    items = [_txt(shown)]
    if pick("fr", "en") == "en":
        items.append(_txt(shown12, caption=T("format 12 h")))
    res.add(T("Heure"), items, primary=True)
    if day:
        res.add(T("Jour"), note(T("la veille") if day < 0 and day == -1 else T("le lendemain") if day == 1 else
                                T("%(n)s jours plus tôt", n=-day) if day < 0 else T("%(n)s jours plus tard", n=day)))
    if base == 0:
        res.add(T("Remarque"), note(T("Minuit = 0 h 00 ; minuit moins 20 minutes, c'est 23 h 40 la veille.")))
    return True


# ================================================================== Julian date, ISO week, month calendar

def _julian(t, low, res):
    m = re.fullmatch(r"(?:la\s+|the\s+)?(?:date\s+julienne|jour\s+julien|julian\s+(?:date|day(?:\s+number)?)|jd)\s+"
                     r"(?:du\s+|de\s+|d'|of\s+|for\s+|le\s+|on\s+|au\s+)?(.+?)(?:\s+(?:à|a|at)\s+(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(?:ut|utc|tu)?)?", low)
    if not m:
        return False
    from .dates import _parse_date, _date_long
    d = _parse_date(m.group(1), res)
    if d is None:
        return False
    hh, mm = int(m.group(2) or 0), int(m.group(3) or 0)
    if hh > 23 or mm > 59:
        raise ParseError(T("Heure invalide."))
    jd = d.toordinal() + 1721424.5 + (hh * 60 + mm) / 1440
    mjd = jd - 2400000.5
    when = _date_long(d) + (pick(f" à {hh} h {mm:02d} UT", f" at {hh:02d}:{mm:02d} UT") if m.group(2) else pick(" à 0 h UT", " at 0:00 UT"))
    res.interpretation(rf"\text{{{when}}}", when)
    jd_s = f"{jd:.6f}".rstrip("0").rstrip(".") if jd != int(jd) else f"{jd:.1f}"
    res.add(T("Jour julien"), [item(latex=rf"\mathrm{{JD}} = {jd_s}", text=f"JD = {jd_s}"),
                                item(latex=rf"\mathrm{{MJD}} = {f'{mjd:.6f}'.rstrip('0').rstrip('.')}", text=f"MJD = {f'{mjd:.6f}'.rstrip('0').rstrip('.')}",
                                     caption=T("jour julien modifié, MJD = JD − 2400000,5"))], primary=True)
    res.add(T("Quantième"), _txt(T("jour %(n)s de l'année", n=d.timetuple().tm_yday),
                                 caption=T("« date julienne » au sens courant (agroalimentaire, armée)")))
    notes = [note(T("Le jour julien compte les jours depuis le 1er janvier 4713 av. J.-C. (calendrier julien proleptique) à midi : "
                    "il commence à 12 h UT, d'où le ,5 à minuit."))]
    if d == dt.date(2000, 1, 1):
        notes.append(note(T("L'époque J2000.0 est le 1er janvier 2000 à 12 h TT : JD 2451545,0.")))
    res.add(T("Remarques"), notes)
    return True


def _iso_week(low, res):
    m = re.fullmatch(r"(?:la\s+)?semaine\s+(?:iso\s+)?(?:n°\s*|no\s+|num[ée]ro\s+)?(\d{1,2})\s*(?:(?:de\s+|en\s+|du\s+)?(?:l'ann[ée]e\s+)?(\d{4}))?|"
                     r"(?:the\s+)?(?:iso\s+)?week\s+(?:number\s+|no\.?\s+)?(\d{1,2})\s*(?:(?:of\s+|in\s+)?(\d{4}))?|"
                     r"(?:quelles?\s+dates?\s+(?:pour|est|correspond\s+[àa])\s+)la\s+semaine\s+(\d{1,2})\s+(?:de\s+|en\s+)?(\d{4})", low)
    if not m:
        return False
    g = [x for x in m.groups() if x is not None]
    w = int(g[0])
    if len(g) > 1:
        y = int(g[1])
    else:
        from .dates import _today
        y = _today().year
        res.volatile = True
    weeks = dt.date(y, 12, 28).isocalendar()[1]
    if not 1 <= w <= weeks:
        raise ParseError(T("L'année %(y)s compte %(n)s semaines ISO.", y=y, n=weeks))
    from .dates import _date_long
    mon, sun = dt.date.fromisocalendar(y, w, 1), dt.date.fromisocalendar(y, w, 7)
    res.interpretation(rf"\text{{{T('semaine ISO %(w)s de %(y)s', w=w, y=y)}}}", T("semaine ISO %(w)s de %(y)s", w=w, y=y))
    res.add(T("Dates"), [_txt(T("du %(a)s au %(b)s", a=_date_long(mon), b=_date_long(sun)))], primary=True)
    res.add(T("Année"), [_txt(T("%(y)s compte %(n)s semaines ISO", y=y, n=weeks))])
    res.add(T("Convention"), note(T("Norme ISO 8601 : les semaines commencent le lundi ; la semaine 1 est celle qui contient le "
                                    "premier jeudi de janvier (ou le 4 janvier).")))
    return True


def _month_calendar(low, res):
    from .dates import _month_index
    m = re.fullmatch(rf"(?:le\s+|the\s+)?(?:calendrier|calendar)\s+(?:du\s+mois\s+)?(?:de\s+|d'|du\s+|for\s+|of\s+)?({_MONTHS})\s*(\d{{4}})?", low) or \
        re.fullmatch(rf"({_MONTHS})\s*(\d{{4}})?\s+calendar", low)
    if not m:
        return False
    mo = _month_index(m.group(1))
    if m.group(2):
        y = int(m.group(2))
    else:
        from .dates import _today
        y = _today().year
        res.volatile = True
    if not 1583 <= y <= 9999:
        raise ParseError(T("Année hors du calendrier grégorien (1583 à 9999)."))
    fr = pick("fr", "en") == "fr"
    first = 0 if fr else 6                                       # lundi en France, Sunday in the US
    cal = calendar.Calendar(firstweekday=first)
    heads = (["L", "M", "M", "J", "V", "S", "D"] if fr else ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"])
    weeks = cal.monthdayscalendar(y, mo)
    rows = [" & ".join(rf"\textbf{{{h}}}" for h in heads)]
    for wk in weeks:
        rows.append(" & ".join(str(d) if d else "" for d in wk))
    name = (["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
             "décembre"][mo - 1] if fr else calendar.month_name[mo])
    title = f"{name} {y}"
    lines = ["  ".join(f"{h:>2}" for h in heads)] + ["  ".join(f"{d:>2}" if d else "  " for d in wk) for wk in weeks]
    grid = item(latex=r"\begin{array}{ccccccc}" + r" \\ ".join(rows) + r"\end{array}", text="\n".join(lines))
    res.interpretation(rf"\text{{{title}}}", title)
    res.add(T("Calendrier"), grid, primary=True)
    ndays = calendar.monthrange(y, mo)[1]
    from .dates import _DAYS_FR, _DAYS_EN
    wd = dt.date(y, mo, 1).weekday()
    info = [_txt(T("%(n)s jours", n=ndays)), _txt(T("commence un %(d)s", d=(_DAYS_FR if fr else _DAYS_EN)[wd])),
            _txt(T("semaines ISO %(a)s à %(b)s", a=dt.date(y, mo, 1).isocalendar()[1], b=dt.date(y, mo, ndays).isocalendar()[1]))]
    if mo == 2:
        info.append(note(T("%(y)s est une année bissextile.", y=y) if calendar.isleap(y) else T("%(y)s n'est pas bissextile.", y=y)))
    res.add(T("Informations"), info)
    return True


# ================================================================== science facts

def _universe_age(low, res):
    if not re.fullmatch(r"(?:quel\s+est\s+|what\s+is\s+)?(?:l'|the\s+)?(?:[âa]ge)\s+(?:de\s+l'|of\s+the\s+)univers(?:e)?|"
                        r"how\s+old\s+is\s+the\s+universe|quel\s+[âa]ge\s+a\s+l'univers", low):
        return False
    res.interpretation(rf"\text{{{T('âge de l’Univers')}}}", T("âge de l’Univers"))
    res.add(T("Valeur"), [item(latex=r"13{,}787 \pm 0{,}020 \times 10^{9}\ \text{" + T("ans") + "}" if pick("fr", "en") == "fr" else
                               r"13.787 \pm 0.020 \times 10^{9}\ \text{years}",
                               text=pick("13,787 ± 0,020 milliards d'années", "13.787 ± 0.020 billion years")),
                          _txt(pick("≈ 4,35 × 10¹⁷ s", "≈ 4.35 × 10¹⁷ s"))], primary=True)
    res.add(T("Source"), note(T("Mission Planck, résultats 2018 (modèle ΛCDM, avec les données BAO) : temps écoulé depuis le Big Bang.")))
    res.add(T("Comparaisons"), [_txt(T("Système solaire : 4,568 milliards d'années")), _txt(T("Terre : environ 4,54 milliards d'années"))])
    return True


_SYMBOLS = ("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo "
            "Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl "
            "Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og").split()


def _periodic_layout():
    """7 rows of 18 cells, then the lanthanide and actinide rows (15 cells)."""
    grid = [[""] * 18 for _ in range(7)]
    f_rows = [[], []]
    starts = [(1, 1), (3, 2), (11, 3), (19, 4), (37, 5), (55, 6), (87, 7)]
    for z, sym in enumerate(_SYMBOLS, 1):
        period = max(p for s, p in starts if s <= z)
        if period == 1:
            col = 0 if z == 1 else 17
        elif period in (2, 3):
            k = z - starts[period - 1][0]
            col = k if k < 2 else k + 10
        elif period in (4, 5):
            col = z - starts[period - 1][0]
        else:
            k = z - starts[period - 1][0]
            if k < 2:
                col = k
            elif k <= 16:                                         # La-Lu, Ac-Lr
                f_rows[period - 6].append(sym)
                col = 2 if k == 2 else None
            else:
                col = k - 14
            if col == 2:
                grid[period - 1][2] = "*" if period == 6 else "**"
                continue
            if col is None:
                continue
        grid[period - 1][col] = sym
    return grid, f_rows


def _periodic_table(low, res):
    if not re.fullmatch(r"(?:le\s+|la\s+)?(?:tableau|classification)\s+p[ée]riodique(?:\s+des\s+[ée]l[ée]ments)?(?:\s+de\s+mendele[iï]ev)?|"
                        r"(?:the\s+)?periodic\s+table(?:\s+of\s+(?:the\s+)?elements)?|(?:le\s+)?tableau\s+de\s+mendele[iï]ev", low):
        return False
    grid, f_rows = _periodic_layout()

    def cell(s):
        return "" if not s else (r"{}^{*}" if s == "*" else r"{}^{**}" if s == "**" else rf"\mathrm{{{s}}}")

    head = " & ".join(rf"\scriptstyle {k}" for k in range(1, 19))
    body = [head] + [" & ".join(cell(s) for s in row) for row in grid]
    body.append(r"\\ " + " & ".join([""] * 2 + [r"{}^{*}"] + [cell(s) for s in f_rows[0]]))
    body.append(" & ".join([""] * 2 + [r"{}^{**}"] + [cell(s) for s in f_rows[1]]))
    latex = r"\begin{array}{" + "c" * 18 + "}" + r" \\ ".join(body) + r"\end{array}"
    text = "\n".join(" ".join(f"{s:<2}" if s else "  " for s in row).rstrip() for row in grid)
    text += "\n* " + " ".join(f_rows[0]) + "\n** " + " ".join(f_rows[1])
    it = item(latex=latex, text=text)
    it["narrow"] = r"\scriptsize" + latex
    it["lang"] = "und"                                      # element symbols (La, As, In…), in no language
    res.interpretation(rf"\text{{{T('tableau périodique des éléments')}}}", T("tableau périodique des éléments"))
    res.add(T("Tableau périodique"), it, primary=True)
    res.add(T("Lecture"), [note(T("118 éléments en 7 périodes (lignes) et 18 groupes (colonnes) ; * lanthanides (Z = 57 à 71), "
                                  "** actinides (Z = 89 à 103).")),
                           note(T("Exemple : « fiche du fer », « électronégativité du chlore », « isotopes de l'uranium »."))])
    return True


def _formula(t, low, res):
    m = re.fullmatch(r"(?:quelle\s+est\s+)?(?:la\s+)?formule\s+(?:brute\s+|chimique\s+|mol[ée]culaire\s+|semi-d[ée]velopp[ée]e\s+)?"
                     r"(?:de\s+l'|du\s+|de\s+la\s+|des\s+|de\s+|d')\s*(.+)|"
                     r"(?:what\s+is\s+)?(?:the\s+)?(?:chemical\s+|molecular\s+|empirical\s+)?formula\s+(?:of|for)\s+(?:the\s+)?(.+)", low)
    if not m:
        return False
    from .. import chemistry as chem
    name = (m.group(1) or m.group(2)).strip()
    formula = chem.NAMES.get(name)
    if not formula:
        from .chemistry import _EXTRA_SPECIES
        formula = _EXTRA_SPECIES.get(name)
    if not formula:
        return False
    counts = chem.parse_formula(formula)
    hill = sorted(counts, key=lambda e: (e != "C", e != "H" if "C" in counts else False, e))
    if "C" not in counts and re.fullmatch(r"[A-Za-z0-9]+", formula):          # NaCl, H2SO4: as usually written, not ClNa
        hill = list(dict.fromkeys(re.findall(r"[A-Z][a-z]?", formula)))
    brute = "".join(e + (str(counts[e]) if counts[e] > 1 else "") for e in hill)
    brute_tex = r"\mathrm{" + "".join(e + (f"_{{{counts[e]}}}" if counts[e] > 1 else "") for e in hill) + "}"
    res.interpretation(rf"\text{{{name}}}", name)
    res.add(T("Formule brute"), item(latex=brute_tex, text=brute), primary=True)
    if formula != brute:
        res.add(T("Formule semi-développée"), item(latex=chem.formula_latex(formula), text=formula))
    M = chem.molar_mass(counts)
    res.add(T("Masse molaire"), item(latex=rf"M \approx {M:.3f}\ \text{{g/mol}}", text=f"M ≈ {M:.3f} g/mol"))
    res.add(T("Composition"), [_txt(T("%(n)s atomes : ", n=sum(counts.values())) + ", ".join(f"{counts[e]} {e}" for e in hill))])
    return True


# ================================================================== screens and pixels

_RATIO = r"(\d{1,2}(?:[.,]\d+)?)\s*[/:]\s*(\d{1,2})(?!\d)"
_DIAG = r"(\d{1,3}(?:[.,]\d+)?)\s*(?:pouces?|po\b|inch(?:es)?|in\b|\"|″|'')"
_RES = r"(\d{3,5})\s*[x×*]\s*(\d{3,5})"
_RES_NAMES = {(1280, 720): "HD (720p)", (1366, 768): "HD (WXGA)", (1920, 1080): "Full HD (1080p)", (2560, 1440): "QHD (1440p)",
              (3840, 2160): "4K UHD (2160p)", (7680, 4320): "8K UHD", (4096, 2160): "4K DCI", (1024, 768): "XGA",
              (800, 600): "SVGA", (640, 480): "VGA", (2560, 1080): "UW-FHD", (3440, 1440): "UW-QHD"}


def _screen(t, low, res):
    if not re.search(r"[ée]cran|screen|t[ée]l[ée](?:viseur)?\b|\btv\b|moniteur|monitor|diagonale|diagonal|pixels?|r[ée]solution|"
                     r"\bppp\b|\bppi\b|\bdpi\b|densit[ée]", low):
        return False
    md = re.search(_DIAG, low)
    mres = re.search(_RES, low)
    mr = re.search(_RATIO, low) if not mres else None
    if mres and md and re.search(r"\bppp\b|\bppi\b|\bdpi\b|densit[ée]|pixels?\s+par\s+pouce|pixels?\s+per\s+inch|finesse", low):
        return _ppi(md, mres, res)
    if mres and not md and re.search(r"nombre\s+de\s+pixels|number\s+of\s+pixels|combien\s+de\s+pixels|how\s+many\s+pixels|"
                                     r"pixels?\s+(?:au\s+)?total|total\s+pixels|m[ée]gapixels?|r[ée]solution", low):
        return _pixels(mres, res)
    if md and not mres and re.search(r"[ée]cran|screen|t[ée]l[ée]|\btv\b|moniteur|monitor|diagonale|diagonal", low):
        return _screen_size(md, mr, low, res)
    return False


def _pixels(mres, res):
    w, h = int(mres.group(1)), int(mres.group(2))
    n = w * h
    g = math.gcd(w, h)
    res.interpretation(rf"{w} \times {h}\ \text{{pixels}}", f"{w} × {h} pixels")
    res.add(T("Nombre de pixels"), [item(latex=rf"{w} \times {h} = {_tex_int(n)}", text=f"{w} × {h} = {_int(n)}"),
                                    _txt(f"≈ {_g(n / 1e6, 3)} " + T("mégapixels"))], primary=True)
    ratio = f"{w // g}:{h // g}"
    if (w // g, h // g) == (64, 27):
        ratio += pick(" (≈ 21:9)", " (≈ 21:9)")
    info = [_txt(T("format %(r)s", r=ratio))]
    name = _RES_NAMES.get((max(w, h), min(w, h)))
    if name:
        info.append(_txt(name))
    res.add(T("Format"), info)
    return True


def _ppi(md, mres, res):
    d = _n(md.group(1))
    w, h = int(mres.group(1)), int(mres.group(2))
    if d <= 0:
        raise ParseError(T("La diagonale doit être positive."))
    diag_px = math.hypot(w, h)
    ppi = diag_px / d
    res.interpretation(rf"\text{{{_g(d)} {pick('pouces', 'in')}}},\ {w} \times {h}", f"{_g(d)} {pick('pouces', 'in')}, {w} × {h}")
    res.add(T("Densité de pixels"), [item(latex=rf"\frac{{\sqrt{{{w}^2 + {h}^2}}}}{{{_g(d)}}} \approx {_g(ppi)}\ \text{{{pick('ppp', 'ppi')}}}",
                                          text=f"√({w}² + {h}²) / {_g(d)} ≈ {_g(ppi)} {pick('ppp', 'ppi')}"),
                                     _txt(f"≈ {_g(ppi / 2.54)} " + T("pixels par cm"))], primary=True)
    pitch = 25.4 / ppi
    wi, hi = d * w / diag_px, d * h / diag_px
    res.add(T("Écran"), [_txt(T("pas de pixel ≈ %(p)s mm", p=_g(pitch, 3))),
                         _txt(T("dalle ≈ %(a)s × %(b)s cm", a=_g(wi * 2.54, 3), b=_g(hi * 2.54, 3)))])
    res.add(T("Remarque"), note(T("ppp = pixels par pouce (ppi) ; au-delà d'environ 300 ppp à 30 cm, l'œil ne distingue plus les pixels.")))
    return True


def _screen_size(md, mr, low, res):
    d = _n(md.group(1))
    if mr:
        a, b = _n(mr.group(1)), _n(mr.group(2))
        assumed = False
    else:
        a, b, assumed = 16.0, 9.0, True
    if a < b:
        a, b = b, a
    k = d / math.hypot(a, b)
    wi, hi = a * k, b * k
    ask_w = re.search(r"\blargeur\b|\bwidth\b|\bwide\b", low)
    ask_h = re.search(r"\bhauteur\b|\bheight\b|\btall\b", low)
    unit = pick("pouces", "in")
    res.interpretation(rf"\text{{{_g(d)} {unit}, {_g(a)}:{_g(b)}}}", f"{_g(d)} {unit}, {_g(a)}:{_g(b)}")
    wit = _txt(T("largeur : %(c)s cm (%(i)s %(u)s)", c=_g(wi * 2.54, 4), i=_g(wi, 4), u=unit))
    hit = _txt(T("hauteur : %(c)s cm (%(i)s %(u)s)", c=_g(hi * 2.54, 4), i=_g(hi, 4), u=unit))
    res.add(T("Dimensions de l'image"), [hit, wit] if ask_h and not ask_w else [wit, hit], primary=True)
    res.add(T("Diagonale"), [_txt(f"{_g(d)} {unit} = {_g(d * 2.54, 4)} cm"),
                             _txt(T("surface : %(s)s dm²", s=_g(wi * hi * 2.54 ** 2 / 100, 4)))])
    res.add(T("Calcul"), item(latex=rf"L = d\,\frac{{{_g(a)}}}{{\sqrt{{{_g(a)}^2 + {_g(b)}^2}}}},\quad H = d\,\frac{{{_g(b)}}}{{\sqrt{{{_g(a)}^2 + {_g(b)}^2}}}}",
                              text=f"L = d × {_g(a)} / √({_g(a)}² + {_g(b)}²), H = d × {_g(b)} / √({_g(a)}² + {_g(b)}²)"))
    notes = [note(T("Dimensions de la zone d'affichage, sans le cadre ; 1 pouce = 2,54 cm."))]
    if assumed:
        notes.insert(0, note(T("Format 16:9 supposé ; précisez « 4/3 » ou « 21/9 » pour un autre format.")))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== text: letter occurrences

def _occurrences(t, low, res):
    m = (re.fullmatch(r"(?:compter\s+)?(?:le\s+nombre\s+d'|les\s+)?occurrences?\s+(?:de\s+la\s+lettre\s+|du\s+caract[eè]re\s+|de\s+|d')\s*"
                      r"[«\"]?\s*(\S+?)\s*[»\"]?\s+dans\s+(?:le\s+mot\s+|la\s+phrase\s+)?[«\"]?\s*(.+?)\s*[»\"]?", low)
         or re.fullmatch(r"combien\s+(?:de\s+fois\s+(?:la\s+lettre\s+)?|de\s+)[«\"]?\s*(\S+?)\s*[»\"]?\s+(?:y\s+a-t-il\s+)?dans\s+"
                         r"(?:le\s+mot\s+)?[«\"]?\s*(.+?)\s*[»\"]?", low)
         or re.fullmatch(r"count\s+(?:the\s+)?(?:occurrences?\s+of\s+(?:the\s+letter\s+)?|letter\s+)[\"']?(\S+?)[\"']?\s+in\s+(?:the\s+word\s+)?[\"']?(.+?)[\"']?", low)
         or re.fullmatch(r"how\s+many\s+(?:times\s+(?:does\s+)?(?:the\s+letter\s+)?)?[\"']?(\S+?)[\"']?s?\s+(?:are\s+there\s+|appear\s+)?in\s+(?:the\s+word\s+)?[\"']?(.+?)[\"']?", low))
    if not m:
        return False
    needle, hay = m.group(1), m.group(2)
    if len(needle) > 12 or not hay or len(hay) > 500:
        return False
    if len(needle) > 1 and not re.match(r"(?:compter|count|occurr|.*occurrence)", low) or re.search(r"\d", hay) and len(needle) > 1:
        return False                                    # « combien de km/h dans 60 mph »: not a text question
    fold = strip_accents
    n = fold(hay).count(fold(needle)) if len(needle) == 1 else _overlapping(fold(hay), fold(needle))
    pos = [i + 1 for i in range(len(hay)) if fold(hay[i:i + len(needle)]) == fold(needle)]
    res.interpretation(rf"\text{{{T('occurrences de « %(a)s » dans « %(b)s »', a=needle, b=hay)}}}",
                       T("occurrences de « %(a)s » dans « %(b)s »", a=needle, b=hay))
    res.add(T("Nombre d'occurrences"), _txt(str(n)), primary=True)
    if pos:
        res.add(T("Positions"), _txt(", ".join(map(str, pos)), caption=T("rang de chaque occurrence (1 = premier caractère)")))
    if fold(hay) != hay or fold(needle) != needle:
        res.add(T("Remarque"), note(T("Lettres accentuées comptées avec leur lettre de base (é compte comme e).")))
    return True


def _overlapping(hay, needle):
    return sum(1 for i in range(len(hay) - len(needle) + 1) if hay[i:i + len(needle)] == needle)


# ================================================================== English verbs

_EN_IRREG = {
    "be": ("was/were", "been"), "have": ("had", "had"), "do": ("did", "done"), "go": ("went", "gone"), "say": ("said", "said"),
    "get": ("got", "got/gotten"), "make": ("made", "made"), "know": ("knew", "known"), "think": ("thought", "thought"),
    "take": ("took", "taken"), "see": ("saw", "seen"), "come": ("came", "come"), "give": ("gave", "given"), "find": ("found", "found"),
    "tell": ("told", "told"), "become": ("became", "become"), "leave": ("left", "left"), "feel": ("felt", "felt"),
    "bring": ("brought", "brought"), "begin": ("began", "begun"), "keep": ("kept", "kept"), "hold": ("held", "held"),
    "write": ("wrote", "written"), "stand": ("stood", "stood"), "hear": ("heard", "heard"), "let": ("let", "let"),
    "mean": ("meant", "meant"), "set": ("set", "set"), "meet": ("met", "met"), "run": ("ran", "run"), "pay": ("paid", "paid"),
    "sit": ("sat", "sat"), "speak": ("spoke", "spoken"), "lead": ("led", "led"), "read": ("read", "read"), "grow": ("grew", "grown"),
    "lose": ("lost", "lost"), "fall": ("fell", "fallen"), "send": ("sent", "sent"), "build": ("built", "built"),
    "understand": ("understood", "understood"), "draw": ("drew", "drawn"), "break": ("broke", "broken"), "spend": ("spent", "spent"),
    "cut": ("cut", "cut"), "rise": ("rose", "risen"), "drive": ("drove", "driven"), "buy": ("bought", "bought"), "wear": ("wore", "worn"),
    "choose": ("chose", "chosen"), "eat": ("ate", "eaten"), "drink": ("drank", "drunk"), "sing": ("sang", "sung"), "swim": ("swam", "swum"),
    "fly": ("flew", "flown"), "forget": ("forgot", "forgotten"), "sleep": ("slept", "slept"), "teach": ("taught", "taught"),
    "catch": ("caught", "caught"), "fight": ("fought", "fought"), "throw": ("threw", "thrown"), "win": ("won", "won"),
    "sell": ("sold", "sold"), "put": ("put", "put"), "hit": ("hit", "hit"), "shut": ("shut", "shut"), "hurt": ("hurt", "hurt"),
    "cost": ("cost", "cost"), "ride": ("rode", "ridden"), "ring": ("rang", "rung"), "shake": ("shook", "shaken"), "steal": ("stole", "stolen"),
    "wake": ("woke", "woken"), "sink": ("sank", "sunk"), "hide": ("hid", "hidden"), "bite": ("bit", "bitten"), "blow": ("blew", "blown"),
    "freeze": ("froze", "frozen"), "forgive": ("forgave", "forgiven"), "feed": ("fed", "fed"), "deal": ("dealt", "dealt"),
    "dig": ("dug", "dug"), "hang": ("hung", "hung"), "shoot": ("shot", "shot"), "seek": ("sought", "sought"), "bend": ("bent", "bent"),
    "lend": ("lent", "lent"), "light": ("lit", "lit"), "lie": ("lay", "lain"), "show": ("showed", "shown"), "sweep": ("swept", "swept"),
    "swing": ("swung", "swung"), "tear": ("tore", "torn"), "wind": ("wound", "wound"), "bear": ("bore", "borne"), "beat": ("beat", "beaten"),
    "bet": ("bet", "bet"), "bleed": ("bled", "bled"), "breed": ("bred", "bred"), "burst": ("burst", "burst"), "cast": ("cast", "cast"),
    "cling": ("clung", "clung"), "creep": ("crept", "crept"), "flee": ("fled", "fled"), "fling": ("flung", "flung"),
    "forbid": ("forbade", "forbidden"), "grind": ("ground", "ground"), "kneel": ("knelt", "knelt"), "lay": ("laid", "laid"),
    "quit": ("quit", "quit"), "shine": ("shone", "shone"), "shrink": ("shrank", "shrunk"), "slide": ("slid", "slid"),
    "spin": ("spun", "spun"), "split": ("split", "split"), "spread": ("spread", "spread"), "spring": ("sprang", "sprung"),
    "stick": ("stuck", "stuck"), "sting": ("stung", "stung"), "strike": ("struck", "struck"), "swear": ("swore", "sworn"),
    "weep": ("wept", "wept"), "withdraw": ("withdrew", "withdrawn"), "arise": ("arose", "arisen"), "awake": ("awoke", "awoken"),
    "undertake": ("undertook", "undertaken"), "overcome": ("overcame", "overcome"), "mistake": ("mistook", "mistaken"),
}
_EN_DOUBLE = {"begin", "forget", "admit", "prefer", "refer", "occur", "permit", "regret", "commit", "control", "patrol", "submit",
              "omit", "equip", "upset", "transfer", "deter", "compel", "expel", "propel", "rebel", "acquit", "abhor"}


def _en_double(v):
    """run -> runn(ing), stop -> stopp(ed): one-syllable consonant-vowel-consonant verbs and a list of stressed endings."""
    if v in _EN_DOUBLE:
        return True
    return bool(re.fullmatch(r"[^aeiou]*[aeiou][bcdfglmnprstvz]", v)) and not re.search(r"(?:qu|[aeiou]{2})[a-z]$", v)


def _en_ing(v):
    if v == "be":
        return "being"
    if v.endswith("ie"):
        return v[:-2] + "ying"
    if v.endswith("e") and not v.endswith(("ee", "ye", "oe")) and len(v) > 2:
        return v[:-1] + "ing"
    return (v + v[-1] if _en_double(v) else v) + "ing"


def _en_third(v):
    special = {"be": "is", "have": "has", "do": "does", "go": "goes"}
    if v in special:
        return special[v]
    if re.search(r"(?:s|x|z|ch|sh|o)$", v):
        return v + "es"
    if re.search(r"[^aeiou]y$", v):
        return v[:-1] + "ies"
    return v + "s"


def _en_regular_past(v):
    if v.endswith("e"):
        return v + "d"
    if re.search(r"[^aeiou]y$", v):
        return v[:-1] + "ied"
    return (v + v[-1] if _en_double(v) else v) + "ed"


def _english_verb(low, res):
    m = re.fullmatch(r"(?:conjugate|conjugation\s+of|conjugating)\s+(?:the\s+(?:english\s+)?verb\s+)?(to\s+)?([a-z]+)(?:\s+in\s+english)?|"
                     r"(?:english\s+)?(?:verb\s+)?(?:forms|principal\s+parts|past\s+tense|past\s+participle)\s+of\s+(?:the\s+verb\s+)?(to\s+)?([a-z]+)", low)
    if not m:
        return False
    to = m.group(1) or m.group(3)
    v = m.group(2) or m.group(4)
    if not to and not low.endswith("in english"):
        from .language import _conjugate
        if _conjugate(v) or v not in _EN_IRREG:
            return False                                 # « conjugate finir »: the French verb
    if pick("fr", "en") == "fr" and not to:
        return False
    irr = v in _EN_IRREG
    past, pp = _EN_IRREG[v] if irr else (_en_regular_past(v), _en_regular_past(v))
    ing, third = _en_ing(v), _en_third(v)
    res.interpretation(rf"\text{{to {v}}}", f"to {v}" + pick(" (verbe anglais)", " (English verb)"))
    res.add(T("Formes principales"), [_txt(v, caption=T("base verbale")), _txt(past, caption=T("prétérit")),
                                      _txt(pp, caption=T("participe passé")), _txt(ing, caption=T("participe présent"))], primary=True)
    subj = ["I", "you", "he/she/it", "we", "you", "they"]
    if v == "be":
        pres = ["am", "are", "is", "are", "are", "are"]
        pret = ["was", "were", "was", "were", "were", "were"]
    else:
        pres = [third if i == 2 else ("have" if v == "have" else v) for i in range(6)]
        pret = [past] * 6
    pp1 = pp.split("/")[0]
    res.add(T("Présent simple"), [_txt(f"{s} {f}") for s, f in zip(subj, pres)])
    res.add(T("Prétérit"), [_txt(f"{s} {f}") for s, f in zip(subj, pret)])
    res.add(T("Autres temps"), [_txt(f"I will {v}", caption=T("futur")), _txt(f"I have {pp1}, he has {pp1}", caption=T("present perfect")),
                                _txt(f"I am {ing}, he is {ing}", caption=T("présent continu"))])
    res.add(T("Verbe"), [_txt(T("irrégulier") if irr else T("régulier (-ed)"))])
    return True


# ================================================================== hints: no data given

def _hints(low, res):
    if re.fullmatch(r"(?:ma\s+|la\s+|quelle\s+)?taille\s+(?:de\s+)?(?:pantalons?|jeans?|v[eê]tements?)(?:\s+(?:homme|femme))?|"
                    r"(?:my\s+|what\s+)?(?:pants|trousers|jeans|clothing)\s+size", low):
        raise ParseError(T("Les tailles de pantalon ne sont pas tabulées (le W d'un jean ≈ tour de taille en pouces). Pour les "
                           "vêtements femme ou les vestes homme, donnez une taille : « taille 40 fr en us », « taille 50 homme en us »."))
    if re.fullmatch(r"(?:ma\s+|mon\s+|la\s+|le\s+|my\s+|the\s+)?vo2\s*-?\s*max", low):
        raise ParseError(T("La VO2max s'estime à partir d'un test : par ex. « test de Cooper 2800 m » (distance courue en "
                           "12 min) ou « VO2max VMA 16 km/h »."))
    return False


# ================================================================== entry point

def handle_round27c(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    rewrites = _rewrite(t, low, q)
    for q2, extra in rewrites:
        try:
            if _dispatch(q2, res):
                if extra:
                    res.add(T("Remarque"), note(extra))
                return True
        except ParseError:
            if len(rewrites) == 1:
                raise
            res.pods.clear()
    for fn in (_hours_minutes, _clock_word, _iso_week, _month_calendar, _universe_age, _periodic_table, _hints):
        if fn(low, res):
            return True
    for fn in (_julian, _formula, _screen, _occurrences):
        if fn(t, low, res):
            return True
    return _english_verb(low, res)
