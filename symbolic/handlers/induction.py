"""Proofs by induction (« par récurrence »): sums, divisibility, inequalities, sequences."""

from __future__ import annotations

import re

import sympy as sp
from sympy import S, Symbol, oo

from ..i18n import T
from ..parsing import ParseError, parse_math, split_relation, split_top
from .common import (colon, item, _lang_is_fr, note, num_str, paren_tex, parse_display, _set_text, _subscripts_to_text,
                     tex, _TextPrinter, txt)


# ================================================================== proofs by induction (« par récurrence »)

_INDUCTION_VERB = re.compile(
    r"(?:(?:montre[rz]?|d[ée]montre[rz]?|prouve[rz]?|[ée]tabli[rs]|justifie[rz]?)\s+(?:par\s+r[ée]currence\s+)?que|"
    r"(?:show|prove)\s+(?:by\s+(?:mathematical\s+)?induction\s+)?that|"
    r"(?:montre[rz]?|d[ée]montre[rz]?|prouve[rz]?)\s+par\s+r[ée]currence|(?:show|prove)\s+by\s+(?:mathematical\s+)?induction)\s*:?\s*", re.I)
_INDUCTION_WORD = re.compile(r"r[ée]currence|induction", re.I)
_FOR_ALL_N = re.compile(
    r"\s*,?\s*(?:pour\s+tout\s+(?:entier\s+(?:naturel\s+)?)?n|quel\s+que\s+soit\s+(?:l'entier\s+)?n|"
    r"for\s+(?:all|every|each|any)\s+(?:(?:positive|nonnegative|non-negative)\s+)?(?:integers?\s+|natural\s+numbers?\s+)?n)"
    r"(?:\s*(?:≥|>=|⩾)\s*(\d+)|\s*(?:∈|dans|in)\s*(?:ℕ|N)(\*)?|\s+(non\s+nul|≠\s*0))?\s*,?\s*", re.I)
_REL_SPLIT = re.compile(r"(<=|>=|≤|≥|⩽|⩾|<|>|=)")


def _ind_rel(op):
    return {"<=": "≤", "⩽": "≤", ">=": "≥", "⩾": "≥"}.get(op, op)


def _ind_tex_rel(op):
    return {"≤": r"\leq", "≥": r"\geq", "<": "<", ">": ">", "=": "="}[op]


def _ind_holds(a, op, b):
    """Truth of a op b for exact numbers, or None when it cannot be decided."""
    d = sp.nsimplify(sp.simplify(a - b))
    if not d.is_number:
        return None
    if op == "=":
        return d == 0
    v = float(sp.N(d, 30))
    return {"≤": v <= 1e-25, "≥": v >= -1e-25, "<": v < -1e-25, ">": v > 1e-25}[op] if abs(v) > 1e-25 or op in ("≤", "≥") else False


def _ind_at(E, n, shift=1):
    """(latex, text) of E with n replaced by (n + shift) as written: 7^{n+1} − 1, (n + 1)^3 − (n + 1)."""
    hole = Symbol("zzhole")
    e = E.subs(n, hole)
    lt, tt = tex(e), txt(e)
    inner_l, inner_t = f"n + {shift}", f"n + {shift}"
    lt = re.sub(r"\^\{zzhole\}", "^{" + inner_l + "}", lt)
    lt = re.sub(r"(?<![\w{])zzhole(?=\s*(?:!|\^|\\cdot|$|[)\s+\-=]))", r"\\left(" + inner_l + r"\\right)", lt)
    lt = lt.replace("zzhole", inner_l)
    tt = re.sub(r"\^zzhole\b", "^(" + inner_t + ")", tt)
    tt = tt.replace("zzhole", f"({inner_t})")
    return lt, tt


def _ind_w(text, val=None):
    """(latex, text) of the expression ``text`` as the user wrote it, with n replaced by ``val`` (« n+1 », « 0 »)."""
    s_ = text if val is None else re.sub(r"(?<![A-Za-z_])n(?![A-Za-z_])", f"({val})", text)
    try:
        e = parse_display(s_, local={"n": Symbol("n")})
        lt = re.sub(r"(?<![\w.}^_])1 \\cdot ", "", sp.latex(e, order="none", ln_notation=True))
        tt = re.sub(r"(?<=- )1\*(?=[\w(])", "", _TextPrinter({"order": "none"}).doprint(e)).replace("**", "^")
        return lt, tt
    except Exception:
        return None


def _ind_next(text, E, n):
    """E at n + 1: SymPy's form when it reads well (2^n for 2^(n−1), (n + 1)(n + 2)/2), else the written one
    ((n + 1)^3 − (n + 1) rather than −n + (n + 1)^3 − 1, 4 − 3/2^(n+1) rather than 4 − 3·2^(−n−1))."""
    ev = E.subs(n, n + 1)
    et = txt(ev)
    written = _ind_w(text, "n+1") if text else None
    if written and ("^(-" in et or (ev.is_Add and len(ev.args) != len(E.args) if E.is_Add else ev.is_Add)
                    or (et.startswith("-") and not written[1].startswith("-"))):
        return written
    return tex(ev), et


def _ptxt(e):
    """Plain text of a factor: parentheses around sums."""
    return f"({txt(e)})" if e.is_Add else txt(e)


