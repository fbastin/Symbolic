"""Signals and control: transfer functions (poles and zeros, stability, Routh array, step and impulse responses, Bode
diagrams, static gain, final value, closed loop, static errors, gain and phase margins), second-order systems, inverse
z-transform, discrete Fourier transform, sampling. Electronics: operational amplifiers, Thévenin and Norton, LED
resistor, decibels, power factor, three-phase power, transformers, batteries, series circuits, resistor colour code."""

from __future__ import annotations

import math
import re

import sympy as sp

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, parse_math
from .common import colon, item, note, num_str, tex, txt

S_ = sp.Symbol("s")
_NUM = r"(-?\d+(?:[.,]\d+)?(?:\s*[eE]\s*-?\d+)?)"
_TF_LEAD = (r"(?:de\s+|d'\s*|of\s+|for\s+|pour\s+)?(?:la\s+|le\s+|the\s+)?(?:(?:fonction\s+de\s+transfert|transmittance|transfer\s+function|"
            r"syst[eè]me|system|polyn[oô]me\s+caract[eé]ristique|characteristic\s+polynomial|polyn[oô]me|polynomial)\s+)?")


def _f(v, d=6):
    s, _ = num_str(sp.Float(v, 15) if not isinstance(v, sp.Basic) else v, d)
    return s


_RAW = {}


def _tf(text):
    """« H(s) = (s + 1)/(s^2 + 3s + 2) » -> (« H », expression in s)."""
    text = text.strip().rstrip(" ?.")
    m = re.match(r"^([A-Z]\w?)\s*\(\s*s\s*\)\s*=\s*(.+)$", text)
    name = m.group(1) if m else "H"
    e = parse_math(m.group(2) if m else text)
    if not isinstance(e, sp.Expr) or S_ not in e.free_symbols:
        raise ParseError(T("Une fonction de la variable s est attendue, par ex. H(s) = 1/(s^2 + 3s + 2)."))
    e = sp.nsimplify(e, rational=True) if e.has(sp.Float) else e
    _RAW["expr"] = e
    return name, sp.cancel(sp.together(e))


def _interp(res, name, H, extra=""):
    """Interpretation with the function as typed (factored denominators stay factored)."""
    e = _RAW.get("expr", H)
    if sp.simplify(e - H) != 0:
        e = H
    res.interpretation(rf"{name}(s) = {tex(e)}" + (extra[0] if extra else ""), f"{name}(s) = {txt(e)}" + (extra[1] if extra else ""))


def _inf(v):
    """(latex, text) with ∞ for sympy's oo."""
    return tex(v), txt(v).replace("oo", "∞")


def _num_den(H):
    n, d = sp.fraction(sp.cancel(sp.together(H)))
    return sp.Poly(n, S_), sp.Poly(d, S_)


def _roots(p):
    """Roots with multiplicity: exact when short, numeric otherwise."""
    if p.degree() <= 0:
        return []
    out = []
    try:
        rs = sp.roots(p, S_)
    except Exception:
        rs = {}
    if sum(rs.values()) == p.degree() and all(sp.count_ops(r) < 25 for r in rs):
        for r, k in rs.items():
            out.append((sp.nsimplify(r) if r.is_number else r, k))
    else:
        for r in sp.Poly(p, S_).nroots(n=12):
            out.append((sp.Float(sp.re(r), 8) + sp.I * sp.Float(sp.im(r), 8) if abs(sp.im(r)) > 1e-12 else sp.Float(sp.re(r), 8), 1))
    return sorted(out, key=lambda rk: (float(sp.re(rk[0])), float(sp.im(rk[0]))))


def _ctxt(v):
    """Text of an exact complex number with i instead of sympy's I."""
    return re.sub(r"\bI\b", "i", txt(v)).replace("*i", " i").replace("i*", "i ")


def _cfmt(r):
    """(latex, text) of a root: exact when it is, else 5 significant digits with i."""
    if not r.has(sp.Float):
        return tex(r), _ctxt(r)
    a, b = float(sp.re(r)), float(sp.im(r))
    fa = f"{a:.5g}".replace("-", "−")
    if abs(b) < 1e-12:
        return fa.replace("−", "-"), fa
    sign = "+" if b > 0 else "-"
    fb = f"{abs(b):.5g}"
    return (f"{a:.5g} {sign} {fb}\\,i" if abs(a) > 1e-12 else f"{'-' if b < 0 else ''}{fb}\\,i"), \
        (f"{fa} {'+' if b > 0 else '−'} {fb} i" if abs(a) > 1e-12 else f"{'−' if b < 0 else ''}{fb} i")


def _root_item(r, k):
    lr, tr = _cfmt(r)
    lt = lr + (rf"\ (\times {k})" if k > 1 else "")
    tt = tr + (f" (×{k})" if k > 1 else "")
    re_ = float(sp.re(r))
    return lt, tt, re_


def _stability(poles):
    if any(float(sp.re(r)) > 1e-12 for r, _ in poles):
        return "unstable"
    axis = [(r, k) for r, k in poles if abs(float(sp.re(r))) <= 1e-12]
    if not axis:
        return "stable"
    return "unstable" if any(k > 1 for _, k in axis) else "marginal"


def _stability_note(kind):
    return {"stable": T("Asymptotiquement stable : tous les pôles sont à partie réelle strictement négative."),
            "marginal": T("Juste oscillant (stabilité marginale) : des pôles simples sur l'axe imaginaire, les autres à gauche."),
            "unstable": T("Instable : au moins un pôle à partie réelle positive (ou un pôle multiple sur l'axe imaginaire).")}[kind]


def _pz_plot(zeros, poles):
    import numpy as np
    pts = [(float(sp.re(r)), float(sp.im(r)), "×") for r, _ in poles] + [(float(sp.re(r)), float(sp.im(r)), "○") for r, _ in zeros]
    if not pts:
        return None
    span = max([abs(x) for x, _, _ in pts] + [abs(y) for _, y, _ in pts] + [1.0]) * 1.3
    curves = [{"label": "", "t": np.array([0.0, 1.0]), "x": np.array([-span, span]), "y": np.array([0.0, 0.0])},
              {"label": "", "t": np.array([0.0, 1.0]), "x": np.array([0.0, 0.0]), "y": np.array([-span, span])}]
    out = plotting.curves_from_arrays("", curves, xlabel="Re", ylabel="Im")
    if out:
        out["points"] = [{"x": x, "y": y, "label": lab} for x, y, lab in pts]
    return out


# ================================================================== Routh array

def _routh(p, eps=sp.Symbol("epsilon", positive=True)):
    """Routh array of a polynomial in s: (rows, notes). A zero first entry is replaced by ε, a zero row by the derivative
    of the auxiliary polynomial."""
    c = p.all_coeffs()
    n = len(c) - 1
    rows = [c[0::2], c[1::2]]
    width = len(rows[0])
    rows = [r + [sp.Integer(0)] * (width - len(r)) for r in rows]
    notes = []
    for k in range(2, n + 1):
        a, b = rows[-2], rows[-1]
        if all(sp.simplify(x) == 0 for x in b):
            order = n - k + 2          # power of s for row a
            aux = sum(a[j] * S_ ** (order - 2 * j) for j in range(len(a)))
            der = sp.Poly(sp.diff(aux, S_), S_).all_coeffs() if order > 0 else [0]
            b = [der[j] for j in range(0, len(der), 2)]
            b = b + [sp.Integer(0)] * (width - len(b))
            rows[-1] = b
            notes.append(("zero_row", T("ligne de zéros : remplacée par la dérivée du polynôme auxiliaire %(a)s (racines symétriques)", a=_ptxt(sp.Poly(aux, S_))[1])))
        if sp.simplify(b[0]) == 0:
            b = [eps] + b[1:]
            rows[-1] = b
            notes.append(("epsilon", T("premier coefficient nul : remplacé par un petit ε > 0")))
        new = [sp.simplify((b[0] * a[j + 1] - a[0] * b[j + 1]) / b[0]) if j + 1 < width else sp.Integer(0) for j in range(width)]
        rows.append(new)
    return rows[:n + 1], notes


def _ptxt(p):
    """(latex, text) of a polynomial in s by decreasing powers, parameters kept as written: s^3 + 3s^2 + 2s + K."""
    lt, tt = [], []
    for k, c in zip(range(p.degree(), -1, -1), p.all_coeffs()):
        if c == 0:
            continue
        neg = c.could_extract_minus_sign()
        a = -c if neg else c
        mono_l = "" if k == 0 else ("s" if k == 1 else f"s^{{{k}}}")
        mono_t = "" if k == 0 else ("s" if k == 1 else f"s^{k}")
        coef_l = tex(a) if (a != 1 or k == 0) else ""
        coef_t = txt(a) if (a != 1 or k == 0) else ""
        if a.is_Add and k:
            coef_l, coef_t = rf"\left({coef_l}\right)", f"({coef_t})"
        lt.append(("-" if neg else "+", coef_l + mono_l))
        tt.append(("−" if neg else "+", coef_t + mono_t))
    def join(parts, minus):
        out = ""
        for i, (sg, body) in enumerate(parts):
            out += (("-" if minus == "-" else "−") + " " if sg != "+" and i == 0 else "") if i == 0 else f" {sg if sg == '+' else minus} "
            out += body
        return out or "0"
    return join(lt, "-"), join(tt, "−")


def _sign_changes(col, eps):
    vals = []
    for v in col:
        v = sp.limit(v, eps, 0, "+") if v.has(eps) else v
        if v == 0:
            continue
        vals.append(1 if v > 0 else -1)
    return sum(1 for a, b in zip(vals, vals[1:]) if a != b)


def _routh_items(p):
    eps = sp.Symbol("epsilon", positive=True)
    rows, notes = _routh(p, eps)
    n = p.degree()
    width = max(len(r) for r in rows)
    body = []
    for k, r in enumerate(rows):
        cells = [tex(sp.factor(x)) if x != 0 or j == 0 else "" for j, x in enumerate(r)]
        while len(cells) > 1 and cells[-1] == "":
            cells.pop()
        body.append(rf"s^{{{n - k}}} & " + " & ".join(cells + [""] * (width - len(cells))))
    latex = r"\begin{array}{c|" + "c" * width + "}" + r" \\ ".join(body) + r"\end{array}"
    def cells(r):
        r = list(r)
        while len(r) > 1 and r[-1] == 0:
            r.pop()
        return ", ".join(txt(x).replace("epsilon", "ε") for x in r)
    text = pick(" ; ", "; ").join(f"s^{n - k}{colon()}" + cells(r) for k, r in enumerate(rows))
    first = [r[0] for r in rows]
    params = sorted(set().union(*[x.free_symbols for x in first]) - {eps}, key=str)
    return latex, text, first, notes, params, eps


