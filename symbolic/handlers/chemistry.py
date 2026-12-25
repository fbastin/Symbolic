"""Chemistry: molar masses, reactions, element cards, pH and concentrations."""

from __future__ import annotations

import math
import re

import sympy as sp

from .. import chemistry as chem
from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note, _sci, tex, txt
from .physics import _q

Symbol = sp.Symbol


# ================================================================== chemistry

def _species(text):
    """A formula or a common name -> (formula, counts), or None."""
    t = text.strip()
    t0 = re.sub(r"^(?:l['’]\s*|le\s+|la\s+|les\s+|du\s+|de\s+l['’]\s*|de\s+la\s+|d['’]\s*|the\s+)", "", t, flags=re.I).strip()
    name = chem.NAMES.get(t0.lower())
    formula = name or t0
    if not re.match(r"^[A-Z(\[]", formula):
        return None
    try:
        return formula, chem.parse_formula(formula)
    except chem.FormulaError:
        return None


def _mass_items(formula, counts):
    order = chem.element_order(counts, formula)
    M = chem.molar_mass(counts)
    rows = []
    for e in order:
        n = counts[e]
        part = chem.ATOMIC_WEIGHTS[e] * n
        rows.append(item(latex=rf"\mathrm{{{e}}}\ :\ {n} \times {chem.ATOMIC_WEIGHTS[e]:g} = {part:.3f}\ \text{{g/mol}}\quad "
                               rf"({100 * part / M:.2f}\,\%)",
                         text=f"{e}{colon()}{n} × {chem.ATOMIC_WEIGHTS[e]:g} = {part:.3f} g/mol ({100 * part / M:.2f} %)"))
    return rows


def handle_chemistry(q, res):
    # balance a reaction
    m = re.match(r"^(?:[eé]quilibr(?:er|e|ez)|ajust(?:er|e|ez)|balance(?:r)?|pond[eé]rer)\s+(?:l['’]\s*[eé]quation\s+(?:chimique\s+|"
                 r"de\s+(?:la\s+)?r[eé]action\s+)?|la\s+r[eé]action\s+|the\s+(?:chemical\s+)?(?:equation|reaction)\s+)?:?\s*(?P<r>.+)$", q, re.I)
    bare = False
    if not m and re.search(r"->|→|⟶|=>|⇌", q) and re.search(r"[A-Z][a-z]|[A-Z]\d|\d[A-Z]|[A-Z]{2}", q):
        m, bare = re.match(r"^(?P<r>.+)$", q), True
    if m and re.search(r"->|→|⟶|=>|⇌|<=>|=", m.group("r")):
        sides = chem.split_reaction(m.group("r"))
        if not sides:
            return False
        try:
            counts = [chem.parse_formula(s) for s in sides[0] + sides[1]]
        except chem.FormulaError:
            if bare:
                return False
            raise ParseError(T("Formule chimique non reconnue."))
        coeffs, dim = chem.balance(*sides)
        lhs = " + ".join(chem.formula_latex(s) for s in sides[0])
        rhs = " + ".join(chem.formula_latex(s) for s in sides[1])
        res.interpretation(rf"{lhs} \longrightarrow {rhs}", " + ".join(sides[0]) + " → " + " + ".join(sides[1]))
        if coeffs is None:
            res.add(T("Équation équilibrée"), note(T("Aucun équilibrage n'existe : vérifiez les formules.") if dim == 0 else
                                                  T("Plusieurs équilibrages indépendants existent : la réaction est une "
                                                    "combinaison de réactions plus simples.")), primary=True)
            return True
        nr = len(sides[0])

        def side(names, cs):
            return " + ".join((str(c) if c != 1 else "") + chem.formula_latex(s) for s, c in zip(names, cs))

        def side_t(names, cs):
            return " + ".join((f"{c} " if c != 1 else "") + s for s, c in zip(names, cs))

        res.add(T("Équation équilibrée"), item(latex=rf"{side(sides[0], coeffs[:nr])} \longrightarrow {side(sides[1], coeffs[nr:])}",
                                               text=f"{side_t(sides[0], coeffs[:nr])} → {side_t(sides[1], coeffs[nr:])}"),
                primary=True)
        elements = []
        for s, c in zip(sides[0] + sides[1], counts):
            for e in chem.element_order(c, s):
                if e not in elements:
                    elements.append(e)
        rows = []
        for e in elements:
            left = sum(k * c.get(e, 0) for k, c in zip(coeffs[:nr], counts[:nr]))
            right = sum(k * c.get(e, 0) for k, c in zip(coeffs[nr:], counts[nr:]))
            rows.append(item(latex=rf"\mathrm{{{e}}}\ :\ {left} = {right}", text=f"{e}{colon()}{left} = {right}"))
        res.add(T("Bilan des atomes"), rows)
        masses = [chem.molar_mass(c) for c in counts]
        ml = sum(k * mm for k, mm in zip(coeffs[:nr], masses[:nr]))
        mr = sum(k * mm for k, mm in zip(coeffs[nr:], masses[nr:]))
        res.add(T("Masses molaires"), [item(latex=rf"M({chem.formula_latex(s)}) = {mm:.3f}\ \text{{g/mol}}",
                                            text=f"M({s}) = {mm:.3f} g/mol") for s, mm in zip(sides[0] + sides[1], masses)]
                + [note(T("Conservation de la masse : %(a)s g = %(b)s g.", a=f"{ml:.3f}", b=f"{mr:.3f}"))])
        return True
    # amount of substance: moles <-> grams
    m = re.match(r"^(?:combien\s+de\s+moles?\s+(?:dans|y\s+a-t-il\s+dans)|nombre\s+de\s+moles?\s+(?:dans|de)|quantit[eé]\s+de\s+"
                 r"mati[eè]re\s+(?:dans|de)|how\s+many\s+moles?\s+(?:are\s+)?(?:in|of)|(?:the\s+)?(?:number|amount)\s+of\s+moles?\s+(?:in|of)|"
                 r"moles?\s+(?:in|of))\s+(?P<g>\d+(?:[.,]\d+)?)\s*"
                 r"(?P<u>g|kg|mg|grammes?|grams?)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+)$", q, re.I) or \
        re.match(r"^(?P<g>\d+(?:[.,]\d+)?)\s*(?P<u>g|kg|mg|grammes?|grams?)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+?)\s+"
                 r"(?:en|in|to|into)\s+(?:moles?|mol)$", q, re.I)
    if m:
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        g = float(m.group("g").replace(",", ".")) * {"kg": 1000, "mg": 0.001}.get(m.group("u").lower(), 1)
        M = chem.molar_mass(counts)
        n = g / M
        res.interpretation(rf"n = \frac{{m}}{{M}},\quad m = {g:g}\ \text{{g}},\ {chem.formula_latex(formula)}", f"n = m/M, {g:g} g {formula}")
        res.add(T("Quantité de matière"), item(latex=rf"n \approx {n:.6g}\ \text{{mol}}", text=f"n ≈ {n:.6g} mol"), primary=True)
        res.add(T("Calcul"), item(latex=rf"n = \frac{{{g:g}}}{{{M:.3f}}}", text=f"n = {g:g} / {M:.3f}"))
        res.add(T("Nombre d'entités"), item(latex=rf"N = n\, N_A \approx {n * 6.02214076e23:.4e}".replace("e+", r" \times 10^{") + "}",
                                            text=f"N ≈ {n * 6.02214076e23:.4e}"))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:masse|mass)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<n>\d+(?:[.,]\d+)?)\s*(?:moles?|mol)\s+"
                 r"(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+)$", q, re.I) or \
        re.match(r"^(?P<n>\d+(?:[.,]\d+)?)\s*(?:moles?|mol)\s+(?:de\s+|d['’]\s*|of\s+)?(?P<s>.+?)\s+(?:en|in|to|into)\s+"
                 r"(?:grammes?|grams?|g)$", q, re.I)
    if m:
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        n = float(m.group("n").replace(",", "."))
        M = chem.molar_mass(counts)
        res.interpretation(rf"m = n\,M,\quad n = {n:g}\ \text{{mol}},\ {chem.formula_latex(formula)}", f"m = n M, {n:g} mol {formula}")
        res.add(T("Masse"), item(latex=rf"m \approx {n * M:.6g}\ \text{{g}}", text=f"m ≈ {n * M:.6g} g"), primary=True)
        res.add(T("Calcul"), item(latex=rf"m = {n:g} \times {M:.3f}", text=f"m = {n:g} × {M:.3f}"))
        return True
    # molar mass / composition
    m = re.match(r"^(?:la\s+|the\s+)?(?:masse\s+molaire(?:\s+mol[eé]culaire)?|masse\s+mol[eé]culaire|molar\s+mass|molecular\s+(?:weight|mass)|"
                 r"formula\s+weight|M|composition(?:\s+(?:massique|[eé]l[eé]mentaire|centésimale|en\s+masse))?|"
                 r"(?:mass\s+)?percent(?:age)?\s+composition|elemental\s+composition)\s*(?:de\s+|du\s+|des\s+|d['’]\s*|of\s+)?"
                 r"\(?(?P<s>[^()]+(?:\([^()]*\)\d*[^()]*)*)\)?$", q, re.I)
    if m:
        if m.group(0).strip().startswith("M") and not re.match(r"^M\s*\(", q):
            if not re.match(r"^(?:masse|molar|molecular|formula|composition|percent|mass|elemental|la\s|the\s)", q, re.I):
                return False
        sp_ = _species(m.group("s"))
        if not sp_:
            return False
        formula, counts = sp_
        M = chem.molar_mass(counts)
        radio = [e for e in counts if e in chem.RADIOACTIVE]
        res.interpretation(rf"M\left({chem.formula_latex(formula)}\right)", f"M({formula})")
        res.add(T("Masse molaire"), item(latex=rf"M \approx {M:.3f}\ \text{{g/mol}}", text=f"M ≈ {M:.3f} g/mol"), primary=True)
        res.add(T("Composition"), _mass_items(formula, counts))
        hill = sorted(counts, key=lambda e: (e != "C", e != "H" if "C" in counts else False, e))
        res.add(T("Formule brute"), item(latex=r"\mathrm{" + "".join(e + (f"_{{{counts[e]}}}" if counts[e] > 1 else "") for e in hill) + "}",
                                         text="".join(e + (str(counts[e]) if counts[e] > 1 else "") for e in hill)))
        notes = [note(T("Masses atomiques standard (IUPAC, valeurs abrégées)."))]
        if radio:
            notes.append(note(T("Pour %(e)s, sans isotope stable, on prend le nombre de masse de l'isotope le plus stable.",
                                e=", ".join(radio))))
        res.add(T("Remarque"), notes)
        return True
    return False


# ================================================================== element card, pH, concentration

_Z_SYMBOLS = list(chem.ATOMIC_WEIGHTS)          # in order of atomic number, H = 1 … No = 102
_ELEMENT_BY_NAME = {k: re.sub(r"\d+$", "", v) for k, v in chem.ELEMENT_NAMES.items()}
_ELEMENT_BY_NAME.update({"hydrogène": "H", "hydrogen": "H", "oxygène": "O", "oxygen": "O", "azote": "N", "nitrogen": "N",
                         "chlore": "Cl", "chlorine": "Cl", "fluor": "F", "brome": "Br", "iode": "I", "néon": "Ne",
                         "gallium": "Ga", "germanium": "Ge", "arsenic": "As", "sélénium": "Se", "selenium": "Se",
                         "rubidium": "Rb", "yttrium": "Y", "zirconium": "Zr", "niobium": "Nb", "molybdène": "Mo",
                         "molybdenum": "Mo", "palladium": "Pd", "cadmium": "Cd", "indium": "In", "antimoine": "Sb",
                         "antimony": "Sb", "tellure": "Te", "tellurium": "Te", "francium": "Fr", "astate": "At",
                         "astatine": "At", "osmium": "Os", "iridium": "Ir", "rhodium": "Rh", "ruthénium": "Ru",
                         "ruthenium": "Ru", "scandium": "Sc", "vanadium": "V", "néodyme": "Nd", "neodymium": "Nd",
                         "lanthane": "La", "lanthanum": "La", "cérium": "Ce", "cerium": "Ce", "europium": "Eu",
                         "gadolinium": "Gd", "hafnium": "Hf", "tantale": "Ta", "tantalum": "Ta", "rhénium": "Re",
                         "rhenium": "Re", "thallium": "Tl", "actinium": "Ac", "protactinium": "Pa", "neptunium": "Np",
                         "américium": "Am", "americium": "Am", "curium": "Cm", "technétium": "Tc", "technetium": "Tc",
                         "prométhium": "Pm", "promethium": "Pm"})
