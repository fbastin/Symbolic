"""Music: equal temperament (A4 = 440 Hz), note frequencies, nearest note to a frequency, MIDI numbers, intervals,
chords, scales and modes, cents, note durations from a tempo. French note names (do ré mi…, la4 = A4) and English
ones (C#4, Bb3, middle C)."""

from __future__ import annotations

import math
import re

from ..i18n import T, pick
from .common import colon, item, note

# ================================================================== note names

_LETTERS = "CDEFGAB"
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_FR_NAMES = {"do": "C", "ut": "C", "re": "D", "ré": "D", "mi": "E", "fa": "F", "sol": "G", "la": "A", "si": "B"}
_FR_OF = {"C": "do", "D": "ré", "E": "mi", "F": "fa", "G": "sol", "A": "la", "B": "si"}

_ACC_FR = r"(?:\s*(?:dièse|diese|bémol|bemol)|#|♯|♭|b(?![a-zé]))"
_ACC_EN = r"(?:#|♯|♭|b(?![a-z])|\s*sharp\b|\s*flat\b|-sharp\b|-flat\b)"
_OCT = r"(?:\s?(-?\d)(?!\d))"
# a French note: do, ré, mi… with optional accidental and octave; an English one: C, D#, Bb3 (capital letter)
_NOTE_FR = rf"(?:(do|ut|ré|re|mi|fa|sol|la|si)({_ACC_FR})?{_OCT}?)"
_NOTE_EN = rf"(?:([A-G])({_ACC_EN})?{_OCT}?)"
_NOTE = rf"(?:{_NOTE_EN}|{_NOTE_FR}|(do\s+central|middle\s+c))"

A4 = 440.0


class _Note:
    __slots__ = ("letter", "acc", "octave", "given_octave")

    def __init__(self, letter, acc=0, octave=4, given_octave=False):
        self.letter, self.acc, self.octave, self.given_octave = letter, acc, octave, given_octave

    @property
    def midi(self):
        return 12 * (self.octave + 1) + _PC[self.letter] + self.acc

    @property
    def pc(self):
        return (_PC[self.letter] + self.acc) % 12


def _acc_value(s):
    if not s:
        return 0
    s = s.strip().lower()
    return 1 if s in ("#", "♯") or "di" in s or "sharp" in s else -1


def _parse_note(text, default_octave=4):
    """'la4', 'sol#', 'si bémol 3', 'C#4', 'Bb', 'middle C', 'do central' -> _Note, or None."""
    t = text.strip()
    if re.fullmatch(r"(?:le\s+)?(?:do\s+central|middle\s+c)", t, re.I):
        return _Note("C", 0, 4, True)
    m = re.fullmatch(_NOTE_EN, t)
    if m:
        letter, acc, octv = m.group(1), _acc_value(m.group(2)), m.group(3)
    else:
        m = re.fullmatch(_NOTE_FR, t.lower())
        if not m:
            return None
        letter, acc, octv = _FR_NAMES[m.group(1)], _acc_value(m.group(2)), m.group(3)
    return _Note(letter, acc, int(octv) if octv is not None else default_octave, octv is not None)


def _name(letter, acc, octave=None, fr=None):
    """Note name in the reader's language: (LaTeX, text). French: la♯4; English: A♯4."""
    fr = pick(True, False) if fr is None else fr
    base = _FR_OF[letter] if fr else letter
    sym_t = {1: "♯", 2: "𝄪", -1: "♭", -2: "𝄫"}.get(acc, "")
    sym_l = {1: r"\sharp", 2: r"\sharp\sharp", -1: r"\flat", -2: r"\flat\flat"}.get(acc, "")
    oc = "" if octave is None else str(octave)
    return (rf"\text{{{base}}}{sym_l}{{{oc}}}" if (sym_l or oc) else rf"\text{{{base}}}"), f"{base}{sym_t}{oc}"


def _note_name(n, with_octave=True):
    return _name(n.letter, n.acc, n.octave if with_octave else None)


def _midi_names(m, with_octave=True):
    """Name(s) of a MIDI number: one white key, or the two spellings of a black key (do♯4 / ré♭4)."""
    pc, octave = m % 12, m // 12 - 1
    for letter, v in _PC.items():
        if v == pc:
            return [_name(letter, 0, octave if with_octave else None)]
    sharp = next(L for L, v in _PC.items() if v == pc - 1)
    flat = next(L for L, v in _PC.items() if v == pc + 1)
    return [_name(sharp, 1, octave if with_octave else None), _name(flat, -1, octave if with_octave else None)]


def _join_names(names):
    return r"\,/\,".join(n[0] for n in names), " / ".join(n[1] for n in names)


def _freq(m, ref=A4):
    return ref * 2 ** ((m - 69) / 12)


def _g(v, d=6):
    s = f"{v:.{d}g}"
    if "e" in s:
        mant, exp = s.split("e")
        return f"{mant} × 10^{int(exp)}"
    return s


def _ref(low):
    """A different tuning: « la4 = 432 Hz », « diapason 432 », "A4 = 415 Hz", "tuning 432"."""
    m = re.search(r"(?:la\s?4?|a\s?4?)\s*=\s*(\d+(?:\.\d+)?)\s*hz|diapason\s*(?:de\s+|à\s+|a\s+)?(\d+(?:\.\d+)?)|tuning\s*(?:of\s+|at\s+)?(\d+(?:\.\d+)?)", low)
    return float(next(g for g in m.groups() if g)) if m else A4


def _ref_note(ref):
    return note(T("Tempérament égal, diapason la4 = %(f)s Hz (notation scientifique : do4 = do central).", f=_g(ref)) if ref == A4 else
                T("Tempérament égal, diapason la4 = %(f)s Hz.", f=_g(ref)))


def _french_octave_note():
    return note(T("Dans la notation française traditionnelle, les octaves sont numérotées un cran plus bas : le la4 (440 Hz) s'y appelle la3."))


# ================================================================== frequency of a note, note of a frequency, MIDI