def _ind_output(res, claim_tex, claim_text, n0, init, hered, verdict, extra=None):
    """The three parts of a proof by induction, or the counter-example when the statement is false."""
    res.interpretation(rf"\mathcal{{P}}(n) : {claim_tex},\quad n \geq {n0}" if _lang_is_fr() else
                       rf"\mathcal{{P}}(n): {claim_tex},\quad n \geq {n0}",
                       f"P(n){colon()}{claim_text}, n ≥ {n0}")
    kind, data = verdict
    if kind == "proved":
        res.add(T("Résultat"), note(T("La propriété P(n) est vraie pour tout entier n ≥ %(n)s.", n=n0)), primary=True)
    elif kind == "false":
        res.add(T("Résultat"), note(T("La propriété est fausse : elle n'est pas vérifiée pour n = %(k)s.", k=data)), primary=True)
    else:
        res.add(T("Résultat"), note(T("Hérédité non établie automatiquement ; la propriété est vérifiée pour n de %(a)s à %(b)s.",
                                      a=n0, b=data)), primary=True)
    res.add(T("Initialisation"), init)
    if kind == "false" and extra:
        res.add(T("Contre-exemple"), extra)
        extra = None
    if kind != "false" or hered:
        if hered:
            res.add(T("Hérédité"), hered)
    if kind == "proved":
        res.add(T("Conclusion"), note(T("P(%(n)s) est vraie et P(n) entraîne P(n + 1) : par récurrence, P(n) est vraie pour tout n ≥ %(n)s.",
                                        n=n0)))
    return True


def _ind_first_failure(check, n0, upto=40):
    """The first n in [n0, n0 + upto] where ``check(n)`` is False, or None."""
    for k in range(n0, n0 + upto + 1):
        try:
            ok = check(k)
        except (ZeroDivisionError, ValueError, TypeError, OverflowError):
            return None
        if ok is False:
            return k
    return None


def _ind_sum(claim, n, n0_given, res):
    """1 + 2 + … + n = n(n+1)/2, Σ_{k=1}^{n} k² = …, « somme des k^2 pour k de 1 à n » = …"""
    rel = split_relation(claim)
    if not rel or rel[1] != "=":
        return False
    lhs, rhs = rel[0].strip(), rel[2].strip()
    k = Symbol("k", integer=True)
    ms = (re.match(r"^(?:Σ|\\sum)\s*_?\{?\s*([a-z])\s*=\s*(-?\d+)\s*\}?\s*\^?\s*\{?\s*n\s*\}?\s*(.+)$", lhs)
          or re.match(r"^(?:la\s+)?(?:somme|sum)\s+(?:des?|of)\s+(.+?)\s+(?:pour|for)\s+([a-z])\s*(?:allant\s+)?(?:de|from|=)\s*(-?\d+)\s*(?:à|a|to|\.\.)\s*n$",
                      lhs, re.I))
    if ms:
        if ms.re.pattern.startswith("^(?:Σ"):
            var, k0, body = ms.group(1), int(ms.group(2)), ms.group(3)
        else:
            body, var, k0 = ms.group(1), ms.group(2), int(ms.group(3))
        a = parse_math(body, local={var: k, "n": n}).subs(Symbol(var), k)
        if a.has(n):
            return False
        firsts = None
    elif re.search(r"\.\.\.|…|⋯|\\cdots|\\ldots", lhs):
        mm = re.match(r"^(.+?)\s*\+\s*(?:\.\.\.|…|⋯|\\cdots|\\ldots)\s*\+\s*(.+)$", lhs)
        if not mm:
            return False
        firsts = [parse_math(t_) for t_ in split_top(mm.group(1), ("+",)) if t_.strip()]
        last = parse_math(mm.group(2), local={"n": n})
        last = last.subs({s_: n for s_ in last.free_symbols if s_.name == "n"})
        if not last.has(n) or not firsts:
            return False
        a = last.subs(n, k)
        k0 = next((c for c in range(-1, 4) if all(sp.simplify(a.subs(k, c + i) - f_) == 0 for i, f_ in enumerate(firsts))), None)
        if k0 is None:
            raise ParseError(T("Les premiers termes ne suivent pas le terme général %(a)s.", a=txt(last)))
    else:
        return False
    F = parse_math(rhs, local={"n": n})
    F = F.subs({s_: n for s_ in F.free_symbols if s_.name == "n"})
    n0 = n0_given if n0_given is not None else max(k0, 0)
    S_of = lambda m_: sp.summation(a, (k, k0, m_))
    shown_sum = (rf"\sum_{{k={k0}}}^{{n}} {tex(a)}" if firsts is None else
                 " + ".join(tex(f_) for f_ in firsts) + r" + \cdots + " + tex(a.subs(k, n)))
    WF = _ind_w(rhs) or (tex(F), txt(F))
    WF1 = _ind_next(rhs, F, n)
    claim_tex = rf"{shown_sum} = {WF[0]}"
    claim_text = f"{lhs} = {WF[1]}"
    # initialisation
    s0, f0 = sp.simplify(S_of(n0)), sp.simplify(F.subs(n, n0))
    terms0 = [a.subs(k, i) for i in range(k0, n0 + 1)]
    init = [item(latex=rf"n = {n0} : \quad " + (" + ".join(tex(t_) for t_ in terms0) if len(terms0) <= 4 else tex(s0)) + f" = {tex(s0)}"
                       rf",\qquad {tex(F)}\big|_{{n={n0}}} = {tex(f0)}",
                 text=f"n = {n0}{colon()}{txt(s0)} = {txt(f0)}")]
    counter = lambda m_: item(latex=rf"n = {m_} : \quad S_{{{m_}}} = {tex(sp.simplify(S_of(m_)))} \neq {tex(sp.simplify(F.subs(n, m_)))}",
                              text=f"n = {m_}{colon()}S = {txt(sp.simplify(S_of(m_)))} ≠ {txt(sp.simplify(F.subs(n, m_)))}")
    if s0 != f0:
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", n0))
    # heredity: S(n+1) = S(n) + a(n+1)
    nxt = a.subs(k, n + 1)
    combined = sp.factor(sp.together(F + nxt))
    target = F.subs(n, n + 1)
    ok = sp.simplify(F + nxt - target) == 0
    hered = [note(T("Supposons P(n) vraie pour un entier n ≥ %(n)s.", n=n0)),
             item(latex=rf"S_{{n+1}} = S_n + {paren_tex(nxt)} = {WF[0]} + {paren_tex(nxt)}",
                  text=f"S(n+1) = S(n) + {_ptxt(nxt)} = {WF[1]} + {_ptxt(nxt)}",
                  caption=T("on ajoute le terme de rang n + 1")),
             item(latex=rf"= {tex(combined)}", text=f"= {txt(combined)}", caption=T("hypothèse de récurrence, puis factorisation")),
             item(latex="= " + WF1[0], text="= " + WF1[1],
                  caption=T("c'est l'expression annoncée au rang n + 1 : P(n + 1) est vraie"))]
    if not ok:
        bad = _ind_first_failure(lambda m_: sp.simplify(S_of(m_) - F.subs(n, m_)) == 0, n0)
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", bad) if bad is not None else ("open", n0 + 40),
                           [counter(bad)] if bad is not None else None)
    return _ind_output(res, claim_tex, claim_text, n0, init, hered, ("proved", None))