_ELEMENT_LABEL = {}
for _k, _v in _ELEMENT_BY_NAME.items():
    _ELEMENT_LABEL.setdefault(_v, {})
    _lang = "en" if _k in {"helium", "beryllium", "boron", "carbon", "fluorine", "neon", "magnesium", "aluminum",
                           "silicon", "phosphorus", "sulfur", "sulphur", "titanium", "chromium", "manganese", "iron",
                           "copper", "bromine", "silver", "tin", "iodine", "xenon", "cesium", "caesium", "barium",
                           "tungsten", "platinum", "gold", "mercury", "lead", "hydrogen", "oxygen", "nitrogen",
                           "chlorine", "selenium", "molybdenum", "antimony", "tellurium", "astatine", "ruthenium",
                           "neodymium", "lanthanum", "cerium", "tantalum", "rhenium", "americium", "technetium",
                           "promethium"} else "fr"
    _ELEMENT_LABEL[_v].setdefault(_lang, _k)
_MADELUNG = ["1s", "2s", "2p", "3s", "3p", "4s", "3d", "4p", "5s", "4d", "5p", "6s", "4f", "5d", "6p", "7s", "5f", "6d", "7p"]
_CAPACITY = {"s": 2, "p": 6, "d": 10, "f": 14}
_CONFIG_EXCEPTIONS = {
    "Cr": {"4s": 1, "3d": 5}, "Cu": {"4s": 1, "3d": 10}, "Nb": {"5s": 1, "4d": 4}, "Mo": {"5s": 1, "4d": 5},
    "Ru": {"5s": 1, "4d": 7}, "Rh": {"5s": 1, "4d": 8}, "Pd": {"5s": 0, "4d": 10}, "Ag": {"5s": 1, "4d": 10},
    "Pt": {"6s": 1, "5d": 9}, "Au": {"6s": 1, "5d": 10}, "La": {"4f": 0, "5d": 1}, "Ce": {"4f": 1, "5d": 1},
    "Gd": {"4f": 7, "5d": 1}, "Ac": {"5f": 0, "6d": 1}, "Th": {"5f": 0, "6d": 2}, "Pa": {"5f": 2, "6d": 1},
    "U": {"5f": 3, "6d": 1}, "Np": {"5f": 4, "6d": 1}, "Cm": {"5f": 7, "6d": 1},
}
_NOBLE = [(2, "He"), (10, "Ne"), (18, "Ar"), (36, "Kr"), (54, "Xe"), (86, "Rn")]
_SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _configuration(z):
    """Ground-state electron configuration as [(subshell, electrons)], in filling order, exceptions included."""
    left, occ = z, []
    for sub in _MADELUNG:
        if left <= 0:
            break
        k = min(left, _CAPACITY[sub[-1]])
        occ.append([sub, k])
        left -= k
    sym = _Z_SYMBOLS[z - 1]
    for sub, k in _CONFIG_EXCEPTIONS.get(sym, {}).items():
        for row in occ:
            if row[0] == sub:
                row[1] = k
                break
        else:
            occ.append([sub, k])
    occ.sort(key=lambda r: _MADELUNG.index(r[0]))
    return [(s, k) for s, k in occ if k > 0]


def _config_text(occ):
    return " ".join(f"{s}{str(k).translate(_SUP)}" for s, k in occ), r"\,\allowbreak ".join(rf"\mathrm{{{s}}}^{{{k}}}" for s, k in occ)


def _element_symbol(text):
    t = text.strip().rstrip("?").strip()
    t = re.sub(r"^(?:l'\s*|le\s+|la\s+|du\s+|de\s+l'\s*|de\s+la\s+|de\s+|d'\s*|the\s+|of\s+(?:the\s+)?)", "", t, flags=re.I).strip()
    t = re.sub(r"^(?:[eé]l[eé]ment|element)\s+", "", t, flags=re.I).strip()
    if re.fullmatch(r"\d{1,3}", t) and 1 <= int(t) <= len(_Z_SYMBOLS):
        return _Z_SYMBOLS[int(t) - 1]
    if t in chem.ATOMIC_WEIGHTS:
        return t
    if t.capitalize() in chem.ATOMIC_WEIGHTS and len(t) <= 2 and t.lower() not in {"or", "as", "in", "no", "be", "he", "at"}:
        return t.capitalize()
    return _ELEMENT_BY_NAME.get(t.lower())


def handle_element(q, res):
    low = q.lower().replace("’", "'")
    m = re.match(r"^(?:quel(?:le)?\s+est\s+|what\s+is\s+|donne(?:r)?\s+)?(?:le\s+|la\s+|l'\s*|the\s+)?(?P<ask>num[eé]ro\s+atomique|"
                 r"configuration\s+[eé]lectronique|structure\s+[eé]lectronique|masse\s+atomique|nombre\s+d'[eé]lectrons|"
                 r"atomic\s+number|electron(?:ic)?\s+configuration|atomic\s+(?:mass|weight)|number\s+of\s+electrons|"
                 r"fiche|[eé]l[eé]ment|element)\s+(?:chimique\s+)?(?:de\s+l'\s*|du\s+|de\s+la\s+|de\s+|d'\s*|of\s+(?:the\s+)?|for\s+)?"
                 r"(?:l'[eé]l[eé]ment\s+|the\s+element\s+)?(?P<e>[\w'éèêàç-]+)\s*\??$", low)
    if not m:
        return False
    raw_e = q.strip().rstrip("?").strip().split()[-1].replace("’", "'").split("'")[-1]
    sym = _element_symbol(raw_e) or _element_symbol(m.group("e"))
    if not sym:
        return False
    z = _Z_SYMBOLS.index(sym) + 1
    ask = m.group("ask")
    labels = _ELEMENT_LABEL.get(sym, {})
    name = labels.get(pick("fr", "en")) or labels.get("fr") or labels.get("en") or sym
    occ = _configuration(z)
    full_t, full_l = _config_text(occ)
    core = next(((n, s) for n, s in reversed(_NOBLE) if n < z), None)
    short_t = short_l = None
    if core:
        core_occ = _configuration(core[0])
        rest = [r for r in occ if r not in core_occ]
        if sum(k for _, k in occ) - sum(k for _, k in rest) == core[0]:
            rt, rl = _config_text(rest)
            short_t, short_l = f"[{core[1]}] {rt}", rf"[\mathrm{{{core[1]}}}]\," + rl
    period = 1 + sum(1 for n, _ in _NOBLE if n < z)
    last = occ[-1][0] if sym not in _CONFIG_EXCEPTIONS else max(occ, key=lambda r: _MADELUNG.index(r[0]))[0]
    block = _configuration(z)[-1][0][-1] if sym not in _CONFIG_EXCEPTIONS else {"La": "f", "Ac": "f"}.get(sym, last[-1])
    if 57 <= z <= 71:
        group = T("lanthanide")
        block = "f"
    elif 89 <= z <= 103:
        group = T("actinide")
        block = "f"
    elif z == 2:
        group = "18"
    else:
        ns = sum(k for s, k in occ if s == f"{period}s")
        if block == "s":
            group = str(ns)
        elif block == "p":
            group = str(12 + sum(k for s, k in occ if s == f"{period}p"))
        else:
            group = str(ns + sum(k for s, k in occ if s == f"{period - 1}d"))
    shells = {}
    for s, k in occ:
        shells[int(s[0])] = shells.get(int(s[0]), 0) + k
    shells_t = " ".join(f"{'KLMNOPQ'[n - 1]}{str(k).translate(_SUP)}" for n, k in sorted(shells.items()))
    w = chem.ATOMIC_WEIGHTS[sym]
    res.interpretation(rf"\text{{{name}}}\ (\mathrm{{{sym}}})", f"{name} ({sym})")
    z_item = item(latex=rf"Z = {z}", text=f"Z = {z}")
    w_item = item(latex=rf"{w:g}\ \mathrm{{u}}", text=f"{w:g} u", caption=T("isotope le plus stable") if sym in chem.RADIOACTIVE else None)
    conf = [item(latex=full_l, text=full_t)] + ([item(latex=short_l, text=short_t)] if short_t else [])
    if sym in _CONFIG_EXCEPTIONS:
        conf.append(note(T("Exception à la règle de Klechkowski.")))
    if re.search(r"configuration|structure|electron", ask):
        res.add(T("Configuration électronique"), conf, primary=True)
        res.add(T("Numéro atomique"), z_item)
    elif re.search(r"masse|mass|weight", ask):
        res.add(T("Masse atomique"), w_item, primary=True)
        res.add(T("Numéro atomique"), z_item)
    else:
        res.add(T("Numéro atomique"), [z_item, note(T("%(z)s protons et %(z)s électrons dans l'atome neutre.", z=z))], primary=True)
        res.add(T("Configuration électronique"), conf)
    res.add(T("Position dans le tableau périodique"),
            [item(latex=rf"\text{{{T('période')} {period}, {T('groupe')} {group}, {T('bloc')} {block}}}",
                  text=f"{T('période')} {period}, {T('groupe')} {group}, {T('bloc')} {block}"),
             item(latex=rf"\text{{{shells_t}}}", text=shells_t, caption=T("électrons par couche"))])
    if not re.search(r"masse|mass|weight", ask):
        res.add(T("Masse atomique"), w_item)
    return True


_STRONG_ACIDS = {"HCl": 1, "HNO3": 1, "HBr": 1, "HI": 1, "HClO4": 1, "H2SO4": 2}
_STRONG_BASES = {"NaOH": 1, "KOH": 1, "LiOH": 1, "Ca(OH)2": 2, "Ba(OH)2": 2}
_WEAK = {"CH3COOH": ("acid", sp.Rational("4.76")), "HCOOH": ("acid", sp.Rational("3.75")), "HF": ("acid", sp.Rational("3.17")),
         "NH3": ("base", sp.Rational("9.25")), "HCN": ("acid", sp.Rational("9.21")), "C6H5COOH": ("acid", sp.Rational("4.20"))}
_EXTRA_SPECIES = {"acide fluorhydrique": "HF", "hydrofluoric acid": "HF", "acide formique": "HCOOH", "formic acid": "HCOOH",
                  "acide méthanoïque": "HCOOH", "acide éthanoïque": "CH3COOH", "acide bromhydrique": "HBr",
                  "acide iodhydrique": "HI", "acide perchlorique": "HClO4", "hydroxyde de calcium": "Ca(OH)2", "chaux": "Ca(OH)2",
                  "acide benzoïque": "C6H5COOH", "benzoic acid": "C6H5COOH", "acide cyanhydrique": "HCN",
                  "hydroxyde de lithium": "LiOH", "vinaigre": "CH3COOH", "vinegar": "CH3COOH"}
_CONC = r"(?P<c>\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*(?P<cu>mol\s*/\s*l|mol\s*\.\s*l\s*\^?\s*-1|mol\s*l\s*\^?\s*-1|mmol\s*/\s*l|m(?![a-z]))"


def _solute(text):
    t = re.sub(r"^(?:une\s+solution\s+(?:aqueuse\s+)?|a\s+solution\s+of\s+|solution\s+)?(?:d'\s*|de\s+|du\s+|of\s+)?", "", text.strip(),
               flags=re.I).strip()
    t = re.sub(r"^(?:l'\s*|la\s+|le\s+|the\s+)", "", t, flags=re.I).strip()
    t = re.sub(r"\s+(?:aqueous\s+)?solution$", "", t, flags=re.I).strip()
    f = _EXTRA_SPECIES.get(t.lower())
    if f:
        return f
    s = _species(t)
    return s[0] if s else None


