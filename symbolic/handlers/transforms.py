"""Integral transforms (Laplace, Fourier) and Fourier series."""

from __future__ import annotations

import re

import sympy as sp
from sympy import Integral, Symbol

from .. import plotting
from .. import steps as st
from ..i18n import T
from ..parsing import ParseError, parse_math, pick_var
from .common import extract_range, _function_text, item, _lead_cmd, note, parse_display, tex, txt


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

_FOURIER_SERIES = (r"(?:d[eé]veloppement\s+en\s+)?s[eé]ries?\s+de\s+fourier|fourier\s+series(?:\s+expansion)?|"
                   r"fourier\s+expansion")


def handle_fourier_series(q, res):
    m = _lead_cmd(q, _FOURIER_SERIES)
    if not m:
        return False
    rest = m.group(1)
    terms = 5
    mt = re.search(r"\s*,?\s*(?:(?:avec|with|to|jusqu'à|à)\s+)?(\d+)\s+(?:termes|terms|harmoniques|harmonics)\s*$",
                   rest, re.I)
    if mt:
        terms, rest = max(1, min(int(mt.group(1)), 30)), rest[:mt.start()]
    period = None
    mp = re.search(r"\s*,?\s*(?:de\s+|of\s+|with\s+|avec\s+)?(?:p[eé]riode|period)\s+(.+?)\s*$", rest, re.I)
    if mp:
        period, rest = parse_math(mp.group(1)), rest[:mp.start()]
    body, var_name, lo, hi = extract_range(rest)
    body = _function_text(body)
    f = parse_math(body)
    x = Symbol(var_name) if var_name else pick_var(f)
    if lo is not None:
        a, b = parse_math(lo), parse_math(hi)
    elif period is not None:
        a, b = -period / 2, period / 2
    else:
        a, b = -sp.pi, sp.pi
    if not (a.is_real and b.is_real and b > a):
        raise ParseError(T("Intervalle invalide."))
    L = (b - a) / 2
    w = sp.pi / L
    n = Symbol("n", integer=True, positive=True)
    res.interpretation(T(r"\text{série de Fourier de } %(f)s \text{ sur } \left[%(a)s,\, %(b)s\right]",
                         f=tex(parse_display(body)), a=tex(a), b=tex(b)),
                       T("série de Fourier de %(f)s sur [%(a)s, %(b)s]", f=body, a=txt(a), b=txt(b)))
    holder = {}

    def coefficients():
        a0 = sp.simplify(sp.integrate(f, (x, a, b)) / (2 * L))
        an = sp.simplify(sp.integrate(f * sp.cos(n * w * x), (x, a, b)) / L)
        bn = sp.simplify(sp.integrate(f * sp.sin(n * w * x), (x, a, b)) / L)
        if any(c.has(Integral) for c in (a0, an, bn)):
            return None
        holder.update(a0=a0, an=an, bn=bn)
        return [item(latex=rf"a_0 = {tex(a0)}", text=f"a0 = {txt(a0)}"),
                item(latex=rf"a_n = {tex(an)}", text=f"a_n = {txt(an)}"),
                item(latex=rf"b_n = {tex(bn)}", text=f"b_n = {txt(bn)}")]

    res.pod(T("Coefficients"), coefficients, budget=12)
    if "a0" not in holder:
        res.add(T("Résultat"), note(T("Coefficients introuvables sous forme exacte.")), primary=True)
        return True
    a0, an, bn = holder["a0"], holder["an"], holder["bn"]
    general = sp.simplify(an * sp.cos(n * w * x) + bn * sp.sin(n * w * x))
    series_tex = (tex(a0) + " + " if a0 != 0 else "") + rf"\sum_{{n=1}}^{{\infty}} {_paren(general)}"
    res.add(T("Série de Fourier"), item(latex=rf"f({tex(x)}) \sim {series_tex}",
                                        text=f"f({x}) ~ " + (f"{txt(a0)} + " if a0 != 0 else "") +
                                        f"Σ_(n≥1) {txt(general)}"), primary=True)

    def partial(N):
        return a0 + sum(general.subs(n, k) for k in range(1, N + 1))

    def first_terms():
        s = partial(terms)
        return item(latex=rf"S_{{{terms}}}({tex(x)}) = {tex(s)}", text=f"S_{terms}({x}) = {txt(s)}")

    res.pod(T("Premiers termes"), first_terms, budget=4)
    notes = []
    if an == 0 and a0 == 0:
        notes.append(note(T("Série en sinus : f est impaire sur l'intervalle.")))
    elif bn == 0:
        notes.append(note(T("Série en cosinus : f est paire sur l'intervalle.")))
    if notes:
        res.add(T("Propriété"), notes)

    def plot():
        fa, fb = float(a), float(b)
        out = plotting.line_plot(x, [(tex(f), f), ("S_{5}", partial(5)), ("S_{20}", partial(20))], xrange=(fa, fb))
        return out

    res.pod(T("Tracé"), plot, budget=8)
    return True


def _paren(e):
    return rf"\left({tex(e)}\right)" if e.is_Add else tex(e)
