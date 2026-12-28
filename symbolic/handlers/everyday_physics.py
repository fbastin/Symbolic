"""Everyday physics and travel: speed of sound at a temperature, boiling point of water at an altitude, altitude from
pressure, distance to the horizon, stopping distance, flight time, filling time, electric car charging, solar panel
output, shower water and energy."""

from __future__ import annotations

import datetime as dt
import math
import re

from .. import geo
from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import note
from .home import _eq, _t
from .home import _f as _f_home


def _f(x, sig=4):
    """Like home._f, but whole numbers past 10 000 stay plain (40000, not 40000.00)."""
    if abs(x) >= 1e4:
        return str(round(x))
    return _f_home(x, sig)

_NUM = r"(\d+(?:\.\d+)?)"


def _temp_c(value, unit):
    v = float(value)
    return (v - 32) * 5 / 9 if unit and unit.lower().endswith("f") else v


# ================================================================== air and water

def _sound(low, res):
    m = re.search(rf"(?:vitesse\s+du\s+son|celerite\s+du\s+son|speed\s+of\s+sound)\s+(?:dans\s+l'air\s+|in\s+air\s+)?(?:a|at|pour|for)\s+(-?\d+(?:\.\d+)?)\s*(°\s*[cf]|degres|degrees|c|f)\b", low)
    if not m:
        return False
    tc = _temp_c(m.group(1), m.group(2).replace("°", "").strip())
    if tc <= -273.15:
        raise ParseError(T("Température au-dessus du zéro absolu (−273,15 °C)."))
    c = 331.3 * math.sqrt(1 + tc / 273.15)
    res.interpretation(rf"T = {_f(tc)}\ ^\circ\text{{C}}", f"T = {_f(tc)} °C")
    res.add(T("Vitesse du son dans l'air sec"), [
        _eq(rf"c = 331.3\sqrt{{1 + \frac{{{_f(tc)}}}{{273.15}}}} = {_f(c)}\ \text{{m/s}}", f"c = 331.3 √(1 + {_f(tc)}/273.15) = {_f(c)} m/s"),
        _eq(rf"{_f(c * 3.6)}\ \text{{km/h}} = {_f(c / 0.44704)}\ \text{{mph}}", f"{_f(c * 3.6)} km/h = {_f(c / 0.44704)} mph")], primary=True)
    res.add(T("Orage"), note(T("Le son parcourt environ 1 km en %(s)s s : comptez les secondes entre l'éclair et le tonnerre, "
                               "divisez par %(s)s pour avoir la distance en km.", s=_f(1000 / c, 2))))
    return True


def _pressure_at(h):
    """Standard atmosphere (troposphere), hPa."""
    return 1013.25 * (1 - 2.25577e-5 * h) ** 5.25588


def _boil_at(p_hpa):
    """Boiling point of water (°C) at a pressure, Antoine equation (1 to 100 °C range)."""
    mmhg = p_hpa * 0.750062
    return 1730.63 / (8.07131 - math.log10(mmhg)) - 233.426


def _alt_m(value, unit):
    return float(value) * (0.3048 if unit in ("ft", "feet", "pieds") else 1)


