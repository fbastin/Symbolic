"""Propositional logic (truth tables, normal forms) and sets and intervals."""

from __future__ import annotations

import re

import sympy as sp
from sympy import S, Symbol, oo

from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_top
from .common import colon, item, _lead_cmd, note, _SET_NAMES, _set_text, tex, txt
from .generic import _interval_relational


# ================================================================== propositional logic

_LOGIC_TOKENS = [
    ("EQV", r"<=>|<->|⇔|↔|≡|\bssi\b|\biff\b|\bsi\s+et\s+seulement\s+si\b|\b[eé]quivaut\s+[aà]\b|\bequivalent\s+to\b"),
    ("IMP", r"=>|->|⇒|→|\bimplique\b|\bimplies\b"),
    ("XOR", r"\bxor\b|⊕|⊻|\bou\s+exclusif\b"),
    ("OR", r"\|\||\||∨|\bou\b|\bor\b"),
    ("AND", r"&&|&|∧|\bet\b|\band\b"),
    ("NOT", r"¬|!|~|\bnon\b|\bnot\b"),
    ("TRUE", r"\bvrai\b|\btrue\b|⊤"),
    ("FALSE", r"\bfaux\b|\bfalse\b|⊥"),
    ("LP", r"\("), ("RP", r"\)"),
    ("VAR", r"\b[A-Za-z]\b"),
    ("WS", r"\s+"),
]
_LOGIC_RE = re.compile("|".join(f"(?P<{name}>{pat})" for name, pat in _LOGIC_TOKENS), re.I)


def parse_logic(text):
    """Propositional formula -> SymPy boolean, or None if the text is not one."""
    tokens, pos = [], 0
    while pos < len(text):
        m = _LOGIC_RE.match(text, pos)
        if not m:
            return None
        if m.lastgroup != "WS":
            tokens.append((m.lastgroup, m.group(0)))
        pos = m.end()
    if not any(k in ("AND", "OR", "NOT", "IMP", "EQV", "XOR") for k, _ in tokens):
        return None
    k = [0]

    def peek():
        return tokens[k[0]][0] if k[0] < len(tokens) else None

    def take(kind):
        if peek() != kind:
            raise ValueError
        k[0] += 1
        return tokens[k[0] - 1][1]

    def equiv():
        left = implies()
        while peek() == "EQV":
            take("EQV")
            left = sp.Equivalent(left, implies())
        return left

    def implies():
        left = disj()
        if peek() == "IMP":
            take("IMP")
            return sp.Implies(left, implies())
        return left

    def disj():
        left = xor()
        while peek() == "OR":
            take("OR")
            left = sp.Or(left, xor())
        return left

    def xor():
        left = conj()
        while peek() == "XOR":
            take("XOR")
            left = sp.Xor(left, conj())
        return left

    def conj():
        left = neg()
        while peek() == "AND":
            take("AND")
            left = sp.And(left, neg())
        return left

    def neg():
        if peek() == "NOT":
            take("NOT")
            return sp.Not(neg())
        if peek() == "LP":
            take("LP")
            e = equiv()
            take("RP")
            return e
        if peek() == "TRUE":
            take("TRUE")
            return sp.true
        if peek() == "FALSE":
            take("FALSE")
            return sp.false
        return Symbol(take("VAR"))

    try:
        with sp.evaluate(False):
            e = equiv()
    except ValueError:
        return None
    if k[0] != len(tokens):
        return None
    return e


_LOGIC_OPS = [(sp.Equivalent, " ⇔ "), (sp.Implies, " ⇒ "), (sp.Xor, " ⊕ "), (sp.Or, " ∨ "), (sp.And, " ∧ ")]


