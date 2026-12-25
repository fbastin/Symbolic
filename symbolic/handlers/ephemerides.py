"""Ephemerides: sunrise, sunset, day length, solar noon and the sun's height for a city and a date (NOAA solar
position algorithm, after Meeus), the moon's phase on a date and the next new or full moon (Meeus, chapters 48-49),
solstices and equinoxes (Meeus, chapter 27). Times in the city's time zone (curated list, else the tz database)
and in UTC; about one minute of accuracy."""

from __future__ import annotations

import datetime as dt
import math
import re
import unicodedata
from functools import lru_cache

from .. import geo
from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note
from .dates import _MONTH_RE, _date_long, _month_index, _parse_date, _today

UTC = dt.timezone.utc


def _sin(d):
    return math.sin(math.radians(d))


def _cos(d):
    return math.cos(math.radians(d))


def _jd(t: dt.datetime) -> float:
    """Julian day of an aware datetime."""
    t = t.astimezone(UTC)
    return 2440587.5 + (t - dt.datetime(1970, 1, 1, tzinfo=UTC)).total_seconds() / 86400


def _from_jd(jd: float) -> dt.datetime:
    return dt.datetime(1970, 1, 1, tzinfo=UTC) + dt.timedelta(days=jd - 2440587.5)


def _delta_t(year: float) -> float:
    """TT − UT in seconds (Espenak and Meeus polynomials, measured values around 2020)."""
    if 2015 <= year <= 2035:
        return 69.2
    if 2005 <= year < 2015:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    if 2035 < year <= 2050:
        t = year - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t * t - 6
    if 1986 <= year < 2005:
        t = year - 2000
        return 63.86 + 0.3345 * t - 0.060374 * t ** 2 + 0.0017275 * t ** 3 + 0.000651814 * t ** 4 + 0.00002373599 * t ** 5
    u = (year - 1820) / 100
    return -20 + 32 * u * u


def _tt_to_utc(jde: float) -> dt.datetime:
    year = 2000 + (jde - 2451545.0) / 365.25
    return _from_jd(jde - _delta_t(year) / 86400)


# ================================================================== the sun (NOAA)

def _sun(jd):
    """Declination (degrees) and equation of time (minutes) at a Julian day."""
    T_ = (jd - 2451545.0) / 36525
    L0 = (280.46646 + T_ * (36000.76983 + 0.0003032 * T_)) % 360
    M = 357.52911 + T_ * (35999.05029 - 0.0001537 * T_)
    e = 0.016708634 - T_ * (0.000042037 + 0.0000001267 * T_)
    C = _sin(M) * (1.914602 - T_ * (0.004817 + 0.000014 * T_)) + _sin(2 * M) * (0.019993 - 0.000101 * T_) + _sin(3 * M) * 0.000289
    omega = 125.04 - 1934.136 * T_
    lam = L0 + C - 0.00569 - 0.00478 * _sin(omega)
    eps0 = 23 + (26 + (21.448 - T_ * (46.815 + T_ * (0.00059 - T_ * 0.001813))) / 60) / 60
    eps = eps0 + 0.00256 * _cos(omega)
    decl = math.degrees(math.asin(_sin(eps) * _sin(lam)))
    y = math.tan(math.radians(eps / 2)) ** 2
    eqt = 4 * math.degrees(y * _sin(2 * L0) - 2 * e * _sin(M) + 4 * e * y * _sin(M) * _cos(2 * L0)
                           - 0.5 * y * y * _sin(4 * L0) - 1.25 * e * e * _sin(2 * M))
    return decl, eqt


def _hour_angle(lat, decl, zenith):
    x = (_cos(zenith) - _sin(lat) * _sin(decl)) / (_cos(lat) * _cos(decl))
    if x > 1:
        return None, "night"
    if x < -1:
        return None, "day"
    return math.degrees(math.acos(x)), None


def _sun_day(lat, lon, day: dt.date):
    """Minutes after 00:00 UTC of ``day``: solar noon, and rise/set for the zeniths 90.833° and 96° (or a polar flag)."""
    jd0 = _jd(dt.datetime(day.year, day.month, day.day, tzinfo=UTC))
    t = 720 - 4 * lon
    for _ in range(3):
        decl, eqt = _sun(jd0 + t / 1440)
        t = 720 - 4 * lon - eqt
    noon, noon_decl, noon_eqt = t, decl, eqt
    out = {"noon": noon, "decl": noon_decl, "eqt": noon_eqt}
    for zenith, key in ((90.833, "sun"), (96.0, "civil")):
        events = []
        for sign in (-1, 1):
            t = noon
            flag = None
            for _ in range(4):
                decl, eqt = _sun(jd0 + t / 1440)
                ha, flag = _hour_angle(lat, decl, zenith)
                if ha is None:
                    break
                t = 720 - 4 * (lon - sign * ha) - eqt
            events.append(None if flag else t)
        out[key] = events if events[0] is not None and events[1] is not None else _hour_angle(lat, noon_decl, zenith)[1]
    return out


# ================================================================== the moon (Meeus 48-49)

_PHASES = [(0.0, "nouvelle lune", "new moon"), (0.25, "premier quartier", "first quarter"), (0.5, "pleine lune", "full moon"),
           (0.75, "dernier quartier", "last quarter")]