def _note_frequency(q, low, res):
    t = re.sub(r"\s+(?:en|in)\s+hz$|\s+\?$", "", q.strip(), flags=re.I)
    t = re.sub(r",?\s*(?:avec\s+|with\s+)?(?:la\s?4?|a\s?4?)\s*=\s*\d+(?:\.\d+)?\s*hz$|,?\s*(?:diapason|tuning)\s*(?:de\s+|à\s+|at\s+|of\s+)?\d+(?:\.\d+)?(?:\s*hz)?$", "", t, flags=re.I)
    m = (re.fullmatch(r"(?:quelle\s+est\s+la\s+)?fr[ée]quence\s+(?:de\s+la\s+note\s+|du\s+|de\s+l'|de\s+|d')(.+)", t, re.I)
         or re.fullmatch(r"(?:what\s+is\s+the\s+)?frequency\s+of\s+(?:the\s+note\s+|note\s+|an?\s+)?(.+?)(?:\s+note)?", t, re.I)
         or re.fullmatch(r"(?:la\s+note\s+|the\s+note\s+|note\s+)?(.+?)\s+(?:frequency|fr[ée]quence)", t, re.I))
    if not m:
        return False
    target = m.group(1).strip()
    target = re.sub(r"^(?:la\s+note\s+|note\s+)", "", target, flags=re.I)
    if re.fullmatch(r"(?:note\s+)?midi\s+\d+|midi\s+note\s+\d+", target, re.I):
        return False
    n = _parse_note(target)
    if n is None:
        return False
    ref = _ref(low)
    f = _freq(n.midi, ref)
    nl, nt = _note_name(n)
    en_l, en_t = _name(n.letter, n.acc, n.octave, fr=False)
    res.interpretation(rf"{nl}\ ({en_l}),\ \text{{MIDI}}\ {n.midi}" if pick(True, False) else rf"{nl},\ \text{{MIDI}}\ {n.midi}",
                       f"{nt} ({en_t}), MIDI {n.midi}" if pick(True, False) else f"{nt}, MIDI {n.midi}")
    res.add(T("Formule"), item(latex=rf"f = {_g(ref)} \times 2^{{(m - 69)/12}}", text=f"f = {_g(ref)} × 2^((m − 69)/12)",
                               caption=T("m : numéro MIDI de la note (la4 = 69)")))
    res.add(T("Fréquence"), item(latex=rf"f = {_g(ref)} \times 2^{{({n.midi} - 69)/12}} " + ("= " if abs(f - round(f, 2)) < 1e-9 else r"\approx ") + rf"{f:.2f}\ \mathrm{{Hz}}",
                                 text=f"f {'=' if abs(f - round(f, 2)) < 1e-9 else '≈'} {f:.2f} Hz"), primary=True)
    lam = 343 / f
    res.add(T("Autres valeurs"), [item(latex=rf"T = 1/f \approx {_g(1000 / f, 5)}\ \mathrm{{ms}}", text=f"T ≈ {_g(1000 / f, 5)} ms", caption=T("période")),
                                  item(latex=rf"\lambda = v/f \approx {_g(lam, 4)}\ \mathrm{{m}}", text=f"λ ≈ {_g(lam, 4)} m",
                                       caption=T("longueur d'onde dans l'air à 20 °C (v = 343 m/s)")),
                                  item(latex=rf"{_join_names(_midi_names(n.midi - 1))[0]} : {_freq(n.midi - 1, ref):.2f}\ \mathrm{{Hz}},\quad "
                                             rf"{_join_names(_midi_names(n.midi + 1))[0]} : {_freq(n.midi + 1, ref):.2f}\ \mathrm{{Hz}}" if pick(True, False) else
                                             rf"{_join_names(_midi_names(n.midi - 1))[0]}\colon {_freq(n.midi - 1, ref):.2f}\ \mathrm{{Hz}},\quad "
                                             rf"{_join_names(_midi_names(n.midi + 1))[0]}\colon {_freq(n.midi + 1, ref):.2f}\ \mathrm{{Hz}}",
                                       text=f"{_join_names(_midi_names(n.midi - 1))[1]}{colon()}{_freq(n.midi - 1, ref):.2f} Hz, "
                                            f"{_join_names(_midi_names(n.midi + 1))[1]}{colon()}{_freq(n.midi + 1, ref):.2f} Hz",
                                       caption=T("demi-tons voisins (rapport 2^(1/12) ≈ 1.05946)"))])
    notes = [_ref_note(ref)]
    if pick(True, False) and (n.given_octave or "central" in target.lower()):
        notes.append(_french_octave_note())
    res.add(T("Remarques"), notes)
    return True


def _nearest_note(q, low, res):
    m = (re.fullmatch(r"(?:quelle\s+est\s+la\s+|quelle\s+)?note\s+(?:de\s+fr[ée]quence|(?:la\s+plus\s+)?proche\s+de|(?:qui\s+)?correspond(?:ant)?\s+à|à|a|pour)\s+"
                      r"(\d+(?:\.\d+)?)\s*hz(?:\s*\?)?(.*)", low)
         or re.fullmatch(r"(?:which|what)\s+note\s+(?:is|has(?:\s+a)?\s+frequency(?:\s+of)?|corresponds\s+to)\s+(\d+(?:\.\d+)?)\s*hz(.*)", low)
         or re.fullmatch(r"(?:the\s+)?(?:nearest\s+|closest\s+)?note\s+(?:with\s+(?:a\s+)?frequency(?:\s+of)?|for|at|of|nearest\s+to|closest\s+to)\s+(\d+(?:\.\d+)?)\s*hz(.*)", low)
         or re.fullmatch(r"(\d+(?:\.\d+)?)\s*hz\s+(?:en\s+note|to\s+note|quelle\s+note|which\s+note|as\s+a\s+note|note)(.*)", low))
    if not m:
        return False
    f = float(m.group(1))
    if not 1 <= f <= 40000:
        return False
    ref = _ref(low)
    x = 69 + 12 * math.log2(f / ref)
    k = round(x)
    cents = (x - k) * 100
    fk = _freq(k, ref)
    names = _midi_names(k)
    nl, nt = _join_names(names)
    res.interpretation(rf"f = {_g(f)}\ \mathrm{{Hz}}", f"f = {_g(f)} Hz")
    res.add(T("Formule"), item(latex=rf"m = 69 + 12 \log_2\!\left(\frac{{f}}{{{_g(ref)}}}\right) = 69 + 12 \log_2\!\left(\frac{{{_g(f)}}}{{{_g(ref)}}}\right) \approx {x:.4f}",
                               text=f"m = 69 + 12 log₂(f/{_g(ref)}) ≈ {x:.4f}"))
    sign = "+" if cents >= 0 else "−"
    res.add(T("Note la plus proche"), [item(latex=rf"{nl}\quad (\text{{MIDI}}\ {k},\ {fk:.2f}\ \mathrm{{Hz}})", text=f"{nt} (MIDI {k}, {fk:.2f} Hz)")], primary=True)
    res.add(T("Écart à la note"), [item(latex=rf"1200 \log_2\!\left(\frac{{{_g(f)}}}{{{fk:.2f}}}\right) \approx {sign}{abs(cents):.2f}\ \text{{cents}}" if abs(cents) >= 0.005 else r"0\ \text{cents}",
                              text=f"{sign}{abs(cents):.2f} cents" if abs(cents) >= 0.005 else "0 cents",
                              caption=T("trop haut") if cents > 0.005 else T("trop bas") if cents < -0.005 else T("note juste")),
                         note(T("Un cent vaut un centième de demi-ton tempéré ; l'oreille distingue environ 5 à 10 cents.")) ])
    res.add(T("Remarques"), [_ref_note(ref)])
    return True


