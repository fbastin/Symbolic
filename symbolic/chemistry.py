"""Chemical formulas: standard atomic weights, molar masses, and balancing reactions.

Atomic weights are the IUPAC abridged standard values (conventional values for the elements
that have an interval). For elements without a stable isotope, the mass number of the
longest-lived isotope is given; those are marked as such in ``RADIOACTIVE``.
"""

from __future__ import annotations

import re

ATOMIC_WEIGHTS = {
    "H": 1.008, "He": 4.0026, "Li": 6.94, "Be": 9.0122, "B": 10.81, "C": 12.011, "N": 14.007, "O": 15.999,
    "F": 18.998, "Ne": 20.180, "Na": 22.990, "Mg": 24.305, "Al": 26.982, "Si": 28.085, "P": 30.974, "S": 32.06,
    "Cl": 35.45, "Ar": 39.95, "K": 39.098, "Ca": 40.078, "Sc": 44.956, "Ti": 47.867, "V": 50.942, "Cr": 51.996,
    "Mn": 54.938, "Fe": 55.845, "Co": 58.933, "Ni": 58.693, "Cu": 63.546, "Zn": 65.38, "Ga": 69.723, "Ge": 72.630,
    "As": 74.922, "Se": 78.971, "Br": 79.904, "Kr": 83.798, "Rb": 85.468, "Sr": 87.62, "Y": 88.906, "Zr": 91.224,
    "Nb": 92.906, "Mo": 95.95, "Tc": 98, "Ru": 101.07, "Rh": 102.91, "Pd": 106.42, "Ag": 107.87, "Cd": 112.41,
    "In": 114.82, "Sn": 118.71, "Sb": 121.76, "Te": 127.60, "I": 126.90, "Xe": 131.29, "Cs": 132.91, "Ba": 137.33,
    "La": 138.91, "Ce": 140.12, "Pr": 140.91, "Nd": 144.24, "Pm": 145, "Sm": 150.36, "Eu": 151.96, "Gd": 157.25,
    "Tb": 158.93, "Dy": 162.50, "Ho": 164.93, "Er": 167.26, "Tm": 168.93, "Yb": 173.05, "Lu": 174.97, "Hf": 178.49,
    "Ta": 180.95, "W": 183.84, "Re": 186.21, "Os": 190.23, "Ir": 192.22, "Pt": 195.08, "Au": 196.97, "Hg": 200.59,
    "Tl": 204.38, "Pb": 207.2, "Bi": 208.98, "Po": 209, "At": 210, "Rn": 222, "Fr": 223, "Ra": 226, "Ac": 227,
    "Th": 232.04, "Pa": 231.04, "U": 238.03, "Np": 237, "Pu": 244, "Am": 243, "Cm": 247, "Bk": 247, "Cf": 251,
    "Es": 252, "Fm": 257, "Md": 258, "No": 259,
}
RADIOACTIVE = {"Tc", "Pm", "Po", "At", "Rn", "Fr", "Ra", "Ac", "Np", "Pu", "Am", "Cm", "Bk", "Cf", "Es", "Fm", "Md", "No"}

