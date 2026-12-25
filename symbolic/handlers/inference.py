"""Inferential statistics: two-sample, paired and Welch t tests, one-way ANOVA, F test of variances, one-proportion z test,
normal and Poisson approximations of the binomial law, the central limit theorem, Spearman correlation, Shapiro-Wilk,
Mann-Whitney, confidence interval of a regression slope."""

from __future__ import annotations

import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note


def _f(v, d=6):
    return f"{float(v):.{d}g}"


def _nums(text):
    vals = [v for v in re.split(r"\s*,\s*|\s+", text.strip().strip("{}[]()")) if v]
    try:
        return [float(v) for v in vals]
    except ValueError:
        raise ParseError(T("Des listes de nombres sont attendues, par ex. « 5.1, 4.9, 5.3 et 4.2, 4.5, 4.4 »."))


def _groups(text, k=None):
    parts = [p for p in re.split(r"\s*;\s*|\s*\|\s*|\s+(?:et|and|vs\.?|versus|contre)\s+", text.strip()) if p.strip()]
    groups = [_nums(p) for p in parts]
    if (k and len(groups) != k) or len(groups) < 2 or any(len(g) < 2 for g in groups):
        raise ParseError(T("Des listes de nombres sont attendues, par ex. « 5.1, 4.9, 5.3 et 4.2, 4.5, 4.4 »."))
    return groups


def _decision(res, p, h0=None):
    res.add(T("Décision"), [note(T("Au seuil de 5 % : on rejette H₀ (p < 0,05).") if p < 0.05 else T("Au seuil de 5 % : on ne rejette pas H₀ (p ≥ 0,05).")),
                            note(T("Au seuil de 1 % : on rejette H₀ (p < 0,01).") if p < 0.01 else T("Au seuil de 1 % : on ne rejette pas H₀ (p ≥ 0,01)."))]
            + ([note(h0)] if h0 else []))


def _mean_sd(g):
    n = len(g)
    m = sum(g) / n
    return m, math.sqrt(sum((x - m) ** 2 for x in g) / (n - 1)), n


def _list_tex(g):
    return ", ".join(f"{x:g}" for x in g)


def _two_sample(res, a, b):
    from scipy import stats as sst
    m1, s1, n1 = _mean_sd(a)
    m2, s2, n2 = _mean_sd(b)
    welch = sst.ttest_ind(a, b, equal_var=False)
    pooled = sst.ttest_ind(a, b, equal_var=True)
    se = math.sqrt(s1 ** 2 / n1 + s2 ** 2 / n2)
    df = se ** 4 / ((s1 ** 2 / n1) ** 2 / (n1 - 1) + (s2 ** 2 / n2) ** 2 / (n2 - 1))
    res.interpretation(rf"H_0 : \mu_1 = \mu_2,\quad x = ({_list_tex(a)}),\ y = ({_list_tex(b)})",
                       f"H0{colon()}μ1 = μ2, x = ({_list_tex(a)}), y = ({_list_tex(b)})")
    res.add(T("Test de Welch"), [item(latex=rf"t = \frac{{\bar x - \bar y}}{{\sqrt{{s_x^2/n_x + s_y^2/n_y}}}} \approx {_f(welch.statistic)}",
                                      text=f"t ≈ {_f(welch.statistic)}"),
                                 item(latex=rf"\text{{ddl}} \approx {_f(df, 4)},\quad p \approx {_f(welch.pvalue, 4)}",
                                      text=f"{T('ddl')} ≈ {_f(df, 4)}, p ≈ {_f(welch.pvalue, 4)}", caption=T("bilatéral"))], primary=True)
    res.add(T("Résumé"), [item(latex=rf"\bar x = {_f(m1)},\ s_x = {_f(s1)},\ n_x = {n1}", text=f"x̄ = {_f(m1)}, sx = {_f(s1)}, nx = {n1}"),
                          item(latex=rf"\bar y = {_f(m2)},\ s_y = {_f(s2)},\ n_y = {n2}", text=f"ȳ = {_f(m2)}, sy = {_f(s2)}, ny = {n2}")])
    res.add(T("Variances supposées égales (Student)"), item(latex=rf"t \approx {_f(pooled.statistic)},\quad \text{{ddl}} = {n1 + n2 - 2},\quad p \approx {_f(pooled.pvalue, 4)}",
                                                           text=f"t ≈ {_f(pooled.statistic)}, {T('ddl')} = {n1 + n2 - 2}, p ≈ {_f(pooled.pvalue, 4)}"))
    _decision(res, welch.pvalue)
    res.add(T("Remarque"), note(T("Le test de Welch ne suppose pas les variances égales ; c'est le choix par défaut de R (t.test).")))
    return True


def _paired(res, a, b):
    from scipy import stats as sst
    if len(a) != len(b):
        raise ParseError(T("Les deux séries appariées doivent avoir la même longueur."))
    d = [y - x for x, y in zip(a, b)]
    md, sd, n = _mean_sd(d)
    if sd == 0:
        raise ParseError(T("Les différences ne doivent pas être toutes égales."))
    r = sst.ttest_rel(b, a)
    res.interpretation(rf"H_0 : \mu_d = 0,\quad d = y - x = ({_list_tex(d)})", f"H0{colon()}μd = 0, d = y − x = ({_list_tex(d)})")
    res.add(T("Statistique t"), item(latex=rf"t = \frac{{\bar d}}{{s_d / \sqrt{{n}}}} = \frac{{{_f(md)}}}{{{_f(sd)} / \sqrt{{{n}}}}} \approx {_f(r.statistic)}",
                                     text=f"t ≈ {_f(r.statistic)}"), primary=True)
    res.add(T("Résumé"), [item(latex=rf"\bar d = {_f(md)},\ s_d = {_f(sd)},\ n = {n},\ \text{{ddl}} = {n - 1}",
                               text=f"d̄ = {_f(md)}, sd = {_f(sd)}, n = {n}, {T('ddl')} = {n - 1}"),
                          item(latex=rf"p \approx {_f(r.pvalue, 4)}", text=f"p ≈ {_f(r.pvalue, 4)}", caption=T("bilatéral"))])
    _decision(res, r.pvalue)
    res.add(T("Méthode"), note(T("On travaille sur les différences d'une même unité avant et après : c'est un test t à un échantillon sur d.")))
    return True


def _anova(res, groups):
    from scipy import stats as sst
    k, N = len(groups), sum(len(g) for g in groups)
    grand = sum(sum(g) for g in groups) / N
    means = [sum(g) / len(g) for g in groups]
    ssb = sum(len(g) * (m - grand) ** 2 for g, m in zip(groups, means))
    ssw = sum(sum((x - m) ** 2 for x in g) for g, m in zip(groups, means))
    if ssw == 0:
        raise ParseError(T("La variance intra-groupe est nulle : le test F n'a pas de sens."))
    dfb, dfw = k - 1, N - k
    F = (ssb / dfb) / (ssw / dfw)
    p = float(sst.f.sf(F, dfb, dfw))
    res.interpretation(rf"\text{{ANOVA}},\ {k}\ \text{{{T('groupes')}}},\ N = {N}", f"ANOVA, {k} {T('groupes')}, N = {N}")
    SS, MS, DF = pick("SC", "SS"), pick("CM", "MS"), T("ddl")
    res.add(T("Statistique F"), [item(latex=rf"F = \frac{{{SS}_B / {dfb}}}{{{SS}_W / {dfw}}} \approx {_f(F)}", text=f"F ≈ {_f(F)}"),
                                 item(latex=rf"p \approx {_f(p, 4)}", text=f"p ≈ {_f(p, 4)}")], primary=True)

    def anova_table(between, within, digits):
        return (r"\begin{array}{l|c|c|c|c}" + rf"\text{{{T('source')}}} & {SS} & \text{{{DF}}} & {MS} & F \\ \hline "
                + rf"\text{{{between}}} & {_f(ssb, digits)} & {dfb} & {_f(ssb / dfb, digits)} & {_f(F, digits)} \\ "
                + rf"\text{{{within}}} & {_f(ssw, digits)} & {dfw} & {_f(ssw / dfw, digits)} & \\ \hline "
                + rf"\text{{{T('total')}}} & {_f(ssb + ssw, digits)} & {N - 1} & & \end{{array}}")

    table = item(latex=anova_table(T("entre groupes"), T("intra-groupes"), 6),
                 text=f"{T('entre groupes')}{colon()}{SS} = {_f(ssb)}, {DF} = {dfb}{pick(' ; ', '; ')}{T('intra-groupes')}{colon()}{SS} = {_f(ssw)}, {DF} = {dfw}")
    table["narrow"] = anova_table(T("inter"), T("intra"), 4)      # narrow screens: short labels, 4 digits
    res.add(T("Tableau d'analyse de la variance"), table)
    res.add(T("Moyennes des groupes"), item(latex=r",\; ".join(rf"\bar x_{{{i + 1}}} = {_f(m)}" for i, m in enumerate(means)) + rf",\quad \bar x = {_f(grand)}",
                                            text=", ".join(f"x̄{i + 1} = {_f(m)}" for i, m in enumerate(means)) + f", x̄ = {_f(grand)}"))
    _decision(res, p, T("H₀ : toutes les moyennes sont égales."))
    return True


def _binom_events(text):
    """« P(X ≤ 55) », « P(45 ≤ X ≤ 55) », « P(X = 3) » -> (lo, hi) integer bounds (None = open)."""
    s = text.replace("≤", "<=").replace("≥", ">=").replace(" ", "")
    m = re.search(r"P\((\d+)(<=|<)X(<=|<)(\d+)\)", s, re.I)
    if m:
        lo, hi = int(m.group(1)) + (m.group(2) == "<"), int(m.group(4)) - (m.group(3) == "<")
        rel = {"<=": r"\le", "<": "<"}
        return lo, hi, rf"P({m.group(1)} {rel[m.group(2)]} X {rel[m.group(3)]} {m.group(4)})"
    m = re.search(r"P\(X(<=|<|>=|>|=)(\d+)\)", s, re.I)
    if not m:
        return None
    op, k = m.group(1), int(m.group(2))
    shown = {"<=": r"\le", "<": "<", ">=": r"\ge", ">": ">", "=": "="}[op]
    return {"<=": (None, k), "<": (None, k - 1), ">=": (k, None), ">": (k + 1, None), "=": (k, k)}[op] + (rf"P(X {shown} {k})",)


