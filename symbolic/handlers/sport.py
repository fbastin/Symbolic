"""Sport and health: speed from a running pace and back, race times at a pace, training pace from the maximal aerobic
speed (VMA), VO2max from the Cooper test or the VMA, calories burned (MET, or per km), one-repetition maximum, body fat
from the BMI (Deurenberg); race time prediction (Riegel), pace for a distance and a time, average speed, swimming pace. Heart rate zones live with the maximum heart rate in biology.py; the pace of a race in everyday.py."""

from __future__ import annotations

import re

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note

_NUM = r"(\d+(?:\.\d+)?)"
_MILE = 1.609344

# « 5 min/km », « 5:30 min/km », « 5'30"/km », « 5 min 30 s par km », "8:00 min/mile", "8 minutes per mile"
_PACE = (r"(\d+)(?:\s*[:'’]\s*(\d{1,2})\s*(?:\"|''|s)?|\s*(?:min(?:utes?)?|mn)\s*(?:(\d{1,2})\s*(?:s|sec|secondes?|seconds?)?)?)?\s*"
         r"(?:min(?:utes?)?\s*)?(?:/|par|per|au|le|a)\s*(km|kilom[eè]tres?|miles?|mi)\b")


def _pace_min(m, i=1):
    """Minutes per km of a _PACE match whose groups start at ``i``."""
    mins = int(m.group(i)) + int(m.group(i + 1) or m.group(i + 2) or 0) / 60
    unit = m.group(i + 3).lower()
    return mins / _MILE if unit.startswith("mi") else mins, unit.startswith("mi")


def _mmss(minutes):
    total = int(minutes * 60 + 0.5)
    m_, s_ = divmod(total, 60)
    return f"{m_}:{s_:02d}"


def _hms(minutes):
    total = int(minutes * 60 + 0.5)
    h, rest = divmod(total, 3600)
    m_, s_ = divmod(rest, 60)
    return f"{h}:{m_:02d}:{s_:02d}" if h else f"{m_}:{s_:02d}"


def _g(v, d=4):
    return f"{v:.{d}g}"


def _pace_items(per_km):
    return [item(latex=rf"{_mmss(per_km)}\ \text{{min/km}}", text=f"{_mmss(per_km)} min/km"),
            item(latex=rf"{_mmss(per_km * _MILE)}\ \text{{min/mile}}", text=f"{_mmss(per_km * _MILE)} min/mile")]


def _speed_items(kmh):
    return [item(latex=rf"{_g(kmh)}\ \mathrm{{km/h}}", text=f"{_g(kmh)} km/h"),
            item(latex=rf"{_g(kmh / _MILE)}\ \mathrm{{mph}}", text=f"{_g(kmh / _MILE)} mph"),
            item(latex=rf"{_g(kmh / 3.6)}\ \mathrm{{m/s}}", text=f"{_g(kmh / 3.6)} m/s")]


# ================================================================== pace and speed

def _speed_from_pace(q, low, res):
    m = (re.fullmatch(rf"(?:la\s+)?vitesse\s+(?:pour|d'|de|à|a|correspondant\s+à)\s*(?:une\s+|l')?allure\s+(?:de\s+)?{_PACE}", low)
         or re.fullmatch(rf"(?:the\s+)?speed\s+(?:for|of|at)\s+(?:a\s+)?(?:pace\s+(?:of\s+)?)?{_PACE}", low)
         or re.fullmatch(rf"(?:(?:une\s+)?allure\s+(?:de\s+)?|(?:a\s+)?pace\s+(?:of\s+)?)?{_PACE}\s+(?:en|in|to)\s+(km/h|mph|m/s|min/km|min/miles?|vitesse|speed)", low))
    if not m:
        return False
    per_km, given_mile = _pace_min(m)
    if per_km <= 0:
        raise ParseError(T("L'allure doit être positive."))
    kmh = 60 / per_km
    shown = per_km * _MILE if given_mile else per_km
    unit = "min/mile" if given_mile else "min/km"
    res.interpretation(rf"\text{{{T('allure')}}}\ {_mmss(shown)}\ \text{{{unit}}}", f"{T('allure')} {_mmss(shown)} {unit}")
    res.add(T("Formule"), item(latex=r"v = \frac{60}{\text{" + T("allure en min/km") + r"}}", text=f"v = 60 / {T('allure en min/km')}"))
    res.add(T("Vitesse"), [item(latex=rf"\frac{{60}}{{{_g(per_km, 6)}}} \approx {_g(kmh)}\ \mathrm{{km/h}}" if abs(kmh - round(kmh, 2)) > 1e-9 else rf"\frac{{60}}{{{_g(per_km, 6)}}} = {_g(kmh)}\ \mathrm{{km/h}}",
                                 text=f"{_g(kmh)} km/h")] + _speed_items(kmh)[1:], primary=True)
    res.add(T("Allure"), _pace_items(per_km))
    res.add(T("Temps de course à cette allure"), _race_table(per_km))
    return True


def _pace_from_speed(q, low, res):
    m = (re.fullmatch(rf"(?:l')?allure\s+(?:pour|à|a|correspondant\s+à)\s+(?:une\s+vitesse\s+de\s+)?{_NUM}\s*(km/h|mph)", low)
         or re.fullmatch(rf"(?:the\s+)?pace\s+(?:for|at|of)\s+(?:a\s+speed\s+of\s+)?{_NUM}\s*(km/h|mph)", low)
         or re.fullmatch(rf"{_NUM}\s*(km/h|mph)\s+(?:en|in|to)\s+(?:min/km|min/miles?|allure|pace)", low))
    if not m:
        return False
    v = float(m.group(1))
    kmh = v * _MILE if m.group(2) == "mph" else v
    if kmh <= 0:
        raise ParseError(T("La vitesse doit être positive."))
    per_km = 60 / kmh
    res.interpretation(rf"v = {_g(v)}\ \mathrm{{{m.group(2)}}}", f"v = {_g(v)} {m.group(2)}")
    res.add(T("Formule"), item(latex=r"\text{" + T("allure") + r"} = \frac{60}{v\ (\mathrm{km/h})}\ \text{min/km}", text=f"{T('allure')} = 60 / v (km/h) min/km"))
    res.add(T("Allure"), _pace_items(per_km), primary=True)
    res.add(T("Temps de course à cette allure"), _race_table(per_km))
    return True


