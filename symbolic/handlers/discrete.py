"""Discrete mathematics: graphs given by their edges (spanning trees, Euler paths, colouring, degrees, adjacency matrix,
graphical sequences), inclusion-exclusion, the pigeonhole principle, words with a constraint, RSA, Hamming distance, Gray codes."""

from __future__ import annotations

import itertools
import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError, parse_math
from .common import colon, item, note, tex, txt


# ================================================================== graphs given by their edges

_WEDGE = re.compile(r"([A-Za-z0-9]+)\s*(->|→|-|–|—)\s*([A-Za-z0-9]+)\s*(?::|=|\(|,)?\s*(\d+(?:\.\d+)?)\s*\)?(?=\s*(?:[,;]|\bet\b|\band\b|$))")
_EDGE0 = re.compile(r"([A-Za-z0-9]+)\s*(->|→|-|–|—)\s*([A-Za-z0-9]+)")
_GRAPH_LEAD = (r"(?:(?:dans|du|de|pour|sur|of|in|for)\s+)?(?:(?:le|the)\s+)?(?:(?:graphe|graph)\s+(?:pond[eé]r[eé]\s+|weighted\s+)?)?"
               r"(?:(?:avec|with|d'ar[eê]tes|of\s+edges|edges)\s+|:\s*)?")
_MAX_NODES = 12


def _parse_edges(body, weighted):
    """« A-B 1, B-C 2 » (weighted) or « A-B, B-C » -> (sorted nodes, [(a, b, w)], directed)."""
    body = body.strip().rstrip(" ?.")
    pat = _WEDGE if weighted else _EDGE0
    found = pat.findall(body)
    rest = pat.sub("", body)
    if not found or re.search(r"[A-Za-z0-9]", re.sub(r"\b(?:et|and)\b", "", rest)):
        raise ParseError(T("Donnez les arêtes et leurs poids, par ex. « A-B 1, B-C 2, A-C 4 » (A->B pour une arête orientée).") if weighted
                         else T("Donnez les arêtes du graphe, par ex. « A-B, B-C, C-A »."))
    edges, directed = [], False
    for e in found:
        a, arrow, b = e[0], e[1], e[2]
        w = sp.nsimplify(e[3]) if weighted else sp.Integer(1)
        directed |= arrow in ("->", "→")
        edges.append((a, b, w))
    nodes = sorted({a for a, _, _ in edges} | {b for _, b, _ in edges}, key=lambda s: (len(s), s))
    if len(nodes) > _MAX_NODES:
        raise ParseError(T("Trop de sommets (12 au plus)."))
    return nodes, edges, directed


def _graph_plot(nodes, edges, highlight=(), hl_label="", aria="", labels=None):
    """Vertices on a circle; the highlighted edges (a set of (a, b) pairs) drawn as a second curve."""
    n = len(nodes)
    pos = {v: (round(math.cos(2 * math.pi * k / n + math.pi / 2), 6), round(math.sin(2 * math.pi * k / n + math.pi / 2), 6))
           for k, v in enumerate(nodes)}
    hl = {frozenset(e) for e in highlight}

    def curve(es, label):
        xs, ys = [], []
        for a, b in es:
            xs += [pos[a][0], pos[b][0], None]
            ys += [pos[a][1], pos[b][1], None]
        return {"label": label, "t": list(range(len(xs))), "x": xs, "y": ys}
    base = [(a, b) for a, b, _ in edges if frozenset((a, b)) not in hl]
    curves = [curve(base, T("arêtes") if hl else "")]
    if hl:
        curves.append(curve([(a, b) for a, b, _ in edges if frozenset((a, b)) in hl], hl_label))
    return {"type": "curve", "xlabel": "", "ylabel": "", "tlabel": "", "xrange": [-1.35, 1.35], "yrange": [-1.35, 1.35],
            "curves": curves, "points": [{"x": pos[v][0], "y": pos[v][1], "label": (labels or {}).get(v, v)} for v in nodes],
            "aria": aria or T("Graphe")}


def _edges_text(edges, weighted=True):
    return ", ".join(f"{a}–{b}" + (f" ({txt(w)})" if weighted else "") for a, b, w in edges)


def _edges_tex(edges, weighted=True):
    return r",\; ".join(rf"\mathrm{{{a}}}\text{{–}}\mathrm{{{b}}}" + (rf"\,({tex(w)})" if weighted else "") for a, b, w in edges)


class _DSU:
    def __init__(self, nodes):
        self.p = {v: v for v in nodes}

    def find(self, v):
        while self.p[v] != v:
            self.p[v] = self.p[self.p[v]]
            v = self.p[v]
        return v

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        self.p[rb] = ra
        return True


def _mst(res, body, prim_start=None, method="kruskal"):
    nodes, edges, directed = _parse_edges(body, weighted=True)
    if directed:
        raise ParseError(T("Un arbre couvrant se cherche dans un graphe non orienté."))
    yes, no = r"\checkmark", r"\times"
    if method == "prim":
        start = prim_start if prim_start in nodes else nodes[0]
        inside, tree, rows = {start}, [], []
        while len(inside) < len(nodes):
            cand = [(w, a, b) for a, b, w in edges if (a in inside) != (b in inside)]
            if not cand:
                break
            w, a, b = min(cand, key=lambda c: (c[0], c[1], c[2]))
            new = b if a in inside else a
            inside.add(new)
            tree.append((a, b, w))
            rows.append((a, b, w, new))
        head = r"\text{" + T("étape") + r"} & \text{" + T("arête") + r"} & \text{" + T("poids") + r"} & \text{" + T("sommet ajouté") + "}"
        body_tex = r" \\ ".join(rf"{k + 1} & \mathrm{{{a}}}\text{{–}}\mathrm{{{b}}} & {tex(w)} & \mathrm{{{v}}}" for k, (a, b, w, v) in enumerate(rows))
        steps_item = item(latex=r"\begin{array}{c|c|c|c}" + head + r" \\ \hline " + body_tex + r"\end{array}",
                          text=pick(" ; ", "; ").join(f"{a}–{b} ({txt(w)}) → {v}" for a, b, w, v in rows))
        title, expl = T("Algorithme de Prim"), T("Partant de %(s)s, on ajoute à chaque étape l'arête la plus légère qui relie l'arbre à un "
                                                 "nouveau sommet.", s=start)
    else:
        dsu, tree, rows = _DSU(nodes), [], []
        for a, b, w in sorted(edges, key=lambda e: (e[2], e[0], e[1])):
            ok = dsu.union(a, b)
            rows.append((a, b, w, ok))
            if ok:
                tree.append((a, b, w))
        head = r"\text{" + T("arête") + r"} & \text{" + T("poids") + r"} & \text{" + T("retenue ?") + "}"
        body_tex = r" \\ ".join(rf"\mathrm{{{a}}}\text{{–}}\mathrm{{{b}}} & {tex(w)} & {yes if ok else no}" for a, b, w, ok in rows)
        steps_item = item(latex=r"\begin{array}{c|c|c}" + head + r" \\ \hline " + body_tex + r"\end{array}",
                          text=pick(" ; ", "; ").join(f"{a}–{b} ({txt(w)}) " + (T("oui") if ok else T("non (cycle)")) for a, b, w, ok in rows))
        title, expl = T("Algorithme de Kruskal"), T("On parcourt les arêtes par poids croissant et on garde chacune si elle ne ferme pas de cycle.")
    if len(tree) < len(nodes) - 1:
        res.interpretation(T(r"\text{arbre couvrant minimal}"), T("arbre couvrant minimal"))
        res.add(T("Résultat"), note(T("Le graphe n'est pas connexe : il n'a pas d'arbre couvrant (on obtient une forêt).")), primary=True)
        return True
    total = sum(w for _, _, w in tree)
    res.interpretation(T(r"\text{arbre couvrant minimal de } %(g)s", g=_edges_tex(edges)), T("arbre couvrant minimal de %(g)s", g=_edges_text(edges)))
    res.add(T("Arbre couvrant minimal"), [item(latex=_edges_tex(tree), text=_edges_text(tree)),
                                          item(latex=rf"\text{{{T('poids total')}}} = " + " + ".join(tex(w) for _, _, w in tree) + f" = {tex(total)}",
                                               text=f"{T('poids total')} = " + " + ".join(txt(w) for _, _, w in tree) + f" = {txt(total)}")],
            primary=True)
    res.add(title, [steps_item, note(expl)])
    res.add(T("Dessin"), _graph_plot(nodes, edges, [(a, b) for a, b, _ in tree], T("arbre couvrant minimal"),
                                     T("Arbre couvrant minimal en couleur")))
    res.add(T("Remarque"), note(T("Un arbre couvrant de n sommets a n − 1 arêtes : ici %(n)s sommets, %(k)s arêtes.", n=len(nodes), k=len(tree))))
    return True


def _degrees(nodes, edges, directed):
    deg = {v: 0 for v in nodes}
    for a, b, _ in edges:
        deg[a] += 1
        deg[b] += 1
    return deg


