"""Science and everyday phrasings (round 26): travel times and paces in other words, round-trip average speed, race
distances, reading by pages, seats in rows, map scales; a year and a day on the planets, sidereal and
mean solar days, speed of sound in water, solar constant, temperature of the Sun; Laplace force, electrolysis, elastic
energy, damped oscillator, Hz ↔ rad/s, revolutions per minute, peak and RMS voltage, saturation vapour pressure, humidex
from the dew point, Wheatstone bridge, bridge rectifier; first ionisation energies, nuclear magic numbers, Hill sphere,
Greek alphabet, centuries. Other wordings are rewritten and handed to the handler that knows the question."""

from __future__ import annotations

import math
import re

from ..i18n import T, pick
from ..parsing import ParseError
from .common import HANDLERS, note
from .home import _eq, _f, _t

_NUM = r"(\d+(?:\.\d+)?)"


_busy = []


def _dispatch(q2, res):
    """Hand a rewritten query to the other handlers (this one stays out of the way meanwhile: no rewrite loops)."""
    _busy.append(q2)
    try:
        return any(h(q2, res) for h in HANDLERS if h.__name__ != "handle_generic")
    finally:
        _busy.pop()


def _hms(seconds):
    """3725 -> « 1 h 02 min 05 s »."""
    s = int(round(seconds))
    h, rest = divmod(s, 3600)
    m, s = divmod(rest, 60)
    if h:
        return f"{h} h {m:02d} min" + (f" {s:02d} s" if s else "")
    return f"{m} min {s:02d} s" if m else f"{s} s"


def _duration(text):
    """« 1 h 45 », « 1:45 », « 2 h 30 min », « 90 min » -> seconds (None if none)."""
    t = text.strip()
    m = re.fullmatch(r"(\d+):(\d{2})(?::(\d{2}))?", t)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3) or 0)
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h(?:eures?|ours?|rs?)?)?\s*(?:(\d+(?:\.\d+)?)\s*(?:min(?:utes?)?|mn|')?)?\s*"
                     r"(?:(\d+)\s*(?:s|sec|secondes?|seconds?|\"))?", t)
    if not m or not any(m.groups()):
        return None
    h, mi, s = (float(g) if g else 0 for g in m.groups())
    if not m.group(1) and m.group(2) and not re.search(r"min|mn|'", t):
        return None                              # a bare number is not a duration
    return h * 3600 + mi * 60 + s


# ================================================================== rewrites to other handlers

_REWRITES = [
    # « semi en 1 h 45 », "half in 1:45": the pace, answered by everyday.py
    (r"semi(?:[- ]marathon)?\s+en\s+(\d.*)", r"allure pour un semi-marathon en \1"),
    (r"marathon\s+en\s+(\d.*)", r"allure pour un marathon en \1"),
    (r"half(?:[- ]marathon)?\s+in\s+(\d.*)", r"pace for a half marathon in \1"),
    (r"marathon\s+in\s+(\d.*)", r"pace for a marathon in \1"),
    # « croissance bactérienne doublement 20 min en 3 h »: everyday_physics answers « … doublement toutes les 20 min … »
    (r"((?:croissance|population|culture|colonie)\s+(?:bact[eé]rienne|de\s+bact[eé]ries)\s+(?:avec\s+)?(?:un\s+)?(?:temps\s+de\s+)?doublement)\s+(?:de\s+|en\s+)?(\d.*)",
     r"\1 toutes les \2"),
    # « temps de trajet (de) 300 km à 90 km/h »
    (r"(?:le\s+|quel\s+est\s+le\s+)?temps\s+de\s+(?:trajet|parcours|voyage)\s+(?:de\s+|pour\s+)?(\d.*?)\s+[aà]\s+(\d.*)", r"temps pour \1 à \2"),
    # "100 km at 50 km/h", "time for 100 m at 10 m/s"
    (r"(?:(?:the\s+)?time\s+(?:for|to\s+(?:cover|go|drive|do))\s+)?(\d+(?:\.\d+)?\s*(?:km|m|mi|miles?))\s+at\s+(\d+(?:\.\d+)?\s*(?:km/h|mph|m/s))",
     r"time to travel \1 at \2"),
    # "80 km/h for 2 h 30 min", « 90 km/h pendant 2 h »
    (r"(\d+(?:\.\d+)?\s*(?:km/h|mph|m/s))\s+for\s+(\d.*)", r"distance traveled at \1 in \2"),
    (r"(\d+(?:\.\d+)?\s*(?:km/h|m/s))\s+pendant\s+(\d.*)", r"distance parcourue à \1 en \2"),
    # "moon distance", « distance de la Lune »
    (r"(?:the\s+)?(?:moon|lunar)\s+distance|(?:the\s+)?distance\s+(?:to|of)\s+the\s+moon|(?:la\s+)?distance\s+(?:de\s+la|[aà]\s+la)\s+lune", "distance Terre-Lune"),
    # "how fast is the speed of light", "how fast is light"
    (r"how\s+fast\s+is\s+(?:the\s+speed\s+of\s+)?light|how\s+fast\s+does\s+light\s+travel", "speed of light"),
    # "sound level 80 dB", « niveau sonore 80 dB »
    (r"(?:sound\s+(?:pressure\s+)?level|niveau\s+(?:sonore|d'intensit[eé]\s+sonore))\s+(?:of\s+|de\s+)?(\d+(?:\.\d+)?)\s*db", r"\1 dB en intensité"),
    # "power of a 100 hp engine in kW", « puissance d'un moteur de 100 ch en kW »
    (r"(?:the\s+)?power\s+of\s+an?\s+(\d+(?:\.\d+)?)\s*(hp|bhp|ps|kw)\s+(?:engine|motor|car)\s+in\s+(kw|hp|w|ch)", r"\1 \2 in \3"),
    (r"(?:la\s+)?(?:puissance|pouvoir)\s+d'un\s+(?:moteur|v[eé]hicule|voiture)\s+de\s+(\d+(?:\.\d+)?)\s*(ch|cv|kw|hp)\s+en\s+(kw|ch|cv|w|hp)", r"\1 \2 en \3"),
    # "dew point 20 C 50% relative humidity", « point de rosée 20 °C 50 % d'humidité relative »
    (r"dew\s+point\s+(?:at\s+|for\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*c\s+(?:and\s+|with\s+|,\s*)?(\d+(?:\.\d+)?)\s*%\s*(?:relative\s+)?humidity",
     r"dew point at \1 C and \2% humidity"),
    (r"point\s+de\s+ros[eé]e\s+(?:[aà]\s+|pour\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*c\s+(?:et\s+|avec\s+|,\s*)?(\d+(?:\.\d+)?)\s*%\s*(?:d'humidit[eé](?:\s+relative)?|hr|d'hr)",
     r"point de rosée à \1 °C et \2 %"),
    # « potentiel d'électrode Zn2+/Zn … »
    (r"(?:le\s+)?potentiel\s+d'[eé]lectrode\s+(.+)", r"équation de Nernst \1"),
    (r"(?:the\s+)?electrode\s+potential\s+(?:of\s+)?(.+)", r"Nernst equation \1"),
    # "maximum heart rate at 40"
    (r"(max(?:imum|imal)?\s+heart\s+rate\s+(?:at|for)\s+(?:age\s+)?\d+)", r"\1 years"),
    (r"(fr[eé]quence\s+cardiaque\s+max(?:imale)?\s+(?:[aà]|pour)\s+\d+)", r"\1 ans"),
    # « natation calories 1 heure 70 kg », "swimming calories 1 h 70 kg"
    (r"(?:natation|nage)\s+calories\s+(.+)", r"calories brûlées en nageant \1"),
    (r"swimming\s+calories\s+(.+)", r"calories burned swimming \1"),
    # "unicode of €", "unicode of the letter z"
    (r"(?:the\s+)?unicode\s+(?:code\s+)?(?:of|for)\s+(?:the\s+)?(?:letter\s+|character\s+|symbol\s+|sign\s+)?(\S+)", r"unicode code point of \1"),
    (r"(?:le\s+)?(?:code\s+)?unicode\s+(?:de\s+la\s+lettre\s+|du\s+caract[eè]re\s+|du\s+symbole\s+|du\s+signe\s+)(\S+)", r"code unicode de \1"),
    # « durée entre le 1er janvier 2025 et le 14 juillet 2025 », « jours entre le … et le … »
    (r"(?:la\s+)?(?:dur[eé]e|temps|[eé]cart|jours?)\s+(?:entre|du|depuis)\s+(?:le\s+)?(.+?)\s+(?:et|au|jusqu'au)\s+(?:le\s+)?(.+)",
     r"nombre de jours entre le \1 et le \2"),
    # « date du 14 juillet 1789 », « jour du 14 juillet 1789 »
    (r"(?:la\s+)?(?:date|jour)\s+du\s+(\d{1,2}(?:er)?\s+[a-zéû]+\s+\d{3,4})", r"quel jour de la semaine était le \1"),
    # « do majeur », « la mineur », "C major", "F# minor"
    (r"((?:do|r[eé]|mi|fa|sol|la|si)(?:\s*(?:#|♯|di[eè]se|b|♭|b[eé]mol))?\s+(?:majeur|mineur))", r"gamme de \1"),
    (r"([a-g](?:\s*(?:#|♯|b|♭|sharp|flat))?\s+(?:major|minor))", r"\1 scale"),
    # « champ dans un solénoïde n = 1000 spires/m, I = 2 A »
    (r"(?:le\s+)?champ\s+(?:dans|d'un|au\s+centre\s+d'un)\s+(?:un\s+)?(sol[eé]no[iï]de.*)", r"champ magnétique dans un \1"),
    (r"(?:the\s+)?field\s+(?:in|inside|of)\s+(?:a\s+)?(solenoid.*)", r"magnetic field in a \1"),
    # « terrain de 30 m sur 20 m (surface) », "garden 30 m by 20 m area"
    (r"(?:la\s+)?(?:surface|superficie|aire)?\s*(?:d'un\s+|du\s+)?(?:terrain|jardin|champ|pi[eè]ce|salle|chambre|parcelle)\s+(?:de\s+)?"
     r"(\d+(?:\.\d+)?)\s*m\s+(?:sur|par|x|×)\s+(\d+(?:\.\d+)?)\s*m(?:\s+(?:surface|superficie|aire))?", r"aire d'un rectangle de \1 m sur \2 m"),
    (r"(?:the\s+)?(?:area\s+of\s+)?(?:a\s+)?(?:garden|field|plot|room|yard|lot)\s+(\d+(?:\.\d+)?)\s*m\s+(?:by|x|×)\s+(\d+(?:\.\d+)?)\s*m(?:\s+area)?",
     r"area of a rectangle \1 m by \2 m"),
    # "swimming pool volume 10 m by 5 m by 2 m", « volume d'une piscine de 10 m sur 5 m sur 2 m »
    (r"(?:the\s+)?(?:volume\s+of\s+(?:a|the)\s+)?(?:swimming\s+)?pool(?:\s+volume)?\s+(?:of\s+)?(\d+(?:\.\d+)?\s*m)\s+(?:by|x|×)\s+(\d+(?:\.\d+)?\s*m)\s+(?:by|x|×)\s+(\d+(?:\.\d+)?\s*m)(?:\s+deep)?",
     r"volume of a box \1 by \2 by \3"),
    (r"(?:le\s+)?(?:volume\s+(?:d'une|de\s+la)\s+)?piscine(?:\s+volume)?\s+(?:de\s+)?(\d+(?:\.\d+)?\s*m)\s+(?:sur|par|x|×)\s+(\d+(?:\.\d+)?\s*m)\s+(?:sur|par|x|×|et)\s+(\d+(?:\.\d+)?\s*m)(?:\s+de\s+profondeur)?",
     r"volume d'un pavé de \1 sur \2 sur \3"),
    # « vitesse de lecture 250 mots par minute 10000 mots »
    (r"(?:la\s+)?vitesse\s+de\s+lecture\s+(?:de\s+)?(\d+)\s*mots\s*(?:par|/)\s*min(?:ute)?\s+(?:pour\s+)?(\d[\d ]*)\s*mots",
     r"temps de lecture de \2 mots à \1 mots par minute"),
    (r"(?:the\s+)?reading\s+speed\s+(?:of\s+)?(\d+)\s*(?:words\s+per\s+minute|wpm)\s+(?:for\s+)?(\d[\d,]*)\s*words", r"reading time \2 words at \1 words per minute"),
]


def _rewrite(text, res):
    """Rewrite ``text`` (case kept: formulas and note names need it) and hand it over; a rewrite that no handler takes is
    dropped, and the original query goes on its way."""
    for pat, rep in _REWRITES:
        m = re.fullmatch(pat, text, re.I)
        if m:
            q2 = m.expand(rep) if "\\" in rep else rep
            if _try(text, res) or _try(q2, res):        # a handler that knows the wording as typed keeps it
                return True
    return False


def _try(q2, res):
    try:
        return _dispatch(q2, res)
    except ParseError:
        return False


# ================================================================== chemical equations written with « = » or in capitals

_ELEMENTS = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru "
                "Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn "
                "Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr".split())


