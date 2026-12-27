"""English for round 24 (part B): percentages, amounts per period, calorie needs, ideal weight, protein, steps."""

EN = {
    "%(a)s, × %(f)s": "%(a)s, × %(f)s",
    "1 an = 12 mois = 52 semaines (52,14 exactement, soit 365/7) = 365 jours.":
        "1 year = 12 months = 52 weeks (52.14 exactly, i.e. 365/7) = 365 days.",
    "1 g de protéines apporte 4 kcal. Avis médical en cas de maladie rénale.":
        "1 g of protein provides 4 kcal. Ask a doctor in case of kidney disease.",
    "10 000 pas ≈ %(d)s km avec ce pas": "10,000 steps ≈ %(d)s km with this step length",
    "500 kcal de moins par jour font environ 0,5 kg par semaine (1 kg de graisse ≈ 7 700 kcal). Sans suivi médical, "
    "ne pas descendre sous environ 1 500 kcal par jour (homme) ou 1 200 (femme), ni sous le métabolisme de base.":
        "500 kcal less per day is about 0.5 kg per week (1 kg of fat ≈ 7,700 kcal). Without medical supervision, "
        "do not go below about 1,500 kcal per day (men) or 1,200 (women), nor below the basal metabolic rate.",
    "Activité non précisée : sédentaire (× 1,2). Facteurs : 1,375 activité légère, 1,55 modérée, 1,725 très actif, 1,9 extrêmement actif.":
        "Activity not given: sedentary (× 1.2). Factors: 1.375 light activity, 1.55 moderate, 1.725 very active, 1.9 extremely active.",
    "Apport de référence 0,8 g/kg par jour pour un adulte (OMS, EFSA) ; 1,2 à 2,0 g/kg pour les sportifs "
    "(ACSM, ISSN), en répartissant sur les repas (20 à 40 g par repas).":
        "Reference intake 0.8 g/kg per day for an adult (WHO, EFSA); 1.2 to 2.0 g/kg for athletes "
        "(ACSM, ISSN), spread over meals (20 to 40 g per meal).",
    "Avec 365/7 semaines par an : %(v)s.": "With 365/7 weeks per year: %(v)s.",
    "Besoins caloriques quotidiens": "Daily calorie needs",
    "besoins caloriques": "calorie needs",
    "besoins en protéines": "protein needs",
    "Brut ou net selon le montant saisi ; un 13e mois ou des primes s'ajoutent.":
        "Gross or net as entered; a 13th month or bonuses come on top.",
    "Devine, Robinson et Miller : une base (en kg) plus un nombre de kg par pouce (2,54 cm) au-delà de 5 pieds "
    "(152,4 cm) ; homme 50 + 2,3, 52 + 1,9, 56,2 + 1,41 ; femme 45,5 + 2,3, 49 + 1,7, 53,1 + 1,36.":
        "Devine, Robinson and Miller: a base (in kg) plus a number of kg per inch (2.54 cm) over 5 feet "
        "(152.4 cm); men 50 + 2.3, 52 + 1.9, 56.2 + 1.41; women 45.5 + 2.3, 49 + 1.7, 53.1 + 1.36.",
    "déficit d'environ 500 kcal par jour": "deficit of about 500 kcal per day",
    "Donnez la taille, par ex. « poids idéal homme 175 cm ».": "Give the height, e.g. “ideal weight man 175 cm”.",
    "Donnez le sexe, la masse, la taille et l'âge, par ex. « apport calorique femme 60 kg 165 cm 35 ans ».":
        "Give the sex, weight, height and age, e.g. “daily calories woman 60 kg 165 cm 35 years”.",
    "Écriture décimale": "Decimal form",
    "endurance, activité régulière": "endurance, regular activity",
    "Enfant ou adolescent (2 à 18 ans) : l'IMC se lit sur les courbes de corpulence par âge et par sexe "
    "(percentiles de l'OMS ou du carnet de santé) ; les seuils adultes 18,5, 25 et 30 ne s'appliquent pas.":
        "Child or teenager (2 to 18 years): BMI is read on BMI-for-age charts by sex "
        "(WHO or CDC percentiles); the adult cut-offs 18.5, 25 and 30 do not apply.",
    "Fourchette d'IMC normal (18,5 à 25)": "Normal BMI range (18.5 to 25)",
    "Longueur de pas en marchant : environ 0,415 × la taille pour un homme, 0,413 × la taille pour une femme "
    "(0,75 m par défaut) ; en courant, le pas est plus long. Précisez « foulée 70 cm » ou la taille.":
        "Walking step length: about 0.415 × height for a man, 0.413 × height for a woman "
        "(0.75 m by default); running steps are longer. Give “stride 70 cm” or the height.",
    "longueur de pas donnée": "given step length",
    "longueur de pas moyenne d'un adulte qui marche : 0,75 m": "average walking step length of an adult: 0.75 m",
    "Longueur de pas non plausible (0,2 à 2,5 m).": "Implausible step length (0.2 to 2.5 m).",
    "Lorentz : taille − 100 − (taille − 150) / 4 pour un homme, / 2,5 pour une femme (taille en cm).":
        "Lorentz: height − 100 − (height − 150) / 4 for a man, / 2.5 for a woman (height in cm).",
    "Montant %(p)s": "Amount %(p)s",
    "musculation, sports de force": "strength training",
    "nombre de pas": "number of steps",
    "Nombre de pas": "Number of steps",
    "Objectif : perte de poids": "Goal: weight loss",
    "Objectif : prise de poids": "Goal: weight gain",
    "par jour": "per day",
    "par semaine": "per week",
    "pas": "steps",
    "pas de %(s)s m": "step length %(s)s m",
    "pas ≈ %(k)s × taille (%(h)s cm)": "step ≈ %(k)s × height (%(h)s cm)",
    "plus de 65 ans": "over 65",
    "poids idéal": "ideal weight",
    "Poids idéal (formules)": "Ideal weight (formulas)",
    "Protéines par jour": "Protein per day",
    "Repères conçus pour des adultes (à l'origine pour doser des médicaments) ; ils ne tiennent compte ni de la "
    "morphologie ni de la masse musculaire.":
        "Benchmarks for adults (originally designed for drug dosing); they ignore body build and muscle mass.",
    "Sous le repère minimal (%(m)s kcal par jour, ou le métabolisme de base) : viser plutôt %(v)s kcal par jour.":
        "Below the minimum benchmark (%(m)s kcal per day, or the basal metabolic rate): aim for %(v)s kcal per day instead.",
    "sportif": "athlete",
    "surplus de 300 à 500 kcal par jour": "surplus of 300 to 500 kcal per day",
    "Taille non plausible : donnez-la en centimètres (120 à 230 cm).": "Implausible height: give it in centimeters (120 to 230 cm).",
    "Tous les rythmes": "All periods",
    "Valeur totale (100 %)": "Whole (100%)",
}