def _euler(res, body, cycle_asked):
    nodes, edges, directed = _parse_edges(body, weighted=False)
    if directed:
        raise ParseError(T("Les arêtes orientées ne sont pas prises en charge ici."))
    deg = _degrees(nodes, edges, False)
    odd = [v for v in nodes if deg[v] % 2]
    dsu = _DSU(nodes)
    for a, b, _ in edges:
        dsu.union(a, b)
    connected = len({dsu.find(v) for v in nodes}) == 1
    res.interpretation(T(r"\text{chemin eulérien dans } %(g)s", g=_edges_tex(edges, False)), T("chemin eulérien dans %(g)s", g=_edges_text(edges, False)))
    res.add(T("Degrés"), item(latex=r",\; ".join(rf"d(\mathrm{{{v}}}) = {deg[v]}" for v in nodes), text=", ".join(f"d({v}) = {deg[v]}" for v in nodes),
                              caption=T("sommets de degré impair : %(o)s", o=", ".join(odd) if odd else T("aucun"))))
    path = None
    if connected and len(odd) in (0, 2):
        adj = {v: [] for v in nodes}
        for k, (a, b, _) in enumerate(edges):
            adj[a].append((b, k))
            adj[b].append((a, k))
        for v in adj:
            adj[v].sort()
        used, stack, path = set(), [odd[0] if odd else nodes[0]], []
        while stack:
            v = stack[-1]
            while adj[v] and adj[v][0][1] in used:
                adj[v].pop(0)
            if adj[v]:
                w, k = adj[v].pop(0)
                used.add(k)
                stack.append(w)
            else:
                path.append(stack.pop())
        path.reverse()
    if not connected:
        verdict = T("Non : le graphe n'est pas connexe, il n'a ni chemin ni cycle eulérien.")
    elif not odd:
        verdict = T("Oui : tous les degrés sont pairs, il existe un cycle eulérien (et donc un chemin eulérien).")
    elif len(odd) == 2:
        verdict = (T("Non : %(a)s et %(b)s sont de degré impair, il n'y a pas de cycle eulérien ; il existe un chemin eulérien de %(a)s à %(b)s.",
                     a=odd[0], b=odd[1]) if cycle_asked
                   else T("Oui : exactement deux sommets sont de degré impair (%(a)s et %(b)s), un chemin eulérien va de l'un à l'autre.",
                          a=odd[0], b=odd[1]))
    else:
        verdict = T("Non : %(n)s sommets sont de degré impair (il en faut 0 ou 2).", n=len(odd))
    res.add(T("Résultat"), note(verdict), primary=True)
    if path:
        res.add(T("Cycle eulérien") if not odd else T("Chemin eulérien"), item(latex=r" \to ".join(rf"\mathrm{{{v}}}" for v in path), text=" → ".join(path),
                                                                                caption=T("algorithme de Hierholzer")))
    res.add(T("Théorème d'Euler"), note(T("Un graphe connexe a un cycle eulérien si et seulement si tous ses sommets sont de degré pair, "
                                          "et un chemin eulérien si et seulement s'il a 0 ou 2 sommets de degré impair.")))
    res.add(T("Dessin"), _graph_plot(nodes, edges, aria=T("Graphe")))
    return True


def _chromatic(res, body):
    nodes, edges, _ = _parse_edges(body, weighted=False)
    adj = {v: set() for v in nodes}
    for a, b, _ in edges:
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    best = None
    for k in range(1, len(nodes) + 1):
        order = sorted(nodes, key=lambda v: (-len(adj[v]), v))
        col = {}

        def place(i):
            if i == len(order):
                return True
            v = order[i]
            for c in range(1, k + 1):
                if all(col.get(u) != c for u in adj[v]):
                    col[v] = c
                    if place(i + 1):
                        return True
                    del col[v]
            return False
        if place(0):
            best = (k, dict(col))
            break
    k, col = best
    res.interpretation(T(r"\text{coloration de } %(g)s", g=_edges_tex(edges, False)), T("coloration de %(g)s", g=_edges_text(edges, False)))
    res.add(T("Nombre chromatique"), item(latex=rf"\chi(G) = {k}", text=f"χ(G) = {k}"), primary=True)
    res.add(T("Coloration"), item(latex=r",\; ".join(rf"\mathrm{{{v}}} \mapsto {col[v]}" for v in nodes),
                                  text=", ".join(f"{v} → {col[v]}" for v in nodes), caption=T("couleurs numérotées de 1 à %(k)s", k=k)))
    tri = next((c for c in itertools.combinations(nodes, 3) if c[1] in adj[c[0]] and c[2] in adj[c[0]] and c[2] in adj[c[1]]), None)
    if k == 3 and tri:
        res.add(T("Justification"), note(T("Le triangle %(t)s demande déjà 3 couleurs, et la coloration ci-dessus en utilise 3.", t="".join(tri))))
    elif k == 2:
        res.add(T("Justification"), note(T("Le graphe est biparti (aucun cycle impair) : 2 couleurs suffisent.")))
    res.add(T("Dessin"), _graph_plot(nodes, edges, labels={v: f"{v} ({col[v]})" for v in nodes}, aria=T("Graphe")))
    return True


def _degree_table(res, body, matrix):
    nodes, edges, directed = _parse_edges(body, weighted=False)
    idx = {v: i for i, v in enumerate(nodes)}
    A = sp.zeros(len(nodes))
    for a, b, _ in edges:
        A[idx[a], idx[b]] += 1
        if not directed:
            A[idx[b], idx[a]] += 1 if a != b else 0
    g_tex, g_txt = _edges_tex(edges, False), _edges_text(edges, False)
    if matrix:
        res.interpretation(T(r"\text{matrice d'adjacence de } %(g)s", g=g_tex), T("matrice d'adjacence de %(g)s", g=g_txt))
        res.add(T("Matrice d'adjacence"), item(latex=tex(A), text=txt(A), caption=T("lignes et colonnes dans l'ordre %(o)s", o=", ".join(nodes))),
                primary=True)
        A2 = A * A
        res.add(T("Carré de la matrice"), item(latex=rf"A^2 = {tex(A2)}", text=f"A^2 = {txt(A2)}",
                                               caption=T("(A²)ᵢⱼ = nombre de chemins de longueur 2 de i à j")))
    else:
        res.interpretation(T(r"\text{degrés des sommets de } %(g)s", g=g_tex), T("degrés des sommets de %(g)s", g=g_txt))
    if directed:
        out_d = {v: sum(1 for a, _, _ in edges if a == v) for v in nodes}
        in_d = {v: sum(1 for _, b, _ in edges if b == v) for v in nodes}
        res.add(T("Degrés"), item(latex=r",\; ".join(rf"d^+(\mathrm{{{v}}}) = {out_d[v]},\ d^-(\mathrm{{{v}}}) = {in_d[v]}" for v in nodes),
                                  text=", ".join(f"d+({v}) = {out_d[v]}, d-({v}) = {in_d[v]}" for v in nodes)), primary=not matrix)
        return True
    deg = _degrees(nodes, edges, False)
    res.add(T("Degrés"), [item(latex=r",\; ".join(rf"d(\mathrm{{{v}}}) = {deg[v]}" for v in nodes), text=", ".join(f"d({v}) = {deg[v]}" for v in nodes)),
                          item(latex=r"\sum d = " + " + ".join(str(deg[v]) for v in nodes) + rf" = {sum(deg.values())} = 2 \times {len(edges)}",
                               text=f"Σ d = {sum(deg.values())} = 2 × {len(edges)}", caption=T("lemme des poignées de main : la somme des degrés vaut deux fois le nombre d'arêtes"))],
            primary=not matrix)
    if not matrix:
        res.add(T("Suite des degrés"), item(latex=", ".join(str(d) for d in sorted(deg.values(), reverse=True)),
                                            text=", ".join(str(d) for d in sorted(deg.values(), reverse=True))))
        res.add(T("Dessin"), _graph_plot(nodes, edges, aria=T("Graphe")))
    return True


def _spanning_count(res, n=None, body=None):
    if n is not None:
        if not 1 <= n <= 1000:
            raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=1000))
        res.interpretation(T(r"\text{arbres couvrants de } K_{%(n)s}", n=n), T("arbres couvrants de K_%(n)s", n=n))
        v = sp.Integer(n) ** (n - 2) if n >= 2 else sp.Integer(1)
        res.add(T("Résultat"), item(latex=rf"{n}^{{{n - 2}}} = {tex(v)}" if n > 2 else tex(v), text=str(v)), primary=True)
        res.add(T("Formule de Cayley"), note(T("Le graphe complet K_n a n^(n−2) arbres couvrants.")))
        return True
    nodes, edges, directed = _parse_edges(body, weighted=False)
    idx = {v: i for i, v in enumerate(nodes)}
    L = sp.zeros(len(nodes))
    for a, b, _ in edges:
        if a == b:
            continue
        i, j = idx[a], idx[b]
        L[i, i] += 1
        L[j, j] += 1
        L[i, j] -= 1
        L[j, i] -= 1
    minor = L[1:, 1:]
    v = minor.det()
    res.interpretation(T(r"\text{arbres couvrants de } %(g)s", g=_edges_tex(edges, False)), T("arbres couvrants de %(g)s", g=_edges_text(edges, False)))
    res.add(T("Résultat"), item(latex=tex(v), text=str(v)), primary=True)
    res.add(T("Théorème de Kirchhoff"), [item(latex=rf"L = {tex(L)}", text=f"L = {txt(L)}", caption=T("matrice laplacienne D − A")),
                                         note(T("Le nombre d'arbres couvrants est un cofacteur quelconque de L, ici le déterminant de L privée de sa première ligne et de sa première colonne."))])
    return True