def _routh_answer(res, p, primary=True):
    latex, text, first, notes, params, eps = _routh_items(p)
    tab = item(latex=latex, text=text, caption=T("tableau de Routh (première colonne en tête de chaque ligne)"))
    if params:
        k = params[0]
        conds = [sp.simplify(x) for x in first if x.free_symbols & {k}]
        try:
            region = sp.S.Reals
            for c_ in conds:
                region = region.intersect(sp.solve_univariate_inequality(c_ > 0, k, relational=False))
            consts = [x for x in first if not x.free_symbols]
            if any(x <= 0 for x in consts):
                region = sp.S.EmptySet
        except Exception:
            region = None
        res.add(T("Critère de Routh-Hurwitz"), [tab] + ([item(latex=rf"{tex(k)} \in {tex(region)}", text=f"{k} ∈ {txt(region)}",
                                                                caption=T("stable si et seulement si toute la première colonne est strictement positive"))]
                                                          if region is not None else []), primary=primary)
    else:
        ch = _sign_changes(first, eps)
        zero_row = any(kind == "zero_row" for kind, _ in notes)
        if ch:
            verdict = T("%(k)s changement(s) de signe dans la première colonne : %(k)s racine(s) à partie réelle positive (instable)", k=ch)
        elif zero_row:
            verdict = T("aucun changement de signe, mais une ligne de zéros : pas de racine à partie réelle positive, des racines imaginaires pures "
                        "(celles du polynôme auxiliaire), donc pas de stabilité asymptotique")
        else:
            verdict = T("aucun changement de signe dans la première colonne : toutes les racines sont à partie réelle négative (stable)")
        res.add(T("Critère de Routh-Hurwitz"), [tab, note(verdict[0].upper() + verdict[1:] + ".")], primary=primary)
    if notes:
        res.add(T("Cas particuliers"), [note(t_) for _, t_ in notes])
    return True


# ================================================================== transfer functions

