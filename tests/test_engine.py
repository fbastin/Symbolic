"""End-to-end tests of the query engine (run: python3 -m unittest -v)."""

import unittest

from symbolic.engine import answer
from symbolic.numbers import french_words, roman
from symbolic.parsing import ParseError, parse_math


def pods(query):
    out = answer(query)
    return out, {p["title"]: p for p in out["pods"]}


def texts(pod):
    return " | ".join(i.get("text", "") for i in pod["items"])


class ParsingTests(unittest.TestCase):
    def test_natural_notation(self):
        cases = {
            "2x sin x": "2*x*sin(x)",
            "sinx": "sin(x)",
            "e^(i pi)": "-1",
            "5!": "120",
            "|x-1|": "Abs(x - 1)",
            "log_2(8)": "3",
            "sqrt2": "sqrt(2)",
            "sin(30°)": "1/2",
            "pgcd(12, 18)": "6",
        }
        for src, expected in cases.items():
            with self.subTest(src=src):
                self.assertEqual(str(parse_math(src)), expected)

    def test_rejects_code(self):
        for bad in ["().__class__", "x.subs(x, 1)", "eval(1)", "lambdify(x, x)", "'a'", "chr(65)"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ParseError):
                    parse_math(bad)


class EngineTests(unittest.TestCase):
    def test_derivative(self):
        _, p = pods("dérivée de x^2 sin x")
        self.assertIn("x*(x*cos(x) + 2*sin(x))", texts(p["Dérivée"]))

    def test_second_derivative(self):
        _, p = pods("second derivative of x^4")
        self.assertIn("12*x^2", texts(p["Dérivée"]))

    def test_definite_integral_french_order(self):
        _, p = pods("intégrale de 0 à pi de sin(x)^2 dx")
        self.assertIn("pi/2", texts(p["Résultat"]))
        self.assertIn("plot", p["Interprétation graphique"])

    def test_indefinite_integral(self):
        _, p = pods("integrate 1/(1+x^2) dx")
        self.assertIn("atan(x) + C", texts(p["Résultat"]))

    def test_limits(self):
        _, p = pods("lim sin(x)/x as x->0")
        self.assertIn("= 1", texts(p["Limite"]))
        _, p = pods("limite de 1/x quand x tend vers 0")
        self.assertIn("n'existe pas", texts(p["Limites à gauche et à droite"]))

    def test_solve(self):
        _, p = pods("résoudre x^2 - 5x + 6 = 0")
        self.assertEqual(texts(p["Solutions"]), "x = 2 | x = 3")

    def test_system(self):
        _, p = pods("x + y = 3, x - y = 1")
        self.assertIn("x = 2, y = 1", texts(p["Solutions"]))

    def test_inequality(self):
        _, p = pods("x^2 - 4 > 0")
        self.assertIn("x < -2 ou 2 < x", texts(p["Solution"]))

    def test_transcendental_numeric(self):
        _, p = pods("cos(x) = x")
        self.assertIn("0.739085133", texts(p["Solutions numériques"]))

    def test_series(self):
        _, p = pods("taylor series of e^x at 0 to order 4")
        self.assertIn("x^4/24", texts(p["Développement en série"]))

    def test_sum(self):
        _, p = pods("somme de 1/n^2 pour n de 1 à oo")
        self.assertIn("pi^2/6", texts(p["Résultat"]))

    def test_matrix(self):
        _, p = pods("det [[1,2],[3,4]]")
        self.assertTrue(p["Déterminant"]["primary"])
        self.assertIn("-2", texts(p["Déterminant"]))

    def test_integer(self):
        _, p = pods("360")
        self.assertEqual(texts(p["Décomposition en facteurs premiers"]), "2^3 × 3^2 × 5")
        _, p = pods("97 est-il premier")
        self.assertIn("est un nombre premier", texts(p["Primalité"]))

    def test_rational(self):
        _, p = pods("22/7")
        self.assertIn("3.(142857)", texts(p["Développement décimal"]))

    def test_units(self):
        _, p = pods("100 km/h en m/s")
        self.assertIn("250/9", texts(p["Résultat"]))
        _, p = pods("32 F to C")
        self.assertIn("0 °C", texts(p["Résultat"]))

    def test_incompatible_units(self):
        out, _ = pods("2 kg en secondes")
        self.assertIn("incompatibles", out["error"])

    def test_constant(self):
        _, p = pods("vitesse de la lumière")
        self.assertIn("2.99792458 × 10^8 m/s", texts(p["Valeur"]))

    def test_ode(self):
        _, p = pods("y'' + y = 0, y(0) = 1, y'(0) = 0")
        self.assertIn("y(x) = cos(x)", texts(p["Solution"]))

    def test_digits(self):
        _, p = pods("pi avec 30 chiffres")
        self.assertIn("3.14159265358979323846264338328", texts(p["Approximation à 30 chiffres"]))
        _, p = pods("pi avec 30 décimales")   # 30 digits after the point, rounded half up
        self.assertEqual(texts(p["Approximation à 30 décimales"]), "3.141592653589793238462643383280")
        _, p = pods("sqrt(2)/1000 à 4 décimales")
        self.assertEqual(texts(p["Approximation à 4 décimales"]), "0.0014")

    def test_garbage_is_an_error(self):
        out, _ = pods("bonjour le monde")
        self.assertIn("error", out)

    def test_timeout_is_reported(self):
        out = answer("9^9^9^9")
        self.assertTrue(out.get("warning") or out.get("error"))


