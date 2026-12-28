"""Weather: dew point and relative humidity (Magnus), heat index (NWS) and humidex, wind chill, Beaufort scale,
standard atmosphere (pressure at an altitude, altitude of a pressure) and temperature at an altitude (6.5 K/km)."""

from __future__ import annotations

import math
import re

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note

_NUM = r"(-?\d+(?:\.\d+)?)"
# a temperature: « 25 °C », « 25° C », « 77 F », "25 C", « -10 °C », « 25 degrés Celsius »
_TEMP = r"(-?\d+(?:\.\d+)?)\s*(?:°\s*|degr[ée]s?\s+|degrees?\s+)?(c|f|celsius|fahrenheit)\b"
_A, _B = 17.62, 243.12          # Magnus coefficients over water (Sonntag 1990, WMO), T in °C


def _g(v, d=4):
    s = f"{v:.{d}g}"
    return s.replace("e+0", "e").replace("e-0", "e-") if "e" in s else s


def _c(v, unit):
    return (v - 32) * 5 / 9 if unit.lower().startswith("f") else v


def _temps(low):
    """Every temperature of the query in °C, with the unit used."""
    return [(_c(float(v), u), "F" if u.lower().startswith("f") else "C", m.start()) for m in re.finditer(_TEMP, low) for v, u in [m.groups()]]


def _deg(v, unit="C", d=4):
    """(LaTeX, text) of a temperature."""
    return rf"{_g(v, d)}\,{{}}^\circ\mathrm{{{unit}}}", f"{_g(v, d)} °{unit}"


def _magnus_es(t):
    return 6.112 * math.exp(_A * t / (_B + t))


# ================================================================== humidity

def _dew_point(q, low, res):
    if not re.search(r"point\s+de\s+ros[ée]e|dew\s*point|temp[ée]rature\s+de\s+ros[ée]e", low) or "humidex" in low:
        return False
    temps = _temps(low)
    mh = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
    if re.search(r"humidit[ée]\s+relative\s+(?:à|a|pour|avec)|relative\s+humidity\s+(?:at|for|with)|^(?:l')?humidit[ée]|^(?:the\s+)?(?:relative\s+)?humidity", low) and len(temps) >= 2 and not mh:
        return _rh_from_dew(low, temps, res)
    if not temps or not mh:
        raise ParseError(T("Donnez la température et l'humidité relative, par ex. « point de rosée à 25 °C et 60 % d'humidité »."))
    t, unit, _ = temps[0]
    rh = float(mh.group(1))
    if not 0 < rh <= 100:
        raise ParseError(T("L'humidité relative doit être comprise entre 0 et 100 %."))
    gamma = math.log(rh / 100) + _A * t / (_B + t)
    td = _B * gamma / (_A - gamma)
    es = _magnus_es(t)
    e = es * rh / 100
    tl, tt = _deg(t)
    res.interpretation(rf"T = {_deg(t)[0]},\ HR = {_g(rh)}\,\%" if pick(True, False) else rf"T = {_deg(t)[0]},\ RH = {_g(rh)}\,\%",
                       f"T = {tt}, {pick('HR', 'RH')} = {_g(rh)}{pick(' %', '%')}")
    res.add(T("Formule"), item(latex=rf"\gamma = \ln\frac{{HR}}{{100}} + \frac{{a T}}{{b + T}},\quad T_d = \frac{{b\,\gamma}}{{a - \gamma}}".replace("HR", pick("HR", "RH")),
                               text=f"γ = ln({pick('HR', 'RH')}/100) + a T/(b + T), Td = b γ/(a − γ)",
                               caption=T("formule de Magnus, a = 17.62, b = 243.12 °C (valable de −45 à 60 °C)")))
    res.add(T("Point de rosée"), [item(latex=rf"\gamma \approx {gamma:.4f},\quad T_d \approx {_deg(td, 'C', 3)[0]}", text=f"Td ≈ {_deg(td, 'C', 3)[1]}")]
            + ([item(latex=rf"\approx {_deg(td * 9 / 5 + 32, 'F', 3)[0]}", text=f"≈ {_deg(td * 9 / 5 + 32, 'F', 3)[1]}")] if unit == "F" else []), primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"e_s = 6.112\,e^{{aT/(b+T)}} \approx {es:.2f}\ \mathrm{{hPa}}", text=f"es ≈ {es:.2f} hPa", caption=T("pression de vapeur saturante")),
                                  item(latex=rf"e = e_s \times {_g(rh / 100)} \approx {e:.2f}\ \mathrm{{hPa}}", text=f"e ≈ {e:.2f} hPa", caption=T("pression de vapeur")),
                                  item(latex=rf"\rho_v = \frac{{216.7\,e}}{{T + 273.15}} \approx {216.7 * e / (t + 273.15):.1f}\ \mathrm{{g/m^3}}",
                                       text=f"≈ {216.7 * e / (t + 273.15):.1f} g/m³", caption=T("humidité absolue")),
                                  note(T("Écart T − Td = %(d)s °C : plus il est faible, plus l'air est proche de la saturation (brouillard, rosée).", d=_g(t - td, 3)))])
    return True


