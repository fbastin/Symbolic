"""Sport and health: speed from a running pace and back, race times at a pace, training pace from the maximal aerobic
speed (VMA), VO2max from the Cooper test, calories burned (MET), one-repetition maximum, body fat from the BMI
(Deurenberg). Heart rate zones live with the maximum heart rate in biology.py; the pace of a race in everyday.py."""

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
    m = (re.fullmatch(r"(?:le\s+)?temps\s+(?:d'un|d'une|du|pour\s+(?:un|une|le)|pour|de|sur)\s+(.+?)\s+(?:à|a|en\s+courant\s+à|au\s+rythme\s+de)\s+(.+)", low)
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
    if not re.search(r"br[ûu]l[ée]e?s?|d[ée]pens[ée]e?s?|burn(?:ed|t)?|expend|\ben\s+(?:courant|marchant|nageant)|pendant|during|for\s+\d", low):
        return False
    act = next(((met, pick(fr, en), rx) for rx, met, fr, en in _MET if re.search(rx, low)), None)
    mw = re.search(rf"{_NUM}\s*(kg|kilos?|lbs?|pounds?)\b", low)
    mins = 0.0
    for v, u in re.findall(r"(\d+(?:\.\d+)?)\s*(h(?:eures?|ours?|rs?)?|min(?:utes?)?|mn)\b", low):
        mins += float(v) * (60 if u.startswith("h") else 1)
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
    res.interpretation(rf"\text{{{name}}},\ {_g(mins)}\ \mathrm{{min}},\ {_g(kg)}\ \mathrm{{kg}}", f"{name}, {_g(mins)} min, {_g(kg)} kg")
    res.add(T("Formule"), item(latex=r"E = \text{MET} \times m \times t", text="E = MET × m × t", caption=T("E en kcal, m en kg, t en heures (1 MET ≈ 1 kcal/kg/h)")))
    res.add(T("Dépense énergétique"), [item(latex=rf"{_g(met, 3)} \times {_g(kg)} \times {_g(h)} \approx {kcal:.0f}\ \mathrm{{kcal}}", text=f"≈ {kcal:.0f} kcal"),
                                       item(latex=rf"\approx {kcal * 4.184:.0f}\ \mathrm{{kJ}}", text=f"≈ {kcal * 4.184:.0f} kJ")], primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"\text{{MET}} = {_g(met, 3)}", text=f"MET = {_g(met, 3)}", caption=T("valeur du Compendium des activités physiques (2011)")),
                                  item(latex=rf"({_g(met, 3)} - 1) \times {_g(kg)} \times {_g(h)} \approx {(met - 1) * kg * h:.0f}\ \mathrm{{kcal}}", text=f"≈ {(met - 1) * kg * h:.0f} kcal",
                                       caption=T("dépense nette, sans le métabolisme de repos")),
                                  note(T("Estimation moyenne : la dépense réelle varie de ±20 % selon l'allure, le terrain et la personne."))])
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
                  r"\btemps\b|\btime\b", re.I)


def handle_sport(q, res):
    low = q.lower().replace("’", "'").strip()
    if not _CUE.search(low):
        return False
    for sub in (_speed_from_pace, _pace_from_speed, _race_time, _vma, _cooper, _calories, _one_rm, _body_fat):
        if sub(q, low, res):
            return True
    return False