_RACES = [("5 km", "5 km", 5.0), ("10 km", "10 km", 10.0), ("semi-marathon", "half marathon", 21.0975), ("marathon", "marathon", 42.195)]


def _race_table(per_km):
    rows = [(pick(fr, en), d, per_km * d) for fr, en, d in _RACES]
    it = item(latex=r"\begin{array}{l|r}" + r" \\ ".join(rf"\text{{{n}}} & {_hms(t)}" for n, _, t in rows) + r"\end{array}",
              text=pick(" ; ", "; ").join(f"{n}{colon()}{_hms(t)}" for n, _, t in rows))
    return it


_DIST = [(r"semi[- ]?marathon|semi\b|half[- ]marathon|half\b", 21.0975, ("semi-marathon", "half marathon")),
         (r"marathon", 42.195, ("marathon", "marathon")),
         (r"10\s*k(?:m)?\b|10\s*000\s*m(?:[eè]tres?)?\b", 10.0, ("10 km", "10 km")),
         (r"5\s*k(?:m)?\b|5\s*000\s*m(?:[eè]tres?)?\b", 5.0, ("5 km", "5 km")),
         (r"(?:the\s+|un\s+|une\s+|a\s+)?mile\b", _MILE, ("mile", "mile"))]


def _race_time(q, low, res):
    m = (re.fullmatch(r"(?:le\s+)?temps\s+(?:d'un|d'une|du|au|pour\s+(?:un|une|le)|pour|de|sur)\s+(.+?)\s+(?:à|a|en\s+courant\s+à|au\s+rythme\s+de)\s+(.+)", low)
         or re.fullmatch(r"combien\s+de\s+temps\s+(?:pour|faut-il\s+pour)\s+courir\s+(?:un\s+|une\s+|le\s+)?(.+?)\s+(?:à|a|au\s+rythme\s+de)\s+(.+)", low)
         or re.fullmatch(r"how\s+long\s+(?:does\s+it\s+take\s+|will\s+it\s+take\s+)?to\s+run\s+(?:an?\s+|the\s+)?(.+?)\s+(?:at|at\s+a\s+pace\s+of)\s+(.+)", low)
         or re.fullmatch(r"(?:(?:the\s+)?(?:finish(?:ing)?\s+)?time\s+(?:for|of)\s+(?:an?\s+|the\s+)?)?(.+?)(?:\s+(?:finish(?:ing)?\s+)?time)?\s+(?:at|with\s+a\s+pace\s+of|running\s+at)\s+(.+)", low))
    if not m:
        return False
    what, rate = m.group(1).strip(), m.group(2).strip()
    d, label = None, None
    for rx, km, names in _DIST:
        if re.fullmatch(rx, what):
            d, label = km, pick(*names)
            break
    if d is None:
        md = re.fullmatch(rf"{_NUM}\s*(km|k|kilom[eè]tres?|m|m[eè]tres?|miles?|mi)", what)
        if not md:
            return False
        v, u = float(md.group(1)), md.group(2)
        d = v * (_MILE if u.startswith("mi") else 0.001 if u.startswith("m") else 1)
        label = f"{_g(v, 6)} {u}"
    mp = re.fullmatch(_PACE, rate)
    ms = re.fullmatch(rf"{_NUM}\s*(km/h|mph)", rate)
    if mp:
        per_km, mile = _pace_min(mp)
        rate_txt = _mmss(per_km * _MILE) + " min/mile" if mile else _mmss(per_km) + " min/km"
    elif ms:
        kmh = float(ms.group(1)) * (_MILE if ms.group(2) == "mph" else 1)
        per_km, rate_txt = 60 / kmh, f"{_g(float(ms.group(1)))} {ms.group(2)}"
    else:
        return False
    if per_km <= 0 or d <= 0:
        raise ParseError(T("La vitesse doit être positive."))
    t = per_km * d
    dist_txt = f" ({_g(d, 6)} km)" if not re.fullmatch(r"[\d.]+ (?:km|k|kilom[eè]tres?)", label) else ""
    res.interpretation(rf"\text{{{label}{dist_txt}}},\ \text{{{rate_txt}}}", f"{label}{dist_txt}, {rate_txt}")
    if ms:
        res.add(T("Formule"), item(latex=r"t = \frac{d}{v}", text="t = d / v"))
        res.add(T("Temps"), [item(latex=rf"\frac{{{_g(d, 6)}}}{{{_g(60 / per_km, 6)}}} \approx {_hms(t)}" if abs(t - round(t)) > 1e-9 else rf"\frac{{{_g(d, 6)}}}{{{_g(60 / per_km, 6)}}} = {_hms(t)}",
                                  text=f"{_hms(t)}", caption=T("h:min:s") if t >= 60 else T("min:s"))], primary=True)
    else:
        res.add(T("Formule"), item(latex=r"t = d \times \text{" + T("allure") + "}", text=f"t = d × {T('allure')}"))
        res.add(T("Temps"), [item(latex=rf"{_g(d, 6)} \times {_mmss(per_km)} \approx {_hms(t)}", text=f"{_hms(t)}",
                                  caption=T("h:min:s") if t >= 60 else T("min:s"))], primary=True)
    res.add(T("Autres valeurs"), _speed_items(60 / per_km)[:2] + _pace_items(per_km))
    return True


# ================================================================== distance and duration: prediction, pace, average speed, swimming

