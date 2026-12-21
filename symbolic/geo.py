"""Geographic data synchronised from the Earth project (see deploy/sync_earth.py).

Countries, cities and capitals (Natural Earth, GeoNames), population 1950-2050 and GDP per capita (pib-mondial:
UN, World Bank, IMF, OECD), and four Our World in Data indicators. Nothing here is computed from outside data:
every figure comes from the copy in symbolic/data/earth/, so that Symbolic and Earth always agree.

Pure lookups only; the pods are built by the engine."""

from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from functools import lru_cache

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "earth")
R_EARTH_KM = 6371.0088          # mean radius, the value Earth uses for its distance tool


# Cities renamed since Earth's sources were made: (French, English) name in the data -> current names.
RENAMED = {("Noursoultan", "Nur-Sultan"): ("Astana", "Astana")}

# Capitals where Earth's flags need help. Natural Earth also flags secondary capitals (Kyoto, Johannesburg, Lagos,
# Valparaíso…) and flags none for dependent territories. ISO code -> [(French name in the data, role or None)];
# an empty list means no capital is recognised. The roles are keys of geography._roles(); sync_earth.py keeps
# these cities whatever their population.
CAPITALS = {
    "JPN": [("Tokyo", None)], "NGA": [("Abuja", None)], "CHL": [("Santiago", None)], "PHL": [("Manille", None)],
    "MMR": [("Naypyidaw", None)], "MAR": [("Rabat", None)], "TUV": [("Funafuti", None)], "KIR": [("Tarawa-Sud", None)],
    "ISR": [("Jérusalem", None)], "TZA": [("Dodoma", None)], "KAZ": [("Astana", None)],
    "ZAF": [("Pretoria", "exec"), ("Le Cap", "legis"), ("Bloemfontein", "judic")],
    "NLD": [("Amsterdam", "const"), ("La Haye", "gov")],
    "CIV": [("Yamoussoukro", "official"), ("Abidjan", "economic")],
    "MYS": [("Kuala Lumpur", None), ("Putrajaya", "gov")],
    "BOL": [("Sucre", "const"), ("La Paz", "gov")],
    "BEN": [("Porto-Novo", "official"), ("Cotonou", "gov")],
    "LKA": [("Sri Jayawardenapura", "official"), ("Colombo", "commercial")],
    "GNQ": [("Malabo", None), ("Ciudad de la Paz", "designated")],
    "SWZ": [("Mbabane", "admin"), ("Lobamba", "royal")],
    "PSE": [("Ramallah", "pa")],
    "ESH": [],
    # dependent territories: their chief town
    "GRL": [("Nuuk", None)], "FRO": [("Tórshavn", None)], "ALA": [("Mariehamn", None)], "PRI": [("San Juan", None)],
    "GUM": [("Hagåtña", None)], "ASM": [("Pago Pago", None)], "MNP": [("Capitol Hill", "saipan")],
    "FLK": [("Port Stanley", None)], "CYM": [("George Town", None)], "BMU": [("Hamilton", None)],
    "TCA": [("Cockburn Town", None)], "IMN": [("Douglas", None)], "NIU": [("Alofi", None)], "COK": [("Avarua", None)],
    "ABW": [("Oranjestad", None)], "CUW": [("Willemstad", None)], "PYF": [("Papeete", None)],
    "NCL": [("Nouméa", None)],
}


@lru_cache(maxsize=None)
def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=None)
def places():
    data = _load("places.json")
    for c in data["cities"]:
        new = RENAMED.get((c[0], c[1] or c[0]))
        if new:
            c[0], c[1] = new[0], "" if new[1] == new[0] else new[1]
    return data


def population():
    return _load("population.json")


def indicators():
    return _load("indicateurs.json")["indicateurs"]


def meta():
    return _load("meta.json")


