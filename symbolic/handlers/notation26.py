"""Round 26 (part A): small notations met in exercises and searches — comparisons of numbers (« 3 > 2 > 1 », « is 5 > 3 »),
sorting a list, tables of powers and perfect squares, the sign of a number, the value of a continued fraction [a0; a1, …],
enlargement ratios, the sagitta of an arc and the Bernoulli numbers."""

from __future__ import annotations

import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, parse_math
from .common import item, note, tex, txt


_NUM_TEXT = re.compile(r"^(?:[\d\s.+\-*/^()√]|pi|π|sqrt|\be\b)+$", re.I)


def _number(text):
    """The real number written in ``text`` (digits, operators, pi, sqrt), or None."""
    text = text.strip()
    if not text or not _NUM_TEXT.match(text) or not re.search(r"\d|pi|π", text, re.I):
        return None
    try:
        v = parse_math(text)
    except Exception:           # noqa: BLE001 - not a number
        return None
    if not isinstance(v, sp.Expr) or v.free_symbols or not v.is_number or v.is_real is not True:
        return None
    return v


def _numbers(text, minimum=2):
    """[(written, value), …] for a list « 3, 7, 1 » / « 3; 7; 1 » / « 3 1 4 1 5 », or None."""
    text = text.strip().strip("{}[]()").strip()
    parts = [p for p in re.split(r"\s*[,;]\s*", text) if p] if re.search(r"[,;]", text) else text.split()
    if len(parts) < minimum or len(parts) > 500:
        return None
    out = []
    for p in parts:
        v = _number(p)
        if v is None:
            return None
        out.append((p.strip(), v))
    return out


def _show(v):
    return item(latex=tex(v), text=txt(v))


# ------------------------------------------------------------------ comparisons: « 3 > 2 > 1 », « is 5 > 3 »

_REL = re.compile(r"(<=|>=|≤|≥|≠|!=|<|>|=)")
_REL_TEX = {"<": "<", ">": ">", "<=": r"\leq", "≤": r"\leq", ">=": r"\geq", "≥": r"\geq", "=": "=", "≠": r"\neq", "!=": r"\neq"}
_REL_TXT = {"<=": "≤", ">=": "≥", "!=": "≠"}


def _comparison(q, res):
    m = re.match(r"^(?:is\s+(?:it\s+true\s+that\s+)?|est-ce\s+que\s+|a-t-on\s+|vrai\s+ou\s+faux\s*:?\s*|true\s+or\s+false\s*:?\s*)?(.+?)\s*"
                 r"(?:\?|\s+(?:vrai\s+ou\s+faux|true\s+or\s+false)\s*\??)?$", q, re.I)
    body = m.group(1)
    pieces = _REL.split(body)
    if len(pieces) < 3 or not any(op in ("<", ">", "<=", ">=", "≤", "≥", "≠", "!=") for op in pieces[1::2]):
        return False
    values = [_number(p) for p in pieces[0::2]]
    if any(v is None for v in values):
        return False
    ops = pieces[1::2]
    checks = []
    for (a, b, op, ta, tb) in zip(values, values[1:], ops, pieces[0::2], pieces[2::2]):
        d = sp.simplify(a - b)
        if not (d.is_comparable or d == 0):
            return False
        ok = {"<": d < 0, ">": d > 0, "<=": d <= 0, "≤": d <= 0, ">=": d >= 0, "≥": d >= 0, "=": d == 0, "≠": d != 0, "!=": d != 0}[op]
        checks.append((bool(ok), ta.strip(), op, tb.strip(), a, b))
    truth = all(c[0] for c in checks)
    shown = " ".join(p.strip() if k % 2 == 0 else _REL_TXT.get(p, p) for k, p in enumerate(pieces))
    res.interpretation(" ".join(tex(parse_math(p)) if k % 2 == 0 else _REL_TEX[p] for k, p in enumerate(pieces)), shown)
    res.add(T("Résultat"), note(T("Vrai") if truth else T("Faux")), primary=True)
    if len(checks) > 1 or not all(v.is_Rational for v in values):
        lines = []
        for ok, ta, op, tb, a, b in checks:
            va = txt(a) if a.is_Rational else f"{txt(a)} ≈ {sp.N(a, 10)}"
            vb = txt(b) if b.is_Rational else f"{txt(b)} ≈ {sp.N(b, 10)}"
            lines.append(note(f"{va} {_REL_TXT.get(op, op)} {vb} : " + (T("vrai") if ok else T("faux"))))
        res.add(T("Détail"), lines)
    return True


