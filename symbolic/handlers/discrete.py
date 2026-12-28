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
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de|combien\s+(?:y\s+a-t-il\s+)?de)\s+mots\s+de\s+(\d+)\s+lettres\s+"
                  r"(?:contenant|contiennent|avec|ayant|ont|comportant|comportent)\s+au\s+moins\s+une\s+(?P<w>voyelle|consonne)$", low)
         or re.match(r"^(?:(?:the\s+)?number\s+of|how\s+many)\s+(?:(\d+)[- ]letter\s+words|words\s+of\s+(\d+)\s+letters)\s+"
                     r"(?:with|containing|having|have|contain)\s+at\s+least\s+one\s+(?P<w>vowel|consonant)$", low))
    if m:
        n = int(m.group(1) or m.group(2))       # English: "5-letter words" or "words of 5 letters"
        is_vowel = m.group("w").startswith(("voy", "vow"))
        if not 1 <= n <= 50:
            raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=50))
        vowels = pick(6, 5)
        other = 26 - vowels if is_vowel else vowels
        total, without = sp.Integer(26) ** n, sp.Integer(other) ** n
        res.interpretation(T(r"\text{mots de %(n)s lettres avec au moins une %(w)s}", n=n, w=T("voyelle") if is_vowel else T("consonne")),
                           T("mots de %(n)s lettres avec au moins une %(w)s", n=n, w=T("voyelle") if is_vowel else T("consonne")))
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
    m = (re.match(r"^(?:la\s+)?distance\s+de\s+hamming\s+(?:entre\s+)?(\S+?),?\s+(?:(?:et|,)\s+)?(\S+)$", low)
         or re.match(r"^(?:the\s+)?hamming\s+distance\s+(?:between\s+|of\s+)?(\S+?),?\s+(?:(?:and|,)\s+)?(\S+)$", low))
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


# ================================================================== classical ciphers, key exchange, primality and factoring

_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_CIPHER_WORDS = {"CESAR", "CAESAR", "VIGENERE", "AFFINE", "HILL", "ROT", "ROT13", "LA", "LE", "DE", "AVEC", "CLE", "KEY", "SHIFT",
                 "OF", "WITH", "THE", "CHIFFRE", "CHIFFREMENT", "CIPHER", "CODE", "DECRYPT", "ENCRYPT", "DECHIFFRER", "CHIFFRER",
                 "DECALAGE", "MATRICE", "MATRIX", "TEXTE", "TEXT", "MESSAGE", "MOT", "WORD", "PAR", "BY", "AND", "ET", "USING", "UN", "A"}