def _normal_binomial(res, n, p, ev):
    from scipy import stats as sst
    mu, sd = n * p, math.sqrt(n * p * (1 - p))
    lo, hi, shown = ev
    a = -math.inf if lo is None else lo - 0.5
    b = math.inf if hi is None else hi + 0.5
    approx = sst.norm.cdf(b, mu, sd) - sst.norm.cdf(a, mu, sd)
    exact = sst.binom.cdf(hi if hi is not None else n, n, p) - (sst.binom.cdf(lo - 1, n, p) if lo is not None and lo > 0 else 0)
    res.interpretation(rf"X \sim \mathcal{{B}}({n},\ {p:g}) \approx \mathcal{{N}}({_f(mu)},\ {_f(sd)}^2),\quad {shown}",
                       f"X ~ B({n}, {p:g}) ≈ N({_f(mu)}, {_f(sd)}²), {shown.replace(chr(92) + 'le', '≤').replace(chr(92) + 'ge', '≥')}")
    bounds = []
    if lo is not None:
        bounds.append(rf"\frac{{{lo} - 0.5 - {_f(mu)}}}{{{_f(sd)}}}")
    if hi is not None:
        bounds.append(rf"\frac{{{hi} + 0.5 - {_f(mu)}}}{{{_f(sd)}}}")
    res.add(T("Approximation normale"), [item(latex=rf"{shown} \approx {_f(approx, 6)}", text=f"≈ {_f(approx, 6)}",
                                              caption=T("avec correction de continuité"))], primary=True)
    res.add(T("Paramètres"), [item(latex=rf"\mu = n p = {_f(mu)},\quad \sigma = \sqrt{{n p (1 - p)}} \approx {_f(sd)}", text=f"μ = {_f(mu)}, σ ≈ {_f(sd)}"),
                              item(latex=r"z = " + r",\ ".join(bounds), text="z = " + ", ".join(
                                  ([f"({lo} − 0.5 − {_f(mu)})/{_f(sd)}"] if lo is not None else []) + ([f"({hi} + 0.5 − {_f(mu)})/{_f(sd)}"] if hi is not None else [])))])
    res.add(T("Valeur exacte (loi binomiale)"), item(latex=rf"{shown} \approx {_f(exact, 6)}", text=f"≈ {_f(exact, 6)}"))
    ok = n * p >= 5 and n * (1 - p) >= 5
    res.add(T("Conditions"), note(T("n p = %(a)s et n (1 − p) = %(b)s sont au moins 5 : l'approximation est raisonnable.", a=_f(n * p), b=_f(n * (1 - p))) if ok
                                  else T("n p = %(a)s ou n (1 − p) = %(b)s est inférieur à 5 : l'approximation est médiocre.", a=_f(n * p), b=_f(n * (1 - p)))))
    return True


def _poisson_binomial(res, n, p, ev):
    from scipy import stats as sst
    lam = n * p
    res.interpretation(rf"\mathcal{{B}}({n},\ {p:g}) \approx \mathcal{{P}}({_f(lam)})", f"B({n}, {p:g}) ≈ P({_f(lam)})")
    if ev:
        lo, hi, shown = ev
        a, b = (lo if lo is not None else 0), (hi if hi is not None else None)
        pois = (sst.poisson.cdf(b, lam) if b is not None else 1) - (sst.poisson.cdf(a - 1, lam) if a > 0 else 0)
        exact = (sst.binom.cdf(b, n, p) if b is not None else 1) - (sst.binom.cdf(a - 1, n, p) if a > 0 else 0)
        res.add(T("Approximation de Poisson"), item(latex=rf"{shown} \approx {_f(pois)}", text=f"≈ {_f(pois)}"), primary=True)
        res.add(T("Valeur exacte (loi binomiale)"), item(latex=rf"{shown} \approx {_f(exact)}", text=f"≈ {_f(exact)}"))
    else:
        res.add(T("Approximation de Poisson"), item(latex=rf"\lambda = n p = {n} \times {p:g} = {_f(lam)}", text=f"λ = n p = {_f(lam)}"), primary=True)
    rows = [(k, sst.binom.pmf(k, n, p), sst.poisson.pmf(k, lam)) for k in range(0, min(n, max(6, int(lam + 3 * math.sqrt(lam)) + 1)) + 1)]
    res.add(T("Comparaison"), item(latex=r"\begin{array}{c|c|c}k & \text{" + T("binomiale") + r"} & \text{Poisson} \\ \hline "
                                   + r" \\ ".join(rf"{k} & {b:.5f} & {q:.5f}" for k, b, q in rows) + r"\end{array}",
                                   text=pick(" ; ", "; ").join(f"{k}{colon()}{b:.5f} / {q:.5f}" for k, b, q in rows)))
    res.add(T("Conditions"), note(T("Approximation usuelle quand n est grand et p petit (par ex. n ≥ 30, p ≤ 0,1, n p ≤ 10 ou 15).")))
    return True


def _read_np(text):
    m = re.search(r"B\s*\(\s*(\d+)\s*[,;]\s*([\d.]+)\s*\)", text) or re.search(r"\bn\s*=\s*(\d+)\s*[,;]?\s*(?:et\s+|and\s+)?p\s*=\s*([\d.]+)", text)
    if not m:
        return None
    n, p = int(m.group(1)), float(m.group(2))
    if not 0 < p < 1 or n < 1:
        raise ParseError(T("Il faut n ≥ 1 et 0 < p < 1."))
    return n, p


