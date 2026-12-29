"""Physics: temperatures, units and constants, photons, everyday physics formulas."""

from __future__ import annotations

import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from ..units import (split_conversion, convert_temperature, temperature_difference, find_constant, related_conversions, try_unit_conversion,
                     unit_label, unit_text)
from .common import colon, item, note, _num_after, num_str, _sci, sci, _sym_text, tex


# ================================================================== handlers

def handle_temperature(q, res):
    r = convert_temperature(q)
    delta = None if r else temperature_difference(q)
    if delta:
        r = delta
    if not r:
        return False
    value, src, dst, results = r
    sym = {"C": r"^\circ\mathrm{C}", "F": r"^\circ\mathrm{F}", "K": r"\,\mathrm{K}"}
    txts = {"C": "°C", "F": "°F", "K": "K"}
    vs = tex(value) if value.is_Integer else num_str(value, 8)[0]          # 98.6 °F, not 493/5 °F
    res.interpretation(rf"{vs}{sym[src]} \;\to\; {sym[dst].lstrip('^').lstrip(chr(92)+',')}",
                       f"{vs} {txts[src]} → {txts[dst]}")

    def fmt(kind):
        s, exact = num_str(results[kind], 8)
        rel = "" if exact else r"\approx "
        return item(latex=f"{rel}{s}{sym[kind]}", text=f"{'' if exact else '≈ '}{s} {txts[kind]}")

    res.add(T("Résultat"), [fmt(dst)], primary=True)
    res.add(T("Autres unités"), [fmt(k) for k in "CFK" if k not in (src, dst)])
    if delta:
        res.add(T("Écart de température"), note(T("Un écart se convertit sans décalage : 1 °C = 1 K = 1,8 °F "
                                                 "(et non 33,8 °F, qui est la température de 1 °C).")))
    return True


def handle_constant(q, res):
    c = find_constant(q)
    if not c:
        return False
    name, quantity, symbol, si = c
    value = sp.physics.units.convert_to(quantity, si)
    res.interpretation(rf"\text{{{name}}}\;({symbol})", name)
    ratio = sp.simplify(value / si)
    sl, st = sci(ratio, 12)
    res.add(T("Valeur"), item(latex=f"{symbol} = {sl}\\;{unit_label(si)}", text=f"{_sym_text(symbol)} = {st} {unit_text(si)}"),
            primary=True)
    conv = sp.physics.units.convert_to(
        quantity, [sp.physics.units.meter, sp.physics.units.kg, sp.physics.units.second, sp.physics.units.ampere,
                   sp.physics.units.kelvin, sp.physics.units.mol])
    coeff, base = conv.as_independent(*conv.atoms(sp.physics.units.Quantity), as_Add=False)   # π stays in the number
    if sp.srepr(base) != sp.srepr(si):
        bl, bt = sci(coeff, 12)
        res.add(T("Unités SI de base"), item(latex=f"{bl}\\;{unit_label(base)}", text=f"{bt} {unit_text(base)}"))
    return True


# units whose size depends on the country or the period: say which one was taken
_UNIT_NOTES = [
    (r"\bpintes?\b", lambda: T("Pinte prise au sens impérial (britannique) : 568,261 mL. La pinte américaine vaut 473,176 mL ; "
                               "au Québec, la pinte légale ancienne valait 1,136 L.")),
    (r"\bpints?\b(?!.*\b(?:uk|imperial|british)\b)", lambda: T("Pinte américaine : 473,176 mL (la pinte impériale vaut 568,261 mL).")),
    (r"\bgallons?\b(?!.*\b(?:imperial|imp[eé]rial|uk|british)\b)", lambda: T("Gallon américain : 3,785 L (le gallon impérial vaut 4,546 L).")),
    (r"\blieues?\b", lambda: T("Lieue métrique : 4 km (l'ancienne lieue de poste valait environ 3,9 km, la lieue commune environ 4,4 km).")),
    (r"\bmilles?\s+marins?\b|\bmiles?\s+marins?\b|\bnautical\s+miles?\b|\bnmi\b|\bn[oœ]uds?\b|\bknots?\b",
     lambda: T("Mille marin international : 1 852 m exactement ; 1 nœud = 1 mille marin par heure.")),
    (r"\b[KMGT]i[oB]\b", lambda: T("Préfixes binaires : 1 Kio = 1 024 octets, 1 Mio = 1 024 Kio ; 1 Mo = 10⁶ octets.")),
    (r"\bbtu\b", lambda: T("BTU international (IT) : 1 055,056 J.")),
    (r"^(?!.*(?:light|lumiere)).*\b(?:ans?|annees?|years?|yr|siecles?|decennies?|millenaires?|century|centuries|decades?|millennium)\b",
     lambda: T("Année tropique : 365,24219 jours (année civile : 365 jours ; année julienne, celle de l'année-lumière : 365,25 jours).")),
    (r"\btorr\b", lambda: T("1 Torr = 101 325/760 Pa ≈ 133,322 368 Pa, un peu moins que 1 mmHg (133,322 387 Pa).")),
    (r"\b(?:au|ua)\b|astronomi", lambda: T("Unité astronomique : 149 597 870 700 m exactement (UAI, 2012).")),
]

_TRAILING_AMOUNT = re.compile(r"^\s*(?P<src>[^\d=]+?)\s+(?P<op>to|in|into|en|vers)\s+(?P<tgt>[^\d=]+?)\s+(?P<n>\d+(?:\.\d+)?)"
                              r"(?:\s+(?P<again>[^\d=]+?))?\s*$", re.I)


