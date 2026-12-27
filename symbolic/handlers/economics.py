"""Economics: price elasticity of demand (point and arc), market equilibrium and surpluses, marginal and average costs,
profit maximisation, Cobb-Douglas optimisation under a budget (Lagrange), the Gini coefficient and the Lorenz curve,
Laspeyres, Paasche and Fisher price indices, the Fisher equation (real interest rate), the Herfindahl-Hirschman index,
the Keynesian multiplier, real GDP and the GDP deflator; explanations of break-even and of supply and demand."""

from __future__ import annotations

import re

import sympy as sp

from .. import plotting
from ..i18n import T, pick
from ..parsing import ParseError, parse_math
from .common import _sci, colon, item, note, tex, txt

_N = r"(-?\d+(?:\.\d+)?)"
# an expression typed in a sentence: digits, operators and one-letter variables (« 2P », « 100q », « K^0.5 L^0.5 »)
_EXPR_CH = r"(?:[-+*/^().\d\s]|(?<![A-Za-zÀ-ÿ])[A-Za-z](?:_?[ds])?(?![A-Za-zÀ-ÿ]))"
_LEFT = re.compile(_EXPR_CH + r"+$")
_RIGHT = re.compile(_EXPR_CH + r"+")
_FUNC = re.compile(r"^([A-Za-z]{1,2})\s*\(\s*([A-Za-z])\s*\)$")


def _rat(s):
    return sp.Rational(s)


def _num(v, digits=6):
    """(LaTeX, text) of a number: exact short decimals as they are, others rounded, with ≈ when rounded."""
    v = sp.Float(v, 17) if isinstance(v, float) else sp.sympify(v)
    if not v.is_Rational:
        v = sp.Float(sp.N(v, 17), 17)
    lt, tt, exact = _sci(v, digits)
    return lt, tt, exact


def _val(v, digits=6):
    """« = 52 » or « ≈ 0.578947 » (LaTeX, text) to put after a formula."""
    lt, tt, exact = _num(v, digits)
    return (("= " if exact else r"\approx ") + lt, ("= " if exact else "≈ ") + tt)


def _exact(v, digits=6):
    """« = -2/3 ≈ -0.666667 »: the exact value (a fraction, a root) with its decimal value."""
    v = sp.nsimplify(v) if isinstance(v, float) else sp.sympify(v)
    lt, tt, exact = _num(v, digits)
    if exact:
        return f"= {lt}", f"= {tt}"
    if v.is_number and (v.is_Rational or len(tex(v)) <= 22) and not v.is_Float:
        return rf"= {tex(v)} \approx {lt}", f"= {txt(v)} ≈ {tt}"
    return rf"\approx {lt}", f"≈ {tt}"


def _relations(q):
    """Every « left = right » of the query whose two sides read as expressions: [(left text, right text, start)]."""
    out = []
    for m in re.finditer(r"(?<![<>!=])=(?!=)", q):
        lm = _LEFT.search(q[:m.start()])
        rm = _RIGHT.match(q, m.end())
        if not lm or not rm:
            continue
        left, right = lm.group(0).strip(), rm.group(0).strip().rstrip(".")
        if left and right and re.search(r"[\dA-Za-z]", left) and re.search(r"[\dA-Za-z]", right):
            out.append((left, right, lm.start()))
    return out


def _parse(s):
    try:
        e = parse_math(s)
    except Exception:
        return None
    if not isinstance(e, sp.Expr):
        return None
    return sp.nsimplify(e, rational=True) if e.has(sp.Float) else e


def _functions(q):
    """The functions of the query: [(name, argument or None, expression, start)]; « P = 20 » has a constant expression."""
    out = []
    for left, right, start in _relations(q):
        e = _parse(right)
        if e is None:
            continue
        mf = _FUNC.match(left)
        if mf:
            out.append((mf.group(1), mf.group(2), e, start))
        elif re.fullmatch(r"[A-Za-z](?:_?[ds])?", left):
            out.append((left.replace("_", ""), None, e, start))
    return out


def _txtlabel(s):
    return rf"\text{{{s}}}"


# ================================================================== explanations

def _explanations(q, low, res):
    if re.search(r"loi\s+de\s+l'offre\s+et\s+de\s+la\s+demande|law\s+of\s+supply\s+and\s+demand|^(?:l'\s*)?offre\s+et\s+(?:la\s+)?demande$|"
                 r"^supply\s+and\s+demand$", low) and "=" not in q:
        res.interpretation(_txtlabel(T("loi de l'offre et de la demande")), T("loi de l'offre et de la demande"))
        res.add(T("Énoncé"), note(T("Sur un marché concurrentiel, le prix s'ajuste jusqu'à ce que la quantité demandée égale la "
                                    "quantité offerte : c'est le prix d'équilibre.")), primary=True)
        res.add(T("Les deux courbes"), [
            note(T("Demande : la quantité demandée diminue quand le prix augmente (courbe décroissante).")),
            note(T("Offre : la quantité offerte augmente avec le prix (courbe croissante).")),
            item(latex=r"Q_d(P^*) = Q_s(P^*)", text="Qd(P*) = Qs(P*)", caption=T("équilibre"))])
        res.add(T("Hors équilibre"), [
            note(T("Prix au-dessus de P* : excédent d'offre, les invendus font baisser le prix.")),
            note(T("Prix au-dessous de P* : excédent de demande (pénurie), le prix monte."))])
        res.add(T("Déplacements des courbes"), [
            note(T("Hausse de la demande (revenu, goûts, prix d'un substitut) : le prix et la quantité d'équilibre augmentent.")),
            note(T("Hausse de l'offre (progrès technique, baisse des coûts) : le prix baisse et la quantité augmente."))])
        Qs = sp.Symbol("Q")
        res.pod(T("Exemple : Q = 100 − 2P et Q = 3P − 20"), lambda: plotting.line_plot(
            Qs, [(_txtlabel(T("demande")), 50 - Qs / 2), (_txtlabel(T("offre")), (Qs + 20) / 3)], xrange=(0, 100), yrange=(0, 55),
            points=[(52, 24, "E")]), budget=3)
        res.add(T("Pour calculer"), note(T("Exemple : « équilibre du marché demande Q = 100 - 2P, offre Q = 3P - 20 ».")))
        return True
    if re.search(r"point\s+mort|seuil\s+de\s+rentabilit[eé]|break[- ]even", low) and not re.search(r"\d", low):
        res.interpretation(_txtlabel(T("seuil de rentabilité et point mort")), T("seuil de rentabilité et point mort"))
        res.add(T("Seuil de rentabilité"), [
            note(T("Chiffre d'affaires pour lequel le résultat est nul : la marge sur coûts variables couvre exactement les charges fixes.")),
            item(latex=r"SR = \frac{CF}{\tau_{MCV}},\quad \tau_{MCV} = \frac{CA - CV}{CA}" if pick("fr", "en") == "fr"
                 else r"BEP = \frac{FC}{CM\ ratio},\quad CM\ ratio = \frac{S - VC}{S}",
                 text=pick("SR = CF / taux de MCV, taux de MCV = (CA − CV) / CA", "BEP = FC / CM ratio, CM ratio = (S − VC) / S")),
            item(latex=r"q^* = \frac{CF}{p - c_v}" if pick("fr", "en") == "fr" else r"q^* = \frac{FC}{p - v}",
                 text=pick("q* = CF / (p − cv)", "q* = FC / (p − v)"), caption=T("en quantité"))], primary=True)
        res.add(T("Point mort"), [
            note(T("Date à laquelle le seuil de rentabilité est atteint, l'activité étant supposée régulière sur l'année.")),
            item(latex=r"\text{" + T("point mort") + r"} = \frac{SR}{CA} \times 360\ \text{" + T("jours") + "}" if pick("fr", "en") == "fr"
                 else r"\text{break-even date} = \frac{BEP}{S} \times 360\ \text{days}",
                 text=pick("point mort = SR / CA × 360 jours", "break-even date = BEP / S × 360 days"))])
        res.add(T("Marge de sécurité"), [
            item(latex=r"MS = CA - SR,\quad IS = \frac{CA - SR}{CA}" if pick("fr", "en") == "fr" else r"MS = S - BEP,\quad MS\ ratio = \frac{S - BEP}{S}",
                 text=pick("MS = CA − SR, indice de sécurité = (CA − SR) / CA", "MS = S − BEP, margin of safety ratio = (S − BEP) / S"))])
        res.add(T("Exemple"), [note(T("Charges fixes 5000 €, prix 50 €, coût variable 30 € : marge unitaire 20 €, seuil 250 unités, soit 12 500 € de chiffre d'affaires.")),
                               note(T("À calculer : « seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 € »."))])
        res.add(T("Notations"), note(T("CF : charges fixes ; CV : charges variables ; CA : chiffre d'affaires ; MCV : marge sur coûts variables.")
                                     if pick("fr", "en") == "fr" else "FC: fixed costs; VC: variable costs; S: sales; CM: contribution margin."))
        return True
    return False


# ================================================================== elasticity

