"""Games and chance: Monty Hall, the St Petersburg paradox, gambler's ruin, odds and implied probabilities,
the Kelly criterion, craps, Yahtzee, bridge hands, lotteries (Loto, EuroMillions, Powerball, Mega Millions,
Lotto 6/49), roulette and the martingale, Elo ratings, Nim and Marienbad, named 2 × 2 games (prisoner's dilemma),
Rubik's cube positions and the Shannon number."""

from __future__ import annotations

import itertools
import math
import re
from collections import Counter
from fractions import Fraction

from ..i18n import T, pick
from ..parsing import ParseError
from .common import item, note

# ================================================================== helpers


def _ft(v):
    """LaTeX of a Fraction."""
    v = Fraction(v)
    if v.denominator == 1:
        return str(v.numerator)
    sign = "-" if v < 0 else ""
    return rf"{sign}\frac{{{abs(v.numerator)}}}{{{v.denominator}}}"


def _fx(v):
    v = Fraction(v)
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


def _num(x, sig=6):
    """(LaTeX, text) of a float with ``sig`` significant digits, in scientific notation when small or large."""
    x = float(x)
    if x == 0:
        return "0", "0"
    if 1e-4 <= abs(x) < 1e9:
        s = f"{x:.{sig}g}"
        if "e" in s:
            s = f"{x:.0f}"
        return s, s
    m, e = f"{x:.{sig - 1}e}".split("e")
    m = m.rstrip("0").rstrip(".")
    return rf"{m} \times 10^{{{int(e)}}}", f"{m} × 10^{int(e)}"


def _pct(x, sig=4):
    """(LaTeX, text) of a probability as a percentage."""
    s = f"{100 * float(x):.{sig}g}"
    if "e" in s:
        s = f"{100 * float(x):.6f}".rstrip("0").rstrip(".")
    return s + r"\,\%", s + pick(" %", "%")


def _prob_item(p, caption=None, name="P"):
    """P = a/b ≈ 0.xxx (yy %) for an exact Fraction."""
    pl, pt = _num(p)
    cl, ct = _pct(p)
    exact = Fraction(p).denominator < 10 ** 15
    lat = (rf"{name} = {_ft(p)} \approx {pl}" if exact and Fraction(p).denominator != 1 else rf"{name} \approx {pl}") + \
        rf"\quad ({cl})"
    txt = (f"{name} = {_fx(p)} ≈ {pt}" if exact and Fraction(p).denominator != 1 else f"{name} ≈ {pt}") + f" ({ct})"
    it = item(latex=lat, text=txt, caption=caption)
    if exact and len(_fx(p)) > 14:
        it["narrow"] = rf"{name} \approx {pl}\quad ({cl})"
    return it


def _array(header, rows, align=None):
    align = align or ("c|" + "c" * (len(header) - 1))
    body = " & ".join(header) + r" \\ \hline " + r" \\ ".join(" & ".join(r) for r in rows)
    return r"\begin{array}{" + align + "}" + body + r"\end{array}"


def _hd(s):
    return rf"\text{{{s}}}"


def _rows_text(header, rows):
    return pick(" ; ", "; ").join(", ".join(r) for r in [header] + rows)


def _clean_num(s):
    return float(s.replace(",", "."))


def _decimal_commas(low):
    """0,6 -> 0.6 (a comma between digits, without a space, is a decimal comma)."""
    return re.sub(r"(?<=\d),(?=\d)", ".", low)


