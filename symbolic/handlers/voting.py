"""Elections: seat apportionment (D'Hondt, Sainte-Laguë, largest remainder with the Hare or Droop quota,
Huntington-Hill, Adams), preference voting (plurality, two-round system, instant runoff, Borda, Condorcet, Copeland)
and the voting power of weighted voting games (Banzhaf and Shapley-Shubik indices)."""

from __future__ import annotations

import math
import re
from fractions import Fraction
from itertools import combinations

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note


# ================================================================== formatting

def _fmt(x, nd=2):
    """Integers as such, other numbers with at most ``nd`` decimals."""
    x = float(x)
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return f"{x:.{nd}f}".rstrip("0").rstrip(".")


def _qfmt(x):
    """A quotient: whole numbers from 100 up, two decimals below."""
    x = float(x)
    return str(int(round(x))) if x >= 100 else _fmt(x, 2)


def _pct(x, nd=1):
    return _fmt(100 * float(x), nd)


def _pct_t(x, nd=1):
    return _pct(x, nd) + pick(" %", "%")


def _pct_l(x, nd=1):
    return _pct(x, nd) + r"\,\%"


def _lab(s):
    return "".join("\\" + c if c in "#$%&_{}" else r"\textasciitilde{}" if c == "~" else r"\textasciicircum{}" if c == "^" else c
                   for c in s)


def _nt(name):
    return r"\text{" + _lab(name) + "}"


def _tx(s):
    """Prose for LaTeX: \\text{…} pieces with each % set outside, so that app.js may break the text between words."""
    return r"\%".join(r"\text{" + _lab(p) + "}" for p in s.split("%"))


def _two_lines(pairs):
    """Narrow screens: each (label, value) on two lines."""
    return r"\begin{array}{l}" + r" \\ ".join(rf"{_tx(a)} \\ \quad {_tx(b)}" for a, b in pairs) + r"\end{array}"


def _sep():
    return pick(" ; ", "; ")


def _array(spec, header, rows):
    """A LaTeX array: column spec, header cells (LaTeX) and rows of LaTeX cells."""
    body = [" & ".join(header) + r" \\ \hline"] + [" & ".join(r) + r" \\" for r in rows]
    return r"\begin{array}{" + spec + "}" + " ".join(body).rstrip("\\ ") + r"\end{array}"


def _table(spec, header, rows, text, narrow=None, caption=None):
    it = item(latex=_array(spec, header, rows), text=text, caption=caption)
    if narrow:
        it["narrow"] = _array(*narrow)
    return it


def _num(s):
    return Fraction(s)


# ================================================================== seat apportionment

_METHODS = (                      # (key, pattern, needs a word about seats nearby)
    ("droop", r"\bdroop\b", True),
    ("stl_mod", r"sainte?[- ]lagu[eë]\s+modifi[ée]e?|modified\s+sainte?[- ]lagu[eë]|sainte?[- ]lagu[eë]\s*\(?\s*1[.,]4\b", False),
    ("stl", r"sainte?[- ]lagu[eë]", False),
    ("stl", r"\bwebster\b", True),
    ("dhondt", r"\bd\s*'\s*hondt\b|\bhondt\b", False),
    ("dhondt", r"\bjefferson\b", True),
    ("hh", r"huntington[- ]hill", False),
    ("hh", r"\bhill\b|proportions?\s+[ée]gales|equal\s+proportions", True),
    ("hare", r"plus\s+forts?\s+restes?|largest[- ]remainders?|quota\s+de\s+hare|hare\s+quota", False),
    ("hare", r"\bhamilton\b|\bhare\b|\bvinton\b", True),
    ("adams", r"\badams\b(?![- ]?(?:bashforth|moulton))|plus\s+petits?\s+diviseurs|smallest\s+divisors?", True),
)
_SEAT_WORDS = r"si[eè]ges?|seats?|mandats?|d[ée]put[ée]s|[ée]lus|representatives|repr[ée]sentants"
_CONTEXT = re.compile(rf"\b(?:{_SEAT_WORDS}|apportion(?:ment)?|r[ée]partition|r[ée]partir|attribution|allocation|allocate|"
                      r"listes?|partis?|parties|party|voix|votes)\b", re.I)
_GENERIC = re.compile(r"r[ée]partition\s+(?:des\s+|de\s+\d+\s+)?si[eè]ges|r[ée]partir\s+\d+\s+si[eè]ges|attribution\s+des\s+si[eè]ges|"
                      r"\bapportion(?:ment)?\b|seat\s+(?:allocation|apportionment|distribution)|allocat(?:e|ion\s+of)\s+(?:\d+\s+)?seats|"
                      r"distribut(?:e|ion\s+of)\s+(?:\d+\s+)?seats|repr[ée]sentation\s+proportionnelle|proportional\s+representation", re.I)
_SEATS = re.compile(rf"\b(\d+)\s*(?:{_SEAT_WORDS})\b|\b(?:si[eè]ges?|seats?|house\s+size)\s*[:=]\s*(\d+)\b", re.I)
_THRESHOLD = re.compile(r"\b(?:seuil|threshold|barre|clause)\s*(?:[ée]lectoral\s*|minimum\s*|de\s+barrage\s*)?(?:de\s+|of\s+|à\s+|a\s+|:\s*|=\s*)?"
                        r"(\d+(?:\.\d+)?)\s*%|\b(\d+(?:\.\d+)?)\s*%\s*(?:threshold|seuil)", re.I)
_LEAD = re.compile(r"^(?:\s+|[:\-–,;.]|(?:un|une|(?-i:an?)|r[ée]partition|r[ée]partir|attribution|allocation|allocate|distribute|distribution|apportionment|"
                   r"apportion|des|de|du|la|le|les|d'|par|avec|with|using|method|m[ée]thode|the|of|for|pour|entre|between|among|parmi|"
                   r"partis?|parties|listes?|lists?|candidats?|candidates?|r[ée]sultats?|results?|scrutin|[ée]lection|election|voix|votes|"
                   r"si[eè]ges?|seats?|quotients?|highest|averages?|plus|fortes?|moyennes?|proportionnelle|proportional|"
                   r"repr[ée]sentation|representation|et|and|states?|[ée]tats?|populations?)\b)+", re.I)
_UNIT = r"(?:voix|votes?|suffrages?|bulletins?|ballots?|habitants?|inhabitants?|people|personnes|population)"


