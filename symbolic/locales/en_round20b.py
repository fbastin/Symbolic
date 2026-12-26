"""English for round 20 (part B): games and chance."""

EN = {
    # Monty Hall
    r"\text{problème de Monty Hall : %(n)s portes, le présentateur en ouvre %(m)s}":
        r"\text{Monty Hall problem: %(n)s doors, the host opens %(m)s}",
    "problème de Monty Hall : %(n)s portes, le présentateur en ouvre %(m)s": "Monty Hall problem: %(n)s doors, the host opens %(m)s",
    "Probabilité de gagner en changeant de porte": "Probability of winning by switching",
    "En gardant sa porte": "By sticking with the first door",
    "Raisonnement": "Reasoning",
    "Il faut au moins 3 portes.": "At least 3 doors are needed.",
    "Le présentateur ouvre entre 1 et n − 2 portes (ici n = %(n)s).": "The host opens between 1 and n − 2 doors (here n = %(n)s).",
    "Le présentateur sait où est la voiture, ouvre toujours des portes cachant une chèvre, choisies au hasard, et propose "
    "toujours de changer ; le joueur qui change choisit au hasard parmi les autres portes fermées.":
        "The host knows where the car is, always opens doors hiding a goat, chosen at random, and always offers to switch; "
        "a player who switches picks at random among the other closed doors.",
    "Changer de porte est toujours préférable : %(s)s > %(k)s.": "Switching is always better: %(s)s > %(k)s.",
    "changer": "switch",
    "la voiture est derrière une autre porte avec la probabilité (n − 1)/n ; elle est alors derrière l'une des n − m − 1 "
    "portes fermées restantes":
        "the car is behind another door with probability (n − 1)/n; it is then behind one of the n − m − 1 remaining closed doors",
    # St Petersburg
    r"\text{paradoxe de Saint-Pétersbourg}": r"\text{St. Petersburg paradox}",
    "paradoxe de Saint-Pétersbourg": "St. Petersburg paradox",
    "Le jeu": "The game",
    "Équivalent certain (utilité logarithmique)": "Certainty equivalent (logarithmic utility)",
    "Espérance du gain": "Expected payoff",
    "Espérance avec une banque limitée": "Expected payoff with a limited bank",
    "On lance une pièce jusqu'au premier pile ; s'il sort au k-ième lancer, le joueur gagne 2^k (2, 4, 8, …). Chaque terme "
    "de l'espérance vaut 1 : elle est infinie, alors que personne ne paierait cher pour jouer.":
        "A coin is tossed until the first head; if it comes at toss k, the player wins 2^k (2, 4, 8, …). Each term of the "
        "expectation equals 1: it is infinite, yet nobody would pay much to play.",
    "Avec une banque limitée": "With a limited bank",
    "résolution de Daniel Bernoulli (1738), pour un joueur sans autre fortune":
        "Daniel Bernoulli's resolution (1738), for a player with no other wealth",
    "gain plafonné à W = %(w)s ; L = %(l)s est le plus grand entier tel que 2^L ≤ W":
        "payoff capped at W = %(w)s; L = %(l)s is the largest integer with 2^L ≤ W",
    "si la banque ne peut pas payer plus de W, l'espérance devient modeste":
        "if the bank cannot pay more than W, the expectation becomes modest",
    # gambler's ruin
    r"\text{ruine du joueur : p = %(p)s, capital %(i)s, objectif %(n)s}": r"\text{gambler's ruin: p = %(p)s, start %(i)s, goal %(n)s}",
    "ruine du joueur : p = %(p)s, capital %(i)s, objectif %(n)s": "gambler's ruin: p = %(p)s, start %(i)s, goal %(n)s",
    r"\text{ruine du joueur}": r"\text{gambler's ruin}",
    "ruine du joueur": "gambler's ruin",
    "Probabilité d'atteindre l'objectif": "Probability of reaching the goal",
    "Il faut 0 < p < 1 et 0 < capital < objectif ≤ 10000.": "Need 0 < p < 1 and 0 < start < goal ≤ 10000.",
    "Probabilité de ruine": "Probability of ruin",
    "Durée moyenne du jeu": "Expected duration of the game",
    "Un joueur part de i jetons et mise 1 jeton à chaque partie, gagnée avec la probabilité p ; il s'arrête à 0 (ruine) ou "
    "à N (objectif). Par ex. « ruine du joueur p = 0,47 capital 10 objectif 20 ».":
        "A player starts with i chips and bets 1 chip on each round, won with probability p; play stops at 0 (ruin) or at N "
        "(goal). E.g. “gambler's ruin p = 0.47 start 10 goal 20”.",
    "Mise de 1 à chaque partie, gagnée avec la probabilité p (sinon perdue) ; le jeu s'arrête à 0 ou à l'objectif.":
        "A bet of 1 on each round, won with probability p (otherwise lost); play stops at 0 or at the goal.",
    "p = 1/2 par défaut (jeu équitable).": "p = 1/2 by default (fair game).",
    "jeu équitable : la fortune est une martingale": "fair game: the fortune is a martingale",
    "parties, en moyenne": "rounds, on average",
    # odds
    "Probabilité implicite": "Implied probability",
    "Conventions": "Conventions",
    r"\text{cotes décimales : %(o)s}": r"\text{decimal odds: %(o)s}",
    "cotes décimales : %(o)s": "decimal odds: %(o)s",
    "Marge du bookmaker": "Bookmaker margin",
    "cote décimale": "decimal odds",
    "cote fractionnaire": "fractional odds",
    "cote américaine": "American odds",
    "cote": "odds",
    "probabilité implicite": "implied probability",
    "sans la marge": "without the margin",
    "Arbitrage": "Arbitrage",
    r"\text{probabilité %(p)s en cotes}": r"\text{probability %(p)s as odds}",
    "probabilité %(p)s en cotes": "probability %(p)s as odds",
    "Cote décimale équitable": "Fair decimal odds",
    r"\text{cote %(a)s/%(b)s en faveur}": r"\text{odds %(a)s/%(b)s on}",
    r"\text{cote %(a)s/%(b)s (contre)}": r"\text{odds %(a)s/%(b)s (against)}",
    "cote %(a)s/%(b)s en faveur": "odds %(a)s/%(b)s on",
    "cote %(a)s/%(b)s (contre)": "odds %(a)s/%(b)s (against)",
    r"\text{cote américaine %(a)s}": r"\text{American odds %(a)s}",
    "cote américaine %(a)s": "American odds %(a)s",
    r"\text{cote décimale %(c)s}": r"\text{decimal odds %(c)s}",
    "cote décimale %(c)s": "decimal odds %(c)s",
    "Une cote de bookmaker contient une marge : la probabilité implicite surestime la vraie.":
        "Bookmaker odds include a margin: the implied probability overstates the true one.",
    "somme des probabilités implicites moins 1 (overround)": "sum of the implied probabilities minus 1 (overround)",
    "« sans la marge » : probabilités divisées par leur somme (méthode proportionnelle)":
        "“without the margin”: probabilities divided by their sum (proportional method)",
    "La somme des probabilités implicites est inférieure à 1 : en répartissant les mises en proportion de 1/c_i, le gain est assuré.":
        "The implied probabilities add up to less than 1: staking in proportion to 1/c_i guarantees a profit.",
    "Cote fractionnaire a/b (contre) : gain net a pour une mise b ; cote décimale : somme rendue pour une mise de 1, mise "
    "comprise ; cote américaine : gain net pour 100 misés (+) ou mise pour gagner 100 (−).":
        "Fractional odds a/b (against): net win a for a stake b; decimal odds: total return for a stake of 1, stake included; "
        "American odds: net win for 100 staked (+) or stake needed to win 100 (−).",
    "Une cote décimale est supérieure à 1 (somme rendue pour une mise de 1).":
        "Decimal odds are greater than 1 (total return for a stake of 1).",
    # Kelly
    r"\text{critère de Kelly : p = %(p)s, b = %(b)s}": r"\text{Kelly criterion: p = %(p)s, b = %(b)s}",
    "critère de Kelly : p = %(p)s, b = %(b)s": "Kelly criterion: p = %(p)s, b = %(b)s",
    r"\text{critère de Kelly}": r"\text{Kelly criterion}",
    "critère de Kelly": "Kelly criterion",
    "cote fractionnaire %(a)s/%(b)s : b = %(v)s": "fractional odds %(a)s/%(b)s: b = %(v)s",
    "cote décimale %(c)s : b = c − 1 = %(v)s": "decimal odds %(c)s: b = c − 1 = %(v)s",
    "Fraction optimale du capital": "Optimal fraction of the bankroll",
    "Il faut 0 < p < 1 et un gain net b > 0.": "Need 0 < p < 1 and net odds b > 0.",
    "Croissance logarithmique du capital": "Logarithmic growth of the bankroll",
    "Gain net": "Net odds",
    "p : probabilité de gagner ; q = 1 − p ; b : gain net pour 1 misé (cote décimale − 1). Par ex. « critère de Kelly p = 0,6 cote 2 ».":
        "p: probability of winning; q = 1 − p; b: net win per 1 staked (decimal odds − 1). E.g. “Kelly criterion p = 0.6 odds 2”.",
    "Mise": "Stake",
    "Beaucoup de parieurs misent une fraction de f* (demi-Kelly) : la croissance est un peu plus lente, mais les variations "
    "du capital sont bien plus faibles.":
        "Many bettors stake a fraction of f* (half Kelly): growth is a little slower, but the swings of the bankroll are much smaller.",
    "Pari à égalité (b = 1) faute de cote.": "Even-money bet (b = 1), as no odds were given.",
    "espérance négative ou nulle : ne pas parier": "zero or negative expectation: do not bet",
    "par pari ; le capital croît en moyenne comme e^(g n)": "per bet; the bankroll grows on average like e^(g n)",
    # craps
    r"\text{craps : ligne de passe}": r"\text{craps: pass line}",
    r"\text{craps : ne passe pas}": r"\text{craps: don't pass}",
    "craps : ligne de passe": "craps: pass line",
    "craps : ne passe pas": "craps: don't pass",
    "Probabilité de gagner (ligne de passe)": "Probability of winning (pass line)",
    "Avantage de la maison": "House edge",
    "Probabilité de gagner (ne passe pas)": "Probability of winning (don't pass)",
    "probabilité": "probability",
    "puis gagner": "then winning",
    "Ne passe pas": "Don't pass",
    "perte moyenne par unité misée (le pari paie 1 pour 1)": "average loss per unit staked (the bet pays 1 to 1)",
    "le 12 au premier lancer est un coup nul (probabilité 1/36)": "a 12 on the come-out roll is a push (probability 1/36)",
    "on gagne d'emblée sur 7 ou 11, on perd sur 2, 3 ou 12 ; sinon le point doit ressortir avant un 7":
        "an immediate win on 7 or 11, a loss on 2, 3 or 12; otherwise the point must come again before a 7",
    # Yahtzee
    r"\text{%(c)s avec 5 dés}": r"\text{%(c)s with 5 dice}",
    "%(c)s avec 5 dés": "%(c)s with 5 dice",
    "Un lancer de 5 dés": "One roll of 5 dice",
    "Yahtzee (5 dés identiques)": "Yahtzee (5 of a kind)",
    "grande suite": "large straight",
    "petite suite": "small straight",
    "full (3 + 2)": "full house (3 + 2)",
    "carré (au moins 4 identiques)": "four of a kind (at least 4 alike)",
    "brelan (au moins 3 identiques)": "three of a kind (at least 3 alike)",
    "Entre 1 et 50 lancers.": "Between 1 and 50 rolls.",
    "Probabilité en %(n)s lancers": "Probability in %(n)s rolls",
    "En un seul lancer": "In a single roll",
    "Probabilité en un lancer": "Probability in one roll",
    "En trois lancers": "In three rolls",
    "combinaison": "combination",
    "petite suite : au moins 4 valeurs consécutives ; le carré et le brelan comptent aussi les combinaisons meilleures":
        "small straight: at least 4 consecutive values; four and three of a kind also count the better combinations",
    "en gardant à chaque fois le plus grand groupe de dés identiques": "keeping the largest group of equal dice each time",
    "6 issues favorables sur 6^5 = 7776": "6 favourable outcomes out of 6^5 = 7776",
    "%(k)s issues favorables sur 6^5 = 7776": "%(k)s favourable outcomes out of 6^5 = 7776",
    # bridge
    "Répartitions des couleurs": "Suit distributions",
    r"\text{bridge : répartition %(r)s}": r"\text{bridge: %(r)s distribution}",
    "bridge : répartition %(r)s": "bridge: %(r)s distribution",
    r"\text{bridge : nombre de donnes}": r"\text{bridge: number of deals}",
    r"\text{bridge : nombre de mains}": r"\text{bridge: number of hands}",
    "bridge : nombre de donnes": "bridge: number of deals",
    "bridge : nombre de mains": "bridge: number of hands",
    "répartitions des 52 cartes entre les 4 joueurs ≈ %(d)s": "ways to share the 52 cards among the 4 players ≈ %(d)s",
    "mains de 13 cartes pour un joueur": "13-card hands for one player",
    "Nombre de donnes": "Number of deals",
    "répartition": "distribution",
    "Une répartition compte 13 cartes (par ex. 4-4-3-2).": "A distribution has 13 cards (e.g. 4-4-3-2).",
    "longueurs des 4 couleurs dans une main, dans n'importe quel ordre": "lengths of the 4 suits in a hand, in any order",
    "%(k)s façons d'attribuer ces longueurs aux 4 couleurs": "%(k)s ways to assign these lengths to the 4 suits",
    # lotteries
    "Probabilité de gagner le gros lot": "Probability of winning the jackpot",
    "Rangs de gain": "Prize tiers",
    "Gagner quelque chose": "Winning anything",
    "une chance sur": "1 in",
    "Espérance de gain": "Expected value",
    "Loto (FDJ)": "French Loto (FDJ)",
    "5 numéros parmi 49 et 1 numéro Chance parmi 10 ; grille à 2,20 € (règles depuis 2019).":
        "5 numbers out of 49 and 1 Lucky Number out of 10; €2.20 a line (rules since 2019).",
    "EuroMillions": "EuroMillions",
    "5 numéros parmi 50 et 2 étoiles parmi 12 ; grille à 2,50 €.": "5 numbers out of 50 and 2 Lucky Stars out of 12; €2.50 a line.",
    "5 numéros parmi 69 et 1 Powerball parmi 26 ; billet à 2 $ (règles depuis 2015), gains fixes sans Power Play.":
        "5 numbers out of 69 and 1 Powerball out of 26; $2 a ticket (rules since 2015), fixed prizes without Power Play.",
    "5 numéros parmi 70 et 1 Mega Ball parmi 24 ; billet à 5 $ (règles d'avril 2025).":
        "5 numbers out of 70 and 1 Mega Ball out of 24; $5 a ticket (rules of April 2025).",
    "Lotto 6/49 (Canada)": "Lotto 6/49 (Canada)",
    "6 numéros parmi 49, puis un numéro complémentaire tiré parmi les 43 restants ; billet à 3 $ (tirage principal).":
        "6 numbers out of 49, then a bonus number drawn from the remaining 43; $3 a ticket (main draw).",
    "une chance sur %(n)s par grille": "1 chance in %(n)s per line",
    "au moins le plus petit rang de gain": "at least the lowest prize tier",
    "numéros + numéros spéciaux trouvés": "numbers + special numbers matched",
    "numéros trouvés (compl. : numéro complémentaire)": "numbers matched (bonus: bonus number)",
    "compl.": "bonus",
    "valeur moyenne des gains fixes, par billet": "average value of the fixed prizes, per ticket",
    "rangs fixes": "fixed tiers",
    "Espérance positive seulement si le gros lot dépasse environ %(b)s %(c)s (avant impôts et sans partage).":
        "Positive expectation only if the jackpot exceeds about %(b)s %(c)s (before taxes and without sharing).",
    "espérance de gain net par billet, avant impôts et sans partage du gros lot":
        "expected net gain per ticket, before taxes and without jackpot sharing",
    "gros lot seul ; les autres rangs, à répartition, ajoutent un peu ; sans partage du gros lot":
        "jackpot only; the other, pari-mutuel tiers add a little; without jackpot sharing",
    # roulette
    "américaine (0 et 00)": "American (0 and 00)",
    "européenne (un seul 0)": "European (single 0)",
    "Paris": "Bets",
    "plein (1 numéro)": "straight up (1 number)",
    "cheval (2 numéros)": "split (2 numbers)",
    "transversale (3 numéros)": "street (3 numbers)",
    "carré (4 numéros)": "corner (4 numbers)",
    "sixain (6 numéros)": "six line (6 numbers)",
    "douzaine ou colonne (12 numéros)": "dozen or column (12 numbers)",
    "chance simple (18 numéros)": "even-money bet (18 numbers)",
    "cinq numéros (0, 00, 1, 2, 3)": "five numbers (0, 00, 1, 2, 3)",
    "pari": "bet",
    "paie": "pays",
    "gagne": "wins",
    "espérance": "expectation",
    "espérance par unité misée": "expectation per unit staked",
    r"\text{roulette %(k)s : %(b)s}": r"\text{%(k)s roulette: %(b)s}",
    "roulette %(k)s : %(b)s": "%(k)s roulette: %(b)s",
    "Probabilité de gagner": "Probability of winning",
    "Espérance par unité misée": "Expectation per unit staked",
    r"\text{roulette %(k)s}": r"\text{%(k)s roulette}",
    "roulette %(k)s": "%(k)s roulette",
    "%(c)s cases sur %(n)s ; paie %(pay)s pour 1": "%(c)s pockets out of %(n)s; pays %(pay)s to 1",
    "perte moyenne par unité misée, la même pour tous les paris": "average loss per unit staked, the same for every bet",
    "perte moyenne par unité misée, pour tous les paris sauf le pari à cinq numéros (7/38)":
        "average loss per unit staked, for every bet except the five-number bet (7/38)",
    "Avec la règle « la partage » (ou « en prison »), une chance simple ne perd que la moitié de la mise quand le 0 sort : "
    "l'avantage de la maison tombe à 1/74 ≈ 1,35 %.":
        "With the French half-back rule (partage, or prison), an even-money bet loses only half the stake when 0 comes up: "
        "the house edge drops to 1/74 ≈ 1.35%.",
    # martingale
    r"\text{martingale à la roulette %(k)s : mise %(b)s, capital %(c)s}": r"\text{martingale at %(k)s roulette: stake %(b)s, bankroll %(c)s}",
    "martingale à la roulette %(k)s : mise %(b)s, capital %(c)s": "martingale at %(k)s roulette: stake %(b)s, bankroll %(c)s",
    "Une série": "One series",
    "Il faut une mise de base positive et un capital au moins égal à la mise.":
        "Need a positive base stake and a bankroll at least equal to the stake.",
    "Probabilité de ruine en %(n)s tours": "Probability of ruin in %(n)s spins",
    "Entre 1 et 1000000 tours.": "Between 1 and 1000000 spins.",
    "au moins %(k)s pertes de suite pendant %(n)s tours": "at least %(k)s losses in a row during %(n)s spins",
    "perdre": "losing",
    "fois de suite": "times in a row",
    "le capital permet %(k)s mises doublées : %(b)s, %(b2)s, …, %(bk)s": "the bankroll allows %(k)s doubled stakes: %(b)s, %(b2)s, …, %(bk)s",
    "gain moyen d'une série (jusqu'au premier gain ou à la ruine) : négatif":
        "average gain of a series (until the first win or ruin): negative",
    "Sur une chance simple, on double la mise après chaque perte et on revient à la mise de base après un gain : chaque "
    "série gagne une mise de base, sauf la série perdante, qui coûte tout ce qui a été misé. L'espérance reste celle de la roulette.":
        "On an even-money bet, the stake is doubled after each loss and reset to the base stake after a win: each series wins "
        "one base stake, except the losing series, which costs everything staked. The expectation remains that of roulette.",
    "Capital de 1023 mises de base par défaut (10 pertes de suite).": "Bankroll of 1023 base stakes by default (10 losses in a row).",
    # Elo
    r"\text{Elo : A = %(a)s contre B = %(b)s}": r"\text{Elo: A = %(a)s vs B = %(b)s}",
    "Elo : A = %(a)s contre B = %(b)s": "Elo: A = %(a)s vs B = %(b)s",
    "Score attendu de A": "Expected score of A",
    r"\text{Elo : écart de %(d)s points}": r"\text{Elo: %(d)s-point gap}",
    "Elo : écart de %(d)s points": "Elo: %(d)s-point gap",
    "Score attendu du mieux classé": "Expected score of the higher-rated player",
    r"\text{classement Elo}": r"\text{Elo rating}",
    "classement Elo": "Elo rating",
    "Score attendu": "Expected score",
    "Nouveaux classements": "New ratings",
    "« Elo 1500 contre 1700 victoire k = 32 »": "“Elo 1500 vs 1700 win k = 32”",
    "score moyen par partie (victoire 1, nulle 1/2, défaite 0) ; B : %(e)s": "average score per game (win 1, draw 1/2, loss 0); B: %(e)s",
    "K = 20 par défaut (FIDE : 40 pour un nouveau joueur, 20 en dessous de 2400, 10 au-dessus).":
        "K = 20 by default (FIDE: 40 for a new player, 20 below 2400, 10 above).",
    # Nim
    "jeu de Marienbad": "Marienbad game",
    "jeu de Nim": "game of Nim",
    "le joueur qui prend le dernier objet perd": "the player who takes the last object loses",
    "le joueur qui prend le dernier objet gagne": "the player who takes the last object wins",
    r"\text{%(t)s : tas %(h)s (%(r)s)}": r"\text{%(t)s: heaps %(h)s (%(r)s)}",
    "%(t)s : tas %(h)s (%(r)s)": "%(t)s: heaps %(h)s (%(r)s)",
    "Somme de Nim": "Nim-sum",
    r"\text{jeu de Nim}": r"\text{game of Nim}",
    "Stratégie": "Strategy",
    "Au plus 30 tas d'au plus 10^9 objets.": "At most 30 heaps of at most 10^9 objects.",
    "retirer %(k)s du tas %(i)s (%(h)s → %(s)s)": "take %(k)s from heap %(i)s (%(h)s → %(s)s)",
    "Coup gagnant": "Winning move",
    "tas": "heap",
    "Règle « misère »": "Misère rule",
    "Théorème de Bouton": "Bouton's theorem",
    "Écrire la taille des tas en binaire et faire le « ou exclusif » (somme de Nim) : le joueur qui doit jouer perd si elle "
    "vaut 0 (théorème de Bouton), sinon il gagne en ramenant la somme à 0. Par ex. « nim 3 4 5 ».":
        "Write the heap sizes in binary and take their exclusive or (the Nim-sum): the player to move loses if it is 0 "
        "(Bouton's theorem), otherwise wins by bringing it back to 0. E.g. “nim 3 4 5”.",
    "Position perdante pour le joueur qui doit jouer : quoi qu'il fasse, l'adversaire peut gagner.":
        "Losing position for the player to move: whatever they do, the opponent can win.",
    "« ou exclusif » des tailles, chiffre binaire par chiffre binaire": "exclusive or of the sizes, binary digit by binary digit",
    "On joue comme au Nim normal (ramener la somme de Nim à 0), sauf quand le coup laisserait des tas d'au plus 1 objet : "
    "on laisse alors un nombre impair de tas de 1.":
        "Play as in normal Nim (bring the Nim-sum back to 0), except when the move would leave only heaps of at most 1 object: "
        "then leave an odd number of heaps of 1.",
    "Le joueur qui doit jouer perd exactement quand la somme de Nim vaut 0 ; sinon, un coup la ramène à 0.":
        "The player to move loses exactly when the Nim-sum is 0; otherwise, some move brings it back to 0.",
    "Variante du Nim popularisée par le film « L'Année dernière à Marienbad » (1961) : 4 rangées de 1, 3, 5 et 7 allumettes, "
    "et celui qui prend la dernière perd.":
        "A Nim variant made famous by the film “Last Year at Marienbad” (1961): 4 rows of 1, 3, 5 and 7 matches, and whoever "
        "takes the last one loses.",
    # Rubik's cube
    "11 demi-tours ou quarts de tour, 14 quarts de tour": "11 moves counting half turns, 14 quarter turns",
    r"\text{Rubik's cube %(n)s × %(n)s × %(n)s : nombre de positions}": r"\text{Rubik's cube %(n)s × %(n)s × %(n)s: number of positions}",
    "Rubik's cube %(n)s × %(n)s × %(n)s : nombre de positions": "Rubik's cube %(n)s × %(n)s × %(n)s: number of positions",
    "20 mouvements (demi-tours comptés comme un mouvement, 2010) ; 26 en quarts de tour (2014)":
        "20 moves (half turns counted as one move, 2010); 26 in quarter turns (2014)",
    "positions accessibles depuis le cube résolu": "positions reachable from the solved cube",
    "7 coins placés par rapport au huitième (7!), orientations libres de 6 d'entre eux (3^6).":
        "7 corners placed relative to the eighth (7!), free orientations for 6 of them (3^6).",
    "8 coins (8!) et 12 arêtes (12!), orientations 3^8 et 2^12 ; on divise par 12 : une seule orientation sur 3 des coins, "
    "une sur 2 des arêtes et une parité sur 2 des permutations sont accessibles.":
        "8 corners (8!) and 12 edges (12!), orientations 3^8 and 2^12; divided by 12: only one corner orientation in 3, one edge "
        "orientation in 2 and one permutation parity in 2 are reachable.",
    "8 coins (8! × 3^7), 24 arêtes (24!) et 24 centres en 6 groupes de 4 identiques (24!/(4!)^6) ; on divise par 24 : sans "
    "centre fixe, les 24 orientations du cube entier donnent la même position.":
        "8 corners (8! × 3^7), 24 edges (24!) and 24 centres in 6 groups of 4 identical ones (24!/(4!)^6); divided by 24: with "
        "no fixed centre, the 24 orientations of the whole cube give the same position.",
    "Nombre de Dieu": "God's number",
    "Toute position se résout en au plus %(g)s.": "Every position can be solved in at most %(g)s.",
    # Shannon number
    r"\text{nombre de Shannon (échecs)}": r"\text{Shannon number (chess)}",
    "nombre de Shannon (échecs)": "Shannon number (chess)",
    "Nombre de Shannon": "Shannon number",
    "Positions": "Positions",
    "Shannon estimait le nombre de positions à environ 10^43 ; le nombre de positions légales est d'environ 4,8 × 10^44 (Tromp, 2022).":
        "Shannon estimated the number of positions at about 10^43; the number of legal positions is about 4.8 × 10^44 (Tromp, 2022).",
    "estimation de la complexité de l'arbre du jeu d'échecs (Shannon, 1950)": "estimate of the game-tree complexity of chess (Shannon, 1950)",
    "environ 10^3 suites possibles pour un coup de chaque joueur, sur une partie typique de 40 coups":
        "about 10^3 possibilities for a move by each player, over a typical game of 40 moves",
    "Taux de retour entre 0 et 100 %.": "Payout rate between 0 and 100%.",
    "Les gains sont à répartition : la loterie reverse aux gagnants une part des mises, de l'ordre de la moitié pour les grandes "
    "loteries (précisez « taux de retour 52 %% » pour une autre valeur). Chaque grille perd donc en moyenne environ %(p)s de sa mise.":
        "Prizes are pari-mutuel: the lottery pays a share of the stakes back to the winners, about half for the big lotteries "
        "(give “payout 52%%” for another value). Each ticket therefore loses on average about %(p)s of its price.",
    "Le gros lot seul ne rembourse la mise en moyenne qu'au-delà d'environ %(b)s %(c)s (mise × %(n)s), sans partage.":
        "The jackpot alone pays the ticket back on average only above about %(b)s %(c)s (price × %(n)s), without sharing.",
    "en moyenne sur les tirages, avec un taux de retour aux joueurs r = %(r)s": "on average over the draws, with a payout rate r = %(r)s",
    "mise": "price",
}
