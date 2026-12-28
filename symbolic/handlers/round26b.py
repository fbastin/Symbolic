"""Round 26 (part B): phrasings of probability, games, statistics, voting and finance questions.

Some queries are rewritten into a phrasing another handler already answers (« loi de Bernoulli de paramètre 0.3 » →
« X ~ B(1, 0.3) »); the others are answered here: Russian roulette, coin tosses, dice with n faces, chessboard squares,
longest increasing subsequence, logit, odds ratio of a 2×2 table, type A uncertainty, sums and products of values
« a ± b », absolute majority, Condorcet's jury theorem, majority vote probabilities, equivalent annual rate, weight
loss per week and the Adams-Bashforth method."""

from __future__ import annotations

import math
import re
from fractions import Fraction

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note

_NUM = r"(\d+(?:[.,]\d+)?)"
_SNUM = r"(-?\d+(?:[.,]\d+)?)"


def _num(s):
    return sp.nsimplify(s.replace(",", "."))


def _g(x, d=6):
    """A float with ``d`` significant digits, without an exponent for ordinary sizes."""
    x = float(x)
    if x == 0:
        return "0"
    if 1e-4 <= abs(x) < 1e12:
        return f"{x:.{d}g}"
    m, e = f"{x:.{d - 1}e}".split("e")
    return f"{m.rstrip('0').rstrip('.')}×10^{int(e)}"


def _pct(x, d=4):
    return f"{float(x) * 100:.{d}g} %"


def _frac(p):
    """« 1/6 ≈ 0.166667 » for a rational, « 0.25 » when exact."""
    p = sp.nsimplify(p)
    if p.is_Integer:
        return str(p)
    approx = _g(p)
    return f"{p} ≈ {approx}" if sp.Rational(approx) != p else f"{p} = {approx}"


def _ftex(p):
    p = sp.nsimplify(p)
    if p.is_Integer:
        return str(p)
    approx = _g(p)
    return rf"\frac{{{p.p}}}{{{p.q}}} " + (r"\approx " if sp.Rational(approx) != p else "= ") + approx


def _dispatch(q2, res):
    """Answer ``q2`` with the other handlers, in their usual order."""
    from .common import HANDLERS
    for h in HANDLERS:
        if h is handle_round26b:
            continue
        if h(q2, res):
            return True
    return False


# ================================================================== rewrites into phrasings already understood

def _rewrite(t, low):
    """(new query, extra note or None) or None."""
    m = (re.fullmatch(r"(?:la\s+)?loi\s+de\s+bernoulli\s+(?:de\s+param[eè]tre\s+|p\s*=\s*)" + _NUM, low)
         or re.fullmatch(r"(?:the\s+)?bernoulli\s+distribution\s+(?:with\s+)?(?:parameter\s+|p\s*=\s*)" + _NUM, low))
    if m:
        return f"X ~ B(1, {m.group(1).replace(',', '.')})", T("Une loi de Bernoulli de paramètre p est la loi binomiale B(1, p) : "
                                                               "X = 1 (succès) avec la probabilité p, X = 0 sinon.")
    m = re.fullmatch(r"(?:poker\s+)?(full\s+house|flush|straight|royal\s+flush|straight\s+flush|four\s+of\s+a\s+kind|three\s+of\s+a\s+kind|"
                     r"two\s+pairs?|one\s+pair|a\s+pair)(?:\s+in\s+poker)?\s+(?:probability|odds|chances?)", low)
    if m and ("poker" in low or m.group(1) == "full house"):
        return f"probability of a {re.sub(r'^a ', '', m.group(1))} in poker", None
    m = (re.fullmatch(r"(?:le\s+)?nombre\s+de\s+mains\s+(?:possibles\s+)?de\s+(\d+)\s+cartes(?:\s+(?:dans|parmi)\s+(?:un\s+jeu\s+de\s+)?(\d+)(?:\s+cartes)?)?", low)
         or re.fullmatch(r"(?:the\s+)?number\s+of\s+(?:possible\s+)?(\d+)[- ]card\s+hands(?:\s+from\s+(?:a\s+)?(\d+)(?:[- ]card\s+deck)?)?", low))
    if m:
        k, n = m.group(1), m.group(2) or "52"
        return f"combinaisons de {k} parmi {n}", T("Une main est un choix de %(k)s cartes parmi %(n)s, sans tenir compte de l'ordre.", k=k, n=n)
    m = re.fullmatch(r"(?:la\s+)?(?:r[eé]partition|r[eé]partir|partage|partager)\s+(?:de\s+)?(\d+(?:[.,]\d+)?)\s*(€|euros?|\$|dollars?)?\s+"
                     r"(?:entre\s+\d+\s+(?:personnes|associ[eé]s|enfants|h[eé]ritiers)\s+)?proportionnellement\s+(?:[aà]|aux\s+nombres)\s+(.+)", low)
    m = m or re.fullmatch(r"(?:split|share|divide)\s+(\d+(?:\.\d+)?)\s*(€|euros?|\$|dollars?)?\s+(?:between\s+\d+\s+people\s+)?"
                          r"(?:in\s+proportion\s+to|proportionally\s+to|in\s+the\s+ratio)\s+(.+)", low)
    if m and not re.match(r"partager\s+\d+(?:[.,]\d+)?\s*(?:€|euros?|\$|dollars?)?\s+proportionnellement", low):     # already understood as written
        parts = re.sub(r"\s+(?:et|and)\s+", ", ", m.group(3))
        cur = {"€": " €", "euro": " €", "euros": " €", "$": " $", "dollar": " $", "dollars": " $"}.get(m.group(2) or "", "")
        return f"partager {m.group(1)}{cur} proportionnellement à {parts}", None
    m = (re.fullmatch(r"(?:le\s+)?temps\s+de\s+doublement\s+(?:d'un\s+capital\s+)?(?:[aà]|au\s+taux\s+de|avec\s+un\s+taux\s+de)\s+" + _NUM + r"\s*%(?:\s+par\s+an)?", low)
         or re.fullmatch(r"(?:le\s+)?doublement\s+d'un\s+capital\s+(?:[aà]|au\s+taux\s+de)\s+" + _NUM + r"\s*%(?:\s+par\s+an)?", low))
    if m:
        return f"règle de 72 à {m.group(1)} %", None
    m = re.fullmatch(r"(?:the\s+)?(?:time\s+to\s+double|doubling\s+time)\s+(?:of\s+(?:an?\s+)?(?:investment|money|capital)\s+)?(?:at|with)\s+"
                     + _NUM + r"\s*%(?:\s+(?:interest|a\s+year|per\s+year|annual(?:\s+interest)?))?", low)
    if m:
        return f"rule of 72 at {m.group(1)}%", None
    m = re.fullmatch(r"(?:la\s+)?(?:valeur\s+(?:finale|acquise)\s+(?:d'un\s+|du\s+)?)?(?:capital\s+(?:de\s+)?)?(\d+(?:[  ]\d{3})*(?:[.,]\d+)?)\s*(?:€|euros?)\s+"
                     r"(?:plac[eé]s?\s+)?(?:[aà]|au\s+taux\s+de)\s+" + _NUM + r"\s*%\s+(?:pendant|sur|durant)\s+(\d+)\s+ans", low)
    if m and not re.search(r"plac[eé]", low):
        amount = re.sub(r"[  ]", "", m.group(1))
        return f"{amount} € placés à {m.group(2)} % pendant {m.group(3)} ans", None
    m = re.fullmatch(r"savings?\s+(?:of\s+)?(\d+(?:\.\d+)?)\s+(?:per|a|each|every)\s+month\s+for\s+(\d+)\s+years\s+at\s+" + _NUM + r"\s*%", low)
    if m:
        return f"future value of {m.group(1)} a month for {m.group(2)} years at {m.group(3)}%", None
    m = re.fullmatch(r"(?:le\s+)?prix\s+ttc\s+(?:de|d'un\s+article\s+de|pour)\s+(\d+(?:[.,]\d+)?)\s*(?:€|euros?)(?:\s+ht)?\s+(?:avec\s+(?:une\s+)?tva\s+(?:de\s+)?|[aà]\s+|tva\s+)"
                     + _NUM + r"\s*%", low)
    if m:
        return f"{m.group(1)} € HT en TTC à {m.group(2)} %", None
    m = re.fullmatch(r"(.+?\bpar\s+(?:mois|semaine|jour|an)\b.*?)\s+en\s+par\s+(an|ann[eé]e|mois|semaine|jour)", low)
    if m:
        return f"{m.group(1)} en {dict(an='annuel', année='annuel', annee='annuel', mois='mensuel', semaine='hebdomadaire', jour='quotidien')[m.group(2)]}", None
    m = re.fullmatch(r"(?:shannon\s+entropie|entropie\s+shannon|entropie\s+de\s+shannon)\s+(?:de\s+|des\s+probabilit[eé]s\s+)?((?:\d+(?:\.\d+)?|\d+/\d+)(?:\s*[ ,;]\s*(?:\d+(?:\.\d+)?|\d+/\d+))+)", low)
    m = m or re.fullmatch(r"(?:shannon\s+entropy|entropy)\s+(?:of\s+)?((?:\d+(?:\.\d+)?|\d+/\d+)(?:\s+(?:\d+(?:\.\d+)?|\d+/\d+))+)", low)
    if m and not re.fullmatch(r"(?:entropie\s+de\s+shannon\s+de|shannon\s+entropy\s+of)\s+[\d./]+(?:\s*,\s*[\d./]+)+", low):
        vals = re.split(r"\s*[ ,;]\s*", m.group(1).strip())
        return (pick("entropie de Shannon de ", "shannon entropy of ") + ", ".join(vals)), None
    m = re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:scoring|getting|making|throwing)\s+(?:a\s+(?:total\s+of\s+)?)?(\d+)(?:\s+points?)?\s+(with|using|on)\s+(two|three|2|3)\s+dice", low)
    if m:
        return f"probability of rolling {m.group(1)} with {m.group(3)} dice", None
    return None