def _parties(text):
    """[(name, votes)] from « A 40000 B 30000 », « Verts : 12.5 %, Rouges : 47.5 % », "Alpha=100, Beta=80"."""
    numbers = re.compile(r"\d+(?:\.\d+)?")
    segs = [_LEAD.sub("", s).strip(" .:") for s in re.split(r"\s*[;,|]\s*|\s+(?:et|and)\s+", text)]
    segs = [s for s in segs if s]
    while segs and not numbers.search(segs[0]):          # what is left of the request (« avec un »)
        segs.pop(0)
    while segs and not numbers.search(segs[-1]):
        segs.pop()
    text = " ".join(segs)
    out = []
    if len(segs) >= 2 and all(len(numbers.findall(s)) == 1 for s in segs):
        for s in segs:
            m = re.match(rf"^(.*?)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(%)?\s*(?:{_UNIT})?\s*(?:pour\s+|for\s+)?(.*?)$", s, re.I)
            name = (m.group(1) or m.group(4)).strip(" :=()")
            if not name or numbers.search(name):
                return None
            out.append((name, _num(m.group(2)), bool(m.group(3))))
    else:
        rest = text
        for m in re.finditer(rf"(?<![\w'])([^\W\d_][\w'\-]*)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(%)?(?:\s*{_UNIT}\b)?", text, re.I):
            out.append((m.group(1), _num(m.group(2)), bool(m.group(3))))
            rest = rest.replace(m.group(0), " ", 1)
        if re.search(r"\d", rest):              # a number that belongs to no party
            return None
    names = [n.lower() for n, _, _ in out]
    if len(out) < 2 or len(set(names)) != len(names):
        return None
    return out


def _mname(m):
    return {"dhondt": "D'Hondt", "stl": "Sainte-Laguë", "stl_mod": T("Sainte-Laguë modifiée (1.4)"),
            "hare": T("plus forts restes (Hare)"), "droop": T("plus forts restes (Droop)"), "hh": "Huntington-Hill",
            "adams": "Adams"}[m]


def _mshort(m):
    return {"dhondt": "DH", "stl": "SL", "stl_mod": "SM", "hare": "Ha", "droop": "Dr", "hh": "HH", "adams": "Ad"}[m]


def _prio(method, v, k):
    """Exact priority of a party with ``v`` votes and ``k`` seats for its next seat (Huntington-Hill: squared)."""
    if method == "dhondt":
        return v / (k + 1)
    if method == "stl":
        return v / (2 * k + 1)
    if method == "stl_mod":
        return v / (Fraction(7, 5) if k == 0 else 2 * k + 1)
    if method == "hh":
        return v * v / (k * (k + 1))
    return v / k                                 # adams


def _quotient(method, v, k):
    return math.sqrt(float(_prio(method, v, k))) if method == "hh" else float(_prio(method, v, k))


def _divisor_tex(method, k):
    if method == "dhondt":
        return str(k + 1)
    if method == "stl":
        return str(2 * k + 1)
    if method == "stl_mod":
        return "1.4" if k == 0 else str(2 * k + 1)
    if method == "hh":
        return rf"\sqrt{{{k * (k + 1)}}}"
    return str(k)


def _divisor(method, votes, S):
    """Highest averages: seats, the order of the seats [(party, quotient or None)], a tie at the last seat."""
    n = len(votes)
    seats, order = [0] * n, []
    if method in ("hh", "adams"):               # a zero divisor: one seat each before anything else
        elig = [i for i, v in enumerate(votes) if v > 0]
        if S < len(elig):
            return None
        for i in elig:
            seats[i] = 1
            order.append((i, None))
    last = None
    while sum(seats) < S:
        best = max((i for i in range(n) if votes[i] > 0), key=lambda i: (_prio(method, votes[i], seats[i]), votes[i], -i))
        last = _prio(method, votes[best], seats[best])
        order.append((best, _quotient(method, votes[best], seats[best])))
        seats[best] += 1
    nxt = max((_prio(method, votes[i], seats[i]) for i in range(n) if votes[i] > 0), default=None)
    return {"seats": seats, "order": order, "tie": last is not None and nxt == last}


def _remainder(kind, votes, S):
    """Largest remainder: quota, exact shares, integer parts, remainders, extra seats, seats, tie."""
    V = sum(votes)
    if kind == "hare":
        quota = V / S
    elif all(v.denominator == 1 for v in votes):
        quota = Fraction(math.floor(V / (S + 1)) + 1)
    else:
        quota = V / (S + 1)
    shares = [v / quota for v in votes]
    base = [math.floor(s) for s in shares]
    rem = [s - b for s, b in zip(shares, base)]
    left = S - sum(base)
    if left < 0:
        return None
    ranked = sorted(range(len(votes)), key=lambda i: (-rem[i], -votes[i], i))
    extra = [0] * len(votes)
    for i in ranked[:left]:
        extra[i] = 1
    tie = 0 < left < len(votes) and rem[ranked[left - 1]] == rem[ranked[left]]
    return {"quota": quota, "shares": shares, "base": base, "rem": rem, "extra": extra,
            "seats": [b + e for b, e in zip(base, extra)], "tie": tie}


def _allocate(method, votes, S):
    return _remainder(method, votes, S) if method in ("hare", "droop") else _divisor(method, votes, S)


def _describe(method):
    if method == "dhondt":
        return T("Chaque siège va à la liste dont le quotient voix ÷ (sièges déjà obtenus + 1) est le plus grand. "
                 "La méthode favorise légèrement les grandes listes.")
    if method == "stl":
        return T("Chaque siège va à la liste dont le quotient voix ÷ (2 × sièges déjà obtenus + 1) est le plus grand : diviseurs 1, 3, 5, 7… "
                 "La méthode est plus neutre entre grandes et petites listes que D'Hondt.")
    if method == "stl_mod":
        return T("Sainte-Laguë avec un premier diviseur de 1.4 au lieu de 1 (diviseurs 1.4, 3, 5, 7…) : "
                 "le premier siège d'une petite liste coûte plus cher (Norvège, Suède).")
    if method == "hare":
        return T("Chaque liste reçoit la partie entière de voix ÷ quota, avec le quota de Hare q = V ÷ S ; "
                 "les sièges restants vont aux plus forts restes (méthode de Hamilton).")
    if method == "droop":
        return T("Chaque liste reçoit la partie entière de voix ÷ quota, avec le quota de Droop q = ⌊V ÷ (S + 1)⌋ + 1 ; "
                 "les sièges restants vont aux plus forts restes.")
    if method == "hh":
        return T("Chaque liste reçoit d'abord un siège ; chaque siège suivant va au plus grand quotient voix ÷ √(k(k + 1)), "
                 "k étant le nombre de sièges déjà obtenus (Chambre des représentants des États-Unis).")
    return T("Chaque liste reçoit d'abord un siège ; chaque siège suivant va au plus grand quotient voix ÷ k, "
             "k étant le nombre de sièges déjà obtenus. La méthode favorise les petites listes.")