def _elasticity(q, low, res):
    if not re.search(r"[eé]lasticit[eé]|elasticity", low) or re.search(r"module|modulus|young|ressort|spring|choc|collision", low):
        return False
    mp = re.search(rf"(?:prix|price)\s*(?:passe\s+)?(?:de\s+|from\s+)?{_N}\s*[€$£]?\s*(?:à|to|->|→)\s*{_N}", low)
    mq = re.search(rf"(?:quantit[eé]s?(?:\s+demand[eé]es?)?|quantity(?:\s+demanded)?)\s*(?:passe\s+)?(?:de\s+|from\s+)?{_N}\s*"
                   rf"(?:unit[eé]s?|units?)?\s*(?:à|to|->|→)\s*{_N}", low)
    if mp and mq:
        P1, P2, Q1, Q2 = (_rat(mp.group(1)), _rat(mp.group(2)), _rat(mq.group(1)), _rat(mq.group(2)))
        if P1 == P2 or P1 + P2 == 0 or Q1 + Q2 == 0:
            raise ParseError(T("Les deux prix doivent être différents."))
        E = ((Q2 - Q1) / ((Q1 + Q2) / 2)) / ((P2 - P1) / ((P1 + P2) / 2))
        res.interpretation(rf"\text{{{T('élasticité-arc')}}}\colon\; P\colon {tex(P1)} \to {tex(P2)},\ Q\colon {tex(Q1)} \to {tex(Q2)}",
                           f"{T('élasticité-arc')}{colon()}P{colon()}{P1} → {P2}, Q{colon()}{Q1} → {Q2}")
        res.add(T("Formule"), item(latex=r"E = \frac{\Delta Q / \bar Q}{\Delta P / \bar P},\quad \bar Q = \frac{Q_1 + Q_2}{2},\ \bar P = \frac{P_1 + P_2}{2}",
                                   text="E = (ΔQ / Q̄) / (ΔP / P̄), Q̄ = (Q1 + Q2)/2, P̄ = (P1 + P2)/2", caption=T("formule du point milieu")))
        vl, vt = _exact(E)
        res.add(T("Élasticité-arc"), item(
            latex=rf"E = \frac{{{tex(Q2 - Q1)} / {tex((Q1 + Q2) / 2)}}}{{{tex(P2 - P1)} / {tex((P1 + P2) / 2)}}} {vl}",
            text=f"E = ({Q2 - Q1} / {(Q1 + Q2) / 2}) / ({P2 - P1} / {(P1 + P2) / 2}) {vt}"), primary=True)
        dq, dp = (Q2 - Q1) / Q1 * 100, (P2 - P1) / P1 * 100
        simple = dq / dp
        res.add(T("Variations en pourcentage"), [
            item(latex=rf"\frac{{\Delta P}}{{P_1}} {_val(dp)[0]}\,\%", text=f"ΔP/P1 {_val(dp)[1]} %"),
            item(latex=rf"\frac{{\Delta Q}}{{Q_1}} {_val(dq)[0]}\,\%", text=f"ΔQ/Q1 {_val(dq)[1]} %"),
            item(latex=rf"E = \frac{{{_num(dq)[0]}\,\%}}{{{_num(dp)[0]}\,\%}} {_val(simple)[0]}", text=f"E = {_num(dq)[1]} % / {_num(dp)[1]} % {_val(simple)[1]}",
                 caption=T("élasticité simple, à partir du point de départ"))])
        _elasticity_meaning(res, E)
        return True
    funcs = [f for f in _functions(q) if f[2].free_symbols]
    points = [f for f in _functions(q) if not f[2].free_symbols]
    if funcs:
        name, arg, f, _ = funcs[0]
        syms = sorted(f.free_symbols, key=str)
        if len(syms) != 1:
            raise ParseError(T("La fonction de demande doit dépendre d'une seule variable."))
        x = syms[0]
        x0 = next((v for n, a, v, _ in points if n.lower() == str(x).lower()), None)
        if x0 is None:
            mm = re.search(rf"(?:prix|price|en|at)\s*(?:de\s+|of\s+|=\s*)?{_N}", low)
            x0 = _rat(mm.group(1)) if mm else None
        if x0 is None:
            raise ParseError(T("Précisez le prix, par ex. « en P = 20 »."))
        inverse = name.lower().startswith("p") and str(x).lower().startswith("q")     # P = g(Q): x0 is a price
        if inverse:
            Qx = [r for r in sp.solve(sp.Eq(f, x0), x) if r.is_real and r > 0]
            if not Qx:
                raise ParseError(T("Aucune quantité positive pour ce prix."))
            Q0, P0 = Qx[0], x0
            slope = 1 / sp.diff(f, x).subs(x, Q0)
            Pn, Qn = name, str(x)
        else:
            P0, Q0 = x0, f.subs(x, x0)
            slope = sp.diff(f, x).subs(x, x0)
            Pn, Qn = str(x), name
        if Q0 <= 0:
            raise ParseError(T("La quantité demandée doit être positive à ce prix."))
        E = sp.nsimplify(slope * P0 / Q0)
        res.interpretation(rf"\text{{{T('élasticité-prix de la demande')}}}\colon\; {name} = {tex(f)},\ {Pn} = {tex(P0)}",
                           f"{T('élasticité-prix de la demande')}{colon()}{name} = {txt(f)}, {Pn} = {P0}")
        res.add(T("Formule"), item(latex=rf"E = \frac{{d{Qn}}}{{d{Pn}}} \cdot \frac{{{Pn}}}{{{Qn}}}", text=f"E = (d{Qn}/d{Pn}) · ({Pn}/{Qn})"))
        vl, vt = _exact(E)
        res.add(T("Élasticité-prix"), [item(latex=rf"E = {tex(slope)} \times \frac{{{tex(P0)}}}{{{tex(Q0)}}} {vl}",
                                            text=f"E = {txt(slope)} × {txt(P0)}/{txt(Q0)} {vt}")], primary=True)
        res.add(T("Point considéré"), [item(latex=f"{Pn} = {tex(P0)},\\ {Qn} = {tex(Q0)}", text=f"{Pn} = {P0}, {Qn} = {txt(Q0)}"),
                                       item(latex=rf"\frac{{d{Qn}}}{{d{Pn}}} = {tex(slope)}", text=f"d{Qn}/d{Pn} = {txt(slope)}")])
        _elasticity_meaning(res, E)
        if not inverse and sp.degree(f, x) == 1:
            Pu = sp.solve(sp.Eq(sp.diff(f, x) * x / f, -1), x)
            Pu = [p for p in Pu if p.is_real and p > 0]
            if Pu:
                res.add(T("Recette maximale"), item(latex=rf"E = -1 \iff {Pn} = {tex(Pu[0])}", text=f"E = −1 ⟺ {Pn} = {txt(Pu[0])}",
                                                    caption=T("la recette totale P·Q est maximale où la demande a une élasticité unitaire")))
        return True
    if not re.search(r"\d", low):
        res.interpretation(_txtlabel(T("élasticité-prix de la demande")), T("élasticité-prix de la demande"))
        res.add(T("Définition"), [item(latex=r"E = \frac{\Delta Q / Q}{\Delta P / P} \;\to\; \frac{dQ}{dP}\cdot\frac{P}{Q}",
                                       text="E = (ΔQ/Q) / (ΔP/P) → (dQ/dP)·(P/Q)", caption=T("variation relative de la quantité pour 1 % de variation du prix"))],
                primary=True)
        res.add(T("Élasticité-arc"), item(latex=r"E = \frac{(Q_2 - Q_1) / \bar Q}{(P_2 - P_1) / \bar P}", text="E = ((Q2 − Q1)/Q̄) / ((P2 − P1)/P̄)",
                                          caption=T("formule du point milieu")))
        res.add(T("Sens économique"), [note(T("|E| > 1 : demande élastique ; |E| < 1 : demande inélastique ; |E| = 1 : élasticité unitaire."))])
        res.add(T("Exemples"), [note(T("« élasticité-prix de la demande Q = 100 - 2P en P = 20 »")),
                                note(T("« élasticité si le prix passe de 10 à 12 et la quantité de 100 à 90 »"))])
        return True
    if re.search(r"prix|price|demande|demand", low):
        raise ParseError(T("Donnez la fonction de demande et le prix (« Q = 100 - 2P en P = 20 ») ou deux prix et deux quantités."))
    return False


def _elasticity_meaning(res, E):
    a = abs(E)
    if a == 0:
        kind = T("E = 0 : demande parfaitement inélastique.")
    elif a < 1:
        kind = T("|E| < 1 : demande inélastique, peu sensible au prix.")
    elif a == 1:
        kind = T("|E| = 1 : élasticité unitaire.")
    else:
        kind = T("|E| > 1 : demande élastique, très sensible au prix.")
    lines = [note(kind)]
    if E < 0:
        lines.append(note(T("Une hausse du prix de 1 %% fait varier la quantité demandée d'environ %(e)s %%.", e=_num(E, 4)[1])))
        lines.append(note(T("La recette totale augmente quand le prix monte.") if a < 1 else
                          T("La recette totale baisse quand le prix monte.") if a > 1 else T("La recette totale ne change pas.")))
    elif E > 0:
        lines.append(note(T("Élasticité positive : la quantité augmente avec le prix (bien de Veblen ou de Giffen, ou courbe d'offre).")))
    res.add(T("Sens économique"), lines)


# ================================================================== market equilibrium and surpluses

def _market(q, low):
    """Demand and supply as P(Q) expressions in the symbols Q and P: (demand, supply), each None when absent; the
    functions in the query are Q = f(P) or P = g(Q), told apart by keyword or by slope."""
    Ps, Qs = sp.Symbol("P"), sp.Symbol("Q")
    found = {"d": None, "s": None}
    for name, arg, e, start in _functions(q):
        if not e.free_symbols:
            continue
        e = e.subs({s: (Ps if str(s).lower() == "p" else Qs if str(s).lower() == "q" else s) for s in e.free_symbols})
        n = name.lower()
        if n.startswith("q") and e.free_symbols <= {Ps}:
            sol = sp.solve(sp.Eq(Qs, e), Ps)
        elif n.startswith("p") and e.free_symbols <= {Qs}:
            sol = [e]
        else:
            continue
        if len(sol) != 1:
            continue
        inv = sp.simplify(sol[0])
        before = low[max(0, start - 30):start]
        kws = [(m.start(), "d" if m.group(0)[0] == "d" else "s") for m in re.finditer(r"demande|demand|offre|supply", before)]
        role = kws[-1][1] if kws else ("d" if name[1:].lower() == "d" else "s" if name[1:].lower() == "s" else None)
        if role is None:
            role = "d" if sp.diff(inv, Qs).subs(Qs, 1) < 0 else "s"
        if found[role] is None:
            found[role] = inv
    return found["d"], found["s"]


