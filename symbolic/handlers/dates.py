"""Dates: days between dates, weekdays, adding durations, Easter, Fridays the 13th."""

from __future__ import annotations

import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import colon, _count, item, note, num_str


# ================================================================== dates

_MONTHS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
              "novembre", "décembre"]
_MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
              "november", "december"]
_DAYS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_DAYS_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTH_RE = "|".join(sorted({*_MONTHS_FR, *(strip_accents(m) for m in _MONTHS_FR), *_MONTHS_EN,
                             *(m[:3] for m in _MONTHS_EN), "sept"}, key=len, reverse=True))


def _today():
    import datetime as dt
    return dt.date.today()


def _date_long(d):
    if pick("fr", "en") == "fr":
        day = "1er" if d.day == 1 else str(d.day)
        return f"{_DAYS_FR[d.weekday()]} {day} {_MONTHS_FR[d.month - 1]} {d.year}"
    return f"{_DAYS_EN[d.weekday()]}, {_MONTHS_EN[d.month - 1].capitalize()} {d.day}, {d.year}"


def _month_index(word):
    w = strip_accents(word.lower())
    for names in (_MONTHS_FR, _MONTHS_EN):
        for k, n in enumerate(names):
            n = strip_accents(n)
            if w == n or (len(w) >= 3 and n.startswith(w)):
                return k + 1
    return None


def _parse_date(text, res, future=False):
    """'14 juillet 1789', 'July 14, 1789', '1789-07-14', '14/07/1789', "aujourd'hui", 'Noël'… -> date or None."""
    import datetime as dt
    t = strip_accents(text.lower().strip()).rstrip("?").strip()
    t = re.sub(r"^(?:le|la|the|du|au|on)\s+", "", t)
    t = re.sub(r"^(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|monday|tuesday|wednesday|thursday|friday|"
               r"saturday|sunday),?\s+", "", t)
    rel = {"aujourd'hui": 0, "aujourd’hui": 0, "today": 0, "maintenant": 0, "now": 0, "demain": 1, "tomorrow": 1,
           "hier": -1, "yesterday": -1, "apres-demain": 2, "avant-hier": -2}
    if t in rel:
        res.volatile = True
        return _today() + dt.timedelta(days=rel[t])
    named = {"noel": (12, 25), "christmas": (12, 25), "jour de l'an": (1, 1), "nouvel an": (1, 1),
             "new year": (1, 1), "new year's day": (1, 1), "14 juillet": (7, 14), "halloween": (10, 31),
             "saint-valentin": (2, 14), "la saint-valentin": (2, 14), "valentine's day": (2, 14)}
    year = None
    my = re.match(r"^(.+?)\s+(\d{3,4})$", t)
    if my and my.group(1) in named:
        t, year = my.group(1), int(my.group(2))
    if t in named:
        mo, da = named[t]
        res.volatile = res.volatile or year is None
        today = _today()
        y = year or today.year
        d = dt.date(y, mo, da)
        if year is None and future and d < today:
            d = dt.date(y + 1, mo, da)
        return d
    try:
        m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
        if m:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", t)
        if m:
            a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if a > 12 or (pick("fr", "en") == "fr" and b <= 12):
                return dt.date(y, b, a)
            return dt.date(y, a, b)
        m = re.fullmatch(rf"(\d{{1,2}})(?:er|re|st|nd|rd|th)?\s+(?:de\s+|of\s+)?({_MONTH_RE})\.?,?(?:\s+(\d{{1,4}}))?", t)
        if m:
            da, mo, y = int(m.group(1)), _month_index(m.group(2)), m.group(3)
        else:
            m = re.fullmatch(rf"({_MONTH_RE})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?(?:\s+(\d{{1,4}}))?", t)
            if not m:
                return None
            mo, da, y = _month_index(m.group(1)), int(m.group(2)), m.group(3)
        if y is None:
            res.volatile = True
            today = _today()
            d = dt.date(today.year, mo, da)
            if future and d < today:
                d = dt.date(today.year + 1, mo, da)
            return d
        return dt.date(int(y), mo, da)
    except ValueError:
        raise ParseError(T("Date invalide : « %(d)s ».", d=text.strip()))


