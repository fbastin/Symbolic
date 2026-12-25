"""Operations research: simplex tableaux, knapsack, assignment and transportation problems, queues (M/M/1, M/M/c, Little),
economic order quantity, absorbing Markov chains and n-step transitions, games (Nash equilibria, zero-sum games, saddle points),
critical path, maximum flow, decision criteria under uncertainty, gradient descent, Newton's method for optimisation,
KKT conditions and convexity."""

from __future__ import annotations

import itertools
import math
import re
from fractions import Fraction

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_relation, split_top
from .common import colon, item, note, num_str, tex, txt

_NUM = r"(-?\d+(?:[.,]\d+)?(?:e-?\d+)?)"


def _q(v):
    """Exact rational from a number or numeric text (« 0,3 » allowed)."""
    if isinstance(v, str):
        v = v.replace(",", ".")
    return sp.nsimplify(sp.sympify(v), rational=True)


def _mat(text):
    M = parse_math(text)
    if not isinstance(M, sp.MatrixBase):
        raise ParseError(T("Une matrice est attendue, par ex. [[3, 0], [5, 1]]."))
    return M.applyfunc(lambda v: sp.nsimplify(v, rational=True))


def _matrices(q):
    return re.findall(r"\[\s*\[.*?\]\s*\]", q)


def _n(v, digits=6):
    """Exact value when short, else a decimal: LaTeX and text."""
    v = sp.nsimplify(v) if isinstance(v, float) else sp.sympify(v)
    if v.is_Integer or (v.is_Rational and v.q <= 1000):
        return tex(v), txt(v)
    s, _ = num_str(v, digits)
    return s, s


def _nn(v, digits=6):
    """« 4/5 ≈ 0.8 »-style value: exact, plus a decimal when it is not an integer."""
    v = sp.sympify(v)
    lt, tt = _n(v, digits)
    if v.is_Rational and not v.is_Integer:
        d, _ = num_str(v, digits)
        if d != tt:
            return rf"{lt} \approx {d}" if "/" in tt else lt, f"{tt} ≈ {d}" if "/" in tt else tt
    return lt, tt


def _array(header, rows, align=None):
    """LaTeX array with a ruled header row; cells are LaTeX."""
    align = align or ("c|" + "c" * (len(header) - 1))
    body = " & ".join(header) + r" \\ \hline " + r" \\ ".join(" & ".join(r) for r in rows)
    return r"\begin{array}{" + align + "}" + body + r"\end{array}"


def _hd(s):
    return rf"\text{{{s}}}"


def _rows_text(header, rows):
    return pick(" ; ", "; ").join(", ".join(r) for r in [header] + rows)


# ================================================================== linear programming: simplex tableaux

_LP_SEP = r"(?:sous(?:\s+(?:les|la)\s+contraintes?)?|avec(?:\s+(?:les\s+)?contraintes?)?|tel(?:le)?s?\s+que|subject\s+to(?:\s+the\s+constraints?)?|s\.\s*t\.|such\s+that|with(?:\s+(?:the\s+)?constraints?)?)"


def _expand_nonneg(text):
    """« x, y >= 0 » -> « x >= 0, y >= 0 »."""
    def rep(m):
        names = re.split(r"\s*,\s*", m.group(1))
        return ", ".join(f"{v} {m.group(2)} 0" for v in names)
    return re.sub(r"(?<![\w.^*/+-])([a-z]\d?(?:\s*,\s*[a-z]\d?)+)\s*(>=|≥)\s*0\b", rep, text)


def _lp_parts(body):
    m = re.match(rf"^(maximi[sz]e[rz]?|minimi[sz]e[rz]?|max|min)\s*:?\s+(?:[a-zA-Z]\s*=\s*)?(.+?)\s*,?\s+{_LP_SEP}\s*:?\s*(.+)$", body, re.I)
    if not m:
        return None
    return m.group(1).lower().startswith("max"), m.group(2).strip(), _expand_nonneg(m.group(3).strip().rstrip(" .?"))


def _simplex_tableaux(V, c, A, b):
    """Dantzig's rule, Bland tie-break. Returns (tableaux, status): each tableau is (basis, rows, zrow, pivot)."""
    m, n = len(A), len(V)
    rows = [[Fraction(x) for x in A[i]] + [Fraction(int(i == j)) for j in range(m)] + [Fraction(b[i])] for i in range(m)]
    z = [Fraction(-x) for x in c] + [Fraction(0)] * m + [Fraction(0)]
    basis = [n + i for i in range(m)]
    out = []
    for _ in range(12):
        neg = [(z[j], j) for j in range(n + m) if z[j] < 0]
        if not neg:
            out.append((basis[:], [r[:] for r in rows], z[:], None))
            return out, "optimal"
        col = min(neg)[1]
        ratios = [(rows[i][-1] / rows[i][col], basis[i], i) for i in range(m) if rows[i][col] > 0]
        if not ratios:
            out.append((basis[:], [r[:] for r in rows], z[:], (None, col)))
            return out, "unbounded"
        _, _, r = min(ratios)
        out.append((basis[:], [row[:] for row in rows], z[:], (r, col)))
        piv = rows[r][col]
        rows[r] = [x / piv for x in rows[r]]
        for i in range(m):
            if i != r and rows[i][col] != 0:
                f = rows[i][col]
                rows[i] = [x - f * y for x, y in zip(rows[i], rows[r])]
        f = z[col]
        z = [x - f * y for x, y in zip(z, rows[r])]
        basis[r] = col
    return out, "limit"


def _ftex(v):
    v = sp.Rational(v.numerator, v.denominator)
    return tex(v)


def _simplex(q, res):
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode|algorithme)\s+du\s+simplexe\s*(?:pour|:|,)?\s*(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?simplex\s+(?:method|algorithm)?\s*(?:for|:|,)?\s*(.+)$", q, re.I)
         or re.match(r"^(?:r[eé]soudre\s+)?(.+?)\s+(?:par|avec)\s+(?:la\s+m[eé]thode\s+du\s+|l'algorithme\s+du\s+|le\s+)simplexe$", q, re.I)
         or re.match(r"^(?:solve\s+)?(.+?)\s+(?:by|with|using)\s+(?:the\s+)?simplex(?:\s+method|\s+algorithm)?$", q, re.I))
    if not m:
        return False
    parts = _lp_parts(m.group(1))
    if not parts:
        raise ParseError(T("Donnez l'objectif et les contraintes, par ex. « méthode du simplexe max 3x + 5y sous x <= 4, 2y <= 12, 3x + 2y <= 18 »."))
    maximize, obj_text, cons_text = parts
    obj = sp.expand(parse_math(obj_text))
    V = sorted(obj.free_symbols, key=str)
    cons = []
    for p in split_top(cons_text, (",", ";", " et ", " and ")):
        r = split_relation(p)
        if r is None:
            raise ParseError(T("Contrainte illisible : « %(c)s ».", c=p.strip()))
        cons.append(r)
    all_vars = sorted(obj.free_symbols.union(*[parse_math(l).free_symbols | parse_math(r_).free_symbols for l, _, r_ in cons]), key=str)
    V = all_vars
    # implicit non-negativity
    have = {str(parse_math(l)) for l, op, r_ in cons if op in (">=", "≥") and parse_math(r_) == 0 and parse_math(l).is_Symbol}
    added = [str(v) for v in V if str(v) not in have]
    full = cons_text + "".join(f", {v} >= 0" for v in added)
    from .numerical import handle_linear_programming
    lead = "maximiser" if maximize else "minimiser"
    if not handle_linear_programming(f"{lead} {obj_text} sous {full}", res):
        raise ParseError(T("Programme linéaire non reconnu."))
    if added:
        res.add(T("Hypothèse"), note(T("Variables positives ou nulles : %(v)s ≥ 0 (implicite dans la méthode du simplexe).", v=", ".join(added))))
    # tableaux: standard form only (max, constraints ≤ with b ≥ 0)
    A, b = [], []
    std = maximize
    for l, op, r_ in cons:
        e = sp.expand(parse_math(l) - parse_math(r_))
        if op in (">=", "≥") and parse_math(r_) == 0 and parse_math(l).is_Symbol:
            continue
        if op not in ("<=", "≤", "<"):
            std = False
            break
        const = -e.subs({v: 0 for v in V})
        if const < 0 or not all(e.coeff(v).is_Rational for v in V):
            std = False
            break
        A.append([e.coeff(v) for v in V])
        b.append(const)
    c = [obj.coeff(v) for v in V]
    if not std or not A or len(V) + len(A) > 8 or not all(x.is_Rational for x in c):
        res.add(T("Méthode du simplexe"), note(T("Tableaux affichés pour la forme standard (maximisation, contraintes ≤ à second membre positif) ; "
                                                  "ici l'optimum est obtenu en comparant les sommets.")))
        return True
    tabs, status = _simplex_tableaux(V, [Fraction(int(x.p), int(x.q)) for x in c],
                                     [[Fraction(int(x.p), int(x.q)) for x in row] for row in A],
                                     [Fraction(int(x.p), int(x.q)) for x in b])
    slack = pick("e", "s")
    names = [tex(v) for v in V] + [f"{slack}_{{{i + 1}}}" for i in range(len(A))]
    names_t = [str(v) for v in V] + [f"{slack}{i + 1}" for i in range(len(A))]
    items = []
    for k, (basis, rows, z, piv) in enumerate(tabs):
        hdr = [_hd(T("Base"))] + names + ["b"]
        body = []
        for i, row in enumerate(rows):
            cells = [_ftex(x) for x in row]
            if piv and piv[0] == i:
                cells[piv[1]] = rf"\boxed{{{cells[piv[1]]}}}"
            body.append([names[basis[i]]] + cells)
        body.append(["z"] + [_ftex(x) for x in z])
        latex = _array(hdr, body, "c|" + "c" * len(names) + "|c")
        if piv and piv[0] is not None:
            r, col = piv
            ratio = rows[r][-1] / rows[r][col]
            cap = T("tableau %(k)s : %(e)s entre (coefficient le plus négatif de z), %(s)s sort (plus petit rapport %(r)s)",
                    k=k + 1, e=names_t[col], s=names_t[basis[r]], r=txt(sp.Rational(ratio.numerator, ratio.denominator)))
        elif piv:
            cap = T("tableau %(k)s : %(e)s peut croître sans limite, le problème n'est pas borné", k=k + 1, e=names_t[piv[1]])
        else:
            cap = T("tableau %(k)s : plus aucun coefficient négatif sur la ligne z, l'optimum est atteint", k=k + 1)
        text = pick(" ; ", "; ").join(f"{names_t[basis[i]]}{colon()}" + " ".join(str(x) for x in row) for i, row in enumerate(rows))
        items.append(item(latex=latex, text=f"{text}{pick(' ; ', '; ')}z{colon()}" + " ".join(str(x) for x in z), caption=cap))
    res.add(T("Tableaux du simplexe"), items)
    res.add(T("Méthode du simplexe"), note(T("Variables d'écart %(s)s ≥ 0 pour passer aux égalités, base initiale formée des variables d'écart ; "
                                              "à chaque étape on fait entrer la variable de coefficient le plus négatif sur la ligne z "
                                              "et sortir celle du plus petit rapport b / coefficient (pivot encadré).", s=", ".join(names_t[len(V):]))))
    return True


def _lp_normalize(q, res):
    """« minimiser 2x + 3y sous …, x, y >= 0 »: expand the grouped sign constraints for the vertex method."""
    m = re.match(rf"^(maximi[sz]e[rz]?|minimi[sz]e[rz]?)\s+(.+?)\s*,?\s+({_LP_SEP})\s*:?\s*(.+)$", q, re.I)
    if not m:
        return False
    new = _expand_nonneg(m.group(4))
    if new == m.group(4):
        return False
    from .numerical import handle_linear_programming
    return handle_linear_programming(f"{m.group(1)} {m.group(2)} sous {new}", res)


# ================================================================== knapsack

def _items_table(rows, rows_t):
    it = item(latex=_array([_hd(T("objet")), _hd(T("poids")), _hd(T("valeur")), _hd(T("valeur/poids"))], rows),
              text=_rows_text([T("objet"), T("poids"), T("valeur"), T("valeur/poids")], rows_t))
    it["narrow"] = _array(["i", "w_i", "v_i", r"v_i / w_i"], rows)        # narrow screens: symbols as headers
    return it