def handle_inference(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # two-sample t test
    m = (re.match(r"^(?:le\s+)?test\s+(?:t|de\s+student|de\s+welch)\s+(?:de\s+comparaison\s+de\s+(?:deux\s+)?moyennes\s+|(?:de|à|a|pour)\s+deux\s+[eé]chantillons(?:\s+ind[eé]pendants)?\s+)(?:de\s+|sur\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:two[- ]sample|independent(?:[- ]samples?)?|welch'?s?)\s+t[- ]?test\s+(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        a, b = _groups(m.group(1), 2)
        return _two_sample(res, a, b)
    # paired t test
    m = (re.match(r"^(?:le\s+)?test\s+t\s+(?:appari[eé]|pour\s+(?:des\s+)?[eé]chantillons\s+appari[eé]s|sur\s+(?:des\s+)?donn[eé]es\s+appari[eé]es)\s*:?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:paired|matched[- ]pairs?|dependent)\s+(?:samples?\s+)?t[- ]?test\s*:?\s*(.+)$", low))
    if m:
        body = m.group(1)
        mb = re.match(r"^(?:avant|before)\s*:?\s*(.+?)\s*,?\s+(?:apr[eè]s|after)\s*:?\s*(.+)$", body)
        a, b = (_nums(mb.group(1)), _nums(mb.group(2))) if mb else _groups(body, 2)
        return _paired(res, a, b)
    # one-way ANOVA
    m = (re.match(r"^(?:l'|une\s+)?anova\s+(?:[aà]\s+un\s+facteur\s+)?(?:de\s+|sur\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+|a\s+)?(?:one[- ]way\s+)?anova\s+(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:l'\s*)?analyse\s+de\s+(?:la\s+)?variance\s+(?:[aà]\s+un\s+facteur\s+)?(?:de\s+|sur\s+|:\s*)?(.+)$", low))
    if m and re.search(r"\d", m.group(1)):
        groups = [_nums(g) for g in re.split(r"\s*;\s*|\s*\|\s*|\s+(?:et|and)\s+", m.group(1)) if g.strip()]
        if len(groups) < 2 or any(len(g) < 2 for g in groups):
            raise ParseError(T("Donnez au moins deux groupes séparés par « ; », par ex. « ANOVA 1, 2, 3 ; 4, 5, 6 »."))
        return _anova(res, groups)
    # normal / Poisson approximation of a binomial law
    if re.search(r"approximation|approxim[eé]e?\s+par|approximate", low) and re.search(r"binomi|B\s*\(", t, re.I):
        np_ = _read_np(t)
        if np_:
            ev = _binom_events(t)
            if re.search(r"poisson", low):
                return _poisson_binomial(res, *np_, ev)
            if re.search(r"normale?|gauss", low):
                if not ev:
                    raise ParseError(T("Précisez l'événement, par ex. « P(X ≤ 55) »."))
                return _normal_binomial(res, *np_, ev)
    m = re.match(r"^(?:(?:la\s+)?loi\s+de\s+poisson\s+)?approximation\s+(?:de\s+poisson\s+)?(?:de\s+|of\s+)?(?:la\s+loi\s+)?B\s*\(", t, re.I) \
        or re.match(r"^poisson\s+approximation\s+(?:of|to|for)\s+", t, re.I)
    if m and _read_np(t):
        return _poisson_binomial(res, *_read_np(t), _binom_events(t))
    # one-proportion z test
    m = (re.match(r"^(?:le\s+)?test\s+(?:de\s+conformit[eé]\s+)?(?:d'une\s+|de\s+(?:la\s+)?)?proportion\s+(?:z\s+)?:?\s*(\d+)\s+(?:succ[eè]s\s+)?(?:sur|/)\s*(\d+)\s*,?\s*(?:contre|avec|pour)?\s*p\s*_?0?\s*=\s*([\d.]+)$", low)
         or re.match(r"^(?:the\s+)?(?:one[- ]proportion\s+z[- ]?test|proportion\s+(?:z[- ]?)?test|one[- ]sample\s+proportion\s+test)\s*:?\s*(\d+)\s+(?:successes\s+)?(?:out\s+of|/|of)\s*(\d+)\s*,?\s*(?:against|vs\.?|with)?\s*p\s*_?0?\s*=\s*([\d.]+)$", low))
    if m:
        from scipy import stats as sst
        k, n, p0 = int(m.group(1)), int(m.group(2)), float(m.group(3))
        if not 0 <= k <= n or not 0 < p0 < 1:
            raise ParseError(T("Il faut 0 ≤ k ≤ n et 0 < p₀ < 1."))
        ph = k / n
        z = (ph - p0) / math.sqrt(p0 * (1 - p0) / n)
        pv = 2 * sst.norm.sf(abs(z))
        res.interpretation(rf"H_0 : p = {p0:g},\quad \hat p = \frac{{{k}}}{{{n}}} = {_f(ph)}", f"H0{colon()}p = {p0:g}, p̂ = {k}/{n} = {_f(ph)}")
        res.add(T("Statistique z"), item(latex=rf"z = \frac{{\hat p - p_0}}{{\sqrt{{p_0 (1 - p_0) / n}}}} = \frac{{{_f(ph)} - {p0:g}}}{{\sqrt{{{p0:g} \times {1 - p0:g} / {n}}}}} \approx {_f(z)}",
                                         text=f"z ≈ {_f(z)}"), primary=True)
        res.add(T("p-valeur"), [item(latex=rf"p = P(|Z| \ge {_f(abs(z), 4)}) \approx {_f(pv, 4)}", text=f"p ≈ {_f(pv, 4)}", caption=T("bilatéral")),
                                item(latex=rf"P(Z \ge {_f(z, 4)}) \approx {_f(sst.norm.sf(z), 4)}", text=f"P(Z ≥ {_f(z, 4)}) ≈ {_f(sst.norm.sf(z), 4)}", caption=T("unilatéral à droite"))])
        _decision(res, pv)
        res.add(T("Conditions"), note(T("n p₀ = %(a)s et n (1 − p₀) = %(b)s doivent être au moins 5 (ou 10).", a=_f(n * p0), b=_f(n * (1 - p0)))))
        return True
    # central limit theorem
    if re.match(r"^(?:le\s+)?th[eé]or[eè]me\s+(?:central\s+limite|de\s+la\s+limite\s+centrale)|^(?:the\s+)?central\s+limit\s+theorem", low):
        from scipy import stats as sst
        mu = re.search(r"(?:moyenne|mean|μ|mu)\s*(?:=|de|of)?\s*(-?[\d.]+)", low)
        sd = re.search(r"(?:[eé]cart[- ]type|sd|standard\s+deviation|σ|sigma)\s*(?:=|de|of)?\s*([\d.]+)", low)
        n = re.search(r"\bn\s*=\s*(\d+)", low)
        ev = re.search(r"P\s*\(\s*(?:la\s+)?(?:moyenne|sample\s+mean|mean|x̄|xbar|x\s*bar)\s*(<=|>=|<|>|≤|≥)\s*(-?[\d.]+)\s*\)", t, re.I)
        if not (mu and sd and n):
            raise ParseError(T("Donnez la moyenne, l'écart-type et n, par ex. « théorème central limite moyenne 50 écart type 10 n = 25 P(moyenne > 52) »."))
        mu, sd, n = float(mu.group(1)), float(sd.group(1)), int(n.group(1))
        se = sd / math.sqrt(n)
        res.interpretation(rf"\bar X \approx \mathcal{{N}}\!\left({mu:g},\ \left(\frac{{{sd:g}}}{{\sqrt{{{n}}}}}\right)^2\right)", f"X̄ ≈ N({mu:g}, ({sd:g}/√{n})²)")
        out = [item(latex=rf"\sigma_{{\bar X}} = \frac{{\sigma}}{{\sqrt n}} = \frac{{{sd:g}}}{{\sqrt{{{n}}}}} = {_f(se)}", text=f"σ(X̄) = {sd:g}/√{n} = {_f(se)}")]
        if ev:
            op, x = ev.group(1).replace("≤", "<=").replace("≥", ">="), float(ev.group(2))
            z = (x - mu) / se
            pr = sst.norm.cdf(z) if op in ("<", "<=") else sst.norm.sf(z)
            sym = {"<": "<", "<=": r"\le", ">": ">", ">=": r"\ge"}[op]
            res.add(T("Probabilité"), [item(latex=rf"P(\bar X {sym} {x:g}) = P\!\left(Z {sym} \frac{{{x:g} - {mu:g}}}{{{_f(se)}}}\right) = P(Z {sym} {_f(z, 4)}) \approx {_f(pr, 6)}",
                                            text=f"P(X̄ {op} {x:g}) = P(Z {op} {_f(z, 4)}) ≈ {_f(pr, 6)}")], primary=True)
            res.add(T("Écart-type de la moyenne"), out)
        else:
            res.add(T("Écart-type de la moyenne"), out, primary=True)
        res.add(T("Théorème"), note(T("Pour n assez grand (souvent n ≥ 30), la moyenne de n tirages indépendants suit approximativement N(μ, σ²/n), quelle que soit la loi de départ.")))
        return True
    # F test of two variances
    m = (re.match(r"^(?:le\s+)?test\s+(?:f|de\s+fisher)\s+(?:de\s+comparaison\s+de(?:s)?\s+(?:deux\s+)?variances\s+|d'[eé]galit[eé]\s+des\s+variances\s+)?(?:de\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?f[- ]?test\s+(?:for\s+(?:equal(?:ity\s+of)?\s+)?variances\s+|of\s+variances\s+|variances\s+)?(?:of\s+|:\s*)?(.+)$", low))
    if m:
        from scipy import stats as sst
        body = m.group(1)
        mv = re.match(r"^(?:variances?\s+)?([\d.]+)\s+(?:et|and|,)\s+([\d.]+)\s*,?\s*(?:avec|with)?\s*n\s*(?:_?1)?\s*=\s*(\d+)\s*(?:et|and|,)\s*(?:n\s*(?:_?2)?\s*=\s*)?(\d+)$", body)
        if mv:
            v1, v2, n1, n2 = float(mv.group(1)), float(mv.group(2)), int(mv.group(3)), int(mv.group(4))
        else:
            a, b = _groups(body, 2)
            (_, s1, n1), (_, s2, n2) = _mean_sd(a), _mean_sd(b)
            v1, v2 = s1 ** 2, s2 ** 2
        if v1 <= 0 or v2 <= 0:
            raise ParseError(T("Les variances doivent être strictement positives."))
        F = v1 / v2
        pv = 2 * min(sst.f.cdf(F, n1 - 1, n2 - 1), sst.f.sf(F, n1 - 1, n2 - 1))
        res.interpretation(rf"H_0 : \sigma_1^2 = \sigma_2^2,\quad s_1^2 = {_f(v1)},\ s_2^2 = {_f(v2)},\ n_1 = {n1},\ n_2 = {n2}",
                           f"H0{colon()}σ1² = σ2², s1² = {_f(v1)}, s2² = {_f(v2)}, n1 = {n1}, n2 = {n2}")
        res.add(T("Statistique F"), [item(latex=rf"F = \frac{{s_1^2}}{{s_2^2}} = \frac{{{_f(v1)}}}{{{_f(v2)}}} \approx {_f(F)}", text=f"F ≈ {_f(F)}"),
                                     item(latex=rf"\text{{ddl}} = ({n1 - 1},\ {n2 - 1}),\quad p \approx {_f(pv, 4)}", text=f"{T('ddl')} = ({n1 - 1}, {n2 - 1}), p ≈ {_f(pv, 4)}",
                                          caption=T("bilatéral"))], primary=True)
        lo, hi = sst.f.ppf(0.025, n1 - 1, n2 - 1), sst.f.ppf(0.975, n1 - 1, n2 - 1)
        res.add(T("Valeurs critiques"), item(latex=rf"[{_f(lo, 4)},\ {_f(hi, 4)}]", text=f"[{_f(lo, 4)}, {_f(hi, 4)}]", caption=T("on ne rejette pas H₀ si F est dans cet intervalle (5 %)")))
        _decision(res, pv)
        res.add(T("Remarque"), note(T("Le test F suppose des populations normales ; il y est très sensible.")))
        return True
    # Shapiro-Wilk
    m = (re.match(r"^(?:le\s+)?test\s+de\s+shapiro(?:[- ]wilk)?\s+(?:de\s+|sur\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?shapiro(?:[- ]wilk)?\s+(?:normality\s+)?test\s+(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        from scipy import stats as sst
        xs = _nums(m.group(1).replace(";", ","))
        if not 3 <= len(xs) <= 5000:
            raise ParseError(T("Le test de Shapiro-Wilk demande de 3 à 5000 valeurs."))
        r = sst.shapiro(xs)
        res.interpretation(rf"\text{{Shapiro-Wilk}},\ n = {len(xs)}", f"Shapiro-Wilk, n = {len(xs)}")
        res.add(T("Statistique W"), [item(latex=rf"W \approx {_f(r.statistic, 5)}", text=f"W ≈ {_f(r.statistic, 5)}"),
                                     item(latex=rf"p \approx {_f(r.pvalue, 4)}", text=f"p ≈ {_f(r.pvalue, 4)}")], primary=True)
        _decision(res, r.pvalue, T("H₀ : les données viennent d'une loi normale."))
        res.add(T("Remarque"), note(T("Avec peu de valeurs, le test a peu de puissance : ne pas rejeter H₀ ne prouve pas la normalité.")))
        return True
    # Mann-Whitney
    m = (re.match(r"^(?:le\s+)?test\s+(?:u\s+)?de\s+mann[- ]whitney(?:[- ]wilcoxon)?\s+(?:de\s+|sur\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?mann[- ]whitney(?:[- ]wilcoxon)?(?:\s+u)?\s+test\s+(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?wilcoxon\s+rank[- ]sum\s+test\s+(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        from scipy import stats as sst
        a, b = _groups(m.group(1), 2)
        r = sst.mannwhitneyu(a, b, alternative="two-sided")
        u1 = r.statistic
        u2 = len(a) * len(b) - u1
        res.interpretation(rf"\text{{Mann-Whitney}},\ x = ({_list_tex(a)}),\ y = ({_list_tex(b)})", f"Mann-Whitney, x = ({_list_tex(a)}), y = ({_list_tex(b)})")
        res.add(T("Statistique U"), [item(latex=rf"U = \min(U_1, U_2) = \min({_f(u1)},\ {_f(u2)}) = {_f(min(u1, u2))}", text=f"U = {_f(min(u1, u2))}"),
                                     item(latex=rf"p \approx {_f(r.pvalue, 4)}", text=f"p ≈ {_f(r.pvalue, 4)}", caption=T("bilatéral"))], primary=True)
        _decision(res, r.pvalue, T("H₀ : les deux échantillons viennent de la même loi."))
        res.add(T("Méthode"), note(T("On classe toutes les valeurs ensemble ; U₁ compte, pour chaque paire (x, y), les cas où x > y (½ en cas d'égalité). Test non paramétrique, sans hypothèse de normalité.")))
        return True
    # Spearman correlation
    m = (re.match(r"^(?:le\s+)?(?:coefficient\s+de\s+)?corr[eé]lation\s+(?:des\s+rangs\s+)?de\s+spearman\s+(?:de\s+|entre\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?spearman(?:'s)?\s+(?:rank\s+)?(?:correlation(?:\s+coefficient)?|rho)\s+(?:of\s+|between\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        from scipy import stats as sst
        body = m.group(1)
        pts = re.findall(r"\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", body)
        if pts:
            xs, ys = [float(a) for a, _ in pts], [float(b) for _, b in pts]
        else:
            xs, ys = _groups(body, 2)
        if len(xs) != len(ys) or len(xs) < 3:
            raise ParseError(T("Donnez au moins trois points, par ex. « (1,2), (2,1), (3,4) »."))
        r = sst.spearmanr(xs, ys)
        rx, ry = sst.rankdata(xs), sst.rankdata(ys)
        d2 = sum((a - b) ** 2 for a, b in zip(rx, ry))
        n = len(xs)
        res.interpretation(rf"\rho_S,\ n = {n}", f"ρ_S, n = {n}")
        res.add(T("Coefficient de Spearman"), item(latex=rf"\rho_S \approx {_f(r.statistic, 6)}", text=f"ρ ≈ {_f(r.statistic, 6)}"), primary=True)
        res.add(T("Rangs"), [item(latex=r"\begin{array}{c|c|c|c}x & y & \text{" + T("rang") + r"}(x) & \text{" + T("rang") + r"}(y) \\ \hline "
                                  + r" \\ ".join(rf"{a:g} & {b:g} & {c:g} & {e:g}" for a, b, c, e in zip(xs, ys, rx, ry)) + r"\end{array}",
                                  text=pick(" ; ", "; ").join(f"({a:g}, {b:g}) → ({c:g}, {e:g})" for a, b, c, e in zip(xs, ys, rx, ry))),
                             item(latex=rf"\rho_S = 1 - \frac{{6 \sum d_i^2}}{{n (n^2 - 1)}} = 1 - \frac{{6 \times {d2:g}}}{{{n} \times {n * n - 1}}}",
                                  text=f"ρ = 1 − 6 Σd²/(n(n²−1)) = 1 − 6 × {d2:g}/({n} × {n * n - 1})", caption=T("formule exacte sans ex aequo"))])
        res.add(T("p-valeur"), item(latex=rf"p \approx {_f(r.pvalue, 4)}", text=f"p ≈ {_f(r.pvalue, 4)}", caption=T("bilatéral")))
        res.add(T("Remarque"), note(T("Le coefficient de Spearman est la corrélation de Pearson des rangs : il mesure une liaison monotone, pas forcément linéaire.")))
        return True
    # confidence interval of a regression slope
    m = (re.match(r"^(?:l'\s*)?intervalle\s+de\s+confiance\s+(?:[aà]\s+\d+\s*%\s+)?(?:de\s+|pour\s+)?la\s+pente\s+(?:de\s+la\s+(?:droite\s+de\s+)?r[eé]gression\s+)?(?:de\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:\d+\s*%\s+)?(?:(?:regression\s+)?slope\s+confidence\s+interval|confidence\s+interval\s+for\s+the\s+(?:regression\s+)?slope)\s+(?:of\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        from scipy import stats as sst
        pts = re.findall(r"\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", m.group(1))
        if len(pts) < 3:
            raise ParseError(T("Donnez au moins trois points, par ex. « (1,2), (2,1), (3,4) »."))
        xs, ys = [float(a) for a, _ in pts], [float(b) for _, b in pts]
        lv = re.search(r"(\d+(?:\.\d+)?)\s*%", t)
        level = float(lv.group(1)) / 100 if lv else 0.95
        r = sst.linregress(xs, ys)
        n = len(xs)
        tc = sst.t.ppf(1 - (1 - level) / 2, n - 2)
        lo, hi = r.slope - tc * r.stderr, r.slope + tc * r.stderr
        res.interpretation(rf"\hat y = a + b x,\quad n = {n}", f"ŷ = a + b x, n = {n}")
        res.add(T("Intervalle de confiance de la pente"), item(latex=rf"b \in [{_f(lo)},\ {_f(hi)}]", text=f"b ∈ [{_f(lo)}, {_f(hi)}]",
                                                              caption=T("niveau %(l)s %%", l=f"{level * 100:g}")), primary=True)
        res.add(T("Calcul"), [item(latex=rf"b = {_f(r.slope)},\quad a = {_f(r.intercept)}", text=f"b = {_f(r.slope)}, a = {_f(r.intercept)}"),
                              item(latex=rf"b \pm t_{{{n - 2}}}\, SE(b) = {_f(r.slope)} \pm {_f(tc, 4)} \times {_f(r.stderr)}", text=f"b ± t SE(b) = {_f(r.slope)} ± {_f(tc, 4)} × {_f(r.stderr)}",
                                   caption=T("loi de Student à n − 2 = %(d)s degrés de liberté", d=n - 2))])
        res.add(T("Test de la pente nulle"), item(latex=rf"t = \frac{{b}}{{SE(b)}} \approx {_f(r.slope / r.stderr)},\quad p \approx {_f(r.pvalue, 4)}",
                                                 text=f"t ≈ {_f(r.slope / r.stderr)}, p ≈ {_f(r.pvalue, 4)}", caption=T("H₀ : b = 0")))
        return True
    return False


# ================================================================== nonparametric tests, power, estimation (round 16)

def _signed_rank_p(ranks, w_plus):
    """Exact two-sided p-value of the signed-rank statistic, by counting sign assignments (ties allowed: half ranks)."""
    twice = [int(round(2 * r)) for r in ranks]
    total = sum(twice)
    dist = {0: 1}
    for r in twice:
        nxt = dict(dist)
        for s, c in dist.items():
            nxt[s + r] = nxt.get(s + r, 0) + c
        dist = nxt
    n_all = 2 ** len(twice)
    w2 = int(round(2 * w_plus))
    low = min(w2, total - w2)
    tail = sum(c for s, c in dist.items() if s <= low)
    return min(1.0, 2 * tail / n_all)


def _wilcoxon(res, a, b):
    from scipy import stats as sst
    if b is not None and len(a) != len(b):
        raise ParseError(T("Les deux séries appariées doivent avoir la même longueur."))
    d_all = [y - x for x, y in zip(a, b)] if b is not None else list(a)
    d = [v for v in d_all if v != 0]
    if len(d) < 2:
        raise ParseError(T("Il faut au moins deux différences non nulles."))
    ranks = list(sst.rankdata([abs(v) for v in d]))
    wp = sum(r for r, v in zip(ranks, d) if v > 0)
    wm = sum(r for r, v in zip(ranks, d) if v < 0)
    n = len(d)
    exact = n <= 30
    if exact:
        p = _signed_rank_p(ranks, wp)
    else:
        mu = n * (n + 1) / 4
        ties = {}
        for r in ranks:
            ties[r] = ties.get(r, 0) + 1
        var = n * (n + 1) * (2 * n + 1) / 24 - sum(t ** 3 - t for t in ties.values()) / 48
        z = (min(wp, wm) - mu) / math.sqrt(var)
        p = float(2 * sst.norm.cdf(z))
    res.interpretation(rf"\text{{Wilcoxon}},\ d_i = ({_list_tex(d_all)})", f"Wilcoxon, d = ({_list_tex(d_all)})")
    res.add(T("Statistique de Wilcoxon"), [item(latex=rf"W^+ = {_f(wp)},\quad W^- = {_f(wm)},\quad W = \min(W^+, W^-) = {_f(min(wp, wm))}",
                                                text=f"W+ = {_f(wp)}, W− = {_f(wm)}, W = {_f(min(wp, wm))}"),
                                           item(latex=rf"p \approx {_f(p, 4)}", text=f"p ≈ {_f(p, 4)}",
                                                caption=T("bilatéral, loi exacte") if exact else T("bilatéral, approximation normale"))], primary=True)

    def table(head):
        return (r"\begin{array}{r|r|r|c}" + head + r" \\ \hline "
                + r" \\ ".join(rf"{v:g} & {abs(v):g} & {r:g} & {'+' if v > 0 else '-'}" for v, r in zip(d, ranks)) + r"\end{array}")

    res.add(T("Rangs des différences"), item(latex=table(rf"d_i & |d_i| & \text{{{T('rang')}}} & \text{{{T('signe')}}}"),
                                             text=pick(" ; ", "; ").join(f"{v:g} → {r:g}" for v, r in zip(d, ranks)),
                                             caption=(T("différences nulles écartées : %(k)s", k=len(d_all) - n) if len(d_all) > n else T("d = après − avant") if b is not None else None)))
    _decision(res, p, T("H₀ : la médiane des différences est nulle."))
    res.add(T("Méthode"), note(T("On classe les |dᵢ| (rangs moyens en cas d'égalité) ; W⁺ est la somme des rangs des différences positives. "
                                 "Test non paramétrique, sans hypothèse de normalité.")))
    return True


def _kruskal(res, groups):
    from scipy import stats as sst
    allv = [v for g in groups for v in g]
    N = len(allv)
    ranks = list(sst.rankdata(allv))
    sums, k, pos = [], len(groups), 0
    for g in groups:
        sums.append(sum(ranks[pos:pos + len(g)]))
        pos += len(g)
    r = sst.kruskal(*groups)
    H0 = 12 / (N * (N + 1)) * sum(R ** 2 / len(g) for R, g in zip(sums, groups)) - 3 * (N + 1)
    res.interpretation(rf"\text{{Kruskal-Wallis}},\ {k}\ \text{{{T('groupes')}}},\ N = {N}", f"Kruskal-Wallis, {k} {T('groupes')}, N = {N}")
    res.add(T("Statistique H"), [item(latex=rf"H \approx {_f(r.statistic)},\quad \text{{{T('ddl')}}} = {k - 1}", text=f"H ≈ {_f(r.statistic)}, {T('ddl')} = {k - 1}"),
                                 item(latex=rf"p \approx {_f(r.pvalue, 4)}", text=f"p ≈ {_f(r.pvalue, 4)}", caption=T("approximation du khi deux"))], primary=True)
    res.add(T("Sommes des rangs"), [item(latex=r",\quad ".join(rf"R_{{{i + 1}}} = {_f(R)}\ (n_{{{i + 1}}} = {len(g)})" for i, (R, g) in enumerate(zip(sums, groups))),
                                         text=", ".join(f"R{i + 1} = {_f(R)} (n{i + 1} = {len(g)})" for i, (R, g) in enumerate(zip(sums, groups)))),
                                    item(latex=rf"H = \frac{{12}}{{N (N + 1)}} \sum_i \frac{{R_i^2}}{{n_i}} - 3 (N + 1) \approx {_f(H0)}",
                                         text=f"H = 12/(N(N + 1)) Σ Ri²/ni − 3(N + 1) ≈ {_f(H0)}",
                                         caption=T("avant la correction pour les ex aequo") if abs(H0 - r.statistic) > 1e-9 else None)])
    _decision(res, r.pvalue, T("H₀ : les groupes viennent de la même loi."))
    res.add(T("Remarque"), note(T("Version non paramétrique de l'ANOVA à un facteur, sur les rangs. Avec de petits groupes (moins de 5 valeurs), "
                                  "l'approximation du khi deux est grossière.")))
    return True


def _fisher_exact(res, a, b, c, d):
    from scipy import stats as sst
    odds, p = sst.fisher_exact([[a, b], [c, d]], alternative="two-sided")
    _, pg = sst.fisher_exact([[a, b], [c, d]], alternative="greater")
    _, pl = sst.fisher_exact([[a, b], [c, d]], alternative="less")
    n = a + b + c + d
    pobs = math.comb(a + b, a) * math.comb(c + d, c) / math.comb(n, a + c)
    res.interpretation(rf"\begin{{pmatrix}} {a} & {b} \\ {c} & {d} \end{{pmatrix}}", f"[[{a}, {b}], [{c}, {d}]]")
    res.add(T("Test exact de Fisher"), [item(latex=rf"p \approx {_f(p, 4)}", text=f"p ≈ {_f(p, 4)}", caption=T("bilatéral")),
                                        item(latex=rf"\text{{{T('rapport des cotes')}}} = \frac{{a d}}{{b c}} = " + (_f(odds) if math.isfinite(odds) else r"\infty"),
                                             text=f"{T('rapport des cotes')} = {_f(odds) if math.isfinite(odds) else '∞'}")], primary=True)
    res.add(T("Probabilité du tableau observé"), item(latex=rf"\frac{{\binom{{{a + b}}}{{{a}}} \binom{{{c + d}}}{{{c}}}}}{{\binom{{{n}}}{{{a + c}}}}} \approx {_f(pobs, 4)}",
                                                      text=f"C({a + b}, {a}) C({c + d}, {c}) / C({n}, {a + c}) ≈ {_f(pobs, 4)}",
                                                      caption=T("loi hypergéométrique, marges fixées")))
    res.add(T("Tests unilatéraux"), [item(latex=rf"p_{{>}} \approx {_f(pg, 4)},\quad p_{{<}} \approx {_f(pl, 4)}", text=f"p> ≈ {_f(pg, 4)}, p< ≈ {_f(pl, 4)}")])
    _decision(res, p, T("H₀ : les deux caractères sont indépendants."))
    res.add(T("Méthode"), note(T("La p-valeur bilatérale additionne les probabilités des tableaux de mêmes marges au plus aussi probables que le tableau observé. "
                                 "Test exact, adapté aux petits effectifs (là où le khi deux ne l'est pas).")))
    return True


def _mcnemar(res, b, c):
    from scipy import stats as sst
    if b + c == 0:
        raise ParseError(T("b + c doit être positif."))
    chi = (b - c) ** 2 / (b + c)
    chic = (abs(b - c) - 1) ** 2 / (b + c)
    p, pc = float(sst.chi2.sf(chi, 1)), float(sst.chi2.sf(chic, 1))
    pe = float(min(1.0, 2 * sst.binom.cdf(min(b, c), b + c, 0.5)))
    res.interpretation(rf"\text{{McNemar}},\ b = {b},\ c = {c}", f"McNemar, b = {b}, c = {c}")
    res.add(T("Statistique du khi deux"), [item(latex=rf"\chi^2 = \frac{{(b - c)^2}}{{b + c}} = \frac{{{(b - c) ** 2}}}{{{b + c}}} \approx {_f(chi)}",
                                                text=f"χ² = (b − c)²/(b + c) ≈ {_f(chi)}"),
                                           item(latex=rf"p \approx {_f(p, 4)}", text=f"p ≈ {_f(p, 4)}", caption=T("1 degré de liberté"))], primary=True)
    res.add(T("Variantes"), [item(latex=rf"\chi^2_c = \frac{{(|b - c| - 1)^2}}{{b + c}} \approx {_f(chic)},\quad p \approx {_f(pc, 4)}",
                                  text=f"χ²c ≈ {_f(chic)}, p ≈ {_f(pc, 4)}", caption=T("correction de continuité d'Edwards")),
                             item(latex=rf"p = 2\, P(X \le {min(b, c)}),\ X \sim \mathcal{{B}}\left({b + c},\ \tfrac{{1}}{{2}}\right) \approx {_f(pe, 4)}",
                                  text=f"p = 2 P(X ≤ {min(b, c)}) ≈ {_f(pe, 4)}", caption=T("test binomial exact"))])
    _decision(res, p, T("H₀ : les deux proportions appariées sont égales (b et c ont la même espérance)."))
    res.add(T("Remarque"), note(T("Seules les paires discordantes b et c comptent. Si b + c < 25, préférez le test binomial exact.")))
    return True


def _fr_ui():
    from .common import _lang_is_fr
    return _lang_is_fr()


def _sign_test(res, plus, minus):
    from scipy import stats as sst
    n = plus + minus
    if n == 0:
        raise ParseError(T("Il faut au moins une différence non nulle."))
    k = min(plus, minus)
    p = float(min(1.0, 2 * sst.binom.cdf(k, n, 0.5)))
    res.interpretation(rf"\text{{{T('test du signe')}}} : {plus}\ (+),\ {minus}\ (-)", f"{T('test du signe')}{colon()}{plus} (+), {minus} (−)")
    res.add(T("p-valeur"), [item(latex=rf"p = 2\, P(X \le {k}),\quad X \sim \mathcal{{B}}\left({n},\ \tfrac{{1}}{{2}}\right)", text=f"p = 2 P(X ≤ {k}), X ~ B({n}, 1/2)"),
                            item(latex=rf"p = 2 \sum_{{j=0}}^{{{k}}} \binom{{{n}}}{{j}} \frac{{1}}{{2^{{{n}}}}} \approx {_f(p, 4)}", text=f"p ≈ {_f(p, 4)}", caption=T("bilatéral"))],
            primary=True)
    _decision(res, p, T("H₀ : « + » et « − » sont équiprobables (médiane des différences nulle)."))
    res.add(T("Méthode"), note(T("Sous H₀, le nombre de signes « + » suit la loi binomiale B(n, ½), n étant le nombre de différences non nulles.")))
    return True


def _z_power(res, d, n, alpha, one_sided):
    from scipy import stats as sst
    z = sst.norm.ppf(1 - alpha) if one_sided else sst.norm.ppf(1 - alpha / 2)
    shift = abs(d) * math.sqrt(n)
    power = sst.norm.cdf(shift - z) + (0 if one_sided else sst.norm.cdf(-shift - z))
    res.interpretation(rf"\text{{{T('puissance du test z')}}},\ d = {d:g},\ n = {n},\ \alpha = {alpha:g}",
                       f"{T('puissance du test z')}, d = {d:g}, n = {n}, α = {alpha:g}")
    res.add(T("Puissance"), item(latex=(rf"1 - \beta = \Phi\!\left(d \sqrt n - z_{{1-\alpha}}\right) = \Phi({_f(shift, 4)} - {_f(z, 4)}) \approx {_f(power, 4)}" if one_sided else
                                        rf"1 - \beta = \Phi\!\left(d \sqrt n - z_{{1-\alpha/2}}\right) + \Phi\!\left(-d \sqrt n - z_{{1-\alpha/2}}\right) \approx {_f(power, 4)}"),
                                 text=f"1 − β ≈ {_f(power, 4)}", caption=T("unilatéral") if one_sided else T("bilatéral")), primary=True)
    zb = sst.norm.ppf(0.8)
    need = math.ceil(((z + zb) / abs(d)) ** 2) if d else None
    out = [item(latex=rf"d \sqrt n = {d:g} \times \sqrt{{{n}}} = {_f(shift, 4)},\quad z = {_f(z, 4)}", text=f"d √n = {_f(shift, 4)}, z = {_f(z, 4)}"),
           item(latex=rf"\beta \approx {_f(1 - power, 4)}", text=f"β ≈ {_f(1 - power, 4)}", caption=T("risque de deuxième espèce"))]
    if need:
        out.append(item(latex=rf"n \ge \left(\frac{{z + z_{{0{{,}}8}}}}{{d}}\right)^2 \approx {_f(((z + zb) / abs(d)) ** 2, 4)} \Rightarrow n = {need}" if _fr_ui() else
                        rf"n \ge \left(\frac{{z + z_{{0.8}}}}{{d}}\right)^2 \approx {_f(((z + zb) / abs(d)) ** 2, 4)} \Rightarrow n = {need}",
                        text=f"n ≥ ((z + z0.8)/d)² ⇒ n = {need}", caption=T("taille d'échantillon pour une puissance de 80 %")))
    res.add(T("Calcul"), out)
    res.add(T("Définition"), note(T("La puissance est la probabilité de rejeter H₀ quand l'effet est réel ; d = (μ₁ − μ₀)/σ est la taille d'effet.")))
    return True


_LAWS = [("exp", r"exponentielle|exponential"), ("poisson", r"poisson"), ("normal", r"normale|normal|gaussienne|gaussian"),
         ("bernoulli", r"bernoulli"), ("geom", r"g[eé]om[eé]trique|geometric"), ("unif0", r"uniforme\s+sur\s+\[\s*0\s*,\s*(?:θ|theta|a|b)\s*\]|uniform\s+on\s+\[\s*0\s*,\s*(?:θ|theta|a|b)\s*\]|uniform\s*\(\s*0\s*,\s*(?:θ|theta)\s*\)"),
         ("unif", r"uniforme|uniform"), ("gamma", r"gamma")]


def _law_of(low):
    for key, pat in _LAWS:
        if re.search(pat, low):
            return key
    return None


def _sample_after_law(t):
    m = re.search(r"(?:avec|with|pour|for|sur|on|de|of|:)?\s*((?:-?\d+(?:\.\d+)?\s*[,;]\s*)+-?\d+(?:\.\d+)?)\s*$", t)
    if not m:
        raise ParseError(T("Donnez l'échantillon, par ex. « … de la loi exponentielle 1, 2, 3 »."))
    return [float(v) for v in re.split(r"\s*[,;]\s*", m.group(1))]


def _mle(res, law, xs):
    n = len(xs)
    mean = sum(xs) / n
    m2 = sum((x - mean) ** 2 for x in xs) / n
    S_ = sum(xs)
    lt = _list_tex(xs)
    res.interpretation(rf"\text{{{T('maximum de vraisemblance')}}},\ x = ({lt})", f"{T('maximum de vraisemblance')}, x = ({lt})")
    if law == "exp":
        if mean <= 0:
            raise ParseError(T("Les valeurs doivent être positives."))
        res.add(T("Estimateur"), item(latex=rf"\hat\lambda = \frac{{1}}{{\bar x}} = \frac{{{n}}}{{{S_:g}}} = {_f(1 / mean)}", text=f"λ̂ = 1/x̄ = {_f(1 / mean)}"), primary=True)
        steps = [(r"L(\lambda) = \prod \lambda e^{-\lambda x_i} = \lambda^n e^{-\lambda \sum x_i}", "L(λ) = λ^n e^(−λ Σxi)"),
                 (r"\ln L = n \ln \lambda - \lambda \sum x_i", "ln L = n ln λ − λ Σxi"),
                 (rf"\frac{{d \ln L}}{{d\lambda}} = \frac{{n}}{{\lambda}} - \sum x_i = 0 \Rightarrow \hat\lambda = \frac{{n}}{{\sum x_i}} = \frac{{{n}}}{{{S_:g}}}", "n/λ − Σxi = 0 ⇒ λ̂ = n / Σxi")]
    elif law == "poisson":
        res.add(T("Estimateur"), item(latex=rf"\hat\lambda = \bar x = {_f(mean)}", text=f"λ̂ = x̄ = {_f(mean)}"), primary=True)
        steps = [(r"\ln L = \sum x_i \ln \lambda - n \lambda - \sum \ln(x_i!)", "ln L = Σxi ln λ − n λ − Σ ln(xi!)"),
                 (r"\frac{d \ln L}{d\lambda} = \frac{\sum x_i}{\lambda} - n = 0 \Rightarrow \hat\lambda = \bar x", "Σxi/λ − n = 0 ⇒ λ̂ = x̄")]
    elif law == "normal":
        res.add(T("Estimateurs"), [item(latex=rf"\hat\mu = \bar x = {_f(mean)}", text=f"μ̂ = x̄ = {_f(mean)}"),
                                   item(latex=rf"\hat\sigma^2 = \frac{{1}}{{n}} \sum (x_i - \bar x)^2 = {_f(m2)},\quad \hat\sigma = {_f(math.sqrt(m2))}",
                                        text=f"σ̂² = (1/n) Σ(xi − x̄)² = {_f(m2)}, σ̂ = {_f(math.sqrt(m2))}", caption=T("biaisé : diviser par n − 1 donne s² = %(s)s", s=_f(m2 * n / (n - 1)) if n > 1 else "—"))],
                primary=True)
        steps = [(r"\ln L = -\frac{n}{2} \ln(2\pi\sigma^2) - \frac{1}{2\sigma^2} \sum (x_i - \mu)^2", "ln L = −n/2 ln(2πσ²) − Σ(xi − μ)²/(2σ²)"),
                 (r"\frac{\partial \ln L}{\partial \mu} = 0 \Rightarrow \hat\mu = \bar x,\quad \frac{\partial \ln L}{\partial \sigma^2} = 0 \Rightarrow \hat\sigma^2 = \frac{1}{n}\sum (x_i - \bar x)^2",
                  "∂/∂μ = 0 ⇒ μ̂ = x̄ ; ∂/∂σ² = 0 ⇒ σ̂² = (1/n) Σ(xi − x̄)²")]
    elif law == "bernoulli":
        if any(x not in (0, 1) for x in xs):
            raise ParseError(T("Des valeurs 0 ou 1 sont attendues."))
        res.add(T("Estimateur"), item(latex=rf"\hat p = \bar x = {_f(mean)}", text=f"p̂ = x̄ = {_f(mean)}"), primary=True)
        steps = [(r"\ln L = \sum x_i \ln p + \left(n - \sum x_i\right) \ln(1 - p)", "ln L = Σxi ln p + (n − Σxi) ln(1 − p)"),
                 (r"\frac{d \ln L}{dp} = \frac{\sum x_i}{p} - \frac{n - \sum x_i}{1 - p} = 0 \Rightarrow \hat p = \bar x", "⇒ p̂ = x̄")]
    elif law == "geom":
        if any(x < 1 for x in xs):
            raise ParseError(T("Des entiers au moins égaux à 1 sont attendus (rang du premier succès)."))
        res.add(T("Estimateur"), item(latex=rf"\hat p = \frac{{1}}{{\bar x}} = {_f(1 / mean)}", text=f"p̂ = 1/x̄ = {_f(1 / mean)}"), primary=True)
        steps = [(r"\ln L = n \ln p + \left(\sum x_i - n\right) \ln(1 - p)", "ln L = n ln p + (Σxi − n) ln(1 − p)"),
                 (r"\frac{d \ln L}{dp} = \frac{n}{p} - \frac{\sum x_i - n}{1 - p} = 0 \Rightarrow \hat p = \frac{1}{\bar x}", "⇒ p̂ = 1/x̄")]
    elif law in ("unif0", "unif"):
        if law == "unif0":
            res.add(T("Estimateur"), item(latex=rf"\hat\theta = \max x_i = {max(xs):g}", text=f"θ̂ = max xi = {max(xs):g}"), primary=True)
            steps = [(r"L(\theta) = \theta^{-n}\ \text{si}\ \theta \ge \max x_i,\ 0\ \text{sinon}" if _fr_ui() else r"L(\theta) = \theta^{-n}\ \text{if}\ \theta \ge \max x_i,\ 0\ \text{otherwise}",
                      T("L(θ) = θ^(−n) si θ ≥ max xi, 0 sinon")),
                     (r"L\ \text{décroît en}\ \theta \Rightarrow \hat\theta = \max x_i" if _fr_ui() else r"L\ \text{decreases in}\ \theta \Rightarrow \hat\theta = \max x_i",
                      T("L décroît en θ ⇒ θ̂ = max xi"))]
        else:
            res.add(T("Estimateurs"), item(latex=rf"\hat a = \min x_i = {min(xs):g},\quad \hat b = \max x_i = {max(xs):g}", text=f"â = {min(xs):g}, b̂ = {max(xs):g}"), primary=True)
            steps = [(r"L(a, b) = (b - a)^{-n}\ \text{si}\ a \le \min x_i,\ b \ge \max x_i" if _fr_ui() else r"L(a, b) = (b - a)^{-n}\ \text{if}\ a \le \min x_i,\ b \ge \max x_i",
                      T("L(a, b) = (b − a)^(−n) si a ≤ min xi et b ≥ max xi"))]
    else:
        raise ParseError(T("Lois prises en charge : exponentielle, Poisson, normale, Bernoulli, géométrique, uniforme."))
    res.add(T("Vraisemblance"), [item(latex=a, text=b) for a, b in steps])
    res.add(T("Méthode"), note(T("On maximise la vraisemblance L (le produit des densités en les observations), ou son logarithme, plus simple à dériver.")))
    return True


def _moments(res, law, xs):
    n = len(xs)
    mean = sum(xs) / n
    m2 = sum((x - mean) ** 2 for x in xs) / n
    lt = _list_tex(xs)
    res.interpretation(rf"\text{{{T('méthode des moments')}}},\ x = ({lt})", f"{T('méthode des moments')}, x = ({lt})")
    eqs = []
    if law == "unif0":
        res.add(T("Estimateur"), item(latex=rf"\hat\theta = 2 \bar x = 2 \times {_f(mean)} = {_f(2 * mean)}", text=f"θ̂ = 2x̄ = {_f(2 * mean)}"), primary=True)
        eqs = [(r"E[X] = \frac{\theta}{2} = \bar x", "E[X] = θ/2 = x̄")]
        if 2 * mean < max(xs):
            eqs.append((None, T("θ̂ < max xᵢ = %(m)s : estimation incompatible avec les données (l'estimateur du maximum de vraisemblance, max xᵢ, ne l'est jamais).", m=f"{max(xs):g}")))
    elif law == "unif":
        h = math.sqrt(3 * m2)
        res.add(T("Estimateurs"), item(latex=rf"\hat a = \bar x - \sqrt{{3 m_2}} = {_f(mean - h)},\quad \hat b = \bar x + \sqrt{{3 m_2}} = {_f(mean + h)}",
                                       text=f"â = {_f(mean - h)}, b̂ = {_f(mean + h)}"), primary=True)
        eqs = [(r"E[X] = \frac{a + b}{2} = \bar x,\quad V(X) = \frac{(b - a)^2}{12} = m_2", "E[X] = (a + b)/2 = x̄, V(X) = (b − a)²/12 = m2")]
    elif law in ("exp", "geom"):
        sym = r"\hat\lambda" if law == "exp" else r"\hat p"
        res.add(T("Estimateur"), item(latex=rf"{sym} = \frac{{1}}{{\bar x}} = {_f(1 / mean)}", text=f"{'λ̂' if law == 'exp' else 'p̂'} = 1/x̄ = {_f(1 / mean)}"), primary=True)
        eqs = [(r"E[X] = \frac{1}{\lambda} = \bar x" if law == "exp" else r"E[X] = \frac{1}{p} = \bar x", "E[X] = 1/λ = x̄" if law == "exp" else "E[X] = 1/p = x̄")]
    elif law in ("poisson", "bernoulli"):
        sym = r"\hat\lambda" if law == "poisson" else r"\hat p"
        res.add(T("Estimateur"), item(latex=rf"{sym} = \bar x = {_f(mean)}", text=f"{'λ̂' if law == 'poisson' else 'p̂'} = x̄ = {_f(mean)}"), primary=True)
        eqs = [(r"E[X] = \lambda = \bar x" if law == "poisson" else r"E[X] = p = \bar x", "E[X] = x̄")]
    elif law == "normal":
        res.add(T("Estimateurs"), item(latex=rf"\hat\mu = \bar x = {_f(mean)},\quad \hat\sigma^2 = m_2 = {_f(m2)}", text=f"μ̂ = {_f(mean)}, σ̂² = {_f(m2)}"), primary=True)
        eqs = [(r"E[X] = \mu = \bar x,\quad V(X) = \sigma^2 = m_2", "E[X] = μ = x̄, V(X) = σ² = m2")]
    elif law == "gamma":
        if m2 == 0:
            raise ParseError(T("La variance de l'échantillon est nulle."))
        res.add(T("Estimateurs"), item(latex=rf"\hat k = \frac{{\bar x^2}}{{m_2}} = {_f(mean ** 2 / m2)},\quad \hat\theta = \frac{{m_2}}{{\bar x}} = {_f(m2 / mean)}",
                                       text=f"k̂ = x̄²/m2 = {_f(mean ** 2 / m2)}, θ̂ = m2/x̄ = {_f(m2 / mean)}"), primary=True)
        eqs = [(r"E[X] = k \theta = \bar x,\quad V(X) = k \theta^2 = m_2", "E[X] = kθ = x̄, V(X) = kθ² = m2")]
    else:
        raise ParseError(T("Lois prises en charge : exponentielle, Poisson, normale, Bernoulli, géométrique, uniforme, gamma."))
    res.add(T("Équations des moments"), [item(latex=a, text=b) if a else note(b) for a, b in eqs]
            + [item(latex=rf"\bar x = {_f(mean)},\quad m_2 = \frac{{1}}{{n}} \sum (x_i - \bar x)^2 = {_f(m2)}", text=f"x̄ = {_f(mean)}, m2 = {_f(m2)}")])
    res.add(T("Méthode"), note(T("On égale les moments théoriques (espérance, variance) aux moments empiriques et on résout en les paramètres.")))
    return True


def _beta_posterior(res, a0, b0, k, n):
    from scipy import stats as sst
    if not (0 <= k <= n) or a0 <= 0 or b0 <= 0:
        raise ParseError(T("Il faut α, β > 0 et 0 ≤ k ≤ n."))
    a1, b1 = a0 + k, b0 + n - k
    mean = a1 / (a1 + b1)
    lo, hi = sst.beta.ppf(0.025, a1, b1), sst.beta.ppf(0.975, a1, b1)
    res.interpretation(rf"\text{{Beta}}({a0:g},\ {b0:g}),\ {k}\ \text{{{T('succès sur')}}}\ {n}", f"Beta({a0:g}, {b0:g}), {k} {T('succès sur')} {n}")
    res.add(T("Loi a posteriori"), item(latex=rf"\text{{Beta}}(\alpha + k,\ \beta + n - k) = \text{{Beta}}({a1:g},\ {b1:g})", text=f"Beta({a1:g}, {b1:g})"), primary=True)
    out = [item(latex=rf"E[p \mid \text{{{T('données')}}}] = \frac{{{a1:g}}}{{{a1 + b1:g}}} \approx {_f(mean)}", text=f"E[p | {T('données')}] = {a1:g}/{a1 + b1:g} ≈ {_f(mean)}",
                caption=T("moyenne a posteriori"))]
    if a1 > 1 and b1 > 1:
        mode = (a1 - 1) / (a1 + b1 - 2)
        out.append(item(latex=rf"\text{{mode}} = \frac{{{a1 - 1:g}}}{{{a1 + b1 - 2:g}}} \approx {_f(mode)}", text=f"mode = {a1 - 1:g}/{a1 + b1 - 2:g} ≈ {_f(mode)}",
                        caption=T("maximum a posteriori")))
    out.append(item(latex=rf"[{_f(lo, 4)},\ {_f(hi, 4)}]", text=f"[{_f(lo, 4)}, {_f(hi, 4)}]", caption=T("intervalle de crédibilité à 95 % (quantiles 2,5 % et 97,5 %)")))
    res.add(T("Résumés"), out)
    res.add(T("A priori"), item(latex=rf"E[p] = \frac{{{a0:g}}}{{{a0 + b0:g}}} \approx {_f(a0 / (a0 + b0))},\quad \hat p = \frac{{{k}}}{{{n}}} \approx {_f(k / n) if n else '—'}",
                                text=f"E[p] ≈ {_f(a0 / (a0 + b0))}, p̂ = {k}/{n}", caption=T("moyenne a priori et fréquence observée")))
    res.add(T("Méthode"), note(T("La loi Beta est conjuguée de la loi binomiale : a posteriori ∝ p^(α−1)(1 − p)^(β−1) × p^k (1 − p)^(n−k).")))
    import sympy as sp
    p = sp.Symbol("p")
    prior = p ** (sp.nsimplify(a0) - 1) * (1 - p) ** (sp.nsimplify(b0) - 1) / sp.beta(sp.nsimplify(a0), sp.nsimplify(b0))
    post = p ** (sp.nsimplify(a1) - 1) * (1 - p) ** (sp.nsimplify(b1) - 1) / sp.beta(sp.nsimplify(a1), sp.nsimplify(b1))
    from .. import plotting
    res.pod(T("Densités"), lambda: plotting.line_plot(p, [(rf"\text{{{T('a priori')}}}", prior), (rf"\text{{{T('a posteriori')}}}", post)], xrange=(0, 1)), budget=4)
    return True


def _chi2_variance(res, s2, n, v0):
    from scipy import stats as sst
    if s2 <= 0 or v0 <= 0 or n < 2:
        raise ParseError(T("Il faut s² > 0, σ₀² > 0 et n ≥ 2."))
    chi = (n - 1) * s2 / v0
    df = n - 1
    p = float(2 * min(sst.chi2.cdf(chi, df), sst.chi2.sf(chi, df)))
    lo, hi = sst.chi2.ppf(0.025, df), sst.chi2.ppf(0.975, df)
    res.interpretation(rf"H_0 : \sigma^2 = {v0:g},\quad s^2 = {s2:g},\ n = {n}", f"H0{colon()}σ² = {v0:g}, s² = {s2:g}, n = {n}")
    res.add(T("Statistique du khi deux"), [item(latex=rf"\chi^2 = \frac{{(n - 1) s^2}}{{\sigma_0^2}} = \frac{{{df} \times {s2:g}}}{{{v0:g}}} \approx {_f(chi)}", text=f"χ² = (n − 1) s²/σ0² ≈ {_f(chi)}"),
                                           item(latex=rf"\text{{{T('ddl')}}} = {df},\quad p \approx {_f(p, 4)}", text=f"{T('ddl')} = {df}, p ≈ {_f(p, 4)}", caption=T("bilatéral"))],
            primary=True)
    res.add(T("Valeurs critiques"), item(latex=rf"[{_f(lo, 4)},\ {_f(hi, 4)}]", text=f"[{_f(lo, 4)}, {_f(hi, 4)}]", caption=T("on ne rejette pas H₀ si χ² est dans cet intervalle (5 %)")))
    res.add(T("Intervalle de confiance de σ²"), item(latex=rf"\left[\frac{{(n - 1) s^2}}{{\chi^2_{{0{{,}}975}}}},\ \frac{{(n - 1) s^2}}{{\chi^2_{{0{{,}}025}}}}\right] = [{_f(df * s2 / hi, 4)},\ {_f(df * s2 / lo, 4)}]" if _fr_ui() else
                                                     rf"\left[\frac{{(n - 1) s^2}}{{\chi^2_{{0.975}}}},\ \frac{{(n - 1) s^2}}{{\chi^2_{{0.025}}}}\right] = [{_f(df * s2 / hi, 4)},\ {_f(df * s2 / lo, 4)}]",
                                                     text=f"[{_f(df * s2 / hi, 4)}, {_f(df * s2 / lo, 4)}]", caption=T("niveau 95 %")))
    _decision(res, p)
    res.add(T("Remarque"), note(T("Ce test suppose une population normale ; il y est très sensible.")))
    return True


def _cv(res, xs):
    n = len(xs)
    mean = sum(xs) / n
    if mean == 0:
        raise ParseError(T("La moyenne est nulle : le coefficient de variation n'est pas défini."))
    sp_ = math.sqrt(sum((x - mean) ** 2 for x in xs) / n)
    ss = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else float("nan")
    res.interpretation(rf"\text{{{T('coefficient de variation')}}},\ x = ({_list_tex(xs)})", f"{T('coefficient de variation')}, x = ({_list_tex(xs)})")
    rows = [(sp_, "σ", r"\sigma", T("écart type de la population (division par n)"))]
    if n > 1:
        rows.append((ss, "s", "s", T("écart type de l'échantillon (division par n − 1)")))
    res.add(T("Coefficient de variation"), [item(latex=rf"CV = \frac{{{sl}}}{{\bar x}} = \frac{{{_f(v)}}}{{{_f(mean)}}} \approx {_f(v / mean, 4)} = {v / mean * 100:.4g}\ \%",
                                                 text=f"CV = {st}/x̄ ≈ {_f(v / mean, 4)} = {v / mean * 100:.4g} %", caption=cap) for v, st, sl, cap in rows],
            primary=True)
    res.add(T("Définition"), note(T("Le coefficient de variation est l'écart type rapporté à la moyenne : une dispersion relative, sans unité, "
                                    "qui permet de comparer des séries d'ordres de grandeur différents.")))
    return True


def handle_inference_more(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # Wilcoxon signed-rank test
    m = (re.match(r"^(?:le\s+)?test\s+(?:de\s+wilcoxon\s+(?:des\s+rangs\s+sign[eé]s|appari[eé])|des\s+rangs\s+sign[eé]s(?:\s+de\s+wilcoxon)?|de\s+wilcoxon)\s*(?:de\s+|sur\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:wilcoxon\s+signed[- ]ranks?(?:\s+test)?|signed[- ]ranks?\s+test|wilcoxon\s+test)\s*(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m and not re.search(r"rank[- ]sum|somme\s+des\s+rangs", low):
        body = m.group(1)
        mb = re.match(r"^(?:avant|before)\s*:?\s*(.+?)\s*,?\s+(?:apr[eè]s|after)\s*:?\s*(.+)$", body)
        if mb:
            return _wilcoxon(res, _nums(mb.group(1)), _nums(mb.group(2)))
        if re.search(r";|\s(?:et|and|vs\.?|versus|contre)\s", body):
            a, b = _groups(body, 2)
            return _wilcoxon(res, a, b)
        mu = re.search(r"\s*,?\s*(?:contre|against|vs\.?|avec|with)?\s*(?:m[eé]diane|median|μ|mu|m)\s*_?0?\s*=\s*(-?[\d.]+)\s*$", body)
        xs = _nums(body[:mu.start()] if mu else body)
        m0 = float(mu.group(1)) if mu else 0.0
        return _wilcoxon(res, [x - m0 for x in xs], None)
    # Kruskal-Wallis
    m = (re.match(r"^(?:le\s+)?test\s+de\s+kruskal[- ]wallis\s*(?:de\s+|sur\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?kruskal[- ]wallis(?:\s+(?:h\s+)?test)?\s*(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        groups = [_nums(g) for g in re.split(r"\s*;\s*|\s*\|\s*|\s+(?:et|and)\s+", m.group(1)) if g.strip()]
        if len(groups) < 2 or any(len(g) < 1 for g in groups) or sum(len(g) for g in groups) < 3:
            raise ParseError(T("Donnez au moins deux groupes séparés par « ; », par ex. « ANOVA 1, 2, 3 ; 4, 5, 6 »."))
        return _kruskal(res, groups)
    # Fisher's exact test
    m = (re.match(r"^(?:le\s+)?test\s+(?:exact\s+de\s+fisher|de\s+fisher\s+exact)\s*(?:de\s+|sur\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?fisher(?:'s)?\s+exact(?:\s+test)?\s*(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        v = [int(x) for x in re.findall(r"\d+", m.group(1))]
        if len(v) != 4 or re.search(r"\d\.\d", m.group(1)):
            raise ParseError(T("Donnez un tableau 2 × 2 d'effectifs, par ex. « [[3, 1], [1, 3]] »."))
        return _fisher_exact(res, *v)
    # McNemar
    m = (re.match(r"^(?:le\s+)?test\s+de\s+mc\s?nemar\s*(?:de\s+|sur\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?mc\s?nemar(?:'s)?(?:\s+test)?\s*(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        body = m.group(1)
        mb, mc = re.search(r"\bb\s*=\s*(\d+)", body), re.search(r"\bc\s*=\s*(\d+)", body)
        if mb and mc:
            return _mcnemar(res, int(mb.group(1)), int(mc.group(1)))
        v = [int(x) for x in re.findall(r"\d+", body)]
        if len(v) == 4:
            return _mcnemar(res, v[1], v[2])
        raise ParseError(T("Donnez les paires discordantes, par ex. « test de McNemar b = 10, c = 3 », ou un tableau 2 × 2."))
    # sign test
    m = (re.match(r"^(?:le\s+)?test\s+(?:du|des)\s+signes?\s*(?:de\s+|sur\s+|pour\s+|:\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?sign\s+test\s*(?:of\s+|on\s+|for\s+|:\s*)?(.+)$", low))
    if m:
        body = m.group(1)
        mp = re.search(r"(\d+)\s*(?:plus|\+|positi\w*)", body)
        mm = re.search(r"(\d+)\s*(?:moins|minus|−|-(?!\d)|n[eé]gati\w*)", body)
        if mp and mm:
            return _sign_test(res, int(mp.group(1)), int(mm.group(1)))
        mb = re.match(r"^(?:avant|before)\s*:?\s*(.+?)\s*,?\s+(?:apr[eè]s|after)\s*:?\s*(.+)$", body)
        if mb:
            a, b = _nums(mb.group(1)), _nums(mb.group(2))
            if len(a) != len(b):
                raise ParseError(T("Les deux séries appariées doivent avoir la même longueur."))
            d = [y - x for x, y in zip(a, b)]
            return _sign_test(res, sum(1 for v in d if v > 0), sum(1 for v in d if v < 0))
        raise ParseError(T("Donnez le nombre de signes, par ex. « test du signe 7 plus et 2 moins »."))
    # power of a z test
    m = (re.match(r"^(?:la\s+)?puissance\s+(?:d'un|du)\s+test\s+(?:z|de\s+student|t|sur\s+une\s+moyenne)?\s*(.*)$", low)
         or re.match(r"^(?:the\s+)?(?:statistical\s+)?power\s+of\s+(?:a|the)\s+(?:one[- ]sample\s+)?(?:z|t)[- ]?test\s*(.*)$", low))
    if m:
        body = m.group(1)
        mn = re.search(r"\bn\s*=\s*(\d+)", body)
        md = re.search(r"(?:effet|effect(?:\s+size)?|taille\s+d'effet|\bd)\s*(?:=|de|of)?\s*(-?[\d.]+)", body)
        mu0, mu1 = re.search(r"(?:μ|mu)\s*_?0\s*=\s*(-?[\d.]+)", body), re.search(r"(?:μ|mu)\s*_?1\s*=\s*(-?[\d.]+)", body)
        sg = re.search(r"(?:σ|sigma|[eé]cart[- ]type|sd)\s*(?:=|de|of)?\s*([\d.]+)", body)
        ma = re.search(r"(?:α|alpha|seuil|niveau|level)\s*(?:=|de|of)?\s*([\d.]+)\s*(%)?", body)
        if not mn or not (md or (mu0 and mu1 and sg)):
            raise ParseError(T("Donnez n et la taille d'effet, par ex. « puissance d'un test z n = 25, effet 0.5, α = 5 % »."))
        d = float(md.group(1)) if md else (float(mu1.group(1)) - float(mu0.group(1))) / float(sg.group(1))
        alpha = (float(ma.group(1)) / (100 if ma.group(2) or float(ma.group(1)) >= 1 else 1)) if ma else 0.05
        if not 0 < alpha < 1:
            raise ParseError(T("Il faut 0 < α < 1."))
        return _z_power(res, d, int(mn.group(1)), alpha, bool(re.search(r"unilat[eé]ral|one[- ]sided|one[- ]tailed", body)))
    # maximum likelihood / method of moments
    if re.search(r"maximum\s+de\s+vraisemblance|vraisemblance\s+maximale|maximum\s+likelihood|\bmle\b|\bemv\b", low):
        law = _law_of(low)
        if not law:
            raise ParseError(T("Précisez la loi : exponentielle, Poisson, normale, Bernoulli, géométrique ou uniforme."))
        return _mle(res, law, _sample_after_law(t))
    if re.search(r"m[eé]thode\s+des\s+moments|method\s+of\s+moments|moments?\s+estimat", low):
        law = _law_of(low)
        if not law:
            raise ParseError(T("Précisez la loi : exponentielle, Poisson, normale, Bernoulli, géométrique ou uniforme."))
        return _moments(res, law, _sample_after_law(re.sub(r"\[[^\]]*\]", " ", t)))
    # Beta posterior
    m = re.search(r"(?:beta|b[eê]ta)\s*\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", low)
    if m and re.search(r"posteriori|posterior|a\s+priori|prior|bay[eé]s", low):
        mk = (re.search(r"(\d+)\s+(?:succ[eè]s|successes|heads|faces?|piles?)\s+(?:sur|en|out\s+of|in|parmi|pour)\s+(\d+)", low)
              or re.search(r"(\d+)\s*/\s*(\d+)", low[m.end():]))
        if not mk:
            raise ParseError(T("Donnez les données, par ex. « loi a posteriori Beta(1, 1) après 7 succès sur 10 »."))
        return _beta_posterior(res, float(m.group(1)), float(m.group(2)), int(mk.group(1)), int(mk.group(2)))
    # chi-square test for a variance
    m = (re.match(r"^(?:le\s+)?test\s+(?:du\s+)?(?:khi|chi)[- ]?(?:deux|2|²|carr[eé])\s+(?:sur|d'|de|pour)\s+(?:une\s+|la\s+)?variance\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:chi[- ]?squared?|χ²|χ2)\s+test\s+(?:for|of|on)\s+(?:a\s+|the\s+|one\s+)?variance\s*(.+)$", low))
    if m:
        body = m.group(1)
        ms2 = re.search(r"\bs\s*(?:\^\s*2|²)\s*=\s*([\d.]+)", body) or re.search(r"variance\s+(?:observ[eé]e|empirique|sample)\s*(?:=|de|of)?\s*([\d.]+)", body)
        ms = re.search(r"\bs\s*=\s*([\d.]+)", body)
        mn = re.search(r"\bn\s*=\s*(\d+)", body)
        mv0 = re.search(r"(?:σ|sigma)\s*_?0\s*(?:\^\s*2|²)\s*=\s*([\d.]+)", body)
        msd0 = re.search(r"(?:σ|sigma)\s*_?0\s*=\s*([\d.]+)", body)
        if not ((ms2 or ms) and mn and (mv0 or msd0)):
            raise ParseError(T("Donnez s², n et σ₀², par ex. « test du khi deux sur une variance s² = 4, n = 20, σ0² = 3 »."))
        s2 = float(ms2.group(1)) if ms2 else float(ms.group(1)) ** 2
        v0 = float(mv0.group(1)) if mv0 else float(msd0.group(1)) ** 2
        return _chi2_variance(res, s2, int(mn.group(1)), v0)
    # coefficient of variation
    m = (re.match(r"^(?:le\s+)?coefficient\s+de\s+variation\s+(?:de\s+|des\s+|d'|pour\s+|:\s*)?(?:la\s+s[eé]rie\s+)?([-\d.,;\s]+)$", low)
         or re.match(r"^(?:the\s+)?coefficient\s+of\s+variation\s+(?:of\s+|for\s+|:\s*)?([-\d.,;\s]+)$", low))
    if m:
        xs = _nums(m.group(1).replace(";", ","))
        if len(xs) < 2:
            raise ParseError(T("Donnez au moins deux valeurs."))
        return _cv(res, xs)
    return False
