"""Machine learning and data: confusion matrix and its metrics, Shannon entropy, Gini impurity, information gain, cosine similarity,
sigmoid and softmax, k-means (1-D and 2-D), k nearest neighbours, perceptron, cross-entropy, Kullback-Leibler divergence,
Manhattan, Euclidean and Chebyshev distances."""

from __future__ import annotations

import math
import re
import unicodedata
from fractions import Fraction

from ..i18n import T, pick
from ..parsing import ParseError
from .common import colon, item, note


def _plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _g(v, d=6):
    """A float with d significant digits, without a trailing exponent for ordinary sizes."""
    if isinstance(v, Fraction) and v.denominator == 1:
        return str(v.numerator)
    v = float(v)
    if v == int(v) and abs(v) < 1e12:
        return str(int(v))
    s = f"{v:.{d}g}"
    if "e" in s:
        m, e = s.split("e")
        return f"{m} × 10^{int(e)}"
    return s


def _gt(v, d=6):
    s = _g(v, d)
    if "×" in s:
        m, e = s.split(" × 10^")
        return rf"{m} \times 10^{{{e}}}"
    return s


def _frac_tex(fr):
    fr = Fraction(fr)
    if fr.denominator == 1:
        return str(fr.numerator)
    return rf"\frac{{{fr.numerator}}}{{{fr.denominator}}}"


def _num(s):
    s = s.strip()
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        raise ParseError(T("Des nombres sont attendus, par ex. « 0.5, 0.25, 0.25 »."))


def _list_after(t, start):
    """The comma-separated numbers after position start (stops at the first word)."""
    m = re.match(r"\s*[:=]?\s*[\[({]?\s*(-?\d+(?:\.\d+)?(?:/\d+)?(?:\s*[,;]\s*-?\d+(?:\.\d+)?(?:/\d+)?)+)\s*[\])}]?", t[start:])
    if not m:
        return None
    return [_num(v) for v in re.split(r"\s*[,;]\s*", m.group(1))]


def _tuples(t):
    """Every bracketed tuple of numbers: (1, 2, 3) or [1, 2, 3]."""
    out = []
    for m in re.finditer(r"[(\[]\s*(-?\d+(?:\.\d+)?(?:\s*[,;]\s*-?\d+(?:\.\d+)?)*)\s*[)\]]", t):
        out.append(([_num(v) for v in re.split(r"\s*[,;]\s*", m.group(1))], m))
    return out


def _vec_tex(v):
    return r"\left(" + ", ".join(_gt(x) for x in v) + r"\right)"


def _vec_txt(v):
    return "(" + ", ".join(_g(x) for x in v) + ")"


def _array(header, rows, align=None):
    align = align or "c" * len(header)
    return (r"\begin{array}{" + align + "}" + " & ".join(header) + r" \\ \hline " + r" \\ ".join(" & ".join(r) for r in rows) + r"\end{array}")


def _hd(s):
    return rf"\text{{{s}}}"


def _probs(vals, what):
    """Probabilities, or counts turned into frequencies (with a note)."""
    if any(v < 0 for v in vals):
        raise ParseError(T("Les valeurs doivent être positives ou nulles."))
    s = sum(vals)
    if s == 0:
        raise ParseError(T("Les valeurs ne peuvent pas être toutes nulles."))
    if abs(float(s) - 1) < 1e-9:
        return list(vals), None
    if all(v.denominator == 1 for v in vals):
        return [v / s for v in vals], T("Effectifs %(v)s convertis en fréquences (total %(s)s).", v=", ".join(_g(v) for v in vals), s=_g(s))
    raise ParseError(T("Les probabilités de %(w)s doivent avoir une somme égale à 1 (ici %(s)s).", w=what, s=_g(s)))


# ------------------------------------------------------------------------------------------------ confusion matrix

def _confusion(res, t, low):
    def val(*names):
        for n in names:
            m = re.search(r"(?<![A-Za-z])" + n + r"\s*[=:]\s*(\d+)", t)
            if m:
                return int(m.group(1))
        return None
    tp, fp, fn, tn = val("VP", "TP"), val("FP"), val("FN"), val("VN", "TN")
    if None in (tp, fp, fn):
        mm = re.search(r"\[\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]\s*,\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]\s*\]", t)
        if mm:
            tp, fn, fp, tn = (int(x) for x in mm.groups())
        else:
            raise ParseError(T("Donnez les effectifs, par ex. « matrice de confusion VP = 40, FP = 10, FN = 5, VN = 45 »."))
    TPn, TNn = pick("VP", "TP"), pick("VN", "TN")
    rows = []

    def metric(name, num_tex, den_tex, a, b, key):
        if b == 0:
            rows.append((key, item(latex=rf"\text{{{name}}} = \frac{{{num_tex}}}{{{den_tex}}}", text=f"{name}{colon()}{T('non défini (dénominateur nul)')}")))
            return
        v = Fraction(a, b)
        exact = Fraction(_g(v, 4)) == v
        rel = "=" if exact else r"\approx"
        rows.append((key, item(latex=rf"\text{{{name}}} = \frac{{{num_tex}}}{{{den_tex}}} = \frac{{{a}}}{{{b}}} {rel} {_gt(v, 4)}",
                               text=f"{name} = {a}/{b} {'=' if exact else '≈'} {_g(v, 4)}")))
    if tn is not None:
        metric(T("exactitude"), f"{TPn} + {TNn}", r"\text{total}", tp + tn, tp + fp + fn + tn, "acc")
    metric(T("précision"), TPn, f"{TPn} + FP", tp, tp + fp, "prec")
    metric(T("rappel (sensibilité)"), TPn, f"{TPn} + FN", tp, tp + fn, "rec")
    if tn is not None:
        metric(T("spécificité"), TNn, f"{TNn} + FP", tn, tn + fp, "spec")
    if 2 * tp + fp + fn:
        f1 = Fraction(2 * tp, 2 * tp + fp + fn)
        rows.append(("f1", item(latex=rf"F_1 = \frac{{2\,P\,R}}{{P + R}} = \frac{{2\,{TPn}}}{{2\,{TPn} + FP + FN}} = \frac{{{2 * tp}}}{{{2 * tp + fp + fn}}} \approx {_gt(f1, 4)}",
                                text=f"F1 = {2 * tp}/{2 * tp + fp + fn} ≈ {_g(f1, 4)}", caption=T("moyenne harmonique de la précision et du rappel"))))
    asked_prf = re.search(r"precision|rappel|recall|\bf1\b|f[- ]score|f[- ]mesure", low) and not re.search(r"confusion", low)
    res.interpretation(rf"{TPn} = {tp},\ FP = {fp},\ FN = {fn}" + (rf",\ {TNn} = {tn}" if tn is not None else ""),
                       f"{TPn} = {tp}, FP = {fp}, FN = {fn}" + (f", {TNn} = {tn}" if tn is not None else ""))
    na = T("réel")
    pr = T("prédit")
    if tn is not None:
        mat = item(latex=_array(["", _hd(f"{pr} +"), _hd(f"{pr} −")], [[_hd(f"{na} +"), f"{TPn} = {tp}", f"FN = {fn}"], [_hd(f"{na} −"), f"FP = {fp}", f"{TNn} = {tn}"]], "l|cc"),
                   text=f"{na} +{colon()}{TPn} = {tp}, FN = {fn}{pick(' ; ', '; ')}{na} −{colon()}FP = {fp}, {TNn} = {tn}",
                   caption=T("total %(n)s ; lignes = classe réelle, colonnes = classe prédite", n=tp + fp + fn + tn))
        mat["narrow"] = _array(["", r"\hat{+}", r"\hat{-}"], [["+", f"{TPn} = {tp}", f"FN = {fn}"], ["-", f"FP = {fp}", f"{TNn} = {tn}"]], "c|cc")
    if asked_prf:
        res.add(T("Précision, rappel et F1"), [it for k, it in rows if k in ("prec", "rec", "f1")], primary=True)
        others = [it for k, it in rows if k in ("acc", "spec")]
        if tn is not None:
            res.add(T("Matrice de confusion"), mat)
        if others:
            res.add(T("Autres mesures"), others)
    else:
        if tn is None:
            raise ParseError(T("Donnez aussi les vrais négatifs, par ex. « matrice de confusion VP = 40, FP = 10, FN = 5, VN = 45 »."))
        res.add(T("Matrice de confusion"), mat, primary=True)
        res.add(T("Mesures de performance"), [it for _, it in rows])
    res.add(T("Vocabulaire"), note(T("VP : vrais positifs, FP : faux positifs (erreur de type I), FN : faux négatifs (erreur de type II), VN : vrais négatifs. "
                                     "La précision mesure la fiabilité des alertes, le rappel la part des positifs détectés.")))
    return True


