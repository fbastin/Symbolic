"""Step-by-step derivatives, antiderivatives, limits and Taylor expansions."""

from __future__ import annotations

import dataclasses

import sympy as sp
from sympy.integrals import manualintegrate as mi

from ..i18n import T
from .core import NoSteps, Step, m, paren, pm, tex

_t = sp.Symbol("t")   # argument of the functions in the table of derivatives

# ================================================================== derivatives

_DERIVATIVES = {
    sp.sin: sp.cos(_t), sp.cos: -sp.sin(_t), sp.tan: 1 / sp.cos(_t) ** 2, sp.cot: -1 / sp.sin(_t) ** 2,
    sp.sec: sp.sec(_t) * sp.tan(_t), sp.csc: -sp.csc(_t) * sp.cot(_t),
    sp.exp: sp.exp(_t), sp.log: 1 / _t,
    sp.asin: 1 / sp.sqrt(1 - _t**2), sp.acos: -1 / sp.sqrt(1 - _t**2), sp.atan: 1 / (1 + _t**2),
    sp.acot: -1 / (1 + _t**2),
    sp.sinh: sp.cosh(_t), sp.cosh: sp.sinh(_t), sp.tanh: 1 / sp.cosh(_t) ** 2,
    sp.asinh: 1 / sp.sqrt(_t**2 + 1), sp.acosh: 1 / sp.sqrt(_t**2 - 1), sp.atanh: 1 / (1 - _t**2),
    sp.Abs: _t / sp.Abs(_t),
}


def _d(e, x) -> str:
    return rf"\frac{{d}}{{d{tex(x)}}}" + (tex(e) if e.is_Symbol else rf"\left({tex(e)}\right)")