def fold(text: str) -> str:
    """Lower case, no accents, no punctuation: « Côte-d'Ivoire » -> « cote d ivoire »."""
    text = unicodedata.normalize("NFKD", text.replace("œ", "oe").replace("Œ", "oe"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    text = re.sub(r"[‐-―'’`´.,()/-]", " ", text)
    words = text.split()
    words = [{"st": "saint", "ste": "sainte", "mt": "mount"}.get(w, w) for w in words]
    return " ".join(words)


# Other names, already folded. Only unambiguous ones: « Angleterre » is not the United Kingdom.
ALIASES = {
    "USA": ["etats unis d amerique", "usa", "us", "u s a", "united states of america", "etats unis"],
    "GBR": ["uk", "grande bretagne", "great britain", "royaume uni de grande bretagne et d irlande du nord"],
    "RUS": ["federation de russie", "russian federation"],
    "COD": ["republique democratique du congo", "rdc", "congo kinshasa", "democratic republic of the congo", "drc"],
    "COG": ["congo", "congo brazzaville", "republic of congo"],
    "CZE": ["republique tcheque", "czechia"],
    "CIV": ["cote d ivoire"],
    "MMR": ["myanmar", "burma"],
    "NLD": ["hollande", "holland", "the netherlands"],
    "SWZ": ["swaziland"],
    "MKD": ["macedoine", "macedonia"],
    "TLS": ["timor leste"],
    "CPV": ["cabo verde"],
    "VNM": ["vietnam"],
    "BLR": ["belarus"],
    "KGZ": ["kirghizstan"],
    "MDA": ["moldova"],
    "GMB": ["gambia"],
    "BHS": ["bahamas"],
    "SLV": ["el salvador"],
    "VAT": ["vatican", "saint siege", "holy see", "etat de la cite du vatican"],
    "ARE": ["emirats arabes", "uae", "emirates"],
    "STP": ["sao tome"],
    "KNA": ["saint kitts et nevis", "saint kitts"],
    "BIH": ["bosnie", "bosnia"],
    "FSM": ["micronesie", "micronesia"],
    "TUR": ["turkiye"],
    "CHN": ["republique populaire de chine"],
    "KOR": ["coree du sud", "republique de coree"],
    "PRK": ["rpdc"],
    "CAF": ["centrafrique"],
    "DOM": ["dominican republic"],
}


def warm():
    """Load the data and build the indexes once: the server does it in its forkserver, so that every query
    process inherits them instead of reading 2 MB of JSON."""
    try:
        places(), population(), indicators(), meta(), _main_rows(), _country_index(), _city_index()
    except (OSError, ValueError):       # no copy of Earth's data: geography questions will say so
        pass


@lru_cache(maxsize=None)
def _main_rows():
    """ISO code -> the row of places()['countries'] that carries the national figures (several rows can share a code:
    Somaliland, Northern Cyprus, the Siachen glacier…: the largest one is the country itself)."""
    rows = {}
    for i, c in enumerate(places()["countries"]):
        if c[0] not in rows or c[5] > places()["countries"][rows[c[0]]][5]:
            rows[c[0]] = i
    return rows


@lru_cache(maxsize=None)
def _country_index():
    fr_idx, en_idx = {}, {}
    for i, c in enumerate(places()["countries"]):
        fr_idx.setdefault(fold(c[1]), i)
        en_idx.setdefault(fold(c[2]), i)
    main = _main_rows()
    for iso, names in ALIASES.items():
        for n in names:
            fr_idx.setdefault(n, main[iso])
            en_idx.setdefault(n, main[iso])
    codes = {c[0].lower(): main[c[0]] for c in places()["countries"]}
    return fr_idx, en_idx, codes


@lru_cache(maxsize=None)
def _city_index():
    """folded name -> city indices, most populous first (French and English names)."""
    fr_idx, en_idx = {}, {}
    cities = places()["cities"]
    old_names = {fold(n): new for (fr, en), new in RENAMED.items() for n in (fr, en)}
    for i, c in enumerate(cities):
        fr_idx.setdefault(fold(c[0]), []).append(i)
        en_idx.setdefault(fold(c[1] or c[0]), []).append(i)
    for old, (fr, _en) in old_names.items():
        fr_idx.setdefault(old, list(fr_idx.get(fold(fr), [])))
    for idx in (fr_idx, en_idx):
        for k in idx:
            idx[k].sort(key=lambda i: (-cities[i][6], -cities[i][5]))     # capitals first, then by population
    return fr_idx, en_idx


_PREPS = [  # (prefix, article it may contain): « du Caire » -> « le Caire » and « Caire »
    (r"de\s+la\s+", "la "), (r"de\s+l['’]\s*", "l'"), (r"du\s+", "le "), (r"des\s+", "les "), (r"de\s+", ""),
    (r"d['’]\s*", ""), (r"au\s+", "le "), (r"aux\s+", "les "), (r"en\s+", ""), (r"[àa]\s+", ""),
    (r"dans\s+(?:la\s+|le\s+|les\s+|l['’]\s*)?", ""), (r"sur\s+", ""),
    (r"of\s+the\s+", "the "), (r"of\s+", ""), (r"in\s+the\s+", "the "), (r"in\s+", ""), (r"for\s+the\s+", "the "),
    (r"for\s+", ""), (r"from\s+", ""), (r"to\s+", ""),
]
_ARTICLE = re.compile(r"^(?:la\s+|le\s+|les\s+|l['’]\s*|the\s+)", re.I)


def candidates(text: str):
    """The ways to read a place name: « de La Paz » -> La Paz; « du Caire » -> le Caire, Caire; « the Hague » too."""
    text = re.sub(r"\s+", " ", text.strip().rstrip("?").strip())
    out = [text]
    for prep, article in _PREPS:
        m = re.match(prep, text, re.I)
        if m:
            rest = text[m.end():]
            out += [article + rest, rest] if article else [rest]
            break
    for t in list(out):
        m = _ARTICLE.match(t)
        if m:
            out.append(t[m.end():])
    return [t for t in dict.fromkeys(out) if t]


def _country_in(key, lang):
    fr_idx, en_idx, _codes = _country_index()
    return (fr_idx if lang == "fr" else en_idx).get(key)


def _city_in(key, lang):
    fr_idx, en_idx = _city_index()
    return (fr_idx if lang == "fr" else en_idx).get(key, [])


def find_country(text: str, langs=("fr", "en")):
    """Row index of a country named in ``text`` (French or English, with or without article), or None."""
    for cand in candidates(text):
        key = fold(cand)
        for lang in langs:
            row = _country_in(key, lang)
            if row is not None:
                return row
    t = text.strip()
    if len(t) == 3 and t.isupper():
        return _country_index()[2].get(t.lower())
    return None


def find_city(text: str, langs=("fr", "en")):
    """(index, other notable cities of that name) for « Paris », « Paris, Texas », « London (Ontario) »; or (None, [])."""
    cities = places()["cities"]
    for cand in candidates(text):
        qual = None
        m = re.match(r"^(.+?)\s*\((.+)\)$", cand) or re.match(r"^(.+?)\s*,\s*(.+)$", cand)
        if m:
            cand, qual = m.group(1), m.group(2)
        key = fold(cand)
        found = []
        for lang in langs:
            found += _city_in(key, lang)
        found = sorted(dict.fromkeys(found), key=lambda i: -cities[i][5])
        if not found:
            continue
        if qual:
            row = find_country(qual)
            qkeys = {fold(c) for c in candidates(qual)}

            def matches(i):
                c = cities[i]
                if row is not None and c[2] == row:
                    return True
                if c[7] >= 0:
                    adm = places()["admins"][c[7]]
                    return bool(qkeys & {fold(adm[0]), fold(adm[1] or adm[0])})
                return False
            found = [i for i in found if matches(i)]
            if not found:
                continue
        return found[0], [i for i in found[1:] if cities[i][5] >= 100]
    return None, []


def find_place(text: str, lang: str = "fr", prefer: str = "country"):
    """("country", row) or ("city", index, homonyms), or None. Names in the reader's language come first:
    in French « Mexico » is the city, in English the country."""
    other = "en" if lang == "fr" else "fr"
    kinds = ("country", "city") if prefer == "country" else ("city", "country")
    for lg in (lang, other):
        for kind in kinds:
            if kind == "country":
                row = find_country(text, (lg,))
                if row is not None:
                    return ("country", row)
            else:
                i, others = find_city(text, (lg,))
                if i is not None:
                    return ("city", i, others)
    return None


def city_in_country(row: int, name: str):
    """The city of ``row`` whose French or English name is ``name`` (the largest one), or None."""
    key = fold(name)
    cities = places()["cities"]
    found = [i for i in _city_in(key, "fr") + _city_in(key, "en") if cities[i][2] == row]
    return max(found, key=lambda i: cities[i][5]) if found else None


def capitals(row: int):
    """[(city index, role or None)] of the country row: the curated list when there is one, otherwise the cities
    Earth flags as capitals; [] when there is none."""
    iso = iso_of(row)
    if iso in CAPITALS and has_national_figures(row):
        out = []
        for name, role in CAPITALS[iso]:
            i = city_in_country(row, name)
            if i is not None:
                out.append((i, role))
        return out
    cities = places()["cities"]
    return [(i, None) for i in sorted((i for i, c in enumerate(cities) if c[2] == row and c[6] == 1),
                                      key=lambda i: -cities[i][5])]


def capital_of(i: int):
    """(country row, role) if city ``i`` is a capital, else None."""
    row = places()["cities"][i][2]
    for j, role in capitals(row):
        if j == i:
            return row, role
    return None


def largest_cities(row: int | None, n: int = 10):
    cities = places()["cities"]
    pool = [i for i, c in enumerate(cities) if row is None or c[2] == row]
    return sorted(pool, key=lambda i: -cities[i][5])[:n]


def country_name(row: int, lang: str = "fr") -> str:
    c = places()["countries"][row]
    return c[1] if lang == "fr" else c[2]


def city_name(i: int, lang: str = "fr") -> str:
    c = places()["cities"][i]
    return c[0] if lang == "fr" else (c[1] or c[0])


def admin_name(i: int, lang: str = "fr") -> str:
    c = places()["cities"][i]
    if c[7] < 0:
        return ""
    adm = places()["admins"][c[7]]
    return adm[0] if lang == "fr" else (adm[1] or adm[0])


def iso_of(row: int) -> str:
    return places()["countries"][row][0]


# Continents after the UN M49 regions (the Americas split into North, with Central America and the Caribbean, and South).
_CONTINENT_CODES = {
    "AF": "AGO BDI BEN BFA BWA CAF CIV CMR COD COG COM CPV DJI DZA EGY ERI ESH ETH GAB GHA GIN GMB GNB GNQ IOT KEN LBR LBY LSO MAR "
          "MDG MLI MOZ MRT MUS MWI NAM NER NGA RWA SDN SEN SHN SLE SOM SSD STP SWZ SYC TCD TGO TUN TZA UGA ZAF ZMB ZWE ATF",
    "EU": "ALA ALB AND AUT BEL BGR BIH BLR CHE CZE DEU DNK ESP EST FIN FRA FRO GBR GGY GRC HRV HUN IMN IRL ISL ITA JEY LIE LTU LUX "
          "LVA MCO MDA MKD MLT MNE NLD NOR POL PRT ROU RUS SMR SRB SVK SVN SWE UKR VAT XKX",
    "AS": "AFG ARE ARM AZE BGD BHR BRN BTN CHN CYP GEO HKG IDN IND IRN IRQ ISR JOR JPN KAZ KGZ KHM KOR KWT LAO LBN LKA MAC MDV MMR "
          "MNG MYS NPL OMN PAK PHL PRK PSE QAT SAU SGP SYR THA TJK TKM TLS TUR TWN UZB VNM YEM",
    "NA": "ABW AIA ATG BHS BLM BLZ BMU BRB CAN CRI CUB CUW CYM DMA DOM GRD GRL GTM HND HTI JAM KNA LCA MAF MEX MSR NIC PAN PRI SLV "
          "SPM SXM TCA TTO USA VCT VGB VIR",
    "SA": "ARG BOL BRA CHL COL ECU FLK GUY PER PRY SGS SUR URY VEN",
    "OC": "ASM AUS COK FJI FSM GUM HMD KIR MHL MNP NCL NFK NIU NRU NZL PCN PLW PNG PYF SLB TON TUV VUT WLF WSM",
    "AN": "ATA",
}
CONTINENT_OF = {iso: c for c, codes in _CONTINENT_CODES.items() for iso in codes.split()}
CONTINENT_NAMES = {"AF": ("Afrique", "Africa"), "EU": ("Europe", "Europe"), "AS": ("Asie", "Asia"),
                   "NA": ("Amérique du Nord", "North America"), "SA": ("Amérique du Sud", "South America"),
                   "OC": ("Océanie", "Oceania"), "AN": ("Antarctique", "Antarctica"), "AM": ("Amérique", "the Americas")}


def continent_codes(text: str):
    """« d'Afrique », « in South America » -> {'AF'}, {'SA'}; « Amérique » -> {'NA', 'SA'}; None if not a continent."""
    t = fold(text)
    t = re.sub(r"^(?:d|de l|de la|du|des|en|in|of|the)\s+", "", t).strip()
    t = re.sub(r"^(?:l|la|le|the)\s+", "", t).strip()
    table = {"afrique": "AF", "africa": "AF", "europe": "EU", "asie": "AS", "asia": "AS", "oceanie": "OC", "oceania": "OC",
             "amerique du nord": "NA", "north america": "NA", "amerique du sud": "SA", "south america": "SA",
             "antarctique": "AN", "antarctica": "AN"}
    if t in table:
        return {table[t]}
    if t in ("amerique", "ameriques", "americas"):
        return {"NA", "SA"}
    return None


def has_national_figures(row: int) -> bool:
    """False for the extra rows that share a code with a larger country (Somaliland, Northern Cyprus…)."""
    return _main_rows().get(iso_of(row)) == row


def series(row: int | None, key: str):
    """National series from population.json: key in pop, pop_bas, pop_haut, pib, pib_bas, pib_haut.
    row None means the world (population only). Returns (first year, list) or None."""
    pop = population()
    if row is None:
        return (pop["population"]["debut"], pop["monde"]["pop"]) if key == "pop" else None
    if not has_national_figures(row):
        return None
    entry = pop["pays"].get(iso_of(row))
    if not entry or key not in entry:
        return None
    start = {"pop": pop["population"]["debut"], "pib": pop["pib"]["debut"]}.get(key)
    if start is None:
        start = pop["population"]["fourchette_des"] if key.startswith("pop") else pop["pib"]["fourchette_des"]
    return start, entry[key]


def value(row: int | None, key: str, year: int):
    s = series(row, key)
    if not s:
        return None
    start, values = s
    k = year - start
    return values[k] if 0 <= k < len(values) else None


def indicator(row: int | None, key: str):
    """(first year, values) of an Our World in Data indicator (fert, life, co2, urban) for a country or the world."""
    ind = indicators()[key]
    if row is None:
        return ind["debut"], ind["monde"]
    if not has_national_figures(row):
        return None
    vals = ind["pays"].get(iso_of(row))
    return (ind["debut"], vals) if vals else None


def land_areas():
    """Earth's land areas (indicateurs.json, « superficies »): km² without inland waters, FAO via the World Bank."""
    return _load("indicateurs.json").get("superficies") or {}


def area(row: int | None):
    """Land area in km² of a country row (None: the world), or None when the data has none."""
    a = land_areas()
    if row is None:
        return a.get("monde")
    if not has_national_figures(row):
        return None
    return a.get("pays", {}).get(iso_of(row))


def density(row: int | None, year: int, key: str = "pop"):
    """People per km² of land in ``year`` (``key`` pop_bas or pop_haut for the 80% range), or None."""
    p, s = value(row, key, year), area(row)
    return p * 1000 / s if p and s else None


def latest(start: int, values, year: int | None = None):
    """(year, value) for ``year``, or the last year with a value."""
    if year is not None:
        k = year - start
        return (year, values[k]) if 0 <= k < len(values) and values[k] is not None else None
    for k in range(len(values) - 1, -1, -1):
        if values[k] is not None:
            return start + k, values[k]
    return None


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH_KM * math.asin(min(1.0, math.sqrt(a))), a


def bearing_deg(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def great_circle(lat1, lon1, lat2, lon2, n=64):
    """Points of the shortest route, as lon/lat lists (the map breaks the line where it crosses its edge)."""
    p1, l1, p2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    v1 = (math.cos(p1) * math.cos(l1), math.cos(p1) * math.sin(l1), math.sin(p1))
    v2 = (math.cos(p2) * math.cos(l2), math.cos(p2) * math.sin(l2), math.sin(p2))
    dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(v1, v2))))
    om = math.acos(dot)
    lons, lats = [], []
    for k in range(n + 1):
        t = k / n
        if om < 1e-9:
            v = v1
        else:
            s1, s2 = math.sin((1 - t) * om) / math.sin(om), math.sin(t * om) / math.sin(om)
            v = tuple(s1 * a + s2 * b for a, b in zip(v1, v2))
        lat = math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))
        lon = math.degrees(math.atan2(v[1], v[0]))
        lons.append(round(lon, 3))
        lats.append(round(lat, 3))
    return lons, lats