def _poles_zeros(q, res):
    m = (re.match(r"^(?:les\s+)?(?:p[oô]les\s+et\s+z[eé]ros|z[eé]ros\s+et\s+p[oô]les|p[oô]les(?!\s+and\b))\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:poles\s+and\s+zeros|zeros\s+and\s+poles|poles|pole[- ]zero\s+(?:map|plot))\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m or not re.search(r"\bs\b", m.group(1)):
        return False
    name, H = _tf(m.group(1))
    raw = _RAW.get("expr", H)
    n_raw, d_raw = sp.fraction(sp.together(raw))
    N, D = sp.Poly(sp.expand(n_raw), S_), sp.Poly(sp.expand(d_raw), S_)
    zeros, poles = _roots(N), _roots(D)
    K = N.LC() / D.LC()
    common = sp.gcd(N, D)
    par = lambda e: f"({txt(e)})" if e.is_Add or e.is_Mul else txt(e)
    res.interpretation(rf"{name}(s) = \frac{{{tex(N.as_expr())}}}{{{tex(D.as_expr())}}}", f"{name}(s) = {par(N.as_expr())}/{par(D.as_expr())}")
    items = []
    for lab, rs in ((T("pôles"), poles), (T("zéros"), zeros)):
        if rs:
            parts = [_root_item(r, k) for r, k in rs]
            items.append(item(latex=", ".join(p_[0] for p_ in parts), text=", ".join(p_[1] for p_ in parts), caption=lab))
        else:
            items.append(note(T("aucun zéro fini") if lab == T("zéros") else T("aucun pôle")))
    res.add(T("Pôles et zéros"), items, primary=True)
    fn, fd = sp.factor(N.as_expr()), sp.factor(D.as_expr())
    res.add(T("Forme factorisée"), item(latex=rf"{name}(s) = \frac{{{tex(fn)}}}{{{tex(fd)}}}", text=f"{name}(s) = {par(fn)}/{par(fd)}",
                                        caption=T("gain K = %(k)s", k=txt(K))))
    if common.degree() > 0:
        cr = ", ".join(_cfmt(r)[1] for r, _ in _roots(common))
        res.add(T("Simplification pôle-zéro"), [item(latex=rf"{name}(s) = {tex(H)}", text=f"{name}(s) = {txt(H)}"),
                                      note(T("Pôle et zéro communs en s = %(r)s : ils se compensent dans la fonction de transfert, mais le mode correspondant existe toujours dans le système.", r=cr))])
    res.add(T("Stabilité"), note(_stability_note(_stability(_roots(_num_den(H)[1])))))
    res.pod(T("Plan complexe"), lambda: _pz_plot(zeros, poles), budget=3)
    return True


def _stable(q, res):
    m = (re.match(r"^(?:la\s+)?stabilit[eé]\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:le\s+syst[eè]me\s+|la\s+fonction\s+de\s+transfert\s+)?(.+?)\s+est[- ](?:il|elle)\s+stable$", q, re.I)
         or re.match(r"^is\s+(?:the\s+(?:system|transfer\s+function)\s+)?(.+?)\s+stable$", q, re.I)
         or re.match(r"^(?:the\s+)?stability\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m or not re.search(r"\bs\b", m.group(1)):
        return False
    name, H = _tf(m.group(1))
    N, D = _num_den(H)
    poles = _roots(D)
    _interp(res, name, H)
    kind = _stability(poles)
    parts = [_root_item(r, k) for r, k in poles]
    res.add(T("Stabilité"), [note(_stability_note(kind)),
                             item(latex=", ".join(p_[0] for p_ in parts), text=", ".join(p_[1] for p_ in parts), caption=T("pôles"))], primary=True)
    if D.degree() >= 2:
        _routh_answer(res, D, primary=False)
    return True


def _routh_q(q, res):
    m = (re.match(r"^(?:the\s+)?(?:routh(?:[- ]hurwitz)?(?:\s+(?:array|table|criterion|test))?)\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:le\s+)?(?:crit[eè]re\s+de\s+routh(?:[- ]hurwitz)?|tableau\s+de\s+routh)\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m:
        return False
    text = m.group(1).strip()
    text = re.sub(r"\s*=\s*0$", "", text)
    e = parse_math(re.sub(r"^[A-Z]\w?\s*\(\s*s\s*\)\s*=\s*", "", text))
    if isinstance(e, sp.Expr) and S_ in e.free_symbols:
        n, d = sp.fraction(sp.cancel(sp.together(e)))
        p = sp.Poly(d if d.has(S_) else n, S_)
    else:
        raise ParseError(T("Un polynôme en s est attendu, par ex. « critère de Routh pour s^3 + 2s^2 + 3s + 1 »."))
    if p.degree() < 2 or p.degree() > 10:
        raise ParseError(T("Un polynôme en s de degré 2 à 10 est attendu."))
    pl, pt = _ptxt(p)
    res.interpretation(rf"P(s) = {pl}", f"P(s) = {pt}")
    _routh_answer(res, p)
    if not (p.free_symbols - {S_}):
        rs = _roots(p)
        parts = [_root_item(r, k) for r, k in rs]
        res.add(T("Racines (vérification)"), item(latex=", ".join(p_[0] for p_ in parts), text=", ".join(p_[1] for p_ in parts)))
    res.add(T("Principe"), note(T("Les deux premières lignes reprennent les coefficients de rang pair et impair ; chaque ligne suivante se calcule par "
                                  "c = (b₁ a_(j+1) − a₁ b_(j+1)) / b₁. Le nombre de changements de signe de la première colonne est le nombre "
                                  "de racines à partie réelle positive.")))
    return True


def _ilt(F, t):
    """Inverse Laplace transform of a rational function, term by term (fast and exact)."""
    F = sp.apart(sp.cancel(F), S_, full=False)
    out = sp.Integer(0)
    for term in sp.Add.make_args(F):
        out += sp.inverse_laplace_transform(term, S_, t)
    out = out.subs(sp.Heaviside(t), 1)
    return sp.simplify(out)


def _responses(q, res):
    m = (re.match(r"^(?:la\s+)?r[eé]ponse\s+(indicielle|impulsionnelle|[aà]\s+un\s+[eé]chelon(?:\s+unit[eé])?|[aà]\s+une\s+impulsion|[aà]\s+une\s+rampe)\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(step|impulse|unit\s+step|ramp)\s+response\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m or not re.search(r"\bs\b", m.group(2)):
        return False
    kind = m.group(1).lower()
    kind = "impulse" if kind.startswith(("impuls", "à une impulsion", "a une impulsion")) else "ramp" if "rampe" in kind or "ramp" in kind else "step"
    name, H = _tf(m.group(2))
    N, D = _num_den(H)
    if N.degree() > D.degree():
        raise ParseError(T("Fonction de transfert impropre (degré du numérateur supérieur à celui du dénominateur)."))
    t = sp.Symbol("t", positive=True)
    Y = H * {"impulse": 1, "step": 1 / S_, "ramp": 1 / S_ ** 2}[kind]
    y = _ilt(Y, t)
    tt = sp.Symbol("t")
    y = y.subs(t, tt)
    label = {"impulse": T("réponse impulsionnelle"), "step": T("réponse indicielle"), "ramp": T("réponse à une rampe")}[kind]
    inp = {"impulse": r"\delta(t)", "step": r"u(t)", "ramp": r"t\,u(t)"}[kind]
    res.interpretation(rf"{name}(s) = {tex(H)},\quad e(t) = {inp}", f"{name}(s) = {txt(H)}, {label}")
    res.add(pick("Réponse", "Response"), item(latex=rf"y(t) = {tex(y)}", text=f"y(t) = {txt(y)}", caption=T("pour t ≥ 0")), primary=True)
    res.add(T("Calcul"), [item(latex=rf"Y(s) = {name}(s)\,E(s) = {tex(Y)}", text=f"Y(s) = {txt(Y)}"),
                          item(latex=rf"Y(s) = {tex(sp.apart(sp.cancel(Y), S_))}", text=f"Y(s) = {txt(sp.apart(sp.cancel(Y), S_))}",
                               caption=T("décomposition en éléments simples, puis transformée de Laplace inverse terme à terme"))])
    poles = _roots(D)
    kind_st = _stability(poles)
    extra = []
    if kind == "step" and kind_st == "stable":
        yinf = sp.limit(sp.cancel(H), S_, 0)
        extra.append(item(latex=rf"y(\infty) = {name}(0) = {tex(yinf)}", text=f"y(∞) = {name}(0) = {txt(yinf)}", caption=T("valeur finale (gain statique)")))
        try:
            import numpy as np
            f = sp.lambdify(tt, y, "numpy")
            slow = min(abs(float(sp.re(r))) for r, _ in poles)
            ts = np.linspace(0, 10 / slow, 4000)
            ys = np.real(np.asarray(f(ts), dtype=complex)) * np.ones_like(ts)
            fv = float(yinf)
            if fv != 0:
                peak = float(np.max(ys)) if fv > 0 else float(np.min(ys))
                if abs(peak) > abs(fv) * (1 + 1e-6):
                    extra.append(item(latex=rf"D = {100 * (peak - fv) / fv:.4g}\,\%", text=f"D = {100 * (peak - fv) / fv:.4g} %", caption=T("dépassement")))
                band = np.abs(ys - fv) > 0.05 * abs(fv)
                idx = np.nonzero(band)[0]
                t5 = float(ts[idx[-1] + 1]) if len(idx) and idx[-1] + 1 < len(ts) else 0.0
                extra.append(item(latex=rf"t_{{5\%}} \approx {t5:.4g}", text=f"t5% ≈ {t5:.4g}", caption=T("temps de réponse à 5 %")))
        except Exception:
            pass
    elif kind_st != "stable":
        extra.append(note(_stability_note(kind_st)))
    if extra:
        res.add(T("Caractéristiques"), extra)

    def plot():
        try:
            slow = min(abs(float(sp.re(r))) for r, _ in poles if abs(float(sp.re(r))) > 1e-9)
        except ValueError:
            slow = 0.5
        tmax = min(max(6 / slow, 2.0), 60.0) if kind_st == "stable" else 6.0
        return plotting.line_plot(tt, [("y(t)", y)], xrange=(0, tmax))
    res.pod(T("Tracé"), plot, budget=4)
    return True


def _bode_arrays(H, w0=None):
    import numpy as np
    N, D = _num_den(H)
    crit = [abs(complex(r)) for r, _ in _roots(N) + _roots(D) if abs(complex(r)) > 1e-9] or [1.0]
    lo = math.floor(math.log10(min(crit))) - 1
    hi = math.ceil(math.log10(max(crit))) + 1
    if w0:
        lo, hi = min(lo, math.floor(math.log10(w0)) - 1), max(hi, math.ceil(math.log10(w0)) + 1)
    u = np.linspace(lo, hi, 600)
    w = 10 ** u
    f = sp.lambdify(S_, H, "numpy")
    Hw = np.asarray(f(1j * w), dtype=complex) * np.ones_like(w)
    mag = 20 * np.log10(np.abs(Hw))
    ph = np.degrees(np.unwrap(np.angle(Hw)))
    # the phase at very low frequency: a multiple of 90° set by the integrators and the sign of the gain
    return u, mag, ph


def _bode(q, res):
    m = (re.match(r"^(?:le\s+)?(?:diagramme|trac[eé])\s+de\s+bode\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?bode\s+(?:plot|diagram)\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m:
        return False
    name, H = _tf(m.group(1))
    N, D = _num_den(H)
    res.interpretation(rf"{name}(j\omega) = {tex(H.subs(S_, sp.I * sp.Symbol('omega')))}", f"{name}(jω), {name}(s) = {txt(H)}")
    zeros, poles = _roots(N), _roots(D)
    corners = sorted({abs(complex(r)) for r, _ in zeros + poles if abs(complex(r)) > 1e-9})
    n0 = sum(k for r, k in poles if abs(complex(r)) < 1e-12) - sum(k for r, k in zeros if abs(complex(r)) < 1e-12)
    rest = sp.cancel(H * S_ ** n0)
    K = sp.limit(rest, S_, 0)
    items = []
    if n0 == 0:
        items.append(item(latex=rf"|{name}(0)| = {tex(sp.Abs(K))} \;\Rightarrow\; {20 * math.log10(abs(float(K))):.4g}\ \text{{dB}}",
                          text=f"|{name}(0)| = {txt(sp.Abs(K))} ⇒ {20 * math.log10(abs(float(K))):.4g} dB", caption=T("gain statique")))
    else:
        items.append(note(T("%(n)s intégrateur(s) : pente de −%(p)s dB/décade aux basses fréquences", n=n0, p=20 * n0) if n0 > 0 else
                          T("%(n)s dérivateur(s) : pente de +%(p)s dB/décade aux basses fréquences", n=-n0, p=-20 * n0)))
    if corners:
        items.append(item(latex=r"\omega_c \in \{" + ", ".join(_f(c, 4) for c in corners) + r"\}\ \text{rad/s}",
                          text="ωc ∈ {" + ", ".join(_f(c, 4) for c in corners) + "} rad/s", caption=T("pulsations de cassure (modules des pôles et des zéros)")))
    hf = N.degree() - D.degree()
    items.append(note(T("Pente finale %(p)s dB/décade, phase finale %(f)s°", p=f"{20 * hf:+d}", f=f"{90 * hf:+d}")))
    res.add(T("Asymptotes"), items, primary=True)
    u, mag, ph = _bode_arrays(H)
    res.pod(T("Gain (dB)"), lambda: plotting.arrays_line_plot(r"\log_{10} \omega", u, [(r"20 \log_{10} |H(j\omega)|", mag)]), budget=3)
    res.pod(T("Phase (°)"), lambda: plotting.arrays_line_plot(r"\log_{10} \omega", u, [(r"\arg H(j\omega)", ph)]), budget=3)
    res.add(T("Lecture"), note(T("Abscisse en décades (log₁₀ ω, ω en rad/s) : chaque pôle réel fait baisser la pente de 20 dB/décade et la phase de 90°, "
                                 "chaque zéro les fait remonter d'autant.")))
    return True


def _static_gain(q, res):
    m = (re.match(r"^(?:le\s+)?gain\s+statique\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:static|dc|steady[- ]state)\s+gain\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m:
        return False
    name, H = _tf(m.group(1))
    K = sp.limit(H, S_, 0)
    _interp(res, name, H)
    res.add(T("Gain statique"), item(latex=rf"K = \lim_{{s \to 0}} {name}(s) = {tex(K)}", text=f"K = {name}(0) = {txt(K)}"), primary=True)
    if K.is_finite and K != 0:
        res.add(T("En décibels"), item(latex=rf"20 \log_{{10}} |K| \approx {20 * math.log10(abs(float(K))):.4g}\ \text{{dB}}",
                                       text=f"20 log10 |K| ≈ {20 * math.log10(abs(float(K))):.4g} dB"))
    res.add(T("Lecture"), note(T("Rapport entre la sortie et l'entrée en régime permanent, pour une entrée constante (si le système est stable).")))
    return True


def _final_value(q, res):
    m = (re.match(r"^(?:le\s+)?th[eé]or[eè]me\s+de\s+la\s+valeur\s+(finale|initiale)\s+(?:pour\s+|de\s+|appliqu[eé]\s+[aà]\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(final|initial)\s+value\s+(?:theorem\s+)?(?:for\s+|of\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:la\s+)?valeur\s+(finale|initiale)\s+(?:de\s+)?(.+)$", q, re.I))
    if not m or not re.search(r"\bs\b", m.group(2)):
        return False
    final = m.group(1).lower().startswith(("fin",))
    name, F = _tf(m.group(2))
    name = name if name != "H" or re.match(r"^\s*H", m.group(2)) else "F"
    _interp(res, name, F)
    if final:
        sF = sp.cancel(S_ * F)
        poles = _roots(_num_den(sF)[1])
        v = sp.limit(sF, S_, 0)
        ok = _stability(poles) == "stable"
        res.add(T("Valeur finale"), [item(latex=rf"\lim_{{t \to \infty}} f(t) = \lim_{{s \to 0}} s\,{name}(s) = {tex(v)}", text=f"lim f(t) = lim s{name}(s) = {txt(v)}",
                                          caption=None if ok else T("ne s'applique pas"))], primary=True)
        res.add(T("Condition"), note(T("Valable car tous les pôles de s F(s) sont à partie réelle négative.") if ok else
                                     T("Le théorème ne s'applique pas : s F(s) a un pôle à partie réelle positive ou nulle, f(t) n'a pas de limite finie.")))
    else:
        v = sp.limit(S_ * F, S_, sp.oo)
        res.add(T("Valeur initiale"), item(latex=rf"f(0^+) = \lim_{{s \to \infty}} s\,{name}(s) = {tex(v)}", text=f"f(0+) = lim s{name}(s) = {txt(v)}"), primary=True)
    return True


def _closed_loop(q, res):
    m = (re.match(r"^(?:la\s+)?(?:fonction\s+de\s+transfert\s+en\s+)?boucle\s+ferm[eé]e\s+(?:de\s+|pour\s+)?(.+?)(?:\s*,?\s*(?:avec\s+(?:un\s+)?)?(?:retour|r[eé]action)\s+(unitaire|H\s*\(\s*s\s*\)\s*=\s*.+|.+))?$", q, re.I)
         or re.match(r"^(?:the\s+)?closed[- ]loop\s+(?:transfer\s+function\s+)?(?:of\s+|for\s+)?(.+?)(?:\s*,?\s*(?:with\s+)?(unity|H\s*\(\s*s\s*\)\s*=\s*.+)\s*(?:negative\s+)?feedback)?$", q, re.I))
    if not m or not re.search(r"\bs\b", m.group(1)):
        return False
    name, G = _tf(m.group(1))
    raw_g = _RAW.get("expr", G)
    fb = m.group(2)
    Hf = sp.Integer(1)
    if fb and not re.match(r"unit|unity", fb, re.I):
        _, Hf = _tf(fb)
    _RAW["expr"] = raw_g
    Tcl = sp.cancel(G / (1 + G * Hf))
    N, D = _num_den(Tcl)
    poles = _roots(D)
    _interp(res, name, G, "" if Hf == 1 else (rf",\quad H(s) = {tex(Hf)}", f", H(s) = {txt(Hf)}"))
    res.add(T("Boucle fermée"), item(latex=rf"T(s) = \frac{{{name}(s)}}{{1 + {name}(s)" + ("" if Hf == 1 else "H(s)") + rf"}} = {tex(Tcl)}",
                                     text=f"T(s) = {name}/(1 + {name}" + ("" if Hf == 1 else "H") + f") = {txt(Tcl)}",
                                     caption=T("retour unitaire négatif") if Hf == 1 else T("retour négatif par H(s)")), primary=True)
    parts = [_root_item(r, k) for r, k in poles]
    res.add(T("Pôles en boucle fermée"), [item(latex=", ".join(p_[0] for p_ in parts), text=", ".join(p_[1] for p_ in parts)),
                                          note(_stability_note(_stability(poles)))])
    if D.degree() == 2 and N.degree() == 0:
        a2, a1, a0 = D.all_coeffs()
        wn = sp.sqrt(a0 / a2)
        z = sp.nsimplify(a1 / a2 / (2 * wn))
        res.add(T("Second ordre équivalent"), item(latex=rf"\omega_n = {tex(wn)} \approx {_f(wn, 4)},\quad \zeta = {tex(z)} \approx {_f(z, 4)}",
                                                   text=f"ωn = {txt(wn)} ≈ {_f(wn, 4)}, ζ = {txt(z)} ≈ {_f(z, 4)}"))
    return True


def _static_error(q, res):
    if not re.search(r"erreur\s+statique|erreur\s+(?:en\s+)?r[eé]gime\s+permanent|erreur\s+de\s+(?:position|vitesse|tra[iî]nage)|steady[- ]state\s+error|static\s+error|position\s+error|velocity\s+error", q, re.I):
        return False
    m = re.search(r"([A-Z])\s*\(\s*s\s*\)\s*=\s*(.+?)(?=\s+(?:pour|for|avec|with|en\s+r[eé]ponse|to)\b|$)", q)
    if not m:
        return False
    name, G = _tf(f"{m.group(1)}(s) = {m.group(2)}")
    N, D = _num_den(G)
    typ = 0
    while D.eval(0) == 0 and D.degree() > 0:
        D = sp.Poly(sp.cancel(D.as_expr() / S_), S_)
        typ += 1
    Kp = sp.limit(G, S_, 0)
    Kv = sp.limit(S_ * G, S_, 0)
    Ka = sp.limit(S_ ** 2 * G, S_, 0)
    e_step = 1 / (1 + Kp) if Kp != sp.oo else sp.Integer(0)
    e_ramp = 1 / Kv if Kv not in (0, sp.oo) else (sp.Integer(0) if Kv == sp.oo else sp.oo)
    e_par = 1 / Ka if Ka not in (0, sp.oo) else (sp.Integer(0) if Ka == sp.oo else sp.oo)
    asked = "ramp" if re.search(r"rampe|ramp|vitesse|velocity", q, re.I) else "parabola" if re.search(r"parabol|acc[eé]l[eé]ration|acceleration", q, re.I) else "step"
    _interp(res, name, G)
    val = {"step": e_step, "ramp": e_ramp, "parabola": e_par}[asked]
    lab = {"step": T("échelon unité"), "ramp": T("rampe unité"), "parabola": T("parabole unité")}[asked]
    res.add(T("Erreur statique"), item(latex=rf"\varepsilon_\infty = {tex(val)}", text=f"ε∞ = {_inf(val)[1]}",
                                       caption=T("pour un %(e)s, retour unitaire, système de classe %(c)s", e=lab, c=typ)), primary=True)
    rows = [item(latex=rf"K_p = {tex(Kp)},\quad \varepsilon_{{\text{{{pick('échelon', 'step')}}}}} = \frac{{1}}{{1 + K_p}} = {tex(e_step)}",
                 text=f"Kp = {_inf(Kp)[1]}, {pick('échelon', 'step')}{colon()}1/(1 + Kp) = {_inf(e_step)[1]}"),
            item(latex=rf"K_v = {tex(Kv)},\quad \varepsilon_{{\text{{{pick('rampe', 'ramp')}}}}} = \frac{{1}}{{K_v}} = {tex(e_ramp)}",
                 text=f"Kv = {_inf(Kv)[1]}, {pick('rampe', 'ramp')}{colon()}1/Kv = {_inf(e_ramp)[1]}"),
            item(latex=rf"K_a = {tex(Ka)},\quad \varepsilon_{{\text{{{pick('parabole', 'parabola')}}}}} = \frac{{1}}{{K_a}} = {tex(e_par)}",
                 text=f"Ka = {_inf(Ka)[1]}, {pick('parabole', 'parabola')}{colon()}1/Ka = {_inf(e_par)[1]}")]
    res.add(T("Constantes d'erreur"), rows + [note(T("Classe %(c)s : %(c)s intégrateur(s) dans la boucle ouverte ; chaque intégrateur annule l'erreur pour une entrée de degré de plus.", c=typ))])
    return True


def _margins(q, res):
    m = (re.match(r"^(?:la\s+|les\s+)?marges?\s+(de\s+phase|de\s+gain|de\s+stabilit[eé])(?:\s+et\s+(?:de\s+)?(?:phase|gain))?\s+" + _TF_LEAD + r"(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(phase|gain|stability)\s+margins?(?:\s+and\s+(?:phase|gain)\s+margins?)?\s+" + _TF_LEAD + r"(.+)$", q, re.I))
    if not m:
        return False
    name, G = _tf(m.group(2))
    import numpy as np
    from scipy.optimize import brentq
    f = sp.lambdify(S_, G, "numpy")
    mag = lambda w: abs(complex(f(1j * w)))
    ws = np.logspace(-4, 5, 4000)
    Gw = np.array([complex(f(1j * w)) for w in ws])
    ph = np.degrees(np.unwrap(np.angle(Gw)))
    # low-frequency phase of the integrators: −90° each (the unwrapped curve can start a full turn off)
    n0 = 0
    D = _num_den(G)[1]
    while D.eval(0) == 0 and D.degree() > 0:
        D = sp.Poly(sp.cancel(D.as_expr() / S_), S_)
        n0 += 1
    K0 = complex(f(1j * ws[0]) * (1j * ws[0]) ** n0)
    target0 = -90 * n0 + (180 if K0.real < 0 else 0)
    ph = ph - 360 * round((ph[0] - target0) / 360)
    lm = 20 * np.log10(np.abs(Gw))
    _interp(res, name, G)
    items = []
    cross = np.nonzero(np.diff(np.sign(lm)))[0]
    pm = None
    if len(cross):
        i = cross[0]
        wc = brentq(lambda w: 20 * math.log10(mag(w)), ws[i], ws[i + 1])
        phc = float(np.interp(math.log10(wc), np.log10(ws), ph))
        pm = 180 + phc
        items.append(item(latex=rf"M_\varphi = 180° + \arg {name}(j\omega_c) \approx {pm:.4g}°", text=f"Mφ ≈ {pm:.4g}°",
                          caption=T("marge de phase, à la pulsation de coupure ωc ≈ %(w)s rad/s où |G| = 1", w=f"{wc:.4g}")))
    else:
        items.append(note(T("|G(jω)| ne traverse jamais 0 dB : marge de phase infinie.")))
    c180 = np.nonzero(np.diff(np.sign(ph + 180)))[0]
    if len(c180):
        i = c180[0]
        w180 = float(np.interp(-180, [ph[i], ph[i + 1]] if ph[i] < ph[i + 1] else [ph[i + 1], ph[i]], [ws[i], ws[i + 1]] if ph[i] < ph[i + 1] else [ws[i + 1], ws[i]]))
        gm = -20 * math.log10(mag(w180))
        items.append(item(latex=rf"M_G = -20 \log_{{10}} |{name}(j\omega_{{180}})| \approx {gm:.4g}\ \text{{dB}}", text=f"MG ≈ {gm:.4g} dB",
                          caption=T("marge de gain, à ω₁₈₀ ≈ %(w)s rad/s où la phase vaut −180°", w=f"{w180:.4g}")))
    else:
        items.append(note(T("La phase n'atteint jamais −180° : marge de gain infinie.")))
    res.add(T("Marges de stabilité"), items, primary=True)
    if pm is not None:
        res.add(T("Lecture"), note(T("Marge de phase positive : boucle fermée stable (critère du revers) ; on vise souvent 45° à 60°.") if pm > 0 else
                                   T("Marge de phase négative : la boucle fermée est instable.")))
    u, mg, phs = np.log10(ws), lm, ph
    keep = (u >= math.log10(max(1e-3, (wc if pm is not None else 1) / 1000))) & (u <= math.log10((wc if pm is not None else 1) * 1000))
    res.pod(T("Gain (dB)"), lambda: plotting.arrays_line_plot(r"\log_{10} \omega", u[keep], [(r"20 \log_{10} |G(j\omega)|", mg[keep])]), budget=3)
    res.pod(T("Phase (°)"), lambda: plotting.arrays_line_plot(r"\log_{10} \omega", u[keep], [(r"\arg G(j\omega)", phs[keep])]), budget=3)
    return True


# ================================================================== second-order systems

def _second_order(q, res):
    if not re.search(r"second\s+ordre|deuxi[eè]me\s+ordre|second[- ]order|d[eé]passement|overshoot|amortissement\s+(?:r[eé]duit|de\b)|damping\s+ratio", q, re.I):
        return False
    z = re.search(r"(?:ζ|ξ|\bzeta\b|\bxi\b|(?:coefficient\s+d'|facteur\s+d')?amortissement(?:\s+r[eé]duit)?|damping\s+ratio|\bdamping\b)\s*(?:=|:|de|of)?\s*" + _NUM, q, re.I)
    w = re.search(r"(?:ω\s*_?\s*[n0]\b|\bw[n0]\b|\bomega\s*_?\s*[n0]\b|pulsation\s+propre|natural\s+frequency)\s*(?:=|:|de|of)?\s*" + _NUM, q, re.I)
    if not z:
        return False
    zs, ws_ = z.group(1).replace(",", "."), (w.group(1).replace(",", ".") if w else None)
    zeta = sp.nsimplify(zs, rational=True)
    wn = sp.nsimplify(ws_, rational=True) if w else None
    if zeta < 0:
        raise ParseError(T("Le coefficient d'amortissement doit être positif."))
    res.interpretation(rf"\zeta = {zs}" + (rf",\quad \omega_n = {ws_}\ \text{{rad/s}}" if wn else ""), f"ζ = {zs}" + (f", ωn = {ws_} rad/s" if wn else ""))
    zf = float(zeta)
    items = []
    if zf < 1:
        D = math.exp(-math.pi * zf / math.sqrt(1 - zf * zf))
        items.append(item(latex=rf"D = e^{{-\pi \zeta / \sqrt{{1 - \zeta^2}}}} \approx {100 * D:.4g}\,\%", text=f"D = e^(−πζ/√(1 − ζ²)) ≈ {100 * D:.4g} %",
                          caption=T("dépassement")))
    else:
        items.append(note(T("ζ ≥ 1 : régime apériodique, pas de dépassement.")))
    if wn:
        wf = float(wn)
        if zf < 1:
            wd = wf * math.sqrt(1 - zf * zf)
            items += [item(latex=rf"t_p = \frac{{\pi}}{{\omega_n \sqrt{{1 - \zeta^2}}}} \approx {math.pi / wd:.4g}\ \text{{s}}", text=f"tp ≈ {math.pi / wd:.4g} s",
                           caption=T("instant du premier maximum")),
                      item(latex=rf"\omega_d = \omega_n \sqrt{{1 - \zeta^2}} \approx {wd:.4g}\ \text{{rad/s}}", text=f"ωd ≈ {wd:.4g} rad/s", caption=T("pseudo-pulsation"))]
        if zf > 0:
            items += [item(latex=rf"t_{{5\%}} \approx \frac{{3}}{{\zeta \omega_n}} \approx {3 / (zf * wf):.4g}\ \text{{s}},\quad t_{{2\%}} \approx \frac{{4}}{{\zeta \omega_n}} \approx {4 / (zf * wf):.4g}\ \text{{s}}",
                           text=f"t5% ≈ 3/(ζωn) ≈ {3 / (zf * wf):.4g} s, t2% ≈ 4/(ζωn) ≈ {4 / (zf * wf):.4g} s", caption=T("temps de réponse (approximation de l'enveloppe)"))]
    res.add(T("Réponse indicielle"), items, primary=True)
    regime = (T("régime pseudo-périodique (sous-amorti)") if 0 < zf < 1 else T("régime critique") if zf == 1 else
              T("oscillations non amorties") if zf == 0 else T("régime apériodique (sur-amorti)"))
    info = [note(regime[0].upper() + regime[1:] + ".")]
    if wn:
        a1, a0 = num_str(2 * zeta * wn)[0], num_str(wn ** 2)[0]
        info.append(item(latex=rf"H(s) = \frac{{\omega_n^2}}{{s^2 + 2\zeta\omega_n s + \omega_n^2}} = \frac{{{a0}}}{{s^2 + {a1}\,s + {a0}}}",
                         text=f"H(s) = ωn²/(s² + 2ζωn s + ωn²) = {a0}/(s² + {a1} s + {a0})"))
        poles = _roots(sp.Poly(S_ ** 2 + 2 * zeta * wn * S_ + wn ** 2, S_))
        shown = [_cfmt(sp.N(r, 12)) for r, _ in poles]
        info.append(item(latex=", ".join(x[0] for x in shown), text=", ".join(x[1] for x in shown), caption=T("pôles")))
    res.add(T("Caractéristiques"), info)
    if wn and 0 < zf < 1:
        t = sp.Symbol("t")
        wd = wn * sp.sqrt(1 - zeta ** 2)
        y = 1 - sp.exp(-zeta * wn * t) * (sp.cos(wd * t) + zeta / sp.sqrt(1 - zeta ** 2) * sp.sin(wd * t))
        res.pod(T("Tracé"), lambda: plotting.line_plot(t, [("y(t)", y)], xrange=(0, float(min(10 / (zeta * wn), 60)))), budget=4)
    return True


# ================================================================== discrete signals

def _inverse_z(q, res):
    m = (re.match(r"^(?:la\s+)?transform[eé]e\s+en\s+z\s+inverse\s+(?:de\s+|d'\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:la\s+)?(?:transform[eé]e\s+)?inverse\s+(?:de\s+la\s+)?transform[eé]e\s+en\s+z\s+(?:de\s+|d'\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?inverse\s+z[- ]transform\s+(?:of\s+)?(.+)$", q, re.I))
    if not m:
        return False
    X = parse_math(m.group(1))
    zs = sp.Symbol("z")
    if not isinstance(X, sp.Expr) or zs not in X.free_symbols:
        raise ParseError(T("Une fraction rationnelle en z est attendue, par ex. z/(z - 0.5)."))
    X = sp.nsimplify(X, rational=True)
    n = sp.Symbol("n", integer=True, nonnegative=True)
    Xz = sp.apart(sp.cancel(X / zs), zs, full=False)
    seq = sp.Integer(0)
    for term in sp.Add.make_args(Xz):
        c, rest = term.as_independent(zs)
        num, den = sp.fraction(sp.factor(rest))
        if den == zs:                       # c/z in X/z: a constant c in X(z), i.e. c δ[n]
            seq += c * num * sp.KroneckerDelta(n, 0)
            continue
        base, k = (den.base, int(den.exp)) if isinstance(den, sp.Pow) else (den, 1)
        pl = sp.Poly(base, zs)
        if num.has(zs) or pl.degree() != 1:
            raise ParseError(T("Pôles complexes ou numérateur non constant : décomposition non prise en charge, essayez des pôles réels simples."))
        a, b = pl.all_coeffs()
        p = -b / a
        coef = c * num / a ** k
        # Z{C(n, k−1) p^(n−k+1)} = z/(z − p)^k
        seq += coef * sp.binomial(n, k - 1) * p ** (n - k + 1)
    seq = sp.simplify(seq)
    res.interpretation(rf"X(z) = {tex(X)}", f"X(z) = {txt(X)}")
    res.add(T("Suite"), item(latex=rf"x[n] = {tex(seq)}", text=f"x[n] = {txt(seq)}", caption=T("pour n ≥ 0 (suite causale)")), primary=True)
    res.add(T("Méthode"), [item(latex=rf"\frac{{X(z)}}{{z}} = {tex(Xz)}", text=f"X(z)/z = {txt(Xz)}", caption=T("éléments simples de X(z)/z")),
                           item(latex=r"\frac{z}{z - p} \longleftrightarrow p^n,\quad \frac{z}{(z - p)^2} \longleftrightarrow n\,p^{n-1}",
                                text="z/(z − p) ↔ p^n, z/(z − p)² ↔ n p^(n−1)", caption=T("table des transformées")) ])
    first = [sp.nsimplify(seq.subs(n, k)) for k in range(6)]
    res.add(T("Premiers termes"), item(latex=", ".join(tex(v) for v in first) + r",\ \ldots", text=", ".join(txt(v) for v in first) + ", …"))
    return True


def _dft(q, res):
    m = (re.match(r"^(?:la\s+)?(?:tfd|tfr|fft|dft|transform[eé]e\s+de\s+fourier\s+(?:discr[eè]te|rapide))\s+(?:de\s+la\s+suite\s+|du\s+signal\s+|de\s+|d'\s*|of\s+(?:the\s+)?(?:sequence\s+|signal\s+)?)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:dft|fft|discrete\s+fourier\s+transform|fast\s+fourier\s+transform)\s+(?:of\s+(?:the\s+)?(?:sequence\s+|signal\s+)?)?(.+)$", q, re.I))
    if not m:
        return False
    body = m.group(1).strip().strip("()[]{}")
    try:
        xs = [sp.nsimplify(parse_math(v), rational=True) for v in re.split(r"\s*[,;]\s*", body) if v]
    except ParseError:
        return False
    if len(xs) < 2 or len(xs) > 16 or not all(v.is_number for v in xs):
        raise ParseError(T("Une suite de 2 à 16 nombres est attendue, par ex. « TFD de 1, 2, 3, 4 »."))
    N = len(xs)
    W = sp.exp(-2 * sp.pi * sp.I / N)
    Xk = [sp.nsimplify(sp.expand_complex(sp.simplify(sum(x * W ** (k * j) for j, x in enumerate(xs))))) for k in range(N)]
    Xk = [sp.simplify(v) if sp.count_ops(sp.simplify(v)) <= sp.count_ops(v) else v for v in Xk]
    res.interpretation(rf"x = ({', '.join(tex(v) for v in xs)}),\quad N = {N}", f"x = ({', '.join(txt(v) for v in xs)}), N = {N}")
    res.add(T("Transformée de Fourier discrète"), [item(latex=rf"X_{{{k}}} = {tex(v)}", text=f"X{k} = {_ctxt(v)}") for k, v in enumerate(Xk)], primary=True)
    res.add(T("Formule"), item(latex=rf"X_k = \sum_{{n=0}}^{{{N - 1}}} x_n\, e^{{-2i\pi kn/{N}}}", text=f"X_k = Σ x_n e^(−2iπkn/{N})"))
    mods = [sp.simplify(sp.Abs(v)) for v in Xk]
    res.add(T("Spectre d'amplitude"), item(latex=", ".join(rf"|X_{{{k}}}| = {tex(v)}" for k, v in enumerate(mods)), text=", ".join(f"|X{k}| = {txt(v)}" for k, v in enumerate(mods)),
                                           caption=T("X₀ est la somme des échantillons ; pour un signal réel, X_(N−k) est le conjugué de X_k")))
    return True


def _sampling(q, res):
    m = (re.search(r"(?:fr[eé]quence\s+d'[eé]chantillonnage\s+(?:minimale|minimum)|fr[eé]quence\s+de\s+nyquist|crit[eè]re\s+de\s+(?:nyquist|shannon)|th[eé]or[eè]me\s+(?:de\s+)?(?:shannon|nyquist)"
                   r"|nyquist\s+(?:rate|frequency)|minimum\s+sampling\s+(?:rate|frequency)|sampling\s+theorem)", q, re.I))
    alias = re.search(r"(?:repliement|aliasing|alias)", q, re.I)
    if not (m or alias):
        return False
    freqs = [(float(v.replace(",", ".")), u) for v, u in re.findall(r"(\d+(?:[.,]\d+)?)\s*(Hz|kHz|MHz|GHz)\b", q)]
    mult = {"Hz": 1, "kHz": 1e3, "MHz": 1e6, "GHz": 1e9}
    if not freqs:
        return False
    def show(v):
        for u, f in (("GHz", 1e9), ("MHz", 1e6), ("kHz", 1e3)):
            if v >= f:
                return f"{v / f:.6g} {u}"
        return f"{v:.6g} Hz"
    vals = [v * mult[u] for v, u in freqs]
    if alias and len(vals) >= 2:
        f0, fs = vals[0], vals[1]
        fa = abs(f0 - fs * round(f0 / fs))
        res.interpretation(rf"f = {show(f0)},\quad f_e = {show(fs)}".replace(" Hz", r"\ \text{Hz}").replace(" kHz", r"\ \text{kHz}").replace(" MHz", r"\ \text{MHz}"),
                           f"f = {show(f0)}, fe = {show(fs)}")
        res.add(T("Fréquence apparente"), item(latex=rf"f_a = |f - k f_e| = \text{{{show(fa)}}}", text=f"fa = |f − k fe| = {show(fa)}",
                                               caption=T("repliement : f > fe/2") if f0 > fs / 2 else T("pas de repliement : f ≤ fe/2")), primary=True)
        res.add(T("Théorème de Shannon"), note(T("Sans repliement si fe > 2 f, soit ici fe > %(f)s.", f=show(2 * f0))))
        return True
    if re.search(r"fr[eé]quence\s+de\s+nyquist(?!\s+minimale)|nyquist\s+frequency", q, re.I) and re.search(r"[eé]chantillonn[eé]|sampled|sampling\s+(?:at|rate)|fe\s*=|fs\s*=", q, re.I):
        fs = vals[0]
        res.interpretation(rf"f_e = \text{{{show(fs)}}}", f"fe = {show(fs)}")
        res.add(T("Fréquence de Nyquist"), item(latex=rf"f_N = \frac{{f_e}}{{2}} = \text{{{show(fs / 2)}}}", text=f"fN = fe/2 = {show(fs / 2)}",
                                                caption=T("plus haute fréquence représentable sans repliement")), primary=True)
        return True
    fmax = max(vals)
    res.interpretation(rf"f_{{\max}} = \text{{{show(fmax)}}}", f"fmax = {show(fmax)}")
    res.add(T("Fréquence d'échantillonnage minimale"), item(latex=rf"f_e > 2 f_{{\max}} = \text{{{show(2 * fmax)}}}", text=f"fe > 2 fmax = {show(2 * fmax)}",
                                                            caption=T("critère de Nyquist-Shannon")), primary=True)
    res.add(T("En pratique"), note(T("On échantillonne un peu au-dessus, avec un filtre anti-repliement : par exemple 44,1 kHz pour l'audio limité à 20 kHz.")))
    return True


def _rc_filter(q, res):
    if not re.search(r"fr[eé]quence\s+de\s+coupure|cut-?off\s+frequency|corner\s+frequency|filtre\s+(?:rc|passe)|(?:rc|low[- ]pass|high[- ]pass)\s+filter", q, re.I):
        return False
    R = re.search(r"\bR\s*=\s*" + _NUM + r"\s*(MΩ|kΩ|Ω|Mohm|kohm|ohms?|k|M)?", q)
    C = re.search(r"\bC\s*=\s*" + _NUM + r"\s*(µF|μF|uF|nF|pF|mF|F)\b", q)
    L = re.search(r"\bL\s*=\s*" + _NUM + r"\s*(mH|µH|μH|uH|H)\b", q)
    if not R or not (C or L):
        return False
    rv = float(R.group(1).replace(",", ".")) * {"MΩ": 1e6, "M": 1e6, "Mohm": 1e6, "kΩ": 1e3, "k": 1e3, "kohm": 1e3}.get(R.group(2) or "", 1)
    if C:
        cv = float(C.group(1).replace(",", ".")) * {"µF": 1e-6, "μF": 1e-6, "uF": 1e-6, "nF": 1e-9, "pF": 1e-12, "mF": 1e-3, "F": 1}[C.group(2)]
        tau = rv * cv
        form, lab = r"f_c = \frac{1}{2\pi R C}", "fc = 1/(2πRC)"
    else:
        lv = float(L.group(1).replace(",", ".")) * {"mH": 1e-3, "µH": 1e-6, "μH": 1e-6, "uH": 1e-6, "H": 1}[L.group(2)]
        tau = lv / rv
        form, lab = r"f_c = \frac{R}{2\pi L}", "fc = R/(2πL)"
    fc = 1 / (2 * math.pi * tau)
    res.interpretation(rf"\text{{{T('filtre du premier ordre')}}}\ R = \text{{{R.group(0).split('=')[1].strip()}}},\ " + (rf"C = \text{{{C.group(0).split('=')[1].strip()}}}" if C else rf"L = \text{{{L.group(0).split('=')[1].strip()}}}"),
                       f"{T('filtre du premier ordre')}{colon()}{R.group(0)}, {(C or L).group(0)}")
    res.add(T("Fréquence de coupure"), [item(latex=rf"{form} \approx {fc:.6g}\ \text{{Hz}}", text=f"{lab} ≈ {fc:.6g} Hz"),
                                        item(latex=rf"\omega_c = \frac{{1}}{{\tau}} \approx {1 / tau:.6g}\ \text{{rad/s}}", text=f"ωc = 1/τ ≈ {1 / tau:.6g} rad/s")], primary=True)
    res.add(T("Constante de temps"), item(latex=rf"\tau = {'RC' if C else 'L/R'} \approx {tau:.6g}\ \text{{s}}", text=f"τ ≈ {tau:.6g} s"))
    res.add(T("Lecture"), note(T("À la fréquence de coupure, le gain vaut 1/√2 (−3 dB) et la phase ±45° ; au-delà (passe-bas) l'atténuation est de 20 dB par décade.")))
    return True


# ================================================================== electronics

_UNITS_R = {"MΩ": 1e6, "kΩ": 1e3, "Ω": 1, "Mohm": 1e6, "kohm": 1e3, "ohm": 1, "ohms": 1, "k": 1e3, "M": 1e6, "": 1}


def _res_val(q, name):
    m = re.search(r"\b(?:" + name + r")\s*=\s*" + _NUM + r"\s*(MΩ|kΩ|Ω|Mohm|kohm|ohms?|k(?![A-Za-z])|M(?![A-Za-z]))?", q)
    if not m:
        return None
    return float(m.group(1).replace(",", ".")) * _UNITS_R.get(m.group(2) or "", 1)


def _ohms(v):
    for u, f in (("MΩ", 1e6), ("kΩ", 1e3)):
        if v >= f:
            return f"{v / f:.6g} {u}"
    return f"{v:.6g} Ω"


def _opamp(q, res):
    inv = re.search(r"\binverseur\b|\binverting\b|\binvertisseur\b", q, re.I) and not re.search(r"non[- ]inverseur|non[- ]inverting", q, re.I)
    noninv = re.search(r"non[- ]inverseur|non[- ]inverting", q, re.I)
    follower = re.search(r"suiveur|voltage\s+follower|buffer", q, re.I)
    if not (inv or noninv or follower) or not re.search(r"ampli|montage|op[- ]amp|aop|\bao\b|gain|follower|suiveur", q, re.I):
        return False
    vin = re.search(r"(?:Ve|Vin|ve|vin|entr[eé]e|input)\s*(?:=|:|de|of)?\s*" + _NUM + r"\s*(mV|V)\b", q)
    vin_v = float(vin.group(1).replace(",", ".")) * (1e-3 if vin.group(2) == "mV" else 1) if vin else None
    if follower:
        G, form, ft = 1.0, "G = 1", "G = 1"
        res.interpretation(rf"\text{{{T('montage suiveur')}}}", T("montage suiveur"))
    else:
        R1 = _res_val(q, r"R_?1|Ri|Rin|Re")
        Rf = _res_val(q, r"R_?f|Rf|R_?2|R2|Rr|Rc")
        if R1 is None or Rf is None:
            res.interpretation(rf"\text{{{T('amplificateur inverseur') if inv else T('amplificateur non inverseur')}}}",
                               T("amplificateur inverseur") if inv else T("amplificateur non inverseur"))
            res.add(T("Gain"), item(latex=r"G = \frac{V_s}{V_e} = -\frac{R_f}{R_1}" if inv else r"G = \frac{V_s}{V_e} = 1 + \frac{R_2}{R_1}",
                                    text="G = Vs/Ve = −Rf/R1" if inv else "G = Vs/Ve = 1 + R2/R1"), primary=True)
            res.add(T("Exemple"), note(T("Donnez les résistances pour un calcul, par ex. « amplificateur inverseur R1 = 1 kΩ, Rf = 10 kΩ ».")))
            return True
        if inv:
            G = -Rf / R1
            form, ft = rf"G = -\frac{{R_f}}{{R_1}} = -\frac{{{_ohms(Rf)}}}{{{_ohms(R1)}}}", "G = −Rf/R1"
        else:
            G = 1 + Rf / R1
            form, ft = rf"G = 1 + \frac{{R_2}}{{R_1}} = 1 + \frac{{{_ohms(Rf)}}}{{{_ohms(R1)}}}", "G = 1 + R2/R1"
        form = form.replace("Ω", r"\,\Omega").replace("k\\,", r"\text{k}\,").replace("M\\,", r"\text{M}\,")
        res.interpretation(rf"\text{{{T('amplificateur inverseur') if inv else T('amplificateur non inverseur')}}}\ R_1 = {_ohms(R1)},\ {'R_f' if inv else 'R_2'} = {_ohms(Rf)}".replace("Ω", r"\Omega"),
                           f"{T('amplificateur inverseur') if inv else T('amplificateur non inverseur')}{colon()}R1 = {_ohms(R1)}, {'Rf' if inv else 'R2'} = {_ohms(Rf)}")
    items = [item(latex=rf"{form} = {G:.6g}", text=f"{ft} = {G:.6g}"),
             item(latex=rf"20 \log_{{10}} |G| \approx {20 * math.log10(abs(G)):.4g}\ \text{{dB}}", text=f"20 log10 |G| ≈ {20 * math.log10(abs(G)):.4g} dB")]
    if vin_v is not None:
        items.append(item(latex=rf"V_s = G\,V_e \approx {G * vin_v:.6g}\ \text{{V}}", text=f"Vs = G Ve ≈ {G * vin_v:.6g} V", caption=T("tant que l'amplificateur ne sature pas")))
    res.add(T("Gain"), items, primary=True)
    res.add(T("Hypothèses"), note(T("Amplificateur opérationnel idéal en régime linéaire : courants d'entrée nuls et V+ = V−.")
                                  + (T(" Le signe moins traduit l'inversion de phase (180°).") if inv else "")))
    return True


def _thevenin(q, res):
    if not re.search(r"th[eé]venin|norton", q, re.I):
        return False
    E = re.search(r"\b(?:E|U|V)\s*=\s*" + _NUM + r"\s*V\b", q)
    R1, R2, RL = _res_val(q, r"R_?1"), _res_val(q, r"R_?2"), _res_val(q, r"R_?L|R_?c|R_?ch")
    if not E or R1 is None or R2 is None:
        res.interpretation(rf"\text{{{T('théorème de Thévenin')}}}", T("théorème de Thévenin"))
        res.add(T("Énoncé"), note(T("Vu de deux bornes, tout circuit linéaire équivaut à une source de tension Eth (la tension à vide) en série avec "
                                    "une résistance Rth (la résistance vue des bornes, sources éteintes). Norton : source de courant IN = Eth/Rth "
                                    "en parallèle avec Rth.")), primary=True)
        res.add(T("Exemple"), note(T("Donnez les valeurs pour un calcul, par ex. « théorème de Thévenin E = 12 V, R1 = 4 Ω, R2 = 6 Ω ».")))
        return True
    e = float(E.group(1).replace(",", "."))
    eth = e * R2 / (R1 + R2)
    rth = R1 * R2 / (R1 + R2)
    res.interpretation(rf"E = {e:g}\ \text{{V}},\ R_1 = {_ohms(R1)},\ R_2 = {_ohms(R2)}".replace("Ω", r"\Omega"), f"E = {e:g} V, R1 = {_ohms(R1)}, R2 = {_ohms(R2)}")
    items = [item(latex=rf"E_{{th}} = E\,\frac{{R_2}}{{R_1 + R_2}} \approx {eth:.6g}\ \text{{V}}", text=f"Eth = E R2/(R1 + R2) ≈ {eth:.6g} V", caption=T("tension à vide")),
             item(latex=rf"R_{{th}} = \frac{{R_1 R_2}}{{R_1 + R_2}} \approx {_ohms(rth)}".replace("Ω", r"\Omega"), text=f"Rth = R1 R2/(R1 + R2) ≈ {_ohms(rth)}",
                  caption=T("résistance vue de la sortie, source éteinte"))]
    res.add(T("Générateur de Thévenin"), items, primary=True)
    res.add(T("Générateur de Norton"), item(latex=rf"I_N = \frac{{E_{{th}}}}{{R_{{th}}}} \approx {eth / rth:.6g}\ \text{{A}},\quad R_N = R_{{th}}", text=f"IN = Eth/Rth ≈ {eth / rth:.6g} A, RN = Rth"))
    if RL is not None:
        i = eth / (rth + RL)
        res.add(pick("Charge", "Load"), item(latex=rf"I = \frac{{E_{{th}}}}{{R_{{th}} + R_L}} \approx {i:.6g}\ \text{{A}},\quad U_L \approx {i * RL:.6g}\ \text{{V}}", text=f"I ≈ {i:.6g} A, UL ≈ {i * RL:.6g} V"))
    res.add(T("Circuit supposé"), note(T("Source E en série avec R1, sortie prise aux bornes de R2 (pont diviseur).")))
    return True


def _led(q, res):
    if not re.search(r"\bLED\b|\bDEL\b|diode\s+[eé]lectroluminescente", q, re.I):
        return False
    volts = [float(v.replace(",", ".")) for v in re.findall(r"(\d+(?:[.,]\d+)?)\s*V\b", q)]
    cur = re.search(r"(\d+(?:[.,]\d+)?)\s*(mA|A)\b", q)
    if len(volts) < 2 or not cur:
        return False
    vs, vf = max(volts), min(volts)
    i = float(cur.group(1).replace(",", ".")) * (1e-3 if cur.group(2) == "mA" else 1)
    R = (vs - vf) / i
    e12 = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
    dec = 10 ** math.floor(math.log10(R))
    std = next((v * dec for v in e12 + [10.0] if v * dec >= R * (1 - 1e-9)), R)
    res.interpretation(rf"V_{{\text{{alim}}}} = {vs:g}\ \text{{V}},\ V_F = {vf:g}\ \text{{V}},\ I = {i * 1000:g}\ \text{{mA}}".replace("alim", pick("alim", "supply")),
                       f"{pick('alimentation', 'supply')} {vs:g} V, LED {vf:g} V, {i * 1000:g} mA")
    res.add(T("Résistance série"), [item(latex=rf"R = \frac{{V_{{\text{{{pick('alim', 'supply')}}}}} - V_F}}{{I}} = \frac{{{vs:g} - {vf:g}}}{{{i:g}}} = {_ohms(R)}".replace("Ω", r"\Omega"),
                                         text=f"R = (V − VF)/I = ({vs:g} − {vf:g})/{i:g} = {_ohms(R)}"),
                                    item(latex=rf"R_{{E12}} = {_ohms(std)}".replace("Ω", r"\Omega"), text=f"R(E12) = {_ohms(std)}", caption=T("valeur normalisée immédiatement supérieure"))], primary=True)
    res.add(T("Puissance dissipée"), item(latex=rf"P = (V - V_F)\,I = {(vs - vf) * i * 1000:.4g}\ \text{{mW}}", text=f"P = (V − VF) I = {(vs - vf) * i * 1000:.4g} mW",
                                          caption=T("une résistance de 1/4 W suffit") if (vs - vf) * i <= 0.125 else T("prévoir une résistance de puissance suffisante")))
    return True


def _decibels(q, res):
    low = q.lower()
    m_ratio = (re.match(r"^(?:un\s+)?gain\s+(?:de\s+)?" + _NUM + r"\s*(?:fois\s+)?en\s+d[eé]cibels?$", low)
               or re.match(r"^(?:a\s+)?" + _NUM + r"\s*(?:times|x|×)?\s*(?:gain|ratio|amplification)\s+in\s+(?:db|decibels?)$", low)
               or re.match(r"^(?:convertir\s+)?(?:un\s+)?(?:rapport|gain)\s+(?:de\s+puissance\s+|en\s+puissance\s+|en\s+tension\s+|de\s+tension\s+)?(?:de\s+)?" + _NUM + r"\s+en\s+d[eé]cibels?$", low)
               or re.match(r"^(?:(?:power|voltage)\s+)?(?:ratio|gain)\s+(?:of\s+)?" + _NUM + r"\s+(?:in|to)\s+(?:db|decibels?)$", low))
    m_db = (re.match(r"^(?:le\s+)?(?:rapport|gain)\s+(?:de\s+puissance\s+|en\s+puissance\s+|de\s+tension\s+|en\s+tension\s+)?(?:pour|correspondant\s+[aà]|de)\s+" + _NUM + r"\s*db$", low)
            or re.match(r"^(?:the\s+)?(?:power\s+|voltage\s+)?(?:ratio|gain)\s+(?:for|of)\s+" + _NUM + r"\s*db$", low)
            or re.match(r"^" + _NUM + r"\s*db\s+(?:en|to|in|as\s+a)\s+(?:rapport|ratio|gain)$", low))
    if not (m_ratio or m_db):
        return False
    power_only = bool(re.search(r"puissance|power", low))
    volt_only = bool(re.search(r"tension|voltage|amplitude", low))
    if m_ratio:
        r = float(m_ratio.group(1).replace(",", "."))
        if r <= 0:
            raise ParseError(T("Un rapport strictement positif est attendu."))
        res.interpretation(rf"\text{{{T('rapport')}}}\ {r:g}", f"{T('rapport')} {r:g}")
        pw = item(latex=rf"10 \log_{{10}} {r:g} \approx {10 * math.log10(r):.4g}\ \text{{dB}}", text=f"10 log10 {r:g} ≈ {10 * math.log10(r):.4g} dB", caption=T("rapport de puissances"))
        vt = item(latex=rf"20 \log_{{10}} {r:g} \approx {20 * math.log10(r):.4g}\ \text{{dB}}", text=f"20 log10 {r:g} ≈ {20 * math.log10(r):.4g} dB", caption=T("rapport de tensions (amplitudes)"))
        items = [pw] if power_only else [vt] if volt_only else [vt, pw]
        res.add(T("En décibels"), items, primary=True)
    else:
        d = float(m_db.group(1).replace(",", "."))
        res.interpretation(rf"{d:g}\ \text{{dB}}", f"{d:g} dB")
        pw = item(latex=rf"10^{{{d:g}/10}} \approx {10 ** (d / 10):.6g}", text=f"10^({d:g}/10) ≈ {10 ** (d / 10):.6g}", caption=T("rapport de puissances"))
        vt = item(latex=rf"10^{{{d:g}/20}} \approx {10 ** (d / 20):.6g}", text=f"10^({d:g}/20) ≈ {10 ** (d / 20):.6g}", caption=T("rapport de tensions (amplitudes)"))
        items = [pw] if power_only else [vt] if volt_only else [pw, vt]
        res.add(T("Rapport"), items, primary=True)
    res.add(T("Règle"), note(T("Puissances : 10 log₁₀ ; tensions ou amplitudes : 20 log₁₀ (la puissance varie comme le carré de la tension). +3 dB ≈ ×2 en puissance, +20 dB = ×10 en tension.")))
    return True


def _power_factor(q, res):
    if not re.search(r"facteur\s+de\s+puissance|power\s+factor|puissance\s+(?:apparente|r[eé]active)|(?:apparent|reactive)\s+power|cos\s*φ|cos\s*phi|triphas|three[- ]phase|3[- ]phase", q, re.I):
        return False
    tri = re.search(r"triphas|three[- ]phase|3[- ]phase", q, re.I)
    P = re.search(r"\bP\s*=\s*" + _NUM + r"\s*(kW|W)\b", q)
    S = re.search(r"\bS\s*=\s*" + _NUM + r"\s*(kVA|VA)\b", q)
    U = re.search(r"(?:\bU\s*=\s*)?" + _NUM + r"\s*V\b(?!A)", q)
    I = re.search(r"(?:\bI\s*=\s*)?" + _NUM + r"\s*A\b", q)
    cph = re.search(r"(?:cos\s*φ|cos\s*phi|facteur\s+de\s+puissance|power\s+factor|pf)\s*(?:=|:|de|of)?\s*" + _NUM, q, re.I)
    k = lambda m: float(m.group(1).replace(",", ".")) * (1e3 if m.group(2) in ("kW", "kVA") else 1)
    if P and S and not (U and I):
        p, s = k(P), k(S)
        if p > s:
            raise ParseError(T("La puissance active ne peut pas dépasser la puissance apparente."))
        c = p / s
        qv = math.sqrt(s * s - p * p)
        res.interpretation(rf"P = {p:g}\ \text{{W}},\ S = {s:g}\ \text{{VA}}", f"P = {p:g} W, S = {s:g} VA")
        res.add(T("Facteur de puissance"), [item(latex=rf"\cos\varphi = \frac{{P}}{{S}} = {c:.6g}", text=f"cos φ = P/S = {c:.6g}"),
                                            item(latex=rf"\varphi \approx {math.degrees(math.acos(c)):.4g}°", text=f"φ ≈ {math.degrees(math.acos(c)):.4g}°")], primary=True)
        res.add(T("Puissance réactive"), item(latex=rf"Q = \sqrt{{S^2 - P^2}} \approx {qv:.6g}\ \text{{var}}", text=f"Q = √(S² − P²) ≈ {qv:.6g} var"))
        return True
    if U and I:
        u, i = float(U.group(1).replace(",", ".")), float(I.group(1).replace(",", "."))
        c = float(cph.group(1).replace(",", ".")) if cph else None
        f = math.sqrt(3) if tri else 1
        s = f * u * i
        lead = r"\text{" + T("triphasé") + r"}\ " if tri else ""
        res.interpretation(lead + rf"U = {u:g}\ \text{{V}},\ I = {i:g}\ \text{{A}}" + (rf",\ \cos\varphi = {c:g}" if c else ""),
                           (f"{T('triphasé')}, " if tri else "") + f"U = {u:g} V, I = {i:g} A" + (f", cos φ = {c:g}" if c else ""))
        items = []
        if c is not None:
            p = s * c
            items.append(item(latex=(r"P = \sqrt{3}\,U I \cos\varphi" if tri else r"P = U I \cos\varphi") + rf" \approx {p:.6g}\ \text{{W}}",
                              text=("P = √3 U I cos φ" if tri else "P = U I cos φ") + f" ≈ {p:.6g} W", caption=T("puissance active")))
        items.append(item(latex=(r"S = \sqrt{3}\,U I" if tri else r"S = U I") + rf" \approx {s:.6g}\ \text{{VA}}", text=("S = √3 U I" if tri else "S = U I") + f" ≈ {s:.6g} VA",
                          caption=T("puissance apparente")))
        if c is not None:
            items.append(item(latex=rf"Q = S \sin\varphi \approx {s * math.sqrt(1 - c * c):.6g}\ \text{{var}}", text=f"Q = S sin φ ≈ {s * math.sqrt(1 - c * c):.6g} var",
                              caption=T("puissance réactive")))
        res.add(T("Puissances"), items, primary=True)
        if tri:
            res.add(T("Convention"), note(T("U est la tension composée (entre phases) et I le courant de ligne ; avec la tension simple V = U/√3, P = 3 V I cos φ.")))
        return True
    return False


def _transformer(q, res):
    if not re.search(r"transformateur|transformer", q, re.I):
        return False
    turns = re.findall(r"(\d+)\s*(?:spires|turns)", q, re.I)
    turns2 = re.findall(r"(?:N_?1|N_?2|Np|Ns)\s*=\s*(\d+)", q)
    U = re.search(_NUM + r"\s*V\b", q)
    if len(turns) < 2:
        m2 = re.search(r"(\d+)\s*(?:spires|turns)[^0-9]+(?:primaire|primary)[^0-9]*(\d+)", q, re.I)
        turns = list(m2.groups()) if m2 else turns
    if len(turns) < 2:
        m3 = re.search(r"(?:primaire|primary)\D*(\d+)\D+(?:secondaire|secondary)\D*(\d+)", q, re.I)
        turns = list(m3.groups()) if m3 else turns2
    if len(turns) < 2:
        nums = re.findall(r"(\d+)\s*(?:spires|turns)?\s*(?:au\s+|at\s+the\s+|on\s+the\s+)?(?:primaire|primary|secondaire|secondary)", q, re.I)
        turns = nums
    if len(turns) < 2 or not U:
        return False
    n1, n2 = int(turns[0]), int(turns[1])
    u1 = float(U.group(1).replace(",", "."))
    m = n2 / n1
    u2 = u1 * m
    res.interpretation(rf"U_1 = {u1:g}\ \text{{V}},\ N_1 = {n1},\ N_2 = {n2}", f"U1 = {u1:g} V, N1 = {n1}, N2 = {n2}")
    res.add(T("Tension secondaire"), [item(latex=rf"U_2 = U_1 \frac{{N_2}}{{N_1}} = {u2:.6g}\ \text{{V}}", text=f"U2 = U1 N2/N1 = {u2:.6g} V"),
                                      item(latex=rf"m = \frac{{N_2}}{{N_1}} = {m:.6g}", text=f"m = N2/N1 = {m:.6g}", caption=T("rapport de transformation"))], primary=True)
    I1 = re.search(r"\bI_?1\s*=\s*" + _NUM + r"\s*A\b", q)
    if I1:
        i1 = float(I1.group(1).replace(",", "."))
        res.add(T("Courant secondaire"), item(latex=rf"I_2 = \frac{{I_1}}{{m}} = {i1 / m:.6g}\ \text{{A}}", text=f"I2 = I1/m = {i1 / m:.6g} A"))
    res.add(T("Hypothèse"), note(T("Transformateur parfait : U₂/U₁ = N₂/N₁ = I₁/I₂ (puissance conservée). Abaisseur si m < 1, élévateur si m > 1.")))
    return True


def _battery(q, res):
    if not re.search(r"autonomie|dur[eé]e\s+de\s+vie\s+d'une\s+batterie|battery\s+life|batterie|battery|accumulateur|pile", q, re.I):
        return False
    cap = re.search(_NUM + r"\s*(mAh|Ah)\b", q)
    cur = re.search(_NUM + r"\s*(mA|A)\b(?!h)", q)
    if not cap or not cur:
        return False
    c = float(cap.group(1).replace(",", ".")) * (1 if cap.group(2) == "mAh" else 1000)
    i = float(cur.group(1).replace(",", ".")) * (1 if cur.group(2) == "mA" else 1000)
    h = c / i
    res.interpretation(rf"{c:g}\ \text{{mAh}},\ {i:g}\ \text{{mA}}", f"{c:g} mAh, {i:g} mA")
    hh, mm = int(h), round((h - int(h)) * 60)
    res.add(T("Autonomie"), [item(latex=rf"t = \frac{{Q}}{{I}} = \frac{{{c:g}}}{{{i:g}}} = {h:.4g}\ \text{{h}}", text=f"t = Q/I = {h:.4g} h",
                                  caption=pick(f"soit {hh} h {mm:02d} min", f"i.e. {hh} h {mm:02d} min"))], primary=True)
    res.add(T("En pratique"), note(T("Durée théorique : la capacité réelle baisse avec un fort courant, le froid et l'usure ; compter souvent 70 à 80 % de cette valeur.")))
    return True


def _series_loop(q, res):
    if not re.search(r"loi\s+des\s+mailles|kirchhoff'?s?\s+voltage\s+law|\bkvl\b|en\s+s[eé]rie|in\s+series", q, re.I):
        return False
    E = re.search(r"(?:\bE\s*=\s*|\bU\s*=\s*)?" + _NUM + r"\s*V\b", q)
    Rs = [(name, float(v.replace(",", ".")) * _UNITS_R.get(u or "", 1))
          for name, v, u in re.findall(r"\b(R_?\d)\s*=\s*" + _NUM + r"\s*(MΩ|kΩ|Ω|Mohm|kohm|ohms?)?", q)]
    if not E or len(Rs) < 2:
        return False
    e = float(E.group(1).replace(",", "."))
    Rt = sum(r for _, r in Rs)
    i = e / Rt
    res.interpretation(rf"E = {e:g}\ \text{{V}},\ " + ",\\ ".join(f"{n} = {_ohms(r)}".replace("Ω", r"\Omega") for n, r in Rs) + rf"\ \text{{({T('en série')})}}",
                       f"E = {e:g} V, " + ", ".join(f"{n} = {_ohms(r)}" for n, r in Rs) + f" ({T('en série')})")
    res.add(T("Courant"), item(latex=rf"I = \frac{{E}}{{\sum R}} = \frac{{{e:g}}}{{{Rt:g}}} = {i:.6g}\ \text{{A}}", text=f"I = E/ΣR = {e:g}/{Rt:g} = {i:.6g} A"), primary=True)
    res.add(T("Tensions"), [item(latex=rf"U_{{{n[1:].lstrip('_')}}} = {n}\,I = {r * i:.6g}\ \text{{V}}", text=f"U{n[1:].lstrip('_')} = {n} I = {r * i:.6g} V") for n, r in Rs]
            + [note(T("Loi des mailles : E = %(s)s V, la somme des tensions aux bornes des résistances.", s=" + ".join(f"{r * i:.6g}" for _, r in Rs)))])
    return True


_COLOURS = [("noir", "black"), ("marron", "brown"), ("rouge", "red"), ("orange", "orange"), ("jaune", "yellow"), ("vert", "green"),
            ("bleu", "blue"), ("violet", "violet"), ("gris", "grey"), ("blanc", "white")]
_TOL = {"or": 5, "gold": 5, "argent": 10, "silver": 10, "marron": 1, "brown": 1, "rouge": 2, "red": 2}


def _colour_code(q, res):
    if not (re.search(r"code\s+(?:des\s+)?couleurs?|color\s+code|colour\s+code|bandes?\s+de\s+couleur|color\s+bands?", q, re.I)
            and re.search(r"r[eé]sistan|resistor|ohm|Ω", q, re.I)):
        return False
    low = q.lower()
    names = {}
    for k, (fr, en) in enumerate(_COLOURS):
        names[fr] = k
        names[en] = k
    names["gray"] = 8
    names["brun"] = 1
    words = re.findall(r"[a-zéè]+", low)
    seq = [w for w in words if w in names or w in ("or", "gold", "argent", "silver")]
    val = re.search(_NUM + r"\s*(MΩ|kΩ|Ω|k|M|ohms?)?\b", q)
    if len(seq) >= 3:
        d1, d2, mult = seq[0], seq[1], seq[2]
        if any(x in ("or", "gold", "argent", "silver") for x in (d1, d2)) or mult not in names:
            if mult in ("or", "gold"):
                factor = 0.1
            elif mult in ("argent", "silver"):
                factor = 0.01
            else:
                raise ParseError(T("Couleurs non reconnues pour une résistance à 4 bandes."))
        else:
            factor = 10 ** names[mult]
        v = (10 * names[d1] + names[d2]) * factor
        tol = _TOL.get(seq[3]) if len(seq) >= 4 else 20
        res.interpretation(r"\text{" + ", ".join(seq) + "}", ", ".join(seq))
        res.add(T("Valeur"), item(latex=rf"({names[d1]}{names[d2]}) \times {factor:g} = \text{{{_ohms(v)}}}", text=f"{names[d1]}{names[d2]} × {factor:g} = {_ohms(v)}",
                                  caption=T("tolérance ± %(t)s %%", t=tol) if tol else None), primary=True)
        res.add(T("Lecture"), note(T("Deux premières bandes : chiffres ; troisième : puissance de 10 (multiplicateur) ; quatrième : tolérance (or ± 5 %, argent ± 10 %, absente ± 20 %).")))
        return True
    if val:
        v = float(val.group(1).replace(",", ".")) * _UNITS_R.get((val.group(2) or "").replace("ohms", "ohm"), 1)
        if v < 1:
            raise ParseError(T("Valeur trop petite pour le code à 4 bandes."))
        e = int(math.floor(math.log10(v))) - 1
        digits = round(v / 10 ** e)
        if digits >= 100:
            digits //= 10
            e += 1
        d1, d2 = divmod(digits, 10)
        if e < 0 or e > 9:
            raise ParseError(T("Valeur hors du code à 4 bandes."))
        cols = [_COLOURS[d1], _COLOURS[d2], _COLOURS[e]]
        shown = [pick(c[0], c[1]) for c in cols]
        res.interpretation(rf"\text{{{_ohms(v)}}}", _ohms(v))
        res.add(T("Bandes de couleur"), item(latex=r"\text{" + ", ".join(shown) + "}", text=", ".join(shown), caption=T("puis la bande de tolérance (or : ± 5 %)")), primary=True)
        return True
    return False


# ================================================================== dispatcher

_SUBS = (_poles_zeros, _stable, _routh_q, _responses, _bode, _static_gain, _final_value, _closed_loop, _static_error, _margins,
         _second_order, _inverse_z, _dft, _sampling, _rc_filter, _opamp, _thevenin, _led, _decibels, _power_factor, _transformer,
         _battery, _series_loop, _colour_code)


def handle_signals_electronics(q, res):
    q = q.strip().rstrip(" ?")
    for sub in _SUBS:
        if sub(q, res):
            return True
    return False
