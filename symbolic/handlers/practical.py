"""Small practical questions: driving range of a fuel tank, size comparisons (football fields, Olympic pools, bathtubs),
UV index, comfortable indoor humidity, knitting gauge, named characters' code points, letter case."""

from __future__ import annotations

import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import note
from .home import _eq, _f, _t

_NUM = r"(\d+(?:\.\d+)?)"
_MPG_US = 235.214583
_MPG_UK = 282.480936


def _n(x):
    """A count or an area: whole number from 1 000 on, else 4 significant digits."""
    return f"{round(x):d}" if abs(x) >= 1000 else _f(x, 4)


# ================================================================== fuel range

def _range(low, res):
    if not re.search(r"autonomie|range|how\s+far|distance\s+(?:possible|parcourable)|combien\s+de\s+km", low):
        return False
    mv = re.search(rf"{_NUM}\s*(l|litres?|liters?|gal|gallons?)\b", low)
    mc = re.search(rf"{_NUM}\s*(?:l|litres?|liters?)\s*/\s*100(?:\s*km)?", low)
    mm = re.search(rf"{_NUM}\s*(?:mpg|miles?\s+per\s+gallon)", low)
    if not mv or not (mc or mm) or (mc and mv.start() == mc.start()):
        return False
    uk = bool(re.search(r"\b(?:uk|imperial|imp[eé]rial)\b", low))
    gal_l = 4.54609 if uk else 3.785411784
    vol = float(mv.group(1)) * (gal_l if mv.group(2).startswith("gal") else 1)
    if mc:
        l100 = float(mc.group(1))
    else:
        mpg = float(mm.group(1))
        if mpg <= 0:
            return False
        l100 = (_MPG_UK if uk else _MPG_US) / mpg
    if vol <= 0 or l100 <= 0:
        return False
    km = vol / l100 * 100
    res.interpretation(rf"{_f(vol)}\ \text{{L}},\ {_f(l100)}\ \text{{L/100 km}}", f"{_f(vol)} L, {_f(l100)} L/100 km")
    res.add(T("Autonomie"), [_eq(rf"\frac{{{_f(vol)}}}{{{_f(l100)}}} \times 100 = {_f(km)}\ \text{{km}}", f"{_f(vol)} / {_f(l100)} × 100 = {_f(km)} km"),
                             _t(T("soit %(mi)s milles", mi=_f(km / 1.609344)))], primary=True)
    notes = [note(T("Réservoir plein jusqu'à la panne sèche : gardez une réserve d'environ 10 %%, soit %(k)s km de moins.", k=_f(km * 0.1, 3)))]
    if mm:
        notes.insert(0, note(T("Gallon impérial (4,546 L)") if uk else T("mpg américain (gallon de 3,785 L) ; ajoutez « UK » pour le gallon impérial.")))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== size comparisons

_FIFA = 105 * 68                     # m², FIFA recommended pitch
_NFL = 120 * 0.9144 * 53.3 * 0.9144  # m², end zones included
_POOL = 50 * 25 * 2                  # m³, Olympic pool at the 2 m minimum depth
_TUB = 0.150                         # m³, a filled bathtub