def _graphical(res, seq):
    seq = sorted(seq, reverse=True)
    res.interpretation(T(r"%(s)s\ \text{graphique ?}", s=", ".join(map(str, seq))), T("%(s)s graphique ?", s=", ".join(map(str, seq))))
    rows, cur, ok = [list(seq)], list(seq), True
    if sum(seq) % 2:
        res.add(T("Résultat"), note(T("Non : la somme des degrés (%(s)s) est impaire, alors qu'elle vaut deux fois le nombre d'arêtes.", s=sum(seq))),
                primary=True)
        return True
    while cur and cur[0] > 0:
        d, rest = cur[0], cur[1:]
        if d > len(rest):
            ok = False
            break
        rest = [x - 1 for x in rest[:d]] + rest[d:]
        if min(rest, default=0) < 0:
            ok = False
            rows.append(rest)
            break
        cur = sorted(rest, reverse=True)
        rows.append(cur)
    res.add(T("Résultat"), note(T("Oui : la suite est graphique (réalisable par un graphe simple).") if ok
                                else T("Non : la suite n'est pas graphique.")), primary=True)
    res.add(T("Algorithme de Havel-Hakimi"), [item(latex=r" \;\to\; ".join("(" + ", ".join(map(str, r)) + ")" for r in rows),
                                                   text=" → ".join("(" + ", ".join(map(str, r)) + ")" for r in rows)),
                                              note(T("On retire le plus grand degré d et on retranche 1 aux d degrés suivants ; la suite est graphique si l'on "
                                                     "arrive à une suite nulle sans valeur négative."))])
    return True