def steps_text(query, title):
    out = answer(query)
    pod = next(p for p in out["pods"] if p["title"] == title)
    return out, " ".join((s.get("text") or "") + " " + (s.get("latex") or "") for s in pod.get("steps", []))


class NoWrongAnswerTests(unittest.TestCase):
    """Words the engine does not know must be refused, not split into letters (« mod » = m·o·d)."""

    def test_unknown_words_are_refused(self):
        for q in ["suite", "bonjour x", "tangente à x^2", "xsin(x)"]:
            with self.subTest(q=q):
                self.assertIn("error", answer(q))
        for q in ["x^2 sin x", "sinx + cos2x", "xy + 2abc", "x(x+1) = 6", "2x(x-1)"]:
            with self.subTest(q=q):
                self.assertNotIn("error", answer(q))
        self.assertEqual(str(parse_math("xy + 2abc")), "2*a*b*c + x*y")

    def test_modular_arithmetic(self):
        cases = {"17^100 mod 13": "9", "2^(10^18) mod 7": "2", "3^-1 mod 11": "4", "inverse de 3 modulo 11": "4",
                 "-7 mod 3": "2", "phi(36)": "12", "totient(10)": "4"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)
        _, p = pods("inverse de 4 modulo 8")
        self.assertIn("pas inversible", texts(p["Résultat"]))

    def test_congruences(self):
        cases = {"résoudre x^2 ≡ 2 mod 7": "x ≡ 3 (mod 7) | x ≡ 4 (mod 7)",
                 "3x ≡ 4 (mod 7)": "x ≡ 6 (mod 7)",
                 "x ≡ 2 mod 3, x ≡ 3 mod 5": "x ≡ 8 (mod 15)",
                 "x ≡ 1 mod 1000003, x ≡ 2 mod 999983": "x ≡ 649990949968 (mod 999985999949)",
                 "x^2 ≡ 3 mod 7": "Aucune solution."}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Solutions"]), expected)
        self.assertIn("module", answer("x^3 ≡ 2")["error"])

    def test_equations_in_integers(self):
        _, p = pods("résoudre 3x + 5y = 1 en entiers")
        self.assertEqual(texts(p["Solutions entières"]), "x = 5*k + 2, y = -3*k - 1")
        self.assertEqual(p["Solutions entières"]["items"][0]["caption"], "k ∈ ℤ")
        _, p = pods("x^2 + y^2 = 25 in integers")
        self.assertEqual(len(p["Solutions entières"]["items"]), 12)
        _, p = pods("2x + 4y = 1 en entiers")
        self.assertEqual(texts(p["Solutions entières"]), "Aucune solution entière.")

    def test_recurrences(self):
        cases = {"suite u(n+1) = 2u(n) + 1, u(0) = 0": ("u(n) = 2^n - 1", "0, 1, 3, 7, 15"),
                 "u(n+2) = u(n+1) + u(n), u(0) = 0, u(1) = 1": (None, "0, 1, 1, 2, 3, 5, 8, 13"),
                 "u_{n+1} = 3u_n, u_0 = 2": ("u(n) = 2*3^n", "2, 6, 18, 54"),
                 "a(n) = a(n-1) + 2, a(1) = 5": ("a(n) = 2*n + 3", "5, 7, 9, 11"),
                 "u(n+1) = u(n)^2 + 1, u(0) = 1": (None, "1, 2, 5, 26, 677")}
        for q, (closed, first) in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                if closed:
                    self.assertEqual(texts(p["Solution"]), closed)
                self.assertTrue(texts(p["Premiers termes"]).startswith(first))
        _, p = pods("u(n+1) = 2u(n) + 1")
        self.assertEqual(texts(p["Solution générale"]), "u(n) = 2^n*C0 - 1")

    def test_results_are_not_shown_as_the_input(self):
        out, p = pods("[[1,2],[3,4]] * [[0,1],[1,0]]")
        self.assertEqual(texts(p["Résultat"]), "[[2, 1], [4, 3]]")
        self.assertIn(r"\begin{matrix}1 & 2", p["Interprétation"]["items"][0]["latex"])
        _, p = pods("pgcd(12, 18, 30)")
        self.assertEqual(texts(p["Résultat"]), "6")