def _gallagher(votes, seats):
    V, S = sum(votes), sum(seats)
    return math.sqrt(sum((100 * float(v / V) - 100 * s / S) ** 2 for v, s in zip(votes, seats)) / 2)


def _seat_table(names, votes, seats, S):
    V = sum(votes)
    rows, nrows = [], []
    for n, v, s in zip(names, votes, seats):
        rows.append([_nt(n), _fmt(v), _pct_l(v / V), _fmt(float(v / V) * S, 2), r"\mathbf{" + str(s) + "}"])
        nrows.append([_nt(n), _pct_l(v / V), _fmt(float(v / V) * S, 2), r"\mathbf{" + str(s) + "}"])
    head = [_nt(pick("Liste", "Party")), _nt(T("Voix")), r"\%", _nt(T("Quota exact")), _nt(T("Sièges"))]
    nhead = [_nt(pick("Liste", "Party")), r"\%", _nt(T("Quota")), _nt(T("Sièges"))]
    text = _sep().join(f"{n}{colon()}{s}" for n, s in zip(names, seats))
    return _table("l|rrr|r", head, rows, text, narrow=("l|rr|r", nhead, nrows),
                  caption=T("quota exact = voix ÷ total × %(S)s sièges", S=S))


def _quotient_table(method, names, votes, alloc):
    seats = alloc["seats"]
    k0 = 1 if method in ("hh", "adams") else 0
    K = max(seats) - k0 + 1
    if K < 1 or len(names) > 12:
        return None
    K = min(K, 10)
    ks = list(range(k0, k0 + K))
    head = [""] + [r"\div " + _divisor_tex(method, k) for k in ks] + [_nt(T("Sièges"))]
    rows = []
    lines = []
    for i, n in enumerate(names):
        cells, tcells = [], []
        for k in ks:
            if votes[i] == 0:
                cells.append("0")
                tcells.append("0")
                continue
            qv = _qfmt(_quotient(method, votes[i], k))
            cells.append(r"\mathbf{" + qv + "}" if k < seats[i] else qv)
            tcells.append(qv + ("*" if k < seats[i] else ""))
        rows.append([_nt(n)] + cells + [str(seats[i])])
        lines.append(f"{n}{colon()}" + ", ".join(tcells) + f" → {seats[i]}")
    text = _sep().join(lines)
    if len(names) <= 5:                          # narrow screens: parties as columns, large quotients in thousands
        big = max(_quotient(method, v, k0) for v in votes if v > 0) >= 100000
        nhead = [r"\times 1000" if big else ""] + [_nt(n) for n in names]
        nrows = []
        for k in ks:
            row = [r"\div " + _divisor_tex(method, k)]
            for i in range(len(names)):
                if votes[i] == 0:
                    row.append("0")
                    continue
                x = _quotient(method, votes[i], k)
                cell = _fmt(x / 1000, 1) if big else _qfmt(x)
                row.append(r"\mathbf{" + cell + "}" if k < seats[i] else cell)
            nrows.append(row)
        nrows.append([_nt(T("Sièges"))] + [str(s) for s in seats])
        narrow = ("r|" + "r" * len(names), nhead, nrows)
    else:
        narrow = None
    cap = T("en gras : quotients qui obtiennent un siège") + (pick(" ; ", "; ") + T("premier siège d'office pour chaque liste")
                                                              if k0 else "")
    return _table("l|" + "r" * len(ks) + "|r", head, rows, text, narrow=narrow, caption=cap)


def _order_note(method, names, alloc):
    sep, col = pick("\u00a0; ", "; "), pick("\u00a0: ", ": ")      # no line break before « ; » or « : »
    parts, k = [], 0
    auto = [names[i] for i, qv in alloc["order"] if qv is None]
    for i, qv in alloc["order"]:
        if qv is None:
            continue
        k += 1
        parts.append(f"{len(auto) + k}{col}{names[i]} ({_qfmt(qv)})")
    head = T("sièges 1 à %(n)s d'office (%(names)s)", n=len(auto), names=", ".join(auto)) + sep if auto else ""
    return note(head + sep.join(parts))


def _remainder_table(method, names, votes, alloc):
    qtex = _fmt(alloc["quota"], 2)
    V = sum(votes)
    S = sum(alloc["seats"])
    if method == "hare":
        formula = item(latex=rf"q = \frac{{V}}{{S}} = \frac{{{_fmt(V)}}}{{{S}}} = {qtex}", text=f"q = V/S = {_fmt(V)}/{S} = {qtex}",
                       caption=T("quota de Hare"))
    elif all(v.denominator == 1 for v in votes):
        formula = item(latex=rf"q = \left\lfloor \frac{{V}}{{S + 1}} \right\rfloor + 1 = \left\lfloor \frac{{{_fmt(V)}}}{{{S + 1}}} \right\rfloor + 1 = {qtex}",
                       text=f"q = ⌊V/(S + 1)⌋ + 1 = ⌊{_fmt(V)}/{S + 1}⌋ + 1 = {qtex}", caption=T("quota de Droop"))
    else:
        formula = item(latex=rf"q = \frac{{V}}{{S + 1}} = \frac{{{_fmt(V)}}}{{{S + 1}}} = {qtex}", text=f"q = V/(S + 1) = {_fmt(V)}/{S + 1} = {qtex}",
                       caption=T("quota de Droop (voix non entières : sans arrondi)"))
    head = [_nt(pick("Liste", "Party")), _nt(T("Voix")) + r" \div q", r"\lfloor\cdot\rfloor", _nt(T("Reste")), "+1", _nt(T("Sièges"))]
    rows, nrows, lines = [], [], []
    for i, n in enumerate(names):
        sh = _fmt(alloc["shares"][i], 3)
        rm = _fmt(alloc["rem"][i], 3)
        plus = "+1" if alloc["extra"][i] else ""
        rows.append([_nt(n), sh, str(alloc["base"][i]), r"\mathbf{" + rm + "}" if plus else rm, plus, r"\mathbf{" + str(alloc["seats"][i]) + "}"])
        nrows.append([_nt(n), sh, plus, r"\mathbf{" + str(alloc["seats"][i]) + "}"])
        lines.append(f"{n}{colon()}{sh} → {alloc['base'][i]}{' + 1' if plus else ''} = {alloc['seats'][i]}")
    table = _table("l|rrr|c|r", head, rows, _sep().join(lines), narrow=("l|r|c|r", [head[0], head[1], "+1", head[5]], nrows),
                   caption=T("%(k)s siège(s) attribué(s) aux quotients, %(r)s aux plus forts restes",
                             k=sum(alloc["base"]), r=sum(alloc["extra"])))
    return [formula, table]