# ------------------------------------------------------------------------------------------------ entropy, Gini, information gain

def _entropy_bits(ps):
    return -sum(float(p) * math.log2(float(p)) for p in ps if p > 0)


def _shannon(res, vals):
    ps, conv = _probs(vals, T("la distribution"))
    h = _entropy_bits(ps)
    hn = h * math.log(2)
    res.interpretation(r"H(" + ", ".join(_gt(p) for p in ps) + ")", "H(" + ", ".join(_g(p) for p in ps) + ")")
    res.add(T("Entropie de Shannon"), [item(latex=rf"H = {_gt(h)}\ \text{{bit}}", text=f"H = {_g(h)} bit"),
                                       item(latex=rf"H = {_gt(hn)}\ \text{{nat}}", text=f"H = {_g(hn)} nat", caption=T("avec le logarithme népérien"))], primary=True)
    terms = [p for p in ps if p > 0]
    res.add(T("Calcul"), [item(latex=r"H = -\sum_i p_i \log_2 p_i = " + " ".join(("- " if k == 0 else "- ") + rf"{_gt(p)} \log_2 {_gt(p)}" for k, p in enumerate(terms)) + rf" = {_gt(h)}",
                               text="H = −Σ p log2 p = " + " + ".join(f"{_g(-float(p) * math.log2(float(p)))}" for p in terms) + f" = {_g(h)}")]
            + ([note(conv)] if conv else []))
    n = len(ps)
    res.add(T("Valeurs de référence"), note(T("L'entropie vaut 0 pour une issue certaine et atteint son maximum log2(%(n)s) = %(m)s bit pour %(n)s issues équiprobables.",
                                 n=n, m=_g(math.log2(n)))))
    return True


def _gini_impurity(res, vals):
    ps, conv = _probs(vals, T("la distribution"))
    g = 1 - sum(p * p for p in ps)
    res.interpretation(r"\text{Gini}(" + ", ".join(_gt(p) for p in ps) + ")", "Gini(" + ", ".join(_g(p) for p in ps) + ")")
    res.add(T("Impureté de Gini"), item(latex=rf"G = {_gt(g)}", text=f"G = {_g(g)}"), primary=True)
    res.add(T("Calcul"), [item(latex=r"G = 1 - \sum_i p_i^2 = 1 - (" + " + ".join(rf"{_gt(p)}^2" for p in ps) + rf") = {_gt(g)}",
                               text="G = 1 − Σ p² = 1 − (" + " + ".join(f"{_g(p)}²" for p in ps) + f") = {_g(g)}")]
            + ([note(conv)] if conv else []))
    n = len(ps)
    res.add(T("Valeurs de référence"), note(T("G = 0 pour un nœud pur (une seule classe) ; au plus 1 − 1/%(n)s = %(m)s pour %(n)s classes équilibrées. "
                                 "Utilisée par CART pour choisir les coupures d'un arbre de décision.", n=n, m=_g(1 - Fraction(1, n)))))
    return True