def _diff(e, x):
    """Return (Step, derivative) for d/dx e, recursively explaining the rule used."""
    D = _d(e, x)
    if not e.has(x):
        return Step(T("La dérivée d'une constante est nulle."), rf"{D} = 0"), sp.S.Zero
    if e == x:
        return Step(T("La dérivée de %(x)s est 1.", x=m(x)), rf"{D} = 1"), sp.S.One

    if e.is_Add:
        parts = [_diff(t, x) for t in e.as_ordered_terms()]
        res = sp.Add(*[d for _, d in parts])
        return Step(T("Règle de la somme : on dérive chaque terme séparément."), rf"{D} = {tex(res)}",
                    [s for s, _ in parts]), res

    if e.is_Mul:
        const, rest = e.as_independent(x, as_Add=False)
        if const != 1:
            s, d = _diff(rest, x)
            res = const * d
            return Step(T(r"Facteur constant : \(\left(c\,u\right)' = c\,u'\) avec \(c = %(c)s\).", c=tex(const)),
                        rf"{D} = {tex(const)} \cdot {pm(d)} = {tex(res)}", [s]), res
        num, den = sp.fraction(e)
        if den.has(x) and den != 1:
            su, du = _diff(num, x)
            sv, dv = _diff(den, x)
            res = (du * den - num * dv) / den**2
            return Step(T(r"Règle du quotient : \(\left(\frac{u}{v}\right)' = \frac{u'v - uv'}{v^2}\) "
                          r"avec \(u = %(u)s\) et \(v = %(v)s\).", u=tex(num), v=tex(den)),
                        rf"{D} = \frac{{{pm(du)} \cdot {pm(den)} - {pm(num)} \cdot {pm(dv)}}}"
                        rf"{{{paren(den)}^{{2}}}}", [su, sv]), res
        factors = e.as_ordered_factors()
        u, v = factors[0], sp.Mul(*factors[1:])
        su, du = _diff(u, x)
        sv, dv = _diff(v, x)
        res = du * v + u * dv
        return Step(T(r"Règle du produit : \((u\,v)' = u'\,v + u\,v'\) avec \(u = %(u)s\) et \(v = %(v)s\).",
                      u=tex(u), v=tex(v)),
                    rf"{D} = {pm(du)} \cdot {pm(v)} + {pm(u)} \cdot {pm(dv)}", [su, sv]), res

    if e.is_Pow:
        base, ex = e.as_base_exp()
        if not ex.has(x):
            sqrt = ex == sp.Rational(1, 2)   # the rule then mentions sqrt(u) = u^(1/2)
            if base == x:
                res = ex * x ** (ex - 1)
                if sqrt:
                    text = T(r"Règle de la puissance : \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) avec \(n = %(n)s\) "
                             r"(on écrit \(\sqrt{u} = u^{1/2}\)).", n=tex(ex))
                else:
                    text = T(r"Règle de la puissance : \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) avec \(n = %(n)s\).",
                             n=tex(ex))
                return Step(text, rf"{D} = {tex(res)}"), res
            s, db = _diff(base, x)
            res = ex * base ** (ex - 1) * db
            if sqrt:
                text = T(r"Dérivée d'une puissance composée : \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) avec "
                         r"\(u = %(u)s\) et \(n = %(n)s\) (on écrit \(\sqrt{u} = u^{1/2}\)).",
                         u=tex(base), n=tex(ex))
            else:
                text = T(r"Dérivée d'une puissance composée : \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) avec "
                         r"\(u = %(u)s\) et \(n = %(n)s\).", u=tex(base), n=tex(ex))
            return Step(text, rf"{D} = {pm(ex)} \cdot {paren(base)}^{{{tex(ex - 1)}}} \cdot {pm(db)}", [s]), res
        if not base.has(x):
            s, du = _diff(ex, x)
            if ex == x:
                res = e * sp.log(base)
                return Step(T(r"\(\frac{d}{dx} a^{x} = a^{x} \ln a\) avec \(a = %(a)s\).", a=tex(base)),
                            rf"{D} = {tex(res)}"), res
            res = e * sp.log(base) * du
            return Step(T(r"\(\left(a^{u}\right)' = a^{u} \ln(a)\, u'\) avec \(a = %(a)s\) et \(u = %(u)s\).",
                          a=tex(base), u=tex(ex)), rf"{D} = {tex(res)}", [s]), res
        rewritten = sp.exp(ex * sp.log(base), evaluate=False)
        s, d = _diff(rewritten, x)
        res = d.subs(rewritten, e)
        return Step(T(r"Base et exposant dépendent de %(x)s : on écrit \(%(f)s = e^{%(w)s}\).",
                      x=m(x), f=tex(e), w=tex(ex * sp.log(base))),
                    rf"{D} = {tex(res)}", [s]), res

    if isinstance(e, sp.Function) and len(e.args) == 1 and e.func in _DERIVATIVES:
        u = e.args[0]
        fprime = _DERIVATIVES[e.func]
        if u == x:
            res = fprime.subs(_t, x)
            return Step(T("Dérivée usuelle."), rf"{D} = {tex(res)}"), res
        s, du = _diff(u, x)
        outer = fprime.subs(_t, u)
        res = outer * du
        return Step(T(r"Dérivée d'une fonction composée : \(\left(f(u)\right)' = f'(u)\,u'\) avec "
                      r"\(f(t) = %(f)s\), \(f'(t) = %(fp)s\) et \(u = %(u)s\).",
                      f=tex(e.func(_t)), fp=tex(fprime), u=tex(u)),
                    rf"{D} = {pm(outer)} \cdot {pm(du)}", [s]), res

    res = sp.diff(e, x)
    return Step(T("Dérivée calculée directement."), rf"{D} = {tex(res)}"), res


def derivative_steps(f, x, n: int = 1, target=None) -> list[Step]:
    steps: list[Step] = []
    cur = f
    for k in range(1, n + 1):
        node, d = _diff(cur, x)
        if n > 1:
            node = Step(T("Dérivée n° %(k)s :", k=k), None, [node])
        steps.append(node)
        simp = sp.simplify(d)
        if k == n and target is not None:
            simp = target
        if sp.srepr(simp) != sp.srepr(d):
            steps.append(Step(T("On simplifie :"), rf"{tex(d)} = {tex(simp)}"))
        cur = simp
    order = "" if n == 1 else f"^{{{n}}}"
    steps.append(Step(T("Résultat :"), rf"\frac{{d{order}}}{{d{tex(x)}{order}}}\left({tex(f)}\right) = {tex(cur)}"))
    return steps


