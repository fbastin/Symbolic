"""English for the step-by-step equations, systems, determinants and inverses (steps/algebra.py)."""

EN = {
    # ------------------------------------------------------------ solutions
    "Aucune solution.": "No solution.",
    "Solution(s) : %(s)s": "Solution(s): %(s)s",
    r"Solution(s) : %(s)s, avec \(k \in \mathbb{Z}\).": r"Solution(s): %(s)s, where \(k \in \mathbb{Z}\).",
    r"Solution(s) : %(s)s (et dans \(\mathbb{C}\) : %(c)s)": r"Solution(s): %(s)s (and in \(\mathbb{C}\): %(c)s)",
    r"%(a)s \quad\text{ou}\quad %(b)s": r"%(a)s \quad\text{or}\quad %(b)s",

    # ------------------------------------------------------------ linear and quadratic
    "Équation du premier degré : on isole %(v)s.": "Linear equation: isolate %(v)s.",
    "On factorise par %(v)s :": "Factor out %(v)s:",
    "Un produit est nul si et seulement si l'un de ses facteurs est nul :":
        "A product is zero if and only if one of its factors is zero:",
    "On isole %(v)s :": "Isolate %(v)s:",
    r"Un carré réel est positif : pas de solution réelle. Dans \(\mathbb{C}\) :":
        r"The square of a real number is nonnegative: no real solution. In \(\mathbb{C}\):",
    "On prend la racine carrée (deux signes possibles) :": "Take the square root (both signs):",
    r"Équation du second degré \(a%(v)s^2 + b%(v)s + c = 0\) avec \(a = %(a)s\), \(b = %(b)s\), \(c = %(c)s\).":
        r"Quadratic equation \(a%(v)s^2 + b%(v)s + c = 0\) with \(a = %(a)s\), \(b = %(b)s\), \(c = %(c)s\).",
    r"On calcule le discriminant \(\Delta = b^2 - 4ac\) :": r"Compute the discriminant \(\Delta = b^2 - 4ac\):",
    r"\(\Delta > 0\) : deux solutions réelles distinctes \(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\).":
        r"\(\Delta > 0\): two distinct real solutions \(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\).",
    r"\(\Delta = 0\) : une solution double \(x_0 = -\frac{b}{2a}\).":
        r"\(\Delta = 0\): one double root \(x_0 = -\frac{b}{2a}\).",
    r"\(\Delta < 0\) : pas de solution réelle ; deux solutions complexes conjuguées "
    r"\(z_{1,2} = \frac{-b \pm i\sqrt{-\Delta}}{2a}\).":
        r"\(\Delta < 0\): no real solution; two complex conjugate solutions "
        r"\(z_{1,2} = \frac{-b \pm i\sqrt{-\Delta}}{2a}\).",
    r"Formule générale \(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\) :":
        r"Quadratic formula \(x_{1,2} = \frac{-b \pm \sqrt{\Delta}}{2a}\):",

    # ------------------------------------------------------------ higher-degree polynomials
    "L'égalité est toujours vraie : tout nombre est solution.": "The equation always holds: every number is a solution.",
    "L'égalité est impossible : aucune solution.": "The equation never holds: no solution.",
    r"Produit nul : \(%(a)s = 0\) ou \(%(b)s = 0\).": r"Zero-product property: \(%(a)s = 0\) or \(%(b)s = 0\).",
    r"Produit nul : \(%(x)s = %(r)s\) ou \(%(q)s = 0\).": r"Zero-product property: \(%(x)s = %(r)s\) or \(%(q)s = 0\).",
    r"Équation bicarrée : on pose \(X = %(x)s^2\).": r"Biquadratic equation: let \(X = %(x)s^2\).",
    "On résout en X :": r"Solve for \(X\):",
    r"\(%(x)s^2 = %(v)s\) donne %(s)s": r"\(%(x)s^2 = %(v)s\) gives %(s)s",
    r"On cherche une racine évidente : \(P(%(r)s) = 0\), donc \(%(x)s = %(r)s\) est solution.":
        r"Look for a rational root: \(P(%(r)s) = 0\), so \(%(x)s = %(r)s\) is a solution.",
    r"On peut factoriser par \((%(f)s)\) (division euclidienne) :":
        r"Factor out \((%(f)s)\) (polynomial division):",

    # ------------------------------------------------------------ isolation
    "On ajoute %(t)s aux deux membres :": "Add %(t)s to both sides:",
    "On soustrait %(t)s aux deux membres :": "Subtract %(t)s from both sides:",
    "On divise les deux membres par %(a)s :": "Divide both sides by %(a)s:",
    "On passe à l'inverse :": "Take the reciprocal of both sides:",
    r"On élève au carré (une racine carrée vaut %(r)s \(\geq 0\)) :":
        r"Square both sides (the square root equals %(r)s \(\geq 0\)):",
    "Racine carrée positive :": "Positive square root:",
    "Racine carrée négative :": "Negative square root:",
    "Racine %(nth)s positive :": "Positive %(nth)s root:",
    "Racine %(nth)s négative :": "Negative %(nth)s root:",
    "On prend la racine %(nth)s (réelle) :": "Take the real %(nth)s root:",
    "On élève à la puissance %(p)s :": "Raise both sides to the power %(p)s:",
    r"On applique \(%(f)s\) aux deux membres :": r"Apply \(%(f)s\) to both sides:",
    r"On applique \(\ln\) aux deux membres (la fonction exponentielle est strictement positive) :":
        r"Apply \(\ln\) to both sides (the exponential function is always positive):",
    "On applique l'exponentielle aux deux membres :": "Exponentiate both sides:",
    r"\(\sin u = \sin %(pa)s\) : premier cas \(u = %(a)s + 2k\pi\) :":
        r"\(\sin u = \sin %(pa)s\): first case \(u = %(a)s + 2k\pi\):",
    r"Second cas \(u = \pi - %(pa)s + 2k\pi\) :": r"Second case \(u = \pi - %(pa)s + 2k\pi\):",
    r"\(\cos u = \cos %(pa)s\) : premier cas \(u = %(a)s + 2k\pi\) :":
        r"\(\cos u = \cos %(pa)s\): first case \(u = %(a)s + 2k\pi\):",
    r"Second cas \(u = -%(pa)s + 2k\pi\) :": r"Second case \(u = -%(pa)s + 2k\pi\):",
    r"\(\tan u = \tan %(pa)s\) donc \(u = %(a)s + k\pi\) :": r"\(\tan u = \tan %(pa)s\), so \(u = %(a)s + k\pi\):",
    "Deux cas sont possibles :": "There are two cases:",
    "%(n)s cas sont possibles :": "There are %(n)s cases:",
    "Cas %(k)s :": "Case %(k)s:",
    "Vérification : %(x)s = %(s)s ne convient pas (solution parasite).":
        "Check: %(x)s = %(s)s does not satisfy the equation (extraneous solution).",

    # ------------------------------------------------------------ square-root equations
    "On isole la racine carrée :": "Isolate the square root:",
    r"Condition : une racine carrée est positive, donc il faut \(%(o)s \geq 0\). On élève au carré :":
        r"Condition: a square root is nonnegative, so we need \(%(o)s \geq 0\). Square both sides:",
    "On regroupe les termes :": "Collect terms:",
    "On regroupe les termes (et on multiplie par −1) :": "Collect terms (and multiply by −1):",
    r"Vérification de \(%(x)s = %(c)s\) : elle convient.": r"Check \(%(x)s = %(c)s\): it satisfies the equation.",
    r"Vérification de \(%(x)s = %(c)s\) : elle ne convient pas (solution parasite introduite par l'élévation au carré).":
        r"Check \(%(x)s = %(c)s\): it does not satisfy the equation (extraneous solution introduced by squaring).",

    # ------------------------------------------------------------ rational equations
    "Valeurs interdites : le dénominateur %(d)s ne doit pas s'annuler, donc %(v)s.":
        "Excluded values: the denominator %(d)s must not be zero, so %(v)s.",
    "On réduit au même dénominateur et on garde le numérateur :":
        "Combine over a common denominator and keep the numerator:",
    "On regroupe tous les termes dans le membre de gauche :": "Move all terms to the left-hand side:",
    "On écarte les valeurs interdites : %(v)s.": "Discard the excluded values: %(v)s.",

    # ------------------------------------------------------------ linear systems (Gauss-Jordan)
    "L_{%(i)s}": "R_{%(i)s}",   # row name in the row operations: L for "ligne", R for "row"
    "Pivot de la colonne %(c)s : %(ops)s.": "Pivot in column %(c)s: %(ops)s.",
    "On annule les autres coefficients de la colonne %(c)s : %(ops)s.":
        "Eliminate the other entries in column %(c)s: %(ops)s.",
    r"On écrit le système sous forme de matrice augmentée \((A \mid b)\) :":
        r"Write the system as an augmented matrix \((A \mid b)\):",
    "Méthode du pivot de Gauss-Jordan :": "Gauss-Jordan elimination:",
    "Matrice échelonnée réduite :": "Reduced row echelon form:",
    r"La ligne %(i)s se lit \(0 = %(c)s\) : le système est incompatible, il n'a aucune solution.":
        r"Row %(i)s reads \(0 = %(c)s\): the system is inconsistent and has no solution.",
    "Rang %(r)s < %(n)s inconnues : infinité de solutions, les variables sans pivot sont libres.":
        "Rank %(r)s < %(n)s unknowns: infinitely many solutions; the variables without a pivot are free.",
    "On lit la solution :": "Read off the solution:",

    # ------------------------------------------------------------ determinants
    "Matrice 1×1 :": "1×1 matrix:",
    r"Pour une matrice 2×2 : \(\det\begin{pmatrix} a & b \\ c & d \end{pmatrix} = ad - bc\).":
        r"For a 2×2 matrix: \(\det\begin{pmatrix} a & b \\ c & d \end{pmatrix} = ad - bc\).",
    r"Mineur \(M_{1%(j)s}\) (on supprime la ligne 1 et la colonne %(j)s) :":
        r"Minor \(M_{1%(j)s}\) (delete row 1 and column %(j)s):",
    r"Développement selon la première ligne : \(\det A = a_{11} M_{11} - a_{12} M_{12} + a_{13} M_{13}\).":
        r"Cofactor expansion along the first row: \(\det A = a_{11} M_{11} - a_{12} M_{12} + a_{13} M_{13}\).",
    "On assemble :": "Putting it together:",
    r"On triangularise par le pivot de Gauss : \(L_i \leftarrow L_i - \lambda L_j\) ne change pas "
    r"le déterminant, un échange de lignes change son signe.":
        r"Reduce to triangular form by Gaussian elimination: \(R_i \leftarrow R_i - \lambda R_j\) leaves "
        r"the determinant unchanged, and a row swap changes its sign.",
    "Colonne %(c)s sans pivot : le déterminant est nul.": "No pivot in column %(c)s: the determinant is zero.",
    "Produit des coefficients diagonaux (%(n)s échange(s) de lignes) :":
        "Product of the diagonal entries (%(n)s row swap(s)):",

    # ------------------------------------------------------------ inverses
    r"\(\det A = 0\) : la matrice n'est pas inversible.": r"\(\det A = 0\): the matrix is not invertible.",
    r"Pour une matrice 2×2 : \(A^{-1} = \frac{1}{ad - bc}\begin{pmatrix} d & -b \\ -c & a \end{pmatrix}\).":
        r"For a 2×2 matrix: \(A^{-1} = \frac{1}{ad - bc}\begin{pmatrix} d & -b \\ -c & a \end{pmatrix}\).",
    "Déterminant :": "Determinant:",
    r"Méthode de Gauss-Jordan sur \((A \mid I)\) : quand la partie gauche devient \(I\), "
    r"la partie droite est \(A^{-1}\).":
        r"Gauss-Jordan elimination on \((A \mid I)\): once the left block becomes \(I\), "
        r"the right block is \(A^{-1}\).",
    "Opérations sur les lignes :": "Row operations:",
    "On lit l'inverse dans la partie droite :": "Read off the inverse from the right block:",
}