def handle_solutions(q, res):
    low = q.lower().replace("’", "'")
    # pH of an acid or base solution
    m = re.match(r"^(?:quel\s+est\s+|calcule(?:r)?\s+|what\s+is\s+)?(?:le\s+|the\s+)?ph\s+(?:d'\s*une\s+solution\s+(?:aqueuse\s+)?|"
                 r"de\s+|du\s+|d'\s*|of\s+(?:an?\s+)?(?:solution\s+of\s+)?)?(?P<s>.+?)\s*(?:à|a|at|de|of|,|:)?\s*" + _CONC + r"\s*\??$", low) \
        or re.match(r"^(?:le\s+|the\s+)?ph\s+(?:d'\s*une\s+solution\s+|of\s+(?:an?\s+)?)?(?:à|at|de|of)?\s*" + _CONC +
                    r"\s+(?:d'\s*|de\s+|du\s+|of\s+)?(?P<s>.+?)\s*\??$", low)
    if m:
        orig = q[m.start("s"):m.end("s")]
        f = _solute(orig)
        if not f:
            return False
        c = sp.Rational(re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", m.group("c").replace(" ", "")))
        if m.group("cu").startswith("mmol"):
            c /= 1000
        if c <= 0:
            raise ParseError(T("La concentration doit être positive."))
        Kw = sp.Rational(1, 10**14)
        res.interpretation(rf"\mathrm{{pH}}\ ({chem.formula_latex(f)},\ c = {tex(c)}\ \mathrm{{mol/L}})",
                           f"pH ({f}, c = {_sci(c)[1]} mol/L)")
        if f in _STRONG_ACIDS or f in _STRONG_BASES:
            acid = f in _STRONG_ACIDS
            k = (_STRONG_ACIDS if acid else _STRONG_BASES)[f]
            ck = c * k
            x = ck / 2 + sp.sqrt(ck ** 2 / 4 + Kw)       # [H3O+] (acid) or [OH-] (base), water included
            pH = -sp.log(x, 10) if acid else 14 + sp.log(x, 10)
            exact = ck >= sp.Rational(1, 10**5)
            pH_simple = -sp.log(ck, 10) if acid else 14 + sp.log(ck, 10)
            if exact:
                x = ck
            formula = (r"\mathrm{pH} = -\log_{10} c" if acid else r"\mathrm{pH} = 14 + \log_{10} c") if k == 1 else \
                (rf"\mathrm{{pH}} = -\log_{{10}} ({k}c)" if acid else rf"\mathrm{{pH}} = 14 + \log_{{10}} ({k}c)")
            res.add(T("Formule"), item(latex=formula, text=formula.replace(r"\mathrm{pH}", "pH").replace(r"\log_{10}", "log₁₀")
                                       .replace("{", "").replace("}", "")))
            val = sp.nsimplify(pH_simple) if exact else pH
            res.add(T("pH"), _q(sp.N(val, 15) if not val.is_Rational else val, "", ""), primary=True)
            notes = [note(T("Acide fort : totalement dissocié dans l'eau.") if acid else T("Base forte : totalement dissociée dans l'eau."))]
            if f == "H2SO4":
                notes.append(note(T("Les deux acidités comptées comme fortes : approximation.")))
            if not exact:
                notes.append(note(T("Solution très diluée : l'autoprotolyse de l'eau est prise en compte.")))
            res.add(T("Remarques"), notes)
            conc = [x if acid else Kw / x, Kw / x if acid else x]
            conc = [v if v.is_Rational else sp.N(v, 15) for v in conc]
            res.add(T("Concentrations"), [_q(conc[0], r"\mathrm{mol/L}", "mol/L", caption="[H₃O⁺]"),
                                          _q(conc[1], r"\mathrm{mol/L}", "mol/L", caption="[OH⁻]")])
            return True
        if f in _WEAK:
            kind, pKa = _WEAK[f]
            Ka = 10 ** (-pKa)
            K = Ka if kind == "acid" else Kw / Ka
            x = (-K + sp.sqrt(K ** 2 + 4 * K * c)) / 2
            pH = -sp.log(x, 10) if kind == "acid" else 14 + sp.log(x, 10)
            res.add(T("Formule"), item(latex=r"K_a = \frac{x^2}{c - x},\quad \mathrm{pH} = -\log_{10} x" if kind == "acid" else
                                       r"K_b = \frac{x^2}{c - x},\quad \mathrm{pH} = 14 + \log_{10} x",
                                       text="Ka = x²/(c − x), pH = −log₁₀ x" if kind == "acid" else "Kb = x²/(c − x), pH = 14 + log₁₀ x"))
            res.add(T("pH"), _q(sp.N(pH, 15), "", ""), primary=True)
            res.add(T("Remarques"), [note(T("Acide faible, pKa = %(p)s.", p=_sci(pKa)[1]) if kind == "acid" else
                                          T("Base faible, pKa du couple = %(p)s.", p=_sci(pKa)[1])),
                                     _q(sp.N(100 * x / c, 15), r"\%", "%", caption=T("taux de dissociation"))])
            return True
        raise ParseError(T("pH connu pour les acides et bases fortes (HCl, NaOH…) et quelques acides faibles (acide acétique…)."))
    # concentration of a solution
    m = re.match(r"^(?:la\s+|the\s+|what\s+is\s+the\s+)?(?:(?P<kind0>mass|molar)\s+)?(?:concentration|molarit[eé]|molarity)(?:\s+(?P<kind>massique|molaire))?\s+"
                 r"(?:de\s+|d'\s*|of\s+|when\s+dissolving\s+|en\s+dissolvant\s+)?(?P<g>\d+(?:\.\d+)?)\s*(?P<gu>mg|kg|g)\s+"
                 r"(?:de\s+|d'\s*|of\s+)?(?P<s>.+?)\s+(?:dans|in|pour|for)\s+(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|m3|m³|litres?|liters?)"
                 r"(?:\s+(?:d'eau|of\s+water|de\s+solution|of\s+solution))?\s*\??$", low) \
        or re.match(r"^(?:dissoudre|dissolve|on\s+dissout)\s+(?P<g>\d+(?:\.\d+)?)\s*(?P<gu>mg|kg|g)\s+(?:de\s+|d'\s*|of\s+)?(?P<s>.+?)\s+"
                    r"(?:dans|in)\s+(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|litres?|liters?)(?:\s+(?:d'eau|of\s+water))?\s*\??$", low)
    if m:
        orig = q[m.start("s"):m.end("s")]
        f = _solute(orig)
        if not f:
            return False
        g = sp.Rational(m.group("g")) * {"mg": sp.Rational(1, 1000), "kg": 1000}.get(m.group("gu"), 1)
        V = sp.Rational(m.group("v")) * {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10),
                                         "m3": 1000, "m³": 1000}.get(m.group("vu"), 1)
        if V == 0:
            raise ParseError(T("Le volume ne peut pas être nul."))
        M = sp.Rational(str(round(chem.molar_mass(chem.parse_formula(f)), 3)))
        cm, n = g / V, g / M
        of, sep = pick("de", "of"), pick(" : ", ": ")
        res.interpretation(rf"\text{{{T('solution')}}}\colon\; m = {_sci(g)[0]}\ \mathrm{{g}}\ \text{{{of}}}\ {chem.formula_latex(f)},\; "
                           rf"V = {_sci(V)[0]}\ \mathrm{{L}}", f"{T('solution')}{sep}m = {_sci(g)[1]} g {of} {f}, V = {_sci(V)[1]} L")
        res.add(T("Formule"), item(latex=r"C_m = \frac{m}{V},\quad c = \frac{n}{V} = \frac{m}{M\,V}", text="Cm = m / V, c = n / V = m / (M V)"))
        massic = _q(cm, r"\mathrm{g/L}", "g/L")
        molar = _q(n / V, r"\mathrm{mol/L}", "mol/L")
        if m.groupdict().get("kind") == "massique" or m.groupdict().get("kind0") == "mass":
            res.add(T("Concentration massique"), massic, primary=True)
            res.add(T("Concentration molaire"), molar)
        else:
            res.add(T("Concentration molaire"), molar, primary=True)
            res.add(T("Concentration massique"), massic)
        res.add(T("Données"), [_q(M, r"\mathrm{g/mol}", "g/mol", caption=T("masse molaire de %(f)s", f=f)),
                               _q(n, r"\mathrm{mol}", "mol", caption=T("quantité de matière"))])
        return True
    return False


# ================================================================== lycée chemistry: dilution, titration, progress tables, …

_NUM = r"(\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)"
_CONC_ANY = re.compile(_NUM + r"\s*(mol\s*/\s*l|mol\s*\.\s*l\s*\^?\s*-1|mol\s*l\s*\^?\s*-1|mmol\s*/\s*l|g\s*/\s*l|g\s*\.\s*l\s*\^?\s*-1|"
                       r"mg\s*/\s*l|m(?![a-zA-Z/]))", re.I)
_VOL = re.compile(_NUM + r"\s*(ml|cl|dl|l|cm3|cm³|dm3|dm³|m3|m³)(?![a-zA-Z/])", re.I)
_VOL_UNITS = {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10), "l": 1, "cm3": sp.Rational(1, 1000),
              "cm³": sp.Rational(1, 1000), "dm3": 1, "dm³": 1, "m3": 1000, "m³": 1000}
_AVOGADRO = sp.Rational("6.02214076e23")
_PKA = [   # (acid, base, pKa, French names, English names)
    ("CH3COOH", "CH3COO⁻", sp.Rational("4.76"), r"acide\s+(?:ac[eé]tique|[eé]thano[iï]que)|ion\s+ac[eé]tate|ac[eé]tate|[eé]thanoate",
     r"acetic\s+acid|ethanoic\s+acid|acetate|ethanoate"),
    ("HCOOH", "HCOO⁻", sp.Rational("3.75"), r"acide\s+(?:formique|m[eé]thano[iï]que)|ion\s+formiate|m[eé]thanoate|formiate",
     r"formic\s+acid|methanoic\s+acid|formate|methanoate"),
    ("NH4⁺", "NH3", sp.Rational("9.25"), r"ammonium|ammoniac", r"ammonium|ammonia"),
    ("HF", "F⁻", sp.Rational("3.17"), r"acide\s+fluorhydrique|fluorure", r"hydrofluoric\s+acid|fluoride"),
    ("C6H5COOH", "C6H5COO⁻", sp.Rational("4.20"), r"acide\s+benzo[iï]que|benzoate", r"benzoic\s+acid|benzoate"),
    ("HClO", "ClO⁻", sp.Rational("7.53"), r"acide\s+hypochloreux|hypochlorite", r"hypochlorous\s+acid|hypochlorite"),
    ("H2CO3", "HCO3⁻", sp.Rational("6.35"), r"acide\s+carbonique|dioxyde\s+de\s+carbone|co2", r"carbonic\s+acid|carbon\s+dioxide"),
    ("HCO3⁻", "CO3²⁻", sp.Rational("10.33"), r"(?:ion\s+)?(?:hydrog[eé]nocarbonate|bicarbonate)|carbonate", r"bicarbonate|hydrogen\s*carbonate|carbonate"),
    ("H2PO4⁻", "HPO4²⁻", sp.Rational("7.21"), r"dihydrog[eé]nophosphate|hydrog[eé]nophosphate", r"dihydrogen\s+phosphate|hydrogen\s+phosphate"),
    ("HCN", "CN⁻", sp.Rational("9.21"), r"acide\s+cyanhydrique|cyanure", r"hydrocyanic\s+acid|hydrogen\s+cyanide|cyanide"),
    ("C6H5OH", "C6H5O⁻", sp.Rational("9.95"), r"ph[eé]nol|ph[eé]nolate", r"phenol|phenolate|phenoxide"),
    ("H3O⁺", "H2O", sp.Integer(0), r"ion\s+oxonium|oxonium|hydronium", r"hydronium|oxonium"),
    ("H2O", "HO⁻", sp.Integer(14), r"ion\s+hydroxyde|hydroxyde", r"hydroxide"),
]
_FORMULA_ALIASES = {"NH4+": "NH4⁺", "CH3COO-": "CH3COO⁻", "HCOO-": "HCOO⁻", "F-": "F⁻", "HCO3-": "HCO3⁻", "CO3^2-": "CO3²⁻",
                    "CO32-": "CO3²⁻", "HO-": "HO⁻", "OH-": "HO⁻", "H3O+": "H3O⁺", "ClO-": "ClO⁻", "CN-": "CN⁻", "C6H5COO-": "C6H5COO⁻"}