def _logic_text(e, top=True):
    if e is sp.true or e is sp.false:
        return pick("vrai", "true") if e is sp.true else pick("faux", "false")
    if isinstance(e, Symbol):
        return e.name
    if isinstance(e, sp.Not):
        return "¬" + _logic_text(e.args[0], False)
    for cls, sym in _LOGIC_OPS:
        if isinstance(e, cls):
            inner = sym.join(_logic_text(a, False) for a in e.args)
            return inner if top else f"({inner})"
    return txt(e)


def _logic_tex(e):
    if e is sp.true or e is sp.false:
        return r"\text{%s}" % (pick("vrai", "true") if e is sp.true else pick("faux", "false"))
    return tex(e)


def _logic_item(e):
    return item(latex=_logic_tex(e), text=_logic_text(e))


_LOGIC_CMDS = [
    ("table", r"table\s+de\s+v[eé]rit[eé](?:\s+pour)?|truth\s+table(?:\s+for)?"),
    ("cnf", r"forme\s+normale\s+conjonctive|fnc|cnf|conjunctive\s+normal\s+form"),
    ("dnf", r"forme\s+normale\s+disjonctive|fnd|dnf|disjunctive\s+normal\s+form"),
    ("taut", r"(?:est[- ]ce\s+(?:que\s+)?|is\s+)?(?:une\s+|a\s+)?tautologie|tautology|valide|valid"),
    ("sat", r"satisfiab(?:le|ilit[eé]|ility)|satisfaisable"),
    ("simp", r"simplif(?:y|ie|ier|iez)|r[eé]duire|simplification\s+(?:de|of)"),
]


def handle_logic(q, res):
    kind, body = None, q
    for key, pat in _LOGIC_CMDS:
        m = _lead_cmd(q, pat)
        if m:
            kind, body = key, m.group(1)
            break
    m = re.match(r"^\s*(?:is\s+(.+?)\s+(?:a\s+tautology|valid|satisfiable)|est[- ]ce\s+que\s+(.+?)\s+est\s+"
                 r"(?:une\s+tautologie|valide|satisfaisable)|(.+?)\s+est[- ]elle\s+(?:une\s+tautologie|valide|"
                 r"satisfaisable))\s*\??\s*$", q, re.I)
    if m:
        kind, body = "taut", next(g for g in m.groups() if g)
    e = parse_logic(body.strip().rstrip("?"))
    if e is None:
        return False
    vars_ = sorted(e.free_symbols, key=lambda s_: s_.name)
    if len(vars_) > 8:
        raise ParseError(T("Trop de variables (8 au plus)."))
    res.interpretation(_logic_tex(e), _logic_text(e))
    import itertools
    rows = []
    for values in itertools.product([True, False], repeat=len(vars_)):
        v = e.subs(dict(zip(vars_, values)))
        rows.append((values, bool(v)))
    taut, contra = all(r for _, r in rows), not any(r for _, r in rows)
    yes, no = pick("V", "T"), "F"
    if taut:
        status = T("Tautologie : la formule est toujours vraie.")
    elif contra:
        status = T("Contradiction : la formule est toujours fausse.")
    else:
        n_true = sum(1 for _, r in rows if r)
        status = T("Satisfaisable : vraie dans %(k)s cas sur %(n)s.", k=n_true, n=len(rows))
    res.add(T("Nature"), note(status), primary=kind in ("taut", "sat"))
    simple = sp.simplify_logic(e) if len(vars_) <= 8 else e
    res.add(T("Forme simplifiée"), _logic_item(simple), primary=kind in (None, "simp"))
    if len(vars_) <= 6:
        head = " & ".join(tex(v) for v in vars_) + r" & " + _logic_tex(e)
        body_rows = r" \\ ".join(" & ".join(yes if b else no for b in vals) + " & " + (yes if r else no)
                                 for vals, r in rows)
        table = r"\begin{array}{" + "c" * len(vars_) + r"|c}" + head + r" \\ \hline " + body_rows + r"\end{array}"
        text = "\n".join(" ".join(yes if b else no for b in vals) + " | " + (yes if r else no) for vals, r in rows)
        res.add(T("Table de vérité"), item(latex=table, text=" ".join(v.name for v in vars_) + " | f\n" + text),
                primary=kind == "table")
    small = len(vars_) <= 6
    res.pod(T("Forme normale conjonctive"), lambda: _logic_item(sp.to_cnf(e, simplify=small)),
            budget=4, primary=kind == "cnf")
    res.pod(T("Forme normale disjonctive"), lambda: _logic_item(sp.to_dnf(e, simplify=small)),
            budget=4, primary=kind == "dnf")
    if not taut and not contra:
        model = next(vals for vals, r in rows if r)
        counter = next(vals for vals, r in rows if not r)
        res.add(T("Exemples"), [
            item(latex=r",\; ".join(f"{tex(v)} = {yes if b else no}" for v, b in zip(vars_, model)),
                 text=", ".join(f"{v} = {yes if b else no}" for v, b in zip(vars_, model)), caption=T("vraie pour")),
            item(latex=r",\; ".join(f"{tex(v)} = {yes if b else no}" for v, b in zip(vars_, counter)),
                 text=", ".join(f"{v} = {yes if b else no}" for v, b in zip(vars_, counter)), caption=T("fausse pour"))])
    return True