def _field(low, res):
    american = bool(re.search(r"american|americain|nfl|football\s+americain", low))
    m_area = re.search(r"(?:surface|superficie|aire|taille|dimensions?|how\s+big|size|area)\s+(?:d'un|du|of\s+an?|of\s+the|is\s+an?|is\s+the)?\s*"
                       r"(?:american\s+)?(?:terrain\s+de\s+(?:football|foot|soccer)|football\s+(?:field|pitch)|soccer\s+(?:field|pitch)|stade\s+de\s+foot)", low)
    m_count = re.search(rf"combien\s+de\s+terrains?\s+de\s+(?:foot(?:ball)?)\s+(?:dans|pour|en|sur)\s+{_NUM}\s*(km\^?2|km²|ha|hectares?|m\^?2|m²|acres?)"
                        rf"|how\s+many\s+(?:american\s+)?football\s+(?:fields|pitches)\s+(?:in|is|are\s+in)\s+{_NUM}\s*(km\^?2|km²|ha|hectares?|m\^?2|m²|acres?|square\s+(?:miles?|kilometers?|kilometres?))", low)
    if not (m_area or m_count):
        return False
    area = _NFL if american else _FIFA
    label = T("terrain de football américain (120 × 53,3 yd, zones d'en-but comprises)") if american else \
        T("terrain de football (105 × 68 m, dimensions recommandées par la FIFA)")
    if m_count:
        g = [x for x in m_count.groups() if x]
        v, u = float(g[0]), g[1]
        to_m2 = 1e6 if u.startswith(("km", "square k")) else 1e4 if u.startswith("h") else 4046.8564224 if u.startswith("acre") \
            else 2589988.110336 if u.startswith("square m") else 1
        total = v * to_m2
        n = total / area
        res.interpretation(rf"{_n(total)}\ \text{{m}}^2", f"{_n(total)} m²")
        res.add(T("Nombre de terrains"), _eq(rf"\frac{{{_n(total)}\ \text{{m}}^2}}{{{_n(area)}\ \text{{m}}^2}} \approx {_n(n)}",
                                             f"{_n(total)} m² / {_n(area)} m² ≈ {_n(n)}", caption=label), primary=True)
        return True
    res.interpretation(r"120 \times 53.3\ \text{yd}" if american else r"105 \times 68\ \text{m}",
                       "120 × 53.3 yd" if american else "105 × 68 m")
    res.add(T("Surface"), [_eq(rf"{_n(area)}\ \text{{m}}^2", f"{_n(area)} m²", caption=label),
                           _t(T("%(ha)s ha, %(ac)s acres", ha=_f(area / 1e4, 3), ac=_f(area / 4046.8564224, 3)))], primary=True)
    if not american:
        res.add(T("Remarque"), note(T("Les lois du jeu autorisent de 100 à 110 m sur 64 à 75 m pour les matchs internationaux. "
                                      "Un terrain de football américain (zones d'en-but comprises) fait environ 5 350 m² (1,32 acre).")))
    else:
        res.add(T("Remarque"), note(T("Sans les zones d'en-but : 100 × 53,3 yd ≈ 4 460 m². Un terrain de football (FIFA) fait 7 140 m² (1,76 acre).")))
    return True


def _pools(low, res):
    m = re.search(rf"combien\s+de\s+(piscines?\s+olympiques?|baignoires?)\s+(?:dans|pour|en)\s+(?:une\s+piscine\s+olympique|{_NUM}\s*(millions?\s+de\s+)?(l|litres?|m3|m\^3|m³))"
                  rf"|how\s+many\s+(olympic\s+(?:swimming\s+)?pools?|bathtubs?|baths)\s+(?:in|are\s+in|fit\s+in|would\s+fill)\s+(?:an?\s+olympic\s+(?:swimming\s+)?pool|{_NUM}\s*(million\s+)?(l|litres?|liters?|m3|m\^3|m³|gallons?))", low)
    if not m:
        return _pool_volume(low, res)
    g = m.groups()
    unit_name = g[0] or g[4]
    v, mil, u = (g[1], g[2], g[3]) if g[0] else (g[5], g[6], g[7])
    if v is None:          # « dans une piscine olympique »
        total = _POOL
    else:
        total = float(v) * (1e6 if mil else 1) * (1 if u.startswith("m") else 0.003785411784 if u.startswith("gal") else 0.001)
    per = _TUB if re.search(r"baignoire|bathtub|bath", unit_name) else _POOL
    if per == _POOL and v is None:
        return False
    n = total / per
    what = T("baignoires (150 L chacune)") if per == _TUB else T("piscines olympiques (50 × 25 × 2 m = 2 500 m³)")
    res.interpretation(rf"{_n(total)}\ \text{{m}}^3", f"{_n(total)} m³")
    res.add(T("Nombre"), _eq(rf"\frac{{{_n(total)}\ \text{{m}}^3}}{{{_f(per)}\ \text{{m}}^3}} \approx {_n(n)}",
                             f"{_n(total)} m³ / {_f(per)} m³ ≈ {_n(n)}", caption=what), primary=True)
    res.add(T("Remarque"), note(T("Piscine olympique : 50 × 25 m, 2 m de profondeur au minimum (3 m recommandés, soit 3 750 m³). "
                                  "Une baignoire pleine contient de 150 à 200 L.")))
    return True


