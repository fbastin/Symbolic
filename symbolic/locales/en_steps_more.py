"""English for symbolic/steps/ode.py, inequality.py, sums.py and the exponential/logarithmic strategies of algebra.py."""

EN = {
    # ------------------------------------------------------------ exponential and logarithmic equations
    "On pose %(u)s, avec %(c)s :": "Let %(u)s, with %(c)s:",
    "Conditions d'existence : chaque logarithme doit avoir un argument strictement positif :":
        "Domain conditions: each logarithm needs a strictly positive argument:",
    "On regroupe les logarithmes avec %(f)s :": "Combine the logarithms with %(f)s:",
    "La fonction ln est strictement croissante, donc les arguments sont égaux :":
        "The function ln is strictly increasing, so the arguments are equal:",
    "On revient à %(x)s :": "Back to %(x)s:",
    "%(r)s est exclue car %(c)s.": "%(r)s is excluded because %(c)s.",
    "%(e)s ne vérifie pas les conditions d'existence : cette valeur est rejetée.":
        "%(e)s does not satisfy the domain conditions: this value is rejected.",
    "Ensemble des solutions :": "Solution set:",
    # ------------------------------------------------------------ inequalities
    "On se ramène à une comparaison avec 0 :": "Rewrite it as a comparison with 0:",
    "On regroupe les termes en %(x)s dans le membre de gauche et les constantes à droite :":
        "Move the terms in %(x)s to the left-hand side and the constants to the right:",
    "On divise par %(a)s, qui est positif : le sens de l'inégalité ne change pas.":
        "Divide by %(a)s, which is positive: the inequality keeps its direction.",
    "On divise par %(a)s, qui est négatif : le sens de l'inégalité change.":
        "Divide by %(a)s, which is negative: the inequality is reversed.",
    "On divise par %(a)s, qui est positif :": "Divide by %(a)s, which is positive:",
    "On divise par %(a)s, qui est négatif : les inégalités changent de sens.":
        "Divide by %(a)s, which is negative: both inequalities are reversed.",
    "On ajoute %(b)s aux trois membres :": "Add %(b)s to all three parts:",
    "Être à distance au plus %(c)s de 0, c'est être compris entre %(m)s et %(c)s :":
        "Being at most %(c)s away from 0 means lying between %(m)s and %(c)s:",
    "Être à distance plus de %(c)s de 0, c'est être en dessous de %(m)s ou au-dessus de %(c)s :":
        "Being more than %(c)s away from 0 means lying below %(m)s or above %(c)s:",
    "Première inéquation %(e)s :": "First inequality %(e)s:",
    "Seconde inéquation %(e)s :": "Second inequality %(e)s:",
    "On réunit les deux ensembles.": "Take the union of the two sets.",
    "Une valeur absolue est toujours positive ou nulle : tout réel convient.":
        "An absolute value is never negative: every real number works.",
    "Une valeur absolue est toujours positive ou nulle : aucune solution.":
        "An absolute value is never negative: no solution.",
    "Une valeur absolue est strictement positive sauf quand son contenu est nul :":
        "An absolute value is strictly positive except where its content is zero:",
    "Une valeur absolue est nulle seulement quand son contenu est nul :":
        "An absolute value is zero only where its content is zero:",
    "On factorise :": "Factor:",
    "Valeurs critiques — %(l)s.": "Critical values — %(l)s.",
    "%(v)s : zéros du numérateur": "%(v)s: zeros of the numerator",
    "%(v)s : zéro du numérateur": "%(v)s: zero of the numerator",
    "%(v)s : valeurs interdites": "%(v)s: excluded values",
    "%(v)s : valeur interdite": "%(v)s: excluded value",
    "Tableau de signes (règle des signes d'un produit ou d'un quotient) :":
        "Sign chart (sign rule for a product or a quotient):",
    "signe": "sign",
    "strictement positive": "strictly positive",
    "positive ou nulle": "positive or zero",
    "strictement négative": "strictly negative",
    "négative ou nulle": "negative or zero",
    "On garde les intervalles où l'expression est %(w)s.": "Keep the intervals where the expression is %(w)s.",
    # ------------------------------------------------------------ differential equations
    "Équation linéaire du premier ordre, de la forme %(f)s, avec :": "First-order linear equation, of the form %(f)s, with:",
    "On divise par %(a)s pour obtenir la forme %(f)s :": "Divide by %(a)s to get the form %(f)s:",
    "Équation homogène %(e)s : une primitive de %(p)s est %(P)s, d'où":
        "Homogeneous equation %(e)s: an antiderivative of %(p)s is %(P)s, hence",
    "Il suffit d'intégrer %(q)s :": "Just integrate %(q)s:",
    "Le second membre est constant : on cherche une solution constante %(f)s.":
        "The right-hand side is constant: look for a constant solution %(f)s.",
    "Variation de la constante : on cherche %(f)s. En remplaçant, les termes en %(c)s se simplifient :":
        "Variation of the constant: look for %(f)s. Substituting, the terms in %(c)s cancel:",
    "On intègre (une primitive suffit) :": "Integrate (one antiderivative is enough):",
    "Solution particulière :": "Particular solution:",
    "Solution générale : solution homogène + solution particulière :":
        "General solution: homogeneous solution + particular solution:",
    "Solution générale :": "General solution:",
    "Équation à variables séparables, de la forme %(f)s :": "Separable equation, of the form %(f)s:",
    "Les zéros de %(g)s donnent des solutions constantes :": "The zeros of %(g)s give constant solutions:",
    "Ailleurs, on sépare les variables :": "Elsewhere, separate the variables:",
    "On intègre chaque membre :": "Integrate both sides:",
    "On exprime %(y)s, en posant %(k)s :": "Solve for %(y)s, with %(k)s:",
    "On exprime %(y)s :": "Solve for %(y)s:",
    "La solution reste sous forme implicite.": "The solution stays in implicit form.",
    "Équation différentielle linéaire d'ordre %(n)s à coefficients constants.":
        "Linear differential equation of order %(n)s with constant coefficients.",
    "Équation homogène associée :": "Associated homogeneous equation:",
    "Équation caractéristique :": "Characteristic equation:",
    "Discriminant :": "Discriminant:",
    "%(d)s : deux racines réelles distinctes.": "%(d)s: two distinct real roots.",
    "%(d)s : une racine double.": "%(d)s: one double root.",
    "%(d)s : deux racines complexes conjuguées %(r)s.": "%(d)s: two complex conjugate roots %(r)s.",
    "Racines (avec leur multiplicité) :": "Roots (with their multiplicity):",
    "Solutions de l'équation homogène (une fonction de base par racine) :":
        "Solutions of the homogeneous equation (one basis function per root):",
    "Solutions de l'équation homogène %(f)s :": "Solutions of the homogeneous equation %(f)s:",
    "On cherche une solution particulière de la même forme que le second membre :":
        "Look for a particular solution of the same form as the right-hand side:",
    "%(z)s est racine d'ordre %(k)s de l'équation caractéristique : on multiplie par %(xk)s.":
        "%(z)s is a root of order %(k)s of the characteristic equation: multiply by %(xk)s.",
    "On remplace dans l'équation et on identifie les coefficients :": "Substitute into the equation and match the coefficients:",
    "Principe de superposition : on traite séparément chaque terme du second membre :":
        "Superposition principle: handle each term of the right-hand side separately:",
    "Pour le second membre %(g)s :": "For the right-hand side %(g)s:",
    "Solution particulière totale :": "Total particular solution:",
    "On dérive la solution générale :": "Differentiate the general solution:",
    "On écrit les conditions initiales :": "Write the initial conditions:",
    "Condition initiale %(c)s :": "Initial condition %(c)s:",
    "On résout pour les constantes :": "Solve for the constants:",
    "Solution du problème de Cauchy :": "Solution of the initial value problem:",
    # ------------------------------------------------------------ sums
    "Somme de %(n)s termes tous égaux à %(c)s :": "Sum of %(n)s terms all equal to %(c)s:",
    "Le quotient de deux termes consécutifs est constant : c'est une somme géométrique de raison %(q)s.":
        "The ratio of two consecutive terms is constant: this is a geometric sum with ratio %(q)s.",
    "Premier terme :": "First term:",
    "Nombre de termes :": "Number of terms:",
    "Somme de %(n)s termes consécutifs d'une suite géométrique :": "Sum of %(n)s consecutive terms of a geometric sequence:",
    "Comme %(c)s, la série géométrique converge et sa somme vaut « premier terme / (1 − raison) » :":
        "Since %(c)s, the geometric series converges and its sum is “first term / (1 − ratio)”:",
    "Comme %(c)s, le terme général ne tend pas vers 0 : la série diverge.":
        "Since %(c)s, the general term does not tend to 0: the series diverges.",
    "Par linéarité, on se ramène aux sommes usuelles :": "By linearity, reduce to the standard sums:",
    "Formules usuelles :": "Standard formulas:",
    "On isole le terme %(t)s :": "Separate the term %(t)s:",
    "On remplace et on simplifie :": "Substitute and simplify:",
    "Décomposition en éléments simples :": "Partial fraction decomposition:",
    "Chaque terme %(g)s est compensé par le terme opposé un rang plus loin : la somme est télescopique.":
        "Each term %(g)s is cancelled by the opposite term one step later: the sum telescopes.",
    "Chaque terme %(g)s est compensé par le terme opposé %(s)s rangs plus loin : la somme est télescopique.":
        "Each term %(g)s is cancelled by the opposite term %(s)s steps later: the sum telescopes.",
    "Il ne reste que les premiers et les derniers termes :": "Only the first and the last terms remain:",
    "Pour %(n)s :": "For %(n)s:",
    "On fait tendre %(n)s vers l'infini :": "Let %(n)s tend to infinity:",
}