def _boiling(low, res):
    m = re.search(rf"(?:point|temperature)\s+d'ebullition\s+de\s+l'eau\s+(?:a|en)\s+(?:une\s+altitude\s+de\s+)?{_NUM}\s*(m|ft|feet|pieds)\b"
                  rf"|boiling\s+(?:point|temperature)\s+of\s+water\s+at\s+{_NUM}\s*(m|ft|feet)\b"
                  rf"|(?:l'eau\s+bout\s+a\s+quelle\s+temperature|ebullition)\s+(?:a\s+)?{_NUM}\s*(m|ft|pieds)\b", low)
    if not m:
        return False
    g = [x for x in m.groups() if x]
    h = _alt_m(g[0], g[1])
    if not -400 <= h <= 11000:
        raise ParseError(T("Altitude entre −400 et 11 000 m (troposphère)."))
    p = _pressure_at(h)
    tb = _boil_at(p)
    res.interpretation(rf"h = {_f(h)}\ \text{{m}}", f"h = {_f(h)} m")
    res.add(T("Point d'ébullition de l'eau"), [_eq(rf"T_{{eb}} \approx {_f(tb, 3)}\ ^\circ\text{{C}} = {_f(tb * 9 / 5 + 32, 3)}\ ^\circ\text{{F}}",
                                                   f"T ≈ {_f(tb, 3)} °C = {_f(tb * 9 / 5 + 32, 3)} °F")], primary=True)
    res.add(T("Pression atmosphérique"), _eq(rf"p = 1013.25\,(1 - 2.25577 \times 10^{{-5}} \times {_f(h)})^{{5.256}} = {_f(p)}\ \text{{hPa}}",
                                             f"p = 1013.25 (1 − 2.25577e-5 × {_f(h)})^5.256 = {_f(p)} hPa"))
    res.add(T("Remarque"), note(T("Atmosphère normalisée et équation d'Antoine ; la météo du jour déplace le résultat d'environ 1 °C. "
                                  "L'eau bout environ 1 °C plus bas tous les 300 m : les pâtes cuisent plus lentement en montagne.")))
    return True


def _altitude(low, res):
    m = re.search(rf"(?:altitude\s+(?:pression\s+|pour\s+une\s+pression\s+de\s+|a\s+)?|pressure\s+altitude\s+(?:for\s+)?|altitude\s+(?:at|for)\s+)"
                  rf"{_NUM}\s*(hpa|mbar|mb|kpa|inhg|bar)\b", low)
    if not m:
        return False
    v, u = float(m.group(1)), m.group(2)
    p = v * {"hpa": 1, "mbar": 1, "mb": 1, "kpa": 10, "inhg": 33.8639, "bar": 1000}[u]
    if not 200 <= p <= 1100:
        raise ParseError(T("Pression entre 200 et 1 100 hPa."))
    h = 44330.8 * (1 - (p / 1013.25) ** 0.190263)
    res.interpretation(rf"p = {_f(p)}\ \text{{hPa}}", f"p = {_f(p)} hPa")
    res.add(T("Altitude (atmosphère normalisée)"), [
        _eq(rf"h = 44330.8\left(1 - \left(\frac{{{_f(p)}}}{{1013.25}}\right)^{{0.1903}}\right) = {_f(h, 4)}\ \text{{m}}",
            f"h = 44330.8 (1 − ({_f(p)}/1013.25)^0.1903) = {_f(h, 4)} m"),
        _t(T("soit %(f)s pieds", f=_f(h / 0.3048, 4)))], primary=True)
    res.add(T("Remarque"), note(T("C'est l'altitude-pression des altimètres : 15 °C et 1013,25 hPa au niveau de la mer. "
                                  "Repères : 850 hPa ≈ 1 500 m, 700 hPa ≈ 3 000 m, 500 hPa ≈ 5 500 m.")))
    return True


def _horizon(low, res):
    m = re.search(rf"(?:distance\s+(?:de\s+visibilite\s+)?(?:de\s+|a\s+)?l'horizon|horizon\s+distance|how\s+far\s+(?:is|away\s+is)\s+the\s+horizon|"
                  rf"distance\s+to\s+(?:the\s+)?horizon)\s+(?:a|from|at|pour|depuis|for|de)?\s*(?:une\s+hauteur\s+de\s+|a\s+height\s+of\s+)?{_NUM}\s*(m|ft|feet|km)\b", low)
    if not m:
        return False
    h = float(m.group(1)) * {"m": 1, "ft": 0.3048, "feet": 0.3048, "km": 1000}[m.group(2)]
    if h <= 0:
        return False
    R = geo.R_EARTH_KM * 1000
    d = math.sqrt(2 * R * h + h * h) / 1000
    dr = 3.86 * math.sqrt(h)
    res.interpretation(rf"h = {_f(h)}\ \text{{m}}", f"h = {_f(h)} m")
    res.add(T("Distance de l'horizon"), [_eq(rf"d = \sqrt{{2Rh + h^2}} = {_f(d)}\ \text{{km}}", f"d = √(2Rh + h²) = {_f(d)} km",
                                             caption=T("géométrique, R = %(r)s km", r=_f(geo.R_EARTH_KM))),
                                         _t(T("avec la réfraction : environ %(d)s km", d=_f(dr))),
                                         _t(T("soit %(mi)s milles", mi=_f(d / 1.609344)))], primary=True)
    res.add(T("Règle pratique"), note(T("d ≈ 3,57 √h km (h en mètres), 3,86 √h avec la réfraction ; un objet de hauteur H se voit de "
                                        "3,57 (√h + √H) km.")))
    return True