_SPAN_UNITS = {"jour": "days", "jours": "days", "day": "days", "days": "days", "semaine": "weeks", "semaines": "weeks",
               "week": "weeks", "weeks": "weeks", "mois": "months", "month": "months", "months": "months",
               "an": "years", "ans": "years", "annee": "years", "annees": "years", "year": "years", "years": "years"}


def _shift(d, n, unit):
    import calendar
    import datetime as dt
    if unit == "days":
        return d + dt.timedelta(days=n)
    if unit == "weeks":
        return d + dt.timedelta(weeks=n)
    months = n if unit == "months" else 12 * n
    y, mth = divmod(d.month - 1 + months, 12)
    y += d.year
    return dt.date(y, mth + 1, min(d.day, calendar.monthrange(y, mth + 1)[1]))


def _date_items(d, res):
    import calendar
    today = _today()
    out = [item(latex=rf"\text{{{T('jour de l’année')}}}\colon\; {d.timetuple().tm_yday}",
                text=f"{T('jour de l’année')}{colon()}{d.timetuple().tm_yday}"),
           item(latex=rf"\text{{{T('semaine ISO')}}}\colon\; {d.isocalendar()[1]}",
                text=f"{T('semaine ISO')}{colon()}{d.isocalendar()[1]}")]
    if calendar.isleap(d.year):
        out.append(note(T("%(y)s est une année bissextile.", y=d.year)))
    res.volatile = True
    delta = (d - today).days
    if delta:
        out.append(note(T("dans %(n)s jours", n=delta) if delta > 0 else T("il y a %(n)s jours", n=-delta)))
    return out


