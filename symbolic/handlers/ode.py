"""Differential equations: single equations and systems, equilibria and phase portraits."""

from __future__ import annotations

import re

import sympy as sp
from sympy import Derivative, Eq, S, Symbol

from .. import plotting
from .. import steps as st
from ..i18n import T
from ..parsing import ParseError, parse_math, split_relation, split_top
from .common import _cmd, extract_range, item, note, tex, time_limit, Timeout, txt, _VAR_ORDER
from .numerical import _numeric_ode, _ode_numeric_pods


# ------------------------------------------------------------------ ODE

_ODE_TRIGGER = re.compile(r"(?<![A-Za-z_])[yfA-Z]\s*'|\bd[yA-Z]\s*/\s*d[xt]|\bd\^?2\s*y\s*/\s*d[xt]\^?2")


def _expanded_solution(sol):
    """y = (C1 + C2 e^x) e^x  ->  y = C1 e^x + C2 e^(2x), when that reads better."""
    if not isinstance(sol, Eq):
        return sol
    rhs = sol.rhs
    try:
        alt = sp.expand(rhs)
    except Exception:
        return sol
    consts = [c for c in rhs.free_symbols if re.fullmatch(r"C\d+", c.name)]
    if alt != rhs and alt.is_Add and len(alt.args) <= 6 and consts and \
            all(sum(1 for c in consts if t.has(c)) <= 1 for t in alt.args) and sp.count_ops(alt) <= sp.count_ops(rhs) + 4:
        return Eq(sol.lhs, alt)
    return sol


