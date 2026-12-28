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
from ..steps.core import transpose_array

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
            # « masse molaire de l'éthanol C2H5OH », "molar mass of glucose (C6H12O6)": the formula after the name
            mf = re.match(r"^\D+?\s+\(?(?P<f>[A-Z][A-Za-z0-9·.]*(?:\([A-Za-z0-9]+\)\d*[A-Za-z0-9]*)*)\)?\s*$", m.group("s"))
            sp_ = _species(mf.group("f")) if mf else None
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
                 r"symbole(?:\s+chimique)?|(?:chemical\s+)?symbol|[eé]lectron[eé]gativit[eé]|electronegativity|isotopes?|"
                 r"propri[eé]t[eé]s|properties|"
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
    if _element_fact(ask, sym, z, name, res):
        return True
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
    if re.match(r"propri|propert", ask):
        _electronegativity_pod(sym, res)
        if sym in chem.ISOTOPES:
            res.add(T("Isotopes naturels"), _isotope_items(sym))
    return True


def _electronegativity_pod(sym, res, primary=False):
    chi = chem.ELECTRONEGATIVITY.get(sym)
    if chi is None:
        return False
    res.add(T("Électronégativité"), [item(latex=rf"\chi = {chi:.2f}", text=f"χ = {chi:.2f}", caption=T("échelle de Pauling")),
                                    note(T("Valeurs usuelles de Pauling (révision d'Allred, 1961 ; CRC Handbook) ; pour certains métaux "
                                           "elles changent avec le degré d'oxydation."))], primary=primary)
    return True


def _isotope_items(sym):
    rows = []
    for a, ab, half in chem.ISOTOPES[sym]:
        lab = rf"{{}}^{{{a}}}\mathrm{{{sym}}}"
        parts = [f"{ab.replace('.', ',') if pick('fr', 'en') == 'fr' else ab} %" if ab else T("traces")]
        if half:
            parts.append(T("radioactif, demi-vie %(t)s", t=half.replace(" a", " " + T("ans")).replace(".", "," if pick("fr", "en") == "fr" else ".")))
        else:
            parts.append(T("stable"))
        body = ", ".join(parts)
        rows.append(item(latex=rf"{lab}\colon\ \text{{{body.replace('%', chr(92) + '%')}}}", text=f"{sym}-{a}{colon()}{body}"))
    rows.append(note(T("Abondances naturelles en nombre d'atomes (compositions représentatives IUPAC/CIAAW) ; demi-vies NUBASE2020.")))
    return rows


def _element_fact(ask, sym, z, name, res):
    """« symbole chimique de l'or », « électronégativité du fluor », « isotopes du carbone »."""
    z_item = item(latex=rf"Z = {z}", text=f"Z = {z}")
    if re.search(r"symbol", ask):
        res.interpretation(rf"\text{{{name}}}", name)
        res.add(T("Symbole chimique"), item(latex=rf"\mathrm{{{sym}}}", text=sym), primary=True)
        res.add(T("Numéro atomique"), z_item)
        if sym == "Au":
            res.add(T("Origine"), note(T("Du latin aurum.")))
        return True
    if re.match(r"[eé]lectron[eé]g|electroneg", ask):
        if sym not in chem.ELECTRONEGATIVITY:
            raise ParseError(T("Pas d'électronégativité de Pauling usuelle pour %(e)s (gaz noble ou valeur non tabulée).", e=name))
        res.interpretation(rf"\text{{{name}}}\ (\mathrm{{{sym}}})", f"{name} ({sym})")
        _electronegativity_pod(sym, res, primary=True)
        res.add(T("Numéro atomique"), z_item)
        if sym == "F":
            res.add(T("Remarque"), note(T("Le fluor est l'élément le plus électronégatif.")))
        return True
    if re.match(r"isotope", ask):
        if sym not in chem.ISOTOPES:
            raise ParseError(T("Isotopes tabulés pour : %(l)s.", l=", ".join(chem.ISOTOPES)))
        res.interpretation(rf"\text{{{T('isotopes')} : {name}}}" if pick("fr", "en") == "fr" else rf"\text{{{name} isotopes}}",
                           pick(f"isotopes : {name}", f"{name} isotopes"))
        res.add(T("Isotopes naturels"), _isotope_items(sym), primary=True)
        res.add(T("Numéro atomique"), [z_item, note(T("Même nombre de protons (%(z)s), nombre de neutrons N = A − Z différent.", z=z))])
        res.add(T("Masse atomique"), item(latex=rf"{chem.ATOMIC_WEIGHTS[sym]:g}\ \mathrm{{u}}", text=f"{chem.ATOMIC_WEIGHTS[sym]:g} u",
                                          caption=T("moyenne pondérée des isotopes")))
        return True
    return False


_STRONG_ACIDS = {"HCl": 1, "HNO3": 1, "HBr": 1, "HI": 1, "HClO4": 1, "H2SO4": 2}
_STRONG_BASES = {"NaOH": 1, "KOH": 1, "LiOH": 1, "Ca(OH)2": 2, "Ba(OH)2": 2}
_WEAK = {"CH3COOH": ("acid", sp.Rational("4.76")), "HCOOH": ("acid", sp.Rational("3.75")), "HF": ("acid", sp.Rational("3.17")),
         "NH3": ("base", sp.Rational("9.25")), "HCN": ("acid", sp.Rational("9.21")), "C6H5COOH": ("acid", sp.Rational("4.20"))}
_EXTRA_SPECIES = {"acide fluorhydrique": "HF", "hydrofluoric acid": "HF", "acide formique": "HCOOH", "formic acid": "HCOOH",
                  "acide méthanoïque": "HCOOH", "acide éthanoïque": "CH3COOH", "acide bromhydrique": "HBr",
                  "acide iodhydrique": "HI", "acide perchlorique": "HClO4", "hydroxyde de calcium": "Ca(OH)2", "chaux": "Ca(OH)2",
                  "acide benzoïque": "C6H5COOH", "benzoic acid": "C6H5COOH", "acide cyanhydrique": "HCN",
                  "hydroxyde de lithium": "LiOH", "vinaigre": "CH3COOH", "vinegar": "CH3COOH",
                  "sulfate de cuivre": "CuSO4", "sulfate de cuivre ii": "CuSO4", "copper sulfate": "CuSO4", "copper(ii) sulfate": "CuSO4",
                  "permanganate de potassium": "KMnO4", "potassium permanganate": "KMnO4", "nitrate d'argent": "AgNO3",
                  "silver nitrate": "AgNO3", "chlorure de potassium": "KCl", "potassium chloride": "KCl",
                  "carbonate de sodium": "Na2CO3", "sodium carbonate": "Na2CO3", "bicarbonate de soude": "NaHCO3",
                  "baking soda": "NaHCO3", "sulfate de fer": "FeSO4", "iron sulfate": "FeSO4"}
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


_SCI_NUM = r"(\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*[-−]?\d+)?)"
_H_ION = r"\[?\s*(?:h3o\s*\+|h\s*\+|h_3o\^\+|hydronium|ions?\s+(?:h3o\+|h\+|oxonium|hydronium))\s*\]?"
_OH_ION = r"\[?\s*(?:oh\s*[-−]|hydroxyde|hydroxide|ions?\s+(?:oh-|hydroxyde))\s*\]?"


def _sci_value(text):
    t = text.replace(" ", "").replace("−", "-")
    t = re.sub(r"[×x*]10\^", "e", t)
    return float(t)


def _ph_relations(q, low, res):
    """pH ↔ [H3O+], pOH ↔ [OH-], pH + pOH = 14 (at 25 °C)."""
    has_ph = re.search(r"(?<![a-z])ph(?![a-z])", low)
    has_poh = re.search(r"(?<![a-z])poh(?![a-z])", low)
    if not (has_ph or has_poh):
        return False
    m_h = re.search(_H_ION + r"\s*(?:=|:|de|of|égale?\s+à|equal\s+to|is)?\s*" + _SCI_NUM, low)
    m_oh = re.search(_OH_ION + r"\s*(?:=|:|de|of|égale?\s+à|equal\s+to|is)?\s*" + _SCI_NUM, low)
    m_ph = re.search(r"(?<![a-z])ph\s*(?:=|:|de|of|égal\s+à|is|à|at)?\s*(\d+(?:\.\d+)?)(?![\d.]|\s*(?:mol|mmol|m\b|g/))", low)
    m_poh = re.search(r"(?<![a-z])poh\s*(?:=|:|de|of|égal\s+à|is|à|at)?\s*(\d+(?:\.\d+)?)(?![\d.])", low)
    ask_h = re.match(r"^(?:quelle\s+est\s+|what\s+is\s+|calcul\w*\s+)?(?:la\s+|the\s+)?(?:concentration\s+(?:en\s+|in\s+|of\s+)?)?" + _H_ION, low)
    ask_oh = re.match(r"^(?:quelle\s+est\s+|what\s+is\s+|calcul\w*\s+)?(?:la\s+|the\s+)?(?:concentration\s+(?:en\s+|in\s+|of\s+)?)?" + _OH_ION, low)
    ask_poh = re.match(r"^(?:quel\s+est\s+|what\s+is\s+|calcul\w*\s+)?(?:le\s+|the\s+)?poh\b", low)
    ask_ph = re.match(r"^(?:quel\s+est\s+|what\s+is\s+|calcul\w*\s+)?(?:le\s+|the\s+)?ph\b", low)
    # the known quantity
    if m_h and not ask_h:
        h = _sci_value(m_h.group(1))
        known = ("[H₃O⁺]", f"{_sci(h)[1]} mol/L")
    elif m_oh and not ask_oh:
        h = 1e-14 / _sci_value(m_oh.group(1))
        known = ("[OH⁻]", f"{_sci(_sci_value(m_oh.group(1)))[1]} mol/L")
    elif m_ph and (ask_h or ask_oh or ask_poh):
        h = 10 ** -float(m_ph.group(1))
        known = ("pH", m_ph.group(1))
    elif m_poh and (ask_h or ask_oh or ask_ph):
        h = 10 ** -(14 - float(m_poh.group(1)))
        known = ("pOH", m_poh.group(1))
    else:
        return False
    if h <= 0:
        raise ParseError(T("La concentration doit être positive."))
    ph = -math.log10(h)
    poh = 14 - ph
    oh = 1e-14 / h
    kl = {"[H₃O⁺]": r"[\mathrm{H_3O^+}]", "[OH⁻]": r"[\mathrm{OH^-}]", "pH": r"\mathrm{pH}", "pOH": r"\mathrm{pOH}"}[known[0]]
    res.interpretation(rf"{kl} = \text{{{known[1]}}}", f"{known[0]} = {known[1]}")
    rows = {
        "ph": item(latex=rf"\mathrm{{pH}} = -\log_{{10}}[\mathrm{{H_3O^+}}] \approx {_sci(round(ph, 4))[0]}",
                   text=f"pH = −log₁₀[H₃O⁺] ≈ {_sci(round(ph, 4))[1]}"),
        "poh": item(latex=rf"\mathrm{{pOH}} = 14 - \mathrm{{pH}} \approx {_sci(round(poh, 4))[0]}", text=f"pOH = 14 − pH ≈ {_sci(round(poh, 4))[1]}"),
        "h": item(latex=rf"[\mathrm{{H_3O^+}}] = 10^{{-\mathrm{{pH}}}} \approx {_sci(float(f'{h:.4g}'))[0]}\;\mathrm{{mol/L}}",
                  text=f"[H₃O⁺] = 10^(−pH) ≈ {_sci(float(f'{h:.4g}'))[1]} mol/L"),
        "oh": item(latex=rf"[\mathrm{{OH^-}}] = \frac{{K_e}}{{[\mathrm{{H_3O^+}}]}} \approx {_sci(float(f'{oh:.4g}'))[0]}\;\mathrm{{mol/L}}",
                   text=f"[OH⁻] = Ke/[H₃O⁺] ≈ {_sci(float(f'{oh:.4g}'))[1]} mol/L"),
    }
    main = "h" if ask_h else "oh" if ask_oh else "poh" if ask_poh else "ph"
    titles = {"ph": T("pH"), "poh": T("pOH"), "h": T("Concentration en ions oxonium"), "oh": T("Concentration en ions hydroxyde")}
    res.add(titles[main], rows[main], primary=True)
    res.add(T("Autres grandeurs"), [rows[k] for k in ("ph", "poh", "h", "oh") if k != main])
    nature = T("solution acide") if ph < 7 - 1e-9 else T("solution basique") if ph > 7 + 1e-9 else T("solution neutre")
    res.add(T("Remarque"), note(T("%(n)s ; relations valables à 25 °C (Ke = 10⁻¹⁴).", n=nature)))
    return True