def _caps_formula(tok):
    """« NACL » -> « NaCl »: an all-capitals formula read with one-letter elements first, two-letter ones when needed."""
    def walk(s):
        if not s:
            return ""
        m = re.match(r"\d+", s)
        if m:
            rest = walk(s[m.end():])
            return None if rest is None else m.group(0) + rest
        for k in (1, 2):
            sym = s[:k].capitalize()
            if len(s) >= k and s[:k].isalpha() and sym in _ELEMENTS:
                rest = walk(s[k:])
                if rest is not None:
                    return sym + rest
        return None
    return walk(tok)


def _chem_equation(q, res):
    t = q.strip()
    if "=" not in t or t.count("=") != 1 or not re.fullmatch(r"[A-Za-z0-9()\s+=]+", t):
        return False
    sides = t.split("=")
    toks = [s.strip() for side in sides for s in side.split("+")]
    if not all(re.fullmatch(r"\d*[A-Za-z][A-Za-z0-9()]*", s) for s in toks) or not all(re.search(r"[A-Z]", s) for s in toks):
        return False
    if any(len(re.findall(r"[a-z]", s)) and not s[0].isupper() and not s[0].isdigit() for s in toks):
        return False
    if t.isupper() or any(s.isupper() and len(s) > 1 and not re.fullmatch(r"(?:[A-Z]\d*)+", s) for s in toks):
        fixed = []
        for side in sides:
            parts = []
            for s in side.split("+"):
                s = s.strip()
                f = s if not s.isupper() else _caps_formula(s)
                if f is None:
                    return False
                parts.append(f)
            fixed.append(" + ".join(parts))
    else:
        fixed = [" + ".join(s.strip() for s in side.split("+")) for side in sides]
    if _try(t, res):                                     # SEND + MORE = MONEY is a cryptarithm, not a reaction
        return True
    return _dispatch(f"{fixed[0]} -> {fixed[1]}", res)


# ================================================================== travel, races, reading, counts

_HALF, _FULL = 21.0975, 42.195


def _round_trip(low, res):
    m = (re.fullmatch(r"(?:la\s+)?vitesse\s+moyenne\s+(?:(?:sur\s+)?(?:un|l')\s*aller[- ]retour\s+)?(?:[aà]\s+l')?aller\s+(?:[aà]\s+)?" + _NUM +
                      r"\s*(km/h|m/s|mph)\s*,?\s*(?:et\s+)?(?:au\s+)?retour\s+(?:[aà]\s+)?" + _NUM + r"\s*(?:km/h|m/s|mph)", low)
         or re.fullmatch(r"(?:the\s+)?average\s+speed\s+(?:of\s+a\s+round\s+trip\s+)?(?:going\s+|there\s+)?(?:at\s+)?" + _NUM +
                         r"\s*(km/h|m/s|mph)\s*(?:there\s+)?,?\s*(?:and\s+)?(?:coming\s+)?back\s+(?:at\s+)?" + _NUM + r"\s*(?:km/h|m/s|mph)(?:\s+back)?", low))
    if not m:
        return False
    a, unit, b = float(m.group(1)), m.group(2), float(m.group(3))
    if a <= 0 or b <= 0:
        raise ParseError(T("Les vitesses doivent être positives."))
    v = 2 * a * b / (a + b)
    res.interpretation(rf"v_1 = {_f(a)}\ \text{{{unit}}},\ v_2 = {_f(b)}\ \text{{{unit}}}", f"v₁ = {_f(a)} {unit}, v₂ = {_f(b)} {unit}")
    res.add(T("Vitesse moyenne"), [_eq(rf"\bar v = \frac{{2 v_1 v_2}}{{v_1 + v_2}} = \frac{{2 \times {_f(a)} \times {_f(b)}}}{{{_f(a)} + {_f(b)}}} = {_f(v, 5)}\ \text{{{unit}}}",
                                       f"v̄ = 2 v₁ v₂ / (v₁ + v₂) = 2 × {_f(a)} × {_f(b)} / ({_f(a)} + {_f(b)}) = {_f(v, 5)} {unit}")], primary=True)
    res.add(T("Explication"), note(T("Même distance à l'aller et au retour : la moyenne est harmonique, pas (v₁ + v₂)/2 = %(m)s %(u)s, "
                                     "car on roule plus longtemps à la vitesse la plus faible.", m=_f((a + b) / 2, 5), u=unit)))
    return True


def _race(low, res):
    """Half marathon and marathon: the distance (a pace for a target time is a rewrite, for everyday.py)."""
    half = r"(?:semi(?:[- ]marathon)?|half(?:[- ]marathon)?)"
    full = r"(?:marathon)"
    m = re.fullmatch(rf"(?:(?:la\s+)?(?:distance|longueur)\s+(?:d'un|du)\s+|(?:the\s+)?(?:distance|length)\s+of\s+(?:an?|the)\s+|how\s+long\s+is\s+(?:an?|the)\s+|"
                     rf"combien\s+(?:de\s+km\s+)?(?:fait|mesure)\s+(?:un|le)\s+)?({half}|{full})(?:\s+(?:en|in)\s+(km|kilom[eè]tres?|miles?|m|m[eè]tres?|meters?))?", low)
    if m:
        d = _HALF if not m.group(1).startswith("mar") else _FULL
        name = T("semi-marathon") if d == _HALF else T("marathon")
        res.interpretation(rf"\text{{{name}}}", name)
        unit = (m.group(2) or "").lower()
        rows = [_eq(rf"{_f(d, 6)}\ \text{{km}}", f"{_f(d, 6)} km"), _eq(rf"{_f(d / 1.609344, 5)}\ \text{{miles}}", f"{_f(d / 1.609344, 5)} miles"),
                _eq(rf"{d * 1000:g}\ \text{{m}}", f"{d * 1000:g} m")]
        if unit.startswith("mi"):
            rows = [rows[1], rows[0], rows[2]]
        elif unit.startswith(("m", "mè", "me")) and not unit.startswith("mi"):
            rows = [rows[2], rows[0], rows[1]]
        res.add(T("Distance"), rows, primary=True)
        res.add(T("Remarque"), note(T("Distance officielle du marathon (World Athletics) : 42,195 km, fixée en 1921 ; le semi-marathon en est la moitié.")))
        return True
    return False