# a distance: « marathon », « semi-marathon », "half marathon", « 10 km », "10k", "1500 m", "13.1 miles"
_DIST_RX = r"(semi(?:[- ]?marathon)?\b|half(?:[- ]marathon)?\b|marathon|\d+(?:\.\d+)?\s*(?:km|k|kilom[eè]tres?|m|m[eè]tres?|meters?|metres?|miles?|mi)\b)"
# a duration: « 45 min », « 45 minutes », « 45:00 », « 1:45:00 », « 3 h 30 », « 3h30 », « 1 h 45 min 20 s », « 50 min 30 s »
_TIME_RX = (r"(\d+:\d{2}(?::\d{2})?"
            r"|\d+\s*h(?:eures?|ours?|rs?)?(?:\s*\d{1,2}(?:\s*(?:min(?:utes?)?|mn))?)?(?:\s*\d{1,2}\s*(?:s|sec(?:ondes?|onds?)?))?"
            r"|\d+(?:\.\d+)?\s*(?:min(?:utes?)?|mn)(?:\s*\d{1,2}\s*(?:s|sec(?:ondes?|onds?)?)?)?)")


def _dist_km(s):
    """(km, label) for a _DIST_RX match."""
    s = s.strip()
    for rx, km, names in _DIST[:2]:
        if re.fullmatch(rx, s):
            return km, pick(*names)
    md = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([a-zè]+)", s)
    v, u = float(md.group(1)), md.group(2)
    if u.startswith("mi"):
        return v * _MILE, f"{_g(v, 6)} {pick('miles', 'miles') if v != 1 else 'mile'}"
    if u in ("km", "k") or u.startswith("kilom"):
        return v, f"{_g(v, 6)} km"
    return v / 1000, f"{_g(v, 6)} m"


def _dur_min(s, km=None):
    """Minutes in a _TIME_RX match. « a:b » is h:min for a long race (15 km or more, a < 10), else min:s."""
    s = s.strip()
    mc = re.fullmatch(r"(\d+):(\d{2})(?::(\d{2}))?", s)
    if mc:
        a, b, c = int(mc.group(1)), int(mc.group(2)), mc.group(3)
        if c is not None:
            return a * 60 + b + int(c) / 60
        if km is not None and km >= 15 and a < 10:
            return a * 60 + b
        return a + b / 60
    total = 0.0
    mh = re.match(r"(\d+)\s*h(?:eures?|ours?|rs?)?\s*(?:(\d{1,2})(?:\s*(?:min(?:utes?)?|mn))?)?", s)
    if mh:
        total += int(mh.group(1)) * 60 + int(mh.group(2) or 0)
        s = s[mh.end():]
    else:
        mm = re.match(r"(\d+(?:\.\d+)?)\s*(?:min(?:utes?)?|mn)", s)
        if mm:
            total += float(mm.group(1))
            s = s[mm.end():]
    ms = re.search(r"(\d{1,2})\s*(?:s|sec(?:ondes?|onds?)?)?$", s.strip())
    if ms and s.strip():
        total += int(ms.group(1)) / 60
    return total


_RIEGEL = 1.06


