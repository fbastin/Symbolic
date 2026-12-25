"""Engineering physics: fluids (Bernoulli, Torricelli, continuity, drag, terminal velocity), materials and mechanics
(stress and strain, beam deflection, second moment of area, gears, pulleys and levers, spring-mass oscillator),
electromagnetism (induced emf, charged particle in a magnetic field), modern physics (hydrogen atom, Heisenberg
uncertainty, Compton scattering, particle in a box) and heat conduction through a wall."""

from __future__ import annotations

import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import _sci, colon, item, note, sci
from .physics import _FLUIDS, _interp_parts, _phys_pods, _q

# ================================================================== quantities with their units

_UNITS = {}


def _reg(kind, factor, *names):
    f = sp.Rational(factor) if isinstance(factor, (str, int)) else factor
    for n in names:
        _UNITS[n] = (kind, f)


_reg("L", 1, "m", "mètres", "metres", "meters", "mètre", "metre", "meter")
_reg("L", "1e-2", "cm")
_reg("L", "1e-3", "mm")
_reg("L", "1e-1", "dm")
_reg("L", 1000, "km")
_reg("L", "1e-6", "µm", "μm", "um")
_reg("L", "1e-9", "nm")
_reg("L", "1e-12", "pm")
_reg("L", "1e-10", "Å", "Å")
_reg("S", 1, "m²", "m^2", "m2")
_reg("S", "1e-4", "cm²", "cm^2", "cm2")
_reg("S", "1e-6", "mm²", "mm^2", "mm2")
_reg("S", "1e-2", "dm²", "dm^2")
_reg("I4", 1, "m⁴", "m^4", "m4")
_reg("I4", "1e-8", "cm⁴", "cm^4", "cm4")
_reg("I4", "1e-12", "mm⁴", "mm^4", "mm4")
_reg("V", 1, "m³", "m^3", "m3")
_reg("V", "1e-3", "L", "l", "litres", "liters", "litre", "liter", "dm³", "dm^3")
_reg("V", "1e-6", "mL", "ml", "cm³", "cm^3", "cm3")
_reg("F", 1, "N", "newtons", "newton")
_reg("F", 1000, "kN", "kn")
_reg("F", 10, "daN")
_reg("F", 10**6, "MN")
_reg("p", 1, "Pa", "pa", "N/m²", "N/m^2")
_reg("p", 100, "hPa", "hpa", "mbar")
_reg("p", 1000, "kPa", "kpa")
_reg("p", 10**6, "MPa", "mpa", "N/mm²", "N/mm^2")
_reg("p", 10**9, "GPa", "gpa")
_reg("p", 10**5, "bar", "bars")
_reg("p", 101325, "atm")
_reg("v", 1, "m/s", "m.s-1", "m·s⁻¹")
_reg("v", sp.Rational(5, 18), "km/h")
_reg("v", "1e-2", "cm/s")
_reg("v", 1000, "km/s")
_reg("v", "0.44704", "mph")
_reg("m", 1, "kg")
_reg("m", "1e-3", "g")
_reg("m", "1e-6", "mg")
_reg("m", 1000, "t", "tonnes", "tonne")
_reg("t", 1, "s", "secondes", "seconde", "seconds", "second")
_reg("t", "1e-3", "ms")
_reg("t", "1e-6", "µs", "μs")
_reg("t", 60, "min", "minutes")
_reg("t", 3600, "h", "heures", "hours")
_reg("B", 1, "T", "tesla", "teslas")
_reg("B", "1e-3", "mT")
_reg("B", "1e-6", "µT", "μT", "uT")
_reg("B", "1e-4", "gauss")
_reg("Wb", 1, "Wb")
_reg("Wb", "1e-3", "mWb")
_reg("Wb", "1e-6", "µWb", "μWb")
_reg("U", 1, "V", "volts", "volt")
_reg("U", "1e-3", "mV")
_reg("U", 1000, "kV")
_reg("I", 1, "A")
_reg("I", "1e-3", "mA")
_reg("R", 1, "Ω", "ohm", "ohms")
_reg("R", 1000, "kΩ")
_reg("K", 1, "K", "kelvins", "kelvin")
_reg("cond", 1, "W/(m·K)", "W/(m.K)", "W/(m K)", "W/(m*K)", "W/m/K", "W/mK", "W/m·K", "W·m⁻¹·K⁻¹", "W.m-1.K-1")
_reg("N/m", 1, "N/m")
_reg("N/m", 1000, "kN/m", "N/mm")
_reg("N/m", 100, "N/cm")
_reg("E", 1, "J")
_reg("E", 1000, "kJ")
_reg("E", "1.602176634e-19", "eV")
_reg("E", "1.602176634e-16", "keV")
_reg("E", "1.602176634e-13", "MeV")
_reg("ang", 1, "°", "degrés", "degres", "degrees", "degree", "deg")
_reg("Nm", 1, "N·m", "N.m", "Nm")
_reg("Nm", 1000, "kN·m", "kN.m", "kNm")
_reg("w", 2 * sp.pi / 60, "tr/min", "rpm", "tours/min")
_reg("w", 2 * sp.pi, "tr/s")
_reg("w", 1, "rad/s")
_reg("visc", 1, "Pa·s", "Pa.s")
_reg("visc", "1e-3", "mPa·s", "mPa.s")
_reg("rho", 1, "kg/m³", "kg/m^3", "kg/m3", "g/L")
_reg("rho", 1000, "g/cm³", "g/cm^3", "g/cm3")
_reg("P", 1, "W", "watts")
_reg("P", 1000, "kW")
_reg("P", 10**6, "MW")
_reg("f", 1, "Hz")
_reg("f", 1000, "kHz")
_reg("f", 10**6, "MHz")
_reg("degC", 1, "°C", "° C", "°F", "° F")

_NUMBER = r"[-−]?\d+(?:\.\d+)?(?:\s*(?:[eE]|[×x*·]\s*10\s*\^)\s*[-−+]?\d+)?"
_TERM = r"(?![A-Za-zÀ-ÿ0-9²³⁴^/·(])"
_QTY = re.compile(r"(?<![\w.^/])(" + _NUMBER + r")(?:\s*(" + "|".join(re.escape(u) for u in sorted(_UNITS, key=len, reverse=True))
                  + r")" + _TERM + r"(?!\s*[=:]))?" + _TERM)
_LABEL = re.compile(r"((?:Δ\s*)?[A-Za-zΦφλμρσηθωδεκ](?:[A-Za-z0-9_₀-₉°]){0,3})\s*(?:=|:)\s*$")


def _number(s):
    s = s.replace(" ", "").replace("−", "-")
    s = re.sub(r"(?:[×x*·]10\^|[eE])([-+]?\d+)$", r"e\1", s).replace("e+", "e")
    return sp.Rational(s)


def _quantities(q):
    """Every number in the query, with its unit (SI value, exact) and the symbol it is assigned to, if any."""
    out = []
    for m in _QTY.finditer(q):
        unit = m.group(2) or ""
        kind, f = _UNITS.get(unit, (None, 1))
        try:
            v = _number(m.group(1))
        except (TypeError, ValueError):
            continue
        lab = _LABEL.search(q[:m.start()])
        out.append({"lab": re.sub(r"\s+", "", lab.group(1)) if lab else None, "v": v * f, "num": v, "kind": kind, "unit": unit,
                    "raw": re.sub(r"\s+", " ", m.group(0).strip()), "pos": m.start(), "end": m.end()})
    return out


def _get(qs, kind=None, labs=None, skip=()):
    for x in qs:
        if (kind is None or x["kind"] == kind) and (labs is None or x["lab"] in labs) and all(x is not s for s in skip):
            return x
    return None


def _near(q, qs, words, kind=None, skip=()):
    """The quantity right after (or, in English, right before) one of the words: « épaisseur 20 cm », « 20 cm thick »."""
    for x in qs:
        if kind is not None and x["kind"] != kind or any(x is s for s in skip):
            continue
        before = strip_accents(q[:x["pos"]].lower().replace("’", "'"))
        if re.search(rf"(?:{words})\s*(?:\(\s*\w+\s*\)\s*)?(?:de\s+|d'\s*|du\s+|of\s+|=\s*|:\s*|est\s+de\s+|is\s+|egale?\s+a\s+)?$", before):
            return x
        if re.match(rf"\s*(?:{words})\b", strip_accents(q[x["end"]:].lower())):
            return x
    return None


def _fmt(v, digits=6):
    """(LaTeX, text) of a value; large integers in powers of ten."""
    v = sp.sympify(v)
    if v.is_Rational and abs(v) >= 10**7:
        return sci(v, digits)
    lt, tt, _ = _sci(v if v.is_Rational else sp.N(v, 15), digits)
    return lt, tt


def _val(v):
    """Exact short decimals as they are, otherwise a 15-digit float (for _q / _phys_pods)."""
    v = sp.sympify(v)
    if v.is_Rational:
        lt, tt, exact = _sci(v)
        if exact:
            return v
    return sp.N(v, 15)


def _low(q):
    return strip_accents(q.lower().replace("’", "'"))


_G = sp.Rational("9.81")
_E_CHARGE = sp.Rational("1.602176634e-19")
_H = sp.Rational("6.62607015e-34")
_HBAR = _H / (2 * sp.pi)
_C = sp.Integer(299792458)
_EV = _E_CHARGE
_PARTICLES = {   # key: (mass kg, |charge| in e, French, English)
    "electron": (sp.Rational("9.1093837015e-31"), 1, "électron", "electron"),
    "proton": (sp.Rational("1.67262192369e-27"), 1, "proton", "proton"),
    "neutron": (sp.Rational("1.67492749804e-27"), 0, "neutron", "neutron"),
    "alpha": (sp.Rational("6.6446573357e-27"), 2, "particule α", "alpha particle"),
    "deuton": (sp.Rational("3.3435837724e-27"), 1, "deuton", "deuteron"),
    "muon": (sp.Rational("1.883531627e-28"), 1, "muon", "muon"),
}
_PARTICLE_RE = [(r"electron", "electron"), (r"proton", "proton"), (r"neutron", "neutron"), (r"\balpha\b|particule\s+α|α\s+particle|helium\s*4?\s*(?:2\+|nucleus|noyau)", "alpha"),
                (r"deut[eé]?ron|deuton", "deuton"), (r"\bmuon", "muon")]


def _particle(low):
    for pat, key in _PARTICLE_RE:
        if re.search(pat, low):
            return key
    return None


def _g():
    return pick("g = 9,81 m/s²", "g = 9.81 m/s²")


def _fluid(low, default="eau"):
    """(key, ρ, μ, French name, English name) of the fluid named in the query, else the default."""
    for k in sorted(_FLUIDS, key=len, reverse=True):
        if re.search(rf"\b{k}\b", low):
            rho, mu, fr, en = _FLUIDS[k]
            return k, sp.nsimplify(rho), sp.nsimplify(mu), fr, en, True
    rho, mu, fr, en = _FLUIDS[default]
    return default, sp.nsimplify(rho), sp.nsimplify(mu), fr, en, False


def _rho_label(qs):
    x = _get(qs, "rho") or _get(qs, None, ("ρ", "rho"))
    return x


# ================================================================== fluids

_BERNOULLI_CTX = (r"fluide|fluid|tuyau|pipe|conduite|canalisation|ecoulement|flow|pression|pressure|venturi|hydrodynam|"
                  r"theoreme\s+de\s+bernoulli|principe\s+de\s+bernoulli|bernoulli'?s?\s+(?:principle|theorem)|"
                  r"\bv\s*_?\s*[12]\s*=|\b[pP]\s*_?\s*[12]\s*=")