def _phase_jde(k):
    """Instant (JDE, TT) of the phase k (integer: new moon, +0.25 first quarter, +0.5 full, +0.75 last quarter)."""
    T_ = k / 1236.85
    jde = 2451550.09766 + 29.530588861 * k + 0.00015437 * T_ ** 2 - 0.000000150 * T_ ** 3 + 0.00000000073 * T_ ** 4
    E = 1 - 0.002516 * T_ - 0.0000074 * T_ ** 2
    M = 2.5534 + 29.10535670 * k - 0.0000014 * T_ ** 2 - 0.00000011 * T_ ** 3
    Mp = 201.5643 + 385.81693528 * k + 0.0107582 * T_ ** 2 + 0.00001238 * T_ ** 3 - 0.000000058 * T_ ** 4
    F = 160.7108 + 390.67050284 * k - 0.0016118 * T_ ** 2 - 0.00000227 * T_ ** 3 + 0.000000011 * T_ ** 4
    Om = 124.7746 - 1.56375588 * k + 0.0020672 * T_ ** 2 + 0.00000215 * T_ ** 3
    s = _sin
    frac = round((k % 1) * 4) % 4
    if frac in (0, 2):
        c = (-0.40720, 0.17241, 0.01608, 0.01039, 0.00739, -0.00514, 0.00208) if frac == 0 else (-0.40614, 0.17302, 0.01614, 0.01043, 0.00734, -0.00515, 0.00209)
        corr = (c[0] * s(Mp) + c[1] * E * s(M) + c[2] * s(2 * Mp) + c[3] * s(2 * F) + c[4] * E * s(Mp - M) + c[5] * E * s(Mp + M) + c[6] * E * E * s(2 * M)
                - 0.00111 * s(Mp - 2 * F) - 0.00057 * s(Mp + 2 * F) + 0.00056 * E * s(2 * Mp + M) - 0.00042 * s(3 * Mp) + 0.00042 * E * s(M + 2 * F)
                + 0.00038 * E * s(M - 2 * F) - 0.00024 * E * s(2 * Mp - M) - 0.00017 * s(Om) - 0.00007 * s(Mp + 2 * M) + 0.00004 * s(2 * Mp - 2 * F)
                + 0.00004 * s(3 * M) + 0.00003 * s(Mp + M - 2 * F) + 0.00003 * s(2 * Mp + 2 * F) - 0.00003 * s(Mp + M + 2 * F) + 0.00003 * s(Mp - M + 2 * F)
                - 0.00002 * s(Mp - M - 2 * F) - 0.00002 * s(3 * Mp + M) + 0.00002 * s(4 * Mp))
    else:
        corr = (-0.62801 * s(Mp) + 0.17172 * E * s(M) - 0.01183 * E * s(Mp + M) + 0.00862 * s(2 * Mp) + 0.00804 * s(2 * F) + 0.00454 * E * s(Mp - M)
                + 0.00204 * E * E * s(2 * M) - 0.00180 * s(Mp - 2 * F) - 0.00070 * s(Mp + 2 * F) - 0.00040 * s(3 * Mp) - 0.00034 * E * s(2 * Mp - M)
                + 0.00032 * E * s(M + 2 * F) + 0.00032 * E * s(M - 2 * F) - 0.00028 * E * E * s(Mp + 2 * M) + 0.00027 * E * s(2 * Mp + M) - 0.00017 * s(Om)
                - 0.00005 * s(Mp - M - 2 * F) + 0.00004 * s(2 * Mp + 2 * F) - 0.00004 * s(Mp + M + 2 * F) + 0.00004 * s(Mp - 2 * M) + 0.00003 * s(Mp + M - 2 * F)
                + 0.00003 * s(3 * M) - 0.00002 * s(2 * Mp - 2 * F) + 0.00002 * s(Mp - M + 2 * F) - 0.00002 * s(3 * Mp + M))
        W = 0.00306 - 0.00038 * E * _cos(M) + 0.00026 * _cos(Mp) - 0.00002 * _cos(Mp - M) + 0.00002 * _cos(Mp + M) + 0.00002 * _cos(2 * F)
        corr += W if frac == 1 else -W
    A = [299.77 + 0.107408 * k - 0.009173 * T_ ** 2, 251.88 + 0.016321 * k, 251.83 + 26.651886 * k, 349.42 + 36.412478 * k, 84.66 + 18.206239 * k,
         141.74 + 53.303771 * k, 207.14 + 2.453732 * k, 154.84 + 7.306860 * k, 34.52 + 27.261239 * k, 207.19 + 0.121824 * k, 291.34 + 1.844379 * k,
         161.72 + 24.198154 * k, 239.56 + 25.513099 * k, 331.55 + 3.592518 * k]
    W2 = [0.000325, 0.000165, 0.000164, 0.000126, 0.000110, 0.000062, 0.000060, 0.000056, 0.000047, 0.000042, 0.000040, 0.000037, 0.000035, 0.000023]
    return jde + corr + sum(w * s(a) for w, a in zip(W2, A))


def _phase_utc(k):
    return _tt_to_utc(_phase_jde(k))


def _phases_around(t: dt.datetime):
    """The principal phases (k, kind index, UTC instant) from about 40 days before to 40 days after ``t``."""
    years = (t - dt.datetime(2000, 1, 6, tzinfo=UTC)).total_seconds() / 86400 / 29.530588861
    k0 = math.floor(years) - 2
    out = []
    for kk in range(k0, k0 + 5):
        for i, (off, _, _) in enumerate(_PHASES):
            out.append((kk + off, i, _phase_utc(kk + off)))
    return sorted(out, key=lambda r: r[2])


def _illumination(t: dt.datetime):
    """Illuminated fraction of the moon and whether it is waxing (Meeus 48.4, low precision)."""
    T_ = (_jd(t) + _delta_t(t.year) / 86400 - 2451545.0) / 36525
    D = 297.8501921 + 445267.1114034 * T_ - 0.0018819 * T_ ** 2 + T_ ** 3 / 545868 - T_ ** 4 / 113065000
    M = 357.5291092 + 35999.0502909 * T_ - 0.0001536 * T_ ** 2 + T_ ** 3 / 24490000
    Mp = 134.9633964 + 477198.8675055 * T_ + 0.0087414 * T_ ** 2 + T_ ** 3 / 69699 - T_ ** 4 / 14712000
    i = (180 - D - 6.289 * _sin(Mp) + 2.100 * _sin(M) - 1.274 * _sin(2 * D - Mp) - 0.658 * _sin(2 * D) - 0.214 * _sin(2 * Mp) - 0.110 * _sin(D))
    return (1 + _cos(i)) / 2, (D % 360) < 180


# ================================================================== seasons (Meeus 27)