def handle_ode(q, res):
    if not _ODE_TRIGGER.search(q):
        return False
    m = _cmd(q, r"solve|r[eé]soudre|r[eé]sous|dsolve|integrate")
    body = m.group(1) if m else q
    body = re.sub(r"^(?:l['’]\s*)?(?:[eé]quation\s+(?:diff[eé]rentielle\s+)?(?:logistique|de\s+[A-Z][a-z]+|lin[eé]aire)?|"
                  r"(?:the\s+)?(?:logistic|differential)\s+equation|ode|edo)\s*:?\s*", "", body, flags=re.I)
    body, _, range_lo, range_hi = extract_range(body)
    xrange_ = (parse_math(range_lo), parse_math(range_hi)) if range_lo else None
    parts = split_top(body, (",", ";", " and ", " et "))
    mfn = re.search(r"(?<![A-Za-z_])d([A-Z])\s*/\s*d[xt]\b|(?<![A-Za-z_])([A-Z])\s*'", body)
    fname = (mfn.group(1) or mfn.group(2)) if mfn else "f" if re.search(r"(?<![A-Za-z_])f\s*'", body) else "y"
    indep = "t" if (re.search(r"\bt\b|\bd[A-Za-z]\s*/\s*dt\b", body) and not re.search(r"\bx\b|/\s*dx\b", body)) else "x"
    x = Symbol(indep)
    Y = sp.Function(fname)
    local = {f"{fname}d{k}": Derivative(Y(x), (x, k)) for k in range(1, 5)}
    local[f"{fname}fun"] = Y(x)

    def convert(s):
        s = re.sub(rf"\bd\^?2\s*{fname}\s*/\s*d{indep}\^?2", f"{fname}d2", s)
        s = re.sub(rf"\bd{fname}\s*/\s*d{indep}", f"{fname}d1", s)
        for k in (4, 3, 2, 1):
            primes = "'" * k
            s = re.sub(rf"(?<![A-Za-z_]){fname}\s*{primes}(?:\s*\(\s*{indep}\s*\))?", f"{fname}d{k}", s)
        s = re.sub(rf"(?<![A-Za-z_]){fname}\s*\(\s*{indep}\s*\)", f"{fname}fun", s)
        s = re.sub(rf"(?<![A-Za-z_]){fname}\s*\(", f"{fname}*(", s)           # y(1 - y) is a product
        s = re.sub(rf"(?<![A-Za-z_]){fname}(?![A-Za-z_0-9])", f"{fname}fun", s)
        return s

    def as_function(e):
        """« 2xy » : the y glued to x is read as a plain symbol, but it is the unknown function."""
        return e.subs({s_: Y(x) for s_ in e.free_symbols if s_.name == fname})

    eqs, ics = [], {}
    for part in parts:
        ic = re.match(rf"^{fname}\s*('*)\s*\(\s*([^)]+)\)\s*=\s*(.+)$", part)
        if ic and not re.search(indep, ic.group(2)):
            order = len(ic.group(1))
            at = parse_math(ic.group(2))
            val = parse_math(ic.group(3))
            key = Y(at) if order == 0 else Derivative(Y(x), (x, order)).subs(x, at)
            ics[key] = val
            continue
        rel = split_relation(part)
        if rel:
            lhs, rhs = parse_math(convert(rel[0]), local=local), parse_math(convert(rel[2]), local=local)
        else:
            lhs, rhs = parse_math(convert(part), local=local), S.Zero
        eqs.append(Eq(as_function(lhs), as_function(rhs)))
    if not eqs:
        raise ParseError(T("Équation différentielle introuvable."))
    eq = eqs[0]

    def prime_tex(latex):
        for k in (4, 3, 2, 1):
            latex = latex.replace(sp.latex(Derivative(Y(x), (x, k))), fname + "'" * k)
            latex = latex.replace(sp.latex(Derivative(Y(x), (x, k)).subs(x, Symbol("_a")))
                                  .replace("_a", ""), fname + "'" * k)
        latex = latex.replace(sp.latex(Y(x)), fname)
        # y^{2}{\left(x \right)} -> y^{2}
        return re.sub(r"%s\^\{([^{}]+)\}\{\\left\(%s \\right\)\}" % (fname, re.escape(sp.latex(x))),
                      fname + r"^{\1}", latex)

    try:
        main_part = next(p for p in parts if not re.match(rf"^{fname}\s*'*\s*\([^)]*\)\s*=", p) or
                         re.search(indep, p.split("=")[0]))
        rel = split_relation(main_part)
        with sp.evaluate(False):
            lhs_d = parse_math(convert(rel[0] if rel else main_part), local=local, evaluate=False)
            rhs_d = parse_math(convert(rel[2]), local=local, evaluate=False) if rel else S.Zero
        eq_tex = f"{sp.latex(lhs_d, order='none')} = {sp.latex(rhs_d, order='none')}"
    except Exception:
        eq_tex = tex(eq)
    ic_tex = "".join(rf",\quad {fname}{chr(39) * (len(k.args[0].args[1:]) if isinstance(k, sp.Subs) else 0)}"
                     rf"({tex(k.args[2][0] if isinstance(k, sp.Subs) else k.args[0])}) = {tex(v)}"
                     for k, v in ics.items())
    res.interpretation(prime_tex(eq_tex) + ic_tex, body)

    sol_holder = {}

    def found():
        """The step-by-step solution, computed once (None when no method applies)."""
        if "found" not in sol_holder:
            sol_holder["found"] = None          # an interrupted attempt is not retried
            try:
                sol_holder["found"] = st.ode_solve(eq, Y, x, ics)
            except Exception:
                pass
        return sol_holder["found"]

    def solve_ode():
        sols = None
        try:
            with time_limit(6):
                sol = sp.dsolve(eq, Y(x), ics=ics or None)
            if eq.atoms(sp.Float):              # 0.1 y (1 - y/1000): -1000.0/(-1.0 - 9.0 e^(-0.1x)) -> 1000/(1 + 9 e^(-x/10))
                exact = lambda e: sp.simplify(e.xreplace({f_: sp.nsimplify(f_, rational=True) for f_ in e.atoms(sp.Float)}))   # noqa: E731
                sol = [exact(s_) for s_ in sol] if isinstance(sol, list) else exact(sol)
            sols = list(dict.fromkeys(_expanded_solution(s) for s in (sol if isinstance(sol, list) else [sol])))
        except Exception:                       # NotImplementedError, and SymPy's own bugs (Riccati: TypeError)
            pass
        except Timeout:                         # dsolve's share is spent: the steps' own method may still succeed
            pass
        caption = None
        general = lambda e: any(re.fullmatch(r"C\d+", c.name) for c in e.free_symbols)   # noqa: E731
        if sols is None or (not eq.has(sp.I) and any(s.has(sp.I) for s in sols)) or \
                (not ics and not any(general(s) for s in sols)):         # a particular solution only (Riccati)
            mine = found() and st.ode_equations(found(), Y, x, ics)
            if mine:
                sols, caption = mine, found().caption
        if not sols:
            raise NotImplementedError
        sol_holder["sols"] = sols
        return [item(s, caption=caption) for s in sols]

    def steps_tree():
        f = found()
        return f.steps if f else None

    solved = None
    if not res.numeric:
        solved = res.pod(T("Solution") if ics else T("Solution générale"), solve_ode, budget=10, primary=True)
        res.attach_steps(solved, steps_tree, budget=8)
    if ics and (res.numeric or solved is None):
        try:
            with time_limit(8):
                _ode_numeric_pods(eq, Y, x, ics, xrange_, res, primary=True)
        except (Timeout, ParseError, ValueError, TypeError, ArithmeticError):
            pass

    def kind():
        order = sp.ode_order(eq.lhs - eq.rhs, Y(x))
        mine = sol_holder.get("found")
        if mine and mine.label:                 # the method the steps use (classify_ode may be slow)
            return [note(T("Équation différentielle d'ordre %(n)s", n=order)), note(mine.label)]
        hints = sp.classify_ode(eq, Y(x))
        labels = {
            "separable": T("Équation à variables séparables"),
            "1st_linear": T("Équation linéaire du premier ordre"),
            "Bernoulli": T("Équation de Bernoulli"),
            "1st_exact": T("Équation exacte"),
            "nth_linear_constant_coeff_homogeneous": T("Linéaire homogène à coefficients constants"),
            "nth_linear_constant_coeff_undetermined_coefficients": T("Linéaire à coefficients constants (avec second membre)"),
            "nth_linear_constant_coeff_variation_of_parameters": T("Linéaire à coefficients constants (avec second membre)"),
            "1st_homogeneous_coeff_best": T("Équation homogène du premier ordre"),
            "Riccati_special_minus2": T("Équation de Riccati"),
            "1st_rational_riccati": T("Équation de Riccati"),
            "Liouville": T("Équation de Liouville"),
            "2nd_power_series_ordinary": T("Linéaire du second ordre (séries entières)"),
        }
        preferred = ["nth_linear_constant_coeff_homogeneous", "nth_linear_constant_coeff_undetermined_coefficients",
                     "nth_linear_constant_coeff_variation_of_parameters", "1st_linear", "separable", "Bernoulli",
                     "Riccati_special_minus2", "1st_rational_riccati", "1st_homogeneous_coeff_best", "1st_exact", "Liouville", "2nd_power_series_ordinary"]
        named = [labels[h] for h in preferred if h in hints]
        out = [note(T("Équation différentielle d'ordre %(n)s", n=order))]
        if named:
            out.append(note(named[0]))
        return out

    res.pod(T("Classification"), kind, budget=3)

    def plot():
        sols = sol_holder.get("sols")
        if not sols or not ics:
            return None
        series = [(tex(s.lhs), s.rhs) for s in sols if not s.rhs.free_symbols - {x}]
        if not series:
            return None
        return plotting.line_plot(x, series, xrange=tuple(float(v) for v in xrange_) if xrange_ else (-5, 5))

    res.pod(T("Tracé de la solution"), plot)
    return True


