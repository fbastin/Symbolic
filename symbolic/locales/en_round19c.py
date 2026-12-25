"""English for round 19 (part C): puzzles and recreational mathematics."""

EN = {
    # sudoku
    "nombre de grilles de sudoku complètes": "number of complete sudoku grids",
    r"\text{nombre de grilles de sudoku complètes}": r"\text{number of complete sudoku grids}",
    "grilles 9 × 9 valides (Felgenhauer et Jarvis, 2005)": "valid 9 × 9 grids (Felgenhauer and Jarvis, 2005)",
    "À symétrie près": "Up to symmetry",
    "grilles essentiellement différentes (Russell et Jarvis, 2006)": "essentially different grids (Russell and Jarvis, 2006)",
    "Une grille à solution unique compte au moins 17 indices (McGuire, Tugemann et Civario, 2012).":
        "A grid with a unique solution has at least 17 clues (McGuire, Tugemann and Civario, 2012).",
    "Donnez la grille : 81 chiffres ligne par ligne, avec 0 ou . pour une case vide "
    "(par ex. « sudoku 530070000600195000098000060800060003400803001700020006060000280000419005000080079 »).":
        "Give the grid: 81 digits row by row, with 0 or . for an empty cell "
        "(e.g. “sudoku 530070000600195000098000060800060003400803001700020006060000280000419005000080079”).",
    "La grille compte %(n)s cases au lieu de 81 (9 lignes de 9 ; 0 ou . pour une case vide).":
        "The grid has %(n)s cells instead of 81 (9 rows of 9; 0 or . for an empty cell).",
    "ligne %(i)s": "row %(i)s",
    "colonne %(i)s": "column %(i)s",
    "région %(i)s": "box %(i)s",
    "Grille contradictoire : le %(d)s apparaît deux fois dans la %(u)s.": "Contradictory grid: %(d)s appears twice in %(u)s.",
    "sudoku, %(n)s cases données": "sudoku, %(n)s given cells",
    r"\text{sudoku, %(n)s cases données}": r"\text{sudoku, %(n)s given cells}",
    "Recherche trop longue pour cette grille.": "The search takes too long for this grid.",
    "Aucune solution : la grille est contradictoire.": "No solution: the grid is contradictory.",
    "Grille de départ": "Starting grid",
    "en gras : les chiffres donnés": "in bold: the given digits",
    "Solution unique.": "Unique solution.",
    "Plusieurs solutions : la grille est mal posée (une seule est montrée).":
        "Several solutions: the grid is ill-posed (only one is shown).",
    "Résolue par la seule logique : singletons nus et cachés, sans aucune hypothèse.":
        "Solved by logic alone: naked and hidden singles, without any guess.",
    "Singletons nus et cachés : %(a)s cases sur %(b)s avant toute hypothèse ; puis %(g)s essais (retours en arrière).":
        "Naked and hidden singles: %(a)s cells out of %(b)s before any guess; then %(g)s tries (backtracking).",
    "Moins de 17 indices : la solution ne peut pas être unique (McGuire, Tugemann et Civario, 2012).":
        "Fewer than 17 clues: the solution cannot be unique (McGuire, Tugemann and Civario, 2012).",
    # N queens
    "problème des n reines": "n queens problem",
    r"\text{problème des n reines}": r"\text{n queens problem}",
    "solutions": "solutions",
    "à symétrie près": "up to symmetry",
    "Problème": "Problem",
    "Placer n reines sur un échiquier n × n sans que deux d'entre elles se menacent (même ligne, même colonne ou même diagonale). "
    "Il y a une solution pour tout n ≥ 4.":
        "Place n queens on an n × n board so that no two attack each other (same row, same column or same diagonal). "
        "There is a solution for every n ≥ 4.",
    "%(n)s reines sur un échiquier %(n)s × %(n)s": "%(n)s queens, %(n)s × %(n)s board",
    r"\text{%(n)s reines sur un échiquier %(n)s × %(n)s}": r"\text{%(n)s queens, %(n)s × %(n)s board}",
    "dont %(f)s à rotation et symétrie près": "of which %(f)s up to rotation and reflection",
    "Inconnu : le dénombrement exact n'est connu que jusqu'à n = 27.": "Unknown: the exact count is known only up to n = 27.",
    "Aucune solution pour n = 2 ou 3.": "No solution for n = 2 or 3.",
    "Une solution": "One solution",
    "ligne de chaque reine, colonne par colonne": "row of each queen, column by column",
    "Ligne de chaque reine, colonne par colonne : %(l)s": "Row of each queen, column by column: %(l)s",
    "Notation échiquéenne": "Chess notation",
    "Deux reines se menacent sur une même ligne, une même colonne ou une même diagonale.":
        "Two queens attack each other on the same row, column or diagonal.",
    # magic squares
    "trivial": "trivial",
    "méthode siamoise (de La Loubère)": "Siamese method",
    "méthode des diagonales (ordre multiple de 4)": "diagonal method (order a multiple of 4)",
    "méthode de Strachey (ordre pair non multiple de 4)": "Strachey method (even order not a multiple of 4)",
    "toutes égales à %(v)s": "all equal to %(v)s",
    "carré magique ? matrice %(n)s × %(n)s": "magic square? %(n)s × %(n)s matrix",
    r"\text{carré magique ? matrice %(n)s × %(n)s}": r"\text{magic square? %(n)s × %(n)s matrix}",
    "Oui : carré magique normal d'ordre %(n)s, de constante %(m)s.": "Yes: a normal magic square of order %(n)s, with magic constant %(m)s.",
    "Oui : carré magique d'ordre %(n)s, de constante %(m)s (pas normal : ses nombres ne sont pas 1 à %(nn)s).":
        "Yes: a magic square of order %(n)s, with magic constant %(m)s (not normal: its numbers are not 1 to %(nn)s).",
    "Non : semi-magique seulement (lignes et colonnes de somme %(m)s, mais pas les diagonales).":
        "No: only semi-magic (rows and columns sum to %(m)s, but not the diagonals).",
    "Non : les sommes ne sont pas toutes égales.": "No: the sums are not all equal.",
    "Lignes": "Rows",
    "Colonnes": "Columns",
    "Antidiagonale": "Antidiagonal",
    "associatif : deux cases symétriques par rapport au centre ont toujours la même somme":
        "associative: any two cells symmetric about the centre add up to the same sum",
    "panmagique : les diagonales brisées ont aussi la somme magique": "pandiagonal: the broken diagonals also have the magic sum",
    "Constante magique": "Magic constant",
    "Un carré magique a autant de lignes que de colonnes.": "A magic square has as many rows as columns.",
    "somme de chaque ligne, colonne et diagonale avec les nombres 1 à %(nn)s":
        "sum of each row, column and diagonal with the numbers 1 to %(nn)s",
    "constante magique d'ordre %(n)s": "magic constant of order %(n)s",
    r"\text{constante magique d'ordre %(n)s}": r"\text{magic constant of order %(n)s}",
    "carré magique d'ordre %(n)s": "magic square of order %(n)s",
    r"\text{carré magique d'ordre %(n)s}": r"\text{magic square of order %(n)s}",
    "Aucun carré magique normal d'ordre 2 : a + b = a + c forcerait b = c.": "No normal magic square of order 2: a + b = a + c would force b = c.",
    "Carré magique": "Magic square",
    "construit par la %(m)s": "built with the %(m)s",
    "Construction": "Construction",
    "Par la %(m)s (carré trop grand pour être affiché).": "With the %(m)s (too large to display).",
    "On place 1 au milieu de la ligne du haut, puis chaque nombre suivant une case en haut à droite (en repassant "
    "de l'autre côté si l'on sort du carré) ; si cette case est déjà prise, on descend d'une case.":
        "Put 1 in the middle of the top row, then each next number one cell up and to the right (wrapping around "
        "when leaving the square); if that cell is taken, move one cell down instead.",
    "On écrit 1 à n² dans l'ordre, ligne par ligne, puis on remplace chaque nombre x situé sur une diagonale "
    "d'un bloc 4 × 4 par n² + 1 − x.":
        "Write 1 to n² in order, row by row, then replace each number x on a diagonal of a 4 × 4 block by n² + 1 − x.",
    "On découpe le carré en quatre carrés d'ordre m = n/2, remplis par la méthode siamoise en ajoutant 0 (en haut à gauche), "
    "m² (en bas à droite), 2m² (en haut à droite) et 3m² (en bas à gauche) ; puis on échange entre les deux moitiés "
    "les k = (n − 2)/4 premières colonnes (décalées d'une case sur la ligne du milieu) et les k − 1 dernières.":
        "Split the square into four squares of order m = n/2, filled by the Siamese method plus 0 (top left), "
        "m² (bottom right), 2m² (top right) and 3m² (bottom left); then swap between the top and bottom halves "
        "the first k = (n − 2)/4 columns (shifted by one cell on the middle row) and the last k − 1.",
    "Les %(n)s lignes, les %(n)s colonnes et les 2 diagonales ont pour somme %(m)s.":
        "The %(n)s rows, the %(n)s columns and the 2 diagonals all sum to %(m)s.",
    # Latin squares
    "carré latin ? matrice %(n)s × %(n)s": "Latin square? %(n)s × %(n)s matrix",
    r"\text{carré latin ? matrice %(n)s × %(n)s}": r"\text{Latin square? %(n)s × %(n)s matrix}",
    "Oui : chaque symbole apparaît une fois par ligne et une fois par colonne.": "Yes: each symbol appears once in every row and once in every column.",
    "Non : un symbole manque ou se répète dans une ligne ou une colonne.": "No: a symbol is missing or repeated in a row or a column.",
    "carrés latins d'ordre %(n)s": "Latin squares of order %(n)s",
    r"\text{carrés latins d'ordre %(n)s}": r"\text{Latin squares of order %(n)s}",
    "Nombre de carrés latins": "Number of Latin squares",
    "dont %(r)s réduits (première ligne et première colonne dans l'ordre)": "of which %(r)s reduced (first row and first column in order)",
    "Inconnu : le dénombrement exact n'est connu que jusqu'à n = 11.": "Unknown: the exact count is known only up to n = 11.",
    "Un carré latin": "A Latin square",
    "construction cyclique : chaque ligne décale la précédente d'un cran": "cyclic construction: each row shifts the previous one by one place",
    "Grille n × n remplie de n symboles, chacun une fois par ligne et une fois par colonne.":
        "An n × n grid filled with n symbols, each once in every row and once in every column.",
    # Tower of Hanoi
    "%(s)s s": "%(s)s s",
    "%(m)s min %(s)s s": "%(m)s min %(s)s s",
    "%(d)s jours": "%(d)s days",
    "%(y)s ans": "%(y)s years",
    "tours de Hanoï": "Tower of Hanoi",
    r"\text{tours de Hanoï}": r"\text{Tower of Hanoi}",
    "tours de Hanoï à %(n)s disques": "Tower of Hanoi with %(n)s disks",
    r"\text{tours de Hanoï à %(n)s disques}": r"\text{Tower of Hanoi with %(n)s disks}",
    "pour déplacer n disques : les n − 1 du dessus sur le piquet intermédiaire, le grand disque, puis les n − 1 par-dessus":
        "to move n disks: the top n − 1 onto the spare peg, then the largest disk, then the n − 1 on top of it",
    "Nombre minimal de déplacements": "Minimum number of moves",
    "Récurrence": "Recurrence",
    "Déplacements": "Moves",
    "%(i)s. disque %(k)s : %(a)s → %(b)s": "%(i)s. disk %(k)s: %(a)s → %(b)s",
    "Piquets": "Pegs",
    "A : départ, B : intermédiaire, C : arrivée ; le disque 1 est le plus petit.": "A: start, B: spare, C: target; disk 1 is the smallest.",
    "À un déplacement par seconde : %(d)s.": "At one move per second: %(d)s.",
    "Le disque k bouge 2^(n − k) fois : le plus petit un coup sur deux, toujours dans le même sens de rotation.":
        "Disk k moves 2^(n − k) times: the smallest every other move, always in the same direction of rotation.",
    # cryptarithms
    "Plus de 10 lettres différentes : impossible avec 10 chiffres.": "More than 10 different letters: impossible with 10 digits.",
    r"\text{cryptarithme : %(e)s}": r"\text{cryptarithm: %(e)s}",
    "cryptarithme : %(e)s": "cryptarithm: %(e)s",
    "Recherche trop longue pour ce cryptarithme.": "The search takes too long for this cryptarithm.",
    "Aucune solution (chiffres distincts pour des lettres distinctes, pas de zéro en tête).":
        "No solution (distinct digits for distinct letters, no leading zero).",
    "Lettres": "Letters",
    "au moins %(n)s solutions": "at least %(n)s solutions",
    "%(n)s solutions": "%(n)s solutions",
    " (10 premières montrées)": " (first 10 shown)",
    "Chaque lettre code un chiffre, deux lettres différentes des chiffres différents, et aucun nombre ne commence par 0.":
        "Each letter stands for a digit, different letters for different digits, and no number starts with 0.",
    # Josephus problem
    "problème de Josèphe": "Josephus problem",
    r"\text{problème de Josèphe}": r"\text{Josephus problem}",
    "n personnes en cercle ; on élimine une personne sur k jusqu'à ce qu'il n'en reste qu'une. "
    "J(n, k) est la place du survivant (par ex. J(41, 3) = 31).":
        "n people stand in a circle; every k-th person is eliminated until one remains. "
        "J(n, k) is the survivor's position (e.g. J(41, 3) = 31).",
    "Valeurs hors limites (n ≤ 10^12, k ≤ 10^4).": "Values out of range (n ≤ 10^12, k ≤ 10^4).",
    "construction cyclique, lignes et colonnes numérotées de 0 à n − 1": "cyclic construction, rows and columns numbered from 0 to n − 1",
    "problème de Josèphe : n = %(n)s personnes, une sur k = %(k)s éliminée": "Josephus problem: n = %(n)s people, every k-th eliminated, k = %(k)s",
    r"\text{problème de Josèphe : n = %(n)s personnes, une sur k = %(k)s éliminée}":
        r"\text{Josephus problem: n = %(n)s people, every k-th eliminated, k = %(k)s}",
    "Survivant": "Survivor",
    "place du survivant, en numérotant de 1 à n à partir de la première personne comptée":
        "position of the survivor, numbering 1 to n from the first person counted",
    "k = 2 par défaut : une personne sur deux est éliminée.": "k = 2 by default: every second person is eliminated.",
    "pour k = 2 : écrire n = 2^m + L avec 0 ≤ L < 2^m": "for k = 2: write n = 2^m + L with 0 ≤ L < 2^m",
    "Ordre d'élimination": "Elimination order",
    " ; survivant : %(s)s": "; survivor: %(s)s",
    # sliding puzzles
    "taquin": "sliding puzzle",
    r"\text{taquin}": r"\text{sliding puzzle}",
    "Règle de solvabilité": "Solvability rule",
    "Taquin 4 × 4 : une position est résoluble si et seulement si le nombre d'inversions plus le rang de la case vide "
    "compté depuis le bas est impair ; 3 × 3 : si le nombre d'inversions est pair.":
        "15-puzzle (4 × 4): a position is solvable if and only if the number of inversions plus the row of the blank "
        "counted from the bottom is odd; 8-puzzle (3 × 3): if the number of inversions is even.",
    "Nombre de positions": "Number of positions",
    "16!/2 = 10 461 394 944 000 positions résolubles (4 × 4) ; 9!/2 = 181 440 (3 × 3).":
        "16!/2 = 10,461,394,944,000 solvable positions (4 × 4); 9!/2 = 181,440 (3 × 3).",
    "Donnez les 9 ou 16 cases, ligne par ligne, avec 0 pour la case vide.": "Give the 9 or 16 cells, row by row, with 0 for the blank.",
    "Les cases doivent contenir 1 à %(n)s une fois chacun, et 0 pour la case vide.": "The cells must hold 1 to %(n)s once each, and 0 for the blank.",
    "taquin %(w)s × %(w)s": "%(w)s × %(w)s sliding puzzle",
    r"\text{taquin %(w)s × %(w)s}": r"\text{%(w)s × %(w)s sliding puzzle}",
    "Résoluble ?": "Solvable?",
    "Oui : la position peut être remise dans l'ordre.": "Yes: the position can be put back in order.",
    "Non : impossible de remettre les pièces dans l'ordre (parité).": "No: the tiles cannot be put back in order (parity).",
    "1 inversion": "1 inversion",
    "%(i)s inversions": "%(i)s inversions",
    "%(i)s, nombre %(p)s ; un taquin 3 × 3 est résoluble quand ce nombre est pair.":
        "%(i)s, an %(p)s number; a 3 × 3 puzzle is solvable when this number is even.",
    "%(i)s + case vide sur la ligne %(r)s depuis le bas = %(s)s, nombre %(p)s ; un taquin 4 × 4 est résoluble quand cette somme est impaire.":
        "%(i)s + blank on row %(r)s from the bottom = %(s)s, an %(p)s number; a 4 × 4 puzzle is solvable when this sum is odd.",
    "Position": "Position",
    "Solution optimale": "Optimal solution",
    "%(n)s coups ; pièces à faire glisser dans la case vide : %(m)s": "%(n)s moves; tiles to slide into the blank: %(m)s",
    "Déjà en ordre.": "Already in order.",
    "Minorant": "Lower bound",
    "Au moins %(d)s coups (somme des distances de Manhattan des pièces à leur place).":
        "At least %(d)s moves (sum of the Manhattan distances of the tiles to their places).",
}
