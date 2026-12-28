"""Puzzles and recreational mathematics: sudoku, the N queens, magic and Latin squares, the Tower of Hanoi,
cryptarithms (SEND + MORE = MONEY), the Josephus problem and the 15-puzzle (and 8-puzzle)."""

from __future__ import annotations

import heapq
import re
from decimal import Decimal
from fractions import Fraction

from ..i18n import T, pick
from ..parsing import ParseError
from .common import Timeout, colon, item, note, sci, time_limit

_NUM_WORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
              "dix": 10, "onze": 11, "douze": 12, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_NUM = r"(\d+|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"


def _int(s):
    return int(s) if s.isdigit() else _NUM_WORDS[s.lower()]


def _sep():
    return pick(" ; ", "; ")


def _grid_tex(rows, bold=None, boxes=None):
    """A grid of cells (strings; "" for an empty cell) as an array with rules; ``bold`` marks cells to set in bold,
    ``boxes`` the size of the blocks separated by heavier rules (sudoku: 3)."""
    m = len(rows[0])
    if boxes:
        cols = "|" + "|".join("c" * boxes for _ in range(m // boxes)) + "|"
    else:
        cols = "|" + "c|" * m
    lines = []
    for r, row in enumerate(rows):
        cells = []
        for c, v in enumerate(row):
            if v == "":
                cells.append(r"\phantom{0}" if not boxes else r"\cdot")
            elif bold and bold[r][c]:
                cells.append(rf"\mathbf{{{v}}}")
            else:
                cells.append(str(v))
        rule = r" \\ \hline " if (not boxes or (r + 1) % boxes == 0) else r" \\ "
        lines.append(" & ".join(cells) + rule)
    return rf"\begin{{array}}{{{cols}}}\hline " + "".join(lines) + r"\end{array}"


def _grid_small(rows):
    """The same grid in a smallmatrix (narrow screens)."""
    return r"\begin{smallmatrix}" + r" \\ ".join(" & ".join(str(v) if v != "" else r"\cdot" for v in row) for row in rows) + \
        r"\end{smallmatrix}"


def _grid_item(rows, bold=None, boxes=None, caption=None, text=None):
    it = item(latex=_grid_tex(rows, bold, boxes), text=text or " / ".join(" ".join(str(v) if v != "" else "·" for v in row)
                                                                          for row in rows), caption=caption)
    if len(rows[0]) > 6:
        it["narrow"] = _grid_small(rows)
    return it


def _parse_matrix(s):
    """[[2,7,6],[9,5,1],[4,3,8]] or [2 7 6; 9 5 1; 4 3 8] -> list of rows of Fractions (None when absent)."""
    m = re.search(r"\[\s*\[.*\]\s*\]", s, re.S)
    if m:
        rows = re.findall(r"\[([^\[\]]*)\]", m.group(0))
    else:
        m = re.search(r"\[([^\[\]]*;[^\[\]]*)\]", s)
        if not m:
            return None
        rows = m.group(1).split(";")
    out = []
    for r in rows:
        vals = [v for v in re.split(r"[\s,]+", r.strip()) if v]
        try:
            out.append([Fraction(v) for v in vals])
        except ValueError:
            return None
    if not out or any(len(r) != len(out) for r in out):
        return None
    return out


def _fmt(v):
    v = Fraction(v)
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


def _big_sci(n, digits=6):
    """LaTeX and text of a (possibly huge) integer in scientific notation; no float, so 2^10000 does not overflow."""
    m, e = format(Decimal(n), f".{digits - 1}e").split("e")
    m = m.rstrip("0").rstrip(".")
    return rf"{m} \times 10^{{{int(e)}}}", f"{m} × 10^{int(e)}"


# ================================================================== sudoku

_ROWS = [[r * 9 + c for c in range(9)] for r in range(9)]
_COLS = [[r * 9 + c for r in range(9)] for c in range(9)]
_BOXES = [[(br + r) * 9 + bc + c for r in range(3) for c in range(3)] for br in (0, 3, 6) for bc in (0, 3, 6)]
_UNITS = _ROWS + _COLS + _BOXES
_PEERS = [sorted({j for u in _UNITS if i in u for j in u} - {i}) for i in range(81)]
_ALL = 0x3FE                                    # bits 1..9
_SUDOKU_GRIDS = 6670903752021072936960
_SUDOKU_ESSENTIAL = 5472730538


def _bits(mask):
    return [d for d in range(1, 10) if mask >> d & 1]


def _place(vals, cand, i, d):
    vals[i] = d
    cand[i] = 1 << d
    bit = ~(1 << d)
    for p in _PEERS[i]:
        cand[p] &= bit


def _propagate(vals, cand):
    """Naked and hidden singles until nothing changes; False on a contradiction."""
    changed = True
    while changed:
        changed = False
        for i in range(81):
            if not vals[i]:
                c = cand[i]
                if not c:
                    return False
                if c & (c - 1) == 0:
                    _place(vals, cand, i, c.bit_length() - 1)
                    changed = True
        for u in _UNITS:
            for d in range(1, 10):
                bit = 1 << d
                spots = [i for i in u if cand[i] & bit]
                if not spots:
                    return False
                if len(spots) == 1 and not vals[spots[0]]:
                    _place(vals, cand, spots[0], d)
                    changed = True
        for i in range(81):                     # a placed digit seen twice in a unit
            if vals[i] and any(vals[p] == vals[i] for p in _PEERS[i]):
                return False
    return True


def _sudoku_solve(grid, limit=2):
    """(solutions (at most ``limit``), cells filled by singles alone, number of guesses)."""
    vals, cand = [0] * 81, [_ALL] * 81
    for i, d in enumerate(grid):
        if d:
            if not cand[i] >> d & 1:
                return [], 0, 0
            _place(vals, cand, i, d)
    sols, stats = [], {"guesses": 0}
    if not _propagate(vals, cand):
        return [], 0, 0
    by_logic = sum(1 for v in vals if v) - sum(1 for d in grid if d)

    def search(vals, cand):
        if len(sols) >= limit:
            return
        empty = [i for i in range(81) if not vals[i]]
        if not empty:
            sols.append(vals[:])
            return
        i = min(empty, key=lambda j: bin(cand[j]).count("1"))
        for d in _bits(cand[i]):
            stats["guesses"] += 1
            v2, c2 = vals[:], cand[:]
            _place(v2, c2, i, d)
            if _propagate(v2, c2):
                search(v2, c2)
            if len(sols) >= limit:
                return

    search(vals, cand)
    return sols, by_logic, stats["guesses"]


def _unit_name(k):
    if k < 9:
        return T("ligne %(i)s", i=k + 1)
    if k < 18:
        return T("colonne %(i)s", i=k - 8)
    return T("région %(i)s", i=k - 17)


def _sudoku(q, low, res):
    if not re.search(r"\bsudokus?\b", low):
        return False
    if re.search(r"(?:nombre|number)\s+(?:de\s+|of\s+)(?:(?:grilles?|grids?)(?:\s+de|\s+of)?\s+)?(?:sudokus?|possible)|"
                 r"how\s+many\s+(?:possible\s+|valid\s+|different\s+)?sudoku|combien\s+(?:de\s+grilles|existe-t-il|de\s+sudokus|y\s+a-t-il)",
                 low) and not re.search(r"\d{9}", q):
        res.interpretation(T(r"\text{nombre de grilles de sudoku complètes}"), T("nombre de grilles de sudoku complètes"))
        lt, tt = sci(_SUDOKU_GRIDS, 4)
        res.add(T("Résultat"), item(latex=rf"{_SUDOKU_GRIDS} \approx {lt}", text=f"{_SUDOKU_GRIDS} ≈ {tt}",
                                    caption=T("grilles 9 × 9 valides (Felgenhauer et Jarvis, 2005)")), primary=True)
        res.add(T("À symétrie près"), item(latex=str(_SUDOKU_ESSENTIAL), text=str(_SUDOKU_ESSENTIAL),
                                           caption=T("grilles essentiellement différentes (Russell et Jarvis, 2006)")))
        res.add(T("Remarque"), note(T("Une grille à solution unique compte au moins 17 indices (McGuire, Tugemann et Civario, 2012).")))
        return True
    body = q[low.index("sudoku") + 6:]
    body = re.sub(r"^s?\s*(?:suivant|following|below|ci-dessous)?\s*:?", "", body)
    body = re.sub(r"\b9\s*[x×]\s*9\b", " ", body)
    cells = re.findall(r"[0-9._*]", body)
    if not cells:
        before = re.findall(r"[0-9._*]", re.sub(r"\b9\s*[x×]\s*9\b", " ", q[:low.index("sudoku")]))
        cells = before if len(before) == 81 else []
    if not cells:
        raise ParseError(T("Donnez la grille : 81 chiffres ligne par ligne, avec 0 ou . pour une case vide "
                           "(par ex. « sudoku 530070000600195000098000060800060003400803001700020006060000280000419005000080079 »)."))
    if len(cells) != 81:
        raise ParseError(T("La grille compte %(n)s cases au lieu de 81 (9 lignes de 9 ; 0 ou . pour une case vide).", n=len(cells)))
    grid = [int(c) if c.isdigit() else 0 for c in cells]
    for k, u in enumerate(_UNITS):
        seen = {}
        for i in u:
            d = grid[i]
            if d and d in seen:
                raise ParseError(T("Grille contradictoire : le %(d)s apparaît deux fois dans la %(u)s.", d=d, u=_unit_name(k)))
            seen[d] = i
    given = sum(1 for d in grid if d)
    res.interpretation(T(r"\text{sudoku, %(n)s cases données}", n=given), T("sudoku, %(n)s cases données", n=given))
    rows_in = [[str(grid[r * 9 + c]) if grid[r * 9 + c] else "" for c in range(9)] for r in range(9)]
    try:
        with time_limit(6):
            sols, by_logic, guesses = _sudoku_solve(grid)
    except Timeout:
        raise ParseError(T("Recherche trop longue pour cette grille.")) from None
    if not sols:
        res.add(T("Résultat"), note(T("Aucune solution : la grille est contradictoire.")), primary=True, warn=True)
        res.add(T("Grille de départ"), _grid_item(rows_in, boxes=3))
        return True
    sol = sols[0]
    bold = [[bool(grid[r * 9 + c]) for c in range(9)] for r in range(9)]
    rows = [[str(sol[r * 9 + c]) for c in range(9)] for r in range(9)]
    res.add(T("Solution"), _grid_item(rows, bold=bold, boxes=3, caption=T("en gras : les chiffres donnés"),
                                      text=" / ".join("".join(r) for r in rows)), primary=True)
    if len(sols) == 1:
        verdict = T("Solution unique.")
    else:
        verdict = T("Plusieurs solutions : la grille est mal posée (une seule est montrée).")
    res.add(T("Unicité"), note(verdict), warn=len(sols) > 1)
    empty = 81 - given
    if guesses == 0:
        level = T("Résolue par la seule logique : singletons nus et cachés, sans aucune hypothèse.")
    else:
        level = T("Singletons nus et cachés : %(a)s cases sur %(b)s avant toute hypothèse ; puis %(g)s essais (retours en arrière).",
                  a=by_logic, b=empty, g=guesses)
    res.add(T("Méthode"), note(level))
    if given < 17:
        res.add(T("Remarque"), note(T("Moins de 17 indices : la solution ne peut pas être unique (McGuire, Tugemann et Civario, 2012).")))
    res.add(T("Grille de départ"), _grid_item(rows_in, boxes=3))
    return True


# ================================================================== N queens

_QUEENS_ALL = [1, 0, 0, 2, 10, 4, 40, 92, 352, 724, 2680, 14200, 73712, 365596, 2279184, 14772512, 95815104, 666090624,
               4968057848, 39029188884, 314666222712, 2691008701644, 24233937684440, 227514171973736, 2207893435808352,
               22317699616364044, 234907967154122528]
_QUEENS_FUND = [1, 0, 0, 1, 2, 1, 6, 12, 46, 92, 341, 1787, 9233, 45752, 285053, 1846955, 11977939, 83263591, 621012754,
                4878666808, 39333324973, 336376244042, 3029242658210, 28439272956934, 275986683743434, 2789712466510289,
                29363495934315694]


def _queens_backtrack(n):
    """The first solution in column order (rows 0-based), or None."""
    pos = []

    def go(c, cols, d1, d2):
        if c == n:
            return True
        for r in range(n):
            if not (cols >> r & 1 or d1 >> (r + c) & 1 or d2 >> (r - c + n) & 1):
                pos.append(r)
                if go(c + 1, cols | 1 << r, d1 | 1 << (r + c), d2 | 1 << (r - c + n)):
                    return True
                pos.pop()
        return False

    return pos if go(0, 0, 0, 0) else None


def _queens_construct(n):
    """An explicit solution for n >= 4 (rows 0-based, by column)."""
    evens, odds = list(range(2, n + 1, 2)), list(range(1, n + 1, 2))
    if n % 6 == 2:
        odds = [3, 1] + [o for o in odds if o not in (1, 3, 5)] + [5]
    elif n % 6 == 3:
        evens = evens[1:] + [2]
        odds = odds[2:] + [1, 3]
    return [r - 1 for r in evens + odds]


def _queens(q, low, res):
    if not re.search(r"reines|dames|queens?", low):
        return False
    n = board = None
    pats_fr = [
        rf"^(?:(?:le\s+)?nombre\s+de\s+solutions\s+(?:du\s+|au\s+|pour\s+le\s+|de\s+)?)?(?:le\s+)?probl[eè]me\s+des\s+{_NUM}\s+(?:reines|dames)"
        r"(?:\s+sur\s+un\s+[ée]chiquier(?:\s+(?:de\s+)?(\d+)\s*[x×]\s*\d+)?)?$",
        rf"^(?:combien\s+(?:de\s+)?(?:fa[cç]ons|mani[eè]res|solutions)\s+(?:y\s+a-t-il\s+)?(?:de|pour)\s+|comment\s+)?(?:placer|disposer|poser)\s+"
        rf"{_NUM}\s+(?:reines|dames)\s+sur\s+un\s+[ée]chiquier(?:\s+(?:de\s+)?(\d+)\s*[x×]\s*\d+)?"
        r"(?:\s*,?\s+(?:sans\s+qu'?(?:elles|aucune)|de\s+sorte\s+qu|de\s+fa[cç]on\s+qu|pour\s+qu).*)?$",
        rf"^(?:les\s+)?{_NUM}\s+reines(?:\s+sur\s+un\s+[ée]chiquier(?:\s+(?:de\s+)?(\d+)\s*[x×]\s*\d+)?)?$",
    ]
    pats_en = [
        rf"^(?:(?:the\s+)?number\s+of\s+(?:solutions|ways)\s+(?:to|of|for|in)\s+)?(?:the\s+)?{_NUM}[- ]queens?(?:\s+(?:problem|puzzle))?"
        r"(?:\s+on\s+an?\s+(\d+)\s*[x×]\s*\d+\s+(?:chess)?board)?$",
        rf"^(?:how\s+many\s+(?:ways|solutions)\s+(?:are\s+there\s+)?(?:to|can\s+you|for)\s+|in\s+how\s+many\s+ways\s+can\s+(?:you|one|we)\s+|how\s+to\s+)?"
        rf"(?:place|put|arrange)\s+{_NUM}\s+queens\s+on\s+an?\s+(?:(\d+)\s*[x×]\s*\d+\s+)?(?:chess)?board"
        r"(?:\s*,?\s+(?:so\s+that|such\s+that|without|with\s+no|where\s+no).*)?$",
    ]
    for p in pats_fr + pats_en:
        m = re.match(p, low)
        if m:
            n = _int(m.group(1))
            board = int(m.group(2)) if m.group(2) else None
            break
    generic = re.match(r"^(?:le\s+)?probl[eè]me\s+des\s+n\s+(?:reines|dames)$|^(?:the\s+)?n[- ]queens?(?:\s+(?:problem|puzzle))?$", low)
    if not m and not generic:
        return False
    if generic:
        res.interpretation(T(r"\text{problème des n reines}"), T("problème des n reines"))
        rows = [(k, _QUEENS_ALL[k - 1], _QUEENS_FUND[k - 1]) for k in range(1, 13)]
        res.add(T("Nombre de solutions"), item(
            latex=r"\begin{array}{r|r|r} n & \text{" + T("solutions") + r"} & \text{" + T("à symétrie près") + r"} \\ \hline " +
            r" \\ ".join(f"{a} & {b} & {c}" for a, b, c in rows) + r"\end{array}",
            text=_sep().join(f"{a}{colon()}{b} ({c})" for a, b, c in rows)), primary=True)
        res.add(T("Problème"), note(T("Placer n reines sur un échiquier n × n sans que deux d'entre elles se menacent "
                                      "(même ligne, même colonne ou même diagonale). Il y a une solution pour tout n ≥ 4.")))
        return True
    if board and board != n:
        return False
    if not 1 <= n <= 1000:
        raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=1000))
    res.interpretation(T(r"\text{%(n)s reines sur un échiquier %(n)s × %(n)s}", n=n), T("%(n)s reines sur un échiquier %(n)s × %(n)s", n=n))
    if n <= len(_QUEENS_ALL):
        total, fund = _QUEENS_ALL[n - 1], _QUEENS_FUND[n - 1]
        res.add(T("Nombre de solutions"), item(latex=str(total), text=str(total),
                                               caption=T("dont %(f)s à rotation et symétrie près", f=fund)), primary=True)
    else:
        res.add(T("Nombre de solutions"), note(T("Inconnu : le dénombrement exact n'est connu que jusqu'à n = 27.")), primary=True)
    sol = None
    if n in (2, 3):
        res.add(T("Remarque"), note(T("Aucune solution pour n = 2 ou 3.")))
    elif n == 1:
        sol = [0]
    else:
        sol = _queens_backtrack(n) if n <= 12 else _queens_construct(n)
    if sol:
        if n <= 16:
            rows = [["♛" if sol[c] == r else "" for c in range(n)] for r in range(n - 1, -1, -1)]
            cells = [[r"\text{♛}" if v else "" for v in row] for row in rows]
            it = item(latex=_grid_tex(cells), text=" ".join(str(r + 1) for r in sol), caption=T("ligne de chaque reine, colonne par colonne"))
            if n > 6:
                it["narrow"] = _grid_small(cells)
            res.add(T("Une solution"), it)
        elif n <= 60:
            res.add(T("Une solution"), note(T("Ligne de chaque reine, colonne par colonne : %(l)s", l=" ".join(str(r + 1) for r in sol))))
        if n <= 12:
            chess = ", ".join(f"{chr(97 + c)}{r + 1}" for c, r in enumerate(sol))
            res.add(T("Notation échiquéenne"), note(chess))
    res.add(T("Règle"), note(T("Deux reines se menacent sur une même ligne, une même colonne ou une même diagonale.")))
    return True