def _riegel(q, low, res):
    if not re.search(r"pr[ée]di|pr[ée]vu|pr[ée]vision|estim|[ée]quivalen|riegel|predict|forecast|projected", low):
        return False
    src = re.search(rf"(?:\b(?:from|pour|sur|avec|apr[eè]s|after|with|based\s+on|d'apr[eè]s|[àa]\s+partir\s+d'(?:un|une))\s+)?"
                    rf"(?:(?:an?|un|une|le|mon|my)\s+)?{_DIST_RX}\s+(?:in|en|couru\s+en|run\s+in)\s+{_TIME_RX}", low)
    if not src:
        return False
    d1, lab1 = _dist_km(src.group(1))
    t1 = _dur_min(src.group(2), d1)
    if d1 <= 0 or t1 <= 0:
        raise ParseError(T("La distance et la durée doivent être positives."))
    rest = low[:src.start()] + " " + low[src.end():]
    mt = re.search(_DIST_RX, rest)
    target = _dist_km(mt.group(1)) if mt else None
    res.interpretation(r"\text{" + T("%(d)s en %(t)s", d=lab1, t=_hms(t1)) + "}", T("%(d)s en %(t)s", d=lab1, t=_hms(t1)))
    res.add(T("Formule de Riegel"), item(latex=rf"T_2 = T_1 \left(\frac{{D_2}}{{D_1}}\right)^{{{_RIEGEL}}}", text=f"T2 = T1 × (D2/D1)^{_RIEGEL}",
                                         caption=T("exposant 1,06 (Riegel, 1977)")))
    if target:
        d2, lab2 = target
        t2 = t1 * (d2 / d1) ** _RIEGEL
        res.add(T("Temps prévu"), [item(latex=rf"{_hms(t1)} \times \left(\frac{{{_g(d2, 6)}}}{{{_g(d1, 6)}}}\right)^{{{_RIEGEL}}} \approx {_hms(t2)}",
                                        text=f"{_hms(t1)} × ({_g(d2, 6)}/{_g(d1, 6)})^{_RIEGEL} ≈ {_hms(t2)}", caption=lab2),
                                   item(latex=rf"{_mmss(t2 / d2)}\ \text{{min/km}}", text=f"{_mmss(t2 / d2)} min/km", caption=T("allure"))], primary=True)
    rows = [(pick(fr, en), d, t1 * (d / d1) ** _RIEGEL) for fr, en, d in _RACES]
    tbl = item(latex=r"\begin{array}{l|r|r}" + r" \\ ".join(rf"\text{{{n}}} & {_hms(t)} & {_mmss(t / d)}\ \text{{/km}}" for n, d, t in rows) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{n}{colon()}{_hms(t)} ({_mmss(t / d)} /km)" for n, d, t in rows))
    tbl["narrow"] = r"\begin{array}{l|r}" + r" \\ ".join(rf"\text{{{n}}} & {_hms(t)}" for n, d, t in rows) + r"\end{array}"     # phones: no pace column
    res.add(T("Temps équivalents"), tbl, primary=not target)
    res.add(T("Remarque"), note(T("Estimation pour un coureur entraîné à la distance visée : au marathon, la prédiction est souvent trop optimiste "
                                  "sans un volume d'entraînement suffisant.")))
    return True


def _pace_for(q, low, res):
    m = (re.fullmatch(rf"(?:quelle\s+)?(?:l')?allure\s+(?:pour|d'un|d'une|de|sur)\s+(?:courir\s+)?(?:un\s+|une\s+|le\s+|la\s+)?{_DIST_RX}\s+(?:en|courus?\s+en)\s+{_TIME_RX}", low)
         or re.fullmatch(rf"(?:what\s+)?(?:(?:running|race|average|required)\s+)?pace\s+(?:for|of|to\s+run|needed\s+(?:for|to\s+run))\s+(?:an?\s+|the\s+)?{_DIST_RX}\s+in\s+{_TIME_RX}", low)
         or re.fullmatch(rf"(?:what\s+pace\s+(?:do\s+i\s+need\s+)?to\s+run|how\s+fast\s+to\s+run)\s+(?:an?\s+|the\s+)?{_DIST_RX}\s+in\s+{_TIME_RX}", low))
    if not m:
        return False
    d, lab = _dist_km(m.group(1))
    t = _dur_min(m.group(2), d)
    if d <= 0 or t <= 0:
        raise ParseError(T("La distance et la durée doivent être positives."))
    per_km = t / d
    res.interpretation(rf"\text{{{lab}}},\ {_hms(t)}", f"{lab}, {_hms(t)}")
    res.add(T("Formule"), item(latex=r"\text{" + T("allure") + r"} = \frac{t}{d}", text=f"{T('allure')} = t / d"))
    res.add(T("Allure"), [item(latex=rf"\frac{{{_hms(t)}}}{{{_g(d, 6)}\ \mathrm{{km}}}} \approx {_mmss(per_km)}\ \text{{min/km}}", text=f"{_mmss(per_km)} min/km"),
                          _pace_items(per_km)[1]], primary=True)
    res.add(T("Vitesse moyenne"), _speed_items(60 / per_km))
    res.add(T("Temps de course à cette allure"), _race_table(per_km))
    return True


_SPORT_WORD = r"v[ée]lo|cyclis|cycling|bike|biking|ride|course|courir|couru|running|run\b|footing|jogging|marathon|trail|rando|hike|hiking|marche|walk"


def _avg_speed(q, low, res):
    if not re.search(r"vitesse\s+moyenne|average\s+speed|mean\s+speed|avg\s+speed", low) or not re.search(_SPORT_WORD, low):
        return False
    md = re.search(rf"{_DIST_RX}", low)
    mt = re.search(rf"(?:en|in)\s+{_TIME_RX}", low)
    if not md or not mt:
        return False
    d, lab = _dist_km(md.group(1))
    t = _dur_min(mt.group(1), d)
    if d <= 0 or t <= 0:
        raise ParseError(T("La distance et la durée doivent être positives."))
    kmh = d / t * 60
    res.interpretation(r"\text{" + T("%(d)s en %(t)s", d=lab, t=_hms(t)) + "}", T("%(d)s en %(t)s", d=lab, t=_hms(t)))
    res.add(T("Vitesse moyenne"), [item(latex=rf"\frac{{{_g(d, 6)}\ \mathrm{{km}}}}{{{_g(t / 60, 6)}\ \mathrm{{h}}}} \approx {_g(kmh)}\ \mathrm{{km/h}}", text=f"{_g(kmh)} km/h")]
            + _speed_items(kmh)[1:], primary=True)
    res.add(T("Allure"), _pace_items(t / d))
    return True


def _swim(q, low, res):
    if not re.search(r"swim|natation|nag(?:e|er|eant)\b|piscine|pool", low):
        return False
    # pace per 100 m: « 1:45 aux 100 m », "1:45 per 100 m", "100 m swim pace 1:45", « 1'45 au 100 »
    mp = (re.search(r"(\d+)\s*[:'’]\s*(\d{2})\s*(?:\"|'')?\s*(?:min\s*)?(?:/|aux?|par|per|every|pour\s+les?)\s*100\s*(?:m|m[eè]tres?|meters?)?\b", low)
          or re.search(r"100\s*m\w*\s+(?:swim\s+)?(?:pace|allure|en|in|de)\s+(?:de\s+|of\s+)?(\d+)\s*[:'’]\s*(\d{2})", low)
          or re.search(r"(?:pace|allure)\s+(?:de\s+|of\s+)?(\d+)\s*[:'’]\s*(\d{2})", low))
    mtot = re.search(r"(?:for|pour|sur|over)\s+(\d+(?:\.\d+)?)\s*(m|m[eè]tres?|meters?|km)\b", low)
    if mp and mtot:
        per100 = int(mp.group(1)) + int(mp.group(2)) / 60
        dm = float(mtot.group(1)) * (1000 if mtot.group(2) == "km" else 1)
        if per100 <= 0 or dm <= 0:
            raise ParseError(T("La distance et la durée doivent être positives."))
        t = per100 * dm / 100
        res.interpretation(rf"{_mmss(per100)}\ \text{{/100 m}},\ {_g(dm, 6)}\ \mathrm{{m}}", f"{_mmss(per100)} /100 m, {_g(dm, 6)} m")
        res.add(T("Temps"), item(latex=rf"{_mmss(per100)} \times \frac{{{_g(dm, 6)}}}{{100}} = {_hms(t)}", text=f"{_mmss(per100)} × {_g(dm, 6)}/100 = {_hms(t)}",
                                 caption=T("h:min:s") if t >= 60 else T("min:s")), primary=True)
        res.add(T("Vitesse"), [item(latex=rf"{_g(6 / per100)}\ \mathrm{{km/h}}", text=f"{_g(6 / per100)} km/h"),
                               item(latex=rf"{_g(100 / (per100 * 60), 3)}\ \mathrm{{m/s}}", text=f"{_g(100 / (per100 * 60), 3)} m/s")])
        return True
    # pace from a distance and a time: « allure natation 1500 m en 30 min », "swim pace for 1500 m in 25 minutes"
    mdt = re.search(rf"(\d+(?:\.\d+)?)\s*(m|m[eè]tres?|meters?|km)\s+(?:en|in)\s+{_TIME_RX}", low)
    if mdt:
        dm = float(mdt.group(1)) * (1000 if mdt.group(2) == "km" else 1)
        t = _dur_min(mdt.group(3))
        if dm <= 0 or t <= 0:
            raise ParseError(T("La distance et la durée doivent être positives."))
        per100 = t * 100 / dm
        res.interpretation(r"\text{" + T("%(d)s en %(t)s", d=f"{_g(dm, 6)} m", t=_hms(t)) + "}", T("%(d)s en %(t)s", d=f"{_g(dm, 6)} m", t=_hms(t)))
        res.add(T("Allure"), item(latex=rf"\frac{{{_hms(t)}}}{{{_g(dm / 100, 6)}}} = {_mmss(per100)}\ \text{{/100 m}}", text=f"{_mmss(per100)} /100 m"), primary=True)
        res.add(T("Vitesse"), [item(latex=rf"{_g(6 / per100)}\ \mathrm{{km/h}}", text=f"{_g(6 / per100)} km/h"),
                               item(latex=rf"{_g(100 / (per100 * 60), 3)}\ \mathrm{{m/s}}", text=f"{_g(100 / (per100 * 60), 3)} m/s")])
        return True
    return False


def _vo2_vma(q, low, res):
    if not re.search(r"vo2", low) or re.search(r"cooper|%", low):
        return False
    mv = re.search(rf"\b(?:vma|mas|vvo2\s*max|maximal\s+aerobic\s+speed)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}\s*km/h", low) \
        or re.search(rf"{_NUM}\s*km/h", low)
    if mv:
        vma = float(mv.group(1))
        if not 5 <= vma <= 30:
            raise ParseError(T("VMA invalide (entre 5 et 30 km/h)."))
        vo2 = 3.5 * vma
        res.interpretation(rf"\text{{{pick('VMA', 'MAS')}}} = {_g(vma)}\ \mathrm{{km/h}}", f"{pick('VMA', 'MAS')} = {_g(vma)} km/h")
        res.add(T("VO2max"), item(latex=rf"3.5 \times {_g(vma)} = {_g(vo2)}\ \mathrm{{mL\,kg^{{-1}}\,min^{{-1}}}}", text=f"3.5 × {_g(vma)} = {_g(vo2)} mL/(kg·min)",
                                  caption=T("VO2max ≈ 3,5 × VMA (Léger) : 3,5 mL/(kg·min) par km/h")), primary=True)
        res.add(T("Remarque"), note(T("Estimation : le coût énergétique de la course varie d'un coureur à l'autre.")))
        return True
    mo = re.search(rf"vo2\s*max\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}", low)
    if mo and re.search(r"\bvma\b|\bmas\b|aerobic\s+speed|vitesse", low):
        vo2 = float(mo.group(1))
        if not 15 <= vo2 <= 100:
            raise ParseError(T("VO2max invalide (entre 15 et 100 mL/(kg·min))."))
        vma = vo2 / 3.5
        res.interpretation(rf"\dot V O_2\max = {_g(vo2)}\ \mathrm{{mL\,kg^{{-1}}\,min^{{-1}}}}", f"VO2max = {_g(vo2)} mL/(kg·min)")
        res.add(pick("VMA", "MAS"), [item(latex=rf"\frac{{{_g(vo2)}}}{{3.5}} \approx {_g(vma)}\ \mathrm{{km/h}}", text=f"{_g(vo2)} / 3.5 ≈ {_g(vma)} km/h")]
                + _pace_items(60 / vma), primary=True)
        return True
    return False


# ================================================================== VMA, Cooper, calories, 1RM, body fat

def _vma(q, low, res):
    m = (re.search(rf"\bvma\s*(?:de\s+|=\s*|:\s*)?{_NUM}\s*km/h", low) or re.search(rf"\b(?:mas|vvo2\s*max|maximal\s+aerobic\s+speed)\s*(?:of\s+|=\s*|:\s*)?{_NUM}\s*km/h", low))
    mp = re.search(rf"{_NUM}\s*%", low)
    if not m or not mp:
        return False
    vma, p = float(m.group(1)), float(mp.group(1))
    if vma <= 0 or not 0 < p <= 150:
        return False
    v = vma * p / 100
    per_km = 60 / v
    res.interpretation(rf"\text{{{pick('VMA', 'MAS')}}} = {_g(vma)}\ \mathrm{{km/h}},\ {_g(p)}\,\%", f"{pick('VMA', 'MAS')} = {_g(vma)} km/h, {_g(p)} %")
    res.add(T("Vitesse"), item(latex=rf"{_g(p)}\,\% \times {_g(vma)} = {_g(v)}\ \mathrm{{km/h}}", text=f"{_g(p)} % × {_g(vma)} = {_g(v)} km/h"))
    res.add(T("Allure"), _pace_items(per_km), primary=True)
    pcts = [60, 70, 80, 85, 90, 95, 100]
    tbl = item(latex=r"\begin{array}{r|r|r}\% & \mathrm{km/h} & \text{min/km} \\ \hline " + r" \\ ".join(rf"{k} & {_g(vma * k / 100)} & {_mmss(6000 / (vma * k))}" for k in pcts) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{k} %{colon()}{_g(vma * k / 100)} km/h, {_mmss(6000 / (vma * k))} min/km" for k in pcts))
    res.add(T("Allures d'entraînement"), tbl)
    res.add(T("Repères"), note(T("Endurance fondamentale 60–75 % ; seuil 80–90 % ; fractionné court 95–105 % de la VMA.")))
    return True


def _cooper(q, low, res):
    if not re.search(r"cooper", low):
        return False
    m = re.search(rf"{_NUM}\s*(m|m[eè]tres?|meters?|metres?|km)\b", low)
    if not m:
        raise ParseError(T("Donnez la distance parcourue en 12 minutes, par ex. « test de Cooper 2800 m »."))
    d = float(m.group(1)) * (1000 if m.group(2) == "km" else 1)
    if not 500 < d < 6000:
        raise ParseError(T("Distance du test de Cooper invalide (en mètres, parcourue en 12 minutes)."))
    vo2 = (d - 504.9) / 44.73
    vma = d / 200
    res.interpretation(rf"\text{{{T('test de Cooper')}}}\colon\ d = {_g(d, 6)}\ \mathrm{{m}}\ \text{{{T('en 12 min')}}}", f"{T('test de Cooper')}{colon()}d = {_g(d, 6)} m {T('en 12 min')}")
    res.add(T("Formule"), item(latex=r"\dot V O_2\max = \frac{d - 504.9}{44.73}", text="VO2max = (d − 504.9) / 44.73", caption=T("Cooper (1968), d en mètres")))
    res.add(T("VO2max"), item(latex=rf"\frac{{{_g(d, 6)} - 504.9}}{{44.73}} \approx {vo2:.1f}\ \mathrm{{mL\,kg^{{-1}}\,min^{{-1}}}}", text=f"≈ {vo2:.1f} mL/(kg·min)"), primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"\frac{{{_g(d, 6)}\ \mathrm{{m}}}}{{12\ \mathrm{{min}}}} = {_g(vma)}\ \mathrm{{km/h}}", text=f"{_g(vma)} km/h",
                                       caption=T("vitesse moyenne, proche de la VMA")),
                                  item(latex=rf"3.5 \times {_g(vma)} \approx {3.5 * vma:.1f}\ \mathrm{{mL\,kg^{{-1}}\,min^{{-1}}}}", text=f"3.5 × {_g(vma)} ≈ {3.5 * vma:.1f} mL/(kg·min)",
                                       caption=T("autre estimation : VO2max ≈ 3.5 × VMA (Léger)")),
                                  note(T("Estimation : l'erreur typique est de quelques mL/(kg·min)."))])
    return True


