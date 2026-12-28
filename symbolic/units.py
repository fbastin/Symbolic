"""Unit conversions and physical constants (built on sympy.physics.units)."""

from __future__ import annotations

import re

import sympy
import sympy.physics.units as u
from sympy import Rational
from sympy.physics.units import Quantity, convert_to

from .i18n import T, get_lang
from .parsing import ParseError, parse_math, strip_accents


# SymPy's nautical mile is 6076 ft (1851.9648 m); the international one is exactly 1852 m.
NAUTICAL_MILE = Quantity("nautical_mile", abbrev="nmi")
NAUTICAL_MILE.set_global_relative_scale_factor(1852, u.meter)
_KNOT = NAUTICAL_MILE / u.hour
# SymPy's astronomical unit is the old 149 597 870 691 m; IAU 2012 fixed it at exactly 149 597 870 700 m.
ASTRONOMICAL_UNIT = Quantity("astronomical_unit", abbrev="au")
ASTRONOMICAL_UNIT.set_global_relative_scale_factor(149597870700, u.meter)
# SymPy makes the torr an alias of the mmHg (133.322387 Pa); 1 Torr = 101325/760 Pa ≈ 133.322368 Pa.
TORR = Quantity("torr", abbrev="Torr")
TORR.set_global_relative_scale_factor(Rational(101325, 760), u.pascal)
_GAL_US, _GAL_UK = Rational("3.785411784") * u.liter, Rational("4.54609") * u.liter