def _num(s):
    return sp.Rational(re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", s.replace(" ", "")))


def _concs(text):
    """[(value in mol/L or g/L, 'mol' or 'g', as typed, position)]."""
    out = []
    for m in _CONC_ANY.finditer(text):
        u = re.sub(r"\s+", "", m.group(2).lower())
        v = _num(m.group(1))
        if u.startswith("mmol"):
            v, kind = v / 1000, "mol"
        elif u.startswith("mg"):
            v, kind = v / 1000, "g"
        elif u.startswith("g"):
            kind = "g"
        else:
            kind = "mol"
        out.append((v, kind, re.sub(r"\s+", " ", m.group(0).strip()), m.start()))
    return out


def _vols(text):
    """[(value in L, as typed, position)]."""
    out = []
    for m in _VOL.finditer(text):
        out.append((_num(m.group(1)) * _VOL_UNITS[m.group(2).lower()], re.sub(r"\s+", " ", m.group(0).strip()), m.start()))
    return out


def _c_unit(kind):
    return (r"\mathrm{mol/L}", "mol/L") if kind == "mol" else (r"\mathrm{g/L}", "g/L")


def _couple(text):
    """A row of _PKA from « CH3COOH/CH3COO- », « acide acétique / ion acétate », « NH4+ »…"""
    low = text.lower()
    for row in _PKA:
        acid, base = row[0], row[1]
        plain = [acid.replace("⁺", "+").replace("⁻", "-").replace("²", "2"), base.replace("⁺", "+").replace("⁻", "-").replace("²", "2")]
        if re.search(row[3], low) or re.search(row[4], low):
            return row
        for f in plain:
            if re.search(r"(?<![A-Za-z0-9])" + re.escape(f) + r"(?![A-Za-z0-9])", text):
                return row
    return None


def _buffer_concs(text, row):
    """([A⁻], [AH]) from « 0,1 mol/L d'acide acétique et 0,2 mol/L d'acétate de sodium », "0.1 M ammonia and 0.2 M
    ammonium chloride": two parts, one concentration each, the acid named in exactly one of them."""
    acid = row[0].replace("⁺", "+").replace("⁻", "-")
    marker = r"\bacide\b|\bacid\b|ammonium|hydronium|oxonium|bicarbonate|hydrog[eé]nocarbonate|hydrogen\s*carbonate|" \
             r"dihydrog[eé]nophosphate|dihydrogen\s+phosphate|(?<![A-Za-z0-9])" + re.escape(acid) + r"(?![A-Za-z0-9])"
    parts = [p for p in re.split(r"\s+(?:et|and)\s+|\s*;\s*", text) if _concs(p)]
    if len(parts) != 2 or any(len(_concs(p)) != 1 or _concs(p)[0][1] != "mol" for p in parts):
        return None
    acidic = [bool(re.search(marker, p, re.I)) for p in parts]
    if acidic.count(True) != 1:
        return None
    k = acidic.index(True)
    return _concs(parts[1 - k])[0][0], _concs(parts[k])[0][0]


def _equation_amounts(text):
    """« 2H2 + O2 -> 2H2O avec 3 mol de H2 et 1 mol de O2 » -> (reactants, products, coefficients, {species: mol}, notes)."""
    m = re.search(r"([A-Z0-9(][A-Za-z0-9()\s+]*?(?:->|→|=>|⟶)\s*[A-Za-z0-9()\s+]*?[A-Za-z0-9)])(?=\s*(?:,|;|:|$|\s(?:avec|with|pour|for|si|if|en\s+partant|starting|and|et)\b))", text)
    if not m:
        return None
    sides = chem.split_reaction(m.group(1))
    if not sides:
        return None
    try:
        coeffs, _dim = chem.balance(*sides)
    except chem.FormulaError:
        return None
    if coeffs is None:
        raise ParseError(T("Équation impossible à équilibrer : vérifiez les formules."))
    species = sides[0] + sides[1]
    amounts, shown = {}, {}
    rest = text[m.end():]
    for a in re.finditer(r"(\d+(?:[.,]\d+)?)\s*(mol|mmol|g|mg|kg)\s+(?:de\s+|d'|of\s+)?([A-Z][A-Za-z0-9()]*)", rest):
        sp_name = a.group(3)
        if sp_name not in species:
            continue
        v = sp.Rational(a.group(1).replace(",", "."))
        unit = a.group(2).lower()
        if unit == "mmol":
            v /= 1000
        elif unit in ("g", "mg", "kg"):
            mass = v * {"g": 1, "mg": sp.Rational(1, 1000), "kg": 1000}[unit]
            M = sp.Rational(str(round(chem.molar_mass(chem.parse_formula(sp_name)), 4)))
            v = mass / M
            shown[sp_name] = f"{a.group(1)} {unit} ÷ {_sci(M)[1]} g/mol"
        amounts[sp_name] = v
    return sides[0], sides[1], coeffs, amounts, shown


def _progress_table(reactants, products, coeffs, amounts, res, primary):
    nr = len(reactants)
    species = reactants + products
    nu = dict(zip(species, coeffs))
    missing = [s for s in reactants if s not in amounts]
    if missing:
        raise ParseError(T("Donnez la quantité initiale de chaque réactif, par ex. « avec 3 mol de H2 et 1 mol de O2 »."))
    ratios = {s: amounts[s] / nu[s] for s in reactants}
    xmax = min(ratios.values())
    limiting = [s for s in reactants if ratios[s] == xmax]
    x = Symbol("x")
    init = {s: amounts.get(s, sp.Integer(0)) for s in species}
    during = {s: init[s] - nu[s] * x if k < nr else init[s] + nu[s] * x for k, s in enumerate(species)}
    final = {s: sp.simplify(e.subs(x, xmax)) for s, e in during.items()}
    eq_tex = (" + ".join((str(c) if c != 1 else "") + chem.formula_latex(s) for s, c in zip(reactants, coeffs[:nr])) + r" \longrightarrow " +
              " + ".join((str(c) if c != 1 else "") + chem.formula_latex(s) for s, c in zip(products, coeffs[nr:])))
    eq_txt = (" + ".join((f"{c} " if c != 1 else "") + s for s, c in zip(reactants, coeffs[:nr])) + " → " +
              " + ".join((f"{c} " if c != 1 else "") + s for s, c in zip(products, coeffs[nr:])))
    res.interpretation(eq_tex, eq_txt)

    def cell(v):
        return _linear_amount(v)[0]

    head = " & ".join([r"\text{" + T("État") + "}", r"\text{" + T("Avancement") + "}"] + [chem.formula_latex(s) for s in species])
    rows = [(T("initial"), "0", init), (T("en cours"), "x", during), (T("final"), cell(xmax), final)]
    body = r" \\ ".join(" & ".join([rf"\text{{{name}}}", xv] + [cell(d[s]) for s in species]) for name, xv, d in rows)
    table = (r"\begin{array}{l|c|" + "c" * len(species) + "}" + head + r" \\ \hline " + body + r"\end{array}")
    # the same table with one row per species, for narrow screens (phones)
    # (the unit sits in the corner, which keeps the first column as narrow as the formulas)
    narrow = (r"\begin{array}{l|ccc}" + " & ".join([r"(\mathrm{mol})"] + [rf"\text{{{r[0]}}}" for r in rows]) +
              r" \\ \hline " + " & ".join(["x"] + [r[1] for r in rows]) + r" \\ \hline " +
              r" \\ ".join(" & ".join([chem.formula_latex(s)] + [cell(d[s]) for _, _, d in rows]) for s in species) +
              r"\end{array}")
    lim_txt = ", ".join(limiting)
    if len(limiting) == len(reactants):
        verdict = T("Mélange stœchiométrique : tous les réactifs sont épuisés ensemble.")
    else:
        verdict = (T("%(s)s est entièrement consommé en premier.", s=lim_txt) if primary == "limit"
                   else T("Réactif limitant : %(s)s.", s=lim_txt))
    res.add(T("Réactif limitant") if primary == "limit" else T("Avancement maximal"),
            [note(verdict), item(latex=rf"x_{{\max}} = {_amount(xmax)[0]}\ \mathrm{{mol}}", text=f"x_max = {_amount(xmax)[1]} mol")] if primary == "limit"
            else [item(latex=rf"x_{{\max}} = {_amount(xmax)[0]}\ \mathrm{{mol}}", text=f"x_max = {_amount(xmax)[1]} mol"), note(verdict)],
            primary=primary in ("limit", "xmax"))
    table_item = item(latex=table, text=pick(" ; ", "; ").join(
        f"{name}{colon()}" + ", ".join(f"{s} = {txt_v(d[s])}" for s in species) for name, _, d in rows))
    table_item["narrow"] = narrow
    pod = res.add(T("Tableau d'avancement"), table_item, primary=primary == "table")
    res.add(T("Calcul de x_max"), [item(latex=rf"{chem.formula_latex(s)}\colon\ \frac{{{_amount(amounts[s])[0]}}}{{{nu[s]}}} = {_amount(ratios[s])[0]}\ \mathrm{{mol}}",
                                        text=f"{s}{colon()}{_amount(amounts[s])[1]} / {nu[s]} = {_amount(ratios[s])[1]} mol")
                                   for s in reactants] + [note(T("x_max est la plus petite de ces valeurs : le premier réactif épuisé arrête la réaction."))])
    masses = []
    for s in species:
        if final[s] != 0:
            M = sp.Rational(str(round(chem.molar_mass(chem.parse_formula(s)), 4)))
            masses.append(item(latex=rf"{chem.formula_latex(s)}\colon\ {_sci(final[s])[0]}\ \mathrm{{mol}} = {_sci(final[s] * M)[0]}\ \mathrm{{g}}",
                               text=f"{s}{colon()}{_sci(final[s])[1]} mol = {_sci(final[s] * M)[1]} g"))
    res.add(T("État final"), masses)
    return pod


def _amount(v):
    """(latex, text) of an amount: a decimal when it is one, else the fraction and its decimal value (2/3 ≈ 0.667)."""
    v = sp.nsimplify(v) if isinstance(v, sp.Float) else v
    if v.is_Rational:
        q_ = v.q
        while q_ % 2 == 0:
            q_ //= 2
        while q_ % 5 == 0:
            q_ //= 5
        if q_ != 1 and v.q <= 12:
            return rf"\tfrac{{{v.p}}}{{{v.q}}}", f"{v.p}/{v.q}"
    return _sci(v)[0], _sci(v)[1]


def _linear_amount(e):
    """(latex, text) of an amount n0 ± k x in a progress table, n0 written as _amount writes it (0.49975 − x)."""
    if getattr(e, "is_number", False):
        return _amount(e)
    x = next(iter(e.free_symbols))
    c0, k = e.subs(x, 0), sp.expand(e).coeff(x)
    kx = (tex(abs(k)) if abs(k) != 1 else "") + "x", (txt(abs(k)) if abs(k) != 1 else "") + "x"
    if c0 == 0:
        return ("-" if k < 0 else "") + kx[0], ("-" if k < 0 else "") + kx[1]
    a = _amount(c0)
    sign = "-" if k < 0 else "+"
    return f"{a[0]} {sign} {kx[0]}", f"{a[1]} {sign} {kx[1]}"


def txt_v(v):
    return _linear_amount(v)[1]


def handle_chemistry_lycee(q, res):
    low = q.lower().replace("’", "'")

    # ---- progress table, limiting reagent, maximum extent
    if re.search(r"r[eé]actif\s+limitant|r[eé]actif\s+en\s+d[eé]faut|limiting\s+(?:reagent|reactant)|avancement\s+maximal|tableau\s+d'avancement|"
                 r"(?:maximum|maximal)\s+(?:extent|advancement)|extent\s+of\s+(?:the\s+)?reaction|progress\s+table|ice\s+table|"
                 r"r[eé]actif\s+en\s+exc[eè]s|excess\s+(?:reagent|reactant)", low):
        parsed = _equation_amounts(q)
        if not parsed:
            return False
        reactants, products, coeffs, amounts, shown = parsed
        primary = ("table" if re.search(r"tableau|table", low) else "xmax" if re.search(r"avancement|extent|advancement", low) else "limit")
        _progress_table(reactants, products, coeffs, amounts, res, primary)
        if shown:
            res.add(T("Conversion en moles"), [item(latex=rf"n({chem.formula_latex(s)}) = \text{{{v}}} = {_sci(amounts[s])[0]}\ \mathrm{{mol}}",
                                                    text=f"n({s}) = {v} = {_sci(amounts[s])[1]} mol") for s, v in shown.items()])
        return True

    # ---- dilution
    if re.search(r"dilu|solution\s+m[eè]re|stock\s+solution|solution\s+fille|facteur\s+de\s+dilution|dilution\s+factor", low):
        cs, vs = _concs(q), _vols(q)
        mf = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:fois|times|x\b)|facteur\s+(?:de\s+dilution\s+)?(?:de\s+|=\s*)?(\d+(?:[.,]\d+)?)|"
                       r"(?:dilution\s+)?factor\s+(?:of\s+)?(\d+(?:[.,]\d+)?)|au\s+(dixi[eè]me|centi[eè]me|demi)", low)
        F = None
        if mf:
            g = next(x for x in mf.groups() if x)
            F = {"dixième": 10, "dixieme": 10, "centième": 100, "centieme": 100, "demi": 2}.get(g) or sp.Rational(g.replace(",", "."))
        if cs and len({k for _, k, _, _ in cs}) > 1:
            raise ParseError(T("Les concentrations doivent avoir la même unité (mol/L ou g/L)."))
        unit_tex, unit_txt = _c_unit(cs[0][1]) if cs else (r"\mathrm{mol/L}", "mol/L")
        law = item(latex=r"c_m\,V_m = c_f\,V_f", text="c_m V_m = c_f V_f", caption=T("la quantité de soluté se conserve"))
        if len(cs) == 2 and len(vs) == 1:
            (c1, _, r1, _), (c2, _, r2, _) = cs
            ci, cf = (c1, c2) if c1 >= c2 else (c2, c1)
            Vf = vs[0][0]
            Vi = cf * Vf / ci
            res.interpretation(rf"\text{{{T('dilution')}}}\colon\ c_m = {_sci(ci)[0]}\ {unit_tex},\ c_f = {_sci(cf)[0]}\ {unit_tex},\ V_f = \text{{{vs[0][1]}}}",
                               f"{T('dilution')}{colon()}c_m = {_sci(ci)[1]} {unit_txt}, c_f = {_sci(cf)[1]} {unit_txt}, V_f = {vs[0][1]}")
            res.add(T("Formule"), law)
            res.add(T("Volume de solution mère"), [_q(Vi * 1000, r"\mathrm{mL}", "mL"),
                                                   item(latex=rf"V_m = \frac{{c_f\,V_f}}{{c_m}} = \frac{{{_sci(cf)[0]} \times {_sci(Vf * 1000)[0]}}}{{{_sci(ci)[0]}}}\ \mathrm{{mL}}",
                                                        text=f"V_m = c_f V_f / c_m")], primary=True)
            res.add(T("Facteur de dilution"), item(latex=rf"F = \frac{{c_m}}{{c_f}} = \frac{{V_f}}{{V_m}} = {_sci(ci / cf)[0]}", text=f"F = {_sci(ci / cf)[1]}"))
            res.add(T("Protocole"), note(T("Prélever %(v)s mL de solution mère à la pipette jaugée, les verser dans une fiole jaugée de "
                                           "%(f)s mL, compléter avec de l'eau distillée jusqu'au trait de jauge et homogénéiser.",
                                           v=_sci(Vi * 1000)[1], f=_sci(Vf * 1000)[1])))
            return True
        if len(cs) == 1 and len(vs) == 2:
            c0 = cs[0][0]
            (v1, r1, _), (v2, r2, _) = vs
            Vi, Vf = (v1, v2) if v1 <= v2 else (v2, v1)
            cf = c0 * Vi / Vf
            res.interpretation(rf"\text{{{T('dilution')}}}\colon\ c_m = \text{{{cs[0][2]}}},\ V_m = {_sci(Vi * 1000)[0]}\ \mathrm{{mL}},\ V_f = {_sci(Vf * 1000)[0]}\ \mathrm{{mL}}",
                               f"{T('dilution')}{colon()}c_m = {cs[0][2]}, V_m = {_sci(Vi * 1000)[1]} mL, V_f = {_sci(Vf * 1000)[1]} mL")
            res.add(T("Formule"), law)
            res.add(T("Concentration finale"), item(latex=rf"c_f = \frac{{c_m\,V_m}}{{V_f}} = {_sci(cf)[0]}\ {unit_tex}", text=f"c_f = {_sci(cf)[1]} {unit_txt}"),
                    primary=True)
            res.add(T("Facteur de dilution"), item(latex=rf"F = \frac{{V_f}}{{V_m}} = {_sci(Vf / Vi)[0]}", text=f"F = {_sci(Vf / Vi)[1]}"))
            return True
        if len(cs) == 1 and F:
            c0 = cs[0][0]
            res.interpretation(rf"\text{{{T('dilution')}}}\colon\ c_m = \text{{{cs[0][2]}}},\ F = {_sci(F)[0]}",
                               f"{T('dilution')}{colon()}c_m = {cs[0][2]}, F = {_sci(F)[1]}")
            res.add(T("Concentration finale"), item(latex=rf"c_f = \frac{{c_m}}{{F}} = \frac{{{_sci(c0)[0]}}}{{{_sci(F)[0]}}} = {_sci(c0 / F)[0]}\ {unit_tex}",
                                                    text=f"c_f = {_sci(c0 / F)[1]} {unit_txt}"), primary=True)
            extra = [note(T("Diluer F fois : V_f = F × V_m, par ex. %(v)s mL de solution mère complétés à %(f)s mL.",
                            v=_sci(100 / F if F <= 100 else 1)[1], f=_sci(100 if F <= 100 else F)[1]))]
            if vs:
                extra.append(_q(vs[0][0] * F * 1000, r"\mathrm{mL}", "mL", caption=T("volume final pour %(v)s de solution mère", v=vs[0][1])))
            res.add(T("Méthode"), extra)
            return True
        if len(cs) == 2 and not vs:
            (c1, _, r1, _), (c2, _, r2, _) = cs
            ci, cf = (c1, c2) if c1 >= c2 else (c2, c1)
            res.interpretation(rf"\text{{{T('dilution')}}}\colon\ c_m = {_sci(ci)[0]}\ {unit_tex},\ c_f = {_sci(cf)[0]}\ {unit_tex}",
                               f"{T('dilution')}{colon()}c_m = {_sci(ci)[1]} {unit_txt}, c_f = {_sci(cf)[1]} {unit_txt}")
            res.add(T("Facteur de dilution"), item(latex=rf"F = \frac{{c_m}}{{c_f}} = {_sci(ci / cf)[0]}", text=f"F = {_sci(ci / cf)[1]}"), primary=True)
            return True
        return False

    # ---- acid-base titration: equivalence
    if re.search(r"titrage|titration|dosage|titrate|[eé]quivalence|equivalence\s+point", low) and _concs(q):
        cs, vs = _concs(q), _vols(q)
        me = re.search(r"(?:[eé]quivalence|equivalence(?:\s+point)?|v_?e\s*=|vé?q\s*=)\s*(?:est\s+|is\s+)?(?:atteinte\s+|obtenue\s+|reached\s+|at\s+|à\s+|pour\s+|=\s*|apr[eè]s\s+)*"
                       + _NUM + r"\s*(ml|cl|l)\b", q, re.I)
        ve = None
        if me:
            ve = _num(me.group(1)) * _VOL_UNITS[me.group(2).lower()]
            vs = [v for v in vs if not (v[2] >= me.start() and v[2] <= me.end())]
        if len(cs) == 2 and len(vs) == 1 and ve is None:
            ca, cb = cs[0][0], cs[1][0]
            Va = vs[0][0]
            Ve = ca * Va / cb
            res.interpretation(rf"\text{{{T('titrage')}}}\colon\ V_a = \text{{{vs[0][1]}}},\ c_a = \text{{{cs[0][2]}}},\ c_b = \text{{{cs[1][2]}}}",
                               f"{T('titrage')}{colon()}V_a = {vs[0][1]}, c_a = {cs[0][2]}, c_b = {cs[1][2]}")
            res.add(T("Volume à l'équivalence"), [_q(Ve * 1000, r"\mathrm{mL}", "mL"),
                                                  item(latex=rf"V_E = \frac{{c_a\,V_a}}{{c_b}} = \frac{{{_sci(ca)[0]} \times {_sci(Va * 1000)[0]}}}{{{_sci(cb)[0]}}}\ \mathrm{{mL}}",
                                                       text="V_E = c_a V_a / c_b")], primary=True)
        elif len(cs) == 1 and len(vs) == 1 and ve is not None:
            cb, Va = cs[0][0], vs[0][0]
            ca = cb * ve / Va
            res.interpretation(rf"\text{{{T('titrage')}}}\colon\ V_a = \text{{{vs[0][1]}}},\ c_b = \text{{{cs[0][2]}}},\ V_E = {_sci(ve * 1000)[0]}\ \mathrm{{mL}}",
                               f"{T('titrage')}{colon()}V_a = {vs[0][1]}, c_b = {cs[0][2]}, V_E = {_sci(ve * 1000)[1]} mL")
            res.add(T("Concentration de la solution titrée"), item(
                latex=rf"c_a = \frac{{c_b\,V_E}}{{V_a}} = \frac{{{_sci(cb)[0]} \times {_sci(ve * 1000)[0]}}}{{{_sci(Va * 1000)[0]}}} = {_sci(ca)[0]}\ \mathrm{{mol/L}}",
                text=f"c_a = {_sci(ca)[1]} mol/L"), primary=True)
        else:
            return False
        res.add(T("Relation à l'équivalence"), item(latex=r"n_a = n_b \iff c_a\,V_a = c_b\,V_E", text="c_a V_a = c_b V_E",
                                                     caption=T("réactifs introduits dans les proportions stœchiométriques, réaction 1 : 1")))
        res.add(T("Remarque"), note(T("Pour une réaction a A + b B, la relation devient n_A / a = n_B / b.")))
        return True

    # ---- number of entities: N = n N_A
    if re.search(r"nombre\s+(?:de\s+|d')(?:mol[eé]cules|atomes|ions|entit[eé]s|particules)|number\s+of\s+(?:molecules|atoms|ions|particles|entities)", low):
        mn = re.search(_NUM + r"\s*(mol|mmol|moles)\b", q, re.I)
        mm = re.search(_NUM + r"\s*(g|mg|kg)\s+(?:de\s+|d'|of\s+)?(.+?)\s*$", q, re.I)
        if mn:
            n = _num(mn.group(1)) / (1000 if mn.group(2).lower() == "mmol" else 1)
            res.interpretation(rf"N = n \times N_A,\quad n = \text{{{mn.group(0)}}}", f"N = n × N_A, n = {mn.group(0)}")
        elif mm:
            s = _species(mm.group(3)) or (chem.NAMES.get(mm.group(3).lower()) and _species(chem.NAMES[mm.group(3).lower()]))
            if not s:
                return False
            formula, counts = s
            M = sp.Rational(str(round(chem.molar_mass(counts), 4)))
            mass = _num(mm.group(1)) * {"g": 1, "mg": sp.Rational(1, 1000), "kg": 1000}[mm.group(2).lower()]
            n = mass / M
            res.interpretation(rf"N = \frac{{m}}{{M}} \times N_A,\quad m = \text{{{mm.group(1)} {mm.group(2)}}},\ M({chem.formula_latex(formula)}) = {_sci(M)[0]}\ \mathrm{{g/mol}}",
                               f"N = m/M × N_A, m = {mm.group(1)} {mm.group(2)}, M({formula}) = {_sci(M)[1]} g/mol")
            res.add(T("Quantité de matière"), _q(n, r"\mathrm{mol}", "mol", caption="n = m / M"))
        else:
            return False
        N = n * _AVOGADRO
        per_atoms = sum(counts.values()) if mm and not mn and re.search(r"atomes|atoms", low) else None
        res.add(T("Nombre d'entités"), item(latex=rf"N = {_sci(n)[0]} \times 6{{,}}022 \times 10^{{23}} \approx {_sci(N)[0]}" if pick("fr", "en") == "fr"
                                              else rf"N = {_sci(n)[0]} \times 6.022 \times 10^{{23}} \approx {_sci(N)[0]}",
                                              text=f"N ≈ {_sci(N)[1]}", caption=T("molécules") if per_atoms else None), primary=not per_atoms)
        if per_atoms:
            res.add(T("Nombre d'atomes"), item(latex=rf"{per_atoms} \times {_sci(N)[0]} \approx {_sci(N * per_atoms)[0]}", text=f"{per_atoms} × {_sci(N)[1]} ≈ {_sci(N * per_atoms)[1]}",
                                               caption=T("%(k)s atomes par entité %(f)s", k=per_atoms, f=formula)), primary=True)
        res.add(T("Constante d'Avogadro"), note(T("N_A = 6,022 × 10²³ mol⁻¹ : le nombre d'entités dans une mole.")))
        return True

    # ---- Beer–Lambert law
    if re.search(r"absorbance|beer[- ]lambert|loi\s+de\s+beer", low):
        meps = re.search(r"(?:ε|epsilon|coefficient\s+d'(?:absorption|extinction)\s+molaire|molar\s+(?:absorptivity|extinction\s+coefficient))\s*(?:=|:|de|of)?\s*"
                         + _NUM, q, re.I)
        ml = re.search(r"(?:\bl\b|ℓ|longueur\s+de\s+(?:la\s+)?cuve|path\s+length|[eé]paisseur)\s*(?:=|:|de|of)?\s*" + _NUM + r"\s*(cm|mm|m)\b", q, re.I)
        mA = re.search(r"\bA\s*=\s*" + _NUM + r"|absorbance\s+(?:de\s+|of\s+|=\s*|:\s*|is\s+)?" + _NUM + r"(?!\s*(?:cm|mm|m|L|mol)\b)", q, re.I)
        cs = _concs(q)
        if not meps or not ml:
            raise ParseError(T("Donnez ε (L/mol/cm), la longueur de cuve l et la concentration ou l'absorbance."))
        eps = _num(meps.group(1))
        l_cm = _num(ml.group(1)) * {"cm": 1, "mm": sp.Rational(1, 10), "m": 100}[ml.group(2).lower()]
        law = item(latex=r"A = \varepsilon\,\ell\,c", text="A = ε l c", caption=T("loi de Beer-Lambert"))
        if cs and not mA:
            c = cs[0][0]
            A = eps * l_cm * c
            res.interpretation(rf"\text{{Beer-Lambert}}\colon\ \varepsilon = {_sci(eps)[0]},\ \ell = {_sci(l_cm)[0]}\ \mathrm{{cm}},\ c = \text{{{cs[0][2]}}}",
                               f"Beer-Lambert{colon()}ε = {_sci(eps)[1]}, l = {_sci(l_cm)[1]} cm, c = {cs[0][2]}")
            res.add(T("Formule"), law)
            res.add(T("Absorbance"), item(latex=rf"A = {_sci(eps)[0]} \times {_sci(l_cm)[0]} \times {_sci(c)[0]} = {_sci(A)[0]}", text=f"A = {_sci(A)[1]}"),
                    primary=True)
        elif mA:
            A = _num(mA.group(1) or mA.group(2))
            c = A / (eps * l_cm)
            res.interpretation(rf"\text{{Beer-Lambert}}\colon\ A = {_sci(A)[0]},\ \varepsilon = {_sci(eps)[0]},\ \ell = {_sci(l_cm)[0]}\ \mathrm{{cm}}",
                               f"Beer-Lambert{colon()}A = {_sci(A)[1]}, ε = {_sci(eps)[1]}, l = {_sci(l_cm)[1]} cm")
            res.add(T("Formule"), law)
            res.add(T("Concentration"), item(latex=rf"c = \frac{{A}}{{\varepsilon\,\ell}} = {_sci(c)[0]}\ \mathrm{{mol/L}}", text=f"c = {_sci(c)[1]} mol/L"),
                    primary=True)
        else:
            raise ParseError(T("Donnez ε (L/mol/cm), la longueur de cuve l et la concentration ou l'absorbance."))
        res.add(T("Unités"), note(T("ε en L·mol⁻¹·cm⁻¹, ℓ en cm, c en mol/L : A est sans unité.")))
        return True

    # ---- yield of a synthesis
    if re.search(r"rendement|percent(?:age)?\s+yield|\byield\b", low) and re.search(
            r"synth[eè]se|r[eé]action|obtenu|th[eé]orique|attendu|exp[eé]rimental|obtained|expected|theoretical|actual|\bg\b|\bmol\b", low) \
            and not re.search(r"placement|investissement|taux|investment|interest|bond|obligation", low):
        found = [(m.group(0), _num(m.group(1)), m.start(), m.end()) for m in re.finditer(_NUM + r"\s*(?:g|mg|kg|mol|mmol)\b", q, re.I)]
        if len(found) != 2:
            return False
        obtained = next((f for f in found if re.match(r"\s*(?:obtenus?|r[eé]cup[eé]r[eé]s?|obtained|actual|recovered|exp[eé]rimental)", q[f[3]:], re.I)), None)
        expected = next((f for f in found if re.match(r"\s*(?:attendus?|th[eé]oriques?|pr[eé]vus?|expected|theoretical|possible)", q[f[3]:], re.I)), None)
        if obtained and not expected:
            expected = next(f for f in found if f is not obtained)
        elif expected and not obtained:
            obtained = next(f for f in found if f is not expected)
        elif not obtained:
            obtained, expected = found
        eta = obtained[1] / expected[1]
        res.interpretation(rf"\text{{{T('rendement')}}}\colon\ \text{{{T('obtenu')}}} = \text{{{obtained[0]}}},\ \text{{{T('attendu')}}} = \text{{{expected[0]}}}",
                           f"{T('rendement')}{colon()}{T('obtenu')} = {obtained[0]}, {T('attendu')} = {expected[0]}")
        res.add(T("Rendement"), [_q(eta * 100, r"\%", "%"), item(latex=rf"\eta = \frac{{m_{{\text{{{T('obtenu')}}}}}}}{{m_{{\text{{{T('attendu')}}}}}}} = \frac{{{_sci(obtained[1])[0]}}}{{{_sci(expected[1])[0]}}}",
                                                               text=f"η = {_sci(obtained[1])[1]} / {_sci(expected[1])[1]}")], primary=True)
        if eta > 1:
            res.add(T("Remarque"), note(T("Un rendement supérieur à 100 % signale un produit impur ou encore humide.")))
        return True

    # ---- pKa of a couple, predominance
    if re.search(r"\bpka\b|\bka\b|pr[eé]dominance|esp[eè]ce\s+pr[eé]dominante|predominant\s+species|dominant\s+species", low) and \
            not re.search(r"tampon|buffer|\[", low):
        row = _couple(q)
        if row is None:
            return False
        acid, base, pka = row[0], row[1], row[2]
        res.interpretation(rf"\text{{{T('couple')}}}\ \mathrm{{{acid}}}\,/\,\mathrm{{{base}}}", f"{T('couple')} {acid}/{base}")
        res.add(T("pKa"), item(latex=rf"\mathrm{{p}}K_a = {_sci(pka)[0]}", text=f"pKa = {_sci(pka)[1]}", caption=T("à 25 °C")), primary=True)
        res.add(T("Constante d'acidité"), item(latex=rf"K_a = 10^{{-{_sci(pka)[0]}}} \approx {_sci(sp.Float(10) ** (-pka))[0]}",
                                               text=f"Ka ≈ {_sci(sp.Float(10) ** (-pka))[1]}"))
        mph = re.search(r"\bph\s*(?:=|de|of)?\s*(\d+(?:[.,]\d+)?)", low)
        rows = [note(T("pH < pKa : %(a)s prédomine ; pH > pKa : %(b)s prédomine.", a=acid, b=base))]
        if mph:
            ph = sp.Rational(mph.group(1).replace(",", "."))
            ratio = sp.Float(10) ** (ph - pka)
            rows.insert(0, note(T("À pH %(p)s, %(s)s prédomine.", p=_sci(ph)[1], s=base if ph > pka else acid if ph < pka else T("aucune des deux formes"))))
            rows.append(item(latex=rf"\frac{{[\mathrm{{{base}}}]}}{{[\mathrm{{{acid}}}]}} = 10^{{\mathrm{{pH}} - \mathrm{{p}}K_a}} \approx {_sci(ratio)[0]}",
                             text=f"[{base}]/[{acid}] ≈ {_sci(ratio)[1]}"))
        res.add(T("Domaines de prédominance"), rows)
        return True

    # ---- buffer pH: Henderson–Hasselbalch
    if re.search(r"tampon|buffer|henderson", low):
        mp = re.search(r"pka\s*(?:=|de|of|:)?\s*(\d+(?:[.,]\d+)?)", low)
        pka = sp.Rational(mp.group(1).replace(",", ".")) if mp else None
        row = _couple(q) if pka is None else None
        if pka is None and row:
            pka = row[2]
        mb = re.search(r"\[\s*(?:a\s*-|a⁻|base|b)\s*\]\s*=\s*(\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)", low)
        ma = re.search(r"\[\s*(?:ah|ha|acide|acid)\s*\]\s*=\s*(\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)", low)
        named = _buffer_concs(q, row) if pka is not None and row and not (mb and ma) else None
        if pka is None or not named and (not mb or not ma):
            raise ParseError(T("Donnez le pKa, [A⁻] et [AH], par ex. « pH d'un tampon avec pKa = 4,8, [A-] = 0,1 et [AH] = 0,2 »."))
        b, a = named or (_num(mb.group(1).replace(",", ".")), _num(ma.group(1).replace(",", ".")))
        if a == 0 or b == 0:
            raise ParseError(T("Les deux concentrations doivent être non nulles."))
        ph = pka + sp.log(b / a, 10)
        res.interpretation(rf"\text{{{T('tampon')}}}\colon\ \mathrm{{p}}K_a = {_sci(pka)[0]},\ [\mathrm{{A^-}}] = {_sci(b)[0]},\ [\mathrm{{AH}}] = {_sci(a)[0]}",
                           f"{T('tampon')}{colon()}pKa = {_sci(pka)[1]}, [A-] = {_sci(b)[1]}, [AH] = {_sci(a)[1]}")
        res.add(T("Formule"), item(latex=r"\mathrm{pH} = \mathrm{p}K_a + \log_{10}\frac{[\mathrm{A^-}]}{[\mathrm{AH}]}", text="pH = pKa + log([A-]/[AH])",
                                   caption=T("relation de Henderson-Hasselbalch")))
        res.add(T("pH"), item(latex=rf"\mathrm{{pH}} = {_sci(pka)[0]} + \log_{{10}}\frac{{{_sci(b)[0]}}}{{{_sci(a)[0]}}} \approx {_sci(sp.N(ph, 15))[0]}",
                              text=f"pH ≈ {_sci(sp.N(ph, 15))[1]}"), primary=True)
        res.add(T("Remarque"), note(T("Un tampon garde un pH proche du pKa : il varie peu par ajout modéré d'acide, de base ou d'eau.")))
        return True
    return False