# ------------------------------------------------------------------ sorting and reversing a list

def _sorting(q, res):
    low = q.lower().replace("’", "'")
    order, kind = None, "sort"
    m = re.match(r"^(?:trier|trie|triez|sort|ranger|range|classer|order|arrange)\s+(?:the\s+(?:list|numbers)\s+|la\s+liste\s+|"
                 r"les\s+nombres\s+)?(?P<l>.+?)(?:\s+(?:par\s+ordre|dans\s+l'ordre|en\s+ordre|from\s+(?:smallest|least)\s+to|in|en)\s+"
                 r"(?P<o>croissant|d[eé]croissant|ascending|descending|largest|greatest)(?:\s+order)?)?$", low)
    if not m:
        m = re.match(r"^(?:(?:l')?ordre\s+(?P<o>croissant|d[eé]croissant)|classement|(?P<o2>ascending|descending)\s+order)\s+(?:de\s+|des\s+|of\s+|d')"
                     r"(?:la\s+liste\s+|the\s+list\s+)?(?P<l>.+)$", low)
        if m:
            order = m.group("o") or m.group("o2")
    else:
        order = m.group("o")
    if not m:
        m = re.match(r"^(?:reverse|inverser|renverser|retourner)\s+(?:the\s+list\s+|the\s+order\s+of\s+|la\s+liste\s+|l'ordre\s+de\s+)?(?P<l>.+)$", low)
        kind = "reverse"
    if not m:
        return False
    nums = _numbers(m.group("l"))
    if not nums:
        return False
    if kind == "reverse":
        out, title = [v for v in reversed(nums)], T("Liste inversée")
    else:
        desc = bool(order) and order.startswith(("d", "desc", "lar", "gre"))
        out = sorted(nums, key=lambda t: float(sp.N(t[1], 30)), reverse=desc)
        title = T("Ordre décroissant") if desc else T("Ordre croissant")
    res.interpretation(r"\left(" + r",\ ".join(tex(v) for _, v in nums) + r"\right)", ", ".join(w for w, _ in nums))
    sep = pick(" ; ", ", ")
    res.add(title, item(latex=r",\ ".join(tex(v) for _, v in out), text=sep.join(w for w, _ in out)), primary=True)
    if kind != "reverse" and len(out) > 1:
        res.add(T("Plus petit et plus grand"), [_show(min((v for _, v in nums), key=lambda v: float(sp.N(v, 30)))) | {"caption": T("minimum")},
                                                _show(max((v for _, v in nums), key=lambda v: float(sp.N(v, 30)))) | {"caption": T("maximum")}])
    res.add(T("Nombre de valeurs"), note(str(len(nums))))
    return True


# ------------------------------------------------------------------ tables: powers of b, perfect squares and cubes