def _pages(low, res):
    m = (re.fullmatch(r"(?:le\s+)?temps\s+(?:pour|de)\s+(?:lire|lecture\s+de)\s+" + _NUM + r"\s*pages\s+[aà]\s+" + _NUM + r"\s*pages\s*(?:par|/|à\s+l')\s*(heure|h|minute|min)", low)
         or re.fullmatch(r"(?:the\s+)?(?:time\s+to\s+read|how\s+long\s+to\s+read)\s+" + _NUM + r"\s*pages\s+at\s+" + _NUM + r"\s*pages\s*(?:per|an?|/)\s*(hour|h|minute|min)", low))
    if m:
        n, rate = float(m.group(1)), float(m.group(2))
        if n <= 0 or rate <= 0:
            return False
        per_h = rate if m.group(3).startswith("h") else rate * 60
        secs = n / per_h * 3600
        res.interpretation(rf"{_f(n)}\ \text{{pages}},\ {_f(per_h)}\ \text{{{T('pages par heure')}}}", f"{_f(n)} pages, {_f(per_h)} {T('pages par heure')}")
        res.add(T("Temps de lecture"), _eq(rf"\frac{{{_f(n)}}}{{{_f(per_h)}}} = {_f(n / per_h, 4)}\ \text{{h}}", f"{_f(n)} / {_f(per_h)} = {_f(n / per_h, 4)} h",
                                           caption=_hms(secs)), primary=True)
        return True
    m = re.fullmatch(r"(\d[\d,]*)\s*words?\s+(?:in|to|as)\s+pages|(?:combien\s+de\s+pages\s+(?:pour|font)\s+)?(\d[\d ]*)\s*mots\s+(?:en|=)\s*pages", low)
    if not m:
        return False
    n = int(re.sub(r"[ ,]", "", m.group(1) or m.group(2)))
    if n <= 0:
        return False
    res.interpretation(rf"\text{{{T('%(n)s mots', n=n)}}}", T("%(n)s mots", n=n))
    res.add(T("Nombre de pages"), [_t(T("≈ %(p)s pages en simple interligne (500 mots par page)", p=_f(n / 500, 3))),
                                   _t(T("≈ %(p)s pages en double interligne (250 mots par page)", p=_f(n / 250, 3)))], primary=True)
    res.add(T("Remarque"), note(T("Ordres de grandeur pour un texte en police de 12 points sur une page A4 ou Letter ; un roman imprimé compte "
                                  "plutôt 250 à 300 mots par page.")))
    return True


def _rows(low, res):
    m = (re.fullmatch(r"(?:le\s+)?nombre\s+de\s+(si[eè]ges|places|chaises)\s+(?:dans|d')\s*(?:un|une|le|la)\s+[\w-]+\s+(?:de|avec)\s+(\d+)\s*rang(?:s|[eé]es?)\s+de\s+(\d+)(?:\s+(?:si[eè]ges|places|chaises))?", low)
         or re.fullmatch(r"how\s+many\s+(seats|chairs|places)\s+(?:are\s+)?in\s+an?\s+[\w-]+\s+with\s+(\d+)\s*rows\s+of\s+(\d+)(?:\s+(?:seats|chairs))?", low))
    if not m:
        return False
    r, c = int(m.group(2)), int(m.group(3))
    res.interpretation(rf"{r}\ \text{{{T('rangées')}}} \times {c}", f"{r} {T('rangées')} × {c}")
    res.add(T("Nombre de places"), _eq(rf"{r} \times {c} = {r * c}", f"{r} × {c} = {r * c}"), primary=True)
    return True


def _map_scale(low, res):
    m = (re.fullmatch(r"(?:(?:une\s+)?(?:carte|plan)\s+(?:au|à\s+l'[eé]chelle)\s+|(?:l')?[eé]chelle\s+(?:de\s+)?)1\s*[:/]\s*(\d[\d ]*)\s*,?\s*(?:carte\s+|sur\s+la\s+carte\s+)?" + _NUM + r"\s*(mm|cm)(?:\s+sur\s+la\s+carte)?", low)
         or re.fullmatch(r"(?:(?:a\s+)?map\s+(?:at\s+|with\s+(?:a\s+)?scale\s+)?|(?:map\s+)?scale\s+)1\s*[:/]\s*(\d[\d,]*)\s*,?\s*(?:map\s+|on\s+the\s+map\s+)?" + _NUM + r"\s*(mm|cm)(?:\s+on\s+the\s+map)?", low))
    if not m:
        return False
    k = int(re.sub(r"[ ,]", "", m.group(1)))
    d = float(m.group(2)) * (0.1 if m.group(3) == "mm" else 1)
    if k <= 0 or d <= 0:
        return False
    real_m = d * k / 100
    shown = f"{_f(real_m / 1000, 4)} km" if real_m >= 1000 else f"{_f(real_m, 4)} m"
    res.interpretation(rf"1:{k},\ {_f(d)}\ \text{{cm}}", f"1:{k}, {_f(d)} cm")
    res.add(T("Distance réelle"), _eq(rf"{_f(d)}\ \text{{cm}} \times {k} = {d * k:g}\ \text{{cm}} = \text{{{shown}}}", f"{_f(d)} cm × {k} = {d * k:g} cm = {shown}"),
            primary=True)
    res.add(T("Repère"), note(T("À cette échelle, 1 cm sur la carte vaut %(v)s sur le terrain.",
                                v=f"{_f(k / 100000, 4)} km" if k >= 100000 else f"{_f(k / 100, 4)} m")))
    return True


# ================================================================== astronomy facts

# NASA Planetary Fact Sheet (nssdc.gsfc.nasa.gov): sidereal rotation (h, negative = retrograde), length of the solar day (h)
_ROTATION = {"Mercure": (1407.6, 4222.6), "Vénus": (-5832.5, 2802.0), "Terre": (23.9345, 24.0), "Lune": (655.72, 708.73),
             "Mars": (24.6229, 24.6597), "Jupiter": (9.925, 9.926), "Saturne": (10.656, 10.656), "Uranus": (-17.24, 17.24), "Neptune": (16.11, 16.11)}
_ORBIT_DAYS = {"Mercure": 87.969, "Vénus": 224.701, "Terre": 365.256, "Mars": 686.980, "Jupiter": 4332.59, "Saturne": 10759.22,
               "Uranus": 30688.5, "Neptune": 60182.0}
_PLANETS = {"mercure": "Mercure", "mercury": "Mercure", "venus": "Vénus", "mars": "Mars", "jupiter": "Jupiter", "saturne": "Saturne",
            "saturn": "Saturne", "uranus": "Uranus", "neptune": "Neptune", "terre": "Terre", "earth": "Terre", "lune": "Lune", "moon": "Lune"}
_PLANET_EN = {"Mercure": "Mercury", "Vénus": "Venus", "Terre": "Earth", "Lune": "the Moon", "Saturne": "Saturn"}
_PL = r"(mercure|mercury|venus|mars|jupiter|saturne|saturn|uranus|neptune|terre|earth|lune|moon)"


def _pname(key):
    return pick({"Terre": "la Terre", "Lune": "la Lune"}.get(key, key), _PLANET_EN.get(key, key))


def _dh(hours):
    """Hours as « 24 h 39 min 35 s » or, from 3 days on, in days."""
    if abs(hours) >= 72:
        return T("%(d)s jours", d=_f(abs(hours) / 24, 5))
    return _hms(abs(hours) * 3600)


def _planet_year(u, res):
    m = (re.fullmatch(r"(?:1\s+|une\s+|l')?an(?:n[eé]e)?\s+(?:sur|de)\s+" + _PL + r"(?:\s+en\s+(jours|ann[eé]es|ans)(?:\s+terrestres)?)?", u)
         or re.fullmatch(r"(?:la\s+)?dur[eé]e\s+d'?\s*une?\s+ann[eé]e\s+(?:sur|de)\s+" + _PL + r"()", u)
         or re.fullmatch(r"(?:la\s+)?p[eé]riode\s+de\s+r[eé]volution\s+de\s+" + _PL + r"()", u)
         or re.fullmatch(r"(?:how\s+long\s+is\s+)?(?:1\s+|one\s+|a\s+)?year\s+on\s+" + _PL + r"(?:\s+in\s+(days|earth\s+days|years|earth\s+years))?", u)
         or re.fullmatch(r"(?:the\s+)?(?:orbital\s+period|length\s+of\s+(?:a|the)\s+year)\s+(?:of|on)\s+" + _PL + r"()", u))
    if not m:
        return False
    key = _PLANETS[m.group(1)]
    if key == "Lune":
        return False
    days = _ORBIT_DAYS[key]
    years = days / _ORBIT_DAYS["Terre"]
    want_years = (m.group(2) or "").startswith(("an", "ye", "ea")) and "day" not in (m.group(2) or "")
    name = _pname(key)
    res.interpretation(rf"\text{{{T('année de %(p)s', p=name)}}}", T("année de %(p)s", p=name))
    rows = [_eq(rf"{_f(days, 6)}\ \text{{{T('jours terrestres')}}}", f"{_f(days, 6)} {T('jours terrestres')}"),
            _eq(rf"{_f(years, 5)}\ \text{{{T('années terrestres')}}}", f"{_f(years, 5)} {T('années terrestres')}")]
    if want_years:
        rows.reverse()
    sol = _ROTATION[key][1]
    if key not in ("Terre",):
        rows.append(_t(T("≈ %(n)s jours locaux (jours solaires de %(p)s)", n=_f(days * 24 / sol, 5), p=name)))
    res.add(T("Durée de l'année"), rows, primary=True)
    res.add(T("Source"), note(T("Période de révolution sidérale (NASA, Planetary Fact Sheet).")))
    return True