_SEASON_A = [485, 203, 199, 182, 156, 136, 77, 74, 70, 58, 52, 50, 45, 44, 29, 18, 17, 16, 14, 12, 12, 12, 9, 8]
_SEASON_B = [324.96, 337.23, 342.08, 27.85, 73.14, 171.52, 222.54, 296.72, 243.58, 119.81, 297.17, 21.02, 247.54, 325.15, 60.93, 155.12, 288.79,
             198.04, 199.76, 95.39, 287.11, 320.81, 227.73, 15.45]
_SEASON_C = [1934.136, 32964.467, 20.186, 445267.112, 45036.886, 22518.443, 65928.934, 3034.906, 9037.513, 33718.147, 150.678, 2281.226,
             29929.562, 31555.956, 4443.417, 67555.328, 4562.452, 62894.029, 31436.921, 14577.848, 31931.756, 34777.259, 1222.114, 16859.074]
_SEASON_MEAN = [(2451623.80984, 365242.37404, 0.05169, -0.00411, -0.00057), (2451716.56767, 365241.62603, 0.00325, 0.00888, -0.00030),
                (2451810.21715, 365242.01767, -0.11575, 0.00337, 0.00078), (2451900.05952, 365242.74049, -0.06223, -0.00823, 0.00032)]


def _season(year, which):
    """UTC instant of the March equinox (0), June solstice (1), September equinox (2) or December solstice (3)."""
    Y = (year - 2000) / 1000
    a, b, c, d, e = _SEASON_MEAN[which]
    jde0 = a + b * Y + c * Y ** 2 + d * Y ** 3 + e * Y ** 4
    T_ = (jde0 - 2451545.0) / 36525
    W = 35999.373 * T_ - 2.47
    dl = 1 + 0.0334 * _cos(W) + 0.0007 * _cos(2 * W)
    S = sum(A * _cos(B + C * T_) for A, B, C in zip(_SEASON_A, _SEASON_B, _SEASON_C))
    return _tt_to_utc(jde0 + 0.00001 * S / dl)


# ================================================================== places and time zones

def _fold(s):
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


_ISO2_FIX = {"FSM": "FM", "VIR": "VI", "ASM": "AS", "SGS": "GS", "SHN": "SH", "PCN": "PN", "VGB": "VG", "TCA": "TC", "GBR": "GB", "TTO": "TT",
             "SWZ": "SZ", "KOR": "KR", "STP": "ST", "WSM": "WS", "VCT": "VC", "LCA": "LC", "KNA": "KN", "PRK": "KP", "XKX": "RS", "GMB": "GM",
             "SPM": "PM", "WLF": "WF", "MAF": "MF", "BLM": "BL", "ATF": "TF", "ALA": "AX", "CYP": "CY", "CIV": "CI", "COD": "CD", "COG": "CG",
             "CAF": "CF", "MMR": "MM", "BIH": "BA", "BHS": "BS", "HMD": "HM", "ATG": "AG", "SXM": "SX"}


def _tab(name):
    import os
    for root in ("/usr/share/zoneinfo", "/usr/lib/python3/dist-packages/tzdata/zoneinfo"):
        p = os.path.join(root, name)
        try:
            with open(p, encoding="utf-8") as f:
                return [line.rstrip("\n").split("\t") for line in f if line.strip() and not line.startswith("#")]
        except OSError:
            continue
    return []


def _coord(s):
    m = re.fullmatch(r"([+-])(\d{2})(\d{2})(\d{2})?([+-])(\d{3})(\d{2})(\d{2})?", s)
    lat = (int(m.group(2)) + int(m.group(3)) / 60 + int(m.group(4) or 0) / 3600) * (1 if m.group(1) == "+" else -1)
    lon = (int(m.group(6)) + int(m.group(7)) / 60 + int(m.group(8) or 0) / 3600) * (1 if m.group(5) == "+" else -1)
    return lat, lon


# major cities of countries with several time zones, missing from everyday._CITY_TZ (keys folded: no accents, no spaces)
_EXTRA_TZ = {
    "atlanta": "America/New_York", "philadelphie": "America/New_York", "philadelphia": "America/New_York", "baltimore": "America/New_York",
    "pittsburgh": "America/New_York", "cleveland": "America/New_York", "columbus": "America/New_York", "charlotte": "America/New_York",
    "orlando": "America/New_York", "tampa": "America/New_York", "jacksonville": "America/New_York", "detroit": "America/Detroit",
    "indianapolis": "America/Indiana/Indianapolis", "louisville": "America/Kentucky/Louisville", "nashville": "America/Chicago",
    "memphis": "America/Chicago", "lanouvelleorleans": "America/Chicago", "neworleans": "America/Chicago", "dallas": "America/Chicago",
    "austin": "America/Chicago", "sanantonio": "America/Chicago", "minneapolis": "America/Chicago", "saintlouis": "America/Chicago",
    "stlouis": "America/Chicago", "kansascity": "America/Chicago", "milwaukee": "America/Chicago", "oklahomacity": "America/Chicago",
    "phoenix": "America/Phoenix", "lasvegas": "America/Los_Angeles", "seattle": "America/Los_Angeles", "portland": "America/Los_Angeles",
    "sandiego": "America/Los_Angeles", "sanjose": "America/Los_Angeles", "sacramento": "America/Los_Angeles", "saltlakecity": "America/Denver",
    "albuquerque": "America/Denver", "elpaso": "America/Denver", "calgary": "America/Edmonton", "edmonton": "America/Edmonton",
    "winnipeg": "America/Winnipeg", "regina": "America/Regina", "saskatoon": "America/Regina", "stjohns": "America/St_Johns",
    "brisbane": "Australia/Brisbane", "adelaide": "Australia/Adelaide", "darwin": "Australia/Darwin", "hobart": "Australia/Hobart",
    "canberra": "Australia/Sydney", "brasilia": "America/Sao_Paulo", "manaus": "America/Manaus", "recife": "America/Recife",
    "fortaleza": "America/Fortaleza", "salvador": "America/Bahia", "belem": "America/Belem", "guadalajara": "America/Mexico_City",
    "monterrey": "America/Monterrey", "tijuana": "America/Tijuana", "cancun": "America/Cancun", "saintpetersbourg": "Europe/Moscow",
    "saintpetersburg": "Europe/Moscow", "novossibirsk": "Asia/Novosibirsk", "novosibirsk": "Asia/Novosibirsk", "iekaterinbourg": "Asia/Yekaterinburg",
    "yekaterinburg": "Asia/Yekaterinburg", "vladivostok": "Asia/Vladivostok", "kaliningrad": "Europe/Kaliningrad", "irkoutsk": "Asia/Irkutsk",
    "irkutsk": "Asia/Irkutsk", "almaty": "Asia/Almaty", "denpasar": "Asia/Makassar", "makassar": "Asia/Makassar", "jayapura": "Asia/Jayapura",
}


