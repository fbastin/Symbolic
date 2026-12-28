"""Round 27 (part B): phrasings of probability, card games, statistical tests, quantiles, passwords, salaries,
finance and prices.

Some queries are rewritten into a phrasing another handler already answers (« test t de 5, 6, 7 contre 8, 9, 10 » →
« test t à deux échantillons 5, 6, 7 contre 8, 9, 10 »); the others are answered here: number of k sixes with n dice,
coin toss and random number (the probability model: answers are deterministic), password combinations and entropy,
hourly and monthly pay, the rule of 72, cumulative inflation, return net of tax, break-even point from the unit margin,
selling price from a margin rate, multiplier coefficient, equivalent rates between periods, currency conversion at a
given rate, Mayer's line and histograms."""

from __future__ import annotations

import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note, tex

_NUM = r"(\d+(?:[.,]\d+)?)"
_AMT = r"(\d{1,3}(?:[  ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
_LIST = r"(-?\d+(?:[.,]\d+)?(?:\s*[,;]\s*-?\d+(?:[.,]\d+)?)+)"
_W = r"(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|a|one|two|three|four|five|six|seven|eight|nine|ten)"
_WORDS = {"un": 1, "une": 1, "a": 1, "one": 1, "deux": 2, "two": 2, "trois": 3, "three": 3, "quatre": 4, "four": 4, "cinq": 5,
          "five": 5, "six": 6, "sept": 7, "seven": 7, "huit": 8, "eight": 8, "neuf": 9, "nine": 9, "dix": 10, "ten": 10}


def _f(s):
    """« 10 000 », « 0,92 » -> float."""
    return float(re.sub(r"[  ]", "", s).replace(",", "."))


def _count(s):
    return int(s) if s.isdigit() else _WORDS.get(s)


def _g(x, d=6):
    """A float with ``d`` significant digits, without an exponent for ordinary sizes."""
    x = float(x)
    if x == 0:
        return "0"
    if 1e-4 <= abs(x) < 1e15 and "e" not in f"{x:.{d}g}":
        return f"{x:.{d}g}"
    m, e = f"{x:.{d - 1}e}".split("e")
    return f"{m.rstrip('0').rstrip('.')}×10^{int(e)}"


def _gtex(x, d=6):
    return re.sub(r"×10\^(-?\d+)", r" \\times 10^{\1}", _g(x, d))


def _pct(x, d=4):
    """0.125 -> « 12.5 % » (rate given as a fraction)."""
    return f"{float(x) * 100:.{d}g} %"


def _pctex(x, d=4):
    return f"{float(x) * 100:.{d}g}" + r"\,\%"


def _money(v, cur=""):
    from .everyday import _money_t
    return _money_t(v, cur)


def _moneytex(v, cur=""):
    from .everyday import _money_t
    return _money_t(v, cur, True)


def _cur(t):
    from .everyday import _cur as cur
    return cur(t)


def _dispatch(q2, res):
    """Answer ``q2`` with the other handlers, in their usual order."""
    from .common import HANDLERS
    for h in HANDLERS:
        if h is handle_round27b:
            continue
        if h(q2, res):
            return True
    return False


# ================================================================== rewrites into phrasings already understood

_FACES = {"six": 6, "sixes": 6, "6": 6, "6s": 6, "as": 1, "ones": 1, "1": 1, "cinq": 5, "fives": 5, "5": 5, "quatre": 4, "fours": 4, "4": 4,
          "trois": 3, "threes": 3, "3": 3, "deux": 2, "twos": 2, "2": 2}
_POKER_FR = r"full|quinte\s+flush\s+royale|quinte\s+flush|carr[eé]|brelan|double\s+paire"
_POKER_EN = r"full\s+house|royal\s+flush|straight\s+flush|four\s+of\s+a\s+kind|three\s+of\s+a\s+kind|two\s+pairs?"


def _rewrite_dice(low):
    m = re.fullmatch(r"(?:la\s+)?probabilit[eé]\s+(?:d'obtenir|d'avoir|de\s+faire|de\s+tirer)\s+(?:(exactement|au\s+moins|au\s+plus)\s+)?" + _W
                     + r"\s+(six|as|cinq|quatre|trois|deux|[1-6])\s+(?:avec|en\s+lan[cç]ant|sur|en\s+jetant)\s+" + _W + r"\s+d[ée]s", low)
    fr = True
    if not m:
        m = re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:getting\s+|rolling\s+|throwing\s+)?(?:(exactly|at\s+least|at\s+most)\s+)?" + _W
                         + r"\s+(sixes|ones|fives|fours|threes|twos|[1-6]s)\s+(?:with|when\s+rolling|rolling|on|from)\s+" + _W + r"\s+dice", low)
        fr = False
    if m:
        cond, k, face, n = m.group(1), _count(m.group(2)), m.group(3), _count(m.group(4))
    else:
        m = (re.fullmatch(r"(?:la\s+)?probabilit[eé]\s+(?:d'obtenir\s+|d'avoir\s+|de\s+faire\s+)?(?:un\s+|d'un\s+)?double\s+(six|as|cinq|quatre|trois|deux)(?:\s+avec\s+(?:deux|2)\s+d[ée]s)?", low)
             or re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:getting\s+|rolling\s+)?(?:a\s+)?double\s+(six|one|five|four|three|two)(?:\s+with\s+(?:two|2)\s+dice)?", low))
        if not m:
            return None
        fr = not low.startswith(("the ", "probability"))
        cond, k, n = None, 2, 2
        face = {"one": "ones", "five": "fives", "four": "fours", "three": "threes", "two": "twos"}.get(m.group(1), m.group(1))
        if not fr and face == "six":
            face = "sixes"
    if not k or not n or k > n or n > 2000 or (k == 1 and cond in ("au moins", "at least")):    # « au moins un 6 en lançant 4 dés »: understood as written
        return None
    if fr:
        q2 = f"probabilité d'obtenir {cond or 'exactement'} {k} {face} en {n} lancers"
    else:
        q2 = f"probability of {cond or 'exactly'} {k} {face.rstrip('s') if face[0].isdigit() else face} in {n} rolls"
    v = _FACES.get(face, _FACES.get(face.rstrip("s"), 6))
    extra = T("Lancer %(n)s dés revient à faire %(n)s lancers indépendants d'un dé équilibré.", n=n)
    if (cond in (None, "exactement", "exactly")) and k == n:
        extra += " " + T("Tous les dés donnent %(v)s : probabilité (1/6)^%(n)s, la même que celle d'une somme égale à %(s)s.", v=v, n=n, s=v * n)
    return q2, extra


