"""English for the ninth round: French number formats, roman numerals, physics and chemistry formulas, everyday
computations, geometry and dates phrased in words, and geography rankings."""

EN = {
    "Les chiffres romains ne s'écrivent que de 1 à 3999.": "Roman numerals only go from 1 to 3999.",
    "Aucune solution : l'équation se réduit à une égalité toujours fausse.":
        "No solution: the equation reduces to an equality that is always false.",
    "Toute valeur est solution : l'équation se réduit à une égalité toujours vraie.":
        "Every value is a solution: the equation reduces to an equality that is always true.",
}

EN.update({
    # physics
    "Force gravitationnelle": "Gravitational force", "force gravitationnelle": "gravitational force",
    "Vitesse de libération": "Escape velocity", "vitesse de libération": "escape velocity",
    "orbite circulaire": "circular orbit", "Période de révolution": "Orbital period", "vitesse orbitale": "orbital speed",
    "rayon de l'orbite R + h": "orbit radius R + h", "masse M": "mass M", "rayon R": "radius R",
    "Sans atmosphère ni rotation.": "Without atmosphere or rotation.",
    "distance moyenne entre les centres": "mean distance between the centres",
    "G = 6,674 × 10⁻¹¹ N·m²/kg²": "G = 6.674 × 10⁻¹¹ N·m²/kg²",
    "Précisez la distance entre les deux corps.": "Give the distance between the two bodies.",
    "Donnez deux masses et une distance, ou deux astres (la Terre et la Lune).":
        "Give two masses and a distance, or two bodies (the Earth and the Moon).",
    "La distance ne peut pas être nulle.": "The distance cannot be zero.",
    "loi de Coulomb": "Coulomb's law", "Force électrique": "Electric force",
    "Donnez deux charges et une distance, par ex. « force de Coulomb entre 1 µC et 2 µC à 10 cm ».":
        "Give two charges and a distance, e.g. “Coulomb force between 1 µC and 2 µC at 10 cm”.",
    "Répulsive : charges de même signe.": "Repulsive: charges of the same sign.",
    "Attractive : charges de signes opposés.": "Attractive: charges of opposite signs.",
    "résistances en parallèle": "resistors in parallel", "résistances en série": "resistors in series",
    "Résistance équivalente": "Equivalent resistance",
    "En parallèle, la résistance équivalente est plus petite que la plus petite résistance (%(r)s).":
        "In parallel, the equivalent resistance is smaller than the smallest resistor (%(r)s).",
    "Une résistance nulle court-circuite le montage.": "A zero resistance short-circuits the network.",
    "résistance équivalente U / I": "equivalent resistance U / I",
    "tir d'un projectile": "projectile launch", "Portée": "Range", "hauteur maximale": "maximum height", "durée du vol": "flight time",
    "Départ et arrivée à la même hauteur, sans frottement de l'air.": "Launch and landing at the same height, without air resistance.",
    "réfraction": "refraction", "Angle de réfraction": "Angle of refraction", "Angle critique": "Critical angle",
    "angle critique": "critical angle", "au-delà, réflexion totale": "beyond it, total internal reflection",
    "Réflexion totale : pas de rayon réfracté.": "Total internal reflection: no refracted ray.",
    "Donnez les deux indices, par ex. « loi de Snell n1 = 1, n2 = 1,5, angle 30° ».":
        "Give both indices, e.g. “Snell's law n1 = 1, n2 = 1.5, angle 30°”.",
    "lentille mince": "thin lens", "Position de l'image": "Image position", "Grandissement": "Magnification",
    "réelle, renversée": "real, inverted", "virtuelle, droite": "virtual, upright", "réelle, droite": "real, upright",
    "après la lentille": "beyond the lens", "du même côté que l'objet": "on the same side as the object",
    "L'objet est au foyer : l'image est à l'infini.": "The object is at the focal point: the image is at infinity.",
    "Donnez la focale et la distance de l'objet, par ex. « lentille de focale 10 cm, objet à 30 cm ».":
        "Give the focal length and the object distance, e.g. “lens of focal length 10 cm, object at 30 cm”.",
    "poussée d'Archimède": "buoyant force", "Poussée d'Archimède": "Buoyant force",
    "masse de fluide déplacée": "mass of displaced fluid", "ρ = %(r)s kg/m³ (%(f)s)": "ρ = %(r)s kg/m³ (%(f)s)",
    "gaz parfait": "ideal gas", "Volume molaire": "Molar volume", "Température": "Temperature",
    "Donnez trois grandeurs parmi p (Pa, bar, atm), V (L, m³), n (mol) et T (K, °C).":
        "Give three of p (Pa, bar, atm), V (L, m³), n (mol) and T (K, °C).",
    "chaleur": "heat", "Énergie thermique": "Thermal energy", "c = %(c)s J/(kg·K) (%(s)s)": "c = %(c)s J/(kg·K) (%(s)s)",
    "Précisez la substance (eau, fer, cuivre, aluminium…).": "Name the substance (water, iron, copper, aluminium…).",
    "Donnez les températures de départ et d'arrivée, par ex. « de 20 °C à 100 °C ».":
        "Give the start and end temperatures, e.g. “from 20 °C to 100 °C”.",
    "décroissance radioactive": "radioactive decay", "demi-vie donnée": "given half-life", "Fraction restante": "Remaining fraction",
    "Données": "Data", "demi-vie": "half-life", "durée écoulée": "elapsed time", "N(t)/N₀": "N(t)/N₀",
    "fraction désintégrée": "decayed fraction",
    "Donnez l'isotope (carbone 14…) ou la demi-vie, et la durée écoulée.":
        "Give the isotope (carbon 14…) or the half-life, and the elapsed time.",
    "Précisez la durée écoulée, par ex. « après 1000 ans ».": "Give the elapsed time, e.g. “after 1000 years”.",
    "moment d'une force": "torque", "Moment": "Torque", "Force perpendiculaire au bras de levier.": "Force perpendicular to the lever arm.",
    "travail d'une force": "work of a force", "Travail": "Work", "Force parallèle au déplacement (θ = 0).":
        "Force parallel to the displacement (θ = 0).",
    "énergie consommée": "energy used", "puissance électrique": "electric power", "Puissance": "Power", "puissance": "power",
    "pression": "pressure", "Pression": "Pressure", "pression hydrostatique": "hydrostatic pressure",
    "Pression due au fluide": "Pressure from the fluid", "pression totale, avec l'atmosphère": "total pressure, with the atmosphere",
    "pression totale": "total pressure", "La surface ne peut pas être nulle.": "The area cannot be zero.",
    "masse volumique": "density", "Masse volumique": "Density", "Le volume ne peut pas être nul.": "The volume cannot be zero.",
    "Plus dense que l'eau : coule dans l'eau.": "Denser than water: it sinks.",
    "Moins dense que l'eau : flotte sur l'eau.": "Less dense than water: it floats.",
    "Aussi dense que l'eau.": "As dense as water.",
    "accélération moyenne": "average acceleration", "Accélération moyenne": "Average acceleration", "en multiples de g": "in multiples of g",
    "Longueur d'onde": "Wavelength", "Énergie du photon": "Photon energy",
    # chemistry
    "Numéro atomique": "Atomic number", "Masse atomique": "Atomic mass", "Configuration électronique": "Electron configuration",
    "Position dans le tableau périodique": "Position in the periodic table", "période": "period", "groupe": "group", "bloc": "block",
    "électrons par couche": "electrons per shell", "lanthanide": "lanthanide", "actinide": "actinide",
    "isotope le plus stable": "most stable isotope", "Exception à la règle de Klechkowski.": "Exception to the aufbau (Madelung) rule.",
    "%(z)s protons et %(z)s électrons dans l'atome neutre.": "%(z)s protons and %(z)s electrons in the neutral atom.",
    "pH": "pH", "Remarques": "Notes", "Concentrations": "Concentrations",
    "La concentration doit être positive.": "The concentration must be positive.",
    "Acide fort : totalement dissocié dans l'eau.": "Strong acid: fully dissociated in water.",
    "Base forte : totalement dissociée dans l'eau.": "Strong base: fully dissociated in water.",
    "Les deux acidités comptées comme fortes : approximation.": "Both acidities counted as strong: an approximation.",
    "Solution très diluée : l'autoprotolyse de l'eau est prise en compte.": "Very dilute solution: the self-ionization of water is included.",
    "Acide faible, pKa = %(p)s.": "Weak acid, pKa = %(p)s.", "Base faible, pKa du couple = %(p)s.": "Weak base, pKa of the pair = %(p)s.",
    "taux de dissociation": "degree of dissociation",
    "pH connu pour les acides et bases fortes (HCl, NaOH…) et quelques acides faibles (acide acétique…).":
        "pH is known for strong acids and bases (HCl, NaOH…) and a few weak acids (acetic acid…).",
    "solution": "solution", "Concentration massique": "Mass concentration", "Concentration molaire": "Molar concentration",
    "masse molaire de %(f)s": "molar mass of %(f)s", "quantité de matière": "amount of substance",
    # everyday
    "indice de masse corporelle": "body mass index", "taille": "height", "IMC": "BMI", "Catégorie (OMS)": "Category (WHO)",
    "maigreur": "underweight", "corpulence normale": "normal weight", "surpoids": "overweight", "obésité modérée": "obesity (class I)",
    "obésité sévère": "obesity (class II)", "obésité morbide": "obesity (class III)",
    "masses correspondant à un IMC de 18,5 à 25 pour cette taille": "weights for a BMI of 18.5 to 25 at this height",
    "Indicateur pour les adultes : il ne distingue pas la masse musculaire de la masse grasse.":
        "An indicator for adults: it does not tell muscle from fat.",
    "Donnez la masse et la taille, par ex. « IMC 70 kg 1,75 m ».": "Give the weight and the height, e.g. “BMI 70 kg 1.75 m”.",
    "Taille non plausible : donnez-la en mètres ou en centimètres.": "Implausible height: give it in metres or centimetres.",
    "Heure": "Time", "Heure non valide.": "Invalid time.", "le lendemain": "the next day", "la veille": "the day before",
    "%(n)s jours plus tard": "%(n)s days later", "%(n)s jours plus tôt": "%(n)s days earlier", "Format 12 heures": "12-hour clock",
    "partage proportionnel": "proportional sharing", "Parts": "Shares", "Valeur d'une part": "Value of one part",
    "Les parts doivent être positives.": "The parts must be positive.",
    "Taux de TVA non précisé : taux normal de 20 % (France).": "VAT rate not given: the French standard rate of 20 %.",
    # geometry, numbers, cards
    "triangle de côtés": "triangle with sides", "Réponse": "Answer",
    "Oui : le triangle est rectangle (réciproque du théorème de Pythagore).":
        "Yes: the triangle is right-angled (converse of Pythagoras' theorem).",
    "Non : le triangle n'est pas rectangle.": "No: the triangle is not right-angled.",
    "Acutangle : tous les angles sont aigus.": "Acute: all angles are acute.", "Obtusangle : un angle est obtus.": "Obtuse: one angle is obtuse.",
    "Côté": "Side", "Rayon": "Radius", "Diamètre": "Diameter", "Aucune dimension positive ne correspond.": "No positive dimension fits.",
    "En chiffres": "In digits",
    "Oui, %(n)s est un %(k)s.": "Yes, %(n)s is a %(k)s.", "Non, %(n)s n'est pas un %(k)s.": "No, %(n)s is not a %(k)s.",
    "nombre triangulaire": "triangular number", "carré parfait": "perfect square", "cube parfait": "perfect cube",
    "nombre pentagonal": "pentagonal number", "nombre hexagonal": "hexagonal number", "nombre pair": "even number",
    "nombre impair": "odd number", "nombre premier": "prime number",
    "8n + 1 = %(v)s n'est pas un carré parfait.": "8n + 1 = %(v)s is not a perfect square.",
    "%(n)s n'est la puissance troisième d'aucun entier.": "%(n)s is not the cube of any integer.",
    "somme des diviseurs propres : %(s)s": "sum of proper divisors: %(s)s",
    "5n² + 4 ou 5n² − 4 est un carré parfait.": "5n² + 4 or 5n² − 4 is a perfect square.",
    "Ni 5n² + 4 ni 5n² − 4 n'est un carré parfait.": "Neither 5n² + 4 nor 5n² − 4 is a perfect square.",
    "Pas de la forme k(3k − 1)/2.": "Not of the form k(3k − 1)/2.", "Pas de la forme k(2k − 1).": "Not of the form k(2k − 1).",
    "aucun diviseur autre que 1 et lui-même": "no divisor other than 1 and itself",
    "1 n'est pas premier par convention.": "1 is not prime, by convention.",
    "tirage sans remise": "drawing without replacement", "%(n)s carte parmi %(N)s": "%(n)s card out of %(N)s",
    "%(n)s cartes parmi %(N)s": "%(n)s cards out of %(N)s", "Loi hypergéométrique": "Hypergeometric distribution",
    "%(K)s %(w)s dans un jeu de %(N)s cartes ; probabilité d'en obtenir exactement %(k)s en tirant %(n)s cartes sans remise.":
        "%(K)s %(w)s in a %(N)s-card deck; probability of getting exactly %(k)s when drawing %(n)s cards without replacement.",
    "Au moins un": "At least one", "Tirage impossible avec ce jeu.": "Impossible draw with this deck.",
    "Il manque l'expression après « %(c)s » : par exemple « %(e)s ».": "The expression after “%(c)s” is missing: for example “%(e)s”.",
    # geography
    "Comparaison (%(y)s)": "Comparison (%(y)s)", "Rapport": "Ratio", "Écart : %(d)s.": "Difference: %(d)s.",
    "%(a)s : %(r)s fois %(b)s.": "%(a)s: %(r)s times %(b)s.", "Pas de valeur dans les données pour %(p)s.": "No value in the data for %(p)s.",
    "Les données géographiques de Symbolic (celles d'Earth) ne contiennent pas les superficies : pas de superficie ni de densité de "
    "population. Population, PIB par habitant, villes et distances sont disponibles.":
        "Symbolic's geographic data (from Earth) has no land areas: no area and no population density. Population, GDP per capita, "
        "cities and distances are available.",
})

EN["Parenthèses non équilibrées dans « %(t)s » : %(a)s « %(o)s » pour %(b)s « %(c)s »."] = \
    "Unbalanced brackets in “%(t)s”: %(a)s “%(o)s” for %(b)s “%(c)s”."
