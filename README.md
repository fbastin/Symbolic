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

Tests : `python3 -m unittest -v` ; exemples des README : `python3 tools/check_readme.py` ; réponses de
référence : `python3 tools/golden.py check`, qui signale toute réponse changée parmi plus de 2 000 requêtes
(`tests/golden.json` ; `python3 tools/golden.py update` enregistre un changement voulu). GitHub lance les
trois à chaque envoi sur `main`, avec les paquets d'Ubuntu 24.04 (`.github/workflows/tests.yml`), et
`deploy/deploy_slashbin.sh` ne publie rien si l'un d'eux échoue. Plus rapides sur une machine à plusieurs cœurs :
`python3 tools/run_tests.py` (les mêmes tests, une classe par processus) et `python3 tools/golden.py check --readme`
(les réponses de référence et les exemples des README en un seul passage) ; c'est ce que lance la publication.

## Ce qu'il sait faire

| Domaine | Exemples |
|---|---|
| Expression quelconque | `x^3 - 3x`, `x^2 sin x`, `sin(x) cos(y)` → racines, tracé, domaine, image, parité, dérivée, primitive, extremums, série, limites |
| Fonctions définies | `f(x) = x^2 + 1, f(3)`, `u(n) = 3n + 2, u(10)`, `f(x) = x^3 - 2x, f'(2)`, `f(x) = x^2, g(x) = x + 1, f(g(x))`, `composée de f(x) = x^2 et g(x) = x + 1` |
| Dérivées | `dérivée de x^2 sin x`, `d/dx ln x`, `second derivative of x^4`, `dérivée de x^3 en x = 2` |
| Intégrales | `intégrale de 0 à pi de sin(x)^2 dx`, `integrate e^(-x^2) from -oo to oo`, `primitive de 1/(1+x^2)` |
| Limites | `limite de (1+1/n)^n quand n tend vers oo`, `lim x->0 sin(x)/x`, `limit 1/x as x -> 0+` |
| Sommes, produits | `somme de 1/n^2 pour n de 1 à oo`, `sum k^2, k=1..n`, `produit de (1+1/k) pour k de 1 à n`, `somme des 100 premiers entiers` (impairs, carrés…), `sum of i from 1 to 100` |
| Séries | `développement limité de tan x à l'ordre 7`, `taylor series of e^x at 1 to order 4` |
| Suites | `suite arithmétique de premier terme 2 et de raison 3`, `suite géométrique de premier terme 5 et de raison 1/2` (terme général, sommes, comportement), `suite de Syracuse de 27`, `la suite n/(n+1) est-elle croissante`, `premiers termes de u_n = n^2 + 1`, `u_n = 3n - 1, somme des 20 premiers termes` |
| Équations | `résoudre x^3 - 6x^2 + 11x - 6 = 0`, `sin(x) = 1/2` (solution générale x = 2πn + π/6…), `cos(x) = x`, `x + 2y = 5, 3x - y = 1`, `x^2 - 3x < 4`, `résoudre sin x = 0 sur [0, 2pi]` (solutions exactes ou numériques dans un intervalle), `résoudre sin(x) > 1/2 sur [0, 2pi]`, `résoudre \|x - 2\| = 3`, `isoler y dans 2x + 3y = 6`, `résoudre z^3 = 1 dans C`, changement d'inconnue X = e^x ou X = 2^x (valeurs négatives écartées), équations logarithmiques (conditions d'existence, valeurs rejetées) |
| Plusieurs variables | `gradient de x^2 y au point (1, 2)`, `hessienne de x^3 + x y^2`, `jacobienne de (r cos t, r sin t)`, `divergence de (x y, y z, z x)`, `rotationnel de (y, -x, 0)`, `laplacien de x^2 y^3`, `points critiques de x^3 - 3x + y^2` (nature par la hessienne), `dérivée implicite de x^2 + y^2 = 25`, `intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2`, `limite de x y/(x^2+y^2) quand (x,y) -> (0,0)` (chemins, coordonnées polaires), `développement de sin(x) cos(y) en série à deux variables` |
| Séries de Fourier | `série de Fourier de x sur [-pi, pi]`, `fourier series of abs(x) with 7 terms` → coefficients, série, sommes partielles tracées |
| Calcul numérique | ajoutez « numériquement » : `intégrale de 1/x de 1 à 2 numériquement`, `y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numérique de 0 à 10` (intégration LSODA, explosion détectée) |
| Étude de fonction | `tangente à ln(x) en x = 1`, `points d'inflexion de x^3 - 3x`, `asymptotes de (x^2+1)/(x-1)`, `domaine de sqrt(4 - x^2)`, `image de x^2 + 1`, `longueur d'arc de x^2 de 0 à 1`, `réciproque de (x+1)/(x-2)`, `tableau de variations de (x^2-1)/(x-2)`, `équivalent de sin(x) - x en 0`, `dérivée n-ième de x e^x`, `étudier la fonction x e^(-x)` (étude complète), `convexité de x^3 - 3x`, `x^3 est-elle impaire`, `période de sin(3x)`, `sommet de la parabole y = x^2 - 4x + 3` |
| Analyse | `l'intégrale de 1/x^2 de 1 à oo converge-t-elle`, `somme de Riemann de x^2 sur [0, 1] avec 4 rectangles`, `dérivée logarithmique de x^2 e^x`, `f est-elle continue en 0 avec f(x) = sin(x)/x` (prolongement par continuité), `théorème des valeurs intermédiaires x^3 + x - 1 sur [0, 1]`, `limite à gauche de 1/x en 0`, `croissance comparée x^100 / e^x en +oo` |
| Extremums et aires | `maximum de x e^(-x)`, `minimum de x^2 sur [-1, 2]`, `maximiser x y sous la contrainte x + y = 10` (multiplicateurs de Lagrange), `aire entre x^2 et x de 0 à 1`, `aire sous la courbe de x^2 entre 0 et 2`, `volume de révolution de sqrt(x) de 0 à 4`, `valeur moyenne de sin(x) sur [0, pi]` |
| Séries numériques et entières | `la série 1/n^2 converge-t-elle` (divergence grossière, Riemann, d'Alembert, séries alternées), `rayon de convergence de sum x^n/n` (avec les bornes de l'intervalle) |
| Méthodes numériques | `méthode de Newton pour x^3 - 2 = 0` (tableau des itérations), `intégrale de x^2 de 0 à 1 par la méthode des trapèzes` (ou de Simpson, du point milieu ; erreur commise) |
| Courbes | `tracer sin(x), cos(x) de -pi à pi`, `x^2 + y^2 = 4` (tracé implicite), `courbe paramétrée (cos t, sin 2t)`, `courbe polaire r = 1 + cos(theta)`, `tracer r = θ pour θ de 0 à 4pi` |
| Surfaces 3D | `tracer x^2 - y^2 en 3D`, `plot3d sin(x) cos(y)` (surface ombrée, rotation à la souris ou au clavier) ; toute expression en x et y montre aussi sa surface ; `surface paramétrée (cos u sin v, sin u sin v, cos v)` |
| Champs | `champ de vecteurs (y, -x)` (flèches, divergence, rotationnel, potentiel), `champ de pentes y' = x - y` (avec des courbes solutions) |
| Logique | `table de vérité de p et (q ou non r)`, `(p => q) <=> (non q => non p)` (tautologie ?), `simplifier (a and b) or (a and not b)`, `forme normale conjonctive de (p et q) ou r` |
| Ensembles | `{1, 2, 3} ∪ {3, 4}`, `[0, 2] ∩ [1, 3]`, `]0, 1] ∪ [2, +inf[`, `ℝ \ {0}`, `{1, 2} ⊂ {1, 2, 3}`, `2 ∈ [0, 1]`, `ensemble des parties de {a, b, c}` |
| Algèbre | `factoriser x^4 - 1`, `développer (x+1)^5`, `éléments simples (x+1)/(x^3-x)`, `simplifier (x^3 - 8)/(x - 2)` (avec les valeurs exclues), `linéariser cos(x)^3`, `développer cos(a + b)`, `rationaliser 1/(1 + sqrt(2))`, `2 sin(x) + 3 cos(x) sous la forme R cos(x - phi)`, `division de x^3 - 2x + 1 par x - 1`, `forme canonique de 2x^2 - 4x + 1`, `discriminant de x^2 + x + 1` |
| Polynômes | `reste de la division de x^5 + 1 par x^2 + 1`, `multiplicité de la racine 1 dans (x-1)^3 (x+2)`, `polynôme de degré 2 passant par (0,1), (1,3), (2,7)` (interpolation de Lagrange), `somme et produit des racines de 2x^2 - 3x + 1`, `degré de x^5 + 3x^2 + 1`, `coefficient de x^3 dans (1 + x)^7`, `x^3 - 6x^2 + 11x - 6 en facteurs`, `racines complexes de x^2 + x + 1` |
| Transformées | `transformée de Laplace de t^2 e^t` (avec domaine de convergence), `laplace inverse de 1/(s^2+1)`, `transformée de Fourier de exp(-x^2)` (convention e^(−2iπkx), inverse aussi) |
| Matrices | `[[2,1],[1,3]]`, `valeurs propres {{4,1},{2,3}}`, `inverse de [[1,2],[3,4]]`, `det [[1,2],[3,4]]`, `rang de [[1,2],[2,4]]`, `décomposition LU de [[4,3],[6,3]]`, `QR de [[1,2],[3,4]]`, `SVD de [[3,0],[4,5]]`, `forme de Jordan de [[1,1],[0,1]]`, `résoudre [[1,2],[3,4]] X = [5,6]`, `matrice identité 3x3`, `exponentielle de [[0,1],[-1,0]]`, `puissance n de [[1,1],[0,1]]`, `[[1,2],[2,1]] est-elle symétrique` (orthogonale, inversible, nilpotente…), `orthonormaliser (1,1,0), (1,0,1)` (Gram-Schmidt), `matrice de rotation d'angle pi/3`, `image de [[1,2],[2,4]]`, `base du noyau de [[1,1,1],[1,2,3]]`, `les vecteurs (1,2,3), (4,5,6), (7,8,9) sont-ils libres` (relation de dépendance), `rang de la famille (1,0,1), (0,1,1), (1,1,2)`, `coordonnées de (3,5) dans la base (1,1), (1,-1)`, `comatrice de [[1,2],[3,4]]` |
| Vecteurs | `produit scalaire de (1,2,3) et (4,5,6)`, `(1,2,3) × (4,5,6)`, `norme de (3, 4)`, `angle entre (1,0,0) et (1,1,0)`, `projection de (1,2) sur (1,0)`, `produit mixte de (1,0,0), (0,1,0), (0,0,1)`, `aire du parallélogramme engendré par (1,2) et (3,1)` |
| Géométrie analytique | `distance entre (1,2) et (4,6)`, `distance de (0,0) à la droite 3x + 4y = 10`, `milieu de (1, 2) et (5, 8)`, `droite passant par (1,2) et (3,4)`, `aire du triangle (0,0), (4,0), (0,3)` (et de tout polygone), `cercle passant par (0,0), (1,0), (0,1)`, `intersection de y = x^2 et y = x + 2`, `pente de la droite 2x + 3y = 6`, `équation du cercle de centre (1,2) et de rayon 3`, `plan passant par (1,0,0), (0,1,0) et (0,0,1)`, `droite perpendiculaire à y = 2x + 1 passant par (1,1)`, `médiatrice de (0,0) et (2,2)`, `droite passant par (1,2) de pente 3`, `angle entre les droites y = x et y = 2x`, `centre et rayon du cercle x^2 + y^2 - 4x + 6y = 3`, `volume du tétraèdre (0,0,0), (1,0,0), (0,1,0), (0,0,1)` |
| Nombres complexes | `partie réelle de (1+2i)/(3-i)`, `module de 3 + 4i`, `forme exponentielle de 1 + i`, `racines cinquièmes de 1` (placées sur le cercle), `i^i`, `module et argument de 1 + i sqrt(3)` |
| Trigonométrie | `formules de duplication`, `formules d'addition`, `formules de linéarisation`, `cercle trigonométrique pi/6`, `convertir 2pi/3 en degrés`, `valeurs exactes de cos(pi/5)` |
| Statistiques | `moyenne de 2, 4, 4, 5`, `écart type de 2, 4, 4, 4, 5, 5, 7, 9` (population et échantillon), `médiane de 3, 1, 4, 1, 5`, `mode de 1, 2, 2, 3`, `statistiques de {1.5, 2.5, 10}`, `quartiles de 1, 2, 3, 4, 5, 6, 7, 8, 100` (trois conventions, valeurs atypiques), `covariance de (1,2,3) et (2,4,7)`, `intervalle de confiance à 95 % moyenne 10 écart type 2 n = 25` (Student ou loi normale, proportions), `étendue de 3, 8, 1, 9`, `fréquences de 1, 2, 2, 3, 3, 3`, `moyenne pondérée de 12 et 15 avec coefficients 2 et 3`, `z-score de 130 pour une moyenne de 100 et un écart type de 15` |
| Régression | `régression linéaire de (1, 2), (2, 4), (3, 5)`, `régression quadratique de (0, 1), (1, 2), (2, 5), (3, 10)`, `régression exponentielle de (0, 1), (1, 2.7), (2, 7.4)`, `x = [1, 2, 3], y = [2, 4, 6]` → modèle exact, r, R², résidus, tracé |
| Dés | `somme de deux dés égale à 7`, `probability that the sum of 3 dice is at least 15`, `3d6`, `au moins un six en 4 lancers`, `probabilité d'obtenir au moins 2 six en 5 lancers`, `probabilité de tirer un as dans un jeu de 52 cartes`, `nombre de combinaisons au loto 6 parmi 49` |
| Probabilités | `P(X = 3) pour X ~ B(10, 0.5)`, `loi normale P(X < 1.96)`, `X ~ N(100, 15), P(X > 130)` (second paramètre lu comme l'écart type, comme dans R ou SciPy, avec un avertissement qui donne l'autre lecture ; `X ~ N(100, σ² = 225)` ou `X ~ N(100, 15^2)` pour la variance), `loi de Poisson de paramètre 3, P(X >= 2)`, `X ~ Exp(2)`, `X ~ U(0, 10)`, `X ~ G(0.2)` → probabilité, espérance, variance, graphe de la loi ; `P(A\|B) avec P(A et B) = 0.2 et P(B) = 0.5`, `P(A ou B) avec P(A) = 0.5, P(B) = 0.4 et P(A et B) = 0.2`, `formule de Bayes`, `probabilité d'avoir 2 filles sur 3 enfants`, `on tire 2 boules dans une urne de 3 rouges et 5 bleues, probabilité de 2 rouges` (avec ou sans remise), `paradoxe des anniversaires 23 personnes`, `loi hypergéométrique N = 20, K = 5, n = 4, P(X = 2)`, `quantile à 95 % de la loi normale` |
| Dénombrement | `C(10,3)`, `3 parmi 10`, `10 choose 3`, `arrangements de 3 parmi 10`, `nombre de permutations de 5 éléments`, `anagrammes de « ananas »`, `nombre de façons de choisir 3 parmi 10`, `probabilité d'obtenir 3 piles sur 5 lancers` |
| Nombres | `360`, `97 est-il premier`, `22/7`, `pi avec 100 décimales`, `e^(i pi/3)`, `100e nombre premier`, `pgcd de 12 et 18`, `phi(36)`, `nombres premiers entre 10 et 50`, `racine cubique de -27`, `30 % de 250`, `division euclidienne de 17 par 5`, `convertir 255 en base 16`, `1010 en base 2 vers base 10`, `0.1666...` ou `1.2(34)` → fraction, `0.75 en fraction`, `1/7 en décimal`, `MMXXVI`, `ppcm de 4, 6 et 10`, `factorielle de 20`, `nombre de chiffres de 2^1000`, `somme des chiffres de 2^100`, `10 premiers nombres premiers`, `15e nombre de Fibonacci`, `28 est-il un nombre parfait`, `notation scientifique de 0.000345`, `1234 en lettres`, `triangle de Pascal jusqu'à la ligne 6`, `2/3 de 90`, `combien font 17 fois 23`, `log base 2 de 64` |
| Arithmétique | `nombre de diviseurs de 360`, `somme des diviseurs de 28` (parfait, abondant, déficient), `indicatrice d'Euler de 100`, `2024 est-il divisible par 8`, `chiffre des unités de 7^2024`, `nombres premiers jumeaux inférieurs à 100`, `coefficients de Bézout de 240 et 46`, `15 et 28 sont-ils premiers entre eux`, `fraction continue de sqrt(2)` (période, réduites), `reste de 2^100 par 7`, `conversion de 1011 de binaire en décimal` |
| Pourcentages et arrondis | `15 % de 80`, `augmentation de 20 % de 50`, `pourboire de 15 % sur 80 €`, `évolution de 40 à 50 en pourcentage`, `arrondir 3.14159 à 2 décimales` (ou à la centaine, à 3 chiffres significatifs), `pi à 100 décimales`, `TVA de 20 % sur 150 €`, `prix HT de 120 € TTC avec TVA 20 %`, `15 % de réduction puis 10 %`, `pourcentage de 45 sur 60`, `règle de trois 3 kg pour 12 €, 5 kg` |
| Finance | `intérêts composés 1000 € à 5 % pendant 10 ans` (mensuels, continus, simples ; temps de doublement), `mensualité d'un prêt de 200000 € à 3 % sur 20 ans` (tableau d'amortissement), `valeur actuelle de 1000 € dans 5 ans à 4 %` |
| Chimie | `masse molaire de CuSO4·5H2O` (composition, formule brute), `masse molaire de la caféine`, `équilibrer KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2`, `masse de 2 mol d'eau`, `18 g d'eau en moles` (masses atomiques IUPAC) |
| Arithmétique modulaire | `17^100 mod 13`, `2^(10^18) mod 7`, `inverse de 3 modulo 11`, `x^2 ≡ 2 mod 7`, `x ≡ 2 mod 3, x ≡ 3 mod 5`, `théorème des restes chinois x = 2 mod 3, x = 3 mod 5, x = 2 mod 7` |
| Équations en entiers | `3x + 5y = 1 en entiers`, `x^2 + y^2 = 25 in integers` |
| Suites récurrentes | `u(n+1) = 2u(n) + 1, u(0) = 0`, `u_{n+2} = u_{n+1} + u_n, u_0 = 0, u_1 = 1` → forme close et premiers termes |
| Unités | `100 km/h en m/s`, `72 °F en C`, `1 année-lumière en km`, `1 kWh en J`, `combien de secondes dans une année`, `5 pieds 10 pouces en cm`, `énergie d'un photon de 500 nm`, `convertir 45 degrés en radians` (valeur exacte), `1 To en Go`, `100 m² en pieds carrés`, `2.5 jours en heures`, `convertir 1h45 en minutes`, `3h20 + 2h55`, `vitesse de 15 km en 1h30`, `consommation de 6 L aux 100 km pour 450 km` |
| Physique | `énergie cinétique de 2 kg à 3 m/s`, `énergie potentielle de 5 kg à 10 m`, `poids de 70 kg sur la Lune`, `période d'un pendule de 1 m`, `chute libre de 20 m`, `loi d'Ohm U = 12 V et R = 4 ohms`, `E = mc^2 pour 1 g`, `force pour accélérer 10 kg à 2 m/s^2`, `temps pour parcourir 100 km à 80 km/h`, `vitesse moyenne 100 m en 9.58 s`, `zéro absolu` |
| Constantes | `vitesse de la lumière`, `constante de Planck`, `Avogadro's number`, `masse du proton`, `rayon de Bohr`, `masse de la Terre`, `distance de la Terre à la Lune`, `vitesse du son`, `masse volumique de l'eau`, `charge de l'électron`, `nombre d'or`, `constante d'Euler` (γ), `constante de Catalan` |
| Géométrie | `aire d'un cercle de rayon 3 cm`, `volume d'une sphère de rayon 2`, `volume d'un cylindre de rayon 2 et de hauteur 5`, `aire d'un rectangle de 3 par 4`, `aire d'un trapèze de bases 3 et 5 et de hauteur 2`, `périmètre d'un cercle` (formule seule), `aire d'un triangle de côtés 3, 4 et 5` (Héron, angles, nature, cercles inscrit et circonscrit), `somme des angles d'un pentagone`, `théorème de Pythagore a = 3, b = 4`, `volume d'une pyramide de base carrée de côté 3 et de hauteur 4`, `longueur d'un arc de rayon 2 et d'angle pi/3`, `aire d'un secteur de rayon 3 et d'angle 60°`, `aire d'une ellipse de demi-axes 3 et 2` |
| Dates | `quel jour de la semaine était le 14 juillet 1789`, `nombre de jours entre le 1er janvier 2026 et le 25 décembre 2026`, `date dans 100 jours`, `how many days until christmas` (réponses relatives à aujourd'hui, jamais mises en cache), `date de Pâques 2027`, `2028 est-elle bissextile`, `âge d'une personne née le 3 mars 1990`, `combien de jours en février 2028`, `numéro de semaine du 15 mars 2027`, `durée entre 8h15 et 17h40` |
| Équations différentielles | `y'' + y = 0, y(0) = 1, y'(0) = 0`, `y' = y`, `dy/dx = x y`, `dy/dt = -k y`, `équation logistique y' = y(1 - y)`, non linéaires `y' = (x + y)^2`, `2xy + (x^2 + 3y^2) y' = 0`, `y y'' = y'^2` ; systèmes `x' = y, y' = -x` (solution, nature de l'équilibre, portrait de phase) |
| Théorie des nombres | `symbole de Legendre (3/7)` (et de Jacobi), `racine primitive modulo 7`, `ordre de 2 modulo 7`, `carrés modulo 11`, `équation de Pell x^2 - 2y^2 = 1`, `nombres parfaits inférieurs à 10000`, `nombres de Mersenne premiers`, `nombre de partitions de 10`, `10e nombre de Catalan`, `nombre de Bell 5`, `nombre de dérangements de 5`, `nombre de Stirling S(5, 2)`, `fonction de Möbius de 30`, `nombre premier suivant 1000`, `nombre de nombres premiers inférieurs à 1000`, `triplets pythagoriciens jusqu'à 30`, `écrire 65 comme somme de deux carrés`, `décomposer 100 en somme de deux nombres premiers`, `nombre d'Armstrong 153`, `nombre de zéros à la fin de 100!` |
| Dénombrement et graphes | `nombre de chemins dans une grille 5x5`, `nombre de sous-ensembles de {1, 2, 3, 4}`, `produit cartésien de {1, 2} et {a, b}`, `table de multiplication de 7`, `permutation (1 2 3)(2 3)` (cycles composés de droite à gauche), `signature de la permutation [3, 1, 2]`, `graphe complet à 5 sommets` (dessin et propriétés) |
| Algèbre avancée | `résultant de x^2 - 1 et x - 2` (matrice de Sylvester), `polynôme minimal de sqrt(2) + sqrt(3)` (ou d'une matrice), `base de Gröbner de x^2 + y, x y - 1`, `résoudre m x + 2 = 0 selon m` (discussion), `lieu des z tels que \|z - 1\| = 2`, `nombre de solutions de x^3 - 3x + 1 = 0`, `signe de x^2 - 5x + 6` (tableau de signes), `forme quadratique x^2 + 2xy + 3y^2` (matrice, signature, réduction de Gauss), `partie réelle de (a + b i)^2` (variables réelles) |
| Algèbre linéaire (suite) | `trace de A^2 avec A = [[1,2],[3,4]]`, `norme de [[1,2],[3,4]]`, `conditionnement de [[1,2],[3,4]]`, `pseudo-inverse de [[1,2],[2,4]]`, `décomposition de Cholesky de [[4,2],[2,3]]`, `produit de Kronecker de [[1,2],[3,4]] et [[0,1],[1,0]]`, `[[2,-1],[-1,2]] est-elle définie positive` (mineurs de Sylvester), `coefficient de corrélation de (1,2), (2,4), (3,5)`, `distance du point (1,2,3) au plan x + y + z = 1` |
| Analyse complexe et transformées | `résidu de 1/(z^2 + 1) en i`, `pôles de z/(z - 1)^2` (ordre, résidu), `série de Laurent de 1/(z(z - 1)) en 0`, `transformée en Z de 2^n`, `produit de convolution de e^t et sin(t)`, `bêta(2, 3)` |
| Méthodes numériques (suite) | `point fixe de cos(x)` (itérations, stabilité), `méthode d'Euler y' = y, y(0) = 1, h = 0.1 jusqu'à 1` (comparée à la solution exacte), `dichotomie x^3 - 2 sur [1, 2]` |
| Géométrie différentielle | `courbure de y = x^2 en 0`, `plan tangent à z = x^2 + y^2 en (1, 1)` (ou à une surface F = 0), `dérivée directionnelle de x^2 y en (1, 2) selon (3, 4)`, `intégrale de e^(-x^2 - y^2) sur R^2`, `intégrale triple de x y z sur [0,1]^3`, `intégrale de Gauss` |
| Optimisation | `maximiser 3x + 2y sous x + y <= 4, x + 3y <= 6, x >= 0, y >= 0` (programmation linéaire : sommets, domaine réalisable tracé, problèmes non bornés ou vides), `maximum de x y sous x + y = 10`, `minimum de x^x pour x > 0`, `point le plus proche de (1, 2) sur la droite y = x`, `rectangle d'aire maximale de périmètre 20`, `boîte de volume maximal découpée dans un carré de 12` |
| Tests et lois | `test du khi-deux observés 10, 20, 30 attendus 20, 20, 20`, `test t de 5.1, 4.9, 5.3, 5.0 contre 5`, `distribution stationnaire de [[0.9, 0.1], [0.5, 0.5]]` (chaîne de Markov), `intervalle de fluctuation à 95 % pour p = 0.3 et n = 100`, `P(Z < 1.96)`, `loi normale de moyenne 100 et d'écart-type 15, P(X > 130)`, `loi uniforme sur [0, 10]`, `fonction génératrice de la loi binomiale` (et des moments), `probabilité d'un full au poker`, `moyenne géométrique de 2 et 8` (harmonique, quadratique) |
| Au quotidien (suite) | `10 % de 10 % de 1000`, `vitesse de la lumière en km/h` (une constante dans l'unité voulue), `how many minutes in a day` |
| Physique (suite) | `force gravitationnelle entre la Terre et la Lune` (ou deux masses et une distance), `vitesse de libération de Mars`, `période d'un satellite à 400 km d'altitude`, `force de Coulomb entre 1 µC et 2 µC à 10 cm`, `résistances de 10 Ω et 20 Ω en parallèle` (ou en série), `puissance électrique sous 230 V et 2 A`, `énergie consommée par 60 W pendant 3 h`, `travail d'une force de 10 N sur 5 m`, `moment d'une force de 20 N à 0,5 m`, `pression de 50 N sur 2 m²`, `pression à 10 m de profondeur dans l'eau`, `masse volumique de 500 g dans 200 cm³`, `poussée d'Archimède sur 1 L d'eau`, `accélération de 0 à 100 km/h en 8 s`, `portée d'un projectile lancé à 20 m/s à 45°`, `loi de Snell n1 = 1, n2 = 1,5, angle 30°` (angle critique, réflexion totale), `image par une lentille de focale 10 cm d'un objet à 30 cm`, `chaleur pour chauffer 1 kg d'eau de 20 °C à 100 °C`, `loi des gaz parfaits n = 1 mol, T = 300 K, V = 22,4 L`, `volume molaire à 0 °C`, `fraction de carbone 14 restante après 1000 ans`, `fréquence d'une lumière de 600 nm`, `longueur d'onde d'un photon de 2 eV`, `time to fall 20 m` |
| Chimie (suite) | `configuration électronique du fer` (forme abrégée, exceptions de Klechkowski, période, groupe, bloc, couches), `numéro atomique de l'or`, `élément 26`, `pH d'une solution d'acide chlorhydrique à 0,01 mol/L` (acides et bases forts, quelques acides faibles, solutions très diluées), `concentration de 5 g de NaCl dans 250 mL` (massique et molaire) |
| Au quotidien (ronde 9) | `prix après une remise de 20 % sur 45 €`, `prix HT de 120 € TTC` (20 % par défaut), `sales tax 8% on $250`, `3 kg coûtent 7,5 €, combien coûtent 5 kg ?`, `quelle heure sera-t-il 3 h 20 après 22 h 50` (passage de minuit), `IMC pour 70 kg et 1,75 m` (catégorie OMS), `moyenne pondérée de 12 coefficient 2 et 15 coefficient 3`, `partager 120 € en parts proportionnelles à 2, 3 et 5`, `3 cuillères à soupe en mL`, `1 nœud en km/h`, `1 ton in pounds`, `100 jours après le 20 décembre 2026`, nombres français (`1 000 000 / 7`, `3,5 + 2,25`, `P(X = 3) pour X ~ B(10, 0,5)`) et en lettres (`cent vingt-trois plus quarante-cinq`) |
| Géométrie et nombres (ronde 9) | `le triangle 5, 12, 13 est-il rectangle`, `côté d'un carré d'aire 50` (rayon d'un cercle d'aire donnée, arête d'un cube de volume donné…), `aire d'un parallélogramme de base 6 et hauteur 4`, `volume d'une pyramide de base 9 m² et hauteur 4 m`, `image de [0, 2] par x^2 - 1`, `where is x^3 - x positive`, `15 est-il un nombre triangulaire` (carré, cube, pentagonal, Fibonacci…), `tirer 2 as dans un jeu de 52 cartes` (loi hypergéométrique), `moyenne de 12, 15, 9 et 20` |
| Suites et fonctions spéciales (ronde 10) | `terme suivant de 1, 1, 2, 3, 5, 8` (terme général, règle), `suite géométrique 2, 6, 18, 10e terme`, `polynôme de Tchebychev T5` (Legendre, Hermite, Laguerre : racines, récurrence, orthogonalité), `W de Lambert de 1`, `elliptic_k(1/2)`, `nombre de surjections de 5 éléments sur 3`, `combinaisons avec répétition de 3 parmi 5`, `produit infini de (1 - 1/n^2) pour n de 2 à oo` |
| Statistiques, bits et géométrie (ronde 10) | `quantile 0,975 de la loi de Student à 10 degrés de liberté` (et du khi-deux), `test du khi-deux [[10, 20], [30, 40]]` (indépendance), `vendredis 13 en 2026`, `0b1011 xor 0b0110`, `complément à deux de -5 sur 8 bits`, `FF + 1 en hexadécimal`, `intersection des plans x + y = 1 et y + z = 2`, `sphère de centre (1,2,3) et de rayon 2`, `intégrale curviligne de y dx + x dy sur le segment de (0,0) à (1,2)` (champ conservatif et potentiel) |
| Tracés (ronde 10) | `tracer x^2 + y^2 < 4 et y > 0` (région du plan), `courbes de niveau de x^2 - y^2` (avec échelle de couleurs) |
| Exercices de lycée et de L1 (ronde 11) | énoncés rédigés comme dans un devoir : `Soit f(x) = x^3 - 3x + 1. Calculer f'(x).`, `Résoudre dans R l'équation x^2 - 5x + 6 = 0.`, `montrer que f(x) = x^3 + x est croissante`, `pour quelles valeurs de m l'équation x^2 + mx + 1 = 0 a-t-elle deux solutions`, `résoudre cos(x) = -1 sur ]-π, π]` (intervalles semi-ouverts), `à partir de quel n 0,9^n < 0,01` (valeurs entières), `valeur approchée de la solution de x^3 + x - 1 = 0 à 10^-3 près` (encadrement) |
| Suites, analyse et géométrie (ronde 11) | `u_0 = 2, u_{n+1} = sqrt(u_n + 6), limite` (point fixe, sens de variation, termes demandés), `v_n = u_n - 4 avec u_{n+1} = 0.5 u_n + 2, montrer que v est géométrique`, `somme 1 + 2 + 4 + ... + 2^10`, `somme de la série 1/2^n`, `DL de cos(x) en π/2 à l'ordre 3` (puissances de x − π/2), `primitive F de f(x) = 2x telle que F(1) = 3`, `changement de variable u = sqrt(x) dans l'intégrale de 1/(1 + sqrt(x))`, `factoriser x^4 + 1 dans R`, `17 est-il premier avec 51`, `les vecteurs (1, 2, 3) et (2, 4, 6) sont-ils colinéaires` (orthogonaux, points alignés), `équation du plan passant par A(1, 0, 0) de vecteur normal n(1, 2, 3)`, intersection d'une droite paramétrée et d'un plan, `ensemble des points M tels que \|z - 1\| = 2` (cercle ou médiatrice, tracé) |
| Probabilités et pourcentages (ronde 11) | `P(A) = 0,3, P(B) = 0,5, A et B indépendants, calculer P(A ∩ B)`, `P_A(B) sachant P(A ∩ B) = 0,12 et P(A) = 0,4`, `P(A\|B) avec P(A) = 0.3, P(B\|A) = 0.9, P(B\|non A) = 0.2` (probabilités totales, Bayes), `au moins un 6 en lançant 4 dés`, `nombre de tirages pour que P(au moins un succès) > 0,99 avec p = 0,05`, `X uniforme sur {1, ..., 6}, E(X^2)`, covariance, Bienaymé-Tchebychev, `nombre de mains de 5 cartes avec exactement 2 as` (mots, rangements, tirages avec ou sans remise), `taux d'évolution moyen annuel pour une hausse de 50 % en 5 ans`, `coefficient multiplicateur associé à une baisse de 15 %`, `prix initial si le prix après une hausse de 20 % est de 60 €` |
| Arbres pondérés | dessinés dès que les données sont conditionnelles : `P(A\|B) avec P(A) = 0.3, P(B\|A) = 0.9, P(B\|non A) = 0.2` (branches menant au résultat mises en évidence), partitions `P(M1) = 0.5, P(M2) = 0.3, P(M3) = 0.2, P(D\|M1) = 0.01, P(D\|M2) = 0.02, P(D\|M3) = 0.03, P(M2\|D)` (probabilités totales, Bayes), `arbre pondéré P(A) = 0.3, P(B\|A) = 0.9, P(B\|non A) = 0.2`, `arbre pour 3 épreuves de Bernoulli de paramètre 0,3` (1 à 4 épreuves, loi du nombre de succès), `tree diagram for 3 coin tosses` |
| Raisonnement par récurrence | `Montrer par récurrence que pour tout n ≥ 1, 1 + 2 + ... + n = n(n+1)/2`, `montrer par récurrence que 7^n - 1 est divisible par 6`, `montrer par récurrence que pour tout n ≥ 4, 2^n ≥ n^2`, `u_0 = 1, u_{n+1} = 0,5 u_n + 2, montrer par récurrence que 0 ≤ u_n ≤ u_{n+1} ≤ 4`, `montrer par récurrence que u_n = 4 - 3/2^n avec u_0 = 1 et u_{n+1} = 0.5 u_n + 2` : initialisation, hérédité et conclusion, ou un contre-exemple si la propriété est fausse ; « prove by induction » en anglais |
| Devoirs en anglais (ronde 12) | programmes américains (Algebra, Precalculus, AP Calculus, AP Statistics) et britanniques (GCSE, A level) : `verify the identity tan(x) + cot(x) = sec(x)csc(x)` (démonstration pas à pas : sinus et cosinus, même dénominateur, sin² + cos² = 1, factorisation ; contre-exemple si l'égalité est fausse), `solve the triangle a = 7, b = 10, A = 30°` (cas ambigu), `foci of the ellipse x^2/25 + y^2/9 = 1`, `convert r = 2 sin(theta) to rectangular form`, `dy/dx for the parametric curve x = t^2, y = t^3`, `area inside r = 2cos(theta)`, `is f(x) = \|x\| differentiable at 0`, `mean value theorem for f(x) = x^2 on [1, 3]`, `one sample t test with mean 52, hypothesized mean 50, s = 5, n = 25`, `hypothesis test binomial B(20, 0.3), X = 10` (région critique), `margin of error for p = 0.5, n = 1000 at 95% confidence`, `suvat u = 2, a = 3, t = 4, find s`, `Euler's method for dy/dx = x + y, y(0) = 1, h = 0.1, 3 steps` ; formulations scolaires (« make t the subject », « factorise fully », « nth term », « write … in standard form », « on [0, 2pi) »…) ; aussi en français (« montrer que … = … », « résoudre le triangle », « accroissements finis ») |
| Analyse complexe (L2) | `nature de la singularité de sin(z)/z en 0`, `ordre du pôle de 1/(z-1)^3 en 1`, `résidus de 1/(z^2+1)` (pôles, ordres, résidus), `série de Laurent de e^(1/z) en 0`, `série de Laurent de 1/((z-1)(z-2)) sur 1 < \|z\| < 2` (éléments simples, séries géométriques), `intégrale de 1/(z^2+1) sur le cercle \|z\| = 2` (théorème des résidus), `f(z) = z^2 est-elle holomorphe`, `conditions de Cauchy-Riemann pour u = x^2 - y^2, v = 2xy`, `conjuguée harmonique de u = x^2 - y^2` (étapes), `partie réelle et imaginaire de e^(iz)`, `valeur principale de log(1+i)` |
| Séries de Fourier (L2) | `série de Fourier du signal carré` (créneau, triangle, dent de scie, sinus redressé), `série de Fourier de f 2pi-périodique avec f(x) = x sur ]-pi, pi]`, `série de Fourier en cosinus de x sur [0, pi]` (prolongement pair ou impair), `égalité de Parseval pour f(x) = x sur [-pi, pi]` (et la somme qui s'en déduit), `coefficients de Fourier de \|x\| sur [-pi, pi]`, convergence (théorème de Dirichlet) |
| Algèbre bilinéaire (L2) | `signature de q(x,y,z) = x^2 + y^2 - z^2 + 2xz`, `réduction de Gauss de x^2 + 4xy + y^2` (étapes), `forme bilinéaire associée à q(x,y) = x^2 + 3xy`, `la forme quadratique x^2 - 2xy + y^2 est-elle positive`, `diagonaliser en base orthonormée [[2,1],[1,2]]`, `projection orthogonale de (1,2,3) sur le plan x + y + z = 0`, `orthogonal de vect((1,1,0))`, `matrice de Gram de (1,0,1), (0,1,1)`, `produit scalaire de x et x^2 sur [0,1]`, `norme de x dans L2([0,1])`, `Gram-Schmidt de 1, x, x^2 sur [-1, 1]` (polynômes de Legendre), `intégrale double de x^2 + y^2 sur le disque unité` (coordonnées polaires) |
| Physique-chimie de lycée | `longueur d'onde d'un son de 440 Hz dans l'air`, `fréquence d'un signal de période 2 ms`, `vitesse de la lumière dans l'eau d'indice 1,33`, `vergence d'une lentille de focale 20 cm`, `deuxième loi de Newton avec F = 10 N et m = 2 kg`, `niveau sonore de deux sources de 60 dB`, `niveau sonore à 10 m d'une source de 80 dB à 1 m`, `quantité de mouvement d'une masse de 2 kg à 3 m/s`, `champ électrique d'une charge de 1 µC à 10 cm`, `hauteur de chute en 2 s`, `demi-vie du carbone 14`, `réactif limitant de 2H2 + O2 -> 2H2O avec 3 mol de H2 et 1 mol de O2` (tableau d'avancement), `volume de solution mère à 0,1 mol/L pour préparer 100 mL à 0,01 mol/L` (protocole), `titrage de 20 mL d'acide par de la soude à 0,1 mol/L, équivalence à 12 mL`, `nombre de molécules dans 18 g d'eau`, `absorbance pour epsilon = 100, l = 1 cm, c = 0,01 mol/L`, `rendement d'une synthèse : 5 g obtenus pour 8 g attendus`, `pKa du couple acide acétique / ion acétate`, `pH d'un tampon avec pKa = 4,8, [A-] = 0,1 et [AH] = 0,2` |
| Méthodes de L1-L2 | `noyau et image de [[1,2,3],[2,4,6]]`, `vérifier Cayley-Hamilton pour [[1,2],[3,4]]` (et l'inverse qui s'en déduit), `moindres carrés pour A = [[1,1],[1,2],[1,3]], b = (1,2,2)` (équations normales, résidu), `base du sous-espace engendré par (1,2,3), (2,4,6), (1,0,1)`, `le champ (2xy, x^2) dérive-t-il d'un potentiel` (et `potentiel du champ (2xy, x^2)`), `théorème de Green pour P = -y, Q = x sur le disque unité`, `flux de (x, y, z) à travers la sphère unité` (théorème de la divergence), `longueur de la courbe (cos t, sin t, t) pour t de 0 à 2pi`, `aire de la surface z = x^2 + y^2 au-dessus du disque unité`, `résoudre y'' + y = 0 avec la transformée de Laplace, y(0) = 1, y'(0) = 0`, `équation différentielle exacte (2xy) dx + (x^2) dy = 0` (facteur intégrant si besoin), `solution en série entière de y' = y`, `wronskien de e^x et e^(2x)`, `p-valeur pour t = 2,1 avec 10 degrés de liberté` (z, t, khi-deux), `fonction génératrice de la suite de Fibonacci`, `plus court chemin de A à D avec A-B 1, B-C 2, A-C 4, C-D 1` (algorithme de Dijkstra), `561 est-il un nombre de Carmichael`, `220 et 284 sont-ils amicaux`, `deux derniers chiffres de 3^100` (théorèmes d'Euler et de Fermat) |
| Physique et vie courante (suite) | `constante de temps d'un circuit RC avec R = 1 kΩ et C = 1 µF`, `effet Doppler pour une source à 30 m/s et f = 500 Hz`, `rendement d'un moteur de Carnot entre 300 K et 600 K`, `force centripète d'une masse de 1 kg à 2 m/s sur un cercle de 0,5 m`, `raideur d'un ressort allongé de 2 cm par 5 N`, `activité restante après 3 demi-vies`, `hauteur maximale d'un projectile lancé à 20 m/s sous 60°`, `combien de grammes dans une tasse de farine`, `rayon du cercle inscrit dans le triangle 3, 4, 5`, `consommation pour 350 km avec 21 L` |
| Méthodes d'analyse et probabilités (suite) | `intégrer x e^x par parties` (choix de u, étapes), `intégrale de sqrt(1 - x^2) par changement de variable x = sin t`, `limite de (1 - cos x)/x^2 en 0 avec la règle de l'Hôpital`, `reste de Taylor de e^x à l'ordre 3 sur [0, 1]`, `aire de la surface de révolution de y = x de 0 à 1 autour de l'axe des x`, `centre de gravité de la région sous y = x^2 entre 0 et 1`, `somme de la série n x^n`, `intégrales de Wallis`, `intégrale de 1/x^p de 1 à oo selon p`, `dérivée seconde implicite de x^2 + y^2 = 1`, `test t de deux échantillons 5.1, 4.9, 5.3 et 4.2, 4.5, 4.4` (Welch et Student), `test t apparié avant 10, 12, 14 après 11, 14, 15`, `ANOVA à un facteur 1, 2, 3 ; 4, 5, 6 ; 7, 8, 9`, `approximation de la loi binomiale B(100, 0.5) par la loi normale, P(X ≤ 55)`, `corrélation de Spearman de (1,2), (2,1), (3,4), (4,3)`, `test de Shapiro-Wilk de 1, 2, 3, 4, 10` |
| Graphes, codage et sciences | `arbre couvrant minimal de A-B 1, B-C 2, A-C 3, C-D 1, B-D 4` (Kruskal, Prim), `chemin eulérien dans le graphe A-B, B-C, C-A, C-D`, `coloration du graphe A-B, B-C, C-A, C-D`, `la suite 3, 3, 2, 2, 2 est-elle graphique`, `chiffrement RSA p = 61, q = 53, e = 17, m = 65`, `distance de Hamming entre 1011101 et 1001001`, `code de Gray sur 3 bits`, `facteur de Lorentz pour v = 0,6 c`, `énergie de liaison de l'hélium 4`, `collision inélastique 2 kg à 3 m/s contre 1 kg au repos`, `formule brute à partir de C 40 %, H 6,7 %, O 53,3 %`, `degré d'oxydation du manganèse dans KMnO4`, `électrolyse : masse de cuivre déposée par 2 A pendant 1 h` |
| Finance, vie courante et géométrie (suite) | `valeur actuelle nette des flux -1000, 300, 400, 500 à 5 %` (et le TRI), `valeur future de versements de 100 € par mois pendant 10 ans à 3 %`, `seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 €`, `allure pour un 10 km en 50 minutes`, `un robinet remplit une cuve en 3 h, un autre en 6 h, ensemble ?`, `nombre de carreaux de 30 cm pour une pièce de 4 m sur 3 m`, `décalage horaire entre Paris et New York`, `aire latérale d'un cône de rayon 3 et de génératrice 5`, `distance entre les droites (t, 0, 0) et (0, s, 1)`, `orthocentre du triangle (0,0), (4,0), (1,3)`, `tangente au cercle x^2 + y^2 = 25 au point (3, 4)`, `résoudre le système x + m y = 1, m x + y = 1 selon m`, `déterminant de Vandermonde de a, b, c`, `incertitude relative sur l'aire d'un carré de côté 10 ± 0,1 cm` |
| Recherche opérationnelle | `méthode du simplexe max 3x + 5y avec x <= 4, 2y <= 12, 3x + 2y <= 18` (tableaux), `problème du sac à dos capacité 10, objets (5, 10), (4, 40), (6, 30), (3, 50)`, `problème d'affectation [[9, 2, 7], [6, 4, 3], [5, 8, 1]]` (méthode hongroise), `problème de transport offres 20, 30 demandes 10, 25, 15 coûts [[8, 6, 10], [9, 12, 13]]`, `file d'attente M/M/1 avec λ = 4 et μ = 5`, `quantité économique de commande D = 1000, coût de commande 50, coût de stockage 2`, `probabilités d'absorption de la chaîne [[1, 0, 0], [0.3, 0.4, 0.3], [0, 0, 1]]`, `équilibre de Nash du jeu [[3, 0], [5, 1]] et [[3, 5], [0, 1]]`, `jeu à somme nulle [[3, -1], [-2, 4]] stratégie mixte`, `chemin critique tâches A 3, B 2 après A, C 4 après A, D 1 après B et C`, `flot maximal s-a 10, s-b 5, a-b 15, a-t 5, b-t 10` (coupe minimale), `critère de Wald pour la matrice de gains [[10, 2], [6, 5], [3, 8]]`, `descente de gradient sur x^2 + 2y^2 depuis (1, 1) pas 0.1`, `conditions KKT pour minimiser x^2 + y^2 sous x + y >= 1`, `la fonction x^2 + xy + y^2 est-elle convexe` |
| Méthodes numériques, statistiques et informatique | `élimination de Gauss pour x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2`, `méthode de Runge-Kutta d'ordre 4 pour y' = y, y(0) = 1, h = 0.1 jusqu'à 0.3`, `méthode de Gauss-Seidel pour 4x + y = 9, x + 3y = 7`, `méthode de la puissance pour [[2, 1], [1, 3]]`, `spline cubique naturelle par (0, 0), (1, 1), (2, 0)`, `représentation IEEE 754 simple précision de 0.1`, `nombre de subdivisions pour une erreur de 1e-6 avec Simpson pour e^x sur [0, 1]`, `quadrature de Gauss à 2 points de x^4 sur [-1, 1]`, `test de Wilcoxon des rangs signés avant 10, 12, 14, 9 après 11, 14, 15, 12`, `test exact de Fisher [[3, 1], [1, 3]]`, `loi a posteriori Beta(1, 1) après 7 succès sur 10`, `estimateur du maximum de vraisemblance de la loi exponentielle 1, 2, 3`, `théorème maître T(n) = 8T(n/2) + n^2`, `tri à bulles de 5, 1, 4, 2, 8`, `simplifier la fonction booléenne par table de Karnaugh m(0, 1, 2, 5, 6, 7)`, `code de Huffman pour a 45, b 13, c 12, d 16, e 9, f 5` |
| Finance de marché, thermodynamique et chimie | `prix d'une obligation de nominal 1000, coupon 5 %, 10 ans, taux 6 %`, `formule de Black-Scholes S = 100, K = 100, r = 5 %, σ = 20 %, T = 1`, `modèle CAPM taux sans risque 2 %, bêta 1,2, rendement du marché 8 %`, `capital restant dû après 5 ans sur un prêt de 200000 € à 3 % sur 20 ans`, `variation d'entropie pour chauffer 1 kg d'eau de 20 °C à 80 °C`, `détente adiabatique gamma = 1.4 de 1 bar, 10 L à 5 L`, `impédance d'un circuit RLC série R = 10 Ω, L = 0.1 H, C = 100 µF à 50 Hz`, `pont diviseur de tension 12 V, R1 = 1 kΩ, R2 = 2 kΩ`, `moment d'inertie d'un disque de masse 2 kg et de rayon 0.5 m`, `fentes de Young a = 0.1 mm, D = 1 m, λ = 500 nm`, `énergie d'activation k1 = 0.01 à 300 K, k2 = 0.05 à 320 K`, `tableau d'avancement à l'équilibre N2 + 3 H2 = 2 NH3 K = 0.5, [N2]0 = 1, [H2]0 = 3`, `solubilité de AgCl Ks = 1.8e-10`, `enthalpie libre ΔH = -100 kJ/mol, ΔS = -200 J/K/mol à 298 K`, `pression osmotique 0.1 mol/L à 298 K` |
| Signaux, automatique et électronique | `pôles et zéros de la fonction de transfert H(s) = (s + 1)/(s^2 + 3s + 2)`, `critère de Routh pour s^4 + 2s^3 + 3s^2 + 4s + 5`, `réponse indicielle de H(s) = 1/(s + 2)`, `diagramme de Bode de H(s) = 10/(s + 10)`, `marge de phase de G(s) = 10/(s(s + 1))`, `boucle fermée de G(s) = 10/(s(s + 1)) avec retour unitaire`, `système du second ordre ωn = 2 rad/s, ζ = 0.3 : dépassement et temps de réponse`, `transformée en z inverse de z/(z - 0.5)`, `TFD de la suite 1, 2, 3, 4`, `produit de convolution de 1, 2, 3 et 1, 1`, `gain d'un amplificateur inverseur R1 = 1 kΩ, Rf = 10 kΩ`, `théorème de Thévenin E = 12 V, R1 = 4 Ω, R2 = 6 Ω`, `résistance de protection d'une LED 5 V, 2 V, 20 mA`, `puissance en triphasé U = 400 V, I = 10 A, cos φ = 0.85`, `code couleur d'une résistance marron noir rouge` |
| Cryptographie, apprentissage automatique et séries temporelles | `chiffrement de César de BONJOUR avec un décalage de 3`, `chiffre de Vigenère de ATTAQUE avec la clé LEMON`, `chiffre de Hill de HELP avec la matrice [[3, 3], [2, 5]]`, `échange de clés Diffie-Hellman p = 23, g = 5, a = 6, b = 15`, `logarithme discret de 13 en base 3 modulo 17` (pas de bébé, pas de géant), `test de Miller-Rabin pour 561`, `algorithme rho de Pollard pour 8051`, `précision, rappel et F1 pour VP = 40, FP = 10, FN = 5`, `entropie de Shannon de 0.5, 0.25, 0.25`, `similarité cosinus entre (1, 2, 3) et (4, 5, 6)`, `softmax de 1, 2, 3`, `k-moyennes avec k = 2 sur 1, 2, 3, 10, 11, 12`, `lissage exponentiel α = 0.3 de 10, 12, 11, 13, 15`, `kappa de Cohen [[20, 5], [10, 15]]`, `estimateur de Kaplan-Meier durées 3, 5, 5+, 8, 10+`, `régression multiple de y = 1, 2, 3, 5 sur x1 = 1, 2, 3, 4 et x2 = 0, 1, 0, 1` |
| Économie, astronomie, biologie et médecine | `élasticité-prix de la demande Q = 100 - 2P en P = 20`, `équilibre du marché demande Q = 100 - 2P, offre Q = 3P - 20`, `maximiser le profit recette R(q) = 100q - q^2, coût C(q) = 20q + 300`, `fonction de Cobb-Douglas Q = K^0.5 L^0.5, maximiser sous 2K + 4L = 100`, `coefficient de Gini des revenus 10, 20, 30, 40`, `multiplicateur keynésien propension marginale à consommer 0.8`, `altitude d'un satellite géostationnaire`, `distance d'une étoile de parallaxe 0.1 seconde d'arc`, `rayon de Schwarzschild d'une masse solaire`, `période synodique de Mars`, `modèle SIR β = 0.3, γ = 0.1, population 1000, 1 infecté`, `seuil d'immunité collective pour R0 = 3`, `croisement AaBb × AaBb`, `concentration plasmatique dose 500 mg, volume 50 L, demi-vie 6 h, après 12 h`, `métabolisme de base homme 70 kg 175 cm 30 ans` |
| Informatique, texte et couleurs | `sous-réseau 192.168.1.130/26`, `nombre d'hôtes dans un réseau /22`, `12 AND 10`, `code ASCII de A`, `encodage UTF-8 de é`, `encoder Bonjour en base64`, `SHA-256 de abc`, `date du timestamp Unix 1700000000`, `temps de téléchargement de 4 Go à 100 Mbit/s`, `encodage URL de a b&c=d`, `distance de Levenshtein entre chat et chien`, `code Morse de SOS`, `kayak est-il un palindrome ?`, `fréquence des lettres de mississippi`, `couleur #FF5733 en RGB`, `contraste entre #777777 et #FFFFFF` |
| Ingénierie, physique moderne et chimie | `équation de Bernoulli v1 = 2 m/s, v2 = 6 m/s, P1 = 200 kPa`, `vitesse de vidange de Torricelli hauteur 5 m`, `force de traînée Cd = 0.3, A = 2 m², v = 30 m/s, air`, `contrainte et déformation F = 10 kN, section 1 cm², E = 200 GPa, L = 2 m`, `flèche d'une poutre console F = 1 kN, L = 2 m, E = 200 GPa, I = 8e-6 m^4`, `moment d'inertie d'une section rectangulaire b = 10 cm, h = 20 cm`, `rapport de transmission engrenages 20 dents et 60 dents`, `force électromotrice induite N = 100, ΔΦ = 0.02 Wb en 0.1 s`, `niveaux d'énergie de l'atome d'hydrogène`, `longueur d'onde de la transition n = 3 vers n = 2 de l'hydrogène`, `effet Compton à 90°`, `particule dans une boîte L = 1 nm électron niveaux`, `conduction thermique mur 20 cm, λ = 0.8 W/(m·K), 10 m², ΔT = 20 K`, `équation de Nernst Cu2+/Cu E° = 0.34 V, [Cu2+] = 0.01 M`, `géométrie VSEPR de NH3` |
| Musique, sport, météo et éphémérides | `fréquence du do central`, `note de fréquence 330 Hz`, `intervalle entre do et sol`, `notes de l'accord de do majeur`, `gamme de ré mineur`, `durée d'une noire à 120 bpm`, `temps d'un marathon à 5 min/km`, `zones de fréquence cardiaque à 30 ans, fréquence de repos 60`, `VO2max test de Cooper 2800 m`, `point de rosée à 25 °C et 60 % d'humidité`, `refroidissement éolien -10 °C vent 30 km/h`, `pression atmosphérique à 2000 m d'altitude`, `lever et coucher du soleil à Paris le 21 juin 2025`, `phase de la lune le 1er janvier 2026`, `date du solstice d'été 2026` |
| Clés de contrôle et identifiants | `algorithme de Luhn 79927398713`, `vérifier le numéro de carte 4111 1111 1111 1111`, `SIRET 732 829 320 00074`, `vérifier l'ISBN 978-0-306-40615-7`, `clé de l'ISBN 030640615`, `vérifier le code EAN-13 4006381333931`, `vérifier l'IBAN FR76 3000 6000 0112 3456 7890 189`, `clé IBAN de FR?? 3000 6000 0112 3456 7890 189`, `clé RIB banque 30006 guichet 00001 compte 12345678901`, `clé du numéro de sécurité sociale 2 55 08 14 168 025`, `numéro de TVA intracommunautaire du SIREN 404833048`, `vérifier le VIN 1M8GDM9A1KP042788` |
| Élections et scrutins | `répartition des sièges D'Hondt 10 sièges A 40000 B 30000 C 20000`, `méthode D'Hondt 7 sièges avec un seuil de 5 % : A 52000, B 31000, C 12000, D 4000`, `Sainte-Laguë 8 sièges A 100000 B 80000 C 30000 D 20000`, `plus forts restes quota de Hare 10 sièges Jaunes 47000, Blancs 16000, Rouges 15800, Verts 12000, Bleus 6100, Roses 3100`, `Huntington-Hill 10 sièges A 4500000 B 2100000 C 900000 D 500000`, `Borda 5 votants A>B>C, 3 votants B>C>A, 2 votants C>A>B`, `vainqueur de Condorcet 23 : A>B>C, 19 : B>C>A, 16 : C>B>A, 2 : C>A>B`, `scrutin à deux tours 8 : A>B>C, 7 : B>C>A, 5 : C>B>A`, `paradoxe de Condorcet`, `indice de Banzhaf [6; 4, 3, 2]` |
| Énigmes et mathématiques récréatives | `résoudre le sudoku 530070000600195000098000060800060003400803001700020006060000280000419005000080079`, `problème des 8 reines`, `carré magique d'ordre 3`, `[[2,7,6],[9,5,1],[4,3,8]] est-il un carré magique`, `carré latin d'ordre 4`, `tours de Hanoï avec 4 disques`, `SEND + MORE = MONEY`, `cryptarithme : un + un + neuf = onze`, `problème de Josèphe avec 41 personnes, une sur 3`, `taquin 3x3 8 6 7 2 5 4 3 0 1` |
| Calendriers et heure | `nombre de jours ouvrés entre le 1er mars 2027 et le 30 avril 2027`, `jours ouvrés entre le 1er mai 2027 et le 31 mai 2027 au Québec`, `jours fériés en France en 2027`, `jours fériés au Québec 2027`, `1er janvier 2000 en calendrier julien`, `25 décembre 2026 dans tous les calendriers`, `14 juillet 1794 en calendrier républicain`, `18 brumaire an VIII`, `15 nissan 5786`, `année chinoise 2027`, `Pâques orthodoxe 2027`, `Roch Hachana 2027`, `ramadan 2027`, `heure à Tokyo`, `fuseau horaire de Denver`, `quand il est 9 h à Montréal, quelle heure est-il à Paris`, `âge si né le 3 mai 1980` |
| Jeux et hasard | `problème de Monty Hall`, `ruine du joueur p = 0,47 capital 10 objectif 20`, `cote 5/2 en probabilité`, `critère de Kelly p = 0,6 cote 2`, `probabilité de gagner au craps`, `probabilité d'un yahtzee`, `probabilité d'une répartition 4-4-3-2 au bridge`, `probabilité de gagner à l'euromillions`, `martingale roulette mise 1 capital 1000 sur 200 tours`, `classement elo 1500 contre 1700 victoire k = 32`, `nim tas 3 4 5`, `nombre de combinaisons du rubik's cube` |
| Nombres en lettres et jeux de lettres | `écrire 3,75 en toutes lettres`, `1 234,56 € en lettres`, `21e en lettres`, `91 en lettres (suisse)`, `1971 en lettres orthographe traditionnelle`, `chiffres romains 1994`, `XIV + XXVIII`, `score au scrabble de whisky`, `alphabet OTAN bonjour`, `somme des lettres de bonjour` |
| Maison et vie pratique | `peinture pour 3 murs de 4 m x 2,5 m`, `carreaux de 60 x 30 cm pour 20 m²`, `volume de béton dalle 5 m par 4 m épaisseur 12 cm`, `nombre de parpaings pour un mur de 10 m sur 2 m`, `pente d'un toit 30 % en degrés`, `escalier hauteur 280 cm formule de Blondel`, `coût d'un radiateur de 1500 W 8 h par jour à 0,2516 €/kWh`, `autonomie d'une batterie 5000 mAh pour 500 mA`, `chute de tension câble 2,5 mm² 30 m 16 A`, `section de câble pour 20 A sur 40 m`, `consommation 6 l/100 km en mpg`, `coût d'un trajet de 500 km à 6 l/100 km essence à 1,80 €`, `empreinte carbone de 1000 km en voiture`, `partager 90 € entre 4 personnes`, `prix au kilo 2,50 € les 750 g`, `120 € TTC en HT taux 5,5 %`, `taxes au Québec sur 100 $` |
| Santé, cuisine et tailles | `date d'accouchement règles le 1er mars 2027`, `taux d'alcoolémie homme 80 kg 3 verres`, `unités d'alcool 75 cl à 12 %`, `besoin en eau par jour 70 kg`, `masse grasse homme taille 180 cm tour de taille 90 cm tour de cou 40 cm`, `heure du coucher pour se lever à 7 h cycles de sommeil`, `200 g de sucre en tasses`, `thermostat 6 en degrés`, `adapter une recette pour 4 personnes à 6 personnes 250 g de farine, 3 œufs`, `temps de cuisson d'un œuf dur`, `pointure 42 européenne en US`, `taille de bague 54 en diamètre` |
| Impression, photo, coordonnées | `format A4 en mm`, `300 dpi 10 cm en pixels`, `12 points en mm`, `ouverture f/2,8 vitesse 1/125 ISO 100 valeur d'exposition`, `distance hyperfocale 35 mm f/8`, `angle de champ 50 mm plein format`, `48°51'24" N en degrés décimaux`, `cap entre Paris et Montréal`, `or 18 carats pureté`, `indicatif du Japon`, `signe astrologique 14 juillet`, `noces de 10 ans` |
| Physique du quotidien et voyage | `vitesse du son à 20 °C`, `point d'ébullition de l'eau à 2000 m`, `altitude pression 850 hPa`, `distance de l'horizon à 10 m`, `distance d'arrêt à 90 km/h`, `distance de freinage à 130 km/h sur route mouillée`, `temps de vol Paris New York`, `décalage horaire de Paris à Tokyo`, `charge d'une voiture électrique 60 kWh à 7 kW`, `temps pour remplir une piscine de 40 m³ à 2 m³/h`, `consommation d'eau douche 10 minutes`, `rendement panneau solaire 3 kWc`, `pression des pneus 2,2 bar en psi`, `nœuds en km/h 20 nœuds` |
| Sport | `predict marathon time from 10k in 45 minutes`, `temps prévu au semi-marathon pour 10 km en 50 min`, `allure pour un marathon en 3 h 30`, `temps au marathon à 12 km/h`, `combien de temps pour courir 10 km à 12 km/h`, `calories brûlées course 10 km 70 kg`, `allure natation 1:45 aux 100 m pour 1500 m`, `vitesse moyenne vélo 90 km en 3 h 15`, `VO2max VMA 16 km/h` |
| Musique, réseau et divers | `délai d'écho à 120 bpm`, `transposer do mi sol d'une tierce`, `transposer l'accord de la mineur de 2 demi-tons`, `cycle des quintes`, `192.168.1.130 appartient-il à 192.168.1.128/25`, `débit nécessaire pour 1 To en 1 heure`, `taille d'une vidéo de 2 h à 8 Mbit/s`, `rectangle d'or de largeur 10 cm`, `mélange de bleu et jaune` |
| Biologie moléculaire et laboratoire | `brin complémentaire de ATGCGT`, `transcription du brin matrice TACGGT`, `traduire ARN AUGGCCUAA en protéine`, `taux de GC de ATGCGCGTA`, `groupe sanguin parents A et B`, `groupe sanguin enfant parents A+ et O-`, `masse de NaCl pour 250 ml à 0,1 mol/L`, `préparer 100 ml de sulfate de cuivre à 0,05 mol/L`, `concentration massique de 5 g dans 250 ml`, `50 ppm en mg/L`, `carbone 14 il reste 25 %` |
| Gestion et astronomie | `valeur actuelle de 1000 € par an pendant 5 ans à 8 %`, `VAN de 1000 € par an pendant 5 ans à 8 % investissement initial 3500 €`, `amortissement dégressif 10000 sur 5 ans`, `taux d'intérêt réel 5 % inflation 3 %`, `âge sur Mars 30 ans`, `prochaine éclipse de Lune`, `éclipses en 2027` |
| Texte et langue | `temps de lecture 5000 mots`, `durée d'un discours de 1500 mots`, `vitesse de frappe 1500 caractères en 5 minutes`, `nombre de syllabes dans bonjour`, `combien de syllabes dans « le petit chat dort »`, `pluriel de cheval`, `pluriel de travail`, `conjugaison du verbe aller au présent`, `conjuguer finir au futur`, `imparfait de être`, `passé composé de venir` |
| Géographie (données d'Earth) | `capitale de l'Australie` (capitales multiples : `capitale de l'Afrique du Sud`), `Ottawa est la capitale de quel pays`, `population du Nigeria en 2050` (estimation ou projection de l'ONU, fourchette à 80 %, rang, courbe 1950-2050), `population mondiale`, `nombre d'habitants de Lyon`, `pays les plus peuplés`, `les 5 pays les plus riches`, `plus grandes villes du Japon`, `où se trouve Tombouctou`, `latitude de Sydney`, `distance entre Paris et New York` (orthodromie, cap initial, carte, étapes), `PIB par habitant de l'Allemagne`, `PIB de la Chine en 2020`, `espérance de vie au Japon` (enfants par femme, CO₂ par habitant, part urbaine), `Japon`, `Lyon` (fiches), `pays les plus peuplés d'Afrique` (classements par continent), `comparer la population de la France et de l'Allemagne`, `superficie du Canada` (superficie des terres, FAO), `densité de population du Japon en 2050` (fourchette à 80 %), `pays les plus densément peuplés`, `les plus grands pays d'Afrique`, `superficie de l'Afrique`, `surface de la Terre` |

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

Un mot que Symbolic ne connaît pas est refusé (« Requête non comprise ») plutôt
que lu comme un produit de lettres : `mod` n'est jamais m·o·d. Seules les
écritures usuelles restent des produits de variables : groupes `xy`, `xyz`,
`abc`, et coefficient suivi d'une variable, `mx`, `kt`, `ax`.

## Structure

```
symbolic/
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
tools/          check_readme.py : passe chaque exemple des deux README au moteur ;
                golden.py : compare les réponses à celles de tests/golden.json ;
                run_tests.py : les tests unitaires sur tous les cœurs ;
                phone_audit.py : affiche chaque exemple à la largeur d'un téléphone et signale ce qui dépasse ;
                handler_overlap.py : passe chaque requête à tous les modules, signale ceux qui répondent aussi
                (masqués par un module placé avant), les erreurs qui cachent une réponse plus loin, et les
                réponses concurrentes qui ne donnent pas le même nombre (--disagree)
docs/           captures d'écran des README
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