def _planet_day(u, res):
    m = (re.fullmatch(r"(?:la\s+)?(?:dur[eé]e|longueur)\s+(?:du|d'un)\s+jour\s+(?:sur|de)\s+" + _PL, u)
         or re.fullmatch(r"(?:un\s+)?jour\s+sur\s+" + _PL, u)
         or re.fullmatch(r"(?:the\s+)?(?:day\s+length|length\s+of\s+(?:a\s+)?day|how\s+long\s+is\s+a\s+day)\s+on\s+" + _PL, u)
         or re.fullmatch(r"(?:a\s+)?day\s+on\s+" + _PL, u)
         or re.fullmatch(r"(?:la\s+)?p[eé]riode\s+de\s+rotation\s+de\s+" + _PL + r"|(?:the\s+)?rotation\s+period\s+of\s+" + _PL, u))
    if not m:
        return False
    key = _PLANETS[next(g for g in m.groups() if g)]
    rot, sol = _ROTATION[key]
    name = _pname(key)
    res.interpretation(rf"\text{{{T('jour de %(p)s', p=name)}}}", T("jour de %(p)s", p=name))
    rows = [_t(_dh(sol), caption=T("jour solaire : d'un midi au suivant")),
            _t(_dh(rot), caption=T("rotation sidérale : un tour par rapport aux étoiles") + (T(", rétrograde") if rot < 0 else ""))]
    res.add(T("Durée du jour"), rows, primary=True)
    extra = {"Mars": T("Un jour martien s'appelle un sol : 24 h 39 min 35 s."),
             "Vénus": T("Vénus tourne à l'envers et si lentement que son jour solaire (116,75 jours) est plus court que sa rotation (243 jours)."),
             "Mercure": T("Sur Mercure, un jour solaire dure deux années mercuriennes (175,94 jours contre 87,97).")}.get(key)
    notes = ([note(extra)] if extra else []) + [note(T("Source : NASA, Planetary Fact Sheet."))]
    res.add(T("Remarque"), notes)
    return True


def _earth_day(u, res):
    if re.fullmatch(r"(?:la\s+)?(?:dur[eé]e\s+du\s+)?jour\s+sid[eé]ral|(?:the\s+)?(?:length\s+of\s+(?:a|the)\s+)?sidereal\s+day(?:\s+length)?", u):
        res.interpretation(rf"\text{{{T('jour sidéral')}}}", T("jour sidéral"))
        res.add(T("Durée"), [_eq(r"23\ \text{h}\ 56\ \text{min}\ 4{,}0905\ \text{s}" if pick("fr", "en") == "fr" else r"23\ \text{h}\ 56\ \text{min}\ 4.0905\ \text{s}",
                                 pick("23 h 56 min 4,0905 s", "23 h 56 min 4.0905 s")),
                             _eq(r"86\,164{,}0905\ \text{s}" if pick("fr", "en") == "fr" else r"86{,}164.0905\ \text{s}", pick("86 164,0905 s", "86,164.0905 s"))], primary=True)
        res.add(T("Explication"), note(T("Rotation de la Terre par rapport aux étoiles lointaines (au point vernal) : environ 3 min 56 s de moins que "
                                         "le jour solaire moyen de 24 h, car la Terre avance sur son orbite pendant qu'elle tourne (une rotation de plus par an).")))
        return True
    if re.fullmatch(r"(?:la\s+)?(?:dur[eé]e\s+du\s+)?jour\s+solaire(?:\s+moyen)?|(?:the\s+)?(?:length\s+of\s+(?:a|the)\s+)?(?:mean\s+)?solar\s+day(?:\s+length)?", u):
        res.interpretation(rf"\text{{{T('jour solaire moyen')}}}", T("jour solaire moyen"))
        res.add(T("Durée"), [_eq(r"24\ \text{h} = 86\,400\ \text{s}" if pick("fr", "en") == "fr" else r"24\ \text{h} = 86{,}400\ \text{s}",
                                 pick("24 h = 86 400 s", "24 h = 86,400 s"))], primary=True)
        res.add(T("Explication"), note(T("Intervalle moyen entre deux passages du Soleil au méridien. Le jour solaire vrai varie au fil de l'année "
                                         "(jusqu'à environ 30 s de plus ou de moins) : c'est l'équation du temps. Le jour sidéral dure 23 h 56 min 4 s.")))
        return True
    return False


def _sound_water(u, res):
    m = re.fullmatch(r"(?:la\s+)?vitesse\s+du\s+son\s+dans\s+(?:l'|la\s+|le\s+)?(eau(?:\s+de\s+mer|\s+douce)?|mer|acier|glace)"
                     r"|(?:the\s+)?speed\s+of\s+sound\s+in\s+(?:the\s+)?((?:sea\s*|salt\s+|fresh\s+)?water|seawater|sea|steel|ice)", u)
    if not m:
        return False
    med = (m.group(1) or m.group(2)).replace(" ", "")
    data = {"water": (1482, T("eau douce à 20 °C")), "eau": (1482, T("eau douce à 20 °C")), "eaudouce": (1482, T("eau douce à 20 °C")),
            "freshwater": (1482, T("eau douce à 20 °C")), "eaudemer": (1500, T("eau de mer, valeur typique")), "mer": (1500, T("eau de mer, valeur typique")),
            "seawater": (1500, T("eau de mer, valeur typique")), "sea": (1500, T("eau de mer, valeur typique")), "saltwater": (1500, T("eau de mer, valeur typique")),
            "acier": (5960, T("acier, ondes longitudinales")), "steel": (5960, T("acier, ondes longitudinales")),
            "glace": (3840, T("glace, ondes longitudinales")), "ice": (3840, T("glace, ondes longitudinales"))}
    v, what = data[med]
    res.interpretation(rf"\text{{{T('vitesse du son')}, {what}}}", f"{T('vitesse du son')}, {what}")
    res.add(T("Vitesse du son"), [_eq(rf"c \approx {v}\ \text{{m/s}}", f"c ≈ {v} m/s"), _eq(rf"\approx {_f(v * 3.6, 5)}\ \text{{km/h}}", f"≈ {_f(v * 3.6, 5)} km/h")],
            primary=True)
    res.add(T("Comparaison"), [_t(T("environ %(k)s fois plus vite que dans l'air (343 m/s à 20 °C)", k=_f(v / 343, 2)))])
    if v in (1482, 1500):
        res.add(T("Remarque"), note(T("Dans l'eau, la vitesse croît avec la température, la salinité et la profondeur : de 1 400 à 1 570 m/s environ dans les océans.")))
    return True


def _solar(u, res):
    if re.fullmatch(r"(?:la\s+)?constante\s+solaire|(?:the\s+)?solar\s+constant|(?:l')?[eé]clairement\s+solaire|(?:the\s+)?total\s+solar\s+irradiance|"
                    r"(?:l')?[eé]nergie\s+solaire\s+re[cç]ue\s+(?:par|au)\s+m(?:\^2|²|[eè]tre\s+carr[eé])|(?:la\s+)?puissance\s+solaire\s+(?:re[cç]ue\s+)?par\s+m(?:\^2|²)|"
                    r"(?:the\s+)?solar\s+(?:power|energy)\s+(?:received\s+)?per\s+(?:square\s+met(?:er|re)|m(?:\^2|²))", u):
        res.interpretation(rf"\text{{{T('constante solaire')}}}", T("constante solaire"))
        res.add(T("Valeur"), [_eq(r"S \approx 1361\ \text{W/m}^2", "S ≈ 1361 W/m²", caption=T("au sommet de l'atmosphère, à 1 ua du Soleil"))], primary=True)
        res.add(T("Au sol et en moyenne"), [_eq(r"\approx 1000\ \text{W/m}^2", "≈ 1000 W/m²", caption=T("au sol, Soleil haut et ciel clair (valeur de référence des panneaux solaires)")),
                                            _eq(r"\frac{S}{4} \approx 340\ \text{W/m}^2", "S/4 ≈ 340 W/m²", caption=T("moyenne sur toute la surface du globe, jour et nuit"))])
        res.add(T("Source"), note(T("Valeur nominale de l'UAI (résolution B3, 2015) ; elle varie d'environ ±3,4 % au cours de l'année (distance Terre-Soleil) "
                                    "et de 0,1 % avec le cycle solaire.")))
        return True
    if re.fullmatch(r"(?:la\s+)?temp[eé]rature\s+(?:du|de\s+la\s+surface\s+du|au\s+c(?:oe|œ)ur\s+du)\s+soleil|(?:the\s+)?(?:surface\s+|core\s+)?temperature\s+of\s+the\s+sun|"
                    r"how\s+hot\s+is\s+the\s+sun|(?:the\s+)?sun(?:'s)?\s+temperature", u):
        res.interpretation(rf"\text{{{T('température du Soleil')}}}", T("température du Soleil"))
        res.add(T("Surface (photosphère)"), [_eq(r"T_\text{eff} = 5772\ \text{K}", "T_eff = 5772 K"), _eq(r"\approx 5499\ \text{°C}", "≈ 5499 °C")], primary=True)
        res.add(T("Autres régions"), [_eq(r"\approx 1{,}57 \times 10^7\ \text{K}" if pick("fr", "en") == "fr" else r"\approx 1.57 \times 10^7\ \text{K}",
                                          pick("≈ 1,57 × 10⁷ K", "≈ 1.57 × 10⁷ K"), caption=T("cœur (modèle solaire standard)")),
                                      _t(T("1 à 3 millions de K"), caption=T("couronne"))])
        res.add(T("Source"), note(T("Température effective nominale de l'UAI (résolution B3, 2015) ; cœur : NASA, Sun Fact Sheet.")))
        return True
    return False