def _rh_from_dew(low, temps, res):
    md = re.search(r"(?:point\s+de\s+ros[ée]e|dew\s*point)\s*(?:de\s+|of\s+|=\s*|:\s*|à\s+|at\s+)?" + _TEMP, low)
    if md:
        td = _c(float(md.group(1)), md.group(2))
        t = next(v for v, _, pos in temps if pos != md.start(1) and not (md.start() <= pos <= md.end()))
    else:
        t, td = temps[0][0], temps[1][0]
    if td > t + 1e-9:
        raise ParseError(T("Le point de rosée ne peut pas dépasser la température de l'air."))
    rh = 100 * math.exp(_A * td / (_B + td) - _A * t / (_B + t))
    res.interpretation(rf"T = {_deg(t)[0]},\ T_d = {_deg(td)[0]}", f"T = {_deg(t)[1]}, Td = {_deg(td)[1]}")
    res.add(T("Formule"), item(latex=rf"{pick('HR', 'RH')} = 100\,\exp\!\left(\frac{{a T_d}}{{b + T_d}} - \frac{{a T}}{{b + T}}\right)",
                               text=f"{pick('HR', 'RH')} = 100 exp(a Td/(b + Td) − a T/(b + T))",
                               caption=T("formule de Magnus, a = 17.62, b = 243.12 °C (valable de −45 à 60 °C)")))
    res.add(T("Humidité relative"), item(latex=rf"{pick('HR', 'RH')} \approx {rh:.1f}\,\%", text=f"≈ {rh:.1f}{pick(' %', '%')}"), primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"e_s(T) \approx {_magnus_es(t):.2f}\ \mathrm{{hPa}},\quad e = e_s(T_d) \approx {_magnus_es(td):.2f}\ \mathrm{{hPa}}",
                                       text=f"es(T) ≈ {_magnus_es(t):.2f} hPa, e = es(Td) ≈ {_magnus_es(td):.2f} hPa", caption=T("pressions de vapeur saturante et réelle"))])
    return True


def _rel_humidity(q, low, res):
    if not re.search(r"humidit[ée]\s+relative|relative\s+humidity", low) or not re.search(r"ros[ée]e|dew", low):
        return False
    temps = _temps(low)
    if len(temps) < 2 and re.search(r"\d\s*%", low):
        return False                    # "dew point 20 C 50% relative humidity": the dew point is asked
    if len(temps) < 2:
        raise ParseError(T("Donnez la température et le point de rosée, par ex. « humidité relative à 25 °C avec un point de rosée de 15 °C »."))
    return _rh_from_dew(low, temps, res)


# ================================================================== heat index, humidex, wind chill