# ================================================================== magic squares

def _siamese(n):
    sq = [[0] * n for _ in range(n)]
    r, c = 0, n // 2
    for k in range(1, n * n + 1):
        sq[r][c] = k
        nr, nc = (r - 1) % n, (c + 1) % n
        if sq[nr][nc]:
            nr, nc = (r + 1) % n, c
        r, c = nr, nc
    return sq


def _doubly_even(n):
    sq = [[r * n + c + 1 for c in range(n)] for r in range(n)]
    for r in range(n):
        for c in range(n):
            if (r % 4 == c % 4) or ((r % 4) + (c % 4) == 3):
                sq[r][c] = n * n + 1 - sq[r][c]
    return sq


def _strachey(n):
    m, k = n // 2, (n - 2) // 4
    a = _siamese(m)
    sq = [[0] * n for _ in range(n)]
    for r in range(m):
        for c in range(m):
            v = a[r][c]
            sq[r][c] = v                         # A, top left
            sq[r + m][c + m] = v + m * m         # B, bottom right
            sq[r][c + m] = v + 2 * m * m         # C, top right
            sq[r + m][c] = v + 3 * m * m         # D, bottom left
    mid = m // 2
    for r in range(m):
        cols = list(range(1, k + 1)) if r == mid else list(range(k))
        for c in cols:
            sq[r][c], sq[r + m][c] = sq[r + m][c], sq[r][c]
        for c in range(n - k + 1, n):
            sq[r][c], sq[r + m][c] = sq[r + m][c], sq[r][c]
    return sq