def _bernoulli(q, low, res):
    if not re.search(r"bernoulli", low) or not re.search(_BERNOULLI_CTX, low):
        return False
    if re.search(r"differenti|y'|dy/dx|loi\s+de\s+bernoulli\s+de\s+param|epreuve|trial|nombres?\s+de\s+bernoulli|bernoulli\s+numbers?|polyn", low):
        return False
    qs = _quantities(q)
    lab = lambda names, kind: _get(qs, kind, names)
    P1, P2 = lab(("P1", "p1", "P₁", "p₁"), "p"), lab(("P2", "p2", "P₂", "p₂"), "p")
    v1, v2 = lab(("v1", "V1", "v₁"), "v"), lab(("v2", "V2", "v₂"), "v")
    z1, z2 = lab(("z1", "h1", "z₁", "h₁"), "L"), lab(("z2", "h2", "z₂", "h₂"), "L")
    A1 = lab(("A1", "S1", "A₁", "S₁"), "S")
    A2 = lab(("A2", "S2", "A₂", "S₂"), "S")
    D1, D2 = lab(("D1", "d1", "D₁", "d₁"), "L"), lab(("D2", "d2", "D₂", "d₂"), "L")
    # unlabelled speeds and pressures, in reading order
    free_v = [x for x in qs if x["kind"] == "v" and x["lab"] is None]
    free_p = [x for x in qs if x["kind"] == "p" and x["lab"] is None]
    if v1 is None and free_v:
        v1 = free_v.pop(0)
    if v2 is None and free_v:
        v2 = free_v.pop(0)
    if P1 is None and free_p:
        P1 = free_p.pop(0)
    if P2 is None and free_p:
        P2 = free_p.pop(0)
    key, rho, mu, ffr, fen, named = _fluid(low)
    rq = _rho_label(qs)
    if rq is not None:
        rho, ffr, fen, named = rq["v"], T("fluide"), "fluid", True
    if A1 is None and D1 is not None:
        A1 = {"v": sp.pi * D1["v"] ** 2 / 4, "raw": D1["raw"], "lab": "D1"}
    if A2 is None and D2 is not None:
        A2 = {"v": sp.pi * D2["v"] ** 2 / 4, "raw": D2["raw"], "lab": "D2"}
    sym = dict(zip(("P1", "P2", "v1", "v2"), sp.symbols("P_1 P_2 v_1 v_2", positive=True)))
    given = {"P1": P1, "P2": P2, "v1": v1, "v2": v2}
    unknown = [k for k, x in given.items() if x is None]
    formula = item(latex=r"P_1 + \tfrac12 \rho v_1^2 + \rho g z_1 = P_2 + \tfrac12 \rho v_2^2 + \rho g z_2",
                   text="P₁ + ½ ρ v₁² + ρ g z₁ = P₂ + ½ ρ v₂² + ρ g z₂")
    if len(unknown) == 4 or (len(unknown) > 1 and not (A1 and A2 and len(unknown) == 2 and set(unknown) & {"v1", "v2"} and set(unknown) & {"P1", "P2"})):
        if not any(given.values()):
            res.interpretation(r"\text{" + T("théorème de Bernoulli") + "}", T("théorème de Bernoulli"))
            res.add(T("Formule"), formula, primary=True)
            res.add(T("Notations"), note(T("P : pression (Pa), ρ : masse volumique (kg/m³), v : vitesse (m/s), z : altitude (m), g = 9,81 m/s².")))
            res.add(T("Remarques"), [note(T("Fluide parfait et incompressible, écoulement permanent, le long d'une ligne de courant.")),
                                     note(T("Avec la conservation du débit A₁ v₁ = A₂ v₂, la pression baisse là où la conduite se resserre (effet Venturi)."))])
            return True
        raise ParseError(T("Donnez trois des quatre grandeurs P₁, P₂, v₁, v₂ (ou deux vitesses par les sections), par ex. « équation de Bernoulli v1 = 2 m/s, v2 = 6 m/s, P1 = 200 kPa »."))
    z1v = z1["v"] if z1 else 0
    z2v = z2["v"] if z2 else 0
    vals = {k: (sym[k] if x is None else x["v"]) for k, x in given.items()}
    eqs = [sp.Eq(vals["P1"] + rho * vals["v1"] ** 2 / 2 + rho * _G * z1v, vals["P2"] + rho * vals["v2"] ** 2 / 2 + rho * _G * z2v)]
    if A1 and A2:
        eqs.append(sp.Eq(A1["v"] * vals["v1"], A2["v"] * vals["v2"]))
    unk = [sym[k] for k in unknown]
    sols = sp.solve(eqs, unk, dict=True)
    sols = [s for s in sols if all(s[u].is_real and s[u] > 0 for u in unk)]
    if not sols:
        raise ParseError(T("Pas de solution physique : la pression obtenue serait négative. Vérifiez les données."))
    sol = sols[0]
    for k in unknown:
        vals[k] = sol[sym[k]]
    parts = [(k.replace("1", "₁").replace("2", "₂"), x["raw"]) for k, x in given.items() if x is not None]
    for sym_, x in (("z₁", z1), ("z₂", z2), ("D₁", D1), ("D₂", D2)):
        if x:
            parts.append((sym_, x["raw"]))
    for sym_, x in (("A₁", A1), ("A₂", A2)):
        if x and x.get("lab") not in ("D1", "D2"):
            parts.append((sym_, x["raw"]))
    _interp_parts(res, T("théorème de Bernoulli"), parts, pick(ffr, fen))
    res.add(T("Formule"), formula)
    names = {"P1": ("P_1", "P₁", T("Pression P₁")), "P2": ("P_2", "P₂", T("Pression P₂")),
             "v1": ("v_1", "v₁", T("Vitesse v₁")), "v2": ("v_2", "v₂", T("Vitesse v₂"))}
    for k in unknown:
        lt_, tt_, title = names[k]
        v = vals[k]
        if k.startswith("P"):
            other = "P2" if k == "P1" else "P1"
            i, j = ("1", "2") if k == "P2" else ("2", "1")
            sgn_tex = rf"{lt_} = P_{i} + \tfrac12 \rho (v_{i}^2 - v_{j}^2)" + (rf" + \rho g (z_{i} - z_{j})" if (z1 or z2) else "")
            si, sj = "₁₂"[int(i) - 1], "₁₂"[int(j) - 1]
            items = [item(latex=sgn_tex, text=f"{tt_} = P{si} + ½ ρ (v{si}² − v{sj}²)" + (f" + ρ g (z{si} − z{sj})" if (z1 or z2) else "")),
                     _q(_val(v), r"\mathrm{Pa}", "Pa")]
            if abs(v) >= 1000:
                items.append(_q(_val(v / 1000), r"\mathrm{kPa}", "kPa"))
            items.append(_q(_val(v / 100000), r"\mathrm{bar}", "bar"))
        else:
            items = [_q(_val(v), r"\mathrm{m/s}", "m/s"), _q(_val(v * sp.Rational(18, 5)), r"\mathrm{km/h}", "km/h")]
        res.add(title, items, primary=True)
    extra = []
    dP = vals["P1"] - vals["P2"]
    extra.append(_q(_val(dP), r"\mathrm{Pa}", "Pa", caption=T("différence de pression P₁ − P₂")))
    extra.append(_q(_val(rho * vals["v1"] ** 2 / 2), r"\mathrm{Pa}", "Pa", caption=T("pression dynamique ½ ρ v₁²")))
    extra.append(_q(_val(rho * vals["v2"] ** 2 / 2), r"\mathrm{Pa}", "Pa", caption=T("pression dynamique ½ ρ v₂²")))
    if A1:
        Qv = A1["v"] * vals["v1"]
        extra.append(_q(_val(Qv), r"\mathrm{m^3/s}", "m³/s", caption=T("débit volumique Q = A₁ v₁")))
    extra.append(note(T("ρ = %(r)s kg/m³ (%(f)s)", r=_fmt(rho)[1], f=pick(ffr, fen)) + ("" if named else pick(", fluide supposé", ", fluid assumed"))
                      + (pick(" ; conduite horizontale (z₁ = z₂).", "; horizontal pipe (z₁ = z₂).") if not (z1 or z2) else ".")))
    extra.append(note(T("Fluide parfait et incompressible, écoulement permanent.")))
    res.add(T("Autres valeurs"), extra)
    return True


def _torricelli(q, low, res):
    if not (re.search(r"torricelli", low) or re.search(r"vitesse\s+(?:de\s+vidange|d'ecoulement|de\s+sortie)|efflux\s+(?:speed|velocity)|"
                                                       r"draining\s+speed|outflow\s+(?:speed|velocity)|vidange", low)
            and re.search(r"orifice|\btrou\b|\bhole\b|reservoir|\btank\b|\bcuve\b|recipient|hauteur|height|vidange|draining", low)):
        return False
    qs = _quantities(q)
    h = _get(qs, "L", ("h", "H", "z")) or _near(q, qs, r"hauteur|height|profondeur|depth|niveau|level|sous\s+la\s+surface|below\s+the\s+surface", "L") \
        or next((x for x in qs if x["kind"] == "L" and x["lab"] is None and not re.search(r"diam|orifice|trou|hole|rayon|radius", _low(q[max(0, x["pos"] - 20):x["pos"]]))), None)
    if h is None:
        raise ParseError(T("Donnez la hauteur de liquide au-dessus de l'orifice, par ex. « vitesse de vidange de Torricelli hauteur 5 m »."))
    hv = h["v"]
    v = sp.sqrt(2 * _G * hv)
    parts = [("h", h["raw"])]
    d = _get(qs, "L", ("d", "D")) or _near(q, qs, r"orifice|trou|hole|diametre|diameter|ajutage|nozzle", "L", skip=(h,))
    S = _get(qs, "S", ("s", "S", "A", "a")) or _near(q, qs, r"orifice|trou|hole|section|area|aire", "S")
    if d is not None and d is not h:
        parts.append(("d", d["raw"]))
    if S is not None:
        parts.append(("s", S["raw"]))
    _interp_parts(res, T("loi de Torricelli"), parts)
    _phys_pods(res, T("Vitesse d'écoulement"), r"v = \sqrt{2 g h}", "v = √(2 g h)",
               rf"v = \sqrt{{2 \times 9.81 \times {_fmt(hv)[0]}}}", _val(v), r"\mathrm{m/s}", "m/s", [])
    extra = [_q(_val(v * sp.Rational(18, 5)), r"\mathrm{km/h}", "km/h")]
    area = S["v"] if S is not None else (sp.pi * d["v"] ** 2 / 4 if d is not None and d is not h else None)
    if area is not None:
        Qv = area * v
        extra.append(_q(_val(Qv), r"\mathrm{m^3/s}", "m³/s", caption=T("débit théorique Q = s v")))
        extra.append(_q(_val(Qv * 1000), r"\mathrm{L/s}", "L/s"))
    extra.append(note(T("Même vitesse qu'une chute libre de hauteur h ; orifice petit devant la surface libre, fluide parfait, %(g)s.", g=_g())))
    extra.append(note(T("En pratique, la contraction du jet réduit le débit d'environ 40 % (coefficient de décharge ≈ 0,6).")))
    res.add(T("Autres valeurs"), extra)
    return True


def _continuity(q, low, res):
    if not re.search(r"continuite|continuity|conservation\s+du\s+debit|conservation\s+of\s+(?:mass\s+)?flow", low):
        return False
    if re.search(r"\bA\s*_?1\s*=", q) and re.search(r"\bA\s*_?2\s*=", q):
        return False   # handle_physics_modern answers the labelled form
    qs = _quantities(q)
    areas = [x for x in qs if x["kind"] == "S"]
    diam = [x for x in qs if x["kind"] == "L"]
    speeds = [x for x in qs if x["kind"] == "v"]
    if len(areas) >= 2:
        (a1, a2), sec = areas[:2], [("A₁", areas[0]["raw"]), ("A₂", areas[1]["raw"])]
        A1, A2 = a1["v"], a2["v"]
        ratio_tex = (rf"\frac{{A_1}}{{A_2}}", "A₁/A₂")
    elif len(diam) >= 2:
        d1, d2 = diam[:2]
        A1, A2 = sp.pi * d1["v"] ** 2 / 4, sp.pi * d2["v"] ** 2 / 4
        sec = [("D₁", d1["raw"]), ("D₂", d2["raw"])]
        ratio_tex = (rf"\left(\frac{{D_1}}{{D_2}}\right)^2", "(D₁/D₂)²")
    else:
        if not speeds:
            res.interpretation(r"\text{" + T("équation de continuité") + "}", T("équation de continuité"))
            res.add(T("Formule"), item(latex=r"Q = A_1 v_1 = A_2 v_2", text="Q = A₁ v₁ = A₂ v₂"), primary=True)
            res.add(T("Remarque"), note(T("Fluide incompressible : le débit volumique se conserve, la vitesse augmente quand la section diminue.")))
            return True
        raise ParseError(T("Donnez deux sections (ou deux diamètres) et une vitesse, par ex. « équation de continuité section 10 cm², vitesse 2 m/s, section 5 cm² »."))
    if not speeds:
        raise ParseError(T("Donnez deux sections (ou deux diamètres) et une vitesse, par ex. « équation de continuité section 10 cm², vitesse 2 m/s, section 5 cm² »."))
    vx = speeds[0]
    second = vx["lab"] in ("v2", "v₂", "V2")
    v1 = vx["v"] * A2 / A1 if second else vx["v"]
    v2 = vx["v"] if second else vx["v"] * A1 / A2
    _interp_parts(res, T("équation de continuité"), sec + [("v₂" if second else "v₁", vx["raw"])])
    res.add(T("Formule"), item(latex=r"A_1 v_1 = A_2 v_2", text="A₁ v₁ = A₂ v₂"))
    if second:
        res.add(T("Vitesse v₁"), [item(latex=rf"v_1 = v_2\,\frac{{A_2}}{{A_1}}", text="v₁ = v₂ A₂/A₁"), _q(_val(v1), r"\mathrm{m/s}", "m/s")], primary=True)
    else:
        res.add(T("Vitesse v₂"), [item(latex=rf"v_2 = v_1\,{ratio_tex[0]}", text=f"v₂ = v₁ {ratio_tex[1]}"), _q(_val(v2), r"\mathrm{m/s}", "m/s")], primary=True)
    Qv = A1 * v1
    res.add(T("Autres valeurs"), [_q(_val(Qv), r"\mathrm{m^3/s}", "m³/s", caption=T("débit volumique Q = A₁ v₁")),
                                  _q(_val(Qv * 1000), r"\mathrm{L/s}", "L/s"),
                                  _q(_val(A1 / A2), "", "", caption=T("rapport des sections A₁/A₂")),
                                  note(T("Fluide incompressible : le débit volumique se conserve, la vitesse augmente quand la section diminue."))])
    return True