# ================================================================== sets and intervals

_SET_OPS = [("∪", r"∪|\bunion\b|\bU\b(?=\s*[\[\]{ℝℤℕℚ∅])"), ("∩", r"∩|\binter(?:section)?\b"),
            ("∖", r"∖|\\\\|\\|\bpriv[eé]\s+de\b|\bminus\b|\bsauf\b"), ("Δ", r"Δ|△")]
_SPECIAL_SETS = {"ℝ": S.Reals, "ℤ": S.Integers, "ℕ": S.Naturals0, "ℚ": S.Rationals, "∅": S.EmptySet}


def _set_atom(text):
    t = text.strip()
    if t in _SPECIAL_SETS:
        return _SPECIAL_SETS[t]
    if t.startswith("{") and t.endswith("}"):
        inner = t[1:-1].strip()
        if not inner:
            return S.EmptySet
        return sp.FiniteSet(*[parse_math(p) for p in split_top(inner, (",", ";"))])
    m = re.fullmatch(r"([\[\](])\s*([^\[\](),;]+?)\s*[,;]\s*([^\[\](),;]+?)\s*([\[\])])", t)
    if m:
        def bound(b):
            b = re.sub(r"\binf(?:ini|inity)?\b|∞", "oo", b.strip())
            v = parse_math(b)
            if v.free_symbols or not v.is_extended_real:
                raise ParseError("bound")
            return v
        try:
            a, b = bound(m.group(2)), bound(m.group(3))
        except Exception:
            return None
        if a > b:
            return None
        left_open, right_open = m.group(1) in "](", m.group(4) in "[)"
        return sp.Interval(a, b, left_open or a == -oo, right_open or b == oo)
    return None


def parse_set_expression(text, with_latex=False):
    """'{1,2} ∪ [3, 4[ ∩ ℝ' -> SymPy set (left to right, ∩ binds tighter), or None."""
    pieces, ops, pos, depth, start = [], [], 0, 0, 0
    t = text.strip()
    op_re = re.compile("|".join(f"(?P<o{i}>{pat})" for i, (_, pat) in enumerate(_SET_OPS)), re.I)
    while pos < len(t):
        c = t[pos]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        if depth == 0:
            m = op_re.match(t, pos)
            if m and t[start:pos].strip():
                pieces.append(t[start:pos])
                ops.append(_SET_OPS[int(m.lastgroup[1:])][0])
                pos = start = m.end()
                continue
        pos += 1
    pieces.append(t[start:])
    if not ops:
        return None
    atoms = [_set_atom(p) for p in pieces]
    if any(a is None for a in atoms):
        return None
    op_tex = {"∪": r"\cup", "∩": r"\cap", "∖": r"\setminus", "Δ": r"\,\Delta\,"}
    latex = _set_tex(atoms[0]) + "".join(f" {op_tex[o]} {_set_tex(a)}" for o, a in zip(ops, atoms[1:]))
    # ∩ and × first, then ∪, ∖, Δ from left to right
    vals, rest_ops = [atoms[0]], []
    for op, a in zip(ops, atoms[1:]):
        if op == "∩":
            vals[-1] = sp.Intersection(vals[-1], a)
        else:
            vals.append(a)
            rest_ops.append(op)
    result = vals[0]
    for op, a in zip(rest_ops, vals[1:]):
        result = sp.Union(result, a) if op == "∪" else sp.Complement(result, a) if op == "∖" else \
            sp.SymmetricDifference(result, a)
    return (result, latex) if with_latex else result