_MET = [  # (regex, MET, FR, EN): Compendium of Physical Activities (Ainsworth et al., 2011)
    (r"cour(?:ir|ant|s|se)|course\s+à\s+pied|footing|jogging|running|run\b|jog", 9.8, "course à pied (≈ 10 km/h)", "running (≈ 10 km/h)"),
    (r"marche\s+rapide|brisk\s+walk", 4.3, "marche rapide (≈ 5.6 km/h)", "brisk walking (≈ 5.6 km/h)"),
    (r"march(?:er|ant|e)|walk(?:ing)?", 3.5, "marche (≈ 5 km/h)", "walking (≈ 5 km/h)"),
    (r"v[ée]lo|cyclisme|p[ée]daler|cycling|biking|bike", 7.5, "vélo (allure modérée)", "cycling (moderate)"),
    (r"nag(?:er|eant)|natation|swim(?:ming)?", 6.0, "natation (modérée)", "swimming (moderate)"),
    (r"yoga", 2.5, "yoga", "yoga"),
    (r"tennis", 7.3, "tennis", "tennis"),
    (r"football|soccer", 7.0, "football", "soccer"),
    (r"danse|dancing", 5.0, "danse", "dancing"),
    (r"corde\s+à\s+sauter|jump(?:ing)?\s+rope|skipping", 11.8, "corde à sauter", "jumping rope"),
    (r"musculation|weight\s+(?:lifting|training)", 5.0, "musculation", "weight training"),
    (r"ski\s+de\s+fond|cross[- ]country\s+ski", 9.0, "ski de fond", "cross-country skiing"),
]
_RUN_MET = [(6.4, 6.0), (8.0, 8.3), (8.4, 9.0), (9.7, 9.8), (10.8, 10.5), (11.3, 11.0), (12.1, 11.5), (12.9, 11.8), (13.8, 12.3), (14.5, 12.8),
            (16.1, 14.5), (17.7, 16.0), (19.3, 19.0)]