def _pool_volume(low, res):
    if not re.search(r"(?:volume|contenance|capacite)\s+d'une\s+piscine\s+olympique|piscine\s+olympique\s+en\s+(?:litres|m3|m³)|"
                     r"(?:volume|capacity)\s+of\s+an\s+olympic\s+(?:swimming\s+)?pool|how\s+many\s+(?:liters|litres|gallons|m3|cubic\s+meters)\s+(?:in|is|are\s+in)\s+an\s+olympic\s+(?:swimming\s+)?pool", low):
        return False
    res.interpretation(r"50 \times 25 \times 2\ \text{m}", "50 × 25 × 2 m")
    res.add(T("Volume"), [_eq(r"2500\ \text{m}^3", "2500 m³"),
                          _t(T("2 500 000 litres, %(g)s gallons américains", g=_n(_POOL / 0.003785411784)))], primary=True)
    res.add(T("Remarque"), note(T("Piscine olympique : 50 × 25 m, 2 m de profondeur au minimum (3 m recommandés, soit 3 750 m³). "
                                  "Une baignoire pleine contient de 150 à 200 L.")))
    return True


# ================================================================== UV and humidity

_UV = [(2, "faible", "low", "Pas de protection nécessaire pour la plupart des gens.", "No protection needed for most people."),
       (5, "modéré", "moderate", "Lunettes de soleil et crème solaire ; de l'ombre autour de midi.",
        "Sunglasses and sunscreen; seek shade around midday."),
       (7, "élevé", "high", "Chapeau, lunettes, crème solaire SPF 30+ ; réduire l'exposition entre 12 h et 16 h.",
        "Hat, sunglasses, SPF 30+ sunscreen; reduce time in the sun between noon and 4 pm."),
       (10, "très élevé", "very high", "Éviter le soleil entre 12 h et 16 h ; protection complète, crème renouvelée toutes les 2 h.",
        "Avoid the sun between noon and 4 pm; full protection, reapply sunscreen every 2 hours."),
       (99, "extrême", "extreme", "Éviter toute exposition au soleil en milieu de journée ; peau non protégée brûlée en quelques minutes.",
        "Avoid all sun exposure around midday; unprotected skin burns within minutes.")]


def _uv(low, res):
    m = re.search(r"(?:indice|index)\s+uv\s*(?:de\s+|of\s+|=\s*|meaning\s+)?(\d+(?:\.\d+)?)|uv\s+(?:index\s+)?(\d+(?:\.\d+)?)\s+(?:meaning|signification)|"
                  r"uv\s+index\s+(?:meaning\s+)?(\d+(?:\.\d+)?)", low)
    if not m:
        return False
    v = float(next(x for x in m.groups() if x))
    if not 0 <= v <= 20:
        raise ParseError(T("L'indice UV va de 0 à environ 15."))
    _, fr, en, afr, aen = next(row for row in _UV if v <= row[0] + 0.49)
    level, name = pick(fr, en), T("indice UV")
    res.interpretation(rf"\text{{{name}}}\ {_f(v)}", f"{name} {_f(v)}")
    res.add(T("Niveau"), _t(level), primary=True)
    res.add(T("Conseil"), note(pick(afr, aen)))
    res.add(T("Échelle (OMS)"), note(T("0–2 faible, 3–5 modéré, 6–7 élevé, 8–10 très élevé, 11 et plus extrême.")))
    return True


