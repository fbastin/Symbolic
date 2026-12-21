"""English for the geography answers (symbolic/geography.py), with the Earth project's own wording for the indicators."""

EN = {
    # ------------------------------------------------------------ general
    "Source": "Source",
    "Carte": "Map",
    "Lieu inconnu : « %(p)s ». Les données géographiques (projet Earth) couvrent %(n)s pays et territoires et les villes "
    "d'au moins 15 000 habitants.":
        "Unknown place: “%(p)s”. The geographic data (Earth project) covers %(n)s countries and territories and the "
        "cities of at least 15,000 inhabitants.",
    "Les données vont de %(a)s à %(b)s.": "The data runs from %(a)s to %(b)s.",
    "de %(a)s à %(b)s": "from %(a)s to %(b)s",
    "Ces chiffres sont nationaux : ce sont ceux du pays de %(c)s, %(p)s.":
        "These figures are national: those of the country of %(c)s, %(p)s.",
    "pays": "country",
    "région": "region",
    "monde": "world",
    "Ville": "City",
    "Latitude": "Latitude",
    "Longitude": "Longitude",
    "centre approximatif du pays": "approximate centre of the country",
    "Autres villes du même nom": "Other cities with that name",
    "%(t)s (%(y)s) : %(v)s": "%(t)s (%(y)s): %(v)s",
    "Indicateurs": "Indicators",
    # ------------------------------------------------------------ sources
    "Pays, villes et capitales : Natural Earth et GeoNames (CC BY 4.0) ; population des villes : agglomération pour "
    "les grandes villes, commune pour les autres, sans date.":
        "Countries, cities and capitals: Natural Earth and GeoNames (CC BY 4.0); city populations: urban area for "
        "large cities, municipality for the others, undated.",
    "Population : Nations unies, World Population Prospects %(y)s (variante médiane) ; fourchette à 80 %% tirée des "
    "erreurs passées de ses projections (projet pib-mondial).":
        "Population: United Nations, World Population Prospects %(y)s (medium variant); 80%% range drawn from the "
        "past errors of its projections (pib-mondial project).",
    "PIB : Banque mondiale, puis FMI (Perspectives de l'économie mondiale, %(e)s), puis OCDE (scénario de long terme) ; "
    "fourchette à 80 %% tirée des erreurs passées des prévisions du FMI (projet pib-mondial).":
        "GDP: World Bank, then IMF (World Economic Outlook, %(e)s), then OECD (long-term scenario); 80%% range drawn "
        "from the past errors of IMF forecasts (pib-mondial project).",
    "Indicateur : Our World in Data (CC BY 4.0), d'après %(s)s.": "Indicator: Our World in Data (CC BY 4.0), from %(s)s.",
    "Données synchronisées avec le projet Earth (github.com/fbastin/Earth, version %(c)s du %(d)s).":
        "Data synchronised with the Earth project (github.com/fbastin/Earth, version %(c)s of %(d)s).",
    # ------------------------------------------------------------ capitals
    "capitale": "capital",
    "Capitale": "Capital",
    "Capitales": "Capitals",
    "Capitale du pays": "Capital of the country",
    "Pas de capitale dans les données pour ce territoire.": "No capital in the data for this territory.",
    "%(c)s n'est pas une capitale nationale ; c'est une ville de ce pays : %(p)s.":
        "%(c)s is not a national capital; it is a city of this country: %(p)s.",
    "siège du pouvoir exécutif": "seat of the executive",
    "siège du Parlement": "seat of Parliament",
    "siège de la Cour suprême d'appel": "seat of the Supreme Court of Appeal",
    "capitale selon la Constitution": "capital under the Constitution",
    "siège du gouvernement": "seat of government",
    "capitale officielle": "official capital",
    "capitale économique": "economic capital",
    "capitale commerciale": "commercial capital",
    "nouvelle capitale désignée, en construction": "designated new capital, under construction",
    "capitale administrative": "administrative capital",
    "capitale royale et législative": "royal and legislative capital",
    "siège de l'Autorité palestinienne": "seat of the Palestinian Authority",
    "siège du gouvernement, sur l'île de Saipan": "seat of government, on the island of Saipan",
    "Statut contesté : la plupart des ambassades sont à Tel Aviv.": "Disputed status: most embassies are in Tel Aviv.",
    "Le Congrès national siège à Valparaíso.": "The National Congress sits in Valparaíso.",
    "Dar es Salam reste la capitale économique et le siège de nombreuses administrations.":
        "Dar es Salaam remains the economic capital and the seat of many government offices.",
    "Jérusalem-Est est la capitale proclamée.": "East Jerusalem is the proclaimed capital.",
    "Territoire au statut contesté : pas de capitale reconnue.": "Territory of disputed status: no recognised capital.",
    "Région administrative spéciale de la Chine.": "Special administrative region of China.",
    # ------------------------------------------------------------ population
    "population mondiale": "world population",
    "Population": "Population",
    "Population (%(y)s)": "Population (%(y)s)",
    "Population de %(a)s à %(b)s": "Population from %(a)s to %(b)s",
    "estimation des Nations unies": "United Nations estimate",
    "projection des Nations unies (variante médiane)": "United Nations projection (medium variant)",
    "Fourchette à 80 %% : %(r)s.": "80%% range: %(r)s.",
    "Dernière estimation (%(y)s)": "Latest estimate (%(y)s)",
    "Variation sur un an": "Change over one year",
    "%(p)s %% (%(n)s) par rapport à %(y)s.": "%(p)s%% (%(n)s) compared with %(y)s.",
    "Rang mondial": "World rank",
    "%(k)s sur %(n)s pays et territoires.": "%(k)s of %(n)s countries and territories.",
    "%(p)s %% de la population mondiale.": "%(p)s%% of the world population.",
    "Évolution, en %(u)s d'habitants": "Over time, in %(u)s of people",
    "estimations, puis projection": "estimates, then projection",
    "fourchette à 80 % : bas": "80% range: low",
    "fourchette à 80 % : haut": "80% range: high",
    "Pas de population dans les données pour %(p)s.": "No population in the data for %(p)s.",
    "Les villes n'ont qu'un chiffre, sans date : l'année demandée n'est pas prise en compte.":
        "Cities have a single undated figure: the year asked for is not taken into account.",
    "Rang dans le pays": "Rank in the country",
    "%(k)s sur %(n)s villes d'au moins 15 000 habitants (%(p)s).":
        "%(k)s of %(n)s cities of at least 15,000 inhabitants (%(p)s).",
    "population (agglomération)": "population (urban area)",
    "population (agglomération ou commune)": "population (urban area or municipality)",
    # ------------------------------------------------------------ rankings
    "Un classement va de 1 à 30 lieux.": "A ranking lists 1 to 30 places.",
    "Pays les plus peuplés (%(y)s)": "Most populous countries (%(y)s)",
    "Pays et territoires les moins peuplés (%(y)s)": "Least populous countries and territories (%(y)s)",
    "PIB par habitant le plus élevé (%(y)s)": "Highest GDP per capita (%(y)s)",
    "PIB par habitant le plus faible (%(y)s)": "Lowest GDP per capita (%(y)s)",
    "En dollars internationaux constants de 2021, à parité de pouvoir d'achat.":
        "In constant 2021 international dollars, at purchasing power parity.",
    "Plus grandes villes du monde": "Largest cities in the world",
    "Plus grandes villes (%(p)s)": "Largest cities (%(p)s)",
    "Plus grandes villes": "Largest cities",
    "Agglomérations pour les grandes villes (Natural Earth), communes pour les autres (GeoNames) : les chiffres ne "
    "sont pas datés.":
        "Urban areas for large cities (Natural Earth), municipalities for the others (GeoNames): the figures are "
        "undated.",
    # ------------------------------------------------------------ distances
    "Distance à vol d'oiseau": "Distance as the crow flies",
    "le long d'un grand cercle (orthodromie), sur une Terre sphérique": "along a great circle, on a spherical Earth",
    "Cap initial": "Initial bearing",
    "direction à prendre au départ, comptée depuis le nord": "direction to set off in, measured from north",
    "Lieux": "Places",
    "%(p)s %% du tour de la Terre (%(c)s km).": "%(p)s%% of the way around the Earth (%(c)s km).",
    "Formule de haversine, sur une sphère de rayon moyen R = %(r)s km (celui qu'utilise Earth) :":
        "Haversine formula, on a sphere of mean radius R = %(r)s km (the one Earth uses):",
    "Latitudes φ et longitudes λ des deux lieux, en degrés :": "Latitudes φ and longitudes λ of the two places, in degrees:",
    "Écarts de latitude et de longitude :": "Differences in latitude and longitude:",
    "Quantité sous la racine :": "Quantity under the root:",
    "Angle au centre de la Terre :": "Angle at the centre of the Earth:",
    "Distance :": "Distance:",
    # ------------------------------------------------------------ GDP
    "PIB": "GDP",
    "PIB par habitant": "GDP per capita",
    "PIB (%(y)s)": "GDP (%(y)s)",
    "PIB par habitant (%(y)s)": "GDP per capita (%(y)s)",
    "PIB par habitant, en dollars": "GDP per capita, in dollars",
    "PIB par habitant × population : %(g)s × %(p)s.": "GDP per capita × population: %(g)s × %(p)s.",
    "PIB par habitant (%(y)s) : %(v)s (dollars de 2021, à parité de pouvoir d'achat).":
        "GDP per capita (%(y)s): %(v)s (2021 dollars, at purchasing power parity).",
    "dollars internationaux constants de 2021, à parité de pouvoir d'achat":
        "constant 2021 international dollars, at purchasing power parity",
    "valeur observée (Banque mondiale)": "observed value (World Bank)",
    "prévision du FMI": "IMF forecast",
    "projection de long terme (OCDE)": "long-term projection (OECD)",
    "Dernière valeur observée (%(y)s)": "Latest observed value (%(y)s)",
    "%(k)s PIB par habitant sur %(n)s pays et territoires.":
        "%(k)s highest GDP per capita of %(n)s countries and territories.",
    "observations, puis prévisions": "observations, then forecasts",
    "Les données d'Earth n'ont pas de PIB mondial, seulement celui de chaque pays.":
        "Earth's data has no world GDP, only that of each country.",
    "Pas de PIB dans les données pour %(p)s.": "No GDP in the data for %(p)s.",
    # ------------------------------------------------------------ indicators (Earth's wording)
    "Enfants par femme": "Children per woman",
    "enfants par femme": "children per woman",
    "Nombre moyen d'enfants qu'aurait une femme au cours de sa vie avec les taux de natalité de l'année. Autour de 2,1, "
    "une génération remplace la précédente.":
        "Average number of children a woman would have over her life at the birth rates of that year. Around 2.1, one "
        "generation replaces the previous one.",
    "Espérance de vie à la naissance": "Life expectancy at birth",
    "Nombre d'années que vivrait en moyenne un nouveau-né si les risques de décès de l'année restaient les mêmes toute "
    "sa vie.":
        "Number of years a newborn would live on average if the risks of dying of that year stayed the same throughout "
        "its life.",
    "Émissions de CO₂ par habitant": "CO₂ emissions per capita",
    "tonnes par an": "tonnes a year",
    "CO₂ émis par la combustion du charbon, du pétrole et du gaz et par l'industrie, divisé par le nombre d'habitants. "
    "Le déboisement n'est pas compté, ni le CO₂ des produits importés.":
        "CO₂ emitted by burning coal, oil and gas and by industry, divided by the number of inhabitants. Deforestation "
        "is not counted, nor the CO₂ of imported goods.",
    "Part de la population qui vit en ville": "Share of the population living in urban areas",
    "Chaque pays définit lui-même ce qu'il appelle une ville : les comparaisons entre pays sont approximatives.":
        "Each country defines for itself what it calls a town: comparisons between countries are approximate.",
    "Évolution, %(a)s-%(b)s": "Over time, %(a)s-%(b)s",
    "%(k)s sur %(n)s pays et territoires, de la valeur la plus élevée à la plus faible.":
        "%(k)s of %(n)s countries and territories, from the highest value to the lowest.",
    "Moyenne mondiale en %(y)s : %(v)s.": "World average in %(y)s: %(v)s.",
    "Pas de données pour cet indicateur et ce lieu.": "No data for this indicator and this place.",
    "Pas de valeur pour %(y)s dans les données.": "No value for %(y)s in the data.",
}