@lru_cache(maxsize=1)
def _zones():
    """(country, lat, lon, zone) rows of the tz database (one per country and zone), and ISO3166 names -> ISO2."""
    zones = []
    for row in _tab("zone.tab"):
        if len(row) >= 3:
            lat, lon = _coord(row[1])
            zones.append((row[0], lat, lon, row[2]))
    iso = {_fold(r[1]): r[0] for r in _tab("iso3166.tab") if len(r) >= 2}
    return zones, iso


def _time_zone(ci):
    """(IANA zone, guessed?) of a city of geo.places(): curated lists first, else the nearest zone of its country."""
    from .everyday import _CITY_TZ
    c = geo.places()["cities"][ci]
    for n in (c[0], c[1]):
        if n and n.lower() in _CITY_TZ:
            return _CITY_TZ[n.lower()], False
        if n and _fold(n) in _EXTRA_TZ:
            return _EXTRA_TZ[_fold(n)], False
    zones, iso = _zones()
    if not zones:
        return None, True
    country = geo.places()["countries"][c[2]]
    code = _ISO2_FIX.get(country[0]) or iso.get(_fold(country[2]))
    lat, lon = c[3], c[4]

    def dist(z):
        return 6371 * math.acos(max(-1, min(1, _sin(lat) * _sin(z[1]) + _cos(lat) * _cos(z[1]) * _cos(lon - z[2]))))
    mine = [z for z in zones if z[0] == code]
    if len(mine) == 1:
        return mine[0][3], False
    # several zones: the nearest main zone (Continent/City), or a sub-zone whose reference town is this city
    cands = [z for z in mine if z[3].count("/") == 1 or dist(z) < 60] or mine or zones
    return min(cands, key=dist)[3], True


def _zone(name):
    if not name:
        return None
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        return None