def _drag(q, low, res):
    if not re.search(r"\btrainee\b|\bdrag\b|resistance\s+(?:de\s+l'air|aerodynamique)|air\s+resistance|aerodynamic\s+(?:drag|force)", low):
        return False
    if re.search(r"vitesse\s+limite|terminal|drag\s+and\s+drop", low):
        return False
    qs = _quantities(q)
    cd = _get(qs, None, ("Cd", "CD", "Cx", "cd", "cx", "C_d", "C_x", "Cₓ"))
    if cd is None:
        mc = re.search(r"(?:coefficient\s+de\s+tra[iî]n[eé]e|drag\s+coefficient)\s*(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)", q, re.I)
        cd = {"v": sp.Rational(mc.group(1)), "raw": mc.group(1)} if mc else None
    A = _get(qs, "S")
    v = _get(qs, "v")
    if cd is None or A is None or v is None:
        if not re.search(r"force\s+de\s+trainee|drag\s+force|coefficient\s+de\s+trainee|drag\s+coefficient", low):
            return False
        raise ParseError(T("Donnez Cd, la surface frontale et la vitesse, par ex. « force de traînée Cd = 0.3, A = 2 m², v = 30 m/s, air »."))
    water = re.search(r"\beau\b|\bwater\b", low)
    rq = _rho_label(qs)
    if rq is not None:
        rho, fname = rq["v"], T("fluide")
    elif water:
        rho, fname = sp.Integer(1000), pick("eau", "water")
    else:
        rho, fname = sp.Rational("1.225"), "air"
    F = rho * cd["v"] * A["v"] * v["v"] ** 2 / 2
    _interp_parts(res, T("force de traînée"), [("Cd", cd["raw"]), ("A", A["raw"]), ("v", v["raw"])], fname)
    _phys_pods(res, T("Force de traînée"), r"F = \tfrac12\,\rho\,C_d\,A\,v^2", "F = ½ ρ Cd A v²",
               rf"F = \tfrac12 \times {_fmt(rho)[0]} \times {_fmt(cd['v'])[0]} \times {_fmt(A['v'])[0]} \times {_fmt(v['v'])[0]}^2",
               _val(F), r"\mathrm{N}", "N",
               [_q(_val(F * v["v"]), r"\mathrm{W}", "W", caption=T("puissance dissipée P = F v")),
                note(T("ρ = %(r)s kg/m³ (%(f)s)", r=_fmt(rho)[1], f=fname) + (pick(" : air au niveau de la mer à 15 °C.", ": sea-level air at 15 °C.")
                                                                              if fname == "air" and rq is None else ".")),
                note(T("La traînée croît comme le carré de la vitesse : doubler v multiplie F par 4 et la puissance par 8."))])
    return True


_MATERIAL_RHO = {   # kg/m³
    "acier": (7850, "acier", "steel"), "steel": (7850, "acier", "steel"), "fer": (7870, "fer", "iron"), "iron": (7870, "fer", "iron"),
    "plomb": (11340, "plomb", "lead"), "lead": (11340, "plomb", "lead"), "aluminium": (2700, "aluminium", "aluminium"),
    "aluminum": (2700, "aluminium", "aluminium"), "verre": (2500, "verre", "glass"), "glass": (2500, "verre", "glass"),
    "cuivre": (8960, "cuivre", "copper"), "copper": (8960, "cuivre", "copper"), "or": (19300, "or", "gold"), "gold": (19300, "or", "gold"),
    "sable": (2650, "sable (quartz)", "sand (quartz)"), "sand": (2650, "sable (quartz)", "sand (quartz)"),
    "goutte": (1000, "eau", "water"), "raindrop": (1000, "eau", "water"), "drop": (1000, "eau", "water"),
    "glace": (917, "glace", "ice"), "grele": (917, "glace", "ice"), "hail": (917, "glace", "ice"),
}


_ARTICLE = {"eau": "l'", "air": "l'", "huile d'olive": "l'", "glycérine": "la ", "sang": "le ", "mercure": "le "}