def _price_value(q, low):
    for name, arg, e, start in _functions(q):
        if not e.free_symbols and name.lower().startswith("p"):
            return e
    m = re.search(rf"(?:prix(?:\s+de\s+march[eé])?|price|market\s+price)\s*(?:de\s+|of\s+|=\s*|:\s*)?{_N}", low)
    return _rat(m.group(1)) if m else None


def _equilibrium(q, low, res):
    if not re.search(r"[eé]quilibre|equilibrium", low) or not re.search(r"demande|demand|offre|supply|march[eé]|market", low):
        return False
    d, s = _market(q, low)
    if d is None or s is None:
        if "=" in q:
            raise ParseError(T("Donnez la demande et l'offre, par ex. « demande Q = 100 - 2P, offre Q = 3P - 20 »."))
        return False
    Ps, Qs = sp.Symbol("P"), sp.Symbol("Q")
    sols = [r for r in sp.solve(sp.Eq(d, s), Qs) if r.is_real and r > 0]
    if not sols:
        raise ParseError(T("Les courbes d'offre et de demande ne se coupent pas pour une quantité positive."))
    Q0 = sols[0]
    P0 = sp.nsimplify(d.subs(Qs, Q0))
    dQ, sQ = [sp.solve(sp.Eq(Ps, f), Qs) for f in (d, s)]
    shown = [(T("demande"), dQ, d), (T("offre"), sQ, s)]
    res.interpretation(r",\; ".join(rf"\text{{{w}}}\ " + (rf"Q = {tex(qf[0])}" if len(qf) == 1 else rf"P = {tex(f)}") for w, qf, f in shown),
                       ", ".join(f"{w} " + (f"Q = {txt(qf[0])}" if len(qf) == 1 else f"P = {txt(f)}") for w, qf, f in shown))
    res.add(T("Équilibre du marché"), [item(latex=rf"P^* = {tex(P0)}", text=f"P* = {txt(P0)}", caption=T("prix d'équilibre")),
                                       item(latex=rf"Q^* = {tex(Q0)}", text=f"Q* = {txt(Q0)}", caption=T("quantité échangée"))], primary=True)
    if len(dQ) == 1 and len(sQ) == 1:
        res.add(T("Résolution"), [item(latex=rf"Q_d = Q_s \iff {tex(dQ[0])} = {tex(sQ[0])} \iff P = {tex(P0)}",
                                       text=f"Qd = Qs ⟺ {txt(dQ[0])} = {txt(sQ[0])} ⟺ P = {txt(P0)}"),
                                  item(latex=rf"Q^* = {tex(dQ[0])}\big|_{{P = {tex(P0)}}} = {tex(Q0)}", text=f"Q* = {txt(Q0)}")])
    _surplus_pods(res, d, s, P0, Q0)
    res.pod(T("Tracé"), lambda: _market_plot(d, s, P0, Q0), budget=3)
    return True


def _market_plot(d, s, P0, Q0):
    Qs = sp.Symbol("Q")
    series = [(_txtlabel(T("demande")), d)]
    if s is not None:
        series.append((_txtlabel(T("offre")), s))
    else:
        series.append((rf"P = {tex(P0)}", sp.Integer(0) * Qs + P0))
    top = [r for r in sp.solve(d, Qs) if r.is_real and r > 0]
    hi = float(top[0]) if top and float(top[0]) < 4 * float(Q0) else 2 * float(Q0)
    out = plotting.line_plot(Qs, series, xrange=(0, hi * 1.05), points=[(float(Q0), float(P0), "E")])
    if out:
        out["yrange"][0] = min(out["yrange"][0], 0)
    return out


def _surplus_pods(res, d, s, P0, Q0, primary=None):
    Qs = sp.Symbol("Q")
    lines = []
    cs = ps = None
    if d is not None:
        cs = sp.nsimplify(sp.integrate(d - P0, (Qs, 0, Q0)))
        vl, vt = _exact(cs)
        lines.append(item(latex=rf"SC = \int_0^{{{tex(Q0)}}} \left({tex(d)} - {tex(P0)}\right) dQ {vl}" if pick("fr", "en") == "fr"
                          else rf"CS = \int_0^{{{tex(Q0)}}} \left({tex(d)} - {tex(P0)}\right) dQ {vl}",
                          text=pick(f"SC = ∫₀^{txt(Q0)} ({txt(d)} − {txt(P0)}) dQ {vt}", f"CS = ∫₀^{txt(Q0)} ({txt(d)} − {txt(P0)}) dQ {vt}"),
                          caption=T("surplus du consommateur")))
    if s is not None:
        ps = sp.nsimplify(sp.integrate(P0 - s, (Qs, 0, Q0)))
        vl, vt = _exact(ps)
        lines.append(item(latex=rf"SP = \int_0^{{{tex(Q0)}}} \left({tex(P0)} - ({tex(s)})\right) dQ {vl}" if pick("fr", "en") == "fr"
                          else rf"PS = \int_0^{{{tex(Q0)}}} \left({tex(P0)} - ({tex(s)})\right) dQ {vl}",
                          text=pick(f"SP = ∫₀^{txt(Q0)} ({txt(P0)} − ({txt(s)})) dQ {vt}", f"PS = ∫₀^{txt(Q0)} ({txt(P0)} − ({txt(s)})) dQ {vt}"),
                          caption=T("surplus du producteur")))
    if cs is not None and ps is not None:
        vl, vt = _exact(cs + ps)
        lines.append(item(latex=rf"{pick('ST', 'TS')} = {pick('SC + SP', 'CS + PS')} {vl}", text=f"{pick('ST', 'TS')} = {pick('SC + SP', 'CS + PS')} {vt}",
                          caption=T("surplus total")))
    if lines:
        if primary:
            res.add(primary, lines, primary=True)
        else:
            res.add(T("Surplus"), lines)
    return cs, ps


def _surplus(q, low, res):
    m = re.search(r"surplus\s+(?:du\s+|des\s+)?(consommateurs?|producteurs?|total)|(consumer|producer|total)(?:'s|s')?\s+surplus", low)
    if not m:
        return False
    d, s = _market(q, low)
    if d is None and s is None:
        raise ParseError(T("Donnez la fonction de demande (ou d'offre) et le prix, par ex. « surplus du consommateur demande P = 50 - Q, prix 20 »."))
    Qs = sp.Symbol("Q")
    P0 = _price_value(q, low)
    if P0 is None:
        if d is None or s is None:
            raise ParseError(T("Précisez le prix, par ex. « prix 20 »."))
        Q0 = [r for r in sp.solve(sp.Eq(d, s), Qs) if r.is_real and r > 0]
        if not Q0:
            raise ParseError(T("Les courbes d'offre et de demande ne se coupent pas pour une quantité positive."))
        Q0 = Q0[0]
        P0 = sp.nsimplify(d.subs(Qs, Q0))
    else:
        f = d if d is not None else s
        Q0 = [r for r in sp.solve(sp.Eq(f, P0), Qs) if r.is_real and r >= 0]
        if not Q0:
            raise ParseError(T("Aucune quantité positive pour ce prix."))
        Q0 = Q0[0]
        if d is not None and s is not None:
            s = None if (m.group(1) or m.group(2) or "").startswith(("consom", "consum")) else s
            d = None if (m.group(1) or m.group(2) or "").startswith(("produc",)) else d
    words = [(T("demande"), d), (T("offre"), s)]
    res.interpretation(r",\; ".join(rf"\text{{{w}}}\ P = {tex(f)}" for w, f in words if f is not None) + rf",\; P = {tex(P0)}",
                       ", ".join(f"{w} P = {txt(f)}" for w, f in words if f is not None) + f", P = {txt(P0)}")
    title = T("Surplus du consommateur") if d is not None and s is None else T("Surplus du producteur") if s is not None and d is None else T("Surplus")
    res.add(T("Quantité échangée"), item(latex=rf"Q = {tex(Q0)}", text=f"Q = {txt(Q0)}", caption=T("au prix P = %(p)s", p=txt(P0))))
    cs, ps = _surplus_pods(res, d, s, P0, Q0, primary=title)
    lin = all(f is None or sp.degree(f, Qs) <= 1 for f in (d, s))
    if lin and d is not None and s is None:
        top = d.subs(Qs, 0)
        res.add(T("Aire du triangle"), item(latex=rf"\tfrac{{1}}{{2}} \times {tex(Q0)} \times ({tex(top)} - {tex(P0)}) = {tex(cs)}",
                                            text=f"½ × {txt(Q0)} × ({txt(top)} − {txt(P0)}) = {txt(cs)}"))
    res.pod(T("Tracé"), lambda: _market_plot(d if d is not None else s, s if d is not None else None, P0, Q0), budget=3)
    return True


# ================================================================== costs, revenue, profit

