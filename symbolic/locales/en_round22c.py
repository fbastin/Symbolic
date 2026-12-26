"""English for round 22 (part C): delay times, transposition, circle of fifths, IP membership, bandwidth and data size,
golden rectangle, paint mixing."""

EN = {
    # music
    "Accord transposé": "Transposed chord",
    "armure": "key signature",
    "Bémols": "Flats",
    "Correspondance": "Mapping",
    "Cycle des quintes": "Circle of fifths",
    "cycle des quintes": "circle of fifths",
    "dans le sens horaire, chaque tonalité est une quinte juste au-dessus de la précédente":
        "clockwise, each key is a perfect fifth above the previous one",
    "Délai": "Delay",
    "Délais à ce tempo": "Delays at this tempo",
    "délais d’écho": "delay times",
    "Dièses": "Sharps",
    "Douze quintes justes (rapport 3/2) dépassent sept octaves de 23,46 cents : c'est le comma pythagoricien.":
        "Twelve perfect fifths (ratio 3/2) overshoot seven octaves by 23.46 cents: the Pythagorean comma.",
    "en fréquence (pour un LFO synchronisé)": "as a frequency (for a synced LFO)",
    "en millisecondes ; pointée × 1,5, triolet × 2/3": "in milliseconds; dotted × 1.5, triplet × 2/3",
    "Intervalle supposé majeur (seconde, tierce, sixte, septième) ou juste (quarte, quinte, octave) ; précisez « tierce mineure » au besoin.":
        "Interval taken as major (second, third, sixth, seventh) or perfect (fourth, fifth, octave); say “minor third” if needed.",
    "Le tempo compte des noires ; un délai à la croche pointée (¾ de temps) est un réglage courant.":
        "The tempo counts quarter notes; a dotted-eighth delay (¾ of a beat) is a common setting.",
    "majeur": "major",
    "normale": "plain",
    "Notes transposées": "Transposed notes",
    "Ordre des altérations": "Order of accidentals",
    "pointée": "dotted",
    "relatif mineur": "relative minor",
    "transposition : %(i)s, %(w)s": "transposition: %(i)s, %(w)s",
    "triolet": "triplet",
    "Une tonalité et sa voisine ne diffèrent que d'une altération : ce sont les modulations les plus douces.":
        "Neighbouring keys differ by a single accidental: they are the smoothest modulations.",
    "vers le bas": "down",
    "vers le haut": "up",
    # networks
    "adresse ET masque : le réseau de l'adresse": "address AND mask: the address's network",
    "Appartenance": "Membership",
    "%(b)s n'est pas l'adresse du réseau : avec /%(p)s, le réseau commence à %(n)s.":
        "%(b)s is not the network address: with /%(p)s, the network starts at %(n)s.",
    "%(ip)s est dans %(net)s": "%(ip)s is in %(net)s",
    "%(ip)s n'est pas dans %(net)s": "%(ip)s is not in %(net)s",
    "non": "no",
    "%(n)s adresses": "%(n)s addresses",
    "Plage du réseau": "Network range",
    "réseau de %(n)s": "network of %(n)s",
    # bandwidth and data size
    "débit × durée, divisé par 8 pour passer des bits aux octets": "bit rate × duration, divided by 8 to go from bits to bytes",
    "Débit et durée doivent être positifs.": "Bit rate and duration must be positive.",
    "Débit nécessaire": "Required bandwidth",
    "débit pour %(s)s en %(d)s": "bandwidth for %(s)s in %(d)s",
    "Débit utile, sans le surcoût des protocoles : prévoyez 5 à 10 % de marge.":
        "Payload rate, without protocol overhead: allow a 5 to 10% margin.",
    "taille en bits divisée par la durée en secondes (1 octet = 8 bits)": "size in bits divided by the duration in seconds (1 byte = 8 bits)",
    "Taille et durée doivent être positives.": "Size and duration must be positive.",
    "Vidéo en ligne, ordres de grandeur : 720p ≈ 3 Mbit/s, 1080p ≈ 5 à 8 Mbit/s, 4K ≈ 15 à 25 Mbit/s.":
        "Streaming video, orders of magnitude: 720p ≈ 3 Mbit/s, 1080p ≈ 5 to 8 Mbit/s, 4K ≈ 15 to 25 Mbit/s.",
    "volume de %(d)s à %(r)s": "data for %(d)s at %(r)s",
    # golden rectangle
    "diagonale": "diagonal",
    "L/ℓ = (L + ℓ)/L = φ": "L/ℓ = (L + ℓ)/L = φ",
    "rectangle d’or": "golden rectangle",
    "rectangle d'or restant après avoir retiré le carré de côté ℓ": "golden rectangle left after removing the square of side ℓ",
    # colours
    "Calcul (moyenne RGB)": "Calculation (RGB average)",
    "Lumières : moyenne des composantes sRGB à parts égales, comme en CSS color-mix().":
        "Lights: average of the sRGB components in equal parts, as in CSS color-mix().",
    "Mélange de lumières (moyenne RGB)": "Mix of lights (RGB average)",
    "Mélange de peintures (cercle chromatique du peintre)": "Mix of paints (painter's colour wheel)",
    "Peintures : teintes moyennées sur le cercle du peintre (rouge, jaune, bleu primaires : bleu + jaune = vert, rouge + jaune = orange, "
    "rouge + bleu = violet) ; deux couleurs opposées donnent un gris brunâtre. Résultat indicatif : les pigments réels varient.":
        "Paints: hues averaged on the painter's wheel (red, yellow, blue primaries: blue + yellow = green, red + yellow = orange, "
        "red + blue = violet); two opposite colours give a brownish grey. Indicative only: real pigments vary.",
    "synthèse soustractive, modèle simplifié": "subtractive mixing, simplified model",
}