def _ind_divisible(claim, n, n0_given, res):
    """« 7^n − 1 est divisible par 6 », « 3 divise n^3 − n », "4^n + 2 is a multiple of 3"."""
    m = (re.match(r"^(.+?)\s+(?:est\s+divisible\s+par|est\s+(?:un\s+)?multiple\s+de|is\s+divisible\s+by|is\s+a\s+multiple\s+of)\s+(\d+)$", claim, re.I)
         or re.match(r"^(\d+)\s+(?:divise|divides)\s+(.+)$", claim, re.I))
    if not m:
        return False
    if m.group(1).isdigit() and not m.group(2).isdigit():
        d, body = int(m.group(1)), m.group(2)
    else:
        body, d = m.group(1), int(m.group(2))
    if d < 2:
        return False
    E = parse_math(body, local={"n": n})
    E = E.subs({s_: n for s_ in E.free_symbols if s_.name == "n"})
    if E.free_symbols - {n}:
        return False
    n0 = n0_given if n0_given is not None else 0
    W = _ind_w(body) or (tex(E), txt(E))
    W1 = _ind_next(body, E, n)
    W0 = _ind_w(body, str(n0)) or (tex(E.subs(n, n0)), txt(E.subs(n, n0)))
    claim_tex = rf"{d} \mid {W[0]}"
    claim_text = f"{d} | {W[1]}"
    e0 = sp.simplify(E.subs(n, n0))
    div0 = e0.is_Integer and e0 % d == 0
    init = [item(latex=rf"n = {n0} : \quad {W0[0]} = {tex(e0)}" + (rf" = {d} \times {tex(e0 / d)}" if div0 else ""),
                 text=f"n = {n0}{colon()}{W0[1]} = {txt(e0)}" + (f" = {d} × {txt(e0 / d)}" if div0 else ""),
                 caption=None if div0 else T("%(v)s n'est pas divisible par %(d)s", v=txt(e0), d=d))]
    counter = lambda m_: item(latex=rf"n = {m_} : \quad {tex(sp.simplify(E.subs(n, m_)))} = {d} \times {sp.Integer(E.subs(n, m_)) // d} + "
                                    rf"{sp.Integer(E.subs(n, m_)) % d}",
                              text=f"n = {m_}{colon()}{txt(sp.simplify(E.subs(n, m_)))} = {d} × {sp.Integer(E.subs(n, m_)) // d} + {sp.Integer(E.subs(n, m_)) % d}")
    if not (e0.is_Integer and e0 % d == 0):
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", n0))
    # E(n+1) = q·E(n) + R(n) with R(n)/d visibly an integer (integer coefficients in n and the powers b^n)
    nxt = sp.expand(sp.powsimp(sp.expand(E.subs(n, n + 1), power_exp=True)), power_exp=True)
    bases = {S.One}
    for p_ in E.atoms(sp.Pow):
        if p_.exp.has(n) and p_.base.is_Integer:
            c = sp.Poly(p_.exp, n).coeffs()[0] if p_.exp.is_polynomial(n) and sp.Poly(p_.exp, n).degree() == 1 else None
            if c is not None and c.is_Integer and c > 0:
                bases.add(p_.base ** c)
    found = None
    for q_ in sorted(bases, key=lambda v: -v):
        R = sp.expand(nxt - q_ * sp.expand(E, power_exp=True), power_exp=True)
        Rd = sp.expand(R / d)
        gens = sorted({p_ for p_ in Rd.atoms(sp.Pow) if p_.exp.has(n)}, key=str)
        X = [Symbol(f"zzx{i}") for i in range(len(gens))]
        poly = Rd.xreplace(dict(zip(gens, X)))
        try:
            coeffs = sp.Poly(poly, n, *X).coeffs() if poly.free_symbols else [poly]
        except sp.PolynomialError:
            continue
        if all(c.is_Integer for c in coeffs):
            found = (q_, R, Rd)
            break
    if not found:
        bad = _ind_first_failure(lambda m_: sp.Integer(E.subs(n, m_)) % d == 0, n0)
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", bad) if bad is not None else ("open", n0 + 40),
                           [counter(bad)] if bad is not None else None)
    q_, R, Rd = found
    kq = Symbol("k") * q_ * d
    hered = [note(T("Supposons P(n) vraie pour un entier n ≥ %(n)s : il existe un entier k tel que %(e)s = %(d)s k.", n=n0, e=W[1], d=d)),
             item(latex=rf"{W1[0]} = {tex(nxt)}", text=f"{W1[1]} = {txt(nxt)}",
                  caption=T("on écrit l'expression au rang n + 1")),
             item(latex=(rf"= {tex(q_)}\left({W[0]}\right) + {paren_tex(R)}" if q_ != 1 else rf"= \left({W[0]}\right) + {paren_tex(R)}"),
                  text=f"= {txt(q_)}({W[1]}) + {txt(R)}" if q_ != 1 else f"= ({W[1]}) + {txt(R)}",
                  caption=T("on fait apparaître l'expression au rang n")),
             item(latex=rf"= {tex(q_ * d * Symbol('k') + R)} = {d}\left({tex(q_ * Symbol('k') + Rd)}\right)",
                  text=f"= {txt(q_ * d * Symbol('k') + R)} = {d}({txt(q_ * Symbol('k') + Rd)})",
                  caption=T("hypothèse de récurrence ; la parenthèse est un entier, donc P(n + 1) est vraie"))]
    del kq
    return _ind_output(res, claim_tex, claim_text, n0, init, hered, ("proved", None))