def _magic_build(n):
    if n == 1:
        return [[1]], T("trivial")
    if n % 2:
        return _siamese(n), T("méthode siamoise (de La Loubère)")
    if n % 4 == 0:
        return _doubly_even(n), T("méthode des diagonales (ordre multiple de 4)")
    return _strachey(n), T("méthode de Strachey (ordre pair non multiple de 4)")


def _magic_sums(sq):
    n = len(sq)
    rows = [sum(r) for r in sq]
    cols = [sum(sq[r][c] for r in range(n)) for c in range(n)]
    d1 = sum(sq[i][i] for i in range(n))
    d2 = sum(sq[i][n - 1 - i] for i in range(n))
    return rows, cols, d1, d2


def _sums_text(vals):
    if len(vals) == 1:
        return _fmt(vals[0])
    if len(set(vals)) == 1:
        return T("toutes égales à %(v)s", v=_fmt(vals[0]))
    return ", ".join(_fmt(v) for v in vals)


def _magic(q, low, res):
    cue = re.search(r"carr[eé]s?\s+magiques?|magic\s+squares?|constante\s+magique|somme\s+magique|magic\s+(?:constant|sum)", low)
    if not cue:
        return False
    mat = _parse_matrix(q)
    if mat is not None:
        n = len(mat)
        rows, cols, d1, d2 = _magic_sums(mat)
        target = rows[0]
        semi = all(v == target for v in rows + cols)
        magic = semi and d1 == target and d2 == target
        normal = sorted(v for r in mat for v in r) == list(range(1, n * n + 1))
        res.interpretation(T(r"\text{carré magique ? matrice %(n)s × %(n)s}", n=n), T("carré magique ? matrice %(n)s × %(n)s", n=n))
        if magic:
            verdict = (T("Oui : carré magique normal d'ordre %(n)s, de constante %(m)s.", n=n, m=_fmt(target)) if normal else
                       T("Oui : carré magique d'ordre %(n)s, de constante %(m)s (pas normal : ses nombres ne sont pas 1 à %(nn)s).",
                         n=n, m=_fmt(target), nn=n * n))
        elif semi:
            verdict = T("Non : semi-magique seulement (lignes et colonnes de somme %(m)s, mais pas les diagonales).", m=_fmt(target))
        else:
            verdict = T("Non : les sommes ne sont pas toutes égales.")
        res.add(T("Résultat"), note(verdict), primary=True)
        pairs = [(T("Lignes"), rows), (T("Colonnes"), cols), (T("Diagonale"), [d1]), (T("Antidiagonale"), [d2])]
        res.add(T("Sommes"), item(
            latex=r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{a}}} & \text{{{_sums_text(v)}}}" for a, v in pairs) + r"\end{array}",
            text=_sep().join(f"{a}{colon()}{_sums_text(v)}" for a, v in pairs)))
        if magic and n >= 3:
            extra = []
            if all(mat[r][c] + mat[n - 1 - r][n - 1 - c] == mat[0][0] + mat[n - 1][n - 1] for r in range(n) for c in range(n)):
                extra.append(T("associatif : deux cases symétriques par rapport au centre ont toujours la même somme"))
            if n >= 4 and all(sum(mat[i][(i + s) % n] for i in range(n)) == target and
                              sum(mat[i][(s - i) % n] for i in range(n)) == target for s in range(n)):
                extra.append(T("panmagique : les diagonales brisées ont aussi la somme magique"))
            if extra:
                res.add(T("Propriétés"), note(_sep().join(extra)))
        if normal:
            res.add(T("Constante magique"), item(latex=rf"\frac{{n(n^2 + 1)}}{{2}} = \frac{{{n}\,({n * n} + 1)}}{{2}} = {n * (n * n + 1) // 2}",
                                                 text=f"n(n² + 1)/2 = {n * (n * n + 1) // 2}"))
        return True
    m = re.search(r"(?:d'ordre|of\s+order|order|de\s+taille|of\s+size|size|de\s+c[oô]t[eé])\s*(?:n\s*=\s*)?(\d+)|(\d+)\s*[x×]\s*(\d+)|\bn\s*=\s*(\d+)|"
                  r"(?:carr[eé]\s+magique|magic\s+square|constante\s+magique|magic\s+constant)\s+(?:de\s+|of\s+)?(\d+)(?!\s*[x×])", low)
    if not m:
        if re.fullmatch(r"(?:un\s+|le\s+|a\s+|the\s+)?(?:carr[eé]\s+magique|magic\s+square)", low.strip()):
            n = 3
        else:
            return False
    else:
        if m.group(2) and m.group(3) and m.group(2) != m.group(3):
            raise ParseError(T("Un carré magique a autant de lignes que de colonnes."))
        n = int(m.group(1) or m.group(2) or m.group(4) or m.group(5))
    if not 1 <= n <= 1000:
        raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=1000))
    const = n * (n * n + 1) // 2
    const_item = item(latex=rf"M = \frac{{n(n^2 + 1)}}{{2}} = \frac{{{n}\,({n * n} + 1)}}{{2}} = {const}", text=f"M = n(n² + 1)/2 = {const}",
                      caption=T("somme de chaque ligne, colonne et diagonale avec les nombres 1 à %(nn)s", nn=n * n))
    only_constant = re.search(r"constante|somme\s+magique|constant|magic\s+sum", low)
    if only_constant:
        res.interpretation(T(r"\text{constante magique d'ordre %(n)s}", n=n), T("constante magique d'ordre %(n)s", n=n))
        res.add(T("Constante magique"), const_item, primary=True)
        return True
    res.interpretation(T(r"\text{carré magique d'ordre %(n)s}", n=n), T("carré magique d'ordre %(n)s", n=n))
    if n == 2:
        res.add(T("Résultat"), note(T("Aucun carré magique normal d'ordre 2 : a + b = a + c forcerait b = c.")), primary=True)
        res.add(T("Constante magique"), const_item)
        return True
    sq, method = _magic_build(n) if n <= 50 else (None, _magic_build(3 if n % 2 else 4 if n % 4 == 0 else 6)[1])
    if n <= 12:
        res.add(T("Carré magique"), _grid_item([[str(v) for v in r] for r in sq], text=" / ".join(" ".join(str(v) for v in r) for r in sq),
                                               caption=T("construit par la %(m)s", m=method) if n > 1 else None), primary=True)
        res.add(T("Constante magique"), const_item)
    else:
        res.add(T("Constante magique"), const_item, primary=True)
        res.add(T("Construction"), note(T("Par la %(m)s (carré trop grand pour être affiché).", m=method)))
    if n >= 3:
        if n % 2:
            how = T("On place 1 au milieu de la ligne du haut, puis chaque nombre suivant une case en haut à droite (en repassant "
                    "de l'autre côté si l'on sort du carré) ; si cette case est déjà prise, on descend d'une case.")
        elif n % 4 == 0:
            how = T("On écrit 1 à n² dans l'ordre, ligne par ligne, puis on remplace chaque nombre x situé sur une diagonale "
                    "d'un bloc 4 × 4 par n² + 1 − x.")
        else:
            how = T("On découpe le carré en quatre carrés d'ordre m = n/2, remplis par la méthode siamoise en ajoutant 0 (en haut à gauche), "
                    "m² (en bas à droite), 2m² (en haut à droite) et 3m² (en bas à gauche) ; puis on échange entre les deux moitiés "
                    "les k = (n − 2)/4 premières colonnes (décalées d'une case sur la ligne du milieu) et les k − 1 dernières.")
        res.add(T("Méthode"), note(how))
        if sq and all(v == const for v in sum(map(list, _magic_sums(sq)[:2]), []) + list(_magic_sums(sq)[2:])):
            res.add(T("Vérification"), note(T("Les %(n)s lignes, les %(n)s colonnes et les 2 diagonales ont pour somme %(m)s.", n=n, m=const)))
    return True