# ================================================================== antiderivatives

def _rule_children(rule):
    for f in dataclasses.fields(rule):
        val = getattr(rule, f.name)
        if isinstance(val, mi.Rule):
            yield val
        elif isinstance(val, (list, tuple)):
            for v in val:
                if isinstance(v, mi.Rule):
                    yield v


def _contains_unknown(rule) -> bool:
    if isinstance(rule, mi.DontKnowRule):
        return True
    if isinstance(rule, mi.AlternativeRule):
        return all(_contains_unknown(a) for a in rule.alternatives)
    return any(_contains_unknown(c) for c in _rule_children(rule))


def _score(rule) -> float:
    if isinstance(rule, mi.AlternativeRule):
        return min(_score(a) for a in rule.alternatives if not _contains_unknown(a))
    s = 1.0
    if isinstance(rule, mi.URule):
        s += sp.count_ops(rule.u_func) + (2 if rule.u_func.has(sp.exp) else 0)
    return s + sum(_score(c) for c in _rule_children(rule))


def _best(alternatives):
    ok = [a for a in alternatives if not _contains_unknown(a)]
    if not ok:
        raise NoSteps()
    return min(ok, key=_score)


def _atomic_text(name: str) -> str | None:
    """Sentence for a manualintegrate rule that needs no sub-step (None if not listed).

    Built at each call, because the language is chosen per query.
    """
    return {
        "SinRule": T("Primitive usuelle du sinus."),
        "CosRule": T("Primitive usuelle du cosinus."),
        "ExpRule": T("Primitive usuelle de l'exponentielle."),
        "ReciprocalRule": T(r"Primitive usuelle : \(\int \frac{1}{u}\,du = \ln|u|\)."),
        "ArctanRule": T(r"Primitive de la forme \(\int \frac{dx}{a + b x^2}\) : on obtient un arc tangente."),
        "ArcsinRule": T(r"Primitive usuelle : \(\int \frac{dx}{\sqrt{1 - x^2}} = \arcsin x\)."),
        "Sec2Rule": T(r"Primitive usuelle : \(\int \frac{dx}{\cos^2 x} = \tan x\)."),
        "Csc2Rule": T(r"Primitive usuelle : \(\int \frac{dx}{\sin^2 x} = -\cot x\)."),
        "SinhRule": T("Primitive usuelle du sinus hyperbolique."),
        "CoshRule": T("Primitive usuelle du cosinus hyperbolique."),
        "SqrtQuadraticRule": T("Primitive d'une racine de trinôme (formule usuelle)."),
        "ErfRule": T("Primitive exprimée avec la fonction d'erreur erf."),
    }.get(name)