# ================================================================== stoichiometry and electrochemistry: empirical formula, entities,
# oxidation states, gas laws, equilibrium constant, electrolysis, mass percent, Nernst equation

_NA = 6.02214076e23
_FARADAY = 96485.33212
_R_GAS = 8.314462618
_GROUP1, _GROUP2 = {"Li", "Na", "K", "Rb", "Cs"}, {"Be", "Mg", "Ca", "Sr", "Ba"}
_ELECTRO = {"Cu": 2, "Ag": 1, "Zn": 2, "Ni": 2, "Al": 3, "Fe": 2, "Au": 3, "Pb": 2, "Cr": 3, "Sn": 2, "Na": 1, "Mg": 2}
_P_UNITS = {"pa": 1, "hpa": 100, "kpa": 1000, "mpa": 10**6, "bar": 10**5, "bars": 10**5, "mbar": 100, "atm": 101325, "mmhg": 133.322, "torr": 133.322}
_V_UNITS = {"l": 1, "ml": 0.001, "cl": 0.01, "dl": 0.1, "m3": 1000, "m³": 1000, "cm3": 0.001, "cm³": 0.001, "dm3": 1, "dm³": 1}


def _element_of(name):
    n = name.strip().lower()
    n = re.sub(r"^(?:l['’]\s*|le\s+|la\s+|du\s+|de\s+l['’]\s*|de\s+la\s+|d['’]\s*|the\s+)", "", n)
    if n in _ELEMENT_BY_NAME:
        return _ELEMENT_BY_NAME[n]
    sym = name.strip()
    return sym if sym in chem.ATOMIC_WEIGHTS else None