def _humidity(low, res):
    if not re.search(r"(?:taux\s+d'humidite|humidite)\s+(?:ideal|confortable|recommande|interieur|ideale|conseille)|(?:ideal|comfortable|recommended|best)\s+(?:indoor\s+|room\s+|home\s+)?humidity|"
                     r"humidite\s+(?:ideale\s+)?(?:dans\s+une|d'une|pour\s+une)\s+(?:maison|chambre|piece)|indoor\s+humidity", low):
        return False
    res.interpretation(r"\text{" + T("humidité relative intérieure") + "}", T("humidité relative intérieure"))
    res.add(T("Plage confortable"), _t(T("de 40 à 60 % d'humidité relative")), primary=True)
    res.add(T("Repères"), [note(T("Moins de 30 % : air sec, gorge et peau irritées, électricité statique.")),
                           note(T("Plus de 60 % : condensation, moisissures et acariens favorisés.")),
                           note(T("Chambre : 40 à 50 % ; température conseillée 16 à 19 °C (pièces de vie 19 à 21 °C)."))])
    return True


# ================================================================== knitting gauge

def _gauge(low, res):
    if not re.search(r"maille|stitch|echantillon|gauge|tricot|knit|rang|rows?\b", low):
        return False
    m = (re.search(rf"{_NUM}\s*(mailles|stitches|sts|rangs|rows)\s*(?:pour|per|par|in|sur|=)\s*{_NUM}\s*(cm|in|inches|inch|pouces?|\")", low))
    if not m:
        return False
    lengths = [x for x in re.finditer(rf"{_NUM}\s*(cm|inches|inch|in|pouces?|\")(?![a-z])", low) if x.start(1) != m.start(3)]
    if len(lengths) != 1:
        return False
    mt = lengths[0]
    n, kind, ref, ru = float(m.group(1)), m.group(2), float(m.group(3)), m.group(4)
    tgt, tu = float(mt.group(1)), mt.group(2)
    to_cm = lambda v, u: v * (2.54 if u in ("in", "inches", "inch", "pouce", "pouces", '"') else 1)
    if ref <= 0:
        return False
    per_cm = n / to_cm(ref, ru)
    need = per_cm * to_cm(tgt, tu)
    rows = kind in ("rangs", "rows")
    word = (T("rangs") if rows else T("mailles"))
    res.interpretation(rf"\text{{{_f(n)} {word} / {_f(ref)} {ru}}} \to \text{{{_f(tgt)} {tu}}}", f"{_f(n)} {word} / {_f(ref)} {ru} → {_f(tgt)} {tu}")
    res.add(T("Rangs à tricoter") if rows else T("Mailles à monter"),
            _eq(rf"\frac{{{_f(n)}}}{{{_f(ref)}}} \times {_f(tgt)} = {_f(need, 4)} \to {round(need)}", f"{_f(n)} / {_f(ref)} × {_f(tgt)} = {_f(need, 4)} → {round(need)}"),
            primary=True)
    res.add(T("Remarque"), note(T("Mesurez l'échantillon après lavage ou blocage ; ajoutez les mailles de lisière et arrondissez au multiple du motif.")))
    return True


# ================================================================== text

_NAMED = {"euro": "€", "symbole euro": "€", "signe euro": "€", "euro sign": "€", "livre sterling": "£", "pound sign": "£", "pound": "£",
          "degre": "°", "symbole degre": "°", "signe degre": "°", "degree sign": "°", "degree": "°", "copyright": "©",
          "tiret cadratin": "—", "em dash": "—", "tiret demi-cadratin": "–", "en dash": "–", "espace insecable": "\u00a0",
          "non-breaking space": "\u00a0", "nbsp": "\u00a0", "e dans l'o": "œ", "o e lie": "œ", "e accent aigu": "é", "e aigu": "é",
          "e acute": "é", "dollar": "$", "yen": "¥", "section sign": "§", "paragraphe": "§", "marque deposee": "®", "registered sign": "®",
          "infini": "∞", "infinity": "∞", "pi": "π", "micro": "µ", "plus ou moins": "±", "plus-minus": "±"}