# ================================================================== games

def _roulette(low, res):
    if not re.search(r"roulette\s+russe|russian\s+roulette", low):
        return False
    mb = re.search(r"(\d+)\s+(?:balles?|bullets?|cartouches?)", low)
    mc = re.search(r"(\d+)\s+(?:chambres?|chambers?|coups|alv[eé]oles?|emplacements?)", low)
    b, c = int(mb.group(1)) if mb else 1, int(mc.group(1)) if mc else 6
    if not 1 <= b < c <= 100:
        raise ParseError(T("Il faut au moins une balle et moins de balles que de chambres."))
    p = sp.Rational(b, c)
    res.interpretation(T(r"\text{roulette russe : %(b)s balle(s), %(c)s chambres}", b=b, c=c), T("roulette russe : %(b)s balle(s), %(c)s chambres", b=b, c=c))
    res.add(T("Probabilité"), [item(latex=rf"P(\text{{{T('coup fatal')}}}) = {_ftex(p)}", text=f"{T('coup fatal')}{colon()}{_frac(p)}"),
                               item(latex=rf"P(\text{{{T('survie')}}}) = {_ftex(1 - p)}", text=f"{T('survie')}{colon()}{_frac(1 - p)}")], primary=True)
    lines = [note(T("En faisant tourner le barillet avant chaque tir, la survie après n tirs vaut (1 − p)ⁿ : %(v)s après %(c)s tirs.",
                    v=_frac((1 - p) ** c), c=c))]
    if b == 1:
        lines.append(note(T("Sans faire tourner le barillet entre les tirs, chaque tir (1er, 2e, …, %(c)se) a la même probabilité 1/%(c)s d'être le coup fatal.", c=c)))
    res.add(T("Plusieurs tirs"), lines)
    return True