def _ind_inequality(claim, n, n0_given, res):
    """2^n ≥ n + 1, n! ≥ 2^(n−1), 3^n > n^2 for n ≥ 2: A(n+1) = q(n) A(n) and q(n) B(n) ≥ B(n+1)."""
    parts = _REL_SPLIT.split(claim)
    if len(parts) != 3 or parts[1] == "=":
        return False
    L, op, Rr = parse_math(parts[0], local={"n": n}), _ind_rel(parts[1]), parse_math(parts[2], local={"n": n})
    L = L.subs({s_: n for s_ in L.free_symbols if s_.name == "n"})
    Rr = Rr.subs({s_: n for s_ in Rr.free_symbols if s_.name == "n"})
    if (L.free_symbols | Rr.free_symbols) != {n}:
        return False
    big, small, strict = (L, Rr, op == ">") if op in ("≥", ">") else (Rr, L, op == "<")
    big_w, small_w = (parts[0], parts[2]) if op in ("≥", ">") else (parts[2], parts[0])
    gop = ">" if strict else "≥"
    n0 = n0_given if n0_given is not None else 0
    WL, WR = _ind_w(parts[0]) or (tex(L), txt(L)), _ind_w(parts[2]) or (tex(Rr), txt(Rr))
    claim_tex = rf"{WL[0]} {_ind_tex_rel(op)} {WR[0]}"
    claim_text = f"{WL[1]} {op} {WR[1]}"
    b0, s0 = sp.simplify(big.subs(n, n0)), sp.simplify(small.subs(n, n0))
    init_ok = _ind_holds(b0, gop, s0)
    l0, r0 = sp.simplify(L.subs(n, n0)), sp.simplify(Rr.subs(n, n0))
    WL0, WR0 = _ind_w(parts[0], str(n0)), _ind_w(parts[2], str(n0))
    side = lambda w_, v_: (w_[0] + " = " if w_ and w_[0] != tex(v_) else "") + tex(v_)
    init = [item(latex=rf"n = {n0} : \quad {side(WL0, l0)} \;{_ind_tex_rel(op)}\; {side(WR0, r0)}",
                 text=f"n = {n0}{colon()}{txt(l0)} {op} {txt(r0)}",
                 caption=None if init_ok else T("faux")),]
    numeric = lambda m_: _ind_holds(sp.simplify(big.subs(n, m_)), gop, sp.simplify(small.subs(n, m_)))
    neg = {"≥": "<", ">": "≤"}[gop]
    counter = lambda m_: item(latex=rf"n = {m_} : \quad {tex(sp.simplify(big.subs(n, m_)))} {_ind_tex_rel(neg)} {tex(sp.simplify(small.subs(n, m_)))}",
                              text=f"n = {m_}{colon()}{txt(sp.simplify(big.subs(n, m_)))} {neg} {txt(sp.simplify(small.subs(n, m_)))}")
    if not init_ok:
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", n0))
    q_ = sp.simplify(sp.combsimp(big.subs(n, n + 1) / big))
    if q_.has(sp.Pow) and any(p_.exp.has(n) for p_ in q_.atoms(sp.Pow)) or q_.has(sp.factorial, sp.gamma):
        q_ = None
    hered = None
    if q_ is not None:
        npos = Symbol("n", integer=True, positive=True)
        D = sp.simplify((q_ * small - small.subs(n, n + 1)))
        r_ = sp.simplify(sp.combsimp(small.subs(n, n + 1) / small)) if small != 0 else None
        cond = None
        sn1_l, sn1_t = _ind_next(small_w, small, n)
        sn1_pl, sn1_pt = (rf"\left({sn1_l}\right)", f"({sn1_t})") if small.subs(n, n + 1).is_Add else (sn1_l, sn1_t)
        if D.is_polynomial(n):
            Dp = sp.expand(D)
            bad = sp.solveset(Dp < 0, n, sp.Interval(n0, oo))
            if bad is S.EmptySet:
                roots = [r_ for r_ in sp.Poly(Dp, n).real_roots()] if sp.Poly(Dp, n).degree() > 0 else []
                top_r = max(roots, key=float) if roots else None
                cap = (T("positif ou nul pour n ≥ %(n)s : sa plus grande racine vaut %(r)s", n=n0,
                         r=txt(top_r) + ("" if top_r.is_Rational else f" ≈ {num_str(sp.N(top_r, 6), 4)[0]}"))
                       if roots else T("positif ou nul pour n ≥ %(n)s", n=n0))
                cond = [item(latex=rf"{tex(q_)}\,{paren_tex(small)} - {sn1_pl} = {tex(Dp)}",
                             text=f"{_ptxt(q_)}·{_ptxt(small)} - {sn1_pt} = {txt(Dp)}", caption=cap)]
        if cond is None and r_ is not None and not any(p_.exp.has(n) for p_ in r_.atoms(sp.Pow)) and not r_.has(sp.factorial, sp.gamma) and \
                all(_ind_holds(small.subs(n, m_), ">", 0) for m_ in range(n0, n0 + 30)):
            diff = sp.factor(sp.simplify(q_ - r_))      # q·B(n) ≥ B(n+1) ⟺ q ≥ B(n+1)/B(n) when B(n) > 0
            bad = sp.solveset(diff < 0, n, sp.Interval(n0, oo))
            if bad is S.EmptySet:
                cond = [item(latex=rf"{paren_tex(q_)}\,{paren_tex(small)} - {sn1_pl} = {paren_tex(small)}\left({tex(diff)}\right)",
                             text=f"{_ptxt(q_)}·{_ptxt(small)} - {sn1_pt} = {_ptxt(small)}·({txt(diff)})",
                             caption=T("positif ou nul pour n ≥ %(n)s", n=n0))]
        if cond and all(_ind_holds(q_.subs(n, m_), ">", 0) for m_ in range(n0, n0 + 30)):
            bn1_l, bn1_t = _ind_next(big_w, big, n)
            hered = [note(T("Supposons P(n) vraie pour un entier n ≥ %(n)s.", n=n0)),
                     item(latex=rf"{bn1_l} = {paren_tex(q_)} \times {paren_tex(big)} {_ind_tex_rel(gop)} {paren_tex(q_)}\,{paren_tex(small)}",
                          text=f"{bn1_t} = {_ptxt(q_)} × {_ptxt(big)} {gop} {_ptxt(q_)}·{_ptxt(small)}",
                          caption=T("hypothèse de récurrence, multipliée par %(q)s > 0", q=txt(q_)))] + cond + \
                    [item(latex=rf"{bn1_l} {_ind_tex_rel(gop)} {sn1_l}", text=f"{bn1_t} {gop} {sn1_t}",
                          caption=T("donc P(n + 1) est vraie"))]
    if not hered:
        bad = _ind_first_failure(numeric, n0)
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", bad) if bad is not None else ("open", n0 + 40),
                           [counter(bad)] if bad is not None else None)
    return _ind_output(res, claim_tex, claim_text, n0, init, hered, ("proved", None))