def _formula_charge(text):
    """« SO4^2- », « NH4+ », « MnO4 - » -> ('SO4', -2)."""
    m = re.match(r"^\s*([A-Za-z0-9()\[\]]+?)\s*(?:\^?\s*\{?\s*(\d*)\s*([+-])\s*\}?|\(\s*(\d*)\s*([+-])\s*\))?\s*$", text)
    if not m:
        return text.strip(), 0
    num, sign = (m.group(2), m.group(3)) if m.group(3) else (m.group(4), m.group(5))
    charge = 0 if not sign else (int(num) if num else 1) * (1 if sign == "+" else -1)
    return m.group(1), charge


def _oxidation_states(counts, charge):
    """Usual rules, then one unknown element solved from the total charge. Returns {element: state} or raises ParseError."""
    known = {}
    metals = _GROUP1 | _GROUP2 | {"Al"}
    only_h_o = set(counts) == {"H", "O"}
    for e in counts:
        if e == "F":
            known[e] = -1
        elif e in _GROUP1:
            known[e] = 1
        elif e in _GROUP2:
            known[e] = 2
        elif e == "Al":
            known[e] = 3
        elif e == "O" and len(counts) > 1:
            known[e] = -1 if only_h_o and counts["H"] == counts["O"] else -2
        elif e == "H" and len(counts) > 1:
            known[e] = -1 if set(counts) - {"H"} <= metals else 1
    unknown = [e for e in counts if e not in known]
    if len(unknown) == 2 and any(e in ("Cl", "Br", "I") for e in unknown) and "O" not in counts:
        hal = next(e for e in unknown if e in ("Cl", "Br", "I"))
        known[hal] = -1
        unknown.remove(hal)
    if len(counts) == 1:
        e = next(iter(counts))
        return {e: sp.Rational(charge, counts[e])}, []
    if len(unknown) > 1:
        raise ParseError(T("Plusieurs degrés d'oxydation sont inconnus : les règles usuelles ne suffisent pas."))
    out = {e: sp.Integer(v) for e, v in known.items()}
    if unknown:
        u = unknown[0]
        out[u] = sp.Rational(charge - sum(known[e] * counts[e] for e in known), counts[u])
    return out, unknown