def _istep(rule) -> Step:
    """Translate a manualintegrate rule into a Step."""
    if isinstance(rule, mi.AlternativeRule):
        return _istep(_best(rule.alternatives))
    if isinstance(rule, mi.DontKnowRule):
        raise NoSteps()
    name = type(rule).__name__
    v = rule.variable
    vt = tex(v) if v is not None else "x"
    latex = None
    if rule.integrand is not None:
        try:
            latex = rf"\int {pm(rule.integrand)}\,d{vt} = {tex(rule.eval())}"
        except Exception:
            latex = None

    if name == "ConstantRule":
        return Step(T(r"Intégrale d'une constante : \(\int c\,d%(v)s = c\,%(v)s\).", v=vt), latex)
    if name == "ConstantTimesRule":
        return Step(T(r"On sort le facteur constant %(c)s : \(\int c\,f\,d%(v)s = c \int f\,d%(v)s\).",
                      c=m(rule.constant), v=vt), latex, [_istep(rule.substep)])
    if name == "PowerRule":
        if rule.exp == -1:
            return Step(T(r"Primitive usuelle : \(\int \frac{1}{%(v)s}\,d%(v)s = \ln|%(v)s|\).", v=vt), latex)
        return Step(T(r"Règle de la puissance : \(\int %(v)s^{n}\,d%(v)s = \frac{%(v)s^{n+1}}{n+1}\) avec "
                      r"\(n = %(n)s\).", v=vt, n=tex(rule.exp)), latex)
    if name == "AddRule":
        return Step(T("Linéarité de l'intégrale : on intègre chaque terme séparément."), latex,
                    [_istep(s) for s in rule.substeps])
    if name == "URule":
        du = sp.diff(rule.u_func, v)
        sub = [Step(T(r"L'intégrale devient \(\int %(f)s\,du\).", f=pm(rule.substep.integrand)))]
        sub.append(_istep(rule.substep))
        st = Step(T(r"Changement de variable : on pose \(u = %(u)s\), d'où \(du = %(du)s\,d%(v)s\).",
                    u=tex(rule.u_func), du=tex(du), v=vt), latex, sub)
        st.conclusion = T(r"On revient à la variable %(v)s en remplaçant \(u\) par %(u)s :",
                          v=m(v), u=m(rule.u_func))
        return st
    if name == "PartsRule":
        du = sp.diff(rule.u, v)
        vv = rule.v_step.eval()
        sub = [Step(rf"\(du = {tex(du)}\,d{vt}\)."),
               Step(T(r"Calcul de \(v = \int %(dv)s\,d%(v)s\) :", dv=tex(rule.dv), v=vt), rf"v = {tex(vv)}",
                    [_istep(rule.v_step)])]
        if rule.second_step is not None:
            sub.append(Step(T(r"Il reste à calculer \(\int v\,du = \int %(f)s\,d%(v)s\) :",
                              f=tex(sp.simplify(vv * du)), v=vt),
                            None, [_istep(rule.second_step)]))
        return Step(T(r"Intégration par parties : \(\int u\,dv = u\,v - \int v\,du\) avec \(u = %(u)s\) "
                      r"et \(dv = %(dv)s\,d%(v)s\).", u=tex(rule.u), dv=tex(rule.dv), v=vt), latex, sub)
    if name == "CyclicPartsRule":
        sub = [Step(T(r"Intégration par parties avec \(u = %(u)s\) et \(dv = %(dv)s\,d%(v)s\).",
                      u=tex(p.u), dv=tex(p.dv), v=vt))
               for p in rule.parts_rules]
        c = rule.coefficient
        sub.append(Step(T(r"On retrouve l'intégrale de départ \(I\) : \(I = \ldots + (%(c)s)\,I\). "
                          r"On regroupe les \(I\) et on divise par \(%(d)s\).", c=tex(c), d=tex(1 - c))))
        return Step(T("Intégration par parties répétée (méthode cyclique)."), latex, sub)
    if name == "RewriteRule":
        if rule.rewritten.is_Add and sp.denom(rule.integrand) != 1:
            text = T(r"On décompose en éléments simples : \(%(f)s = %(g)s\).",
                     f=tex(rule.integrand), g=tex(rule.rewritten))
        else:
            text = T(r"On réécrit l'intégrande : \(%(f)s = %(g)s\).", f=tex(rule.integrand), g=tex(rule.rewritten))
        return Step(text, latex, [_istep(rule.substep)])
    if name == "CompleteSquareRule":
        return Step(T("On met le trinôme sous forme canonique."), latex, [_istep(rule.substep)])
    if name == "TrigSubstitutionRule":
        return Step(T(r"Substitution trigonométrique : \(%(v)s = %(f)s\).", v=vt, f=tex(rule.func)), latex,
                    [_istep(rule.substep)])
    text = _atomic_text(name)
    if text is not None:
        return Step(text, latex)
    children = list(_rule_children(rule))
    return Step(T("Primitive usuelle."), latex, [_istep(c) for c in children] if children else [])


