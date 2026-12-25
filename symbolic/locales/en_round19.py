"""English for round 19 (part A): small gaps, check digits and identifiers."""

EN = {
    "Un mot est ici une suite quelconque de lettres de l'alphabet latin (26 lettres), qu'elle ait un sens ou non.":
        "A word here is any string of letters of the Latin alphabet (26 letters), meaningful or not.",
    'chiffre':
        'digit',
    'Validité':
        'Validity',
    'ISBN complet':
        'Complete ISBN',
    'Code complet':
        'Complete code',
    'RIB':
        'RIB',
    'IBAN correspondant':
        'Matching IBAN',
    'numéro de sécurité sociale':
        'French social security number',
    'inconnu ou fictif (%(m)s)':
        'unknown or fictitious (%(m)s)',
    'Lecture du numéro':
        'Reading the number',
    'numéro de TVA intracommunautaire':
        'EU VAT number',
    'SIREN':
        'SIREN',
    'numéro VIN':
        'VIN',
    "Le chiffre de contrôle (9e caractère) est obligatoire en Amérique du Nord ; les VIN européens ne l'utilisent pas toujours.":
        'The check digit (9th character) is mandatory in North America; European VINs do not always use it.',
    'valide : la clé %(c)s est correcte':
        'valid: the check key %(c)s is correct',
    'invalide : clé %(g)s, %(e)s attendue':
        'invalid: check key %(g)s, %(e)s expected',
    'valide : le chiffre de contrôle %(c)s est correct':
        'valid: the check digit %(c)s is correct',
    'invalide : chiffre de contrôle %(g)s, %(e)s attendu':
        'invalid: check digit %(g)s, %(e)s expected',
    'Chiffre de contrôle':
        'Check digit',
    'Numéro complet':
        'Complete number',
    'IMEI':
        'IMEI',
    'numéro SIRET':
        'SIRET number',
    'numéro SIREN':
        'SIREN number',
    "numéro d'assurance sociale (Canada)":
        'social insurance number (Canada)',
    'numéro de carte':
        'card number',
    'numéro (clé de Luhn)':
        'number (Luhn check)',
    'ISBN-10':
        'ISBN-10',
    'ISSN complet':
        'Complete ISSN',
    'Clé IBAN':
        'IBAN check digits',
    'IBAN complet':
        'Complete IBAN',
    'Clé RIB':
        'RIB key',
    'Clé':
        'Key',
    'homme (étranger, numéro provisoire)':
        'male (foreign national, temporary number)',
    'femme (étrangère, numéro provisoire)':
        'female (foreign national, temporary number)',
    'homme (numéro provisoire)':
        'male (temporary number)',
    'femme (numéro provisoire)':
        'female (temporary number)',
    'sexe':
        'sex',
    'année de naissance':
        'year of birth',
    '%(y)s (deux derniers chiffres)':
        '%(y)s (last two digits)',
    'mois de naissance':
        'month of birth',
    'département de naissance':
        'department of birth',
    "numéro d'ordre":
        'serial number',
    'Numéro de TVA':
        'VAT number',
    'La clé de Luhn ne détecte que les fautes de frappe (un chiffre erroné, la plupart des inversions de deux chiffres voisins) ; elle ne dit pas si la carte existe.':
        'The Luhn check only catches typing errors (one wrong digit, most swaps of two neighbouring digits); it does not tell whether the card exists.',
    'ISBN-13':
        'ISBN-13',
    'Un ISBN-13 commence par 978 ou 979.':
        'An ISBN-13 starts with 978 or 979.',
    "Préfixe 978 ou 979 : c'est aussi un ISBN-13.":
        'Prefix 978 or 979: this is also an ISBN-13.',
    'les quatre premiers caractères passent à la fin, la clé remplacée par 00':
        'the first four characters move to the end, with 00 for the check digits',
    'lettres remplacées par des nombres : %(l)s':
        'letters replaced by numbers: %(l)s',
    'reste par morceaux : on reporte le reste devant les chiffres suivants':
        'remainder piece by piece: each remainder is put in front of the next digits',
    '%(n)s caractères au lieu des %(e)s attendus pour ce pays.':
        '%(n)s characters instead of the %(e)s expected for this country.',
    'code banque, code guichet, numéro de compte':
        'bank code, branch code, account number',
    "né(e) à l'étranger":
        'born abroad',
    'commune':
        'municipality',
    'pays (code INSEE)':
        'country (INSEE code)',
    'Le SIREN %(s)s passe la clé de Luhn.':
        'The SIREN %(s)s passes the Luhn check.',
    'Attention : le SIREN %(s)s ne passe pas la clé de Luhn.':
        'Warning: the SIREN %(s)s fails the Luhn check.',
    "de droite à gauche, un chiffre sur deux est doublé (et diminué de 9 s'il dépasse 9)":
        'from right to left, every second digit is doubled (minus 9 if above 9)',
    'Exception : les établissements de La Poste (SIREN 356000000) utilisent une autre règle, la somme des chiffres multiple de 5.':
        'Exception: La Poste establishments (SIREN 356000000) use another rule, a digit sum that is a multiple of 5.',
    'poids 3 et 1 en alternance, en partant de la droite':
        'weights 3 and 1 alternately, starting from the right',
    'sans le préfixe 978, avec la clé modulo 11':
        'without the 978 prefix, with the modulo 11 check digit',
    "poids 8 à 2 ; un reste de 10 s'écrit X":
        'weights 8 to 2; a remainder of 10 is written X',
    "Un UPC-A précédé d'un 0 donne l'EAN-13 correspondant, avec la même clé.":
        'A UPC-A with a leading 0 is the matching EAN-13, with the same check digit.',
    '%(n)s caractères, la longueur attendue pour ce pays.':
        '%(n)s characters, the expected length for this country.',
    'lettres du compte : A, J → 1 ; B, K, S → 2 ; … ; I, R, Z → 9':
        'letters in the account: A, J → 1; B, K, S → 2; …; I, R, Z → 9',
    'lettres converties (A = 1, B = 2, …, J = 1, …, S = 2, …) ; le 9e caractère a un poids nul':
        'letters converted (A = 1, B = 2, …, J = 1, …, S = 2, …); the 9th character has weight 0',
    "poids 10 à 2 ; un reste de 10 s'écrit X":
        'weights 10 to 2; a remainder of 10 is written X',
    'préfixe 978, puis nouvelle clé GS1 (le X disparaît)':
        'prefix 978, then a new GS1 check digit (the X disappears)',
    'Corse : 2A est remplacé par 19 et 2B par 18 avant le calcul':
        'Corsica: 2A is replaced by 19 and 2B by 18 before the computation',
    'longueur inhabituelle pour ce réseau (%(n)s chiffres)':
        'unusual length for this network (%(n)s digits)',
    "valeur retenue":
        "value kept",
}
