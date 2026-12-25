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