# ================================================================== cars and roads

def _stopping(low, res):
    m = re.search(rf"(?:distance\s+d'arret|distance\s+de\s+freinage|stopping\s+distance|braking\s+distance)\s+(?:a|at|pour|for)?\s*{_NUM}\s*(km/h|kmh|mph)", low)
    if not m:
        return False
    v_in, unit = float(m.group(1)), m.group(2)
    v = v_in / 3.6 if unit != "mph" else v_in * 0.44704
    if not 0 < v < 100:
        raise ParseError(T("Vitesse entre 0 et 360 km/h."))
    wet = bool(re.search(r"mouille|pluie|wet|rain", low))
    mu = 0.5 if wet else 0.8
    t_r = 1.0
    react = v * t_r
    brake = v * v / (2 * mu * 9.81)
    total = react + brake
    imperial = unit == "mph"
    ft = (lambda x: f"{_f(x / 0.3048, 3)} ft") if imperial else (lambda x: f"{_f(x, 3)} m")
    res.interpretation(rf"v = {_f(v_in)}\ \text{{{unit}}} = {_f(v)}\ \text{{m/s}},\ \mu = {mu}", f"v = {_f(v_in)} {unit} = {_f(v)} m/s, μ = {mu}")
    res.add(T("Distance d'arrêt"), [_eq(rf"v\,t_r + \frac{{v^2}}{{2\mu g}} = {_f(react, 3)} + {_f(brake, 3)} = {_f(total, 3)}\ \text{{m}}",
                                        f"v t + v²/(2μg) = {_f(react, 3)} + {_f(brake, 3)} = {_f(total, 3)} m"),
                                    _t(T("réaction (1 s) : %(r)s ; freinage : %(b)s", r=ft(react), b=ft(brake)))]
            + ([_t(T("total : %(t)s", t=ft(total)))] if imperial else []), primary=True)
    lines = [note(T("Route sèche μ = 0,8, mouillée μ = 0,5 (ajoutez « sur route mouillée ») ; temps de réaction 1 s, souvent 2 s en réalité."))]
    if unit != "mph":
        k = v_in / 10
        lines.append(note(T("Règle du code de la route : freinage ≈ (V/10)² = %(d)s m sur sol sec, réaction ≈ 3 × V/10 = %(r)s m.",
                            d=_f(k * k, 3), r=_f(3 * k, 3))))
    res.add(T("Remarques"), lines)
    return True