def _named_char(q, low, res):
    m = re.search(r"(?:unicode|code\s+point|point\s+de\s+code|code\s+unicode|code)\s+(?:of|for|du|de|de\s+la|de\s+l')\s*(?:the\s+|le\s+|la\s+|l')?"
                  r"(?:caractere\s+|character\s+|symbole\s+|signe\s+|sign\s+)?(.+?)(?:\s+(?:sign|symbol|character|caractere))?$", low)
    if not m:
        return False
    key = re.sub(r"\s+", " ", m.group(1)).strip()
    ch = _NAMED.get(key) or _NAMED.get(re.sub(r"^(?:symbole|signe|the)\s+", "", key))
    if not ch:
        return False
    from .computing import _char_codes
    return _char_codes(f"unicode code point of {ch}", f"unicode code point of {ch}", res)


def _case(q, low, res):
    m = re.match(r"^\s*(?:(?:mettre\s+)?en\s+)?(majuscules?|minuscules?|capitali[sz]er|capitali[sz]e|uppercase|lowercase|upper\s+case|lower\s+case|"
                 r"title\s+case|to\s+upper(?:case)?|to\s+lower(?:case)?)(?:\s+de\s+|\s*d'|\s+of\s+|\s*:\s*|\s+)(.+?)\s*$", q, re.I)
    if not m:
        return False
    kind = strip_accents(m.group(1).lower())
    text = m.group(2)
    if len(text) >= 2 and text[0] in "«\"'“" and text[-1] in "»\"'”":
        text = text[1:-1].strip(" \u00a0")
    if not text:
        return False
    if not re.search(r"[^\W\d_]", text):          # « uppercase 123 »: digits and symbols have no case
        res.interpretation(r"\text{" + T("Majuscules et minuscules") + "}", T("Majuscules et minuscules"))
        res.add(T("Résultat"), [{"plain": text, "text": text, "lang": "und"}, note(T("Pas de lettres : les chiffres et les symboles n'ont pas de casse, le texte reste le même."))],
                primary=True)
        return True
    if kind.startswith(("maj", "upper", "to upper")):
        out, title = text.upper(), T("En majuscules")
    elif kind.startswith(("min", "lower", "to lower")):
        out, title = text.lower(), T("En minuscules")
    else:
        out, title = " ".join(w[:1].upper() + w[1:].lower() for w in text.split(" ")), T("Initiales en majuscules")
    res.interpretation(r"\text{" + title + "}", title)
    res.add(title, {"plain": out, "text": out, "lang": "und"}, primary=True)          # the user's text, in no particular language
    return True


_CUE = re.compile(r"autonomie|range|how\s+far|combien\s+de\s+km|terrain|football|soccer|piscine|pool|baignoire|bath|uv|humidit|maille|stitch|\brangs\b|\brows\b|"
                  r"echantillon|gauge|tricot|knit|unicode|code\s+point|point\s+de\s+code|\bcode\s+d|majuscule|minuscule|"
                  r"capitali|uppercase|lowercase|upper\s+case|lower\s+case|title\s+case|to\s+upper|to\s+lower")


def handle_practical(q, res):
    raw = re.sub(r"\s+", " ", q.replace("’", "'")).strip().rstrip("?").strip()
    low = strip_accents(raw.lower())
    if not _CUE.search(low):
        return False
    if _case(raw, low, res):
        return True
    if _named_char(raw, low, res):
        return True
    for f in (_range, _field, _pools, _uv, _humidity, _gauge):
        if f(low, res):
            return True
    return False