# A few common units missing from SymPy, expressed through existing ones.
_EXTRA = {
    "nautical_mile": NAUTICAL_MILE, "nautical_miles": NAUTICAL_MILE, "nmi": NAUTICAL_MILE, "mile_marin": NAUTICAL_MILE,
    "astronomical_unit": ASTRONOMICAL_UNIT, "astronomical_units": ASTRONOMICAL_UNIT, "au": ASTRONOMICAL_UNIT, "ua": ASTRONOMICAL_UNIT,
    "torr": TORR, "Torr": TORR, "kB": 1000 * u.byte, "ko": 1000 * u.byte, "bytes": u.byte,
    "ounces": u.pound / 16, "once": u.pound / 16, "onces": u.pound / 16, "stone": 14 * u.pound, "stones": 14 * u.pound,
    "kph": u.kilometer / u.hour, "po": u.inch,
    "gallon_uk": _GAL_UK, "pint": _GAL_US / 8, "pints": _GAL_US / 8, "pint_uk": _GAL_UK / 8, "pinte": _GAL_UK / 8,
    "pintes": _GAL_UK / 8, "quart": _GAL_US / 4, "quarts": _GAL_US / 4,
    "Kio": 2**10 * u.byte, "Mio": 2**20 * u.byte, "Gio": 2**30 * u.byte, "Tio": 2**40 * u.byte,
    "KiB": 2**10 * u.byte, "MiB": 2**20 * u.byte, "GiB": 2**30 * u.byte, "TiB": 2**40 * u.byte,
    "kbit": 1000 * u.bit, "Mbit": 10**6 * u.bit, "Gbit": 10**9 * u.bit, "Tbit": 10**12 * u.bit,
    "kbps": 1000 * u.bit / u.second, "Mbps": 10**6 * u.bit / u.second, "Gbps": 10**9 * u.bit / u.second,
    "BTU": Rational("1055.05585262") * u.joule, "btu": Rational("1055.05585262") * u.joule,
    "kgf": Rational("9.80665") * u.newton, "mAh": Rational("3.6") * u.coulomb, "Ah": 3600 * u.coulomb,
    "siecle": 100 * u.year, "siecles": 100 * u.year, "century": 100 * u.year, "centuries": 100 * u.year,
    "decennie": 10 * u.year, "decennies": 10 * u.year, "decade": 10 * u.year, "decades": 10 * u.year,
    "millenaire": 1000 * u.year, "millenaires": 1000 * u.year, "millennium": 1000 * u.year,
    "fortnight": 14 * u.day, "fortnights": 14 * u.day, "quinzaine": 14 * u.day,
    "lieue": 4 * u.km, "lieues": 4 * u.km,
    "ounce": u.pound / 16,
    "oz": u.pound / 16,
    "lb": u.pound, "lbs": u.pound,
    "mph": u.mile / u.hour,
    "kmh": u.kilometer / u.hour,
    "knot": _KNOT, "knots": _KNOT, "kn": _KNOT,
    "acre": Rational("4046.8564224") * u.meter**2, "acres": Rational("4046.8564224") * u.meter**2,
    "gallon": Rational("3.785411784") * u.liter, "gallons": Rational("3.785411784") * u.liter,
    "gal": Rational("3.785411784") * u.liter,
    "cal": Rational("4.184") * u.joule, "calorie": Rational("4.184") * u.joule,
    "calories": Rational("4.184") * u.joule,
    "kcal": Rational(4184) * u.joule,
    "Wh": u.watt * u.hour, "kWh": 1000 * u.watt * u.hour, "kwh": 1000 * u.watt * u.hour,
    "MWh": 10**6 * u.watt * u.hour,
    "kW": 1000 * u.watt, "MW": 10**6 * u.watt, "kw": 1000 * u.watt,
    "hp": Rational("745.69987158227022") * u.watt, "ch": Rational("735.49875") * u.watt,
    "pc": Rational("30856775814913673") * u.meter, "parsec": Rational("30856775814913673") * u.meter,
    "min": u.minute, "sec": u.second, "hr": u.hour, "yr": u.year, "wk": 7 * u.day,
    "week": 7 * u.day, "weeks": 7 * u.day,
    "kJ": 1000 * u.joule, "MJ": 10**6 * u.joule, "kN": 1000 * u.newton,
    "MPa": 10**6 * u.pascal, "GPa": 10**9 * u.pascal, "hPa": 100 * u.pascal, "mbar": u.bar / 1000,
    "GHz": 10**9 * u.hertz, "MHz": 10**6 * u.hertz, "kHz": 1000 * u.hertz,
    "mA": u.ampere / 1000, "kV": 1000 * u.volt, "mV": u.volt / 1000,
    "Ko": 1000 * u.byte, "Mo": 10**6 * u.byte, "Go": 10**9 * u.byte, "To": 10**12 * u.byte,
    "KB": 1000 * u.byte, "MB": 10**6 * u.byte, "GB": 10**9 * u.byte, "TB": 10**12 * u.byte,
    "km2": u.km**2, "m2": u.m**2, "cm2": u.cm**2, "m3": u.m**3, "cm3": u.cm**3,
    # French names (accents are stripped before lookup)
    "metre": u.meter, "metres": u.meter, "kilometre": u.km, "kilometres": u.km,
    "centimetre": u.cm, "centimetres": u.cm, "millimetre": u.mm, "millimetres": u.mm,
    "seconde": u.second, "secondes": u.second, "heure": u.hour, "heures": u.hour,
    "jour": u.day, "jours": u.day, "semaine": 7 * u.day, "semaines": 7 * u.day,
    "an": u.year, "ans": u.year, "annee": u.year, "annees": u.year,
    "litre": u.liter, "litres": u.liter, "pied": u.foot, "pieds": u.foot,
    "pouce": u.inch, "pouces": u.inch, "livre": u.pound, "livres": u.pound,
    "gramme": u.gram, "grammes": u.gram, "kilogramme": u.kg, "kilogrammes": u.kg,
    "tonnes": u.tonne, "noeud": _KNOT, "noeuds": _KNOT,
    "octet": u.byte, "octets": u.byte, "o": u.byte, "B": u.byte,
    "annee_lumiere": u.lightyear, "al": u.lightyear,
    # kitchen measures: French spoons are metric, the others are US customary
    "cuillere_soupe": 15 * u.milliliter, "cuillere_cafe": 5 * u.milliliter,
    "tbsp": Rational("14.78676478125") * u.milliliter, "tablespoon": Rational("14.78676478125") * u.milliliter,
    "tablespoons": Rational("14.78676478125") * u.milliliter, "tsp": Rational("4.92892159375") * u.milliliter,
    "teaspoon": Rational("4.92892159375") * u.milliliter, "teaspoons": Rational("4.92892159375") * u.milliliter,
    "cup": Rational("236.5882365") * u.milliliter, "cups": Rational("236.5882365") * u.milliliter,
    "tasse": 250 * u.milliliter, "tasses": 250 * u.milliliter,
    "floz": Rational("29.5735295625") * u.milliliter,
    # ton = US short ton; tonne = metric
    "ton": 2000 * u.pound, "tons": 2000 * u.pound, "long_ton": 2240 * u.pound,
}