def _info_gain(res, t):
    tups = [v for v, _ in _tuples(t)]
    if len(tups) < 3:
        res.interpretation(_hd(T("gain d'information")), T("gain d'information"))
        res.add(T("Gain d'information"), [item(latex=r"IG(S, A) = H(S) - \sum_{v} \frac{|S_v|}{|S|}\, H(S_v)", text="IG(S, A) = H(S) − Σ |S_v|/|S| H(S_v)"),
                                          item(latex=r"H(S) = -\sum_k p_k \log_2 p_k", text="H(S) = −Σ p_k log2 p_k", caption=T("entropie des classes dans S"))],
                primary=True)
        res.add(T("Explication"), note(T("On mesure la baisse d'entropie obtenue en coupant l'ensemble S selon l'attribut A (valeurs v, sous-ensembles S_v). "
                                         "Un arbre de décision (ID3, C4.5) choisit à chaque nœud l'attribut de plus grand gain.")))
        res.add(T("Exemple"), note(T("Avec des données : « gain d'information de (9, 5) vers (6, 2) et (3, 3) » (effectifs des classes dans le parent puis dans chaque branche).")))
        return True
    parent, kids = tups[0], tups[1:]
    if any(len(k) != len(parent) for k in kids) or any(x < 0 or x.denominator != 1 for k in tups for x in k):
        raise ParseError(T("Donnez des effectifs entiers par classe, par ex. « gain d'information de (9, 5) vers (6, 2) et (3, 3) »."))
    if [sum(c) for c in zip(*kids)] != list(parent):
        raise ParseError(T("Les effectifs des branches doivent avoir pour somme ceux du parent."))
    N = sum(parent)

    def H(c):
        s = sum(c)
        return _entropy_bits([Fraction(x, 1) / s for x in c]) if s else 0.0
    hp = H(parent)
    rem = sum(float(sum(k)) / float(N) * H(k) for k in kids)
    ig = hp - rem
    res.interpretation(rf"IG,\ \text{{{T('parent')}}}\ {_vec_tex(parent)} \to " + r",\ ".join(_vec_tex(k) for k in kids),
                       f"IG, {T('parent')} {_vec_txt(parent)} → " + ", ".join(_vec_txt(k) for k in kids))
    res.add(T("Gain d'information"), item(latex=rf"IG = {_gt(ig, 4)}\ \text{{bit}}", text=f"IG = {_g(ig, 4)} bit"), primary=True)
    rows = [[_hd(T("parent")), _vec_tex(parent), str(sum(parent)), _gt(hp, 4)]] + \
           [[_hd(T("branche %(i)s", i=i + 1)), _vec_tex(k), str(sum(k)), _gt(H(k), 4)] for i, k in enumerate(kids)]
    ent = item(latex=_array([_hd(T("nœud")), _hd(T("effectifs")), _hd(T("total")), "H"], rows, "l|ccc"),
                                  text=pick(" ; ", "; ").join([f"{T('parent')} {_vec_txt(parent)}{colon()}H = {_g(hp, 4)}"]
                                                             + [f"{T('branche %(i)s', i=i + 1)} {_vec_txt(k)}{colon()}H = {_g(H(k), 4)}" for i, k in enumerate(kids)]))
    ent["narrow"] = _array(["", _hd(T("effectifs")), "H"], [[_hd(T("parent")), _vec_tex(parent), _gt(hp, 4)]]
                           + [[str(i + 1), _vec_tex(k), _gt(H(k), 4)] for i, k in enumerate(kids)], "l|cc")
    res.add(T("Entropies"), [ent,
                             item(latex=r"IG = " + _gt(hp, 4) + " - (" + " + ".join(rf"\tfrac{{{sum(k)}}}{{{N}}} \times {_gt(H(k), 4)}" for k in kids) + rf") = {_gt(ig, 4)}",
                                  text=f"IG = {_g(hp, 4)} − (" + " + ".join(f"{sum(k)}/{N} × {_g(H(k), 4)}" for k in kids) + f") = {_g(ig, 4)}")])
    return True


# ------------------------------------------------------------------------------------------------ similarity, activations

def _cosine(res, a, b):
    if len(a) != len(b):
        raise ParseError(T("Les deux vecteurs doivent avoir la même dimension."))
    dot = sum(x * y for x, y in zip(a, b))
    na2, nb2 = sum(x * x for x in a), sum(y * y for y in b)
    if na2 == 0 or nb2 == 0:
        raise ParseError(T("Le vecteur nul n'a pas de direction : similarité non définie."))
    c = float(dot) / math.sqrt(float(na2) * float(nb2))
    c = max(-1.0, min(1.0, c))
    res.interpretation(rf"\cos(\vec u, \vec v),\ \vec u = {_vec_tex(a)},\ \vec v = {_vec_tex(b)}", f"cos(u, v), u = {_vec_txt(a)}, v = {_vec_txt(b)}")
    res.add(T("Similarité cosinus"), item(latex=rf"\cos\theta \approx {_gt(c)}", text=f"cos θ ≈ {_g(c)}"), primary=True)
    res.add(T("Calcul"), [item(latex=r"\vec u \cdot \vec v = " + " + ".join(rf"{_gt(x)} \times {_gt(y)}" for x, y in zip(a, b)) + f" = {_gt(dot)}",
                               text="u · v = " + " + ".join(f"{_g(x)} × {_g(y)}" for x, y in zip(a, b)) + f" = {_g(dot)}"),
                          item(latex=rf"\|\vec u\| = \sqrt{{{_gt(na2)}}},\quad \|\vec v\| = \sqrt{{{_gt(nb2)}}}", text=f"‖u‖ = √{_g(na2)}, ‖v‖ = √{_g(nb2)}"),
                          item(latex=rf"\cos\theta = \frac{{\vec u \cdot \vec v}}{{\|\vec u\|\,\|\vec v\|}} = \frac{{{_gt(dot)}}}{{\sqrt{{{_gt(na2 * nb2)}}}}} \approx {_gt(c)}",
                               text=f"cos θ = {_g(dot)}/√{_g(na2 * nb2)} ≈ {_g(c)}")])
    res.add(T("Angle"), item(latex=rf"\theta \approx {_gt(math.degrees(math.acos(c)), 5)}^\circ", text=f"θ ≈ {_g(math.degrees(math.acos(c)), 5)}°",
                             caption=T("1 : même direction, 0 : orthogonaux, −1 : opposés ; distance cosinus = 1 − cos θ ≈ %(d)s", d=_g(1 - c, 4))))
    return True


def _sigmoid(res, x):
    xf = float(x)
    if abs(xf) > 1e6:
        raise ParseError(T("Valeur trop grande."))
    res.interpretation(rf"\sigma({_gt(x)})", f"σ({_g(x)})")
    if abs(xf) > 700:              # e^(-x) overflows a float: σ is 1 (or 0) to within e^(-|x|)
        import mpmath
        tail = mpmath.exp(-abs(mpmath.mpf(xf)))
        tail_s = mpmath.nstr(tail, 4, min_fixed=0, max_fixed=0).replace("e-", "×10^−")
        side = "1 - " if xf > 0 else ""
        res.add(T("Résultat"), [item(latex=rf"\sigma({_gt(x)}) = \frac{{1}}{{1 + e^{{{-xf:g}}}}} \approx {side}{tail_s.replace('×10^−', r' \times 10^{-') + '}'}",
                                     text=f"σ({_g(x)}) ≈ {side.replace('-', '−')}{tail_s}"),
                                note(T("Arrondi à 1 en virgule flottante : l'écart est bien plus petit que la précision d'un nombre à virgule.") if xf > 0 else
                                     T("Arrondi à 0 en virgule flottante : la valeur est bien plus petite que le plus petit nombre à virgule."))], primary=True)
        return True
    s = 1 / (1 + math.exp(-xf))
    res.add(T("Résultat"), item(latex=rf"\sigma({_gt(x)}) = \frac{{1}}{{1 + e^{{-{_gt(x)}}}}} \approx {_gt(s)}".replace("--", ""),
                                text=f"σ({_g(x)}) = 1/(1 + e^(−{_g(x)})) ≈ {_g(s)}".replace("−-", "")), primary=True)
    res.add(T("Dérivée"), item(latex=rf"\sigma'({_gt(x)}) = \sigma(1 - \sigma) \approx {_gt(s * (1 - s))}", text=f"σ'({_g(x)}) = σ(1 − σ) ≈ {_g(s * (1 - s))}"))
    res.add(T("Propriétés"), note(T("σ(x) = 1/(1 + e^(−x)) va de 0 à 1, σ(0) = 1/2 et σ(−x) = 1 − σ(x) ; on l'utilise pour transformer un score en probabilité "
                                    "(régression logistique, neurones). Réciproque : logit p = ln(p/(1 − p)).")))
    return True