# ================================================================== systems of differential equations

# x' = …, but not the French elision in « l'ordre », « d'un »
_PRIMED = re.compile(r"(?<![A-Za-z_])([a-z])\s*('+)(?!\s*[A-Za-zÀ-ÿ])")
_DDT = re.compile(r"(?<![A-Za-z_])d([a-z])\s*/\s*d([a-z])")


def handle_ode_system(q, res):
    m = _cmd(q, r"solve|r[eé]soudre|r[eé]sous|dsolve|syst[eè]me(?:\s+diff[eé]rentiel)?|system")
    body = m.group(1) if m else q
    body, var_name, lo, hi = extract_range(body)
    names = {mm.group(1) for mm in _PRIMED.finditer(body)} | {mm.group(1) for mm in _DDT.finditer(body)}
    if len(names) < 2:
        return False
    indeps = {mm.group(2) for mm in _DDT.finditer(body)}
    t = Symbol(indeps.pop() if len(indeps) == 1 else "t")
    names = sorted(names - {t.name}, key=lambda s_: (_VAR_ORDER.index(s_) if s_ in _VAR_ORDER else 99, s_))
    if len(names) < 2:
        return False
    funcs = {nm: sp.Function(nm) for nm in names}
    local = {}
    for nm, F in funcs.items():
        local[f"{nm}fun"] = F(t)
        for k in range(1, 4):
            local[f"{nm}d{k}"] = Derivative(F(t), (t, k))
    alt = "|".join(names)

    def convert(s_):
        s_ = re.sub(rf"(?<![A-Za-z_])d\^?2\s*({alt})\s*/\s*d{t.name}\^?2", r"\1d2", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])d({alt})\s*/\s*d{t.name}", r"\1d1", s_)
        for k in (3, 2, 1):
            s_ = re.sub(rf"(?<![A-Za-z_])({alt})\s*{chr(39) * k}(?:\s*\(\s*{t.name}\s*\))?", rf"\1d{k}", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])({alt})\s*\(\s*{t.name}\s*\)", r"\1fun", s_)
        s_ = re.sub(rf"(?<![A-Za-z_])({alt})(?![A-Za-z_0-9(])", r"\1fun", s_)
        return s_

    eqs, ics = [], {}
    for part in split_top(body, (",", ";", " and ", " et ")):
        ic = re.match(rf"^({alt})\s*('*)\s*\(\s*([^)]+)\)\s*=\s*(.+)$", part.strip())
        if ic and not re.search(rf"\b{t.name}\b", ic.group(3)):
            F, order = funcs[ic.group(1)], len(ic.group(2))
            at = parse_math(ic.group(3))
            key = F(at) if order == 0 else Derivative(F(t), (t, order)).subs(t, at)
            ics[key] = parse_math(ic.group(4))
            continue
        rel = split_relation(part)
        if not rel or rel[1] not in ("=", "=="):
            return False
        eqs.append(Eq(parse_math(convert(rel[0]), local=local), parse_math(convert(rel[2]), local=local)))
    if len(eqs) < 2:
        return False
    F_list = [funcs[nm](t) for nm in names]

    def shown(e):
        out = tex(e)
        for nm, F in funcs.items():
            for k in (3, 2, 1):
                out = out.replace(sp.latex(Derivative(F(t), (t, k))), nm + "'" * k)
            out = out.replace(sp.latex(F(t)), nm)
        return out

    def shown_ic(k):
        if isinstance(k, sp.Subs):
            return f"{k.args[0].expr.func.__name__}{chr(39) * k.args[0].derivative_count}({tex(k.args[2][0])})"
        return f"{k.func.__name__}({tex(k.args[0])})"

    res.interpretation(r"\begin{cases}" + r"\\".join(shown(e) for e in eqs) + r"\end{cases}" +
                       "".join(rf",\; {shown_ic(k)} = {tex(v)}" for k, v in ics.items()), body)
    holder = {}

    def solve():
        sol = sp.dsolve(eqs, F_list, ics=ics or None)
        sol = sol if isinstance(sol, list) else [sol]
        holder["sol"] = sol
        return [item(latex=shown(s_.lhs) + " = " + tex(sp.simplify(s_.rhs)), text=f"{shown(s_.lhs)} = {txt(sp.simplify(s_.rhs))}")
                for s_ in sol]

    # first-order explicit system x' = F(t, x): equilibrium type and phase portrait
    first = {}
    for e in eqs:
        d = e.lhs if isinstance(e.lhs, Derivative) and e.lhs.derivative_count == 1 else None
        if d is None or d.expr not in F_list or d.expr in first:
            first = None
            break
        first[d.expr] = e.rhs
    rhs = state = None
    if first and len(first) == len(F_list):
        state = [Symbol(f"_u{k}") for k in range(len(F_list))]
        rhs = [first[F].subs(dict(zip(F_list, state))) for F in F_list]
        if any(r.has(Derivative) for r in rhs):
            rhs = None
    linear = rhs is None or not (sp.Matrix(rhs).jacobian(state).free_symbols & set(state))
    if not res.numeric and linear:
        spod = res.pod(T("Solution") if ics else T("Solution générale"), solve, budget=12, primary=True)
        if rhs is not None and len(F_list) == 2 and not ics:
            A_ = sp.Matrix(rhs).jacobian(state)
            if not A_.free_symbols and sp.expand(sp.Matrix(rhs) - A_ * sp.Matrix(state)) == sp.zeros(2, 1):
                res.attach_steps(spod, lambda: st.linear_system_steps(A_, names, t))
    elif not linear and not res.numeric:
        res.add(T("Solution"), note(T("Système non linéaire : pas de solution exacte, voir le portrait de phase.")))
    if rhs is None:
        return True
    if len(F_list) == 2 and not any(r.has(t) for r in rhs):
        res.pod(T("Point d'équilibre"), lambda: _equilibrium_items(rhs, state, names), budget=5)
        res.pod(T("Portrait de phase"), lambda: _phase_portrait(rhs, state, t, names, ics, F_list), budget=10,
                primary=getattr(res, "numeric", False) or "sol" not in holder)
    return True