def _heat_index_f(tf, rh):
    simple = 0.5 * (tf + 61 + (tf - 68) * 1.2 + rh * 0.094)
    if (simple + tf) / 2 < 80:
        return simple, False
    hi = (-42.379 + 2.04901523 * tf + 10.14333127 * rh - 0.22475541 * tf * rh - 0.00683783 * tf ** 2 - 0.05481717 * rh ** 2
          + 0.00122874 * tf ** 2 * rh + 0.00085282 * tf * rh ** 2 - 0.00000199 * tf ** 2 * rh ** 2)
    if rh < 13 and 80 <= tf <= 112:
        hi -= (13 - rh) / 4 * math.sqrt((17 - abs(tf - 95)) / 17)
    elif rh > 85 and 80 <= tf <= 87:
        hi += (rh - 85) / 10 * (87 - tf) / 5
    return hi, True


def _heat_index(q, low, res):
    if not re.search(r"indice\s+de\s+chaleur|heat\s+index|humidex|temp[ée]rature\s+ressentie\s+(?:avec|à|a)\s+.*%|apparent\s+temperature|feels\s+like.*%", low):
        return False
    from .sciences_everyday import _humidex_dew      # « humidex 30 °C point de rosée 20 °C »: from the dew point
    if _humidex_dew(q, low, res):
        return True
    temps = _temps(low)
    mh = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
    if not temps or not mh:
        raise ParseError(T("Donnez la température et l'humidité relative, par ex. « indice de chaleur 32 °C 70 % d'humidité »."))
    t, unit, _ = temps[0]
    rh = float(mh.group(1))
    if not 0 < rh <= 100:
        raise ParseError(T("L'humidité relative doit être comprise entre 0 et 100 %."))
    tf = t * 9 / 5 + 32
    hi_f, regression = _heat_index_f(tf, rh)
    hi_c = (hi_f - 32) * 5 / 9
    gamma = math.log(rh / 100) + _A * t / (_B + t)
    td = _B * gamma / (_A - gamma)
    e = 6.11 * math.exp(5417.7530 * (1 / 273.16 - 1 / (273.15 + td)))
    humidex = t + 0.5555 * (e - 10)
    res.interpretation(rf"T = {_deg(t if unit == 'C' else tf, unit)[0]},\ {pick('HR', 'RH')} = {_g(rh)}\,\%", f"T = {_deg(t if unit == 'C' else tf, unit)[1]}, {pick('HR', 'RH')} = {_g(rh)}{pick(' %', '%')}")
    res.add(T("Formule"), item(latex=r"HI = -42.379 + 2.04901523\,T + 10.14333127\,RH - 0.22475541\,T\,RH - \dots" if regression else
                               r"HI = 0.5\,(T + 61 + 1.2\,(T - 68) + 0.094\,RH)",
                               text="HI = −42.379 + 2.04901523 T + 10.14333127 RH − 0.22475541 T RH − …" if regression else "HI = 0.5 (T + 61 + 1.2 (T − 68) + 0.094 RH)",
                               caption=T("régression de Rothfusz (NWS), T en °F") if regression else T("formule simple de Steadman (NWS), T en °F")))
    first, second = (_deg(hi_c, "C", 3), _deg(hi_f, "F", 3)) if unit == "C" else (_deg(hi_f, "F", 3), _deg(hi_c, "C", 3))
    res.add(T("Indice de chaleur"), [item(latex=rf"\approx {first[0]}", text=f"≈ {first[1]}"), item(latex=rf"\approx {second[0]}", text=f"≈ {second[1]}")], primary=True)
    if hi_f >= 125:
        level = T("danger extrême : coup de chaleur imminent")
    elif hi_f >= 103:
        level = T("danger : crampes et épuisement probables, coup de chaleur possible")
    elif hi_f >= 90:
        level = T("prudence extrême : crampes et épuisement possibles")
    elif hi_f >= 80:
        level = T("prudence : fatigue en cas d'exposition prolongée")
    else:
        level = T("pas de risque particulier")
    res.add(T("Autres valeurs"), [note(T("Niveau (NWS)") + colon() + level),
                                  item(latex=rf"\text{{humidex}} \approx {humidex:.1f}", text=f"humidex ≈ {humidex:.1f}",
                                       caption=T("indice canadien : T + 0.5555 (e − 10), e la pression de vapeur en hPa")),
                                  item(latex=rf"T_d \approx {_deg(td, 'C', 3)[0]}", text=f"Td ≈ {_deg(td, 'C', 3)[1]}", caption=T("point de rosée"))])
    if tf < 80:
        res.add(T("Remarque"), note(T("L'indice de chaleur n'a de sens qu'au-dessus d'environ 27 °C (80 °F).")))
    return True