# ================================================================== physics formulas

def _val(pat, text, units):
    """The first value of a quantity: ``pat`` names it (« I = »), ``units`` maps unit -> factor."""
    m = re.search(pat + r"\s*(-?\d+(?:\.\d+)?)\s*(" + "|".join(sorted(map(re.escape, units), key=len, reverse=True)) + r")(?![a-zA-Z])", text)
    return float(m.group(1)) * units[m.group(2)] if m else None


def _laplace(q, u, res):
    if not re.search(r"force\s+de\s+laplace|laplace\s+force|force\s+(?:on|sur)\s+(?:a|un)\s+(?:current[- ]carrying\s+)?(?:wire|conductor|fil|conducteur)", u):
        return False
    I = _val(r"\bI\s*=", q, {"A": 1, "mA": 1e-3}) or _val(r"(?<![\w.])", q, {"A": 1})
    L = _val(r"\b(?:L|ℓ|l)\s*=", q, {"m": 1, "cm": 0.01, "mm": 0.001})
    B = _val(r"\bB\s*=", q, {"T": 1, "mT": 1e-3, "µT": 1e-6, "μT": 1e-6})
    if I is None or L is None or B is None:
        raise ParseError(T("Donnez I, L et B, par ex. « force de Laplace I = 2 A, L = 0,1 m, B = 0,5 T »."))
    ma = re.search(r"(\d+(?:\.\d+)?)\s*(?:°|deg|degr[eé]s?)", q)
    theta = float(ma.group(1)) if ma else 90.0
    F = I * L * B * math.sin(math.radians(theta))
    res.interpretation(rf"I = {_f(I)}\ \text{{A}},\ L = {_f(L)}\ \text{{m}},\ B = {_f(B)}\ \text{{T}},\ \theta = {_f(theta)}°",
                       f"I = {_f(I)} A, L = {_f(L)} m, B = {_f(B)} T, θ = {_f(theta)}°")
    res.add(T("Force de Laplace"), _eq(rf"F = I\,L\,B\,\sin\theta = {_f(I)} \times {_f(L)} \times {_f(B)} \times \sin {_f(theta)}° = {_f(F, 5)}\ \text{{N}}",
                                       f"F = I L B sin θ = {_f(I)} × {_f(L)} × {_f(B)} × sin {_f(theta)}° = {_f(F, 5)} N"), primary=True)
    res.add(T("Direction"), [note(T("Perpendiculaire au fil et au champ (règle de la main droite : F = I L ∧ B)."))]
            + ([] if ma else [note(T("Angle de 90° supposé entre le fil et le champ."))]))
    return True


_IONS = {"cuivre": ("Cu", 63.546, 2), "copper": ("Cu", 63.546, 2), "argent": ("Ag", 107.8682, 1), "silver": ("Ag", 107.8682, 1),
         "zinc": ("Zn", 65.38, 2), "nickel": ("Ni", 58.6934, 2), "or": ("Au", 196.966570, 3), "gold": ("Au", 196.966570, 3),
         "aluminium": ("Al", 26.9815385, 3), "aluminum": ("Al", 26.9815385, 3), "fer": ("Fe", 55.845, 2), "iron": ("Fe", 55.845, 2),
         "plomb": ("Pb", 207.2, 2), "lead": ("Pb", 207.2, 2), "chrome": ("Cr", 51.9961, 3), "chromium": ("Cr", 51.9961, 3)}
_FARADAY = 96485.33212


def _electrolysis(q, u, res):
    if not re.search(r"[eé]lectrolyse|electrolysis|loi\s+de\s+faraday.*(?:cuivre|argent|zinc|nickel|\bor\b|alumin|fer\b|plomb|chrome)|faraday'?s?\s+law.*(?:copper|silver|zinc|nickel|gold|alumin|iron|lead|chrom)", u):
        return False
    metal = next((k for k in _IONS if re.search(rf"\b{k}\b", u)), None)
    Q = _val(r"\bQ\s*=", q, {"C": 1, "kC": 1000}) or _val(r"(?<![\w.])", q, {"C": 1})
    if Q is None:
        return False                                     # current and time: the chemistry handler's electrolysis
    if not metal:
        raise ParseError(T("Donnez la charge (ou l'intensité et la durée) et le métal, par ex. « électrolyse Q = 1000 C cuivre »."))
    sym, M, z = _IONS[metal]
    mass = Q * M / (z * _FARADAY)
    res.interpretation(rf"\text{{{sym}}}^{{{z if z > 1 else ''}+}},\ Q = {_f(Q, 6)}\ \text{{C}}", f"{sym}{'' if z == 1 else z}+, Q = {_f(Q, 6)} C")
    res.add(T("Masse déposée"), _eq(rf"m = \frac{{Q\,M}}{{z\,F}} = \frac{{{_f(Q, 6)} \times {M:g}}}{{{z} \times 96\,485}} \approx {_f(mass, 4)}\ \text{{g}}",
                                    f"m = Q M / (z F) = {_f(Q, 6)} × {M:g} / ({z} × 96 485) ≈ {_f(mass, 4)} g"), primary=True)
    res.add(T("Quantité d'électrons"), _eq(rf"n(e^-) = \frac{{Q}}{{F}} \approx {_f(Q / _FARADAY, 4)}\ \text{{mol}}", f"n(e⁻) = Q / F ≈ {_f(Q / _FARADAY, 4)} mol",
                                           caption=T("F = 96 485,332 C/mol (CODATA)")))
    return True


def _elastic(q, u, res):
    if not re.search(r"[eé]nergie\s+(?:potentielle\s+)?[eé]lastique|elastic\s+(?:potential\s+)?energy|energy\s+(?:stored\s+)?in\s+a\s+spring|[eé]nergie\s+d'un\s+ressort", u):
        return False
    k = _val(r"\bk\s*=", q, {"N/m": 1, "N/cm": 100, "kN/m": 1000})
    x = (_val(r"(?:\bx\s*=|allong[eé]e?\s+de|comprim[eé]e?\s+de|stretched\s+(?:by\s+)?|compressed\s+(?:by\s+)?|extension\s+(?:of\s+)?)", q,
              {"m": 1, "cm": 0.01, "mm": 0.001}))
    if k is None or x is None:
        raise ParseError(T("Donnez la raideur et l'allongement, par ex. « énergie élastique k = 100 N/m allongé de 5 cm »."))
    E = 0.5 * k * x * x
    res.interpretation(rf"k = {_f(k)}\ \text{{N/m}},\ x = {_f(x)}\ \text{{m}}", f"k = {_f(k)} N/m, x = {_f(x)} m")
    res.add(T("Énergie potentielle élastique"), _eq(rf"E_p = \tfrac12 k x^2 = \tfrac12 \times {_f(k)} \times {_f(x)}^2 = {_f(E, 5)}\ \text{{J}}",
                                                    f"Ep = ½ k x² = ½ × {_f(k)} × {_f(x)}² = {_f(E, 5)} J"), primary=True)
    res.add(T("Force de rappel"), _eq(rf"F = k\,x = {_f(k * x, 5)}\ \text{{N}}", f"F = k x = {_f(k * x, 5)} N"))
    return True