UNIT_NAMES: dict = {n: o for n, o in vars(u).items() if isinstance(o, Quantity)}
UNIT_NAMES.update(_EXTRA)
# Constants: phrase -> (French name, quantity, symbol)
CONSTANTS = [
    (r"speed of light|vitesse de la lumi[eè]re|celerite de la lumiere|c[eé]l[eé]rit[eé] de la lumi[eè]re",
     lambda: T("Vitesse de la lumière dans le vide"), u.speed_of_light, "c", u.meter / u.second),
    (r"gravitational constant|constante (?:gravitationnelle|de gravitation|universelle de gravitation)",
     lambda: T("Constante gravitationnelle"), u.gravitational_constant, "G", u.newton * u.meter**2 / u.kg**2),
    (r"planck(?:'?s)? constant|constante de planck", lambda: T("Constante de Planck"), u.planck, "h", u.joule * u.second),
    (r"reduced planck constant|h ?bar|constante de planck r[eé]duite", lambda: T("Constante de Planck réduite"),
     u.hbar, "\\hbar", u.joule * u.second),
    (r"boltzmann(?:'?s)? constant|constante de boltzmann", lambda: T("Constante de Boltzmann"),
     u.boltzmann_constant, "k_B", u.joule / u.kelvin),
    (r"avogadro(?:'?s)? (?:number|constant)|(?:nombre|constante) d'avogadro", lambda: T("Constante d'Avogadro"),
     u.avogadro_constant, "N_A", 1 / u.mol),
    (r"elementary charge|charge [eé]l[eé]mentaire|charge (?:de l'|d'un |du )?[eé]lectron|(?:the )?charge of (?:the |an )?electron|"
     r"electron charge", lambda: T("Charge élémentaire"), u.elementary_charge, "e", u.coulomb),
    (r"masse volumique de l'eau|density of (?:pure )?water|water density|densit[eé] de l'eau",
     lambda: T("Masse volumique de l'eau (à 4 °C)"), Rational(1000) * u.kg / u.meter**3, "\\rho", u.kg / u.meter**3),
    (r"(?:acc[eé]l[eé]ration de la )?pesanteur (?:sur la|de la) lune|gravit[eé] (?:sur la|de la) lune|gravity on the moon|"
     r"(?:lunar|moon) gravity|g lunaire", lambda: T("Pesanteur à la surface de la Lune"), Rational("1.62") * u.meter / u.second**2,
     "g_L", u.meter / u.second**2),
    (r"(?:acc[eé]l[eé]ration de la )?pesanteur sur mars|gravit[eé] sur mars|gravity on mars|mars gravity",
     lambda: T("Pesanteur à la surface de Mars"), Rational("3.71") * u.meter / u.second**2, "g_M", u.meter / u.second**2),
    (r"electron mass|mass of (?:the |an )?electron|masse (?:de l'|d'un |du )?[eé]lectron", lambda: T("Masse de l'électron"),
     u.electron_rest_mass, "m_e", u.kg),
    (r"proton mass|mass of (?:the |a )?proton|masse (?:du |d'un )?proton", lambda: T("Masse du proton"),
     Rational("1.67262192369e-27") * u.kg, "m_p", u.kg),
    (r"neutron mass|mass of (?:the |a )?neutron|masse (?:du |d'un )?neutron", lambda: T("Masse du neutron"),
     Rational("1.67492749804e-27") * u.kg, "m_n", u.kg),
    (r"atomic mass unit|unified atomic mass unit|dalton|unit[eé] de masse atomique(?: unifi[eé]e)?",
     lambda: T("Unité de masse atomique"), u.atomic_mass_constant, "u", u.kg),
    (r"bohr radius|rayon de bohr", lambda: T("Rayon de Bohr"), Rational("5.29177210903e-11") * u.meter, "a_0", u.meter),
    (r"rydberg(?:'?s)? constant|constante de rydberg", lambda: T("Constante de Rydberg"),
     Rational("10973731.568160") / u.meter, "R_\\infty", 1 / u.meter),
    (r"coulomb(?:'?s)? constant|constante de coulomb", lambda: T("Constante de Coulomb"), u.coulomb_constant, "k_e",
     u.newton * u.meter**2 / u.coulomb**2),
    (r"(?:mass of (?:the )?earth|earth(?:'s)? mass|masse de la terre)", lambda: T("Masse de la Terre"),
     Rational("5.9722e24") * u.kg, "M_\\oplus", u.kg),
    (r"(?:(?:mean )?radius of (?:the )?earth|earth(?:'s)? radius|rayon (?:moyen )?de la terre)", lambda: T("Rayon moyen de la Terre"),
     Rational("6.371e6") * u.meter, "R_\\oplus", u.meter),
    (r"(?:mass of (?:the )?sun|sun(?:'s)? mass|solar mass|masse du soleil|masse solaire)", lambda: T("Masse du Soleil"),
     Rational("1.98847e30") * u.kg, "M_\\odot", u.kg),
    (r"(?:mass of (?:the )?moon|moon(?:'s)? mass|masse de la lune)", lambda: T("Masse de la Lune"),
     Rational("7.342e22") * u.kg, "M_L", u.kg),
    (r"(?:molar )?gas constant|constante (?:universelle )?des gaz(?: parfaits)?", lambda: T("Constante des gaz parfaits"),
     u.molar_gas_constant, "R", u.joule / (u.mol * u.kelvin)),
    (r"vacuum permittivity|electric constant|permittivit[eé] du vide", lambda: T("Permittivité du vide"),
     u.vacuum_permittivity, "\\varepsilon_0", u.farad / u.meter),
    (r"vacuum permeability|magnetic constant|perm[eé]abilit[eé] du vide", lambda: T("Perméabilité du vide"),
     u.vacuum_permeability, "\\mu_0", u.henry / u.meter),
    (r"stefan[- ]boltzmann(?: constant)?|constante de stefan(?:-boltzmann)?", lambda: T("Constante de Stefan-Boltzmann"),
     u.stefan_boltzmann_constant, "\\sigma", u.watt / (u.meter**2 * u.kelvin**4)),
    (r"standard gravity|gravity|acceleration due to gravity|pesanteur|acc[eé]l[eé]ration de la pesanteur|g terrestre",
     lambda: T("Accélération normale de la pesanteur"), u.acceleration_due_to_gravity, "g_0", u.meter / u.second**2),
    (r"faraday(?:'?s)? constant|constante de faraday", lambda: T("Constante de Faraday"), u.faraday_constant, "F",
     u.coulomb / u.mol),
    (r"astronomical unit|unit[eé] astronomique", lambda: T("Unité astronomique"), ASTRONOMICAL_UNIT, "\\text{au}", u.meter),
    (r"light ?year|ann[eé]e[- ]lumi[eè]re", lambda: T("Année-lumière"), u.lightyear, "\\text{ly}", u.meter),
    (r"(?:mean )?(?:earth[- ]moon distance|distance (?:from (?:the )?earth to (?:the )?moon|between (?:the )?earth and (?:the )?moon)|"
     r"distance (?:moyenne )?(?:terre[- ]lune|(?:de|entre) la terre (?:à|a|et) la lune))",
     lambda: T("Distance moyenne Terre-Lune"), Rational(384400000) * u.meter, "d_{TL}", u.km),
    (r"(?:mean )?(?:earth[- ]sun distance|distance (?:from (?:the )?earth to (?:the )?sun|between (?:the )?earth and (?:the )?sun)|"
     r"distance (?:moyenne )?(?:terre[- ]soleil|(?:de|entre) la terre (?:à|a|et)(?: le| au)? soleil))",
     lambda: T("Distance moyenne Terre-Soleil (unité astronomique)"), ASTRONOMICAL_UNIT, "\\text{au}", u.km),
    (r"speed of sound(?: in air)?|vitesse du son(?: dans l'air)?|c[eé]l[eé]rit[eé] du son",
     lambda: T("Vitesse du son dans l'air sec à 20 °C"), Rational("343.2") * u.meter / u.second, "c_s", u.meter / u.second),
]