def _plain(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").upper()


def _cipher_text(t, exclude=()):
    """The text to encrypt: a quoted string, else the words written in capitals (minus the key and the cipher's name)."""
    m = re.search(r"[«\"“]\s*([^«»\"“”]+?)\s*[»\"”]", t)
    if m:
        return _plain(m.group(1))
    words = [w for w in re.findall(r"\b[A-ZÀ-Ý][A-ZÀ-Ý]+\b", t) if _plain(w) not in _CIPHER_WORDS and w not in exclude]
    if words:
        return " ".join(_plain(w) for w in words)
    for m in re.finditer(r"(?:\bde|\bof|:)\s+([A-Za-zÀ-ÿ]+(?:\s+[A-Za-zÀ-ÿ]+)*?)\s*(?:,|\bavec\b|\bwith\b|\bpar\b|\bby\b|\bd[ée]calage\b|\bshift\b|\bcl[ée]\b|\bkey\b|\ba\s*=|$)", t):
        words = [w for w in m.group(1).split() if _plain(w).upper() not in _CIPHER_WORDS and w not in exclude]
        if words:
            return " ".join(_plain(w) for w in words)
    return None


def _letter_table(rows):
    """rows: [(label, [cells])] -> LaTeX array, one column per letter; narrow form: one row per letter."""
    n = len(rows[0][1])
    wide = (r"\begin{array}{l|" + "c" * n + "}" + r" \\ ".join(rf"\text{{{lab}}} & " + " & ".join(cells) for lab, cells in rows) + r"\end{array}")
    narrow = (r"\begin{array}{" + "c" * len(rows) + "}" + " & ".join(rf"\text{{{lab}}}" for lab, _ in rows) + r" \\ \hline "
              + r" \\ ".join(" & ".join(r[1][k] for r in rows) for k in range(n)) + r"\end{array}")
    return wide, narrow


def _shift_text(text, shifts):
    """Shift each letter by the next value of shifts (an iterator); other characters unchanged."""
    out = []
    for c in text:
        if c in _ALPHA:
            out.append(_ALPHA[(_ALPHA.index(c) + next(shifts)) % 26])
        else:
            out.append(c)
    return "".join(out)


def _decrypting(low):
    return bool(re.search(r"d[ée]chiffr|d[ée]crypt|d[ée]cod|decipher|decode", low))


def _caesar(res, t, low):
    rot13 = re.search(r"\brot\s*-?13\b", low)
    km = re.search(r"(?:d[ée]calage|shift|cl[ée]|key|k|rotation)\s*(?:de|of|=|:)?\s*(-?\d+)|(?:avec|with|by|de)\s+(-?\d+)\b", low)
    k = 13 if rot13 else (int(km.group(1) or km.group(2)) if km else None)
    text = _cipher_text(t)
    if not text:
        raise ParseError(T("Donnez le texte et le décalage, par ex. « chiffrement de César de BONJOUR avec un décalage de 3 »."))
    dec = _decrypting(low)
    letters = [c for c in text if c in _ALPHA]
    if not letters or len(text) > 500:
        raise ParseError(T("Le texte doit contenir des lettres (500 caractères au plus)."))
    if k is None:
        if not dec:
            raise ParseError(T("Donnez le texte et le décalage, par ex. « chiffrement de César de BONJOUR avec un décalage de 3 »."))
        # brute force: the 25 shifts
        res.interpretation(rf"\text{{{T('César, décalage inconnu')}{colon()}{text}}}", f"{T('César, décalage inconnu')}{colon()}{text}")
        cands = [(s, _shift_text(text, itertools.repeat(-s))) for s in range(1, 26)]
        res.add(T("Les 25 décalages possibles"), [item(latex=rf"k = {s} :\ \texttt{{{c}}}".replace(" :", pick(r"\ :", ":")), text=f"k = {s}{colon()}{c}") for s, c in cands],
                primary=True)
        res.add(T("Méthode"), note(T("Avec seulement 25 clés possibles, on les essaie toutes (attaque par force brute) ; une analyse des fréquences "
                                     "(E est la lettre la plus fréquente en français et en anglais) désigne la bonne.")))
        return True
    k %= 26
    out = _shift_text(text, itertools.repeat(-k if dec else k))
    name = "ROT13" if rot13 else T("César")
    res.interpretation(rf"\text{{{name}{colon()}{text}}},\ k = {k}" + (rf"\ (\text{{{T('déchiffrement')}}})" if dec else ""),
                       f"{name}{colon()}{text}, k = {k}" + (f" ({T('déchiffrement')})" if dec else ""))
    res.add(T("Texte déchiffré") if dec else T("Texte chiffré"), item(latex=rf"\texttt{{{out}}}", text=out), primary=True)
    shown = [(c, o) for c, o in zip(text, out) if c in _ALPHA][:20]
    sign = "-" if dec else "+"
    wide, narrow = _letter_table([(T("lettre"), [c for c, _ in shown]), (T("rang"), [str(_ALPHA.index(c)) for c, _ in shown]),
                                  (rf"{sign} {k} \bmod 26".replace("\\bmod", "mod"), [str(_ALPHA.index(o)) for _, o in shown]),
                                  (T("résultat"), [o for _, o in shown])])
    it = item(latex=wide, text=pick(" ; ", "; ").join(f"{c} ({_ALPHA.index(c)}) → {o} ({_ALPHA.index(o)})" for c, o in shown))
    it["narrow"] = narrow
    res.add(T("Lettre par lettre"), it)
    res.add(T("Principe"), note(T("Chaque lettre de rang x (A = 0, …, Z = 25) devient la lettre de rang (x + k) mod 26 ; on déchiffre avec (x − k) mod 26.")))
    return True


def _vigenere(res, t, low):
    km = re.search(r"(?:cl[ée]|key|mot[- ]cl[ée]|keyword)\s*(?:=|:|est|is)?\s*[«\"“]?\s*([A-Za-zÀ-ÿ]+)", t, re.I)
    if not km:
        raise ParseError(T("Donnez le texte et la clé, par ex. « chiffre de Vigenère de ATTAQUE avec la clé LEMON »."))
    key = _plain(km.group(1))
    text = _cipher_text(t[:km.start()] + " " + t[km.end():], exclude=(km.group(1),))
    if not text or not any(c in _ALPHA for c in text) or len(text) > 500:
        raise ParseError(T("Donnez le texte et la clé, par ex. « chiffre de Vigenère de ATTAQUE avec la clé LEMON »."))
    dec = _decrypting(low)
    ks = [(-1 if dec else 1) * _ALPHA.index(c) for c in key if c in _ALPHA]
    if not ks:
        raise ParseError(T("La clé doit être formée de lettres."))
    out = _shift_text(text, itertools.cycle(ks))
    res.interpretation(rf"\text{{{pick('Vigenère', 'Vigenere')}{colon()}{text}}},\ \text{{{T('clé')} {key}}}" + (rf"\ (\text{{{T('déchiffrement')}}})" if dec else ""),
                       f"{pick('Vigenère', 'Vigenere')}{colon()}{text}, {T('clé')} {key}" + (f" ({T('déchiffrement')})" if dec else ""))
    res.add(T("Texte déchiffré") if dec else T("Texte chiffré"), item(latex=rf"\texttt{{{out}}}", text=out), primary=True)
    letters = [(c, o) for c, o in zip(text, out) if c in _ALPHA]
    keyrow = [key[i % len(key)] for i in range(len(letters))]
    shown = list(zip(letters, keyrow))[:20]
    wide, narrow = _letter_table([(T("texte"), [c for (c, _), _ in shown]), (T("clé"), [k for _, k in shown]),
                                  (T("résultat"), [o for (_, o), _ in shown])])
    it = item(latex=wide, text=pick(" ; ", "; ").join(f"{c} {'−' if dec else '+'} {k} → {o}" for (c, o), k in shown))
    it["narrow"] = narrow
    res.add(T("Lettre par lettre"), it)
    res.add(T("Principe"), note(T("La clé est répétée sous le texte ; chaque lettre est décalée du rang de la lettre de clé correspondante "
                                  "(A = 0, …, Z = 25), modulo 26.") + (T(" Déchiffrer : on retranche les rangs.") if dec else "")))
    return True


def _affine(res, t, low):
    am = re.search(r"\ba\s*=\s*(-?\d+)", t)
    bm = re.search(r"\bb\s*=\s*(-?\d+)", t)
    if not (am and bm):
        raise ParseError(T("Donnez le texte, a et b, par ex. « chiffrement affine de HELLO avec a = 5 et b = 8 »."))
    a, b = int(am.group(1)) % 26, int(bm.group(1)) % 26
    if math.gcd(a, 26) != 1:
        raise ParseError(T("a = %(a)s n'est pas inversible modulo 26 (il doit être premier avec 26) : le chiffrement ne serait pas déchiffrable.", a=a))
    text = _cipher_text(re.sub(r"\b[ab]\s*=\s*-?\d+", " ", t))
    if not text or not any(c in _ALPHA for c in text) or len(text) > 500:
        raise ParseError(T("Donnez le texte, a et b, par ex. « chiffrement affine de HELLO avec a = 5 et b = 8 »."))
    dec = _decrypting(low)
    ai = pow(a, -1, 26)
    f = (lambda x: ai * (x - b) % 26) if dec else (lambda x: (a * x + b) % 26)
    out = "".join(_ALPHA[f(_ALPHA.index(c))] if c in _ALPHA else c for c in text)
    res.interpretation(rf"\text{{{T('affine')}{colon()}{text}}},\ a = {a},\ b = {b}" + (rf"\ (\text{{{T('déchiffrement')}}})" if dec else ""),
                       f"{T('affine')}{colon()}{text}, a = {a}, b = {b}" + (f" ({T('déchiffrement')})" if dec else ""))
    res.add(T("Texte déchiffré") if dec else T("Texte chiffré"), item(latex=rf"\texttt{{{out}}}", text=out), primary=True)
    shown = [(c, o) for c, o in zip(text, out) if c in _ALPHA][:20]
    rule = rf"{ai}(x - {b}) \bmod 26" if dec else rf"({a}x + {b}) \bmod 26"
    wide, narrow = _letter_table([(T("lettre"), [c for c, _ in shown]), ("x", [str(_ALPHA.index(c)) for c, _ in shown]),
                                  (T("image"), [str(_ALPHA.index(o)) for _, o in shown]), (T("résultat"), [o for _, o in shown])])
    it = item(latex=wide, text=pick(" ; ", "; ").join(f"{c} ({_ALPHA.index(c)}) → {o} ({_ALPHA.index(o)})" for c, o in shown),
              caption=T("image = %(r)s", r=rule.replace(r"\bmod", "mod").replace(" - ", " − ")))
    it["narrow"] = narrow
    res.add(T("Lettre par lettre"), it)
    res.add(T("Clés"), [item(latex=rf"E(x) = ({a}x + {b}) \bmod 26", text=f"E(x) = ({a}x + {b}) mod 26", caption=T("chiffrement")),
                        item(latex=rf"{a}^{{-1}} \equiv {ai} \pmod{{26}},\quad D(y) = {ai}(y - {b}) \bmod 26",
                             text=f"{a}^-1 ≡ {ai} (mod 26), D(y) = {ai}(y − {b}) mod 26", caption=T("déchiffrement : a doit être premier avec 26"))])
    return True


def _hill(res, t, low):
    ms = re.findall(r"\[\s*\[.*?\]\s*\]", t)
    if not ms:
        raise ParseError(T("Donnez le texte et la matrice clé 2 × 2, par ex. « chiffre de Hill de HELP avec la matrice [[3, 3], [2, 5]] »."))
    K = parse_math(ms[0])
    if not isinstance(K, sp.MatrixBase) or K.shape != (2, 2) or not all(v.is_Integer for v in K):
        raise ParseError(T("La clé doit être une matrice 2 × 2 d'entiers."))
    K = K.applyfunc(lambda v: v % 26)
    det = int(K.det()) % 26
    if math.gcd(det, 26) != 1:
        raise ParseError(T("det K = %(d)s n'est pas inversible modulo 26 : la matrice ne peut pas servir de clé.", d=det))
    text = "".join(c for c in (_cipher_text(t.replace(ms[0], " ")) or "") if c in _ALPHA)
    if not text or len(text) > 200:
        raise ParseError(T("Donnez le texte et la matrice clé 2 × 2, par ex. « chiffre de Hill de HELP avec la matrice [[3, 3], [2, 5]] »."))
    padded = text + ("X" if len(text) % 2 else "")
    dec = _decrypting(low)
    Kinv = (pow(det, -1, 26) * K.adjugate()).applyfunc(lambda v: v % 26)
    M = Kinv if dec else K
    out, steps = [], []
    sep = pick(r"\ :", ":")
    for i in range(0, len(padded), 2):
        v = sp.Matrix([_ALPHA.index(padded[i]), _ALPHA.index(padded[i + 1])])
        w = (M * v).applyfunc(lambda x: x % 26)
        pair = _ALPHA[int(w[0])] + _ALPHA[int(w[1])]
        out.append(pair)
        if len(steps) < 6:
            raw = M * v
            steps.append(item(latex=rf"\text{{{padded[i:i + 2]}}}{sep}\ {tex(M)} {tex(v)} = {tex(raw)} \equiv {tex(w)} \to \text{{{pair}}}",
                              text=f"{padded[i:i + 2]}{colon()}{txt(M)} × {txt(v)} = {txt(raw)} ≡ {txt(w)} → {pair}"))
    out = "".join(out)
    res.interpretation(rf"\text{{Hill{colon()}{text}}},\ K = {tex(K)}" + (rf"\ (\text{{{T('déchiffrement')}}})" if dec else ""),
                       f"Hill{colon()}{text}, K = {txt(K)}" + (f" ({T('déchiffrement')})" if dec else ""))
    res.add(T("Texte déchiffré") if dec else T("Texte chiffré"), item(latex=rf"\texttt{{{out}}}", text=out,
                                                                  caption=T("texte complété par X pour former des paires") if padded != text else None), primary=True)
    res.add(T("Paires de lettres"), steps)
    res.add(T("Clé de déchiffrement"), item(latex=rf"\det K = {int(K.det())} \equiv {det},\quad K^{{-1}} \equiv {det}^{{-1}} \operatorname{{adj}}(K) \equiv {tex(Kinv)} \pmod{{26}}",
                                            text=f"det K ≡ {det}, K^-1 ≡ {txt(Kinv)} (mod 26)"))
    return True


def _ints(t, name):
    m = re.search(r"(?<![\w])" + name + r"\s*=\s*(\d+)", t)
    return int(m.group(1)) if m else None


def _diffie_hellman(res, t):
    p, g, a, b = _ints(t, "p"), _ints(t, "g"), _ints(t, "a"), _ints(t, "b")
    if None in (p, g, a, b):
        raise ParseError(T("Donnez p, g et les secrets a et b, par ex. « Diffie-Hellman p = 23, g = 5, a = 6, b = 15 »."))
    if not sp.isprime(p) or not 1 < g < p:
        raise ParseError(T("p doit être premier et 1 < g < p."))
    A, B = pow(g, a, p), pow(g, b, p)
    K = pow(B, a, p)
    res.interpretation(rf"\text{{Diffie-Hellman}} : p = {p},\ g = {g},\ a = {a},\ b = {b}".replace(" :", pick(r"\ :", ":")),
                       f"Diffie-Hellman{colon()}p = {p}, g = {g}, a = {a}, b = {b}")
    res.add(T("Clé secrète commune"), item(latex=rf"K = {K}", text=f"K = {K}"), primary=True)
    res.add(T("Échange"), [item(latex=rf"A = g^a \bmod p = {g}^{{{a}}} \bmod {p} = {A}", text=f"A = {g}^{a} mod {p} = {A}", caption=T("envoyé par Alice")),
                           item(latex=rf"B = g^b \bmod p = {g}^{{{b}}} \bmod {p} = {B}", text=f"B = {g}^{b} mod {p} = {B}", caption=T("envoyé par Bob")),
                           item(latex=rf"K = B^a \bmod p = {B}^{{{a}}} \bmod {p} = {K}", text=f"K = {B}^{a} mod {p} = {K}", caption=T("calculé par Alice")),
                           item(latex=rf"K = A^b \bmod p = {A}^{{{b}}} \bmod {p} = {pow(A, b, p)}", text=f"K = {A}^{b} mod {p} = {pow(A, b, p)}",
                                caption=T("calculé par Bob : la même valeur, g^(ab) mod p"))])
    res.add(T("Sécurité"), note(T("Un espion voit p, g, A et B ; retrouver a ou b demande de résoudre un logarithme discret, difficile pour p grand.")))
    return True


def _elgamal(res, t, low):
    p, g = _ints(t, "p"), _ints(t, "g")
    x = _ints(t, "x")
    xm = re.search(r"(?:cl[ée]\s+priv[ée]e|private\s+key|secret)\s*(?:=|:)?\s*(\d+)", low)
    if xm:
        x = int(xm.group(1))
    mm = re.search(r"(?:message|msg|\bm)\s*(?:=|:)?\s*(\d+)", low)
    k = _ints(t, "k")
    if None in (p, g, x) or not mm:
        raise ParseError(T("Donnez p, g, la clé privée, le message et l'aléa k, par ex. « chiffrement ElGamal p = 23, g = 5, clé privée 6, message 10, k = 3 »."))
    m = int(mm.group(1))
    if not sp.isprime(p) or not 1 < g < p or not 0 < m < p:
        raise ParseError(T("p doit être premier, 1 < g < p et 0 < message < p."))
    if k is None:
        raise ParseError(T("Donnez aussi l'aléa k (éphémère), par ex. « chiffrement ElGamal p = 23, g = 5, clé privée 6, message 10, k = 3 »."))
    if not 1 <= k <= p - 2:
        raise ParseError(T("L'aléa k doit être compris entre 1 et p − 2."))
    h = pow(g, x, p)
    c1, s = pow(g, k, p), pow(h, k, p)
    c2 = m * s % p
    s2 = pow(c1, x, p)
    back = c2 * pow(s2, -1, p) % p
    res.interpretation(rf"\text{{ElGamal}} : p = {p},\ g = {g},\ x = {x},\ m = {m},\ k = {k}".replace(" :", pick(r"\ :", ":")),
                       f"ElGamal{colon()}p = {p}, g = {g}, x = {x}, m = {m}, k = {k}")
    res.add(T("Message chiffré"), item(latex=rf"(c_1, c_2) = ({c1}, {c2})", text=f"(c1, c2) = ({c1}, {c2})"), primary=True)
    res.add(T("Calcul"), [item(latex=rf"h = g^x \bmod p = {g}^{{{x}}} \bmod {p} = {h}", text=f"h = {g}^{x} mod {p} = {h}", caption=T("clé publique")),
                          item(latex=rf"c_1 = g^k \bmod p = {g}^{{{k}}} \bmod {p} = {c1}", text=f"c1 = {g}^{k} mod {p} = {c1}"),
                          item(latex=rf"c_2 = m\,h^k \bmod p = {m} \times {s} \bmod {p} = {c2}", text=f"c2 = m h^k mod p = {m} × {s} mod {p} = {c2}")])
    res.add(T("Déchiffrement"), item(latex=rf"s = c_1^x \bmod p = {s2},\quad m = c_2\, s^{{-1}} \bmod p = {c2} \times {pow(s2, -1, p)} \bmod {p} = {back}",
                                     text=f"s = c1^x mod p = {s2}, m = c2 s^-1 mod p = {back}", caption=T("on retrouve le message")))
    return True


def _discrete_log_walk(res, g, h, p):
    """Base not invertible modulo p (2 modulo 16): its powers are not periodic from the start; they are walked one by one
    until they repeat."""
    if p > 10**6:
        raise ParseError(T("La base doit être inversible modulo %(p)s.", p=p))
    seen, powers, v = {}, [], 1 % p
    while v not in seen:
        seen[v] = len(powers)
        powers.append(v)
        v = v * g % p
    res.interpretation(rf"{g}^x \equiv {h} \pmod{{{p}}}", f"{g}^x ≡ {h} (mod {p})")
    shown = ", ".join(str(u) for u in powers[:24]) + (", …" if len(powers) > 24 else "")
    start, period = seen[v], len(powers) - seen[v]
    if h not in seen:
        res.add(T("Logarithme discret"), note(T("Aucune solution : %(h)s n'est pas une puissance de %(g)s modulo %(p)s.", h=h, g=g, p=p)), primary=True)
    else:
        x = seen[h]
        lines = [item(latex=rf"x = {x}", text=f"x = {x}", caption=T("%(g)s^%(x)s ≡ %(h)s (mod %(p)s)", g=g, x=x, h=h, p=p))]
        if x >= start and period == 1:
            lines.append(item(latex=rf"x \geq {start}", text=f"x ≥ {start}", caption=T("toutes les solutions")))
        elif x >= start:
            lines.append(item(latex=rf"x \equiv {x} \pmod{{{period}}},\ x \geq {start}", text=f"x ≡ {x} (mod {period}), x ≥ {start}",
                              caption=T("toutes les solutions")))
        res.add(T("Logarithme discret"), lines, primary=True)
    res.add(T("Puissances successives"), [note(f"{g}^0, {g}^1, … ≡ {shown} (mod {p})"),
                                          note(T("%(g)s n'est pas inversible modulo %(p)s (pgcd = %(d)s) : la suite des puissances devient périodique "
                                                 "à partir de l'exposant %(s)s, de période %(t)s.", g=g, p=p, d=math.gcd(g, p), s=start, t=period))])
    return True


def _discrete_log(res, t, low):
    m = (re.search(r"(?:logarithme\s+discret|log\s+discret)\s+(?:de\s+)?(\d+)\s+(?:en\s+)?base\s+(\d+)\s+(?:modulo|mod)\s+(\d+)", low)
         or re.search(r"discrete\s+log(?:arithm)?\s+(?:of\s+)?(\d+)\s+(?:to\s+)?(?:the\s+)?base\s+(\d+)\s+(?:modulo|mod)\s+(\d+)", low))
    m2 = re.search(r"(\d+)\s*\^\s*x\s*(?:≡|=|==)\s*(\d+)\s*(?:\(\s*)?(?:mod(?:ulo)?)\s*(\d+)", low)
    if m:
        h, g, p = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m2:
        g, h, p = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
    else:
        raise ParseError(T("Donnez le nombre, la base et le module, par ex. « logarithme discret de 13 en base 3 modulo 17 »."))
    if p < 2 or p > 10**12:
        raise ParseError(T("Module entre 2 et 10^12."))
    g, h = g % p, h % p
    order = sp.n_order(g, p) if math.gcd(g, p) == 1 else None
    if order is None:
        return _discrete_log_walk(res, g, h, p)
    N = order
    mstep = math.isqrt(N - 1) + 1
    baby = {}
    v = 1
    for j in range(mstep):
        baby.setdefault(v, j)
        v = v * g % p
    factor = pow(g, -mstep, p)
    gamma, x, giants = h, None, []
    for i in range(mstep + 1):
        giants.append((i, gamma))
        if gamma in baby:
            x = i * mstep + baby[gamma]
            break
        gamma = gamma * factor % p
    res.interpretation(rf"{g}^x \equiv {h} \pmod{{{p}}}", f"{g}^x ≡ {h} (mod {p})")
    if x is None:
        res.add(T("Logarithme discret"), note(T("Aucune solution : %(h)s n'est pas une puissance de %(g)s modulo %(p)s.", h=h, g=g, p=p)), primary=True)
        return True
    res.add(T("Logarithme discret"), [item(latex=rf"x = {x}", text=f"x = {x}", caption=T("%(g)s^%(x)s ≡ %(h)s (mod %(p)s)", g=g, x=x, h=h, p=p)),
                                      item(latex=rf"x \equiv {x} \pmod{{{N}}}", text=f"x ≡ {x} (mod {N})", caption=T("toutes les solutions (%(n)s est l'ordre de %(g)s)", n=N, g=g))],
            primary=True)
    if mstep <= 40:
        bt = sorted(((j, val) for val, j in baby.items()), key=lambda u: u[0])
        b_wide = r"\begin{array}{c|" + "c" * len(bt) + "}" + "j & " + " & ".join(str(j) for j, _ in bt) + rf" \\ \hline {g}^j & " + " & ".join(str(v_) for _, v_ in bt) + r"\end{array}"
        b_it = item(latex=b_wide, text=pick(" ; ", "; ").join(f"{g}^{j} ≡ {v_}" for j, v_ in bt), caption=T("pas de bébé : g^j mod p pour j < m = %(m)s", m=mstep))
        b_it["narrow"] = r"\begin{array}{c|c}j & " + rf"{g}^j \\ \hline " + r" \\ ".join(f"{j} & {v_}" for j, v_ in bt) + r"\end{array}"
        g_it = item(latex=r",\ ".join(rf"\gamma_{{{i}}} = {gm}" for i, gm in giants), text=", ".join(f"γ{i} = {gm}" for i, gm in giants),
                    caption=T("pas de géant : γ(i+1) = γ(i) × g^(−m) mod p, avec g^(−m) ≡ %(f)s ; arrêt quand γ est dans la table", f=factor))
        res.add(T("Pas de bébé, pas de géant"), [b_it, g_it,
                                                 item(latex=rf"x = i\,m + j = {giants[-1][0]} \times {mstep} + {baby[giants[-1][1]]} = {x}",
                                                      text=f"x = i m + j = {giants[-1][0]} × {mstep} + {baby[giants[-1][1]]} = {x}")])
    res.add(T("Vérification"), item(latex=rf"{g}^{{{x}}} \bmod {p} = {pow(g, x, p)}", text=f"{g}^{x} mod {p} = {pow(g, x, p)}"))
    return True


def _miller_rabin(res, t, low):
    m = re.search(r"(\d+)", re.sub(r"miller[- ]rabin", " ", low))
    if not m:
        raise ParseError(T("Donnez l'entier à tester, par ex. « test de Miller-Rabin pour 561 »."))
    n = int(m.group(1))
    if n < 5 or n > 10**30:
        raise ParseError(T("Entier impair entre 5 et 10^30."))
    res.interpretation(rf"\text{{Miller-Rabin}} : n = {n}".replace(" :", pick(r"\ :", ":")), f"Miller-Rabin{colon()}n = {n}")
    if n % 2 == 0:
        res.add(T("Résultat"), note(T("%(n)s est pair : composé.", n=n)), primary=True)
        return True
    s, d = 0, n - 1
    while d % 2 == 0:
        s += 1
        d //= 2
    bases = [b_ for b_ in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37) if b_ < n - 1]
    rows, witness = [], None
    for a in bases:
        x = pow(a, d, n)
        seq = [x]
        ok = x in (1, n - 1)
        for _ in range(s - 1):
            if ok:
                break
            x = x * x % n
            seq.append(x)
            if x == n - 1:
                ok = True
        shown = ", ".join("−1" if v == n - 1 else str(v) for v in seq)
        rows.append(item(latex=rf"a = {a} :\ {shown.replace('−', '-')}".replace(" :", pick(r"\ :", ":")),
                         text=f"a = {a}{colon()}{shown}",
                         caption=T("a^d ≡ 1 ou −1 apparaît : test passé") if ok else T("ni 1 au départ ni −1 : %(a)s est un témoin, n est composé", a=a)))
        if not ok:
            witness = a
            break
    res.add(T("Résultat"), note(T("%(n)s est composé (%(a)s est un témoin de Miller).", n=n, a=witness) if witness else
                                T("%(n)s est premier (test déterministe avec les 12 premiers nombres premiers comme bases, valable pour n < 3,1 × 10^23).", n=n)
                                if n < 318665857834031151167461 else T("%(n)s est probablement premier.", n=n)), primary=True)
    res.add(T("Écriture de n − 1"), item(latex=rf"n - 1 = {n - 1} = 2^{{{s}}} \times {d}", text=f"n − 1 = {n - 1} = 2^{s} × {d}", caption=T("s = %(s)s, d = %(d)s impair", s=s, d=d)))
    res.add(T("Bases testées"), rows + [note(T("Pour chaque base a : on calcule a^d mod n puis on élève au carré jusqu'à s − 1 fois ; n passe le test si l'on obtient 1 d'emblée ou −1 en chemin."))])
    if witness and pow(2, n - 1, n) == 1:
        res.add(T("Remarque"), note(T("%(n)s passe pourtant le test de Fermat en base 2 (2^(n−1) ≡ 1) : Miller-Rabin démasque ce faux premier.", n=n)))
    return True