def _calories(q, low, res):
    if not re.search(r"calories?|kcal|d[ée]pense\s+[ée]nerg[ée]tique|energy\s+expenditure", low):
        return False
    mdist = re.search(r"(\d+(?:\.\d+)?)\s*(km|kilom[eè]tres?|miles?|mi)\b(?!\s*/)", low)
    if not re.search(r"br[ûu]l[ée]e?s?|d[ée]pens[ée]e?s?|burn(?:ed|t)?|expend|\ben\s+(?:courant|marchant|nageant)|pendant|during|for\s+\d", low) and not mdist:
        return False
    act = next(((met, pick(fr, en), rx) for rx, met, fr, en in _MET if re.search(rx, low)), None)
    mw = re.search(rf"{_NUM}\s*(kg|kilos?|lbs?|pounds?)\b", low)
    mins = 0.0
    for v, u in re.findall(r"(\d+(?:\.\d+)?)\s*(h(?:eures?|ours?|rs?)?|min(?:utes?)?|mn)\b", low):
        mins += float(v) * (60 if u.startswith("h") else 1)
    if act and mw and mins <= 0 and mdist and re.match(r"cour|march", act[2]):
        return _calories_distance(act, mw, mdist, res)
    if not act or not mw or mins <= 0:
        if act and (mw or mins):
            raise ParseError(T("Donnez l'activité, la durée et la masse, par ex. « calories brûlées en courant 30 minutes à 70 kg »."))
        return False
    met, name, rx = act
    kg = float(mw.group(1)) * (0.45359237 if mw.group(2).startswith(("lb", "pound")) else 1)
    ms = re.search(rf"{_NUM}\s*(km/h|mph)", low)
    if ms and rx.startswith("cour"):
        kmh = float(ms.group(1)) * (_MILE if ms.group(2) == "mph" else 1)
        pts = _RUN_MET
        if kmh <= pts[0][0]:
            met = pts[0][1]
        elif kmh >= pts[-1][0]:
            met = pts[-1][1]
        else:
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                if x0 <= kmh <= x1:
                    met = y0 + (y1 - y0) * (kmh - x0) / (x1 - x0)
                    break
        name = pick(f"course à pied ({_g(kmh)} km/h)", f"running ({_g(kmh)} km/h)")
    h = mins / 60
    kcal = met * kg * h
    name_tex = name.replace("≈ ", r"}\approx\text{ ")            # no ≈ inside \text (KaTeX strict mode)
    res.interpretation(rf"\text{{{name_tex}}},\ {_g(mins)}\ \mathrm{{min}},\ {_g(kg)}\ \mathrm{{kg}}", f"{name}, {_g(mins)} min, {_g(kg)} kg")
    res.add(T("Formule"), item(latex=r"E = \text{MET} \times m \times t", text="E = MET × m × t", caption=T("E en kcal, m en kg, t en heures (1 MET ≈ 1 kcal/kg/h)")))
    res.add(T("Dépense énergétique"), [item(latex=rf"{_g(met, 3)} \times {_g(kg)} \times {_g(h)} \approx {kcal:.0f}\ \mathrm{{kcal}}", text=f"≈ {kcal:.0f} kcal"),
                                       item(latex=rf"\approx {kcal * 4.184:.0f}\ \mathrm{{kJ}}", text=f"≈ {kcal * 4.184:.0f} kJ")], primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"\text{{MET}} = {_g(met, 3)}", text=f"MET = {_g(met, 3)}", caption=T("valeur du Compendium des activités physiques (2011)")),
                                  item(latex=rf"({_g(met, 3)} - 1) \times {_g(kg)} \times {_g(h)} \approx {(met - 1) * kg * h:.0f}\ \mathrm{{kcal}}", text=f"≈ {(met - 1) * kg * h:.0f} kcal",
                                       caption=T("dépense nette, sans le métabolisme de repos")),
                                  note(T("Estimation moyenne : la dépense réelle varie de ±20 % selon l'allure, le terrain et la personne."))])
    return True