def _sigmoid_def(res):
    res.interpretation(_hd(T("fonction sigmoïde")), T("fonction sigmoïde"))
    res.add(T("Définition"), [item(latex=r"\sigma(x) = \frac{1}{1 + e^{-x}}", text="σ(x) = 1/(1 + e^(−x))"),
                              item(latex=r"\sigma'(x) = \sigma(x)\,\bigl(1 - \sigma(x)\bigr)", text="σ'(x) = σ(x)(1 − σ(x))")], primary=True)
    res.add(T("Propriétés"), note(T("σ(x) = 1/(1 + e^(−x)) va de 0 à 1, σ(0) = 1/2 et σ(−x) = 1 − σ(x) ; on l'utilise pour transformer un score en probabilité "
                                    "(régression logistique, neurones). Réciproque : logit p = ln(p/(1 − p)).")))
    return True


def _softmax(res, z, temp=None):
    if len(z) > 20:
        raise ParseError(T("20 valeurs au plus."))
    tau = float(temp) if temp else 1.0
    m = max(float(v) for v in z)
    ex = [math.exp((float(v) - m) / tau) for v in z]
    s = sum(ex)
    p = [e / s for e in ex]
    raw = [math.exp(float(v) / tau) for v in z] if m / tau < 700 else None
    res.interpretation(r"\operatorname{softmax}(" + ", ".join(_gt(v) for v in z) + ")" + (rf",\ T = {_gt(temp)}" if temp else ""),
                       "softmax(" + ", ".join(_g(v) for v in z) + ")" + (f", T = {_g(temp)}" if temp else ""))
    res.add(T("Résultat"), item(latex=r"\left(" + ", ".join(_gt(v, 4) for v in p) + r"\right)", text="(" + ", ".join(_g(v, 4) for v in p) + ")",
                                caption=T("probabilités de somme 1")), primary=True)
    zt = (lambda v: rf"{_gt(v)}/{_gt(temp)}") if temp else _gt
    rows = [[zt(v), _gt(r, 5) if raw else "", _gt(q, 4)] for v, r, q in zip(z, raw or [0] * len(z), p)]
    tab = item(latex=_array([r"z_i" + (r"/T" if temp else ""), r"e^{z_i" + (r"/T" if temp else "") + "}", r"\text{softmax}_i"], rows),
               text=pick(" ; ", "; ").join(f"z = {_g(v)}{colon()}{_g(q, 4)}" for v, q in zip(z, p)),
               caption=(T("somme des exponentielles %(s)s", s=_g(sum(raw), 5)) if raw else None))
    res.add(T("Calcul"), [item(latex=r"\operatorname{softmax}(z)_i = \frac{e^{z_i" + (r"/T" if temp else "") + r"}}{\sum_j e^{z_j" + (r"/T" if temp else "") + "}}",
                               text="softmax(z)_i = e^(z_i)/Σ e^(z_j)"), tab])
    res.add(T("Remarque"), note(T("Ajouter une même constante à tous les z_i ne change rien : on retranche en pratique le maximum pour éviter les débordements.")))
    return True


def _cross_entropy(res, p, q):
    if len(p) != len(q):
        raise ParseError(T("Les deux distributions doivent avoir la même longueur."))
    p, _ = _probs(p, "p")
    q, _ = _probs(q, "q")
    if any(pi > 0 and qi == 0 for pi, qi in zip(p, q)):
        res.interpretation(r"H(p, q)", "H(p, q)")
        res.add(T("Entropie croisée"), note(T("Infinie : q attribue une probabilité nulle à une issue possible selon p.")), primary=True)
        return True
    h = -sum(float(pi) * math.log(float(qi)) for pi, qi in zip(p, q) if pi > 0)
    hp = -sum(float(pi) * math.log(float(pi)) for pi in p if pi > 0)
    res.interpretation(rf"H(p, q),\ p = {_vec_tex(p)},\ q = {_vec_tex(q)}", f"H(p, q), p = {_vec_txt(p)}, q = {_vec_txt(q)}")
    res.add(T("Entropie croisée"), [item(latex=rf"H(p, q) \approx {_gt(h)}\ \text{{nat}}", text=f"H(p, q) ≈ {_g(h)} nat"),
                                    item(latex=rf"H(p, q) \approx {_gt(h / math.log(2))}\ \text{{bit}}", text=f"H(p, q) ≈ {_g(h / math.log(2))} bit",
                                         caption=T("avec le logarithme en base 2"))], primary=True)
    terms = [(pi, qi) for pi, qi in zip(p, q) if pi > 0]
    res.add(T("Calcul"), item(latex=r"H(p, q) = -\sum_i p_i \ln q_i = " + " ".join(rf"- {_gt(pi)} \ln {_gt(qi)}" for pi, qi in terms) + rf" \approx {_gt(h)}",
                              text="H(p, q) = −Σ p ln q = " + " ".join(f"− {_g(pi)} ln {_g(qi)}" for pi, qi in terms) + f" ≈ {_g(h)}"))
    res.add(T("Lien avec l'entropie"), item(latex=rf"H(p, q) = H(p) + D_{{KL}}(p \parallel q) = {_gt(hp)} + {_gt(h - hp)}",
                                            text=f"H(p, q) = H(p) + D_KL(p‖q) = {_g(hp)} + {_g(h - hp)}",
                                            caption=T("en classification, p est l'étiquette (souvent un vecteur one-hot) et q la prédiction : c'est la perte logistique")))
    return True