def _cost_revenue(q):
    """{'C': (expr, var), 'R': …, 'P': …} from « C(q) = … », « CT = … », « R(q) = … », « RT = … », « p(q) = … »."""
    out = {}
    for name, arg, e, start in _functions(q):
        if not e.free_symbols:
            continue
        n = name.upper()
        key = {"C": "C", "CT": "C", "TC": "C", "R": "R", "RT": "R", "TR": "R", "P": "P", "B": "B"}.get(n)
        if key is None:
            continue
        var = sp.Symbol(arg) if arg else (sorted(e.free_symbols, key=str)[0] if len(e.free_symbols) == 1 else None)
        if var is None or not e.free_symbols <= {var}:
            continue
        out.setdefault(key, (e, var))
    return out


def _positive_roots(f, x):
    f = sp.nsimplify(f)
    try:
        if f.is_polynomial(x):
            roots = [r for r in sp.Poly(f, x).real_roots() if r > 0]
            return [sp.nsimplify(r) if r.is_Rational else r for r in roots]
        roots = sp.solve(f, x)
    except Exception:
        return []
    return [r for r in roots if r.is_real and r > 0]


def _rootval(r):
    """An algebraic number shown as itself when short, else as a decimal."""
    if isinstance(r, sp.CRootOf) or len(tex(r)) > 18:
        return sp.Float(sp.N(r, 15), 15)
    return r


def _profit(q, low, res):
    if not re.search(r"profit|b[eé]n[eé]fice", low) or not re.search(r"maxim|optim|max\b|maximal", low):
        return False
    cr = _cost_revenue(q)
    if "B" in cr and "C" not in cr:
        return _profit_function(res, *cr["B"])
    if "C" not in cr or not ("R" in cr or "P" in cr):
        return False
    C, x = cr["C"]
    if "R" in cr:
        R = cr["R"][0].subs(cr["R"][1], x)
        rname = "R"
    else:
        R = sp.expand(cr["P"][0].subs(cr["P"][1], x) * x)
        rname = "p"
    pi = sp.expand(R - C)
    xs = str(x)
    shown = (f"R({xs}) = {tex(R)}" if rname == "R" else f"p({xs}) = {tex(cr['P'][0])}") + rf",\ C({xs}) = {tex(C)}"
    shown_t = (f"R({xs}) = {txt(R)}" if rname == "R" else f"p({xs}) = {txt(cr['P'][0])}") + f", C({xs}) = {txt(C)}"
    res.interpretation(rf"\text{{{T('maximisation du profit')}}}\colon\; {shown}", f"{T('maximisation du profit')}{colon()}{shown_t}")
    res.add(T("Profit"), item(latex=rf"\pi({xs}) = R({xs}) - C({xs}) = {tex(pi)}", text=f"π({xs}) = R({xs}) − C({xs}) = {txt(pi)}"))
    Rm, Cm = sp.diff(R, x), sp.diff(C, x)
    crit = _positive_roots(sp.diff(pi, x), x)
    best = [r for r in crit if sp.diff(pi, x, 2).subs(x, r) < 0]
    if not best:
        raise ParseError(T("Le profit n'a pas de maximum pour une quantité positive."))
    q0 = max(best, key=lambda r: float(pi.subs(x, r)))
    p0 = sp.nsimplify(pi.subs(x, q0)) if q0.is_Rational else pi.subs(x, q0)
    res.add(T("Condition du premier ordre"), item(latex=rf"{pick('R_m = C_m', 'MR = MC')} \iff {tex(Rm)} = {tex(Cm)} \iff {xs} = {tex(_rootval(q0))}",
                                                  text=f"{pick('Rm = Cm', 'MR = MC')} ⟺ {txt(Rm)} = {txt(Cm)} ⟺ {xs} = {txt(_rootval(q0))}"))
    vl, vt = _exact(p0)
    res.add(T("Profit maximal"), [item(latex=rf"{xs}^* = {tex(_rootval(q0))}", text=f"{xs}* = {txt(_rootval(q0))}", caption=T("quantité optimale")),
                                  item(latex=rf"\pi({xs}^*) {vl}", text=f"π({xs}*) {vt}", caption=T("profit maximal"))], primary=True)
    d2 = sp.diff(pi, x, 2)
    res.add(T("Condition du second ordre"), item(latex=rf"\pi''({xs}) = {tex(d2)}" + (r" < 0" if d2.is_number else rf",\ \pi''({xs}^*) = {tex(sp.N(d2.subs(x, q0), 6))} < 0"),
                                                 text=f"π''({xs}) = {txt(d2)}" + (" < 0" if d2.is_number else f", π''({xs}*) < 0"),
                                                 caption=T("maximum")))
    price = sp.nsimplify(R.subs(x, q0) / q0) if q0 != 0 else None
    extra = []
    if price is not None:
        extra.append(item(latex=rf"p = \frac{{R({xs}^*)}}{{{xs}^*}} {_exact(price)[0]}", text=f"p = R({xs}*)/{xs}* {_exact(price)[1]}", caption=T("prix de vente")))
    extra.append(item(latex=rf"R({xs}^*) {_exact(R.subs(x, q0))[0]},\quad C({xs}^*) {_exact(C.subs(x, q0))[0]}",
                      text=f"R({xs}*) {_exact(R.subs(x, q0))[1]}, C({xs}*) {_exact(C.subs(x, q0))[1]}"))
    zeros = _positive_roots(pi, x)
    if zeros:
        extra.append(item(latex=r",\; ".join(f"{xs} {_exact(z)[0]}" for z in zeros), text=", ".join(f"{xs} {_exact(z)[1]}" for z in zeros),
                          caption=T("seuils de rentabilité (profit nul)")))
    res.add(T("Autres valeurs"), extra)
    hi = float(max([q0 * 2] + zeros)) * 1.05
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(rf"\pi({xs})", pi)], xrange=(0, hi), points=[(float(q0), float(p0), "max")]), budget=3)
    return True


def _profit_function(res, B, x):
    """« maximiser le bénéfice B(x) = -x^2 + 10x »: the profit function itself."""
    xs = str(x)
    crit = _positive_roots(sp.diff(B, x), x)
    best = [r for r in crit if sp.diff(B, x, 2).subs(x, r) < 0]
    if not best:
        raise ParseError(T("Le profit n'a pas de maximum pour une quantité positive."))
    q0 = max(best, key=lambda r: float(B.subs(x, r)))
    b0 = sp.nsimplify(B.subs(x, q0)) if q0.is_Rational else B.subs(x, q0)
    res.interpretation(rf"\text{{{T('maximisation du profit')}}}\colon\; B({xs}) = {tex(B)}", f"{T('maximisation du profit')}{colon()}B({xs}) = {txt(B)}")
    res.add(T("Condition du premier ordre"), item(latex=rf"B'({xs}) = {tex(sp.diff(B, x))} = 0 \iff {xs} = {tex(_rootval(q0))}",
                                                  text=f"B'({xs}) = {txt(sp.diff(B, x))} = 0 ⟺ {xs} = {txt(_rootval(q0))}"))
    vl, vt = _exact(b0)
    res.add(T("Profit maximal"), [item(latex=rf"{xs}^* = {tex(_rootval(q0))}", text=f"{xs}* = {txt(_rootval(q0))}", caption=T("quantité optimale")),
                                  item(latex=rf"B({xs}^*) {vl}", text=f"B({xs}*) {vt}", caption=T("profit maximal"))], primary=True)
    d2 = sp.diff(B, x, 2)
    res.add(T("Condition du second ordre"), item(latex=rf"B''({xs}^*) = {tex(_rootval(d2.subs(x, q0)))} < 0", text=f"B''({xs}*) = {txt(_rootval(d2.subs(x, q0)))} < 0",
                                                 caption=T("maximum")))
    zeros = _positive_roots(B, x)
    if zeros:
        res.add(T("Autres valeurs"), item(latex=r",\; ".join(f"{xs} {_exact(z)[0]}" for z in zeros), text=", ".join(f"{xs} {_exact(z)[1]}" for z in zeros),
                                          caption=T("seuils de rentabilité (profit nul)")))
    hi = float(max([q0 * 2] + zeros)) * 1.05
    res.pod(T("Tracé"), lambda: plotting.line_plot(x, [(rf"B({xs})", B)], xrange=(0, hi), points=[(float(q0), float(b0), "max")]), budget=3)
    return True