def integral_steps(f, x, a=None, b=None, target=None) -> list[Step]:
    rule = mi.integral_steps(f, x)
    if _contains_unknown(rule):
        raise NoSteps()
    root = _istep(rule)
    F = rule.eval()
    if F.has(sp.Integral):
        raise NoSteps()
    steps = [root]
    simp = sp.simplify(F)
    if a is None and target is not None and sp.simplify(sp.diff(target - simp, x)) == 0:
        simp = target
    if sp.count_ops(simp) < sp.count_ops(F) or simp is target:
        if sp.srepr(simp) != sp.srepr(F):
            steps.append(Step(T("On simplifie :"), rf"{tex(F)} = {tex(simp)}"))
            F = simp
    if a is None:
        steps.append(Step(T("On ajoute une constante d'intégration :"),
                          rf"\int {pm(f)}\,d{tex(x)} = {tex(F)} + C"))
        return steps
    fa = sp.limit(F, x, a, "+") if not a.is_finite else sp.simplify(F.subs(x, a))
    fb = sp.limit(F, x, b, "-") if not b.is_finite else sp.simplify(F.subs(x, b))
    value = sp.simplify(fb - fa)
    if a.is_finite and b.is_finite:
        text = T(r"Théorème fondamental de l'analyse : \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\).", x=tex(x))
    else:
        text = T(r"Théorème fondamental de l'analyse : \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\) "
                 r"(aux bornes infinies, on prend les limites).", x=tex(x))
    steps.append(Step(
        text,
        rf"\left[{tex(F)}\right]_{{{tex(a)}}}^{{{tex(b)}}} = {paren(fb)} - {paren(fa)} = {tex(value)}"))
    return steps


# ================================================================== limits

def _finite(v) -> bool:
    return v is not None and v.is_number and v.is_finite is not False and not v.has(sp.nan, sp.zoo, sp.oo, -sp.oo)