def _kl(res, p, q):
    if len(p) != len(q):
        raise ParseError(T("Les deux distributions doivent avoir la même longueur."))
    p, _ = _probs(p, "P")
    q, _ = _probs(q, "Q")
    res.interpretation(rf"D_{{KL}}(P \parallel Q),\ P = {_vec_tex(p)},\ Q = {_vec_tex(q)}", f"D_KL(P‖Q), P = {_vec_txt(p)}, Q = {_vec_txt(q)}")
    if any(pi > 0 and qi == 0 for pi, qi in zip(p, q)):
        res.add(T("Divergence de Kullback-Leibler"), note(T("Infinie : Q attribue une probabilité nulle à une issue possible selon P.")), primary=True)
        return True
    d = sum(float(pi) * math.log(float(pi) / float(qi)) for pi, qi in zip(p, q) if pi > 0)
    res.add(T("Divergence de Kullback-Leibler"), [item(latex=rf"D_{{KL}}(P \parallel Q) \approx {_gt(d)}\ \text{{nat}}", text=f"D_KL(P‖Q) ≈ {_g(d)} nat"),
                                                  item(latex=rf"D_{{KL}}(P \parallel Q) \approx {_gt(d / math.log(2))}\ \text{{bit}}", text=f"D_KL(P‖Q) ≈ {_g(d / math.log(2))} bit",
                                                       caption=T("avec le logarithme en base 2"))], primary=True)
    terms = [(pi, qi) for pi, qi in zip(p, q) if pi > 0]
    res.add(T("Calcul"), item(latex=r"D_{KL} = \sum_i p_i \ln\frac{p_i}{q_i} = " + " + ".join(rf"{_gt(pi)} \ln\frac{{{_gt(pi)}}}{{{_gt(qi)}}}" for pi, qi in terms) + rf" \approx {_gt(d)}",
                              text="D_KL = Σ p ln(p/q) = " + " + ".join(f"{_g(pi)} ln({_g(pi)}/{_g(qi)})" for pi, qi in terms) + f" ≈ {_g(d)}"))
    if all(pi > 0 for pi in p) or not any(qi > 0 and pi == 0 for pi, qi in zip(p, q)):
        rev = sum(float(qi) * math.log(float(qi) / float(pi)) for pi, qi in zip(p, q) if qi > 0) if all(pi > 0 for pi, qi in zip(p, q) if qi > 0) else None
        if rev is not None:
            res.add(T("Asymétrie"), item(latex=rf"D_{{KL}}(Q \parallel P) \approx {_gt(rev)}\ \text{{nat}}", text=f"D_KL(Q‖P) ≈ {_g(rev)} nat",
                                         caption=T("la divergence n'est pas symétrique : ce n'est pas une distance ; elle est positive et nulle seulement si P = Q")))
    return True


# ------------------------------------------------------------------------------------------------ distances

def _distances(res, a, b, kind, p=None):
    if len(a) != len(b):
        raise ParseError(T("Les deux points doivent avoir la même dimension."))
    diffs = [abs(float(x) - float(y)) for x, y in zip(a, b)]
    exact = [abs(x - y) for x, y in zip(a, b)]
    man = sum(exact)
    sq = sum(d * d for d in exact)
    euc = math.sqrt(float(sq))
    che = max(exact)
    res.interpretation(rf"A = {_vec_tex(a)},\ B = {_vec_tex(b)}", f"A = {_vec_txt(a)}, B = {_vec_txt(b)}")
    r = math.isqrt(sq.numerator) if sq.denominator == 1 else None
    euc_tex = (str(r) if r is not None and r * r == sq.numerator else rf"\sqrt{{{_gt(sq)}}} \approx {_gt(euc)}")
    euc_txt = (str(r) if r is not None and r * r == sq.numerator else f"√{_g(sq)} ≈ {_g(euc)}")
    items = {
        "manhattan": item(latex=r"d_1 = \sum_i |a_i - b_i| = " + " + ".join(_gt(d) for d in exact) + f" = {_gt(man)}",
                          text=f"d1 = " + " + ".join(_g(d) for d in exact) + f" = {_g(man)}", caption=T("Manhattan (taxi, norme 1)")),
        "euclid": item(latex=r"d_2 = \sqrt{\sum_i (a_i - b_i)^2} = \sqrt{" + " + ".join(rf"{_gt(d)}^2" for d in exact) + "} = " + euc_tex,
                       text=f"d2 = √(" + " + ".join(f"{_g(d)}²" for d in exact) + ") = " + euc_txt, caption=T("euclidienne (norme 2)")),
        "cheb": item(latex=r"d_\infty = \max_i |a_i - b_i| = \max(" + ", ".join(_gt(d) for d in exact) + f") = {_gt(che)}",
                     text="d∞ = max(" + ", ".join(_g(d) for d in exact) + f") = {_g(che)}", caption=T("Tchebychev (norme infinie)")),
    }
    names = {"manhattan": T("Distance de Manhattan"), "euclid": T("Distance euclidienne"), "cheb": T("Distance de Tchebychev")}
    if kind == "minkowski":
        pf = float(p)
        dm = sum(d ** pf for d in diffs) ** (1 / pf)
        res.add(T("Distance de Minkowski"), item(latex=rf"d_{{{_gt(p)}}} = \left(\sum_i |a_i - b_i|^{{{_gt(p)}}}\right)^{{1/{_gt(p)}}} \approx {_gt(dm)}",
                                                 text=f"d_{_g(p)} = (Σ |a_i − b_i|^{_g(p)})^(1/{_g(p)}) ≈ {_g(dm)}"), primary=True)
        res.add(T("Cas particuliers"), list(items.values()))
        return True
    res.add(names[kind], items[kind], primary=True)
    res.add(T("Les trois distances usuelles"), [items[k] for k in ("manhattan", "euclid", "cheb") if k != kind]
            + [note(T("On a toujours d∞ ≤ d2 ≤ d1 ; ce sont les distances de Minkowski pour p = ∞, 2 et 1."))])
    return True


# ------------------------------------------------------------------------------------------------ k-means, k-NN, perceptron

def _pt_tex(p):
    return _gt(p[0]) if len(p) == 1 else _vec_tex(p)


def _pt_txt(p):
    return _g(p[0]) if len(p) == 1 else _vec_txt(p)