def _terminal_velocity(q, low, res):
    if not re.search(r"vitesse\s+(?:limite|terminale)|terminal\s+(?:velocity|speed)|settling\s+(?:velocity|speed)|vitesse\s+de\s+sedimentation", low):
        return False
    qs = _quantities(q)
    in_water = re.search(r"dans\s+(?:l')?eau|in\s+water|\beau\b|\bwater\b", low) and not re.search(r"goutte|raindrop|drop\b", low)
    fluid_key = "eau" if in_water else next((k for k in ("glycerine", "glycerol", "huile", "oil", "mercure", "mercury") if re.search(rf"\b{k}\b", low)), "air")
    rho_f, mu, ffr, fen = _FLUIDS[fluid_key]
    rho_f, mu = sp.nsimplify(rho_f), sp.nsimplify(mu)
    mass = _get(qs, "m")
    cd = _get(qs, None, ("Cd", "CD", "Cx", "cd", "cx"))
    A = _get(qs, "S")
    if mass is not None and A is not None:
        # a body of given mass and frontal area (skydiver…), quadratic drag
        c = cd["v"] if cd else sp.Integer(1)
        rho_air = sp.Rational("1.225") if fluid_key == "air" else rho_f
        v = sp.sqrt(2 * mass["v"] * _G / (rho_air * c * A["v"]))
        _interp_parts(res, T("vitesse limite"), [("m", mass["raw"]), ("A", A["raw"]), ("Cd", cd["raw"] if cd else "1")], pick(ffr, fen))
        _phys_pods(res, T("Vitesse limite"), r"v_\ell = \sqrt{\frac{2 m g}{\rho\,C_d\,A}}", "vℓ = √(2 m g / (ρ Cd A))",
                   rf"v_\ell = \sqrt{{\frac{{2 \times {_fmt(mass['v'])[0]} \times 9.81}}{{{_fmt(rho_air)[0]} \times {_fmt(c)[0]} \times {_fmt(A['v'])[0]}}}}}",
                   _val(v), r"\mathrm{m/s}", "m/s",
                   [_q(_val(v * sp.Rational(18, 5)), r"\mathrm{km/h}", "km/h"),
                    note(T("Le poids est équilibré par la traînée ½ ρ Cd A v² (poussée d'Archimède négligée).")),
                    *([] if cd else [note(T("Cd = 1 supposé (corps non profilé)."))])])
        return True
    d = _get(qs, "L", ("d", "D")) or _near(q, qs, r"diametre|diameter|bille|ball|sphere|goutte|drop|grain|particule|particle", "L")
    r = _get(qs, "L", ("r", "R")) or _near(q, qs, r"rayon|radius", "L")
    if d is None and r is None:
        lens = [x for x in qs if x["kind"] == "L"]
        d = lens[0] if lens else None
    if d is None and r is None:
        raise ParseError(T("Donnez le diamètre et la matière de la sphère, par ex. « vitesse limite d'une bille d'acier de 1 cm dans l'eau »."))
    dv = d["v"] if d is not None else 2 * r["v"]
    rq = _get(qs, "rho")
    mat = next((k for k in sorted(_MATERIAL_RHO, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
    if rq is not None:
        rho_s, mfr, men = rq["v"], T("sphère"), "sphere"
    elif mat:
        rho_s, mfr, men = sp.Integer(_MATERIAL_RHO[mat][0]), _MATERIAL_RHO[mat][1], _MATERIAL_RHO[mat][2]
    else:
        raise ParseError(T("Précisez la matière (acier, verre, plomb…) ou la masse volumique de la sphère, par ex. « ρ = 7850 kg/m³ »."))
    drho = rho_s - rho_f
    if drho == 0:
        raise ParseError(T("La sphère a la même masse volumique que le fluide : elle reste en équilibre."))
    rises = drho < 0
    drho = abs(drho)
    g = _G
    vs = drho * g * dv ** 2 / (18 * mu)
    re_s = rho_f * vs * dv / mu
    cd_n = sp.Rational("0.47")
    vn = sp.sqrt(4 * g * dv * drho / (3 * cd_n * rho_f))
    re_n = rho_f * vn * dv / mu
    if re_s < 1:
        regime, v, rey = "stokes", vs, re_s
    elif re_n > 1000:
        regime, v, rey = "newton", vn, re_n
    else:
        from scipy.optimize import brentq
        dvf, drf, rf, muf, gf = float(dv), float(drho), float(rho_f), float(mu), float(g)

        def bal(vv):
            Re = rf * vv * dvf / muf
            c = 24 / Re * (1 + 0.15 * Re ** 0.687)
            return vv ** 2 - 4 * gf * dvf * drf / (3 * c * rf)
        vv = brentq(bal, 1e-9, float(max(vs, vn)) * 2)
        regime, v, rey = "inter", sp.Float(vv, 15), sp.Float(rf * vv * dvf / muf, 15)
    _interp_parts(res, T("vitesse limite d'une sphère"), [("d", (d or r)["raw"] if d is not None else f"2 × {r['raw']}")],
                  pick(f"{mfr}, ρ = {_fmt(rho_s)[1]} kg/m³, dans {_ARTICLE.get(ffr, 'le ')}{ffr}",
                       f"{men}, ρ = {_fmt(rho_s)[1]} kg/m³, in {fen}"))
    if regime == "stokes":
        _phys_pods(res, T("Vitesse limite"), r"v_\ell = \frac{(\rho_s - \rho_f)\,g\,d^2}{18\,\mu}", "vℓ = (ρs − ρf) g d² / (18 μ)",
                   rf"v_\ell = \frac{{{_fmt(drho)[0]} \times 9.81 \times ({_fmt(dv)[0]})^2}}{{18 \times {_fmt(mu)[0]}}}", _val(v), r"\mathrm{m/s}", "m/s", [])
        reg = T("Régime de Stokes (Re < 1) : traînée visqueuse F = 3π μ d v.")
    elif regime == "newton":
        _phys_pods(res, T("Vitesse limite"), r"v_\ell = \sqrt{\frac{4\,g\,d\,(\rho_s - \rho_f)}{3\,C_d\,\rho_f}}", "vℓ = √(4 g d (ρs − ρf) / (3 Cd ρf))",
                   rf"v_\ell = \sqrt{{\frac{{4 \times 9.81 \times {_fmt(dv)[0]} \times {_fmt(drho)[0]}}}{{3 \times 0.47 \times {_fmt(rho_f)[0]}}}}}",
                   _val(v), r"\mathrm{m/s}", "m/s", [])
        reg = T("Régime de Newton (Re > 1000) : traînée quadratique, Cd ≈ 0,47 pour une sphère.")
    else:
        res.add(T("Formule"), item(latex=r"\tfrac{\pi d^3}{6}(\rho_s - \rho_f)\,g = \tfrac12\,\rho_f\,C_d(Re)\,\tfrac{\pi d^2}{4}\,v_\ell^2,\quad C_d = \tfrac{24}{Re}\left(1 + 0.15\,Re^{0.687}\right)",
                                   text="(π d³/6)(ρs − ρf) g = ½ ρf Cd(Re) (π d²/4) vℓ², Cd = 24/Re (1 + 0.15 Re^0.687)"))
        res.add(T("Vitesse limite"), _q(_val(v), r"\mathrm{m/s}", "m/s"), primary=True)
        reg = T("Régime intermédiaire (1 < Re < 1000) : corrélation de Schiller-Naumann, résolue numériquement.")
    extra = [_q(_val(v * sp.Rational(18, 5)), r"\mathrm{km/h}", "km/h"),
             _q(_val(rey), "", "", caption=T("nombre de Reynolds Re = ρf v d / μ")),
             note(reg)]
    if regime == "newton":
        extra.append(note(T("La loi de Stokes donnerait %(v)s m/s, mais avec Re ≫ 1 elle ne s'applique pas.", v=_fmt(vs)[1])))
    if rises:
        extra.append(note(T("La sphère est moins dense que le fluide : elle remonte à cette vitesse.")))
    extra.append(note(T("Fluide : %(f)s, ρ = %(r)s kg/m³, μ = %(m)s Pa·s ; poussée d'Archimède incluse ; %(g)s.",
                        f=pick(ffr, fen), r=_fmt(rho_f)[1], m=_fmt(mu)[1], g=_g())))
    res.add(T("Autres valeurs"), extra)
    return True


# ================================================================== materials and mechanics

_YOUNG = {   # GPa
    "acier": (200, "acier", "steel"), "steel": (200, "acier", "steel"), "aluminium": (69, "aluminium", "aluminium"),
    "aluminum": (69, "aluminium", "aluminium"), "cuivre": (117, "cuivre", "copper"), "copper": (117, "cuivre", "copper"),
    "titane": (116, "titane", "titanium"), "titanium": (116, "titane", "titanium"), "beton": (30, "béton", "concrete"),
    "concrete": (30, "béton", "concrete"), "bois": (11, "bois", "wood"), "wood": (11, "bois", "wood"), "verre": (70, "verre", "glass"),
    "glass": (70, "verre", "glass"), "fonte": (110, "fonte", "cast iron"), "cast iron": (110, "fonte", "cast iron"),
}


def _material_E(q, low, qs):
    x = _get(qs, "p", ("E",))
    if x is not None:
        return x["v"], x["raw"], None
    x = _near(q, qs, r"module\s+d'young|young'?s?\s+modulus|modulus|module\s+d'elasticite|elastic\s+modulus", "p")
    if x is not None:
        return x["v"], x["raw"], None
    mat = next((k for k in sorted(_YOUNG, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
    if mat:
        gpa, fr, en = _YOUNG[mat]
        return sp.Integer(gpa) * 10**9, f"{gpa} GPa", pick(fr, en)
    return None, None, None


def _stress_strain(q, low, res):
    if not re.search(r"contrainte|\bstress\b|deformation|\bstrain\b|allongement|elongation|module\s+d'young|young'?s?\s+modulus|"
                     r"traction|tensile|compression\s+d'une\s+barre", low) or re.search(r"ressort|spring", low):
        return False
    qs = _quantities(q)
    F = _get(qs, "F")
    A = _get(qs, "S")
    d = None
    if A is None:
        d = _get(qs, "L", ("d", "D", "ø", "Ø")) or _near(q, qs, r"diametre|diameter", "L")
    if F is None or (A is None and d is None):
        if F is None and A is None:
            return False
        raise ParseError(T("Donnez la force et la section, par ex. « contrainte et déformation F = 10 kN, section 1 cm², E = 200 GPa, L = 2 m »."))
    area = A["v"] if A is not None else sp.pi * d["v"] ** 2 / 4
    E, E_raw, mat = _material_E(q, low, qs)
    L = _get(qs, "L", ("L", "l", "L0", "L₀")) or _near(q, qs, r"longueur|length|long", "L", skip=(d,) if d else ())
    dL = _get(qs, "L", ("ΔL", "Δl", "dL"))
    sigma = F["v"] / area
    parts = [("F", F["raw"]), ("S", A["raw"]) if A is not None else ("d", d["raw"])]
    if E is not None:
        parts.append(("E", E_raw))
    if L is not None:
        parts.append(("L", L["raw"]))
    if dL is not None:
        parts.append(("ΔL", dL["raw"]))
    _interp_parts(res, T("contrainte et déformation"), parts, mat)
    res.add(T("Formule"), item(latex=r"\sigma = \frac{F}{S},\quad \varepsilon = \frac{\sigma}{E} = \frac{\Delta L}{L}", text="σ = F/S, ε = σ/E = ΔL/L"))
    res.add(T("Contrainte"), [item(latex=rf"\sigma = \frac{{{_fmt(F['v'])[0]}}}{{{_fmt(area)[0]}}}" + (r" \approx " if not sp.sympify(sigma).is_Rational else " = ")
                                     + rf"{_fmt(sigma)[0]}\;\mathrm{{Pa}}", text=f"σ = {_fmt(sigma)[1]} Pa"),
                                _q(_val(sigma / 10**6), r"\mathrm{MPa}", "MPa")], primary=True)
    extra = []
    if A is None:
        extra.append(_q(_val(area), r"\mathrm{m^2}", "m²", caption=T("section S = π d²/4")))
    if E is not None:
        eps = sigma / E
        extra.append(_q(_val(eps), "", "", caption=T("déformation ε = σ/E")))
        extra.append(_q(_val(eps * 100), r"\%", "%", caption=T("allongement relatif")))
        if L is not None:
            extra.append(_q(_val(eps * L["v"] * 1000), r"\mathrm{mm}", "mm", caption=T("allongement ΔL = ε L")))
    elif dL is not None and L is not None:
        eps = dL["v"] / L["v"]
        extra.append(_q(_val(eps), "", "", caption=T("déformation ε = ΔL/L")))
        extra.append(_q(_val(sigma / eps / 10**9), r"\mathrm{GPa}", "GPa", caption=T("module d'Young E = σ/ε")))
    extra.append(note(T("Loi de Hooke σ = E ε, valable dans le domaine élastique (sous la limite d'élasticité, ≈ 250 MPa pour un acier courant).")))
    if mat:
        extra.append(note(T("E = %(e)s pour ce matériau (valeur typique).", e=E_raw)))
    res.add(T("Autres valeurs"), extra)
    return True


def _section_I(q, low, qs):
    """(I (m⁴), I_other or None, area, distance to the extreme fibre, LaTeX formula, text formula, French shape, English shape, parts)."""
    b = _get(qs, "L", ("b", "B")) or _near(q, qs, r"largeur|width|base", "L")
    h = _get(qs, "L", ("h", "H")) or _near(q, qs, r"hauteur|height|haut|high", "L")
    D = _get(qs, "L", ("D", "Do", "De")) or _near(q, qs, r"diametre\s+exterieur|outer\s+diameter|outside\s+diameter", "L")
    dd = _get(qs, "L", ("d", "Di")) or _near(q, qs, r"diametre\s+interieur|inner\s+diameter|inside\s+diameter|diametre|diameter", "L", skip=(D,) if D else ())
    r = _get(qs, "L", ("r", "R")) or _near(q, qs, r"rayon|radius", "L")
    a = _get(qs, "L", ("a", "c")) or _near(q, qs, r"cote|side", "L")
    hollow = re.search(r"creu|tube|tubulaire|annulaire|hollow|pipe|annul", low)
    if re.search(r"circ|cercle|disque|rond|circle|round|cylindr|tube|annul|pipe", low) or (D or dd or r) and not (b and h):
        if r is not None and D is None and dd is None:
            D = {"v": 2 * r["v"], "raw": r["raw"], "lab": "r"}
        if D is None and dd is not None:
            D, dd = dd, None
        if D is None:
            return None
        if hollow and dd is not None:
            Do, Di = max(D["v"], dd["v"]), min(D["v"], dd["v"])
            I = sp.pi * (Do ** 4 - Di ** 4) / 64
            return (I, None, sp.pi * (Do ** 2 - Di ** 2) / 4, Do / 2, r"I = \frac{\pi\,(D^4 - d^4)}{64}", "I = π (D⁴ − d⁴) / 64",
                    "tube circulaire", "circular tube", [("D", D["raw"]), ("d", dd["raw"])], sp.pi * (Do ** 4 - Di ** 4) / 32)
        Dv = D["v"]
        sym = "R" if D.get("lab") == "r" else "D"
        return (sp.pi * Dv ** 4 / 64, None, sp.pi * Dv ** 2 / 4, Dv / 2, r"I = \frac{\pi D^4}{64}", "I = π D⁴ / 64", "section circulaire pleine",
                "solid circular section", [(sym, D["raw"])], sp.pi * Dv ** 4 / 32)
    if re.search(r"carre|square", low) and a is not None:
        av = a["v"]
        return (av ** 4 / 12, None, av ** 2, av / 2, r"I = \frac{a^4}{12}", "I = a⁴ / 12", "section carrée", "square section", [("a", a["raw"])], None)
    if b is None or h is None:
        lens = [x for x in qs if x["kind"] == "L"]
        if len(lens) >= 2 and (b is None and h is None):
            b, h = lens[0], lens[1]
        else:
            return None
    bv, hv = b["v"], h["v"]
    if re.search(r"triang", low):
        return (bv * hv ** 3 / 36, hv * bv ** 3 / 48, bv * hv / 2, 2 * hv / 3, r"I = \frac{b\,h^3}{36}", "I = b h³ / 36", "section triangulaire",
                "triangular section", [("b", b["raw"]), ("h", h["raw"])], None)
    return (bv * hv ** 3 / 12, hv * bv ** 3 / 12, bv * hv, hv / 2, r"I = \frac{b\,h^3}{12}", "I = b h³ / 12", "section rectangulaire",
            "rectangular section", [("b", b["raw"]), ("h", h["raw"])], None)


_SECTION_RE = (r"moment\s+(?:d'inertie\s+)?quadratique|second\s+moment\s+of\s+area|area\s+moment\s+of\s+inertia|"
               r"moment\s+of\s+inertia\s+of\s+(?:an?\s+|the\s+)?(?:\w+\s+){0,2}(?:cross[- ]?)?section|"
               r"(?:moment\s+d'inertie|inertie)\s+(?:de\s+(?:la\s+)?|d'une\s+)?section|section\s+modulus|module\s+de\s+flexion|"
               r"moment\s+d'inertie\s+de\s+flexion|(?:moment\s+d'inertie|moment\s+of\s+inertia)\s+(?:d'une\s+|of\s+an?\s+)?(?:poutre|beam|profil)")


def _second_moment(q, low, res):
    if not re.search(_SECTION_RE, low) and not (re.search(r"second\s+moment", low) and re.search(r"rectang|circ|area", low)):
        return False
    qs = _quantities(q)
    sec = _section_I(q, low, qs)
    if sec is None:
        raise ParseError(T("Précisez la section et ses dimensions, par ex. « moment quadratique d'une section rectangulaire b = 10 cm, h = 20 cm » ou « … circulaire D = 5 cm »."))
    I, I2, area, c, ftex, ftxt, fr, en, parts, J = sec
    _interp_parts(res, T("moment quadratique"), parts, pick(fr, en))
    res.add(T("Formule"), item(latex=ftex, text=ftxt))
    res.add(T("Moment quadratique"), [_q(_val(I), r"\mathrm{m^4}", "m⁴"), _q(_val(I * 10**8), r"\mathrm{cm^4}", "cm⁴")], primary=True)
    extra = []
    if I2 is not None:
        extra.append(_q(_val(I2 * 10**8), r"\mathrm{cm^4}", "cm⁴", caption=T("autour de l'autre axe (h b³/12)") if "rect" in en else T("autour de l'axe vertical")))
    extra.append(_q(_val(I / c * 10**6), r"\mathrm{cm^3}", "cm³", caption=T("module de flexion W = I / v (v : distance à la fibre extrême)")))
    extra.append(_q(_val(area * 10**4), r"\mathrm{cm^2}", "cm²", caption=T("aire de la section")))
    extra.append(_q(_val(sp.sqrt(I / area) * 100), r"\mathrm{cm}", "cm", caption=T("rayon de giration i = √(I/S)")))
    if J is not None:
        extra.append(_q(_val(J * 10**8), r"\mathrm{cm^4}", "cm⁴", caption=T("moment quadratique polaire J = 2 I (torsion)")))
    res.add(T("Autres valeurs"), extra)
    res.add(T("Remarque"), note(T("Moment quadratique (inertie de flexion) par rapport à l'axe neutre horizontal passant par le centre de gravité ; il ne dépend pas de la masse.")))
    return True


def _beam(q, low, res):
    if not re.search(r"\bpoutre|\bbeam\b|\bconsole\b|cantilever", low):
        return False
    if not re.search(r"fleche|deflection|deflexion|deformee|flexion|bending|moment\s+flechissant|bending\s+moment", low):
        return False
    cant = re.search(r"console|encastr|cantilever|porte-a-faux|fixed\s+at\s+one\s+end|built-in", low)
    simple = re.search(r"appui|appuy|simply\s+supported|simple\s+support|two\s+supports|deux\s+appuis|bi-?appuy|supported\s+at\s+both\s+ends", low)
    qs = _quantities(q)
    if not (cant or simple):
        raise ParseError(T("Précisez le type de poutre : console (encastrée à une extrémité) ou sur deux appuis, par ex. « flèche d'une poutre console F = 1 kN, L = 2 m, E = 200 GPa, I = 8e-6 m^4 »."))
    F = _get(qs, "F")
    w = _get(qs, "N/m")
    E, E_raw, mat = _material_E(q, low, qs)
    I = _get(qs, "I4")
    Iv, I_raw = (I["v"], I["raw"]) if I else (None, None)
    L = _get(qs, "L", ("L", "l")) or _near(q, qs, r"longueur|length|portee|span|long", "L")
    if Iv is None:
        b, h = _get(qs, "L", ("b",)), _get(qs, "L", ("h",))
        if b and h:
            Iv, I_raw = b["v"] * h["v"] ** 3 / 12, f"b h³/12 ({b['raw']} × {h['raw']})"
    missing = [n for n, v in (("F" if w is None else "q", F or w), ("L", L), ("E", E), ("I", Iv)) if v is None]
    if missing:
        raise ParseError(T("Il manque %(p)s : donnez la charge, la longueur L, le module E et le moment quadratique I, par ex. « flèche d'une poutre console F = 1 kN, L = 2 m, E = 200 GPa, I = 8e-6 m^4 ».",
                           p=", ".join(missing)))
    Lv = L["v"]
    EI = E * Iv
    if w is not None and F is None:
        qv = w["v"]
        if cant:
            dl, M, ftex, ftxt, case = qv * Lv ** 4 / (8 * EI), qv * Lv ** 2 / 2, r"f = \frac{q L^4}{8 E I}", "f = q L⁴ / (8 E I)", T("console, charge uniformément répartie")
        else:
            dl, M, ftex, ftxt, case = 5 * qv * Lv ** 4 / (384 * EI), qv * Lv ** 2 / 8, r"f = \frac{5 q L^4}{384 E I}", "f = 5 q L⁴ / (384 E I)", T("deux appuis, charge uniformément répartie")
        load = ("q", w["raw"])
        five = "" if cant else "5 \\times "
        num = rf"\frac{{{five}{_fmt(qv)[0]} \times {_fmt(Lv)[0]}^4}}{{{'8' if cant else '384'} \times {_fmt(E)[0]} \times {_fmt(Iv)[0]}}}"
    else:
        Fv = F["v"]
        if cant:
            dl, M, ftex, ftxt, case = Fv * Lv ** 3 / (3 * EI), Fv * Lv, r"f = \frac{F L^3}{3 E I}", "f = F L³ / (3 E I)", T("console, force à l'extrémité libre")
        else:
            dl, M, ftex, ftxt, case = Fv * Lv ** 3 / (48 * EI), Fv * Lv / 4, r"f = \frac{F L^3}{48 E I}", "f = F L³ / (48 E I)", T("deux appuis, force au milieu")
        load = ("F", F["raw"])
        num = rf"\frac{{{_fmt(Fv)[0]} \times {_fmt(Lv)[0]}^3}}{{{'3' if cant else '48'} \times {_fmt(E)[0]} \times {_fmt(Iv)[0]}}}"
    _interp_parts(res, T("flèche d'une poutre"), [load, ("L", L["raw"]), ("E", E_raw), ("I", I_raw)], case)
    res.add(T("Formule"), item(latex=ftex, text=ftxt, caption=case))
    res.add(T("Flèche maximale"), [item(latex=rf"f = {num} \approx {_fmt(dl)[0]}\;\mathrm{{m}}", text=f"f ≈ {_fmt(dl)[1]} m"),
                                   _q(_val(dl * 1000), r"\mathrm{mm}", "mm")], primary=True)
    extra = [_q(_val(M), r"\mathrm{N\cdot m}", "N·m", caption=T("moment fléchissant maximal") + (pick(" (à l'encastrement)", " (at the fixed end)") if cant else pick(" (au milieu)", " (at mid-span)"))),
             _q(_val(Lv / dl), "", "", caption=T("rapport L / f"))]
    if not cant:
        extra.append(note(T("Réactions d'appui : la moitié de la charge sur chaque appui.")))
    extra.append(note(T("Petites déformations, matériau élastique linéaire, poids propre négligé.")))
    res.add(T("Autres valeurs"), extra)
    return True


def _gears(q, low, res):
    belt = re.search(r"courroie|\bbelt\b", low)
    if not (re.search(r"engrenage|\bgears?\b|pignon|roue\s+dentee|\bdents\b|\bteeth\b|\bcogs?\b|gear\s+ratio|rapport\s+de\s+(?:transmission|reduction)", low) or belt):
        return False
    teeth = [(int(m.group(1)), m.group(0)) for m in re.finditer(r"(\d+)\s*(?:dents|teeth|t\b)", q)]
    if len(teeth) < 2:
        zs = re.findall(r"\b[Zz]\s*_?\s*([12])\s*=\s*(\d+)", q)
        teeth = [(int(v), f"Z{k} = {v}") for k, v in sorted(zs)] if len(zs) >= 2 else teeth
    qs = _quantities(q)
    if len(teeth) < 2 and belt:
        ds = [x for x in qs if x["kind"] == "L"]
        if len(ds) >= 2:
            teeth = [(ds[0]["v"], ds[0]["raw"]), (ds[1]["v"], ds[1]["raw"])]
    if len(teeth) < 2:
        if re.search(r"engrenage|gear|pignon|dents|teeth", low) and re.search(r"rapport|ratio", low):
            raise ParseError(T("Donnez les nombres de dents des deux roues, par ex. « rapport de transmission engrenages 20 dents et 60 dents »."))
        return False
    (z1, r1), (z2, r2) = teeth[0], teeth[-1]
    z1, z2 = sp.nsimplify(z1), sp.nsimplify(z2)
    i = z2 / z1
    word = (pick("poulie", "pulley") if belt and not re.search(r"dents|teeth", low) else pick("roue", "gear"))
    _interp_parts(res, T("transmission par courroie") if belt and not re.search(r"dents|teeth", low) else T("engrenage"),
                  [(pick("menante", "driver"), r1), (pick("menée", "driven"), r2)])
    sym = "D" if belt and not re.search(r"dents|teeth", low) else "Z"
    res.add(T("Formule"), item(latex=rf"i = \frac{{{sym}_2}}{{{sym}_1}} = \frac{{\omega_1}}{{\omega_2}} = \frac{{C_2}}{{C_1}}",
                               text=f"i = {sym}₂/{sym}₁ = ω₁/ω₂ = C₂/C₁"))
    res.add(T("Rapport de transmission"), [item(latex=rf"i = \frac{{{_fmt(z2)[0]}}}{{{_fmt(z1)[0]}}} = {_fmt(i)[0]}" if i.is_Rational and sp.sympify(i).q < 1000 else rf"i \approx {_fmt(i)[0]}",
                                                text=f"i = {_fmt(i)[1]}"),
                                           note(T("Réducteur : la roue menée tourne %(k)s fois moins vite et son couple est multiplié par %(k)s.", k=_fmt(i)[1]) if i > 1 else
                                                T("Multiplicateur : la roue menée tourne %(k)s fois plus vite et son couple est divisé par %(k)s.", k=_fmt(1 / i)[1]) if i < 1 else
                                                T("Rapport 1 : même vitesse, même couple."))], primary=True)
    extra = []
    w = _get(qs, "w")
    if w is not None:
        wout = w["v"] / i
        unit_rpm = re.search(r"tr/min|rpm|tours/min", w["unit"])
        if unit_rpm:
            extra.append(_q(_val(w["num"] / i), pick(r"\mathrm{tr/min}", r"\mathrm{rpm}"), pick("tr/min", "rpm"), caption=T("vitesse de la roue menée (entrée %(w)s)", w=w["raw"])))
        else:
            extra.append(_q(_val(wout), r"\mathrm{rad/s}", "rad/s", caption=T("vitesse de la roue menée (entrée %(w)s)", w=w["raw"])))
    C = _get(qs, "Nm")
    if C is not None:
        extra.append(_q(_val(C["v"] * i), r"\mathrm{N\cdot m}", "N·m", caption=T("couple de sortie (entrée %(c)s, rendement 100 %%)", c=C["raw"])))
    if len(teeth) > 2:
        extra.append(note(T("Roues intermédiaires (folles) : elles changent le sens de rotation mais pas le rapport.")))
    extra.append(note(T("Sans pertes : la puissance C ω se conserve ; avec un rendement η, le couple de sortie est multiplié par η.")))
    if sym == "Z":
        extra.append(note(T("Deux roues extérieures tournent en sens inverse.")))
    res.add(T("Autres valeurs"), extra)
    return True


def _pulleys(q, low, res):
    tackle = re.search(r"\bpalan|moufle|block\s+and\s+tackle|\btackle\b|poulies?\s+mobiles?|movable\s+pulleys?|systeme\s+de\s+poulies|pulley\s+system|"
                       r"compound\s+pulley", low)
    lever = re.search(r"\blevier|\blever\b", low)
    ma = re.search(r"avantage\s+mecanique|mechanical\s+advantage", low)
    if not (tackle or (lever and (ma or re.search(r"bras|\barm\b", low))) or (ma and re.search(r"poulie|pulley|brins|strands|ropes", low))):
        return False
    qs = _quantities(q)
    load = _get(qs, "m")
    W = load["v"] * _G if load else (_get(qs, "F")["v"] if _get(qs, "F") else None)
    W_raw = load["raw"] if load else (_get(qs, "F")["raw"] if _get(qs, "F") else None)
    if lever and not tackle:
        arms = [x for x in qs if x["kind"] == "L"]
        if len(arms) < 2 and not ma:
            return False          # « moment d'une force F = 10 N, bras de levier 0.5 m »: handle_physics_more
        if len(arms) < 2:
            raise ParseError(T("Donnez les deux bras de levier, par ex. « avantage mécanique d'un levier bras moteur 2 m, bras résistant 0.5 m »."))
        a1, a2 = arms[0], arms[1]
        k = a1["v"] / a2["v"]
        _interp_parts(res, T("levier"), [(pick("bras moteur", "effort arm"), a1["raw"]), (pick("bras résistant", "load arm"), a2["raw"])]
                      + ([(pick("charge", "load"), W_raw)] if W is not None else []))
        res.add(T("Formule"), item(latex=r"F \times d_F = R \times d_R \;\Rightarrow\; AM = \frac{d_F}{d_R}", text="F × dF = R × dR ⇒ AM = dF / dR"))
        res.add(T("Avantage mécanique"), _q(_val(k), "", ""), primary=True)
        extra = []
        if W is not None:
            extra.append(_q(_val(W / k), r"\mathrm{N}", "N", caption=T("force à exercer")))
        extra.append(note(T("Équilibre des moments par rapport au point d'appui (pivot).")))
        res.add(T("Autres valeurs"), extra)
        return True
    mn = re.search(r"(\d+)\s*(?:brins|strands|ropes|rope\s+segments|segments|cordes|poulies|pulleys|sheaves|reas)", low) or re.search(r"\bn\s*=\s*(\d+)", low)
    if not mn:
        raise ParseError(T("Donnez le nombre de brins porteurs, par ex. « avantage mécanique d'un palan à 4 brins »."))
    n = int(mn.group(1))
    if n < 1 or n > 100:
        raise ParseError(T("Nombre de brins non valable."))
    _interp_parts(res, T("palan"), [(pick("brins porteurs", "supporting strands"), str(n))] + ([(pick("charge", "load"), W_raw)] if W is not None else []))
    res.add(T("Formule"), item(latex=r"AM = n,\quad F = \frac{P}{n},\quad d_{\text{" + pick("corde", "rope") + r"}} = n\,h",
                               text=pick("AM = n, F = P/n, longueur de corde tirée = n h", "MA = n, F = W/n, rope pulled = n h")))
    res.add(T("Avantage mécanique"), _q(sp.Integer(n), "", ""), primary=True)
    extra = []
    if W is not None:
        extra.append(_q(_val(W / n), r"\mathrm{N}", "N", caption=T("force à exercer (palan idéal)")))
    hq = _near(q, qs, r"hauteur|height|lever|soulever|lift|raise|de", "L")
    if hq is not None:
        extra.append(_q(_val(n * hq["v"]), r"\mathrm{m}", "m", caption=T("longueur de corde à tirer pour lever de %(h)s", h=hq["raw"])))
    extra.append(note(T("Palan idéal (poulies sans frottement ni masse) : la force est divisée par n, mais il faut tirer n fois plus de corde ; le travail est le même.")))
    extra.append(note(T("n compte les brins qui soutiennent la poulie mobile (pour un palan classique, autant que de poulies).")))
    res.add(T("Autres valeurs"), extra)
    return True


def _spring(q, low, res):
    if not re.search(r"ressort|spring|oscillateur\s+harmonique|harmonic\s+oscillator|masse-ressort|mass-spring", low):
        return False
    if re.search(r"allongement|elongation|extension|stretch|compression|raccourcissement", low) and not re.search(r"periode|period|frequen", low):
        qs = _quantities(q)
        k, F, m = _get(qs, "N/m"), _get(qs, "F"), _get(qs, "m")
        if k is None or (F is None and m is None):
            return False
        Fv, F_raw = (F["v"], F["raw"]) if F is not None else (m["v"] * _G, m["raw"])
        x = Fv / k["v"]
        _interp_parts(res, T("loi de Hooke"), [("k", k["raw"]), ("F" if F is not None else "m", F_raw)])
        _phys_pods(res, T("Allongement"), r"x = \frac{F}{k}", "x = F / k",
                   rf"x = \frac{{{_fmt(Fv)[0]}}}{{{_fmt(k['v'])[0]}}}", _val(x), r"\mathrm{m}", "m",
                   [_q(_val(x * 100), r"\mathrm{cm}", "cm"), _q(_val(k["v"] * x ** 2 / 2), r"\mathrm{J}", "J", caption=T("énergie élastique ½ k x²"))]
                   + ([note(T("Poids de la masse suspendue : F = m g, %(g)s.", g=_g()))] if F is None else []))
        return True
    if not re.search(r"periode|period|frequence|frequency|pulsation|angular\s+frequency|oscill", low):
        return False
    qs = _quantities(q)
    m = _get(qs, "m")
    k = _get(qs, "N/m")
    Tq = _get(qs, "t", ("T",))
    if m is None or (k is None and Tq is None):
        raise ParseError(T("Donnez la masse et la raideur, par ex. « période d'un ressort masse 0.5 kg, k = 200 N/m »."))
    if k is None:
        kv = 4 * sp.pi ** 2 * m["v"] / Tq["v"] ** 2
        _interp_parts(res, T("oscillateur masse-ressort"), [("m", m["raw"]), ("T", Tq["raw"])])
        _phys_pods(res, T("Raideur"), r"k = \frac{4\pi^2 m}{T^2}", "k = 4π² m / T²", rf"k = \frac{{4\pi^2 \times {_fmt(m['v'])[0]}}}{{{_fmt(Tq['v'])[0]}^2}}",
                   _val(kv), r"\mathrm{N/m}", "N/m", [])
        return True
    w = sp.sqrt(k["v"] / m["v"])
    Tp = 2 * sp.pi / w
    A = _get(qs, "L", ("A", "a", "x0", "X0", "Xm", "xm")) or _near(q, qs, r"amplitude", "L")
    _interp_parts(res, T("oscillateur masse-ressort"), [("m", m["raw"]), ("k", k["raw"])] + ([("A", A["raw"])] if A else []))
    _phys_pods(res, T("Période propre"), r"T_0 = 2\pi\sqrt{\frac{m}{k}}", "T₀ = 2π √(m/k)",
               rf"T_0 = 2\pi\sqrt{{\frac{{{_fmt(m['v'])[0]}}}{{{_fmt(k['v'])[0]}}}}}", _val(Tp), r"\mathrm{s}", "s", [])
    extra = [_q(_val(1 / Tp), r"\mathrm{Hz}", "Hz", caption=T("fréquence propre f₀ = 1/T₀")),
             _q(_val(w), r"\mathrm{rad/s}", "rad/s", caption=T("pulsation ω₀ = √(k/m)"))]
    if A is not None:
        extra += [_q(_val(A["v"] * w), r"\mathrm{m/s}", "m/s", caption=T("vitesse maximale A ω₀")),
                  _q(_val(A["v"] * w ** 2), r"\mathrm{m/s^2}", "m/s²", caption=T("accélération maximale A ω₀²")),
                  _q(_val(k["v"] * A["v"] ** 2 / 2), r"\mathrm{J}", "J", caption=T("énergie mécanique ½ k A²"))]
    extra.append(note(T("Oscillations libres non amorties ; la période ne dépend pas de l'amplitude.")))
    res.add(T("Autres valeurs"), extra)
    return True


# ================================================================== electromagnetism

def _emf(q, low, res):
    fem = re.search(r"force\s+electromotrice|\bf\.\s*e\.\s*m\b|\bfem\b|\bemf\b|electromotive\s+force|tension\s+induite|induced\s+voltage", low)
    induction = re.search(r"indui|induced|induction|faraday|lenz|\bflux\b|spires|\bturns\b|bobine|\bcoil\b|\bwb\b|weber|tige|\brod\b|rails?", low)
    if not (fem and induction or re.search(r"loi\s+de\s+faraday|faraday'?s?\s+law|loi\s+de\s+lenz|lenz'?s?\s+law|induction\s+electromagnetique|"
                                            r"electromagnetic\s+induction", low)):
        return False
    if re.search(r"electroly|electrolys|depot|deposit|masse\s+de\s+metal", low):
        return False
    qs = _quantities(q)
    N = _get(qs, None, ("N",))
    mN = re.search(r"(\d+)\s*(?:spires|turns|tours|loops)", low)
    n_turns = N["v"] if N is not None and N["kind"] is None else (sp.Integer(mN.group(1)) if mN else sp.Integer(1))
    n_raw = N["raw"] if N is not None and N["kind"] is None else (mN.group(1) if mN else None)
    fluxes = [x for x in qs if x["kind"] == "Wb"]
    dt = _get(qs, "t")
    Bs = [x for x in qs if x["kind"] == "B"]
    S = _get(qs, "S")
    Lr = _get(qs, "L")
    v = _get(qs, "v")
    R = _get(qs, "R")
    parts = []
    if n_raw:
        parts.append(("N", n_raw))
    if fluxes and dt is not None:
        if len(fluxes) >= 2 and not (fluxes[0]["lab"] or "").startswith("Δ"):
            dphi = fluxes[1]["v"] - fluxes[0]["v"]
            parts += [("Φ₁", fluxes[0]["raw"]), ("Φ₂", fluxes[1]["raw"])]
            dphi_tex = rf"({_fmt(fluxes[1]['v'])[0]} - {_fmt(fluxes[0]['v'])[0]})"
        else:
            dphi = fluxes[0]["v"]
            parts.append(("ΔΦ", fluxes[0]["raw"]))
            dphi_tex = _fmt(dphi)[0]
    elif len(Bs) >= 2 and S is not None and dt is not None:
        dphi = (Bs[1]["v"] - Bs[0]["v"]) * S["v"]
        parts += [("B₁", Bs[0]["raw"]), ("B₂", Bs[1]["raw"]), ("S", S["raw"])]
        dphi_tex = rf"({_fmt(Bs[1]['v'])[0]} - {_fmt(Bs[0]['v'])[0]}) \times {_fmt(S['v'])[0]}"
    elif Bs and Lr is not None and v is not None:
        e = Bs[0]["v"] * Lr["v"] * v["v"]
        _interp_parts(res, T("tige en mouvement dans un champ magnétique"), [("B", Bs[0]["raw"]), ("ℓ", Lr["raw"]), ("v", v["raw"])])
        _phys_pods(res, T("Force électromotrice induite"), r"e = B\,\ell\,v", "e = B ℓ v",
                   rf"e = {_fmt(Bs[0]['v'])[0]} \times {_fmt(Lr['v'])[0]} \times {_fmt(v['v'])[0]}", _val(e), r"\mathrm{V}", "V",
                   ([_q(_val(e / R["v"]), r"\mathrm{A}", "A", caption=T("courant induit I = e/R"))] if R else [])
                   + [note(T("Tige perpendiculaire au champ et à sa vitesse (rails de Laplace)."))])
        return True
    else:
        raise ParseError(T("Donnez le nombre de spires, la variation de flux et sa durée, par ex. « force électromotrice induite N = 100, ΔΦ = 0.02 Wb en 0.1 s »."))
    parts.append(("Δt", dt["raw"]))
    e = -n_turns * dphi / dt["v"]
    _interp_parts(res, T("loi de Faraday"), parts)
    res.add(T("Formule"), item(latex=r"e = -N\,\frac{\Delta\Phi}{\Delta t}", text="e = −N ΔΦ/Δt"))
    res.add(T("Force électromotrice induite"), [item(latex=rf"e = -{_fmt(n_turns)[0]} \times \frac{{{dphi_tex}}}{{{_fmt(dt['v'])[0]}}} = {_fmt(e)[0]}\;\mathrm{{V}}",
                                                     text=f"e = {_fmt(e)[1]} V"),
                                                _q(_val(abs(e)), r"\mathrm{V}", "V", caption=T("valeur absolue |e|"))], primary=True)
    extra = []
    if R is not None:
        extra.append(_q(_val(abs(e) / R["v"]), r"\mathrm{A}", "A", caption=T("courant induit I = |e|/R (R = %(r)s)", r=R["raw"])))
    extra.append(note(T("Le signe moins traduit la loi de Lenz : le courant induit s'oppose à la variation du flux qui lui donne naissance.")))
    extra.append(note(T("Valeur moyenne sur Δt ; Φ = B S cos θ en webers (Wb).")))
    res.add(T("Autres valeurs"), extra)
    return True


def _cyclotron(q, low, res):
    if not re.search(r"cyclotron|rayon\s+(?:de\s+(?:la\s+)?)?(?:trajectoire|giration|courbure|du\s+cercle|de\s+larmor)|larmor|gyroradius|"
                     r"radius\s+of\s+(?:the\s+)?(?:path|orbit|trajectory|circle|curvature)|frequence\s+cyclotron|gyrofrequency", low):
        return False
    qs = _quantities(q)
    B = _get(qs, "B")
    if B is None:
        return False
    key = _particle(low)
    mlab = _get(qs, "m")
    if key is None and mlab is None:
        raise ParseError(T("Précisez la particule (électron, proton, particule α) ou sa masse et sa charge."))
    if key is not None:
        m, z, pfr, pen = _PARTICLES[key]
    else:
        m, z, pfr, pen = mlab["v"], 1, T("particule"), "particle"
    if z == 0:
        raise ParseError(T("Le neutron n'a pas de charge : sa trajectoire n'est pas courbée par le champ magnétique."))
    qc = z * _E_CHARGE
    v = _get(qs, "v")
    Ek = _get(qs, "E")
    parts = [(pick("particule", "particle"), pick(pfr, pen))]
    if v is None and Ek is not None:
        vv = sp.sqrt(2 * Ek["v"] / m)
        parts.append(("Ec" if pick(1, 0) else "KE", Ek["raw"]))
    elif v is not None:
        vv = v["v"]
        parts.append(("v", v["raw"]))
    else:
        raise ParseError(T("Donnez la vitesse (ou l'énergie cinétique) de la particule, par ex. « v = 1e6 m/s »."))
    parts.append(("B", B["raw"]))
    r = m * vv / (qc * B["v"])
    omega = qc * B["v"] / m
    f = omega / (2 * sp.pi)
    _interp_parts(res, T("particule chargée dans un champ magnétique uniforme"), parts)
    _phys_pods(res, T("Rayon de la trajectoire"), r"R = \frac{m\,v}{|q|\,B}", "R = m v / (|q| B)",
               rf"R = \frac{{{_fmt(m)[0]} \times {_fmt(vv)[0]}}}{{{_fmt(qc)[0]} \times {_fmt(B['v'])[0]}}}", _val(r), r"\mathrm{m}", "m", [])
    extra = []
    if r < sp.Rational(1, 10):
        extra.append(_q(_val(r * 1000), r"\mathrm{mm}", "mm"))
    extra += [_q(_val(f), r"\mathrm{Hz}", "Hz", caption=T("fréquence cyclotron f = |q| B / (2π m)")),
              _q(_val(1 / f), r"\mathrm{s}", "s", caption=T("période T = 2π m / (|q| B)")),
              _q(_val(omega), r"\mathrm{rad/s}", "rad/s", caption=T("pulsation ω = |q| B / m")),
              _q(_val(qc * vv * B["v"]), r"\mathrm{N}", "N", caption=T("force de Lorentz F = |q| v B"))]
    if vv > _C / 10:
        extra.append(note(T("v dépasse 10 % de c : un calcul relativiste (R = γ m v / (|q| B)) est plus juste.")))
    extra.append(note(T("Vitesse perpendiculaire au champ : mouvement circulaire uniforme ; la période ne dépend pas de la vitesse.")))
    res.add(T("Autres valeurs"), extra)
    return True


# ================================================================== modern physics

_RYDBERG_H = sp.Rational("1.09677583e7")     # m⁻¹, Rydberg constant for hydrogen (reduced mass)
_SERIES = {1: ("Lyman", "UV"), 2: ("Balmer", ""), 3: ("Paschen", "IR"), 4: ("Brackett", "IR"), 5: ("Pfund", "IR"), 6: ("Humphreys", "IR")}
_BALMER_NAMES = {3: "α", 4: "β", 5: "γ", 6: "δ", 7: "ε"}
_A0 = sp.Rational("5.29177210903e-11")


def _band(lam_nm):
    lam = float(lam_nm)
    if lam < 380:
        return T("ultraviolet")
    if lam > 750:
        return T("infrarouge")
    for lim, fr in ((450, T("visible, violet")), (495, T("visible, bleu")), (570, T("visible, vert")), (590, T("visible, jaune")),
                    (620, T("visible, orange")), (751, T("visible, rouge"))):
        if lam < lim:
            return fr
    return T("visible, rouge")


def _hydrogen(q, low, res):
    if not re.search(r"hydrog[eè]ne|hydrogen|\bbohr\b|rydberg|balmer|lyman|paschen|brackett|pfund", low):
        return False
    if not re.search(r"niveau|level|energie|energy|transition|raie|\bline|longueur\s+d'onde|wavelength|serie|series|spectre|spectrum|ionisation|ionization|"
                     r"orbite|orbit|modele|model|photon|emis|absor", low):
        return False
    if re.search(r"liaison|binding|masse|mass\b|molaire|molar|isotope|pile|fuel\s+cell|combustion|ph\b|liaisons?\s+hydrog", low):
        return False
    ns = [int(x) for x in re.findall(r"\bn\s*_?\s*(?:[if12₁₂]|initial|final)?\s*=\s*(\d+)", low)]
    mt = re.search(r"(?:de\s+|from\s+|entre\s+|between\s+)?(?:n\s*=\s*)?(\d+)\s*(?:→|->|vers|to|a|à|et|and)\s*(?:n\s*=\s*)?(\d+)", low)
    if len(ns) < 2 and mt and int(mt.group(1)) < 50 and int(mt.group(2)) < 50:
        ns = [int(mt.group(1)), int(mt.group(2))]
    series = next((k for k, (name, _) in _SERIES.items() if name.lower() in low), None)
    if len(ns) == 1 and series is not None and ns[0] != series:
        ns = [ns[0], series]
    E1 = sp.Rational("13.6")
    if len(ns) >= 2 and ns[0] != ns[1] and min(ns[:2]) >= 1:
        ni, nf = ns[0], ns[1]
        lo_, hi_ = min(ni, nf), max(ni, nf)
        inv = _RYDBERG_H * (sp.Rational(1, lo_ ** 2) - sp.Rational(1, hi_ ** 2))
        lam = 1 / inv
        lam_nm = lam * 10**9
        dE = _H * _C / lam
        name, _ = _SERIES.get(lo_, (None, None))
        emis = ni > nf
        label = (f"H{_BALMER_NAMES[hi_]}" if lo_ == 2 and hi_ in _BALMER_NAMES else (f"Lyman {_BALMER_NAMES[hi_ + 1]}" if lo_ == 1 and hi_ + 1 in _BALMER_NAMES else None))
        _interp_parts(res, T("atome d'hydrogène, transition"), [("n", f"{ni} → {nf}")], T("émission") if emis else T("absorption"))
        res.add(T("Formule"), item(latex=r"\frac{1}{\lambda} = R_H\left(\frac{1}{n_1^2} - \frac{1}{n_2^2}\right),\quad E_n = -\frac{13.6\ \mathrm{eV}}{n^2}",
                                   text="1/λ = R_H (1/n₁² − 1/n₂²), En = −13.6 eV / n²"))
        res.add(T("Longueur d'onde"), [item(latex=rf"\lambda = \frac{{1}}{{{_fmt(_RYDBERG_H)[0]} \times \left(\frac{{1}}{{{lo_}^2}} - \frac{{1}}{{{hi_}^2}}\right)}} \approx {_fmt(lam_nm)[0]}\;\mathrm{{nm}}",
                                            text=f"λ ≈ {_fmt(lam_nm)[1]} nm"),
                                       note(_band(lam_nm) + (f" — {label}" if label else ""))], primary=True)
        extra = [_q(_val(E1 * (sp.Rational(1, lo_ ** 2) - sp.Rational(1, hi_ ** 2))), r"\mathrm{eV}", "eV", caption=T("énergie du photon |ΔE| = 13,6 (1/n₁² − 1/n₂²)")),
                 _q(_val(dE), r"\mathrm{J}", "J", caption=T("énergie du photon en joules")),
                 _q(_val(_C / lam), r"\mathrm{Hz}", "Hz", caption=T("fréquence ν = c / λ"))]
        if name:
            extra.append(note(T("Série de %(s)s (niveau inférieur n = %(n)s).", s=name, n=lo_)))
        extra.append(note(T("Émission : l'électron descend de n = %(a)s à n = %(b)s et un photon est émis.", a=ni, b=nf) if emis else
                          T("Absorption : un photon fait monter l'électron de n = %(a)s à n = %(b)s.", a=ni, b=nf)))
        extra.append(note(T("R_H = 1,0968 × 10⁷ m⁻¹ ; longueur d'onde dans le vide.")))
        res.add(T("Autres valeurs"), extra)
        return True
    if series is not None and not ns:
        rows = []
        for hi_ in range(series + 1, series + 6):
            lam_nm = 10**9 / (_RYDBERG_H * (sp.Rational(1, series ** 2) - sp.Rational(1, hi_ ** 2)))
            rows.append((hi_, lam_nm))
        limit = 10**9 / (_RYDBERG_H / series ** 2)
        name = _SERIES[series][0]
        label = T("série de %(s)s de l'hydrogène", s=name)
        res.interpretation(rf"\text{{{label}}}", label)
        res.add(T("Formule"), item(latex=rf"\frac{{1}}{{\lambda}} = R_H\left(\frac{{1}}{{{series}^2}} - \frac{{1}}{{n^2}}\right),\ n > {series}",
                                   text=f"1/λ = R_H (1/{series}² − 1/n²), n > {series}"))
        tab = (r"\begin{array}{c|c} n & \lambda\ (\mathrm{nm}) \\ \hline " + r" \\ ".join(f"{n_} \\to {series} & {_fmt(l, 5)[0]}" for n_, l in rows)
               + rf" \\ \infty \to {series} & {_fmt(limit, 5)[0]}" + r"\end{array}")
        res.add(T("Raies"), item(latex=tab, text=pick(" ; ", "; ").join(f"{n_} → {series}{colon()}{_fmt(l, 5)[1]} nm" for n_, l in rows)
                                 + pick(" ; ", "; ") + f"∞ → {series}{colon()}{_fmt(limit, 5)[1]} nm"), primary=True)
        res.add(T("Remarque"), note(T("La dernière ligne est la limite de la série (ionisation depuis n = %(n)s).", n=series)))
        return True
    if len(ns) == 1 and ns[0] >= 1:
        n = ns[0]
        En = -E1 / n ** 2
        _interp_parts(res, T("atome d'hydrogène"), [("n", str(n))])
        res.add(T("Formule"), item(latex=r"E_n = -\frac{13.6\ \mathrm{eV}}{n^2},\quad r_n = n^2 a_0", text="En = −13.6 eV / n², rn = n² a₀"))
        res.add(T("Énergie du niveau"), [_q(_val(En), r"\mathrm{eV}", "eV"), _q(_val(En * _EV), r"\mathrm{J}", "J")], primary=True)
        res.add(T("Autres valeurs"), [_q(_val(n ** 2 * _A0), r"\mathrm{m}", "m", caption=T("rayon de l'orbite de Bohr r = n² a₀")),
                                      _q(_val(-En), r"\mathrm{eV}", "eV", caption=T("énergie d'ionisation depuis ce niveau"))])
        return True
    if re.search(r"ionisation|ionization", low):
        _interp_parts(res, T("atome d'hydrogène"), [("n", "1 → ∞")])
        res.add(T("Formule"), item(latex=r"E_i = E_\infty - E_1 = 13.6\ \mathrm{eV}", text="Ei = E∞ − E1 = 13.6 eV"))
        res.add(T("Énergie d'ionisation"), [_q(E1, r"\mathrm{eV}", "eV"), _q(_val(E1 * _EV), r"\mathrm{J}", "J"),
                                             _q(_val(E1 * _EV * sp.Rational("6.02214076e23") / 1000), r"\mathrm{kJ/mol}", "kJ/mol")], primary=True)
        res.add(T("Autres valeurs"), [_q(_val(10**9 / _RYDBERG_H), r"\mathrm{nm}", "nm", caption=T("longueur d'onde maximale du photon ionisant (limite de Lyman)")),
                                      note(T("Depuis le niveau fondamental n = 1 ; depuis le niveau n, il faut 13,6/n² eV."))])
        return True
    # all levels
    rows = [(n, -E1 / n ** 2) for n in range(1, 7)]
    label = T("niveaux d'énergie de l'atome d'hydrogène")
    res.interpretation(rf"\text{{{label}}}", label)
    res.add(T("Formule"), item(latex=r"E_n = -\frac{13.6\ \mathrm{eV}}{n^2}", text="En = −13.6 eV / n²"))
    tab = (r"\begin{array}{c|c|c} n & E_n\ (\mathrm{eV}) & r_n\ (\mathrm{nm}) \\ \hline "
           + r" \\ ".join(f"{n} & {_fmt(E, 4)[0]} & {_fmt(n ** 2 * _A0 * 10**9, 4)[0]}" for n, E in rows) + r" \\ \infty & 0 & \infty \end{array}")
    res.add(T("Niveaux d'énergie"), item(latex=tab, text=pick(" ; ", "; ").join(f"E{n} = {_fmt(E, 4)[1]} eV" for n, E in rows)), primary=True)
    res.add(T("Autres valeurs"), [_q(E1, r"\mathrm{eV}", "eV", caption=T("énergie d'ionisation (depuis n = 1)")),
                                  _q(_val(_A0), r"\mathrm{m}", "m", caption=T("rayon de Bohr a₀")),
                                  note(T("Modèle de Bohr : niveaux quantifiés ; E = 0 correspond à l'électron libéré (ionisation)."))])
    return True


def _heisenberg(q, low, res):
    if not (re.search(r"heisenberg|principe\s+d'incertitude|relations?\s+d'incertitude|indetermination|uncertainty\s+principle", low)
            or re.search(r"incertitude|uncertainty", low) and re.search(r"Δ\s*[xp]\b|delta\s*[xp]\b|quantite\s+de\s+mouvement|momentum|electron|proton|neutron", q + " " + low)):
        return False
    qs = _quantities(q)
    dx = _get(qs, "L", ("Δx", "dx", "Δ x")) or _near(q, qs, r"position|incertitude\s+sur\s+la\s+position|uncertainty\s+in\s+position|confine\w*|taille|size|atome|atom", "L") \
        or _get(qs, "L")
    dt = _get(qs, "t", ("Δt", "dt", "τ")) or _get(qs, "t")
    key = _particle(low)
    m_lab = _get(qs, "m")
    if dx is None and dt is None:
        if re.search(r"principe|principle|relation", low):
            res.interpretation(r"\text{" + T("principe d'incertitude de Heisenberg") + "}", T("principe d'incertitude de Heisenberg"))
            res.add(T("Formule"), item(latex=r"\Delta x\,\Delta p \geq \frac{\hbar}{2},\quad \Delta E\,\Delta t \gtrsim \frac{\hbar}{2}", text="Δx Δp ≥ ħ/2, ΔE Δt ≳ ħ/2"), primary=True)
            res.add(T("Remarque"), note(T("ħ = h/(2π) ≈ 1,0546 × 10⁻³⁴ J·s ; on ne peut pas connaître à la fois exactement la position et la quantité de mouvement.")))
            return True
        raise ParseError(T("Donnez l'incertitude sur la position, par ex. « principe d'incertitude de Heisenberg Δx = 1e-10 m pour un électron »."))
    if dx is not None:
        dp = _HBAR / (2 * dx["v"])
        parts = [("Δx", dx["raw"])]
        if key or m_lab:
            parts.append((pick("particule", "particle"), pick(*_PARTICLES[key][2:]) if key else m_lab["raw"]))
        _interp_parts(res, T("principe d'incertitude de Heisenberg"), parts)
        res.add(T("Formule"), item(latex=r"\Delta x\,\Delta p \geq \frac{\hbar}{2} \;\Rightarrow\; \Delta p \geq \frac{\hbar}{2\,\Delta x}", text="Δx Δp ≥ ħ/2 ⇒ Δp ≥ ħ / (2 Δx)"))
        res.add(T("Incertitude minimale sur la quantité de mouvement"),
                item(latex=rf"\Delta p \geq \frac{{1.054572 \times 10^{{-34}}}}{{2 \times {_fmt(dx['v'])[0]}}} \approx {_fmt(dp)[0]}\;\mathrm{{kg\,m/s}}",
                     text=f"Δp ≥ {_fmt(dp)[1]} kg·m/s"), primary=True)
        extra = []
        if key or m_lab:
            m = _PARTICLES[key][0] if key else m_lab["v"]
            dv = dp / m
            extra.append(_q(_val(dv), r"\mathrm{m/s}", "m/s", caption=T("incertitude minimale sur la vitesse Δv = Δp / m")))
            ek = dp ** 2 / (2 * m)
            extra.append(_q(_val(ek / _EV), r"\mathrm{eV}", "eV", caption=T("énergie cinétique minimale associée (Δp)²/(2m)")))
            if dv > _C / 10:
                extra.append(note(T("Δv est relativiste : l'estimation n'est qu'un ordre de grandeur.")))
        extra.append(note(T("ħ = h/(2π) ≈ 1,0546 × 10⁻³⁴ J·s ; avec la forme Δx Δp ≳ h, on obtient un ordre de grandeur environ 12 fois plus grand.")))
        res.add(T("Autres valeurs"), extra)
        return True
    dE = _HBAR / (2 * dt["v"])
    _interp_parts(res, T("relation temps-énergie"), [("Δt", dt["raw"])])
    res.add(T("Formule"), item(latex=r"\Delta E\,\Delta t \gtrsim \frac{\hbar}{2}", text="ΔE Δt ≳ ħ/2"))
    res.add(T("Incertitude minimale sur l'énergie"), [_q(_val(dE), r"\mathrm{J}", "J"), _q(_val(dE / _EV), r"\mathrm{eV}", "eV")], primary=True)
    res.add(T("Autres valeurs"), [_q(_val(dE / _H), r"\mathrm{Hz}", "Hz", caption=T("largeur en fréquence ΔE / h"))])
    return True


_COMPTON = _H / (sp.Rational("9.1093837015e-31") * _C)


def _compton(q, low, res):
    if not re.search(r"compton", low):
        return False
    qs = _quantities(q)
    ang = _get(qs, "ang") or _get(qs, None, ("θ", "theta", "φ"))
    lam = next((x for x in qs if x["kind"] == "L" and x["v"] < sp.Rational(1, 10**6)), None)
    E = _get(qs, "E")
    if ang is None:
        if re.search(r"longueur\s+d'onde\s+de\s+compton|compton\s+wavelength", low):
            res.interpretation(r"\text{" + T("longueur d'onde de Compton de l'électron") + "}", T("longueur d'onde de Compton de l'électron"))
            _phys_pods(res, T("Longueur d'onde de Compton"), r"\lambda_C = \frac{h}{m_e c}", "λC = h / (me c)",
                       r"\lambda_C = \frac{6.62607 \times 10^{-34}}{9.10938 \times 10^{-31} \times 299792458}", _val(_COMPTON), r"\mathrm{m}", "m",
                       [_q(_val(_COMPTON * 10**12), r"\mathrm{pm}", "pm")])
            return True
        raise ParseError(T("Donnez l'angle de diffusion, par ex. « effet Compton à 90° » ou « décalage Compton θ = 60°, λ = 71 pm »."))
    th = ang["v"] * sp.pi / 180 if ang["kind"] == "ang" or ang["kind"] is None else ang["v"]
    dl = _COMPTON * (1 - sp.cos(th))
    parts = [("θ", ang["raw"] if ang["kind"] == "ang" else ang["raw"] + "°")]
    if lam is None and E is not None:
        lam_v = _H * _C / E["v"]
        parts.append(("E", E["raw"]))
    elif lam is not None:
        lam_v = lam["v"]
        parts.append(("λ", lam["raw"]))
    else:
        lam_v = None
    _interp_parts(res, T("effet Compton"), parts)
    res.add(T("Formule"), item(latex=r"\Delta\lambda = \lambda' - \lambda = \frac{h}{m_e c}\,(1 - \cos\theta)", text="Δλ = λ′ − λ = h/(me c) (1 − cos θ)"))
    res.add(T("Décalage Compton"), [item(latex=rf"\Delta\lambda = {_fmt(_COMPTON)[0]} \times (1 - \cos {_fmt(ang['v'])[0]}^\circ) \approx {_fmt(dl)[0]}\;\mathrm{{m}}",
                                         text=f"Δλ ≈ {_fmt(dl)[1]} m"),
                                    _q(_val(dl * 10**12), r"\mathrm{pm}", "pm")], primary=True)
    extra = []
    if lam_v is not None:
        lp = lam_v + dl
        E0, E1 = _H * _C / lam_v, _H * _C / lp
        extra += [_q(_val(lp * 10**12), r"\mathrm{pm}", "pm", caption=T("longueur d'onde diffusée λ′")),
                  _q(_val(E1 / _EV / 1000), r"\mathrm{keV}", "keV", caption=T("énergie du photon diffusé")),
                  _q(_val((E0 - E1) / _EV / 1000), r"\mathrm{keV}", "keV", caption=T("énergie cinétique de l'électron de recul"))]
    extra.append(_q(_val(_COMPTON * 10**12), r"\mathrm{pm}", "pm", caption=T("longueur d'onde de Compton de l'électron h/(me c)")))
    extra.append(note(T("Le décalage ne dépend que de l'angle ; il est maximal (2 h/(me c) ≈ 4,85 pm) pour une rétrodiffusion à 180°.")))
    res.add(T("Autres valeurs"), extra)
    return True


def _box(q, low, res):
    if not re.search(r"particule\s+dans\s+une\s+boite|boite\s+(?:quantique|de\s+potentiel)|puits\s+(?:de\s+potentiel\s+)?infini|puits\s+quantique|"
                     r"particle\s+in\s+a\s+(?:1d\s+|one[- ]dimensional\s+)?box|infinite\s+(?:square\s+|potential\s+)?well|quantum\s+well", low):
        return False
    qs = _quantities(q)
    L = _get(qs, "L", ("L", "a", "l")) or _get(qs, "L")
    if L is None:
        res.interpretation(r"\text{" + T("particule dans une boîte") + "}", T("particule dans une boîte"))
        res.add(T("Formule"), item(latex=r"E_n = \frac{n^2 h^2}{8 m L^2},\quad \psi_n(x) = \sqrt{\tfrac{2}{L}}\,\sin\frac{n\pi x}{L}",
                                   text="En = n² h² / (8 m L²), ψn(x) = √(2/L) sin(nπx/L)"), primary=True)
        res.add(T("Remarque"), note(T("Puits infini de largeur L : énergies quantifiées, croissant comme n² ; l'énergie minimale n'est pas nulle.")))
        return True
    key = _particle(low) or "electron"
    m, _, pfr, pen = _PARTICLES[key]
    E1 = _H ** 2 / (8 * m * L["v"] ** 2)
    _interp_parts(res, T("particule dans une boîte"), [("L", L["raw"]), (pick("particule", "particle"), pick(pfr, pen))])
    res.add(T("Formule"), item(latex=r"E_n = \frac{n^2 h^2}{8 m L^2}", text="En = n² h² / (8 m L²)"))
    rows = [(n, n ** 2 * E1) for n in range(1, 5)]
    tab = (r"\begin{array}{c|c|c} n & E_n\ (\mathrm{J}) & E_n\ (\mathrm{eV}) \\ \hline "
           + r" \\ ".join(f"{n} & {_fmt(E, 4)[0]} & {_fmt(E / _EV, 4)[0]}" for n, E in rows) + r"\end{array}")
    t_item = item(latex=tab, text=pick(" ; ", "; ").join(f"E{n} ≈ {_fmt(E / _EV, 4)[1]} eV" for n, E in rows))
    t_item["narrow"] = (r"\begin{array}{c|c} n & E_n\ (\mathrm{eV}) \\ \hline " + r" \\ ".join(f"{n} & {_fmt(E / _EV, 4)[0]}" for n, E in rows) + r"\end{array}")
    res.add(T("Niveaux d'énergie"), t_item, primary=True)
    lam21 = _H * _C / (3 * E1)
    res.add(T("Autres valeurs"), [_q(_val(E1 / _EV), r"\mathrm{eV}", "eV", caption=T("énergie fondamentale E₁")),
                                  _q(_val(lam21 * 10**9), r"\mathrm{nm}", "nm", caption=T("longueur d'onde de la transition 2 → 1")),
                                  note(T("Puits infini à une dimension ; les énergies croissent comme n² et diminuent comme 1/L²."))])
    return True


# ================================================================== heat conduction

_CONDUCTIVITY = {   # W/(m·K)
    "laine de verre": (sp.Rational("0.04"), "laine de verre", "glass wool"), "glass wool": (sp.Rational("0.04"), "laine de verre", "glass wool"),
    "polystyrene": (sp.Rational("0.035"), "polystyrène", "polystyrene"), "brique": (sp.Rational("0.84"), "brique", "brick"),
    "brick": (sp.Rational("0.84"), "brique", "brick"), "beton": (sp.Rational("1.4"), "béton", "concrete"), "concrete": (sp.Rational("1.4"), "béton", "concrete"),
    "verre": (sp.Rational("1.0"), "verre", "glass"), "glass": (sp.Rational("1.0"), "verre", "glass"), "bois": (sp.Rational("0.15"), "bois", "wood"),
    "wood": (sp.Rational("0.15"), "bois", "wood"), "acier": (50, "acier", "steel"), "steel": (50, "acier", "steel"),
    "cuivre": (400, "cuivre", "copper"), "copper": (400, "cuivre", "copper"), "aluminium": (237, "aluminium", "aluminium"),
    "aluminum": (237, "aluminium", "aluminium"), "platre": (sp.Rational("0.5"), "plâtre", "plaster"), "plaster": (sp.Rational("0.5"), "plâtre", "plaster"),
}


def _conduction(q, low, res):
    if not re.search(r"conduction\s+(?:thermique|de\s+la\s+chaleur)|conductivite\s+thermique|flux\s+(?:thermique|de\s+chaleur)|heat\s+(?:conduction|flow|flux|loss|transfer)|"
                     r"thermal\s+(?:conduction|conductivity|resistance)|deperdition|perte\s+de\s+chaleur|pertes\s+thermiques|resistance\s+thermique|"
                     r"loi\s+de\s+fourier|fourier'?s?\s+law\s+(?:of\s+)?(?:heat|conduction)?", low):
        return False
    if re.search(r"serie|series|transform", low):
        return False
    qs = _quantities(q)
    lam = _get(qs, "cond") or _get(qs, None, ("λ", "k", "K", "lambda"))
    mat = None
    if lam is not None and lam["kind"] not in ("cond", None):
        lam = None
    if lam is None:
        key = next((k for k in sorted(_CONDUCTIVITY, key=len, reverse=True) if re.search(rf"\b{k}\b", low)), None)
        if key:
            v, fr, en = _CONDUCTIVITY[key]
            lam, mat = {"v": sp.nsimplify(v), "raw": f"{_fmt(sp.nsimplify(v))[1]} W/(m·K)", "kind": "cond"}, pick(fr, en)
    e = _get(qs, "L", ("e", "L", "d", "ep")) or _near(q, qs, r"epaisseur|thickness|thick|epais|mur|wall|paroi|plaque|slab|plate|cloison", "L") or _get(qs, "L")
    S = _get(qs, "S")
    dT = _get(qs, "K", ("ΔT", "dT", "Δθ")) or _get(qs, "K")
    temps = [x for x in qs if x["kind"] == "degC"]
    if dT is None and len(temps) >= 2:
        t1, t2 = temps[0]["num"], temps[1]["num"]
        if "F" in temps[0]["unit"]:
            t1, t2 = t1 * sp.Rational(5, 9), t2 * sp.Rational(5, 9)
        dT = {"v": abs(t1 - t2), "raw": f"{temps[0]['raw']} / {temps[1]['raw']}", "kind": "K"}
    elif dT is None and temps and re.search(r"[ΔΔ]\s*[Tθ]|ecart|difference", q + low):
        dT = {"v": abs(temps[0]["num"]), "raw": temps[0]["raw"], "kind": "K"}
    if e is None and S is None and dT is None and lam is not None and mat and re.search(r"conductivite|conductivity", low):
        res.interpretation(rf"\text{{{T('conductivité thermique')} ({mat})}}", f"{T('conductivité thermique')} ({mat})")
        res.add(T("Conductivité thermique"), _q(lam["v"], r"\mathrm{W/(m\,K)}", "W/(m·K)"), primary=True)
        res.add(T("Remarque"), note(T("Valeur typique vers 20 °C ; elle varie avec la composition et la température.")))
        return True
    if lam is None or e is None:
        if not re.search(r"conduction|flux|resistance\s+thermique|thermal\s+resistance|heat\s+flow|heat\s+loss|deperdition|perte", low):
            return False
        raise ParseError(T("Donnez l'épaisseur, la conductivité λ, la surface et l'écart de température, par ex. « conduction thermique mur 20 cm, λ = 0.8 W/(m·K), 10 m², ΔT = 20 K »."))
    lv, ev = lam["v"], e["v"]
    parts = [("e", e["raw"]), ("λ", lam["raw"] if lam.get("kind") is not None or "W" in lam["raw"] else lam["raw"] + " W/(m·K)")]
    if S is not None:
        parts.append(("S", S["raw"]))
    if dT is not None:
        parts.append(("ΔT", dT["raw"]))
    _interp_parts(res, T("conduction thermique à travers une paroi"), parts, mat)
    res.add(T("Formule"), item(latex=r"\Phi = \frac{\lambda\,S\,\Delta T}{e} = \frac{\Delta T}{R_{th}},\quad R_{th} = \frac{e}{\lambda\,S}",
                               text="Φ = λ S ΔT / e = ΔT / Rth, Rth = e / (λ S)"))
    extra = []
    if S is not None and dT is not None:
        Phi = lv * S["v"] * dT["v"] / ev
        res.add(T("Flux thermique"), [item(latex=rf"\Phi = \frac{{{_fmt(lv)[0]} \times {_fmt(S['v'])[0]} \times {_fmt(dT['v'])[0]}}}{{{_fmt(ev)[0]}}} "
                                                 + ("=" if sp.sympify(Phi).is_Rational else r"\approx") + rf" {_fmt(Phi)[0]}\;\mathrm{{W}}",
                                                 text=f"Φ = {_fmt(Phi)[1]} W")], primary=True)
        extra += [_q(_val(ev / (lv * S["v"])), r"\mathrm{K/W}", "K/W", caption=T("résistance thermique Rth = e/(λ S)")),
                  _q(_val(Phi / S["v"]), r"\mathrm{W/m^2}", "W/m²", caption=T("densité de flux φ = Φ/S")),
                  _q(_val(Phi * 24 / 1000), r"\mathrm{kWh}", "kWh", caption=T("énergie perdue en 24 h"))]
    elif dT is not None:
        phi = lv * dT["v"] / ev
        res.add(T("Densité de flux thermique"), _q(_val(phi), r"\mathrm{W/m^2}", "W/m²"), primary=True)
    elif S is not None:
        res.add(T("Résistance thermique"), _q(_val(ev / (lv * S["v"])), r"\mathrm{K/W}", "K/W"), primary=True)
    else:
        res.add(T("Résistance thermique surfacique"), _q(_val(ev / lv), r"\mathrm{m^2\,K/W}", "m²·K/W"), primary=True)
    extra.append(_q(_val(lv / ev), r"\mathrm{W/(m^2\,K)}", "W/(m²·K)", caption=T("coefficient de transmission U = λ/e (sans les échanges de surface)")))
    extra.append(note(T("Loi de Fourier en régime permanent, paroi plane homogène ; la chaleur va du chaud vers le froid.")))
    res.add(T("Autres valeurs"), extra)
    return True


# ================================================================== dispatcher

_SUBS = (_second_moment, _beam, _bernoulli, _torricelli, _continuity, _terminal_velocity, _drag, _stress_strain, _gears, _pulleys, _spring,
         _emf, _cyclotron, _hydrogen, _heisenberg, _compton, _box, _conduction)


def handle_engineering_physics(q, res):
    q = q.strip().rstrip(" ?")
    low = _low(q)
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