# ================================================================== Latin squares

_LATIN_REDUCED = [1, 1, 1, 4, 56, 9408, 16942080, 535281401856, 377597570964258816, 7580721483160132811489280,
                  5363937773277371298119673540771840]


def _fact(n):
    out = 1
    for k in range(2, n + 1):
        out *= k
    return out


def _latin(q, low, res):
    if not re.search(r"carr[eé]s?\s+latins?|latin\s+squares?", low):
        return False
    mat = _parse_matrix(q)
    if mat is not None:
        n = len(mat)
        symbols = set(mat[0])
        ok = len(symbols) == n and all(set(r) == symbols for r in mat) and all({mat[r][c] for r in range(n)} == symbols for c in range(n))
        res.interpretation(T(r"\text{carré latin ? matrice %(n)s × %(n)s}", n=n), T("carré latin ? matrice %(n)s × %(n)s", n=n))
        res.add(T("Résultat"), note(T("Oui : chaque symbole apparaît une fois par ligne et une fois par colonne.") if ok else
                                    T("Non : un symbole manque ou se répète dans une ligne ou une colonne.")), primary=True)
        return True
    m = re.search(r"(?:d'ordre|of\s+order|order|de\s+taille|of\s+size|size)\s*(?:n\s*=\s*)?(\d+)|(\d+)\s*[x×]\s*(\d+)|\bn\s*=\s*(\d+)", low)
    if m:
        n = int(m.group(1) or m.group(2) or m.group(4))
    elif re.fullmatch(r"(?:un\s+|le\s+|les\s+|a\s+|the\s+)?(?:carr[eé]s?\s+latins?|latin\s+squares?)", low):
        n = 4                                   # an example
    else:
        return False
    if not 1 <= n <= 1000:
        raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=1000))
    count_only = re.search(r"nombre|combien|number|how\s+many", low)
    res.interpretation(T(r"\text{carrés latins d'ordre %(n)s}", n=n), T("carrés latins d'ordre %(n)s", n=n))
    if n <= len(_LATIN_REDUCED):
        total = _fact(n) * _fact(n - 1) * _LATIN_REDUCED[n - 1]
        lt, tt = sci(total, 6)
        res.add(T("Nombre de carrés latins"), item(latex=str(total) + (rf" \approx {lt}" if total >= 10 ** 6 else ""),
                                                   text=str(total) + (f" ≈ {tt}" if total >= 10 ** 6 else ""),
                                                   caption=T("dont %(r)s réduits (première ligne et première colonne dans l'ordre)",
                                                             r=_LATIN_REDUCED[n - 1])), primary=bool(count_only))
    elif count_only:
        res.add(T("Nombre de carrés latins"), note(T("Inconnu : le dénombrement exact n'est connu que jusqu'à n = 11.")), primary=True)
    if n <= 12:
        sq = [[str((r + c) % n + 1) for c in range(n)] for r in range(n)]
        res.add(T("Un carré latin"), _grid_item(sq, caption=T("construction cyclique : chaque ligne décale la précédente d'un cran")),
                primary=not count_only)
    elif not count_only:
        res.add(T("Un carré latin"), item(latex=r"a_{ij} = \big((i + j) \bmod n\big) + 1", text="a(i, j) = ((i + j) mod n) + 1",
                                          caption=T("construction cyclique, lignes et colonnes numérotées de 0 à n − 1")), primary=True)
    res.add(T("Définition"), note(T("Grille n × n remplie de n symboles, chacun une fois par ligne et une fois par colonne.")))
    return True