def _limit_rec(f, x, a, direction, depth) -> list[Step]:
    if depth > 4:
        raise NoSteps()
    L = rf"\lim_{{{tex(x)} \to {tex(a)}{'^' + direction if direction else ''}}}"
    if f.is_Pow and f.exp.has(x) and f.base.has(x) and depth == 0:
        d = direction or "+"
        lu, lv = sp.limit(f.base, x, a, d), sp.limit(f.exp, x, a, d)
        if (lu == 1 and lv.is_infinite) or (lu == 0 and lv == 0) or (lu.is_infinite and lv == 0):
            return _variable_power(f, x, a, direction, L)
    if a.is_finite:
        try:
            val = sp.simplify(f.subs(x, a))
        except Exception:
            val = None
        if _finite(val):
            return [Step(T(r"La fonction est continue en \(%(x)s = %(a)s\) : on remplace directement.",
                           x=tex(x), a=tex(a)),
                         rf"{L} {pm(f)} = {tex(val)}")]
    if f.is_Pow and f.exp.has(x) and f.base.has(x) and depth == 0:
        return _variable_power(f, x, a, direction, L)
    num, den = sp.fraction(sp.together(f))
    if den == 1 or not den.has(x):
        if a.is_infinite and f.is_polynomial(x):
            lead = sp.Poly(f, x).LT()
            lead = lead[1] * x ** lead[0][0]
            res = sp.limit(lead, x, a)
            return [Step(T("Pour un polynôme, la limite à l'infini est celle du terme de plus haut degré %(t)s.",
                           t=m(lead)),
                         rf"{L} {pm(f)} = {L} {pm(lead)} = {tex(res)}")]
        raise NoSteps()
    n0, d0 = sp.limit(num, x, a, direction or "+"), sp.limit(den, x, a, direction or "+")
    zero_zero = n0 == 0 and d0 == 0
    inf_inf = n0.is_infinite and d0.is_infinite
    steps: list[Step] = []
    if a.is_infinite and num.is_polynomial(x) and den.is_polynomial(x):
        pn, pd = sp.Poly(num, x), sp.Poly(den, x)
        ln_, ld = pn.LC() * x ** pn.degree(), pd.LC() * x ** pd.degree()
        ratio = sp.simplify(ln_ / ld)
        res = sp.limit(ratio, x, a)
        steps.append(Step(T("Fraction rationnelle en l'infini : on ne garde que les termes de plus haut degré "
                            "%(n)s et %(d)s.", n=m(ln_), d=m(ld)),
                          rf"{L} {pm(f)} = {L} \frac{{{tex(ln_)}}}{{{tex(ld)}}} = {L} {pm(ratio)} = {tex(res)}"))
        return steps
    if zero_zero and a.is_finite and num.is_polynomial(x) and den.is_polynomial(x):
        fn, fd = sp.factor(num), sp.factor(den)
        g = sp.cancel(num / den)
        steps.append(Step(T(r"Forme indéterminée \(\frac{0}{0}\) : on factorise le numérateur et le dénominateur."),
                          rf"\frac{{{tex(num)}}}{{{tex(den)}}} = \frac{{{tex(fn)}}}{{{tex(fd)}}} = {tex(g)}"))
        steps.append(Step(T("Après simplification par le facteur commun (qui s'annule en %(a)s) :", a=m(a)), None,
                          _limit_rec(g, x, a, direction, depth + 1)))
        return steps
    if zero_zero or inf_inf:
        dn, dd = sp.diff(num, x), sp.diff(den, x)
        g = sp.simplify(dn / dd)
        form = r"\frac{0}{0}" if zero_zero else r"\frac{\infty}{\infty}"
        steps.append(Step(T(r"Forme indéterminée \(%(form)s\) : règle de L'Hôpital, "
                            r"\(\lim \frac{u}{v} = \lim \frac{u'}{v'}\) avec \(u' = %(du)s\) et \(v' = %(dv)s\).",
                            form=form, du=tex(dn), dv=tex(dd)),
                          rf"{L} {pm(f)} = {L} \frac{{{tex(dn)}}}{{{tex(dd)}}}"))
        steps.append(Step(T("On calcule la nouvelle limite :"), None, _limit_rec(g, x, a, direction, depth + 1)))
        return steps
    if d0 == 0 and _finite(n0) and n0 != 0:
        res = sp.limit(f, x, a, direction or "+")
        steps.append(Step(T(r"Le numérateur tend vers %(n)s et le dénominateur vers \(0\) : "
                            r"la fonction tend vers l'infini ; le signe du dénominateur donne %(res)s.",
                            n=m(n0), res=m(res)),
                          rf"{L} {pm(f)} = {tex(res)}"))
        return steps
    raise NoSteps()


