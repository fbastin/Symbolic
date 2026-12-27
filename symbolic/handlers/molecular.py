"""Molecular biology and inheritance: complementary strand, transcription, translation (standard genetic code), GC content,
molecular weight of a sequence; ABO and Rh blood groups of children from the parents' groups."""

from __future__ import annotations

import itertools
import re

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import item, note

_BASES = "ACGTU"
_COMP_DNA = {"A": "T", "T": "A", "G": "C", "C": "G"}
_COMP_RNA = {"A": "U", "U": "A", "G": "C", "C": "G"}

# standard genetic code, codon -> one-letter amino acid (* = stop)
_CODE = {}
_AA_ORDER = "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG"
for _i, (_a, _b, _c) in enumerate(itertools.product("UCAG", repeat=3)):
    _CODE[_a + _b + _c] = _AA_ORDER[_i]

_AA3 = {"A": "Ala", "R": "Arg", "N": "Asn", "D": "Asp", "C": "Cys", "Q": "Gln", "E": "Glu", "G": "Gly", "H": "His", "I": "Ile",
        "L": "Leu", "K": "Lys", "M": "Met", "F": "Phe", "P": "Pro", "S": "Ser", "T": "Thr", "W": "Trp", "Y": "Tyr", "V": "Val"}

_SEQ = r"([ACGTUacgtu][ACGTUacgtu\s-]{2,})"


def _clean(seq):
    s = re.sub(r"[\s-]", "", seq).upper()
    if not s or any(ch not in _BASES for ch in s):
        return None
    if "T" in s and "U" in s:
        raise ParseError(T("Une séquence contient soit T (ADN), soit U (ARN), pas les deux."))
    return s


def _chunks(s, n=10):
    return " ".join(s[i:i + n] for i in range(0, len(s), n))


def _seq_item(s, caption=None):
    shown = _chunks(s)
    return {"latex": r"\texttt{" + shown.replace(" ", r"\ ") + "}", "text": shown, **({"caption": caption} if caption else {})}


def _complement(low, raw, res):
    m = re.search(r"(?:brin\s+compl[eé]mentaire|s[eé]quence\s+compl[eé]mentaire|compl[eé]mentaire|complementary\s+(?:strand|sequence)|complement|"
                  r"reverse\s+complement|compl[eé]mentaire\s+inverse)\s+(?:de\s+|du\s+brin\s+|d'|of\s+)?(?:l'adn\s+|l'arn\s+|dna\s+|rna\s+|adn\s+|arn\s+)?" + _SEQ + r"\s*$", raw, re.I)
    if not m:
        return False
    s = _clean(m.group(1))
    if not s:
        return False
    rna = "U" in s
    comp = "".join((_COMP_RNA if rna else _COMP_DNA)[ch] for ch in s)
    rev = bool(re.search(r"reverse|inverse", low))
    res.interpretation(rf"\text{{{T('brin')} }}5'\text{{-}}{s}\text{{-}}3'", f"{T('brin')} 5'-{s}-3'")
    main = comp[::-1] if rev else comp
    res.add(T("Complémentaire inverse (5′→3′)") if rev else T("Brin complémentaire (3′→5′)"), _seq_item(main), primary=True)
    res.add(T("Lu de 5′ à 3′") if not rev else T("Complémentaire (3′→5′)"), _seq_item(comp[::-1] if not rev else comp))
    res.add(T("Règle"), note(T("Appariement de Watson et Crick : A–T et G–C dans l'ADN (A–U dans l'ARN) ; les deux brins sont antiparallèles.")))
    return True


