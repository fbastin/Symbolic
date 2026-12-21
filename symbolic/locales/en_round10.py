"""English for round 10: guessing sequences, orthogonal polynomials, surjections and combinations with repetition,
quantiles, chi-square tests, Fridays the 13th, bitwise operations and two's complement, planes and spheres, line
integrals, regions and contour plots."""

EN = {
    # sequences
    "Termes suivants": "Next terms",
    "Termes de la suite": "Terms of the sequence",
    "Terme demandé": "Requested term",
    "Différence constante entre deux termes consécutifs : %(r)s.": "Constant difference between consecutive terms: %(r)s.",
    "Rapport constant entre deux termes consécutifs : %(q)s.": "Constant ratio between consecutive terms: %(q)s.",
    "Les différences d'ordre %(k)s sont constantes (%(c)s) : le terme général est un polynôme de degré %(k)s.":
        "The differences of order %(k)s are constant (%(c)s): the general term is a polynomial of degree %(k)s.",
    "Chaque terme vaut %(a)s fois le précédent, plus %(b)s.": "Each term is %(a)s times the previous one, plus %(b)s.",
    "Chaque terme est la somme des deux précédents (comme la suite de Fibonacci).":
        "Each term is the sum of the two previous ones (like the Fibonacci sequence).",
    "Chaque terme se calcule à partir des deux précédents.": "Each term is computed from the two previous ones.",
    "Ce sont les nombres premiers successifs.": "These are the successive prime numbers.",
    "Ce sont les factorielles successives.": "These are the successive factorials.",
    "Donnez au moins quatre termes pour deviner la suite.": "Give at least four terms to guess the sequence.",
    "Je ne reconnais pas de règle simple pour la suite %(s)s.": "I do not recognize a simple rule for the sequence %(s)s.",
    "Une suite finie se prolonge de bien des façons : voici la règle la plus simple trouvée.":
        "A finite sequence can be continued in many ways: this is the simplest rule found.",
    "Les termes %(t)s ne forment pas une suite géométrique.": "The terms %(t)s do not form a geometric sequence.",
    "Les termes %(t)s ne forment pas une suite arithmétique.": "The terms %(t)s do not form an arithmetic sequence.",
    "%(k)se terme en comptant %(u)s comme le premier": "term no. %(k)s, counting %(u)s as the first",
    "Indice hors limites.": "Index out of range.",
    # orthogonal polynomials
    "Polynôme": "Polynomial",
    "Relation de récurrence": "Recurrence relation",
    "Orthogonalité": "Orthogonality",
    "Degré trop grand (40 au plus).": "Degree too large (40 at most).",
    "polynôme de Tchebychev": "Chebyshev polynomial",
    "polynôme de Tchebychev de seconde espèce": "Chebyshev polynomial of the second kind",
    "polynôme de Legendre": "Legendre polynomial",
    "polynôme d'Hermite": "Hermite polynomial",
    "polynôme de Laguerre": "Laguerre polynomial",
    "%(n)s racines réelles et simples": "%(n)s simple real roots",
    "Les polynômes %(l)s_n sont orthogonaux sur %(i)s pour le poids %(w)s.":
        "The polynomials %(l)s_n are orthogonal on %(i)s for the weight %(w)s.",
    # counting
    r"\text{surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments}":
        r"\text{surjections from a set of %(n)s elements onto a set of %(k)s elements}",
    "surjections d'un ensemble à %(n)s éléments sur un ensemble à %(k)s éléments":
        "surjections from a set of %(n)s elements onto a set of %(k)s elements",
    "inclusion-exclusion": "inclusion–exclusion",
    "avec les nombres de Stirling de seconde espèce": "with the Stirling numbers of the second kind",
    "Nombres trop grands.": "Numbers too large.",
    r"\text{combinaisons avec répétition de %(k)s éléments parmi %(n)s}": r"\text{combinations with repetition of %(k)s elements from %(n)s}",
    "combinaisons avec répétition de %(k)s éléments parmi %(n)s": "combinations with repetition of %(k)s elements from %(n)s",
    "Choisir %(k)s éléments parmi %(n)s, avec répétition et sans ordre, revient à placer %(k)s étoiles et %(b)s barres : "
    "C(%(t)s, %(k)s) façons.":
        "Choosing %(k)s elements from %(n)s, with repetition and without order, amounts to placing %(k)s stars and %(b)s bars: "
        "C(%(t)s, %(k)s) ways.",
    # quantiles
    "quantile": "quantile",
    "Usage": "Use",
    "L'ordre d'un quantile est strictement compris entre 0 et 1.": "The order of a quantile lies strictly between 0 and 1.",
    "Précisez le nombre de degrés de liberté, par ex. « à 10 degrés de liberté ».":
        "Give the number of degrees of freedom, e.g. “with 10 degrees of freedom”.",
    "loi de Student à %(n)s degrés de liberté": "Student's t distribution with %(n)s degrees of freedom",
    "loi du khi-deux à %(n)s degrés de liberté": "chi-square distribution with %(n)s degrees of freedom",
    "loi normale N(%(m)s, %(s)s²)": "normal distribution N(%(m)s, %(s)s²)",
    "C'est la valeur critique d'un intervalle de confiance ou d'un test bilatéral à %(c)s %%.":
        "It is the critical value of a %(c)s%% confidence interval or two-sided test.",
    # chi-square tests
    "Effectifs attendus": "Expected counts",
    "d'indépendance": "of independence",
    "ddl": "df",
    "Attention": "Caution",
    "Un tableau de contingence est attendu, par ex. [[10, 20], [30, 40]].": "A contingency table is expected, e.g. [[10, 20], [30, 40]].",
    "p < 0,05 : on rejette l'hypothèse d'indépendance au seuil de 5 %.": "p < 0.05: independence is rejected at the 5% level.",
    "p ≥ 0,05 : on ne rejette pas l'hypothèse d'indépendance au seuil de 5 %.": "p ≥ 0.05: independence is not rejected at the 5% level.",
    "Un effectif attendu est inférieur à 5 : l'approximation du khi-deux est peu fiable.":
        "An expected count is below 5: the chi-square approximation is unreliable.",
    # Fridays the 13th
    r"\text{vendredis 13 en %(y)s}": r"\text{Fridays the 13th in %(y)s}",
    "vendredis 13 en %(y)s": "Fridays the 13th in %(y)s",
    r"\text{prochain vendredi 13}": r"\text{next Friday the 13th}",
    "prochain vendredi 13": "next Friday the 13th",
    "Nombre": "Number",
    "Dates": "Dates",
    "Dans": "In",
    "Année hors limites.": "Year out of range.",
    "Chaque année compte entre un et trois vendredis 13.": "Every year has between one and three Fridays the 13th.",
    # bits
    "Calcul bit à bit": "Bitwise computation",
    "Décalage trop grand.": "Shift too large.",
    r"\text{complément à deux de } %(v)s \text{ sur %(w)s bits}": r"\text{two's complement of } %(v)s \text{ in %(w)s bits}",
    "complément à deux de %(v)s sur %(w)s bits": "two's complement of %(v)s in %(w)s bits",
    "%(v)s ne tient pas sur %(w)s bits en complément à deux (de %(lo)s à %(hi)s).":
        "%(v)s does not fit in %(w)s bits in two's complement (from %(lo)s to %(hi)s).",
    "valeur absolue en binaire": "absolute value in binary",
    "on inverse tous les bits": "invert every bit",
    "on ajoute 1": "add 1",
    "valeur du code lu sans signe": "value of the code read as unsigned",
    "Plage": "Range",
    "Sur %(w)s bits : de %(lo)s à %(hi)s.": "In %(w)s bits: from %(lo)s to %(hi)s.",
    "Le résultat n'est pas entier.": "The result is not an integer.",
    "base 16": "base 16",
    "En base 10": "In base 10",
    # planes and spheres
    "Intersection": "Intersection",
    "un point": "a point",
    "une droite": "a line",
    "Point de la droite": "Point on the line",
    "Les plans n'ont aucun point commun (des plans parallèles distincts, ou trois plans sans point commun).":
        "The planes have no common point (distinct parallel planes, or three planes with no common point).",
    "Les plans sont confondus.": "The planes coincide.",
    r"\text{sphère de centre } (%(a)s, %(b)s, %(c)s) \text{ et de rayon } %(r)s":
        r"\text{sphere with center } (%(a)s, %(b)s, %(c)s) \text{ and radius } %(r)s",
    "sphère de centre (%(a)s, %(b)s, %(c)s) et de rayon %(r)s": "sphere with center (%(a)s, %(b)s, %(c)s) and radius %(r)s",
    "Le rayon doit être positif.": "The radius must be positive.",
    "Mesures": "Measurements",
    "volume": "volume",
    "Ce n'est pas une sphère : l'ensemble est un point.": "This is not a sphere: the set is a single point.",
    "Ce n'est pas une sphère : l'ensemble est vide.": "This is not a sphere: the set is empty.",
    # line integrals
    "le long de": "along",
    "Paramétrage de C": "Parametrization of C",
    "Intégrande en t": "Integrand in t",
    "Champ conservatif": "Conservative field",
    "Le champ dérive d'un potentiel : l'intégrale ne dépend que des extrémités.":
        "The field derives from a potential: the integral depends only on the endpoints.",
    "Chemin non reconnu : un segment « de (0,0) à (1,2) », le cercle unité, une courbe « x = cos t, y = sin t, t de 0 à 2π » "
    "ou un graphe « y = x^2 de x = 0 à 1 ».":
        "Path not recognized: a segment “from (0,0) to (1,2)”, the unit circle, a curve “x = cos t, y = sin t, t from 0 to 2π” "
        "or a graph “y = x^2 from x = 0 to 1”.",
    "Les deux extrémités doivent avoir le même nombre de coordonnées.": "Both endpoints must have the same number of coordinates.",
    "Écrivez le champ sous la forme « P dx + Q dy », par ex. « y dx + x dy », ou « f ds ».":
        "Write the field as “P dx + Q dy”, e.g. “y dx + x dy”, or “f ds”.",
    "Le champ et le chemin n'ont pas la même dimension.": "The field and the path do not have the same dimension.",
    # regions and contour plots
    "Région": "Region",
    "Courbes de niveau": "Contour plot",
    "Les courbes de niveau demandent une fonction de deux variables, par ex. « courbes de niveau de x^2 - y^2 ».":
        "A contour plot needs a function of two variables, e.g. “contour plot of x^2 - y^2”.",
    "Chaque courbe relie les points où %(f)s prend la même valeur ; l'échelle sous le tracé donne cette valeur d'après la couleur.":
        "Each curve joins the points where %(f)s takes the same value; the scale below the plot gives that value from the colour.",
}