def _amount(s):
    """'500 millions', '1,5 milliard', '2e9', '100 M€', '10^9' -> float (None when absent)."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:(?:x|×|\*)\s*10\s*\^\s*(\d+)|e(\d+)|\^\s*(\d+))?\s*"
                  r"(milliards?|billions?|millions?|mds?|md|k\b|m\b|M\b|mio\b)?", s)
    if not m:
        return None
    v = float(m.group(1).replace(",", "."))
    if m.group(2):
        v *= 10 ** int(m.group(2))
    elif m.group(3):
        v *= 10 ** int(m.group(3))
    elif m.group(4):
        v = v ** int(m.group(4))
    unit = (m.group(5) or "").lower()
    if unit.startswith(("milliard", "billion", "md")):
        v *= 1e9
    elif unit.startswith(("million", "mio")) or unit == "m":
        v *= 1e6
    elif unit == "k":
        v *= 1e3
    return v


def _prob_value(low):
    """A probability given as p = 0.6, 60 %, or « probabilité 0,6 » (None when absent)."""
    m = re.search(r"\bp\s*=\s*(\d+(?:\.\d+)?|\d+\s*/\s*\d+)\s*(%)?", low) or \
        re.search(r"(?:probabilit[ée]s?|probability|chance)\s+(?:de\s+gagner\s+|of\s+winning\s+|de\s+|of\s+)?"
                  r"(?:=\s*)?(\d+(?:\.\d+)?|\d+\s*/\s*\d+)\s*(%)?", low) or \
        re.search(r"(\d+(?:\.\d+)?)\s*(%)", low)
    if not m:
        return None
    s = m.group(1).replace(" ", "")
    v = Fraction(s) if "/" in s else Fraction(s)
    if m.group(2):
        v /= 100
    return v


# ================================================================== Monty Hall

def _monty_hall(q, low, res):
    if not re.search(r"monty\s*-?\s*hall|probl[eè]me\s+des\s+(?:trois|3)\s+portes|three[- ]door\s+problem|"
                     r"portes?.*ch[eè]vres?|doors?.*goats?", low):
        return False
    mn = re.search(r"(\d+)\s*(?:portes|doors)", low)
    n = int(mn.group(1)) if mn else 3
    mo = re.search(r"(?:ouvre|ouvrant|opens?|opening|r[ée]v[eè]le|reveals?)\s+(\d+)\s*(?:portes|doors)?", low)
    m = int(mo.group(1)) if mo else n - 2
    if n < 3 or n > 10 ** 9:
        raise ParseError(T("Il faut au moins 3 portes."))
    if not 1 <= m <= n - 2:
        raise ParseError(T("Le présentateur ouvre entre 1 et n − 2 portes (ici n = %(n)s).", n=n))
    stay = Fraction(1, n)
    switch = Fraction(n - 1, n * (n - m - 1))
    res.interpretation(T(r"\text{problème de Monty Hall : %(n)s portes, le présentateur en ouvre %(m)s}", n=n, m=m),
                       T("problème de Monty Hall : %(n)s portes, le présentateur en ouvre %(m)s", n=n, m=m))
    res.add(T("Probabilité de gagner en changeant de porte"), _prob_item(switch), primary=True)
    res.add(T("En gardant sa porte"), _prob_item(stay))
    res.add(T("Raisonnement"), [
        item(latex=rf"P(\text{{{T('changer')}}}) = \frac{{n - 1}}{{n}} \times \frac{{1}}{{n - m - 1}} = "
                   rf"\frac{{{n - 1}}}{{{n}}} \times \frac{{1}}{{{n - m - 1}}} = {_ft(switch)}",
             text=f"P = (n − 1)/n × 1/(n − m − 1) = {n - 1}/{n} × 1/{n - m - 1} = {_fx(switch)}",
             caption=T("la voiture est derrière une autre porte avec la probabilité (n − 1)/n ; elle est alors derrière "
                       "l'une des n − m − 1 portes fermées restantes")),
        note(T("Changer de porte est toujours préférable : %(s)s > %(k)s.", s=_fx(switch), k=_fx(stay)))])
    res.add(T("Hypothèses"), note(T("Le présentateur sait où est la voiture, ouvre toujours des portes cachant une chèvre, "
                                    "choisies au hasard, et propose toujours de changer ; le joueur qui change choisit au hasard "
                                    "parmi les autres portes fermées.")))
    return True


# ================================================================== St Petersburg paradox

def _petersburg(q, low, res):
    if not re.search(r"saint[- ]?p[ée]tersbourg|st\.?\s*p[ée]tersbourg|petersburg", low):
        return False
    cap = None
    mc = re.search(r"(?:banque|fortune|casino|bank|cap|plafond|limit[ée]?e?|maximum|max|bankroll)\D{0,25}"
                   r"(\d[\d.,]*(?:\s*(?:x|×|\*)\s*10\s*\^\s*\d+|e\d+|\^\s*\d+)?(?:\s*(?:milliards?|billions?|millions?))?)", low)
    if mc:
        cap = _amount(mc.group(1))
        if cap is None or cap < 2:
            cap = None
    res.interpretation(T(r"\text{paradoxe de Saint-Pétersbourg}"), T("paradoxe de Saint-Pétersbourg"))
    if cap is None:
        res.add(T("Espérance du gain"), item(latex=r"E = \sum_{k \geq 1} \frac{1}{2^k} \times 2^k = 1 + 1 + 1 + \cdots = +\infty",
                                             text="E = Σ (1/2^k) × 2^k = 1 + 1 + 1 + … = +∞"), primary=True)
    L = int(math.floor(math.log2(cap))) if cap else None
    if cap is not None:
        while 2 ** (L + 1) <= cap:
            L += 1
        while 2 ** L > cap:
            L -= 1
        E = L + cap / 2 ** L
        el, et = _num(E)
        cl, ct = _num(cap)
        res.add(T("Espérance avec une banque limitée"),
                item(latex=rf"E = L + \frac{{W}}{{2^L}} = {L} + \frac{{{cl}}}{{2^{{{L}}}}} \approx {el}",
                     text=f"E = L + W/2^L = {L} + {ct}/2^{L} ≈ {et}",
                     caption=T("gain plafonné à W = %(w)s ; L = %(l)s est le plus grand entier tel que 2^L ≤ W", w=ct, l=L)),
                primary=True)
    res.add(T("Le jeu"), note(T("On lance une pièce jusqu'au premier pile ; s'il sort au k-ième lancer, le joueur gagne 2^k "
                                "(2, 4, 8, …). Chaque terme de l'espérance vaut 1 : elle est infinie, alors que personne ne "
                                "paierait cher pour jouer.")))
    res.add(T("Équivalent certain (utilité logarithmique)"),
            item(latex=r"E[\ln G] = \sum_{k \geq 1} \frac{k \ln 2}{2^k} = 2 \ln 2 \;\Rightarrow\; e^{2 \ln 2} = 4",
                 text="E[ln G] = Σ k ln 2 / 2^k = 2 ln 2 ⇒ e^(2 ln 2) = 4",
                 caption=T("résolution de Daniel Bernoulli (1738), pour un joueur sans autre fortune")))
    if cap is None:
        rows = []
        for w in (10 ** 3, 10 ** 6, 10 ** 9, 10 ** 12):
            Lw = w.bit_length() - 1
            rows.append([_num(w)[0], _num(Lw + w / 2 ** Lw, 4)[0]])
        res.add(T("Avec une banque limitée"),
                item(latex=_array([r"W", r"E"], rows, "r|r"),
                     text=_rows_text(["W", "E"], [[_num(w)[1], _num((w.bit_length() - 1) + w / 2 ** (w.bit_length() - 1), 4)[1]]
                                                  for w in (10 ** 3, 10 ** 6, 10 ** 9, 10 ** 12)]),
                     caption=T("si la banque ne peut pas payer plus de W, l'espérance devient modeste")))
    return True


# ================================================================== gambler's ruin

def _ruin(q, low, res):
    if not re.search(r"ruine\s+du\s+joueur|ruine\s+d'un\s+joueur|gambler'?s'?\s+ruin|probl[eè]me\s+de\s+la\s+ruine", low):
        return False
    low = _decimal_commas(low)
    p = _prob_value(low)
    mi = re.search(r"(?:capital|fortune|mise|d[ée]part|initial(?:e)?|start(?:ing)?|stake|bankroll|\bi)\s*(?:initial(?:e)?\s*)?"
                   r"(?:=|:|de|of)?\s*(\d+)\b(?!\s*%)", low)
    mN = re.search(r"(?:objectif|but|cible|goal|target|jusqu'à|until|\bn)\s*(?:=|:|de|of)?\s*(\d+)\b", low)
    ints = [int(x) for x in re.findall(r"(?<![.\d])\d+(?![.\d%])", re.sub(r"\bp\s*=\s*[\d./]+", " ", low))]
    i = int(mi.group(1)) if mi else None
    N = int(mN.group(1)) if mN else None
    rest = [x for x in ints if x not in (i, N)]
    if i is None and rest:
        i = rest.pop(0)
    if N is None and rest:
        N = rest.pop(0)
    if i is None or N is None:
        res.interpretation(T(r"\text{ruine du joueur}"), T("ruine du joueur"))
        res.add(T("Probabilité d'atteindre l'objectif"),
                item(latex=r"P_i = \frac{1 - (q/p)^i}{1 - (q/p)^N}\quad (p \neq q),\qquad P_i = \frac{i}{N}\quad (p = q = \tfrac12)",
                     text="P_i = (1 − (q/p)^i)/(1 − (q/p)^N) (p ≠ q), P_i = i/N (p = q = 1/2)"), primary=True)
        res.add(T("Problème"), note(T("Un joueur part de i jetons et mise 1 jeton à chaque partie, gagnée avec la probabilité p ; "
                                      "il s'arrête à 0 (ruine) ou à N (objectif). Par ex. « ruine du joueur p = 0,47 capital 10 objectif 20 ».")))
        return True
    if p is None:
        p = Fraction(1, 2)
        assumed = True
    else:
        assumed = False
    if not (0 < p < 1) or not (0 < i < N <= 10 ** 4):
        raise ParseError(T("Il faut 0 < p < 1 et 0 < capital < objectif ≤ 10000."))
    qq = 1 - p
    if p == qq:
        win = Fraction(i, N)
        dur = Fraction(i * (N - i))
    else:
        r = qq / p
        if N <= 400:
            win = (1 - r ** i) / (1 - r ** N)
            dur = i / (qq - p) - N / (qq - p) * win
        else:
            rf_ = float(r)
            try:
                wf = (1 - rf_ ** i) / (1 - rf_ ** N)
            except OverflowError:
                wf = 0.0 if rf_ > 1 else 1.0
            if rf_ > 1 and not math.isfinite(rf_ ** N if N * math.log(rf_) < 700 else math.inf):
                wf = math.exp(-(N - i) * math.log(rf_)) if (N - i) * math.log(rf_) < 700 else 0.0
            win = wf
            dur = i / float(qq - p) - N / float(qq - p) * wf
    res.interpretation(T(r"\text{ruine du joueur : p = %(p)s, capital %(i)s, objectif %(n)s}", p=_fx(p), i=i, n=N),
                       T("ruine du joueur : p = %(p)s, capital %(i)s, objectif %(n)s", p=_fx(p), i=i, n=N))
    win_f = Fraction(win) if isinstance(win, Fraction) else None
    if win_f is not None:
        res.add(T("Probabilité d'atteindre l'objectif"), _prob_item(win_f, name=rf"P_{{{i}}}"), primary=True)
        res.add(T("Probabilité de ruine"), _prob_item(1 - win_f, name=rf"1 - P_{{{i}}}"))
    else:
        wl, wt = _num(win)
        rl, rt = _num(1 - win)
        res.add(T("Probabilité d'atteindre l'objectif"), item(latex=rf"P_{{{i}}} \approx {wl}", text=f"P_{i} ≈ {wt}"), primary=True)
        res.add(T("Probabilité de ruine"), item(latex=rf"1 - P_{{{i}}} \approx {rl}", text=f"1 − P_{i} ≈ {rt}"))
    dl, dt = _num(float(dur), 6)
    if p == qq:
        res.add(T("Formule"), item(latex=rf"P_i = \frac{{i}}{{N}} = \frac{{{i}}}{{{N}}}", text=f"P_i = i/N = {i}/{N}",
                                   caption=T("jeu équitable : la fortune est une martingale")))
        res.add(T("Durée moyenne du jeu"), item(latex=rf"D_i = i\,(N - i) = {i} \times {N - i} = {_ft(dur)}",
                                                text=f"D_i = i (N − i) = {i} × {N - i} = {_fx(dur)}", caption=T("parties, en moyenne")))
    else:
        res.add(T("Formule"), item(latex=rf"P_i = \frac{{1 - (q/p)^i}}{{1 - (q/p)^N}},\quad \frac{{q}}{{p}} = {_ft(qq / p)}",
                                   text=f"P_i = (1 − (q/p)^i)/(1 − (q/p)^N), q/p = {_fx(qq / p)}"))
        res.add(T("Durée moyenne du jeu"), item(latex=rf"D_i = \frac{{i}}{{q - p}} - \frac{{N}}{{q - p}}\,P_i \approx {dl}",
                                                text=f"D_i = i/(q − p) − N/(q − p) P_i ≈ {dt}", caption=T("parties, en moyenne")))
    res.add(T("Hypothèses"), note(T("Mise de 1 à chaque partie, gagnée avec la probabilité p (sinon perdue) ; le jeu s'arrête à 0 ou à l'objectif.") +
                                  (" " + T("p = 1/2 par défaut (jeu équitable).") if assumed else "")))
    return True


# ================================================================== odds and implied probability

def _american(p):
    """American odds of a probability (Fraction)."""
    if p <= 0 or p >= 1:
        return None
    if p < Fraction(1, 2):
        v = 100 * (1 - p) / p
        return "+" + _fmt_dec(v)
    v = 100 * p / (1 - p)
    return "-" + _fmt_dec(v)


def _fmt_dec(v, sig=6):
    f = float(v)
    if abs(f) >= 10 ** sig:
        return str(round(f))
    return f"{f:.{sig}g}"


def _odds_table(p):
    dec = 1 / p
    frac = (1 - p) / p
    rows = [[_hd(T("probabilité")), rf"{_ft(p)} \approx {_pct(p)[0]}" if p.denominator < 10 ** 6 else _pct(p)[0]],
            [_hd(T("cote décimale")), _fmt_dec(dec) if dec.denominator > 10 ** 4 else _ft(dec)],
            [_hd(T("cote fractionnaire")), rf"{frac.numerator}/{frac.denominator}" if frac.denominator < 10 ** 6 else _fmt_dec(frac)],
            [_hd(T("cote américaine")), _american(p) or "—"]]
    text = pick(" ; ", "; ").join([
        f"{T('probabilité')}{pick(' : ', ': ')}{_fx(p) if p.denominator < 10 ** 6 else _pct(p)[1]}",
        f"{T('cote décimale')}{pick(' : ', ': ')}{_fmt_dec(dec)}",
        f"{T('cote fractionnaire')}{pick(' : ', ': ')}{frac.numerator}/{frac.denominator}",
        f"{T('cote américaine')}{pick(' : ', ': ')}{_american(p) or '—'}"])
    return item(latex=r"\begin{array}{l|l}" + r" \\ ".join(" & ".join(r) for r in rows) + r"\end{array}", text=text)


def _odds(q, low, res):
    if not re.search(r"\b(?:cotes?|odds)\b|probabilit[ée]s?\s+implicites?|implied\s+probabilit|overround|"
                     r"marge\s+(?:du\s+)?(?:bookmaker|book)|bookmaker'?s?\s+margin|vig\b|vigorish", low):
        return False
    if re.search(r"odds\s+ratio|rapport\s+des\s+cotes|log[- ]?odds|kelly|\blott?o\b|lottery|loterie|euro\s*millions?|powerball|mega\s*millions", low):
        return False
    # « cote z », « cote Z de 85 pour une moyenne de 70 »: a z-score (Quebec usage), not betting odds
    if re.search(r"\bcotes?\s+z\b|z[- ]?score|[ée]cart[- ]type|\bmoyenne\b|\bmean\b|standard\s+deviation", low):
        return False
    low = _decimal_commas(low)
    if not re.search(r"\d", low):
        return False
    favour = bool(re.search(r"en\s+faveur|\bpour\b(?!\s+(?:un|une|la|le|les)\b)|in\s+favou?r|odds[- ]on\b|\bon\b", low)) and \
        not re.search(r"contre|against", low)
    # bookmaker margin: several decimal odds
    nums = [float(x) for x in re.findall(r"(?<![\d/:+\-])(\d+(?:\.\d+)?)(?![\d/:%])", low)]
    if len(nums) >= 2 and not re.search(r"\d\s*[/:]\s*\d|[+\-]\d{3}", low) and all(x > 1 for x in nums) and \
            not re.search(r"probabilit[ée]?\s+\d|probability\s+\d|%", low):
        if len(nums) > 20:
            return False
        inv = [Fraction(str(x)) ** -1 for x in nums]
        book = sum(inv)
        margin = book - 1
        res.interpretation(T(r"\text{cotes décimales : %(o)s}", o=", ".join(_fmt_dec(x) for x in nums)),
                           T("cotes décimales : %(o)s", o=", ".join(_fmt_dec(x) for x in nums)))
        ml, mt = _pct(margin)
        res.add(T("Marge du bookmaker"), item(latex=rf"\sum \frac{{1}}{{c_i}} - 1 = {_num(book)[0]} - 1 \approx {ml}",
                                              text=f"Σ 1/c_i − 1 = {_num(book)[1]} − 1 ≈ {mt}",
                                              caption=T("somme des probabilités implicites moins 1 (overround)")), primary=True)
        head = [_hd(T("cote")), _hd(T("probabilité implicite")), _hd(T("sans la marge"))]
        rows = [[_fmt_dec(x), _pct(v)[0], _pct(v / book)[0]] for x, v in zip(nums, inv)]
        it = item(latex=_array(head, rows, "r|rr"),
                  text=_rows_text([T("cote"), T("probabilité implicite"), T("sans la marge")],
                                  [[_fmt_dec(x), _pct(v)[1], _pct(v / book)[1]] for x, v in zip(nums, inv)]),
                  caption=T("« sans la marge » : probabilités divisées par leur somme (méthode proportionnelle)"))
        it["narrow"] = _array([r"c_i", r"1/c_i", r"p_i"], [[_fmt_dec(x), _pct(v, 3)[0], _pct(v / book, 3)[0]] for x, v in zip(nums, inv)], "r|rr")
        res.add(T("Probabilités"), it)
        if margin < 0:
            res.add(T("Arbitrage"), note(T("La somme des probabilités implicites est inférieure à 1 : en répartissant les mises "
                                           "en proportion de 1/c_i, le gain est assuré.")))
        return True
    # probability -> odds
    mp = re.search(r"(?:probabilit[ée]s?|probability|chance)\s*(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?|\d+\s*/\s*\d+)\s*(%)?", low) or \
        re.search(r"(\d+(?:\.\d+)?)\s*(%)", low)
    if mp and not re.search(r"\d\s*:\s*\d", low):
        s = mp.group(1).replace(" ", "")
        p = Fraction(s)
        if mp.group(2):
            p /= 100
        if 0 < p < 1:
            res.interpretation(T(r"\text{probabilité %(p)s en cotes}", p=_fx(p) if not mp.group(2) else mp.group(1) + r"\,\%"),
                               T("probabilité %(p)s en cotes", p=_fx(p) if not mp.group(2) else mp.group(1) + " %"))
            dec = 1 / p
            res.add(T("Cote décimale équitable"), item(latex=rf"c = \frac{{1}}{{p}} = {_ft(dec) if dec.denominator < 1000 else _fmt_dec(dec)}",
                                                       text=f"c = 1/p = {_fx(dec) if dec.denominator < 1000 else _fmt_dec(dec)}"), primary=True)
            res.add(T("Équivalences"), _odds_table(p))
            res.add(T("Conventions"), note(T("Cote fractionnaire a/b (contre) : gain net a pour une mise b ; cote décimale : "
                                             "somme rendue pour une mise de 1, mise comprise ; cote américaine : gain net pour 100 "
                                             "misés (+) ou mise pour gagner 100 (−).")))
            return True
    p = None
    shown = None
    m1 = re.search(r"(\d+)\s*(?:in|chances?\s+sur|sur)\s+(\d+)", low)
    if m1 and 0 < int(m1.group(1)) < int(m1.group(2)):
        p = Fraction(int(m1.group(1)), int(m1.group(2)))
        res.interpretation(T(r"\text{probabilité %(p)s en cotes}", p=_fx(p)), T("probabilité %(p)s en cotes", p=_fx(p)))
        dec = 1 / p
        res.add(T("Cote décimale équitable"), item(latex=rf"c = \frac{{1}}{{p}} = {_ft(dec)}", text=f"c = 1/p = {_fx(dec)}"), primary=True)
        res.add(T("Équivalences"), _odds_table(p))
        return True
    mf = re.search(r"(\d+(?:\.\d+)?)\s*(?:/|:|contre|to|against)\s*(\d+(?:\.\d+)?)", low)
    ma = re.search(r"(?<![\d.])([+\-])\s?(\d{3,})(?![\d.])", low)
    if mf:
        a, b = Fraction(mf.group(1)), Fraction(mf.group(2))
        if a <= 0 or b <= 0:
            return False
        p = a / (a + b) if favour else b / (a + b)
        shown = (T(r"\text{cote %(a)s/%(b)s en faveur}", a=mf.group(1), b=mf.group(2)) if favour else
                 T(r"\text{cote %(a)s/%(b)s (contre)}", a=mf.group(1), b=mf.group(2)),
                 T("cote %(a)s/%(b)s en faveur", a=mf.group(1), b=mf.group(2)) if favour else
                 T("cote %(a)s/%(b)s (contre)", a=mf.group(1), b=mf.group(2)))
        how = (rf"p = \frac{{a}}{{a + b}} = \frac{{{mf.group(1)}}}{{{mf.group(1)} + {mf.group(2)}}}" if favour else
               rf"p = \frac{{b}}{{a + b}} = \frac{{{mf.group(2)}}}{{{mf.group(1)} + {mf.group(2)}}}")
        how_t = (f"p = a/(a + b) = {mf.group(1)}/({mf.group(1)} + {mf.group(2)})" if favour else
                 f"p = b/(a + b) = {mf.group(2)}/({mf.group(1)} + {mf.group(2)})")
    elif ma:
        A = Fraction(ma.group(2))
        p = 100 / (A + 100) if ma.group(1) == "+" else A / (A + 100)
        shown = (T(r"\text{cote américaine %(a)s}", a=ma.group(1) + ma.group(2)), T("cote américaine %(a)s", a=ma.group(1) + ma.group(2)))
        how = (rf"p = \frac{{100}}{{{A} + 100}}" if ma.group(1) == "+" else rf"p = \frac{{{A}}}{{{A} + 100}}")
        how_t = (f"p = 100/({A} + 100)" if ma.group(1) == "+" else f"p = {A}/({A} + 100)")
    else:
        md = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)(?![\d.])", low)
        if not md:
            return False
        c = Fraction(md.group(1))
        if c <= 1:
            raise ParseError(T("Une cote décimale est supérieure à 1 (somme rendue pour une mise de 1)."))
        p = 1 / c
        shown = (T(r"\text{cote décimale %(c)s}", c=md.group(1)), T("cote décimale %(c)s", c=md.group(1)))
        how, how_t = rf"p = \frac{{1}}{{c}} = \frac{{1}}{{{md.group(1)}}}", f"p = 1/c = 1/{md.group(1)}"
    if not 0 < p < 1:
        return False
    res.interpretation(*shown)
    res.add(T("Probabilité implicite"), _prob_item(p, name="p"), primary=True)
    res.add(T("Calcul"), item(latex=how + rf" = {_ft(p)}", text=how_t + f" = {_fx(p)}"))
    res.add(T("Équivalences"), _odds_table(p))
    res.add(T("Conventions"), note(T("Cote fractionnaire a/b (contre) : gain net a pour une mise b ; cote décimale : "
                                     "somme rendue pour une mise de 1, mise comprise ; cote américaine : gain net pour 100 "
                                     "misés (+) ou mise pour gagner 100 (−).") + " " +
                                   T("Une cote de bookmaker contient une marge : la probabilité implicite surestime la vraie.")))
    return True


# ================================================================== Kelly criterion

def _kelly(q, low, res):
    if not re.search(r"\bkelly\b", low):
        return False
    low = _decimal_commas(low)
    p = _prob_value(low)
    b = None
    how = None
    mb = re.search(r"\bb\s*=\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+)?)", low)
    mf = re.search(r"(?:cote|odds)\s*(?:fractionnaire\s*|fractional\s*)?(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)\s*[/:]\s*(\d+(?:\.\d+)?)", low)
    md = re.search(r"(?:cote|odds)\s*(?:d[ée]cimale\s*|decimal\s*)?(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)(?!\s*[/:\d])", low)
    if mb:
        b = Fraction(mb.group(1).replace(" ", ""))
        how = None
    elif mf:
        b = Fraction(mf.group(1)) / Fraction(mf.group(2))
        how = T("cote fractionnaire %(a)s/%(b)s : b = %(v)s", a=mf.group(1), b=mf.group(2), v=_fx(b))
    elif md:
        c = Fraction(md.group(1))
        if c <= 1:
            raise ParseError(T("Une cote décimale est supérieure à 1 (somme rendue pour une mise de 1)."))
        b = c - 1
        how = T("cote décimale %(c)s : b = c − 1 = %(v)s", c=md.group(1), v=_fx(b))
    if p is None:
        res.interpretation(T(r"\text{critère de Kelly}"), T("critère de Kelly"))
        res.add(T("Fraction optimale du capital"), item(latex=r"f^* = p - \frac{q}{b} = \frac{bp - q}{b}",
                                                         text="f* = p − q/b = (bp − q)/b"), primary=True)
        res.add(T("Notations"), note(T("p : probabilité de gagner ; q = 1 − p ; b : gain net pour 1 misé (cote décimale − 1). "
                                       "Par ex. « critère de Kelly p = 0,6 cote 2 ».")))
        return True
    assumed = b is None
    if assumed:
        b = Fraction(1)
    if not 0 < p < 1 or b <= 0:
        raise ParseError(T("Il faut 0 < p < 1 et un gain net b > 0."))
    qq = 1 - p
    f = p - qq / b
    res.interpretation(T(r"\text{critère de Kelly : p = %(p)s, b = %(b)s}", p=_fx(p), b=_fx(b)),
                       T("critère de Kelly : p = %(p)s, b = %(b)s", p=_fx(p), b=_fx(b)))
    if f <= 0:
        res.add(T("Fraction optimale du capital"), item(latex=rf"f^* = p - \frac{{q}}{{b}} = {_ft(f)} \leq 0",
                                                         text=f"f* = p − q/b = {_fx(f)} ≤ 0",
                                                         caption=T("espérance négative ou nulle : ne pas parier")), primary=True)
    else:
        fl, ft = _pct(f)
        res.add(T("Fraction optimale du capital"), item(latex=rf"f^* = p - \frac{{q}}{{b}} = {_ft(p)} - \frac{{{_ft(qq)}}}{{{_ft(b)}}} = {_ft(f)}\quad ({fl})",
                                                         text=f"f* = p − q/b = {_fx(p)} − ({_fx(qq)})/({_fx(b)}) = {_fx(f)} ({ft})"),
                primary=True)
        g = float(p) * math.log(1 + float(b * f)) + float(qq) * math.log(1 - float(f))
        gl, gt = _num(g, 4)
        res.add(T("Croissance logarithmique du capital"),
                item(latex=rf"g = p \ln(1 + b f^*) + q \ln(1 - f^*) \approx {gl}",
                     text=f"g = p ln(1 + b f*) + q ln(1 − f*) ≈ {gt}",
                     caption=T("par pari ; le capital croît en moyenne comme e^(g n)")))
        mc = re.search(r"(?:capital|bankroll|fortune|bank)\s*(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)", low)
        if mc:
            cap = float(mc.group(1))
            sl, st_ = _num(cap * float(f), 6)
            res.add(T("Mise"), item(latex=rf"{_num(cap)[0]} \times {_ft(f)} = {sl}", text=f"{_num(cap)[1]} × {_fx(f)} = {st_}"))
        res.add(T("En pratique"), note(T("Beaucoup de parieurs misent une fraction de f* (demi-Kelly) : la croissance est "
                                         "un peu plus lente, mais les variations du capital sont bien plus faibles.")))
    if how:
        res.add(T("Gain net"), note(how))
    if assumed:
        res.add(T("Hypothèse"), note(T("Pari à égalité (b = 1) faute de cote.")))
    return True


# ================================================================== craps

def _craps(q, low, res):
    if not re.search(r"\bcraps\b", low):
        return False
    ways = {s: 6 - abs(s - 7) for s in range(2, 13)}
    P = {s: Fraction(w, 36) for s, w in ways.items()}
    pts = [4, 5, 6, 8, 9, 10]
    win = P[7] + P[11] + sum(P[s] * P[s] / (P[s] + P[7]) for s in pts)
    lose = 1 - win
    dp_win = P[2] + P[3] + sum(P[s] * P[7] / (P[s] + P[7]) for s in pts)
    dp_push = P[12]
    dp_lose = 1 - dp_win - dp_push
    dont = re.search(r"don'?t\s+pass|ne\s+passe\s+pas|barre|contre", low)
    res.interpretation(T(r"\text{craps : ligne de passe}") if not dont else T(r"\text{craps : ne passe pas}"),
                       T("craps : ligne de passe") if not dont else T("craps : ne passe pas"))
    if not dont:
        res.add(T("Probabilité de gagner (ligne de passe)"), _prob_item(win), primary=True)
        el, et = _pct(lose - win)
        res.add(T("Avantage de la maison"), item(latex=rf"{_ft(lose)} - {_ft(win)} = {_ft(lose - win)} \approx {el}",
                                                 text=f"{_fx(lose)} − {_fx(win)} = {_fx(lose - win)} ≈ {et}",
                                                 caption=T("perte moyenne par unité misée (le pari paie 1 pour 1)")))
    else:
        res.add(T("Probabilité de gagner (ne passe pas)"), _prob_item(dp_win), primary=True)
        el, et = _pct(dp_lose - dp_win)
        res.add(T("Avantage de la maison"), item(latex=rf"{_ft(dp_lose)} - {_ft(dp_win)} = {_ft(dp_lose - dp_win)} \approx {el}",
                                                 text=f"{_fx(dp_lose)} − {_fx(dp_win)} = {_fx(dp_lose - dp_win)} ≈ {et}",
                                                 caption=T("le 12 au premier lancer est un coup nul (probabilité 1/36)")))
    head = [_hd(T("point")), _hd(T("probabilité")), _hd(T("puis gagner"))]
    rows = [[str(s), _ft(P[s]), _ft(P[s] / (P[s] + P[7]))] for s in pts]
    res.add(T("Calcul"), [
        item(latex=rf"P = P(7) + P(11) + \sum_{{\text{{point}}}} P(s) \cdot \frac{{P(s)}}{{P(s) + P(7)}} = \frac{{8}}{{36}} + {_ft(win - Fraction(8, 36))} = {_ft(win)}",
             text=f"P = P(7) + P(11) + Σ P(s) · P(s)/(P(s) + P(7)) = 8/36 + {_fx(win - Fraction(8, 36))} = {_fx(win)}",
             caption=T("on gagne d'emblée sur 7 ou 11, on perd sur 2, 3 ou 12 ; sinon le point doit ressortir avant un 7")),
        item(latex=_array(head, rows, "c|cc"), text=_rows_text([T("point"), T("probabilité"), T("puis gagner")],
                                                               [[str(s), _fx(P[s]), _fx(P[s] / (P[s] + P[7]))] for s in pts]))])
    if not dont:
        res.add(T("Ne passe pas"), _prob_item(dp_win, caption=T("le 12 au premier lancer est un coup nul (probabilité 1/36)")))
    return True


# ================================================================== Yahtzee

_YAHTZEE_CATS = [
    (r"yahtzee|yams|yam'?s|yatzy|cinq\s+(?:d[ée]s\s+)?identiques|five\s+of\s+a\s+kind", "yahtzee"),
    (r"grande\s+suite|large\s+straight", "large"),
    (r"petite\s+suite|small\s+straight", "small"),
    (r"\bfull\b|full\s+house", "full"),
    (r"carr[ée]|four\s+of\s+a\s+kind", "four"),
    (r"brelan|three\s+of\s+a\s+kind", "three"),
]


def _cat_name(c):
    return {"yahtzee": T("Yahtzee (5 dés identiques)"), "large": T("grande suite"), "small": T("petite suite"),
            "full": T("full (3 + 2)"), "four": T("carré (au moins 4 identiques)"), "three": T("brelan (au moins 3 identiques)")}[c]


def _has(c, roll):
    cnt = sorted(Counter(roll).values(), reverse=True)
    s = set(roll)
    if c == "yahtzee":
        return cnt[0] == 5
    if c == "four":
        return cnt[0] >= 4
    if c == "three":
        return cnt[0] >= 3
    if c == "full":
        return cnt[:2] == [3, 2]
    if c == "large":
        return s in ({1, 2, 3, 4, 5}, {2, 3, 4, 5, 6})
    if c == "small":
        return any(r <= s for r in ({1, 2, 3, 4}, {2, 3, 4, 5}, {3, 4, 5, 6}))
    return False


def _yahtzee_rolls(n):
    """Probability of five of a kind within n rolls, keeping the largest group each time (exact, Markov chain)."""
    # state: size of the largest group (1..5); transitions by enumerating the rerolled dice
    trans = {}
    for k in range(1, 6):
        row = Counter()
        for out in itertools.product(range(6), repeat=5 - k):
            dice = [0] * k + list(out)
            row[max(Counter(dice).values())] += 1
        tot = 6 ** (5 - k)
        trans[k] = {j: Fraction(c, tot) for j, c in row.items()}
    first = Counter(max(Counter(r).values()) for r in itertools.product(range(6), repeat=5))
    dist = {k: Fraction(c, 6 ** 5) for k, c in first.items()}
    for _ in range(n - 1):
        new = Counter()
        for k, pk in dist.items():
            if k == 5:
                new[5] += pk
                continue
            for j, pj in trans[k].items():
                new[j] += pk * pj
        dist = dict(new)
    return dist.get(5, Fraction(0))


def _yahtzee(q, low, res):
    if not re.search(r"yahtzee|\byams\b|\byam'?s\b|\byatzy\b|\byam\b", low):
        return False
    cat = next((c for pat, c in _YAHTZEE_CATS[1:] if re.search(pat, low)), "yahtzee")
    mn = re.search(r"(\d+)\s*(?:lancers|lancés|jets|rolls|throws|coups)", low)
    n = int(mn.group(1)) if mn else (3 if cat == "yahtzee" and not re.search(r"(?:un|1|seul)\s+(?:lancer|jet)|one\s+roll|single\s+roll|premier\s+lancer|first\s+roll", low) else 1)
    if not 1 <= n <= 50:
        raise ParseError(T("Entre 1 et 50 lancers."))
    rolls = list(itertools.product(range(1, 7), repeat=5))
    one = Fraction(sum(1 for r in rolls if _has(cat, r)), 6 ** 5)
    res.interpretation(T(r"\text{%(c)s avec 5 dés}", c=_cat_name(cat)), T("%(c)s avec 5 dés", c=_cat_name(cat)))
    if cat == "yahtzee" and n > 1:
        pn = _yahtzee_rolls(n)
        res.add(T("Probabilité en %(n)s lancers", n=n), _prob_item(pn, caption=T("en gardant à chaque fois le plus grand groupe de dés identiques")),
                primary=True)
        res.add(T("En un seul lancer"), _prob_item(one, caption=T("6 issues favorables sur 6^5 = 7776")))
    else:
        cnt = one * 6 ** 5
        res.add(T("Probabilité en un lancer"), _prob_item(one, caption=T("%(k)s issues favorables sur 6^5 = 7776", k=cnt)), primary=True)
        if cat == "yahtzee":
            res.add(T("En trois lancers"), _prob_item(_yahtzee_rolls(3), caption=T("en gardant à chaque fois le plus grand groupe de dés identiques")))
    head = [_hd(T("combinaison")), _hd(T("probabilité"))]
    cats = ["yahtzee", "four", "full", "three", "large", "small"]
    vals = [Fraction(sum(1 for r in rolls if _has(c, r)), 6 ** 5) for c in cats]
    narrow = _array(head, [[_hd(_cat_name(c).split(" (")[0]), _pct(v)[0]] for c, v in zip(cats, vals)], "l|r")
    res.add(T("Un lancer de 5 dés"), dict(item(latex=_array(head, [[_hd(_cat_name(c)), rf"{_ft(v)} \approx {_pct(v)[0]}"] for c, v in zip(cats, vals)], "l|r"),
                                          text=_rows_text([T("combinaison"), T("probabilité")], [[_cat_name(c), f"{_fx(v)} ≈ {_pct(v)[1]}"] for c, v in zip(cats, vals)]),
                                          caption=T("petite suite : au moins 4 valeurs consécutives ; le carré et le brelan comptent aussi les combinaisons meilleures")),
                                     narrow=narrow))
    return True


# ================================================================== bridge

_BRIDGE_PATTERNS = ["4-4-3-2", "5-3-3-2", "5-4-3-1", "5-4-2-2", "4-3-3-3", "6-3-2-2", "6-4-2-1", "6-3-3-1", "5-5-2-1", "4-4-4-1",
                    "7-3-2-1", "13-0-0-0"]


def _pattern_prob(parts):
    perms = math.factorial(4) // math.prod(math.factorial(c) for c in Counter(parts).values())
    return Fraction(perms * math.prod(math.comb(13, a) for a in parts), math.comb(52, 13))


def _bridge(q, low, res):
    if not re.search(r"(?:au|du|de|in|at|of)\s+bridge\b|\bbridge\s+(?:hands?|deals?|distribution)|mains?\s+(?:de\s+|au\s+)?bridge|"
                     r"donnes?\s+(?:de\s+|au\s+)?bridge|r[ée]partitions?\s+.*bridge|bridge\s+.*(?:mains?|donnes?|r[ée]partition)", low):
        return False
    hands = math.comb(52, 13)
    deals = math.factorial(52) // math.factorial(13) ** 4
    mp = re.search(r"\b(\d{1,2})\s*[-–]\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\s*[-–]\s*(\d{1,2})\b", low)
    if mp:
        parts = sorted((int(x) for x in mp.groups()), reverse=True)
        if sum(parts) != 13 or max(parts) > 13:
            raise ParseError(T("Une répartition compte 13 cartes (par ex. 4-4-3-2)."))
        pr = _pattern_prob(parts)
        name = "-".join(map(str, parts))
        res.interpretation(T(r"\text{bridge : répartition %(r)s}", r=name), T("bridge : répartition %(r)s", r=name))
        res.add(T("Probabilité"), _prob_item(pr), primary=True)
        perms = math.factorial(4) // math.prod(math.factorial(c) for c in Counter(parts).values())
        res.add(T("Calcul"), item(latex=rf"\frac{{{perms} \times " + r" \times ".join(rf"\binom{{13}}{{{a}}}" for a in parts) + r"}{\binom{52}{13}}",
                                  text=f"{perms} × " + " × ".join(f"C(13, {a})" for a in parts) + " / C(52, 13)",
                                  caption=T("%(k)s façons d'attribuer ces longueurs aux 4 couleurs", k=perms)))
        return True
    deal_q = re.search(r"donnes?|deals?|distributions?\s+(?:possibles?|des\s+4|of\s+the\s+4)|4\s+mains|four\s+hands|quatre\s+mains", low)
    res.interpretation(T(r"\text{bridge : nombre de donnes}") if deal_q else T(r"\text{bridge : nombre de mains}"),
                       T("bridge : nombre de donnes") if deal_q else T("bridge : nombre de mains"))
    hl = rf"\binom{{52}}{{13}} = {hands}"
    dl, dt = _num(deals, 6)
    deal_item = item(latex=rf"\frac{{52!}}{{(13!)^4}} = {deals}", text=f"52!/(13!)^4 = {deals}",
                     caption=T("répartitions des 52 cartes entre les 4 joueurs ≈ %(d)s", d=dt))
    deal_item["narrow"] = rf"\frac{{52!}}{{(13!)^4}} \approx {dl}"
    hand_item = item(latex=hl, text=f"C(52, 13) = {hands}", caption=T("mains de 13 cartes pour un joueur"))
    if deal_q:
        res.add(T("Nombre de donnes"), deal_item, primary=True)
        res.add(T("Nombre de mains"), hand_item)
    else:
        res.add(T("Nombre de mains"), hand_item, primary=True)
        res.add(T("Nombre de donnes"), deal_item)
    head = [_hd(T("répartition")), _hd(T("probabilité"))]
    rows = [[p, _pct(_pattern_prob([int(x) for x in p.split("-")]))[0]] for p in _BRIDGE_PATTERNS]
    res.add(T("Répartitions des couleurs"), item(latex=_array(head, rows, "c|r"),
                                                text=_rows_text([T("répartition"), T("probabilité")],
                                                                [[p, _pct(_pattern_prob([int(x) for x in p.split("-")]))[1]] for p in _BRIDGE_PATTERNS]),
                                                caption=T("longueurs des 4 couleurs dans une main, dans n'importe quel ordre")))
    return True


# ================================================================== lotteries

def _lotteries():
    return {
        "loto": dict(name=T("Loto (FDJ)"), main=(5, 49), bonus=(1, 10), price=2.2, cur="€",
                     rule=T("5 numéros parmi 49 et 1 numéro Chance parmi 10 ; grille à 2,20 € (règles depuis 2019)."),
                     ranks=[(5, 1), (5, 0), (4, 1), (4, 0), (3, 1), (3, 0), (2, 1), (2, 0), (1, 1), (0, 1)], prizes=None),
        "euromillions": dict(name=T("EuroMillions"), main=(5, 50), bonus=(2, 12), price=2.5, cur="€",
                             rule=T("5 numéros parmi 50 et 2 étoiles parmi 12 ; grille à 2,50 €."),
                             ranks=[(5, 2), (5, 1), (5, 0), (4, 2), (4, 1), (3, 2), (4, 0), (2, 2), (3, 1), (3, 0), (1, 2), (2, 1), (2, 0)],
                             prizes=None),
        "powerball": dict(name="Powerball", main=(5, 69), bonus=(1, 26), price=2, cur="$",
                          rule=T("5 numéros parmi 69 et 1 Powerball parmi 26 ; billet à 2 $ (règles depuis 2015), gains fixes sans Power Play."),
                          ranks=[(5, 1), (5, 0), (4, 1), (4, 0), (3, 1), (3, 0), (2, 1), (1, 1), (0, 1)],
                          prizes=[None, 1_000_000, 50_000, 100, 100, 7, 7, 4, 4]),
        "megamillions": dict(name="Mega Millions", main=(5, 70), bonus=(1, 24), price=5, cur="$",
                             rule=T("5 numéros parmi 70 et 1 Mega Ball parmi 24 ; billet à 5 $ (règles d'avril 2025)."),
                             ranks=[(5, 1), (5, 0), (4, 1), (4, 0), (3, 1), (3, 0), (2, 1), (1, 1), (0, 1)], prizes=None),
        "lotto649": dict(name=T("Lotto 6/49 (Canada)"), main=(6, 49), bonus=None, price=3, cur="$",
                         rule=T("6 numéros parmi 49, puis un numéro complémentaire tiré parmi les 43 restants ; billet à 3 $ (tirage principal)."),
                         ranks=[(6, None), (5, 1), (5, 0), (4, None), (3, None), (2, 1), (2, 0)], prizes=None),
    }


def _rank_prob(g, a, c):
    k, n = g["main"]
    tot_main = math.comb(n, k)
    if g["bonus"] is None:                      # Lotto 6/49: bonus number among the 43 others, matched by a ticket number
        if c is None:                           # the bonus number does not matter for this rank
            return Fraction(math.comb(k, a) * math.comb(n - k, k - a), tot_main)
        if c == 1:                              # one of the k - a other ticket numbers is the bonus
            return Fraction(math.comb(k, a) * math.comb(n - k - 1, k - a - 1), tot_main)
        return Fraction(math.comb(k, a) * math.comb(n - k - 1, k - a), tot_main)
    kb, nb = g["bonus"]
    pm = Fraction(math.comb(k, a) * math.comb(n - k, k - a), tot_main)
    pb = Fraction(math.comb(kb, c) * math.comb(nb - kb, kb - c), math.comb(nb, kb))
    return pm * pb


def _lottery(q, low, res):
    if not re.search(r"\bloto\b|\blotto\b|euro\s*millions?|powerball|mega\s*millions|\bloterie\b|\blottery\b", low):
        return False
    if re.search(r"\d+\s*(?:parmi|sur|among|out\s+of|of|from|de)\s+\d+", low):     # k numbers out of n: the counting answer
        return False
    games = _lotteries()
    if re.search(r"euro\s*millions?", low):
        key = "euromillions"
    elif re.search(r"powerball", low):
        key = "powerball"
    elif re.search(r"mega\s*millions", low):
        key = "megamillions"
    elif re.search(r"6\s*/\s*49|lotto\s+6|canad|qu[ée]bec|\blotto\b", low):
        key = "lotto649"
    elif re.search(r"\bloto\b", low):
        key = "loto"
    else:
        key = "powerball" if re.search(r"lottery", low) else "loto"
    g = games[key]
    probs = [_rank_prob(g, a, c) for a, c in g["ranks"]]
    jack = probs[0]
    any_prize = sum(probs)
    res.interpretation(rf"\text{{{g['name']}}}", g["name"])
    esp_q = bool(re.search(r"esp[ée]rance|expected\s+(?:value|gain|return)|\bev\b|gain\s+moyen|rentab|worth\s+(?:it|playing)|"
                           r"average\s+(?:win|return|gain)|taux\s+de\s+retour|payout", low))
    res.add(T("Probabilité de gagner le gros lot"), item(latex=rf"P = \frac{{1}}{{{jack.denominator}}} \approx {_num(jack)[0]}",
                                                         text=f"P = 1/{jack.denominator} ≈ {_num(jack)[1]}",
                                                         caption=T("une chance sur %(n)s par grille", n=jack.denominator)), primary=not esp_q)

    def combo(a, c):
        if g["bonus"] is None:
            return f"{a}" + (" + " + T("compl.") if c else "")

        return f"{a} + {c}"
    head = [_hd(T("bons numéros")), _hd(T("une chance sur"))]
    rows = [[combo(a, c), _fmt_dec(1 / p) if p else "—"] for (a, c), p in zip(g["ranks"], probs)]
    rows_t = [[combo(a, c), _fmt_dec(1 / p) if p else "—"] for (a, c), p in zip(g["ranks"], probs)]
    res.add(T("Rangs de gain"), item(latex=_array(head, rows, "c|r"), text=_rows_text([T("bons numéros"), T("une chance sur")], rows_t),
                                    caption=T("numéros + numéros spéciaux trouvés") if g["bonus"] else T("numéros trouvés (compl. : numéro complémentaire)")))
    res.add(T("Gagner quelque chose"), item(latex=rf"\frac{{1}}{{{_fmt_dec(1 / any_prize, 4)}}} \approx {_pct(any_prize)[0]}",
                                           text=f"1/{_fmt_dec(1 / any_prize, 4)} ≈ {_pct(any_prize)[1]}",
                                           caption=T("au moins le plus petit rang de gain")))
    mj = re.search(r"(?:jackpot|gros\s+lot|cagnotte)\s*(?:de\s+|of\s+|=\s*|à\s+|at\s+)?(\d[\d.,]*(?:\s*(?:milliards?|billions?|millions?|m\b|mds?))?)", low)
    J = _amount(mj.group(1)) if mj else None
    price = g["price"]
    cur = g["cur"]
    cur_tex = r"\$" if cur == "$" else r"\text{€}"
    be = price * jack.denominator
    bl, bt = _num(be, 4)
    if g["prizes"]:
        fixed = sum(p * v for p, v in zip(probs[1:], g["prizes"][1:]))
        fl, ft = _num(float(fixed), 4)
        lines = [item(latex=rf"\sum_{{\text{{{T('rangs fixes')}}}}} p_i\,g_i \approx {fl}\ {cur_tex}",
                      text=f"Σ p_i g_i ≈ {ft} {cur}", caption=T("valeur moyenne des gains fixes, par billet"))]
        if J:
            E = float(fixed) + J * float(jack) - price
            el, et = _num(E, 4)
            lines.append(item(latex=rf"E = {fl} + \frac{{{_num(J)[0]}}}{{{jack.denominator}}} - {price} \approx {el}\ {cur_tex}",
                              text=f"E = {ft} + {_num(J)[1]}/{jack.denominator} − {price} ≈ {et} {cur}",
                              caption=T("espérance de gain net par billet, avant impôts et sans partage du gros lot")))
        else:
            be = (price - float(fixed)) * jack.denominator
            bl, bt = _num(be, 4)
            lines.append(note(T("Espérance positive seulement si le gros lot dépasse environ %(b)s %(c)s (avant impôts et sans partage).", b=bt, c=cur)))
        res.add(T("Espérance de gain"), lines, primary=esp_q)
    elif J:
        E = J * float(jack) - price
        el, et = _num(E, 4)
        res.add(T("Espérance de gain"), item(latex=rf"E \geq \frac{{{_num(J)[0]}}}{{{jack.denominator}}} - {_num(price)[0]} \approx {el}\ {cur_tex}",
                                             text=f"E ≥ {_num(J)[1]}/{jack.denominator} − {_num(price)[1]} ≈ {et} {cur}",
                                             caption=T("gros lot seul ; les autres rangs, à répartition, ajoutent un peu ; sans partage du gros lot")),
                primary=esp_q)
    else:
        mr = re.search(r"(?:taux\s+de\s+retour|payout(?:\s+rate)?|trj)\s*(?:de\s+|of\s+|=\s*)?(\d+(?:[.,]\d+)?)\s*%", low)
        rate = float(mr.group(1).replace(",", ".")) / 100 if mr else 0.5
        if not 0 < rate <= 1:
            raise ParseError(T("Taux de retour entre 0 et 100 %."))
        E = (rate - 1) * price
        el, et = _num(E, 4)
        rl, rt = _pct(rate)
        res.add(T("Espérance de gain"), [
            item(latex=rf"E = r \times \text{{{T('mise')}}} - \text{{{T('mise')}}} = ({_num(rate)[0]} - 1) \times {_num(price)[0]} \approx {el}\ {cur_tex}",
                 text=f"E = r × {T('mise')} − {T('mise')} = ({_num(rate)[1]} − 1) × {_num(price)[1]} ≈ {et} {cur}",
                 caption=T("en moyenne sur les tirages, avec un taux de retour aux joueurs r = %(r)s", r=rt)),
            note(T("Les gains sont à répartition : la loterie reverse aux gagnants une part des mises, de l'ordre de la moitié "
                   "pour les grandes loteries (précisez « taux de retour 52 %% » pour une autre valeur). Chaque grille perd donc en "
                   "moyenne environ %(p)s de sa mise.", p=_pct(1 - rate)[1])),
            note(T("Le gros lot seul ne rembourse la mise en moyenne qu'au-delà d'environ %(b)s %(c)s (mise × %(n)s), sans partage.",
                   b=bt, c=cur, n=jack.denominator))], primary=esp_q)
    res.add(T("Règles utilisées"), note(g["rule"]))
    return True


# ================================================================== roulette and the martingale

_BETS = [  # (pattern, key, numbers covered, payout)
    (r"\bplein\b|num[ée]ro\s+plein|straight(?:\s+up)?|single\s+number|un\s+(?:seul\s+)?num[ée]ro", "plein", 1, 35),
    (r"\bcheval\b|\bsplit\b", "cheval", 2, 17),
    (r"transversale(?!\s+simple)|\bstreet\b|trio", "transversale", 3, 11),
    (r"\bcarr[ée]\b|\bcorner\b|\bsquare\b", "carre", 4, 8),
    (r"sixain|six[- ]line|double\s+street|transversale\s+simple", "sixain", 6, 5),
    (r"douzaine|dozen|colonne|column", "douzaine", 12, 2),
    (r"rouge|noir|\bpair\b|impair|manque|passe\b|\bred\b|\bblack\b|\beven\b|\bodd\b|\blow\b|\bhigh\b|chances?\s+simples?|even[- ]money", "simple", 18, 1),
]


def _bet_name(key):
    return {"plein": T("plein (1 numéro)"), "cheval": T("cheval (2 numéros)"), "transversale": T("transversale (3 numéros)"),
            "carre": T("carré (4 numéros)"), "sixain": T("sixain (6 numéros)"), "douzaine": T("douzaine ou colonne (12 numéros)"),
            "simple": T("chance simple (18 numéros)"), "basket": T("cinq numéros (0, 00, 1, 2, 3)")}[key]


def _roulette(q, low, res):
    mart = re.search(r"martingale", low)
    if re.search(r"russe|russian", low):
        return False
    if not (re.search(r"\broulette\b", low) or (mart and re.search(r"roulette|casino|pari|bet|mise|doubl|rouge|noir|red|black", low))):
        return False
    american = bool(re.search(r"am[ée]ricaine|american|double\s+z[ée]ro|double\s+zero|\b00\b", low))
    slots = 38 if american else 37
    kind = T("américaine (0 et 00)") if american else T("européenne (un seul 0)")
    if mart:
        return _martingale(low, res, slots, kind)
    bet = next(((k, c, pay) for pat, k, c, pay in _BETS if re.search(pat, low)), None)
    rows, rows_t = [], []
    for _, k, c, pay in _BETS:
        p = Fraction(c, slots)
        ev = (pay + 1) * p - 1
        rows.append([_hd(_bet_name(k)), f"{pay}:1", _ft(p), _pct(ev, 3)[0]])
        rows_t.append([_bet_name(k), f"{pay}:1", _fx(p), _pct(ev, 3)[1]])
    if american:
        p = Fraction(5, 38)
        ev = 7 * p - 1
        rows.append([_hd(_bet_name("basket")), "6:1", _ft(p), _pct(ev, 3)[0]])
        rows_t.append([_bet_name("basket"), "6:1", _fx(p), _pct(ev, 3)[1]])
    head = [_hd(T("pari")), _hd(T("paie")), _hd(T("gagne")), _hd(T("espérance"))]
    table = item(latex=_array(head, rows, "l|rrr"), text=_rows_text([T("pari"), T("paie"), T("gagne"), T("espérance")], rows_t),
                 caption=T("espérance par unité misée"))
    short = [k for _, k, _, _ in _BETS] + (["basket"] if american else [])
    table["narrow"] = _array([_hd(T("pari")), _hd(T("paie")), _hd(T("espérance"))],
                             [[_hd(_bet_name(k).split(" (")[0]), r[1], r[3]] for k, r in zip(short, rows)], "l|rr")
    if bet:
        k, c, pay = bet
        p = Fraction(c, slots)
        ev = (pay + 1) * p - 1
        res.interpretation(T(r"\text{roulette %(k)s : %(b)s}", k=kind, b=_bet_name(k)), T("roulette %(k)s : %(b)s", k=kind, b=_bet_name(k)))
        res.add(T("Probabilité de gagner"), _prob_item(p, caption=T("%(c)s cases sur %(n)s ; paie %(pay)s pour 1", c=c, n=slots, pay=pay)), primary=True)
        el, et = _pct(ev, 4)
        res.add(T("Espérance par unité misée"), item(latex=rf"E = {pay + 1} \times {_ft(p)} - 1 = {_ft(ev)} \approx {el}",
                                                    text=f"E = {pay + 1} × {_fx(p)} − 1 = {_fx(ev)} ≈ {et}"))
    else:
        res.interpretation(T(r"\text{roulette %(k)s}", k=kind), T("roulette %(k)s", k=kind))
        ev = Fraction(-1, 37) if not american else Fraction(-2, 38)
        el, et = _pct(ev, 4)
        res.add(T("Avantage de la maison"), item(latex=rf"{_ft(-ev)} \approx {_pct(-ev, 4)[0]}", text=f"{_fx(-ev)} ≈ {_pct(-ev, 4)[1]}",
                                                 caption=T("perte moyenne par unité misée, la même pour tous les paris") if not american else
                                                 T("perte moyenne par unité misée, pour tous les paris sauf le pari à cinq numéros (7/38)")),
                primary=True)
    res.add(T("Paris"), table)
    if not american:
        res.add(T("Remarque"), note(T("Avec la règle « la partage » (ou « en prison »), une chance simple ne perd que la moitié de la mise "
                                      "quand le 0 sort : l'avantage de la maison tombe à 1/74 ≈ 1,35 %.")))
    return True


def _martingale(low, res, slots, kind):
    low = _decimal_commas(low)
    mb = re.search(r"(?:mise|stake|bet|unit[ée]?)\s*(?:de\s+base\s*|initiale\s*|de\s+départ\s*|initial\s*|base\s*)?(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)", low)
    mB = re.search(r"(?:capital|bankroll|fortune|budget|bank)\s*(?:de\s+|of\s+|=\s*)?(\d+(?:\.\d+)?)", low)
    mn = re.search(r"(\d+)\s*(?:tours|coups|spins|parties|rounds|mises|bets|lancers|plays)", low)
    b = float(mb.group(1)) if mb else 1.0
    B = float(mB.group(1)) if mB else 1023 * b
    if b <= 0 or B < b:
        raise ParseError(T("Il faut une mise de base positive et un capital au moins égal à la mise."))
    k = int(math.floor(math.log2(B / b + 1) + 1e-12))
    L = Fraction(slots - 18, slots)
    ruin_series = L ** k
    loss = b * (2 ** k - 1)
    ev = b * (1 - float(ruin_series)) - loss * float(ruin_series)
    res.interpretation(T(r"\text{martingale à la roulette %(k)s : mise %(b)s, capital %(c)s}", k=kind, b=_fmt_dec(b), c=_fmt_dec(B)),
                       T("martingale à la roulette %(k)s : mise %(b)s, capital %(c)s", k=kind, b=_fmt_dec(b), c=_fmt_dec(B)))
    n = int(mn.group(1)) if mn else None
    if n is not None:
        if not 1 <= n <= 10 ** 6:
            raise ParseError(T("Entre 1 et 1000000 tours."))
        # probability of a run of k losses within n spins
        Lf = float(L)
        dist = [0.0] * k
        dist[0] = 1.0
        ruined = 0.0
        for _ in range(n):
            new = [0.0] * k
            for j, pj in enumerate(dist):
                if not pj:
                    continue
                new[0] += pj * (1 - Lf)
                if j + 1 == k:
                    ruined += pj * Lf
                else:
                    new[j + 1] += pj * Lf
            dist = new
        rl, rt = _pct(ruined, 4)
        res.add(T("Probabilité de ruine en %(n)s tours", n=n), item(latex=rl, text=rt,
                                                                   caption=T("au moins %(k)s pertes de suite pendant %(n)s tours", k=k, n=n)),
                primary=True)
    res.add(T("Une série"), [
        item(latex=rf"P(\text{{{T('perdre')}}}\ {k}\ \text{{{T('fois de suite')}}}) = \left({_ft(L)}\right)^{{{k}}} \approx {_num(ruin_series, 4)[0]}",
             text=f"P = ({_fx(L)})^{k} ≈ {_num(ruin_series, 4)[1]}",
             caption=T("le capital permet %(k)s mises doublées : %(b)s, %(b2)s, …, %(bk)s", k=k, b=_fmt_dec(b), b2=_fmt_dec(2 * b),
                       bk=_fmt_dec(b * 2 ** (k - 1)))),
        item(latex=rf"E = {_fmt_dec(b)}\,(1 - P) - {_fmt_dec(loss)}\,P \approx {_num(ev, 4)[0]}",
             text=f"E = {_fmt_dec(b)} (1 − P) − {_fmt_dec(loss)} P ≈ {_num(ev, 4)[1]}",
             caption=T("gain moyen d'une série (jusqu'au premier gain ou à la ruine) : négatif"))],
            primary=n is None)
    res.add(T("Principe"), note(T("Sur une chance simple, on double la mise après chaque perte et on revient à la mise de base après un gain : "
                                  "chaque série gagne une mise de base, sauf la série perdante, qui coûte tout ce qui a été misé. "
                                  "L'espérance reste celle de la roulette.")))
    if not re.search(r"(?:capital|bankroll|fortune|budget|bank)\s*(?:de\s+|of\s+|=\s*)?\d", low):
        res.add(T("Hypothèse"), note(T("Capital de 1023 mises de base par défaut (10 pertes de suite).")))
    return True


# ================================================================== Elo

def _elo(q, low, res):
    if not re.search(r"\belo\b", low):
        return False
    low = _decimal_commas(low)
    mk = re.search(r"\bk\s*=\s*(\d+(?:\.\d+)?)", low)
    K = float(mk.group(1)) if mk else None
    body = re.sub(r"\bk\s*=\s*\d+(?:\.\d+)?", " ", low)
    mdiff = re.search(r"(?:[ée]cart|diff[ée]rence|difference|gap)\s*(?:de\s+|of\s+)?(\d+)", body)
    ratings = [int(x) for x in re.findall(r"(?<![\d.])(\d{3,4})(?![\d.])", body) if 100 <= int(x) <= 3500]
    if mdiff and len(ratings) < 2:
        d = int(mdiff.group(1))
        E = 1 / (1 + 10 ** (-d / 400))
        res.interpretation(T(r"\text{Elo : écart de %(d)s points}", d=d), T("Elo : écart de %(d)s points", d=d))
        res.add(T("Score attendu du mieux classé"), item(latex=rf"E = \frac{{1}}{{1 + 10^{{-{d}/400}}}} \approx {_num(E, 4)[0]}",
                                                         text=f"E = 1/(1 + 10^(−{d}/400)) ≈ {_num(E, 4)[1]}"), primary=True)
        return True
    if len(ratings) < 2:
        res.interpretation(T(r"\text{classement Elo}"), T("classement Elo"))
        res.add(T("Score attendu"), item(latex=r"E_A = \frac{1}{1 + 10^{(R_B - R_A)/400}},\qquad R'_A = R_A + K\,(S_A - E_A)",
                                         text="E_A = 1/(1 + 10^((R_B − R_A)/400)), R'_A = R_A + K (S_A − E_A)"), primary=True)
        res.add(T("Exemple"), note(T("« Elo 1500 contre 1700 victoire k = 32 »")))
        return True
    ra, rb = ratings[0], ratings[1]
    S = None
    if re.search(r"victoire|gagne|\bwins?\b|\bwon\b|\bbat\b|beats?|1\s*-\s*0\b", body):
        S = 1.0
    elif re.search(r"\bnul(?:le)?\b|\bdraw|remise?\b|½|1/2\s*-\s*1/2", body):
        S = 0.5
    elif re.search(r"d[ée]faite|perd|\blos[est]\b|\bloses\b|0\s*-\s*1\b", body):
        S = 0.0
    Ea = 1 / (1 + 10 ** ((rb - ra) / 400))
    res.interpretation(T(r"\text{Elo : A = %(a)s contre B = %(b)s}", a=ra, b=rb), T("Elo : A = %(a)s contre B = %(b)s", a=ra, b=rb))
    el, et = _num(Ea, 4)
    res.add(T("Score attendu de A"), item(latex=rf"E_A = \frac{{1}}{{1 + 10^{{({rb} - {ra})/400}}}} \approx {el}",
                                          text=f"E_A = 1/(1 + 10^(({rb} − {ra})/400)) ≈ {et}",
                                          caption=T("score moyen par partie (victoire 1, nulle 1/2, défaite 0) ; B : %(e)s", e=_num(1 - Ea, 4)[1])),
            primary=S is None)
    if S is not None:
        assumed = K is None
        if assumed:
            K = 20.0
        na = ra + K * (S - Ea)
        nb = rb + K * ((1 - S) - (1 - Ea))
        res.add(T("Nouveaux classements"), [
            item(latex=rf"R'_A = {ra} + {_fmt_dec(K)} \times ({_fmt_dec(S)} - {_num(Ea, 4)[0]}) \approx {na:.1f}",
                 text=f"R'_A = {ra} + {_fmt_dec(K)} × ({_fmt_dec(S)} − {_num(Ea, 4)[1]}) ≈ {na:.1f}"),
            item(latex=rf"R'_B = {rb} + {_fmt_dec(K)} \times ({_fmt_dec(1 - S)} - {_num(1 - Ea, 4)[0]}) \approx {nb:.1f}",
                 text=f"R'_B = {rb} + {_fmt_dec(K)} × ({_fmt_dec(1 - S)} − {_num(1 - Ea, 4)[1]}) ≈ {nb:.1f}")], primary=True)
        if assumed:
            res.add(T("Hypothèse"), note(T("K = 20 par défaut (FIDE : 40 pour un nouveau joueur, 20 en dessous de 2400, 10 au-dessus).")))
    return True


# ================================================================== Nim and Marienbad

def _nim_losing(heaps, misere):
    """True when the player to move loses (P-position)."""
    if misere and all(h <= 1 for h in heaps):
        return sum(heaps) % 2 == 1
    x = 0
    for h in heaps:
        x ^= h
    return x == 0


def _nim(q, low, res):
    marienbad = bool(re.search(r"marienbad", low))
    if not (marienbad or re.search(r"\bnim\b|somme\s+de\s+nim|nim[- ]sum|jeu\s+de\s+nim|game\s+of\s+nim", low)):
        return False
    heaps = [int(x) for x in re.findall(r"(?<![\d.])\d+(?![\d.])", low)]
    misere = bool(re.search(r"mis[eè]re|qui\s+prend\s+(?:la|le)\s+derni[eè]re?\s+(?:allumette\s+|objet\s+)?perd|"
                            r"derni[eè]re?\s+(?:allumette\s+)?perd|last\s+(?:stick|match|object|one|token)\s+loses|"
                            r"(?:taking|takes)\s+the\s+last\s+.*loses", low))
    normal_said = bool(re.search(r"normal|qui\s+prend\s+(?:la|le)\s+derni[eè]re?\s+.*gagne|last\s+.*wins", low))
    if marienbad and not heaps:
        heaps = [1, 3, 5, 7]
    if marienbad and not normal_said:
        misere = True
    if not heaps:
        res.interpretation(T(r"\text{jeu de Nim}"), T("jeu de Nim"))
        res.add(T("Stratégie"), note(T("Écrire la taille des tas en binaire et faire le « ou exclusif » (somme de Nim) : le joueur "
                                       "qui doit jouer perd si elle vaut 0 (théorème de Bouton), sinon il gagne en ramenant la somme à 0. "
                                       "Par ex. « nim 3 4 5 ».")), primary=True)
        return True
    if len(heaps) > 30 or max(heaps) > 10 ** 9:
        raise ParseError(T("Au plus 30 tas d'au plus 10^9 objets."))
    x = 0
    for h in heaps:
        x ^= h
    losing = _nim_losing(heaps, misere)
    moves = []
    for i, h in enumerate(heaps):
        for s in sorted({h ^ x, 0, 1}):
            if s < h:
                after = heaps[:i] + [s] + heaps[i + 1:]
                if _nim_losing(after, misere):
                    moves.append((i, h, s))
    shown = " ".join(map(str, heaps))
    title = T("jeu de Marienbad") if marienbad else T("jeu de Nim")
    rule = T("le joueur qui prend le dernier objet perd") if misere else T("le joueur qui prend le dernier objet gagne")
    res.interpretation(T(r"\text{%(t)s : tas %(h)s (%(r)s)}", t=title, h=shown, r=rule), T("%(t)s : tas %(h)s (%(r)s)", t=title, h=shown, r=rule))
    if losing:
        res.add(T("Position"), note(T("Position perdante pour le joueur qui doit jouer : quoi qu'il fasse, l'adversaire peut gagner.")), primary=True)
    else:
        lines = [T("retirer %(k)s du tas %(i)s (%(h)s → %(s)s)", k=h - s, i=i + 1, h=h, s=s) for i, h, s in moves[:6]]
        res.add(T("Coup gagnant"), note(pick(" ; ", "; ").join(lines)), primary=True)
    w = max(heaps).bit_length() or 1
    head = [_hd(T("tas")), _hd(T("taille")), _hd(T("binaire"))]
    rows = [[str(i + 1), str(h), format(h, f"0{w}b")] for i, h in enumerate(heaps)] + [[r"\oplus", str(x), format(x, f"0{w}b")]]
    res.add(T("Somme de Nim"), item(latex=_array(head, rows, "c|rr"), text=f"{' ⊕ '.join(map(str, heaps))} = {x}",
                                    caption=T("« ou exclusif » des tailles, chiffre binaire par chiffre binaire")))
    if misere:
        res.add(T("Règle « misère »"), note(T("On joue comme au Nim normal (ramener la somme de Nim à 0), sauf quand le coup laisserait "
                                              "des tas d'au plus 1 objet : on laisse alors un nombre impair de tas de 1.")))
    else:
        res.add(T("Théorème de Bouton"), note(T("Le joueur qui doit jouer perd exactement quand la somme de Nim vaut 0 ; sinon, un coup "
                                               "la ramène à 0.")))
    if marienbad:
        res.add(T("Le jeu"), note(T("Variante du Nim popularisée par le film « L'Année dernière à Marienbad » (1961) : 4 rangées "
                                    "de 1, 3, 5 et 7 allumettes, et celui qui prend la dernière perd.")))
    return True


# ================================================================== named 2 x 2 games (without the word Nash)

_GAME_NAMES = r"dilemme\s+du\s+prisonnier|prisoner'?s'?\s+dilemma|bataille\s+des\s+sexes|battle\s+of\s+the\s+sexes|" \
              r"poule\s+mouill[eé]e|jeu\s+du\s+chicken|game\s+of\s+chicken|\bchicken\s+game"


def _named_games(q, low, res):
    if not re.search(_GAME_NAMES, low) or re.search(r"nash", low):
        return False
    from .operations import _nash
    if not _nash(q + " nash", res):
        return False
    return True


# ================================================================== Rubik's cube

def _rubik(q, low, res):
    if not re.search(r"rubik|rubix|pocket\s+cube|mini[- ]?cube|cube\s+magique|revenge\s+cube|rubik'?s?\s+revenge", low):
        return False
    m = re.search(r"\b([234])\s*[x×*]\s*\1(?:\s*[x×*]\s*\1)?\b", low)
    n = int(m.group(1)) if m else (2 if re.search(r"pocket|mini", low) else 4 if re.search(r"revenge", low) else 3)
    f = math.factorial
    if n == 2:
        N = f(7) * 3 ** 6
        lat = r"7! \times 3^6"
        god = T("11 demi-tours ou quarts de tour, 14 quarts de tour")
    elif n == 3:
        N = f(8) * 3 ** 7 * f(12) * 2 ** 10
        lat = r"\frac{8! \times 3^8 \times 12! \times 2^{12}}{12} = 8! \times 3^7 \times 12! \times 2^{10}"
        god = T("20 mouvements (demi-tours comptés comme un mouvement, 2010) ; 26 en quarts de tour (2014)")
    else:
        N = f(8) * 3 ** 7 * f(24) * f(24) // (f(4) ** 6) // 24
        lat = r"\frac{8! \times 3^7 \times (24!)^2}{(4!)^6 \times 24}"
        god = None
    nl, nt = _num(N, 6)
    res.interpretation(T(r"\text{Rubik's cube %(n)s × %(n)s × %(n)s : nombre de positions}", n=n),
                       T("Rubik's cube %(n)s × %(n)s × %(n)s : nombre de positions", n=n))
    it = item(latex=rf"{N} \approx {nl}" if N >= 10 ** 9 else str(N), text=f"{N} ≈ {nt}" if N >= 10 ** 9 else str(N),
              caption=T("positions accessibles depuis le cube résolu"))
    if len(str(N)) > 16:
        it["narrow"] = rf"N \approx {nl}"
    res.add(T("Nombre de positions"), it, primary=True)
    expl = {2: T("7 coins placés par rapport au huitième (7!), orientations libres de 6 d'entre eux (3^6)."),
            3: T("8 coins (8!) et 12 arêtes (12!), orientations 3^8 et 2^12 ; on divise par 12 : une seule orientation sur 3 des coins, "
                 "une sur 2 des arêtes et une parité sur 2 des permutations sont accessibles."),
            4: T("8 coins (8! × 3^7), 24 arêtes (24!) et 24 centres en 6 groupes de 4 identiques (24!/(4!)^6) ; on divise par 24 : "
                 "sans centre fixe, les 24 orientations du cube entier donnent la même position.")}[n]
    txt = {2: "7! × 3^6", 3: "8! × 3^8 × 12! × 2^12 / 12 = 8! × 3^7 × 12! × 2^10", 4: "8! × 3^7 × (24!)^2 / ((4!)^6 × 24)"}[n]
    res.add(T("Formule"), [item(latex=lat, text=txt), note(expl)])
    if god:
        res.add(T("Nombre de Dieu"), note(T("Toute position se résout en au plus %(g)s.", g=god)))
    return True


# ================================================================== the Shannon number

def _shannon(q, low, res):
    if not re.search(r"nombre\s+de\s+shannon|shannon'?s?\s+number|(?:parties|positions)\s+(?:possibles?\s+)?(?:aux|d'|des)\s*[ée]checs|"
                     r"possible\s+(?:chess\s+)?(?:games|positions)\s+(?:in|of)\s+chess|chess\s+(?:game[- ]tree|positions)|"
                     r"(?:nombre|number)\s+(?:de\s+|of\s+)?(?:parties|positions|games)\s+(?:d'|aux\s+|of\s+)?(?:[ée]checs|chess)|"
                     r"[ée]checs.*(?:shannon|nombre\s+de\s+parties)|chess.*shannon", low):
        return False
    res.interpretation(T(r"\text{nombre de Shannon (échecs)}"), T("nombre de Shannon (échecs)"))
    res.add(T("Nombre de Shannon"), item(latex=r"\approx 10^{120}", text="≈ 10^120",
                                         caption=T("estimation de la complexité de l'arbre du jeu d'échecs (Shannon, 1950)")), primary=True)
    res.add(T("Estimation"), item(latex=r"\left(10^3\right)^{40} = 10^{120}", text="(10^3)^40 = 10^120",
                                  caption=T("environ 10^3 suites possibles pour un coup de chaque joueur, sur une partie typique de 40 coups")))
    res.add(T("Positions"), note(T("Shannon estimait le nombre de positions à environ 10^43 ; le nombre de positions légales est "
                                   "d'environ 4,8 × 10^44 (Tromp, 2022).")))
    return True


_SUBS = (_kelly, _monty_hall, _petersburg, _ruin, _craps, _yahtzee, _bridge, _lottery, _roulette, _elo, _nim,
         _named_games, _rubik, _shannon, _odds)


def handle_gambling(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