# common names (French and English) -> formula
NAMES = {
    "eau": "H2O", "water": "H2O", "sel": "NaCl", "sel de table": "NaCl", "table salt": "NaCl", "salt": "NaCl",
    "chlorure de sodium": "NaCl", "sodium chloride": "NaCl", "glucose": "C6H12O6", "fructose": "C6H12O6",
    "saccharose": "C12H22O11", "sucrose": "C12H22O11", "sucre": "C12H22O11", "sugar": "C12H22O11",
    "éthanol": "C2H5OH", "ethanol": "C2H5OH", "alcool": "C2H5OH", "méthanol": "CH3OH", "methanol": "CH3OH",
    "dioxyde de carbone": "CO2", "carbon dioxide": "CO2", "monoxyde de carbone": "CO", "carbon monoxide": "CO",
    "méthane": "CH4", "methane": "CH4", "éthane": "C2H6", "ethane": "C2H6", "propane": "C3H8", "butane": "C4H10",
    "octane": "C8H18", "benzène": "C6H6", "benzene": "C6H6", "ammoniac": "NH3", "ammonia": "NH3",
    "acide sulfurique": "H2SO4", "sulfuric acid": "H2SO4", "acide chlorhydrique": "HCl", "hydrochloric acid": "HCl",
    "acide nitrique": "HNO3", "nitric acid": "HNO3", "acide acétique": "CH3COOH", "acetic acid": "CH3COOH",
    "acide phosphorique": "H3PO4", "phosphoric acid": "H3PO4", "soude": "NaOH", "hydroxyde de sodium": "NaOH",
    "sodium hydroxide": "NaOH", "potasse": "KOH", "hydroxyde de potassium": "KOH", "potassium hydroxide": "KOH",
    "carbonate de calcium": "CaCO3", "calcium carbonate": "CaCO3", "calcaire": "CaCO3",
    "bicarbonate de sodium": "NaHCO3", "sodium bicarbonate": "NaHCO3", "baking soda": "NaHCO3",
    "dioxygène": "O2", "oxygène": "O2", "oxygen": "O2", "diazote": "N2", "azote": "N2", "nitrogen": "N2",
    "dihydrogène": "H2", "hydrogène": "H2", "hydrogen": "H2", "ozone": "O3", "dichlore": "Cl2", "chlore": "Cl2",
    "chlorine": "Cl2", "caféine": "C8H10N4O2", "caffeine": "C8H10N4O2", "aspirine": "C9H8O4", "aspirin": "C9H8O4",
    "paracétamol": "C8H9NO2", "paracetamol": "C8H9NO2", "acetaminophen": "C8H9NO2", "urée": "CH4N2O", "urea": "CH4N2O",
    "peroxyde d'hydrogène": "H2O2", "eau oxygénée": "H2O2", "hydrogen peroxide": "H2O2", "rouille": "Fe2O3",
    "oxyde de fer": "Fe2O3", "rust": "Fe2O3", "silice": "SiO2", "silica": "SiO2", "quartz": "SiO2",
}

# Elements by name: gases that are diatomic in nature keep their molecular formula above (O2, N2, H2, Cl2).
ELEMENT_NAMES = {
    "hélium": "He", "helium": "He", "lithium": "Li", "béryllium": "Be", "beryllium": "Be", "bore": "B", "boron": "B",
    "carbone": "C", "carbon": "C", "fluor": "F2", "fluorine": "F2", "néon": "Ne", "neon": "Ne", "sodium": "Na",
    "magnésium": "Mg", "magnesium": "Mg", "aluminium": "Al", "aluminum": "Al", "silicium": "Si", "silicon": "Si",
    "phosphore": "P", "phosphorus": "P", "soufre": "S", "sulfur": "S", "sulphur": "S", "argon": "Ar",
    "potassium": "K", "calcium": "Ca", "titane": "Ti", "titanium": "Ti", "chrome": "Cr", "chromium": "Cr",
    "manganèse": "Mn", "manganese": "Mn", "fer": "Fe", "iron": "Fe", "cobalt": "Co", "nickel": "Ni",
    "cuivre": "Cu", "copper": "Cu", "zinc": "Zn", "brome": "Br2", "bromine": "Br2", "krypton": "Kr",
    "strontium": "Sr", "argent": "Ag", "silver": "Ag", "étain": "Sn", "tin": "Sn", "iode": "I2", "iodine": "I2",
    "xénon": "Xe", "xenon": "Xe", "césium": "Cs", "cesium": "Cs", "caesium": "Cs", "baryum": "Ba", "barium": "Ba",
    "tungstène": "W", "tungsten": "W", "platine": "Pt", "platinum": "Pt", "or": "Au", "gold": "Au",
    "mercure": "Hg", "mercury": "Hg", "plomb": "Pb", "lead": "Pb", "bismuth": "Bi", "polonium": "Po",
    "radon": "Rn", "radium": "Ra", "thorium": "Th", "uranium": "U", "plutonium": "Pu",
}
NAMES.update({k: v for k, v in ELEMENT_NAMES.items() if k not in NAMES})


class FormulaError(ValueError):
    pass


_TOKEN = re.compile(r"([A-Z][a-z]?)|(\d+)|([(\[{])|([)\]}])|([·.*•])|(\s+)")