def _rewrite(t, low):
    """(new query, extra note or None) or None."""
    rw = _rewrite_dice(low)
    if rw:
        return rw
    # boys and girls among n children
    m = (re.fullmatch(r"(?:la\s+)?probabilit[eé]\s+d'(?:avoir|obtenir)\s+(?:(exactement|au\s+moins|au\s+plus|plus\s+de|moins\s+de)\s+)?(\d+)\s+(filles?|gar[cç]ons?)\s+"
                      r"(?:sur|parmi|pour|dans\s+une\s+famille\s+de)\s+(\d+)\s+enfants", low)
         or re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:having\s+|getting\s+)?(?:(exactly|at\s+least|at\s+most|more\s+than|fewer\s+than|less\s+than)\s+)?(\d+)\s+(girls?|boys?)\s+"
                         r"(?:in|among|out\s+of|with|in\s+a\s+family\s+of)\s+(\d+)\s+children", low))
    if m:
        cond, k, n = m.group(1), int(m.group(2)), int(m.group(4))
        if not 0 <= k <= n <= 1000:
            return None
        if cond in (None, "exactement", "exactly"):
            if re.match(r"(?:la\s+)?probabilit[eé]\s+d'avoir|(?:the\s+)?probability\s+of\s+(?:having\s+)?(?:exactly\s+)?\d", low):
                return None                     # already understood as written
            return (f"probabilité d'avoir {k} {m.group(3)} sur {n} enfants" if re.match(r"(?:la\s+)?probabilit[eé]", low)
                    else f"probability of {k} {m.group(3)} in {n} children"), None
        op = {"au moins": ">=", "at least": ">=", "au plus": "<=", "at most": "<=", "plus de": ">", "more than": ">",
              "moins de": "<", "fewer than": "<", "less than": "<"}.get(re.sub(r"\s+", " ", cond or ""), "=")
        return f"X ~ B({n}, 1/2) P(X {op} {k})", T("X compte les %(w)s sur %(n)s enfants : loi binomiale B(%(n)s, 1/2), naissances indépendantes, fille et garçon équiprobables.",
                                                   w=T("filles") if m.group(3).startswith(("fille", "girl")) else T("garçons"), n=n)
    # poker hands named without the word poker
    m = re.fullmatch(r"(?:la\s+)?probabilit[eé]\s+(?:d'(?:avoir|obtenir)\s+)?d?'?(?:un|une)\s+(" + _POKER_FR + r")(?:\s+(?:au|en)\s+poker)?", low)
    if m and not re.fullmatch(r"(?:la\s+)?probabilit[eé]\s+d'(?:un|une)\s+.+\s+au\s+poker", low):
        return f"probabilité d'{'une' if m.group(1).startswith(('quinte', 'double')) else 'un'} {m.group(1)} au poker", None
    m = re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:getting\s+|being\s+dealt\s+)?(?:a\s+)?(" + _POKER_EN + r")(?:\s+in\s+poker)?", low)
    if m and not re.fullmatch(r"(?:the\s+)?probability\s+of\s+(?:a\s+)?(?:" + _POKER_EN + r")\s+in\s+poker", low):
        return f"probability of a {m.group(1)} in poker", None
    # two-sample t test
    m = re.fullmatch(r"(?:le\s+)?test\s+(?:t|de\s+student)(?:\s+de\s+student)?\s+(?:de\s+|sur\s+|pour\s+|entre\s+)?" + _LIST + r"\s+(?:contre|et|vs\.?|versus|;)\s+" + _LIST, low)
    if m:
        return f"test t à deux échantillons {m.group(1)} contre {m.group(2)}", None
    m = re.fullmatch(r"(?:the\s+)?(?:student'?s\s+)?t[- ]?test\s+(?:of\s+|on\s+|for\s+|between\s+)?" + _LIST + r"\s+(?:vs\.?|versus|against|and|;)\s+" + _LIST, low)
    if m:
        return f"two-sample t test {m.group(1)} vs {m.group(2)}", None
    # proportion test against a plain value
    m = re.fullmatch(r"(?:le\s+)?test\s+(?:de\s+conformit[eé]\s+)?(?:d'une\s+|de\s+(?:la\s+)?)?proportion\s+(\d+)\s+(?:succ[eè]s\s+)?(?:sur|/)\s*(\d+)\s*,?\s*(?:contre|avec|pour)\s+" + _NUM, low)
    if m:
        return f"test de proportion {m.group(1)} sur {m.group(2)} contre p0 = {m.group(3)}", None
    m = re.fullmatch(r"(?:the\s+)?(?:one[- ]proportion\s+z[- ]?test|proportion\s+(?:z[- ]?)?test)\s+(\d+)\s+(?:successes\s+)?(?:out\s+of|/|of)\s*(\d+)\s*,?\s*(?:against|vs\.?|versus|with)\s+" + _NUM, low)
    if m:
        return f"one proportion z test {m.group(1)} out of {m.group(2)} p0 = {m.group(3)}", None
    # p-value of a statistic written without « de » / "of"
    m = re.fullmatch(r"(?:la\s+)?(?:p[- ]valeur|valeur[- ]p|p[- ]value)\s+((?:z|t|khi|chi|χ)[^=]{0,12}=.+)", low)
    if m:
        return (f"p-valeur de {m.group(1)}" if re.match(r"(?:la\s+)?(?:p[- ]valeur|valeur)", low) else f"p-value of {m.group(1)}"), None
    # quantile of Student's t, the distribution first
    m = re.fullmatch(r"(?:la\s+)?loi\s+(?:de\s+student|t)\s+(?:[aà]\s+)?(\d+)\s*(?:ddl|degr[eé]s?\s+de\s+libert[eé])\s*,?\s*(?:le\s+)?quantile\s+(?:d'ordre\s+)?" + _NUM, low)
    if m:
        return f"quantile {m.group(2)} loi de Student {m.group(1)} ddl", None
    m = re.fullmatch(r"(?:the\s+)?(?:student'?s?\s+)?t[- ]?distribution\s+(?:with\s+)?(\d+)\s*(?:df|d\.f\.|degrees\s+of\s+freedom)\s*,?\s*(?:the\s+)?quantile\s+" + _NUM, low)
    if m:
        return f"{m.group(2)} quantile of t distribution with {m.group(1)} degrees of freedom", None
    # sample size for a margin of error
    m = re.fullmatch(r"(?:la\s+)?taille\s+(?:minimale\s+)?(?:d'|de\s+l')[eé]chantillon\s+(?:pour\s+une\s+)?marge(?:\s+d'erreur)?\s+(?:de\s+)?(\d+(?:[.,]\d+)?\s*%?)"
                     r"(?:\s*,?\s*(?:(?:avec\s+une\s+|au\s+niveau\s+de\s+|niveau\s+de\s+)?confiance\s+(?:de\s+)?|[aà]\s+)(\d+(?:[.,]\d+)?)\s*%)?", low)
    if m and not re.search(r"pour\s+une\s+marge\s+d'erreur\s+de", low):        # else understood as written
        return f"taille d'échantillon pour une marge d'erreur de {m.group(1)}, confiance {m.group(2) or 95} %", None
    m = re.fullmatch(r"(?:the\s+)?(?:minimum\s+)?sample\s+size\s+(?:for\s+)?(?:a\s+)?margin(?:\s+of\s+error)?\s+(?:of\s+)?(\d+(?:\.\d+)?\s*%?)"
                     r"(?:\s*,?\s*(?:(?:at\s+)?(?:a\s+)?confidence(?:\s+level)?\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*%|(?:at\s+)?(\d+(?:\.\d+)?)\s*%\s+confidence))?", low)
    if m and not re.match(r"(?:the\s+)?(?:minimum\s+)?sample\s+size\s+for\s+(?:a\s+)?margin\s+of\s+error", low):
        return f"sample size for margin of error {m.group(1)} confidence {m.group(2) or m.group(3) or 95}%", None
    # urn: drawing without (or with) replacement
    col = r"(rouges?|bleues?|blanches?|noires?|vertes?|jaunes?)"
    m = re.fullmatch(r"(?:(?:le|un)\s+)?tirage\s+(sans|avec)\s+remise\s+(?:de\s+)?(\d+)\s+boules?\s+(?:" + col + r"|dont\s+(\d+)\s+" + col + r")\s+"
                     r"(?:parmi|dans|d'une\s+urne\s+de|dans\s+une\s+urne\s+(?:de|contenant))\s+(.+)", low)
    if m:
        n = m.group(2)
        k, c = (m.group(4), m.group(5)) if m.group(4) else (n, m.group(3))
        comp = re.sub(r"^(?:une\s+urne\s+(?:de|contenant)\s+)", "", m.group(6))
        return f"tirer {n} boules {m.group(1)} remise d'une urne de {comp}, probabilité de {k} {c}", None
    # salary
    m = re.fullmatch(r"(?:le\s+)?salaire\s+annuel\s+(?:pour\s+|de\s+|d'un\s+salaire\s+de\s+)?" + _AMT + r"\s*(€|euros?)?\s+(?:brut\s+|net\s+)?(?:par\s+mois|mensuels?)", low)
    if m:
        return f"{re.sub(r'[  ]', '', m.group(1))}{' €' if m.group(2) else ''} par mois en annuel", None
    m = re.fullmatch(r"(?:the\s+)?(?:annual|yearly)\s+(?:salary|pay|income)\s+(?:for\s+|of\s+|from\s+)?[$€£]?" + _AMT + r"\s*(?:€|\$|£|dollars?|euros?)?\s+(?:a|per)\s+month", low)
    if m:
        return f"{m.group(1).replace(',', '')} per month in annual", None
    # doubling a capital
    m = re.fullmatch(r"(?:en\s+combien\s+de\s+temps\s+)?(?:doubler|double)\s+(?:son|un|mon|le|votre|ton)\s+(?:capital|argent|placement|[eé]pargne)\s+(?:[aà]|au\s+taux\s+de|avec)\s+" + _NUM + r"\s*%(?:\s+(?:par\s+an|l'an|annuels?))?", low)
    if m:
        return f"règle de 72 à {m.group(1)} %", None
    m = re.fullmatch(r"(?:how\s+long\s+to\s+)?double\s+(?:my|your|an?|the)\s+(?:money|investment|capital|savings)\s+(?:at|with)\s+" + _NUM + r"\s*%(?:\s+(?:a\s+year|per\s+year|annual(?:ly)?|interest))?", low)
    if m:
        return f"rule of 72 at {m.group(1)}%", None
    # growth rate between two values
    m = re.fullmatch(r"(?:le\s+)?taux\s+de\s+(?:croissance|progression|hausse|baisse|[eé]volution)\s+(?:de|entre)\s+" + _AMT + r"\s+(?:[aà]|et)\s+" + _AMT, low)
    if m:
        return f"taux de variation de {m.group(1)} à {m.group(2)}", None
    m = re.fullmatch(r"(?:the\s+)?growth\s+rate\s+(?:from|between)\s+" + _AMT + r"\s+(?:to|and)\s+" + _AMT, low)
    if m:
        return f"percentage change from {m.group(1)} to {m.group(2)}", None
    # which is cheaper: « 1,2 € les 250 g ou 4 € le kg »
    m = re.fullmatch(r"(?:(?:lequel|laquelle|qu'est-ce\s+qui|quel(?:le)?\s+(?:offre|produit)\s+)?\s*(?:est\s+)?(?:le\s+|la\s+)?(?:moins\s+cher|plus\s+avantageux|plus\s+avantageuse|meilleur\s+prix)\s*:?\s*|"
                     r"(?:which\s+is\s+)?(?:the\s+)?(?:cheaper|better\s+(?:deal|buy|value))\s*:?\s*)(.+)", low)
    if m:
        offers = re.findall(r"[$€£]?\s*(\d+(?:[.,]\d+)?)\s*(?:€|\$|£|euros?|dollars?)?\s+(?:les|le|la|l'|pour|par|the|for|per|a)\s*(\d+(?:[.,]\d+)?)?\s*(kg|g|l|ml|cl|lb|oz)\b", m.group(1))
        rest = re.sub(r"[$€£]?\s*\d+(?:[.,]\d+)?\s*(?:€|\$|£|euros?|dollars?)?\s+(?:les|le|la|l'|pour|par|the|for|per|a)\s*(?:\d+(?:[.,]\d+)?)?\s*(?:kg|g|l|ml|cl|lb|oz)\b", "", m.group(1))
        if len(offers) >= 2 and re.fullmatch(r"[\s,;]*(?:(?:ou|or|et|and|vs\.?|,|;)[\s,;]*)*", rest):
            cur = re.search(r"[€$£]|euros?|dollars?", m.group(1))
            sym = {"$": " $", "£": " £"}.get(cur.group(0), " €") if cur and not cur.group(0).startswith("dollar") else (" $" if cur else "")
            word = pick("ou", "or")
            q2 = pick("moins cher ", "cheaper ") + f" {word} ".join(f"{(a or '1').replace(',', '.')} {u} {pick('à', 'at')} {p.replace(',', '.')}{sym}" for p, a, u in offers)
            return q2, None
    return None