def _coins(low, res):
    m = (re.fullmatch(r"(?:jouer\s+[aà]\s+)?(?:jeu\s+de\s+)?pile\s+ou\s+face\s+(\d+)\s+fois", low)
         or re.fullmatch(r"(?:lancer|lancers?\s+de|jeter)\s+(?:une\s+pi[eè]ce\s+(\d+)\s+fois|(\d+)\s+pi[eè]ces)", low)
         or re.fullmatch(r"(?:flip|toss)\s+(?:a\s+coin\s+(\d+)\s+times|(\d+)\s+coins)", low)
         or re.fullmatch(r"(?:heads\s+or\s+tails|coin\s+(?:flips?|tosses?))\s+(\d+)\s+times", low))
    if not m:
        return False
    n = int(next(g for g in m.groups() if g))
    if not 1 <= n <= 1000:
        raise ParseError(T("Entre 1 et 1000 lancers."))
    total = 2 ** n
    k = n // 2
    res.interpretation(T(r"%(n)s\ \text{lancers d'une pièce équilibrée}", n=n), T("%(n)s lancers d'une pièce équilibrée", n=n))
    res.add(T("Nombre de piles"), [item(latex=rf"X \sim \mathcal{{B}}({n},\ 1/2),\quad E(X) = {sp.Rational(n, 2)},\quad \sigma = {_g(math.sqrt(n) / 2)}",
                                        text=f"X ~ B({n}, 1/2), E(X) = {sp.Rational(n, 2)}, σ ≈ {_g(math.sqrt(n) / 2)}")], primary=True)
    pk = sp.Rational(math.comb(n, k), total)
    lines = [item(latex=rf"2^{{{n}}} = {total}" if n <= 64 else rf"2^{{{n}}}", text=f"2^{n} = {total}" if n <= 64 else f"2^{n}",
                  caption=T("suites de piles et faces possibles, toutes équiprobables")),
             item(latex=rf"P(X = {k}) = \binom{{{n}}}{{{k}}} / 2^{{{n}}} " + (rf"= {_ftex(pk)}" if n <= 64 else rf"\approx {_g(pk)}"),
                  text=f"P(X = {k}) = C({n}, {k}) / 2^{n} " + (f"= {_frac(pk)}" if n <= 64 else f"≈ {_g(pk)}"), caption=T("nombre de piles le plus probable")),
             item(latex=rf"P(X = {n}) = 1/2^{{{n}}} \approx {_g(sp.Rational(1, total))}", text=f"P(X = {n}) = 1/2^{n} ≈ {_g(sp.Rational(1, total))}",
                  caption=T("que des piles"))]
    res.add(T("Probabilités"), lines)
    if n <= 30:
        rows = [(j, sp.Rational(math.comb(n, j), total)) for j in range(n + 1)]
        res.add(T("Loi du nombre de piles"), item(latex=r"\begin{array}{r|l}k & P(X = k) \\ \hline " + r" \\ ".join(f"{j} & {_g(p)}" for j, p in rows) + r"\end{array}",
                                                  text=pick(" ; ", "; ").join(f"P({j}) ≈ {_g(p)}" for j, p in rows)))
    return True


def _die(low, res):
    m = (re.fullmatch(r"(?:(?:le\s+)?lancer\s+(?:d'un|un)\s+|un\s+|le\s+)?d[ée]\s+(?:[aà]\s+)?(\d+)\s+faces", low)
         or re.fullmatch(r"(?:roll(?:ing)?\s+)?(?:an?\s+|one\s+)?(\d+)[- ]sided\s+(?:die|dice)", low)
         or re.fullmatch(r"(?:roll(?:ing)?\s+)?(?:an?\s+|one\s+)?d(\d+)", low))
    if not m:
        return False
    n = int(m.group(1))
    if not 2 <= n <= 1000:
        raise ParseError(T("Un dé a de 2 à 1000 faces."))
    E, V = sp.Rational(n + 1, 2), sp.Rational(n * n - 1, 12)
    res.interpretation(T(r"\text{dé équilibré à %(n)s faces}", n=n), T("dé équilibré à %(n)s faces", n=n))
    res.add(T("Loi"), [item(latex=rf"X \in \{{1, \ldots, {n}\}},\quad P(X = k) = \frac{{1}}{{{n}}} \approx {_g(1 / n)}",
                            text=f"X ∈ {{1, …, {n}}}, P(X = k) = 1/{n} ≈ {_g(1 / n)}")], primary=True)
    res.add(T("Espérance et variance"), [item(latex=rf"E(X) = \frac{{{n} + 1}}{{2}} = {tex_r(E)}", text=f"E(X) = ({n} + 1)/2 = {E}"),
                                         item(latex=rf"V(X) = \frac{{{n}^2 - 1}}{{12}} = {tex_r(V)},\quad \sigma \approx {_g(math.sqrt(V))}",
                                              text=f"V(X) = ({n}² − 1)/12 = {V}, σ ≈ {_g(math.sqrt(V))}")])
    return True


def tex_r(r):
    r = sp.nsimplify(r)
    return str(r) if r.is_Integer else rf"\frac{{{r.p}}}{{{r.q}}}"


def _chessboard(low, res):
    if not re.search(r"[ée]chiquier|chess\s*board", low):
        return False
    m = re.search(r"(\d+)\s*[x×]\s*(\d+)", low)
    n = int(m.group(1)) if m else 8
    if m and m.group(1) != m.group(2) or not 1 <= n <= 1000:
        raise ParseError(T("Donnez un échiquier carré, par ex. « nombre de carrés sur un échiquier 8x8 »."))
    if not re.search(r"cases|carr[ée]s|squares|rectangles?", low) or re.search(r"dames|reines|queens|grains?|riz|rice|wheat|bl[ée]", low):
        return False
    cells, squares, rects = n * n, sum(k * k for k in range(1, n + 1)), math.comb(n + 1, 2) ** 2
    want = "rect" if re.search(r"rectangles?", low) else "sq" if re.search(r"carr[ée]s|(?:how\s+many|number\s+of|total)\s+squares", low) else "cells"
    res.interpretation(T(r"\text{échiquier}\ %(n)s \times %(n)s", n=n), T("échiquier %(n)s × %(n)s", n=n))
    c_item = item(latex=rf"{n} \times {n} = {cells}", text=f"{n} × {n} = {cells}", caption=T("cases"))
    s_item = item(latex=r"\sum_{k=1}^{" + str(n) + r"} k^2 = " + (r"1 + 4 + 9 + \cdots + 64 = " if n == 8 else "") + str(squares), text=f"1² + 2² + … + {n}² = {squares}",
                  caption=T("carrés de toutes tailles : (%(n)s − k + 1)² carrés de côté k", n=n))
    r_item = item(latex=rf"\binom{{{n + 1}}}{{2}}^2 = {rects}", text=f"C({n + 1}, 2)² = {rects}",
                  caption=T("rectangles : deux lignes verticales et deux horizontales parmi %(m)s", m=n + 1))
    order = {"cells": [c_item, s_item, r_item], "sq": [s_item, c_item, r_item], "rect": [r_item, c_item, s_item]}[want]
    res.add({"cells": T("Cases"), "sq": T("Carrés"), "rect": T("Rectangles")}[want], order[0], primary=True)
    res.add(T("Autres décomptes"), order[1:])
    return True


# ================================================================== sequences and data