class CommandTests(unittest.TestCase):
    """Vectors, statistics, distributions, counting, transforms, studying a function, curves, decompositions."""

    def test_vectors(self):
        cases = {"produit scalaire de (1,2,3) et (4,5,6)": "32", "(1,2,3) × (4,5,6)": "(-3, 6, -3)",
                 "cross product of (1,0,0) and (0,1,0)": "(0, 0, 1)", "(1, 0) · (1, 1)": "1"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)
        _, p = pods("norme de (3, 4)")
        self.assertEqual(texts(p["Norme"]), "‖v‖ = 5")
        self.assertEqual(texts(p["Vecteur unitaire"]), "(3/5, 4/5)")
        _, p = pods("angle entre (1,0,0) et (1,1,0)")
        self.assertIn("θ = pi/4", texts(p["Angle entre les vecteurs"]))
        self.assertIn("error", answer("produit vectoriel de (1,2,3,4) et (1,0,0,0)"))

    def test_statistics(self):
        _, p = pods("écart type de 2, 4, 4, 4, 5, 5, 7, 9")
        self.assertEqual(p["Résultat"]["items"][0]["text"], "écart type = 2")
        stats = texts(p["Statistiques"])
        for part in ("moyenne = 5", "médiane = 9/2", "mode = 4", "variance = 4", "variance (échantillon) = 32/7"):
            self.assertIn(part, stats)
        _, p = pods("statistiques de {1.5, 2.5, 10}")
        self.assertIn("moyenne ≈ 4.666666667", texts(p["Statistiques"]))
        self.assertIn("médiane = 2.5", texts(p["Statistiques"]))

    def test_distributions(self):
        cases = {"P(X = 3) pour X ~ B(10, 0.5)": "P(X = 3) = 15/128",
                 "X ~ U(0, 10), P(2 <= X <= 5)": "P(2 <= X <= 5) = 3/10",
                 "X ~ Exp(2), P(X > 1)": "P(X > 1) = exp(-2) ≈ 0.135335283237",
                 "loi de Poisson de paramètre 3, P(X >= 2)": "P(X >= 2) = 1 - 4*exp(-3) ≈ 0.800851726529"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Probabilité"]), expected)
        _, p = pods("loi normale P(X < 1.96)")
        self.assertIn("≈ 0.975002104852", texts(p["Probabilité"]))
        _, p = pods("X ~ N(100, 15)")
        self.assertEqual(texts(p["Espérance et variance"]), "E(X) = 100 | V(X) = 225 | σ(X) = 15")
        self.assertEqual(p["Loi de probabilité"]["plot"]["type"], "line")
        self.assertIn("error", answer("X ~ B(10, 2)"))
        # « exp( » or « P(x) » must not be taken for a distribution
        self.assertNotIn("Probabilité", pods("fourier exp(-abs(x))")[1])

    def test_counting(self):
        for q in ("C(10,3)", "10 choose 3", "3 parmi 10", "combinaisons de 3 parmi 10"):
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), "120")
        for q, expected in {"arrangements de 3 parmi 10": "720", "nombre de permutations de 5 éléments": "120",
                            "anagrammes de « ananas »": "60"}.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)

    def test_transforms(self):
        cases = {"transformée de Laplace de t^2 e^t": "2/(s - 1)^3",
                 "transformée de Laplace inverse de 1/(s^2+1)": "sin(t)",
                 "transformée de Fourier de exp(-x^2)": "sqrt(pi)*exp(-pi^2*k^2)",
                 # SymPy alone gives pi*exp(-2*pi*k), wrong for k < 0
                 "fourier transform of 1/(1+x^2)": "pi*exp(-2*pi*Abs(k))"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(p["Résultat"]["items"][0]["text"], expected)
        _, p = pods("laplace e^(-2t) cos(t)")
        self.assertEqual(texts(p["Résultat"]), "(s + 2)/((s + 2)^2 + 1) | Re(s) > -2")

    def test_studying_a_function(self):
        cases = {"tangente à x^2 en x = 1": ("Résultat", "y = 2*x - 1"),
                 "tangent line to y = ln(x) at x = 1": ("Résultat", "y = x - 1"),
                 "tangente à sqrt(x) en 0": ("Résultat", "La fonction n'est pas dérivable en ce point."),
                 "points d'inflexion de x^3 - 3x": ("Points d'inflexion", "(0, 0)"),
                 "inflection points of x^4": ("Points d'inflexion", "Aucun point d'inflexion."),
                 "points d'inflexion de sin(x)": ("Points d'inflexion", "x = pi*n"),
                 "asymptotes de (x^2+1)/(x-1)": ("Asymptotes", "x = 1 | y = x + 1 (x → ±∞)"),
                 "asymptotes de e^x": ("Asymptotes", "y = 0 (x → -∞)"),
                 "domaine de sqrt(4 - x^2)": ("Domaine", "x ∈ [-2, 2] | -2 ≤ x ≤ 2"),
                 "image de x^2 + 1": ("Image", "y ∈ [1, ∞) | 1 ≤ y"),
                 "longueur d'arc de cosh(x) de 0 à 1": ("Longueur d'arc", "L = sinh(1) ≈ 1.17520119364")}
        for q, (title, expected) in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p[title]), expected)

    def test_periodic_solutions(self):
        _, p = pods("sin(x) = 0")
        self.assertEqual(texts(p["Solution générale réelle"]), "x = pi*n")
        _, p = pods("sin(x) = 1/2")
        self.assertEqual(texts(p["Solution générale réelle"]), "x = 2*pi*n + 5*pi/6 | x = 2*pi*n + pi/6")

    def test_algebra_commands(self):
        cases = {"division de x^3 - 2x + 1 par x - 1": ("Quotient", "x^2 + x - 1"),
                 "divide x^4 + 1 by x^2 + 1": ("Reste", "2"),
                 "division euclidienne de -17 par 5": ("Résultat", "-17 = 5 × (-4) + 3"),
                 "forme canonique de 2x^2 - 4x + 1": ("Forme canonique", "2*(x - 1)^2 - 1"),
                 "complete the square x^2 + 6x + 5": ("Sommet", "(-3, -4)"),
                 "réciproque de 2x + 3": ("Fonction réciproque", "f^-1(x) = x/2 - 3/2"),
                 "inverse de (x+1)/(x-2)": ("Fonction réciproque", "f^-1(x) = (2*x + 1)/(x - 1)")}
        for q, (title, expected) in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p[title]), expected)

    def test_curves(self):
        _, p = pods("courbe paramétrée (cos t, sin 2t)")
        plot = p["Tracé"]["plot"]
        self.assertEqual(plot["type"], "curve")
        self.assertAlmostEqual(plot["curves"][0]["x"][0], 1.0)
        _, p = pods("tracer r = θ pour θ de 0 à 4pi")
        self.assertEqual(p["Tracé"]["plot"]["type"], "curve")
        self.assertIn(r"4 \pi", p["Interprétation"]["items"][0]["latex"])

    def test_matrix_decompositions(self):
        _, p = pods("décomposition LU de [[1,2],[3,4]]")
        self.assertEqual(texts(p["Décomposition LU"]), "L = [[1, 0], [3, 1]], U = [[1, 2], [0, -2]]")
        _, p = pods("valeurs singulières de [[1,2],[2,1]]")
        self.assertEqual(p["Décomposition en valeurs singulières"]["items"][0]["text"], "σ1 = 3, σ2 = 1")
        self.assertIn("Σ = [[3, 0], [0, 1]]", texts(p["Décomposition en valeurs singulières"]))
        _, p = pods("forme de Jordan de [[1,1],[0,1]]")
        self.assertIn("J = [[1, 1], [0, 1]]", texts(p["Forme de Jordan"]))
        # a decomposition is shown only when asked for
        self.assertNotIn("Décomposition LU", pods("[[1,2],[3,4]]")[1])

    def test_complex_forms(self):
        _, p = pods("forme polaire de 1 - i")
        polar = texts(p["Forme polaire"])
        self.assertIn("sqrt(2) e^(-i pi/4)", polar)
        self.assertIn("sqrt(2) (cos(-pi/4) + i sin(-pi/4))", polar)
        _, p = pods("forme trigonométrique de -2")
        self.assertIn("2 e^(i pi)", texts(p["Forme polaire"]))
        # « polar form » is not a polar curve
        self.assertNotIn("Tracé", pods("polar form of 1+i")[1])

    def test_number_extras(self):
        cases = {"nombres premiers entre 10 and 30": "11, 13, 17, 19, 23, 29 | 6 nombres premiers.",
                 "nombres premiers entre 24 et 28": "Aucun nombre premier dans cet intervalle.",
                 "racine cubique de -27": "-3", "30 % de 250": "75", "12,5 % de 64": "8", "division de 7.5 par 2": "3.75"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)