# ------------------------------------------------------------ land areas and density (Earth's « superficies »)
EN.update({
    "habitants par km²": "people per km²",
    "habitants par km": "people per km",
    "superficie": "area",
    "densité de population": "population density",
    "Terre": "Earth",
    "Superficie des terres": "Land area",
    "Superficie des terres : %(v)s.": "Land area: %(v)s.",
    "Densité (%(y)s)": "Density (%(y)s)",
    "Densité (%(y)s) : %(v)s.": "Density (%(y)s): %(v)s.",
    "Surface de la Terre": "Surface of the Earth",
    "Terres émergées, sans l'Antarctique": "Land, without Antarctica",
    "Part des terres émergées": "Share of the land",
    "terres, sans les lacs ni les fleuves (FAO, %(y)s)": "land, without lakes and rivers (FAO, %(y)s)",
    "océans compris, pour un rayon moyen R = %(r)s km": "oceans included, for a mean radius R = %(r)s km",
    "somme de %(n)s pays et territoires (FAO, %(y)s)": "sum of %(n)s countries and territories (FAO, %(y)s)",
    "%(p)s %% des terres émergées, sans l'Antarctique.": "%(p)s%% of the land, without Antarctica.",
    "%(k)s sur %(n)s pays et territoires, du plus vaste au plus petit.":
        "%(k)s of %(n)s countries and territories, from largest to smallest.",
    "%(k)s sur %(n)s pays et territoires, du plus dense au moins dense.":
        "%(k)s of %(n)s countries and territories, from most to least dense.",
    "%(m)s milles carrés.": "%(m)s square miles.",
    "Fourchette à 80 %% : de %(a)s à %(b)s.": "80%% range: from %(a)s to %(b)s.",
    "Habitants par km² de %(a)s à %(b)s": "People per km² from %(a)s to %(b)s",
    "Habitants divisés par la superficie des terres, sans les lacs ni les fleuves. Une moyenne cache de grands écarts "
    "entre villes et campagnes.":
        "Inhabitants divided by the land area, without lakes and rivers. An average hides large contrasts between cities "
        "and countryside.",
    "Pas de superficie dans les données pour %(p)s.": "No land area in the data for %(p)s.",
    "Sans superficie dans les données : %(l)s.": "No land area in the data: %(l)s.",
    "Sans superficie dans les données : %(l)s et %(n)s autres.": "No land area in the data: %(l)s and %(n)s others.",
    "Les superficies ne sont connues que pour les pays et territoires (FAO), pas pour les villes comme %(c)s.":
        "Land areas are known only for countries and territories (FAO), not for cities such as %(c)s.",
    "Pays les plus vastes (%(y)s)": "Largest countries (%(y)s)",
    "Pays et territoires les plus petits (%(y)s)": "Smallest countries and territories (%(y)s)",
    "Pays et territoires les plus densément peuplés (%(y)s)": "Most densely populated countries and territories (%(y)s)",
    "Pays et territoires les moins densément peuplés (%(y)s)": "Least densely populated countries and territories (%(y)s)",
    "Superficie des terres, sans les lacs ni les fleuves (FAO).": "Land area, without lakes and rivers (FAO).",
    "Habitants par km² de terres, sans les lacs ni les fleuves.": "People per km² of land, without lakes and rivers.",
    "Superficie des terres, sans les lacs ni les fleuves : FAO, via la Banque mondiale et Our World in Data (CC BY 4.0), "
    "valeurs de %(y)s.":
        "Land area, without lakes and rivers: FAO, via the World Bank and Our World in Data (CC BY 4.0), %(y)s values.",
})