def _mole_concentration(q, low, res):
    """« concentration de 0,2 mol dans 250 mL », "molarity of 0.2 mol in 250 mL": c = n / V."""
    m = re.match(r"^(?:quelle\s+est\s+|what\s+is\s+|calcul\w*\s+)?(?:la\s+|the\s+)?(?:concentration(?:\s+molaire)?|molarit[ée]|molarity|"
                 r"molar\s+concentration)\s+(?:de\s+|d'\s*|of\s+|pour\s+|for\s+)?(?:une\s+solution\s+(?:de\s+|contenant\s+)?|"
                 r"a\s+solution\s+(?:of\s+|with\s+|containing\s+)?)?(?P<n>\d+(?:\.\d+)?)\s*(?P<nu>mmol|mol)\s+"
                 r"(?:\S+\s+)?(?:dans|en|in|pour|for)\s+(?:un\s+volume\s+de\s+|a\s+volume\s+of\s+)?(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|m3|cm3)"
                 r"(?:\s+(?:de\s+solution|of\s+solution|d'eau|of\s+water))?\s*\??$", low)
    if not m:
        return False
    n = sp.Rational(m.group("n")) / (1000 if m.group("nu") == "mmol" else 1)
    V = sp.Rational(m.group("v")) * {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10), "l": 1,
                                     "m3": 1000, "cm3": sp.Rational(1, 1000)}[m.group("vu")]
    if V <= 0:
        raise ParseError(T("Le volume doit être positif."))
    c = n / V
    vu = {"ml": "mL", "cl": "cL", "dl": "dL", "l": "L", "m3": "m³", "cm3": "cm³"}[m.group("vu")]
    res.interpretation(rf"n = \text{{{m.group('n')} {m.group('nu')}}},\; V = \text{{{m.group('v')} {vu}}}",
                       f"n = {m.group('n')} {m.group('nu')}, V = {m.group('v')} {vu}")
    res.add(T("Concentration molaire"), item(latex=rf"c = \frac{{n}}{{V}} = \frac{{{_sci(n)[0]}}}{{{_sci(V)[0]}}} = {_sci(c)[0]}\;\mathrm{{mol/L}}",
                                             text=f"c = n / V = {_sci(n)[1]} / {_sci(V)[1]} = {_sci(c)[1]} mol/L"), primary=True)
    res.add(T("Autres unités"), [_q(c * 1000, r"\mathrm{mmol/L}", "mmol/L")])
    return True


def handle_solutions(q, res):
    low = q.lower().replace("’", "'")
    if _ph_relations(q, low, res) or _mole_concentration(q, low, res):
        return True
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
    if _prepare(q, low, res) or _mass_conc(low, res) or _ppm(low, res):
        return True
    return False


_V_U = r"(?P<v>\d+(?:\.\d+)?)\s*(?P<vu>ml|cl|dl|l|litres?|liters?)"
_C_U = r"(?P<c>\d+(?:\.\d+)?)\s*(?P<cu>mol\s*/\s*l|mol\.l-1|mmol\s*/\s*l|m(?![a-z/]))"


def _prepare(q, low, res):
    """Mass of solute to weigh: « masse de NaCl pour 250 ml à 0,1 mol/L », "how to make 250 ml of 0.1 M NaCl"."""
    m = (re.match(rf"^(?:quelle\s+)?(?:masse|mass)\s+(?:de\s+|d'\s*|of\s+)(?P<s>.+?)\s+(?:pour|for|to\s+make|needed\s+(?:for|to\s+make))\s+(?:pr[eé]parer\s+)?"
                  rf"{_V_U}\s+(?:de\s+solution\s+|of\s+solution\s+)?(?:à|a|of|at)\s+{_C_U}\s*\??$", low)
         or re.match(rf"^(?:pr[eé]parer|prepare|how\s+(?:do\s+i|to)\s+(?:make|prepare)|make)\s+{_V_U}\s+(?:de\s+|d'\s*|of\s+)?(?:(?:une\s+)?solution\s+(?:de\s+|d'\s*|of\s+))?"
                     rf"(?P<s>.+?)\s+(?:à|a|at)\s+{_C_U}\s*\??$", low)
         or re.match(rf"^(?:pr[eé]parer|prepare|how\s+(?:do\s+i|to)\s+(?:make|prepare)|make)\s+{_V_U}\s+(?:de\s+|d'\s*|of\s+)?(?:(?:une\s+)?solution\s+)?(?:à|a|at\s+)?"
                     rf"{_C_U}\s+(?:de\s+|d'\s*|of\s+)?(?P<s>.+?)(?:\s+solution)?\s*\??$", low))
    if not m:
        return False
    f = _solute(q[m.start("s"):m.end("s")])
    if not f:
        return False
    V = sp.Rational(m.group("v")) * {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10)}.get(m.group("vu"), 1)
    c = sp.Rational(m.group("c")) / (1000 if m.group("cu").startswith("mmol") else 1)
    if V <= 0 or c <= 0:
        raise ParseError(T("Le volume et la concentration doivent être positifs."))
    M = sp.Rational(str(round(chem.molar_mass(chem.parse_formula(f)), 3)))
    n = c * V
    mass = n * M
    res.interpretation(rf"{chem.formula_latex(f)},\; V = {_sci(V)[0]}\ \mathrm{{L}},\; c = {_sci(c)[0]}\ \mathrm{{mol/L}}",
                       f"{f}, V = {_sci(V)[1]} L, c = {_sci(c)[1]} mol/L")
    res.add(T("Masse à peser"), [item(latex=rf"m = c\,V\,M = {_sci(c)[0]} \times {_sci(V)[0]} \times {_sci(M)[0]} = {_sci(sp.N(mass, 15))[0]}\ \mathrm{{g}}",
                                      text=f"m = c V M = {_sci(c)[1]} × {_sci(V)[1]} × {_sci(M)[1]} = {_sci(sp.N(mass, 15))[1]} g")], primary=True)
    res.add(T("Données"), [_q(M, r"\mathrm{g/mol}", "g/mol", caption=T("masse molaire de %(f)s", f=f)),
                           _q(n, r"\mathrm{mol}", "mol", caption=T("quantité de matière"))])
    res.add(T("Mode opératoire"), note(T("Peser le solide, le dissoudre dans un peu d'eau distillée dans une fiole jaugée de %(v)s mL, "
                                         "compléter jusqu'au trait de jauge puis homogénéiser.", v=_sci(V * 1000)[1])))
    return True


def _mass_conc(low, res):
    """« concentration massique de 5 g dans 250 ml » (no solute named)."""
    m = re.match(r"^(?:la\s+|the\s+)?(?:concentration\s+massique|mass\s+concentration)\s+(?:de\s+|d'\s*|of\s+)?(?P<g>\d+(?:\.\d+)?)\s*(?P<gu>mg|kg|g)\s+"
                 r"(?:dans|in|pour|for)\s+" + _V_U + r"\s*\??$", low)
    if not m:
        return False
    g = sp.Rational(m.group("g")) * {"mg": sp.Rational(1, 1000), "kg": 1000}.get(m.group("gu"), 1)
    V = sp.Rational(m.group("v")) * {"ml": sp.Rational(1, 1000), "cl": sp.Rational(1, 100), "dl": sp.Rational(1, 10)}.get(m.group("vu"), 1)
    if V <= 0:
        raise ParseError(T("Le volume ne peut pas être nul."))
    res.interpretation(rf"m = {_sci(g)[0]}\ \mathrm{{g}},\; V = {_sci(V)[0]}\ \mathrm{{L}}", f"m = {_sci(g)[1]} g, V = {_sci(V)[1]} L")
    res.add(T("Concentration massique"), item(latex=rf"C_m = \frac{{m}}{{V}} = \frac{{{_sci(g)[0]}}}{{{_sci(V)[0]}}} = {_sci(g / V)[0]}\ \mathrm{{g/L}}",
                                              text=f"Cm = m / V = {_sci(g)[1]} / {_sci(V)[1]} = {_sci(g / V)[1]} g/L"), primary=True)
    res.add(T("Remarque"), note(T("Nommez le soluté (« 5 g de NaCl dans 250 ml ») pour avoir aussi la concentration molaire.")))
    return True


