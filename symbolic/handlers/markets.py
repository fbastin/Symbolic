"""Market finance: bond price, yield to maturity and duration, Black-Scholes and put-call parity, CAPM, two-asset
portfolios, Sharpe ratio, perpetuities, the Gordon model and the weighted average cost of capital."""

from __future__ import annotations

import math
import re

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note
from .everyday import _YEARS, _cur, _fmt_money, _money_t, _years

_NUM = r"(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)"


def _value(text, names, rate=False):
    """The number after one of the names (« coupon 5 % », « r = 0.05 », « σ = 20 % »), as a float; percentages (and,
    with rate=True, bare numbers ≥ 1) are turned into fractions. Returns (value, match) or (None, None)."""
    m = re.search(rf"(?:{names})\s*(?:=|:|de\s+|d'|of\s+|du\s+|at\s+|is\s+)?\s*{_NUM}\s*(%|pour\s*cent|percent)?", text, re.I)
    if not m:
        return None, None
    v = float(m.group(1))
    if m.group(2) or (rate and abs(v) >= 1):
        v /= 100
    return v, m


def _pct(v, digits=4):
    """0.05678 -> « 5,678 % » (French) or « 5.678 % »; LaTeX with _pct_tex."""
    s = f"{v * 100:.{digits}g}"
    return (s.replace(".", ",") if pick("fr", "en") == "fr" else s) + " %"


def _pct_tex(v, digits=4):
    s = f"{v * 100:.{digits}g}"
    return (s.replace(".", "{,}") if pick("fr", "en") == "fr" else s) + r"\,\%"


def _dec(v, digits=4):
    s = f"{v:.{digits}g}"
    return s.replace(".", ",") if pick("fr", "en") == "fr" else s


def _dec_tex(v, digits=4):
    s = f"{v:.{digits}g}"
    if "e" in s:
        mant, exp = s.split("e")
        s = rf"{mant} \times 10^{{{int(exp)}}}"
    return s.replace(".", "{,}") if pick("fr", "en") == "fr" else s


def _ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _strip(text, m):
    return text[:m.start()] + " " + text[m.end():] if m else text


def _bond_flows(face, coupon, years, freq):
    n = int(round(years * freq))
    if not 1 <= n <= 1200:
        raise ParseError(T("Durée non prise en charge."))
    c = face * coupon / freq
    return [(k / freq, c + (face if k == n else 0)) for k in range(1, n + 1)]


def _price(flows, y, freq):
    return sum(cf / (1 + y / freq) ** (t * freq) for t, cf in flows)


def _bond_inputs(t):
    """(face, coupon rate, years, payments per year, text left) of a bond described in words."""
    freq = 2 if re.search(r"semestriel|semi-?annual|twice\s+a\s+year|tous\s+les\s+six\s+mois", t, re.I) else \
        4 if re.search(r"trimestriel|quarterly", t, re.I) else 1
    coupon, mc = _value(t, r"taux\s+(?:de\s+|du\s+)?coupon|taux\s+nominal|coupon\s+rate|coupons?", rate=True)
    rest = _strip(t, mc)
    face, mf = _value(rest, r"valeur\s+nominale|nominal|face\s+value|face|par\s+value|valeur\s+de\s+remboursement|principal")
    rest = _strip(rest, mf)
    years = re.search(_YEARS, rest, re.I)
    if coupon is None or years is None:
        raise ParseError(T("Donnez le taux du coupon et la durée, par ex. « prix d'une obligation de nominal 1000, coupon 5 %, 10 ans, taux 6 % »."))
    rest = rest[:years.start()] + " " + rest[years.end():]
    return (face if face else 100.0), coupon, float(_years(years)), freq, rest, face is None


def _bond_interp(res, face, coupon, years, freq, extra):
    parts = [f"{T('nominal')} {_fmt_money(face)}", f"{T('coupon')} {_pct(coupon)}", T("%(n)s ans", n=_dec(years))] + extra
    if freq > 1:
        parts.append(T("%(k)s coupons par an", k=freq))
    res.interpretation(r"\text{" + T("obligation") + r"}\colon\ " + r",\ ".join(r"\text{" + p.replace("%", r"\%") + "}" for p in parts),
                       T("obligation") + colon() + ", ".join(parts))


def _duration_pods(res, flows, y, freq, price):
    pv = [(t, cf, cf / (1 + y / freq) ** (t * freq)) for t, cf in flows]
    mac = sum(t * v for t, _, v in pv) / price
    mod = mac / (1 + y / freq)
    conv = sum(t * (t + 1 / freq) * v for t, _, v in pv) / (price * (1 + y / freq) ** 2)
    yrs = pick("ans", "years")
    items = [item(latex=rf"D = \frac{{\sum_k t_k\,\frac{{F_k}}{{(1 + y)^{{t_k}}}}}}{{P}} \approx {_dec_tex(mac)}\ \text{{{yrs}}}",
                  text=f"D ≈ {_dec(mac)} {yrs}", caption=T("duration de Macaulay")),
             item(latex=rf"D^* = \frac{{D}}{{1 + y}} \approx {_dec_tex(mod)}", text=f"D* ≈ {_dec(mod)}", caption=T("duration modifiée (sensibilité)")),
             item(latex=rf"\mathcal{{C}} \approx {_dec_tex(conv)}", text=f"C ≈ {_dec(conv)}", caption=T("convexité"))]
    return pv, mac, mod, items