def _midi(q, low, res):
    m = (re.fullmatch(r"(?:(?:la\s+)?fr[ée]quence\s+(?:de\s+la\s+|du\s+|de\s+)?)?(?:note\s+)?midi\s+(?:n°\s*|numéro\s+)?(\d{1,3})(?:\s+en\s+(?:fr[ée]quence|hz|note))?", low)
         or re.fullmatch(r"(?:(?:the\s+)?frequency\s+of\s+)?(?:the\s+)?(?:midi\s+note|note\s+midi|midi)\s+(?:number\s+|no\.?\s*)?(\d{1,3})(?:\s+(?:frequency|to\s+(?:frequency|hz|note)|in\s+hz))?", low))
    if not m:
        return False
    k = int(m.group(1))
    if k > 127:
        return False
    ref = _ref(low)
    f = _freq(k, ref)
    nl, nt = _join_names(_midi_names(k))
    res.interpretation(rf"\text{{MIDI}}\ {k}", f"MIDI {k}")
    res.add(T("Formule"), item(latex=rf"f = {_g(ref)} \times 2^{{({k} - 69)/12}}", text=f"f = {_g(ref)} × 2^(({k} − 69)/12)"))
    res.add(T("Fréquence"), item(latex=rf"f \approx {f:.2f}\ \mathrm{{Hz}}" if abs(f - round(f, 2)) > 1e-9 else rf"f = {f:.2f}\ \mathrm{{Hz}}",
                                 text=f"f {'≈' if abs(f - round(f, 2)) > 1e-9 else '='} {f:.2f} Hz"), primary=True)
    res.add(T("Note"), item(latex=nl, text=nt, caption=T("octave %(o)s, notation scientifique (do4 = MIDI 60)", o=k // 12 - 1)))
    res.add(T("Remarques"), [_ref_note(ref)])
    return True


# ================================================================== intervals

_IV_FR = {1: "unisson", 2: "seconde", 3: "tierce", 4: "quarte", 5: "quinte", 6: "sixte", 7: "septième", 8: "octave", 9: "neuvième",
          10: "dixième", 11: "onzième", 12: "douzième", 13: "treizième", 14: "quatorzième", 15: "quinzième"}
_IV_EN = {1: "unison", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "octave", 9: "ninth",
          10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth", 14: "fourteenth", 15: "fifteenth"}
_MAJOR_REF = {1: 0, 2: 2, 3: 4, 4: 5, 5: 7, 6: 9, 7: 11}
_PERFECT = {1, 4, 5}
_JUST = {(1, 0): (1, 1), (2, -1): (16, 15), (2, 0): (9, 8), (3, -1): (6, 5), (3, 0): (5, 4), (4, 0): (4, 3), (4, 1): (45, 32),
         (5, -1): (64, 45), (5, 0): (3, 2), (6, -1): (8, 5), (6, 0): (5, 3), (7, -1): (9, 5), (7, 0): (15, 8)}


def _interval(n_steps, semis):
    """Generic number (letters spanned + 1) and semitones -> (French name, English name, just ratio or None)."""
    number = n_steps + 1
    simple = (number - 1) % 7 + 1
    octaves = (number - 1) // 7
    s = semis - 12 * octaves
    diff = s - _MAJOR_REF[simple]
    if simple in _PERFECT:
        q_fr = {0: "juste", -1: "diminuée", 1: "augmentée", -2: "doublement diminuée", 2: "doublement augmentée"}.get(diff)
        q_en = {0: "perfect", -1: "diminished", 1: "augmented", -2: "doubly diminished", 2: "doubly augmented"}.get(diff)
        key = (simple, 0 if diff == 0 else diff)
    else:
        q_fr = {0: "majeure", -1: "mineure", -2: "diminuée", 1: "augmentée"}.get(diff)
        q_en = {0: "major", -1: "minor", -2: "diminished", 1: "augmented"}.get(diff)
        key = (simple, 0 if diff == 0 else diff if diff == -1 else 9)
    if q_fr is None:
        return None
    if number == 1 and diff == 0:
        fr, en = "unisson", "unison"
    elif number == 8 and diff == 0:
        fr, en = "octave juste", "perfect octave"
    elif number <= 15:
        fr, en = f"{_IV_FR[number]} {q_fr}", f"{q_en} {_IV_EN[number]}"
    else:
        fr = f"{_IV_FR[simple]} {q_fr} + {octaves} octaves"
        en = f"{q_en} {_IV_EN[simple]} + {octaves} octaves"
    just = _JUST.get(key) if simple != 8 else (2, 1)
    if just and octaves:
        just = (just[0] * 2 ** octaves, just[1])
    if number == 8 and diff == 0:
        just = (2, 1)
    return fr, en, just


def _interval_between(q, low, res):
    m = (re.fullmatch(rf"(?:l')?intervalle\s+(?:musical\s+)?(?:entre|de)\s+(?:le\s+|un\s+)?{_NOTE}\s+(?:et|à|a)\s+(?:le\s+|un\s+)?{_NOTE}", q.strip(), re.I)
         or re.fullmatch(rf"(?:the\s+)?(?:musical\s+)?interval\s+(?:between|from)\s+{_NOTE}\s+(?:and|to)\s+{_NOTE}", q.strip(), re.I))
    if not m:
        return False
    parts = re.match(rf"^.*?(?:entre|de|between|from)\s+(?:le\s+|un\s+)?(.+?)\s+(?:et|à|a|and|to)\s+(?:le\s+|un\s+)?(.+)$", q.strip(), re.I)
    a, b = _parse_note(parts.group(1)), _parse_note(parts.group(2))
    if a is None or b is None:
        return False
    descending = False
    if not (a.given_octave and b.given_octave):
        b.octave = a.octave
        if b.midi < a.midi or (b.midi == a.midi and _LETTERS.index(b.letter) < _LETTERS.index(a.letter)):
            b.octave += 1
    if b.midi < a.midi:
        a, b, descending = b, a, True
    steps = (b.octave * 7 + _LETTERS.index(b.letter)) - (a.octave * 7 + _LETTERS.index(a.letter))
    semis = b.midi - a.midi
    if steps < 0:
        return False
    iv = _interval(steps, semis)
    al, at = _note_name(a, a.given_octave)
    bl, bt = _note_name(b, b.given_octave)
    res.interpretation(rf"{al} \to {bl}" if not descending else rf"{bl} \to {al}", f"{at} → {bt}" if not descending else f"{bt} → {at}")
    name = (iv[0] if pick(True, False) else iv[1]) if iv else T("intervalle non usuel")
    res.add(T("Intervalle"), [item(latex=rf"\text{{{name}}}", text=name, caption=T("descendant") if descending else None),
                              item(latex=rf"{semis}\ \text{{{T('demi-tons')}}}", text=f"{semis} {T('demi-tons')}")], primary=True)
    et = 2 ** (semis / 12)
    rows = [item(latex=rf"2^{{{semis}/12}} \approx {et:.5f}", text=f"2^({semis}/12) ≈ {et:.5f}", caption=T("rapport de fréquences, tempérament égal"))]
    if iv and iv[2]:
        p, r = iv[2]
        dc = 1200 * math.log2(et / (p / r))
        rows.append(item(latex=rf"\frac{{{p}}}{{{r}}} \approx {p / r:.5f}", text=f"{p}/{r} ≈ {p / r:.5f}", caption=T("rapport juste (intonation naturelle)")))
        jc = 1200 * math.log2(p / r)
        sg = "+" if dc >= 0 else "−"
        rows.append(item(latex=rf"{semis * 100} - {jc:.2f} \approx {sg}{abs(dc):.2f}\ \text{{cents}}",
                         text=f"{semis * 100} − {jc:.2f} ≈ {sg}{abs(dc):.2f} cents",
                         caption=T("écart entre tempérament égal et intervalle juste")))
    res.add(T("Rapports"), rows)
    if not (a.given_octave and b.given_octave):
        res.add(T("Hypothèse"), note(T("Intervalle ascendant dans la même octave ; précisez les octaves (do4, sol5) pour un intervalle composé.")))
    return True


# ================================================================== chords and scales

def _spell(root, steps):
    """Notes from (letter offset, semitone offset) pairs, spelled with consecutive letters."""
    out = []
    i0 = _LETTERS.index(root.letter)
    pc0 = _PC[root.letter] + root.acc
    for dl, ds in steps:
        letter = _LETTERS[(i0 + dl) % 7]
        acc = (pc0 + ds - _PC[letter]) % 12
        acc = acc - 12 if acc > 6 else acc
        out.append((letter, acc))
    return out


_CHORDS = [  # (regex FR, regex EN suffix, FR name, EN name, steps)
    (r"maj(?:eur)?\s*7|7\s*maj(?:eur)?|(?:avec\s+)?septi[eè]me\s+majeure|majeur\s+7", r"maj(?:or)?\s*7|m7\+|Δ7?|major\s+seventh", "septième majeure", "major seventh",
     [(0, 0), (2, 4), (4, 7), (6, 11)]),
    (r"(?:m|mineur)\s*7\s*(?:b|♭)\s*5|demi[- ]diminu[ée]", r"m7\s*(?:b|♭)\s*5|half[- ]diminished|ø7?", "demi-diminué", "half-diminished",
     [(0, 0), (2, 3), (4, 6), (6, 10)]),
    (r"(?:m|mineur)\s*7|mineur\s+(?:avec\s+)?septi[eè]me", r"m7|min7|minor\s+seventh|minor\s*7", "mineur septième", "minor seventh",
     [(0, 0), (2, 3), (4, 7), (6, 10)]),
    (r"dim(?:inu[ée])?\s*7|septi[eè]me\s+diminu[ée]e", r"dim\s*7|°7|diminished\s+seventh", "septième diminuée", "diminished seventh",
     [(0, 0), (2, 3), (4, 6), (6, 9)]),
    (r"7|septi[eè]me(?:\s+de\s+dominante)?|de\s+septi[eè]me(?:\s+de\s+dominante)?", r"7|dominant\s+seventh|dom7|seventh", "septième de dominante", "dominant seventh",
     [(0, 0), (2, 4), (4, 7), (6, 10)]),
    (r"dim(?:inu[ée])?", r"dim|°|diminished", "diminué", "diminished", [(0, 0), (2, 3), (4, 6)]),
    (r"aug(?:ment[ée])?|\+", r"aug|\+|augmented", "augmenté", "augmented", [(0, 0), (2, 4), (4, 8)]),
    (r"sus\s*2", r"sus\s*2", "suspendu 2", "suspended second", [(0, 0), (1, 2), (4, 7)]),
    (r"sus\s*4?", r"sus\s*4?", "suspendu 4", "suspended fourth", [(0, 0), (3, 5), (4, 7)]),
    (r"mineur|min|m", r"m|min|minor", "mineur", "minor", [(0, 0), (2, 3), (4, 7)]),
    (r"majeur|maj|", r"maj|major|M|", "majeur", "major", [(0, 0), (2, 4), (4, 7)]),
]


def _chord(q, low, res):
    t = q.strip()
    m = (re.fullmatch(r"(?:(?:les\s+)?notes\s+(?:de\s+l'|d'un\s+|de\s+)|composition\s+de\s+l')?accord\s+(?:de\s+|d')?(.+)", t, re.I)
         or re.fullmatch(r"(?:(?:the\s+)?notes\s+(?:in|of)\s+(?:an?\s+|the\s+)?)?(.+?)\s+chord", t, re.I)
         or re.fullmatch(r"(?:the\s+)?chord\s+(?:of\s+)?(.+)", t, re.I))
    if not m:
        return False
    spec = m.group(1).strip()
    if re.match(r"[a-g](?:#|b|♯|♭)?\s+(?:major|minor|dim|aug|dominant|half|sus|seventh)", spec):
        spec = spec[0].upper() + spec[1:]
    found = None
    for fr_re, en_re, fr_name, en_name, steps in _CHORDS:
        mm = re.fullmatch(rf"({_NOTE_EN})\s*(?:{en_re})", spec) or re.fullmatch(rf"({_NOTE_FR})\s*(?:{fr_re})", spec, re.I)
        if mm:
            root = _parse_note(mm.group(1))
            if root is not None:
                found = (root, fr_name, en_name, steps)
                break
    if not found:
        return False
    root, fr_name, en_name, steps = found
    notes = _spell(root, steps)
    rl, rt = _name(root.letter, root.acc)
    kind = pick(fr_name, en_name)
    res.interpretation(rf"\text{{accord de}}\ {rl}\ \text{{{kind}}}" if pick(True, False) else rf"{rl}\ \text{{{kind} chord}}",
                       f"accord de {rt} {kind}" if pick(True, False) else f"{rt} {kind} chord")
    names = [_name(L, a) for L, a in notes]
    res.add(T("Notes"), item(latex=r",\ ".join(n[0] for n in names), text=", ".join(n[1] for n in names)), primary=True)
    if pick(True, False):
        en = [_name(L, a, fr=False) for L, a in notes]
        res.add(T("Notation anglaise"), item(latex=r",\ ".join(n[0] for n in en), text=", ".join(n[1] for n in en)))
    iv_rows = []
    for (dl, ds), (L, a) in zip(steps[1:], notes[1:]):
        iv = _interval(dl, ds)
        iv_rows.append(f"{_name(L, a)[1]}{colon()}{pick(iv[0], iv[1]) if iv else ''} ({ds} {T('demi-tons')})")
    res.add(T("Intervalles depuis la fondamentale"), [note(r) for r in iv_rows])
    base = root.midi if root.midi >= 60 else root.midi + 12
    freqs = [_freq(base + ds) for _, ds in steps]
    res.add(T("Fréquences"), item(latex=r",\ ".join(rf"{f:.2f}" for f in freqs) + r"\ \mathrm{Hz}", text=", ".join(f"{f:.2f}" for f in freqs) + " Hz",
                                  caption=T("à partir de la fondamentale à l'octave 4, la4 = 440 Hz")))
    if fr_name in ("majeur", "mineur"):
        res.add(T("Remarque"), note(T("Accord majeur juste : rapports 4 : 5 : 6 ; accord mineur juste : 10 : 12 : 15.")))
    return True


_SCALES = [  # (regex FR, regex EN, FR name, EN name, semitone offsets, degrees used of the 7 letters)
    (r"pentatonique\s+majeure?|majeure?\s+pentatonique", r"major\s+pentatonic|pentatonic\s+major", "pentatonique majeure", "major pentatonic",
     [0, 2, 4, 7, 9], [0, 1, 2, 4, 5]),
    (r"pentatonique\s+mineure?|mineure?\s+pentatonique|pentatonique", r"minor\s+pentatonic|pentatonic\s+minor|pentatonic", "pentatonique mineure", "minor pentatonic",
     [0, 3, 5, 7, 10], [0, 2, 3, 4, 6]),
    (r"mineure?\s+harmonique", r"harmonic\s+minor", "mineure harmonique", "harmonic minor", [0, 2, 3, 5, 7, 8, 11], None),
    (r"mineure?\s+m[ée]lodique", r"melodic\s+minor", "mineure mélodique (ascendante)", "melodic minor (ascending)", [0, 2, 3, 5, 7, 9, 11], None),
    (r"mode\s+dorien|dorien", r"dorian(?:\s+mode)?", "mode dorien", "Dorian mode", [0, 2, 3, 5, 7, 9, 10], None),
    (r"mode\s+phrygien|phrygien", r"phrygian(?:\s+mode)?", "mode phrygien", "Phrygian mode", [0, 1, 3, 5, 7, 8, 10], None),
    (r"mode\s+lydien|lydien", r"lydian(?:\s+mode)?", "mode lydien", "Lydian mode", [0, 2, 4, 6, 7, 9, 11], None),
    (r"mode\s+mixolydien|mixolydien", r"mixolydian(?:\s+mode)?", "mode mixolydien", "Mixolydian mode", [0, 2, 4, 5, 7, 9, 10], None),
    (r"mode\s+locrien|locrien", r"locrian(?:\s+mode)?", "mode locrien", "Locrian mode", [0, 1, 3, 5, 6, 8, 10], None),
    (r"mode\s+[ée]olien|[ée]olien", r"aeolian(?:\s+mode)?", "mode éolien", "Aeolian mode", [0, 2, 3, 5, 7, 8, 10], None),
    (r"mode\s+ionien|ionien", r"ionian(?:\s+mode)?", "mode ionien", "Ionian mode", [0, 2, 4, 5, 7, 9, 11], None),
    (r"mineure?(?:\s+naturelle?)?", r"(?:natural\s+)?minor", "mineure naturelle", "natural minor", [0, 2, 3, 5, 7, 8, 10], None),
    (r"majeure?", r"major", "majeure", "major", [0, 2, 4, 5, 7, 9, 11], None),
]


def _scale_notes(root, offsets, degrees):
    degrees = degrees or list(range(len(offsets)))
    return _spell(root, list(zip(degrees, offsets)))


def _signature(notes):
    sharps = [(L, a) for L, a in notes if a > 0]
    flats = [(L, a) for L, a in notes if a < 0]
    return sharps, flats


def _scale(q, low, res):
    t = q.strip()
    m = (re.fullmatch(r"(?:(?:les\s+)?notes\s+de\s+la\s+)?gamme\s+(?:de\s+|d')?(.+)", t, re.I)
         or re.fullmatch(r"(?:(?:the\s+)?notes\s+(?:in|of)\s+(?:the\s+|an?\s+)?)?(.+?)\s+scale", t, re.I)
         or re.fullmatch(r"(?:the\s+)?scale\s+of\s+(.+)", t, re.I))
    mode_first = re.fullmatch(r"(?:le\s+)?(mode\s+\w+|gamme\s+(?:pentatonique\s+\w+|pentatonique))\s+(?:de\s+|d')(.+)", t, re.I)
    if not m and not mode_first:
        return False
    if mode_first:
        spec = mode_first.group(2).strip() + " " + re.sub(r"^gamme\s+", "", mode_first.group(1), flags=re.I)
    else:
        spec = m.group(1).strip()
        mp = re.fullmatch(r"(pentatonique\s+\w+|pentatonique)\s+(?:de\s+|d')(.+)", spec, re.I)
        if mp:
            spec = mp.group(2) + " " + mp.group(1)
    found = None
    for fr_re, en_re, fr_name, en_name, offsets, degrees in _SCALES:
        mm = re.fullmatch(rf"({_NOTE_FR})\s+(?:{fr_re})", spec, re.I) or re.fullmatch(rf"({_NOTE_EN})\s+(?:{en_re})", spec, re.I)
        if mm:
            root = _parse_note(mm.group(1))
            if root is not None:
                found = (root, fr_name, en_name, offsets, degrees)
                break
    if not found:
        return False
    root, fr_name, en_name, offsets, degrees = found
    notes = _scale_notes(root, offsets, degrees)
    rl, rt = _name(root.letter, root.acc)
    kind = pick(fr_name, en_name)
    fr_lead = fr_name if fr_name.startswith("mode") else f"gamme {fr_name}"
    res.interpretation(rf"\text{{{fr_lead} de}}\ {rl}" if pick(True, False) else rf"{rl}\ \text{{{kind}}}" + ("" if "mode" in kind else r"\ \text{scale}"),
                       f"{fr_lead} de {rt}" if pick(True, False) else f"{rt} {kind}" + ("" if "mode" in kind else " scale"))
    names = [_name(L, a) for L, a in notes] + [_name(root.letter, root.acc)]
    res.add(T("Notes"), item(latex=r",\ ".join(n[0] for n in names), text=", ".join(n[1] for n in names)), primary=True)
    if pick(True, False):
        en = [_name(L, a, fr=False) for L, a in notes] + [_name(root.letter, root.acc, fr=False)]
        res.add(T("Notation anglaise"), item(latex=r",\ ".join(n[0] for n in en), text=", ".join(n[1] for n in en)))
    full = offsets + [12]
    gaps = [full[i + 1] - full[i] for i in range(len(offsets))]
    word = {1: pick("½", "H"), 2: pick("1", "W"), 3: pick("1½", "W+H")}
    res.add(T("Structure"), item(latex=r"\text{" + " – ".join(word[g] for g in gaps) + "}", text=" – ".join(word[g] for g in gaps),
                                 caption=T("en tons (1) et demi-tons (½)") if pick(True, False) else "whole (W) and half (H) steps"))
    if fr_name in ("majeure", "mineure naturelle"):
        sharps, flats = _signature(notes)
        if sharps and flats:
            sig = None
        elif sharps:
            sig = (T("%(n)s dièse", n=1) if len(sharps) == 1 else T("%(n)s dièses", n=len(sharps))) + f" ({', '.join(_name(L, a)[1] for L, a in sharps)})"
        elif flats:
            sig = (T("%(n)s bémol", n=1) if len(flats) == 1 else T("%(n)s bémols", n=len(flats))) + f" ({', '.join(_name(L, a)[1] for L, a in flats)})"
        else:
            sig = T("aucune altération")
        rows = []
        if sig:
            rows.append(note(T("Armure") + colon() + sig))
        if fr_name == "majeure":
            rel = _spell(root, [(5, 9)])[0]
            rows.append(note(T("Tonalité relative") + colon() + f"{_name(*rel)[1]} {pick('mineur', 'minor')}"))
        else:
            rel = _spell(root, [(2, 3)])[0]
            rows.append(note(T("Tonalité relative") + colon() + f"{_name(*rel)[1]} {pick('majeur', 'major')}"))
            harm = _scale_notes(root, [0, 2, 3, 5, 7, 8, 11], None)
            mel = _scale_notes(root, [0, 2, 3, 5, 7, 9, 11], None)
            rows.append(note(T("Mineure harmonique") + colon() + ", ".join(_name(L, a)[1] for L, a in harm)))
            rows.append(note(T("Mineure mélodique ascendante") + colon() + ", ".join(_name(L, a)[1] for L, a in mel)))
        res.add(T("Tonalité"), rows)
    return True


# ================================================================== cents and durations

def _cents(q, low, res):
    m = (re.fullmatch(r"(?:(?:le\s+)?nombre\s+de\s+cents|(?:l')?[ée]cart\s+en\s+cents|(?:l')?intervalle\s+en\s+cents|cents)\s+(?:entre|de)\s+"
                      r"(\d+(?:\.\d+)?)\s*(?:hz)?\s+(?:et|à)\s+(\d+(?:\.\d+)?)\s*(?:hz)?", low)
         or re.fullmatch(r"(?:(?:the\s+)?(?:number\s+of\s+)?cents|(?:the\s+)?interval\s+in\s+cents)\s+(?:between|from)\s+(\d+(?:\.\d+)?)\s*(?:hz)?\s+(?:and|to)\s+(\d+(?:\.\d+)?)\s*(?:hz)?", low))
    ratio = None
    if m:
        f1, f2 = float(m.group(1)), float(m.group(2))
        if f1 <= 0 or f2 <= 0:
            return False
        ratio = f2 / f1
        lhs_l, lhs_t = rf"\frac{{{_g(f2)}}}{{{_g(f1)}}}", f"{_g(f2)}/{_g(f1)}"
        interp_l, interp_t = rf"{_g(f1)}\ \mathrm{{Hz}} \to {_g(f2)}\ \mathrm{{Hz}}", f"{_g(f1)} Hz → {_g(f2)} Hz"
    else:
        m = (re.fullmatch(r"(?:(?:le\s+)?rapport\s+)?(\d+)\s*/\s*(\d+)\s+en\s+cents", low)
             or re.fullmatch(r"(?:(?:the\s+)?ratio\s+)?(\d+)\s*/\s*(\d+)\s+(?:in|to)\s+cents", low)
             or re.fullmatch(r"cents\s+(?:d'un|du|of\s+(?:a|the))\s+(?:rapport|ratio)\s+(?:de\s+|of\s+)?(\d+)\s*/\s*(\d+)", low))
        if not m or int(m.group(2)) == 0 or int(m.group(1)) == 0:
            return False
        p, r = int(m.group(1)), int(m.group(2))
        ratio = p / r
        lhs_l, lhs_t = rf"\frac{{{p}}}{{{r}}}", f"{p}/{r}"
        interp_l, interp_t = rf"\text{{{T('rapport')}}}\ {p}/{r}", f"{T('rapport')} {p}/{r}"
    c = 1200 * math.log2(ratio)
    res.interpretation(interp_l, interp_t)
    res.add(T("Formule"), item(latex=r"c = 1200 \log_2\!\left(\frac{f_2}{f_1}\right)", text="c = 1200 log₂(f₂/f₁)"))
    res.add(T("Écart en cents"), item(latex=rf"1200 \log_2\!\left({lhs_l}\right) \approx {c:.2f}\ \text{{cents}}", text=f"1200 log₂({lhs_t}) ≈ {c:.2f} cents"), primary=True)
    semis = c / 100
    k = round(abs(semis))
    rows = [item(latex=rf"\approx {semis:.4f}\ \text{{{T('demi-tons')}}}", text=f"≈ {semis:.4f} {T('demi-tons')}", caption=T("un demi-ton tempéré = 100 cents"))]
    if k <= 24 and abs(abs(semis) - k) < 0.3:
        oct_, rem = divmod(k, 12)
        rows.append(note((T("Proche de %(k)s demi-ton", k=k) if k == 1 else T("Proche de %(k)s demi-tons", k=k)) + (f" ({pick(['unisson', 'seconde mineure', 'seconde majeure', 'tierce mineure', 'tierce majeure', 'quarte juste', 'triton', 'quinte juste', 'sixte mineure', 'sixte majeure', 'septième mineure', 'septième majeure'][rem], ['unison', 'minor second', 'major second', 'minor third', 'major third', 'perfect fourth', 'tritone', 'perfect fifth', 'minor sixth', 'major sixth', 'minor seventh', 'major seventh'][rem])}"
                                                                 + (f" + {oct_} octave{'s' if oct_ > 1 else ''}" if oct_ else "") + ")" if rem or not oct_ else f" ({oct_} octave{'s' if oct_ > 1 else ''})")))
    res.add(T("Autres valeurs"), rows)
    return True


_VALUES = [  # (FR regex, EN regex, beats in quarter notes, FR name, EN name)
    (r"rondes?", r"whole(?:\s+notes?)?|semibreves?", 4, "ronde", "whole note"),
    (r"blanches?", r"half(?:\s+notes?)?|minims?", 2, "blanche", "half note"),
    (r"noires?", r"quarter(?:\s+notes?)?|crotchets?|beats?", 1, "noire", "quarter note"),
    (r"triples?[- ]croches?", r"thirty-?second(?:\s+notes?)?|demisemiquavers?", 0.125, "triple croche", "thirty-second note"),
    (r"doubles?[- ]croches?", r"sixteenth(?:\s+notes?)?|semiquavers?", 0.25, "double croche", "sixteenth note"),
    (r"croches?", r"eighth(?:\s+notes?)?|quavers?", 0.5, "croche", "eighth note"),
]


def _duration(q, low, res):
    m = (re.fullmatch(r"(?:la\s+)?dur[ée]e\s+(?:d'une\s+|de\s+la\s+|d'un\s+temps|du\s+temps|des\s+)?(.*?)\s*(?:à|a|pour\s+un\s+tempo\s+de|au\s+tempo\s+de|pour)\s+(\d+(?:\.\d+)?)\s*(?:bpm|battements?\s+par\s+minute|pulsations?\s+par\s+minute)(?:\s+en\s+(ms|s|millisecondes?|secondes?))?", low)
         or re.fullmatch(r"(?:(?:the\s+)?(?:duration|length)\s+of\s+(?:an?\s+|one\s+)?)?(.*?)\s*(?:at|for)\s+(\d+(?:\.\d+)?)\s*(?:bpm|beats\s+per\s+minute)(?:\s+in\s+(ms|s|milliseconds?|seconds?))?", low)
         or re.fullmatch(r"()(\d+(?:\.\d+)?)\s*bpm\s+(?:en|in|to)\s+(ms|s|millisecondes?|secondes?|milliseconds?|seconds?)", low))
    if not m:
        return False
    what, bpm = m.group(1).strip(), float(m.group(2))
    if not 1 <= bpm <= 1000:
        return False
    dotted = bool(re.search(r"point[ée]e?s?|dotted", what))
    triplet = bool(re.search(r"triolet|triplet", what))
    core = re.sub(r"\s*(?:point[ée]e?s?|dotted|de\s+triolets?|en\s+triolets?|triolets?|triplets?|notes?\s*$)\s*", " ", what).strip()
    core = re.sub(r"^(?:an?\s+|one\s+|the\s+)", "", core)
    beats, fr_name, en_name = 1, "temps (noire)", "beat (quarter note)"
    if core and core not in ("temps", "un temps", "beat", "a beat", "battement", "pulsation"):
        for fr_re, en_re, b, fn, en in _VALUES:
            if re.fullmatch(rf"(?:{fr_re}|{en_re})", core):
                beats, fr_name, en_name = b, fn, en
                break
        else:
            return False
    factor = (1.5 if dotted else 1) * (2 / 3 if triplet else 1)
    sec = 60 / bpm * beats * factor
    label = pick(fr_name, en_name) + (pick(" pointée", " (dotted)") if dotted else "") + (pick(" de triolet", " (triplet)") if triplet else "")
    res.interpretation(rf"\text{{{label}}},\ {_g(bpm)}\ \text{{bpm}}", f"{label}, {_g(bpm)} bpm")
    res.add(T("Formule"), item(latex=rf"t = \frac{{60}}{{\text{{bpm}}}} \times {_g(beats * factor, 4)}", text=f"t = 60 / bpm × {_g(beats * factor, 4)}",
                               caption=T("durée en noires : ronde 4, blanche 2, noire 1, croche ½ ; pointée × 1.5 ; triolet × 2/3")))
    res.add(T("Durée"), [item(latex=rf"\frac{{60}}{{{_g(bpm)}}} \times {_g(beats * factor, 4)} " + ("= " if abs(sec * 1000 - round(sec * 1000, 3)) < 1e-9 else r"\approx ") + rf"{_g(sec * 1000, 6)}\ \mathrm{{ms}}",
                              text=f"{_g(sec * 1000, 6)} ms"),
                         item(latex=rf"{_g(sec, 6)}\ \mathrm{{s}}", text=f"{_g(sec, 6)} s")], primary=True)
    rows = [(pick(fn, en), 60 / bpm * b) for _, _, b, fn, en in (_VALUES[0], _VALUES[1], _VALUES[2], _VALUES[5], _VALUES[4], _VALUES[3])]
    tbl = item(latex=r"\begin{array}{l|r}" + r"\text{" + T("valeur") + r"} & \mathrm{ms} \\ \hline " + r" \\ ".join(rf"\text{{{n}}} & {_g(s * 1000, 6)}" for n, s in rows) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{n}{colon()}{_g(s * 1000, 6)} ms" for n, s in rows))
    res.add(T("Toutes les valeurs à ce tempo"), tbl)
    res.add(T("Remarque"), note(T("Le tempo compte des noires (mesures en 4/4, 3/4…) ; en 6/8, la pulsation est souvent la noire pointée.")))
    return True


# ================================================================== delay times, transposition, circle of fifths

def _ms(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _delays(q, low, res):
    """« délai d'écho à 120 bpm », "tempo 90 bpm quarter note delay ms": a table of note values (plain, dotted, triplet)."""
    if not re.search(r"\bdelay|d[ée]lai|[ée]cho|\breverb|pre-?delay", low):
        return False
    mb = re.search(r"(\d+(?:\.\d+)?)\s*(?:bpm|battements?\s+par\s+minute|beats\s+per\s+minute)", low)
    if not mb:
        return False
    bpm = float(mb.group(1))
    if not 1 <= bpm <= 1000:
        return False
    rest = low[:mb.start()] + " " + low[mb.end():]
    dotted = bool(re.search(r"point[ée]e?s?|dotted", rest))
    triplet = bool(re.search(r"triolets?|triplets?", rest))
    chosen = None
    for fr_re, en_re, b, fn, en in sorted(_VALUES, key=lambda v: -len(v[0])):
        if re.search(rf"\b(?:{fr_re})\b|\b(?:{en_re})\b", rest):
            chosen = (b, fn, en)
            break
    if chosen is None:
        chosen = (1, "noire", "quarter note")
    b, fn, en = chosen
    factor = (1.5 if dotted else 1) * (2 / 3 if triplet else 1)
    ms = 60000 / bpm * b * factor
    label = pick(fn, en) + (pick(" pointée", " (dotted)") if dotted else "") + (pick(" de triolet", " (triplet)") if triplet else "")
    res.interpretation(rf"\text{{{T('délais d’écho')}}},\ {_g(bpm)}\ \text{{bpm}}", f"{T('délais d’écho')}, {_g(bpm)} bpm")
    rel = "=" if abs(ms - round(ms, 1)) < 1e-9 else r"\approx"
    res.add(T("Délai") + f" ({label})", [item(latex=rf"\frac{{60\,000}}{{{_g(bpm)}}} \times {_g(b * factor, 4)} {rel} {_ms(ms)}\ \mathrm{{ms}}",
                                              text=f"60000 / {_g(bpm)} × {_g(b * factor, 4)} {'=' if rel == '=' else '≈'} {_ms(ms)} ms"),
                                         item(latex=rf"{1000 / ms:.3g}\ \mathrm{{Hz}}", text=f"{1000 / ms:.3g} Hz",
                                              caption=T("en fréquence (pour un LFO synchronisé)"))], primary=True)
    order = (_VALUES[0], _VALUES[1], _VALUES[2], _VALUES[5], _VALUES[4], _VALUES[3])
    head = rf"\text{{{T('valeur')}}} & \text{{{T('normale')}}} & \text{{{T('pointée')}}} & \text{{{T('triolet')}}}"
    rows = [(pick(f, e), 60000 / bpm * v) for _, _, v, f, e in order]
    body = r" \\ ".join(rf"\text{{{n}}} & {_ms(t)} & {_ms(t * 1.5)} & {_ms(t * 2 / 3)}" for n, t in rows)
    tbl = item(latex=r"\begin{array}{l|rrr}" + head + r" \\ \hline " + body + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{n}{colon()}{_ms(t)} / {_ms(t * 1.5)} / {_ms(t * 2 / 3)} ms" for n, t in rows),
               caption=T("en millisecondes ; pointée × 1,5, triolet × 2/3"))
    head2 = rf"\text{{{T('valeur')}}} & \text{{{T('normale')}}} & \text{{{T('pointée')}}}"
    body2 = r" \\ ".join(rf"\text{{{n}}} & {_ms(t)} & {_ms(t * 1.5)}" for n, t in rows)
    body3 = r" \\ ".join(rf"\text{{{n}}} & {_ms(t * 2 / 3)}" for n, t in rows)
    tbl["narrow"] = (r"\begin{array}{l}\begin{array}{l|rr}" + head2 + r" \\ \hline " + body2 + r"\end{array} \\[8pt] "
                     + r"\begin{array}{l|r}" + rf"\text{{{T('valeur')}}} & \text{{{T('triolet')}}}" + r" \\ \hline " + body3 + r"\end{array}\end{array}")
    res.add(T("Délais à ce tempo"), tbl)
    res.add(T("Remarque"), note(T("Le tempo compte des noires ; un délai à la croche pointée (¾ de temps) est un réglage courant.")))
    return True


_IV_NUM = {"seconde": 2, "tierce": 3, "quarte": 4, "quinte": 5, "sixte": 6, "septieme": 7, "septième": 7, "octave": 8,
           "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}
_QUAL = {"majeure": "M", "major": "M", "mineure": "m", "minor": "m", "juste": "P", "perfect": "P", "augmentee": "A", "augmentée": "A",
         "augmented": "A", "diminuee": "d", "diminuée": "d", "diminished": "d"}
_SEMI_STEPS = {0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3, 7: 4, 8: 5, 9: 5, 10: 6, 11: 6}


def _interval_spec(spec):
    """'tierce', 'major third', 'quinte juste', '2 demi-tons', '1 ton' -> (letter steps, semitones, assumed quality?) or None."""
    s = spec.strip()
    m = re.fullmatch(r"(\d+(?:\.5)?)\s*(demi-?tons?|semitones?|half[- ]?steps?|tons?|whole[- ]?(?:tones?|steps?))", s)
    if m:
        n = float(m.group(1)) * (2 if re.match(r"tons?$|whole", m.group(2)) else 1)
        if n != int(n) or not 0 < n <= 48:
            return None
        n = int(n)
        return _SEMI_STEPS[n % 12] + 7 * (n // 12), n, False
    m = re.fullmatch(r"(?:(major|minor|perfect|augmented|diminished)\s+)?(second|third|fourth|fifth|sixth|seventh|octave)", s)
    if m:
        qual, num = m.group(1), _IV_NUM[m.group(2)]
    else:
        m = re.fullmatch(r"(seconde|tierce|quarte|quinte|sixte|septi[eè]me|octave)(?:\s+(majeure|mineure|juste|augment[ée]e|diminu[ée]e))?", s)
        if not m:
            return None
        num, qual = _IV_NUM[m.group(1)], m.group(2)
    perfect = num in (1, 4, 5, 8)
    q = _QUAL.get(qual) if qual else ("P" if perfect else "M")
    base = 12 if num == 8 else _MAJOR_REF[num]
    if perfect and q in ("M", "m") or (not perfect and q == "P"):
        return None
    semis = base + {"P": 0, "M": 0, "m": -1, "A": 1, "d": -1 if perfect else -2}[q]
    return num - 1, semis, qual is None


def _shift(letter, acc, octave, steps, semis):
    i0 = _LETTERS.index(letter)
    j = i0 + steps
    new = _LETTERS[j % 7]
    new_oct = None if octave is None else octave + j // 7
    a = (_PC[letter] + acc + semis - _PC[new]) % 12
    a = a - 12 if a > 6 else a
    if abs(a) > 1:                       # respell double accidentals: nearest letter with at most one ♯ or ♭
        pc = (_PC[letter] + acc + semis) % 12
        for L, v in _PC.items():
            if v == pc:
                return L, 0, new_oct
        for L, v in _PC.items():
            if (v + (1 if semis >= 0 else -1)) % 12 == pc:
                return L, (1 if semis >= 0 else -1), new_oct
    return new, a, new_oct


def _chord_spec(spec):
    spec = spec.strip()
    for fr_re, en_re, fr_name, en_name, steps in _CHORDS:
        mm = re.fullmatch(rf"({_NOTE_EN})\s*(?:{en_re})", spec) or re.fullmatch(rf"({_NOTE_FR})\s*(?:{fr_re})", spec, re.I)
        if mm:
            root = _parse_note(mm.group(1))
            if root is not None:
                return root, fr_name, en_name, steps
    return None


def _transpose(q, low, res):
    t = q.strip().rstrip(" ?.")
    m = re.fullmatch(r"(?:transposer|transpose[sz]?|transposition\s+(?:de|of))\s+(.+?)\s+(?:(up|down)\s+)?(?:d'une?\s+|d'|de\s+|by\s+(?:an?\s+)?|an?\s+|of\s+)?"
                     r"((?:\d+(?:[.,]5)?\s*(?:demi-?tons?|semitones?|half[- ]?steps?|tons?|whole[- ]?(?:tones?|steps?)))|"
                     r"(?:(?:major|minor|perfect|augmented|diminished)\s+)?(?:second|third|fourth|fifth|sixth|seventh|octave)|"
                     r"(?:seconde|tierce|quarte|quinte|sixte|septi[eè]me|octave)(?:\s+(?:majeure|mineure|juste|augment[ée]e|diminu[ée]e))?)"
                     r"(?:\s+(up|down|higher|lower|vers\s+le\s+haut|vers\s+le\s+bas|plus\s+haut|plus\s+bas|en\s+dessous|au-dessus|ascendante?|descendante?))?", t, re.I)
    if not m:
        return False
    what, d1, spec, d2 = m.group(1), m.group(2), m.group(3).lower().replace(",", "."), (m.group(4) or "").lower()
    iv = _interval_spec(spec)
    if iv is None:
        return False
    steps, semis, assumed = iv
    down = (d1 or "").lower() == "down" or bool(re.match(r"down|lower|vers\s+le\s+bas|plus\s+bas|en\s+dessous|descendante?", d2))
    if down:
        steps, semis = -steps, -semis
    what = re.sub(r"^(?:les\s+notes\s+|the\s+notes\s+|notes\s+)", "", what.strip(), flags=re.I)
    chord_m = (re.fullmatch(r"(?:l')?accord\s+(?:de\s+|d')?(.+)", what, re.I) or re.fullmatch(r"(?:the\s+|an?\s+)?(.+?)\s+chord", what, re.I))
    chord = _chord_spec(chord_m.group(1)) if chord_m else None
    notes = None
    if chord is None:
        toks = [x for x in re.split(r"[\s,;–-]+", what) if x]
        parsed = [_parse_note(x if re.match(r"[A-G]", x) else x.lower()) for x in toks]
        if toks and all(parsed) and len(parsed) <= 24:
            notes = parsed
        elif len(toks) == 1:
            chord = _chord_spec(what)
    if chord is None and notes is None:
        return False
    sign = "-" if semis < 0 else "+"
    n_iv = _interval(abs(steps), abs(semis)) if abs(steps) <= 7 else None
    iv_name = pick(n_iv[0], n_iv[1]) if n_iv else f"{abs(semis)} {T('demi-tons')}"
    way = T("vers le bas") if down else T("vers le haut")
    what = T("transposition : %(i)s, %(w)s", i=iv_name, w=way)
    res.interpretation(rf"\text{{{what}}}\ ({sign}{abs(semis)})", f"{what} ({sign}{abs(semis)})")
    if chord is not None:
        root, fr_name, en_name, csteps = chord
        L, a, _ = _shift(root.letter, root.acc, None, steps, semis)
        new_root = _Note(L, a)
        old_l, old_t = _name(root.letter, root.acc)
        new_l, new_t = _name(L, a)
        kind = pick(fr_name, en_name)
        res.add(T("Accord transposé"), item(latex=rf"{old_l}\ \text{{{kind}}} \to {new_l}\ \text{{{kind}}}", text=f"{old_t} {kind} → {new_t} {kind}"),
                primary=True)
        olds = [_name(x, y) for x, y in _spell(root, csteps)]
        news = [_name(x, y) for x, y in _spell(new_root, csteps)]
        res.add(T("Notes"), [item(latex=r",\ ".join(n[0] for n in olds) + r"\ \to\ " + r",\ ".join(n[0] for n in news),
                                  text=", ".join(n[1] for n in olds) + " → " + ", ".join(n[1] for n in news))])
    else:
        olds, news = [], []
        for n in notes:
            oc = n.octave if n.given_octave else None
            L, a, o = _shift(n.letter, n.acc, oc, steps, semis)
            olds.append(_name(n.letter, n.acc, oc))
            news.append(_name(L, a, o))
        res.add(T("Notes transposées"), item(latex=r",\ ".join(x[0] for x in news), text=", ".join(x[1] for x in news)), primary=True)
        res.add(T("Correspondance"), item(latex=r",\ ".join(rf"{a[0]} \to {b[0]}" for a, b in zip(olds, news)),
                                          text=", ".join(f"{a[1]} → {b[1]}" for a, b in zip(olds, news))))
    if assumed:
        res.add(T("Remarque"), note(T("Intervalle supposé majeur (seconde, tierce, sixte, septième) ou juste (quarte, quinte, octave) ; "
                                      "précisez « tierce mineure » au besoin.")))
    return True


_FIFTHS = [("C", 0, "A", 0, 0), ("G", 0, "E", 0, 1), ("D", 0, "B", 0, 2), ("A", 0, "F", 1, 3), ("E", 0, "C", 1, 4), ("B", 0, "G", 1, 5),
           ("F", 1, "D", 1, 6), ("D", -1, "B", -1, -5), ("A", -1, "F", 0, -4), ("E", -1, "C", 0, -3), ("B", -1, "G", 0, -2), ("F", 0, "D", 0, -1)]
_ENHARM = {5: ("C", -1, "A", -1, -7), 6: ("G", -1, "E", -1, -6), -5: ("C", 1, "A", 1, 7)}


def _circle_of_fifths(q, low, res):
    if not re.fullmatch(r"(?:le\s+|the\s+)?(?:(?:cycle|cercle)\s+des\s+quintes|circle\s+of\s+(?:fifths|5ths)|quint\s+circle)(?:\s+(?:avec|with)\s+.*)?", low.strip(" ?.")):
        return False

    def sig(n):
        if n == 0:
            return "0", "0"
        sym_l, sym_t = (r"\sharp", "♯") if n > 0 else (r"\flat", "♭")
        return rf"{abs(n)}{sym_l}", f"{abs(n)}{sym_t}"

    def key(L, a, mL, ma, n):
        maj, mi, s = _name(L, a), _name(mL, ma), sig(n)
        return maj, mi, s

    rows_l, rows_t, rows_n = [], [], []
    for entry in _FIFTHS:
        maj, mi, s = key(*entry)
        alt = _ENHARM.get(entry[4])
        rows_n.append(rf"{maj[0]} & {mi[0]} & {s[0]}")
        if alt:
            maj2, mi2, s2 = key(*alt)
            rows_l.append(rf"{maj[0]}\,/\,{maj2[0]} & {mi[0]}\,/\,{mi2[0]} & {s[0]}\,/\,{s2[0]}")
            rows_t.append(f"{maj[1]}/{maj2[1]} – {mi[1]}/{mi2[1]} ({s[1]}/{s2[1]})")
            rows_n.append(rf"{maj2[0]} & {mi2[0]} & {s2[0]}")
        else:
            rows_l.append(rf"{maj[0]} & {mi[0]} & {s[0]}")
            rows_t.append(f"{maj[1]} – {mi[1]} ({s[1]})")
    head = rf"\text{{{T('majeur')}}} & \text{{{T('relatif mineur')}}} & \text{{{T('armure')}}}"
    res.interpretation(rf"\text{{{T('cycle des quintes')}}}", T("cycle des quintes"))
    circle = item(latex=r"\begin{array}{lll}" + head + r" \\ \hline " + r" \\ ".join(rows_l) + r"\end{array}",
                  text=pick(" ; ", "; ").join(rows_t),
                  caption=T("dans le sens horaire, chaque tonalité est une quinte juste au-dessus de la précédente"))
    circle["narrow"] = r"\begin{array}{lll}" + head + r" \\ \hline " + r" \\ ".join(rows_n) + r"\end{array}"
    res.add(T("Cycle des quintes"), circle, primary=True)
    sharps = [_name(L, 1)[1] for L in "FCGDAEB"]
    flats = [_name(L, -1)[1] for L in "BEADGCF"]
    res.add(T("Ordre des altérations"), [note(T("Dièses") + colon() + ", ".join(sharps)), note(T("Bémols") + colon() + ", ".join(flats))])
    res.add(T("Remarques"), [note(T("Une tonalité et sa voisine ne diffèrent que d'une altération : ce sont les modulations les plus douces.")),
                             note(T("Douze quintes justes (rapport 3/2) dépassent sept octaves de 23,46 cents : c'est le comma pythagoricien."))])
    return True


# ================================================================== dispatcher

_CUE = re.compile(r"\bnotes?\b|\baccords?\b|\bgammes?\b|intervalle|\binterval\b|fr[ée]quence|frequency|\bmidi\b|\bbpm\b|\bcents?\b|"
                  r"transpos|quintes|fifths|5ths|"
                  r"\bchords?\b|\bscales?\b|\bmodes?\b|pentatoni|\bhz\b|dorian|lydian|phrygian|mixolydian|locrian|aeolian|ionian|"
                  r"dorien|lydien|phrygien|locrien|[ée]olien|ionien", re.I)


def handle_music(q, res):
    low = q.lower().replace("’", "'").strip()
    if not _CUE.search(low):
        return False
    for sub in (_circle_of_fifths, _transpose, _delays, _midi, _note_frequency, _nearest_note, _interval_between, _chord, _scale, _cents,
                _duration):
        if sub(q, low, res):
            return True
    return False
