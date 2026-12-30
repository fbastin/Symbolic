"""Sequences: arithmetic and geometric sequences, recurrences, guessing a rule, sums of the first integers."""

from __future__ import annotations

import re

import sympy as sp
from sympy import S, Symbol, oo

from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_relation, split_top
from .common import colon, _dots, item, note, paren_tex, parse_display, _set_text, _strip_solve, tex, time_limit, txt
from .calculus import handle_sum
from .induction import _ind_holds


# ================================================================== recurrences

def _subscripts_to_calls(s):
    """u_{n+1} -> u(n+1), u_(n-1) -> u(n-1), u_n -> u(n), u_0 -> u(0)."""
    s = re.sub(r"(?<![A-Za-z_])([a-zA-Z])_\{([^{}]+)\}", r"\1(\2)", s)
    s = re.sub(r"(?<![A-Za-z_])([a-zA-Z])_\(([^()]+)\)", r"\1(\2)", s)
    return re.sub(r"(?<![A-Za-z_])([a-zA-Z])_(\d+|[nk])(?![A-Za-z0-9])", r"\1(\2)", s)


def handle_recurrence(q, res):
    """u(n+1) = 2u(n) + 1, u(0) = 0  ->  closed form (rsolve) and first terms."""
    body = _strip_solve(q)
    body = re.sub(r"^(?:suite|s[eé]quence|r[eé]currence|relation\s+de\s+r[eé]currence|recurrence(?:\s+relation)?)"
                  r"\s*(?:d[eé]finie\s+par|defined\s+by|:)?\s*", "", body, flags=re.I)
    s = _subscripts_to_calls(body)
    parts = [p.strip() for p in split_top(s, (",", ";"))]
    term = re.compile(r"(?<![A-Za-z_])([a-zA-Z])\s*\(\s*([nk])\s*(?:([+-])\s*(\d+))?\s*\)")
    main = None
    for k, p in enumerate(parts):
        found = {}
        for f, var, sign, c in term.findall(p):
            found.setdefault((f, var), set()).add(int(c or 0) * (-1 if sign == "-" else 1))
        for (f, var), shifts in found.items():
            if len(shifts) >= 2 and split_relation(p) and split_relation(p)[1] == "=":
                main = (k, f, var, sorted(shifts))
    if main is None:
        return False
    k_main, f, var, shifts = main
    n = Symbol(var, integer=True)
    u = sp.Function(f)
    loc = {f: u, var: n}
    lhs, _, rhs = split_relation(parts[k_main])
    exact = lambda e: e.xreplace({fl: sp.nsimplify(fl, rational=True) for fl in e.atoms(sp.Float)})   # 0.5 -> 1/2
    eq = exact(parse_math(lhs, local=loc) - parse_math(rhs, local=loc))
    inits, asked = {}, {"terms": []}
    for k, p in enumerate(parts):
        if k == k_main:
            continue
        mi = re.match(rf"^{f}\s*\(\s*(-?\d+)\s*\)\s*=\s*(.+)$", p)
        if mi:
            inits[int(mi.group(1))] = exact(parse_math(mi.group(2)))
            continue
        p_ = re.sub(r"^(?:calcule[rz]?|d[ée]termine[rz]?|donne[rz]?|compute|find)\s+(?:la\s+|le\s+|les\s+|the\s+)?", "", p.strip(), flags=re.I)
        if re.fullmatch(r"(?:limite|limit|convergence|(?:la\s+suite\s+)?converge(?:-t-elle)?|does\s+it\s+converge)", p_, re.I):
            asked["limit"] = True
        elif re.fullmatch(r"(?:sens\s+de\s+variation|variations?|monotonie|monotonicity|(?:est-elle\s+)?(?:croissante|d[ée]croissante)"
                          r"|is\s+it\s+(?:increasing|decreasing))", p_, re.I):
            asked["monotone"] = True
        elif re.fullmatch(rf"(?:termes?\s+|terms?\s+)?{f}\s*\(\s*\d+\s*\)", p_, re.I):
            asked["terms"].append(int(re.search(r"\d+", p_).group(0)))
        else:
            raise ParseError(T("Conditions initiales attendues sous la forme u(0) = 1."))
    shown = [rf"{tex(parse_display(lhs, local=loc))} = {tex(parse_display(rhs, local=loc))}"]
    shown += [rf"{f}({i}) = {tex(v)}" for i, v in sorted(inits.items())]
    res.interpretation(r",\quad ".join(shown), ", ".join(parts))
    order = shifts[-1] - shifts[0]

    closed = {}

    def solution():
        try:
            sol = sp.rsolve(eq, u(n), {u(i): v for i, v in inits.items()} or None)
        except (ValueError, NotImplementedError, TypeError):
            sol = None
        if sol is None:
            return note(T("Pas de forme close trouvée."))
        sol = _power_sum(sp.simplify(sol), n)
        closed["sol"] = sol
        return item(latex=rf"{f}({var}) = {tex(sol)}", text=f"{f}({var}) = {txt(sol)}")

    general = len(inits) < order
    pod = res.pod(T("Solution générale") if general else T("Solution"), solution, budget=8, primary=True)

    def rec_steps():
        solved = sp.solve(eq, u(n + shifts[-1]))
        if len(solved) != 1:
            raise st.NoSteps()
        rest, cs = sp.expand(solved[0]), []
        for j in range(order):
            t = u(n + shifts[0] + j)
            c = rest.coeff(t)
            cs.append(c)
            rest = sp.expand(rest - c * t)
        if rest.has(u) or rest.has(n):
            raise st.NoSteps()
        return st.recurrence_steps(cs, rest, n, inits, f)

    res.attach_steps(pod, rec_steps)
    if general:
        return True

    def first_terms():
        start = min(inits) if inits else 0
        sol = closed.get("sol")
        if sol is not None and not (sol.free_symbols - {n}):
            vals = [sp.nsimplify(sp.simplify(sol.subs(n, i))) for i in range(start, start + 10)]
        else:
            top = sp.solve(eq, u(n + shifts[-1]))
            if len(top) != 1:
                return None
            known, vals = dict(inits), []
            for i in range(start, start + 10):
                if i not in known:
                    m0 = i - shifts[-1]
                    need = {m0 + c: None for c in shifts[:-1]}
                    if any(j not in known for j in need):
                        return None
                    v = sp.simplify(top[0].subs({u(n + c): known[m0 + c] for c in shifts[:-1]}).subs(n, m0))
                    if v.is_number and v.is_Integer and abs(v) > 10**60:
                        break
                    known[i] = v
                vals.append(known[i])
        if any(v.is_number and sp.count_ops(v) > 6 for v in vals):     # nested radicals: decimals read better
            return item(latex=r",\; ".join(f"{float(v):.8g}" for v in vals) + r",\; \ldots",
                        text=", ".join(f"{float(v):.8g}" for v in vals) + ", …", caption=T("valeurs approchées"))
        return item(latex=r",\; ".join(tex(v) for v in vals) + r",\; \ldots",
                    text=", ".join(txt(v) for v in vals) + ", …")

    res.pod(T("Premiers termes"), first_terms, budget=6)
    if order == 1 and len(inits) == 1 and (asked["terms"] or asked.get("limit") or asked.get("monotone")):
        _recurrence_requests(eq, u, n, shifts, inits, closed, asked, f, res)
    return True