def handle_units(q, res):
    # « knots to mph 30 », « nœuds en km/h 20 nœuds »: the amount written last belongs to the source unit
    m = _TRAILING_AMOUNT.match(q)
    if m and (not m.group("again") or m.group("again").strip().lower() == m.group("src").strip().lower()):
        if handle_units(f"{m.group('n')} {m.group('src').strip()} {m.group('op')} {m.group('tgt').strip()}", res):
            return True
    try:
        r = try_unit_conversion(q)
    except ParseError:
        raise
    except Exception:
        return False
    if not r:
        return False
    source, target, ratio = r
    tl, tt = unit_label(target), unit_text(target)
    raw = split_conversion(q)
    if raw and re.match(r"\d", tt) and re.fullmatch(r"[A-Za-zÀ-ÿ/]+", raw[1].strip()):   # Mio, Mo/s, kgf: as written, not "1048576 o"
        tt = raw[1].strip()
        tl = r"\text{" + tt + "}"
    coeff = source.as_coeff_Mul()[0]
    if raw and (coeff == 1 or str(coeff) not in raw[0]):        # 1 cal = 523/125 J, 1 To = 10^12 o: as written
        # 1 cal -> J would read "523/125 J"; 2.5 jours -> "2.50000 j": show the quantity as written
        res.interpretation(rf"\text{{{raw[0]}}} \;\to\; {tl}", f"{raw[0]} → {tt}")
    else:
        res.interpretation(rf"{unit_label(source)} \;\to\; {tl}", f"{unit_text(source)} → {tt}")
    s, exact = num_str(ratio, 10)
    if ratio != 0 and (abs(ratio) < sp.Rational(1, 10**4) or abs(ratio) >= 10**15 and not ratio.is_Integer):     # 1 eV -> 1.602176634 × 10^-19 J
        exact = False
        if ratio.is_Rational and set(sp.factorint(ratio.q)) <= {2, 5}:
            k = max(sp.multiplicity(2, ratio.q), sp.multiplicity(5, ratio.q))
            exact = len(str(abs(ratio.p) * 10**k // ratio.q).strip("0")) <= 10
        sl, s = sci(ratio, 10)
    else:
        sl = s
    items = [item(latex=f"{'' if exact else chr(92) + 'approx '}{sl}\\;{tl}", text=f"{'' if exact else '≈ '}{s} {tt}")]
    if ratio.is_Rational and ratio.q != 1 and ratio.q < 10**6:
        items.append(item(latex=f"{tex(ratio)}\\;{tl}", text=f"{ratio} {tt}", caption=T("Valeur exacte")))
    res.add(T("Résultat"), items, primary=True)
    told = [text() for pat, text in _UNIT_NOTES if re.search(pat, strip_accents(q), re.I)]
    if told:
        res.add(T("Unités"), [note(t) for t in told[:2]])

    def others():
        excluded = [target, source.as_coeff_Mul()[1]]
        amount = re.match(r"\s*(\d+(?:\.\d+)?)\s*[^\d\s.]", raw[0]) if raw else None
        if amount and float(amount.group(1)) != 0:                 # 1 acre: not "1 acres" again
            excluded.append(source / sp.Rational(amount.group(1)))
        out, si = related_conversions(source, exclude=tuple(excluded))
        rows = [item(latex=f"{sci(r, 8)[0]}\\;{unit_label(unit)}", text=f"{sci(r, 8)[1]} {unit_text(unit)}")
                for r, unit in out]
        coeff, units_part = si.as_coeff_Mul()
        rows.append(item(latex=f"{sci(coeff, 8)[0]}\\;{unit_label(units_part)}",
                         text=f"{sci(coeff, 8)[1]} {unit_text(units_part)}", caption=T("Unités SI de base")))
        seen, unique = {items[0]["text"].lstrip("≈ ")}, []
        for row in rows:                                           # 1000 kg listed, then again as SI base units
            if row["text"] not in seen:
                seen.add(row["text"])
                unique.append(row)
        return unique

    res.pod(T("Autres conversions"), others)
    return True


# ================================================================== photons

_PHOTON = re.compile(
    r"^(?:(?:l['’]\s*)?[eé]nergie\s+(?:d['’]\s*un|du|of\s+an?|of\s+the)\s+photon|photon\s+energy|energy\s+of\s+(?:an?|the)\s+photon|"
    r"photon)\s*(?:de|of|at|à|a|with|avec|d['’]\s*une?|for)?\s*(?:(?:la\s+|une\s+|a\s+)?(?:longueur\s+d['’]\s*onde|wavelength|"
    r"fr[eé]quence|frequency)\s*)?(?:de|of|=|:)?\s*(?P<v>.+?)\s*\??$", re.I)
_PHOTON_EN = re.compile(r"^(?:the\s+)?(?P<ask>energy|frequency|wavelength)\s+of\s+(?:an?\s+)?(?P<v>\d.+?)\s+(?:photon|light|radiation)\s*\??$", re.I)
_PHOTON_ASK = re.compile(
    r"^(?:la\s+|l'\s*|the\s+)?(?P<ask>fr[eé]quence|longueur\s+d'\s*onde|[eé]nergie|frequency|wavelength|energy)\s+"
    r"(?:d'\s*une?|du|de\s+la|of\s+(?:an?|the)?)\s*(?:lumi[eè]re|photon|rayonnement|onde|light|radiation|wave)\s+"
    r"(?:de|of|at|à|with|avec)?\s*(?:(?:longueur\s+d'\s*onde|wavelength|fr[eé]quence|frequency|[eé]nergie|energy)\s*)?(?:de|of|=|:)?\s*"
    r"(?P<v>\d.+?)\s*\??$", re.I)
_BANDS = [(1e-11, lambda: T("rayons gamma")), (1e-8, lambda: T("rayons X")), (3.8e-7, lambda: T("ultraviolet")),
          (4.5e-7, lambda: T("lumière visible (violet)")), (4.95e-7, lambda: T("lumière visible (bleu)")),
          (5.7e-7, lambda: T("lumière visible (vert)")), (5.9e-7, lambda: T("lumière visible (jaune)")),
          (6.2e-7, lambda: T("lumière visible (orange)")), (7.5e-7, lambda: T("lumière visible (rouge)")),
          (1e-3, lambda: T("infrarouge")), (1.0, lambda: T("micro-ondes")), (float("inf"), lambda: T("ondes radio"))]


def handle_wave_relation(q, res):
    """v = λ f for a mechanical wave when the speed is given: « fréquence d'une onde de longueur d'onde 2 m et de vitesse
    340 m/s » (without a speed, handle_photon takes c)."""
    low = q.lower().replace("’", "'")
    if not re.search(r"\bondes?\b|\bwaves?\b|longueur\s+d'onde|wavelength|\bsons?\b|\bsound\b", low):
        return False
    if not re.search(r"fr[eé]quence|frequency|longueur\s+d'onde|wavelength|c[eé]l[eé]rit[eé]|vitesse|speed|velocity", low):
        return False
    vals, raw = _pv(q)
    if len(vals.get("v", [])) != 1 or ("l" in vals) == ("f" in vals) or len(vals.get("l", vals.get("f", []))) != 1:
        return False
    v = vals["v"][0]
    if "l" in vals:
        lam = vals["l"][0]
        if lam <= 0:
            raise ParseError(T("La longueur d'onde doit être positive."))
        _interp_parts(res, T("onde"), [("λ", raw["l"][0]), ("v", raw["v"][0])])
        f = v / lam
        _phys_pods(res, T("Fréquence"), r"f = \frac{v}{\lambda}", "f = v / λ", rf"f = \frac{{{_sci(v)[0]}}}{{{_sci(lam)[0]}}}", f,
                   r"\mathrm{Hz}", "Hz", [_q(1 / f, r"\mathrm{s}", "s", caption=T("période T = 1/f"))])
    else:
        f = vals["f"][0]
        if f <= 0:
            raise ParseError(T("La fréquence doit être positive."))
        _interp_parts(res, T("onde"), [("f", raw["f"][0]), ("v", raw["v"][0])])
        _phys_pods(res, T("Longueur d'onde"), r"\lambda = \frac{v}{f}", "λ = v / f", rf"\lambda = \frac{{{_sci(v)[0]}}}{{{_sci(f)[0]}}}",
                   v / f, r"\mathrm{m}", "m", [_q(1 / f, r"\mathrm{s}", "s", caption=T("période T = 1/f"))])
    return True


def handle_photon(q, res):
    m = _PHOTON_ASK.match(q.strip()) or _PHOTON.match(q.strip()) or _PHOTON_EN.match(q.strip())
    if not m:
        return False
    ask = strip_accents((m.groupdict().get("ask") or "energie").lower())
    ask = "f" if ask.startswith("fr") else "l" if ask.startswith(("longueur", "wave")) else "E"
    import sympy.physics.units as u
    from ..units import parse_quantity
    try:
        qty = parse_quantity(m.group("v"))
    except ParseError:
        return False
    h, c, eV = u.planck, u.speed_of_light, u.electronvolt

    def pure(expr, unit):
        v = sp.simplify(u.convert_to(expr, unit) / unit)
        return v if not v.atoms(u.Quantity) else None

    lam = pure(qty, u.meter)
    if lam is None:
        f = pure(qty, u.hertz)
        if f is not None:
            lam = pure(c / (f * u.hertz), u.meter)
        else:
            e = pure(qty, u.joule)
            if e is None:
                return False
            lam = pure(h * c / (e * u.joule), u.meter)
    if lam is None or not lam.is_positive:
        raise ParseError(T("Donnez une longueur d'onde, une fréquence ou une énergie positive."))
    lam_m = float(lam)
    E_J = float(pure(h * c / (lam * u.meter), u.joule))
    E_eV = float(pure(h * c / (lam * u.meter), eV))
    f_Hz = float(pure(c / (lam * u.meter), u.hertz))
    res.interpretation(rf"\text{{{T('photon')} ({m.group('v')})}}", f"{T('photon')} ({m.group('v')})")
    el, et = sci(E_J, 6)
    vl, vt = sci(E_eV, 6)
    energy = [item(latex=rf"E = \frac{{hc}}{{\lambda}} = {el}\;\text{{J}}", text=f"E = hc/λ = {et} J"),
              item(latex=rf"E = {vl}\;\text{{eV}}", text=f"E = {vt} eV")]
    ll, lt = sci(lam_m * 1e9, 6)
    fl, ft = sci(f_Hz, 6)
    lam_item = item(latex=rf"\lambda = {ll}\;\text{{nm}}", text=f"λ = {lt} nm")
    f_item = item(latex=rf"f = \frac{{c}}{{\lambda}} = {fl}\;\text{{Hz}}", text=f"f = c/λ = {ft} Hz")
    if ask == "f":
        res.add(T("Fréquence"), f_item, primary=True)
        res.add(T("Longueur d'onde"), lam_item)
        res.add(T("Énergie du photon"), energy)
    elif ask == "l":
        res.add(T("Longueur d'onde"), [lam_item, item(latex=rf"\lambda = \frac{{hc}}{{E}}", text="λ = hc/E")], primary=True)
        res.add(T("Fréquence"), f_item)
        res.add(T("Énergie du photon"), energy)
    else:
        res.add(T("Énergie"), energy, primary=True)
        res.add(T("Onde associée"), [lam_item, f_item])
    band = next(name for limit, name in _BANDS if lam_m < limit)
    res.add(T("Domaine"), note(band()))
    return True


# ================================================================== everyday physics

_G0 = sp.Rational("9.80665")
_GRAVITY = {"lune": sp.Rational("1.62"), "moon": sp.Rational("1.62"), "mars": sp.Rational("3.71"),
            "jupiter": sp.Rational("24.79"), "venus": sp.Rational("8.87"), "vénus": sp.Rational("8.87"),
            "mercure": sp.Rational("3.7"), "mercury": sp.Rational("3.7"), "soleil": sp.Rational(274), "sun": sp.Rational(274)}
_PHYS_UNITS = {
    "kg": ("m", 1), "g": ("m", sp.Rational(1, 1000)), "mg": ("m", sp.Rational(1, 10**6)), "t": ("m", 1000),
    "tonnes": ("m", 1000), "tonne": ("m", 1000),
    "m": ("l", 1), "cm": ("l", sp.Rational(1, 100)), "mm": ("l", sp.Rational(1, 1000)), "km": ("l", 1000),
    "mètres": ("l", 1), "metres": ("l", 1), "meters": ("l", 1), "mètre": ("l", 1), "meter": ("l", 1),
    "s": ("t", 1), "ms": ("t", sp.Rational(1, 1000)), "min": ("t", 60), "h": ("t", 3600), "secondes": ("t", 1),
    "seconds": ("t", 1), "heures": ("t", 3600), "hours": ("t", 3600), "minutes": ("t", 60),
    "m/s": ("v", 1), "km/h": ("v", sp.Rational(5, 18)), "km/s": ("v", 1000), "mph": ("v", sp.Rational("0.44704")),
    "m/s^2": ("a", 1), "m/s²": ("a", 1), "m/s2": ("a", 1),
    "v": ("U", 1), "kv": ("U", 1000), "mv": ("U", sp.Rational(1, 1000)), "volts": ("U", 1), "volt": ("U", 1),
    "a": ("I", 1), "ma": ("I", sp.Rational(1, 1000)), "ampères": ("I", 1), "amperes": ("I", 1), "amps": ("I", 1),
    "ω": ("R", 1), "ohm": ("R", 1), "ohms": ("R", 1), "kω": ("R", 1000), "kohm": ("R", 1000), "kohms": ("R", 1000),
    "w": ("P", 1), "kw": ("P", 1000), "watts": ("P", 1),
    "j": ("E", 1), "kj": ("E", 1000), "kwh": ("E", 3600000),
    "n": ("F", 1),
}
_PHYS_TOKEN = re.compile(r"(?<![A-Za-z0-9.])(\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*"
                         r"(m\s*/\s*s(?:\^?2|²)|km\s*/\s*h|km\s*/\s*s|kwh|kw|kv|kohms?|kω|mph|kg|mg|ms|ma|mv|min|"
                         r"tonnes?|m[eè]tres?|meters?|secondes|seconds|heures|hours|minutes|volts?|amp[eè]res|amps|ohms?|watts|"
                         r"cm|mm|km|kj|m\s*/\s*s|g|t|m|s|h|v|a|ω|w|j|n)(?![A-Za-zÀ-ÿ/²^])", re.I)


def _phys_interp(res, label, raw, pairs, extra=None):
    """« énergie cinétique : m = 2 kg, v = 3 m/s », with the quantities as typed."""
    shown = [(sym, raw[kind][0]) for sym, kind in pairs if raw.get(kind)]
    lat = r",\; ".join(rf"{sym} = \text{{{v}}}" for sym, v in shown)
    res.interpretation(rf"\text{{{label}}}\colon\; {lat}" + (rf"\ (\text{{{extra}}})" if extra else ""),
                       label + pick(" : ", ": ") + ", ".join(f"{sym} = {v}" for sym, v in shown) + (f" ({extra})" if extra else ""))


def _phys_values(text):
    """« 2 kg à 3 m/s » -> ({'m': [2], 'v': [3]} in SI units (exact), {'m': ['2 kg'], 'v': ['3 m/s']})."""
    out, raw = {}, {}
    # « 3 h 15 », « 3 h 15 min » -> « 195 min » (one duration, not 3 h alone)
    text = re.sub(r"(\d+)\s*h(?:eures?|ours?)?\s*(\d{1,2})\s*(?:min(?:utes?)?|mn)?(?![\w.,]|\s*(?:s|sec)\b)",
                  lambda m: f"{int(m.group(1)) * 60 + int(m.group(2))} min", text)
    for m in _PHYS_TOKEN.finditer(text):
        num = m.group(1).replace(",", ".").replace(" ", "")
        num = re.sub(r"(?:[×x*]10\^|[eE])(-?\d+)$", r"e\1", num)
        unit = re.sub(r"\s+", "", m.group(2).lower()).replace("mètre", "metre")
        unit = {"metre": "m", "metres": "m"}.get(unit, unit)
        if unit not in _PHYS_UNITS:
            continue
        kind, factor = _PHYS_UNITS[unit]
        out.setdefault(kind, []).append(sp.Rational(num) * factor)
        raw.setdefault(kind, []).append(re.sub(r"\s+", " ", m.group(0).strip()))
    return out, raw


def _phys_pods(res, title, formula_tex, formula_txt, numeric_tex, value, unit_tex, unit_txt, extra=()):
    lt, tt, exact = _sci(value)
    rel = "=" if exact else r"\approx"
    res.add(T("Formule"), item(latex=formula_tex, text=formula_txt))
    res.add(title, item(latex=rf"{numeric_tex} {rel} {lt}\;{unit_tex}", text=f"{tt} {unit_txt}" if exact else f"≈ {tt} {unit_txt}"),
            primary=True)
    if extra:
        res.add(T("Autres valeurs"), list(extra))


def _q(v, unit_tex, unit_txt, caption=None):
    lt, tt, exact = _sci(v)
    sep = "" if unit_txt == "°" else " "
    return item(latex=("" if exact else r"\approx ") + ((lt + ("" if unit_txt == "°" else r"\;") + ("{}" if unit_tex.startswith("^") and unit_txt != "°" else "") + unit_tex) if unit_tex else lt),
                text=("" if exact else "≈ ") + (f"{tt}{sep}{unit_txt}" if unit_txt else tt), caption=caption)


def _one(vals, kind, label):
    if kind not in vals:
        raise ParseError(T("Il manque une donnée : %(p)s.", p=label))
    return vals[kind][0]


def handle_physics(q, res):
    low = q.lower().replace("’", "'")
    if re.fullmatch(r"(?:le\s+|the\s+)?(?:z[eé]ro\s+absolu|absolute\s+zero)\s*\??", low):
        res.interpretation(T(r"\text{zéro absolu}"), T("zéro absolu"))
        res.add(T("Valeur"), [item(latex=r"0\;\mathrm{K}", text="0 K"),
                              item(latex=r"-273{,}15\;{}^\circ\mathrm{C}" if pick("fr", "en") == "fr" else r"-273.15\;{}^\circ\mathrm{C}",
                                   text=pick("−273,15 °C", "−273.15 °C")),
                              item(latex=r"-459{,}67\;{}^\circ\mathrm{F}" if pick("fr", "en") == "fr" else r"-459.67\;{}^\circ\mathrm{F}",
                                   text=pick("−459,67 °F", "−459.67 °F"))], primary=True)
        res.add(T("Définition"), note(T("Température la plus basse possible : l'agitation thermique y est minimale.")))
        return True
    vals, raw = _phys_values(q)
    g, where = _G0, None
    mg = re.search(r"\b(?:sur|on)\s+(?:la\s+|the\s+)?(lune|moon|mars|jupiter|v[eé]nus|mercure|mercury|soleil|sun)\b", low)
    if mg:
        where = mg.group(1)
        g = _GRAVITY.get(where, _G0)
    g_tex = tex(g)
    # kinetic energy
    if re.search(r"[eé]nergie\s+cin[eé]tique|kinetic\s+energy", low):
        m, v = _one(vals, "m", T("masse")), _one(vals, "v", T("vitesse"))
        E = m * v ** 2 / 2
        _phys_interp(res, T("énergie cinétique"), raw, [('m', 'm'), ('v', 'v')])
        _phys_pods(res, T("Énergie cinétique"), r"E_c = \tfrac{1}{2}\, m\, v^2", "Ec = ½ m v²",
                   rf"E_c = \tfrac{{1}}{{2}} \times {_sci(m)[0]} \times {_sci(v)[0]}^2", E, r"\mathrm{J}", "J",
                   [_q(E / 1000, r"\mathrm{kJ}", "kJ"), _q(E / 3600, r"\mathrm{Wh}", "Wh")])
        return True
    if re.search(r"[eé]nergie\s+potentielle|potential\s+energy", low):
        m, h = _one(vals, "m", T("masse")), _one(vals, "l", T("hauteur"))
        E = m * g * h
        _phys_interp(res, T("énergie potentielle"), raw, [('m', 'm'), ('h', 'l')])
        _phys_pods(res, T("Énergie potentielle"), r"E_p = m\, g\, h", "Ep = m g h",
                   rf"E_p = {_sci(m)[0]} \times {g_tex} \times {_sci(h)[0]}", E, r"\mathrm{J}", "J",
                   [note(T("g = %(g)s m/s²", g=_sci(g)[1]))])
        return True
    if (re.search(r"\b(?:poids|weight)\b", low) and "m" in vals
            and not re.search(r"calori|kcal|apports?\b|besoins?\b|r[eé]gime|maigrir|perdre\s+du\s+poids|lose\s+weight|weight\s+loss|\bdiet|"
                              r"id[eé]al|prot[eé]in|\bimc\b|\bbmi\b", low)):
        m = vals["m"][0]
        P = m * g
        place = {"lune": T("sur la Lune"), "moon": T("sur la Lune"), "mars": T("sur Mars"), "jupiter": T("sur Jupiter")}.get(
            where, T("sur Terre"))
        _phys_interp(res, T("poids"), raw, [("m", "m")], place)
        _phys_pods(res, T("Poids"), r"P = m\, g", "P = m g", rf"P = {_sci(m)[0]} \times {g_tex}", P, r"\mathrm{N}", "N",
                   [note(T("g = %(g)s m/s² %(p)s", g=_sci(g)[1], p=place)),
                    _q(P / _G0, r"\mathrm{kgf}", "kgf", caption=T("équivalent en kilogrammes-force"))])
        return True
    if re.search(r"pendule|pendulum", low):
        L = _one(vals, "l", T("longueur"))
        Tp = 2 * sp.pi * sp.sqrt(L / g)
        _phys_interp(res, T("pendule simple"), raw, [('L', 'l')])
        _phys_pods(res, T("Période"), r"T = 2\pi \sqrt{\frac{L}{g}}", "T = 2π √(L/g)",
                   rf"T = 2\pi\sqrt{{\frac{{{_sci(L)[0]}}}{{{g_tex}}}}}", sp.N(Tp, 15), r"\mathrm{s}", "s",
                   [_q(sp.N(1 / Tp, 15), r"\mathrm{Hz}", "Hz", caption=T("fréquence")),
                    note(T("Petites oscillations, g = %(g)s m/s².", g=_sci(g)[1]))])
        return True
    if re.search(r"chute\s+libre|free\s+fall|tomb(?:er|e)\s+(?:de|d'une\s+hauteur\s+de)|(?:falls?|drop(?:ped)?)\s+from|"
                 r"l[aâ]ch[eé]e?s?\s+(?:de|d'une\s+hauteur\s+de|du\s+haut\s+de)|after\s+(?:falling|a\s+fall\s+of)|"
                 r"\bchute\s+de\s+\d|"
                 r"time\s+to\s+(?:fall|drop)|how\s+long\s+(?:does\s+it\s+take\s+)?(?:for\s+\w+\s+)?to\s+fall|fall(?:ing)?\s+time|"
                 r"(?:temps|dur[eé]e)\s+de\s+(?:la\s+)?chute|hauteur\s+de\s+(?:la\s+)?chute|fall\s+height|height\s+of\s+(?:the\s+)?fall|"
                 r"distance\s+fallen", low):
        if "l" in vals:
            h = vals["l"][0]
            t = sp.sqrt(2 * h / g)
            v = sp.sqrt(2 * g * h)
            _phys_interp(res, T("chute libre"), raw, [('h', 'l')])
            if re.search(r"\bvitesse\b|\bspeed\b|\bvelocity\b", low) and not re.search(r"\btemps\b|\bdur[eé]e\b|\btime\b|how\s+long", low):
                # « vitesse d'un objet lâché de 20 m »: the speed is the answer
                _phys_pods(res, T("Vitesse à l'arrivée"), r"v = \sqrt{2\, g\, h}", "v = √(2 g h)",
                           rf"v = \sqrt{{2 \times {g_tex} \times {_sci(h)[0]}}}", sp.N(v, 15), r"\mathrm{m/s}", "m/s",
                           [_q(sp.N(v * sp.Rational(18, 5), 15), r"\mathrm{km/h}", "km/h"),
                            _q(sp.N(t, 15), r"\mathrm{s}", "s", caption=T("durée de la chute")),
                            note(T("Sans frottement de l'air, g = %(g)s m/s².", g=_sci(g)[1]))])
                return True
            _phys_pods(res, T("Durée de la chute"), r"t = \sqrt{\frac{2h}{g}}", "t = √(2h/g)",
                       rf"t = \sqrt{{\frac{{2 \times {_sci(h)[0]}}}{{{g_tex}}}}}", sp.N(t, 15), r"\mathrm{s}", "s",
                       [_q(sp.N(v, 15), r"\mathrm{m/s}", "m/s", caption=T("vitesse à l'arrivée")),
                        _q(sp.N(v * sp.Rational(18, 5), 15), r"\mathrm{km/h}", "km/h", caption=T("vitesse à l'arrivée")),
                        note(T("Sans frottement de l'air, g = %(g)s m/s².", g=_sci(g)[1]))])
            return True
        t = _one(vals, "t", T("durée"))
        h = g * t ** 2 / 2
        _phys_interp(res, T("chute libre"), raw, [('t', 't')])
        if re.search(r"\bvitesse\b|\bspeed\b|\bvelocity\b", low) and not re.search(r"hauteur|height|distance", low):
            _phys_pods(res, T("Vitesse atteinte"), r"v = g\, t", "v = g t", rf"v = {g_tex} \times {_sci(t)[0]}", g * t, r"\mathrm{m/s}", "m/s",
                       [_q(g * t * sp.Rational(18, 5), r"\mathrm{km/h}", "km/h"), _q(h, r"\mathrm{m}", "m", caption=T("hauteur de chute"))])
            return True
        _phys_pods(res, T("Hauteur de chute"), r"h = \tfrac{1}{2}\, g\, t^2", "h = ½ g t²",
                   rf"h = \tfrac{{1}}{{2}} \times {g_tex} \times {_sci(t)[0]}^2", h, r"\mathrm{m}", "m",
                   [_q(g * t, r"\mathrm{m/s}", "m/s", caption=T("vitesse atteinte"))])
        return True
    if re.search(r"loi\s+d'ohm|ohm'?s\s+law", low) or (
            re.search(r"\b(?:r[eé]sistance|tension|intensit[eé]|courant|current|voltage|resistance|resistors?)\b", low)
            and len({"U", "R", "I"} & set(vals)) == 2) or (
            # "power dissipated by 10 ohm at 5 V": a power from a resistance (U and I alone go to the power handler)
            re.search(r"\b(?:puissance|power|dissipated|dissip[eé]e)\b", low) and "R" in vals and len({"U", "R", "I"} & set(vals)) == 2):
        # two voltages (LED: supply and forward voltage) or two resistances (divider): not a plain U = R I question
        if any(len(vals[k]) > 1 for k in ("U", "R", "I") if k in vals) or \
                re.search(r"\bled\b|diod|diviseur|divider|triphas|three[- ]phase", low):
            return False
        known = {k: vals[k][0] for k in ("U", "R", "I") if k in vals}
        if len(known) != 2:
            raise ParseError(T("Donnez deux grandeurs parmi U (V), R (Ω) et I (A)."))
        U, R, I = known.get("U"), known.get("R"), known.get("I")
        _phys_interp(res, T("loi d'Ohm"), raw, [(k, k) for k in ("U", "R", "I") if k in known])
        if re.search(r"\bpuissances?\b|\bpower\b|dissip", low):
            # « puissance d'une résistance de 10 Ω sous 5 V »: the power is the answer, not the current
            if (R == 0 and U is not None) or (I is None and R == 0):
                raise ParseError(T("La résistance ne peut pas être nulle."))
            if U is not None and R is not None:
                P, I = U ** 2 / R, U / R
                form, form_t, calc = r"P = \frac{U^2}{R}", "P = U² / R", rf"P = \frac{{{_sci(U)[0]}^2}}{{{_sci(R)[0]}}}"
            elif R is not None:
                P, U = R * I ** 2, R * I
                form, form_t, calc = r"P = R\, I^2", "P = R I²", rf"P = {_sci(R)[0]} \times {_sci(I)[0]}^2"
            else:
                P = U * I
                form, form_t, calc = r"P = U\, I", "P = U I", rf"P = {_sci(U)[0]} \times {_sci(I)[0]}"
            _phys_pods(res, T("Puissance dissipée"), form, form_t, calc, P, r"\mathrm{W}", "W",
                       [_q(I, r"\mathrm{A}", "A", caption=T("intensité")), _q(U, r"\mathrm{V}", "V", caption=T("tension"))])
            return True
        if U is None:
            U = R * I
            _phys_pods(res, T("Tension"), r"U = R\, I", "U = R I", rf"U = {_sci(R)[0]} \times {_sci(I)[0]}", U, r"\mathrm{V}", "V")
        elif R is None:
            if I == 0:
                raise ParseError(T("Le courant ne peut pas être nul."))
            R = U / I
            _phys_pods(res, T("Résistance"), r"R = \frac{U}{I}", "R = U / I", rf"R = \frac{{{_sci(U)[0]}}}{{{_sci(I)[0]}}}", R,
                       r"\Omega", "Ω")
        else:
            if R == 0:
                raise ParseError(T("La résistance ne peut pas être nulle."))
            I = U / R
            _phys_pods(res, T("Intensité"), r"I = \frac{U}{R}", "I = U / R", rf"I = \frac{{{_sci(U)[0]}}}{{{_sci(R)[0]}}}", I,
                       r"\mathrm{A}", "A")
        res.add(T("Puissance dissipée"), _q(U * I, r"\mathrm{W}", "W", caption="P = U I"))
        return True
    if re.search(r"\be\s*=\s*m\s*c\s*(?:\^\s*2|²|2)|\bmc\s*(?:\^\s*2|²|2)\b|mass[- ]energy|[eé]quivalence\s+masse", low):
        m = _one(vals, "m", T("masse"))
        c = sp.Integer(299792458)
        E = m * c ** 2
        _phys_interp(res, T("équivalence masse-énergie"), raw, [('m', 'm')])
        _phys_pods(res, T("Énergie"), r"E = m\, c^2", "E = m c²", rf"E = {_sci(m)[0]} \times (299\,792\,458)^2", E,
                   r"\mathrm{J}", "J", [_q(E / 3600000, r"\mathrm{kWh}", "kWh"),
                                        _q(E / sp.Rational("4.184e12"), r"\text{kt TNT}", "kt TNT",
                                           caption=T("équivalent en kilotonnes de TNT"))])
        return True
    if re.search(r"\bforce\b|newton'?s\s+second\s+law|deuxi[eè]me\s+loi\s+de\s+newton|principe\s+fondamental", low) and "m" in vals \
            and "a" in vals:
        m, a = vals["m"][0], vals["a"][0]
        _phys_interp(res, T("force"), raw, [('m', 'm'), ('a', 'a')])
        _phys_pods(res, T("Force"), r"F = m\, a", "F = m a", rf"F = {_sci(m)[0]} \times {_sci(a)[0]}", m * a, r"\mathrm{N}", "N")
        return True
    # distance, speed, time
    if re.search(r"(?:temps|dur[eé]e)\s+(?:n[eé]cessaire\s+)?(?:pour|de)\s+parcourir|time\s+(?:to|needed\s+to)\s+(?:travel|drive|cover|go)|"
                 r"how\s+long\s+(?:to|does\s+it\s+take\s+to)\s+(?:travel|drive|cover|go)", low):
        d, v = _one(vals, "l", T("distance")), _one(vals, "v", T("vitesse"))
        if v == 0:
            raise ParseError(T("La vitesse ne peut pas être nulle."))
        t = d / v
        _phys_interp(res, T("durée"), raw, [('d', 'l'), ('v', 'v')])
        total = int(round(float(t)))
        hms = f"{total // 3600} h {total % 3600 // 60:02d} min {total % 60:02d} s"
        res.add(T("Formule"), item(latex=r"t = \frac{d}{v}", text="t = d / v"))
        res.add(T("Durée"), [item(latex=rf"\text{{{hms}}}", text=hms), _q(t / 3600, r"\mathrm{h}", "h"), _q(t, r"\mathrm{s}", "s")],
                primary=True)
        return True
    if re.search(r"vitesse\s+moyenne|average\s+speed|mean\s+speed", low):
        d, t = _one(vals, "l", T("distance")), _one(vals, "t", T("durée"))
        if t == 0:
            raise ParseError(T("La durée ne peut pas être nulle."))
        v = d / t
        _phys_interp(res, T("vitesse moyenne"), raw, [('d', 'l'), ('t', 't')])
        units = [(v, r"\mathrm{m/s}", "m/s"), (v * sp.Rational(18, 5), r"\mathrm{km/h}", "km/h"),
                 (v / sp.Rational("0.44704"), r"\mathrm{mph}", "mph")]
        dl = raw["l"][0].lower()
        asked = re.search(r"\b(?:en|in)\s+(km\s*/\s*h|mph|m\s*/\s*s)\b", low)
        if asked:
            first = 1 if asked.group(1).startswith("k") else 2 if asked.group(1) == "mph" else 0
        else:
            first = 2 if re.search(r"\bmi\b|\bmiles?\b|\bmilles?\b", dl) else 1 if re.search(r"\bkm\b|kilom", dl) else 0
        units.insert(0, units.pop(first))                       # 150 km in 1 h 30: 100 km/h first, m/s next
        w, ut, ux = units[0]
        _phys_pods(res, T("Vitesse moyenne"), r"v = \frac{d}{t}", "v = d / t", rf"v = \frac{{{_sci(d)[0]}}}{{{_sci(t)[0]}}}" if not first else "v",
                   w, ut, ux, [_q(*x) for x in units[1:]])
        return True
    if re.search(r"distance\s+(?:parcourue|travell?ed|covered)", low):
        v, t = _one(vals, "v", T("vitesse")), _one(vals, "t", T("durée"))
        d = v * t
        _phys_interp(res, T("distance"), raw, [('v', 'v'), ('t', 't')])
        if d >= 1000:
            _phys_pods(res, T("Distance"), r"d = v\, t", "d = v t", rf"d = {_sci(v)[0]}\,\mathrm{{m/s}} \times {_sci(t)[0]}\,\mathrm{{s}}",
                       d / 1000, r"\mathrm{km}", "km", [_q(d, r"\mathrm{m}", "m")])
        else:
            _phys_pods(res, T("Distance"), r"d = v\, t", "d = v t", rf"d = {_sci(v)[0]} \times {_sci(t)[0]}", d, r"\mathrm{m}", "m")
        return True
    return False


# ================================================================== more physics formulas

_PV_UNITS = dict(_PHYS_UNITS)
_PV_UNITS.update({
    "tonne": ("m", 1000), "tonnes": ("m", 1000), "nm": ("l", sp.Rational(1, 10**9)), "µm": ("l", sp.Rational(1, 10**6)),
    "μm": ("l", sp.Rational(1, 10**6)), "um": ("l", sp.Rational(1, 10**6)), "mètres": ("l", 1), "mètre": ("l", 1),
    "ans": ("t", 31557600), "an": ("t", 31557600), "années": ("t", 31557600), "année": ("t", 31557600),
    "years": ("t", 31557600), "year": ("t", 31557600), "jours": ("t", 86400), "days": ("t", 86400), "day": ("t", 86400),
    "ampère": ("I", 1), "ampere": ("I", 1), "Ω": ("R", 1), "kΩ": ("R", 1000), "wh": ("E", 3600), "ev": ("E", sp.Rational("1.602176634e-19")),
    "kev": ("E", sp.Rational("1.602176634e-16")), "mev": ("E", sp.Rational("1.602176634e-13")), "cal": ("E", sp.Rational("4.184")),
    "kcal": ("E", 4184), "kn": ("F", 1000), "newtons": ("F", 1), "newton": ("F", 1),
    "m²": ("S", 1), "m^2": ("S", 1), "m2": ("S", 1), "cm²": ("S", sp.Rational(1, 10**4)), "cm^2": ("S", sp.Rational(1, 10**4)),
    "cm2": ("S", sp.Rational(1, 10**4)), "mm²": ("S", sp.Rational(1, 10**6)), "km²": ("S", 10**6), "dm²": ("S", sp.Rational(1, 100)),
    "m³": ("V", 1), "m^3": ("V", 1), "m3": ("V", 1), "cm³": ("V", sp.Rational(1, 10**6)), "cm^3": ("V", sp.Rational(1, 10**6)),
    "cm3": ("V", sp.Rational(1, 10**6)), "dm³": ("V", sp.Rational(1, 1000)), "dm3": ("V", sp.Rational(1, 1000)),
    "l": ("V", sp.Rational(1, 1000)), "litre": ("V", sp.Rational(1, 1000)), "litres": ("V", sp.Rational(1, 1000)),
    "liter": ("V", sp.Rational(1, 1000)), "liters": ("V", sp.Rational(1, 1000)), "ml": ("V", sp.Rational(1, 10**6)),
    "cl": ("V", sp.Rational(1, 10**5)), "dl": ("V", sp.Rational(1, 10**4)),
    "c": ("q", 1), "mc": ("q", sp.Rational(1, 1000)), "µc": ("q", sp.Rational(1, 10**6)), "μc": ("q", sp.Rational(1, 10**6)),
    "uc": ("q", sp.Rational(1, 10**6)), "nc": ("q", sp.Rational(1, 10**9)), "pc": ("q", sp.Rational(1, 10**12)),
    "pa": ("p", 1), "hpa": ("p", 100), "kpa": ("p", 1000), "bar": ("p", 10**5), "bars": ("p", 10**5), "mbar": ("p", 100),
    "atm": ("p", 101325), "mol": ("n", 1), "mmol": ("n", sp.Rational(1, 1000)), "moles": ("n", 1), "k": ("K", 1),
    "kelvin": ("K", 1), "kelvins": ("K", 1), "°": ("ang", 1), "deg": ("ang", 1),
    "hz": ("f", 1), "khz": ("f", 1000), "mhz": ("f", 10**6), "ghz": ("f", 10**9),
})
_PV_TOKEN = re.compile(
    r"(?<![A-Za-z0-9.,_])(-?\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*("
    + "|".join(re.escape(k) for k in sorted(_PV_UNITS, key=len, reverse=True)).replace(r"m/s\^2", r"m\s*/\s*s\s*\^?\s*2")
    + r")(?![A-Za-zÀ-ÿ0-9²³^/])", re.I)
_TEMP_TOKEN = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:°\s*([CF])|degr[eé]s?\s+(celsius|fahrenheit)|(celsius|fahrenheit)|"
                         r"([CFK])(?![A-Za-z]))", re.I)


def _interp_parts(res, label, parts, extra=None):
    """« loi de Coulomb : q₁ = 1 µC, q₂ = 2 µC, d = 10 cm », from (symbol, text as typed) pairs."""
    sup = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")      # « 10 m^2 » → « 10 m² »: no ^ inside \text
    parts = [(sym, re.sub(r"\^\(?(-?\d+)\)?", lambda m: m.group(1).translate(sup), v)) for sym, v in parts]
    lat = r",\; ".join(rf"{sym} = \text{{{v}}}" for sym, v in parts)
    res.interpretation(rf"\text{{{label}}}\colon\; {lat}" + (rf"\ (\text{{{extra}}})" if extra else ""),
                       label + pick(" : ", ": ") + ", ".join(f"{sym} = {v}" for sym, v in parts) + (f" ({extra})" if extra else ""))


def _pv(text):
    """Quantities with their units, in SI (exact): {'m': [2], 'v': [25]}, and as typed: {'m': ['2 kg'], …}."""
    out, raw = {}, {}
    for m in _PV_TOKEN.finditer(text):
        unit = re.sub(r"\s+", "", m.group(2))
        key = unit if unit in _PV_UNITS else unit.lower()
        if key not in _PV_UNITS:
            continue
        kind, factor = _PV_UNITS[key]
        num = re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", m.group(1).replace(" ", ""))
        out.setdefault(kind, []).append(sp.Rational(num) * factor)
        raw.setdefault(kind, []).append(re.sub(r"\s+", " ", m.group(0).strip()))
    return out, raw


def _temperatures(text):
    """Temperatures in kelvins (exact), in reading order: « de 20 °C à 100 °C » -> [293.15, 373.15]."""
    out = []
    for m in _TEMP_TOKEN.finditer(text):
        v = sp.Rational(m.group(1))
        u = (m.group(2) or m.group(3) or m.group(4) or m.group(5) or "").lower()
        if u.startswith("c"):
            out.append((v + sp.Rational("273.15"), m.group(0).strip()))
        elif u.startswith("f"):
            out.append(((v - 32) * sp.Rational(5, 9) + sp.Rational("273.15"), m.group(0).strip()))
        elif u == "k":
            out.append((v, m.group(0).strip()))
    return out


_G_NEWTON = sp.Rational("6.67430e-11")
_BODIES = {   # mass (kg), mean radius (m)
    "terre": ("Terre", sp.Rational("5.9722e24"), sp.Rational("6.371e6")), "earth": ("Terre", sp.Rational("5.9722e24"), sp.Rational("6.371e6")),
    "lune": ("Lune", sp.Rational("7.342e22"), sp.Rational("1.7374e6")), "moon": ("Lune", sp.Rational("7.342e22"), sp.Rational("1.7374e6")),
    "mars": ("Mars", sp.Rational("6.4171e23"), sp.Rational("3.3895e6")),
    "jupiter": ("Jupiter", sp.Rational("1.89813e27"), sp.Rational("6.9911e7")),
    "saturne": ("Saturne", sp.Rational("5.6834e26"), sp.Rational("5.8232e7")), "saturn": ("Saturne", sp.Rational("5.6834e26"), sp.Rational("5.8232e7")),
    "venus": ("Vénus", sp.Rational("4.8675e24"), sp.Rational("6.0518e6")), "vénus": ("Vénus", sp.Rational("4.8675e24"), sp.Rational("6.0518e6")),
    "mercure": ("Mercure", sp.Rational("3.3011e23"), sp.Rational("2.4397e6")), "mercury": ("Mercure", sp.Rational("3.3011e23"), sp.Rational("2.4397e6")),
    "soleil": ("Soleil", sp.Rational("1.98847e30"), sp.Rational("6.957e8")), "sun": ("Soleil", sp.Rational("1.98847e30"), sp.Rational("6.957e8")),
}
_BODY_NAMES = {"Terre": ("la Terre", "Earth"), "Lune": ("la Lune", "the Moon"), "Mars": ("Mars", "Mars"), "Jupiter": ("Jupiter", "Jupiter"),
               "Saturne": ("Saturne", "Saturn"), "Vénus": ("Vénus", "Venus"), "Mercure": ("Mercure", "Mercury"),
               "Soleil": ("le Soleil", "the Sun")}
_BODY_DISTANCES = {frozenset({"Terre", "Lune"}): sp.Rational("3.844e8"), frozenset({"Terre", "Soleil"}): sp.Rational("1.495978707e11"),
                   frozenset({"Soleil", "Mars"}): sp.Rational("2.279e11"), frozenset({"Soleil", "Jupiter"}): sp.Rational("7.785e11")}
_BODY_RE = r"\b(terre|earth|lune|moon|mars|jupiter|saturne|saturn|v[eé]nus|mercure|mercury|soleil|sun)\b"


def _bodies(low):
    found = []
    for m in re.finditer(_BODY_RE, low):
        b = _BODIES[m.group(1).replace("é", "e") if m.group(1).replace("é", "e") in _BODIES else m.group(1)]
        if b[0] not in [x[0] for x in found]:
            found.append(b)
    return found


def _body_name(b):
    fr, en = _BODY_NAMES[b[0]]
    return pick(fr, en)


_SPECIFIC_HEAT = {   # J/(kg·K)
    "eau": 4186, "water": 4186, "glace": 2090, "ice": 2090, "fer": 449, "iron": 449, "cuivre": 385, "copper": 385,
    "aluminium": 897, "aluminum": 897, "air": 1005, "huile": 1970, "oil": 1970, "plomb": 129, "lead": 129, "or": 129,
    "gold": 129, "argent": 235, "silver": 235, "verre": 840, "glass": 840, "acier": 490, "steel": 490,
}
_FLUID_DENSITY = {"eau de mer": 1025, "sea water": 1025, "seawater": 1025, "eau": 1000, "water": 1000, "huile": 920,
                  "oil": 920, "air": sp.Rational("1.225"), "mercure": 13534, "mercury": 13534, "alcool": 789, "ethanol": 789}
_REFRACTION = {"vide": 1, "vacuum": 1, "air": 1, "eau": sp.Rational("1.333"), "water": sp.Rational("1.333"),
               "verre": sp.Rational("1.5"), "glass": sp.Rational("1.5"), "diamant": sp.Rational("2.417"),
               "diamond": sp.Rational("2.417"), "glace": sp.Rational("1.31"), "ice": sp.Rational("1.31")}
_HALF_LIVES = {   # seconds
    "carbone 14": ("carbone 14", 5730 * 31557600), "carbon 14": ("carbone 14", 5730 * 31557600), "c14": ("carbone 14", 5730 * 31557600),
    "c 14": ("carbone 14", 5730 * 31557600), "uranium 238": ("uranium 238", sp.Rational("4.468e9") * 31557600),
    "u238": ("uranium 238", sp.Rational("4.468e9") * 31557600), "uranium 235": ("uranium 235", sp.Rational("7.04e8") * 31557600),
    "iode 131": ("iode 131", sp.Rational("8.02") * 86400), "iodine 131": ("iode 131", sp.Rational("8.02") * 86400),
    "cobalt 60": ("cobalt 60", sp.Rational("5.27") * 31557600), "radium 226": ("radium 226", 1600 * 31557600),
    "plutonium 239": ("plutonium 239", 24110 * 31557600), "radon 222": ("radon 222", sp.Rational("3.8235") * 86400),
    "tritium": ("tritium", sp.Rational("12.32") * 31557600), "potassium 40": ("potassium 40", sp.Rational("1.248e9") * 31557600),
}


def _duration_text(seconds, caption=None):
    s = float(seconds)
    if s >= 2 * 31557600:
        return _q(seconds / 31557600, r"\text{" + T("ans") + "}", T("ans"), caption)
    if s >= 2 * 86400:
        return _q(seconds / 86400, r"\text{" + T("jours") + "}", T("jours"), caption)
    if s >= 2 * 3600:
        return _q(seconds / 3600, r"\mathrm{h}", "h", caption)
    if s >= 120:
        return _q(seconds / 60, r"\mathrm{min}", "min", caption)
    return _q(seconds, r"\mathrm{s}", "s", caption)


def handle_physics_more(q, res):
    low = q.lower().replace("’", "'")
    vals, raw = _pv(q)

    def one(kind, label):
        if kind not in vals:
            raise ParseError(T("Il manque une donnée : %(p)s.", p=label))
        return vals[kind][0]

    # ---- gravitation between two bodies: named (Terre, Lune) or two masses and a distance
    if re.search(r"(?:force\s+(?:de\s+)?(?:gravitation|gravitationnelle|d'attraction(?:\s+gravitationnelle)?)|attraction\s+"
                 r"gravitationnelle|gravitational\s+(?:force|attraction)|newton'?s\s+law\s+of\s+gravitation|loi\s+de\s+la\s+gravitation)", low):
        bodies = _bodies(low)
        if len(bodies) >= 2 and len(vals.get("m", [])) < 2:
            b1, b2 = bodies[:2]
            m1, m2 = b1[1], b2[1]
            d = vals["l"][0] if "l" in vals else _BODY_DISTANCES.get(frozenset({b1[0], b2[0]}))
            if d is None:
                raise ParseError(T("Précisez la distance entre les deux corps."))
            names = f"{_body_name(b1)}, {_body_name(b2)}"
            res.interpretation(rf"\text{{{T('force gravitationnelle')} ({names})}}", f"{T('force gravitationnelle')} ({names})")
            res.add(T("Données"), [_q(m1, r"\mathrm{kg}", "kg", caption=pick(f"masse de {_body_name(b1)}", f"mass of {_body_name(b1)}")),
                                   _q(m2, r"\mathrm{kg}", "kg", caption=pick(f"masse de {_body_name(b2)}", f"mass of {_body_name(b2)}")),
                                   _q(d / 1000, r"\mathrm{km}", "km", caption=T("distance moyenne entre les centres"))])
        else:
            ms = vals.get("m", [])
            if len(ms) < 2 or "l" not in vals:
                if len(ms) == 1 and "l" in vals:
                    ms = [ms[0], ms[0]]
                else:
                    raise ParseError(T("Donnez deux masses et une distance, ou deux astres (la Terre et la Lune)."))
            m1, m2, d = ms[0], ms[1], vals["l"][0]
            mraw = (raw["m"] * 2)[:2]
            _interp_parts(res, T("force gravitationnelle"), [("m₁", mraw[0]), ("m₂", mraw[1]), ("d", raw["l"][0])])
        if d == 0:
            raise ParseError(T("La distance ne peut pas être nulle."))
        F = _G_NEWTON * m1 * m2 / d ** 2
        _phys_pods(res, T("Force gravitationnelle"), r"F = G\,\frac{m_1 m_2}{d^2}", "F = G m₁ m₂ / d²",
                   r"F = 6{,}674 \times 10^{-11}\,\frac{m_1 m_2}{d^2}" if pick("fr", "en") == "fr" else
                   r"F = 6.674 \times 10^{-11}\,\frac{m_1 m_2}{d^2}", F, r"\mathrm{N}", "N",
                   [note(T("G = 6,674 × 10⁻¹¹ N·m²/kg²"))])
        return True
    # ---- escape velocity, surface gravity of a body
    if re.search(r"vitesse\s+de\s+lib[eé]ration|escape\s+(?:velocity|speed)|deuxi[eè]me\s+vitesse\s+cosmique", low):
        bodies = _bodies(low) or [_BODIES["terre"]]
        b = bodies[0]
        v = sp.sqrt(2 * _G_NEWTON * b[1] / b[2])
        res.interpretation(rf"\text{{{T('vitesse de libération')} ({_body_name(b)})}}", f"{T('vitesse de libération')} ({_body_name(b)})")
        _phys_pods(res, T("Vitesse de libération"), r"v_\ell = \sqrt{\frac{2\,G\,M}{R}}", "v = √(2 G M / R)",
                   r"v_\ell = \sqrt{\frac{2\,G\,M}{R}}", sp.N(v / 1000, 15), r"\mathrm{km/s}", "km/s",
                   [_q(sp.N(v * sp.Rational(18, 5), 15), r"\mathrm{km/h}", "km/h"),
                    _q(b[1], r"\mathrm{kg}", "kg", caption=T("masse M")), _q(b[2] / 1000, r"\mathrm{km}", "km", caption=T("rayon R")),
                    note(T("Sans atmosphère ni rotation."))])
        return True
    # ---- orbit: period and speed of a satellite at an altitude
    if re.search(r"satellite|orbite|orbit", low) and re.search(r"altitude|au[- ]dessus|above|hauteur|height", low) and "l" in vals:
        b = (_bodies(low) or [_BODIES["terre"]])[0]
        h = vals["l"][0]
        r = b[2] + h
        GM = _G_NEWTON * b[1]
        Tp = 2 * sp.pi * sp.sqrt(r ** 3 / GM)
        v = sp.sqrt(GM / r)
        _phys_interp(res, T("orbite circulaire"), raw, [("h", "l")], _body_name(b))
        _phys_pods(res, T("Période de révolution"), r"T = 2\pi\sqrt{\frac{(R + h)^3}{G\,M}}", "T = 2π √((R + h)³ / (G M))",
                   r"T = 2\pi\sqrt{\frac{(R + h)^3}{G\,M}}", sp.N(Tp / 60, 15), r"\mathrm{min}", "min",
                   [_q(sp.N(Tp / 3600, 15), r"\mathrm{h}", "h"),
                    _q(sp.N(v / 1000, 15), r"\mathrm{km/s}", "km/s", caption=T("vitesse orbitale")),
                    _q(r / 1000, r"\mathrm{km}", "km", caption=T("rayon de l'orbite R + h"))])
        return True
    # ---- Coulomb's law
    if re.search(r"coulomb|force\s+(?:[eé]lectrique|[eé]lectrostatique)|electrostatic\s+force|electric\s+force", low) and "q" in vals:
        qs = vals["q"]
        if len(qs) < 2 or "l" not in vals:
            raise ParseError(T("Donnez deux charges et une distance, par ex. « force de Coulomb entre 1 µC et 2 µC à 10 cm »."))
        q1, q2, d = qs[0], qs[1], vals["l"][0]
        if d == 0:
            raise ParseError(T("La distance ne peut pas être nulle."))
        k = sp.Rational("8.9875517923e9")
        F = k * q1 * q2 / d ** 2
        _interp_parts(res, T("loi de Coulomb"), [("q₁", raw["q"][0]), ("q₂", raw["q"][1]), ("d", raw["l"][0])])
        _phys_pods(res, T("Force électrique"), r"F = k\,\frac{|q_1 q_2|}{d^2}", "F = k |q₁ q₂| / d²",
                   r"F = 8{,}99 \times 10^{9}\,\frac{|q_1 q_2|}{d^2}" if pick("fr", "en") == "fr" else
                   r"F = 8.99 \times 10^{9}\,\frac{|q_1 q_2|}{d^2}", abs(F), r"\mathrm{N}", "N",
                   [note(T("Répulsive : charges de même signe.") if F > 0 else T("Attractive : charges de signes opposés."))])
        return True
    # ---- resistors in series / parallel
    if re.search(r"r[eé]sistances?|resistors?|resistances?", low) and len(vals.get("R", [])) < 2:
        # « resistors in parallel 10, 20, 30 ohms »: one unit after the whole list
        # « 10, 20 et 30 ohms », « 10, 20, and 30 ohms », « 10 et 20 ohms »: every number of the list
        ml = re.search(r"(\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)*(?:\s*,?\s*(?:and|et)\s+\d+(?:\.\d+)?)?)\s*(kΩ|Ω|kohms?|ohms?)(?![\w])",
                       q, re.I)
        if ml and len(re.findall(r"\d+(?:\.\d+)?", ml.group(1))) >= 2:
            nums = re.findall(r"\d+(?:\.\d+)?", ml.group(1))
            unit = ml.group(2)
            vals["R"] = [sp.Rational(v) * (1000 if unit.lower().startswith("k") else 1) for v in nums]
            raw["R"] = [f"{v} {unit}" for v in nums]
    if re.search(r"r[eé]sistances?|resistors?|resistances?", low) and re.search(r"parall[eè]le|s[eé]rie|series|parallel|[eé]quivalente?|equivalent", low) \
            and len(vals.get("R", [])) >= 2:
        Rs = vals["R"]
        parallel = bool(re.search(r"parall[eè]le|parallel|d[eé]rivation", low))
        _interp_parts(res, T("résistances en parallèle") if parallel else T("résistances en série"),
                      [(f"R{chr(0x2081 + i)}" if i < 9 else f"R{i + 1}", r) for i, r in enumerate(raw["R"])])
        shown = ", ".join(raw["R"])
        if parallel:
            if any(r == 0 for r in Rs):
                raise ParseError(T("Une résistance nulle court-circuite le montage."))
            Req = 1 / sum(1 / r for r in Rs)
            _phys_pods(res, T("Résistance équivalente"), r"\frac{1}{R_{eq}} = \sum_i \frac{1}{R_i}", "1/Req = Σ 1/Ri",
                       r"\frac{1}{R_{eq}} = " + " + ".join(rf"\frac{{1}}{{{_sci(r)[0]}}}" for r in Rs), Req, r"\Omega", "Ω",
                       [note(T("En parallèle, la résistance équivalente est plus petite que la plus petite résistance (%(r)s).", r=shown))])
        else:
            Req = sum(Rs)
            _phys_pods(res, T("Résistance équivalente"), r"R_{eq} = \sum_i R_i", "Req = Σ Ri",
                       r"R_{eq} = " + " + ".join(_sci(r)[0] for r in Rs), Req, r"\Omega", "Ω")
        return True
    # ---- capacitors in series / parallel (the inverse rules of resistors)
    if re.search(r"condensateurs?|capacit(?:or|ors|[eé]s?|ances?)\b|capacit[eé]\s+[eé]quivalente|equivalent\s+capacitance", low) \
            and re.search(r"parall[eè]le|s[eé]rie|series|parallel|[eé]quivalente?|equivalent", low):
        caps = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:(µ|μ|u|n|p|m)?F)\b", q)
        if len(caps) < 2:
            ml = re.search(r"(\d+(?:[.,]\d+)?(?:\s*,\s*\d+(?:[.,]\d+)?)*(?:\s*,?\s*(?:and|et)\s+\d+(?:[.,]\d+)?))\s*(µ|μ|u|n|p|m)?F\b", q)
            if ml:
                caps = [(v, ml.group(2) or "") for v in re.findall(r"\d+(?:[.,]\d+)?", ml.group(1))]
        if len(caps) >= 2:
            scale = {"µ": sp.Rational(1, 10**6), "μ": sp.Rational(1, 10**6), "u": sp.Rational(1, 10**6), "n": sp.Rational(1, 10**9),
                     "p": sp.Rational(1, 10**12), "m": sp.Rational(1, 1000), "": 1}
            prefix = caps[0][1] or ""
            same = all((c[1] or "") == prefix for c in caps)
            unit = (("µ" if prefix in "µμu" and prefix else prefix) + "F") if same else "F"
            k = scale[prefix] if same else 1
            Cs = [sp.Rational(v.replace(",", ".")) * scale[p_ or ""] / k for v, p_ in caps]
            shown = [f"{v} {('µ' if (p_ or '') in 'µμu' and p_ else (p_ or ''))}F" for v, p_ in caps]
            parallel = bool(re.search(r"parall[eè]le|parallel|d[eé]rivation", low))
            _interp_parts(res, T("condensateurs en parallèle") if parallel else T("condensateurs en série"),
                          [(f"C{chr(0x2081 + i)}" if i < 9 else f"C{i + 1}", c) for i, c in enumerate(shown)])
            ut = rf"\mathrm{{{unit.replace('µ', chr(92) + 'mu ')}}}"
            if parallel:
                Ceq = sum(Cs)
                _phys_pods(res, T("Capacité équivalente"), r"C_{eq} = \sum_i C_i", "Ceq = Σ Ci",
                           r"C_{eq} = " + " + ".join(_sci(c)[0] for c in Cs), Ceq, ut, unit,
                           [note(T("En parallèle, les capacités s'additionnent (à l'inverse des résistances)."))])
            else:
                if any(c == 0 for c in Cs):
                    raise ParseError(T("Une capacité nulle coupe le circuit."))
                Ceq = 1 / sum(1 / c for c in Cs)
                _phys_pods(res, T("Capacité équivalente"), r"\frac{1}{C_{eq}} = \sum_i \frac{1}{C_i}", "1/Ceq = Σ 1/Ci",
                           r"\frac{1}{C_{eq}} = " + " + ".join(rf"\frac{{1}}{{{_sci(c)[0]}}}" for c in Cs), Ceq, ut, unit,
                           [note(T("En série, la capacité équivalente est plus petite que la plus petite capacité."))])
            return True
    # ---- projectile: range, maximum height, flight time
    if re.search(r"projectile|port[eé]e\s+(?:d'un|du|of)|\brange\s+of\s+a|tir\s+(?:oblique|parabolique)|lanc[eé]", low) and "v" in vals \
            and "ang" in vals:
        v, a = vals["v"][0], vals["ang"][0] * sp.pi / 180
        R_ = v ** 2 * sp.sin(2 * a) / _G0
        H = (v * sp.sin(a)) ** 2 / (2 * _G0)
        tf = 2 * v * sp.sin(a) / _G0
        _phys_interp(res, T("tir d'un projectile"), raw, [("v₀", "v"), ("α", "ang")])
        if re.search(r"hauteur\s+max|max(?:imum)?\s+height|highest\s+point|fl[eè]che|apex", low):
            _phys_pods(res, T("Hauteur maximale"), r"H = \frac{v_0^2 \sin^2\alpha}{2g}", "H = v₀² sin²α / (2g)",
                       rf"H = \frac{{{_sci(v)[0]}^2 \sin^2({_sci(vals['ang'][0])[0]}^\circ)}}{{2 \times {tex(_G0)}}}", sp.N(H, 15), r"\mathrm{m}", "m",
                       [_q(sp.N(R_, 15), r"\mathrm{m}", "m", caption=T("portée")),
                        _q(sp.N(tf, 15), r"\mathrm{s}", "s", caption=T("durée du vol")),
                        note(T("Départ et arrivée à la même hauteur, sans frottement de l'air."))])
            return True
        if re.search(r"dur[eé]e\s+(?:du\s+)?vol|temps\s+de\s+vol|flight\s+time|time\s+of\s+flight", low):
            _phys_pods(res, T("Durée du vol"), r"t_v = \frac{2 v_0 \sin\alpha}{g}", "t = 2 v₀ sin α / g",
                       rf"t_v = \frac{{2 \times {_sci(v)[0]} \sin({_sci(vals['ang'][0])[0]}^\circ)}}{{{tex(_G0)}}}", sp.N(tf, 15), r"\mathrm{s}", "s",
                       [_q(sp.N(R_, 15), r"\mathrm{m}", "m", caption=T("portée")),
                        _q(sp.N(H, 15), r"\mathrm{m}", "m", caption=T("hauteur maximale")),
                        note(T("Départ et arrivée à la même hauteur, sans frottement de l'air."))])
            return True
        _phys_pods(res, T("Portée"), r"R = \frac{v_0^2 \sin(2\alpha)}{g}", "R = v₀² sin(2α) / g",
                   rf"R = \frac{{{_sci(v)[0]}^2 \sin({_sci(2 * vals['ang'][0])[0]}^\circ)}}{{{tex(_G0)}}}", sp.N(R_, 15), r"\mathrm{m}", "m",
                   [_q(sp.N(H, 15), r"\mathrm{m}", "m", caption=T("hauteur maximale")),
                    _q(sp.N(tf, 15), r"\mathrm{s}", "s", caption=T("durée du vol")),
                    note(T("Départ et arrivée à la même hauteur, sans frottement de l'air."))])
        return True
    # ---- refraction (Snell-Descartes)
    if re.search(r"snell|descartes|r[eé]fraction|refraction|angle\s+r[eé]fract[eé]|refracted\s+angle", low) and "ang" in vals:
        n1, n2 = _num_after(r"\bn\s*_?\s*1\b", low), _num_after(r"\bn\s*_?\s*2\b", low)
        mats = [(m.group(1), _REFRACTION[m.group(1)]) for m in re.finditer(r"\b(vide|vacuum|air|eau|water|verre|glass|diamant|diamond|glace|ice)\b", low)]
        if n1 is None and mats:
            n1 = mats[0][1]
        if n2 is None and len(mats) >= 2:
            n2 = mats[1][1]
        if n1 is None or n2 is None:
            raise ParseError(T("Donnez les deux indices, par ex. « loi de Snell n1 = 1, n2 = 1,5, angle 30° »."))
        i1 = vals["ang"][0]
        s2 = n1 * sp.sin(i1 * sp.pi / 180) / n2
        _interp_parts(res, T("réfraction"), [("n₁", _sci(n1)[1]), ("n₂", _sci(n2)[1]), ("i₁", f"{_sci(i1)[1]}°")])
        res.add(T("Formule"), item(latex=r"n_1 \sin i_1 = n_2 \sin i_2", text="n1 sin i1 = n2 sin i2"))
        if s2 > 1:
            crit = sp.asin(n2 / n1) * 180 / sp.pi
            res.add(T("Résultat"), [note(T("Réflexion totale : pas de rayon réfracté.")),
                                    _q(sp.N(crit, 15), r"^\circ", "°", caption=T("angle critique"))], primary=True)
            return True
        i2 = sp.asin(s2) * 180 / sp.pi
        res.add(T("Angle de réfraction"), _q(sp.N(i2, 15), r"^\circ", "°"), primary=True)
        if n1 > n2:
            res.add(T("Angle critique"), _q(sp.N(sp.asin(n2 / n1) * 180 / sp.pi, 15), r"^\circ", "°",
                                           caption=T("au-delà, réflexion totale")))
        return True
    # ---- thin lens
    if re.search(r"lentille|lens", low) and re.search(r"focale|focal|\bf\s*=", low) and len(vals.get("l", [])) >= 2:
        mf = re.search(r"(?:focale|focal\s+length|\bf(?=\s*=))\s*(?:de|of|=|:|f\s*=)?\s*(-?\d+(?:\.\d+)?)\s*(cm|mm|m)\b", low)
        mo = re.search(r"(?:objet|object)\s*(?:situ[eé]\s+)?(?:à|a|at|placed\s+at|plac[eé]\s+à)?\s*(-?\d+(?:\.\d+)?)\s*(cm|mm|m)\b", low)
        if not mf or not mo:
            raise ParseError(T("Donnez la focale et la distance de l'objet, par ex. « lentille de focale 10 cm, objet à 30 cm »."))
        conv = {"cm": sp.Rational(1, 100), "mm": sp.Rational(1, 1000), "m": 1}
        unit = mo.group(2)
        f, do = sp.Rational(mf.group(1)) * conv[mf.group(2)], sp.Rational(mo.group(1)) * conv[mo.group(2)]
        res.interpretation(rf"\text{{{T('lentille mince')}}}\colon\; f = \text{{{mf.group(1)} {mf.group(2)}}},\; d_o = \text{{{mo.group(1)} {unit}}}",
                           f"{T('lentille mince')}{colon()}f = {mf.group(1)} {mf.group(2)}, do = {mo.group(1)} {unit}")
        res.add(T("Formule"), item(latex=r"\frac{1}{d_o} + \frac{1}{d_i} = \frac{1}{f},\qquad \gamma = -\frac{d_i}{d_o}",
                                   text="1/do + 1/di = 1/f, γ = −di/do"))
        if do == f:
            res.add(T("Image"), note(T("L'objet est au foyer : l'image est à l'infini.")), primary=True)
            return True
        di = 1 / (1 / f - 1 / do)
        g = -di / do
        back = 1 / conv[unit]
        kind = T("réelle, renversée") if di > 0 and g < 0 else T("virtuelle, droite") if di < 0 else T("réelle, droite")
        res.add(T("Position de l'image"), _q(di * back, rf"\mathrm{{{unit}}}", unit, caption=T("après la lentille") if di > 0 else
                                             T("du même côté que l'objet")), primary=True)
        res.add(T("Grandissement"), [_q(g, "", ""), note(kind + pick(f", {abs(float(g)):.3g} fois la taille de l'objet.",
                                                                       f", {abs(float(g)):.3g} times the size of the object."))])
        return True
    # ---- Archimedes' buoyancy
    if re.search(r"archim[eè]de|pouss[eé]e\s+d'archim|buoyan(?:cy|t\s+force)|upthrust", low) and "V" in vals:
        fluid = next((k for k in _FLUID_DENSITY if re.search(rf"\b{k}\b", low)), "eau" if pick("fr", "en") == "fr" else "water")
        rho, V = _FLUID_DENSITY[fluid], vals["V"][0]
        F = rho * V * _G0
        _phys_interp(res, T("poussée d'Archimède"), raw, [("V", "V")], fluid)
        _phys_pods(res, T("Poussée d'Archimède"), r"F_A = \rho_{fluide}\, V\, g", "Fa = ρ V g",
                   rf"F_A = {tex(rho)} \times {_sci(V)[0]} \times {tex(_G0)}", F, r"\mathrm{N}", "N",
                   [_q(rho * V, r"\mathrm{kg}", "kg", caption=T("masse de fluide déplacée")),
                    note(T("ρ = %(r)s kg/m³ (%(f)s)", r=_sci(rho)[1], f=fluid))])
        return True
    # ---- ideal gas law, molar volume
    if re.search(r"gaz\s+parfaits?|ideal\s+gas|\bpv\s*=\s*nrt|volume\s+molaire|molar\s+volume|"
                 r"volume\s+(?:occup[eé]\s+par\s+|de\s+|of\s+)[\d.,\s]+(?:mol|moles|mmol)\s+(?:de\s+|d'|of\s+)?(?:gaz|gas)\b", low):
        Rg = sp.Rational("8.314462618")
        temps = _temperatures(q)
        Tk = temps[0][0] if temps else None
        p = vals["p"][0] if "p" in vals else None
        V = vals["V"][0] if "V" in vals else None
        n = vals["n"][0] if "n" in vals else None
        if re.search(r"volume\s+molaire|molar\s+volume", low):
            n = n or 1
            p = p or 101325
            Tk = Tk if Tk is not None else sp.Rational("273.15")
            V = None
        given = {k: v for k, v in (("p", p), ("V", V), ("n", n), ("T", Tk)) if v is not None}
        if len(given) != 3:
            raise ParseError(T("Donnez trois grandeurs parmi p (Pa, bar, atm), V (L, m³), n (mol) et T (K, °C)."))
        shown = []
        if p is not None:
            shown.append(f"p = {_sci(p)[1]} Pa")
        if V is not None:
            shown.append(f"V = {_sci(V * 1000)[1]} L")
        if n is not None:
            shown.append(f"n = {_sci(n)[1]} mol")
        if Tk is not None:
            shown.append(f"T = {_sci(Tk)[1]} K")
        sep = pick(" : ", ": ")
        res.interpretation(rf"\text{{{T('gaz parfait')}{sep}{', '.join(shown)}}}", f"{T('gaz parfait')}{sep}{', '.join(shown)}")
        res.add(T("Formule"), item(latex=r"p\,V = n\,R\,T,\quad R = 8{,}314\ \mathrm{J\,mol^{-1}\,K^{-1}}" if pick("fr", "en") == "fr"
                                   else r"p\,V = n\,R\,T,\quad R = 8.314\ \mathrm{J\,mol^{-1}\,K^{-1}}", text="p V = n R T"))
        if V is None:
            V = n * Rg * Tk / p
            res.add(T("Volume"), [_q(V * 1000, r"\mathrm{L}", "L"), _q(V, r"\mathrm{m^3}", "m³")], primary=True)
            if n != 1:
                res.add(T("Volume molaire"), _q(V * 1000 / n, r"\mathrm{L/mol}", "L/mol"))
        elif p is None:
            p = n * Rg * Tk / V
            res.add(T("Pression"), [_q(p, r"\mathrm{Pa}", "Pa"), _q(p / 10**5, r"\mathrm{bar}", "bar"), _q(p / 101325, r"\mathrm{atm}", "atm")],
                    primary=True)
        elif n is None:
            n = p * V / (Rg * Tk)
            res.add(T("Quantité de matière"), _q(n, r"\mathrm{mol}", "mol"), primary=True)
        else:
            Tk = p * V / (n * Rg)
            res.add(T("Température"), [_q(Tk, r"\mathrm{K}", "K"), _q(Tk - sp.Rational("273.15"), r"^\circ\mathrm{C}", "°C")], primary=True)
        return True
    # ---- heat: Q = m c ΔT
    if re.search(r"chaleur|[eé]nergie\s+(?:n[eé]cessaire\s+)?pour\s+(?:chauffer|r[eé]chauffer|porter)|chauffer|\bheat\b|warm|"
                 r"capacit[eé]\s+thermique", low) and ("m" in vals or "V" in vals and re.search(r"\beau\b|\bwater\b", low)) \
            and not re.search(r"entropi|entropy", low):
        temps = _temperatures(re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s+(?=(?:à|a|to)\s+-?\d+(?:\.\d+)?\s*°)", r"\1 °C ", q))
        mdt = re.search(r"(?:de|by|d'un\s+[eé]cart\s+de|of)\s+(\d+(?:\.\d+)?)\s*(?:°\s*c|k|degr[eé]s?|degrees?)\b", low)
        if len(temps) >= 2:
            dT = temps[1][0] - temps[0][0]
        elif mdt and len(temps) <= 1:
            dT = sp.Rational(mdt.group(1))
        else:
            raise ParseError(T("Donnez les températures de départ et d'arrivée, par ex. « de 20 °C à 100 °C »."))
        subst = next((k for k in sorted(_SPECIFIC_HEAT, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
        if subst is None:
            raise ParseError(T("Précisez la substance (eau, fer, cuivre, aluminium…)."))
        by_volume = "m" not in vals                     # 1 L of water ≈ 1 kg
        c, m = _SPECIFIC_HEAT[subst], (vals["V"][0] * 1000 if by_volume else vals["m"][0])
        Q = m * c * dT
        _phys_interp(res, T("chaleur"), raw, [("V", "V")] if by_volume else [("m", "m")],
                     (f"m ≈ {_sci(m)[1]} kg, " if by_volume else "") + f"{subst}, ΔT = {_sci(dT)[1]} K")
        _phys_pods(res, T("Énergie thermique"), r"Q = m\, c\, \Delta T", "Q = m c ΔT",
                   rf"Q = {_sci(m)[0]} \times {c} \times {_sci(dT)[0]}", Q, r"\mathrm{J}", "J",
                   [_q(Q / 1000, r"\mathrm{kJ}", "kJ"), _q(Q / 3600000, r"\mathrm{kWh}", "kWh"),
                    _q(Q / 4184, r"\mathrm{kcal}", "kcal"), note(T("c = %(c)s J/(kg·K) (%(s)s)", c=c, s=subst))]
                   + ([note(T("Masse de l'eau : 1 L ≈ 1 kg (masse volumique ≈ 1000 kg/m³)."))] if by_volume else []))
        return True
    # ---- radioactive decay
    if (re.search(r"demi[- ]vie|half[- ]life|radioacti|d[eé]croissance|decay|carbone\s*14|carbon\s*14|radiocarbon", low)
            or re.search(r"rest(?:e|ant)|remain|\bleft\b", low)          # « iodine 131 remaining after 16 days »
            and any(re.search(rf"\b{k}\b", low.replace("-", " ")) for k in _HALF_LIVES)) and \
            not re.search(r"plasma|\bdoses?\b|m[eé]dicament|\bdrug|concentration", low):
        if "radiocarbon" in low and not re.search(r"carbon\s*14", low):
            low = low.replace("radiocarbon", "carbon 14 radiocarbon")
        mk = re.search(r"(?:apr[eè]s|after|au\s+bout\s+de)\s+(\d+|deux|trois|quatre|cinq|dix|two|three|four|five|ten)\s+(?:demi[- ]vies|p[eé]riodes|half[- ]lives)", low)
        if mk:
            k = _COUNT_WORDS.get(mk.group(1)) or int(mk.group(1))
            frac = sp.Rational(1, 2) ** k
            res.interpretation(rf"\left(\tfrac{{1}}{{2}}\right)^{{{k}}}", T("après %(k)s demi-vies", k=k))
            res.add(T("Fraction restante"), [item(latex=rf"\frac{{A}}{{A_0}} = \frac{{N}}{{N_0}} = \left(\frac{{1}}{{2}}\right)^{{{k}}} = {tex(frac)}",
                                                   text=f"A/A₀ = N/N₀ = (1/2)^{k} = {frac}"),
                                              _q(frac * 100, r"\%", "%")], primary=True)
            res.add(T("Explication"), note(T("À chaque demi-vie, le nombre de noyaux, et donc l'activité, est divisé par 2.")))
            res.add(T("Fraction désintégrée"), _q((1 - frac) * 100, r"\%", "%"))
            return True
        iso = next((v for k, v in _HALF_LIVES.items() if re.search(rf"\b{k}\b", low.replace("-", " "))), None)
        ts = vals.get("t", [])
        if iso:
            name, half = iso
            t = ts[0] if ts else None
        else:
            mh = re.search(r"(?:demi[- ]vie|half[- ]life)\s*(?:de|of|=|:)?\s*(\d+(?:\.\d+)?)\s*(ans?|ann[eé]es?|years?|jours?|days?|h|heures?|hours?|s)\b", low)
            if not mh or len(ts) < 2:
                raise ParseError(T("Donnez l'isotope (carbone 14…) ou la demi-vie, et la durée écoulée."))
            name, half = None, sp.Rational(mh.group(1)) * _PV_UNITS.get(mh.group(2), _PV_UNITS.get(mh.group(2) + "s", ("t", 1)))[1]
            t = next((x for x in ts if x != half), ts[-1])
        if t is None and iso and re.search(r"demi[- ]vie|half[- ]life|p[eé]riode\s+radioactive", low):
            lam = sp.log(2) / half
            shown = pick(name, {"carbone 14": "carbon 14", "iode 131": "iodine 131", "césium 137": "caesium 137",
                                "radon 222": "radon 222"}.get(name, name))
            res.interpretation(rf"\text{{{T('demi-vie du %(n)s', n=shown)}}}", T("demi-vie du %(n)s", n=shown))
            res.add(T("Demi-vie"), _duration_text(half), primary=True)
            res.add(T("Constante radioactive"), [_q(sp.N(lam, 15), r"\mathrm{s^{-1}}", "s⁻¹", caption="λ = ln 2 / T½"),
                                                 _q(sp.N(lam * 31557600, 15), r"\mathrm{an^{-1}}" if pick("fr", "en") == "fr" else r"\mathrm{yr^{-1}}",
                                                    pick("an⁻¹", "yr⁻¹"))])
            res.add(T("Définition"), note(T("Durée au bout de laquelle la moitié des noyaux d'un échantillon se sont désintégrés.")))
            return True
        mp = re.search(r"(\d+(?:\.\d+)?)\s*%", low)
        if t is None and mp and re.search(r"\breste|restant|remaining|\bleft\b|subsiste|encore", low):
            # dating: « carbone 14 : il reste 25 % » -> t = T½ log₂(100 / p)
            pct = sp.Rational(mp.group(1))
            if not 0 < pct < 100:
                raise ParseError(T("Pourcentage restant strictement entre 0 et 100 %."))
            ages = half * sp.log(100 / pct) / sp.log(2)
            label = pick(name, {"carbone 14": "carbon 14", "iode 131": "iodine 131", "césium 137": "caesium 137"}.get(name, name)) if name \
                else T("demi-vie donnée")
            res.interpretation(rf"\text{{{T('datation')} ({label}), {T('il reste')}}}\ {_sci(pct)[0]}\,\%",
                               f"{T('datation')} ({label}), {T('il reste')} {_sci(pct)[1]} %")
            res.add(T("Âge"), [item(latex=rf"t = T_{{1/2}} \log_2\frac{{100}}{{{_sci(pct)[0]}}}", text=f"t = T½ log₂(100 / {_sci(pct)[1]})"),
                               _duration_text(ages)], primary=True)
            res.add(T("Nombre de demi-vies"), _q(sp.N(sp.log(100 / pct) / sp.log(2), 15), "", ""))
            res.add(T("Données"), [_duration_text(half, T("demi-vie"))])
            if name == "carbone 14":
                res.add(T("Remarque"), note(T("Âge radiocarbone brut, sans calibration ; la méthode vaut jusqu'à environ 50 000 ans.")))
            return True
        if t is None:
            raise ParseError(T("Précisez la durée écoulée, par ex. « après 1000 ans »."))
        frac = sp.Rational(1, 2) ** (t / half)
        label = pick(name, {"carbone 14": "carbon 14", "iode 131": "iodine 131", "césium 137": "caesium 137"}.get(name, name)) if name \
            else T("demi-vie donnée")
        res.interpretation(rf"\text{{{T('décroissance radioactive')} ({label})}}", f"{T('décroissance radioactive')} ({label})")
        res.add(T("Formule"), item(latex=r"\frac{N(t)}{N_0} = \left(\frac{1}{2}\right)^{t / T_{1/2}}", text="N/N0 = (1/2)^(t / T½)"))
        res.add(T("Fraction restante"), [_q(sp.N(frac * 100, 15), r"\%", "%"),
                                         _q(sp.N(frac, 15), "", "", caption=T("N(t)/N₀"))], primary=True)
        res.add(T("Données"), [_duration_text(half, T("demi-vie")), _duration_text(t, T("durée écoulée")),
                               _q(sp.N((1 - frac) * 100, 15), r"\%", "%", caption=T("fraction désintégrée"))])
        return True
    # ---- torque
    if re.search(r"moment\s+(?:d'une\s+force|de\s+(?:la\s+)?force)|\btorque\b|couple\s+de\s+(?:la\s+)?force", low) and "F" in vals and "l" in vals:
        F, d = vals["F"][0], vals["l"][0]
        _phys_interp(res, T("moment d'une force"), raw, [("F", "F"), ("d", "l")])
        _phys_pods(res, T("Moment"), r"M = F\, d", "M = F d", rf"M = {_sci(F)[0]} \times {_sci(d)[0]}", F * d, r"\mathrm{N\,m}", "N·m",
                   [note(T("Force perpendiculaire au bras de levier."))])
        return True
    # ---- work of a force
    if re.search(r"\btravail\b|\bwork\s+(?:done|of)\b|^work\b", low) and "F" in vals and "l" in vals:
        F, d = vals["F"][0], vals["l"][0]
        ang = vals["ang"][0] if "ang" in vals else 0
        W = F * d * sp.cos(ang * sp.pi / 180)
        _phys_interp(res, T("travail d'une force"), raw, [("F", "F"), ("d", "l")] + ([("θ", "ang")] if ang else []))
        _phys_pods(res, T("Travail"), r"W = F\, d\, \cos\theta", "W = F d cos θ",
                   rf"W = {_sci(F)[0]} \times {_sci(d)[0]}" + (rf" \times \cos {tex(ang)}^\circ" if ang else ""), sp.nsimplify(W) if ang else W,
                   r"\mathrm{J}", "J", [] if ang else [note(T("Force parallèle au déplacement (θ = 0)."))])
        return True
    # ---- electric power, energy consumed, mechanical power
    if re.search(r"[eé]nergie\s+(?:consomm[eé]e|[eé]lectrique\s+consomm[eé]e)|energy\s+(?:used|consumed)|consommation\s+d'[eé]nergie|"
                 r"consommation\s+(?:[eé]lectrique\s+)?(?:d'un|de\s+l'|du)\s*appareil|(?:energy|power)\s+consumption\s+of\s+an?\s+(?:\S+\s+)?appliance", low) \
            and "P" in vals and "t" in vals:
        P, t = vals["P"][0], vals["t"][0]
        E = P * t
        _phys_interp(res, T("énergie consommée"), raw, [("P", "P"), ("t", "t")])
        _phys_pods(res, T("Énergie"), r"E = P\, t", "E = P t", rf"E = {_sci(P)[0]} \times {_sci(t)[0]}", E / 3600, r"\mathrm{Wh}", "Wh",
                   [_q(E / 3600000, r"\mathrm{kWh}", "kWh"), _q(E, r"\mathrm{J}", "J")])
        return True
    if re.search(r"\bpuissance\b|\bpower\b", low):
        mcos = re.search(r"(?:cos\s*(?:φ|ϕ|phi)|facteur\s+de\s+puissance|power\s+factor|pf)\s*(?:=|:|de|of)?\s*(0?\.\d+|1(?:\.0+)?)\b", low)
        tri = re.search(r"triphas|three[- ]phase|3[- ]phase", low)
        if "U" in vals and "I" in vals and (mcos or tri):
            # active power: P = U I cos φ (single phase), √3 U I cos φ (three phase, line voltage and current)
            U, I = vals["U"][0], vals["I"][0]
            cphi = sp.nsimplify(mcos.group(1)) if mcos else sp.Integer(1)
            k_tex, k_txt, k = (r"\sqrt{3}\,", "√3 ", sp.sqrt(3)) if tri else ("", "", 1)
            P = k * U * I * cphi
            _phys_interp(res, T("puissance active"), raw, [("U", "U"), ("I", "I")], f"cos φ = {_sci(cphi)[1]}")
            _phys_pods(res, T("Puissance active"), rf"P = {k_tex}U\, I \cos\varphi", f"P = {k_txt}U I cos φ",
                       rf"P = {k_tex}{_sci(U)[0]} \times {_sci(I)[0]} \times {_sci(cphi)[0]}", sp.N(P, 15) if tri else P, r"\mathrm{W}", "W",
                       [_q(sp.N(k * U * I, 15) if tri else k * U * I, r"\mathrm{VA}", "VA", caption=T("puissance apparente"))])
            return True
        if "U" in vals and "I" in vals:
            U, I = vals["U"][0], vals["I"][0]
            _phys_interp(res, T("puissance électrique"), raw, [("U", "U"), ("I", "I")])
            _phys_pods(res, T("Puissance"), r"P = U\, I", "P = U I", rf"P = {_sci(U)[0]} \times {_sci(I)[0]}", U * I, r"\mathrm{W}", "W",
                       [_q(U / I, r"\Omega", "Ω", caption=T("résistance équivalente U / I"))] if I else [])
            return True
        if "E" in vals and "t" in vals:
            E, t = vals["E"][0], vals["t"][0]
            if t == 0:
                raise ParseError(T("La durée ne peut pas être nulle."))
            _phys_interp(res, T("puissance"), raw, [("E", "E"), ("t", "t")])
            _phys_pods(res, T("Puissance"), r"P = \frac{E}{t}", "P = E / t", rf"P = \frac{{{_sci(E)[0]}}}{{{_sci(t)[0]}}}", E / t,
                       r"\mathrm{W}", "W")
            return True
        if "F" in vals and "v" in vals:
            F, v = vals["F"][0], vals["v"][0]
            _phys_interp(res, T("puissance"), raw, [("F", "F"), ("v", "v")])
            _phys_pods(res, T("Puissance"), r"P = F\, v", "P = F v", rf"P = {_sci(F)[0]} \times {_sci(v)[0]}", F * v, r"\mathrm{W}", "W")
            return True
    # ---- pressure: force over area, or depth in a fluid
    if re.search(r"\bpression\b|\bpressure\b", low):
        if "F" in vals and "S" in vals:
            F, S_ = vals["F"][0], vals["S"][0]
            if S_ == 0:
                raise ParseError(T("La surface ne peut pas être nulle."))
            p = F / S_
            _phys_interp(res, T("pression"), raw, [("F", "F"), ("S", "S")])
            _phys_pods(res, T("Pression"), r"p = \frac{F}{S}", "p = F / S", rf"p = \frac{{{_sci(F)[0]}}}{{{_sci(S_)[0]}}}", p,
                       r"\mathrm{Pa}", "Pa", [_q(p / 100, r"\mathrm{hPa}", "hPa"), _q(p / 10**5, r"\mathrm{bar}", "bar")])
            return True
        if re.search(r"profondeur|depth|sous\s+l'eau|under\s*water|deep", low) and "l" in vals:
            fluid = next((k for k in _FLUID_DENSITY if re.search(rf"\b{k}\b", low)), "eau" if pick("fr", "en") == "fr" else "water")
            rho, h = _FLUID_DENSITY[fluid], vals["l"][0]
            p = rho * _G0 * h
            _phys_interp(res, T("pression hydrostatique"), raw, [("h", "l")], fluid)
            _phys_pods(res, T("Pression due au fluide"), r"p = \rho\, g\, h", "p = ρ g h", rf"p = {tex(rho)} \times {tex(_G0)} \times {_sci(h)[0]}",
                       p, r"\mathrm{Pa}", "Pa", [_q(p / 10**5, r"\mathrm{bar}", "bar"),
                                                 _q(p + 101325, r"\mathrm{Pa}", "Pa", caption=T("pression totale, avec l'atmosphère")),
                                                 _q((p + 101325) / 101325, r"\mathrm{atm}", "atm", caption=T("pression totale"))])
            return True
    # ---- density
    if re.search(r"masse\s+volumique|\bdensit[eé]\b|\bdensity\b", low) and "m" in vals and "V" in vals:
        m, V = vals["m"][0], vals["V"][0]
        if V == 0:
            raise ParseError(T("Le volume ne peut pas être nul."))
        rho = m / V
        _phys_interp(res, T("masse volumique"), raw, [("m", "m"), ("V", "V")])
        _phys_pods(res, T("Masse volumique"), r"\rho = \frac{m}{V}", "ρ = m / V", rf"\rho = \frac{{{_sci(m)[0]}}}{{{_sci(V)[0]}}}", rho,
                   r"\mathrm{kg/m^3}", "kg/m³",
                   [_q(rho / 1000, r"\mathrm{g/cm^3}", "g/cm³"),
                    note(T("Plus dense que l'eau : coule dans l'eau.") if rho > 1000 else
                         T("Moins dense que l'eau : flotte sur l'eau.") if rho < 1000 else T("Aussi dense que l'eau."))])
        return True
    # ---- acceleration from a change of speed
    if re.search(r"acc[eé]l[eé]ration|accelerat", low) and "t" in vals:
        mv = re.search(r"(?:de|from)\s+(\d+(?:\.\d+)?)\s*(km\s*/\s*h|m\s*/\s*s|mph)?\s*(?:à|a|to)\s+(\d+(?:\.\d+)?)\s*(km\s*/\s*h|m\s*/\s*s|mph)", low)
        if mv:
            u = re.sub(r"\s+", "", mv.group(4))
            f = _PHYS_UNITS[u][1]
            v1 = sp.Rational(mv.group(1)) * (_PHYS_UNITS[re.sub(r"\s+", "", mv.group(2))][1] if mv.group(2) else f)
            v2 = sp.Rational(mv.group(3)) * f
        elif "v" in vals:
            v1, v2 = 0, vals["v"][0]
        else:
            return False
        t = vals["t"][0]
        if t == 0:
            raise ParseError(T("La durée ne peut pas être nulle."))
        a = (v2 - v1) / t
        vshown = (f"{mv.group(1)} → {mv.group(3)} {re.sub(r'\s+', '', mv.group(4))}" if mv else raw["v"][0])
        _interp_parts(res, T("accélération moyenne"), [("v", vshown), ("Δt", raw["t"][0])])
        _phys_pods(res, T("Accélération moyenne"), r"a = \frac{\Delta v}{\Delta t}", "a = Δv / Δt",
                   rf"a = \frac{{{_sci(v2 - v1)[0]}\ \mathrm{{m/s}}}}{{{_sci(t)[0]}\ \mathrm{{s}}}}", a, r"\mathrm{m/s^2}", "m/s²",
                   [_q(a / _G0, "g", "g", caption=T("en multiples de g"))])
        return True
    return False


# ================================================================== lycée physics: waves, sound levels, optics, mechanics

_SOUND_SPEED = {"air": 340, "eau": 1500, "water": 1500, "acier": 5900, "steel": 5900}
_C = sp.Integer(299792458)
_I0 = sp.Rational(1, 10**12)
_COUNT_WORDS = {"deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4, "four": 4, "cinq": 5, "five": 5, "dix": 10, "ten": 10,
                "cent": 100, "hundred": 100}
_DB = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:dB|d[eé]cibels?|decibels?)\b", re.I)


def handle_physics_lycee(q, res):
    low = q.lower().replace("’", "'")
    vals, raw = _pv(q)

    def one(kind, label):
        if kind not in vals:
            raise ParseError(T("Il manque une donnée : %(p)s.", p=label))
        return vals[kind][0]

    # ---- wavelength, frequency, period of a wave: λ = v / f = v T
    if re.search(r"longueur\s+d'onde|wavelength", low) and re.search(
            r"\bson\b|sonore|ultra-?sons?|sound|ultrasound|acousti|onde\s+radio|radio\s+wave|c[eé]l[eé]rit[eé]|\bspeed\b|\bvitesse\b|"
            r"\bcorde\b|\bstring\b|houle|vague|\bwave\b|\bonde\b|^(?:the\s+)?wavelength\s+(?:of|at|for)\s+\d", low) and ("f" in vals or "t" in vals) and \
            not re.search(r"photon|lumi[eè]re|light|radiation|rayonnement", low):
        f = vals["f"][0] if "f" in vals else 1 / vals["t"][0]
        given_v = [v for v in vals.get("v", [])]
        medium = next((k for k in _SOUND_SPEED if re.search(rf"\b{k}\b", low)), None)
        if given_v:
            v, vnote = given_v[0], None
        elif re.search(r"radio|[eé]lectromagn|electromagn", low) or (
                not medium and f >= 20000 and not re.search(r"\bsons?\b|sonore|ultra-?sons?|sound|acousti|\bcorde\b|\bstring\b|"
                                                             r"houle|vague|ocean|water\s+wave", low)):
            # 100 MHz without a medium is a radio wave, not a sound: above 20 kHz only « ultrason » means sound
            v, vnote = _C, T("onde électromagnétique : v = c")
        else:
            v = sp.Integer(_SOUND_SPEED[medium or "air"])
            vnote = {"air": lambda: T("vitesse du son dans l'air : 340 m/s"), "eau": lambda: T("vitesse du son dans l'eau : 1500 m/s"),
                     "water": lambda: T("vitesse du son dans l'eau : 1500 m/s"), "acier": lambda: T("vitesse du son dans l'acier : 5900 m/s"),
                     "steel": lambda: T("vitesse du son dans l'acier : 5900 m/s")}[medium or "air"]()
        lam = v / f
        parts = [("f", raw["f"][0])] if "f" in vals else [("T", raw["t"][0])]
        if given_v:
            parts.append(("v", raw["v"][0]))
        _interp_parts(res, T("longueur d'onde"), parts)
        _phys_pods(res, T("Longueur d'onde"), r"\lambda = \frac{v}{f} = v\,T", "λ = v / f",
                   rf"\lambda = \frac{{{_sci(v)[0]}}}{{{_sci(f)[0]}}}", lam, r"\mathrm{m}", "m",
                   [_q(1 / f, r"\mathrm{s}", "s", caption=T("période T = 1/f"))] + ([note(vnote)] if vnote else []))
        return True
    # ---- frequency from a period, period from a frequency, angular frequency
    if re.search(r"\bfr[eé]quence\b|\bfrequency\b", low) and re.search(r"p[eé]riode|period", low) and "t" in vals and "f" not in vals \
            and not re.search(r"pendul", low):
        Tp = vals["t"][0]
        _interp_parts(res, T("fréquence"), [("T", raw["t"][0])])
        _phys_pods(res, T("Fréquence"), r"f = \frac{1}{T}", "f = 1 / T", rf"f = \frac{{1}}{{{_sci(Tp)[0]}}}", 1 / Tp, r"\mathrm{Hz}", "Hz",
                   [_q(2 * sp.pi / Tp, r"\mathrm{rad/s}", "rad/s", caption=T("pulsation ω = 2π f"))])
        return True
    if re.search(r"\bp[eé]riode\b|\bperiod\b", low) and "f" in vals and "t" not in vals and not re.search(r"pendul|radioacti|demi", low):
        f = vals["f"][0]
        _interp_parts(res, T("période"), [("f", raw["f"][0])])
        _phys_pods(res, T("Période"), r"T = \frac{1}{f}", "T = 1 / f", rf"T = \frac{{1}}{{{_sci(f)[0]}}}", 1 / f, r"\mathrm{s}", "s",
                   [_q(1000 / f, r"\mathrm{ms}", "ms"), _q(2 * sp.pi * f, r"\mathrm{rad/s}", "rad/s", caption=T("pulsation ω = 2π f"))])
        return True
    # ---- speed of light in a medium, refractive index
    if re.search(r"vitesse\s+de\s+(?:la\s+)?lumi[eè]re\s+dans|c[eé]l[eé]rit[eé]\s+de\s+la\s+lumi[eè]re\s+dans|speed\s+of\s+light\s+in", low):
        mn = re.search(r"(?:indice(?:\s+de\s+r[eé]fraction)?|index(?:\s+of\s+refraction)?|\bn\s*=)\s*(?:de\s+|of\s+)?(\d+(?:[.,]\d+)?)", low)
        if mn:
            n_ = sp.Rational(mn.group(1).replace(",", "."))
            label = f"n = {mn.group(1)}"
        else:
            mat = next((k for k in _REFRACTION if re.search(rf"\b{k}\b", low)), None)
            if mat is None:
                raise ParseError(T("Donnez l'indice du milieu, par ex. « dans l'eau d'indice 1,33 »."))
            n_ = _REFRACTION[mat]
            label = f"n = {_sci(n_)[1]}"
        if n_ < 1:
            raise ParseError(T("Un indice de réfraction est au moins égal à 1."))
        v = _C / n_
        res.interpretation(rf"\text{{{T('vitesse de la lumière dans un milieu')}}}\colon\ {label}", f"{T('vitesse de la lumière dans un milieu')}, {label}")
        _phys_pods(res, T("Vitesse"), r"v = \frac{c}{n}", "v = c / n", rf"v = \frac{{299\,792\,458}}{{{_sci(n_)[0]}}}", v, r"\mathrm{m/s}", "m/s",
                   [_q(v / 1000, r"\mathrm{km/s}", "km/s"), _q(v / _C * 100, r"\%", "%", caption=T("de la vitesse dans le vide"))])
        return True
    if re.search(r"indice\s+de\s+r[eé]fraction|refractive\s+index|index\s+of\s+refraction", low) and "v" in vals:
        v = vals["v"][0]
        res.interpretation(rf"\text{{{T('indice de réfraction')}}}\colon\ v = \text{{{raw['v'][0]}}}", f"{T('indice de réfraction')}, v = {raw['v'][0]}")
        _phys_pods(res, T("Indice de réfraction"), r"n = \frac{c}{v}", "n = c / v", rf"n = \frac{{299\,792\,458}}{{{_sci(v)[0]}}}", _C / v, "", "")
        return True
    # ---- vergence of a thin lens
    md = re.search(r"(-?\d+(?:[.,]\d+)?)\s*(?:δ|dioptries?|dioptres?|diopters?)\b", q, re.I)
    if re.search(r"vergence|dioptr|diopter|optical\s+power|power\s+of\s+(?:a|the)\s+(?:thin\s+)?(?:converging\s+|diverging\s+)?lens|"
                 r"lens\s+power|puissance\s+(?:optique\s+)?d'une\s+lentille", low) and ("l" in vals or md):
        if md and ("l" not in vals or re.search(r"focale|focal", low) and md):
            V = sp.Rational(md.group(1).replace(",", "."))
            if V == 0:
                raise ParseError(T("Une vergence nulle n'a pas de distance focale."))
            _interp_parts(res, T("lentille mince"), [("V", md.group(0))])
            _phys_pods(res, T("Distance focale"), r"f' = \frac{1}{V}", "f' = 1 / V", rf"f' = \frac{{1}}{{{_sci(V)[0]}}}", 1 / V,
                       r"\mathrm{m}", "m", [_q(100 / V, r"\mathrm{cm}", "cm"),
                                            note(T("Lentille convergente.") if V > 0 else T("Lentille divergente."))])
            return True
        f = vals["l"][0]
        sign = -1 if re.search(r"-\s*\d+(?:[.,]\d+)?\s*(?:cm|mm|m)\b", q) or re.search(r"divergente|diverging", low) else 1
        f = sign * abs(f)
        _interp_parts(res, T("lentille mince"), [("f'", ("-" if sign < 0 and not raw["l"][0].startswith("-") else "") + raw["l"][0])])
        _phys_pods(res, T("Vergence"), r"V = \frac{1}{f'}", "V = 1 / f'", rf"V = \frac{{1}}{{{_sci(f)[0]}\ \mathrm{{m}}}}", 1 / f,
                   r"\delta", "δ", [note(T("La dioptrie (δ) vaut 1 m⁻¹ ; f' en mètres.")),
                                    note(T("Lentille convergente.") if f > 0 else T("Lentille divergente."))])
        return True
    # ---- Newton's second law: two of F, m, a
    if re.search(r"deuxi[eè]me\s+loi\s+de\s+newton|seconde\s+loi\s+de\s+newton|principe\s+fondamental\s+de\s+la\s+dynamique|\bpfd\b|"
                 r"newton'?s\s+second\s+law|\bf\s*=\s*m\s*a\b|acc[eé]l[eé]ration|accelerat", low) and "t" not in vals and \
            len({"F", "m", "a"} & set(vals)) == 2:
        F, m, a = (vals[k][0] if k in vals else None for k in ("F", "m", "a"))
        _interp_parts(res, T("deuxième loi de Newton"), [(k, raw[k][0]) for k in ("F", "m", "a") if k in vals])
        if a is None:
            if m == 0:
                raise ParseError(T("La masse ne peut pas être nulle."))
            _phys_pods(res, T("Accélération"), r"a = \frac{F}{m}", "a = F / m", rf"a = \frac{{{_sci(F)[0]}}}{{{_sci(m)[0]}}}", F / m,
                       r"\mathrm{m/s^2}", "m/s²", [_q(F / m / _G0, "g", "g", caption=T("en multiples de g"))])
        elif F is None:
            _phys_pods(res, T("Force"), r"F = m\,a", "F = m a", rf"F = {_sci(m)[0]} \times {_sci(a)[0]}", m * a, r"\mathrm{N}", "N")
        else:
            if a == 0:
                raise ParseError(T("L'accélération ne peut pas être nulle."))
            _phys_pods(res, T("Masse"), r"m = \frac{F}{a}", "m = F / a", rf"m = \frac{{{_sci(F)[0]}}}{{{_sci(a)[0]}}}", F / a,
                       r"\mathrm{kg}", "kg")
        return True
    # ---- momentum
    if re.search(r"quantit[eé]\s+de\s+mouvement|\bmomentum\b|impulsion\s+(?:d'un|du|of)", low):
        m, v = one("m", T("masse")), one("v", T("vitesse"))
        _interp_parts(res, T("quantité de mouvement"), [("m", raw["m"][0]), ("v", raw["v"][0])])
        _phys_pods(res, T("Quantité de mouvement"), r"p = m\,v", "p = m v", rf"p = {_sci(m)[0]} \times {_sci(v)[0]}", m * v,
                   r"\mathrm{kg\,m/s}", "kg·m/s")
        return True
    # ---- mechanical energy
    if re.search(r"[eé]nergie\s+m[eé]canique|mechanical\s+energy", low):
        m, v, h = one("m", T("masse")), one("v", T("vitesse")), one("l", T("hauteur"))
        Ec, Ep = m * v ** 2 / 2, m * _G0 * h
        _interp_parts(res, T("énergie mécanique"), [("m", raw["m"][0]), ("v", raw["v"][0]), ("h", raw["l"][0])])
        _phys_pods(res, T("Énergie mécanique"), r"E_m = E_c + E_p = \tfrac{1}{2}\,m\,v^2 + m\,g\,h", "Em = ½ m v² + m g h",
                   rf"E_m = {tex(sp.N(Ec, 6))} + {tex(sp.N(Ep, 6))}", Ec + Ep, r"\mathrm{J}", "J",
                   [_q(Ec, r"\mathrm{J}", "J", caption=T("énergie cinétique")), _q(Ep, r"\mathrm{J}", "J", caption=T("énergie potentielle")),
                    note(T("g = %(g)s m/s²", g=_sci(_G0)[1]))])
        return True
    # ---- electric field: point charge, or between two plates
    if re.search(r"champ\s+[eé]lectrique|electric\s+field", low):
        if "U" in vals and "l" in vals and re.search(r"plaques|plates|condensateur|capacitor|armatures", low):
            U, d = vals["U"][0], vals["l"][0]
            _interp_parts(res, T("champ entre deux plaques"), [("U", raw["U"][0]), ("d", raw["l"][0])])
            _phys_pods(res, T("Champ électrique"), r"E = \frac{U}{d}", "E = U / d", rf"E = \frac{{{_sci(U)[0]}}}{{{_sci(d)[0]}}}", U / d,
                       r"\mathrm{V/m}", "V/m", [note(T("Champ uniforme entre les plaques."))])
            return True
        if "q" in vals and "l" in vals:
            qq, r = vals["q"][0], vals["l"][0]
            k = sp.Rational("8.9875517923e9")
            E = k * abs(qq) / r ** 2
            _interp_parts(res, T("champ d'une charge ponctuelle"), [("q", raw["q"][0]), ("r", raw["l"][0])])
            _phys_pods(res, T("Champ électrique"), r"E = k\,\frac{|q|}{r^2}", "E = k |q| / r²",
                       r"E = 8{,}99 \times 10^{9}\,\frac{|q|}{r^2}" if pick("fr", "en") == "fr" else r"E = 8.99 \times 10^{9}\,\frac{|q|}{r^2}",
                       E, r"\mathrm{V/m}", "V/m", [note(T("Dirigé vers l'extérieur si q > 0, vers la charge si q < 0."))])
            return True
    # ---- sound levels in decibels
    dbs = [sp.Rational(m.group(1)) for m in _DB.finditer(q)]
    if re.search(r"niveau\s+(?:sonore|d'intensit[eé]\s+sonore)|sound\s+(?:intensity\s+)?level|intensit[eé]\s+(?:sonore|acoustique)|"
                 r"sound\s+intensity|d[eé]cibels?|decibels?|\bdb\b", low):
        mI = re.search(r"(\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*W\s*/\s*m\s*(?:\^?\s*2|²)", q)
        if mI and not dbs:
            num = re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", mI.group(1).replace(",", ".").replace(" ", ""))
            Iv = sp.Rational(num)
            L = 10 * sp.log(Iv / _I0, 10)
            _interp_parts(res, T("niveau sonore"), [("I", mI.group(0))])
            _phys_pods(res, T("Niveau sonore"), r"L = 10 \log_{10}\frac{I}{I_0}", "L = 10 log(I / I0)",
                       rf"L = 10 \log_{{10}}\frac{{{_sci(Iv)[0]}}}{{10^{{-12}}}}", sp.N(L, 15), r"\mathrm{dB}", "dB",
                       [note(T("I₀ = 10⁻¹² W/m², seuil d'audibilité."))])
            return True
        if not dbs:
            return False
        if re.search(r"intensit[eé]|intensity", low) and not re.search(r"sources|machines|haut-parleurs|instruments|speakers|enceintes", low) \
                and len(dbs) == 1:
            L = dbs[0]
            Iv = _I0 * 10 ** (L / 10)
            _interp_parts(res, T("intensité sonore"), [("L", _DB.search(q).group(0))])
            _phys_pods(res, T("Intensité sonore"), r"I = I_0 \times 10^{L/10}", "I = I0 × 10^(L/10)",
                       rf"I = 10^{{-12}} \times 10^{{{_sci(L)[0]}/10}}", Iv, r"\mathrm{W/m^2}", "W/m²",
                       [note(T("I₀ = 10⁻¹² W/m², seuil d'audibilité."))])
            return True
        md2 = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:m|cm|km)\b.*?(\d+(?:[.,]\d+)?)\s*(?:m|cm|km)\b", low)
        if re.search(r"\b[aà]\s+\d+(?:[.,]\d+)?\s*m\b.*\b[aà]\s+\d+(?:[.,]\d+)?\s*m\b|\bat\s+\d+(?:\.\d+)?\s*m\b.*\bat\s+\d+(?:\.\d+)?\s*m\b", low) \
                and len(vals.get("l", [])) == 2 and len(dbs) == 1:
            d1, d2 = vals["l"]
            r1, r2 = raw["l"]
            ref = re.search(r"(?:dB|d[eé]cibels?|decibels?)\s+(?:[aà]|at)\s+(\d+(?:[.,]\d+)?\s*(?:m|cm|km))\b", q, re.I)
            if ref and re.sub(r"\s+", " ", ref.group(1)) == re.sub(r"\s+", " ", r2):
                d1, d2, r1, r2 = d2, d1, r2, r1
            L2 = dbs[0] - 20 * sp.log(d2 / d1, 10)
            _interp_parts(res, T("atténuation avec la distance"), [("L₁", _DB.search(q).group(0)), ("d₁", r1), ("d₂", r2)])
            _phys_pods(res, T("Niveau sonore"), r"L_2 = L_1 - 20 \log_{10}\frac{d_2}{d_1}", "L2 = L1 − 20 log(d2/d1)",
                       rf"L_2 = {_sci(dbs[0])[0]} - 20 \log_{{10}}\frac{{{_sci(d2)[0]}}}{{{_sci(d1)[0]}}}", sp.N(L2, 15), r"\mathrm{dB}", "dB",
                       [note(T("Source ponctuelle, sans réflexion : l'intensité décroît comme 1/d²."))])
            return True
        count = None
        mc = re.search(r"\b(\d+|deux|trois|quatre|cinq|dix|cent|two|three|four|five|ten|hundred)\s+(?:identical\s+)?"
                       r"(?:\d+(?:\.\d+)?\s*(?:db|d[eé]cibels?)\s+)?(?:sources|machines|haut-parleurs|instruments|"
                       r"speakers|enceintes|moteurs|engines|voitures|cars|personnes|people|identical\s+sources|sources\s+identiques)", low)
        if mc:
            w = mc.group(1)
            count = int(w) if w.isdigit() else _COUNT_WORDS[w]
        levels = dbs * count if count and len(dbs) == 1 else dbs
        if len(levels) < 2:
            return False
        total = 10 * sp.log(sum(10 ** (L / 10) for L in levels), 10)
        _interp_parts(res, T("niveaux sonores additionnés"), [(f"L{i + 1}", f"{_sci(L)[1]} dB") for i, L in enumerate(levels[:6])])
        if count and len(dbs) == 1:
            ftex, ftxt = rf"L = L_1 + 10 \log_{{10}} {count}", f"L = L1 + 10 log({count})"
            num = rf"L = {_sci(dbs[0])[0]} + 10 \log_{{10}} {count}"
        else:
            ftex, ftxt = r"L = 10 \log_{10}\left(\sum_i 10^{L_i/10}\right)", "L = 10 log(Σ 10^(Li/10))"
            num = r"L = 10 \log_{10}\left(" + " + ".join(rf"10^{{{_sci(L)[0]}/10}}" for L in levels[:6]) + r"\right)"
        _phys_pods(res, T("Niveau sonore total"), ftex, ftxt, num, sp.N(total, 15), r"\mathrm{dB}", "dB",
                   [note(T("Les intensités s'ajoutent, pas les niveaux en décibels : doubler l'intensité ajoute environ 3 dB."))])
        return True
    return False


# ================================================================== more formulas: RC circuits, Doppler effect, Carnot, circular motion, springs

_CAPA = re.compile(r"(?:\bC\s*=\s*|capacit[eé]\s+(?:de\s+)?|capacitance\s+(?:of\s+)?|condensateur\s+de\s+|capacitor\s+(?:of\s+)?)"
                   r"(\d+(?:\.\d+)?)\s*(µF|μF|uF|nF|pF|mF|F)\b")
_CAPA_UNIT = {"µf": sp.Rational(1, 10**6), "μf": sp.Rational(1, 10**6), "uf": sp.Rational(1, 10**6), "nf": sp.Rational(1, 10**9),
              "pf": sp.Rational(1, 10**12), "mf": sp.Rational(1, 1000), "f": 1}


def handle_physics_formulas(q, res):
    low = q.lower().replace("’", "'")
    vals, raw = _pv(q)
    # ---- RC time constant
    if re.search(r"\brc\b|constante\s+de\s+temps|time\s+constant", low):
        mc = _CAPA.search(q)
        if not mc or "R" not in vals:
            raise ParseError(T("Donnez R et C, par ex. « constante de temps RC avec R = 1 kΩ et C = 1 µF »."))
        R, C = vals["R"][0], sp.Rational(mc.group(1)) * _CAPA_UNIT[mc.group(2).lower()]
        tau = R * C
        _interp_parts(res, T("circuit RC"), [("R", raw["R"][0]), ("C", f"{mc.group(1)} {mc.group(2)}")])
        _phys_pods(res, T("Constante de temps"), r"\tau = R\,C", "τ = R C", rf"\tau = {_sci(R)[0]} \times {_sci(C)[0]}", tau, r"\mathrm{s}", "s",
                   [_q(tau * 1000, r"\mathrm{ms}", "ms"),
                    note(T("Charge : u_C(t) = E (1 − e^(−t/τ)) ; à t = τ, le condensateur est chargé à 63 %, à t = 5τ à plus de 99 %.")),
                    _q(5 * tau, r"\mathrm{s}", "s", caption=T("durée de charge à 99 % (5τ)"))])
        return True
    # ---- Doppler effect (sound)
    if re.search(r"doppler", low):
        if "v" not in vals or "f" not in vals:
            raise ParseError(T("Donnez la vitesse de la source et la fréquence émise, par ex. « effet Doppler, source à 30 m/s, f = 500 Hz »."))
        v, f = vals["v"][0], vals["f"][0]
        c, c_given, v_raw = sp.Integer(340), None, raw["v"][0]
        if len(vals["v"]) >= 2:                  # « 340 m/s, source à 20 m/s »: the speed after « source » is the source's, the other the sound's
            ms = re.search(r"(?:source|émetteur|emitter)\s+(?:à|a|at|de|moving\s+at|qui\s+(?:roule|avance)\s+à)?\s*(\d+(?:\.\d+)?)\s*m/s", q, re.I)
            if ms:
                k = next((i for i, r in enumerate(raw["v"]) if r.replace(" ", "").startswith(ms.group(1))), None)
                if k is not None:
                    v, v_raw = vals["v"][k], raw["v"][k]
                    c, c_given = vals["v"][1 - k] if k < 2 else vals["v"][0], raw["v"][1 - k] if k < 2 else raw["v"][0]
        if v >= c:
            raise ParseError(T("La source doit aller moins vite que le son (340 m/s)."))
        toward, away = f * c / (c - v), f * c / (c + v)
        _interp_parts(res, T("effet Doppler"), [("v", v_raw), ("f", raw["f"][0])],
                      T("son, c = %(c)s", c=c_given) if c_given else T("son dans l'air, c = 340 m/s"))
        res.add(T("Formule"), item(latex=r"f' = f\,\frac{c}{c \mp v}", text="f' = f c / (c ∓ v)",
                                   caption=T("source mobile, observateur immobile")))
        res.add(T("Fréquence perçue"), [_q(sp.N(toward, 15), r"\mathrm{Hz}", "Hz", caption=T("source qui s'approche")),
                                        _q(sp.N(away, 15), r"\mathrm{Hz}", "Hz", caption=T("source qui s'éloigne"))], primary=True)
        res.add(T("Explication"), note(T("Le son paraît plus aigu quand la source s'approche, plus grave quand elle s'éloigne.")))
        return True
    # ---- Carnot efficiency
    if re.search(r"carnot", low):
        temps = _temperatures(q)
        if len(temps) < 2:
            raise ParseError(T("Donnez les deux températures, par ex. « entre 300 K et 600 K »."))
        Tc, Th = sorted([temps[0][0], temps[1][0]])
        if Tc <= 0:
            raise ParseError(T("Les températures absolues doivent être positives."))
        eta = 1 - Tc / Th
        _interp_parts(res, T("rendement de Carnot"), [("T_f", temps[0][1] if temps[0][0] == Tc else temps[1][1]),
                                                      ("T_c", temps[1][1] if temps[0][0] == Tc else temps[0][1])])
        res.add(T("Formule"), item(latex=r"\eta = 1 - \frac{T_f}{T_c}", text="η = 1 − T_f / T_c", caption=T("températures en kelvins")))
        simple = eta.is_Rational and eta.q <= 100
        res.add(T("Rendement maximal"), [item(latex=rf"\eta = 1 - \frac{{{_sci(Tc)[0]}}}{{{_sci(Th)[0]}}} "
                                                    + (rf"= {tex(eta)}" if simple else rf"\approx {float(eta):.4g}"),
                                              text=f"η = 1 − {_sci(Tc)[1]}/{_sci(Th)[1]} " + (f"= {eta}" if simple else f"≈ {float(eta):.4g}")),
                                         _q(eta * 100 if (eta * 100).is_Integer else sp.N(eta * 100, 15), r"\%", "%")], primary=True)
        res.add(T("Remarque"), note(T("Aucun moteur réel fonctionnant entre ces deux sources ne peut faire mieux.")))
        return True
    # ---- centripetal force / acceleration
    if re.search(r"centrip[eè]te|centripetal", low):
        if "v" not in vals or "l" not in vals:
            raise ParseError(T("Donnez la vitesse et le rayon, par ex. « force centripète sur 1 kg à 2 m/s sur un cercle de 0,5 m »."))
        v, r = vals["v"][0], vals["l"][0]
        if r == 0:
            raise ParseError(T("Le rayon ne peut pas être nul."))
        a = v ** 2 / r
        if "m" in vals and not re.search(r"acc[eé]l[eé]ration", low):
            m = vals["m"][0]
            _interp_parts(res, T("force centripète"), [("m", raw["m"][0]), ("v", raw["v"][0]), ("r", raw["l"][0])])
            _phys_pods(res, T("Force centripète"), r"F = \frac{m v^2}{r}", "F = m v² / r",
                       rf"F = \frac{{{_sci(m)[0]} \times {_sci(v)[0]}^2}}{{{_sci(r)[0]}}}", m * a, r"\mathrm{N}", "N",
                       [_q(a, r"\mathrm{m/s^2}", "m/s²", caption=T("accélération centripète v²/r"))])
        else:
            _interp_parts(res, T("accélération centripète"), [("v", raw["v"][0]), ("r", raw["l"][0])])
            _phys_pods(res, T("Accélération centripète"), r"a = \frac{v^2}{r}", "a = v² / r",
                       rf"a = \frac{{{_sci(v)[0]}^2}}{{{_sci(r)[0]}}}", a, r"\mathrm{m/s^2}", "m/s²")
        return True
    # ---- spring constant (Hooke's law)
    if re.search(r"raideur|constante\s+(?:de\s+raideur\s+)?d'un\s+ressort|spring\s+constant|stiffness|hooke", low):
        if "F" not in vals and "m" not in vals or "l" not in vals:
            raise ParseError(T("Donnez la force (ou la masse suspendue) et l'allongement, par ex. « raideur d'un ressort allongé de 2 cm par 5 N »."))
        F = vals["F"][0] if "F" in vals else vals["m"][0] * _G0
        x = vals["l"][0]
        if x == 0:
            raise ParseError(T("L'allongement ne peut pas être nul."))
        parts = ([("F", raw["F"][0])] if "F" in vals else [("m", raw["m"][0])]) + [("Δℓ", raw["l"][0])]
        _interp_parts(res, T("loi de Hooke"), parts)
        _phys_pods(res, T("Raideur"), r"k = \frac{F}{\Delta \ell}", "k = F / Δℓ", rf"k = \frac{{{_sci(F)[0]}}}{{{_sci(x)[0]}}}", F / x,
                   r"\mathrm{N/m}", "N/m", ([note(T("F = m g, avec g = 9,81 m/s²."))] if "F" not in vals else [])
                   + [note(T("Énergie élastique stockée : E = ½ k Δℓ² = %(e)s J.", e=_sci(F * x / 2)[1]))])
        return True
    return False


# ================================================================== modern physics, fields, radiation, collisions, fluids

_C_LIGHT = sp.Integer(299792458)
_H_PLANCK = sp.Rational("6.62607015e-34")
_MU0 = 4 * sp.pi * sp.Rational(1, 10**7)
_PARTICLE_MASS = {"electron": sp.Rational("9.1093837015e-31"), "proton": sp.Rational("1.67262192369e-27"),
                  "neutron": sp.Rational("1.67492749804e-27")}
_INDUC = re.compile(r"(?:\bL\s*=\s*|inductance\s+(?:de\s+|of\s+)?|bobine\s+de\s+|inductor\s+(?:of\s+)?)(\d+(?:\.\d+)?)\s*(µH|μH|uH|mH|H)\b")
_INDUC_UNIT = {"µh": sp.Rational(1, 10**6), "μh": sp.Rational(1, 10**6), "uh": sp.Rational(1, 10**6), "mh": sp.Rational(1, 1000), "h": 1}
_EXPANSION = {"acier": ("12e-6", "acier"), "steel": ("12e-6", "steel"), "fer": ("12e-6", "fer"), "iron": ("12e-6", "iron"),
              "aluminium": ("23e-6", "aluminium"), "aluminum": ("23e-6", "aluminum"), "cuivre": ("17e-6", "cuivre"), "copper": ("17e-6", "copper"),
              "laiton": ("19e-6", "laiton"), "brass": ("19e-6", "brass"), "verre": ("9e-6", "verre"), "glass": ("9e-6", "glass"),
              "béton": ("12e-6", "béton"), "beton": ("12e-6", "béton"), "concrete": ("12e-6", "concrete")}
_LATENT = {"fusion": (sp.Integer(334000), "glace", "ice"), "vaporisation": (sp.Integer(2257000), "eau", "water")}
# atomic masses (u, AME 2020) for binding energies: element name (accents stripped) -> (Z, symbol, French, English, usual A); (Z, A) -> mass
_ELEMENTS_BE = {"deuterium": (1, "H", "deutérium", "deuterium", 2), "tritium": (1, "H", "tritium", "tritium", 3),
                "helium": (2, "He", "hélium", "helium", 4), "lithium": (3, "Li", "lithium", "lithium", 7),
                "carbone": (6, "C", "carbone", "carbon", 12), "carbon": (6, "C", "carbone", "carbon", 12),
                "oxygene": (8, "O", "oxygène", "oxygen", 16), "oxygen": (8, "O", "oxygène", "oxygen", 16),
                "fer": (26, "Fe", "fer", "iron", 56), "iron": (26, "Fe", "fer", "iron", 56),
                "uranium": (92, "U", "uranium", "uranium", 238)}
_MASSES_BE = {(1, 2): "2.01410177812", (1, 3): "3.01604928", (2, 3): "3.01602932265", (2, 4): "4.00260325413", (3, 6): "6.0151228874",
              (3, 7): "7.0160034366", (6, 12): "12", (8, 16): "15.99491461957", (26, 56): "55.93493633", (92, 235): "235.0439301",
              (92, 238): "238.0507884"}
_M_H1, _M_N, _U_MEV = sp.Rational("1.00782503223"), sp.Rational("1.00866491595"), sp.Rational("931.49410242")


def _beta(text):
    """« 0.8 c », « v = 0,6c », « 0.99c », « 80 % de c » -> β (exact)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:de\s+|of\s+)?(?:la\s+vitesse\s+de\s+la\s+lumi[eè]re|the\s+speed\s+of\s+light|c)\b", text, re.I)
    if m:
        return sp.Rational(m.group(1)) / 100
    m = re.search(r"(?<![\w.])(\d*\.\d+|\d+)\s*c\b", text)
    if m:
        return sp.Rational(m.group(1))
    return None


def handle_physics_modern(q, res):
    low = strip_accents(q.lower().replace("’", "'"))
    vals, raw = _pv(q)
    # ---- special relativity
    if re.search(r"dilatation\s+du\s+temps|time\s+dilation|facteur\s+de\s+lorentz|lorentz\s+factor|contraction\s+des\s+longueurs|length\s+contraction|\bgamma\b.*\bc\b", low):
        b = _beta(q)
        if b is None and "v" in vals:
            b = vals["v"][0] / _C_LIGHT
        if b is None:
            raise ParseError(T("Donnez la vitesse, par ex. « 0,8 c » ou « 2e8 m/s »."))
        if not 0 <= b < 1:
            raise ParseError(T("La vitesse doit être inférieure à celle de la lumière."))
        g = 1 / sp.sqrt(1 - b ** 2)
        g = sp.nsimplify(g) if b.q <= 1000 else g
        exact = g.is_Rational and g.q <= 100
        dec = sp.N(g, 15)
        rel = "=" if exact and (g * 10**6).is_Integer else r"\approx"
        dec_s = num_str(g, 6)[0] if exact and (g * 10**6).is_Integer else f"{float(g):.6g}"
        g_tex = (tex(g) + ("" if g.is_Integer else rf" {rel} {dec_s}")) if exact else rf"\approx {float(g):.6g}"
        g_txt = (str(g) + ("" if g.is_Integer else f" {'=' if rel == '=' else '≈'} {dec_s}")) if exact else f"≈ {float(g):.6g}"
        res.interpretation(rf"v = {tex(b)}\,c", f"v = {b} c")
        gamma_item = item(latex=rf"\gamma = \frac{{1}}{{\sqrt{{1 - v^2/c^2}}}} = \frac{{1}}{{\sqrt{{1 - {tex(b)}^2}}}} " + ("= " if exact else "") + g_tex,
                          text=("γ = " if exact else "γ ") + g_txt)
        if re.search(r"contraction|length", low):
            L0 = vals.get("l", [None])[0]
            res.add(T("Facteur de Lorentz"), gamma_item)
            if L0 is not None:
                res.add(T("Longueur contractée"), _q(L0 / g, r"\mathrm{m}", "m", caption=T("L = L₀ / γ")), primary=True)
            else:
                res.add(T("Contraction des longueurs"), item(latex=rf"L = \frac{{L_0}}{{\gamma}} \approx {sp.N(1 / g, 6)}\,L_0", text=f"L ≈ {sp.N(1 / g, 6)} L₀"), primary=True)
        elif re.search(r"dilatation|dilation", low):
            t0 = vals.get("t", [None])[0]
            res.add(T("Facteur de Lorentz"), gamma_item)
            if t0 is not None:
                res.add(T("Durée mesurée"), [_q(t0 * g, r"\mathrm{s}", "s", caption=T("Δt = γ Δt₀ pour une durée propre de %(t)s", t=raw["t"][0]))], primary=True)
            else:
                res.add(T("Dilatation du temps"), [item(latex=rf"\Delta t = \gamma\,\Delta t_0 \approx {sp.N(g, 6)}\,\Delta t_0", text=f"Δt ≈ {sp.N(g, 6)} Δt₀"),
                                                   note(T("Une seconde de l'horloge en mouvement dure %(g)s s pour l'observateur immobile.", g=sp.N(g, 6)))], primary=True)
        else:
            res.add(T("Facteur de Lorentz"), gamma_item, primary=True)
            res.add(T("Conséquences"), note(T("Durées dilatées d'un facteur γ (Δt = γ Δt₀), longueurs contractées (L = L₀/γ), énergie E = γ m c².")))
        return True
    # ---- de Broglie wavelength
    if re.search(r"de\s+broglie", low):
        part = next((p for p in _PARTICLE_MASS if re.search(p, low)), None)
        mass = _PARTICLE_MASS[part] if part else (vals["m"][0] if "m" in vals else None)
        if mass is not None and "v" not in vals and len(vals.get("E", [])) == 1:      # « d'un électron à 100 eV »: kinetic energy
            Ek = vals["E"][0]
            mc2 = mass * _C**2
            p = sp.sqrt(Ek**2 + 2 * Ek * mc2) / _C
            lam = _H_PLANCK / p
            _interp_parts(res, T("longueur d'onde de de Broglie"), [("m", {"electron": T("électron"), "proton": "proton", "neutron": "neutron"}.get(part, raw.get("m", [""])[0])),
                                                                    ("E_c", raw["E"][0])])
            slow = Ek < mc2 / 1000
            _phys_pods(res, T("Longueur d'onde"), r"\lambda = \frac{h}{p} = \frac{h c}{\sqrt{E_c^2 + 2 E_c m c^2}}",
                       "λ = h / p = h c / √(Ec² + 2 Ec m c²)", r"\lambda", sp.N(lam, 15), r"\mathrm{m}", "m",
                       [_q(sp.N(lam * 10**9, 15), r"\mathrm{nm}", "nm"), _q(sp.N(lam * 10**10, 15), r"\text{Å}", "Å"),
                        _q(sp.N(p, 15), r"\mathrm{kg\,m/s}", "kg·m/s", caption=T("quantité de mouvement p")),
                        note(T("Ec ≪ m c² : la formule non relativiste λ ≈ h / √(2 m Ec) donne presque la même valeur.") if slow else
                             T("Formule relativiste : Ec n'est pas petite devant m c²."))])
            return True
        if mass is None or "v" not in vals:
            raise ParseError(T("Donnez la particule (ou la masse) et la vitesse, par ex. « longueur d'onde de de Broglie d'un électron à 1000 m/s »."))
        v = vals["v"][0]
        lam = _H_PLANCK / (mass * v)
        _interp_parts(res, T("longueur d'onde de de Broglie"), [("m", {"electron": T("électron"), "proton": "proton", "neutron": "neutron"}.get(part, raw.get("m", [""])[0])),
                                                                ("v", raw["v"][0])])
        _phys_pods(res, T("Longueur d'onde"), r"\lambda = \frac{h}{m v}", "λ = h / (m v)", rf"\lambda = \frac{{{_sci(_H_PLANCK)[0]}}}{{{_sci(mass)[0]} \times {_sci(v)[0]}}}",
                   sp.N(lam, 15), r"\mathrm{m}", "m", [_q(sp.N(lam * 10**9, 15), r"\mathrm{nm}", "nm")])
        return True
    # ---- magnetic field of a wire / a solenoid
    if re.search(r"champ\s+magnetique|magnetic\s+field", low) and "I" in vals:
        I = vals["I"][0]
        mn = re.search(r"(\d+(?:\.\d+)?)\s*(?:spires|tours|turns)\s*(?:par|/|per)\s*(?:m\b|metre|meter|mètre)", q, re.I)
        mN = re.search(r"(\d+)\s*(?:spires|tours|turns)\b", q, re.I)
        if re.search(r"solenoide|solenoid|bobine|coil", low):
            if mn:
                n = sp.Rational(mn.group(1))
                n_raw = mn.group(0)
            elif mN and "l" in vals:
                n = sp.Integer(mN.group(1)) / vals["l"][0]
                n_raw = f"{mN.group(0)}, ℓ = {raw['l'][0]}"
            else:
                raise ParseError(T("Donnez le nombre de spires par mètre (ou le nombre de spires et la longueur)."))
            B = _MU0 * n * I
            _interp_parts(res, T("champ dans un solénoïde"), [("n", n_raw), ("I", raw["I"][0])])
            _phys_pods(res, T("Champ magnétique"), r"B = \mu_0\, n\, I", "B = μ₀ n I", rf"B = 4\pi \times 10^{{-7}} \times {_sci(n)[0]} \times {_sci(I)[0]}",
                       sp.N(B, 15), r"\mathrm{T}", "T", [_q(sp.N(B * 1000, 15), r"\mathrm{mT}", "mT"), note(T("Champ uniforme à l'intérieur d'un solénoïde long."))])
            return True
        if "l" in vals and re.search(r"\bfil\b|\bwire\b|conducteur|conductor|rectiligne|straight", low):
            r = vals["l"][0]
            B = _MU0 * I / (2 * sp.pi * r)
            _interp_parts(res, T("champ d'un fil rectiligne"), [("I", raw["I"][0]), ("r", raw["l"][0])])
            _phys_pods(res, T("Champ magnétique"), r"B = \frac{\mu_0\, I}{2 \pi r}", "B = μ₀ I / (2π r)",
                       rf"B = \frac{{4\pi \times 10^{{-7}} \times {_sci(I)[0]}}}{{2\pi \times {_sci(r)[0]}}}", sp.nsimplify(B), r"\mathrm{T}", "T",
                       [_q(sp.nsimplify(B) * 10**6, r"\mathrm{\mu T}", "µT"), note(T("Lignes de champ circulaires autour du fil (règle de la main droite)."))])
            return True
    # ---- energy stored in a capacitor / an inductor; LC resonance
    mc, ml = _CAPA.search(q), _INDUC.search(q)
    if re.search(r"resonance|resonant|\blc\b|thomson", low) and mc and ml:
        C = sp.Rational(mc.group(1)) * _CAPA_UNIT[mc.group(2).lower()]
        L = sp.Rational(ml.group(1)) * _INDUC_UNIT[ml.group(2).lower()]
        f = 1 / (2 * sp.pi * sp.sqrt(L * C))
        _interp_parts(res, T("circuit LC"), [("L", f"{ml.group(1)} {ml.group(2)}"), ("C", f"{mc.group(1)} {mc.group(2)}")])
        _phys_pods(res, T("Fréquence de résonance"), r"f_0 = \frac{1}{2\pi\sqrt{L C}}", "f₀ = 1 / (2π √(L C))",
                   rf"f_0 = \frac{{1}}{{2\pi\sqrt{{{_sci(L)[0]} \times {_sci(C)[0]}}}}}", sp.N(f, 15), r"\mathrm{Hz}", "Hz",
                   [_q(sp.N(2 * sp.pi * f, 15), r"\mathrm{rad/s}", "rad/s", caption=T("pulsation ω₀ = 1/√(LC)")),
                    _q(sp.N(1 / f, 15), r"\mathrm{s}", "s", caption=T("période T₀ = 2π √(LC)"))])
        return True
    if re.search(r"energie\s+(?:stockee|emmagasinee|electrique)?\s*(?:dans|d'un)\s+(?:un\s+)?condensateur|energy\s+(?:stored\s+)?in\s+(?:a|the)\s+.*capacitor|capacitor\s+energy|"
                 r"^condensateur\b.*\benergie(?:\s+stockee)?$|^capacitor\b.*\benergy$", low) \
            and (mc or re.search(r"(\d+(?:\.\d+)?)\s*(µF|μF|uF|nF|pF|mF)\b", q)) and "U" in vals:
        mc = mc or re.search(r"(\d+(?:\.\d+)?)\s*(µF|μF|uF|nF|pF|mF)\b", q)
        C = sp.Rational(mc.group(1)) * _CAPA_UNIT[mc.group(2).lower()]
        U = vals["U"][0]
        E = C * U ** 2 / 2
        _interp_parts(res, T("énergie d'un condensateur"), [("C", f"{mc.group(1)} {mc.group(2)}"), ("U", raw["U"][0])])
        _phys_pods(res, T("Énergie stockée"), r"E = \tfrac{1}{2}\, C\, U^2", "E = ½ C U²", rf"E = \tfrac{{1}}{{2}} \times {_sci(C)[0]} \times {_sci(U)[0]}^2",
                   E, r"\mathrm{J}", "J", [_q(E * 1000, r"\mathrm{mJ}", "mJ"), _q(C * U, r"\mathrm{C}", "C", caption=T("charge Q = C U"))])
        return True
    # ---- black-body radiation
    temps = _temperatures(q)
    if re.search(r"\bwien\b|longueur\s+d'onde\s+(?:du\s+)?maximum|peak\s+wavelength", low) and temps:
        Tk = temps[0][0]
        b = sp.Rational("2.897771955e-3")
        lam = b / Tk
        _interp_parts(res, T("loi de Wien"), [("T", temps[0][1])])
        _phys_pods(res, T("Longueur d'onde du maximum"), r"\lambda_{\max} = \frac{b}{T}", "λmax = b / T", rf"\lambda_{{\max}} = \frac{{2{{,}}898 \times 10^{{-3}}}}{{{_sci(Tk)[0]}}}"
                   if pick("fr", "en") == "fr" else rf"\lambda_{{\max}} = \frac{{2.898 \times 10^{{-3}}}}{{{_sci(Tk)[0]}}}", sp.N(lam, 15), r"\mathrm{m}", "m",
                   [_q(sp.N(lam * 10**9, 15), r"\mathrm{nm}", "nm"), note(T("b ≈ 2,898 × 10⁻³ m·K (constante de Wien)."))])
        return True
    if re.search(r"stefan|corps\s+noir|black[- ]?body|rayonnement\s+thermique|radiated\s+power", low) and temps:
        Tk = temps[0][0]
        sigma = sp.Rational("5.670374419e-8")
        M = sigma * Tk ** 4
        _interp_parts(res, T("loi de Stefan-Boltzmann"), [("T", temps[0][1])])
        extra = []
        if "S" in vals:
            extra.append(_q(sp.N(M * vals["S"][0], 15), r"\mathrm{W}", "W", caption=T("puissance rayonnée par %(s)s", s=raw["S"][0])))
        _phys_pods(res, T("Puissance rayonnée par unité de surface"), r"M = \sigma\, T^4", "M = σ T⁴", rf"M = 5{{,}}67 \times 10^{{-8}} \times {_sci(Tk)[0]}^4"
                   if pick("fr", "en") == "fr" else rf"M = 5.67 \times 10^{{-8}} \times {_sci(Tk)[0]}^4", sp.N(M, 15), r"\mathrm{W/m^2}", "W/m²",
                   extra + [note(T("σ ≈ 5,670 × 10⁻⁸ W·m⁻²·K⁻⁴ ; corps noir parfait (émissivité 1)."))])
        return True
    # ---- latent heat
    if re.search(r"(?:fondre|faire\s+fondre|fusion\s+de|melt(?:ing)?)\b.*\b(?:glace|ice)\b|chaleur\s+latente\s+de\s+fusion|latent\s+heat\s+of\s+fusion", low) and "m" in vals:
        kind = "fusion"
    elif re.search(r"(?:vaporiser|faire\s+bouillir\s+compl[eè]tement|evaporer|vapori[sz]e|boil\s+off|vaporization\s+of)\b.*\b(?:eau|water)\b|chaleur\s+latente\s+de\s+vaporisation|latent\s+heat\s+of\s+vapori[sz]ation", low) and "m" in vals:
        kind = "vaporisation"
    else:
        kind = None
    if kind:
        Lh, fr, en = _LATENT[kind]
        m_ = vals["m"][0]
        Qh = m_ * Lh
        _interp_parts(res, T("chaleur latente de fusion") if kind == "fusion" else T("chaleur latente de vaporisation"), [("m", raw["m"][0])])
        _phys_pods(res, T("Chaleur nécessaire"), r"Q = m\, L", "Q = m L", rf"Q = {_sci(m_)[0]} \times {_sci(Lh)[0]}", Qh, r"\mathrm{J}", "J",
                   [_q(Qh / 1000, r"\mathrm{kJ}", "kJ"), note(T("L_f ≈ 334 kJ/kg pour la glace à 0 °C ; la température ne change pas pendant la fusion.") if kind == "fusion"
                                                          else T("L_v ≈ 2257 kJ/kg pour l'eau à 100 °C ; la température ne change pas pendant l'ébullition."))])
        return True
    # ---- thermal expansion
    if re.search(r"dilatation\s+(?:thermique\s+)?(?:lineaire\s+)?d'une\s+(?:barre|tige|poutre|rail)|(?<!iso)thermal\s+expansion|expansion\s+of\s+an?\s+(?:steel|iron|aluminium|aluminum|copper|brass|glass)", low) \
            or (re.search(r"dilatation|expands?|expansion", low) and re.search(r"chauff|heated|°c|kelvin", low) and any(k in low for k in _EXPANSION)):
        mat = next((k for k in _EXPANSION if re.search(r"\b" + strip_accents(k) + r"\b", low)), None)
        if not mat or "l" not in vals:
            raise ParseError(T("Donnez le matériau, la longueur et l'échauffement, par ex. « dilatation d'une barre d'acier de 1 m chauffée de 50 °C »."))
        alpha = sp.Rational(_EXPANSION[mat][0])
        md = re.search(r"(?:de|by|of)\s+(\d+(?:\.\d+)?)\s*(?:°\s*c|k|degr)", q, re.I)
        dT = sp.Rational(md.group(1)) if md else (abs(temps[1][0] - temps[0][0]) if len(temps) >= 2 else None)
        if dT is None:
            raise ParseError(T("Précisez l'échauffement, par ex. « chauffée de 50 °C »."))
        L0 = vals["l"][0]
        dL = alpha * L0 * dT
        _interp_parts(res, T("dilatation thermique"), [("L₀", raw["l"][0]), ("ΔT", f"{dT} K"), ("α", f"{_EXPANSION[mat][0].replace('e-6', '')}×10⁻⁶ /K ({_EXPANSION[mat][1]})")])
        _phys_pods(res, T("Allongement"), r"\Delta L = \alpha\, L_0\, \Delta T", "ΔL = α L₀ ΔT", rf"\Delta L = {_sci(alpha)[0]} \times {_sci(L0)[0]} \times {_sci(dT)[0]}",
                   dL, r"\mathrm{m}", "m", [_q(dL * 1000, r"\mathrm{mm}", "mm"), _q(L0 + dL, r"\mathrm{m}", "m", caption=T("longueur finale"))])
        return True
    # ---- collisions (1D)
    if re.search(r"collision|choc\b|collide", low) and len(vals.get("m", [])) == 2:
        m1, m2 = vals["m"]
        vs = list(vals.get("v", []))
        if re.search(r"au\s+repos|immobile|at\s+rest|stationary", low) and len(vs) == 1:
            vs.append(sp.Integer(0))
        if len(vs) != 2:
            raise ParseError(T("Donnez les deux masses et les deux vitesses (« au repos » pour une vitesse nulle)."))
        v1, v2 = vs
        p = m1 * v1 + m2 * v2
        ke = (m1 * v1 ** 2 + m2 * v2 ** 2) / 2
        _interp_parts(res, T("collision"), [("m₁", raw["m"][0]), ("v₁", raw["v"][0]), ("m₂", raw["m"][1]), ("v₂", raw["v"][1] if len(raw["v"]) > 1 else "0 m/s")])
        if re.search(r"inelasti|mou|parfaitement\s+inelast|stick|colle", low) and not re.search(r"\belasti(?:que|c)\b(?!.*in)", low.replace("inelast", "")):
            v = p / (m1 + m2)
            ke2 = (m1 + m2) * v ** 2 / 2
            res.add(T("Vitesse commune"), [_q(v, r"\mathrm{m/s}", "m/s")], primary=True)
            res.add(T("Conservation de la quantité de mouvement"), item(latex=rf"m_1 v_1 + m_2 v_2 = (m_1 + m_2)\,v \Rightarrow v = \frac{{{_sci(p)[0]}}}{{{_sci(m1 + m2)[0]}}}",
                                                                         text=f"m1 v1 + m2 v2 = (m1 + m2) v ⇒ v = {_sci(p)[1]}/{_sci(m1 + m2)[1]}"))
            res.add(T("Énergie cinétique"), [_q(ke, r"\mathrm{J}", "J", caption=T("avant")), _q(ke2, r"\mathrm{J}", "J", caption=T("après")),
                                             _q(ke - ke2, r"\mathrm{J}", "J", caption=T("dissipée (chaleur, déformation)"))])
        else:
            u1 = ((m1 - m2) * v1 + 2 * m2 * v2) / (m1 + m2)
            u2 = ((m2 - m1) * v2 + 2 * m1 * v1) / (m1 + m2)
            res.add(T("Vitesses après le choc"), [_q(u1, r"\mathrm{m/s}", "m/s", caption="v₁'"), _q(u2, r"\mathrm{m/s}", "m/s", caption="v₂'")], primary=True)
            res.add(T("Formules du choc élastique"), [item(latex=r"v_1' = \frac{(m_1 - m_2) v_1 + 2 m_2 v_2}{m_1 + m_2},\quad v_2' = \frac{(m_2 - m_1) v_2 + 2 m_1 v_1}{m_1 + m_2}",
                                                           text="v1' = ((m1 − m2) v1 + 2 m2 v2)/(m1 + m2), v2' = ((m2 − m1) v2 + 2 m1 v1)/(m1 + m2)"),
                                                      note(T("Quantité de mouvement et énergie cinétique conservées : %(p)s kg·m/s et %(e)s J.", p=_sci(p)[1], e=_sci(ke)[1]))])
        return True
    # ---- Kepler's third law
    if re.search(r"kepler", low):
        ma = re.search(r"(\d+(?:\.\d+)?)\s*(?:ua|au|unit[eé]s?\s+astronomiques|astronomical\s+units?)\b", q, re.I)
        if ma:
            a = sp.Rational(ma.group(1))
            Ty = a ** sp.Rational(3, 2)
            _interp_parts(res, T("troisième loi de Kepler"), [("a", ma.group(0))], T("autour du Soleil"))
            res.add(T("Formule"), item(latex=r"\frac{T^2}{a^3} = \text{" + pick("cte", "const") + r"} \;\Rightarrow\; T_{\text{" + pick("ans", "years") + r"}} = a_{\text{" + pick("UA", "AU") + r"}}^{3/2}",
                                       text=pick("T² / a³ = cte ⇒ T (ans) = a (UA)^(3/2)", "T² / a³ = const ⇒ T (years) = a (AU)^(3/2)")))
            res.add(T("Période de révolution"), [_q(sp.N(Ty, 15), r"\text{" + T("ans") + "}", T("ans")),
                                                 _q(sp.N(Ty * sp.Rational("365.25"), 15), r"\text{" + T("jours") + "}", T("jours"))], primary=True)
            res.add(T("Remarque"), note(T("Avec la Terre pour référence : a = 1 UA, T = 1 an.")))
            return True
    # ---- impulse, power to lift, flow rate, continuity (Bernoulli)
    if re.search(r"\bimpulsion\b|\bimpulse\b", low) and "F" in vals and "t" in vals:
        F, dt = vals["F"][0], vals["t"][0]
        _interp_parts(res, T("impulsion"), [("F", raw["F"][0]), ("Δt", raw["t"][0])])
        _phys_pods(res, T("Impulsion"), r"J = F\,\Delta t", "J = F Δt", rf"J = {_sci(F)[0]} \times {_sci(dt)[0]}", F * dt, r"\mathrm{N\cdot s}", "N·s",
                   [note(T("L'impulsion est égale à la variation de quantité de mouvement Δp."))])
        return True
    if re.search(r"puissance\s+(?:necessaire\s+)?pour\s+(?:soulever|monter|elever)|power\s+(?:needed\s+|required\s+)?to\s+(?:lift|raise)", low) and "m" in vals and len(vals.get("l", [])) >= 1 and "t" in vals:
        m_, h, t_ = vals["m"][0], vals["l"][0], vals["t"][0]
        g981 = sp.Rational("9.81")
        P = m_ * g981 * h / t_
        _interp_parts(res, T("puissance pour soulever"), [("m", raw["m"][0]), ("h", raw["l"][0]), ("t", raw["t"][0])])
        _phys_pods(res, T("Puissance"), r"P = \frac{m g h}{t}", "P = m g h / t", rf"P = \frac{{{_sci(m_)[0]} \times 9{{,}}81 \times {_sci(h)[0]}}}{{{_sci(t_)[0]}}}"
                   if pick("fr", "en") == "fr" else rf"P = \frac{{{_sci(m_)[0]} \times 9.81 \times {_sci(h)[0]}}}{{{_sci(t_)[0]}}}", P, r"\mathrm{W}", "W",
                   [_q(m_ * g981 * h, r"\mathrm{J}", "J", caption=T("travail m g h")), note(T("Puissance utile, sans pertes (g = 9,81 m/s²)."))])
        return True
    if re.search(r"\bdebit\b|flow\s+rate", low) and "v" in vals and ("l" in vals or "S" in vals):
        v = vals["v"][0]
        if "S" in vals:
            S_ = vals["S"][0]
        else:
            d = vals["l"][0]
            S_ = sp.pi * d ** 2 / 4 if re.search(r"diametre|diameter", low) else sp.pi * d ** 2
        Qv = S_ * v
        _interp_parts(res, T("débit"), [("v", raw["v"][0])] + ([("S", raw["S"][0])] if "S" in vals else [("d" if re.search(r"diametre|diameter", low) else "r", raw["l"][0])]))
        _phys_pods(res, T("Débit volumique"), r"Q = S\,v", "Q = S v", rf"Q = {tex(sp.nsimplify(S_))} \times {_sci(v)[0]}", sp.N(Qv, 15), r"\mathrm{m^3/s}", "m³/s",
                   [_q(sp.N(Qv * 1000, 15), r"\mathrm{L/s}", "L/s"), _q(sp.N(Qv * 60000, 15), r"\mathrm{L/min}", "L/min")])
        return True
    if re.search(r"bernoulli|continuite|continuity", low) and re.search(r"A\s*_?1\s*=", q) and re.search(r"A\s*_?2\s*=", q):
        def area(name):
            mm = re.search(name + r"\s*=\s*(\d+(?:\.\d+)?)\s*(m²|m\^2|cm²|cm\^2)?", q)
            return sp.Rational(mm.group(1)) * (sp.Rational(1, 10**4) if mm.group(2) and mm.group(2).startswith("cm") else 1)
        mv = re.search(r"v\s*_?1\s*=\s*(\d+(?:\.\d+)?)", q)
        if not mv:
            raise ParseError(T("Donnez v₁, A₁ et A₂, par ex. « v1 = 2 m/s, A1 = 0,01 m², A2 = 0,005 m² »."))
        v1, A1, A2 = sp.Rational(mv.group(1)), area(r"A\s*_?1"), area(r"A\s*_?2")
        v2 = v1 * A1 / A2
        dP = sp.Rational(1000) * (v2 ** 2 - v1 ** 2) / 2
        res.interpretation(rf"v_1 = {_sci(v1)[0]}\ \mathrm{{m/s}},\ A_1 = {_sci(A1)[0]}\ \mathrm{{m^2}},\ A_2 = {_sci(A2)[0]}\ \mathrm{{m^2}}",
                           f"v1 = {_sci(v1)[1]} m/s, A1 = {_sci(A1)[1]} m², A2 = {_sci(A2)[1]} m²")
        res.add(T("Vitesse dans la section 2"), [item(latex=rf"A_1 v_1 = A_2 v_2 \Rightarrow v_2 = \frac{{{_sci(A1)[0]} \times {_sci(v1)[0]}}}{{{_sci(A2)[0]}}} = {_sci(v2)[0]}\ \mathrm{{m/s}}",
                                                      text=f"v2 = A1 v1 / A2 = {_sci(v2)[1]} m/s", caption=T("conservation du débit"))], primary=True)
        res.add(T("Différence de pression (Bernoulli)"), [item(latex=rf"p_1 - p_2 = \tfrac12 \rho (v_2^2 - v_1^2) = {_sci(dP)[0]}\ \mathrm{{Pa}}",
                                                               text=f"p1 − p2 = ½ ρ (v2² − v1²) = {_sci(dP)[1]} Pa", caption=T("eau, ρ = 1000 kg/m³, conduite horizontale"))])
        return True
    # ---- nuclear binding energy
    if re.search(r"energie\s+de\s+liaison|binding\s+energy", low):
        mm = re.search(r"\b(" + "|".join(_ELEMENTS_BE) + r")\b(?:\s*[- ]?\s*(\d+))?", low)
        mm2 = None if mm else re.search(r"\b(\d+)\s*[- ]?\s*(" + "|".join(_ELEMENTS_BE) + r")\b", low)
        if not mm and not mm2:
            raise ParseError(T("Noyaux connus : deutérium, tritium, hélium 3 et 4, lithium 6 et 7, carbone 12, oxygène 16, fer 56, uranium 235 et 238."))
        name, A = (mm.group(1), mm.group(2)) if mm else (mm2.group(2), mm2.group(1))
        Z, sym, fr, en, A0 = _ELEMENTS_BE[name]
        A = int(A) if A else A0
        if (Z, A) not in _MASSES_BE:
            raise ParseError(T("Noyaux connus : deutérium, tritium, hélium 3 et 4, lithium 6 et 7, carbone 12, oxygène 16, fer 56, uranium 235 et 238."))
        M = sp.Rational(_MASSES_BE[(Z, A)])
        N = A - Z
        dm = Z * _M_H1 + N * _M_N - M
        E = dm * _U_MEV
        res.interpretation(rf"{{}}^{{{A}}}\mathrm{{{sym}}}\ (\text{{{pick(fr, en)}}}),\ Z = {Z},\ N = {N}", f"{pick(fr + ' ' + str(A), en + '-' + str(A))}, Z = {Z}, N = {N}")
        res.add(T("Énergie de liaison"), [_q(sp.N(E, 15), r"\mathrm{MeV}", "MeV"), _q(sp.N(E / A, 15), r"\mathrm{MeV}", "MeV", caption=T("par nucléon"))], primary=True)
        res.add(T("Défaut de masse"), [item(latex=rf"\Delta m = Z\, m(^1\mathrm{{H}}) + N\, m_n - m(^{{{A}}}X) = {Z} \times {sp.N(_M_H1, 12)} + {N} \times {sp.N(_M_N, 12)} - {sp.N(M, 12)}",
                                            text=f"Δm = Z m(¹H) + N mn − m = {sp.N(dm, 9)} u"),
                                       item(latex=rf"\Delta m \approx {sp.N(dm, 9)}\ \mathrm{{u}},\quad E = \Delta m\, c^2,\ 1\ \mathrm{{u}} \cdot c^2 \approx 931{{,}}494\ \mathrm{{MeV}}"
                                            if pick("fr", "en") == "fr" else rf"\Delta m \approx {sp.N(dm, 9)}\ \mathrm{{u}},\quad E = \Delta m\, c^2,\ 1\ \mathrm{{u}} \cdot c^2 \approx 931.494\ \mathrm{{MeV}}",
                                            text="E = Δm c², 1 u·c² ≈ 931.494 MeV")])
        res.add(T("Remarque"), note(T("Masses atomiques (AME 2020) : les masses des électrons se compensent avec celle de l'hydrogène ¹H.")))
        return True
    return False


# ================================================================== thermodynamics, AC circuits, rotation, fluids, interference

_R_IDEAL = sp.Rational("8.314462618")
_FLUIDS = {   # density (kg/m³), dynamic viscosity (Pa·s) near 20 °C
    "eau": (1000, sp.Rational("1.0e-3"), "eau", "water"), "water": (1000, sp.Rational("1.0e-3"), "eau", "water"),
    "air": (sp.Rational("1.204"), sp.Rational("1.81e-5"), "air", "air"),
    "huile": (910, sp.Rational("0.081"), "huile d'olive", "olive oil"), "oil": (910, sp.Rational("0.081"), "huile d'olive", "olive oil"),
    "glycerine": (1260, sp.Rational("1.41"), "glycérine", "glycerol"), "glycerol": (1260, sp.Rational("1.41"), "glycérine", "glycerol"),
    "sang": (1060, sp.Rational("3.5e-3"), "sang", "blood"), "blood": (1060, sp.Rational("3.5e-3"), "sang", "blood"),
    "mercure": (13534, sp.Rational("1.53e-3"), "mercure", "mercury"), "mercury": (13534, sp.Rational("1.53e-3"), "mercure", "mercury"),
}
_INERTIA = [   # (pattern, coefficient, length used ("R" radius or "L" length), formula, French, English)
    (r"cylindre\s+creux|anneau|cerceau|couronne\s+mince|hollow\s+cylinder|thin[- ]walled\s+cylinder|\bring\b|\bhoop\b", 1, "R", "M R^2",
     "cylindre creux (anneau)", "hollow cylinder (ring)"),
    (r"sph[eè]re\s+creuse|coquille\s+sph[eé]rique|hollow\s+sphere|spherical\s+shell", sp.Rational(2, 3), "R", r"\tfrac{2}{3} M R^2",
     "sphère creuse", "hollow sphere"),
    (r"sph[eè]re|boule|bille|\bball\b|sphere", sp.Rational(2, 5), "R", r"\tfrac{2}{5} M R^2", "sphère pleine", "solid sphere"),
    (r"(?:tige|barre|baguette|\brod\b|\bbar\b).*(?:extr[eé]mit[eé]|\bend\b)|(?:extr[eé]mit[eé]|\bend\b).*(?:tige|barre|\brod\b|\bbar\b)", sp.Rational(1, 3), "L",
     r"\tfrac{1}{3} M L^2", "tige autour d'une extrémité", "rod about one end"),
    (r"tige|barre|baguette|\brod\b|\bbar\b", sp.Rational(1, 12), "L", r"\tfrac{1}{12} M L^2", "tige autour de son centre", "rod about its centre"),
    (r"disque|cylindre|\bdis[ck]\b|cylinder|poulie|pulley|roue|wheel", sp.Rational(1, 2), "R", r"\tfrac{1}{2} M R^2", "disque (cylindre plein)",
     "solid disc (cylinder)"),
    (r"masse\s+ponctuelle|point\s+mass|particule|particle|\bpoint\b", 1, "R", "M R^2", "masse ponctuelle", "point mass"),
]
_SIGNED = r"(-?\d+(?:\.\d+)?(?:\s*[eE]\s*-?\d+)?)"


def _omega(text):
    """Angular speed in rad/s from « 10 rad/s », « 300 tr/min », « 50 rpm », « 2 tours par seconde »."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(rad\s*/\s*s|tr\s*/\s*min|tours?\s*(?:/|par)\s*min(?:ute)?|rpm|rev\s*/\s*min|tr\s*/\s*s|tours?\s*(?:/|par)\s*s(?:econde)?|rev\s*/\s*s)", text, re.I)
    if not m:
        return None, None
    v, u = sp.Rational(m.group(1)), re.sub(r"\s+", "", m.group(2).lower())
    if u.startswith("rad"):
        return v, m.group(0)
    per_min = "min" in u or u == "rpm"
    return v * 2 * sp.pi / (60 if per_min else 1), m.group(0)


def _labelled_length(text, words):
    """A length (m) right after one of the words: « rayon 0.5 m », « de rayon 5 cm », « diameter 2 cm »."""
    m = re.search(rf"(?:{words})\s*(?:de\s+|d'|of\s+|=\s*|:\s*)?(\d+(?:\.\d+)?)\s*(mm|cm|dm|km|m|µm|μm|um|nm)\b", text, re.I)
    if not m:
        return None, None
    f = {"mm": sp.Rational(1, 1000), "cm": sp.Rational(1, 100), "dm": sp.Rational(1, 10), "km": 1000, "m": 1,
         "µm": sp.Rational(1, 10**6), "μm": sp.Rational(1, 10**6), "um": sp.Rational(1, 10**6), "nm": sp.Rational(1, 10**9)}[m.group(2).lower()]
    return sp.Rational(m.group(1)) * f, f"{m.group(1)} {m.group(2)}"


def _deg(x):
    return sp.N(x * 180 / sp.pi, 15)


def handle_thermo_circuits(q, res):
    low = strip_accents(q.lower().replace("’", "'"))
    vals, raw = _pv(q)
    temps = _temperatures(q)
    # ---- entropy change
    if re.search(r"entropi|entropy", low) and not re.search(r"gibbs|enthalpie\s+libre|free\s+energy|Δg|delta\s*g\b", low):
        subst = next((k for k in sorted(_SPECIFIC_HEAT, key=len, reverse=True) if re.search(rf"\b{strip_accents(k)}\b", low)), None)
        mQ = re.search(r"\bQ\s*=\s*" + _SIGNED + r"\s*(kJ|J)\b", q)
        if re.search(r"fusion|fondre|melt", low) and "m" in vals:
            Lh, Tm, kind = _LATENT["fusion"][0], sp.Rational("273.15"), T("fusion de la glace")
        elif re.search(r"vapori|ebullition|boil", low) and "m" in vals:
            Lh, Tm, kind = _LATENT["vaporisation"][0], sp.Rational("373.15"), T("vaporisation de l'eau")
        else:
            Lh = None
        if Lh is not None:
            m_ = vals["m"][0]
            dS = m_ * Lh / Tm
            _interp_parts(res, T("variation d'entropie"), [("m", raw["m"][0])], kind)
            _phys_pods(res, T("Variation d'entropie"), r"\Delta S = \frac{m\,L}{T}", "ΔS = m L / T",
                       rf"\Delta S = \frac{{{_sci(m_)[0]} \times {_sci(Lh)[0]}}}{{{_sci(Tm)[0]}}}", sp.N(dS, 15), r"\mathrm{J/K}", "J/K",
                       [note(T("Changement d'état à température constante T = %(t)s K.", t=_sci(Tm)[1]))])
            return True
        if subst and "m" in vals and len(temps) >= 2:
            (T1, t1), (T2, t2) = temps[0], temps[1]
            c, m_ = _SPECIFIC_HEAT[subst], vals["m"][0]
            if T1 <= 0 or T2 <= 0:
                raise ParseError(T("Les températures absolues doivent être positives."))
            dS = m_ * c * sp.log(T2 / T1)
            _interp_parts(res, T("variation d'entropie"), [("m", raw["m"][0]), ("T₁", t1), ("T₂", t2)], subst)
            _phys_pods(res, T("Variation d'entropie"), r"\Delta S = m\,c\,\ln\frac{T_2}{T_1}", "ΔS = m c ln(T₂/T₁)",
                       rf"\Delta S = {_sci(m_)[0]} \times {c} \times \ln\frac{{{_sci(T2)[0]}}}{{{_sci(T1)[0]}}}", sp.N(dS, 15), r"\mathrm{J/K}", "J/K",
                       [_q(m_ * c * (T2 - T1), r"\mathrm{J}", "J", caption=T("chaleur reçue Q = m c ΔT")),
                        note(T("c = %(c)s J/(kg·K) (%(s)s) ; températures en kelvins.", c=c, s=subst)),
                        note(T("ΔS > 0 : le corps s'échauffe.") if dS > 0 else T("ΔS < 0 : le corps se refroidit."))])
            return True
        if mQ and temps:
            Qv = sp.Rational(mQ.group(1).replace(" ", "")) * (1000 if mQ.group(2) == "kJ" else 1)
            Tk, tt = temps[0]
            _interp_parts(res, T("variation d'entropie"), [("Q", mQ.group(0).split("=")[1].strip()), ("T", tt)])
            _phys_pods(res, T("Variation d'entropie"), r"\Delta S = \frac{Q}{T}", "ΔS = Q / T", rf"\Delta S = \frac{{{_sci(Qv)[0]}}}{{{_sci(Tk)[0]}}}",
                       sp.N(Qv / Tk, 15) if not (Qv / Tk).is_Rational or (Qv / Tk).q > 1000 else Qv / Tk, r"\mathrm{J/K}", "J/K",
                       [note(T("Échange de chaleur réversible à température constante."))])
            return True
        if "n" in vals and len(vals.get("V", [])) >= 2:
            n_, (V1, V2) = vals["n"][0], vals["V"][:2]
            dS = n_ * _R_IDEAL * sp.log(V2 / V1)
            _interp_parts(res, T("variation d'entropie"), [("n", raw["n"][0]), ("V₁", raw["V"][0]), ("V₂", raw["V"][1])], T("gaz parfait, isotherme"))
            _phys_pods(res, T("Variation d'entropie"), r"\Delta S = n\,R\,\ln\frac{V_2}{V_1}", "ΔS = n R ln(V₂/V₁)",
                       rf"\Delta S = {_sci(n_)[0]} \times 8.314 \times \ln\frac{{{_sci(V2)[0]}}}{{{_sci(V1)[0]}}}", sp.N(dS, 15), r"\mathrm{J/K}", "J/K")
            return True
        if re.search(r"chauff|heat|refroid|cool|°\s*c|kelvin|fusion|vapori|\bgaz\b|\bgas\b|isotherm", low):
            raise ParseError(T("Donnez par ex. la masse, la substance et les deux températures : « variation d'entropie pour chauffer 1 kg d'eau de 20 °C à 80 °C »."))
        return False
    # ---- isothermal transformation of an ideal gas
    if re.search(r"isotherm", low) and re.search(r"travail|work|chaleur|heat|detente|compression|expansion|transformation", low):
        if not temps or len(vals.get("V", [])) < 2 and len(vals.get("p", [])) < 2:
            raise ParseError(T("Donnez n, la température et les deux volumes, par ex. « travail d'une détente isotherme de 1 mol de 10 L à 20 L à 300 K »."))
        Tk, tt = temps[-1]
        n_ = vals["n"][0] if "n" in vals else None
        if len(vals.get("V", [])) >= 2:
            V1, V2 = vals["V"][:2]
            ratio, ratio_tex, ratio_txt = V2 / V1, r"\frac{V_2}{V_1}", "V₂/V₁"
            given = [("V₁", raw["V"][0]), ("V₂", raw["V"][1])]
        else:
            P1, P2 = vals["p"][:2]
            ratio, ratio_tex, ratio_txt = P1 / P2, r"\frac{P_1}{P_2}", "P₁/P₂"
            given = [("P₁", raw["p"][0]), ("P₂", raw["p"][1])]
        if n_ is None:
            if "p" in vals and "V" in vals:
                nRT = vals["p"][0] * vals["V"][0]
            else:
                raise ParseError(T("Donnez la quantité de gaz (mol), par ex. « 1 mol »."))
        else:
            nRT = n_ * _R_IDEAL * Tk
        W = -nRT * sp.log(ratio)
        _interp_parts(res, T("transformation isotherme"), ([("n", raw["n"][0])] if n_ is not None else []) + given + [("T", tt)], T("gaz parfait"))
        res.add(T("Formule"), item(latex=rf"W = -n\,R\,T\,\ln{ratio_tex}", text=f"W = −n R T ln({ratio_txt})", caption=T("travail reçu par le gaz")))
        res.add(T("Travail"), [_q(sp.N(W, 15), r"\mathrm{J}", "J", caption=T("travail reçu par le gaz")),
                               _q(sp.N(-W, 15), r"\mathrm{J}", "J", caption=T("travail fourni par le gaz"))], primary=True)
        res.add(T("Bilan"), [item(latex=r"\Delta U = 0 \;\Rightarrow\; Q = -W", text="ΔU = 0 ⇒ Q = −W"),
                             _q(sp.N(-W, 15), r"\mathrm{J}", "J", caption=T("chaleur reçue par le gaz")),
                             note(T("Détente : le gaz fournit du travail et reçoit autant de chaleur.") if ratio > 1 else
                                  T("Compression : le gaz reçoit du travail et cède autant de chaleur."))])
        return True
    # ---- reversible adiabatic transformation
    if re.search(r"adiabati", low) and re.search(r"detente|compression|expansion|transformation|process|γ|gamma|\bl\b|litre|liter|bar|atm|pa\b", low):
        mg = re.search(r"(?:γ|gamma)\s*(?:=|:|de|of)?\s*(\d+(?:\.\d+)?)", q, re.I)
        g = sp.Rational(mg.group(1)) if mg else sp.Rational(7, 5)
        if g <= 1:
            raise ParseError(T("γ doit être supérieur à 1."))
        if len(vals.get("V", [])) < 2:
            raise ParseError(T("Donnez la pression initiale et les deux volumes, par ex. « détente adiabatique gamma = 1.4 de 1 bar, 10 L à 20 L »."))
        V1, V2 = vals["V"][:2]
        given = ([("P₁", raw["p"][0])] if "p" in vals else []) + [("V₁", raw["V"][0]), ("V₂", raw["V"][1])] + ([("T₁", temps[0][1])] if temps else []) + [("γ", _sci(g)[1])]
        _interp_parts(res, T("compression adiabatique") if V2 < V1 else T("détente adiabatique"), given, T("réversible, gaz parfait"))
        res.add(T("Lois de Laplace"), item(latex=r"P\,V^{\gamma} = \text{cte},\quad T\,V^{\gamma - 1} = \text{cte}" if pick("fr", "en") == "fr" else
                                           r"P\,V^{\gamma} = \text{const},\quad T\,V^{\gamma - 1} = \text{const}",
                                           text=pick("P V^γ = cte, T V^(γ−1) = cte", "P V^γ = const, T V^(γ−1) = const")))
        out = []
        if "p" in vals:
            P1 = vals["p"][0]
            P2 = P1 * (V1 / V2) ** g
            W = (P2 * V2 - P1 * V1) / (g - 1)
            out.append(_q(sp.N(P2, 15), r"\mathrm{Pa}", "Pa", caption=T("pression finale P₂ = P₁ (V₁/V₂)^γ")))
            out.append(_q(sp.N(P2 / 10**5, 15), r"\mathrm{bar}", "bar", caption=T("pression finale")))
        if temps:
            T2 = temps[0][0] * (V1 / V2) ** (g - 1)
            out.append(_q(sp.N(T2, 15), r"\mathrm{K}", "K", caption=T("température finale T₂ = T₁ (V₁/V₂)^(γ−1)")))
        if not out:
            raise ParseError(T("Donnez la pression ou la température initiale, par ex. « 1 bar » ou « 300 K »."))
        res.add(T("État final"), out, primary=True)
        if "p" in vals:
            res.add(T("Travail"), [item(latex=r"W = \frac{P_2 V_2 - P_1 V_1}{\gamma - 1}", text="W = (P₂V₂ − P₁V₁)/(γ − 1)"),
                                   _q(sp.N(W, 15), r"\mathrm{J}", "J", caption=T("travail reçu par le gaz (Q = 0, donc ΔU = W)"))])
        if not mg:
            res.add(T("Remarque"), note(T("γ = 1,4 supposé (gaz diatomique, comme l'air).")))
        return True
    # ---- first law
    if re.search(r"premier\s+principe|first\s+law|\bdelta\s*u\b|Δu", low) and re.search(r"\bQ\s*=", q) and re.search(r"\bW\s*=", q):
        mq = re.search(r"\bQ\s*=\s*" + _SIGNED + r"\s*(kJ|J)?", q)
        mw = re.search(r"\bW\s*=\s*" + _SIGNED + r"\s*(kJ|J)?", q)
        if not (mq and mw):
            raise ParseError(T("Donnez Q et W, par ex. « premier principe Q = 500 J, W = -200 J »."))
        Qv = sp.Rational(mq.group(1).replace(" ", "")) * (1000 if mq.group(2) == "kJ" else 1)
        Wv = sp.Rational(mw.group(1).replace(" ", "")) * (1000 if mw.group(2) == "kJ" else 1)
        dU = Qv + Wv
        _interp_parts(res, T("premier principe"), [("Q", f"{_sci(Qv)[1]} J"), ("W", f"{_sci(Wv)[1]} J")])
        res.add(T("Formule"), item(latex=r"\Delta U = Q + W", text="ΔU = Q + W", caption=T("Q et W comptés positivement quand le système les reçoit")))
        res.add(T("Variation d'énergie interne"), item(latex=rf"\Delta U = {_sci(Qv)[0]} + ({_sci(Wv)[0]}) = {_sci(dU)[0]}\;\mathrm{{J}}",
                                                     text=f"ΔU = {_sci(Qv)[1]} + ({_sci(Wv)[1]}) = {_sci(dU)[1]} J"), primary=True)
        res.add(T("Autre convention"), item(latex=rf"\Delta U = Q - W = {_sci(Qv - Wv)[0]}\;\mathrm{{J}}", text=f"ΔU = Q − W = {_sci(Qv - Wv)[1]} J",
                                            caption=T("si W désigne le travail fourni par le système (convention des ingénieurs)")))
        return True
    # ---- voltage divider
    if re.search(r"diviseur\s+de\s+tension|pont\s+diviseur|voltage\s+divider|potential\s+divider", low):
        Rs = vals.get("R", [])
        if "U" not in vals or len(Rs) < 2:
            raise ParseError(T("Donnez la tension et les deux résistances, par ex. « pont diviseur de tension 12 V, R1 = 1 kΩ, R2 = 2 kΩ »."))
        U, R1, R2 = vals["U"][0], Rs[0], Rs[1]
        Uout = U * R2 / (R1 + R2)
        _interp_parts(res, T("pont diviseur de tension"), [("U", raw["U"][0]), ("R₁", raw["R"][0]), ("R₂", raw["R"][1])])
        _phys_pods(res, T("Tension de sortie"), r"U_s = U\,\frac{R_2}{R_1 + R_2}", "Us = U R₂ / (R₁ + R₂)",
                   rf"U_s = {_sci(U)[0]} \times \frac{{{_sci(R2)[0]}}}{{{_sci(R1)[0]} + {_sci(R2)[0]}}}", Uout, r"\mathrm{V}", "V",
                   [_q(U * R1 / (R1 + R2), r"\mathrm{V}", "V", caption=T("tension aux bornes de R₁")),
                    _q(U / (R1 + R2), r"\mathrm{A}", "A", caption=T("courant I = U / (R₁ + R₂)")),
                    note(T("Sortie prise aux bornes de R₂, sans charge branchée (courant de sortie nul)."))])
        return True
    # ---- RC circuit: capacitor voltage at a given time
    if re.search(r"\bcharge\b|decharge|charging|discharg", low) and re.search(r"condensateur|capacitor|\brc\b", low) \
            and re.search(r"apres|after|au\s+bout\s+de|\bt\s*=|at\s+t\b|a\s+t\b", low):
        mt = re.search(r"(?:\bRC|τ|\btau)\s*=\s*(\d+(?:\.\d+)?)\s*(ms|µs|μs|us|s)\b", q)
        rest = q[:mt.start()] + " " + q[mt.end():] if mt else q
        unit = {"ms": sp.Rational(1, 1000), "µs": sp.Rational(1, 10**6), "μs": sp.Rational(1, 10**6), "us": sp.Rational(1, 10**6), "s": 1}
        mc = _CAPA.search(q) or re.search(r"(\d+(?:\.\d+)?)\s*(µF|μF|uF|nF|pF|mF)\b", q)
        rv, rraw = _pv(rest)
        if mt:
            tau = sp.Rational(mt.group(1)) * unit[mt.group(2)]
            tau_raw = f"{mt.group(1)} {mt.group(2)}"
        elif mc and "R" in rv:
            tau = rv["R"][0] * sp.Rational(mc.group(1)) * _CAPA_UNIT[mc.group(2).lower()]
            tau_raw = None
        else:
            raise ParseError(T("Donnez la constante de temps (RC = 1 s) ou R et C, la durée et la tension, par ex. « charge d'un condensateur RC = 1 s après 2 s sous 5 V »."))
        mtime = re.search(r"(?:apr[eè]s|after|au\s+bout\s+de|\bt\s*=|at\s+t\s*=?|à\s+t\s*=?)\s*(\d+(?:\.\d+)?)\s*(ms|µs|μs|us|s|min)\b", rest, re.I)
        if not mtime:
            raise ParseError(T("Précisez l'instant, par ex. « après 2 s »."))
        tt = sp.Rational(mtime.group(1)) * (60 if mtime.group(2) == "min" else unit.get(mtime.group(2), 1))
        E = rv["U"][0] if "U" in rv else None
        dis = bool(re.search(r"decharge|discharg", low))
        x = sp.exp(-tt / tau)
        frac = x if dis else 1 - x
        parts = ([("τ", tau_raw)] if tau_raw else [("R", rraw["R"][0]), ("C", f"{mc.group(1)} {mc.group(2)}")]) + [("t", f"{mtime.group(1)} {mtime.group(2)}")] \
            + ([("E", rraw["U"][0])] if E is not None else [])
        _interp_parts(res, T("décharge d'un condensateur") if dis else T("charge d'un condensateur"), parts)
        res.add(T("Formule"), item(latex=r"u_C(t) = E\,e^{-t/\tau}" if dis else r"u_C(t) = E\,\left(1 - e^{-t/\tau}\right)",
                                   text="u_C(t) = E e^(−t/τ)" if dis else "u_C(t) = E (1 − e^(−t/τ))", caption=r"τ = R C"))
        items = [_q(sp.N(100 * frac, 15), r"\%", "%", caption=T("fraction de E"))]
        if E is not None:
            items.insert(0, _q(sp.N(E * frac, 15), r"\mathrm{V}", "V", caption=T("tension aux bornes du condensateur")))
        res.add(T("Tension à t = %(t)s", t=f"{mtime.group(1)} {mtime.group(2)}"), items, primary=True)
        res.add(T("Repères"), [note(T("t/τ = %(r)s", r=_sci(tt / tau)[1])),
                               note(T("À t = τ : 63 % (charge) ou 37 % (décharge) ; à t = 5τ, le régime permanent est pratiquement atteint."))])
        return True
    # ---- series RLC impedance
    if re.search(r"\brlc\b|\brl\b|imp[eé]dance|impedance", low) and (_CAPA.search(q) or _INDUC.search(q) or re.search(r"\bL\s*=", q)):
        mR = re.search(r"\bR\s*=\s*(\d+(?:\.\d+)?)\s*(kΩ|Ω|kohms?|ohms?)?", q, re.I)
        R = sp.Rational(mR.group(1)) * (1000 if mR.group(2) and mR.group(2).lower().startswith("k") else 1) if mR else (vals["R"][0] if "R" in vals else 0)
        ml = _INDUC.search(q)
        mc = _CAPA.search(q)
        L = sp.Rational(ml.group(1)) * _INDUC_UNIT[ml.group(2).lower()] if ml else None
        C = sp.Rational(mc.group(1)) * _CAPA_UNIT[mc.group(2).lower()] if mc else None
        mw = re.search(r"(?:ω|omega)\s*=\s*(\d+(?:\.\d+)?)", q, re.I)
        if "f" in vals:
            w = 2 * sp.pi * vals["f"][0]
        elif mw:
            w = sp.Rational(mw.group(1))
        else:
            raise ParseError(T("Donnez la fréquence, par ex. « à 50 Hz »."))
        if re.search(r"parall", low):
            raise ParseError(T("Seul le circuit RLC série est pris en charge."))
        XL = w * L if L is not None else 0
        XC = 1 / (w * C) if C is not None else 0
        X = XL - XC
        Z = sp.sqrt(R ** 2 + X ** 2)
        phi = sp.atan2(X, R)
        parts = [("R", (mR.group(1) + " " + (mR.group(2) or "Ω")) if mR else (raw["R"][0] if "R" in vals else "0"))] \
            + ([("L", f"{ml.group(1)} {ml.group(2)}")] if ml else []) + ([("C", f"{mc.group(1)} {mc.group(2)}")] if mc else []) \
            + ([("f", raw["f"][0])] if "f" in vals else [("ω", f"{mw.group(1)} rad/s")])
        _interp_parts(res, T("circuit RLC série") if L is not None and C is not None else T("circuit série"), parts)
        res.add(T("Formule"), item(latex=r"Z = \sqrt{R^2 + \left(L\omega - \frac{1}{C\omega}\right)^2},\quad \tan\varphi = \frac{L\omega - \frac{1}{C\omega}}{R}",
                                   text="Z = √(R² + (Lω − 1/(Cω))²), tan φ = (Lω − 1/(Cω)) / R"))
        res.add(T("Impédance"), _q(sp.N(Z, 15), r"\Omega", "Ω"), primary=True)
        detail = []
        if L is not None:
            detail.append(_q(sp.N(XL, 15), r"\Omega", "Ω", caption=T("réactance de la bobine X_L = Lω")))
        if C is not None:
            detail.append(_q(sp.N(XC, 15), r"\Omega", "Ω", caption=T("réactance du condensateur X_C = 1/(Cω)")))
        detail.append(_q(_deg(phi), "°", "°", caption=T("déphasage φ de la tension sur le courant")))
        res.add(T("Détail"), detail)
        extra = []
        if "U" in vals:
            I = vals["U"][0] / Z
            extra += [_q(sp.N(I, 15), r"\mathrm{A}", "A", caption=T("intensité efficace I = U / Z")),
                      _q(sp.N(vals["U"][0] * I * sp.cos(phi), 15), r"\mathrm{W}", "W", caption=T("puissance active P = U I cos φ"))]
        if L is not None and C is not None:
            extra.append(_q(sp.N(1 / (2 * sp.pi * sp.sqrt(L * C)), 15), r"\mathrm{Hz}", "Hz", caption=T("fréquence de résonance f₀ = 1/(2π√(LC))")))
        extra.append(note(T("Circuit inductif (la tension est en avance sur le courant).") if X > 0 else
                          T("Circuit capacitif (la tension est en retard sur le courant).") if X < 0 else T("Résonance : Z = R.")))
        res.add(T("Autres valeurs"), extra)
        return True
    # ---- moment of inertia, angular momentum, rotational kinetic energy
    if re.search(r"moment\s+d'inertie|moment\s+of\s+inertia|rotational\s+inertia|moment\s+cinetique|angular\s+momentum|"
                 r"energie\s+cinetique\s+de\s+rotation|rotational\s+kinetic\s+energy", low) \
            and not re.search(r"\bsection|quadratique|second\s+moment|area\s+moment|\bpoutre|\bbeam\b|\bprofil", low):   # second moment of area: handle_engineering_physics
        shape = next((s for s in _INERTIA if re.search(s[0], low)), None)
        w, w_raw = _omega(q)
        if "m" not in vals:
            raise ParseError(T("Donnez la masse et les dimensions, par ex. « moment d'inertie d'un disque de masse 2 kg et de rayon 0.5 m »."))
        M = vals["m"][0]
        if shape is None and re.search(r"moment\s+cinetique|angular\s+momentum", low) and "v" in vals and "l" in vals:
            r_, v = vals["l"][0], vals["v"][0]
            _interp_parts(res, T("moment cinétique"), [("m", raw["m"][0]), ("v", raw["v"][0]), ("r", raw["l"][0])], T("point matériel, vitesse perpendiculaire au rayon"))
            _phys_pods(res, T("Moment cinétique"), r"L = m\,v\,r", "L = m v r", rf"L = {_sci(M)[0]} \times {_sci(v)[0]} \times {_sci(r_)[0]}",
                       M * v * r_, r"\mathrm{kg\,m^2/s}", "kg·m²/s")
            return True
        if shape is None:
            raise ParseError(T("Précisez la forme : disque, cylindre creux, sphère pleine ou creuse, tige…"))
        pat, k, dim, ftex, fr, en = shape
        if dim == "R":
            r_, r_raw = _labelled_length(q, r"rayon|radius")
            if r_ is None:
                d_, d_raw = _labelled_length(q, r"diam[eè]tre|diameter")
                r_, r_raw = (d_ / 2, d_raw) if d_ is not None else (vals["l"][0], raw["l"][0]) if "l" in vals else (None, None)
                sym = "D" if d_ is not None else "R"
            else:
                sym = "R"
        else:
            r_, r_raw = _labelled_length(q, r"longueur|length|long")
            if r_ is None and "l" in vals:
                r_, r_raw = vals["l"][0], raw["l"][0]
            sym = "L"
        if r_ is None:
            raise ParseError(T("Il manque une donnée : %(p)s.", p=T("rayon") if dim == "R" else T("longueur")))
        I = k * M * r_ ** 2
        parts = [("M", raw["m"][0]), (sym, r_raw)] + ([("ω", w_raw)] if w is not None else [])
        _interp_parts(res, pick(fr, en), parts)
        Itex = rf"I = {ftex.replace('M R^2', 'M\\,R^2').replace('M L^2', 'M\\,L^2')}"
        Itxt = "I = " + ftex.replace(r"\tfrac{1}{2} ", "½ ").replace(r"\tfrac{2}{3} ", "(2/3) ").replace(r"\tfrac{2}{5} ", "(2/5) ") \
            .replace(r"\tfrac{1}{3} ", "(1/3) ").replace(r"\tfrac{1}{12} ", "(1/12) ").replace("^2", "²")
        want_L = re.search(r"moment\s+cinetique|angular\s+momentum", low)
        want_E = re.search(r"energie\s+cinetique|kinetic\s+energy", low)
        if (want_L or want_E) and w is None:
            raise ParseError(T("Donnez la vitesse angulaire, par ex. « 10 rad/s » ou « 300 tr/min »."))
        if want_L or want_E:
            res.add(T("Moment d'inertie"), [item(latex=Itex, text=Itxt),
                                            _q(I, r"\mathrm{kg\,m^2}", "kg·m²")])
            Lm, Ek = I * w, I * w ** 2 / 2
            Lq = _q(Lm if Lm.is_Rational else sp.N(Lm, 15), r"\mathrm{kg\,m^2/s}", "kg·m²/s", caption="L = I ω")
            Eq = _q(Ek if Ek.is_Rational else sp.N(Ek, 15), r"\mathrm{J}", "J", caption="E = ½ I ω²")
            res.add(T("Moment cinétique") if want_L else T("Énergie cinétique de rotation"), Lq if want_L else Eq, primary=True)
            res.add(T("Énergie cinétique de rotation") if want_L else T("Moment cinétique"), Eq if want_L else Lq)
        else:
            res.add(T("Formule"), item(latex=Itex, text=Itxt))
            res.add(T("Moment d'inertie"), _q(I, r"\mathrm{kg\,m^2}", "kg·m²"), primary=True)
            if w is not None:
                res.add(T("Autres valeurs"), [_q(I * w if (I * w).is_Rational else sp.N(I * w, 15), r"\mathrm{kg\,m^2/s}", "kg·m²/s", caption="L = I ω")])
        res.add(T("Remarque"), note(T("Axe de symétrie passant par le centre de masse, sauf mention contraire ; théorème de Huygens : I = I_G + M d².")))
        return True
    # ---- Reynolds number
    if re.search(r"reynolds", low):
        fl = next((k for k in sorted(_FLUIDS, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
        rho, mu, fr, en = _FLUIDS[fl or "eau"]
        D, D_raw = _labelled_length(q, r"diam[eè]tre|diameter|tuyau|pipe|conduite|tube|canalisation")
        if D is None and "l" in vals:
            D, D_raw = vals["l"][0], raw["l"][0]
        if "v" not in vals or D is None:
            raise ParseError(T("Donnez la vitesse et le diamètre, par ex. « nombre de Reynolds eau à 1 m/s dans un tuyau de 5 cm »."))
        v = vals["v"][0]
        Re = rho * v * D / mu
        _interp_parts(res, T("nombre de Reynolds"), [("v", raw["v"][0]), ("D", D_raw)], pick(fr, en))
        lt, tt, exact = _sci(Re if Re.is_Integer else sp.N(Re, 15))
        res.add(T("Formule"), item(latex=r"Re = \frac{\rho\,v\,D}{\mu}", text="Re = ρ v D / μ"))
        rel = "=" if exact else r"\approx"
        res.add(T("Nombre de Reynolds"), item(latex=rf"Re = \frac{{{_sci(rho)[0]} \times {_sci(v)[0]} \times {_sci(D)[0]}}}{{{_sci(mu)[0]}}} {rel} {lt}",
                                              text=f"Re {'=' if exact else '≈'} {tt}"), primary=True)
        res.add(T("Autres valeurs"), [note(T("Écoulement laminaire (Re < 2000).") if Re < 2000 else T("Régime de transition (2000 < Re < 4000).") if Re < 4000
                         else T("Écoulement turbulent (Re > 4000).")),
                    note(T("ρ = %(r)s kg/m³, μ = %(m)s Pa·s (%(f)s, vers 20 °C).", r=_sci(rho)[1], m=_sci(mu)[1], f=pick(fr, en)))]
                   + ([] if fl else [note(T("Fluide supposé : eau."))]))
        return True
    # ---- Poiseuille's law
    if re.search(r"poiseuille", low):
        r_, r_raw = _labelled_length(q, r"rayon|radius|\b[rR](?=\s*=)")
        if r_ is None:
            d_, d_raw = _labelled_length(q, r"diam[eè]tre|diameter|\b[dD](?=\s*=)")
            r_, r_raw = (d_ / 2, d_raw) if d_ is not None else (None, None)
        L_, L_raw = _labelled_length(q, r"longueur|length|long|\bL(?=\s*=)")
        fl = next((k for k in sorted(_FLUIDS, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
        meta = re.search(r"(?:η|eta|viscosit[eé]|viscosity|μ)\s*(?:=|:|de|of)?\s*(\d+(?:\.\d+)?(?:\s*[eE]\s*-?\d+)?)\s*(mPa\s*\.?\s*s|Pa\s*\.?\s*s)?", q, re.I)
        eta = (sp.Rational(meta.group(1).replace(" ", "")) * (sp.Rational(1, 1000) if meta.group(2) and meta.group(2).lower().startswith("m") else 1)) if meta \
            else (_FLUIDS[fl][1] if fl else None)
        formula = item(latex=r"Q_V = \frac{\pi\,r^4\,\Delta P}{8\,\eta\,L}", text="Q = π r⁴ ΔP / (8 η L)",
                       caption=T("loi de Hagen-Poiseuille : débit volumique d'un écoulement laminaire dans un tube"))
        if r_ is None or L_ is None or "p" not in vals or eta is None:
            res.interpretation(r"\text{" + T("loi de Poiseuille") + "}", T("loi de Poiseuille"))
            res.add(T("Formule"), formula, primary=True)
            res.add(T("Notations"), note(T("r : rayon du tube, L : longueur, ΔP : différence de pression, η : viscosité dynamique (Pa·s).")))
            res.add(T("Remarques"), [note(T("Le débit varie comme r⁴ : diviser le rayon par 2 divise le débit par 16.")),
                                     note(T("Valable pour un écoulement laminaire (Re < 2000) d'un fluide newtonien."))])
            return True
        dP = vals["p"][0]
        Qv = sp.pi * r_ ** 4 * dP / (8 * eta * L_)
        _interp_parts(res, T("loi de Poiseuille"), [("r" if re.search(r"rayon|radius|\b[rR]\s*=", q) else "D", r_raw), ("L", L_raw), ("ΔP", raw["p"][0]),
                                                    ("η", _sci(eta)[1] + " Pa·s")])
        res.add(T("Formule"), formula)
        res.add(T("Débit volumique"), [_q(sp.N(Qv, 15), r"\mathrm{m^3/s}", "m³/s"), _q(sp.N(Qv * 1000, 15), r"\mathrm{L/s}", "L/s")], primary=True)
        v_mean = Qv / (sp.pi * r_ ** 2)
        rho = sp.nsimplify(_FLUIDS[fl][0]) if fl else None
        extra = [_q(sp.N(Qv * 3600 * 1000, 15), r"\mathrm{L/h}", "L/h"),
                 _q(sp.N(v_mean, 15), r"\mathrm{m/s}", "m/s", caption=T("vitesse moyenne v = Q / (π r²)"))]
        if rho is not None:
            Re = rho * v_mean * 2 * r_ / eta
            extra.append(_q(sp.N(Re, 15), "", "", caption=T("nombre de Reynolds Re = ρ v D / η")))
            extra.append(note(T("Re < 2000 : écoulement laminaire, la loi de Poiseuille s'applique.") if Re < 2000 else
                              T("Re > 2000 : l'écoulement n'est plus laminaire, la loi de Poiseuille surestime le débit.")))
        res.add(T("Autres valeurs"), extra)
        return True
    # ---- diffraction grating
    if re.search(r"reseau\s+(?:de\s+diffraction|optique)|diffraction\s+grating|\bgrating\b", low):
        mn = re.search(r"(\d+(?:\.\d+)?)\s*(?:traits|lignes|fentes|lines|slits|rulings)\s*(?:par|/|per)\s*(mm|cm|m|µm|μm)\b", q, re.I)
        md = re.search(r"\b(?:pas|d|spacing)\s*=?\s*(\d+(?:\.\d+)?)\s*(µm|μm|um|mm|nm)\b", q, re.I)
        lam = next((v for v, r_ in zip(vals.get("l", []), raw.get("l", [])) if re.search(r"nm|µm|μm|um", r_) and v < sp.Rational(1, 10**5)), None)
        if lam is None or not (mn or md):
            raise ParseError(T("Donnez le nombre de traits par mm et la longueur d'onde, par ex. « réseau de diffraction 500 traits par mm, λ = 600 nm »."))
        if mn:
            per = {"mm": 1000, "cm": 100, "m": 1, "µm": 10**6, "μm": 10**6}[mn.group(2).lower()]
            d = 1 / (sp.Rational(mn.group(1)) * per)
        else:
            d = sp.Rational(md.group(1)) * {"µm": sp.Rational(1, 10**6), "μm": sp.Rational(1, 10**6), "um": sp.Rational(1, 10**6),
                                             "mm": sp.Rational(1, 1000), "nm": sp.Rational(1, 10**9)}[md.group(2).lower()]
        kmax = int(sp.floor(d / lam)) if d / lam != int(d / lam) else int(d / lam) - 1
        lam_raw = next(r_ for v, r_ in zip(vals["l"], raw["l"]) if v == lam)
        _interp_parts(res, T("réseau de diffraction"), ([("N", f"{mn.group(1)} / {mn.group(2)}")] if mn else [("d", f"{md.group(1)} {md.group(2)}")]) + [("λ", lam_raw)])
        res.add(T("Formule"), item(latex=r"d\,\sin\theta_k = k\,\lambda,\quad d = \frac{1}{N}", text="d sin θk = k λ, d = 1/N"))
        if kmax < 1:
            raise ParseError(T("Le pas du réseau est plus petit que la longueur d'onde : aucun ordre de diffraction."))
        rows = [_q(_deg(sp.asin(k * lam / d)), "°", "°", caption=T("ordre %(k)s", k=k)) for k in range(1, min(kmax, 8) + 1)]
        res.add(T("Angles de diffraction"), rows, primary=True)
        res.add(T("Autres valeurs"), [_q(d * 10**6, r"\mathrm{\mu m}", "µm", caption=T("pas du réseau d")),
                                      note(T("Ordre maximal : %(k)s (sin θ ≤ 1), soit %(n)s taches en comptant l'ordre 0 et les deux côtés.", k=kmax, n=2 * kmax + 1))])
        return True
    # ---- Young's double slits
    if re.search(r"fentes\s+(?:de\s+)?young|young'?s?\s+(?:double|slits?|experiment|fringes?)|fentes|double[- ]slit|two[- ]slit|interfrange|fringe", low) \
            and not re.search(r"module|modulus", low):
        msep = re.search(r"(?<![\w.])(a|b|d)\s*=\s*(\d+(?:\.\d+)?)\s*(mm|µm|μm|um|cm|m)\b", q)
        mdist = re.search(r"(?<![\w.])(D|L)\s*=\s*(\d+(?:\.\d+)?)\s*(m|cm|mm)\b", q)
        lam = next((v for v, r_ in zip(vals.get("l", []), raw.get("l", [])) if re.search(r"nm", r_)), None)
        if not (msep and mdist and lam):
            raise ParseError(T("Donnez l'écart des fentes, la distance à l'écran et la longueur d'onde, par ex. « fentes de Young a = 0.1 mm, D = 1 m, λ = 500 nm »."))
        f = {"mm": sp.Rational(1, 1000), "µm": sp.Rational(1, 10**6), "μm": sp.Rational(1, 10**6), "um": sp.Rational(1, 10**6), "cm": sp.Rational(1, 100), "m": 1}
        a = sp.Rational(msep.group(2)) * f[msep.group(3).lower()]
        D = sp.Rational(mdist.group(2)) * f[mdist.group(3).lower()]
        i_ = lam * D / a
        lam_raw = next(r_ for v, r_ in zip(vals["l"], raw["l"]) if v == lam)
        s, Dn = msep.group(1), mdist.group(1)
        _interp_parts(res, T("fentes de Young"), [(s, f"{msep.group(2)} {msep.group(3)}"), (Dn, f"{mdist.group(2)} {mdist.group(3)}"), ("λ", lam_raw)])
        isym, isym_t = pick("i", r"\Delta y"), pick("i", "Δy")
        _phys_pods(res, T("Interfrange"), rf"{isym} = \frac{{\lambda\,{Dn}}}{{{s}}}", f"{isym_t} = λ {Dn} / {s}",
                   rf"{isym} = \frac{{{_sci(lam)[0]} \times {_sci(D)[0]}}}{{{_sci(a)[0]}}}", i_ * 1000, r"\mathrm{mm}", "mm",
                   [note(T("Distance entre deux franges brillantes (ou sombres) consécutives ; valable si %(D)s est grand devant %(a)s.", D=Dn, a=s)),
                    _q(i_ * 1000 / 2, r"\mathrm{mm}", "mm", caption=T("position de la première frange sombre"))])
        return True
    return False


# ================================================================== astronomy

_PARSEC = sp.Rational("3.0856775814913673e16")       # m
_LIGHT_YEAR = sp.Rational("9.4607304725808e15")      # m
_AU = sp.Rational("1.495978707e11")                  # m
_SIDEREAL_DAY = sp.Rational("86164.0905")            # s
_EARTH_EQ_RADIUS = sp.Rational("6.378137e6")         # m
_SUN_T = 5772                                        # K, effective temperature of the Sun
_STEFAN = sp.Rational("5.670374419e-8")              # W m⁻² K⁻⁴
_H0_DEFAULT = sp.Integer(70)                         # km/s/Mpc
_ORBIT_DAYS = {   # sidereal orbital periods (days)
    "Mercure": sp.Rational("87.969"), "Vénus": sp.Rational("224.701"), "Terre": sp.Rational("365.256"), "Mars": sp.Rational("686.980"),
    "Jupiter": sp.Rational("4332.59"), "Saturne": sp.Rational("10759.22"), "Uranus": sp.Rational("30688.5"), "Neptune": sp.Rational("60182"),
    "Lune": sp.Rational("27.321661")}
_PLANET_RE = r"\b(mercure|mercury|v[eé]nus|mars|jupiter|saturne|saturn|uranus|neptune|lune|moon)\b"
_PLANET_KEY = {"mercure": "Mercure", "mercury": "Mercure", "venus": "Vénus", "vénus": "Vénus", "mars": "Mars", "jupiter": "Jupiter",
               "saturne": "Saturne", "saturn": "Saturne", "uranus": "Uranus", "neptune": "Neptune", "lune": "Lune", "moon": "Lune"}
_ASTRO_DIST = {"pc": _PARSEC, "parsec": _PARSEC, "parsecs": _PARSEC, "kpc": 1000 * _PARSEC, "mpc": 10**6 * _PARSEC, "gpc": 10**9 * _PARSEC,
               "al": _LIGHT_YEAR, "ly": _LIGHT_YEAR, "année-lumière": _LIGHT_YEAR, "années-lumière": _LIGHT_YEAR, "annee-lumiere": _LIGHT_YEAR,
               "light-year": _LIGHT_YEAR, "light-years": _LIGHT_YEAR, "light year": _LIGHT_YEAR, "light years": _LIGHT_YEAR,
               "ua": _AU, "au": _AU, "km": sp.Integer(1000)}
_ASTRO_DIST_RE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?(?:\s*[eE]\s*-?\d+)?)\s*(kpc|mpc|gpc|pc|parsecs?|ann[eé]es?[- ]lumi[eè]re|al|ly|light[- ]years?|ua|au|km)\b(?!\s*/)",
                            re.I)


def _astro_distance(low):
    """The first distance with an astronomical unit, in metres, and as typed."""
    m = _ASTRO_DIST_RE.search(low)
    if not m:
        return None, None
    unit = m.group(2).lower().replace("é", "e").replace("è", "e").replace(" ", "-")
    unit = {"annee-lumiere": "al", "annees-lumiere": "al", "light-year": "ly", "light-years": "ly"}.get(unit, unit)
    return sp.Rational(m.group(1).replace(" ", "")) * _ASTRO_DIST[unit], re.sub(r"\s+", " ", m.group(0))


def _planet(low):
    m = re.search(_PLANET_RE, low)
    return _PLANET_KEY[m.group(1)] if m else None


def _planet_name(key):
    return {"Uranus": "Uranus", "Neptune": "Neptune"}.get(key) or _body_name(_BODIES[{"Vénus": "venus"}.get(key, key.lower())])


def _strip_primary(res):
    """Unitless results (magnitudes): no space left after the number."""
    for pod in res.pods:
        if pod.get("primary"):
            for it in pod["items"]:
                it["text"] = it["text"].rstrip()


def _planet_age(low, res):
    """« âge sur Mars 30 ans », "how old am I on Jupiter if I am 40": the age counted in orbits of that planet (sidereal periods)."""
    if not re.search(r"(?:\b[aâ]ge\b|\bold\b|\bj'ai\b|\bi\s+am\b|\bi'm\b|anniversaires?|birthdays?)", low):
        return False
    pm = re.search(r"\b(?:sur|on)\s+" + _PLANET_RE, low)
    am = re.search(r"(\d+(?:\.\d+)?)\s*(?:ans|an|years?(?:\s+old)?|yo)\b", low) or re.search(r"(?:i\s+am|j'ai|age|[aâ]ge)\s+(?:de\s+)?(\d+(?:\.\d+)?)\b", low)
    if not (pm and am):
        return False
    key = _PLANET_KEY[pm.group(1)]
    if key == "Lune":
        return False
    age = sp.Rational(am.group(1))
    if age <= 0 or age > 150:
        raise ParseError(T("Âge entre 0 et 150 ans."))
    _age_s = f"{float(age):g}"
    P = _ORBIT_DAYS[key] / _ORBIT_DAYS["Terre"]          # Earth years per orbit
    planet_age = age / P
    name = _planet_name(key)
    res.interpretation(rf"\text{{{name}}},\ {_age_s}\ \text{{{T('ans terrestres')}}}", f"{name}, {_age_s} {T('ans terrestres')}")
    res.add(T("Âge sur %(p)s", p=name), item(latex=rf"\frac{{{_age_s}}}{{{float(P):.6g}}} \approx {float(planet_age):.4g}\ \text{{{T('ans de %(p)s', p=name)}}}",
                                              text=f"{_age_s} / {float(P):.6g} ≈ {float(planet_age):.4g} {T('ans de %(p)s', p=name)}",
                                              caption=T("une année de %(p)s = %(d)s jours terrestres", p=name, d=f"{float(_ORBIT_DAYS[key]):g}")), primary=True)
    rows = []
    for other in ("Mercure", "Vénus", "Mars", "Jupiter", "Saturne", "Uranus", "Neptune"):
        a = age / (_ORBIT_DAYS[other] / _ORBIT_DAYS["Terre"])
        rows.append(item(latex=rf"\text{{{_planet_name(other)}}} : {float(a):.4g}", text=f"{_planet_name(other)}{colon()}{float(a):.4g}"))
    res.add(T("Sur les autres planètes"), rows)
    res.add(T("Remarque"), note(T("Âge compté en révolutions autour du Soleil (périodes sidérales) ; un jour de la planète est une autre durée.")))
    return True


# Eclipses 2026–2030 (dates in UT of greatest eclipse; NASA/Espenak canon). Type keys: total, annular, partial, penumbral.
_ECLIPSES_SOLAR = [((2026, 2, 17), "annular", "Antarctique", "Antarctica"),
                   ((2026, 8, 12), "total", "Groenland, Islande, Espagne", "Greenland, Iceland, Spain"),
                   ((2027, 2, 6), "annular", "Chili, Argentine, Atlantique, Afrique de l'Ouest", "Chile, Argentina, Atlantic, West Africa"),
                   ((2027, 8, 2), "total", "Espagne (sud), Afrique du Nord, Égypte, Arabie", "southern Spain, North Africa, Egypt, Arabia"),
                   ((2028, 1, 26), "annular", "Équateur, Pérou, Brésil, Espagne, Portugal", "Ecuador, Peru, Brazil, Spain, Portugal"),
                   ((2028, 7, 22), "total", "Australie, Nouvelle-Zélande", "Australia, New Zealand"),
                   ((2029, 1, 14), "partial", "Amérique du Nord", "North America"),
                   ((2029, 6, 12), "partial", "Arctique, Scandinavie, Amérique du Nord", "Arctic, Scandinavia, North America"),
                   ((2029, 7, 11), "partial", "sud de l'Amérique du Sud", "southern South America"),
                   ((2029, 12, 5), "partial", "sud de l'Amérique du Sud, Antarctique", "southern South America, Antarctica"),
                   ((2030, 6, 1), "annular", "Afrique du Nord, Grèce, Turquie, Russie, Japon", "North Africa, Greece, Turkey, Russia, Japan"),
                   ((2030, 11, 25), "total", "Afrique australe, Australie", "southern Africa, Australia")]
_ECLIPSES_LUNAR = [((2026, 3, 3), "total", "Asie de l'Est, Australie, Pacifique, Amériques", "East Asia, Australia, Pacific, Americas"),
                   ((2026, 8, 28), "partial", "Amériques, Europe, Afrique", "Americas, Europe, Africa"),
                   ((2027, 2, 20), "penumbral", "", ""), ((2027, 7, 18), "penumbral", "", ""), ((2027, 8, 17), "penumbral", "", ""),
                   ((2028, 1, 12), "partial", "", ""), ((2028, 7, 6), "partial", "", ""), ((2028, 12, 31), "total", "", ""),
                   ((2029, 6, 26), "total", "Amériques, Europe, Afrique", "Americas, Europe, Africa"),
                   ((2029, 12, 20), "total", "Amériques, Europe, Afrique, Asie", "Americas, Europe, Africa, Asia"),
                   ((2030, 6, 15), "partial", "", ""), ((2030, 12, 9), "penumbral", "", "")]


def _eclipse_type(kind, solar):
    return {("total", True): T("éclipse totale de Soleil"), ("annular", True): T("éclipse annulaire de Soleil"), ("partial", True): T("éclipse partielle de Soleil"),
            ("total", False): T("éclipse totale de Lune"), ("partial", False): T("éclipse partielle de Lune"), ("penumbral", False): T("éclipse pénombrale de Lune")}[(kind, solar)]


def _eclipses(low, res):
    if not re.search(r"[eé]clipses?", low) or not re.search(r"prochaines?|next|upcoming|[àa]\s+venir|quand|when|dates?|liste|list|calendrier|"
                                                          r"calendar|\b(?:19|20|21)\d\d\b", low):
        return False
    import datetime as _dt
    from .dates import _date_long
    solar = bool(re.search(r"solaires?|soleil|solar|sun", low))
    lunar = bool(re.search(r"lune|lunaires?|lunar|moon", low))
    year = re.search(r"\b(20\d\d)\b", low)
    today = _dt.date.today()
    events = ([(d, k, fr, en, True) for d, k, fr, en in _ECLIPSES_SOLAR] if solar or not lunar else []) + \
             ([(d, k, fr, en, False) for d, k, fr, en in _ECLIPSES_LUNAR] if lunar or not solar else [])
    events.sort()
    if year:
        y = int(year.group(1))
        if not 2026 <= y <= 2030:
            raise ParseError(T("Table des éclipses disponible de 2026 à 2030."))
        chosen = [e for e in events if e[0][0] == y]
        title = T("Éclipses en %(y)s", y=y)
    else:
        res.volatile = True          # « dans 54 jours », the next one: depends on today (a given year's table does not)
        chosen = [e for e in events if _dt.date(*e[0]) >= today]
        if not chosen:
            raise ParseError(T("Table des éclipses disponible de 2026 à 2030."))
        nxt = chosen[0]
        chosen = chosen[:6]
        title = None

    def line(e):
        d, k, fr_, en_, is_solar = e
        where = pick(fr_, en_)
        date_s = _date_long(_dt.date(*d))
        txt = f"{date_s} — {_eclipse_type(k, is_solar)}" + (f" ({where})" if where else "")
        return note(txt)

    res.interpretation(rf"\text{{{T('éclipses')}}}", T("éclipses"))
    if title is None:
        d, k, fr_, en_, is_solar = nxt
        days = (_dt.date(*d) - today).days
        extra = [note(T("Éclipse pénombrale : la Lune s'assombrit à peine, c'est difficile à voir à l'œil nu."))] if k == "penumbral" else []
        res.add(T("Prochaine éclipse"), [line(nxt), note(T("dans %(n)s jours", n=days))] + extra, primary=True)
        res.add(T("Suivantes"), [line(e) for e in chosen[1:]] or [note("—")])
    else:
        res.add(title, [line(e) for e in chosen] or [note(T("Aucune éclipse de ce type cette année-là."))], primary=True)
    res.add(T("Remarque"), note(T("Table des éclipses de 2026 à 2030 (dates en temps universel, canon de la NASA). La visibilité indiquée est la région principale : "
                                  "une éclipse de Lune se voit de toute la moitié de la Terre où il fait nuit.")))
    return True


def handle_astronomy(q, res):
    low = q.lower().replace("’", "'")
    if _planet_age(low, res) or _eclipses(low, res):
        return True
    if not re.search(r"g[eé]o(?:stationnaire|synchrone)|geo(?:stationary|synchronous)|parallaxe?|magnitude|schwarzschild|horizon\s+des\s+[eé]v[eé]nements|"
                     r"event\s+horizon|hubble|r[eé]cession|recession|d[eé]calage\s+(?:spectral\s+)?vers\s+le\s+rouge|redshift|luminosit|"
                     r"synodi|lumi[eè]re|light|gravit|pesanteur", low):
        return False
    # ---- geostationary orbit
    if re.search(r"g[eé]o(?:stationnaire|synchrone)|geo(?:stationary|synchronous)", low):
        GM = _G_NEWTON * _BODIES["terre"][1]
        r = sp.cbrt(GM * _SIDEREAL_DAY ** 2 / (4 * sp.pi ** 2))
        h = r - _EARTH_EQ_RADIUS
        res.interpretation(rf"\text{{{T('orbite géostationnaire')}}}", T("orbite géostationnaire"))
        _phys_pods(res, T("Altitude"), r"h = \sqrt[3]{\frac{G\,M\,T^2}{4\pi^2}} - R_{eq}", "h = ∛(G M T² / (4π²)) − R_eq",
                   r"h = \sqrt[3]{\frac{G\,M\,T^2}{4\pi^2}} - R_{eq}", sp.N(h / 1000, 15), r"\mathrm{km}", "km",
                   [_q(sp.N(r / 1000, 15), r"\mathrm{km}", "km", caption=T("rayon de l'orbite, depuis le centre de la Terre")),
                    _q(sp.N(2 * sp.pi * r / _SIDEREAL_DAY / 1000, 15), r"\mathrm{km/s}", "km/s", caption=T("vitesse orbitale")),
                    item(latex=r"T = 86\,164\ \mathrm{s} \approx 23\ \mathrm{h}\ 56\ \mathrm{min}\ 4\ \mathrm{s}", text="T = 86 164 s ≈ 23 h 56 min 4 s",
                         caption=T("période : un jour sidéral")),
                    note(T("Orbite circulaire dans le plan de l'équateur : le satellite reste à la verticale du même point (R_eq = 6378 km)."))])
        return True
    # ---- parallax
    if re.search(r"parallaxe?", low):
        m = re.search(r"(\d+(?:\.\d+)?)\s*(mas|milli[- ]?(?:arc[- ]?)?sec(?:ondes?)?(?:\s+d'arc)?|millisecondes?\s+d'arc|"
                      r"secondes?\s+d'arc|arc[- ]?sec(?:onds?)?|arcsec|″|\"|'')", low)
        if not m:
            m2 = re.search(r"parallaxe?\s*(?:de\s+|of\s+|=\s*|p\s*=\s*)?(\d+(?:\.\d+)?)", low)
            if not m2:
                if re.search(r"\d", low):
                    raise ParseError(T("Donnez la parallaxe en secondes d'arc, par ex. « parallaxe 0.1 seconde d'arc »."))
                return False
            p, praw = sp.Rational(m2.group(1)), m2.group(1) + "″"
        else:
            p = sp.Rational(m.group(1)) / (1000 if m.group(2).startswith("m") else 1)
            praw = m.group(0)
        if p <= 0:
            raise ParseError(T("La parallaxe doit être positive."))
        d = 1 / p
        res.interpretation(rf"\text{{{T('distance par la parallaxe')}}}\colon\; p = {_sci(p)[0]}''", f"{T('distance par la parallaxe')}{colon()}p = {_sci(p)[1]}″")
        _phys_pods(res, T("Distance"), r"d = \frac{1}{p}", "d = 1 / p", rf"d = \frac{{1}}{{{_sci(p)[0]}}}", d, r"\mathrm{pc}", "pc",
                   [_q(sp.N(d * _PARSEC / _LIGHT_YEAR, 15), r"\text{" + pick("al", "ly") + "}", pick("al", "ly"), caption=T("années-lumière")),
                    _q(sp.N(d * _PARSEC / 1000, 15), r"\mathrm{km}", "km"), _q(sp.N(d * _PARSEC / _AU, 15), r"\text{" + pick("ua", "au") + "}", pick("ua", "au")),
                    note(T("Parallaxe annuelle en secondes d'arc, distance en parsecs ; 1 pc ≈ 3.2616 années-lumière."))])
        return True
    # ---- absolute magnitude and distance modulus
    if re.search(r"magnitude|module\s+de\s+distance|distance\s+modulus", low):
        num = r"(-?\d+(?:\.\d+)?)"
        Ma = re.search(rf"magnitude\s+absolue\s*(?:de\s+|=\s*|:\s*)?{num}|absolute\s+magnitude\s*(?:of\s+|=\s*|:\s*)?{num}|\bM\s*=\s*{num}", q if re.search(r"\bM\s*=", q) else low)
        ma = re.search(rf"magnitude\s+apparente\s*(?:de\s+|=\s*|:\s*)?{num}|apparent\s+magnitude\s*(?:of\s+|=\s*|:\s*)?{num}|(?<!absolue\s)(?<!absolute\s)"
                       rf"magnitude\s*(?:de\s+|of\s+|=\s*|:\s*)?{num}|\bm\s*=\s*{num}", low if not re.search(r"\bM\s*=", q) else re.sub(r"\bM\s*=\s*-?[\d.]+", " ", q))
        dist, draw = _astro_distance(q)
        Mv = sp.Rational(next(g for g in Ma.groups() if g)) if Ma else None
        mv = sp.Rational(next(g for g in ma.groups() if g)) if ma else None
        if Ma and ma and Ma.start() == ma.start():
            mv = None
        dpc = dist / _PARSEC if dist is not None else None
        if mv is not None and dpc is not None and Mv is None:
            M_ = mv - 5 * sp.log(dpc / 10, 10)
            res.interpretation(rf"\text{{{T('magnitude absolue')}}}\colon\; m = {_sci(mv)[0]},\ d = \text{{{draw}}}", f"{T('magnitude absolue')}{colon()}m = {_sci(mv)[1]}, d = {draw}")
            _phys_pods(res, T("Magnitude absolue"), r"M = m - 5 \log_{10}\frac{d}{10\ \mathrm{pc}}", "M = m − 5 log₁₀(d / 10 pc)",
                       rf"M = {_sci(mv)[0]} - 5 \log_{{10}}\frac{{{_sci(dpc)[0]}}}{{10}}", M_ if M_.is_Rational else sp.N(M_, 15), "", "",
                       [_q(mv - M_ if M_.is_Rational else sp.N(mv - M_, 15), "", "", caption=T("module de distance m − M")),
                        _q(sp.N(10 ** (sp.Rational(2, 5) * (sp.Rational("4.83") - M_)), 15), r"L_\odot", "L☉", caption=T("luminosité visuelle (M☉ = 4.83)")),
                        note(T("Magnitude qu'aurait l'astre vu à 10 parsecs ; plus elle est petite, plus il est lumineux."))])
            _strip_primary(res)
            return True
        if Mv is not None and dpc is not None and mv is None:
            m_ = Mv + 5 * sp.log(dpc / 10, 10)
            res.interpretation(rf"\text{{{T('magnitude apparente')}}}\colon\; M = {_sci(Mv)[0]},\ d = \text{{{draw}}}", f"{T('magnitude apparente')}{colon()}M = {_sci(Mv)[1]}, d = {draw}")
            _phys_pods(res, T("Magnitude apparente"), r"m = M + 5 \log_{10}\frac{d}{10\ \mathrm{pc}}", "m = M + 5 log₁₀(d / 10 pc)",
                       rf"m = {_sci(Mv)[0]} + 5 \log_{{10}}\frac{{{_sci(dpc)[0]}}}{{10}}", m_ if m_.is_Rational else sp.N(m_, 15), "", "",
                       [_q(sp.N(m_ - Mv, 15), "", "", caption=T("module de distance m − M"))])
            _strip_primary(res)
            return True
        if Mv is not None and mv is not None:
            d = 10 ** ((mv - Mv + 5) / 5)
            res.interpretation(rf"\text{{{T('module de distance')}}}\colon\; m = {_sci(mv)[0]},\ M = {_sci(Mv)[0]}", f"{T('module de distance')}{colon()}m = {_sci(mv)[1]}, M = {_sci(Mv)[1]}")
            _phys_pods(res, T("Distance"), r"d = 10^{(m - M + 5)/5}\ \mathrm{pc}", "d = 10^((m − M + 5)/5) pc", r"d = 10^{(m - M + 5)/5}", sp.N(d, 15),
                       r"\mathrm{pc}", "pc", [_q(sp.N(d * _PARSEC / _LIGHT_YEAR, 15), r"\text{" + pick("al", "ly") + "}", pick("al", "ly"), caption=T("années-lumière"))])
            return True
        if re.search(r"absolue|absolute|apparente|apparent|module|modulus", low):
            raise ParseError(T("Donnez deux grandeurs parmi la magnitude apparente, la magnitude absolue et la distance, par ex. « magnitude absolue d'une étoile de magnitude 5 à 10 parsecs »."))
        return False
    # ---- Schwarzschild radius
    if re.search(r"schwarzschild|horizon\s+des\s+[eé]v[eé]nements|event\s+horizon", low):
        ms = re.search(r"(\d+(?:\.\d+)?(?:\s*[eE]\s*-?\d+)?)\s*(?:masses?\s+solaires?|solar\s+masse?s?|m☉|m_?sun|msol)", low)
        vals, raw = _pv(q)
        if ms:
            M, label = sp.Rational(ms.group(1).replace(" ", "")) * _BODIES["soleil"][1], re.sub(r"\s+", " ", ms.group(0))
        elif re.search(r"(?:une|a|one)\s+masse\s+solaire|(?:a|one)\s+solar\s+mass", low):
            M, label = _BODIES["soleil"][1], T("une masse solaire")
        elif _bodies(low):
            b = _bodies(low)[0]
            M, label = b[1], _body_name(b)
        elif "m" in vals:
            M, label = vals["m"][0], raw["m"][0]
        else:
            if re.search(r"\d", low):
                raise ParseError(T("Donnez la masse, par ex. « rayon de Schwarzschild d'une masse solaire » ou « de 10 masses solaires »."))
            M, label = _BODIES["soleil"][1], T("une masse solaire")
        Rs = 2 * _G_NEWTON * M / _C_LIGHT ** 2
        res.interpretation(rf"\text{{{T('rayon de Schwarzschild')} ({label})}}", f"{T('rayon de Schwarzschild')} ({label})")
        if Rs >= 1000:
            val, ut, uu = Rs / 1000, r"\mathrm{km}", "km"
        elif Rs >= 1:
            val, ut, uu = Rs, r"\mathrm{m}", "m"
        else:
            val, ut, uu = Rs * 1000, r"\mathrm{mm}", "mm"
        _phys_pods(res, T("Rayon de Schwarzschild"), r"R_s = \frac{2\,G\,M}{c^2}", "Rs = 2 G M / c²", r"R_s = \frac{2\,G\,M}{c^2}", sp.N(val, 15), ut, uu,
                   [_q(M, r"\mathrm{kg}", "kg", caption=T("masse M")), _q(sp.N(Rs, 15), r"\mathrm{m}", "m"),
                    _q(M / _BODIES["soleil"][1], r"M_\odot", "M☉"),
                    note(T("Rayon de l'horizon d'un trou noir de cette masse : environ 2.95 km par masse solaire."))])
        return True
    # ---- Hubble's law
    if re.search(r"hubble|vitesse\s+de\s+r[eé]cession|recession\s+(?:velocity|speed)", low) and not re.search(r"t[eé]lescope|telescope", low):
        mh = re.search(r"h_?0\s*=\s*(\d+(?:\.\d+)?)", low)
        H0 = sp.Rational(mh.group(1)) if mh else _H0_DEFAULT
        dist, draw = _astro_distance(re.sub(r"h_?0\s*=\s*\d+(?:\.\d+)?\s*(?:km\s*/\s*s\s*/\s*mpc)?", " ", q, flags=re.I))
        mv = re.search(r"(\d+(?:\.\d+)?)\s*km\s*/\s*s(?!\s*/)", re.sub(r"h_?0\s*=\s*\d+(?:\.\d+)?\s*(?:km\s*/\s*s\s*/\s*mpc)?", " ", low))
        hnote = note(T("H₀ = %(h)s km/s/Mpc ; les mesures donnent de 67.4 (Planck 2018) à 73 km/s/Mpc (céphéides, SH0ES).", h=_sci(H0)[1]))
        if dist is not None and mv is None:
            dM = dist / (10**6 * _PARSEC)
            v = H0 * dM
            res.interpretation(rf"\text{{{T('loi de Hubble')}}}\colon\; d = \text{{{draw}}},\ H_0 = {_sci(H0)[0]}\ \mathrm{{km/s/Mpc}}",
                               f"{T('loi de Hubble')}{colon()}d = {draw}, H₀ = {_sci(H0)[1]} km/s/Mpc")
            _phys_pods(res, T("Vitesse de récession"), r"v = H_0\, d", "v = H₀ d", rf"v = {_sci(H0)[0]} \times {_sci(dM)[0]}", v, r"\mathrm{km/s}", "km/s",
                       [_q(sp.N(v * 1000 / _C_LIGHT, 15), "", "", caption=T("décalage vers le rouge z ≈ v/c")), hnote,
                        _q(sp.N(977.79222 / H0, 15), r"\mathrm{Ga}" if pick("fr", "en") == "fr" else r"\mathrm{Gyr}", pick("Ga", "Gyr"),
                           caption=T("temps de Hubble 1/H₀"))])
            return True
        if mv is not None:
            v = sp.Rational(mv.group(1))
            dM = v / H0
            res.interpretation(rf"\text{{{T('loi de Hubble')}}}\colon\; v = {_sci(v)[0]}\ \mathrm{{km/s}}", f"{T('loi de Hubble')}{colon()}v = {_sci(v)[1]} km/s")
            _phys_pods(res, T("Distance"), r"d = \frac{v}{H_0}", "d = v / H₀", rf"d = \frac{{{_sci(v)[0]}}}{{{_sci(H0)[0]}}}", sp.N(dM, 15), r"\mathrm{Mpc}", "Mpc",
                       [_q(sp.N(dM * 10**6 * _PARSEC / _LIGHT_YEAR / 10**6, 15), r"\text{" + pick("millions d'al", "million ly") + "}", pick("millions d'al", "million ly")), hnote])
            return True
        if re.search(r"\d", low):
            return False
        res.interpretation(rf"\text{{{T('loi de Hubble')}}}", T("loi de Hubble"))
        res.add(T("Loi de Hubble-Lemaître"), [item(latex=r"v = H_0\, d", text="v = H₀ d"), hnote], primary=True)
        return True
    # ---- redshift
    if re.search(r"d[eé]calage\s+(?:spectral\s+)?vers\s+le\s+rouge|redshift|d[eé]calage\s+spectral", low):
        mz = re.search(r"\bz\s*=\s*(\d+(?:\.\d+)?)|(?:rouge|redshift|spectral)\s*(?:de\s+|of\s+)?(\d+(?:\.\d+)?)(?!\s*(?:nm|km))", low)
        wl = re.findall(r"(\d+(?:\.\d+)?)\s*nm", low)
        if mz:
            z = sp.Rational(mz.group(1) or mz.group(2))
        elif len(wl) >= 2:
            l0, l1 = sp.Rational(wl[0]), sp.Rational(wl[1])
            z = (l1 - l0) / l0
        else:
            if re.search(r"\d", low):
                raise ParseError(T("Donnez z, par ex. « décalage vers le rouge z = 0.1 »."))
            return False
        c_km = _C_LIGHT / 1000
        v1 = c_km * z
        s = (1 + z) ** 2
        v2 = c_km * (s - 1) / (s + 1)
        res.interpretation(rf"\text{{{T('décalage vers le rouge')}}}\colon\; z = {_sci(z)[0]}", f"{T('décalage vers le rouge')}{colon()}z = {_sci(z)[1]}")
        res.add(T("Formule"), [item(latex=r"v \approx c\,z", text="v ≈ c z", caption=T("faible vitesse")),
                               item(latex=r"v = c\,\frac{(1 + z)^2 - 1}{(1 + z)^2 + 1}", text="v = c ((1 + z)² − 1) / ((1 + z)² + 1)", caption=T("effet Doppler relativiste"))])
        res.add(T("Vitesse"), [_q(sp.N(v1, 15), r"\mathrm{km/s}", "km/s", caption=T("non relativiste : v = c z")),
                               _q(sp.N(v2, 15), r"\mathrm{km/s}", "km/s", caption=T("relativiste"))], primary=True)
        res.add(T("Autres valeurs"), [_q(sp.N(v2 / c_km, 15), "c", "c", caption=T("vitesse relativiste en fraction de c")),
                                      _q(sp.N(v1 / _H0_DEFAULT, 15), r"\mathrm{Mpc}", "Mpc", caption=T("distance de Hubble c z / H₀ (H₀ = 70 km/s/Mpc, z petit)")),
                                      note(T("Pour les galaxies lointaines, le décalage vient de l'expansion de l'Univers : il faut alors un modèle cosmologique."))])
        return True
    # ---- luminosity of a star (Stefan-Boltzmann)
    if re.search(r"luminosit[eé]|luminosity", low) and re.search(r"\d\s*k\b|kelvin|temp[eé]rature", low):
        mr = re.search(r"(\d+(?:\.\d+)?)\s*(?:rayons?\s+solaires?|solar\s+radi(?:i|us|uses)|r☉|r_?sun)", low)
        mt = re.search(r"(\d+(?:\.\d+)?)\s*(?:k\b|kelvins?)", low)
        if not mt:
            raise ParseError(T("Donnez la température de surface en kelvins."))
        Tk = sp.Rational(mt.group(1))
        if mr:
            R = sp.Rational(mr.group(1)) * _BODIES["soleil"][2]
            rshown = pick(f"{mr.group(1)} R☉", f"{mr.group(1)} R☉")
        else:
            vals, raw = _pv(re.sub(r"\d+(?:\.\d+)?\s*(?:k\b|kelvins?)", " ", q, flags=re.I))
            if "l" not in vals:
                raise ParseError(T("Donnez le rayon de l'étoile, par ex. « rayon 2 rayons solaires »."))
            R, rshown = vals["l"][0], raw["l"][0]
        L = 4 * sp.pi * R ** 2 * _STEFAN * Tk ** 4
        ratio = (R / _BODIES["soleil"][2]) ** 2 * (Tk / _SUN_T) ** 4
        res.interpretation(rf"\text{{{T("luminosité d'une étoile")}}}\colon\; R = \text{{{rshown}}},\ T = {_sci(Tk)[0]}\ \mathrm{{K}}",
                           f"{T("luminosité d'une étoile")}{colon()}R = {rshown}, T = {_sci(Tk)[1]} K")
        res.add(T("Formule"), [item(latex=r"L = 4\pi R^2 \sigma T^4", text="L = 4π R² σ T⁴", caption=T("loi de Stefan-Boltzmann")),
                               item(latex=r"\frac{L}{L_\odot} = \left(\frac{R}{R_\odot}\right)^2 \left(\frac{T}{T_\odot}\right)^4", text="L/L☉ = (R/R☉)² (T/T☉)⁴")])
        rs = R / _BODIES["soleil"][2]
        res.add(T("Luminosité"), [item(latex=rf"\frac{{L}}{{L_\odot}} = {_sci(rs)[0]}^2 \times \left(\frac{{{_sci(Tk)[0]}}}{{{_SUN_T}}}\right)^4 \approx {_sci(sp.N(ratio, 15))[0]}",
                                       text=f"L/L☉ = {_sci(rs)[1]}² × ({_sci(Tk)[1]}/{_SUN_T})⁴ ≈ {_sci(sp.N(ratio, 15))[1]}"),
                                  _q(sp.N(L, 15), r"\mathrm{W}", "W")], primary=True)
        res.add(T("Autres valeurs"), [_q(sp.N(sp.Rational("2.897771955e-3") / Tk * 10**9, 15), r"\mathrm{nm}", "nm", caption=T("pic d'émission (loi de Wien)")),
                                      _q(sp.N(sp.Rational("4.74") - sp.Rational(5, 2) * sp.log(ratio, 10), 15), "", "", caption=T("magnitude absolue bolométrique")),
                                      note(T("Soleil : R☉ = 696 000 km, T☉ = 5772 K, L☉ = 3.828 × 10^26 W."))])
        return True
    # ---- synodic period
    if re.search(r"p[eé]riode\s+synodique|synodic\s+period|r[eé]volution\s+synodique", low):
        key = _planet(low)
        if key is None:
            if re.search(r"\d", low):
                raise ParseError(T("Précisez la planète, par ex. « période synodique de Mars »."))
            return False
        Te, Tp = _ORBIT_DAYS["Terre"], _ORBIT_DAYS[key]
        name = _planet_name(key)
        if key == "Lune":
            S = 1 / (1 / Tp - 1 / Te)
            ftex, ftxt = r"\frac{1}{S} = \frac{1}{T_{\mathrm{sid}}} - \frac{1}{T_\oplus}", "1/S = 1/T_sid − 1/T⊕"
        elif Tp < Te:
            S = 1 / (1 / Tp - 1 / Te)
            ftex, ftxt = r"\frac{1}{S} = \frac{1}{T} - \frac{1}{T_\oplus}", "1/S = 1/T − 1/T⊕"
        else:
            S = 1 / (1 / Te - 1 / Tp)
            ftex, ftxt = r"\frac{1}{S} = \frac{1}{T_\oplus} - \frac{1}{T}", "1/S = 1/T⊕ − 1/T"
        res.interpretation(rf"\text{{{T('période synodique')} ({name})}}", f"{T('période synodique')} ({name})")
        _phys_pods(res, T("Période synodique"), ftex, ftxt, ftex.replace("T_\\oplus", _sci(Te)[0]).replace("T_{\\mathrm{sid}}", _sci(Tp)[0]).replace("{T}", "{" + _sci(Tp)[0] + "}"),
                   sp.N(S, 15), r"\text{" + T("jours") + "}", T("jours"),
                   [_q(sp.N(S / sp.Rational("365.25"), 15), r"\text{" + T("ans") + "}", T("ans")),
                    _q(Tp, r"\text{" + T("jours") + "}", T("jours"), caption=T("période sidérale de %(n)s", n=name)),
                    note(T("Intervalle entre deux configurations identiques vues de la Terre (deux oppositions, deux nouvelles lunes…)."))])
        return True
    # ---- light travel time
    if re.search(r"(?:secondes?|minutes?|heures?)[- ]lumi[eè]re|light[- ](?:seconds?|minutes?|hours?)|temps[- ]lumi[eè]re|light[- ]travel\s+time|"
                 r"temps\s+(?:mis\s+par\s+la|de\s+trajet\s+de\s+la|de\s+parcours\s+de\s+la)\s+lumi[eè]re|how\s+long\s+(?:does\s+)?light", low):
        bodies = _bodies(low)
        vals, raw = _pv(q)
        if len(bodies) >= 2 and frozenset({bodies[0][0], bodies[1][0]}) in _BODY_DISTANCES:
            d = _BODY_DISTANCES[frozenset({bodies[0][0], bodies[1][0]})]
            label = f"{_body_name(bodies[0])} – {_body_name(bodies[1])}"
        elif len(bodies) == 1 and bodies[0][0] in ("Lune", "Soleil"):
            d = _BODY_DISTANCES[frozenset({"Terre", bodies[0][0]})]
            label = f"{_body_name(_BODIES['terre'])} – {_body_name(bodies[0])}"
        elif "l" in vals:
            d, label = vals["l"][0], raw["l"][0]
        else:
            return False                 # « 1 seconde-lumière en km »: a unit conversion
        t = d / _C_LIGHT
        res.interpretation(rf"\text{{{T('temps de parcours de la lumière')} ({label})}}", f"{T('temps de parcours de la lumière')} ({label})")
        extra = [_q(d / 1000, r"\mathrm{km}", "km", caption=T("distance moyenne"))]
        if t >= 120:
            extra.insert(0, _q(sp.N(t / 60, 15), r"\mathrm{min}", "min"))
        _phys_pods(res, T("Temps de parcours"), r"t = \frac{d}{c}", "t = d / c", rf"t = \frac{{{_sci(d)[0]}}}{{299\,792\,458}}", sp.N(t, 15), r"\mathrm{s}", "s",
                   extra + [note(T("c = 299 792 458 m/s : une seconde-lumière vaut environ 300 000 km."))])
        return True
    # ---- surface gravity
    if re.search(r"gravit[eé]\s+(?:[àa]\s+la\s+surface|de\s+surface|superficielle|sur)|surface\s+gravity|gravity\s+(?:on|of|at)|pesanteur\s+(?:sur|[àa]\s+la\s+surface|de)|"
                 r"gravitational\s+acceleration\s+(?:on|of|at)|acc[eé]l[eé]ration\s+de\s+la\s+pesanteur\s+(?:sur|de)", low):
        bodies = _bodies(low)
        if not bodies:
            return False
        b = bodies[0]
        g = _G_NEWTON * b[1] / b[2] ** 2
        g_earth = _G_NEWTON * _BODIES["terre"][1] / _BODIES["terre"][2] ** 2
        res.interpretation(rf"\text{{{T('gravité de surface')} ({_body_name(b)})}}", f"{T('gravité de surface')} ({_body_name(b)})")
        extra = [_q(sp.N(g / g_earth, 15), r"g_\oplus", "g⊕", caption=T("rapport à la Terre")),
                 _q(b[1], r"\mathrm{kg}", "kg", caption=T("masse M")), _q(b[2] / 1000, r"\mathrm{km}", "km", caption=T("rayon moyen R"))]
        ref = _GRAVITY.get(b[0].lower().replace("é", "e"))
        if ref is not None:
            extra.append(note(T("Valeur usuelle : %(g)s m/s² (rayon équatorial, rotation comprise).", g=_sci(ref)[1])))
        _phys_pods(res, T("Gravité de surface"), r"g = \frac{G\,M}{R^2}", "g = G M / R²", r"g = \frac{G\,M}{R^2}", sp.N(g, 15), r"\mathrm{m/s^2}", "m/s²", extra)
        return True
    return False