def _marginal(q, low, res):
    m = re.search(r"co[uû]ts?\s+marginal|marginal\s+costs?|recettes?\s+marginale|revenus?\s+marginal|marginal\s+revenue|"
                  r"co[uû]ts?\s+moyens?|average\s+costs?", low)
    if not m:
        return False
    cr = _cost_revenue(q)
    if not cr:
        if "=" in q:
            raise ParseError(T("Donnez la fonction de coût, par ex. « coût marginal de C(q) = q^3 - 6q^2 + 15q + 10 »."))
        return False
    if "C" in cr:
        C, x = cr["C"]
        xs = str(x)
        Cm = sp.expand(sp.diff(C, x))
        res.interpretation(rf"\text{{{T('coûts')}}}\colon\; C({xs}) = {tex(C)}", f"{T('coûts')}{colon()}C({xs}) = {txt(C)}")
        primary_cm = not re.search(r"moyen|average", m.group(0))
        mc, ac, avc, fc = (pick("C_m", "MC"), pick("C_M", "AC"), pick("C_{VM}", "AVC"), pick("CF", "FC"))
        mct, act, avct = pick("Cm", "MC"), pick("CM", "AC"), pick("CVM", "AVC")
        res.add(T("Coût marginal"), item(latex=rf"{mc}({xs}) = C'({xs}) = {tex(Cm)}", text=f"{mct}({xs}) = C'({xs}) = {txt(Cm)}"), primary=primary_cm)
        F = C.subs(x, 0) if C.is_polynomial(x) else None
        CM = sp.expand(C / x)
        avg = [item(latex=rf"{ac}({xs}) = \frac{{C({xs})}}{{{xs}}} = {tex(CM)}", text=f"{act}({xs}) = C({xs})/{xs} = {txt(CM)}", caption=T("coût moyen"))]
        if F is not None and F != 0:
            CVM = sp.expand((C - F) / x)
            avg.append(item(latex=rf"{fc} = C(0) = {tex(F)},\quad {avc}({xs}) = {tex(CVM)}", text=f"{fc} = C(0) = {txt(F)}, {avct}({xs}) = {txt(CVM)}",
                            caption=T("coût fixe et coût variable moyen")))
        else:
            CVM = None
        res.add(T("Coûts moyens"), avg, primary=not primary_cm)
        marks = []
        cm_min = [r for r in _positive_roots(sp.diff(Cm, x), x) if sp.diff(Cm, x, 2).subs(x, r) > 0]
        if cm_min:
            r = cm_min[0]
            marks.append(item(latex=rf"{xs} {_exact(r)[0]},\ {mc} {_exact(Cm.subs(x, r))[0]}", text=f"{xs} {_exact(r)[1]}, {mct} {_exact(Cm.subs(x, r))[1]}",
                              caption=T("minimum du coût marginal")))
        if CVM is not None:
            v_min = [r for r in _positive_roots(sp.diff(CVM, x), x) if sp.diff(CVM, x, 2).subs(x, r) > 0]
            if v_min:
                r = v_min[0]
                marks.append(item(latex=rf"{xs} {_exact(r)[0]},\ {avc} {_exact(CVM.subs(x, r))[0]}", text=f"{xs} {_exact(r)[1]}, {avct} {_exact(CVM.subs(x, r))[1]}",
                                  caption=T("seuil de fermeture (minimum du coût variable moyen, où Cm = CVM)")))
        a_min = [r for r in _positive_roots(sp.numer(sp.together(sp.diff(CM, x))), x) if sp.diff(CM, x, 2).subs(x, r) > 0]
        if a_min:
            r = a_min[0]
            marks.append(item(latex=rf"{xs} {_exact(r)[0]},\ {ac} {_exact(CM.subs(x, r))[0]}", text=f"{xs} {_exact(r)[1]}, {act} {_exact(CM.subs(x, r))[1]}",
                              caption=T("seuil de rentabilité (minimum du coût moyen, où Cm = CM)")))
        res.add(T("Points remarquables"), marks)
        top = float(max([1] + [float(r) for r in (cm_min + a_min)])) * 2.2
        series = [(mc, Cm), (ac, CM)] + ([(avc, CVM)] if CVM is not None else [])
        res.pod(T("Tracé"), lambda: plotting.line_plot(x, series, xrange=(top / 40, top)), budget=3)
        return True
    if "R" in cr:
        R, x = cr["R"]
        xs = str(x)
        Rm = sp.expand(sp.diff(R, x))
        res.interpretation(rf"\text{{{T('recette')}}}\colon\; R({xs}) = {tex(R)}", f"{T('recette')}{colon()}R({xs}) = {txt(R)}")
        mr, ar = pick("R_m", "MR"), pick("R_M", "AR")
        res.add(T("Recette marginale"), item(latex=rf"{mr}({xs}) = R'({xs}) = {tex(Rm)}", text=f"{pick('Rm', 'MR')}({xs}) = R'({xs}) = {txt(Rm)}"), primary=True)
        res.add(T("Recette moyenne"), item(latex=rf"{ar}({xs}) = \frac{{R({xs})}}{{{xs}}} = {tex(sp.expand(R / x))}", text=f"{pick('RM', 'AR')}({xs}) = {txt(sp.expand(R / x))}",
                                           caption=T("prix de vente unitaire")))
        top = [r for r in _positive_roots(Rm, x) if sp.diff(R, x, 2).subs(x, r) < 0]
        if top:
            res.add(T("Recette maximale"), item(latex=rf"{mr} = 0 \iff {xs} {_exact(top[0])[0]},\ R {_exact(R.subs(x, top[0]))[0]}",
                                                text=f"{pick('Rm', 'MR')} = 0 ⟺ {xs} {_exact(top[0])[1]}, R {_exact(R.subs(x, top[0]))[1]}"))
        return True
    return False


# ================================================================== Cobb-Douglas

def _cobb_douglas(q, low, res):
    if not re.search(r"cobb[- ]douglas|fonction\s+d'utilit[eé]|utility\s+function", low):
        return False
    rels = _relations(q)
    f = fname = None
    for left, right, start in rels:
        e = _parse(right)
        if e is not None and len(e.free_symbols) == 2 and re.fullmatch(r"[A-Za-z]", left):
            f, fname = e, left
            break
    if f is None:
        res.interpretation(_txtlabel(T("fonction de Cobb-Douglas")), T("fonction de Cobb-Douglas"))
        res.add(T("Forme"), item(latex=r"Q = A\,K^{\alpha} L^{\beta}", text="Q = A K^α L^β"), primary=True)
        res.add(T("Propriétés"), [note(T("α et β : élasticités de la production par rapport au capital et au travail.")),
                                  note(T("α + β = 1 : rendements constants ; > 1 : croissants ; < 1 : décroissants.")),
                                  item(latex=r"K^* = \frac{\alpha}{\alpha + \beta}\,\frac{B}{p_K},\quad L^* = \frac{\beta}{\alpha + \beta}\,\frac{B}{p_L}",
                                       text="K* = α/(α + β) · B/pK, L* = β/(α + β) · B/pL", caption=T("optimum sous la contrainte pK K + pL L = B"))])
        res.add(T("Exemple"), note(T("« fonction de Cobb-Douglas Q = K^0.5 L^0.5, maximiser sous 2K + 4L = 100 »")))
        return True
    K, L = sorted(f.free_symbols, key=lambda s: (str(s).upper() not in ("K", "X"), str(s)))
    a = sp.simplify(sp.diff(f, K) * K / f)
    b = sp.simplify(sp.diff(f, L) * L / f)
    if a.free_symbols or b.free_symbols or not (a > 0 and b > 0):
        raise ParseError(T("La fonction doit être de la forme A·K^a·L^b."))
    A = sp.simplify(f / (K ** a * L ** b))
    cons = None
    for left, right, start in rels:
        le, re_ = _parse(left), _parse(right)
        if le is None or re_ is None or left == fname:
            continue
        if le.free_symbols == {K, L} and not re_.free_symbols and sp.Poly(le, K, L).total_degree() == 1:
            cons = (le, re_)
            break
    xs, ys = str(K), str(L)
    res.interpretation(rf"\text{{{T('Cobb-Douglas')}}}\colon\; {fname} = {tex(f)}" + (rf",\ {tex(cons[0])} = {tex(cons[1])}" if cons else ""),
                       f"Cobb-Douglas{colon()}{fname} = {txt(f)}" + (f", {txt(cons[0])} = {txt(cons[1])}" if cons else ""))
    rts = a + b
    kind = T("rendements d'échelle constants") if rts == 1 else T("rendements d'échelle croissants") if rts > 1 else T("rendements d'échelle décroissants")
    props = [item(latex=rf"\alpha = {tex(a)},\ \beta = {tex(b)},\ \alpha + \beta = {tex(rts)}", text=f"α = {txt(a)}, β = {txt(b)}, α + β = {txt(rts)}", caption=kind),
             item(latex=rf"{pick('TMST', 'MRTS')} = \frac{{\partial {fname}/\partial {xs}}}{{\partial {fname}/\partial {ys}}} = {tex(sp.simplify(sp.diff(f, K) / sp.diff(f, L)))}",
                  text=f"{pick('TMST', 'MRTS')} = {txt(sp.simplify(sp.diff(f, K) / sp.diff(f, L)))}", caption=T("taux marginal de substitution technique"))]
    if not cons:
        res.add(T("Propriétés"), props, primary=True)
        res.add(T("Productivités marginales"), [item(latex=rf"\frac{{\partial {fname}}}{{\partial {xs}}} = {tex(sp.simplify(sp.diff(f, K)))}", text=f"∂{fname}/∂{xs} = {txt(sp.simplify(sp.diff(f, K)))}"),
                                                item(latex=rf"\frac{{\partial {fname}}}{{\partial {ys}}} = {tex(sp.simplify(sp.diff(f, L)))}", text=f"∂{fname}/∂{ys} = {txt(sp.simplify(sp.diff(f, L)))}")])
        return True
    g, B = cons
    pK, pL = g.coeff(K), g.coeff(L)
    B = B - g.subs({K: 0, L: 0})
    if not (pK > 0 and pL > 0 and B > 0):
        raise ParseError(T("Les prix des facteurs et le budget doivent être positifs."))
    K0, L0 = a / (a + b) * B / pK, b / (a + b) * B / pL
    Q0 = sp.nsimplify(f.subs({K: K0, L: L0}))
    lam = sp.nsimplify(sp.diff(f, K).subs({K: K0, L: L0}) / pK)
    lt = rf"\mathcal{{L}} = {tex(f)} - \lambda\,({tex(g)} - {tex(cons[1])})"
    res.add(T("Lagrangien"), item(latex=lt, text=f"ℒ = {txt(f)} − λ ({txt(g)} − {txt(cons[1])})"))
    res.add(T("Conditions du premier ordre"), [
        item(latex=rf"\frac{{\partial {fname}}}{{\partial {xs}}} = {tex(pK)}\,\lambda,\quad \frac{{\partial {fname}}}{{\partial {ys}}} = {tex(pL)}\,\lambda",
             text=f"∂{fname}/∂{xs} = {txt(pK)} λ, ∂{fname}/∂{ys} = {txt(pL)} λ"),
        item(latex=rf"\frac{{{tex(a)}\,{ys}}}{{{tex(b)}\,{xs}}} = \frac{{{tex(pK)}}}{{{tex(pL)}}} \iff {ys} = {tex(sp.simplify(b * pK / (a * pL)) * K)}",
             text=f"({txt(a)} {ys})/({txt(b)} {xs}) = {txt(pK)}/{txt(pL)} ⟺ {ys} = {txt(sp.simplify(b * pK / (a * pL)) * K)}",
             caption=T("le taux marginal de substitution égale le rapport des prix"))])
    vl, vt = _exact(Q0)
    res.add(T("Optimum"), [item(latex=rf"{xs}^* = {tex(K0)},\ {ys}^* = {tex(L0)}", text=f"{xs}* = {txt(K0)}, {ys}* = {txt(L0)}"),
                           item(latex=rf"{fname}^* {vl}", text=f"{fname}* {vt}", caption=T("production maximale"))], primary=True)
    ll, lt_ = _exact(lam)
    res.add(T("Multiplicateur de Lagrange"), item(latex=rf"\lambda {ll}", text=f"λ {lt_}", caption=T("gain de production pour une unité de budget en plus")))
    res.add(T("Propriétés"), props)
    return True