def parse_formula(text: str) -> dict[str, int]:
    """'Ca(OH)2' -> {'Ca': 1, 'O': 2, 'H': 2}; hydrates 'CuSO4·5H2O' are supported. Charges are ignored."""
    s = re.sub(r"\^?\s*\d*[+-]$", "", text.strip())
    if not s or not re.fullmatch(r"[A-Za-z0-9()\[\]{}·.*•\s]+", s):
        raise FormulaError(text)
    parts = re.split(r"[·.*•]", s)
    total: dict[str, int] = {}
    for k, part in enumerate(parts):
        part = part.strip()
        mult = 1
        if k > 0:
            m = re.match(r"^(\d+)\s*", part)
            if m:
                mult, part = int(m.group(1)), part[m.end():]
        for el, n in _parse_group(part).items():
            total[el] = total.get(el, 0) + n * mult
    if not total:
        raise FormulaError(text)
    return total


def _parse_group(s: str) -> dict[str, int]:
    stack: list[dict[str, int]] = [{}]
    pos = 0
    while pos < len(s):
        m = _TOKEN.match(s, pos)
        if not m:
            raise FormulaError(s)
        pos = m.end()
        el, num, opening, closing, _dot, _ws = m.groups()
        if el:
            if el not in ATOMIC_WEIGHTS:
                raise FormulaError(el)
            n = 1
            m2 = re.match(r"\d+", s[pos:])
            if m2:
                n, pos = int(m2.group(0)), pos + m2.end()
            stack[-1][el] = stack[-1].get(el, 0) + n
        elif opening:
            stack.append({})
        elif closing:
            if len(stack) < 2:
                raise FormulaError(s)
            group = stack.pop()
            n = 1
            m2 = re.match(r"\d+", s[pos:])
            if m2:
                n, pos = int(m2.group(0)), pos + m2.end()
            for e, c in group.items():
                stack[-1][e] = stack[-1].get(e, 0) + c * n
        elif num:
            raise FormulaError(s)
    if len(stack) != 1:
        raise FormulaError(s)
    return stack[0]


def molar_mass(counts: dict[str, int]) -> float:
    return sum(ATOMIC_WEIGHTS[e] * n for e, n in counts.items())


def formula_latex(text: str) -> str:
    """'Ca(OH)2' -> \\mathrm{Ca(OH)_{2}}, 'CuSO4·5H2O' -> \\mathrm{CuSO_{4} \\cdot 5H_{2}O}."""
    s = re.sub(r"\s+", "", text)
    s = re.sub(r"[·.*•](\d*)", lambda m: r"\cdot " + m.group(1), s)
    s = re.sub(r"(?<=[A-Za-z)\]}])(\d+)", r"_{\1}", s)
    return r"\mathrm{" + s + "}"


def element_order(counts: dict[str, int], text: str) -> list[str]:
    """Elements in the order they first appear in the formula."""
    seen = []
    for m in re.finditer(r"[A-Z][a-z]?", text):
        if m.group(0) in counts and m.group(0) not in seen:
            seen.append(m.group(0))
    return seen


def split_reaction(text: str):
    """'2H2 + O2 -> H2O' -> (['H2', 'O2'], ['H2O']) with any leading coefficients dropped, or None."""
    m = re.split(r"\s*(?:->|→|=>|⟶|⇌|<=>|=)\s*", text.strip())
    if len(m) != 2:
        return None
    sides = []
    for side in m:
        species = [re.sub(r"^\d+\s*", "", sp_.strip()) for sp_ in re.split(r"\s+\+\s+|\s*\+\s*(?=[A-Z(\[])", side) if sp_.strip()]
        if not species:
            return None
        sides.append(species)
    return sides[0], sides[1]


def balance(reactants: list[str], products: list[str]):
    """Smallest positive integer coefficients, or None when no unique balancing exists."""
    import sympy as sp

    species = reactants + products
    counts = [parse_formula(s) for s in species]
    elements = sorted({e for c in counts for e in c})
    M = sp.Matrix([[c.get(e, 0) * (1 if k < len(reactants) else -1) for k, c in enumerate(counts)] for e in elements])
    null = M.nullspace()
    if len(null) != 1:
        return None, len(null)
    v = null[0]
    den = sp.ilcm(*[sp.Rational(x).q for x in v])
    v = v * den
    g = sp.igcd(*[int(x) for x in v])
    v = [int(x) // g for x in v]
    if all(x < 0 for x in v):
        v = [-x for x in v]
    if any(x <= 0 for x in v):
        return None, 1
    return v, 1


__all__ = ["ATOMIC_WEIGHTS", "RADIOACTIVE", "NAMES", "FormulaError", "parse_formula", "molar_mass", "formula_latex",
           "element_order", "split_reaction", "balance"]