def _equilibrium_items(rhs, state, names):
    A = sp.Matrix(rhs).jacobian(state)
    if A.free_symbols or sp.expand(sp.Matrix(rhs) - A * sp.Matrix(state)) != sp.zeros(len(state), 1):
        return None                      # nonlinear or not homogeneous: no global classification
    eig = list(A.eigenvals(multiple=True))
    re_, im_ = [sp.re(e) for e in eig], [sp.im(e) for e in eig]
    if any(e == 0 for e in eig):
        kind = T("équilibres non isolés (valeur propre nulle)")
    elif all(v != 0 for v in im_):
        kind = T("centre") if all(v == 0 for v in re_) else T("foyer stable") if re_[0] < 0 else T("foyer instable")
    elif re_[0] * re_[1] < 0:
        kind = T("col (instable)")
    elif eig[0] == eig[1]:
        kind = T("nœud dégénéré stable") if re_[0] < 0 else T("nœud dégénéré instable")
    else:
        kind = T("nœud stable") if re_[0] < 0 else T("nœud instable")
    return [item(latex=rf"A = {tex(A)}", text=f"A = {txt(A)}", caption=T("Matrice du système")),
            item(latex=r"\lambda \in \left\{" + ", ".join(tex(e) for e in eig) + r"\right\}",
                 text="λ ∈ {" + ", ".join(txt(e) for e in eig) + "}", caption=T("Valeurs propres")),
            note(T("Nature de l'équilibre à l'origine : %(k)s.", k=kind))]