def _numbers(s):
    vals = [v for v in re.split(r"[\s,;]+", s.strip()) if v]
    if not vals or not all(re.fullmatch(r"-?\d+(?:\.\d+)?", v) for v in vals):
        return None
    return [sp.nsimplify(v) for v in vals]


def _lis(low, res):
    m = (re.fullmatch(r"(?:la\s+)?plus\s+longue\s+sous[- ]suite\s+(strictement\s+)?croissante\s+(?:de\s+|d'|:\s*)?(.+)", low)
         or re.fullmatch(r"(?:the\s+)?longest\s+(strictly\s+)?increasing\s+subsequence\s+(?:of\s+|in\s+|for\s+|:\s*)?(.+)", low)
         or re.fullmatch(r"()lis\s+(?:of\s+|de\s+)?(.+)", low))
    if not m:
        return False
    a = _numbers(m.group(2))
    if not a or len(a) > 500:
        raise ParseError(T("Donnez une liste de nombres, par ex. « plus longue sous-suite croissante de 3 1 4 1 5 9 2 6 »."))
    n = len(a)
    length, prev = [1] * n, [-1] * n
    for i in range(n):
        for j in range(i):
            if a[j] < a[i] and length[j] + 1 > length[i]:
                length[i], prev[i] = length[j] + 1, j
    best = max(range(n), key=lambda i: (length[i], -i))
    seq, i = [], best
    while i != -1:
        seq.append(a[i])
        i = prev[i]
    seq.reverse()
    show = ", ".join(str(v) for v in a)
    res.interpretation(rf"\text{{{T('plus longue sous-suite strictement croissante')}}}\ ({show})", f"{T('plus longue sous-suite strictement croissante')} ({show})")
    res.add(T("Longueur"), item(latex=str(len(seq)), text=str(len(seq))), primary=True)
    res.add(T("Une sous-suite optimale"), item(latex=", ".join(str(v) for v in seq), text=", ".join(str(v) for v in seq),
                                               caption=T("termes pris dans l'ordre de la liste, pas forcément consécutifs")))
    res.add(T("Méthode"), note(T("Programmation dynamique : L(i) = 1 + max L(j) pour j < i et a(j) < a(i) ; la longueur est le plus grand L(i). "
                                 "Les sous-suites optimales ne sont en général pas uniques.")))
    return True


def _logit(low, res):
    m = (re.fullmatch(r"(?:le\s+)?(?:logit|log[- ]?odds|log\s+des\s+cotes|logarithme\s+de\s+la\s+cote)\s+(?:de\s+|d'|pour\s+)?(?:p\s*=\s*)?" + _NUM, low)
         or re.fullmatch(r"(?:the\s+)?(?:logit|log[- ]?odds)\s+(?:of\s+|for\s+)?(?:p\s*=\s*)?(?:a\s+probability\s+(?:of\s+)?)?" + _NUM, low))
    if not m:
        return False
    p = _num(m.group(1))
    if not 0 < p < 1:
        raise ParseError(T("La probabilité doit être strictement entre 0 et 1."))
    odds = p / (1 - p)
    v = math.log(float(odds))
    res.interpretation(rf"\operatorname{{logit}}({_g(p)})", f"logit({_g(p)})")
    res.add(T("Logit"), item(latex=rf"\ln\frac{{p}}{{1 - p}} = \ln {tex_r(odds)} \approx {_g(v)}", text=f"ln(p/(1 − p)) = ln({odds}) ≈ {_g(v)}"), primary=True)
    res.add(T("Cote"), item(latex=rf"\frac{{p}}{{1 - p}} = {_ftex(odds)}", text=f"p/(1 − p) = {_frac(odds)}",
                            caption=T("soit %(a)s contre %(b)s", a=odds.p, b=odds.q) if odds.q < 1000 else None))
    res.add(T("Réciproque"), note(T("p = 1/(1 + e^(−logit)) : la sigmoïde. Logit nul pour p = 1/2, négatif en dessous, positif au-dessus.")))
    return True


def _table2(s):
    m = re.search(r"\[\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]\s*,\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]\s*\]", s)
    return [int(m.group(k)) for k in range(1, 5)] if m else None


def _odds_ratio(low, res):
    if not re.search(r"odds\s+ratio|rapports?\s+(?:des|de)\s+cotes", low):
        return False
    tab = _table2(low)
    if not tab:
        return False
    a, b, c, d = tab
    if 0 in (b, c):
        raise ParseError(T("Une case b ou c nulle : rapport des cotes infini."))
    orr = Fraction(a * d, b * c)
    res.interpretation(rf"\begin{{pmatrix}} {a} & {b} \\ {c} & {d} \end{{pmatrix}}", f"[[{a}, {b}], [{c}, {d}]]")
    res.add(T("Rapport des cotes"), item(latex=rf"OR = \frac{{a d}}{{b c}} = \frac{{{a} \times {d}}}{{{b} \times {c}}} = {_ftex(sp.Rational(orr.numerator, orr.denominator))}",
                                         text=f"OR = a d / (b c) = {a} × {d} / ({b} × {c}) = {_frac(sp.Rational(orr.numerator, orr.denominator))}"), primary=True)
    if 0 not in tab:
        lo = math.log(a * d / (b * c))
        se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
        ci = (math.exp(lo - 1.959964 * se), math.exp(lo + 1.959964 * se))
        res.add(T("Intervalle de confiance à 95 %"), item(latex=rf"\left[{_g(ci[0], 4)} ;\ {_g(ci[1], 4)}\right]", text=f"[{_g(ci[0], 4)} ; {_g(ci[1], 4)}]",
                                                          caption=T("méthode de Woolf : ln OR ± 1,96 √(1/a + 1/b + 1/c + 1/d), erreur type ≈ %(s)s", s=_g(se, 4))))
    try:
        from scipy import stats as sst
        pval = sst.fisher_exact([[a, b], [c, d]])[1]
        res.add(T("Test exact de Fisher"), item(latex=rf"p \approx {_g(pval, 4)}", text=f"p ≈ {_g(pval, 4)}",
                                                caption=T("hypothèse nulle : OR = 1 (pas d'association)")))
    except Exception:          # noqa: BLE001 - optional pod
        pass
    res.add(T("Lecture"), note(T("Lignes : exposés / non exposés ; colonnes : cas / témoins. OR > 1 : la cote de l'événement est plus forte dans la première ligne.")))
    return True