def _ppm(low, res):
    """ppm <-> mg/L in dilute aqueous solutions."""
    m = (re.match(r"^(?P<x>\d+(?:\.\d+)?)\s*(?P<u>ppm|mg\s*/\s*l|ppb|[µu]g\s*/\s*l)\s+(?:en|to|in|into)\s+(?P<t>ppm|mg\s*/\s*l|ppb|[µu]g\s*/\s*l)\s*$", low)
         or re.match(r"^(?P<u>ppm|mg\s*/\s*l|ppb|[µu]g\s*/\s*l)\s+(?:en|to|in|into)\s+(?P<t>ppm|mg\s*/\s*l|ppb|[µu]g\s*/\s*l)\s+(?P<x>\d+(?:\.\d+)?)\s*$", low))
    if not m:
        return False
    base = {"ppm": 1, "mg/l": 1, "ppb": sp.Rational(1, 1000), "µg/l": sp.Rational(1, 1000), "ug/l": sp.Rational(1, 1000)}
    u, t = re.sub(r"\s+", "", m.group("u")), re.sub(r"\s+", "", m.group("t"))
    if u == t:
        return False
    x = sp.Rational(m.group("x"))
    y = x * base[u] / base[t]
    show = {"mg/l": "mg/L", "µg/l": "µg/L", "ug/l": "µg/L"}
    res.interpretation(rf"\text{{{_sci(x)[1]} {show.get(u, u)} → {show.get(t, t)}}}", f"{_sci(x)[1]} {show.get(u, u)} → {show.get(t, t)}")
    res.add(T("Résultat"), _q(y, r"\text{" + show.get(t, t) + "}", show.get(t, t)), primary=True)
    res.add(T("Remarque"), note(T("En solution aqueuse diluée (1 L d'eau ≈ 1 kg), 1 ppm = 1 mg/L et 1 ppb = 1 µg/L ; "
                                  "pour un gaz, le ppm est une fraction en volume et ne se convertit pas ainsi.")))
    return True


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
            (c1, _, r1, p1), (c2, _, r2, p2) = cs
            ci, cf = (c1, c2) if c1 >= c2 else (c2, c1)
            pi_ = p1 if c1 >= c2 else p2
            # « dilute 50 mL of 1 M to 0.2 M », « 50 mL de solution à 1 mol/L … volume final »: the volume is the stock one
            between = q[vs[0][2] + len(vs[0][1]):pi_]
            stock = bool(re.search(r"final\s+volume|volume\s+final|to\s+what\s+volume|jusqu'?(?:à|a)\s+quel\s+volume", low)) or (
                vs[0][2] < pi_ and len(between) < 40 and re.fullmatch(r"\s*(?:of|de|d'|à|a|at)\b.*", between, re.I | re.S) is not None
                and not re.search(r"\b(?:to|jusqu|pour\s+obtenir|obtain|make|pr[ée]parer)\b", between, re.I))
            if stock:
                Vi = vs[0][0]
                Vf = ci * Vi / cf
                res.interpretation(rf"\text{{{T('dilution')}}}\colon\ c_m = {_sci(ci)[0]}\ {unit_tex},\ V_m = \text{{{vs[0][1]}}},\ c_f = {_sci(cf)[0]}\ {unit_tex}",
                                   f"{T('dilution')}{colon()}c_m = {_sci(ci)[1]} {unit_txt}, V_m = {vs[0][1]}, c_f = {_sci(cf)[1]} {unit_txt}")
                res.add(T("Formule"), law)
                res.add(T("Volume final"), [_q(Vf * 1000, r"\mathrm{mL}", "mL"),
                                            item(latex=rf"V_f = \frac{{c_m\,V_m}}{{c_f}} = \frac{{{_sci(ci)[0]} \times {_sci(Vi * 1000)[0]}}}{{{_sci(cf)[0]}}}\ \mathrm{{mL}}",
                                                 text="V_f = c_m V_m / c_f")], primary=True)
                res.add(T("Eau à ajouter"), _q((Vf - Vi) * 1000, r"\mathrm{mL}", "mL"))
                res.add(T("Facteur de dilution"), item(latex=rf"F = \frac{{c_m}}{{c_f}} = {_sci(ci / cf)[0]}", text=f"F = {_sci(ci / cf)[1]}"))
                return True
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
    """« SO4^2- », « SO4 2- », « SO42- », « SO4²⁻ » -> ('SO4', -2); « NH4+ » -> ('NH4', 1); « Fe2+ » -> ('Fe', 2); « MnO4 - » -> ('MnO4', -1).
    Without a caret or a space, the digits before the sign are the charge for a single element (Fe2+), the last digit of a run
    of two or more for a polyatomic species (SO42-), and a subscript otherwise (NH4+, MnO4-)."""
    s = text.strip().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-"))
    sign = lambda c: 1 if c == "+" else -1
    m = (re.match(r"^\s*([A-Za-z0-9()\[\]]+?)\s*\^\s*\{?\s*(\d*)\s*([+-])\s*\}?\s*$", s)
         or re.match(r"^\s*([A-Za-z0-9()\[\]]*?[A-Za-z0-9)\]])\s*\(\s*(\d*)\s*([+-])\s*\)\s*$", s)
         or re.match(r"^\s*([A-Za-z0-9()\[\]]*[A-Za-z0-9)\]])\s+(\d*)\s*([+-])\s*$", s))
    if m:
        return m.group(1), (int(m.group(2)) if m.group(2) else 1) * sign(m.group(3))
    if text.strip() != s:                                   # superscripts: the digits written as exponent are the charge
        sup = re.search(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]*)([⁺⁻])\s*$", text)
        if sup:
            k = len(sup.group(1))
            return s[:len(s) - k - 1].strip(), (int(s[len(s) - k - 1:-1]) if k else 1) * sign(s[-1])
    m = re.match(r"^\s*([A-Za-z()\[\]0-9]*?[A-Za-z)\]])(\d*)\s*([+-])\s*$", s)
    if not m:
        return s.strip(), 0
    body, digits, sg = m.groups()
    single = re.fullmatch(r"[A-Z][a-z]?", body) is not None
    if not digits:
        return body, sign(sg)
    if single and body in ("F", "Cl", "Br", "I") and sg == "-":
        return body + digits, -1                            # I3- is the triiodide ion, not I³⁻
    if single:
        return (body, int(digits) * sign(sg)) if len(digits) == 1 else (body + digits[:-1], int(digits[-1]) * sign(sg))
    if len(digits) >= 2:
        return body + digits[:-1], int(digits[-1]) * sign(sg)
    return body + digits, sign(sg)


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
        extra = [item(latex=rf"T_2 \approx {val - 273.15:.6g}\ {{}}^\circ\mathrm{{C}}", text=f"T2 ≈ {val - 273.15:.6g} °C")]
    else:
        f = (_P_UNITS if var == "P" else _V_UNITS).get(unit.lower(), 1)
        shown, unit_s, extra = val / f, unit or ("Pa" if var == "P" else "L"), []
    res.interpretation(r",\ ".join(rf"{k[0]}_{k[1]} = \text{{{vals[k][0]:g} {vals[k][1]}}}" for k in ("P1", "V1", "T1", "P2", "V2", "T2") if k in vals),
                       ", ".join(f"{k} = {vals[k][0]:g} {vals[k][1]}".strip() for k in ("P1", "V1", "T1", "P2", "V2", "T2") if k in vals))
    res.add(T("Résultat"), [item(latex=rf"{var}_2 \approx {shown:.6g}\ \text{{{unit_s}}}", text=f"{var}2 ≈ {shown:.6g} {unit_s}")] + extra, primary=True)
    res.add(law[0], [item(latex=law[1], text=law[1].replace(r"\frac{", "(").replace("}{", ")/(").replace("}", ")")),
                     note(T("Quantité de gaz constante ; températures en kelvins."))])
    return True



# ---- Nernst equation for a couple « Cu2+/Cu », « Fe3+/Fe2+ »

_COUPLE = re.compile(r"(?<![\w])([A-Z][a-z]?)\s*(\d?)\s*([+-])\s*/\s*([A-Z][a-z]?)\s*(?:(\d?)\s*([+-]))?(?![\w+-])")


def _ion_key(el, z):
    return el + ("" if z == 0 else (str(abs(z)) if abs(z) > 1 else "") + ("+" if z > 0 else "-"))


def _conc_of(t, el, z):
    """[Cu2+] = 0.01 M -> 0.01 (mol/L); also « [Cu^2+] », « [Cu²⁺] »."""
    want = _ion_key(el, z)
    for m in re.finditer(r"\[\s*([^\]]+?)\s*\]\s*(?:=|:)\s*" + _NUMF + r"\s*(mmol\s*/\s*L|mol\s*/\s*L|mol\s*\.\s*L\s*\^?\s*-1|M)?", t):
        key = m.group(1).translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-"))
        key = re.sub(r"[\s^{}]", "", key)
        key = re.sub(r"^([A-Z][a-z]?)\+(\d)$", r"\1\2+", key)
        key = re.sub(r"^([A-Z][a-z]?)1([+-])$", r"\1\2", key)
        if key == want:
            v = _flt(m.group(2))
            return v / 1000 if m.group(3) and m.group(3).lower().startswith("mmol") else v
    return None


def _nernst_couple(t, E0, Tk, res):
    m = _COUPLE.search(t)
    if not m or m.group(1) != m.group(4):
        return False
    el = m.group(1)
    z_ox = (int(m.group(2)) if m.group(2) else 1) * (1 if m.group(3) == "+" else -1)
    z_red = ((int(m.group(5)) if m.group(5) else 1) * (1 if m.group(6) == "+" else -1)) if m.group(6) else 0
    n = z_ox - z_red
    if n <= 0:
        return False
    c_ox = _conc_of(t, el, z_ox)
    c_red = _conc_of(t, el, z_red) if z_red != 0 else 1.0
    if c_ox is None or c_red is None:
        raise ParseError(T("Donnez la concentration de chaque ion du couple, par ex. « équation de Nernst Cu2+/Cu E° = 0.34 V, [Cu2+] = 0.01 M »."))
    if c_ox <= 0 or c_red <= 0:
        raise ParseError(T("Les concentrations doivent être positives."))
    ox_tex = _ion_tex(el, abs(z_ox), "+" if z_ox > 0 else "-")
    ox_txt = _ion_txt(el, abs(z_ox), "+" if z_ox > 0 else "-")
    red_tex = rf"\mathrm{{{el}}}" if z_red == 0 else _ion_tex(el, abs(z_red), "+" if z_red > 0 else "-")
    red_txt = el if z_red == 0 else _ion_txt(el, abs(z_red), "+" if z_red > 0 else "-")
    Qr = c_red / c_ox
    k = _R_GAS * Tk / (n * _FARADAY)
    E = E0 - k * math.log(Qr)
    conc_tex = rf"[{ox_tex}] = {_gt(c_ox)}\ \mathrm{{mol/L}}" + ("" if z_red == 0 else rf",\ [{red_tex}] = {_gt(c_red)}\ \mathrm{{mol/L}}")
    conc_txt = f"[{ox_txt}] = {_g(c_ox)} mol/L" + ("" if z_red == 0 else f", [{red_txt}] = {_g(c_red)} mol/L")
    res.interpretation(rf"{ox_tex}/{red_tex},\ E^\circ = {E0:g}\ \mathrm{{V}},\ {conc_tex}", f"{ox_txt}/{red_txt}, E° = {E0:g} V, {conc_txt}")
    n_tex = "" if n == 1 else str(n) + r"\,"
    res.add(T("Demi-équation"), item(latex=rf"{ox_tex} + {n_tex}e^- \rightleftharpoons {red_tex}",
                                    text=f"{ox_txt} + {'' if n == 1 else str(n) + ' '}e⁻ ⇌ {red_txt}", caption=T("n = %(n)s électron(s) échangé(s)", n=n)))
    if z_red == 0:
        f_tex = rf"E = E^\circ + \frac{{R T}}{{n F}} \ln [{ox_tex}]"
        num_tex = rf"{E0:g} + \frac{{{_R_GAS:.3f} \times {Tk:g}}}{{{n} \times 96485}} \ln({_gt(c_ox)})"
        f_txt = f"E = E° + (RT/nF) ln[{ox_txt}]"
    else:
        f_tex = rf"E = E^\circ + \frac{{R T}}{{n F}} \ln \frac{{[{ox_tex}]}}{{[{red_tex}]}}"
        num_tex = rf"{E0:g} + \frac{{{_R_GAS:.3f} \times {Tk:g}}}{{{n} \times 96485}} \ln \frac{{{_gt(c_ox)}}}{{{_gt(c_red)}}}"
        f_txt = f"E = E° + (RT/nF) ln([{ox_txt}]/[{red_txt}])"
    res.add(T("Potentiel"), [item(latex=rf"{f_tex} = {num_tex} \approx {E:.4g}\ \mathrm{{V}}", text=f"{f_txt} ≈ {E:.4g} V")], primary=True)
    dec = pick("0{,}0592", "0.0592")
    log_arg = rf"[{ox_tex}]" if z_red == 0 else rf"\frac{{[{ox_tex}]}}{{[{red_tex}]}}"
    res.add(T("À 25 °C"), item(latex=rf"E = E^\circ + \frac{{{dec}}}{{{n}}} \log_{{10}} {log_arg}",
                               text=pick("E = E° + (0,0592/n) log", "E = E° + (0.0592/n) log") + (f"[{ox_txt}]" if z_red == 0 else f"([{ox_txt}]/[{red_txt}])")))
    notes = [note(T("Quotient de réaction de la réduction Q = %(q)s.", q=f"1/[{ox_txt}]" if z_red == 0 else f"[{red_txt}]/[{ox_txt}]"))]
    if z_red == 0:
        notes.append(note(T("Le métal solide a une activité égale à 1.")))
    notes.append(note(T("T = %(t)s K ; F = 96 485 C/mol, R = 8,314 J/(mol·K).", t=f"{Tk:g}")))
    res.add(T("Remarques"), notes)
    return True


# ---- VSEPR (Gillespie) geometry of a molecule with one central atom

_VALENCE = {"H": 1, "Be": 2, "B": 3, "Al": 3, "C": 4, "Si": 4, "Ge": 4, "Sn": 4, "N": 5, "P": 5, "As": 5, "Sb": 5, "O": 6, "S": 6,
            "Se": 6, "Te": 6, "F": 7, "Cl": 7, "Br": 7, "I": 7, "Xe": 8, "Kr": 8}
_PAULING = {"H": 2.20, "Be": 1.57, "B": 2.04, "Al": 1.61, "C": 2.55, "Si": 1.90, "Ge": 2.01, "Sn": 1.96, "N": 3.04, "P": 2.19, "As": 2.18,
            "Sb": 2.05, "O": 3.44, "S": 2.58, "Se": 2.55, "Te": 2.10, "F": 3.98, "Cl": 3.16, "Br": 2.96, "I": 2.66, "Xe": 2.60, "Kr": 3.00}