def _offset_txt(t: dt.datetime):
    off = t.utcoffset() or dt.timedelta(0)
    mins = int(off.total_seconds() // 60)
    sign = "+" if mins >= 0 else "−"
    h, m = divmod(abs(mins), 60)
    return f"UTC{sign}{h}" + (f":{m:02d}" if m else "")


def _hm(t: dt.datetime):
    t = t + dt.timedelta(seconds=30)
    return f"{t:%H:%M}"


def _day_shift(t: dt.datetime, day: dt.date):
    d = (t.date() - day).days
    return "" if d == 0 else f" ({'+' if d > 0 else '−'}{abs(d)} {pick('j', 'd')})"


def _city_label(ci):
    c = geo.places()["cities"][ci]
    country = geo.places()["countries"][c[2]]
    name = c[0] if pick(True, False) or not c[1] else c[1]
    return name, (country[1] if pick(True, False) else country[2])


def _latlon_txt(lat, lon):
    return (f"{abs(lat):.3f}° {'N' if lat >= 0 else 'S'}, {abs(lon):.3f}° {pick('E', 'E') if lon >= 0 else pick('O', 'W')}")


# ================================================================== query parsing

_DATE_RX = (rf"(?:aujourd'hui|today|demain|tomorrow|hier|yesterday|\d{{4}}-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[/.]\d{{1,2}}[/.]\d{{4}}|"
            rf"\d{{1,2}}(?:er|re|st|nd|rd|th)?\s+(?:de\s+|of\s+)?(?:{_MONTH_RE})\.?,?(?:\s+\d{{4}})?|(?:{_MONTH_RE})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?,?(?:\s+\d{{4}})?)")


def _split_date(text, res):
    """(text without its date, date or None)."""
    m = re.search(rf"(?:,\s*)?(?:\b(?:le|du|au|pour\s+le|on|for|the)\s+)?(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|monday|tuesday|wednesday|"
                  rf"thursday|friday|saturday|sunday),?\s+)?\b({_DATE_RX})(?![\w-])", text, re.I)
    if not m:
        return text, None
    d = _parse_date(m.group(1), res)
    if d is None:
        return text, None
    return (text[:m.start()] + " " + text[m.end():]).strip(" ,"), d


def _find_city(text):
    """(city index, homonyms, name as written)."""
    t = re.sub(r"\s+", " ", text).strip(" ,?")
    t = re.sub(r"^(?:(?:à|a|au|aux|en|in|at|for|pour|de|d'|of)\s+)+", "", t, flags=re.I).strip()
    t = re.sub(r"\s+(?:aujourd'hui|today|demain|tomorrow)$", "", t, flags=re.I)
    if not t:
        return None, [], None
    ci, others = geo.find_city(t)
    return ci, others, t


# ================================================================== the answers

def _sun_answer(q, low, res):
    if not re.search(r"lever\s+(?:et\s+(?:le\s+)?coucher\s+)?du\s+soleil|coucher\s+du\s+soleil|levers?\s+de\s+soleil|couchers?\s+de\s+soleil|"
                     r"sunrise|sunset|dur[ée]e\s+du\s+jour|longueur\s+du\s+jour|dur[ée]e\s+d'ensoleillement\s+astronomique|day\s*length|length\s+of\s+(?:the\s+)?day|"
                     r"daylight\s+hours|hours\s+of\s+daylight|hauteur\s+(?:du\s+soleil|maximale\s+du\s+soleil)|[ée]l[ée]vation\s+du\s+soleil|"
                     r"(?:sun(?:'s)?|solar)\s+(?:elevation|altitude|height)|midi\s+solaire|solar\s+noon|cr[ée]puscule|aube\s+civile|twilight", low):
        return False
    rest = re.sub(r"^(?:(?:quelle\s+est\s+|what\s+is\s+|what's\s+|when\s+is\s+|à\s+quelle\s+heure\s+(?:est|a\s+lieu)\s+)?(?:la\s+|le\s+|l'|les\s+|the\s+|heures?\s+(?:du|de)\s+|times?\s+of\s+)?)", "", low)
    rest = re.sub(r"^(?:lever\s+et\s+(?:le\s+)?coucher\s+du\s+soleil|lever\s+du\s+soleil|coucher\s+du\s+soleil|levers?\s+et\s+couchers?\s+de\s+soleil|"
                  r"sunrise\s+and\s+sunset(?:\s+times?)?|sunrise(?:\s+time)?|sunset(?:\s+time)?|dur[ée]e\s+du\s+jour|longueur\s+du\s+jour|day\s*length|"
                  r"length\s+of\s+(?:the\s+)?day|daylight\s+hours|hours\s+of\s+daylight|hauteur\s+maximale\s+du\s+soleil|hauteur\s+du\s+soleil|"
                  r"[ée]l[ée]vation\s+du\s+soleil|(?:maximum\s+)?(?:sun(?:'s)?|solar)\s+(?:elevation|altitude|height)|midi\s+solaire|solar\s+noon|"
                  r"cr[ée]puscule\s+civil|cr[ée]puscule|aube\s+civile|(?:civil\s+)?twilight)\b", "", rest).strip()
    rest = re.sub(r"\b(?:à|a|at)\s+(?:midi(?:\s+solaire)?|noon)\b", " ", rest)
    rest, day = _split_date(rest, res)
    ci, others, cname = _find_city(rest)
    if ci is None:
        if not cname:
            raise ParseError(T("Précisez la ville et la date, par ex. « lever et coucher du soleil à Paris le 21 juin 2025 »."))
        if re.match(r"(?:à|a|au|aux|in|at|for|pour)\s", rest.strip()) and not re.match(r"(?:à|a|au|in|at|for|pour)\s+(?:mars|v[ée]nus|jupiter|saturne|saturn|mercure|mercury|la\s+lune|the\s+moon)\b", rest.strip()):
            raise ParseError(T("Ville inconnue : « %(v)s ».", v=cname))
        return False
    if day is None:
        day = _today()
        res.volatile = True
    c = geo.places()["cities"][ci]
    lat, lon = c[3], c[4]
    zname, guessed = _time_zone(ci)
    tz = _zone(zname)
    sun = _sun_day(lat, lon, day)
    base = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)

    def local(minutes):
        t = base + dt.timedelta(minutes=minutes)
        return t.astimezone(tz) if tz else t

    name, country = _city_label(ci)
    noon_t = local(sun["noon"])
    off = _offset_txt(noon_t) if tz else "UTC"
    res.interpretation(rf"\text{{{name}, {country}}},\ \text{{{_date_long(day)}}}", f"{name}, {country}, {_date_long(day)}")
    asks_len = re.search(r"dur[ée]e|longueur|length|daylight\s+hours|hours\s+of\s+daylight", low)
    asks_height = re.search(r"hauteur|[ée]l[ée]vation|elevation|altitude|height", low)
    asks_noon = re.search(r"midi\s+solaire|solar\s+noon", low) and not asks_height
    elev = 90 - abs(lat - sun["decl"])
    if elev > 90:
        elev = 180 - elev
    tzcap = (zname or "UTC") + f" ({off})"
    if isinstance(sun["sun"], list):
        rise, set_ = local(sun["sun"][0]), local(sun["sun"][1])
        length = sun["sun"][1] - sun["sun"][0]
        h, m = divmod(int(length + 0.5), 60)
        len_item = item(latex=rf"{h}\ \mathrm{{h}}\ {m:02d}\ \mathrm{{min}}", text=f"{h} h {m:02d} min", caption=T("du lever au coucher"))
        rise_it = item(latex=rf"\text{{{T('Lever')}}}\colon\ {_hm(rise)}" if not pick(True, False) else rf"\text{{{T('Lever')}}} : {_hm(rise)}",
                       text=f"{T('Lever')}{colon()}{_hm(rise)}", caption=f"{tzcap}" + (pick(" — le ", " — on ") + _date_long(rise.date()) if rise.date() != day else ""))
        set_it = item(latex=rf"\text{{{T('Coucher')}}}\colon\ {_hm(set_)}" if not pick(True, False) else rf"\text{{{T('Coucher')}}} : {_hm(set_)}",
                      text=f"{T('Coucher')}{colon()}{_hm(set_)}", caption=f"{tzcap}" + (pick(" — le ", " — on ") + _date_long(set_.date()) if set_.date() != day else ""))
        if asks_len:
            res.add(T("Durée du jour"), len_item, primary=True)
            res.add(T("Soleil"), [rise_it, set_it])
        elif asks_height:
            res.add(T("Hauteur du soleil à midi"), item(latex=rf"h = 90^\circ - |\varphi - \delta| \approx {elev:.1f}^\circ", text=f"h ≈ {elev:.1f}°",
                                                         caption=T("au midi solaire, %(t)s", t=_hm(noon_t))), primary=True)
            res.add(T("Soleil"), [rise_it, set_it, len_item])
        elif asks_noon:
            res.add(T("Midi solaire"), item(latex=rf"{_hm(noon_t)}", text=_hm(noon_t), caption=tzcap), primary=True)
            res.add(T("Soleil"), [rise_it, set_it, len_item])
        else:
            res.add(T("Soleil"), [rise_it, set_it], primary=True)
            res.add(T("Durée du jour"), len_item)
        utc_txt = " – ".join(_hm(base + dt.timedelta(minutes=m)) + _day_shift(base + dt.timedelta(minutes=m), day) for m in sun["sun"]) + " UTC"
    else:
        polar = T("jour polaire : le soleil ne se couche pas") if sun["sun"] == "day" else T("nuit polaire : le soleil ne se lève pas")
        res.add(T("Soleil"), [note(polar[:1].upper() + polar[1:] + ".")], primary=True)
        res.add(T("Durée du jour"), item(latex=r"24\ \mathrm{h}" if sun["sun"] == "day" else r"0\ \mathrm{h}", text="24 h" if sun["sun"] == "day" else "0 h"))
        utc_txt = None
    rows = []
    if not asks_noon:
        rows.append(item(latex=rf"\text{{{T('midi solaire')}}}\colon\ {_hm(noon_t)}" if not pick(True, False) else rf"\text{{{T('midi solaire')}}} : {_hm(noon_t)}",
                         text=f"{T('midi solaire')}{colon()}{_hm(noon_t)}", caption=T("le soleil passe au méridien")))
    if not asks_height:
        rows.append(item(latex=rf"h_{{\max}} = 90^\circ - |\varphi - \delta| \approx {elev:.1f}^\circ", text=f"{T('hauteur à midi')} ≈ {elev:.1f}°", caption=T("hauteur du soleil à midi")))
    if isinstance(sun["civil"], list):
        dawn, dusk = local(sun["civil"][0]), local(sun["civil"][1])
        rows.append(item(latex=rf"{_hm(dawn)} \;\text{{–}}\; {_hm(dusk)}", text=f"{_hm(dawn)} – {_hm(dusk)}", caption=T("aube et crépuscule civils (soleil à 6° sous l'horizon)")))
    if utc_txt:
        rows.append(item(latex=rf"\text{{{utc_txt}}}", text=utc_txt, caption=T("lever et coucher en temps universel")))
    rows.append(item(latex=rf"\delta \approx {sun['decl']:+.2f}^\circ,\quad E \approx {sun['eqt']:+.1f}\ \mathrm{{min}}", text=f"δ ≈ {sun['decl']:+.2f}°, E ≈ {sun['eqt']:+.1f} min",
                     caption=T("déclinaison du soleil et équation du temps")))
    res.add(T("Autres valeurs"), rows)
    notes = [note(T("Lieu") + colon() + f"{_latlon_txt(lat, lon)} ; {tzcap}".replace(" ; ", pick(" ; ", "; "))),
             note(T("Algorithme de la NOAA (d'après Meeus) : précision d'environ une minute. Lever et coucher du bord supérieur du soleil, réfraction standard (zénith 90.833°), horizon dégagé."))]
    if guessed:
        notes.append(note(T("Fuseau horaire déduit de la position de la ville : vérifiez l'heure légale locale.")))
    if others:
        lang = pick("fr", "en")
        cities = geo.places()["cities"]
        res.add(T("Autres villes du même nom"),
                [note(f"{geo.city_name(j, lang)} ({', '.join(x for x in (geo.admin_name(j, lang), geo.country_name(cities[j][2], lang)) if x)})") for j in others[:4]]
                + [note(T("Précisez le pays, par ex. « %(c)s, %(p)s ».", c=geo.city_name(others[0], lang), p=geo.country_name(cities[others[0]][2], lang)))])
    if not tz:
        notes.append(note(T("Fuseau horaire inconnu : heures données en temps universel (UTC).")))
    res.add(T("Remarques"), notes)
    return True