def _damped(q, u, res):
    if not re.search(r"oscillateur\s+amorti|damped\s+(?:harmonic\s+)?oscillator|oscillations?\s+amorties?|damped\s+oscillations?", u):
        return False
    m = _val(r"\bm\s*=", q, {"kg": 1, "g": 1e-3})
    k = _val(r"\bk\s*=", q, {"N/m": 1})
    b = (_val(r"(?:\bb\s*=|\bc\s*=|amortissement\s+(?:b\s*=\s*)?|damping\s+(?:coefficient\s+)?(?:b\s*=\s*)?)", q, {"kg/s": 1, "N.s/m": 1, "Ns/m": 1, "": 1}))
    if m is None or k is None or b is None or m <= 0 or k <= 0 or b < 0:
        raise ParseError(T("Donnez m, k et le coefficient d'amortissement b, par ex. « oscillateur amorti m = 1 kg, k = 4 N/m, b = 0,5 »."))
    w0 = math.sqrt(k / m)
    gamma = b / (2 * m)
    zeta = b / (2 * math.sqrt(m * k))
    res.interpretation(rf"m = {_f(m)}\ \text{{kg}},\ k = {_f(k)}\ \text{{N/m}},\ b = {_f(b)}\ \text{{kg/s}}", f"m = {_f(m)} kg, k = {_f(k)} N/m, b = {_f(b)} kg/s")
    res.add(T("Équation"), _eq(r"m\,\ddot x + b\,\dot x + k\,x = 0", "m x'' + b x' + k x = 0"))
    rows = [_eq(rf"\omega_0 = \sqrt{{k/m}} = {_f(w0, 5)}\ \text{{rad/s}}", f"ω₀ = √(k/m) = {_f(w0, 5)} rad/s"),
            _eq(rf"\zeta = \frac{{b}}{{2\sqrt{{m k}}}} = {_f(zeta, 5)}", f"ζ = b / (2√(m k)) = {_f(zeta, 5)}")]
    if zeta < 1:
        wd = math.sqrt(w0 * w0 - gamma * gamma)
        rows += [_eq(rf"\omega_d = \sqrt{{\omega_0^2 - \gamma^2}} = {_f(wd, 5)}\ \text{{rad/s}}", f"ω_d = √(ω₀² − γ²) = {_f(wd, 5)} rad/s",
                     caption=T("pseudo-pulsation, avec γ = b/(2m) = %(g)s s⁻¹", g=_f(gamma, 4))),
                 _eq(rf"T_d = 2\pi/\omega_d = {_f(2 * math.pi / wd, 5)}\ \text{{s}}", f"T_d = 2π/ω_d = {_f(2 * math.pi / wd, 5)} s"),
                 _eq(rf"Q = \frac{{\sqrt{{m k}}}}{{b}} = {_f(math.sqrt(m * k) / b, 5) if b else '∞'}", f"Q = √(m k) / b = {_f(math.sqrt(m * k) / b, 5) if b else '∞'}",
                     caption=T("facteur de qualité"))]
        regime = T("Régime pseudo-périodique (ζ < 1) : x(t) = A e^(−%(g)s t) cos(%(w)s t + φ).", g=_f(gamma, 4), w=_f(wd, 5))
    elif zeta == 1:
        regime = T("Régime critique (ζ = 1) : retour le plus rapide sans oscillation.")
    else:
        regime = T("Régime apériodique (ζ > 1) : retour à l'équilibre sans oscillation.")
    res.add(T("Caractéristiques"), rows, primary=True)
    res.add(T("Régime"), note(regime))
    return True


def _hz_rad(q, u, res):
    m = (re.fullmatch(r"(?:(?:la\s+)?(?:fr[eé]quence|pulsation)\s+(?:de\s+)?)?" + _NUM + r"\s*(hz|khz)\s+(?:en|to|in)\s+rad/s|(?:la\s+)?pulsation\s+(?:de|d'une\s+fr[eé]quence\s+de|pour)\s+" + _NUM + r"\s*(hz|khz)"
                      r"|(?:the\s+)?angular\s+frequency\s+(?:of|for)\s+" + _NUM + r"\s*(hz|khz)", u))
    if m:
        g = [x for x in m.groups() if x]
        f = float(g[0]) * (1000 if g[1] == "khz" else 1)
        w = 2 * math.pi * f
        res.interpretation(rf"f = {_f(f, 6)}\ \text{{Hz}} \to \omega", f"f = {_f(f, 6)} Hz → ω")
        res.add(T("Pulsation"), _eq(rf"\omega = 2\pi f = 2\pi \times {_f(f, 6)} \approx {_f(w, 6)}\ \text{{rad/s}}", f"ω = 2π f = 2π × {_f(f, 6)} ≈ {_f(w, 6)} rad/s"), primary=True)
        res.add(T("Période"), _eq(rf"T = 1/f = {_f(1 / f, 5)}\ \text{{s}}", f"T = 1/f = {_f(1 / f, 5)} s"))
        res.add(T("Remarque"), note(T("Le hertz compte des cycles par seconde, le rad/s des radians par seconde : un cycle vaut 2π rad, d'où le facteur 2π.")))
        return True
    m = (re.fullmatch(r"(?:(?:la\s+)?fr[eé]quence\s+(?:de|d'une\s+pulsation\s+de|pour)\s+|(?:the\s+)?frequency\s+(?:of|for)\s+)?((?:\d+(?:\.\d+)?\s*)?(?:\*\s*)?(?:pi|π)?|\d+(?:\.\d+)?)\s*rad/s(?:\s+(?:en|to|in)\s+hz)?", u))
    if m and m.group(1).strip() and (re.search(r"hz|fr[eé]quence|frequency", u)):
        s = m.group(1).replace(" ", "").replace("*", "")
        pi = bool(re.search(r"pi|π", s))
        num = re.sub(r"pi|π", "", s)
        w = (float(num) if num else 1.0) * (math.pi if pi else 1.0)
        f = w / (2 * math.pi)
        res.interpretation(rf"\omega = {_f(w, 6)}\ \text{{rad/s}} \to f", f"ω = {_f(w, 6)} rad/s → f")
        res.add(T("Fréquence"), _eq(rf"f = \frac{{\omega}}{{2\pi}} \approx {_f(f, 6)}\ \text{{Hz}}", f"f = ω / (2π) ≈ {_f(f, 6)} Hz"), primary=True)
        res.add(T("Période"), _eq(rf"T = 2\pi/\omega = {_f(1 / f, 5)}\ \text{{s}}", f"T = 2π/ω = {_f(1 / f, 5)} s"))
        return True
    return False


def _rpm(u, res):
    m = (re.fullmatch(r"(?:(?:la\s+)?(?:fr[eé]quence|vitesse)\s+de\s+rotation\s+(?:de\s+)?)?" + _NUM + r"\s*(?:tr/min|tours?\s*(?:/|par)\s*min(?:ute)?|rpm)(?:\s+(?:en|to|in)\s+(hz|rad/s|tr/s))?", u)
         or re.fullmatch(r"(?:(?:the\s+)?(?:rotational\s+)?(?:speed|frequency)\s+(?:of\s+)?)?" + _NUM + r"\s*(?:rpm|revolutions\s+per\s+minute|rev/min)(?:\s+(?:in|to)\s+(hz|rad/s|rev/s))?", u))
    if not m:
        return False
    n = float(m.group(1))
    f = n / 60
    w = 2 * math.pi * f
    res.interpretation(rf"{_f(n, 6)}\ \text{{{T('tr/min')}}}", f"{_f(n, 6)} {T('tr/min')}")
    rows = [_eq(rf"f = \frac{{{_f(n, 6)}}}{{60}} = {_f(f, 6)}\ \text{{Hz}}", f"f = {_f(n, 6)} / 60 = {_f(f, 6)} Hz", caption=T("tours par seconde")),
            _eq(rf"\omega = 2\pi f \approx {_f(w, 6)}\ \text{{rad/s}}", f"ω = 2π f ≈ {_f(w, 6)} rad/s")]
    if m.group(2) == "rad/s":
        rows.reverse()
    res.add(T("Fréquence de rotation"), rows, primary=True)
    res.add(T("Période"), _eq(rf"T = 1/f = {_f(1 / f * 1000, 5)}\ \text{{ms}}", f"T = 1/f = {_f(1 / f * 1000, 5)} ms") if f else note("—"))
    return True


def _rms(q, u, res):
    m = (re.fullmatch(r"(?:la\s+)?(?:tension|valeur)\s+efficace\s+(?:de\s+)?" + _NUM + r"\s*v|(?:la\s+)?(?:tension|valeur)\s+(?:cr[eê]te|maximale)\s+(?:de|d'une\s+tension\s+(?:efficace\s+)?de|pour)\s+" + _NUM + r"\s*v(?:\s+efficaces?)?"
                      r"|(?:the\s+)?(?:peak\s+(?:voltage\s+)?(?:of|for)\s+)?" + _NUM + r"\s*v\s+(?:rms|ac)(?:\s+peak(?:\s+voltage)?)?|(?:the\s+)?rms\s+voltage\s+(?:of\s+)?" + _NUM + r"\s*v", u))
    if not m:
        return False
    v = float(next(g for g in m.groups() if g))
    vp = v * math.sqrt(2)
    res.interpretation(rf"U_\text{{eff}} = {_f(v)}\ \text{{V}}", f"U_eff = {_f(v)} V")
    res.add(T("Tension crête"), [_eq(rf"\hat U = U_\text{{eff}} \sqrt2 = {_f(v)} \times \sqrt2 \approx {_f(vp, 5)}\ \text{{V}}", f"U_max = U_eff √2 = {_f(v)} × √2 ≈ {_f(vp, 5)} V"),
                                 _eq(rf"U_\text{{cc}} = 2\hat U \approx {_f(2 * vp, 5)}\ \text{{V}}", f"U_pp = 2 U_max ≈ {_f(2 * vp, 5)} V", caption=T("crête à crête"))], primary=True)
    res.add(T("Remarque"), note(T("Pour une tension sinusoïdale : la valeur efficace est celle d'une tension continue qui dissiperait la même puissance "
                                  "dans une résistance ; le secteur européen est à 230 V efficaces, 50 Hz.")))
    return True


