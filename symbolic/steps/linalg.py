"""Step-by-step eigenvalues and eigenvectors, rank and kernel of a matrix."""

from __future__ import annotations

import sympy as sp

from ..i18n import T, pick
from .algebra import det_steps, gauss_jordan, mat_tex
from .core import NoSteps, Step, m, tex

_LAMBDA = sp.Symbol("lambda")


def _pivots(R, ncols):
    piv = []
    for i in range(R.shape[0]):
        j = next((j for j in range(ncols) if R[i, j] != 0), None)
        if j is not None:
            piv.append(j)
    return piv


def _kernel_from_rref(R, names):
    """Parametric solution of R X = 0 (R in reduced row echelon form): steps text and basis."""
    n = len(names)
    piv = _pivots(R, n)
    free = [j for j in range(n) if j not in piv]
    lines = []
    for i, j in enumerate(piv):
        rhs = -sum((R[i, k] * names[k] for k in free), sp.S.Zero)
        lines.append(f"{tex(names[j])} = {tex(rhs)}")
    basis = []
    for f in free:
        v = [sp.S.Zero] * n
        v[f] = sp.S.One
        for i, j in enumerate(piv):
            v[j] = -R[i, f]
        basis.append(sp.Matrix(v))
    return piv, free, lines, basis


def _integral(v):
    """Scale a rational vector to integer coordinates (same line)."""
    if all(c.is_Rational for c in v):
        k = sp.ilcm(*[sp.fraction(c)[1] for c in v])
        return v * k
    return v


def kernel_steps(M) -> list[Step]:
    M = sp.Matrix(M)
    rows, cols = M.shape
    if rows > 5 or cols > 5:
        raise NoSteps()
    names = list(sp.symbols(f"x1:{cols + 1}"))
    steps = [Step(T(r"Le noyau est l'ensemble des solutions de \(A X = 0\). On échelonne \(A\) :"), mat_tex(M))]
    R, ops = gauss_jordan(M, cols)
    steps.append(Step(T("Méthode du pivot de Gauss-Jordan :"), sub=ops, latex=mat_tex(R),
                      conclusion=T("Matrice échelonnée réduite :")))
    piv, free, lines, basis = _kernel_from_rref(R, names)
    if not free:
        steps.append(Step(T("Chaque colonne a un pivot : la seule solution est le vecteur nul."), r"\ker A = \{0\}"))
        return steps
    steps.append(Step(T("Variables libres : %(f)s. On exprime les variables à pivot :",
                        f=", ".join(m(names[j]) for j in free)),
                      r"\begin{cases}" + r" \\ ".join(lines) + r"\end{cases}" if lines else None))
    span = ", ".join(tex(b) for b in basis)
    steps.append(Step(T("En donnant la valeur 1 à une variable libre et 0 aux autres, on obtient une base du noyau :"),
                      rf"\ker A = \operatorname{{{pick('Vect', 'span')}}}\left({span}\right)"))
    if sp.Matrix.hstack(*basis).rank() != len(M.nullspace()) or any(M * b != sp.zeros(rows, 1) for b in basis):
        raise NoSteps()
    return steps


def rank_steps(M) -> list[Step]:
    M = sp.Matrix(M)
    rows, cols = M.shape
    if rows > 6 or cols > 6:
        raise NoSteps()
    R, ops = gauss_jordan(M, cols)
    r = len(_pivots(R, cols))
    if r != M.rank():
        raise NoSteps()
    return [Step(T("On échelonne la matrice (pivot de Gauss) : les opérations sur les lignes ne changent pas le rang."),
                 mat_tex(M)),
            Step(T("Opérations sur les lignes :"), sub=ops, latex=mat_tex(R), conclusion=T("Matrice échelonnée réduite :")),
            Step(T("Le rang est le nombre de lignes non nulles (de pivots) :"), rf"\operatorname{{rg}}(A) = {r}")]


def eigen_steps(M) -> list[Step]:
    M = sp.Matrix(M)
    n = M.shape[0]
    if n != M.shape[1] or n > 3:
        raise NoSteps()
    lam = _LAMBDA
    A = M - lam * sp.eye(n)
    steps = [Step(T(r"Les valeurs propres sont les racines du polynôme caractéristique \(\det(A - \lambda I)\)."),
                  rf"A - \lambda I = {mat_tex(A)}")]
    try:
        sub = det_steps(A)
    except NoSteps:
        sub = []
    char = sp.factor(sp.expand(A.det()))
    steps.append(Step(T("On calcule le déterminant :"), sub=sub,
                      latex=rf"\det(A - \lambda I) = {tex(sp.expand(A.det()))} = {tex(char)}" if sp.expand(A.det()) != char
                      else rf"\det(A - \lambda I) = {tex(char)}"))
    roots = sp.roots(sp.Poly(sp.expand(A.det()), lam))
    if sum(roots.values()) != n:
        raise NoSteps()
    vals = sorted(roots, key=lambda v: (sp.re(v), sp.im(v)))
    steps.append(Step(T("Valeurs propres (racines, avec leur multiplicité) :"),
                      r",\quad ".join(rf"\lambda = {tex(v)}" + (rf"\ (\times {roots[v]})" if roots[v] > 1 else "") for v in vals)))
    names = list(sp.symbols(f"x1:{n + 1}"))
    for v in vals:
        B = (M - v * sp.eye(n)).applyfunc(sp.simplify)
        R, ops = gauss_jordan(B, n)
        R = R.applyfunc(sp.nsimplify if all(e.is_Rational for e in B) else sp.simplify)
        piv, free, lines, basis = _kernel_from_rref(R, names)
        if not basis:
            raise NoSteps()
        basis = [_integral(sp.Matrix(b).applyfunc(sp.simplify)) for b in basis]
        if any((M * b - v * b).applyfunc(sp.simplify) != sp.zeros(n, 1) for b in basis):
            raise NoSteps()
        sub = [Step(T(r"On résout \((A - \lambda I) X = 0\) avec %(l)s :", l=m(sp.Eq(lam, v))), mat_tex(B))]
        if ops:
            sub.append(Step(T("Pivot de Gauss :"), sub=ops, latex=mat_tex(R), conclusion=T("Matrice échelonnée réduite :")))
        if lines:
            sub.append(Step(T("Variables libres : %(f)s.", f=", ".join(m(names[j]) for j in free)),
                            r"\begin{cases}" + r" \\ ".join(lines) + r"\end{cases}"))
        span = ", ".join(tex(b) for b in basis)
        steps.append(Step(T("Sous-espace propre pour %(v)s :", v=m(sp.Eq(lam, v))), sub=sub,
                          latex=rf"E_{{{tex(v)}}} = \operatorname{{{pick('Vect', 'span')}}}\left({span}\right)"))
    return steps