def _kmeans(res, pts, k, init=None):
    n = len(pts)
    if k < 1 or k > n:
        raise ParseError(T("Il faut 1 ≤ k ≤ nombre de points."))
    if n > 60:
        raise ParseError(T("60 points au plus."))
    dim = len(pts[0])
    if any(len(p) != dim for p in pts):
        raise ParseError(T("Tous les points doivent avoir la même dimension."))
    P = [[float(x) for x in p] for p in pts]

    def d2(u, v):
        return sum((a - b) ** 2 for a, b in zip(u, v))
    if init:
        if len(init) != k or any(len(c) != dim for c in init):
            raise ParseError(T("Donnez k centres initiaux de la même dimension que les points."))
        cents = [[float(x) for x in c] for c in init]
        how = T("centres initiaux donnés")
    else:
        cents = [P[0]]
        while len(cents) < k:
            far = max(range(n), key=lambda i: (min(d2(P[i], c) for c in cents), -i))
            cents.append(P[far])
        how = T("centres initiaux : le premier point, puis à chaque fois le point le plus éloigné des centres déjà choisis")
    hist = []
    for it in range(1, 51):
        lab = [min(range(k), key=lambda j: (d2(p, cents[j]), j)) for p in P]
        new = []
        for j in range(k):
            mem = [P[i] for i in range(n) if lab[i] == j]
            new.append([sum(c) / len(mem) for c in zip(*mem)] if mem else cents[j])
        hist.append(([c[:] for c in cents], lab[:], [c[:] for c in new]))
        if all(d2(a, b) < 1e-18 for a, b in zip(new, cents)):
            break
        cents = new
    lab = hist[-1][1]
    final = hist[-1][2]
    inertia = sum(d2(P[i], final[lab[i]]) for i in range(n))

    def ctex(c):
        return _gt(c[0], 5) if dim == 1 else r"\left(" + ", ".join(_gt(x, 5) for x in c) + r"\right)"

    def ctxt(c):
        return _g(c[0], 5) if dim == 1 else "(" + ", ".join(_g(x, 5) for x in c) + ")"

    def members(lb, j, as_tex):
        mem = [pts[i] for i in range(n) if lb[i] == j]
        if as_tex:
            return r"\{" + ", ".join(_pt_tex(p) for p in mem) + r"\}"
        return "{" + ", ".join(_pt_txt(p) for p in mem) + "}"
    res.interpretation(rf"\text{{{T('k-moyennes')}}},\ k = {k},\ " + ", ".join(_pt_tex(p) for p in pts[:12]) + (r",\ \dots" if n > 12 else ""),
                       f"{T('k-moyennes')}, k = {k}, " + ", ".join(_pt_txt(p) for p in pts[:12]) + (", …" if n > 12 else ""))
    res.add(T("Groupes"), [item(latex=rf"C_{{{j + 1}}} = {members(lab, j, True)},\quad \mu_{{{j + 1}}} = {ctex(final[j])}",
                                text=f"C{j + 1} = {members(lab, j, False)}, μ{j + 1} = {ctxt(final[j])}") for j in range(k)], primary=True)
    rows = []
    for i, (c, lb, nw) in enumerate(hist):
        rows.append(item(latex=rf"\text{{{T('itération')} {i + 1}}} :\ ".replace(" :", pick(r"\ :", ":"))
                         + r",\ ".join(rf"\mu_{{{j + 1}}} = {ctex(c[j])}" for j in range(k)) + r"\ \to\ "
                         + r",\ ".join(members(lb, j, True) for j in range(k)),
                         text=f"{T('itération')} {i + 1}{colon()}" + ", ".join(f"μ{j + 1} = {ctxt(c[j])}" for j in range(k)) + " → "
                         + ", ".join(members(lb, j, False) for j in range(k))))
    res.add(T("Itérations"), [note(how + ".")] + rows + [note(T("Stable à l'itération %(i)s : les centres ne bougent plus.", i=len(hist))
                                                              if len(hist) < 50 else T("Arrêt après 50 itérations."))])
    res.add(T("Inertie intra-classe"), item(latex=rf"\sum_i \|x_i - \mu_{{c(i)}}\|^2 = {_gt(inertia, 5)}", text=f"Σ ‖x − μ‖² = {_g(inertia, 5)}",
                                            caption=T("l'algorithme de Lloyd la fait décroître à chaque étape ; le résultat dépend des centres initiaux")))
    return True


def _knn(res, t, low):
    km = re.search(r"\bk\s*=\s*(\d+)", t)
    labeled = [(v, m) for v, m in _tuples(t)]
    train, query = [], None
    for v, m in labeled:
        lm = re.match(r"\s*(?:[:=→]|->)?\s*(?:classe\s+|class\s+)?([A-Za-z][\w+-]*)", t[m.end():])
        if lm and lm.group(1).lower() not in ("et", "and", "parmi", "among", "avec", "with", "k", "pour", "for", "de", "of", "sur", "on"):
            train.append((v, lm.group(1)))
        elif query is None:
            query = v
    if not train or query is None:
        res.interpretation(_hd(T("k plus proches voisins")), T("k plus proches voisins"))
        res.add(T("Méthode des k plus proches voisins"), note(T("Pour classer un point, on calcule sa distance à tous les points d'apprentissage, on garde les k plus "
                                                                 "proches et on prend la classe majoritaire parmi eux (ou la moyenne de leurs valeurs en régression).")),
                primary=True)
        res.add(T("Choix"), [note(T("k petit : frontière irrégulière, sensible au bruit ; k grand : frontière lisse mais biaisée. On choisit k par validation croisée, "
                                    "souvent impair en classement binaire pour éviter les égalités.")),
                             note(T("Les variables doivent être à la même échelle (standardisation), sinon la plus grande domine la distance."))])
        res.add(T("Exemple"), note(T("« k plus proches voisins k = 3 du point (2, 2) parmi (1, 1) A, (1, 2) A, (3, 3) B, (4, 3) B, (2, 3) A »")))
        return True
    k = int(km.group(1)) if km else 3
    if not 1 <= k <= len(train):
        raise ParseError(T("Il faut 1 ≤ k ≤ nombre de points d'apprentissage."))
    if any(len(v) != len(query) for v, _ in train):
        raise ParseError(T("Tous les points doivent avoir la même dimension."))
    ds = sorted(((math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(v, query))), i, v, c) for i, (v, c) in enumerate(train)), key=lambda u: (u[0], u[1]))
    near = ds[:k]
    votes = {}
    for d, _, _, c in near:
        votes[c] = votes.get(c, 0) + 1
    best = max(votes.values())
    winners = [c for c in votes if votes[c] == best]
    res.interpretation(rf"k = {k},\ x = {_vec_tex(query)}", f"k = {k}, x = {_vec_txt(query)}")
    if len(winners) == 1:
        res.add(T("Classe prédite"), item(latex=rf"\text{{{winners[0]}}}", text=winners[0],
                                          caption=T("%(b)s voix sur %(k)s", b=best, k=k)), primary=True)
    else:
        win = next(c for _, _, _, c in near if c in winners)
        res.add(T("Classe prédite"), item(latex=rf"\text{{{win}}}", text=win,
                                          caption=T("égalité entre %(w)s : on retient la classe du voisin le plus proche", w=", ".join(winners))), primary=True)
    rows = [[str(r + 1), _vec_tex(v), _hd(c), _gt(d, 4) + (r"\ \checkmark" if r < k else "")] for r, (d, _, v, c) in enumerate(ds)]
    it = item(latex=_array([_hd(T("rang")), _hd(T("point")), _hd(T("classe")), _hd(T("distance"))], rows),
              text=pick(" ; ", "; ").join(f"{_vec_txt(v)} {c}{colon()}{_g(d, 4)}" for d, _, v, c in ds),
              caption=T("distances euclidiennes, les k plus proches cochés")
              + (T(" ; égalité de distance au rang k : on garde le point cité en premier") if k < len(ds) and abs(ds[k][0] - ds[k - 1][0]) < 1e-12 else ""))
    res.add(T("Voisins"), it)
    res.add(T("Vote"), note(pick(" ; ", "; ").join(f"{c}{colon()}{n}" for c, n in sorted(votes.items(), key=lambda u: -u[1]))))
    return True


_GATES = {"and": [0, 0, 0, 1], "or": [0, 1, 1, 1], "nand": [1, 1, 1, 0], "nor": [1, 0, 0, 0], "xor": [0, 1, 1, 0]}


