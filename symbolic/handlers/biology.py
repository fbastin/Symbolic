"""Biology and medicine: the SIR epidemic model, the basic reproduction number and herd immunity, Hardy-Weinberg
equilibrium, Punnett squares (monohybrid, dihybrid), one-compartment pharmacokinetics and loading doses, basal metabolic
rate (Mifflin-St Jeor, Harris-Benedict), the Lotka-Volterra predator-prey model, bacterial doubling, maximum heart rate
and IV drip rates."""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter
from fractions import Fraction

import sympy as sp

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError
from .common import _sci, colon, item, note

_N = r"(\d+(?:\.\d+)?(?:\s*[eE]\s*-?\d+)?)"


def _r(s):
    return sp.Rational(s.replace(" ", ""))


def _f(v, digits=6):
    """A number as text: exact short decimals as they are, others with 6 significant digits."""
    v = sp.Float(v, 17) if isinstance(v, float) else sp.sympify(v)
    if not v.is_Rational:
        v = sp.Float(sp.N(v, 17), 17)
    return _sci(v, digits)


def _ap(v, digits=6):
    """(« = 2.5 » or « ≈ 2.71828 ») in LaTeX and text."""
    lt, tt, exact = _f(v, digits)
    return ("= " if exact else r"\approx ") + lt, ("= " if exact else "≈ ") + tt


def _q(v, unit_tex, unit_txt, caption=None, digits=6):
    lt, tt, exact = _f(v, digits)
    return item(latex=("" if exact else r"\approx ") + lt + (r"\;" + unit_tex if unit_tex else ""),
                text=("" if exact else "≈ ") + tt + (" " + unit_txt if unit_txt else ""), caption=caption)


def _pct(v, digits=4):
    lt, tt, exact = _f(v * 100, digits)
    return ("" if exact else r"\approx ") + lt + r"\,\%", ("" if exact else "≈ ") + tt + " %"


def _param(text, names):
    m = re.search(rf"(?:{names})\s*(?:=|:|de\s+|of\s+|d')?\s*{_N}", text)
    return _r(m.group(1)) if m else None


_TIME_UNITS = {"s": sp.Rational(1, 60), "sec": sp.Rational(1, 60), "seconde": sp.Rational(1, 60), "secondes": sp.Rational(1, 60), "second": sp.Rational(1, 60),
               "seconds": sp.Rational(1, 60), "min": 1, "mn": 1, "minute": 1, "minutes": 1, "h": 60, "heure": 60, "heures": 60, "hour": 60, "hours": 60,
               "hr": 60, "hrs": 60, "j": 1440, "jour": 1440, "jours": 1440, "day": 1440, "days": 1440}
_TIME = r"(s|sec|secondes?|seconds?|min|mn|minutes?|h|heures?|hours?|hrs?|j|jours?|days?)\b"


def _minutes(num, unit):
    return _r(num) * _TIME_UNITS[unit]


def _duration_tex(minutes):
    """Minutes shown in the most natural unit: (value, LaTeX unit, text unit)."""
    if minutes >= 2 * 1440:
        return minutes / 1440, r"\text{" + T("jours") + "}", T("jours")
    if minutes >= 120:
        return minutes / 60, r"\mathrm{h}", "h"
    return minutes, r"\mathrm{min}", "min"


# ================================================================== epidemiology

def _sir_params(low):
    beta = _param(low, r"β|\bbeta|\bb(?=\s*=)")
    gamma = _param(low, r"γ|\bgamma|\bg(?=\s*=)")
    return beta, gamma


def _simulate_sir(beta, gamma, N, I0, R0_=0.0):
    S, I, R = N - I0 - R0_, float(I0), float(R0_)
    dt = 0.1
    ts, Ss, Is, Rs = [0.0], [S], [I], [R]
    t = 0.0
    peak = (0.0, I)

    def f(S, I):
        inf = beta * S * I / N
        return -inf, inf - gamma * I

    while t < 2000 and (I >= 0.5 or t < 5):
        k1 = f(S, I)
        k2 = f(S + dt / 2 * k1[0], I + dt / 2 * k1[1])
        k3 = f(S + dt / 2 * k2[0], I + dt / 2 * k2[1])
        k4 = f(S + dt * k3[0], I + dt * k3[1])
        S += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        I += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        R = N - S - I
        t += dt
        ts.append(t)
        Ss.append(S)
        Is.append(I)
        Rs.append(R)
        if I > peak[1]:
            peak = (t, I)
    return ts, Ss, Is, Rs, peak