def _fixed_point_proof(g, t, u0, L, fixed, f, start):
    """Why u_{n+1} = g(u_n) tends to the fixed point L: on I between u0 and L, g is increasing and maps I into I, so the
    sequence stays in I and is monotone (induction), hence converges (monotone limit theorem) to a fixed point in I: L."""
    if u0 == L:
        return [note(T("La suite est constante, égale au point fixe %(l)s.", l=txt(L)))]
    lo, hi = (u0, L) if u0 < L else (L, u0)
    I = sp.Interval(lo, hi)
    try:
        if not sp.is_increasing(g, I, t):
            return None
    except (NotImplementedError, TypeError, ValueError):
        return None
    glo, ghi = sp.simplify(g.subs(t, lo)), sp.simplify(g.subs(t, hi))
    if not (_ind_holds(glo, "≥", lo) and _ind_holds(ghi, "≤", hi)):
        return None
    if [p_ for p_ in fixed if I.contains(p_) == True] != [L]:  # noqa: E712
        return None
    u1 = sp.simplify(g.subs(t, u0))
    up = u0 < L
    s0, s1 = f"{f}_{{{start}}}", f"{f}_{{{start + 1}}}"
    chain = (rf"{tex(u0)} \leq {f}_n \leq {f}_{{n+1}} \leq {tex(L)}" if up else rf"{tex(L)} \leq {f}_{{n+1}} \leq {f}_n \leq {tex(u0)}")
    chain_t = (f"{txt(u0)} ≤ {f}_n ≤ {f}_(n+1) ≤ {txt(L)}" if up else f"{txt(L)} ≤ {f}_(n+1) ≤ {f}_n ≤ {txt(u0)}")
    return [item(latex=rf"g(t) = {tex(g)}", text=f"g(t) = {txt(g)}",
                 caption=T("g est croissante sur %(i)s et g(%(l)s) = %(l)s", i=_set_text(I), l=txt(L))),
            item(latex=rf"{s0} = {tex(u0)},\ {s1} = {tex(u1)}", text=f"{f}_{start} = {txt(u0)}, {f}_{start + 1} = {txt(u1)}",
                 caption=T("initialisation")),
            item(latex=chain, text=chain_t,
                 caption=T("pour tout n, par récurrence : on applique g, croissante, à la chaîne d'inégalités")),
            note(T("La suite est croissante et majorée par %(l)s : elle converge (théorème de la limite monotone).", l=txt(L)) if up else
                 T("La suite est décroissante et minorée par %(l)s : elle converge (théorème de la limite monotone).", l=txt(L))),
            note(T("Sa limite λ appartient à %(i)s et vérifie λ = g(λ) (g continue) : c'est le seul point fixe de g dans cet intervalle, %(l)s.",
                   i=_set_text(I), l=txt(L)))]


def _recurrence_requests(eq, u, n, shifts, inits, closed, asked, f, res):
    """Terms, limit and monotonicity asked after a first-order recurrence (« …, limite », « …, u_10 »)."""
    top = sp.solve(eq, u(n + shifts[-1]))
    if len(top) != 1:
        return
    t = Symbol("t")
    g = sp.simplify(top[0].subs(u(n + shifts[0]), t))
    if g.has(n):
        g = None                         # u(n+1) depends on n itself: no fixed-point reading
    start, = inits
    sol = closed.get("sol")
    sol = sol if sol is not None and not (sol.free_symbols - {n}) else None

    def term(k):
        if sol is not None:
            return sp.nsimplify(sp.simplify(sol.subs(n, k)))
        v = inits[start]
        for i in range(start, k):          # u(i+1) from u(i): n + shifts[0] = i
            v = sp.simplify(top[0].subs(u(n + shifts[0]), v).subs(n, i - shifts[0]))
        return v

    if asked["terms"]:
        ks = [k for k in asked["terms"] if start <= k <= start + 200]
        if ks:
            def terms():
                out = []
                for k in ks:
                    v = term(k)
                    ap = "" if v.is_Rational and (v.is_Integer or v.q < 1000) else f" ≈ {float(v):.10g}"
                    out.append(item(latex=rf"{f}_{{{k}}} = {tex(v)}" + (rf" \approx {ap[3:]}" if ap else ""),
                                    text=f"{f}_{k} = {txt(v)}{ap}"))
                return out
            res.pod(T("Termes demandés"), terms, budget=6, primary=True)

    def floats(count):
        fn = sp.lambdify(t, g, "math") if g is not None else None
        v, vals = float(inits[start]), [float(inits[start])]
        for _ in range(count):
            try:
                v = float(fn(v)) if fn is not None else float(term(len(vals) + start))
            except (ValueError, OverflowError, ZeroDivisionError, TypeError):
                break
            vals.append(v)
        return vals

    if asked.get("limit"):
        def limit():
            if sol is not None:
                L = sp.limit(sol, n, S.Infinity)
                if isinstance(L, sp.Limit) or L.has(sp.AccumBounds):
                    m_ = Symbol("n", integer=True, positive=True)
                    L = sp.limit_seq(sol.subs(n, m_), m_)
                if L is None:
                    return note(T("La suite n'a pas de limite."))
                if L.has(sp.AccumBounds):
                    return note(T("La suite n'a pas de limite."))
                return item(latex=rf"\lim_{{n \to +\infty}} {f}_n = {tex(L)}", text=f"lim {f}(n) = {txt(L)}",
                            caption=T("d'après la forme explicite"))
            if g is None:
                return None
            vals = floats(3000)
            fixed = [p_ for p_ in sp.solve(sp.Eq(g, t), t) if p_.is_real]
            if len(vals) < 3000 or abs(vals[-1] - vals[-2]) > 1e-10:
                return note(T("Les termes calculés ne semblent pas converger."))
            near = [p_ for p_ in fixed if abs(float(p_) - vals[-1]) < 1e-7]
            L = near[0] if near else sp.Float(vals[-1], 12)
            proof = _fixed_point_proof(g, t, sp.nsimplify(inits[start]), L, fixed, f, start) if near else None
            if proof:
                return [item(latex=rf"\lim_{{n \to +\infty}} {f}_n = {tex(L)}", text=f"lim {f}(n) = {txt(L)}",
                             caption=T("démontré ci-dessous"))] + proof
            return [item(latex=rf"\lim_{{n \to +\infty}} {f}_n = {tex(L)}", text=f"lim {f}(n) = {txt(L)}",
                         caption=T("observé sur les termes calculés")),
                    note(T("Si la suite converge vers ℓ, alors ℓ = g(ℓ) avec g(t) = %(g)s (g continue) : ℓ est un point fixe de g. "
                           "Points fixes réels : %(p)s.", g=txt(g), p=", ".join(txt(p_) for p_ in fixed) or "—"))]
        res.pod(T("Limite"), limit, budget=8, primary=True)

    if asked.get("monotone"):
        def monotone():
            if sol is not None:
                m_ = Symbol("n", integer=True, nonnegative=True)
                d = sp.simplify(sol.subs(n, m_ + 1) - sol.subs(n, m_))
                shown = item(latex=rf"{f}_{{n+1}} - {f}_n = {tex(d)}", text=f"{f}(n+1) - {f}(n) = {txt(d)}")
                if d.is_positive:
                    return [note(T("La suite est strictement croissante.")), shown]
                if d.is_negative:
                    return [note(T("La suite est strictement décroissante.")), shown]
                if d == 0:
                    return [note(T("La suite est constante.")), shown]
            vals = floats(60)
            diffs = [b - a for a, b in zip(vals, vals[1:]) if abs(b - a) > 1e-12 * max(1.0, abs(b))]   # past convergence: equal floats
            if diffs and all(d_ > 0 for d_ in diffs):
                return note(T("Les %(k)s premiers termes sont croissants (observation, à démontrer par récurrence).", k=len(diffs) + 1))
            if diffs and all(d_ < 0 for d_ in diffs):
                return note(T("Les %(k)s premiers termes sont décroissants (observation, à démontrer par récurrence).", k=len(diffs) + 1))
            return note(T("La suite n'est pas monotone."))
        res.pod(T("Sens de variation"), monotone, budget=6, primary=True)


# ================================================================== sequences

_NUMTOK = r"(-?\s*\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?)"


def _num_tok(s):
    return sp.nsimplify(parse_math(s.replace(",", ".").replace(" ", "")), rational=True)