def _ind_recurrence_data(data):
    """(name, n0, u0, f(x)) from « u_0 = 1, u_{n+1} = 0.5 u_n + 2 » (any order, « et », u(n) spellings), or None."""
    data = _subscripts_to_text(data)
    data = re.sub(r"^(?:soit\s+)?(?:la\s+suite\s+)?\(?\s*[a-z]_?\{?n\}?\s*\)?\s*(?:la\s+suite\s+)?(?:d[ée]finie\s+(?:sur\s+\S+\s+)?par|defined\s+by)\s*:?\s*",
                  "", data.strip(), flags=re.I)
    name = n0 = u0 = f = None
    x = Symbol("x")
    for part in split_top(data, (",", ";")):
        for piece in re.split(r"\s+(?:et|and)\s+", part):
            piece = piece.strip(" .")
            mi = re.fullmatch(r"([a-z])_?\{?(\d+)\}?\s*=\s*(.+)", piece)
            mr = re.fullmatch(r"([a-z])_?\{\s*n\s*\+\s*1\s*\}\s*=\s*(.+)", piece) or re.fullmatch(r"([a-z])_n\+1\s*=\s*(.+)", piece)
            if mr:
                name = mr.group(1)
                body = re.sub(rf"\b{name}_?\{{?n\}}?(?![\w{{+])", "x", mr.group(2))
                f = parse_math(body, local={"x": x})
            elif mi:
                name, n0, u0 = mi.group(1), int(mi.group(2)), parse_math(mi.group(3))
            elif piece:
                return None
    if f is None or u0 is None or f.free_symbols - {x}:
        return None
    exact = lambda e_: e_.xreplace({fl: sp.nsimplify(fl, rational=True) for fl in e_.atoms(sp.Float)})
    return name, n0, exact(sp.nsimplify(u0) if u0.is_Float else u0), exact(f)