def _tables(q, res):
    low = q.lower().replace("’", "'")
    m = (re.match(r"^(?:les\s+|la\s+table\s+des\s+|table\s+des\s+)?puissances?\s+(?:de\s+|d')(\d+)(?:\s+(?:jusqu'(?:à|a)|de\s+0\s+(?:à|a)|(?:à|a))\s+"
                  r"(?:\1\s*\^\s*)?(\d+))?$", low)
         or re.match(r"^(?:the\s+)?(?:table\s+of\s+)?powers\s+of\s+(\d+)(?:\s+(?:up\s+to|to|through|from\s+0\s+to)\s+(?:\1\s*\^\s*)?(\d+))?$", low))
    if m:
        b, n = int(m.group(1)), int(m.group(2) or 10)
        if b < 2 or n > 64 or b > 10**6:
            return False
        res.interpretation(rf"{b}^k,\ k = 0, \ldots, {n}", f"{b}^k, k = 0…{n}")
        res.add(T("Puissances de %(b)s", b=b), [item(latex=rf"{b}^{{{k}}} = {b ** k}", text=f"{b}^{k} = {b ** k}") for k in range(n + 1)],
                primary=True)
        return True
    m = (re.match(r"^(?:les\s+)?(carr[eé]s|cubes)\s+parfaits\s+(?:jusqu'(?:à|a)|inf[eé]rieurs\s+(?:ou\s+[eé]gaux\s+)?(?:à|a)|(?:de\s+1\s+)?(?:à|a)|"
                  r"plus\s+petits\s+que|≤|<=|<)\s*(\d+)$", low)
         or re.match(r"^(?:the\s+)?perfect\s+(squares|cubes)\s+(?:up\s+to|below|under|less\s+than(?:\s+or\s+equal\s+to)?|to|≤|<=|<)\s*(\d+)$", low))
    if m:
        p = 2 if m.group(1).startswith(("carr", "squ")) else 3
        limit = int(m.group(2))
        strict = bool(re.search(r"inf[eé]rieurs\s+(?:à|a)|plus\s+petits|below|under|less\s+than(?!\s+or)|<(?!=)", low))
        vals = [k ** p for k in range(1, int(round(limit ** (1 / p))) + 2) if (k ** p < limit if strict else k ** p <= limit)]
        if not vals or len(vals) > 1000:
            return False
        title = T("Carrés parfaits") if p == 2 else T("Cubes parfaits")
        res.interpretation(rf"k^{p} {'<' if strict else r'\leq'} {limit}", f"k^{p} {'<' if strict else '≤'} {limit}")
        res.add(title, item(latex=", ".join(map(str, vals)), text=", ".join(map(str, vals))), primary=True)
        res.add(T("Nombre"), note(str(len(vals))))
        res.add(T("Écriture"), item(latex=", ".join(rf"{k}^{p}" for k in range(1, len(vals) + 1)),
                                    text=", ".join(f"{k}^{p}" for k in range(1, len(vals) + 1))))
        return True
    m = (re.match(r"^(?:les\s+)?(carr[eé]s|cubes)\s+(?:des\s+(?:entiers|nombres)\s+)?(?:de\s+)(\d+)\s+(?:à|a)\s+(\d+)$", low)
         or re.match(r"^(?:the\s+)?(squares|cubes)\s+(?:of\s+(?:the\s+)?(?:integers|numbers)\s+)?(?:from\s+|of\s+)(\d+)\s+(?:to|through)\s+(\d+)$", low))
    if m:
        p = 2 if m.group(1).startswith(("carr", "squ")) else 3
        a, b = int(m.group(2)), int(m.group(3))
        if not 0 <= a <= b or b - a > 200:
            return False
        res.interpretation(rf"k^{p},\ k = {a}, \ldots, {b}", f"k^{p}, k = {a}…{b}")
        title = T("Carrés") if p == 2 else T("Cubes")
        res.add(title, [item(latex=rf"{k}^{p} = {k ** p}", text=f"{k}^{p} = {k ** p}") for k in range(a, b + 1)], primary=True)
        res.add(T("Somme"), item(latex=str(sum(k ** p for k in range(a, b + 1))), text=str(sum(k ** p for k in range(a, b + 1)))))
        return True
    return False


# ------------------------------------------------------------------ sign of a number

def _sign(q, res):
    m = re.match(r"^(?:le\s+|the\s+)?(?:signe|sign)\s+(?:de\s+|d'|du\s+nombre\s+|of\s+(?:the\s+number\s+)?)(.+?)\s*\??$", q.replace("’", "'"), re.I)
    if not m:
        return False
    v = _number(m.group(1))
    if v is None:
        return False
    s = sp.sign(v)
    res.interpretation(rf"\operatorname{{{T('signe')}}}\left({tex(parse_math(m.group(1)))}\right)", m.group(1))
    word = {1: T("Positif (strictement)."), -1: T("Négatif (strictement)."), 0: T("Nul : ni positif ni négatif.")}[int(s)]
    res.add(T("Signe"), note(word), primary=True)
    if not v.is_Integer:
        res.add(T("Valeur"), item(latex=rf"{tex(v)} \approx {sp.N(v, 10)}", text=f"{txt(v)} ≈ {sp.N(v, 10)}"))
    return True


# ------------------------------------------------------------------ continued fraction [a0; a1, …, an] -> its value