def _comparison(names, votes, S, methods):
    results = [(m, _allocate(m, votes, S)) for m in methods]
    results = [(m, a) for m, a in results if a]
    V = sum(votes)
    head = [_nt(pick("Liste", "Party")), _nt(T("Quota"))] + [_nt(_mshort(m)) for m, _ in results]
    rows = [[_nt(n), _fmt(float(v / V) * S, 2)] + [str(a["seats"][i]) for _, a in results] for i, (n, v) in enumerate(zip(names, votes))]
    nrows = [[_nt(n)] + [str(a["seats"][i]) for _, a in results] for i, n in enumerate(names)]
    text = _sep().join(f"{_mname(m)}{colon()}" + ", ".join(f"{n} {s}" for n, s in zip(names, a["seats"])) for m, a in results)
    cap = T("DH : D'Hondt ; SL : Sainte-Laguë ; Ha et Dr : plus forts restes (Hare, Droop) ; HH : Huntington-Hill ; Ad : Adams")
    if "stl_mod" in methods:
        cap += _sep() + T("SM : Sainte-Laguë modifiée")
    if len(results) < len(methods):
        cap += _sep() + T("Huntington-Hill et Adams exigent au moins un siège par liste")
    if len(names) <= 4:                          # narrow screens: the methods as rows
        narrow = ("l|" + "r" * len(names), [""] + [_nt(n) for n in names],
                  [[_nt(_mshort(m))] + [str(s_) for s_ in a["seats"]] for m, a in results])
    else:
        narrow = ("l|" + "r" * len(results), [head[0]] + head[2:], nrows)
    return _table("l|r|" + "r" * len(results), head, rows, text, narrow=narrow, caption=cap), results


def _apportionment(q, low, res):
    method = None
    for key, pat, needs in _METHODS:
        m = re.search(pat, low)
        if m and (not needs or _CONTEXT.search(low)):
            method = key
            break
    generic = _GENERIC.search(low)
    if not method and not generic:
        return False
    sm = _SEATS.search(low)
    spans = [mm.span() for mm in [sm] if mm]
    tm = _THRESHOLD.search(low)
    if tm:
        spans.append(tm.span())
    for key, pat, needs in _METHODS:
        for mm in re.finditer(pat, low):
            spans.append(mm.span())
    for mm in re.finditer(r"\b(?:m[ée]thode|method|r[èe]gle|rule)\s+(?:de\s+|du\s+|des\s+|d'|of\s+(?:the\s+)?)?|\bquota\s+(?:de\s+)?", low):
        spans.append(mm.span())
    rest = list(q)
    for a, b in spans:
        rest[a:b] = ["|"] + [" "] * (b - a - 1)
    rest = re.sub(r"\(\s*\)", " ", "".join(rest))
    parties = _parties(rest)
    if not sm or not parties:
        if method in ("dhondt", "stl", "stl_mod", "hh") or (method in ("hare", "droop") and "rest" in low) or generic:
            if re.search(r"\d", low) or method:
                raise ParseError(T("Donnez le nombre de sièges et les voix de chaque liste, par ex. « méthode D'Hondt 8 sièges "
                                   "A 100000 B 80000 C 30000 D 20000 »."))
        return False
    S = int(sm.group(1) or sm.group(2))
    if not 1 <= S <= 10000:
        raise ParseError(T("Le nombre de sièges doit être compris entre 1 et 10000."))
    names = [n for n, _, _ in parties]
    votes = [v for _, v, _ in parties]
    pct = any(p for _, _, p in parties)
    if any(v < 0 for v in votes) or sum(votes) == 0:
        raise ParseError(T("Les voix doivent être positives."))
    V = sum(votes)
    excluded = []
    if tm:
        t = Fraction(tm.group(1) or tm.group(2)) / 100
        excluded = [i for i, v in enumerate(votes) if v / V < t]
        if len(excluded) == len(votes):
            raise ParseError(T("Aucune liste n'atteint le seuil."))
    elig = [i for i in range(len(votes)) if i not in excluded]
    e_names = [names[i] for i in elig]
    e_votes = [votes[i] for i in elig]

    title = _mname(method) if method else T("répartition proportionnelle")
    interp = T("%(m)s : %(S)s sièges, %(n)s listes", m=title, S=S, n=len(names))
    if tm:
        interp += ", " + T("seuil de %(t)s", t=_pct_t(Fraction(tm.group(1) or tm.group(2)) / 100, 2))
    res.interpretation(_tx(interp), interp)

    methods = ["dhondt", "stl", "hare", "droop", "hh", "adams"]
    if method == "stl_mod":
        methods.insert(2, "stl_mod")
    if method:
        alloc = _allocate(method, e_votes, S)
        if alloc is None:
            raise ParseError(T("La méthode %(m)s donne d'office un siège à chaque liste : il faut au moins autant de sièges que de listes.",
                               m=_mname(method)))
        seats = [0] * len(votes)
        for j, i in enumerate(elig):
            seats[i] = alloc["seats"][j]
        res.add(T("Répartition des sièges"), _seat_table(names, votes, seats, S), primary=True)
        if alloc["tie"]:
            res.add(T("Égalité"), note(T("Le dernier siège se joue à égalité : la loi électorale doit trancher (ici, la liste la plus "
                                         "nombreuse ou la première citée l'emporte).")), warn=True)
        if method in ("hare", "droop"):
            res.add(T("Calcul"), _remainder_table(method, e_names, e_votes, alloc))
        elif S <= 60:
            qt = _quotient_table(method, e_names, e_votes, alloc)
            if qt:
                res.add(T("Quotients"), qt)
            res.add(T("Ordre d'attribution"), _order_note(method, e_names, alloc))
        comp, _ = _comparison(names if not excluded else e_names, e_votes, S, methods)
        res.add(T("Comparaison des méthodes"), comp)
        res.add(T("Méthode"), [note(_describe(method)),
                               note(T("Indice de disproportionnalité de Gallagher : %(g)s (0 : parfaitement proportionnel).",
                                      g=_fmt(_gallagher(e_votes, alloc["seats"]), 2)))])
    else:
        comp, _ = _comparison(e_names, e_votes, S, methods)
        res.add(T("Comparaison des méthodes"), comp, primary=True)
        res.add(T("Méthodes"), [note(T("Méthodes du plus fort quotient : D'Hondt (diviseurs 1, 2, 3…), Sainte-Laguë (1, 3, 5…), "
                                       "Huntington-Hill (√(k(k + 1))), Adams (k).")),
                                note(T("Méthodes du plus fort reste : quota de Hare V ÷ S ou de Droop ⌊V ÷ (S + 1)⌋ + 1, "
                                       "puis les sièges restants aux plus grands restes.")),
                                note(T("D'Hondt avantage les grandes listes, Adams les petites ; Sainte-Laguë et Hare sont les plus "
                                       "proportionnelles."))])
    if excluded:
        res.add(T("Seuil électoral"), note(T("Sous le seuil, sans siège : %(l)s.", l=", ".join(
            f"{names[i]} ({_pct_t(votes[i] / V, 2)})" for i in excluded))))
    if pct:
        res.add(T("Remarque"), note(T("Les pourcentages servent de poids : seuls leurs rapports comptent.")))
    return True