def _moon_phase_answer(q, low, res):
    if not re.search(r"phase\s+(?:de\s+la\s+lune|lunaire)|[âa]ge\s+de\s+la\s+lune|moon\s+phase|phase\s+of\s+the\s+moon|lunar\s+phase|moon\s+age|age\s+of\s+the\s+moon|"
                     r"(?:quelle|what)\s+(?:lune|moon)", low):
        return False
    _, day = _split_date(low, res)
    if day is None:
        if re.search(r"\d{4}|\d", low):
            mm = re.search(rf"\b(?:en|in)\s+({_MONTH_RE})\s+(\d{{4}})", low)
            if not mm:
                raise ParseError(T("Date non reconnue : écrivez-la par ex. « 1er janvier 2026 » ou « 2026-01-01 »."))
        day = _today()
        res.volatile = True
    t = dt.datetime(day.year, day.month, day.day, 12, tzinfo=UTC)
    phases = _phases_around(t)
    day_start, day_end = dt.datetime(day.year, day.month, day.day, tzinfo=UTC), dt.datetime(day.year, day.month, day.day, tzinfo=UTC) + dt.timedelta(days=1)
    exact = next((p for p in phases if day_start <= p[2] < day_end), None)
    prev = max((p for p in phases if p[2] <= t), key=lambda p: p[2])
    nxt = min((p for p in phases if p[2] > t), key=lambda p: p[2])
    frac, waxing = _illumination(t)
    if exact:
        name = pick(_PHASES[exact[1]][1], _PHASES[exact[1]][2])
        when = T("à %(h)s UTC", h=_hm(exact[2]))
    else:
        names = {0: ("premier croissant", "waxing crescent"), 1: ("gibbeuse croissante", "waxing gibbous"), 2: ("gibbeuse décroissante", "waning gibbous"),
                 3: ("dernier croissant", "waning crescent")}
        name = pick(*names[prev[1]])
        when = None
    last_new = max((p for p in phases if p[1] == 0 and p[2] <= t), key=lambda p: p[2])
    age = (t - last_new[2]).total_seconds() / 86400
    res.interpretation(rf"\text{{{T('Lune')}, {_date_long(day)}}}", f"{T('Lune')}, {_date_long(day)}")
    res.add(T("Phase"), [item(latex=rf"\text{{{name}}}", text=name, caption=when)], primary=True)
    res.add(T("Fraction éclairée"), item(latex=rf"\approx {frac * 100:.0f}\,\%", text=f"≈ {frac * 100:.0f} %",
                                         caption=(T("croissante") if waxing else T("décroissante")) + pick(", à 12 h UTC", ", at 12:00 UTC")))
    pn, nn = pick(_PHASES[prev[1]][1], _PHASES[prev[1]][2]), pick(_PHASES[nxt[1]][1], _PHASES[nxt[1]][2])
    res.add(T("Autres valeurs"), [item(latex=rf"\approx {age:.1f}\ \text{{{T('jours')}}}", text=f"≈ {age:.1f} {T('jours')}", caption=T("âge de la lune (depuis la nouvelle lune)")),
                                  note(T("Phase précédente") + colon() + f"{pn}, {_date_long(prev[2].date())} {_hm(prev[2])} UTC"),
                                  note(T("Phase suivante") + colon() + f"{nn}, {_date_long(nxt[2].date())} {_hm(nxt[2])} UTC")])
    res.add(T("Remarque"), note(T("Instants des phases d'après Meeus (précision d'environ une minute) ; la phase est la même partout sur Terre, seule l'heure locale change.")))
    return True