# ================================================================== inequality and concentration

def _numbers(text):
    return [_rat(x) for x in re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])", text)]


def _gini(q, low, res):
    m = re.search(r"\bgini\b", low)
    if not m or re.search(r"impuret|impurity|arbre|tree|n[oœ]euds?|nodes?|classes?|split|entropie|entropy", low):
        return False
    xs = sorted(_numbers(low[m.end():]))
    if len(xs) >= 2 and all(x <= 1 for x in xs) and sum(xs) == 1 and not re.search(r"revenu|income|salaire|wage|richesse|wealth|patrimoine", low):
        return False                    # class proportions: the Gini impurity of a decision tree node
    if len(xs) < 2:
        if not re.search(r"\d", low):
            res.interpretation(_txtlabel(T("coefficient de Gini")), T("coefficient de Gini"))
            res.add(T("Définition"), [item(latex=r"G = \frac{\sum_i \sum_j |x_i - x_j|}{2\,n^2\,\bar x}", text="G = Σᵢ Σⱼ |xᵢ − xⱼ| / (2 n² x̄)"),
                                      note(T("Deux fois l'aire entre la droite d'égalité et la courbe de Lorenz ; 0 : égalité parfaite, 1 : inégalité maximale."))],
                    primary=True)
            res.add(T("Exemple"), note(T("« coefficient de Gini des revenus 10, 20, 30, 40 »")))
            return True
        raise ParseError(T("Donnez au moins deux revenus, par ex. « coefficient de Gini des revenus 10, 20, 30, 40 »."))
    if any(x < 0 for x in xs) or sum(xs) == 0:
        raise ParseError(T("Les revenus doivent être positifs."))
    n = len(xs)
    total = sum(xs)
    mean = total / n
    s = sum(abs(a - b) for a in xs for b in xs)
    G = s / (2 * n ** 2 * mean)
    shown = ", ".join(_num(x)[1] for x in xs[:12]) + (", …" if n > 12 else "")
    res.interpretation(rf"\text{{{T('coefficient de Gini')}}}\colon\; {', '.join(_num(x)[0] for x in xs[:12]) + (r', \ldots' if n > 12 else '')}",
                       f"{T('coefficient de Gini')}{colon()}{shown}")
    res.add(T("Formule"), item(latex=r"G = \frac{\sum_i \sum_j |x_i - x_j|}{2\,n^2\,\bar x}", text="G = Σᵢ Σⱼ |xᵢ − xⱼ| / (2 n² x̄)",
                               caption=T("écart moyen absolu entre deux revenus, divisé par deux fois la moyenne")))
    vl, vt = _exact(G)
    res.add(T("Coefficient de Gini"), item(latex=rf"G = \frac{{{_num(s)[0]}}}{{2 \times {n}^2 \times {_num(mean)[0]}}} {vl}",
                                           text=f"G = {_num(s)[1]} / (2 × {n}² × {_num(mean)[1]}) {vt}"), primary=True)
    cum_p = [sp.Rational(k, n) for k in range(n + 1)]
    cum_y = [sum(xs[:k]) / total for k in range(n + 1)]
    lorenz_rows = r" \\ ".join(rf"{_num(p, 4)[0]} & {_num(y, 4)[0]}" for p, y in zip(cum_p, cum_y))
    tbl = item(latex=r"\begin{array}{c|c}\text{" + T("part de la population") + r"} & \text{" + T("part des revenus") + r"} \\ \hline " + lorenz_rows + r"\end{array}",
               text=pick(" ; ", "; ").join(f"({_num(p, 4)[1]}, {_num(y, 4)[1]})" for p, y in zip(cum_p, cum_y)))
    tbl["narrow"] = r"\begin{array}{c|c}p & L(p) \\ \hline " + lorenz_rows + r"\end{array}"
    if n <= 20:
        res.add(T("Courbe de Lorenz"), tbl)
    res.add(T("Autres valeurs"), [
        item(latex=rf"\frac{{n}}{{n - 1}}\,G {_exact(G * n / (n - 1))[0]}", text=f"n/(n − 1) G {_exact(G * n / (n - 1))[1]}",
             caption=T("version corrigée pour un échantillon")),
        item(latex=rf"\bar x {_val(mean)[0]}", text=f"x̄ {_val(mean)[1]}", caption=T("revenu moyen")),
        note(T("0 : égalité parfaite ; 1 : un seul individu reçoit tout le revenu."))])

    def plot():
        import numpy as np
        p = np.array([float(v) for v in cum_p])
        out = plotting.arrays_line_plot("p", p, [(_txtlabel(T("courbe de Lorenz")), np.array([float(v) for v in cum_y])),
                                                  (_txtlabel(T("égalité parfaite")), p)])
        out["yrange"] = [0, 1]
        return out
    res.pod(T("Tracé"), plot, budget=3)
    return True


def _hhi(q, low, res):
    m = re.search(r"herfindahl|\bhhi\b|indice\s+de\s+concentration|concentration\s+index", low)
    if not m:
        return False
    shares = _numbers(low[m.end():])
    if not shares:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez les parts de marché, par ex. « indice de Herfindahl parts 40 %, 30 %, 20 %, 10 % »."))
        res.interpretation(_txtlabel(T("indice de Herfindahl-Hirschman")), T("indice de Herfindahl-Hirschman"))
        res.add(T("Définition"), [item(latex=r"HHI = \sum_i s_i^2", text="HHI = Σ sᵢ²", caption=T("parts de marché sᵢ en pourcentage")),
                                  note(T("De presque 0 (marché très fragmenté) à 10 000 (monopole)."))], primary=True)
        res.add(T("Seuils"), note(T("Lignes directrices américaines de 2023 : au-delà de 1800, marché fortement concentré.")))
        return True
    if all(s <= 1 for s in shares) and abs(sum(shares) - 1) < sp.Rational(1, 100):
        shares = [s * 100 for s in shares]
    total = sum(shares)
    H = sum(s ** 2 for s in shares)
    res.interpretation(rf"\text{{{T('indice de Herfindahl-Hirschman')}}}\colon\; " + ", ".join(rf"{tex(s)}\,\%" for s in shares),
                       f"{T('indice de Herfindahl-Hirschman')}{colon()}" + ", ".join(f"{txt(s)} %" for s in shares))
    res.add(T("Formule"), item(latex=r"HHI = \sum_i s_i^2", text="HHI = Σ sᵢ²", caption=T("parts de marché sᵢ en pourcentage")))
    terms = " + ".join(f"{tex(s)}^2" for s in shares[:8]) + (r" + \cdots" if len(shares) > 8 else "")
    res.add(T("Indice HHI"), item(latex=rf"HHI = {terms} {_exact(H)[0]}", text=f"HHI = {' + '.join(f'{txt(s)}²' for s in shares[:8])}{' + …' if len(shares) > 8 else ''} {_exact(H)[1]}"),
            primary=True)
    if H > 1800:
        level = T("marché fortement concentré (HHI > 1800)")
    elif H >= 1000:
        level = T("marché modérément concentré (1000 ≤ HHI ≤ 1800)")
    else:
        level = T("marché peu concentré (HHI < 1000)")
    res.add(T("Niveau de concentration"), [note(level),
                                           note(T("Seuils des lignes directrices américaines sur les concentrations de 2023 (avant 2023 : 1500 et 2500)."))])
    extra = [item(latex=rf"\frac{{10\,000}}{{HHI}} {_exact(sp.Rational(10000) / H)[0]}", text=f"10 000 / HHI {_exact(sp.Rational(10000) / H)[1]}",
                  caption=T("nombre équivalent d'entreprises de même taille"))]
    if len(shares) > 4:
        cr4 = sum(sorted(shares, reverse=True)[:4])
        extra.append(item(latex=rf"CR_4 = {tex(cr4)}\,\%", text=f"CR4 = {txt(cr4)} %", caption=T("part des quatre premières entreprises")))
    res.add(T("Autres valeurs"), extra)
    if total != 100:
        res.add(T("Attention"), note(T("Les parts totalisent %(t)s %% et non 100 %%.", t=txt(total))), warn=True)
    return True


# ================================================================== price indices