# ================================================================== preference voting

_NAME = r"[^\W\d_][\w'\-]*"
_RANK = rf"{_NAME}(?:\s*[>≻]\s*{_NAME})+"
_COUNTW = r"(?:votants?|[ée]lecteurs?|[ée]lectrices?|voix|votes?|voters?|ballots?|bulletins?|personnes?|people|fois|times)"
_PROF_BEFORE = re.compile(rf"(\d+)\s*(?:{_COUNTW})?\s*[:=×*]?\s*({_RANK})", re.I)
_PROF_AFTER = re.compile(rf"({_RANK})\s*(?:[:=×*]|\()\s*(\d+)\s*(?:{_COUNTW})?\s*\)?", re.I)
_VOTE_METHODS = (
    ("borda", r"\bborda\b"),
    ("condorcet", r"\bcondorcet\b"),
    ("copeland", r"\bcopeland\b"),
    ("irv", r"vote\s+(?:alternatif|pr[ée]f[ée]rentiel(?:\s+transf[ée]rable)?)|second\s+tour\s+instantan[ée]|instant[- ]runoff|"
            r"ranked[- ]choice|\birv\b|\brcv\b|alternative\s+vote|[ée]limination\s+successive|hare\s+method"),
    ("two_round", r"(?:scrutin\s+(?:majoritaire\s+)?(?:uninominal\s+)?)?(?:à|a)\s+deux\s+tours|two[- ]round|runoff\s+(?:system|election)"),
    ("plurality", r"pluralit[ée]|plurality|majorit[ée]\s+relative|(?:scrutin\s+)?(?:uninominal\s+)?(?:majoritaire\s+)?(?:à|a)\s+un\s+tour|"
                  r"first[- ]past[- ]the[- ]post|\bfptp\b|relative\s+majority"),
)
_ELECTION_CUE = re.compile(r"vainqueur|gagnant|winner|wins|[ée]lu\b|elected|[ée]lection|election|\bvotes?\b|\bvoting\b|scrutin|ballots?|"
                           r"bulletins?|votants?|[ée]lecteurs?|voters?|pr[ée]f[ée]rences?|preferences?|profil|profile|classements?|rankings?",
                           re.I)


def _profile(q):
    """[(count, [candidates in order of preference])] and the candidates, or None."""
    ranks = list(re.finditer(_RANK, q))
    if not ranks:
        return None
    found = None
    before = list(_PROF_BEFORE.finditer(q))
    if before and len(before) == len(ranks):
        found = [(int(m.group(1)), m.group(2)) for m in before]
    else:
        after = list(_PROF_AFTER.finditer(q))
        if after and len(after) == len(ranks):
            found = [(int(m.group(2)), m.group(1)) for m in after]
        elif not re.search(r"\d", re.sub(_RANK, " ", q)):
            found = [(1, m.group(0)) for m in ranks]
    if not found:
        return None
    prof, cands = {}, []
    for c, r in found:
        order = [x.strip() for x in re.split(r"[>≻]", r)]
        if len(set(order)) != len(order):
            return None
        for x in order:
            if x not in cands:
                cands.append(x)
        prof[tuple(order)] = prof.get(tuple(order), 0) + c
    if len(cands) < 2 or len(cands) > 12 or sum(prof.values()) == 0:
        return None
    return [(c, list(o)) for o, c in prof.items()], cands


def _pos(order, cands):
    return {c: (order.index(c) if c in order else len(order)) for c in cands}


def _pairwise(prof, cands):
    d = {a: {b: 0 for b in cands} for a in cands}
    for c, order in prof:
        p = _pos(order, cands)
        for a in cands:
            for b in cands:
                if p[a] < p[b]:
                    d[a][b] += c
    return d


def _first_counts(prof, alive):
    counts = {a: 0 for a in alive}
    exhausted = 0
    for c, order in prof:
        top = next((x for x in order if x in alive), None)
        if top is None:
            exhausted += c
        else:
            counts[top] += c
    return counts, exhausted


def _tops(scores):
    best = max(scores.values())
    return [a for a, s in scores.items() if s == best]


def _who(winners):
    return winners[0] if len(winners) == 1 else T("égalité entre %(l)s", l=", ".join(winners))


def _irv(prof, cands):
    alive, rounds = list(cands), []
    while True:
        counts, _ = _first_counts(prof, alive)
        valid = sum(counts.values())
        top = _tops(counts)
        if len(alive) == 1 or (len(top) == 1 and 2 * counts[top[0]] > valid):
            rounds.append((counts, None))
            return rounds, top if len(alive) > 1 or len(top) == 1 else alive
        low = min(counts.values())
        out = [a for a in alive if counts[a] == low]
        if len(out) == len(alive):
            rounds.append((counts, None))
            return rounds, alive
        rounds.append((counts, out))
        alive = [a for a in alive if a not in out]


def _two_round(prof, cands, d):
    counts, _ = _first_counts(prof, cands)
    total = sum(counts.values())
    top = _tops(counts)
    if len(top) == 1 and 2 * counts[top[0]] > total:
        return counts, None, top
    ranked = sorted(cands, key=lambda a: (-counts[a], cands.index(a)))
    if len(ranked) > 2 and counts[ranked[1]] == counts[ranked[2]]:
        return counts, None, []                 # who goes to the second round is undecided
    a, b = ranked[0], ranked[1]
    runoff = {a: d[a][b], b: d[b][a]}
    return counts, runoff, _tops(runoff)


def _borda(prof, cands):
    m = len(cands)
    pts = {a: 0 for a in cands}
    for c, order in prof:
        for i, x in enumerate(order):
            pts[x] += c * (m - 1 - i)
    return pts


def _condorcet(d, cands):
    win = [a for a in cands if all(d[a][b] > d[b][a] for b in cands if b != a)]
    lose = [a for a in cands if all(d[a][b] < d[b][a] for b in cands if b != a)]
    return (win[0] if win else None), (lose[0] if lose else None)