def find_constant(query: str):
    q = query.strip().lower().rstrip("?").strip()
    q = re.sub(r"^(?:what is |what's |quelle est |la |le |l')", "", q).strip()
    for pattern, name, quantity, symbol, si in CONSTANTS:
        if re.fullmatch(pattern, q):
            return name(), quantity, symbol, si
    return None


# ---------------------------------------------------------------- conversions

_CONV = re.compile(r"^(?:convert(?:ir)?\s+)?(.+?)\s+(?:to|in|into|en|vers|->|→|=\s*\?)\s+(.+?)$", re.I)
_TEMP_UNIT = r"(°\s*[cfk]|degr[eé]s?\s+(?:celsius|fahrenheit)|degrees?\s+(?:celsius|fahrenheit)|celsius|fahrenheit|kelvins?|[cfk])"
_TEMP_SRC = r"(°\s*[cfk]|°|degr[eé]s?\s+(?:celsius|fahrenheit)|degrees?\s+(?:celsius|fahrenheit)|celsius|fahrenheit|kelvins?|[cfk]|degr[eé]s?|degrees?)"
_NUM = r"(-?\d+(?:[.,]\d+)?)"
_TO = r"\s+(?:to|in|into|en|vers|->|→)\s+"
_TEMP = re.compile(rf"^(?:convert(?:ir)?\s+)?{_NUM}\s*{_TEMP_SRC}{_TO}{_TEMP_UNIT}$", re.I)
# « °F en °C 72 »: the amount written last; « combien de °C dans 72 °F », "how many °F in 20 °C"
_TEMP_LAST = re.compile(rf"^(?:convert(?:ir)?\s+)?{_TEMP_UNIT}{_TO}{_TEMP_UNIT}\s+{_NUM}$", re.I)
_TEMP_HOW = re.compile(rf"^(?:combien\s+(?:de\s+|d['’]\s*)|how\s+many\s+){_TEMP_UNIT}\s+(?:dans|en|in|pour|for)\s+{_NUM}\s*{_TEMP_SRC}\s*\??$", re.I)
# a temperature difference: no 32 °F or 273.15 K offset (« écart de 10 °C en °F » = 18 °F)
_TEMP_DELTA = re.compile(
    rf"^(?:(?:une?|an?|the|l['’])\s*)?(?:[ée]cart|diff[ée]rence|variation|hausse|baisse|augmentation|diminution|change|increase|rise|drop)"
    rf"\s+(?:de\s+|d['’]\s*|of\s+)?{_NUM}\s*{_TEMP_SRC}{_TO}{_TEMP_UNIT}$|"
    rf"^(?:(?:une?|an?)\s+)?{_NUM}\s*{_TEMP_SRC}\s+(?:difference|change|increase|rise|drop|d['’][ée]cart){_TO}{_TEMP_UNIT}$", re.I)