class StepTests(unittest.TestCase):
    def test_derivative_product_rule(self):
        _, t = steps_text("dérivée de x^2 sin x", "Dérivée")
        self.assertIn("Règle du produit", t)
        self.assertIn("Règle de la puissance", t)

    def test_chain_rule(self):
        _, t = steps_text("d/dx ln(x^2 + 1)", "Dérivée")
        self.assertIn("fonction composée", t)

    def test_integration_by_parts(self):
        _, t = steps_text("intégrale de x e^x dx", "Résultat")
        self.assertIn("par parties", t)
        self.assertIn("+ C", t)

    def test_substitution_and_definite(self):
        _, t = steps_text("integrate x e^(x^2) from 0 to 1", "Résultat")
        self.assertIn("Changement de variable", t)
        self.assertIn("Théorème fondamental", t)

    def test_quadratic(self):
        _, t = steps_text("x^2 - 5x + 6 = 0", "Solutions")
        self.assertIn("discriminant", t)
        self.assertIn(r"\Delta = \left(-5\right)^2 - 4 \cdot 1 \cdot 6 = 1", t)

    def test_cubic_rational_root(self):
        _, t = steps_text("résoudre x^3 - 6x^2 + 11x - 6 = 0", "Solutions")
        self.assertIn("racine évidente", t)

    def test_isolation(self):
        _, t = steps_text("2e^(3x) - 1 = 5", "Solutions")
        self.assertIn(r"On applique \(\ln\)", t)

    def test_square_root_extraneous(self):
        _, t = steps_text("sqrt(x + 3) = x + 1", "Solutions")
        self.assertIn("solution parasite", t)

    def test_gauss(self):
        _, t = steps_text("x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2", "Solutions")
        self.assertIn("Gauss-Jordan", t)
        self.assertIn("z = 3", t)

    def test_limit_lhopital(self):
        _, t = steps_text("lim sin(x)/x as x->0", "Limite")
        self.assertIn("L'Hôpital", t)

    def test_determinant_and_factorisation(self):
        _, t = steps_text("det [[1,2,3],[0,1,4],[5,6,0]]", "Déterminant")
        self.assertIn("première ligne", t)
        _, t = steps_text("360", "Décomposition en facteurs premiers")
        self.assertIn(r"360 = 2 \times 180", t)

    def test_steps_request_flag(self):
        out, _ = steps_text("dérivée de x^3 étape par étape", "Dérivée")
        self.assertTrue(out.get("show_steps"))
        out, _ = steps_text("étapes : résoudre x^2 = 9", "Solutions")
        self.assertTrue(out.get("show_steps"))