def _phase_portrait(rhs, state, t, names, ics, F_list):
    import numpy as np
    curves = []
    start_ic = None
    if all(F.func(0) in ics for F in F_list):
        start_ic = tuple(float(ics[F.func(0)]) for F in F_list)
    R = max(4.0, 1.3 * max(abs(v) for v in start_ic)) if start_ic else 4.0
    starts = [(np.cos(a_) * r_, np.sin(a_) * r_) for r_ in (R / 8, 3 * R / 8) for a_ in np.linspace(0, 2 * np.pi, 7)[:-1]]
    for k, y0 in enumerate(([start_ic] if start_ic else []) + starts):
        pieces = []
        for end in (-4.0, 4.0):
            r = _numeric_ode(rhs, state, t, 0, y0, end)
            if r is not None:
                pieces.append(r)
        if not pieces:
            continue
        ts = np.concatenate([pieces[0][0][::-1], pieces[1][0]]) if len(pieces) == 2 else pieces[0][0]
        xs = np.concatenate([pieces[0][1][0][::-1], pieces[1][1][0]]) if len(pieces) == 2 else pieces[0][1][0]
        ys = np.concatenate([pieces[0][1][1][::-1], pieces[1][1][1]]) if len(pieces) == 2 else pieces[0][1][1]
        far = np.hypot(xs, ys) > 2 * R
        xs, ys = xs.copy(), ys.copy()
        xs[far], ys[far] = np.nan, np.nan
        curves.append({"label": "", "t": ts, "x": xs, "y": ys, "color": 1 if (start_ic and k == 0) else 0})
    out = plotting.curves_from_arrays(tex(t), curves, xlabel=names[0], ylabel=names[1])
    if out:
        out["xrange"], out["yrange"] = [-R, R], [-R, R]
        out["aria"] = T("Portrait de phase")
    return out