def _temp_kind(s: str) -> str:
    s = strip_accents(s.lower()).replace("°", "").replace("degrees", "").replace("degree", "")
    s = s.replace("degres", "").replace("degre", "").strip()
    return {"": "C", "c": "C", "celsius": "C", "f": "F", "fahrenheit": "F", "k": "K", "kelvin": "K", "kelvins": "K"}[s]


def temperature_difference(query: str):
    """« écart de 10 °C en °F » -> (10, 'C', 'F', {'C': 10, 'F': 18, 'K': 10}), or None."""
    m = _TEMP_DELTA.match(query.strip())
    if not m:
        return None
    g = [x for x in m.groups() if x is not None]
    value, src, dst = Rational(g[0].replace(",", ".")), _temp_kind(g[1]), _temp_kind(g[2])
    if src == dst:
        return None
    in_c = value * (Rational(5, 9) if src == "F" else 1)
    return value, src, dst, {"C": in_c, "K": in_c, "F": in_c * Rational(9, 5)}


def convert_temperature(query: str):
    q = query.strip()
    m = _TEMP.match(q)
    if m:
        value, src, dst = m.group(1), m.group(2), m.group(3)
    elif (m := _TEMP_LAST.match(q)):
        value, src, dst = m.group(3), m.group(1), m.group(2)
    elif (m := _TEMP_HOW.match(q)):
        value, src, dst = m.group(2), m.group(3), m.group(1)
    else:
        return None
    value = Rational(value.replace(",", "."))
    src, dst = _temp_kind(src), _temp_kind(dst)
    if src == dst:
        return None
    to_k = {"C": lambda v: v + Rational("273.15"), "F": lambda v: (v - 32) * Rational(5, 9) + Rational("273.15"),
            "K": lambda v: v}
    from_k = {"C": lambda k: k - Rational("273.15"), "F": lambda k: (k - Rational("273.15")) * Rational(9, 5) + 32,
              "K": lambda k: k}
    kelvin = to_k[src](value)
    results = {kind: from_k[kind](kelvin) for kind in "CFK"}
    return value, src, dst, results


def _unit_local() -> dict:
    return dict(UNIT_NAMES)


def _has_units(expr) -> bool:
    return bool(expr.atoms(Quantity))


