"""English strings for round 16: operations research (handlers/operations.py)."""

EN = {
    # simplex and linear programming
    "Tableaux du simplexe": "Simplex tableaux",
    "Méthode du simplexe": "Simplex method",
    "Programme linéaire non reconnu.": "Linear program not recognised.",
    "Contrainte illisible : « %(c)s ».": "Unreadable constraint: “%(c)s”.",
    "Donnez l'objectif et les contraintes, par ex. « méthode du simplexe max 3x + 5y sous x <= 4, 2y <= 12, 3x + 2y <= 18 ».":
        "Give the objective and the constraints, e.g. “simplex method max 3x + 5y subject to x <= 4, 2y <= 12, 3x + 2y <= 18”.",
    "Variables positives ou nulles : %(v)s ≥ 0 (implicite dans la méthode du simplexe).":
        "Non-negative variables: %(v)s ≥ 0 (implicit in the simplex method).",
    "tableau %(k)s : %(e)s entre (coefficient le plus négatif de z), %(s)s sort (plus petit rapport %(r)s)":
        "tableau %(k)s: %(e)s enters (most negative coefficient in z), %(s)s leaves (smallest ratio %(r)s)",
    "tableau %(k)s : %(e)s peut croître sans limite, le problème n'est pas borné":
        "tableau %(k)s: %(e)s can grow without limit, the problem is unbounded",
    "tableau %(k)s : plus aucun coefficient négatif sur la ligne z, l'optimum est atteint":
        "tableau %(k)s: no negative coefficient left in the z row, the optimum is reached",
    "Tableaux affichés pour la forme standard (maximisation, contraintes ≤ à second membre positif) ; ici l'optimum est obtenu en comparant les sommets.":
        "Tableaux are shown for the standard form (maximisation, ≤ constraints with non-negative right-hand sides); here the optimum is found by comparing the vertices.",
    "Variables d'écart %(s)s ≥ 0 pour passer aux égalités, base initiale formée des variables d'écart ; à chaque étape on fait entrer la variable de coefficient le plus négatif sur la ligne z et sortir celle du plus petit rapport b / coefficient (pivot encadré).":
        "Slack variables %(s)s ≥ 0 turn the constraints into equations, and the slack variables form the initial basis; at each step the variable with the most negative coefficient in the z row enters and the one with the smallest ratio b / coefficient leaves (boxed pivot).",
    # knapsack
    "Valeur maximale": "Maximum value",
    "Objets": "Items",
    "objet": "item",
    "objet %(i)s": "item %(i)s",
    "objets %(l)s, poids total %(w)s ≤ %(c)s": "items %(l)s, total weight %(w)s ≤ %(c)s",
    "valeur": "value",
    "valeur/poids": "value/weight",
    "sac à dos": "knapsack",
    "(poids, valeur)": "(weight, value)",
    "Méthode gloutonne": "Greedy method",
    "Donnez la capacité et les objets (poids, valeur), par ex. « sac à dos capacité 10, objets (5, 10), (4, 40), (3, 50) ».":
        "Give the capacity and the items (weight, value), e.g. “knapsack capacity 10 items (5, 10), (4, 40), (3, 50)”.",
    "Jusqu'à 20 objets de poids positifs.": "Up to 20 items with positive weights.",
    "Sac à dos fractionnaire : on prend les objets par rapport valeur/poids décroissant, le dernier en partie ; cette stratégie est optimale.":
        "Fractional knapsack: take the items by decreasing value/weight ratio, the last one in part; this strategy is optimal.",
    "Programmation dynamique : V(i, w) = max(V(i − 1, w), V(i − 1, w − wᵢ) + vᵢ), meilleure valeur avec les i premiers objets et une capacité w.":
        "Dynamic programming: V(i, w) = max(V(i − 1, w), V(i − 1, w − wᵢ) + vᵢ), the best value with the first i items and a capacity w.",
    "La méthode gloutonne (rapport valeur/poids décroissant) prend les objets %(l)s pour une valeur %(v)s":
        "The greedy method (decreasing value/weight ratio) takes items %(l)s for a value of %(v)s",
    " : elle est optimale ici.": ": it is optimal here.",
    " : elle n'est pas optimale.": ": it is not optimal.",
    # assignment
    "Affectation optimale": "Optimal assignment",
    "Méthode hongroise": "Hungarian method",
    "Donnez la matrice des coûts, par ex. « problème d'affectation [[9, 2, 7], [6, 4, 3], [5, 8, 1]] ».":
        "Give the cost matrix, e.g. “assignment problem [[9, 2, 7], [6, 4, 3], [5, 8, 1]]”.",
    "Une matrice carrée des coûts (de 2 × 2 à 9 × 9) est attendue.": "A square cost matrix (from 2 × 2 to 9 × 9) is expected.",
    "maximisation : on passe aux regrets (plus grand coefficient moins chaque gain)":
        "maximisation: switch to regrets (largest entry minus each payoff)",
    "on retranche à chaque ligne son minimum": "subtract from each row its minimum",
    "puis à chaque colonne son minimum": "then from each column its minimum",
    "une affectation sur des zéros (encadrés) existe déjà : elle est optimale": "an assignment on zeros (boxed) already exists: it is optimal",
    "après ajustements (retrancher le plus petit élément non couvert, l'ajouter aux intersections), l'affectation optimale (encadrée) porte sur des zéros":
        "after adjustments (subtract the smallest uncovered entry, add it at the intersections), the optimal assignment (boxed) lies on zeros",
    # transportation
    "Donnez les offres, les demandes et la matrice des coûts, par ex. « problème de transport offres 20, 30 demandes 10, 25, 15 coûts [[8, 6, 10], [9, 12, 13]] ».":
        "Give the supplies, the demands and the cost matrix, e.g. “transportation problem supply 20, 30 demand 10, 25, 15 costs [[8, 6, 10], [9, 12, 13]]”.",
    "La matrice des coûts doit avoir une ligne par source et une colonne par destination.":
        "The cost matrix needs one row per source and one column per destination.",
    "fictive": "dummy",
    "Offre totale supérieure à la demande : destination fictive de coût nul pour %(e)s unités.":
        "Total supply exceeds demand: a dummy destination with zero cost takes %(e)s units.",
    "Demande totale supérieure à l'offre : source fictive de coût nul pour %(e)s unités (demande non servie).":
        "Total demand exceeds supply: a dummy source with zero cost provides %(e)s units (unmet demand).",
    "offres": "supplies",
    "demandes": "demands",
    "offre": "supply",
    "demande": "demand",
    "Coût minimal": "Minimum cost",
    "quantités transportées": "quantities shipped",
    "Solution initiale (coin nord-ouest)": "Initial solution (north-west corner)",
    "coût": "cost",
    "à améliorer ensuite par la méthode des potentiels (stepping-stone)": "then improved by the MODI (stepping-stone) method",
    "déjà optimale ici": "already optimal here",
    "Équilibrage": "Balancing",
    # queues and inventory
    "Donnez le taux d'arrivée λ et le taux de service μ, par ex. « file M/M/1 avec λ = 4 et μ = 5 ».":
        "Give the arrival rate λ and the service rate μ, e.g. “M/M/1 queue with λ = 4 and μ = 5”.",
    "ρ = λ / (cμ) = %(r)s ≥ 1 : la file n'est pas stable, elle s'allonge indéfiniment.":
        "ρ = λ / (cμ) = %(r)s ≥ 1: the queue is not stable, it grows without bound.",
    "taux d'occupation des serveurs": "server utilisation",
    "clients dans le système": "customers in the system",
    "clients en attente": "customers waiting",
    "temps moyen dans le système": "mean time in the system",
    "temps moyen d'attente": "mean waiting time",
    "probabilité que le système soit vide": "probability that the system is empty",
    "probabilité d'attendre (formule d'Erlang C)": "probability of waiting (Erlang C formula)",
    "probabilité d'attendre": "probability of waiting",
    "Indicateurs de performance": "Performance measures",
    "Loi de Little": "Little's law",
    "L = λ W et Lq = λ Wq": "L = λ W and Lq = λ Wq",
    " (temps en %(u)s)": " (times in %(u)s)",
    "Nombre moyen de clients L, débit d'arrivée λ, temps moyen de séjour W : valable pour tout système stable.":
        "Mean number of customers L, arrival rate λ, mean time in the system W: valid for any stable system.",
    "Nombre moyen de clients": "Mean number of customers",
    "Temps moyen de séjour": "Mean time in the system",
    "Débit d'arrivée": "Arrival rate",
    "Donnez la demande D, le coût de commande S et le coût de stockage unitaire H, par ex. « quantité économique de commande D = 1000, S = 50, H = 2 ».":
        "Give the demand D, the ordering cost S and the unit holding cost H, e.g. “economic order quantity D = 1000, S = 50, H = 2”.",
    "Quantité économique": "Economic order quantity",
    "commandes par période": "orders per period",
    "intervalle entre deux commandes (fraction de période, soit ≈ %(d)s jours sur un an)":
        "time between orders (fraction of the period, i.e. ≈ %(d)s days over a year)",
    "coût annuel de commande + stockage, à parts égales à l'optimum": "annual ordering + holding cost, split equally at the optimum",
    "Coût total C(Q) = S D / Q + H Q / 2 (commandes + stock moyen Q/2), minimal quand les deux termes sont égaux.":
        "Total cost C(Q) = S D / Q + H Q / 2 (orders + average stock Q/2), smallest when both terms are equal.",
    # Markov chains
    "Au plus 200 étapes.": "At most 200 steps.",
    "Transitions en %(k)s étapes": "%(k)s-step transitions",
    "Le coefficient (i, j) de P^%(k)s est la probabilité d'aller de l'état i à l'état j en %(k)s étapes (équations de Chapman-Kolmogorov).":
        "Entry (i, j) of P^%(k)s is the probability of going from state i to state j in %(k)s steps (Chapman-Kolmogorov equations).",
    "Distribution après %(k)s étapes": "Distribution after %(k)s steps",
    "Il faut au moins un état absorbant (P(i, i) = 1) et un état transitoire.": "At least one absorbing state (P(i, i) = 1) and one transient state are needed.",
    "Certains états transitoires n'atteignent aucun état absorbant.": "Some transient states never reach an absorbing state.",
    "depuis l'état %(i)s": "from state %(i)s",
    "Probabilités d'absorption": "Absorption probabilities",
    "Temps moyen avant absorption": "Expected time to absorption",
    "étapes en moyenne depuis l'état %(i)s": "expected steps from state %(i)s",
    "Forme canonique de la chaîne": "Canonical form",
    "états absorbants %(a)s, transitoires %(t)s": "absorbing states %(a)s, transient %(t)s",
    "matrice fondamentale": "fundamental matrix",
    # games
    "dilemme du prisonnier": "prisoner's dilemma",
    "Se taire": "Stay silent",
    "Avouer": "Confess",
    "bataille des sexes": "battle of the sexes",
    "Opéra": "Opera",
    "Football": "Football",
    "pile ou face (matching pennies)": "matching pennies",
    "Pile": "Heads",
    "Face": "Tails",
    "jeu de la poule mouillée": "game of chicken",
    "Dévier": "Swerve",
    "Foncer": "Straight",
    "Donnez les gains des deux joueurs, par ex. « équilibre de Nash du jeu [[3, 0], [5, 1]] et [[3, 5], [0, 1]] » (joueur ligne puis joueur colonne).":
        "Give both players' payoffs, e.g. “Nash equilibrium of [[3, 0], [5, 1]] and [[3, 5], [0, 1]]” (row player, then column player).",
    "Les deux matrices de gains doivent avoir la même taille.": "Both payoff matrices must have the same size.",
    "équilibre en stratégies mixtes : le joueur ligne joue %(r)s avec la probabilité p, le joueur colonne joue %(c)s avec la probabilité q":
        "mixed-strategy equilibrium: the row player plays %(r)s with probability p, the column player plays %(c)s with probability q",
    "Aucun équilibre de Nash en stratégies pures.": "No Nash equilibrium in pure strategies.",
    "Équilibres de Nash": "Nash equilibria",
    "Matrice des gains": "Payoff matrix",
    "(gain du joueur ligne, gain du joueur colonne) ; meilleures réponses soulignées": "(row player's payoff, column player's payoff); best responses underlined",
    "Un couple de stratégies est un équilibre de Nash si aucun joueur n'a intérêt à changer seul de stratégie : les deux gains y sont des meilleures réponses.":
        "A pair of strategies is a Nash equilibrium if no player gains by changing strategy alone: both payoffs are best responses there.",
    "En stratégie mixte, chaque joueur choisit ses probabilités de façon à rendre l'autre indifférent entre ses deux stratégies.":
        "In mixed strategies, each player picks probabilities that make the other indifferent between their two strategies.",
    "Avouer est une stratégie dominante pour chacun, alors que (Se taire, Se taire) serait meilleur pour les deux : l'équilibre n'est pas un optimum de Pareto.":
        "Confess is a dominant strategy for each player, while (Stay silent, Stay silent) would be better for both: the equilibrium is not Pareto optimal.",
    "Donnez la matrice des gains du joueur ligne, par ex. « jeu à somme nulle [[3, -1], [-2, 4]] ».":
        "Give the row player's payoff matrix, e.g. “zero-sum game [[3, -1], [-2, 4]]”.",
    "Matrice de 5 × 5 au plus.": "A matrix of at most 5 × 5.",
    "minima des lignes %(r)s": "row minima %(r)s",
    "maxima des colonnes %(c)s": "column maxima %(c)s",
    "Point selle": "Saddle point",
    "valeur du jeu": "value of the game",
    "stratégies pures optimales": "optimal pure strategies",
    "Maximin et minimax": "Maximin and minimax",
    "maximin = minimax : le jeu a un point selle, aucun joueur n'a intérêt à mélanger ses stratégies.":
        "maximin = minimax: the game has a saddle point, no player gains by mixing strategies.",
    "Stratégies mixtes optimales": "Optimal mixed strategies",
    "joueur ligne (%(l)s)": "row player (%(l)s)",
    "joueur colonne (%(l)s)": "column player (%(l)s)",
    "maximin < minimax : pas de point selle, la valeur du jeu est atteinte en stratégies mixtes (théorème du minimax).":
        "maximin < minimax: no saddle point, the value of the game is reached with mixed strategies (minimax theorem).",
    "p rend le joueur colonne indifférent entre ses deux stratégies": "p makes the column player indifferent between their two strategies",
    # critical path
    "Tâche %(t)s donnée deux fois.": "Task %(t)s is given twice.",
    "Donnez les tâches, leurs durées et leurs prédécesseurs, par ex. « chemin critique A 3, B 2 après A, C 4 après A, D 1 après B et C ».":
        "Give the tasks, their durations and their predecessors, e.g. “critical path A 3, B 2 after A, C 4 after A, D 1 after B and C”.",
    "Prédécesseur inconnu : %(p)s.": "Unknown predecessor: %(p)s.",
    "Les dépendances forment un cycle.": "The dependencies form a cycle.",
    "Durée minimale du projet": "Shortest project duration",
    "chemin critique": "critical path",
    "tâche": "task",
    "au plus tôt": "earliest",
    "au plus tard": "latest",
    "Dates et marges": "Schedule and slack",
    "début–fin au plus tôt, début–fin au plus tard ; marge totale = début au plus tard − début au plus tôt":
        "earliest start–finish, latest start–finish; total slack = latest start − earliest start",
    "Passe avant : début au plus tôt = plus grande fin au plus tôt des prédécesseurs. Passe arrière : fin au plus tard = plus petit début au plus tard des successeurs. Les tâches de marge nulle forment le chemin critique : tout retard sur l'une d'elles retarde le projet.":
        "Forward pass: earliest start = largest earliest finish of the predecessors. Backward pass: latest finish = smallest latest start of the successors. Tasks with zero slack form the critical path: any delay on one of them delays the project.",
    # maximum flow
    "Donnez les arcs et leurs capacités, par ex. « flot maximal s-a 10, s-b 5, a-b 15, a-t 5, b-t 10 ».":
        "Give the arcs and their capacities, e.g. “max flow s-a 10, s-b 5, a-b 15, a-t 5, b-t 10”.",
    "Nommez la source s et le puits t, ou ajoutez « de A à F ».": "Name the source s and the sink t, or add “from A to F”.",
    "Flot maximal": "Maximum flow",
    "de %(s)s à %(t)s": "from %(s)s to %(t)s",
    "Chaînes augmentantes": "Augmenting paths",
    "Algorithme de Ford-Fulkerson (chaînes les plus courtes d'abord, Edmonds-Karp) : on augmente le flot le long de chaînes du graphe résiduel jusqu'à ce qu'il n'en reste plus.":
        "Ford-Fulkerson algorithm (shortest paths first, Edmonds-Karp): the flow is increased along paths of the residual graph until none is left.",
    "Coupe minimale": "Minimum cut",
    "coupe minimale": "minimum cut",
    "arcs coupés %(e)s : capacité de la coupe = flot maximal (théorème flot max / coupe min)":
        "cut arcs %(e)s: capacity of the cut = maximum flow (max-flow min-cut theorem)",
    "Flot sur chaque arc": "Flow on each arc",
    "Réseau": "Network",
    "Réseau de transport et coupe minimale": "Flow network and minimum cut",
    # decision under uncertainty
    "Donnez la matrice des gains (une ligne par décision, une colonne par état), par ex. « critère de Wald [[10, 2], [6, 5], [3, 8]] ».":
        "Give the payoff matrix (one row per decision, one column per state), e.g. “maximin decision payoff matrix [[10, 2], [6, 5], [3, 8]]”.",
    "Il faut une probabilité par état (colonne), de somme 1.": "One probability per state (column) is needed, summing to 1.",
    "pertes": "losses",
    "gains": "payoffs",
    "Wald (maximin, prudent)": "Wald (maximin, cautious)",
    "Wald (minimax, prudent)": "Wald (minimax, cautious)",
    "pire résultat de chaque décision %(l)s": "worst outcome of each decision %(l)s",
    "Maximax (optimiste)": "Maximax (optimistic)",
    "Minimin (optimiste)": "Minimin (optimistic)",
    "meilleur résultat de chaque décision %(l)s": "best outcome of each decision %(l)s",
    "Laplace (états équiprobables)": "Laplace (equally likely states)",
    "moyennes %(l)s": "means %(l)s",
    "Savage (minimax des regrets)": "Savage (minimax regret)",
    "regret maximal de chaque décision %(l)s": "largest regret of each decision %(l)s",
    "Hurwicz (α = %(a)s)": "Hurwicz (α = %(a)s)",
    "α × meilleur + (1 − α) × pire %(l)s": "α × best + (1 − α) × worst %(l)s",
    "Espérance (critère de Bayes)": "Expected value (Bayes criterion)",
    "espérances %(l)s": "expected values %(l)s",
    "Valeur de l'information parfaite": "Value of perfect information",
    "espérance avec information parfaite moins meilleure espérance sans information":
        "expected value with perfect information minus the best expected value without it",
    "Critères": "Criteria",
    "Autres critères": "Other criteria",
    "Matrice des regrets": "Regret matrix",
    "regret = meilleur résultat de l'état − résultat obtenu": "regret = best outcome for the state − outcome obtained",
    # continuous optimisation
    "Le point de départ doit avoir une coordonnée par variable.": "The starting point needs one coordinate per variable.",
    "Itération": "Iteration",
    "‖∇f‖ < 10⁻⁸ après %(k)s itérations": "‖∇f‖ < 10⁻⁸ after %(k)s iterations",
    "point critique exact": "exact critical point",
    "Pas de convergence : le pas α est sans doute trop grand (ou f n'est pas bornée inférieurement).":
        "No convergence: the step α is probably too large (or f is not bounded below).",
    "Condition de convergence": "Convergence condition",
    "f est quadratique de hessienne constante, de valeurs propres %(l)s : la méthode converge pour 0 < α < 2/λmax = %(b)s.":
        "f is quadratic with a constant Hessian of eigenvalues %(l)s: the method converges for 0 < α < 2/λmax = %(b)s.",
    "Hessienne singulière : la méthode de Newton s'arrête.": "Singular Hessian: Newton's method stops.",
    "point critique dégénéré": "degenerate critical point",
    "Point critique": "Critical point",
    "%(n)s, convergence quadratique en %(k)s itérations": "%(n)s, quadratic convergence in %(k)s iterations",
    "La méthode de Newton cherche un point critique (∇f = 0) : celui-ci n'est pas un %(w)s.":
        "Newton's method looks for a critical point (∇f = 0): this one is not a %(w)s.",
    "minimum": "minimum",
    "maximum": "maximum",
    "Au plus 3 variables, 4 inégalités et 2 égalités.": "At most 3 variables, 4 inequalities and 2 equations.",
    "stationnarité": "stationarity",
    "soit": "that is",
    "admissibilité duale, complémentarité, admissibilité primale": "dual feasibility, complementary slackness, primal feasibility",
    "Conditions KKT": "KKT conditions",
    "Aucun point ne vérifie les conditions KKT.": "No point satisfies the KKT conditions.",
    "Points KKT": "KKT points",
    "optimum": "optimum",
    "Problème convexe (objectif et contraintes convexes, égalités affines) : un point KKT est un optimum global.":
        "Convex problem (convex objective and constraints, affine equations): a KKT point is a global optimum.",
    "Les conditions KKT sont nécessaires (sous qualification des contraintes) ; on compare ici les points KKT obtenus.":
        "The KKT conditions are necessary (under a constraint qualification); the KKT points found are compared here.",
    # convexity
    "strictement convexe sur ℝ": "strictly convex on ℝ",
    "convexe sur ℝ": "convex on ℝ",
    "concave sur ℝ": "concave on ℝ",
    "ni convexe ni concave sur ℝ : convexe sur %(p)s, concave sur %(n)s": "neither convex nor concave on ℝ: convex on %(p)s, concave on %(n)s",
    "valeurs propres de H": "eigenvalues of H",
    "mineurs principaux dominants": "leading principal minors",
    "strictement convexe sur ℝ^%(n)s (H définie positive)": "strictly convex on ℝ^%(n)s (H positive definite)",
    "convexe sur ℝ^%(n)s (H semi-définie positive)": "convex on ℝ^%(n)s (H positive semidefinite)",
    "strictement concave sur ℝ^%(n)s (H définie négative)": "strictly concave on ℝ^%(n)s (H negative definite)",
    "concave sur ℝ^%(n)s (H semi-définie négative)": "concave on ℝ^%(n)s (H negative semidefinite)",
    "ni convexe ni concave (H indéfinie)": "neither convex nor concave (H indefinite)",
    "strictement convexe sur ℝ^%(n)s (H définie positive en tout point)": "strictly convex on ℝ^%(n)s (H positive definite everywhere)",
    "convexe sur ℝ^%(n)s (H semi-définie positive en tout point)": "convex on ℝ^%(n)s (H positive semidefinite everywhere)",
    "convexe là où la hessienne est semi-définie positive (Δ₁ ≥ 0, Δ₂ ≥ 0…) ; la conclusion dépend du point":
        "convex where the Hessian is positive semidefinite (Δ₁ ≥ 0, Δ₂ ≥ 0…); the answer depends on the point",
    "convexe nulle part : la hessienne n'est jamais semi-définie positive": "convex nowhere: the Hessian is never positive semidefinite",
    "pas convexe sur ℝ^%(n)s ; convexe sur la région %(z)s ∈ %(r)s, où la hessienne est semi-définie positive":
        "not convex on ℝ^%(n)s; convex on the region %(z)s ∈ %(r)s, where the Hessian is positive semidefinite",
    "Indéterminé.": "Undetermined.",
    "f est convexe si et seulement si sa hessienne est semi-définie positive en tout point (critère de Sylvester pour les mineurs).":
        "f is convex if and only if its Hessian is positive semidefinite everywhere (Sylvester's criterion for the minors).",
    "Une matrice est attendue, par ex. [[3, 0], [5, 1]].": "A matrix is expected, e.g. [[3, 0], [5, 1]].",
}
