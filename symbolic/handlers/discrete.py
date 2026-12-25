"""Discrete mathematics: graphs given by their edges (spanning trees, Euler paths, colouring, degrees, adjacency matrix,
graphical sequences), inclusion-exclusion, the pigeonhole principle, words with a constraint, RSA, Hamming distance, Gray codes."""

from __future__ import annotations

import itertools
import math
import re

import sympy as sp

from ..i18n import T, pick
from ..parsing import ParseError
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