def _final_size(R0, s0):
    """s∞ in (0, s0): s∞ = s0 exp(−R0 (1 − s∞)) (fractions of the population; no one removed at the start)."""
    lo, hi = 1e-15, s0
    g = lambda s: s - s0 * math.exp(-R0 * (1 - s))
    if R0 * s0 <= 1:
        hi = s0
    for _ in range(200):
        mid = (lo + hi) / 2
        if g(mid) > 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def _sir(q, low, res):
    if not re.search(r"mod[eè]le\s+sir|\bsir\s+model|\bsir\b.*(?:β|beta)|[eé]pid[eé]mie\s+sir", low):
        return False
    beta, gamma = _sir_params(low)
    if beta is None or gamma is None:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez β et γ, par ex. « modèle SIR β = 0.3, γ = 0.1, population 1000, 1 infecté »."))
        res.interpretation(r"\text{" + T("modèle SIR") + "}", T("modèle SIR"))
        res.add(T("Équations"), [item(latex=r"\frac{dS}{dt} = -\beta\,\frac{S I}{N},\quad \frac{dI}{dt} = \beta\,\frac{S I}{N} - \gamma I,\quad \frac{dR}{dt} = \gamma I",
                                      text="S' = −β S I / N, I' = β S I / N − γ I, R' = γ I")], primary=True)
        res.add(T("Paramètres"), [note(T("S : sensibles ; I : infectés ; R : guéris (retirés) ; N = S + I + R.")),
                                  note(T("β : taux de transmission ; γ : taux de guérison (1/γ : durée moyenne de la maladie) ; R₀ = β/γ."))])
        return True
    if gamma <= 0 or beta < 0:
        raise ParseError(T("β et γ doivent être positifs."))
    mN = re.search(rf"population\s*(?:de\s+|totale\s+|of\s+|=\s*|n\s*=\s*)?{_N}|\bn\s*=\s*{_N}", low)
    N = float(_r(mN.group(1) or mN.group(2))) if mN else 1000.0
    mI = re.search(rf"{_N}\s*(?:infect[eé]s?|infected|malades?|cas\b|cases?\b)|\bi_?0\s*=\s*{_N}|(?:infect[eé]s?|infected)\s*(?:initia\w*\s*)?(?:=\s*)?{_N}", low)
    I0 = float(_r(next(g for g in mI.groups() if g))) if mI else 1.0
    if not 0 < I0 < N:
        raise ParseError(T("Le nombre initial d'infectés doit être compris entre 0 et la population."))
    R0 = beta / gamma
    s0 = (N - I0) / N
    res.interpretation(rf"\text{{{T('modèle SIR')}}}\colon\; \beta = {_f(beta)[0]},\ \gamma = {_f(gamma)[0]},\ N = {_f(N)[0]},\ I_0 = {_f(I0)[0]}",
                       f"{T('modèle SIR')}{colon()}β = {_f(beta)[1]}, γ = {_f(gamma)[1]}, N = {_f(N)[1]}, I₀ = {_f(I0)[1]}")
    res.add(T("Équations"), item(latex=r"\frac{dS}{dt} = -\beta\,\frac{S I}{N},\quad \frac{dI}{dt} = \beta\,\frac{S I}{N} - \gamma I,\quad \frac{dR}{dt} = \gamma I",
                                 text="S' = −β S I / N, I' = β S I / N − γ I, R' = γ I"))
    ts, Ss, Is, Rs, peak = _simulate_sir(float(beta), float(gamma), N, I0)
    lines = [item(latex=rf"R_0 = \frac{{\beta}}{{\gamma}} = \frac{{{_f(beta)[0]}}}{{{_f(gamma)[0]}}} {_ap(R0)[0]}", text=f"R₀ = β/γ = {_f(beta)[1]}/{_f(gamma)[1]} {_ap(R0)[1]}")]
    if R0 * s0 > 1:
        Rf = float(R0)
        sinf = _final_size(Rf, s0)
        Imax = I0 + (N - I0) - N / Rf * (1 + math.log(Rf * (N - I0) / N))
        lines.append(item(latex=rf"I_{{\max}} = I_0 + S_0 - \frac{{N}}{{R_0}}\left(1 + \ln\frac{{R_0 S_0}}{{N}}\right) \approx {_f(Imax, 4)[0]}",
                          text=f"I_max = I₀ + S₀ − (N/R₀)(1 + ln(R₀ S₀/N)) ≈ {_f(Imax, 4)[1]}", caption=T("pic épidémique, atteint quand S = N/R₀")))
        lines.append(item(latex=rf"t_{{\max}} \approx {_f(peak[0], 3)[0]}", text=f"t_max ≈ {_f(peak[0], 3)[1]}", caption=T("date du pic (simulation numérique)")))
        lines.append(item(latex=rf"\frac{{R_\infty}}{{N}} = 1 - \frac{{S_\infty}}{{N}} \approx {_pct(1 - sinf)[0].replace(r'\approx ', '')}",
                          text=f"R∞/N = 1 − S∞/N ≈ {_pct(1 - sinf)[1].replace('≈ ', '')}",
                          caption=T("taille finale : proportion touchée, solution de ln(S₀/S∞) = R₀ (1 − S∞/N)")))
        res.add(T("Épidémie"), lines, primary=True)
        res.add(T("Autres valeurs"), [
            _q(1 / gamma, "", "", caption=T("durée moyenne de la maladie 1/γ")),
            _q(beta - gamma, "", "", caption=T("taux de croissance initial β − γ")),
            _q(sp.log(2) / (beta - gamma), "", "", caption=T("temps de doublement initial ln 2 / (β − γ)")),
            item(latex=rf"1 - \frac{{1}}{{R_0}} {_ap(1 - 1 / R0)[0]}", text=f"1 − 1/R₀ {_ap(1 - 1 / R0)[1]}", caption=T("seuil d'immunité collective")),
            note(T("Temps dans l'unité de β et γ (en général le jour)."))])
    else:
        lines.append(note(T("R₀ S₀/N ≤ 1 : pas d'épidémie, le nombre d'infectés décroît dès le départ.")))
        res.add(T("Épidémie"), lines, primary=True)

    def plot():
        step = max(1, len(ts) // 400)
        import numpy as np
        return plotting.arrays_line_plot("t", np.array(ts[::step]), [("S", np.array(Ss[::step])), ("I", np.array(Is[::step])), ("R", np.array(Rs[::step]))])
    res.pod(T("Tracé"), plot, budget=3)
    return True


def _reproduction(q, low, res):
    herd = re.search(r"immunit[eé]\s+(?:collective|de\s+groupe)|herd\s+immunity|couverture\s+vaccinale|vaccination\s+coverage", low)
    r0kw = re.search(r"(?:taux|nombre)\s+de\s+reproduction\s+(?:de\s+base)?|basic\s+reproduct(?:ion|ive)\s+(?:number|ratio|rate)", low) or (
        re.search(r"\br_?0\b", low) and re.search(r"[eé]pid[eé]m|epidem|vaccin|contag|infect|virus|maladie|disease", low))
    if not herd and not r0kw:
        return False
    beta, gamma = _sir_params(low)
    R0 = _param(low, r"\br_?0|r₀|nombre\s+de\s+reproduction\s+de\s+base|basic\s+reproduction\s+number")
    if beta is not None and gamma is not None:
        if gamma <= 0:
            raise ParseError(T("γ doit être positif."))
        R0v = beta / gamma
        res.interpretation(rf"\text{{{T('nombre de reproduction de base')}}}\colon\; \beta = {_f(beta)[0]},\ \gamma = {_f(gamma)[0]}",
                           f"{T('nombre de reproduction de base')}{colon()}β = {_f(beta)[1]}, γ = {_f(gamma)[1]}")
        res.add(T("R₀"), item(latex=rf"R_0 = \frac{{\beta}}{{\gamma}} = \frac{{{_f(beta)[0]}}}{{{_f(gamma)[0]}}} {_ap(R0v)[0]}", text=f"R₀ = β/γ = {_f(beta)[1]}/{_f(gamma)[1]} {_ap(R0v)[1]}"),
                primary=True)
        extra = [_q(1 / gamma, "", "", caption=T("durée moyenne de contagiosité 1/γ"))]
    elif R0 is not None:
        R0v = R0
        res.interpretation(rf"\text{{{T("seuil d'immunité collective") if herd else T('nombre de reproduction de base')}}}\colon\; R_0 = {_f(R0)[0]}",
                           f"{T("seuil d'immunité collective") if herd else T('nombre de reproduction de base')}{colon()}R₀ = {_f(R0)[1]}")
        extra = []
    else:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez R₀ ou β et γ, par ex. « seuil d'immunité collective pour R0 = 3 »."))
        res.interpretation(r"\text{" + T("nombre de reproduction de base") + "}", T("nombre de reproduction de base"))
        res.add(T("Définition"), [note(T("R₀ : nombre moyen de personnes contaminées par un malade dans une population entièrement sensible.")),
                                  item(latex=r"R_0 = \frac{\beta}{\gamma},\quad p_c = 1 - \frac{1}{R_0}", text="R₀ = β/γ, p_c = 1 − 1/R₀")], primary=True)
        return True
    if R0v <= 0:
        raise ParseError(T("R₀ doit être positif."))
    hit = 1 - 1 / R0v if R0v > 1 else sp.Integer(0)
    hl, ht = _pct(hit)
    hit_item = item(latex=rf"p_c = 1 - \frac{{1}}{{R_0}} = 1 - \frac{{1}}{{{_f(R0v)[0]}}} {_ap(hit)[0]} \;({hl.replace(r'\approx ', '')})",
                    text=f"p_c = 1 − 1/R₀ = 1 − 1/{_f(R0v)[1]} {_ap(hit)[1]} ({ht.replace('≈ ', '')})", caption=T("seuil d'immunité collective"))
    if not (beta is not None and gamma is not None):
        res.add(T("Seuil d'immunité collective"), hit_item, primary=True)
    else:
        extra.append(hit_item)
    eff = _param(low, r"efficacit[eé](?:\s+du\s+vaccin|\s+vaccinale)?|efficacy|effectiveness")
    if eff is not None:
        e = eff / 100 if eff > 1 else eff
        if e > 0:
            cov = hit / e
            extra.append(item(latex=rf"\frac{{p_c}}{{E}} = \frac{{{_f(hit)[0]}}}{{{_f(e)[0]}}} \approx {_pct(cov)[0].replace(r'\approx ', '')}",
                              text=f"p_c / E ≈ {_pct(cov)[1].replace('≈ ', '')}", caption=T("couverture vaccinale nécessaire")))
    extra.append(note(T("R₀ > 1 : l'épidémie peut démarrer ; immuniser une fraction p_c de la population ramène le taux de reproduction effectif sous 1.")
                      if R0v > 1 else T("R₀ ≤ 1 : chaque malade contamine moins d'une personne, l'épidémie s'éteint.")))
    res.add(T("Autres valeurs"), extra)
    return True


# ================================================================== genetics

def _hardy_weinberg(q, low, res):
    if not re.search(r"hardy[- ]weinberg", low):
        return False
    counts = {}
    for g in ("AA", "Aa", "aa"):
        m = re.search(rf"(?<![A-Za-z]){g}(?![A-Za-z])\s*(?:=|:)?\s*(\d+(?:\.\d+)?)", q)
        if m:
            counts[g] = _r(m.group(1))
    p = _param(low, r"(?<![a-z])p")
    qq = _param(low, r"(?<![a-z])q(?![\^²2])")
    q2 = _param(low, r"(?<![a-z])q\s*(?:\^\s*2|²)")
    obs = None
    if len(counts) == 3:
        n = sum(counts.values())
        if n == 0:
            raise ParseError(T("Les effectifs ne peuvent pas être tous nuls."))
        p = (2 * counts["AA"] + counts["Aa"]) / (2 * n)
        obs = (counts["AA"], counts["Aa"], counts["aa"], n)
    elif p is None and qq is not None:
        p = 1 - qq
    elif p is None and q2 is not None:
        p = 1 - sp.sqrt(q2)
    if p is None:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez p (fréquence de l'allèle A), q, q² ou les effectifs AA, Aa, aa."))
        res.interpretation(r"\text{" + T("équilibre de Hardy-Weinberg") + "}", T("équilibre de Hardy-Weinberg"))
        res.add(T("Loi de Hardy-Weinberg"), [item(latex=r"p^2 + 2pq + q^2 = 1,\quad p + q = 1", text="p² + 2pq + q² = 1, p + q = 1")], primary=True)
        res.add(T("Conditions"), note(T("Grande population, unions au hasard, ni sélection, ni mutation, ni migration.")))
        return True
    if not 0 <= p <= 1:
        raise ParseError(T("Une fréquence allélique est comprise entre 0 et 1."))
    qv = 1 - p
    res.interpretation(rf"\text{{{T('équilibre de Hardy-Weinberg')}}}\colon\; p = {_f(p)[0]},\ q = {_f(qv)[0]}",
                       f"{T('équilibre de Hardy-Weinberg')}{colon()}p = {_f(p)[1]}, q = {_f(qv)[1]}")
    res.add(T("Relation de Hardy-Weinberg"), item(latex=r"p^2 + 2pq + q^2 = 1", text="p² + 2pq + q² = 1"))
    res.add(T("Fréquences génotypiques"), [
        item(latex=rf"AA\colon\ p^2 {_ap(p ** 2)[0]}", text=f"AA{colon()}p² {_ap(p ** 2)[1]}", caption=T("homozygotes dominants")),
        item(latex=rf"Aa\colon\ 2pq {_ap(2 * p * qv)[0]}", text=f"Aa{colon()}2pq {_ap(2 * p * qv)[1]}", caption=T("hétérozygotes")),
        item(latex=rf"aa\colon\ q^2 {_ap(qv ** 2)[0]}", text=f"aa{colon()}q² {_ap(qv ** 2)[1]}", caption=T("homozygotes récessifs"))], primary=True)
    extra = [item(latex=rf"q = 1 - p {_ap(qv)[0]}", text=f"q = 1 − p {_ap(qv)[1]}", caption=T("fréquence de l'allèle a")),
             item(latex=rf"p^2 + 2pq {_ap(1 - qv ** 2)[0]}", text=f"p² + 2pq {_ap(1 - qv ** 2)[1]}", caption=T("phénotype dominant"))]
    if obs:
        AA, Aa, aa, n = obs
        exp = [p ** 2 * n, 2 * p * qv * n, qv ** 2 * n]
        if all(e > 0 for e in exp):
            chi = sum((o - e) ** 2 / e for o, e in zip((AA, Aa, aa), exp))
            pval = math.erfc(math.sqrt(float(chi) / 2))
            extra.append(item(latex=rf"\text{{{T('effectifs attendus')}}}\colon\ {_f(exp[0], 4)[0]},\ {_f(exp[1], 4)[0]},\ {_f(exp[2], 4)[0]}",
                              text=f"{T('effectifs attendus')}{colon()}{_f(exp[0], 4)[1]}, {_f(exp[1], 4)[1]}, {_f(exp[2], 4)[1]}"))
            extra.append(item(latex=rf"\chi^2 \approx {_f(chi, 4)[0]},\ p \approx {_f(pval, 3)[0]}", text=f"χ² ≈ {_f(chi, 4)[1]}, p ≈ {_f(pval, 3)[1]}",
                              caption=T("test d'ajustement à 1 degré de liberté : %(c)s", c=T("écart significatif à 5 %") if pval < 0.05 else T("compatible avec l'équilibre"))))
    extra.append(note(T("Valable pour une grande population, avec unions au hasard, sans sélection, mutation ni migration.")))
    res.add(T("Autres valeurs"), extra)
    return True


def _genes(g):
    """« AaBb » -> ['Aa', 'Bb'] when every pair is one letter in two cases, else None."""
    if len(g) % 2 or not g.isalpha():
        return None
    pairs = [g[i:i + 2] for i in range(0, len(g), 2)]
    if any(a.lower() != b.lower() for a, b in pairs):
        return None
    return pairs


def _norm(geno):
    return "".join("".join(sorted(pair, key=lambda c: (c.islower(), c))) for pair in geno)


def _punnett(q, low, res):
    m = re.search(r"(?<![A-Za-z])([A-Za-z]{2,6})\s*(?:×|\*|\bx\b|\bX\b)\s*([A-Za-z]{2,6})(?![A-Za-z])", q)
    if not re.search(r"punnett|[eé]chiquier|croisement|\bcross\b|dihybrid|monohybrid|g[eé]notypes?|ph[eé]notypes?", low):
        return False
    if not m:
        return False
    g1, g2 = _genes(m.group(1)), _genes(m.group(2))
    if not g1 or not g2:
        return False
    if [a[0].lower() for a in g1] != [a[0].lower() for a in g2]:
        raise ParseError(T("Les deux parents doivent porter les mêmes gènes, dans le même ordre."))

    def gametes(geno):
        c = Counter("".join(t) for t in itertools.product(*geno))
        n = sum(c.values())
        return [(k, Fraction(v, n)) for k, v in c.items()]
    G1, G2 = gametes(g1), gametes(g2)
    cells, geno_w, pheno_w = {}, Counter(), Counter()
    for a, wa in G1:
        for b, wb in G2:
            child = [a[i] + b[i] for i in range(len(g1))]
            gt = _norm(child)
            cells[(a, b)] = gt
            geno_w[gt] += wa * wb
            ph = "".join((pair[0].upper() + "_") if any(c.isupper() for c in pair) else pair.lower() for pair in child)
            pheno_w[ph] += wa * wb
    k = len(g1)
    res.interpretation(rf"\text{{{T('croisement')}}}\colon\; {m.group(1)} \times {m.group(2)}", f"{T('croisement')}{colon()}{m.group(1)} × {m.group(2)}")
    header = " & ".join(b for b, _ in G2)
    rows = r" \\ ".join(a + " & " + " & ".join(cells[(a, b)] for b, _ in G2) for a, _ in G1)
    grid = item(latex=r"\begin{array}{c|" + "c" * len(G2) + r"}\times & " + header + r" \\ \hline " + rows + r"\end{array}",
                text=pick(" ; ", "; ").join(f"{a} × {b} → {cells[(a, b)]}" for a, _ in G1 for b, _ in G2))
    if len(G2) >= 4:                    # narrow screens: the columns two by two, one block under the other
        half = 2
        blocks = []
        for cols in (G2[i:i + 2] for i in range(0, len(G2), 2)):
            blocks.append(r"\times & " + " & ".join(b for b, _ in cols) + r" \\ \hline "
                          + r" \\ ".join(a + " & " + " & ".join(cells[(a, b)] for b, _ in cols) for a, _ in G1))
        grid["narrow"] = r"\begin{array}{c|" + "c" * half + "}" + r" \\ \hline ".join(blocks) + r"\end{array}"
    res.add(T("Échiquier de Punnett"), grid)

    def ratio(w):
        den = math.lcm(*[f.denominator for f in w.values()])
        return [(key, int(f * den)) for key, f in w.items()]

    def order_geno(key):
        return [(-sum(c.isupper() for c in key[i:i + 2])) for i in range(0, len(key), 2)]
    gr = sorted(ratio(geno_w), key=lambda kv: order_geno(kv[0]))
    pr = sorted(ratio(pheno_w), key=lambda kv: [c == "_" for c in kv[0][1::2]], reverse=True)
    pr = sorted(pr, key=lambda kv: -kv[1])
    total = sum(v for _, v in pr)
    res.add(T("Proportions phénotypiques"), [item(latex=":".join(str(v) for _, v in pr), text=":".join(str(v) for _, v in pr), caption=T("dominance complète")),
                                             item(latex=r",\; ".join(rf"{key.replace('_', r'\_')}\colon {v}/{total}" for key, v in pr),
                                                  text=", ".join(f"{key}{colon()}{v}/{total}" for key, v in pr))], primary=True)
    gtotal = sum(v for _, v in gr)
    gitem = item(latex=r",\; ".join(rf"{key}\colon {v}" for key, v in gr) + rf"\quad (/{gtotal})", text=", ".join(f"{key}{colon()}{v}" for key, v in gr) + f" (/{gtotal})")
    gitem["narrow"] = r"\begin{array}{l}" + r" \\ ".join(r",\; ".join(rf"{key}\colon {v}" for key, v in gr[i:i + 3]) for i in range(0, len(gr), 3)) + rf" \\ (/{gtotal})\end{{array}}"
    res.add(T("Proportions génotypiques"), [item(latex=":".join(str(v) for _, v in gr), text=":".join(str(v) for _, v in gr)), gitem])
    res.add(T("Gamètes"), [item(latex=r",\; ".join(a for a, _ in G1), text=", ".join(a for a, _ in G1), caption=T("parent 1")),
                           item(latex=r",\; ".join(b for b, _ in G2), text=", ".join(b for b, _ in G2), caption=T("parent 2")),
                           note(T("Gènes indépendants (sur des chromosomes différents) : ségrégation et assortiment indépendant de Mendel.") if k > 1
                                else T("Majuscule : allèle dominant ; minuscule : allèle récessif."))])
    return True


# ================================================================== pharmacology

_MASS_UNITS = {"mg": 1, "g": 1000, "µg": sp.Rational(1, 1000), "μg": sp.Rational(1, 1000), "mcg": sp.Rational(1, 1000), "ug": sp.Rational(1, 1000)}
_VOL_UNITS = {"l": 1, "litre": 1, "litres": 1, "liter": 1, "liters": 1, "ml": sp.Rational(1, 1000), "dl": sp.Rational(1, 10)}


def _dose(low):
    m = re.search(rf"(?:dose\s*(?:de\s+|of\s+|=\s*|:\s*)?)?{_N}\s*(mg|g|µg|μg|mcg|ug)\b(?!\s*/)", low)
    return (_r(m.group(1)) * _MASS_UNITS[m.group(2)], m.group(0).strip()) if m else (None, None)


def _volume(low):
    m = re.search(rf"(?<![/\w]){_N}\s*(l|litres?|liters?|ml)\b(?!\s*/)", low)
    if m:
        return _r(m.group(1)) * _VOL_UNITS[m.group(2)], re.sub(r"\s+", " ", m.group(0))
    m = re.search(rf"{_N}\s*l\s*/\s*kg", low)
    w = re.search(rf"{_N}\s*kg\b(?!\s*/)", low)
    if m and w:
        return _r(m.group(1)) * _r(w.group(1)), f"{m.group(1)} L/kg × {w.group(1)} kg"
    return None, None


def _hours(low, names):
    m = re.search(rf"(?:{names})\s*(?:de\s+|of\s+|=\s*|:\s*|d'environ\s+)?{_N}\s*{_TIME}", low)
    return (_minutes(m.group(1), m.group(2)) / 60, re.sub(r"\s+", " ", m.group(0).split(None, 0)[0])) if m else (None, None)


def _pharmaco(q, low, res):
    loading = re.search(r"dose\s+de\s+charge|loading\s+dose|dose\s+d'attaque", low)
    pk = re.search(r"concentration\s+plasmatique|plasma(?:tic)?\s+concentration|pharmacocin[eé]tique|pharmacokinetic|concentration\s+(?:du\s+)?m[eé]dicament|drug\s+concentration", low)
    if not loading and not pk:
        return False
    if loading:
        mc = re.search(rf"{_N}\s*(mg|µg|μg|mcg|g)\s*/\s*(l|ml|dl)\b", low)
        V, vraw = _volume(re.sub(rf"{_N}\s*(?:mg|µg|μg|mcg|g)\s*/\s*(?:l|ml|dl)\b", " ", low))
        if not mc or V is None:
            raise ParseError(T("Donnez la concentration cible (mg/L) et le volume de distribution (L), par ex. « dose de charge concentration cible 10 mg/L volume 40 L »."))
        C = _r(mc.group(1)) * _MASS_UNITS[mc.group(2)] / _VOL_UNITS[mc.group(3)]
        F = _param(low, r"biodisponibilit[eé]|bioavailability|\bf")
        F = (F / 100 if F is not None and F > 1 else F) or 1
        LD = C * V / F
        res.interpretation(rf"\text{{{T('dose de charge')}}}\colon\; C = {_f(C)[0]}\ \mathrm{{mg/L}},\ V_d = \text{{{vraw}}}" + (rf",\ F = {_f(F)[0]}" if F != 1 else ""),
                           f"{T('dose de charge')}{colon()}C = {_f(C)[1]} mg/L, Vd = {vraw}" + (f", F = {_f(F)[1]}" if F != 1 else ""))
        res.add(T("Formule"), item(latex=r"D_{\mathrm{charge}} = \frac{C_{\mathrm{cible}} \times V_d}{F}" if pick("fr", "en") == "fr" else r"LD = \frac{C_{\mathrm{target}} \times V_d}{F}",
                                   text=pick("D charge = C cible × Vd / F", "LD = C target × Vd / F")))
        lt = rf"{_f(C)[0]} \times {_f(V)[0]}" + (rf" / {_f(F)[0]}" if F != 1 else "")
        res.add(T("Dose de charge"), item(latex=rf"{lt} {_ap(LD)[0]}\ \mathrm{{mg}}", text=f"{_f(C)[1]} × {_f(V)[1]}" + (f" / {_f(F)[1]}" if F != 1 else "") + f" {_ap(LD)[1]} mg"),
                primary=True)
        res.add(T("Remarque"), note(T("Dose unique qui atteint d'emblée la concentration visée ; F : biodisponibilité (1 par voie intraveineuse).")))
        return True
    D, draw = _dose(low)
    V, vraw = _volume(low)
    half, _ = _hours(low, r"demi[- ]vie|half[- ]life|t\s*1/2|t½")
    k = _param(low, r"constante\s+d'[eé]limination|elimination\s+(?:rate\s+)?constant|\bk(?:e|el)?\s*=")
    if k is None and half is None:
        raise ParseError(T("Donnez la demi-vie (ou la constante d'élimination), par ex. « demi-vie 6 h »."))
    if half is not None:
        k = sp.log(2) / half
    else:
        half = sp.log(2) / k
    tm = re.search(rf"(?:apr[eè]s|after|au\s+bout\s+de|at\s+t\s*=|[àa]\s+t\s*=|\bt\s*=)\s*{_N}\s*{_TIME}", low)
    t = _minutes(tm.group(1), tm.group(2)) / 60 if tm else None
    if D is None or V is None:
        raise ParseError(T("Donnez la dose (mg) et le volume de distribution (L), par ex. « dose 500 mg, volume 50 L, demi-vie 6 h, après 12 h »."))
    if V <= 0 or half <= 0:
        raise ParseError(T("Le volume et la demi-vie doivent être positifs."))
    C0 = D / V
    parts = [rf"D = {_f(D)[0]}\ \mathrm{{mg}}", rf"V = {_f(V)[0]}\ \mathrm{{L}}", rf"t_{{1/2}} = {_f(half)[0]}\ \mathrm{{h}}"] + ([rf"t = {_f(t)[0]}\ \mathrm{{h}}"] if t is not None else [])
    parts_t = [f"D = {_f(D)[1]} mg", f"V = {_f(V)[1]} L", f"t½ = {_f(half)[1]} h"] + ([f"t = {_f(t)[1]} h"] if t is not None else [])
    res.interpretation(rf"\text{{{T('bolus intraveineux, modèle à un compartiment')}}}\colon\; " + r",\ ".join(parts),
                       f"{T('bolus intraveineux, modèle à un compartiment')}{colon()}" + ", ".join(parts_t))
    res.add(T("Formule"), item(latex=r"C(t) = \frac{D}{V}\,e^{-k t} = C_0 \left(\tfrac{1}{2}\right)^{t / t_{1/2}},\quad k = \frac{\ln 2}{t_{1/2}}",
                               text="C(t) = (D/V) e^(−k t) = C₀ (1/2)^(t / t½), k = ln 2 / t½"))
    lines = [item(latex=rf"C_0 = \frac{{D}}{{V}} = \frac{{{_f(D)[0]}}}{{{_f(V)[0]}}} {_ap(C0)[0]}\ \mathrm{{mg/L}}", text=f"C₀ = D/V = {_f(D)[1]}/{_f(V)[1]} {_ap(C0)[1]} mg/L",
                  caption=T("concentration initiale"))]
    if t is not None:
        Ct = C0 * sp.Rational(1, 2) ** (t / half) if (t / half).is_Rational else C0 * sp.exp(-k * t)
        lines.append(item(latex=rf"C({_f(t)[0]}\ \mathrm{{h}}) = {_f(C0)[0]} \times \left(\tfrac{{1}}{{2}}\right)^{{{_f(t)[0]}/{_f(half)[0]}}} {_ap(Ct)[0]}\ \mathrm{{mg/L}}",
                          text=f"C({_f(t)[1]} h) = {_f(C0)[1]} × (1/2)^({_f(t)[1]}/{_f(half)[1]}) {_ap(Ct)[1]} mg/L", caption=T("concentration à l'instant t")))
    res.add(T("Concentration plasmatique"), lines, primary=True)
    extra = [_q(k, r"\mathrm{h^{-1}}", "h⁻¹", caption=T("constante d'élimination k = ln 2 / t½")),
             _q(k * V, r"\mathrm{L/h}", "L/h", caption=T("clairance CL = k V")),
             _q(C0 / k, r"\mathrm{mg\,h/L}", "mg·h/L", caption=T("aire sous la courbe ASC = D / CL"))]
    if t is not None:
        fl, ft = _pct(Ct / C0)
        extra.insert(0, item(latex=rf"\frac{{C(t)}}{{C_0}} = {fl}", text=f"C(t)/C₀ = {ft}", caption=T("fraction restante")))
    extra.append(note(T("Injection intraveineuse unique, distribution instantanée, élimination d'ordre 1 ; environ 5 demi-vies pour éliminer 97 %.")))
    res.add(T("Autres valeurs"), extra)
    tmax = float(max(5 * half, (t or 0) * 1.5))
    ts = sp.Symbol("t")
    res.pod(T("Tracé"), lambda: plotting.line_plot(ts, [(r"C(t)\ (\mathrm{mg/L})", C0 * sp.exp(-k * ts))], xrange=(0, tmax),
                                                   points=[(float(t), float(Ct), "")] if t is not None else None), budget=3)
    return True


# ================================================================== physiology

_CALORIE_CUE = (r"apports?\s+(?:calorique|[eé]nerg[eé]tique)s?|besoins?\s+(?:caloriques?|[eé]nerg[eé]tiques?|en\s+calories|journaliers\s+en\s+calories)|"
                r"calories?\s+(?:par\s+jour|journali[eè]res?|quotidiennes?|pour\s+(?:perdre|maigrir|maintenir|prendre))|combien\s+de\s+calories|"
                r"daily\s+calori(?:es|c\s+(?:needs?|intake))|calori(?:e|c)\s+(?:needs?|intake|requirements?)|"
                r"calories?\s+(?:per\s+day|a\s+day|to\s+(?:lose|maintain|gain))|how\s+many\s+calories|\btdee\b|maintenance\s+calories|"
                r"d[eé]pense\s+[eé]nerg[eé]tique\s+(?:totale|journali[eè]re|quotidienne)|total\s+daily\s+energy")


def _activity_factor(low):
    """(factor, label, given?) from words such as « sédentaire », « modéré », "active"."""
    for pat, f, name in ((r"extr[eê]mement\s+actif|extremely\s+active|athl[eè]tes?\b|athletes?\b", "1.9", T("extrêmement actif")),
                         (r"tr[eè]s\s+actif|very\s+active|tr[eè]s\s+sportif", "1.725", T("très actif")),
                         (r"l[eé]g[eè]re|l[eé]ger|peu\s+actif|lightly\s+active|light\s+activity|light\b", "1.375", T("activité légère")),
                         (r"s[eé]dentaire|sedentary", "1.2", T("sédentaire")),
                         (r"mod[eé]r[eé]|moderate|\bactif\b|\bactive\b|sportif", "1.55", T("activité modérée"))):
        if re.search(pat, low):
            return sp.Rational(f), f, name, True
    return sp.Rational("1.2"), "1.2", T("sédentaire"), False


def _calorie_needs(res, sexes, values, low):
    """Daily calorie needs (BMR × activity factor) and a weight-loss or weight-gain target."""
    fac, fs, name, given = _activity_factor(low)
    lose = re.search(r"perdre\s+(?:du\s+)?poids|perte\s+de\s+poids|maigrir|mincir|r[eé]gime|lose\s+weight|weight\s+loss|losing\s+weight|"
                     r"d[eé]ficit|deficit|\bcut(?:ting)?\b", low)
    gain = re.search(r"prendre\s+(?:du\s+)?(?:poids|masse)|prise\s+de\s+(?:poids|masse)|grossir|gain\s+weight|weight\s+gain|\bbulk", low)
    sex_word = {"m": T("homme"), "f": T("femme")}
    kcal = pick("kcal/j", "kcal/day")
    keep, goal = [], []
    for s in sexes:
        b = values[s]
        need = float(b * fac)
        cap = T("%(a)s, × %(f)s", a=name, f=fs) + (f" ({sex_word[s]})" if len(sexes) > 1 else "")
        keep.append(item(latex=rf"{float(b):.0f} \times {fs} \approx {need:.0f}\ \mathrm{{kcal}}",
                         text=f"{float(b):.0f} × {fs} ≈ {need:.0f} {kcal}", caption=cap))
        if lose:
            floor = 1500 if s == "m" else 1200
            target = need - 500
            goal.append(item(latex=rf"{need:.0f} - 500 \approx {target:.0f}\ \mathrm{{kcal}}", text=f"{need:.0f} − 500 ≈ {target:.0f} {kcal}",
                             caption=T("déficit d'environ 500 kcal par jour") + (f" ({sex_word[s]})" if len(sexes) > 1 else "")))
            if target < max(floor, float(b)):
                goal.append(note(T("Sous le repère minimal (%(m)s kcal par jour, ou le métabolisme de base) : viser plutôt %(v)s kcal par jour.",
                                   m=floor, v=f"{max(floor, float(b)):.0f}")))
        elif gain:
            goal.append(item(latex=rf"{need:.0f} + 300 \text{{ {T('à')} }} 500 \approx {need + 300:.0f} \text{{ {T('à')} }} {need + 500:.0f}\ \mathrm{{kcal}}",
                             text=f"{need:.0f} + 300 {T('à')} 500 ≈ {need + 300:.0f} {T('à')} {need + 500:.0f} {kcal}",
                             caption=T("surplus de 300 à 500 kcal par jour") + (f" ({sex_word[s]})" if len(sexes) > 1 else "")))
    res.add(T("Besoins caloriques quotidiens"), keep, primary=not goal)
    if goal:
        res.add(T("Objectif : perte de poids") if lose else T("Objectif : prise de poids"), goal, primary=True)
    notes = []
    if not given:
        notes.append(note(T("Activité non précisée : sédentaire (× 1,2). Facteurs : 1,375 activité légère, 1,55 modérée, 1,725 très actif, "
                            "1,9 extrêmement actif.")))
    if lose:
        notes.append(note(T("500 kcal de moins par jour font environ 0,5 kg par semaine (1 kg de graisse ≈ 7 700 kcal). Sans suivi médical, "
                            "ne pas descendre sous environ 1 500 kcal par jour (homme) ou 1 200 (femme), ni sous le métabolisme de base.")))
    notes.append(note(T("Estimation statistique : écart de ±10 % courant d'une personne à l'autre.")))
    res.add(T("Remarque"), notes)


def _bmr(q, low, res):
    cal = re.search(_CALORIE_CUE, low)
    if not cal and not re.search(r"m[eé]tabolisme\s+(?:de\s+base|basal)|basal\s+metabolic|\bbmr\b|mifflin|harris[- ]benedict|d[eé]pense\s+[eé]nerg[eé]tique\s+de\s+repos|resting\s+(?:metabolic|energy)", low):
        return False
    mw = re.search(rf"{_N}\s*kg\b", low)
    mh = re.search(rf"{_N}\s*cm\b", low) or re.search(r"(\d\.\d+)\s*m\b", low)
    ma = re.search(rf"(\d+)\s*(?:ans|years?|yo\b|y/o)|(?:[âa]ge|aged?)\s*(?:de\s+|of\s+|=\s*)?(\d+)", low)
    male = re.search(r"\b(?:homme|male|man|masculin|men|gar[cç]on)\b", low)
    female = re.search(r"\b(?:femme|female|woman|f[eé]minin|women|fille)\b", low)
    if cal and not (mw and mh and ma) and not (mw and (male or female)):
        return False                                       # « combien de calories dans une pomme »: not a body
    if not mw or not mh or not ma:
        if cal:
            raise ParseError(T("Donnez le sexe, la masse, la taille et l'âge, par ex. « apport calorique femme 60 kg 165 cm 35 ans »."))
        raise ParseError(T("Donnez le sexe, la masse, la taille et l'âge, par ex. « métabolisme de base homme 70 kg 175 cm 30 ans »."))
    W = _r(mw.group(1))
    H = _r(mh.group(1)) * (100 if mh.re.pattern.startswith(r"(\d\.") else 1)
    A = _r(ma.group(1) or ma.group(2))
    sexes = (["m"] if male and not female else ["f"] if female and not male else ["m", "f"])
    sex_word = {"m": T("homme"), "f": T("femme")}
    label = T("besoins caloriques") if cal else T("métabolisme de base")
    res.interpretation(rf"\text{{{label}}}\colon\; " + (rf"\text{{{sex_word[sexes[0]]}}},\ " if len(sexes) == 1 else "")
                       + rf"{_f(W)[0]}\ \mathrm{{kg}},\ {_f(H)[0]}\ \mathrm{{cm}},\ {_f(A)[0]}\ \text{{{T('ans')}}}",
                       f"{label}{colon()}" + (f"{sex_word[sexes[0]]}, " if len(sexes) == 1 else "") + f"{_f(W)[1]} kg, {_f(H)[1]} cm, {_f(A)[1]} {T('ans')}")
    lines, hb = [], []
    kcal = pick("kcal/j", "kcal/day")
    for s in sexes:
        c = 5 if s == "m" else -161
        v = 10 * W + sp.Rational(25, 4) * H - 5 * A + c
        sign = "+ 5" if s == "m" else "- 161"
        lines.append(item(latex=rf"10 \times {_f(W)[0]} + 6.25 \times {_f(H)[0]} - 5 \times {_f(A)[0]} {sign} {_ap(v)[0]}\ \mathrm{{kcal}}",
                          text=f"10 × {_f(W)[1]} + 6.25 × {_f(H)[1]} − 5 × {_f(A)[1]} {sign.replace('-', '−')} {_ap(v)[1]} {kcal}",
                          caption=T("Mifflin-St Jeor (%(s)s)", s=sex_word[s]) if len(sexes) > 1 else T("équation de Mifflin-St Jeor (1990), en kcal par jour")))
        if s == "m":
            h = sp.Rational("88.362") + sp.Rational("13.397") * W + sp.Rational("4.799") * H - sp.Rational("5.677") * A
        else:
            h = sp.Rational("447.593") + sp.Rational("9.247") * W + sp.Rational("3.098") * H - sp.Rational("4.330") * A
        hb.append(_q(h, r"\mathrm{kcal}", kcal, caption=T("Harris-Benedict révisée (Roza et Shizgal, 1984), %(s)s", s=sex_word[s])))
    res.add(T("Formule"), item(latex=r"MB = 10\,m + 6.25\,h - 5\,a + s" if pick("fr", "en") == "fr" else r"BMR = 10\,m + 6.25\,h - 5\,a + s",
                               text=pick("MB = 10 m + 6.25 h − 5 a + s", "BMR = 10 m + 6.25 h − 5 a + s"),
                               caption=T("m en kg, h en cm, a en années ; s = +5 (homme), −161 (femme)")))
    if cal:
        _calorie_needs(res, sexes, {s: 10 * W + sp.Rational(25, 4) * H - 5 * A + (5 if s == "m" else -161) for s in sexes}, low)
        res.add(T("Métabolisme de base"), lines)
        return True
    res.add(T("Métabolisme de base"), lines, primary=True)
    v0 = 10 * W + sp.Rational(25, 4) * H - 5 * A + (5 if sexes[0] == "m" else -161)
    acts = [("1.2", T("sédentaire")), ("1.375", T("activité légère")), ("1.55", T("activité modérée")), ("1.725", T("très actif")), ("1.9", T("extrêmement actif"))]
    tbl = item(latex=r"\begin{array}{l|c|r}\text{" + T("activité") + r"} & \text{" + T("facteur") + r"} & \text{kcal} \\ \hline "
               + r" \\ ".join(rf"\text{{{name}}} & {f} & {float(v0 * sp.Rational(f)):.0f}" for f, name in acts) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{name} × {f} ≈ {float(v0 * sp.Rational(f)):.0f} kcal" for f, name in acts))
    tbl["narrow"] = r"\begin{array}{c|r}\times & \text{kcal} \\ \hline " + r" \\ ".join(rf"{f} & {float(v0 * sp.Rational(f)):.0f}" for f, _ in acts) + r"\end{array}"
    res.add(T("Besoins énergétiques quotidiens"), tbl)
    res.add(T("Autres valeurs"), hb + [_q(v0 * sp.Rational("4.184"), r"\mathrm{kJ}", pick("kJ/j", "kJ/day"), caption=T("en kilojoules (Mifflin-St Jeor)")),
                                       note(T("Estimation statistique : écart de ±10 % courant d'une personne à l'autre."))])
    return True


def _lotka(q, low, res):
    if not re.search(r"lotka[- ]volterra|proies?[- ]pr[eé]dateurs?|pr[eé]dateurs?[- ]proies?|predator[- ]prey|prey[- ]predator", low):
        return False
    if re.search(r"(?:x|y)\s*'|d[xy]\s*/\s*dt", low):
        return False                     # explicit equations: the ODE system handler draws them
    a = _param(low, r"α|\balpha|\ba(?=\s*=)")
    b = _param(low, r"β|\bbeta|\bb(?=\s*=)")
    c = _param(low, r"γ|\bgamma|\bc(?=\s*=)")
    d = _param(low, r"δ|\bdelta|\bd(?=\s*=)")
    x0 = _param(low, r"\bx_?0|proies?\s+initiales?|initial\s+prey|(?<![a-z])proies?|prey")
    y0 = _param(low, r"\by_?0|pr[eé]dateurs?\s+initiaux|initial\s+predators?|(?<![a-z])pr[eé]dateurs?|predators?")
    eqs = item(latex=r"\frac{dx}{dt} = \alpha x - \beta x y,\quad \frac{dy}{dt} = \delta x y - \gamma y", text="x' = α x − β x y, y' = δ x y − γ y")
    if None in (a, b, c, d):
        if re.search(r"\d", low) and any(v is not None for v in (a, b, c, d)):
            raise ParseError(T("Donnez α, β, γ et δ, par ex. « Lotka-Volterra α = 1, β = 0.1, γ = 1.5, δ = 0.075 »."))
        res.interpretation(r"\text{" + T("modèle proie-prédateur de Lotka-Volterra") + "}", T("modèle proie-prédateur de Lotka-Volterra"))
        res.add(T("Équations"), [eqs, note(T("x : proies ; y : prédateurs ; α : croissance des proies ; β : prédation ; γ : mortalité des prédateurs ; δ : efficacité de conversion."))],
                primary=True)
        res.add(T("Équilibres"), [item(latex=r"(0,\ 0)", text="(0, 0)", caption=T("extinction : point selle")),
                                  item(latex=r"\left(\frac{\gamma}{\delta},\ \frac{\alpha}{\beta}\right)", text="(γ/δ, α/β)", caption=T("coexistence : centre"))])
        res.add(T("Propriétés"), [item(latex=r"V(x, y) = \delta x - \gamma \ln x + \beta y - \alpha \ln y", text="V = δ x − γ ln x + β y − α ln y",
                                       caption=T("intégrale première : les trajectoires sont des courbes fermées")),
                                  item(latex=r"T \approx \frac{2\pi}{\sqrt{\alpha\gamma}}", text="T ≈ 2π / √(α γ)", caption=T("période des petites oscillations")),
                                  note(T("Les moyennes sur une période valent les valeurs d'équilibre ; le pic des prédateurs suit celui des proies."))])
        res.add(T("Exemple"), note(T("« Lotka-Volterra α = 1, β = 0.1, γ = 1.5, δ = 0.075, x0 = 10, y0 = 5 »")))
        return True
    if min(a, b, c, d) <= 0:
        raise ParseError(T("Les paramètres doivent être positifs."))
    xe, ye = c / d, a / b
    res.interpretation(rf"\text{{Lotka-Volterra}}\colon\; \alpha = {_f(a)[0]},\ \beta = {_f(b)[0]},\ \gamma = {_f(c)[0]},\ \delta = {_f(d)[0]}",
                       f"Lotka-Volterra{colon()}α = {_f(a)[1]}, β = {_f(b)[1]}, γ = {_f(c)[1]}, δ = {_f(d)[1]}")
    def k(v, latex=True):
        return "" if v == 1 else _f(v)[0] + (r"\," if latex else " ")
    res.add(T("Équations"), item(latex=rf"\frac{{dx}}{{dt}} = {k(a)}x - {k(b)}x y,\quad \frac{{dy}}{{dt}} = {k(d)}x y - {k(c)}y",
                                 text=f"x' = {k(a, False)}x − {k(b, False)}x y, y' = {k(d, False)}x y − {k(c, False)}y"))
    res.add(T("Équilibre de coexistence"), item(latex=rf"x^* = \frac{{\gamma}}{{\delta}} {_ap(xe)[0]},\quad y^* = \frac{{\alpha}}{{\beta}} {_ap(ye)[0]}",
                                                text=f"x* = γ/δ {_ap(xe)[1]}, y* = α/β {_ap(ye)[1]}"), primary=True)
    res.add(T("Autres valeurs"), [item(latex=r"(0,\ 0)", text="(0, 0)", caption=T("extinction : point selle")),
                                  _q(2 * sp.pi / sp.sqrt(a * c), "", "", caption=T("période des petites oscillations 2π/√(αγ)")),
                                  item(latex=rf"\lambda = \pm i\sqrt{{\alpha\gamma}} {_ap(sp.sqrt(a * c))[0]}\,i", text=f"λ = ±i √(αγ) {_ap(sp.sqrt(a * c))[1]} i",
                                       caption=T("valeurs propres de la jacobienne à l'équilibre : centre"))])
    if x0 is not None and y0 is not None and x0 > 0 and y0 > 0:
        af, bf, cf, df = (float(v) for v in (a, b, c, d))

        def plot():
            import numpy as np
            T_end = float(min(6 * 2 * math.pi / math.sqrt(af * cf), 200))
            n = 3000
            dt = T_end / n
            x, y = float(x0), float(y0)
            xs, ys = [x], [y]
            f = lambda x, y: (af * x - bf * x * y, df * x * y - cf * y)
            for _ in range(n):
                k1 = f(x, y)
                k2 = f(x + dt / 2 * k1[0], y + dt / 2 * k1[1])
                k3 = f(x + dt / 2 * k2[0], y + dt / 2 * k2[1])
                k4 = f(x + dt * k3[0], y + dt * k3[1])
                x += dt / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
                y += dt / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
                xs.append(x)
                ys.append(y)
            t = np.linspace(0, T_end, n + 1)[::5]
            return plotting.arrays_line_plot("t", t, [(r"x\ (\text{" + T("proies") + "})", np.array(xs[::5])),
                                                      (r"y\ (\text{" + T("prédateurs") + "})", np.array(ys[::5]))])
        res.pod(T("Tracé"), plot, budget=3)
    return True


def _bacteria(q, low, res):
    md = re.search(rf"(?:doubl\w*\s+(?:toutes\s+les|every|each)|toutes\s+les|every|temps\s+de\s+(?:doublement|g[eé]n[eé]ration)\s*(?:de\s+|=\s*)?|"
                   rf"doubling\s+time\s*(?:of\s+|=\s*)?|generation\s+time\s*(?:of\s+|=\s*)?)\s*{_N}\s*{_TIME}", low)
    if not md or not re.search(r"bact[eé]ri|cellules?|cells?|culture|doubl|g[eé]n[eé]ration|generation|micro-?organism", low):
        return False
    if re.search(r"int[eé]r[eê]ts?|interest|placement|investment|capital|€|\$|prix|price|population\s+mondiale", low):
        return False
    td = _minutes(md.group(1), md.group(2))
    rest = low[:md.start()] + " " + low[md.end():]
    mt = re.search(rf"(?:pendant|for|en|after|apr[eè]s|au\s+bout\s+de|over|in|durant)\s+{_N}\s*{_TIME}", rest)
    if not mt:
        raise ParseError(T("Précisez la durée, par ex. « pendant 3 h »."))
    t = _minutes(mt.group(1), mt.group(2))
    if td <= 0:
        raise ParseError(T("Le temps de doublement doit être positif."))
    n = t / td
    factor = sp.Integer(2) ** n if n.is_Integer else sp.Float(2 ** float(n), 15)
    mN = re.search(rf"{_N}\s*(?:bact[eé]ries|cellules|cells|bacteria|individus|organismes)|\bn_?0\s*=\s*{_N}|(?:initial(?:e|ement)?|au\s+d[eé]part|population\s+initiale)\s*(?:de\s+|of\s+)?{_N}", low)
    N0 = _r(next(g for g in mN.groups() if g)) if mN else None
    tv, tut, tux = _duration_tex(t)
    dv, dut, dux = _duration_tex(td)
    res.interpretation(rf"\text{{{T('croissance exponentielle')}}}\colon\; t_d = {_f(dv)[0]}\ {dut},\ t = {_f(tv)[0]}\ {tut}" + (rf",\ N_0 = {_f(N0)[0]}" if N0 else ""),
                       f"{T('croissance exponentielle')}{colon()}td = {_f(dv)[1]} {dux}, t = {_f(tv)[1]} {tux}" + (f", N₀ = {_f(N0)[1]}" if N0 else ""))
    res.add(T("Formule"), item(latex=r"N(t) = N_0 \cdot 2^{t / t_d}", text="N(t) = N₀ · 2^(t / td)"))
    lines = [item(latex=rf"n = \frac{{t}}{{t_d}} = \frac{{{_f(t)[0]}\ \mathrm{{min}}}}{{{_f(td)[0]}\ \mathrm{{min}}}} {_ap(n)[0]}", text=f"n = t/td = {_f(t)[1]} min / {_f(td)[1]} min {_ap(n)[1]}",
                  caption=T("nombre de générations")),
             item(latex=rf"\frac{{N}}{{N_0}} = 2^{{{_f(n)[0]}}} {_ap(factor)[0]}", text=f"N/N₀ = 2^{_f(n)[1]} {_ap(factor)[1]}", caption=T("facteur multiplicatif"))]
    if N0:
        lines.append(item(latex=rf"N = {_f(N0)[0]} \times {_f(factor)[0]} {_ap(N0 * factor)[0]}", text=f"N = {_f(N0)[1]} × {_f(factor)[1]} {_ap(N0 * factor)[1]}",
                          caption=T("population finale")))
    res.add(T("Croissance"), lines, primary=True)
    mu = sp.log(2) / td
    res.add(T("Autres valeurs"), [_q(mu, r"\mathrm{min^{-1}}", "min⁻¹", caption=T("taux de croissance μ = ln 2 / td")),
                                  _q(mu * 60, r"\mathrm{h^{-1}}", "h⁻¹"),
                                  note(T("Phase exponentielle : ressources illimitées ; en réalité la croissance ralentit (phase stationnaire)."))])
    return True


def _heart_rate(q, low, res):
    zones_asked = bool(re.search(r"zones?\s+(?:de\s+)?(?:fr[eé]quence\s+cardiaque|cardiaques?|d'entra[iî]nement\s+cardiaque)|heart\s+rate\s+zones?|\bhr\s+zones?|"
                                 r"karvonen|fr[eé]quence\s+cardiaque\s+(?:cible|d'entra[iî]nement)|target\s+heart\s+rate|training\s+heart\s+rate", low))
    if not zones_asked and not re.search(r"fr[eé]quence\s+cardiaque\s+max|fc\s*max|maximum\s+heart\s+rate|max(?:imal)?\s+heart\s+rate|\bmhr\b|\bhr\s*max", low):
        return False
    ma = re.search(r"(\d+)\s*(?:ans|years?|yo\b|y/o|-year-old)|(?:[âa]ge|aged?)\s*(?:de\s+|of\s+|=\s*)?(\d+)", low)
    if not ma:
        raise ParseError(T("Précisez l'âge, par ex. « fréquence cardiaque maximale à 40 ans »."))
    A = _r(ma.group(1) or ma.group(2))
    if not 0 < A < 120:
        raise ParseError(T("Âge invalide."))
    hr = 220 - A
    tanaka = 208 - sp.Rational(7, 10) * A
    bpm = pick("bpm", "bpm")
    rest = _param(low, r"(?:fc\s+|fr[eé]quence\s+(?:cardiaque\s+)?)?(?:au\s+|de\s+)?repos|resting(?:\s+heart\s+rate|\s+hr)?|rest")
    karvonen = rest is not None and 0 < rest < hr
    res.interpretation(rf"\text{{{T('fréquence cardiaque maximale')}}}\colon\; {_f(A)[0]}\ \text{{{T('ans')}}}" if not zones_asked else
                       rf"\text{{{T('zones de fréquence cardiaque')}}}\colon\; {_f(A)[0]}\ \text{{{T('ans')}}}"
                       + (rf",\ \text{{{T('repos')}}}\ {_f(rest)[0]}\ \mathrm{{bpm}}" if karvonen else ""),
                       (f"{T('fréquence cardiaque maximale')}{colon()}{_f(A)[1]} {T('ans')}" if not zones_asked else
                        f"{T('zones de fréquence cardiaque')}{colon()}{_f(A)[1]} {T('ans')}" + (f", {T('repos')} {_f(rest)[1]} bpm" if karvonen else "")))
    max_items = [item(latex=rf"FC_{{\max}} = 220 - {_f(A)[0]} = {_f(hr)[0]}\ \mathrm{{{bpm}}}" if pick("fr", "en") == "fr"
                      else rf"HR_{{\max}} = 220 - {_f(A)[0]} = {_f(hr)[0]}\ \mathrm{{bpm}}",
                      text=f"{pick('FCmax', 'HRmax')} = 220 − {_f(A)[1]} = {_f(hr)[1]} bpm", caption=T("formule classique (Fox)")),
                 item(latex=rf"208 - 0.7 \times {_f(A)[0]} {_ap(tanaka)[0]}\ \mathrm{{bpm}}", text=f"208 − 0.7 × {_f(A)[1]} {_ap(tanaka)[1]} bpm",
                      caption=T("formule de Tanaka (2001), plus juste après 40 ans"))]
    if not zones_asked:
        res.add(T("Fréquence cardiaque maximale"), max_items, primary=True)
    zones = [(50, 60, T("récupération")), (60, 70, T("endurance fondamentale")), (70, 80, T("aérobie")), (80, 90, T("seuil")), (90, 100, T("effort maximal"))]

    def at(p):
        return rest + (hr - rest) * sp.Rational(p, 100) if karvonen else hr * sp.Rational(p, 100)
    tbl = item(latex=r"\begin{array}{c|c|l}\% & \mathrm{bpm} & \text{" + T("zone") + r"} \\ \hline "
               + r" \\ ".join(rf"{lo}\text{{–}}{hi} & {_f(at(lo), 3)[0]}\text{{–}}{_f(at(hi), 3)[0]} & \text{{{name}}}" for lo, hi, name in zones) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{lo}–{hi} %{colon()}{_f(at(lo), 3)[1]}–{_f(at(hi), 3)[1]} bpm ({name})" for lo, hi, name in zones),
               caption=(T("méthode de Karvonen : %% de la réserve cardiaque (FCmax − FC repos = %(r)s bpm)", r=_f(hr - rest)[1]) if karvonen else
                        T("en % de la FC maximale (220 − âge)")))
    tbl["narrow"] = r"\begin{array}{c|c}\% & \mathrm{bpm} \\ \hline " + r" \\ ".join(rf"{lo}\text{{–}}{hi} & {_f(at(lo), 3)[0]}\text{{–}}{_f(at(hi), 3)[0]}"
                                                                                for lo, hi, _ in zones) + r"\end{array}"
    res.add(T("Zones d'entraînement"), tbl, primary=zones_asked)
    if zones_asked:
        res.add(T("Fréquence cardiaque maximale"), max_items)
    extra = []
    if karvonen:
        extra.append(item(latex=rf"FC_{{\mathrm{{cible}}}} = FC_{{\mathrm{{repos}}}} + p\,(FC_{{\max}} - FC_{{\mathrm{{repos}}}})" if pick("fr", "en") == "fr"
                          else r"HR_{\mathrm{target}} = HR_{\mathrm{rest}} + p\,(HR_{\max} - HR_{\mathrm{rest}})",
                          text=pick("FC cible = FC repos + p (FCmax − FC repos)", "HR target = HR rest + p (HRmax − HR rest)"),
                          caption=T("méthode de Karvonen : réserve de %(r)s bpm", r=_f(hr - rest)[1])))
    elif zones_asked:
        extra.append(note(T("Donnez la fréquence de repos (« repos 60 ») pour des zones selon la méthode de Karvonen, plus individuelles.")))
    extra.append(note(T("Estimations moyennes : l'écart-type est d'environ 10 bpm ; seule une épreuve d'effort mesure la vraie valeur.")))
    res.add(T("Remarque"), extra)
    return True


def _drip(q, low, res):
    if not re.search(r"d[eé]bit\s+(?:de\s+)?(?:la\s+)?perfusion|perfusion|drip\s+rate|\biv\s+(?:drip|rate|infusion)|infusion\s+rate|gouttes?\s+par\s+min|drops?\s+per\s+min", low):
        return False
    V, vraw = _volume(re.sub(r"\d+\s*(?:gouttes?|gtt|drops?)\s*(?:par|/|per)\s*ml", " ", low))
    mt = re.search(rf"(?:en|over|in|pendant|for|sur|durant)\s+{_N}\s*{_TIME}", low)
    mdf = re.search(r"(\d+)\s*(?:gouttes?|gtt|drops?)\s*(?:par|/|per)\s*ml", low)
    if V is None or not mt:
        raise ParseError(T("Donnez le volume et la durée, par ex. « débit de perfusion 1 L en 8 h avec 20 gouttes par mL »."))
    mins = _minutes(mt.group(1), mt.group(2))
    if mins <= 0:
        raise ParseError(T("La durée doit être positive."))
    mL = V * 1000
    DF = _r(mdf.group(1)) if mdf else sp.Integer(20)
    rate_h = mL / mins * 60
    drops = mL * DF / mins
    res.interpretation(rf"\text{{{T('débit de perfusion')}}}\colon\; V = {_f(mL)[0]}\ \mathrm{{mL}},\ t = {_f(mins)[0]}\ \mathrm{{min}},\ {_f(DF)[0]}\ \text{{{T('gouttes/mL')}}}",
                       f"{T('débit de perfusion')}{colon()}V = {_f(mL)[1]} mL, t = {_f(mins)[1]} min, {_f(DF)[1]} {T('gouttes/mL')}")
    res.add(T("Formule"), item(latex=r"\text{" + T("gouttes/min") + r"} = \frac{V\ (\mathrm{mL}) \times \text{" + T("facteur de goutte") + r"}}{t\ (\mathrm{min})}",
                               text=f"{T('gouttes/min')} = V (mL) × {T('facteur de goutte')} / t (min)"))
    res.add(T("Débit"), [item(latex=rf"\frac{{{_f(mL)[0]} \times {_f(DF)[0]}}}{{{_f(mins)[0]}}} {_ap(drops)[0]}\ \text{{{T('gouttes/min')}}}",
                              text=f"{_f(mL)[1]} × {_f(DF)[1]} / {_f(mins)[1]} {_ap(drops)[1]} {T('gouttes/min')}"),
                         _q(rate_h, r"\mathrm{mL/h}", "mL/h", caption=T("débit volumique (pousse-seringue, pompe)"))], primary=True)
    res.add(T("Autres valeurs"), [item(latex=rf"\approx {int(sp.floor(drops + sp.Rational(1, 2)))}\ \text{{{T('gouttes/min')}}}", text=f"≈ {int(sp.floor(drops + sp.Rational(1, 2)))} {T('gouttes/min')}",
                                       caption=T("arrondi pour le réglage")),
                                  note(T("Facteur de goutte : 20 gouttes/mL pour un perfuseur standard, 60 pour un microperfuseur.") if mdf else
                                       T("Facteur de goutte supposé : 20 gouttes/mL (perfuseur standard ; 60 pour un microperfuseur)."))])
    return True


def handle_biology(q, res):
    low = q.lower().replace("’", "'")
    if not re.search(r"\bsir\b|reproduction|immunit|hardy|punnett|[eé]chiquier|croisement|\bcross\b|hybrid|plasma|pharmaco|dose|m[eé]tabolisme|metabolic|"
                     r"\bbmr\b|mifflin|harris|lotka|pr[eé]dat|bact[eé]ri|doubl|g[eé]n[eé]ration|cardiaque|heart|\bhr\b|karvonen|perfusion|drip|infusion|\br_?0\b|"
                     r"[eé]pid[eé]mi|energ|calori|tdee", low):
        return False
    return bool(_sir(q, low, res) or _reproduction(q, low, res) or _hardy_weinberg(q, low, res) or _punnett(q, low, res)
                or _pharmaco(q, low, res) or _bmr(q, low, res) or _lotka(q, low, res) or _bacteria(q, low, res)
                or _heart_rate(q, low, res) or _drip(q, low, res))