def _signed_txt(v):
    return ("+" if v > 0 else "−" if v < 0 else "") + str(abs(v))


def _signed(v):
    s = tex(v) if not v.is_Integer else str(abs(int(v)))
    return ("+" if v > 0 else ("-" if v < 0 else "")) + (s if v.is_Integer else tex(abs(v)))


def _gas_law(res, q):
    vals = {}
    for m in re.finditer(r"\b([PVT])\s*_?\s*([12])\s*=\s*(-?\d+(?:\.\d+)?)\s*(°\s*C|K|kelvins?|[a-zA-Z³]+)?", q):
        vals[m.group(1) + m.group(2)] = (float(m.group(3)), (m.group(4) or "").replace(" ", ""), m.group(0))
    have = set(vals)
    if not ({"P1", "V1"} <= have or {"V1", "T1"} <= have or {"P1", "T1"} <= have):
        raise ParseError(T("Donnez l'état 1 et une partie de l'état 2, par ex. « P1 = 1 bar, V1 = 10 L, P2 = 2 bar »."))
    def conv(key):
        v, u, _ = vals[key]
        ul = u.lower()
        if key[0] == "T":
            return v + 273.15 if ul.startswith("°") or ul == "°c" else v
        if key[0] == "P":
            return v * _P_UNITS.get(ul, 1)
        return v * _V_UNITS.get(ul, 1)
    missing = [k for k in ("P2", "V2", "T2", "P1", "V1", "T1") if k not in vals]
    pairs = {"P": {"P1", "P2"} <= have, "V": {"V1", "V2"} <= have, "T": {"T1", "T2"} <= have}
    target = next((k for k in ("V2", "P2", "T2") if k not in vals), None)
    if target is None or len([k for k in ("P1", "V1", "T1", "P2", "V2", "T2") if k in vals]) < 3:
        raise ParseError(T("Donnez l'état 1 et une partie de l'état 2, par ex. « P1 = 1 bar, V1 = 10 L, P2 = 2 bar »."))
    sides = {k: (conv(k) if k in vals else 1.0) for k in ("P1", "V1", "T1", "P2", "V2", "T2")}
    absent = {x for x in "PVT" if f"{x}1" not in vals and f"{x}2" not in vals}
    law = {"T": (T("Loi de Boyle-Mariotte"), "P_1 V_1 = P_2 V_2"), "P": (T("Loi de Charles"), r"\frac{V_1}{T_1} = \frac{V_2}{T_2}"),
           "V": (T("Loi de Gay-Lussac"), r"\frac{P_1}{T_1} = \frac{P_2}{T_2}")}.get(next(iter(absent)) if len(absent) == 1 else "",
                                                                                (T("Loi des gaz parfaits combinée"), r"\frac{P_1 V_1}{T_1} = \frac{P_2 V_2}{T_2}"))
    k_ = sides["P1"] * sides["V1"] / sides["T1"]
    if target == "V2":
        val = k_ * sides["T2"] / sides["P2"]
    elif target == "P2":
        val = k_ * sides["T2"] / sides["V2"]
    else:
        val = sides["P2"] * sides["V2"] / k_
    var = target[0]
    unit = vals.get(var + "1", (0, "", ""))[1]
    if var == "T":
        shown, unit_s = val, "K"
        extra = [item(latex=rf"T_2 \approx {val - 273.15:.6g}\ ^\circ\mathrm{{C}}", text=f"T2 ≈ {val - 273.15:.6g} °C")]
    else:
        f = (_P_UNITS if var == "P" else _V_UNITS).get(unit.lower(), 1)
        shown, unit_s, extra = val / f, unit or ("Pa" if var == "P" else "L"), []
    res.interpretation(r",\ ".join(rf"{k[0]}_{k[1]} = \text{{{vals[k][0]:g} {vals[k][1]}}}" for k in ("P1", "V1", "T1", "P2", "V2", "T2") if k in vals),
                       ", ".join(f"{k} = {vals[k][0]:g} {vals[k][1]}".strip() for k in ("P1", "V1", "T1", "P2", "V2", "T2") if k in vals))
    res.add(T("Résultat"), [item(latex=rf"{var}_2 \approx {shown:.6g}\ \text{{{unit_s}}}", text=f"{var}2 ≈ {shown:.6g} {unit_s}")] + extra, primary=True)
    res.add(law[0], [item(latex=law[1], text=law[1].replace(r"\frac{", "(").replace("}{", ")/(").replace("}", ")")),
                     note(T("Quantité de gaz constante ; températures en kelvins."))])
    return True