# ================================================================== probability models (deterministic answers)

def _coin(low, res):
    if not (re.fullmatch(r"(?:(?:tirer|jouer|lancer|faire|jeter)\s+(?:[aà]\s+)?(?:un\s+)?)?pile\s+ou\s+face|(?:lancer|jeter|tirer)\s+une\s+pi[eè]ce(?:\s+de\s+monnaie)?|"
                         r"tirage\s+[aà]\s+pile\s+ou\s+face", low)
            or re.fullmatch(r"(?:flip|toss)\s+(?:a\s+)?coin|coin\s+(?:flip|toss)|heads\s+or\s+tails|(?:flip|toss)\s+heads\s+or\s+tails", low)):
        return False
    res.interpretation(T(r"\text{lancer d'une pièce équilibrée}"), T("lancer d'une pièce équilibrée"))
    res.add(T("Modèle"), [item(latex=rf"P(\text{{{T('pile')}}}) = P(\text{{{T('face')}}}) = \frac{{1}}{{2}} = 0.5",
                               text=f"P({T('pile')}) = P({T('face')}) = 1/2 = 0.5")], primary=True)
    res.add(T("Tirage au hasard"), note(T("Symbolic donne des réponses exactes et reproductibles : il ne tire pas au hasard. Lancez une vraie pièce, "
                                          "ou calculez les probabilités d'une série de lancers, par ex. « pile ou face 10 fois ».")))
    return True


def _random_number(low, res):
    m = (re.fullmatch(r"(?:g[eé]n[eé]rer|tirer|choisir|donner|donne(?:-moi)?|un)?\s*(?:un\s+)?(?:nombre|entier)\s+(?:au\s+hasard|al[eé]atoire)\s+(?:entre|de)\s+(-?\d+)\s+(?:et|[aà])\s+(-?\d+)", low)
         or re.fullmatch(r"(?:generate|pick|give\s+me|choose|draw)?\s*(?:a\s+)?random\s+(?:number|integer)\s+(?:between|from)\s+(-?\d+)\s+(?:and|to)\s+(-?\d+)", low))
    if not m:
        return False
    a, b = sorted((int(m.group(1)), int(m.group(2))))
    N = b - a + 1
    if N < 2 or N > 10**12:
        raise ParseError(T("Donnez deux bornes entières distinctes, par ex. « nombre aléatoire entre 1 et 100 »."))
    E, V = sp.Rational(a + b, 2), sp.Rational(N * N - 1, 12)
    res.interpretation(T(r"X\ \text{uniforme sur}\ \{%(a)s, \ldots, %(b)s\}", a=a, b=b), T("X uniforme sur {%(a)s, …, %(b)s}", a=a, b=b))
    res.add(T("Modèle"), [item(latex=rf"P(X = k) = \frac{{1}}{{{N}}} \approx {_gtex(1 / N)}", text=f"P(X = k) = 1/{N} ≈ {_g(1 / N)}",
                               caption=T("pour chacun des %(n)s entiers", n=N))], primary=True)
    res.add(T("Espérance et variance"), [item(latex=rf"E(X) = \frac{{{a} + {b}}}{{2}} = {tex(E)}", text=f"E(X) = ({a} + {b})/2 = {E}"),
                                         item(latex=rf"V(X) = \frac{{{N}^2 - 1}}{{12}} = {tex(V)},\quad \sigma \approx {_gtex(math.sqrt(V))}",
                                              text=f"V(X) = ({N}² − 1)/12 = {V}, σ ≈ {_g(math.sqrt(V))}")])
    res.add(T("Tirage au hasard"), note(T("Symbolic donne des réponses exactes et reproductibles : il ne tire pas de nombre au hasard. "
                                          "Il décrit la loi du tirage ; pour un vrai tirage, utilisez un générateur aléatoire (dé, tableur, calculatrice).")))
    return True


# ================================================================== passwords

_ALPHABETS = [(10, lambda: T("chiffres seuls")), (26, lambda: T("minuscules")), (52, lambda: T("minuscules et majuscules")),
              (62, lambda: T("lettres et chiffres")), (94, lambda: T("lettres, chiffres et symboles (ASCII imprimable)"))]


def _duration(s):
    """Seconds -> a readable duration."""
    if s < 1:
        return T("moins d'une seconde")
    for size, unit in ((31557600, T("ans")), (86400, T("jours")), (3600, T("heures")), (60, T("minutes"))):
        if s >= size:
            v = s / size
            return f"{_g(v, 3)} {unit}"
    return f"{_g(s, 3)} s"