def _next_phase_answer(q, low, res):
    m = re.search(r"(prochaine|next|suivante?|first|premi[eè]re)\s+(pleine\s+lune|nouvelle\s+lune|full\s+moon|new\s+moon|premier\s+quartier|dernier\s+quartier|first\s+quarter|last\s+quarter)"
                  r"|(pleine\s+lune|nouvelle\s+lune|full\s+moon|new\s+moon|premier\s+quartier|dernier\s+quartier|first\s+quarter|last\s+quarter)\s+(?:suivante|prochaine)", low)
    mlist = re.search(r"(pleines?\s+lunes?|nouvelles?\s+lunes?|full\s+moons?|new\s+moons?)\s+(?:de|en|in|of|for|du)\s+(?:(?:l'ann[ée]e|the\s+year)\s+)?"
                      rf"(?:({_MONTH_RE})\s+)?(\d{{4}})$", low)
    if not m and not mlist:
        return False
    word = (m.group(2) or m.group(3)) if m else mlist.group(1)
    kind = 2 if re.search(r"pleine|full", word) else 0 if re.search(r"nouvelle|new", word) else 1 if re.search(r"premier|first", word) else 3
    kname = pick(_PHASES[kind][1], _PHASES[kind][2])
    if mlist:
        year = int(mlist.group(3))
        month = _month_index(mlist.group(2)) if mlist.group(2) else None
        if not 1000 <= year <= 3000:
            raise ParseError(T("Année hors du domaine des formules (1000 à 3000)."))
        start = dt.datetime(year, month or 1, 1, tzinfo=UTC)
        end = dt.datetime(year + (month == 12 if month else 1), (month % 12 + 1) if month else 1, 1, tzinfo=UTC)
        k = math.floor((start - dt.datetime(2000, 1, 6, tzinfo=UTC)).total_seconds() / 86400 / 29.530588861) - 1
        found = []
        while True:
            t = _phase_utc(k + _PHASES[kind][0])
            if t >= end:
                break
            if t >= start:
                found.append(t)
            k += 1
        label = (f"{_MONTH_NAMES()[month - 1]} {year}" if month else str(year))
        res.interpretation(rf"\text{{{kname}, {label}}}", f"{kname}, {label}")
        res.add(T("Dates"), [item(latex=rf"\text{{{_date_long(t.date())}}}\ \ {_hm(t)}\ \text{{UTC}}", text=f"{_date_long(t.date())} {_hm(t)} UTC") for t in found], primary=True)
        res.add(T("Nombre"), item(latex=str(len(found)), text=str(len(found))))
        if kind == 2 and month is None and len(found) == 13:
            res.add(T("Remarque"), note(T("Treize pleines lunes cette année : l'une d'elles est une « lune bleue » (deuxième pleine lune d'un mois).")))
        res.add(T("Méthode"), note(T("Instants des phases d'après Meeus (précision d'environ une minute), en temps universel.")))
        return True
    rest = low[m.end():]
    _, day = _split_date(rest, res)
    if day is None:
        day = _today()
        res.volatile = True
        start = dt.datetime.now(UTC)
    else:
        start = dt.datetime(day.year, day.month, day.day, tzinfo=UTC)
    k = math.floor((start - dt.datetime(2000, 1, 6, tzinfo=UTC)).total_seconds() / 86400 / 29.530588861) - 1
    while True:
        t = _phase_utc(k + _PHASES[kind][0])
        if t > start:
            break
        k += 1
    after = _phase_utc(k + 1 + _PHASES[kind][0])
    res.interpretation(rf"\text{{{kname}}}\ \text{{{T('après le')}}}\ \text{{{_date_long(day)}}}", f"{kname} {T('après le')} {_date_long(day)}")
    res.add(T("Date"), [item(latex=rf"\text{{{_date_long(t.date())}}}", text=_date_long(t.date())),
                        item(latex=rf"{_hm(t)}\ \text{{UTC}}", text=f"{_hm(t)} UTC")], primary=True)
    paris = _zone("Europe/Paris") if pick(True, False) else None
    rows = []
    if paris:
        lt = t.astimezone(paris)
        rows.append(item(latex=rf"\text{{{_date_long(lt.date())}}}\ \ {_hm(lt)}\ ({_offset_txt(lt)})", text=f"{_date_long(lt.date())} {_hm(lt)} ({_offset_txt(lt)})",
                         caption="heure de Paris"))
    rows.append(note(T("La suivante") + colon() + f"{_date_long(after.date())} {_hm(after)} UTC"))
    rows.append(item(latex=rf"\approx {(t - start).total_seconds() / 86400:.1f}\ \text{{{T('jours')}}}", text=f"≈ {(t - start).total_seconds() / 86400:.1f} {T('jours')}",
                     caption=T("après la date donnée")))
    res.add(T("Autres valeurs"), rows)
    res.add(T("Méthode"), note(T("Instants des phases d'après Meeus (précision d'environ une minute), en temps universel.")))
    return True