def _ev_charge(low, res):
    if not re.search(r"recharg|charge|charging", low) or not re.search(r"voiture|vehicule|ev\b|electri|batterie|battery|car\b", low):
        return False
    me = re.search(rf"{_NUM}\s*kwh", low)
    mp = re.search(rf"{_NUM}\s*kw\b(?!h)", low)
    if not (me and mp):
        return False
    E, P = float(me.group(1)), float(mp.group(1))
    if E <= 0 or P <= 0:
        return False
    rng = re.search(r"(?:de|from)\s+(\d+)\s*%\s*(?:a|to|jusqu'a)\s+(\d+)\s*%", low)
    a, b = (int(rng.group(1)), int(rng.group(2))) if rng else (0, 100)
    if not 0 <= a < b <= 100:
        raise ParseError(T("Donnez un niveau de départ inférieur au niveau d'arrivée, entre 0 et 100 %."))
    eff = 0.9
    need = E * (b - a) / 100
    hours = need / (P * eff)
    hh, mm = int(hours), round((hours - int(hours)) * 60)
    if mm == 60:
        hh, mm = hh + 1, 0
    res.interpretation(rf"{_f(E)}\ \text{{kWh}},\ {_f(P)}\ \text{{kW}},\ {a} \to {b}\,\%", f"{_f(E)} kWh, {_f(P)} kW, {a} → {b} %")
    res.add(T("Durée de recharge"), _eq(rf"\frac{{{_f(E)} \times {_f((b - a) / 100)}}}{{{_f(P)} \times 0.9}} = {_f(hours, 3)}\ \text{{h}}",
                                        f"{_f(E)} × {_f((b - a) / 100)} / ({_f(P)} × 0.9) = {_f(hours, 3)} h", caption=f"{hh} h {mm:02d}"), primary=True)
    res.add(T("Remarques"), [note(T("Rendement de charge supposé : 90 %. Au-delà de 80 %, la charge ralentit nettement ; "
                                    "sur borne rapide, la puissance réelle dépend surtout de la voiture.")),
                             note(T("Énergie prise au réseau : %(k)s kWh.", k=_f(need / eff, 3)))])
    return True


# ================================================================== travel

def _flight(low, res):
    m = re.search(r"(?:temps|duree)\s+de\s+vol\s+(?:entre\s+|de\s+)?(.+?)\s+(?:et|a|-|vers)\s+(.+)$|(?:flight\s+time|flight\s+duration|how\s+long\s+is\s+the\s+flight)"
                  r"\s+(?:between\s+|from\s+)?(.+?)\s+(?:and|to|-)\s+(.+)$", low)
    if not m:
        m = re.search(r"(?:temps|duree)\s+de\s+vol\s+(\S+(?:\s+\S+)?)\s+(\S+(?:\s+\S+)?)$", low)
    if not m:
        return False
    a, b = [x for x in m.groups() if x][:2]
    ia, _ = geo.find_city(a.strip())
    ib, _ = geo.find_city(b.strip())
    if ia is None or ib is None or ia == ib:
        # « temps de vol Paris New York »: try every split of the words
        words = (a + " " + b).split()
        for k in range(1, len(words)):
            ia, _ = geo.find_city(" ".join(words[:k]))
            ib, _ = geo.find_city(" ".join(words[k:]))
            if ia is not None and ib is not None and ia != ib:
                break
        else:
            return False
    ca, cb = geo.places()["cities"][ia], geo.places()["cities"][ib]
    d = geo.haversine_km(ca[3], ca[4], cb[3], cb[4])[0]
    if d < 150:
        return False
    hours = d / 850 + 0.5
    hh, mm = int(hours), int(round((hours - int(hours)) * 60 / 5) * 5)
    if mm == 60:
        hh, mm = hh + 1, 0
    lang = pick("fr", "en")
    na, nb = geo.city_name(ia, lang), geo.city_name(ib, lang)
    res.interpretation(rf"\text{{{na} → {nb}}}", f"{na} → {nb}")
    res.add(T("Durée de vol estimée"), [_eq(rf"\frac{{{_f(d, 4)}\ \text{{km}}}}{{850\ \text{{km/h}}}} + 0.5\ \text{{h}} \approx {_f(hours, 3)}\ \text{{h}}",
                                            f"{_f(d, 4)} km / 850 km/h + 0.5 h ≈ {_f(hours, 3)} h", caption=f"≈ {hh} h {mm:02d}")], primary=True)
    from .ephemerides import _time_zone, _zone
    za, zb = _zone(_time_zone(ia)[0]), _zone(_time_zone(ib)[0])
    if za and zb:
        now = dt.datetime.now(dt.timezone.utc)
        res.volatile = True              # summer time depends on today
        diff = (now.astimezone(zb).utcoffset() - now.astimezone(za).utcoffset()).total_seconds() / 3600
        res.add(T("Décalage horaire"), _t(T("%(b)s : %(d)s h par rapport à %(a)s", b=nb, a=na, d=("+" if diff >= 0 else "−") + _f(abs(diff)))))
    res.add(T("Remarque"), note(T("Distance orthodromique, vitesse de croisière moyenne 850 km/h, plus 30 min pour le décollage et "
                                  "l'atterrissage. Les vents d'ouest rallongent les vols vers l'ouest et raccourcissent les vols vers l'est.")))
    return True


