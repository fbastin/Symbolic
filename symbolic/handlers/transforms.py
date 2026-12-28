"""Integral transforms (Laplace, Fourier) and Fourier series."""

from __future__ import annotations

import re

import sympy as sp
from sympy import Integral, Symbol

from .. import plotting
from .. import steps as st
from ..i18n import T
from ..parsing import ParseError, parse_math, pick_var
from .common import colon, extract_range, _function_text, item, _lead_cmd, note, parse_display, tex, txt


# ================================================================== integral transforms

_TRANSFORM_CMDS = [
    ("ilaplace", r"transform[eé]e\s+de\s+laplace\s+inverse|transform[eé]e\s+inverse\s+de\s+laplace|"
                 r"inverse\s+laplace(?:\s+transform)?|laplace\s+inverse"),
    ("laplace", r"transform[eé]e\s+de\s+laplace|laplace\s+transform|laplace"),
    ("ifourier", r"transform[eé]e\s+de\s+fourier\s+inverse|transform[eé]e\s+inverse\s+de\s+fourier|"
                 r"inverse\s+fourier(?:\s+transform)?|fourier\s+inverse"),
    ("fourier", r"transform[eé]e\s+de\s+fourier|fourier\s+transform|fourier"),
]


def handle_integral_transforms(q, res):
    for kind, pat in _TRANSFORM_CMDS:
        m = _lead_cmd(q, pat)
        if not m:
            continue
        text = m.group(1)
        f = parse_math(text)
        shown = tex(parse_display(text))
        names = {s.name for s in f.free_symbols}
        if kind == "laplace":
            t = Symbol("t") if "t" in names else pick_var(f)
            s = Symbol("s") if "s" not in names else Symbol("p")
            res.interpretation(rf"\mathcal{{L}}\left\{{{shown}\right\}}({tex(s)})", f"laplace({text})")

            def compute(f=f, t=t, s=s, shown=shown):
                out = sp.laplace_transform(f, t, s)
                if not isinstance(out, tuple) or out[0].has(sp.LaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                F, a = out[0], out[1]
                if F.has(sp.LaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                out = [item(latex=rf"\mathcal{{L}}\left\{{{shown}\right\}}({tex(s)}) = {tex(sp.simplify(F))}",
                            text=txt(sp.simplify(F)))]
                if a.is_finite:
                    out.append(item(latex=rf"\operatorname{{Re}}({tex(s)}) > {tex(a)}",
                                    text=f"Re({s}) > {a}", caption=T("Domaine de convergence")))
                return out
        elif kind == "ilaplace":
            s = Symbol("s") if "s" in names else pick_var(f)
            t = Symbol("t")
            res.interpretation(rf"\mathcal{{L}}^{{-1}}\left\{{{shown}\right\}}({tex(t)})", f"ilaplace({text})")

            def compute(f=f, s=s, t=t, shown=shown):
                residues = _residue_sum(f, s, t, shown)
                if residues is not None:
                    return residues
                g = sp.inverse_laplace_transform(f, s, t)
                if g.has(sp.InverseLaplaceTransform):
                    return note(T("Pas de forme close trouvée."))
                g = sp.simplify(g.subs(sp.Heaviside(t), 1))
                return item(latex=rf"\mathcal{{L}}^{{-1}}\left\{{{shown}\right\}}({tex(t)}) = {tex(g)}",
                            text=txt(g), caption=T("pour t > 0"))
        else:
            fwd = kind == "fourier"
            x = pick_var(f, ("x", "t", "k", "w")) if fwd else pick_var(f, ("k", "w", "x", "t"))
            out_var = Symbol("k" if fwd else "x") if (("k" if fwd else "x") not in names) else Symbol("w")
            op = r"\mathcal{F}" if fwd else r"\mathcal{F}^{-1}"
            res.interpretation(rf"{op}\left\{{{shown}\right\}}({tex(out_var)})", f"{kind}({text})")

            def compute(f=f, x=x, k=out_var, shown=shown, fwd=fwd, op=op):
                F = _fourier(f, x, Symbol(k.name, real=True), fwd)
                if F is None:
                    return note(T("Pas de forme close trouvée."))
                return item(latex=rf"{op}\left\{{{shown}\right\}}({tex(k)}) = {tex(F)}", text=txt(F),
                            caption=T("convention : F(k) = ∫ f(x) e^(−2iπkx) dx") if fwd
                            else T("convention : f(x) = ∫ F(k) e^(2iπkx) dk"))
        pod = res.pod(T("Résultat"), compute, budget=12, primary=True)
        if kind == "laplace":
            res.attach_steps(pod, lambda: st.laplace_steps(f, t, s))
        return True
    return False


def _residue_sum(F, s, t, shown):
    """L⁻¹{N/D} when D is irreducible of degree ≥ 5 with simple roots (1/(s⁷ + s + 1)): no closed form, but
    f(t) = Σ N(r)/D′(r) e^(rt) over the roots r of D, exactly and with the roots computed numerically. SymPy's own
    attempt runs out of time on these. None for anything else."""
    N, D = sp.fraction(sp.cancel(sp.together(F)))
    if not (N.is_polynomial(s) and D.is_polynomial(s)) or (N.free_symbols | D.free_symbols) - {s}:
        return None
    Pn, Pd = sp.Poly(N, s), sp.Poly(D, s)
    if Pd.degree() < 5 or Pn.degree() >= Pd.degree():
        return None
    _, factors = sp.factor_list(Pd)
    if len(factors) != 1 or factors[0][1] != 1:
        return None
    r = sp.Symbol("r")
    dD = Pd.diff(s)
    term = sp.cancel(Pn.as_expr().subs(s, r) / dD.as_expr().subs(s, r))
    eq = sp.Eq(Pd.as_expr().subs(s, r), 0)
    exact = item(latex=rf"\mathcal{{L}}^{{-1}}\left\{{{shown}\right\}}({tex(t)}) = \sum_{{{tex(eq)}}} "
                       rf"{tex(term * sp.exp(r * t))}",
                 text=T("somme, sur les racines r de %(p)s = 0, de %(f)s", p=txt(Pd.as_expr().subs(s, r)),
                        f=txt(term * sp.exp(r * t))),
                 caption=T("somme sur les %(n)s racines (simples) r du dénominateur", n=Pd.degree()))
    parts = []
    for z in Pd.nroots(n=15):
        a, b = sp.re(z), sp.im(z)
        if b < 0:
            continue
        c = sp.N(Pn.eval(z) / dD.eval(z), 15)
        if b == 0:
            parts.append(sp.Float(sp.re(c), 6) * sp.exp(sp.Float(a, 6) * t))
        else:
            parts.append(2 * sp.exp(sp.Float(a, 6) * t) * (sp.Float(sp.re(c), 6) * sp.cos(sp.Float(b, 6) * t)
                                                            - sp.Float(sp.im(c), 6) * sp.sin(sp.Float(b, 6) * t)))
    approx = sp.Add(*parts, evaluate=False)
    return [exact, item(latex=rf"\approx {tex(approx)}", text=f"≈ {txt(approx)}", caption=T("pour t > 0"))]


def _fourier(f, x, k, forward=True):
    """SymPy's Fourier transform silently assumes k > 0 for some inputs (1/(1+x²) gives π e^(−2πk)):
    the transform is computed for k > 0 and, from f(−x), for k < 0, then put back together."""
    tr = sp.fourier_transform if forward else sp.inverse_fourier_transform
    kp = Symbol(k.name, positive=True)
    Fp, Fn = tr(f, x, kp), tr(f.subs(x, -x), x, kp)
    if any(F.has(sp.FourierTransform, sp.InverseFourierTransform) for F in (Fp, Fn)):
        return None
    pos, neg = sp.simplify(Fp.subs(kp, k)), sp.simplify(Fn.subs(kp, -k))
    if sp.simplify(pos - neg) == 0:
        return pos
    if sp.simplify(Fp - Fn) == 0:
        return sp.simplify(Fp.subs(kp, sp.Abs(k)))
    return sp.Piecewise((pos, k > 0), (neg, True))


# ================================================================== Fourier series

_FOURIER_SERIES = (r"(?:d[eé]veloppement\s+en\s+)?s[eé]ries?\s+de\s+fourier\s+en\s+(?:cosinus|sinus)|"
                   r"(?:d[eé]veloppement\s+en\s+)?s[eé]ries?\s+de\s+(?:cosinus|sinus)|fourier\s+(?:cosine|sine)\s+series|"
                   r"(?:half[- ]range\s+)?(?:cosine|sine)\s+series|coefficients\s+de\s+fourier|fourier\s+coefficients|"
                   r"(?:[eé]galit[eé]|formule|identit[eé]|th[eé]or[eè]me|relation)\s+de\s+parseval|"
                   r"parseval'?s?\s+(?:identity|theorem|equality|formula|relation)|"
                   r"(?:d[eé]veloppement\s+en\s+)?s[eé]ries?\s+de\s+fourier|fourier\s+series(?:\s+expansion)?|fourier\s+expansion")

# classic signals on [−π, π]: pieces (expression, start, end)
_X = Symbol("x")
_SIGNALS = [
    (r"(?:du\s+|d'un\s+|le\s+|un\s+)?(?:signal\s+)?(?:carr[eé]|cr[eé]neau)|(?:the\s+|a\s+)?square\s+(?:wave|signal)",
     lambda: [(sp.Integer(-1), -sp.pi, sp.Integer(0)), (sp.Integer(1), sp.Integer(0), sp.pi)], lambda: T("signal carré")),
    (r"(?:du\s+|d'un\s+|le\s+|un\s+)?(?:signal\s+)?triangulaire|(?:the\s+|a\s+)?triangle\s+(?:wave|signal)|(?:the\s+|a\s+)?triangular\s+wave",
     lambda: [(-_X, -sp.pi, sp.Integer(0)), (_X, sp.Integer(0), sp.pi)], lambda: T("signal triangulaire")),
    (r"(?:du\s+|d'un\s+|le\s+|un\s+)?(?:signal\s+(?:en\s+)?)?dent\s+de\s+scie|(?:the\s+|a\s+)?sawtooth(?:\s+(?:wave|signal))?",
     lambda: [(_X, -sp.pi, sp.pi)], lambda: T("signal en dent de scie")),
    (r"(?:du\s+|d'un\s+|le\s+|un\s+)?(?:signal\s+)?sinuso[iï]dal\s+redress[eé]|(?:du\s+|d'un\s+|le\s+|un\s+)?sinus\s+redress[eé]"
     r"(?:\s+double\s+alternance)?|(?:the\s+|a\s+)?(?:full[- ]wave\s+)?rectified\s+sine(?:\s+wave)?",
     lambda: [(-sp.sin(_X), -sp.pi, sp.Integer(0)), (sp.sin(_X), sp.Integer(0), sp.pi)], lambda: T("sinus redressé")),
]


def _interval_brackets(text):
    """« ]-pi, pi] », « [0, pi[ », « (-pi, pi) » -> « [-pi, pi] »: the ends do not change a Fourier series."""
    return re.sub(r"(?<![\w)])[\[\](]\s*([^\[\]()]*?(?:\([^()]*\)[^\[\]()]*?)*)\s*[,;]\s*([^\[\]()]*?(?:\([^()]*\)[^\[\]()]*?)*)\s*[\[\])](?![\w(])",
                  r"[\1, \2]", text)


def _fourier_pieces(rest):
    """(pieces [(expr, a, b)], label as typed) for a named signal or a piecewise definition, else None."""
    for pat, make, label in _SIGNALS:
        if re.fullmatch(pat, rest.strip(), re.I):
            return make(), label()
    parts = re.split(r"\s*(?:;|\bet\b|\band\b)\s+(?=.*?(?:\bsur\b|\bon\b|\bsi\b|\bif\b))", rest.strip(), flags=re.I)
    if len(parts) < 2:
        return None
    pieces = []
    for part in parts:
        part = re.sub(r"^(?:f\s*\(\s*x\s*\)\s*=\s*|=\s*)", "", part.strip().rstrip(","), flags=re.I)
        m = re.match(r"^(.+?)\s*(?:,\s*)?(?:\bsur\b|\bon\b)\s*\[\s*(.+?)\s*,\s*(.+?)\s*\]$", part, re.I)
        m2 = re.match(r"^(.+?)\s*(?:,\s*)?(?:\bsi\b|\bif\b|\bpour\b|\bfor\b)\s*(.+?)\s*<=?\s*x\s*<=?\s*(.+)$", part, re.I)
        m = m or m2
        if not m:
            return None
        pieces.append((parse_math(m.group(1)), parse_math(m.group(2)), parse_math(m.group(3))))
    pieces.sort(key=lambda p: float(p[1]))
    if any(sp.simplify(p[2] - q_[1]) != 0 for p, q_ in zip(pieces, pieces[1:])):
        raise ParseError(T("Les morceaux doivent se suivre sans trou ni chevauchement."))
    return pieces, None


def _piecewise(pieces, x):
    if len(pieces) == 1:
        return pieces[0][0].subs(_X, x)
    return sp.Piecewise(*[(e.subs(_X, x), x < b) for e, a, b in pieces[:-1]], (pieces[-1][0].subs(_X, x), True))


def handle_fourier_series(q, res):
    m = _lead_cmd(q, _FOURIER_SERIES)
    if not m:
        return False
    head = m.group(0)[:len(m.group(0)) - len(m.group(1))].lower()
    kind = ("cos" if re.search(r"cosinus|cosine", head) else "sin" if re.search(r"sinus|sine", head) else "full")
    parseval = "parseval" in head
    rest = re.sub(r"^(?:pour|for|de|of|du|d')\s*", "", m.group(1).strip(), flags=re.I)
    terms = 5
    mt = re.search(r"\s*,?\s*(?:(?:avec|with|to|jusqu'à|à)\s+)?(\d+)\s+(?:termes|terms|harmoniques|harmonics)\s*$",
                   rest, re.I)
    if mt:
        terms, rest = max(1, min(int(mt.group(1)), 30)), rest[:mt.start()]
    # « f 2π-périodique (impaire) telle que f(x) = … sur … », « the 2π-periodic function f(x) = … on … »
    period = None
    mper = re.match(r"^(?:la\s+fonction\s+|the\s+function\s+|the\s+|une\s+fonction\s+)?(?:f\s+)?(.+?)[- ]?(?:p[eé]riodique|periodic)"
                    r"(?:\s+(?:impaire|paire|odd|even))?(?:\s+function)?\s*(?:,\s*)?(?:avec|telle\s+que|tel\s+que|d[eé]finie\s+par|o[uù]|"
                    r"with|such\s+that|defined\s+by|given\s+by|where)?\s*(?:f\s*\(\s*x\s*\)\s*=\s*)?(.+)$", rest, re.I)
    if mper:
        period, rest = parse_math(mper.group(1)), mper.group(2)
    mp = re.search(r"\s*,?\s*(?:de\s+|of\s+|with\s+|avec\s+)?(?:p[eé]riode|period)\s+(.+?)\s*$", rest, re.I)
    if mp:
        period, rest = parse_math(mp.group(1)), rest[:mp.start()]
    rest = _interval_brackets(rest)
    named = _fourier_pieces(rest)
    if named:
        pieces, signal = named
        x = _X
        a, b = pieces[0][1], pieces[-1][2]
        f = _piecewise(pieces, x)
        if signal:
            shown_tex, shown_txt = rf"\text{{{signal}}}", signal
        else:
            shown_tex = r"\begin{cases} " + r" \\ ".join(
                rf"{tex(e)} & \text{{{T('sur')}}}\ [{tex(lo_)}, {tex(hi_)}]" for e, lo_, hi_ in pieces) + r" \end{cases}"
            shown_txt = ", ".join(f"{txt(e)} {T('sur')} [{txt(lo_)}, {txt(hi_)}]" for e, lo_, hi_ in pieces)
    else:
        body, var_name, lo, hi = extract_range(rest)
        body = _function_text(body)
        f = parse_math(body)
        x = Symbol(var_name) if var_name else pick_var(f)
        if lo is not None:
            a, b = parse_math(lo), parse_math(hi)
        elif period is not None:
            a, b = (-period / 2, period / 2) if kind == "full" else (sp.Integer(0), period / 2)
        else:
            a, b = (-sp.pi, sp.pi) if kind == "full" else (sp.Integer(0), sp.pi)
        pieces = [(f.subs(x, _X), a, b)]
        shown_tex, shown_txt = tex(parse_display(body)), body
    if not (a.is_real and b.is_real and b > a):
        raise ParseError(T("Intervalle invalide."))
    if kind != "full" and a != 0:
        raise ParseError(T("Une série en cosinus ou en sinus se calcule sur un intervalle [0, L]."))
    L = (b - a) / 2 if kind == "full" else b
    w = sp.pi / L
    n = Symbol("n", integer=True, positive=True)
    title = {"full": T(r"\text{série de Fourier de } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]", f=shown_tex, a=tex(a), b=tex(b)),
             "cos": T(r"\text{série de Fourier en cosinus de } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]", f=shown_tex, a=tex(a),
                      b=tex(b)),
             "sin": T(r"\text{série de Fourier en sinus de } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]", f=shown_tex, a=tex(a),
                      b=tex(b))}[kind]
    title_txt = {"full": T("série de Fourier de %(f)s sur [%(a)s, %(b)s]", f=shown_txt, a=txt(a), b=txt(b)),
                 "cos": T("série de Fourier en cosinus de %(f)s sur [%(a)s, %(b)s]", f=shown_txt, a=txt(a), b=txt(b)),
                 "sin": T("série de Fourier en sinus de %(f)s sur [%(a)s, %(b)s]", f=shown_txt, a=txt(a), b=txt(b))}[kind]
    if parseval:
        title = T(r"\text{égalité de Parseval pour } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]", f=shown_tex, a=tex(a), b=tex(b))
        title_txt = T("égalité de Parseval pour %(f)s sur [%(a)s, %(b)s]", f=shown_txt, a=txt(a), b=txt(b))
    res.interpretation(title, title_txt)
    if named:
        res.add(T("Définition"), [item(latex=rf"f(x) = {tex(e)}", text=f"f(x) = {txt(e)}",
                                       caption=T("sur [%(a)s, %(b)s]", a=txt(lo_), b=txt(hi_))) for e, lo_, hi_ in pieces])
    holder = {}

    def integral(g):
        return sum(sp.integrate(e.subs(_X, x) * g, (x, lo_, hi_)) for e, lo_, hi_ in pieces)

    def coefficients():
        if kind == "full":
            a0 = sp.simplify(integral(1) / (2 * L))
            an = sp.simplify(integral(sp.cos(n * w * x)) / L)
            bn = sp.simplify(integral(sp.sin(n * w * x)) / L)
        elif kind == "cos":
            a0, an, bn = sp.simplify(integral(1) / L), sp.simplify(2 * integral(sp.cos(n * w * x)) / L), sp.Integer(0)
        else:
            a0, an, bn = sp.Integer(0), sp.Integer(0), sp.simplify(2 * integral(sp.sin(n * w * x)) / L)
        if any(c.has(Integral) for c in (a0, an, bn)):
            return None
        (an, ex_a), (bn, ex_b) = _regular(an, n), _regular(bn, n)
        first = max([1] + [j + 1 for j in list(ex_a) + list(ex_b)])
        holder.update(a0=a0, an=an, bn=bn, first=first, ex_a=ex_a, ex_b=ex_b,
                      extra=sum(ex_a.get(j, an.subs(n, j)) * sp.cos(j * w * x) + ex_b.get(j, bn.subs(n, j)) * sp.sin(j * w * x)
                                for j in range(1, first)))
        rows = []

        def cap(ex):
            return T("pour n ≥ %(m)s", m=max(ex) + 1) if ex else None

        if kind != "sin":
            rows += [item(latex=rf"a_0 = {tex(a0)}", text=f"a0 = {txt(a0)}"), item(latex=rf"a_n = {tex(an)}", text=f"a_n = {txt(an)}", caption=cap(ex_a))]
            rows += [item(latex=rf"a_{{{j}}} = {tex(v)}", text=f"a_{j} = {txt(v)}") for j, v in sorted(ex_a.items())]
        if kind != "cos":
            rows += [item(latex=rf"b_n = {tex(bn)}", text=f"b_n = {txt(bn)}", caption=cap(ex_b))]
            rows += [item(latex=rf"b_{{{j}}} = {tex(v)}", text=f"b_{j} = {txt(v)}") for j, v in sorted(ex_b.items())]
        k = Symbol("k", integer=True, nonnegative=True)
        for name, c, ex in (("a", an, ex_a), ("b", bn, ex_b)):
            if c != 0 and c.has(n) and sp.simplify(c.subs(n, 2 * k + 2)) == 0:
                odd = sp.simplify(c.subs(n, 2 * k + 1))
                rows.append(item(latex=rf"{name}_{{2k+1}} = {tex(odd)},\quad {name}_{{2k}} = 0",
                                 text=f"{name}_(2k+1) = {txt(odd)}, {name}_(2k) = 0", caption=T("seuls les n impairs comptent")))
            elif c != 0 and c.has(n) and sp.simplify(c.subs(n, 2 * k + 3)) == 0:
                kk = Symbol("k", integer=True, positive=True)
                even = sp.simplify(c.subs(n, 2 * kk))
                odd_zero = all(v == 0 for j, v in ex.items() if j % 2)
                rows.append(item(latex=rf"{name}_{{2k}} = {tex(even)}" + (rf",\quad {name}_{{2k+1}} = 0" if odd_zero else ""),
                                 text=f"{name}_(2k) = {txt(even)}" + (f", {name}_(2k+1) = 0" if odd_zero else ""),
                                 caption=T("seuls les n pairs comptent")))
        return rows

    cpod = res.pod(T("Coefficients"), coefficients, budget=12, primary=parseval is False and kind == "full" and "coefficient" in head)
    if "a0" not in holder:
        res.add(T("Résultat"), note(T("Coefficients introuvables sous forme exacte.")), primary=True)
        return True
    res.attach_steps(cpod, lambda: st.fourier_steps([(e.subs(_X, x), lo_, hi_) for e, lo_, hi_ in pieces], x, kind, a, b, L, n,
                                                    holder, {"an": holder["ex_a"], "bn": holder["ex_b"]}, holder["first"]),
                     budget=8)
    a0, an, bn, first, extra = holder["a0"], holder["an"], holder["bn"], holder["first"], holder["extra"]
    general = sp.simplify(an * sp.cos(n * w * x) + bn * sp.sin(n * w * x))
    lead = a0 + extra
    series_tex = (tex(lead) + " + " if lead != 0 else "") + rf"\sum_{{n={first}}}^{{\infty}} {_paren(general)}"
    res.add(T("Série de Fourier"), item(latex=rf"f({tex(x)}) \sim {series_tex}",
                                        text=f"f({x}) ~ " + (f"{txt(lead)} + " if lead != 0 else "") +
                                        f"Σ_(n≥{first}) {txt(general)}"), primary=not parseval and "coefficient" not in head)

    def partial(N):
        return lead + sum(general.subs(n, k) for k in range(first, N + 1))

    def first_terms():
        s = partial(terms)
        return item(latex=rf"S_{{{terms}}}({tex(x)}) = {tex(s)}", text=f"S_{terms}({x}) = {txt(s)}")

    res.pod(T("Premiers termes"), first_terms, budget=4)
    if kind == "full":
        notes = []
        if an == 0 and a0 == 0:
            notes.append(note(T("Série en sinus : f est impaire sur l'intervalle.")))
        elif bn == 0:
            notes.append(note(T("Série en cosinus : f est paire sur l'intervalle.")))
        if notes:
            res.add(T("Propriété"), notes)
    else:
        res.add(T("Prolongement"), note(T("f est prolongée en une fonction paire de période %(p)s : seuls les cosinus restent.",
                                          p=txt(2 * L)) if kind == "cos" else
                                        T("f est prolongée en une fonction impaire de période %(p)s : seuls les sinus restent.",
                                          p=txt(2 * L))))
    res.pod(T("Convergence (Dirichlet)"), lambda: _dirichlet(pieces, kind, a, b), budget=4)
    if parseval:
        res.pod(T("Égalité de Parseval"), lambda: _parseval(pieces, kind, L, a, b, a0, an, bn, n) if first == 1 else None,
                budget=12, primary=True)

    def plot():
        if kind == "full":
            fa, fb = float(a), float(b)
            shown = f
        else:
            fa, fb = -float(b), float(b)
            g = f
            shown = sp.Piecewise((g, x >= 0), (g.subs(x, -x) if kind == "cos" else -g.subs(x, -x), True))
        return plotting.line_plot(x, [(tex(f) if not named else "f", shown), ("S_{5}", partial(5)), ("S_{20}", partial(20))],
                                  xrange=(fa, fb))

    res.pod(T("Tracé"), plot, budget=8)
    return True


def _ratio(e):
    """1/n^2 rather than n^(-2)."""
    num, den = sp.fraction(e)
    if den == 1:
        return txt(e)
    d = txt(den)
    return f"{txt(num)}/" + (f"({d})" if den.is_Add or den.is_Mul else d)


def _dirichlet(pieces, kind, a, b):
    """Where the series does not converge to f: the jumps of the periodic extension, and what it converges to."""
    def left(i, x0):
        return sp.limit(pieces[i][0], _X, x0, "-")

    def right(i, x0):
        return sp.limit(pieces[i][0], _X, x0, "+")

    rows = []
    for i in range(len(pieces) - 1):
        x0 = pieces[i][2]
        l_, r_ = left(i, x0), right(i + 1, x0)
        if sp.simplify(l_ - r_) != 0:
            rows.append(item(latex=rf"x = {tex(x0)}\colon\ \frac{{f({tex(x0)}^-) + f({tex(x0)}^+)}}{{2}} = {tex(sp.simplify((l_ + r_) / 2))}",
                             text=f"x = {txt(x0)}{colon()}{txt(sp.simplify((l_ + r_) / 2))}"))
    ends = []
    if kind == "full":
        fa, fb = right(0, a), left(len(pieces) - 1, b)
        if sp.simplify(fa - fb) != 0:
            ends = [item(latex=rf"x = {tex(a)},\ {tex(b)}\colon\ \frac{{f({tex(b)}^-) + f({tex(a)}^+)}}{{2}} = {tex(sp.simplify((fa + fb) / 2))}",
                         text=f"x = {txt(a)}, {txt(b)}{colon()}{txt(sp.simplify((fa + fb) / 2))}")]
    elif kind == "sin":
        for x0, v in ((a, right(0, a)), (b, left(len(pieces) - 1, b))):
            if sp.simplify(v) != 0:
                ends.append(item(latex=rf"x = {tex(x0)}\colon\ 0", text=f"x = {txt(x0)}{colon()}0",
                                 caption=T("le prolongement impair y saute")))
    rows += ends
    head = note(T("f est de classe C¹ par morceaux : la série converge vers f(x) là où f est continue, et vers la moyenne "
                  "des limites à gauche et à droite aux sauts."))
    if not rows:
        return [head, note(T("Le prolongement périodique est continu : la série converge vers f partout."))]
    return [head] + rows


def _parseval(pieces, kind, L, a, b, a0, an, bn, n):
    """Parseval's identity with its numbers, and the sum it gives."""
    if kind == "full":
        lhs = sp.simplify(sum(sp.integrate(e ** 2, (_X, lo, hi)) for e, lo, hi in pieces) / (2 * L))
        lhs_tex = rf"\frac{{1}}{{{tex(b - a)}}} \int_{{{tex(a)}}}^{{{tex(b)}}} f(x)^2\,dx"
    else:
        lhs = sp.simplify(sum(sp.integrate(e ** 2, (_X, lo, hi)) for e, lo, hi in pieces) / L)
        lhs_tex = rf"\frac{{1}}{{{tex(L)}}} \int_{{0}}^{{{tex(L)}}} f(x)^2\,dx"
    tn = sp.simplify((an ** 2 + bn ** 2) / 2)
    rows = [item(latex=rf"{lhs_tex} = a_0^2 + \frac{{1}}{{2}} \sum_{{n=1}}^{{\infty}} \left(a_n^2 + b_n^2\right)",
                 text="(1/(b − a)) ∫ f² = a0² + ½ Σ (a_n² + b_n²)"),
            item(latex=rf"{tex(lhs)} = {tex(a0 ** 2)} + \sum_{{n=1}}^{{\infty}} {_paren(tn)}",
                 text=f"{txt(lhs)} = {txt(a0 ** 2)} + Σ_(n≥1) {txt(tn)}")]
    # check numerically before deducing a sum from it
    total = sum(float(tn.subs(n, k)) for k in range(1, 4001))
    if abs(total - float(lhs - a0 ** 2)) > 2e-3 * max(1.0, abs(float(lhs))):
        return rows
    k = Symbol("k", integer=True, nonnegative=True)
    odd = sp.simplify(tn.subs(n, 2 * k + 2)) == 0
    term = sp.simplify(tn.subs(n, 2 * k + 1)) if odd else tn
    K, g = sp.factor_terms(term).as_independent(k if odd else n, as_Add=False)
    if K == 0 or not g.has(k if odd else n):
        return rows
    value = sp.simplify((lhs - a0 ** 2) / K)
    if odd:
        rows.append(item(latex=rf"\sum_{{k=0}}^{{\infty}} {tex(g)} = {tex(value)}", text=f"Σ_(k≥0) {_ratio(g)} = {txt(value)}",
                         caption=T("conséquence : seuls les n impairs comptent (n = 2k + 1)")))
    else:
        rows.append(item(latex=rf"\sum_{{n=1}}^{{\infty}} {tex(g)} = {tex(value)}", text=f"Σ_(n≥1) {_ratio(g)} = {txt(value)}",
                         caption=T("conséquence")))
    return rows


def _regular(c, n):
    """A coefficient valid for every n ≥ 1, or (its form for large n, {n: value} for the first n where it differs)."""
    c = sp.piecewise_fold(c)
    if not isinstance(c, sp.Piecewise):
        return c, {}
    general = next((e for e, cond in c.args if cond.subs(n, 10 ** 6) == sp.true), None)
    if general is None:
        return c, {}
    general = sp.simplify(general)
    extra = {}
    for j in range(1, 4):
        v, g = sp.simplify(c.subs(n, j)), general.subs(n, j)
        if not g.is_finite or sp.simplify(v - g) != 0:
            extra[j] = v
    return general, extra


def _paren(e):
    return rf"\left({tex(e)}\right)" if e.is_Add else tex(e)