# « somme des 20 premiers termes d'une suite arithmétique … », "6th term of a geometric sequence …", « u20 pour une suite … »,
# « somme d'une série géométrique … »: the question first, the sequence after
_SEQ_ASK = [
    (r"^(?:la\s+|calculer\s+la\s+)?somme\s+des\s+(\d+)\s+premiers\s+termes\s+(?:d'une|de\s+la)\s+(suite\s+.+)$", "sum"),
    (r"^(?:the\s+|find\s+the\s+)?sum\s+of\s+the\s+first\s+(\d+)\s+terms\s+of\s+(?:an?|the)\s+((?:arithmetic|geometric)\s+.+)$", "sum"),
    (r"^(?:le\s+|calculer\s+le\s+)?(\d+)\s*(?:e|ème|eme)\s+terme\s+(?:d'une|de\s+la)\s+(suite\s+.+)$", "nth"),
    (r"^(?:the\s+|find\s+the\s+)?(\d+)\s*(?:st|nd|rd|th)\s+term\s+of\s+(?:an?|the)\s+((?:arithmetic|geometric)\s+.+)$", "nth"),
    (r"^(?:calculer\s+)?([ua]_?\{?\d+\}?)\s+(?:pour|de|d'|dans)\s+(?:une|la)\s+(suite\s+.+)$", "index"),
    (r"^(?:find\s+)?([ua]_?\{?\d+\}?)\s+(?:for|of|in)\s+(?:an?|the)\s+((?:arithmetic|geometric)\s+.+)$", "index"),
    (r"^(?:la\s+)?somme\s+(?:de\s+(?:tous\s+)?les\s+termes\s+)?(?:d'une|de\s+la)\s+s[eé]rie\s+(g[eé]om[eé]trique\s+.+)$", "infinite"),
    (r"^(?:the\s+)?sum\s+of\s+(?:all\s+the\s+terms\s+of\s+)?(?:an?|the)\s+(?:infinite\s+)?(geometric\s+series\s+.+)$", "infinite"),
]


def _seq_ask(low):
    """(sequence query, (kind, value)) for a question written before the sequence, else (low, None)."""
    for pat, kind in _SEQ_ASK:
        m = re.match(pat, low)
        if m:
            if kind == "infinite":
                body = m.group(1)
                body = ("suite " + body) if body.startswith(("g", "G")) and not body.startswith("geometric") else \
                    body.replace("series", "sequence", 1)
                return body, ("infinite", None)
            body = m.group(2)
            if re.search(r"\d\s*[,;]\s*-?\d", body) and not re.search(r"(?:premier\s+terme|first\s+term|raison|ratio|difference|\b[uard]_?\d*\s*=)", body):
                return low, None                       # the sequence given by its terms: the handlers that read lists
            return body, (kind, m.group(1))
    return low, None


_KIND_WORDS = r"(carr[eé]s(?:\s+parfaits)?|cubes|squares|(?:nombres\s+|entiers\s+)?impairs|(?:nombres\s+|entiers\s+)?pairs|" \
              r"odd\s+(?:numbers|integers)|even\s+(?:numbers|integers))"