def _vapour(q, u, res):
    m = re.fullmatch(r"(?:la\s+)?pression\s+de\s+vapeur\s+saturante\s+(?:de\s+l'eau\s+)?(?:[aà]\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*c"
                     r"|(?:the\s+)?(?:saturation\s+)?vapou?r\s+pressure\s+(?:of\s+water\s+)?(?:at\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*c", u)
    if not m:
        return False
    t = float(m.group(1) or m.group(2))
    if not -45 <= t <= 100:
        raise ParseError(T("Formule valable de −45 °C à 100 °C."))
    es = 6.1094 * math.exp(17.625 * t / (t + 243.04))            # hPa, Magnus–Alduchov–Eskridge (1996)
    res.interpretation(rf"T = {_f(t)}\ \text{{°C}}", f"T = {_f(t)} °C")
    res.add(T("Pression de vapeur saturante"), [_eq(rf"e_s = 6{{,}}1094\,\exp\!\left(\frac{{17{{,}}625\,T}}{{T + 243{{,}}04}}\right) \approx {_f(es, 4)}\ \text{{hPa}}" if pick("fr", "en") == "fr"
                                                    else rf"e_s = 6.1094\,\exp\!\left(\frac{{17.625\,T}}{{T + 243.04}}\right) \approx {_f(es, 4)}\ \text{{hPa}}",
                                                    f"es = 6.1094 exp(17.625 T / (T + 243.04)) ≈ {_f(es, 4)} hPa"),
                                                _eq(rf"\approx {_f(es / 10, 4)}\ \text{{kPa}}", f"≈ {_f(es / 10, 4)} kPa")], primary=True)
    res.add(T("Source"), note(T("Formule de Magnus (Alduchov et Eskridge, 1996), au-dessus de l'eau liquide ; écart inférieur à 0,4 % avec les tables (IAPWS) de −40 °C à 50 °C. "
                                "L'eau bout quand cette pression atteint la pression ambiante (1013 hPa à 100 °C).")))
    return True


def _humidex_dew(q, u, res):
    m = re.search(r"humidex\s+(?:[aà]\s+|at\s+|for\s+)?(-?\d+(?:\.\d+)?)\s*°?\s*c\s*,?\s*(?:et\s+|and\s+|with\s+|avec\s+)?(?:un\s+|a\s+)?(?:point\s+de\s+ros[eé]e|dew\s*point)\s*(?:de\s+|of\s+|=\s*)?(-?\d+(?:\.\d+)?)\s*°?\s*c", u)
    if not m:
        return False
    t, td = float(m.group(1)), float(m.group(2))
    if td > t:
        raise ParseError(T("Le point de rosée ne peut pas dépasser la température."))
    e = 6.11 * math.exp(5417.7530 * (1 / 273.16 - 1 / (273.15 + td)))
    h = t + 0.5555 * (e - 10)
    res.interpretation(rf"T = {_f(t)}\ \text{{°C}},\ T_d = {_f(td)}\ \text{{°C}}", f"T = {_f(t)} °C, Td = {_f(td)} °C")
    res.add(T("Humidex"), [_eq(rf"H = T + 0{{,}}5555\,(e - 10) \approx {_f(h, 3)}" if pick("fr", "en") == "fr" else rf"H = T + 0.5555\,(e - 10) \approx {_f(h, 3)}",
                               f"H = T + 0.5555 (e − 10) ≈ {_f(h, 3)}"),
                           _eq(rf"e = 6{{,}}11\,\exp\!\left(5417{{,}}753\left(\tfrac{{1}}{{273{{,}}16}} - \tfrac{{1}}{{273{{,}}15 + T_d}}\right)\right) \approx {_f(e, 4)}\ \text{{hPa}}"
                               if pick("fr", "en") == "fr" else
                               rf"e = 6.11\,\exp\!\left(5417.753\left(\tfrac{{1}}{{273.16}} - \tfrac{{1}}{{273.15 + T_d}}\right)\right) \approx {_f(e, 4)}\ \text{{hPa}}",
                               f"e = 6.11 exp(5417.753 (1/273.16 − 1/(273.15 + Td))) ≈ {_f(e, 4)} hPa")], primary=True)
    level = (T("peu ou pas d'inconfort") if h < 30 else T("un certain inconfort") if h < 40 else T("beaucoup d'inconfort, évitez les efforts") if h < 46
             else T("danger, coup de chaleur possible"))
    res.add(T("Ressenti"), note(T("Humidex %(h)s : %(l)s (échelle d'Environnement Canada).", h=_f(h, 3), l=level)))
    return True


def _wheatstone(q, u, res):
    if not re.search(r"wheatstone", u):
        return False
    vals = {k: float(v) for k, v in re.findall(r"\bR\s*([1-4x])\s*=\s*(\d+(?:\.\d+)?)", q, re.I)}
    if len(vals) < 3:
        raise ParseError(T("Donnez trois des résistances, par ex. « pont de Wheatstone R1 = 100, R2 = 200, R3 = 150 »."))
    r1, r2, r3 = vals.get("1"), vals.get("2"), vals.get("3")
    if None in (r1, r2, r3) or r1 == 0:
        raise ParseError(T("Donnez R1, R2 et R3 (l'inconnue est R4 = Rx)."))
    rx = r2 * r3 / r1
    res.interpretation(rf"R_1 = {_f(r1)},\ R_2 = {_f(r2)},\ R_3 = {_f(r3)}\ \Omega", f"R1 = {_f(r1)}, R2 = {_f(r2)}, R3 = {_f(r3)} Ω")
    res.add(T("Résistance inconnue à l'équilibre"), _eq(rf"R_x = \frac{{R_2\,R_3}}{{R_1}} = \frac{{{_f(r2)} \times {_f(r3)}}}{{{_f(r1)}}} = {_f(rx, 5)}\ \Omega",
                                                        f"Rx = R2 R3 / R1 = {_f(r2)} × {_f(r3)} / {_f(r1)} = {_f(rx, 5)} Ω"), primary=True)
    res.add(T("Convention"), note(T("Pont équilibré (courant nul dans le galvanomètre) : R1/R2 = R3/Rx, avec R1 et R2 dans une branche, R3 et Rx dans l'autre, "
                                    "R1 en face de R3.")))
    return True


def _rectifier(q, u, res):
    if not re.search(r"(?:bridge|full[- ]wave|pont\s+de\s+diodes|redresseur\s+(?:double\s+alternance|en\s+pont|pont)|pont\s+de\s+graetz)", u) or not re.search(r"rectif|redress|diode|graetz", u):
        return False
    v = _val(r"(?<![\w.])", q, {"V": 1})
    if v is None:
        raise ParseError(T("Donnez la tension efficace d'entrée, par ex. « redresseur en pont 12 V »."))
    vp = v * math.sqrt(2)
    vout = vp - 1.4
    res.interpretation(rf"U_\text{{eff}} = {_f(v)}\ \text{{V}}", f"U_eff = {_f(v)} V")
    res.add(T("Tension de sortie"), [_eq(rf"\hat U_s = U_\text{{eff}}\sqrt2 - 2 \times 0{{,}}7 \approx {_f(vout, 4)}\ \text{{V}}" if pick("fr", "en") == "fr"
                                         else rf"\hat U_s = U_\text{{rms}}\sqrt2 - 2 \times 0.7 \approx {_f(vout, 4)}\ \text{{V}}",
                                         f"U_max = U √2 − 2 × 0.7 ≈ {_f(vout, 4)} V", caption=T("tension crête : deux diodes au silicium conduisent à la fois")),
                                     _eq(rf"\bar U = \frac{{2\hat U_s}}{{\pi}} \approx {_f(2 * vout / math.pi, 4)}\ \text{{V}}", f"U_avg = 2 U_max / π ≈ {_f(2 * vout / math.pi, 4)} V",
                                         caption=T("valeur moyenne sans condensateur de filtrage"))], primary=True)
    res.add(T("Hypothèses"), note(T("Entrée sinusoïdale de %(v)s V efficaces, chute de 0,7 V par diode ; avec un gros condensateur, la sortie "
                                    "reste proche de la tension crête (moins l'ondulation).", v=_f(v))))
    return True


# ================================================================== atoms, nuclei, Hill sphere

# First ionisation energies (eV), NIST Atomic Spectra Database, Z = 1–36
_IONISATION = [13.598, 24.587, 5.392, 9.323, 8.298, 11.260, 14.534, 13.618, 17.423, 21.565, 5.139, 7.646, 5.986, 8.152, 10.487, 10.360,
               12.968, 15.760, 4.341, 6.113, 6.561, 6.828, 6.746, 6.767, 7.434, 7.902, 7.881, 7.640, 7.726, 9.394, 5.999, 7.899, 9.789,
               9.752, 11.814, 14.000]