def _variable_power(f, x, a, direction, L) -> list[Step]:
    """u^v with x in both: u^v = e^(v ln u), forms 1^∞, 0^0, ∞^0 through L'Hôpital on ln(u) / (1/v)."""
    u, v = f.base, f.exp
    d = direction or "+"
    lu, lv = sp.limit(u, x, a, d), sp.limit(v, x, a, d)
    g = v * sp.log(u)
    Lg = sp.limit(g, x, a, d)
    if not (_finite(Lg) or Lg in (sp.oo, -sp.oo)):
        raise NoSteps()
    steps = [Step(T("L'exposant dépend de %(x)s : on écrit %(f)s.", x=m(x),
                    f=m(sp.Eq(f, sp.exp(sp.UnevaluatedExpr(g)), evaluate=False))))]
    if lu == 1 and lv.is_infinite:
        form = r"1^\infty"
    elif lu == 0 and lv == 0:
        form = r"0^0"
    elif lu.is_infinite and lv == 0:
        form = r"\infty^0"
    else:
        form = None
    if form:
        num, den = sp.log(u), 1 / v
        dn, dd = sp.diff(num, x), sp.diff(den, x)
        ratio = sp.simplify(dn / dd)
        Lr = sp.limit(ratio, x, a, d)
        if sp.simplify(Lr - Lg) != 0:
            raise NoSteps()
        steps.append(Step(T(r"Forme indéterminée \(%(form)s\) : on étudie l'exposant %(g)s, mis sous la forme d'un quotient :",
                            form=form, g=m(g)),
                          rf"{L} {pm(g)}" + ("" if tex(g) == rf"\frac{{{tex(num)}}}{{{tex(den)}}}" else
                                             rf" = {L} \frac{{{tex(num)}}}{{{tex(den)}}}")))
        steps.append(Step(T(r"Règle de L'Hôpital, \(\lim \frac{u}{v} = \lim \frac{u'}{v'}\) :"),
                          rf"{L} \frac{{{tex(dn)}}}{{{tex(dd)}}} = {L} {pm(ratio)} = {tex(Lr)}"))
    else:
        steps.append(Step(T("Limite de l'exposant :"), rf"{L} {pm(g)} = {tex(Lg)}"))
    res = sp.exp(Lg) if _finite(Lg) else (sp.oo if Lg == sp.oo else sp.S.Zero)
    shown = rf"{L} {pm(f)} = e^{{{tex(Lg)}}}" if _finite(Lg) else rf"{L} {pm(f)}"
    if not isinstance(res, sp.exp) or not _finite(Lg):
        shown += f" = {tex(res)}"
    steps.append(Step(T("Par continuité de l'exponentielle :"), shown))
    return steps


def limit_steps(f, x, a, direction=None, result=None) -> list[Step]:
    a = sp.sympify(a)
    steps = _limit_rec(f, x, a, direction, 0)
    if result is not None:
        L = rf"\lim_{{{tex(x)} \to {tex(a)}{'^' + direction if direction else ''}}}"
        steps.append(Step(T("Conclusion :"), rf"{L} {pm(f)} = {tex(result)}"))
    return steps


# ================================================================== Taylor series

def series_steps(f, x, x0, order: int) -> list[Step]:
    rows, coeffs = [], []
    d = f
    for k in range(order + 1):
        val = sp.simplify(d.subs(x, x0))
        if not _finite(val):
            raise NoSteps()
        label = "f" + "'" * k if k <= 3 else f"f^{{({k})}}"
        rows.append(rf"{label}({tex(x)}) = {tex(sp.simplify(d))} & \quad {label}({tex(x0)}) = {tex(val)}")
        coeffs.append(val)
        d = sp.diff(d, x)
    table = r"\begin{aligned}" + r" \\ ".join(rows) + r"\end{aligned}"
    h = x - x0 if x0 != 0 else x
    terms = [sp.simplify(c / sp.factorial(k)) * h**k for k, c in enumerate(coeffs)]
    ascending = ""
    for t in terms:
        if t == 0:
            continue
        if not ascending:
            ascending = tex(t)
        elif t.could_extract_minus_sign():
            ascending += " - " + tex(-t)
        else:
            ascending += " + " + tex(t)
    ascending = ascending or "0"
    substituted = " + ".join(r"\frac{" + tex(c) + "}{" + str(k) + "!}" + paren(h) + "^{" + str(k) + "}"
                             for k, c in enumerate(coeffs))
    formula = (rf"f({tex(x)}) = \sum_{{k=0}}^{{{order}}} \frac{{f^{{(k)}}({tex(x0)})}}{{k!}}\,{paren(h)}^{{k}}"
               rf" + o\left({paren(h)}^{{{order}}}\right)")
    return [
        Step(T(r"Formule de Taylor à l'ordre %(n)s en \(%(x)s = %(a)s\) :", n=order, x=tex(x), a=tex(x0)), formula),
        Step(T("On calcule les dérivées successives et leur valeur en %(a)s :", a=m(x0)), table),
        Step(T("On remplace dans la formule :"), rf"f({tex(x)}) = {substituted} + \ldots"),
        Step(T("Après simplification :"), rf"f({tex(x)}) = {ascending} + o\left({paren(h)}^{{{order}}}\right)"),
    ]