def _password(low, res):
    m = (re.fullmatch(r"(?:(?:le\s+)?nombre\s+de\s+|(?:les\s+)?combinaisons?\s+(?:d'un|de|pour\s+un|des)\s+|(?:l')?entropie\s+(?:d'un|du|des)\s+)?mots?\s+de\s+passe\s+"
                      r"(?:de\s+|à\s+|a\s+)?(\d+)\s+(?:caract[eè]res|(?P<digits>chiffres))(?P<rest>(?:\s+[a-zéèêàç'-]+)*)", low)
         or re.fullmatch(r"(?:l')?entropie\s+(?:d'un\s+)?mot\s+de\s+passe\s+(?:de\s+|à\s+)?(\d+)\s+caract[eè]res(?P<rest>(?:\s+[a-zéèêàç'-]+)*)", low)
         or re.fullmatch(r"(?:the\s+)?(?:number\s+of\s+(?:possible\s+)?|combinations\s+(?:of|for)\s+(?:an?\s+)?|entropy\s+of\s+(?:an?\s+)?|password\s+entropy\s+(?:of\s+|for\s+)?(?:an?\s+)?)?"
                         r"(\d+)[- ]?(?:characters?|chars?)\s+passwords?(?P<rest>(?:\s+[a-z'-]+)*)", low)
         or re.fullmatch(r"(?:the\s+)?(?:number\s+of\s+)?(?:possible\s+)?passwords?\s+(?:entropy\s+)?(?:with\s+|of\s+)?(\d+)\s+(?:characters?|chars?)(?P<rest>(?:\s+[a-z'-]+)*)", low))
    if not m:
        return False
    L = int(m.group(1))
    if not 1 <= L <= 100:
        raise ParseError(T("Entre 1 et 100 caractères."))
    rest = m.group("rest") or ""
    if not re.fullmatch(r"(?:\s+(?:combinaisons?|possibles?|combinations?|entropie|entropy|en|bits?|avec|with|et|and|seulement|only|uniquement|des|de|les|"
                        r"chiffres|digits|minuscules|lowercase|majuscules|uppercase|lettres|letters|alphanum[eé]riques?|alphanumeric|symboles|symbols|"
                        r"sp[eé]ciaux|special|caract[eè]res|characters))*", rest):
        return False
    whole = low
    if m.groupdict().get("digits"):
        chosen = 10
    elif re.search(r"symbole|sp[eé]ciaux|symbol|special|ascii", whole):
        chosen = 94
    elif re.search(r"alphanum|lettres\s+et\s+chiffres|letters\s+and\s+digits|chiffres\s+et\s+lettres", whole):
        chosen = 62
    elif re.search(r"majuscule|uppercase", whole) and re.search(r"minuscule|lowercase", whole):
        chosen = 52
    elif re.search(r"minuscule|lowercase", whole):
        chosen = 26
    elif re.search(r"chiffres|digits", whole):
        chosen = 10
    elif re.search(r"lettres|letters", whole):
        chosen = 52
    else:
        chosen = None
    entropy_first = bool(re.search(r"entropi|entropy|bits?", whole))

    def count_tex(A):
        N = A ** L
        return (rf"{A}^{{{L}}} = {N}" if N < 10**16 else rf"{A}^{{{L}}} \approx {_gtex(N, 4)}"), (f"{A}^{L} = {N}" if N < 10**16 else f"{A}^{L} ≈ {_g(N, 4)}")

    res.interpretation(T(r"\text{mot de passe de %(n)s caractères}", n=L), T("mot de passe de %(n)s caractères", n=L))
    main = chosen or 94
    ct, cx = count_tex(main)
    bits = L * math.log2(main)
    label = dict((a, f()) for a, f in _ALPHABETS)[main]
    lines = [item(latex=ct, text=cx, caption=T("mots de passe possibles (%(a)s : %(k)s caractères)", a=label, k=main)),
             item(latex=rf"{L} \log_2 {main} \approx {bits:.4g}\ \text{{bits}}", text=f"{L} log2({main}) ≈ {bits:.4g} bits", caption=T("entropie"))]
    if entropy_first:
        lines.reverse()
    res.add(T("Entropie") if entropy_first else T("Nombre de combinaisons"), lines, primary=True)
    rows = []
    for A, f in _ALPHABETS:
        N = A ** L
        rows.append(rf"\text{{{f()}}} & {A} & {_gtex(N, 4) if N >= 10**7 else N} & {L * math.log2(A):.4g} \\")
    head = T(r"\text{alphabet} & \text{taille} & \text{combinaisons} & \text{bits}")
    table = item(latex=r"\begin{array}{l|r|r|r}" + head + r" \\ \hline " + " ".join(rows).rstrip("\\ ") + r"\end{array}",
                 text=pick(" ; ", "; ").join(f"{f()}{colon()}{A}^{L} ≈ {_g(A ** L, 4)} ({L * math.log2(A):.4g} bits)" for A, f in _ALPHABETS))
    table["narrow"] = r"\begin{array}{r|r|r}A & A^{" + str(L) + r"} & \text{bits} \\ \hline " + r" \\ ".join(
        f"{A} & {_gtex(A ** L, 3) if A ** L >= 10**7 else A ** L} & {L * math.log2(A):.3g}" for A, _ in _ALPHABETS) + r"\end{array}"
    res.add(T("Selon l'alphabet"), table)
    secs = main ** L / 1e10
    res.add(T("Force brute"), note(T("À 10 milliards d'essais par seconde, tout essayer prend %(t)s (en moyenne la moitié). "
                                     "Ce calcul suppose des caractères tirés au hasard : un mot du dictionnaire est bien plus faible.", t=_duration(secs))))
    return True


# ================================================================== salaries

