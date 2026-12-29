"""Linear algebra: vectors, matrices, matrix equations, projections, rank, kernel, bases."""

from __future__ import annotations

import re

import sympy as sp
from sympy import Matrix, S, Symbol

from .. import steps as st
from ..i18n import T, pick
from ..parsing import ParseError, parse_math, split_relation, split_top, strip_accents
from .common import (_cmd, colon, _dots, eq_item, HANDLERS, is_simple_number, item, _lead_cmd, note, paren_tex, _point, _sci,
                     _strip_solve, tex, txt, _vector)
from .generic import matrix_pods
from .algebra import _quadratic_form, _quadratic_form_pods
from .geometry import _points
from .statistics import handle_regression


# ================================================================== vectors

def _two_vectors(text):
    for seps in ((" and ", " et ", " & "), (",", ";")):
        parts = split_top(text, seps)
        if len(parts) == 2:
            u, v = _vector(parts[0]), _vector(parts[1])
            if u is not None and v is not None:
                return u, v
    return None


def _vtex(u):
    return r"\left(" + ", ".join(tex(c) for c in u) + r"\right)"


def _vtxt(u):
    return "(" + ", ".join(txt(c) for c in u) + ")"


def _infix_vectors(q):
    """(1,2,3) · (4,5,6) -> ("dot", u, v); × or ∧ or ^ or x -> "cross"."""
    t = q.strip()
    if not t or t[0] not in "([":
        return None
    depth = 0
    for k, c in enumerate(t):
        depth += c in "(["
        depth -= c in ")]"
        if depth == 0:
            break
    m = re.match(r"^\s*(·|•|\.|dot|×|∧|\^|x|cross)\s*(.+)$", t[k + 1:], re.I)
    if not m:
        return None
    u, v = _vector(t[:k + 1]), _vector(m.group(2))
    if u is None or v is None:
        return None
    return ("dot" if m.group(1).lower() in ("·", "•", ".", "dot") else "cross"), u, v


def _angle_item(u, v):
    nu, nv = sp.sqrt(u.dot(u)), sp.sqrt(v.dot(v))
    if nu == 0 or nv == 0:
        return None
    theta = sp.simplify(sp.acos(sp.simplify(u.dot(v) / (nu * nv))))
    deg_exact = sp.nsimplify(sp.simplify(theta * 180 / sp.pi))
    if deg_exact.is_Rational:
        dl, dt, rel = tex(deg_exact), txt(deg_exact), "="
    else:
        dl = dt = _sci(sp.N(theta * 180 / sp.pi, 15))[1]
        rel = r"\approx"
    latex = rf"\theta = {tex(theta)}"
    text = f"θ = {txt(theta)}"
    if not is_simple_number(theta):
        latex += rf" \approx {tex(sp.N(theta, 8))}"
        text += f" ≈ {sp.N(theta, 8)}"
    return item(latex=latex + rf" \;\text{{rad}} {rel} {dl}^\circ", text=f"{text} rad {'=' if rel == '=' else '≈'} {dt}°")


def _cross(u, v):
    if u.shape[0] == 2:
        u, v = u.col_join(sp.Matrix([0])), v.col_join(sp.Matrix([0]))
    if u.shape[0] != 3 or v.shape[0] != 3:
        raise ParseError(T("Le produit vectoriel demande deux vecteurs de dimension 3."))
    return u, v, u.cross(v)


def handle_vectors(q, res):
    infix = _infix_vectors(q)
    if infix:
        kind, u, v = infix
    else:
        kind = None
        for key, pat in (("dot", r"dot\s+product|scalar\s+product|inner\s+product|produit\s+scalaire"),
                         ("cross", r"cross\s+product|vector\s+product|produit\s+vectoriel"),
                         ("angle", r"angle")):
            m = _lead_cmd(q, pat)
            if m:
                rest = re.sub(r"^(?:(?:between|entre)\s+)?(?:(?:les|des|the)\s+)?(?:vecteurs|vectors)?\s*", "", m.group(1), flags=re.I)
                pair = _two_vectors(rest)
                if pair:
                    kind, (u, v) = key, pair
                    break
        if kind is None:
            for key, pat in (("unit", r"unit\s+vector|vecteur\s+unitaire|normali[sz]e[rz]?"),
                             ("norm", r"norm|magnitude|length|norme|longueur")):
                m = _lead_cmd(q, pat)
                if m and _vector(m.group(1)) is not None:
                    u = _vector(m.group(1))
                    _norm_pods(u, res, primary=key)
                    return True
            return False
    if u.shape != v.shape:
        raise ParseError(T("Les deux vecteurs doivent avoir la même dimension."))
    if kind == "dot":
        res.interpretation(rf"{_vtex(u)} \cdot {_vtex(v)}", f"{_vtxt(u)} · {_vtxt(v)}")
        res.add(T("Résultat"), item(sp.simplify(u.dot(v))), primary=True)
        res.pod(T("Angle entre les vecteurs"), lambda: _angle_item(u, v))
    elif kind == "cross":
        u3, v3, w = _cross(u, v)
        res.interpretation(rf"{_vtex(u3)} \times {_vtex(v3)}", f"{_vtxt(u3)} × {_vtxt(v3)}")
        res.add(T("Résultat"), item(latex=_vtex(w), text=_vtxt(w)), primary=True)
        res.pod(T("Norme"), lambda: eq_item(r"\left\| u \times v \right\|", sp.sqrt(w.dot(w)), label="‖u × v‖"))
    else:
        res.interpretation(rf"\angle\left({_vtex(u)}, {_vtex(v)}\right)", f"angle({_vtxt(u)}, {_vtxt(v)})")
        res.pod(T("Angle entre les vecteurs"), lambda: _angle_item(u, v), primary=True)
    return True


def _norm_pods(u, res, primary):
    n = sp.sqrt(sp.simplify(u.dot(u)))
    res.interpretation(_vtex(u), _vtxt(u))
    res.add(T("Norme"), eq_item(r"\left\| v \right\|", n, label="‖v‖"), primary=(primary == "norm"))

    def unit():
        if n == 0:
            return None
        w = (u / n).applyfunc(sp.simplify)
        return item(latex=rf"\frac{{v}}{{\left\| v \right\|}} = {_vtex(w)}", text=_vtxt(w))

    res.pod(T("Vecteur unitaire"), unit, primary=(primary == "unit"))


# ================================================================== matrices: equations, projection, identity

def handle_matrix_equation(q, res):
    body = _strip_solve(q)
    m = re.match(r"^(?P<A>[\[{]\s*[\[{].+?[\]}]\s*[\]}])\s*\*?\s*(?P<X>[A-Za-z])\s*=\s*(?P<B>.+)$", body)
    side = "left"
    if not m:
        m = re.match(r"^(?P<X>[A-Za-z])\s*\*?\s*(?P<A>[\[{]\s*[\[{].+?[\]}]\s*[\]}])\s*=\s*(?P<B>.+)$", body)
        side = "right"
    if not m:
        return False
    A = parse_math(m.group("A"))
    B = parse_math(m.group("B"))
    if not isinstance(A, sp.MatrixBase):
        return False
    if not isinstance(B, sp.MatrixBase):
        vec = _vector(m.group("B"))
        if vec is None:
            raise ParseError(T("Le second membre doit être un vecteur ou une matrice."))
        B = vec
    if side == "left" and B.rows != A.rows and B.cols == A.rows and B.rows == 1:
        B = B.T
    name = m.group("X")
    res.interpretation((rf"{tex(A)}\, {name} = {tex(B)}" if side == "left" else rf"{name}\, {tex(A)} = {tex(B)}"),
                       f"{txt(A)} {name} = {txt(B)}" if side == "left" else f"{name} {txt(A)} = {txt(B)}")
    if side == "right":
        At, Bt = A.T, B.T
    else:
        At, Bt = A, B
    if At.rows != Bt.rows:
        raise ParseError(T("Dimensions incompatibles."))
    holder = {}

    def solve():
        if At.is_square and At.det() != 0:
            X = At.inv() * Bt
            holder["unique"] = True
            X = X.T if side == "right" else X
            return item(latex=rf"{name} = {tex(X)}", text=f"{name} = {txt(X)}")
        try:
            sol, params = At.gauss_jordan_solve(Bt)
        except ValueError:
            return note(T("Le système n'a pas de solution."))
        sol = sol.T if side == "right" else sol
        out = [item(latex=rf"{name} = {tex(sol)}", text=f"{name} = {txt(sol)}")]
        if params.shape[0]:
            out.append(note(T("Infinité de solutions : %(p)s sont des paramètres libres.", p=", ".join(str(p) for p in params))))
        return out

    res.pod(T("Solution"), solve, budget=8, primary=True)
    if holder.get("unique"):
        res.add(T("Méthode"), item(latex=(rf"{name} = A^{{-1}} B" if side == "left" else rf"{name} = B A^{{-1}}") +
                                   rf",\quad \det A = {tex(A.det())} \neq 0",
                                   text=(f"{name} = A⁻¹ B" if side == "left" else f"{name} = B A⁻¹") + f", det A = {txt(A.det())}"))
    if side == "left" and Bt.cols == 1 and At.cols <= 6:
        xs = sp.symbols(f"x1:{At.cols + 1}")
        eqs = [sp.Eq(sum(At[i, j] * xs[j] for j in range(At.cols)), Bt[i]) for i in range(At.rows)]
        pod = res.add(T("Système équivalent"), [item(e) for e in eqs])
        res.attach_steps(pod, lambda: st.system_steps(eqs, list(xs)))
    return True


def handle_projection(q, res):
    m = re.match(r"^(?:la\s+|the\s+)?(?:projection|projet[eé])\s+(?:orthogonale?\s+)?(?:de\s+|du\s+vecteur\s+|of\s+(?:the\s+vector\s+)?)?"
                 r"(?P<u>.+?)\s+(?:sur|onto|on)\s+(?:le\s+vecteur\s+|the\s+vector\s+)?(?P<v>.+)$", q, re.I)
    if not m:
        return False
    u, v = _vector(m.group("u")), _vector(m.group("v"))
    if u is None or v is None or u.shape != v.shape:
        return False
    vv = v.dot(v)
    if vv == 0:
        raise ParseError(T("On ne peut pas projeter sur le vecteur nul."))
    k = sp.simplify(u.dot(v) / vv)
    p = (k * v).applyfunc(sp.simplify)
    res.interpretation(rf"\operatorname{{proj}}_{{{tex(v.T)}}} {tex(u.T)}", f"proj_{txt(v.T)} {txt(u.T)}")
    res.add(T("Projection"), item(latex=tex(p.T), text=txt(p.T)), primary=True)
    res.add(T("Formule"), item(latex=rf"\operatorname{{proj}}_v u = \frac{{u \cdot v}}{{v \cdot v}}\, v = \frac{{{tex(u.dot(v))}}}"
                                     rf"{{{tex(vv)}}}\, v", text=f"proj = (u·v / v·v) v = {txt(u.dot(v))}/{txt(vv)} v"))
    res.add(T("Projection scalaire"), eq_item(Symbol("s"), sp.simplify(u.dot(v) / sp.sqrt(vv))))
    res.add(T("Composante orthogonale"), item(latex=tex((u - p).T.applyfunc(sp.simplify)), text=txt((u - p).T)))
    return True


def handle_special_matrix(q, res):
    m = re.match(r"^(?:la\s+|the\s+|an?\s+)?(?:matrice\s+(?P<fr>identit[eé]|unit[eé]|nulle|z[eé]ro)|(?P<en>identity|unit|zero|null)\s+matrix)"
                 r"\s*(?:de\s+taille\s+|d['’]\s*ordre\s+|of\s+(?:size|order)\s+|size\s+|order\s+)?(?P<n>\d+)(?:\s*[x×*]\s*(?P<m>\d+))?$",
                 q, re.I)
    if not m:
        return False
    n = int(m.group("n"))
    k = int(m.group("m") or n)
    if not (1 <= n <= 12 and 1 <= k <= 12):
        raise ParseError(T("Taille non prise en charge (12 au plus)."))
    word = (m.group("fr") or m.group("en")).lower()
    M = sp.zeros(n, k) if word.startswith(("nul", "z", "null")) else sp.eye(n, k)
    matrix_pods(M, txt(M), res)
    return True


