"""English for round 11: textbook exercises (lycée and first year), exercise wording, sequences, probability."""

EN = {
    # normal law convention, integer values of an inequality, variations
    "Le second paramètre est lu comme l'écart type σ = %(b)s. Si c'est la variance σ² (notation N(μ, σ²)), "
    "l'écart type vaut %(s)s : écrivez N(%(a)s, %(s)s).":
        "The second parameter is read as the standard deviation σ = %(b)s. If it is the variance σ² (notation N(μ, σ²)), "
        "the standard deviation is %(s)s: write N(%(a)s, %(s)s).",
    "Valeurs entières": "Integer values",
    "Plus petit entier : %(k)s": "Smallest integer: %(k)s",
    "Plus grand entier : %(k)s": "Largest integer: %(k)s",
    "et sur": "and on",
    "Elle est strictement croissante à partir du rang %(k)s.": "It is strictly increasing from index %(k)s on.",
    "Elle est strictement décroissante à partir du rang %(k)s.": "It is strictly decreasing from index %(k)s on.",

    # recurrences: requested terms, limit, monotonicity
    "Termes demandés": "Requested terms",
    "valeurs approchées": "approximate values",
    "La suite n'a pas de limite.": "The sequence has no limit.",
    "d'après la forme explicite": "from the closed form",
    "observé sur les termes calculés": "observed on the computed terms",
    "Les termes calculés ne semblent pas converger.": "The computed terms do not seem to converge.",
    "Si la suite converge vers ℓ, alors ℓ = g(ℓ) avec g(t) = %(g)s (g continue) : ℓ est un point fixe de g. "
    "Points fixes réels : %(p)s.":
        "If the sequence converges to ℓ, then ℓ = g(ℓ) with g(t) = %(g)s (g continuous): ℓ is a fixed point of g. "
        "Real fixed points: %(p)s.",
    "La suite est strictement croissante.": "The sequence is strictly increasing.",
    "La suite est strictement décroissante.": "The sequence is strictly decreasing.",
    "Les %(k)s premiers termes sont croissants (observation, à démontrer par récurrence).":
        "The first %(k)s terms are increasing (an observation, to be proved by induction).",
    "Les %(k)s premiers termes sont décroissants (observation, à démontrer par récurrence).":
        "The first %(k)s terms are decreasing (an observation, to be proved by induction).",
    "La suite %(v)s est géométrique de raison %(q)s.": "The sequence %(v)s is geometric with ratio %(q)s.",
    "La suite %(v)s est arithmétique de raison %(r)s.": "The sequence %(v)s is arithmetic with common difference %(r)s.",
    "La suite %(v)s n'est pas géométrique : le quotient %(v)s_(n+1) / %(v)s_n = %(e)s dépend de n.":
        "The sequence %(v)s is not geometric: the quotient %(v)s_(n+1) / %(v)s_n = %(e)s depends on n.",
    "La suite %(v)s n'est pas arithmétique : %(v)s_(n+1) − %(v)s_n = %(e)s dépend de n.":
        "The sequence %(v)s is not arithmetic: %(v)s_(n+1) − %(v)s_n = %(e)s depends on n.",

    # vectors, points, planes, lines
    "Deux vecteurs de même dimension sont attendus, par ex. « (1, 2, 3) et (2, 4, 6) ».":
        "Two vectors of the same dimension are expected, e.g. “(1, 2, 3) and (2, 4, 6)”.",
    "Oui : les vecteurs sont colinéaires.": "Yes: the vectors are collinear.",
    "Non : les vecteurs ne sont pas colinéaires.": "No: the vectors are not collinear.",
    "Oui : les vecteurs sont orthogonaux.": "Yes: the vectors are orthogonal.",
    "Non : les vecteurs ne sont pas orthogonaux.": "No: the vectors are not orthogonal.",
    "Relation": "Relation",
    "Critère": "Criterion",
    "nul si et seulement si les vecteurs sont colinéaires": "zero if and only if the vectors are collinear",
    "nul si et seulement si les vecteurs sont orthogonaux": "zero if and only if the vectors are orthogonal",
    "Produit scalaire": "Dot product",
    "Trois points de même dimension sont attendus, par ex. « (1, 2, 3), (2, 3, 4), (3, 4, 5) ».":
        "Three points of the same dimension are expected, e.g. “(1, 2, 3), (2, 3, 4), (3, 4, 5)”.",
    "Oui : les trois points sont alignés.": "Yes: the three points are collinear.",
    "Non : les trois points ne sont pas alignés.": "No: the three points are not collinear.",
    "Vecteurs": "Vectors",
    "A, B, C alignés si et seulement si AB et AC sont colinéaires": "A, B, C are collinear if and only if the vectors AB and AC are collinear",
    "Un point et un vecteur normal non nul de l'espace sont attendus, par ex. « (1, 0, 0) » et « (1, 2, 3) ».":
        "A point and a nonzero normal vector in space are expected, e.g. “(1, 0, 0)” and “(1, 2, 3)”.",
    r"\text{plan passant par } %(p)s \text{ de vecteur normal } %(n)s": r"\text{plane through } %(p)s \text{ with normal } %(n)s",
    "plan passant par %(p)s de vecteur normal %(n)s": "plane through %(p)s with normal %(n)s",
    "La droite doit dépendre d'un seul paramètre, par ex. « x = 1 + t, y = 2t, z = 3 - t ».":
        "The line must depend on a single parameter, e.g. “x = 1 + t, y = 2t, z = 3 - t”.",
    r"\text{droite } %(d)s \text{ et plan } %(p)s": r"\text{line } %(d)s \text{ and plane } %(p)s",
    "droite %(d)s et plan %(p)s": "line %(d)s and plane %(p)s",
    "on remplace x, y, z par leurs expressions en %(t)s dans l'équation du plan":
        "x, y, z replaced by their expressions in %(t)s in the equation of the plane",
    "La droite est contenue dans le plan.": "The line lies in the plane.",
    "La droite est parallèle au plan, sans point commun.": "The line is parallel to the plane, with no common point.",
    "Point d'intersection": "Intersection point",

    # complex locus
    "La condition doit porter sur z, par ex. « |z - 1| = 2 ».": "The condition must be on z, e.g. “|z - 1| = 2”.",
    "on élève au carré les deux modules, positifs": "both moduli, which are nonnegative, are squared",
    "L'ensemble est vide.": "The set is empty.",
    "L'ensemble est réduit au point d'affixe %(w)s.": "The set is the single point with affix %(w)s.",
    "Cercle de centre le point d'affixe %(w)s et de rayon %(r)s.": "Circle centred at the point with affix %(w)s, of radius %(r)s.",
    "Droite (médiatrice du segment joignant les deux points).": "Line (perpendicular bisector of the segment joining the two points).",

    # antiderivative with a condition, change of variable
    "Pas de primitive explicite trouvée.": "No explicit antiderivative found.",
    "les primitives": "the antiderivatives",
    "Impossible d'exprimer %(x)s en fonction de %(u)s.": "Cannot express %(x)s in terms of %(u)s.",
    "les bornes deviennent %(a)s et %(b)s": "the bounds become %(a)s and %(b)s",
    "Pas de primitive explicite trouvée après le changement de variable.": "No explicit antiderivative found after the substitution.",
    "Le changement de variable ne s'applique pas ici.": "The substitution does not apply here.",
    "on revient à %(x)s": "back to %(x)s",
    "Changement de variable": "Substitution",

    # sums
    "Le dernier terme %(l)s n'appartient pas à la suite %(s)s.": "The last term %(l)s is not in the sequence %(s)s.",
    "%(c)s termes": "%(c)s terms",
    "Somme des termes d'une suite %(k)s : nombre de termes × (premier + dernier) / 2.":
        "Sum of the terms of an %(k)s sequence: number of terms × (first + last) / 2.",
    "Somme des termes d'une suite %(k)s : premier terme × (1 − q^nombre de termes) / (1 − q).":
        "Sum of the terms of a %(k)s sequence: first term × (1 − q^number of terms) / (1 − q).",

    # arithmetic, polynomials
    "Oui : %(a)s et %(b)s sont premiers entre eux.": "Yes: %(a)s and %(b)s are coprime.",
    "Non : %(a)s et %(b)s ont %(d)s comme diviseur commun.": "No: %(a)s and %(b)s have %(d)s as a common divisor.",
    "Les racines de ce polynôme ne s'expriment pas simplement.": "The roots of this polynomial have no simple expression.",
    "multiplicité %(k)s": "multiplicity %(k)s",
    "Dans ℝ, chaque paire de racines complexes conjuguées r, r̄ donne le facteur x² − 2 Re(r) x + |r|², sans racine réelle.":
        "Over ℝ, each pair of conjugate complex roots r, r̄ gives the factor x² − 2 Re(r) x + |r|², which has no real root.",

    # counting
    r"\text{mains de %(n)s cartes (jeu de %(d)s) avec exactement %(k)s %(w)s}":
        r"\text{%(n)s-card hands (%(d)s-card deck) with exactly %(k)s %(w)s}",
    "mains de %(n)s cartes (jeu de %(d)s) avec exactement %(k)s %(w)s": "%(n)s-card hands (%(d)s-card deck) with exactly %(k)s %(w)s",
    "%(k)s cartes parmi les %(K)s voulues, les autres parmi les %(R)s restantes":
        "%(k)s cards among the %(K)s wanted ones, the others among the %(R)s remaining",
    "sur %(t)s mains possibles": "out of %(t)s possible hands",
    r"\text{mots de %(k)s lettres sur un alphabet de %(n)s lettres}": r"\text{%(k)s-letter words over a %(n)s-letter alphabet}",
    "mots de %(k)s lettres sur un alphabet de %(n)s lettres": "%(k)s-letter words over a %(n)s-letter alphabet",
    "lettres toutes différentes : arrangements": "all letters different: arrangements",
    "chaque lettre se choisit librement : %(n)s possibilités par position": "each letter is free: %(n)s choices per position",
    "Autour d'une table ronde, seules les positions relatives comptent : (n − 1)! = %(v)s.":
        "Around a round table only relative positions count: (n − 1)! = %(v)s.",
    "Permutations de %(n)s objets : %(n)s! = %(v)s.": "Permutations of %(n)s objects: %(n)s! = %(v)s.",
    "avec remise : %(k)s-listes": "with replacement: %(k)s-tuples",
    "sans remise, avec ordre : arrangements": "without replacement, ordered: arrangements",
    "sans remise et sans ordre : combinaisons": "without replacement, unordered: combinations",

    # probability
    "au moins un succès": "at least one success",
    "événement contraire : aucun succès": "complementary event: no success",
    "ln(1 − p) < 0 : le sens de l'inégalité change": "ln(1 − p) < 0: the inequality is reversed",
    "transfert : chaque valeur a la probabilité 1/%(n)s": "transfer: each value has probability 1/%(n)s",
    "Donnez E(XY), E(X) et E(Y), par ex. « E(XY) = 3, E(X) = 1, E(Y) = 2 ».":
        "Give E(XY), E(X) and E(Y), e.g. “E(XY) = 3, E(X) = 1, E(Y) = 2”.",
    "Une covariance non nulle montre que X et Y ne sont pas indépendantes.": "A nonzero covariance shows that X and Y are not independent.",
    "Donnez la variance et l'écart a, par ex. « V(X) = 4 et a = 3 ».": "Give the variance and the deviation a, e.g. “V(X) = 4 and a = 3”.",
    "La borne vaut au moins 1 : l'inégalité n'apprend rien ici.": "The bound is at least 1: the inequality says nothing here.",
    "Conséquence": "Consequence",

    # rates
    "même coefficient multiplicateur à chaque période": "the same multiplier in every period",
    "On divise par le coefficient multiplicateur %(c)s (et non on retire %(p)s %%).":
        "Divide by the multiplier %(c)s (rather than subtracting %(p)s %%).",

    # proof that an auxiliary sequence is geometric or arithmetic
    "définition au rang n + 1": "definition at index n + 1",
    "on remplace %(u)s_(n+1) par son expression": "substitute the expression of %(u)s_(n+1)",
    "on met %(q)s en facteur": "factor out %(q)s",
    "on reconnaît %(v)s_n": "this is %(v)s_n",

    # sums of arctangents
    "Justification": "Justification",
    "formule d'addition tan(a + b) = (tan a + tan b) / (1 − tan a tan b), appliquée terme à terme":
        "addition formula tan(a + b) = (tan a + tan b) / (1 − tan a tan b), applied term by term",
    "la valeur approchée fixe le multiple de π": "the numerical value fixes the multiple of π",

    # weighted trees
    "Arbre pondéré": "Probability tree",
    "probabilités totales": "total probability",
    "Formule des probabilités totales sur la partition %(p)s.": "Law of total probability over the partition %(p)s.",
    "Formule des probabilités totales sur la partition %(p)s, puis formule de Bayes pour inverser le conditionnement.":
        "Law of total probability over the partition %(p)s, then Bayes' formula to reverse the conditioning.",
    "L'arbre est dessiné pour 1 à 4 épreuves ; au-delà, utilisez la loi binomiale B(n, p).":
        "The tree is drawn for 1 to 4 trials; beyond that, use the binomial distribution B(n, p).",
    "Précisez la probabilité de succès, par ex. « arbre pour 3 épreuves de Bernoulli de paramètre 0,3 ».":
        "Give the probability of success, e.g. “tree for 3 bernoulli trials with p = 0.3”.",
    r"\text{%(n)s épreuves de Bernoulli indépendantes},\ p = %(p)s": r"\text{%(n)s independent Bernoulli trials},\ p = %(p)s",
    "%(n)s épreuves de Bernoulli indépendantes, p = %(p)s": "%(n)s independent Bernoulli trials, p = %(p)s",
    "Loi du nombre de succès X": "Distribution of the number of successes X",
    "Chaque chemin a pour probabilité le produit des poids de ses branches ; %(k)s chemins à k succès ont tous la même probabilité, "
    "d'où le coefficient binomial : X suit la loi B(%(n)s, %(p)s).":
        "The probability of a path is the product of its branch weights; the %(k)s paths with k successes all have the same "
        "probability, hence the binomial coefficient: X follows B(%(n)s, %(p)s).",

    # approximate roots
    "Aucune solution réelle trouvée.": "No real solution found.",
    "Encadrement": "Bracketing",
    "Encadrement d'amplitude %(e)s obtenu par balayage ou dichotomie : la fonction change de signe entre les deux bornes.":
        "Bracket of width %(e)s found by scanning or bisection: the function changes sign between the two bounds.",
}