_LIST = r"[\[(]?\s*(\d+(?:\.\d+)?(?:\s*[,;]\s*\d+(?:\.\d+)?)*)\s*[\])]?"


def _price_index(q, low, res):
    m = re.search(r"laspeyres|paasche|indice\s+de\s+(?:prix\s+de\s+)?fisher|fisher\s+(?:price\s+)?index|indices?\s+des\s+prix\s+(?:de\s+)?laspeyres", low)
    if not m:
        return False
    data = {}
    for mm in re.finditer(rf"\b([pq])\s*_?\s*([01])\s*(?:=|:)\s*{_LIST}", low):
        data[mm.group(1) + mm.group(2)] = [_rat(v) for v in re.split(r"\s*[,;]\s*", mm.group(3))]
    which = m.group(0)
    name = "Laspeyres" if "laspeyres" in which else "Paasche" if "paasche" in which else "Fisher"
    forms = [("Laspeyres", r"L = \frac{\sum p_1 q_0}{\sum p_0 q_0} \times 100", "L = Σ p1 q0 / Σ p0 q0 × 100", T("pondéré par les quantités de la période de base")),
             ("Paasche", r"P = \frac{\sum p_1 q_1}{\sum p_0 q_1} \times 100", "P = Σ p1 q1 / Σ p0 q1 × 100", T("pondéré par les quantités de la période courante")),
             ("Fisher", r"F = \sqrt{L \times P}", "F = √(L × P)", T("moyenne géométrique des deux"))]
    if not data:
        res.interpretation(rf"\text{{{T('indice de %(n)s', n=name)}}}", T("indice de %(n)s", n=name))
        main = next(f for f in forms if f[0] == name)
        res.add(T("Formule"), item(latex=main[1], text=main[2], caption=main[3]), primary=True)
        res.add(T("Indices de prix"), [item(latex=lt, text=tt, caption=f"{n}{colon()}{c}") for n, lt, tt, c in forms if n != name])
        res.add(T("Lecture"), [note(T("p₀, q₀ : prix et quantités de la période de base ; p₁, q₁ : de la période courante.")),
                               note(T("Laspeyres surestime en général l'inflation (pas de substitution) ; Paasche la sous-estime."))])
        res.add(T("Exemple"), note(T("« indice de Laspeyres p0 = 10, 20 p1 = 12, 25 q0 = 5, 3 q1 = 4, 4 »")))
        return True
    p0, p1, q0, q1 = (data.get(k) for k in ("p0", "p1", "q0", "q1"))
    if p0 is None or p1 is None or (q0 is None and q1 is None):
        raise ParseError(T("Donnez p0, p1 et q0 (et q1 pour Paasche), par ex. « indice de Laspeyres p0 = 10, 20 p1 = 12, 25 q0 = 5, 3 »."))
    n = len(p0)
    if len(p1) != n or (q0 and len(q0) != n) or (q1 and len(q1) != n):
        raise ParseError(T("Les listes de prix et de quantités doivent avoir la même longueur."))
    res.interpretation(r",\; ".join(rf"{k[0]}_{k[1]} = ({', '.join(tex(v) for v in data[k])})" for k in ("p0", "p1", "q0", "q1") if k in data),
                       ", ".join(f"{k} = ({', '.join(txt(v) for v in data[k])})" for k in ("p0", "p1", "q0", "q1") if k in data))
    vals = {}
    lines = []
    if q0:
        num, den = sum(a * b for a, b in zip(p1, q0)), sum(a * b for a, b in zip(p0, q0))
        vals["Laspeyres"] = num / den * 100
        lines.append(("Laspeyres", item(latex=rf"L = \frac{{{tex(num)}}}{{{tex(den)}}} \times 100 {_exact(vals['Laspeyres'])[0]}",
                                        text=f"L = {txt(num)} / {txt(den)} × 100 {_exact(vals['Laspeyres'])[1]}", caption="Laspeyres")))
    if q1:
        num, den = sum(a * b for a, b in zip(p1, q1)), sum(a * b for a, b in zip(p0, q1))
        vals["Paasche"] = num / den * 100
        lines.append(("Paasche", item(latex=rf"P = \frac{{{tex(num)}}}{{{tex(den)}}} \times 100 {_exact(vals['Paasche'])[0]}",
                                      text=f"P = {txt(num)} / {txt(den)} × 100 {_exact(vals['Paasche'])[1]}", caption="Paasche")))
    if q0 and q1:
        F = sp.sqrt(vals["Laspeyres"] * vals["Paasche"])
        vals["Fisher"] = F
        lines.append(("Fisher", item(latex=rf"F = \sqrt{{L \times P}} {_val(F)[0]}", text=f"F = √(L × P) {_val(F)[1]}", caption="Fisher")))
    if name not in vals:
        raise ParseError(T("Il manque les quantités de la période courante q1."))
    res.add(T("Indice de %(n)s", n=name), [it for k, it in lines if k == name], primary=True)
    res.add(T("Indices de prix"), [it for k, it in lines if k != name])
    res.add(T("Lecture"), note(T("Indice 100 à la période de base : %(v)s signifie une hausse des prix de %(p)s %%.",
                                 v=_num(vals[name], 5)[1], p=_num(vals[name] - 100, 4)[1])))
    return True


# ================================================================== macroeconomics

def _rate(text, names):
    m = re.search(rf"(?:{names})\s*(?:de\s+|d'|=\s*|:\s*|of\s+|is\s+|rate\s+)?{_N}\s*(%|pour\s*cent|percent)?", text)
    if not m:
        return None
    v = _rat(m.group(1))
    return v / 100 if (m.group(2) or abs(v) >= 1) else v


def _fisher_pair(low):
    """(nominal, inflation) when written « taux réel 5 % inflation 3 % » (the unnamed rate is the nominal one) or "5% nominal 3% inflation"
    (labels after the numbers)."""
    pcts = [(m.start(), m.end(), _rat(m.group(1)) / 100) for m in re.finditer(rf"{_N}\s*(?:%|pour\s*cent|percent)", low)]
    if len(pcts) != 2:
        return None, None
    labels = {"nom": [m.start() for m in re.finditer(r"nominal", low)], "inf": [m.start() for m in re.finditer(r"inflation", low)]}

    def after(lab):          # the percentage written right after the label
        for p in labels[lab]:
            for s, e, v in pcts:
                if 0 <= s - p <= len("inflation") + 8 and not re.search(r"\d", low[p:s]):
                    return v
        return None

    def before(lab):         # the percentage written right before the label
        for p in labels[lab]:
            for s, e, v in pcts:
                if 0 <= p - e <= 6:
                    return v
        return None

    if labels["nom"] and labels["inf"]:
        b_n, b_i = before("nom"), before("inf")
        if b_n is not None and b_i is not None and b_n != b_i:
            return b_n, b_i
        return None, None
    if labels["inf"]:
        v = after("inf")
        if v is None:
            v = before("inf")
        if v is None:
            return None, None
        others = [x for _, _, x in pcts if x != v] or [v]
        return (others[0], v) if len(pcts) == 2 else (None, None)
    return None, None


def _fisher_rate(q, low, res):
    if not re.search(r"taux\s+(?:d'int[eé]r[eê]t\s+)?r[eé]els?|real\s+(?:interest\s+)?rates?|[eé]quation\s+de\s+fisher|fisher\s+(?:equation|effect)|effet\s+fisher", low):
        return False
    i = _rate(low, r"nominal(?:e)?|taux\s+nominal|nominal\s+rate")
    pi = _rate(low, r"inflation|taux\s+d'inflation")
    if i is None or pi is None:
        i, pi = _fisher_pair(low)
    if i is None or pi is None:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez le taux nominal et l'inflation, par ex. « taux d'intérêt réel nominal 5 % inflation 2 % »."))
        res.interpretation(_txtlabel(T("équation de Fisher")), T("équation de Fisher"))
        res.add(T("Équation de Fisher"), [item(latex=r"1 + i = (1 + r)(1 + \pi)", text="1 + i = (1 + r)(1 + π)"),
                                          item(latex=r"r = \frac{1 + i}{1 + \pi} - 1 \approx i - \pi", text="r = (1 + i)/(1 + π) − 1 ≈ i − π")], primary=True)
        res.add(T("Notations"), note(T("i : taux nominal ; r : taux réel ; π : taux d'inflation.")))
        return True
    if pi == -1:
        raise ParseError(T("Inflation invalide."))
    r = (1 + i) / (1 + pi) - 1
    res.interpretation(rf"\text{{{T('taux réel')}}}\colon\; i = {_num(i * 100)[0]}\,\%,\ \pi = {_num(pi * 100)[0]}\,\%",
                       f"{T('taux réel')}{colon()}i = {_num(i * 100)[1]} %, π = {_num(pi * 100)[1]} %")
    res.add(T("Équation de Fisher"), item(latex=r"1 + i = (1 + r)(1 + \pi)", text="1 + i = (1 + r)(1 + π)"))
    res.add(T("Taux d'intérêt réel"), [
        item(latex=rf"r = \frac{{1 + {_num(i)[0]}}}{{1 + {_num(pi)[0]}}} - 1 {_val(r * 100, 5)[0]}\,\%", text=f"r = (1 + {_num(i)[1]})/(1 + {_num(pi)[1]}) − 1 {_val(r * 100, 5)[1]} %",
             caption=T("formule exacte")),
        item(latex=rf"r \approx i - \pi = {_num((i - pi) * 100)[0]}\,\%", text=f"r ≈ i − π = {_num((i - pi) * 100)[1]} %", caption=T("approximation pour des taux faibles"))],
        primary=True)
    res.add(T("Lecture"), note(T("Le pouvoir d'achat d'un placement à %(i)s %% augmente de %(r)s %% par an.", i=_num(i * 100)[1], r=_num(r * 100, 4)[1])
                               if r >= 0 else T("Taux réel négatif : le placement perd du pouvoir d'achat.")))
    return True