# ================================================================== water and energy at home

def _fill(low, res):
    mv = re.search(rf"{_NUM}\s*(l|litres?|liters?|m3|m\^3|m³|gal|gallons?)\b", low)
    mr = re.search(rf"{_NUM}\s*(l|litres?|liters?|m3|m\^3|m³|gal|gallons?)\s*(?:/|par|per)\s*(min|minute|h|heure|hour|s)\b", low)
    if not (mv and mr) or mv.start() == mr.start():
        return False
    if not re.search(r"remplir|vider|fill|empty|drain|temps|how\s+long|duree", low):
        return False
    to_l = {"l": 1, "litre": 1, "litres": 1, "liter": 1, "liters": 1, "m3": 1000, "m^3": 1000, "m³": 1000, "gal": 3.785411784, "gallon": 3.785411784,
            "gallons": 3.785411784}
    V = float(mv.group(1)) * to_l[mv.group(2)]
    rate_l_s = float(mr.group(1)) * to_l[mr.group(2)] / {"s": 1, "min": 60, "minute": 60, "h": 3600, "heure": 3600, "hour": 3600}[mr.group(3)]
    if V <= 0 or rate_l_s <= 0:
        return False
    secs = V / rate_l_s
    h, rem = divmod(round(secs), 3600)
    mi, s = divmod(rem, 60)
    human = (f"{h} h {mi:02d} min" if h else f"{mi} min {s:02d} s")
    res.interpretation(rf"V = {_f(V)}\ \text{{L}},\ Q = {_f(rate_l_s * 60)}\ \text{{L/min}}", f"V = {_f(V)} L, Q = {_f(rate_l_s * 60)} L/min")
    if secs >= 7200:            # big volumes: litres per hour and hours
        q_h = rate_l_s * 3600
        res.add(T("Durée"), _eq(rf"t = \frac{{V}}{{Q}} = \frac{{{_f(V)}\ \text{{L}}}}{{{_f(q_h)}\ \text{{L/h}}}} = {_f(secs / 3600)}\ \text{{h}}",
                                f"t = V/Q = {_f(V)} L / {_f(q_h)} L/h = {_f(secs / 3600)} h", caption=human), primary=True)
    else:
        res.add(T("Durée"), _eq(rf"t = \frac{{V}}{{Q}} = \frac{{{_f(V)}}}{{{_f(rate_l_s * 60)}}} = {_f(secs / 60)}\ \text{{min}}",
                                f"t = V/Q = {_f(V)} / {_f(rate_l_s * 60)} = {_f(secs / 60)} min", caption=human), primary=True)
    return True