def parse_quantity(text: str):
    text = strip_accents(text.strip())
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)          # 3,5 km -> 3.5 km
    text = re.sub(r"\bannees?[- ]lumiere\b|\blight[- ]years?\b", "lightyear", text, flags=re.I)
    for pat, name in ((r"\bcuill?[eè]res?\s+(?:a|à)\s+soupe\b", "cuillere_soupe"), (r"\bcuill?[eè]res?\s+(?:a|à)\s+caf[eé]\b", "cuillere_cafe"),
                      (r"\bmetric\s+tons?\b|\btonnes?\s+metriques?\b", "tonne"), (r"\blong\s+tons?\b", "long_ton"),
                      (r"\bshort\s+tons?\b", "ton"), (r"\bfl(?:uid)?\.?\s*(?:oz|ounces?)\b", "floz"),
                      (r"\bmilles?\s+marins?\b|\bmiles?\s+marins?\b|\bmill?es?\s+nautiques?\b|\bnautical\s+miles?\b", "mile_marin"),
                      (r"\b(?:imperial|uk|british)\s+gallons?\b|\bgallons?\s+(?:imperiale?s?|uk)\b", "gallon_uk"),
                      (r"\bus\s+gallons?\b|\bgallons?\s+(?:us|americains?)\b", "gallon"),
                      (r"\b(?:imperial|uk|british)\s+pints?\b|\bpintes?\s+(?:imperiales?|anglaises?|uk)\b", "pint_uk"),
                      (r"\bus\s+pints?\b", "pint"), (r"\bastronomical\s+units?\b|\bunit[eé]s?\s+astronomiques?\b", "au"), (r"\bcheva(?:l|ux)[- ]vapeurs?\b", "ch")):
        text = re.sub(pat, name, text, flags=re.I)
    expr = parse_math(text, local=_unit_local(), exclude={"e", "i", "C", "S", "N", "O", "Q", "ch", "th", "sh"})
    expr = expr.subs({s: UNIT_NAMES[s.name] for s in expr.free_symbols if s.name in UNIT_NAMES})
    return expr


_HOW_MANY = re.compile(
    r"^(?:combien\s+(?:de\s+|d['’]\s*)|how\s+many\s+)(?P<u>[A-Za-zÀ-ÿ\s²³/]+?)\s+"
    r"(?:y\s+a[- ]t[- ]il\s+)?(?:(?:are|is)\s+(?:there\s+)?)?(?:dans|en|in|per|par|pour|for)\s+"
    r"(?:(?:une|un|an|a|one|1|le|la|the)\s+|l['’]\s*)?(?P<v>.+?)\s*\??$", re.I)
_COMPOUND = re.compile(r"^(?P<left>(?:\s*\d+(?:[.,]\d+)?\s*(?:[A-Za-zÀ-ÿ]+|['\"′″])\s*(?:,|et|and)?){2,})\s*"
                       r"(?:to|into|in|en|vers|->|→)\s+(?P<target>[A-Za-zÀ-ÿ°/^²³0-9 ]+?)\s*$", re.I)
_PAIR = re.compile(r"(\d+(?:[.,]\d+)?)\s*([A-Za-zÀ-ÿ]+|['\"′″])")
_PAIR_UNITS = {"'": "ft", "′": "ft", '"': "inch", "″": "inch", "in": "inch"}


def natural_unit_query(query: str) -> str:
    """'combien de secondes dans une année' -> '1 année en secondes';
    '5 pieds 10 pouces en cm' -> '(5 pieds + 10 pouces) en cm'."""
    q = query.strip()
    m = _HOW_MANY.match(q)
    if m:
        v = m.group("v").strip()
        return f"{v if re.match(r'^[0-9.,]', v) else '1 ' + v} en {m.group('u').strip()}"
    m = _COMPOUND.match(q)
    if m:
        pairs = _PAIR.findall(m.group("left"))
        if len(pairs) >= 2:
            left = " + ".join(f"{n} {_PAIR_UNITS.get(unit.lower(), unit)}" for n, unit in pairs)
            return f"({left}) en {m.group('target')}"
    return q