def _MONTH_NAMES():
    return pick(["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"],
                ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"])


_SEASON_WORDS = [
    (r"[ée]quinoxe\s+de\s+printemps|[ée]quinoxe\s+de\s+mars|spring\s+equinox|vernal\s+equinox|march\s+equinox", 0),
    (r"solstice\s+d'[ée]t[ée]|solstice\s+de\s+juin|summer\s+solstice|june\s+solstice", 1),
    (r"[ée]quinoxe\s+d'automne|[ée]quinoxe\s+de\s+septembre|autumn(?:al)?\s+equinox|fall\s+equinox|september\s+equinox", 2),
    (r"solstice\s+d'hiver|solstice\s+de\s+d[ée]cembre|winter\s+solstice|december\s+solstice", 3),
]
_SEASON_NAMES = [("équinoxe de mars (printemps)", "March equinox (spring)"), ("solstice de juin (été)", "June solstice (summer)"),
                 ("équinoxe de septembre (automne)", "September equinox (autumn)"), ("solstice de décembre (hiver)", "December solstice (winter)")]


def _season_answer(q, low, res):
    which = next((w for rx, w in _SEASON_WORDS if re.search(rx, low)), None)
    all_ = re.search(r"solstices?\s+(?:et|and)\s+(?:les\s+)?[ée]quinoxes?|[ée]quinoxes?\s+(?:et|and)\s+(?:les\s+)?solstices?|(?:dates?\s+des\s+)?saisons\s+(?:de\s+|en\s+)?\d{4}|seasons\s+(?:of\s+|in\s+)?\d{4}", low)
    if which is None and not all_:
        if re.fullmatch(r"(?:(?:la\s+)?date\s+du\s+|(?:le\s+)?prochain\s+|the\s+next\s+|next\s+)?(?:solstice|[ée]quinoxe|equinox)(?:\s+(?:de\s+|en\s+|in\s+)?\d{4})?", low):
            all_ = True
        else:
            return False
    my = re.search(r"\b(\d{4})\b", low)
    if my:
        year = int(my.group(1))
    else:
        year = _today().year
        res.volatile = True
    if not 1000 <= year <= 3000:
        raise ParseError(T("Année hors du domaine des formules (1000 à 3000)."))
    tz = _zone("Europe/Paris") if pick(True, False) else None
    if which is not None and not all_:
        t = _season(year, which)
        res.interpretation(rf"\text{{{pick(*_SEASON_NAMES[which])} {year}}}", f"{pick(*_SEASON_NAMES[which])} {year}")
        res.add(T("Date"), [item(latex=rf"\text{{{_date_long(t.date())}}}", text=_date_long(t.date())), item(latex=rf"{_hm(t)}\ \text{{UTC}}", text=f"{_hm(t)} UTC")], primary=True)
        rows = []
        if tz:
            lt = t.astimezone(tz)
            rows.append(item(latex=rf"\text{{{_date_long(lt.date())}}}\ \ {_hm(lt)}\ ({_offset_txt(lt)})", text=f"{_date_long(lt.date())} {_hm(lt)} ({_offset_txt(lt)})", caption="heure de Paris"))
        decl = {0: 0.0, 1: 23.44, 2: 0.0, 3: -23.44}[which]
        rows.append(item(latex=rf"\delta \approx {decl:+.2f}^\circ", text=f"δ ≈ {decl:+.2f}°", caption=T("déclinaison du soleil")))
        if which in (1, 3):
            rows.append(note(T("Jour le plus long de l'année dans l'hémisphère Nord, le plus court dans l'hémisphère Sud.") if which == 1 else
                             T("Jour le plus court de l'année dans l'hémisphère Nord, le plus long dans l'hémisphère Sud.")))
        else:
            rows.append(note(T("Le soleil passe à la verticale de l'équateur ; jour et nuit durent environ 12 h partout.")))
        res.add(T("Autres valeurs"), rows)
        res.add(T("Remarque"), note(T("Saisons nommées pour l'hémisphère Nord (inversées dans l'hémisphère Sud). Calcul d'après Meeus, précision d'environ une minute.")))
        return True
    res.interpretation(rf"\text{{{T('solstices et équinoxes')} {year}}}", f"{T('solstices et équinoxes')} {year}")
    rows = []
    for w in range(4):
        t = _season(year, w)
        rows.append(item(latex=rf"\text{{{pick(*_SEASON_NAMES[w])}}}\colon\ \text{{{_date_long(t.date())}}}\ \ {_hm(t)}\ \text{{UTC}}" if not pick(True, False) else
                         rf"\text{{{pick(*_SEASON_NAMES[w])}}} : \text{{{_date_long(t.date())}}}\ \ {_hm(t)}\ \text{{UTC}}",
                         text=f"{pick(*_SEASON_NAMES[w])}{colon()}{_date_long(t.date())} {_hm(t)} UTC"))
    res.add(T("Dates"), rows, primary=True)
    lens = [(_season(year, w + 1 if w < 3 else 0) if w < 3 else _season(year + 1, 0)) - _season(year, w) for w in range(4)]
    res.add(T("Durée des saisons"), note(pick(" ; ", "; ").join(f"{pick(['printemps', 'été', 'automne', 'hiver'][w], ['spring', 'summer', 'autumn', 'winter'][w])}{colon()}"
                                                                 f"{lens[w].total_seconds() / 86400:.2f} {T('jours')}" for w in range(4))))
    res.add(T("Remarque"), note(T("Saisons nommées pour l'hémisphère Nord (inversées dans l'hémisphère Sud). Calcul d'après Meeus, précision d'environ une minute.")))
    return True


# ================================================================== dispatcher

_CUE = re.compile(r"soleil|solaire|sunrise|sunset|\bsun\b|solar|dur[ée]e\s+du\s+jour|longueur\s+du\s+jour|day\s*length|length\s+of\s+(?:the\s+)?day|daylight|cr[ée]puscule|aube|twilight|"
                  r"\blune|lunaire|\bmoons?\b|lunar|solstice|[ée]quinoxe|equinox|saisons\s+(?:de\s+|en\s+)?\d{4}|seasons\s+(?:of\s+|in\s+)?\d{4}", re.I)


def handle_ephemerides(q, res):
    low = q.lower().replace("’", "'").strip()
    if not _CUE.search(low):
        return False
    for sub in (_season_answer, _next_phase_answer, _moon_phase_answer, _sun_answer):
        if sub(q, low, res):
            return True
    return False