def _cycle(d, cands):
    """A cycle of the strict majority relation, as [a, b, …, a], or None."""
    beats = {a: [b for b in cands if b != a and d[a][b] > d[b][a]] for a in cands}
    state, path = {}, []

    def visit(a):
        state[a] = 1
        path.append(a)
        for b in beats[a]:
            if state.get(b) == 1:
                return path[path.index(b):] + [b]
            if b not in state:
                found = visit(b)
                if found:
                    return found
        path.pop()
        state[a] = 2
        return None

    for a in cands:
        if a not in state:
            found = visit(a)
            if found:
                return found
    return None


def _copeland(d, cands):
    return {a: sum(1 for b in cands if b != a and d[a][b] > d[b][a]) - sum(1 for b in cands if b != a and d[a][b] < d[b][a])
            for a in cands}


def _vname(m):
    return {"borda": T("méthode de Borda"), "condorcet": T("méthode de Condorcet"), "copeland": T("méthode de Copeland"),
            "irv": T("vote alternatif (second tour instantané)"), "two_round": T("scrutin à deux tours"),
            "plurality": T("scrutin majoritaire à un tour")}[m]


def _rank_tex(order):
    return r" \succ ".join(_nt(x) for x in order)


def _counts_text(counts):
    return ", ".join(f"{a} {n}" for a, n in sorted(counts.items(), key=lambda u: -u[1]))


def _preference_vote(q, low, res):
    if re.search(r"\bjury\b|th[ée]or[èe]me", low):
        return False
    method = next((k for k, pat in _VOTE_METHODS if re.search(pat, low)), None)
    parsed = _profile(q)
    if re.search(r"paradoxe\s+de\s+condorcet|condorcet(?:'s)?\s+paradox", low) and not parsed:
        parsed = ([(1, ["A", "B", "C"]), (1, ["B", "C", "A"]), (1, ["C", "A", "B"])], ["A", "B", "C"])
        method = "condorcet"
    if not parsed:
        if method in ("borda", "condorcet", "copeland", "irv") and not re.search(r"[<>=]", low):
            raise ParseError(T("Donnez les préférences des votants, par ex. « Borda 5 votants A>B>C, 3 votants B>C>A, "
                               "2 votants C>A>B »."))
        return False
    prof, cands = parsed
    if not method and (not _ELECTION_CUE.search(low) or sum(c for c, _ in prof) < 2):
        return False
    n = sum(c for c, _ in prof)
    d = _pairwise(prof, cands)
    title = _vname(method) if method else T("élection")
    interp = T("%(m)s : %(n)s votants, %(c)s candidats", m=title, n=n, c=len(cands))
    res.interpretation(_tx(interp), interp)

    winners = {}
    pc, _ = _first_counts(prof, cands)
    winners["plurality"] = _tops(pc)
    tr_first, tr_runoff, winners["two_round"] = _two_round(prof, cands, d)
    irv_rounds, winners["irv"] = _irv(prof, cands)
    bp = _borda(prof, cands)
    winners["borda"] = _tops(bp)
    cw, cl = _condorcet(d, cands)
    cycle = None if cw else _cycle(d, cands)
    winners["condorcet"] = [cw] if cw else []
    cs = _copeland(d, cands)
    winners["copeland"] = _tops(cs)

    def none_label(m):
        if m == "two_round":
            return T("indéterminé (égalité)")
        return T("aucun (cycle)") if cycle else T("aucun")

    def comparison():
        order = ["plurality", "two_round", "irv", "borda", "condorcet", "copeland"]
        pairs = [(_vname(m), _who(winners[m]) if winners[m] else none_label(m)) for m in order]
        text = _sep().join(f"{a}{colon()}{b}" for a, b in pairs)
        it = _table("l|l", [_nt(T("Méthode")), _nt(T("Vainqueur"))], [[_tx(a), _tx(b)] for a, b in pairs], text)
        it["narrow"] = _two_lines(pairs)
        return it

    if not method:
        res.add(T("Vainqueur selon la méthode"), comparison(), primary=True)
    elif method == "borda":
        res.add(T("Vainqueur"), item(latex=_nt(_who(winners["borda"])) + r"\ (" + str(max(bp.values())) + r"\ \text{" + T("points") + "})",
                                     text=f"{_who(winners['borda'])} ({max(bp.values())} {T('points')})"), primary=True)
        m = len(cands)
        rows = []
        for a in sorted(cands, key=lambda x: -bp[x]):
            terms = [(c, m - 1 - order.index(a)) for c, order in prof if a in order]
            calc = " + ".join(f"{c} \\times {p}" for c, p in terms) or "0"
            rows.append([_nt(a), calc, r"\mathbf{" + str(bp[a]) + "}"])
        text = _sep().join(f"{a}{colon()}{bp[a]}" for a in sorted(cands, key=lambda x: -bp[x]))
        res.add(T("Points de Borda"), _table("l|l|r", [_nt(T("Candidat")), _nt(T("Calcul")), _nt(T("Points"))], rows, text,
                                             narrow=("l|r", [_nt(T("Candidat")), _nt(T("Points"))], [[r[0], r[2]] for r in rows]),
                                             caption=T("%(m)s points pour un premier rang, puis un de moins à chaque rang, 0 au dernier",
                                                       m=m - 1)))
    elif method in ("condorcet", "copeland"):
        if method == "condorcet":
            if cw:
                verdict = cw
            elif cycle:
                verdict = T("aucun : cycle %(c)s", c=" > ".join(cycle))
            else:
                verdict = T("aucun : aucun candidat ne bat tous les autres (duel à égalité)")
            res.add(T("Vainqueur de Condorcet"), item(latex=_nt(verdict), text=verdict), primary=True)
        else:
            res.add(T("Vainqueur"), item(latex=_nt(_who(winners["copeland"])), text=_who(winners["copeland"])), primary=True)
            res.add(T("Score de Copeland"), item(latex=r",\ ".join(f"{_nt(a)}: {cs[a]:+d}" for a in cands),
                                                 text=_sep().join(f"{a}{colon()}{cs[a]:+d}" for a in cands),
                                                 caption=T("victoires moins défaites en duel")))
    elif method == "irv":
        res.add(T("Vainqueur"), item(latex=_nt(_who(winners["irv"])), text=_who(winners["irv"])), primary=True)
    elif method == "two_round":
        verdict = _who(winners["two_round"]) if winners["two_round"] else none_label("two_round")
        res.add(T("Vainqueur"), item(latex=_nt(verdict), text=verdict), primary=True)
    else:
        res.add(T("Vainqueur"), item(latex=_nt(_who(winners["plurality"])), text=_who(winners["plurality"])), primary=True)

    rows = [[str(c), _rank_tex(order)] for c, order in sorted(prof, key=lambda u: -u[0])]
    res.add(T("Profil des préférences"), _table("r|l", [_nt(T("Votants")), _nt(T("Classement"))], rows,
                                                _sep().join(f"{c}{colon()}{' > '.join(o)}" for c, o in sorted(prof, key=lambda u: -u[0]))))

    if method in ("plurality", "two_round"):
        res.add(T("Premier tour"), item(latex=r",\ ".join(f"{_nt(a)}: {tr_first[a]}" for a in cands),
                                        text=_counts_text(tr_first), caption=T("premiers choix")))
        if method == "two_round":
            if not winners["two_round"]:
                res.add(T("Second tour"), note(T("Indéterminé : égalité pour la qualification au second tour.")))
            elif tr_runoff:
                res.add(T("Second tour"), item(latex=r",\ ".join(f"{_nt(a)}: {v}" for a, v in tr_runoff.items()),
                                               text=_counts_text(tr_runoff),
                                               caption=T("les deux premiers du premier tour, départagés par les préférences")))
            else:
                res.add(T("Second tour"), note(T("Inutile : majorité absolue dès le premier tour.")))
    if method == "irv":
        lines = []
        for k, (counts, out) in enumerate(irv_rounds, 1):
            what = T("éliminé : %(l)s", l=", ".join(out)) if out else T("majorité absolue")
            lines.append(T("tour %(k)s", k=k) + pick("\u00a0: ", ": ") + _counts_text(counts) + f" ({what})")
        res.add(T("Tours"), note(pick("\u00a0; ", "; ").join(lines)))
    if method in ("condorcet", "copeland") or not method:
        if len(cands) <= 6:
            head = [""] + [_nt(b) for b in cands]
            mrows = [[_nt(a)] + ["-" if a == b else (r"\mathbf{" + str(d[a][b]) + "}" if d[a][b] > d[b][a] else str(d[a][b]))
                                 for b in cands] for a in cands]
            duels = []
            for a, b in combinations(cands, 2):
                if d[a][b] == d[b][a]:
                    duels.append(f"{a} = {b} ({d[a][b]}–{d[b][a]})")
                elif d[a][b] > d[b][a]:
                    duels.append(f"{a} > {b} ({d[a][b]}–{d[b][a]})")
                else:
                    duels.append(f"{b} > {a} ({d[b][a]}–{d[a][b]})")
            res.add(T("Duels"), _table("l|" + "r" * len(cands), head, mrows, _sep().join(duels),
                                       caption=T("ligne contre colonne : nombre de votants qui préfèrent le candidat de la ligne")))
        if cycle:
            res.add(T("Paradoxe de Condorcet"), note(T("Aucun candidat ne bat tous les autres en duel : la majorité n'est pas "
                                                       "transitive (%(c)s). Les méthodes de Borda, de Copeland ou le vote "
                                                       "alternatif tranchent autrement.", c=" > ".join(cycle))))
        elif not cw:
            res.add(T("Pas de vainqueur de Condorcet"), note(T("Aucun candidat ne bat tous les autres : au moins un duel se "
                                                                "termine à égalité.")))
        elif cl:
            res.add(T("Perdant de Condorcet"), note(T("%(c)s perd tous ses duels.", c=cl)))
    if method:
        res.add(T("Comparaison des méthodes"), comparison())
    return True


