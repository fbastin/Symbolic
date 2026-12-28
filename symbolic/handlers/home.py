"""Home and everyday practice: paint, tiles, concrete, blocks, roof pitch, stairs, mulch; household electricity (cost,
battery life, voltage drop, cable size); fuel consumption, trip cost and CO2; tips and bill splitting, unit prices,
prices before and after tax (France, Quebec)."""

from __future__ import annotations

import math
import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import item, note

_NUM = r"(\d+(?:\.\d+)?)"


def _f(x, sig=4):
    """Plain decimal with ``sig`` significant digits, no exponent for ordinary sizes."""
    if x == 0:
        return "0"
    s = f"{x:.{sig}g}"
    if "e" in s:
        s = f"{x:.2f}"
    return s


def _money(x):
    """Two decimals, halves rounded up (0.075 -> 0.08, as on a bill)."""
    from decimal import ROUND_HALF_UP, Decimal
    return str(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _t(text, caption=None):
    """An item shown as text: plain prose when it holds % or $ or is long (a \\text{} with escapes cannot break on phones),
    else a short \\text{} line."""
    if re.search(r"[%_#&$]", text) or len(text) > 32:
        it = {"plain": text, "text": text}
        if caption:
            it["caption"] = caption
        return it
    return item(latex=r"\text{" + text + "}", text=text, caption=caption)


def _eq(latex, text, caption=None):
    return item(latex=latex, text=text, caption=caption)


_LEN = {"mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0, "in": 0.0254, "inch": 0.0254, "inches": 0.0254, "pouce": 0.0254, "pouces": 0.0254,
        "ft": 0.3048, "foot": 0.3048, "feet": 0.3048, "pied": 0.3048, "pieds": 0.3048, "yd": 0.9144, "yard": 0.9144, "yards": 0.9144}
_LEN_RX = r"(mm|cm|m|km|in|inch|inches|pouces?|ft|foot|feet|pieds?|yd|yards?)(?![a-z])"


def _len_m(value, unit):
    return float(value) * _LEN[unit]


def _imperial(text):
    return bool(re.search(r"\b(?:ft|feet|foot|inch|inches|in|yd|yards?|sq\s*ft|square\s+feet|gallons?|cu\s*ft|cubic)\b", text))


# ================================================================== building

def _paint(low, res):
    if not re.search(r"peinture|paint", low):
        return False
    m = re.search(rf"{_NUM}\s*(?:{_LEN_RX})?\s*(?:x|×|par|by|sur)\s*{_NUM}\s*{_LEN_RX}", low)
    ma = re.search(rf"{_NUM}\s*(m\^?2|m²|sq\s*ft|square\s+feet|ft\^?2)", low)
    if not m and not ma:
        return False
    imperial = _imperial(low)
    if m:
        u2 = m.group(4)
        a = _len_m(m.group(1), m.group(2) or u2)
        b = _len_m(m.group(3), u2)
        area = a * b
    else:
        area = float(ma.group(1)) * (0.09290304 if re.match(r"sq|square|ft", ma.group(2)) else 1)
    walls = re.search(r"(\d+)\s*murs|(\d+)\s*walls", low)
    nwalls = int(walls.group(1) or walls.group(2)) if walls else 1
    area *= nwalls
    coats_m = re.search(r"(\d+|une|deux|trois|one|two|three)\s*(?:couches?|coats?)", low)
    words = {"une": 1, "deux": 2, "trois": 3, "one": 1, "two": 2, "three": 3}
    coats = (int(coats_m.group(1)) if coats_m.group(1).isdigit() else words[coats_m.group(1)]) if coats_m else 2
    cov_m = re.search(rf"{_NUM}\s*(?:m\^?2|m²)\s*(?:/|par|per)\s*(?:l|litre|liter)", low)
    cover = float(cov_m.group(1)) if cov_m else 10.0          # m² per litre and per coat
    litres = area * coats / cover
    if imperial:
        res.interpretation(rf"S = {_f(area / 0.09290304)}\ \text{{ft}}^2,\ {coats}\ \text{{{T('couches')}}}",
                           f"S = {_f(area / 0.09290304)} ft², {coats} {T('couches')}")
    else:
        res.interpretation(rf"S = {_f(area)}\ \text{{m}}^2,\ {coats}\ \text{{{T('couches')}}}", f"S = {_f(area)} m², {coats} {T('couches')}")
    if imperial:
        sqft = area / 0.09290304
        gal = sqft * coats / 375                                # about 350 to 400 sq ft per US gallon
        res.add(T("Peinture nécessaire"), [_eq(rf"\frac{{{_f(sqft)}\ \text{{ft}}^2 \times {coats}}}{{375\ \text{{ft}}^2/\text{{gal}}}} \approx {_f(gal, 3)}\ \text{{gal}}",
                                               f"{_f(sqft)} ft² × {coats} / 375 ft²/gal ≈ {_f(gal, 3)} gal"),
                                           _t(T("soit environ %(l)s L", l=_f(gal * 3.785411784, 3)))], primary=True)
    else:
        res.add(T("Peinture nécessaire"), _eq(rf"\frac{{{_f(area)}\ \text{{m}}^2 \times {coats}}}{{{_f(cover)}\ \text{{m}}^2/\text{{L}}}} = {_f(litres, 3)}\ \text{{L}}",
                                              f"{_f(area)} m² × {coats} / {_f(cover)} m²/L = {_f(litres, 3)} L"), primary=True)
    res.add(T("Remarques"), [note(T("Rendement supposé : %(r)s par couche (indiqué sur le pot : de 8 à 12 m²/L pour une peinture murale). "
                                    "Retirez la surface des portes et fenêtres, et prévoyez 10 %% de marge.",
                                    r="375 ft²/gal" if imperial else f"{_f(cover)} m²/L"))])
    return True


def _tiles(low, res):
    m = (re.search(rf"(?:nombre\s+de\s+)?carreaux?\s+(?:de\s+)?{_NUM}\s*(?:cm)?\s*(?:x|×|par|sur)?\s*(?:{_NUM}\s*)?(?:cm)?\s+(?:pour|sur)\s+{_NUM}\s*(?:m\^?2|m²)", low)
         or re.search(rf"(?:how\s+many\s+|number\s+of\s+)?{_NUM}\s*(?:cm|x\s*{_NUM}\s*cm)?\s*tiles?\s+(?:for|to\s+cover)\s+{_NUM}\s*(?:m\^?2|m²|square\s+met)", low))
    m2 = None if m else re.search(rf"^(?:carrelage|tiling)\s+(?:de\s+|pour\s+|for\s+)?{_NUM}\s*(?:m\^?2|m²)\s*,?\s+(?:avec\s+des\s+|with\s+)?"
                                  rf"(?:dalles?|carreaux?|tiles?)\s+(?:de\s+|of\s+)?{_NUM}\s*(?:cm)?\s*(?:x|×|par|sur|by)\s*{_NUM}\s*(?:cm)?$", low)
    if not m and not m2:
        return False
    if m2:                                      # « carrelage 20 m² dalles de 60 x 60 »: the area first, the tile in cm
        a, b, area = float(m2.group(2)), float(m2.group(3)), float(m2.group(1))
    else:
        a = float(m.group(1))
        b = float(m.group(2)) if m.group(2) else a
        area = float(m.group(3))
    tile = a * b / 1e4
    raw = area / tile
    waste_m = re.search(rf"{_NUM}\s*%", low)
    waste = float(waste_m.group(1)) / 100 if waste_m else 0.10
    n = math.ceil(raw * (1 + waste) - 1e-9)
    res.interpretation(rf"{_f(area)}\ \text{{m}}^2,\ {_f(a)} \times {_f(b)}\ \text{{cm}}", f"{_f(area)} m², {_f(a)} × {_f(b)} cm")
    res.add(T("Nombre de carreaux"), [_eq(rf"\frac{{{_f(area)}}}{{{_f(tile, 4)}}} \times {_f(1 + waste)} = {_f(raw * (1 + waste), 5)} \to {n}",
                                          f"{_f(area)} / {_f(tile, 4)} × {_f(1 + waste)} = {_f(raw * (1 + waste), 5)} → {n}",
                                          caption=T("surface ÷ surface d'un carreau, plus %(w)s de chutes", w=f"{waste * 100:g} %"))], primary=True)
    res.add(T("Sans marge"), _t(T("%(n)s carreaux", n=math.ceil(raw - 1e-9))))
    res.add(T("Remarque"), note(T("Comptez 10 % de chutes pour une pose droite, 15 % en diagonale ; achetez par boîtes entières.")))
    return True


def _concrete(low, res):
    if not re.search(r"b[ée]ton|concrete|dalle|slab", low):
        return False
    m = re.search(rf"{_NUM}\s*(?:{_LEN_RX})?\s*(?:x|×|par|by|sur)\s*{_NUM}\s*(?:{_LEN_RX})?.*?(?:epaisseur|[ée]paisseur|thick(?:ness)?|deep|depth|profondeur)?\s*(?:de\s+)?{_NUM}\s*{_LEN_RX}", low)
    if not m:
        return False
    u_last = m.group(6)
    u2 = m.group(4) or "m"
    L = _len_m(m.group(1), m.group(2) or u2)
    W = _len_m(m.group(3), u2)
    e = _len_m(m.group(5), u_last)
    vol = L * W * e
    res.interpretation(rf"{_f(L)} \times {_f(W)} \times {_f(e)}\ \text{{m}}", f"{_f(L)} × {_f(W)} × {_f(e)} m")
    res.add(T("Volume de béton"), [_eq(rf"V = {_f(L)} \times {_f(W)} \times {_f(e)} = {_f(vol, 4)}\ \text{{m}}^3",
                                       f"V = {_f(L)} × {_f(W)} × {_f(e)} = {_f(vol, 4)} m³")]
            + ([_t(T("soit %(y)s yd³", y=_f(vol / 0.764554858, 3)))] if _imperial(low) else []), primary=True)
    res.add(T("Dosage courant (350 kg/m³)"), [
        _t(T("ciment : %(c)s kg (%(s)s sacs de 35 kg)", c=_f(350 * vol, 4), s=math.ceil(350 * vol / 35 - 1e-9))),
        _t(T("sable : %(s)s kg ; gravillons : %(g)s kg ; eau : %(w)s L", s=_f(680 * vol, 4), g=_f(1175 * vol, 4), w=_f(175 * vol, 4)))])
    res.add(T("En sacs de béton prêt à gâcher"), _t(T("%(n)s sacs de 35 kg (environ 17 L de béton par sac)", n=math.ceil(vol / 0.017 - 1e-9))))
    res.add(T("Remarque"), note(T("Prévoyez 5 à 10 % de plus pour les pertes et un fond irrégulier.")))
    return True


def _blocks(low, res):
    if not re.search(r"parpaings?|blocs?\s+b[ée]ton|briques?|cinder\s+blocks?|concrete\s+blocks?|bricks?", low):
        return False
    m = re.search(rf"{_NUM}\s*(?:{_LEN_RX})?\s*(?:x|×|par|by|sur|de\s+long\s+(?:et|sur))\s*{_NUM}\s*{_LEN_RX}", low)
    if not m:
        return False
    u2 = m.group(4)
    L, H = _len_m(m.group(1), m.group(2) or u2), _len_m(m.group(3), u2)
    area = L * H
    brick = bool(re.search(r"brique|brick", low))
    per = 50 if brick else (1 / (0.4064 * 0.2032) if re.search(r"cinder|concrete\s+block", low) else 10)
    label = T("briques (environ 50 par m², brique pleine standard avec joints)") if brick else \
        (T("blocs de 8 × 16 pouces (1,125 par pied carré)") if per != 10 else T("parpaings de 50 × 20 cm (10 par m², joints compris)"))
    n = area * per
    res.interpretation(rf"{_f(L)} \times {_f(H)}\ \text{{m}} = {_f(area)}\ \text{{m}}^2", f"{_f(L)} × {_f(H)} m = {_f(area)} m²")
    res.add(T("Nombre"), [_eq(rf"{_f(area)} \times {_f(per, 4)} = {_f(n, 5)}", f"{_f(area)} × {_f(per, 4)} = {_f(n, 5)}", caption=label),
                          _t(T("avec 5 %% de casse : %(n)s", n=math.ceil(n * 1.05 - 1e-9)))], primary=True)
    return True


def _roof(low, res):
    m = (re.search(rf"(?:pente|inclinaison)\s+(?:d'un\s+|du\s+|de\s+)?(?:toit|toiture|terrain|rampe|route)?\s*(?:de\s+)?{_NUM}\s*%\s*(?:en\s+degres)?", low)
         or re.search(rf"{_NUM}\s*%\s+(?:slope|grade|pitch)\s+(?:in|to)\s+degrees|(?:slope|grade)\s+(?:of\s+)?{_NUM}\s*%", low))
    md = re.search(rf"(?:pente|slope|pitch|inclinaison)\s+(?:d'un\s+toit\s+|of\s+)?(?:de\s+)?{_NUM}\s*(?:°|degres|degrees)\s+(?:en|in|to)\s+(?:%|pourcentage|percent)", low)
    mp = re.search(r"(\d+(?:\.\d+)?)\s*(?:/|:|in)\s*12\s+(?:roof\s+)?pitch|pitch\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*(?:/|:|in)\s*12", low)
    if not (m or md or mp):
        return False
    if md:
        deg = float(md.group(1))
        if not 0 <= deg < 90:
            raise ParseError(T("Angle entre 0 et 90°."))
        pct = math.tan(math.radians(deg)) * 100
    elif mp:
        rise = float(mp.group(1) or mp.group(2))
        pct = rise / 12 * 100
        deg = math.degrees(math.atan(pct / 100))
    else:
        pct = float(next(g for g in m.groups() if g))
        deg = math.degrees(math.atan(pct / 100))
    res.interpretation(rf"{_f(pct)}\,\%", f"{_f(pct)} %")
    res.add(T("Angle"), _eq(rf"\arctan({_f(pct / 100)}) = {_f(deg)}^\circ", f"arctan({_f(pct / 100)}) = {_f(deg)}°"), primary=not md)
    res.add(T("Pente"), [_eq(rf"\tan({_f(deg)}^\circ) = {_f(pct)}\,\%", f"tan({_f(deg)}°) = {_f(pct)} %"),
                         _t(T("soit %(r)s cm de hauteur par mètre, ou %(p)s/12 en pouces", r=_f(pct), p=_f(pct * 12 / 100, 3)))], primary=bool(md))
    res.add(T("Remarque"), note(T("Une pente de 100 % vaut 45° : le pourcentage est la hauteur gagnée pour 100 de distance horizontale.")))
    return True


def _stairs(low, res):
    if not re.search(r"escaliers?|stairs?|staircase|blondel", low):
        return False
    m = re.search(rf"(?:hauteur|height|rise|monter|total\s+rise)\s*(?:de\s+|of\s+|=\s*)?{_NUM}\s*(cm|m|in|inches|ft)?", low) \
        or re.search(rf"{_NUM}\s*(cm|m)\b", low)
    if not m:
        return False
    H = float(m.group(1)) * {"m": 100, "cm": 1, None: 1, "in": 2.54, "inches": 2.54, "ft": 30.48}[m.group(2)]
    if not 50 <= H <= 2000:
        raise ParseError(T("Hauteur à monter entre 50 cm et 20 m."))
    n = max(2, round(H / 17.5))
    h = H / n
    g = 63 - 2 * h                    # Blondel: 2h + g = 63 cm (60 to 64)
    run = g * (n - 1)
    res.interpretation(rf"H = {_f(H)}\ \text{{cm}}", f"H = {_f(H)} cm")
    res.add(T("Marches"), [_eq(rf"n = \frac{{{_f(H)}}}{{17.5}} \approx {n}\ \text{{{T('contremarches')}}},\quad h = \frac{{{_f(H)}}}{{{n}}} = {_f(h, 3)}\ \text{{cm}}",
                               f"n = {_f(H)}/17.5 ≈ {n} {T('contremarches')}, h = {_f(H)}/{n} = {_f(h, 3)} cm")], primary=True)
    res.add(T("Formule de Blondel"), [_eq(rf"2h + g = 63 \;\Rightarrow\; g = 63 - 2 \times {_f(h, 3)} = {_f(g, 3)}\ \text{{cm}}",
                                          f"2h + g = 63 ⇒ g = 63 − 2 × {_f(h, 3)} = {_f(g, 3)} cm", caption=T("giron (profondeur de marche)")),
                                      _t(T("reculement : %(n)s girons = %(r)s cm", n=n - 1, r=_f(run, 4)))])
    res.add(T("Remarque"), note(T("Confort : contremarche de 16 à 18 cm, 2h + g entre 60 et 64 cm ; la dernière marche est le palier d'arrivée.")))
    return True


def _mulch(low, res):
    if not re.search(r"paillis|mulch|terreau|topsoil|soil|gravier|gravel|terre\s+v[ée]g[ée]tale|sable|sand", low):
        return False
    m = (re.search(rf"{_NUM}\s*(m\^?2|m²|sq(?:uare)?\s*f(?:ee)?t|ft\^?2|ft²).*?{_NUM}\s*(cm|mm|in|inches|inch)\b", low))
    if not m:
        return False
    area_m2 = float(m.group(1)) * (1 if m.group(2).startswith("m") else 0.09290304)
    depth = _len_m(m.group(3), m.group(4))
    vol = area_m2 * depth
    imperial = not m.group(2).startswith("m")
    res.interpretation(rf"{m.group(1)}\ \text{{{'m²' if not imperial else 'ft²'}}} \times {m.group(3)}\ \text{{{m.group(4)}}}",
                       f"{m.group(1)} {'m²' if not imperial else 'ft²'} × {m.group(3)} {m.group(4)}")
    if imperial:
        cuft = vol / 0.0283168466
        res.add(T("Volume"), [_eq(rf"{_f(cuft, 4)}\ \text{{ft}}^3 = {_f(cuft / 27, 3)}\ \text{{yd}}^3", f"{_f(cuft, 4)} ft³ = {_f(cuft / 27, 3)} yd³"),
                              _t(T("%(n)s sacs de 2 pieds cubes", n=math.ceil(cuft / 2 - 1e-9)))], primary=True)
    else:
        res.add(T("Volume"), [_eq(rf"V = {_f(area_m2)} \times {_f(depth)} = {_f(vol, 4)}\ \text{{m}}^3 = {_f(vol * 1000, 4)}\ \text{{L}}",
                                  f"V = {_f(area_m2)} × {_f(depth)} = {_f(vol, 4)} m³ = {_f(vol * 1000, 4)} L"),
                              _t(T("%(n)s sacs de 50 L", n=math.ceil(vol * 1000 / 50 - 1e-9)))], primary=True)
    return True


# ================================================================== household electricity

def _energy_cost(low, res):
    """« coût de 100 kWh à 0,25 €/kWh »: the energy is given, not a power and a duration."""
    m = re.fullmatch(rf"(?:le\s+|the\s+)?(?:co[uû]t|prix|cost|price)\s+(?:de\s+|d'|of\s+)?{_NUM}\s*(k?wh|mwh)\s+(?:à|a|at|pour|for|avec|with)\s+"
                     rf"{_NUM}\s*(€|eur|euros?|\$|cents?|c|ct)?\s*(?:/|par|per|le|the|a|an)\s*kwh\s*\??", low)
    if not m:
        return False
    kwh = float(m.group(1)) * {"wh": 0.001, "kwh": 1, "mwh": 1000}[m.group(2)]
    price = float(m.group(3))
    unit = m.group(4) or ""
    if unit.startswith("c"):
        price /= 100
    cur = "$" if unit in ("$",) or unit.startswith("c") and pick("fr", "en") == "en" else "€" if unit else pick("€", "$")
    cost = kwh * price
    res.interpretation(rf"E = {_f(kwh)}\ \text{{kWh}},\ {_f(price)}\ \text{{{cur}/kWh}}".replace("$", r"\$"), f"E = {_f(kwh)} kWh, {_f(price)} {cur}/kWh")
    res.add(T("Coût"), [_eq(rf"{_f(kwh)} \times {_f(price)} = {_money(cost)}\ \text{{{cur}}}".replace("{$}", r"{\$}"),
                            f"{_f(kwh)} × {_f(price)} = {_money(cost)} {cur}")], primary=True)
    res.add(T("Équivalences"), [_t(T("%(k)s kWh = %(m)s MJ", k=_f(kwh), m=_f(kwh * 3.6)))])
    return True


def _power_cost(low, res):
    m = re.search(rf"{_NUM}\s*(k?w)\b.*?{_NUM}\s*(h|heures?|hours?|min|minutes?)\b(?:\s*(?:par|per|a|/)\s*(jour|day))?.*?{_NUM}\s*(?:€|eur|euros?|\$|cents?|c)?\s*(?:/|par|per|le|the)\s*kwh", low)
    if not m or not re.search(r"co[uû]t|cost|prix|price|consomm|combien|how\s+much|kwh", low):
        return False
    P = float(m.group(1)) * (1000 if m.group(2) == "kw" else 1)
    t = float(m.group(3)) / (60 if m.group(4).startswith("min") else 1)
    price = float(m.group(6))
    if re.search(r"\d\s*(?:cents?|c)\s*(?:/|par|per)", low):
        price /= 100
    daily = bool(m.group(5))
    kwh = P * t / 1000
    cost = kwh * price
    cur = pick("€", "$") if not re.search(r"€|eur", low) else "€"
    if re.search(r"\$|dollar|cent", low):
        cur = "$"
    res.interpretation(rf"P = {_f(P)}\ \text{{W}},\ t = {_f(t)}\ \text{{h}},\ {_f(price)}\ \text{{{cur}/kWh}}".replace("$", r"\$"),
                       f"P = {_f(P)} W, t = {_f(t)} h, {_f(price)} {cur}/kWh")
    res.add(T("Coût"), [_eq(rf"\frac{{{_f(P)} \times {_f(t)}}}{{1000}} = {_f(kwh)}\ \text{{kWh}},\quad {_f(kwh)} \times {_f(price)} = {_money(cost)}\ \text{{{cur}}}".replace("{$}", r"{\$}"),
                            f"{_f(P)} × {_f(t)} / 1000 = {_f(kwh)} kWh, {_f(kwh)} × {_f(price)} = {_money(cost)} {cur}")], primary=True)
    if daily:
        res.add(T("Sur la durée"), [_t(T("par mois (30 jours) : %(c)s %(u)s", c=_money(cost * 30), u=cur)),
                                    _t(T("par an : %(c)s %(u)s (%(k)s kWh)", c=_money(cost * 365), u=cur, k=_f(kwh * 365)))])
    return True


def _battery(low, res):
    m = re.search(rf"{_NUM}\s*(mah|ah|wh)\b.*?{_NUM}\s*(ma|a|w|mw)\b", low)
    if not m or not re.search(r"autonomie|dur[ée]e|batterie|battery|runtime|run\s*time|last|tiendra|how\s+long", low):
        return False
    cap, cu, load, lu = float(m.group(1)), m.group(2), float(m.group(3)), m.group(4)
    if cu in ("mah", "ah") and lu in ("ma", "a"):
        c = cap * (1000 if cu == "ah" else 1)
        i = load * (1000 if lu == "a" else 1)
        hours = c / i
        how = (rf"\frac{{{_f(c)}\ \text{{mAh}}}}{{{_f(i)}\ \text{{mA}}}}", f"{_f(c)} mAh / {_f(i)} mA")
    elif cu == "wh" and lu in ("w", "mw"):
        w = load / (1000 if lu == "mw" else 1)
        hours = cap / w
        how = (rf"\frac{{{_f(cap)}\ \text{{Wh}}}}{{{_f(w)}\ \text{{W}}}}", f"{_f(cap)} Wh / {_f(w)} W")
    else:
        return False
    hh, mm = int(hours), round((hours - int(hours)) * 60)
    if mm == 60:
        hh, mm = hh + 1, 0
    res.interpretation(how[0], how[1])
    res.add(T("Autonomie théorique"), _eq(rf"{how[0]} = {_f(hours)}\ \text{{h}}", f"{how[1]} = {_f(hours)} h",
                                          caption=f"{hh} h {mm:02d} min"), primary=True)
    res.add(T("En pratique"), _t(T("environ %(h)s h avec 80 %% de capacité utile (conversion, vieillissement, froid)", h=_f(hours * 0.8, 3))))
    return True


_RHO = 0.023          # copper in service, Ω·mm²/m (NF C 15-100 calculation value; 0.0172 at 20 °C)


def _voltage_drop(low, res):
    if not re.search(r"chute\s+de\s+tension|voltage\s+drop", low):
        return False
    s = re.search(r"(\d+(?:\.\d+)?)\s*(?:mm\^?2|mm²)", low)
    L = re.search(r"(\d+(?:\.\d+)?)\s*m\b(?!m)", low)
    i = re.search(r"(\d+(?:\.\d+)?)\s*a\b", low)
    if not (s and L and i):
        return False
    S, Lm, I = float(s.group(1)), float(L.group(1)), float(i.group(1))
    v = re.search(r"(\d+(?:\.\d+)?)\s*v\b", low)
    U = float(v.group(1)) if v else 230.0
    tri = bool(re.search(r"triphas|three[- ]phase|400\s*v", low))
    k = math.sqrt(3) if tri else 2
    if tri and not v:
        U = 400.0
    dU = k * _RHO * Lm * I / S
    pct = dU / U * 100
    res.interpretation(rf"S = {_f(S)}\ \text{{mm}}^2,\ L = {_f(Lm)}\ \text{{m}},\ I = {_f(I)}\ \text{{A}},\ U = {_f(U)}\ \text{{V}}",
                       f"S = {_f(S)} mm², L = {_f(Lm)} m, I = {_f(I)} A, U = {_f(U)} V")
    kt, kx = (r"\sqrt{3}", "√3") if tri else ("2", "2")
    res.add(T("Chute de tension"), [_eq(rf"\Delta U = \frac{{{kt}\,\rho L I}}{{S}} = \frac{{{kt} \times {_RHO} \times {_f(Lm)} \times {_f(I)}}}{{{_f(S)}}} = {_f(dU, 3)}\ \text{{V}}",
                                        f"ΔU = {kx} ρ L I / S = {_f(dU, 3)} V"),
                                    _t(T("soit %(p)s de %(u)s V", p=f"{_f(pct, 3)} %", u=_f(U)))], primary=True)
    verdict = (T("Conforme pour l'éclairage (3 % au plus) et les autres usages (5 %).") if pct <= 3 else
               T("Conforme pour les prises et autres usages (5 % au plus), trop pour l'éclairage (3 %).") if pct <= 5 else
               T("Trop élevée (plus de 5 %) : augmentez la section."))
    res.add(T("Verdict (NF C 15-100)"), note(verdict))
    res.add(T("Remarque"), note(T("Cuivre, ρ = 0,023 Ω·mm²/m (valeur de calcul en service ; 0,0172 à 20 °C), cos φ = 1, monophasé : aller et retour.")))
    return True


_SECTIONS = [(16, 1.5), (20, 2.5), (25, 4.0), (32, 6.0), (40, 10.0), (63, 16.0)]        # breaker (A) -> copper mm², NF C 15-100 usual
_AWG = [(15, 14), (20, 12), (30, 10), (40, 8), (55, 6), (70, 4), (95, 2)]                 # amps -> AWG, NEC 60/75 °C usual


def _awg_mm2(n):
    d = 0.127 * 92 ** ((36 - n) / 39)
    return math.pi / 4 * d * d


def _cable_size(low, res):
    mf = re.search(r"section\s+(?:de\s+|du\s+|d'un\s+)?(?:cable|fil)\s+(?:pour\s+)?(\d+(?:\.\d+)?)\s*a\b(?:.*?(\d+(?:\.\d+)?)\s*m\b)?", low)
    me = re.search(r"(?:wire\s+gauge|wire\s+size|awg)\s+(?:for\s+)?(\d+(?:\.\d+)?)\s*(?:a|amps?)\b(?:.*?(\d+(?:\.\d+)?)\s*(?:ft|feet)\b)?", low)
    ma = re.search(r"\b(\d{1,2})\s*awg\s+(?:en|in|to)\s+mm", low)
    if ma:
        n = int(ma.group(1))
        res.interpretation(rf"{n}\ \text{{AWG}}", f"{n} AWG")
        res.add(T("Section"), _eq(rf"{_f(_awg_mm2(n), 3)}\ \text{{mm}}^2", f"{_f(_awg_mm2(n), 3)} mm²",
                                  caption=T("diamètre %(d)s mm", d=_f(0.127 * 92 ** ((36 - n) / 39), 3))), primary=True)
        return True
    if not (mf or me):
        return False
    I = float((mf or me).group(1))
    if mf:
        sec = next((s for a, s in _SECTIONS if I <= a), None)
        if sec is None:
            raise ParseError(T("Au-delà de 63 A, le calcul dépend du mode de pose : voyez un électricien."))
        lines = [_t(T("%(s)s mm² de cuivre (disjoncteur de %(a)s A)", s=_f(sec), a=next(a for a, s in _SECTIONS if I <= a)))]
        if mf.group(2):
            L = float(mf.group(2))
            dU = 2 * _RHO * L * I / sec
            while dU / 230 > 0.05 and sec < 16:
                sec = next(s for a, s in _SECTIONS if s > sec)
                dU = 2 * _RHO * L * I / sec
            lines.insert(0, _t(T("sur %(l)s m : %(s)s mm², chute de tension %(p)s", l=_f(L), s=_f(sec), p=f"{_f(dU / 230 * 100, 3)} %")))
        res.interpretation(rf"I = {_f(I)}\ \text{{A}}", f"I = {_f(I)} A")
        res.add(T("Section conseillée"), lines, primary=True)
        res.add(T("Repères (NF C 15-100, logement)"), note(T("1,5 mm² : éclairage (16 A) ; 2,5 mm² : prises (20 A) ; 6 mm² : plaque de cuisson (32 A) ; "
                                                             "10 mm² : 40 A. La longueur peut imposer plus gros (chute de tension 3 % en éclairage, 5 % ailleurs).")))
        return True
    awg = next((g for a, g in _AWG if I <= a), None)
    if awg is None:
        raise ParseError(T("Au-delà de 95 A, voyez les tables complètes du NEC."))
    res.interpretation(rf"I = {_f(I)}\ \text{{A}}", f"I = {_f(I)} A")
    res.add(T("Calibre conseillé"), _t(T("%(g)s AWG en cuivre (%(m)s mm²)", g=awg, m=_f(_awg_mm2(awg), 3))), primary=True)
    res.add(T("Repères (NEC, cuivre)"), note(T("14 AWG : 15 A ; 12 AWG : 20 A ; 10 AWG : 30 A ; 8 AWG : 40 A ; 6 AWG : 55 A. Les longues distances "
                                               "imposent souvent un calibre de plus (chute de tension de 3 %).")))
    return True


# ================================================================== cars

_MPG_US = 235.214583      # L/100 km × mpg (US)
_MPG_UK = 282.480936


def _fuel(low, res):
    m = re.search(rf"{_NUM}\s*(?:l|litres?|liters?)\s*/\s*100\s*(?:km)?\s*(?:en|in|to)\s*(mpg|miles?\s+per\s+gallon|km\s*/\s*l)(?:\s*\(?(uk|us|imp\w*)\)?)?", low)
    m2 = re.search(rf"{_NUM}\s*(mpg|miles?\s+per\s+gallon)(?:\s*\(?(uk|us|imp\w*)\)?)?\s*(?:en|in|to)\s*(?:l|litres?|liters?)\s*/\s*100", low)
    if m:
        l100 = float(m.group(1))
        if l100 <= 0:
            return False
        res.interpretation(rf"{_f(l100)}\ \text{{L/100 km}}", f"{_f(l100)} L/100 km")
        res.add(T("Consommation"), [_t(f"{_f(_MPG_US / l100)} mpg (US)"), _t(f"{_f(_MPG_UK / l100)} mpg (UK)"),
                                    _t(f"{_f(100 / l100)} km/L")], primary=True)
        res.add(T("Formule"), note(T("mpg (US) = 235,2 ÷ (L/100 km) ; mpg (UK, gallon impérial) = 282,5 ÷ (L/100 km).")))
        return True
    if m2:
        mpg = float(m2.group(1))
        if mpg <= 0:
            return False
        uk = bool(m2.group(3) and m2.group(3) != "us")
        k = _MPG_UK if uk else _MPG_US
        res.interpretation(rf"{_f(mpg)}\ \text{{mpg ({'UK' if uk else 'US'})}}", f"{_f(mpg)} mpg ({'UK' if uk else 'US'})")
        res.add(T("Consommation"), [_eq(rf"\frac{{{_f(k, 5)}}}{{{_f(mpg)}}} = {_f(k / mpg)}\ \text{{L/100 km}}", f"{_f(k, 5)} / {_f(mpg)} = {_f(k / mpg)} L/100 km"),
                                    _t(f"{_f(mpg * 1.609344 / (4.54609 if uk else 3.785411784))} km/L")], primary=True)
        return True
    return False


def _trip(low, res):
    m = re.search(rf"{_NUM}\s*km\b.*?{_NUM}\s*(?:l|litres?)\s*/\s*100(?:\s*km)?.*?{_NUM}\s*(?:€|eur|euros?|\$)\s*(?:/\s*l|le\s+litre|par\s+litre|the\s+litre|per\s+lit)?", low)
    mc = re.search(r"empreinte\s+carbone|co2|carbon\s+footprint|emissions?", low)
    if m and re.search(r"co[uû]t|cost|prix|price|budget|combien|carburant|essence|gazole|diesel|fuel|trajet|trip", low):
        d, c, p = float(m.group(1)), float(m.group(2)), float(m.group(3))
        litres = d * c / 100
        cur = "$" if re.search(r"\$|dollar", low) else "€"
        res.interpretation(rf"{_f(d)}\ \text{{km}},\ {_f(c)}\ \text{{L/100 km}},\ {_f(p)}\ \text{{{cur}/L}}".replace("$", r"\$"),
                           f"{_f(d)} km, {_f(c)} L/100 km, {_f(p)} {cur}/L")
        res.add(T("Coût du carburant"), [_eq(rf"\frac{{{_f(d)} \times {_f(c)}}}{{100}} = {_f(litres)}\ \text{{L}},\quad {_f(litres)} \times {_f(p)} = {_money(litres * p)}\ \text{{{cur}}}".replace("{$}", r"{\$}"),
                                             f"{_f(d)} × {_f(c)} / 100 = {_f(litres)} L, {_f(litres)} × {_f(p)} = {_money(litres * p)} {cur}")], primary=True)
        diesel = bool(re.search(r"gazole|diesel", low))
        res.add(T("Émissions de CO₂ (combustion)"), _t(T("%(k)s kg (%(f)s kg par litre de %(c)s)", k=_f(litres * (2.68 if diesel else 2.31), 3),
                                                       f="2.68" if diesel else "2.31", c=T("gazole") if diesel else T("essence"))))
        return True
    if mc and re.search(r"voiture|car\b|auto", low):
        md = re.search(rf"{_NUM}\s*km\b", low)
        if not md:
            return False
        d = float(md.group(1))
        mcons = re.search(rf"{_NUM}\s*(?:l|litres?)\s*/\s*100", low)
        c = float(mcons.group(1)) if mcons else 6.5
        diesel = bool(re.search(r"gazole|diesel", low))
        f = 2.68 if diesel else 2.31
        litres = d * c / 100
        res.interpretation(rf"{_f(d)}\ \text{{km}},\ {_f(c)}\ \text{{L/100 km}}", f"{_f(d)} km, {_f(c)} L/100 km")
        res.add(T("Émissions de CO₂"), _eq(rf"{_f(litres)}\ \text{{L}} \times {f}\ \text{{kg/L}} = {_f(litres * f, 3)}\ \text{{kg}}",
                                           f"{_f(litres)} L × {f} kg/L = {_f(litres * f, 3)} kg"), primary=True)
        notes = [note(T("Combustion seule : avec l'extraction et le raffinage, comptez environ 20 % de plus."))]
        if not mcons:
            notes.insert(0, note(T("Consommation supposée : 6,5 L/100 km d'essence ; précisez « à 5 L/100 km » ou « diesel ».")))
        res.add(T("Remarques"), notes)
        return True
    return False


# ================================================================== money

def _tip(low, res):
    m = (re.search(rf"(?:pourboire|tip)\s+(?:de\s+|of\s+)?{_NUM}\s*%\s+(?:sur|on|de|for)\s+(?:une\s+addition\s+de\s+|a\s+bill\s+of\s+)?{_NUM}", low)
         or re.search(rf"{_NUM}\s*%\s+(?:de\s+)?(?:pourboire|tip)\s+(?:sur|on|de|for)\s+(?:une\s+addition\s+de\s+|a\s+bill\s+of\s+)?{_NUM}", low))
    ms = (re.search(rf"(?:split|partager|diviser|r[ée]partir)\s+{_NUM}\s*(?:€|\$|dollars?|euros?)?\s+(?:among|between|by|entre|en|pour)\s+(\d+)\s*(?:people|persons|personnes|convives)?"
                    rf"(?:.*?{_NUM}\s*%\s*(?:tip|pourboire))?", low)
          or re.search(rf"(?:addition|bill)\s+(?:de\s+|of\s+)?{_NUM}.*?(\d+)\s*(?:personnes|people).*?(?:{_NUM}\s*%)?", low))
    if not (m or ms):
        return False
    cur = "$" if re.search(r"\$|dollar", low) else ("€" if re.search(r"€|euro", low) else pick("€", "$"))
    if m:
        pct, bill = float(m.group(1)), float(m.group(2))
        people = re.search(r"(\d+)\s*(?:personnes|people|persons|convives)", low)
        if not people:
            return False            # a plain tip is answered by the percentage handler
        n = int(people.group(1))
    else:
        bill, n = float(ms.group(1)), int(ms.group(2))
        pct = float(ms.group(3)) if ms.lastindex and ms.lastindex >= 3 and ms.group(3) else 0.0
    if n < 2 or n > 1000:
        return False
    tip = bill * pct / 100
    total = bill + tip
    who = T("%(n)s personnes", n=n)
    if pct:
        res.interpretation(rf"{_money(bill)}\ \text{{{cur}}},\ {_f(pct)}\,\%,\ \text{{{who}}}".replace("{$}", r"{\$}"), f"{_money(bill)} {cur}, {_f(pct)} %, {who}")
    else:
        res.interpretation(rf"{_money(bill)}\ \text{{{cur}}},\ \text{{{who}}}".replace("{$}", r"{\$}"), f"{_money(bill)} {cur}, {who}")
    lines = []
    if pct:
        lines.append(_t(T("pourboire : %(t)s %(c)s ; total : %(s)s %(c)s", t=_money(tip), s=_money(total), c=cur)))
    if n > 1:
        lines.insert(0, _t(T("%(p)s %(c)s par personne", p=_money(total / n), c=cur)))
    res.add(T("Par personne"), lines, primary=True)
    return True


def _unit_price(low, res):
    m = (re.search(rf"prix\s+au\s+(kilo|kg|litre|l)\s*(?:de\s+)?{_NUM}\s*(?:€|\$|eur)?\s*(?:les|le|la|pour|the|for)?\s*{_NUM}\s*(g|kg|ml|cl|l)\b", low)
         or re.search(rf"(?:unit\s+price|price\s+per\s+(kg|kilo|pound|lb|liter|litre|l))\s*(?:of\s+)?[$€£]?{_NUM}\s*(?:\$|€|£)?\s*(?:for|per)\s+{_NUM}\s*(g|kg|ml|cl|l|oz|lb)\b", low))
    if not m:
        return False
    per, price, qty, unit = m.group(1) or "kg", float(m.group(2)), float(m.group(3)), m.group(4)
    to_base = {"g": 0.001, "kg": 1, "ml": 0.001, "cl": 0.01, "l": 1, "oz": 0.028349523125, "lb": 0.45359237}[unit]
    base = qty * to_base
    if base <= 0:
        return False
    label = "kg" if unit in ("g", "kg", "oz", "lb") else "L"
    up = price / base
    cur = "$" if re.search(r"\$|dollar", low) else "€" if re.search(r"€|\beur(?:os?)?\b", low) else "£" if "£" in low else ""      # none given: none shown
    per = f"{cur}/{label}" if cur else T("par %(u)s", u=label)
    res.interpretation((rf"{_money(price)}\ \text{{{cur}}} / {_f(qty)}\ \text{{{unit}}}" if cur else rf"{_money(price)} / {_f(qty)}\ \text{{{unit}}}").replace("{$}", r"{\$}"),
                       f"{_money(price)} {cur} / {_f(qty)} {unit}" if cur else f"{_money(price)} / {_f(qty)} {unit}")
    res.add(T("Prix au %(u)s", u=label), _eq(rf"\frac{{{_money(price)}}}{{{_f(base)}}} = {_money(up)}\ \text{{{per}}}".replace("{$", r"{\$"),
                                            f"{_money(price)} / {_f(base)} = {_money(up)} {per}"), primary=True)
    return True


def _tax(low, res):
    # Quebec: GST 5 % + QST 9.975 % on the price before tax
    mq = re.search(rf"(?:taxes?|tps\s*(?:et|\+)\s*tvq|gst\s*(?:and|\+)\s*qst)\s+(?:au\s+quebec\s+|in\s+quebec\s+|du\s+quebec\s+)?(?:sur|on)\s+{_NUM}\s*\$?|{_NUM}\s*\$\s+(?:plus\s+taxes|avant\s+taxes|before\s+tax(?:es)?)(?:\s+(?:au|in)\s+quebec)?", low)
    if mq and (re.search(r"quebec|tps|tvq|gst|qst", low)):
        base = float(mq.group(1) or mq.group(2))
        gst, qst = base * 0.05, base * 0.09975
        res.interpretation(rf"{_money(base)}\ \text{{\$}}", f"{_money(base)} $")
        res.add(T("Prix taxes comprises"), [_eq(rf"{_money(base)} + {_money(gst)} + {_money(qst)} = {_money(base + gst + qst)}\ \text{{\$}}",
                                                f"{_money(base)} + {_money(gst)} + {_money(qst)} = {_money(base + gst + qst)} $")], primary=True)
        res.add(T("Détail"), [_t(T("TPS (5 %%) : %(t)s $", t=_money(gst))), _t(T("TVQ (9,975 %%) : %(t)s $", t=_money(qst))),
                              _t(T("total des taxes : 14,975 %% = %(t)s $", t=_money(gst + qst)))])
        return True
    # France: TTC -> HT, « prix TTC 120 € TVA 20 % en HT », « 120 € TTC en HT », « 100 € HT en TTC »
    m = (re.search(rf"(?:prix\s+)?ttc\s+(?:de\s+)?{_NUM}\s*(?:€|eur|euros?)?\s*(?:,?\s*(?:tva|taux)\s+(?:de\s+|a\s+)?{_NUM}\s*%)?\s*(?:en|->|vers)\s+ht", low)
         or re.search(rf"{_NUM}\s*(?:€|eur|euros?)?\s*ttc\s*(?:,?\s*(?:tva|taux)\s+(?:de\s+|a\s+)?{_NUM}\s*%)?\s*(?:en|->|vers)\s+(?:prix\s+)?ht", low))
    mh = re.search(rf"{_NUM}\s*(?:€|eur|euros?)?\s*ht\s*(?:,?\s*(?:tva|taux)\s+(?:de\s+|a\s+)?{_NUM}\s*%)?\s*(?:en|->|vers)\s+(?:prix\s+)?ttc", low)
    if not (m or mh):
        return False
    mm = m or mh
    amount = float(mm.group(1))
    mr = re.search(r"(?:tva|taux)\s+(?:de\s+|a\s+)?(\d+(?:\.\d+)?)\s*%", low)
    rate_given = mr.group(1) if mr else mm.group(2)
    rate = float(rate_given) if rate_given else 20.0
    res.interpretation(rf"{_money(amount)}\ \text{{€ {'TTC' if m else 'HT'}}},\ \text{{TVA}}\ {_f(rate)}\,\%", f"{_money(amount)} € {'TTC' if m else 'HT'}, TVA {_f(rate)} %")
    if m:
        ht = amount / (1 + rate / 100)
        res.add(T("Prix HT"), _eq(rf"\frac{{{_money(amount)}}}{{{_f(1 + rate / 100)}}} = {_money(ht)}\ \text{{€}}", f"{_money(amount)} / {_f(1 + rate / 100)} = {_money(ht)} €"), primary=True)
        res.add(T("TVA"), _t(f"{_money(amount - ht)} €"))
    else:
        ttc = amount * (1 + rate / 100)
        res.add(T("Prix TTC"), _eq(rf"{_money(amount)} \times {_f(1 + rate / 100)} = {_money(ttc)}\ \text{{€}}", f"{_money(amount)} × {_f(1 + rate / 100)} = {_money(ttc)} €"), primary=True)
        res.add(T("TVA"), _t(f"{_money(ttc - amount)} €"))
    notes = [note(T("Diviser par 1,2 n'est pas retirer 20 % : le taux s'applique au prix HT."))] if m else []
    if not rate_given:
        notes.insert(0, note(T("Taux normal de 20 % supposé (France) ; taux réduits : 10 %, 5,5 %, 2,1 %.")))
    if notes:
        res.add(T("Remarques"), notes)
    return True


# ================================================================== entry point

_CUE = re.compile(r"taxes?|peinture|paint|carreaux?|tiles?|b[ée]ton|concrete|dalle|slab|parpaing|briques?|bricks?|blocks?|pente|slope|grade|pitch|"
                  r"inclinaison|escalier|stairs?|blondel|paillis|mulch|terreau|soil|gravi?er|gravel|sable|sand|kwh|batterie|battery|"
                  r"autonomie|runtime|chute\s+de\s+tension|voltage\s+drop|section|awg|wire|mpg|/\s*100|carbone|co2|carbon|emission|"
                  r"pourboire|tip\b|split|partager|addition|bill\b|prix\s+au|unit\s+price|price\s+per|ttc|\bht\b|tps|tvq|gst|qst|quebec", re.I)


def handle_home(q, res):
    low = re.sub(r"\s+", " ", strip_accents(q.lower().replace("’", "'"))).strip().rstrip("?").strip()
    if not _CUE.search(low):
        return False
    low = low.replace("×", "x")
    for f in (_paint, _tiles, _concrete, _blocks, _stairs, _roof, _mulch, _voltage_drop, _cable_size, _energy_cost, _power_cost, _battery, _fuel,
              _trip, _tip, _unit_price, _tax):
        if f(low, res):
            return True
    return False
