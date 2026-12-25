"""English for round 19 (part B): seat apportionment, preference voting, voting power."""

EN = {
    # seat apportionment
    "Sainte-Laguë modifiée (1.4)": "modified Sainte-Laguë (1.4)",
    "plus forts restes (Hare)": "largest remainder (Hare)",
    "plus forts restes (Droop)": "largest remainder (Droop)",
    "Chaque siège va à la liste dont le quotient voix ÷ (sièges déjà obtenus + 1) est le plus grand. "
    "La méthode favorise légèrement les grandes listes.":
        "Each seat goes to the party with the largest quotient votes ÷ (seats already won + 1). "
        "The method slightly favours large parties.",
    "Chaque siège va à la liste dont le quotient voix ÷ (2 × sièges déjà obtenus + 1) est le plus grand : diviseurs 1, 3, 5, 7… "
    "La méthode est plus neutre entre grandes et petites listes que D'Hondt.":
        "Each seat goes to the party with the largest quotient votes ÷ (2 × seats already won + 1): divisors 1, 3, 5, 7… "
        "The method is more even-handed between large and small parties than D'Hondt.",
    "Sainte-Laguë avec un premier diviseur de 1.4 au lieu de 1 (diviseurs 1.4, 3, 5, 7…) : "
    "le premier siège d'une petite liste coûte plus cher (Norvège, Suède).":
        "Sainte-Laguë with a first divisor of 1.4 instead of 1 (divisors 1.4, 3, 5, 7…): "
        "a small party pays more for its first seat (Norway, Sweden).",
    "Chaque liste reçoit la partie entière de voix ÷ quota, avec le quota de Hare q = V ÷ S ; "
    "les sièges restants vont aux plus forts restes (méthode de Hamilton).":
        "Each party gets the whole part of votes ÷ quota, with the Hare quota q = V ÷ S; "
        "the remaining seats go to the largest remainders (Hamilton's method).",
    "Chaque liste reçoit la partie entière de voix ÷ quota, avec le quota de Droop q = ⌊V ÷ (S + 1)⌋ + 1 ; "
    "les sièges restants vont aux plus forts restes.":
        "Each party gets the whole part of votes ÷ quota, with the Droop quota q = ⌊V ÷ (S + 1)⌋ + 1; "
        "the remaining seats go to the largest remainders.",
    "Chaque liste reçoit d'abord un siège ; chaque siège suivant va au plus grand quotient voix ÷ √(k(k + 1)), "
    "k étant le nombre de sièges déjà obtenus (Chambre des représentants des États-Unis).":
        "Each party first gets one seat; every further seat goes to the largest quotient votes ÷ √(k(k + 1)), "
        "k being the number of seats already won (United States House of Representatives).",
    "Chaque liste reçoit d'abord un siège ; chaque siège suivant va au plus grand quotient voix ÷ k, "
    "k étant le nombre de sièges déjà obtenus. La méthode favorise les petites listes.":
        "Each party first gets one seat; every further seat goes to the largest quotient votes ÷ k, "
        "k being the number of seats already won. The method favours small parties.",
    "Voix": "Votes",
    "Quota exact": "Exact quota",
    "Sièges": "Seats",
    "quota exact = voix ÷ total × %(S)s sièges": "exact quota = votes ÷ total × %(S)s seats",
    "en gras : quotients qui obtiennent un siège": "in bold: quotients that win a seat",
    "premier siège d'office pour chaque liste": "first seat given to every party",
    "sièges 1 à %(n)s d'office (%(names)s)": "seats 1 to %(n)s given outright (%(names)s)",
    "quota de Hare": "Hare quota",
    "quota de Droop": "Droop quota",
    "quota de Droop (voix non entières : sans arrondi)": "Droop quota (votes not whole numbers: no rounding)",
    "%(k)s siège(s) attribué(s) aux quotients, %(r)s aux plus forts restes":
        "%(k)s seat(s) from the whole parts, %(r)s from the largest remainders",
    "Quota": "Quota",
    "DH : D'Hondt ; SL : Sainte-Laguë ; Ha et Dr : plus forts restes (Hare, Droop) ; HH : Huntington-Hill ; Ad : Adams":
        "DH: D'Hondt; SL: Sainte-Laguë; Ha and Dr: largest remainder (Hare, Droop); HH: Huntington-Hill; Ad: Adams",
    "SM : Sainte-Laguë modifiée": "SM: modified Sainte-Laguë",
    "Huntington-Hill et Adams exigent au moins un siège par liste": "Huntington-Hill and Adams need at least one seat per party",
    "Donnez le nombre de sièges et les voix de chaque liste, par ex. « méthode D'Hondt 8 sièges "
    "A 100000 B 80000 C 30000 D 20000 ».":
        "Give the number of seats and the votes of each party, e.g. “D'Hondt method 8 seats A 100000 B 80000 C 30000 D 20000”.",
    "Le nombre de sièges doit être compris entre 1 et 10000.": "The number of seats must be between 1 and 10000.",
    "Les voix doivent être positives.": "Votes must be positive.",
    "Aucune liste n'atteint le seuil.": "No party reaches the threshold.",
    "répartition proportionnelle": "proportional allocation",
    "%(m)s : %(S)s sièges, %(n)s listes": "%(m)s: %(S)s seats, %(n)s parties",
    "seuil de %(t)s": "threshold %(t)s",
    "La méthode %(m)s donne d'office un siège à chaque liste : il faut au moins autant de sièges que de listes.":
        "The %(m)s method gives every party a seat outright: there must be at least as many seats as parties.",
    "Répartition des sièges": "Seat allocation",
    "Égalité": "Tie",
    "Le dernier siège se joue à égalité : la loi électorale doit trancher (ici, la liste la plus "
    "nombreuse ou la première citée l'emporte).":
        "The last seat is a tie: the electoral law has to decide (here, the party with more votes, or the one listed first, wins).",
    "Quotients": "Quotients",
    "Ordre d'attribution": "Order of the seats",
    "Comparaison des méthodes": "Comparison of methods",
    "Indice de disproportionnalité de Gallagher : %(g)s (0 : parfaitement proportionnel).":
        "Gallagher index of disproportionality: %(g)s (0: perfectly proportional).",
    "Méthodes": "Methods",
    "Méthodes du plus fort quotient : D'Hondt (diviseurs 1, 2, 3…), Sainte-Laguë (1, 3, 5…), "
    "Huntington-Hill (√(k(k + 1))), Adams (k).":
        "Highest averages methods: D'Hondt (divisors 1, 2, 3…), Sainte-Laguë (1, 3, 5…), Huntington-Hill (√(k(k + 1))), Adams (k).",
    "Méthodes du plus fort reste : quota de Hare V ÷ S ou de Droop ⌊V ÷ (S + 1)⌋ + 1, "
    "puis les sièges restants aux plus grands restes.":
        "Largest remainder methods: Hare quota V ÷ S or Droop quota ⌊V ÷ (S + 1)⌋ + 1, then the remaining seats to the "
        "largest remainders.",
    "D'Hondt avantage les grandes listes, Adams les petites ; Sainte-Laguë et Hare sont les plus "
    "proportionnelles.":
        "D'Hondt favours large parties, Adams small ones; Sainte-Laguë and Hare are the most proportional.",
    "Seuil électoral": "Electoral threshold",
    "Sous le seuil, sans siège : %(l)s.": "Below the threshold, no seat: %(l)s.",
    "Les pourcentages servent de poids : seuls leurs rapports comptent.": "The percentages serve as weights: only their ratios matter.",
    # preference voting
    "égalité entre %(l)s": "tie between %(l)s",
    "méthode de Borda": "Borda count",
    "méthode de Condorcet": "Condorcet method",
    "méthode de Copeland": "Copeland's method",
    "vote alternatif (second tour instantané)": "instant-runoff voting",
    "scrutin à deux tours": "two-round system",
    "scrutin majoritaire à un tour": "plurality (first past the post)",
    "Donnez les préférences des votants, par ex. « Borda 5 votants A>B>C, 3 votants B>C>A, "
    "2 votants C>A>B ».":
        "Give the voters' preferences, e.g. “Borda 5 voters A>B>C, 3 voters B>C>A, 2 voters C>A>B”.",
    "élection": "election",
    "%(m)s : %(n)s votants, %(c)s candidats": "%(m)s: %(n)s voters, %(c)s candidates",
    "indéterminé (égalité)": "undecided (tie)",
    "aucun (cycle)": "none (cycle)",
    "aucun": "none",
    "Méthode": "Method",
    "Vainqueur": "Winner",
    "Vainqueur selon la méthode": "Winner by method",
    "points": "points",
    "Candidat": "Candidate",
    "Points": "Points",
    "Points de Borda": "Borda points",
    "%(m)s points pour un premier rang, puis un de moins à chaque rang, 0 au dernier":
        "%(m)s points for a first place, then one less for each place, 0 for the last",
    "aucun : cycle %(c)s": "none: cycle %(c)s",
    "aucun : aucun candidat ne bat tous les autres (duel à égalité)": "none: no candidate beats all the others (a tied duel)",
    "Vainqueur de Condorcet": "Condorcet winner",
    "Score de Copeland": "Copeland score",
    "victoires moins défaites en duel": "duels won minus duels lost",
    "Votants": "Voters",
    "Classement": "Ranking",
    "Profil des préférences": "Preference profile",
    "Premier tour": "First round",
    "premiers choix": "first choices",
    "Second tour": "Second round",
    "Indéterminé : égalité pour la qualification au second tour.": "Undecided: a tie for a place in the second round.",
    "les deux premiers du premier tour, départagés par les préférences": "the top two of the first round, decided by the preferences",
    "Inutile : majorité absolue dès le premier tour.": "Not needed: absolute majority in the first round.",
    "éliminé : %(l)s": "eliminated: %(l)s",
    "majorité absolue": "absolute majority",
    "tour %(k)s": "round %(k)s",
    "Tours": "Rounds",
    "Duels": "Head-to-head",
    "ligne contre colonne : nombre de votants qui préfèrent le candidat de la ligne":
        "row against column: number of voters who prefer the row candidate",
    "Paradoxe de Condorcet": "Condorcet paradox",
    "Aucun candidat ne bat tous les autres en duel : la majorité n'est pas transitive (%(c)s). Les méthodes de Borda, "
    "de Copeland ou le vote alternatif tranchent autrement.":
        "No candidate beats all the others head-to-head: the majority is not transitive (%(c)s). The Borda count, "
        "Copeland's method or instant-runoff voting decide otherwise.",
    "Pas de vainqueur de Condorcet": "No Condorcet winner",
    "Aucun candidat ne bat tous les autres : au moins un duel se termine à égalité.":
        "No candidate beats all the others: at least one duel is a tie.",
    "Perdant de Condorcet": "Condorcet loser",
    "%(c)s perd tous ses duels.": "%(c)s loses every duel.",
    # weighted voting games
    "Jeu trop grand : au plus 14 joueurs, ou des poids entiers plus petits.":
        "Game too large: at most 14 players, or smaller whole weights.",
    "Donnez le jeu sous la forme [quota; poids], par ex. « indice de Banzhaf [6; 4, 3, 2] ».":
        "Give the game as [quota; weights], e.g. “Banzhaf index [6; 4, 3, 2]”.",
    "Entre 2 et 40 joueurs sont attendus.": "Between 2 and 40 players are expected.",
    "Le quota dépasse le poids total : aucune coalition ne gagne.": "The quota exceeds the total weight: no coalition wins.",
    "Le quota doit être positif.": "The quota must be positive.",
    "jeu de vote pondéré": "weighted voting game",
    "Joueur": "Player",
    "Décisif": "Swings",
    "décisif : nombre de coalitions gagnantes que le joueur fait perdre en les quittant (%(t)s au total)":
        "swings: number of winning coalitions that lose when the player leaves (%(t)s in all)",
    "part des %(n)s! ordres d'arrivée où le joueur fait basculer la coalition":
        "share of the %(n)s! orders of arrival in which the player tips the coalition",
    "Indice de Banzhaf": "Banzhaf index",
    "Indice de Shapley-Shubik": "Shapley-Shubik index",
    "Coalitions gagnantes minimales": "Minimal winning coalitions",
    "%(p)s est un dictateur : son poids atteint seul le quota.": "%(p)s is a dictator: their weight alone reaches the quota.",
    "%(p)s a un droit de veto : aucune coalition ne gagne sans lui.": "%(p)s has a veto: no coalition wins without them.",
    "%(p)s est un joueur muet : il n'est jamais décisif, malgré un poids de %(w)s.":
        "%(p)s is a dummy: never decisive, despite a weight of %(w)s.",
    "Jeu impropre : le quota ne dépasse pas la moitié du poids total (%(W)s), deux coalitions disjointes peuvent gagner.":
        "Improper game: the quota is not above half the total weight (%(W)s), two disjoint coalitions can win.",
    "Définitions": "Definitions",
    "Banzhaf : ηi coalitions où le joueur i est décisif": "Banzhaf: ηi coalitions in which player i is decisive",
    "Shapley-Shubik : somme sur les coalitions S que i fait passer de perdante à gagnante":
        "Shapley-Shubik: sum over the coalitions S that i turns from losing to winning",
}