def _set_tex(s_):
    if s_ in _SET_NAMES:
        return _SET_NAMES[s_][0]
    if isinstance(s_, sp.Union):
        return r" \cup ".join(_set_tex(a) for a in s_.args)
    if isinstance(s_, sp.Complement):
        return rf"{_set_tex(s_.args[0])} \setminus {_set_tex(s_.args[1])}"
    if isinstance(s_, sp.FiniteSet):
        return r"\left\{" + ", ".join(tex(a) for a in s_.args) + r"\right\}"
    return tex(s_)


_SET_CMDS = [
    ("card", r"cardinal(?:it[eé])?|card|nombre\s+d['’]\s*[eé]l[eé]ments|number\s+of\s+elements|size"),
    ("power", r"ensemble\s+des\s+parties|parties|power\s*set|powerset|(?:all\s+(?:the\s+)?)?subsets|(?:tous\s+les\s+)?sous[- ]ensembles"),
    ("union", r"(?:r[eé]union|union)"),
    ("inter", r"intersection"),
]


def handle_sets(q, res):
    for key, pat in _SET_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        rest = m.group(1).strip()
        if key in ("union", "inter"):
            parts = split_top(rest, (" et ", " and ", ","))
            if len(parts) < 2 or any(_set_atom(p) is None for p in parts):
                return False
            sets = [_set_atom(p) for p in parts]
            value = sp.Union(*sets) if key == "union" else sp.Intersection(*sets)
            shown = (r" \cup " if key == "union" else r" \cap ").join(_set_tex(s_) for s_ in sets)
            return _set_result(value, shown, rest, res)
        A = _try_set(rest)
        if A is None:
            return False
        res.interpretation(_set_tex(A), rest)
        if key == "card":
            if isinstance(A, sp.FiniteSet):
                res.add(T("Cardinal"), item(latex=rf"\left|{_set_tex(A)}\right| = {len(A)}", text=str(len(A))),
                        primary=True)
            else:
                res.add(T("Cardinal"), note(T("Ensemble infini.")), primary=True)
            return True
        if not isinstance(A, sp.FiniteSet) or len(A) > 6:
            raise ParseError(T("L'ensemble des parties n'est calculé que pour un ensemble fini d'au plus 6 éléments."))
        import itertools
        subsets = [sp.FiniteSet(*c) for r_ in range(len(A) + 1) for c in itertools.combinations(sorted(A, key=str), r_)]
        res.add(T("Ensemble des parties"), item(latex=r"\left\{" + ", ".join(
            _set_tex(s_) for s_ in subsets) + r"\right\}",
            text="{" + ", ".join(_set_text(s_) for s_ in subsets) + "}"), primary=True)
        res.add(T("Cardinal"), item(latex=rf"2^{{{len(A)}}} = {2 ** len(A)}", text=str(2 ** len(A))))
        return True
    rel = re.match(r"^(.+?)\s*(⊂|⊆|⊄|⊊|⊃|⊇|∈|∉|\bsubset\s+of\b|\binclus\s+dans\b|\bin\b|\bdans\b)\s*(.+)$", q, re.I)
    if rel and re.search(r"[{\[\]ℝℤℕℚ∅]", rel.group(3)):
        B = _try_set(rel.group(3))
        op = rel.group(2).lower()
        if B is None:
            return False
        if op in ("∈", "∉", "in", "dans"):
            try:
                x = parse_math(rel.group(1))
            except Exception:
                return False
            if x.free_symbols or _set_atom(rel.group(1)) is not None:
                return False
            truth = bool(B.contains(x) == sp.true)
            if op == "∉":
                truth = not truth
            symbol = r"\notin" if op == "∉" else r"\in"
            res.interpretation(f"{tex(x)} {symbol} {_set_tex(B)}", q)
        else:
            A = _try_set(rel.group(1))
            if A is None:
                return False
            if op in ("⊃", "⊇"):
                A, B = B, A
            truth = bool(A.is_subset(B))
            if op == "⊊":
                truth = truth and A != B
            if op == "⊄":
                truth = not truth
            symbol = r"\not\subset" if op == "⊄" else r"\subsetneq" if op == "⊊" else r"\subseteq"
            res.interpretation(f"{_set_tex(A)} {symbol} {_set_tex(B)}", q)
        res.add(T("Résultat"), note(T("Vrai") if truth else T("Faux")), primary=True)
        return True
    if not re.search(r"[{\[\]ℝℤℕℚ∅]", q) and not (re.search(r"[∪∩∖]", q) and "(" in q):
        return False
    try:
        parsed = parse_set_expression(q, with_latex=True)
    except Exception:
        return False
    if parsed is None:
        return False
    return _set_result(parsed[0], parsed[1], q, res)