def _calories_distance(act, mw, mdist, res):
    """Rule of thumb by distance: about 1 kcal per kg and per km running, 0.5 walking, whatever the pace."""
    met, name, rx = act
    kg = float(mw.group(1)) * (0.45359237 if mw.group(2).startswith(("lb", "pound")) else 1)
    km = float(mdist.group(1)) * (_MILE if mdist.group(2).startswith("mi") else 1)
    run = rx.startswith("cour")
    k = 1.0 if run else 0.5
    kcal = k * kg * km
    what = pick("course à pied", "running") if run else pick("marche", "walking")
    dist = f"{_g(km, 6)} km" if not mdist.group(2).startswith("mi") else f"{mdist.group(1)} mi ({_g(km, 4)} km)"
    res.interpretation(rf"\text{{{what}, {dist}}},\ {_g(kg)}\ \mathrm{{kg}}", f"{what}, {dist}, {_g(kg)} kg")
    res.add(T("Formule"), item(latex=rf"E \approx {_g(k)}\ \mathrm{{kcal}} \times m \times d", text=f"E ≈ {_g(k)} kcal × m × d",
                               caption=T("m en kg, d en km")))
    res.add(T("Dépense énergétique"), [item(latex=rf"{_g(k)} \times {_g(kg)} \times {_g(km, 6)} \approx {kcal:.0f}\ \mathrm{{kcal}}", text=f"≈ {kcal:.0f} kcal"),
                                       item(latex=rf"\approx {kcal * 4.184:.0f}\ \mathrm{{kJ}}", text=f"≈ {kcal * 4.184:.0f} kJ")], primary=True)
    res.add(T("Remarque"), note(T("Convention : environ 1 kcal par kilo et par kilomètre en course à pied, 0,5 en marche, presque indépendamment de l'allure "
                                  "(dépense brute, ±20 %).")))
    return True


