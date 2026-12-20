"""English for the seventh round: number theory, counting, algebra and linear algebra extras, analysis and numerical
methods, statistics, linear programming, and the new step-by-step solutions (polynomials, arithmetic, analysis,
linear algebra, Bernoulli equations, variable powers)."""

EN = {
    # ------------------------------------------------------------ number theory
    "Un entier entre %(a)s et %(b)s est attendu.": "An integer between %(a)s and %(b)s is expected.",
    "Plus petite racine primitive": "Smallest primitive root",
    "Carrés modulo %(p)s": "Squares modulo %(p)s",
    "%(k)s carrés distincts modulo %(n)s": "%(k)s distinct squares modulo %(n)s",
    "Critère d'Euler": "Euler's criterion",
    "Produit de symboles de Legendre": "Product of Legendre symbols",
    "Le symbole de Legendre demande un nombre premier impair en bas.":
        "The Legendre symbol needs an odd prime at the bottom.",
    "%(a)s est un carré non nul modulo %(p)s.": "%(a)s is a nonzero square modulo %(p)s.",
    "%(a)s n'est pas un carré modulo %(p)s.": "%(a)s is not a square modulo %(p)s.",
    "%(p)s divise %(a)s.": "%(p)s divides %(a)s.",
    "Le symbole de Jacobi demande un entier impair positif en bas.":
        "The Jacobi symbol needs a positive odd integer at the bottom.",
    "racine primitive": "primitive root",
    "Toutes les racines primitives": "All primitive roots",
    "%(k)s racines = φ(φ(%(n)s))": "%(k)s roots = φ(φ(%(n)s))",
    "g est une racine primitive modulo n si ses puissances donnent tous les inversibles modulo n, c'est-à-dire si son "
    "ordre vaut φ(n) = %(p)s.":
        "g is a primitive root modulo n if its powers give every unit modulo n, that is, if its order is φ(n) = %(p)s.",
    "Il n'y a pas de racine primitive modulo %(n)s (il en existe seulement modulo 1, 2, 4, p^k et 2p^k, p premier impair).":
        "There is no primitive root modulo %(n)s (they exist only modulo 1, 2, 4, p^k and 2p^k, p an odd prime).",
    "Puissances de %(g)s": "Powers of %(g)s",
    "%(a)s n'est pas premier avec %(n)s : il n'a pas d'ordre multiplicatif.":
        "%(a)s is not coprime to %(n)s: it has no multiplicative order.",
    "%(k)s est le plus petit exposant k > 0 tel que %(a)s^k ≡ 1 (mod %(n)s) ; il divise φ(%(n)s) = %(p)s.":
        "%(k)s is the smallest exponent k > 0 such that %(a)s^k ≡ 1 (mod %(n)s); it divides φ(%(n)s) = %(p)s.",
    "Puissances successives": "Successive powers",
    "Table": "Table",
    "Une équation x^2 - D y^2 = 1 est attendue.": "An equation x^2 - D y^2 = 1 is expected.",
    "Une équation x^2 - D y^2 = 1 est attendue (D entier positif non carré).":
        "An equation x^2 - D y^2 = 1 is expected (D a positive integer that is not a square).",
    "Solution fondamentale": "Fundamental solution",
    "Solutions suivantes": "Next solutions",
    "Fraction continue de √%(d)s": "Continued fraction of √%(d)s",
    "nombres parfaits": "perfect numbers",
    "Oui : %(n)s est parfait.": "Yes: %(n)s is perfect.",
    "Non : %(n)s est abondant (somme des diviseurs stricts %(s)s > %(n)s).":
        "No: %(n)s is abundant (sum of proper divisors %(s)s > %(n)s).",
    "Non : %(n)s est déficient (somme des diviseurs stricts %(s)s < %(n)s).":
        "No: %(n)s is deficient (sum of proper divisors %(s)s < %(n)s).",
    "Un nombre parfait est égal à la somme de ses diviseurs stricts (6 = 1 + 2 + 3). Les nombres parfaits pairs sont "
    "exactement les 2^(p−1)(2^p − 1) avec 2^p − 1 premier (Euclide–Euler) ; on ne connaît aucun nombre parfait impair.":
        "A perfect number equals the sum of its proper divisors (6 = 1 + 2 + 3). The even perfect numbers are exactly the "
        "2^(p−1)(2^p − 1) with 2^p − 1 prime (Euclid–Euler); no odd perfect number is known.",
    "Aucun.": "None.",
    "Nombres premiers de Mersenne": "Mersenne primes",
    "Si 2^p − 1 est premier, alors p est premier ; la réciproque est fausse (2^11 − 1 = 2047 = 23 × 89).":
        "If 2^p − 1 is prime, then p is prime; the converse is false (2^11 − 1 = 2047 = 23 × 89).",
    "Nombre de partitions": "Number of partitions",
    "Liste des partitions": "List of partitions",
    "Premières valeurs": "First values",
    "Nombre de façons de parenthéser un produit de n + 1 facteurs, de chemins de Dyck de longueur 2n, d'arbres binaires "
    "à n nœuds…":
        "Number of ways to parenthesize a product of n + 1 factors, of Dyck paths of length 2n, of binary trees with "
        "n nodes…",
    "Nombre de partitions d'un ensemble à %(n)s éléments.": "Number of partitions of a set with %(n)s elements.",
    "Probabilité qu'une permutation n'ait aucun point fixe": "Probability that a permutation has no fixed point",
    "Nombre de permutations de %(n)s éléments ayant %(k)s cycles.": "Number of permutations of %(n)s elements with %(k)s cycles.",
    "Nombre de façons de partager un ensemble de %(n)s éléments en %(k)s parties non vides.":
        "Number of ways to split a set of %(n)s elements into %(k)s nonempty parts.",
    "μ(n) = 0 si n a un facteur carré ; sinon μ(n) = (−1)^k, où k est le nombre de facteurs premiers.":
        "μ(n) = 0 if n has a square factor; otherwise μ(n) = (−1)^k, where k is the number of prime factors.",
    "nombre premier suivant": "next prime",
    "nombre premier précédent": "previous prime",
    "Aucun nombre premier avant 2.": "No prime before 2.",
    "Écart": "Gap",
    "Théorème des nombres premiers": "Prime number theorem",
    "Triplets": "Triples",
    "… %(n)s triplets en tout.": "… %(n)s triples in all.",
    "primitif": "primitive",
    "Formule d'Euclide": "Euclid's formula",
    "Écritures": "Representations",
    "%(n)s ne s'écrit pas comme somme de deux carrés.": "%(n)s is not a sum of two squares.",
    "Théorème des deux carrés": "Sum of two squares theorem",
    "Un entier est somme de deux carrés si et seulement si chaque facteur premier de la forme 4k + 3 y apparaît avec un "
    "exposant pair.":
        "An integer is a sum of two squares if and only if each prime factor of the form 4k + 3 appears in it with an "
        "even exponent.",
    "Sommes de deux nombres premiers": "Sums of two primes",
    "%(n)s n'est pas somme de deux nombres premiers.": "%(n)s is not a sum of two primes.",
    "Nombre de décompositions": "Number of decompositions",
    "Conjecture de Goldbach": "Goldbach's conjecture",
    "Tout entier pair supérieur à 2 serait somme de deux nombres premiers (vérifié jusqu'à 4 × 10^18, non démontré).":
        "Every even integer greater than 2 would be a sum of two primes (checked up to 4 × 10^18, not proved).",
    "Oui : %(n)s est un nombre d'Armstrong.": "Yes: %(n)s is an Armstrong number.",
    "Non : %(n)s n'est pas un nombre d'Armstrong.": "No: %(n)s is not an Armstrong number.",
    "Un nombre à k chiffres est un nombre d'Armstrong s'il est égal à la somme des puissances k-ièmes de ses chiffres.":
        "A k-digit number is an Armstrong number if it equals the sum of the k-th powers of its digits.",
    "Formule de Legendre": "Legendre's formula",
    "Chaque zéro final vient d'un facteur 10 = 2 × 5 ; les facteurs 5 sont les moins nombreux, on les compte.":
        "Each trailing zero comes from a factor 10 = 2 × 5; the factors 5 are the fewer, so we count them.",
    # ------------------------------------------------------------ counting, permutations, graphs
    "Un chemin du coin inférieur gauche au coin supérieur droit, en avançant seulement vers la droite ou vers le haut, "
    "compte %(a)s pas horizontaux et %(b)s pas verticaux : on choisit la position des pas horizontaux.":
        "A path from the lower left corner to the upper right corner, moving only right or up, has %(a)s horizontal "
        "steps and %(b)s vertical steps: choose the positions of the horizontal steps.",
    "Explication": "Explanation",
    "Chaque élément est dans la partie ou n'y est pas : 2 choix par élément.":
        "Each element is in the subset or not: 2 choices per element.",
    "Ensemble trop grand.": "Set too large.",
    "Table de %(n)s": "Table of %(n)s",
    "Un cycle ne peut pas répéter un élément.": "A cycle cannot repeat an element.",
    "Permutation trop grande.": "Permutation too large.",
    "Une permutation de 1, 2, …, n est attendue, par ex. [3, 1, 2].": "A permutation of 1, 2, …, n is expected, e.g. [3, 1, 2].",
    "Décomposition en cycles disjoints": "Disjoint cycle decomposition",
    "Notation à deux lignes": "Two-line notation",
    "Nombre d'inversions": "Number of inversions",
    "la signature vaut (−1)^inversions": "the sign is (−1)^inversions",
    "permutation paire": "even permutation",
    "permutation impaire": "odd permutation",
    "Ordre": "Order",
    "ppcm des longueurs des cycles": "lcm of the cycle lengths",
    "Autres propriétés": "Other properties",
    "Les cycles sont composés de droite à gauche (le cycle de droite s'applique en premier).":
        "Cycles are composed from right to left (the rightmost cycle is applied first).",
    "Graphe complet à %(n)s sommets": "Complete graph on %(n)s vertices",
    "sommets": "vertices",
    "arêtes": "edges",
    "degré de chaque sommet": "degree of each vertex",
    "nombre chromatique": "chromatic number",
    "Dessin": "Drawing",
    "K_n est planaire si et seulement si n ≤ 4 ; il possède un cycle eulérien si et seulement si n est impair ; "
    "(n − 1)!/2 cycles hamiltoniens pour n ≥ 3.":
        "K_n is planar if and only if n ≤ 4; it has an Eulerian circuit if and only if n is odd; (n − 1)!/2 Hamiltonian "
        "cycles for n ≥ 3.",
    # ------------------------------------------------------------ algebra
    "Forme quadratique à coefficients réels attendue.": "A quadratic form with real coefficients is expected.",
    "Une forme quadratique est attendue, par ex. x^2 + 2xy + 3y^2.": "A quadratic form is expected, e.g. x^2 + 2xy + 3y^2.",
    "définie positive": "positive definite",
    "définie négative": "negative definite",
    "positive (non définie)": "positive semidefinite",
    "négative (non définie)": "negative semidefinite",
    "non définie (indéfinie)": "indefinite",
    "La forme est %(n)s.": "The form is %(n)s.",
    "Matrice de la forme quadratique": "Matrix of the quadratic form",
    "Signature": "Signature",
    "(nombre de valeurs propres > 0, nombre < 0)": "(number of eigenvalues > 0, number < 0)",
    "Réduction de Gauss (somme de carrés)": "Gauss reduction (sum of squares)",
    "Deux polynômes sont attendus, par ex. « résultant de x^2 - 1 et x - 2 ».":
        "Two polynomials are expected, e.g. “resultant of x^2 - 1 and x - 2”.",
    "Matrice de Sylvester": "Sylvester matrix",
    "Le résultant est nul si et seulement si les deux polynômes ont une racine commune (ou si leurs coefficients dominants "
    "s'annulent tous les deux).":
        "The resultant is zero if and only if the two polynomials have a common root (or both leading coefficients "
        "vanish).",
    "Un nombre algébrique ou une matrice est attendu.": "An algebraic number or a matrix is expected.",
    "Polynôme minimal": "Minimal polynomial",
    "Racines (conjugués)": "Roots (conjugates)",
    "Une liste de polynômes est attendue, par ex. « base de Gröbner de x^2 + y, x y - 1 ».":
        "A list of polynomials is expected, e.g. “Gröbner basis of x^2 + y, x y - 1”.",
    "Base de Gröbner (ordre lexicographique)": "Gröbner basis (lexicographic order)",
    "Ordre des variables": "Variable order",
    "Solutions du système": "Solutions of the system",
    "Une équation en une inconnue avec un paramètre est attendue.": "An equation in one unknown with a parameter is expected.",
    "Seules les équations de degré 1 ou 2 en l'inconnue sont discutées.":
        "Only equations of degree 1 or 2 in the unknown are discussed.",
    "Discussion": "Case analysis",
    "paramètre": "parameter",
    "tout réel est solution": "every real number is a solution",
    "aucune solution": "no solution",
    "discriminant": "discriminant",
    "deux solutions réelles": "two real solutions",
    "une solution double": "one double solution",
    "aucune solution réelle": "no real solution",
    "formules générales (Δ ≥ 0)": "general formulas (Δ ≥ 0)",
    "Une égalité en z est attendue, par ex. |z - 1| = 2.": "An equation in z is expected, e.g. |z - 1| = 2.",
    "Cercle de centre %(c)s et de rayon %(r)s.": "Circle with center %(c)s and radius %(r)s.",
    "Droite (la médiatrice des deux points).": "Line (the perpendicular bisector of the two points).",
    "Une équation à une inconnue est attendue.": "An equation in one unknown is expected.",
    "Nombre de solutions réelles": "Number of real solutions",
    "Nombre de racines complexes (avec multiplicité)": "Number of complex roots (with multiplicity)",
    "Avec multiplicité": "With multiplicity",
    "Valeurs approchées": "Approximate values",
    "Δ > 0 : trois racines réelles distinctes ; Δ < 0 : une seule": "Δ > 0: three distinct real roots; Δ < 0: only one",
    "Tableau de signes": "Sign chart",
    "S'annule en": "Zero at",
    "Positif sur": "Positive on",
    "Négatif sur": "Negative on",
    "Les variables %(v)s sont supposées réelles.": "The variables %(v)s are assumed to be real.",
    # ------------------------------------------------------------ linear algebra
    "Coefficient de corrélation": "Correlation coefficient",
    "Coefficient de détermination": "Coefficient of determination",
    "Les valeurs ne doivent pas être toutes égales.": "The values must not all be equal.",
    "Corrélation forte.": "Strong correlation.",
    "Corrélation modérée.": "Moderate correlation.",
    "Corrélation faible.": "Weak correlation.",
    "population": "population",
    "Nuage de points": "Scatter plot",
    "Projeté orthogonal": "Orthogonal projection",
    "Normes": "Norms",
    "norme de Frobenius": "Frobenius norm",
    "norme spectrale (plus grande valeur singulière)": "spectral norm (largest singular value)",
    "max des sommes des colonnes": "max of the column sums",
    "max des sommes des lignes": "max of the row sums",
    "Conditionnement": "Condition number",
    "σ_max / σ_min": "σ_max / σ_min",
    "La matrice n'est pas inversible : conditionnement infini.": "The matrix is not invertible: infinite condition number.",
    "Plus le conditionnement est grand, plus la résolution de A X = B est sensible aux erreurs sur les données.":
        "The larger the condition number, the more sensitive solving A X = B is to errors in the data.",
    "Pseudo-inverse de Moore-Penrose": "Moore-Penrose pseudoinverse",
    "A A⁺ A = A et A⁺ A A⁺ = A⁺ ; si A est inversible, A⁺ = A⁻¹.": "A A⁺ A = A and A⁺ A A⁺ = A⁺; if A is invertible, A⁺ = A⁻¹.",
    "Décomposition de Cholesky": "Cholesky decomposition",
    "La décomposition de Cholesky demande une matrice symétrique définie positive.":
        "The Cholesky decomposition needs a symmetric positive definite matrix.",
    "La matrice n'est pas définie positive : pas de décomposition de Cholesky.":
        "The matrix is not positive definite: no Cholesky decomposition.",
    "Produit de Kronecker": "Kronecker product",
    "La matrice n'est pas symétrique : la question porte sur sa partie symétrique (A + A^T)/2.":
        "The matrix is not symmetric: the question is about its symmetric part (A + A^T)/2.",
    "Oui.": "Yes.",
    "Non.": "No.",
    "Mineurs principaux dominants": "Leading principal minors",
    "critère de Sylvester : tous > 0 ⇔ définie positive": "Sylvester's criterion: all > 0 ⇔ positive definite",
    # ------------------------------------------------------------ analysis and numerical methods
    "de": "of",
    "Courbure": "Curvature",
    "Rayon de courbure": "Radius of curvature",
    "Résidu": "Residue",
    "Développement de Laurent": "Laurent expansion",
    "Le résidu est le coefficient de 1/(z − a) dans le développement de Laurent en a.":
        "The residue is the coefficient of 1/(z − a) in the Laurent expansion at a.",
    "Pôles": "Poles",
    "Aucun pôle.": "No pole.",
    "ordre": "order",
    "Une suite de la variable n est attendue.": "A sequence in the variable n is expected.",
    "Transformée unilatérale ; la série converge pour |z| assez grand (à l'extérieur du plus grand pôle).":
        "One-sided transform; the series converges for |z| large enough (outside the largest pole).",
    "Convention": "Convention",
    "Convolution causale (fonctions nulles pour t < 0), celle de la transformée de Laplace : L(f * g) = L(f) · L(g).":
        "Causal convolution (functions zero for t < 0), the one of the Laplace transform: L(f * g) = L(f) · L(g).",
    "Points fixes": "Fixed points",
    "Point fixe": "Fixed point",
    "Aucun point fixe trouvé.": "No fixed point found.",
    "Itérations x_{n+1} = f(x_n)": "Iterations x_{n+1} = f(x_n)",
    "Stabilité": "Stability",
    "|f'(x*)| ≈ %(d)s < 1 : point fixe attractif.": "|f'(x*)| ≈ %(d)s < 1: attracting fixed point.",
    "|f'(x*)| ≈ %(d)s ≥ 1 : point fixe répulsif ou neutre.": "|f'(x*)| ≈ %(d)s ≥ 1: repelling or neutral fixed point.",
    "Précisez le pas et la fin, par ex. « méthode d'Euler y' = y, y(0) = 1, h = 0.1 jusqu'à 1 ».":
        "Give the step and the end, e.g. “Euler method y' = y, y(0) = 1, h = 0.1 to 1”.",
    "Précisez l'équation et la condition initiale, par ex. « y' = y, y(0) = 1 ».":
        "Give the equation and the initial condition, e.g. “y' = y, y(0) = 1”.",
    "Pas invalide (au plus 2000 pas).": "Invalid step (at most 2000 steps).",
    "Valeur approchée": "Approximate value",
    "Schéma": "Scheme",
    "Comparaison avec la solution exacte": "Comparison with the exact solution",
    "erreur": "error",
    "Euler": "Euler",
    "exacte": "exact",
    "f(a) et f(b) ont le même signe : la dichotomie ne s'applique pas sur cet intervalle.":
        "f(a) and f(b) have the same sign: bisection does not apply on this interval.",
    "Principe": "Principle",
    "À chaque étape, on coupe l'intervalle en deux et on garde la moitié où f change de signe ; l'erreur est divisée par 2 "
    "à chaque itération (%(n)s itérations ici).":
        "At each step, the interval is cut in two and the half where f changes sign is kept; the error is halved at each "
        "iteration (%(n)s iterations here).",
    "Variables attendues : x, y (et z).": "Expected variables: x, y (and z).",
    "En coordonnées polaires : ∫∫ e^(−r²) r dr dθ = 2π · 1/2 = π ; c'est le carré de l'intégrale de Gauss.":
        "In polar coordinates: ∫∫ e^(−r²) r dr dθ = 2π · 1/2 = π; it is the square of the Gaussian integral.",
    "Plan tangent": "Tangent plane",
    "Le point n'est pas sur la surface.": "The point is not on the surface.",
    "Dérivée directionnelle": "Directional derivative",
    "Pente maximale": "Steepest slope",
    "La dérivée directionnelle est maximale dans la direction du gradient : ‖∇f‖ = %(g)s.":
        "The directional derivative is largest in the direction of the gradient: ‖∇f‖ = %(g)s.",
    "Démonstration": "Proof",
    "On calcule I² = ∫∫ e^(−x² − y²) dx dy en coordonnées polaires : ∫₀^{2π} ∫₀^∞ e^(−r²) r dr dθ = π, donc I = √π.":
        "Compute I² = ∫∫ e^(−x² − y²) dx dy in polar coordinates: ∫₀^{2π} ∫₀^∞ e^(−r²) r dr dθ = π, so I = √π.",
    "Le rectangle optimal est un carré de côté %(c)s, d'aire %(a)s.":
        "The optimal rectangle is a square of side %(c)s, with area %(a)s.",
    "On découpe des carrés de côté %(x)s aux coins : volume maximal %(v)s.":
        "Cut squares of side %(x)s at the corners: maximum volume %(v)s.",
    "Les courbes se coupent quand %(e)s, c'est-à-dire en %(p)s : ce sont les bornes.":
        "The curves meet when %(e)s, that is at %(p)s: these are the bounds.",
    # ------------------------------------------------------------ statistics and probability
    "Donnez autant d'effectifs observés que d'effectifs attendus (positifs).":
        "Give as many observed counts as (positive) expected counts.",
    "Statistique du khi-deux": "Chi-square statistic",
    "Degrés de liberté": "Degrees of freedom",
    "p-valeur": "p-value",
    "Conclusion au seuil de 5 %": "Conclusion at the 5% level",
    "χ² = %(c)s > %(k)s (valeur critique) : on rejette l'hypothèse d'adéquation.":
        "χ² = %(c)s > %(k)s (critical value): the goodness-of-fit hypothesis is rejected.",
    "χ² = %(c)s ≤ %(k)s (valeur critique) : on ne rejette pas l'hypothèse d'adéquation.":
        "χ² = %(c)s ≤ %(k)s (critical value): the goodness-of-fit hypothesis is not rejected.",
    "Au moins deux valeurs sont attendues.": "At least two values are expected.",
    "Statistique t": "t statistic",
    "Résumé": "Summary",
    "p-valeur (bilatérale)": "p-value (two-sided)",
    "Intervalle de confiance à 95 %": "95% confidence interval",
    "p < 0,05 : on rejette H₀.": "p < 0.05: H₀ is rejected.",
    "p ≥ 0,05 : on ne rejette pas H₀.": "p ≥ 0.05: H₀ is not rejected.",
    "Une matrice de transition carrée est attendue.": "A square transition matrix is expected.",
    "Chaque ligne d'une matrice de transition doit être positive et de somme 1.":
        "Each row of a transition matrix must be nonnegative and sum to 1.",
    "Distribution stationnaire": "Stationary distribution",
    "Pas de distribution stationnaire unique (chaîne non irréductible).":
        "No unique stationary distribution (the chain is not irreducible).",
    "Équations": "Equations",
    "P^10": "P^10",
    "Intervalle de fluctuation": "Fluctuation interval",
    "Version simplifiée": "Simplified version",
    "Quinte flush royale": "Royal flush",
    "Quinte flush": "Straight flush",
    "Carré": "Four of a kind",
    "Full": "Full house",
    "Couleur": "Flush",
    "Quinte": "Straight",
    "Brelan": "Three of a kind",
    "Double paire": "Two pair",
    "Paire": "One pair",
    "Carte haute (rien)": "High card (nothing)",
    "poker, 5 cartes": "poker, 5 cards",
    "Nombre de mains": "Number of hands",
    "Toutes les mains (sur 2 598 960)": "All hands (out of 2,598,960)",
    "Fonction génératrice": "Generating function",
    "Fonction génératrice des moments": "Moment generating function",
    "Moments": "Moments",
    "Définie pour t < λ.": "Defined for t < λ.",
    "La moyenne géométrique demande des nombres positifs.": "The geometric mean needs positive numbers.",
    "Moyenne géométrique": "Geometric mean",
    "Moyenne harmonique": "Harmonic mean",
    "Moyenne quadratique": "Quadratic mean",
    "Moyenne arithmétique": "Arithmetic mean",
    "Comparaison": "Comparison",
    "Pourcentage global": "Overall percentage",
    # ------------------------------------------------------------ linear programming
    "sous": "subject to",
    "Les contraintes sont incompatibles : le domaine réalisable est vide.":
        "The constraints are inconsistent: the feasible region is empty.",
    "Le problème n'est pas borné : l'objectif peut devenir arbitrairement grand.":
        "The problem is unbounded: the objective can become arbitrarily large.",
    "Le problème n'est pas borné : l'objectif peut devenir arbitrairement petit.":
        "The problem is unbounded: the objective can become arbitrarily small.",
    "Domaine sans sommet : précisez davantage de contraintes.": "Region without a vertex: give more constraints.",
    "Résolution impossible.": "Cannot solve.",
    "Optimum": "Optimum",
    "atteint au sommet": "attained at the vertex",
    "atteint sur toute l'arête entre ces sommets": "attained on the whole edge between these vertices",
    "Sommets du domaine réalisable": "Vertices of the feasible region",
    "Pour un programme linéaire, l'optimum, s'il existe, est atteint en un sommet du domaine réalisable : on évalue "
    "l'objectif en chaque sommet.":
        "For a linear program, the optimum, if any, is attained at a vertex of the feasible region: evaluate the "
        "objective at each vertex.",
    "Domaine réalisable": "Feasible region",
    "domaine réalisable": "feasible region",
    "ligne de niveau optimale": "optimal level line",
    # ------------------------------------------------------------ steps: algebra, analysis
    "Les deux membres sont strictement positifs : on prend le logarithme népérien de chaque membre (%(r)s) :":
        "Both sides are strictly positive: take the natural logarithm of each side (%(r)s):",
    "On regroupe les termes en %(x)s : l'équation est du premier degré.":
        "Collect the terms in %(x)s: the equation is linear.",
    "On divise :": "Divide:",
    "On dérive les deux membres par rapport à %(x)s, en voyant %(y)s comme une fonction de %(x)s (dérivée d'une composée : "
    "la dérivée de %(g)s est %(gp)s) :":
        "Differentiate both sides with respect to %(x)s, treating %(y)s as a function of %(x)s (chain rule: the "
        "derivative of %(g)s is %(gp)s):",
    "On regroupe les termes en %(yp)s :": "Collect the terms in %(yp)s:",
    "On isole %(yp)s :": "Isolate %(yp)s:",
    "Équation de la tangente en %(a)s :": "Equation of the tangent line at %(a)s:",
    "Valeur de la fonction :": "Value of the function:",
    "Pente de la tangente :": "Slope of the tangent line:",
    "On remplace et on développe :": "Substitute and expand:",
    "On calcule la dérivée :": "Compute the derivative:",
    "Points critiques (f' = 0) :": "Critical points (f' = 0):",
    "Dérivée seconde :": "Second derivative:",
    "Test de la dérivée seconde en chaque point critique :": "Second derivative test at each critical point:",
    "La dérivée ne s'annule pas : pas d'extremum local.": "The derivative is never zero: no local extremum.",
    "maximum local (changement de signe de f')": "local maximum (f' changes sign)",
    "minimum local (changement de signe de f')": "local minimum (f' changes sign)",
    "pas d'extremum (f' ne change pas de signe)": "no extremum (f' does not change sign)",
    "L'aire entre les courbes est l'intégrale de l'écart en valeur absolue :":
        "The area between the curves is the integral of the absolute difference:",
    "L'écart s'annule en %(c)s : on découpe l'intervalle.": "The difference vanishes at %(c)s: split the interval.",
    "Une primitive de l'écart :": "An antiderivative of the difference:",
    "Sur chaque morceau, on intègre l'écart avec son signe :": "On each piece, integrate the difference with its sign:",
    "On additionne :": "Add up:",
    "Suite géométrique de raison %(q)s :": "Geometric sequence with ratio %(q)s:",
    "Suite arithmétique de raison %(r)s :": "Arithmetic sequence with common difference %(r)s:",
    "Suite arithmético-géométrique : on cherche le point fixe %(l)s :":
        "Arithmetico-geometric sequence: look for the fixed point %(l)s:",
    "La suite %(v)s est géométrique de raison %(q)s :": "The sequence %(v)s is geometric with ratio %(q)s:",
    "Récurrence linéaire d'ordre 2 : on cherche des solutions %(f)s. Équation caractéristique :":
        "Second-order linear recurrence: look for solutions %(f)s. Characteristic equation:",
    "Deux racines distinctes :": "Two distinct roots:",
    "Racine double :": "Double root:",
    "Forme générale :": "General form:",
    "Conditions initiales :": "Initial conditions:",
    "On résout :": "Solve:",
    "Linéarité : on transforme chaque terme séparément.": "Linearity: transform each term separately.",
    "Transformées usuelles :": "Standard transforms:",
    "Terme %(t)s (décalage en fréquence pour %(e)s) :": "Term %(t)s (frequency shift for %(e)s):",
    "Terme %(t)s :": "Term %(t)s:",
    "Dérivée :": "Derivative:",
    "L'exposant dépend de %(x)s : on écrit %(f)s.": "The exponent depends on %(x)s: write %(f)s.",
    "Par continuité de l'exponentielle :": "By continuity of the exponential:",
    "Forme indéterminée \\(%(form)s\\) : on étudie l'exposant %(g)s, mis sous la forme d'un quotient :":
        "Indeterminate form \\(%(form)s\\): study the exponent %(g)s, written as a quotient:",
    "Règle de L'Hôpital, \\(\\lim \\frac{u}{v} = \\lim \\frac{u'}{v'}\\) :":
        "L'Hôpital's rule, \\(\\lim \\frac{u}{v} = \\lim \\frac{u'}{v'}\\):",
    "Limite de l'exposant :": "Limit of the exponent:",
    # ------------------------------------------------------------ steps: arithmetic
    "Algorithme d'Euclide sur \\(%(n)s\\) et \\(%(a)s\\) :": "Euclidean algorithm on \\(%(n)s\\) and \\(%(a)s\\):",
    "On remonte les calculs pour écrire 1 comme combinaison de %(n)s et %(a)s (identité de Bézout) :":
        "Work back up to write 1 as a combination of %(n)s and %(a)s (Bézout's identity):",
    "Modulo \\(%(n)s\\), le terme en \\(%(n)s\\) disparaît : \\(%(t)s \\times %(a)s \\equiv 1\\), donc l'inverse est \\(%(i)s\\).":
        "Modulo \\(%(n)s\\), the term in \\(%(n)s\\) vanishes: \\(%(t)s \\times %(a)s \\equiv 1\\), so the inverse is "
        "\\(%(i)s\\).",
    "Vérification :": "Check:",
    "\\(%(a)s \\equiv 1 \\pmod{%(n)s}\\) est son propre inverse.": "\\(%(a)s \\equiv 1 \\pmod{%(n)s}\\) is its own inverse.",
    "On réduit d'abord \\(%(a)s\\) modulo \\(%(n)s\\) :": "First reduce \\(%(a)s\\) modulo \\(%(n)s\\):",
    "Le pgcd vaut \\(%(g)s \\neq 1\\) : \\(%(a)s\\) n'est pas inversible modulo \\(%(n)s\\).":
        "The gcd is \\(%(g)s \\neq 1\\): \\(%(a)s\\) is not invertible modulo \\(%(n)s\\).",
    "On calcule \\(\\operatorname{pgcd}(%(a)s, %(n)s) = %(g)s\\).": "Compute \\(\\gcd(%(a)s, %(n)s) = %(g)s\\).",
    "\\(%(g)s\\) ne divise pas \\(%(b)s\\) : la congruence n'a pas de solution.":
        "\\(%(g)s\\) does not divide \\(%(b)s\\): the congruence has no solution.",
    "\\(%(g)s\\) divise \\(%(b)s\\) : on divise tout par \\(%(g)s\\).": "\\(%(g)s\\) divides \\(%(b)s\\): divide everything by \\(%(g)s\\).",
    "Le coefficient de x vaut 1 :": "The coefficient of x is 1:",
    "On cherche l'inverse de \\(%(a)s\\) modulo \\(%(n)s\\) :": "Find the inverse of \\(%(a)s\\) modulo \\(%(n)s\\):",
    "On multiplie les deux membres par \\(%(i)s\\) :": "Multiply both sides by \\(%(i)s\\):",
    "Modulo \\(%(n)s\\), cela donne \\(%(g)s\\) solutions :": "Modulo \\(%(n)s\\), this gives \\(%(g)s\\) solutions:",
    "Passage en base 10 :": "Conversion to base 10:",
    "Passage de la base 10 à la base %(b)s :": "Conversion from base 10 to base %(b)s:",
    "On divise successivement par \\(%(b)s\\) jusqu'à obtenir un quotient nul ; on note les restes :":
        "Divide repeatedly by \\(%(b)s\\) until the quotient is zero; record the remainders:",
    "On lit les restes de bas en haut :": "Read the remainders from bottom to top:",
    "Zéro s'écrit 0 dans toute base.": "Zero is written 0 in every base.",
    "Chaque chiffre est multiplié par une puissance de \\(%(b)s\\) selon sa position :":
        "Each digit is multiplied by a power of \\(%(b)s\\) according to its position:",
    "On calcule :": "Compute:",
    "Dénominateur commun : \\(\\operatorname{ppcm}(%(d)s) = %(l)s\\).": "Common denominator: \\(\\operatorname{lcm}(%(d)s) = %(l)s\\).",
    "On écrit chaque fraction avec ce dénominateur :": "Write each fraction with this denominator:",
    "On additionne les numérateurs :": "Add the numerators:",
    "On simplifie par \\(%(g)s\\) :": "Divide out \\(%(g)s\\):",
    # ------------------------------------------------------------ steps: linear algebra
    "Le noyau est l'ensemble des solutions de \\(A X = 0\\). On échelonne \\(A\\) :":
        "The kernel is the solution set of \\(A X = 0\\). Row reduce \\(A\\):",
    "Variables libres : %(f)s. On exprime les variables à pivot :": "Free variables: %(f)s. Express the pivot variables:",
    "En donnant la valeur 1 à une variable libre et 0 aux autres, on obtient une base du noyau :":
        "Setting one free variable to 1 and the others to 0 gives a basis of the kernel:",
    "Chaque colonne a un pivot : la seule solution est le vecteur nul.": "Every column has a pivot: the only solution is the zero vector.",
    "On échelonne la matrice (pivot de Gauss) : les opérations sur les lignes ne changent pas le rang.":
        "Row reduce the matrix (Gaussian elimination): row operations do not change the rank.",
    "Le rang est le nombre de lignes non nulles (de pivots) :": "The rank is the number of nonzero rows (pivots):",
    "Les valeurs propres sont les racines du polynôme caractéristique \\(\\det(A - \\lambda I)\\).":
        "The eigenvalues are the roots of the characteristic polynomial \\(\\det(A - \\lambda I)\\).",
    "On calcule le déterminant :": "Compute the determinant:",
    "Valeurs propres (racines, avec leur multiplicité) :": "Eigenvalues (roots, with their multiplicity):",
    "On résout \\((A - \\lambda I) X = 0\\) avec %(l)s :": "Solve \\((A - \\lambda I) X = 0\\) with %(l)s:",
    "Sous-espace propre pour %(v)s :": "Eigenspace for %(v)s:",
    "Pivot de Gauss :": "Gaussian elimination:",
    "Variables libres : %(f)s.": "Free variables: %(f)s.",
    # ------------------------------------------------------------ steps: Bernoulli equations
    "Équation de Bernoulli %(f)s avec %(n)s :": "Bernoulli equation %(f)s with %(n)s:",
    "On pose %(z)s, donc %(dz)s. En divisant l'équation par %(yn)s :": "Let %(z)s, so %(dz)s. Dividing the equation by %(yn)s:",
    "Équation linéaire du premier ordre en %(z)s :": "First-order linear equation in %(z)s:",
    "On revient à %(y)s (la fonction nulle est aussi solution) :": "Back to %(y)s (the zero function is also a solution):",
    "On revient à %(y)s :": "Back to %(y)s:",
    # ------------------------------------------------------------ steps: polynomials and rational functions
    "On divise %(a)s par %(b)s en éliminant à chaque étape le terme de plus haut degré.":
        "Divide %(a)s by %(b)s, removing the highest-degree term at each step.",
    "%(r)s divisé par %(b)s donne %(t)s ; on soustrait %(s)s :": "%(r)s divided by %(b)s gives %(t)s; subtract %(s)s:",
    "Le reste %(r)s est de degré inférieur à celui du diviseur : on s'arrête.":
        "The remainder %(r)s has lower degree than the divisor: stop.",
    "Le reste est nul : la division tombe juste.": "The remainder is zero: the division is exact.",
    "Conclusion (dividende = diviseur × quotient + reste) :": "Conclusion (dividend = divisor × quotient + remainder):",
    "Le degré du numérateur est supérieur ou égal à celui du dénominateur : on effectue d'abord la division euclidienne.":
        "The degree of the numerator is at least that of the denominator: first do the polynomial long division.",
    "On factorise le dénominateur :": "Factor the denominator:",
    "On met la constante %(c)s en facteur :": "Factor out the constant %(c)s:",
    "À chaque facteur %(l)s correspond un terme %(lt)s ; à chaque facteur irréductible %(q)s, un terme %(qt)s.":
        "Each factor %(l)s gives a term %(lt)s; each irreducible factor %(q)s, a term %(qt)s.",
    "Méthode de la « couverture » (facteurs simples) :": "Cover-up method (simple factors):",
    "Pour %(a)s : on multiplie par %(p)s puis on pose %(x)s.": "For %(a)s: multiply by %(p)s, then set %(x)s.",
    "On réduit au même dénominateur et on identifie les numérateurs :":
        "Bring to a common denominator and match the numerators:",
    "On identifie les coefficients de chaque puissance de %(x)s :": "Match the coefficients of each power of %(x)s:",
    "On résout ce système :": "Solve this system:",
    "D'où la décomposition :": "Hence the decomposition:",
    "On met le coefficient dominant %(a)s en facteur :": "Factor out the leading coefficient %(a)s:",
    "On reconnaît le début du carré %(sq)s :": "Recognize the beginning of the square %(sq)s:",
    "On remplace et on regroupe les constantes :": "Substitute and collect the constants:",
    "Forme canonique :": "Vertex form:",
    "Le sommet de la parabole est %(s)s.": "The vertex of the parabola is %(s)s.",
    "On factorise le numérateur et le dénominateur :": "Factor the numerator and the denominator:",
    "Valeurs interdites (le dénominateur s'annule) : %(v)s.": "Excluded values (the denominator vanishes): %(v)s.",
    "On simplifie par le facteur commun %(g)s, non nul sur le domaine :":
        "Cancel the common factor %(g)s, nonzero on the domain:",
}