def _continued_value(q, res):
    m = re.match(r"^(?:(?:la\s+)?(?:valeur\s+(?:de\s+la\s+)?)?fraction\s+continue\s+|(?:the\s+)?(?:value\s+of\s+(?:the\s+)?)?continued\s+fraction\s+)?"
                 r"\[\s*(-?\d+)\s*;\s*(\d+(?:\s*,\s*\d+)*)\s*\]$", q.strip(), re.I)
    if not m:
        return False
    terms = [int(m.group(1))] + [int(t) for t in re.split(r"\s*,\s*", m.group(2))]
    if len(terms) == 2 and not re.match(r"^\s*[^\[]", q):     # « [1; 5] » alone is rather an interval, written the French way
        return False
    if len(terms) > 60 or any(t <= 0 for t in terms[1:]):
        if any(t <= 0 for t in terms[1:]):
            raise ParseError(T("Après le point-virgule, les termes d'une fraction continue sont des entiers strictement positifs."))
        return False
    v = sp.Integer(terms[-1])
    for t in reversed(terms[:-1]):
        v = t + 1 / v
    res.interpretation(rf"[{terms[0]};\ " + ", ".join(map(str, terms[1:])) + "]", f"[{terms[0]}; " + ", ".join(map(str, terms[1:])) + "]")
    nested = str(terms[-1])
    nested_tex = str(terms[-1])
    for t in reversed(terms[:-1]):
        nested, nested_tex = f"{t} + 1/({nested})", rf"{t} + \cfrac{{1}}{{{nested_tex}}}"
    res.add(T("Valeur"), [item(latex=rf"{nested_tex} = {tex(v)}", text=f"{nested} = {txt(v)}"),
                          item(latex=rf"\approx {sp.N(v, 15)}", text=f"≈ {sp.N(v, 15)}")], primary=True)
    conv, h, k, h1, k1 = [], 1, 0, 0, 1       # convergents p_n/q_n: p_n = a_n p_{n-1} + p_{n-2}
    for t in terms:
        h, h1 = t * h + h1, h
        k, k1 = t * k + k1, k
        conv.append(sp.Rational(h, k))
    res.add(T("Réduites"), item(latex=",\\ ".join(tex(c) for c in conv), text=", ".join(txt(c) for c in conv),
                                caption=T("chaque réduite approche mieux la valeur")))
    return True


# ------------------------------------------------------------------ enlargement: lengths × k, areas × k², volumes × k³

def _scale(q, res):
    low = q.lower().replace("’", "'")
    m = (re.match(r"^(?:un\s+|l')?(?:agrandissement|r[eé]duction)\s+de\s+(?:rapport|facteur|coefficient|[eé]chelle)\s+(?P<k>[\d.,/]+)\s+"
                  r"(?:d'une?|de\s+la|du|appliqu[eé]e?\s+[aà]\s+une?)\s+(?P<shape>[\w\s-]+?)\s+(?:d'|de\s+|ayant\s+une?\s+)(?P<what>aire|volume|p[eé]rim[eè]tre|longueur)\s+"
                  r"(?:de\s+)?(?P<v>[\d.,]+)(?:\s*\S+)?$", low)
         or re.match(r"^(?:a\s+)?(?:scale\s+factor|enlargement(?:\s+with\s+scale\s+factor)?|scaling(?:\s+by)?)\s+(?:of\s+)?(?P<k>[\d./]+)\s+"
                     r"(?:of|on|applied\s+to|for)\s+(?:an?\s+|the\s+)?(?P<shape>[\w\s-]+?)\s+with\s+(?:an?\s+)?(?P<what>area|volume|perimeter|length)\s+"
                     r"(?:of\s+)?(?P<v>[\d.]+)(?:\s*\S+)?$", low))
    if not m:
        return False
    try:
        k = sp.nsimplify(m.group("k").replace(",", "."))
        v = sp.nsimplify(m.group("v").replace(",", "."))
    except Exception:          # noqa: BLE001
        return False
    if not (k.is_number and k > 0 and v.is_number and v > 0):
        return False
    what = m.group("what")
    p = 2 if what.startswith(("aire", "area")) else 3 if what.startswith("vol") else 1
    new = v * k ** p
    names = {1: T("Nouvelle longueur"), 2: T("Nouvelle aire"), 3: T("Nouveau volume")}
    res.interpretation(rf"k = {tex(k)},\ {tex(v)} \times k^{{{p}}}", f"k = {txt(k)}, {txt(v)} × k^{p}")
    res.add(names[p], item(latex=rf"{tex(v)} \times {tex(k)}^{{{p}}} = {tex(new)}" + ("" if new.is_Rational and new.q < 1000 else rf" \approx {sp.N(new, 8)}"),
                           text=f"{txt(v)} × {txt(k)}^{p} = {txt(new)}"), primary=True)
    res.add(T("Règle"), note(T("Dans un agrandissement ou une réduction de rapport k, les longueurs sont multipliées par k, "
                              "les aires par k² et les volumes par k³ ; les angles ne changent pas.")))
    return True


# ------------------------------------------------------------------ sagitta of an arc