def handle_chemistry_calc(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # empirical formula from mass percentages
    if re.match(r"^(?:la\s+)?(?:formule\s+(?:brute|empirique|minimale)|empirical\s+formula|simplest\s+formula)\b", low) and "%" in t:
        pairs = re.findall(r"\b([A-Z][a-z]?)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*%", t) or [(e, v) for v, e in re.findall(r"(\d+(?:\.\d+)?)\s*%\s*(?:de\s+|of\s+)?([A-Z][a-z]?)\b", t)]
        pairs = [(e, float(v)) for e, v in pairs if e in chem.ATOMIC_WEIGHTS]
        if len(pairs) < 2:
            raise ParseError(T("Donnez les pourcentages massiques, par ex. « C 40 %, H 6,7 %, O 53,3 % »."))
        moles = [(e, v / chem.ATOMIC_WEIGHTS[e]) for e, v in pairs]
        mn = min(n for _, n in moles)
        ratios = [(e, n / mn) for e, n in moles]
        mult = next((k for k in range(1, 9) if all(abs(r * k - round(r * k)) < 0.12 for _, r in ratios)), None)
        if mult is None:
            raise ParseError(T("Pas de rapport entier simple : vérifiez les pourcentages."))
        ints = [(e, round(r * mult)) for e, r in ratios]
        formula = "".join(e + (str(k) if k > 1 else "") for e, k in ints)
        total = sum(v for _, v in pairs)
        res.interpretation(", ".join(rf"\mathrm{{{e}}}\ {v:g}\,\%" for e, v in pairs), ", ".join(f"{e} {v:g} %" for e, v in pairs))
        res.add(T("Formule brute (empirique)"), item(latex=chem.formula_latex(formula), text=formula), primary=True)
        def table(detail):
            return (r"\begin{array}{c|c|c|c}" + r"\text{" + T("élément") + r"} & n \text{ " + T("pour 100 g") + r"} & n / n_{\min} & \times " + str(mult) + r" \\ \hline "
                    + r" \\ ".join(rf"\mathrm{{{e}}} & " + (rf"{v:g}/{chem.ATOMIC_WEIGHTS[e]:g} = " if detail else "") + rf"{n:.4f} & {r:.3f} & {k}"
                                    for (e, v), (_, n), (_, r), (_, k) in zip(pairs, moles, ratios, ints))
                    + r"\end{array}")

        calc = item(latex=table(True), text=pick(" ; ", "; ").join(f"{e}{colon()}{n:.4f} mol → {r:.3f} → {k}" for (e, n), (_, r), (_, k) in zip(moles, ratios, ints)))
        calc["narrow"] = table(False)       # narrow screens: without the division by the atomic mass
        res.add(T("Calcul"), calc)
        notes = [note(T("La formule moléculaire est un multiple de la formule brute : il faut la masse molaire pour conclure (par ex. C6H12O6 pour le glucose)."))]
        if abs(total - 100) > 1.5:
            notes.insert(0, note(T("Les pourcentages totalisent %(t)s %% : un élément manque peut-être.", t=f"{total:g}")))
        res.add(T("Remarque"), notes)
        return True
    # oxidation state
    m = (re.match(r"^(?:le\s+)?(?:degr[eé]|nombre|[eé]tat)\s+d'oxydation\s+(?:de\s+l'|du\s+|de\s+la\s+|de\s+|d')?(.+?)\s+dans\s+(?:l'ion\s+|le\s+compos[eé]\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?oxidation\s+(?:state|number)\s+of\s+(.+?)\s+in\s+(?:the\s+ion\s+|the\s+compound\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:les\s+)?(?:degr[eé]s|nombres)\s+d'oxydation\s+(?:dans\s+|de\s+)?()(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?oxidation\s+(?:states|numbers)\s+(?:in\s+|of\s+)?()(.+)$", t, re.I))
    if m:
        formula, charge = _formula_charge(m.group(2))
        try:
            counts = chem.parse_formula(formula)
        except chem.FormulaError:
            return False
        target = _element_of(m.group(1)) if m.group(1) else None
        if m.group(1) and not target:
            return False
        if target and target not in counts:
            raise ParseError(T("%(e)s n'apparaît pas dans %(f)s.", e=target, f=formula))
        states, unknown = _oxidation_states(counts, charge)
        shown = formula + (f"^{abs(charge) if abs(charge) > 1 else ''}{'+' if charge > 0 else '-'}" if charge else "")
        f_tex = chem.formula_latex(formula) + (rf"^{{{abs(charge) if abs(charge) > 1 else ''}{'+' if charge > 0 else '-'}}}" if charge else "")
        res.interpretation(f_tex, shown)
        if target:
            v = states[target]
            res.add(T("Degré d'oxydation"), item(latex=rf"\mathrm{{{target}}} : {_signed(v)}", text=f"{target}{colon()}{_signed_txt(v)}"), primary=True)
        res.add(T("Tous les éléments") if target else T("Degrés d'oxydation"),
                item(latex=r",\; ".join(rf"\mathrm{{{e}}} : {_signed(states[e])}" for e in chem.element_order(counts, formula)),
                     text=", ".join(f"{e}{colon()}{_signed_txt(states[e])}" for e in chem.element_order(counts, formula))), primary=not target)
        if unknown:
            u = unknown[0]
            terms = " + ".join(f"{counts[e]} × ({_signed_txt(states[e])})" for e in chem.element_order(counts, formula) if e != u)
            res.add(T("Calcul"), item(latex=rf"{counts[u]}\,x + " + " + ".join(rf"{counts[e]} \times ({_signed(states[e])})" for e in chem.element_order(counts, formula) if e != u)
                                      + rf" = {charge} \;\Rightarrow\; x = {_signed(states[u])}",
                                      text=f"{counts[u]} x + {terms} = {charge} ⇒ x = {states[u]}"))
        res.add(T("Règles utilisées"), note(T("O : −2 (−1 dans les peroxydes), H : +1 (−1 dans les hydrures métalliques), F : −1, alcalins : +1, alcalino-terreux : +2 ; la somme vaut la charge de l'espèce.")))
        return True
    # gas laws
    if re.search(r"boyle|mariotte|charles|gay[- ]lussac|loi\s+des\s+gaz\s+(?:parfaits\s+)?combin|combined\s+gas\s+law|gas\s+law", low) and re.search(r"\b[PVT]\s*_?\s*[12]\s*=", t):
        return _gas_law(res, t)
    # equilibrium constant
    if re.search(r"constante\s+d'[eé]quilibre|equilibrium\s+constant|\bK\s*_?c\b", t, re.I) and re.search(r"\[[^\]]+\]\s*=", t):
        concs = {mm.group(1).strip(): float(mm.group(2)) for mm in re.finditer(r"\[\s*([^\]]+?)\s*\]\s*=\s*(\d+(?:\.\d+)?)", t)}
        mr = re.search(r"(?:pour|for|de|of)\s+(?:la\s+r[eé]action\s+|the\s+reaction\s+)?([^\[\]]+?(?:=|⇌|<=>|->|→|⟶)[^\[\]]+?)\s*$", t) \
            or re.search(r"([A-Za-z0-9 +]+(?:⇌|<=>|->|→|⟶|=)[A-Za-z0-9 +]+?)\s*[,:]", t)
        if not mr:
            raise ParseError(T("Donnez la réaction, par ex. « [A] = 0,1, [B] = 0,2, [C] = 0,5 pour A + B = C »."))
        left, right = re.split(r"\s*(?:⇌|<=>|->|→|⟶|=)\s*", mr.group(1), maxsplit=1)
        def side(s):
            out = []
            for term in re.split(r"\s+\+\s+", s.strip()):
                mt = re.match(r"^(\d*)\s*([A-Za-z][A-Za-z0-9()]*)$", term.strip())
                if not mt:
                    raise ParseError(T("Donnez la réaction, par ex. « [A] = 0,1, [B] = 0,2, [C] = 0,5 pour A + B = C »."))
                out.append((int(mt.group(1) or 1), mt.group(2)))
            return out
        R, P = side(left), side(right)
        miss = [s for _, s in R + P if s not in concs]
        if miss:
            raise ParseError(T("Il manque la concentration de %(s)s.", s=miss[0]))
        num = math.prod(concs[s] ** c for c, s in P)
        den = math.prod(concs[s] ** c for c, s in R)
        K = num / den
        def prod_tex(side_, values=False):
            return r" \, ".join((f"{concs[s]:g}" if values else rf"[\mathrm{{{s}}}]") + (f"^{{{c}}}" if c > 1 else "") for c, s in side_)
        res.interpretation(" + ".join((f"{c}\\," if c > 1 else "") + rf"\mathrm{{{s}}}" for c, s in R) + r" \rightleftharpoons " + " + ".join((f"{c}\\," if c > 1 else "") + rf"\mathrm{{{s}}}" for c, s in P),
                           " + ".join((f"{c} " if c > 1 else "") + s for c, s in R) + " ⇌ " + " + ".join((f"{c} " if c > 1 else "") + s for c, s in P))
        res.add(T("Constante d'équilibre"), item(latex=rf"K = \frac{{{prod_tex(P)}}}{{{prod_tex(R)}}} = \frac{{{prod_tex(P, True)}}}{{{prod_tex(R, True)}}} \approx {K:.6g}",
                                                 text=f"K ≈ {K:.6g}"), primary=True)
        res.add(T("Remarque"), note(T("Concentrations à l'équilibre en mol/L ; les solides et le solvant n'apparaissent pas dans K.")))
        return True
    # electrolysis: mass deposited
    if re.search(r"[eé]lectrolyse|electrolysis|d[eé]pos[eé]e?|deposited|plated", low):
        vals = {}
        mi = re.search(r"(\d+(?:\.\d+)?)\s*(?:A|amp[eè]res?|amps?)\b", t)
        mt = re.search(r"(\d+(?:\.\d+)?)\s*(h|heures?|hours?|min|minutes?|s|secondes?|seconds?)\b", t)
        metal = next((sym for name, sym in sorted(_ELEMENT_BY_NAME.items(), key=lambda kv: -len(kv[0])) if sym in _ELECTRO and re.search(r"\b" + name + r"\b", low)), None)
        if metal and mi and mt:
            I = float(mi.group(1))
            secs = float(mt.group(1)) * (3600 if mt.group(2).startswith("h") else 60 if mt.group(2).startswith("min") else 1)
            n_e = _ELECTRO[metal]
            M = chem.ATOMIC_WEIGHTS[metal]
            Qc = I * secs
            mass = Qc * M / (n_e * _FARADAY)
            res.interpretation(rf"\mathrm{{{metal}}}^{{{n_e if n_e > 1 else ''}+}} + {n_e if n_e > 1 else ''}\,e^- \to \mathrm{{{metal}}},\quad I = {I:g}\ \mathrm{{A}},\ t = {secs:g}\ \mathrm{{s}}",
                               f"{metal}{'' if n_e == 1 else n_e}+ + {n_e if n_e > 1 else ''}e⁻ → {metal}, I = {I:g} A, t = {secs:g} s")
            res.add(T("Masse déposée"), item(latex=rf"m = \frac{{I\,t\,M}}{{n\,F}} = \frac{{{I:g} \times {secs:g} \times {M:g}}}{{{n_e} \times 96485}} \approx {mass:.4g}\ \mathrm{{g}}",
                                             text=f"m = I t M / (n F) ≈ {mass:.4g} g"), primary=True)
            res.add(T("Détail"), [item(latex=rf"Q = I\,t = {Qc:g}\ \mathrm{{C}}", text=f"Q = I t = {Qc:g} C"),
                                  item(latex=rf"n(e^-) = \frac{{Q}}{{F}} \approx {Qc / _FARADAY:.4g}\ \mathrm{{mol}},\quad n(\mathrm{{{metal}}}) = \frac{{n(e^-)}}{{{n_e}}} \approx {Qc / _FARADAY / n_e:.4g}\ \mathrm{{mol}}",
                                       text=f"n(e⁻) ≈ {Qc / _FARADAY:.4g} mol, n({metal}) ≈ {Qc / _FARADAY / n_e:.4g} mol")])
            res.add(T("Remarque"), note(T("Loi de Faraday, rendement de 100 % ; F ≈ 96 485 C/mol.")))
            return True
    # mass percent of an element in a compound
    m = (re.match(r"^(?:le\s+|la\s+)?(?:pourcentage\s+massique|pourcentage\s+en\s+masse|fraction\s+massique|teneur(?:\s+massique)?|pourcentage)\s+(?:en\s+|de\s+l'|du\s+|de\s+la\s+|de\s+|d')?(.+?)\s+dans\s+(?:l'|le\s+|la\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:mass\s+)?(?:percent(?:age)?|%|mass\s+fraction)\s+(?:by\s+mass\s+)?of\s+(.+?)\s+in\s+(?:the\s+)?(.+)$", t, re.I))
    if m:
        e = _element_of(m.group(1))
        sp_ = _species(m.group(2))
        if not e or not sp_:
            return False
        formula, counts = sp_
        if e not in counts:
            raise ParseError(T("%(e)s n'apparaît pas dans %(f)s.", e=e, f=formula))
        M = chem.molar_mass(counts)
        part = chem.ATOMIC_WEIGHTS[e] * counts[e]
        res.interpretation(rf"\%\,\mathrm{{{e}}}\ \text{{{T('dans')}}}\ {chem.formula_latex(formula)}", f"% {e} {T('dans')} {formula}")
        res.add(T("Pourcentage massique"), item(latex=rf"\frac{{{counts[e]} \times {chem.ATOMIC_WEIGHTS[e]:g}}}{{{M:.3f}}} \approx {100 * part / M:.2f}\,\%",
                                                text=f"{counts[e]} × {chem.ATOMIC_WEIGHTS[e]:g} / {M:.3f} ≈ {100 * part / M:.2f} %"), primary=True)
        res.add(T("Composition"), _mass_items(formula, counts))
        return True
    # Nernst equation
    if re.search(r"nernst", low):
        def num(pat):
            mm = re.search(r"(?:" + pat + r")\s*=\s*(-?\d+(?:\.\d+)?(?:e-?\d+)?)", t, re.I)
            return float(mm.group(1)) if mm else None
        E0, n, Qr = num(r"E\s*[°0º]|E\s*_?\s*0|E\s*\^?\s*°"), num(r"\bn"), num(r"\bQ")
        temps = re.search(r"T\s*=\s*(\d+(?:\.\d+)?)\s*(K|°\s*C)?", t)
        Tk = (float(temps.group(1)) + (273.15 if temps.group(2) and "C" in temps.group(2) else 0)) if temps else 298.15
        if E0 is None or n is None or Qr is None or Qr <= 0:
            raise ParseError(T("Donnez E°, n et Q, par ex. « équation de Nernst E0 = 0,34 V, n = 2, Q = 0,01 »."))
        E = E0 - _R_GAS * Tk / (n * _FARADAY) * math.log(Qr)
        res.interpretation(rf"E^\circ = {E0:g}\ \mathrm{{V}},\ n = {n:g},\ Q = {Qr:g},\ T = {Tk:g}\ \mathrm{{K}}", f"E° = {E0:g} V, n = {n:g}, Q = {Qr:g}, T = {Tk:g} K")
        res.add(T("Potentiel"), item(latex=rf"E = E^\circ - \frac{{R T}}{{n F}} \ln Q = {E0:g} - \frac{{{_R_GAS:.3f} \times {Tk:g}}}{{{n:g} \times 96485}} \ln({Qr:g}) \approx {E:.4g}\ \mathrm{{V}}",
                                     text=f"E = E° − (RT/nF) ln Q ≈ {E:.4g} V"), primary=True)
        res.add(T("À 25 °C"), item(latex=rf"E = E^\circ - \frac{{0{{,}}0592}}{{n}} \log_{{10}} Q" if pick("fr", "en") == "fr" else r"E = E^\circ - \frac{0.0592}{n} \log_{10} Q",
                                   text=pick("E = E° − (0,0592/n) log Q", "E = E° − (0.0592/n) log Q")))
        return True
    return False