def _wind_chill(q, low, res):
    if not re.search(r"refroidissement\s+[ée]olien|wind\s*chill|temp[ée]rature\s+ressentie|ressenti\s+(?:avec|à)|feels\s+like", low):
        return False
    temps = _temps(low) or [(float(m.group(1)), "C", m.start()) for m in [re.search(r"(-?\d+(?:\.\d+)?)\s*°", low)] if m]
    mv = re.search(r"(\d+(?:\.\d+)?)\s*(km/h|kmh|km\s*/\s*h|mph|m/s|n(?:oe|œ)uds?|knots?|kts?|kn)\b", low)
    if not temps or not mv:
        if re.search(r"%", low):
            return False
        raise ParseError(T("Donnez la température et la vitesse du vent, par ex. « refroidissement éolien -10 °C vent 30 km/h »."))
    t, unit, _ = temps[0]
    v = float(mv.group(1))
    u = mv.group(2)
    kmh = v * (1.609344 if u == "mph" else 3.6 if u == "m/s" else 1.852 if re.match(r"n|k(?:no|t|n)", u) and not u.startswith("km") else 1)
    w = kmh ** 0.16
    twc = 13.12 + 0.6215 * t - 11.37 * w + 0.3965 * t * w
    res.interpretation(rf"T = {_deg(t if unit == 'C' else t * 9 / 5 + 32, unit)[0]},\ V = {_g(v)}\ \mathrm{{{u}}}", f"T = {_deg(t if unit == 'C' else t * 9 / 5 + 32, unit)[1]}, V = {_g(v)} {u}")
    res.add(T("Formule"), item(latex=r"T_{wc} = 13.12 + 0.6215\,T - 11.37\,V^{0.16} + 0.3965\,T\,V^{0.16}",
                               text="Twc = 13.12 + 0.6215 T − 11.37 V^0.16 + 0.3965 T V^0.16",
                               caption=T("Environnement Canada / NWS (2001) : T en °C, V en km/h à 10 m")))
    main = [item(latex=rf"\approx {_deg(twc, 'C', 3)[0]}", text=f"≈ {_deg(twc, 'C', 3)[1]}")]
    if unit == "F":
        main.insert(0, item(latex=rf"\approx {_deg(twc * 9 / 5 + 32, 'F', 3)[0]}", text=f"≈ {_deg(twc * 9 / 5 + 32, 'F', 3)[1]}"))
    res.add(T("Température ressentie"), main, primary=True)
    if twc > -10:
        risk = T("risque faible")
    elif twc > -28:
        risk = T("risque modéré : inconfort, risque d'hypothermie en cas d'exposition prolongée")
    elif twc > -40:
        risk = T("risque élevé : gelures en 10 à 30 minutes")
    elif twc > -48:
        risk = T("risque très élevé : gelures en 5 à 10 minutes")
    elif twc > -55:
        risk = T("risque grave : gelures en 2 à 5 minutes")
    else:
        risk = T("risque extrême : gelures en moins de 2 minutes")
    rows = [note(T("Risque (Environnement Canada)") + colon() + risk)]
    if t > 10 or kmh < 4.8:
        rows.append(note(T("Formule définie pour T ≤ 10 °C et un vent d'au moins 4.8 km/h : hors de ce domaine, le refroidissement éolien est négligeable.")))
    res.add(T("Autres valeurs"), rows)
    return True