def _ind_sequence(claim, data, n, n0_given, res):
    """Claims on u_n for u_{n0} = a, u_{n+1} = f(u_n): an explicit formula, bounds, monotonicity (chains such as 0 ≤ u_n ≤ u_{n+1} ≤ 4)."""
    rd = _ind_recurrence_data(data)
    if not rd:
        return False
    name, n0, u0, f = rd
    x, y = Symbol("x"), Symbol("y")
    if n0_given is not None and n0_given != n0:
        return False
    c = _subscripts_to_text(claim)
    c = re.sub(rf"\b{name}_?\{{\s*n\s*\+\s*1\s*\}}|\b{name}_n\+1\b", " y ", c)
    c = re.sub(rf"\b{name}_?\{{?n\}}?(?![\w{{+])", " x ", c)
    pieces = _REL_SPLIT.split(c)
    if len(pieces) < 3:
        return False
    terms = [parse_math(p_, local={"x": x, "y": y, "n": n}) for p_ in pieces[0::2]]
    terms = [t_.subs({s_: n for s_ in t_.free_symbols if s_.name == "n"}) for t_ in terms]
    ops = [_ind_rel(o_) for o_ in pieces[1::2]]
    show = lambda e_: e_.subs({x: Symbol(f"{name}_n"), y: Symbol(f"{name}_" + "{n+1}")})
    showt = lambda e_: txt(e_.subs({x: Symbol(f"{name}_n"), y: Symbol(f"{name}_(n+1)")}))
    claim_tex = "".join(tex(show(t_)) + (f" {_ind_tex_rel(ops[i])} " if i < len(ops) else "") for i, t_ in enumerate(terms))
    claim_text = "".join(showt(t_) + (f" {ops[i]} " if i < len(ops) else "") for i, t_ in enumerate(terms))
    u1 = sp.simplify(f.subs(x, u0))
    terms_at = lambda k_val, nxt_val, nn: [sp.simplify(t_.subs({x: k_val, y: nxt_val, n: nn})) for t_ in terms]
    seq = [u0]
    for _ in range(45):
        seq.append(sp.nsimplify(sp.N(f.subs(x, seq[-1]), 40)) if len(seq) > 6 else sp.simplify(f.subs(x, seq[-1])))

    def holds_at(i):
        vals = terms_at(seq[i], seq[i + 1], n0 + i)
        return all(_ind_holds(vals[j], ops[j], vals[j + 1]) for j in range(len(ops)))

    init_vals = terms_at(u0, u1, n0)
    init = [item(latex=rf"{name}_{{{n0}}} = {tex(u0)}" + (rf",\quad {name}_{{{n0 + 1}}} = f({tex(u0)}) = {tex(u1)}" if any(t_.has(y) for t_ in terms) else "")
                 + r",\qquad " + " ".join(tex(v_) + (f" {_ind_tex_rel(ops[i])} " if i < len(ops) else "") for i, v_ in enumerate(init_vals)),
                 text=f"{name}_{n0} = {txt(u0)}" + (f", {name}_{n0 + 1} = {txt(u1)}" if any(t_.has(y) for t_ in terms) else "")
                 + "".join(txt(v_) + (f" {ops[i]} " if i < len(ops) else "") for i, v_ in enumerate(init_vals)).join([", ", ""]))]
    counter = lambda m_: item(latex=rf"{name}_{{{m_}}} = {tex(seq[m_ - n0])}" + (rf",\quad {name}_{{{m_ + 1}}} = {tex(seq[m_ - n0 + 1])}"
                                                                                  if any(t_.has(y) for t_ in terms) else ""),
                              text=f"{name}_{m_} = {txt(seq[m_ - n0])}")
    if not holds_at(0):
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", n0))
    fx = Symbol("x")
    f_tex = rf"f(x) = {tex(f)}"
    # an explicit formula u_n = E(n)
    if len(terms) == 2 and ops == ["="] and terms[0] == x and terms[1].has(n) and not terms[1].has(x, y):
        E = terms[1]
        WE = _ind_w(pieces[2]) or (tex(E), txt(E))
        WE1 = _ind_next(pieces[2], E, n)
        WE0 = _ind_w(pieces[2], str(n0)) or (tex(E.subs(n, n0)), txt(E.subs(n, n0)))
        claim_tex, claim_text = rf"{name}_n = {WE[0]}", f"{name}_n = {WE[1]}"
        init = [item(latex=rf"{name}_{{{n0}}} = {tex(u0)},\qquad {WE0[0]} = {tex(sp.simplify(E.subs(n, n0)))}",
                     text=f"{name}_{n0} = {txt(u0)}, {WE0[1]} = {txt(sp.simplify(E.subs(n, n0)))}")]
        hole = Symbol("zzhole")
        img = sp.simplify(f.subs(x, E))
        ok = sp.simplify(img - E.subs(n, n + 1)) == 0
        hered = [note(T("Supposons P(n) vraie pour un entier n ≥ %(n)s : %(u)s_n = %(e)s.", n=n0, u=name, e=txt(E))),
                 item(latex=rf"{name}_{{n+1}} = " + tex(f.subs(x, hole)).replace("zzhole", rf"\left({WE[0]}\right)"),
                      text=f"{name}_(n+1) = " + txt(f.subs(x, hole)).replace("zzhole", f"({WE[1]})"),
                      caption=T("on remplace %(u)s_n par l'expression supposée", u=name)),
                 item(latex=rf"= {tex(img)} = {WE1[0]}", text=f"= {txt(img)} = {WE1[1]}",
                      caption=T("c'est l'expression annoncée au rang n + 1 : P(n + 1) est vraie"))]
        if ok:
            return _ind_output(res, claim_tex, claim_text, n0, init, hered, ("proved", None))
        bad = _ind_first_failure(lambda i: holds_at(i - n0), n0, 40)
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", bad) if bad is not None else ("open", n0 + 40),
                           [counter(bad)] if bad is not None else None)
    if any(t_.has(n) for t_ in terms) or not all(t_.is_number or t_ in (x, y) for t_ in terms):
        return False
    # bounds and monotonicity: read the chain in increasing order
    if all(o_ in ("≥", ">") for o_ in ops):
        terms, ops = terms[::-1], [{"≥": "≤", ">": "<"}[o_] for o_ in ops[::-1]]
    if not all(o_ in ("≤", "<") for o_ in ops) or terms.count(x) != 1 or terms.count(y) > 1:
        return False
    ix = terms.index(x)
    iy = terms.index(y) if y in terms else None
    if iy is not None and abs(iy - ix) != 1:
        return False
    lo_i, hi_i = min(ix, iy if iy is not None else ix), max(ix, iy if iy is not None else ix)
    lo = terms[lo_i - 1] if lo_i > 0 else None
    hi = terms[hi_i + 1] if hi_i + 1 < len(terms) else None
    lo_strict = lo is not None and ops[lo_i - 1] == "<"
    hi_strict = hi is not None and ops[hi_i] == "<"
    I = sp.Interval(lo if lo is not None else -oo, hi if hi is not None else oo, lo_strict or lo is None, hi_strict or hi is None)
    dom = sp.calculus.util.continuous_domain(f, x, S.Reals)
    if not I.is_subset(dom):
        return False
    try:
        increasing = sp.is_increasing(f, I, x) if iy is not None or True else None
        strictly = sp.is_strictly_increasing(f, I, x)
    except (NotImplementedError, TypeError, ValueError):
        increasing = strictly = None
    df = sp.simplify(sp.diff(f, x))
    hyp = note(T("Supposons P(n) vraie pour un entier n ≥ %(n)s.", n=n0))
    mono_item = item(latex=rf"{f_tex},\quad f'(x) = {tex(df)}", text=f"f(x) = {txt(f)}, f'(x) = {txt(df)}",
                     caption=T("f est croissante sur %(i)s", i=_set_text(I)))
    if iy is None:
        # P(n): lo ≤ u_n ≤ hi — f maps I into I
        hered = None
        if increasing:
            fl = sp.simplify(f.subs(x, lo)) if lo is not None else None
            fh = sp.simplify(f.subs(x, hi)) if hi is not None else None
            okl = lo is None or _ind_holds(fl, "≥", lo) and (not lo_strict or strictly or _ind_holds(fl, ">", lo))
            okh = hi is None or _ind_holds(fh, "≤", hi) and (not hi_strict or strictly or _ind_holds(fh, "<", hi))
            if okl and okh:
                lt = [f"f({tex(lo)})" if lo is not None else None, f"{name}_{{n+1}}", f"f({tex(hi)})" if hi is not None else None]
                sop_l = "<" if lo_strict and strictly else r"\leq"
                sop_h = "<" if hi_strict and strictly else r"\leq"
                chain = (rf"{lt[0]} {sop_l} " if lo is not None else "") + lt[1] + (rf" {sop_h} {lt[2]}" if hi is not None else "")
                vals = ((rf"f({tex(lo)}) = {tex(fl)} \geq {tex(lo)}" if lo is not None else "") +
                        (r",\quad " if lo is not None and hi is not None else "") +
                        (rf"f({tex(hi)}) = {tex(fh)} \leq {tex(hi)}" if hi is not None else ""))
                tch = ((f"f({txt(lo)}) {'<' if lo_strict and strictly else '≤'} " if lo is not None else "") + f"{name}_(n+1)" +
                       (f" {'<' if hi_strict and strictly else '≤'} f({txt(hi)})" if hi is not None else ""))
                tvals = ", ".join(([f"f({txt(lo)}) = {txt(fl)} ≥ {txt(lo)}"] if lo is not None else []) +
                                  ([f"f({txt(hi)}) = {txt(fh)} ≤ {txt(hi)}"] if hi is not None else []))
                hered = [hyp, mono_item,
                         item(latex=rf"{name}_n \in {tex(I)} \implies {chain}", text=tch,
                              caption=T("on applique f, croissante, à l'encadrement de %(u)s_n", u=name)),
                         item(latex=vals, text=tvals, caption=T("donc P(n + 1) est vraie"))]
        if hered is None:
            try:
                rng = sp.calculus.util.function_range(f, x, I)
            except (NotImplementedError, ValueError, TypeError):
                rng = None
            if rng is not None and rng.is_subset(I):
                hered = [hyp, item(latex=rf"{f_tex},\quad f\left({tex(I)}\right) = {tex(rng)} \subset {tex(I)}",
                                   text=f"f({_set_text(I)}) = {_set_text(rng)} ⊂ {_set_text(I)}",
                                   caption=T("image de l'intervalle par f (variations de f)")),
                         item(latex=rf"{name}_n \in {tex(I)} \implies {name}_{{n+1}} = f({name}_n) \in {tex(I)}",
                              text=f"{name}_(n+1) = f({name}_n) ∈ {_set_text(I)}", caption=T("donc P(n + 1) est vraie"))]
    else:
        # P(n): lo ≤ u_n ≤ u_{n+1} ≤ hi (or u_{n+1} ≤ u_n): apply the increasing f to the whole chain
        hered = None
        if increasing:
            fl = sp.simplify(f.subs(x, lo)) if lo is not None else None
            fh = sp.simplify(f.subs(x, hi)) if hi is not None else None
            okl = lo is None or _ind_holds(fl, "≥", lo)
            okh = hi is None or _ind_holds(fh, "≤", hi)
            mono_strict = ops[min(ix, iy)] == "<"
            if okl and okh and (not mono_strict or strictly) and not lo_strict and not hi_strict:
                a_, b_ = (f"{name}_{{n+1}}", f"{name}_{{n+2}}") if ix < iy else (f"{name}_{{n+2}}", f"{name}_{{n+1}}")
                mid = "<" if mono_strict else r"\leq"
                chain = ((rf"f({tex(lo)}) \leq " if lo is not None else "") + rf"{a_} {mid} {b_}" + (rf" \leq f({tex(hi)})" if hi is not None else ""))
                vals = ((rf"f({tex(lo)}) = {tex(fl)} \geq {tex(lo)}" if lo is not None else "") +
                        (r",\quad " if lo is not None and hi is not None else "") +
                        (rf"f({tex(hi)}) = {tex(fh)} \leq {tex(hi)}" if hi is not None else ""))
                at_, bt_ = (f"{name}_(n+1)", f"{name}_(n+2)") if ix < iy else (f"{name}_(n+2)", f"{name}_(n+1)")
                tch = ((f"f({txt(lo)}) ≤ " if lo is not None else "") + f"{at_} {'<' if mono_strict else '≤'} {bt_}" +
                       (f" ≤ f({txt(hi)})" if hi is not None else ""))
                tvals = ", ".join(([f"f({txt(lo)}) = {txt(fl)} ≥ {txt(lo)}"] if lo is not None else []) +
                                  ([f"f({txt(hi)}) = {txt(fh)} ≤ {txt(hi)}"] if hi is not None else []))
                hered = [hyp, mono_item,
                         item(latex=chain, text=tch, caption=T("on applique f, croissante, à toute la chaîne d'inégalités")),
                         *([item(latex=vals, text=tvals, caption=T("donc P(n + 1) est vraie"))] if vals else
                           [note(T("donc P(n + 1) est vraie"))])]
    if not hered:
        bad = _ind_first_failure(lambda i: holds_at(i - n0), n0, 40)
        return _ind_output(res, claim_tex, claim_text, n0, init, None, ("false", bad) if bad is not None else ("open", n0 + 40),
                           [counter(bad)] if bad is not None else None)
    return _ind_output(res, claim_tex, claim_text, n0, init, hered, ("proved", None))