def _transcribe(low, raw, res):
    m = re.search(r"(?:transcri(?:re|ption|be)|transcribe)\s+(?:(?:de|du|of|the|l'adn|adn|dna|le|brin|strand|matrice|template|codant|coding|antisens|antisense)\s+)*"
                  + _SEQ + r"(?:\s+(?:en|to|into)\s+(?:arn|rna|arnm|mrna))?\s*$", raw, re.I) \
        or re.search(r"(?:arnm?|mrna|rna)\s+(?:de|of|from)\s+(?:l'adn\s+|dna\s+|adn\s+)?" + _SEQ + r"\s*$", raw, re.I)
    if not m:
        return False
    s = _clean(m.group(1))
    if not s or "U" in s:
        return False
    template = bool(re.search(r"matrice|template|antisens|antisense", low))
    rna = s.replace("T", "U")
    if template:
        rna = "".join({"A": "U", "T": "A", "G": "C", "C": "G"}[ch] for ch in s)
    res.interpretation(rf"\text{{{T('ADN')} }}{s}", f"{T('ADN')} {s}")
    res.add(T("ARN messager (5′→3′)"), _seq_item(rna), primary=True)
    res.add(T("Convention"), note(T("Brin matrice lu de 3′ à 5′ : l'ARNm (5′→3′) lui est complémentaire, base à base (A→U, T→A, G→C, C→G).")
                                  if template else
                                  T("Séquence lue comme le brin codant (5′→3′) : l'ARNm a la même séquence, avec U à la place de T. "
                                    "Écrivez « brin matrice » pour l'autre convention.")))
    return True


def _translate(s):
    """(protein one-letter string, codons used, stopped?) from the first AUG."""
    start = s.find("AUG")
    if start < 0:
        return None, [], False
    prot, codons = [], []
    for i in range(start, len(s) - 2, 3):
        cod = s[i:i + 3]
        aa = _CODE[cod]
        codons.append(cod)
        if aa == "*":
            return "".join(prot), codons, True
        prot.append(aa)
    return "".join(prot), codons, False


def _translation(low, raw, res):
    m = re.search(r"(?:tradui(?:re|s)|traduction|translate|translation)\s+(?:de\s+|of\s+)?(?:l'arnm?\s+|l'adn\s+|the\s+)?(?:arnm?\s+|mrna\s+|rna\s+|adn\s+|dna\s+)?"
                  + _SEQ + r"(?:\s+(?:en|to|into)\s+(?:prot[eé]ine|protein|acides\s+amin[eé]s|amino\s+acids|peptide))?\s*$", raw, re.I) \
        or re.search(r"(?:prot[eé]ine|protein|acides\s+amin[eé]s|amino\s+acids)\s+(?:de|of|from|cod[eé]e?\s+par|encoded\s+by)\s+(?:l'arnm?\s+|arnm?\s+|mrna\s+|rna\s+|adn\s+|dna\s+)?"
                     + _SEQ + r"\s*$", raw, re.I)
    if not m:
        return False
    s = _clean(m.group(1))
    if not s:
        return False
    mrna = s.replace("T", "U")
    prot, codons, stopped = _translate(mrna)
    res.interpretation(rf"\text{{{T('ARNm')} }}{mrna}", f"{T('ARNm')} {mrna}")
    if prot is None:
        raise ParseError(T("Pas de codon initiateur AUG dans cette séquence."))
    three = "-".join(_AA3[a] for a in prot)
    res.add(T("Protéine"), [item(latex=r"\text{" + (three or "—") + "}", text=three or "—"),
                            item(latex=r"\texttt{" + (prot or "—") + "}", text=prot or "—", caption=T("code à une lettre"))], primary=True)
    res.add(T("Codons"), [item(latex=r"\texttt{" + _chunks(" ".join(codons), 1000).replace(" ", r"\ ") + "}", text=" ".join(codons))])
    notes = [note(T("Code génétique standard, lecture à partir du premier AUG (méthionine)."))]
    if "T" in s:
        notes.append(note(T("Séquence d'ADN lue comme le brin codant : T remplacé par U.")))
    notes.append(note(T("Arrêt au codon stop.") if stopped else T("Pas de codon stop avant la fin de la séquence.")))
    res.add(T("Remarques"), notes)
    return True