def _perceptron(res, t, low):
    gm = re.search(r"\b(?:fonction\s+|porte\s+|gate\s+|function\s+)?(ou\s+exclusif|xor|non[- ]et|nand|non[- ]ou|nor|et|and|ou|or)\b(?:\s+(?:gate|logique|function))?", low)
    data = []
    for v, m in _tuples(t):
        lm = re.match(r"\s*(?:[:=→]|->)\s*(-?\d+)", t[m.end():])
        if lm:
            data.append(([float(x) for x in v], int(lm.group(1))))
    gate = None
    if not data and gm:
        g = gm.group(1).replace(" ", "").replace("-", "")
        gate = {"et": "and", "ou": "or", "nonet": "nand", "nonou": "nor", "ouexclusif": "xor"}.get(g, g)
        data = [([a, b], y) for (a, b), y in zip([(0, 0), (0, 1), (1, 0), (1, 1)], _GATES[gate])]
    if not data:
        res.interpretation(_hd(T("perceptron")), T("perceptron"))
        res.add(T("Perceptron"), [item(latex=r"\hat y = \begin{cases} 1 & \text{si } \vec w \cdot \vec x + b > 0 \\ 0 & \text{sinon} \end{cases}".replace(r"\text{si }", pick(r"\text{si }", r"\text{if }")).replace(r"\text{sinon}", pick(r"\text{sinon}", r"\text{otherwise}")),
                                       text=T("ŷ = 1 si w · x + b > 0, sinon 0")),
                                  item(latex=r"\vec w \leftarrow \vec w + \eta\,(y - \hat y)\,\vec x,\quad b \leftarrow b + \eta\,(y - \hat y)",
                                       text="w ← w + η (y − ŷ) x, b ← b + η (y − ŷ)", caption=T("règle d'apprentissage, η : taux d'apprentissage"))], primary=True)
        res.add(T("Explication"), [note(T("Le perceptron (Rosenblatt, 1958) est un neurone à seuil : il sépare deux classes par un hyperplan. On parcourt les exemples "
                                          "et on corrige les poids à chaque erreur.")),
                                   note(T("Si les données sont linéairement séparables, l'algorithme converge en un nombre fini d'étapes ; sinon (le OU exclusif) il ne s'arrête pas."))])
        res.add(T("Exemple"), note(T("« perceptron pour la fonction ET » ou « perceptron (0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 1 »")))
        return True
    if len(data) > 30 or any(y not in (0, 1) for _, y in data) or len({len(x) for x, _ in data}) != 1:
        raise ParseError(T("Donnez au plus 30 exemples de même dimension, d'étiquettes 0 ou 1, par ex. « perceptron (0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 1 »."))
    em = re.search(r"(?:eta|η|taux(?:\s+d'apprentissage)?|learning\s+rate)\s*=?\s*(\d+(?:\.\d+)?)", low)
    eta = float(em.group(1)) if em else 1.0
    dim = len(data[0][0])
    w, b = [0.0] * dim, 0.0
    steps, converged, epochs = [], False, 0
    for ep in range(1, 21):
        errors = 0
        for x, y in data:
            s = sum(wi * xi for wi, xi in zip(w, x)) + b
            yh = 1 if s > 0 else 0
            if yh != y:
                errors += 1
                w = [wi + eta * (y - yh) * xi for wi, xi in zip(w, x)]
                b += eta * (y - yh)
            if len(steps) < 40:
                steps.append((ep, x, y, s, yh, w[:], b))
        epochs = ep
        if errors == 0:
            converged = True
            break
    name = {"and": T("ET"), "or": T("OU"), "nand": T("NON-ET"), "nor": T("NON-OU"), "xor": T("OU exclusif")}.get(gate)
    res.interpretation(rf"\text{{{T('perceptron')}}}" + (rf",\ \text{{{name}}}" if name else rf",\ {len(data)}\ \text{{{T('exemples')}}}") + rf",\ \eta = {_gt(eta)}",
                       T("perceptron") + (f", {name}" if name else f", {len(data)} {T('exemples')}") + f", η = {_g(eta)}")
    wt = r"\left(" + ", ".join(_gt(v) for v in w) + r"\right)"
    if converged:
        res.add(T("Poids appris"), [item(latex=rf"\vec w = {wt},\quad b = {_gt(b)}", text=f"w = ({', '.join(_g(v) for v in w)}), b = {_g(b)}",
                                         caption=T("aucune erreur à l'époque %(e)s : apprentissage terminé", e=epochs)),
                                    item(latex=(" + ".join(rf"{_gt(v)}\,x_{{{i + 1}}}" for i, v in enumerate(w)) + (rf" + {_gt(b)}" if b else "") + " > 0").replace("+ -", "- "),
                                         text=(" + ".join(f"{_g(v)} x{i + 1}" for i, v in enumerate(w)) + (f" + {_g(b)}" if b else "") + " > 0").replace("+ -", "− "),
                                         caption=T("frontière de décision : on prédit 1 de ce côté"))], primary=True)
    else:
        res.add(T("Poids appris"), note(T("Pas de convergence en 20 époques : les données ne sont pas linéairement séparables (c'est le cas du OU exclusif).")), primary=True)
    rows = [[str(ep), r"\left(" + ", ".join(_gt(v) for v in x) + r"\right)", str(y), _gt(s), str(yh), r"\left(" + ", ".join(_gt(v) for v in ww) + r"\right)", _gt(bb)]
            for ep, x, y, s, yh, ww, bb in steps]
    it = item(latex=_array([_hd(T("époque")), r"\vec x", "y", r"\vec w \cdot \vec x + b", r"\hat y", r"\vec w", "b"], rows),
              text=pick(" ; ", "; ").join(f"{T('époque')} {ep}, x = ({', '.join(_g(v) for v in x)}), y = {y}, ŷ = {yh} → w = ({', '.join(_g(v) for v in ww)}), b = {_g(bb)}"
                                          for ep, x, y, s, yh, ww, bb in steps[:16]),
              caption=T("départ w = 0, b = 0 ; mise à jour seulement quand ŷ ≠ y"))
    it["narrow"] = _array([_hd(T("ép.")), r"\vec x", "y", r"\hat y", r"\vec w,\ b"],
                          [[str(ep), ",".join(_gt(v) for v in x), str(y), str(yh), ",".join(_gt(v) for v in ww) + f";{_gt(bb)}"] for ep, x, y, s, yh, ww, bb in steps])
    res.add(T("Apprentissage"), it)
    return True


# ------------------------------------------------------------------------------------------------ dispatcher

def _two_vectors(t):
    tups = [v for v, _ in _tuples(t)]
    if len(tups) >= 2:
        return tups[0], tups[1]
    return None


def _points(text):
    """1, 2, 3 or (1, 2), (3, 4) -> list of tuples of Fractions."""
    tups = _tuples(text)
    if tups:
        return [v for v, _ in tups]
    vals = re.findall(r"-?\d+(?:\.\d+)?", text)
    return [[_num(v)] for v in vals]