def _hourly(t, low, res):
    cur = _cur(t)
    m = (re.fullmatch(r"(?:le\s+)?(?:salaire|taux)\s+horaire\s+(?:pour\s+|de\s+|d'un\s+salaire\s+de\s+)?" + _AMT + r"\s*(?:€|euros?)?\s*(brut|net)?\s+(?:par\s+mois|mensuels?)\s*,?\s*"
                      r"(?:pour\s+|à\s+|a\s+|avec\s+|sur\s+|et\s+)?(\d+(?:[.,]\d+)?)\s*(?:h|heures?)(?:\s*(?:par|/)\s*(semaine|mois)|\s+(hebdo)(?:madaires)?)?", low)
         or re.fullmatch(r"(?:the\s+)?hourly\s+(?:wage|rate|pay)\s+(?:for\s+|of\s+|from\s+)?[$€£]?" + _AMT + r"\s*(?:€|\$|£|dollars?|euros?)?\s*(gross|net)?\s+(?:a|per)\s+month\s*,?\s*"
                         r"(?:at\s+|for\s+|with\s+|and\s+)?(\d+(?:\.\d+)?)\s*(?:h|hours?|hrs?)(?:\s*(?:a|per|/)\s*(week|month))?()", low))
    if m:
        monthly, h = _f(m.group(1)), _f(m.group(3))
        per = m.group(4) or ("semaine" if m.group(5) else None)
        if per is None:
            per = "mois" if h > 80 else "semaine"
        mh = h if per in ("mois", "month") else h * 52 / 12
        if monthly <= 0 or not 0 < mh <= 744:
            raise ParseError(T("Valeurs incohérentes."))
        rate = monthly / mh
        res.interpretation(rf"{_moneytex(monthly, cur)}\ /\ \text{{{pick("mois", "month")}}},\ {_g(h, 5)}\ \mathrm{{h}}/\text{{{pick("semaine", "week") if per in ('semaine', 'week') else pick("mois", "month")}}}",
                           f"{_money(monthly, cur)} / {pick("mois", "month")}, {_g(h, 5)} h/{pick("semaine", "week") if per in ('semaine', 'week') else pick("mois", "month")}")
        lines = []
        if per in ("semaine", "week"):
            lines.append(item(latex=rf"{_g(h, 5)} \times \frac{{52}}{{12}} \approx {mh:.2f}\ \mathrm{{h}}", text=f"{_g(h, 5)} × 52/12 ≈ {mh:.2f} h",
                              caption=T("heures par mois")))
        lines.append(item(latex=rf"\frac{{{_moneytex(monthly)}}}{{{mh:.2f}}} \approx {_moneytex(rate, cur)}\ /\ \mathrm{{h}}", text=f"{_money(monthly)} / {mh:.2f} ≈ {_money(rate, cur)} / h"))
        res.add(T("Taux horaire"), lines, primary=True)
        res.add(T("Par an"), item(latex=rf"{_moneytex(monthly)} \times 12 = {_moneytex(monthly * 12, cur)}", text=f"{_money(monthly)} × 12 = {_money(monthly * 12, cur)}"))
        res.add(T("Hypothèse"), note(T("52 semaines par an, soit 52/12 ≈ 4,33 semaines par mois (35 h par semaine = 151,67 h par mois), sans heures supplémentaires.")))
        return True
    m = (re.fullmatch(r"(?:le\s+)?(?:salaire\s+mensuel\s+(?:pour\s+|avec\s+)?(?:un\s+)?)?taux\s+horaire\s+(?:de\s+)?" + _AMT + r"\s*(?:€|euros?)?\s*(?:brut\s+|net\s+)?"
                      r"(?:de\s+l'heure\s*|/\s*h\s*|par\s+heure\s*)?,?\s*(?:et\s+|pour\s+|sur\s+|x\s+|×\s+|à\s+|a\s+)?(\d+(?:[.,]\d+)?)\s*(?:h|heures?)(?:\s*(?:par|/)\s*(semaine|mois)|\s+(hebdo)(?:madaires)?|\s+(mensuelles))?", low)
         or re.fullmatch(r"(?:the\s+)?(?:monthly\s+(?:salary|pay)\s+(?:for|at|with)\s+(?:an?\s+)?)?hourly\s+(?:rate|wage)\s+(?:of\s+)?[$€£]?" + _AMT + r"\s*(?:€|\$|£|dollars?|euros?)?\s*"
                         r"(?:an\s+hour\s*|per\s+hour\s*|/\s*h\s*)?,?\s*(?:and\s+|for\s+|at\s+|x\s+|×\s+)?(\d+(?:\.\d+)?)\s*(?:h|hours?|hrs?)(?:\s*(?:a|per|/)\s*(week|month))?()()", low))
    if not m:
        return False
    rate, h = _f(m.group(1)), _f(m.group(2))
    per = m.group(3) or ("semaine" if m.group(4) else "mois" if m.group(5) else None)
    if per is None:
        per = "mois" if h > 80 else "semaine"
    mh = h if per in ("mois", "month") else h * 52 / 12
    if rate <= 0 or not 0 < mh <= 744:
        raise ParseError(T("Valeurs incohérentes."))
    monthly = rate * mh
    res.interpretation(rf"{_moneytex(rate, cur)}/\mathrm{{h}},\ {_g(h, 5)}\ \mathrm{{h}}/\text{{{pick("semaine", "week") if per in ('semaine', 'week') else pick("mois", "month")}}}",
                       f"{_money(rate, cur)}/h, {_g(h, 5)} h/{pick("semaine", "week") if per in ('semaine', 'week') else pick("mois", "month")}")
    res.add(T("Salaire mensuel"), item(latex=rf"{_g(rate, 6)} \times {mh:.2f} \approx {_moneytex(monthly, cur)}", text=f"{_g(rate, 6)} × {mh:.2f} ≈ {_money(monthly, cur)}"), primary=True)
    res.add(T("Autres périodes"), [item(latex=rf"{_moneytex(monthly * 12, cur)}\ /\ \text{{{pick("an", "year")}}}", text=f"{_money(monthly * 12, cur)} / {pick("an", "year")}"),
                                   item(latex=rf"{_moneytex(monthly * 12 / 52, cur)}\ /\ \text{{{pick("semaine", "week")}}}", text=f"{_money(monthly * 12 / 52, cur)} / {pick("semaine", "week")}")])
    res.add(T("Hypothèse"), note(T("52 semaines par an, soit 52/12 ≈ 4,33 semaines par mois (35 h par semaine = 151,67 h par mois), sans heures supplémentaires.")))
    return True


# ================================================================== finance

def _rule72(low, res):
    if not (re.fullmatch(r"(?:la\s+)?r[eè]gle\s+(?:de|des|du)\s+72", low) or re.fullmatch(r"(?:the\s+)?rule\s+of\s+72", low)):
        return False
    res.interpretation(T(r"\text{règle de 72}"), T("règle de 72"))
    res.add(T("Règle"), [item(latex=r"t \approx \frac{72}{r}", text="t ≈ 72 / r",
                              caption=T("années pour doubler un capital placé à r % par an, intérêts composés"))], primary=True)
    rows = []
    for r in (1, 2, 3, 4, 5, 6, 8, 9, 10, 12):
        rows.append((r, 72 / r, math.log(2) / math.log(1 + r / 100)))
    head = T(r"r & 72/r & \text{exact}")
    res.add(T("Comparaison avec la valeur exacte"), item(latex=r"\begin{array}{r|r|r}" + head + r" \\ \hline " + r" \\ ".join(rf"{r}\,\% & {a:.2f} & {e:.2f}" for r, a, e in rows) + r"\end{array}",
                                                       text=pick(" ; ", "; ").join(f"{r} %{colon()}{a:.2f} / {e:.2f}" for r, a, e in rows),
                                                       caption=T("valeur exacte : ln 2 / ln(1 + r/100)")))
    res.add(T("Remarque"), note(T("72 a beaucoup de diviseurs, d'où le calcul mental facile ; la règle est très précise vers 8 %. "
                                  "Pour un taux précis, par ex. « règle de 72 à 7 % ».")))
    return True


def _inflation(low, res):
    m = (re.fullmatch(r"(?:l')?inflation\s+(?:de\s+)?" + _NUM + r"\s*%\s*(?:par\s+an\s+|l'an\s+|annuelle\s+)?(?:pendant|sur|durant|en)\s+(\d+(?:[.,]\d+)?)\s+ans", low)
         or re.fullmatch(r"(?:the\s+)?(?:inflation|inflation\s+rate)\s+(?:of\s+|at\s+)?" + _NUM + r"\s*%\s*(?:a\s+year\s+|per\s+year\s+|annual\s+|annually\s+)?(?:for|over|during|in)\s+(\d+(?:\.\d+)?)\s+years", low))
    if not m:
        return False
    r, n = _f(m.group(1)) / 100, _f(m.group(2))
    if not (0 < n <= 500 and -1 < r < 10):
        raise ParseError(T("Valeurs incohérentes."))
    k = (1 + r) ** n
    res.interpretation(T(r"\text{inflation}\ %(r)s\,\%%\ \text{par an pendant}\ %(n)s\ \text{ans}", r=_g(r * 100), n=_g(n)),
                       T("inflation %(r)s %% par an pendant %(n)s ans", r=_g(r * 100), n=_g(n)))
    res.add(T("Hausse cumulée des prix"), item(latex=rf"(1 + {_g(r)})^{{{_g(n)}}} - 1 \approx {_pctex(k - 1)}", text=f"(1 + {_g(r)})^{_g(n)} − 1 ≈ {_pct(k - 1)}",
                                               caption=T("indice des prix multiplié par %(k)s", k=f"{k:.4f}")), primary=True)
    res.add(T("Pouvoir d'achat"), item(latex=rf"\frac{{1}}{{(1 + {_g(r)})^{{{_g(n)}}}}} \approx {1 / k:.4f}\quad ({_pctex(1 / k - 1)})", text=f"1/(1 + {_g(r)})^{_g(n)} ≈ {1 / k:.4f} ({_pct(1 / k - 1)})",
                                       caption=T("ce qui vaut 100 aujourd'hui n'achètera plus que l'équivalent de %(v)s", v=_money(100 / k))))
    res.add(T("Exemple"), note(T("Un panier qui coûte 100 aujourd'hui coûtera environ %(v)s dans %(n)s ans ; ce n'est pas %(s)s (le taux se compose chaque année).",
                                 v=_money(100 * k), n=_g(n), s=_money(100 * (1 + r * n)))))
    return True