def _sagitta(q, res):
    low = q.lower().replace("’", "'")
    num = r"(\d+(?:[.,]\d+)?)"
    m = (re.match(rf"^(?:la\s+)?fl[eè]che\s+(?:d'un\s+arc\s+(?:de\s+cercle\s+)?|d'un\s+segment\s+circulaire\s+)?(?:de\s+|avec\s+une\s+)?corde\s+(?:de\s+)?{num}\s+"
                  rf"(?:et\s+(?:de\s+|d'un\s+)?|,\s*)rayon\s+(?:de\s+)?{num}", low)
         or re.match(rf"^(?:the\s+)?sagitta\s+(?:of\s+(?:an?\s+)?(?:circular\s+)?(?:arc|segment)\s+)?(?:with\s+)?(?:a\s+)?chord\s+(?:of\s+)?{num}\s+"
                     rf"(?:and\s+(?:a\s+)?|,\s*)radius\s+(?:of\s+)?{num}", low))
    swap = False
    if not m:
        m = (re.match(rf"^(?:la\s+)?fl[eè]che\s+(?:d'un\s+arc\s+(?:de\s+cercle\s+)?|d'un\s+segment\s+circulaire\s+)?(?:de\s+)?rayon\s+(?:de\s+)?{num}\s+"
                      rf"(?:et\s+(?:de\s+|d'une\s+)?|,\s*)corde\s+(?:de\s+)?{num}", low)
             or re.match(rf"^(?:the\s+)?sagitta\s+(?:of\s+(?:an?\s+)?(?:circular\s+)?(?:arc|segment)\s+)?(?:with\s+)?(?:a\s+)?radius\s+(?:of\s+)?{num}\s+"
                         rf"(?:and\s+(?:a\s+)?|,\s*)chord\s+(?:of\s+)?{num}", low))
        swap = True
    if not m:
        return False
    c, r = (sp.nsimplify(g.replace(",", ".")) for g in m.groups())
    if swap:
        c, r = r, c
    if c <= 0 or r <= 0:
        return False
    if c > 2 * r:
        raise ParseError(T("La corde ne peut pas dépasser le diamètre (2 × rayon)."))
    root = sp.sqrt(r ** 2 - c ** 2 / 4)
    s = r - root
    res.interpretation(rf"c = {tex(c)},\ r = {tex(r)}", f"c = {txt(c)}, r = {txt(r)}")
    res.add(T("Flèche"), [item(latex=rf"f = r - \sqrt{{r^2 - \left(\frac{{c}}{{2}}\right)^2}} = {tex(s)} \approx {sp.N(s, 10)}",
                               text=f"f = r − √(r² − (c/2)²) = {txt(s)} ≈ {sp.N(s, 10)}")], primary=True)
    theta = 2 * sp.asin(c / (2 * r))
    res.add(T("Autres grandeurs"), [
        item(latex=rf"r + \sqrt{{r^2 - (c/2)^2}} = {tex(r + root)} \approx {sp.N(r + root, 10)}", text=f"{txt(r + root)} ≈ {sp.N(r + root, 10)}",
             caption=T("flèche du grand arc")),
        item(latex=rf"\theta = 2 \arcsin\frac{{c}}{{2r}} \approx {sp.N(theta * 180 / sp.pi, 8)}^\circ", text=f"θ ≈ {sp.N(theta * 180 / sp.pi, 8)}°",
             caption=T("angle au centre")),
        item(latex=rf"L = r\,\theta \approx {sp.N(r * theta, 10)}", text=f"L = r θ ≈ {sp.N(r * theta, 10)}", caption=T("longueur de l'arc"))])
    return True


# ------------------------------------------------------------------ Bernoulli numbers

def _bernoulli(q, res):
    if not re.match(r"^(?:les\s+)?(?:premiers\s+)?nombres\s+de\s+bernoulli$|^(?:the\s+)?(?:first\s+)?bernoulli\s+numbers$", q.strip(), re.I):
        return False
    res.interpretation(r"B_n,\ n = 0, \ldots, 20", "B_n, n = 0…20")
    vals = [(n, sp.bernoulli(n)) for n in range(21)]
    vals[1] = (1, sp.Rational(-1, 2))
    res.add(T("Nombres de Bernoulli"), [item(latex=rf"B_{{{n}}} = {tex(b)}", text=f"B_{n} = {txt(b)}") for n, b in vals if n < 2 or n % 2 == 0],
            primary=True)
    res.add(T("Remarques"), [note(T("B_n = 0 pour tout n impair supérieur à 1.")),
                             note(T("Convention B_1 = −1/2 ; certains auteurs (et SymPy récent) prennent B_1 = +1/2.")),
                             note(T("Définition : x/(e^x − 1) = Σ B_n xⁿ/n!"))])
    return True


def handle_notation26(q, res):
    return (_comparison(q, res) or _sorting(q, res) or _tables(q, res) or _sign(q, res) or _continued_value(q, res)
            or _scale(q, res) or _sagitta(q, res) or _bernoulli(q, res))