_SEP = re.compile(r"\s+(?:to|in|into|en|vers|->|→|=\s*\?)(?=\s)", re.I)     # lookahead: « 1 To en Go »
_POWER_WORDS = [
    (r"\b([A-Za-zÀ-ÿ]+)\s+carr[eé]s?\b", r"\1^2"), (r"\b([A-Za-zÀ-ÿ]+)\s+cubes?\b", r"\1^3"),
    (r"\bsquare\s+([A-Za-z]+)", r"\1^2"), (r"\bcubic\s+([A-Za-z]+)", r"\1^3"),
    (r"\bsq\.?\s+([A-Za-z]+)", r"\1^2"), (r"²", "^2"), (r"³", "^3"),
]


def split_conversion(query: str):
    """'1 To en Go' -> ('1 To', 'Go'): the first separator after which both sides are quantities."""
    q = natural_unit_query(query)
    for a, b in _POWER_WORDS:
        q = re.sub(a, b, q, flags=re.I)
    q = re.sub(r"^(?:convert(?:ir)?\s+)", "", q, flags=re.I)
    q = re.sub(r"(\d)\s*in(?=\s+(?:to|into|en|in|vers)\s)", r"\1 inch", q)     # 3 in to cm
    for m in _SEP.finditer(q):
        left, right = q[:m.start()].strip(), q[m.end():].strip()
        if not left or not right:
            continue
        try:
            source, target = parse_quantity(left), parse_quantity(right)
        except ParseError:
            continue
        except Exception:
            continue
        if _has_units(source) and _has_units(target) and not source.free_symbols and not target.free_symbols:
            return left, right, source, target
    return None


def try_unit_conversion(query: str):
    """Return (source_expr, target_expr, converted) or None if not a unit query."""
    found = split_conversion(query)
    if not found:
        return None
    _, _, source, target = found
    source = source.xreplace({f: Rational(str(f)) for f in source.atoms(sympy.Float)})   # 2.5 j -> 5/2 j, exact
    converted = convert_to(source, target)
    ratio = sympy.simplify(converted / target)
    if _has_units(ratio):
        raise ParseError(T("Unités incompatibles : les dimensions ne correspondent pas."))
    if ratio.is_Float and ratio != 0 and not 1e-4 <= abs(ratio) < 1e15:   # 1 eV -> J: SymPy's factors are floats, their decimals exact
        ratio = _exact_ratio(source, target, ratio)
    if ratio.is_Float and 0.5 <= abs(ratio) < 1e12 and abs(ratio - round(ratio)) < 1e-9 * abs(ratio):   # 1 siècle = 100.000 an
        ratio = sympy.Integer(round(ratio))
    return source, target, ratio


def _exact_ratio(source, target, ratio):
    """source / target as a Rational, every SymPy float factor read as the decimal it is written with."""
    base = [u.meter, u.kilogram, u.second, u.ampere, u.kelvin, u.mole, u.candela]
    try:
        a, b = (convert_to(x, base) for x in (source, target))
        a, b = (x.xreplace({f: Rational(str(f)) for f in x.atoms(sympy.Float)}) for x in (a, b))
        r = sympy.simplify(a / b)
    except Exception:
        return ratio
    return r if r.is_Rational and r != 0 and abs(float(r) - float(ratio)) <= 1e-9 * abs(float(ratio)) else ratio


# Related units shown in the "Autres conversions" pod, grouped by dimension.
_RELATED = [
    [u.meter, u.km, u.cm, u.mile, u.foot, u.inch],
    [u.kg, u.gram, u.pound, u.tonne],
    [u.second, u.minute, u.hour, u.day, u.year],
    [u.meter / u.second, u.km / u.hour, u.mile / u.hour, _KNOT],
    [u.joule, 1000 * u.joule, 1000 * u.watt * u.hour, Rational(4184) * u.joule, u.electronvolt],
    [u.pascal, u.bar, u.atm, u.psi, u.mmHg],
    [u.liter, u.meter**3, u.milliliter, Rational("3.785411784") * u.liter],
    [u.meter**2, u.km**2, u.hectare, Rational("4046.8564224") * u.meter**2],
    [u.watt, 1000 * u.watt, Rational("745.69987158227022") * u.watt],
    [u.newton],
    [u.byte, 1000 * u.byte, 10**6 * u.byte, 10**9 * u.byte],
]
_RELATED_LABELS = {
    str(1000 * u.watt * u.hour): r"\text{kWh}", str(Rational(4184) * u.joule): r"\text{kcal}",
    str(Rational("3.785411784") * u.liter): r"\text{gal (US)}",
    str(Rational("4046.8564224") * u.meter**2): r"\text{acres}",
    str(Rational("745.69987158227022") * u.watt): r"\text{hp}",
    str(1000 * u.watt): r"\text{kW}", str(1000 * u.byte): r"\text{ko}",
    str(10**6 * u.byte): r"\text{Mo}", str(10**9 * u.byte): r"\text{Go}",
    str(1000 * u.joule): r"\text{kJ}",
}


