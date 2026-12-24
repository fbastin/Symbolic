"""English for round 14: number theory, linear algebra and vector calculus (L1–L2), ODE methods, p-values, generating
functions, shortest paths, more physics formulas, kitchen measures."""

EN = {
    # ---- number theory
    'Petit théorème de Fermat (%(n)s est premier et ne divise pas %(a)s) :': "Fermat's little theorem (%(n)s is prime and does not divide %(a)s):",
    "Théorème d'Euler (pgcd(%(a)s, %(n)s) = 1 et φ(%(n)s) = %(e)s) :": "Euler's theorem (gcd(%(a)s, %(n)s) = 1 and φ(%(n)s) = %(e)s):",
    "On divise l'exposant par %(e)s :": 'Divide the exponent by %(e)s:',
    '%(n)s\\ \\text{nombre de Carmichael ?}': '%(n)s\\ \\text{Carmichael number?}',
    '%(n)s nombre de Carmichael ?': '%(n)s Carmichael number?',
    'Critère de Korselt': "Korselt's criterion",
    '\\text{nombres de Carmichael} \\leq %(n)s': '\\text{Carmichael numbers} \\leq %(n)s',
    'nombres de Carmichael ≤ %(n)s': 'Carmichael numbers ≤ %(n)s',
    '%(a)s,\\ %(b)s\\ \\text{amicaux ?}': '%(a)s,\\ %(b)s\\ \\text{amicable?}',
    '%(a)s et %(b)s amicaux ?': '%(a)s and %(b)s amicable?',
    'Sommes des diviseurs stricts': 'Sums of proper divisors',
    'Nombres de Catalan': 'Catalan numbers',
    'Nombre de chiffres trop grand.': 'Too many digits.',
    "n est un nombre de Carmichael si et seulement s'il est composé, sans facteur carré, et si p − 1 divise n − 1 pour chaque facteur premier p.":
        'n is a Carmichael number if and only if it is composite, squarefree, and p − 1 divides n − 1 for every prime factor p.',
    "Deux nombres sont amicaux si chacun est la somme des diviseurs stricts de l'autre.":
        'Two numbers are amicable if each is the sum of the proper divisors of the other.',
    'diviseurs stricts de %(n)s': 'proper divisors of %(n)s',
    '%(k)s derniers chiffres': 'last %(k)s digits',
    'Oui : %(n)s est un nombre de Carmichael.': 'Yes: %(n)s is a Carmichael number.',
    "Non : %(n)s n'est pas un nombre de Carmichael.": 'No: %(n)s is not a Carmichael number.',
    '%(n)s est premier.': '%(n)s is prime.',
    'Pour tout a premier avec %(n)s, a^%(m)s ≡ 1 (mod %(n)s) : %(n)s passe le test de Fermat sans être premier.':
        'For every a coprime to %(n)s, a^%(m)s ≡ 1 (mod %(n)s): %(n)s passes the Fermat test without being prime.',
    'Oui : %(a)s et %(b)s sont amicaux.': 'Yes: %(a)s and %(b)s are amicable.',
    'Non : %(a)s et %(b)s ne sont pas amicaux.': 'No: %(a)s and %(b)s are not amicable.',
    '%(n)s a un facteur carré.': '%(n)s has a square factor.',
    # ---- kitchen measures, fuel economy
    '\\text{%(n)s %(u)s de %(i)s}': '\\text{%(n)s %(u)s of %(i)s}',
    '%(n)s %(u)s de %(i)s': '%(n)s %(u)s of %(i)s',
    'Consommation': 'Fuel economy',
    'Équivalences': 'Equivalents',
    "Valeur moyenne : la masse d'un volume de poudre dépend du tassement. Tasse française = 250 mL, cup américaine ≈ 236,6 mL.":
        'Average value: the mass of a volume of powder depends on how it is packed. US cup ≈ 236.6 mL, French "tasse" = 250 mL.',
    'miles par gallon (US)': 'miles per US gallon',
    # ---- probability
    'Comparaison avec la loi normale': 'Comparison with the normal distribution',
    'Pour une loi normale, P(|X − μ| ≥ %(k)s σ) ≈ %(p)s : la borne de Tchebychev est valable pour toute loi, mais souvent large.':
        "For a normal distribution, P(|X − μ| ≥ %(k)s σ) ≈ %(p)s: Chebyshev's bound holds for every distribution, but is often loose.",
    'pour toute loi de variance finie': 'for any distribution with finite variance',
    'Décision': 'Decision',
    'Valeurs critiques': 'Critical values',
    'Précisez le nombre de degrés de liberté, par ex. « p-valeur pour t = 2,1 avec 10 degrés de liberté ».':
        'Give the degrees of freedom, e.g. "p-value for t = 2.1 with 10 degrees of freedom".',
    'Au seuil de 5 % : on rejette H₀ (p < 0,05).': 'At the 5% level: reject H₀ (p < 0.05).',
    'Au seuil de 5 % : on ne rejette pas H₀ (p ≥ 0,05).': 'At the 5% level: do not reject H₀ (p ≥ 0.05).',
    'Au seuil de 1 % : on rejette H₀ (p < 0,01).': 'At the 1% level: reject H₀ (p < 0.01).',
    'Au seuil de 1 % : on ne rejette pas H₀ (p ≥ 0,01).': 'At the 1% level: do not reject H₀ (p ≥ 0.01).',
    # ---- geometry
    "\\text{diagonale d'un pavé } %(a)s \\times %(b)s \\times %(c)s": '\\text{diagonal of a box } %(a)s \\times %(b)s \\times %(c)s',
    "diagonale d'un pavé %(a)s × %(b)s × %(c)s": 'diagonal of a box %(a)s × %(b)s × %(c)s',
    'Rayon du cercle inscrit': 'Inradius',
    'Rayon du cercle circonscrit': 'Circumradius',
    'p : demi-périmètre ; A : aire (formule de Héron)': "p: semi-perimeter; A: area (Heron's formula)",
    'A : aire (formule de Héron)': "A: area (Heron's formula)",
    # ---- linear algebra
    'Théorème du rang': 'Rank-nullity theorem',
    'Rappel': 'Reminder',
    'Théorème de Cayley-Hamilton': 'Cayley-Hamilton theorem',
    'Puissances utilisées': 'Powers used',
    'Solution des moindres carrés': 'Least-squares solution',
    'Équations normales': 'Normal equations',
    'Base': 'Basis',
    'Une matrice carrée de taille au plus 4 est attendue.': 'A square matrix of size at most 4 is expected.',
    "Conséquence : l'inverse": 'Consequence: the inverse',
    'b doit avoir autant de composantes que A a de lignes.': 'b must have as many components as A has rows.',
    "Les colonnes de A sont liées : la solution des moindres carrés n'est pas unique.":
        'The columns of A are linearly dependent: the least-squares solution is not unique.',
    'Lien avec la régression': 'Link with regression',
    'rang de la famille de %(n)s vecteurs': 'rank of the family of %(n)s vectors',
    'Vecteurs superflus': 'Redundant vectors',
    'Non : la famille est libre (linéairement indépendante).': 'No: the vectors are linearly independent.',
    'Oui : la famille est liée (linéairement dépendante).': 'Yes: the vectors are linearly dependent.',
    'nombre de colonnes': 'number of columns',
    "Le noyau est l'ensemble des X tels que M X = 0 ; l'image est engendrée par les colonnes de M.":
        'The kernel is the set of X with M X = 0; the image is spanned by the columns of M.',
    'Toute matrice carrée annule son polynôme caractéristique :': 'Every square matrix is a root of its characteristic polynomial:',
    "Avec une colonne de 1, c'est la droite de régression y = %(a)s + %(b)s x des points (A[i,2], b[i]).":
        'With a column of ones, this is the regression line y = %(a)s + %(b)s x of the points (A[i,2], b[i]).',
    'Le sous-espace est réduit au vecteur nul.': 'The subspace is the zero vector alone.',
    "Comme le terme constant %(c)s n'est pas nul, M est inversible et M⁻¹ s'exprime avec les puissances de M :":
        'As the constant term %(c)s is not zero, M is invertible and M⁻¹ is a combination of powers of M:',
    # ---- shortest paths
    '\\text{plus court chemin de } %(a)s \\text{ à } %(b)s': '\\text{shortest path from } %(a)s \\text{ to } %(b)s',
    'plus court chemin de %(a)s à %(b)s': 'shortest path from %(a)s to %(b)s',
    'Plus court chemin': 'Shortest path',
    'Algorithme de Dijkstra': "Dijkstra's algorithm",
    'Graphe': 'Graph',
    'Donnez les arêtes et leurs poids, par ex. « A-B 1, B-C 2, A-C 4 » (A->B pour une arête orientée).':
        'Give the edges and their weights, e.g. "A-B 1, B-C 2, A-C 4" (A->B for a directed edge).',
    "Le départ et l'arrivée doivent être des sommets du graphe.": 'The start and the end must be vertices of the graph.',
    'Trop de sommets (12 au plus).': 'Too many vertices (12 at most).',
    "L'algorithme de Dijkstra demande des poids positifs.": "Dijkstra's algorithm needs nonnegative weights.",
    "%(b)s n'est pas accessible depuis %(a)s.": '%(b)s cannot be reached from %(a)s.',
    'étape': 'step',
    'À chaque étape, on fixe le sommet non encore traité le plus proche (en gras) et on met à jour les distances de ses voisins.':
        'At each step, the closest vertex not yet done (in bold) is fixed and the distances of its neighbours are updated.',
    'Graphe orienté': 'Directed graph',
    'Graphe non orienté': 'Undirected graph',
    # ---- vector calculus
    'Donnez un champ entre parenthèses, par ex. « (2xy, x^2) » ou « (x, y, z) ».': 'Give a field in parentheses, e.g. "(2xy, x^2)" or "(x, y, z)".',
    'Les composantes du champ doivent dépendre de %(v)s.': 'The components of the field must depend on %(v)s.',
    'Intégrale non calculée exactement.': 'Integral not computed exactly.',
    'Formule de Green-Riemann': "Green's theorem",
    'flux de F = %(F)s, V : %(V)s': 'flux of F = %(F)s, V: %(V)s',
    'Flux sortant': 'Outward flux',
    'Théorème de la divergence (Green-Ostrogradski)': 'Divergence theorem (Gauss-Ostrogradsky)',
    'aire de z = %(f)s, D : %(D)s': 'area of z = %(f)s, D: %(D)s',
    'Domaine non reconnu : le disque unité, un disque de rayon R ou un rectangle [a,b] x [c,d].':
        'Region not recognised: the unit disk, a disk of radius R or a rectangle [a,b] x [c,d].',
    "Surface non reconnue : la sphère unité, une sphère de rayon R ou le bord d'un pavé [a,b] x [c,d] x [e,f].":
        'Surface not recognised: the unit sphere, a sphere of radius R or the boundary of a box [a,b] x [c,d] x [e,f].',
    'Coordonnées sphériques': 'Spherical coordinates',
    "Oui : le champ dérive d'un potentiel (il est conservatif).": 'Yes: the field is the gradient of a potential (it is conservative).',
    "Non : le champ ne dérive pas d'un potentiel.": 'No: the field is not the gradient of a potential.',
    "Ce champ ne dérive d'aucun potentiel : ses dérivées croisées diffèrent.": 'This field has no potential: its cross partial derivatives differ.',
    'le bord étant parcouru dans le sens direct': 'the boundary being traversed counterclockwise',
    'Vérification sur le bord': 'Check on the boundary',
    "Avec P = −y, Q = x, l'intégrale vaut deux fois l'aire de D.": 'With P = −y, Q = x, the integral is twice the area of D.',
    'Longueur': 'Length',
    "Sur ℝ² ou ℝ³ (un ouvert étoilé), F dérive d'un potentiel si et seulement si ses dérivées croisées sont égales (rot F = 0) :":
        'On ℝ² or ℝ³ (a star-shaped open set), F is a gradient if and only if its cross partial derivatives are equal (curl F = 0):',
    'On vérifie que ∇φ = F.': 'Check: ∇φ = F.',
    'On dérive par rapport aux autres variables et on identifie avec les autres composantes.':
        'Differentiate with respect to the other variables and match the other components.',
    'intégrale curviligne calculée directement': 'line integral computed directly',
    # ---- ODE methods
    "Équation d'Euler (Cauchy-Euler) : on cherche des solutions x^r": 'Cauchy-Euler equation: look for solutions x^r',
    "Équation d'Euler (Cauchy-Euler) avec second membre": 'Cauchy-Euler equation with a right-hand side',
    "On applique la transformée de Laplace, avec L(y') = s Y − y(0), L(y'') = s² Y − s y(0) − y'(0) :":
        "Take the Laplace transform, with L(y') = s Y − y(0), L(y'') = s² Y − s y(0) − y'(0):",
    'On isole Y(s) :': 'Solve for Y(s):',
    'Transformée inverse :': 'Inverse transform:',
    'Wronskien': 'Wronskian',
    'Solution en série entière': 'Power series solution',
    'Transformée de Laplace': 'Laplace transform',
    "Ces dérivées diffèrent : l'équation n'est pas exacte. Facteur intégrant :": 'These derivatives differ: the equation is not exact. Integrating factor:',
    "Elles sont égales : l'équation est exacte, M dx + N dy est la différentielle d'une fonction F.":
        'They are equal: the equation is exact, M dx + N dy is the differential of a function F.',
    'forme implicite': 'implicit form',
    'Donnez 2 à 4 fonctions, par ex. « wronskien de e^x et e^(2x) ».': 'Give 2 to 4 functions, e.g. "Wronskian of e^x and e^(2x)".',
    "Les séries entières sont proposées pour les équations d'ordre 1 ou 2.": 'Power series are offered for equations of order 1 or 2.',
    "L'équation n'est pas exacte, et aucun facteur intégrant ne dépend de x seul ou de y seul.":
        'The equation is not exact, and no integrating factor depends on x alone or on y alone.',
    "W n'est pas identiquement nul : les fonctions sont linéairement indépendantes.": 'W is not identically zero: the functions are linearly independent.',
    "W est identiquement nul (cela ne suffit pas à conclure que les fonctions sont liées, sauf si ce sont des solutions d'une même équation linéaire).":
        'W is identically zero (this alone does not prove the functions dependent, unless they solve the same linear equation).',
    'Pas de solution en série entière trouvée en 0.': 'No power series solution found at 0.',
    "On cherche y = Σ aₙ xⁿ, on remplace dans l'équation et on identifie les coefficients de chaque puissance de x : on obtient une relation de récurrence entre les aₙ.":
        'Look for y = Σ aₙ xⁿ, substitute into the equation and match the coefficients of each power of x: this gives a recurrence between the aₙ.',
    'La méthode de Laplace demande une équation linéaire à coefficients constants, avec toutes les conditions initiales en 0.':
        'The Laplace method needs a linear equation with constant coefficients and all initial conditions at 0.',
    'Facteur intégrant': 'Integrating factor',
    "En multipliant par μ, le membre de gauche devient (μ y)'.": "Multiplying by μ turns the left-hand side into (μ y)'.",
    # ---- physics
    'circuit RC': 'RC circuit',
    'Constante de temps': 'Time constant',
    'effet Doppler': 'Doppler effect',
    "son dans l'air, c = 340 m/s": 'sound in air, c = 340 m/s',
    'Fréquence perçue': 'Observed frequency',
    'rendement de Carnot': 'Carnot efficiency',
    'Rendement maximal': 'Maximum efficiency',
    'loi de Hooke': "Hooke's law",
    'Raideur': 'Spring constant',
    'Hauteur maximale': 'Maximum height',
    'Durée du vol': 'Time of flight',
    'après %(k)s demi-vies': 'after %(k)s half-lives',
    'Fraction désintégrée': 'Fraction decayed',
    'Donnez R et C, par ex. « constante de temps RC avec R = 1 kΩ et C = 1 µF ».': 'Give R and C, e.g. "RC time constant with R = 1 kΩ and C = 1 µF".',
    'Donnez la vitesse de la source et la fréquence émise, par ex. « effet Doppler, source à 30 m/s, f = 500 Hz ».':
        'Give the speed of the source and the emitted frequency, e.g. "Doppler effect, source at 30 m/s, f = 500 Hz".',
    'La source doit aller moins vite que le son (340 m/s).': 'The source must be slower than sound (340 m/s).',
    "Le son paraît plus aigu quand la source s'approche, plus grave quand elle s'éloigne.":
        'The sound seems higher-pitched as the source approaches, lower as it moves away.',
    'Donnez les deux températures, par ex. « entre 300 K et 600 K ».': 'Give both temperatures, e.g. "between 300 K and 600 K".',
    'Les températures absolues doivent être positives.': 'Absolute temperatures must be positive.',
    'Aucun moteur réel fonctionnant entre ces deux sources ne peut faire mieux.': 'No real engine working between these two reservoirs can do better.',
    'Donnez la vitesse et le rayon, par ex. « force centripète sur 1 kg à 2 m/s sur un cercle de 0,5 m ».':
        'Give the speed and the radius, e.g. "centripetal force on 1 kg at 2 m/s on a 0.5 m circle".',
    'Le rayon ne peut pas être nul.': 'The radius cannot be zero.',
    'force centripète': 'centripetal force',
    'Force centripète': 'Centripetal force',
    'accélération centripète': 'centripetal acceleration',
    'Accélération centripète': 'Centripetal acceleration',
    "Donnez la force (ou la masse suspendue) et l'allongement, par ex. « raideur d'un ressort allongé de 2 cm par 5 N ».":
        'Give the force (or the hanging mass) and the extension, e.g. "spring constant if 5 N stretches 2 cm".',
    "L'allongement ne peut pas être nul.": 'The extension cannot be zero.',
    "À chaque demi-vie, le nombre de noyaux, et donc l'activité, est divisé par 2.": 'Each half-life halves the number of nuclei, and so the activity.',
    'Charge : u_C(t) = E (1 − e^(−t/τ)) ; à t = τ, le condensateur est chargé à 63 %, à t = 5τ à plus de 99 %.':
        'Charging: u_C(t) = E (1 − e^(−t/τ)); at t = τ the capacitor is 63% charged, at t = 5τ more than 99%.',
    'source mobile, observateur immobile': 'moving source, stationary observer',
    'températures en kelvins': 'temperatures in kelvins',
    'durée de charge à 99 % (5τ)': 'time to 99% charge (5τ)',
    "source qui s'approche": 'approaching source',
    "source qui s'éloigne": 'receding source',
    'Énergie élastique stockée : E = ½ k Δℓ² = %(e)s J.': 'Stored elastic energy: E = ½ k Δℓ² = %(e)s J.',
    'portée': 'range',
    'accélération centripète v²/r': 'centripetal acceleration v²/r',
    'F = m g, avec g = 9,81 m/s².': 'F = m g, with g = 9.81 m/s².',
    # ---- generating functions
    'On multiplie la relation par x^(n+2) et on somme pour n ≥ 0 :': 'Multiply the recurrence by x^(n+2) and sum over n ≥ 0:',
    'On isole F(x) :': 'Solve for F(x):',
    'Développement': 'Expansion',
    'Pas de forme close trouvée pour cette somme.': 'No closed form found for this sum.',
    'Je ne reconnais pas la règle de cette suite.': 'I do not recognise the rule of this sequence.',
    'plus petite racine en module de 1 − x − x²': 'smallest root in absolute value of 1 − x − x²',
}