_TERMINAL_BONDS = {"H": 1, "F": 1, "Cl": 1, "Br": 1, "I": 1, "O": 2, "S": 2, "Se": 2, "N": 3}
_VSEPR_SHAPES = {   # (X, E): (French, English, ideal angle)
    (1, 0): ("linéaire", "linear", "180°"), (1, 1): ("linéaire", "linear", "180°"), (1, 2): ("linéaire", "linear", "180°"), (1, 3): ("linéaire", "linear", "180°"),
    (2, 0): ("linéaire", "linear", "180°"), (3, 0): ("triangulaire plane", "trigonal planar", "120°"),
    (2, 1): ("coudée", "bent", "< 120°"), (4, 0): ("tétraédrique", "tetrahedral", "109.5°"),
    (3, 1): ("pyramidale à base triangulaire", "trigonal pyramidal", "< 109.5°"), (2, 2): ("coudée", "bent", "< 109.5°"),
    (5, 0): ("bipyramide à base triangulaire", "trigonal bipyramidal", "90° ; 120°"), (4, 1): ("en bascule (tétraèdre déformé)", "seesaw", "< 90° ; < 120°"),
    (3, 2): ("en T", "T-shaped", "< 90°"), (2, 3): ("linéaire", "linear", "180°"), (6, 0): ("octaédrique", "octahedral", "90°"),
    (5, 1): ("pyramide à base carrée", "square pyramidal", "< 90°"), (4, 2): ("plan carré", "square planar", "90°"),
}
_DOMAINS = {2: ("linéaire", "linear", "sp"), 3: ("triangulaire plane", "trigonal planar", "sp²"), 4: ("tétraédrique", "tetrahedral", "sp³"),
            5: ("bipyramide à base triangulaire", "trigonal bipyramidal", "sp³d"), 6: ("octaédrique", "octahedral", "sp³d²")}
_MEASURED_ANGLE = {"NH3": "107°", "H2O": "104.5°", "H2S": "92°", "SO2": "119°", "O3": "117°", "PCl3": "100°", "NF3": "102°",
                   "PH3": "93.5°", "H3O+": "113°", "SF4": "102° ; 173°", "ClF3": "87.5°"}
_MOLECULE_NAMES = {"eau": "H2O", "water": "H2O", "ammoniac": "NH3", "ammonia": "NH3", "methane": "CH4", "méthane": "CH4",
                   "dioxyde de carbone": "CO2", "carbon dioxide": "CO2", "dioxyde de soufre": "SO2", "sulfur dioxide": "SO2",
                   "trioxyde de soufre": "SO3", "sulfur trioxide": "SO3", "ozone": "O3", "trifluorure de bore": "BF3", "boron trifluoride": "BF3",
                   "hexafluorure de soufre": "SF6", "sulfur hexafluoride": "SF6", "pentachlorure de phosphore": "PCl5",
                   "phosphorus pentachloride": "PCl5", "tetrafluorure de xenon": "XeF4", "tétrafluorure de xénon": "XeF4",
                   "xenon tetrafluoride": "XeF4", "ion ammonium": "NH4+", "ammonium": "NH4+", "ion carbonate": "CO3^2-", "carbonate": "CO3^2-",
                   "ion nitrate": "NO3-", "nitrate": "NO3-", "ion sulfate": "SO4^2-", "sulfate": "SO4^2-", "sulfure d'hydrogene": "H2S",
                   "sulfure d'hydrogène": "H2S", "hydrogen sulfide": "H2S", "formaldehyde": "CH2O", "formaldéhyde": "CH2O", "methanal": "CH2O",
                   "méthanal": "CH2O", "ion hydronium": "H3O+", "ion oxonium": "H3O+", "hydronium": "H3O+", "phosphine": "PH3",
                   "acide cyanhydrique": "HCN", "hydrogen cyanide": "HCN"}
_VSEPR_RE = re.compile(r"vsepr|gillespie|g[eé]om[eé]trie\s+(?:mol[eé]culaire|de\s+(?:la\s+)?mol[eé]cule|spatiale)|molecular\s+(?:geometry|shape)|"
                       r"forme\s+(?:g[eé]om[eé]trique\s+)?de\s+la\s+mol[eé]cule|shape\s+of\s+(?:the\s+)?(?:molecule|ion)|hybridation|hybridi[sz]ation|"
                       r"\baxe\s+notation|notation\s+axe", re.I)


def _vsepr_charge(text):
    return _formula_charge(text)


def _vsepr(t, low, res):
    if not _VSEPR_RE.search(t) and not re.match(r"^(?:la\s+)?g[eé]om[eé]trie\s+(?:de\s+(?:l'|la\s+|le\s+)?)?(?:mol[eé]cule\s+)?[A-Z][A-Za-z0-9]*\s*(?:\^?\d*[+-])?$|"
                                                r"^(?:the\s+)?shape\s+of\s+[A-Z][A-Za-z0-9]*\s*(?:\^?\d*[+-])?$", t):
        return False
    name = next((v for k, v in sorted(_MOLECULE_NAMES.items(), key=lambda kv: -len(kv[0])) if re.search(rf"\b{re.escape(k)}\b", low)), None)
    cand = name or next((m.group(0) for m in re.finditer(r"(?<![\w])[A-Z][A-Za-z0-9()]*(?:\s*\^?\s*[\d⁰¹²³⁴⁵⁶⁷⁸⁹]*\s*[+\-⁺⁻](?![\w]))?", t)
                         if m.group(0).strip() not in ("VSEPR", "AXE", "AX", "VSEPR:")
                         and re.fullmatch(r"(?:[A-Z][a-z]?\d*)+\s*\^?\s*[\d⁰¹²³⁴⁵⁶⁷⁸⁹]*\s*[+\-⁺⁻]?", m.group(0).strip())), None)
    if cand is None:
        raise ParseError(T("Donnez la formule de la molécule, par ex. « géométrie VSEPR de NH3 »."))
    formula, charge = _vsepr_charge(cand)
    try:
        counts = chem.parse_formula(formula)
    except chem.FormulaError:
        raise ParseError(T("Formule non reconnue : %(f)s.", f=cand))
    if any(e not in _VALENCE for e in counts):
        raise ParseError(T("Le modèle VSEPR n'est proposé ici que pour les éléments des blocs s et p usuels."))
    total = sum(counts.values())
    if total == 1:
        raise ParseError(T("Il faut au moins deux atomes."))
    heavy = [e for e in counts if e != "H"]
    if len(counts) == 1:              # O3, I3-: one of the atoms is central
        central = heavy[0]
        ligands = {central: counts[central] - 1}
    else:
        singles = [e for e in heavy if counts[e] == 1]
        if not singles:
            raise ParseError(T("Plusieurs atomes centraux : le modèle VSEPR s'applique à chaque atome séparément (une molécule à un seul atome central est attendue ici)."))
        central = min(singles, key=lambda e: _PAULING[e])
        ligands = {e: k for e, k in counts.items() if e != central}
    if total == 2:
        X = 1
    else:
        X = sum(ligands.values())
    used = sum(_TERMINAL_BONDS.get(e, 1) * k for e, k in ligands.items())
    free = _VALENCE[central] - charge - used
    if free < 0:
        raise ParseError(T("Structure de Lewis inhabituelle pour %(f)s : le décompte simple des électrons ne s'applique pas.", f=cand))
    radical = free % 2 == 1
    E = (free + 1) // 2
    if (X, E) not in _VSEPR_SHAPES:
        raise ParseError(T("Plus de six domaines électroniques autour de l'atome central : non traité."))
    fr_shape, en_shape, angle = _VSEPR_SHAPES[(X, E)]
    sym = (formula + (f"^{abs(charge) if abs(charge) > 1 else ''}{'+' if charge > 0 else '-'}" if charge else ""))
    f_tex = chem.formula_latex(formula) + (rf"^{{{abs(charge) if abs(charge) > 1 else ''}{'+' if charge > 0 else '-'}}}" if charge else "")
    key = formula + ("+" if charge == 1 else "")
    res.interpretation(f_tex, sym)
    axe_tex = rf"\mathrm{{AX_{{{X}}}E_{{{E}}}}}"
    res.add(T("Géométrie"), [item(latex=rf"\text{{{pick(fr_shape, en_shape)}}}\quad ({axe_tex})", text=f"{pick(fr_shape, en_shape)} (AX{X}E{E})")], primary=True)
    steric = X + E
    det = [item(latex=axe_tex, text=f"AX{X}E{E}", caption=T("notation VSEPR : %(x)s atome(s) lié(s), %(e)s doublet(s) non liant(s)", x=X, e=E))]
    if total > 2 and steric in _DOMAINS:
        dfr, den, hyb = _DOMAINS[steric]
        det.append(note(T("%(n)s domaines électroniques : figure de répulsion %(f)s, hybridation %(h)s.", n=steric, f=pick(dfr, den), h=hyb)))
    det.append(note(T("Angle de liaison : %(a)s", a=angle.replace(".", ",") if pick(1, 0) else angle)
                    + ((pick(" (mesuré : ", " (measured: ") + (_MEASURED_ANGLE[key].replace(".", ",") if pick(1, 0) else _MEASURED_ANGLE[key]) + ")") if key in _MEASURED_ANGLE else "")))
    res.add(T("Détails"), det)
    bonds = pick(" + ", " + ").join(f"{k} × {e} ({_TERMINAL_BONDS.get(e, 1)} e⁻)" for e, k in ligands.items())
    calc_txt = T("Électrons de valence de %(c)s : %(v)s", c=central, v=_VALENCE[central]) + (pick(f", charge {charge:+d}", f", charge {charge:+d}") if charge else "") \
        + pick(" ; engagés dans les liaisons : ", "; used in bonds: ") + bonds + f" = {used}" \
        + pick(" ; doublets non liants : ", "; lone pairs: ") + f"({_VALENCE[central]}{' − ' + str(charge) if charge > 0 else (' + ' + str(-charge) if charge < 0 else '')} − {used})/2 = " \
        + (f"{free}/2 → {E}" if radical else f"{E}")
    res.add(T("Calcul"), note(calc_txt))
    symmetric = len(ligands) == 1 and (E == 0 or (X, E) in ((2, 3), (4, 2)))
    pol = T("Ion : la notion de molécule polaire ne s'applique pas directement.") if charge else \
        T("Molécule apolaire : les moments dipolaires des liaisons se compensent.") if symmetric or total == 2 and len(counts) == 1 else T("Molécule polaire.")
    notes = [note(pol)]
    if radical:
        notes.append(note(T("Nombre impair d'électrons : un électron célibataire compte comme un domaine (radical).")))
    notes.append(note(T("Modèle VSEPR (Gillespie) : les doublets liants et non liants se repoussent ; les doublets non liants referment les angles. "
                        "Liaisons doubles comptées pour O et S terminaux, triple pour N.")))
    res.add(T("Remarques"), notes)
    return True


