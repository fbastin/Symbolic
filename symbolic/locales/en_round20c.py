"""English for round 20 (part C): numbers in words and letter games."""

EN = {
    # numbers in words
    "%(n)s en toutes lettres": "%(n)s in words",
    "ordinal de %(n)s": "ordinal of %(n)s",
    "Ordinal en toutes lettres": "Ordinal in words",
    "Abréviation": "Abbreviation",
    "Autre orthographe": "Other spelling",
    "orthographe rectifiée (1990)": "1990 spelling",
    "orthographe traditionnelle": "traditional spelling",
    "lecture en fractions décimales": "read as a decimal fraction",
    "Variantes régionales": "Regional variants",
    "en Belgique": "in Belgium",
    "en Suisse romande": "in French-speaking Switzerland",
    "et non « %(a)s » ni « %(b)s »": "not “%(a)s” nor “%(b)s”",
    "Nombre trop grand : jusqu'à 10^18 − 1.": "Number too large: up to 10^18 − 1.",
    "Un ordinal se forme sur un entier positif.": "An ordinal is formed from a positive integer.",
    "Une somme d'argent a au plus deux chiffres après la virgule.": "An amount of money has at most two digits after the decimal point.",
    "Sur un chèque": "On a check",
    "En cas de différence, la somme écrite en toutes lettres l'emporte sur la somme en chiffres.":
        "If they differ, the amount written in words prevails over the amount in figures.",
    "Orthographe rectifiée de 1990 : traits d'union entre tous les numéraux (million et milliard, des noms, restent séparés) ; "
    "l'orthographe traditionnelle reste correcte.":
        "French 1990 spelling: hyphens between all numerals (million and milliard, being nouns, stay apart); the traditional "
        "spelling remains correct.",
    "Orthographe traditionnelle : traits d'union entre dizaines et unités seulement, sauf autour de « et ».":
        "Traditional French spelling: hyphens only between tens and units, except around “et”.",
    "Usage belge : septante (70) et nonante (90) ; quatre-vingts (80) comme en France.":
        "Belgian usage: septante (70) and nonante (90); quatre-vingts (80) as in France.",
    "Usage suisse romand : septante, huitante et nonante (huitante surtout dans les cantons de Vaud, du Valais et de Fribourg).":
        "French-speaking Swiss usage: septante, huitante and nonante (huitante mostly in the cantons of Vaud, Valais and Fribourg).",
    # Roman numerals
    "reste": "remainder",
    "Le résultat n'a pas d'écriture romaine usuelle (seulement de 1 à 3999 ; pas de zéro ni de nombres négatifs).":
        "The result has no usual Roman form (only from 1 to 3999; no zero and no negative numbers).",
    # Scrabble
    "score au Scrabble de %(w)s": "Scrabble score of %(w)s",
    "Score": "Score",
    "%(n)s points": "%(n)s points",
    "Donnez un mot de 30 lettres au plus, par ex. « score au Scrabble de whisky ».":
        "Give a word of at most 30 letters, e.g. “Scrabble score of quixotic”.",
    "Le sac ne contient pas assez de %(l)s : il faudrait %(k)s joker(s) (valeur 0), sur 2.":
        "The bag does not hold enough %(l)s: %(k)s blank tile(s) (worth 0) would be needed, out of 2.",
    "Mot impossible à poser avec un seul sac (%(l)s en trop).": "Word impossible to play with a single set (too many %(l)s).",
    "Bonus de 50 points (non compté) si les 7 lettres du chevalet sont posées en un coup.":
        "Bonus of 50 points (not counted) if all 7 tiles of the rack are played in one move.",
    "Sans les cases lettre compte double ou triple ; ajoutez « mot compte double » ou « mot compte triple » pour une case mot.":
        "Without double or triple letter squares; add “double word” or “triple word” for a word square.",
    # NATO alphabet
    "alphabet de l'OTAN : %(w)s": "NATO alphabet: %(w)s",
    "Épellation": "Spelling",
    "Graphies officielles de l'OACI : « Alfa » et « Juliett » ; les chiffres se prononcent aussi « Tree », « Fower », « Fife » "
    "et « Niner » à la radio.":
        "Official ICAO spellings: “Alfa” and “Juliett”; on the radio the digits are also pronounced “Tree”, “Fower”, “Fife” "
        "and “Niner”.",
    # pangrams
    "%(w)s est-il un pangramme ?": "Is %(w)s a pangram?",
    "Non : il manque %(k)s lettre(s) : %(l)s.": "No: %(k)s letter(s) missing: %(l)s.",
    "Oui : les 26 lettres y sont, en %(n)s lettres.": "Yes: all 26 letters are there, in %(n)s letters.",
    "Un pangramme contient chacune des 26 lettres au moins une fois ; accents et ligatures comptent pour la lettre de base "
    "(é pour e, œ pour o et e).":
        "A pangram contains each of the 26 letters at least once; accented letters and ligatures count as their base letters.",
    # letter sums
    "somme des lettres de %(w)s (A = 1, …, Z = 26)": "letter sum of %(w)s (A = 1, …, Z = 26)",
    "Racine numérique de la somme : %(r)s ; nombre de lettres : %(n)s.": "Digital root of the sum: %(r)s; number of letters: %(n)s.",
    # longest common subsequence / substring
    "plus longue sous-chaîne commune": "longest common substring",
    "plus longue sous-séquence commune": "longest common subsequence",
    "Donnez deux mots de 200 caractères au plus.": "Give two words of at most 200 characters.",
    "une solution parmi d'autres possibles": "one solution among possibly several",
    "Une sous-chaîne est faite de caractères consécutifs ; une sous-séquence garde l'ordre mais peut sauter des caractères.":
        "A substring is made of consecutive characters; a subsequence keeps the order but may skip characters.",
    "Programmation dynamique : L(i, j) = L(i+1, j+1) + 1 si les caractères sont égaux, sinon max(L(i+1, j), L(i, j+1)) ; "
    "%(n)s × %(p)s cases.":
        "Dynamic programming: L(i, j) = L(i+1, j+1) + 1 if the characters are equal, otherwise max(L(i+1, j), L(i, j+1)); "
        "%(n)s × %(p)s cells.",
}