def _special_sum(low, res):
    """Sums of squares, cubes, odd or even numbers between two bounds or for the first n; triangular numbers."""
    m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|de\s+tous\s+les|of(?:\s+all)?(?:\s+the)?)\s+" + _KIND_WORDS +
                 r"\s+(?:de|from|entre|between)\s+(\d+)\s+(?:à|a|to|et|and|jusqu'à|jusqu'a)\s+(\d+)$", low)
    first = None
    if not m:
        m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|of\s+the)\s+(?:first\s+)?(\d+)\s+(?:premiers\s+)?" + _KIND_WORDS + r"$", low)
        if m:
            first = int(m.group(1))
    if m:
        kind = m.group(2) if first is not None else m.group(1)
        kind = ("sq" if kind.startswith(("carr", "squares")) else "cube" if kind.startswith("cube") else
                "odd" if re.search(r"impair|odd", kind) else "even")
        if first is not None:
            if not 1 <= first <= 10 ** 6:
                raise ParseError(T("Indice hors limites."))
            terms = {"sq": lambda k: k * k, "cube": lambda k: k ** 3, "odd": lambda k: 2 * k - 1, "even": lambda k: 2 * k}[kind]
            vals = [terms(k) for k in range(1, first + 1)]
        else:
            a_, b_ = int(m.group(2)), int(m.group(3))
            if a_ > b_ or b_ - a_ > 10 ** 6:
                raise ParseError(T("Indice hors limites."))
            if kind in ("sq", "cube"):
                p_ = 2 if kind == "sq" else 3
                vals = [k ** p_ for k in range(a_, b_ + 1)]
            else:
                vals = [k for k in range(a_, b_ + 1) if k % 2 == (1 if kind == "odd" else 0)]
            if not vals:
                raise ParseError(T("Aucun terme dans cet intervalle."))
        total = sum(vals)
        name = {"sq": T("carrés"), "cube": T("cubes"), "odd": T("nombres impairs"), "even": T("nombres pairs")}[kind]
        shown = ", ".join(map(str, vals[:6])) + (", …, " + str(vals[-1]) if len(vals) > 7 else ("" if len(vals) <= 6 else ", " + str(vals[-1])))
        res.interpretation(rf"\text{{{T('somme des %(k)s', k=name)}}}", T("somme des %(k)s", k=name) + f"{colon()}{shown}")
        res.add(T("Résultat"), item(latex=str(total), text=str(total)), primary=True)
        res.add(T("Termes"), item(latex=shown.replace("…", r"\ldots"), text=shown, caption=T("%(n)s termes", n=len(vals))))
        nterm = len(vals)
        if kind == "sq" and (first is not None or vals[0] == 1):
            formula = (r"\sum_{k=1}^{n} k^2 = \frac{n(n+1)(2n+1)}{6}", "Σ k² = n(n+1)(2n+1)/6")
        elif kind == "cube" and (first is not None or vals[0] == 1):
            formula = (r"\sum_{k=1}^{n} k^3 = \left(\frac{n(n+1)}{2}\right)^2", "Σ k³ = (n(n+1)/2)²")
        elif kind in ("odd", "even"):
            formula = (rf"S = \frac{{n\,(\text{{{T('premier')}}} + \text{{{T('dernier')}}})}}{{2}} = \frac{{{nterm} \times ({vals[0]} + {vals[-1]})}}{{2}}",
                       f"S = n × ({T('premier')} + {T('dernier')})/2 = {nterm} × ({vals[0]} + {vals[-1]})/2")
        else:
            formula = None
        if formula:
            res.add(T("Formule"), item(latex=formula[0], text=formula[1] + (f", n = {nterm}" if kind in ("sq", "cube") else "")))
        if kind == "odd" and vals[0] == 1:
            res.add(T("Remarque"), note(T("La somme des n premiers nombres impairs vaut n² : ici %(n)s² = %(t)s.", n=nterm, t=total)))
        return True
    m = (re.match(r"^(?:le\s+)?(\d+)\s*(?:e|ème|eme|er)?\s+nombre\s+triangulaire$", low)
         or re.match(r"^(?:le\s+)?nombre\s+triangulaire\s+(?:de\s+rang\s+|n°\s*|num[eé]ro\s+|d'indice\s+)?(\d+)$", low)
         or re.match(r"^(?:the\s+)?(\d+)\s*(?:st|nd|rd|th)?\s+triangular\s+number$", low)
         or re.match(r"^(?:the\s+)?triangular\s+number\s+(?:number\s+|no\.?\s*)?(\d+)$", low))
    if m:
        k = int(m.group(1))
        if not 1 <= k <= 10 ** 9:
            raise ParseError(T("Indice hors limites."))
        t = k * (k + 1) // 2
        res.interpretation(rf"T_{{{k}}}", f"T_{k}")
        res.add(T("Résultat"), item(latex=rf"T_{{{k}}} = \frac{{{k} \times {k + 1}}}{{2}} = {t}", text=f"T_{k} = {k} × {k + 1}/2 = {t}"),
                primary=True)
        res.add(T("Premiers nombres triangulaires"), item(latex=", ".join(str(j * (j + 1) // 2) for j in range(1, 11)) + r",\ \ldots",
                                                           text=", ".join(str(j * (j + 1) // 2) for j in range(1, 11)) + ", …"))
        res.add(T("Définition"), note(T("T_n = 1 + 2 + … + n = n(n + 1)/2 : le nombre de points d'un triangle de n rangées.")))
        return True
    return False


def handle_sequences(q, res):
    low = q.lower().replace("’", "'")
    if _special_sum(low.strip().rstrip("?").strip(), res):
        return True
    low, ask = _seq_ask(low)
    if ask and ask[0] == "nth":
        low += pick(f", {ask[1]}e terme", f", {ask[1]}th term")
    elif ask and ask[0] == "index":
        low += f", {ask[1]}"
    elif ask and ask[0] == "sum":
        low += f", {ask[1]} premiers termes"
    # arithmetic / geometric sequence given by its first term and its common difference / ratio
    m = (re.match(r"^(?:la\s+|une\s+)?(?:somme\s+(?:des\s+termes\s+)?(?:d'une|de\s+la)\s+)?suite\s+(arithm[eé]tique|g[eé]om[eé]trique)\b(.*)$", low)
         or re.match(r"^(?:the\s+|an?\s+)?(?:sum\s+of\s+(?:the\s+terms\s+of\s+)?(?:an?|the)\s+)?(arithmetic|geometric)\s+(?:sequence|progression|series)\b(.*)$",
                     low))
    if m:
        geo = m.group(1).startswith(("g", "G"))
        rest = m.group(2)
        mf = (re.search(r"(?:premier\s+terme|first\s+term|terme\s+initial|initial\s+term|\b([ua])_?\{?([01])\}?)\s*(?:=|est|is|de|of|:)?\s*"
                        + _NUMTOK, rest)
              or re.search(r"\b(a)()\s*=\s*" + _NUMTOK, rest))
        mr = re.search((r"(?:raison|common\s+ratio|ratio|\bq\b|\br\b)" if geo else
                        r"(?:raison|common\s+difference|difference|\br\b|\bd\b)") + r"\s*(?:=|est|is|de|of|:)?\s*" + _NUMTOK, rest)
        given = None
        _ORD = r"(?:e|ème|eme|th|st|nd|rd)\s+(?:term|terme)"
        if not (mf and mr):
            ml = re.search(r"(-?\d+(?:\.\d+)?(?:/\d+)?(?:\s*[,;]\s*-?\d+(?:\.\d+)?(?:/\d+)?(?!\d|\s*" + _ORD + r")){2,})(?:\s*,?\s*(?:\.\.\.|…))?", rest)
            given = _terms_list(ml.group(1)) if ml else None
            if given is None:
                raise ParseError(T("Précisez le premier terme et la raison, par ex. « suite arithmétique de premier terme 2 et de raison 3 »."))
            g = _guess_sequence(given)
            if not g or g["kind"] != ("geo" if geo else "arith"):
                raise ParseError(T("Les termes %(t)s ne forment pas une suite géométrique.", t=", ".join(txt(v) for v in given)) if geo else
                                 T("Les termes %(t)s ne forment pas une suite arithmétique.", t=", ".join(txt(v) for v in given)))
            u0, r = given[0], (given[1] / given[0] if geo else given[1] - given[0])
            start, letter = pick(0, 1), pick("u", "a")
            rest = rest[:ml.start()] + rest[ml.end():]
        else:
            u0, r = _num_tok(mf.group(3)), _num_tok(mr.group(1))
            start = int(mf.group(2)) if mf.group(2) else (1 if mf.group(1) == "a" else pick(0, 1))
            letter = mf.group(1) or pick("u", "a")
            rest = rest[:min(mf.start(), mr.start())] + " " + rest[max(mf.end(), mr.end()):] if mf.end() <= mr.start() or mr.end() <= mf.start() else rest
        n = Symbol("n", integer=True)
        un = u0 * r ** (n - start) if geo else u0 + (n - start) * r
        un = sp.simplify(un) if not geo else un
        name = T("géométrique") if geo else T("arithmétique")
        res.interpretation(T(r"\text{suite %(k)s : } %(u)s_{%(s)s} = %(a)s,\ %(q)s = %(r)s", k=name, u=letter, s=start, a=tex(u0),
                             q="q" if geo else "r", r=tex(r)),
                           (T("suite géométrique, %(u)s%(s)s = %(a)s, raison %(r)s", u=letter, s=start, a=u0, r=r) if geo else
                            T("suite arithmétique, %(u)s%(s)s = %(a)s, raison %(r)s", u=letter, s=start, a=u0, r=r)))
        if geo:
            formula = rf"{letter}_n = {letter}_{{{start}}} \times q^{{{tex(n - start)}}}"
            ftext = f"{letter}_n = {letter}_{start} × q^" + ("n" if start == 0 else f"(n − {start})")
        else:
            formula = rf"{letter}_n = {letter}_{{{start}}} + {paren_tex(n - start)}\,r"
            ftext = f"{letter}_n = {letter}_{start} + " + ("n r" if start == 0 else f"(n − {start}) r")
        un_show = un if not geo or r.is_Integer or (r.is_Rational and r.p == 1 and start == 0) else \
            (sp.Mul(u0, sp.Pow(r, n - start, evaluate=False), evaluate=False) if u0 != 1 else sp.Pow(r, n - start, evaluate=False))
        res.add(T("Terme général"), [item(latex=rf"{letter}_n = {tex(un_show)}", text=f"{letter}_n = {txt(un_show)}"),
                                     item(latex=formula, text=ftext, caption=T("Formule"))], primary=not ask)
        mk = (re.search(r"\bterme\s+(?:n°\s*|num[eé]ro\s+|d'indice\s+|de\s+rang\s+)?(\d+)|(\d+)\s*(?:e|ème|eme|th|st|nd|rd)\s+(?:term|terme)|"
                        r"\bterm\s+(?:number\s+)?(\d+)|\b" + letter + r"_?\{?(\d+)\}?(?!\s*=)", rest))
        if mk:
            kq = int(next(g_ for g_ in mk.groups() if g_))
            # « 10e terme » / « 10th term » counts from the first term; « terme 10 » and « u10 » are indices
            caption = None
            if mk.group(2) and start != 1:
                caption = T("%(k)se terme en comptant %(u)s comme le premier", k=kq, u=f"{letter}_{start}")
                kq = start + kq - 1
            if kq < start or kq > 10 ** 6:
                raise ParseError(T("Indice hors limites."))
            vq = sp.simplify(un.subs(n, kq))
            approx_ = "" if vq.is_Integer or not vq.is_number or (vq.is_Rational and vq.q < 1000) else f"{float(vq):.10g}"
            res.add(T("Terme demandé"), item(latex=rf"{letter}_{{{kq}}} = {tex(vq)}" + (rf" \approx {approx_}" if approx_ else ""),
                                             text=f"{letter}_{kq} = {txt(vq)}" + (f" ≈ {approx_}" if approx_ else ""),
                                             caption=caption), primary=True)
        terms = [un.subs(n, k) for k in range(start, start + 10)]
        res.add(T("Premiers termes"), item(latex=", ".join(tex(t) for t in terms) + r",\ \ldots",
                                           text=", ".join(txt(t) for t in terms) + ", …"))
        N = Symbol("N", integer=True, positive=True)
        if geo:
            SN = u0 * N if r == 1 else u0 * (1 - r ** N) / (1 - r)
            sform = rf"S_N = {letter}_{{{start}}}\,\frac{{1 - q^N}}{{1 - q}}"
        else:
            SN = sp.expand(N * (2 * u0 + (N - 1) * r) / 2)
            sform = rf"S_N = N\,\frac{{{letter}_{{{start}}} + {letter}_{{{start}+N-1}}}}{{2}}"
        sums = [item(latex=rf"{sform} = {tex(sp.simplify(SN))}", text=f"S_N = {txt(sp.simplify(SN))}",
                     caption=T("Somme des N premiers termes"))]
        mcount = re.search(r"(\d+)\s+premiers\s+termes|first\s+(\d+)\s+terms", rest)
        Nv = int(mcount.group(1) or mcount.group(2)) if mcount else 10
        if ask and ask[0] == "sum":
            if Nv > 10 ** 6:
                raise ParseError(T("Indice hors limites."))
            last = un.subs(n, start + Nv - 1)
            sv = sp.simplify(SN.subs(N, Nv))
            how = (item(latex=rf"S_{{{Nv}}} = {Nv} \times \frac{{{tex(u0)} + {tex(last)}}}{{2}} = {tex(sv)}",
                        text=f"S_{Nv} = {Nv} × ({txt(u0)} + {txt(last)})/2 = {txt(sv)}") if not geo else
                   item(latex=rf"S_{{{Nv}}} = {tex(u0)} \times \frac{{1 - {paren_tex(r)}^{{{Nv}}}}}{{1 - {paren_tex(r)}}} = {tex(sv)}",
                        text=f"S_{Nv} = {txt(u0)} × (1 − {txt(r)}^{Nv})/(1 − {txt(r)}) = {txt(sv)}") if r != 1 else
                   item(latex=rf"S_{{{Nv}}} = {Nv} \times {tex(u0)} = {tex(sv)}", text=f"S_{Nv} = {Nv} × {txt(u0)} = {txt(sv)}"))
            how["caption"] = T("somme des %(k)s premiers termes, de %(a)s à %(b)s", k=Nv, a=f"{letter}_{start}", b=f"{letter}_{start + Nv - 1}")
            res.add(T("Somme demandée"), how, primary=True)
        if ask and ask[0] == "infinite":
            if geo and abs(r) < 1:
                res.add(T("Somme de la série"), item(latex=rf"\sum_{{n \geq {start}}} {letter}_n = \frac{{{tex(u0)}}}{{1 - {paren_tex(r)}}} = {tex(u0 / (1 - r))}",
                                                     text=f"Σ {letter}_n = {txt(u0)}/(1 − {txt(r)}) = {txt(u0 / (1 - r))}",
                                                     caption=T("Somme de tous les termes (|q| < 1)")), primary=True)
            else:
                res.add(T("Somme de la série"), note(T("La série diverge : sa raison vérifie |q| ≥ 1.")), primary=True)
        sums.append(item(latex=rf"S_{{{Nv}}} = {tex(sp.simplify(SN.subs(N, Nv)))}", text=f"S_{Nv} = {txt(sp.simplify(SN.subs(N, Nv)))}"))
        if geo and abs(r) < 1:
            sums.append(item(latex=rf"\sum_{{n \geq {start}}} {letter}_n = \frac{{{letter}_{{{start}}}}}{{1 - q}} = {tex(u0 / (1 - r))}",
                             text=f"Σ {letter}_n = {txt(u0 / (1 - r))}", caption=T("Somme de tous les termes (|q| < 1)")))
        res.add(T("Sommes"), sums)
        if geo:
            beh = (T("La suite est constante.") if r == 1 else T("La suite tend vers 0.") if abs(r) < 1 else
                   T("La suite alterne et diverge.") if r <= -1 else
                   (T("La suite tend vers +∞.") if u0 > 0 else T("La suite tend vers −∞.") if u0 < 0 else T("La suite est nulle.")))
        else:
            beh = (T("La suite est croissante et tend vers +∞.") if r > 0 else T("La suite est décroissante et tend vers −∞.") if r < 0
                   else T("La suite est constante."))
        res.add(T("Comportement"), note(beh))
        res.add(T("Tracé"), {"plot": _dots(list(range(start, start + 10)), terms, letter + "_n", T("Premiers termes"))})
        return True
    # Syracuse / Collatz
    m = re.match(r"^(?:la\s+|the\s+)?(?:suite\s+de\s+syracuse|syracuse|collatz(?:\s+sequence)?|suite\s+de\s+collatz)\s+(?:de\s+|of\s+|for\s+|pour\s+)?(\d+)$", low)
    if m:
        v = int(m.group(1))
        if v < 1 or v > 10**12:
            raise ParseError(T("Un entier positif est attendu."))
        seq = [v]
        while seq[-1] != 1 and len(seq) < 5000:
            seq.append(seq[-1] // 2 if seq[-1] % 2 == 0 else 3 * seq[-1] + 1)
        res.interpretation(T(r"\text{suite de Syracuse de } %(n)s", n=v), T("suite de Syracuse de %(n)s", n=v))
        shown = seq if len(seq) <= 150 else seq[:150]
        res.add(T("Suite"), item(latex=", ".join(map(str, shown)) + (r", \ldots" if len(seq) > 150 else ""),
                                 text=", ".join(map(str, shown)) + (", …" if len(seq) > 150 else "")), primary=True)
        res.add(T("Propriétés"), [item(latex=str(len(seq) - 1), text=str(len(seq) - 1), caption=T("temps de vol (étapes jusqu'à 1)")),
                                  item(latex=str(max(seq)), text=str(max(seq)), caption=T("altitude maximale"))])
        res.add(T("Règle"), item(latex=pick(r"u_{n+1} = \begin{cases} u_n / 2 & \text{si } u_n \text{ pair} \\ 3u_n + 1 & \text{sinon}\end{cases}",
                                            r"u_{n+1} = \begin{cases} u_n / 2 & \text{if } u_n \text{ is even} \\ 3u_n + 1 & \text{otherwise}\end{cases}"),
                                  text=T("pair : n/2 ; impair : 3n + 1")))
        res.add(T("Tracé"), {"plot": _dots(list(range(len(seq))), seq, "u_n", T("Suite"))})
        return True
    # monotonicity of a sequence
    m = (re.match(r"^(?:la\s+)?suite\s+(?:u_?n\s*=\s*|de\s+terme\s+g[eé]n[eé]ral\s+)?(.+?)\s+est[- ]elle\s+(croissante|d[eé]croissante|monotone)$", low)
         or re.match(r"^(?:sens\s+de\s+variation|monotonie)\s+de\s+la\s+suite\s+(?:u_?n\s*=\s*)?(.+?)()$", low)
         or re.match(r"^is\s+the\s+sequence\s+(?:a_?n\s*=\s*)?(.+?)\s+(increasing|decreasing|monotonic|monotone)$", low))
    if m:
        n = Symbol("n", integer=True, nonnegative=True)
        u = parse_math(m.group(1), local={"n": n})
        if u.free_symbols - {n}:
            u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if not u.has(n):
            raise ParseError(T("Le terme général doit dépendre de n."))
        d = sp.simplify(sp.factor(sp.together(u.subs(n, n + 1) - u)))
        res.interpretation(rf"u_n = {tex(u)}", f"u_n = {txt(u)}")
        start = 1 if sp.simplify(u.subs(n, 0)).has(sp.zoo, sp.nan) else 0
        vals = [sp.N(d.subs(n, k)) for k in range(start, start + 200)]
        if all(v > 0 for v in vals) and (d.is_positive or d.is_positive is None):
            verdict = T("La suite est strictement croissante (u(n+1) − u(n) > 0).")
        elif all(v < 0 for v in vals):
            verdict = T("La suite est strictement décroissante (u(n+1) − u(n) < 0).")
        elif all(v >= 0 for v in vals):
            verdict = T("La suite est croissante.")
        elif all(v <= 0 for v in vals):
            verdict = T("La suite est décroissante.")
        else:
            verdict = T("La suite n'est pas monotone.")
            last = max(k for k, v in enumerate(vals) if v != 0 and (v < 0) != (vals[-1] < 0)) + start + 1
            if last < start + 150:
                verdict = [note(verdict),
                           note(T("Elle est strictement croissante à partir du rang %(k)s.", k=last) if vals[-1] > 0 else
                                T("Elle est strictement décroissante à partir du rang %(k)s.", k=last))]
        res.add(T("Sens de variation"), verdict if isinstance(verdict, list) else note(verdict), primary=True)
        res.add(T("Différence de deux termes consécutifs"), item(latex=rf"u_{{n+1}} - u_n = {tex(d)}", text=f"u(n+1) - u(n) = {txt(d)}"))
        lim = sp.limit(u, n, oo)
        res.add(T("Limite"), item(latex=rf"\lim_{{n\to\infty}} u_n = {tex(lim)}", text=f"lim u_n = {txt(lim)}"))
        res.add(T("Premiers termes"), item(latex=", ".join(tex(u.subs(n, k)) for k in range(start, start + 8)) + r",\ \ldots",
                                           text=", ".join(txt(u.subs(n, k)) for k in range(start, start + 8)) + ", …"))
        return True
    # first terms of u_n = …
    m = (re.match(r"^(?:les\s+)?(?:(\d+)\s+)?premiers\s+termes\s+(?:de\s+(?:la\s+suite\s+)?)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$", low)
         or re.match(r"^(?:the\s+)?first\s+(?:(\d+)\s+)?terms\s+of\s+(?:the\s+sequence\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$", low))
    if m:
        n = Symbol("n", integer=True)
        u = parse_math(m.group(3))
        u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if not u.has(n) or u.free_symbols != {n}:
            return False
        count = min(int(m.group(1) or 10), 60)
        letter = m.group(2) or pick("u", "a")
        start = 0 if letter == "u" else 1
        if sp.simplify(u.subs(n, start)).has(sp.zoo, sp.nan):
            start += 1
        terms = [sp.simplify(u.subs(n, k)) for k in range(start, start + count)]
        res.interpretation(rf"{letter}_n = {tex(u)}", f"{letter}_n = {txt(u)}")
        res.add(T("Premiers termes"), [item(latex=rf"{letter}_{{{start + i}}} = {tex(t)}", text=f"{letter}_{start + i} = {txt(t)}")
                                       for i, t in enumerate(terms[:12])] +
                ([item(latex=", ".join(tex(t) for t in terms), text=", ".join(txt(t) for t in terms), caption=T("Liste"))]
                 if count > 12 else []), primary=True)
        if all(t.is_real for t in terms):
            res.add(T("Tracé"), {"plot": _dots(list(range(start, start + count)), terms, letter + "_n", T("Premiers termes"))})
        return True
    # sum of the first N terms of u_n = …
    m = (re.match(r"^(?:([ua])_?\{?n\}?\s*=\s*)?(.+?)\s*[,;]?\s+(?:la\s+)?somme\s+des\s+(\d+)\s+premiers\s+termes$", low)
         or re.match(r"^(?:la\s+)?somme\s+des\s+(\d+)\s+premiers\s+termes\s+de\s+(?:la\s+suite\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$()", low)
         or re.match(r"^(?:the\s+)?sum\s+of\s+the\s+first\s+(\d+)\s+terms\s+of\s+(?:the\s+sequence\s+)?(?:([ua])_?\{?n\}?\s*=\s*)?(.+)$()", low))
    if m:
        if m.lastindex == 3:
            letter, body, cnt = m.group(1), m.group(2), int(m.group(3))
        else:
            cnt, letter, body = int(m.group(1)), m.group(2), m.group(3)
        n = Symbol("n", integer=True)
        body = re.sub(r"^(?:arithm[eé]tique|g[eé]om[eé]trique|arithmetic|geometric)\s+", "", body.strip())
        listed = _terms_list(body)
        if listed is not None:                  # « somme des 10 premiers termes de 2, 6, 18 »: the rule behind the terms
            g = _guess_sequence(listed)
            if g is None or g.get("u") is None:
                raise ParseError(T("Je ne reconnais pas de règle simple pour la suite %(s)s.", s=", ".join(txt(v) for v in listed)))
            nn = Symbol("n", integer=True, nonnegative=True)
            start0 = 0 if (letter or pick("u", "a")) == "u" else 1
            u = sp.simplify(g["u"].subs(nn, n - start0))
        else:
            u = parse_math(body)
        u = u.subs({s: n for s in u.free_symbols if s.name == "n"})
        if u.free_symbols - {n}:
            return False
        letter = letter or pick("u", "a")
        start = 0 if letter == "u" else 1
        total = sp.simplify(sp.Sum(u, (n, start, start + cnt - 1)).doit())
        res.interpretation(rf"\sum_{{n={start}}}^{{{start + cnt - 1}}} {tex(u)}", f"Σ(n={start}..{start + cnt - 1}) " + (f"({txt(u)})" if u.is_Add else txt(u)))
        pod = res.add(T("Résultat"), item(latex=rf"\sum_{{n={start}}}^{{{start + cnt - 1}}} {tex(u)} = {tex(total)}",
                                          text=f"{total}"), primary=True)
        res.attach_steps(pod, lambda: st.sum_steps(u, n, start, start + cnt - 1))
        if sp.Poly(u, n).degree() == 1 if u.is_polynomial(n) else False:
            first, last = u.subs(n, start), u.subs(n, start + cnt - 1)
            res.add(T("Méthode"), item(latex=rf"S = \frac{{N\,({letter}_{{{start}}} + {letter}_{{{start + cnt - 1}}})}}{{2}} = "
                                             rf"\frac{{{cnt}\,({tex(first)} + {tex(last)})}}{{2}} = {tex(total)}",
                                       text=f"S = {cnt}·({first} + {last})/2 = {total}", caption=T("suite arithmétique")))
        return True
    return False


# ================================================================== sums of the first integers, sequences guessed from their terms

_FIRST_KIND = [
    (r"entiers?\s+(?:naturels?\s+)?impairs|nombres?\s+impairs|odd\s+(?:numbers|integers)", lambda k: 2 * k - 1),
    (r"entiers?\s+(?:naturels?\s+)?pairs|nombres?\s+pairs|even\s+(?:numbers|integers)", lambda k: 2 * k),
    (r"carr[eé]s(?:\s+parfaits)?|squares|perfect\s+squares", lambda k: k ** 2),
    (r"cubes", lambda k: k ** 3),
    (r"entiers(?:\s+naturels)?(?:\s+non\s+nuls)?|nombres(?:\s+entiers)?|naturels|(?:positive\s+|natural\s+)?integers|"
     r"(?:natural|counting|whole)\s+numbers|numbers", lambda k: k),
]


def handle_first_sums(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|of\s+the|of)\s+(\d+)\s+(?:premiers?|first)\s+(.+?)$", q, re.I)
    if not m:
        m = re.match(r"^(?:la\s+|the\s+)?(?:somme|sum)\s+(?:des|of\s+the|of)\s+(?:premiers?|first)\s+(\d+)\s+(.+?)$", q, re.I)
    if m:
        n, kind = int(m.group(1)), m.group(2)
        for pat, fn in _FIRST_KIND:
            if re.fullmatch(pat, kind, re.I):
                k = Symbol("k")
                return handle_sum(f"sum {fn(k)} for k from 1 to {n}", res)
        return False
    # sum of i from 1 to 100 (the summation variable is the only letter)
    m = re.match(r"^(?:la\s+|the\s+)?(somme|sum|produit|product)\s+(?:of|de|des|du)\s+(.+?)\s+(?:from|de|entre|pour\s+[a-z]\s+de)\s+"
                 r"(\S+)\s+(?:to|à|a|et|and|jusqu'à)\s+(\S+)$", q, re.I)
    if m and not re.search(r"\b(?:for|pour)\b|,", m.group(2)) and "=" not in m.group(3):      # « from k=1 to n »: handle_sum
        letters = set(re.findall(r"(?<![A-Za-z])[a-z](?![A-Za-z])", m.group(2)))
        cands = [c for c in letters if c in "ijkmnpqrstx"]
        e = parse_math(m.group(2), exclude=set(cands[:1]))           # « sum of i »: i is the index, not √−1
        syms = sorted(e.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return False
        return handle_sum(f"{m.group(1)} {m.group(2)} for {syms[0]} from {m.group(3)} to {m.group(4)}", res)
    return False


# counting, quantiles, chi-square tests, calendar, bits, planes, spheres, line integrals

def _terms_list(text, least=3):
    """« 1, 4, 9, 16 » -> [1, 4, 9, 16] as exact numbers (at least ``least``), else None."""
    text = re.sub(r"\s*(?:,\s*)?(?:\.\.\.|…)\s*$", "", text.strip())
    parts = [p.strip() for p in re.split(r"\s*[,;]\s*", text) if p.strip()]
    if len(parts) < least or not all(re.fullmatch(r"-?\s*\d+(?:\.\d+)?(?:\s*/\s*\d+)?", p) for p in parts):
        return None
    return [sp.nsimplify(sp.Rational(p.replace(" ", ""))) for p in parts]


def _power_sum(e, n):
    """2^(-n) √5 ((1 + √5)^n − (1 − √5)^n)/5 -> √5/5 ((1 + √5)/2)^n − √5/5 ((1 − √5)/2)^n: the form A r1^n + B r2^n,
    a sum that can be broken across lines (n is an integer, so a^n b^n = (ab)^n)."""
    if not any(p.exp == -n for p in e.atoms(sp.Pow)):
        return e
    c = sp.powsimp(sp.expand(e), combine="base", force=True)
    return c if c.is_Add and sp.simplify(c - e) == 0 else e


def _guess_sequence(vals):
    """The simplest rule behind the terms, with n counted from 0: a dict with kind, u (a formula in n or None),
    rec (the recurrence as (latex, text) or None), more (a function giving the next terms) and why (an explanation)."""
    n = Symbol("n", integer=True, nonnegative=True)
    k = len(vals)
    d = [vals[i + 1] - vals[i] for i in range(k - 1)]
    if len(set(d)) == 1:
        return {"kind": "arith", "u": vals[0] + d[0] * n, "rec": None,
                "why": T("Différence constante entre deux termes consécutifs : %(r)s.", r=txt(d[0]))}
    if all(v != 0 for v in vals):
        r = [vals[i + 1] / vals[i] for i in range(k - 1)]
        if len(set(r)) == 1:
            return {"kind": "geo", "u": vals[0] * r[0] ** n, "rec": None,
                    "why": T("Rapport constant entre deux termes consécutifs : %(q)s.", q=txt(r[0]))}
    diffs = d
    for order in range(2, k - 1):
        diffs = [diffs[i + 1] - diffs[i] for i in range(len(diffs) - 1)]
        if len(diffs) >= 2 and len(set(diffs)) == 1:
            u = sp.expand(sp.interpolate(list(zip(range(k), vals)), n))
            return {"kind": "poly", "u": u, "rec": None,
                    "why": T("Les différences d'ordre %(k)s sont constantes (%(c)s) : le terme général est un polynôme de degré %(k)s.",
                             k=order, c=txt(diffs[0]))}
    if k >= 4 and vals[1] != vals[0]:
        a = (vals[2] - vals[1]) / (vals[1] - vals[0])
        b = vals[1] - a * vals[0]
        if a != 1 and all(vals[i + 1] == a * vals[i] + b for i in range(k - 1)):
            c = b / (1 - a)
            return {"kind": "affine", "u": sp.simplify(a ** n * (vals[0] - c) + c),
                    "rec": (rf"u_{{n+1}} = {tex(a * Symbol('u_n') + b)}", f"u(n+1) = {txt(a * Symbol('u_n') + b)}"),
                    "why": T("Chaque terme vaut %(a)s fois le précédent, plus %(b)s.", a=txt(a), b=txt(b))}
    if k >= 5:
        A, B = sp.symbols("A B")
        sol = sp.solve([vals[2] - A * vals[1] - B * vals[0], vals[3] - A * vals[2] - B * vals[1]], [A, B], dict=True)
        if sol and len(sol[0]) == 2:
            a, b = sol[0][A], sol[0][B]
            if all(vals[i + 2] == a * vals[i + 1] + b * vals[i] for i in range(k - 2)):
                un1, un = Symbol("u_{n+1}"), Symbol("u_n")
                rec = (rf"u_{{n+2}} = {tex(a * un1 + b * un)}", f"u(n+2) = {txt(a * Symbol('u(n+1)') + b * Symbol('u(n)'))}")
                f = sp.Function("u")
                u = None
                try:
                    with time_limit(3):
                        u = _power_sum(sp.simplify(sp.rsolve(f(n + 2) - a * f(n + 1) - b * f(n), f(n), {f(0): vals[0], f(1): vals[1]})), n)
                    if u is not None and sp.count_ops(u) > 40:
                        u = None
                except Exception:
                    u = None
                why = (T("Chaque terme est la somme des deux précédents (comme la suite de Fibonacci).") if (a, b) == (1, 1) else
                       T("Chaque terme se calcule à partir des deux précédents."))
                return {"kind": "rec2", "u": u, "rec": rec, "why": why, "ab": (a, b)}
    if all(v.is_Integer and v > 1 for v in vals):
        i0 = int(sp.primepi(vals[0]))
        if sp.isprime(int(vals[0])) and all(int(v) == sp.prime(i0 + j) for j, v in enumerate(vals)):
            return {"kind": "primes", "u": None, "rec": None, "i0": i0, "why": T("Ce sont les nombres premiers successifs.")}
    for s0 in range(0, 21):
        if all(v == sp.factorial(s0 + j) for j, v in enumerate(vals)):
            return {"kind": "fact", "u": sp.factorial(n + s0), "rec": None, "why": T("Ce sont les factorielles successives.")}
    return None


def _sequence_terms(g, vals, count):
    """The ``count`` terms that follow ``vals`` under the rule ``g``."""
    n = Symbol("n", integer=True, nonnegative=True)
    k = len(vals)
    if g["kind"] == "rec2":
        a, b = g["ab"]
        out = list(vals)
        while len(out) < k + count:
            out.append(a * out[-1] + b * out[-2])
        return out[k:]
    if g["kind"] == "primes":
        return [sp.Integer(sp.prime(g["i0"] + k + j)) for j in range(count)]
    return [sp.simplify(g["u"].subs(n, k + j)) for j in range(count)]


def _sequence_formula(g):
    """(latex, text) of the general term, its index starting at 0 or 1, whichever reads simpler; or None."""
    if g.get("u") is None:
        return None
    n = Symbol("n", integer=True, nonnegative=True)
    best = None
    for start in (pick(0, 1), pick(1, 0)):
        u = g["u"].subs(n, n - start)
        u = min((sp.expand(u), sp.factor(u), sp.simplify(u)), key=sp.count_ops)
        if best is None or sp.count_ops(u) < sp.count_ops(best[1]):
            best = (start, u)
    start, u = best
    u = _power_sum(u, n)
    letter = pick("u", "a")
    return (rf"{letter}_n = {tex(u)},\quad n \geq {start}", f"{letter}_n = {txt(u)}, n ≥ {start}")


def _sequence_from_terms(q, low, res):
    m = (re.match(r"^(?:quels?\s+sont\s+)?(?:le\s+|les\s+)?(?:\d+\s+)?(?:termes?|nombres?)\s+suivants?\s*(?:de\s+(?:la\s+suite\s+)?|dans\s+(?:la\s+suite\s+)?|:)?\s*(.+)$", low)
         or re.match(r"^(?:continuer|compl[eé]ter|prolonger|continue|complete|extend)\s+(?:la\s+suite\s+|the\s+sequence\s+)?:?\s*(.+)$", low)
         or re.match(r"^(?:la\s+)?suite\s+:?\s*(-?\d.*)$", low)
         or re.match(r"^(?:what\s+(?:comes|is)\s+next(?:\s+in)?|(?:the\s+)?next\s+(?:\d+\s+)?(?:terms?|numbers?)(?:\s+(?:of|in|after))?)\s*(?:the\s+sequence\s+)?:?\s*(.+)$", low)
         or re.match(r"^(?:the\s+)?sequence\s+:?\s*(-?\d.*)$", low)
         or re.match(r"^((?:-?\d+(?:\.\d+)?\s*,\s*){3,}-?\d+(?:\.\d+)?)\s*(?:,\s*)?(?:\.\.\.|…|\?|,)$", low))
    if not m:
        return False
    vals = _terms_list(m.group(1), least=3)
    if vals is None:
        return False
    if len(vals) < 4 and not low.startswith(("suite", "sequence", "the sequence", "la suite")):
        raise ParseError(T("Donnez au moins quatre termes pour deviner la suite."))
    g = _guess_sequence(vals)
    shown = ", ".join(txt(v) for v in vals)
    res.interpretation(", ".join(tex(v) for v in vals) + r",\ \ldots", shown + ", …")
    if g is None:
        raise ParseError(T("Je ne reconnais pas de règle simple pour la suite %(s)s.", s=shown))
    nxt = _sequence_terms(g, vals, 3)
    res.add(T("Termes suivants"), item(latex=", ".join(tex(v) for v in nxt) + r",\ \ldots", text=", ".join(txt(v) for v in nxt) + ", …"),
            primary=True)
    form = _sequence_formula(g)
    if form:
        res.add(T("Terme général"), item(latex=form[0], text=form[1]))
    rule = [note(g["why"])]
    if g.get("rec"):
        rule.append(item(latex=g["rec"][0], text=g["rec"][1]))
    res.add(T("Règle"), rule)
    res.add(T("Remarque"), note(T("Une suite finie se prolonge de bien des façons : voici la règle la plus simple trouvée.")))
    allv = vals + nxt
    if all(v.is_real for v in allv):
        res.add(T("Tracé"), {"plot": _dots(list(range(len(allv))), allv, pick("u", "a") + "_n", T("Termes de la suite"))})
    return True


# ================================================================== generating functions

def _up_tex(e):
    return sp.latex(e, order="rev-lex")


def _up_txt(e):
    return sp.sstr(e, order="rev-lex").replace("**", "^")


def _gf_item(F, x):
    """F(x) with its polynomials in increasing powers: x/(1 − x − x²)."""
    num, den = sp.fraction(F)
    factors = []
    for f in sp.Mul.make_args(den):
        base, e = (f.base, f.exp) if f.is_Pow else (f, 1)
        if base.is_Add and base.subs(x, 0).is_negative and getattr(e, "is_Integer", False):
            base = sp.expand(-base)
            if e % 2:
                num = -num
            f = sp.Pow(base, e, evaluate=False) if e != 1 else base
        factors.append(f)
    den = sp.Mul(*factors, evaluate=False) if len(factors) > 1 else factors[0]
    num = sp.factor(num)
    if den == 1:
        return item(latex=rf"F(x) = {_up_tex(num)}", text=f"F(x) = {_up_txt(num)}")
    dt = _up_txt(den)
    return item(latex=rf"F(x) = \frac{{{_up_tex(num)}}}{{{_up_tex(den)}}}",
                text=f"F(x) = {'(' + _up_txt(num) + ')' if num.is_Add else _up_txt(num)}/{dt if den.is_Pow or den.is_Symbol else '(' + dt + ')'}")


def _tidy_fraction(F, x):
    """-1/(2x − 1) -> 1/(1 − 2x): a denominator with a positive constant term."""
    num, den = sp.fraction(sp.cancel(sp.together(F)))
    if den.subs(x, 0).is_negative:
        num, den = sp.expand(-num), sp.expand(-den)
    num, den = sp.factor(num), sp.factor(den)
    if den.subs(x, 0).is_negative:          # factor() may flip it back: keep the expanded form
        den = sp.expand(-den) if sp.expand(-den).subs(x, 0).is_positive else den
        num = -num if sp.expand(-den).subs(x, 0).is_negative else num
    return num / den if den != 1 else num


def _rec2_generating(u0, u1, a, b, x):
    """u_{n+2} = a u_{n+1} + b u_n: F(x) = (u0 + (u1 − a u0) x) / (1 − a x − b x²), with the derivation."""
    F = _tidy_fraction((u0 + (u1 - a * u0) * x) / (1 - a * x - b * x ** 2), x)
    rows = [note(T("On multiplie la relation par x^(n+2) et on somme pour n ≥ 0 :")),
            item(latex=rf"F(x) - {tex(u0)} - {tex(u1)}x = {tex(a)}x\,\bigl(F(x) - {tex(u0)}\bigr) + {tex(b)}x^2 F(x)".replace("+ -", "- "),
                 text=f"F(x) − {u0} − {u1}x = {a}x (F(x) − {u0}) + {b}x² F(x)"),
            note(T("On isole F(x) :")),
            _gf_item(F, x)]
    return F, rows


def handle_generating_function(q, res):
    low = q.lower().replace("’", "'").strip().rstrip(" ?")
    m = (re.match(r"^(?:la\s+)?(?:fonction|s[eé]rie)\s+g[eé]n[eé]ratrice\s+(?:ordinaire\s+)?(?:de\s+la\s+suite\s+|de\s+|des\s+|du\s+)(.+)$", low)
         or re.match(r"^(?:the\s+)?(?:ordinary\s+)?generating\s+function\s+(?:of|for)\s+(?:the\s+sequence\s+)?(.+)$", low))
    if not m:
        return False
    body = m.group(1).strip()
    x = Symbol("x")
    n = Symbol("n", integer=True, nonnegative=True)
    if re.fullmatch(r"(?:la\s+suite\s+de\s+|the\s+|de\s+)?fibonacci(?:\s+(?:numbers|sequence))?|(?:(?:des\s+)?nombres\s+de\s+)?fibonacci", body):
        res.interpretation(r"F(x) = \sum_{n \geq 0} F_n x^n,\quad F_0 = 0,\ F_1 = 1,\ F_{n+2} = F_{n+1} + F_n",
                           "F(x) = Σ F_n x^n (Fibonacci)")
        F, rows = _rec2_generating(S.Zero, S.One, 1, 1, x)
        res.add(T("Fonction génératrice"), _gf_item(F, x), primary=True)
        res.add(T("Calcul"), rows)
        dev = sp.series(F, x, 0, 9).removeO()
        res.add(T("Développement"), item(latex=_up_tex(dev) + r" + \ldots", text=_up_txt(dev) + " + …"))
        res.add(T("Rayon de convergence"), item(latex=r"R = \frac{\sqrt{5} - 1}{2} = \frac{1}{\varphi}", text="R = (√5 − 1)/2 = 1/φ",
                                                caption=T("plus petite racine en module de 1 − x − x²")))
        return True
    if re.fullmatch(r"(?:-?\d+\s*,\s*){2,}-?\d+(?:\s*,\s*(?:\.\.\.|…))?", body):
        vals = [sp.Integer(v) for v in re.findall(r"-?\d+", body)]
        g = _guess_sequence(vals)
        if not g:
            raise ParseError(T("Je ne reconnais pas la règle de cette suite."))
        res.interpretation(r"\sum_{n \geq 0} u_n x^n,\quad (u_n) = " + ", ".join(map(str, vals)) + r", \ldots", "Σ u_n x^n")
        if g["kind"] == "rec2":
            a, b = g["ab"]
            F, rows = _rec2_generating(vals[0], vals[1], a, b, x)
            res.add(T("Fonction génératrice"), _gf_item(F, x), primary=True)
            res.add(T("Calcul"), [note(g["why"])] + rows)
            return True
        if g.get("u") is None:
            raise ParseError(T("Je ne reconnais pas la règle de cette suite."))
        body = f"u_n = {sp.sstr(g['u'])}"
    mm = re.match(r"^(?:[a-z]\s*_?\s*\{?n\}?|[a-z]\s*\(\s*n\s*\))\s*=\s*(.+)$", body)
    expr_txt = mm.group(1) if mm else body
    try:
        u = parse_math(expr_txt).subs(Symbol("n"), n)
    except ParseError:
        return False
    if not u.free_symbols <= {n}:
        return False
    cond = None
    if u.is_polynomial(n):                   # Σ n^k x^n = (x d/dx)^k 1/(1 − x)
        poly, s_ = sp.Poly(u, n), S.Zero
        for (k,), c in poly.terms():
            g_ = 1 / (1 - x)
            for _ in range(k):
                g_ = x * sp.diff(g_, x)
            s_ += c * g_
        cond = sp.Abs(x) < 1
    else:
        with time_limit(6):
            s_ = sp.summation(u * x ** n, (n, 0, oo))
        if isinstance(s_, sp.Piecewise):
            s_, cond = s_.args[0]
    if s_.has(sp.Sum):
        raise ParseError(T("Pas de forme close trouvée pour cette somme."))
    F = _tidy_fraction(sp.factor(sp.simplify(s_)), x)
    res.interpretation(rf"\sum_{{n \geq 0}} {paren_tex(u)}\, x^n", f"Σ ({txt(u)}) x^n")
    res.add(T("Fonction génératrice"), _gf_item(F, x), primary=True)
    if cond is not None and cond is not sp.true:
        res.add(T("Domaine de validité"), item(latex=tex(cond), text=txt(cond)))
    res.add(T("Premiers termes"), item(latex=", ".join(tex(u.subs(n, k)) for k in range(8)) + r", \ldots",
                                        text=", ".join(txt(u.subs(n, k)) for k in range(8)) + ", …"))
    return True