def handle_chemistry_calc(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    if _vsepr(t, low, res):
        return True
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
            others = [e for e in chem.element_order(counts, formula) if e != u]
            terms = " + ".join((f"{counts[e]} × " if counts[e] > 1 else "") + f"({_signed_txt(states[e])})" for e in others)
            res.add(T("Calcul"), item(latex=(rf"{counts[u]}\,x + " if counts[u] > 1 else "x + ")
                                      + " + ".join((rf"{counts[e]} \times " if counts[e] > 1 else "") + rf"({_signed(states[e])})" for e in others)
                                      + rf" = {charge} \;\Rightarrow\; x = {_signed(states[u])}",
                                      text=(f"{counts[u]} x + " if counts[u] > 1 else "x + ") + f"{terms} = {charge} ⇒ x = {_signed_txt(states[u])}"))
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
        if E0 is not None and (n is None or Qr is None) and _nernst_couple(t, E0, Tk, res):
            return True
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


# ================================================================== kinetics, equilibria, solubility, thermochemistry, colligative properties

_KF_KB = {   # solvent: (Kf, Kb) in K·kg/mol, normal freezing and boiling points (°C), French and English names
    "eau": (1.86, 0.512, 0.0, 100.0, "eau", "water"), "water": (1.86, 0.512, 0.0, 100.0, "eau", "water"),
    "benzene": (5.12, 2.53, 5.5, 80.1, "benzène", "benzene"), "benzène": (5.12, 2.53, 5.5, 80.1, "benzène", "benzene"),
    "ethanol": (1.99, 1.22, -114.1, 78.4, "éthanol", "ethanol"), "éthanol": (1.99, 1.22, -114.1, 78.4, "éthanol", "ethanol"),
    "cyclohexane": (20.0, 2.79, 6.5, 80.7, "cyclohexane", "cyclohexane"),
    "camphre": (37.7, 5.61, 179.8, 207.4, "camphre", "camphor"), "camphor": (37.7, 5.61, 179.8, 207.4, "camphre", "camphor"),
}
_CATIONS = [("NH4", 1), ("Ag", 1), ("Na", 1), ("K", 1), ("Li", 1), ("Cs", 1), ("Rb", 1), ("Ca", 2), ("Ba", 2), ("Mg", 2), ("Sr", 2),
            ("Pb", 2), ("Zn", 2), ("Cu", 2), ("Ni", 2), ("Co", 2), ("Mn", 2), ("Cd", 2), ("Hg", 2), ("Sn", 2), ("Fe", 0), ("Al", 3),
            ("Cr", 3), ("Bi", 3)]
_ANIONS = [("CH3COO", 1), ("C2O4", 2), ("CrO4", 2), ("AsO4", 3), ("PO4", 3), ("SO4", 2), ("SO3", 2), ("CO3", 2), ("NO3", 1),
           ("IO3", 1), ("SCN", 1), ("OH", 1), ("CN", 1), ("Cl", 1), ("Br", 1), ("F", 1), ("I", 1), ("S", 2)]
_MOLECULAR = {"glucose": "C6H12O6", "saccharose": "C12H22O11", "sucrose": "C12H22O11", "sucre": "C12H22O11", "sugar": "C12H22O11",
              "uree": "CH4N2O", "urée": "CH4N2O", "urea": "CH4N2O", "glycerol": "C3H8O3", "glycérol": "C3H8O3"}
_SALT_NAMES = {"chlorure de sodium": "NaCl", "sodium chloride": "NaCl", "sel": "NaCl", "salt": "NaCl", "chlorure de calcium": "CaCl2",
               "calcium chloride": "CaCl2", "chlorure de potassium": "KCl", "potassium chloride": "KCl", "chlorure de magnésium": "MgCl2",
               "magnesium chloride": "MgCl2", "sulfate de sodium": "Na2SO4", "sodium sulfate": "Na2SO4",
               "chlorure d'argent": "AgCl", "silver chloride": "AgCl", "sulfate de baryum": "BaSO4", "barium sulfate": "BaSO4",
               "carbonate de calcium": "CaCO3", "calcium carbonate": "CaCO3", "fluorure de calcium": "CaF2", "calcium fluoride": "CaF2",
               "iodure de plomb": "PbI2", "lead iodide": "PbI2", "lead(ii) iodide": "PbI2", "hydroxyde de magnésium": "Mg(OH)2",
               "magnesium hydroxide": "Mg(OH)2"}
_FORMATION_H = {   # standard enthalpies of formation, kJ/mol at 298 K
    "H2O": -285.8, "H2O(l)": -285.8, "H2O(g)": -241.8, "CO2": -393.5, "CO": -110.5, "CH4": -74.8, "C2H6": -84.7, "C3H8": -103.8,
    "C4H10": -125.6, "C8H18": -250.1, "C2H4": 52.3, "C2H2": 226.7, "C6H6": 49.0, "CH3OH": -238.7, "C2H5OH": -277.7, "C2H6O": -277.7,
    "C6H12O6": -1273.3, "C12H22O11": -2226.1, "NH3": -46.1, "NO": 90.3, "NO2": 33.2, "N2O4": 9.2, "SO2": -296.8, "SO3": -395.7,
    "H2S": -20.6, "HCl": -92.3, "HF": -273.3, "NaCl": -411.2, "CaCO3": -1206.9, "CaO": -635.1, "Ca(OH)2": -986.1, "Fe2O3": -824.2,
    "Al2O3": -1675.7, "MgO": -601.7, "H2O2": -187.8, "O3": 142.7, "O2": 0.0, "H2": 0.0, "N2": 0.0, "C": 0.0, "Cl2": 0.0, "Fe": 0.0,
    "Al": 0.0, "Mg": 0.0, "S": 0.0, "Na": 0.0, "Ca": 0.0, "F2": 0.0, "Br2": 0.0, "I2": 0.0,
}
_NUMF = r"(-?\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)"


def _flt(s):
    return float(re.sub(r"(?:[×x*]\s*10\^|[eE])\s*(-?\d+)$", r"e\1", s.replace(" ", "")))


def _fq(v, unit_tex, unit_txt, caption=None):
    return _q(sp.Float(v, 15), unit_tex, unit_txt, caption)


def _g(v, d=4):
    s = f"{v:.{d}g}"
    if "e" in s:
        m, e = s.split("e")
        return f"{m} × 10^{int(e)}"
    return s


def _gt(v, d=4):
    s = f"{v:.{d}g}"
    if "e" in s:
        m, e = s.split("e")
        return rf"{m} \times 10^{{{int(e)}}}"
    return s


def _ions(formula):
    """« Ca3(PO4)2 » -> (('Ca', 3, 2), ('PO4', 2, 3)): (ion, count, charge) of a simple salt, or None."""
    for cat, zc in _CATIONS:
        mc = re.match(rf"^{cat}(\d*)(.+)$", formula)
        if not mc:
            continue
        x, rest = int(mc.group(1) or 1), mc.group(2)
        for an, za in _ANIONS:
            ma = re.fullmatch(rf"\({an}\)(\d+)|{an}(\d*)", rest)
            if ma:
                y = int(ma.group(1) or ma.group(2) or 1)
                z = zc or (y * za // x if (y * za) % x == 0 and y * za // x in (2, 3) else 0)
                if not z or x * z != y * za:
                    return None
                return (cat, x, z), (an, y, za)
    return None


def _ion_tex(ion, z, sign):
    body = re.sub(r"(\d+)", r"_{\1}", ion)
    return rf"\mathrm{{{body}}}^{{{'' if z == 1 else z}{sign}}}"


def _ion_txt(ion, z, sign):
    sup = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
    return ion + (("" if z == 1 else str(z)) + sign).translate(sup)


def _species_in(text):
    """The first chemical formula of the text (« AgCl », « Ca3(PO4)2 »), or a salt / sugar name, or None."""
    low = text.lower()
    for name, f in sorted({**_SALT_NAMES, **_MOLECULAR}.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(name)}\b", low):
            return f
    for tok in re.findall(r"(?<![\w\[])((?:[A-Z][a-z]?\d*|\([A-Za-z0-9]+\)\d*){2,})(?![\w\]])", text):
        try:
            chem.parse_formula(tok)
            return tok
        except chem.FormulaError:
            continue
    return None


def _reaction(text):
    """« N2 + 3 H2 = 2 NH3 » -> ([(1, 'N2'), (3, 'H2')], [(2, 'NH3')]), or None."""
    term = r"\d*\s*[A-Z][A-Za-z0-9()]*(?:\((?:aq|g|l|s)\))?"
    m = re.search(rf"({term}(?:\s*\+\s*{term})*)\s*(?:=|⇌|<=>|<->|->|→|⟶)\s*({term}(?:\s*\+\s*{term})*)", text)
    if not m:
        return None

    def side(s):
        out = []
        for t_ in re.split(r"\s*\+\s*", s.strip()):
            mt = re.match(r"^(\d*)\s*([A-Z][A-Za-z0-9()]*(?:\((?:aq|g|l|s)\))?)$", t_.strip())
            if not mt:
                return None
            out.append((int(mt.group(1) or 1), mt.group(2)))
        return out
    left, right = side(m.group(1)), side(m.group(2))
    return (left, right, m.span()) if left and right else None


def _side_tex(side):
    return " + ".join((f"{c}\\," if c > 1 else "") + chem.formula_latex(re.sub(r"\((?:aq|g|l|s)\)$", "", s)) for c, s in side)


def _side_txt(side):
    return " + ".join((f"{c} " if c > 1 else "") + s for c, s in side)


def _time_s(num, unit):
    u = (unit or "s").lower()
    return float(num) * (60 if u.startswith("min") else 3600 if u.startswith("h") else 86400 if u.startswith(("j", "d")) else 1)


def handle_chemistry_kinetics(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    R = _R_GAS
    temps = []
    for mm in re.finditer(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(?:°\s*C|K)(?![\w/])", t):
        v = float(mm.group(1))
        temps.append((v + 273.15 if "C" in mm.group(0) else v, mm.group(0)))
    # ---- activation energy from two rate constants, Arrhenius law
    if re.search(r"[eé]nergie\s+d'activation|activation\s+energy|arrhenius", low):
        k1 = re.search(r"\bk\s*_?1\s*=\s*" + _NUMF, t)
        k2 = re.search(r"\bk\s*_?2\s*=\s*" + _NUMF, t)
        if k1 and k2 and len(temps) >= 2:
            K1, K2 = _flt(k1.group(1)), _flt(k2.group(1))
            (T1, t1), (T2, t2) = temps[0], temps[1]
            if K1 <= 0 or K2 <= 0 or T1 == T2:
                raise ParseError(T("Il faut deux constantes positives à deux températures différentes."))
            Ea = R * math.log(K2 / K1) / (1 / T1 - 1 / T2)
            A = K1 * math.exp(Ea / (R * T1))
            res.interpretation(rf"k_1 = {_gt(K1)}\ ({t1}),\ k_2 = {_gt(K2)}\ ({t2})", f"k1 = {_g(K1)} ({t1}), k2 = {_g(K2)} ({t2})")
            res.add(T("Formule"), item(latex=r"\ln\frac{k_2}{k_1} = \frac{E_a}{R}\left(\frac{1}{T_1} - \frac{1}{T_2}\right)", text="ln(k2/k1) = (Ea/R)(1/T1 − 1/T2)",
                                       caption=T("loi d'Arrhenius à deux températures")))
            res.add(T("Énergie d'activation"), [item(latex=rf"E_a = \frac{{R \ln(k_2/k_1)}}{{1/T_1 - 1/T_2}} \approx {_gt(Ea / 1000)}\ \mathrm{{kJ/mol}}",
                                                     text=f"Ea = R ln(k2/k1) / (1/T1 − 1/T2) ≈ {_g(Ea / 1000)} kJ/mol"),
                                                _fq(Ea, r"\mathrm{J/mol}", "J/mol")], primary=True)
            res.add(T("Facteur préexponentiel"), item(latex=rf"A = k_1\,e^{{E_a/(R T_1)}} \approx {_gt(A)}", text=f"A = k1 e^(Ea/(R T1)) ≈ {_g(A)}",
                                                      caption=T("même unité que k")))
            return True
        mA = re.search(r"\bA\s*=\s*" + _NUMF, t)
        mE = re.search(r"\bE\s*_?a\s*=\s*" + _NUMF + r"\s*(kJ|J)?", t)
        if mA and mE and temps:
            A, Ea = _flt(mA.group(1)), _flt(mE.group(1)) * (1000 if (mE.group(2) or "kJ") == "kJ" else 1)
            Tk, tt = temps[0]
            k = A * math.exp(-Ea / (R * Tk))
            res.interpretation(rf"A = {_gt(A)},\ E_a = {_gt(Ea / 1000)}\ \mathrm{{kJ/mol}},\ T = {tt}", f"A = {_g(A)}, Ea = {_g(Ea / 1000)} kJ/mol, T = {tt}")
            res.add(T("Formule"), item(latex=r"k = A\,e^{-E_a/(R T)}", text="k = A e^(−Ea/(R T))", caption=T("loi d'Arrhenius")))
            res.add(T("Constante de vitesse"), item(latex=rf"k = {_gt(A)} \times e^{{-{_gt(Ea)}/({R:.3f} \times {_g(Tk, 6)})}} \approx {_gt(k)}",
                                                    text=f"k ≈ {_g(k)}", caption=T("même unité que A")), primary=True)
            res.add(T("Détail"), [item(latex=rf"\frac{{E_a}}{{R T}} \approx {_gt(Ea / (R * Tk))}", text=f"Ea/(RT) ≈ {_g(Ea / (R * Tk))}"),
                                  item(latex=rf"e^{{-E_a/(R T)}} \approx {_gt(math.exp(-Ea / (R * Tk)))}", text=f"e^(−Ea/(RT)) ≈ {_g(math.exp(-Ea / (R * Tk)))}",
                                       caption=T("fraction des collisions assez énergétiques"))])
            return True
        if re.fullmatch(r"(?:la\s+|the\s+)?(?:loi\s+d'arrhenius|[eé]quation\s+d'arrhenius|arrhenius(?:'s)?\s+(?:law|equation))", low):
            res.interpretation(r"\text{" + T("loi d'Arrhenius") + "}", T("loi d'Arrhenius"))
            res.add(T("Formule"), [item(latex=r"k = A\,e^{-E_a/(R T)}", text="k = A e^(−Ea/(R T))"),
                                   item(latex=r"\ln k = \ln A - \frac{E_a}{R}\cdot\frac{1}{T}", text="ln k = ln A − (Ea/R)(1/T)")], primary=True)
            res.add(T("Notations"), note(T("k : constante de vitesse, A : facteur préexponentiel, Ea : énergie d'activation (J/mol), R = 8,314 J/(mol·K), T : température (K).")))
            res.add(T("Remarque"), note(T("ln k est une fonction affine de 1/T : la pente du tracé d'Arrhenius vaut −Ea/R.")))
            return True
        if re.search(r"[eé]nergie\s+d'activation|activation\s+energy", low) or re.search(r"\bk\s*_?1\s*=|\bA\s*=", t):
            raise ParseError(T("Donnez deux constantes de vitesse et leurs températures, par ex. « énergie d'activation k1 = 0.01 à 300 K, k2 = 0.05 à 320 K »."))
    # ---- rate laws of order 0, 1, 2
    mo = re.search(r"(?:ordre|order)\s*(?:=\s*)?([012])\b|\b(z[eé]ro|zeroth|first|second|premier|deuxi[eè]me|un|deux)[- ](?:ordre|order)|"
                   r"d'ordre\s+(z[eé]ro|un|deux)|(premier|second|deuxi[eè]me)\s+ordre|ordre\s+(z[eé]ro|un|deux)", low)
    mk = re.search(r"\bk\s*=\s*" + _NUMF + r"\s*((?:(?:L|M|mol)[^\s,]*\s*)?(?:s|min|h)\s*(?:\^?\s*-\s*1|⁻¹)?|(?:s|min|h)\s*(?:\^?\s*-\s*1|⁻¹))?", t)
    if mo and mk and re.search(r"r[eé]action|cin[eé]tique|kinetic|demi[- ]vie|half[- ]life|concentration|\[a\]|constante\s+de\s+vitesse|loi\s+de\s+vitesse|rate\s+(?:constant|law)", low):
        word = next(g for g in mo.groups() if g)
        order = {"0": 0, "1": 1, "2": 2, "zero": 0, "zéro": 0, "zeroth": 0, "first": 1, "premier": 1, "un": 1, "second": 2, "deuxième": 2,
                 "deuxieme": 2, "deux": 2}[word]
        k = _flt(mk.group(1))
        unit = mk.group(2) or ""
        k_per = "min" if re.search(r"min", unit) else "h" if re.search(r"\bh\b|h\s*(?:\^|⁻|-)", unit) else "s"
        scale = {"s": 1, "min": 60, "h": 3600}[k_per]
        k_s = k / scale
        m0 = re.search(r"\[\s*A\s*\]\s*_?\s*0\s*=\s*" + _NUMF, t) or re.search(r"(?:concentration\s+initiale|initial\s+concentration|c\s*_?0)\s*(?:=|:|de|of)?\s*" + _NUMF, t, re.I)
        A0 = _flt(m0.group(1)) if m0 else None
        mt = re.search(r"(?:apr[eè]s|after|au\s+bout\s+de|\bt\s*=|at\s+t\s*=?)\s*(\d+(?:\.\d+)?)\s*(s|min|h|secondes?|seconds?|minutes?|heures?|hours?)\b", t, re.I)
        tt = _time_s(mt.group(1), mt.group(2)) if mt else None
        if k <= 0:
            raise ParseError(T("La constante de vitesse doit être positive."))
        parts = [f"k = {_g(k, 6)}" + (f" {unit.strip()}" if unit.strip() else "")] + ([f"[A]₀ = {_g(A0, 6)} mol/L"] if A0 is not None else []) \
            + ([f"t = {mt.group(1)} {mt.group(2)}"] if mt else [])
        res.interpretation(r"\text{" + T("réaction d'ordre %(n)s", n=order) + r"}\colon\ " + r",\ ".join(r"\text{" + p + "}" for p in parts),
                           T("réaction d'ordre %(n)s", n=order) + colon() + ", ".join(parts))
        law = {0: (r"[\mathrm{A}] = [\mathrm{A}]_0 - k\,t", "[A] = [A]₀ − k t", r"t_{1/2} = \frac{[\mathrm{A}]_0}{2k}", "t½ = [A]₀ / (2k)"),
               1: (r"[\mathrm{A}] = [\mathrm{A}]_0\,e^{-k t}", "[A] = [A]₀ e^(−k t)", r"t_{1/2} = \frac{\ln 2}{k}", "t½ = ln 2 / k"),
               2: (r"\frac{1}{[\mathrm{A}]} = \frac{1}{[\mathrm{A}]_0} + k\,t", "1/[A] = 1/[A]₀ + k t", r"t_{1/2} = \frac{1}{k\,[\mathrm{A}]_0}", "t½ = 1 / (k [A]₀)")}[order]
        res.add(T("Lois de vitesse"), [item(latex=law[0], text=law[1], caption=T("loi intégrée")), item(latex=law[2], text=law[3], caption=T("temps de demi-réaction"))])
        half = math.log(2) / k_s if order == 1 else (1 / (k_s * A0) if order == 2 and A0 else A0 / (2 * k_s) if order == 0 and A0 else None)
        conc = None
        if tt is not None and A0 is not None:
            conc = A0 * math.exp(-k_s * tt) if order == 1 else 1 / (1 / A0 + k_s * tt) if order == 2 else max(A0 - k_s * tt, 0.0)
        want_conc = conc is not None and re.search(r"concentration|\[A\]\s*(?:\(|après|after|à|at)|reste|remaining|left", low)
        half_item = _fq(half / (scale if k_per != "s" else 1), r"\mathrm{" + k_per + "}", k_per) if half is not None else None
        if want_conc or (conc is not None and half is None):
            res.add(T("Concentration à t = %(t)s", t=f"{mt.group(1)} {mt.group(2)}"), _fq(conc, r"\mathrm{mol/L}", "mol/L"), primary=True)
            if half_item:
                res.add(T("Temps de demi-réaction"), half_item)
        elif half_item:
            res.add(T("Temps de demi-réaction"), half_item, primary=True)
            if conc is not None:
                res.add(T("Concentration à t = %(t)s", t=f"{mt.group(1)} {mt.group(2)}"), _fq(conc, r"\mathrm{mol/L}", "mol/L"))
        else:
            raise ParseError(T("Donnez la concentration initiale [A]0, par ex. « [A]0 = 1 mol/L »."))
        notes = [note(T("Ordre 1 : t½ ne dépend pas de la concentration initiale.") if order == 1 else
                      T("Ordre 2 : t½ double à chaque demi-réaction (il dépend de [A]₀).") if order == 2 else
                      T("Ordre 0 : la concentration baisse linéairement jusqu'à épuisement."))]
        if conc is not None and order == 0 and conc == 0:
            notes.append(note(T("Le réactif est épuisé avant cet instant.")))
        res.add(T("Remarque"), notes)
        return True
    # ---- equilibrium: ICE table
    mK = re.search(r"\bK\s*_?c?\s*=\s*" + _NUMF, t)
    if mK and re.search(r"tableau\s+d'avancement|tableau\s+ice|\bice\b|[eé]quilibre|equilibrium", low) and _reaction(t):
        left, right, span = _reaction(re.sub(r"\[[^\]]*\]\s*_?\s*0?\s*=\s*" + _NUMF, " ", t[:mK.start()] + " " + t[mK.end():]))
        K = _flt(mK.group(1))
        c0 = {}
        for mm in re.finditer(r"\[\s*([^\]]+?)\s*\]\s*_?\s*(?:0|ini|i)\s*=\s*" + _NUMF, t):
            c0[mm.group(1).strip()] = _flt(mm.group(2))
        for mm in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:mol\s*/\s*L|M)\s+(?:de\s+|d'|of\s+)?([A-Z][A-Za-z0-9()]*)", t):
            c0.setdefault(mm.group(2), float(mm.group(1)))
        species = [s for _, s in left + right]
        if not c0:
            raise ParseError(T("Donnez les concentrations initiales, par ex. « N2 + 3 H2 = 2 NH3, K = 0.5, [N2]0 = 1, [H2]0 = 3 »."))
        miss = [s for _, s in left if s not in c0]
        if miss and all(s not in c0 for _, s in right):
            raise ParseError(T("Il manque la concentration initiale de %(s)s.", s=miss[0]))
        if K <= 0:
            raise ParseError(T("K doit être positive."))
        cr = [(nu, s, c0.get(s, 0.0)) for nu, s in left]
        cp = [(nu, s, c0.get(s, 0.0)) for nu, s in right]
        hi = min(c / nu for nu, _, c in cr)
        lo = -min(c / nu for nu, _, c in cp)
        if hi - lo <= 0:
            raise ParseError(T("Aucune évolution possible avec ces concentrations initiales."))

        def g(x):
            return sum(nu * math.log(c + nu * x) for nu, _, c in cp) - sum(nu * math.log(c - nu * x) for nu, _, c in cr) - math.log(K)
        a, b = lo, hi
        for _ in range(300):
            mid = (a + b) / 2
            if mid in (a, b):
                break
            try:
                gv = g(mid)
            except ValueError:
                gv = -math.inf if mid - lo < hi - mid else math.inf
            if gv > 0:
                b = mid
            else:
                a = mid
        x = (a + b) / 2
        eq = {s: c - nu * x for nu, s, c in cr}
        eq.update({s: c + nu * x for nu, s, c in cp})
        res.interpretation(_side_tex(left) + r" \rightleftharpoons " + _side_tex(right) + rf",\quad K = {_gt(K)}",
                           _side_txt(left) + " ⇌ " + _side_txt(right) + f", K = {_g(K)}")
        Kexpr = (r"K = \frac{" + r"\,".join(rf"[\mathrm{{{s}}}]" + (f"^{{{nu}}}" if nu > 1 else "") for nu, s, _ in cp) + "}{"
                 + r"\,".join(rf"[\mathrm{{{s}}}]" + (f"^{{{nu}}}" if nu > 1 else "") for nu, s, _ in cr) + "}")
        res.add(T("Équation"), item(latex=Kexpr + " = " + _gt(K), text=f"K = {_g(K)}", caption=T("concentrations à l'équilibre en mol/L")))

        def table(full, short=False):
            cols = [s for _, s in left + right]
            lab = (lambda t, short_t: short_t if short else r"\text{" + t + "}")
            head = r"\begin{array}{l|" + "c" * len(cols) + "}" + " & ".join([""] + [chem.formula_latex(re.sub(r"\((?:aq|g|l|s)\)$", "", s)) for s in cols]) + r" \\ \hline "
            def ch(nu, sign):
                return (f"{sign}{nu}x" if nu > 1 else f"{sign}x")
            rows = [lab(T("initial"), "t_0") + " & " + " & ".join(_g(c0.get(s, 0.0), 4) for s in cols),
                    lab(T("variation"), r"\Delta") + " & " + " & ".join([ch(nu, "-") for nu, _, _ in cr] + [ch(nu, "+") for nu, _, _ in cp]),
                    lab(T("équilibre"), r"\text{" + pick("éq.", "eq.") + "}") + " & " + " & ".join(_g(eq[s], 4 if full else 3) for s in cols)]
            return head + r" \\ ".join(rows) + r"\end{array}"
        tab = item(latex=table(True), text=pick(" ; ", "; ").join(f"[{s}]{colon()}{_g(c0.get(s, 0.0))} → {_g(eq[s])}" for s in species))
        # narrow screens: one row per species beyond three species, short row labels otherwise
        tab["narrow"] = transpose_array(table(False)) if len(species) > 3 else table(False, short=True)
        res.add(T("Tableau d'avancement"), tab)
        res.add(T("Concentrations à l'équilibre"), [item(latex=rf"x \approx {_gt(x, 5)}\ \mathrm{{mol/L}}", text=f"x ≈ {_g(x, 5)} mol/L")]
                + [_fq(eq[s], r"\mathrm{mol/L}", "mol/L", caption=f"[{s}]") for s in species], primary=True)
        if any(c == 0 for _, _, c in cp):
            msg = T("Évolution dans le sens direct (pas de produit au départ).")
        else:
            msg = T("Sens direct : le quotient initial est inférieur à K.") if x > 1e-12 else T("Sens inverse : le quotient initial dépasse K.") \
                if x < -1e-12 else T("Le mélange initial est déjà à l'équilibre.")
        res.add(T("Remarque"), note(msg))
        return True
    # ---- molar solubility from Ksp
    mks = re.search(r"\b(p?)K\s*_?s(?:p)?\s*=\s*" + _NUMF, t)
    if mks and re.search(r"solubilit|soluble|dissol", low):
        sp_ = _species_in(t[:mks.start()] + " " + t[mks.end():])
        ions = _ions(sp_) if sp_ else None
        if not ions:
            raise ParseError(T("Donnez un sel ionique simple, par ex. « solubilité de AgCl Ks = 1.8e-10 »."))
        (cat, x, zc), (an, y, za) = ions
        v = _flt(mks.group(2))
        Ksp = 10 ** (-v) if mks.group(1) else v
        s = (Ksp / (x ** x * y ** y)) ** (1 / (x + y))
        M = chem.molar_mass(chem.parse_formula(sp_))
        eq_tex = chem.formula_latex(sp_) + r" \rightleftharpoons " + (f"{x}\\," if x > 1 else "") + _ion_tex(cat, zc, "+") + " + " + (f"{y}\\," if y > 1 else "") + _ion_tex(an, za, "-")
        eq_txt = f"{sp_} ⇌ " + (f"{x} " if x > 1 else "") + _ion_txt(cat, zc, "+") + " + " + (f"{y} " if y > 1 else "") + _ion_txt(an, za, "-")
        ks_tex, ks_txt = pick("K_s", "K_{sp}"), pick("Ks", "Ksp")
        res.interpretation(eq_tex + rf",\quad {ks_tex} = {_gt(Ksp)}", eq_txt + f", {ks_txt} = {_g(Ksp)}")
        prod = (f"({x}s)^{{{x}}}" if x > 1 else "s") + r"\," + (f"({y}s)^{{{y}}}" if y > 1 else "s")
        sup = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
        coef = x ** x * y ** y
        res.add(T("Formule"), item(latex=(rf"{ks_tex} = [{_ion_tex(cat, zc, '+')}]^{{{x}}}\,[{_ion_tex(an, za, '-')}]^{{{y}}} = {prod} = " + (rf"{coef}\," if coef > 1 else "")
                                          + rf"s^{{{x + y}}}").replace("]^{1}", "]"),
                                   text=f"{ks_txt} = [{_ion_txt(cat, zc, '+')}]{str(x).translate(sup) if x > 1 else ''}[{_ion_txt(an, za, '-')}]{str(y).translate(sup) if y > 1 else ''} = "
                                        + (f"{coef} " if coef > 1 else "") + "s" + str(x + y).translate(sup)))
        res.add(T("Solubilité molaire"), _fq(s, r"\mathrm{mol/L}", "mol/L"), primary=True)
        others = [_fq(s * M, r"\mathrm{g/L}", "g/L", caption=T("solubilité massique (M = %(m)s g/mol)", m=f"{M:.2f}"))]
        if x > 1:
            others.append(_fq(x * s, r"\mathrm{mol/L}", "mol/L", caption=f"[{_ion_txt(cat, zc, '+')}] = {x} s"))
        if y > 1:
            others.append(_fq(y * s, r"\mathrm{mol/L}", "mol/L", caption=f"[{_ion_txt(an, za, '-')}] = {y} s"))
        ones = [_ion_txt(i, z, sg) for i, z, sg, k in ((cat, zc, "+", x), (an, za, "-", y)) if k == 1]
        if ones:
            others.append(note(" = ".join(f"[{i}]" for i in ones) + " = s"))
        res.add(T("Autres valeurs"), others)
        res.add(T("Remarque"), note(T("Dans l'eau pure à 25 °C ; un ion commun déjà présent diminue la solubilité.")))
        return True
    # ---- pH of a weak acid or base from Ka / pKa
    mka = re.search(r"\b(p?)K\s*_?([ab])\s*(?:=|:|de|of)?\s*" + _NUMF, t)
    mc = re.search(r"(\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*]\s*10\^)\s*-?\d+)?)\s*(mol\s*/\s*L|mol\s*\.\s*L\s*\^?\s*-1|mmol\s*/\s*L|M)(?![\w/])", t)
    if re.search(r"\bph\b", low) and mka and mc and not re.search(r"tampon|buffer|\[a-?\]|\[ah\]|m[eé]lange|mixture|titrage|titration", low):
        v = _flt(mka.group(3))
        Kx = 10 ** (-v) if mka.group(1) else v
        c = _flt(mc.group(1)) / (1000 if mc.group(2).lower().startswith("mmol") else 1)
        base = bool(re.search(r"\bbase\b|basique|ammoniac|ammonia|amine", low)) or mka.group(2) == "b"
        if c <= 0 or Kx <= 0:
            raise ParseError(T("La concentration et la constante doivent être positives."))
        Kw = 1e-14
        K = (Kw / Kx if mka.group(2) == "a" else Kx) if base else (Kx if mka.group(2) == "a" else Kw / Kx)
        x = (-K + math.sqrt(K * K + 4 * K * c)) / 2
        pH = 14 + math.log10(x) if base else -math.log10(x)
        pKa = -math.log10(Kw / K) if base else -math.log10(K)
        what = T("base faible") if base else T("acide faible")
        res.interpretation(rf"\text{{{what}}}\colon\ c = {_gt(c)}\ \mathrm{{mol/L}},\ " + (rf"\mathrm{{p}}K_{mka.group(2)} = {_gt(v)}" if mka.group(1) else rf"K_{mka.group(2)} = {_gt(v)}"),
                           f"{what}{colon()}c = {_g(c)} mol/L, " + (f"pK{mka.group(2)} = {_g(v)}" if mka.group(1) else f"K{mka.group(2)} = {_g(v)}"))
        res.add(T("Formule"), item(latex=(r"K_b = \frac{x^2}{c - x},\quad x = [\mathrm{OH^-}],\quad \mathrm{pH} = 14 + \log_{10} x" if base else
                                          r"K_a = \frac{x^2}{c - x},\quad x = [\mathrm{H_3O^+}],\quad \mathrm{pH} = -\log_{10} x"),
                                   text="Kb = x²/(c − x), pH = 14 + log₁₀ x" if base else "Ka = x²/(c − x), pH = −log₁₀ x"))
        res.add(T("pH"), _fq(pH, "", ""), primary=True)
        approx = 7 + (pKa + math.log10(c)) / 2 if base else (pKa - math.log10(c)) / 2
        alpha = x / c
        res.add(T("Détail"), [_fq(x, r"\mathrm{mol/L}", "mol/L", caption="[OH⁻]" if base else "[H₃O⁺]"),
                              _fq(100 * alpha, r"\%", "%", caption=T("taux de dissociation")),
                              item(latex=(r"\mathrm{pH} \approx 7 + \tfrac{1}{2}(\mathrm{p}K_a + \log_{10} c)" if base else r"\mathrm{pH} \approx \tfrac{1}{2}(\mathrm{p}K_a - \log_{10} c)")
                                   + rf" = {_gt(approx)}", text=(f"pH ≈ 7 + ½(pKa + log c) = {_g(approx)}" if base else f"pH ≈ ½(pKa − log c) = {_g(approx)}"),
                                   caption=T("approximation de la faible dissociation") + (pick(" (valable ici)", " (valid here)") if alpha < 0.05 else pick(" (médiocre ici)", " (poor here)")))])
        return True
    # ---- Gibbs free energy
    mh = re.search(r"(?:Δ\s*r?\s*H\s*°?|delta\s*H|enthalpie(?!\s+libre)|enthalpy)\s*(?:=|:|de|of)?\s*" + _NUMF + r"\s*(kJ|J)?", t, re.I)
    ms = re.search(r"(?:Δ\s*r?\s*S\s*°?|delta\s*S|entropie|entropy)\s*(?:=|:|de|of)?\s*" + _NUMF + r"\s*(kJ|J)?", t, re.I)
    if re.search(r"enthalpie\s+libre|free\s+energy|Δ\s*g\b|delta\s*g\b", low) or (re.search(r"gibbs|spontan", low) and mh and ms):
        if not (mh and ms):
            raise ParseError(T("Donnez ΔH et ΔS, par ex. « enthalpie libre ΔH = -100 kJ/mol, ΔS = -200 J/K/mol à 298 K »."))
        dH = _flt(mh.group(1)) * (1 if (mh.group(2) or "kJ") == "kJ" else 1e-3)
        dS = _flt(ms.group(1)) * (1e-3 if (ms.group(2) or "J") == "J" else 1)
        Tk, tt = temps[0] if temps else (298.15, None)
        dG = dH - Tk * dS
        res.interpretation(rf"\Delta H = {_gt(dH)}\ \mathrm{{kJ/mol}},\ \Delta S = {_gt(dS * 1000)}\ \mathrm{{J\,K^{{-1}}\,mol^{{-1}}}},\ T = {_gt(Tk, 6)}\ \mathrm{{K}}",
                           f"ΔH = {_g(dH)} kJ/mol, ΔS = {_g(dS * 1000)} J/(K·mol), T = {_g(Tk, 6)} K")
        res.add(T("Formule"), item(latex=r"\Delta G = \Delta H - T\,\Delta S", text="ΔG = ΔH − T ΔS"))
        res.add(T("Enthalpie libre"), item(latex=rf"\Delta G = {_gt(dH)} - {_gt(Tk, 6)} \times ({_gt(dS, 4)}) \approx {_gt(dG)}\ \mathrm{{kJ/mol}}",
                                           text=f"ΔG = {_g(dH)} − {_g(Tk, 6)} × ({_g(dS, 4)}) ≈ {_g(dG)} kJ/mol"), primary=True)
        notes = [note(T("ΔG < 0 : réaction spontanée (thermodynamiquement favorisée) à cette température.") if dG < 0 else
                      T("ΔG > 0 : réaction non spontanée à cette température.") if dG > 0 else T("ΔG = 0 : équilibre."))]
        if dS != 0 and dH / dS > 0:
            Tc = dH / dS
            notes.append(note(T("Changement de signe à T = ΔH/ΔS ≈ %(t)s K : spontanée en dessous.", t=_g(Tc, 4)) if dH < 0 else
                              T("Changement de signe à T = ΔH/ΔS ≈ %(t)s K : spontanée au-dessus.", t=_g(Tc, 4))))
        elif dH < 0 and dS > 0:
            notes.append(note(T("ΔH < 0 et ΔS > 0 : spontanée à toute température.")))
        elif dH > 0 and dS < 0:
            notes.append(note(T("ΔH > 0 et ΔS < 0 : jamais spontanée.")))
        res.add(T("Spontanéité"), notes)
        Kc = -dG * 1000 / (R * Tk)
        res.add(T("Constante d'équilibre"), item(latex=rf"K = e^{{-\Delta G/(R T)}} \approx {_gt(math.exp(Kc)) if Kc < 700 else r'e^{' + _gt(Kc) + '}'}",
                                                 text=f"K = e^(−ΔG/RT) ≈ {_g(math.exp(Kc)) if Kc < 700 else 'e^' + _g(Kc)}"))
        if tt is None:
            res.add(T("Remarque"), note(T("Température non précisée : 298,15 K (25 °C).")))
        return True
    # ---- Hess's law, reaction enthalpy from enthalpies of formation
    if re.search(r"\bhess\b|enthalpie\s+(?:standard\s+)?(?:de\s+)?(?:la\s+)?(?:r[eé]action|combustion)|enthalpy\s+of\s+(?:the\s+)?(?:reaction|combustion)|"
                 r"(?:reaction|combustion)\s+enthalpy|heat\s+of\s+(?:reaction|combustion)|Δ\s*r\s*H", low):
        rx = _reaction(t)
        mcomb = re.search(r"combustion\s+(?:de\s+(?:l'|la\s+)?|du\s+|d'|of\s+(?:the\s+)?)?([A-Z][A-Za-z0-9()]*|[a-zéè]+)", t)
        if not rx and mcomb:
            fuel = mcomb.group(1)
            fuel = {"méthane": "CH4", "methane": "CH4", "éthane": "C2H6", "ethane": "C2H6", "propane": "C3H8", "butane": "C4H10",
                    "octane": "C8H18", "éthanol": "C2H5OH", "ethanol": "C2H5OH", "méthanol": "CH3OH", "methanol": "CH3OH",
                    "glucose": "C6H12O6", "hydrogène": "H2", "hydrogen": "H2", "carbone": "C", "carbon": "C", "benzène": "C6H6",
                    "benzene": "C6H6", "acétylène": "C2H2", "acetylene": "C2H2", "éthylène": "C2H4", "ethylene": "C2H4"}.get(fuel.lower(), fuel)
            try:
                cnt = chem.parse_formula(fuel)
            except chem.FormulaError:
                cnt = None
            if cnt and set(cnt) <= {"C", "H", "O"}:
                prods = (["CO2"] if cnt.get("C") else []) + (["H2O"] if cnt.get("H") else [])
                coeffs, _ = chem.balance([fuel, "O2"], prods)
                if coeffs:
                    left = [(coeffs[0], fuel), (coeffs[1], "O2")]
                    right = [(c_, s_) for c_, s_ in zip(coeffs[2:], prods)]
                    rx = (left, right, None)
        if not rx:
            res.interpretation(r"\text{" + T("loi de Hess") + "}", T("loi de Hess"))
            res.add(T("Énoncé"), note(T("L'enthalpie de réaction ne dépend que des états initial et final, pas du chemin suivi : on peut additionner les équations (et leurs ΔH) d'un cycle.")), primary=True)
            res.add(T("Formule"), item(latex=r"\Delta_r H^\circ = \sum \nu_i\,\Delta_f H^\circ(\text{" + T("produits") + r"}) - \sum \nu_j\,\Delta_f H^\circ(\text{" + T("réactifs") + "})",
                                       text=T("ΔrH° = Σ ν ΔfH°(produits) − Σ ν ΔfH°(réactifs)")))
            res.add(T("Règles"), note(T("Inverser une équation change le signe de ΔH ; multiplier une équation multiplie ΔH ; ΔfH° = 0 pour un corps simple dans son état standard.")))
            res.add(T("Exemple"), note(T("« enthalpie de réaction CH4 + 2 O2 -> CO2 + 2 H2O » ou « enthalpie de combustion du propane »")))
            return True
        left, right, _ = rx
        user = {mm.group(1): _flt(mm.group(2)) for mm in re.finditer(r"Δ\s*f\s*H\s*°?\s*\(?\s*([A-Z][A-Za-z0-9()]*?)\s*\)?\s*=\s*" + _NUMF, t)}
        def dfh(s):
            key = s if s in user else re.sub(r"\((?:aq|l|s)\)$", "", s)
            v = user.get(s, user.get(key, _FORMATION_H.get(s, _FORMATION_H.get(key))))
            if v is None:
                raise ParseError(T("Enthalpie de formation inconnue pour %(s)s : donnez-la, par ex. « ΔfH(%(s)s) = -100 ».", s=s))
            return v
        try:
            if chem.balance([s for _, s in left], [s for _, s in right])[0] is None:
                pass
        except chem.FormulaError:
            return False
        sp_ = sum(c_ * dfh(s_) for c_, s_ in right)
        sr = sum(c_ * dfh(s_) for c_, s_ in left)
        dH = sp_ - sr
        res.interpretation(_side_tex(left) + r" \longrightarrow " + _side_tex(right), _side_txt(left) + " → " + _side_txt(right))
        res.add(T("Formule"), item(latex=r"\Delta_r H^\circ = \sum \nu\,\Delta_f H^\circ(\text{" + T("produits") + r"}) - \sum \nu\,\Delta_f H^\circ(\text{" + T("réactifs") + "})",
                                   text=T("ΔrH° = Σ ν ΔfH°(produits) − Σ ν ΔfH°(réactifs)"), caption=T("loi de Hess")))
        def terms(side):
            return " + ".join((f"{c_} \\times " if c_ > 1 else "") + f"({dfh(s_):g})" for c_, s_ in side)
        res.add(T("Enthalpie de réaction"), item(latex=rf"\Delta_r H^\circ = [{terms(right)}] - [{terms(left)}] \approx {dH:.1f}\ \mathrm{{kJ/mol}}",
                                                 text=f"ΔrH° = [{terms(right).replace(chr(92) + 'times', '×')}] − [{terms(left).replace(chr(92) + 'times', '×')}] ≈ {dH:.1f} kJ/mol"),
                primary=True)
        res.add(T("Données"), item(latex=r",\; ".join(rf"{chem.formula_latex(re.sub(r'[(](?:aq|g|l|s)[)]$', '', s_))} : {dfh(s_):g}" for s_ in dict.fromkeys(s for _, s in left + right)),
                                   text=", ".join(f"{s_}{colon()}{dfh(s_):g}" for s_ in dict.fromkeys(s for _, s in left + right)),
                                   caption=T("ΔfH° en kJ/mol à 298 K (eau liquide)")))
        res.add(T("Remarque"), note(T("Réaction exothermique (ΔrH° < 0).") if dH < 0 else T("Réaction endothermique (ΔrH° > 0).")))
        return True
    # ---- colligative properties
    kind = "eb" if re.search(r"[eé]bullio|point\s+d'[eé]bullition|boiling[- ]point|temp[eé]rature\s+d'[eé]bullition", low) else \
        "cr" if re.search(r"cryoscop|point\s+de\s+(?:cong[eé]lation|fusion)|freezing[- ]point|temp[eé]rature\s+de\s+cong[eé]lation", low) else \
        "os" if re.search(r"osmoti|osmose", low) else None
    if kind and re.search(r"[eé]l[eé]vation|abaissement|depression|elevation|lowering|raising|osmoti|osmose|cryoscop|[eé]bullioscop|\bmol", low):
        solv_key = next((k for k in sorted(_KF_KB, key=len, reverse=True) if re.search(rf"\b{k}\b", low) and k not in ("ethanol", "éthanol") or
                         re.search(rf"(?:dans|in)\s+(?:\d+(?:\.\d+)?\s*k?g\s+(?:de\s+|d'|of\s+)?)?(?:l')?{k}\b", low)), None)
        Kf, Kb, Tf0, Tb0, sfr, sen = _KF_KB[solv_key or "eau"]
        solute = _species_in(re.sub(r"\b(?:eau|water)\b", " ", t))
        mi = re.search(r"\bi\s*=\s*(\d+(?:\.\d+)?)", t)
        if mi:
            i_, i_src = float(mi.group(1)), None
        elif solute and _ions(solute):
            (cat, x, _), (an, y, _) = _ions(solute)
            i_, i_src = x + y, T("%(s)s se dissocie en %(n)s ions (i = %(n)s).", s=solute, n=x + y)
        else:
            i_, i_src = 1.0, (T("Soluté moléculaire, non dissocié (i = 1).") if solute else T("Soluté non dissocié supposé (i = 1)."))
        Rl = 0.082057
        if kind == "os":
            mcm = re.search(_NUMF + r"\s*(mol\s*/\s*L|mol\s*\.\s*L\s*\^?\s*-1|mmol\s*/\s*L|M)(?![\w/])", t)
            if not mcm:
                raise ParseError(T("Donnez la concentration, par ex. « pression osmotique 0.1 mol/L à 298 K »."))
            c = _flt(mcm.group(1)) / (1000 if mcm.group(2).lower().startswith("mmol") else 1)
            Tk, tt = temps[0] if temps else (298.15, None)
            pi_ = i_ * c * 1000 * R * Tk
            res.interpretation(rf"\text{{{T('pression osmotique')}}}\colon\ c = {_gt(c)}\ \mathrm{{mol/L}},\ T = {_gt(Tk, 6)}\ \mathrm{{K}},\ i = {_g(i_)}",
                               f"{T('pression osmotique')}{colon()}c = {_g(c)} mol/L, T = {_g(Tk, 6)} K, i = {_g(i_)}")
            res.add(T("Formule"), item(latex=r"\Pi = i\,c\,R\,T", text="Π = i c R T", caption=T("loi de van 't Hoff, c en mol/m³")))
            res.add(T("Pression osmotique"), [_fq(pi_, r"\mathrm{Pa}", "Pa"), _fq(pi_ / 1e5, r"\mathrm{bar}", "bar"), _fq(pi_ / 101325, r"\mathrm{atm}", "atm")], primary=True)
            res.add(T("Remarques"), ([note(i_src)] if i_src else []) + ([note(T("Température non précisée : 298,15 K (25 °C)."))] if tt is None else []))
            return True
        mb = re.search(_NUMF + r"\s*(?:mol\s*/\s*kg|mol\s*\.\s*kg\s*\^?\s*-1|molal|m\b)", t)
        if mb:
            b = _flt(mb.group(1))
            b_raw = f"b = {_g(b)} mol/kg"
        else:
            mn = re.search(_NUMF + r"\s*(mol|mmol|g)\b", t)
            mk_ = re.search(r"(?:dans|in|pour|for)\s+" + _NUMF + r"\s*(kg|g)\b", t)
            if not (mn and mk_):
                raise ParseError(T("Donnez la molalité (mol/kg) ou la quantité de soluté et la masse de solvant, par ex. « 1 mol de NaCl dans 1 kg d'eau »."))
            n_ = _flt(mn.group(1))
            if mn.group(2) == "g":
                if not solute:
                    raise ParseError(T("Précisez le soluté pour convertir sa masse en moles."))
                n_ /= chem.molar_mass(chem.parse_formula(solute))
            elif mn.group(2) == "mmol":
                n_ /= 1000
            mass = _flt(mk_.group(1)) / (1000 if mk_.group(2) == "g" else 1)
            b = n_ / mass
            b_raw = f"b = {_g(n_)} mol / {_g(mass)} kg = {_g(b)} mol/kg"
        Kc = Kb if kind == "eb" else Kf
        dT = i_ * Kc * b
        label = T("élévation du point d'ébullition") if kind == "eb" else T("abaissement du point de congélation")
        res.interpretation(rf"\text{{{label}}}\colon\ \text{{{b_raw}}},\ i = {_g(i_)}\ (\text{{{pick(sfr, sen)}}})",
                           f"{label}{colon()}{b_raw}, i = {_g(i_)} ({pick(sfr, sen)})")
        res.add(T("Formule"), item(latex=(r"\Delta T_{eb} = i\,K_{eb}\,b" if kind == "eb" else r"\Delta T_{f} = i\,K_{f}\,b") if pick("fr", "en") == "fr" else
                                   (r"\Delta T_b = i\,K_b\,b" if kind == "eb" else r"\Delta T_f = i\,K_f\,b"),
                                   text="ΔT = i K b", caption=T("b : molalité (mol de soluté par kg de solvant)")))
        res.add(T("Variation de température"), item(latex=rf"\Delta T = {_g(i_)} \times {Kc:g} \times {_gt(b)} \approx {_gt(dT)}\ \mathrm{{K}}",
                                                    text=f"ΔT = {_g(i_)} × {Kc:g} × {_g(b)} ≈ {_g(dT)} K"), primary=True)
        newT = Tb0 + dT if kind == "eb" else Tf0 - dT
        res.add(T("Nouvelle température"), [_fq(newT, r"^\circ\mathrm{C}", "°C", caption=T("ébullition commençante") if kind == "eb" else T("début de congélation")),
                                            note(T("K = %(k)s K·kg/mol (%(s)s).", k=f"{Kc:g}", s=pick(sfr, sen)))] + ([note(i_src)] if i_src else []))
        return True
    return False
