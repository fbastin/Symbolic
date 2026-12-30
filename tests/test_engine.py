"""End-to-end tests of the query engine (run: python3 -m unittest -v)."""

import pathlib
import re
import sys
import unittest

import sympy as sp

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
        # Python reads identifiers in NFKC: fullwidth or other-script letters after a dot are attributes too
        for bad in ["2 .ｃｏｎｊｕｇａｔｅ", "ｘ .ｆｕｎｃ", "x .α", "1 .ｒｅａｌ"]:
            for raw in (False, True):
                with self.subTest(bad=bad, raw=raw):
                    with self.assertRaises(ParseError):
                        parse_math(bad, raw=raw)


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
        out = answer("9^9^9^9^9")          # 9^9^9^9 is answered from logarithms; one more level is out of reach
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
        self.assertIn("2 e^(i pi)", texts(p["Forme trigonométrique"]))     # the requested form comes first, under its name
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
        out, p = pods("x = [1, 2, 3, 4], y = [2, 4, 5, 8]")          # the data alone: a linear fit
        self.assertEqual(texts(p["Droite de régression"]), "y = 19*x/10")
        self.assertIn("Les équations matricielles", pods("x = [1, 2], y = [2, 4, 6]")[0]["error"])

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

class FifthRoundTests(unittest.TestCase):
    def test_function_definitions(self):
        self.assertEqual(texts(pods("f(x) = x^2 + 1, f(3)")[1]["Résultat"]), "f(3) = 10")
        self.assertEqual(texts(pods("u(n) = 3n + 2, u(10)")[1]["Résultat"]), "u(10) = 32")
        self.assertEqual(texts(pods("f(x) = x^3 - 2x, f'(2)")[1]["Résultat"]), "f'(2) = 10")
        self.assertIn("x*(2*log(x) + 1)", texts(pods("f(x) = x^2 ln(x), f'(x)")[1]["Dérivée"]))
        self.assertEqual(texts(pods("f(x) = x^2, g(x) = x + 1, f(g(2))")[1]["Résultat"]), "f(g(2)) = 9")
        self.assertIn("(f∘g)(x) = (x + 1)^2", texts(pods("composée de f(x) = x^2 et g(x) = x + 1")[1]["Composées"]))
        self.assertEqual(texts(pods("u_n = 2^n, u_10")[1]["Résultat"]), "u(10) = 1024")

    def test_wrong_answers_fixed(self):
        self.assertEqual(texts(pods("résoudre |x - 2| = 3")[1]["Solutions"]), "x = -1 | x = 5")
        self.assertIn("sign(x)", texts(pods("dérivée de |x|")[1]["Dérivée"]))
        self.assertEqual(texts(pods("développer cos(a + b)")[1]["Forme développée"]), "-sin(a)*sin(b) + cos(a)*cos(b)")
        self.assertTrue(texts(pods("résoudre (x-1)/(x+2) >= 0")[1]["Solution"]).startswith("x ∈ (-∞, -2) ∪ [1, ∞)"))
        self.assertIn("log(2)/log(3/2)", texts(pods("résoudre 2^(x+1) = 3^x")[1]["Solutions"]))
        self.assertEqual(texts(pods("y'' - 3y' + 2y = 0")[1]["Solution générale"]), "y(x) = C1*exp(x) + C2*exp(2*x)")
        self.assertIn("log10(1000) = 3", texts(pods("log(1000)")[1]["Logarithme décimal"]))
        out, p = pods("(2+3i)(4-i)")
        self.assertEqual(texts(p["Résultat"]), "11 + 10*I")
        self.assertNotIn("Approximation décimale", p)
        self.assertEqual(texts(pods("résoudre x^2 - 2x + 5 = 0")[1]["Solutions"]), "x = 1 - 2*I | x = 1 + 2*I")
        self.assertEqual(texts(pods("1234 en lettres")[1]["En toutes lettres"]), "mille-deux-cent-trente-quatre | mille deux cent trente-quatre")
        self.assertEqual(texts(pods("log base 2 de 64")[1]["Résultat"]), "6")
        self.assertIn("ε_0 =", texts(pods("permittivité du vide")[1]["Valeur"]))

    def test_phrasings(self):
        self.assertEqual(texts(pods("intégrale de 1/x^2 de 1 à l'infini")[1]["Résultat"]).split(" = ")[-1], "1")
        self.assertIn("8/3", texts(pods("aire sous la courbe de x^2 entre 0 et 2")[1]["Résultat"]))
        self.assertIn("= 1", texts(pods("limite de la suite n/(n+1)")[1]["Limite"]))
        self.assertIn("5050", texts(pods("somme des 100 premiers entiers")[1]["Résultat"]))
        self.assertIn("5050", texts(answer_pods("sum of i from 1 to 100", "en")["Result"]))
        self.assertEqual(texts(pods("isoler y dans 2x + 3y = 6")[1]["Solutions"]), "y = 2 - 2*x/3")
        self.assertEqual(texts(pods("rationaliser 1/(1 + sqrt(2))")[1]["Dénominateur rationnel"]), "-1 + sqrt(2)")
        self.assertTrue(texts(pods("résoudre sin(x) > 1/2 sur [0, 2pi]")[1]["Solution"]).startswith("x ∈ (pi/6, 5*pi/6)"))
        self.assertIn("391", texts(pods("combien font 17 fois 23")[1]["Résultat"]))
        self.assertEqual(texts(pods("2/3 de 90")[1]["Résultat"]), "60")
        self.assertTrue(texts(pods("racine de 2 avec 50 décimales")[1]["Approximation à 50 décimales"]).endswith("37695"))
        self.assertEqual(texts(answer_pods("convert 1010 binary to decimal", "en")["Result"]), "10 (base 10)")
        self.assertEqual(texts(answer_pods("how many ways to arrange the letters of MISSISSIPPI", "en")["Result"]), "34650")
        self.assertIn("C1*exp(-k*t)", texts(pods("dy/dt = -k y")[1]["Solution générale"]))
        self.assertIn("1/(C1*exp(-x) + 1)", texts(pods("équation logistique y' = y(1 - y)")[1]["Solution générale"]))

    def test_units_and_numbers(self):
        self.assertEqual(texts(pods("1 To en Go")[1]["Résultat"]), "1000 Go")
        self.assertEqual(texts(pods("2.5 jours en heures")[1]["Résultat"]), "60 h")
        self.assertEqual(texts(pods("1 cal en J")[1]["Interprétation"]), "1 cal → J")
        self.assertIn("1076.39", texts(pods("100 m² en pieds carrés")[1]["Résultat"]))
        self.assertEqual(texts(pods("3 in to cm")[1]["Résultat"]).split(" | ")[0], "7.62 cm")
        self.assertEqual(texts(pods("nombre de chiffres de 2^1000")[1]["Nombre de chiffres"]), "302")
        self.assertEqual(texts(pods("somme des chiffres de 2^100")[1]["Somme des chiffres"]), "115")
        self.assertEqual(texts(pods("10 premiers nombres premiers")[1]["Résultat"]), "2, 3, 5, 7, 11, 13, 17, 19, 23, 29")
        self.assertEqual(texts(pods("15e nombre de Fibonacci")[1]["Résultat"]), "F(15) = 610")
        self.assertTrue(texts(pods("28 est-il un nombre parfait")[1]["Résultat"]).startswith("Oui"))
        self.assertEqual(texts(pods("notation scientifique de 0.000345")[1]["Notation scientifique"]), "3.45 × 10^-4")
        self.assertTrue(texts(pods("moyenne pondérée de 12 et 15 avec coefficients 2 et 3")[1]["Résultat"]).startswith("69/5"))
        self.assertIn("1 6 15 20 15 6 1", texts(pods("triangle de Pascal jusqu'à la ligne 6")[1]["Triangle de Pascal"]))
        self.assertIn("1.6180339887", texts(pods("nombre d'or")[1]["Valeur"]))
        self.assertIn("0.5772156649", texts(pods("constante d'Euler")[1]["Valeur"]))
        out = answer("hauteur de la tour Eiffel")              # geography is answered (EighthRoundTests), not this
        self.assertIn("données encyclopédiques", out["error"])

    def test_physics(self):
        self.assertEqual(texts(pods("énergie cinétique de 2 kg à 3 m/s")[1]["Énergie cinétique"]), "9 J")
        self.assertEqual(texts(pods("poids d'une masse de 70 kg")[1]["Poids"]), "686.4655 N")
        self.assertEqual(texts(answer_pods("weight of 70 kg on the moon", "en")["Weight"]), "113.4 N")
        self.assertEqual(texts(pods("période d'un pendule de 1 m")[1]["Période"]), "≈ 2.00641 s")
        self.assertEqual(texts(pods("chute libre de 20 m")[1]["Durée de la chute"]), "≈ 2.01962 s")
        self.assertEqual(texts(pods("loi d'Ohm U = 12 V et R = 4 ohms")[1]["Intensité"]), "3 A")
        self.assertEqual(texts(pods("E = mc^2 pour 1 g")[1]["Énergie"]), "≈ 8.98755 × 10^13 J")
        self.assertEqual(texts(pods("force pour accélérer 10 kg à 2 m/s^2")[1]["Force"]), "20 N")
        self.assertEqual(texts(pods("énergie potentielle de 5 kg à 10 m")[1]["Énergie potentielle"]), "490.3325 J")
        self.assertTrue(texts(pods("temps pour parcourir 100 km à 80 km/h")[1]["Durée"]).startswith("1 h 15 min"))
        self.assertEqual(texts(pods("vitesse moyenne 100 m en 9.58 s")[1]["Vitesse moyenne"]), "≈ 10.4384 m/s")

    def test_geometry(self):
        _, p = pods("aire d'un triangle de côtés 3, 4 et 5")
        self.assertEqual(texts(p["Aire"]), "A = 6")
        self.assertIn("C = arccos(0) = 90°", texts(p["Angles"]))
        self.assertIn("rectangle", texts(p["Nature"]))
        self.assertEqual(texts(pods("aire d'un trapèze de bases 3 et 5 et de hauteur 2")[1]["Résultat"]), "A = 8")
        self.assertIn("540°", texts(pods("somme des angles d'un pentagone")[1]["Somme des angles intérieurs"]))
        self.assertEqual(texts(pods("pente de la droite 2x + 3y = 6")[1]["Pente"]), "m = -2/3")
        self.assertEqual(texts(pods("équation du cercle de centre (1,2) et de rayon 3")[1]["Équation"]), "(x - 1)^2 + (y - 2)^2 = 9")
        self.assertEqual(texts(pods("plan passant par (1,0,0), (0,1,0) et (0,0,1)")[1]["Équation cartésienne"]), "x + y + z = 1")
        self.assertEqual(texts(pods("droite perpendiculaire à y = 2x + 1 passant par (1,1)")[1]["Équation"]), "y = 3/2 - x/2")
        self.assertEqual(texts(pods("médiatrice de (0,0) et (2,2)")[1]["Équation"]), "y = 2 - x")
        self.assertEqual(texts(pods("sommet de la parabole y = x^2 - 4x + 3")[1]["Sommet"]), "S(2, -1)")

    def test_analysis_extras(self):
        self.assertTrue(texts(answer_pods("is x^3 an odd function", "en")["Parity"]).startswith("Odd function"))
        _, p = pods("convexité de x^3 - 3x")
        self.assertEqual(texts(p["Convexité"]), "x ∈ (0, ∞) | x ∈ (-∞, 0)")
        self.assertIn("(0, 0)", texts(p["Points d'inflexion"]))
        self.assertEqual(texts(pods("période de sin(3x)")[1]["Période"]), "T = 2*pi/3")
        _, p = pods("2 sin(x) + 3 cos(x) sous la forme R cos(x - phi)")
        self.assertIn("sqrt(13) cos(x - atan(2/3))", texts(p["Résultat"]))
        self.assertIn("Vérification", p)
        _, p = pods("étudier la fonction x e^(-x)")
        self.assertIn("Tableau de variations", p)
        self.assertIn("Convexité", p)
        self.assertIn("|z| = 2", texts(pods("module et argument de 1 + i sqrt(3)")[1]["Module et argument"]))

    def test_statistics_and_matrices(self):
        self.assertEqual(texts(pods("z-score de 130 pour une moyenne de 100 et un écart type de 15")[1]["Score z"]), "z = 2")
        self.assertIn("1/13", texts(pods("probabilité de tirer un as dans un jeu de 52 cartes")[1]["Probabilité"]))
        self.assertIn("763/3888", texts(pods("probabilité d'obtenir au moins 2 six en 5 lancers")[1]["Probabilité"]))
        self.assertIn("13983816", texts(pods("nombre de combinaisons au loto 6 parmi 49")[1]["Nombre de combinaisons"]))
        self.assertIn("3 : 3 (50 %)", texts(pods("fréquences de 1, 2, 2, 3, 3, 3")[1]["Tableau des fréquences"]))
        self.assertEqual(texts(pods("étendue de 3, 8, 1, 9")[1]["Résultat"]), "étendue = 8")
        self.assertIn("cos(1), sin(1)", texts(pods("exponentielle de [[0,1],[-1,0]]")[1]["Exponentielle de la matrice"]))
        self.assertEqual(texts(pods("[[1,2],[3,4]] * (1,1)")[1]["Résultat"]), "[3, 7]")
        self.assertTrue(texts(pods("[[1,2],[2,1]] est-elle symétrique")[1]["Résultat"]).startswith("Oui"))
        self.assertIn("e2 = (sqrt(6)/6, -sqrt(6)/6, sqrt(6)/3)", texts(pods("orthonormaliser (1,1,0), (1,0,1)")[1]["Base orthonormée"]))
        self.assertIn("[[1/2, -sqrt(3)/2], [sqrt(3)/2, 1/2]]", texts(pods("matrice de rotation d'angle pi/3")[1]["Matrice de rotation"]))
        self.assertIn("[[1, n], [0, 1]]", texts(pods("puissance n de [[1,1],[0,1]]")[1]["Résultat"]))

    def test_dates(self):
        self.assertEqual(texts(pods("date de Pâques 2027")[1]["Date"]), "dimanche 28 mars 2027")
        self.assertEqual(texts(pods("date de Pâques 2024")[1]["Date"]), "dimanche 31 mars 2024")
        self.assertTrue(texts(pods("2028 est-elle bissextile")[1]["Résultat"]).startswith("Oui"))
        self.assertTrue(texts(pods("1900 est-elle bissextile")[1]["Résultat"]).startswith("Non"))
        self.assertEqual(texts(pods("combien de jours en février 2028")[1]["Nombre de jours"]), "29")
        self.assertEqual(texts(pods("numéro de semaine du 15 mars 2027")[1]["Semaine ISO"]), "semaine 11 de 2027")
        self.assertEqual(texts(pods("durée entre 8h15 et 17h40")[1]["Durée"]), "9 h 25 min")
        out, p = pods("âge d'une personne née le 3 mars 1990")
        self.assertTrue(out.get("volatile"))
        self.assertIn(" ans, ", texts(p["Âge"]))


class SixthRoundTests(unittest.TestCase):
    def test_ode_steps(self):
        st = steps_text("y' + 2y = 4 étape par étape", "Solution générale")[1]
        self.assertIn("solution constante", st)
        self.assertIn("y_h = C_1 e^{- 2 x}", st)
        st = steps_text("y' + y = x", "Solution générale")[1]
        self.assertIn("Variation de la constante", st)
        st = steps_text("y'' - 3y' + 2y = 0", "Solution générale")[1]
        self.assertIn("deux racines réelles distinctes", st)
        st = steps_text("y'' + 4y = 0, y(0) = 1, y'(0) = 0", "Solution")[1]
        self.assertIn("problème de Cauchy", st)
        st = steps_text("y'' - y = e^x", "Solution générale")[1]
        self.assertIn("on multiplie par", st)
        self.assertIn("variables séparables", steps_text("y' = y^2", "Solution générale")[1])

    def test_inequality_steps(self):
        st = steps_text("-2x + 3 > 7", "Solution")[1]
        self.assertIn("le sens de l'inégalité change", st)
        st = steps_text("(x-1)/(x+2) >= 0", "Solution")[1]
        self.assertIn("Tableau de signes", st)
        self.assertIn("valeur interdite", st)
        self.assertIn("compris entre", steps_text("|x - 1| < 3", "Solution")[1])
        self.assertIn("au-dessus de", steps_text("|2x + 1| > 5", "Solution")[1])

    def test_sum_and_exp_log_steps(self):
        self.assertIn("somme géométrique de raison", steps_text("somme de 1/2^n pour n de 0 à oo", "Résultat")[1])
        self.assertIn("télescopique", steps_text("somme de 1/(n(n+1)) pour n de 1 à oo", "Résultat")[1])
        self.assertIn("sommes usuelles", steps_text("somme de k^2 + k pour k de 1 à n", "Résultat")[1])
        st = steps_text("résoudre e^(2x) + e^x - 6 = 0", "Solutions")[1]
        self.assertIn("X = e^{x}", st)
        self.assertIn("exclue", st)
        st = steps_text("résoudre ln(x) + ln(x - 1) = ln(6)", "Solutions")[1]
        self.assertIn("Conditions d'existence", st)
        self.assertIn("rejetée", st)

    def test_fixed_answers(self):
        self.assertEqual(texts(pods("fonction réciproque de e^(2x) + 1")[1]["Fonction réciproque"]), "f^-1(x) = log(x - 1)/2")
        self.assertEqual(texts(pods("réciproque de x^3 + 1")[1]["Fonction réciproque"]), "f^-1(x) = (x - 1)^(1/3)")
        self.assertIn("Aucune solution", texts(pods("ln(x-1) - ln(x+1) = 0")[1]["Solutions"]))
        self.assertEqual(texts(pods("limite à gauche de 1/x en 0")[1]["Limite"]), "-oo")
        self.assertEqual(answer("limite de (e^x - 1)/x en 0")["pods"][0]["items"][0]["text"], "lim(x→0) (e^x - 1)/x")
        self.assertEqual(answer("intégrale de x e^x de 0 à 1")["pods"][0]["items"][0]["text"], "∫[0, 1] x*e^x dx")
        self.assertEqual(texts(pods("diagonaliser [[2,0],[0,3]]")[1]["Diagonalisation"]), "P = [[1, 0], [0, 1]], D = [[2, 0], [0, 3]]")
        en = answer_pods("surface area of a sphere of radius 2", "en")
        self.assertEqual(texts(en["Input interpretation"]), "Area: sphere of radius 2")

    def test_sequences_and_polynomials(self):
        p = pods("suite arithmétique de premier terme 2 et de raison 3")[1]
        self.assertTrue(texts(p["Terme général"]).startswith("u_n = 3*n + 2"))
        self.assertIn("S_10 = 155", texts(p["Sommes"]))
        p = pods("suite géométrique de premier terme 5 et de raison 2")[1]
        self.assertTrue(texts(p["Terme général"]).startswith("u_n = 5*2^n"))
        self.assertIn("111", texts(pods("suite de Syracuse de 27")[1]["Propriétés"]))
        self.assertIn("strictement croissante", texts(pods("la suite n/(n+1) est-elle croissante")[1]["Sens de variation"]))
        self.assertEqual(texts(pods("u_n = 3n - 1, somme des 20 premiers termes")[1]["Résultat"]), "550")
        self.assertEqual(texts(pods("reste de 2^100 par 7")[1]["Reste"]), "2")
        self.assertEqual(texts(pods("reste de la division de x^5 + 1 par x^2 + 1")[1]["Reste"]), "x + 1")
        self.assertIn("d'ordre 3", texts(pods("multiplicité de la racine 1 dans (x-1)^3 (x+2)")[1]["Résultat"]))
        self.assertEqual(texts(pods("polynôme de degré 2 passant par (0,1), (1,3), (2,7)")[1]["Polynôme d'interpolation"]), "P(x) = x^2 + x + 1")
        self.assertEqual(texts(pods("somme et produit des racines de 2x^2 - 3x + 1")[1]["Relations coefficients–racines"]),
                         "somme = 3/2 | produit = 1/2")
        self.assertEqual(texts(pods("coefficient de x^3 dans (1 + x)^7")[1]["Résultat"]), "35")
        self.assertEqual(texts(pods("x^3 - 6x^2 + 11x - 6 en facteurs")[1]["Forme factorisée"]), "(x - 3)*(x - 2)*(x - 1)")

    def test_linear_algebra(self):
        self.assertEqual(texts(pods("image de [[1,2],[2,4]]")[1]["Rang"]), "1")
        self.assertEqual(texts(pods("base du noyau de [[1,1,1],[1,2,3]]")[1]["Base du noyau"]), "[[1], [-2], [1]]")
        self.assertTrue(texts(pods("les vecteurs (1,2,3), (4,5,6), (7,8,9) sont-ils libres")[1]["Résultat"]).startswith("Non"))
        self.assertEqual(texts(pods("rang de la famille (1,0,1), (0,1,1), (1,1,2)")[1]["Rang"]), "2")
        self.assertEqual(texts(pods("coordonnées de (3,5) dans la base (1,1), (1,-1)")[1]["Coordonnées"]), "[4, -1]")
        self.assertEqual(texts(pods("produit mixte de (1,0,0), (0,1,0), (0,0,1)")[1]["Résultat"]), "1")
        self.assertEqual(texts(pods("comatrice de [[1,2],[3,4]]")[1]["Comatrice"]), "[[4, -3], [-2, 1]]")

    def test_probability(self):
        self.assertEqual(texts(pods("probabilité conditionnelle P(A|B) avec P(A et B) = 0.2 et P(B) = 0.5")[1]["Résultat"]), "P(A|B) = 2/5 = 0.4")
        p = pods("P(A ou B) avec P(A) = 0.3, P(B) = 0.4, P(A et B) = 0.1")[1]
        self.assertEqual(texts(p["Résultat"]), "P(A∪B) = 3/5 = 0.6")
        self.assertEqual(texts(p["Calcul"]), "P(A∪B) = 3/5")
        self.assertTrue(texts(pods("probabilité d'avoir 2 filles sur 3 enfants")[1]["Probabilité"]).startswith("3/8"))
        self.assertTrue(texts(pods("on tire 2 boules dans une urne de 3 rouges et 5 bleues, probabilité de 2 rouges")[1]["Probabilité"])
                        .startswith("3/28"))
        self.assertIn("0.507297", texts(pods("paradoxe des anniversaires 23 personnes")[1]["Probabilité"]))
        self.assertIn("70/323", texts(pods("loi hypergéométrique N = 20, K = 5, n = 4, P(X = 2)")[1]["Probabilité"]))
        self.assertIn("1.6448536", texts(pods("quantile à 95 % de la loi normale")[1]["Quantile"]))

    def test_arithmetic(self):
        self.assertEqual(texts(pods("nombre de diviseurs de 360")[1]["Résultat"]), "24")
        self.assertIn("parfait", pods("somme des diviseurs de 28")[1]["Somme des diviseurs stricts"]["items"][0].get("caption", ""))
        self.assertEqual(texts(pods("indicatrice d'Euler de 100")[1]["Résultat"]), "40")
        self.assertTrue(texts(pods("2024 est-il divisible par 8")[1]["Résultat"]).startswith("Oui"))
        self.assertEqual(texts(pods("chiffre des unités de 7^2024")[1]["Résultat"]), "1")
        self.assertIn("(71, 73)", texts(pods("nombres premiers jumeaux inférieurs à 100")[1]["Résultat"]))
        self.assertEqual(texts(pods("coefficients de Bézout de 240 et 46")[1]["PGCD"]), "2")
        self.assertIn("23 (mod 105)", texts(pods("théorème des restes chinois x = 2 mod 3, x = 3 mod 5, x = 2 mod 7")[1]["Solutions"]))
        self.assertTrue(texts(pods("15 et 28 sont-ils premiers entre eux")[1]["Résultat"]).startswith("Oui"))
        self.assertIn("577/408", texts(pods("fraction continue de sqrt(2)")[1]["Réduites"]))
        self.assertIn("11", texts(pods("conversion de 1011 de binaire en décimal")[1]["Résultat"]))

    def test_analysis_trig_geometry(self):
        self.assertIn("converge", texts(pods("intégrale impropre de 1/x^2 de 1 à oo converge-t-elle")[1]["Convergence"]))
        self.assertIn("0.21875", texts(pods("somme de Riemann de x^2 sur [0, 1] avec 4 rectangles")[1]["Sommes de Riemann"]))
        self.assertIn("prolonge par continuité", texts(pods("f est-elle continue en 0 avec f(x) = sin(x)/x")[1]["Résultat"]))
        self.assertIn("0.6823278038", texts(pods("théorème des valeurs intermédiaires x^3 + x - 1 sur [0, 1]")[1]["Conclusion"]))
        self.assertEqual(texts(pods("croissance comparée x^100 / e^x en +oo")[1]["Limite"]), "0")
        self.assertEqual(texts(pods("formule de duplication de sin")[1]["Formules de duplication"]), "sin(2a) = 2 sin a cos a")
        self.assertIn("120°", texts(pods("convertir 2pi/3 en degrés")[1]["Résultat"]))
        self.assertIn("(sqrt(3)/2, 1/2)", texts(pods("cercle trigonométrique pi/6")[1]["Point du cercle"]))
        self.assertEqual(texts(pods("théorème de Pythagore a = 3, b = 4")[1]["Hypoténuse"]), "c = 5")
        self.assertEqual(texts(pods("volume d'une pyramide de base carrée de côté 3 et de hauteur 4")[1]["Résultat"]), "V = 12")
        self.assertIn("2*pi/3", texts(pods("longueur d'un arc de rayon 2 et d'angle pi/3")[1]["Longueur de l'arc"]))
        self.assertIn("6*pi", texts(pods("aire d'une ellipse de demi-axes 3 et 2")[1]["Aire"]))
        self.assertEqual(texts(pods("équation de la droite passant par (1,2) de pente 3")[1]["Équation réduite"]), "y = 3*x - 1")
        self.assertIn("18.434949", texts(pods("angle entre les droites y = x et y = 2x")[1]["Angle"]))
        self.assertEqual(texts(pods("aire du parallélogramme engendré par (1,2) et (3,1)")[1]["Aire"]), "5")
        self.assertEqual(texts(pods("volume du tétraèdre (0,0,0), (1,0,0), (0,1,0), (0,0,1)")[1]["Volume"]), "V = 1/6")
        p = pods("centre et rayon du cercle x^2 + y^2 - 4x + 6y = 3")[1]
        self.assertEqual(texts(p["Centre et rayon"]), "Ω = (2, -3) | r = 4")
        self.assertEqual(texts(p["Équation centre-rayon"]), "(x - 2)^2 + (y + 3)^2 = 16")

    def test_points_plots_have_ranges(self):
        # plot.js needs xrange and yrange for a « points » plot
        for q, title in (("suite géométrique de premier terme 5 et de raison 1/2", "Tracé"), ("suite de Syracuse de 7", "Tracé"),
                         ("premiers termes de u_n = n^2 + 1", "Tracé"),
                         ("loi hypergéométrique N = 20, K = 5, n = 4, P(X = 2)", "Distribution")):
            with self.subTest(q=q):
                plot = pods(q)[1][title]["plot"]
                self.assertEqual(plot["type"], "points")
                self.assertLessEqual({"x", "series", "xrange", "yrange"}, set(plot))

    def test_everyday(self):
        self.assertIn("= 180", texts(pods("TVA de 20 % sur 150 €")[1]["Prix TTC"]))
        self.assertIn("= 100", texts(pods("prix HT de 120 € TTC avec TVA 20 %")[1]["Prix HT"]))
        self.assertEqual(texts(pods("règle de trois 3 kg pour 12 €, 5 kg")[1]["Résultat"]), "20 €")
        self.assertEqual(texts(pods("convertir 1h45 en minutes")[1]["Résultat"]), "105 min")
        self.assertEqual(texts(pods("3h20 + 2h55")[1]["Résultat"]), "6 h 15")
        self.assertIn("10 km/h", texts(pods("vitesse de 15 km en 1h30")[1]["Vitesse"]))
        self.assertEqual(texts(pods("pourcentage de 45 sur 60")[1]["Résultat"]), "75 %")
        self.assertEqual(texts(pods("15 % de réduction puis 10 %")[1]["Variation globale"]), "-23.5 %")
        self.assertEqual(texts(pods("consommation de 6 L aux 100 km pour 450 km")[1]["Carburant nécessaire"]), "27 L")
        en = answer_pods("if 3 kg cost 12, how much do 5 kg cost", "en")
        self.assertEqual(texts(en["Unit value"]), "4 per kg")
        self.assertIn("3", texts(answer_pods("fourth root of 81", "en")["Result"]))


class SeventhRoundTests(unittest.TestCase):
    def test_new_steps(self):
        for q, title, needle in (
                ("décomposer en éléments simples 1/(x^2 - 1)", "Décomposition en éléments simples", "couverture"),
                ("division euclidienne de x^3 + 2x + 1 par x - 1", "Résultat", "on soustrait"),
                ("mettre x^2 + 6x + 5 sous forme canonique", "Forme canonique", "sommet"),
                ("valeurs propres de [[2,1],[1,2]]", "Valeurs propres", "Sous-espace propre"),
                ("rang de [[1,2,3],[4,5,6],[7,8,9]]", "Rang", "nombre de lignes non nulles"),
                ("noyau de [[1,2],[2,4]]", "Noyau", "Variables libres"),
                ("inverse de 7 modulo 26", "Résultat", "Bézout"),
                ("résoudre 3x ≡ 4 mod 7", "Solutions", "inverse"),
                ("convertir 156 en binaire", "Résultat", "restes"),
                ("1/3 + 1/4", "Résultat", "Dénominateur commun"),
                ("y' + y = x y^2", "Solution générale", "Bernoulli"),
                ("dérivée implicite de x^2 + y^2 = 1", "Dérivée", "On isole"),
                ("tangente à x^3 en x = 1", "Résultat", "Pente de la tangente"),
                ("u(n+2) = u(n+1) + 2u(n), u(0) = 0, u(1) = 1", "Solution", "caractéristique"),
                ("transformée de Laplace de t e^(2t)", "Résultat", "décalage en fréquence"),
                ("simplifier (x^2 - 1)/(x - 1)", "Forme simplifiée", "Valeurs interdites"),
                ("aire entre x^2 et x", "Aire", "écart"),
                ("résoudre 2^(x+1) = 3^x", "Solutions", "logarithme"),
                ("limite de x^x en 0", "Limite", "Hôpital")):
            with self.subTest(q=q):
                self.assertIn(needle, steps_text(q, title)[1])
        self.assertEqual(texts(pods("extremums de x^3 - 3x")[0]["pods"][1]), "x = -1, f = 2 | x = 1, f = -2")

    def test_number_theory(self):
        self.assertEqual(texts(pods("symbole de Legendre (3/7)")[1]["Résultat"]), "(3/7) = -1")
        self.assertEqual(texts(pods("racine primitive modulo 7")[1]["Plus petite racine primitive"]), "3")
        self.assertEqual(texts(pods("équation de Pell x^2 - 2y^2 = 1")[1]["Solution fondamentale"]), "(3, 2)")
        self.assertEqual(texts(pods("nombre de partitions de 10")[1]["Nombre de partitions"]), "42")
        self.assertEqual(texts(pods("nombre de Bell 5")[1]["Résultat"]), "B_5 = 52")
        self.assertEqual(texts(pods("nombre de dérangements de 5")[1]["Résultat"]), "!5 = 44")
        self.assertEqual(texts(pods("nombre de nombres premiers inférieurs à 1000")[1]["Résultat"]), "π(1000) = 168")
        self.assertEqual(texts(pods("nombre de zéros à la fin de 100!")[1]["Résultat"]), "24")
        self.assertIn("100 = 3 + 97", texts(pods("décomposer 100 en somme de deux nombres premiers")[1]["Sommes de deux nombres premiers"]))
        self.assertIn("65 = 1² + 8²", texts(pods("écrire 65 comme somme de deux carrés")[1]["Écritures"]))
        self.assertEqual(texts(pods("somme des chiffres de 2^100")[1]["Somme des chiffres"]), "115")   # no 10^12 cap
        self.assertEqual(texts(pods("pgcd de 3 nombres 12, 18 et 30")[1]["Résultat"]), "6")
        self.assertEqual(texts(pods("permutation (1 2 3)(2 3)")[1]["Décomposition en cycles disjoints"]), "(1 2)")
        self.assertEqual(pods("graphe complet à 5 sommets")[1]["Dessin"]["plot"]["type"], "curve")

    def test_algebra_and_matrices(self):
        self.assertEqual(texts(pods("résultant de x^2 - 1 et x - 2")[1]["Résultat"]), "3")
        self.assertEqual(texts(pods("polynôme minimal de sqrt(2) + sqrt(3)")[1]["Polynôme minimal"]), "x^4 - 10*x^2 + 1")
        self.assertIn("x + y^2", texts(pods("base de groebner de x^2 + y, x y - 1")[1]["Base de Gröbner (ordre lexicographique)"]))
        self.assertEqual(texts(pods("nombre de solutions de x^3 - 3x + 1 = 0")[1]["Nombre de solutions réelles"]), "3")
        self.assertEqual(texts(pods("signature de la forme quadratique x^2 - y^2 + 2 x z")[1]["Signature"]), "(1, 2)")
        self.assertIn("sqrt(221)/2 + 15/2", texts(pods("conditionnement de [[1,2],[3,4]]")[1]["Conditionnement"]))
        self.assertEqual(texts(pods("décomposition de Cholesky de [[4,2],[2,3]]")[1]["Décomposition de Cholesky"]),
                         "[[2, 0], [1, sqrt(2)]]")
        out = pods("trace de A^2 avec A = [[1,2],[3,4]]")[0]
        self.assertEqual((out["pods"][1]["title"], texts(out["pods"][1])), ("Trace", "29"))
        self.assertIn("3*x/2 + 1/3", texts(pods("équation de la droite de régression des points (1,2), (2,3), (3,5)")[1]["Droite de régression"]))
        self.assertIn("5*sqrt(3)/3", texts(pods("distance du point (1,2,3) au plan x + y + z = 1")[1]["Distance"]))

    def test_analysis_and_numerics(self):
        self.assertEqual(texts(pods("courbure de y = x^2 en 0")[1]["Courbure"]), "κ = 2")
        self.assertEqual(texts(pods("résidu de 1/(z^2 + 1) en i")[1]["Résidu"]), "-I/2")
        self.assertEqual(texts(pods("transformée en Z de n")[1]["Résultat"]), "z/(z - 1)^2")
        self.assertEqual(texts(pods("produit de convolution de e^t et sin(t)")[1]["Résultat"]), "exp(t)/2 - sin(t)/2 - cos(t)/2")
        self.assertIn("0.739085133215", texts(pods("point fixe de cos(x)")[1]["Point fixe"]))
        self.assertIn("2.59374246", texts(pods("méthode d'Euler y' = y, y(0) = 1, h = 0.1 jusqu'à 1")[1]["Valeur approchée"]))
        self.assertIn("1.25992104989", texts(pods("dichotomie x^3 - 2 sur [1, 2]")[1]["Racine approchée"]))
        self.assertIn("pi", texts(pods("intégrale de e^(-x^2 - y^2) sur R^2")[1]["Résultat"]))
        self.assertEqual(texts(pods("intégrale triple de x y z sur [0,1]^3")[1]["Résultat"]), "I = 1/8")
        self.assertEqual(texts(pods("plan tangent à z = x^2 + y^2 en (1, 1)")[1]["Plan tangent"]), "z = 2*x + 2*y - 2")
        self.assertEqual(texts(pods("dérivée directionnelle de x^2 y en (1, 2) selon (3, 4)")[1]["Dérivée directionnelle"]), "D_u f = 16/5")
        self.assertIn("(5, 5)", texts(pods("maximum de x y sous x + y = 10")[1]["Points candidats"]))
        self.assertIn("exp(-exp(-1))", texts(pods("minimum de x^x pour x > 0")[1]["Minimum global"]))
        self.assertIn("côté 2", texts(pods("boîte de volume maximal découpée dans un carré de 12")[1]["Résultat"]))
        self.assertEqual(texts(pods("jacobien de (r cos(t), r sin(t))")[1]["Déterminant jacobien"]), "r")

    def test_statistics(self):
        p = pods("loi normale de moyenne 100 et d'écart-type 15, P(X > 130)")[1]          # was N(0, 1)
        self.assertIn("0.02275", texts(p["Probabilité"]))
        self.assertIn("3/10", texts(pods("loi uniforme sur [0, 10], P(2 < X < 5)")[1]["Probabilité"]))
        self.assertIn("exp(-2)", texts(answer_pods("exponential distribution rate 2, P(X > 1)", "en")["Probability"]))
        self.assertEqual(texts(pods("test du khi-deux observés 10, 20, 30 attendus 20, 20, 20")[1]["Statistique du khi-deux"]), "χ² = 10")
        self.assertIn("1.41421", texts(pods("test t de 5.1, 4.9, 5.3, 5.0, 5.2 contre 5")[1]["Statistique t"]))
        self.assertIn("(5/6, 1/6)", texts(pods("distribution stationnaire de [[0.9, 0.1], [0.5, 0.5]]")[1]["Distribution stationnaire"]))
        self.assertIn("[0.2102, 0.3898]", texts(pods("intervalle de fluctuation à 95 % pour p = 0.3 et n = 100")[1]["Intervalle de fluctuation"]))
        self.assertIn("0.975002", texts(pods("P(Z < 1.96)")[1]["Probabilité"]))
        self.assertIn("6/4165", texts(pods("probabilité d'un full au poker")[1]["Probabilité"]))
        self.assertEqual(texts(pods("fonction génératrice de la loi binomiale")[1]["Fonction génératrice"]), "G(s) = (p*s - p + 1)^n")
        self.assertEqual(texts(pods("moyenne harmonique de 1, 2, 4")[1]["Moyenne harmonique"]), "12/7")

    def test_linear_programming_and_everyday(self):
        p = pods("maximiser 3x + 2y sous x + y <= 4, x + 3y <= 6, x >= 0, y >= 0")[1]
        self.assertTrue(texts(p["Optimum"]).startswith("max = 12"))
        self.assertEqual(p["Domaine réalisable"]["plot"]["type"], "curve")
        self.assertIn("pas borné", texts(pods("maximiser x + y sous x >= 0, y >= 0")[1]["Résultat"]))
        self.assertEqual(texts(pods("10 % de 10 % de 1000")[1]["Résultat"]), "10")
        self.assertIn("km/h", texts(pods("vitesse de la lumière en km/h")[1]["Résultat"]))
        self.assertEqual(texts(answer_pods("how many minutes in a day", "en")["Result"]), "1440 min")
        self.assertIn("{a, b, c}", texts(answer_pods("subsets of {a, b, c}", "en")["Power set"]))


class EighthRoundTests(unittest.TestCase):
    """Geography, from the copy of the Earth project's data."""

    def test_capitals(self):
        self.assertEqual(texts(pods("capitale de la France")[1]["Capitale"]), "Paris")
        self.assertEqual(texts(pods("quelle est la capitale du Japon ?")[1]["Capitale"]), "Tokyo")      # not Kyoto
        self.assertEqual(texts(pods("capitale du Nigeria")[1]["Capitale"]), "Abuja")                    # not Lagos
        self.assertEqual(texts(pods("capitale de l'Afrique du Sud")[1]["Capitales"]), "Pretoria | Le Cap | Bloemfontein")
        self.assertEqual(texts(pods("capitale du Kazakhstan")[1]["Capitale"]), "Astana")               # not Nur-Sultan
        self.assertEqual(texts(pods("capitale du Groenland")[1]["Capitale"]), "Nuuk")
        self.assertIn("Pas de capitale", texts(pods("capitale de Hong Kong")[1]["Capitale"]))
        self.assertEqual(texts(pods("Ottawa est la capitale de quel pays ?")[1]["Résultat"]), "Canada")
        self.assertEqual(texts(pods("Sydney est-elle la capitale de l'Australie ?")[1]["Résultat"]), "Non")
        self.assertIn("Abuja", texts(pods("de quel pays Lagos est-elle la capitale ?")[1]["Capitale"]))
        self.assertEqual(texts(answer_pods("capital of the Netherlands", "en")["Capitals"]), "Amsterdam | The Hague")
        self.assertEqual(texts(answer_pods("Canada capital", "en")["Capital"]), "Ottawa")

    def test_population(self):
        out, p = pods("population de la France en 1990")
        self.assertTrue(texts(p["Population (1990)"]).endswith("millions d'habitants"))
        self.assertNotIn("volatile", out)
        out, p = pods("population mondiale en 2000")
        self.assertTrue(6.0 < float(texts(p["Population (2000)"]).split()[0].replace(",", ".")) < 6.3)
        out, p = pods("population du Nigeria")
        self.assertTrue(out.get("volatile"))                       # « now » moves with the date
        title = next(t for t in p if t.startswith("Population ("))
        self.assertIn("Fourchette à 80 %", texts(p[title]))
        self.assertEqual(p[next(t for t in p if t.startswith("Évolution"))]["plot"]["type"], "line")
        self.assertIn("Rang dans le pays", pods("nombre d'habitants de Lyon")[1])
        self.assertTrue(answer_pods("how many people live in Brazil?", "en")[title]["items"][0]["text"]
                        .endswith("million people"))
        self.assertTrue(texts(pods("pays les plus peuplés")[1][title.replace("Population", "Pays les plus peuplés")])
                        .startswith("1. Inde"))
        self.assertTrue(texts(pods("plus grandes villes du Japon")[1]["Plus grandes villes (Japon)"]).startswith("1. Tokyo"))

    def test_distance(self):
        out, p = pods("distance entre Paris et New York")
        km = int(texts(p["Distance à vol d'oiseau"]).strip("≈ km").replace("\u202f", ""))
        self.assertTrue(5800 <= km <= 5880, km)
        self.assertIn("haversine", steps_text("distance entre Paris et New York", "Distance à vol d'oiseau")[1])
        self.assertEqual(p["Carte"]["plot"]["type"], "map")
        self.assertTrue(p["Carte"]["plot"]["routes"])
        for q in ("distance de Paris à Tokyo", "distance Paris Lyon", "à quelle distance est Lyon de Marseille ?"):
            with self.subTest(q=q):
                self.assertIn("Distance à vol d'oiseau", pods(q)[1])
        self.assertIn("Distance as the crow flies", answer_pods("how far is Paris from Rome?", "en"))
        # points of the plane are still points of the plane
        self.assertEqual(texts(pods("distance entre (1,2) et (3,4)")[1]["Distance"]).split(" ≈")[0], "d = 2*sqrt(2)")

    def test_spherical_geometry(self):
        from symbolic import geo
        d, _h = geo.haversine_km(0, 0, 0, 90)
        self.assertAlmostEqual(d, geo.R_EARTH_KM * 3.141592653589793 / 2, places=6)
        self.assertAlmostEqual(geo.bearing_deg(0, 0, 0, 90), 90)
        self.assertAlmostEqual(geo.bearing_deg(0, 0, 10, 0), 0)
        lons, lats = geo.great_circle(48.86, 2.35, 40.72, -74.0)
        self.assertEqual((lats[0], lons[0], lats[-1], lons[-1]), (48.86, 2.35, 40.72, -74.0))

    def test_place_names(self):
        from symbolic import geo
        self.assertEqual(geo.find_place("Mexico", "fr")[0], "city")
        self.assertEqual(geo.find_place("Mexico", "en")[0], "country")
        self.assertEqual(geo.city_name(geo.find_city("de La Paz")[0]), "La Paz")
        self.assertEqual(geo.city_name(geo.find_city("du Caire")[0]), "Le Caire")
        self.assertEqual(geo.country_name(geo.find_country("aux Pays-Bas")), "Pays-Bas")
        self.assertEqual(geo.country_name(geo.find_country("of the United States"), "en"), "United States")
        paris_tx = geo.find_city("Paris, Texas")[0]
        self.assertEqual(geo.iso_of(geo.places()["cities"][paris_tx][2]), "USA")
        for iso, caps in geo.CAPITALS.items():          # every curated capital is in the synchronised data
            with self.subTest(iso=iso):
                self.assertEqual(len(geo.capitals(geo._main_rows()[iso])), len(caps))

    def test_gdp_and_indicators(self):
        p = pods("PIB par habitant du Japon en 2010")[1]
        self.assertTrue(texts(p["PIB par habitant (2010)"]).endswith(" $"))
        self.assertIn("milliards de dollars", texts(pods("PIB de la Chine en 2020")[1]["PIB (2020)"]))
        p = pods("espérance de vie au Japon")[1]
        title = next(t for t in p if t.startswith("Espérance de vie à la naissance ("))
        self.assertTrue(texts(p[title]).endswith(" ans"))
        self.assertIn("Définition", p)
        self.assertIn("enfants par femme", texts(pods("fécondité du Niger en 2000")[1]["Enfants par femme (2000)"]))
        self.assertIn("Remarque", pods("espérance de vie à Lyon")[1])              # a city stands for its country
        self.assertIn("Life expectancy at birth (1960)", answer_pods("life expectancy in France in 1960", "en"))

    def test_cards_and_refusals(self):
        p = pods("Japon")[1]
        self.assertEqual(texts(p["Capitale"]), "Tokyo")
        self.assertIn("Plus grandes villes", p)
        self.assertIn("France", texts(pods("Lyon")[1]["Ville"]))
        self.assertIn("Ville", pods("Paris, Texas")[1])
        self.assertNotIn("Ville", pods("delta")[1])                # a Greek letter, not Delta (Canada)
        self.assertIn("Lieu inconnu : « Narnia »", answer("capitale de Narnia")["error"])
        self.assertIn("météo", answer("météo à Paris")["error"])
        self.assertIn("Masse molaire", pods("masse molaire du CO2")[1])     # chemistry, not CO₂ per capita


class NinthRoundTests(unittest.TestCase):
    """French number formats, physics and chemistry formulas, everyday phrasings, geometry, dates, continents."""

    def test_french_numbers(self):
        self.assertEqual(texts(pods("1 000 000 / 7")[1]["Développement décimal"]), "142857.(142857)")
        self.assertEqual(texts(pods("3,5 + 2,25")[1]["Résultat"]), "5.75")
        self.assertIn("1/2", texts(pods("cos(60 degrés)")[1]["Résultat"]))
        self.assertEqual(texts(pods("P(X ≤ 3) pour X ~ B(10, 0,5)")[1]["Probabilité"]).split(" = ")[-1].split(" ≈")[0], "11/64")
        self.assertEqual(texts(pods("pgcd(12,18)")[1]["Résultat"]), "6")          # a tuple, not 12.18
        self.assertIn("3.14", texts(pods("arrondir 3,14159 au centième")[1]["Valeur arrondie"]))
        self.assertIn("168", texts(pods("cent vingt-trois plus quarante-cinq")[1]["Résultat"]))
        self.assertEqual(texts(pods("quatre-vingt-dix-sept fois deux")[1]["Résultat"]).split(" | ")[0], "194")
        self.assertIn("Vrai", texts(pods("résoudre 0 = 0")[1]["Résultat"]))
        self.assertIn("Aucune solution", texts(pods("résoudre x = x + 1")[1]["Résultat"]))

    def test_physics(self):
        self.assertIn("1.98056 × 10^20 N", texts(pods("force gravitationnelle entre la Terre et la Lune")[1]["Force gravitationnelle"]))
        self.assertIn("11.1862 km/s", texts(pods("vitesse de libération de la Terre")[1]["Vitesse de libération"]))
        self.assertEqual(texts(pods("travail d'une force de 10 N sur 5 m")[1]["Travail"]), "50 J")
        self.assertEqual(texts(pods("pression de 50 N sur 2 m²")[1]["Pression"]), "25 Pa")
        self.assertEqual(texts(pods("masse volumique de 500 g dans 200 cm³")[1]["Masse volumique"]), "2500 kg/m³")
        self.assertIn("6.66667 Ω", texts(pods("résistance équivalente de 10 Ω et 20 Ω en parallèle")[1]["Résistance équivalente"]))
        self.assertEqual(texts(pods("résistances de 10 Ω et 20 Ω en série")[1]["Résistance équivalente"]), "30 Ω")
        self.assertIn("40.7886 m", texts(pods("portée d'un projectile lancé à 20 m/s à 45°")[1]["Portée"]))
        self.assertIn("19.4712°", texts(pods("loi de Snell n1 = 1, n2 = 1,5, angle 30°")[1]["Angle de réfraction"]))
        self.assertEqual(texts(pods("image par une lentille de focale 10 cm d'un objet à 30 cm")[1]["Position de l'image"]), "15 cm")
        self.assertIn("92.414 min", texts(pods("période d'un satellite à 400 km d'altitude")[1]["Période de révolution"]))
        self.assertIn("1.79751 N", texts(pods("force de Coulomb entre 1 µC et 2 µC à 10 cm")[1]["Force électrique"]))
        self.assertIn("88.6062 %", texts(pods("fraction de carbone 14 restante après 1000 ans")[1]["Fraction restante"]))
        self.assertEqual(texts(pods("poussée d'Archimède sur 1 L d'eau")[1]["Poussée d'Archimède"]), "9.80665 N")
        self.assertEqual(texts(pods("énergie consommée par 60 W pendant 3 h")[1]["Énergie"]), "180 Wh")
        self.assertIn("22.414 L", texts(pods("volume molaire à 0 °C")[1]["Volume"]))
        self.assertEqual(texts(pods("chaleur pour chauffer 1 kg d'eau de 20 °C à 100 °C")[1]["Énergie thermique"]), "334880 J")
        self.assertIn("4.99654 × 10^14 Hz", texts(pods("fréquence d'une lumière de 600 nm")[1]["Fréquence"]))
        self.assertIn("619.921 nm", texts(pods("longueur d'onde d'un photon de 2 eV")[1]["Longueur d'onde"]))
        self.assertIn("2.01962 s", texts(answer_pods("time to fall 20 m", "en")["Fall time"]))

    def test_chemistry(self):
        self.assertEqual(texts(pods("pH d'une solution d'acide chlorhydrique à 0,01 mol/L")[1]["pH"]), "2")
        self.assertEqual(texts(pods("pH de NaOH 0,001 mol/L")[1]["pH"]), "11")
        self.assertIn("2.88286", texts(pods("pH de l'acide acétique à 0,1 mol/L")[1]["pH"]))
        self.assertIn("6.97829", texts(answer_pods("pH of 1e-8 M HCl", "en")["pH"]))       # water counts
        p = pods("concentration de 5 g de NaCl dans 250 mL")[1]
        self.assertEqual(texts(p["Concentration massique"]), "20 g/L")
        self.assertIn("0.342231 mol/L", texts(p["Concentration molaire"]))
        p = pods("configuration électronique du fer")[1]
        self.assertIn("[Ar] 4s² 3d⁶", texts(p["Configuration électronique"]))
        self.assertIn("groupe 8", texts(p["Position dans le tableau périodique"]))
        self.assertIn("[Ar] 4s¹ 3d¹⁰", texts(pods("configuration électronique du cuivre")[1]["Configuration électronique"]))
        self.assertIn("Z = 79", texts(pods("numéro atomique de l'or")[1]["Numéro atomique"]))
        self.assertIn("Z = 26", texts(pods("élément 26")[1]["Numéro atomique"]))

    def test_everyday(self):
        self.assertIn("= 36", texts(pods("prix après une remise de 20 % sur 45 €")[1]["Valeur après réduction"]))
        self.assertIn("= 100", texts(pods("prix HT de 120 € TTC")[1]["Prix HT"]))
        self.assertIn("12.5", texts(pods("3 kg coûtent 7,5 €, combien coûtent 5 kg ?")[1]["Résultat"]))
        self.assertIn("2 h 10 (le lendemain)", texts(pods("quelle heure sera-t-il 3 h 20 après 22 h 50")[1]["Heure"]))
        self.assertIn("6 h 15", texts(pods("3h20 + 2h55")[1]["Résultat"]))                 # a sum of durations stays one
        self.assertIn("22.9", texts(pods("IMC pour 70 kg et 1,75 m")[1]["IMC"]))
        self.assertIn("13.8", texts(pods("moyenne pondérée de 12 coefficient 2 et 15 coefficient 3")[1]["Résultat"]))
        self.assertIn("= 60 €", texts(pods("partager 120 € en parts proportionnelles à 2, 3 et 5")[1]["Parts"]))
        self.assertIn("45 mL", texts(pods("3 cuillères à soupe en mL")[1]["Résultat"]))
        self.assertIn("1.852 km/h", texts(pods("1 nœud en km/h")[1]["Résultat"]))
        self.assertIn("2000 lb", texts(answer_pods("1 ton in pounds", "en")["Result"]))
        self.assertIn("1 × 10^-5 m^3", texts(pods("2 cuillères à café en mL")[1]["Autres conversions"]))   # not 10 × 10^-6

    def test_geometry_and_numbers(self):
        self.assertIn("Oui", texts(pods("le triangle 5, 12, 13 est-il rectangle")[1]["Réponse"]))
        self.assertIn("Non", texts(pods("le triangle 4, 5, 6 est-il rectangle")[1]["Réponse"]))
        self.assertIn("5*sqrt(2)", texts(pods("côté d'un carré d'aire 50")[1]["Côté"]))
        self.assertIn("A = 24", texts(pods("aire d'un parallélogramme de base 6 et hauteur 4")[1]["Résultat"]))
        self.assertIn("V = 12", texts(pods("volume d'une pyramide de base 9 m² et hauteur 4 m")[1]["Volume"]))
        self.assertIn("[-1, 3]", texts(pods("image de [0, 2] par x^2 - 1")[1]["Image"]))
        self.assertIn("= 45°", texts(pods("angle entre les vecteurs (1,0) et (1,1)")[1]["Angle entre les vecteurs"]))
        self.assertIn("c = 5", texts(pods("hypoténuse pour des côtés de 3 et 4")[1]["Hypoténuse"]))
        self.assertIn("Oui", texts(pods("15 est-il un nombre triangulaire ?")[1]["Réponse"]))
        self.assertIn("Primalité", pods("97 est-il premier")[1])                        # the richer number card
        self.assertIn("1/221", texts(pods("tirer 2 as dans un jeu de 52 cartes")[1]["Probabilité"]))
        self.assertIn("1/4", texts(pods("probabilité de tirer un cœur")[1]["Probabilité"]))
        self.assertIn("moyenne = 14", texts(pods("moyenne de 12, 15, 9 et 20")[1]["Résultat"]))
        self.assertIn("60", texts(pods("ppcm de 4, 6 et 10")[1]["Résultat"]))
        self.assertIn("Il manque l'expression", answer("dérivée de")["error"])

    def test_negative_values_in_formulas(self):
        """Negative numbers keep their parentheses: no « 4 · 1 · -4 », « 6 - -2 » or « 3 -x(x - 2) »."""
        def latex(query, title):
            return " | ".join(i["latex"] for i in pods(query)[1][title]["items"])
        self.assertIn(r"\left(-3\right)^2 - 4 \cdot 1 \cdot \left(-4\right) = 25", latex("discriminant de x^2 - 3x - 4", "Calcul"))
        self.assertIn(r"6 - \left(-2\right)", latex("distance entre (1,-2) et (-4,6)", "Formule"))
        self.assertIn(r"v_1 - 2\,v_2 + v_3 = 0", latex("les vecteurs (1,2,3), (4,5,6), (7,8,9) sont-ils libres", "Relation de dépendance"))
        self.assertIn(r"3\,\left(- x", latex("polynôme de degré 2 passant par (0,1), (1,3), (2,7)", "Forme de Lagrange"))
        self.assertIn(r"\left(-1\right)\,", latex("coordonnées de (3,5) dans la base (1,1), (1,-1)", "Vérification"))

    def test_land_area_and_density(self):
        """Land areas come from Earth (FAO, via Our World in Data); density divides Earth's population by them."""
        p = pods("superficie de la France")[1]
        self.assertEqual(texts(p["Superficie des terres"]), "538\u202f950 km²")
        self.assertIn("des terres émergées", texts(p["Rang mondial"]))
        d = pods("densité de population du Japon en 2050")[1]
        self.assertRegex(texts(d["Densité (2050)"]), r"^\d{3} habitants par km²")
        self.assertIn("Fourchette à 80 %", texts(d["Densité (2050)"]))
        self.assertIn("du plus dense au moins dense", texts(d["Comparaison"]))
        r = pods("pays les plus vastes")[1]
        title = next(t for t in r if t.startswith("Pays les plus vastes"))
        self.assertTrue(texts(r[title]).startswith("1. Russie"))
        r = pods("les plus petits pays d'Europe")[1]
        title = next(t for t in r if t.startswith("Pays et territoires les plus petits — Europe"))
        self.assertTrue(texts(r[title]).startswith("1. Monaco"))
        self.assertIn("Cité du Vatican", texts(r[title]), "the Vatican lacks an area: the ranking says so")
        self.assertIn("Surface de la Terre", pods("surface de la Terre")[1])
        self.assertIn("pas pour les villes", answer("superficie de Paris")["error"])
        self.assertIn("Pas de superficie", answer("superficie de Taïwan")["error"])
        self.assertIn("Japon : 2,", texts(pods("comparer la densité de la France et du Japon")[1]["Rapport"]))
        self.assertIn("Superficie des terres", texts(pods("Brésil")[1]["Indicateurs"]))
        en = answer_pods("most densely populated countries in Asia", "en")
        self.assertTrue(any(t.startswith("Most densely populated") for t in en))
        self.assertEqual(texts(answer_pods("area of Canada", "en")["Land area"]), "8,788,700 km²")
        self.assertIn("Valeur", pods("densité de l'eau")[1])                 # water, not a place

    def test_dates_and_geography(self):
        self.assertIn("30 mars 2027", texts(pods("100 jours après le 20 décembre 2026")[1]["Date"]))
        self.assertIn("30 mars 2027", texts(pods("20 décembre 2026 + 100 jours")[1]["Date"]))
        self.assertIn("November 30, 2026", texts(answer_pods("2 months before 2027-01-31", "en")["Date"]))
        p = pods("pays les plus peuplés d'Afrique")[1]
        title = next(t for t in p if t.startswith("Pays les plus peuplés — Afrique"))
        self.assertTrue(texts(p[title]).startswith("1. Nigeria"))
        self.assertIn("Comparaison (", " ".join(pods("comparer la population de la France et de l'Allemagne")[1]))
        self.assertIn("Superficie des terres", pods("superficie du Brésil")[1])
        self.assertIn("Formule", pods("aire du cercle de rayon 2")[1])               # a circle, not a place
        self.assertIn("moteur de calcul", answer("plus haut sommet du monde")["error"])
        from symbolic import geo
        self.assertEqual(geo.CONTINENT_OF["EGY"], "AF")
        self.assertEqual(len({r[0] for r in geo.places()["countries"]} - set(geo.CONTINENT_OF)), 0)


class NonlinearOdeTests(unittest.TestCase):
    """Step-by-step solutions of non-linear differential equations, and their solutions when dsolve fails."""

    def test_exact_equations(self):
        # « 2xy » is 2·x·y(x), not a separate symbol y; dsolve times out, the implicit solution comes from the steps
        out, steps = steps_text("2xy + (x^2 + 3y^2) y' = 0", "Solution générale")
        self.assertEqual(texts(pods("2xy + (x^2 + 3y^2) y' = 0")[1]["Solution générale"]), "x^2*y(x) + y(x)^3 = C1")
        self.assertIn("courbes de niveau", steps)
        self.assertIn("h'(y) = 3 y^{2}", steps)
        steps = steps_text("(3xy + y^2) + (x^2 + xy) y' = 0", "Solution générale")[1]
        self.assertIn("facteur intégrant", steps)
        self.assertIn(r"\mu(x) = e^{\int \frac{1}{x}\,dx} = x", steps)
        out, p = pods("(2x + y) + (x + 2y) y' = 0, y(0) = 1")
        self.assertEqual(texts(p["Solution"]), "y(x) = -x/2 + sqrt(4 - 3*x^2)/2")
        self.assertIn("Équation exacte", texts(p["Classification"]))

    def test_substitutions(self):
        steps = steps_text("x y' = y + sqrt(x^2 + y^2)", "Solution générale")[1]
        self.assertIn("Équation homogène", steps)
        self.assertIn(r"x > 0", steps)
        p = pods("y' = (x + y)^2")[1]
        self.assertEqual(texts(p["Solution générale"]), "y(x) = -x + tan(C1 + x)")    # not dsolve's complex form
        self.assertIn("u' = u^{2} + 1", steps_text("y' = (x + y + 1)^2", "Solution générale")[1])
        self.assertIn("u' = 1 - \\sin", steps_text("y' = sin(x - y)", "Solution générale")[1])

    def test_riccati_and_clairaut(self):
        out, steps = steps_text("y' = y^2 - 2/x^2", "Solution générale")
        self.assertIn(r"y_1 = \frac{1}{x}", steps)
        self.assertEqual(texts(pods("y' = 1 + x^2 - y^2")[1]["Classification"]),
                         "Équation différentielle d'ordre 1 | Équation de Riccati")      # dsolve fails: TypeError
        steps = steps_text("y = x y' + y'^2, y(2) = -1", "Solution")[1]
        self.assertIn("solution singulière", steps)
        self.assertIn("n'est pas unique", steps)

    def test_reduction_of_order(self):
        p = pods("y'' = y'^2, y(0) = 0, y'(0) = 1")[1]
        self.assertEqual(texts(p["Solution"]), "y(x) = -log(1 - x)")                    # real, not -log(x - 1) + iπ
        self.assertIn("n'apparaît pas", steps_text("x y'' + y' = 0", "Solution générale")[1])
        p = pods("y y'' = y'^2")[1]                                                       # dsolve: NotImplementedError
        self.assertEqual(texts(p["Solution générale"]), "y(x) = C2*exp(C1*x)")
        item = pods("y'' = 2 y y'")[1]["Solution générale"]["items"][0]
        self.assertEqual(item.get("caption"), "si C1 > 0")
        self.assertIn("C1 > 0", answer_pods("y'' = 2 y y'", "en")["General solution"]["items"][0]["caption"])
        en = answer("y' = (x + y)^2", "en")
        pod = next(p for p in en["pods"] if p["title"] == "General solution")
        self.assertIn("depends on", " ".join(s["text"] for s in pod["steps"]))


def answer_pods(query, lang):
    return {p["title"]: p for p in answer(query, lang)["pods"]}



class TenthRoundTests(unittest.TestCase):
    """Round 10: sequences from their terms, special functions, counting, quantiles and χ² tests, bits, planes and spheres,
    line integrals, regions and contour plots."""

    def test_sequences(self):
        self.assertEqual(texts(pods("terme suivant de 1, 1, 2, 3, 5, 8")[1]["Termes suivants"]), "13, 21, 34, …")
        self.assertIn("2^n - 1", texts(pods("1, 3, 7, 15, 31, ...")[1]["Terme général"]).replace("**", "^"))
        self.assertEqual(texts(pods("next terms of 2, 3, 5, 7, 11")[1]["Termes suivants"]), "13, 17, 19, …")
        self.assertEqual(texts(pods("suite géométrique 2, 6, 18, terme 10")[1]["Terme demandé"]), "u_10 = 118098")
        self.assertEqual(texts(pods("suite géométrique 2, 6, 18, 10e terme")[1]["Terme demandé"]), "u_9 = 39366")
        self.assertEqual(texts(answer_pods("geometric sequence 2, 6, 18, 10th term", "en")["Requested term"]), "a_10 = 39366")
        self.assertIn("59048", texts(pods("somme des 10 premiers termes de 2, 6, 18")[1]["Résultat"]))
        self.assertIn("83", texts(pods("suite arithmétique de premier terme 3 et de raison 4, terme 20")[1]["Terme demandé"]))

    def test_special_functions_and_counting(self):
        self.assertIn("16*x^5 - 20*x^3 + 5*x", texts(pods("polynôme de Tchebychev T5")[1]["Polynôme"]))
        self.assertIn("0.5671432904", texts(pods("W de Lambert de 1")[1]["Approximation décimale"]))
        self.assertIn("1.854074677", texts(pods("elliptic_k(1/2)")[1]["Approximation décimale"]))
        self.assertIn("0.5204998778", texts(pods("erf(0,5)")[1]["Résultat"]))
        self.assertIn("150", texts(pods("nombre de surjections de 5 éléments sur 3")[1]["Résultat"]))
        self.assertIn("35", texts(pods("combinaisons avec répétition de 3 parmi 5")[1]["Résultat"]))

    def test_statistics(self):
        self.assertEqual(texts(pods("quantile 0,975 de la loi de Student à 10 degrés de liberté")[1]["Quantile"]), "≈ 2.2281389")
        self.assertEqual(texts(pods("quantile 0,975 de la loi de Student à 10 degrés")[1]["Quantile"]), "≈ 2.2281389")
        self.assertIn("18.307038", texts(pods("quantile 0,95 de la loi du khi-deux à 10 degrés de liberté")[1]["Quantile"]))
        self.assertIn("13.919928", texts(pods("quantile 0,975 de la loi normale de moyenne 10 et d'écart type 2")[1]["Quantile"]))
        self.assertIn("1.959964", texts(pods("quantile 0,975 de la loi normale")[1]["Quantile"]))
        self.assertEqual(texts(pods("test du khi-deux sur 10, 20, 30 contre 20, 20, 20")[1]["Statistique du khi-deux"]), "χ² = 10")
        self.assertIn("5/9", texts(pods("test du khi-deux sur 10, 20, 30 contre 0.2, 0.3, 0.5")[1]["Statistique du khi-deux"]))
        p = pods("test du khi-deux [[10, 20], [30, 40]]")[1]
        self.assertIn("0.793651", texts(p["Résultat"]))
        self.assertEqual(texts(p["Effectifs attendus"]), "12, 18 ; 28, 42")
        self.assertIn("p ≥ 0,05", texts(p["Conclusion"]))

    def test_calendar_and_bits(self):
        self.assertEqual(texts(pods("combien de vendredis 13 en 2026")[1]["Nombre"]), "3")
        self.assertIn("13", texts(pods("0b1011 xor 0b0110")[1]["Résultat"]))
        self.assertIn("11111011", texts(pods("complément à deux de -5 sur 8 bits")[1]["Résultat"]))
        self.assertIn("100 (base 16)", texts(pods("FF + 1 en hexadécimal")[1]["Résultat"]))

    def test_geometry_and_line_integrals(self):
        self.assertIn("5/2", texts(pods("intersection des plans x + y + z = 6, x - y = 0, z = 1")[1]["Intersection"]))
        self.assertIn("(x - 1)^2", texts(pods("sphère de centre (1,2,3) et de rayon 2")[1]["Équation"]).replace("**", "^"))
        p = pods("intégrale curviligne de y dx + x dy sur le segment de (0,0) à (1,2)")[1]
        self.assertEqual(texts(p["Résultat"]), "I = 2")
        self.assertIn("φ = x*y", texts(p["Champ conservatif"]))
        self.assertIn("2*pi", texts(pods("intégrale curviligne de -y dx + x dy sur le cercle unité")[1]["Résultat"]))
        self.assertIn("5*sqrt(5)/12", texts(pods("intégrale curviligne de x ds sur y = x^2 de x = 0 à 1")[1]["Résultat"]))
        self.assertIn("= 1/2", texts(pods("produit infini de (1 - 1/n^2) pour n de 2 à oo")[1]["Résultat"]))

    def test_regions_and_contours(self):
        out, p = pods("tracer x^2 + y^2 < 4 et y > 0")
        plot = p["Région"]["plot"]
        self.assertEqual(plot["type"], "region")
        self.assertEqual(len(plot["layers"]), 1)
        out, p = pods("courbes de niveau de x^2 - y^2")
        plot = p["Courbes de niveau"]["plot"]
        self.assertEqual(plot["type"], "contour")
        self.assertIn(0, plot["levels"])
        self.assertIn("Contour plot", answer_pods("contour plot of x^2 - y^2", "en"))
        self.assertIn("Region", answer_pods("plot region y > x^2", "en"))
        self.assertEqual(texts(pods("maximiser x + 2y sous x + y ≤ 4, x ≥ 0, y ≥ 0")[1]["Optimum"]), "max = 8 | x = 0, y = 4")

    def test_small_fixes(self):
        self.assertIn("pi/6", texts(pods("angle de 30 degrés en radians")[1]["Résultat"]))
        self.assertIn("pi/6", texts(answer_pods("angle of 30 degrees in radians", "en")["Result"]))
        self.assertIn("common difference 4", texts(answer_pods("arithmetic sequence with first term 3 and common difference 4", "en")
                                                   ["Input interpretation"]))
        self.assertIn("ratio 1/2", texts(answer_pods("geometric sequence with first term 5 and ratio 1/2", "en")["Input interpretation"]))
        self.assertEqual(texts(pods("somme de x^n/n! pour n de 0 à oo")[1]["Interprétation"]), "Σ(n=0..oo) x^n/n!")
        self.assertEqual(texts(pods("quantile à 95 % de la loi normale")[1]["Interprétation"]), "q(0.95), X ~ N(0, 1²)")
        self.assertEqual(texts(pods("mobius(30)")[1]["Résultat"]), "μ(30) = -1")
        self.assertIn("Euler–Mascheroni constant", texts(answer_pods("euler gamma constant", "en")["Input interpretation"]))



class EleventhRoundTests(unittest.TestCase):
    """Round 11: textbook exercises (lycée, first year) written as in a worksheet."""

    def test_exercise_wording(self):
        self.assertEqual(texts(pods("Résoudre dans R l'équation x^2 - 5x + 6 = 0")[1]["Solutions"]), "x = 2 | x = 3")
        self.assertIn("3*x^2 - 3", texts(pods("Soit f(x) = x^3 - 3x + 1. Calculer f'(x).")[1]["Dérivée"]))
        self.assertIn("croissante sur ℝ", texts(pods("montrer que f(x) = x^3 + x est croissante")[1]["Sens de variation"]))
        self.assertIn("et sur", texts(pods("variations de 1/x")[1]["Sens de variation"]))
        d = pods("pour quelles valeurs de m l'équation x^2 + mx + 1 = 0 a-t-elle deux solutions")[1]
        self.assertIn("deux solutions réelles", texts(d["Discussion"]))
        self.assertEqual(texts(pods("résoudre cos(x) = -1 sur ]-π, π]")[1]["Nombre de solutions"]), "1")
        self.assertEqual(texts(pods("antécédents de 4 par f(x) = x^2")[1]["Solutions"]), "x = -2 | x = 2")
        self.assertIn("0.682 < x < 0.683", texts(pods("valeur approchée de la solution de x^3 + x - 1 = 0 à 10^-3 près")[1]["Encadrement"]))

    def test_equations_and_inequalities(self):
        self.assertEqual(texts(pods("résoudre e^(2x) = 5")[1]["Solutions"]).count("x ="), 1)
        self.assertEqual(texts(pods("à partir de quel n 0,9^n < 0,01")[1]["Valeurs entières"]), "n ≥ 44")
        self.assertIn("x^4 + 1 = (x^2 - sqrt(2)*x + 1)*(x^2 + sqrt(2)*x + 1)", texts(pods("factoriser x^4 + 1 dans R")[1]["Factorisation"]))
        self.assertIn("Non", texts(pods("17 est-il premier avec 51")[1]["Résultat"]))

    def test_sequences(self):
        p = pods("u_0 = 2, u_{n+1} = sqrt(u_n + 6), limite")[1]
        self.assertIn("3", texts(p["Limite"]))
        p = pods("Soit (u_n) définie par u_0 = 1 et u_{n+1} = 0,5 u_n + 2. Calculer u_1, u_2, u_3.")[1]
        self.assertIn("29/8", texts(p["Termes demandés"]))
        self.assertIn("4 - 3/2^n", texts(p["Solution"]))
        self.assertIn("raison 1/2", texts(pods("v_n = u_n - 4 avec u_{n+1} = 0.5 u_n + 2, montrer que v est géométrique")[1]["Résultat"]))
        self.assertIn("à partir du rang 5", texts(pods("la suite u_n = n^2 - 10n est-elle croissante")[1]["Sens de variation"]))
        self.assertIn("3", texts(pods("limite de (3n^2 + 1)/(n^2 - 2)")[1]["Limite"]))
        self.assertEqual(texts(pods("somme 1 + 2 + 4 + ... + 2^10")[1]["Résultat"]), "2047")
        self.assertIn("= 2", texts(pods("somme de la série 1/2^n")[1]["Résultat"]))

    def test_analysis(self):
        self.assertIn("-(x - pi/2) + (x - pi/2)^3/6", texts(pods("DL de cos(x) en π/2 à l'ordre 3")[1]["Développement en série"]))
        self.assertEqual(texts(pods("primitive F de f(x) = 2x telle que F(1) = 3")[1]["Résultat"]), "F(x) = x^2 + 2")
        p = pods("changement de variable u = sqrt(x) dans l'intégrale de 1/(1 + sqrt(x))")[1]
        self.assertIn("2*sqrt(x) - 2*log(sqrt(x) + 1)", texts(p["Résultat"]))
        self.assertIn("|z| = 2", texts(pods("module et argument de 1 + i√3")[1]["Module et argument"]))
        self.assertIn("cos(2*x)/2 + 1/2", texts(pods("linéariser cos^2(x)")[1]["Forme linéarisée"]))

    def test_geometry(self):
        self.assertIn("Oui", texts(pods("les vecteurs (1, 2, 3) et (2, 4, 6) sont-ils colinéaires")[1]["Résultat"]))
        self.assertIn("Oui", texts(pods("les points (1,2,3), (2,3,4), (3,4,5) sont-ils alignés")[1]["Résultat"]))
        self.assertEqual(texts(pods("équation du plan passant par A(1, 0, 0) de vecteur normal n(1, 2, 3)")[1]["Équation cartésienne"]),
                         "x + 2*y + 3*z = 1")
        p = answer_pods("intersection of the line x = 1 + t, y = 2t, z = 3 - t with the plane x + y + z = 6", "en")
        self.assertIn("(2, 2, 2)", texts(p["Intersection point"]))
        self.assertIn("rayon 2", texts(pods("ensemble des points M tels que |z - 1| = 2")[1]["Résultat"]))
        self.assertIn("x + y = 0", texts(pods("ensemble des points M d'affixe z tels que |z - 1| = |z + i|")[1]["Résultat"]))

    def test_probability_and_counting(self):
        self.assertEqual(texts(pods("P(A) = 0,3, P(B) = 0,5, A et B indépendants, calculer P(A ∩ B)")[1]["Résultat"]), "P(A∩B) = 3/20 = 0.15")
        self.assertEqual(texts(pods("P_A(B) sachant P(A ∩ B) = 0,12 et P(A) = 0,4")[1]["Résultat"]), "P(B|A) = 3/10 = 0.3")
        self.assertEqual(texts(pods("P(A|B) avec P(A) = 0.3, P(B|A) = 0.9, P(B|non A) = 0.2")[1]["Résultat"]), "P(A|B) = 27/41 ≈ 0.658537")
        self.assertIn("671/1296", texts(pods("probabilité d'obtenir au moins un 6 en lançant 4 dés")[1]["Probabilité"]))
        self.assertEqual(texts(pods("nombre de mains de 5 cartes avec exactement 2 as")[1]["Résultat"]), "103776")
        self.assertEqual(texts(answer_pods("number of ways to arrange 6 people around a round table", "en")["Result"]), "120")
        self.assertEqual(texts(pods("nombre de tirages pour que P(au moins un succès) > 0,99 avec p = 0,05")[1]["Résultat"]), "n ≥ 90")
        self.assertEqual(texts(pods("X uniforme sur {1, ..., 6}, E(X^2)")[1]["Résultat"]), "E(X^2) = 91/6")
        self.assertIn("4/9", texts(pods("inégalité de Bienaymé-Tchebychev avec V(X) = 4 et a = 3")[1]["Résultat"]))

    def test_probability_trees(self):
        out, p = pods("P(A|B) avec P(A) = 0.3, P(B|A) = 0.9, P(B|non A) = 0.2")
        tree = p["Arbre pondéré"]["plot"]
        self.assertEqual(tree["type"], "tree")
        a, not_a = tree["root"]["children"]
        self.assertEqual((a["plabel"], not_a["plabel"]), ("0.3", "0.7"))
        self.assertEqual([c["llabel"] for c in not_a["children"]], [r"P(\bar{A} \cap B) = 0.14", r"P(\bar{A} \cap \bar{B}) = 0.56"])
        self.assertEqual([c["hl"] for c in a["children"] + not_a["children"]], [True, False, True, False])   # the leaves in B
        p = pods("P(M1) = 0.5, P(M2) = 0.3, P(M3) = 0.2, P(D|M1) = 0.01, P(D|M2) = 0.02, P(D|M3) = 0.03, P(M2|D)")[1]
        self.assertEqual(texts(p["Résultat"]), "P(M2|D) = 6/17 ≈ 0.352941")
        self.assertEqual(len(p["Arbre pondéré"]["plot"]["root"]["children"]), 3)
        self.assertEqual(texts(pods("P(D) avec P(A1) = 0.6, P(A2) = 0.4, P(D|A1) = 0.1, P(D|A2) = 0.05")[1]["Résultat"]), "P(D) = 2/25 = 0.08")
        p = pods("arbre pour 3 épreuves de Bernoulli de paramètre 0,3")[1]
        self.assertEqual(texts(p["Loi du nombre de succès X"]).split(" | ")[1], "P(X = 1) = 0.441")
        self.assertIn("Probability tree", answer_pods("tree diagram for 3 coin tosses", "en"))
        self.assertNotIn("Arbre pondéré", pods("P(A ∪ B) avec P(A) = 0.4, P(B) = 0.5, P(A ∩ B) = 0.2")[1])

    def test_arctan_sums_and_proofs(self):
        p = pods("arctan(1) + arctan(2) + arctan(3)")[1]
        self.assertEqual(texts(p["Résultat"]), "pi")
        self.assertIn("tan S = 0", texts(p["Justification"]))
        self.assertEqual(texts(pods("4 arctan(1/5) - arctan(1/239)")[1]["Résultat"]), "pi/4")
        self.assertEqual(texts(pods("arctan(2) + arctan(1/2)")[1]["Résultat"]), "pi/2")
        self.assertEqual(texts(pods("simplifier arctan(1/2) + arctan(1/3)")[1]["Forme simplifiée"]), "pi/4")
        proof = texts(pods("v_n = u_n - 4 avec u_{n+1} = 0.5 u_n + 2, montrer que v est géométrique")[1]["Démonstration"])
        self.assertIn("(u_n/2 + 2) - 4", proof)
        self.assertIn("(1/2) × (u_n - 4)", proof)

    def test_rates(self):
        self.assertIn("8.447", texts(pods("taux d'évolution moyen annuel pour une hausse de 50 % en 5 ans")[1]["Résultat"]))
        self.assertEqual(texts(pods("coefficient multiplicateur associé à une baisse de 15 %")[1]["Résultat"]), "0.85")
        self.assertEqual(texts(pods("prix initial si le prix après une hausse de 20 % est de 60 €")[1]["Résultat"]), "50 €")



class InductionTests(unittest.TestCase):
    """Round 12: proofs by induction (sums, divisibility, inequalities in n, recurrent sequences), fixed-point limits."""

    def test_sums(self):
        p = pods("Montrer par récurrence que pour tout n ≥ 1, 1 + 2 + ... + n = n(n+1)/2")[1]
        self.assertEqual(texts(p["Résultat"]), "La propriété P(n) est vraie pour tout entier n ≥ 1.")
        self.assertEqual(texts(p["Initialisation"]), "n = 1 : 1 = 1")
        self.assertIn("(n + 1)*(n + 2)/2", texts(p["Hérédité"]))
        self.assertIn("Conclusion", p)
        p = pods("montrer par récurrence que 1^2 + 2^2 + ... + n^2 = n(n+1)(2n+1)/6")[1]
        self.assertIn("(n + 1)*(n + 2)*(2*n + 3)/6", texts(p["Hérédité"]))
        p = pods("montrer par récurrence que 1 + 2 + ... + n = n^2")[1]
        self.assertIn("fausse", texts(p["Résultat"]))
        self.assertEqual(texts(p["Contre-exemple"]), "n = 2 : S = 3 ≠ 4")

    def test_divisibility(self):
        p = pods("Démontrer par récurrence que pour tout entier naturel n, 7^n - 1 est divisible par 6")[1]
        self.assertEqual(texts(p["Initialisation"]), "n = 0 : 7^0 - 1 = 0 = 6 × 0")
        self.assertIn("= 7(7^n - 1) + 6", texts(p["Hérédité"]))
        self.assertIn("6(7*k + 1)", texts(p["Hérédité"]))
        self.assertIn("(n + 1)^3 - (n + 1)", texts(pods("montrer par récurrence que 3 divise n^3 - n")[1]["Hérédité"]))
        self.assertIn("vraie", texts(pods("montrer par récurrence que 3^(2n) - 2^n est divisible par 7")[1]["Résultat"]))
        p = pods("montrer par récurrence que 4^n + 1 est divisible par 3")[1]
        self.assertIn("n = 0", texts(p["Résultat"]))

    def test_inequalities(self):
        p = pods("montrer par récurrence que pour tout n ≥ 4, 2^n ≥ n^2")[1]
        self.assertEqual(texts(p["Résultat"]), "La propriété P(n) est vraie pour tout entier n ≥ 4.")
        self.assertIn("2·n^2 - (n + 1)^2 = n^2 - 2*n - 1", texts(p["Hérédité"]))
        self.assertIn("(n + 1)! ≥ 2^n", texts(pods("montrer par récurrence que n! ≥ 2^(n-1) pour tout n ≥ 1")[1]["Hérédité"]))
        p = pods("montrer par récurrence que 2^n ≥ n^2")[1]
        self.assertIn("n = 3", texts(p["Résultat"]))
        self.assertEqual(texts(p["Contre-exemple"]), "n = 3 : 8 < 9")

    def test_sequences(self):
        p = pods("u_0 = 2, u_{n+1} = sqrt(u_n + 6), montrer par récurrence que 0 ≤ u_n < 3")[1]
        self.assertEqual(texts(p["Initialisation"]), "u_0 = 2, 0 ≤ 2 < 3")
        self.assertIn("f(0) ≤ u_(n+1) < f(3)", texts(p["Hérédité"]))
        p = pods("Soit (u_n) définie par u_0 = 1 et u_{n+1} = 0,5 u_n + 2. Montrer par récurrence que pour tout n, 0 ≤ u_n ≤ u_{n+1} ≤ 4.")[1]
        self.assertEqual(texts(p["Initialisation"]), "u_0 = 1, u_1 = 5/2, 0 ≤ 1 ≤ 5/2 ≤ 4")
        self.assertIn("f(0) ≤ u_(n+1) ≤ u_(n+2) ≤ f(4)", texts(p["Hérédité"]))
        p = pods("montrer par récurrence que u_n = 4 - 3/2^n avec u_0 = 1 et u_{n+1} = 0.5 u_n + 2")[1]
        self.assertIn("4 - 3/(2^(n + 1))", texts(p["Hérédité"]))

    def test_fixed_point_limit(self):
        lim = texts(pods("u_0 = 2, u_{n+1} = sqrt(u_n + 6), limite")[1]["Limite"])
        self.assertIn("2 ≤ u_n ≤ u_(n+1) ≤ 3", lim)
        self.assertIn("croissante et majorée par 3", lim)
        self.assertIn("décroissante et minorée par 3", texts(pods("u_0 = 5, u_{n+1} = sqrt(u_n + 6), limite")[1]["Limite"]))

    def test_english(self):
        p = answer_pods("prove by induction that 2^n >= n + 1 for all n ≥ 0", "en")
        self.assertEqual(texts(p["Result"]), "P(n) holds for every integer n ≥ 0.")
        self.assertIn("Base case", p)
        self.assertIn("Inductive step", p)
        p = answer_pods("show by induction that 7^n - 1 is divisible by 6", "en")
        self.assertIn("there is an integer k", texts(p["Inductive step"]))
        self.assertIn("monotone convergence theorem", texts(answer_pods("u_0 = 2, u_{n+1} = sqrt(u_n + 6), limit", "en")["Limit"]))


class NormalConventionTests(unittest.TestCase):
    """N(a, b): b is the standard deviation (R, SciPy, Excel), with a warning that gives the other reading."""

    WARN = "Avertissement : N(μ, σ) ou N(μ, σ²) ?"

    def test_bare_parameter_is_the_standard_deviation(self):
        out, p = pods("X suit une loi normale N(10, 4), P(X < 12)")
        self.assertIn("≈ 0.69146", texts(p["Probabilité"]))
        self.assertTrue(p[self.WARN].get("warn"))
        self.assertIn("l'écart type vaut 2 et P(X < 12) ≈ 0.8413", texts(p[self.WARN]))
        self.assertIn("√15 ≈ 3.873", texts(pods("X ~ N(100, 15), P(X > 130)")[1][self.WARN]))
        self.assertIn("q ≈ 106.37", texts(pods("quantile à 95 % de N(100, 15)")[1][self.WARN]))
        en = answer_pods("90th percentile of N(100, 15)", "en")
        self.assertIn("as in R, SciPy, Excel or Mathematica", texts(en["Warning: N(μ, σ) or N(μ, σ²)?"]))
        self.assertIn("≈ 0.40129", texts(answer_pods("normal distribution N(50, 16), P(X < 46)", "en")["Probability"]))

    def test_explicit_forms(self):
        for q in ["X ~ N(50, σ = 4), P(X < 46)", "X ~ N(μ = 50, σ² = 16), P(X < 46)", "X ~ N(50, sigma^2 = 16), P(X < 46)",
                  "loi normale d'espérance 50 et de variance 16, P(X < 46)"]:
            out, p = pods(q)
            self.assertIn("≈ 0.15865", texts(p["Probabilité"]), q)
            self.assertNotIn(self.WARN, p, q)
        self.assertNotIn(self.WARN, pods("X ~ N(0, 1), P(X < 1.96)")[1])
        self.assertNotIn(self.WARN, pods("loi normale de moyenne 100 et d'écart-type 15, P(X > 130)")[1])

    def test_square_is_the_variance(self):
        out, p = pods("X ~ N(100, 15^2), P(X > 130)")
        self.assertIn("≈ 0.02275", texts(p["Probabilité"]))
        self.assertIn("Lu comme l'écart type σ = 225, il donnerait P(X > 130) ≈ 0.447", texts(p[self.WARN]))


class HomeworkTests(unittest.TestCase):
    """Round 12: English homework (US algebra to AP Calculus and Statistics, UK GCSE and A level), identities with proof."""

    def en(self, query):
        return answer_pods(query, "en")

    def test_identities(self):
        p = self.en("verify the identity sin(x)^2/(1 - cos(x)) = 1 + cos(x)")
        self.assertEqual(texts(p["Result"]), "The identity holds wherever both sides are defined.")
        self.assertEqual(texts(p["Proof"]), "sin(x)^2/(1 - cos(x)) = (1 - cos(x)^2)/(1 - cos(x)) | = ((1 - cos(x))*(cos(x) + 1))/(1 - cos(x)) | = cos(x) + 1")
        self.assertIn("= 1/(sin(x)*cos(x))", texts(self.en("verify the identity tan(x) + cot(x) = sec(x)csc(x)")["Proof"]))
        self.assertIn("2*cos(x)^2 - 1", texts(self.en("prove that cos(2x) = 1 - 2sin(x)^2")["Proof"]))
        self.assertIn("= sin(2*x) + 1", texts(self.en("verify (sin(x) + cos(x))^2 = 1 + sin(2x)")["Proof"]))
        self.assertIn("The difference is zero", texts(self.en("prove that (1 + sin(x))/cos(x) = cos(x)/(1 - sin(x))")["Proof"]))
        self.assertEqual(texts(self.en("show that sin(x) + cos(x) = 1")["Counterexample"]), "x = pi/4: sqrt(2) ≠ 1")
        self.assertEqual(texts(self.en("simplify tan(x) + cot(x) - sec(x)csc(x)")["Simplified form"]), "0")
        p = pods("montrer que tan(x) + 1/tan(x) = 1/(sin(x)cos(x))")[1]
        self.assertIn("= (sin(x)^2 + cos(x)^2)/(sin(x)*cos(x))", texts(p["Démonstration"]))
        self.assertEqual(texts(self.en("find tan(2θ) if tan θ = 3/4")["Result"]), "24/7")

    def test_triangles_and_conics(self):
        self.assertIn("c = sqrt(39)", texts(self.en("law of cosines a = 5, b = 7, C = 60°")["Triangle"]))
        p = self.en("solve the triangle a = 7, b = 10, A = 30°")
        self.assertIn("c = 2*sqrt(6) + 5*sqrt(3)", texts(p["Triangle 1"]))
        self.assertIn("c = -2*sqrt(6) + 5*sqrt(3)", texts(p["Triangle 2"]))
        self.assertIn("(-4, 0), (4, 0)", texts(self.en("foci of the ellipse x^2/25 + y^2/9 = 1")["Key features"]))
        self.assertIn("x^2 = 8*y | V = (0, 0) | F = (0, 2) | y = -2", texts(self.en("focus and directrix of the parabola y = x^2/8")["Key features"]))
        self.assertIn("(y - 1)^2 = 4 (x + 2)", texts(self.en("focus of the parabola (y - 1)^2 = 4(x + 2)")["Key features"]))

    def test_polar_and_parametric(self):
        self.assertEqual(texts(self.en("convert (1, sqrt(3)) to polar coordinates")["Polar coordinates"]), "(r, θ) = (2, pi/3)")
        self.assertEqual(texts(self.en("convert r = 2 sin(theta) to rectangular form")["Standard form"]), "x^2 + y^2 - 2*y = 0")
        self.assertEqual(texts(self.en("dy/dx for the parametric curve x = t^2, y = t^3")["Derivative"]), "dy/dx = (3*t^2)/(2*t) = 3*t/2")
        self.assertIn("A = pi", texts(self.en("area inside r = 2cos(theta)")["Area"]))
        self.assertEqual(texts(pods("coordonnées polaires de (1, sqrt(3))")[1]["Coordonnées polaires"]), "(r, θ) = (2, pi/3)")

    def test_calculus(self):
        self.assertEqual(texts(self.en("is f(x) = |x| differentiable at 0")["Result"]), "No: the left and right derivatives differ (corner).")
        self.assertIn("c = 2*sqrt(3)/3", texts(self.en("find c guaranteed by the mean value theorem for x^3 on [0, 2]")["Values of c"]))
        self.assertEqual(texts(pods("accroissements finis pour x^2 sur [1, 3]")[1]["Valeurs de c"]), "c = 2")
        self.assertIn("sqrt(4.1) ≈ L(4.1) = 81/40", texts(self.en("use a linear approximation of sqrt(x) at x = 4 to estimate sqrt(4.1)")["Estimate"]))
        p = self.en("v(t) = 3t^2 - 2t, find the displacement from t = 0 to t = 2")
        self.assertEqual(texts(p["Displacement"]), "∫ v dt = 4")
        self.assertEqual(texts(p["Distance traveled"]), "∫ |v| dt = 116/27")
        self.assertIn("v(t) = s'(t) = 3*t^2 - 12*t + 9", texts(self.en("s(t) = t^3 - 6t^2 + 9t, find the velocity and acceleration")["Velocity"]))
        self.assertEqual(texts(self.en("d/dx of the integral from 0 to x of sin(t^2) dt")["Result"]), "sin(x^2)")
        self.assertIn("lim(x→-∞) = +∞", texts(self.en("end behavior of f(x) = -2x^3 + x")["End behavior"]))
        self.assertEqual(texts(self.en("suvat u = 2, a = 3, t = 4, find s")["Result"]), "s = 32 m")

    def test_series_and_odes(self):
        self.assertIn("I = [1, 3[", texts(self.en("interval of convergence of sum (x - 2)^n/n")["Interval of convergence"]))
        self.assertIn("I = [0, 1]", texts(self.en("interval of convergence of sum (2x - 1)^n/n^2")["Interval of convergence"]))
        self.assertEqual(texts(self.en("sum of the infinite geometric series 8 + 4 + 2 + ...")["Result"]), "16")
        self.assertEqual(texts(pods("somme de la série géométrique 8 + 4 + 2 + ...")[1]["Résultat"]), "16")
        self.assertEqual(texts(pods("somme de 1 + 2 + ... + 10")[1]["Résultat"]), "55")
        self.assertIn("a_n = 5*(4/5)^(n - 1)", texts(self.en("a geometric series has first term 5 and common ratio 0.8, find the sum to infinity")["General term"]))
        self.assertEqual(texts(self.en("Euler's method for dy/dx = x + y, y(0) = 1, h = 0.1, 3 steps")["Approximate value"]), "y(0.3) ≈ 1.362")
        self.assertEqual(texts(self.en("logistic growth dP/dt = 0.1P(1 - P/1000), P(0) = 100")["Solution"]), "P(t) = 1000*exp(t/10)/(exp(t/10) + 9)")

    def test_statistics(self):
        self.assertEqual(texts(self.en("90th percentile of the normal distribution with mean 100 and sd 15")["Quantile"]), "≈ 119.22327")
        p = self.en("one sample t test with mean 52, hypothesized mean 50, s = 5, n = 25")
        self.assertEqual(texts(p["Test statistic"]), "t ≈ 2, df = 24")
        self.assertEqual(texts(p["p-value"]), "p ≈ 0.0569398")
        p = self.en("hypothesis test binomial B(20, 0.3), X = 10, 5% significance, one tailed")
        self.assertEqual(texts(p["p-value"]), "P(X ≥ 10) ≈ 0.0479619")
        self.assertEqual(texts(p["Critical region"]), "X ≥ 10")
        self.assertIn("z ≈ 2.19089", texts(self.en("two proportion z test 45 out of 100 vs 30 out of 100")["Test statistic"]))
        self.assertIn("E ≈ 0.0309898", texts(self.en("margin of error for p = 0.5, n = 1000 at 95% confidence")["Margin of error"]))
        self.assertIn("n = 1068", texts(self.en("sample size for a margin of error of 0.03 at 95% confidence")["Sample size"]))
        self.assertEqual(texts(self.en("expected value of X with values 0, 1, 2 and probabilities 0.2, 0.5, 0.3")["Expected value"]), "E(X) = 11/10 = 1.1")
        self.assertIn("Yes", texts(self.en("are A and B independent if P(A) = 0.5, P(B) = 0.4, P(A and B) = 0.2")["Result"]))

    def test_wording(self):
        self.assertEqual(texts(self.en("x-intercept and y-intercept of 2x + 3y = 6")["Intercepts"]), "(3, 0) | (0, 2)")
        self.assertEqual(texts(self.en("after a 20% discount a coat costs £64, what was the original price")["Result"]), "80")
        self.assertIn("2^3 × 3^2 × 5", texts(self.en("write 360 as a product of prime factors")["Prime factorization"]))
        self.assertIn("4.5 × 10^-4", texts(self.en("write 0.00045 in standard form")["Scientific notation"]))
        self.assertIn("t = (-u + v)/a", texts(self.en("rearrange v = u + at to make t the subject")["Solutions"]))
        self.assertIn("Yes: P(2) = 0", texts(self.en("show that (x - 2) is a factor of x^3 - 3x^2 + 4")["Result"]))
        self.assertIn("y = 3/2 - x/2", texts(self.en("equation of the normal to y = x^2 at (1, 1)")["Normal line"]))
        self.assertIn("x = 30°", texts(self.en("solve 2 sin x = 1 for 0 ≤ x ≤ 360°")["Solutions"]))
        self.assertIn("x = 4*pi/3", texts(self.en("solve 2cos^2(x) - cos(x) - 1 = 0 for 0 ≤ x < 2π")["Solutions in the interval"]))


class ThirteenthRoundTests(unittest.TestCase):
    """Round 13: complex analysis, Fourier series, bilinear algebra (L2), lycée physics and chemistry."""

    def fr(self, query):
        return answer_pods(query, "fr")

    def en(self, query):
        return answer_pods(query, "en")

    def test_singularities_and_residues(self):
        self.assertEqual(texts(self.fr("nature de la singularité de sin(z)/z en 0")["Nature"]),
                         "Singularité apparente (effaçable) : f se prolonge par 1.")
        self.assertEqual(texts(self.fr("ordre du pôle de 1/(z-1)^3 en 1")["Ordre du pôle"]), "Pôle d'ordre 3.")
        self.assertEqual(texts(self.en("residue of e^(1/z) at 0")["Residue"]), "Res = 1")
        self.assertEqual(texts(self.fr("résidus de 1/(z^2+1)")["Singularités"]), "z = -I : pôle simple, Res = I/2 | z = I : pôle simple, Res = -I/2")

    def test_laurent_and_contours(self):
        self.assertEqual(texts(self.fr("série de Laurent de 1/((z-1)(z-2)) sur 1 < |z| < 2")["Série de Laurent"]),
                         "f(z) = -Σ_(n≥0) 2^(-n - 1)*z^n - Σ_(n≥0) z^(-n - 1)")
        self.assertEqual(texts(self.fr("intégrale de 1/(z^2+1) sur le cercle |z| = 2")["Résultat"]), "∮ f(z) dz = 0")
        self.assertEqual(texts(self.en("contour integral of 1/z around the unit circle")["Result"]), "∮ f(z) dz = 2*I*pi")

    def test_holomorphy(self):
        self.assertIn("f'(z) = 2*z", texts(self.fr("f(z) = z^2 est-elle holomorphe")["Holomorphe ?"]))
        self.assertTrue(texts(self.en("is f(z) = conj(z) analytic")["Holomorphic?"]).startswith("No."))
        self.assertEqual(texts(self.fr("conjuguée harmonique de u = x^2 - y^2")["Conjuguée harmonique"]), "v(x, y) = 2*x*y + C")
        self.assertEqual(texts(self.fr("partie réelle et imaginaire de e^(iz)")["Parties réelle et imaginaire"]),
                         "Re f = exp(-y)*cos(x) | Im f = exp(-y)*sin(x)")
        self.assertIn("log(2)/2 + I*pi/4", texts(self.en("principal value of log(1+i)")["Principal value"]))

    def test_fourier_series(self):
        self.assertIn("b_(2k+1) = 4/(pi*(2*k + 1)), b_(2k) = 0", texts(self.fr("série de Fourier du signal carré")["Coefficients"]))
        self.assertIn("Σ_(n≥1) 1/n^2 = pi^2/6", texts(self.fr("égalité de Parseval pour f(x) = x sur [-pi, pi]")["Égalité de Parseval"]))
        self.assertEqual(texts(self.en("Fourier cosine series of x on [0, pi]")["Fourier series"]),
                         "f(x) ~ pi/2 + Σ_(n≥1) 2*((-1)^n - 1)*cos(n*x)/(pi*n^2)")
        c = texts(self.fr("développement en série de Fourier de |sin x|")["Coefficients"])
        self.assertIn("a_1 = 0", c)
        self.assertIn("a_(2k) = -4/(pi*(4*k^2 - 1))", c)

    def test_quadratic_forms(self):
        self.assertEqual(texts(self.fr("signature de q(x,y,z) = x^2 + y^2 - z^2 + 2xz")["Signature"]), "(2, 1)")
        self.assertEqual(texts(self.fr("réduction de Gauss de x^2 + 4xy + y^2")["Réduction de Gauss"]), "q = (x + 2*y)² - 3·y²")
        self.assertEqual(texts(self.en("matrix of the quadratic form 2x^2 + 2xy + y^2")["Matrix of the quadratic form"]), "[[2, 1], [1, 1]]")
        self.assertIn("D = [[1, 0], [0, 3]]", texts(self.fr("diagonaliser en base orthonormée [[2,1],[1,2]]")["Diagonalisation orthogonale"]))

    def test_inner_products(self):
        p = self.fr("projection orthogonale de (1,2,3) sur le plan x + y + z = 0")
        self.assertEqual(texts(p["Projection"]), "(-1, 0, 1)")
        self.assertIn("d = 2*sqrt(3)", texts(p["Distance au plan"]))
        self.assertEqual(texts(self.en("orthogonal complement of span{(1,1,0)}")["Basis of the orthogonal complement"]), "(-1, 1, 0) | (0, 0, 1)")
        self.assertEqual(texts(self.fr("produit scalaire de x et x^2 sur [0,1]")["Produit scalaire"]), "⟨f, g⟩ = 1/4")
        self.assertEqual(texts(self.en("Gram-Schmidt on 1, x, x^2 on [-1, 1]")["Orthonormal basis"]),
                         "e1 = sqrt(2)/2 | e2 = sqrt(6)*x/2 | e3 = sqrt(10)*(3*x^2 - 1)/4")

    def test_polar_double_integrals(self):
        self.assertEqual(texts(self.fr("intégrale double de x^2 + y^2 sur le disque unité")["Résultat"]), "∬ f dx dy = pi/2")
        self.assertEqual(texts(self.en("double integral of e^(-x^2-y^2) over the disk of radius 2")["Result"]), "∬ f dx dy = pi*(1 - exp(-4))")

    def test_waves_and_sound(self):
        self.assertEqual(texts(self.fr("longueur d'onde d'un son de 440 Hz dans l'air")["Longueur d'onde"]), "≈ 0.772727 m")
        self.assertEqual(texts(self.fr("niveau sonore de deux sources de 60 dB")["Niveau sonore total"]), "≈ 63.0103 dB")
        self.assertEqual(texts(self.en("sound level of two 60 dB sources")["Total sound level"]), "≈ 63.0103 dB")
        self.assertEqual(texts(self.fr("niveau sonore à 10 m d'une source de 80 dB à 1 m")["Niveau sonore"]), "≈ 60 dB")
        self.assertEqual(texts(self.fr("intensité sonore pour 60 dB")["Intensité sonore"]), "0.000001 W/m²")

    def test_optics_and_mechanics(self):
        self.assertEqual(texts(self.fr("vergence d'une lentille de focale 20 cm")["Vergence"]), "5 δ")
        self.assertEqual(texts(self.en("speed of light in glass")["Speed"]), "≈ 1.99862 × 10^8 m/s")
        self.assertEqual(texts(self.fr("deuxième loi de Newton avec F = 10 N et m = 2 kg")["Accélération"]), "5 m/s²")
        self.assertEqual(texts(self.en("momentum of a 2 kg mass at 3 m/s")["Momentum"]), "6 kg·m/s")
        self.assertEqual(texts(self.fr("hauteur de chute en 2 s")["Hauteur de chute"]), "19.6133 m")
        self.assertEqual(texts(self.fr("vitesse après 3 s de chute libre")["Vitesse atteinte"]), "29.41995 m/s")
        self.assertEqual(texts(self.fr("champ électrique d'une charge de 1 µC à 10 cm")["Champ électrique"]), "≈ 898755 V/m")
        self.assertEqual(texts(self.fr("demi-vie du carbone 14")["Demi-vie"]), "5730 ans")
        self.assertEqual(texts(self.en("half-life of carbon 14")["Half-life"]), "5730 years")

    def test_progress_tables(self):
        self.assertEqual(texts(self.fr("réactif limitant de 2H2 + O2 -> 2H2O avec 3 mol de H2 et 1 mol de O2")["Réactif limitant"]),
                         "O2 est entièrement consommé en premier. | x_max = 1 mol")
        self.assertEqual(texts(self.fr("tableau d'avancement de N2 + 3H2 -> 2NH3 avec 1 mol de N2 et 2 mol de H2")["Tableau d'avancement"]),
                         "initial : N2 = 1, H2 = 2, NH3 = 0 ; en cours : N2 = 1 - x, H2 = 2 - 3x, NH3 = 2x ; final : N2 = 1/3, H2 = 0, NH3 = 4/3")
        self.assertEqual(texts(self.en("limiting reagent of N2 + 3H2 -> 2NH3 with 14 g N2 and 4 g H2")["Limiting reagent"]),
                         "N2 is used up first. | x_max = 0.49975 mol")

    def test_solutions(self):
        self.assertIn("10 mL", texts(self.fr("volume de solution mère à 0,1 mol/L pour préparer 100 mL à 0,01 mol/L")["Volume de solution mère"]))
        self.assertEqual(texts(self.en("dilute a 0.1 mol/L solution 10 times")["Final concentration"]), "c_f = 0.01 mol/L")
        self.assertEqual(texts(self.fr("titrage de 20 mL d'acide par de la soude à 0,1 mol/L, équivalence à 12 mL")["Concentration de la solution titrée"]),
                         "c_a = 0.06 mol/L")
        self.assertIn("20 mL", texts(self.en("titration equivalence: 10 mL of 0.1 M HCl with 0.05 M NaOH")["Equivalence volume"]))
        self.assertEqual(texts(self.fr("nombre de molécules dans 18 g d'eau")["Nombre d'entités"]), "N ≈ 6.01713 × 10^23")
        self.assertEqual(texts(self.fr("absorbance pour epsilon = 100, l = 1 cm, c = 0,01 mol/L")["Absorbance"]), "A = 1")
        self.assertIn("62.5 %", texts(self.fr("rendement d'une synthèse : 5 g obtenus pour 8 g attendus")["Rendement"]))
        self.assertEqual(texts(self.en("pKa of ammonium")["pKa"]), "pKa = 9.25")
        self.assertEqual(texts(self.fr("pH d'un tampon avec pKa = 4,8, [A-] = 0,1 et [AH] = 0,2")["pH"]), "pH ≈ 4.49897")
        self.assertIn("≈ 48.7477 L", texts(self.fr("volume de 2 mol de gaz à 20 °C et 1 bar")["Volume"]))


class Round13FinishTests(unittest.TestCase):
    """After round 13: Laurent plot, Fourier coefficients step by step, narrow progress table, English numbers and
    chemistry phrasings, French queries in the English interface."""

    def steps(self, query, lang, title):
        pod = answer_pods(query, lang)[title]
        return " ".join((s.get("text") or "") + " " + (s.get("latex") or "") for s in pod.get("steps", []))

    def test_laurent_plot(self):
        pod = answer_pods("série de Laurent de 1/(z(z-1)) en 0", "fr")["Sur l'axe réel"]
        self.assertEqual(pod["plot"]["type"], "line")
        self.assertIn("0 < |z| < 1", texts(pod))

    def test_fourier_steps(self):
        s = self.steps("série de Fourier de x^2 sur [-pi, pi]", "fr", "Coefficients")
        self.assertIn("f est paire", s)
        self.assertIn("Intégration par parties 2 fois", s)
        self.assertIn(r"a_n = \frac{2}{\pi} \cdot", s)
        s = self.steps("Fourier series of |sin x|", "en", "Coefficients")
        self.assertIn("Turn the product into a sum (for n ≠ 1", s)
        self.assertIn("For n = 1, the general formula does not apply", s)
        self.assertIn("Deux intégrations par parties", self.steps("série de Fourier de e^x sur [-pi, pi]", "fr", "Coefficients"))

    def test_narrow_progress_table(self):
        it = answer_pods("réactif limitant de 2H2 + O2 -> 2H2O avec 3 mol de H2 et 1 mol de O2", "fr")["Tableau d'avancement"]["items"][0]
        self.assertTrue(it["narrow"].startswith(r"\begin{array}{l|ccc}"))
        self.assertIn(r"\mathrm{O_{2}} & 1 & 1 - x & 0", it["narrow"])
        table = texts(answer_pods("limiting reagent of N2 + 3H2 -> 2NH3 with 14 g N2 and 4 g H2", "en")["Progress table"])
        self.assertIn("during: N2 = 0.49975 - x, H2 = 1.98413 - 3x", table)

    def test_english_numbers(self):
        self.assertEqual(texts(answer_pods("15% of 2,500", "en")["Result"]), "375")
        self.assertEqual(texts(answer_pods("1,000,000 / 8", "en")["Result"]), "125000")
        self.assertEqual(texts(answer_pods("gcd(12,180)", "en")["Result"]), "12")
        self.assertEqual(texts(answer_pods("0,5 + 1", "en")["Result"]), "1.5")
        self.assertIn("count = 2", texts(answer_pods("3,5", "en")["Statistics"]))
        out = answer("derivative of (x^2, 5x)", "en")
        self.assertNotIn("Internal error", out.get("error") or "")

    def test_french_query_in_english_interface(self):
        self.assertEqual(texts(answer_pods("diluer 10 fois une solution à 0,1 mol/L", "en")["Final concentration"]), "c_f = 0.01 mol/L")
        self.assertEqual(texts(answer_pods("pH d'une solution d'acide chlorhydrique à 0,01 mol/L", "en")["pH"]), "2")

    def test_english_chemistry(self):
        self.assertEqual(texts(answer_pods("pH of a 0.01 mol/L HCl solution", "en")["pH"]), "2")
        self.assertEqual(texts(answer_pods("mass concentration of 5 g of NaCl in 200 mL", "en")["Mass concentration"]), "25 g/L")
        self.assertIn("mol/L", texts(answer_pods("molar concentration of 5.85 g of NaCl in 500 mL", "en")["Molar concentration"]))
        self.assertIn("mol", texts(answer_pods("number of moles in 18 g of H2O", "en")["Amount of substance"]))
        self.assertEqual(texts(answer_pods("pH of a buffer of 0.2 M ammonia and 0.1 M ammonium chloride", "en")["pH"]), "pH ≈ 9.55103")
        self.assertEqual(texts(answer_pods("absorbance 0.5 with molar absorptivity 1000 L/mol/cm and path length 1 cm", "en")["Concentration"]),
                         "c = 0.0005 mol/L")


class NarrowLayoutTests(unittest.TestCase):
    """Narrow forms of wide tables (item or step key "narrow") and formulas written so that they can break."""

    def item(self, query, lang, title):
        return answer_pods(query, lang)[title]["items"][0]

    def test_transpose(self):
        from symbolic.steps.core import transpose_array
        self.assertEqual(transpose_array(r"\begin{array}{c|ccc}x & 0 &  & 1 \\ \hline f & 1 & \nearrow & 2\end{array}"),
                         r"\begin{array}{l|c}x & f \\ \hline 0 & 1 \\  & \nearrow \\ 1 & 2\end{array}")
        self.assertIsNone(transpose_array(r"\frac{1}{2}"))

    def test_tables(self):
        self.assertIn(r"-1 & 0 & 2", self.item("tableau de variations de x^3 - 3x", "fr", "Tableau de variations")["narrow"])
        self.assertIn(r"x & x - 2 & x - 3", self.item("signe de x^2 - 5x + 6", "fr", "Tableau de signes")["narrow"])
        steps = answer_pods("x^2 - 3x < 4", "fr")["Solution"]["steps"]
        self.assertTrue(any(s.get("narrow", "").startswith(r"\begin{array}{l|cc|c}") for s in steps))
        self.assertIn("x_i & n_i & f_i", self.item("fréquences de 1, 2, 2, 3, 3, 3", "fr", "Tableau des fréquences")["narrow"])
        self.assertIn("1.2599210499", self.item("méthode de Newton pour x^3 - 2 = 0", "fr", "Itérations")["narrow"])
        self.assertIn(r"192\,588 \\", self.item("mensualité d'un prêt de 200000 € à 3 % sur 20 ans", "fr", "Tableau d'amortissement")["narrow"])

    def test_breakable_formulas(self):
        self.assertIn(r"\allowbreak", self.item("numéro atomique de l'or", "fr", "Configuration électronique")["latex"])
        self.assertEqual(texts(answer_pods("u_{n+2} = u_{n+1} + u_n, u_0 = 0, u_1 = 1", "fr")["Solution"]),
                         "u(n) = -sqrt(5)*(1/2 - sqrt(5)/2)^n/5 + sqrt(5)*(1/2 + sqrt(5)/2)^n/5")
        steps = answer_pods("distance entre Paris et Tokyo", "fr")["Distance à vol d'oiseau"]["steps"]
        self.assertTrue(any((s.get("latex") or "").startswith(r"d = 2R\arcsin\sqrt{h},\quad h =") for s in steps))


class CourseMethodsTests(unittest.TestCase):
    """Number theory, linear algebra and vector calculus asked by name, ODE methods, p-values, generating functions,
    shortest paths, more physics formulas, kitchen measures (probe of 191 queries, 59 failures fixed)."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_number_theory(self):
        self.assertEqual(self.first("gcd of 12,18", "en")[1], "6")
        self.assertEqual(self.first("gcd of 1,000, 18", "en")[1], "2")
        self.assertEqual(self.first("ppcm 4 6 10")[1], "60")
        self.assertEqual(self.first("deux derniers chiffres de 3^100")[1], "01")
        self.assertIn("Oui", self.first("561 est-il un nombre de Carmichael")[1])
        self.assertIn("No:", self.first("is 563 a Carmichael number", "en")[1])
        self.assertIn("Yes", self.first("are 220 and 284 amicable", "en")[1])
        method = answer_pods("petit théorème de Fermat pour 2^100 mod 13", "fr")["Méthode"]
        self.assertIn("2^100 = (2^12)^8 × 2^4 ≡ 2^4 = 16 ≡ 3 (mod 13)", texts(method))
        self.assertIn("2^3 × 11 × 23", self.first("décomposition de 2024 en facteurs premiers")[1])

    def test_linear_algebra(self):
        self.assertIn("Oui : la famille est liée", self.first("les vecteurs (1,2,3), (4,5,6), (7,8,9) sont-ils liés")[1])
        self.assertIn("Oui : la famille est libre", self.first("les vecteurs (1,0), (0,1) sont-ils libres")[1])
        self.assertIn("No: the vectors are linearly independent", self.first("are (1,0), (0,1) linearly dependent", "en")[1])
        self.assertIn("= [[0, 0], [0, 0]]", self.first("vérifier Cayley-Hamilton pour [[1,2],[3,4]]")[1])
        self.assertEqual(self.first("moindres carrés pour A = [[1,1],[1,2],[1,3]], b = (1,2,2)")[1], "x̂ = [[2/3, 1/2]]")
        self.assertEqual(self.first("base du sous-espace engendré par (1,2,3), (2,4,6), (1,0,1)")[1], "(1, 2, 3) | (1, 0, 1)")
        self.assertEqual(self.first("rang de (1,2,3), (2,4,6), (1,0,1)")[0], "Dimension")
        self.assertEqual(self.first("noyau et image de [[1,2,3],[2,4,6]]")[1], "(-2, 1, 0) | (-3, 0, 1)")

    def test_vector_calculus(self):
        self.assertIn("Oui", self.first("le champ (2xy, x^2) dérive-t-il d'un potentiel")[1])
        self.assertEqual(self.first("potential function of (2xy, x^2)", "en")[1], "φ = x^2*y + C")
        self.assertIn("2*pi", self.first("théorème de Green pour P = -y, Q = x sur le disque unité")[1])
        self.assertIn("4*pi", self.first("flux of (x, y, z) through the unit sphere", "en")[1])
        self.assertIn("2*sqrt(2)*pi", self.first("longueur de la courbe (cos t, sin t, t) pour t de 0 à 2pi")[1])
        self.assertIn("pi*(-1 + 5*sqrt(5))/6", self.first("surface area of z = x^2 + y^2 for x^2 + y^2 <= 1", "en")[1])

    def test_ode_methods(self):
        lap = answer_pods("résoudre y'' + y = 0 avec la transformée de Laplace, y(0) = 1, y'(0) = 0", "fr")["Transformée de Laplace"]
        self.assertIn("Y(s) = s/(s^2 + 1)", texts(lap))
        self.assertIn("y(x) = cos(x)", texts(lap))
        self.assertEqual(self.first("exact equation (2x + y) dx + (x + 2y) dy = 0", "en")[1], "x^2 + x*y + y^2 = C")
        self.assertEqual(self.first("wronskien de e^x et e^(2x)")[1], "W = exp(3*x)")
        self.assertIn("C2·(1 - x^2/2 + x^4/24 - x^6/720)", self.first("power series solution of y'' + y = 0", "en")[1])
        self.assertIn("y(x) = C1/x + C2*x", self.first("équation d'Euler x^2 y'' + x y' - y = 0")[1])
        self.assertIn("μ = exp(2*x)", texts(answer_pods("integrating factor for y' + 2y = e^x", "en")["Integrating factor"]))

    def test_statistics_and_discrete(self):
        self.assertIn("p = P(|Z| ≥ 1.96) ≈ 0.0499958", self.first("p-valeur pour z = 1,96")[1])
        self.assertIn("1/4", self.first("Chebyshev inequality k = 2", "en")[1])
        self.assertIn("0.507297", self.first("probabilité que deux personnes aient le même anniversaire parmi 23")[1])
        self.assertIn("1, 1, 2, 5, 14, 42", self.first("nombres de Catalan jusqu'à 10")[1])
        self.assertEqual(self.first("fonction génératrice de la suite de Fibonacci")[1], "F(x) = x/(1 - x - x^2)")
        self.assertEqual(self.first("série génératrice de 1, 3, 5, 7, 9")[1], "F(x) = (1 + x)/(1 - x)^2")
        self.assertEqual(self.first("plus court chemin de A à D avec A-B 1, B-C 2, A-C 4, C-D 1")[1], "A → B → C → D | longueur = 1 + 2 + 1 = 4")
        self.assertEqual(self.first("lattice paths in a 5 by 5 grid", "en")[1], "C(10, 5) = 252")
        self.assertEqual(self.first("Stirling numbers of the second kind S(6, 3)", "en")[1], "90")

    def test_physics_and_everyday(self):
        self.assertEqual(self.first("constante de temps d'un circuit RC avec R = 1 kΩ et C = 1 µF")[1], "0.001 s")
        self.assertIn("548.387", self.first("effet Doppler pour une source à 30 m/s et f = 500 Hz")[1])
        self.assertIn("= 1/2", self.first("rendement d'un moteur de Carnot entre 300 K et 600 K")[1])
        self.assertEqual(self.first("hauteur maximale d'un projectile lancé à 20 m/s sous 60°")[0], "Hauteur maximale")
        self.assertIn("= 1/8", self.first("activité restante après 3 demi-vies")[1])
        self.assertEqual(self.first("heat to raise 2 kg of water by 30 °C", "en")[1], "251160 J")
        self.assertEqual(self.first("spring constant if 5 N stretches 2 cm", "en")[1], "250 N/m")
        self.assertEqual(self.first("centripetal force on 1 kg at 2 m/s on a 0.5 m circle", "en")[1], "8 N")
        self.assertEqual(self.first("inradius of a 3-4-5 triangle", "en")[1], "r = 1")
        self.assertEqual(self.first("space diagonal of a 2 by 3 by 6 box", "en")[1], "D = 7")
        self.assertIn("30 mpg", self.first("miles per gallon 300 miles 10 gallons", "en")[1])
        self.assertEqual(self.first("combien de grammes dans une tasse de farine")[1], "≈ 132 g")


class AppliedProblemsTests(unittest.TestCase):
    """Calculus methods asked by name, inferential statistics, graphs and coding, modern physics, chemistry calculations,
    finance, everyday word problems, solids and space geometry, parameters and uncertainties (probe of 209 queries, 173 failures fixed)."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_calculus_methods(self):
        self.assertEqual(self.first("integrate by parts x e^(2x)", "en")[1], "∫ x*exp(2*x) dx = x*exp(2*x)/2 - exp(2*x)/4 + C")
        steps = texts(answer_pods("intégration par parties de x ln x", "fr")["Étapes"])
        self.assertIn("u = log(x), v' = x ⇒ u' = 1/x, v = x^2/2", steps)
        self.assertIn("asin(x)/2", self.first("intégrale de sqrt(1 - x^2) par changement de variable x = sin t")[1])
        self.assertEqual(self.first("limite de (1 - cos x)/x^2 en 0 avec la règle de l'Hôpital")[1], "1/2")
        self.assertEqual(self.first("L'Hopital's rule lim x->0 (e^x - 1)/x", "en")[1], "1")
        self.assertIn("e/24", self.first("reste de Taylor de e^x à l'ordre 3 sur [0, 1]")[1])
        self.assertEqual(self.first("centre de gravité de la région sous y = x^2 entre 0 et 1")[1], "G = (3/4, 3/10)")
        self.assertIn("x/(x - 1)^2", self.first("somme de la série n x^n")[1])
        self.assertEqual(self.first("intégrale de 1/x^p de 1 à oo selon p")[1], "1/(p - 1) si p > 1 | diverge sinon")
        self.assertIn("gamma(n + 1)", self.first("intégrale de x^n e^(-x) de 0 à oo")[1])
        self.assertIn("= -1/y^3", self.first("dérivée seconde implicite de x^2 + y^2 = 1")[1])
        self.assertIn("1/(10*pi)", self.first("vitesse de variation du rayon d'un ballon gonflé à 10 cm³/s quand r = 5 cm")[1])
        self.assertIn("dy/dt = -3/4", self.first("a 10 ft ladder slides down a wall, the bottom moves away at 1 ft/s, how fast is the top "
                                                 "sliding when the bottom is 6 ft from the wall", "en")[1])
        self.assertIn("W4 = 3*pi/16", self.first("Wallis integral 4", "en")[1])

    def test_inference(self):
        self.assertIn("t ≈ 5.04715", self.first("test t de deux échantillons 5.1, 4.9, 5.3 et 4.2, 4.5, 4.4")[1])
        self.assertIn("t ≈ 4", self.first("test t apparié avant 10, 12, 14 après 11, 14, 15")[1])
        self.assertIn("F ≈ 27", self.first("ANOVA à un facteur 1, 2, 3 ; 4, 5, 6 ; 7, 8, 9")[1])
        self.assertIn("0.864334", self.first("normal approximation to binomial n = 100, p = 0.5, P(X <= 55)", "en")[1])
        self.assertIn("z ≈ 1.2", self.first("test de proportion 56 succès sur 100 contre p = 0.5")[1])
        self.assertIn("ρ ≈ 0.6", self.first("corrélation de Spearman de (1,2), (2,1), (3,4), (4,3)")[1])
        self.assertIn("[0.3525, 0.5475]", self.first("intervalle de confiance d'une proportion 45 sur 100")[1])
        self.assertIn("0.158655", self.first("théorème central limite moyenne 50 écart type 10 n = 25 P(moyenne > 52)")[1])
        self.assertIn("U = 0", self.first("Mann-Whitney U test 1, 2, 3 vs 4, 5, 6", "en")[1])

    def test_graphs_and_coding(self):
        self.assertEqual(self.first("arbre couvrant minimal de A-B 1, B-C 2, A-C 3, C-D 1, B-D 4")[1].split(" | ")[0], "A–B (1), C–D (1), B–C (2)")
        self.assertEqual(self.first("nombre d'arbres couvrants du graphe complet à 5 sommets")[1], "125")
        self.assertIn("C → A → B → C → D", texts(answer_pods("chemin eulérien dans le graphe A-B, B-C, C-A, C-D", "fr")["Chemin eulérien"]))
        self.assertIn("χ(G) = 3", self.first("coloration du graphe A-B, B-C, C-A, C-D")[1])
        self.assertIn("|A ∪ B ∪ C| = 36", self.first("inclusion exclusion |A| = 20, |B| = 15, |C| = 10, |A∩B| = 5, |A∩C| = 3, |B∩C| = 2, |A∩B∩C| = 1", "en")[1])
        self.assertIn("2790", self.first("chiffrement RSA p = 61, q = 53, e = 17, m = 65")[1])
        self.assertEqual(self.first("distance de Hamming entre 1011101 et 1001001")[1], "2")
        self.assertIn("000, 001, 011, 010, 110, 111, 101, 100", self.first("code de Gray sur 3 bits")[1])
        self.assertIn("8681376", self.first("nombre de mots de 5 lettres avec au moins une voyelle")[1])

    def test_physics_and_chemistry(self):
        self.assertIn("γ = 5/4 = 1.25", self.first("facteur de Lorentz pour v = 0,6 c")[1])
        self.assertIn("2 m/s", self.first("collision inélastique 2 kg à 3 m/s contre 1 kg au repos")[1])
        self.assertIn("28.2957", self.first("énergie de liaison de l'hélium 4")[1])
        self.assertIn("T (ans)", texts(answer_pods("troisième loi de Kepler pour Mars à 1,52 UA", "fr")["Formule"]))
        self.assertEqual(self.first("formule brute à partir de C 40 %, H 6,7 %, O 53,3 %")[1].split(" | ")[0], "CH2O")
        self.assertIn("Mn : +7", self.first("degré d'oxydation du manganèse dans KMnO4")[1])
        self.assertIn("6.66667 L", self.first("combined gas law P1 = 1 atm, V1 = 10 L, T1 = 300 K, P2 = 2 atm, T2 = 400 K", "en")[1])
        self.assertIn("2.371 g", self.first("électrolyse : masse de cuivre déposée par 2 A pendant 1 h")[1])
        self.assertIn("0.3992 V", self.first("Nernst equation E0 = 0.34 V, n = 2, Q = 0.01", "en")[1])

    def test_finance(self):
        self.assertIn("80,44", self.first("valeur actuelle nette des flux -1000, 300, 400, 500 à 5 %")[1])
        self.assertIn("8.8963 %", self.first("taux de rendement interne de -1000, 300, 400, 500")[1])
        self.assertIn("13\u202f974,14 €", self.first("valeur future de versements de 100 € par mois pendant 10 ans à 3 %")[1])
        self.assertIn("158,61 €", self.first("épargne mensuelle pour atteindre 10000 € en 5 ans à 2 %")[1])
        self.assertIn("1,800.00", self.first("straight line depreciation 10000 over 5 years salvage 1000", "en")[1])
        self.assertIn("250", self.first("seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 €")[1])

    def test_word_problems(self):
        self.assertIn("5:00 min/km", self.first("allure pour un 10 km en 50 minutes")[1])
        self.assertIn("$35.00", self.first("fuel cost for 300 miles at 30 mpg and $3.50 per gallon", "en")[1])
        self.assertIn("33,00 €", self.first("partager une addition de 120 € entre 4 personnes avec 10 % de pourboire")[1])
        self.assertIn("48 km/h", self.first("vitesse moyenne aller à 60 km/h retour à 40 km/h")[1])
        self.assertIn("t = 2 h", self.first("un robinet remplit une cuve en 3 h, un autre en 6 h, ensemble ?")[1])
        self.assertIn("12 et 8", self.first("la somme de deux nombres est 20 et leur différence est 4")[1])
        self.assertIn("16 %", self.first("mélange de 2 L à 10 % et 3 L à 20 %")[1])
        self.assertIn("1.23 yd³", self.first("cubic yards of concrete for a 10 ft by 10 ft slab 4 inches thick", "en")[1])
        out = answer("décalage horaire entre Paris et Tokyo", "fr")
        self.assertTrue(out.get("volatile"))
        self.assertIn("Tokyo", texts(next(p for p in out["pods"] if p.get("primary"))))

    def test_geometry(self):
        self.assertIn("15*pi", self.first("aire latérale d'un cône de rayon 3 et de génératrice 5")[1])
        self.assertIn("28*pi", self.first("volume d'un tronc de cône de rayons 2 et 4 et de hauteur 3")[1])
        self.assertIn("= 8", self.first("longueur d'une corde de cercle de rayon 5 à distance 3 du centre")[1])
        self.assertIn("6*pi^2", self.first("volume d'un tore de rayons 3 et 1")[1])
        self.assertEqual(self.first("distance entre les droites (t, 0, 0) et (0, s, 1)")[1], "1")
        self.assertIn("60°", self.first("angle between the planes x + y = 1 and y + z = 2", "en")[1])
        self.assertEqual(self.first("projeté orthogonal du point (1, 2, 3) sur la droite (t, t, t)")[1], "H = (2, 2, 2)")
        self.assertEqual(self.first("symétrique du point (1, 2) par rapport à la droite y = x")[1], "M' = (2, 1)")
        self.assertEqual(self.first("orthocentre du triangle (0,0), (4,0), (1,3)")[1], "(1, 1)")
        self.assertIn("3*x + 4*y = 25", self.first("tangent line to x^2 + y^2 = 25 at (3, 4)", "en")[1])
        # the older helpers keep working next to the new ones
        self.assertIn("z = 2*t", self.first("intersection des plans x + y + z = 1 et x - y = 0")[1])

    def test_algebra_and_measurement(self):
        disc = self.first("résoudre le système x + m y = 1, m x + y = 1 selon m")[1]
        self.assertIn("x = 1/(m + 1)", disc)
        self.assertIn("m = -1 : aucune solution", disc)
        self.assertIn("(b − a)(c − a)(c − b)", self.first("déterminant de Vandermonde (1, a, a^2), (1, b, b^2), (1, c, c^2)")[1])
        self.assertEqual(self.first("terme en x^3 dans (2x - 1)^7")[1], "280")
        self.assertIn("100 × 1.1487^x", self.first("modèle exponentiel passant par (0, 100) et (5, 200)")[1])
        self.assertEqual(self.first("sum of the 6th roots of unity", "en")[1], "0")
        self.assertIn("100 ± 2 cm²", self.first("incertitude relative sur l'aire d'un carré de côté 10 ± 0,1 cm")[1])
        self.assertIn("6 ± 0.5", self.first("propagation of uncertainty for x y with x = 2 ± 0.1 and y = 3 ± 0.2", "en")[1])
        self.assertIn("1.121%", self.first("percent error measured 9.7 actual 9.81", "en")[1])


class OperationsResearchTests(unittest.TestCase):
    """Operations research: simplex tableaux, knapsack, assignment and transportation, queues and inventory, Markov chains,
    games, critical path, maximum flow, decisions under uncertainty, gradient descent, Newton, KKT and convexity (round 16)."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_linear_programming(self):
        out, P = pods("méthode du simplexe max 3x + 5y avec x <= 4, 2y <= 12, 3x + 2y <= 18")
        self.assertIn("max = 36", texts(P["Optimum"]))
        self.assertEqual(len(P["Tableaux du simplexe"]["items"]), 3)
        self.assertIn("y entre", P["Tableaux du simplexe"]["items"][0]["caption"])
        self.assertIn("min = 9", self.first("minimiser 2x + 3y sous x + y >= 4, x + 3y >= 6, x, y >= 0")[1])
        self.assertIn("Simplex tableaux", [p["title"] for p in answer("simplex method max z = 3x + 5y s.t. x <= 4, 2y <= 12, 3x + 2y <= 18", "en")["pods"]])

    def test_combinatorial_optimisation(self):
        self.assertIn("V = 90", self.first("problème du sac à dos capacité 10, objets (5, 10), (4, 40), (6, 30), (3, 50)")[1])
        self.assertIn("V = 105", self.first("sac à dos fractionnaire capacité 10, objets (5, 10), (4, 40), (6, 30), (3, 50)")[1])
        title, t = self.first("problème d'affectation [[9, 2, 7], [6, 4, 3], [5, 8, 1]]")
        self.assertIn("min = 9", t)
        self.assertIn("agent 1 → tâche 2", t)
        self.assertIn("max = 24", self.first("problème d'affectation maximiser [[7, 5, 3], [2, 8, 4], [6, 1, 9]]")[1])
        self.assertIn("worker 3 → job 3", self.first("assignment problem [[9, 2, 7], [6, 4, 3], [5, 8, 1]]", "en")[1])
        self.assertIn("min = 465", self.first("problème de transport offres 20, 30 demandes 10, 25, 15 coûts [[8, 6, 10], [9, 12, 13]]")[1])

    def test_queues_and_inventory(self):
        t = self.first("file d'attente M/M/1 avec λ = 4 et μ = 5")[1]
        self.assertIn("L = 4", t)
        self.assertIn("Lq = 16/5", t)
        t = self.first("M/M/2 queue lambda = 6, mu = 4", "en")[1]
        self.assertIn("L = 24/7", t)
        self.assertIn("W = L/λ = 5", self.first("loi de Little L = 10, λ = 2")[1])
        self.assertIn("223.607", self.first("economic order quantity D = 1000, S = 50, H = 2", "en")[1])
        self.assertIn("n'est pas stable", self.first("file M/M/1 λ = 6 μ = 5")[1])

    def test_markov_chains(self):
        self.assertIn("61/200", self.first("matrice de transition [[0.5, 0.5], [0.2, 0.8]] à la puissance 3")[1])
        t = self.first("probabilités d'absorption de la chaîne [[1, 0, 0], [0.3, 0.4, 0.3], [0, 0, 1]]")[1]
        self.assertIn("P(2 → 1) = 1/2", t)
        out, P = pods("absorption probabilities of [[1, 0, 0], [0.3, 0.4, 0.3], [0, 0, 1]]")
        self.assertIn("t2 = 5/3", texts(P["Temps moyen avant absorption"]))

    def test_games(self):
        self.assertIn("(L2, C2) → (1, 1)", self.first("équilibre de Nash du jeu [[3, 0], [5, 1]] et [[3, 5], [0, 1]]")[1])
        self.assertIn("(Confess, Confess)", self.first("Nash equilibrium of the prisoner's dilemma", "en")[1])
        t = self.first("équilibre de Nash de la bataille des sexes")[1]
        self.assertIn("p = 2/3", t)
        t = self.first("jeu à somme nulle [[3, -1], [-2, 4]] stratégie mixte")[1]
        self.assertIn("v = 1", t)
        self.assertIn("p = (3/5, 2/5)", t)
        title, t = self.first("point selle de la matrice [[4, 2, 5], [3, 1, 6], [6, 3, 7]]")
        self.assertEqual(title, "Point selle")
        self.assertIn("(L3, C2)", t)

    def test_networks_and_decisions(self):
        t = self.first("chemin critique tâches A 3, B 2 après A, C 4 après A, D 1 après B et C")[1]
        self.assertIn("D = 8", t)
        self.assertIn("A → C → D", t)
        self.assertIn("φmax = 15", self.first("max flow s-a 10, s-b 5, a-b 15, a-t 5, b-t 10", "en")[1])
        self.assertIn("D2 (5)", self.first("critère de Wald pour la matrice de gains [[10, 2], [6, 5], [3, 8]]")[1])
        self.assertIn("= 6/5", self.first("valeur espérée de l'information parfaite gains [[10, 2], [6, 5]] probabilités 0.6, 0.4")[1])

    def test_continuous_optimisation(self):
        t = self.first("descente de gradient sur x^2 + 2y^2 depuis (1, 1) pas 0.1")[1]
        self.assertIn("(0, 0)", t)
        self.assertIn("sqrt(6)/2", self.first("méthode de Newton pour minimiser x^4 - 3x^2 + 2 depuis x = 2")[1])
        t = self.first("conditions KKT pour minimiser x^2 + y^2 sous x + y >= 1")[1]
        self.assertIn("(1/2, 1/2), f = 1/2, μ1 = 1", t)
        self.assertIn("Strictement convexe", self.first("la fonction x^2 + xy + y^2 est-elle convexe")[1])
        self.assertIn("Neither convex nor concave", self.first("is x^2 - y^2 convex", "en")[1])
        self.assertIn("x ∈ [0, ∞)", self.first("convexité de x^3 + y^2")[1])


class SciencesFinanceTests(unittest.TestCase):
    """Round 16, part C: market finance (bonds, options, CAPM, portfolios, perpetuities, remaining loan balance), thermodynamics,
    AC circuits, rotation, fluids and interference, chemical kinetics, equilibria, solubility, thermochemistry, colligative properties."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_bonds_and_loans(self):
        self.assertEqual(self.first("prix d'une obligation de nominal 1000, coupon 5 %, 10 ans, taux 6 %"), ("Prix", "P ≈ 926,40"))
        self.assertIn("5.669%", self.first("yield to maturity price 950 coupon 5% face 1000 10 years", "en")[1])
        self.assertIn("D ≈ 2.861 years", self.first("Macaulay duration coupon 5% 3 years yield 4%", "en")[1])
        title, text = self.first("capital restant dû après 5 ans sur un prêt de 200000 € à 3 % sur 20 ans")
        self.assertEqual(title, "Capital restant dû après 60 mensualités")
        self.assertIn("≈ 160\u202f617,53", text)
        self.assertIn("160,617.53", self.first("remaining balance after 5 years on a 200000 loan at 3% over 20 years", "en")[1])

    def test_options_and_portfolios(self):
        self.assertEqual(self.first("Black-Scholes call S = 100, K = 100, r = 0.05, sigma = 0.2, T = 1", "en"), ("Call price", "C ≈ 10.4506"))
        self.assertIn("5,12294", self.first("parité call-put C = 10, S = 100, K = 100, r = 5 %, T = 1")[1])
        self.assertIn("= 9,2 %", self.first("modèle CAPM taux sans risque 2 %, bêta 1,2, rendement du marché 8 %")[1])
        self.assertIn("σp² ≈ 0.01288", self.first("portfolio variance 60% A sd 10%, 40% B sd 20%, correlation 0.3", "en")[1])
        self.assertIn("0.5333", self.first("Sharpe ratio return 10% risk free 2% volatility 15%", "en")[1])
        self.assertIn("2\u202f500,00", self.first("rente perpétuelle croissante 100, croissance 2 %, taux 6 %")[1])
        self.assertIn("40.00", self.first("Gordon growth model dividend 2 growth 3% rate 8%", "en")[1])

    def test_thermodynamics(self):
        self.assertIn("≈ 779.469 J/K", self.first("variation d'entropie pour chauffer 1 kg d'eau de 20 °C à 80 °C")[1])
        self.assertIn("≈ 1728.94 J", self.first("work of isothermal expansion 1 mol from 10 L to 20 L at 300 K", "en")[1])
        self.assertIn("2.63902 bar", self.first("détente adiabatique gamma = 1.4 de 1 bar, 10 L à 5 L")[1])
        self.assertIn("= 300 J", self.first("premier principe Q = 500 J, W = -200 J")[1])

    def test_circuits_rotation_waves(self):
        self.assertEqual(self.first("pont diviseur de tension 12 V, R1 = 1 kΩ, R2 = 2 kΩ"), ("Tension de sortie", "8 V"))
        self.assertIn("4.32332 V", self.first("charge d'un condensateur RC = 1 s après 2 s sous 5 V")[1])
        self.assertEqual(self.first("impedance of a series RLC R = 10, L = 0.1 H, C = 100 µF at 50 Hz", "en"), ("Impedance", "≈ 10.0086 Ω"))
        self.assertIn("5.45455 Ω", self.first("resistors in parallel 10, 20, 30 ohms", "en")[1])
        self.assertEqual(self.first("moment d'inertie d'un disque de masse 2 kg et de rayon 0.5 m")[1], "0.25 kg·m²")
        self.assertIn("0.04 kg·m²/s", self.first("moment cinétique d'une sphère pleine de 1 kg, rayon 0.1 m, 10 rad/s")[1])
        self.assertIn("Re = 50000", self.first("Reynolds number water 1 m/s pipe 5 cm", "en")[1])
        self.assertIn("36.8699°", self.first("réseau de diffraction 500 traits par mm, λ = 600 nm")[1])
        self.assertEqual(self.first("double slit fringe spacing d = 0.1 mm, L = 1 m, 500 nm", "en"), ("Fringe spacing", "5 mm"))

    def test_kinetics(self):
        self.assertEqual(self.first("demi-vie d'une réaction d'ordre 1 avec k = 0.05 s^-1")[1], "≈ 13.8629 s")
        self.assertEqual(self.first("second order reaction k = 0.1, [A]0 = 1 M, concentration after 10 s", "en")[1], "≈ 0.5 mol/L")
        self.assertIn("64.23 kJ/mol", self.first("énergie d'activation k1 = 0.01 à 300 K, k2 = 0.05 à 320 K")[1])
        self.assertIn("1.722 × 10^4", self.first("loi d'Arrhenius A = 1e13, Ea = 50 kJ/mol, T = 298 K")[1])

    def test_equilibria_and_thermochemistry(self):
        self.assertIn("≈ 0.971556 mol/L", self.first("ICE table N2 + 3 H2 = 2 NH3 K = 0.5, [N2]0 = 1, [H2]0 = 3", "en")[1])
        self.assertIn("concentrations initiales", answer("tableau d'avancement à l'équilibre N2 + 3 H2 = 2 NH3 K = 0.5", "fr")["error"])
        self.assertIn("1.34164 × 10^-5", self.first("solubilité de AgCl Ks = 1.8e-10")[1])
        self.assertIn("7.13709 × 10^-7", self.first("solubility of Ca3(PO4)2 Ksp = 2.0e-29", "en")[1])
        self.assertEqual(self.first("pH d'un acide faible 0.1 mol/L pKa = 4.75")[1], "≈ 2.8779")
        self.assertIn("≈ -40.4 kJ/mol", self.first("Gibbs free energy ΔH = -100 kJ/mol ΔS = -200 J/K/mol at 298 K", "en")[1])
        self.assertIn("-890.3 kJ/mol", self.first("enthalpie de réaction CH4 + 2 O2 -> CO2 + 2 H2O")[1])
        self.assertIn("-2219.9 kJ/mol", self.first("heat of combustion of propane", "en")[1])

    def test_colligative(self):
        self.assertIn("≈ 1.024 K", self.first("élévation du point d'ébullition 1 mol de NaCl dans 1 kg d'eau")[1])
        self.assertIn("≈ 0.93 K", self.first("freezing point depression 0.5 molal in water", "en")[1])
        self.assertIn("2.47771 bar", self.first("pression osmotique 0.1 mol/L à 298 K")[1])


class NumericalMethodsTests(unittest.TestCase):
    """Round 16 (part B): numerical analysis courses (root finding, ODE schemes, linear systems, interpolation, floating point,
    quadrature errors), nonparametric tests and estimation, algorithms and computer arithmetic."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_root_finding_and_odes(self):
        self.assertIn("x ≈ 1.4142135623730950488", self.first("méthode de Newton pour x^2 - 2 depuis x0 = 1")[1])
        self.assertIn("x ≈ 2.09455148154233", self.first("secant method for x^3 - 2x - 5 between 2 and 3", "en")[1])
        self.assertIn("x* ≈ 0.739085133215", self.first("méthode du point fixe pour x = cos x depuis 1")[1])
        self.assertIn("y(0.3) ≈ 1.34985849706", self.first("RK4 for y' = y, y(0) = 1, h = 0.1 up to 0.3", "en")[1])
        self.assertIn("≈ 1.71381527977", self.first("méthode des rectangles pour e^x sur [0, 1] avec 4 subdivisions")[1])

    def test_linear_systems(self):
        self.assertEqual(self.first("élimination de Gauss pour x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2")[1], "x = 1, y = 2, z = 3")
        steps = texts(answer_pods("Gaussian elimination x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2", "en")["Elimination (row echelon form)"])
        self.assertIn("[[1, 1, 1, 6], [0, -3, -1, -9], [0, 0, -7/3, -7]]", steps)
        self.assertIn("après 13 itérations", answer_pods("méthode de Gauss-Seidel pour 4x + y = 9, x + 3y = 7", "fr")["Solution approchée"]["items"][0]["caption"])
        self.assertIn("x ≈ 1.818181818", self.first("Jacobi iteration 4x + y = 9, x + 3y = 7 from (0, 0)", "en")[1])
        self.assertIn("λ1 ≈ 3.61803398875", self.first("méthode de la puissance pour [[2, 1], [1, 3]]")[1])
        self.assertIn("κ_1 = 36012.0010000", self.first("conditionnement de la matrice [[1, 2], [2, 4.001]]")[1])

    def test_interpolation_and_floating_point(self):
        self.assertIn("7*x^3/6 - 5*x^2 + 35*x/6 + 1", self.first("Newton divided differences (0, 1), (1, 3), (2, 2), (3, 5)", "en")[1])
        self.assertEqual(self.first("spline cubique naturelle par (0, 0), (1, 1), (2, 0)")[1], "S(x) = -x^3/2 + 3*x/2 | S(x) = x^3/2 - 3*x^2 + 9*x/2 - 1")
        self.assertIn("P(x) = -3*x^2/2 + 7*x/2 + 1", self.first("Lagrange interpolating polynomial through (0, 1), (1, 3), (2, 2)", "en")[1])
        self.assertEqual(self.first("représentation IEEE 754 simple précision de 0.1")[1], "0 01111011 10011001100110011001101 | 0x3DCCCCCD")
        stored = texts(answer_pods("IEEE 754 double precision representation of 0.1", "en")["Stored value"])
        self.assertIn("0.1000000000000000055511151231257827021181583404541015625", stored)
        self.assertIn("2^-52", self.first("machine epsilon double precision", "en")[1])

    def test_quadrature_and_differences(self):
        self.assertIn("|E| ≤ 1/200", self.first("erreur de la méthode des trapèzes pour x^3 sur [0, 1] avec n = 10")[1])
        self.assertEqual(self.first("nombre de subdivisions pour une erreur de 1e-6 avec Simpson pour e^x sur [0, 1]")[1], "n = 12")
        self.assertEqual(self.first("2-point Gaussian quadrature of x^4 on [-1, 1]", "en")[1], "I_2 = 2/9")
        self.assertIn("≈ 0.999999791604654", self.first("extrapolation de Richardson pour la dérivée de e^x en 0 avec h = 0.1")[1])
        self.assertIn("≈ 0.540293300875", self.first("central difference derivative of sin x at 1 with h = 0.01", "en")[1])

    def test_nonparametric_tests(self):
        self.assertIn("p ≈ 0.125", self.first("test de Wilcoxon des rangs signés avant 10, 12, 14, 9 après 11, 14, 15, 12")[1])
        self.assertIn("H ≈ 7.2", self.first("Kruskal-Wallis 1, 2, 3; 4, 5, 6; 7, 8, 9", "en")[1])
        self.assertIn("p ≈ 0.4857", self.first("test exact de Fisher [[3, 1], [1, 3]]")[1])
        self.assertIn("χ² = (b − c)²/(b + c) ≈ 3.76923", self.first("McNemar test b = 10, c = 3", "en")[1])
        self.assertIn("p ≈ 0.1797", self.first("test du signe 7 plus et 2 moins")[1])
        self.assertIn("1 − β ≈ 0.7054", self.first("power of a z test n = 25 effect size 0.5 alpha 0.05", "en")[1])
        self.assertIn("χ² = (n − 1) s²/σ0² ≈ 25.3333", self.first("test du khi deux sur une variance s² = 4, n = 20, σ0² = 3")[1])

    def test_estimation(self):
        self.assertEqual(self.first("estimateur du maximum de vraisemblance de la loi exponentielle 1, 2, 3")[1], "λ̂ = 1/x̄ = 0.5")
        self.assertEqual(self.first("méthode des moments pour la loi uniforme sur [0, θ] avec 1, 3, 5")[1], "θ̂ = 2x̄ = 6")
        self.assertEqual(self.first("posterior Beta(1, 1) after 7 successes in 10 trials", "en")[1], "Beta(8, 4)")
        self.assertIn("CV = σ/x̄ ≈ 0.4472 = 44.72 %", self.first("coefficient de variation de 2, 4, 6, 8")[1])

    def test_algorithms(self):
        self.assertEqual(self.first("tri à bulles de 5, 1, 4, 2, 8")[1], "1, 2, 4, 5, 8")
        self.assertIn("IRR ≈ 8.8963%", self.first("IRR of -1000, 300, 400, 500", "en")[1])
        self.assertIn("TRI ≈ 8.8963 %", self.first("TRI de -1000, 300, 400, 500")[1])
        self.assertIn("trouvé à l'indice 3", self.first("recherche dichotomique de 7 dans 1, 3, 5, 7, 9, 11")[1])
        self.assertEqual(self.first("master theorem T(n) = 2T(n/2) + n", "en")[1], "T(n) = Θ(n log n)")
        self.assertEqual(self.first("théorème maître T(n) = 8T(n/2) + n^2")[1], "T(n) = Θ(n^3)")
        self.assertEqual(self.first("T(n) = 3T(n/2) + n", "en")[1], "T(n) = Θ(n^(log_2 3))")
        self.assertIn("F = A'B' + BC' + AC", self.first("Karnaugh map minimize m(0, 1, 2, 5, 6, 7)", "en")[1])

    def test_computer_arithmetic(self):
        self.assertIn("0.0(0011)", self.first("convertir 0.1 en binaire")[1])
        self.assertEqual(self.first("binary addition 1011 + 110", "en")[1], "1011 + 110 = 10001")
        self.assertIn("a: 0; b: 101; c: 100; d: 111; e: 1101; f: 1100", self.first("Huffman code a 45, b 13, c 12, d 16, e 9, f 5", "en")[1])
        self.assertIn("1010", self.first("10 en binaire")[1])


class SignalsElectronicsTests(unittest.TestCase):
    """Round 17 (part A): transfer functions, Routh, responses, margins, second-order systems, discrete signals, electronics."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_transfer_functions(self):
        out = answer("pôles et zéros de la fonction de transfert H(s) = (s + 1)/(s^2 + 3s + 2)")
        titles = [p["title"] for p in out["pods"]]
        self.assertIn("Simplification pôle-zéro", titles)
        self.assertEqual(self.first("poles and zeros of the transfer function H(s) = (s + 1)/(s^2 + 3s + 2)", "en")[1], "-2, -1 | -1")
        self.assertIn("2 changement(s) de signe", self.first("critère de Routh pour s^4 + 2s^3 + 3s^2 + 4s + 5")[1])
        out = answer("is H(s) = 1/(s^3 + 2s^2 + 3s + 1) stable", "en")
        routh = next(p for p in out["pods"] if p["title"] == "Routh-Hurwitz criterion")
        self.assertIn("no sign change in the first column", texts(routh).lower())
        self.assertIn("Asymptotically stable", self.first("is H(s) = 1/(s^3 + 2s^2 + 3s + 1) stable", "en")[1])
        self.assertEqual(self.first("gain statique de H(s) = 5/(2s + 1)")[1], "K = H(0) = 5")

    def test_responses_and_margins(self):
        self.assertEqual(self.first("réponse indicielle de H(s) = 1/(s + 2)")[1], "y(t) = 1/2 - exp(-2*t)/2")
        self.assertEqual(self.first("step response of H(s) = 1/(s + 2)", "en")[1], "y(t) = 1/2 - exp(-2*t)/2")
        self.assertEqual(self.first("impulse response of H(s) = 1/(s^2 + 2s + 5)", "en")[1], "y(t) = exp(-t)*sin(2*t)/2")
        self.assertIn("Mφ ≈ 17.96°", self.first("marge de phase de G(s) = 10/(s(s + 1))")[1])
        self.assertIn("10/(s^2 + s + 10)", self.first("closed loop transfer function G(s) = 10/(s(s + 1)) unity feedback", "en")[1])
        self.assertEqual(self.first("erreur statique d'un système de type 1 G(s) = 10/(s(s + 2)) pour une rampe")[1], "ε∞ = 1/5")
        self.assertEqual(self.first("final value theorem F(s) = 5/(s(s + 2))", "en")[1], "lim f(t) = lim sF(s) = 5/2")

    def test_second_order(self):
        t = self.first("système du second ordre ωn = 2 rad/s, ζ = 0.3 : dépassement et temps de réponse")[1]
        self.assertIn("37.23 %", t)
        self.assertIn("tp ≈ 1.647 s", t)
        self.assertIn("16.3 %", self.first("dépassement pour un amortissement de 0.5")[1])

    def test_discrete_signals(self):
        self.assertEqual(self.first("transformée en z inverse de z/(z - 0.5)")[1], "x[n] = 2^(-n)")
        self.assertEqual(self.first("z-transform of a^n", "en")[1], "z/(-a + z)")
        self.assertEqual(self.first("DFT of 1, 2, 3, 4", "en")[1], "X0 = 10 | X1 = -2 + 2 i | X2 = -2 | X3 = -2 - 2 i")
        self.assertEqual(self.first("produit de convolution de 1, 2, 3 et 1, 1")[1], "x * h = (1, 3, 5, 3)")
        self.assertIn("40 kHz", self.first("Nyquist rate for a 20 kHz signal", "en")[1])
        self.assertIn("159.155 Hz", self.first("fréquence de coupure d'un filtre RC R = 1 kΩ, C = 1 µF")[1])

    def test_electronics(self):
        self.assertIn("G = −Rf/R1 = -10", self.first("gain d'un amplificateur inverseur R1 = 1 kΩ, Rf = 10 kΩ")[1])
        self.assertIn("Eth = E R2/(R1 + R2) ≈ 7.2 V", self.first("Thevenin equivalent E = 12 V, R1 = 4 Ω, R2 = 6 Ω", "en")[1])
        self.assertIn("= 150 Ω", self.first("résistance de protection d'une LED 5 V, 2 V, 20 mA")[1])
        self.assertIn("P = √3 U I cos φ ≈ 5888.97 W", self.first("puissance en triphasé U = 400 V, I = 10 A, cos φ = 0.85")[1])
        self.assertIn("U2 = U1 N2/N1 = 11.5 V", self.first("transformer 230 V primary 1000 turns secondary 50 turns", "en")[1])
        self.assertIn("= 1 kΩ", self.first("resistor color code brown black red", "en")[1])
        self.assertIn("≈ 26.02 dB", self.first("gain de 20 en décibels")[1])


class CryptoLearningTests(unittest.TestCase):
    """Round 17 (part B): classical ciphers, key exchange, primality and factoring; machine learning metrics; time series and further statistics."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_classical_ciphers(self):
        self.assertEqual(self.first("chiffrement de César de BONJOUR avec un décalage de 3"), ("Texte chiffré", "ERQMRXU"))
        self.assertEqual(self.first("decrypt Caesar KHOOR shift 3", "en"), ("Decrypted text", "HELLO"))
        self.assertEqual(self.first("Vigenere cipher ATTACKATDAWN key LEMON", "en")[1], "LXFOPVEFRNHR")
        self.assertEqual(self.first("déchiffrer Vigenère LXFOPVEFRNHR avec la clé LEMON")[1], "ATTACKATDAWN")
        self.assertEqual(self.first("chiffrement affine de HELLO avec a = 5 et b = 8")[1], "RCLLA")
        self.assertIn("n'est pas inversible modulo 26", answer("chiffrement affine de HELLO avec a = 4 et b = 8")["error"])
        self.assertEqual(self.first("chiffre de Hill de HELP avec la matrice [[3, 3], [2, 5]]")[1], "HIAT")
        self.assertEqual(self.first("decrypt Hill cipher HIAT with matrix [[3, 3], [2, 5]]", "en")[1], "HELP")
        self.assertNotIn("décalage", answer("Jules César").get("error", ""))           # not claimed by the cipher handler

    def test_key_exchange_and_discrete_log(self):
        self.assertEqual(self.first("Diffie-Hellman p = 23, g = 5, a = 6, b = 15", "en"), ("Shared secret key", "K = 2"))
        self.assertEqual(self.first("chiffrement ElGamal p = 23, g = 5, clé privée 6, message 10, k = 3")[1], "(c1, c2) = (10, 14)")
        self.assertEqual(self.first("logarithme discret de 13 en base 3 modulo 17")[1], "x = 4 | x ≡ 4 (mod 16)")
        out, p = pods("logarithme discret de 13 en base 3 modulo 17")
        self.assertIn("x = i m + j = 1 × 4 + 0 = 4", texts(p["Pas de bébé, pas de géant"]))

    def test_primality_and_factoring(self):
        self.assertEqual(self.first("Miller-Rabin test 561", "en")[1], "561 is composite (2 is a Miller witness).")
        out, p = pods("test de Miller-Rabin pour 561")
        self.assertIn("n − 1 = 560 = 2^4 × 35", texts(p["Écriture de n − 1"]))
        self.assertIn("97 est premier", self.first("test de Miller-Rabin pour 97")[1])
        self.assertEqual(self.first("factorisation de Fermat de 5959")[1], "5959 = 80² − 21² = 59 × 101")
        self.assertEqual(self.first("Pollard rho factorization of 8051", "en")[1], "8051 = 83 × 97")

    def test_classification_metrics(self):
        self.assertEqual(self.first("precision recall F1 TP = 40 FP = 10 FN = 5", "en")[1],
                         "precision = 40/50 = 0.8 | recall (sensitivity) = 40/45 ≈ 0.8889 | F1 = 80/95 ≈ 0.8421")
        out, p = pods("matrice de confusion VP = 40, FP = 10, FN = 5, VN = 45")
        self.assertIn("exactitude = 85/100 = 0.85", texts(p["Mesures de performance"]))
        self.assertIn("spécificité = 45/55 ≈ 0.8182", texts(p["Mesures de performance"]))
        self.assertIn("TP = 40", self.first("confusion matrix TP = 40, FP = 10, FN = 5, TN = 45", "en")[1])

    def test_information_and_similarity(self):
        self.assertEqual(self.first("entropie de Shannon de 0.5, 0.25, 0.25")[1], "H = 1.5 bit | H = 1.03972 nat")
        self.assertEqual(self.first("Gini impurity of 0.5, 0.5", "en"), ("Gini impurity", "G = 0.5"))
        self.assertEqual(self.first("gain d'information de (9, 5) vers (6, 2) et (3, 3)")[1], "IG = 0.04813 bit")
        self.assertEqual(self.first("gain d'information")[0], "Gain d'information")
        self.assertEqual(self.first("cosine similarity of (1, 2, 3) and (4, 5, 6)", "en")[1], "cos θ ≈ 0.974632")
        self.assertIn("0.356675 nat", self.first("entropie croisée entre (1, 0, 0) et (0.7, 0.2, 0.1)")[1])
        self.assertIn("0.510826 nat", self.first("KL divergence between (0.5, 0.5) and (0.9, 0.1)", "en")[1])
        self.assertEqual(self.first("distance de Manhattan entre (1, 2) et (4, 6)")[1], "d1 = 3 + 4 = 7")

    def test_models(self):
        self.assertIn("≈ 0.622459", self.first("sigmoid of 0.5", "en")[1])
        self.assertEqual(self.first("softmax de 1, 2, 3")[1], "(0.09003, 0.2447, 0.6652)")
        self.assertEqual(self.first("k-means k = 2 on 1, 2, 3, 10, 11, 12", "en")[1], "C1 = {1, 2, 3}, μ1 = 2 | C2 = {10, 11, 12}, μ2 = 11")
        self.assertEqual(self.first("k plus proches voisins k = 3 du point (2, 2) parmi (1, 1) A, (1, 2) A, (3, 3) B, (4, 3) B, (2, 3) A")[1], "A")
        self.assertEqual(self.first("perceptron pour la fonction ET")[1], "w = (2, 1), b = -2 | 2 x1 + 1 x2 − 2 > 0")
        self.assertIn("not linearly separable", self.first("perceptron XOR", "en")[1])
        self.assertEqual(self.first("perceptron")[0], "Perceptron")

    def test_time_series(self):
        self.assertEqual(self.first("moyenne mobile d'ordre 3 de 2, 4, 6, 8, 10, 12")[1], "4, 6, 8, 10")
        self.assertEqual(self.first("exponential smoothing alpha 0.3 of 10, 12, 11, 13, 15", "en")[1], "x̂6 = s5 = 12.4828")
        self.assertEqual(self.first("autocorrélation d'ordre 1 de 1, 3, 2, 4, 3, 5")[1], "r1 = -0.1")
        self.assertEqual(self.first("taux de croissance annuel moyen de 100 à 150 en 5 ans")[1], "8.447 %")
        self.assertEqual(self.first("indice base 100 de 50, 55, 60, 66")[1], "100, 110, 120, 132")

    def test_further_statistics(self):
        self.assertEqual(self.first("Cohen's kappa [[20, 5], [10, 15]]", "en"), ("Cohen's kappa", "κ = 0.4"))
        self.assertIn("S(8) = 0.3", self.first("estimateur de Kaplan-Meier durées 3, 5, 5+, 8, 10+")[1])
        self.assertEqual(self.first("régression multiple de y = 1, 2, 3, 5 sur x1 = 1, 2, 3, 4 et x2 = 0, 1, 0, 1")[1], "ŷ = -0.5 + 1.25 x1 + 0.25 x2")
        self.assertEqual(self.first("adjusted R squared R² = 0.8, n = 30, k = 3", "en")[1], "R²adj = 0.77692")
        self.assertEqual(self.first("carte de contrôle moyenne 50, écart type 2, n = 4")[1], "LSC = μ + 3σ/√n = 53 | LC = 50 | LIC = μ − 3σ/√n = 47")


class EconomicsLifeSciencesTests(unittest.TestCase):
    """Round 17 (part C): economics (elasticity, equilibrium and surpluses, costs and profit, Cobb-Douglas, Gini,
    Herfindahl, Fisher, multiplier, real GDP), astronomy and biology and medicine."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_elasticity_and_markets(self):
        self.assertIn("= -2/3 ≈ -0.666667", self.first("élasticité-prix de la demande Q = 100 - 2P en P = 20")[1])
        self.assertIn("= -11/19 ≈ -0.578947", self.first("arc elasticity price 10 to 12 quantity 100 to 90", "en")[1])
        self.assertEqual(self.first("équilibre du marché demande Q = 100 - 2P, offre Q = 3P - 20")[1], "P* = 24 | Q* = 52")
        title, text = self.first("consumer surplus demand P = 50 - Q price 20", "en")
        self.assertEqual(title, "Consumer surplus")
        self.assertIn("= 450", text)
        self.assertIn("Cm(q) = C'(q) = 3*q^2 - 12*q + 15", self.first("coût marginal de C(q) = q^3 - 6q^2 + 15q + 10")[1])
        self.assertEqual(self.first("profit maximization R(q) = 100q - q^2, C(q) = 20q + 300", "en")[1], "q* = 40 | π(q*) = 1300")

    def test_optimisation_and_indices(self):
        self.assertIn("K* = 25, L* = 25/2", self.first("fonction de Cobb-Douglas Q = K^0.5 L^0.5, maximiser sous 2K + 4L = 100")[1])
        self.assertIn("= 0.25", self.first("Gini coefficient of incomes 10, 20, 30, 40", "en")[1])
        self.assertIn("= 3000", self.first("indice de Herfindahl parts 40 %, 30 %, 20 %, 10 %")[1])
        self.assertIn("≈ 2.9412%", self.first("real interest rate nominal 5% inflation 2%", "en")[1])
        self.assertEqual(self.first("multiplicateur keynésien propension marginale à consommer 0.8")[1], "k = 1 / (1 − 0.8) = 5")
        self.assertIn("= 1000", self.first("real GDP nominal 1100 deflator 110", "en")[1])
        self.assertEqual(self.first("indice de Laspeyres")[0], "Formule")
        self.assertEqual(self.first("point mort et seuil de rentabilité")[0], "Seuil de rentabilité")
        self.assertIn("250", self.first("seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 €")[1])

    def test_astronomy(self):
        self.assertEqual(self.first("altitude d'un satellite géostationnaire")[1], "≈ 35786.1 km")
        self.assertEqual(self.first("distance of a star with parallax 0.1 arcsec", "en")[1], "10 pc")
        self.assertEqual(self.first("magnitude absolue d'une étoile de magnitude 5 à 10 parsecs")[1], "5")
        self.assertEqual(self.first("Schwarzschild radius of the Sun", "en")[1], "≈ 2.95334 km")
        self.assertEqual(self.first("loi de Hubble vitesse de récession à 100 Mpc")[1], "7000 km/s")
        self.assertIn("≈ 28487.1 km/s", self.first("redshift z = 0.1 velocity", "en")[1])
        self.assertIn("≈ 36.0375", self.first("luminosité d'une étoile de rayon 2 rayons solaires et température 10000 K")[1])
        self.assertEqual(self.first("synodic period of Mars", "en")[1], "≈ 779.934 days")
        self.assertEqual(self.first("distance Terre-Lune en secondes-lumière")[1], "≈ 1.28222 s")
        self.assertEqual(self.first("surface gravity on Mars", "en")[1], "≈ 3.72798 m/s²")

    def test_epidemiology_and_genetics(self):
        text = self.first("modèle SIR β = 0.3, γ = 0.1, population 1000, 1 infecté")[1]
        self.assertIn("R₀ = β/γ = 0.3/0.1 = 3", text)
        self.assertIn("≈ 300.8", text)
        self.assertIn("≈ 94.06 %", text)
        self.assertIn("(66.67%)", self.first("herd immunity threshold R0 = 3", "en")[1])
        self.assertIn("AA : p² = 0.49 | Aa : 2pq = 0.42 | aa : q² = 0.09", self.first("équilibre de Hardy-Weinberg p = 0.7")[1])
        self.assertIn("3:1", self.first("Punnett square Aa x Aa", "en")[1])
        self.assertIn("9:3:3:1", self.first("croisement AaBb × AaBb")[1])

    def test_medicine(self):
        text = self.first("concentration plasmatique dose 500 mg, volume 50 L, demi-vie 6 h, après 12 h")[1]
        self.assertIn("C₀ = D/V = 500/50 = 10 mg/L", text)
        self.assertIn("= 2.5 mg/L", text)
        self.assertIn("= 400 mg", self.first("dose de charge concentration cible 10 mg/L volume 40 L")[1])
        self.assertIn("= 1648.75 kcal/day", self.first("basal metabolic rate male 70 kg 175 cm 30 years", "en")[1])
        self.assertIn("N/N₀ = 2^9 = 512", self.first("croissance bactérienne doublement toutes les 20 minutes pendant 3 h")[1])
        self.assertIn("HRmax = 220 − 40 = 180 bpm", self.first("maximum heart rate at 40 years", "en")[1])
        self.assertIn("≈ 41.6667 gouttes/min", self.first("débit de perfusion 1 L en 8 h avec 20 gouttes par mL")[1])
        self.assertEqual(self.first("modèle proie-prédateur de Lotka-Volterra")[0], "Équations")

    def test_neighbours_untouched(self):
        """Nearby phrasings still reach their own handlers."""
        self.assertEqual(self.first("maximiser le bénéfice B(x) = -x^2 + 10x")[1], "x* = 5 | B(x*) = 25")
        self.assertEqual(self.first("1 année-lumière en km")[0], "Résultat")
        self.assertEqual(self.first("poids de 70 kg sur Mars")[0], "Poids")
        self.assertEqual(self.first("magnitude of the vector (3, 4)", "en")[0], "Norm")
        self.assertIn("5730", self.first("demi-vie du carbone 14")[1])
        self.assertNotIn("Gini coefficient", [p["title"] for p in answer("Gini impurity of 0.5, 0.5", "en").get("pods", [])])


class ComputingTextTests(unittest.TestCase):
    """Round 18 (part A): subnets, character codes, Base64, hashes, Unix time, transfer time, text tools, colours."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_networks_and_bits(self):
        self.assertEqual(self.first("sous-réseau 192.168.1.130/26"), ("Adresse réseau", "192.168.1.128/26"))
        self.assertEqual(self.first("broadcast address of 10.20.30.40/12", "en"), ("Broadcast address", "10.31.255.255"))
        self.assertEqual(self.first("masque de sous-réseau d'un /27")[1], "255.255.255.224")
        self.assertIn("1022", self.first("how many hosts in a /22 network", "en")[1])
        self.assertEqual(self.first("12 AND 10")[1].split(" | ")[0], "8")
        self.assertEqual(self.first("décalage à gauche de 5 de 3 bits")[1].split(" | ")[0], "40")
        out = answer("IEEE 754 simple précision de -6.25")
        stored = next(p for p in out["pods"] if p["title"] == "Valeur stockée")
        self.assertIn("-6.25", texts(stored))
        self.assertIn("représenté exactement", texts(stored))

    def test_codes_and_hashes(self):
        self.assertEqual(self.first("code ASCII de A"), ("Code ASCII", "65 | U+0041"))
        self.assertEqual(self.first("UTF-8 encoding of é", "en"), ("UTF-8 encoding", "C3 A9"))
        self.assertEqual(self.first("caractère Unicode U+00E9")[1].split(" | ")[0], "é")
        self.assertEqual(self.first("encoder Bonjour en base64")[1], "Qm9uam91cg==")
        self.assertEqual(self.first("base64 decode SGVsbG8gd29ybGQ=", "en")[1], "Hello world")
        self.assertEqual(self.first("SHA-256 hash of abc", "en")[1], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertEqual(self.first("empreinte MD5 de hello")[1], "5d41402abc4b2a76b9719d911017c592")
        self.assertEqual(self.first("CRC32 de 123456789")[1], "CBF43926 | 3421780262")
        self.assertEqual(self.first("encodage URL de a b&c=d")[1], "a%20b%26c%3Dd")

    def test_time_and_transfer(self):
        self.assertIn("2023-11-14T22:13:20Z", self.first("date du timestamp Unix 1700000000")[1])
        self.assertIn("Tuesday, November 14, 2023", self.first("unix timestamp 1700000000 to date", "en")[1])
        self.assertTrue(self.first("timestamp Unix du 1er janvier 2025")[1].startswith("1735689600"))
        self.assertTrue(self.first("how long to download 4 GB at 100 Mbps", "en")[1].startswith("5 min 20 s"))
        self.assertNotIn("volatile", answer("date du timestamp Unix 1700000000"))

    def test_text_tools(self):
        self.assertEqual(self.first("nombre de lettres dans anticonstitutionnellement")[1], "25")
        self.assertEqual(self.first("nombre de voyelles dans ordinateur")[1], "5")
        self.assertEqual(self.first("inverser le mot bonjour")[1], "ruojnob")
        self.assertIn("Oui", self.first("kayak est-il un palindrome ?")[1])
        self.assertIn("Yes", self.first("are listen and silent anagrams", "en")[1])
        self.assertEqual(self.first("Levenshtein distance between kitten and sitting", "en")[1], "d = 3")
        self.assertEqual(self.first("code Morse de SOS")[1], "... --- ...")
        self.assertEqual(self.first("décoder le Morse ... --- ...")[1], "SOS")
        self.assertEqual(self.first("Soundex of Robert", "en")[1], "R163")
        self.assertEqual(self.first("word count of 'the quick brown fox jumps over the lazy dog'", "en")[1], "9")

    def test_colours(self):
        self.assertEqual(self.first("couleur #FF5733 en RGB")[1], "rgb(255, 87, 51)")
        self.assertEqual(self.first("hsl(210, 50%, 40%) en hexadécimal")[1], "#336699")
        self.assertEqual(self.first("convert #3498db to HSL", "en")[1], "hsl(204.1°, 69.9%, 53.1%)")
        self.assertEqual(self.first("contrast ratio between #777777 and white", "en")[1], "4.47:1")
        self.assertEqual(self.first("couleur complémentaire de #FF5733")[1], "#33DBFF")
        # numbers stay numbers
        self.assertNotIn("Formats", [p["title"] for p in answer("123456 en hexadécimal")["pods"]])
        self.assertNotIn("Nombre de lettres", [p["title"] for p in answer("nombre de chiffres de 2^100")["pods"]])


class EngineeringPhysicsTests(unittest.TestCase):
    """Round 18 (part B): fluids, materials and mechanics, induction, charged particles, hydrogen atom, Heisenberg, Compton,
    particle in a box, heat conduction, Nernst equation for a couple and VSEPR geometry."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_fluids(self):
        title, text = self.first("équation de Bernoulli v1 = 2 m/s, v2 = 6 m/s, P1 = 200 kPa")
        self.assertEqual(title, "Pression P₂")
        self.assertIn("184 kPa", text)
        self.assertIn("9.90454 m/s", self.first("Torricelli's law height 5 m", "en")[1])
        self.assertIn("4 m/s", self.first("équation de continuité section 10 cm², vitesse 2 m/s, section 5 cm²")[1])
        self.assertIn("330.75 N", self.first("drag force Cd = 0.3 A = 2 m^2 v = 30 m/s air", "en")[1])
        out = answer("vitesse limite d'une bille de 1 cm d'acier dans l'eau", "fr")
        self.assertIn("1.3807 m/s", texts(next(p for p in out["pods"] if p.get("primary"))))
        self.assertIn("Régime de Newton", str(out["pods"]))
        out = answer("loi de Poiseuille débit tube R = 1 mm, L = 1 m, ΔP = 1000 Pa, eau", "fr")
        self.assertIn("3.92699 × 10^-7 m³/s", texts(next(p for p in out["pods"] if p.get("primary"))))
        self.assertIn("écoulement laminaire", str(out["pods"]))

    def test_materials_and_mechanics(self):
        self.assertIn("100 MPa", self.first("contrainte et déformation F = 10 kN, section 1 cm², E = 200 GPa, L = 2 m")[1])
        title, text = self.first("cantilever beam deflection F = 1 kN L = 2 m E = 200 GPa I = 8e-6 m^4", "en")
        self.assertEqual(title, "Maximum deflection")
        self.assertIn("1.66667 mm", text)
        title, text = self.first("moment d'inertie d'une section rectangulaire b = 10 cm, h = 20 cm")
        self.assertEqual(title, "Moment quadratique")
        self.assertIn("6666.67 cm⁴", text)
        self.assertEqual(self.first("moment d'inertie d'un disque de masse 2 kg et de rayon 0.5 m")[1], "0.25 kg·m²")
        self.assertIn("i = 3", self.first("gear ratio 20 teeth and 60 teeth", "en")[1])
        self.assertEqual(self.first("avantage mécanique d'un palan à 4 brins")[1], "4")
        self.assertIn("0.314159 s", self.first("période d'un ressort masse 0.5 kg, k = 200 N/m")[1])

    def test_electromagnetism(self):
        self.assertIn("e = -20 V", self.first("force électromotrice induite N = 100, ΔΦ = 0.02 Wb en 0.1 s")[1])
        title, text = self.first("cyclotron radius electron v = 1e6 m/s B = 0.01 T", "en")
        self.assertEqual(title, "Radius of the path")
        self.assertIn("0.000568563 m", text)

    def test_modern_physics(self):
        self.assertIn("E2 = -3.4 eV", self.first("niveaux d'énergie de l'atome d'hydrogène")[1])
        title, text = self.first("wavelength of the hydrogen transition n = 3 to n = 2", "en")
        self.assertIn("656.47 nm", text)
        self.assertIn("visible, red — Hα", text)
        self.assertIn("5.27286 × 10^-25", self.first("principe d'incertitude de Heisenberg Δx = 1e-10 m pour un électron")[1])
        self.assertIn("2.42631 pm", self.first("effet Compton à 90°")[1])
        self.assertIn("E1 ≈ 0.376 eV", self.first("particle in a box L = 1 nm electron energy levels", "en")[1])
        self.assertEqual(self.first("conduction thermique mur 20 cm, λ = 0.8 W/(m·K), 10 m², ΔT = 20 K")[1], "Φ = 800 W")

    def test_chemistry(self):
        title, text = self.first("équation de Nernst Cu2+/Cu E° = 0.34 V, [Cu2+] = 0.01 M")
        self.assertEqual(title, "Potentiel")
        self.assertIn("≈ 0.2808 V", text)
        self.assertIn("≈ 0.3992 V", self.first("équation de Nernst E0 = 0,34 V, n = 2, Q = 0,01")[1])
        self.assertIn("trigonal pyramidal (AX3E1)", self.first("VSEPR shape of NH3", "en")[1])
        self.assertIn("plan carré (AX4E2)", self.first("géométrie VSEPR de XeF4")[1])
        self.assertIn("tétraédrique (AX4E0)", self.first("géométrie VSEPR de NH4+")[1])
        # NH4+ is the ammonium ion (N at −3), not NH with a charge 4+
        self.assertIn("N : −3", self.first("degré d'oxydation de N dans NH4+")[1])
        out = answer("degré d'oxydation du manganèse dans KMnO4", "fr")
        self.assertIn("x + (+1) + 4 × (−2) = 0", str(out["pods"]))

    def test_no_false_positives(self):
        self.assertNotIn("Pression P₂", str(answer("loi de Bernoulli de paramètre 0.3", "fr").get("pods", [])))
        self.assertNotIn("Géométrie", [p["title"] for p in answer("shape of the graph of x^2", "en").get("pods", [])])
        self.assertNotIn("Heat flow", [p["title"] for p in answer("Fourier series of x", "en").get("pods", [])])


class EverydayScienceTests(unittest.TestCase):
    """Round 18 (part C): music, sport and health, weather and ephemerides."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_notes_and_frequencies(self):
        self.assertEqual(self.first("fréquence de la note la4")[1], "f = 440.00 Hz")
        self.assertEqual(self.first("frequency of middle C", "en")[1], "f ≈ 261.63 Hz")
        self.assertEqual(self.first("note de fréquence 330 Hz")[1], "mi4 (MIDI 64, 329.63 Hz)")
        self.assertEqual(self.first("MIDI note 69 frequency", "en")[1], "f = 440.00 Hz")
        self.assertIn("≈ 99.99 cents", self.first("cents between 440 Hz and 466.16 Hz", "en")[1])
        self.assertEqual(self.first("durée d'une noire à 120 bpm")[1], "500 ms | 0.5 s")

    def test_intervals_chords_scales(self):
        self.assertEqual(self.first("intervalle entre do et sol")[1], "quinte juste | 7 demi-tons")
        self.assertEqual(self.first("interval between E4 and C5", "en")[1], "minor sixth | 8 semitones")
        self.assertEqual(self.first("notes in a C major chord", "en")[1], "C, E, G")
        self.assertEqual(self.first("accord de sol 7")[1], "sol, si, ré, fa")
        self.assertEqual(self.first("gamme de ré mineur")[1], "ré, mi, fa, sol, la, si♭, do, ré")
        self.assertEqual(self.first("Bb major scale", "en")[1], "B♭, C, D, E♭, F, G, A, B♭")

    def test_running(self):
        self.assertTrue(self.first("vitesse pour une allure de 5 min/km")[1].startswith("12 km/h"))
        self.assertEqual(self.first("temps d'un marathon à 5 min/km")[1], "3:30:59")
        self.assertEqual(self.first("marathon time at 8 min/mile", "en")[1], "3:29:45")
        self.assertEqual(self.first("VMA 15 km/h allure à 80 %")[1], "5:00 min/km | 8:03 min/mile")
        self.assertEqual(self.first("allure pour 10 km en 50 minutes")[1], "5:00 min/km | 8:03 min/mile")

    def test_fitness(self):
        self.assertEqual(self.first("VO2max test de Cooper 2800 m")[1], "≈ 51.3 mL/(kg·min)")
        self.assertEqual(self.first("calories burned running 30 min 70 kg", "en")[1], "≈ 343 kcal | ≈ 1435 kJ")
        self.assertEqual(self.first("1RM 100 kg pour 5 répétitions")[1], "≈ 116.7 kg")
        self.assertEqual(self.first("masse grasse IMC 24 homme 30 ans")[1], "≈ 19.5 %")
        title, text = self.first("heart rate zones age 30 resting 60", "en")
        self.assertEqual(title, "Training zones")
        self.assertIn("50–60%: 125–138 bpm", text)

    def test_weather(self):
        self.assertEqual(self.first("point de rosée à 25 °C et 60 % d'humidité")[1], "Td ≈ 16.7 °C")
        self.assertEqual(self.first("humidité relative à 25 °C avec un point de rosée de 15 °C")[1], "≈ 53.8 %")
        self.assertEqual(self.first("heat index 90 F 70% humidity", "en")[1], "≈ 106 °F | ≈ 41.1 °C")
        self.assertEqual(self.first("refroidissement éolien -10 °C vent 30 km/h")[1], "≈ -19.5 °C")
        self.assertEqual(self.first("Beaufort scale 50 km/h", "en")[1], "force 7 | near gale")
        self.assertIn("p ≈ 795.0 hPa", self.first("pression atmosphérique à 2000 m d'altitude")[1])
        self.assertIn("h ≈ 1949 m", self.first("altitude pour une pression de 800 hPa")[1])
        self.assertIn("= -4.5 °C", self.first("température à 3000 m si 15 °C au niveau de la mer")[1])
        self.assertIn("error", answer("température à Paris", "fr"))

    def test_ephemerides(self):
        self.assertEqual(self.first("lever et coucher du soleil à Paris le 21 juin 2025")[1], "Lever : 05:47 | Coucher : 21:58")
        self.assertEqual(self.first("sunrise and sunset in London on June 21, 2025", "en")[1], "Sunrise: 04:43 | Sunset: 21:22")
        self.assertEqual(self.first("durée du jour à Montréal le 21 décembre 2025")[1], "8 h 42 min")
        self.assertIn("ne se lève pas", self.first("lever du soleil à Tromsø le 21 décembre 2025")[1])
        self.assertEqual(self.first("phase de la lune le 1er janvier 2026")[1], "gibbeuse croissante")
        self.assertEqual(self.first("prochaine pleine lune après le 1er mars 2026")[1], "mardi 3 mars 2026 | 11:38 UTC")
        self.assertEqual(self.first("summer solstice 2026", "en")[1], "Sunday, June 21, 2026 | 08:25 UTC")
        self.assertEqual(self.first("équinoxe de printemps 2027")[1], "samedi 20 mars 2027 | 20:25 UTC")
        self.assertNotIn("volatile", answer("date du solstice d'été 2026", "fr"))
        self.assertTrue(answer("prochaine pleine lune", "fr").get("volatile"))

    def test_neighbours_untouched(self):
        self.assertEqual(self.first("longueur d'onde du la 440 Hz dans l'air")[0], "Longueur d'onde")
        self.assertEqual(self.first("pression à 10 m de profondeur")[0], "Pression due au fluide")
        self.assertEqual(self.first("fréquence cardiaque maximale à 40 ans")[0], "Fréquence cardiaque maximale")
        self.assertNotIn("Notes", [p["title"] for p in answer("intervalle de confiance à 95 % moyenne 10 écart-type 2 n = 25", "fr").get("pods", [])])
        self.assertEqual(self.first("décalage horaire entre Paris et Tokyo")[0], "Décalage horaire")


class SmallGapsTests(unittest.TestCase):
    """Round 19 (point 1): « valeur de pi », elided apostrophes, float residues in ODEs, word-counting phrasings."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_value_of(self):
        self.assertTrue(self.first("valeur de pi")[1].startswith("≈ 3.14159265358979"))
        self.assertTrue(self.first("value of pi", "en")[1].startswith("≈ 3.14159265358979"))
        self.assertTrue(self.first("numerical value of sqrt(2)", "en")[1].startswith("≈ 1.41421356"))
        self.assertIn("6.62607015", self.first("valeur de la constante de Planck")[1])

    def test_elided_apostrophe_is_not_a_derivative(self):
        out = answer("répartition des sièges D'Hondt 10 sièges A 40000 B 30000 C 20000")
        self.assertNotIn("Dd1", out.get("error", "") + str(out.get("pods")))
        self.assertEqual(self.first("règle de L'Hôpital pour sin(x)/x en 0")[1], "1")
        self.assertIn("exp(x)", self.first("y' = y")[1])

    def test_float_coefficients_in_odes(self):
        self.assertEqual(self.first("P' = 0.1 P (1 - P/100)", "en")[1], "P(x) = 100/(1 - exp(C1/10 - x/10))")
        self.assertIn("sqrt(11)", self.first("y'' + 0.4 y' + 4 y = 0")[1])
        self.assertEqual(self.first("y' = 1e-12 y")[1], "y(x) = C1*exp(x/1000000000000)")

    def test_float_noise_in_ode_steps(self):
        """Steps of a float-coefficient equation: no 7.1e-15 residue, no 1.0 P - 100.0; small coefficients kept."""
        def steps(q):
            return " ".join(s["latex"] or "" for p in answer(q, "fr")["pods"] for s in p.get("steps") or [])
        logistic = steps("P' = 0.1 P (1 - P/100)")
        self.assertNotIn("10^{-15}", logistic)
        self.assertIn(r"10 \ln{\left(P - 100 \right)}", logistic)
        self.assertIn(r"4 \cdot 1 \cdot 4 =", steps("y'' + 0.4 y' + 4 y = 0"))
        self.assertIn(r"10^{-12}", steps("y' = 1e-12 y"))

    def test_word_counting(self):
        self.assertEqual(self.first("nombre de mots de 5 lettres")[1], "11881376")
        self.assertEqual(self.first("number of words of 5 letters", "en")[1], "11881376")
        self.assertEqual(self.first("how many 5-letter words with distinct letters are there", "en")[1], "7893600")
        self.assertIn("8681376", self.first("combien de mots de 5 lettres contiennent au moins une voyelle")[1])
        self.assertIn("7797275", self.first("number of words of 5 letters with at least one vowel", "en")[1])
        self.assertEqual(self.first("nombre de mots dans « le chat dort »")[1], "3")

    def test_katex_safe_interpretations(self):
        """No ^ inside \\text{} (a KaTeX error), no stray backslash at the end."""
        for q, lang in (("density of 500 g in 200 cm^3", "en"), ("half-life first order k = 0.05 s^-1", "en"),
                        ("force pour accélérer 10 kg à 2 m/s^2", "fr"), ("intersection des plans x + y = 1 et y + z = 2", "fr")):
            latex = answer(q, lang)["pods"][0]["items"][0]["latex"]
            self.assertIsNone(re.search(r"\\text\{[^{}]*\^", latex), q)
            self.assertFalse(latex.endswith("\\"), q)


class CheckDigitTests(unittest.TestCase):
    """Round 19 (part A): Luhn, ISBN, ISSN, EAN/UPC, IBAN, RIB, NIR, VAT number, VIN."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_luhn(self):
        self.assertEqual(self.first("algorithme de Luhn 79927398713"), ("Validité", "valide : le chiffre de contrôle 3 est correct"))
        self.assertEqual(self.first("chiffre de contrôle Luhn de 7992739871")[1], "3")
        self.assertEqual(self.first("is the credit card number 4111 1111 1111 1112 valid", "en")[1], "invalid: check digit 2, 1 expected")
        out = answer("credit card number 3782 822463 10005", "en")
        self.assertEqual(texts(next(p for p in out["pods"] if p["title"] == "Network")), "American Express")
        self.assertIn("valid", self.first("IMEI 490154203237518", "en")[1])
        self.assertIn("valide", self.first("SIRET 732 829 320 00074")[1])
        self.assertIn("valid", self.first("Canadian social insurance number 046 454 286", "en")[1])

    def test_books_and_barcodes(self):
        self.assertIn("correct", self.first("vérifier l'ISBN 978-0-306-40615-7")[1])
        self.assertEqual(self.first("ISBN check digit 978030640615", "en")[1], "7")
        self.assertEqual(self.first("convert ISBN 0-306-40615-2 to ISBN-13", "en"), ("ISBN-13", "9780306406157"))
        self.assertEqual(self.first("clé de l'ISBN 030640615")[1], "2")
        self.assertIn("correct", self.first("ISSN 0317-8471", "en")[1])
        self.assertIn("correct", self.first("vérifier le code EAN-13 4006381333931")[1])
        self.assertEqual(self.first("UPC check digit 03600029145", "en")[1], "2")

    def test_bank_and_french_identifiers(self):
        self.assertEqual(self.first("vérifier l'IBAN FR76 3000 6000 0112 3456 7890 189")[1], "valide : la clé 76 est correcte")
        self.assertEqual(self.first("IBAN DE89 3704 0044 0532 0130 01", "en")[1], "invalid: check key 89, 62 expected")
        self.assertEqual(self.first("clé IBAN de FR?? 3000 6000 0112 3456 7890 189")[1], "76")
        self.assertEqual(self.first("clé RIB banque 30006 guichet 00001 compte 12345678901")[1], "89")
        self.assertEqual(self.first("clé du numéro de sécurité sociale 2 55 08 14 168 025")[1], "38")
        self.assertEqual(self.first("numéro de TVA intracommunautaire du SIREN 404833048")[1], "FR83404833048")
        self.assertIn("valid", self.first("VIN check digit 1M8GDM9AXKP042788", "en")[1])
        self.assertIn("X attendu", self.first("vérifier le VIN 1M8GDM9A1KP042788")[1])

    def test_false_positives(self):
        for q, lang in (("17 mod 10", "fr"), ("sin(30)", "en"), ("TVA 20 % sur 100 €", "fr"), ("vin rouge 13 %", "fr"),
                        ("is 79927398713 prime", "en"), ("CRC32 de 123456789", "fr")):
            out = answer(q, lang)
            self.assertFalse(any(p["title"] in ("Validité", "Validity", "Chiffre de contrôle", "Check digit") for p in out.get("pods", [])), q)


class VotingTests(unittest.TestCase):
    """Round 19 (part B): seat apportionment, preference voting, Banzhaf and Shapley-Shubik indices."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_divisor_methods(self):
        self.assertEqual(self.first("méthode d'Hondt 8 sièges : A 100000, B 80000, C 30000, D 20000"),
                         ("Répartition des sièges", "A : 4 ; B : 3 ; C : 1 ; D : 0"))
        self.assertEqual(self.first("Sainte-Lague 8 seats A 100000, B 80000, C 30000, D 20000", "en"),
                         ("Seat allocation", "A: 3; B: 3; C: 1; D: 1"))
        self.assertEqual(self.first("Huntington-Hill 10 sièges A 4500000 B 2100000 C 900000 D 500000")[1], "A : 5 ; B : 3 ; C : 1 ; D : 1")
        self.assertEqual(self.first("méthode d'Adams 6 sièges A 500 B 300 C 200")[1], "A : 3 ; B : 2 ; C : 1")
        out = answer("répartir 6 sièges entre la liste A (12000 voix), la liste B (8000 voix) et la liste C (3000 voix) selon la méthode D'Hondt")
        self.assertIn("Égalité", [p["title"] for p in out["pods"]])
        out = answer("méthode D'Hondt 7 sièges avec un seuil de 5 % : A 52000, B 31000, C 12000, D 4000")
        self.assertIn("D (4.04 %)", texts(next(p for p in out["pods"] if p["title"] == "Seuil électoral")))

    def test_largest_remainder(self):
        q = " 10 sièges Jaunes 47000, Blancs 16000, Rouges 15800, Verts 12000, Bleus 6100, Roses 3100"
        self.assertEqual(self.first("plus forts restes quota de Hare" + q)[1],
                         "Jaunes : 5 ; Blancs : 2 ; Rouges : 1 ; Verts : 1 ; Bleus : 1 ; Roses : 0")
        self.assertEqual(self.first("quota de Droop" + q)[1], "Jaunes : 5 ; Blancs : 2 ; Rouges : 2 ; Verts : 1 ; Bleus : 0 ; Roses : 0")
        title, text = self.first("répartition de" + q)
        self.assertEqual(title, "Comparaison des méthodes")
        self.assertIn("Sainte-Laguë : Jaunes 4, Blancs 2, Rouges 2, Verts 1, Bleus 1, Roses 0", text)

    def test_preference_voting(self):
        self.assertEqual(self.first("Borda 5 votants A>B>C, 3 votants B>C>A, 2 votants C>A>B"), ("Vainqueur", "A (12 points)"))
        self.assertEqual(self.first("Condorcet winner 4: A>B>C, 3: B>C>A, 2: C>A>B", "en")[1], "none: cycle A > B > C > A")
        self.assertEqual(self.first("vainqueur de Condorcet 23 : A>B>C, 19 : B>C>A, 16 : C>B>A, 2 : C>A>B")[1], "B")
        self.assertEqual(self.first("instant runoff 8: A>B>C, 7: B>C>A, 5: C>B>A", "en")[1], "B")
        self.assertEqual(self.first("scrutin majoritaire à un tour 8 : A>B>C, 7 : B>C>A, 5 : C>B>A")[1], "A")
        self.assertEqual(self.first("méthode de Copeland 4 : A>B>C>D, 3 : B>C>D>A, 2 : D>C>A>B")[1], "égalité entre B, C")
        self.assertIn("instant-runoff voting: B", self.first("who wins the election 8: A>B>C, 7: B>C>A, 5: C>B>A", "en")[1])

    def test_power_indices(self):
        self.assertEqual(self.first("indice de Banzhaf [6; 4, 3, 2]"),
                         ("Indice de Banzhaf", "A : 3/5 (60 %) ; B : 1/5 (20 %) ; C : 1/5 (20 %)"))
        self.assertEqual(self.first("Shapley-Shubik index [6; 4, 3, 2]", "en")[1], "A: 2/3 (66.7%); B: 1/6 (16.7%); C: 1/6 (16.7%)")
        self.assertEqual(self.first("pouvoir de vote quota 8 poids 5, 3, 2, 2")[1],
                         "A : 1/2 (50 %) ; B : 3/10 (30 %) ; C : 1/10 (10 %) ; D : 1/10 (10 %)")
        out = answer("indice de Banzhaf [6; 4, 3, 2]")
        self.assertIn("{A, B} ; {A, C}", texts(next(p for p in out["pods"] if p["title"] == "Coalitions gagnantes minimales")))

    def test_not_stolen(self):
        for q, lang in (("circuit hamiltonien du graphe K4", "fr"), ("Adams-Bashforth method y' = y, h = 0.1", "en"),
                        ("fraction continue [2; 1, 2, 1]", "fr"), ("Hill cipher of HELP with key [[3, 3], [2, 5]]", "en"),
                        ("reste de 17 divisé par 5", "fr"), ("majorité absolue de 577 députés", "fr")):
            out = answer(q, lang)
            titles = [p["title"] for p in out.get("pods", [])]
            self.assertFalse({"Répartition des sièges", "Seat allocation", "Comparaison des méthodes", "Vainqueur",
                              "Indice de Banzhaf"} & set(titles), q)
        self.assertNotIn("Duels", str(answer("préférences A>B")))


class PuzzleTests(unittest.TestCase):
    """Round 19 (part C): sudoku, N queens, magic and Latin squares, Tower of Hanoi, cryptarithms, Josephus, sliding puzzles."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def pod(self, query, title, lang="fr"):
        out = answer(query, lang)
        return texts(next(p for p in out["pods"] if p["title"] == title))

    def test_sudoku(self):
        grid = "530070000600195000098000060800060003400803001700020006060000280000419005000080079"
        self.assertEqual(self.first("résoudre le sudoku " + grid),
                         ("Solution", "534678912 / 672195348 / 198342567 / 859761423 / 426853791 / 713924856 / 961537284 / 287419635 / 345286179"))
        self.assertEqual(self.pod("sudoku " + grid, "Unicité"), "Solution unique.")
        dots = "53..7....6..195....98....6.8...6...34..8.3..17...2...6.6....28....419..5....8..79"
        self.assertTrue(self.first("solve sudoku " + dots, "en")[1].startswith("534678912"))
        hard = "800000000003600000070090200050007000000045700000100030001000068008500010090000400"
        self.assertTrue(self.first("sudoku " + hard)[1].startswith("812753649 / 943682175"))
        self.assertIn("Several solutions", self.pod("sudoku " + "0" * 81, "Uniqueness", "en"))
        self.assertIn("deux fois", answer("sudoku 11" + "0" * 79)["error"])
        self.assertIn("6670903752021072936960", self.first("nombre de grilles de sudoku")[1])

    def test_queens(self):
        self.assertEqual(self.first("problème des 8 reines"), ("Nombre de solutions", "92"))
        self.assertEqual(self.first("problème des huit reines")[1], "92")
        self.assertEqual(self.first("how many ways to place 6 queens on a 6x6 board", "en")[1], "4")
        self.assertEqual(self.first("number of solutions to the 10 queens problem", "en")[1], "724")
        self.assertEqual(self.pod("8 queens", "Chess notation", "en"), "a1, b5, c8, d6, e3, f7, g2, h4")
        self.assertEqual(self.first("27 queens", "en")[1], "234907967154122528")

    def test_magic_and_latin_squares(self):
        self.assertEqual(self.first("carré magique d'ordre 3"), ("Carré magique", "8 1 6 / 3 5 7 / 4 9 2"))
        for n, m in ((4, 34), (6, 111), (10, 505)):
            self.assertIn(f"= {m}", self.pod(f"magic square of order {n}", "Magic constant", "en"))
            self.assertIn(f"sum to {m}", self.pod(f"magic square of order {n}", "Check", "en"))
        self.assertIn("= 34", self.first("constante magique d'ordre 4")[1])
        self.assertTrue(self.first("[[2,7,6],[9,5,1],[4,3,8]] est-il un carré magique")[1].startswith("Oui"))
        self.assertTrue(self.first("carré magique [[1,2,3],[4,5,6],[7,8,9]]")[1].startswith("Non"))
        self.assertEqual(self.first("number of latin squares of order 5", "en")[1], "161280")
        self.assertEqual(self.first("carré latin d'ordre 4")[1], "1 2 3 4 / 2 3 4 1 / 3 4 1 2 / 4 1 2 3")

    def test_hanoi_josephus_sliding(self):
        self.assertEqual(self.first("tours de Hanoï avec 4 disques")[1], "2^4 − 1 = 15")
        self.assertIn("7. disk 1: A → C", self.pod("tower of hanoi with 3 disks", "Moves", "en"))
        self.assertEqual(self.first("problème de Josèphe avec 41 personnes, une sur 3")[1], "J(41, 3) = 31")
        self.assertEqual(self.first("Josephus problem with 100 people", "en")[1], "J(100, 2) = 73")
        self.assertTrue(self.first("taquin 1 2 3 4 5 6 7 8 9 10 11 12 13 15 14 0")[1].startswith("Non"))
        self.assertTrue(self.pod("taquin 3x3 8 6 7 2 5 4 3 0 1", "Solution optimale").startswith("31 coups"))

    def test_cryptarithms(self):
        self.assertEqual(self.first("SEND + MORE = MONEY"), ("Solution", "9567 + 1085 = 10652"))
        self.assertEqual(self.first("solve the cryptarithm TO + GO = OUT", "en")[1], "21 + 81 = 102")
        self.assertEqual(self.first("cryptarithme : un + un + neuf = onze")[1], "81 + 81 + 1987 = 2149")
        self.assertEqual(self.first("cryptarithm AB * CD = EFGH", "en")[0], "One solution")

    def test_no_false_positives(self):
        self.assertIn("Vrai", self.first("9567 + 1085 = 10652")[1])
        self.assertIn("A = -B + C", self.first("A + B = C")[1])
        self.assertNotIn("Solution", [p["title"] for p in answer("AB + BC = AC")["pods"]])
        self.assertIn("1/221", self.first("probabilité de tirer 2 reines")[1])
        self.assertEqual(self.first("déterminant de [[2,7,6],[9,5,1],[4,3,8]]")[1], "-360")
        self.assertNotIn("Nombre minimal de déplacements", str(answer("heure à Hanoï")))


class CalendarTests(unittest.TestCase):
    """Round 20 (part A): business days, public holidays, other calendars, religious feasts, clocks."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_business_days(self):
        self.assertEqual(self.first("nombre de jours ouvrés entre le 1er mars 2027 et le 30 avril 2027")[1], "44")   # lundi de Pâques
        self.assertEqual(self.first("jours ouvrés entre le 1er mai 2027 et le 31 mai 2027 au Québec")[1], "20")     # patriotes
        self.assertEqual(self.first("jours ouvrables du 1er mai 2027 au 31 mai 2027")[1], "22")
        self.assertEqual(self.first("business days between 2027-01-01 and 2027-03-31", "en")[1], "64")             # no country
        self.assertEqual(self.first("business days between January 1 2027 and March 31 2027 in the US", "en")[1], "61")
        self.assertEqual(self.first("working days from 2027-12-20 to 2028-01-05 in the UK", "en")[1], "10")          # substitutes

    def test_public_holidays(self):
        fr = self.first("jours fériés en France en 2027")[1]
        self.assertEqual(fr.count(" | "), 10)
        self.assertIn("lun. 17 mai 2027", fr)
        self.assertIn("lun. 24 mai 2027", self.first("jours fériés au Québec 2027")[1])
        self.assertIn("Thu, Nov 25, 2027", self.first("public holidays in the US 2027", "en")[1])
        self.assertIn("Tue, Dec 28, 2027", self.first("bank holidays 2027 in the UK", "en")[1])

    def test_other_calendars(self):
        self.assertEqual(self.first("1er janvier 2000 en calendrier julien")[1], "samedi 19 décembre 1999")
        self.assertEqual(self.first("4 octobre 1582 julien en grégorien")[1], "jeudi 14 octobre 1582")
        self.assertEqual(self.first("December 25 2026 in the Hebrew calendar", "en")[1], "15 Tevet 5787")
        self.assertEqual(self.first("15 nissan 5786")[1], "jeudi 2 avril 2026")
        self.assertEqual(self.first("1 Tishrei 5787", "en")[1], "Saturday, September 12, 2026")
        self.assertEqual(self.first("calendrier musulman 1er janvier 2027")[1], "22 rajab 1448")
        self.assertEqual(self.first("14 juillet 1794 en calendrier républicain")[1], "sextidi 26 messidor an II")
        self.assertEqual(self.first("18 brumaire an VIII")[1], "samedi 9 novembre 1799")
        self.assertEqual(self.first("9 thermidor an II en grégorien")[1], "dimanche 27 juillet 1794")
        self.assertIn("Thursday, June 23, 1776", self.first("July 4 1776 in other calendars", "en")[1])

    def test_chinese_year(self):
        self.assertEqual(self.first("année chinoise 2027")[1], "Chèvre de feu")
        self.assertEqual(self.first("chinese zodiac 1990", "en")[1], "Metal Horse")
        self.assertEqual(self.first("signe chinois du 20 janvier 1990")[1], "Serpent de terre")      # before 27 January 1990
        self.assertEqual(self.first("Chinese new year 2028", "en")[1], "Wednesday, January 26, 2028")
        self.assertEqual(self.first("nouvel an chinois 2034")[1], "dimanche 19 février 2034")       # the 2033 leap month

    def test_feasts(self):
        self.assertEqual(self.first("Pâques orthodoxe 2027")[1], "dimanche 2 mai 2027")
        self.assertEqual(self.first("mercredi des cendres 2027")[1], "mercredi 10 février 2027")
        self.assertEqual(self.first("Roch Hachana 2027")[1], "samedi 2 octobre 2027")
        self.assertEqual(self.first("Yom Kippur 2026", "en")[1], "Monday, September 21, 2026")
        self.assertEqual(self.first("Passover 2027", "en")[1], "Thursday, April 22, 2027")
        self.assertTrue(self.first("ramadan 2027")[1].startswith("lundi 8 février 2027"))
        self.assertEqual(self.first("premier dimanche de l'Avent 2026")[1], "dimanche 29 novembre 2026")

    def test_clocks(self):
        out = answer("heure à New York")
        self.assertTrue(out.get("volatile"))
        self.assertIn("America/New_York", str(out))
        zone = next(p for p in answer("fuseau horaire de New York")["pods"] if p.get("primary"))
        self.assertEqual(zone["items"][0]["latex"], r"\text{America/New\_York}")          # escaped for KaTeX
        self.assertEqual(self.first("quand il est 9 h à Tokyo, quelle heure est-il à Singapour")[1], "08:00")   # no summer time
        self.assertEqual(self.first("9 am in Tokyo to Singapore", "en")[1], "08:00")
        self.assertIsNotNone(re.fullmatch(r"\d\d:\d\d.*", self.first("time in London", "en")[1]))

    def test_age_phrasings(self):
        self.assertIn("ans,", self.first("âge si né le 3 mai 1980")[1])
        self.assertIn("years,", self.first("how old am I if born on May 3 1980", "en")[1])


class WordplayTests(unittest.TestCase):
    """Round 20 (part C): numbers in words, Roman numerals, Scrabble, NATO alphabet, pangrams, letter sums, LCS."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return texts(pod)

    def test_french_spellings(self):
        from symbolic.numbers import french_ordinal, french_words
        self.assertEqual(french_words(2300000), "deux millions trois-cent-mille")
        self.assertEqual(french_words(2300000, reform=False), "deux millions trois cent mille")
        self.assertEqual(french_words(280000, reform=False), "deux cent quatre-vingt mille")
        self.assertEqual(french_words(1971, reform=False), "mille neuf cent soixante et onze")
        self.assertEqual(french_words(200000000), "deux-cents millions")
        self.assertEqual(french_words(81, variant="ch"), "huitante-et-un")
        self.assertEqual(french_words(80, variant="be"), "quatre-vingts")
        self.assertEqual(french_words(97, variant="be"), "nonante-sept")
        self.assertEqual(french_ordinal(21), "vingt-et-unième")
        self.assertEqual(french_ordinal(80), "quatre-vingtième")
        self.assertEqual(french_ordinal(1, feminine=True), "première")

    def test_numbers_in_words(self):
        self.assertIn("trois virgule soixante-quinze", self.first("écrire 3,75 en toutes lettres"))
        self.assertIn("trois virgule zéro cinq", self.first("3,05 en lettres"))
        self.assertEqual(self.first("1 234,56 € en lettres"), "mille-deux-cent-trente-quatre euros et cinquante-six centimes")
        self.assertEqual(self.first("1 000 000 € en lettres"), "un million d'euros")
        self.assertEqual(self.first("21,01 £ en lettres"), "vingt-et-une livres et un penny")
        self.assertEqual(self.first("21e en lettres"), "vingt-et-unième")
        self.assertEqual(self.first("91 en lettres (suisse)"), "nonante-et-un")
        self.assertEqual(self.first("1971 en lettres orthographe traditionnelle"), "mille neuf cent soixante et onze")
        self.assertIn("mille neuf cent quatre-vingt-quatre", self.first("nombre en lettres 1984"))
        self.assertEqual(self.first("septante-cinq en chiffres"), "75")
        self.assertIn("three point seven five", self.first("3.75 in words", "en"))
        self.assertEqual(self.first("$1,234.56 in words", "en"), "one thousand two hundred thirty-four dollars and fifty-six cents")
        self.assertEqual(self.first("21st in words", "en"), "twenty-first")

    def test_roman_numerals(self):
        self.assertEqual(self.first("chiffres romains 1994"), "MCMXCIV")
        self.assertEqual(self.first("roman numerals for 2026", "en"), "MMXXVI")
        self.assertEqual(self.first("XIV + XXVIII"), "XLII")
        self.assertEqual(self.first("C / VII"), "XIV reste II")

    def test_letter_games(self):
        self.assertIn("36 points", self.first("score au scrabble de whisky"))
        self.assertIn("26 points", self.first("scrabble score of quixotic", "en"))
        self.assertIn("66 points", self.first("score au scrabble de kiwi, mot compte triple"))
        self.assertEqual(self.first("NATO alphabet for hello", "en"), "Hotel Echo Lima Lima Oscar")
        self.assertIn("Yes", self.first('is "the quick brown fox jumps over the lazy dog" a pangram', "en"))
        self.assertIn("Non", self.first("pangramme : bonjour tout le monde"))
        self.assertEqual(self.first("somme des lettres de bonjour"), "95")
        self.assertEqual(self.first("longest common subsequence of ABCBDAB and BDCABA", "en"), "4")
        self.assertEqual(self.first("plus longue sous-chaîne commune de bonjour et jourdain"), "4")
        self.assertIn("SOS", self.first("morse code ... --- ...", "en"))
        self.assertIn("3", self.first("levenshtein distance kitten sitting", "en"))
        self.assertIn("3", self.first("hamming distance karolin kathrin", "en"))

    def test_no_false_positives(self):
        self.assertNotIn("pangramme ?", str(answer("pangramme")))
        self.assertIn("A + B", str(answer("A + B")))
        self.assertNotIn("Scrabble", str(answer("score of 3 dice", "en")))
        self.assertIn("MMXXVI", str(answer("MMXXVI")))


class GamblingTests(unittest.TestCase):
    """Round 20 (part B): games and chance."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_monty_hall_and_petersburg(self):
        self.assertIn("P = 2/3", self.first("problème de Monty Hall")[1])
        self.assertIn("99/100", self.first("Monty Hall problem with 100 doors", "en")[1])
        self.assertIn("9/80", self.first("Monty Hall 10 portes le présentateur ouvre 1 porte")[1])
        self.assertIn("+∞", self.first("paradoxe de Saint-Pétersbourg")[1])
        self.assertIn("30.86", self.first("St Petersburg paradox with a bank of 1 billion", "en")[1])

    def test_gamblers_ruin(self):
        self.assertIn("1/2", self.first("ruine du joueur p = 0,5 mise 10 objectif 20")[1])
        self.assertIn("0.231219", self.first("ruine du joueur p = 0,47 capital 10 objectif 20")[1])
        self.assertIn("0.119175", self.first("gambler's ruin p = 0.49 start 50 goal 100", "en")[1])

    def test_odds_and_kelly(self):
        self.assertIn("p = 2/7", self.first("cote 5/2 en probabilité")[1])
        self.assertIn("p = 1/4", self.first("convert odds 3:1 to probability", "en")[1])
        self.assertIn("p = 3/4", self.first("odds 3:1 in favor", "en")[1])
        self.assertIn("p = 2/3", self.first("american odds -200", "en")[1])
        self.assertIn("p = 2/5", self.first("cote décimale 2,5")[1])
        self.assertEqual(self.first("probabilité 0,25 en cote")[1], "c = 1/p = 4")
        self.assertIn("4.809", self.first("marge du bookmaker cotes 2,10 3,40 3,60")[1])
        self.assertIn("= 1/5 (20 %)", self.first("critère de Kelly p = 0,6 cote 2")[1])
        self.assertIn("101/1820", self.first("kelly criterion p = 0.55 odds 1.91", "en")[1])
        self.assertIn("≤ 0", self.first("critère de Kelly p = 0,4 cote 2")[1])

    def test_dice_and_cards(self):
        self.assertIn("244/495", self.first("probabilité de gagner au craps")[1])
        self.assertIn("949/1980", self.first("craps don't pass probability", "en")[1])
        self.assertIn("347897/7558272", self.first("probabilité d'un yahtzee")[1])     # = 2783176/6^10
        self.assertIn("1/1296", self.first("probability of a yahtzee in one roll", "en")[1])
        self.assertIn("25/648", self.first("probabilité d'un full au yams")[1])
        self.assertIn("635013559600", self.first("nombre de mains possibles au bridge")[1])
        self.assertIn("53644737765488792839237440000", self.first("number of bridge deals", "en")[1])
        self.assertIn("21.55", self.first("probabilité d'une répartition 4-4-3-2 au bridge")[1])

    def test_lotteries(self):
        self.assertIn("1/19068840", self.first("grille de loto")[1])
        self.assertIn("1/139838160", self.first("probabilité de gagner à l'euromillions")[1])
        self.assertIn("1/292201338", self.first("probability of winning powerball", "en")[1])
        self.assertIn("1/290472336", self.first("mega millions odds", "en")[1])
        self.assertIn("1/13983816", self.first("lotto 6/49 odds", "en")[1])
        out = answer("powerball expected value jackpot 500 million", "en")
        self.assertIn("0.03102", str(out))
        self.assertIn("C(49, 6) = 13983816", self.first("probabilité de gagner au loto 6 parmi 49")[1])   # unchanged
        self.assertIn("C(49, 6)", str(answer("lottery odds 6 of 49", "en")["pods"][0]))

    def test_roulette_and_martingale(self):
        self.assertIn("1/37", self.first("roulette européenne")[1])
        self.assertIn("P = 9/19", self.first("american roulette red", "en")[1])
        self.assertIn("(19/37)^10", self.first("martingale roulette")[1])
        self.assertIn("21.01", self.first("martingale roulette mise 1 capital 1000 sur 200 tours")[1])

    def test_elo_nim_and_games(self):
        self.assertIn("0.7597", self.first("elo rating expected score 1600 vs 1400", "en")[1])
        self.assertIn("1524.3", self.first("classement elo 1500 contre 1700 victoire k = 32")[1])
        self.assertEqual(self.first("nim tas 3 4 5")[1], "retirer 2 du tas 1 (3 → 1)")
        self.assertEqual(self.first("nim heaps 3 4 5 winning move", "en")[1], "take 2 from heap 1 (3 → 1)")
        self.assertEqual(self.first("nim 1 1 2 misère")[1], "retirer 1 du tas 3 (2 → 1)")
        self.assertIn("Position perdante", self.first("jeu de Marienbad")[1])
        self.assertIn("(Avouer, Avouer)", self.first("dilemme du prisonnier")[1])
        self.assertIn("43252003274489856000", self.first("nombre de combinaisons du rubik's cube")[1])
        self.assertEqual(self.first("number of positions of a 2x2 rubik's cube", "en")[1], "3674160")
        self.assertIn("7401196841564901869874093974498574336000000000", self.first("4x4 rubik's cube positions", "en")[1])
        self.assertIn("10^120", self.first("échecs nombre de Shannon")[1])

    def test_nim_against_brute_force(self):
        from functools import lru_cache
        from itertools import product

        from symbolic.handlers.gambling import _nim_losing

        @lru_cache(None)
        def losing(h, misere):
            if not any(h):
                return not misere
            return all(not losing(tuple(sorted(h[:i] + (s,) + h[i + 1:])), misere) for i, x in enumerate(h) for s in range(x))
        for h in product(range(5), repeat=3):
            if any(h):
                for misere in (False, True):
                    self.assertEqual(losing(tuple(sorted(h)), misere), _nim_losing(list(h), misere), (h, misere))

    def test_no_false_positives(self):
        self.assertIn("error", answer("Monty Python"))
        self.assertNotIn("Kelly", str(answer("odds ratio 2x2 table [[10, 20], [30, 40]]", "en")))
        wheatstone = answer("Wheatstone bridge R1 = 100 R2 = 200 R3 = 150", "en")      # the circuit, not the card game
        self.assertEqual([p["title"] for p in wheatstone["pods"]][1], "Unknown resistance at balance")
        self.assertNotIn("roulette", str(answer("martingale processus stochastique")).lower())


    def test_lottery_expected_value(self):
        """Asked for the expected value: it is the main answer; pari-mutuel games use the payout rate (default 50 %)."""
        out = answer("espérance du gain au loto")
        main = next(p for p in out["pods"] if p.get("primary"))
        self.assertEqual(main["title"], "Espérance de gain")
        self.assertIn("≈ -1.1 €", texts(main))
        self.assertIn("≈ -1.59 $", texts(next(p for p in answer("lotto 6/49 expected value payout 47%", "en")["pods"] if p.get("primary"))))
        self.assertEqual(next(p for p in answer("probabilité de gagner à l'euromillions")["pods"] if p.get("primary"))["title"],
                         "Probabilité de gagner le gros lot")

class TimeScaleTests(unittest.TestCase):
    """SYMBOLIC_TIME_SCALE multiplies the wall-clock limits (tools/run_tests.py: 3); unset, bad or out of range: clamped."""

    def test_scale(self):
        import os
        from unittest import mock
        from symbolic.handlers.common import _time_scale
        for value, expected in ((None, 1.0), ("3", 3.0), ("abc", 1.0), ("0.2", 1.0), ("50", 10.0)):
            env = {k: v for k, v in os.environ.items() if k != "SYMBOLIC_TIME_SCALE"}
            if value is not None:
                env["SYMBOLIC_TIME_SCALE"] = value
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(_time_scale(), expected, value)


class HomeTests(unittest.TestCase):
    """Round 21 (part A): building, household electricity, cars, money; statistics of space-separated lists."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_building(self):
        self.assertIn("= 2 L", self.first("surface de peinture pour un mur de 4 m par 2,5 m deux couches")[1])
        self.assertIn("→ 147", self.first("nombre de carreaux 30 cm pour 12 m²")[1])
        self.assertIn("= 2.4 m³", self.first("volume de béton dalle 5 m par 4 m épaisseur 12 cm")[1])
        self.assertIn("= 200", self.first("nombre de parpaings pour un mur de 10 m sur 2 m")[1])
        self.assertIn("16.7°", self.first("pente d'un toit 30 % en degrés")[1])
        self.assertIn("26.57°", self.first("6/12 roof pitch", "en")[1])
        self.assertIn("16 contremarches", self.first("escalier hauteur 280 cm formule de Blondel")[1])
        self.assertIn("0.926 yd³", self.first("how many bags of mulch for 100 square feet 3 inches deep", "en")[1])

    def test_electricity(self):
        self.assertIn("= 1.50 €", self.first("coût électrique d'un appareil de 2000 W pendant 3 h à 0,25 €/kWh")[1])
        self.assertIn("= 0.08 $", self.first("cost to run a 100 W bulb 5 hours per day at 15 cents per kWh", "en")[1])  # half up
        self.assertIn("8.83 V", self.first("chute de tension câble 2,5 mm² 30 m 16 A")[1])
        self.assertTrue(self.first("section de câble pour 20 A sur 40 m")[1].startswith("sur 40 m : 4 mm²"))
        self.assertIn("12 AWG", self.first("wire gauge for 20 amps", "en")[1])

    def test_cars(self):
        self.assertIn("39.2 mpg (US)", self.first("consommation 6 l/100 km en mpg")[1])
        self.assertIn("7.84 L/100 km", self.first("30 mpg to l/100km", "en")[1])
        self.assertIn("= 54.00 €", self.first("coût d'un trajet de 500 km à 6 l/100 km essence à 1,80 €")[1])
        self.assertIn("134 kg", self.first("empreinte carbone de 1000 km en voiture diesel à 5 l/100 km")[1])

    def test_money(self):
        self.assertIn("= 9.60", self.first("pourboire 15 % sur 64 €")[1])
        self.assertIn("33.00 € par personne", self.first("pourboire 10 % sur 120 € pour 4 personnes")[1])
        self.assertIn("47.20 $", self.first("split 120 dollars among 3 people with 18% tip", "en")[1])
        self.assertIn("3.33 €/kg", self.first("prix au kilo 2,50 € les 750 g")[1])
        self.assertIn("= 100.00 €", self.first("prix TTC 120 € TVA 20 % en HT")[1])
        self.assertIn("= 113.74 €", self.first("120 € TTC en HT taux 5,5 %")[1])
        self.assertIn("= 114.98 $", self.first("taxes au Québec sur 100 $")[1])

    def test_small_gaps(self):
        self.assertTrue(self.first("écart-type de 2 4 4 4 5 5 7 9")[1].startswith("écart type = 2 |"))
        self.assertTrue(self.first("standard deviation of 2 4 4 4 5 5 7 9", "en")[1].startswith("standard deviation = 2 |"))
        self.assertIn("FF", self.first("conversion de 255 en hexadécimal")[1])
        self.assertIn("11111111", self.first("conversion de base 255 en binaire")[1])


class HealthKitchenTests(unittest.TestCase):
    """Round 21 (part B): health, cooking and sizes."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_due_date(self):
        self.assertIn("6 décembre 2027", self.first("date d'accouchement règles le 1er mars 2027")[1])
        self.assertIn("December 6, 2027", self.first("due date last period March 1 2027", "en")[1])
        self.assertIn("10 décembre 2027", self.first("date d'accouchement dernières règles le 1er mars 2027, cycle de 32 jours")[1])

    def test_blood_alcohol_and_units(self):
        self.assertIn("0.54 g/L", self.first("taux d'alcoolémie homme 80 kg 3 verres")[1])
        self.assertIn("0.41 g/L", self.first("alcoolémie femme 60 kg 2 verres après 1 h")[1])
        self.assertIn("0.68 g/L", self.first("blood alcohol male 180 lbs 4 drinks after 2 hours", "en")[1])
        out = answer("alcoolémie homme 80 kg 3 verres", "fr")
        self.assertTrue(any(p["title"] == "Avertissement" for p in out["pods"]))
        self.assertIn("71 g", self.first("degré d'alcool 12 % 75 cl unités d'alcool")[1])
        out = answer("alcohol units in 500 ml of 5% beer", "en")
        units = texts(next(p for p in out["pods"] if p["title"] == "In units"))
        self.assertIn("2.5", units)                                  # UK units: 25 mL of ethanol

    def test_water_and_body_fat(self):
        self.assertIn("2.1–2.5 L", self.first("besoin en eau par jour 70 kg")[1])
        self.assertIn("18.4 %", self.first("masse grasse homme tour de taille 90 cm tour de cou 40 cm taille 180 cm")[1])
        self.assertIn("29.4%", self.first("body fat woman height 165 cm waist 75 cm hip 100 cm neck 33 cm", "en")[1])
        self.assertIn("19.5 %", self.first("masse grasse IMC 24 homme 30 ans")[1])           # Deurenberg still answers

    def test_sleep_cycles(self):
        self.assertIn("21 h 45", self.first("heure du coucher pour se lever à 7 h cycles de sommeil")[1])
        self.assertIn("21:15", self.first("sleep calculator wake up at 6:30", "en")[1])
        self.assertIn("8:15", self.first("if I go to bed at 11 pm when should I wake up", "en")[1])

    def test_cooking(self):
        self.assertIn("43 g", self.first("2 cuillères à soupe de miel en grammes")[1])
        self.assertIn("0.8", self.first("100 g of flour in cups", "en")[1])
        self.assertIn("180 °C", self.first("thermostat 6 en degrés")[1])
        self.assertIn("180 °C", self.first("gas mark 4 in celsius", "en")[1])
        self.assertIn("thermostat 6", self.first("180 °C en thermostat")[1])
        t = self.first("adapter une recette pour 4 personnes à 6 personnes 250 g de farine, 3 œufs, 20 cl de lait")[1]
        self.assertIn("375 g", t)
        self.assertIn("30 cl", t)
        self.assertIn("10 min", self.first("temps de cuisson d'un œuf dur")[1])
        self.assertIn("6 min", self.first("soft boiled egg time", "en")[1])

    def test_sizes(self):
        self.assertTrue(self.first("conversion pointure 42 européenne en US")[1].startswith("US 9"))
        self.assertIn("EU 43", self.first("shoe size 10 US to EU", "en")[1])
        self.assertIn("US 7.5", self.first("pointure femme 38 en US")[1])
        t = self.first("taille de vêtement 40 en taille US")[1]
        self.assertTrue(t.startswith("US 8"), t)
        self.assertIn("US/UK 40", self.first("taille 50 homme en US")[1])
        self.assertIn("US 6.75", self.first("taille de bague 54 en diamètre")[1])
        self.assertIn("FR 54", self.first("ring size 7 US", "en")[1])

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.health_kitchen import handle_health_kitchen
        for q in ("x^2 + 1", "taille de la France", "tasse de café", "sleep(5) in python", "eau lourde", "water molar mass"):
            self.assertFalse(handle_health_kitchen(q, Result()), q)


class PrintPhotoGeoTests(unittest.TestCase):
    """Round 21 (part C): paper, dpi, points, photography, coordinates, precious metals, calling codes, curiosities."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_paper_dpi_points(self):
        self.assertIn("210 × 297 mm", self.first("format A4 en mm")[1])
        self.assertIn("11.69 × 16.54 in", self.first("A3 paper size in inches", "en")[1])
        self.assertIn("21,59 × 27,94 cm", self.first("format lettre US en cm")[1])
        self.assertIn("162 × 229 mm", self.first("enveloppe C5")[1])
        self.assertIn("2480 × 3508 px", self.first("format A4 en pixels à 300 dpi")[1])
        self.assertIn("1181 px", self.first("300 dpi 10 cm en pixels")[1])
        self.assertIn("2400 × 3000 px", self.first("8 x 10 inches at 300 dpi in pixels", "en")[1])
        self.assertIn("25.4 × 16.93 cm", self.first("3000 x 2000 pixels at 300 dpi print size", "en")[1])
        self.assertIn("4,2333 mm", self.first("12 points en mm")[1])
        self.assertIn("0,3761 mm", self.first("1 point didot en mm")[1])
        self.assertIn("16 CSS pixels", self.first("12 pt in pixels", "en")[1])

    def test_photography(self):
        self.assertIn("≈ 9,94", self.first("ouverture f/2,8 vitesse 1/125 ISO 100 valeur d'exposition")[1])
        self.assertIn("≈ 13.97", self.first("exposure value f/8 1/250 s", "en")[1])
        self.assertIn("≈ 0.384 m", self.first("depth of field 50 mm f/1.8 distance 3 m", "en")[1])
        self.assertIn("≈ 5,14 m", self.first("distance hyperfocale 35 mm f/8")[1])
        self.assertIn("≈ 46,8°", self.first("angle de champ 50 mm plein format")[1])
        self.assertIn("= 75 mm", self.first("crop factor 1.5 50 mm equivalent", "en")[1])
        self.assertIn("= 52,5 mm", self.first("focale équivalente 35 mm APS-C")[1])

    def test_coordinates(self):
        self.assertIn("48,856667°", self.first("48°51'24\" N en degrés décimaux")[1])
        self.assertIn("-79,982222°", self.first("40°26'46\" N 79°58'56\" O en décimal")[1])
        self.assertIn("48° 51′ 23.76″", self.first("48.8566 in degrees minutes seconds", "en")[1])
        self.assertIn("5 838 km", self.first("distance orthodromique entre 48.85 N 2.35 E et 40.71 N 74.01 W")[1].replace("\u202f", " "))
        title, text = self.first("bearing from Paris to New York", "en")
        self.assertEqual(title, "Initial bearing")
        self.assertIn("291.8° (WNW)", text)
        self.assertEqual(self.first("point milieu entre Paris et Tokyo")[0], "Point milieu")
        # place-name distances stay with the geography handler
        self.assertIn("distance", answer("distance entre Paris et New York")["pods"][0]["items"][0]["text"])

    def test_metals(self):
        self.assertIn("18/24 = 75 %", self.first("or 18 carats pureté")[1])
        self.assertIn("18 carats", self.first("or 750 millièmes en carats")[1])
        self.assertIn("32,1507 oz t", self.first("masse d'un lingot d'or 1 kg en onces troy")[1])
        self.assertIn("31.1035 g", self.first("1 troy ounce in grams", "en")[1])
        self.assertIn("0,2 g", self.first("diamant 1 carat en grammes")[1])
        self.assertIn("19,32 g/cm³", self.first("densité de l'or")[1])
        self.assertIn("No live data", self.first("price of gold per ounce", "en")[1])

    def test_calling_codes(self):
        self.assertEqual(self.first("indicatif téléphonique +33")[1], "France")
        self.assertEqual(self.first("country calling code 44", "en")[1], "United Kingdom")
        self.assertEqual(self.first("indicatif du Japon")[1], "+81")
        self.assertEqual(self.first("indicatif de la Réunion")[1], "+262")
        self.assertIn("Canada", self.first("indicatif +1")[1])

    def test_curiosities(self):
        self.assertIn("Cancer", self.first("signe astrologique 14 juillet")[1])
        self.assertIn("Aries", self.first("zodiac sign for March 21", "en")[1])
        self.assertIn("Capricorne", self.first("signe du zodiaque 1er janvier")[1])
        self.assertEqual(self.first("pierre de naissance de mai")[1], "émeraude")
        self.assertIn("opal", self.first("birthstone for October", "en")[1])
        self.assertEqual(self.first("noces de 10 ans")[1], "noces d'étain")
        self.assertEqual(self.first("anniversaire de mariage 25 ans")[1], "noces d'argent")
        self.assertEqual(self.first("25th wedding anniversary", "en")[1], "silver anniversary")
        self.assertEqual(self.first("noces d'or")[1], "50 ans")
        self.assertEqual(self.first("ruby wedding anniversary", "en")[1], "40 years")

    def test_unrelated_queries(self):
        from symbolic.handlers.print_photo_geo import handle_print_photo_geo
        from symbolic.handlers.common import Result
        for q in ("2+2", "dérivée de x^2", "30° en radians", "sin(30°)", "distance entre Paris et Lyon", "capitale de la France",
                  "100 points de vie", "le format de date", "or et argent", "distance between (1,2) and (3,4)",
                  "midpoint between (1,2) and (3,4)", "2.5 minutes en secondes", "value of 1 or 2", "45°30' en radians"):
            self.assertFalse(handle_print_photo_geo(q, Result()), q)


class EverydayPhysicsTests(unittest.TestCase):
    """Round 22 (part A): everyday physics and travel; unit amount written last; tyre pressure; jet lag."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_air_and_water(self):
        self.assertIn("= 343.2 m/s", self.first("vitesse du son à 20 °C")[1])
        self.assertIn("343.2 m/s", self.first("speed of sound at 68 F", "en")[1])
        self.assertIn("93.4 °C", self.first("point d'ébullition de l'eau à 2000 m")[1])
        self.assertIn("= 1457 m", self.first("altitude pression 850 hPa")[1])
        self.assertIn("= 35.7 km", self.first("how far is the horizon from 100 m", "en")[1])

    def test_roads_and_travel(self):
        self.assertIn("= 64.8 m", self.first("distance d'arrêt à 90 km/h")[1])
        self.assertIn("μ = 0.5", answer("distance de freinage à 130 km/h sur route mouillée", "fr")["pods"][0]["items"][0]["text"])
        self.assertIn("5836 km", self.first("temps de vol Paris New York")[1])
        self.assertIn("8 h", self.first("jet lag Paris to Tokyo", "en")[1])
        self.assertIn("= 4.55 h", self.first("EV charging time 75 kWh 11 kW from 20% to 80%", "en")[1])

    def test_home(self):
        self.assertIn("= 120 L", self.first("consommation d'eau douche 10 minutes")[1])
        self.assertIn("= 5 min", self.first("how long to fill a 50 l tank at 10 l/min", "en")[1])
        self.assertIn("= 20 h", self.first("temps pour remplir une piscine de 40 m³ à 2 m³/h")[1])
        self.assertIn("3600 kWh/an", self.first("rendement panneau solaire 3 kWc")[1])
        self.assertIn("= 1.6 kWh", self.first("solar panel output 400 W 5 sun hours", "en")[1])

    def test_units_and_rewrites(self):
        self.assertIn("34.52338344", self.first("knots to mph 30", "en")[1])
        self.assertIn("37.04 km/h", self.first("nœuds en km/h 20 nœuds")[1])
        self.assertIn("62.13711922", self.first("km/h to mph 100", "en")[1])
        self.assertIn("31.9083023", self.first("pression des pneus 2,2 bar en psi")[1])

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.everyday_physics import handle_everyday_physics
        for q in ("vitesse du son", "x^2 + 1", "charge d'un électron", "son de cloche", "vol de 3 kg", "remplir le tableau", "flight of the bumblebee"):
            self.assertFalse(handle_everyday_physics(q, Result()), q)


class SportTests(unittest.TestCase):
    """Round 22 (part B): race prediction, pace for a distance and a time, race times, calories per km, swimming, VO2max."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_riegel(self):
        self.assertIn("≈ 3:27:01", self.first("predict marathon time from 10k in 45 minutes", "en")[1])
        self.assertIn("≈ 1:50:19", self.first("temps prévu au semi-marathon pour 10 km en 50 min")[1])
        self.assertIn("≈ 47:35", self.first("temps équivalent 10 km pour un semi en 1 h 45")[1])
        title, text = self.first("race time predictor 5k in 22:30", "en")
        self.assertEqual(title, "Equivalent times")
        self.assertIn("10 km: 46:55", text)

    def test_pace_and_time(self):
        self.assertIn("5:00 min/km", self.first("running pace for 10 km in 50 minutes", "en")[1])
        self.assertIn("4:59 min/km", self.first("allure pour un marathon en 3 h 30")[1])
        self.assertIn("4:59 min/km", self.first("pace for a marathon in 3:30", "en")[1])        # h:min for a long race
        self.assertIn("3:30:59", self.first("temps au marathon à 12 km/h")[1])
        self.assertIn("1:56:03", self.first("how long to run 21.1 km at 5:30 per km", "en")[1])
        self.assertIn("50:00", self.first("combien de temps pour courir 10 km à 12 km/h")[1])
        # older answers are kept
        self.assertIn("12 km/h", self.first("allure 5 min/km en km/h")[1])
        self.assertIn("5:00 min/km", self.first("VMA 15 km/h allure 80 %")[1])

    def test_calories_speed_swim_vo2(self):
        self.assertIn("≈ 700 kcal", self.first("calories brûlées course 10 km 70 kg")[1])
        self.assertIn("≈ 200 kcal", self.first("calories marche 5 km 80 kg")[1])
        self.assertIn("≈ 343 kcal", self.first("calories burned running 30 minutes 70 kg", "en")[1])
        self.assertIn("27.69 km/h", self.first("vitesse moyenne vélo 90 km en 3 h 15")[1])
        self.assertIn("27.6923 km/h", self.first("vitesse moyenne 90 km en 3 h 15")[1])          # 3 h 15 = 195 min; km and hours: km/h first
        self.assertIn("≈ 7.69231 m/s", texts(pods("vitesse moyenne 90 km en 3 h 15")[1]["Autres valeurs"]))
        self.assertIn("26:15", self.first("100 m swim pace 1:45 for 1500 m", "en")[1])
        self.assertIn("2:00 /100 m", self.first("allure natation 1500 m en 30 min")[1])
        self.assertIn("= 56 mL/(kg·min)", self.first("VO2max VMA 16 km/h")[1])
        self.assertIn("14.86 km/h", self.first("VMA pour une VO2max de 52")[1])

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.sport import handle_sport
        for q in ("x^2 + 1", "temps de cuisson d'un œuf dur", "time in Tokyo", "vitesse de la lumière", "swim", "predict 2 + 2",
                  "marathon", "10 km en miles", "vitesse moyenne 90 km en 3 h 15"):
            self.assertFalse(handle_sport(q, Result()), q)


class MusicNetTests(unittest.TestCase):
    """Round 22 (part C): delay times, transposition, circle of fifths, IP membership, bandwidth and data size, golden rectangle,
    paint mixing."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_delays(self):
        self.assertIn("666.7 ms", self.first("tempo 90 bpm quarter note delay ms", "en")[1])
        self.assertIn("= 375 ms", self.first("delay time at 120 bpm dotted eighth", "en")[1])
        out = answer("délai d'écho à 120 bpm", "fr")
        table = next(p for p in out["pods"] if p["title"] == "Délais à ce tempo")
        self.assertIn("noire : 500 / 750 / 333.3 ms", texts(table))

    def test_transpose(self):
        self.assertEqual(self.first("transposer do mi sol d'une tierce")[1], "mi, sol♯, si")
        self.assertEqual(self.first("transpose C E G up a major third", "en")[1], "E, G♯, B")
        self.assertIn("A minor → B minor", self.first("transpose Am chord up 2 semitones", "en")[1])
        self.assertEqual(self.first("transposer do4 ré4 mi4 d'une quinte vers le bas")[1], "fa3, sol3, la3")
        self.assertEqual(self.first("transpose F# A C# down a minor third", "en")[1], "D♯, F♯, A♯")

    def test_circle_of_fifths(self):
        t = self.first("circle of fifths", "en")[1]
        self.assertIn("A – F♯ (3♯)", t)
        self.assertIn("F♯/G♭ – D♯/E♭ (6♯/6♭)", t)
        self.assertIn("sol – mi (1♯)", self.first("cycle des quintes")[1])

    def test_ip_membership(self):
        self.assertEqual(self.first("is 10.0.5.3 in 10.0.0.0/16", "en")[1], "yes")
        self.assertEqual(self.first("192.168.1.130 appartient-il à 192.168.1.128/25")[1], "oui")
        self.assertEqual(self.first("192.168.1.30 appartient-il à 192.168.1.128/25")[1], "non")
        self.assertEqual(self.first("does 10.0.0.0/8 contain 11.1.2.3", "en")[1], "no")

    def test_bandwidth_and_size(self):
        self.assertTrue(self.first("débit nécessaire pour 1 To en 1 heure")[1].startswith("2.222 Gbit/s"))
        self.assertTrue(self.first("bandwidth 1080p video 2 hours size at 5 Mbps", "en")[1].startswith("4.5 GB"))
        self.assertTrue(self.first("taille d'une vidéo de 2 h à 8 Mbit/s")[1].startswith("7.2 Go"))
        self.assertIn("5 min 20 s", self.first("temps de téléchargement 4 Go à 100 Mbit/s")[1])

    def test_golden_rectangle(self):
        self.assertIn("16.1803 cm", self.first("golden ratio rectangle 10 cm", "en")[1])
        self.assertIn("9.88854 cm", self.first("rectangle d'or de longueur 16 cm")[1])

    def test_colour_mixing(self):
        title, t = self.first("mélange de bleu et jaune")
        self.assertEqual(title, "Mélange de peintures (cercle chromatique du peintre)")
        self.assertEqual(t, "#22C422")
        self.assertEqual(self.first("mélange de rouge et jaune")[1], "#C47322")
        self.assertEqual(self.first("mélange de rouge et bleu")[1], "#8E22C4")
        title, t = self.first("mélange de #ff0000 et #0000ff")
        self.assertEqual((title, t), ("Mélange de lumières (moyenne RGB)", "#800080"))

    def test_unrelated(self):
        for q, lang in (("transpose of [[1,2],[3,4]]", "en"), ("transposée de [[1,2],[3,4]]", "fr"), ("subnet 192.168.1.0/24", "en"),
                        ("120 bpm in ms", "en"), ("nombre d'or", "fr"), ("download time 2 GB at 50 Mbps", "en")):
            out = answer(q, lang)
            self.assertNotIn("error", out, q)
            titles = [p["title"] for p in out["pods"]]
            for bad in ("Notes transposées", "Accord transposé", "Appartenance", "Taille", "Débit nécessaire",
                        "Transposed notes", "Transposed chord", "Membership", "Size", "Required bandwidth"):
                self.assertNotIn(bad, titles, q)


class MolecularLabTests(unittest.TestCase):
    """Round 23 (part A): DNA, RNA and proteins, blood groups, solution preparation, ppm, radiocarbon dating."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_sequences(self):
        self.assertEqual(self.first("brin complémentaire de ATGCGT")[1], "TACGCA")
        self.assertEqual(self.first("reverse complement of ATGCGTAA", "en")[1], "TTACGCAT")
        self.assertEqual(self.first("transcribe DNA ATGCGTAA to RNA", "en")[1], "AUGCGUAA")
        self.assertEqual(self.first("transcription du brin matrice TACGGT")[1], "AUGCCA")
        self.assertTrue(self.first("traduire ARN AUGGCCUAA en protéine")[1].startswith("Met-Ala | MA"))
        self.assertTrue(self.first("protein encoded by AUGAAACCCGGGUGA", "en")[1].startswith("Met-Lys-Pro-Gly"))
        self.assertIn("5/9 = 55.56%", self.first("GC content of ATGCGCGTA", "en")[1])

    def test_blood_groups(self):
        self.assertEqual(self.first("groupe sanguin parents A et B")[1], "A, B, AB, O")
        self.assertEqual(self.first("blood type of children of O and AB", "en")[1], "A, B")
        self.assertIn("Rh− only", str(answer("blood type parents A- and B-", "en")))

    def test_lab(self):
        self.assertIn("= 1.461 g", self.first("masse de NaCl pour 250 ml à 0,1 mol/L")[1])
        self.assertIn("= 1.461 g", self.first("how to make 250 ml of 0.1 M NaCl", "en")[1])
        self.assertIn("= 0.79801 g", self.first("préparer 100 ml de sulfate de cuivre à 0,05 mol/L")[1])
        self.assertIn("= 20 g/L", self.first("concentration massique de 5 g dans 250 ml")[1])
        self.assertIn("50 mg/L", self.first("ppm to mg/L 50", "en")[1])
        self.assertIn("0.2 mg/L", self.first("200 ppb to mg/L", "en")[1])

    def test_dating_and_rewrites(self):
        self.assertIn("11460", self.first("carbone 14 il reste 25 %")[1].replace(" ", ""))
        self.assertIn("carbon 14", str(answer("radiocarbon age 60% remaining", "en")))
        self.assertIn("p² = 0.36", self.first("Hardy-Weinberg q2 = 0.16", "en")[1])

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.molecular import handle_molecular
        for q in ("x^2 + 1", "traduire hello en français", "complément d'objet direct", "translate 3 units right",
                  "groupe sanguin le plus rare", "GCD of 12 and 18", "dna"):
            self.assertFalse(handle_molecular(q, Result()), q)


class LanguageTests(unittest.TestCase):
    """Round 23 (part C): reading and typing speed, syllables, plurals, French conjugation."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_reading_and_typing(self):
        self.assertIn("8 min 20 s", self.first("reading time of 2000 words", "en")[1])
        self.assertIn("20 min 50 s", self.first("temps de lecture 5000 mots")[1])
        self.assertTrue(self.first("durée d'un discours de 1500 mots")[1].startswith("11 min 32 s"))
        self.assertIn("60 words per minute", self.first("words per minute typing 300 words in 5 minutes", "en")[1])
        self.assertIn("60 mots par minute", self.first("vitesse de frappe 1500 caractères en 5 minutes")[1])

    def test_syllables(self):
        self.assertEqual(self.first("nombre de syllabes dans bonjour")[1], "2")
        self.assertTrue(self.first("combien de syllabes dans « le petit chat dort »")[1].startswith("5 |"))
        self.assertEqual(self.first("how many syllables in beautiful", "en")[1], "3")
        self.assertEqual(self.first("syllable count of elephant", "en")[1], "3")

    def test_plurals(self):
        self.assertEqual(self.first("plural of mouse", "en")[1], "mice")
        self.assertIn("cacti", self.first("plural of cactus", "en")[1])
        self.assertIn("children", self.first("what is the plural of child", "en")[1])
        self.assertIn("chevaux", self.first("pluriel de cheval")[1])
        self.assertIn("bijoux", self.first("pluriel de bijou")[1])
        self.assertIn("travaux", self.first("pluriel de travail")[1])
        self.assertIn("festivals", self.first("pluriel de festival")[1])
        self.assertIn("yeux", self.first("pluriel d'œil")[1])

    def test_conjugation_forms(self):
        from symbolic.handlers.language import _conjugate
        cases = {"aller": ("vais vas va allons allez vont", "irai", "allais", "allé", True),
                 "finir": ("finis finis finit finissons finissez finissent", "finirai", "finissais", "fini", False),
                 "appeler": ("appelle appelles appelle appelons appelez appellent", "appellerai", "appelais", "appelé", False),
                 "acheter": ("achète achètes achète achetons achetez achètent", "achèterai", "achetais", "acheté", False),
                 "commencer": ("commence commences commence commençons commencez commencent", "commencerai", "commençais", "commencé", False),
                 "préférer": ("préfère préfères préfère préférons préférez préfèrent", "préférerai", "préférais", "préféré", False),
                 "envoyer": ("envoie envoies envoie envoyons envoyez envoient", "enverrai", "envoyais", "envoyé", False),
                 "recevoir": ("reçois reçois reçoit recevons recevez reçoivent", "recevrai", "recevais", "reçu", False),
                 "vendre": ("vends vends vend vendons vendez vendent", "vendrai", "vendais", "vendu", False),
                 "devenir": ("deviens deviens devient devenons devenez deviennent", "deviendrai", "devenais", "devenu", True),
                 "être": ("suis es est sommes êtes sont", "serai", "étais", "été", False)}
        for verb, (pres, fut, imp, pp, etre) in cases.items():
            group, aux_etre, participle, forms = _conjugate(verb)
            self.assertEqual(" ".join(forms["present"]), pres, verb)
            self.assertEqual(forms["futur"][0], fut, verb)
            self.assertEqual(forms["imparfait"][0], imp, verb)
            self.assertEqual((participle, aux_etre), (pp, etre), verb)

    def test_conjugation_answers(self):
        self.assertIn("je vais | tu vas", self.first("conjugaison du verbe aller au présent")[1])
        self.assertIn("je finirai", self.first("conjuguer finir au futur")[1])
        self.assertIn("j'étais", self.first("imparfait de être")[1])
        self.assertIn("je suis venu(e)", self.first("passé composé de venir")[1])
        title, text = self.first("conjugate être in the present", "en")
        self.assertEqual(title, "Present (indicative)")
        self.assertIn("vous êtes", text)
        out = answer("conjuguer sortir au passé composé", "en")
        self.assertIn("Perfect (compound past)", [p["title"] for p in out["pods"]])
        self.assertIn("error", answer("conjugaison de se laver", "fr"))
        self.assertIn("error", answer("conjuguer cueillir", "fr"))

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.language import handle_language
        for q in ("present value of 1000 at 5% for 10 years", "future value of 100 per month at 4% for 10 years", "is 28 a perfect number",
                  "number of words in \"the cat sat\"", "type of triangle with sides 3 4 5", "future of nature", "le futur de la France",
                  "complex conjugate of 2 - i", "conjugué de 3 + 4i", "2000 words in pages"):
            self.assertFalse(handle_language(q, Result()), q)


class FinanceAstroTests(unittest.TestCase):
    """Round 23 (part B): present value of payments, declining-balance depreciation, Fisher phrasings, age on other planets, eclipses."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def all_text(self, query, lang="fr"):
        return " | ".join(texts(p) for p in answer(query, lang)["pods"])

    def test_present_value_of_payments(self):
        self.assertIn("3,992.71", self.first("net present value 1000 per year 5 years 8%", "en")[1])
        self.assertIn("3\u202f992,71", self.first("valeur actuelle de 1000 € par an pendant 5 ans à 8 %")[1])
        self.assertIn("492,71", self.first("VAN de 1000 € par an pendant 5 ans à 8 % investissement initial 3500 €")[1])
        self.assertIn("1,435.51", self.first("NPV 500 per month 3 years 6% initial investment 15000", "en")[1])
        self.assertIn("58,83", self.first("VAN de -1000, 300, 400, 500 à 6 %")[1])          # explicit flows: unchanged

    def test_depreciation(self):
        self.assertIn("2,000.00", self.first("depreciation straight line 10000 over 5 years", "en")[1])
        self.assertIn("3\u202f500,00", self.first("amortissement dégressif 10000 sur 5 ans")[1])
        plan = self.all_text("amortissement dégressif 10000 sur 5 ans")
        self.assertIn("4 : 1\u202f373,12", plan)                  # switch to straight-line in year 4
        self.assertIn("5 : 1\u202f373,12", plan)
        self.assertIn("4,000.00", self.first("double declining balance 10000 5 years", "en")[1])
        self.assertIn("2,250.00", self.first("150% declining balance depreciation 9000 over 6 years", "en")[1])

    def test_fisher_phrasings(self):
        for q, lang in (("taux d'intérêt réel 5 % inflation 3 %", "fr"), ("real rate 5% nominal 3% inflation", "en"),
                        ("real interest rate nominal 5% inflation 3%", "en")):
            self.assertIn("1.9417 %" if lang == "fr" else "1.9417%", self.first(q, lang)[1], q)

    def test_planet_age(self):
        self.assertIn("15.95", self.first("âge sur Mars 30 ans")[1])
        self.assertIn("3.372 Jupiter years", self.first("how old am I on Jupiter if I am 40", "en")[1])

    def test_eclipses(self):
        import datetime as dt
        from unittest import mock
        with mock.patch("datetime.date", wraps=dt.date) as d:
            d.today.return_value = dt.date(2026, 12, 27)
            self.assertIn("February 6, 2027", self.first("next solar eclipse", "en")[1])
            self.assertIn("20 février 2027", self.first("prochaine éclipse de Lune")[1])
        text = self.first("éclipses en 2027")[1]
        self.assertIn("2 août 2027", text)
        self.assertIn("éclipse totale de Soleil", text)

    def test_unrelated(self):
        for q, lang in (("il y a 30 ans sur Mars", "fr"), ("qu'est-ce qu'une éclipse", "fr"), ("1 an sur Mars en jours", "fr")):
            out = answer(q, lang)
            self.assertNotIn("éclipses", str(out.get("pods", "")) if "error" in out else texts(out["pods"][0]), q)
        out = answer("il y a 30 ans sur Mars", "fr")
        self.assertFalse("ans de Mars" in str(out), "planet age without an age word")


class HandlerOverlapTests(unittest.TestCase):
    """tools/handler_overlap.py, and a query that an early error used to hide."""

    def test_probe(self):
        import pathlib
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
        import handler_overlap
        lang, q, out = handler_overlap._probe(("en", "knots to mph 30", 10))
        self.assertEqual(out[0][:2], ("handle_units", "answer"))
        self.assertIn("34.5", out[0][2])
        self.assertEqual(handler_overlap._first_number("≈ 3 992,71 €"), 3992.71)
        self.assertEqual(handler_overlap._first_number("1,234.5 km"), 1234.5)

    def test_error_no_longer_hides_a_later_answer(self):
        out = answer("the mean of a normal distribution N(50, 16), find P(X < 46)", "en")
        self.assertNotIn("error", out)
        self.assertIn("0.4012936", str(out["pods"]))


class SilentErrorTests(unittest.TestCase):
    """Audit of confident but wrong answers: engine answers and handlers that an earlier handler shadows today."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def direct(self, handler, query, lang="fr"):
        from symbolic.handlers.common import Result
        from symbolic.i18n import using
        res = Result()
        with using(lang):
            ok = handler(query, res)
        if not ok:
            return None
        pod = next((p for p in res.pods if isinstance(p, dict) and p.get("primary") and p.get("items")), None)
        return texts(pod) if pod else ""

    def test_regular_deposits(self):
        self.assertIn("38\u202f181,56", self.first("épargne de 1000 € par mois pendant 3 ans à 4 %")[1])
        self.assertIn("31\u202f056,46", self.first("valeur future de 200 € par mois pendant 10 ans à 5 %")[1])
        self.assertIn("52,092.67", self.first("future value of 100 per month for 20 years at 7%", "en")[1])
        self.assertIn("1\u202f628,89", self.first("intérêts composés 1000 € à 5 % par an pendant 10 ans")[1])     # a rate « par an » is not a deposit

    def test_yearly_loan_payments(self):
        self.assertIn("12\u202f329,09", self.first("annuité d'un prêt de 100000 € à 4 % sur 10 ans")[1])
        self.assertIn("12,329.09", self.first("yearly payment on a 100000 loan at 4% over 10 years", "en")[1])
        self.assertIn("1\u202f109,20", self.first("prêt de 200000 € au taux annuel de 3 % sur 20 ans")[1])       # still monthly
        self.assertIn("1\u202f251,56", self.first("prêt immobilier 250 k€ 25 ans 3,5 %")[1])

    def test_successive_discounts_on_a_price(self):
        self.assertIn("= 153", self.first("remise de 15 % puis 10 % sur 200 €")[1])
        self.assertIn("= 72", self.first("20% off then 10% off 100", "en")[1])
        self.assertIn("-1 %", self.first("augmentation de 10 % puis baisse de 10 %")[1])

    def test_shadowed_handlers(self):
        from symbolic.handlers.algebra import handle_algebra_commands
        from symbolic.handlers.arithmetic import handle_number_phrases
        from symbolic.handlers.everyday import handle_compound_interest
        from symbolic.handlers.physics import handle_physics, handle_physics_more
        from symbolic.handlers.probability import handle_probability
        self.assertEqual(self.direct(handle_number_phrases, "255 en hexadécimal"), "FF")
        self.assertEqual(self.direct(handle_number_phrases, "255 in hex", "en"), "FF")
        self.assertIsNone(self.direct(handle_physics, "LED resistor 5 V supply, 2 V forward voltage, 20 mA", "en"))
        self.assertIsNone(self.direct(handle_physics, "pont diviseur de tension 12 V, R1 = 1 kΩ, R2 = 2 kΩ"))
        self.assertIn("5888.97", self.direct(handle_physics_more, "puissance en triphasé U = 400 V, I = 10 A, cos φ = 0.85"))
        self.assertIn("1035", self.direct(handle_physics_more, "power factor 0.9 power 230 V 5 A", "en"))
        self.assertIsNone(self.direct(handle_physics_more, "variation d'entropie pour chauffer 1 kg d'eau de 20 °C à 80 °C"))
        self.assertIsNone(self.direct(handle_physics_more, "concentration plasmatique dose 500 mg, volume 50 L, demi-vie 6 h, après 12 h"))
        self.assertIsNone(self.direct(handle_probability, "normal approximation to binomial n = 100, p = 0.5, P(X <= 55)", "en"))
        self.assertIsNone(self.direct(handle_probability, "quantile à 95 % de la loi normale"))
        self.assertIn("13\u202f974,14", self.direct(handle_compound_interest, "valeur future de versements de 100 € par mois pendant 10 ans à 3 %"))
        self.assertIsNone(self.direct(handle_algebra_commands, "inverse de 3 modulo 11"))
        # what the engine answers for them
        self.assertIn("150 Ω", self.first("résistance de protection d'une LED 5 V, 2 V, 20 mA")[1])
        self.assertIn("8 V", self.first("pont diviseur de tension 12 V, R1 = 1 kΩ, R2 = 2 kΩ")[1])
        self.assertIn("779.469", self.first("variation d'entropie pour chauffer 1 kg d'eau de 20 °C à 80 °C")[1])
        self.assertIn("1.6448536", self.first("quantile à 95 % de la loi normale")[1])
        self.assertEqual(self.first("inverse de 3 modulo 11")[1], "4")


class UnitPhrasingTests(unittest.TestCase):
    """Round 24 (part A): unit names and word orders, the exact nautical mile, temperature differences."""

    def primary(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertIsNone(out.get("error"), query)
        return " | ".join(texts(p) for p in out["pods"] if p.get("primary"))

    def test_unit_names_and_orders(self):
        cases = {
            ("combien de km/h dans 60 mph", "fr"): "96.56064 km/h",
            ("how many km/h in 30 knots", "en"): "55.56 km/h",
            ("16 onces en g", "fr"): "453.59237 g",
            ("ounces to g 16", "en"): "453.59237 g",
            ("1 Gio en Mio", "fr"): "1024 Mio",
            ("how many MiB in 1 GiB", "en"): "1024 MiB",
            ("1 mile marin en km", "fr"): "1.852 km",
            ("1 nœud en km/h", "fr"): "1.852 km/h",
            ("100 kph to mph", "en"): "62.13711922 mi/h",
            ("12 po en cm", "fr"): "30.48 cm",
            ("1 stone to kg", "en"): "6.35029318 kg",
            ("1 pint to ml", "en"): "473.176473 mL",
            ("1 UK pint to ml", "en"): "568.26125 mL",
            ("1 imperial gallon to litres", "en"): "4.54609 L",
            ("1 cheval-vapeur en W", "fr"): "735.49875 W",
            ("100 Mbps to MB/s", "en"): "12.5 MB/s",
            ("1 siècle en années", "fr"): "100 an",
            ("1 fortnight in days", "en"): "14 d",
            ("1 kgf to N", "en"): "9.80665 N",
            ("1 mAh en C", "fr"): "3.6 C",
            ("combien de radians dans 180 degrés", "fr"): "pi rad",
            ("radian en degrés 1", "fr"): "57.29577951",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)

    def test_temperatures(self):
        cases = {
            ("°F en °C 72", "fr"): "22.222222 °C",
            ("how many °F in -40 °C", "en"): "-40 °F",
            ("K to °C 300", "en"): "26.85 °C",
            ("20 degrés en fahrenheit", "fr"): "68 °F",
            ("écart de 10 °C en °F", "fr"): "18 °F",
            ("a 10 °C difference in fahrenheit", "en"): "18 °F",
            ("variation de 5 °C en kelvins", "fr"): "5 K",
            ("hausse de 2 °C en °F", "fr"): "3.6 °F",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)
        self.assertIn("33.8 °F", self.primary("1 °C en °F"))         # a temperature keeps its offset
        pods_ = answer_pods("écart de 10 °C en °F", "fr")
        self.assertIn("Écart de température", pods_)

    def test_notes_and_unrelated(self):
        self.assertIn("Unités", answer_pods("1 pinte en litres", "fr"))
        self.assertNotIn("Unités", answer_pods("2 km en m", "fr"))
        self.assertIn("2000 m", self.primary("2 km en m"))
        self.assertIn("pi/4", self.primary("45 degrés en radians"))


class PhrasingNutritionTests(unittest.TestCase):
    """Round 24 (part B): percentage, money and speed phrasings; calorie needs, ideal weight, protein, steps."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return pod["title"], texts(pod)

    def test_percentages(self):
        self.assertIn("+25 %", self.first("de combien de % passe-t-on de 40 à 50")[1])
        self.assertIn("-25 %", self.first("de combien de % passe-t-on de 80 à 60")[1])
        self.assertIn("+20 %", self.first("de combien de % passe-t-on de 2,5 à 3")[1])
        self.assertIn("= 200", self.first("40 est 20 % de combien")[1])
        self.assertIn("= 200", self.first("40 is 20% of what", "en")[1])
        self.assertIn("= 230", self.first("a 15% increase from 200", "en")[1])
        self.assertIn("= 170", self.first("a 15% decrease from 200", "en")[1])
        self.assertEqual(self.first("1 pour mille de 25000")[1], "25")
        self.assertEqual(self.first("3 ‰ de 2000")[1], "6")
        self.assertIn("= 87.5 %", self.first("7/8 en pourcentage")[1])
        self.assertIn("= 35%", self.first("0.35 as a percentage", "en")[1])
        self.assertIn("≈ 33.33333333 %", self.first("1/3 en pourcentage")[1])
        self.assertIn("= 40.50", self.first("prix après deux remises de 10 % sur 50 €")[1])
        self.assertIn("= 72.90", self.first("three successive 10% discounts on 100", "en")[1])

    def test_money_per_period(self):
        self.assertIn("38\u202f181,56", self.first("1000 € par mois pendant 3 ans à 4 %")[1])
        self.assertIn("38,181.56", self.first("save 1000 per month for 3 years at 4%", "en")[1])
        self.assertIn("= 36\u202f000 €", self.first("salaire 3000 € par mois en annuel")[1])
        self.assertIn("= 36,000", self.first("3000 per month in yearly", "en")[1])
        self.assertIn("= 2\u202f600 €", self.first("50 € par semaine par an")[1])
        self.assertIn("= 2,600", self.first("50 per week per year", "en")[1])
        self.assertIn("2\u202f607,14", " | ".join(texts(p) for p in answer("50 € par semaine par an")["pods"]))
        self.assertIn("÷ 12 = 2\u202f500", self.first("salaire 30000 € par an en mensuel")[1])

    def test_speed_and_distance(self):
        self.assertIn("72 km/h", self.first("90 km en 1 h 15")[1])
        self.assertIn("75 km/h", self.first("vitesse moyenne 100 km en 1:20")[1])
        self.assertIn("75 km/h", self.first("average speed 100 km in 1:20", "en")[1])
        self.assertIn("60 km/h", self.first("150 km in 2.5 hours speed", "en")[1])
        self.assertIn("200 km", self.first("distance in 2 h 30 min at 80 km/h", "en")[1])
        self.assertIn("200 km", self.first("distance en 2 h 30 à 80 km/h")[1])

    def test_calorie_needs(self):
        title, t = self.first("apport calorique pour perdre du poids 80 kg 180 cm 40 ans homme")
        self.assertEqual(title, "Objectif : perte de poids")
        self.assertIn("2076 − 500 ≈ 1576", t)
        out = str(answer("apport calorique pour perdre du poids 80 kg 180 cm 40 ans homme"))
        self.assertIn("1730 × 1.2 ≈ 2076", out)
        self.assertNotIn("784", out)
        self.assertIn("1730 × 1.55 ≈ 2682", self.first("daily calories man 80 kg 180 cm 40 years active", "en")[1])
        self.assertIn("1295 × 1.2 ≈ 1554", self.first("besoins caloriques femme 60 kg 165 cm 35 ans")[1])
        self.assertIn("1200 kcal", str(answer("calories pour maigrir femme 45 kg 150 cm 70 ans")))
        # unchanged: the BMR alone and the weight force
        self.assertIn("= 1730", self.first("métabolisme de base homme 80 kg 180 cm 40 ans")[1])
        self.assertIn("784.532 N", self.first("poids 80 kg")[1])

    def test_ideal_weight_and_protein(self):
        t = self.first("ideal weight for 180 cm man", "en")[1]
        for v in ("≈ 75 kg", "≈ 72.6 kg", "≈ 71.5 kg", "≈ 72.5 kg"):
            self.assertIn(v, t)
        self.assertIn("81 kg", str(answer("ideal weight for 180 cm man", "en")))
        self.assertIn("45.5 + 2.3", self.first("poids idéal femme 1,65 m")[1])
        self.assertIn("84–140 g/day", self.first("protein intake 70 kg athlete", "en")[1])
        self.assertIn("≈ 56 g/j", self.first("besoins en protéines 70 kg")[1])
        self.assertIn("112–140", self.first("protéines par jour musculation 70 kg")[1])

    def test_steps(self):
        self.assertIn("6\u202f667 pas", self.first("combien de pas pour 5 km")[1])
        self.assertIn("≈ 7.5 km", self.first("steps to km 10000 steps", "en")[1])
        self.assertIn("≈ 7.47 km", self.first("10000 steps in km height 180 cm", "en")[1])
        self.assertIn("≈ 7 km", self.first("10000 pas en km foulée 70 cm")[1])

    def test_child_bmi_note(self):
        self.assertIn("17.9", self.first("IMC enfant 10 ans 35 kg 140 cm")[1])
        self.assertIn("courbes de corpulence", str(answer("IMC enfant 10 ans 35 kg 140 cm")))
        self.assertNotIn("courbes de corpulence", str(answer("IMC 70 kg 1,75 m")))

    def test_unrelated_queries(self):
        self.assertIn("2*x", self.first("dérivée de x^2 étapes")[1])
        self.assertIn("Euler", str(answer("Euler y' = y, y(0) = 1, h = 0.1, 3 steps", "en")))
        self.assertIn("100", self.first("10 % de 1000")[1])
        self.assertIn("50 %", self.first("1 sur 2 en pourcentage")[1])
        self.assertIn("= 153", self.first("remise de 15 % puis 10 % sur 200 €")[1])
        self.assertIn("+25 %", self.first("évolution de 40 à 50 en pourcentage")[1])
        self.assertIn("1000 m", str(answer("1 km en m")))


class PracticalTests(unittest.TestCase):
    """Round 24 (part C): fuel range, size comparisons, UV index, indoor humidity, knitting gauge, URL encoding, letter case."""

    def first(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertNotIn("error", out, query)
        pod = next(p for p in out["pods"] if p.get("primary"))
        return texts(pod)

    def test_fuel_range(self):
        self.assertIn("833.3 km", self.first("autonomie réservoir 50 L à 6 L/100 km"))
        self.assertIn("892.8 km", self.first("range of a 60 L tank at 35 mpg", "en"))          # US gallon
        self.assertIn("743.4 km", self.first("range of a 60 L tank at 35 mpg uk", "en"))       # imperial gallon
        self.assertIn("724.2 km", self.first("range of a 15 gallon tank at 30 mpg", "en"))

    def test_sizes(self):
        self.assertIn("7140 m²", self.first("surface d'un terrain de football"))
        self.assertIn("1.76 acres", self.first("how big is a football field in acres", "en"))
        self.assertIn("5348 m²", self.first("area of an american football field", "en"))
        self.assertIn("140.1", self.first("combien de terrains de foot dans 1 km²"))
        self.assertIn("0.4", self.first("combien de piscines olympiques dans 1 million de litres"))
        self.assertIn("16667", self.first("how many bathtubs in an olympic pool", "en"))
        self.assertIn("660430 US gallons", self.first("how many gallons in an olympic pool", "en"))

    def test_uv_and_humidity(self):
        self.assertIn("very high", self.first("UV index meaning 8", "en"))
        self.assertIn("élevé", self.first("indice UV 6"))
        self.assertIn("extrême", self.first("indice UV 11"))
        self.assertIn("40 à 60", self.first("taux d'humidité confortable"))
        self.assertIn("40 to 60", self.first("ideal indoor humidity", "en"))

    def test_knitting(self):
        self.assertIn("→ 44", self.first("nombre de mailles pour 20 cm échantillon 22 mailles pour 10 cm"))
        self.assertIn("→ 90", self.first("knitting gauge 18 stitches per 4 inches for 20 inches", "en"))
        self.assertIn("→ 75", self.first("30 rangs pour 10 cm, combien de rangs pour 25 cm"))

    def test_text(self):
        self.assertIn("8364", self.first("unicode of the euro sign", "en"))
        self.assertIn("176", self.first("code unicode du symbole degré"))
        self.assertIn("8212", self.first("unicode of em dash", "en"))
        self.assertIn("caf%C3%A9%20au%20lait", self.first("URL encoder café au lait"))
        self.assertIn("café", self.first("url decode caf%C3%A9", "en"))
        self.assertIn("BONJOUR", self.first("majuscules de bonjour"))
        self.assertIn("HELLO WORLD", self.first("uppercase hello world", "en"))
        self.assertIn("bonjour le monde", self.first("minuscules de BONJOUR LE MONDE"))
        self.assertIn("Bonjour Le Monde", self.first("capitaliser bonjour le monde"))

    def test_unrelated(self):
        from symbolic.handlers.common import Result
        from symbolic.handlers.practical import handle_practical
        from symbolic.i18n import using
        for lang, q in [("fr", "point de code Unicode de é"), ("en", "ascii code of A"), ("fr", "range de la matrice [[1,2],[3,4]]"),
                        ("en", "range of f(x) = x^2"), ("fr", "aire d'un cercle de rayon 3"), ("fr", "humidité relative à 25 °C avec un point de rosée de 15 °C"),
                        ("en", "feels like temperature 30 C 70% humidity"), ("en", "base64 encode hello"), ("fr", "autonomie d'une batterie 5000 mAh à 200 mA"),
                        ("en", "how many liters in a gallon"), ("fr", "20 cm en pouces"), ("fr", "majuscules"), ("en", "uv index")]:
            with using(lang):
                self.assertFalse(handle_practical(q, Result()), q)


class UnitReferenceTests(unittest.TestCase):
    """Every unit name against its legal definition (SI, international yard and pound, IAU, US and imperial measures):
    SymPy's nautical mile (6076 ft), astronomical unit (…691 m) and torr (= mmHg) were wrong."""

    REFERENCE = {   # name -> value in SI base units (m, kg, s, m², m³, Pa, J, W, N, C, byte)
        "nautical_mile": 1852, "nautical_miles": 1852, "nmi": 1852, "mile_marin": 1852, "mile": 1609.344, "yard": 0.9144,
        "foot": 0.3048, "inch": 0.0254, "po": 0.0254, "au": 149597870700, "astronomical_unit": 149597870700,
        "lightyear": 9460730472580800, "pc": 3.0856775814913673e16, "lieue": 4000,
        "pound": 0.45359237, "oz": 0.028349523125, "onces": 0.028349523125, "stone": 6.35029318, "ton": 907.18474,
        "long_ton": 1016.0469088, "tonne": 1000,
        "acre": 4046.8564224, "hectare": 10000,
        "gallon": 0.003785411784, "gallon_uk": 0.00454609, "pint": 0.000473176473, "pint_uk": 0.00056826125,
        "quart": 0.000946352946, "floz": 2.95735295625e-5, "cup": 2.365882365e-4, "tbsp": 1.478676478125e-5,
        "tsp": 4.92892159375e-6, "liter": 0.001,
        "atm": 101325, "bar": 100000, "torr": 101325 / 760, "mmHg": 133.322387415, "psi": 6894.757293168,
        "cal": 4.184, "kcal": 4184, "BTU": 1055.05585262, "eV": 1.602176634e-19, "kWh": 3.6e6,
        "hp": 745.69987158227022, "ch": 735.49875, "kgf": 9.80665, "mAh": 3.6,
        "knot": 1852 / 3600, "mph": 0.44704, "kph": 1 / 3.6,
        "day": 86400, "week": 604800, "fortnight": 1209600, "julian_year": 31557600,
        "Kio": 1024, "Gio": 2**30, "GiB": 2**30, "gibibyte": 2**30, "Mo": 10**6, "kB": 1000,
    }

    def test_reference_values(self):
        import sympy
        import sympy.physics.units as u
        from symbolic.units import UNIT_NAMES
        base = [u.meter, u.kg, u.second, u.ampere, u.byte]
        for name, want in self.REFERENCE.items():
            got = sympy.physics.units.convert_to(UNIT_NAMES[name], base)
            value = float(got.as_coeff_Mul()[0])
            self.assertAlmostEqual(value / want, 1, places=11, msg=f"{name}: {got}")

    def test_answers(self):
        self.assertIn("149597870.7 km", texts(answer_pods("1 au en km", "fr")["Résultat"]))
        self.assertIn("133.3223684 Pa", texts(answer_pods("1 torr en Pa", "fr")["Résultat"]))
        self.assertIn("3.704 km", texts(answer_pods("2 nautical miles to km", "en")["Result"]))
        self.assertIn("5000 B", texts(answer_pods("5 kB to bytes", "en")["Result"]))
        self.assertIn("365,24219", texts(answer_pods("1 an en jours", "fr")["Unités"]))


class SecondAuditTests(unittest.TestCase):
    """Second silent-error audit: answers that were wrong (or ignored numbers) before."""

    def primary(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertIsNone(out.get("error"), query)
        return " | ".join(texts(p) for p in out["pods"] if p.get("primary"))

    def test_fixed(self):
        cases = {
            ("résoudre sin(x) = 0,5 sur [0, 2π]", "fr"): "5*pi/6",           # a float made solveset find nothing
            ("résoudre sin(x) > 0,5 sur [0, 2pi]", "fr"): "pi/6",
            ("cote z de 85 pour une moyenne de 70 et un écart-type de 10", "fr"): "1.5",   # was betting odds
            ("puissance d'une résistance de 10 ohms sous 5 V", "fr"): "2.5 W",             # was the current 0.5 A
            ("résistances en parallèle 10, 20 et 30 ohms", "fr"): "5.45455",               # the first resistor was dropped
            ("résistances en série 10, 20 et 30 ohms", "fr"): "60 Ω",
            ("resistors in series 10, 20, and 30 ohm", "en"): "60 Ω",
            ("dilute 50 mL of 1 M to 0.2 M, final volume", "en"): "250 mL",                 # 50 mL is the stock volume
            ("on dilue 20 mL de solution à 0,5 mol/L jusqu'à 0,1 mol/L, volume final ?", "fr"): "100 mL",
            ("aire d'un carré de diagonale 10", "fr"): "A = 50",                           # was the bare formula
            ("area of a square with diagonal 10", "en"): "A = 50",
            ("diagonale d'un rectangle de 3 sur 4", "fr"): "D = 5",
            ("aire d'un rectangle de 3 m sur 7 m", "fr"): "A = 21",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)

    def test_declines_and_unchanged(self):
        out = answer("angle d'un triangle rectangle de côté opposé 3 et d'hypoténuse 6", "fr")
        self.assertNotIn("60°", " ".join(texts(p) for p in out["pods"] if p.get("primary")))   # not a regular polygon
        self.assertIn("135°", self.primary("angle intérieur d'un octogone régulier"))
        self.assertIn("60°", self.primary("angle d'un triangle équilatéral"))
        self.assertIn("-4.444", self.primary("cote 2,5 et 1,8"))                         # betting odds still work
        self.assertIn("11 V", self.primary("tension aux bornes d'une résistance de 220 ohms parcourue par 0,05 A"))
        self.assertIn("62.5 mL", self.primary("dilute a 2 M solution to 0.5 M, 250 mL needed", "en"))
        self.assertIn("A = a^2", self.primary("aire d'un carré"))


class Round25NotationTests(unittest.TestCase):
    """Round 25 (part A): capital function names, P(λ) and uniform notations, ordinal roots, nPr, rounding and
    scientific-notation phrasings, inverse trigonometry in degrees, powers in words, bases."""

    def primary(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertIsNone(out.get("error"), query)
        return " | ".join(texts(p) for p in out["pods"] if p.get("primary"))

    def test_phrasings(self):
        cases = {
            ("PGCD(48, 180)", "fr"): "12", ("LCM(12, 18, 30)", "en"): "36",
            ("P(X <= 2) pour X ~ P(3)", "fr"): "0.423190081127",
            ("P(2 <= X <= 5) pour X uniforme sur [0, 10]", "fr"): "3/10",
            ("inverse normal 0.975", "en"): "1.959964",
            ("racine cinquième de 32", "fr"): "2", ("fifth root of 243", "en"): "3",
            ("number of permutations of 10 objects taken 3 at a time", "en"): "720", ("10P3", "en"): "720",
            ("arrondi de 3,14159 à 2 décimales", "fr"): "3.14",
            ("écriture scientifique de 0,000452", "fr"): "10^-4",
            ("arcsin(0,5) en degrés", "fr"): "30°", ("arccos(0.5) in degrees", "en"): "60°",
            ("binomial probability n=6, p=0.5, k=6", "en"): "1/64",
            ("7 puissance 5", "fr"): "16807", ("3 to the power of 7", "en"): "2187", ("7 to the 3rd power", "en"): "343",
            ("quotient de la division euclidienne de 1000 par 7", "fr"): "142",
            ("FF en décimal", "fr"): "255", ("binary 101101 to decimal", "en"): "45", ("octal 17 en décimal", "fr"): "15",
            ("sin(1 rad)", "fr"): "0.8414709848",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)

    def test_unrelated(self):
        self.assertIn("x = -2", self.primary("résoudre x puissance 2 = 4"))
        self.assertIn("4", self.primary("2+2"))
        self.assertIn("1", self.primary("pgcd(7, 9)"))


class Round25GeometrySciencesTests(unittest.TestCase):
    """Round 25 (part C): right triangles from two sides, rhombus, regular polygons, hemisphere, dimensions written
    first; free fall speed, resistor power, capacitors, mechanical waves, lens power, distance; pH ↔ [H3O+], pOH, c = n/V,
    molar mass after a name."""

    def primary(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertIsNone(out.get("error"), query)
        return " | ".join(texts(p) for p in out["pods"] if p.get("primary"))

    def test_geometry(self):
        cases = {
            ("total surface area of a cylinder radius 3 height 5", "en"): "48*pi",
            ("surface totale d'un cylindre de rayon 3 et de hauteur 5", "fr"): "150.79645",
            ("diagonal of a 3 by 4 rectangle", "en"): "D = 5",
            ("area of a 12 by 7 rectangle", "en"): "A = 84",
            ("aire d'un losange de diagonales 6 et 8", "fr"): "A = 24",
            ("area of a rhombus with diagonals 6 and 8", "en"): "A = 24",
            ("périmètre d'un losange de diagonales 6 et 8 cm", "fr"): "P = 20 cm",
            ("aire d'un polygone régulier à 6 côtés de longueur 2", "fr"): "10.392305",
            ("area of a regular polygon with 5 sides of length 3", "en"): "15.484297",
            ("aire d'un pentagone régulier de côté 3", "fr"): "15.484297",
            ("volume d'une demi-sphère de rayon 3", "fr"): "18*pi",
            ("côté d'un triangle rectangle d'hypoténuse 10 et de côté 6", "fr"): "= 8",
            ("leg of a right triangle with hypotenuse 10 and other leg 6", "en"): "= 8",
            ("angle d'un triangle rectangle de côté opposé 3 et d'hypoténuse 6", "fr"): "= 30°",
            ("angle with opposite 5 and adjacent 5", "en"): "= 45°",
            ("aire d'un triangle rectangle de côtés 6 et 8", "fr"): "A = a b / 2 = 24",
            ("aire d'un triangle rectangle de côtés 2,5 et 6", "fr"): "7.5",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)

    def test_physics(self):
        cases = {
            ("vitesse d'un objet lâché de 20 m", "fr"): "19.8057 m/s",
            ("speed after falling 20 m", "en"): "19.8057 m/s",
            ("power dissipated by 10 ohm at 5 V", "en"): "2.5 W",
            ("condensateurs en série 2 µF et 3 µF", "fr"): "1.2 µF",
            ("capacitors in parallel 2 uF and 3 uF", "en"): "5 µF",
            ("fréquence d'une onde de longueur d'onde 2 m et de vitesse 340 m/s", "fr"): "170 Hz",
            ("power of a lens with focal length 0.5 m", "en"): "2 δ",
            ("distance at 60 mph for 2.5 hours", "en"): "241.4016 km",
            ("distance à 90 km/h pendant 2 h", "fr"): "180 km",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)
        self.assertIn("2.01962 s", self.primary("chute libre de 20 m"))          # the time stays the answer here
        self.assertIn("1.49896", self.primary("fréquence d'une onde de longueur d'onde 2 m"))   # light without a speed

    def test_chemistry(self):
        cases = {
            ("pH pour [H+] = 3,2e-4", "fr"): "3.4949",
            ("pH of a solution with [H+] = 2.5e-3", "en"): "2.6021",
            ("pH d'une solution de concentration en H3O+ 1e-5 mol/L", "fr"): "≈ 5",
            ("[H+] at pH 4.5", "en"): "3.162 × 10^-5",
            ("pOH pour un pH de 9", "fr"): "≈ 5",
            ("pH if [OH-] = 1e-3", "en"): "≈ 11",
            ("concentration of 0.2 mol in 250 mL", "en"): "0.8 mol/L",
            ("masse molaire de l'éthanol C2H5OH", "fr"): "46.069",
            ("molar mass of glucose (C6H12O6)", "en"): "180.156",
        }
        for (q, lang), want in cases.items():
            self.assertIn(want, self.primary(q, lang), q)
        self.assertIn("2", self.primary("pH de HCl 0,01 mol/L"))

    def test_unrelated(self):
        self.assertIn("c = 5", self.primary("hypoténuse d'un triangle rectangle de côtés 3 et 4"))
        self.assertIn("120°", self.primary("angle d'un hexagone régulier"))
        self.assertIn("A = 6", self.primary("aire d'un triangle de base 4 et de hauteur 3"))
        self.assertIn("60 Ω", self.primary("résistances en série 10, 20 et 30 ohms"))
        self.assertIn("36*pi", self.primary("volume d'une sphère de rayon 3"))
        self.assertIn("A = 6", self.primary("aire d'un polygone de sommets (0,0), (4,0), (4,3)"))


class Round25StatsDatesTests(unittest.TestCase):
    """Round 25 (part B): population or sample variance, one quartile, sequences asked first, special sums, triangular numbers,
    day of the year, days in a year, age at a date (29 February), weeks between dates."""

    def primary(self, query, lang="fr"):
        out = answer(query, lang)
        self.assertIsNone(out.get("error"), query)
        return next(texts(p) for p in out["pods"] if p.get("primary"))

    def test_variance_kind(self):
        data = "2, 4, 4, 4, 5, 5, 7, 9"
        self.assertIn("= 4", self.primary(f"variance de la population {data}"))
        self.assertIn("32/7", self.primary(f"variance de l'échantillon {data}"))
        self.assertIn("population standard deviation = 2", self.primary(f"population standard deviation of {data}", "en"))
        self.assertIn("2.138089935", self.primary(f"sample standard deviation of {data}", "en"))
        self.assertIn("variance = 4", self.primary(f"variance {data}"))          # unqualified: as before

    def test_one_quartile(self):
        self.assertIn("Q1 = 3", self.primary("premier quartile de 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11"))
        self.assertIn("Q3 = 16", self.primary("third quartile of 3, 7, 8, 5, 12, 14, 21, 13, 18", "en"))

    def test_sequences(self):
        self.assertIn("a_20 = 79", self.primary("20th term of an arithmetic sequence with first term 3 and common difference 4", "en"))
        self.assertIn("= 820", self.primary("somme des 20 premiers termes d'une suite arithmétique de premier terme 3 et de raison 4"))
        self.assertIn("= 1023", self.primary("sum of the first 10 terms of a geometric sequence a = 1, r = 2", "en"))
        self.assertIn("a_6 = 486", self.primary("6th term of a geometric sequence with first term 2 and ratio 3", "en"))
        self.assertIn("= 10", self.primary("somme d'une série géométrique de premier terme 5 et de raison 1/2"))
        self.assertIn("diverge", self.primary("somme de la série géométrique de premier terme 1 et de raison 2"))
        self.assertIn("u_n = 4*n + 3", self.primary("suite arithmétique de premier terme 3 et de raison 4"))

    def test_special_sums(self):
        self.assertEqual(self.primary("sum of the squares from 1 to 10", "en"), "385")
        self.assertEqual(self.primary("somme des cubes de 1 à 10"), "3025")
        self.assertEqual(self.primary("sum of odd numbers from 1 to 99", "en"), "2500")
        self.assertEqual(self.primary("somme des 10 premiers nombres impairs"), "100")
        self.assertIn("= 55", self.primary("10th triangular number", "en"))
        self.assertIn("385", self.primary("somme de k^2 pour k de 1 à 10"))

    def test_dates(self):
        self.assertIn("11 avril 2027", self.primary("date dans 100 jours à partir du 1er janvier 2027"))
        self.assertIn("semaine 53 de 2026", self.primary("numéro de semaine ISO du 1er janvier 2027"))
        self.assertIn("24 ans, 11 mois et 30 jours", self.primary("âge d'une personne née le 29 février 2000 au 28 février 2025"))
        self.assertIn("25 years, 0 months and 0 days", self.primary("age of someone born on February 29, 2000 on March 1, 2025", "en"))
        self.assertIn("35 years", self.primary("age of someone born on March 15, 1990 on March 14, 2026", "en"))
        self.assertEqual(self.primary("nombre de jours en 2028"), "366")
        self.assertEqual(self.primary("how many days in 2100", "en"), "365")
        self.assertIn("61e jour de 2028", self.primary("jour de l'année du 1er mars 2028"))
        self.assertIn("day 60 of 2027", self.primary("day of the year of March 1, 2027", "en"))
        self.assertIn("12 semaines 6 jours", self.primary("combien de semaines entre le 1er janvier 2027 et le 1er avril 2027"))
        self.assertIn("90 jours", self.primary("nombre de jours entre le 1er janvier 2027 et le 1er avril 2027"))


class VerifyToolTests(unittest.TestCase):
    """tools/verify.py: the fingerprint follows the contents of the files; tools/golden.py's reused workers answer like
    fresh processes and survive a query that kills its worker."""

    def test_fingerprint(self):
        import pathlib
        import shutil
        import subprocess
        import sys
        import tempfile
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
        import verify
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            if not shutil.which("git"):
                self.skipTest("git missing")
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / "a.txt").write_text("1")
            first = verify.fingerprint(root)
            self.assertRegex(first, r"^[0-9a-f]{64}$")
            self.assertEqual(first, verify.fingerprint(root))
            (root / "a.txt").write_text("2")
            self.assertNotEqual(first, verify.fingerprint(root))
            (root / ".gitignore").write_text("ignored.txt\n")
            second = verify.fingerprint(root)
            (root / "ignored.txt").write_text("x")
            self.assertEqual(second, verify.fingerprint(root))
        self.assertFalse(verify.passed_before("0" * 64))

    def test_golden_workers(self):
        import pathlib
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
        import golden
        out = golden.compute([("fr", "2+2"), ("en", "derivative of x^2"), ("fr", "pgcd(12, 18)")])
        self.assertEqual(len(out), 3)
        self.assertIn("4", str(out["fr|2+2"]))
        self.assertIn("6", str(out["fr|pgcd(12, 18)"]))


class TodayDependentTests(unittest.TestCase):
    """Answers that depend on today's date are marked volatile: the server does not cache them and tools/golden.py only
    checks them for errors (« dans 55 jours » became « dans 54 jours » after midnight and failed the CI)."""

    def test_volatile(self):
        for q, lang in (("next solar eclipse", "en"), ("prochaine éclipse de Lune", "fr"),
                        ("15 h à Paris en heure de New York", "fr"), ("durée de vol de Paris à Tokyo", "fr")):
            self.assertTrue(answer(q, lang).get("volatile"), q)
        self.assertFalse(answer("2+2", "fr").get("volatile"))
        self.assertFalse(answer("éclipses en 2027", "fr").get("volatile"))     # a given year's table stays the same

    def test_shifted_clock(self):
        """tools/golden.py --shift-days moves the engine's clock (in a separate process: the patch is global)."""
        import subprocess
        code = ("import sys, datetime; sys.path[:0] = ['tools', '.']; import golden; real = datetime.date.today(); "
                "golden.shift_clock(200); from symbolic.engine import answer; "
                "print((datetime.date.today() - real).days, [p for p in answer('next solar eclipse', 'en')['pods'] if p['title'] == 'Next eclipse'][0]['items'][1]['text'])")
        root = pathlib.Path(__file__).resolve().parent.parent
        days, rest = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=True).stdout.split(" ", 1)
        self.assertIn(days, ("200", "201"))         # 201 when the 7 h 13 min extra cross midnight
        self.assertRegex(rest, r"^in \d+ days")
        now = next(p for p in answer("next solar eclipse", "en")["pods"] if p["title"] == "Next eclipse")
        self.assertNotEqual(rest, now["items"][1]["text"] + "\n")


class HugeNumberTests(unittest.TestCase):
    """Integers too long to write (Python refuses more than 4,300 digits): size, first and last digits, quickly, instead
    of « Erreur interne : ValueError » or the 20 s time limit."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error") or out.get("warning"), q)
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_exact(self):
        t = self.text("100000!")
        self.assertIn("456\u202f574 chiffres", t)
        self.assertIn("282422940796034787429342157802", t)
        self.assertIn("24\u202f999 zéros", t)
        self.assertIn("Il se termine par un zéro.", self.text("binomial(100000, 50000)"))
        self.assertIn("…573872009289119068940335579136", self.text("2^(2^20)"))

    def test_logarithms(self):
        t = self.text("9^9^9")
        self.assertIn("369\u202f693\u202f100 chiffres", t)
        self.assertIn("428124773175747048036987115930", t)
        self.assertIn("10,000,000,000 zeros", self.text("10^10^10", "en"))
        self.assertIn("5\u202f565\u202f709 chiffres", self.text("1000000!"))
        self.assertIn("6.03123 × 10^19727", self.text("2^2^2^2^2^2"))

    def test_small_stay_written(self):
        self.assertIn("1267650600228229401496703205376", self.text("2^100"))
        self.assertIn("2568 chiffres", self.text("1000!"))


class Round26NotationTests(unittest.TestCase):
    """Round 26, part A: notations and phrasings that were not understood (« carré de 5 », « 3 > 2 > 1 », « trier 3, 7, 1 »,
    « 45°30' en radians », « 20th derivative of tan(x) »), with values checked independently."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_arithmetic_phrasings(self):
        self.assertIn("25", self.text("carré de 5"))
        self.assertIn("144", self.text("square of 12", "en"))
        self.assertIn("8", self.text("puissance 3 de 2"))
        self.assertIn("17 = 5 × 3 + 2", self.text("reste de 17 divisé par 5"))
        self.assertIn("= 55", self.text("somme de 1 à 10"))
        self.assertIn("= 385", self.text("sum of squares of 1 to 10", "en"))
        self.assertIn("1/2", self.text("SIN(PI/6)", "en"))
        self.assertIn("2026", self.text("mmxxvi"))
        self.assertIn("720", self.text("P(10, 3)", "en"))
        self.assertIn("75 %", self.text("note de 15 sur 20 en pourcentage"))
        self.assertIn("25%", self.text("1 in 4 chance as a percentage", "en"))

    def test_comparisons_and_lists(self):
        self.assertIn("Vrai", self.text("3 > 2 > 1"))
        self.assertIn("Faux", self.text("2 > 3"))
        self.assertIn("True", self.text("is 5 > 3", "en"))
        self.assertIn("7 ; 3 ; 1", self.text("ordre décroissant de 3, 7, 1"))
        self.assertIn("1, 3, 5, 8", self.text("sort 5, 3, 8, 1", "en"))
        self.assertIn("3, 2, 1", self.text("reverse the list 1, 2, 3", "en"))
        self.assertIn("1, 4, 9, 16, 25, 36, 49, 64, 81, 100", self.text("perfect squares up to 100", "en"))
        self.assertIn("2^10 = 1024", self.text("puissance de 2 à 10"))
        self.assertIn("Positif", self.text("signe de 3/4"))
        self.assertIn("Négatif", self.text("signe de -sqrt(2)"))

    def test_continued_fraction_and_bases(self):
        self.assertIn("= 11/4", self.text("fraction continue [2; 1, 2, 1]"))
        self.assertIn("= 17/12", self.text("[1; 2, 2, 2]", "en"))
        self.assertIn("(3, 63) (base 64)", self.text("255 en base 64"))
        t = self.text("logarithme discret de 13 en base 2 modulo 16")
        self.assertIn("Aucune solution", t)
        self.assertIn("1, 2, 4, 8, 0", t)
        self.assertIn("x = 3", self.text("logarithme discret de 8 en base 2 modulo 16"))

    def test_equations_and_matrices(self):
        self.assertIn("C1*exp(-x) + C2*exp(-2*x)", self.text("résoudre l'équation différentielle du second ordre y'' + 3y' + 2y = 0"))
        self.assertIn("C1*sin(x) + C2*cos(x)", self.text("second order linear ODE y'' + y = 0", "en"))
        self.assertIn("[[-2, 1], [3/2, -1/2]]", self.text("inverser la matrice [[1, 2], [3, 4]]"))
        self.assertIn("x/2 - 3/2", self.text("inverser f(x) = 2x + 3"))
        t = self.text("résoudre x^2 = 4 si x > 0")
        self.assertIn("x = 2", t)
        self.assertNotIn("x = -2", t)
        t = self.text("résoudre sin(x) = 0 si x > 0")            # SymPy's solveset says EmptySet on ]0, oo[
        self.assertIn("x = pi*n", t)
        self.assertIn("3.141592654", t)
        t = self.text("résoudre l'équation diophantienne x^2 - 991 y^2 = 1")
        self.assertIn("379516400906811930638014896080", t)
        t = self.text("équation de Pell x^2 - 2y^2 = 1")
        self.assertIn("(3, 2) | (17, 12) | (99, 70)", t)            # the next solutions start after the fundamental one

    def test_geometry(self):
        self.assertIn("120°", self.text("polygone régulier à 6 côtés"))
        self.assertIn("V = 27", self.text("cube de côté 3"))
        self.assertIn("V = 27", self.text("volume of a 3x3x3 cube", "en"))
        self.assertIn("3 × 2^2 = 12", self.text("scale factor 2 of a triangle with area 3", "en"))
        self.assertIn("6 - sqrt(11)", self.text("flèche d'un arc de corde 10 et de rayon 6"))
        self.assertIn("M = (2, 3)", self.text("point milieu de [AB] avec A(1,2) et B(3,4)"))
        self.assertIn("A = 6", self.text("type of triangle with sides 3 4 5", "en"))
        self.assertIn("91*pi/360", self.text("45°30' en radians"))

    def test_calculus_and_big_numbers(self):
        self.assertIn("2432902008176640000*tan(x)^21", self.text("20th derivative of tan(x)", "en"))      # 20!
        self.assertIn("129260083694424883200000*x^5", self.text("dérivée 20e de x^25"))                     # 25!/5!
        self.assertIn("1.0006933874625806325375686393", self.text("racine 1000e de 2 avec 1000 chiffres"))
        self.assertIn("1.221013248078509 × 10^3979400", self.text("2.5^(10^7)"))
        self.assertIn("1.104994682375671 × 10^-3010300", self.text("2^-(10^7)"))
        self.assertIn("B_10 = 5/66", self.text("Bernoulli numbers", "en"))
        self.assertIn("No letters", self.text("uppercase 123", "en"))


class Round26ProbabilityFinanceTests(unittest.TestCase):
    """Round 26, part B: probability, games, statistics, voting and finance phrasings (values checked by hand)."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_rewrites(self):
        self.assertIn("E(X) = 3/10", self.text("loi de Bernoulli de paramètre 0.3"))
        self.assertIn("6/25", self.text("Bernoulli distribution p = 0.4", "en"))
        self.assertIn("6/4165", self.text("poker full house probability", "en"))
        self.assertIn("2598960", self.text("nombre de mains de 5 cartes"))
        self.assertIn("20", self.text("répartition de 100 euros entre 3 personnes proportionnellement à 2, 3 et 5"))
        self.assertIn("14.21", self.text("temps de doublement à 5 %"))
        self.assertIn("14.21", self.text("time to double at 5% interest", "en"))
        self.assertIn("628,89", self.text("1000 euros à 5 % pendant 10 ans"))
        self.assertIn("628,89", self.text("valeur finale d'un capital de 1000 € à 5 % pendant 10 ans"))
        self.assertIn("38,181.56", self.text("savings 1000 per month for 3 years at 4%", "en"))
        self.assertIn("120.00", self.text("prix TTC de 100 € avec une TVA de 20 %"))
        self.assertIn("= 36\u202f000 €", self.text("3000 € par mois en par an"))
        self.assertIn("H = 1 bit", self.text("Shannon entropie de 0.5 0.5"))
        self.assertIn("1/36", self.text("probability of scoring 12 points with two dice", "en"))

    def test_games(self):
        t = self.text("russian roulette probability 1 bullet 6 chambers", "en")
        self.assertIn("fatal shot: 1/6", t)
        self.assertIn("1/6", self.text("roulette russe"))
        self.assertIn("63/256", self.text("pile ou face 10 fois"))
        self.assertIn("E(X) = (20 + 1)/2 = 21/2", self.text("lancer d'un dé à 20 faces"))    # was answered as a 6-sided die
        self.assertIn("35/12", self.text("dé à 6 faces"))
        self.assertIn("8 × 8 = 64", self.text("combien de cases sur un échiquier"))
        t = self.text("nombre de carrés sur un échiquier 8x8")
        self.assertTrue(t.split(" | ")[1].endswith("= 204"), t)

    def test_data(self):
        self.assertIn("3, 4, 5, 9", self.text("plus longue sous-suite croissante de 3 1 4 1 5 9 2 6"))
        self.assertIn("1 − 5.076×10^−435", self.text("sigmoid of 1000", "en"))
        self.assertIn("ln(1/4) ≈ -1.38629", self.text("log odds of 0.2", "en"))
        t = self.text("odds ratio 2x2 table [[10, 20], [30, 40]]", "en")
        self.assertIn("2/3", t)
        self.assertIn("[0.2725 ; 1.631]", t)
        self.assertIn("≈ 0.4899", self.text("incertitude type de 2, 4, 4, 4, 5"))
        self.assertIn("6 ± 0.5", self.text("uncertainty of 2.0 ± 0.1 times 3.0 ± 0.2", "en"))
        self.assertIn("6 ± 0.5", self.text("(2.0 ± 0.1) * (3.0 ± 0.2)", "en"))   # was « 0.12*±^2 »

    def test_degenerate_inputs_are_errors(self):
        for q, lang in (("entropie de Shannon de 0.5, 0.6", "fr"), ("kappa de Cohen [[10, 0], [0, 0]]", "fr"),
                        ("cosine similarity of (0, 0) and (1, 2)", "en"), ("indice base 100 de 0, 5, 6", "fr")):
            self.assertTrue(answer(q, lang).get("error"), q)

    def test_voting(self):
        self.assertIn("= 289", self.text("majorité absolue de 577 députés"))
        self.assertIn("= 218", self.text("majority of 435 seats", "en"))
        self.assertIn("≈ 0.753498", self.text("théorème du jury de Condorcet p = 0.6 n = 11"))
        t = self.text("vote à la majorité : probabilité que 6 électeurs sur 10 votent oui si p = 0.5")
        self.assertIn("105/512", t)
        self.assertIn("193/512", t)

    def test_finance_health_numerics(self):
        self.assertIn("6.266 %", self.text("taux annuel moyen équivalent à 20 % sur 3 ans"))
        t = self.text("perte de 5 kg en 2 mois")
        self.assertIn("0.575 kg/semaine", t)
        self.assertIn("632 kcal/jour", t)
        self.assertIn("y(1) ≈ 2.708813644", self.text("Adams-Bashforth method y' = y, h = 0.1", "en"))
        self.assertIn("y(1) ≈ 0.3693436467", self.text("méthode d'Adams-Bashforth à 2 pas pour y' = -y"))


class Round26SciencesEverydayTests(unittest.TestCase):
    """Round 26, part C: science and everyday wordings that were not understood (travel, races, reading, planets, physics
    formulas, chemical equations with « = », atoms, Greek alphabet, centuries), and three wrong answers fixed on the way."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_travel_and_races(self):
        self.assertIn("3:20:00", self.text("temps de trajet 300 km à 90 km/h"))
        self.assertIn("2 h 00 min", self.text("100 km at 50 km/h", "en"))
        self.assertIn("200 km", self.text("80 km/h for 2 h 30 min", "en"))
        self.assertIn("= 48 km/h", self.text("vitesse moyenne aller 60 km/h retour 40 km/h"))
        self.assertIn("4:59 min/km", self.text("semi en 1 h 45"))
        self.assertIn("4:59 min/km", self.text("half in 1:45", "en"))
        self.assertIn("26.219 miles", self.text("distance d'un marathon en miles"))
        self.assertIn("t = 105 min", self.text("allure pour 21.1 km en 1 h 45"))      # was read as 60 min

    def test_reading_counts_scale(self):
        self.assertIn("40 min 00 s", self.text("vitesse de lecture 250 mots par minute 10000 mots"))
        self.assertIn("7.5 h", self.text("temps pour lire 300 pages à 40 pages par heure"))
        self.assertIn("4 pages single-spaced", self.text("2000 words in pages", "en"))
        self.assertIn("30 × 6 = 180", self.text("nombre de sièges dans un avion de 30 rangées de 6 sièges"))
        self.assertIn("20 × 15 = 300", self.text("how many seats in a theater with 20 rows of 15 seats", "en"))
        self.assertIn("V = 100 m³", self.text("swimming pool volume 10 m by 5 m by 2 m", "en"))
        self.assertIn("A = 600 m²", self.text("terrain de 30 m sur 20 m surface"))
        self.assertIn("= 2 km", self.text("scale 1:50000 map 4 cm", "en"))
        self.assertIn("= 512", self.text("croissance bactérienne doublement 20 min en 3 h"))

    def test_astronomy(self):
        self.assertIn("686.98 jours terrestres", self.text("1 an sur Mars en jours"))
        self.assertIn("11.862 Earth years", self.text("1 year on Jupiter in Earth years", "en"))
        self.assertIn("24 h 39 min 35 s", self.text("durée du jour sur Mars"))
        self.assertIn("116.75 days", self.text("length of day on Venus", "en"))
        self.assertIn("23 h 56 min 4,0905 s", self.text("durée du jour sidéral"))
        self.assertIn("86 400 s", self.text("durée du jour solaire moyen"))
        self.assertIn("1482 m/s", self.text("speed of sound in water", "en"))
        self.assertIn("1361 W/m²", self.text("constante solaire"))
        self.assertIn("5772 K", self.text("température du soleil"))
        self.assertIn("1.497 × 10⁶ km", self.text("Hill sphere of the Earth", "en"))

    def test_physics_formulas(self):
        self.assertIn("2.51327 mT", self.text("champ dans un solénoïde n = 1000 spires/m, I = 2 A"))
        self.assertIn("= 0.1 N", self.text("force de Laplace I = 2 A, L = 0.1 m, B = 0.5 T"))
        self.assertIn("467.5 Hz", self.text("effet Doppler 340 m/s, source à 20 m/s, 440 Hz"))   # 340 m/s was taken for the source
        self.assertIn("0.3293 g", self.text("électrolyse loi de Faraday Q = 1000 C cuivre"))
        self.assertIn("= 0.125 J", self.text("énergie potentielle élastique d'un ressort k = 100 N/m allongé de 5 cm"))
        self.assertIn("1.9843 rad/s", self.text("oscillateur amorti m = 1 kg, k = 4 N/m, coefficient d'amortissement b = 0.5"))
        self.assertIn("2764.6 rad/s", self.text("fréquence de 440 Hz en rad/s"))
        self.assertIn("≈ 1 Hz", self.text("frequency of 2 pi rad/s", "en"))
        self.assertIn("314.159 rad/s", self.text("fréquence de rotation 3000 tr/min"))
        self.assertIn("325.27 V", self.text("tension efficace 230 V"))
        self.assertIn("31.62 hPa", self.text("pression de vapeur saturante à 25 °C"))
        self.assertIn("9.26 °C", self.text("dew point 20 C 50% relative humidity", "en"))
        self.assertIn("37.6", self.text("humidex 30 °C point de rosée 20 °C"))
        self.assertIn("300 Ω", self.text("Wheatstone bridge R1 = 100 R2 = 200 R3 = 150", "en"))
        self.assertIn("15.57 V", self.text("bridge rectifier output voltage 12 V", "en"))

    def test_rewritten(self):
        self.assertIn("-0.7896 V", self.text("potentiel d'électrode Zn2+/Zn E° = -0.76 V, [Zn2+] = 0.1 M"))
        self.assertIn("180 bpm", self.text("maximum heart rate at 40", "en"))
        self.assertIn("420 kcal", self.text("natation calories 1 heure 70 kg"))
        self.assertIn("74.56998716 kW", self.text("power of a 100 hp engine in kW", "en"))
        self.assertIn("0.0001 W/m²", self.text("sound level 80 dB", "en"))
        self.assertIn("384400 km", self.text("moon distance", "en"))
        self.assertIn("U+20AC", self.text("unicode of €", "en"))
        self.assertIn("194 jours", self.text("durée entre le 1er janvier 2025 et le 14 juillet 2025"))
        self.assertIn("mardi 14 juillet 1789", self.text("date du 14 juillet 1789"))
        self.assertIn("C, D, E, F, G, A, B, C", self.text("C major", "en"))
        self.assertIn("do, ré, mi", self.text("do majeur"))

    def test_chemistry_atoms(self):
        self.assertIn("CH4 + 2 O2 → CO2 + 2 H2O", self.text("CH4 + O2 = CO2 + H2O"))
        self.assertIn("2 H2 + O2 → 2 H2O", self.text("H2 + O2 = H2O"))
        self.assertIn("Na + Cl → NaCl", self.text("NA + CL = NACL"))
        self.assertIn("5,139 eV", self.text("énergie d'ionisation du sodium"))
        self.assertIn("2, 8, 20, 28, 50, 82, 126", self.text("magic number of nucleons", "en"))
        self.assertIn("Ω ω — omega", self.text("greek alphabet", "en"))
        self.assertIn("de 2001 à 2100", self.text("21e siècle"))
        self.assertIn("from 2001 to 2100", self.text("21st century", "en"))

    def test_not_taken(self):
        """Ordinary queries keep their handlers: an equation stays an equation, a plain number of hertz stays a conversion."""
        self.assertIn("x = 2", self.text("2x + 1 = 5"))
        self.assertNotIn("→", str(answer("A + B = C", "fr")))
        self.assertIn("0.44", self.text("440 Hz en kHz"))


class Round27MathTests(unittest.TestCase):
    """Round 27, part A: arithmetic in words (« 3/4 divisé par 5/6 », « la moitié de 7/3 »), comparisons, ratios,
    intervals, tables of values, Chasles, quaternions, equilibria, graphs and school phrasings; values checked by hand."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_fraction_under_a_fraction_bar(self):
        # SymPy alone shows the unevaluated 2/(3/4) as 2 over 3·(1/4)
        for q, want in (("2/(3/4)", r"\frac{2}{\frac{3}{4}}"), ("3/4 divisé par 5/6", r"\frac{\frac{3}{4}}{\frac{5}{6}}"),
                        ("x/(3/4)", r"\frac{x}{\frac{3}{4}}"), ("3/4", r"\frac{3}{4}")):
            self.assertEqual(answer(q)["pods"][0]["items"][0]["latex"], want, q)

    def first(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        pod = next(p for p in out["pods"] if p["title"] not in ("Interprétation", "Input interpretation"))
        return pod["title"], " | ".join(it.get("text", "") for it in pod["items"])

    def test_word_operators_keep_fractions_whole(self):
        self.assertIn("9/10", self.first("3/4 divisé par 5/6")[1])              # (3/4)/(5/6)
        self.assertIn("8/3", self.first("2 divisé par 3/4")[1])
        self.assertIn("9/10", self.first("3/4 divided by 5/6", "en")[1])
        self.assertIn("1/40", self.first("3/4 / 5/6")[1])                       # typed: usual precedence
        self.assertIn("15/8", self.first("1 divisé par 2/3 divisé par 4/5")[1])
        self.assertIn("19/2", self.first("10 moins 1/2")[1])
        self.assertIn("7/6", self.first("la moitié de 7/3")[1])
        self.assertIn("7/6", self.first("half of 7/3", "en")[1])
        self.assertIn("49", self.first("carré de la somme de 3 et 4")[1])
        self.assertIn("3628800", self.text("produit des nombres de 1 à 10"))
        self.assertIn("x = 200", self.text("20 % de x = 40"))

    def test_comparisons_ratios_intervals(self):
        self.assertEqual(("Plus grand", "3/7 ≈ 0.4285714286"), self.first("plus grand de 3/7 et 5/12"))
        self.assertIn("36/84", self.text("plus grand de 3/7 et 5/12"))
        self.assertIn("2^30 > 10^9", self.first("comparer 2^30 et 10^9")[1])
        self.assertIn("pi < 22/7", self.text("comparer pi et 22/7"))
        self.assertIn("5/8 ; 0.7 ; 3/4", self.text("ranger dans l'ordre croissant 3/4, 0,7, 5/8"))
        self.assertIn("5/2 = 2.5", self.text("5:2"))
        self.assertIn("10:4 = 5:2", self.text("rapport 10:4"))
        self.assertTrue(answer("12:30", "fr").get("error"))                    # a time, not a ratio
        t = self.text("intervalle [1; 5]")
        self.assertIn("1 ≤ x ≤ 5", t)
        self.assertIn("5 − 1 = 4", t)
        self.assertIn("1 < x ≤ 5", self.text("interval (1, 5]", "en"))
        t = self.text("range of 3 to 7", "en")
        self.assertIn("3, 4, 5, 6, 7", t)
        self.assertIn("range(3, 7) in Python", t)

    def test_algebra_and_calculus(self):
        self.assertIn("5*sqrt(2)", self.text("racine carrée de 50 simplifiée"))
        self.assertIn("x*exp(x) - exp(x)", self.text("intégrale par parties de x e^x"))
        self.assertIn("13, 21, 34", self.text("prochain terme de 1, 1, 2, 3, 5, 8"))
        self.assertIn("C1*sin(t) + C2*cos(t)", self.text("système d'équations différentielles x' = y, y' = -x"))
        self.assertIn("x = 2, y = 1", self.text("système x + y = 3, x - y = 1"))
        self.assertIn("x ≡ 6 (mod 7)", self.text("congruence 3x ≡ 4 mod 7"))
        self.assertIn("= 0", self.text("limit of x ln(x) as x approaches 0 from the right", "en"))
        self.assertIn("-oo", self.text("limite de 1/x quand x tend vers 0 par la gauche"))
        self.assertIn("0 → 0 ; 1 → 1 ; 2 → 4 ; 3 → 9 ; 4 → 16 ; 5 → 25", self.text("tableau de valeurs de x^2 pour x de 0 à 5"))
        self.assertIn("0 → non définie", self.text("tableau de valeurs de 1/x pour x de -2 à 2"))
        t = self.text("stabilité de l'équilibre de x' = x(1 - x)")
        self.assertIn("x* = 0 : instable", t)
        self.assertIn("x* = 1 : stable", t)
        self.assertIn("semi-stable", self.text("equilibria of x' = x^2", "en"))
        self.assertIn("∂u/∂t = α ∂²u/∂x²", self.text("équation de la chaleur"))
        self.assertEqual("Exponential form", self.first("exponential form of 1 + i", "en")[0])
        self.assertIn("sqrt(2) e^(i pi/4)", self.first("forme exponentielle de 1 + i")[1])
        self.assertEqual("Forme algébrique", self.first("forme algébrique de e^(i pi/4)")[0])
        self.assertEqual("Sign chart", self.first("sign chart of (x-1)(x+2)", "en")[0])
        self.assertIn("24", self.first("fonction gamma de 5")[1])

    def test_matrices_vectors_quaternions(self):
        self.assertIn("[[1, 10], [0, 1]]", self.text("puissance de la matrice [[1,1],[0,1]] à la 10"))
        self.assertIn("QᵀQ = QQᵀ = I", self.text("matrice orthogonale ?"))
        self.assertIn("e1 = (sqrt(2)/2, sqrt(2)/2, 0)", self.text("base orthonormée de (1,1,0), (1,0,1)"))
        self.assertIn("[[1, 0, 0], [0, 1, 0], [0, 0, 1]]", str(answer("3x3 identity matrix", "en")["pods"][0]))
        self.assertIn("AB→ + BC→ = AC→", self.first("vecteur AB + BC")[1])
        self.assertIn("= CB→", self.text("vecteurs AB - AC"))
        self.assertEqual(("Result", "k"), self.first("Hamilton quaternions i*j", "en"))
        self.assertIn("3 + 6i - 3j - k", self.text("quaternions (1 + 2i)(3 - j + k)"))      # checked with SymPy's Quaternion

    def test_geometry(self):
        self.assertIn("5*pi/3 ≈ 5.2359878", self.text("longueur d'un arc de 60° de rayon 5"))
        self.assertIn("4*pi ≈ 12.566371", self.text("aire d'un secteur de 90° de rayon 4"))
        self.assertIn("90°", self.text("angle entre deux droites de pentes 1 et -1"))
        self.assertIn("114.5915590°", self.text("conversion 2 rad en degrés"))

    def test_number_theory_and_discrete(self):
        self.assertIn("J(41, 3) = 31", self.text("J(41, 3)"))
        self.assertIn("6765", self.text("suite de Fibonacci"))
        self.assertIn("123 + 123 = 246", self.text("ABC + ABC = 246"))
        self.assertIn("496 = 2^4·(2^5 − 1)", self.text("nombre parfait suivant 28"))
        t = self.text("permutations de ABCD")
        self.assertIn("ABCD ; ABDC", t)
        self.assertIn("4! = 24", t)
        self.assertIn("3!/(2!) = 3", self.text("permutations de AAB"))
        self.assertIn("6", self.first("permutations de 3 éléments")[1])
        self.assertIn("Forme simplifiée", str(answer("simplifier l'expression booléenne a et (a ou b)", "fr")["pods"]))
        self.assertIn("158 chiffres", self.text("chiffres de 100!"))
        self.assertIn("A → B → C", self.text("plus court chemin A-B 4, B-C 2, A-C 7"))
        self.assertIn("A → B → C", self.text("shortest path A-B 4, B-C 2, A-C 7", "en"))
        self.assertIn("χ(G) = 3", self.text("coloration du graphe de Petersen"))
        self.assertIn("x ≡ 8 (mod 15)", self.text("chinese remainder x ≡ 2 mod 3, x ≡ 3 mod 5", "en"))
        self.assertIn("01000001", self.text("binaire de A"))

    def test_not_taken(self):
        """Unrelated queries keep their handlers."""
        self.assertIn("7/6", self.first("7/3 / 2")[1])
        self.assertIn("Tableau de signes", str(answer("tableau de signes de (x-1)(x+2)", "fr")["pods"]))
        self.assertIn("Table of variations", str(answer("table of variations of x^2", "en")["pods"]))
        self.assertIn("p = 2/7", self.text("cote 5:2"))
        self.assertIn("[1, 7]", self.text("[1, 5] union [3, 7]"))
        self.assertIn("9567 + 1085 = 10652", self.text("SEND + MORE = MONEY"))
        self.assertNotIn("cryptarithme", str(answer("AB + BC = AC", "fr")))
        self.assertIn("x = 2", self.text("2x + 1 = 5"))
        self.assertIn("1 + sqrt(3)*I", self.first("forme algébrique de 2e^(i pi/3)")[1])


class Round27ProbabilityFinanceTests(unittest.TestCase):
    """Round 27, part B: probability (dice, children, urns, poker), statistical tests and quantiles, passwords, salaries,
    finance and prices; three wrong answers fixed (two sixes with two dice, hypergeometric P(X = k), unit price currency)."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def test_wrong_answers_fixed(self):
        self.assertIn("P = 1/36", self.text("probabilité d'obtenir deux six avec deux dés"))
        self.assertIn("P = 1/36", self.text("probability of two sixes with two dice", "en"))
        self.assertIn("P(X = 2) = 70/323", self.text("loi hypergéométrique N = 20, K = 5, n = 4, k = 2"))
        self.assertIn("P(X = 2) = 70/323", self.text("hypergeometric N = 20, K = 5, n = 4, k = 2", "en"))
        t = self.text("price per kg 3.50 for 500 g", "en")
        self.assertIn("7.00 per kg", t)
        self.assertNotIn("€", t)
        self.assertNotIn("€", self.text("prix au kilo 3,50 pour 500 g"))
        self.assertIn("7.00 €/kg", self.text("prix au kilo 3,50 € pour 500 g"))

    def test_probability(self):
        self.assertIn("2/27", self.text("probability of at least 2 sixes with 3 dice", "en"))
        self.assertIn("11/16", self.text("probabilité d'obtenir au moins 2 garçons sur 4 enfants"))
        self.assertIn("11/16", self.text("probability of at least 2 boys in 4 children", "en"))
        self.assertIn("6/4165", self.text("probability of a full house", "en"))
        self.assertIn("3/216580", self.text("probabilité d'une quinte flush"))
        self.assertIn("5/14", self.text("tirage sans remise 2 boules rouges parmi 5 rouges et 3 noires"))
        self.assertIn("P(heads) = P(tails) = 1/2", self.text("flip a coin", "en"))
        self.assertIn("ne tire pas au hasard", self.text("tirer à pile ou face"))
        self.assertIn("3333/4", self.text("générer un nombre aléatoire entre 1 et 100"))

    def test_statistics(self):
        self.assertIn("p ≈ 0.02131", self.text("test t de 5, 6, 7 contre 8, 9, 10"))
        self.assertIn("p ≈ 0.3173", self.text("test de proportion 55 sur 100 contre 0,5"))
        self.assertIn("0.0357288", self.text("p-valeur z = 2,1"))
        self.assertIn("2.2281389", self.text("loi de Student 10 ddl quantile 0,975"))
        self.assertIn("2.2281389", self.text("t distribution 10 df quantile 0.975", "en"))
        self.assertIn("n = 1068", self.text("taille d'échantillon marge 3 %, confiance 95 %"))
        self.assertIn("n = 1068", self.text("sample size margin 3% confidence 95%", "en"))
        self.assertIn("3 : 3 (42.86 %)", self.text("histogramme de 1, 2, 2, 3, 3, 3, 4"))
        self.assertIn("y = x + 1", self.text("droite de Mayer (1, 2), (2, 3), (3, 5), (4, 4)"))
        self.assertIn("droite de Mayer (1, 2)", answer("droite de Mayer", "fr")["error"])
        self.assertIn("y = x + 3/2", self.text("least squares fit (0,1), (1,3), (2,4), (3,4)", "en"))

    def test_passwords_and_salaries(self):
        self.assertIn("94^8 = 6095689385410816", self.text("mot de passe 8 caractères combinaisons"))
        self.assertIn("78.66 bits", self.text("entropie d'un mot de passe de 12 caractères"))
        self.assertIn("26^8 = 208827064576", self.text("number of 8 character passwords with lowercase letters", "en"))
        self.assertIn("30\u202f000 €", self.text("salaire annuel 2500 € par mois"))
        self.assertIn("13,19 € / h", self.text("salaire horaire 2000 € par mois 35 h"))
        self.assertIn("2\u202f275,05 €", self.text("taux horaire 15 € 151,67 heures"))

    def test_finance_and_prices(self):
        self.assertIn("10.29", self.text("doubler son capital à 7 %"))
        self.assertIn("72.00 / 69.66", self.text("règle de 72"))
        self.assertIn("21.9 %", self.text("inflation 2 % pendant 10 ans"))
        self.assertIn("= 3.5 %", self.text("rendement 5 % net de 30 % d'impôt"))
        self.assertIn("400 unités", self.text("seuil de rentabilité coûts fixes 10000, marge 25 €"))
        t = self.text("marge 30 % prix de revient 70 €")
        self.assertIn("91,00 €", t)
        self.assertIn("100,00 €", t)
        self.assertIn("-20 %", self.text("coefficient multiplicateur 1,25"))
        self.assertIn("12.6825 %", self.text("taux annuel équivalent à 1 % par mois"))
        self.assertIn("92,00 EUR", self.text("conversion 100 USD en EUR taux 0,92"))
        self.assertIn("L'offre 2", self.text("lequel est moins cher 1,2 € les 250 g ou 4 € le kg"))
        self.assertIn("+50 %", self.text("taux de croissance de 100 à 150"))

    def test_not_taken(self):
        """Neighbouring queries keep their answers."""
        self.assertIn("P(S = 12) = 1/36", self.text("somme de deux dés"))
        self.assertIn("3/8", self.text("probabilité d'avoir 2 garçons sur 4 enfants"))
        self.assertIn("P(X = 5)", self.text("pile ou face 10 fois"))
        self.assertIn("x = 2", self.text("2x + 1 = 5"))
        self.assertIn("2\u202f500 €", self.text("2500 € par mois en annuel"))
        self.assertIn("250 unités", self.text("seuil de rentabilité coûts fixes 5000 €, prix 50 €, coût variable 30 €"))


class Round27SciencesEverydayTests(unittest.TestCase):
    """Round 27 (C): tiny unit conversions, radio wavelengths, average speeds, element facts, dates and calendars, screens,
    text and verbs."""

    def text(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] for it in p["items"])

    def primary(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return " | ".join(it.get("text", "") for p in out["pods"] if p.get("primary") for it in p["items"])

    def test_units_and_physics(self):
        self.assertIn("1.602176634 × 10^-19 J", self.primary("1 eV en joules"))
        self.assertIn("1.602176634 × 10^-19 J", self.primary("1 eV in J", "en"))
        self.assertIn("1 × 10^-9 s", self.primary("1 ns en s"))
        self.assertIn("≈ 2.246943267 × 10^25 eV", self.primary("1 kWh en eV"))
        self.assertIn("9460730472580800 m", self.primary("1 année-lumière en m"))
        self.assertIn("1.852 km", self.primary("1 mile nautique en km"))
        self.assertIn("2.99792 m", self.primary("longueur d'onde de 100 MHz"))
        self.assertIn("0.124914 m", self.primary("wavelength of 2.4 GHz", "en"))
        self.assertIn("0.772727 m", self.primary("longueur d'onde de 440 Hz"))
        self.assertIn("100 km/h", self.primary("vitesse moyenne 150 km en 1 h 30"))
        self.assertIn("75 mph", self.primary("average speed 150 miles in 2 hours", "en"))
        self.assertIn("36 km/h", self.primary("vitesse en km/h pour 100 m en 10 s"))
        self.assertIn("10 m/s", self.primary("vitesse moyenne 100 m en 10 s"))
        self.assertIn("15 cm", self.primary("lentille f = 10 cm objet à 30 cm"))
        self.assertIn("0.000125 J", self.primary("condensateur 10 µF sous 5 V énergie"))
        self.assertIn("6000 Wh", self.primary("consommation d'un appareil 2000 W pendant 3 h"))
        self.assertIn("25.00 €", self.primary("coût de 100 kWh à 0,25 €/kWh"))
        self.assertIn("334880 J", self.primary("chaleur pour chauffer 1 L d'eau de 20 à 100 °C"))
        self.assertIn("334880 J", self.primary("energy to heat 1 L of water from 20 to 100 °C", "en"))
        self.assertIn("1.22637 × 10^-10 m", self.primary("longueur d'onde de de Broglie d'un électron à 100 eV"))
        self.assertIn("13.787 ± 0.020 billion years", self.primary("age of the universe", "en"))

    def test_chemistry(self):
        self.assertIn("C2H6O", self.primary("formule brute de l'éthanol"))
        self.assertIn("44.8279 L", self.primary("volume de 2 mol de gaz à TPN"))
        self.assertIn("χ = 3.98", self.primary("électronégativité du fluor"))
        self.assertIn("C-14", self.primary("isotopes du carbone"))
        self.assertIn("Au", self.primary("symbole chimique de l'or"))
        self.assertIn("CH4 + 2 O2 → CO2 + 2 H2O", self.text("réaction de combustion du méthane"))
        self.assertIn("χ = 3.44", self.text("propriétés de l'oxygène"))
        self.assertIn("Og", self.primary("tableau périodique"))

    def test_dates_and_times(self):
        self.assertIn("vendredi 1er janvier 2027", self.primary("1er janvier 2027"))
        self.assertIn("mercredi 12 juin 1985", self.primary("jour de la semaine de ma naissance 12 juin 1985"))
        self.assertIn("ans", self.primary("quel âge a une personne née le 3 mai 1990"))
        self.assertIn("23 h 40", self.primary("minuit moins 20 minutes"))
        self.assertIn("3 h 30 min", self.primary("3,5 heures en heures minutes"))
        self.assertIn("Tokyo", self.text("décalage horaire Paris Tokyo"))
        self.assertIn("Tokyo", self.text("time difference Paris Tokyo", "en"))
        self.assertIn("JD = 2451544.5", self.primary("date julienne du 1er janvier 2000"))
        self.assertIn("JD = 2451545.0", self.primary("Julian date of January 1 2000 at 12:00", "en"))
        self.assertIn("du lundi 8 mars 2027 au dimanche 14 mars 2027", self.primary("semaine 10 de 2027"))
        self.assertIn("semaine 11 de 2027", self.text("semaine numéro du 15 mars 2027"))
        self.assertIn("22  23  24  25  26  27  28", self.primary("calendrier de février 2027"))
        self.assertFalse(answer("semaine 10 de 2027", "fr").get("volatile"))
        self.assertFalse(answer("calendrier de février 2027", "fr").get("volatile"))
        self.assertFalse(answer("date julienne du 1er janvier 2000", "fr").get("volatile"))
        self.assertTrue(answer("calendrier de mars", "fr").get("volatile"))

    def test_home_screens_text(self):
        self.assertIn("2.1–2.5 L", self.text("litres d'eau par jour 70 kg"))
        self.assertIn("20 m²", self.primary("surface d'une pièce 4 m x 5 m"))
        self.assertIn("→ 62", self.primary("carrelage 20 m² dalles de 60 x 60"))
        self.assertIn("largeur : 121,8 cm", self.primary("diagonale d'un écran 16/9 de 55 pouces"))
        self.assertIn("width: 121.8 cm", self.primary("55 inch 16:9 screen width", "en"))
        self.assertIn("2\u202f073\u202f600", self.primary("résolution 1920x1080 nombre de pixels"))
        self.assertIn("438,6 ppp", self.primary("ppp d'un écran 6 pouces 1080x2400"))
        self.assertIn("SOS", self.text("traduire ... --- ... du morse"))
        self.assertEqual("2", self.primary("compter les occurrences de a dans banane"))
        self.assertIn("4", self.primary("how many s in mississippi", "en"))
        self.assertIn("7", self.primary("lettres de bonjour"))
        self.assertIn("nous finîmes", self.primary("conjugaison de finir au passé simple"))
        self.assertIn("ils/elles vinrent", self.primary("passé simple de venir"))
        self.assertIn("went", self.primary("conjugate to go", "en"))
        self.assertIn("stopped", self.primary("conjugate to stop", "en"))
        self.assertIn("je finis", self.text("conjugate finir", "en"))

    def test_hints(self):
        for q, lang, word in (("taille de pantalon", "fr", "taille 40 fr en us"), ("VO2max", "fr", "test de Cooper"),
                              ("pants size", "en", "size 40 fr to us")):
            self.assertIn(word, answer(q, lang).get("error", ""))

    def test_not_taken(self):
        """Unrelated queries keep their handlers."""
        self.assertIn("17 h 15", self.text("14 h 30 + 2 h 45"))
        self.assertIn("2219.9", self.text("heat of combustion of propane", "en"))
        self.assertIn("51.3", self.text("test de Cooper 2800 m"))
        self.assertIn("210 min", self.primary("3.5 heures en minutes"))
        self.assertIn("0.44", self.text("440 Hz en kHz"))
        self.assertIn("100 an", self.primary("1 siècle en ans"))
        self.assertIn("Z = 26", self.text("fiche du fer"))
        self.assertIn("C2H6O", self.text("masse molaire de l'éthanol"))
        self.assertIn("4 L", self.text("peinture pour 20 m²"))


class SlowQueriesTests(unittest.TestCase):
    """Second pass on slow queries: answers that ran out of time (or close to it), with values checked independently.
    Times are measured by the stress list, not here: a loaded machine makes any time assertion flaky."""

    def pods(self, q, lang="fr"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return {p["title"]: " | ".join(i.get("text", "") for i in p["items"]) for p in out["pods"]}, out

    def test_integer_matrix_power(self):
        p, _ = self.pods("[[1,1],[1,0]]^100")            # Fibonacci: F(101), F(100), F(99)
        self.assertEqual(p["Résultat"], "[[573147844013817084101, 354224848179261915075], "
                                        "[354224848179261915075, 218922995834555169026]]")
        p, _ = self.pods("[[1,2],[3,4]]^1000000")        # no √33: exact integers, too long, described
        self.assertIn("× 10^730158", p["Résultat"])
        self.assertNotIn("sqrt", p["Résultat"])
        self.assertEqual(p["Déterminant"], "(-2)^1000000")

    def test_letter_matrices(self):
        p, _ = self.pods("inverse de [[a,b,c,d],[e,f,g,h],[i,j,k,l],[m,n,o,p]]")
        self.assertIn("Inverse", p)
        p, _ = self.pods("déterminant de [[a,b,c,d,e],[f,g,h,i,j],[k,l,m,n,o],[p,q,r,s,t],[u,v,w,x,y]]")
        self.assertIn("a*g*m*s*y", p["Déterminant"])

    def test_high_order_series(self):
        # rs_series (orders are capped at 30): the x^30 coefficient of exp(sin(x)), checked against mpmath's numerical
        # Taylor coefficients, and the x^29 one of tan(x) = 2^30 (2^30 − 1) |B_30| / 30!
        import mpmath
        p, _ = self.pods("taylor series of exp(sin(x)) at 0 order 30", "en")
        c30 = re.search(r"([-\d]+)\*x\^30/(\d+)", p["Series expansion"])
        mpmath.mp.dps = 40
        self.assertAlmostEqual(int(c30.group(1)) / int(c30.group(2)) / float(mpmath.taylor(lambda u: mpmath.exp(mpmath.sin(u)), 0, 30)[30]), 1, places=8)
        mpmath.mp.dps = 15
        coeff = 2 ** 30 * (2 ** 30 - 1) * abs(sp.bernoulli(30)) / sp.factorial(30)
        p, _ = self.pods("DL à l'ordre 30 en 0 de tan(x)")
        self.assertIn(f"{sp.numer(coeff)}*x^29/{sp.denom(coeff)}", p["Développement en série"])

    def test_inverse_laplace_by_residues(self):
        p, _ = self.pods("transformée de Laplace inverse de 1/(s^7 + s + 1)")
        self.assertIn("r^7 + r + 1 = 0", p["Résultat"])
        s, t = sp.symbols("s t")       # f(1) = Σ e^r / P'(r) ≈ 0.00138889 (mpmath's Talbot inversion agrees)
        P = sp.Poly(s ** 7 + s + 1, s)
        approx = parse_math(p["Résultat"].split("≈ ")[1])
        self.assertAlmostEqual(float(approx.subs(t, 1)), 0.0013888866, places=5)
        self.assertAlmostEqual(complex(sum(sp.exp(z) / P.diff(s).eval(z) for z in P.nroots(n=20))).real,
                               0.0013888866, places=9)

    def test_primes_below_ten_million(self):
        p, _ = self.pods("nombres premiers entre 1 et 10000000")
        self.assertIn("664579 nombres premiers.", p["Résultat"])
        p, _ = self.pods("nombres premiers entre 100 et 200")
        self.assertIn("21 nombres premiers.", p["Résultat"])


class Round28Tests(unittest.TestCase):
    """Round 28: English phrasings found in the docs review, covariance of paired data, Chebyshev from the mean and the
    standard deviation; values checked by hand."""

    def pods(self, q, lang="en"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return {p["title"]: " | ".join(i.get("text", "") for i in p["items"]) for p in out["pods"]}

    def test_english_phrasings(self):
        self.assertIn("6 h 15", self.pods("3 h 20 min + 2 h 55 min")["Result"])
        self.assertIn("3*cos(x)/4 + cos(3*x)/4", " ".join(self.pods("power-reduce cos(x)^3").values()))
        self.assertIn("36,000", self.pods("3000 per month annually")["Amount per year"])
        self.assertIn("25.00", self.pods("cost of 100 kWh at $0.25 per kWh")["Cost"])
        self.assertIn("4 pages", " ".join(self.pods("how many pages is 2000 words").values()))
        self.assertIn("very high", " ".join(self.pods("what does a UV index of 8 mean").values()))
        self.assertIn("n ≥ 44", self.pods("for which n is 0.9^n < 0.01")["Integer values"])
        self.assertIn("det A = -(m - 1)*(m + 1)", " ".join(self.pods("solve x + m y = 1, m x + y = 1 for each value of m").values()))

    def test_carbon_14_in_english(self):
        p = self.pods("what fraction of carbon-14 remains after 1000 years")
        self.assertEqual(p["Input interpretation"], "radioactive decay (carbon 14)")      # was « carbone 14 »
        self.assertIn("88.6062", p["Remaining fraction"])                                  # (1/2)^(1000/5730)

    def test_covariance(self):
        # x̄ = 2, ȳ = 11/3, Σ (xᵢ − x̄)(yᵢ − ȳ) = 5/3 + 0 + 4/3 = 3: 3/3 = 1 and 3/2
        for q, lang, title in (("covariance of (1, 2), (2, 4), (3, 5)", "en", "Covariance"),
                               ("covariance de (1, 2), (2, 4), (3, 5)", "fr", "Covariance")):
            self.assertEqual(self.pods(q, lang)[title], "cov(x, y) = 1 | s_xy = 3/2")

    def test_chebyshev_from_mean_and_standard_deviation(self):
        p = self.pods("Chebyshev's inequality with mean 50 and standard deviation 5, P(|X - 50| >= 10)")
        self.assertIn("≤ V(X)/a² = 1/4", p["Result"])          # 25 / 10²
        p = self.pods("inégalité de Bienaymé-Tchebychev moyenne 50 écart-type 5 a = 10", "fr")
        self.assertIn("1/4", p["Résultat"])


class Round29Tests(unittest.TestCase):
    """Round 29: series beyond order 30, the (x − a)^30 term, English percent signs, decay of a named isotope, multiple
    angles; values checked by hand."""

    def pods(self, q, lang="en"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return {p["title"]: " | ".join(i.get("text", "") for i in p["items"]) for p in out["pods"]}

    def test_series_order_limit(self):
        p = self.pods("taylor series of exp(sin(x)) at 0 order 40")          # rs_series: no limit below 60
        self.assertTrue(p["Series expansion"].endswith("+ O(x^41)"))
        self.assertNotIn("Note", p)
        p = self.pods("series of sqrt(1+x) at 0 order 40")                   # series() only: order 30, and it says so
        self.assertEqual(p["Note"], "Order limited to 30 (instead of 40).")

    def test_tiny_coefficient_kept(self):
        p = self.pods("series of exp(x) at 1 order 30")                      # e/30! ≈ 10⁻³² was rounded to 0
        self.assertIn("e/265252859812191058636308480000000*(x - 1)^30", p["Series expansion"])

    def test_english_percent(self):
        self.assertIn("88.6062%", self.pods("what fraction of carbon-14 remains after 1000 years")["Remaining fraction"])
        self.assertIn("88.6062 %", self.pods("fraction de carbone 14 restante après 1000 ans", "fr")["Fraction restante"])

    def test_named_isotope_remaining(self):
        self.assertIn("25.0866%", self.pods("iodine 131 remaining after 16 days")["Remaining fraction"])   # (1/2)^(16/8.02)

    def test_multiple_angles(self):
        self.assertIn("-cos(2*x)/2 + cos(4*x)/8 + 3/8", " ".join(self.pods("express sin(x)^4 in terms of multiple angles").values()))



class LatexInputTests(unittest.TestCase):
    r"""Formulas typed in LaTeX (reported: \prod_{n =1}^{\infty} (n-1)/n, « Unsupported characters »), and the plain
    wordings of sums and products that failed with them."""

    def pods(self, q, lang="en"):
        out = answer(q, lang)
        self.assertFalse(out.get("error"), f"{q}: {out.get('error')}")
        return {p["title"]: " | ".join(i.get("text", "") for i in p["items"]) for p in out["pods"]}

    def test_reported_product(self):
        for q in (r"\prod_{n =1}^{\infty} (n-1)/n", r"\prod_{n=1}^\infty \frac{n-1}{n}", r"$\prod\limits^{\infty}_{n=1} \frac{n-1}{n}$",
                  "product (n-1)/n from n=1 to infinity", "prod_{n=1}^{infinity} (n-1)/n"):
            self.assertTrue(self.pods(q)["Result"].endswith("(n - 1)/n = 0"), q)      # the first factor is 0

    def test_answers(self):
        for q, title, end in (
                (r"\prod_{n=2}^{\infty} \left(1 - \frac{1}{n^2}\right)", "Result", "= 1/2"),
                (r"\sum_{n \geq 0} \frac{x^n}{n!}", "Result", "= exp(x)"),
                (r"\int_0^{\frac{\pi}{2}} \sin^2 x \,\mathrm{d}x", "Result", "= pi/4 ≈ 0.785398163397"),
                (r"\int \frac{dx}{1+x^2}", "Result", "= atan(x) + C"),
                (r"\int_0^1 \int_0^x xy \, dy \, dx", "Result", "= 1/8"),             # the inner bounds go with the first differential
                (r"\lim_{x \to 0^+} \frac{1}{x}", "Limit", "= oo"),
                (r"\lim_{n \to +\infty} \left(1+\frac{1}{n}\right)^n", "Limit", "= e ≈ 2.71828182846"),
                (r"\frac{\partial}{\partial x} (x^2 y)", "Derivative", "= 2*x*y"),
                (r"\frac{d^2y}{dx^2} + y = 0", "General solution", "C1*sin(x) + C2*cos(x)"),
                (r"\frac12 + \frac13", "Result", "5/6"), (r"\sqrt[3]{27}", "Result", "3"), (r"\log_2 8", "Result", "3"),
                (r"\sin^{-1}(1)", "Result", "pi/2"), (r"\sin 30^\circ", "Result", "1/2"), (r"\binom{5}{2}", "Result", "10"),
                (r"\begin{vmatrix}1&2\\3&4\end{vmatrix}", "Determinant", "-2"),
                (r"\begin{cases} x + y = 3 \\ x - y = 1 \end{cases}", "Solutions", "x = 2, y = 1"),
                (r"3x \equiv 2 \pmod{7}", "Solutions", "x ≡ 3 (mod 7)"),
                (r"\{1,2,3\} \cup \{3,4\}", "Result", "{1, 2, 3, 4}"),
                ("sum of k^2 from k=1 to n", "Result", "= n*(2*n^2 + 3*n + 1)/6")):
            self.assertTrue(self.pods(q)[title].endswith(end), (q, self.pods(q)[title]))
        self.assertIn("x = 8", self.pods(r"résoudre \sqrt{x+1} = 3", "fr")["Solutions"])
        self.assertIn("n*(2*n^2 + 3*n + 1)/6", self.pods("somme de k^2 de k=1 à n", "fr")["Résultat"])

    def test_left_alone(self):
        from symbolic.latex_input import from_latex
        for q in (r"ℝ \ {0}", "u_{n+1} = 2u_n + 1, u_0 = 1", "x^2 sin x", "15% tip on $62", "{1,2} ∪ {3}"):
            self.assertEqual(from_latex(q), q)

    def test_errors(self):
        for q, message in ((r"\frac{\foo}{2}", r"Unsupported LaTeX command: “\foo”."), (r"\frac{1}{2", "Unbalanced LaTeX braces."),
                           (r"\left(1+\pi", r"“\left” without “\right” in the LaTeX formula."), (r"\sqrt" * 190, "Expression too complex."),
                           (r"\pi" + "{" * 900, "Expression too complex.")):
            self.assertEqual(answer(q, "en")["error"], message)
        for q in (r"\pi.__class__", r"\text{__import__}(1) + \pi", r"\operatorname{eval}(\pi)", r"\mathrm{x}.real + \pi"):
            self.assertTrue(answer(q, "en").get("error"), q)


if __name__ == "__main__":
    unittest.main()