# ================================================================== weighted voting games

_POWER_CUE = re.compile(r"banzhaf|shapley|indices?\s+de\s+pouvoir|power\s+ind(?:ex|ices)|pouvoir\s+de\s+vote|voting\s+power|"
                        r"jeu\s+de\s+vote|weighted\s+voting|vote\s+pond[ée]r[ée]|coalitions?\s+gagnantes?|winning\s+coalitions?|"
                        r"joueurs?\s+pivots?|pivotal\s+players?|veto\s+players?|droit\s+de\s+v[ée]to|dictat(?:or|eur)", re.I)
_WEIGHT = r"(?:[^\W\d_]\w*\s*[=:]\s*)?\d+(?:\.\d+)?"
_GAME = re.compile(rf"\[\s*(\d+(?:\.\d+)?)\s*[;:]\s*({_WEIGHT}(?:\s*,\s*{_WEIGHT})+)\s*\]")
_GAME_WORDS = re.compile(rf"quota\s*(?:de\s+|of\s+|=\s*|:\s*)?(\d+(?:\.\d+)?)\s*,?\s*(?:et\s+|and\s+)?(?:les\s+|the\s+)?"
                         rf"(?:poids|weights?)\s*(?:de\s+|of\s+|=\s*|:\s*)?({_WEIGHT}(?:\s*,?\s*{_WEIGHT})+)", re.I)


def _subsets_by_size_weight(ws, W):
    n = len(ws)
    cnt = [[0] * (W + 1) for _ in range(n + 1)]
    cnt[0][0] = 1
    for wi in ws:
        for s in range(n - 1, -1, -1):
            row, nxt = cnt[s], cnt[s + 1]
            for w in range(W - wi, -1, -1):
                if row[w]:
                    nxt[w + wi] += row[w]
    return cnt


def _power(ws, q):
    """Banzhaf swings and Shapley-Shubik pivots (exact fractions) of the game [q; ws] (integer weights)."""
    n, W = len(ws), sum(ws)
    swings, shapley = [], []
    fact = [math.factorial(k) for k in range(n + 1)]
    if n <= 14:
        for i, wi in enumerate(ws):
            others = [w for j, w in enumerate(ws) if j != i]
            sw, sh = 0, Fraction(0)
            for mask in range(1 << (n - 1)):
                w = s = 0
                for j in range(n - 1):
                    if mask >> j & 1:
                        w += others[j]
                        s += 1
                if q - wi <= w < q:
                    sw += 1
                    sh += Fraction(fact[s] * fact[n - s - 1], fact[n])
            swings.append(sw)
            shapley.append(sh)
        return swings, shapley
    if n * n * W > 3 * 10 ** 7:
        raise ParseError(T("Jeu trop grand : au plus 14 joueurs, ou des poids entiers plus petits."))
    cnt = _subsets_by_size_weight(ws, W)
    for wi in ws:
        out = [[0] * (W + 1) for _ in range(n)]
        for s in range(n):
            for w in range(W + 1):
                out[s][w] = cnt[s][w] - (out[s - 1][w - wi] if s >= 1 and w >= wi else 0)
        sw, sh = 0, Fraction(0)
        for s in range(n):
            c = sum(out[s][w] for w in range(max(q - wi, 0), min(q, W + 1)))
            sw += c
            sh += Fraction(c * fact[s] * fact[n - s - 1], fact[n])
        swings.append(sw)
        shapley.append(sh)
    return swings, shapley


def _frac_tex(f):
    return str(f.numerator) if f.denominator == 1 else rf"\frac{{{f.numerator}}}{{{f.denominator}}}"