def _net_return(low, res):
    m = (re.fullmatch(r"(?:le\s+)?rendement\s+(?:brut\s+)?(?:de\s+)?" + _NUM + r"\s*%\s*(?:brut\s+)?,?\s*(?:net\s+(?:de\s+|d')|apr[eè]s\s+|moins\s+|avec\s+)\s*(?:une\s+)?"
                      r"(?:imposition\s+(?:de\s+)?|fiscalit[eé]\s+(?:de\s+)?|pr[eé]l[eè]vements?\s+(?:de\s+)?|flat\s+tax\s+(?:de\s+)?|imp[oô]ts?\s+(?:de\s+)?)?" + _NUM
                      + r"\s*%\s*(?:d'imp[oô]ts?|d'imposition|de\s+fiscalit[eé]|de\s+pr[eé]l[eè]vements?(?:\s+sociaux)?|de\s+taxes?|d'imp[oô]t|de\s+flat\s+tax)?", low)
         or re.fullmatch(r"(?:the\s+)?(?:after[- ]tax\s+)?(?:return|yield)\s+(?:of\s+)?" + _NUM + r"\s*%\s*,?\s*(?:net\s+of|after|minus|with)\s+(?:a\s+)?" + _NUM + r"\s*%\s*(?:tax(?:es)?|tax\s+rate|income\s+tax)?", low))
    if not m:
        return False
    r, tx = _f(m.group(1)) / 100, _f(m.group(2)) / 100
    if not 0 <= tx < 1:
        raise ParseError(T("Le taux d'imposition doit être compris entre 0 et 100 %."))
    net = r * (1 - tx)
    res.interpretation(T(r"\text{rendement}\ %(r)s\,\%%,\ \text{imposé à}\ %(t)s\,\%%", r=_g(r * 100), t=_g(tx * 100)),
                       T("rendement %(r)s %%, imposé à %(t)s %%", r=_g(r * 100), t=_g(tx * 100)))
    res.add(T("Rendement net"), item(latex=rf"{_g(r * 100)}\,\% \times (1 - {_g(tx)}) = {_pctex(net)}", text=f"{_g(r * 100)} % × (1 − {_g(tx)}) = {_pct(net)}"), primary=True)
    res.add(T("Pour 1 000 placés un an"), [item(latex=rf"{_moneytex(1000 * r)} - {_moneytex(1000 * r * tx)} = {_moneytex(1000 * net)}",
                                                text=f"{_money(1000 * r)} − {_money(1000 * r * tx)} = {_money(1000 * net)}",
                                                caption=T("intérêts bruts − impôt = intérêts nets"))])
    res.add(T("Remarque"), note(T("L'impôt porte sur les gains, pas sur le capital : on retire %(t)s %% du rendement, pas %(t)s points.", t=_g(tx * 100))))
    return True


def _break_even_margin(t, low, res):
    m = (re.fullmatch(r"(?:le\s+)?(?:seuil\s+de\s+rentabilit[eé]|point\s+mort)\s+(?:avec\s+)?(?:des\s+)?(?:co[uû]ts?|charges?|frais)\s+fixes?\s+(?:de\s+)?" + _AMT + r"\s*(?:€|euros?)?\s*,?\s*(?:et\s+)?(?:une\s+)?"
                      r"(?:marge|m/cv|mcv)\s+(?:sur\s+co[uû]ts?\s+variables?\s+)?(?:unitaire\s+)?(?:de\s+)?" + _NUM + r"\s*(€|euros?|%)?(?:\s+(?:par\s+unit[eé]|l'unit[eé]|par\s+article|par\s+pi[eè]ce))?", low)
         or re.fullmatch(r"(?:the\s+)?break[- ]even(?:\s+point)?\s+(?:with\s+)?fixed\s+costs?\s+(?:of\s+)?[$€£]?" + _AMT + r"\s*(?:€|\$|£)?\s*,?\s*(?:and\s+)?(?:a\s+)?(?:unit\s+)?(?:contribution\s+)?"
                         r"margin\s+(?:per\s+unit\s+)?(?:of\s+)?[$€£]?" + _NUM + r"\s*(€|\$|£|%)?(?:\s+(?:per\s+unit|a\s+unit|each))?", low))
    if not m:
        return False
    F, mg = _f(m.group(1)), _f(m.group(2))
    cur = _cur(t)
    if F <= 0 or mg <= 0:
        raise ParseError(T("Valeurs incohérentes."))
    if m.group(3) == "%":
        rate = mg / 100
        if rate >= 1:
            raise ParseError(T("Le taux de marge sur coût variable doit être inférieur à 100 %."))
        ca = F / rate
        res.interpretation(rf"CF = {_moneytex(F, cur)},\ \text{{{T('taux de marge sur coût variable')}}} = {_g(mg)}\,\%", f"CF = {_money(F, cur)}, {T('taux de marge sur coût variable')} = {_g(mg)} %")
        res.add(T("Seuil de rentabilité"), item(latex=rf"\frac{{CF}}{{\text{{{T('taux de M/CV')}}}}} = \frac{{{_moneytex(F)}}}{{{_g(rate)}}} = {_moneytex(ca, cur)}",
                                                text=f"{_money(F)} / {_g(rate)} = {_money(ca, cur)}", caption=T("chiffre d'affaires minimal")), primary=True)
        res.add(T("Remarque"), note(T("Avec une marge par unité (en montant), on obtient le nombre d'unités à vendre, par ex. « seuil de rentabilité coûts fixes 10000, marge 25 € ».")))
        return True
    q_ = F / mg
    res.interpretation(rf"CF = {_moneytex(F, cur)},\ m = {_moneytex(mg, cur)}\ \text{{{T('par unité')}}}", f"CF = {_money(F, cur)}, m = {_money(mg, cur)} {T('par unité')}")
    lines = [item(latex=rf"q^* = \frac{{CF}}{{m}} = \frac{{{_g(F)}}}{{{_g(mg)}}} = {_g(q_)}\ \text{{{T('unités')}}}", text=f"q* = {_g(F)} / {_g(mg)} = {_g(q_)} {T('unités')}")]
    if abs(q_ - round(q_)) > 1e-9:
        lines.append(note(T("soit %(n)s unités à vendre au minimum", n=math.ceil(q_))))
    res.add(T("Seuil de rentabilité"), lines, primary=True)
    res.add(T("Hypothèse"), note(T("La marge (sur coût variable) de %(m)s par unité couvre les coûts fixes : au-delà de ce volume, chaque unité rapporte %(m)s de bénéfice. "
                                   "Pour le chiffre d'affaires, donnez aussi le prix, par ex. « seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 € ».", m=_money(mg, cur))))
    return True


def _markup(t, low, res):
    cost = (r"(?:prix\s+de\s+revient|co[uû]t\s+de\s+revient|co[uû]t\s+d'achat|prix\s+d'achat|co[uû]t)")
    m = (re.fullmatch(r"(?:le\s+)?(?:prix\s+de\s+vente\s+(?:avec\s+|pour\s+)?(?:une\s+)?)?(?:taux\s+de\s+)?marge\s+(?:de\s+)?" + _NUM + r"\s*%\s*,?\s*(?:sur\s+|et\s+|pour\s+)?(?:un\s+|le\s+)?" + cost
                      + r"\s+(?:de\s+)?" + _AMT + r"\s*(?:€|euros?)?", low)
         or re.fullmatch(r"(?:le\s+)?(?:prix\s+de\s+vente\s+(?:pour\s+)?(?:un\s+)?)?" + cost + r"\s+(?:de\s+)?" + _AMT + r"\s*(?:€|euros?)?\s*,?\s*(?:et\s+|avec\s+)?(?:une\s+)?(?:taux\s+de\s+)?marge\s+(?:de\s+)?"
                         + _NUM + r"\s*%()", low)
         or re.fullmatch(r"(?:the\s+)?(?:selling\s+price\s+(?:with|for)\s+(?:a\s+)?)?(?:markup|mark-up|margin)\s+(?:of\s+)?" + _NUM + r"\s*%\s*,?\s*(?:on\s+|and\s+|for\s+)?(?:a\s+)?(?:the\s+)?(?:unit\s+)?cost\s+(?:price\s+)?(?:of\s+)?[$€£]?"
                         + _AMT + r"\s*(?:€|\$|£)?", low))
    if not m:
        return False
    if len(m.groups()) == 3:
        c, r = _f(m.group(1)), _f(m.group(2)) / 100
    else:
        r, c = _f(m.group(1)) / 100, _f(m.group(2))
    cur = _cur(t)
    if c <= 0 or not 0 < r < 1:
        raise ParseError(T("Donnez un taux de marge entre 0 et 100 % et un coût positif, par ex. « marge 30 % prix de revient 70 € »."))
    p1, p2 = c * (1 + r), c / (1 - r)
    res.interpretation(rf"\text{{{T('coût')}}} = {_moneytex(c, cur)},\ \text{{{T('marge')}}}\ {_g(r * 100)}\,\%", f"{T('coût')} = {_money(c, cur)}, {T('marge')} {_g(r * 100)} %")
    res.add(T("Prix de vente"), [item(latex=rf"{_g(c)} \times (1 + {_g(r)}) = {_moneytex(p1, cur)}", text=f"{_g(c)} × (1 + {_g(r)}) = {_money(p1, cur)}",
                                      caption=T("taux de marge : marge sur le coût (marge = %(m)s)", m=_money(p1 - c, cur)))], primary=True)
    res.add(T("Si le taux porte sur le prix de vente"), item(latex=rf"\frac{{{_g(c)}}}{{1 - {_g(r)}}} = {_moneytex(p2, cur)}", text=f"{_g(c)} / (1 − {_g(r)}) = {_money(p2, cur)}",
                                                             caption=T("taux de marque : marge / prix de vente (marge = %(m)s)", m=_money(p2 - c, cur))))
    return True