def _multiplier(q, low, res):
    if not (re.search(r"multiplicateur|multiplier", low) and re.search(r"keyn|propension|\bp[mc][ce]\b|\bpme\b|\bmps\b|marginal\s+propensity|d[eé]penses|spending|investissement|investment", low)):
        return False
    c = _rate(low, r"propension\s+marginale\s+[àa]\s+consommer|marginal\s+propensity\s+to\s+consume|\bpmc\b|\bmpc\b|\bc\b")
    s = _rate(low, r"propension\s+marginale\s+[àa]\s+[eé]pargner|marginal\s+propensity\s+to\s+save|\bpme\b|\bmps\b")
    t = _rate(low, r"taux\s+d'imposition|imp[oô]ts?|tax(?:\s+rate)?|\bt\b")
    mimp = _rate(low, r"propension\s+marginale\s+[àa]\s+importer|marginal\s+propensity\s+to\s+import|importations|imports")
    if c is None and s is not None:
        c = 1 - s
    if c is None:
        if re.search(r"\d", low):
            raise ParseError(T("Donnez la propension marginale à consommer, par ex. « multiplicateur keynésien propension marginale à consommer 0.8 »."))
        res.interpretation(_txtlabel(T("multiplicateur keynésien")), T("multiplicateur keynésien"))
        res.add(T("Multiplicateur keynésien"), [item(latex=r"k = \frac{1}{1 - c}", text="k = 1 / (1 − c)", caption=T("c : propension marginale à consommer")),
                                                item(latex=r"\Delta Y = k\,\Delta I", text="ΔY = k ΔI")], primary=True)
        return True
    if not 0 <= c < 1:
        raise ParseError(T("La propension marginale à consommer doit être comprise entre 0 et 1."))
    t = t or 0
    mimp = mimp or 0
    den = 1 - c * (1 - t) + mimp
    k = 1 / den
    res.interpretation(rf"\text{{{T('multiplicateur keynésien')}}}\colon\; c = {tex(c)}" + (rf",\ t = {tex(t)}" if t else "") + (rf",\ m = {tex(mimp)}" if mimp else ""),
                       f"{T('multiplicateur keynésien')}{colon()}c = {txt(c)}" + (f", t = {txt(t)}" if t else "") + (f", m = {txt(mimp)}" if mimp else ""))
    if t or mimp:
        form = (r"k = \frac{1}{1 - c\,(1 - t) + m}", "k = 1 / (1 − c (1 − t) + m)")
    else:
        form = (r"k = \frac{1}{1 - c} = \frac{1}{s}", "k = 1 / (1 − c) = 1 / s")
    res.add(T("Formule"), item(latex=form[0], text=form[1]))
    if t or mimp:
        dl = rf"1 - {_num(c)[0]} \times (1 - {_num(t)[0]}) + {_num(mimp)[0]}"
        dt = f"1 − {_num(c)[1]} × (1 − {_num(t)[1]}) + {_num(mimp)[1]}"
    else:
        dl, dt = f"1 - {_num(c)[0]}", f"1 − {_num(c)[1]}"
    res.add(T("Multiplicateur"), item(latex=rf"k = \frac{{1}}{{{dl}}} {_exact(k)[0]}", text=f"k = 1 / ({dt}) {_exact(k)[1]}"), primary=True)
    amt = re.search(rf"(?:hausse|augmentation|increase|rise|δ[ig]|Δ[IG]|delta\s+[ig])\s*(?:de\s+|of\s+|des\s+d[eé]penses\s+(?:publiques\s+)?de\s+|=\s*)?{_N}", low)
    lines = []
    if amt:
        dI = _rat(amt.group(1))
        lines.append(item(latex=rf"\Delta Y = k\,\Delta I = {tex(k)} \times {tex(dI)} {_exact(k * dI)[0]}", text=f"ΔY = k ΔI = {txt(k)} × {txt(dI)} {_exact(k * dI)[1]}",
                          caption=T("hausse du revenu")))
    lines.append(item(latex=rf"k_T = -\frac{{c}}{{1 - c}} {_exact(-c / (1 - c))[0]}", text=f"kT = −c/(1 − c) {_exact(-c / (1 - c))[1]}",
                      caption=T("multiplicateur fiscal (impôts forfaitaires)")))
    lines.append(item(latex=r"k + k_T = 1", text="k + kT = 1", caption=T("multiplicateur du budget équilibré (théorème d'Haavelmo)")))
    lines.append(note(T("Une dépense supplémentaire de 1 augmente le revenu national de %(k)s : chaque revenu distribué est en partie dépensé à son tour.",
                        k=_num(k)[1])))
    res.add(T("Autres valeurs"), lines)
    return True


def _real_gdp(q, low, res):
    if not re.search(r"\bpib\s+r[eé]el|real\s+gdp|d[eé]flateur|deflator", low):
        return False
    nom = re.search(rf"nominal\s*(?:de\s+|=\s*|:\s*|of\s+)?{_N}", low)
    defl = re.search(rf"(?:d[eé]flateur|deflator)(?:\s+du\s+pib|\s+of\s+gdp)?\s*(?:de\s+|=\s*|:\s*|of\s+)?{_N}", low)
    real = re.search(rf"r[eé]el\s*(?:de\s+|=\s*|:\s*)?{_N}|real\s*(?:gdp\s*)?(?:of\s+|=\s*|:\s*)?{_N}", low)
    if nom and defl:
        N, D = _rat(nom.group(1)), _rat(defl.group(1))
        if D <= 0:
            raise ParseError(T("Le déflateur doit être positif."))
        Y = N / D * 100
        res.interpretation(rf"\text{{{T('PIB réel')}}}\colon\; \text{{{T('PIB nominal')}}} = {tex(N)},\ \text{{{T('déflateur')}}} = {tex(D)}",
                           f"{T('PIB réel')}{colon()}{T('PIB nominal')} = {txt(N)}, {T('déflateur')} = {txt(D)}")
        res.add(T("Formule"), item(latex=r"\text{" + T("PIB réel") + r"} = \frac{\text{" + T("PIB nominal") + r"}}{\text{" + T("déflateur") + r"}} \times 100",
                                   text=f"{T('PIB réel')} = {T('PIB nominal')} / {T('déflateur')} × 100"))
        res.add(T("Produit intérieur brut réel"), item(latex=rf"\frac{{{tex(N)}}}{{{tex(D)}}} \times 100 {_exact(Y)[0]}", text=f"{txt(N)} / {txt(D)} × 100 {_exact(Y)[1]}"), primary=True)
        res.add(T("Lecture"), note(T("Un déflateur de %(d)s signifie des prix %(s)s de %(p)s %% par rapport à l'année de base.", d=txt(D),
                                     s=T("supérieurs") if D >= 100 else T("inférieurs"), p=_num(abs(D - 100))[1])))
        return True
    if nom and real and not defl:
        N = _rat(nom.group(1))
        R = _rat(real.group(1) or real.group(2))
        if R == 0:
            raise ParseError(T("Le PIB réel ne peut pas être nul."))
        D = N / R * 100
        res.interpretation(rf"\text{{{T('déflateur')}}}\colon\; \text{{{T('PIB nominal')}}} = {tex(N)},\ \text{{{T('PIB réel')}}} = {tex(R)}",
                           f"{T('déflateur')}{colon()}{T('PIB nominal')} = {txt(N)}, {T('PIB réel')} = {txt(R)}")
        res.add(T("Déflateur du PIB"), item(latex=rf"\frac{{{tex(N)}}}{{{tex(R)}}} \times 100 {_exact(D)[0]}", text=f"{txt(N)} / {txt(R)} × 100 {_exact(D)[1]}"),
                primary=True)
        return True
    if re.search(r"\d", low):
        raise ParseError(T("Donnez le PIB nominal et le déflateur, par ex. « PIB réel nominal 1100, déflateur 110 »."))
    res.interpretation(_txtlabel(T("PIB réel")), T("PIB réel"))
    res.add(T("Formule"), item(latex=r"\text{" + T("PIB réel") + r"} = \frac{\text{" + T("PIB nominal") + r"}}{\text{" + T("déflateur") + r"}} \times 100",
                               text=f"{T('PIB réel')} = {T('PIB nominal')} / {T('déflateur')} × 100"), primary=True)
    return True


def handle_economics(q, res):
    low = q.lower().replace("’", "'")
    if not re.search(r"[eé]lasticit|elasticity|[eé]quilibre|equilibrium|surplus|marginal|co[uû]ts?\s+moyen|average\s+cost|profit|b[eé]n[eé]fice|"
                     r"cobb|utilit|gini|herfindahl|\bhhi\b|concentration|laspeyres|paasche|fisher|r[eé]el|real|multiplica|multiplier|"
                     r"pib|gdp|d[eé]flateur|deflator|offre|supply|point\s+mort|rentabilit|break[- ]even", low):
        return False
    return bool(_explanations(q, low, res) or _elasticity(q, low, res) or _equilibrium(q, low, res) or _surplus(q, low, res)
                or _profit(q, low, res) or _marginal(q, low, res) or _cobb_douglas(q, low, res) or _gini(q, low, res)
                or _hhi(q, low, res) or _price_index(q, low, res) or _fisher_rate(q, low, res) or _multiplier(q, low, res)
                or _real_gdp(q, low, res))