def handle_learning(q, res):
    t = q.strip().rstrip(" ?.")
    low = _plain(t).lower().replace("’", "'")
    # confusion matrix and its metrics
    if re.search(r"matrice\s+de\s+confusion|confusion\s+matrix", low) or (
            re.search(r"(?<![a-z])(?:vp|tp)\s*[=:]\s*\d", low) and re.search(r"(?<![a-z])f[pn]\s*[=:]\s*\d", low)) or \
            re.search(r"\b(?:precision|rappel|recall)\b.*\b(?:rappel|recall|f1)\b.*(?:vp|tp)\s*=", low):
        return _confusion(res, t, low)
    # Shannon entropy, Gini impurity, information gain
    m = re.search(r"(?:entropie(?:\s+de\s+shannon)?|shannon\s+entropy|entropy)\s+(?:de\s+|of\s+|des\s+probabilites\s+|d'une\s+distribution\s+)?(?=[\d(\[{])", low)
    if m and not re.search(r"croisee|cross|relative|j/|kj|\bk\b|joule", low) and (re.search(r"shannon|information", low) or _list_after(t, m.end())):
        vals = _list_after(t, m.end())
        if vals:
            return _shannon(res, vals)
    m = re.search(r"(?:impurete\s+de\s+gini|gini\s+impurity|indice\s+de\s+gini|gini\s+index)\s+(?:de\s+|of\s+)?(?=[\d(\[{])", low)
    if m:
        vals = _list_after(t, m.end())
        if vals and (re.search(r"impurete|impurity", low) or abs(float(sum(vals)) - 1) < 1e-9):
            return _gini_impurity(res, vals)
    if re.search(r"\bgain\s+d'information\b|\binformation\s+gain\b", low):
        return _info_gain(res, t)
    # similarity, distances, divergences
    if re.search(r"similarite\s+(?:cosinus|cosine)|cosine\s+similarity|similarite\s+du\s+cosinus", low):
        ab = _two_vectors(t)
        if not ab:
            raise ParseError(T("Donnez deux vecteurs, par ex. « similarité cosinus entre (1, 2, 3) et (4, 5, 6) »."))
        return _cosine(res, *ab)
    if re.search(r"entropie\s+croisee|cross[- ]entropy", low):
        ab = _two_vectors(t)
        if not ab:
            raise ParseError(T("Donnez deux distributions, par ex. « entropie croisée entre (1, 0, 0) et (0.7, 0.2, 0.1) »."))
        return _cross_entropy(res, *ab)
    if re.search(r"divergence\s+(?:de\s+)?(?:kl|kullback)|\bkl\s+divergence|kullback[- ]leibler", low):
        ab = _two_vectors(t)
        if not ab:
            raise ParseError(T("Donnez deux distributions, par ex. « divergence KL entre (0.5, 0.5) et (0.9, 0.1) »."))
        return _kl(res, *ab)
    dm = re.search(r"distance\s+(?:de\s+)?(manhattan|tchebychev|tchebychef|chebyshev|minkowski|euclidienne|taxi)|(manhattan|chebyshev|minkowski|euclidean|taxicab)\s+distance", low)
    if dm:
        word = dm.group(1) or dm.group(2)
        ab = _two_vectors(t)
        if not ab:
            return False
        kind = {"manhattan": "manhattan", "taxi": "manhattan", "taxicab": "manhattan", "euclidienne": "euclid", "euclidean": "euclid",
                "minkowski": "minkowski"}.get(word, "cheb")
        p = None
        if kind == "minkowski":
            pm = re.search(r"\bp\s*=\s*(\d+(?:\.\d+)?)", t)
            if not pm:
                raise ParseError(T("Donnez l'exposant p, par ex. « distance de Minkowski p = 3 entre (1, 2) et (4, 6) »."))
            p = _num(pm.group(1))
            if p < 1:
                raise ParseError(T("Il faut p ≥ 1."))
        return _distances(res, *ab, kind, p)
    # activations
    m = re.search(r"(?:fonction\s+)?(?:sigmoide|sigmoid)(?:\s+function)?\s*(?:en|de|of|at|pour|for|\()?\s*(?:x\s*=\s*)?(-?\d+(?:\.\d+)?)\s*\)?$", low)
    if m:
        return _sigmoid(res, _num(m.group(1)))
    if re.fullmatch(r"(?:la\s+|the\s+)?(?:fonction\s+)?(?:sigmoide|sigmoid)(?:\s+function)?", low):
        return _sigmoid_def(res)
    m = re.search(r"\bsoftmax\s*(?:de\s+|of\s+|\()?", low)
    if m:
        vals = _list_after(t, m.end())
        if not vals:
            raise ParseError(T("Donnez les scores, par ex. « softmax de 1, 2, 3 »."))
        tm = re.search(r"(?:temperature|temp)\s*(?:T\s*)?=?\s*(\d+(?:\.\d+)?)", low) or re.search(r"\bT\s*=\s*(\d+(?:\.\d+)?)", t)
        temp = _num(tm.group(1)) if tm else None
        if temp is not None and temp <= 0:
            raise ParseError(T("La température doit être positive."))
        return _softmax(res, vals, temp)
    # k-means, k-NN, perceptron
    if re.search(r"\bk[- ]?(?:moyennes|means)\b|\bkmeans\b", low):
        km = re.search(r"\bk\s*=\s*(\d+)", t)
        body = re.search(r"\b(?:sur|on|de|of|pour|for|des\s+(?:points|donnees)|data)\b\s*(?:les\s+(?:points|donnees|valeurs)\s+|the\s+(?:points|data|values)\s+)?(.*)$", t)
        init = None
        im = re.search(r"(?:centres?\s+initiaux|initial\s+(?:centers|centroids|centres))\s*(?::|=)?\s*(.*)$", t, re.I)
        text = body.group(1) if body else ""
        if im:
            init = _points(im.group(1))
            text = text.replace(im.group(0), "")
        text = re.sub(r"\bk\s*=\s*\d+", " ", text)
        pts = _points(text)
        if not km or len(pts) < 2:
            raise ParseError(T("Donnez k et les données, par ex. « k-moyennes avec k = 2 sur 1, 2, 3, 10, 11, 12 »."))
        return _kmeans(res, pts, int(km.group(1)), init)
    if re.search(r"\bk\s+plus\s+proches?\s+voisins?\b|\bk[- ]?nn\b|\bk[- ]nearest[- ]neighbou?rs?\b", low) or (
            re.search(r"\bplus\s+proches\s+voisins\b|\bnearest\s+neighbou?rs\b", low) and re.search(r"\bk\s*=\s*\d", t)):
        return _knn(res, t, low)
    if re.search(r"\bperceptron\b", low):
        return _perceptron(res, t, low)
    return False