# ================================================================== Beaufort scale

_BEAUFORT = [(0.2, "calme", "calm"), (1.5, "très légère brise", "light air"), (3.3, "légère brise", "light breeze"), (5.4, "petite brise", "gentle breeze"),
             (7.9, "jolie brise", "moderate breeze"), (10.7, "bonne brise", "fresh breeze"), (13.8, "vent frais", "strong breeze"),
             (17.1, "grand frais", "near gale"), (20.7, "coup de vent", "gale"), (24.4, "fort coup de vent", "strong gale"),
             (28.4, "tempête", "storm"), (32.6, "violente tempête", "violent storm"), (math.inf, "ouragan", "hurricane force")]
_SEA = ["mer d'huile", "rides", "vaguelettes", "petits moutons épars", "moutons nombreux", "vagues modérées, embruns", "lames, crêtes d'écume blanche",
        "lames déferlantes, traînées d'écume", "tourbillons d'écume", "grosses lames, visibilité réduite", "très grosses lames, mer blanche",
        "lames exceptionnelles", "air plein d'écume, visibilité nulle"]
_SEA_EN = ["sea like a mirror", "ripples", "small wavelets", "large wavelets, scattered whitecaps", "small waves, frequent whitecaps",
           "moderate waves, some spray", "large waves, white foam crests", "sea heaps up, foam streaks", "moderately high waves, spindrift",
           "high waves, reduced visibility", "very high waves, white sea", "exceptionally high waves", "air filled with foam, no visibility"]


def _beaufort(q, low, res):
    if not re.search(r"beaufort", low):
        return False
    mv = re.search(r"(\d+(?:\.\d+)?)\s*(km/h|kmh|mph|m/s|n(?:oe|œ)uds?|knots?|kts?|kn)\b", low)
    mf = re.search(r"(?:force|forces|degr[ée])\s*(\d{1,2})\b|\bbeaufort\s+(\d{1,2})\b(?!\s*(?:km|m/s|mph|n|k))|(\d{1,2})\s+(?:beaufort|bft)\b", low)
    if mv:
        v, u = float(mv.group(1)), mv.group(2)
        ms = v / 3.6 if u in ("km/h", "kmh") else v * 0.44704 if u == "mph" else v if u == "m/s" else v * 1852 / 3600
        r = round(ms, 1)
        b = next(k for k, (hi, _, _) in enumerate(_BEAUFORT) if r <= hi)
        name = pick(_BEAUFORT[b][1], _BEAUFORT[b][2])
        res.interpretation(rf"V = {_g(v)}\ \mathrm{{{u}}} \approx {_g(ms)}\ \mathrm{{m/s}}", f"V = {_g(v)} {u} ≈ {_g(ms)} m/s")
        res.add(T("Échelle de Beaufort"), [item(latex=rf"\text{{{T('force')}}}\ {b}", text=f"{T('force')} {b}"), item(latex=rf"\text{{{name}}}", text=name)], primary=True)
    elif mf:
        b = int(next(g for g in mf.groups() if g))
        if b > 12:
            raise ParseError(T("L'échelle de Beaufort va de 0 à 12."))
        name = pick(_BEAUFORT[b][1], _BEAUFORT[b][2])
        res.interpretation(rf"\text{{{T('force')}}}\ {b}\ \text{{Beaufort}}", f"{T('force')} {b} Beaufort")
        res.add(T("Échelle de Beaufort"), [item(latex=rf"\text{{{name}}}", text=name)], primary=True)
    else:
        raise ParseError(T("Donnez une vitesse de vent, par ex. « échelle de Beaufort 50 km/h »."))
    lo = 0 if b == 0 else _BEAUFORT[b - 1][0] + 0.1
    hi = _BEAUFORT[b][0]
    rng_l = (rf"{_g(lo, 3)}\text{{–}}{_g(hi, 3)}\ \mathrm{{m/s}} = {_g(lo * 3.6, 3)}\text{{–}}{_g(hi * 3.6, 3)}\ \mathrm{{km/h}} = {_g(lo * 3600 / 1852, 3)}\text{{–}}{_g(hi * 3600 / 1852, 3)}\ \text{{{pick('nœuds', 'knots')}}}"
             if hi != math.inf else rf"\geq {_g(lo, 3)}\ \mathrm{{m/s}} = {_g(lo * 3.6, 3)}\ \mathrm{{km/h}} = {_g(lo * 3600 / 1852, 3)}\ \text{{{pick('nœuds', 'knots')}}}")
    rng_t = (f"{_g(lo, 3)}–{_g(hi, 3)} m/s = {_g(lo * 3.6, 3)}–{_g(hi * 3.6, 3)} km/h = {_g(lo * 3600 / 1852, 3)}–{_g(hi * 3600 / 1852, 3)} {pick('nœuds', 'knots')}"
             if hi != math.inf else f"≥ {_g(lo, 3)} m/s = {_g(lo * 3.6, 3)} km/h = {_g(lo * 3600 / 1852, 3)} {pick('nœuds', 'knots')}")
    rows = [item(latex=rng_l, text=rng_t, caption=T("plage de la force %(b)s (OMM)", b=b)), note(T("État de la mer") + colon() + pick(_SEA[b], _SEA_EN[b]))]
    if mv:
        rows.append(item(latex=rf"B \approx \left(\frac{{v}}{{0.836}}\right)^{{2/3}} \approx {(ms / 0.836) ** (2 / 3):.2f}", text=f"B ≈ (v/0.836)^(2/3) ≈ {(ms / 0.836) ** (2 / 3):.2f}",
                         caption=T("relation empirique v = 0.836 B^(3/2) m/s")))
    res.add(T("Autres valeurs"), rows)
    return True