def handle_dates(q, res):
    low = strip_accents(q.lower().strip()).rstrip("?").strip()
    num = r"(\d+|un|une|a|one|deux|two|trois|three|dix|ten|cent|hundred)"
    units = r"(jours?|semaines?|mois|ans?|annees?|days?|weeks?|months?|years?)"
    m = (re.fullmatch(rf"(?:(?:quelle\s+(?:est\s+la\s+|sera\s+la\s+)?)?date\s+|(?:quel\s+jour\s+(?:serons-nous|sera-t-il|sera-t-on)\s+))?"
                      rf"dans\s+{num}\s+{units}", low)
         or re.fullmatch(rf"(?:(?:what\s+(?:is\s+the\s+|will\s+be\s+the\s+)?)?date\s+|what\s+day\s+(?:is\s+it|will\s+it\s+be)\s+)?"
                         rf"in\s+{num}\s+{units}", low)
         or re.fullmatch(rf"(?:date\s+)?{num}\s+{units}\s+(?:from\s+(?:now|today)|apres\s+aujourd'hui|a\s+partir\s+d'aujourd'hui)", low))
    back = re.fullmatch(rf"(?:date\s+|quel\s+jour\s+etions-nous\s+)?il\s+y\s+a\s+{num}\s+{units}|(?:date\s+)?{num}\s+{units}\s+ago", low)
    if m or back:
        g = (m or back).groups()
        g = [x for x in g if x]
        n_word, unit_word = g[0], g[1]
        n = _count(n_word) if not n_word.isdigit() else int(n_word)
        n = n if n is not None else {"cent": 100, "hundred": 100}.get(n_word)
        unit = _SPAN_UNITS.get(unit_word)
        if n is None or unit is None or n > 100000:
            return False
        res.volatile = True
        start = _today()
        d = _shift(start, -n if back else n, unit)
        span = f"{'-' if back else '+'}{n} " + {"days": T("jours"), "weeks": T("semaines"), "months": T("mois"),
                                                 "years": T("ans")}[unit]
        res.interpretation(rf"\text{{{_date_long(start)} {span}}}", f"{_date_long(start)} {span}")
        res.add(T("Date"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    # a shift from a given date: « 100 jours après le 20 décembre 2026 », « December 20 2026 + 100 days »
    lead = r"(?:(?:quelle\s+(?:est\s+la\s+|sera\s+la\s+)?)?date\s+|(?:what\s+(?:is\s+the\s+)?)?date\s+)?(?:dans\s+|in\s+)?"
    m = re.fullmatch(lead + rf"{num}\s+{units}\s+(apres|avant|after|from|before)\s+(?:le\s+|the\s+)?(.+)", low)
    if m:
        n_word, unit_word, way, when = m.groups()
    else:
        m = re.fullmatch(rf"(?:(?:la\s+)?date\s+(?:du\s+)?|the\s+date\s+)?(?:le\s+)?(.+?)\s*(\+|-|plus|moins|minus)\s*{num}\s+{units}", low)
        if m:
            when, op, n_word, unit_word = m.groups()
            way = "avant" if op in ("-", "moins", "minus") else "apres"
    if m:
        n = _count(n_word) if not n_word.isdigit() else int(n_word)
        n = n if n is not None else {"cent": 100, "hundred": 100}.get(n_word)
        unit = _SPAN_UNITS.get(unit_word)
        start = _parse_date(when.strip(), res)
        if n is not None and unit is not None and start is not None and n <= 100000:
            back = way in ("avant", "before")
            d = _shift(start, -n if back else n, unit)
            span = f"{'-' if back else '+'}{n} " + {"days": T("jours"), "weeks": T("semaines"), "months": T("mois"),
                                                     "years": T("ans")}[unit]
            res.interpretation(rf"\text{{{_date_long(start)} {span}}}", f"{_date_long(start)} {span}")
            res.add(T("Date"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
            res.add(T("Informations"), _date_items(d, res))
            return True
    m = (re.fullmatch(r"(?:quel\s+jour\s+(?:de\s+la\s+semaine\s+)?(?:etait|sera|est|tombe|tombait)(?:-t-il|-il)?|"
                      r"jour\s+de\s+la\s+semaine\s+(?:du|de)|quel\s+jour\s+de\s+la\s+semaine\s+pour)\s+(.+)", low)
         or re.fullmatch(r"(?:what\s+day\s+(?:of\s+the\s+week\s+)?(?:was|is|will\s+be|falls\s+on)|day\s+of\s+the\s+week\s+(?:for|of|on))"
                         r"\s+(.+?)(?:\s+(?:fall\s+on|be))?", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        res.interpretation(rf"\text{{{T('jour de la semaine')}}}\;({d.isoformat()})", f"{T('jour de la semaine')} ({d.isoformat()})")
        res.add(T("Résultat"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    weeks = re.match(r"(?:(?:le\s+)?nombre\s+de\s+|combien\s+de\s+|(?:the\s+)?number\s+of\s+|how\s+many\s+)?(?:semaines|weeks)\s+"
                     r"(?:y\s+a-t-il\s+)?(?:entre|between|from|du)\s", low)
    if weeks:
        low = re.sub(r"^(?:(?:le\s+)?nombre\s+de\s+|combien\s+de\s+|(?:the\s+)?number\s+of\s+|how\s+many\s+)?(?:semaines|weeks)",
                     "nombre de jours", low, count=1)
    m = (re.fullmatch(r"(?:(?:le\s+)?nombre\s+de\s+jours|combien\s+de\s+jours|(?:number\s+of\s+)?days|how\s+many\s+days)\s+"
                      r"(?:y\s+a-t-il\s+)?(?:entre|between|from|du|de)\s+(.+?)\s+(?:et|and|to|au|a|until|jusqu'au)\s+(.+)", low)
         or re.fullmatch(r"(?:combien\s+de\s+jours|how\s+many\s+days|days)\s+(?:(?:reste-t-il|left|remain|are\s+left)\s+)?"
                         r"(?:avant|jusqu'(?:a|au)|until|till|to|before)\s+(.+)", low))
    if m:
        if m.lastindex == 2:
            d1 = _parse_date(m.group(1), res)
            d2 = _parse_date(m.group(2), res)
        else:
            res.volatile = True
            d1, d2 = _today(), _parse_date(m.group(1), res, future=True)
        if d1 is None or d2 is None:
            return False
        days = (d2 - d1).days
        res.interpretation(rf"\text{{{_date_long(d1)} → {_date_long(d2)}}}", f"{_date_long(d1)} → {_date_long(d2)}")
        w, r = divmod(abs(days), 7)
        wk = T("semaine") if w == 1 else T("semaines")
        dy = T("jour") if r == 1 else T("jours")
        if weeks:
            exact = num_str(sp.Rational(abs(days), 7), 6)[0]
            res.add(T("Durée"), item(latex=rf"{w}\;\text{{{wk}}}" + (rf"\;{r}\;\text{{{dy}}}" if r else "") +
                                     (rf" \approx {exact}\;\text{{{T('semaines')}}}" if r else ""),
                                     text=f"{w} {wk}" + (f" {r} {dy} ≈ {exact} {T('semaines')}" if r else "")), primary=True)
            res.add(T("En jours"), item(latex=rf"{days}\;\text{{{T('jours')}}}", text=f"{days} {T('jours')}"))
            return True
        res.add(T("Durée"), item(latex=rf"{days}\;\text{{{T('jours')}}}", text=f"{days} {T('jours')}"), primary=True)
        res.add(T("Autres unités"), ([
            item(latex=rf"{w}\;\text{{{wk}}}" + (rf"\;{r}\;\text{{{dy}}}" if r else ""),
                 text=f"{w} {wk}" + (f" {r} {dy}" if r else ""))] if w else []) + [
            item(latex=rf"\approx {abs(days) / 365.2425:.4f}\;\text{{{T('ans')}}}", text=f"≈ {abs(days) / 365.2425:.4f} {T('ans')}"),
            item(latex=rf"{abs(days) * 24}\;\text{{h}}", text=f"{abs(days) * 24} h")])
        return True
    if re.fullmatch(r"(?:quelle\s+est\s+la\s+)?date\s+(?:d'aujourd'hui|du\s+jour)|(?:quel\s+jour\s+sommes-nous|"
                    r"on\s+est\s+quel\s+jour)(?:\s+aujourd'hui)?|(?:what\s+is\s+)?today'?s\s+date|what\s+day\s+is\s+(?:it\s+)?today|"
                    r"date\s+today|aujourd'hui|today", low):
        res.volatile = True
        d = _today()
        res.interpretation(rf"\text{{{T('date du jour')}}}", T("date du jour"))
        res.add(T("Date"), item(latex=rf"\text{{{_date_long(d)}}}", text=_date_long(d)), primary=True)
        res.add(T("Informations"), _date_items(d, res))
        return True
    return False


# ================================================================== dates extras

def _easter(y):
    """Gregorian Easter Sunday (anonymous algorithm)."""
    import datetime as dt
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def handle_date_extras(q, res):
    import calendar
    import datetime as dt
    low = strip_accents(q.lower().strip().replace("’", "'")).rstrip("?").strip()
    m = (re.fullmatch(r"(?:(?:quelle\s+est\s+la\s+)?date\s+de\s+|quand\s+(?:tombe|est|sera)\s+|jour\s+de\s+)?paques\s+(?:en\s+)?(\d{4})", low)
         or re.fullmatch(r"(?:(?:the\s+)?date\s+of\s+|when\s+is\s+|what\s+(?:day|date)\s+is\s+)?easter(?:\s+sunday)?\s+(?:in\s+)?(\d{4})", low))
    if m:
        y = int(m.group(1))
        if not 1583 <= y <= 9999:
            raise ParseError(T("Année hors du calendrier grégorien (1583 à 9999)."))
        d = _easter(y)
        res.interpretation(T(r"\text{Pâques %(y)s}", y=y), T("Pâques %(y)s", y=y))
        res.add(T("Date"), note(_date_long(d)), primary=True)
        res.add(T("Fêtes liées"), [note(f"{T('Lundi de Pâques')}{colon()}{_date_long(d + dt.timedelta(days=1))}"),
                                    note(f"{T('Ascension')}{colon()}{_date_long(d + dt.timedelta(days=39))}"),
                                    note(f"{T('Pentecôte')}{colon()}{_date_long(d + dt.timedelta(days=49))}")])
        return True
    m = (re.fullmatch(r"(?:l'annee\s+)?(\d{1,4})\s+(?:est[- ](?:elle|il)|est)\s+(?:une\s+annee\s+)?bissextile", low)
         or re.fullmatch(r"(?:est[- ]ce\s+que\s+)?(\d{1,4})\s+est\s+(?:une\s+annee\s+)?bissextile", low)
         or re.fullmatch(r"(?:annee\s+)?bissextile\s+(\d{1,4})", low)
         or re.fullmatch(r"is\s+(?:the\s+year\s+)?(\d{1,4})\s+a\s+leap\s+year", low)
         or re.fullmatch(r"(\d{1,4})\s+leap\s+year", low))
    if m:
        y = int(m.group(1))
        leap = calendar.isleap(y)
        res.interpretation(T(r"\text{année %(y)s}", y=y), T("année %(y)s", y=y))
        res.add(T("Résultat"), note(T("Oui, %(y)s est une année bissextile (366 jours).", y=y) if leap else
                                    T("Non, %(y)s n'est pas une année bissextile (365 jours).", y=y)), primary=True)
        why = (T("divisible par 400") if y % 400 == 0 else T("divisible par 100 mais pas par 400") if y % 100 == 0
               else T("divisible par 4 et pas par 100") if y % 4 == 0 else T("non divisible par 4"))
        res.add(T("Règle"), note(T("Une année est bissextile si elle est divisible par 4, sauf les années séculaires non divisibles "
                                   "par 400. %(y)s : %(w)s.", y=y, w=why)))
        nxt = next(k for k in range(y + 1, y + 9) if calendar.isleap(k))
        res.add(T("Prochaine année bissextile"), note(str(nxt)))
        return True
    m = (re.fullmatch(r"(?:quel\s+est\s+l')?age\s+(?:d'une\s+personne\s+|de\s+quelqu'un\s+|si\s+(?:je\s+suis\s+|on\s+est\s+)?|"
                      r"pour\s+(?:une\s+personne\s+|quelqu'un\s+)?)?nee?\s+(?:le\s+|en\s+)?(.+)", low)
         or re.fullmatch(r"(?:quel\s+age\s+(?:ai-je|j'ai|a-t-on|aurais-je)|j'ai\s+quel\s+age)\s+(?:si\s+)?(?:je\s+suis\s+|on\s+est\s+)?nee?\s+(?:le\s+)?(.+)", low)
         or re.fullmatch(r"(?:how\s+old\s+(?:is|am\s+i\s+if\s+(?:i\s+was\s+)?|are\s+you\s+if\s+(?:you\s+were\s+)?)\s*|age\s+(?:of\s+|if\s+(?:i\s+was\s+)?)?)"
                         r"(?:someone\s+|somebody\s+|a\s+person\s+|a\s+child\s+)?born\s+(?:on\s+|in\s+)?(.+)", low))
    if m:
        ref = None
        split = re.fullmatch(r"(.+?)\s+(?:au|a\s+la\s+date\s+du|le|on|at|as\s+of|by)\s+(.+)", m.group(1))
        if split:
            d0, d1 = _parse_date(split.group(1), res), _parse_date(split.group(2), res)
            if d0 is not None and d1 is not None:
                ref = d1
        d = _parse_date(m.group(1), res) if ref is None else d0
        if d is None:
            return False
        if ref is None:
            res.volatile = True
        today = ref or _today()
        if d > today:
            raise ParseError(T("Cette date est dans le futur.") if ref is None else T("La date de naissance est après la date de référence."))
        years = today.year - d.year - ((today.month, today.day) < (d.month, d.day))
        last = _shift(d, years, "years")
        if (d.month, d.day) == (2, 29) and last.day == 28:            # born on 29 February: the birthday is 1 March
            last = last + dt.timedelta(days=1)
            if last > today:
                years -= 1
                last = _shift(d, years, "years")
                last = last + dt.timedelta(days=1) if last.day == 28 else last
        months = (today.year - last.year) * 12 + today.month - last.month - (today.day < last.day)
        mid = _shift(last, months, "months")
        days = (today - mid).days
        res.interpretation(T(r"\text{âge, né le %(d)s}", d=_date_long(d)), T("âge, né le %(d)s", d=_date_long(d)))
        res.add(T("Âge"), note(T("%(y)s ans, %(m)s mois et %(d)s jours", y=years, m=months, d=days)), primary=True)
        res.add(T("En jours"), note(T("%(n)s jours", n=(today - d).days)))
        if ref is not None:
            res.add(T("Date de référence"), note(_date_long(ref)))
        nb = _shift(d, years + 1, "years")
        if (d.month, d.day) == (2, 29) and not calendar.isleap(nb.year):
            nb = nb + dt.timedelta(days=1)                         # 28 February from _shift: the birthday is taken on 1 March
        res.add(T("Prochain anniversaire"), note(T("%(d)s (dans %(n)s jours)", d=_date_long(nb), n=(nb - today).days)))
        if (d.month, d.day) == (2, 29):
            res.add(T("Né un 29 février"), note(T("Les années non bissextiles, l'anniversaire est compté le 1er mars (convention retenue ici, "
                                                  "comme en France et au Royaume-Uni) ; certains pays retiennent le 28 février.")))
        return True
    m = (re.fullmatch(r"(?:combien\s+(?:de\s+jours\s+)?(?:y\s+a[- ]t[- ]il\s+)?(?:de\s+jours\s+)?(?:en|dans)|nombre\s+de\s+jours\s+(?:en|dans|du\s+mois\s+de))\s+"
                      rf"(?:le\s+mois\s+de\s+)?({_MONTH_RE})(?:\s+(\d{{1,4}}))?", low)
         or re.fullmatch(rf"(?:how\s+many\s+days\s+(?:are\s+there\s+)?in|number\s+of\s+days\s+in)\s+({_MONTH_RE})(?:\s+(\d{{1,4}}))?", low))
    if m:
        mo = _month_index(m.group(1))
        if not mo:
            return False
        y = int(m.group(2)) if m.group(2) else None
        if y is None:
            res.volatile = True
            y = _today().year
        n = calendar.monthrange(y, mo)[1]
        name = pick(_MONTHS_FR[mo - 1], _MONTHS_EN[mo - 1].capitalize())
        res.interpretation(rf"\text{{{name} {y}}}", f"{name} {y}")
        res.add(T("Nombre de jours"), note(str(n)), primary=True)
        if mo == 2:
            res.add(T("Remarque"), note(T("%(y)s est bissextile.", y=y) if calendar.isleap(y) else T("%(y)s n'est pas bissextile.", y=y)))
        return True
    m = (re.fullmatch(r"(?:(?:le\s+)?(?:numero\s+du\s+|quantieme\s+)?jour\s+de\s+l'annee|quantieme)\s+(?:du|de|pour\s+le|le|correspondant\s+au)\s+(.+)", low)
         or re.fullmatch(r"quel\s+(?:jour\s+de\s+l'annee|quantieme)\s+(?:est|sera|etait|tombe)\s+le\s+(.+)", low)
         or re.fullmatch(r"(?:(?:the\s+)?day\s+(?:number\s+)?of\s+(?:the\s+)?year|(?:the\s+)?day[- ]of[- ](?:the[- ])?year)\s+(?:of|for|on)\s+(.+)", low)
         or re.fullmatch(r"what\s+day\s+of\s+the\s+year\s+is\s+(.+)", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        n = d.timetuple().tm_yday
        total = 366 if calendar.isleap(d.year) else 365
        res.interpretation(rf"\text{{{_date_long(d)}}}", _date_long(d))
        res.add(T("Jour de l'année"), note(T("%(n)se jour de %(y)s", n=n, y=d.year)), primary=True)
        res.add(T("Jours restants"), note(T("%(n)s jours jusqu'au 31 décembre (année de %(t)s jours)", n=total - n, t=total)))
        return True
    m = (re.fullmatch(r"(?:combien\s+(?:de\s+jours\s+)?(?:y\s+a[- ]t[- ]il\s+)?(?:de\s+jours\s+)?(?:en|dans)|nombre\s+de\s+jours\s+(?:en|dans))\s+"
                      r"(?:l'annee\s+)?(\d{3,4})", low)
         or re.fullmatch(r"(?:how\s+many\s+days\s+(?:are\s+there\s+)?in|number\s+of\s+days\s+in)\s+(?:the\s+year\s+)?(\d{3,4})", low))
    if m:
        y = int(m.group(1))
        leap = calendar.isleap(y)
        res.interpretation(T(r"\text{année %(y)s}", y=y), T("année %(y)s", y=y))
        res.add(T("Nombre de jours"), note("366" if leap else "365"), primary=True)
        res.add(T("Remarque"), note(T("%(y)s est bissextile.", y=y) if leap else T("%(y)s n'est pas bissextile.", y=y)))
        return True
    m = (re.fullmatch(r"(?:(?:le\s+)?numero\s+de\s+(?:la\s+)?semaine(?:\s+iso)?|semaine\s+iso|(?:quelle\s+)?semaine)\s+(?:du|de|pour\s+le|le)\s+(.+)", low)
         or re.fullmatch(r"(?:(?:the\s+)?(?:iso\s+)?week(?:\s+number)?|which\s+(?:iso\s+)?week\s+is)\s+(?:of|for|on)?\s*(.+)", low))
    if m:
        d = _parse_date(m.group(1), res)
        if d is None:
            return False
        iso = d.isocalendar()
        res.interpretation(rf"\text{{{_date_long(d)}}}", _date_long(d))
        res.add(T("Semaine ISO"), note(T("semaine %(w)s de %(y)s", w=iso[1], y=iso[0])), primary=True)
        res.add(T("Jour de l'année"), note(str(d.timetuple().tm_yday)))
        return True
    m = re.fullmatch(r"(?:(?:la\s+)?duree|(?:le\s+)?temps|combien\s+de\s+temps|time|duration|how\s+long|(?:the\s+)?time\s+elapsed)\s+"
                     r"(?:ecoule\s+)?(?:entre|between|de|from)\s+(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(?:min)?\s+(?:et|and|a|to|jusqu'a)\s+"
                     r"(\d{1,2})\s*(?:h|:)\s*(\d{2})?\s*(?:min)?", low)
    if m:
        h1, m1, h2, m2 = int(m.group(1)), int(m.group(2) or 0), int(m.group(3)), int(m.group(4) or 0)
        if h1 > 24 or h2 > 24 or m1 > 59 or m2 > 59:
            raise ParseError(T("Heure invalide."))
        mins = (h2 * 60 + m2) - (h1 * 60 + m1)
        next_day = mins < 0
        mins %= 24 * 60
        res.interpretation(rf"{h1}\text{{h}}{m1:02d} \to {h2}\text{{h}}{m2:02d}", f"{h1}h{m1:02d} → {h2}h{m2:02d}")
        res.add(T("Durée"), note(T("%(h)s h %(m)s min", h=mins // 60, m=f"{mins % 60:02d}")), primary=True)
        res.add(T("Autres unités"), [note(T("%(n)s minutes", n=mins)), note(T("%(n)s heures", n=num_str(sp.Rational(mins, 60), 6)[0]))])
        if next_day:
            res.add(T("Remarque"), note(T("La seconde heure est comprise comme celle du lendemain.")))
        return True
    return False


# ================================================================== Fridays the 13th

def _fridays_13th(low, res):
    m = (re.match(r"^(?:combien\s+(?:de|y\s+a-t-il\s+de)\s+|les\s+|liste\s+des\s+)?vendredis?\s+13\s+(?:en|de|dans|pour)\s+(?:l'ann[eé]e\s+)?(\d{4})$", low)
         or re.match(r"^(?:how\s+many\s+|list\s+(?:of\s+)?(?:the\s+)?|the\s+)?friday\s+(?:the\s+)?13(?:th)?s?\s+(?:in|of|for)\s+(\d{4})$", low))
    mn = re.match(r"^(?:le\s+)?prochain\s+vendredi\s+13$|^(?:the\s+)?next\s+friday\s+(?:the\s+)?13(?:th)?$", low)
    if not (m or mn):
        return False
    import datetime as dt
    if m:
        year = int(m.group(1))
        if not 1 <= year <= 9999:
            raise ParseError(T("Année hors limites."))
        days = [dt.date(year, mo, 13) for mo in range(1, 13) if dt.date(year, mo, 13).weekday() == 4]
        res.interpretation(T(r"\text{vendredis 13 en %(y)s}", y=year), T("vendredis 13 en %(y)s", y=year))
        res.add(T("Nombre"), item(latex=str(len(days)), text=str(len(days))), primary=True)
        res.add(T("Dates"), [note(_date_long(d_)) for d_ in days])
        res.add(T("Remarque"), note(T("Chaque année compte entre un et trois vendredis 13.")))
        return True
    res.volatile = True
    d_ = dt.date.today()
    d_ = d_.replace(day=13) if d_.day < 13 else (d_.replace(day=1) + dt.timedelta(days=32)).replace(day=13)
    while d_.weekday() != 4:
        d_ = (d_.replace(day=1) + dt.timedelta(days=32)).replace(day=13)
    res.interpretation(T(r"\text{prochain vendredi 13}"), T("prochain vendredi 13"))
    res.add(T("Date"), note(_date_long(d_)), primary=True)
    res.add(T("Dans"), note(T("%(n)s jours", n=(d_ - dt.date.today()).days)))
    return True