# ================================================================== matrices extras

_MAT = r"(\[\s*\[.+\]\s*\]|\{\s*\{.+\}\s*\})"


def handle_matrix_extras(q, res):
    low = q.lower().replace("’", "'")
    m = re.match(r"^(?:l'\s*|the\s+)?(?:exponentielle|exponential|matrix\s+exponential)\s+(?:de\s+(?:la\s+matrice\s+)?|of\s+(?:the\s+matrix\s+)?|"
                 r"matricielle\s+de\s+)?" + _MAT + "$", q, re.I)
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        E = M.exp().applyfunc(lambda e: sp.simplify(sp.expand_complex(e)) if e.has(sp.I) else sp.simplify(e))
        res.interpretation(rf"\exp\left({tex(M)}\right)", f"exp({m.group(1)})")
        res.add(T("Exponentielle de la matrice"), item(E), primary=True)
        if not E.free_symbols:
            res.add(T("Approximation décimale"), item(E.evalf(8)))
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:puissance\s+n(?:-?i[eè]me)?|n-?th\s+power|power\s+n)\s+(?:de\s+|of\s+)" + _MAT + "$", q, re.I)
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        n = Symbol("n", integer=True, nonnegative=True)
        P = (M ** n).applyfunc(sp.simplify)
        res.interpretation(rf"{tex(M)}^{{n}}", f"{m.group(1)}^n")
        res.add(T("Résultat"), item(latex=rf"{tex(M)}^{{n}} = {tex(P)}", text=f"M^n = {P.tolist()}"), primary=True)
        return True
    m = re.match(r"^" + _MAT + r"\s*(?:\*|·|×|x)?\s*\(([^()\[\]]+)\)$", q)
    if m:
        M = parse_math(m.group(1))
        v = [parse_math(p) for p in split_top(m.group(2), (",", ";"))]
        if not isinstance(M, sp.MatrixBase) or M.cols != len(v):
            raise ParseError(T("Dimensions incompatibles pour le produit matrice-vecteur."))
        V = Matrix(v)
        R = M * V
        res.interpretation(rf"{tex(M)} {tex(V)}", q)
        res.add(T("Résultat"), item(latex=rf"{tex(M)} {tex(V)} = {tex(R)}", text=str(list(R))), primary=True)
        return True
    m = (re.match(r"^" + _MAT + r"\s+est[- ]elle\s+(?:une\s+matrice\s+)?(sym[eé]trique|antisym[eé]trique|orthogonale|inversible|"
                  r"diagonalisable|nilpotente|idempotente|triangulaire)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+matrice\s+)?" + _MAT + r"\s+est[- ]elle\s+(sym[eé]trique|antisym[eé]trique|orthogonale|inversible|"
                     r"diagonalisable|nilpotente|idempotente|triangulaire)\s*\??$", q, re.I)
         or re.match(r"^is\s+(?:the\s+matrix\s+)?" + _MAT + r"\s+(?:a\s+)?(symmetric|skew[- ]symmetric|antisymmetric|orthogonal|invertible|"
                     r"diagonali[sz]able|nilpotent|idempotent|triangular)(?:\s+matrix)?\s*\??$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        prop = strip_accents(m.group(2).lower())
        Mt = M.T
        if prop in ("symetrique", "symmetric"):
            ok, why = M == Mt, T("ᵗM = M") if M == Mt else T("ᵗM ≠ M")
        elif prop in ("antisymetrique", "skew-symmetric", "skew symmetric", "antisymmetric"):
            ok, why = M == -Mt, T("ᵗM = −M") if M == -Mt else T("ᵗM ≠ −M")
        elif prop in ("orthogonale", "orthogonal"):
            ok = (Mt * M).applyfunc(sp.simplify) == sp.eye(M.rows)
            why = T("ᵗM M = I") if ok else T("ᵗM M ≠ I")
        elif prop in ("inversible", "invertible"):
            d = sp.simplify(M.det())
            ok, why = d != 0, T("det M = %(d)s", d=d)
        elif prop.startswith("diagonali"):
            ok = M.is_diagonalizable()
            why = T("une base de vecteurs propres existe") if ok else T("pas assez de vecteurs propres indépendants")
        elif prop.startswith("nilpot"):
            ok = (M ** M.rows).is_zero_matrix
            why = T("M^%(n)s = 0", n=M.rows) if ok else T("M^%(n)s ≠ 0", n=M.rows)
        elif prop.startswith("idempot"):
            ok = (M * M).applyfunc(sp.simplify) == M
            why = T("M² = M") if ok else T("M² ≠ M")
        else:
            ok = M.is_upper or M.is_lower
            why = T("triangulaire supérieure") if M.is_upper else T("triangulaire inférieure") if M.is_lower else T("ni supérieure ni inférieure")
        res.interpretation(tex(M), m.group(1))
        res.add(T("Résultat"), note((T("Oui") if ok else T("Non")) + f" ({why})"), primary=True)
        matrix_pods(M, m.group(1), res)
        res.pods[:] = [p for i, p in enumerate(res.pods) if not (p["title"] == T("Interprétation") and i > 0)]
        return True
    m = re.match(r"^(?:orthonormali[sz](?:er|e|ez)|orthonormalisation\s+(?:de\s+)?|gram[- ]schmidt(?:\s+(?:de|of|on))?|"
                 r"proc[eé]d[eé]\s+de\s+gram[- ]schmidt\s+(?:sur|de)?|orthonormal(?:ize|ise))\s+(?:de\s+|of\s+|la\s+famille\s+|the\s+vectors\s+)?(.+)$",
                 q, re.I)
    if m:
        pts = re.findall(r"[(\[][^()\[\]]+[)\]]", m.group(1))
        vecs = [Matrix([parse_math(c) for c in split_top(p[1:-1], (",", ";"))]) for p in pts]
        if len(vecs) < 2 or len({v.rows for v in vecs}) != 1:
            raise ParseError(T("Au moins deux vecteurs de même dimension sont attendus."))
        if Matrix.hstack(*vecs).rank() < len(vecs):
            raise ParseError(T("Les vecteurs sont liés : la famille n'est pas libre."))
        ortho = sp.GramSchmidt(vecs, True)
        res.interpretation(r",\ ".join(r"\left(" + ", ".join(tex(c) for c in v) + r"\right)" for v in vecs), m.group(1))
        res.add(T("Base orthonormée"), [item(latex=rf"e_{{{k + 1}}} = " + tex(v.T.applyfunc(sp.radsimp)).replace(r"\left[\begin{matrix}", r"\left(\begin{matrix}")
                                             .replace(r"\end{matrix}\right]", r"\end{matrix}\right)"),
                                             text=f"e{k + 1} = (" + ", ".join(txt(sp.radsimp(c)) for c in v) + ")")
                                        for k, v in enumerate(ortho)], primary=True)
        orth = sp.GramSchmidt(vecs, False)
        res.add(T("Base orthogonale (avant normalisation)"), [item(latex=rf"u_{{{k + 1}}} = \left(" + ", ".join(tex(c) for c in v) + r"\right)",
                                                                   text=f"u{k + 1} = (" + ", ".join(txt(c) for c in v) + ")")
                                                              for k, v in enumerate(orth)])
        return True
    m = re.match(r"^(?:la\s+|the\s+)?(?:matrice\s+de\s+(?:la\s+)?rotation|rotation\s+matrix)\s+(?:d['’]\s*angle|de\s+(?:l'\s*)?angle|"
                 r"(?:de|of|for|by|with|through)(?:\s+(?:an\s+|the\s+)?angle)?)?\s*(?:θ\s*=\s*)?(.+?)$", q, re.I)
    if m:
        th = parse_math(re.sub(r"\s*(?:radians?|rad)$", "", m.group(1).strip()))
        if not isinstance(th, sp.Expr) or isinstance(th, sp.MatrixBase):
            return False
        R = Matrix([[sp.cos(th), -sp.sin(th)], [sp.sin(th), sp.cos(th)]])
        res.interpretation(T(r"\text{rotation d'angle } %(t)s", t=tex(th)), T("rotation d'angle %(t)s", t=m.group(1)))
        res.add(T("Matrice de rotation"), item(R), primary=True)
        res.add(T("Forme générale"), item(latex=r"R(\theta) = \begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}",
                                          text="R(θ) = [[cos θ, −sin θ], [sin θ, cos θ]]"))
        if th.is_number and not all(e.is_Rational for e in R):
            res.add(T("Approximation décimale"), item(R.evalf(8)))
        return True
    return False


# ------------------------------------------------------------------ linear algebra

def _vectors_arg(text):
    pts = _points(re.sub(r"^(?:les\s+vecteurs|la\s+famille|the\s+vectors|vectors)\s+", "", text.strip(), flags=re.I))
    if pts:
        return [sp.Matrix(p) for p in pts]
    vs = [_vector(p) for p in split_top(re.sub(r"\s+(?:et|and)\s+", ", ", text), (",", ";"))]
    return vs if vs and all(v is not None for v in vs) else None


def _matrix_arg(text):
    M = parse_math(text.strip())
    if not isinstance(M, sp.MatrixBase):
        raise ParseError(T("Une matrice est attendue, par ex. [[1,2],[3,4]]."))
    return M


def _basis_items(vs):
    return [item(latex=tex(sp.Matrix(v)), text=_vtxt(list(v))) for v in vs]


def handle_linear_algebra_exercises(q, res):
    """Kernel and image together, Cayley-Hamilton, least squares A x ≈ b, basis of a span, change of basis."""
    t = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:le\s+)?noyau\s+et\s+(?:l'\s*)?image\s+(?:de\s+(?:la\s+matrice\s+)?)?" + _MAT + "$", t, re.I)
         or re.match(r"^(?:l'\s*)?image\s+et\s+(?:le\s+)?noyau\s+(?:de\s+(?:la\s+matrice\s+)?)?" + _MAT + "$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:kernel|null\s*space)\s+and\s+(?:the\s+)?(?:image|range|column\s+space)\s+of\s+(?:the\s+matrix\s+)?" + _MAT + "$", t, re.I)
         or re.match(r"^(?:the\s+)?(?:image|range|column\s+space)\s+and\s+(?:the\s+)?(?:kernel|null\s*space)\s+of\s+(?:the\s+matrix\s+)?" + _MAT + "$", t, re.I))
    if m:
        M = _matrix_arg(m.group(1))
        ker, im = M.nullspace(), M.columnspace()
        res.interpretation(rf"\ker {tex(M)},\ \operatorname{{Im}} {tex(M)}", f"ker, Im {m.group(1)}")
        res.add(T("Base du noyau"), _basis_items(ker) or note(T("Le noyau est réduit au vecteur nul.")), primary=True)
        res.add(T("Base de l'image"), _basis_items(im) or note(T("Image réduite à {0}.")))
        res.add(T("Théorème du rang"), item(latex=rf"\dim \ker + \operatorname{{rg}} = {len(ker)} + {len(im)} = {M.cols}",
                                            text=f"dim ker + rg = {len(ker)} + {len(im)} = {M.cols}",
                                            caption=T("nombre de colonnes")))
        res.add(T("Rappel"), [note(T("Le noyau est l'ensemble des X tels que M X = 0 ; l'image est engendrée par les colonnes de M."))])
        return True
    m = (re.match(r"^(?:v[eé]rifier\s+|v[eé]rification\s+(?:de\s+|du\s+)?)?(?:le\s+)?(?:th[eé]or[eè]me\s+de\s+)?cayley[- ]hamilton\s+"
                  r"(?:pour|sur|avec|de)\s+(?:la\s+matrice\s+)?" + _MAT + "$", t, re.I)
         or re.match(r"^(?:verify\s+|check\s+)?(?:the\s+)?cayley[- ]hamilton(?:\s+theorem)?\s+(?:for|on|with)\s+(?:the\s+matrix\s+)?" + _MAT + "$", t, re.I))
    if m:
        M = _matrix_arg(m.group(1))
        if not M.is_square or M.rows > 4:
            raise ParseError(T("Une matrice carrée de taille au plus 4 est attendue."))
        lam = Symbol("lambda")
        p = M.charpoly(lam)
        coeffs = p.all_coeffs()
        n = M.rows
        res.interpretation(rf"\chi_M(M),\ M = {tex(M)}", f"χ_M(M), M = {m.group(1)}")
        res.add(T("Polynôme caractéristique"), item(latex=rf"\chi_M(\lambda) = {tex(p.as_expr())}", text=f"χ_M(λ) = {txt(p.as_expr())}"))
        terms, total = [], sp.zeros(n)
        for k, c in enumerate(coeffs):
            e = n - k
            total += c * (M ** e if e else sp.eye(n))
            if c == 0:
                continue
            mono = ("M" if e == 1 else f"M^{{{e}}}") if e else "I"
            mono_t = ("M" if e == 1 else f"M^{e}") if e else "I"
            cs = "" if abs(c) == 1 else tex(abs(c)) + r"\,"
            ct = "" if abs(c) == 1 else f"{txt(abs(c))} "
            terms.append((c < 0, cs + mono, ct + mono_t))
        lat = "".join((" - " if neg else " + ") + body if i else ("-" if neg else "") + body for i, (neg, body, _) in enumerate(terms))
        tx = "".join((" − " if neg else " + ") + body if i else ("−" if neg else "") + body for i, (neg, _, body) in enumerate(terms))
        pod = res.add(T("Théorème de Cayley-Hamilton"), [note(T("Toute matrice carrée annule son polynôme caractéristique :")),
                                                        item(latex=rf"\chi_M(M) = {lat} = {tex(total)}", text=f"χ_M(M) = {tx} = {txt(total)}")],
                      primary=True)
        res.add(T("Puissances utilisées"), [item(latex=rf"M^{{{e}}} = {tex(M ** e)}", text=f"M^{e} = {txt(M ** e)}") for e in range(2, n + 1)])
        c0 = coeffs[-1]
        if c0 != 0:
            # M (M^(n-1) + c1 M^(n-2) + … + c_(n-1) I) = −c0 I
            Q = sp.zeros(n)
            for k, c in enumerate(coeffs[:-1]):
                e = n - 1 - k
                Q += c * (M ** e if e else sp.eye(n))
            inv = -Q / c0
            res.add(T("Conséquence : l'inverse"), [note(T("Comme le terme constant %(c)s n'est pas nul, M est inversible et M⁻¹ s'exprime "
                                                         "avec les puissances de M :", c=txt(c0))),
                                                    item(latex=rf"M^{{-1}} = {tex(inv)}", text=f"M^-1 = {txt(inv)}")])
        return True
    m = (re.match(r"^(?:la\s+)?(?:solution\s+(?:au\s+sens\s+)?des\s+)?moindres\s+carr[eé]s\s+(?:pour|de|avec)?\s*(?:A\s*x\s*=\s*b\s*(?:avec|,)\s*)?"
                  r"A\s*=\s*" + _MAT + r"\s*(?:,|et|;)\s*b\s*=\s*(.+)$", t, re.I)
         or re.match(r"^(?:the\s+)?least[- ]squares?\s+(?:fit|solution|approximation)?\s*(?:for|of|to)?\s*(?:A\s*x\s*=\s*b\s*(?:with|,)\s*)?"
                     r"A\s*=\s*" + _MAT + r"\s*(?:,|and|;)\s*b\s*=\s*(.+)$", t, re.I))
    if m:
        A = _matrix_arg(m.group(1))
        b = _vector(m.group(2).strip())
        if b is None or b.rows != A.rows:
            raise ParseError(T("b doit avoir autant de composantes que A a de lignes."))
        N, c = A.T * A, A.T * b
        if N.det() == 0:
            raise ParseError(T("Les colonnes de A sont liées : la solution des moindres carrés n'est pas unique."))
        x = N.LUsolve(c)
        r = b - A * x
        res.interpretation(rf"\min_x \lVert A x - b \rVert,\ A = {tex(A)},\ b = {tex(b)}", f"min ‖Ax − b‖, A = {m.group(1)}, b = {m.group(2)}")
        res.add(T("Solution des moindres carrés"), item(latex=rf"\hat x = {tex(x)}", text=f"x̂ = {txt(x.T)}"), primary=True)
        res.add(T("Équations normales"), [item(latex=rf"A^{{T}} A\, \hat x = A^{{T}} b", text="AᵀA x̂ = Aᵀb"),
                                          item(latex=rf"{tex(N)}\, \hat x = {tex(c)}", text=f"{txt(N)} x̂ = {txt(c.T)}")])
        rn = sp.sqrt(sp.nsimplify((r.T * r)[0]))
        res.add(T("Résidu"), [item(latex=rf"b - A\hat x = {tex(r)}", text=f"b − A x̂ = {txt(r.T)}"),
                              item(latex=rf"\lVert b - A\hat x \rVert = {tex(rn)}" + (rf" \approx {sp.N(rn, 6)}" if not rn.is_Rational else ""),
                                   text=f"‖b − A x̂‖ = {txt(rn)}")])
        if A.cols == 2 and all(v == 1 for v in A[:, 0]):
            res.add(T("Lien avec la régression"), note(T("Avec une colonne de 1, c'est la droite de régression y = %(a)s + %(b)s x "
                                                         "des points (A[i,2], b[i]).", a=txt(x[0]), b=txt(x[1]))))
        return True
    m = (re.match(r"^(?:une\s+)?(?:base|dimension|rang)\s+(?:du\s+sous-espace\s+|de\s+(?:l'\s*espace\s+|la\s+famille\s+)?)?"
                  r"(?:engendr[eé]\s+par\s+)?(.+)$", t, re.I)
         or re.match(r"^(?:a\s+|the\s+)?(?:basis|dimension|rank)\s+(?:of|for)\s+(?:the\s+(?:subspace|space|family)\s+)?(?:spanned\s+by\s+)?(.+)$", t, re.I))
    if re.match(r"^(?:le\s+)?rang\s+de\s+(?:la\s+famille|des\s+vecteurs)\s", t, re.I):
        m = None                        # the older rank-of-a-family handler answers these
    if m and (re.match(r"^(?:vect|span)\s*[({]", m.group(1).strip(), re.I) or re.search(r"engendr|spanned", t, re.I)
              or re.match(r"^\(.+\)\s*,\s*\(", m.group(1).strip())):
        body = m.group(1).strip()
        vs = _span_vectors(body) or _vectors_arg(body)
        if not vs or len({v.rows for v in vs}) != 1:
            return False
        A = sp.Matrix.hstack(*vs)
        _, piv = A.rref()
        r = len(piv)
        res.interpretation(r"\operatorname{Vect}(" + ", ".join(_vtex(list(v)) for v in vs) + ")", "Vect(" + ", ".join(_vtxt(list(v)) for v in vs) + ")")
        size_first = re.match(r"^(?:dimension|rang|rank)", t, re.I) is not None
        dim_item = item(latex=str(r), text=str(r), caption=T("rang de la famille de %(n)s vecteurs", n=len(vs)))
        if size_first:
            res.add(T("Dimension"), dim_item, primary=True)
        res.add(T("Base"), _basis_items([vs[i] for i in piv]) or note(T("Le sous-espace est réduit au vecteur nul.")), primary=not size_first)
        if not size_first:
            res.add(T("Dimension"), dim_item)
        if r < len(vs):
            extra = [i for i in range(len(vs)) if i not in piv]
            rows = []
            R, _ = A.rref()
            for j in extra:
                comb = [(R[k, j], piv[k]) for k in range(r) if R[k, j] != 0]
                rhs = " + ".join((rf"{tex(c)}\,v_{{{i + 1}}}" if c != 1 else f"v_{{{i + 1}}}") for c, i in comb) or "0"
                rhs_t = " + ".join((f"{txt(c)} v{i + 1}" if c != 1 else f"v{i + 1}") for c, i in comb) or "0"
                rows.append(item(latex=rf"v_{{{j + 1}}} = {rhs}".replace("+ -", "- "), text=f"v{j + 1} = {rhs_t}".replace("+ -", "- ")))
            res.add(T("Vecteurs superflus"), rows)
        return True
    m = (re.match(r"^(?:le\s+)?changement\s+de\s+base\s+(?:de\s+|du\s+vecteur\s+|pour\s+)(.+?)\s+(?:dans|vers)\s+la\s+base\s+(.+)$", t, re.I)
         or re.match(r"^(?:express|write)\s+(.+?)\s+in\s+the\s+basis\s+(.+)$", t, re.I)
         or re.match(r"^change\s+(?:of\s+)?basis\s+(?:of|for)\s+(.+?)\s+(?:in|into|to)\s+the\s+basis\s+(.+)$", t, re.I))
    if m:
        return handle_linear_algebra_extras(pick(f"coordonnées de {m.group(1)} dans la base {m.group(2)}",
                                                 f"coordinates of {m.group(1)} in the basis {m.group(2)}"), res)
    return False


def handle_linear_algebra_extras(q, res):
    m = (re.match(r"^(?:l'\s*)?image\s+(?:de\s+(?:la\s+matrice\s+)?)" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:column\s+space|range|image)\s+of\s+(?:the\s+matrix\s+)?" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase):
            return False
        basis = M.columnspace()
        res.interpretation(rf"\operatorname{{Im}} {tex(M)}", f"Im {m.group(1)}")
        res.add(T("Base de l'image"), [item(b) for b in basis] or note(T("Image réduite à {0}.")), primary=True)
        res.add(T("Rang"), item(latex=str(M.rank()), text=str(M.rank()), caption=T("dimension de l'image")))
        return True
    m = (re.match(r"^(?:une\s+)?base\s+du\s+noyau\s+(?:de\s+(?:la\s+matrice\s+)?)" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+|a\s+)?(?:null\s*space|kernel)\s+basis\s+(?:of\s+|for\s+)?(?:the\s+matrix\s+)?" + _MAT + "$", q, re.I)
         or re.match(r"^(?:a\s+|the\s+)?basis\s+(?:of|for)\s+the\s+(?:null\s*space|kernel)\s+of\s+" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        ns = M.nullspace()
        res.interpretation(rf"\ker {tex(M)}", f"ker {m.group(1)}")
        res.add(T("Base du noyau"), [item(v) for v in ns] or note(T("Le noyau est réduit au vecteur nul.")), primary=True)
        res.add(T("Dimension"), item(latex=str(len(ns)), text=str(len(ns)),
                                     caption=T("théorème du rang : %(n)s = %(r)s + %(k)s", n=M.cols, r=M.rank(), k=len(ns))))
        return True
    # linear independence of a family
    m = (re.match(r"^(?:les\s+vecteurs\s+|la\s+famille\s+)?(.+?)\s+(?:sont[- ]ils|est[- ]elle|forment[- ]ils\s+une\s+famille)\s+(libres?|li[eé]e?s?|"
                  r"lin[eé]airement\s+ind[eé]pendants)$", q, re.I)
         or re.match(r"^are\s+(?:the\s+vectors\s+)?(.+?)\s+linearly\s+(independent|dependent)$", q, re.I)
         or re.match(r"^(?:is\s+the\s+(?:set|family)\s+)?(.+?)\s+linearly\s+(independent|dependent)\??$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs or len({v.rows for v in vs}) != 1:
            raise ParseError(T("Donnez des vecteurs de même taille, par ex. « (1,2,3), (4,5,6) »."))
        A = sp.Matrix.hstack(*vs)
        r = A.rank()
        free = r == len(vs)
        res.interpretation(", ".join(tex(sp.Matrix(v).T) for v in vs), ", ".join(str(list(v)) for v in vs))
        asks_dependent = re.match(r"(?:lie|dep)", strip_accents(m.group(2).lower())) is not None   # « sont-ils liés », "dependent"
        if asks_dependent:
            verdict = (T("Non : la famille est libre (linéairement indépendante).") if free else
                       T("Oui : la famille est liée (linéairement dépendante)."))
        else:
            verdict = (T("Oui : la famille est libre (linéairement indépendante).") if free else
                       T("Non : la famille est liée (linéairement dépendante)."))
        res.add(T("Résultat"), note(verdict), primary=True)
        res.add(T("Rang"), item(latex=f"{r}", text=str(r), caption=T("rang de la matrice des vecteurs (%(n)s vecteurs)", n=len(vs))))
        if not free:
            c = A.nullspace()[0]
            c = c * sp.lcm([sp.fraction(t)[1] for t in c])
            names = [f"v_{i + 1}" for i in range(len(vs))]
            rel = ""
            for ci, nm in zip(c, names):
                if ci == 0:
                    continue
                body = nm if abs(ci) == 1 else f"{tex(abs(ci))}\\,{nm}"
                rel += (f" - {body}" if ci < 0 else f" + {body}") if rel else (f"-{body}" if ci < 0 else body)
            res.add(T("Relation de dépendance"), item(latex=rel + " = 0", text=txt(c.T)))
        if A.is_square:
            res.add(T("Déterminant"), item(A.det()))
        return True
    m = (re.match(r"^(?:le\s+)?rang\s+de\s+(?:la\s+famille|des\s+vecteurs)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?rank\s+of\s+(?:the\s+(?:vectors|family)\s+)(.+)$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs:
            return False
        A = sp.Matrix.hstack(*vs)
        res.interpretation(", ".join(tex(v.T) for v in vs), m.group(1))
        res.add(T("Rang"), item(latex=str(A.rank()), text=str(A.rank())), primary=True)
        res.add(T("Base extraite"), [item(v) for v in A.columnspace()])
        return True
    # coordinates in a basis
    m = (re.match(r"^(?:les\s+)?coordonn[eé]es\s+(?:de\s+|du\s+vecteur\s+)(.+?)\s+dans\s+la\s+base\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?coordinates\s+of\s+(.+?)\s+(?:in|with\s+respect\s+to)\s+the\s+basis\s+(.+)$", q, re.I))
    if m:
        v = _vector(m.group(1).strip())
        B = _vectors_arg(m.group(2))
        if v is None or not B or len(B) != v.rows or any(b.rows != v.rows for b in B):
            raise ParseError(T("Donnez un vecteur et une base de même dimension."))
        P = sp.Matrix.hstack(*B)
        if P.det() == 0:
            raise ParseError(T("Ces vecteurs ne forment pas une base."))
        c = P.solve(v)
        res.interpretation(T(r"%(v)s \text{ dans la base } %(b)s", v=tex(v.T), b=", ".join(tex(b.T) for b in B)), q)
        res.add(T("Coordonnées"), item(latex=tex(c.T), text=str(list(c))), primary=True)
        res.add(T("Vérification"), item(latex=" + ".join(f"{paren_tex(ci)}\\,{tex(b.T)}" for ci, b in zip(c, B)) + f" = {tex(v.T)}",
                                        text=" + ".join(f"{ci}·{list(b)}" for ci, b in zip(c, B))))
        res.add(T("Matrice de passage"), item(latex=f"P = {tex(P)}", text=str(P.tolist()), caption=T("les vecteurs de la base en colonnes")))
        return True
    # scalar triple product
    m = (re.match(r"^(?:le\s+)?produit\s+mixte\s+(?:de\s+|des\s+vecteurs\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:scalar\s+)?triple\s+product\s+of\s+(.+)$", q, re.I))
    if m:
        vs = _vectors_arg(m.group(1))
        if not vs or len(vs) != 3 or any(v.rows != 3 for v in vs):
            raise ParseError(T("Trois vecteurs de dimension 3 sont attendus."))
        u, v, w = vs
        d = sp.Matrix.hstack(u, v, w).det()
        res.interpretation(rf"[{tex(u.T)}, {tex(v.T)}, {tex(w.T)}]", m.group(1))
        res.add(T("Résultat"), item(latex=rf"\vec u \cdot (\vec v \wedge \vec w) = {tex(d)}", text=str(d)), primary=True)
        res.add(T("Interprétation géométrique"), note(T("Volume du parallélépipède construit sur ces vecteurs : %(v)s.", v=abs(d))
                                                      if d != 0 else T("Les trois vecteurs sont coplanaires.")))
        return True
    # cofactor matrix / adjugate
    m = (re.match(r"^(?:la\s+)?(?:comatrice|matrice\s+des\s+cofacteurs)\s+(?:de\s+)?" + _MAT + "$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:cofactor\s+matrix|matrix\s+of\s+cofactors|comatrix)\s+of\s+" + _MAT + "$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        if not isinstance(M, sp.MatrixBase) or not M.is_square:
            raise ParseError(T("Une matrice carrée est attendue."))
        C = M.cofactor_matrix()
        res.interpretation(rf"\operatorname{{com}} {tex(M)}", f"com {m.group(1)}")
        res.add(T("Comatrice"), item(C), primary=True)
        res.add(T("Adjointe (transposée de la comatrice)"), item(C.T))
        d = M.det()
        if d != 0:
            res.add(T("Inverse"), item(latex=rf"A^{{-1}} = \frac{{1}}{{\det A}}\,{{}}^t\!\operatorname{{com}}(A) = {tex(M.inv())}",
                                       text=str(M.inv().tolist())))
        return True
    return False


# ================================================================== matrix commands, more linear algebra

_MATRIX_OPS = {
    "det": r"determinant|d[eé]terminant|det",
    "inv": r"inverse|inverser|inverse\s+matrix|matrice\s+inverse",
    "transpose": r"transpose|transpos[eé]e",
    "eigenvals": r"eigenvalues?|valeurs\s+propres",
    "eigenvects": r"eigenvectors?|vecteurs\s+propres",
    "rank": r"rank|rang",
    "trace": r"trace",
    "rref": r"rref|row\s+reduce|[eé]chelonn[eé]e\s+r[eé]duite|[eé]chelonner|forme\s+[eé]chelonn[eé]e",
    "charpoly": r"characteristic\s+polynomial|polyn[oô]me\s+caract[eé]ristique",
    "nullspace": r"kernel|null\s*space|noyau",
    "diag": r"diagonali[sz]e[r]?|diagonalisation|diagonalization",
    "lu": r"(?:d[eé]composition|factori[sz]ation)\s+lu|lu(?:\s+(?:decomposition|factori[sz]ation))?",
    "qr": r"(?:d[eé]composition|factori[sz]ation)\s+qr|qr(?:\s+(?:decomposition|factori[sz]ation))?",
    "svd": r"svd|singular\s+value\s+decomposition|singular\s+values|d[eé]composition\s+en\s+valeurs\s+singuli[eè]res|"
           r"valeurs\s+singuli[eè]res",
    "jordan": r"(?:forme|r[eé]duite|d[eé]composition)\s+de\s+jordan|jordan(?:\s+(?:normal\s+)?(?:form|decomposition))?",
}


def handle_matrix_command(q, res):
    for key, pattern in _MATRIX_OPS.items():
        m = _cmd(q, pattern)
        if m and re.search(r"[\[{]", m.group(1)):
            M = parse_math(m.group(1))
            if not isinstance(M, sp.MatrixBase):
                raise ParseError(T("Une matrice est attendue, par ex. [[1,2],[3,4]]."))
            matrix_pods(M, m.group(1), res, primary=key)
            return True
    return False


def handle_linear_algebra_more(q, res):
    low = q.lower().replace("’", "'").strip()
    # « trace de A^2 avec A = [[1,2],[3,4]] »: substitute capital-letter matrices, then answer the rewritten query
    m = re.match(r"^(.+?)\s*,?\s+(?:avec|o[uù]|pour|with|where|for)\s+((?:[A-Z]\s*=\s*\[\[.+?\]\]\s*(?:,|\s+et\s+|\s+and\s+)?\s*)+)$", q)
    if m:
        body, defs = m.group(1), m.group(2)
        pairs = re.findall(r"([A-Z])\s*=\s*(\[\[.*?\]\])", defs)
        if pairs:
            for name, val in pairs:
                body = re.sub(rf"(?<![A-Za-z]){name}(?![A-Za-z])", f"({val})", body)
            for h in HANDLERS:
                if h is not handle_linear_algebra_more and h(body, res):
                    return True
            return False
    # FR « équation de la droite de régression des points … », « coefficient de corrélation de … »
    m = re.match(r"^(?:l'\s*)?[eé]quation\s+de\s+la\s+(droite\s+de\s+r[eé]gression.+)$", low)
    if m:
        return handle_regression(m.group(1), res)
    # covariance of paired data: population (÷ n) and sample (÷ n − 1)
    m = (re.match(r"^(?:la\s+)?covariance\s+(?:empirique\s+)?(?:de\s+|des\s+points\s+|entre\s+)?(?=\()(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:sample\s+)?covariance\s+(?:of\s+|between\s+|for\s+)?(?:the\s+points\s+)?(?=\()(.+)$", q, re.I))
    if m:
        pts = [_point(p.strip(), 2) for p in split_top(m.group(1), (",", ";"))]
        if not pts or any(p is None for p in pts) or len(pts) < 2:
            return False
        n = len(pts)
        mx, my = sum((p[0] for p in pts), S.Zero) / n, sum((p[1] for p in pts), S.Zero) / n
        sxy = sum(((a - mx) * (b - my) for a, b in pts), S.Zero)
        res.interpretation(", ".join(f"({tex(a)}, {tex(b)})" for a, b in pts), m.group(1))
        cp, cs = sp.nsimplify(sxy / n), sp.nsimplify(sxy / (n - 1))
        res.add(T("Covariance"), [item(latex=rf"\operatorname{{cov}}(x, y) = {tex(cp)}", text=f"cov(x, y) = {txt(cp)}",
                                       caption=T("population (division par n)")),
                                  item(latex=rf"s_{{xy}} = {tex(cs)}", text=f"s_xy = {txt(cs)}",
                                       caption=T("échantillon (division par n − 1)"))], primary=True)
        res.add(T("Formule"), item(latex=r"\operatorname{cov}(x, y) = \frac{1}{n} \sum (x_i - \bar x)(y_i - \bar y)",
                                   text="cov(x, y) = (1/n) Σ (xᵢ − x̄)(yᵢ − ȳ)"))
        res.add(T("Moyennes"), [item(latex=rf"\bar x = {tex(mx)}", text=f"x̄ = {txt(mx)}"),
                                item(latex=rf"\bar y = {tex(my)}", text=f"ȳ = {txt(my)}")])
        return True
    m = (re.match(r"^(?:le\s+)?coefficient\s+de\s+corr[eé]lation\s+(?:lin[eé]aire\s+)?(?:de\s+|des\s+points\s+|entre\s+)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?:pearson\s+)?correlation(?:\s+coefficient)?\s+(?:of|between|for)\s+(?:the\s+points\s+)?(.+)$", q, re.I))
    if m:
        pts = [_point(p.strip(), 2) for p in split_top(m.group(1), (",", ";"))]
        if not pts or any(p is None for p in pts) or len(pts) < 3:
            return False
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        mx, my = sum(xs, S.Zero) / n, sum(ys, S.Zero) / n
        sxy = sum(((a - mx) * (b - my) for a, b in zip(xs, ys)), S.Zero)
        sxx = sum(((a - mx) ** 2 for a in xs), S.Zero)
        syy = sum(((b - my) ** 2 for b in ys), S.Zero)
        if sxx == 0 or syy == 0:
            raise ParseError(T("Les valeurs ne doivent pas être toutes égales."))
        r = sp.nsimplify(sxy / sp.sqrt(sxx * syy))
        res.interpretation(", ".join(f"({tex(a)}, {tex(b)})" for a, b in pts), m.group(1))
        res.add(T("Coefficient de corrélation"), eq_item(Symbol("r"), r), primary=True)
        res.add(T("Coefficient de détermination"), eq_item(Symbol("r^2"), sp.nsimplify(r**2)))
        res.add(T("Covariance"), eq_item(Symbol("cov"), sp.nsimplify(sxy / n), caption=T("population")))
        strength = abs(float(r))
        res.add(T("Signification"), note(T("Corrélation forte.") if strength >= 0.8 else
                                          T("Corrélation modérée.") if strength >= 0.5 else T("Corrélation faible.")))
        res.pod(T("Nuage de points"), lambda: _dots([float(a) for a in xs], [float(b) for b in ys], "y", T("Nuage de points"), xlabel="x"),
                budget=4)
        return True
    # distance from a point to a plane (3D) or to a line (2D)
    m = (re.match(r"^(?:la\s+)?distance\s+(?:du\s+point\s+|de\s+)?(\(.+?\))\s+(?:au\s+plan|[aà]\s+la\s+droite|au\s+plan\s+d'[eé]quation|"
                  r"[aà]\s+la\s+droite\s+d'[eé]quation)\s+(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?distance\s+(?:from|between)\s+(?:the\s+point\s+)?(\(.+?\))\s+(?:to|and)\s+(?:the\s+)?(?:plane|line)\s+(.+)$", q, re.I))
    if m:
        rel = split_relation(m.group(2))
        if not rel or rel[1] not in ("=", "=="):
            return False
        e = sp.expand(parse_math(rel[0]) - parse_math(rel[2]))
        V = [v for v in (Symbol("x"), Symbol("y"), Symbol("z")) if v in e.free_symbols]
        dim = 3 if Symbol("z") in e.free_symbols else 2
        P = _point(m.group(1), dim)
        if P is None or not e.is_polynomial(*V) or sp.Poly(e, *V).total_degree() != 1:
            return False
        names = [Symbol("x"), Symbol("y"), Symbol("z")][:dim]
        coeffs = [e.coeff(v) for v in names]
        c0 = e.subs({v: 0 for v in names})
        num = sp.Abs(sum((a * p for a, p in zip(coeffs, P)), S.Zero) + c0)
        den = sp.sqrt(sum(a**2 for a in coeffs))
        d = sp.nsimplify(sp.simplify(num / den))
        res.interpretation(rf"d\left({tex(sp.Tuple(*P))},\ {tex(e)} = 0\right)", f"d({m.group(1)}, {txt(e)} = 0)")
        res.add(T("Distance"), eq_item(Symbol("d"), d), primary=True)
        abc = "a x_0 + b y_0 + c z_0 + d" if dim == 3 else "a x_0 + b y_0 + c"
        res.add(T("Formule"), item(latex=rf"d = \frac{{|{abc}|}}{{\sqrt{{a^2 + b^2{' + c^2' if dim == 3 else ''}}}}} = "
                                         rf"\frac{{{tex(num)}}}{{{tex(den)}}}",
                                   text=f"d = |{abc}| / √(a² + b²{' + c²' if dim == 3 else ''})"))
        t_ = (sum((a * p for a, p in zip(coeffs, P)), S.Zero) + c0) / (den**2)
        H = [sp.nsimplify(p - a * t_) for a, p in zip(coeffs, P)]
        res.add(T("Projeté orthogonal"), item(latex=tex(sp.Tuple(*H)), text=str(tuple(H))))
        return True
    # matrices: norms, condition number, Kronecker, positive definite, Cholesky, pseudo-inverse
    m = (re.match(r"^(?:la\s+)?(normes?|conditionnement|pseudo[- ]?inverse|d[eé]composition\s+de\s+cholesky|cholesky)\s+(?:de\s+(?:la\s+matrice\s+)?)?(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(?:the\s+)?(norms?|condition\s+number|pseudo[- ]?inverse|moore[- ]penrose\s+inverse|cholesky(?:\s+decomposition)?)\s+(?:of\s+(?:the\s+matrix\s+)?)?(\[\[.+\]\])$", q, re.I))
    if m:
        kind = m.group(1).lower()
        M = parse_math(m.group(2))
        if not isinstance(M, sp.MatrixBase):
            return False
        res.interpretation(tex(M), m.group(2))
        if kind.startswith("norm"):
            fro = sp.sqrt(sum(sp.Abs(v) ** 2 for v in M))
            one = max(sum(sp.Abs(M[i, j]) for i in range(M.rows)) for j in range(M.cols))
            inf = max(sum(sp.Abs(M[i, j]) for j in range(M.cols)) for i in range(M.rows))
            ev = (M.H * M).eigenvals()
            two = sp.sqrt(max(ev, key=lambda v: sp.N(v)))
            res.add(T("Normes"), [eq_item(Symbol("‖A‖_F"), sp.simplify(fro), caption=T("norme de Frobenius")),
                                   eq_item(Symbol("‖A‖_2"), sp.simplify(two), caption=T("norme spectrale (plus grande valeur singulière)")),
                                   eq_item(Symbol("‖A‖_1"), one, caption=T("max des sommes des colonnes")),
                                   eq_item(Symbol("‖A‖_∞"), inf, caption=T("max des sommes des lignes"))], primary=True)
            return True
        if kind.startswith(("conditionnement", "condition")):
            if M.rows != M.cols or M.det() == 0:
                res.add(T("Conditionnement"), note(T("La matrice n'est pas inversible : conditionnement infini.")), primary=True)
                return True
            lams = list((M.H * M).eigenvals())
            k2 = sp.simplify(sp.sqrt(sp.radsimp(max(lams, key=lambda v: sp.N(v)) / min(lams, key=lambda v: sp.N(v)))))
            Mi = M.inv()
            norm1 = lambda A: max(sum(sp.Abs(A[i, j]) for i in range(A.rows)) for j in range(A.cols))
            norminf = lambda A: max(sum(sp.Abs(A[i, j]) for j in range(A.cols)) for i in range(A.rows))
            # a matrix with decimal entries: decimal answers (not a huge exact fraction)
            exact_ = (lambda v: sp.Float(v, 12)) if M.has(sp.Float) else sp.nsimplify
            res.add(T("Conditionnement"), [eq_item(Symbol("κ_2"), sp.Float(k2, 12) if M.has(sp.Float) else k2, caption=T("σ_max / σ_min")),
                                           eq_item(Symbol("κ_1"), exact_(norm1(M) * norm1(Mi))),
                                           eq_item(Symbol("κ_∞"), exact_(norminf(M) * norminf(Mi)))], primary=True)
            res.add(T("Signification"), note(T("Plus le conditionnement est grand, plus la résolution de A X = B est sensible aux erreurs "
                                                "sur les données.")))
            return True
        if "inverse" in kind:
            Pm = sp.simplify(M.pinv())
            res.add(T("Pseudo-inverse de Moore-Penrose"), item(Pm), primary=True)
            res.add(T("Propriétés"), note(T("A A⁺ A = A et A⁺ A A⁺ = A⁺ ; si A est inversible, A⁺ = A⁻¹.")))
            return True
        if M.rows != M.cols or not M.is_symmetric():
            res.add(T("Décomposition de Cholesky"), note(T("La décomposition de Cholesky demande une matrice symétrique définie positive.")),
                    primary=True)
            return True
        if not all(sp.N(v) > 0 for v in M.eigenvals()):
            res.add(T("Décomposition de Cholesky"), note(T("La matrice n'est pas définie positive : pas de décomposition de Cholesky.")),
                    primary=True)
            return True
        Lc = M.cholesky()
        res.add(T("Décomposition de Cholesky"), item(latex=rf"L = {tex(Lc)},\quad A = L L^T", text=txt(Lc)), primary=True)
        res.add(T("Vérification"), item(latex=rf"L L^T = {tex(sp.simplify(Lc * Lc.T))}", text=txt(sp.simplify(Lc * Lc.T))))
        return True
    m = (re.match(r"^(?:le\s+)?produit\s+(?:de\s+)?kronecker\s+(?:de\s+)?(\[\[.+?\]\])\s+(?:et|par)\s+(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(?:the\s+)?kronecker\s+product\s+(?:of\s+)?(\[\[.+?\]\])\s+(?:and|with)\s+(\[\[.+\]\])$", q, re.I)
         or re.match(r"^(\[\[.+?\]\])\s*⊗\s*(\[\[.+\]\])$", q))
    if m:
        A, B = parse_math(m.group(1)), parse_math(m.group(2))
        if not (isinstance(A, sp.MatrixBase) and isinstance(B, sp.MatrixBase)):
            return False
        from sympy.physics.quantum import TensorProduct
        K = sp.Matrix(TensorProduct(A, B))
        res.interpretation(rf"{tex(A)} \otimes {tex(B)}", f"{m.group(1)} ⊗ {m.group(2)}")
        res.add(T("Produit de Kronecker"), item(K), primary=True)
        res.add(T("Dimensions"), note(f"{K.rows} × {K.cols}"))
        return True
    # (symmetric, orthogonal…: the matrix-property questions of handle_matrix_extras, with all the matrix pods)
    m = (re.match(r"^(\[\[.+\]\])\s+est[- ]elle\s+(d[eé]finie\s+positive|d[eé]finie\s+n[eé]gative|positive|semi[- ]d[eé]finie\s+positive)\s*\??$", q, re.I)
         or re.match(r"^(?:la\s+matrice\s+)?(\[\[.+\]\])\s+est[- ]elle\s+(d[eé]finie\s+positive)\s*\??$", q, re.I)
         or re.match(r"^is\s+(?:the\s+matrix\s+)?(\[\[.+\]\])\s+(positive\s+definite|negative\s+definite|positive\s+semi[- ]?definite)\s*\??$", q, re.I))
    if m:
        M = parse_math(m.group(1))
        what = m.group(2).lower()
        if not isinstance(M, sp.MatrixBase) or M.rows != M.cols:
            raise ParseError(T("Une matrice carrée est attendue."))
        res.interpretation(tex(M), m.group(1))
        if not M.is_symmetric():
            res.add(T("Résultat"), note(T("La matrice n'est pas symétrique : la question porte sur sa partie symétrique (A + A^T)/2.")),
                    primary=True)
            M = (M + M.T) / 2
        evs = M.eigenvals()
        vals = [sp.N(v) for v in evs]
        semi = "semi" in what
        neg_def = ("négative" in what or "negative" in what or "negative" in what.replace("é", "e")) and not semi
        if neg_def:
            ok = all(v < 0 for v in vals)
        elif semi:
            ok = all(v >= -1e-12 for v in vals)
        else:
            ok = all(v > 0 for v in vals)
        res.add(T("Résultat"), note(T("Oui.") if ok else T("Non.")), primary=True)
        res.add(T("Valeurs propres"), [item(latex=rf"\lambda = {tex(v)}", text=f"λ = {txt(v)}") for v in evs])
        minors = [sp.simplify(M[:k, :k].det()) for k in range(1, M.rows + 1)]
        res.add(T("Mineurs principaux dominants"), item(latex=r",\ ".join(rf"\Delta_{{{k}}} = {tex(d)}" for k, d in enumerate(minors, 1)),
                                                        text=", ".join(f"Δ{k} = {txt(d)}" for k, d in enumerate(minors, 1)),
                                                        caption=T("critère de Sylvester : tous > 0 ⇔ définie positive")))
        return True
    # quadratic forms
    m = (re.match(r"^(?:la\s+)?(signature|matrice|nature|r[eé]duction(?:\s+de\s+gauss)?)?\s*(?:de\s+la\s+)?forme\s+quadratique\s+(?:q\s*\(.*?\)\s*=\s*)?(.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(signature|matrix|nature)?\s*(?:of\s+the\s+)?quadratic\s+form\s+(?:q\s*\(.*?\)\s*=\s*)?(.+)$", q, re.I))
    if m:
        qf = _quadratic_form(m.group(2))
        if qf is None:
            raise ParseError(T("Une forme quadratique est attendue, par ex. x^2 + 2xy + 3y^2."))
        Q, V, e = qf
        kind = (m.group(1) or "matrice").lower()
        primary = "signature" if kind.startswith("sign") else "nature" if kind.startswith("nat") else "matrix"
        res.interpretation(tex(e), txt(e))
        _quadratic_form_pods(Q, V, e, res, primary)
        return True
    return False


# ================================================================== bilinear algebra (L2)
# quadratic forms (matrix, polar form, Gauss reduction, signature, rank, kernel, isotropic cone), orthogonal
# diagonalisation, orthogonal projection onto a subspace, orthogonal complement, Gram matrices, inner products of
# functions (L²)

_QF_ASK_FR = (r"signature|matrice|nature|rang|noyau|r[eé]duction(?:\s+de\s+gauss)?|r[eé]duite\s+de\s+gauss|"
              r"d[eé]composition\s+en\s+(?:somme\s+de\s+)?carr[eé]s|forme\s+polaire|forme\s+bilin[eé]aire\s+(?:sym[eé]trique\s+)?associ[eé]e|"
              r"c[oô]ne\s+isotrope")
_QF_ASK_EN = (r"signature|matrix|nature|rank|kernel|gauss(?:ian)?\s+reduction|polar\s+form|(?:symmetric\s+)?bilinear\s+form|"
              r"isotropic\s+cone|sum\s+of\s+squares")


def _qf_kind(ask):
    a = (ask or "").lower()
    for key, pat in (("signature", r"signature"), ("matrix", r"matri"), ("nature", r"nature"), ("rank", r"rang|rank"),
                     ("kernel", r"noyau|kernel"), ("gauss", r"gauss|carr|squares|r[eé]duction|r[eé]duite|reduce|complete"),
                     ("polar", r"polaire|polar|bilin"), ("cone", r"isotrop")):
        if re.search(pat, a):
            return key
    return "matrix"


def _qf_expr(text):
    """(expression, variables, matrix) of « q(x,y) = … », « la forme quadratique … », else None."""
    t = re.sub(r"^(?:de\s+|of\s+|for\s+|à\s+|in\s+)?(?:la\s+forme\s+quadratique\s+|the\s+quadratic\s+form\s+|q\s*:\s*)?", "",
               text.strip().rstrip("?").strip(), flags=re.I)
    t = re.sub(r"^q\s*\([^)]*\)\s*=\s*", "", t)
    t = re.sub(r"^q\s*=\s*", "", t)
    try:
        qf = _quadratic_form(t)
    except Exception:
        return None
    if qf is None:
        return None
    Q, V, e = qf
    return e, V, Q


def _gauss_reduction(e, V):
    """Gauss's algorithm: [(coefficient, linear form)] with q = Σ c L², and the steps."""
    e = sp.expand(e)
    left = list(V)
    out, steps = [], []
    while e != 0 and left:
        P = sp.Poly(e, *left)
        sq = next((v for v in left if P.coeff_monomial(v ** 2) != 0), None)
        if sq is not None:
            a = P.coeff_monomial(sq ** 2)
            B = sp.expand((e - a * sq ** 2 - e.subs(sq, 0)) / sq)          # coefficient of sq, linear in the others
            L = sq + B / (2 * a)
            rest = sp.expand(e - a * L ** 2)
            steps.append(st.Step(T("Termes en %(v)s : on complète le carré.", v=rf"\({tex(sq)}\)"),
                                 rf"{tex(a * sq ** 2 + B * sq)} = {tex(a)}\left({tex(L)}\right)^2 {('-' if (B ** 2 / (4 * a)).could_extract_minus_sign() is False else '+')} "
                                 rf"{tex(sp.expand(abs(1) * B ** 2 / (4 * a)) if not (B ** 2 / (4 * a)).could_extract_minus_sign() else sp.expand(-B ** 2 / (4 * a)))}"
                                 if B != 0 else rf"{tex(a * sq ** 2)} = {tex(a)}\,{tex(sq)}^2"))
            out.append((a, L))
            e = rest
            left.remove(sq)
            continue
        # no square left: c·u·v with a cross term, then u v = ¼((u + v)² − (u − v)²)
        pair = next(((u, v) for i, u in enumerate(left) for v in left[i + 1:] if P.coeff_monomial(u * v) != 0), None)
        if pair is None:
            break
        u, v = pair
        c = P.coeff_monomial(u * v)
        rest_uv = sp.expand(e - c * u * v)
        Bu = sp.expand(sp.diff(rest_uv, u))          # terms u·Bu (Bu free of u, v)
        Bv = sp.expand(sp.diff(rest_uv, v))
        D = sp.expand(rest_uv - u * Bu - v * Bv)
        U, W = u + Bv / c, v + Bu / c
        steps.append(st.Step(T("Pas de carré : on écrit %(t)s comme un produit, puis uv = ¼((u + v)² − (u − v)²).",
                               t=rf"\({tex(sp.expand(c * u * v + u * Bu + v * Bv))}\)"),
                             rf"{tex(sp.expand(c * u * v + u * Bu + v * Bv))} = {tex(c)}\left({tex(U)}\right)\left({tex(W)}\right) "
                             rf"- {paren_tex(sp.expand(Bu * Bv / c))}"))
        out += [(c / 4, sp.expand(U + W)), (-c / 4, sp.expand(U - W))]
        e = sp.expand(D - Bu * Bv / c)
        left = [w for w in left if w not in (u, v)]
    return out, steps


def _squares_tex(forms):
    parts = []
    for i, (c, L) in enumerate(forms):
        body = tex(L) if L.is_Symbol else rf"\left({tex(L)}\right)"
        coef = "" if c == 1 else "-" if c == -1 else tex(c)
        if coef and not (coef == "-") and not c.is_Integer:
            coef = (rf"\frac{{{tex(sp.fraction(c)[0])}}}{{{tex(sp.fraction(c)[1])}}}" if c.is_Rational else tex(c))
        term = f"{coef}{body}^2" if coef in ("", "-") else f"{coef}\\,{body}^2"
        if i and not term.startswith("-"):
            term = "+ " + term
        elif i:
            term = "- " + term[1:]
        parts.append(term)
    return " ".join(parts) or "0"


def _squares_txt(forms):
    parts = []
    for c, L in forms:
        body = txt(L) if L.is_Symbol else f"({txt(L)})"
        parts.append(f"{txt(c)}·{body}²" if c not in (1, -1) else (f"-{body}²" if c == -1 else f"{body}²"))
    return " + ".join(parts).replace("+ -", "- ") or "0"


def _qf_card(e, V, Q, res, primary):
    n = len(V)
    forms, steps = _gauss_reduction(e, V)
    ok = sp.expand(sum(c * L ** 2 for c, L in forms) - e) == 0
    pos = sum(1 for c, _ in forms if c > 0)
    neg = sum(1 for c, _ in forms if c < 0)
    rank = Q.rank()
    if ok and pos + neg != rank:
        ok = False
    if not ok:
        evs = Q.eigenvals()
        pos = sum(k for v, k in evs.items() if sp.N(v) > 1e-12)
        neg = sum(k for v, k in evs.items() if sp.N(v) < -1e-12)
    nature = (T("définie positive") if pos == n else T("définie négative") if neg == n else
              T("positive (non définie)") if neg == 0 else T("négative (non définie)") if pos == 0 else T("non définie (indéfinie)"))
    primes = [Symbol(f"{v}'") for v in V]
    polar = sp.expand((sp.Matrix(V).T * Q * sp.Matrix(primes))[0])
    ker = Q.nullspace()
    pods = {}
    pods["matrix"] = (T("Matrice de la forme quadratique"), item(latex=rf"A = {tex(Q)},\quad q(X) = X^T A X", text=txt(Q)))
    pods["polar"] = (T("Forme polaire"), item(latex=rf"B\left(({', '.join(map(tex, V))}), ({', '.join(map(tex, primes))})\right) = {tex(polar)}",
                                             text=f"B(X, X') = {txt(polar)}",
                                             caption=T("B(X, Y) = ½ (q(X + Y) − q(X) − q(Y)) = Xᵀ A Y")))
    if ok:
        pods["gauss"] = (T("Réduction de Gauss"), item(latex=rf"q = {_squares_tex(forms)}", text=f"q = {_squares_txt(forms)}",
                                                      caption=T("formes linéaires indépendantes")))
    pods["signature"] = (T("Signature"), item(latex=rf"({pos}, {neg})", text=f"({pos}, {neg})",
                                              caption=T("(nombre de carrés positifs, nombre de carrés négatifs)")))
    pods["rank"] = (T("Rang"), item(latex=rf"\operatorname{{rg}} q = {rank}" if pick("fr", "en") == "fr" else rf"\operatorname{{rank}} q = {rank}",
                                    text=f"{rank}", caption=T("rang de la matrice = nombre de carrés")))
    pods["kernel"] = (T("Noyau"), [item(latex=_vtex(v), text=_vtxt(v)) for v in ker] if ker else
                      item(latex=r"\ker q = \{0\}", text="{0}", caption=T("forme non dégénérée")))
    pods["nature"] = (T("Nature"), note(T("La forme est %(n)s.", n=nature)))
    if n == 2:
        x, y = V
        sols = sp.solve(e, y)
        real = [s for s in sols if s.is_real is not False and all(sp.im(sp.N(s.subs(x, 1))) == 0 for _ in [0])]
        if e.subs({x: 0, y: 1}) == 0:
            real.append(None)
        lines = [item(latex=rf"{tex(y)} = {tex(s)}", text=f"{y} = {txt(s)}") if s is not None else item(latex=rf"{tex(x)} = 0", text=f"{x} = 0")
                 for s in real]
        pods["cone"] = (T("Cône isotrope"), lines or item(latex=r"\{(0, 0)\}", text="{(0, 0)}", caption=T("seul le vecteur nul : q est définie")))
    elif primary == "cone":
        pods["cone"] = (T("Cône isotrope"), item(latex=rf"\left\{{X \mid {tex(e)} = 0\right\}}", text=f"q(X) = 0"))
    order = [primary or "nature"] + [k for k in ("gauss", "signature", "matrix", "polar", "rank", "kernel", "nature", "cone")
                                     if k != (primary or "nature")]
    for k in order:
        if k in pods:
            pod = res.add(pods[k][0], pods[k][1], primary=k == primary)
            if k == "gauss" and steps:
                res.attach_steps(pod, lambda: steps + [st.Step(T("D'où la réduction :"), rf"q = {_squares_tex(forms)}")])
    res.add(T("Valeurs propres"), [item(latex=rf"\lambda = {tex(v)}" + (rf"\ (\times {k})" if k > 1 else ""), text=f"λ = {txt(v)}")
                                   for v, k in Q.eigenvals().items()])
    return True


def _symmetric_matrix(text):
    t = text.strip()
    if not re.match(r"^(?:\[\s*\[|\{\s*\{|Matrix\()", t):
        return None
    M = parse_math(t)
    return M if isinstance(M, sp.MatrixBase) else None


def _orthogonal_diagonalisation(A, res):
    if A.rows != A.cols or A != A.T:
        raise ParseError(T("La diagonalisation en base orthonormée demande une matrice symétrique réelle."))
    if not all(x.is_real for x in A):
        raise ParseError(T("La diagonalisation en base orthonormée demande une matrice symétrique réelle."))
    cols, diag, rows = [], [], []
    for lam, mult, vecs in sorted(A.eigenvects(), key=lambda t: sp.N(t[0])):
        ortho = sp.GramSchmidt(vecs, True)
        for v in ortho:
            v = v.applyfunc(sp.radsimp)
            cols.append(v)
            diag.append(lam)
        rows.append(item(latex=rf"\lambda = {tex(lam)}\colon\ " + r",\ ".join(_vtex(v.applyfunc(sp.radsimp)) for v in ortho),
                         text=f"λ = {txt(lam)}{colon()}" + ", ".join(_vtxt(v) for v in ortho),
                         caption=T("base orthonormée du sous-espace propre") if mult > 1 else None))
    P = sp.Matrix.hstack(*cols)
    D = sp.diag(*diag)
    res.interpretation(rf"\text{{{T('diagonalisation en base orthonormée de')}}}\ {tex(A)}", f"{T('diagonalisation en base orthonormée de')} {txt(A)}")
    res.add(T("Diagonalisation orthogonale"), item(latex=rf"A = P D P^T,\quad P = {tex(P)},\quad D = {tex(D)}",
                                                   text=f"P = {txt(P)}, D = {txt(D)}"), primary=True)
    res.add(T("Vecteurs propres orthonormés"), rows)
    check = (P.T * P).applyfunc(sp.simplify)
    res.add(T("Vérification"), [item(latex=rf"P^T P = {tex(check)}", text=f"PᵀP = {txt(check)}", caption=T("P est orthogonale : P⁻¹ = Pᵀ")),
                                 item(latex=rf"P^T A P = {tex((P.T * A * P).applyfunc(sp.simplify))}",
                                      text=f"PᵀAP = {txt((P.T * A * P).applyfunc(sp.simplify))}")])
    res.add(T("Théorème spectral"), note(T("Une matrice symétrique réelle est diagonalisable en base orthonormée : ses sous-espaces "
                                           "propres sont orthogonaux entre eux.")))
    return True


def _span_vectors(text):
    """Vectors of « vect((1,1,0), (0,1,1)) », « span{(1,1,0)} », « la droite engendrée par (1,1,0) », or None."""
    t = text.strip()
    t = re.sub(r"^(?:F\s*=\s*)?(?:le\s+sous-espace\s+|the\s+subspace\s+)?(?:engendr[eé]\s+par\s+|spanned\s+by\s+)?", "", t, flags=re.I)
    m = re.match(r"^(?:vect|span)\s*[({]\s*(.+)\s*[)}]$", t, re.I)
    if m:
        t = m.group(1)
    else:
        m = re.match(r"^(?:la\s+droite|le\s+plan|the\s+line|the\s+plane)\s+(?:vectorielle\s+)?(?:engendr[eé]e?\s+par|dirig[eé]e\s+par|spanned\s+by)\s+(.+)$",
                     t, re.I)
        if not m:
            return None
        t = m.group(1)
    vs = _vectors_arg(t)
    return vs


def _plane_equation(text):
    """« le plan x + y + z = 0 » -> (normal, d) with n·X = d, or None."""
    m = re.match(r"^(?:le\s+plan|the\s+plane|plan|plane)\s*(?:\(?P\)?\s*)?(?:d'[eé]quation\s+|:\s*|with\s+equation\s+)?(.+=.+)$", text.strip(), re.I)
    if not m:
        return None
    lhs, rhs = m.group(1).split("=", 1)
    e = sp.expand(parse_math(lhs) - parse_math(rhs))
    xs = [Symbol(c) for c in "xyz"]
    if not e.free_symbols <= set(xs) or not e.free_symbols:
        return None
    P = sp.Poly(e, *xs)
    if P.total_degree() != 1:
        return None
    nvec = sp.Matrix([P.coeff_monomial(v) for v in xs])
    d = -P.coeff_monomial(1)
    return nvec, d


def _projection_onto(u, text, res, utext):
    plane = _plane_equation(text)
    if plane is not None and u.rows == 3:
        nvec, d = plane
        nn = nvec.dot(nvec)
        k = sp.simplify((u.dot(nvec) - d) / nn)
        p = (u - k * nvec).applyfunc(sp.simplify)
        dist = sp.simplify(abs(u.dot(nvec) - d) / sp.sqrt(nn))
        X = sp.Matrix(sp.symbols("x y z"))
        res.interpretation(rf"\text{{{T('projection orthogonale de')}}}\ {_vtex(u)}\ \text{{{T('sur le plan')}}}\ "
                           rf"{tex(sp.Eq(sp.expand((nvec.T * X)[0]), d))}", f"{T('projection orthogonale de')} {utext} {T('sur le plan')} {txt(sp.Eq(sp.expand((nvec.T * X)[0]), d))}")
        res.add(T("Projection"), item(latex=_vtex(p), text=_vtxt(p)), primary=True)
        res.add(T("Formule"), item(latex=rf"p = u - \frac{{u \cdot n - d}}{{n \cdot n}}\, n,\quad n = {_vtex(nvec)},\ \frac{{{tex(u.dot(nvec) - d)}}}{{{tex(nn)}}} = {tex(k)}",
                                   text=f"p = u − ((u·n − d)/(n·n)) n, n = {_vtxt(nvec)}"))
        res.add(T("Distance au plan"), eq_item(Symbol("d"), dist))
        return True
    vs = _span_vectors(text)
    if not vs or any(v.shape != u.shape for v in vs):
        return False
    A = sp.Matrix.hstack(*vs)
    basis = A.columnspace()
    B = sp.Matrix.hstack(*basis)
    G = B.T * B
    coeffs = G.inv() * B.T * u
    p = (B * coeffs).applyfunc(sp.simplify)
    dist = sp.simplify(sp.sqrt((u - p).dot(u - p)))
    res.interpretation(rf"\text{{{T('projection orthogonale de')}}}\ {_vtex(u)}\ \text{{{T('sur')}}}\ \operatorname{{vect}}\left({', '.join(_vtex(v) for v in vs)}\right)",
                       f"{T('projection orthogonale de')} {utext} {T('sur')} vect({', '.join(_vtxt(v) for v in vs)})")
    res.add(T("Projection"), item(latex=_vtex(p), text=_vtxt(p)), primary=True)
    res.add(T("Méthode"), [item(latex=rf"p = \sum_i \lambda_i v_i,\quad G \lambda = \left(\langle u, v_i\rangle\right)_i,\quad G = {tex(G)}",
                                text=f"G λ = (⟨u, v_i⟩), G = {txt(G)}", caption=T("équations normales : u − p est orthogonal à chaque v_i")),
                           item(latex=rf"\lambda = {_vtex(coeffs)}", text=f"λ = {_vtxt(coeffs)}")])
    res.add(T("Distance au sous-espace"), eq_item(Symbol("d"), dist))
    res.add(T("Composante orthogonale"), item(latex=_vtex((u - p).applyfunc(sp.simplify)), text=_vtxt(u - p)))
    return True


def _interval(text):
    m = re.fullmatch(r"\s*[\[\]]\s*(.+?)\s*[,;]\s*(.+?)\s*[\[\]]\s*", text)
    if not m:
        return None
    a, b = parse_math(m.group(1)), parse_math(m.group(2))
    if not (a.is_real and b.is_real and b > a):
        raise ParseError(T("Intervalle invalide."))
    return a, b


_L2 = r"(?:\s+(?:sur|on|over)\s+|\s+(?:dans|in)\s+L\s*\^?\s*2\s*\(\s*|\s+(?:dans|in)\s+L²\s*\(\s*)(?P<I>[\[\]][^\[\]]+[\[\]])\s*\)?(?:\s+(?:avec|with)\s+(?:le\s+poids|the\s+weight|weight)\s+(?:w\s*\(\s*x\s*\)\s*=\s*)?(?P<w>.+))?$"


def _fx(text):
    e = parse_math(re.sub(r"^[fgh]\s*\(\s*x\s*\)\s*=\s*", "", text.strip()))
    free = e.free_symbols
    if len(free) > 1:
        raise ParseError(T("Des fonctions d'une variable sont attendues."))
    return e.subs(next(iter(free)), Symbol("x")) if free else e


def handle_bilinear(q, res):
    q = q.strip().rstrip("?").strip()
    low = q.lower().replace("’", "'")
    x = Symbol("x")

    # ---- quadratic forms
    m = (re.match(r"^(?:la\s+|le\s+|une\s+)?(?P<ask>" + _QF_ASK_FR + r")\s+(?:de\s+|à\s+|d')?(?P<q>.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?(?P<ask>" + _QF_ASK_EN + r")\s+(?:of|associated\s+with|for|to)\s+(?P<q>.+)$", q, re.I)
         or re.match(r"^(?P<ask>r[eé]duire|d[eé]composer\s+en\s+(?:somme\s+de\s+)?carr[eé]s|[eé]crire\s+comme\s+(?:une\s+)?somme\s+de\s+carr[eé]s|"
                     r"reduce|diagonali[sz]e|complete\s+the\s+squares?\s+(?:for|in|of))\s+(?P<q>(?:la\s+forme\s+quadratique|the\s+quadratic\s+form|q\s*\().+)$",
                     q, re.I))
    if m and (re.search(r"forme\s+quadratique|quadratic\s+form|^\s*q\s*\(|^\s*q\s*=", m.group("q"), re.I)
              or re.search(r"gauss|carr|square|polaire|polar|bilin|isotrop", m.group("ask"), re.I)):
        qf = _qf_expr(m.group("q"))
        if qf is not None:
            e, V, Q = qf
            res.interpretation(rf"q({', '.join(map(tex, V))}) = {tex(e)}", f"q = {txt(e)}")
            return _qf_card(e, V, Q, res, _qf_kind(m.group("ask")))
    m = (re.match(r"^(?:la\s+forme\s+quadratique\s+|q\s*\([^)]*\)\s*=\s*)(?P<q>.+?)\s+est[- ]elle\s+(?P<p>.+)$", q, re.I)
         or re.match(r"^is\s+(?:the\s+quadratic\s+form\s+|q\s*\([^)]*\)\s*=\s*)(?P<q>.+?)\s+(?P<p>positive|negative|positive\s+definite|"
                     r"negative\s+definite|definite|degenerate|non-?degenerate|indefinite)$", q, re.I))
    if m:
        qf = _qf_expr(m.group("q"))
        if qf is None:
            return False
        e, V, Q = qf
        evs = Q.eigenvals()
        pos = sum(k for v, k in evs.items() if sp.N(v) > 1e-12)
        neg = sum(k for v, k in evs.items() if sp.N(v) < -1e-12)
        n = len(V)
        p = m.group("p").lower()
        if re.search(r"d[eé]g[eé]n[eé]r|degenerate", p):
            yes = (pos + neg < n) != bool(re.search(r"non", p))
        elif re.search(r"ind[eé]finie|indefinite", p):
            yes = pos > 0 and neg > 0
        elif re.search(r"n[eé]gative|negative", p):
            yes = neg == n if re.search(r"d[eé]finie|definite", p) else pos == 0
        elif re.search(r"positive", p):
            yes = pos == n if re.search(r"d[eé]finie|definite", p) else neg == 0
        else:
            yes = pos == n or neg == n
        res.interpretation(rf"q({', '.join(map(tex, V))}) = {tex(e)}", f"q = {txt(e)}")
        res.add(T("Résultat"), note(T("Oui.") if yes else T("Non.")), primary=True)
        return _qf_card(e, V, Q, res, None)

    # ---- orthogonal diagonalisation of a symmetric matrix
    m = (re.match(r"^(?:diagonaliser|diagonalisation\s+de)\s+(?:la\s+matrice\s+)?(?:sym[eé]trique\s+)?(?P<m>.+?)\s+(?:en|dans\s+une)\s+base\s+orthonorm[eé]e$", q, re.I)
         or re.match(r"^(?:diagonaliser|diagonalisation\s+de)\s+(?:en|dans\s+une)\s+base\s+orthonorm[eé]e\s+(?:la\s+matrice\s+)?(?P<m>.+)$", q, re.I)
         or re.match(r"^(?:la\s+)?diagonalisation\s+orthogonale\s+de\s+(?:la\s+matrice\s+)?(?P<m>.+)$", q, re.I)
         or re.match(r"^(?:orthogonally\s+diagonali[sz]e|(?:the\s+)?orthogonal\s+diagonali[sz]ation\s+of|(?:the\s+)?spectral\s+decomposition\s+of)\s+"
                     r"(?:the\s+(?:symmetric\s+)?matrix\s+)?(?P<m>.+)$", q, re.I)
         or re.match(r"^diagonali[sz]e\s+(?P<m>.+?)\s+(?:with|using|by)\s+an?\s+orthogonal\s+matrix$", q, re.I))
    if m:
        A = _symmetric_matrix(m.group("m"))
        if A is None:
            return False
        return _orthogonal_diagonalisation(A, res)

    # ---- orthogonal projection onto a plane or a span
    m = re.match(r"^(?:la\s+|the\s+)?(?:projection|projet[eé])\s+(?:orthogonale?\s+)?(?:de\s+|du\s+vecteur\s+|of\s+(?:the\s+vector\s+)?)?"
                 r"(?P<u>\(.+?\)|\[.+?\])\s+(?:sur|onto|on)\s+(?P<v>.+)$", q, re.I)
    if m and re.match(r"(?:le\s+plan|the\s+plane|plan|plane|vect|span|la\s+droite|the\s+line|F\s*=|le\s+sous-espace|the\s+subspace)",
                      m.group("v").strip(), re.I):
        u = _vector(m.group("u"))
        if u is None:
            return False
        return _projection_onto(u, m.group("v").strip(), res, m.group("u"))

    # ---- orthogonal complement
    m = (re.match(r"^(?:l'\s*)?(?:orthogonal|suppl[eé]mentaire\s+orthogonal)\s+(?:de\s+|du\s+)(?P<v>.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?orthogonal\s+complement\s+of\s+(?P<v>.+)$", q, re.I))
    if m:
        text = m.group("v").strip()
        plane = _plane_equation(text)
        vs = [plane[0]] if plane is not None and plane[1] == 0 else _span_vectors(text)
        if not vs:
            return False
        if plane is not None:
            res.interpretation(rf"\text{{{T('orthogonal de')}}}\ {tex(parse_math(text.split('=')[0].split(' ', 2)[-1]))} = 0",
                               f"{T('orthogonal de')} {text}")
            res.add(T("Orthogonal"), item(latex=rf"\operatorname{{vect}}{_vtex(vs[0])}", text=f"vect{_vtxt(vs[0])}",
                                          caption=T("la droite dirigée par le vecteur normal")), primary=True)
            return True
        A = sp.Matrix.vstack(*[v.T for v in vs])
        basis = A.nullspace()
        n = A.cols
        names = [Symbol(c) for c in "xyzt"][:n] if n <= 4 else list(sp.symbols(f"x1:{n + 1}"))
        X = sp.Matrix(names)
        eqs = [sp.Eq(sp.expand((v.T * X)[0]), 0) for v in vs]
        res.interpretation(rf"\left(\operatorname{{vect}}\left({', '.join(_vtex(v) for v in vs)}\right)\right)^\perp",
                           f"(vect({', '.join(_vtxt(v) for v in vs)}))⊥")
        res.add(T("Base de l'orthogonal"), [item(latex=_vtex(b), text=_vtxt(b)) for b in basis] or
                item(latex=r"\{0\}", text="{0}"), primary=True)
        res.add(T("Équations"), [item(e) for e in eqs], )
        res.add(T("Dimension"), item(latex=rf"\dim F^\perp = {n} - {A.rank()} = {len(basis)}", text=f"{len(basis)}"))
        return True

    # ---- Gram matrix
    m = (re.match(r"^(?:la\s+)?matrice\s+de\s+gram\s+(?:de\s+|des\s+vecteurs\s+)?(?P<v>.+)$", q, re.I)
         or re.match(r"^(?:the\s+)?gram\s+matrix\s+of\s+(?:the\s+vectors\s+)?(?P<v>.+)$", q, re.I))
    if m:
        text = m.group("v")
        mi = re.search(_L2, text, re.I)
        if mi:
            a, b = _interval(mi.group("I"))
            fs = [_fx(s) for s in split_top(re.sub(r"^\(|\)$", "", text[:mi.start()].strip()), (",", ";"))]
            G = sp.Matrix(len(fs), len(fs), lambda i, j: sp.integrate(fs[i] * fs[j], (x, a, b)))
            label = ", ".join(txt(f) for f in fs)
        else:
            vs = _vectors_arg(text)
            if not vs:
                return False
            G = sp.Matrix(len(vs), len(vs), lambda i, j: vs[i].dot(vs[j]))
            label = ", ".join(_vtxt(v) for v in vs)
        det = sp.simplify(G.det())
        res.interpretation(rf"\text{{{T('matrice de Gram de')}}}\ {label}", f"{T('matrice de Gram de')} {label}")
        res.add(T("Matrice de Gram"), item(latex=rf"G = \left(\langle v_i, v_j\rangle\right)_{{i,j}} = {tex(G)}", text=txt(G)), primary=True)
        res.add(T("Déterminant de Gram"), item(latex=rf"\det G = {tex(det)}", text=txt(det),
                                               caption=T("non nul : la famille est libre") if det != 0 else T("nul : la famille est liée")))
        return True

    # ---- inner products, norms, orthogonality and Gram–Schmidt for functions (L²)
    m = (re.match(r"^(?:le\s+)?produit\s+scalaire\s+(?:de\s+|entre\s+)?(?P<f>.+?)\s+(?:et|and)\s+(?P<g>.+?)" + _L2, q, re.I)
         or re.match(r"^(?:the\s+)?(?:l2\s+|L²\s+)?inner\s+product\s+(?:of\s+|between\s+)?(?P<f>.+?)\s+and\s+(?P<g>.+?)" + _L2, q, re.I)
         or re.match(r"^⟨\s*(?P<f>.+?)\s*,\s*(?P<g>.+?)\s*⟩" + _L2, q, re.I))
    mo = (re.match(r"^(?P<f>.+?)\s+et\s+(?P<g>.+?)\s+sont[- ](?:elles|ils)\s+orthogona(?:les|ux)" + _L2, q, re.I)
          or re.match(r"^are\s+(?P<f>.+?)\s+and\s+(?P<g>.+?)\s+orthogonal" + _L2, q, re.I))
    if m or mo:
        mm = m or mo
        if _vector(mm.group("f")) is not None:
            return False
        a, b = _interval(mm.group("I"))
        f, g = _fx(mm.group("f")), _fx(mm.group("g"))
        w = _fx(mm.group("w")) if mm.group("w") else sp.Integer(1)
        ip = sp.simplify(sp.integrate(f * g * w, (x, a, b)))
        nf, ng = sp.sqrt(sp.integrate(f ** 2 * w, (x, a, b))), sp.sqrt(sp.integrate(g ** 2 * w, (x, a, b)))
        wt = "" if w == 1 else rf"{paren_tex(w)}\,"
        res.interpretation(rf"\langle {tex(f)}, {tex(g)} \rangle = \int_{{{tex(a)}}}^{{{tex(b)}}} {wt}{paren_tex(f)}\,{paren_tex(g)}\,dx",
                           f"⟨{txt(f)}, {txt(g)}⟩ = ∫ [{txt(a)}, {txt(b)}]")
        if mo:
            res.add(T("Orthogonales ?"), note(T("Oui : ⟨f, g⟩ = 0.") if ip == 0 else T("Non : ⟨f, g⟩ = %(v)s ≠ 0.", v=txt(ip))), primary=True)
            res.add(T("Produit scalaire"), eq_item(sp.Symbol("⟨f, g⟩"), ip))
        else:
            res.add(T("Produit scalaire"), item(latex=rf"\langle f, g \rangle = {tex(ip)}" + (rf" \approx {tex(sp.N(ip, 10))}" if not ip.is_Rational else ""),
                                                text=f"⟨f, g⟩ = {txt(ip)}"), primary=True)
            res.add(T("Orthogonales ?"), note(T("Oui.") if ip == 0 else T("Non.")))
        if nf != 0 and ng != 0 and ip.is_number:
            c = sp.simplify(ip / (nf * ng))
            res.add(T("Normes et angle"), [item(latex=rf"\|f\| = {tex(sp.simplify(nf))},\quad \|g\| = {tex(sp.simplify(ng))}",
                                                text=f"‖f‖ = {txt(sp.simplify(nf))}, ‖g‖ = {txt(sp.simplify(ng))}"),
                                           item(latex=rf"\cos\theta = \frac{{\langle f, g\rangle}}{{\|f\|\,\|g\|}} = {tex(c)}" +
                                                (rf" \approx {tex(sp.N(c, 8))}" if not c.is_Rational else ""), text=f"cos θ = {txt(c)}",
                                                caption=T("inégalité de Cauchy-Schwarz : |cos θ| ≤ 1"))])
        return True
    m = (re.match(r"^(?:la\s+)?norme\s+(?:L\s*\^?\s*2\s+|L²\s+|quadratique\s+)?(?:de\s+)?(?P<f>.+?)" + _L2, q, re.I)
         or re.match(r"^(?:the\s+)?(?:L\s*\^?\s*2\s+|L²\s+)?norm\s+of\s+(?P<f>.+?)" + _L2, q, re.I))
    if m and _vector(m.group("f")) is None:
        a, b = _interval(m.group("I"))
        f = _fx(m.group("f"))
        w = _fx(m.group("w")) if m.group("w") else sp.Integer(1)
        sq = sp.simplify(sp.integrate(f ** 2 * w, (x, a, b)))
        nrm = sp.simplify(sp.sqrt(sq))
        res.interpretation(rf"\|{tex(f)}\|_2 = \sqrt{{\int_{{{tex(a)}}}^{{{tex(b)}}} {paren_tex(f)}^2\,dx}}", f"‖{txt(f)}‖₂ {pick('sur', 'on')} [{txt(a)}, {txt(b)}]")
        res.add(T("Norme"), eq_item(Symbol("‖f‖"), nrm, label="‖f‖"), primary=True)
        res.add(T("Carré de la norme"), item(latex=rf"\|f\|^2 = \int_{{{tex(a)}}}^{{{tex(b)}}} {paren_tex(f)}^2\,dx = {tex(sq)}",
                                             text=f"‖f‖² = {txt(sq)}"))
        return True
    m = (re.match(r"^(?:orthonormali[sz](?:er|e|ez)|orthonormalisation\s+(?:de\s+)?|(?:le\s+)?proc[eé]d[eé]\s+de\s+gram[- ]schmidt\s+(?:sur|pour|appliqu[eé]\s+[aà]|de)\s+|"
                  r"gram[- ]schmidt\s+(?:sur|de|on|to|of)\s+|(?:apply\s+)?gram[- ]schmidt\s+(?:on|to)\s+|orthonormali[sz]e\s+)(?:la\s+famille\s+|the\s+functions\s+|the\s+polynomials\s+)?"
                  r"(?P<fs>.+?)" + _L2, q, re.I))
    if m:
        a, b = _interval(m.group("I"))
        body = m.group("fs").strip()
        if body[:1] + body[-1:] in ("()", "{}", "[]"):
            vec = _vector(body)
            if vec is not None and not any(c.free_symbols for c in vec):
                return False
            body = body[1:-1]
        fs = [_fx(s) for s in split_top(re.sub(r"\s+(?:et|and)\s+", ", ", body), (",", ";"))]
        w = _fx(m.group("w")) if m.group("w") else sp.Integer(1)
        ip = lambda u, v: sp.integrate(sp.expand(u * v * w), (x, a, b))
        out, rows = [], []
        for f in fs:
            v = f - sum(ip(f, e) * e for e in out)
            v = sp.expand(v)
            nv = sp.sqrt(ip(v, v))
            if nv == 0:
                raise ParseError(T("La famille est liée : Gram-Schmidt s'arrête."))
            e = sp.expand(sp.radsimp(v / nv))
            out.append(e)
            rows.append(item(latex=rf"e_{{{len(out)}}} = {tex(sp.simplify(e))}", text=f"e{len(out)} = {txt(sp.simplify(e))}"))
        res.interpretation(rf"\text{{Gram-Schmidt}}\left({', '.join(map(tex, fs))}\right),\ \langle f, g\rangle = \int_{{{tex(a)}}}^{{{tex(b)}}} f g\,dx",
                           f"Gram-Schmidt({', '.join(map(txt, fs))}) {pick('sur', 'on')} [{txt(a)}, {txt(b)}]")
        res.add(T("Base orthonormée"), rows, primary=True)
        if a == -1 and b == 1 and w == 1:
            res.add(T("Remarque"), note(T("À un facteur près, ce sont les polynômes de Legendre.")))
        return True
    return False