# ================================================================== Tower of Hanoi

def _hanoi_moves(n, a="A", b="B", c="C"):
    out = []

    def go(k, src, via, dst):
        if k == 0:
            return
        go(k - 1, src, dst, via)
        out.append((k, src, dst))
        go(k - 1, via, src, dst)

    go(n, a, b, c)
    return out


def _duration(seconds):
    s = int(seconds)
    if s < 60:
        return T("%(s)s s", s=s)
    if s < 3600:
        return T("%(m)s min %(s)s s", m=s // 60, s=s % 60)
    if s < 86400:
        return T("%(h)s h %(m)s min", h=s // 3600, m=s % 3600 // 60)
    if s < 31557600:
        return T("%(d)s jours", d=s // 86400)
    years = s // 31557600
    if years < 10 ** 6:
        return T("%(y)s ans", y=f"{years:,}".replace(",", pick(" ", ",")))
    return T("%(y)s ans", y=_big_sci(years, 3)[1])


def _hanoi(q, low, res):
    if not re.search(r"tours?\s+de\s+hano[iï]|towers?\s+of\s+hanoi|hanoi\s+towers?|tower\s+of\s+hanoi", low):
        return False
    if re.search(r"piquets|pegs|tiges|rods", low) and not re.search(r"\b3\s+(?:piquets|pegs|tiges|rods)|trois\s+(?:piquets|tiges)|three\s+(?:pegs|rods)", low):
        return False
    m = (re.search(rf"{_NUM}\s+(?:disques?|disks?|discs?|anneaux|rings)", low) or re.search(r"\bn\s*=\s*(\d+)", low)
         or re.search(rf"(?:avec|with|à|for|pour)\s+{_NUM}\b", low))
    res.interpretation(T(r"\text{tours de Hanoï}") if not m else T(r"\text{tours de Hanoï à %(n)s disques}", n=_int(m.group(1))),
                       T("tours de Hanoï") if not m else T("tours de Hanoï à %(n)s disques", n=_int(m.group(1))))
    rec = item(latex=r"H(n) = 2\,H(n - 1) + 1,\quad H(1) = 1 \;\Rightarrow\; H(n) = 2^n - 1",
               text="H(n) = 2 H(n − 1) + 1, H(1) = 1 ⇒ H(n) = 2^n − 1",
               caption=T("pour déplacer n disques : les n − 1 du dessus sur le piquet intermédiaire, le grand disque, puis les n − 1 par-dessus"))
    if not m:
        rows = [(k, 2 ** k - 1) for k in range(1, 11)]
        res.add(T("Nombre minimal de déplacements"), item(latex=r"H(n) = 2^n - 1", text="H(n) = 2^n − 1"), primary=True)
        res.add(T("Récurrence"), rec)
        res.add(T("Valeurs"), item(latex=r"\begin{array}{r|r} n & H(n) \\ \hline " + r" \\ ".join(f"{a} & {b}" for a, b in rows) + r"\end{array}",
                                   text=_sep().join(f"H({a}) = {b}" for a, b in rows)))
        return True
    n = _int(m.group(1))
    if not 1 <= n <= 10000:
        raise ParseError(T("Un entier entre %(a)s et %(b)s est attendu.", a=1, b=10000))
    h = 2 ** n - 1
    if n <= 64:
        res.add(T("Nombre minimal de déplacements"), item(latex=rf"2^{{{n}}} - 1 = {h}", text=f"2^{n} − 1 = {h}"), primary=True)
    else:
        lt, tt = _big_sci(h)
        res.add(T("Nombre minimal de déplacements"), item(latex=rf"2^{{{n}}} - 1 \approx {lt}", text=f"2^{n} − 1 ≈ {tt}"), primary=True)
    res.add(T("Récurrence"), rec)
    if n <= 6:
        moves = _hanoi_moves(n)
        res.add(T("Déplacements"), note(_sep().join(T("%(i)s. disque %(k)s : %(a)s → %(b)s", i=i, k=k, a=a, b=b)
                                                    for i, (k, a, b) in enumerate(moves, 1))))
        res.add(T("Piquets"), note(T("A : départ, B : intermédiaire, C : arrivée ; le disque 1 est le plus petit.")))
    res.add(T("Durée"), note(T("À un déplacement par seconde : %(d)s.", d=_duration(h))))
    if n <= 20:
        res.add(T("Remarque"), note(T("Le disque k bouge 2^(n − k) fois : le plus petit un coup sur deux, toujours dans le même sens de rotation.")))
    return True


# ================================================================== cryptarithms

_CRYPTO_CUE = (r"^(?:(?:r[ée]soudre|r[ée]solution\s+de|solve|solution\s+(?:of|to)|solutions?\s+(?:du|de))\s+)?(?:le\s+|la\s+|the\s+|this\s+|ce\s+)?"
               r"(?:cryptarithmes?|cryptarithms?|alpham[ée]tiques?|alphametics?|cryptarithmetic(?:\s+puzzle)?|word\s+(?:sum|addition)|"
               r"addition\s+(?:cod[ée]e|de\s+mots))\s*:?\s*")
_OP = r"\s*([+\-−×*x])\s*"


def _crypto_parse(text, keyword):
    """'SEND + MORE = MONEY' -> ([(sign, [words])...] for each side), or None."""
    s = text.strip()
    if not keyword:
        if not re.fullmatch(r"[A-Z]+(?:\s*[+\-−×*]\s*[A-Z]+)+\s*=\s*[A-Z]+", s):
            return None
    else:
        s = s.upper()
        if not re.fullmatch(r"[A-Z0-9]+(?:\s*[+\-−×*X]\s*[A-Z0-9]+)*\s*=\s*[A-Z0-9]+(?:\s*[+\-−×*X]\s*[A-Z0-9]+)*", s.replace(" X ", " × ")) \
                or not re.search(r"[A-Z]", s.replace(" X ", " × ")):          # ABC + ABC = 246: numbers are constants
            return None
        s = re.sub(r"(?<=[A-Z])\s+X\s+(?=[A-Z])", " × ", s)
    sides = s.split("=")
    out = []
    for side in sides:
        tokens = re.findall(r"[A-Z0-9]+|[+\-−×*]", side)
        terms, sign, cur = [], 1, []
        for t in tokens:
            if t in "+-−":
                terms.append((sign, cur))
                sign, cur = (1 if t == "+" else -1), []
            elif t in "×*":
                continue
            else:
                cur.append(t)
        terms.append((sign, cur))
        out.append(terms)
    return out


def _crypto_solve(lhs, rhs, limit=50):
    words = [w for side in (lhs, rhs) for _, ws in side for w in ws]
    order = []
    maxlen = max(len(w) for w in words)
    checkpoints = {}
    for k in range(maxlen):
        for w in words:
            if k < len(w) and w[-1 - k] not in order and not w[-1 - k].isdigit():
                order.append(w[-1 - k])
        checkpoints.setdefault(len(order), []).append(k + 1)
    leading = {w[0] for w in words if len(w) > 1 and not w[0].isdigit()}
    digit = {}
    sols = []

    def value(w, kdig):
        v, p = 0, 1
        for i, ch in enumerate(reversed(w)):
            if i >= kdig:
                break
            v += (int(ch) if ch.isdigit() else digit[ch]) * p
            p *= 10
        return v

    def side_val(side, kdig):
        tot = 0
        for sign, ws in side:
            prod = 1
            for w in ws:
                prod *= value(w, kdig)
            tot += sign * prod
        return tot

    def ok(kdig):
        mod = 10 ** kdig
        return (side_val(lhs, kdig) - side_val(rhs, kdig)) % mod == 0

    used = [False] * 10

    def go(i):
        if len(sols) >= limit:
            return
        if i == len(order):
            if side_val(lhs, maxlen + 1) == side_val(rhs, maxlen + 1):
                sols.append(dict(digit))
            return
        ch = order[i]
        for d in range(10):
            if used[d] or (d == 0 and ch in leading):
                continue
            digit[ch] = d
            used[d] = True
            if all(ok(k) for k in checkpoints.get(i + 1, [])):
                go(i + 1)
            used[d] = False
            del digit[ch]

    go(0)
    return sols, order


def _crypto_number(w, sol):
    return "".join(c if c.isdigit() else str(sol[c]) for c in w)


def _crypto_side(side, sol, as_tex):
    parts = []
    for k, (sign, ws) in enumerate(side):
        prod = (r" \times " if as_tex else " × ").join(_crypto_number(w, sol) if sol else w for w in ws)
        if k == 0:
            parts.append(("-" if as_tex else "−") + prod if sign < 0 else prod)
        else:
            parts.append(("- " if as_tex else "− ") + prod if sign < 0 else "+ " + prod)
    return " ".join(parts)


def _cryptarithm(q, low, res):
    m = re.match(_CRYPTO_CUE, q, re.I)
    keyword = bool(m and m.group(0).strip())
    body = q[m.end():] if keyword else q
    parsed = _crypto_parse(body, keyword)
    if not parsed:
        return False
    lhs, rhs = parsed
    words = [w for side in (lhs, rhs) for _, ws in side for w in ws]
    letters = sorted(set("".join(words)) - set("0123456789"))
    if not keyword:
        if len(letters) < 5 or not any(len(w) >= 3 for w in words) or any(len(w) < 2 for w in words):
            return False                         # AB + BC = AC (vectors), NA + CL = NACL
    if len(letters) > 10:
        raise ParseError(T("Plus de 10 lettres différentes : impossible avec 10 chiffres."))
    eq_txt = f"{_crypto_side(lhs, None, False)} = {_crypto_side(rhs, None, False)}"
    res.interpretation(T(r"\text{cryptarithme : %(e)s}", e=eq_txt), T("cryptarithme : %(e)s", e=eq_txt))
    try:
        with time_limit(8):
            sols, _ = _crypto_solve(lhs, rhs)
    except Timeout:
        raise ParseError(T("Recherche trop longue pour ce cryptarithme.")) from None
    if not sols:
        res.add(T("Résultat"), note(T("Aucune solution (chiffres distincts pour des lettres distinctes, pas de zéro en tête).")),
                primary=True, warn=True)
        return True
    sol = sols[0]
    first = [ch for ch in dict.fromkeys("".join(words)) if not ch.isdigit()]
    res.add(T("Solution") if len(sols) == 1 else T("Une solution"),
            item(latex=f"{_crypto_side(lhs, sol, True)} = {_crypto_side(rhs, sol, True)}",
                 text=f"{_crypto_side(lhs, sol, False)} = {_crypto_side(rhs, sol, False)}"), primary=True)
    def letters_tex(groups):
        width = max(len(g) for g in groups)
        rows = [" & ".join(rf"\mathrm{{{c}}}" for c in g) + r" \\ \hline " + " & ".join(str(sol[c]) for c in g) for g in groups]
        return r"\begin{array}{" + "c" * width + "}" + r" \\[1ex] ".join(rows) + r"\end{array}"

    letters = item(latex=letters_tex([first]), text=", ".join(f"{c} = {sol[c]}" for c in first))
    if len(first) > 7:
        half = (len(first) + 1) // 2
        letters["narrow"] = letters_tex([first[:half], first[half:]])
    res.add(T("Lettres"), letters)
    if len(lhs) >= 2 and all(s > 0 and len(ws) == 1 for s, ws in lhs) and len(rhs) == 1 and len(rhs[0][1]) == 1:
        nums = [_crypto_number(ws[0], sol) for _, ws in lhs]
        total = _crypto_number(rhs[0][1][0], sol)
        lines = [" & " + nums[0]] + ["+ & " + x for x in nums[1:]]
        res.add(T("Addition posée"), item(latex=r"\begin{array}{cr}" + r" \\ ".join(lines) + r" \\ \hline & " + total + r"\end{array}",
                                          text=" + ".join(nums) + " = " + total))
    if len(sols) == 1:
        res.add(T("Unicité"), note(T("Solution unique.")))
    else:
        shown = sols[:10]
        more = T("au moins %(n)s solutions", n=len(sols)) if len(sols) >= 50 else T("%(n)s solutions", n=len(sols))
        res.add(T("Solutions"), [item(latex=f"{_crypto_side(lhs, s_, True)} = {_crypto_side(rhs, s_, True)}",
                                      text=f"{_crypto_side(lhs, s_, False)} = {_crypto_side(rhs, s_, False)}") for s_ in shown] +
                [note(more + (T(" (10 premières montrées)") if len(sols) > 10 else ""))])
    res.add(T("Règles"), note(T("Chaque lettre code un chiffre, deux lettres différentes des chiffres différents, et aucun nombre ne commence par 0.")))
    return True


# ================================================================== Josephus problem

def _josephus_fast(n, k):
    """0-based survivor in O(k log n) steps (the classic recursion, unrolled with an explicit stack)."""
    if k == 1:
        return n - 1
    stack = []
    while n > 1:
        stack.append(n)
        n = n - 1 if k > n else n - n // k
    r = 0
    while stack:
        m = stack.pop()
        if k > m:
            r = (r + k) % m
        else:
            r -= m % k
            r = r + m if r < 0 else r + r // (k - 1)
    return r


def _josephus(q, low, res):
    if not re.search(r"jos[eéè]phe|josephus|flavius", low):
        return False
    n = k = None
    m = re.search(r"\bj\s*\(\s*(\d+)\s*[,;]\s*(\d+)\s*\)", low)
    if m:
        n, k = int(m.group(1)), int(m.group(2))
    else:
        mn = (re.search(r"\bn\s*=\s*(\d+)", low) or
              re.search(r"(\d+)\s*(?:personnes|soldats|prisonniers|joueurs|enfants|people|persons|soldiers|prisoners|players|children|men|hommes)", low))
        mk = (re.search(r"\bk\s*=\s*(\d+)", low) or
              re.search(r"(?:une?\s+(?:personne\s+)?sur|tous\s+les|toutes\s+les|every|chaque)\s+(\d+)(?:e|ème|th|rd|nd|st)?\b", low) or
              re.search(r"(?:pas|step|skip|saut)\s+(?:de\s+|of\s+)?(\d+)", low))
        nums = [int(x) for x in re.findall(r"\d+", low)]
        if mn:
            n = int(mn.group(1))
        if mk:
            k = int(mk.group(1))
        if n is None and nums:
            n = nums[0]
        if k is None and n is not None and len(nums) >= 2 and not mk:
            rest = [x for x in nums if x != n] or nums[1:]
            k = rest[0] if rest else None
    if n is None:
        res.interpretation(T(r"\text{problème de Josèphe}"), T("problème de Josèphe"))
        res.add(T("Récurrence"), item(latex=r"J(1, k) = 1,\quad J(n, k) = \big((J(n - 1, k) + k - 1) \bmod n\big) + 1",
                                      text="J(1, k) = 1, J(n, k) = ((J(n − 1, k) + k − 1) mod n) + 1"), primary=True)
        res.add(T("Problème"), note(T("n personnes en cercle ; on élimine une personne sur k jusqu'à ce qu'il n'en reste qu'une. "
                                      "J(n, k) est la place du survivant (par ex. J(41, 3) = 31).")))
        return True
    default_k = k is None
    if default_k:
        k = 2
    if not (1 <= n <= 10 ** 12 and 1 <= k <= 10 ** 4):
        raise ParseError(T("Valeurs hors limites (n ≤ 10^12, k ≤ 10^4)."))
    res.interpretation(T(r"\text{problème de Josèphe : n = %(n)s personnes, une sur k = %(k)s éliminée}", n=n, k=k),
                       T("problème de Josèphe : n = %(n)s personnes, une sur k = %(k)s éliminée", n=n, k=k))
    if k == 2:
        p = 1 << (n.bit_length() - 1)
        surv = 2 * (n - p) + 1
    elif n <= 10 ** 6:
        r = 0
        for i in range(2, n + 1):
            r = (r + k) % i
        surv = r + 1
    else:
        surv = _josephus_fast(n, k) + 1
    res.add(T("Survivant"), item(latex=rf"J({n}, {k}) = {surv}", text=f"J({n}, {k}) = {surv}",
                                 caption=T("place du survivant, en numérotant de 1 à n à partir de la première personne comptée")),
            primary=True)
    if default_k:
        res.add(T("Hypothèse"), note(T("k = 2 par défaut : une personne sur deux est éliminée.")))
    if k == 2:
        L = n - p
        res.add(T("Formule"), item(latex=rf"n = 2^{{{p.bit_length() - 1}}} + {L} \;\Rightarrow\; J(n, 2) = 2 \times {L} + 1 = {surv}",
                                   text=f"n = 2^{p.bit_length() - 1} + {L} ⇒ J(n, 2) = 2 × {L} + 1 = {surv}",
                                   caption=T("pour k = 2 : écrire n = 2^m + L avec 0 ≤ L < 2^m")))
    else:
        res.add(T("Récurrence"), item(latex=r"J(1, k) = 1,\quad J(n, k) = \big((J(n - 1, k) + k - 1) \bmod n\big) + 1",
                                      text="J(1, k) = 1, J(n, k) = ((J(n − 1, k) + k − 1) mod n) + 1"))
    if n <= 60:
        people, idx, order = list(range(1, n + 1)), 0, []
        while len(people) > 1:
            idx = (idx + k - 1) % len(people)
            order.append(people.pop(idx))
        res.add(T("Ordre d'élimination"), note(", ".join(str(x) for x in order) + T(" ; survivant : %(s)s", s=people[0])))
    return True


# ================================================================== sliding puzzles (15-puzzle, 8-puzzle)

def _inversions(tiles):
    t = [x for x in tiles if x]
    return sum(1 for i in range(len(t)) for j in range(i + 1, len(t)) if t[i] > t[j])


def _astar(start, w, budget=3.0):
    """Optimal moves for a w × w sliding puzzle (tiles slid into the blank), or None if over budget."""
    goal = tuple(list(range(1, w * w)) + [0])
    where = {v: divmod(i, w) for i, v in enumerate(goal)}

    def h(s):
        tot = 0
        for i, v in enumerate(s):
            if v:
                r, c = divmod(i, w)
                gr, gc = where[v]
                tot += abs(r - gr) + abs(c - gc)
        return tot

    start = tuple(start)
    seen = {start: 0}
    heap = [(h(start), 0, start, start.index(0), None)]
    parent = {start: (None, None)}
    try:
        with time_limit(budget):
            while heap:
                _, g, s, z, _ = heapq.heappop(heap)
                if s == goal:
                    moves = []
                    while parent[s][0] is not None:
                        prev, tile = parent[s]
                        moves.append(tile)
                        s = prev
                    return moves[::-1]
                if g > seen.get(s, 1 << 30):
                    continue
                zr, zc = divmod(z, w)
                for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    r, c = zr + dr, zc + dc
                    if 0 <= r < w and 0 <= c < w:
                        j = r * w + c
                        lst = list(s)
                        lst[z], lst[j] = lst[j], 0
                        t = tuple(lst)
                        if g + 1 < seen.get(t, 1 << 30):
                            seen[t] = g + 1
                            parent[t] = (s, s[j])
                            heapq.heappush(heap, (g + 1 + h(t), g + 1, t, j, None))
    except Timeout:
        return None
    return None


def _sliding(q, low, res):
    if not re.search(r"taquin|\b(?:15|8)[- ]puzzle|fifteen[- ]puzzle|eight[- ]puzzle|sliding(?:[- ]tile)?\s+puzzle|jeu\s+du\s+15", low):
        return False
    body = re.sub(r"taquin|\b(?:15|8)[- ]puzzle|fifteen[- ]puzzle|eight[- ]puzzle|sliding(?:[- ]tile)?\s+puzzle|jeu\s+du\s+15|"
                  r"\b[34]\s*[x×]\s*[34]\b", " ", low)
    vals = [0 if v in "_." else int(v) for v in re.findall(r"\d+|_|(?<=\s)\.(?=\s|$)", body)]
    if not vals:
        res.interpretation(T(r"\text{taquin}"), T("taquin"))
        res.add(T("Règle de solvabilité"), note(T("Taquin 4 × 4 : une position est résoluble si et seulement si le nombre d'inversions "
                                                    "plus le rang de la case vide compté depuis le bas est impair ; 3 × 3 : si le nombre "
                                                    "d'inversions est pair.")), primary=True)
        res.add(T("Nombre de positions"), note(T("16!/2 = 10 461 394 944 000 positions résolubles (4 × 4) ; 9!/2 = 181 440 (3 × 3).")))
        return True
    if len(vals) not in (9, 16):
        raise ParseError(T("Donnez les 9 ou 16 cases, ligne par ligne, avec 0 pour la case vide."))
    w = 3 if len(vals) == 9 else 4
    if sorted(vals) != list(range(w * w)):
        raise ParseError(T("Les cases doivent contenir 1 à %(n)s une fois chacun, et 0 pour la case vide.", n=w * w - 1))
    inv = _inversions(vals)
    blank_row = w - vals.index(0) // w            # counted from the bottom, 1-based
    solvable = inv % 2 == 0 if w == 3 else (inv + blank_row) % 2 == 1
    res.interpretation(T(r"\text{taquin %(w)s × %(w)s}", w=w), T("taquin %(w)s × %(w)s", w=w))
    res.add(T("Résoluble ?"), note(T("Oui : la position peut être remise dans l'ordre.") if solvable else
                                   T("Non : impossible de remettre les pièces dans l'ordre (parité).")), primary=True, warn=not solvable)
    inv_txt = T("1 inversion") if inv == 1 else T("%(i)s inversions", i=inv)
    if w == 3:
        why = T("%(i)s, nombre %(p)s ; un taquin 3 × 3 est résoluble quand ce nombre est pair.",
                i=inv_txt, p=T("pair") if inv % 2 == 0 else T("impair"))
    else:
        why = T("%(i)s + case vide sur la ligne %(r)s depuis le bas = %(s)s, nombre %(p)s ; un taquin 4 × 4 est résoluble quand cette somme est impaire.",
                i=inv_txt, r=blank_row, s=inv + blank_row, p=T("pair") if (inv + blank_row) % 2 == 0 else T("impair"))
    res.add(T("Parité"), note(why))
    rows = [[str(vals[r * w + c]) if vals[r * w + c] else "" for c in range(w)] for r in range(w)]
    res.add(T("Position"), _grid_item(rows))
    if solvable:
        moves = _astar(vals, w, budget=3.0 if w == 3 else 2.0)
        if moves is not None:
            res.add(T("Solution optimale"), note(T("%(n)s coups ; pièces à faire glisser dans la case vide : %(m)s", n=len(moves),
                                                   m=" ".join(str(x) for x in moves)) if moves else T("Déjà en ordre.")))
        else:
            dist = sum(abs(divmod(i, w)[0] - (v - 1) // w) + abs(divmod(i, w)[1] - (v - 1) % w) for i, v in enumerate(vals) if v)
            res.add(T("Minorant"), note(T("Au moins %(d)s coups (somme des distances de Manhattan des pièces à leur place).", d=dist)))
    return True


# ================================================================== entry point

_SUBS = (_sudoku, _queens, _magic, _latin, _hanoi, _josephus, _sliding, _cryptarithm)


def handle_puzzles(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