def _flows_table(pv, cents=True):
    shown = pv if len(pv) <= 12 else pv[:5] + pv[-5:]
    head = r"t & F_t & \frac{F_t}{(1+y)^t} & t\,\frac{F_t}{(1+y)^t} \\ \hline "
    rows = []
    for k, (t, cf, v) in enumerate(shown):
        if len(pv) > 12 and k == 5:
            rows.append(r"\vdots & \vdots & \vdots & \vdots")
        rows.append(f"{_dec_tex(t)} & {_fmt_money(cf, True, cents)} & {_fmt_money(v, True, cents)} & {_fmt_money(t * v, True, cents)}")
    return r"\begin{array}{r|r|r|r}" + head + r" \\ ".join(rows) + r"\end{array}"


def handle_market_finance(q, res):
    t = q.strip().rstrip(" ?.")
    low = t.lower().replace("’", "'")
    cur = _cur(t)
    bondish = re.search(r"obligation|\bbonds?\b", low) or (re.search(r"\bcoupons?\b", low) and re.search(_YEARS, t, re.I)
                                                            and not re.search(r"r[eé]duction|remise|discount\s+coupon|promo", low))
    # ---- yield to maturity
    if bondish and re.search(r"rendement\s+(?:à|a)\s+l'[eé]ch[eé]ance|taux\s+(?:de\s+rendement\s+)?actuariel|yield\s+to\s+maturity|\bytm\b", low):
        face, coupon, years, freq, rest, _ = _bond_inputs(t)
        price, mp = _value(rest, r"prix|price|cours|cote|valeur\s+de\s+march[eé]|market\s+value|vaut|trades?\s+at|sells?\s+for")
        if price is None or price <= 0:
            raise ParseError(T("Donnez le prix de l'obligation, par ex. « rendement à l'échéance d'une obligation de prix 950, coupon 5 %, nominal 1000, 10 ans »."))
        flows = _bond_flows(face, coupon, years, freq)
        lo, hi = -0.9 * freq, 5.0
        if (_price(flows, lo, freq) - price) * (_price(flows, hi, freq) - price) > 0:
            raise ParseError(T("Pas de rendement à l'échéance pour ce prix."))
        for _ in range(200):
            mid = (lo + hi) / 2
            if (_price(flows, mid, freq) - price) > 0:
                lo = mid
            else:
                hi = mid
        y = (lo + hi) / 2
        _bond_interp(res, face, coupon, years, freq, [f"{T('prix')} {_fmt_money(price)}"])
        res.add(T("Équation"), item(latex=r"P = \sum_{k=1}^{n} \frac{C}{(1 + y)^k} + \frac{F}{(1 + y)^n}", text="P = Σ C/(1 + y)^k + F/(1 + y)^n",
                                    caption=T("y est le taux qui égale la valeur actuelle des flux au prix")))
        res.add(T("Rendement à l'échéance"), item(latex=rf"y \approx {_pct_tex(y)}", text=f"y ≈ {_pct(y)}",
                                                  caption=T("taux annuel") if freq == 1 else T("taux annuel nominal (%(k)s périodes par an)", k=freq)), primary=True)
        C = face * coupon
        approx = (C + (face - price) / years) / ((face + price) / 2)
        res.add(T("Vérification"), [item(latex=rf"y \approx \frac{{C + (F - P)/n}}{{(F + P)/2}} = {_pct_tex(approx)}", text=f"y ≈ (C + (F − P)/n) / ((F + P)/2) = {_pct(approx)}",
                                         caption=T("formule approchée")),
                                    item(latex=rf"\frac{{C}}{{P}} \approx {_pct_tex(C / price)}", text=f"C/P ≈ {_pct(C / price)}", caption=T("rendement courant"))])
        res.add(T("Remarque"), note(T("Prix sous le nominal : le rendement dépasse le taux du coupon.") if price < face else
                                    T("Prix au-dessus du nominal : le rendement est inférieur au taux du coupon.") if price > face else
                                    T("Prix égal au nominal : le rendement égale le taux du coupon.")))
        return True
    # ---- duration
    if bondish and re.search(r"\bduration\b|dur[eé]e\s+de\s+macaulay|sensibilit[eé]|convexit", low):
        face, coupon, years, freq, rest, default_face = _bond_inputs(t)
        y, _ = _value(rest, r"taux\s+(?:du\s+march[eé]|d'actualisation|de\s+rendement)|rendement|yield|ytm|market\s+rate|discount\s+rate|taux|rate|at|à")
        if y is None:
            raise ParseError(T("Donnez le taux de rendement, par ex. « duration d'une obligation coupon 5 %, 3 ans, taux 4 % »."))
        flows = _bond_flows(face, coupon, years, freq)
        price = _price(flows, y, freq)
        _bond_interp(res, face, coupon, years, freq, [f"{T('taux')} {_pct(y)}"])
        pv, mac, mod, items = _duration_pods(res, flows, y, freq, price)
        res.add(T("Duration"), items[0], primary=True)
        res.add(T("Sensibilité"), items[1:] + [note(T("Une hausse des taux d'un point fait baisser le prix d'environ %(p)s.", p=_pct(mod / 100, 3)))])
        table = item(latex=_flows_table(pv), text=pick(" ; ", "; ").join(f"t = {_dec(tt)}{colon()}{_fmt_money(v)}" for tt, _, v in pv[:12]))
        table["narrow"] = _flows_table(pv, False)
        res.add(T("Flux actualisés"), table)
        res.add(T("Prix"), item(latex=rf"P \approx {_money_t(price, cur, True)}", text=f"P ≈ {_money_t(price, cur)}",
                                caption=T("pour un nominal de 100") if default_face else None))
        return True
    # ---- bond price
    if bondish and re.search(r"\bprix\b|\bprice\b|\bvaleur\b|\bvalue\b|\bcours\b|\bvaut\b|\bworth\b", low) \
            and not re.search(r"parit[eé]|black|option", low):
        face, coupon, years, freq, rest, default_face = _bond_inputs(t)
        y, _ = _value(rest, r"taux\s+(?:du\s+march[eé]|d'actualisation|de\s+rendement)|rendement|yield|ytm|market\s+rate|discount\s+rate|taux|rate|at|à")
        if y is None:
            raise ParseError(T("Donnez le taux de rendement du marché, par ex. « prix d'une obligation de nominal 1000, coupon 5 %, 10 ans, taux 6 % »."))
        flows = _bond_flows(face, coupon, years, freq)
        price = _price(flows, y, freq)
        n, i, c = len(flows), y / freq, face * coupon / freq
        pv_c = sum(c / (1 + i) ** k for k in range(1, n + 1))
        pv_f = face / (1 + i) ** n
        _bond_interp(res, face, coupon, years, freq, [f"{T('taux')} {_pct(y)}"])
        res.add(T("Formule"), item(latex=r"P = \sum_{k=1}^{n} \frac{C}{(1 + y)^k} + \frac{F}{(1 + y)^n} = C\,\frac{1 - (1 + y)^{-n}}{y} + F\,(1 + y)^{-n}",
                                   text="P = Σ C/(1 + y)^k + F/(1 + y)^n = C (1 − (1 + y)^−n)/y + F (1 + y)^−n"))
        res.add(T("Prix"), item(latex=rf"P \approx {_money_t(price, cur, True)}", text=f"P ≈ {_money_t(price, cur)}",
                                caption=T("pour un nominal de 100") if default_face else None), primary=True)
        res.add(T("Détail"), [item(latex=rf"C = {_fmt_money(c, True)}", text=f"C = {_fmt_money(c)}", caption=T("coupon par période")),
                              item(latex=rf"\approx {_fmt_money(pv_c, True)}", text=f"≈ {_fmt_money(pv_c)}", caption=T("valeur actuelle des coupons")),
                              item(latex=rf"\approx {_fmt_money(pv_f, True)}", text=f"≈ {_fmt_money(pv_f)}", caption=T("valeur actuelle du nominal"))])
        _, mac, mod, items = _duration_pods(res, flows, y, freq, price)
        res.add(T("Duration"), items[:2])
        res.add(T("Remarque"), note(T("Taux du marché au-dessus du coupon : l'obligation cote sous le pair (décote).") if y > coupon else
                                    T("Taux du marché sous le coupon : l'obligation cote au-dessus du pair (prime).") if y < coupon else
                                    T("Taux du marché égal au coupon : l'obligation cote au pair.")))
        return True
    # ---- put-call parity
    if re.search(r"parit[eé]\s+(?:call[- ]put|put[- ]call)|(?:put[- ]call|call[- ]put)\s+parity", low):
        S, _ = _value(t, r"\bS\s*_?0?|spot|sous-jacent|underlying|cours")
        K, _ = _value(t, r"\bK|strike|prix\s+d'exercice|exercise\s+price")
        r, _ = _value(t, r"\br|taux|rate", rate=True)
        T_, _ = _value(t, r"\bT|maturit[eé]|[eé]ch[eé]ance|maturity")
        C, _ = _value(t, r"\bC|call")
        P, _ = _value(t, r"\bP|put")
        if None in (S, K, r, T_) or (C is None) == (P is None):
            raise ParseError(T("Donnez S, K, r, T et le prix du call (C) ou du put (P), par ex. « parité call-put C = 10, S = 100, K = 100, r = 5 %, T = 1 »."))
        disc = K * math.exp(-r * T_)
        res.interpretation(rf"S = {_dec_tex(S, 6)},\ K = {_dec_tex(K, 6)},\ r = {_pct_tex(r)},\ T = {_dec_tex(T_)}"
                           + (rf",\ C = {_dec_tex(C, 6)}" if C is not None else rf",\ P = {_dec_tex(P, 6)}"),
                           f"S = {_dec(S, 6)}, K = {_dec(K, 6)}, r = {_pct(r)}, T = {_dec(T_)}" + (f", C = {_dec(C, 6)}" if C is not None else f", P = {_dec(P, 6)}"))
        res.add(T("Formule"), item(latex=r"C - P = S - K\,e^{-rT}", text="C − P = S − K e^(−rT)", caption=T("options européennes, sans dividende")))
        if C is not None:
            P = C - S + disc
            res.add(T("Prix du put"), item(latex=rf"P = C - S + K e^{{-rT}} \approx {_dec_tex(P, 6)}", text=f"P = C − S + K e^(−rT) ≈ {_dec(P, 6)}"), primary=True)
        else:
            C = P + S - disc
            res.add(T("Prix du call"), item(latex=rf"C = P + S - K e^{{-rT}} \approx {_dec_tex(C, 6)}", text=f"C = P + S − K e^(−rT) ≈ {_dec(C, 6)}"), primary=True)
        res.add(T("Détail"), item(latex=rf"K e^{{-rT}} \approx {_dec_tex(disc, 6)}", text=f"K e^(−rT) ≈ {_dec(disc, 6)}", caption=T("prix d'exercice actualisé")))
        if C < 0 or P < 0:
            res.add(T("Remarque"), note(T("Un prix négatif signale des données incohérentes (arbitrage possible).")))
        return True
    # ---- Black-Scholes
    if re.search(r"black[- ]?scholes|\bbs\s+(?:call|put)|option\s+(?:d'achat|de\s+vente)\s+europ|european\s+(?:call|put)", low):
        S, _ = _value(t, r"\bS\s*_?0?|spot|sous-jacent|underlying|cours")
        K, _ = _value(t, r"\bK|strike|prix\s+d'exercice|exercise\s+price")
        r, _ = _value(t, r"\br|taux\s+sans\s+risque|risk[- ]free(?:\s+rate)?|taux|rate", rate=True)
        sig, _ = _value(t, r"σ|sigma|volatilit[eé]|volatility|\bvol", rate=True)
        T_, _ = _value(t, r"\bT|maturit[eé]|[eé]ch[eé]ance|maturity|expiry")
        if T_ is None:
            my = re.search(_YEARS, t, re.I)
            T_ = float(_years(my)) if my else None
        qd, _ = _value(t, r"\bq|dividend(?:e)?(?:\s+yield)?|taux\s+de\s+dividende", rate=True)
        qd = qd or 0.0
        if None in (S, K, r, sig, T_) or S <= 0 or K <= 0 or sig <= 0 or T_ <= 0:
            raise ParseError(T("Donnez S, K, r, σ et T, par ex. « formule de Black-Scholes S = 100, K = 100, r = 5 %, σ = 20 %, T = 1 »."))
        st = sig * math.sqrt(T_)
        d1 = (math.log(S / K) + (r - qd + sig ** 2 / 2) * T_) / st
        d2 = d1 - st
        call = S * math.exp(-qd * T_) * _ncdf(d1) - K * math.exp(-r * T_) * _ncdf(d2)
        put = K * math.exp(-r * T_) * _ncdf(-d2) - S * math.exp(-qd * T_) * _ncdf(-d1)
        res.interpretation(rf"S = {_dec_tex(S, 6)},\ K = {_dec_tex(K, 6)},\ r = {_pct_tex(r)},\ \sigma = {_pct_tex(sig)},\ T = {_dec_tex(T_)}"
                           + (rf",\ q = {_pct_tex(qd)}" if qd else ""),
                           f"S = {_dec(S, 6)}, K = {_dec(K, 6)}, r = {_pct(r)}, σ = {_pct(sig)}, T = {_dec(T_)}" + (f", q = {_pct(qd)}" if qd else ""))
        res.add(T("Formule"), [item(latex=r"C = S\,N(d_1) - K e^{-rT} N(d_2),\quad P = K e^{-rT} N(-d_2) - S\,N(-d_1)" if not qd else
                                    r"C = S e^{-qT} N(d_1) - K e^{-rT} N(d_2),\quad P = K e^{-rT} N(-d_2) - S e^{-qT} N(-d_1)",
                                    text="C = S N(d1) − K e^(−rT) N(d2), P = K e^(−rT) N(−d2) − S N(−d1)"),
                               item(latex=r"d_1 = \frac{\ln(S/K) + (r" + (" - q" if qd else "") + r" + \sigma^2/2)\,T}{\sigma\sqrt{T}},\quad d_2 = d_1 - \sigma\sqrt{T}",
                                    text="d1 = (ln(S/K) + (r + σ²/2) T) / (σ √T), d2 = d1 − σ √T")])
        put_first = re.search(r"\bput\b|option\s+de\s+vente", low) and not re.search(r"\bcall\b|option\s+d'achat", low)
        c_item = item(latex=rf"C \approx {_dec_tex(call, 6)}", text=f"C ≈ {_dec(call, 6)}")
        p_item = item(latex=rf"P \approx {_dec_tex(put, 6)}", text=f"P ≈ {_dec(put, 6)}")
        res.add(T("Prix du put") if put_first else T("Prix du call"), p_item if put_first else c_item, primary=True)
        res.add(T("Prix du call") if put_first else T("Prix du put"), c_item if put_first else p_item)
        res.add(T("Détail"), [item(latex=rf"d_1 \approx {_dec_tex(d1, 5)},\quad d_2 \approx {_dec_tex(d2, 5)}", text=f"d1 ≈ {_dec(d1, 5)}, d2 ≈ {_dec(d2, 5)}"),
                              item(latex=rf"N(d_1) \approx {_dec_tex(_ncdf(d1), 5)},\quad N(d_2) \approx {_dec_tex(_ncdf(d2), 5)}",
                                   text=f"N(d1) ≈ {_dec(_ncdf(d1), 5)}, N(d2) ≈ {_dec(_ncdf(d2), 5)}")])
        dc = math.exp(-qd * T_) * _ncdf(d1)
        gamma = math.exp(-qd * T_) * math.exp(-d1 ** 2 / 2) / math.sqrt(2 * math.pi) / (S * st)
        vega = S * math.exp(-qd * T_) * math.exp(-d1 ** 2 / 2) / math.sqrt(2 * math.pi) * math.sqrt(T_)
        res.add(T("Grecques"), [item(latex=rf"\Delta_C \approx {_dec_tex(dc, 4)},\quad \Delta_P \approx {_dec_tex(dc - math.exp(-qd * T_), 4)}",
                                     text=f"ΔC ≈ {_dec(dc, 4)}, ΔP ≈ {_dec(dc - math.exp(-qd * T_), 4)}", caption=T("delta")),
                                item(latex=rf"\Gamma \approx {_dec_tex(gamma, 4)},\quad \nu \approx {_dec_tex(vega, 4)}",
                                     text=f"Γ ≈ {_dec(gamma, 4)}, ν ≈ {_dec(vega, 4)}", caption=T("gamma et vega (par unité de volatilité)"))])
        res.add(T("Hypothèses"), note(T("Option européenne, taux et volatilité constants, rendements log-normaux ; N est la fonction de répartition de la loi normale centrée réduite.")))
        return True
    # ---- CAPM
    if re.search(r"\bcapm\b|\bmedaf\b|mod[eè]le\s+d'[eé]valuation\s+des\s+actifs\s+financiers|capital\s+asset\s+pricing", low):
        rf, mrf = _value(t, r"taux\s+sans\s+risque|sans\s+risque|risk[- ]free(?:\s+rate)?|\br_?f", rate=True)
        rest = _strip(t, mrf)
        beta, mb = _value(rest, r"b[eê]ta|β")
        rest = _strip(rest, mb)
        rm, _ = _value(rest, r"rendement\s+(?:attendu\s+|esp[eé]r[eé]\s+)?du\s+march[eé]|march[eé]|market(?:\s+return)?|\br_?m", rate=True)
        if None in (rf, beta, rm):
            raise ParseError(T("Donnez le taux sans risque, le bêta et le rendement du marché, par ex. « CAPM taux sans risque 2 %, bêta 1,2, rendement du marché 8 % »."))
        er = rf + beta * (rm - rf)
        res.interpretation(rf"r_f = {_pct_tex(rf)},\ \beta = {_dec_tex(beta)},\ E(R_m) = {_pct_tex(rm)}", f"rf = {_pct(rf)}, β = {_dec(beta)}, E(Rm) = {_pct(rm)}")
        res.add(T("Formule"), item(latex=r"E(R_i) = r_f + \beta_i\,\big(E(R_m) - r_f\big)", text="E(Ri) = rf + βi (E(Rm) − rf)"))
        res.add(T("Rendement attendu"), item(latex=rf"E(R) = {_pct_tex(rf)} + {_dec_tex(beta)} \times {_pct_tex(rm - rf)} = {_pct_tex(er)}",
                                             text=f"E(R) = {_pct(rf)} + {_dec(beta)} × {_pct(rm - rf)} = {_pct(er)}"), primary=True)
        res.add(T("Primes de risque"), [item(latex=rf"E(R_m) - r_f = {_pct_tex(rm - rf)}", text=f"E(Rm) − rf = {_pct(rm - rf)}", caption=T("prime de risque du marché")),
                                        item(latex=rf"\beta\,(E(R_m) - r_f) = {_pct_tex(er - rf)}", text=f"β (E(Rm) − rf) = {_pct(er - rf)}", caption=T("prime de l'actif"))])
        res.add(T("Lecture du bêta"), note(T("β > 1 : l'actif amplifie les mouvements du marché.") if beta > 1 else
                                                  T("β < 1 : l'actif varie moins que le marché.") if beta < 1 else T("β = 1 : l'actif suit le marché.")))
        return True
    # ---- Sharpe ratio
    if re.search(r"\bsharpe\b", low):
        rf, mrf = _value(t, r"taux\s+sans\s+risque|sans\s+risque|risk[- ]free(?:\s+rate)?|\br_?f", rate=True)
        rest = _strip(t, mrf)
        sig, ms = _value(rest, r"volatilit[eé]|volatility|σ|sigma|[eé]cart[- ]type|\bsd\b|standard\s+deviation|risque|risk", rate=True)
        rest = _strip(rest, ms)
        rp, _ = _value(rest, r"rendement|return|\br_?p", rate=True)
        if None in (rf, sig, rp) or sig <= 0:
            raise ParseError(T("Donnez le rendement, le taux sans risque et la volatilité, par ex. « ratio de Sharpe rendement 10 %, sans risque 2 %, volatilité 15 % »."))
        s = (rp - rf) / sig
        res.interpretation(rf"R_p = {_pct_tex(rp)},\ r_f = {_pct_tex(rf)},\ \sigma_p = {_pct_tex(sig)}", f"Rp = {_pct(rp)}, rf = {_pct(rf)}, σp = {_pct(sig)}")
        res.add(T("Formule"), item(latex=r"S = \frac{R_p - r_f}{\sigma_p}", text="S = (Rp − rf) / σp"))
        res.add(T("Ratio de Sharpe"), item(latex=rf"S = \frac{{{_pct_tex(rp)} - {_pct_tex(rf)}}}{{{_pct_tex(sig)}}} \approx {_dec_tex(s)}",
                                           text=f"S = ({_pct(rp)} − {_pct(rf)}) / {_pct(sig)} ≈ {_dec(s)}"), primary=True)
        res.add(T("Lecture"), note(T("Rendement excédentaire par unité de risque : au-delà de 1, le couple rendement-risque est généralement jugé bon.")))
        return True
    # ---- two-asset portfolio
    if re.search(r"portefeuille|portfolio", low) and re.search(r"variance|volatilit|risque|\brisk\b|[eé]cart[- ]type|\bsd\b|σ|standard\s+deviation", low):
        sig_re = r"(?:σ\s*_?\w?|sigma|\bsd\b|[eé]cart[- ]type|volatilit[eé]|volatility|\bvol\b|standard\s+deviation)\s*(?:=|:|de\s+|of\s+)?\s*" + _NUM + r"\s*(%)?"
        sigs, spans = [], []
        for m in re.finditer(sig_re, t, re.I):
            v = float(m.group(1))
            sigs.append(v / 100 if m.group(2) or v >= 1 else v)
            spans.append(m.span())
        mr = re.search(r"(?:corr[eé]lation|ρ|rho)\s*(?:=|:|de\s+|of\s+)?\s*(-?\d+(?:\.\d+)?)", t, re.I)
        rest = t
        for a, b in sorted(spans + ([mr.span()] if mr else []), reverse=True):
            rest = rest[:a] + " " + rest[b:]
        mrets = list(re.finditer(r"(?:rendement|return|E\(R\w*\))\s*(?:=|:|de\s+|of\s+)?\s*" + _NUM + r"\s*%", rest, re.I))
        rets = [float(m.group(1)) / 100 for m in mrets]
        for m in reversed(mrets):
            rest = rest[:m.start()] + " " + rest[m.end():]
        weights = [float(v) / 100 for v in re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)\s*%", rest)]
        if len(weights) == 1:
            weights.append(1 - weights[0])
        if len(sigs) != 2 or not mr or len(weights) != 2:
            raise ParseError(T("Donnez les deux poids, les deux écarts-types et la corrélation, par ex. « variance d'un portefeuille 60 % A σ = 10 %, 40 % B σ = 20 %, corrélation 0,3 »."))
        (w1, w2), (s1, s2), rho = weights, sigs, float(mr.group(1))
        if abs(w1 + w2 - 1) > 1e-9 or not -1 <= rho <= 1:
            raise ParseError(T("Les poids doivent totaliser 100 % et la corrélation être entre −1 et 1."))
        var = w1 ** 2 * s1 ** 2 + w2 ** 2 * s2 ** 2 + 2 * w1 * w2 * rho * s1 * s2
        res.interpretation(rf"w_1 = {_pct_tex(w1)},\ \sigma_1 = {_pct_tex(s1)},\ w_2 = {_pct_tex(w2)},\ \sigma_2 = {_pct_tex(s2)},\ \rho = {_dec_tex(rho)}",
                           f"w1 = {_pct(w1)}, σ1 = {_pct(s1)}, w2 = {_pct(w2)}, σ2 = {_pct(s2)}, ρ = {_dec(rho)}")
        res.add(T("Formule"), item(latex=r"\sigma_p^2 = w_1^2 \sigma_1^2 + w_2^2 \sigma_2^2 + 2\,w_1 w_2\,\rho\,\sigma_1 \sigma_2",
                                   text="σp² = w1² σ1² + w2² σ2² + 2 w1 w2 ρ σ1 σ2"))
        res.add(T("Variance du portefeuille"), item(latex=rf"\sigma_p^2 \approx {_dec_tex(var, 6)}", text=f"σp² ≈ {_dec(var, 6)}"), primary=True)
        avg = w1 * s1 + w2 * s2
        res.add(T("Volatilité du portefeuille"), [item(latex=rf"\sigma_p \approx {_pct_tex(math.sqrt(var))}", text=f"σp ≈ {_pct(math.sqrt(var))}"),
                                                  note(T("Diversification : %(p)s contre %(a)s pour la moyenne pondérée des volatilités.", p=_pct(math.sqrt(var)), a=_pct(avg)))
                                                  if rho < 1 else note(T("Corrélation de 1 : aucun gain de diversification."))])
        if len(rets) == 2:
            er = w1 * rets[0] + w2 * rets[1]
            res.add(T("Rendement attendu"), item(latex=rf"E(R_p) = w_1 E(R_1) + w_2 E(R_2) = {_pct_tex(er)}", text=f"E(Rp) = {_pct(er)}"))
        return True
    # ---- perpetuities and the Gordon model
    gordon = re.search(r"gordon|shapiro|dividend\s+discount|\bddm\b|actualisation\s+des\s+dividendes", low)
    if gordon or re.search(r"perp[eé]tu|perpetuit", low):
        g, mg = _value(t, r"croissance|taux\s+de\s+croissance|growth(?:\s+rate)?|\bg", rate=True)
        rest = _strip(t, mg)
        r, mr = _value(rest, r"taux\s+(?:d'actualisation|exig[eé]|de\s+rendement\s+exig[eé])|rendement\s+exig[eé]|required\s+return|discount\s+rate|co[uû]t\s+des\s+fonds\s+propres|cost\s+of\s+equity|taux|rate|\br|à|at", rate=True)
        rest = _strip(rest, mr)
        if gordon:
            D, md = _value(rest, r"dividendes?|dividends?|\bD_?[01]?")
        else:
            md = re.search(r"(?<![\w.%])(\d+(?:\.\d+)?)(?!\s*%)(?![\d.])", rest)
            D = float(md.group(1)) if md else None
        growing = g is not None
        if D is None or r is None:
            raise ParseError(T("Donnez le flux et le taux, par ex. « valeur d'une rente perpétuelle de 100 € à 5 % »."))
        if growing and r <= g:
            raise ParseError(T("Le taux d'actualisation doit dépasser le taux de croissance."))
        if r <= 0:
            raise ParseError(T("Le taux d'actualisation doit être positif."))
        d0 = gordon and re.search(r"dernier|vers[eé]|actuel|last|just\s+paid|current|\bD_?0\b", low)
        D1 = D * (1 + g) if (d0 and growing) else D
        V = D1 / (r - (g or 0))
        if gordon:
            res.interpretation(rf"D_1 = {_dec_tex(D1, 6)},\ g = {_pct_tex(g or 0)},\ r = {_pct_tex(r)}", f"D1 = {_dec(D1, 6)}, g = {_pct(g or 0)}, r = {_pct(r)}")
            res.add(T("Formule"), item(latex=r"P_0 = \frac{D_1}{r - g}", text="P0 = D1 / (r − g)", caption=T("modèle de Gordon-Shapiro")))
            res.add(T("Valeur de l'action"), item(latex=rf"P_0 = \frac{{{_dec_tex(D1, 6)}}}{{{_dec_tex(r)} - {_dec_tex(g or 0)}}} \approx {_money_t(V, cur, True)}",
                                                  text=f"P0 = {_dec(D1, 6)} / ({_dec(r)} − {_dec(g or 0)}) ≈ {_money_t(V, cur)}"), primary=True)
            notes = [note(T("Dividende de l'an prochain D₁, croissant au taux g pour toujours."))]
            if d0 and growing:
                notes.append(note(T("Dernier dividende versé D₀ = %(d)s, d'où D₁ = D₀ (1 + g) = %(d1)s.", d=_dec(D, 6), d1=_dec(D1, 6))))
            elif growing:
                notes.append(note(T("Si %(d)s est le dernier dividende versé (D₀), P₀ = D₀ (1 + g) / (r − g) ≈ %(v)s.", d=_dec(D, 6), v=_money_t(D * (1 + g) / (r - g), cur))))
            res.add(T("Remarques"), notes)
            return True
        res.interpretation((rf"C = {_money_t(D, cur, True)},\ " + (rf"g = {_pct_tex(g)},\ " if growing else "") + rf"r = {_pct_tex(r)}"),
                           f"C = {_money_t(D, cur)}, " + (f"g = {_pct(g)}, " if growing else "") + f"r = {_pct(r)}")
        res.add(T("Formule"), item(latex=r"V_0 = \frac{C}{r - g}" if growing else r"V_0 = \sum_{k\ge 1} \frac{C}{(1 + r)^k} = \frac{C}{r}",
                                   text="V0 = C / (r − g)" if growing else "V0 = Σ C/(1 + r)^k = C / r"))
        res.add(T("Valeur actuelle"), item(latex=rf"V_0 = \frac{{{_fmt_money(D, True)}}}{{{_dec_tex(r)}" + (rf" - {_dec_tex(g)}" if growing else "")
                                           + rf"}} \approx {_money_t(V, cur, True)}",
                                           text=f"V0 = {_fmt_money(D)} / " + (f"({_dec(r)} − {_dec(g)})" if growing else _dec(r)) + f" ≈ {_money_t(V, cur)}"), primary=True)
        res.add(T("Remarques"), [note(T("Premier versement dans un an (rente à terme échu) ; versé dès aujourd'hui, la valeur augmente de C : %(v)s.",
                                        v=_money_t(V + D, cur)))] + ([note(T("Flux croissant au taux g chaque période."))] if growing else []))
        return True
    # ---- weighted average cost of capital
    if re.search(r"co[uû]t\s+moyen\s+pond[eé]r[eé]\s+du\s+capital|\bcmpc\b|\bwacc\b|weighted\s+average\s+cost\s+of\s+capital", low):
        E, _ = _value(t, r"fonds\s+propres|capitaux\s+propres|equity|\bE")
        D, _ = _value(t, r"dettes?|debt|\bD")
        re_, _ = _value(t, r"co[uû]t\s+des\s+fonds\s+propres|cost\s+of\s+equity|\br_?e|\bk_?e", rate=True)
        rd, _ = _value(t, r"co[uû]t\s+de\s+la\s+dette|cost\s+of\s+debt|\br_?d|\bk_?d", rate=True)
        tax, _ = _value(t, r"imp[oô]t(?:\s+sur\s+les\s+soci[eé]t[eé]s)?|tax(?:\s+rate)?|\bIS\b|\bt\b", rate=True)
        formula = item(latex=r"\mathrm{" + pick("CMPC", "WACC") + r"} = \frac{E}{E + D}\,r_E + \frac{D}{E + D}\,r_D\,(1 - t)",
                       text=pick("CMPC", "WACC") + " = E/(E + D) rE + D/(E + D) rD (1 − t)")
        if None in (E, D, re_, rd):
            res.interpretation(r"\text{" + T("coût moyen pondéré du capital") + "}", T("coût moyen pondéré du capital"))
            res.add(T("Formule"), formula, primary=True)
            res.add(T("Notations"), note(T("E : valeur des fonds propres, D : valeur de la dette, r_E : coût des fonds propres, r_D : coût de la dette avant impôt, t : taux d'impôt sur les sociétés.")))
            res.add(T("Exemple"), note(T("Donnez les données, par ex. « CMPC E = 600, D = 400, coût des fonds propres 10 %, coût de la dette 5 %, impôt 25 % ».")))
            return True
        tax = tax or 0.0
        w = E / (E + D) * re_ + D / (E + D) * rd * (1 - tax)
        res.interpretation(rf"E = {_dec_tex(E, 6)},\ D = {_dec_tex(D, 6)},\ r_E = {_pct_tex(re_)},\ r_D = {_pct_tex(rd)},\ t = {_pct_tex(tax)}",
                           f"E = {_dec(E, 6)}, D = {_dec(D, 6)}, rE = {_pct(re_)}, rD = {_pct(rd)}, t = {_pct(tax)}")
        res.add(T("Formule"), formula)
        res.add(pick("CMPC", "WACC"), item(latex=rf"\mathrm{{{pick('CMPC', 'WACC')}}} \approx {_pct_tex(w)}", text=f"{pick('CMPC', 'WACC')} ≈ {_pct(w)}"), primary=True)
        return True
    return False