# ================================================================== standard atmosphere

_P0, _T0, _L, _EXP = 1013.25, 288.15, 0.0065, 5.25588     # ISA: hPa, K, K/m, g M / (R L)
_P11, _T11 = 226.32, 216.65


def _isa_p(h):
    if h <= 11000:
        return _P0 * (1 - _L * h / _T0) ** _EXP
    return _P11 * math.exp(-9.80665 * 0.0289644 * (h - 11000) / (8.31446 * _T11))


def _isa_h(p):
    if p >= _P11:
        return _T0 / _L * (1 - (p / _P0) ** (1 / _EXP))
    return 11000 - 8.31446 * _T11 / (9.80665 * 0.0289644) * math.log(p / _P11)


_PUNITS = {"hpa": 1, "mbar": 1, "mb": 1, "pa": 0.01, "kpa": 10, "atm": 1013.25, "bar": 1000, "mmhg": 1.33322, "torr": 1.33322, "inhg": 33.8639}


def _altitude(low):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(km|m|m[eè]tres?|meters?|metres?|ft|feet|pieds)\b", low)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2)
    return v * (1000 if u == "km" else 0.3048 if u in ("ft", "feet", "pieds") else 1), m


def _barometric(q, low, res):
    if re.search(r"profondeur|depth|sous\s+l'eau|underwater|hydrostat", low):
        return False
    mp = re.search(r"(\d+(?:\.\d+)?)\s*(hpa|mbar|mb|kpa|pa|atm|bar|mmhg|torr|inhg)\b", low)
    asks_alt = re.match(r"(?:l')?altitude\s+(?:pour|à|a|d'une|correspondant\s+à|de)\s|(?:the\s+)?altitude\s+(?:for|at|of|with)\s", low)
    if asks_alt and mp:
        p = float(mp.group(1)) * _PUNITS[mp.group(2)]
        if not 1 < p <= 1100:
            raise ParseError(T("Pression hors du domaine de l'atmosphère standard (1 à 1100 hPa)."))
        h = _isa_h(p)
        res.interpretation(rf"p = {_g(p, 6)}\ \mathrm{{hPa}}", f"p = {_g(p, 6)} hPa")
        res.add(T("Formule"), item(latex=r"h = \frac{T_0}{L}\left[1 - \left(\frac{p}{p_0}\right)^{1/5.25588}\right]", text="h = (T0/L) [1 − (p/p0)^(1/5.25588)]",
                                   caption=T("atmosphère standard (OACI) : p0 = 1013.25 hPa, T0 = 288.15 K, L = 6.5 K/km")))
        res.add(T("Altitude"), [item(latex=rf"h \approx {h:.0f}\ \mathrm{{m}}", text=f"h ≈ {h:.0f} m"), item(latex=rf"\approx {h / 0.3048:.0f}\ \mathrm{{ft}}", text=f"≈ {h / 0.3048:.0f} ft")], primary=True)
        if p < _P11:
            res.add(T("Remarque"), note(T("Au-dessus de 11 km (stratosphère), la température est constante (−56.5 °C) et la pression décroît exponentiellement.")))
        return True
    if not re.search(r"pression\s+(?:atmosph[ée]rique|de\s+l'air|barom[ée]trique|de\s+l'atmosph[eè]re)|(?:air|atmospheric|barometric)\s+pressure|"
                     r"pression\s+(?:à|a)\s+\d[\d.]*\s*(?:km|m)\s+d'altitude|pressure\s+at\s+\d[\d.]*\s*(?:km|m|ft|feet)\s+(?:altitude|elevation|above)|formule\s+du\s+nivellement|barometric\s+formula", low):
        return False
    alt = _altitude(low)
    if not alt:
        return False
    h, _ = alt
    if not -500 <= h <= 20000:
        raise ParseError(T("Altitude hors du domaine du modèle (de −500 m à 20 km)."))
    p = _isa_p(h)
    t = 15 - 6.5 * min(h, 11000) / 1000
    res.interpretation(rf"h = {_g(h, 6)}\ \mathrm{{m}}", f"h = {_g(h, 6)} m")
    res.add(T("Formule"), item(latex=r"p = p_0 \left(1 - \frac{L h}{T_0}\right)^{5.25588}", text="p = p0 (1 − L h/T0)^5.25588",
                               caption=T("atmosphère standard (OACI) : p0 = 1013.25 hPa, T0 = 288.15 K, L = 6.5 K/km")))
    res.add(T("Pression"), [item(latex=rf"p \approx {p:.1f}\ \mathrm{{hPa}}", text=f"p ≈ {p:.1f} hPa"),
                            item(latex=rf"\approx {p / 1013.25:.3f}\ \mathrm{{atm}} \approx {p / 1013.25 * 100:.1f}\,\%\ \text{{{T('de la pression au niveau de la mer')}}}",
                                 text=f"≈ {p / 1013.25:.3f} atm ≈ {p / 1013.25 * 100:.1f} % {T('de la pression au niveau de la mer')}")], primary=True)
    rho = p * 100 * 0.0289644 / (8.31446 * (t + 273.15))
    res.add(T("Autres valeurs"), [item(latex=rf"T \approx {_deg(t, 'C', 4)[0]}", text=f"T ≈ {_deg(t, 'C', 4)[1]}", caption=T("température standard à cette altitude")),
                                  item(latex=rf"\rho \approx {rho:.3f}\ \mathrm{{kg/m^3}}", text=f"ρ ≈ {rho:.3f} kg/m³", caption=T("masse volumique de l'air")),
                                  note(T("Pression réelle : elle varie d'environ ±30 hPa selon la météo (anticyclone, dépression)."))])
    return True


