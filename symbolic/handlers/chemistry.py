"""Chemistry: molar masses, reactions, element cards, pH and concentrations."""

from __future__ import annotations

import re

import sympy as sp

from .. import chemistry as chem
from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note, _sci, tex
from .physics import _q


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
                 r"mati[eè]re\s+(?:dans|de)|how\s+many\s+moles?\s+(?:are\s+)?(?:in|of)|moles?\s+(?:in|of))\s+(?P<g>\d+(?:[.,]\d+)?)\s*"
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
    return " ".join(f"{s}{str(k).translate(_SUP)}" for s, k in occ), r"\,".join(rf"\mathrm{{{s}}}^{{{k}}}" for s, k in occ)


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
    m = re.match(r"^(?:la\s+|the\s+)?(?:concentration|molarit[eé]|molarity)(?:\s+(?P<kind>massique|molaire|mass|molar))?\s+"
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
        if m.groupdict().get("kind") in ("massique", "mass"):
            res.add(T("Concentration massique"), massic, primary=True)
            res.add(T("Concentration molaire"), molar)
        else:
            res.add(T("Concentration molaire"), molar, primary=True)
            res.add(T("Concentration massique"), massic)
        res.add(T("Données"), [_q(M, r"\mathrm{g/mol}", "g/mol", caption=T("masse molaire de %(f)s", f=f)),
                               _q(n, r"\mathrm{mol}", "mol", caption=T("quantité de matière"))])
        return True
    return False
