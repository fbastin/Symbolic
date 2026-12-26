"""English for round 21 (part B): health, cooking and sizes."""

EN = {
    # pregnancy
    "Date prévue d'accouchement": "Estimated due date",
    "Autres repères": "Other dates",
    "Cycle entre 21 et 40 jours.": "Cycle between 21 and 40 days.",
    "Aujourd'hui": "Today",
    "Estimation : seule une naissance sur vingt environ a lieu le jour prévu ; la plupart surviennent dans les deux semaines autour. "
    "L'échographie du premier trimestre fixe le terme plus précisément.":
        "Estimate: only about one birth in twenty happens on the due date; most happen within two weeks of it. The first-trimester "
        "ultrasound dates the pregnancy more precisely.",
    "premier jour des dernières règles": "first day of last period",
    "Cycle de %(c)s jours : dates décalées de %(s)s jours par rapport au cycle de 28 jours.":
        "%(c)s-day cycle: dates shifted by %(s)s days from the 28-day cycle.",
    "40 semaines d'aménorrhée, soit 280 jours (règle de Naegele)": "40 weeks after the last period, i.e. 280 days (Naegele's rule)",
    "terme à 41 SA, souvent retenu en France": "41 weeks, the term often used in France",
    "conception, vers le 14e jour du cycle": "conception, around day 14 of the cycle",
    "%(w)s SA + %(d)s j (%(g)s semaines de grossesse)": "%(w)s weeks + %(d)s days gestational age (%(g)s weeks since conception)",
    "trimestre %(t)s": "trimester %(t)s",
    # alcohol
    "%(n)s × %(g)s g d'alcool pur": "%(n)s × %(g)s g of pure alcohol",
    "Alcoolémie estimée": "Estimated blood alcohol",
    "Limites légales de conduite": "Legal driving limits",
    "Avertissement": "Warning",
    "Alcool pur": "Pure alcohol",
    "En unités": "In units",
    "Donnez le sexe, la masse et les verres, par ex. « alcoolémie homme 80 kg 3 verres après 1 h ».":
        "Give the sex, the body mass and the drinks, e.g. \"blood alcohol male 80 kg 3 drinks after 1 hour\".",
    "Estimation grossière : l'alcoolémie réelle dépend du repas, de la vitesse de consommation, du foie, des médicaments… "
    "(élimination de 0,10 à 0,20 g/L par heure). Ne vous en servez jamais pour décider de conduire : seul un éthylotest le dit, "
    "et le plus sûr est de ne pas conduire après avoir bu.":
        "Rough estimate: the real blood alcohol depends on food, drinking speed, the liver, medication… (elimination 0.10 to 0.20 g/L "
        "per hour). Never use it to decide whether to drive: only a breath test tells, and the safest is not to drive after drinking.",
    "Donnez le degré d'alcool, par ex. « 50 cl à 5 % ».": "Give the strength, e.g. \"500 ml at 5%\".",
    "Degré entre 0 et 100 %.": "Strength between 0 and 100%.",
    "Repères à moindre risque : en France, pas plus de 10 verres standard (10 g) par semaine ni plus de 2 par jour ; au Royaume-Uni, "
    "pas plus de 14 unités par semaine.":
        "Low-risk guidelines: France at most 10 standard drinks (10 g) a week and 2 a day; UK at most 14 units a week.",
    "Donnez le volume et le degré, par ex. « unités d'alcool 75 cl à 12 % ».": "Give the volume and the strength, e.g. \"alcohol units 750 ml at 12%\".",
    "d’alcool": "of alcohol",
    "alcool bu": "alcohol drunk",
    "pic, sans élimination": "peak, before elimination",
    "%(h)s h": "%(h)s h",
    "France : 0,5 g/L (0,2 g/L en permis probatoire)": "France: 0.5 g/L (0.2 g/L for probationary licences)",
    "Canada et Québec : 0,08 % (0,8 g/L) au Code criminel ; zéro pour les jeunes conducteurs au Québec":
        "Canada and Quebec: 0.08% (0.8 g/L) under the Criminal Code; zero for young drivers in Quebec",
    "États-Unis : 0,08 %": "United States: 0.08%",
    "formule de Widmark": "Widmark formula",
    "pour revenir à 0, à %(b)s g/L par heure": "to get back to 0, at %(b)s g/L per hour",
    "pour descendre sous 0,5 g/L": "to get below 0.5 g/L",
    "volume × degré × masse volumique de l'éthanol (0,789 g/mL)": "volume × strength × density of ethanol (0.789 g/mL)",
    "verres standard français (10 g)": "French standard drinks (10 g)",
    "unités britanniques (10 mL, environ 8 g)": "UK units (10 mL, about 8 g)",
    "standard drinks américains (14 g)": "US standard drinks (14 g)",
    "verres standard canadiens (13,45 g)": "Canadian standard drinks (13.45 g)",
    # water
    "Eau par jour": "Water per day",
    "À boire": "To drink",
    "Donnez la masse, par ex. « besoin en eau 70 kg ».": "Give the body mass, e.g. \"daily water 70 kg\".",
    "Repère usuel de 30 à 35 mL par kg et par jour pour un adulte ; plus par temps chaud, en cas d'effort ou de fièvre. "
    "Avis médical en cas de maladie cardiaque ou rénale.":
        "Usual rule of 30 to 35 mL per kg per day for an adult; more in hot weather, during exercise or with fever. Ask a doctor "
        "with heart or kidney disease.",
    "besoins quotidiens en eau": "daily water needs",
    "les aliments apportent environ 20 %": "food provides about 20%",
    "Les aliments en apportent environ 20 % ; le reste vient des boissons. Plus par temps chaud et pendant un effort.":
        "Food provides about 20%; the rest comes from drinks. More in hot weather and during exercise.",
    "eau totale, aliments compris": "total water, food included",
    "eau totale, aliments compris (EFSA)": "total water, food included (EFSA)",
    "femme : environ 2,0 L par jour": "women: about 2.0 L a day",
    "homme : environ 2,5 L par jour": "men: about 2.5 L a day",
    # body fat
    "Donnez le sexe, la taille, le tour de taille et le tour de cou (et le tour de hanches pour une femme), par ex. « masse grasse "
    "homme taille 180 cm tour de taille 90 cm tour de cou 40 cm ».":
        "Give the sex, the height, the waist and the neck (and the hips for a woman), e.g. \"body fat man height 180 cm waist 90 cm "
        "neck 40 cm\".",
    "Mesures incohérentes (résultat hors de 2 à 70 %).": "Inconsistent measurements (result outside 2 to 70%).",
    "formule de la US Navy (Hodgdon et Beckett), mesures en cm": "US Navy formula (Hodgdon and Beckett), measurements in cm",
    "Le tour de taille doit dépasser le tour de cou.": "The waist must be larger than the neck.",
    "taille (tour)": "waist",
    "cou": "neck",
    "hanches": "hips",
    "Estimation (erreur typique de 3 à 4 points) ; mesurer le tour de taille au nombril, le cou sous la pomme d'Adam.":
        "Estimate (typical error 3 to 4 points); measure the waist at the navel, the neck below the Adam's apple.",
    # sleep
    "Heures de coucher": "Bedtimes",
    "Heures de réveil": "Wake-up times",
    "Cycles de 90 minutes en moyenne, plus environ 15 minutes pour s'endormir : se réveiller à la fin d'un cycle évite la "
    "somnolence. La durée des cycles varie (70 à 120 min) ; un adulte a besoin de 7 à 9 heures.":
        "Cycles of 90 minutes on average, plus about 15 minutes to fall asleep: waking at the end of a cycle avoids grogginess. "
        "Cycle length varies (70 to 120 min); an adult needs 7 to 9 hours.",
    "réveil à": "wake up at",
    "coucher à": "bedtime at",
    "%(n)s cycles, %(h)s de sommeil": "%(n)s cycles, %(h)s of sleep",
    # cooking
    "Pour 1 tasse": "For 1 cup",
    "farine": "flour",
    "poudre d'amandes": "almond flour",
    "fécule de maïs": "cornstarch",
    "sucre glace": "icing sugar",
    "sucre roux": "brown sugar",
    "sucre": "sugar",
    "beurre": "butter",
    "huile": "oil",
    "riz cru": "uncooked rice",
    "flocons d'avoine": "rolled oats",
    "cacao en poudre": "cocoa powder",
    "pépites de chocolat": "chocolate chips",
    "miel": "honey",
    "sirop d'érable": "maple syrup",
    "lait": "milk",
    "crème liquide": "cream",
    "yaourt": "yogurt",
    "eau": "water",
    "sel fin": "table salt",
    "fromage râpé": "grated cheese",
    "Ingrédient inconnu ; connus : farine, sucre, sucre glace, sucre roux, beurre, huile, riz, flocons d'avoine, cacao, miel, lait, "
    "crème, eau, sel…":
        "Unknown ingredient; known: flour, sugar, icing sugar, brown sugar, butter, oil, rice, oats, cocoa, honey, milk, cream, "
        "water, salt…",
    "Masses volumiques moyennes des tableaux de pâtisserie : la farine tassée ou tamisée varie de ±15 %. Pour être précis, pesez.":
        "Average densities from baking tables: packed or sifted flour varies by ±15%. For accuracy, weigh.",
    "tasse de 250 mL": "250 mL metric cup",
    "tasse américaine de 236,6 mL": "US cup of 236.6 mL",
    "cuillère à soupe de 15 mL": "15 mL tablespoon",
    "cuillère à soupe américaine de 14,8 mL": "US tablespoon of 14.8 mL",
    "cuillère à café de 5 mL": "5 mL teaspoon",
    "cuillère à café américaine de 4,9 mL": "US teaspoon of 4.9 mL",
    "tasse américaine (236,6 mL)": "US cup (236.6 mL)",
    "Gas mark": "Gas mark",
    "Thermostat": "French thermostat",
    "Réglage": "Setting",
    "Autre graduation": "Other scale",
    "Thermostat de 1 à 10.": "Thermostat from 1 to 10.",
    "Graduation des fours français : chaque cran vaut 30 °C (th 6 = 180 °C). Les fours varient ; un thermomètre de four lève le doute.":
        "French oven scale: each step is 30 °C (th 6 = 180 °C). Ovens vary; an oven thermometer settles it.",
    "Gas mark de 1/4 à 10.": "Gas mark from 1/4 to 10.",
    "Graduation des fours à gaz britanniques : 275 °F au repère 1, puis 25 °F par repère ; °C arrondis comme dans les recettes.":
        "British gas oven scale: 275 °F at mark 1, then 25 °F per mark; °C rounded as in recipes.",
    "thermostat": "thermostat",
    "four français, °C / 30": "French oven, °C / 30",
    "thermostat %(n)s": "thermostat %(n)s",
    "thermostat × 30 °C": "thermostat × 30 °C",
    "°C / 30, au demi-cran près": "°C / 30, to the nearest half step",
    "recette pour %(a)s → pour %(b)s": "recipe for %(a)s → for %(b)s",
    "Quantités pour %(b)s": "Quantities for %(b)s",
    "Facteur": "Factor",
    "Nombre de personnes invalide.": "Invalid number of servings.",
    "Les temps de cuisson ne suivent pas les quantités : ils dépendent surtout de l'épaisseur (moule plus grand, même hauteur : temps "
    "voisin). Le sel et les épices s'ajustent au goût.":
        "Cooking times do not scale with quantities: they depend mostly on thickness (larger tin, same depth: similar time). "
        "Adjust salt and spices to taste.",
    "au lieu de": "instead of",
    "cuisson des œufs": "egg cooking times",
    "à la coque": "soft-boiled (runny)",
    "blanc pris, jaune coulant": "white set, yolk runny",
    "mollet": "medium-boiled",
    "blanc ferme, jaune crémeux": "white firm, yolk jammy",
    "dur": "hard-boiled",
    "jaune cuit ; 9 min pour un jaune encore tendre": "yolk set; 9 min for a still tender yolk",
    "poché": "poached",
    "cassé dans une eau frémissante vinaigrée": "cracked into simmering water with a dash of vinegar",
    "Temps de cuisson": "Cooking time",
    "Tous les temps": "All times",
    "Œuf moyen (55 à 60 g) sorti du réfrigérateur, plongé dans l'eau déjà bouillante ; à température ambiante, retirer une minute ; "
    "gros œuf, ajouter une minute. Refroidir aussitôt dans l'eau froide.":
        "Medium egg (55 to 60 g) straight from the fridge, lowered into water already boiling; at room temperature take off a "
        "minute; for a large egg add a minute. Cool at once in cold water.",
    "%(n)s min": "%(n)s min",
    "œuf": "egg",
    # sizes
    "Correspondances": "Equivalents",
    "Pointure hors des tailles adultes usuelles.": "Shoe size outside the usual adult sizes.",
    "Point de Paris (EU = 1,5 × longueur de la forme en cm), pointure anglaise en tiers de pouce (UK = 3 × longueur en pouces − 25), "
    "US homme = UK + 1, US femme = UK + 2,5 ; forme ≈ pied + 1,5 cm. Les marques s'écartent souvent d'une demi-pointure : essayez.":
        "Paris point (EU = 1.5 × last length in cm), English sizes in thirds of an inch (UK = 3 × length in inches − 25), US men = "
        "UK + 1, US women = UK + 2.5; last ≈ foot + 1.5 cm. Brands often differ by half a size: try them on.",
    "longueur du pied": "foot length",
    "homme (vestes et costumes)": "men (jackets and suits)",
    "Tableau de correspondance usuel ; les coupes varient beaucoup selon les marques et les pays : fiez-vous aux mesures (tour de "
    "poitrine, de taille, de hanches) du guide de la marque.":
        "Usual conversion table; cuts vary a lot between brands and countries: go by the measurements (chest, waist, hips) in the "
        "brand's size guide.",
    "Taille homme (veste) inconnue : FR/IT de 44 à 58, US/UK de 34 à 48 (tour de poitrine en pouces).":
        "Unknown men's jacket size: FR/IT 44 to 58, US/UK 34 to 48 (chest in inches).",
    "Taille femme inconnue : FR de 34 à 50, US de 2 à 18, UK de 6 à 22, IT de 38 à 54.":
        "Unknown women's size: FR 34 to 50, US 2 to 18, UK 6 to 22, IT 38 to 54.",
    "Tailles femme par défaut ; pour une veste d'homme : « taille 50 homme en US ».":
        "Women's sizes by default; for a men's jacket: \"men's size 50 FR to US\".",
    "tour de poitrine en pouces": "chest in inches",
    "lettre, à peu près": "letter size, roughly",
    "diamètre %(d)s mm": "diameter %(d)s mm",
    "circonférence %(c)s mm": "circumference %(c)s mm",
    "Taille de bague hors des tailles usuelles.": "Ring size outside the usual sizes.",
    "Taille française = circonférence intérieure en millimètres ; taille américaine : diamètre = 11,63 mm + 0,8128 mm par taille. "
    "Mesurez le doigt en fin de journée, à température ambiante.":
        "French size = inside circumference in millimetres; US size: diameter = 11.63 mm + 0.8128 mm per size. Measure the finger "
        "at the end of the day, at room temperature.",
    "taille française = tour intérieur en mm": "French size = inside circumference in mm",
    "au quart de taille près": "to the nearest quarter size",
    "diamètre intérieur": "inside diameter",
    "tour intérieur": "inside circumference",
}