def _lapse_rate(q, low, res):
    m = (re.fullmatch(r"(?:la\s+)?temp[ée]rature\s+(?:de\s+l'air\s+)?(?:à|a)\s+(\d+(?:\.\d+)?)\s*(km|m|m[eè]tres?)(?:\s+d'altitude)?(?:\s*,?\s*(?:si|avec|quand|pour)\s+(.+))?", low)
         or re.fullmatch(r"(?:the\s+)?(?:air\s+)?temperature\s+at\s+(\d+(?:\.\d+)?)\s*(km|m|meters?|metres?|ft|feet)(?:\s+(?:altitude|elevation))?(?:\s*,?\s*(?:if|with|when|given)\s+(.+))?", low))
    if not m:
        return False
    h = float(m.group(1)) * (1000 if m.group(2) == "km" else 0.3048 if m.group(2) in ("ft", "feet") else 1)
    cond = m.group(3) or ""
    t0, h0 = 15.0, 0.0
    if cond:
        mt = re.search(_TEMP, cond)
        if not mt:
            return False
        t0 = _c(float(mt.group(1)), mt.group(2))
        mh = re.search(r"(?:à|a|at)\s+(\d+(?:\.\d+)?)\s*(km|m|m[eè]tres?|meters?|metres?|ft|feet)\b", cond)
        if mh and not re.search(r"niveau\s+de\s+la\s+mer|sea\s+level", cond):
            h0 = float(mh.group(1)) * (1000 if mh.group(2) == "km" else 0.3048 if mh.group(2) in ("ft", "feet") else 1)
    elif not re.search(r"altitude|elevation", low):
        return False
    if h > 11000 or h0 > 11000:
        raise ParseError(T("Le gradient de 6.5 K/km ne vaut que dans la troposphère (jusqu'à 11 km environ)."))
    t = t0 - 6.5 * (h - h0) / 1000
    res.interpretation(rf"h = {_g(h, 6)}\ \mathrm{{m}},\ T({_g(h0, 6)}\ \mathrm{{m}}) = {_deg(t0)[0]}", f"h = {_g(h, 6)} m, T({_g(h0, 6)} m) = {_deg(t0)[1]}")
    res.add(T("Formule"), item(latex=r"T(h) = T(h_0) - 6.5\ \mathrm{K/km} \times (h - h_0)", text="T(h) = T(h0) − 6.5 K/km × (h − h0)",
                               caption=T("gradient thermique moyen de l'atmosphère standard")))
    res.add(T("Température"), item(latex=rf"{_g(t0)} - 6.5 \times {_g((h - h0) / 1000, 6)} = {_deg(t, 'C', 4)[0]}", text=f"{_g(t0)} − 6.5 × {_g((h - h0) / 1000, 6)} = {_deg(t, 'C', 4)[1]}"),
            primary=True)
    td = t0 - 9.8 * (h - h0) / 1000
    res.add(T("Autres valeurs"), [item(latex=rf"\approx {_deg(t * 9 / 5 + 32, 'F', 4)[0]}", text=f"≈ {_deg(t * 9 / 5 + 32, 'F', 4)[1]}"),
                                  item(latex=rf"{_g(t0)} - 9.8 \times {_g((h - h0) / 1000, 6)} \approx {_deg(td, 'C', 4)[0]}", text=f"≈ {_deg(td, 'C', 4)[1]}",
                                       caption=T("pour une parcelle d'air sec qui s'élève (gradient adiabatique sec, 9.8 K/km)")),
                                  note(T("Moyenne : le gradient réel varie selon l'humidité et la situation météo (inversions de température)."))])
    return True


# ================================================================== dispatcher

_CUE = re.compile(r"ros[ée]e|dew|humidit|humidex|indice\s+de\s+chaleur|heat\s+index|refroidissement|wind\s*chill|ressenti|feels\s+like|apparent\s+temp|"
                  r"beaufort|pression|pressure|barom|altitude|temp[ée]rature\s+(?:de\s+l'air\s+)?(?:à|a)\s+\d|temperature\s+at\s+\d", re.I)


def handle_weather(q, res):
    low = q.lower().replace("’", "'").strip()
    if not _CUE.search(low):
        return False
    for sub in (_rel_humidity, _dew_point, _heat_index, _wind_chill, _beaufort, _barometric, _lapse_rate):
        if sub(q, low, res):
            return True
    return False
