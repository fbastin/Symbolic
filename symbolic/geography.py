"""Answers about places: capitals, population, largest cities, coordinates, distances, GDP and four indicators.

Every figure comes from the copy of the Earth project's data (symbolic/geo.py, deploy/sync_earth.py), so that
Symbolic and Earth give the same numbers; the wording of the indicators is Earth's too."""

from __future__ import annotations

import datetime as dt
import math
import re

from . import geo, plotting
from . import steps as st
from .i18n import T, get_lang, pick
from .parsing import ParseError


def _en():
    return get_lang() == "en"


def _lang():
    return "en" if _en() else "fr"


def _today():
    return dt.date.today()


# ================================================================== formatting

def _num(v, dec=0):
    """68 600 / 68,6 in French, 68,600 / 68.6 in English (plain text)."""
    s = f"{abs(v):,.{dec}f}"
    if not _en():
        s = s.replace(",", "\u202f").replace(".", ",")
    return ("-" if v < 0 and s.strip("0,.\u202f") else "") + s


def _lnum(v, dec=0):
    """The same number for LaTeX."""
    return _num(v, dec).replace(",", "{,}").replace("\u202f", r"\,")


def _esc(text):
    """Text for \\text{…}."""
    text = re.sub(r"[\\{}~^]", "", text)
    text = re.sub(r"([%&#$_])", r"\\\1", text)
    return text.replace("\u202f", r"\,")


def _item(text, caption=None):
    it = {"latex": rf"\text{{{_esc(text)}}}", "text": text}
    if caption:
        it["caption"] = caption
    return it


def _note(text):
    return {"plain": text, "text": text}


def _people(k):
    """Population given in thousands, the way Earth writes it: (number, number in LaTeX, words)."""
    n = k * 1000
    if n >= 1e9:
        v, d, w = n / 1e9, 2, pick("milliards" if n >= 1.995e9 else "milliard", "billion")
    elif n >= 1e6:
        v, d, w = n / 1e6, (1 if n >= 1e7 else 2), pick("millions" if n >= 1.995e6 else "million", "million")
    else:
        v, d, w = (round(n, -3) if n >= 1e4 else round(n, -2)), 0, ""
    words = f"{w} {pick("d'habitants" if w else 'habitants', 'people')}".strip()
    return _num(v, d), _lnum(v, d), words


def _people_text(k):
    t, _l, w = _people(k)
    return f"{t} {w}"


def _people_range(lo, hi):
    """« 65,7 à 68,0 millions d'habitants », or « 950 000 habitants à 1,05 million d'habitants »."""
    (a, _la, wa), (b, _lb, wb) = _people(lo), _people(hi)
    if wa == wb:
        return T("de %(a)s à %(b)s", a=a, b=f"{b} {wb}")
    return T("de %(a)s à %(b)s", a=f"{a} {wa}", b=f"{b} {wb}")


def _people_item(k, caption=None):
    t, l, w = _people(k)
    it = {"latex": rf"{l}\ \text{{{_esc(w)}}}", "text": f"{t} {w}"}
    if caption:
        it["caption"] = caption
    return it


def _dollars(v):
    """GDP per capita: 53 490 $ / $53,490."""
    v = round(v, -1) if v >= 1000 else round(v)
    return pick(f"{_num(v)} $", f"${_num(v)}")


def _big_dollars(v):
    """A total in dollars: 3 870 milliards de dollars / $3.87 trillion."""
    if _en():
        if v >= 1e12:
            return f"${_num(v / 1e12, 2)} trillion"
        if v >= 1e9:
            return f"${_num(v / 1e9, 1)} billion"
        return f"${_num(v / 1e6, 1)} million"
    if v >= 1e9:
        return f"{_num(v / 1e9, 0 if v >= 1e11 else 1)} milliards de dollars"
    return f"{_num(v / 1e6, 1)} millions de dollars"


def _km2_dec(v):
    """Whole km² from 100 km² up (Earth's data is rounded so), two decimals below unless the value is whole."""
    return 0 if v >= 100 or v == int(v) else 2


def _km2(v, millions=False):
    """538 950 km² / 538,950 km²; 2,08 km²; with ``millions``: 29,6 millions de km² / 29.6 million km²."""
    if millions:
        return pick(f"{_num(v / 1e6, 1)} millions de km²", f"{_num(v / 1e6, 1)} million km²")
    return f"{_num(v, _km2_dec(v))} km²"


def _km2_item(v, caption=None, millions=False):
    if millions:
        latex = _lnum(v / 1e6, 1) + r"\ \text{" + pick("millions de km", "million km") + "}^2"
    else:
        latex = _lnum(v, _km2_dec(v)) + r"\ \text{km}^2"
    it = {"latex": latex, "text": _km2(v, millions)}
    if caption:
        it["caption"] = caption
    return it


def _dens_dec(v):
    return 2 if v < 1 else 1 if v < 10 else 0


def _dens(v):
    """124 habitants par km² / 124 people per km²."""
    return f"{_num(v, _dens_dec(v))} {T('habitants par km²')}"


def _dens_latex(v):
    return _lnum(v, _dens_dec(v)) + r"\ \text{" + _esc(T("habitants par km")) + "}^2"


def _dens_item(v, caption=None):
    it = {"latex": _dens_latex(v), "text": _dens(v)}
    if caption:
        it["caption"] = caption
    return it


def _ordinal(k):
    if _en():
        suffix = "th" if 10 <= k % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(k % 10, "th")
        return f"{k}{suffix}"
    return "1er" if k == 1 else f"{k}e"


def _deg(v, pos, neg, dec=2):
    return f"{_num(abs(v), dec)}° {pos if v >= 0 else neg}"


def _dms(v, pos, neg):
    m = round(abs(v) * 60)
    return f"{m // 60}° {m % 60:02d}′ {pos if v >= 0 else neg}"


def _coords_item(lat, lon, caption=None):
    w = pick("O", "W")
    text = f"{_deg(lat, 'N', 'S')}, {_deg(lon, 'E', w)}"
    latex = (rf"{_lnum(abs(lat), 2)}^\circ\,\text{{{'N' if lat >= 0 else 'S'}}},\ "
             rf"{_lnum(abs(lon), 2)}^\circ\,\text{{{'E' if lon >= 0 else w}}}")
    it = {"latex": latex, "text": text}
    it["caption"] = caption or f"{_dms(lat, 'N', 'S')}, {_dms(lon, 'E', w)}"
    return it