_ABBREV = {
    "milliliter": "mL", "centiliter": "cL", "deciliter": "dL", "hour": "h", "minute": "min", "second": "s", "day": "j", "year": "an", "tropical_year": "an", "mile": "mi",
    "nautical_mile": "nmi", "inch": "in", "foot": "ft", "yard": "yd", "pound": "lb",
    "liter": "L", "electronvolt": "eV", "lightyear": "al", "astronomical_unit": "au",
    "atmosphere": "atm", "tonne": "t", "hectare": "ha", "byte": "o",
}


# English symbols where French uses its own (jour, an, année-lumière, octet).
_ABBREV_EN = {"day": "d", "year": "yr", "tropical_year": "yr", "lightyear": "ly", "byte": "B"}
_BYTES_EN = {str(1000 * u.byte): "kB", str(10**6 * u.byte): "MB", str(10**9 * u.byte): "GB"}


def _abbrev(q) -> str:
    name = str(q)
    if get_lang() == "en" and name in _ABBREV_EN:
        return _ABBREV_EN[name]
    return _ABBREV.get(name) or str(getattr(q, "abbrev", q) or q)


_WEEK = str(7 * u.day)
_TEXT_LABELS = {
    str(1000 * u.watt * u.hour): "kWh", str(Rational(4184) * u.joule): "kcal",
    str(Rational("3.785411784") * u.liter): "gal (US)", str(Rational("4046.8564224") * u.meter**2): "acres",
    str(Rational("745.69987158227022") * u.watt): "hp", str(1000 * u.watt): "kW", str(1000 * u.byte): "ko",
    str(10**6 * u.byte): "Mo", str(10**9 * u.byte): "Go", str(1000 * u.joule): "kJ",
}


def unit_text(expr) -> str:
    """Plain-text form with abbreviations: 100*km/h -> '100 km/h'."""
    expr = sympy.sympify(expr)
    if get_lang() == "en" and str(expr) in _BYTES_EN:
        return _BYTES_EN[str(expr)]
    if str(expr) == _WEEK:
        return "weeks" if get_lang() == "en" else "semaines"
    if str(expr) in _TEXT_LABELS:
        return _TEXT_LABELS[str(expr)]
    coeff, rest = expr.as_coeff_Mul()
    rest = rest.xreplace({q: sympy.Symbol(_abbrev(q)) for q in rest.atoms(Quantity)})
    body = sympy.sstr(rest).replace("**", "^").replace("*", "·")
    return body if coeff == 1 else f"{coeff} {body}"


def unit_label(expr) -> str:
    """LaTeX with upright abbreviations: 100*km/h -> '100\\,\\mathrm{km}/\\mathrm{h}'."""
    expr = sympy.sympify(expr)
    if get_lang() == "en" and str(expr) in _BYTES_EN:
        return r"\text{" + _BYTES_EN[str(expr)] + "}"
    if str(expr) == _WEEK:
        return r"\text{weeks}" if get_lang() == "en" else r"\text{semaines}"
    known = _RELATED_LABELS.get(str(expr))
    if known:
        return known
    coeff, rest = expr.as_coeff_Mul()
    subs = {q: sympy.Symbol(r"\mathrm{" + _abbrev(q).replace("_", r"\_") + "}") for q in rest.atoms(Quantity)}
    body = sympy.latex(rest.xreplace(subs), fold_short_frac=True, mul_symbol=r"\,")
    if coeff == 1:
        return body
    return f"{sympy.latex(coeff)}\\,{body}"


def related_conversions(quantity, exclude=()):
    out = []
    for group in _RELATED:
        ratio = sympy.simplify(convert_to(quantity, group[0]) / group[0])
        if _has_units(ratio):
            continue
        for unit in group:
            if any(sympy.simplify(unit / e) == 1 for e in exclude):
                continue
            r = sympy.simplify(convert_to(quantity, unit) / unit)
            if not _has_units(r):
                out.append((r, unit))
        break
    # SI base units as a last resort
    si = convert_to(quantity, [u.meter, u.kg, u.second, u.ampere, u.kelvin, u.mol, u.candela])
    return out, si