def handle_induction(q, res):
    if not _INDUCTION_WORD.search(q) and not _FOR_ALL_N.search(q):
        return False
    mv = _INDUCTION_VERB.search(q)
    if not mv:
        return False
    if not _INDUCTION_WORD.search(q) and not re.search(r"divis|multiple|\.\.\.|…", q, re.I):
        return False
    data, claim = q[:mv.start()].strip(" ,.;:"), q[mv.end():].strip(" .")
    claim = re.sub(r"^(?:par\s+r[ée]currence|by\s+(?:mathematical\s+)?induction)\s*(?:que|that)?\s*", "", claim, flags=re.I)
    md = re.search(r"\s+(?:avec|où|sachant\s+que|lorsque|si|where|with|given\s+that|if)\s+(?=[a-z]_?\{?\(?\d)", claim, re.I)
    if md:
        data, claim = (data + ", " if data else "") + claim[md.end():], claim[:md.start()]
    n0_given = None
    mf = _FOR_ALL_N.search(claim)
    while mf:
        if mf.group(1):
            n0_given = int(mf.group(1))
        elif mf.group(2) or mf.group(3):
            n0_given = 1
        claim = (claim[:mf.start()] + " " + claim[mf.end():]).strip(" ,")
        mf = _FOR_ALL_N.search(claim)
    claim = re.sub(r"^(?:la\s+propri[ée]t[ée]\s+)?(?:P\s*\(\s*n\s*\)\s*:\s*)?", "", claim, flags=re.I).strip()
    if not claim:
        return False
    n = Symbol("n", integer=True)
    if data:
        return _ind_sequence(claim, data, n, n0_given, res)
    return bool(_ind_divisible(claim, n, n0_given, res) or _ind_sum(claim, n, n0_given, res)
                or _ind_inequality(claim, n, n0_given, res))