def _compass(b):
    names = pick("N NNE NE ENE E ESE SE SSE S SSO SO OSO O ONO NO NNO",
                 "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW").split()
    return names[int((b + 11.25) // 22.5) % 16]


# ================================================================== maps

def _view(coords, min_span=6.0):
    """The part of the map that shows all ``coords`` (lat, lon); None for the whole world."""
    lats = [a for a, _ in coords]
    lons = [b for _, b in coords]
    if max(lons) - min(lons) > 180:
        lons = [b + 360 if b < 0 else b for b in lons]
    lat_c, lon_c = (max(lats) + min(lats)) / 2, (max(lons) + min(lons)) / 2
    k = max(0.2, math.cos(math.radians(lat_c)))
    span = max(min_span, 1.5 * (max(lats) - min(lats)), 1.5 * (max(lons) - min(lons)) * k / 1.6)
    if span > 110:
        return None
    return {"lat": round(lat_c, 2), "lon": round((lon_c + 180) % 360 - 180, 2), "span": round(span, 2)}


def _map(points, routes=None, view=None, aria=None):
    p = {"type": "map", "points": points, "aria": aria or T("Carte")}
    if routes:
        p["routes"] = routes
    if view:
        p["view"] = view
    return p


def _city_point(i, main=False):
    c = geo.places()["cities"][i]
    return {"lat": c[3], "lon": c[4], "label": geo.city_name(i, _lang()), "main": main}


def _country_view(row, extra=()):
    """The country and its cities, without its far-away parts (the overseas departments of France…)."""
    c = geo.places()["countries"][row]
    reach = max(15.0, 3 * c[5])
    near = [(x[3], x[4]) for x in geo.places()["cities"]
            if x[2] == row and math.degrees(geo.haversine_km(c[3], c[4], x[3], x[4])[0] / geo.R_EARTH_KM) <= reach]
    return _view([(c[3], c[4])] + near + list(extra), min_span=max(4.0, 1.3 * c[5]))


# ================================================================== sources

_MONTHS = dict(zip("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
                   "January February March April May June July August September October November December".split()))


def _source(res, *kinds, indicator=None):
    meta = geo.meta()["earth"]
    src = geo.population()["sources"]
    items = []
    if "places" in kinds:
        items.append(_note(T("Pays, villes et capitales : Natural Earth et GeoNames (CC BY 4.0) ; population des "
                             "villes : agglomération pour les grandes villes, commune pour les autres, sans date.")))
    if "pop" in kinds:
        m = re.search(r"Prospects\s+(\d{4})", src.get("population", ""))
        items.append(_note(T("Population : Nations unies, World Population Prospects %(y)s (variante médiane) ; "
                             "fourchette à 80 %% tirée des erreurs passées de ses projections (projet pib-mondial).",
                             y=m.group(1) if m else "")))
    if "gdp" in kinds:
        m = re.search(r"([a-zéû]+)\s+(\d{4})\)", src.get("pib", ""))
        edition = (f"{_MONTHS.get(m.group(1), m.group(1))} {m.group(2)}" if _en() else f"{m.group(1)} {m.group(2)}") \
            if m else ""
        items.append(_note(T("PIB : Banque mondiale, puis FMI (Perspectives de l'économie mondiale, %(e)s), puis OCDE "
                             "(scénario de long terme) ; fourchette à 80 %% tirée des erreurs passées des prévisions "
                             "du FMI (projet pib-mondial).", e=edition)))
    if indicator:
        items.append(_note(T("Indicateur : Our World in Data (CC BY 4.0), d'après %(s)s.", s=pick(re.sub(r"\s*;\s*", " ; ", indicator["source"]), indicator["source"]))))
    if "area" in kinds:
        items.append(_note(T("Superficie des terres, sans les lacs ni les fleuves : FAO, via la Banque mondiale et "
                             "Our World in Data (CC BY 4.0), valeurs de %(y)s.", y=geo.land_areas().get("annee", ""))))
    items.append(_note(T("Données synchronisées avec le projet Earth (github.com/fbastin/Earth, version %(c)s du %(d)s).",
                         c=meta.get("commit", "")[:7], d=meta.get("date", "")[:10])))
    res.add(T("Source"), items)


# ================================================================== reading the question

_YEAR = r"(?:\s*,?\s*(?:(?:en|in|pour|for)\s+)?(?P<y>\d{4}))?\s*\??\s*$"
_WORLD = {"monde", "mondiale", "mondial", "le monde", "terre", "la terre", "world", "the world", "earth", "global",
          "sur terre", "on earth"}


def _is_world(text):
    return any(geo.fold(c) in _WORLD for c in geo.candidates(text))


def _looks_like_name(text):
    return bool(re.fullmatch(r"[A-Za-zÀ-ÿ'’\- .,()]{2,60}", text.strip().rstrip("?").strip())) \
        and len(text.split()) <= 6 and not re.search(r"\b(?:qui|que|dont|si|if|which|that|with|avec)\b", text, re.I)


def _unknown(text):
    text = geo.candidates(text)[-1] if geo.candidates(text) else text
    raise ParseError(T("Lieu inconnu : « %(p)s ». Les données géographiques (projet Earth) couvrent %(n)s pays et "
                       "territoires et les villes d'au moins 15 000 habitants.", p=text.strip().rstrip("?").strip(),
                       n=len({c[0] for c in geo.places()["countries"]})))


def _place(text, prefer="country", strict=True):
    found = geo.find_place(text, _lang(), prefer)
    if found is None and strict and _looks_like_name(text):
        _unknown(text)
    return found


def _country(text, strict=True, res=None):
    """A country row for ``text``. With ``res``, a city stands for its country (national figures), with a note."""
    found = _place(text, "country", strict)
    if found is None:
        return None
    if found[0] == "city":
        if res is None:
            return None
        row = geo.places()["cities"][found[1]][2]
        res.geo_note = T("Ces chiffres sont nationaux : ce sont ceux du pays de %(c)s, %(p)s.",
                         c=geo.city_name(found[1], _lang()), p=geo.country_name(row, _lang()))
        return row
    return found[1]


def _national_note(res):
    """The note left by _country() when a city stood for its country, right after the main answer."""
    text = getattr(res, "geo_note", None)
    if text:
        res.add(T("Remarque"), _note(text))
        res.geo_note = None


def _year(m, lo, hi, default):
    y = m.group("y") if "y" in m.re.groupindex else None
    if y is None:
        return default, True
    y = int(y)
    if not lo <= y <= hi:
        raise ParseError(T("Les données vont de %(a)s à %(b)s.", a=lo, b=hi))
    return y, False


def _now_year(lo, hi):
    return min(max(_today().year, lo), hi)


# ================================================================== capitals

def _roles():
    return {"exec": T("siège du pouvoir exécutif"), "legis": T("siège du Parlement"),
            "judic": T("siège de la Cour suprême d'appel"), "const": T("capitale selon la Constitution"),
            "gov": T("siège du gouvernement"), "official": T("capitale officielle"),
            "economic": T("capitale économique"), "commercial": T("capitale commerciale"),
            "designated": T("nouvelle capitale désignée, en construction"), "admin": T("capitale administrative"),
            "royal": T("capitale royale et législative"), "pa": T("siège de l'Autorité palestinienne"),
            "saipan": T("siège du gouvernement, sur l'île de Saipan")}


def _capital_notes(iso):
    notes = {"ISR": T("Statut contesté : la plupart des ambassades sont à Tel Aviv."),
             "CHL": T("Le Congrès national siège à Valparaíso."),
             "TZA": T("Dar es Salam reste la capitale économique et le siège de nombreuses administrations."),
             "PSE": T("Jérusalem-Est est la capitale proclamée."),
             "ESH": T("Territoire au statut contesté : pas de capitale reconnue."),
             "HKG": T("Région administrative spéciale de la Chine."),
             "MAC": T("Région administrative spéciale de la Chine.")}
    return [notes[iso]] if iso in notes else []


_CAPITAL = [
    re.compile(r"^(?:quelle\s+est\s+|quelles\s+sont\s+|what\s+is\s+|what's\s+|what\s+are\s+)?(?:la\s+|les\s+|the\s+)?"
               r"capitale?s?(?:\s+city)?\s+(?P<p>.+?)\s*\??$", re.I),
    re.compile(r"^(?P<p>.+?)(?:['’]s)?\s+capital(?:\s+city)?\s*\??$", re.I),
]
_CAPITAL_OF = [
    re.compile(r"^(?P<c>.+?)\s+est(?:-elle|-il)?\s+(?:la\s+)?capitale\s+de\s+quel\s+pays\s*\??$", re.I),
    re.compile(r"^de\s+quel\s+pays\s+(?P<c>.+?)\s+est(?:-elle|-il)?\s+(?:la\s+)?capitale\s*\??$", re.I),
    re.compile(r"^quel\s+pays\s+a\s+(?:pour|comme)\s+capitale\s+(?P<c>.+?)\s*\??$", re.I),
    re.compile(r"^(?P<c>.+?)\s+is\s+the\s+capital\s+of\s+(?:which|what)\s+country\s*\??$", re.I),
    re.compile(r"^(?:which|what)\s+country\s+is\s+(?P<c>.+?)\s+the\s+capital\s+of\s*\??$", re.I),
    re.compile(r"^(?:which|what)\s+country\s+has\s+(?P<c>.+?)\s+as\s+(?:its\s+)?capital\s*\??$", re.I),
    re.compile(r"^(?P<c>.+?)\s+est(?:-elle|-il)?\s+(?:la\s+)?capitale\s+(?P<p>(?:de|du|des|d['’]).+?)\s*\??$", re.I),
    re.compile(r"^is\s+(?P<c>.+?)\s+the\s+capital\s+of\s+(?P<p>.+?)\s*\??$", re.I),
]


def _capital_pods(res, row, primary=True):
    lang = _lang()
    caps = geo.capitals(row)
    roles = _roles()
    cities = geo.places()["cities"]
    items = [_item(geo.city_name(i, lang), caption=roles.get(role) if role else None) for i, role in caps]
    if not caps:
        items.append(_note(T("Pas de capitale dans les données pour ce territoire.")))
    items += [_note(n) for n in _capital_notes(geo.iso_of(row))]
    res.add(T("Capitales") if len(caps) > 1 else T("Capitale"), items, primary=primary)
    return caps, [(cities[i][3], cities[i][4]) for i, _ in caps]


def _capital(text, res):
    for k, rx in enumerate(_CAPITAL):
        m = rx.match(text)
        if not m:
            continue
        found = _place(m.group("p"), "country", strict=k == 0)
        if found is None:
            return False
        if found[0] == "city":
            row = geo.places()["cities"][found[1]][2]
        else:
            row = found[1]
        name = geo.country_name(row, _lang())
        res.interpretation(rf"\text{{{_esc(T('capitale'))}}}\ (\text{{{_esc(name)}}})", f"{T('capitale')} ({name})")
        caps, coords = _capital_pods(res, row)
        if caps:
            i = caps[0][0]
            c = geo.places()["cities"][i]
            res.add(geo.city_name(i, _lang()), [_coords_item(c[3], c[4]),
                                                 _people_item(c[5], caption=T("population (agglomération)"))])
        points = [_city_point(i, main=j == 0) for j, (i, _r) in enumerate(caps)]
        if points:
            res.add(T("Carte"), _map(points, view=_country_view(row, coords), aria=name))
        _source(res, "places")
        return True
    return False


def _capital_reverse(text, res):
    lang = _lang()
    for rx in _CAPITAL_OF:
        m = rx.match(text)
        if not m or geo.fold(m.group("c")).split()[0] in ("quelle", "quel", "what", "which", "qui", "who"):
            continue
        i, _others = geo.find_city(m.group("c"))
        if i is None:
            if _looks_like_name(m.group("c")):
                _unknown(m.group("c"))
            return False
        city = geo.city_name(i, lang)
        row = geo.places()["cities"][i][2]
        country = geo.country_name(row, lang)
        cap = geo.capital_of(i)
        res.interpretation(rf"\text{{{_esc(city)}}}", city)
        asked = m.groupdict().get("p")
        if asked:
            target = _country(asked)
            if target is None:
                return False
            yes = cap is not None and geo.iso_of(cap[0]) == geo.iso_of(target)
            res.add(T("Résultat"), _item(pick("Oui", "Yes") if yes else pick("Non", "No")), primary=True)
            if not yes:
                _capital_pods(res, target, primary=False)
        elif cap is not None:
            res.add(T("Résultat"), _item(country, caption=_roles().get(cap[1]) if cap[1] else None), primary=True)
        else:
            res.add(T("Résultat"), _note(T("%(c)s n'est pas une capitale nationale ; c'est une ville de ce pays : %(p)s.",
                                           c=city, p=country)), primary=True)
            _capital_pods(res, row, primary=False)
        c = geo.places()["cities"][i]
        res.add(T("Carte"), _map([_city_point(i, main=True)], view=_country_view(row, [(c[3], c[4])]), aria=city))
        _source(res, "places")
        return True
    return False


# ================================================================== population

_POPULATION = [
    re.compile(r"^(?:quelle\s+est\s+|what\s+is\s+|what's\s+)?(?:la\s+|le\s+|the\s+)?(?:population(?:\s+totale|\s+total)?|"
               r"nombre\s+d['’]habitants|habitants|number\s+of\s+(?:inhabitants|people|residents))\s+"
               r"(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^combien\s+(?:y\s+a[- ]t[- ]il\s+)?(?:d['’]habitants|de\s+personnes|de\s+gens)\s+"
               r"(?:y\s+a[- ]t[- ]il\s+|vivent\s+|habitent\s+|compte\s+|a\s+)?(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^how\s+many\s+(?:people|inhabitants|residents)\s+(?:live\s+|lived\s+|are\s+there\s+|are\s+|does\s+|did\s+)?"
               r"(?P<p>.+?)(?:\s+have|\s+has)?" + _YEAR, re.I),
    re.compile(r"^(?:the\s+)?(?P<p>world|global)\s+population" + _YEAR, re.I),
    re.compile(r"^(?P<p>.+?)(?:['’]s)?\s+population" + _YEAR, re.I),
]


def _pop_plot(row):
    P = geo.population()["population"]
    s = geo.series(row, "pop")
    if not s:
        return None
    start, vals = s
    years = list(range(start, start + len(vals)))
    scale, unit = (1e6, pick("milliards", "billions")) if max(vals) >= 1e6 else (1e3, pick("millions", "millions"))
    main = [v / scale if v is not None else None for v in vals]
    series = [(rf"\text{{{_esc(T('estimations, puis projection'))}}}", main)]
    lo, hi = geo.series(row, "pop_bas"), geo.series(row, "pop_haut")
    if lo and hi:
        off = lo[0] - start
        pad = [None] * off
        series.append((rf"\text{{{_esc(T('fourchette à 80 % : bas'))}}}", pad + [v / scale if v else None for v in lo[1]]))
        series.append((rf"\text{{{_esc(T('fourchette à 80 % : haut'))}}}", pad + [v / scale if v else None for v in hi[1]]))
    plot = plotting.arrays_line_plot(rf"\text{{{_esc(T('année'))}}}", years, series)
    plot["aria"] = T("Population de %(a)s à %(b)s", a=P["debut"], b=P["fin"])
    return plot, unit


def _pop_rank(year):
    rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
    vals = [(geo.value(r, "pop", year), r) for r in rows]
    return sorted([(v, r) for v, r in vals if v is not None], reverse=True)


def _population_country(res, row, year, default):
    lang = _lang()
    P = geo.population()["population"]
    name = geo.country_name(row, lang)
    v = geo.value(row, "pop", year)
    if v is None:
        raise ParseError(T("Pas de population dans les données pour %(p)s.", p=name))
    res.interpretation(rf"\text{{{_esc(T('population'))}}}\ (\text{{{_esc(name)}}},\ {year})",
                       f"{T('population')} ({name}, {year})")
    observed = year <= P["observe_jusqua"]
    caption = T("estimation des Nations unies") if observed else T("projection des Nations unies (variante médiane)")
    items = [_people_item(v, caption=caption)]
    lo, hi = geo.value(row, "pop_bas", year), geo.value(row, "pop_haut", year)
    if lo and hi and not observed:
        items.append(_note(T("Fourchette à 80 %% : %(r)s.", r=_people_range(lo, hi))))
    res.add(T("Population (%(y)s)", y=year), items, primary=True)
    if default and not observed:
        last = P["observe_jusqua"]
        res.add(T("Dernière estimation (%(y)s)", y=last), _people_item(geo.value(row, "pop", last)))
    prev = geo.value(row, "pop", year - 1)
    if prev:
        d = v - prev
        res.add(T("Variation sur un an"), _note(T("%(p)s %% (%(n)s) par rapport à %(y)s.",
                                                    p=("+" if d >= 0 else "") + _num(100 * d / prev, 2),
                                                    n=("+" if d >= 0 else "-") + _people_text(abs(d)), y=year - 1)))
    ranking = _pop_rank(year)
    rank = next((k + 1 for k, (_v, r) in enumerate(ranking) if r == row), None)
    world = geo.value(None, "pop", year)
    lines = []
    if rank:
        lines.append(_note(T("%(k)s sur %(n)s pays et territoires.", k=_ordinal(rank), n=len(ranking))))
    if world:
        lines.append(_note(T("%(p)s %% de la population mondiale.", p=_num(100 * v / world, 2))))
    res.add(T("Rang mondial"), lines)
    plot = _pop_plot(row)
    if plot:
        res.add(T("Évolution, en %(u)s d'habitants", u=plot[1]), plot[0])


def _population_world(res, year, default):
    P = geo.population()["population"]
    v = geo.value(None, "pop", year)
    res.interpretation(rf"\text{{{_esc(T('population mondiale'))}}}\ ({year})", f"{T('population mondiale')} ({year})")
    observed = year <= P["observe_jusqua"]
    caption = T("estimation des Nations unies") if observed else T("projection des Nations unies (variante médiane)")
    res.add(T("Population (%(y)s)", y=year), _people_item(v, caption=caption), primary=True)
    if default and not observed:
        last = P["observe_jusqua"]
        res.add(T("Dernière estimation (%(y)s)", y=last), _people_item(geo.value(None, "pop", last)))
    prev = geo.value(None, "pop", year - 1)
    if prev:
        d = v - prev
        res.add(T("Variation sur un an"), _note(T("%(p)s %% (%(n)s) par rapport à %(y)s.",
                                                    p=("+" if d >= 0 else "") + _num(100 * d / prev, 2),
                                                    n=("+" if d >= 0 else "-") + _people_text(abs(d)), y=year - 1)))
    plot = _pop_plot(None)
    if plot:
        res.add(T("Évolution, en %(u)s d'habitants", u=plot[1]), plot[0])


def _city_rank(i):
    cities = geo.places()["cities"]
    row = cities[i][2]
    pool = sorted((c[5] for c in cities if c[2] == row), reverse=True)
    return pool.index(cities[i][5]) + 1, len(pool)


def _population_city(res, i, others, year_given):
    lang = _lang()
    c = geo.places()["cities"][i]
    city = geo.city_name(i, lang)
    country = geo.country_name(c[2], lang)
    res.interpretation(rf"\text{{{_esc(T('population'))}}}\ (\text{{{_esc(city)}}},\ \text{{{_esc(country)}}})",
                       f"{T('population')} ({city}, {country})")
    items = [_people_item(c[5])]
    if year_given:
        items.append(_note(T("Les villes n'ont qu'un chiffre, sans date : l'année demandée n'est pas prise en compte.")))
    res.add(T("Population"), items, primary=True)
    k, n = _city_rank(i)
    res.add(T("Rang dans le pays"), _note(T("%(k)s sur %(n)s villes d'au moins 15 000 habitants (%(p)s).",
                                            k=_ordinal(k), n=n, p=country)))
    _homonyms(res, others)
    res.add(T("Carte"), _map([_city_point(i, main=True)], view=_view([(c[3], c[4])], 10), aria=city))
    _source(res, "places")


def _population(text, res):
    for k, rx in enumerate(_POPULATION):
        m = rx.match(text)
        if not m:
            continue
        P = geo.population()["population"]
        year, default = _year(m, P["debut"], P["fin"], _now_year(P["debut"], P["fin"]))
        p = m.group("p")
        if _is_world(p):
            res.volatile = res.volatile or default
            _population_world(res, year, default)
            _source(res, "pop")
            return True
        found = _place(p, "country", strict=k < 3)
        if found is None:
            return False
        if found[0] == "country":
            res.volatile = res.volatile or default
            row = found[1]
            if not geo.has_national_figures(row):
                raise ParseError(T("Pas de population dans les données pour %(p)s.", p=geo.country_name(row, _lang())))
            _population_country(res, row, year, default)
            _source(res, "pop")
        else:
            _population_city(res, found[1], found[2], not default)
        return True
    return False


# ================================================================== rankings

_CONT = r"(?:afrique|africa|europe|asie|asia|oc[ée]anie|oceania|am[ée]rique(?:\s+du\s+(?:nord|sud))?|am[ée]riques|americas|(?:north|south)\s+america|antarctique|antarctica)"
_RANK_COUNTRIES = [
    re.compile(r"^(?:quels\s+sont\s+)?(?:les\s+)?(?:(?P<n>\d+)\s+)?pays\s+(?:les\s+)?(?P<w>plus|moins)\s+"
               r"(?P<k>dens[ée]ment\s+peupl[ée]s|peupl[ée]s|riches|pauvres|denses|grands|vastes|[ée]tendus|petits)(?:\s+du\s+monde|\s+(?:d['’]\s*|de\s+l['’]\s*|du\s+|des\s+|en\s+)(?P<c>" + _CONT + r"))?"
               + _YEAR, re.I),
    re.compile(r"^(?:quels\s+sont\s+)?(?:les\s+)?(?:(?P<n>\d+)\s+)?plus\s+(?P<k>grands|vastes|petits)\s+pays"
               r"(?:\s+du\s+monde|\s+(?:d['’]\s*|de\s+l['’]\s*|du\s+|des\s+|en\s+)(?P<c>" + _CONT + r"))?" + _YEAR, re.I),
    re.compile(r"^(?:what\s+are\s+)?(?:the\s+)?(?:(?P<n>\d+)\s+)?(?P<w>most|least)\s+(?P<k>densely\s+populated|populous|populated|dense)\s+"
               r"countries(?:\s+in\s+the\s+world|\s+(?:in|of)\s+(?:the\s+)?(?P<c>" + _CONT + r"))?" + _YEAR, re.I),
    re.compile(r"^(?:what\s+are\s+)?(?:the\s+)?(?:(?P<n>\d+)\s+)?(?P<k>richest|poorest|largest|biggest|smallest)\s+countries"
               r"(?:\s+in\s+the\s+world|\s+(?:in|of)\s+(?:the\s+)?(?P<c>" + _CONT + r"))?" + _YEAR, re.I),
    re.compile(r"^(?:le\s+)?classement\s+des\s+pays\s+(?:par|selon\s+(?:la|leur))\s+"
               r"(?P<k>population|pib|superficie|densit[ée](?:\s+de\s+population)?)" + _YEAR, re.I),
    re.compile(r"^(?:the\s+)?(?:ranking\s+of\s+)?countries\s+by\s+"
               r"(?P<k>population\s+density|population|gdp(?:\s+per\s+capita)?|(?:land\s+)?area|size|density)" + _YEAR, re.I),
]
_RANK_CITIES = [
    re.compile(r"^(?:quelles\s+sont\s+)?(?:les\s+)?(?:(?P<n>\d+)\s+)?(?:plus\s+grandes\s+villes|"
               r"villes\s+les\s+plus\s+(?:peupl[ée]es|grandes)|grandes\s+villes)(?:\s+(?P<p>.+?))?\s*\??$", re.I),
    re.compile(r"^(?:what\s+are\s+)?(?:the\s+)?(?:(?P<n>\d+)\s+)?(?:largest|biggest|most\s+populous|major)\s+cities"
               r"(?:\s+(?P<p>.+?))?\s*\??$", re.I),
]


def _count(m):
    n = int(m.group("n")) if m.groupdict().get("n") else 10
    if not 1 <= n <= 30:
        raise ParseError(T("Un classement va de 1 à 30 lieux."))
    return n


def _ranking(text, res):
    lang = _lang()
    for rx in _RANK_COUNTRIES:
        m = rx.match(text)
        if not m:
            continue
        kind = m.group("k").lower()
        w = (m.groupdict().get("w") or "").lower()
        n = _count(m)
        gdp = kind in ("riches", "pauvres", "richest", "poorest") or kind.startswith(("pib", "gdp"))
        dens = "dens" in kind
        size = not dens and kind.startswith(("grand", "vast", "étendu", "etendu", "petit", "larg", "big", "small",
                                             "superficie", "area", "land", "size"))
        asc = (w in ("moins", "least")) != (kind in ("pauvres", "poorest", "petits", "smallest"))
        if size:
            if not geo.land_areas():
                return False
            year, default = geo.land_areas()["annee"], False
        else:
            meta = geo.population()["pib" if gdp else "population"]
            year, default = _year(m, meta["debut"], meta["fin"], _now_year(meta["debut"], meta["fin"]))
        res.volatile = res.volatile or default
        rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
        cont = geo.continent_codes(m.group("c")) if m.groupdict().get("c") else None
        if cont:
            rows = [r for r in rows if geo.CONTINENT_OF.get(geo.iso_of(r)) in cont]
            cname = geo.CONTINENT_NAMES["AM" if cont == {"NA", "SA"} else next(iter(cont))][0 if lang == "fr" else 1]
        if size:
            vals = [(geo.area(r), r) for r in rows]
        elif dens:
            vals = [(geo.density(r, year), r) for r in rows]
        else:
            vals = [(geo.value(r, "pib" if gdp else "pop", year), r) for r in rows]
        missing = _missing_areas(rows, asc) if size or dens else None
        vals = sorted([(v, r) for v, r in vals if v is not None], reverse=not asc)[:n]
        if size:
            title = T("Pays et territoires les plus petits (%(y)s)", y=year) if asc else \
                T("Pays les plus vastes (%(y)s)", y=year)
        elif dens:
            title = T("Pays et territoires les moins densément peuplés (%(y)s)", y=year) if asc else \
                T("Pays et territoires les plus densément peuplés (%(y)s)", y=year)
        elif gdp:
            title = T("PIB par habitant le plus faible (%(y)s)", y=year) if asc else \
                T("PIB par habitant le plus élevé (%(y)s)", y=year)
        else:
            title = T("Pays et territoires les moins peuplés (%(y)s)", y=year) if asc else \
                T("Pays les plus peuplés (%(y)s)", y=year)
        if cont:
            title = f"{title[:title.rindex('(')].rstrip()} — {cname} ({year})"
        res.interpretation(rf"\text{{{_esc(title)}}}", title)
        fmt = _km2 if size else _dens if dens else _dollars if gdp else _people_text
        items = [_note(f"{k + 1}. {geo.country_name(r, lang)} — {fmt(v)}") for k, (v, r) in enumerate(vals)]
        if gdp:
            items.append(_note(T("En dollars internationaux constants de 2021, à parité de pouvoir d'achat.")))
        if size:
            items.append(_note(T("Superficie des terres, sans les lacs ni les fleuves (FAO).")))
        if dens:
            items.append(_note(T("Habitants par km² de terres, sans les lacs ni les fleuves.")))
        if missing:
            items.append(missing)
        res.add(title, items, primary=True)
        countries = geo.places()["countries"]
        points = [{"lat": countries[r][3], "lon": countries[r][4], "label": f"{k + 1}. {geo.country_name(r, lang)}",
                   "main": k == 0} for k, (_v, r) in enumerate(vals)]
        res.add(T("Carte"), _map(points, aria=title))
        _source(res, *(["area"] if size else ["pop", "area"] if dens else ["gdp" if gdp else "pop"]))
        return True
    for rx in _RANK_CITIES:
        m = rx.match(text)
        if not m:
            continue
        n = _count(m)
        p = m.group("p")
        row = None
        if p and not _is_world(p):
            row = _country(p)
            if row is None:
                return False
        found = geo.largest_cities(row, n)
        cities = geo.places()["cities"]
        if row is None:
            title = T("Plus grandes villes du monde")
            items = [_note(f"{k + 1}. {geo.city_name(i, lang)} ({geo.country_name(cities[i][2], lang)}) — "
                           f"{_people_text(cities[i][5])}") for k, i in enumerate(found)]
        else:
            title = T("Plus grandes villes (%(p)s)", p=geo.country_name(row, lang))
            items = [_note(f"{k + 1}. {geo.city_name(i, lang)} — {_people_text(cities[i][5])}")
                     for k, i in enumerate(found)]
        res.interpretation(rf"\text{{{_esc(title)}}}", title)
        items.append(_note(T("Agglomérations pour les grandes villes (Natural Earth), communes pour les autres "
                             "(GeoNames) : les chiffres ne sont pas datés.")))
        res.add(title, items, primary=True)
        points = [dict(_city_point(i, main=k == 0), label=f"{k + 1}. {geo.city_name(i, lang)}")
                  for k, i in enumerate(found)]
        view = _country_view(row, [(cities[i][3], cities[i][4]) for i in found]) if row is not None else None
        res.add(T("Carte"), _map(points, view=view, aria=title))
        _source(res, "places")
        return True
    return False


# ================================================================== where, coordinates

_WHERE = [
    re.compile(r"^o[uù]\s+(?:se\s+trouve|est|se\s+situe|sont|se\s+trouvent)(?:[- ]t[- ](?:il|elle))?\s+(?P<p>.+?)\s*\??$",
               re.I),
    re.compile(r"^(?:quelles\s+sont\s+)?(?:les\s+)?(?:la\s+)?(?P<k>coordonn[ée]es|localisation|latitude|longitude)"
               r"(?:\s+g[ée]ographiques|\s+gps)?\s+(?P<p>.+?)\s*\??$", re.I),
    re.compile(r"^where\s+(?:is|are)\s+(?P<p>.+?)(?:\s+located)?\s*\??$", re.I),
    re.compile(r"^(?:what\s+(?:is|are)\s+)?(?:the\s+)?(?:gps\s+|geographic(?:al)?\s+)?(?P<k>coordinates|location|latitude|"
               r"longitude)\s+(?:of\s+)?(?P<p>.+?)\s*\??$", re.I),
    re.compile(r"^(?P<p>.+?)\s+(?P<k>coordinates|latitude|longitude)\s*\??$", re.I),
]


def _homonyms(res, others):
    if not others:
        return
    lang = _lang()
    cities = geo.places()["cities"]
    res.add(T("Autres villes du même nom"),
            [_note(f"{geo.city_name(j, lang)} ({', '.join(x for x in (geo.admin_name(j, lang), geo.country_name(cities[j][2], lang)) if x)}) — "
                   f"{_people_text(cities[j][5])}") for j in others[:6]])


def _city_facts(res, i, primary=False):
    lang = _lang()
    c = geo.places()["cities"][i]
    items = [_item(geo.country_name(c[2], lang), caption=T("pays"))]
    region = geo.admin_name(i, lang)
    if region:
        items.append(_item(region, caption=T("région")))
    cap = geo.capital_of(i)
    if cap is not None:
        role = _roles().get(cap[1]) if cap[1] else None
        items.append(_note(T("Capitale du pays") + (f" ({role})" if role else "") + "."))
    items.append(_people_item(c[5], caption=T("population (agglomération ou commune)")))
    res.add(T("Ville"), items, primary=primary)


def _where(text, res):
    lang = _lang()
    for k, rx in enumerate(_WHERE):
        m = rx.match(text)
        if not m:
            continue
        what = (m.groupdict().get("k") or "").lower()
        found = _place(m.group("p"), "country", strict=k in (0, 2))
        if found is None:
            return False
        if found[0] == "city":
            i, others = found[1], found[2]
            c = geo.places()["cities"][i]
            name = geo.city_name(i, lang)
            country = geo.country_name(c[2], lang)
            lat, lon = c[3], c[4]
            res.interpretation(rf"\text{{{_esc(name)}}}\ (\text{{{_esc(country)}}})", f"{name} ({country})")
        else:
            row = found[1]
            c = geo.places()["countries"][row]
            name = geo.country_name(row, lang)
            lat, lon = c[3], c[4]
            res.interpretation(rf"\text{{{_esc(name)}}}", name)
        if what == "latitude":
            res.add(T("Latitude"), {"latex": rf"{_lnum(lat, 2)}^\circ", "text": f"{_num(lat, 2)}°",
                                    "caption": _dms(lat, "N", "S")}, primary=True)
        elif what == "longitude":
            w = pick("O", "W")
            res.add(T("Longitude"), {"latex": rf"{_lnum(lon, 2)}^\circ", "text": f"{_num(lon, 2)}°",
                                     "caption": _dms(lon, "E", w)}, primary=True)
        else:
            caption = None if found[0] == "city" else T("centre approximatif du pays")
            it = _coords_item(lat, lon)
            if caption:
                it["caption"] = caption + " — " + it["caption"]
            res.add(T("Coordonnées"), it, primary=True)
        if found[0] == "city":
            _city_facts(res, found[1])
            res.add(T("Carte"), _map([_city_point(found[1], main=True)], view=_view([(lat, lon)], 12), aria=name))
            _homonyms(res, found[2])
        else:
            caps, coords = _capital_pods(res, row, primary=False)
            points = [_city_point(i, main=True) for i, _r in caps[:1]]
            if not points:
                points = [{"lat": lat, "lon": lon, "label": name, "main": True}]
            res.add(T("Carte"), _map(points, view=_country_view(row, coords), aria=name))
        _source(res, "places")
        return True
    return False


# ================================================================== distances

_DIST_START = [
    re.compile(r"^(?:quelle\s+est\s+la\s+|la\s+)?distance\s+(?:[àa]\s+vol\s+d['’]oiseau\s+|orthodromique\s+)?"
               r"(?:entre\s+)?(?P<r>.+?)\s*\??$", re.I),
    re.compile(r"^(?:what\s+is\s+the\s+|the\s+)?(?:great[- ]circle\s+|flight\s+|air\s+)?distance\s+(?:between\s+|from\s+)?"
               r"(?P<r>.+?)\s*\??$", re.I),
    re.compile(r"^how\s+far\s+(?:is\s+it\s+|is\s+|are\s+)?(?:from\s+)?(?P<r>.+?)\s*\??$", re.I),
    re.compile(r"^[àa]\s+quelle\s+distance\s+(?:se\s+trouve|est|sont|se\s+trouvent)\s+(?P<r>.+?)\s*\??$", re.I),
]
_DIST_SEP = re.compile(r"\s+(?:et|and|to|from|[àa]|jusqu['’][àa]|de|du|des|d['’])\s*(?=\S)|\s*[-–—]\s+|\s+[-–—]\s*", re.I)


def _resolve_for_distance(text):
    if not _looks_like_name(text):
        return None
    found = geo.find_place(text, _lang(), "city")
    if found is None:
        return None
    if found[0] == "city":
        c = geo.places()["cities"][found[1]]
        return {"lat": c[3], "lon": c[4], "label": geo.city_name(found[1], _lang()), "city": found[1],
                "country": geo.country_name(c[2], _lang())}
    c = geo.places()["countries"][found[1]]
    return {"lat": c[3], "lon": c[4], "label": geo.country_name(found[1], _lang()), "city": None}


def _split_two(rest):
    """Two places in ``rest``, split at « et », « à », « - »…, or at a space for « distance Paris Tokyo »."""
    rest = re.sub(r"^(?:de|du|des|d['’]|from|between|entre)\s*", "", rest.strip(), flags=re.I)
    cuts = [(m.start(), m.end()) for m in _DIST_SEP.finditer(rest)]
    cuts += [(m.start(), m.end()) for m in re.finditer(r"\s+", rest)]
    for a, b in cuts:
        left, right = rest[:a].strip(), rest[b:].strip()
        if not left or not right:
            continue
        pa, pb = _resolve_for_distance(left), _resolve_for_distance(right)
        if pa and pb:
            return pa, pb
    return None


def _distance_steps(a, b, d):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dlon = (b["lon"] - a["lon"] + 180) % 360 - 180
    dp, dl = p2 - p1, math.radians(dlon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    c = 2 * math.asin(min(1.0, math.sqrt(h)))
    R = _lnum(geo.R_EARTH_KM, 4)
    return [
        st.Step(T("Formule de haversine, sur une sphère de rayon moyen R = %(r)s km (celui qu'utilise Earth) :",
                  r=_num(geo.R_EARTH_KM, 4)),
                r"d = 2R\arcsin\sqrt{h},\quad h = \sin^2\frac{\Delta\varphi}{2} + \cos\varphi_1\cos\varphi_2\,\sin^2\frac{\Delta\lambda}{2}"),
        st.Step(T("Latitudes φ et longitudes λ des deux lieux, en degrés :"),
                rf"\varphi_1 = {_lnum(a['lat'], 2)},\ \lambda_1 = {_lnum(a['lon'], 2)},\ "
                rf"\varphi_2 = {_lnum(b['lat'], 2)},\ \lambda_2 = {_lnum(b['lon'], 2)}"),
        st.Step(T("Écarts de latitude et de longitude :"),
                rf"\Delta\varphi = {_lnum(b['lat'] - a['lat'], 2)}^\circ,\quad \Delta\lambda = {_lnum(dlon, 2)}^\circ"),
        st.Step(T("Quantité sous la racine :"), rf"h = {_lnum(h, 6)}"),
        st.Step(T("Angle au centre de la Terre :"),
                rf"\theta = 2\arcsin\sqrt{{h}} = {_lnum(c, 6)}\ \text{{rad}} = {_lnum(math.degrees(c), 2)}^\circ"),
        st.Step(T("Distance :"), rf"d = R\,\theta = {R} \times {_lnum(c, 6)} \approx {_lnum(d, 0)}\ \text{{km}}"),
    ]


def _distance(text, res):
    for rx in _DIST_START:
        m = rx.match(text)
        if not m:
            continue
        pair = _split_two(m.group("r"))
        if not pair:
            return False
        a, b = pair
        d, _h = geo.haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
        bearing = geo.bearing_deg(a["lat"], a["lon"], b["lat"], b["lon"])
        res.interpretation(rf"\text{{{_esc(T('distance'))}}}\ (\text{{{_esc(a['label'])}}},\ \text{{{_esc(b['label'])}}})",
                           f"{T('distance')} ({a['label']}, {b['label']})")
        rounded = round(d, -1) if d >= 1000 else round(d)
        pod = res.add(T("Distance à vol d'oiseau"),
                      {"latex": rf"\approx {_lnum(rounded)}\ \text{{km}}", "text": f"≈ {_num(rounded)} km",
                       "caption": T("le long d'un grand cercle (orthodromie), sur une Terre sphérique")}, primary=True)
        res.attach_steps(pod, lambda: _distance_steps(a, b, d))
        res.add(T("Autres unités"), [
            {"latex": rf"\approx {_lnum(round(d / 1.609344))}\ \text{{{_esc(pick('milles', 'miles'))}}}",
             "text": f"≈ {_num(round(d / 1.609344))} {pick('milles', 'miles')}"},
            {"latex": rf"\approx {_lnum(round(d / 1.852))}\ \text{{{_esc(pick('milles marins', 'nautical miles'))}}}",
             "text": f"≈ {_num(round(d / 1.852))} {pick('milles marins', 'nautical miles')}"},
            _note(T("%(p)s %% du tour de la Terre (%(c)s km).", p=_num(100 * d / (2 * math.pi * geo.R_EARTH_KM), 1),
                    c=_num(2 * math.pi * geo.R_EARTH_KM))),
        ])
        res.add(T("Cap initial"), {"latex": rf"{_lnum(bearing, 0)}^\circ\ (\text{{{_compass(bearing)}}})",
                                   "text": f"{_num(bearing, 0)}° ({_compass(bearing)})",
                                   "caption": T("direction à prendre au départ, comptée depuis le nord")})
        places = []
        for p in (a, b):
            label = f"{p['label']} ({p['country']})" if p["city"] is not None else p["label"]
            it = _coords_item(p["lat"], p["lon"])
            it["caption"] = label + (" — " + T("centre approximatif du pays") if p["city"] is None else "")
            places.append(it)
        res.add(T("Lieux"), places)
        lons, lats = geo.great_circle(a["lat"], a["lon"], b["lat"], b["lon"])
        pts = [{"lat": p["lat"], "lon": p["lon"], "label": p["label"], "main": True} for p in (a, b)]
        view = _view([(p["lat"], p["lon"]) for p in (a, b)] + list(zip(lats, lons)), min_span=8)
        res.add(T("Carte"), _map(pts, routes=[{"lon": lons, "lat": lats}], view=view,
                                 aria=f"{a['label']} — {b['label']}"))
        _source(res, "places")
        return True
    return False


# ================================================================== GDP

_GDP = [
    re.compile(r"^(?:quel\s+est\s+)?(?:le\s+)?(?:pib|produit\s+int[ée]rieur\s+brut)\s*(?P<pc>par\s+habitant|/\s*habitant|"
               r"par\s+t[eê]te)?\s+(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^(?:what\s+is\s+)?(?:the\s+)?(?:gdp|gross\s+domestic\s+product)\s*(?P<pc>per\s+(?:capita|head|person))?\s+"
               r"(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^(?P<p>.+?)(?:['’]s)?\s+gdp\s*(?P<pc>per\s+(?:capita|head|person))?" + _YEAR, re.I),
]


def _gdp(text, res):
    lang = _lang()
    for k, rx in enumerate(_GDP):
        m = rx.match(text)
        if not m:
            continue
        p = m.group("p")
        if _is_world(p):
            raise ParseError(T("Les données d'Earth n'ont pas de PIB mondial, seulement celui de chaque pays."))
        row = _country(p, strict=k < 2, res=res)
        if row is None:
            return False
        G = geo.population()["pib"]
        year, default = _year(m, G["debut"], G["fin"], _now_year(G["debut"], G["fin"]))
        res.volatile = res.volatile or default
        name = geo.country_name(row, lang)
        v = geo.value(row, "pib", year)
        if v is None:
            raise ParseError(T("Pas de PIB dans les données pour %(p)s.", p=name))
        per_capita = bool(m.group("pc"))
        observed = year <= G["observe_jusqua"]
        if observed:
            status = T("valeur observée (Banque mondiale)")
        elif year <= G["horizon_fmi"]:
            status = T("prévision du FMI")
        else:
            status = T("projection de long terme (OCDE)")
        label = T("PIB par habitant") if per_capita else T("PIB")
        res.interpretation(rf"\text{{{_esc(label)}}}\ (\text{{{_esc(name)}}},\ {year})", f"{label} ({name}, {year})")
        unit = T("dollars internationaux constants de 2021, à parité de pouvoir d'achat")
        lo, hi = geo.value(row, "pib_bas", year), geo.value(row, "pib_haut", year)
        if per_capita:
            items = [_item(_dollars(v), caption=f"{status} — {unit}")]
            if lo and hi and not observed:
                items.append(_note(T("Fourchette à 80 %% : %(r)s.", r=T("de %(a)s à %(b)s", a=_dollars(lo), b=_dollars(hi)))))
            res.add(T("PIB par habitant (%(y)s)", y=year), items, primary=True)
        else:
            pop = geo.value(row, "pop", year)
            if pop is None:
                raise ParseError(T("Pas de population dans les données pour %(p)s.", p=name))
            total = v * pop * 1000
            items = [_item(_big_dollars(total), caption=f"{status} — {unit}"),
                     _note(T("PIB par habitant × population : %(g)s × %(p)s.", g=_dollars(v), p=_people_text(pop)))]
            if lo and hi and not observed:
                items.append(_note(T("Fourchette à 80 %% : %(r)s.", r=T("de %(a)s à %(b)s", a=_big_dollars(lo * pop * 1000),
                                                                         b=_big_dollars(hi * pop * 1000)))))
            res.add(T("PIB (%(y)s)", y=year), items, primary=True)
        _national_note(res)
        if default and not observed:
            last = G["observe_jusqua"]
            lv = geo.value(row, "pib", last)
            if lv is not None:
                res.add(T("Dernière valeur observée (%(y)s)", y=last), _item(_dollars(lv), caption=T("PIB par habitant")))
        rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
        vals = sorted([(x, r) for x, r in ((geo.value(r, "pib", year), r) for r in rows) if x is not None], reverse=True)
        rank = next((j + 1 for j, (_x, r) in enumerate(vals) if r == row), None)
        if rank:
            res.add(T("Rang mondial"), _note(T("%(k)s PIB par habitant sur %(n)s pays et territoires.",
                                               k=_ordinal(rank), n=len(vals))))
        s = geo.series(row, "pib")
        if s:
            start, values = s
            years = list(range(start, start + len(values)))
            series = [(rf"\text{{{_esc(T('observations, puis prévisions'))}}}", values)]
            blo, bhi = geo.series(row, "pib_bas"), geo.series(row, "pib_haut")
            if blo and bhi:
                pad = [None] * (blo[0] - start)
                series.append((rf"\text{{{_esc(T('fourchette à 80 % : bas'))}}}", pad + blo[1]))
                series.append((rf"\text{{{_esc(T('fourchette à 80 % : haut'))}}}", pad + bhi[1]))
            plot = plotting.arrays_line_plot(rf"\text{{{_esc(T('année'))}}}", years, series)
            plot["aria"] = T("PIB par habitant")
            res.add(T("PIB par habitant, en dollars"), plot)
        _source(res, "gdp", "pop")
        return True
    return False


# ================================================================== indicators (Our World in Data, as in Earth)

def _indicator_texts():
    """Name, unit and note of each indicator: Earth's own wording."""
    return {
        "fert": (T("Enfants par femme"), T("enfants par femme"),
                 T("Nombre moyen d'enfants qu'aurait une femme au cours de sa vie avec les taux de natalité de "
                   "l'année. Autour de 2,1, une génération remplace la précédente."), 2),
        "life": (T("Espérance de vie à la naissance"), T("ans"),
                 T("Nombre d'années que vivrait en moyenne un nouveau-né si les risques de décès de l'année restaient "
                   "les mêmes toute sa vie."), 1),
        "co2": (T("Émissions de CO₂ par habitant"), T("tonnes par an"),
                T("CO₂ émis par la combustion du charbon, du pétrole et du gaz et par l'industrie, divisé par le "
                  "nombre d'habitants. Le déboisement n'est pas compté, ni le CO₂ des produits importés."), 2),
        "urban": (T("Part de la population qui vit en ville"), "%",
                  T("Chaque pays définit lui-même ce qu'il appelle une ville : les comparaisons entre pays sont "
                    "approximatives."), 1),
    }


_IND_WORDS = [
    ("life", r"esp[ée]rance\s+de\s+vie(?:\s+[àa]\s+la\s+naissance)?|life\s+expectancy(?:\s+at\s+birth)?"),
    ("fert", r"(?:taux\s+de\s+|indice\s+(?:synth[ée]tique\s+)?de\s+)?f[ée]condit[ée]|nombre\s+(?:moyen\s+)?d['’]enfants\s+"
             r"par\s+femme|enfants\s+par\s+femme|(?:total\s+)?fertility(?:\s+rate)?|(?:births|children)\s+per\s+woman"),
    ("co2", r"(?:[ée]missions?\s+de\s+)?co\s*[2₂](?:\s+[ée]mis)?(?:\s+par\s+(?:habitant|personne|t[eê]te))?|"
            r"co\s*[2₂](?:\s+emissions)?(?:\s+per\s+(?:capita|person|head))?"),
    ("urban", r"taux\s+d['’]urbanisation|population\s+urbaine|part\s+(?:de\s+la\s+population\s+)?urbaine|"
              r"urbani[sz]ation(?:\s+rate)?|urban\s+population(?:\s+share)?|share\s+of\s+(?:the\s+)?urban\s+population"),
]


def _indicator(text, res):
    lang = _lang()
    for key, words in _IND_WORDS:
        m = (re.match(r"^(?:quelle\s+est\s+|quel\s+est\s+|what\s+is\s+|what's\s+)?(?:l['’]\s*|le\s+|la\s+|les\s+|the\s+)?"
                      rf"(?:{words})\s+(?P<p>(?:(?:de|du|des|d['’]|en|au|aux|[àa]|dans|in|of|for)\b.+?|"
                      r"mondiale?|dans\s+le\s+monde))" + _YEAR, text, re.I)
             or re.match(r"^(?:the\s+)?(?P<p>world|global)\s+(?:" + words + ")" + _YEAR, text, re.I)
             or re.match(r"^(?P<p>.+?)(?:['’]s)?\s+(?:" + words + ")" + _YEAR, text, re.I))
        if not m:
            continue
        p = m.group("p")
        world = _is_world(p)
        row = None
        if not world:
            row = _country(p, strict=not text.lower().startswith(p.lower()), res=res)
            if row is None:
                return False
        ind = geo.indicators()[key]
        data = geo.indicator(row, key)
        title, unit, definition, dec = _indicator_texts()[key]
        name = T("monde") if world else geo.country_name(row, lang)
        if not data:
            raise ParseError(T("Pas de données pour cet indicateur et ce lieu."))
        start, values = data
        year, _default = _year(m, ind["debut"], ind["fin"], None)
        got = geo.latest(start, values, year)
        if got is None:
            raise ParseError(T("Pas de valeur pour %(y)s dans les données.", y=year))
        y, v = got
        res.interpretation(rf"\text{{{_esc(title)}}}\ (\text{{{_esc(name)}}},\ {y})", f"{title} ({name}, {y})")
        sep = pick("\u202f", "") if unit == "%" else " "
        unit_tex = pick(r"\,\%", r"\%") if unit == "%" else r"\ \text{" + _esc(unit) + "}"
        res.add(f"{title} ({y})", {"latex": _lnum(v, dec) + unit_tex, "text": f"{_num(v, dec)}{sep}{unit}"}, primary=True)
        _national_note(res)
        res.add(T("Définition"), _note(definition))
        if not world:
            rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
            vals = []
            for r in rows:
                d = geo.indicator(r, key)
                if d and 0 <= y - d[0] < len(d[1]) and d[1][y - d[0]] is not None:
                    vals.append((d[1][y - d[0]], r))
            vals.sort(reverse=True)
            rank = next((j + 1 for j, (_x, r) in enumerate(vals) if r == row), None)
            wd = geo.indicator(None, key)
            lines = []
            if rank:
                lines.append(_note(T("%(k)s sur %(n)s pays et territoires, de la valeur la plus élevée à la plus faible.",
                                     k=_ordinal(rank), n=len(vals))))
            if wd:
                wv = geo.latest(wd[0], wd[1], y)
                if wv:
                    lines.append(_note(T("Moyenne mondiale en %(y)s : %(v)s.", y=y,
                                         v=f"{_num(wv[1], dec)}{sep}{unit}")))
            res.add(T("Comparaison"), lines)
        years = list(range(start, start + len(values)))
        plot = plotting.arrays_line_plot(rf"\text{{{_esc(T('année'))}}}", years, [(rf"\text{{{_esc(name)}}}", values)])
        plot["aria"] = title
        res.add(T("Évolution, %(a)s-%(b)s", a=years[0], b=years[-1]), plot)
        _source(res, indicator=ind)
        return True
    return False


# ================================================================== cards for a bare name

def _country_card(res, row):
    lang = _lang()
    name = geo.country_name(row, lang)
    res.interpretation(rf"\text{{{_esc(name)}}}", f"{name} ({T('pays')})")
    P = geo.population()["population"]
    year = _now_year(P["debut"], P["fin"])
    res.volatile = True
    v = geo.value(row, "pop", year)
    kinds = ["places"]
    if v is not None:
        items = [_people_item(v, caption=T("projection des Nations unies (variante médiane)")
                              if year > P["observe_jusqua"] else T("estimation des Nations unies"))]
        lo, hi = geo.value(row, "pop_bas", year), geo.value(row, "pop_haut", year)
        if lo and hi:
            items.append(_note(T("Fourchette à 80 %% : %(r)s.", r=_people_range(lo, hi))))
        res.add(T("Population (%(y)s)", y=year), items, primary=True)
        kinds.append("pop")
    caps, coords = _capital_pods(res, row, primary=v is None)
    G = geo.population()["pib"]
    g = geo.value(row, "pib", G["observe_jusqua"])
    facts = []
    if g is not None:
        facts.append(_note(T("PIB par habitant (%(y)s) : %(v)s (dollars de 2021, à parité de pouvoir d'achat).",
                             y=G["observe_jusqua"], v=_dollars(g))))
        kinds.append("gdp")
    a = geo.area(row)
    if a:
        facts.append(_note(T("Superficie des terres : %(v)s.", v=_km2(a))))
        kinds.append("area")
        dn = geo.density(row, year)
        if dn is not None:
            facts.append(_note(T("Densité (%(y)s) : %(v)s.", y=year, v=_dens(dn))))
    for key, (title, unit, _d, dec) in _indicator_texts().items():
        d = geo.indicator(row, key)
        got = geo.latest(*d) if d else None
        if got:
            shown = "" if unit.lower() == title.lower() else unit
            facts.append(_note(T("%(t)s (%(y)s) : %(v)s", t=title, y=got[0],
                                 v=f"{_num(got[1], dec)}{pick(chr(0x202f), '') if unit == '%' else ' '}{shown}".strip())))
    res.add(T("Indicateurs"), facts)
    big = geo.largest_cities(row, 5)
    cities = geo.places()["cities"]
    if big:
        res.add(T("Plus grandes villes"), [_note(f"{geo.city_name(i, lang)} — {_people_text(cities[i][5])}") for i in big])
    cap_ids = [i for i, _r in caps]
    points = [_city_point(i, main=i == (cap_ids[0] if cap_ids else None)) for i in dict.fromkeys(cap_ids[:1] + big)]
    if points:
        res.add(T("Carte"), _map(points, view=_country_view(row, coords + [(cities[i][3], cities[i][4]) for i in big]),
                                 aria=name))
    _source(res, *kinds)


def _city_card(res, i, others):
    lang = _lang()
    c = geo.places()["cities"][i]
    name = geo.city_name(i, lang)
    country = geo.country_name(c[2], lang)
    res.interpretation(rf"\text{{{_esc(name)}}}\ (\text{{{_esc(country)}}})", f"{name} ({country})")
    _city_facts(res, i, primary=True)
    res.add(T("Coordonnées"), _coords_item(c[3], c[4]))
    k, n = _city_rank(i)
    res.add(T("Rang dans le pays"), _note(T("%(k)s sur %(n)s villes d'au moins 15 000 habitants (%(p)s).",
                                            k=_ordinal(k), n=n, p=country)))
    res.add(T("Carte"), _map([_city_point(i, main=True)], view=_view([(c[3], c[4])], 12), aria=name))
    _homonyms(res, others)
    _source(res, "places")


_NOT_PLACES = None


def _not_places():
    """Words a bare query means as mathematics, never as a place."""
    global _NOT_PLACES
    if _NOT_PLACES is None:
        import sympy
        _NOT_PLACES = {w.lower() for w in dir(sympy)} | set(
            "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon "
            "phi chi psi omega ln log exp sin cos tan".split())
    return _NOT_PLACES


def handle_place_card(q, res):
    """A country or a large city named alone: « Japon », « Lyon », « ville de Lyon », "city of Lyon"."""
    text = q.strip().rstrip("?").strip()
    m = re.match(r"^(?:la\s+)?ville\s+(?:de\s+|d['’]\s*)(?P<p>.+)$|^(?:the\s+)?city\s+of\s+(?P<q>.+)$", text, re.I)
    explicit = bool(m) or bool(re.search(r"[,(]", text))
    if m:
        text = m.group("p") or m.group("q")
    if not _looks_like_name(text) or len(geo.fold(text)) < 3 or text.lower() in _not_places():
        return False
    found = geo.find_place(text, _lang(), "city" if explicit else "country")
    if found is None:
        return False
    if found[0] == "country" and not explicit:
        _country_card(res, found[1])
        return True
    if found[0] == "city":
        if not explicit and geo.places()["cities"][found[1]][5] < 100:
            return False
        _city_card(res, found[1], found[2])
        return True
    return False


_CMP_KEYS = (r"population\s+density|densit[ée](?:\s+de\s+(?:la\s+)?population)?|density|population|pib(?:\s+par\s+habitant)?|"
             r"gdp(?:\s+per\s+capita)?|superficie|surface|taille|(?:land\s+)?area|size")
_COMPARE = [
    re.compile(r"^(?:comparer|compare[rz]?|comparaison\s+(?:de|entre))\s+(?:la\s+|le\s+|the\s+)?(?P<k>" + _CMP_KEYS + r")\s+(?:de\s+|du\s+|des\s+|d['’]\s*|of\s+|entre\s+|between\s+)?(?P<a>.+?)\s+(?:et|and|avec|with|à|to)\s+"
               r"(?:de\s+|du\s+|des\s+|d['’]\s*|of\s+)?(?P<b>.+?)" + _YEAR, re.I),
    re.compile(r"^(?:comparer|compare[rz]?)\s+(?P<a>.+?)\s+(?:et|and|avec|with|à|to)\s+(?P<b>.+?)\s+(?:en|par|by|in)\s+(?P<k>" + _CMP_KEYS + r")"
               + _YEAR, re.I),
    re.compile(r"^(?:la\s+|the\s+)?(?P<k>" + _CMP_KEYS + r")\s*:?\s*(?P<a>.+?)\s+(?:vs\.?|versus|contre|face\s+à|compar[ée]e?\s+(?:à|avec)|"
               r"compared\s+(?:to|with))\s+(?P<b>.+?)" + _YEAR, re.I),
]
_AREA = [
    re.compile(r"^(?:quelle\s+est\s+)?(?:la\s+)?(?P<w>superficie|surface|aire|taille|[ée]tendue)(?:\s+(?:totale|terrestre|des\s+terres))?\s+"
               r"(?:du|de\s+la|de\s+l['’]|des|de|d['’])\s*(?P<p>.+?)\s*\??$", re.I),
    re.compile(r"^(?:what\s+is\s+)?(?:the\s+)?(?:(?P<w>land|surface|total)\s+)?(?:area|size)\s+of\s+(?P<p>.+?)\s*\??$", re.I),
    re.compile(r"^how\s+(?:big|large)\s+is\s+(?P<p>.+?)\s*\??$", re.I),
]
_DENSITY = [
    re.compile(r"^(?:quelle\s+est\s+)?(?:la\s+)?densit[ée](?:\s+de\s+(?:la\s+)?population)?\s+"
               r"(?:(?:du|de\s+la|de\s+l['’]|des|de|d['’]|en|au|aux|[àa])\s*)?(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^(?:what\s+is\s+)?(?:the\s+)?(?:population\s+)?density\s+(?:of|in)\s+(?P<p>.+?)" + _YEAR, re.I),
    re.compile(r"^(?:the\s+)?(?P<p>.+?)(?:['’]s)?\s+population\s+density" + _YEAR, re.I),
]
_EARTH_WORDS = {"terre", "la terre", "earth", "the earth", "planete", "la planete", "planet earth"}


def _area_place(p):
    """("world", None), ("earth", None), ("continent", codes), ("country", row) or ("city", index); None otherwise."""
    if any(geo.fold(c) in _EARTH_WORDS for c in geo.candidates(p)):
        return "earth", None
    if _is_world(p):
        return "world", None
    cont = geo.continent_codes(p)
    if cont:
        return "continent", cont
    found = _place(p, "country", strict=False)
    if found is None:
        return None
    return ("city", found[1]) if found[0] == "city" else ("country", found[1])


def _continent_rows(codes):
    return [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)
            and geo.CONTINENT_OF.get(geo.iso_of(r)) in codes]


def _continent_name(codes):
    return geo.CONTINENT_NAMES["AM" if codes == {"NA", "SA"} else next(iter(codes))][0 if _lang() == "fr" else 1]


def _missing_areas(rows, asc=False):
    """The inhabited countries among ``rows`` whose land area the data lacks (Taiwan, Kosovo, Vatican City…)."""
    P = geo.population()["population"]
    year = _now_year(P["debut"], P["fin"])
    miss = sorted(((geo.value(r, "pop", year), r) for r in rows if geo.area(r) is None and geo.value(r, "pop", year)),
                  reverse=not asc)
    if not miss:
        return None
    names = [geo.country_name(r, _lang()) for _v, r in miss[:6]]
    more = len(miss) - len(names)
    return _note(T("Sans superficie dans les données : %(l)s.", l=", ".join(names)) if not more else
                 T("Sans superficie dans les données : %(l)s et %(n)s autres.", l=", ".join(names), n=more))


def _no_city_area(i):
    raise ParseError(T("Les superficies ne sont connues que pour les pays et territoires (FAO), pas pour les villes "
                       "comme %(c)s.", c=geo.city_name(i, _lang())))


def _earth_surface_item():
    total = 4 * math.pi * geo.R_EARTH_KM ** 2
    return {"latex": rf"4\pi R^2 \approx " + _lnum(total / 1e6, 1) + r"\ \text{" + pick("millions de km", "million km") + "}^2",
            "text": f"4πR² ≈ {_km2(total, millions=True)}",
            "caption": T("océans compris, pour un rayon moyen R = %(r)s km", r=_num(geo.R_EARTH_KM, 0))}


def _area(text, res):
    lang = _lang()
    for rx in _AREA:
        m = rx.match(text)
        if not m:
            continue
        where = _area_place(m.group("p"))
        if where is None or not geo.land_areas():
            return False
        kind, what = where
        if kind == "city":
            _no_city_area(what)
        A = geo.land_areas()
        caption = T("terres, sans les lacs ni les fleuves (FAO, %(y)s)", y=A["annee"])
        P = geo.population()["population"]
        year = _now_year(P["debut"], P["fin"])
        res.volatile = True
        if kind in ("earth", "world"):
            name = T("Terre") if kind == "earth" else T("monde")
            res.interpretation(rf"\text{{{_esc(T('superficie'))}}}\ (\text{{{_esc(name)}}})", f"{T('superficie')} ({name})")
            land = _km2_item(A["monde"], caption=caption, millions=True)
            if kind == "earth":
                res.add(T("Surface de la Terre"), _earth_surface_item(), primary=True)
                res.add(T("Terres émergées, sans l'Antarctique"), land)
            else:
                res.add(T("Terres émergées, sans l'Antarctique"), land, primary=True)
                res.add(T("Surface de la Terre"), _earth_surface_item())
            d = geo.density(None, year)
            if d:
                res.add(T("Densité (%(y)s)", y=year), _dens_item(d))
            _source(res, "area", "pop")
            return True
        if kind == "continent":
            name = _continent_name(what)
            rows = [r for r in _continent_rows(what) if geo.area(r)]
            if not rows:
                raise ParseError(T("Pas de superficie dans les données pour %(p)s.", p=name))
            a = sum(geo.area(r) for r in rows)
            res.interpretation(rf"\text{{{_esc(T('superficie'))}}}\ (\text{{{_esc(name)}}})", f"{T('superficie')} ({name})")
            res.add(T("Superficie des terres"), _km2_item(a, caption=T("somme de %(n)s pays et territoires (FAO, %(y)s)",
                                                                         n=len(rows), y=A["annee"]), millions=True),
                    primary=True)
            lines = [_note(T("%(p)s %% des terres émergées, sans l'Antarctique.", p=_num(100 * a / A["monde"], 1)))]
            missing = _missing_areas(_continent_rows(what))
            if missing:
                lines.append(missing)
            res.add(T("Part des terres émergées"), lines)
            pop = sum(geo.value(r, "pop", year) or 0 for r in rows)
            if pop:
                res.add(T("Densité (%(y)s)", y=year), _dens_item(pop * 1000 / a))
            _source(res, "area", "pop")
            return True
        row = what
        name = geo.country_name(row, lang)
        a = geo.area(row)
        if a is None:
            raise ParseError(T("Pas de superficie dans les données pour %(p)s.", p=name))
        res.interpretation(rf"\text{{{_esc(T('superficie'))}}}\ (\text{{{_esc(name)}}})", f"{T('superficie')} ({name})")
        res.add(T("Superficie des terres"), _km2_item(a, caption=caption), primary=True)
        rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
        ranking = sorted(((geo.area(r), r) for r in rows if geo.area(r)), reverse=True)
        rank = next((k + 1 for k, (_v, r) in enumerate(ranking) if r == row), None)
        share = 100 * a / A["monde"]
        res.add(T("Rang mondial"), [
            _note(T("%(k)s sur %(n)s pays et territoires, du plus vaste au plus petit.", k=_ordinal(rank), n=len(ranking))),
            _note(T("%(p)s %% des terres émergées, sans l'Antarctique.", p=_num(share, 2 if share < 1 else 1)))])
        res.add(T("Autres unités"), _note(T("%(m)s milles carrés.", m=_num(a / 2.589988110336, 0 if a >= 100 else 2))))
        d = geo.density(row, year)
        if d is not None:
            res.add(T("Densité (%(y)s)", y=year), _dens_item(d))
        c = geo.places()["countries"][row]
        res.add(T("Carte"), _map([{"lat": c[3], "lon": c[4], "label": name, "main": True}], view=_country_view(row), aria=name))
        _source(res, "area", "pop")
        return True
    return False


def _dens_plot(row):
    """Density from 1950 to 2050, with the 80% range of the projected years."""
    a = geo.area(row)
    s = geo.series(row, "pop")
    if not a or not s:
        return None
    start, vals = s
    years = list(range(start, start + len(vals)))
    series = [(rf"\text{{{_esc(T('estimations, puis projection'))}}}", [v * 1000 / a if v else None for v in vals])]
    lo, hi = geo.series(row, "pop_bas"), geo.series(row, "pop_haut")
    if lo and hi:
        pad = [None] * (lo[0] - start)
        series.append((rf"\text{{{_esc(T('fourchette à 80 % : bas'))}}}", pad + [v * 1000 / a if v else None for v in lo[1]]))
        series.append((rf"\text{{{_esc(T('fourchette à 80 % : haut'))}}}", pad + [v * 1000 / a if v else None for v in hi[1]]))
    plot = plotting.arrays_line_plot(rf"\text{{{_esc(T('année'))}}}", years, series)
    plot["aria"] = T("Habitants par km² de %(a)s à %(b)s", a=years[0], b=years[-1])
    return plot


def _density(text, res):
    lang = _lang()
    for rx in _DENSITY:
        m = rx.match(text)
        if not m:
            continue
        where = _area_place(m.group("p"))
        if where is None or not geo.land_areas():
            return False
        kind, what = where
        if kind == "city":
            _no_city_area(what)
        P = geo.population()["population"]
        year, default = _year(m, P["debut"], P["fin"], _now_year(P["debut"], P["fin"]))
        res.volatile = res.volatile or default
        observed = year <= P["observe_jusqua"]
        caption = T("estimation des Nations unies") if observed else T("projection des Nations unies (variante médiane)")
        row = what if kind == "country" else None
        if kind == "continent":
            name = _continent_name(what)
            rows = [r for r in _continent_rows(what) if geo.area(r) and geo.value(r, "pop", year)]
            if not rows:
                raise ParseError(T("Pas de superficie dans les données pour %(p)s.", p=name))
            v, a = sum(geo.value(r, "pop", year) for r in rows), sum(geo.area(r) for r in rows)
        else:
            name = geo.country_name(row, lang) if row is not None else T("monde")
            v, a = geo.value(row, "pop", year), geo.area(row)
            if a is None:
                raise ParseError(T("Pas de superficie dans les données pour %(p)s.", p=name))
            if v is None:
                raise ParseError(T("Pas de population dans les données pour %(p)s.", p=name))
        d = v * 1000 / a
        res.interpretation(rf"\text{{{_esc(T('densité de population'))}}}\ (\text{{{_esc(name)}}},\ {year})",
                           f"{T('densité de population')} ({name}, {year})")
        items = [_dens_item(d, caption=caption)]
        if kind == "country" and not observed:
            lo, hi = geo.density(row, year, "pop_bas"), geo.density(row, year, "pop_haut")
            if lo and hi:
                items.append(_note(T("Fourchette à 80 %% : de %(a)s à %(b)s.", a=_num(lo, _dens_dec(lo)), b=_dens(hi))))
        res.add(T("Densité (%(y)s)", y=year), items, primary=True)
        pt, pl, pw = _people(v)
        res.add(T("Calcul"), {"latex": rf"\frac{{{pl}\ \text{{{_esc(pw)}}}}}{{{_km2_item(a, millions=kind != 'country')['latex']}}}"
                                       rf" \approx {_dens_latex(d)}",
                              "text": f"{pt} {pw} / {_km2(a, millions=kind != 'country')} ≈ {_dens(d)}"})
        if kind == "country":
            rows = [r for r in range(len(geo.places()["countries"])) if geo.has_national_figures(r)]
            ranking = sorted(((geo.density(r, year), r) for r in rows if geo.density(r, year)), reverse=True)
            rank = next((k + 1 for k, (_x, r) in enumerate(ranking) if r == row), None)
            lines = [_note(T("%(k)s sur %(n)s pays et territoires, du plus dense au moins dense.",
                             k=_ordinal(rank), n=len(ranking)))]
            w = geo.density(None, year)
            if w:
                lines.append(_note(T("Moyenne mondiale en %(y)s : %(v)s.", y=year, v=_dens(w))))
            res.add(T("Comparaison"), lines)
        if kind == "continent":
            missing = _missing_areas(_continent_rows(what))
            if missing:
                res.add(T("Remarque"), missing)
        res.add(T("Définition"), _note(T("Habitants divisés par la superficie des terres, sans les lacs ni les fleuves. "
                                         "Une moyenne cache de grands écarts entre villes et campagnes.")))
        if kind != "continent":
            plot = _dens_plot(row)
            if plot:
                res.add(T("Évolution, %(a)s-%(b)s", a=P["debut"], b=P["fin"]), plot)
        _source(res, "pop", "area")
        return True
    return False


def _compare(text, res):
    lang = _lang()
    for rx in _COMPARE:
        m = rx.match(text)
        if not m:
            continue
        ra, rb = _country(m.group("a"), res=res), _country(m.group("b"), res=res)
        if ra is None or rb is None:
            return False
        k = m.group("k").lower()
        gdp = k.startswith(("pib", "gdp"))
        dens = "dens" in k
        size = not dens and k.startswith(("superficie", "surface", "taille", "area", "land", "size"))
        if size:
            year, default = geo.land_areas().get("annee"), False
            va, vb = geo.area(ra), geo.area(rb)
        else:
            meta = geo.population()["pib" if gdp else "population"]
            year, default = _year(m, meta["debut"], meta["fin"], _now_year(meta["debut"], meta["fin"]))
            if dens:
                va, vb = geo.density(ra, year), geo.density(rb, year)
            else:
                key = "pib" if gdp else "pop"
                va, vb = geo.value(ra, key, year), geo.value(rb, key, year)
        res.volatile = res.volatile or default
        na, nb = geo.country_name(ra, lang), geo.country_name(rb, lang)
        if va is None or vb is None:
            raise ParseError(T("Pas de valeur dans les données pour %(p)s.", p=na if va is None else nb))
        what = T("superficie") if size else T("densité de population") if dens else \
            T("PIB par habitant") if gdp else T("population")
        sep = " : " if lang == "fr" else ": "
        res.interpretation(rf"\text{{{_esc(what)}{sep}{_esc(na)} / {_esc(nb)} ({year})}}", f"{what}{sep}{na} / {nb} ({year})")
        fmt = _km2 if size else _dens if dens else _dollars if gdp else _people_text
        res.add(T("Comparaison (%(y)s)", y=year), [_item(f"{na} — {fmt(va)}"), _item(f"{nb} — {fmt(vb)}")], primary=True)
        hi, lo = (va, vb) if va >= vb else (vb, va)
        nhi, nlo = (na, nb) if va >= vb else (nb, na)
        lines = [_note(T("%(a)s : %(r)s fois %(b)s.", a=nhi, r=_num(hi / lo, 2), b=nlo))] if lo else []
        lines.append(_note(T("Écart : %(d)s.", d=fmt(hi - lo))))
        res.add(T("Rapport"), lines)
        countries = geo.places()["countries"]
        points = [{"lat": countries[r][3], "lon": countries[r][4], "label": geo.country_name(r, lang), "main": k == 0}
                  for k, r in enumerate((ra, rb))]
        res.add(T("Carte"), _map(points, aria=f"{na}, {nb}"))
        _source(res, *(["area"] if size else ["pop", "area"] if dens else ["gdp" if gdp else "pop"]))
        return True
    return False


def handle_geography(q, res):
    text = q.strip()
    for fn in (_capital_reverse, _capital, _distance, _ranking, _compare, _area, _density, _indicator, _gdp, _population,
               _where):
        if fn(text, res):
            return True
    return False