class NumberWordsTests(unittest.TestCase):
    def test_french_words(self):
        self.assertEqual(french_words(71), "soixante-et-onze")
        self.assertEqual(french_words(80), "quatre-vingts")
        self.assertEqual(french_words(200), "deux-cents")
        self.assertEqual(french_words(1984), "mille-neuf-cent-quatre-vingt-quatre")

    def test_roman(self):
        self.assertEqual(roman(1994), "MCMXCIV")



class AdvancedTests(unittest.TestCase):
    """Several variables, Fourier series, numerics, systems, 3D, logic, sets, regression, dice, bases, words."""

    def test_several_variables(self):
        _, p = pods("gradient de x^2 y au point (1, 2)")
        self.assertIn("(2*x*y, x^2)", texts(p["Gradient"]))
        self.assertIn("(4, 1)", texts(p["Au point (1, 2)"]))
        _, p = pods("points critiques de x^3 - 3x + y^2")
        found = texts(p["Points critiques"])
        self.assertIn("(-1, 0)", found)
        self.assertIn("(1, 0)", found)
        _, p = pods("dérivée implicite de x^2 + y^2 = 25")
        self.assertIn("-x/y", texts(p["Dérivée"]))
        _, p = pods("intégrale double de x y dx dy, x de 0 à 1, y de 0 à 2")
        self.assertTrue(texts(p["Résultat"]).endswith("= 1"))

    def test_limits_in_two_variables(self):
        _, p = pods("limite de x y/(x^2+y^2) quand (x,y) -> (0,0)")
        self.assertIn("n'existe pas", texts(p["Limite"]))
        _, p = pods("limite de x^2 y/(x^2+y^2) quand (x,y) -> (0,0)")
        self.assertIn("= 0", texts(p["Limite"]))

    def test_fourier_series(self):
        _, p = pods("série de Fourier de x sur [-pi, pi]")
        self.assertIn("b_n = -2*(-1)^n/n", texts(p["Coefficients"]))
        _, p = pods("fourier series of x^2")
        self.assertIn("a_n = 4*(-1)^n/n^2", texts(p["Coefficients"]))

    def test_numerical_requests(self):
        _, p = pods("intégrale de 1/x de 1 à 2 numériquement")
        self.assertIn("0.693147", texts(p["Approximation numérique"]))
        _, p = pods("y' = x + y, y(0) = 1 numérique de 0 à 1")
        self.assertIn("y(0.2) ≈ 1.24280", texts(p["Valeurs"]))      # exact: 2e^0.2 − 1.2
        self.assertEqual(p["Solution numérique"]["plot"]["type"], "line")

    def test_systems_of_odes(self):
        _, p = pods("x' = -y, y' = x, x(0) = 1, y(0) = 0")
        self.assertEqual(texts(p["Solution"]), "x = cos(t) | y = sin(t)")
        self.assertIn("centre", texts(p["Point d'équilibre"]))
        self.assertEqual(p["Portrait de phase"]["plot"]["type"], "curve")
        _, p = pods("dx/dt = 3x - 4y, dy/dt = 4x - 7y")
        self.assertIn("col", texts(p["Point d'équilibre"]))
        _, p = pods("x' = y, y' = -sin(x), x(0) = 1, y(0) = 0")
        self.assertIn("non linéaire", texts(p["Solution"]))

    def test_surface_plot(self):
        _, p = pods("tracer x^2 - y^2 en 3D")
        plot = p["Surface 3D"]["plot"]
        self.assertEqual(plot["type"], "surface")
        self.assertEqual(len(plot["z"]), len(plot["x"]) * len(plot["y"]))
        out = answer("tracer x^2 en 3D")
        self.assertIn("deux variables", out["error"])

    def test_logic(self):
        _, p = pods("(p => q) <=> (non q => non p)")
        self.assertIn("Tautologie", texts(p["Nature"]))
        _, p = pods("simplifier (a and b) or (a and not b)")
        self.assertEqual(texts(p["Forme simplifiée"]), "a")
        _, p = pods("forme normale conjonctive de (p ∧ q) ∨ r")
        self.assertEqual(texts(p["Forme normale conjonctive"]), "(p ∨ r) ∧ (q ∨ r)")
        _, p = pods("table de vérité de p xor q")
        self.assertIn("V V | F", texts(p["Table de vérité"]))

    def test_sets(self):
        cases = {"{1, 2, 3} ∪ {3, 4}": "{1, 2, 3, 4}", "[0, 2] ∩ [1, 3]": "[1, 2]", "{1,2,3,4} \\ {2,4}": "{1, 3}",
                 "ℝ \\ {0}": "(-∞, 0) ∪ (0, ∞)", "{1} ∩ {2}": "∅"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)
        _, p = pods("{1, 2} ⊂ {1, 2, 3}")
        self.assertEqual(texts(p["Résultat"]), "Vrai")
        _, p = pods("2 ∈ [0, 1]")
        self.assertEqual(texts(p["Résultat"]), "Faux")
        _, p = pods("ensemble des parties de {1, 2}")
        self.assertEqual(texts(p["Ensemble des parties"]), "{∅, {1}, {2}, {1, 2}}")

    def test_solving_in_an_interval(self):
        _, p = pods("résoudre sin x = 0 sur [0, 2pi]")
        self.assertEqual(texts(p["Nombre de solutions"]), "3")
        _, p = pods("résoudre cos(x) = x sur [0, 2]")
        self.assertIn("0.7390851332", texts(p["Solutions sur l'intervalle"]))
        _, p = pods("plot sin(x) in [0, 2pi]")
        self.assertEqual(p["Tracé"]["plot"]["xrange"][1], 6.283185307179586)

    def test_regression(self):
        _, p = pods("régression linéaire de (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)")
        self.assertEqual(texts(p["Droite de régression"]), "y = 4*x/5 + 9/5")
        self.assertIn("R² = 8/11", texts(p["Qualité de l'ajustement"]))
        _, p = pods("régression quadratique de (0,1),(1,0),(2,1),(3,4)")
        self.assertIn("x^2 - 2*x + 1", texts(p["Modèle"]))

    def test_dice(self):
        cases = {"somme de deux dés égale à 7": "P = 1/6", "probability that the sum of 3 dice is at least 15": "P = 5/54",
                 "au moins un six en 4 lancers": "P = 671/1296"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertTrue(texts(p["Probabilité"]).startswith(expected))

    def test_bases_and_repeating_decimals(self):
        cases = {"convertir 255 en base 16": "FF (base 16)", "1010 en base 2 vers base 10": "10 (base 10)",
                 "0x1F to binary": "11111 (base 2)", "777 base 8": "511 (base 10)"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertEqual(texts(p["Résultat"]), expected)
        cases = {"0.333...": "1/3", "0.1666...": "1/6", "1.2(34)": "611/495", "0.142857142857...": "1/7",
                 "0.999...": "1"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                _, p = pods(q)
                self.assertTrue(texts(p["Fraction"]).endswith("= " + expected))

    def test_commands_written_after_the_expression(self):
        _, p = pods("sqrt(8) simplifié")
        self.assertEqual(texts(p["Forme simplifiée"]), "2*sqrt(2)")
        _, p = pods("x^2 - 1 factorisé")
        self.assertEqual(texts(p["Forme factorisée"]), "(x - 1)*(x + 1)")

    def test_units_in_words(self):
        _, p = pods("5 pieds 10 pouces en cm")
        self.assertIn("177.8 cm", texts(p["Résultat"]))
        _, p = pods("how many seconds in a day")
        self.assertEqual(texts(p["Résultat"]), "86400 s")
        _, p = pods("masse du proton")
        self.assertIn("1.67262192369 × 10^-27 kg", texts(p["Valeur"]))
        _, p = pods("énergie d'un photon de 500 nm")
        self.assertIn("2.47968 eV", texts(p["Énergie"]))

    def test_geometry(self):
        _, p = pods("volume d'une sphère de rayon 2 cm")
        self.assertIn("32*pi/3", texts(p["Résultat"]))
        self.assertIn("cm³", texts(p["Résultat"]))
        _, p = pods("aire d'un rectangle de 3 par 4")
        self.assertEqual(texts(p["Résultat"]), "A = 12")
        _, p = pods("périmètre d'un cercle")
        self.assertEqual(texts(p["Formule"]), "P = 2*pi*r")

    def test_dates(self):
        _, p = pods("quel jour de la semaine était le 14 juillet 1789")
        self.assertTrue(texts(p["Résultat"]).startswith("mardi 14 juillet 1789"))
        _, p = pods("nombre de jours entre le 1er janvier 2026 et le 25 décembre 2026")
        self.assertEqual(texts(p["Durée"]), "358 jours")
        out = answer("date dans 100 jours")
        self.assertTrue(out.get("volatile"))           # relative to today: never cached

class EverydayTests(unittest.TestCase):
    """Percentages, rounding, numerals, angles, finance and chemistry."""

    def test_percentages_and_rounding(self):
        self.assertEqual(texts(pods("15 % de 80")[1]["Résultat"]), "12")
        self.assertIn("= 60", texts(pods("augmentation de 20 % de 50")[1]["Valeur après augmentation"]))
        cases = {"arrondir 3.14159 à 2 décimales": "3.14", "arrondir 2.5 à l'unité": "3",
                 "arrondir 1234.5678 à la centaine": "1200", "arrondir 0.0012345 à 3 chiffres significatifs": "0.00123"}
        for q, expected in cases.items():
            with self.subTest(q=q):
                self.assertEqual(texts(pods(q)[1]["Valeur arrondie"]), expected)

    def test_numerals_fractions_angles(self):
        self.assertEqual(texts(pods("MMXXVI")[1]["Valeur"]), "2026")
        self.assertEqual(texts(pods("convertir 0.75 en fraction")[1]["Fraction irréductible"]), "3/4")
        self.assertIn("pi/4 rad", texts(pods("convertir 45 degrés en radians")[1]["Résultat"]))
        self.assertIn("= 60°", texts(pods("pi/3 rad en degrés")[1]["Résultat"]))
        self.assertEqual(texts(pods("i^i")[1]["Résultat"]), "exp(-pi/2)")

    def test_finance(self):
        _, p = pods("intérêts composés 1000 € à 5 % pendant 10 ans")
        self.assertEqual(texts(p["Valeur acquise"]), "A ≈ 1\u202f628,89")        # 1000 × 1.05^10
        _, p = pods("mensualité d'un prêt de 200000 à 3 % sur 20 ans")
        self.assertEqual(texts(p["Mensualité"]), "M ≈ 1\u202f109,20")
        out = answer("monthly payment on a 200000 loan at 3% for 30 years", "en")
        self.assertIn("M ≈ 843.21", [i.get("text") for p in out["pods"] for i in p["items"]])

    def test_chemistry(self):
        self.assertEqual(texts(pods("masse molaire de H2O")[1]["Masse molaire"]), "M ≈ 18.015 g/mol")
        self.assertIn("249.677", texts(pods("masse molaire de CuSO4·5H2O")[1]["Masse molaire"]))
        self.assertEqual(texts(pods("équilibrer C6H12O6 + O2 -> CO2 + H2O")[1]["Équation équilibrée"]),
                         "C6H12O6 + 6 O2 → 6 CO2 + 6 H2O")
        self.assertEqual(texts(pods("équilibrer KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2")[1]["Équation équilibrée"]),
                         "2 KMnO4 + 16 HCl → 2 KCl + 2 MnCl2 + 8 H2O + 5 Cl2")
        self.assertIn("36.03", texts(pods("masse de 2 mol d'eau")[1]["Masse"]))


class AnalysisAndGeometryTests(unittest.TestCase):
    def test_optimisation_and_areas(self):
        self.assertIn("exp(-1)", texts(pods("maximum de x e^(-x)")[1]["Maximum global"]))
        _, p = pods("maximiser x y sous la contrainte x + y = 10")
        self.assertIn("(5, 5), f = 25", texts(p["Points candidats"]))
        self.assertEqual(texts(pods("aire entre x^2 et x de 0 à 1")[1]["Aire"]), "A = 1/6")
        self.assertIn("8*pi", texts(pods("volume de révolution de sqrt(x) de 0 à 4")[1]["Volume"]))
        self.assertIn("2/pi", texts(pods("valeur moyenne de sin(x) sur [0, pi]")[1]["Valeur moyenne"]))

    def test_series_and_derivatives(self):
        self.assertIn("-x^3/6", texts(pods("équivalent de sin(x) - x en 0")[1]["Équivalent"]))
        verdicts = {"la série 1/n converge-t-elle": "diverge", "la série 1/n^2 converge-t-elle": "converge",
                    "la série (-1)^n/n converge-t-elle": "converge", "la série 2^n/n! converge-t-elle": "converge",
                    "la série (-1)^n converge-t-elle": "diverge"}
        for q, v in verdicts.items():
            with self.subTest(q=q):
                self.assertTrue(texts(pods(q)[1]["Nature"]).startswith("La série " + v))
        _, p = pods("rayon de convergence de sum x^n/n")
        self.assertEqual(texts(p["Rayon de convergence"]).split(" | ")[0], "R = 1")
        self.assertTrue(texts(p["Intervalle de convergence"]).startswith("I = [-1, 1["))
        self.assertIn("2^n*exp(2*x)", texts(pods("dérivée n-ième de e^(2x)")[1]["Dérivée n-ième"]))

    def test_numerical_methods(self):
        self.assertIn("1.25992104989487", texts(pods("méthode de Newton pour x^3 - 2 = 0")[1]["Racine approchée"]))
        _, p = pods("intégrale de x^2 de 0 à 1 par la méthode des trapèzes")
        self.assertEqual(texts(p["Approximation"]), "≈ 0.335")                  # h = 1/10, exact value 1/3
        self.assertEqual(texts(pods("discriminant de x^2 + x + 1")[1]["Discriminant"]), "Δ = -3")

    def test_transforms(self):
        self.assertEqual(texts(pods("linéariser cos(x)^3")[1]["Forme linéarisée"]), "3*cos(x)/4 + cos(3*x)/4")
        _, p = pods("simplifier (x^3 - 8)/(x - 2)")
        self.assertEqual(texts(p["Forme simplifiée"]), "x^2 + 2*x + 4")
        self.assertEqual(texts(p["Domaine de validité"]), "x ≠ 2")
        self.assertEqual(len(texts(pods("pi à 100 décimales")[1]["Approximation à 100 décimales"]).split(".")[1]), 100)
        self.assertEqual(texts(pods("lim x->0+ 1/x")[1]["Limite"]).split(" = ")[-1], "oo")
        self.assertEqual(texts(pods("lim x->0- 1/x")[1]["Limite"]).split(" = ")[-1], "-oo")
        self.assertEqual(texts(pods("ppcm de 4, 6 et 10")[1]["Résultat"]), "60")
        self.assertEqual(texts(pods("trace de [[1,2],[3,4]]")[1]["Trace"]), "5")
        self.assertEqual(str(parse_math("sin x cos x")), "sin(x)*cos(x)")

    def test_geometry_and_matrices(self):
        self.assertEqual(texts(pods("distance entre (1,2) et (4,6)")[1]["Distance"]), "d = 5")
        self.assertEqual(texts(pods("aire du triangle (0,0), (4,0), (0,3)")[1]["Aire"]), "A = 6")
        self.assertEqual(texts(pods("équation de la droite passant par (1,2) et (3,4)")[1]["Équation réduite"]), "y = x + 1")
        self.assertEqual(texts(pods("intersection de y = 2x + 1 et y = -x + 4")[1]["Points d'intersection"]), "(1, 3)")
        self.assertIn("1/2", texts(pods("cercle passant par (0,0), (1,0), (0,1)")[1]["Centre et rayon"]))
        self.assertEqual(texts(pods("résoudre [[1,2],[3,4]] X = [5,6]")[1]["Solution"]), "X = [[-4], [9/2]]")
        self.assertIn("w1 = -1/2 + sqrt(3)*I/2", texts(pods("racines cubiques de 1")[1]["Racines"]))

    def test_statistics(self):
        _, p = pods("quartiles de 1, 2, 3, 4, 5, 6, 7, 8")
        self.assertEqual(texts(p["Quartiles"]), "Q1 = 5/2 | médiane = 9/2 | Q3 = 13/2")
        self.assertIn("5/16", texts(pods("probabilité d'obtenir 3 piles sur 5 lancers")[1]["Probabilité"]))
        _, p = pods("intervalle de confiance à 95 % moyenne 10 écart type 2 n = 25")
        self.assertEqual(texts(p["Intervalle de confiance"]), "[9.17444, 10.8256]")   # Student, 24 d.o.f.
        _, p = pods("covariance de (1,2,3) et (2,4,7)")
        self.assertEqual(texts(p["Covariance"]), "covariance = 5/3 | covariance (échantillon) = 5/2")
        self.assertEqual(texts(pods("nombre de façons de choisir 3 parmi 10")[1]["Résultat"]), "120")

    def test_new_steps(self):
        self.assertIn("binôme", steps_text("développer (x+1)^3", "Forme développée")[1])
        self.assertIn("racines du trinôme", steps_text("factoriser x^2 - 5x + 6", "Forme factorisée")[1])
        self.assertIn("Dérivée partielle", steps_text("gradient de x^2 y", "Gradient")[1])
        self.assertIn("Polynôme caractéristique", steps_text("x' = y, y' = -x", "Solution générale")[1])

if __name__ == "__main__":
    unittest.main()