def _multiplier(low, res):
    m = re.fullmatch(r"(?:le\s+)?coefficient\s+multiplicateur\s+(?:de\s+|[eé]gal\s+[aà]\s+|=\s*)?" + _NUM, low) \
        or re.fullmatch(r"(?:the\s+)?(?:multiplying\s+factor|multiplier\s+coefficient|growth\s+factor)\s+(?:of\s+|=\s*)?" + _NUM, low)
    if not m:
        return False
    cm = sp.nsimplify(m.group(1).replace(",", "."))
    if cm <= 0:
        raise ParseError(T("Un coefficient multiplicateur est strictement positif."))
    ev, back = cm - 1, 1 / cm - 1
    word = lambda e: T("hausse") if e > 0 else T("baisse") if e < 0 else T("stabilité")
    res.interpretation(rf"CM = {_g(cm)}", f"CM = {_g(cm)}")
    res.add(T("Évolution"), item(latex=rf"{_g(cm)} - 1 = {'+' if ev > 0 else ''}{_pctex(ev)}", text=f"{_g(cm)} − 1 = {'+' if ev > 0 else ''}{_pct(ev)}", caption=word(ev)), primary=True)
    res.add(T("Évolution réciproque"), item(latex=rf"\frac{{1}}{{{_g(cm)}}} " + ("= " if sp.Rational(_g(1 / cm)) == 1 / cm else r"\approx ") + rf"{_g(1 / cm)},\quad {'+' if back > 0 else ''}{_pctex(back)}",
                                            text=f"1/{_g(cm)} {'=' if sp.Rational(_g(1 / cm)) == 1 / cm else '≈'} {_g(1 / cm)}, {'+' if back > 0 else ''}{_pct(back)}",
                                            caption=T("pour revenir à la valeur de départ (%(w)s)", w=word(back))))
    res.add(T("Remarque"), note(T("Multiplier par %(c)s, c'est appliquer une %(w)s de %(p)s ; deux évolutions successives se multiplient (CM₁ × CM₂).",
                                  c=_g(cm), w=word(ev), p=_pct(abs(ev)))))
    return True


_PERIODS = {"an": 1, "année": 1, "annee": 1, "annuel": 1, "semestre": 2, "semestriel": 2, "trimestre": 4, "trimestriel": 4, "mois": 12, "mensuel": 12,
            "semaine": 52, "hebdomadaire": 52, "jour": 365, "quotidien": 365,
            "year": 1, "annual": 1, "half-year": 2, "semiannual": 2, "quarter": 4, "quarterly": 4, "month": 12, "monthly": 12,
            "week": 52, "weekly": 52, "day": 365, "daily": 365}
_PERIOD_FR = r"(an|ann[eé]e|semestre|trimestre|mois|semaine|jour)"
_ADJ_FR = r"(annuel|semestriel|trimestriel|mensuel|hebdomadaire|quotidien)"
_PERIOD_EN = r"(year|half-year|quarter|month|week|day)"
_ADJ_EN = r"(annual|semiannual|quarterly|monthly|weekly|daily)"