def _one_rm(q, low, res):
    if not re.search(r"\b1\s*rm\b|\bone[- ]rep(?:etition)?[- ]max(?:imum)?\b|charge\s+maximale|r[ée]p[ée]tition\s+maximale|\bmax\s+(?:bench|squat)", low):
        return False
    mw = re.search(rf"{_NUM}\s*(kg|kilos?|lbs?|pounds?)\b", low)
    mr = re.search(r"(\d+)\s*(?:r[ée]p[ée]titions?|r[ée]ps?|reps?|repetitions?|fois|times)\b|(?<![a-z])[x×]\s*(\d+)\b", low)
    if not mw or not mr:
        raise ParseError(T("Donnez la charge et le nombre de répétitions, par ex. « 1RM 100 kg pour 5 répétitions »."))
    w, unit = float(mw.group(1)), ("lb" if mw.group(2).startswith(("lb", "pound")) else "kg")
    r = int(mr.group(1) or mr.group(2))
    if not 1 <= r <= 30:
        raise ParseError(T("Nombre de répétitions invalide."))
    epley = w * (1 + r / 30) if r > 1 else w
    brzycki = w * 36 / (37 - r)
    lombardi = w * r ** 0.1
    res.interpretation(rf"{_g(w, 6)}\ \mathrm{{{unit}}} \times {r}\ \text{{{T('répétitions')}}}", f"{_g(w, 6)} {unit} × {r} {T('répétitions')}")
    res.add(T("Formule"), item(latex=r"1RM = w \left(1 + \frac{r}{30}\right)", text="1RM = w (1 + r/30)", caption=T("formule d'Epley")))
    res.add(T("1RM estimée"), item(latex=rf"{_g(w, 6)} \left(1 + \frac{{{r}}}{{30}}\right) \approx {epley:.1f}\ \mathrm{{{unit}}}", text=f"≈ {epley:.1f} {unit}"), primary=True)
    res.add(T("Autres formules"), [item(latex=rf"{_g(w, 6)} \times \frac{{36}}{{37 - {r}}} \approx {brzycki:.1f}\ \mathrm{{{unit}}}", text=f"≈ {brzycki:.1f} {unit}", caption=T("Brzycki")),
                                   item(latex=rf"{_g(w, 6)} \times {r}^{{0.1}} \approx {lombardi:.1f}\ \mathrm{{{unit}}}", text=f"≈ {lombardi:.1f} {unit}", caption=T("Lombardi")),
                                   note(T("Fiable jusqu'à une dizaine de répétitions ; au-delà, les formules divergent."))])
    pct = [(100, 1), (95, 2), (90, 4), (85, 6), (80, 8), (75, 10), (70, 12)]
    tbl = item(latex=r"\begin{array}{r|r|r}\%\ 1RM & \text{" + unit + r"} & \text{" + T("répétitions") + r"} \\ \hline "
               + r" \\ ".join(rf"{p} & {epley * p / 100:.1f} & \approx {n}" for p, n in pct) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{p} %{colon()}{epley * p / 100:.1f} {unit} × {n}" for p, n in pct))
    res.add(T("Charges d'entraînement"), tbl)
    return True


def _body_fat(q, low, res):
    if not re.search(r"masse\s+grasse|taux\s+de\s+graisse|pourcentage\s+de\s+graisse|body\s+fat|deurenberg", low):
        return False
    mb = re.search(rf"\b(?:imc|bmi)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_NUM}", low)
    bmi = float(mb.group(1)) if mb else None
    if bmi is None:
        mw = re.search(rf"{_NUM}\s*kg\b", low)
        mh = re.search(r"(\d(?:\.\d+)?)\s*m\b(?!\w)|(\d{3})\s*cm\b", low)
        if mw and mh:
            h = float(mh.group(1)) if mh.group(1) else float(mh.group(2)) / 100
            bmi = float(mw.group(1)) / h ** 2
    ma = re.search(r"(\d+)\s*(?:ans|years?|yo\b|-year-old)|(?:[âa]ge|aged?)\s*(?:de\s+|of\s+|=\s*)?(\d+)", low)
    male = re.search(r"\bhomme\b|\bmasculin\b|\bmale\b|\bman\b|\bmen\b", low)
    female = re.search(r"\bfemme\b|\bf[ée]minin\b|\bfemale\b|\bwoman\b|\bwomen\b", low)
    if bmi is None or not ma or not (male or female):
        if not re.search(r"\d", low):
            return False
        raise ParseError(T("Donnez l'IMC (ou la masse et la taille), l'âge et le sexe, par ex. « masse grasse IMC 24 homme 30 ans »."))
    age = int(ma.group(1) or ma.group(2))
    s = 1 if male else 0
    bf = 1.2 * bmi + 0.23 * age - 10.8 * s - 5.4
    sex_txt = pick("homme", "male") if s else pick("femme", "female")
    res.interpretation(rf"\text{{{pick('IMC', 'BMI')}}} = {_g(bmi)},\ {age}\ \text{{{T('ans')}}},\ \text{{{sex_txt}}}", f"{pick('IMC', 'BMI')} = {_g(bmi)}, {age} {T('ans')}, {sex_txt}")
    res.add(T("Formule"), item(latex=r"\%\,MG = 1.2\,\text{IMC} + 0.23\,\text{âge} - 10.8\,s - 5.4" if pick(True, False) else r"\%\,BF = 1.2\,\text{BMI} + 0.23\,\text{age} - 10.8\,s - 5.4",
                               text=pick("% MG = 1.2 IMC + 0.23 âge − 10.8 s − 5.4", "% BF = 1.2 BMI + 0.23 age − 10.8 s − 5.4"),
                               caption=T("Deurenberg (1991) ; s = 1 pour un homme, 0 pour une femme")))
    res.add(T("Masse grasse"), item(latex=rf"1.2 \times {_g(bmi)} + 0.23 \times {age} - 10.8 \times {s} - 5.4 \approx {bf:.1f}\,\%", text=f"≈ {bf:.1f} %"), primary=True)
    res.add(T("Remarques"), [note(T("Repères adultes : environ 10–20 % chez l'homme et 20–30 % chez la femme.")),
                             note(T("Estimation statistique (erreur typique ≈ 4 points), peu fiable chez les sportifs musclés et les enfants."))])
    return True


# ================================================================== dispatcher

_CUE = re.compile(r"allure|\bpace\b|vitesse|speed|marathon|\b(?:5|10)\s*k\b|\bvma\b|\bmas\b|vo2|cooper|calorie|kcal|d[ée]pense|energy\s+expenditure|"
                  r"\b1\s*rm\b|one[- ]rep|r[ée]p[ée]tition|charge\s+maximale|masse\s+grasse|graisse|body\s+fat|deurenberg|min/km|min/mi|"
                  r"\btemps\b|\btime\b|riegel|pr[ée]di|predict|swim|natation|nag(?:e|er|eant)\b|how\s+long|how\s+fast", re.I)


def handle_sport(q, res):
    low = q.lower().replace("’", "'").strip()
    if not _CUE.search(low):
        return False
    for sub in (_riegel, _swim, _avg_speed, _pace_for, _speed_from_pace, _pace_from_speed, _race_time, _vma, _cooper, _vo2_vma, _calories,
                _one_rm, _body_fat):
        if sub(q, low, res):
            return True
    return False