def _fermat_factor(res, t, low):
    m = re.search(r"(\d+)", low)
    if not m:
        raise ParseError(T("Donnez l'entier, par ex. « factorisation de Fermat de 5959 »."))
    n = int(m.group(1))
    if n < 3 or n > 10**24:
        raise ParseError(T("Entier impair entre 3 et 10^24."))
    res.interpretation(rf"\text{{{T('méthode de Fermat')}}} : n = {n}".replace(" :", pick(r"\ :", ":")), f"{T('méthode de Fermat')}{colon()}n = {n}")
    if n % 2 == 0:
        res.add(T("Résultat"), note(T("%(n)s est pair : la méthode de Fermat s'applique aux entiers impairs (%(n)s = 2 × %(h)s).", n=n, h=n // 2)), primary=True)
        return True
    a = math.isqrt(n)
    if a * a < n:
        a += 1
    rows = []
    for _ in range(2000):
        b2 = a * a - n
        b = math.isqrt(b2)
        square = b * b == b2
        if len(rows) < 12 or square:
            rows.append((a, b2, square, b))
        if square:
            break
        a += 1
    else:
        raise ParseError(T("Trop d'itérations : les facteurs de n sont trop éloignés de √n pour la méthode de Fermat."))
    p, q_ = a - b, a + b
    res.add(T("Factorisation"), item(latex=rf"{n} = {a}^2 - {b}^2 = ({a} - {b})({a} + {b}) = {p} \times {q_}", text=f"{n} = {a}² − {b}² = {p} × {q_}",
                                     caption=T("%(n)s est premier (seule factorisation triviale)", n=n) if p == 1 else None), primary=True)
    lines, sep = [], pick(r"\ :", ":")
    for a_, b2, sq, b_ in rows:
        lines.append(item(latex=rf"a = {a_}{sep}\ a^2 - n = {b2}" + (rf" = {b_}^2" if sq else r"\ (\text{" + T("pas un carré") + "})"),
                          text=f"a = {a_}{colon()}a² − n = {b2}" + (f" = {b_}²" if sq else f" ({T('pas un carré')})")))
    res.add(T("Étapes"), [note(T("On part de a = ⌈√n⌉ = %(a)s et on augmente a jusqu'à ce que a² − n soit un carré b² ; alors n = (a − b)(a + b).", a=rows[0][0]))] + lines)
    return True


def _pollard_rho(res, t, low):
    m = re.search(r"(\d+)", re.sub(r"\brho\b|ρ", " ", low))
    if not m:
        raise ParseError(T("Donnez l'entier, par ex. « algorithme rho de Pollard pour 8051 »."))
    n = int(m.group(1))
    if n < 4 or n > 10**30:
        raise ParseError(T("Entier composé entre 4 et 10^30."))
    res.interpretation(rf"\text{{{T('rho de Pollard')}}} : n = {n},\ f(x) = x^2 + 1,\ x_0 = 2".replace(" :", pick(r"\ :", ":")),
                       f"{T('rho de Pollard')}{colon()}n = {n}, f(x) = x² + 1, x0 = 2")
    if sp.isprime(n):
        res.add(T("Résultat"), note(T("%(n)s est premier : rien à factoriser.", n=n)), primary=True)
        return True
    for c in (1, 2, 3, 5):
        f = lambda v: (v * v + c) % n
        x = y = 2
        rows, dfound = [], 1
        for i in range(1, 100000):
            x, y = f(x), f(f(y))
            dfound = math.gcd(abs(x - y), n)
            if i <= 15:
                rows.append((i, x, y, dfound))
            if dfound != 1:
                break
        if 1 < dfound < n:
            break
    if not 1 < dfound < n:
        raise ParseError(T("Échec de la méthode pour cet entier."))
    lo, hi = sorted((dfound, n // dfound))
    res.add(T("Facteur trouvé"), item(latex=rf"{n} = {lo} \times {hi}", text=f"{n} = {lo} × {hi}",
                                      caption=T("facteur %(d)s trouvé à l'étape %(i)s", d=dfound, i=rows[-1][0] if rows else "?")), primary=True)
    hdr = r"\begin{array}{c|ccc}i & x_i & x_{2i} & \gcd(|x_i - x_{2i}|, n) \\ \hline "
    body = r" \\ ".join(f"{i} & {a} & {b} & {g_}" for i, a, b, g_ in rows)
    it = item(latex=hdr + body + r"\end{array}", text=pick(" ; ", "; ").join(f"i = {i}{colon()}x = {a}, y = {b}, pgcd = {g_}".replace("pgcd", pick("pgcd", "gcd")) for i, a, b, g_ in rows),
              caption=T("tortue x_i et lièvre x_(2i) (cycle de Floyd), avec f(x) = x² + %(c)s mod n", c=c))
    res.add(T("Suite"), it)
    res.add(T("Principe"), note(T("La suite x_(i+1) = f(x_i) mod n finit par boucler modulo un facteur premier p bien avant de boucler modulo n : "
                                  "pgcd(|x_i − x_(2i)|, n) révèle alors p.")))
    return True


def handle_cryptography(q, res):
    t = q.strip().rstrip(" ?.")
    low = _plain(t).lower().replace("’", "'")
    if re.search(r"\brot\s*-?13\b", low) or (re.search(r"\b(?:cesar|caesar)\b", low)
                                                and re.search(r"chiffr|cipher|crypt|\bcode\b|decod|encod|decalage|\bshift\b", low)):
        return _caesar(res, t, low)
    if re.search(r"\bvigenere\b", low):
        return _vigenere(res, t, low)
    if re.search(r"\b(?:chiffre(?:ment)?|code|cipher|encrypt(?:ion)?|decrypt(?:ion)?|dechiffre(?:ment|r)?|chiffrer)\s+(?:de\s+|of\s+)?(?:\w+\s+)?affine\b|\baffine\s+(?:cipher|encryption)\b", low):
        return _affine(res, t, low)
    if re.search(r"\b(?:chiffre(?:ment)?|code|cipher|encrypt(?:ion)?|dechiffre(?:ment|r)?)\s+(?:de\s+)?hill\b|\bhill\s+cipher\b", low):
        return _hill(res, t, low)
    if re.search(r"diffie[- ]hellman", low):
        return _diffie_hellman(res, t)
    if re.search(r"\bel\s*gamal\b", low):
        return _elgamal(res, t, low)
    if re.search(r"(?:logarithme|log)\s+discret|discrete\s+log", low) or re.search(r"\d+\s*\^\s*x\s*(?:≡|=)\s*\d+\s*\(?\s*mod", low):
        return _discrete_log(res, t, low)
    if re.search(r"miller[- ]rabin", low):
        return _miller_rabin(res, t, low)
    if re.search(r"factori[sz]ation\s+de\s+fermat|fermat(?:'s)?\s+factori[sz]ation", low) or \
            re.search(r"(?:methode\s+de\s+fermat|fermat(?:'s)?\s+method)\s+(?:pour\s+|de\s+|for\s+|on\s+|to\s+)?(?:n\s*=\s*)?\d", low):
        return _fermat_factor(res, t, low)
    if re.search(r"\brho\b.*\bpollard|pollard(?:'s)?\s+rho|pollard\s+ρ", low):
        return _pollard_rho(res, t, low)
    return False