def _knapsack(q, res):
    if not re.search(r"sac\s+[aà]\s+dos|knapsack", q, re.I):
        return False
    cap = re.search(r"(?:capacit[eé]|capacity|poids\s+max(?:imal|imum)?|max(?:imum)?\s+weight|\bW)\s*(?:=|:|de|of)?\s*" + _NUM, q, re.I)
    pairs = re.findall(r"\(\s*" + _NUM + r"\s*[,;]\s*" + _NUM + r"\s*\)", q)
    if not cap or len(pairs) < 2:
        raise ParseError(T("Donnez la capacité et les objets (poids, valeur), par ex. « sac à dos capacité 10, objets (5, 10), (4, 40), (3, 50) »."))
    W = _q(cap.group(1))
    objs = [(_q(w), _q(v)) for w, v in pairs]
    if len(objs) > 20 or any(w <= 0 for w, _ in objs) or W <= 0:
        raise ParseError(T("Jusqu'à 20 objets de poids positifs."))
    fractional = re.search(r"fractionn|fractional|continu", q, re.I)
    n = len(objs)
    rows = [[str(i + 1), tex(w), tex(v), _n(v / w, 4)[0]] for i, (w, v) in enumerate(objs)]
    rows_t = [[str(i + 1), txt(w), txt(v), _n(v / w, 4)[1]] for i, (w, v) in enumerate(objs)]
    res.interpretation(rf"\text{{{T('sac à dos')}}}\ W = {tex(W)},\quad " + ", ".join(rf"({tex(w)}, {tex(v)})" for w, v in objs),
                       f"{T('sac à dos')}{colon()}W = {txt(W)}, " + ", ".join(f"({txt(w)}, {txt(v)})" for w, v in objs) + f" {T('(poids, valeur)')}")
    order = sorted(range(n), key=lambda i: -objs[i][1] / objs[i][0])
    if fractional:
        left, total, take = W, sp.Integer(0), []
        for i in order:
            w, v = objs[i]
            if left <= 0:
                break
            f = min(sp.Integer(1), left / w)
            take.append((i, f))
            total += f * v
            left -= f * w
        res.add(T("Valeur maximale"), item(latex=rf"V = {tex(total)}", text=f"V = {txt(total)}",
                                           caption=", ".join(T("objet %(i)s", i=i + 1) + ("" if f == 1 else f" × {txt(f)}") for i, f in take)), primary=True)
        res.add(T("Méthode gloutonne"), note(T("Sac à dos fractionnaire : on prend les objets par rapport valeur/poids décroissant, le dernier en partie ; "
                                               "cette stratégie est optimale.")))
        res.add(T("Objets"), _items_table(rows, rows_t))
        return True
    # exact 0/1 optimum by enumeration (n ≤ 20) or dynamic programming on integer weights
    best = (sp.Integer(-1), ())
    if all(w.is_Integer for w, _ in objs) and W.is_Integer and int(W) <= 100000:
        Wi = int(W)
        dp = [(sp.Integer(0), ())] * (Wi + 1)
        for i, (w, v) in enumerate(objs):
            wi = int(w)
            for c in range(Wi, wi - 1, -1):
                cand = dp[c - wi][0] + v
                if cand > dp[c][0]:
                    dp[c] = (cand, dp[c - wi][1] + (i,))
        best = dp[Wi]
    else:
        for k in range(n + 1):
            for comb in itertools.combinations(range(n), k):
                if sum(objs[i][0] for i in comb) <= W:
                    val = sum((objs[i][1] for i in comb), sp.Integer(0))
                    if val > best[0]:
                        best = (val, comb)
    val, chosen = best
    chosen = sorted(chosen)
    wsum = sum((objs[i][0] for i in chosen), sp.Integer(0))
    res.add(T("Valeur maximale"), item(latex=rf"V = {tex(val)}", text=f"V = {txt(val)}",
                                       caption=T("objets %(l)s, poids total %(w)s ≤ %(c)s", l=", ".join(str(i + 1) for i in chosen),
                                                 w=txt(wsum), c=txt(W))), primary=True)
    res.add(T("Objets"), _items_table(rows, rows_t))
    # greedy comparison
    left, gval, gtake = W, sp.Integer(0), []
    for i in order:
        if objs[i][0] <= left:
            gtake.append(i)
            left -= objs[i][0]
            gval += objs[i][1]
    gtxt = T("La méthode gloutonne (rapport valeur/poids décroissant) prend les objets %(l)s pour une valeur %(v)s",
             l=", ".join(str(i + 1) for i in sorted(gtake)), v=txt(gval))
    gtxt += T(" : elle est optimale ici.") if gval == val else T(" : elle n'est pas optimale.")
    res.add(T("Méthode"), [note(T("Programmation dynamique : V(i, w) = max(V(i − 1, w), V(i − 1, w − wᵢ) + vᵢ), "
                                  "meilleure valeur avec les i premiers objets et une capacité w.")), note(gtxt)])
    return True


# ================================================================== assignment (Hungarian method)

def _hungarian(a):
    """Kuhn-Munkres with potentials on an n × n list of Fractions (minimisation): (column of each row, u, v),
    with a[i][j] − u[i] − v[j] ≥ 0 everywhere and = 0 on the assignment."""
    n = len(a)
    u, v = [Fraction(0)] * (n + 1), [Fraction(0)] * (n + 1)
    p, way = [0] * (n + 1), [0] * (n + 1)
    for i in range(1, n + 1):
        p[0], j0 = i, 0
        minv, used = [None] * (n + 1), [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], None, 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = a[i0 - 1][j - 1] - u[i0] - v[j]
                    if minv[j] is None or cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if delta is None or minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    ans = [0] * n
    for j in range(1, n + 1):
        ans[p[j] - 1] = j - 1
    return ans, u[1:], v[1:]


def _assignment(q, res):
    if not re.search(r"affectation|hongrois|hungarian|assignment\s+problem|optimal\s+assignment", q, re.I):
        return False
    ms = _matrices(q)
    if not ms:
        if re.search(r"probl[eè]me\s+d'affectation|hongrois|hungarian|assignment\s+problem", q, re.I):
            raise ParseError(T("Donnez la matrice des coûts, par ex. « problème d'affectation [[9, 2, 7], [6, 4, 3], [5, 8, 1]] »."))
        return False
    C = _mat(ms[0])
    if C.rows != C.cols or C.rows > 9 or C.rows < 2:
        raise ParseError(T("Une matrice carrée des coûts (de 2 × 2 à 9 × 9) est attendue."))
    maximize = bool(re.search(r"maximi|profit|gain|rendement", q, re.I))
    n = C.rows
    M = C if not maximize else C.applyfunc(lambda v: max(C) - v)
    a = [[Fraction(int(sp.Rational(M[i, j]).p), int(sp.Rational(M[i, j]).q)) for j in range(n)] for i in range(n)]
    assign, u, v = _hungarian(a)
    pairs = list(enumerate(assign))
    total = sum((C[i, j] for i, j in pairs), sp.Integer(0))
    who, what = pick("agent", "worker"), pick("tâche", "job")
    op_tex = r"\max" if maximize else r"\min"
    res.interpretation(rf"{op_tex} \sum_i c_{{i,\sigma(i)}},\quad C = {tex(C)}",
                       f"{'max' if maximize else 'min'} Σ c(i, σ(i)), C = {txt(C)}")
    res.add(T("Affectation optimale"), [item(latex=rf"{op_tex} = {tex(total)}", text=f"{'max' if maximize else 'min'} = {txt(total)}")]
            + [item(latex=rf"\text{{{who} {i + 1}}} \to \text{{{what} {j + 1}}}\ ({tex(C[i, j])})",
                    text=f"{who} {i + 1} → {what} {j + 1} ({txt(C[i, j])})") for i, j in pairs], primary=True)
    # the reductions of the Hungarian method
    R1 = sp.Matrix(n, n, lambda i, j: M[i, j] - min(M.row(i)))
    R2 = sp.Matrix(n, n, lambda i, j: R1[i, j] - min(R1.col(j)))
    chosen = set(pairs)

    def boxed(R):
        return r"\begin{pmatrix}" + r" \\ ".join(" & ".join(rf"\boxed{{{tex(R[i, j])}}}" if (i, j) in chosen else tex(R[i, j])
                                                         for j in range(n)) for i in range(n)) + r"\end{pmatrix}"
    steps = []
    if maximize:
        steps.append(item(latex=rf"{tex(max(C))} - C = {tex(M)}", text=txt(M), caption=T("maximisation : on passe aux regrets (plus grand coefficient moins chaque gain)")))
    steps += [item(latex=tex(R1), text=txt(R1), caption=T("on retranche à chaque ligne son minimum")),
              item(latex=tex(R2), text=txt(R2), caption=T("puis à chaque colonne son minimum"))]
    if all(R2[i, j] == 0 for i, j in pairs):
        steps.append(item(latex=boxed(R2), text=txt(R2), caption=T("une affectation sur des zéros (encadrés) existe déjà : elle est optimale")))
    else:
        Rf = sp.Matrix(n, n, lambda i, j: sp.Rational(a[i][j] - u[i] - v[j]))
        steps.append(item(latex=boxed(Rf), text=txt(Rf),
                          caption=T("après ajustements (retrancher le plus petit élément non couvert, l'ajouter aux intersections), "
                                    "l'affectation optimale (encadrée) porte sur des zéros")))
    res.add(T("Méthode hongroise"), steps)
    return True


# ================================================================== transportation problem