def _type_a(low, res):
    m = (re.fullmatch(r"(?:l')?incertitude[- ](?:type|standard)(?:\s+de\s+type\s+a)?\s+(?:de\s+|des\s+mesures\s+|sur\s+)?(.+)", low)
         or re.fullmatch(r"(?:l')?incertitude\s+de\s+type\s+a\s+(?:de\s+|des\s+mesures\s+|sur\s+)?(.+)", low)
         or re.fullmatch(r"(?:the\s+)?(?:standard|type\s+a)\s+uncertainty\s+(?:of\s+(?:the\s+mean\s+of\s+)?|for\s+)?(.+)", low))
    if not m:
        return False
    xs = _numbers(m.group(1))
    if not xs:
        return False
    n = len(xs)
    if n < 2:
        raise ParseError(T("Il faut au moins deux mesures."))
    mean = sum(xs) / n
    s2 = sum((x - mean) ** 2 for x in xs) / (n - 1)
    s = math.sqrt(s2)
    u = s / math.sqrt(n)
    res.interpretation(rf"u_A,\ n = {n}", f"u_A, n = {n}")
    res.add(T("Incertitude-type (type A)"), item(latex=rf"u = \frac{{s}}{{\sqrt{{n}}}} = \frac{{{_g(s)}}}{{\sqrt{{{n}}}}} \approx {_g(u, 4)}",
                                                  text=f"u = s/√n = {_g(s)}/√{n} ≈ {_g(u, 4)}"), primary=True)
    res.add(T("Calcul"), [item(latex=rf"\bar x = {_g(mean)}", text=f"x̄ = {_g(mean)}", caption=T("moyenne")),
                          item(latex=rf"s = \sqrt{{\frac{{\sum (x_i - \bar x)^2}}{{n - 1}}}} = \sqrt{{{_g(s2)}}} \approx {_g(s)}", text=f"s = √(Σ (xi − x̄)² / (n − 1)) ≈ {_g(s)}",
                               caption=T("écart-type expérimental (n − 1)"))])
    res.add(T("Résultat de mesure"), item(latex=rf"x = {_g(mean, 4)} \pm {_g(u, 2)}", text=f"x = {_g(mean, 4)} ± {_g(u, 2)}",
                                          caption=T("incertitude élargie à 95 %% ≈ 2u = %(U)s", U=_g(2 * u, 2))))
    return True


_PM_TERM = r"\(?\s*(-?\d+(?:\.\d+)?)\s*(?:±|\+/-|\+-)\s*(\d+(?:\.\d+)?)\s*\)?"


def _plus_minus(t, low, res):
    if not re.search(r"\d\s*(?:±|\+/-)\s*\d", t):
        return False
    body = re.sub(r"^(?:(?:la\s+)?propagation\s+(?:des\s+|de\s+l')?incertitudes?|(?:l')?incertitude|(?:the\s+)?(?:propagation\s+of\s+)?uncertainty|"
                  r"(?:the\s+)?error\s+propagation)\s*(?:de\s+|du\s+|sur\s+|pour\s+|of\s+|for\s+|in\s+|:\s*)?", "", low)
    body = re.sub(r"\s+(?:times|fois|multipli[eé]\s+par|multiplied\s+by)\s+", " * ", body)
    body = re.sub(r"\s+(?:divided\s+by|divis[eé]\s+par|over|sur)\s+", " / ", body)
    body = re.sub(r"\s+(?:plus)\s+", " + ", body)
    body = re.sub(r"\s+(?:minus|moins)\s+", " - ", body)
    body = body.replace("×", "*").replace("÷", "/")
    values, k = {}, [0]

    def sub(mm):
        k[0] += 1
        s_ = sp.Symbol(f"x{k[0]}")
        values[s_] = (sp.nsimplify(mm.group(1)), sp.nsimplify(mm.group(2)))
        return f" {s_} "

    expr_s = re.sub(_PM_TERM, sub, body)
    if not values or re.search(r"[a-wyz]", re.sub(r"x\d+", "", expr_s)) or not re.fullmatch(r"[\sx\d.+\-*/()^]+", expr_s):
        return False
    try:
        f = sp.sympify(expr_s.replace("^", "**"))
    except (sp.SympifyError, SyntaxError, TypeError):
        return False
    if not f.free_symbols or not f.free_symbols <= set(values):
        return False
    from .algebra import _uncertainty
    shown = re.sub(r"\s+", " ", body).strip()
    res.interpretation(shown.replace("±", r"\pm").replace("*", r"\times"), shown)
    _uncertainty(res, f, {s_: values[s_] for s_ in f.free_symbols})
    res.add(T("Hypothèse"), note(T("Grandeurs indépendantes : incertitudes combinées en somme quadratique (GUM).")))
    return True


# ================================================================== voting