def _solar(low, res):
    if not re.search(r"solaire|solar|photovolta|\bpv\b", low):
        return False
    mk = re.search(rf"{_NUM}\s*(kwc|kwp|wc|wp|kw|w)\b", low)
    if not mk:
        return False
    P = float(mk.group(1)) * (1 if mk.group(2).startswith("k") else 0.001)       # kWc
    if P <= 0:
        return False
    mh = re.search(rf"{_NUM}\s*(?:h|heures?|hours?)\s*(?:de\s+soleil|d'ensoleillement|(?:of\s+)?(?:peak\s+)?sun(?:\s*hours?)?)|{_NUM}\s*(?:peak\s+)?sun\s+hours?", low)
    pr = 0.8
    res.interpretation(rf"P_c = {_f(P)}\ \text{{kWc}}", f"Pc = {_f(P)} kWc")
    if mh:
        hsun = float(mh.group(1) or mh.group(2))
        day = P * hsun * pr
        res.add(T("Production par jour"), _eq(rf"{_f(P)}\ \text{{kW}} \times {_f(hsun)}\ \text{{h}} \times 0.8 = {_f(day, 3)}\ \text{{kWh}}",
                                              f"{_f(P)} kW × {_f(hsun)} h × 0.8 = {_f(day, 3)} kWh"), primary=True)
        res.add(T("Par an"), _t(T("environ %(y)s kWh", y=_f(day * 365, 3))))
    else:
        lo, mid, hi = P * 1000, P * 1200, P * 1400
        res.add(T("Production annuelle estimée"), [_eq(rf"{_f(P)}\ \text{{kWc}} \times 1200\ \text{{kWh/kWc}} \approx {_f(mid, 4)}\ \text{{kWh/an}}",
                                                       f"{_f(P)} kWc × 1200 kWh/kWc ≈ {_f(mid, 4)} kWh/an"),
                                                   _t(T("de %(lo)s (nord de la France) à %(hi)s kWh (sud)", lo=_f(lo, 4), hi=_f(hi, 4)))], primary=True)
    res.add(T("Remarques"), [note(T("Ratio de performance 0,8 (onduleur, chaleur, câbles, salissures). Productible en France : "
                                    "environ 1 000 kWh/kWc/an au nord, 1 400 au sud, orientation sud, inclinaison 30°."))])
    return True


def _shower(low, res):
    m = re.search(rf"(?:douche|shower)\D*?{_NUM}\s*(?:min|minutes?)\b|{_NUM}\s*(?:min|minutes?)\s+(?:de\s+)?(?:douche|shower)", low)
    if not m:
        return False
    mins = float(m.group(1) or m.group(2))
    mr = re.search(rf"{_NUM}\s*(?:l|litres?|liters?)\s*/\s*min", low)
    rate = float(mr.group(1)) if mr else (8 if re.search(r"eco|economique|low[- ]flow", low) else 12)
    litres = mins * rate
    kwh = litres * 4.186 * (38 - 12) / 3600
    res.interpretation(rf"{_f(mins)}\ \text{{min}},\ {_f(rate)}\ \text{{L/min}}", f"{_f(mins)} min, {_f(rate)} L/min")
    res.add(T("Eau"), _eq(rf"{_f(mins)} \times {_f(rate)} = {_f(litres)}\ \text{{L}}", f"{_f(mins)} × {_f(rate)} = {_f(litres)} L"), primary=True)
    res.add(T("Énergie pour chauffer l'eau"), _eq(rf"\frac{{{_f(litres)} \times 4.186 \times (38 - 12)}}{{3600}} = {_f(kwh, 3)}\ \text{{kWh}}",
                                                  f"{_f(litres)} × 4.186 × (38 − 12) / 3600 = {_f(kwh, 3)} kWh",
                                                  caption=T("de 12 à 38 °C, sans pertes")))
    res.add(T("Remarque"), note(T("Pommeau classique : 12 à 15 L/min ; économique : 6 à 8 L/min (précisez « 8 L/min »). "
                                  "Un bain consomme 150 à 200 L.")))
    return True


_CUE = re.compile(r"son|sound|ebullition|boiling|bout|altitude|horizon|arret|freinage|stopping|braking|recharg|charg|vol\b|flight|"
                  r"remplir|vider|fill|empty|drain|solaire|solar|photovolta|douche|shower")


def handle_everyday_physics(q, res):
    low = re.sub(r"\s+", " ", strip_accents(q.lower().replace("’", "'"))).strip().rstrip("?").strip()
    if not _CUE.search(low):
        return False
    for f in (_sound, _boiling, _altitude, _horizon, _stopping, _ev_charge, _flight, _shower, _fill, _solar):
        if f(low, res):
            return True
    return False
