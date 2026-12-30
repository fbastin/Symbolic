# Symbolic

*English version: [README.en.md](README.en.md)*

[![Tests](https://github.com/fbastin/Symbolic/actions/workflows/tests.yml/badge.svg)](https://github.com/fbastin/Symbolic/actions/workflows/tests.yml)

Un petit moteur de calcul « à la WolframAlpha », local : on tape une requête en
français ou en anglais, il l'interprète et renvoie une série de panneaux de
résultats (interprétation, résultat exact, approximation décimale, formes
alternatives, tracé, racines, dérivée, primitive…).

Le calcul repose sur [SymPy](https://www.sympy.org) ; l'interface est une page
web sans framework (rendu des formules avec KaTeX, tracés en SVG/canvas).

![Symbolic : intégrale de x² eˣ étape par étape, par intégrations par parties successives](docs/capture-fr.png)

L'interface existe en français et en anglais : bouton **FR / EN** en haut à
droite, ou `?lang=fr` / `?lang=en` dans l'adresse. Le choix est retenu par le
navigateur ; à défaut, la langue suit le site hôte, puis celle du navigateur.
Les résultats (titres, messages, solutions étape par étape) suivent la langue
de l'interface ; la requête, elle, peut toujours être écrite dans l'une ou
l'autre langue.

## Lancer

```bash
pip install -r requirements.txt      # sympy, numpy, scipy, mpmath
python3 -m symbolic --open           # http://127.0.0.1:8000/
```

Options : `--port 8080`, `--host 0.0.0.0` (déconseillé, voir *Sécurité*),
`--workers 2` (calculs simultanés, défaut : nombre de cœurs ; au-delà, une
requête attend 10 s puis reçoit « serveur occupé »), `--sandbox auto|required|off`
(confinement des calculs, voir *Sécurité*).

En ligne : <https://www.slashbin.net/symbolic/> (voir *Publication sur slashbin.net*).

### Tests

* `python3 tools/run_tests.py` : les tests de bout en bout, une classe par processus sur tous les cœurs
  (`python3 -m unittest -v` lance les mêmes, un à un).
* `python3 tools/golden.py check --readme` : les réponses de référence, plus de 4 000 requêtes
  (`tests/golden.json`), et tous les exemples des README et de `docs/`. Toute réponse changée est signalée ;
  `python3 tools/golden.py update` enregistre un changement voulu.
* `python3 tools/golden.py check --shift-days 200` : les mêmes réponses, l'horloge du moteur avancée de 200 jours.
  Une réponse qui change alors dépend de la date du jour : elle doit être marquée `res.volatile = True`, sinon le
  serveur garderait en cache une valeur périmée.
* `python3 tools/verify.py` lance les deux premiers et retient l'empreinte des fichiers d'une version qui les a
  passés : la même version n'est pas vérifiée deux fois (`SYMBOLIC_FORCE_CHECKS=1` pour tout relancer).
  `deploy/deploy_slashbin.sh` ne publie rien s'il échoue.

GitHub lance ces trois vérifications à chaque envoi sur `main`, en parallèle et chacune des deux dernières en deux
moitiés (`--shard 0/2`, `--shard 1/2`), avec les versions des paquets d'Ubuntu 24.04
(`.github/ci-requirements.txt`, `.github/workflows/tests.yml`).

## Ce qu'il sait faire

Quelques exemples par thème ; la liste complète, plus de 1 200 requêtes, est dans [docs/exemples.md](docs/exemples.md).

| Domaine | Exemples |
|---|---|
| Analyse | `x^3 - 3x`, `f(x) = x^2 + 1, f(3)`, `dérivée de x^2 sin x`, `intégrale de 0 à pi de sin(x)^2 dx`, `limite de (1+1/n)^n quand n tend vers oo`, `somme de 1/n^2 pour n de 1 à oo` |
| Algèbre et équations | `résoudre x^3 - 6x^2 + 11x - 6 = 0`, `table de vérité de p et (q ou non r)`, `{1, 2, 3} ∪ {3, 4}`, `factoriser x^4 - 1`, `reste de la division de x^5 + 1 par x^2 + 1`, `[[2,1],[1,3]]` |
| Géométrie et tracés | `aire d'un cercle de rayon 3 cm`, `distance entre (1,2) et (4,6)`, `formules de duplication`, `tracer sin(x), cos(x) de -pi à pi`, `tracer x^2 - y^2 en 3D`, `tracer x^2 + y^2 < 4 et y > 0` |
| Nombres | `360`, `nombre de diviseurs de 360`, `partie réelle de (1+2i)/(3-i)`, `17^100 mod 13`, `symbole de Legendre (3/7)`, `écrire 3,75 en toutes lettres` |
| Probabilités et statistiques | `moyenne de 2, 4, 4, 5`, `régression linéaire de (1, 2), (2, 4), (3, 5)`, `P(X = 3) pour X ~ B(10, 0.5)`, `somme de deux dés égale à 7`, `C(10,3)`, `nombre de chemins dans une grille 5x5` |
| Méthodes numériques et informatique | `intégrale de 1/x de 1 à 2 numériquement`, `méthode de Newton pour x^3 - 2 = 0`, `point fixe de cos(x)`, `maximiser 3x + 2y sous x + y <= 4, x + 3y <= 6, x >= 0, y >= 0`, `méthode du simplexe max 3x + 5y avec x <= 4, 2y <= 12, 3x + 2y <= 18`, `élimination de Gauss pour x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2` |
| Sciences | `énergie cinétique de 2 kg à 3 m/s`, `vitesse de la lumière`, `masse molaire de CuSO4·5H2O`, `force gravitationnelle entre la Terre et la Lune`, `configuration électronique du fer`, `longueur d'onde d'un son de 440 Hz dans l'air` |
| Finance et gestion | `15 % de 80`, `intérêts composés 1000 € à 5 % pendant 10 ans`, `valeur actuelle nette des flux -1000, 300, 400, 500 à 5 %`, `prix d'une obligation de nominal 1000, coupon 5 %, 10 ans, taux 6 %`, `valeur actuelle de 1000 € par an pendant 5 ans à 8 %`, `augmentation de 20 % de 50` |
| Vie courante | `100 km/h en m/s`, `quel jour de la semaine était le 14 juillet 1789`, `nombre de jours ouvrés entre le 1er mars 2027 et le 30 avril 2027`, `10 % de 10 % de 1000`, `prix après une remise de 20 % sur 45 €`, `peinture pour 3 murs de 4 m x 2,5 m` |
| Exercices et devoirs | `Soit f(x) = x^3 - 3x + 1. Calculer f'(x).`, `vérifier l'identité tan(x) + cot(x) = sec(x)csc(x)`, `Résoudre dans R l'équation x^2 - 5x + 6 = 0.`, `montrer que f(x) = x^3 + x est croissante`, `pour quelles valeurs de m l'équation x^2 + mx + 1 = 0 a-t-elle deux solutions`, `résoudre cos(x) = -1 sur ]-π, π]` |
| Géographie | `capitale de l'Australie`, `capitale de l'Afrique du Sud`, `Ottawa est la capitale de quel pays`, `population du Nigeria en 2050`, `population mondiale`, `nombre d'habitants de Lyon` |

### Solutions étape par étape

Les résultats qui s'y prêtent portent un bouton **Étapes** : il déplie la
démarche, rédigée dans la langue de l'interface, que l'on peut suivre étape
par étape ou afficher d'un coup. Ajouter « étape par étape », « pas à pas »,
« étapes : », « step by step » ou « show steps » à la requête ouvre directement
ce panneau.

| Calcul | Démarche présentée |
|---|---|
| Dérivées | règles de la somme, du produit, du quotient, des puissances, dérivées usuelles, fonctions composées, puis simplification |
| Primitives et intégrales | linéarité, changement de variable, intégration par parties (y compris cyclique), éléments simples, primitives usuelles, théorème fondamental pour les bornes |
| Équations | isolement de l'inconnue (ln, exponentielle, racines, sin/cos/tan avec k ∈ ℤ), premier et second degré (discriminant), racine évidente + factorisation, équations bicarrées, équations rationnelles (valeurs interdites) |
| Systèmes linéaires | matrice augmentée et pivot de Gauss-Jordan, opérations sur les lignes détaillées |
| Limites | substitution directe, factorisation d'une forme 0/0, règle de L'Hôpital, termes de plus haut degré en l'infini |
| Développements limités | dérivées successives, formule de Taylor |
| Matrices | déterminant (2×2, développement selon une ligne, triangularisation), inverse (formule 2×2, Gauss-Jordan) |
| Arithmétique | décomposition en facteurs premiers par divisions successives, algorithme d'Euclide (pgcd, ppcm) |
| Développer, factoriser | formule du binôme, distributivité ; facteur commun, identités remarquables, racines d'un trinôme, racine évidente puis division |
| Gradient | dérivées partielles une à une, les autres variables étant traitées comme des constantes |
| Systèmes différentiels | systèmes linéaires 2×2 : forme matricielle, valeurs et vecteurs propres (réels ou complexes), solution générale |
| Équations différentielles | premier ordre linéaire (solution homogène, puis solution constante ou variation de la constante), variables séparables (solutions constantes, séparation, intégration, forme explicite et choix de la branche), coefficients constants d'ordre n (équation caractéristique et discriminant, coefficients indéterminés avec résonance, superposition), conditions initiales ; non linéaires du premier ordre : Bernoulli, équations exactes (au besoin après un facteur intégrant μ(x) ou μ(y)), homogènes y' = F(y/x), y' = F(ax + by + c), Riccati (solution particulière cherchée parmi des formes simples), Clairaut (solution singulière) ; second ordre sans y (z = y') ou sans x (z = y' fonction de y) ; chaque solution générale est vérifiée par substitution, et sert de réponse quand SymPy échoue ou ne donne qu'une forme complexe |
| Inéquations | premier degré (le sens change quand on divise par un négatif), valeur absolue (encadrement ou réunion de deux inéquations), tableau de signes des produits et quotients (valeurs critiques, valeurs interdites) ; le résultat est comparé à celui de SymPy |
| Sommes | somme d'un terme constant, sommes géométriques finies et séries (convergence si \|q\| < 1), sommes usuelles Σk, Σk², Σk³ par linéarité, sommes télescopiques (éléments simples) |
| Polynômes et fractions | division euclidienne posée terme à terme, éléments simples (division préalable, factorisation du dénominateur, méthode de la couverture ou identification des coefficients), forme canonique, simplification d'une fraction rationnelle (valeurs interdites), somme de fractions (dénominateur commun) |
| Séries de Fourier | formules des coefficients, parité (intégrale sur [0, L] doublée), sin(nπ) = 0 et cos(nπ) = (−1)^n, linéarisation des produits de sinus et cosinus, intégrations par parties répétées, primitive de e^(px) cos(kx) ; les valeurs de n où la formule générale ne s'applique pas (n = 1 pour \|sin x\|) sont données à part ; chaque coefficient est comparé à celui du moteur |
| Arithmétique modulaire et bases | inverse modulaire (Euclide puis remontée de Bézout), congruence linéaire ax ≡ b (pgcd, division, inverse), changement de base (divisions successives, puissances de la base) |
| Analyse (suite) | dérivée implicite, équation de la tangente, extremums (dérivée seconde ou changement de signe), aire entre deux courbes (points d'intersection, découpage), limites 1^∞, 0^0, ∞^0 (e^(v ln u) puis L'Hôpital), transformée de Laplace (table, linéarité, décalage en fréquence), équations a^f = b^g (logarithmes) |
| Suites récurrentes | suites arithmétiques, géométriques, arithmético-géométriques (point fixe), récurrences linéaires d'ordre 2 (équation caractéristique, racine double), conditions initiales |
| Raisonnement par récurrence | initialisation, hérédité (sommes, divisibilité, inégalités, suites récurrentes), conclusion |
| Identités trigonométriques | passage en sinus et cosinus, même dénominateur, sin² + cos² = 1, factorisation et simplification, développement, formules d'angle double ; à défaut, la différence des deux membres est ramenée à 0 |
| Limite d'une suite `u_{n+1} = g(u_n)` | g croissante entre u_0 et le point fixe : encadrement et monotonie par récurrence, théorème de la limite monotone, puis ℓ = g(ℓ) |
| Algèbre linéaire | valeurs et vecteurs propres (polynôme caractéristique, puis chaque sous-espace propre par le pivot de Gauss), rang, noyau (variables libres) |
| Équations de Bernoulli | changement d'inconnue z = y^(1−n), équation linéaire en z, retour à y |
| Distances sur la Terre | formule de haversine (rayon moyen 6 371,0088 km), écarts de latitude et de longitude, angle au centre |

Quand aucune démarche lisible n'est trouvée (par exemple `cos(x) = x`), le
bouton n'apparaît simplement pas.

Syntaxe : multiplication implicite (`2x`, `x sin x`), `^` pour les puissances,
`pi`, `e`, `i`, `oo` (infini), `ln`, `log_2(8)`, `|x|`, `n!`, `sin(30°)`, `a mod n`.

Une formule en LaTeX peut être collée telle quelle, avec ou sans `$` :
`\prod_{n=1}^{\infty} \frac{n-1}{n}`, `\int_0^1 x^2 \, dx`, matrices `pmatrix`,
systèmes `cases`. Une commande inconnue est refusée en la nommant.

Un mot que Symbolic ne connaît pas est refusé (« Requête non comprise ») plutôt
que lu comme un produit de lettres : `mod` n'est jamais m·o·d. Seules les
écritures usuelles restent des produits de variables : groupes `xy`, `xyz`,
`abc`, et coefficient suivi d'une variable, `mx`, `kt`, `ax`.

## Structure

```
symbolic/
  latex_input.py  formules LaTeX réécrites dans la syntaxe de Symbolic
  parsing.py    lecture sûre des expressions (notation « naturelle », liste blanche)
  engine.py     point d'entrée : ordre de priorité des modules de calcul, réécriture des énoncés
  handlers/     reconnaissance des requêtes et calcul des panneaux (« pods »), un module par thème :
                calculus.py, algebra.py, arithmetic.py, probability.py, geometry.py… ;
                common.py (outils partagés), generic.py (expression seule, équation, résolution)
  units.py      conversions d'unités et constantes physiques
  chemistry.py  masses atomiques, lecture des formules chimiques, équilibrage des réactions
  geo.py        données géographiques d'Earth : recherche des lieux, capitales, séries, sphère
  geography.py  questions de géographie (capitales, population, distances, PIB, indicateurs)
  data/earth/   copie des données d'Earth (deploy/sync_earth.py)
  plotting.py   échantillonnage numérique des tracés
  numbers.py    chiffres romains, nombres en toutes lettres (français, anglais)
  i18n.py       langue des résultats : T("texte français") → texte de la langue choisie
  locales/      traductions anglaises (en_*.py), indexées par le texte français
  sandbox.py    confinement du processus de calcul (Landlock + seccomp)
  steps/        solutions étape par étape (calculus.py, algebra.py, arith.py, transforms.py,
                ode.py, ode_nonlinear.py, inequality.py, sums.py, polynomials.py, analysis.py, linalg.py,
                fourier.py)
  server.py     serveur HTTP (stdlib) + exécution isolée des requêtes
  static/       interface web (index.html, i18n.js, app.js, plot.js, style.css)
tests/          tests de bout en bout du moteur, du confinement et des traductions
tools/          check_readme.py : passe au moteur chaque exemple des deux README et de docs/ ;
                golden.py : compare les réponses à celles de tests/golden.json ;
                run_tests.py : les tests unitaires sur tous les cœurs ;
                verify.py : run_tests.py puis golden.py check --readme, une fois par version des fichiers ;
                phone_audit.py : affiche chaque exemple à la largeur d'un téléphone et signale ce qui dépasse ;
                handler_overlap.py : passe chaque requête à tous les modules, signale ceux qui répondent aussi
                (masqués par un module placé avant), les erreurs qui cachent une réponse plus loin, et les
                réponses concurrentes qui ne donnent pas le même nombre (--disagree)
docs/           captures d'écran des README ; exemples.md et examples.md : la liste complète des exemples
deploy/         publication sur slashbin.net (service systemd, script), synchronisation avec Earth
```

### Données géographiques (projet Earth)

Les réponses de géographie viennent du projet [Earth](https://github.com/fbastin/Earth),
pour que les deux sites donnent les mêmes chiffres. `deploy/sync_earth.py` en
recopie les données dans `symbolic/data/earth/` (population et indicateurs tels
quels ; pays, villes d'au moins 15 000 habitants et capitales dans un fichier
allégé) et les côtes et frontières, simplifiées, dans `symbolic/static/world.json`
pour les cartes. `meta.json` garde la version d'Earth et l'empreinte de chaque
fichier source :

```bash
python3 deploy/sync_earth.py ~/Earth            # recopie (défaut : $EARTH_DIR, sinon ~/Earth)
python3 deploy/sync_earth.py --check ~/Earth    # la copie est-elle à jour ?
```

`deploy_slashbin.sh` lance la vérification et prévient (sans bloquer) quand
Earth a changé. Quelques corrections, dans `symbolic/geo.py`, complètent les
drapeaux de capitale de Natural Earth : capitales secondaires (Kyoto,
Johannesbourg, Lagos…) écartées, rôles des capitales multiples, chefs-lieux des
territoires, Astana au lieu de Noursoultan.

Sources et licences : Natural Earth (domaine public) et GeoNames (CC BY 4.0)
pour les lieux ; Nations unies, World Population Prospects 2024 (CC BY 3.0 IGO)
pour la population ; Banque mondiale (CC BY 4.0), FMI et OCDE pour le PIB, avec
les fourchettes du projet pib-mondial ; Our World in Data (CC BY 4.0) pour les
indicateurs, dont le Global Carbon Project pour le CO₂.

### Traductions

Le français est la langue source : chaque texte affiché par le moteur passe par
`T("…")` (avec des champs nommés, `T("Valeur en %(x)s", x=…)`), et
`symbolic/locales/en_*.py` donne son équivalent anglais. L'API reçoit la langue
par `api/query?i=…&lang=en`. `tests/test_i18n.py` vérifie que chaque texte a sa
traduction (avec les mêmes champs), qu'aucune traduction n'est orpheline,
qu'une série de réponses anglaises, étapes comprises, ne contient pas de
français, et que les réponses françaises ne contiennent pas d'anglais et
respectent la typographie (espace avant « : » et « ; »). Les textes de l'interface sont dans `static/i18n.js`.

## Sécurité

`sympy.parse_expr` finit par un `eval`. Symbolic :

* refuse les caractères et mots dangereux (`__`, un point collé à une lettre de
  n'importe quel alphabet, guillemets, `eval`, `lambda`…), après normalisation
  Unicode NFKC (la forme sous laquelle Python lit les identifiants), et évalue
  dans un espace de noms limité à une liste blanche de fonctions SymPy, sans
  `__builtins__` ;
* exécute chaque requête dans un processus séparé, avec une limite de temps
  (≈ 20 s, arrêt forcé à 30 s, 40 s de CPU) et de mémoire (2 Go) ;
* sous Linux, confine ce processus avant de lire la requête (`sandbox.py`,
  sans privilèges) : il ferme tous les descripteurs hérités ; Landlock ne lui
  laisse lire que `/usr`, les chemins d'import de Python et le code de
  Symbolic, sans aucune écriture ni connexion TCP ; un filtre seccomp lui
  interdit les sockets (donc D-Bus et les services locaux), `exec`, la
  création de processus (les threads restent permis), `ptrace`, toute action
  sur un autre processus du même utilisateur (signaux, y compris par
  `rt_sigqueueinfo`, limites de ressources, priorité, ordonnancement), la
  mémoire partagée System V (celle du bureau graphique, que Landlock ne couvre
  pas), io_uring et les trousseaux de clés. `tests/test_server.py` tente
  chacune de ces évasions dans un processus confiné, sans effet sur la cible
  si le filtre laissait passer (signal 0, valeurs inchangées), et exige un
  refus ;
* reçoit la réponse du processus de calcul en JSON, jamais en pickle : un
  processus compromis ne peut pas faire exécuter de code au serveur ;
* n'écoute par défaut que sur `127.0.0.1`.

`--sandbox auto` (défaut) confine si le noyau le permet ; `--sandbox required`
refuse de calculer sans confinement (au démarrage, un calcul d'essai le
vérifie). Pour un service public, utilisez `required`, et placez devant un
relais qui limite le débit par adresse, comme sur slashbin.net.

## Publication sur slashbin.net

* Le moteur tourne en service systemd utilisateur, `symbolic.service`
  (`deploy/symbolic.service`, installé dans `~/HomeLab/services/` et relié dans
  `~/.config/systemd/user/`) : `127.0.0.1:8031`, deux calculs à la fois,
  `--sandbox required`, plafonds de cgroup (2 cœurs, 3 Go, 64 tâches) et
  filtres seccomp de systemd.
* Dans le site, `/var/www/slashbin.net/symbolic/` : `index.php` sert
  `index.html` en remplissant l'emplacement `data-host-slot` (lien de retour
  vers Projets, dans les deux langues) et en indiquant la langue du site
  (`data-host-lang`) ; `api.php` relaie `api/query?i=…&lang=` vers le moteur,
  sans session,
  avec au plus 500 caractères par requête et 30 calculs par minute (400 par
  heure) et par adresse. Ces trois fichiers appartiennent au dépôt du site.
* `deploy/deploy_slashbin.sh` lance les tests, copie `symbolic/static/` dans le
  site (sans toucher à ces trois fichiers) et redémarre le service.

Dans un service systemd *utilisateur*, `ProtectHome=`, `ProtectSystem=` et
`PrivateTmp=` sont ignorés sans avertissement quand AppArmor restreint les
espaces de noms non privilégiés (Ubuntu 24.04) : c'est pourquoi le
confinement est fait par le processus lui-même. Les appels Landlock doivent
être ajoutés à `SystemCallFilter=` (ils ne sont pas dans `@system-service`).

## Limites

Pas de base de connaissances générale en dehors de la géographie (histoire,
météo, dirigeants, monnaies, données en temps réel…) : ces questions reçoivent un
message qui le dit. Les populations des villes ne sont pas datées
(agglomération pour les grandes villes, commune pour les autres). Les étapes ne couvrent pas
tout : par exemple ni les équations différentielles non linéaires qui n'entrent dans
aucune des formes ci-dessus, ni les sommes qui ne sont ni géométriques, ni polynomiales, ni
télescopiques ; le bouton **Étapes** n'apparaît alors pas. Le rendu des
formules charge KaTeX depuis un CDN : hors ligne, les formules s'affichent en
LaTeX brut.

## Licence

Le code et les textes de Symbolic sont sous licence MIT : voir [LICENSE](LICENSE).

Elle ne couvre pas les données recopiées d'Earth, `symbolic/data/earth/` et
`symbolic/static/world.json` : elles gardent les licences de leurs sources,
citées plus haut (section *Données géographiques*) ; celles sous CC BY
demandent d'en citer la source. KaTeX, chargé depuis un CDN, n'est pas
distribué avec Symbolic.