def _gc(low, raw, res):
    m = re.search(r"(?:taux\s+de\s+gc|teneur\s+en\s+gc|pourcentage\s+de\s+gc|gc\s+content|gc\s*%|%\s*gc)\s+(?:de\s+|d'|of\s+|in\s+)?(?:l'adn\s+|la\s+s[eé]quence\s+|the\s+sequence\s+|dna\s+|adn\s+)?"
                  + _SEQ + r"\s*$", raw, re.I)
    if not m:
        return False
    s = _clean(m.group(1))
    if not s:
        return False
    n = len(s)
    gc = s.count("G") + s.count("C")
    pct = 100 * gc / n
    res.interpretation(rf"\text{{{T('séquence de %(n)s bases', n=n)}}}", T("séquence de %(n)s bases", n=n))
    res.add(T("Taux de GC"), item(latex=rf"\frac{{G + C}}{{N}} = \frac{{{gc}}}{{{n}}} = {pct:.4g}\,\%", text=f"(G + C)/N = {gc}/{n} = {pct:.4g} %"), primary=True)
    counts = ", ".join(f"{b} : {s.count(b)}" if pick("fr", "en") == "fr" else f"{b}: {s.count(b)}" for b in ("A", "C", "G", "T" if "U" not in s else "U"))
    res.add(T("Composition"), item(latex=r"\text{" + counts + "}", text=counts))
    return True


# ================================================================== blood groups

_ABO_GENO = {"A": ["AA", "AO"], "B": ["BB", "BO"], "AB": ["AB"], "O": ["OO"]}


def _phenotype(g):
    s = set(g)
    if s == {"A", "B"}:
        return "AB"
    if "A" in s:
        return "A"
    if "B" in s:
        return "B"
    return "O"


def _blood(low, res):
    if not re.search(r"groupe\s+sanguin|groupes\s+sanguins|blood\s+(?:type|group)s?", low):
        return False
    m = re.search(r"(?:parents?|pere|mere|father|mother|entre|between|of|de|des)?\s*\b(ab|a|b|o)\s*([+-]?)\s*(?:et|and|x|×|,)\s*\b(ab|a|b|o)\s*([+-]?)(?:\s|$)", low)
    if not m:
        return False
    p1, r1, p2, r2 = m.group(1).upper(), m.group(2), m.group(3).upper(), m.group(4)
    # ABO: every genotype compatible with each parent, equally weighted (the parent's exact genotype is unknown)
    possible = set()
    for g1 in _ABO_GENO[p1]:
        for g2 in _ABO_GENO[p2]:
            for a in g1:
                for b in g2:
                    possible.add(_phenotype(a + b))
    order = [x for x in ("A", "B", "AB", "O") if x in possible]
    impossible = [x for x in ("A", "B", "AB", "O") if x not in possible]
    res.interpretation(rf"\text{{{p1}{r1} × {p2}{r2}}}", f"{p1}{r1} × {p2}{r2}")
    res.add(T("Groupes possibles des enfants"), item(latex=r"\text{" + ", ".join(order) + "}", text=", ".join(order)), primary=True)
    if impossible:
        res.add(T("Impossibles"), item(latex=r"\text{" + ", ".join(impossible) + "}", text=", ".join(impossible)))
    if r1 or r2:
        if r1 == "-" and r2 == "-":
            rh = T("Rh− seulement")
        else:
            rh = T("Rh+ ou Rh−")
        res.add(T("Rhésus"), note(rh))
    # worked cases with known genotypes
    cases = []
    for g1 in _ABO_GENO[p1]:
        for g2 in _ABO_GENO[p2]:
            kids = [_phenotype(a + b) for a in g1 for b in g2]
            share = ", ".join(f"{x} {kids.count(x) * 25} %" for x in ("A", "B", "AB", "O") if x in kids)
            line = f"{g1} × {g2}{pick(' : ', ': ')}{share}"
            cases.append(note(line))
    res.add(T("Selon les génotypes des parents"), cases)
    res.add(T("Règle"), note(T("Les allèles A et B sont codominants, O est récessif ; Rh+ est dominant. "
                               "Deux parents Rh+ peuvent avoir un enfant Rh− s'ils portent tous deux l'allèle Rh−.")))
    return True


_CUE = re.compile(r"compl[eé]ment|transcri|tradui|traduction|translat|arn|rna|adn|dna|prot[eé]ine|protein|amin|gc|sanguin|blood", re.I)


def handle_molecular(q, res):
    if not _CUE.search(q):
        return False
    raw = re.sub(r"\s+", " ", q.replace("’", "'")).strip().rstrip("?").strip()
    low = strip_accents(raw.lower())
    if _blood(low, res):
        return True
    for f in (_complement, _transcribe, _translation, _gc):
        if f(low, raw, res):
            return True
    return False