def _try_set(text):
    try:
        return parse_set_expression(text) or _set_atom(text)
    except Exception:
        return None


def _set_result(value, shown, text, res):
    res.interpretation(shown, text)
    res.add(T("Résultat"), item(latex=_set_tex(value), text=_set_text(value)), primary=True)
    if isinstance(value, sp.FiniteSet):
        res.add(T("Cardinal"), item(latex=str(len(value)), text=str(len(value))))
    elif value != S.EmptySet and isinstance(value, (sp.Interval, sp.Union)) and value.is_subset(S.Reals):
        rel = _interval_relational(value, Symbol("x"))
        if rel:
            rel.pop("caption", None)
            res.add(T("Forme relationnelle"), rel)
    return True


# ================================================================== graphs: shortest paths (Dijkstra)

_EDGE = re.compile(r"([A-Za-z0-9]+)\s*(->|→|<->|↔|-|–|—)\s*([A-Za-z0-9]+)\s*(?::|=|\(|,)?\s*(\d+(?:\.\d+)?)\s*\)?")


def handle_shortest_path(q, res):
    t = q.strip().rstrip(" ?.")
    m = (re.match(r"^(?:le\s+)?(?:plus\s+court\s+chemin|chemin\s+le\s+plus\s+court|algorithme\s+de\s+dijkstra)\s+(?:de|entre|depuis)\s+([A-Za-z0-9]+)\s+(?:à|a|et|vers|jusqu'à)\s+"
                  r"([A-Za-z0-9]+)\s*(?:dans\s+le\s+graphe\s*)?(?:avec|:|,|sachant\s+que|o[uù])?\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:shortest\s+path|dijkstra(?:'s\s+algorithm)?)\s+(?:from|between)\s+([A-Za-z0-9]+)\s+(?:to|and)\s+([A-Za-z0-9]+)\s*"
                     r"(?:in\s+the\s+graph\s*)?(?:with|:|,|where|given)?\s*(.+)$", t, re.I))
    if not m:
        return False
    src, dst, body = m.group(1), m.group(2), m.group(3)
    edges = _EDGE.findall(body)
    if not edges or len(_EDGE.sub("", body).strip(" ,;et and")) > 0 and re.search(r"[A-Za-z0-9]", _EDGE.sub("", body).replace(" et ", " ").replace(" and ", " ")):
        raise ParseError(T("Donnez les arêtes et leurs poids, par ex. « A-B 1, B-C 2, A-C 4 » (A->B pour une arête orientée)."))
    adj, directed = {}, False
    for a, arrow, b, w in edges:
        w = sp.nsimplify(w)
        if w < 0:
            raise ParseError(T("L'algorithme de Dijkstra demande des poids positifs."))
        adj.setdefault(a, {})[b] = min(w, adj.get(a, {}).get(b, w))
        adj.setdefault(b, {})
        if arrow in ("->", "→"):
            directed = True
        else:
            adj[b][a] = min(w, adj[b].get(a, w))
    if src not in adj or dst not in adj:
        raise ParseError(T("Le départ et l'arrivée doivent être des sommets du graphe."))
    nodes = sorted(adj)
    if len(nodes) > 12:
        raise ParseError(T("Trop de sommets (12 au plus)."))
    dist, prev, done, rows = {v: oo for v in nodes}, {}, [], []
    dist[src] = S.Zero
    while len(done) < len(nodes):
        u = min((v for v in nodes if v not in done), key=lambda v: (dist[v], v))
        if dist[u] == oo:
            break
        done.append(u)
        for v, w in adj[u].items():
            if v not in done and dist[u] + w < dist[v]:
                dist[v], prev[v] = dist[u] + w, u
        rows.append((u, dict(dist), list(done)))
        if u == dst:
            break
    res.interpretation(T(r"\text{plus court chemin de } %(a)s \text{ à } %(b)s", a=src, b=dst), T("plus court chemin de %(a)s à %(b)s", a=src, b=dst))
    if dist[dst] == oo:
        res.add(T("Résultat"), note(T("%(b)s n'est pas accessible depuis %(a)s.", a=src, b=dst)), primary=True)
        return True
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()
    res.add(T("Plus court chemin"), [item(latex=r" \to ".join(path), text=" → ".join(path)),
                                    item(latex=rf"\text{{{T('longueur')}}} = " + " + ".join(tex(adj[a][b]) for a, b in zip(path, path[1:])) + f" = {tex(dist[dst])}",
                                         text=f"{T('longueur')} = " + " + ".join(txt(adj[a][b]) for a, b in zip(path, path[1:])) + f" = {txt(dist[dst])}")],
            primary=True)

    def cell(d, v, fixed):
        s_ = r"\infty" if d[v] == oo else tex(d[v])
        return rf"\mathbf{{{s_}}}" if v == fixed else s_
    head = r"\text{" + T("étape") + "} & " + " & ".join(nodes)
    body_ = r" \\ ".join(f"{k + 1}\\ ({u}) & " + " & ".join(cell(d, v, u) if v not in fx[:-1] else "" for v in nodes)
                         for k, (u, d, fx) in enumerate(rows))
    res.add(T("Algorithme de Dijkstra"), [note(T("À chaque étape, on fixe le sommet non encore traité le plus proche (en gras) et on met à jour "
                                                 "les distances de ses voisins.")),
                                          item(latex=r"\begin{array}{l|" + "c" * len(nodes) + "}" + head + r" \\ \hline " + body_ + r"\end{array}",
                                               text=pick(" ; ", "; ").join(f"{u}{colon()}" + ", ".join(f"{v}={'∞' if d[v] == oo else txt(d[v])}" for v in nodes) for u, d, _ in rows))])
    res.add(T("Graphe"), note((T("Graphe orienté") if directed else T("Graphe non orienté")) + colon() +
                              ", ".join(f"{a}{'→' if directed else '–'}{b} ({txt(w)})" for a in nodes for b, w in adj[a].items() if directed or a < b)))
    return True
