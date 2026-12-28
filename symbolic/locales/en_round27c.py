"""English for round 27, part C: element facts (symbol, electronegativity, isotopes), de Broglie wavelength from an energy,
heating a volume of water, energy cost, passé simple, hours and minutes, clock times, Julian dates, ISO weeks, month
calendars, the age of the universe, the periodic table, molecular formulas, screens and pixels, letter occurrences,
English verbs, and hints."""

EN = {
    # chemistry: element facts
    "Électronégativité": "Electronegativity",
    "échelle de Pauling": "Pauling scale",
    "Valeurs usuelles de Pauling (révision d'Allred, 1961 ; CRC Handbook) ; pour certains métaux elles changent avec le "
    "degré d'oxydation.": "Usual Pauling values (Allred's 1961 revision; CRC Handbook); for some metals they change with "
                          "the oxidation state.",
    "Abondances naturelles en nombre d'atomes (compositions représentatives IUPAC/CIAAW) ; demi-vies NUBASE2020.":
        "Natural abundances by number of atoms (IUPAC/CIAAW representative compositions); half-lives from NUBASE2020.",
    "Symbole chimique": "Chemical symbol",
    "Isotopes naturels": "Natural isotopes",
    "traces": "traces",
    "radioactif, demi-vie %(t)s": "radioactive, half-life %(t)s",
    "stable": "stable",
    "Origine": "Origin",
    "Du latin aurum.": "From the Latin aurum.",
    "Pas d'électronégativité de Pauling usuelle pour %(e)s (gaz noble ou valeur non tabulée).":
        "No usual Pauling electronegativity for %(e)s (noble gas or value not tabulated).",
    "Isotopes tabulés pour : %(l)s.": "Isotopes are tabulated for: %(l)s.",
    "Le fluor est l'élément le plus électronégatif.": "Fluorine is the most electronegative element.",
    "Même nombre de protons (%(z)s), nombre de neutrons N = A − Z différent.":
        "Same number of protons (%(z)s), different number of neutrons N = A − Z.",
    "moyenne pondérée des isotopes": "weighted mean of the isotopes",
    "isotopes": "isotopes",
    "Combustion complète dans le dioxygène : il se forme du dioxyde de carbone et de l'eau.":
        "Complete combustion in oxygen: carbon dioxide and water are formed.",
    "Combustion du dihydrogène dans le dioxygène : il se forme de l'eau.": "Combustion of hydrogen in oxygen: water is formed.",
    "Conditions normales (TPN) : 0 °C et 1 atm, d'où 22,414 L/mol. Les conditions standard de l'IUPAC (0 °C et 100 kPa) "
    "donnent 22,711 L/mol.": "Standard temperature and pressure taken as 0 °C and 1 atm, hence 22.414 L/mol. IUPAC's "
                            "standard conditions (0 °C and 100 kPa) give 22.711 L/mol.",
    "Formule semi-développée": "Condensed formula",
    "%(n)s atomes : ": "%(n)s atoms: ",
    "tableau périodique des éléments": "periodic table of the elements",
    "Tableau périodique": "Periodic table",
    "118 éléments en 7 périodes (lignes) et 18 groupes (colonnes) ; * lanthanides (Z = 57 à 71), ** actinides (Z = 89 à 103).":
        "118 elements in 7 periods (rows) and 18 groups (columns); * lanthanides (Z = 57 to 71), ** actinides (Z = 89 to 103).",
    "Exemple : « fiche du fer », « électronégativité du chlore », « isotopes de l'uranium ».":
        "Example: “element iron”, “electronegativity of chlorine”, “isotopes of uranium”.",
    # physics
    "%(k)s kWh = %(m)s MJ": "%(k)s kWh = %(m)s MJ",
    "Masse de l'eau : 1 L ≈ 1 kg (masse volumique ≈ 1000 kg/m³).": "Mass of the water: 1 L ≈ 1 kg (density ≈ 1000 kg/m³).",
    "quantité de mouvement p": "momentum p",
    "Ec ≪ m c² : la formule non relativiste λ ≈ h / √(2 m Ec) donne presque la même valeur.":
        "Ek ≪ m c²: the non-relativistic formula λ ≈ h / √(2 m Ek) gives almost the same value.",
    "Formule relativiste : Ec n'est pas petite devant m c².": "Relativistic formula: Ek is not small compared with m c².",
    "âge de l’Univers": "age of the Universe",
    "Comparaisons": "Comparisons",
    "Mission Planck, résultats 2018 (modèle ΛCDM, avec les données BAO) : temps écoulé depuis le Big Bang.":
        "Planck mission, 2018 results (ΛCDM model, with BAO data): time elapsed since the Big Bang.",
    "Système solaire : 4,568 milliards d'années": "Solar System: 4.568 billion years",
    "Terre : environ 4,54 milliards d'années": "Earth: about 4.54 billion years",
    # French verbs
    "Passé simple": "Simple past",
    # time, dates, calendars
    "format h:min": "h:min format",
    "format 12 h": "12-hour clock",
    "Jour": "Day",
    "Minuit = 0 h 00 ; minuit moins 20 minutes, c'est 23 h 40 la veille.":
        "Midnight = 0:00; 20 minutes before midnight is 23:40 the day before.",
    "Jour julien": "Julian day",
    "jour julien modifié, MJD = JD − 2400000,5": "modified Julian day, MJD = JD − 2400000.5",
    "Quantième": "Ordinal date",
    "jour %(n)s de l'année": "day %(n)s of the year",
    "« date julienne » au sens courant (agroalimentaire, armée)": "“Julian date” in the everyday sense (food industry, military)",
    "Le jour julien compte les jours depuis le 1er janvier 4713 av. J.-C. (calendrier julien proleptique) à midi : il "
    "commence à 12 h UT, d'où le ,5 à minuit.": "The Julian day counts days since noon on January 1, 4713 BC (proleptic "
                                              "Julian calendar): it starts at 12:00 UT, hence the .5 at midnight.",
    "L'époque J2000.0 est le 1er janvier 2000 à 12 h TT : JD 2451545,0.": "The J2000.0 epoch is January 1, 2000 at 12:00 TT: JD 2451545.0.",
    "semaine ISO %(w)s de %(y)s": "ISO week %(w)s of %(y)s",
    "Année": "Year",
    "%(y)s compte %(n)s semaines ISO": "%(y)s has %(n)s ISO weeks",
    "L'année %(y)s compte %(n)s semaines ISO.": "The year %(y)s has %(n)s ISO weeks.",
    "Norme ISO 8601 : les semaines commencent le lundi ; la semaine 1 est celle qui contient le premier jeudi de janvier "
    "(ou le 4 janvier).": "ISO 8601: weeks start on Monday; week 1 is the one that contains the first Thursday of January "
                         "(or January 4).",
    "Calendrier": "Calendar",
    "commence un %(d)s": "starts on a %(d)s",
    "semaines ISO %(a)s à %(b)s": "ISO weeks %(a)s to %(b)s",
    # screens and pixels
    "Nombre de pixels": "Number of pixels",
    "Format": "Format",
    "mégapixels": "megapixels",
    "format %(r)s": "aspect ratio %(r)s",
    "Densité de pixels": "Pixel density",
    "pixels par cm": "pixels per cm",
    "Écran": "Screen",
    "pas de pixel ≈ %(p)s mm": "pixel pitch ≈ %(p)s mm",
    "dalle ≈ %(a)s × %(b)s cm": "panel ≈ %(a)s × %(b)s cm",
    "ppp = pixels par pouce (ppi) ; au-delà d'environ 300 ppp à 30 cm, l'œil ne distingue plus les pixels.":
        "ppi = pixels per inch; beyond about 300 ppi at 30 cm, the eye no longer tells the pixels apart.",
    "La diagonale doit être positive.": "The diagonal must be positive.",
    "largeur : %(c)s cm (%(i)s %(u)s)": "width: %(c)s cm (%(i)s %(u)s)",
    "hauteur : %(c)s cm (%(i)s %(u)s)": "height: %(c)s cm (%(i)s %(u)s)",
    "Dimensions de l'image": "Picture size",
    "surface : %(s)s dm²": "area: %(s)s dm²",
    "Dimensions de la zone d'affichage, sans le cadre ; 1 pouce = 2,54 cm.": "Size of the display area, without the bezel; 1 inch = 2.54 cm.",
    "Format 16:9 supposé ; précisez « 4/3 » ou « 21/9 » pour un autre format.":
        "16:9 assumed; give “4:3” or “21:9” for another aspect ratio.",
    # text
    "occurrences de « %(a)s » dans « %(b)s »": "occurrences of “%(a)s” in “%(b)s”",
    "Nombre d'occurrences": "Number of occurrences",
    "rang de chaque occurrence (1 = premier caractère)": "position of each occurrence (1 = first character)",
    "Lettres accentuées comptées avec leur lettre de base (é compte comme e).":
        "Accented letters are counted with their base letter (é counts as e).",
    # English verbs
    "Formes principales": "Principal parts",
    "base verbale": "base form",
    "prétérit": "simple past",
    "participe présent": "present participle",
    "Présent simple": "Simple present",
    "Prétérit": "Simple past",
    "Autres temps": "Other tenses",
    "futur": "future",
    "present perfect": "present perfect",
    "présent continu": "present continuous",
    "irrégulier": "irregular",
    "régulier (-ed)": "regular (-ed)",
    # hints, VO2max
    "Les tailles de pantalon ne sont pas tabulées (le W d'un jean ≈ tour de taille en pouces). Pour les vêtements femme "
    "ou les vestes homme, donnez une taille : « taille 40 fr en us », « taille 50 homme en us ».":
        "Trouser sizes are not tabulated (the W of jeans ≈ waist in inches). For women's clothing or men's jackets, give a "
        "size: “size 40 fr to us”, “size 10 us to fr”.",
    "La VO2max s'estime à partir d'un test : par ex. « test de Cooper 2800 m » (distance courue en 12 min) ou « VO2max "
    "VMA 16 km/h ».": "VO2max is estimated from a test: e.g. “cooper test 2800 m” (distance run in 12 min) or “VO2max MAS "
                     "16 km/h”.",
}