def _equiv_rate(low, res):
    m = (re.fullmatch(r"(?:le\s+)?taux\s+" + _ADJ_FR + r"\s+(?:[eé]quivalent|actuariel)\s+(?:[aà]|de|pour)\s+" + _NUM + r"\s*%\s*(?:par|/|l')\s*" + _PERIOD_FR, low)
         or re.fullmatch(r"(?:le\s+)?taux\s+(?:[eé]quivalent\s+)?" + _ADJ_FR + r"\s+(?:de|pour)\s+" + _NUM + r"\s*%\s*(?:par|/|l')\s*" + _PERIOD_FR, low)
         or re.fullmatch(r"(?:the\s+)?(?:equivalent\s+|effective\s+)?" + _ADJ_EN + r"\s+rate\s+(?:equivalent\s+)?(?:to|of|for)\s+" + _NUM + r"\s*%\s*(?:a|per|/|each)\s*" + _PERIOD_EN, low))
    if m:
        tgt, r, src = m.group(1), m.group(2), m.group(3)
    else:
        m = (re.fullmatch(_NUM + r"\s*%\s*(?:par|/)\s*" + _PERIOD_FR + r"\s+en\s+taux\s+" + _ADJ_FR, low)
             or re.fullmatch(r"(?:le\s+)?taux\s+" + _ADJ_FR + r"\s+(?:de\s+)?" + _NUM + r"\s*%\s+en\s+(?:taux\s+)?" + _ADJ_FR, low)
             or re.fullmatch(_NUM + r"\s*%\s*(?:a|per|/)\s*" + _PERIOD_EN + r"\s+(?:to|in|as\s+an?)\s+" + _ADJ_EN + r"(?:\s+rate)?", low))
        if not m:
            return False
        if m.group(1)[0].isdigit():
            r, src, tgt = m.group(1), m.group(2), m.group(3)
        else:
            src, r, tgt = m.group(1), m.group(2), m.group(3)
    ps, pt = _PERIODS[src], _PERIODS[tgt]
    if ps == pt:
        return False
    rv = _f(r) / 100
    if rv <= -1:
        raise ParseError(T("Valeurs incohérentes."))
    e = ps / pt
    eq = (1 + rv) ** e - 1
    names = {1: T("par an"), 2: T("par semestre"), 4: T("par trimestre"), 12: T("par mois"), 52: T("par semaine"), 365: T("par jour")}
    e_tex = str(ps // pt) if ps % pt == 0 else rf"\frac{{{ps}}}{{{pt}}}" if pt % ps else rf"1/{pt // ps}"
    e_txt = str(ps // pt) if ps % pt == 0 else f"({ps}/{pt})" if pt % ps else f"(1/{pt // ps})"
    res.interpretation(rf"{_g(rv * 100)}\,\%\ \text{{{names[ps]}}} \to \text{{{names[pt]}}}", f"{_g(rv * 100)} % {names[ps]} → {names[pt]}")
    res.add(T("Taux équivalent"), item(latex=rf"(1 + {_g(rv)})^{{{e_tex}}} - 1 \approx {_g(eq * 100, 6)}\,\%", text=f"(1 + {_g(rv)})^{e_txt} − 1 ≈ {_g(eq * 100, 6)} %",
                                       caption=T("%(s)s, intérêts composés", s=names[pt])), primary=True)
    res.add(T("Taux proportionnel"), item(latex=rf"{_g(rv * 100)}\,\% \times {e_tex} = {_g(rv * e * 100, 6)}\,\%", text=f"{_g(rv * 100)} % × {e_txt} = {_g(rv * e * 100, 6)} %",
                                          caption=T("sans capitalisation (taux nominal)")))
    return True


_CUR_CODES = {"€": "EUR", "euro": "EUR", "euros": "EUR", "$": "USD", "dollar": "USD", "dollars": "USD", "£": "GBP", "livre": "GBP", "livres": "GBP",
              "pound": "GBP", "pounds": "GBP", "yen": "JPY", "yens": "JPY", "franc suisse": "CHF", "francs suisses": "CHF"}
_CUR_RE = r"([a-z]{3}|€|\$|£|euros?|dollars?|livres?|pounds?|yens?|francs?\s+suisses?)"


def _currency(low, res):
    m = (re.fullmatch(r"(?:(?:la\s+)?conversion\s+(?:de\s+)?|convertir\s+)?" + _AMT + r"\s*" + _CUR_RE + r"\s+(?:en|vers)\s+" + _CUR_RE + r"\s*,?\s*(?:au\s+|avec\s+(?:un|le)\s+|à\s+)?"
                      r"(?:taux|cours)\s*(?:de\s+change\s*)?(?:de\s+|=\s*|:\s*|à\s+)?" + _NUM, low)
         or re.fullmatch(r"(?:convert\s+)?" + _AMT + r"\s*" + _CUR_RE + r"\s+(?:to|in|into)\s+" + _CUR_RE + r"\s*,?\s*(?:at\s+)?(?:an?\s+|the\s+)?(?:exchange\s+)?rate\s*(?:of\s+|=\s*|:\s*)?" + _NUM, low))
    if not m:
        return False
    code = lambda s: _CUR_CODES.get(re.sub(r"\s+", " ", s), s.upper())
    A, c1, c2, rate = _f(m.group(1)), code(m.group(2)), code(m.group(3)), _f(m.group(4))
    if not re.fullmatch(r"[A-Z]{3}", c1) or not re.fullmatch(r"[A-Z]{3}", c2) or c1 == c2 or rate <= 0:
        return False
    if c1.lower() in ("les", "des", "une", "par", "and", "the", "for") or c2.lower() in ("les", "des", "une", "par", "and", "the", "for"):
        return False
    v = A * rate
    res.interpretation(rf"{_moneytex(A)}\ \text{{{c1}}} \to \text{{{c2}}},\ 1\ \text{{{c1}}} = {_g(rate)}\ \text{{{c2}}}", f"{_money(A)} {c1} → {c2}, 1 {c1} = {_g(rate)} {c2}")
    res.add(T("Conversion"), item(latex=rf"{_moneytex(A)} \times {_g(rate)} = {_moneytex(v)}\ \text{{{c2}}}", text=f"{_money(A)} × {_g(rate)} = {_money(v)} {c2}"), primary=True)
    res.add(T("Taux inverse"), item(latex=rf"1\ \text{{{c2}}} = \frac{{1}}{{{_g(rate)}}} \approx {_g(1 / rate, 5)}\ \text{{{c1}}}", text=f"1 {c2} = 1/{_g(rate)} ≈ {_g(1 / rate, 5)} {c1}"))
    res.add(T("Remarque"), note(T("Calcul au taux donné (1 %(a)s = %(r)s %(b)s) ; les banques et bureaux de change appliquent en plus une commission ou un écart.", a=c1, b=c2, r=_g(rate))))
    return True


# ================================================================== statistics: Mayer's line, histogram

def _mayer(q, low, res):
    m = (re.fullmatch(r"(?:la\s+)?(?:droite|m[eé]thode)\s+de\s+mayer(?:\s*(?:de|des|pour|sur|:)?\s*(?:les\s+)?(?:points\s+)?(.*))?", low)
         or re.fullmatch(r"(?:the\s+)?mayer(?:'s)?\s+(?:line|method)(?:\s*(?:of|for|:)?\s*(?:the\s+)?(?:points\s+)?(.*))?", low))
    if not m:
        return False
    from .statistics import _regression_data
    data = _regression_data(m.group(1) or "") if (m.group(1) or "").strip() else None
    if data is None:
        raise ParseError(T("La droite de Mayer passe par les points moyens des deux moitiés d'un nuage de points : donnez les points, "
                           "par ex. « droite de Mayer (1, 2), (2, 3), (3, 5), (4, 4) »."))
    pts = sorted(zip(*data), key=lambda p: float(p[0]))
    n = len(pts)
    if n < 4:
        raise ParseError(T("Il faut au moins 4 points (deux par groupe)."))
    n1 = (n + 1) // 2
    g1, g2 = pts[:n1], pts[n1:]
    G = [(sum(x for x, _ in g) / len(g), sum(y for _, y in g) / len(g)) for g in (g1, g2)]
    (x1, y1), (x2, y2) = [(sp.nsimplify(a), sp.nsimplify(b)) for a, b in G]
    if x1 == x2:
        raise ParseError(T("Les deux points moyens ont la même abscisse : pas de droite de Mayer de la forme y = ax + b."))
    a = (y2 - y1) / (x2 - x1)
    b = y1 - a * x1
    X = sp.Symbol("x")
    line = a * X + b
    res.interpretation(T(r"\text{droite de Mayer de %(n)s points}", n=n), T("droite de Mayer de %(n)s points", n=n))
    lines = [item(latex=rf"y = {tex(line)}", text=f"y = {sp.sstr(line)}")]
    if not (a.is_Integer and b.is_Integer):
        lines.append(item(latex=rf"y \approx {_gtex(a)}\,x {'+' if b >= 0 else '-'} {_gtex(abs(b))}", text=f"y ≈ {_g(a)} x {'+' if b >= 0 else '−'} {_g(abs(b))}"))
    res.add(T("Droite de Mayer"), lines, primary=True)
    res.add(T("Points moyens"), [item(latex=rf"G_1 = \left({tex(x1)},\ {tex(y1)}\right)", text=f"G1 = ({x1}, {y1})", caption=T("%(k)s premiers points (abscisses les plus petites)", k=n1)),
                                 item(latex=rf"G_2 = \left({tex(x2)},\ {tex(y2)}\right)", text=f"G2 = ({x2}, {y2})", caption=T("%(k)s derniers points", k=n - n1))])
    res.add(T("Méthode"), note(T("On range les points par abscisse croissante, on les partage en deux groupes de même effectif (le premier a un point de plus si n est impair) "
                                 "et on trace la droite qui passe par les deux points moyens. La droite des moindres carrés est en général différente : « régression linéaire de … ».")))
    return True


def _histogram(q, low, res):
    m = (re.fullmatch(r"(?:l')?(?:histogramme|diagramme\s+en\s+b[aâ]tons|diagramme\s+en\s+barres)\s+(?:de\s+|des\s+(?:valeurs\s+|donn[eé]es\s+)?|pour\s+|:\s*)?" + _LIST.replace(r"[.,]", r"[.]"), low)
         or re.fullmatch(r"(?:an?\s+|the\s+)?(?:histogram|bar\s+chart|bar\s+graph)\s+(?:of\s+|for\s+|:\s*)?(?:the\s+)?(?:data\s+|values\s+)?" + _LIST.replace(r"[.,]", r"[.]"), low))
    if not m:
        return False
    vals = [float(v) for v in re.split(r"\s*[,;]\s*", m.group(1))]
    if len(vals) > 5000:
        raise ParseError(T("Au plus 5000 valeurs."))
    if not _dispatch(f"tableau des effectifs {m.group(1)}", res):
        return False
    distinct = sorted(set(vals))
    if len(distinct) <= 30:
        xs = distinct
        ys = [vals.count(v) for v in xs]
        width = min((b - a for a, b in zip(xs, xs[1:])), default=1)
    else:
        k = math.ceil(1 + math.log2(len(vals)))
        lo, hi = min(vals), max(vals)
        width = (hi - lo) / k
        edges = [lo + i * width for i in range(k + 1)]
        ys = [sum(1 for v in vals if edges[i] <= v < edges[i + 1] or (i == k - 1 and v == hi)) for i in range(k)]
        xs = [(edges[i] + edges[i + 1]) / 2 for i in range(k)]
        res.add(T("Classes (règle de Sturges)"), note(T("%(k)s classes de largeur %(w)s, de %(a)s à %(b)s.", k=k, w=_g(width, 4), a=_g(lo), b=_g(hi))))
    res.add(T("Histogramme"), {"plot": {"type": "points", "stems": True, "xlabel": "x", "aria": T("Histogramme"),
                                        "xrange": [xs[0] - width / 2 - 0.5 * width, xs[-1] + width / 2 + 0.5 * width], "x": xs,
                                        "series": [{"label": T("effectif"), "y": ys}], "yrange": [0, max(ys) * 1.15]}})
    return True


# ================================================================== entry point

def handle_round27b(q, res):
    t = q.strip().rstrip(" ?.")
    low = re.sub(r"\s+", " ", t.lower().replace("’", "'"))
    rw = _rewrite(t, low)
    if rw:
        q2, extra = rw
        if _dispatch(q2, res):
            if extra:
                res.add(T("Remarque"), note(extra))
            return True
        return False
    for fn in (_coin, _random_number, _password, _rule72, _inflation, _net_return, _multiplier, _equiv_rate, _currency):
        if fn(low, res):
            return True
    return (_hourly(t, low, res) or _break_even_margin(t, low, res) or _markup(t, low, res) or _mayer(q, low, res)
            or _histogram(q, low, res))