def _transport(q, res):
    if not re.search(r"probl[eè]me\s+de\s+transport|transportation\s+problem|transport\s+problem", q, re.I):
        return False
    sup = re.search(r"(?:offres?|disponibilit[eé]s?|supplies|supply|capacit(?:[eé]s?|ies))\s*(?:=|:)?\s*((?:\d+(?:\.\d+)?\s*,?\s*)+)", q, re.I)
    dem = re.search(r"(?:demandes?|besoins?|demands?)\s*(?:=|:)?\s*((?:\d+(?:\.\d+)?\s*,?\s*)+)", q, re.I)
    ms = _matrices(q)
    if not sup or not dem or not ms:
        raise ParseError(T("Donnez les offres, les demandes et la matrice des coûts, par ex. « problème de transport offres 20, 30 demandes 10, 25, 15 coûts [[8, 6, 10], [9, 12, 13]] »."))
    s = [_q(v) for v in re.findall(r"\d+(?:\.\d+)?", sup.group(1))]
    d = [_q(v) for v in re.findall(r"\d+(?:\.\d+)?", dem.group(1))]
    C = _mat(ms[0])
    if C.shape != (len(s), len(d)):
        raise ParseError(T("La matrice des coûts doit avoir une ligne par source et une colonne par destination."))
    notes = []
    names_s = [f"S{i + 1}" for i in range(len(s))]
    names_d = [f"D{j + 1}" for j in range(len(d))]
    if sum(s) > sum(d):
        d.append(sum(s) - sum(d))
        C = C.row_join(sp.zeros(C.rows, 1))
        names_d.append(T("fictive"))
        notes.append(note(T("Offre totale supérieure à la demande : destination fictive de coût nul pour %(e)s unités.", e=txt(d[-1]))))
    elif sum(d) > sum(s):
        s.append(sum(d) - sum(s))
        C = C.col_join(sp.zeros(1, C.cols))
        names_s.append(T("fictive"))
        notes.append(note(T("Demande totale supérieure à l'offre : source fictive de coût nul pour %(e)s unités (demande non servie).", e=txt(s[-1]))))
    m, n = len(s), len(d)
    # north-west corner
    nw = [[sp.Integer(0)] * n for _ in range(m)]
    ss, dd, i, j = list(s), list(d), 0, 0
    while i < m and j < n:
        x = min(ss[i], dd[j])
        nw[i][j] = x
        ss[i] -= x
        dd[j] -= x
        if ss[i] == 0:
            i += 1
        else:
            j += 1
    nw_cost = sum((nw[i][j] * C[i, j] for i in range(m) for j in range(n)), sp.Integer(0))
    from scipy.optimize import linprog
    import numpy as np
    A_eq, b_eq = [], []
    for i in range(m):
        A_eq.append([1.0 if k // n == i else 0.0 for k in range(m * n)])
        b_eq.append(float(s[i]))
    for j in range(n):
        A_eq.append([1.0 if k % n == j else 0.0 for k in range(m * n)])
        b_eq.append(float(d[j]))
    lp = linprog(np.array([float(C[i, j]) for i in range(m) for j in range(n)]), A_eq=A_eq, b_eq=b_eq, bounds=[(0, None)] * (m * n), method="highs")
    if lp.status != 0:
        raise ParseError(T("Résolution impossible."))
    X = [[sp.nsimplify(round(lp.x[i * n + j], 9), rational=True) for j in range(n)] for i in range(m)]
    cost = sum((X[i][j] * C[i, j] for i in range(m) for j in range(n)), sp.Integer(0))
    res.interpretation(rf"\text{{{T('offres')}}}\ ({', '.join(tex(v) for v in s)}),\quad \text{{{T('demandes')}}}\ ({', '.join(tex(v) for v in d)}),\quad C = {tex(C)}",
                       f"{T('offres')} {', '.join(txt(v) for v in s)}{pick(' ; ', '; ')}{T('demandes')} {', '.join(txt(v) for v in d)}{pick(' ; ', '; ')}C = {txt(C)}")

    def table(Xm, short=False):
        hdr = [""] + [_hd(x if not short or x.startswith("D") else "F") for x in names_d] + [r"\Sigma" if short else _hd(T("offre"))]
        rows = [[_hd(names_s[i] if not short or names_s[i].startswith("S") else "F")] + [tex(Xm[i][j]) if Xm[i][j] else "\\cdot" for j in range(n)]
                + [tex(s[i])] for i in range(m)]
        rows.append([r"\Sigma" if short else _hd(T("demande"))] + [tex(v) for v in d] + [""])
        return _array(hdr, rows, "c|" + "c" * n + "|c")

    def table_item(Xm, caption=None):
        it = item(latex=table(Xm), text=ttext(Xm), caption=caption)
        it["narrow"] = table(Xm, True)          # narrow screens: Σ for supply and demand, F for the dummy
        return it

    def ttext(Xm):
        return pick(" ; ", "; ").join(f"{names_s[i]} → {names_d[j]}{colon()}{txt(Xm[i][j])}" for i in range(m) for j in range(n) if Xm[i][j])
    res.add(T("Coût minimal"), [item(latex=rf"\min = {tex(cost)}", text=f"min = {txt(cost)}"),
                                table_item(X, T("quantités transportées"))], primary=True)
    res.add(T("Solution initiale (coin nord-ouest)"), [table_item(nw),
                                                        item(latex=rf"\text{{{T('coût')}}} = {tex(nw_cost)}", text=f"{T('coût')} = {txt(nw_cost)}",
                                                             caption=T("à améliorer ensuite par la méthode des potentiels (stepping-stone)") if nw_cost != cost else T("déjà optimale ici"))])
    if notes:
        res.add(T("Équilibrage"), notes)
    return True


# ================================================================== queues and inventory

def _rate(q, names):
    m = re.search(r"(?:" + names + r")\s*(?:=|:|de|of|est\s+de|is)?\s*" + _NUM, q, re.I)
    return _q(m.group(1)) if m else None


def _time_unit(q):
    if re.search(r"\b(?:par|per|/)\s*(?:heure|hour|h)\b", q, re.I):
        return pick("h", "h")
    if re.search(r"\b(?:par|per|/)\s*(?:minute|min)\b", q, re.I):
        return "min"
    if re.search(r"\b(?:par|per|/)\s*(?:jour|day)\b", q, re.I):
        return pick("j", "d")
    return ""


def _queue(q, res):
    mm = re.search(r"\bM\s*/\s*M\s*/\s*(\d+|c)\b", q, re.I)
    if not (mm or re.search(r"file\s+d'attente|queue(?:ing)?\b|th[eé]orie\s+des\s+files", q, re.I)):
        return False
    lam = _rate(q, r"λ|lambda|taux\s+d'arriv[eé]es?|arrival\s+rate|arriv[eé]es?|arrivals?")
    mu = _rate(q, r"μ|µ|mu|taux\s+de\s+service|service\s+rate|services?")
    c = None
    if mm and mm.group(1).isdigit():
        c = int(mm.group(1))
    cm = re.search(r"\bc\s*=\s*(\d+)|(\d+)\s+(?:serveurs|guichets|caisses|postes|servers|tellers|channels)", q, re.I)
    if cm:
        c = int(cm.group(1) or cm.group(2))
    c = c or 1
    if lam is None or mu is None:
        if not mm:
            return False
        raise ParseError(T("Donnez le taux d'arrivée λ et le taux de service μ, par ex. « file M/M/1 avec λ = 4 et μ = 5 »."))
    if lam <= 0 or mu <= 0 or c > 50:
        raise ParseError(T("Paramètres invalides pour cette loi."))
    u = _time_unit(q)
    ut = rf"\ \text{{{u}}}" if u else ""
    rho = lam / (c * mu)
    res.interpretation(rf"\text{{M/M/{c}}},\quad \lambda = {tex(lam)},\quad \mu = {tex(mu)}" + (rf",\quad c = {c}" if c > 1 else ""),
                       f"M/M/{c}, λ = {txt(lam)}, μ = {txt(mu)}" + (f", c = {c}" if c > 1 else ""))
    if rho >= 1:
        res.add(T("Stabilité"), note(T("ρ = λ / (cμ) = %(r)s ≥ 1 : la file n'est pas stable, elle s'allonge indéfiniment.", r=txt(rho))), primary=True)
        return True
    a = lam / mu
    if c == 1:
        P0 = 1 - rho
        Lq = rho ** 2 / (1 - rho)
        Pw = rho
    else:
        P0 = 1 / (sum(a ** k / sp.factorial(k) for k in range(c)) + a ** c / (sp.factorial(c) * (1 - rho)))
        Pw = a ** c / (sp.factorial(c) * (1 - rho)) * P0
        Lq = Pw * rho / (1 - rho)
    Wq = Lq / lam
    W = Wq + 1 / mu
    L = lam * W
    vals = [(r"\rho", "ρ", rho, T("taux d'occupation des serveurs"), ""), ("L", "L", L, T("clients dans le système"), ""),
            ("L_q", "Lq", Lq, T("clients en attente"), ""), ("W", "W", W, T("temps moyen dans le système"), u),
            ("W_q", "Wq", Wq, T("temps moyen d'attente"), u), ("P_0", "P0", P0, T("probabilité que le système soit vide"), ""),
            (r"P_{\text{att}}" if pick(1, 0) else r"P_{\text{wait}}", pick("P(attente)", "P(wait)"), Pw, T("probabilité d'attendre (formule d'Erlang C)") if c > 1 else T("probabilité d'attendre"), "")]
    items = []
    for lt, tt, v, cap, unit in vals:
        l_, t_ = _nn(sp.nsimplify(v))
        items.append(item(latex=f"{lt} = {l_}" + (rf"\ \text{{{unit}}}" if unit else ""), text=f"{tt} = {t_}" + (f" {unit}" if unit else ""), caption=cap))
    res.add(T("Indicateurs de performance"), items[:5], primary=True)
    res.add(T("Probabilités"), items[5:])
    if c == 1:
        res.add(T("Formules"), [item(latex=r"\rho = \frac{\lambda}{\mu},\quad L = \frac{\rho}{1 - \rho},\quad L_q = \frac{\rho^2}{1 - \rho},\quad W = \frac{1}{\mu - \lambda},\quad W_q = \frac{\rho}{\mu - \lambda}",
                                     text="ρ = λ/μ, L = ρ/(1 − ρ), Lq = ρ²/(1 − ρ), W = 1/(μ − λ), Wq = ρ/(μ − λ)"),
                                item(latex=r"P(N = n) = (1 - \rho)\,\rho^n", text="P(N = n) = (1 − ρ) ρ^n")])
    else:
        res.add(T("Formules"), [item(latex=r"\rho = \frac{\lambda}{c\mu},\quad a = \frac{\lambda}{\mu},\quad P_0 = \left(\sum_{k=0}^{c-1} \frac{a^k}{k!} + \frac{a^c}{c!\,(1-\rho)}\right)^{-1}",
                                     text="ρ = λ/(cμ), a = λ/μ, P0 = (Σ_{k<c} a^k/k! + a^c/(c! (1 − ρ)))^-1"),
                                item(latex=r"L_q = P_{\text{att}}\,\frac{\rho}{1 - \rho},\quad W_q = \frac{L_q}{\lambda},\quad W = W_q + \frac{1}{\mu},\quad L = \lambda W"
                                     .replace("att", pick("att", "wait")),
                                     text=pick("Lq = P(attente) ρ/(1 − ρ), Wq = Lq/λ, W = Wq + 1/μ, L = λW", "Lq = P(wait) ρ/(1 − ρ), Wq = Lq/λ, W = Wq + 1/μ, L = λW"))])
    res.add(T("Loi de Little"), note(T("L = λ W et Lq = λ Wq") + (T(" (temps en %(u)s)", u=u) if u else "")))
    return True


def _little(q, res):
    if not re.search(r"(?:loi|formule|th[eé]or[eè]me)\s+de\s+little|little'?s\s+(?:law|formula|theorem)", q, re.I):
        return False
    L = _rate(q, r"\bL")
    lam = _rate(q, r"λ|lambda")
    W = _rate(q, r"\bW")
    known = sum(v is not None for v in (L, lam, W))
    res.interpretation(r"L = \lambda W", "L = λ W")
    if known < 2:
        res.add(T("Loi de Little"), [item(latex=r"L = \lambda W", text="L = λ W"),
                                     note(T("Nombre moyen de clients L, débit d'arrivée λ, temps moyen de séjour W : valable pour tout système stable."))], primary=True)
        return True
    if L is None:
        L = lam * W
        res.add(T("Nombre moyen de clients"), item(latex=rf"L = \lambda W = {tex(lam)} \times {tex(W)} = {tex(L)}", text=f"L = λ W = {txt(L)}"), primary=True)
    elif W is None:
        W = L / lam
        res.add(T("Temps moyen de séjour"), item(latex=rf"W = \frac{{L}}{{\lambda}} = \frac{{{tex(L)}}}{{{tex(lam)}}} = {_n(W)[0]}", text=f"W = L/λ = {_n(W)[1]}"), primary=True)
    else:
        lam = L / W
        res.add(T("Débit d'arrivée"), item(latex=rf"\lambda = \frac{{L}}{{W}} = {_n(lam)[0]}", text=f"λ = L/W = {_n(lam)[1]}"), primary=True)
    res.add(T("Loi de Little"), note(T("Nombre moyen de clients L, débit d'arrivée λ, temps moyen de séjour W : valable pour tout système stable.")))
    return True


def _eoq(q, res):
    if not re.search(r"quantit[eé]\s+[eé]conomique|formule\s+de\s+wilson|mod[eè]le\s+de\s+wilson|lot\s+[eé]conomique|economic\s+order\s+quantity|\beoq\b|wilson\s+(?:formula|model)", q, re.I):
        return False
    D = _rate(q, r"\bD\b|demande(?:\s+annuelle)?|annual\s+demand|demand")
    S = _rate(q, r"\b[SK]\b|co[uû]t\s+(?:de\s+|d')?(?:commande|lancement|passation)|(?:ordering|setup|order)\s+cost")
    H = _rate(q, r"\bH\b|co[uû]t\s+(?:de\s+|d')?(?:stockage|possession|d[eé]tention)|(?:holding|carrying|storage)\s+cost")
    if None in (D, S, H) or min(D, S, H) <= 0:
        raise ParseError(T("Donnez la demande D, le coût de commande S et le coût de stockage unitaire H, par ex. « quantité économique de commande D = 1000, S = 50, H = 2 »."))
    Q = sp.sqrt(2 * D * S / H)
    N = D / Q
    cost = sp.sqrt(2 * D * S * H)
    res.interpretation(rf"D = {tex(D)},\quad S = {tex(S)},\quad H = {tex(H)}", f"D = {txt(D)}, S = {txt(S)}, H = {txt(H)}")
    res.add(T("Quantité économique"), item(latex=rf"Q^* = \sqrt{{\frac{{2DS}}{{H}}}} = {tex(Q)} \approx {num_str(Q, 6)[0]}", text=f"Q* = √(2DS/H) ≈ {num_str(Q, 6)[0]}"), primary=True)
    res.add(T("Conséquences"), [item(latex=rf"N = \frac{{D}}{{Q^*}} \approx {num_str(N, 4)[0]}", text=f"N = D/Q* ≈ {num_str(N, 4)[0]}", caption=T("commandes par période")),
                                item(latex=rf"T = \frac{{Q^*}}{{D}} \approx {num_str(1 / N, 4)[0]}", text=f"T = Q*/D ≈ {num_str(1 / N, 4)[0]}",
                                     caption=T("intervalle entre deux commandes (fraction de période, soit ≈ %(d)s jours sur un an)", d=num_str(365 / N, 3)[0])),
                                item(latex=rf"C^* = \sqrt{{2DSH}} \approx {num_str(cost, 6)[0]}", text=f"C* = √(2DSH) ≈ {num_str(cost, 6)[0]}",
                                     caption=T("coût annuel de commande + stockage, à parts égales à l'optimum"))])
    res.add(T("Modèle"), note(T("Coût total C(Q) = S D / Q + H Q / 2 (commandes + stock moyen Q/2), minimal quand les deux termes sont égaux.")))
    return True


# ================================================================== Markov chains: n steps, absorption

def _check_stochastic(P):
    if P.rows != P.cols or any(v < 0 for v in P) or any(sum(P.row(i)) != 1 for i in range(P.rows)):
        raise ParseError(T("Chaque ligne d'une matrice de transition doit être positive et de somme 1."))


def _markov(q, res):
    ms = _matrices(q)
    if not ms:
        return False
    low = q.lower()
    absorb = re.search(r"absorption|absorbant|absorbing", low)
    m = (re.search(r"(?:puissance|\^)\s*(\d+)|en\s+(\d+)\s+(?:[eé]tapes|pas|transitions)|apr[eè]s\s+(\d+)\s+(?:[eé]tapes|pas|transitions)", low)
         or re.search(r"(?:power\s+(?:of\s+)?|\^)\s*(\d+)|(\d+)[- ]step|after\s+(\d+)\s+(?:steps|transitions)", low))
    if not absorb and not (m and re.search(r"transition|markov|cha[iî]ne", low)):
        return False
    P = _mat(ms[0])
    _check_stochastic(P)
    n = P.rows
    res.interpretation(rf"P = {tex(P)}", txt(P))
    if not absorb:
        k = int(next(g for g in m.groups() if g))
        if k > 200:
            raise ParseError(T("Au plus 200 étapes."))
        Pk = P ** k
        res.add(T("Transitions en %(k)s étapes", k=k), [item(latex=rf"P^{{{k}}} = {tex(Pk)}", text=f"P^{k} = {txt(Pk)}"),
                                                       item(latex=r"\begin{pmatrix}" + r" \\ ".join(" & ".join(num_str(Pk[i, j], 6)[0] for j in range(n)) for i in range(n)) + r"\end{pmatrix}",
                                                            text=str([[num_str(Pk[i, j], 6)[0] for j in range(n)] for i in range(n)]).replace("'", ""),
                                                            caption=T("valeurs approchées"))], primary=True)
        res.add(T("Lecture"), note(T("Le coefficient (i, j) de P^%(k)s est la probabilité d'aller de l'état i à l'état j en %(k)s étapes (équations de Chapman-Kolmogorov).", k=k)))
        start = re.search(r"(?:depuis|partant\s+de|initiale?|from|starting\s+(?:at|from)|initial(?:\s+distribution)?)\s*(?:=|:)?\s*\(([^()]+)\)", q, re.I)
        if start:
            pi0 = sp.Matrix([[_q(v) for v in start.group(1).split(",")]])
            if pi0.cols == n and sum(pi0) == 1:
                pik = pi0 * Pk
                res.add(T("Distribution après %(k)s étapes", k=k), item(latex=rf"\pi_{{{k}}} = \pi_0 P^{{{k}}} = \left({', '.join(tex(v) for v in pik)}\right)",
                                                                       text=f"π{k} = (" + ", ".join(txt(v) for v in pik) + ")"))
        return True
    A = [i for i in range(n) if P[i, i] == 1]
    Tr = [i for i in range(n) if i not in A]
    if not A or not Tr:
        raise ParseError(T("Il faut au moins un état absorbant (P(i, i) = 1) et un état transitoire."))
    Q = P.extract(Tr, Tr)
    R = P.extract(Tr, A)
    I = sp.eye(len(Tr))
    if (I - Q).det() == 0:
        raise ParseError(T("Certains états transitoires n'atteignent aucun état absorbant."))
    N = (I - Q).inv()
    B = N * R
    t = N * sp.ones(len(Tr), 1)
    lab = lambda i: f"{i + 1}"
    rows = []
    for a, i in enumerate(Tr):
        rows.append(item(latex=", ".join(rf"P_{{{lab(i)} \to {lab(j)}}} = {tex(B[a, b])}" for b, j in enumerate(A)),
                         text=", ".join(f"P({lab(i)} → {lab(j)}) = {txt(B[a, b])}" for b, j in enumerate(A)),
                         caption=T("depuis l'état %(i)s", i=lab(i))))
    res.add(T("Probabilités d'absorption"), rows, primary=True)
    res.add(T("Temps moyen avant absorption"), [item(latex=rf"t_{{{lab(i)}}} = {_nn(t[a])[0]}", text=f"t{lab(i)} = {_nn(t[a])[1]}",
                                                     caption=T("étapes en moyenne depuis l'état %(i)s", i=lab(i))) for a, i in enumerate(Tr)])
    res.add(T("Forme canonique de la chaîne"), [item(latex=rf"Q = {tex(Q)},\quad R = {tex(R)}", text=f"Q = {txt(Q)}, R = {txt(R)}",
                                        caption=T("états absorbants %(a)s, transitoires %(t)s", a=", ".join(lab(i) for i in A), t=", ".join(lab(i) for i in Tr))),
                                   item(latex=rf"N = (I - Q)^{{-1}} = {tex(N)}", text=f"N = (I − Q)^-1 = {txt(N)}", caption=T("matrice fondamentale")),
                                   item(latex=r"B = N R,\quad t = N \mathbf{1}", text="B = N R, t = N 1")])
    return True


# ================================================================== games

_NAMED_GAMES = [
    (r"dilemme\s+du\s+prisonnier|prisoner'?s'?\s+dilemma", lambda: (T("dilemme du prisonnier"), [T("Se taire"), T("Avouer")], [T("Se taire"), T("Avouer")]),
     [[-1, -3], [0, -2]], [[-1, 0], [-3, -2]]),
    (r"bataille\s+des\s+sexes|battle\s+of\s+the\s+sexes", lambda: (T("bataille des sexes"), [T("Opéra"), T("Football")], [T("Opéra"), T("Football")]),
     [[2, 0], [0, 1]], [[1, 0], [0, 2]]),
    (r"pile\s+ou\s+face|matching\s+pennies", lambda: (T("pile ou face (matching pennies)"), [T("Pile"), T("Face")], [T("Pile"), T("Face")]),
     [[1, -1], [-1, 1]], [[-1, 1], [1, -1]]),
    (r"poule\s+mouill[eé]e|jeu\s+du\s+chicken|game\s+of\s+chicken|\bchicken\s+game", lambda: (T("jeu de la poule mouillée"), [T("Dévier"), T("Foncer")], [T("Dévier"), T("Foncer")]),
     [[0, -1], [1, -10]], [[0, 1], [-1, -10]]),
]


def _nash(q, res):
    if not re.search(r"nash", q, re.I):
        return False
    named = next((g for g in _NAMED_GAMES if re.search(g[0], q, re.I)), None)
    if named:
        title, rs, cs = named[1]()
        A, B = sp.Matrix(named[2]), sp.Matrix(named[3])
    else:
        ms = _matrices(q)
        if len(ms) != 2:
            raise ParseError(T("Donnez les gains des deux joueurs, par ex. « équilibre de Nash du jeu [[3, 0], [5, 1]] et [[3, 5], [0, 1]] » (joueur ligne puis joueur colonne)."))
        A, B = _mat(ms[0]), _mat(ms[1])
        if A.shape != B.shape:
            raise ParseError(T("Les deux matrices de gains doivent avoir la même taille."))
        title = None
        rs = [f"{pick('L', 'R')}{i + 1}" for i in range(A.rows)]
        cs = [f"C{j + 1}" for j in range(A.cols)]
    m, n = A.shape
    br_row = {(i, j) for j in range(n) for i in range(m) if A[i, j] == max(A.col(j))}
    br_col = {(i, j) for i in range(m) for j in range(n) if B[i, j] == max(B.row(i))}
    pure = sorted(br_row & br_col)

    def cell(i, j):
        a = tex(A[i, j]) if (i, j) not in br_row else rf"\underline{{{tex(A[i, j])}}}"
        b = tex(B[i, j]) if (i, j) not in br_col else rf"\underline{{{tex(B[i, j])}}}"
        return f"({a},\\ {b})"
    table = _array([""] + [_hd(c) for c in cs], [[_hd(rs[i])] + [cell(i, j) for j in range(n)] for i in range(m)], "c|" + "c" * n)
    res.interpretation((rf"\text{{{title}}}\quad " if title else "") + rf"A = {tex(A)},\quad B = {tex(B)}",
                       (f"{title}{colon()}" if title else "") + f"A = {txt(A)}, B = {txt(B)}")
    items = [item(latex=rf"\left(\text{{{rs[i]}}},\ \text{{{cs[j]}}}\right) \mapsto ({tex(A[i, j])}, {tex(B[i, j])})",
                  text=f"({rs[i]}, {cs[j]}) → ({txt(A[i, j])}, {txt(B[i, j])})") for i, j in pure]
    mixed = None
    if m == 2 and n == 2:
        den_p = B[0, 0] - B[1, 0] - B[0, 1] + B[1, 1]
        den_q = A[0, 0] - A[0, 1] - A[1, 0] + A[1, 1]
        if den_p != 0 and den_q != 0:
            p = (B[1, 1] - B[1, 0]) / den_p
            qq = (A[1, 1] - A[0, 1]) / den_q
            if 0 < p < 1 and 0 < qq < 1:
                mixed = (p, qq)
                items.append(item(latex=rf"p = {tex(p)},\quad q = {tex(qq)}",
                                  text=f"p = {txt(p)}, q = {txt(qq)}",
                                  caption=T("équilibre en stratégies mixtes : le joueur ligne joue %(r)s avec la probabilité p, le joueur colonne joue %(c)s avec la probabilité q",
                                            r=rs[0], c=cs[0])))
    if not items:
        items = [note(T("Aucun équilibre de Nash en stratégies pures."))]
    res.add(T("Équilibres de Nash"), items, primary=True)
    res.add(T("Matrice des gains"), item(latex=table, text=pick(" ; ", "; ").join(f"({rs[i]}, {cs[j]}){colon()}({txt(A[i, j])}, {txt(B[i, j])})" for i in range(m) for j in range(n)),
                                         caption=T("(gain du joueur ligne, gain du joueur colonne) ; meilleures réponses soulignées")))
    expl = [note(T("Un couple de stratégies est un équilibre de Nash si aucun joueur n'a intérêt à changer seul de stratégie : "
                   "les deux gains y sont des meilleures réponses."))]
    if mixed:
        expl.append(note(T("En stratégie mixte, chaque joueur choisit ses probabilités de façon à rendre l'autre indifférent entre ses deux stratégies.")))
    if named and named[0].startswith("dilemme"):
        expl.append(note(T("Avouer est une stratégie dominante pour chacun, alors que (Se taire, Se taire) serait meilleur pour les deux : "
                           "l'équilibre n'est pas un optimum de Pareto.")))
    res.add(T("Explication"), expl)
    return True


def _solve_zero_sum(A):
    """Exact optimal mixed strategies of a small zero-sum game (row player maximises): support enumeration."""
    m, n = A.shape
    for k in range(1, min(m, n) + 1):
        for Sr in itertools.combinations(range(m), k):
            for Sc in itertools.combinations(range(n), k):
                ps = sp.symbols(f"p0:{k}")
                qs = sp.symbols(f"q0:{k}")
                v = sp.Symbol("v")
                eqs = [sum(ps[a] * A[Sr[a], j] for a in range(k)) - v for j in Sc] + [sum(ps) - 1]
                sol = sp.solve(eqs, list(ps) + [v], dict=True)
                if not sol or any(s not in sol[0] for s in ps) or v not in sol[0]:
                    continue
                p = [sol[0][s] for s in ps]
                val = sol[0][v]
                eqs2 = [sum(qs[b] * A[i, Sc[b]] for b in range(k)) - val for i in Sr] + [sum(qs) - 1]
                sol2 = sp.solve(eqs2, list(qs), dict=True)
                if not sol2 or any(s not in sol2[0] for s in qs):
                    continue
                qv = [sol2[0][s] for s in qs]
                if any(x < 0 for x in p + qv):
                    continue
                P = [sp.Integer(0)] * m
                Qv = [sp.Integer(0)] * n
                for a, i in enumerate(Sr):
                    P[i] = p[a]
                for b, j in enumerate(Sc):
                    Qv[j] = qv[b]
                if all(sum(P[i] * A[i, j] for i in range(m)) >= val for j in range(n)) and \
                        all(sum(A[i, j] * Qv[j] for j in range(n)) <= val for i in range(m)):
                    return P, Qv, val
    # degenerate game: linear programming, then rationalised
    import numpy as np
    from scipy.optimize import linprog
    Af = np.array(A.tolist(), dtype=float)

    def side(M):
        r, c = M.shape
        cost = np.zeros(r + 1)
        cost[-1] = -1
        lp = linprog(cost, A_ub=np.hstack([-M.T, np.ones((c, 1))]), b_ub=np.zeros(c), A_eq=[[1] * r + [0]], b_eq=[1],
                     bounds=[(0, None)] * r + [(None, None)], method="highs")
        return [sp.Rational(Fraction(x).limit_denominator(1000)) for x in lp.x[:r]], sp.Rational(Fraction(-lp.fun).limit_denominator(1000))
    P, val = side(Af)
    Qv, val2 = side(-Af.T)
    if val != -val2:
        return None
    return P, Qv, val


def _zero_sum(q, res):
    if not re.search(r"somme\s+nulle|point\s+(?:selle|col)|strat[eé]gies?\s+mixtes?|valeur\s+du\s+jeu|zero[- ]sum|saddle\s+point|mixed\s+strateg|value\s+of\s+the\s+game|minimax\s+(?:th[eé]or[eè]me|theorem)", q, re.I):
        return False
    ms = _matrices(q)
    if not ms:
        if re.search(r"somme\s+nulle|zero[- ]sum", q, re.I):
            raise ParseError(T("Donnez la matrice des gains du joueur ligne, par ex. « jeu à somme nulle [[3, -1], [-2, 4]] »."))
        return False             # « point selle de x^2 - y^2 »: multivariable calculus
    A = _mat(ms[0])
    m, n = A.shape
    if m > 5 or n > 5:
        raise ParseError(T("Matrice de 5 × 5 au plus."))
    rmins = [min(A.row(i)) for i in range(m)]
    cmaxs = [max(A.col(j)) for j in range(n)]
    lo, hi = max(rmins), min(cmaxs)
    rs = [f"{pick('L', 'R')}{i + 1}" for i in range(m)]
    cs = [f"C{j + 1}" for j in range(n)]
    res.interpretation(rf"A = {tex(A)}", f"A = {txt(A)}")
    mm = [item(latex=rf"\max_i \min_j a_{{ij}} = {tex(lo)}", text=f"maximin = {txt(lo)}",
               caption=T("minima des lignes %(r)s", r=", ".join(txt(v) for v in rmins))),
          item(latex=rf"\min_j \max_i a_{{ij}} = {tex(hi)}", text=f"minimax = {txt(hi)}",
               caption=T("maxima des colonnes %(c)s", c=", ".join(txt(v) for v in cmaxs)))]
    if lo == hi:
        saddles = [(i, j) for i in range(m) for j in range(n) if A[i, j] == lo and rmins[i] == lo and cmaxs[j] == lo]
        res.add(T("Point selle"), [item(latex=rf"v = {tex(lo)}", text=f"v = {txt(lo)}", caption=T("valeur du jeu"))]
                + [item(latex=rf"\left(\text{{{rs[i]}}},\ \text{{{cs[j]}}}\right)", text=f"({rs[i]}, {cs[j]})",
                        caption=T("stratégies pures optimales")) for i, j in saddles], primary=True)
        res.add(T("Maximin et minimax"), mm + [note(T("maximin = minimax : le jeu a un point selle, aucun joueur n'a intérêt à mélanger ses stratégies."))])
        return True
    sol = _solve_zero_sum(A)
    if sol is None:
        raise ParseError(T("Résolution impossible."))
    P, Qv, val = sol
    res.add(T("Stratégies mixtes optimales"), [item(latex=rf"v = {_nn(val)[0]}", text=f"v = {_nn(val)[1]}", caption=T("valeur du jeu")),
                                              item(latex=r"p = \left(" + ", ".join(tex(x) for x in P) + r"\right)", text="p = (" + ", ".join(txt(x) for x in P) + ")",
                                                   caption=T("joueur ligne (%(l)s)", l=", ".join(rs))),
                                              item(latex=r"q = \left(" + ", ".join(tex(x) for x in Qv) + r"\right)", text="q = (" + ", ".join(txt(x) for x in Qv) + ")",
                                                   caption=T("joueur colonne (%(l)s)", l=", ".join(cs)))], primary=True)
    res.add(T("Maximin et minimax"), mm + [note(T("maximin < minimax : pas de point selle, la valeur du jeu est atteinte en stratégies mixtes (théorème du minimax)."))])
    if m == 2 and n == 2:
        a, b, c, d = A[0, 0], A[0, 1], A[1, 0], A[1, 1]
        res.add(T("Méthode"), item(latex=rf"p_1 = \frac{{d - c}}{{a - b - c + d}} = {tex(P[0])},\quad v = \frac{{ad - bc}}{{a - b - c + d}} = {tex(val)}",
                                   text=f"p1 = (d − c)/(a − b − c + d) = {txt(P[0])}, v = (ad − bc)/(a − b − c + d) = {txt(val)}",
                                   caption=T("p rend le joueur colonne indifférent entre ses deux stratégies")))
    return True


# ================================================================== critical path

def _cpm(q, res):
    m = (re.match(r"^(?:le\s+)?(?:chemin\s+critique|m[eé]thode\s+(?:pert|cpm|des\s+potentiels)|ordonnancement|diagramme\s+pert|pert)\b\s*(?:des\s+|du\s+projet\s*|pour\s+les\s+|pour\s+|de\s+)?(?:t[aâ]ches\s*)?:?\s*(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:critical\s+path(?:\s+method)?|cpm|pert(?:\s+chart)?|project\s+schedule)\b\s*(?:of\s+|for\s+)?(?:the\s+)?(?:tasks?|activities)?\s*:?\s*(.+)$", q, re.I))
    if not m:
        return False
    body = m.group(1)
    name = r"[A-Z][A-Za-z0-9]*"
    pat = re.compile(rf"({name})\s*(?:\(|:|=)?\s*(\d+(?:[.,]\d+)?)\s*\)?(?:\s*(?:j|jours?|days?|h|heures?|hours?|semaines?|weeks?|mois|months?)\b)?"
                     rf"\s*(?:(?:apr[eè]s|after|suit|follows|d[eé]pend\s+de|depends\s+on|pr[eé]c[eé]d[eé]e?\s+(?:de|par)|preceded\s+by|requires|n[eé]cessite)\s+"
                     rf"({name}(?:\s*(?:,|et|and|&)\s*{name}(?!\s*(?:\(|:|=)?\s*\d))*))?")
    tasks = {}
    order = []
    for t, dur, preds in pat.findall(body):
        if t in tasks:
            raise ParseError(T("Tâche %(t)s donnée deux fois.", t=t))
        tasks[t] = (_q(dur), re.findall(name, preds) if preds else [])
        order.append(t)
    rest = pat.sub("", body)
    if len(tasks) < 2 or re.search(r"[A-Za-z0-9]", re.sub(r"\b(?:et|and)\b", "", rest)):
        raise ParseError(T("Donnez les tâches, leurs durées et leurs prédécesseurs, par ex. « chemin critique A 3, B 2 après A, C 4 après A, D 1 après B et C »."))
    for t, (_, ps) in tasks.items():
        for p in ps:
            if p not in tasks:
                raise ParseError(T("Prédécesseur inconnu : %(p)s.", p=p))
    # topological order
    topo, seen = [], set()
    while len(topo) < len(tasks):
        ready = [t for t in order if t not in seen and all(p in seen for p in tasks[t][1])]
        if not ready:
            raise ParseError(T("Les dépendances forment un cycle."))
        for t in ready:
            topo.append(t)
            seen.add(t)
    ES, EF = {}, {}
    for t in topo:
        ES[t] = max((EF[p] for p in tasks[t][1]), default=sp.Integer(0))
        EF[t] = ES[t] + tasks[t][0]
    D = max(EF.values())
    succ = {t: [u for u in tasks if t in tasks[u][1]] for t in tasks}
    LF, LS = {}, {}
    for t in reversed(topo):
        LF[t] = min((LS[u] for u in succ[t]), default=D)
        LS[t] = LF[t] - tasks[t][0]
    slack = {t: LS[t] - ES[t] for t in tasks}
    crit = [t for t in topo if slack[t] == 0]
    # critical chains
    chains = []

    def walk(path):
        last = path[-1]
        nxt = [u for u in succ[last] if slack[u] == 0 and ES[u] == EF[last]]
        if not nxt:
            if EF[last] == D:
                chains.append(path)
            return
        for u in nxt:
            walk(path + [u])
    for t in crit:
        if ES[t] == 0:
            walk([t])
    res.interpretation(", ".join(rf"\mathrm{{{t}}}\,({tex(tasks[t][0])}" + (rf";\ {', '.join(tasks[t][1])})" if tasks[t][1] else ")") for t in order),
                       ", ".join(f"{t} ({txt(tasks[t][0])}" + (f"{pick(' ; ', '; ')}{', '.join(tasks[t][1])})" if tasks[t][1] else ")") for t in order))
    res.add(T("Durée minimale du projet"), [item(latex=rf"D = {tex(D)}", text=f"D = {txt(D)}")]
            + [item(latex=r" \to ".join(rf"\mathrm{{{t}}}" for t in ch), text=" → ".join(ch), caption=T("chemin critique")) for ch in chains[:4]], primary=True)
    hdr = [_hd(T("tâche")), _hd(pick("durée", "duration")), _hd(T("au plus tôt")), _hd(T("au plus tard")), _hd(pick("marge", "slack"))]
    rows = [[rf"\mathrm{{{t}}}", tex(tasks[t][0]), rf"{tex(ES[t])}\text{{–}}{tex(EF[t])}", rf"{tex(LS[t])}\text{{–}}{tex(LF[t])}",
             tex(slack[t]) if slack[t] else r"\mathbf{0}"] for t in topo]
    dates = item(latex=_array(hdr, rows), text=pick(" ; ", "; ").join(
        f"{t}{colon()}{txt(ES[t])}–{txt(EF[t])}, {txt(LS[t])}–{txt(LF[t])}, {pick('marge', 'slack')} {txt(slack[t])}" for t in topo),
        caption=T("début–fin au plus tôt, début–fin au plus tard ; marge totale = début au plus tard − début au plus tôt"))
    dates["narrow"] = _array(["", _hd(pick("tôt", "early")), _hd(pick("tard", "late")), _hd(pick("marge", "slack"))],
                             [[r[0], r[2], r[3], r[4]] for r in rows])          # narrow screens: no duration column, short headers
    res.add(T("Dates et marges"), dates)
    res.add(T("Méthode"), note(T("Passe avant : début au plus tôt = plus grande fin au plus tôt des prédécesseurs. Passe arrière : fin au plus tard = "
                                 "plus petit début au plus tard des successeurs. Les tâches de marge nulle forment le chemin critique : "
                                 "tout retard sur l'une d'elles retarde le projet.")))
    return True


# ================================================================== maximum flow

def _maxflow(q, res):
    if not re.search(r"flot\s+max|flux\s+max|ford[- ]fulkerson|edmonds[- ]karp|coupe\s+minimale|max(?:imum)?\s+flow|min(?:imum)?\s+cut", q, re.I):
        return False
    from .discrete import _graph_plot
    edges = re.findall(r"([A-Za-z0-9]+)\s*(?:->|→|-|–)\s*([A-Za-z0-9]+)\s*(?::|=|\()?\s*(\d+(?:\.\d+)?)\s*\)?", q)
    if len(edges) < 2:
        raise ParseError(T("Donnez les arcs et leurs capacités, par ex. « flot maximal s-a 10, s-b 5, a-b 15, a-t 5, b-t 10 »."))
    nodes = []
    for a, b, _ in edges:
        for v in (a, b):
            if v not in nodes:
                nodes.append(v)
    if len(nodes) > 12:
        raise ParseError(T("Trop de sommets (12 au plus)."))
    st = re.search(r"(?:de|from|entre|between)\s+([A-Za-z0-9]+)\s+(?:à|a|vers|to|et|and)\s+([A-Za-z0-9]+)\s*$", q)
    if st and st.group(1) in nodes and st.group(2) in nodes:
        s, t = st.group(1), st.group(2)
    else:
        s = next((v for v in nodes if v.lower() == "s"), None)
        t = next((v for v in nodes if v.lower() == "t"), None) or next((v for v in nodes if v.lower() == "p"), None)
        if s is None or t is None:
            raise ParseError(T("Nommez la source s et le puits t, ou ajoutez « de A à F »."))
    cap = {}
    for a, b, c in edges:
        cap[(a, b)] = cap.get((a, b), 0) + _q(c)
    flow = {e: sp.Integer(0) for e in cap}

    def residual(u, v):
        return cap.get((u, v), 0) - flow.get((u, v), 0) + flow.get((v, u), 0)
    paths = []
    while len(paths) < 50:
        prev = {s: None}
        queue = [s]
        while queue and t not in prev:
            u = queue.pop(0)
            for v in nodes:
                if v not in prev and residual(u, v) > 0:
                    prev[v] = u
                    queue.append(v)
        if t not in prev:
            break
        path = [t]
        while prev[path[-1]] is not None:
            path.append(prev[path[-1]])
        path.reverse()
        bott = min(residual(u, v) for u, v in zip(path, path[1:]))
        for u, v in zip(path, path[1:]):
            back = min(flow.get((v, u), 0), bott)
            if back:
                flow[(v, u)] -= back
            if bott - back:
                flow[(u, v)] = flow.get((u, v), 0) + bott - back
        paths.append((path, bott))
    value = sum((b for _, b in paths), sp.Integer(0))
    side = set(prev)
    cut = [(a, b) for (a, b) in cap if a in side and b not in side]
    res.interpretation(rf"{s} \to {t}:\ " + r",\; ".join(rf"\mathrm{{{a}}} \to \mathrm{{{b}}}\,({tex(c)})" for (a, b), c in cap.items()),
                       f"{s} → {t}{colon()}" + ", ".join(f"{a} → {b} ({txt(c)})" for (a, b), c in cap.items()))
    res.add(T("Flot maximal"), item(latex=rf"\varphi_{{\max}} = {tex(value)}", text=f"φmax = {txt(value)}",
                                    caption=T("de %(s)s à %(t)s", s=s, t=t)), primary=True)
    res.add(T("Chaînes augmentantes"), [item(latex=r" \to ".join(rf"\mathrm{{{v}}}" for v in p) + rf"\quad (+{tex(b)})",
                                             text=" → ".join(p) + f" (+{txt(b)})") for p, b in paths]
            + [note(T("Algorithme de Ford-Fulkerson (chaînes les plus courtes d'abord, Edmonds-Karp) : on augmente le flot le long de chaînes "
                      "du graphe résiduel jusqu'à ce qu'il n'en reste plus."))])
    res.add(T("Coupe minimale"), [item(latex=r"\{" + ", ".join(rf"\mathrm{{{v}}}" for v in nodes if v in side) + r"\}\ |\ \{"
                                         + ", ".join(rf"\mathrm{{{v}}}" for v in nodes if v not in side) + r"\}",
                                         text="{" + ", ".join(v for v in nodes if v in side) + "} | {" + ", ".join(v for v in nodes if v not in side) + "}"),
                                  item(latex=" + ".join(tex(cap[e]) for e in cut) + f" = {tex(value)}",
                                       text=" + ".join(txt(cap[e]) for e in cut) + f" = {txt(value)}",
                                       caption=T("arcs coupés %(e)s : capacité de la coupe = flot maximal (théorème flot max / coupe min)",
                                                 e=", ".join(f"{a} → {b}" for a, b in cut)))])
    res.add(T("Flot sur chaque arc"), item(latex=r",\; ".join(rf"\mathrm{{{a}}} \to \mathrm{{{b}}}:\ {tex(flow.get((a, b), 0))}/{tex(c)}" for (a, b), c in cap.items()),
                                           text=", ".join(f"{a} → {b}{colon()}{txt(flow.get((a, b), 0))}/{txt(c)}" for (a, b), c in cap.items())))
    wedges = [(a, b, c) for (a, b), c in cap.items()]
    res.pod(T("Réseau"), lambda: _graph_plot(nodes, wedges, highlight=cut, hl_label=T("coupe minimale"), aria=T("Réseau de transport et coupe minimale"),
                                            labels={v: f"{v}" for v in nodes}), budget=3)
    return True


# ================================================================== decision under uncertainty

def _decision(q, res):
    low = q.lower()
    if not re.search(r"crit[eè]re\s+(?:de\s+|du\s+)?(?:wald|maximin|maximax|minimax|hurwicz|savage|laplace|regret|bayes)|matrice\s+(?:de\s+|des\s+)?(?:gains|paiements|pertes|co[uû]ts)|"
                     r"d[eé]cision\s+(?:dans\s+l'incertain|en\s+univers\s+incertain|sous\s+incertitude)|information\s+parfaite|\b(?:vaip|veip)\b|"
                     r"(?:maximin|maximax|minimax\s+regret|hurwicz|savage|laplace|wald)\s+(?:criterion|decision|rule)|payoff\s+(?:matrix|table)|"
                     r"(?:maximin|maximax)\s+decision|perfect\s+information|\bevpi\b|decision\s+under\s+uncertainty|decision\s+matrix", low):
        return False
    ms = _matrices(q)
    if not ms:
        raise ParseError(T("Donnez la matrice des gains (une ligne par décision, une colonne par état), par ex. « critère de Wald [[10, 2], [6, 5], [3, 8]] »."))
    A = _mat(ms[0])
    m, n = A.shape
    losses = bool(re.search(r"pertes|co[uû]ts|losses|costs", low))
    G = -A if losses else A
    probs = None
    pm = re.search(r"(?:probabilit[eé]s?|probabilit(?:y|ies)|probs?|p)\s*(?:=|:)?\s*\(?\s*((?:\d*[.,]?\d+(?:/\d+)?\s*(?:,|;|et|and)?\s*){2,})\)?", q, re.I)
    if pm:
        probs = [_q(v.replace(",", ".")) for v in re.findall(r"\d+(?:[.]\d+)?(?:/\d+)?|\d+,\d+(?=\s|$|;)", pm.group(1))]
        if len(probs) != n or sum(probs) != 1:
            raise ParseError(T("Il faut une probabilité par état (colonne), de somme 1."))
    alpha = re.search(r"(?:α|alpha|coefficient\s+d'optimisme|optimism\s+coefficient)\s*(?:=|:|de|of)?\s*" + _NUM, q, re.I)
    alpha = _q(alpha.group(1)) if alpha else None
    D = [f"D{i + 1}" for i in range(m)]
    kind = T("pertes") if losses else T("gains")
    res.interpretation(rf"\text{{{kind}}}\ {tex(A)}" + (rf",\quad p = ({', '.join(tex(p) for p in probs)})" if probs else ""),
                       f"{T('pertes') if losses else T('gains')} {txt(A)}" + (f", p = ({', '.join(txt(p) for p in probs)})" if probs else ""))
    sgn = -1 if losses else 1
    crit = []

    def best_of(vals, maximize=True):
        b = max(vals) if maximize else min(vals)
        return b, [D[i] for i, v in enumerate(vals) if v == b]
    rmin = [min(G.row(i)) for i in range(m)]
    rmax = [max(G.row(i)) for i in range(m)]
    regret = sp.Matrix(m, n, lambda i, j: max(G.col(j)) - G[i, j])
    rreg = [max(regret.row(i)) for i in range(m)]
    mean = [sum(G.row(i)) / n for i in range(m)]
    v, who = best_of(rmin)
    crit.append(("wald", T("Wald (maximin, prudent)") if not losses else T("Wald (minimax, prudent)"), who, sgn * v,
                 T("pire résultat de chaque décision %(l)s", l=", ".join(txt(sgn * x) for x in rmin))))
    v, who = best_of(rmax)
    crit.append(("maximax", T("Maximax (optimiste)") if not losses else T("Minimin (optimiste)"), who, sgn * v,
                 T("meilleur résultat de chaque décision %(l)s", l=", ".join(txt(sgn * x) for x in rmax))))
    v, who = best_of(mean)
    crit.append(("laplace", T("Laplace (états équiprobables)"), who, sgn * v, T("moyennes %(l)s", l=", ".join(_n(sgn * x)[1] for x in mean))))
    v, who = best_of(rreg, maximize=False)
    crit.append(("savage", T("Savage (minimax des regrets)"), who, v, T("regret maximal de chaque décision %(l)s", l=", ".join(txt(x) for x in rreg))))
    if alpha is not None:
        hv = [alpha * rmax[i] + (1 - alpha) * rmin[i] for i in range(m)]
        v, who = best_of(hv)
        crit.append(("hurwicz", T("Hurwicz (α = %(a)s)", a=txt(alpha)), who, sgn * v, T("α × meilleur + (1 − α) × pire %(l)s", l=", ".join(_n(sgn * x)[1] for x in hv))))
    if probs:
        emv = [sum(G[i, j] * probs[j] for j in range(n)) for i in range(m)]
        v, who = best_of(emv)
        crit.append(("bayes", T("Espérance (critère de Bayes)"), who, sgn * v, T("espérances %(l)s", l=", ".join(_n(sgn * x)[1] for x in emv))))
    asked = next((k for k, pat in [("wald", r"wald|maximin|prudent"), ("maximax", r"maximax|optimist"), ("savage", r"savage|regret"),
                                   ("laplace", r"laplace"), ("hurwicz", r"hurwicz"), ("bayes", r"bayes|esp[eé]rance|expected\s+(?:value|monetary)")] if re.search(pat, low)), None)

    def crit_item(c):
        k, name, who, v, cap = c
        lt, tt = _n(v)
        return item(latex=rf"\text{{{name}}} : \text{{{', '.join(who)}}}\ ({lt})".replace(" : ", pick(r"\ :\ ", ":\\ ")),
                    text=f"{name}{colon()}{', '.join(who)} ({tt})", caption=cap)
    if probs and re.search(r"information\s+parfaite|\bvaip\b|\bveip\b|perfect\s+information|\bevpi\b", low):
        ev_star = max(emv)
        evpi_w = sum(max(G.col(j)) * probs[j] for j in range(n))
        evpi = evpi_w - ev_star
        res.add(T("Valeur de l'information parfaite"), [item(latex=rf"\text{{{pick('VEIP', 'EVPI')}}} = {_n(sgn * evpi_w)[0]} - {_n(sgn * ev_star)[0]} = {_n(evpi)[0]}",
                                                             text=f"{pick('VEIP', 'EVPI')} = {_n(sgn * evpi_w)[1]} − {_n(sgn * ev_star)[1]} = {_n(evpi)[1]}",
                                                             caption=T("espérance avec information parfaite moins meilleure espérance sans information"))], primary=True)
        res.add(T("Critères"), [crit_item(c) for c in crit])
    elif asked:
        c = next(c for c in crit if c[0] == asked)
        res.add(T("Décision"), crit_item(c), primary=True)
        res.add(T("Autres critères"), [crit_item(x) for x in crit if x[0] != asked])
    else:
        res.add(T("Critères"), [crit_item(c) for c in crit], primary=True)
    res.add(T("Matrice des regrets"), item(latex=tex(regret), text=txt(regret), caption=T("regret = meilleur résultat de l'état − résultat obtenu")))
    return True


# ================================================================== continuous optimisation

def _point(text):
    text = text.strip()
    if text.startswith("("):
        return [_q(v) for v in split_top(text.strip("()"), (",",))]
    return [_q(text)]


def _gradient_descent(q, res):
    m = (re.match(r"^(?:la\s+)?(?:m[eé]thode\s+de\s+(?:la\s+)?)?descente\s+de\s+gradient(?:\s+[aà]\s+pas\s+(?:fixe|constant))?\s+(?:sur|pour|de|appliqu[eé]e\s+[aà])\s+(?:f\s*=\s*)?(.+?)\s+"
                  r"(?:depuis|[aà]\s+partir\s+de|en\s+partant\s+de|partant\s+de)\s+(?:x0\s*=\s*)?(\([^()]*\)|-?[\d.]+)\s*,?\s*(?:(?:avec\s+(?:un\s+)?)?(?:pas|taux\s+d'apprentissage|α)\s*(?:=|de)?\s*([\d.]+))?\s*,?\s*(?:(\d+)\s+it[eé]rations?)?$", q, re.I)
         or re.match(r"^(?:the\s+)?gradient\s+descent\s+(?:on|for|of|applied\s+to)\s+(?:f\s*=\s*)?(.+?)\s+(?:from|starting\s+(?:at|from))\s+(?:x0\s*=\s*)?(\([^()]*\)|-?[\d.]+)\s*,?\s*"
                     r"(?:(?:with\s+(?:a\s+)?)?(?:step(?:\s+size)?|learning\s+rate|α|alpha)\s*(?:=|of)?\s*([\d.]+))?\s*,?\s*(?:(\d+)\s+iterations?)?$", q, re.I))
    if not m:
        return False
    f = parse_math(m.group(1))
    V = sorted(f.free_symbols, key=str)
    x0 = _point(m.group(2))
    if not V or len(V) != len(x0) or len(V) > 3:
        raise ParseError(T("Le point de départ doit avoir une coordonnée par variable."))
    step = float(m.group(3)) if m.group(3) else 0.1
    shown = int(m.group(4)) if m.group(4) else 5
    grad = [sp.diff(f, v) for v in V]
    fl = sp.lambdify(V, f, "math")
    gl = sp.lambdify(V, grad, "math")
    x = [float(v) for v in x0]
    rows, k, conv = [], 0, None
    for k in range(5001):
        g = gl(*x)
        gn = math.sqrt(sum(c * c for c in g))
        if k <= shown:
            rows.append((k, list(x), fl(*x), gn))
        if gn < 1e-8:
            conv = k
            break
        if gn > 1e12 or any(math.isnan(c) for c in x):
            break
        x = [a - step * b for a, b in zip(x, g)]
    fmt = lambda v: "0" if abs(v) < 1e-7 else f"{v:.6g}"
    pt = lambda xs: "(" + ", ".join(fmt(c) for c in xs) + ")" if len(xs) > 1 else fmt(xs[0])
    res.interpretation(rf"f = {tex(f)},\quad x_0 = {pt([float(v) for v in x0])},\quad \alpha = {step:g}",
                       f"f = {txt(f)}, x0 = {pt([float(v) for v in x0])}, α = {step:g}")
    res.add(T("Itération"), item(latex=r"x_{k+1} = x_k - \alpha \nabla f(x_k),\quad \nabla f = \left(" + ", ".join(tex(g) for g in grad) + r"\right)",
                                  text="x_(k+1) = x_k − α ∇f(x_k), ∇f = (" + ", ".join(txt(g) for g in grad) + ")"))
    hdr = ["k", r"x_k", r"f(x_k)", r"\|\nabla f(x_k)\|"]
    its = item(latex=_array(hdr, [[str(k_), pt(x_), fmt(fx), fmt(gn)] for k_, x_, fx, gn in rows]),
               text=pick(" ; ", "; ").join(f"{k_}{colon()}{pt(x_)}, f ≈ {fmt(fx)}" for k_, x_, fx, gn in rows))
    f4 = lambda v: "0" if abs(v) < 1e-7 else f"{v:.4g}"
    its["narrow"] = _array(hdr[:3], [[str(k_), "(" + ", ".join(f4(c) for c in x_) + ")" if len(x_) > 1 else f4(x_[0]), f4(fx)] for k_, x_, fx, gn in rows])
    res.add(T("Itérations"), its)
    if conv is not None:
        conv_items = [item(latex=rf"x^* \approx {pt(x)},\quad f(x^*) \approx {fmt(fl(*x))}", text=f"x* ≈ {pt(x)}, f(x*) ≈ {fmt(fl(*x))}",
                           caption=T("‖∇f‖ < 10⁻⁸ après %(k)s itérations", k=conv))]
        try:
            crit = [c for c in sp.solve(grad, V, dict=True) if all(c.get(v, v).is_real for v in V) and len(c) == len(V)]
        except Exception:
            crit = []
        near = [c for c in crit if all(abs(float(c[v]) - a) < 1e-5 for v, a in zip(V, x))]
        if near:
            c = near[0]
            exact = [c[v] for v in V]
            conv_items.append(item(latex=r"\nabla f = 0 \iff " + (r"\left(" + ", ".join(tex(e) for e in exact) + r"\right)" if len(V) > 1 else f"{tex(V[0])} = {tex(exact[0])}")
                                   + rf",\quad f = {tex(sp.simplify(f.subs(c)))}",
                                   text="∇f = 0 ⇔ (" + ", ".join(txt(e) for e in exact) + f"), f = {txt(sp.simplify(f.subs(c)))}", caption=T("point critique exact")))
        res.add(T("Convergence"), conv_items, primary=True)
    else:
        res.add(T("Convergence"), note(T("Pas de convergence : le pas α est sans doute trop grand (ou f n'est pas bornée inférieurement).")), primary=True)
    H = sp.hessian(f, V)
    if all(e.is_number for e in H):
        ev = [float(sp.re(e)) for e in H.eigenvals(multiple=True)]
        if ev and min(ev) > 0:
            res.add(T("Condition de convergence"), note(T("f est quadratique de hessienne constante, de valeurs propres %(l)s : la méthode converge pour 0 < α < 2/λmax = %(b)s.",
                                                         l=", ".join(f"{v:.4g}" for v in sorted(ev)), b=f"{2 / max(ev):.4g}")))
    return True


def _newton_opt(q, res):
    m = (re.match(r"^(?:la\s+)?m[eé]thode\s+de\s+newton\s+(?:pour\s+)?(minimiser|maximiser|optimiser)\s+(?:f\s*=\s*)?(.+?)\s+(?:depuis|[aà]\s+partir\s+de|en\s+partant\s+de|partant\s+de)\s+"
                  r"(?:x0?\s*=\s*)?(\([^()]*\)|-?[\d.]+)$", q, re.I)
         or re.match(r"^(?:the\s+)?newton'?s?\s+method\s+(?:to|for)\s+(minimi[sz]e|maximi[sz]e|optimi[sz]e|optimization\s+of|minimizing|maximizing)\s+(?:f\s*=\s*)?(.+?)\s+"
                     r"(?:from|starting\s+(?:at|from))\s+(?:x0?\s*=\s*)?(\([^()]*\)|-?[\d.]+)$", q, re.I))
    if not m:
        return False
    f = parse_math(m.group(2))
    V = sorted(f.free_symbols, key=str)
    x0 = _point(m.group(3))
    if not V or len(V) != len(x0) or len(V) > 3:
        raise ParseError(T("Le point de départ doit avoir une coordonnée par variable."))
    grad = sp.Matrix([sp.diff(f, v) for v in V])
    H = sp.hessian(f, V)
    gl = sp.lambdify(V, grad, "mpmath")
    Hl = sp.lambdify(V, H, "mpmath")
    import mpmath
    mpmath.mp.dps = 30
    x = mpmath.matrix([mpmath.mpf(str(float(v))) for v in x0])
    rows = []
    for k in range(40):
        rows.append([mpmath.mpf(c) for c in x])
        g = mpmath.matrix(gl(*x))
        Hm = mpmath.matrix(Hl(*x))
        try:
            d = mpmath.lu_solve(Hm, g)
        except ZeroDivisionError:
            raise ParseError(T("Hessienne singulière : la méthode de Newton s'arrête."))
        x = x - d
        if mpmath.norm(d) < mpmath.mpf(10) ** -20:
            rows.append([mpmath.mpf(c) for c in x])
            break
    xs = [sp.Float(str(c), 15) for c in x]
    fmt = lambda v: mpmath.nstr(v, 12)
    pt = lambda xs_: "(" + ", ".join(fmt(c) for c in xs_) + ")" if len(xs_) > 1 else fmt(xs_[0])
    res.interpretation(rf"f = {tex(f)},\quad x_0 = {pt([mpmath.mpf(str(float(v))) for v in x0])}", f"f = {txt(f)}, x0 = {pt([mpmath.mpf(str(float(v))) for v in x0])}")
    if len(V) == 1:
        res.add(T("Itération"), item(latex=rf"x_{{k+1}} = x_k - \frac{{f'(x_k)}}{{f''(x_k)}},\quad f' = {tex(grad[0])},\quad f'' = {tex(H[0])}",
                                      text=f"x_(k+1) = x_k − f'(x_k)/f''(x_k), f' = {txt(grad[0])}, f'' = {txt(H[0])}"))
    else:
        res.add(T("Itération"), item(latex=r"x_{k+1} = x_k - H(x_k)^{-1} \nabla f(x_k)", text="x_(k+1) = x_k − H(x_k)^-1 ∇f(x_k)"))
    res.add(T("Itérations"), [item(latex=rf"x_{{{k}}} = {pt(r)}", text=f"x{k} = {pt(r)}") for k, r in enumerate(rows[:8])])
    sub = dict(zip(V, xs))
    Hx = H.subs(sub).evalf()
    ev = [float(sp.re(e)) for e in Hx.eigenvals(multiple=True)]
    nature = T("minimum local") if min(ev) > 0 else T("maximum local") if max(ev) < 0 else T("point selle") if min(ev) < 0 < max(ev) else T("point critique dégénéré")
    exact = None
    if len(V) == 1:
        try:
            for r in sp.solve(grad[0], V[0]):
                if r.is_real and abs(float(r) - float(xs[0])) < 1e-9:
                    exact = r
        except Exception:
            exact = None
    fval = f.subs(sub).evalf(12)
    res.add(T("Point critique"), [item(latex=(rf"x^* = {tex(exact)} \approx {pt(rows[-1])}" if exact is not None else rf"x^* \approx {pt(rows[-1])}"),
                                       text=(f"x* = {txt(exact)} ≈ {pt(rows[-1])}" if exact is not None else f"x* ≈ {pt(rows[-1])}"),
                                       caption=T("%(n)s, convergence quadratique en %(k)s itérations", n=nature, k=len(rows) - 1)),
                                  item(latex=rf"f(x^*) \approx {num_str(fval, 10)[0]}", text=f"f(x*) ≈ {num_str(fval, 10)[0]}")], primary=True)
    if (m.group(1).lower().startswith(("min",)) and min(ev) <= 0) or (m.group(1).lower().startswith("max") and max(ev) >= 0):
        res.add(T("Attention"), note(T("La méthode de Newton cherche un point critique (∇f = 0) : celui-ci n'est pas un %(w)s.",
                                       w=T("minimum") if m.group(1).lower().startswith("min") else T("maximum"))), warn=True)
    return True


def _greek(s):
    return re.sub(r"\bmu(\d)", r"μ\1", re.sub(r"\blambda(\d)", r"λ\1", s))


def _kkt(q, res):
    m = (re.match(r"^(?:les\s+)?conditions\s+(?:de\s+)?(?:kkt|karush[- ]kuhn[- ]tucker)\s+(?:pour\s+)?(minimiser|maximiser)\s+(.+?)\s+(?:sous|avec)\s+(?:les?\s+contraintes?\s+|la\s+contrainte\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:kkt|karush[- ]kuhn[- ]tucker)\s+conditions?\s+(?:for\s+)?(?:to\s+)?(minimi[sz]e|maximi[sz]e)\s+(.+?)\s+(?:subject\s+to|s\.\s*t\.|with)\s+(.+)$", q, re.I)
         or re.match(rf"^(minimiser|maximiser|minimi[sz]e|maximi[sz]e)\s+(.+?)\s+{_LP_SEP}\s+(.+?)\s+(?:avec\s+les\s+conditions\s+(?:de\s+)?kkt|par\s+kkt|using\s+kkt|with\s+kkt(?:\s+conditions)?)$", q, re.I))
    if not m:
        return False
    maximize = m.group(1).lower().startswith("max")
    f = sp.expand(parse_math(m.group(2)))
    ineq, eq = [], []
    for p in split_top(_expand_nonneg(m.group(3).rstrip(" .?")), (",", ";", " et ", " and ")):
        r = split_relation(p)
        if r is None:
            raise ParseError(T("Contrainte illisible : « %(c)s ».", c=p.strip()))
        l_, op, r_ = r
        e = sp.expand(parse_math(l_) - parse_math(r_))
        if op in ("<=", "≤", "<"):
            ineq.append(e)
        elif op in (">=", "≥", ">"):
            ineq.append(-e)
        else:
            eq.append(e)
    V = sorted(f.free_symbols.union(*[g.free_symbols for g in ineq + eq]), key=str)
    if not V or len(V) > 3 or len(ineq) > 4 or len(eq) > 2:
        raise ParseError(T("Au plus 3 variables, 4 inégalités et 2 égalités."))
    F = -f if maximize else f
    mus = sp.symbols(f"mu1:{len(ineq) + 1}", real=True) if ineq else ()
    lams = sp.symbols(f"lambda1:{len(eq) + 1}", real=True) if eq else ()
    Lag = F + sum(mu * g for mu, g in zip(mus, ineq)) + sum(la * h for la, h in zip(lams, eq))
    stat = [sp.diff(Lag, v) for v in V]
    points = []
    for k in range(len(ineq) + 1):
        for act in itertools.combinations(range(len(ineq)), k):
            eqs = stat + [ineq[i] for i in act] + list(eq) + [mus[i] for i in range(len(ineq)) if i not in act]
            unknowns = list(V) + list(mus) + list(lams)
            try:
                sols = sp.solve(eqs, unknowns, dict=True)
            except Exception:
                continue
            for s in sols:
                if any(u not in s for u in V):
                    continue
                vals = {u: s.get(u, sp.Integer(0)) for u in unknowns}
                if not all(v.is_real for v in vals.values()):
                    continue
                if any(g.subs(vals) > 0 for g in ineq) or any(vals[mu] < 0 for mu in mus):
                    continue
                key = tuple(vals[v] for v in V)
                if key not in [p[0] for p in points]:
                    points.append((key, vals, f.subs(vals)))
    gsym = lambda i: f"g_{{{i + 1}}}"
    shown_c = [rf"{gsym(i)} = {tex(g)} \le 0" for i, g in enumerate(ineq)] + [rf"h_{{{j + 1}}} = {tex(h)} = 0" for j, h in enumerate(eq)]
    res.interpretation((r"\max\ " if maximize else r"\min\ ") + tex(f) + r"\quad \text{" + T("sous") + r"}\quad " + r",\ ".join(shown_c),
                       f"{'max' if maximize else 'min'} {txt(f)} | " + ", ".join(f"g{i + 1} = {txt(g)} ≤ 0" for i, g in enumerate(ineq)) + "".join(f", h{j + 1} = {txt(h)} = 0" for j, h in enumerate(eq)))
    conds = [item(latex=r"\nabla " + (r"(-f)" if maximize else "f") + "".join(rf" + \mu_{{{i + 1}}} \nabla {gsym(i)}" for i in range(len(ineq)))
                  + "".join(rf" + \lambda_{{{j + 1}}} \nabla h_{{{j + 1}}}" for j in range(len(eq))) + r" = 0",
                  text="∇" + ("(−f)" if maximize else "f") + "".join(f" + μ{i + 1} ∇g{i + 1}" for i in range(len(ineq)))
                  + "".join(f" + λ{j + 1} ∇h{j + 1}" for j in range(len(eq))) + " = 0", caption=T("stationnarité")),
             item(latex=", ".join(rf"{tex(s)} = 0" for s in stat), text=", ".join(f"{_greek(txt(s))} = 0" for s in stat), caption=T("soit"))]
    if ineq:
        conds += [item(latex=r"\mu_i \ge 0,\quad \mu_i\, g_i = 0,\quad g_i \le 0", text="μi ≥ 0, μi gi = 0, gi ≤ 0",
                       caption=T("admissibilité duale, complémentarité, admissibilité primale"))]
    res.add(T("Conditions KKT"), conds)
    if not points:
        res.add(T("Points KKT"), note(T("Aucun point ne vérifie les conditions KKT.")), primary=True)
        return True
    best = (max if maximize else min)(points, key=lambda p: float(p[2]))
    items = []
    for key, vals, fv in points:
        mult = ", ".join([f"{tex(mu)} = {tex(vals[mu])}" for mu in mus] + [f"{tex(la)} = {tex(vals[la])}" for la in lams])
        multt = ", ".join([f"μ{i + 1} = {txt(vals[mu])}" for i, mu in enumerate(mus)] + [f"λ{j + 1} = {txt(vals[la])}" for j, la in enumerate(lams)])
        items.append(item(latex=r"\left(" + ", ".join(tex(c) for c in key) + rf"\right),\quad f = {tex(fv)}" + (rf",\quad {mult}" if mult else ""),
                          text="(" + ", ".join(txt(c) for c in key) + f"), f = {txt(fv)}" + (f", {multt}" if multt else ""),
                          caption=T("optimum") if (key, vals, fv) == best else None))
    res.add(T("Points KKT"), items, primary=True)
    convex = False
    try:
        Hs = [sp.hessian(e, V) for e in [F] + ineq]
        convex = all(all(x.is_number for x in Hm) and all(float(sp.re(ev)) >= -1e-12 for ev in Hm.eigenvals(multiple=True)) for Hm in Hs) and \
            all(sp.Poly(h, *V).total_degree() <= 1 for h in eq)
    except Exception:
        convex = False
    res.add(T("Conclusion"), note(T("Problème convexe (objectif et contraintes convexes, égalités affines) : un point KKT est un optimum global.") if convex else
                                  T("Les conditions KKT sont nécessaires (sous qualification des contraintes) ; on compare ici les points KKT obtenus.")))
    return True


def _convexity(q, res):
    m = (re.match(r"^(?:la\s+fonction\s+)?(?:f\s*=\s*|f\(.+?\)\s*=\s*)?(.+?)\s+est[- ]elle\s+(convexe|concave|strictement\s+convexe)\s*\??$", q, re.I)
         or re.match(r"^is\s+(?:the\s+function\s+)?(?:f\s*=\s*|f\(.+?\)\s*=\s*)?(.+?)\s+(convex|concave|strictly\s+convex)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+)?(convexit[eé]|concavit[eé])\s+de\s+(?:la\s+fonction\s+)?(?:f\s*=\s*)?(.+?)\s*$", q, re.I))
    if not m:
        return False
    if m.group(1).lower().startswith(("convexit", "concavit")):
        f_text = m.group(2)
    else:
        f_text = m.group(1)
    f = parse_math(f_text)
    V = sorted(f.free_symbols, key=str)
    if len(V) < 2 and m.group(1).lower().startswith(("convexit", "concavit")):
        return False             # one variable: the function-study handler
    if not V or len(V) > 3:
        return False
    H = sp.hessian(f, V).applyfunc(sp.simplify)
    res.interpretation(rf"f = {tex(f)}", f"f = {txt(f)}")
    minors = [sp.simplify(H[:k, :k].det()) for k in range(1, len(V) + 1)]
    const = all(e.is_number for e in H)
    verdict, why = None, []
    if len(V) == 1:
        f2 = H[0]
        res.add(T("Dérivée seconde"), item(latex=rf"f''({tex(V[0])}) = {tex(f2)}", text=f"f''({V[0]}) = {txt(f2)}"))
        x = V[0]
        try:
            neg = sp.solve_univariate_inequality(f2 < 0, x, relational=False, domain=sp.S.Reals)
            pos = sp.solve_univariate_inequality(f2 > 0, x, relational=False, domain=sp.S.Reals)
        except Exception:
            return False
        if neg is sp.S.EmptySet:
            verdict = T("strictement convexe sur ℝ") if (sp.S.Reals - pos).is_finite_set or (sp.S.Reals - pos) is sp.S.EmptySet else T("convexe sur ℝ")
        elif pos is sp.S.EmptySet:
            verdict = T("concave sur ℝ")
        else:
            verdict = T("ni convexe ni concave sur ℝ : convexe sur %(p)s, concave sur %(n)s", p=txt(pos), n=txt(neg))
    else:
        res.add(T("Matrice hessienne"), item(latex=f"H = {tex(H)}", text=f"H = {txt(H)}"))
        if const:
            ev = H.eigenvals(multiple=True)
            evf = [float(sp.re(e)) for e in ev]
            why.append(item(latex=r"\lambda \in \{" + ", ".join(tex(sp.nsimplify(e)) for e in ev) + r"\}", text="λ ∈ {" + ", ".join(txt(e) for e in ev) + "}",
                            caption=T("valeurs propres de H")))
            why.append(item(latex=", ".join(rf"\Delta_{{{k + 1}}} = {tex(d)}" for k, d in enumerate(minors)), text=", ".join(f"Δ{k + 1} = {txt(d)}" for k, d in enumerate(minors)),
                            caption=T("mineurs principaux dominants")))
            if min(evf) > 1e-12:
                verdict = T("strictement convexe sur ℝ^%(n)s (H définie positive)", n=len(V))
            elif min(evf) >= -1e-12:
                verdict = T("convexe sur ℝ^%(n)s (H semi-définie positive)", n=len(V))
            elif max(evf) < -1e-12:
                verdict = T("strictement concave sur ℝ^%(n)s (H définie négative)", n=len(V))
            elif max(evf) <= 1e-12:
                verdict = T("concave sur ℝ^%(n)s (H semi-définie négative)", n=len(V))
            else:
                verdict = T("ni convexe ni concave (H indéfinie)")
        else:
            why.append(item(latex=", ".join(rf"\Delta_{{{k + 1}}} = {tex(d)}" for k, d in enumerate(minors)), text=", ".join(f"Δ{k + 1} = {txt(d)}" for k, d in enumerate(minors)),
                            caption=T("mineurs principaux dominants")))
            nonneg = all(getattr(d, "is_nonnegative", None) for d in minors) or all(
                getattr(sp.factor(d), "is_nonnegative", None) for d in minors)
            if all(getattr(d, "is_positive", None) for d in minors):
                verdict = T("strictement convexe sur ℝ^%(n)s (H définie positive en tout point)", n=len(V))
            elif nonneg and len(V) == 2 and all(getattr(H[i, i], "is_nonnegative", None) for i in range(2)):
                verdict = T("convexe sur ℝ^%(n)s (H semi-définie positive en tout point)", n=len(V))
            else:
                verdict = T("convexe là où la hessienne est semi-définie positive (Δ₁ ≥ 0, Δ₂ ≥ 0…) ; la conclusion dépend du point")
                conds = [H[i, i] for i in range(len(V))] + minors[1:]
                syms = set().union(*[c.free_symbols for c in conds])
                if len(syms) == 1:
                    (z,) = syms
                    try:
                        region = sp.S.Reals
                        for c in conds:
                            if not c.is_number:
                                region = region.intersect(sp.solve_univariate_inequality(c >= 0, z, relational=False, domain=sp.S.Reals))
                        if region is sp.S.EmptySet:
                            verdict = T("convexe nulle part : la hessienne n'est jamais semi-définie positive")
                        else:
                            verdict = T("pas convexe sur ℝ^%(n)s ; convexe sur la région %(z)s ∈ %(r)s, où la hessienne est semi-définie positive",
                                        n=len(V), z=str(z), r=txt(region))
                    except Exception:
                        pass
    res.add(pick("Convexité", "Convexity"), note(verdict[0].upper() + verdict[1:] if verdict else T("Indéterminé.")), primary=True)
    if why:
        res.add(T("Justification"), why + [note(T("f est convexe si et seulement si sa hessienne est semi-définie positive en tout point (critère de Sylvester pour les mineurs)."))])
    return True


# ================================================================== dispatcher

_SUBS = (_simplex, _knapsack, _assignment, _transport, _queue, _little, _eoq, _markov, _nash, _zero_sum, _cpm, _maxflow, _decision,
         _gradient_descent, _newton_opt, _kkt, _convexity, _lp_normalize)


def handle_operations_research(q, res):
    q = q.strip().rstrip(" ?")
    for sub in _SUBS:
        if sub(q, res):
            return True
    return False
