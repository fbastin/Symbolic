"""Text and language: reading and speaking time, typing speed, syllable counts (French and English heuristics),
plurals (English irregulars, French -al/-ail/-ou/-eu rules) and French conjugation (indicative present, simple future,
imperfect and passé composé of regular verbs and about forty common irregular ones).

French forms shown on the English page are items marked ``"lang": "fr"`` (quoted French, rendered with that language)."""

from __future__ import annotations

import re
import unicodedata

from ..i18n import T, pick
from ..parsing import ParseError
from .common import note


def _fr(text, caption=None):
    """A plain item holding French (a verb form, a French word): marked as French for the page and the leak test."""
    it = {"plain": text, "text": text, "lang": "fr"}
    if caption:
        it["caption"] = caption
    return it


def _quoting(text):
    """A note of the page's language that quotes French forms (j'ai sorti, être): marked with the page language so that
    the leak test leaves the quoted French alone."""
    return {"plain": text, "text": text, "lang": pick("fr", "en")}


def _plain(text, caption=None):
    it = {"plain": text, "text": text}
    if caption:
        it["caption"] = caption
    return it


def _mmss(minutes):
    s = round(minutes * 60)
    h, rem = divmod(s, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


def _num(x, nd=1):
    s = f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return s or "0"


# ================================================================== reading, speaking and typing

_READ_SILENT, _READ_ALOUD, _SPEECH = 240, 180, 130


def _reading(low, res):
    m = re.search(r"(?:temps|duree)\s+de\s+lecture\s+(?:de\s+|d'un\s+texte\s+de\s+|pour\s+)?(\d[\d ]*)\s*mots"
                  r"|(?:reading\s+time|time\s+to\s+read)\s+(?:of\s+|for\s+)?(?:a\s+)?(\d[\d,]*)\s*(?:-\s*)?words?"
                  r"|how\s+long\s+(?:does\s+it\s+take\s+)?to\s+read\s+(\d[\d,]*)\s*words"
                  r"|combien\s+de\s+temps\s+pour\s+lire\s+(\d[\d ]*)\s*mots", low)
    ms = re.search(r"(?:duree|temps)\s+(?:d'un\s+discours|de\s+parole|pour\s+(?:dire|prononcer))\s+(?:de\s+)?(\d[\d ]*)\s*mots"
                   r"|(?:speaking\s+time|speech\s+(?:length|time|duration)|time\s+to\s+(?:say|speak|give\s+a\s+speech\s+of))\s+(?:of\s+|for\s+)?"
                   r"(?:a\s+)?(\d[\d,]*)\s*(?:-\s*)?words?"
                   r"|how\s+long\s+is\s+a\s+(\d[\d,]*)\s*(?:-\s*)?word\s+speech", low)
    if not (m or ms):
        return False
    raw = next(g for g in (m or ms).groups() if g)
    n = int(re.sub(r"[ ,]", "", raw))
    if n <= 0:
        return False
    speech = bool(ms) and not m
    mr = re.search(r"(\d+)\s*(?:mots|words)\s*(?:par|per|/|a|an?)\s*min(?:ute)?\b|(\d+)\s*wpm\b", low)
    rate = int(mr.group(1) or mr.group(2)) if mr else 0
    res.add(T("Interprétation"), _plain(T("%(n)s mots", n=f"{n:,}".replace(",", pick(" ", ",")))))
    if rate > 0 and str(rate) != raw.replace(" ", "").replace(",", ""):      # « … à 250 mots par minute »: that rate first
        res.add(T("Temps de lecture"), [_plain(_mmss(n / rate), caption=T("à %(r)s mots/min", r=rate))], primary=True)
        res.add(T("Remarque"), note(T("Moyennes d'adultes : environ 240 mots/min en lecture silencieuse (Brysbaert, 2019 : 238 pour un "
                                      "texte documentaire, 260 pour un roman), 180 à voix haute, 120 à 150 pour un discours. "
                                      "Un texte technique se lit plus lentement.")))
        return True
    rows = [_plain(_mmss(n / _READ_SILENT), caption=T("lecture silencieuse (%(r)s mots/min)", r=_READ_SILENT)),
            _plain(_mmss(n / _READ_ALOUD), caption=T("lecture à voix haute (%(r)s mots/min)", r=_READ_ALOUD)),
            _plain(_mmss(n / _SPEECH), caption=T("discours, débit posé (%(r)s mots/min)", r=_SPEECH))]
    if speech:
        rows = [rows[2], rows[1], rows[0]]
    res.add(T("Durée de parole") if speech else T("Temps de lecture"), rows, primary=True)
    res.add(T("Remarque"), note(T("Moyennes d'adultes : environ 240 mots/min en lecture silencieuse (Brysbaert, 2019 : 238 pour un "
                                  "texte documentaire, 260 pour un roman), 180 à voix haute, 120 à 150 pour un discours. "
                                  "Un texte technique se lit plus lentement.")))
    return True


def _typing(low, res):
    m = re.search(r"(\d[\d ,]*)\s*(mots|words|caracteres|characters|chars|frappes|signes|keystrokes)\s+(?:en|in)\s+(\d+(?:\.\d+)?)\s*"
                  r"(min|minutes?|s|sec|secondes?|seconds?)\b", low)
    if not m or not re.search(r"frappe|typing|type[ds]?\b|wpm|mots\s+par\s+minute|words\s+per\s+minute|dactylo|clavier|keyboard", low):
        return False
    n = int(re.sub(r"[ ,]", "", m.group(1)))
    t = float(m.group(3)) / (60 if m.group(4).startswith("s") else 1)
    if n <= 0 or t <= 0:
        return False
    words = m.group(2) in ("mots", "words")
    wpm = n / t if words else n / 5 / t
    unit = T("mots") if words else T("caractères")
    res.add(T("Interprétation"), _plain(f"{n} {unit}, {_num(t * 60 if t < 1 else t, 2)} {'s' if t < 1 else 'min'}"))
    rows = [_plain(T("%(w)s mots par minute", w=_num(wpm)), caption=None if words else T("1 mot = 5 caractères, espaces compris"))]
    if not words:
        rows.append(_plain(T("%(c)s caractères par minute", c=_num(n / t, 0))))
    else:
        rows.append(_plain(T("environ %(c)s caractères par minute", c=_num(wpm * 5, 0))))
    res.add(T("Vitesse de frappe"), rows, primary=True)
    res.add(T("Repères"), note(T("Moyenne au clavier : environ 40 mots/min (200 caractères/min) ; bon dactylographe : 60 à 80 ; "
                                 "à deux doigts : 20 à 30.")))
    return True


# ================================================================== syllables

_FR_V = "aeiouyàâäéèêëîïôöùûüœæ"
_EN_V = "aeiouy"


def _fr_syllables(word):
    """Spoken syllables of a French word (heuristic): groups of vowels, a final mute e dropped, é or a diaeresis
    splitting a group (cré-é, na-ïf)."""
    w = word.lower().replace("œ", "oe").replace("æ", "ae")
    w = re.sub(r"qu", "q", w)
    w = re.sub(r"gu(?=[eiéèêy])", "g", w)
    groups = re.findall(rf"[{_FR_V}]+", w)
    n = 0
    for g in groups:
        n += 1
        # hiatus: é followed by a vowel (créé, théâtre), or a diaeresis (naïf, Noël)
        n += len(re.findall(r"é(?=[aeiouàâéèêîôû])|[aeiouéè](?=[ïëü])", g))
    if n > 1 and re.search(rf"[^{_FR_V}]es?$", w):
        n -= 1                          # mute final e (tables, porte), never the only vowel (le, des)
    elif n > 1 and re.search(r"[^aeiouy]ent$", w) and len(groups) >= 2 and w not in ("souvent", "comment", "moment", "client", "patient"):
        pass                            # -ent: verb (parlent, 1 syllable) or noun (moment): left counted, see the note
    return max(n, 1) if groups else 0


_EN_EXCEPT = {"the": 1, "every": 3, "different": 3, "business": 2, "people": 2, "area": 3, "idea": 3, "being": 2,
              "create": 2, "poem": 2, "quiet": 2, "science": 2, "fire": 1, "hour": 1, "our": 1, "naive": 2,
              "recipe": 3, "simile": 3, "apostrophe": 4, "cafe": 2, "lion": 2, "real": 1, "ruin": 2, "piano": 3,
              "video": 3, "radio": 3, "museum": 3, "chocolate": 3, "family": 3, "interesting": 4, "wednesday": 2}


def _en_syllables(word):
    """English syllables (heuristic): vowel groups, a silent final e dropped (but -le after a consonant kept), -ed only
    after t or d, plus a short list of exceptions."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    if w in _EN_EXCEPT:
        return _EN_EXCEPT[w]
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee", "ye")) and n > 1:
        n -= 1
    elif w.endswith("le") and len(w) > 2 and w[-3] in "aeiouy" and n > 1:
        n -= 1                          # whale, mile
    if w.endswith("ed") and len(w) > 3 and w[-3] not in "td" and n > 1:
        n -= 1                          # jumped, played
    if w.endswith("es") and len(w) > 3 and w[-3] not in "sxzhcg" and n > 1 and not w.endswith(("ies", "ees")):
        n -= 1                          # makes, hopes
    n += len(re.findall(r"[aeiou]ia|io(?!u)|eo|ua|uo", w)) if re.search(r"(?:ia|io|eo|ua|uo)", w) else 0
    if re.search(r"(?:tion|sion|cious|tious|cial|tial|cian|geous)", w):
        n -= len(re.findall(r"(?:tion|sion|cious|tious|cial|tial|cian|geous)", w))
    return max(n, 1)


def _syllables(q, low, res):
    m = re.search(r"(?:nombre\s+de\s+syllabes|combien\s+(?:de|y\s+a-t-il\s+de)\s+syllabes)\s+(?:dans|de|du\s+mot|pour|a)\s+(.+)$"
                  r"|(?:compter\s+les\s+syllabes|syllabes)\s+(?:de|du\s+mot|dans)\s+(.+)$"
                  r"|(?:how\s+many\s+syllables|number\s+of\s+syllables|syllable\s+count|count\s+(?:the\s+)?syllables)\s+(?:are\s+there\s+)?"
                  r"(?:in|of|for)\s+(?:the\s+word\s+)?(.+)$|syllables\s+in\s+(.+)$", low)
    if not m:
        return False
    span = next(i for i in range(1, 5) if m.group(i))
    text = q[m.start(span):m.end(span)].strip().strip(" ?!.")
    text = re.sub(r"^(?:le\s+mot|la\s+phrase|the\s+word|the\s+phrase|the\s+sentence)\s+", "", text, flags=re.I)
    if len(text) >= 2 and text[0] in "«\"“'‘" and text[-1] in "»\"”'’":
        text = text[1:-1].strip()
    words = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", text)
    if not words or len(words) > 40:
        return False
    french = bool(re.search(r"syllabe", low)) and not re.search(r"\benglish\b|anglais", low) or bool(re.search(r"french|francais", low))
    count = _fr_syllables if french else _en_syllables
    parts = []
    for w in words:
        for piece in re.split(r"['’-]", w):
            if piece:
                parts.append((piece, count(piece)))
    total = sum(n for _, n in parts)
    mk = _fr if french else _plain
    res.add(T("Interprétation"), mk(text))
    res.add(T("Nombre de syllabes"), _plain(str(total)) if len(parts) == 1 else
            [_plain(str(total)), mk(" + ".join(f"{w} {n}" for w, n in parts))], primary=True)
    res.add(T("Remarque"), note(T("Estimation par règles : syllabes orales du français (e muet final non compté ; la poésie le compte "
                                  "devant une consonne), ou règles usuelles de l'anglais. Les formes en -ent des verbes "
                                  "(ils parlent) sont comptées comme écrites.") if french else
                                T("Estimation par les règles usuelles de l'anglais (groupes de voyelles, e muet final) ; "
                                  "quelques mots font exception.")))
    return True


# ================================================================== plurals

_EN_IRREG = {
    "man": "men", "woman": "women", "child": "children", "person": "people", "mouse": "mice", "louse": "lice", "goose": "geese",
    "foot": "feet", "tooth": "teeth", "ox": "oxen", "die": "dice", "penny": "pennies (pence)",
    "cactus": "cacti (or cactuses)", "fungus": "fungi", "nucleus": "nuclei", "radius": "radii", "stimulus": "stimuli",
    "alumnus": "alumni", "syllabus": "syllabi (or syllabuses)", "focus": "foci (or focuses)", "octopus": "octopuses",
    "virus": "viruses", "genus": "genera", "corpus": "corpora",
    "analysis": "analyses", "crisis": "crises", "thesis": "theses", "axis": "axes", "hypothesis": "hypotheses", "oasis": "oases",
    "parenthesis": "parentheses", "diagnosis": "diagnoses", "basis": "bases", "ellipsis": "ellipses", "synopsis": "synopses",
    "phenomenon": "phenomena", "criterion": "criteria", "datum": "data", "medium": "media (or mediums)", "bacterium": "bacteria",
    "curriculum": "curricula", "memorandum": "memoranda", "stratum": "strata", "millennium": "millennia",
    "appendix": "appendices (or appendixes)", "index": "indices (or indexes)", "matrix": "matrices", "vertex": "vertices",
    "formula": "formulae (or formulas)", "antenna": "antennae (or antennas)", "larva": "larvae", "vertebra": "vertebrae",
    "alga": "algae", "nebula": "nebulae", "cherub": "cherubim (or cherubs)",
    "knife": "knives", "wife": "wives", "life": "lives", "leaf": "leaves", "loaf": "loaves", "wolf": "wolves", "half": "halves",
    "calf": "calves", "shelf": "shelves", "thief": "thieves", "elf": "elves", "self": "selves", "sheaf": "sheaves",
    "scarf": "scarves (or scarfs)", "hoof": "hooves (or hoofs)", "dwarf": "dwarfs (or dwarves)", "roof": "roofs", "chief": "chiefs",
    "belief": "beliefs", "chef": "chefs", "cliff": "cliffs", "proof": "proofs",
    "potato": "potatoes", "tomato": "tomatoes", "hero": "heroes", "echo": "echoes", "veto": "vetoes", "torpedo": "torpedoes",
    "embargo": "embargoes", "volcano": "volcanoes (or volcanos)", "mosquito": "mosquitoes (or mosquitos)",
    "tornado": "tornadoes (or tornados)", "piano": "pianos", "photo": "photos", "radio": "radios", "zero": "zeros",
    "kilo": "kilos", "memo": "memos", "zoo": "zoos", "video": "videos", "studio": "studios",
    "quiz": "quizzes", "fez": "fezzes", "bus": "buses", "gas": "gases",
}
_EN_SAME = {"sheep", "deer", "fish", "moose", "series", "species", "aircraft", "spacecraft", "salmon", "bison", "trout",
            "offspring", "swine", "means", "headquarters", "cod", "shrimp", "news"}


def _en_plural(w):
    lw = w.lower()
    if lw in _EN_SAME:
        return lw + (" (fishes: several kinds)" if lw == "fish" else ""), T("invariable")
    if lw in _EN_IRREG:
        return _EN_IRREG[lw], T("pluriel irrégulier")
    if re.search(r"(?:s|x|z|ch|sh)$", lw):
        return lw + "es", T("-s, -x, -z, -ch, -sh : + es")
    if re.search(r"[^aeiou]y$", lw):
        return lw[:-1] + "ies", T("consonne + y : -ies")
    return lw + "s", T("règle générale : + s")


_FR_AL_S = {"bal", "carnaval", "chacal", "festival", "récital", "régal", "cal", "narval", "pal", "cérémonial"}
_FR_AIL_AUX = {"bail": "baux", "corail": "coraux", "émail": "émaux", "soupirail": "soupiraux", "travail": "travaux",
               "vantail": "vantaux", "vitrail": "vitraux"}
_FR_OU_X = {"bijou", "caillou", "chou", "genou", "hibou", "joujou", "pou"}
_FR_EU_S = {"landau", "sarrau", "bleu", "pneu", "émeu", "lieu"}
_FR_IRREG = {"œil": "yeux", "ciel": "cieux", "aïeul": "aïeux", "madame": "mesdames", "monsieur": "messieurs",
             "mademoiselle": "mesdemoiselles", "bonhomme": "bonshommes", "gentilhomme": "gentilshommes", "idéal": "idéaux (ou idéals)",
             "val": "vaux (ou vals)", "étal": "étals (ou étaux)"}


def _fr_plural(w):
    lw = w.lower()
    if lw in _FR_IRREG:
        extra = {"œil": T(" (œils dans les noms composés : des œils-de-bœuf)"), "ciel": T(" (ciels en peinture ou pour un climat)"),
                 "aïeul": T(" (aïeuls : les grands-parents)")}.get(lw, "")
        return _FR_IRREG[lw] + extra, T("pluriel irrégulier")
    if re.search(r"[sxz]$", lw):
        return lw, T("-s, -x, -z : invariable")
    if lw.endswith("al"):
        if lw in _FR_AL_S:
            return lw + "s", T("exception en -als (bal, carnaval, chacal, festival, récital, régal…)")
        return lw[:-2] + "aux", T("-al : -aux")
    if lw.endswith("ail"):
        if lw in _FR_AIL_AUX:
            return _FR_AIL_AUX[lw], T("exception en -aux (bail, corail, émail, soupirail, travail, vantail, vitrail)")
        return lw + "s", T("-ail : -ails")
    if lw.endswith("ou"):
        if lw in _FR_OU_X:
            return lw + "x", T("exception en -oux (bijou, caillou, chou, genou, hibou, joujou, pou)")
        return lw + "s", T("-ou : -ous")
    if re.search(r"(?:au|eau|eu|œu)$", lw):
        if lw in _FR_EU_S:
            return lw + "s", T("exception en -s (landau, sarrau, bleu, pneu, émeu, lieu le poisson)")
        return lw + "x", T("-au, -eau, -eu : + x")
    return lw + "s", T("règle générale : + s")


def _plural(q, low, res):
    m = re.search(r"(?:quel\s+est\s+le\s+)?pluriel\s+(?:anglais\s+|en\s+anglais\s+)?(?:de\s+|d'|du\s+mot\s+)(?:l'|la\s+|le\s+|un\s+|une\s+)?([^\W\d_][\w'-]*)(?:\s+en\s+anglais)?$"
                  r"|(?:what\s+is\s+the\s+)?(?:french\s+)?plural\s+(?:form\s+)?of\s+(?:the\s+word\s+)?(?:an?\s+|the\s+)?([^\W\d_][\w'-]*)(?:\s+in\s+french)?$",
                  low)
    if not m:
        return False
    span = 1 if m.group(1) else 2
    word = q[m.start(span):m.end(span)]
    french = (span == 1 and not re.search(r"anglais", low)) or bool(re.search(r"\bfrench\b", low))
    if french:                          # « oeil », « coeur » typed without the ligature
        word = re.sub(r"oe(?=u|il)", "œ", word, flags=re.I)
    plural, rule = (_fr_plural if french else _en_plural)(word)
    mk = _fr if french else _plain
    res.add(T("Interprétation"), mk(word.lower(), caption=T("nom français") if french else T("nom anglais")))
    res.add(T("Pluriel"), mk(plural, caption=rule), primary=True)
    return True


# ================================================================== French conjugation

_PRON = ("je", "tu", "il/elle", "nous", "vous", "ils/elles")
_H_ASPIRE = ("hach", "hant", "happ", "harcel", "hauss", "heurt", "hiss", "hurl", "hériss", "halet", "hâl")


def _elide(form):
    return bool(re.match(r"[aeiouyàâéèêîïôûh]", form)) and not form.startswith(_H_ASPIRE)


def _with_pronoun(i, form):
    if i == 0 and _elide(form):
        return "j'" + form
    return f"{_PRON[i]} {form}"


# irregular verbs: present (6 forms), imperfect stem, future stem, past participle
_IRREG = {
    "être": (("suis", "es", "est", "sommes", "êtes", "sont"), "ét", "ser", "été"),
    "avoir": (("ai", "as", "a", "avons", "avez", "ont"), "av", "aur", "eu"),
    "aller": (("vais", "vas", "va", "allons", "allez", "vont"), "all", "ir", "allé"),
    "faire": (("fais", "fais", "fait", "faisons", "faites", "font"), "fais", "fer", "fait"),
    "dire": (("dis", "dis", "dit", "disons", "dites", "disent"), "dis", "dir", "dit"),
    "pouvoir": (("peux", "peux", "peut", "pouvons", "pouvez", "peuvent"), "pouv", "pourr", "pu"),
    "vouloir": (("veux", "veux", "veut", "voulons", "voulez", "veulent"), "voul", "voudr", "voulu"),
    "savoir": (("sais", "sais", "sait", "savons", "savez", "savent"), "sav", "saur", "su"),
    "venir": (("viens", "viens", "vient", "venons", "venez", "viennent"), "ven", "viendr", "venu"),
    "tenir": (("tiens", "tiens", "tient", "tenons", "tenez", "tiennent"), "ten", "tiendr", "tenu"),
    "voir": (("vois", "vois", "voit", "voyons", "voyez", "voient"), "voy", "verr", "vu"),
    "prendre": (("prends", "prends", "prend", "prenons", "prenez", "prennent"), "pren", "prendr", "pris"),
    "mettre": (("mets", "mets", "met", "mettons", "mettez", "mettent"), "mett", "mettr", "mis"),
    "devoir": (("dois", "dois", "doit", "devons", "devez", "doivent"), "dev", "devr", "dû"),
    "croire": (("crois", "crois", "croit", "croyons", "croyez", "croient"), "croy", "croir", "cru"),
    "boire": (("bois", "bois", "boit", "buvons", "buvez", "boivent"), "buv", "boir", "bu"),
    "écrire": (("écris", "écris", "écrit", "écrivons", "écrivez", "écrivent"), "écriv", "écrir", "écrit"),
    "lire": (("lis", "lis", "lit", "lisons", "lisez", "lisent"), "lis", "lir", "lu"),
    "recevoir": (("reçois", "reçois", "reçoit", "recevons", "recevez", "reçoivent"), "recev", "recevr", "reçu"),
    "connaître": (("connais", "connais", "connaît", "connaissons", "connaissez", "connaissent"), "connaiss", "connaîtr", "connu"),
    "vivre": (("vis", "vis", "vit", "vivons", "vivez", "vivent"), "viv", "vivr", "vécu"),
    "courir": (("cours", "cours", "court", "courons", "courez", "courent"), "cour", "courr", "couru"),
    "mourir": (("meurs", "meurs", "meurt", "mourons", "mourez", "meurent"), "mour", "mourr", "mort"),
    "naître": (("nais", "nais", "naît", "naissons", "naissez", "naissent"), "naiss", "naîtr", "né"),
    "envoyer": (("envoie", "envoies", "envoie", "envoyons", "envoyez", "envoient"), "envoy", "enverr", "envoyé"),
    "ouvrir": (("ouvre", "ouvres", "ouvre", "ouvrons", "ouvrez", "ouvrent"), "ouvr", "ouvrir", "ouvert"),
    "offrir": (("offre", "offres", "offre", "offrons", "offrez", "offrent"), "offr", "offrir", "offert"),
    "souffrir": (("souffre", "souffres", "souffre", "souffrons", "souffrez", "souffrent"), "souffr", "souffrir", "souffert"),
    "couvrir": (("couvre", "couvres", "couvre", "couvrons", "couvrez", "couvrent"), "couvr", "couvrir", "couvert"),
    "partir": (("pars", "pars", "part", "partons", "partez", "partent"), "part", "partir", "parti"),
    "sortir": (("sors", "sors", "sort", "sortons", "sortez", "sortent"), "sort", "sortir", "sorti"),
    "dormir": (("dors", "dors", "dort", "dormons", "dormez", "dorment"), "dorm", "dormir", "dormi"),
    "sentir": (("sens", "sens", "sent", "sentons", "sentez", "sentent"), "sent", "sentir", "senti"),
    "mentir": (("mens", "mens", "ment", "mentons", "mentez", "mentent"), "ment", "mentir", "menti"),
    "servir": (("sers", "sers", "sert", "servons", "servez", "servent"), "serv", "servir", "servi"),
    "rire": (("ris", "ris", "rit", "rions", "riez", "rient"), "ri", "rir", "ri"),
    "suivre": (("suis", "suis", "suit", "suivons", "suivez", "suivent"), "suiv", "suivr", "suivi"),
    "plaire": (("plais", "plais", "plaît", "plaisons", "plaisez", "plaisent"), "plais", "plair", "plu"),
    "conduire": (("conduis", "conduis", "conduit", "conduisons", "conduisez", "conduisent"), "conduis", "conduir", "conduit"),
    "craindre": (("crains", "crains", "craint", "craignons", "craignez", "craignent"), "craign", "craindr", "craint"),
    "peindre": (("peins", "peins", "peint", "peignons", "peignez", "peignent"), "peign", "peindr", "peint"),
    "valoir": (("vaux", "vaux", "vaut", "valons", "valez", "valent"), "val", "vaudr", "valu"),
}
# verbs built on an irregular base: prefix + base (the forms follow the base)
_PREFIXED = {
    "comprendre": ("com", "prendre"), "apprendre": ("ap", "prendre"), "surprendre": ("sur", "prendre"),
    "reprendre": ("re", "prendre"), "entreprendre": ("entre", "prendre"),
    "permettre": ("per", "mettre"), "promettre": ("pro", "mettre"), "admettre": ("ad", "mettre"), "remettre": ("re", "mettre"),
    "commettre": ("com", "mettre"), "soumettre": ("sou", "mettre"), "transmettre": ("trans", "mettre"), "omettre": ("o", "mettre"),
    "devenir": ("de", "venir"), "revenir": ("re", "venir"), "parvenir": ("par", "venir"), "intervenir": ("inter", "venir"),
    "convenir": ("con", "venir"), "prévenir": ("pré", "venir"), "survenir": ("sur", "venir"),
    "obtenir": ("ob", "tenir"), "retenir": ("re", "tenir"), "contenir": ("con", "tenir"), "maintenir": ("main", "tenir"),
    "soutenir": ("sou", "tenir"), "appartenir": ("appar", "tenir"), "détenir": ("dé", "tenir"), "entretenir": ("entre", "tenir"),
    "décrire": ("d", "écrire"), "inscrire": ("insc", "rire_écrire"), "refaire": ("re", "faire"), "défaire": ("dé", "faire"),
    "satisfaire": ("satis", "faire"), "redire": ("re", "dire"), "revoir": ("re", "voir"), "repartir": ("re", "partir"),
    "décevoir": ("dé", "cevoir"), "apercevoir": ("aper", "cevoir"), "concevoir": ("con", "cevoir"), "percevoir": ("per", "cevoir"),
    "reconnaître": ("re", "connaître"), "découvrir": ("dé", "couvrir"), "recouvrir": ("re", "couvrir"), "rouvrir": ("r", "ouvrir"),
    "parcourir": ("par", "courir"), "secourir": ("se", "courir"), "accourir": ("ac", "courir"),
    "paraître": ("par", "aître"), "apparaître": ("appar", "aître"), "disparaître": ("dispar", "aître"),
    "ressentir": ("res", "sentir"), "consentir": ("con", "sentir"), "endormir": ("en", "dormir"), "poursuivre": ("pour", "suivre"),
    "sourire": ("sou", "rire"), "déplaire": ("dé", "plaire"), "produire": ("pro", "duire"), "construire": ("cons", "truire"),
    "traduire": ("tra", "duire"), "réduire": ("ré", "duire"), "introduire": ("intro", "duire"), "détruire": ("dé", "truire"),
    "cuire": ("c", "uire"), "plaindre": ("pl", "aindre"), "éteindre": ("ét", "eindre"), "atteindre": ("att", "eindre"),
    "rejoindre": ("rej", "oindre"), "joindre": ("j", "oindre"), "survivre": ("sur", "vivre"), "revivre": ("re", "vivre"),
    "renvoyer": ("r", "envoyer"),
}
# endings shared by a whole family (stems on the left of the base): "-cevoir" like recevoir, "-aître" like connaître…
_FAMILY = {
    "cevoir": (("çois", "çois", "çoit", "cevons", "cevez", "çoivent"), "cev", "cevr", "çu"),
    "aître": (("ais", "ais", "aît", "aissons", "aissez", "aissent"), "aiss", "aîtr", "u"),
    "duire": (("duis", "duis", "duit", "duisons", "duisez", "duisent"), "duis", "duir", "duit"),
    "truire": (("truis", "truis", "truit", "truisons", "truisez", "truisent"), "truis", "truir", "truit"),
    "uire": (("uis", "uis", "uit", "uisons", "uisez", "uisent"), "uis", "uir", "uit"),
    "aindre": (("ains", "ains", "aint", "aignons", "aignez", "aignent"), "aign", "aindr", "aint"),
    "eindre": (("eins", "eins", "eint", "eignons", "eignez", "eignent"), "eign", "eindr", "eint"),
    "oindre": (("oins", "oins", "oint", "oignons", "oignez", "oignent"), "oign", "oindr", "oint"),
    "rire_écrire": (("ris", "ris", "rit", "rivons", "rivez", "rivent"), "riv", "rir", "rit"),
}
# passé composé with être (when used without a direct object)
_ETRE = {"aller", "venir", "devenir", "revenir", "parvenir", "intervenir", "survenir", "arriver", "partir", "repartir", "sortir",
         "entrer", "rentrer", "monter", "descendre", "naître", "mourir", "rester", "tomber", "retourner", "passer", "décéder",
         "apparaître", "redescendre", "remonter", "retomber"}
_BOTH = {"sortir", "rentrer", "monter", "descendre", "retourner", "passer", "remonter", "redescendre"}
# third-group verbs in -ir and others this module does not conjugate
_UNSUPPORTED = {"acquérir", "conquérir", "requérir", "bouillir", "cueillir", "accueillir", "recueillir", "fuir", "s'enfuir",
                "vêtir", "haïr", "faillir", "gésir", "ouïr", "assaillir", "tressaillir", "défaillir", "falloir", "pleuvoir",
                "asseoir", "mouvoir", "émouvoir", "promouvoir", "pourvoir", "prévoir", "seoir", "choir", "déchoir", "échoir",
                "coudre", "moudre", "résoudre", "absoudre", "dissoudre", "battre", "combattre", "abattre", "débattre", "rompre",
                "interrompre", "corrompre", "vaincre", "convaincre", "clore", "conclure", "inclure", "exclure", "taire", "maudire",
                "bruire", "frire", "luire", "nuire", "prédire", "contredire", "interdire", "médire", "élire", "relire"}
_EL_ET_GRAVE = {"geler", "dégeler", "congeler", "surgeler", "peler", "modeler", "acheter", "racheter", "celer", "ciseler",
                "démanteler", "écarteler", "harceler", "marteler", "crocheter", "fureter", "haleter"}
_C = "bcdfghjklmnpqrstvwxz"


def _ger_cer(stem, ending):
    """manger -> mangeons, commencer -> commençons: a soft c or g kept before a or o."""
    if ending[:1] in ("a", "o"):
        if stem.endswith("c"):
            return stem[:-1] + "ç"
        if stem.endswith("g"):
            return stem + "e"
    return stem


def _mute_stem(inf, stem):
    """The stem before a mute e (je lève, j'appelle, je préfère, j'emploie)."""
    if re.search(r"[ou]yer$", inf):
        return stem[:-1] + "i"
    if re.search(r"e[lt]er$", inf):
        if inf in _EL_ET_GRAVE:
            return stem[:-2] + "è" + stem[-1]
        return stem + stem[-1]
    m = re.search(rf"e([{_C}])$", stem)
    if m:
        return stem[:-2] + "è" + m.group(1)
    m = re.search(rf"é([{_C}]+)$", stem)
    if m:
        return stem[:m.start()] + "è" + m.group(1)
    return stem


def _future_stem_er(inf, stem):
    if re.search(r"[ou]yer$", inf):
        return stem[:-1] + "ier"
    if re.search(r"e[lt]er$", inf) or re.search(rf"e[{_C}]$", stem):
        return _mute_stem(inf, stem) + "er"
    return inf                                      # préférer -> préférerai (traditional spelling)


def _conjugate(inf):
    """(group label, auxiliary, past participle, {tense: 6 forms}) or None."""
    base = None
    if inf in _IRREG:
        pres, impf, fut, pp = _IRREG[inf]
        prefix = ""
        base = inf
    elif inf in _PREFIXED:
        prefix, b = _PREFIXED[inf]
        pres, impf, fut, pp = _IRREG[b] if b in _IRREG else _FAMILY[b]
        base = b
    elif inf.endswith("er"):
        stem = inf[:-2]
        ends = ("e", "es", "e", "ons", "ez", "ent")
        pres = tuple((_mute_stem(inf, stem) if i in (0, 1, 2, 5) else _ger_cer(stem, e)) + e for i, e in enumerate(ends))
        imp_ends = ("ais", "ais", "ait", "ions", "iez", "aient")
        impf_forms = tuple(_ger_cer(stem, e) + e for e in imp_ends)
        fut_forms = tuple(_future_stem_er(inf, stem) + e for e in ("ai", "as", "a", "ons", "ez", "ont"))
        return T("1er groupe"), inf in _ETRE, stem + "é", {"present": pres, "imparfait": impf_forms, "futur": fut_forms}
    elif inf.endswith("ir") and inf not in _UNSUPPORTED and not inf.endswith(("venir", "tenir", "oir")):
        stem = inf[:-2]
        pres = (stem + "is", stem + "is", stem + "it", stem + "issons", stem + "issez", stem + "issent")
        impf, fut, pp, prefix = stem + "iss", inf, stem + "i", ""
        group = T("2e groupe")
        return group, inf in _ETRE, pp, _tenses(prefix, pres, impf, fut)
    elif re.search(r"(?:endre|andre|ondre|erdre|ordre)$", inf) and not inf.endswith("prendre") and inf not in _UNSUPPORTED:
        stem = inf[:-2]
        pres = (stem + "s", stem + "s", stem, stem + "ons", stem + "ez", stem + "ent")
        return T("3e groupe"), inf in _ETRE, stem + "u", _tenses("", pres, stem, inf[:-1])
    else:
        return None
    group = T("3e groupe") if base not in ("aller",) else T("3e groupe (aller est irrégulier)")
    if base in ("être", "avoir"):
        group = T("auxiliaire")
    return group, inf in _ETRE, prefix + pp, _tenses(prefix, pres, impf, fut)


def _tenses(prefix, pres, impf, fut):
    return {"present": tuple(prefix + p for p in pres),
            "imparfait": tuple(prefix + impf + e for e in ("ais", "ais", "ait", "ions", "iez", "aient")),
            "futur": tuple(prefix + fut + e for e in ("ai", "as", "a", "ons", "ez", "ont"))}


# passé simple of the irregular bases: (stem, type) with type i (-is), u (-us) or in (-ins, venir and tenir); er: like 1st group
_PS_IRREG = {
    "être": ("f", "u"), "avoir": ("e", "u"), "aller": ("all", "er"), "faire": ("f", "i"), "dire": ("d", "i"),
    "pouvoir": ("p", "u"), "vouloir": ("voul", "u"), "savoir": ("s", "u"), "venir": ("v", "in"), "tenir": ("t", "in"),
    "voir": ("v", "i"), "prendre": ("pr", "i"), "mettre": ("m", "i"), "devoir": ("d", "u"), "croire": ("cr", "u"),
    "boire": ("b", "u"), "écrire": ("écriv", "i"), "lire": ("l", "u"), "recevoir": ("reç", "u"), "connaître": ("conn", "u"),
    "vivre": ("véc", "u"), "courir": ("cour", "u"), "mourir": ("mour", "u"), "naître": ("naqu", "i"), "envoyer": ("envoy", "er"),
    "ouvrir": ("ouvr", "i"), "offrir": ("offr", "i"), "souffrir": ("souffr", "i"), "couvrir": ("couvr", "i"),
    "partir": ("part", "i"), "sortir": ("sort", "i"), "dormir": ("dorm", "i"), "sentir": ("sent", "i"), "mentir": ("ment", "i"),
    "servir": ("serv", "i"), "rire": ("r", "i"), "suivre": ("suiv", "i"), "plaire": ("pl", "u"), "conduire": ("conduis", "i"),
    "craindre": ("craign", "i"), "peindre": ("peign", "i"), "valoir": ("val", "u"),
    "cevoir": ("ç", "u"), "aître": ("", "u"), "duire": ("duis", "i"), "truire": ("truis", "i"), "uire": ("uis", "i"),
    "aindre": ("aign", "i"), "eindre": ("eign", "i"), "oindre": ("oign", "i"), "rire_écrire": ("riv", "i"),
}
_PS_ENDS = {"i": ("is", "is", "it", "îmes", "îtes", "irent"), "u": ("us", "us", "ut", "ûmes", "ûtes", "urent"),
            "in": ("ins", "ins", "int", "înmes", "întes", "inrent")}


def _passe_simple(inf):
    """The six forms of the passé simple, or None."""
    if inf in _IRREG or inf in _PREFIXED:
        prefix, base = ("", inf) if inf in _IRREG else _PREFIXED[inf]
        stem, kind = _PS_IRREG[base]
        if kind == "er":
            return tuple(prefix + f for f in _passe_simple_er(stem))
        return tuple(prefix + stem + e for e in _PS_ENDS[kind])
    c = _conjugate(inf)
    if not c:
        return None
    if inf.endswith("er"):
        return _passe_simple_er(inf[:-2])
    return tuple(inf[:-2] + e for e in _PS_ENDS["i"])          # finir -> finis, rendre -> rendis


def _passe_simple_er(stem):
    out = []
    for e in ("ai", "as", "a", "âmes", "âtes", "èrent"):
        st = stem
        if e[0] in "aâ":
            st = stem[:-1] + "ç" if stem.endswith("c") else stem + "e" if stem.endswith("g") else stem
        out.append(st + e)
    return tuple(out)


def _passe_compose(etre, pp):
    if etre:
        aux = _IRREG["être"][0]
        agree = ("(e)", "(e)", "(e)", "(e)s", "(e)(s)", "(e)s")
        return tuple(f"{aux[i]} {pp}{agree[i]}" for i in range(6))
    aux = _IRREG["avoir"][0]
    return tuple(f"{aux[i]} {pp}" for i in range(6))


_TENSES = (("present", r"pr[ée]sent(?:\s+de\s+l'indicatif)?|present(?:\s+tense)?"),
           ("futur", r"futur(?:\s+simple)?|future(?:\s+tense)?|simple\s+future"),
           ("imparfait", r"imparfait|imperfect(?:\s+tense)?"),
           ("passe", r"pass[ée]\s+compos[ée]|perfect(?:\s+tense)?|compound\s+past|present\s+perfect"),
           ("passe_simple", r"pass[ée]\s+simple|simple\s+past|past\s+historic"))


def _tense_title(key):
    return {"present": T("Présent"), "futur": T("Futur simple"), "imparfait": T("Imparfait"), "passe": T("Passé composé"),
            "passe_simple": T("Passé simple")}[key]


def _conjugation(q, low, res):
    tense_rx = "|".join(f"(?:{rx})" for _, rx in _TENSES)
    verb = r"((?:s'|se\s+)?[a-zàâçéèêëîïôûùüÿœ]+(?:er|ir|re|oir|ïr))"
    m = (re.search(rf"^(?:la\s+)?(?:conjugaison|conjuguer|conjugue)\s+(?:du\s+verbe\s+|le\s+verbe\s+|de\s+|d')?{verb}"
                   rf"(?:\s+(?:au|à\s+l'|a\s+l'|en|à|a)\s*({tense_rx}))?$", low)
         or re.search(rf"^(?:le\s+|l')?({tense_rx})\s+(?:de\s+l'indicatif\s+)?(?:du\s+verbe\s+|de\s+|d')\s*{verb}$", low)
         or re.search(rf"^(?:french\s+)?(?:conjugation\s+of|conjugate)\s+(?:the\s+(?:french\s+)?verb\s+)?{verb}"
                      rf"(?:\s+in\s+(?:the\s+)?({tense_rx}))?(?:\s+in\s+french)?$", low)
         or re.search(rf"^(?:the\s+)?({tense_rx})\s+(?:tense\s+)?of\s+(?:the\s+(?:french\s+)?verb\s+)?{verb}(?:\s+in\s+french)?$", low))
    if not m:
        return False
    g = m.groups()
    if re.match(rf"^(?:le\s+|l')?(?:{tense_rx})|^(?:the\s+)?(?:{tense_rx})", low) and not low.startswith(("conjug", "french", "la conj")):
        tense_txt, inf = g[0], g[1]
    else:
        inf, tense_txt = g[0], (g[1] if len(g) > 1 else None)
    inf = inf.strip()
    if inf.startswith(("s'", "se ")):
        raise ParseError(T("Les verbes pronominaux ne sont pas encore conjugués : demandez le verbe simple (« laver » pour « se laver »)."))
    if inf in _UNSUPPORTED:
        raise ParseError(T("« %(v)s » est un verbe irrégulier que ce module ne conjugue pas encore.", v=inf))
    c = _conjugate(inf)
    explicit = bool(re.match(r"(?:la\s+)?conjug|french|.*\bverbe?\b|.*\bin\s+french$", low))
    if not c and not explicit:
        return False                    # "the future of nature": not a request for a conjugation
    if not c:
        raise ParseError(T("« %(v)s » n'est pas un verbe reconnu (verbes en -er, -ir du 2e groupe, -dre réguliers et une "
                           "cinquantaine d'irréguliers courants).", v=inf))
    group, etre, pp, forms = c
    forms["passe"] = _passe_compose(etre, pp)
    forms["passe_simple"] = _passe_simple(inf)
    want = None
    if tense_txt:
        want = next(k for k, rx in _TENSES if re.fullmatch(rx, tense_txt.strip()))
    res.add(T("Interprétation"), _fr(inf, caption=T("verbe français") + (", " + _tense_title(want).lower() if want else "")))
    order = [want] if want else ["present", "futur", "imparfait", "passe"]
    for k in order:
        res.add(_tense_title(k) + pick(" de l'indicatif", " (indicative)") if k not in ("passe", "passe_simple") else _tense_title(k),
                [_fr(_with_pronoun(i, f)) for i, f in enumerate(forms[k])], primary=(k == order[0]))
    info = [_plain(group, caption=T("groupe")), _fr(("être" if etre else "avoir"), caption=T("auxiliaire")),
            _fr(pp, caption=T("participe passé"))]
    res.add(T("Verbe"), info)
    notes = []
    if etre:
        notes.append(_quoting(T("Avec être, le participe s'accorde avec le sujet : (e) au féminin, (s) au pluriel.")))
    if inf in _BOTH:
        notes.append(_quoting(T("Avec un complément d'objet direct, l'auxiliaire devient avoir (j'ai sorti la poubelle).")))
    if inf.endswith("ayer"):
        notes.append(_quoting(T("Les verbes en -ayer ont deux formes : je paye ou je paie, je payerai ou je paierai.")))
    if inf.endswith(("eler", "eter")) or re.search(r"é[bcdfghjklmnpqrstvwxz]+er$", inf):
        notes.append(_quoting(T("Orthographe traditionnelle ; les rectifications de 1990 admettent aussi « il étiquète » (sauf "
                            "appeler et jeter) et « je préfèrerai ».")))
    if notes:
        res.add(T("Remarques"), notes)
    return True


# ================================================================== entry point

_CUE = re.compile(r"lecture|mots|words?|read|discours|speech|speaking|frappe|typing|type|wpm|syllab|pluriel|plural|"
                  r"conjug|pr[ée]sent|futur|future|imparfait|imperfect|pass[ée]\s+compos|perfect|pass[ée]\s+simple|simple\s+past", re.I)


def _fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def handle_language(q, res):
    if not _CUE.search(q):
        return False
    q = q.strip().rstrip(" ?!.").replace("’", "'")
    low = q.lower()
    folded = _fold(low)
    for f in (_reading, _typing):
        if f(folded, res):
            return True
    for f in (_syllables, _plural, _conjugation):
        if f(q, low, res):
            return True
    return False