def _frac_txt(f):
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def _power_index(q, low, res):
    if not _POWER_CUE.search(low):
        return False
    m = _GAME.search(q) or _GAME_WORDS.search(q)
    if not m:
        if re.search(r"banzhaf|shapley[- ]shubik", low):
            raise ParseError(T("Donnez le jeu sous la forme [quota; poids], par ex. « indice de Banzhaf [6; 4, 3, 2] »."))
        return False
    raw = [w.strip() for w in re.split(r"\s*,\s*|\s+(?=[^\W\d_]\w*\s*[=:])|\s+(?=\d)", m.group(2).strip()) if w.strip()]
    names, weights = [], []
    for k, w in enumerate(raw):
        mm = re.match(r"^(?:([^\W\d_]\w*)\s*[=:]\s*)?(\d+(?:\.\d+)?)$", w)
        if not mm:
            return False
        names.append(mm.group(1))
        weights.append(Fraction(mm.group(2)))
    n = len(weights)
    if n < 2 or n > 40:
        raise ParseError(T("Entre 2 et 40 joueurs sont attendus."))
    letters = [chr(65 + k) if n <= 26 else f"P{k + 1}" for k in range(n)]
    names = [nm or letters[k] for k, nm in enumerate(names)]
    if len(set(names)) != n:
        return False
    quota = Fraction(m.group(1))
    scale = 1
    for f in weights + [quota]:
        scale = scale * f.denominator // math.gcd(scale, f.denominator)
    ws = [int(w * scale) for w in weights]
    qi = math.ceil(quota * scale)
    W = sum(ws)
    if qi > W:
        raise ParseError(T("Le quota dépasse le poids total : aucune coalition ne gagne."))
    if qi <= 0:
        raise ParseError(T("Le quota doit être positif."))
    swings, shapley = _power(ws, qi)
    total = sum(swings)
    which = "shapley" if re.search(r"shapley", low) and not re.search(r"banzhaf", low) else "banzhaf"

    wtxt = ", ".join((f"{nm}={_fmt(w)}" if nm != letters[k] else _fmt(w)) for k, (nm, w) in enumerate(zip(names, weights)))
    res.interpretation(r"\text{" + T("jeu de vote pondéré") + r"}\ [" + _fmt(quota) + r";\ " + ", ".join(_fmt(w) for w in weights) + "]",
                       T("jeu de vote pondéré") + f" [{_fmt(quota)}; {wtxt}]")

    def banzhaf():
        rows, nrows = [], []
        for k in range(n):
            b = Fraction(swings[k], total) if total else Fraction(0)
            rows.append([_nt(names[k]), _fmt(weights[k]), str(swings[k]), _frac_tex(b), _pct_l(b)])
            nrows.append([_nt(names[k]), _frac_tex(b), _pct_l(b)])
        text = _sep().join(f"{names[k]}{colon()}{_frac_txt(Fraction(swings[k], total) if total else Fraction(0))}"
                           f" ({_pct_t(Fraction(swings[k], total) if total else 0)})" for k in range(n))
        return _table("l|r|r|r|r", [_nt(T("Joueur")), _nt(T("Poids")), _nt(T("Décisif")), r"\beta", r"\%"], rows, text,
                      narrow=("l|r|r", [_nt(T("Joueur")), r"\beta", r"\%"], nrows),
                      caption=T("décisif : nombre de coalitions gagnantes que le joueur fait perdre en les quittant (%(t)s au total)",
                                t=total))

    def shapley_table():
        rows, nrows = [], []
        for k in range(n):
            f = shapley[k]
            rows.append([_nt(names[k]), _fmt(weights[k]), _frac_tex(f), _pct_l(f)])
            nrows.append([_nt(names[k]), _frac_tex(f), _pct_l(f)])
        text = _sep().join(f"{names[k]}{colon()}{_frac_txt(shapley[k])} ({_pct_t(shapley[k])})" for k in range(n))
        return _table("l|r|r|r", [_nt(T("Joueur")), _nt(T("Poids")), r"\varphi", r"\%"], rows, text,
                      narrow=("l|r|r", [_nt(T("Joueur")), r"\varphi", r"\%"], nrows),
                      caption=T("part des %(n)s! ordres d'arrivée où le joueur fait basculer la coalition", n=n))

    if which == "banzhaf":
        res.add(T("Indice de Banzhaf"), banzhaf(), primary=True)
        res.add(T("Indice de Shapley-Shubik"), shapley_table())
    else:
        res.add(T("Indice de Shapley-Shubik"), shapley_table(), primary=True)
        res.add(T("Indice de Banzhaf"), banzhaf())
    if n <= 8:
        mins = []
        for size in range(1, n + 1):
            for c in combinations(range(n), size):
                w = sum(ws[k] for k in c)
                if w >= qi and all(w - ws[k] < qi for k in c):
                    mins.append(c)
        if mins:
            res.add(T("Coalitions gagnantes minimales"), item(
                latex=r",\ ".join(r"\{" + ", ".join(_nt(names[k]) for k in c) + r"\}" for c in mins),
                text=_sep().join("{" + ", ".join(names[k] for k in c) + "}" for c in mins)))
    props = []
    for k in range(n):
        if ws[k] >= qi:
            props.append(T("%(p)s est un dictateur : son poids atteint seul le quota.", p=names[k]))
        elif W - ws[k] < qi:
            props.append(T("%(p)s a un droit de veto : aucune coalition ne gagne sans lui.", p=names[k]))
        if swings[k] == 0:
            props.append(T("%(p)s est un joueur muet : il n'est jamais décisif, malgré un poids de %(w)s.", p=names[k], w=_fmt(weights[k])))
    if 2 * qi <= W:
        props.append(T("Jeu impropre : le quota ne dépasse pas la moitié du poids total (%(W)s), deux coalitions disjointes peuvent gagner.",
                       W=_fmt(Fraction(W, scale))))
    if props:
        res.add(T("Propriétés"), [note(p) for p in props])
    res.add(T("Définitions"), [item(latex=r"\beta_i = \frac{\eta_i}{\sum_j \eta_j}", text="βi = ηi / Σ ηj",
                                    caption=T("Banzhaf : ηi coalitions où le joueur i est décisif")),
                               item(latex=r"\varphi_i = \sum_{S \not\ni i} \frac{|S|!\,(n - |S| - 1)!}{n!}",
                                    text="φi = Σ |S|! (n − |S| − 1)! / n!",
                                    caption=T("Shapley-Shubik : somme sur les coalitions S que i fait passer de perdante à gagnante"))])
    return True


def handle_voting(q, res):
    q = q.strip().rstrip(" ?")
    low = q.lower().replace("’", "'")
    return _power_index(q, low, res) or _preference_vote(q, low, res) or _apportionment(q, low, res)