def _majority(low, res):
    m = (re.fullmatch(r"(?:la\s+)?majorit[eé]\s+(absolue|simple|des\s+deux\s+tiers|des\s+trois\s+cinqui[eè]mes|qualifi[eé]e)?\s*(?:de\s+|sur\s+|pour\s+|dans\s+une\s+assembl[eé]e\s+de\s+)?(\d+)\s*"
                      r"(?:d[eé]put[eé]s|si[eè]ges|voix|votants|[eé]lecteurs|membres|s[eé]nateurs|élus|elus)?", low)
         or re.fullmatch(r"(?:the\s+)?(absolute|simple|two[- ]thirds|three[- ]fifths)?\s*majority\s+(?:of|in|for|out\s+of)\s+(?:an?\s+)?(\d+)(?:[- ](?:seats?|members?|votes?|voters?|deputies|senators|representatives)"
                         r"(?:\s+(?:house|chamber|parliament|assembly|senate))?)?", low))
    if not m:
        return False
    n = int(m.group(2))
    if not 1 <= n <= 10 ** 9:
        raise ParseError(T("Nombre de sièges invalide."))
    kind = (m.group(1) or "absolue").replace("-", " ")
    half = n // 2 + 1
    two3, three5 = -(-2 * n // 3), -(-3 * n // 5)
    res.interpretation(T(r"\text{majorité pour}\ %(n)s\ \text{sièges}", n=n), T("majorité pour %(n)s sièges", n=n))
    if re.search(r"deux\s+tiers|two\s+thirds", kind):
        res.add(T("Majorité des deux tiers"), item(latex=rf"\lceil 2 \times {n} / 3 \rceil = {two3}", text=f"⌈2 × {n} / 3⌉ = {two3}"), primary=True)
    elif re.search(r"trois\s+cinqui|three\s+fifths", kind):
        res.add(T("Majorité des trois cinquièmes"), item(latex=rf"\lceil 3 \times {n} / 5 \rceil = {three5}", text=f"⌈3 × {n} / 5⌉ = {three5}"), primary=True)
    else:
        res.add(T("Majorité absolue"), item(latex=rf"\left\lfloor {n}/2 \right\rfloor + 1 = {half}", text=f"⌊{n}/2⌋ + 1 = {half}",
                                            caption=T("plus de la moitié des sièges")), primary=True)
    res.add(T("Autres seuils"), [item(latex=rf"\tfrac{{1}}{{2}} : {half},\quad \tfrac{{3}}{{5}} : {three5},\quad \tfrac{{2}}{{3}} : {two3}",
                                      text=f"1/2{colon()}{half}, 3/5{colon()}{three5}, 2/3{colon()}{two3}")])
    res.add(T("Remarque"), note(T("Seuils calculés sur l'effectif total ; une majorité des suffrages exprimés se calcule sur les votants présents, sans les abstentions.")))
    return True


def _binom_ge(n, p, k):
    return sum(sp.binomial(n, j) * p ** j * (1 - p) ** (n - j) for j in range(k, n + 1))


def _condorcet(low, res):
    if not re.search(r"jury\s+(?:de\s+)?condorcet|condorcet(?:'s)?\s+jury", low):
        return False
    mp = re.search(r"\bp\s*=\s*" + _NUM, low)
    mn = re.search(r"\bn\s*=\s*(\d+)", low)
    if not mp or not mn:
        raise ParseError(T("Donnez p et n, par ex. « théorème du jury de Condorcet p = 0.6 n = 11 »."))
    p, n = _num(mp.group(1)), int(mn.group(1))
    if not 0 <= p <= 1 or not 1 <= n <= 2001:
        raise ParseError(T("Il faut 0 ≤ p ≤ 1 et 1 ≤ n ≤ 2001."))
    need = n // 2 + 1
    P = _binom_ge(n, p, need)
    res.interpretation(rf"\text{{{T('jury de Condorcet')}}},\ p = {_g(p)},\ n = {n}", f"{T('jury de Condorcet')}, p = {_g(p)}, n = {n}")
    res.add(T("Probabilité que la majorité ait raison"), item(latex=rf"P(X \ge {need}) = \sum_{{k={need}}}^{{{n}}} \binom{{{n}}}{{k}} p^k (1 - p)^{{{n} - k}} \approx {_g(P)}",
                                                             text=f"P(X ≥ {need}) = Σ C({n}, k) p^k (1 − p)^({n} − k) ≈ {_g(P)}",
                                                             caption=T("X ~ B(%(n)s, %(p)s) : nombre de jurés qui ont raison", n=n, p=_g(p))), primary=True)
    sizes = [s for s in (1, 3, 5, 11, 21, 51, 101) if s != n] + [n]
    sizes = sorted(set(sizes))
    res.add(T("Selon la taille du jury"), item(latex=r"\begin{array}{r|l}n & P \\ \hline " + r" \\ ".join(f"{s} & {_g(_binom_ge(s, p, s // 2 + 1))}" for s in sizes) + r"\end{array}",
                                               text=pick(" ; ", "; ").join(f"n = {s}{colon()}{_g(_binom_ge(s, p, s // 2 + 1))}" for s in sizes)))
    verdict = (T("p > 1/2 : la probabilité tend vers 1 quand le jury grandit (théorème de Condorcet, 1785).") if p > sp.Rational(1, 2) else
               T("p < 1/2 : la probabilité tend vers 0 quand le jury grandit.") if p < sp.Rational(1, 2) else T("p = 1/2 : la majorité n'apporte rien."))
    notes = [note(verdict)]
    if n % 2 == 0:
        notes.append(note(T("n pair : une égalité n'est pas comptée comme une majorité.")))
    res.add(T("Théorème"), notes)
    return True


def _vote_prob(low, res):
    m = re.fullmatch(r"(?:vote\s+[aà]\s+la\s+majorit[eé]\s*:?\s*)?(?:la\s+)?probabilit[eé]\s+que\s+(exactement\s+|au\s+moins\s+)?(\d+)\s+(?:[eé]lecteurs|votants|personnes|jur[eé]s)?\s*"
                     r"(?:sur|parmi)\s+(\d+)\s+(?:[eé]lecteurs\s+|votants\s+|personnes\s+)?vote(?:nt)?\s+(?:oui|pour)\s+(?:si|avec|quand)\s+p\s*=\s*" + _NUM, low)
    m = m or re.fullmatch(r"(?:the\s+)?probability\s+that\s+(exactly\s+|at\s+least\s+)?(\d+)\s+(?:voters\s+|people\s+)?(?:out\s+)?of\s+(\d+)\s+(?:voters\s+|people\s+)?vote\s+yes\s+"
                          r"(?:if|when|with)\s+p\s*=\s*" + _NUM, low)
    if not m:
        return False
    k, n, p = int(m.group(2)), int(m.group(3)), _num(m.group(4))
    if not 0 <= k <= n <= 10000 or not 0 <= p <= 1:
        raise ParseError(T("Valeurs incohérentes."))
    at_least = bool(m.group(1)) and m.group(1).strip() in ("au moins", "at least")
    pk = sp.binomial(n, k) * p ** k * (1 - p) ** (n - k)
    pge = _binom_ge(n, p, k)
    pmaj = _binom_ge(n, p, n // 2 + 1)
    res.interpretation(rf"X \sim \mathcal{{B}}({n},\ {_g(p)})", f"X ~ B({n}, {_g(p)})")
    exact = item(latex=rf"P(X = {k}) = \binom{{{n}}}{{{k}}} p^{{{k}}} (1 - p)^{{{n - k}}} " + (rf"= {_ftex(pk)}" if p.is_Rational and n <= 60 else rf"\approx {_g(pk)}"),
                 text=f"P(X = {k}) = C({n}, {k}) p^{k} (1 − p)^{n - k} " + (f"= {_frac(pk)}" if p.is_Rational and n <= 60 else f"≈ {_g(pk)}"),
                 caption=T("exactement %(k)s votes oui", k=k))
    ge = item(latex=rf"P(X \ge {k}) " + (rf"= {_ftex(pge)}" if p.is_Rational and n <= 60 else rf"\approx {_g(pge)}"),
              text=f"P(X ≥ {k}) " + (f"= {_frac(pge)}" if p.is_Rational and n <= 60 else f"≈ {_g(pge)}"), caption=T("au moins %(k)s votes oui", k=k))
    res.add(T("Probabilité"), [ge, exact] if at_least else [exact, ge], primary=True)
    res.add(T("Majorité"), item(latex=rf"P(X \ge {n // 2 + 1}) \approx {_g(pmaj)}", text=f"P(X ≥ {n // 2 + 1}) ≈ {_g(pmaj)}",
                                caption=T("probabilité que le oui l'emporte (majorité absolue)")))
    res.add(T("Modèle"), note(T("Chaque électeur vote oui avec la probabilité p, indépendamment des autres : le nombre de oui suit la loi binomiale B(n, p).")))
    return True


# ================================================================== finance and health

def _equivalent_rate(low, res):
    m = (re.fullmatch(r"(?:le\s+)?taux\s+(?:annuel\s+moyen|moyen\s+annuel|annuel)(?:\s+[eé]quivalent)?\s+(?:[aà]|de|pour|d'une\s+hausse\s+de|d'une\s+baisse\s+de)\s+" + _SNUM + r"\s*%\s+(?:sur|en)\s+" + _NUM + r"\s+ans", low)
         or re.fullmatch(r"(?:the\s+)?(?:average\s+annual|annuali[sz]ed|equivalent\s+annual|compound\s+annual)\s+(?:rate|return|growth(?:\s+rate)?)\s+(?:(?:equivalent\s+)?(?:to|of|for)\s+)?"
                         + _SNUM + r"\s*%\s+(?:over|in)\s+" + _NUM + r"\s+years", low))
    if not m:
        return False
    r, n = _num(m.group(1)) / 100, _num(m.group(2))
    if "baisse" in low and r > 0:
        r = -r
    if r <= -1 or n <= 0:
        raise ParseError(T("Valeurs incohérentes."))
    a = float((1 + r) ** (1 / n)) - 1
    res.interpretation(T(r"%(r)s\,\%%\ \text{en}\ %(n)s\ \text{ans}", r=_g(r * 100), n=_g(n)), T("%(r)s %% en %(n)s ans", r=_g(r * 100), n=_g(n)))
    res.add(T("Taux annuel équivalent"), item(latex=rf"(1 + {_g(r)})^{{1/{_g(n)}}} - 1 \approx {_g(a * 100, 4)}\,\%", text=f"(1 + {_g(r)})^(1/{_g(n)}) − 1 ≈ {_g(a * 100, 4)} %"),
            primary=True)
    res.add(T("Vérification"), item(latex=rf"(1 + {_g(a, 6)})^{{{_g(n)}}} \approx {_g((1 + a) ** float(n), 6)}", text=f"(1 + {_g(a, 6)})^{_g(n)} ≈ {_g((1 + a) ** float(n), 6)}",
                                    caption=T("les taux se composent : ce n'est pas %(r)s / %(n)s = %(s)s %%", r=_g(r * 100), n=_g(n), s=_g(r * 100 / n, 4))))
    return True


def _weight_loss(low, res):
    m = (re.fullmatch(r"(?:une\s+)?(?:perte\s+de|perdre|maigrir\s+de)\s+" + _NUM + r"\s*kg\s+en\s+" + _NUM + r"\s+(mois|semaines?|jours?)", low)
         or re.fullmatch(r"(?:losing|lose|weight\s+loss\s+of|to\s+lose)\s+" + _NUM + r"\s*(?:kg|kilos?)\s+in\s+" + _NUM + r"\s+(months?|weeks?|days?)", low))
    if not m:
        return False
    kg, dur, unit = _num(m.group(1)), _num(m.group(2)), m.group(3)
    days = float(dur) * (30.4375 if unit.startswith(("mois", "month")) else 7 if unit.startswith(("sem", "week")) else 1)
    if kg <= 0 or days <= 0:
        raise ParseError(T("Valeurs incohérentes."))
    per_week = float(kg) / days * 7
    kcal = float(kg) * 7700 / days
    res.interpretation(T(r"\text{perte de %(k)s kg en %(d)s jours}", k=_g(kg), d=_g(days, 4)), T("perte de %(k)s kg en %(d)s jours", k=_g(kg), d=_g(days, 4)))
    res.add(T("Rythme"), [item(latex=rf"{_g(kg)}\ \mathrm{{kg}} / {_g(days / 7, 3)}\ \text{{{T('semaines')}}} \approx {_g(per_week, 3)}\ \mathrm{{kg}}/\text{{{T('semaine')}}}",
                               text=f"{_g(kg)} kg / {_g(days / 7, 3)} {T('semaines')} ≈ {_g(per_week, 3)} kg/{T('semaine')}"),
                          item(latex=rf"\approx {_g(per_week * 30.4375 / 7, 3)}\ \mathrm{{kg}}/\text{{{T('mois')}}}", text=f"≈ {_g(per_week * 30.4375 / 7, 3)} kg/{T('mois')}")],
            primary=True)
    res.add(T("Déficit calorique"), item(latex=rf"\frac{{{_g(kg)} \times 7700}}{{{_g(days, 4)}}} \approx {round(kcal)}\ \mathrm{{kcal}}/\text{{{T('jour')}}}",
                                         text=f"{_g(kg)} × 7700 / {_g(days, 4)} ≈ {round(kcal)} kcal/{T('jour')}", caption=T("1 kg de graisse ≈ 7 700 kcal")))
    res.add(T("Repère"), note(T("Rythme raisonnable : 0,5 à 1 kg par semaine.") if per_week <= 1 else
                              T("Plus de 1 kg par semaine : rythme rapide, à envisager avec un suivi médical.")))
    return True


# ================================================================== Adams-Bashforth

_AB = {2: ([3, -1], 2), 3: ([23, -16, 5], 12), 4: ([55, -59, 37, -9], 24)}


def _adams_bashforth(t, low, res):
    if not re.search(r"adams[- ]bashforth", low):
        return False
    ms = re.search(r"(?:[aà]\s+)?(\d)\s+(?:pas|steps?)\b|(\d)[- ]step|\bordre\s+(\d)|\border\s+(\d)|\bab(\d)\b", low)
    order = int(next(g for g in ms.groups() if g)) if ms else 2
    if order not in _AB:
        raise ParseError(T("Adams-Bashforth à 2, 3 ou 4 pas."))
    me = re.search(r"y'\s*=\s*([^,;]+)", t)
    if not me:
        raise ParseError(T("Donnez l'équation, par ex. « Adams-Bashforth y' = -y, y(0) = 1, h = 0.1 jusqu'à 1 »."))
    from ..parsing import parse_math
    F = parse_math(me.group(1).strip())
    xv = sp.Symbol("t") if sp.Symbol("t") in F.free_symbols and sp.Symbol("x") not in F.free_symbols else sp.Symbol("x")
    y = sp.Symbol("y")
    if not F.free_symbols <= {xv, y}:
        raise ParseError(T("L'équation doit être de la forme y' = f(x, y)."))
    defaults = []
    mi = re.search(r"y\s*\(\s*(-?[\d.]+)\s*\)\s*=\s*(-?[\d.]+)", t)
    x0, y0 = (float(mi.group(1)), float(mi.group(2))) if mi else (0.0, 1.0)
    if not mi:
        defaults.append("y(0) = 1")
    mh = re.search(r"\bh\s*=\s*([\d.]+)", t)
    h = float(mh.group(1)) if mh else 0.1
    if not mh:
        defaults.append("h = 0.1")
    mend = re.search(r"(?:jusqu'?\s*[aà]|to|until|up\s+to)\s+(?:[a-z]\s*=\s*)?(-?[\d.]+)", t, re.I)
    end = float(mend.group(1)) if mend else x0 + 1
    if not mend:
        defaults.append(T("jusqu'à %(e)s", e=_g(end)))
    n = int(round((end - x0) / h))
    if h <= 0 or not order <= n <= 1000:
        raise ParseError(T("Pas invalide (au plus 1000 pas)."))
    f = sp.lambdify((xv, y), F, "math")
    xs, ys = [x0], [y0]
    for _ in range(order - 1):            # starting values: RK4
        xn, yn = xs[-1], ys[-1]
        k1 = f(xn, yn)
        k2 = f(xn + h / 2, yn + h / 2 * k1)
        k3 = f(xn + h / 2, yn + h / 2 * k2)
        k4 = f(xn + h, yn + h * k3)
        ys.append(yn + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4))
        xs.append(xn + h)
    coef, den = _AB[order]
    fs = [f(a, b) for a, b in zip(xs, ys)]
    while len(xs) <= n:
        ys.append(ys[-1] + h / den * sum(c * fs[-1 - i] for i, c in enumerate(coef)))
        xs.append(x0 + len(xs) * h)
        fs.append(f(xs[-1], ys[-1]))
    X = sp.latex(xv)
    res.interpretation(rf"y' = {sp.latex(F)},\quad y({_g(x0)}) = {_g(y0)},\quad h = {_g(h)}", f"y' = {sp.sstr(F)}, y({_g(x0)}) = {_g(y0)}, h = {_g(h)}")
    res.add(T("Valeur approchée"), item(latex=rf"y({_g(xs[-1], 10)}) \approx {_g(ys[-1], 10)}", text=f"y({_g(xs[-1], 10)}) ≈ {_g(ys[-1], 10)}",
                                        caption=T("Adams-Bashforth à %(o)s pas, %(n)s pas de calcul", o=order, n=n)), primary=True)
    terms = {2: r"\tfrac{3}{2} f_n - \tfrac{1}{2} f_{n-1}", 3: r"\tfrac{23}{12} f_n - \tfrac{16}{12} f_{n-1} + \tfrac{5}{12} f_{n-2}",
             4: r"\tfrac{55}{24} f_n - \tfrac{59}{24} f_{n-1} + \tfrac{37}{24} f_{n-2} - \tfrac{9}{24} f_{n-3}"}[order]
    res.add(T("Schéma"), [item(latex=rf"y_{{n+1}} = y_n + h\left({terms}\right),\quad f_k = f({X}_k, y_k)", text=f"y_(n+1) = y_n + h ({sp.sstr(sp.Rational(coef[0], den))} f_n …)"),
                          note(T("Méthode explicite à %(o)s pas : elle réutilise les pentes déjà calculées. Valeurs de départ y₁…y%(k)s par Runge-Kutta 4.",
                                 o=order, k=order - 1) if order > 2 else
                               T("Méthode explicite à 2 pas : elle réutilise la pente du pas précédent. Valeur de départ y₁ par Runge-Kutta 4."))])
    show = list(range(len(xs)))
    show = show if len(show) <= 12 else show[:10] + show[-2:]
    res.add(T("Itérations"), item(latex=r"\begin{array}{r|l|l}n & " + X + r"_n & y_n \\ \hline " + r" \\ ".join(f"{k} & {_g(xs[k], 6)} & {_g(ys[k], 10)}" for k in show) + r"\end{array}",
                                  text=pick(" ; ", "; ").join(f"y{k} ≈ {_g(ys[k], 10)}" for k in show)))
    try:
        yy = sp.Function("y")
        sol = sp.dsolve(sp.Eq(yy(xv).diff(xv), F.subs(y, yy(xv))), yy(xv), ics={yy(sp.nsimplify(x0)): sp.nsimplify(y0)})
        ex = float(sol.rhs.subs(xv, sp.nsimplify(round(xs[-1], 12))))
        res.add(T("Solution exacte"), item(latex=rf"y = {sp.latex(sol.rhs)},\quad y({_g(xs[-1], 10)}) \approx {_g(ex, 10)}",
                                           text=f"y = {sp.sstr(sol.rhs)}, y({_g(xs[-1], 10)}) ≈ {_g(ex, 10)}",
                                           caption=T("erreur ≈ %(e)s ; erreur globale en O(h^%(o)s)", e=_g(abs(ex - ys[-1]), 3), o=order)))
    except Exception:          # noqa: BLE001 - optional pod
        pass
    if defaults:
        res.add(T("Valeurs par défaut"), note(T("Non précisé, pris par défaut : %(d)s.", d=", ".join(defaults))))
    return True


# ================================================================== entry point

def handle_round26b(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    rw = _rewrite(t, low)
    if rw:
        q2, extra = rw
        if _dispatch(q2, res):
            if extra:
                res.add(T("Remarque"), note(extra))
            return True
        return False
    for fn in (_roulette, _coins, _die, _chessboard, _lis, _logit, _odds_ratio, _type_a, _majority, _condorcet, _vote_prob,
               _equivalent_rate, _weight_loss):
        if fn(low, res):
            return True
    return _plus_minus(t, low, res) or _adams_bashforth(t, low, res)