def handle_graphs(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # minimum spanning tree
    m = (re.match(r"^(?:l'|un\s+|le\s+)?(?:arbre\s+couvrant\s+(?:de\s+poids\s+)?minim(?:al|um)|algorithme\s+de\s+(kruskal|prim))\s*"
                  r"(?:(?:depuis|à\s+partir\s+de|en\s+partant\s+de)\s+([A-Za-z0-9]+)\s*)?" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:the\s+|a\s+)?(?:minimum\s+(?:weight\s+)?spanning\s+tree|mst|(kruskal|prim)'?s?\s+algorithm)\s*"
                     r"(?:(?:from|starting\s+(?:at|from))\s+([A-Za-z0-9]+)\s*)?" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m and _WEDGE.search(m.group(3)):
        method = "prim" if (m.group(1) or "").lower() == "prim" else "kruskal"
        return _mst(res, m.group(3), m.group(2), method)
    # number of spanning trees
    m = (re.match(r"^(?:le\s+)?nombre\s+d'arbres\s+couvrants\s+(?:du\s+graphe\s+complet\s+(?:[aà]\s+)?(\d+)(?:\s+sommets)?|de\s+k\s*_?\s*(\d+))$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+spanning\s+trees\s+(?:of|in)\s+(?:the\s+complete\s+graph\s+(?:on\s+|with\s+)?(\d+)(?:\s+vertices)?|k\s*_?\s*(\d+))$", low))
    if m:
        return _spanning_count(res, n=int(m.group(1) or m.group(2)))
    m = (re.match(r"^(?:le\s+)?nombre\s+d'arbres\s+couvrants\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?number\s+of\s+spanning\s+trees\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m and _EDGE0.search(m.group(1)):
        return _spanning_count(res, body=m.group(1))
    # graphical sequence
    m = (re.match(r"^(?:la\s+suite\s+(?:de\s+degr[eé]s\s+)?)?((?:\d+\s*,\s*)+\d+)\s+(?:est-elle|est)\s+(?:une\s+suite\s+)?graphique$", low)
         or re.match(r"^(?:la\s+suite\s+)?((?:\d+\s*,\s*)+\d+)\s+est-elle\s+la\s+suite\s+des\s+degr[eé]s\s+d'un\s+graphe$", low)
         or re.match(r"^is\s+(?:the\s+sequence\s+)?((?:\d+\s*,\s*)+\d+)\s+(?:a\s+)?graphic(?:al)?(?:\s+sequence)?$", low)
         or re.match(r"^(?:havel[- ]hakimi|algorithme\s+de\s+havel[- ]hakimi)\s+(?:de\s+|for\s+|on\s+)?((?:\d+\s*,\s*)+\d+)$", low))
    if m:
        seq = [int(x) for x in re.findall(r"\d+", m.group(1))]
        if len(seq) > 30:
            raise ParseError(T("Suite trop longue (30 termes au plus)."))
        return _graphical(res, seq)
    # Euler path / cycle
    m = (re.match(r"^(?:un\s+|le\s+)?(chemin|cycle|circuit|parcours)\s+eul[eé]rien\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:le\s+graphe\s+)?(.+?)\s+(?:a-t-il|admet-il|poss[eè]de-t-il)\s+un\s+(chemin|cycle|circuit)\s+eul[eé]rien$", t, re.I)
         or re.match(r"^(?:an?\s+|the\s+)?euler(?:ian)?\s+(path|circuit|cycle|trail|tour)\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m:
        kind, body = (m.group(1), m.group(2)) if not re.match(r"^(?:le\s+graphe\s+)?.+\s+(?:a-t-il|admet-il|poss)", t, re.I) else (m.group(2), m.group(1))
        if _EDGE0.search(body):
            return _euler(res, body, re.match(r"cycle|circuit|tour", kind, re.I) is not None)
    # chromatic number / colouring
    m = (re.match(r"^(?:la\s+|une\s+|le\s+)?(?:coloration|coloriage|nombre\s+chromatique)\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:chromatic\s+number|(?:graph\s+)?colou?ring)\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m and _EDGE0.search(m.group(1)):
        return _chromatic(res, m.group(1))
    # degrees
    m = (re.match(r"^(?:les\s+)?degr[eé]s\s+(?:des\s+sommets\s+)?" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:degrees?\s+(?:sequence\s+)?(?:of\s+(?:the\s+|each\s+)?vert(?:ices|ex)\s+)?|vertex\s+degrees\s+)" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m and _EDGE0.search(m.group(1)) and not re.search(r"\d+\s*$", m.group(1).strip()):
        return _degree_table(res, m.group(1), matrix=False)
    m = (re.match(r"^(?:la\s+)?matrice\s+d'adjacence\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?adjacency\s+matrix\s+" + _GRAPH_LEAD + r"(.+)$", t, re.I))
    if m and _EDGE0.search(m.group(1)):
        return _degree_table(res, m.group(1), matrix=True)
    return False


# ================================================================== counting principles

def _set_terms(text):
    """« |A| = 20, |A ∩ B| = 5 » -> {frozenset('A'): 20, frozenset('AB'): 5}; « |A ∪ B| » under the key 'union'."""
    out, union = {}, None
    for m in re.finditer(r"\|\s*([A-Z](?:\s*(?:∩|∪|\bn\b|\bu\b|\binter\b|\bunion\b|\bet\b|\bou\b|\band\b|\bor\b|&)?\s*[A-Z])*)\s*\|\s*=\s*(\d+)", text):
        letters = re.findall(r"[A-Z]", m.group(1))
        if re.search(r"∪|\bu\b|union|\bou\b|\bor\b", m.group(1)):
            union = (frozenset(letters), int(m.group(2)))
        else:
            out[frozenset(letters)] = int(m.group(2))
    return out, union


def handle_counting_principles(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # inclusion-exclusion
    if re.match(r"^(?:le\s+)?(?:principe\s+d'|formule\s+d')?inclusion[- ]exclusion|^(?:the\s+)?(?:principle\s+of\s+)?inclusion[- ]exclusion", low) \
            or (re.search(r"\|\s*[A-Z]\s*(?:∪|∩)", t) and re.search(r"\|\s*[A-Z]\s*\|\s*=", t)):
        terms, union = _set_terms(t)
        singles = sorted(next(iter(k)) for k in terms if len(k) == 1)
        if len(singles) < 2:
            raise ParseError(T("Donnez les cardinaux, par ex. « |A| = 20, |B| = 15, |A ∩ B| = 5 »."))
        letters = singles
        missing = [frozenset(c) for r in range(2, len(letters) + 1) for c in itertools.combinations(letters, r) if frozenset(c) not in terms]
        lt, tt, total = [], [], 0
        if missing and union and len(missing) == 1 and len(letters) == 2:
            inter = sum(terms[frozenset(x)] for x in letters) - union[1]
            a, b = letters
            res.interpretation(rf"|{a} \cap {b}|", f"|{a} ∩ {b}|")
            res.add(T("Résultat"), item(latex=rf"|{a} \cap {b}| = |{a}| + |{b}| - |{a} \cup {b}| = {terms[frozenset(a)]} + {terms[frozenset(b)]} - {union[1]} = {inter}",
                                        text=f"|{a} ∩ {b}| = {terms[frozenset(a)]} + {terms[frozenset(b)]} − {union[1]} = {inter}"), primary=True)
            return True
        if missing:
            raise ParseError(T("Il manque le cardinal de %(s)s.", s=" ∩ ".join(sorted(missing[0]))))
        for r in range(1, len(letters) + 1):
            for c in itertools.combinations(letters, r):
                v = terms[frozenset(c)]
                sign = 1 if r % 2 else -1
                total += sign * v
                name_t = r" \cap ".join(c)
                lt.append(("+" if sign > 0 else "-") + rf" |{name_t}|")
                tt.append(("+" if sign > 0 else "−") + f" |{' ∩ '.join(c)}|")
        nums = " ".join(("+ " if (len(k) % 2) else "- ") + str(terms[k]) for r in range(1, len(letters) + 1)
                        for k in [frozenset(c) for c in itertools.combinations(letters, r)]).lstrip("+ ")
        nums_txt = nums.replace("- ", "− ")
        U_t, U_x = r" \cup ".join(letters), " ∪ ".join(letters)
        res.interpretation(rf"|{U_t}|", f"|{U_x}|")
        res.add(T("Résultat"), item(latex=rf"|{U_t}| = {total}", text=f"|{U_x}| = {total}"), primary=True)
        res.add(T("Formule d'inclusion-exclusion"), [item(latex=rf"|{U_t}| = " + " ".join(lt).lstrip("+ "), text=f"|{U_x}| = " + " ".join(tt).lstrip("+ ")),
                                                     item(latex=rf"= {nums} = {total}", text=f"= {nums_txt} = {total}")])
        return True
    # pigeonhole principle
    m = (re.match(r"^(?:le\s+)?principe\s+des\s+tiroirs\s*(?:de\s+dirichlet\s*)?[:,]?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?pigeonhole\s+(?:principle\s*)?[:,]?\s*(.+)$", low))
    if m:
        body = m.group(1)
        nums = [int(x) for x in re.findall(r"\d+", body)]
        boxes = None
        if re.search(r"\bmois\b|\bmonths?\b", body):
            boxes, what = 12, T("mois")
        elif re.search(r"jours?\s+de\s+la\s+semaine|days?\s+of\s+the\s+week", body):
            boxes, what = 7, T("jours de la semaine")
        elif re.search(r"anniversaires?|birthdays?", body):
            boxes, what = 366, T("dates d'anniversaire")
        if boxes is None and len(nums) >= 2:
            boxes, what = nums[1], T("tiroirs")
        if not nums or boxes is None:
            raise ParseError(T("Donnez le nombre d'objets et de tiroirs, par ex. « principe des tiroirs 13 objets 12 tiroirs »."))
        n = nums[0]
        k = -(-n // boxes)
        res.interpretation(T(r"\text{principe des tiroirs : %(n)s objets, %(b)s %(w)s}", n=n, b=boxes, w=what),
                           T("principe des tiroirs : %(n)s objets, %(b)s %(w)s", n=n, b=boxes, w=what))
        res.add(T("Résultat"), [item(latex=rf"\left\lceil \frac{{{n}}}{{{boxes}}} \right\rceil = {k}", text=f"⌈{n}/{boxes}⌉ = {k}"),
                                note(T("Au moins un tiroir contient %(k)s objets ou plus.", k=k) if k > 1
                                     else T("Avec %(n)s objets pour %(b)s tiroirs, il n'y a aucune garantie : chaque objet peut avoir son tiroir.", n=n, b=boxes))],
                primary=True)
        if re.search(r"personnes|people|persons", body) and boxes == 12 and k > 1:
            res.add(T("Conclusion"), note(T("Parmi %(n)s personnes, au moins %(k)s sont nées le même mois.", n=n, k=k)))
        res.add(T("Principe"), note(T("Si n objets sont rangés dans k tiroirs, l'un des tiroirs en contient au moins ⌈n/k⌉.")))
        return True
    # words with at least one vowel
    m = (re.match(r"^(?:le\s+)?nombre\s+de\s+mots\s+de\s+(\d+)\s+lettres\s+(?:contenant|avec|ayant|comportant)\s+au\s+moins\s+une\s+(voyelle|consonne)$", low)
         or re.match(r"^(?:the\s+)?number\s+of\s+(\d+)[- ]letter\s+words\s+(?:with|containing|having)\s+at\s+least\s+one\s+(vowel|consonant)$", low)
         or re.match(r"^how\s+many\s+(\d+)[- ]letter\s+words\s+(?:have|contain)\s+at\s+least\s+one\s+(vowel|consonant)$", low))
    if m:
        n = int(m.group(1))
        if not 1 <= n <= 50:
            raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=50))
        vowels = pick(6, 5)
        other = 26 - vowels if m.group(2).startswith(("voy", "vow")) else vowels
        total, without = sp.Integer(26) ** n, sp.Integer(other) ** n
        res.interpretation(T(r"\text{mots de %(n)s lettres avec au moins une %(w)s}", n=n, w=T("voyelle") if m.group(2).startswith(("voy", "vow")) else T("consonne")),
                           T("mots de %(n)s lettres avec au moins une %(w)s", n=n, w=T("voyelle") if m.group(2).startswith(("voy", "vow")) else T("consonne")))
        res.add(T("Résultat"), item(latex=rf"26^{{{n}}} - {other}^{{{n}}} = {tex(total)} - {tex(without)} = {tex(total - without)}",
                                    text=f"26^{n} − {other}^{n} = {total - without}"), primary=True)
        res.add(T("Méthode"), note(T("On passe par le complémentaire : tous les mots, moins ceux qui n'en contiennent aucune.")))
        res.add(T("Convention"), note(pick("Voyelles : a, e, i, o, u, y (6) ; un mot est ici une suite quelconque de lettres.",
                                           "Vowels: a, e, i, o, u (5); a word here is any string of letters.")))
        return True
    return False


# ================================================================== coding: RSA, Hamming distance, Gray code

def handle_coding(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    if re.match(r"^(?:le\s+)?(?:chiffrement|cryptage|cl[eé]s?|syst[eè]me|exemple)?\s*(?:de\s+)?rsa\b|^(?:the\s+)?rsa\b|^(?:chiffrer|encrypt)\b.*\brsa\b", low):
        def val(name):
            m = re.search(r"\b" + name + r"\s*=\s*(\d+)", t)
            return int(m.group(1)) if m else None
        p, qq, e = val("p"), val("q"), val("e")
        msg = val("m") or val("M")
        mm = re.search(r"(?:message|msg)\s*(?:=\s*)?(\d+)", low)
        if mm:
            msg = int(mm.group(1))
        if not (p and qq and e):
            raise ParseError(T("Donnez p, q et e, par ex. « RSA p = 61, q = 53, e = 17, m = 65 »."))
        if not (sp.isprime(p) and sp.isprime(qq)) or p == qq:
            raise ParseError(T("p et q doivent être deux nombres premiers distincts."))
        if p * qq > 10**40:
            raise ParseError(T("Nombres trop grands."))
        n, phi = p * qq, (p - 1) * (qq - 1)
        if math.gcd(e, phi) != 1:
            raise ParseError(T("e doit être premier avec φ(n) = %(f)s.", f=phi))
        d = pow(e, -1, phi)
        res.interpretation(T(r"\text{RSA : } p = %(p)s,\ q = %(q)s,\ e = %(e)s", p=p, q=qq, e=e) + (rf",\ m = {msg}" if msg is not None else ""),
                           T("RSA : p = %(p)s, q = %(q)s, e = %(e)s", p=p, q=qq, e=e) + (f", m = {msg}" if msg is not None else ""))
        keys = [item(latex=rf"n = p q = {p} \times {qq} = {n}", text=f"n = {n}"),
                item(latex=rf"\varphi(n) = (p - 1)(q - 1) = {p - 1} \times {qq - 1} = {phi}", text=f"φ(n) = {phi}"),
                item(latex=rf"d \equiv e^{{-1}} \pmod{{\varphi(n)}} :\ {e} \times {d} = {e * d} = {(e * d) // phi} \times {phi} + 1", text=f"d = {d}",
                     caption=T("inverse de e modulo φ(n), par l'algorithme d'Euclide étendu"))]
        if msg is not None:
            if not 0 <= msg < n:
                raise ParseError(T("Le message doit être un entier entre 0 et n − 1 = %(n)s.", n=n - 1))
            c = pow(msg, e, n)
            res.add(T("Message chiffré"), item(latex=rf"c = m^e \bmod n = {msg}^{{{e}}} \bmod {n} = {c}", text=f"c = {msg}^{e} mod {n} = {c}"), primary=True)
            res.add(T("Clés"), keys + [item(latex=rf"\text{{{T('clé publique')}}}\ (n, e) = ({n}, {e}),\quad \text{{{T('clé privée')}}}\ d = {d}",
                                            text=f"{T('clé publique')} (n, e) = ({n}, {e}), {T('clé privée')} d = {d}")])
            res.add(T("Déchiffrement"), item(latex=rf"c^d \bmod n = {c}^{{{d}}} \bmod {n} = {pow(c, d, n)}", text=f"{c}^{d} mod {n} = {pow(c, d, n)}",
                                             caption=T("on retrouve le message")))
        else:
            res.add(T("Clés"), keys + [item(latex=rf"\text{{{T('clé publique')}}}\ (n, e) = ({n}, {e}),\quad \text{{{T('clé privée')}}}\ d = {d}",
                                            text=f"{T('clé publique')} (n, e) = ({n}, {e}), {T('clé privée')} d = {d}")], primary=True)
        res.add(T("Principe"), note(T("Chiffrer : c = m^e mod n ; déchiffrer : m = c^d mod n, car e d ≡ 1 (mod φ(n)). La sécurité repose sur la "
                                      "difficulté de factoriser n.")))
        return True
    m = (re.match(r"^(?:la\s+)?distance\s+de\s+hamming\s+(?:entre\s+)?(\S+)\s+(?:et|,)\s+(\S+)$", low)
         or re.match(r"^(?:the\s+)?hamming\s+distance\s+(?:between\s+|of\s+)?(\S+)\s+(?:and|,)\s+(\S+)$", low))
    if m:
        a, b = m.group(1).strip("\"'«» ,"), m.group(2).strip("\"'«» ,")
        if len(a) != len(b):
            raise ParseError(T("Les deux mots doivent avoir la même longueur."))
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        res.interpretation(T(r"d_H(\text{%(a)s}, \text{%(b)s})", a=a, b=b), f"d_H({a}, {b})")
        res.add(T("Résultat"), item(latex=rf"d_H = {len(diff)}", text=str(len(diff))), primary=True)
        marks = "".join("^" if i in diff else " " for i in range(len(a)))
        res.add(T("Positions qui diffèrent"), [item(latex=r"\begin{array}{l}\texttt{" + a + r"} \\ \texttt{" + b + r"} \\ \texttt{"
                                                     + "".join(r"\textasciicircum{}" if i in diff else r"\ " for i in range(len(a))) + r"}\end{array}",
                                                     text=f"{a}\n{b}\n{marks}"),
                                                note(T("positions %(p)s (en partant de 1)", p=", ".join(str(i + 1) for i in diff)) if diff else T("aucune"))])
        if set(a + b) <= {"0", "1"}:
            x = int(a, 2) ^ int(b, 2)
            res.add(T("Avec le ou exclusif"), item(latex=rf"\texttt{{{a}}} \oplus \texttt{{{b}}} = \texttt{{{x:0{len(a)}b}}}",
                                                   text=f"{a} ⊕ {b} = {x:0{len(a)}b}", caption=T("le nombre de 1 donne la distance")))
        return True
    m = (re.match(r"^(?:le\s+)?code\s+(?:de\s+)?gray\s+(?:sur|à|a|de)\s+(\d+)\s+bits?$", low)
         or re.match(r"^(?:the\s+)?(\d+)[- ]bits?\s+gray\s+code$", low)
         or re.match(r"^(?:the\s+)?gray\s+code\s+(?:on|with|of|for)\s+(\d+)\s+bits?$", low))
    if m:
        n = int(m.group(1))
        if not 1 <= n <= 6:
            raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=6))
        codes = [k ^ (k >> 1) for k in range(2 ** n)]
        res.interpretation(T(r"\text{code de Gray sur %(n)s bits}", n=n), T("code de Gray sur %(n)s bits", n=n))
        res.add(T("Code de Gray"), item(latex=r",\ ".join(rf"\texttt{{{c:0{n}b}}}" for c in codes), text=", ".join(f"{c:0{n}b}" for c in codes)),
                primary=True)
        res.add(T("Table"), item(latex=r"\begin{array}{c|c|c}k & \text{" + T("binaire") + r"} & \text{Gray} \\ \hline "
                                 + r" \\ ".join(rf"{k} & \texttt{{{k:0{n}b}}} & \texttt{{{c:0{n}b}}}" for k, c in enumerate(codes)) + r"\end{array}",
                                 text="\n".join(f"{k}{colon()}{k:0{n}b} → {c:0{n}b}" for k, c in enumerate(codes))))
        res.add(T("Propriété"), note(T("Deux codes consécutifs (y compris le dernier et le premier) ne diffèrent que d'un bit ; g = k ⊕ (k >> 1).")))
        return True
    return False


# ================================================================== algorithms and computer arithmetic (round 16)

def _int_list(text):
    vals = [v for v in re.split(r"\s*[,;]\s*|\s+", text.strip().strip("[](){}")) if v]
    try:
        out = [float(v) for v in vals]
    except ValueError:
        raise ParseError(T("Une liste de nombres est attendue, par ex. « 5, 1, 4, 2, 8 »."))
    if not 2 <= len(out) <= 16:
        raise ParseError(T("Donnez de 2 à 16 nombres."))
    return out


def _fmt_list(xs, hl=()):
    return ", ".join((rf"\mathbf{{{v:g}}}" if i in hl else f"{v:g}") for i, v in enumerate(xs))


def _sort_steps(kind, xs):
    """Snapshots (list, highlighted indices, caption) of bubble, selection or insertion sort; and the comparison/swap counts."""
    a = list(xs)
    steps, comps, swaps = [], 0, 0
    n = len(a)
    if kind == "bubble":
        for p in range(n - 1):
            changed = False
            for i in range(n - 1 - p):
                comps += 1
                if a[i] > a[i + 1]:
                    a[i], a[i + 1] = a[i + 1], a[i]
                    swaps += 1
                    changed = True
            steps.append((list(a), {n - 1 - p}, T("passe %(k)s : le plus grand restant remonte en position %(p)s", k=p + 1, p=n - p)))
            if not changed:
                steps[-1] = (list(a), set(), T("passe %(k)s : aucun échange, la liste est triée", k=p + 1))
                break
    elif kind == "selection":
        for p in range(n - 1):
            j = min(range(p, n), key=lambda i: (a[i], i))
            comps += n - 1 - p
            if j != p:
                a[p], a[j] = a[j], a[p]
                swaps += 1
            steps.append((list(a), {p}, T("étape %(k)s : minimum %(v)s placé en position %(p)s", k=p + 1, v=f"{a[p]:g}", p=p + 1)))
    else:
        for p in range(1, n):
            key, i = a[p], p - 1
            while i >= 0:
                comps += 1
                if a[i] > key:
                    a[i + 1] = a[i]
                    swaps += 1
                    i -= 1
                else:
                    break
            a[i + 1] = key
            steps.append((list(a), {i + 1}, T("étape %(k)s : %(v)s inséré en position %(p)s", k=p, v=f"{key:g}", p=i + 2)))
    return steps, comps, swaps


def _merge_sort_steps(xs):
    merges = []

    def rec(a):
        if len(a) <= 1:
            return a
        mid = len(a) // 2
        l_, r_ = rec(a[:mid]), rec(a[mid:])
        out, i, j = [], 0, 0
        while i < len(l_) and j < len(r_):
            if l_[i] <= r_[j]:
                out.append(l_[i]); i += 1
            else:
                out.append(r_[j]); j += 1
        out += l_[i:] + r_[j:]
        merges.append((l_, r_, out))
        return out

    return rec(list(xs)), merges


def _sorting(res, kind, xs):
    names = {"bubble": T("tri à bulles"), "selection": T("tri par sélection"), "insertion": T("tri par insertion"), "merge": T("tri fusion")}
    res.interpretation(rf"\text{{{names[kind]}}} : {_fmt_list(xs)}" if _fr() else rf"\text{{{names[kind]}}}: {_fmt_list(xs)}",
                       f"{names[kind]}{colon()}{', '.join(f'{v:g}' for v in xs)}")
    if kind == "merge":
        out, merges = _merge_sort_steps(xs)
        res.add(T("Liste triée"), item(latex=_fmt_list(out), text=", ".join(f"{v:g}" for v in out)), primary=True)
        res.add(T("Fusions"), [item(latex=rf"({_fmt_list(l_)}) + ({_fmt_list(r_)}) \to ({_fmt_list(o)})", text=f"({', '.join(f'{v:g}' for v in l_)}) + ({', '.join(f'{v:g}' for v in r_)}) → ({', '.join(f'{v:g}' for v in o)})")
                               for l_, r_, o in merges])
        res.add(T("Complexité"), note(T("On coupe la liste en deux, on trie chaque moitié, puis on fusionne : O(n log n) comparaisons dans tous les cas.")))
        return True
    steps, comps, swaps = _sort_steps(kind, xs)
    res.add(T("Liste triée"), item(latex=_fmt_list(steps[-1][0] if steps else xs), text=", ".join(f"{v:g}" for v in (steps[-1][0] if steps else xs))), primary=True)
    res.add(T("Étapes"), [item(latex=_fmt_list(a, hl), text=", ".join(f"{v:g}" for v in a), caption=cap) for a, hl, cap in steps])
    moves = T("décalages") if kind == "insertion" else T("échanges")
    res.add(T("Compte"), item(latex=rf"\text{{{T('comparaisons')}}} = {comps},\quad \text{{{moves}}} = {swaps}", text=f"{T('comparaisons')} = {comps}, {moves} = {swaps}"))
    res.add(T("Complexité"), note({"bubble": T("Tri à bulles : on compare les voisins et on les échange s'ils sont mal rangés ; O(n²) comparaisons au pire, O(n) si la liste est déjà triée (arrêt anticipé)."),
                                   "selection": T("Tri par sélection : on place à chaque étape le minimum de la partie non triée ; toujours n(n − 1)/2 comparaisons, O(n²)."),
                                   "insertion": T("Tri par insertion : on insère chaque élément à sa place dans la partie déjà triée ; O(n²) au pire, O(n) si la liste est presque triée.")}[kind]))
    return True


def _fr():
    from .common import _lang_is_fr
    return _lang_is_fr()


def _binary_search(res, target, xs):
    srt = sorted(xs)
    notes = []
    if srt != list(xs):
        notes.append(note(T("La liste n'était pas triée : on la trie d'abord.")))
    lo, hi, rows, found = 0, len(srt) - 1, [], None
    while lo <= hi:
        mid = (lo + hi) // 2
        v = srt[mid]
        if v == target:
            rows.append((lo, hi, mid, v, T("trouvé")))
            found = mid
            break
        if v < target:
            rows.append((lo, hi, mid, v, T("%(v)s < %(t)s : on garde la moitié droite", v=f"{v:g}", t=f"{target:g}")))
            lo = mid + 1
        else:
            rows.append((lo, hi, mid, v, T("%(v)s > %(t)s : on garde la moitié gauche", v=f"{v:g}", t=f"{target:g}")))
            hi = mid - 1
    res.interpretation(T(r"\text{recherche de } %(t)s \text{ dans } %(l)s", t=f"{target:g}", l=_fmt_list(srt)),
                       T("recherche de %(t)s dans %(l)s", t=f"{target:g}", l=", ".join(f"{v:g}" for v in srt)))
    if found is not None:
        res.add(T("Résultat"), item(latex=T(r"\text{trouvé à l'indice } %(i)s\ \text{(position %(p)s)}", i=found, p=found + 1),
                                    text=T("trouvé à l'indice %(i)s (position %(p)s)", i=found, p=found + 1),
                                    caption=T("%(k)s comparaisons", k=len(rows))), primary=True)
    else:
        res.add(T("Résultat"), item(latex=T(r"\text{absent de la liste}"), text=T("absent de la liste"), caption=T("%(k)s comparaisons", k=len(rows))), primary=True)
    res.add(T("Étapes"), [item(latex=rf"[{a}, {b}],\ m = {m},\ t_{{{m}}} = {v:g}", text=f"[{a}, {b}], m = {m}, t[{m}] = {v:g}", caption=c) for a, b, m, v, c in rows] + notes)
    res.add(T("Principe"), note(T("Indices à partir de 0 ; m = ⌊(début + fin)/2⌋. Chaque comparaison divise l'intervalle par deux : au plus ⌊log₂ n⌋ + 1 = %(k)s comparaisons pour n = %(n)s.",
                                  k=int(math.floor(math.log2(len(srt)))) + 1, n=len(srt))))
    return True


def _master(res, a, b, f_text):
    n = sp.Symbol("n", positive=True)
    f = parse_math(f_text.replace("lg(", "log("))
    if f.free_symbols - {sp.Symbol("n")}:
        raise ParseError(T("f(n) ne doit dépendre que de n."))
    f = f.subs(sp.Symbol("n"), n)
    if a < 1 or b < 2:
        raise ParseError(T("Le théorème maître demande a ≥ 1 et b ≥ 2."))
    c = sp.nsimplify(sp.log(a) / sp.log(b))
    c = sp.simplify(c)
    crit = n ** c
    cf = sp.limit(sp.log(f) / sp.log(n), n, sp.oo)
    a_tex, a_txt = ("", "") if a == 1 else (rf"{a}\, ", f"{a} ")
    res.interpretation(rf"T(n) = {a_tex}T(n/{b}) + {tex(f)}", f"T(n) = {a_txt}T(n/{b}) + {txt(f)}")
    c_tex = tex(c) if c.is_Rational else rf"\log_{{{b}}} {a} \approx {float(c):.4g}"
    c_txt = txt(c) if c.is_Rational else f"log_{b}({a}) ≈ {float(c):.4g}"
    items = [item(latex=rf"a = {a},\ b = {b},\ f(n) = {tex(f)}", text=f"a = {a}, b = {b}, f(n) = {txt(f)}"),
             item(latex=rf"n^{{\log_{{{b}}} {a}}} = n^{{{c_tex}}}", text=f"n^(log_{b} {a}) = n^({c_txt})")]
    if c == 0:
        nc = ("", "")
    elif c == 1:
        nc = ("n", "n")
    elif c.is_Integer:
        nc = (rf"n^{{{c}}}", f"n^{c}")
    elif c.is_Rational:
        nc = (rf"n^{{{tex(c)}}}", f"n^({txt(c)})")
    else:
        nc = (rf"n^{{\log_{{{b}}} {a}}}", f"n^(log_{b} {a})")

    def times(left, right):
        return (left[0] + (r"\, " if left[0] and right[0] else "") + right[0] or "1", left[1] + (" " if left[1] and right[1] else "") + right[1] or "1")

    if cf < c:
        case, result = 1, times(nc, ("", ""))
        why = T("f(n) = O(n^(c − ε)) : f croît polynomialement moins vite que n^c")
    elif cf == c:
        k = sp.limit(sp.log(sp.simplify(f / crit)) / sp.log(sp.log(n)), n, sp.oo)
        if not (k.is_number and k.is_finite):
            raise ParseError(T("Forme de f(n) non prise en charge."))
        k = sp.nsimplify(k)
        if k >= 0:
            case = 2
            lg = (r"\log n", "log n") if k + 1 == 1 else (rf"\log^{{{tex(k + 1)}}} n", f"log^{txt(k + 1)} n")
            result = times(nc, lg)
            why = T("f(n) = Θ(n^c logᵏ n) avec k = %(k)s ≥ 0", k=txt(k))
        elif k == -1:
            case = "2b"
            result = times(nc, (r"\log \log n", "log log n"))
            why = T("f(n) = Θ(n^c / log n) : cas étendu (k = −1)")
        else:
            case = "2c"
            result = times(nc, ("", ""))
            why = T("f(n) = Θ(n^c logᵏ n) avec k < −1 : cas étendu")
    else:
        reg = sp.limit(a * f.subs(n, n / b) / f, n, sp.oo)
        if not (reg.is_number and reg < 1):
            raise ParseError(T("La condition de régularité a f(n/b) ≤ c f(n), c < 1, n'est pas vérifiée : le théorème maître ne s'applique pas."))
        case = 3
        result = (tex(f), txt(f))
        items.append(item(latex=rf"\frac{{a\, f(n/b)}}{{f(n)}} \to {tex(reg)} < 1", text=f"a f(n/b) / f(n) → {txt(reg)} < 1", caption=T("condition de régularité vérifiée")))
        why = T("f(n) = Ω(n^(c + ε)) : f domine n^c")
    case_txt = {1: "1", 2: "2", 3: "3", "2b": T("2 (étendu)"), "2c": T("2 (étendu)")}[case]
    res.add(T("Complexité"), item(latex=rf"T(n) = \Theta\!\left({result[0]}\right)", text=f"T(n) = Θ({result[1]})", caption=T("cas %(c)s du théorème maître", c=case_txt)), primary=True)
    res.add(T("Comparaison"), items + [note(why)])
    res.add(T("Théorème maître"), note(T("Pour T(n) = a T(n/b) + f(n), c = log_b a : cas 1, f = O(n^(c−ε)) ⇒ Θ(n^c) ; cas 2, f = Θ(n^c logᵏ n) ⇒ Θ(n^c logᵏ⁺¹ n) ; "
                                         "cas 3, f = Ω(n^(c+ε)) et a f(n/b) ≤ c' f(n) ⇒ Θ(f(n)).")))
    return True


# ---- Boolean minimisation (Quine-McCluskey)

def _qm_primes(ones, dc, nbits):
    terms = {(m, 0) for m in ones | dc}       # (value bits, mask of eliminated bits)
    primes = set()
    while terms:
        used, nxt = set(), set()
        tl = sorted(terms)
        for i, (v1, m1) in enumerate(tl):
            for v2, m2 in tl[i + 1:]:
                if m1 == m2:
                    d = v1 ^ v2
                    if d and d & (d - 1) == 0:
                        nxt.add((v1 & ~d, m1 | d))
                        used.add((v1, m1))
                        used.add((v2, m2))
        primes |= terms - used
        terms = nxt
    return sorted(primes, key=lambda t: (-bin(t[1]).count("1"), t[0]))


def _covers(term, m):
    v, mask = term
    return (m & ~mask) == v


def _term_tex(term, names, nbits):
    v, mask = term
    parts = []
    for i in range(nbits):
        bit = 1 << (nbits - 1 - i)
        if mask & bit:
            continue
        parts.append(names[i] if v & bit else rf"\overline{{{names[i]}}}")
    return " ".join(parts) or "1"


def _term_txt(term, names, nbits):
    v, mask = term
    parts = []
    for i in range(nbits):
        bit = 1 << (nbits - 1 - i)
        if mask & bit:
            continue
        parts.append(names[i] if v & bit else names[i] + "'")
    return "".join(parts) or "1"


def _karnaugh(res, ones, dc, nbits):
    names = "ABCDEF"[:nbits]
    primes = _qm_primes(set(ones), set(dc), nbits)
    ones_l = sorted(ones)
    essential = []
    for m in ones_l:
        cov = [p for p in primes if _covers(p, m)]
        if len(cov) == 1 and cov[0] not in essential:
            essential.append(cov[0])
    # minimal covers (fewest terms, then fewest literals) by exhaustive search over the remaining primes
    rest_min = [m for m in ones_l if not any(_covers(p, m) for p in essential)]
    others = [p for p in primes if p not in essential]
    best = []
    if not rest_min:
        best = [list(essential)]
    else:
        for r in range(1, len(others) + 1):
            found = []
            for combo in itertools.combinations(others, r):
                if all(any(_covers(p, m) for p in combo) for m in rest_min):
                    found.append(list(essential) + list(combo))
            if found:
                lits = lambda cov: sum(nbits - bin(p[1]).count("1") for p in cov)
                lo = min(lits(c_) for c_ in found)
                best = [c_ for c_ in found if lits(c_) == lo]
                break
            if r > 6:
                break
    if not best:
        raise ParseError(T("Fonction trop complexe."))
    fsym = lambda cov: " + ".join(_term_tex(p, names, nbits) for p in cov) if cov else "0"
    ftxt = lambda cov: " + ".join(_term_txt(p, names, nbits) for p in cov) if cov else "0"
    res.interpretation(rf"F({', '.join(names)}) = \sum m({', '.join(map(str, ones_l))})" + (rf" + \sum d({', '.join(map(str, sorted(dc)))})" if dc else ""),
                       f"F({', '.join(names)}) = Σm({', '.join(map(str, ones_l))})" + (f" + Σd({', '.join(map(str, sorted(dc)))})" if dc else ""))
    if not ones_l:
        res.add(T("Forme minimale"), item(latex="F = 0", text="F = 0"), primary=True)
        return True
    res.add(T("Forme minimale"), [item(latex=f"F = {fsym(best[0])}", text=f"F = {ftxt(best[0])}", caption=T("somme de produits minimale"))]
            + [item(latex=f"F = {fsym(c_)}", text=f"F = {ftxt(c_)}", caption=T("autre solution minimale")) for c_ in best[1:3]], primary=True)
    # Karnaugh map (2 to 4 variables), rows and columns in Gray order
    if 2 <= nbits <= 4:
        gray = lambda k: [g ^ (g >> 1) for g in range(2 ** k)]
        rb = nbits // 2
        cb = nbits - rb
        rows_, cols_ = gray(rb), gray(cb)
        cell = lambda m: "1" if m in ones else ("-" if m in dc else "0")
        head = names[:rb] + r"\backslash " + names[rb:]
        lines = [head + " & " + " & ".join(f"{c:0{cb}b}" for c in cols_) + r" \\ \hline"]
        for r_ in rows_:
            lines.append(f"{r_:0{rb}b} & " + " & ".join(cell((r_ << cb) | c) for c in cols_) + r" \\")
        res.add(T("Tableau de Karnaugh"), item(latex=r"\begin{array}{c|" + "c" * len(cols_) + "}" + " ".join(lines) + r"\end{array}",
                                              text=pick(" ; ", "; ").join(f"{r_:0{rb}b}{colon()}" + " ".join(cell((r_ << cb) | c) for c in cols_) for r_ in rows_),
                                              caption=T("lignes et colonnes dans l'ordre de Gray : deux cases voisines diffèrent d'une variable")))
    res.add(T("Impliquants premiers"), [item(latex=_term_tex(p, names, nbits), text=_term_txt(p, names, nbits),
                                             caption=(T("essentiel") + ", " if p in essential else "") + "m(" + ", ".join(str(m) for m in sorted(ones | set(dc)) if _covers(p, m)) + ")")
                                        for p in primes])
    res.add(T("Méthode"), note(T("Quine-McCluskey : on regroupe les mintermes qui ne diffèrent que d'un bit jusqu'à obtenir les impliquants premiers, "
                                 "puis on choisit le moins de termes possible couvrant tous les 1 (les cases « - » sont facultatives).")))
    return True


# ---- fractions in base 2, binary addition, Huffman codes

def _frac_to_base(res, fr, base, shown):
    from fractions import Fraction
    neg = fr < 0
    a = abs(fr)
    ip, frac = int(a), a - int(a)
    digits = "0123456789ABCDEF"
    int_part = ""
    v = ip
    while v:
        int_part = digits[v % base] + int_part
        v //= base
    int_part = int_part or "0"
    seen, out, rows, pos = {}, [], [], 0
    period_start = None
    while frac and pos < 64:
        if frac in seen:
            period_start = seen[frac]
            break
        seen[frac] = pos
        prod = frac * base
        d = int(prod)
        rows.append((frac, prod, d))
        out.append(digits[d])
        frac = prod - d
        pos += 1
    base_name = {2: T("binaire"), 8: T("octal"), 16: T("hexadécimal")}.get(base, T("base %(b)s", b=base))
    if period_start is not None:
        pre, per = "".join(out[:period_start]), "".join(out[period_start:])
        lat = rf"({'-' if neg else ''}{int_part}.{pre}\overline{{{per}}})_{{{base}}}"
        tx = f"{'-' if neg else ''}{int_part}.{pre}({per}){'…'} "
        expanded = f"{'-' if neg else ''}{int_part}.{pre}{(per * (1 + 24 // max(1, len(per))))[:max(24 - len(pre), len(per))]}…"
        cap = T("développement périodique : le bloc %(p)s se répète", p=per)
    else:
        s = "".join(out)
        lat = rf"({'-' if neg else ''}{int_part}" + (f".{s}" if s else "") + rf")_{{{base}}}"
        tx = f"{'-' if neg else ''}{int_part}" + (f".{s}" if s else "")
        expanded = None
        cap = T("développement fini") if pos < 64 else T("développement tronqué à 64 chiffres")
    res.interpretation(rf"{shown}\ \text{{{T('en')} {base_name}}}", f"{shown} {T('en')} {base_name}")
    res.add(T("Résultat"), [item(latex=lat, text=tx.strip(), caption=cap)] + ([item(latex=expanded, text=expanded)] if expanded else []), primary=True)
    show = rows[:min(len(rows), (period_start or 0) + 8, 12)]

    def ftx(v):
        return tex(sp.Rational(v.numerator, v.denominator))

    res.add(T("Multiplications successives"), [item(latex=rf"{ftx(f0)} \times {base} = {ftx(p0)} \;\to\; {digits[d]}", text=f"{f0} × {base} = {p0} → {digits[d]}")
                                               for f0, p0, d in show]
            + ([note(T("on retrouve la partie fractionnaire %(f)s : la suite des chiffres se répète", f=str(rows[period_start][0])))] if period_start is not None else []))
    res.add(T("Méthode"), note(T("Partie entière : divisions successives par %(b)s ; partie fractionnaire : on la multiplie par %(b)s, la partie entière du produit "
                                 "donne le chiffre suivant.", b=base)))
    if base == 2 and period_start is not None:
        res.add(T("Conséquence"), note(T("Ce nombre n'a pas d'écriture binaire finie : en virgule flottante, il est arrondi (par ex. 0.1 + 0.2 ≠ 0.3).")))
    return True


def _binary_add(res, x, y, sub=False):
    a, b = int(x, 2), int(y, 2)
    if sub:
        r = a - b
        width = max(len(x), len(y))
        res.interpretation(rf"\texttt{{{x}}}_2 - \texttt{{{y}}}_2", f"{x}₂ − {y}₂")
        rs = format(abs(r), "b")
        res.add(T("Résultat"), item(latex=rf"\texttt{{{x}}} - \texttt{{{y}}} = {'-' if r < 0 else ''}\texttt{{{rs}}}", text=f"{x} − {y} = {'-' if r < 0 else ''}{rs}"), primary=True)
        res.add(T("Vérification en décimal"), item(latex=rf"{a} - {b} = {r}", text=f"{a} − {b} = {r}"))
        comp = (~b) & ((1 << width) - 1)
        res.add(T("Par le complément à deux"), [item(latex=rf"\texttt{{{y.zfill(width)}}} \to \texttt{{{comp:0{width}b}}} + 1 = \texttt{{{(comp + 1) & ((1 << width) - 1):0{width}b}}}",
                                                    text=f"{y.zfill(width)} → {comp:0{width}b} + 1"),
                                               note(T("a − b = a + (complément à deux de b), en ignorant la retenue sortante (sur %(w)s bits).", w=width))])
        return True
    r = a + b
    rs = format(r, "b")
    w = len(rs)
    carries, c = [], 0
    for i in range(w):
        bi = ((a >> i) & 1) + ((b >> i) & 1) + c
        c = bi >> 1
        carries.append(c)
    carry_row = "".join("1" if (i > 0 and carries[i - 1]) else " " for i in range(w))[::-1]
    res.interpretation(rf"\texttt{{{x}}}_2 + \texttt{{{y}}}_2", f"{x}₂ + {y}₂")
    res.add(T("Résultat"), item(latex=rf"\texttt{{{x}}} + \texttt{{{y}}} = \texttt{{{rs}}}", text=f"{x} + {y} = {rs}"), primary=True)
    pad = lambda s: s.rjust(w)
    sp_ = lambda s: s.replace(" ", r"\ ")
    res.add(T("Addition posée"), item(latex=r"\begin{array}{r}" + rf"\scriptsize\texttt{{{sp_(pad(carry_row))}}} \\ \texttt{{{sp_(pad(x))}}} \\ +\ \texttt{{{sp_(pad(y))}}} \\ \hline \texttt{{{rs}}}" + r"\end{array}",
                                      text=f"{pad(carry_row)}\n{pad(x)}\n+{pad(y)}\n{rs}", caption=T("la première ligne porte les retenues")))
    res.add(T("Vérification en décimal"), item(latex=rf"{a} + {b} = {r}", text=f"{a} + {b} = {r}"))
    res.add(T("Règles"), note(T("0 + 0 = 0, 0 + 1 = 1, 1 + 1 = 10 (on pose 0, on retient 1), 1 + 1 + 1 = 11 (on pose 1, on retient 1).")))
    return True


def _huffman(res, freqs):
    import heapq
    if len(freqs) < 2 or len(freqs) > 26:
        raise ParseError(T("Donnez de 2 à 26 symboles avec leurs fréquences."))
    heap, cnt = [], 0
    for s, w in freqs:
        heapq.heappush(heap, (w, cnt, {"sym": s, "w": w}))
        cnt += 1
    merges = []
    while len(heap) > 1:
        w1, _, n1 = heapq.heappop(heap)
        w2, _, n2 = heapq.heappop(heap)
        node = {"w": w1 + w2, "kids": (n1, n2)}
        merges.append((n1, n2, w1 + w2))
        heapq.heappush(heap, (w1 + w2, cnt, node))
        cnt += 1
    root = heap[0][2]
    codes = {}

    def walk(nd, prefix):
        if "sym" in nd:
            codes[nd["sym"]] = prefix or "0"
            return
        walk(nd["kids"][0], prefix + "0")
        walk(nd["kids"][1], prefix + "1")

    walk(root, "")
    total = sum(w for _, w in freqs)
    avg = sum(w * len(codes[s]) for s, w in freqs) / total
    H = -sum(w / total * math.log2(w / total) for _, w in freqs if w > 0)
    fixed = max(1, math.ceil(math.log2(len(freqs))))
    label = lambda nd: nd["sym"] if "sym" in nd else "{" + ",".join(sorted(leaves(nd))) + "}"
    label_tex = lambda nd: rf"\text{{{nd['sym']}}}" if "sym" in nd else r"\{" + ",".join(rf"\text{{{s}}}" for s in sorted(leaves(nd))) + r"\}"

    def leaves(nd):
        return [nd["sym"]] if "sym" in nd else leaves(nd["kids"][0]) + leaves(nd["kids"][1])

    res.interpretation(T(r"\text{code de Huffman : } %(l)s", l=", ".join(rf"\text{{{s}}}\,({w:g})" for s, w in freqs)),
                       T("code de Huffman : %(l)s", l=", ".join(f"{s} ({w:g})" for s, w in freqs)))
    res.add(T("Codes"), item(latex=r"\begin{array}{c|c|c}\text{" + T("symbole") + r"} & \text{" + T("fréquence") + r"} & \text{" + T("code") + r"} \\ \hline "
                             + r" \\ ".join(rf"\text{{{s}}} & {w:g} & \texttt{{{codes[s]}}}" for s, w in freqs) + r"\end{array}",
                             text=pick(" ; ", "; ").join(f"{s}{colon()}{codes[s]}" for s, _ in freqs)), primary=True)
    res.add(T("Longueur moyenne"), [item(latex=rf"\bar L = \sum p_i \ell_i \approx {avg:.4g}\ \text{{{T('bits par symbole')}}}", text=f"L̄ ≈ {avg:.4g} {T('bits par symbole')}"),
                                    item(latex=rf"H = -\sum p_i \log_2 p_i \approx {H:.4g} \le \bar L < H + 1", text=f"H ≈ {H:.4g} ≤ L̄ < H + 1", caption=T("entropie")),
                                    item(latex=rf"\text{{{T('code de longueur fixe')}}} : {fixed}\ \text{{bits}}", text=f"{T('code de longueur fixe')}{colon()}{fixed} bits")])
    res.add(T("Fusions"), [item(latex=rf"{label_tex(a)}\,({a['w']:g}) + {label_tex(b)}\,({b['w']:g}) \to {w:g}", text=f"{label(a)} ({a['w']:g}) + {label(b)} ({b['w']:g}) → {w:g}")
                           for a, b, w in merges])

    def tree(nd):
        kids = []
        for bit, k in zip("01", nd["kids"]):
            entry = {"label": (rf"\text{{{k['sym']}}}" if "sym" in k else f"{k['w']:g}"), "plabel": bit}
            if "sym" in k:
                entry["llabel"] = rf"\texttt{{{codes[k['sym']]}}}\ ({k['w']:g})"
            else:
                entry["children"] = tree(k)
            kids.append(entry)
        return kids

    if len(freqs) <= 10:
        res.add(T("Arbre de Huffman"), {"type": "tree", "aria": T("Arbre de Huffman"), "root": {"children": tree(root)}})
    res.add(T("Méthode"), note(T("On fusionne à chaque étape les deux poids les plus faibles ; le code d'un symbole est le chemin de la racine à sa feuille (0 à gauche, 1 à droite). "
                                 "Aucun code n'est le préfixe d'un autre.")))
    return True


def handle_algorithms(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    # sorting
    m = (re.match(r"^(?:le\s+)?(tri\s+[aà]\s+bulles?|tri\s+par\s+s[eé]lection|tri\s+par\s+insertion|tri\s+(?:par\s+)?fusion)\s+(?:de\s+|des\s+|du\s+|d'|sur\s+|:\s*)?(?:la\s+liste\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?(bubble\s+sort|selection\s+sort|insertion\s+sort|merge\s+sort)\s+(?:of\s+|on\s+|for\s+|:\s*)?(?:the\s+list\s+)?(.+)$", low))
    if m:
        name = m.group(1)
        kind = "bubble" if re.search(r"bulle|bubble", name) else "selection" if re.search(r"s[eé]lection", name) else \
            "insertion" if "insertion" in name else "merge"
        return _sorting(res, kind, _int_list(m.group(2)))
    # binary search
    m = (re.match(r"^(?:la\s+)?recherche\s+(?:dichotomique|binaire)\s+(?:de\s+|du\s+nombre\s+)?(-?[\d.]+)\s+(?:dans|parmi)\s+(?:la\s+liste\s+)?(.+)$", low)
         or re.match(r"^(?:the\s+)?binary\s+search\s+(?:for\s+)?(-?[\d.]+)\s+in\s+(?:the\s+list\s+)?(.+)$", low))
    if m:
        return _binary_search(res, float(m.group(1)), _int_list(m.group(2)))
    # master theorem
    mt = re.search(r"T\s*\(\s*n\s*\)\s*=\s*(\d*)\s*\*?\s*T\s*\(\s*n\s*/\s*(\d+)\s*\)\s*\+\s*(.+)$", t)
    if mt and (re.search(r"ma[iî]tre|master|complexit|r[eé]currence|recurrence|solve|r[eé]soudre", low) or re.match(r"^T\s*\(\s*n\s*\)\s*=", t)):
        a = int(mt.group(1) or 1)
        b = int(mt.group(2))
        ftxt = mt.group(3).strip()
        ftxt = re.sub(r"\s+(?:par|avec|by|using)\s+(?:le\s+|the\s+)?(?:th[eé]or[eè]me\s+ma[iî]tre|master\s+theorem|master\s+method).*$", "", ftxt, flags=re.I)
        ftxt = re.sub(r"(\d)\s*([a-z(])", r"\1*\2", ftxt)
        ftxt = re.sub(r"\bn\s*(log|sqrt)", r"n*\1", ftxt)
        ftxt = re.sub(r"\b(log|lg|ln)\s+n\b", r"log(n)", ftxt)
        ftxt = re.sub(r"\)\s*(?=[a-z(])", ")*", ftxt)
        try:
            return _master(res, a, b, ftxt)
        except (TypeError, ValueError):
            raise ParseError(T("Écrivez la récurrence sous la forme T(n) = a T(n/b) + f(n), par ex. « T(n) = 2T(n/2) + n »."))
    # Karnaugh / Quine-McCluskey
    m = re.search(r"\bm\s*\(\s*(\d+(?:\s*,\s*\d+)*)\s*\)", t)
    if m and re.search(r"karnaugh|quine|mccluskey|bool[eé]en|boolean|simplifi|minimi[sz]|forme\s+minimale|minimal", low):
        ones = {int(v) for v in re.split(r"\s*,\s*", m.group(1))}
        md = re.search(r"\b(?:d|dc|x)\s*\(\s*(\d+(?:\s*,\s*\d+)*)\s*\)", t)
        dc = {int(v) for v in re.split(r"\s*,\s*", md.group(1))} - ones if md else set()
        mv = re.search(r"(\d)\s+variables", low)
        top = max(ones | dc | {1})
        nbits = int(mv.group(1)) if mv else max(2, top.bit_length())
        if not 2 <= nbits <= 6 or top >= 2 ** nbits:
            raise ParseError(T("De 2 à 6 variables, mintermes entre 0 et 2ⁿ − 1."))
        return _karnaugh(res, ones, dc, nbits)
    # fractions to binary / another base
    m = (re.match(r"^(-?\d*\.\d+|-?\d+/\d+)\s+(?:en|in|to|into)\s+(?:base\s+(\d+)|(binaire|binary|octal|hexad[eé]cimal|hexadecimal|hex))$", low)
         or re.match(r"^(?:convert\s+)?(-?\d*\.\d+|-?\d+/\d+)\s+(?:en|in|to|into)\s+(?:base\s+(\d+)|(binaire|binary|octal|hexad[eé]cimal|hexadecimal|hex))$", low)
         or re.match(r"^(?:[eé]criture|repr[eé]sentation|d[eé]veloppement)\s+(?:binaire|en\s+base\s+(?:2|\d+))\s+de\s+(-?\d*\.\d+|-?\d+/\d+)()()$", low))
    if m:
        from fractions import Fraction
        fr = Fraction(m.group(1))
        if fr.denominator == 1:
            return False
        word = (m.group(3) or "").lower()
        base = int(m.group(2)) if m.group(2) else 8 if word == "octal" else 16 if word.startswith("hex") else 2
        if not 2 <= base <= 16:
            raise ParseError(T("Base entre 2 et 16."))
        return _frac_to_base(res, fr, base, m.group(1))
    # binary addition / subtraction
    m = (re.match(r"^(?:l'\s*)?(addition|soustraction)\s+(?:binaire|en\s+binaire)\s+(?:de\s+)?([01]+)\s*([+−-]|et)\s*([01]+)$", low)
         or re.match(r"^(?:the\s+)?binary\s+(addition|subtraction)\s+(?:of\s+)?([01]+)\s*([+−-]|and)\s*([01]+)$", low)
         or re.match(r"^()([01]+)\s*([+−-])\s*([01]+)\s+(?:en\s+binaire|in\s+binary)$", low))
    if m:
        sub = m.group(1).startswith("sous") or m.group(1).startswith("sub") or m.group(3) in ("-", "−")
        return _binary_add(res, m.group(2), m.group(4), sub)
    # Huffman code
    m = (re.match(r"^(?:le\s+)?code(?:age)?\s+de\s+huffman\s+(?:pour|de|des|du|:)?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?huffman\s+(?:code|coding|tree|encoding)\s+(?:for|of|:)?\s*(.+)$", low)
         or re.match(r"^(?:l'\s*)?arbre\s+de\s+huffman\s+(?:pour|de|des|du|:)?\s*(.+)$", low))
    if m:
        body = t[len(t) - len(m.group(1)):]
        pairs = re.findall(r"([A-Za-z0-9_])\s*(?::|=)?\s*\(?(\d+(?:\.\d+)?)\s*%?\)?", body)
        if len(pairs) >= 2 and re.fullmatch(r"(?:\s*[A-Za-z0-9_]\s*(?::|=)?\s*\(?\d+(?:\.\d+)?\s*%?\)?\s*[,;]?)+\s*", body):
            freqs = [(s, float(w)) for s, w in pairs]
        else:
            text = body.strip().strip("«»\"' ")
            if not text or len(text) > 200:
                raise ParseError(T("Donnez des symboles et leurs fréquences, par ex. « a 45, b 13, c 12 », ou un texte entre guillemets."))
            counts = {}
            for ch in text:
                counts[ch] = counts.get(ch, 0) + 1
            freqs = [(("␣" if s == " " else s), float(w)) for s, w in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))]
        if len({s for s, _ in freqs}) != len(freqs) or any(w <= 0 for _, w in freqs):
            raise ParseError(T("Symboles distincts et fréquences positives attendus."))
        return _huffman(res, freqs)
    return False