def _ionisation(q, u, res):
    m = (re.fullmatch(r"(?:la\s+)?(?:premi[eè]re\s+)?[eé]nergie\s+(?:de\s+|d')?(?:premi[eè]re\s+)?ionisation\s+(?:de\s+l'|du\s+|de\s+la\s+|de\s+|d')\s*(?:atome\s+(?:de\s+|d')?)?([\w-]+)", u)
         or re.fullmatch(r"(?:the\s+)?(?:first\s+)?ioni[sz]ation\s+(?:energy|potential)\s+(?:of\s+)?(?:the\s+)?(?:atom\s+)?([\w-]+)", u)
         or re.fullmatch(r"([\w-]+)\s+(?:first\s+)?ioni[sz]ation\s+energy|([\w-]+)\s+[eé]nergie\s+d'ionisation", u))
    if not m:
        return False
    from .chemistry import _Z_SYMBOLS, _element_symbol
    word = next(g for g in m.groups() if g)
    sym = _element_symbol(word)
    if not sym:
        return False
    z = _Z_SYMBOLS.index(sym) + 1
    if z == 1:
        return False                                     # hydrogen: the Bohr model answer (levels, series) says more
    if z > len(_IONISATION):
        raise ParseError(T("Énergies d'ionisation disponibles de l'hydrogène au krypton (Z = 1 à 36)."))
    ev = _IONISATION[z - 1]
    kj = ev * 96.485332
    res.interpretation(rf"\text{{{sym}}}\ (Z = {z})", f"{sym} (Z = {z})")
    res.add(T("Première énergie d'ionisation"), [_eq(rf"E_i = {ev:.3f}\ \text{{eV}}".replace(".", "{,}") if pick("fr", "en") == "fr" else rf"E_i = {ev:.3f}\ \text{{eV}}",
                                                     pick(f"Ei = {ev:.3f} eV".replace(".", ","), f"Ei = {ev:.3f} eV")),
                                                 _eq(rf"\approx {kj:.1f}\ \text{{kJ/mol}}".replace(".", "{,}") if pick("fr", "en") == "fr" else rf"\approx {kj:.1f}\ \text{{kJ/mol}}",
                                                     pick(f"≈ {kj:.1f} kJ/mol".replace(".", ","), f"≈ {kj:.1f} kJ/mol"))], primary=True)
    res.add(T("Signification"), note(T("Énergie pour arracher un électron à l'atome isolé à l'état gazeux : %(s)s(g) → %(s)s⁺(g) + e⁻. Source : NIST, Atomic Spectra Database.", s=sym)))
    return True


def _magic(u, res):
    if not re.fullmatch(r"(?:the\s+)?(?:nuclear\s+)?magic\s+numbers?(?:\s+(?:of|for)\s+(?:nucleons|nuclei|the\s+nucleus))?|(?:les\s+)?nombres?\s+magiques?(?:\s+(?:des\s+nucl[eé]ons|nucl[eé]aires?|du\s+noyau))?", u):
        return False
    res.interpretation(rf"\text{{{T('nombres magiques (physique nucléaire)')}}}", T("nombres magiques (physique nucléaire)"))
    res.add(T("Nombres magiques"), _eq(r"2,\ 8,\ 20,\ 28,\ 50,\ 82,\ 126", "2, 8, 20, 28, 50, 82, 126"), primary=True)
    res.add(T("Signification"), [note(T("Nombres de protons ou de neutrons qui remplissent des couches complètes dans le modèle en couches : ces noyaux sont "
                                        "particulièrement stables. 126 ne vaut que pour les neutrons connus.")),
                                 note(T("Noyaux doublement magiques : hélium 4, oxygène 16, calcium 40 et 48, nickel 56, étain 100 et 132, plomb 208."))])
    return True


_HILL = {"Terre": (5.9722e24, 1.495978707e11), "Mercure": (3.3011e23, 5.7909e10), "Vénus": (4.8675e24, 1.08209e11), "Mars": (6.4171e23, 2.27923e11),
         "Jupiter": (1.89813e27, 7.78570e11), "Saturne": (5.6834e26, 1.433529e12), "Uranus": (8.6813e25, 2.872463e12), "Neptune": (1.02413e26, 4.495060e12)}
_M_SUN = 1.98847e30


def _hill(u, res):
    m = re.fullmatch(r"(?:la\s+)?sph[eè]re\s+de\s+hill\s+(?:de\s+la\s+|de\s+|du\s+|d')?\s*" + _PL + r"|(?:the\s+)?hill\s+(?:sphere|radius)\s+(?:of\s+)?(?:the\s+)?" + _PL, u)
    if not m:
        return False
    key = _PLANETS[m.group(1) or m.group(2)]
    if key not in _HILL:
        return False
    mass, a = _HILL[key]
    r = a * (mass / (3 * _M_SUN)) ** (1 / 3)
    name = _pname(key)
    res.interpretation(rf"\text{{{T('sphère de Hill de %(p)s', p=name)}}}", T("sphère de Hill de %(p)s", p=name))
    res.add(T("Rayon"), [_eq(rf"r_H \approx a \sqrt[3]{{\frac{{m}}{{3 M_\odot}}}} \approx {_f(r / 1e9, 4)} \times 10^6\ \text{{km}}", f"r_H ≈ a ∛(m / (3 M☉)) ≈ {_f(r / 1e9, 4)} × 10⁶ km"),
                         _t(T("≈ %(n)s fois la distance Terre-Lune", n=_f(r / 3.844e8, 3))) if key == "Terre" else _t(T("≈ %(n)s ua", n=_f(r / 1.495978707e11, 3)))], primary=True)
    res.add(T("Signification"), note(T("Région où la gravité de la planète l'emporte sur celle du Soleil pour retenir un satellite ; les orbites stables "
                                       "restent en deçà d'environ la moitié de ce rayon. Orbite supposée circulaire (demi-grand axe a).")))
    return True


# ================================================================== Greek alphabet, centuries

_GREEK = [("Α", "α", "alpha", "alpha"), ("Β", "β", "bêta", "beta"), ("Γ", "γ", "gamma", "gamma"), ("Δ", "δ", "delta", "delta"),
          ("Ε", "ε", "epsilon", "epsilon"), ("Ζ", "ζ", "dzêta", "zeta"), ("Η", "η", "êta", "eta"), ("Θ", "θ", "thêta", "theta"),
          ("Ι", "ι", "iota", "iota"), ("Κ", "κ", "kappa", "kappa"), ("Λ", "λ", "lambda", "lambda"), ("Μ", "μ", "mu", "mu"),
          ("Ν", "ν", "nu", "nu"), ("Ξ", "ξ", "xi", "xi"), ("Ο", "ο", "omicron", "omicron"), ("Π", "π", "pi", "pi"),
          ("Ρ", "ρ", "rhô", "rho"), ("Σ", "σ", "sigma", "sigma"), ("Τ", "τ", "tau", "tau"), ("Υ", "υ", "upsilon", "upsilon"),
          ("Φ", "φ", "phi", "phi"), ("Χ", "χ", "khi", "chi"), ("Ψ", "ψ", "psi", "psi"), ("Ω", "ω", "oméga", "omega")]


def _greek(u, res):
    if not re.fullmatch(r"(?:l')?alphabet\s+grec|(?:les\s+)?lettres\s+grecques|(?:the\s+)?greek\s+(?:alphabet|letters)", u):
        return False
    res.interpretation(rf"\text{{{T('alphabet grec')}}}", T("alphabet grec"))
    fr = pick("fr", "en") == "fr"
    rows = [{"plain": f"{up} {lo} — {(nf if fr else ne)}", "text": f"{up} {lo} — {(nf if fr else ne)}"} for up, lo, nf, ne in _GREEK]
    res.add(T("Les 24 lettres"), rows, primary=True)
    res.add(T("Remarque"), note(T("Le sigma s'écrit ς en fin de mot. En sciences, on utilise aussi les variantes ϑ, ϕ et ϵ.")))
    return True


def _century(u, res):
    m = (re.fullmatch(r"(?:le\s+)?(\d{1,2})\s*(?:e|eme|ème|er|re)\s+si[eè]cle(?:\s+(av(?:ant)?\.?\s*j\.?-?c\.?))?", u)
         or re.fullmatch(r"(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)\s+century(?:\s+(bc|bce))?", u))
    if not m:
        return False
    n = int(m.group(1))
    if not 1 <= n <= 30:
        return False
    bc = bool(m.group(2))
    if bc:
        first, last = 100 * n, 100 * (n - 1) + 1
        span = T("de %(a)s à %(b)s av. J.-C.", a=first, b=last)
    else:
        first, last = 100 * (n - 1) + 1, 100 * n
        span = T("de %(a)s à %(b)s", a=first, b=last)
    ordinal = pick(f"{n}e" if n > 1 else "1er", f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}")
    res.interpretation(rf"\text{{{T('%(n)s siècle', n=ordinal)}}}", T("%(n)s siècle", n=ordinal))
    res.add(T("Années"), _t(span), primary=True)
    res.add(T("Remarque"), note(T("Il n'y a pas d'an 0 : le 1er siècle va de l'an 1 à l'an 100, donc chaque siècle commence par une année en 1 "
                                  "(le 21e siècle a commencé le 1er janvier 2001).")))
    return True


# ================================================================== entry point

def handle_sciences_everyday(q, res):
    if _busy:
        return False
    low = q.lower().replace("’", "'").strip().rstrip(" ?.").strip()
    u = low
    for f in (_round_trip, _race, _pages, _rows, _map_scale, _planet_year, _planet_day, _earth_day, _sound_water, _solar, _rpm,
              _magic, _hill, _greek, _century):
        if f(u, res):
            return True
    for f in (_laplace, _electrolysis, _elastic, _damped, _hz_rad, _rms, _vapour, _humidex_dew, _wheatstone, _rectifier, _ionisation):
        if f(q, u, res):
            return True
    if _chem_equation(q, res):
        return True
    return _rewrite(q.replace("’", "'").strip().rstrip(" ?.").strip(), res)
