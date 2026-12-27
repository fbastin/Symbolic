"""Checks of the translations.

Static: every T("...") of the package has an English entry with the same placeholders, no
catalogue entry is unused, and two catalogues never give one French text different translations.
Dynamic: the English answers to a set of queries and to every English example of the interface contain no French,
anywhere in the JSON (titles, items and their plain text, steps, plot labels, errors); formulas, proper names
and place names are set aside. The French answers to the same queries and to every French example contain no
English, nor English punctuation."""

import ast
import importlib
import multiprocessing
import os
import pathlib
import pkgutil
import re
import unittest
import warnings

from symbolic import i18n, locales
from symbolic.engine import answer

ROOT = pathlib.Path(__file__).resolve().parent.parent / "symbolic"
PLACEHOLDER = re.compile(r"%\((\w+)\)s")


def t_calls():
    """(file, line, first argument node) of every call to T()."""
    for path in sorted(ROOT.rglob("*.py")):
        if "locales" in path.parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(), str(path))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "T":
                yield path.relative_to(ROOT.parent), node.lineno, node.args[0] if node.args else None


class CatalogueTests(unittest.TestCase):
    def test_every_text_is_translated(self):
        en = i18n.catalogue("en")
        problems = []
        for path, line, arg in t_calls():
            where = f"{path}:{line}"
            if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                problems.append(f"{where}: T() needs a string literal (no f-string, no variable)")
                continue
            fr = arg.value
            if fr not in en:
                problems.append(f"{where}: no English for {fr!r}")
            elif set(PLACEHOLDER.findall(fr)) != set(PLACEHOLDER.findall(en[fr])):
                problems.append(f"{where}: placeholders differ in {fr!r}")
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_no_unused_entry(self):
        used = {arg.value for _, _, arg in t_calls() if isinstance(arg, ast.Constant)}
        unused = sorted(set(i18n.catalogue("en")) - used)
        self.assertEqual(unused, [], "\n" + "\n".join(map(repr, unused)))

    def test_catalogues_agree(self):
        seen, clashes = {}, []
        for mod in pkgutil.iter_modules(locales.__path__):
            if not mod.name.startswith("en_"):
                continue
            for fr, en in importlib.import_module(f"symbolic.locales.{mod.name}").EN.items():
                if fr in seen and seen[fr][1] != en:
                    clashes.append(f"{fr!r}: {seen[fr][0]} → {seen[fr][1]!r}, {mod.name} → {en!r}")
                seen.setdefault(fr, (mod.name, en))
        self.assertEqual(clashes, [], "\n" + "\n".join(clashes))

    def test_switch(self):
        with i18n.using("en"):
            self.assertEqual(i18n.T("D'où :"), "Hence:")
        self.assertEqual(i18n.T("D'où :"), "D'où :")


# Signs of French: accented letters, French function words, elisions (l'équation, d'où, qu'il), a space before a colon.
FRENCH = re.compile(r"[éèàçêùôûîâëïœÉÈÀÇ]|\b(?:le|la|les|des|du|de|et|une|pour|avec|est|sont|dans|donc|soit|où|ou|"
                    r"sur|par|aux|qui|que|pas|sans|cette|ces|chaque|selon|entre|puis|alors|racine|dérivée|"
                    r"équation|fonction|valeur|nombre|solutions?\s+réelles?)\b|\b(?:[cdjlmnst]|qu)['’][a-zà-ÿ]|"
                    r"\b[^\W\d_]{2,}[ \u00a0]:(?:\s|$)", re.I)      # « Indicateur : », French spacing before a colon
# What English keeps as it is: proper names, Latin.
ALLOWED = re.compile(r"\bet al\.|\b[lL]['’]H[oô]pital|\bH[oô]pital|\bB[ée]zout|\bd['’]Alembert|\bde (?:Moivre|Morgan|Broglie)\b"
                     r"|\bD['’]Hondt\b|\bSainte-Lagu[eë]\b|\b[Mm]is[èe]re\b"
                     r"|\bdu(?=\s*(?:$|[=+\-,;)]))")     # the differential du (∫ … du = …), never the article before a noun
# Signs of English: function words and common mathematical words that French does not share ...
ENGLISH = re.compile(r"\b(?:the|of|and|with|is|are|not|which|from|this|that|these|when|where|into|then|thus|using|has|"
                     r"have|should|would|could|cannot|its|between|each|over|let|we|input|real|number|value|equation|"
                     r"function|roots?|steps?|derivative|integral|answer|result|failed|error|invalid|expected|unknown|"
                     r"undefined|true|false|no\s+solutions?)\b", re.I)
# ... and English punctuation: a colon or a semicolon glued to what comes before (French puts a space before both).
ENGLISH_PUNCT = re.compile(r"[^\s:;]:(?:\s|$)|[^\s;];(?:\s|$)")
# What French keeps as it is: licences, the input quoted back « … », a continued fraction [a0; a1, a2].
ALLOWED_FR = re.compile(r"\bCC BY(?:-SA)?\b|«[^»]*»|\[-?\d+;")
# The titles of the sources (« d'après Riley (2005) ; HMD (2025) ») stay in their language, but not their punctuation.
CITATION = re.compile(r"d['’]après .*", re.S)
QUERIES = [
    "derivative of x^2 sin x step by step", "integrate x^2 e^x step by step", "integrate sin(x)^2 from 0 to pi",
    "integrate 1/(x^2+4x+8)", "integrate (x+1)/(x^3-x)", "integrate x/sqrt(1-x^2) step by step",
    "limit of (x^2 - 1)/(x - 1) as x -> 1 step by step", "limit of sin(x)/x as x -> 0",
    "taylor series of tan x to order 7", "series of exp(x) at 0 order 4", "sum of 1/n^2 for n from 1 to oo",
    "solve x^2 - 5x + 6 = 0 step by step", "solve x^4 - 5x^2 + 4 = 0", "solve sqrt(x + 7) = x - 5",
    "solve 2x + 3 = 7", "solve |x - 1| = 3", "x^2 - 3x < 4", "x + 2y = 5, 3x - y = 1",
    "x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2", "factor x^4 - 1", "x^3 - 3x", "cos(x) = x",
    "inverse [[1,2,3],[0,1,4],[5,6,0]]", "det [[1,2],[3,4]]", "eigenvalues {{4,1},{2,3}}",
    "1984", "is 97 prime", "gcd(84, 120)", "22/7", "e^(i pi/3)", "pi to 30 digits", "2, 3, 5, 7",
    "10 km to miles", "72 °F to C", "speed of light", "1 GB to MB", "y'' + y = 0", "y' = y, y(0) = 1",
    "1/0", "", "integrate", "garbage ?? query", "1 kg to m",
    "17^100 mod 13", "modular inverse of 4 mod 8", "x^2 ≡ 3 (mod 7)", "x^3 ≡ 2", "3x + 5y = 1 in integers",
    "2x + 4y = 1 in integers", "u(n+1) = u(n)^2 + 1, u(0) = 1", "u(n+1) = 2u(n) + 1", "hello x",
    "dot product of (1,2,3) and (4,5,6)", "cross product of (1,2,3) and (4,5,6)", "norm of (3,4)",
    "cross product of (1,2,3,4) and (1,0,0,0)", "statistics of 2, 4, 4, 4, 5, 5, 7, 9", "mode of 1, 2, 3",
    "mean of 1.5, 2.5, 10", "P(X = 3) for X ~ B(10, 0.5)", "P(X < 1.96) for X ~ N(0, 1)", "X ~ B(10, 2)",
    "poisson distribution with lambda = 3, P(X >= 2)", "10 choose 3", "permutations of 5", "anagrams of banana",
    "laplace transform of t^2", "inverse laplace transform of 1/(s^2+1)", "fourier transform of 1/(1+x^2)",
    "inverse fourier transform of exp(-k^2)", "tangent line to x^2 at x = 1", "tangent line to sqrt(x) at x = 0",
    "inflection points of sin(x)", "inflection points of x^4", "asymptotes of (x^2+1)/(x-1)", "asymptotes of x^2",
    "domain of 1/(x^2-1)", "range of x^2 + 1", "arc length of x^2 from 0 to 1", "divide x^3 - 2x + 1 by x - 1",
    "divide 17 by 5", "complete the square x^2 + 6x + 5", "inverse function of x^2", "parametric plot (cos t, sin 2t)",
    "polar plot r = 1 + cos(theta)", "LU decomposition of [[1,2],[3,4]]", "SVD of [[3,0],[4,5]]",
    "jordan form of [[1,1],[0,1]]", "primes between 10 and 50", "primes between 24 and 28", "cube root of 27",
    "15% of 80", "sin(x) = 1/2", "polar form of 1 - i", "argument of x", "divide 7.5 by 2",
    "gradient of x^2 y at (1, 2)", "hessian of x^3 + x y^2", "critical points of x^3 - 3x + y^2",
    "curl of (y, -x, 0)", "implicit derivative of x^2 + y^2 = 25", "double integral of x y dx dy, x from 0 to 1, y from 0 to 2",
    "limit of x y/(x^2+y^2) as (x,y) -> (0,0)", "limit of x^2 y/(x^2+y^2) as (x,y) -> (0,0)",
    "fourier series of x on [-pi, pi]", "integrate 1/x from 1 to 2 numerically", "y' = sin(x y), y(0) = 1 numerically from 0 to 5",
    "y' = y^2, y(0) = 1 numerically from 0 to 2", "x' = y, y' = -x", "x' = y, y' = -sin(x), x(0) = 1, y(0) = 0",
    "plot x^2 - y^2 in 3D", "plot x^2 in 3D", "truth table of p and (q or not r)", "is p or not p a tautology",
    "[0, 2] ∩ [1, 3]", "power set of {1, 2}", "{1, 2} ⊂ {1, 2, 3}", "solve sin x = 0 on [0, 2pi]",
    "solve x^2 = -1 on [0, 1]", "linear regression of (1, 2), (2, 4), (3, 5)", "exponential fit (0, 2), (1, 5.4), (2, 14.8)",
    "probability of rolling 7 with two dice", "at least one six in 4 rolls", "convert 255 to base 16", "0.1666...",
    "0.999...", "sqrt(8) simplified", "how many seconds in a year", "5 ft 10 in to cm", "proton mass",
    "energy of a 500 nm photon", "volume of a sphere of radius 2 cm", "area of a circle", "100 days from now",
    "what day of the week was July 4, 1776", "days between 2026-01-01 and 2026-12-25",
    # percentages, rounding, numerals, finance, chemistry
    "15% tip on 80", "increase 50 by 20%", "percent change from 40 to 50", "round 3.14159 to 2 decimals",
    "round 1234.5678 to the nearest hundred", "MMXXVI", "0.75 to fraction", "1/7 to decimal", "pi to 20 decimal places",
    "hello", "compound interest 1000 at 5% for 10 years", "continuous compounding 1000 at 5% for 10 years",
    "monthly payment on a 200000 loan at 3% for 30 years", "present value of 1000 in 5 years at 4%",
    "molar mass of NaCl", "molar mass of CuSO4·5H2O", "molar mass of uranium", "balance KMnO4 + HCl -> KCl + MnCl2 + H2O + Cl2",
    "2 mol of H2O in grams", "90 degrees to radians", "pi/3 rad to degrees", "speed of sound", "earth moon distance",
    # calculus and algebra added later
    "maximum of x e^(-x)", "minimize x^2 + y^2 subject to x + y = 1", "area between x^2 and x from 0 to 1",
    "volume of revolution of sqrt(x) from 0 to 4", "average value of sin(x) on [0, pi]", "equivalent of sin(x) - x at 0",
    "does sum 1/n^2 converge", "does the series (-1)^n/n converge", "radius of convergence of sum x^n/n",
    "nth derivative of x e^x", "table of variations of x^3 - 3x", "newton's method for x^3 - 2 = 0",
    "integral of x^2 from 0 to 1 by simpson's rule", "discriminant of x^2 + x + 1", "simplify (x^3 - 8)/(x - 2)",
    "linearize cos(x)^3", "expand (x+1)^3 step by step", "factor x^2 - 5x + 6 step by step", "factor x^3 - 6x^2 + 11x - 6",
    # geometry, matrices, complex numbers, statistics, plots
    "distance from (1,2) to (4,6)", "distance from (0,0) to the line 3x + 4y = 10", "midpoint of (1,2) and (3,8)",
    "line through (1,2) and (3,4)", "area of the triangle (0,0), (4,0), (0,3)", "circle through (0,0), (1,0), (0,1)",
    "intersection of y = 2x + 1 and y = -x + 4", "hypotenuse of a right triangle with legs 3 and 4",
    "solve [[1,2],[3,4]] X = [5,6]", "projection of (1,2) onto (1,0)", "identity matrix 3", "real part of (1+2i)/(3-i)",
    "cube roots of 1", "quartiles of 1, 2, 3, 4, 5, 6, 7, 8, 100", "probability of 2 heads in 3 coin flips",
    "95% confidence interval mean 10 sd 2 n 25", "covariance of (1,2,3) and (2,4,7)", "number of ways to choose 3 from 10",
    "vector field (y, -x)", "slope field y' = x - y", "plot the parametric surface (cos u sin v, sin u sin v, cos v)",
    # fifth round: definitions, numbers, physics, geometry, dates, matrices, statistics
    "f(x) = x^2 + 1, f(3)", "f(x) = x^3 - 2x, f'(2)", "composition of f(x) = x^2 and g(x) = x + 1", "sum of the first 100 integers",
    "area under x^2 from 0 to 2", "log(1000)", "log base 2 of 64", "solve |x - 2| = 3", "solve sin(x) > 1/2 on [0, 2pi]",
    "factorial of 20", "number of digits of 2^1000", "sum of the digits of 2^100", "first 10 primes", "15th fibonacci number",
    "is 28 a perfect number", "0.000345 in scientific notation", "weighted mean of 12, 15 with weights 2, 3", "pascal's triangle 5",
    "golden ratio", "euler mascheroni constant", "1234 in words", "capital of Canada",
    "kinetic energy of a 2 kg mass at 3 m/s", "weight of 70 kg on the moon", "period of a pendulum of 1 m", "free fall from 20 m",
    "ohm's law U = 12 V and R = 4 ohms", "E = mc^2 for 1 g", "force to accelerate 10 kg at 2 m/s^2", "absolute zero",
    "time to travel 100 km at 80 km/h", "average speed of 100 m in 9.58 s", "density of water",
    "area of a triangle with sides 3, 4, 5", "sum of interior angles of a hexagon", "area of a trapezoid with bases 3 and 5 and height 2",
    "slope of the line 2x + 3y = 6", "equation of the circle with center (1,2) and radius 3", "plane through (1,0,0), (0,1,0) and (0,0,1)",
    "line perpendicular to y = 2x + 1 through (1,1)", "perpendicular bisector of (0,0) and (2,2)", "vertex of y = x^2 - 4x + 3",
    "is x^3 an odd function", "concavity of x^3 - 3x", "period of sin(3x)", "write 2 sin(x) + 3 cos(x) as R cos(x - phi)",
    "study the function x e^(-x)", "modulus and argument of 1 + i sqrt(3)",
    "z score of 130 with mean 100 and sd 15", "probability of drawing an ace", "probability of at least 2 sixes in 5 rolls",
    "lottery odds 6 of 49", "frequency table of 1, 2, 2, 3, 3, 3", "range of 3, 8, 1, 9",
    "matrix exponential of [[0,1],[-1,0]]", "is [[1,2],[2,1]] symmetric", "gram schmidt (1,1,0), (1,0,1)",
    "rotation matrix of angle pi/3", "nth power of [[1,1],[0,1]]", "[[1,2],[3,4]] * (1,1)",
    "easter 2027", "is 2028 a leap year", "how old is someone born on March 3, 1990", "how many days in February 2028",
    "week number of March 15, 2027", "time between 8:15 and 17:40", "1 To en Go", "how many ways to arrange the letters of MISSISSIPPI",
    # round 6
    "solve y' + 2y = 4 step by step", "y' + y = x", "y'' - y = e^x", "y'' + 4y = 0, y(0) = 1, y'(0) = 0", "y' = y^2", "y' = x/y, y(0) = 1",
    "-2x + 3 > 7", "(x-1)/(x+2) >= 0", "|x - 1| < 3", "|2x + 1| > 5", "x^2 - 3x + 2 > 0 step by step",
    "sum of 1/2^n for n from 0 to oo", "sum of 1/(n(n+1)) from n = 1 to oo", "sum of k^2 + k for k from 1 to n",
    "solve e^(2x) + e^x - 6 = 0", "solve 4^x - 3*2^x + 2 = 0", "solve ln(x) + ln(x - 1) = ln(6)",
    "arithmetic sequence with first term 2 and common difference 3", "geometric sequence with first term 5 and ratio 1/2",
    "collatz sequence of 27", "is the sequence n/(n+1) increasing", "first terms of a_n = n^2 + 1", "sum of the first 20 terms of 3n - 1",
    "remainder of x^5 + 1 divided by x^2 + 1", "remainder of 2^100 divided by 7", "multiplicity of the root 1 in (x-1)^3 (x+2)",
    "polynomial through (0,1), (1,3), (2,7)", "sum and product of the roots of 2x^2 - 3x + 1", "coefficient of x^3 in (1 + x)^7",
    "degree of x^5 + 3x^2 + 1", "column space of [[1,2],[2,4]]", "null space basis of [[1,1,1],[1,2,3]]",
    "are (1,2,3), (4,5,6), (7,8,9) linearly independent", "rank of the vectors (1,0,1), (0,1,1), (1,1,2)",
    "coordinates of (3,5) in the basis (1,1), (1,-1)", "triple product of (1,0,0), (0,1,0), (0,0,1)", "cofactor matrix of [[1,2],[3,4]]",
    "bayes theorem", "P(A|B) with P(A and B) = 0.2 and P(B) = 0.5", "P(A or B) with P(A) = 0.3, P(B) = 0.4, P(A and B) = 0.1",
    "probability of 2 girls in 3 children", "probability of 2 red balls drawing 2 from 3 red and 5 blue", "birthday problem 23 people",
    "hypergeometric N = 20, K = 5, n = 4, P(X = 2)", "95th percentile of the standard normal", "number of divisors of 360",
    "sum of divisors of 28", "euler totient of 100", "is 2024 divisible by 8", "last digit of 7^2024", "twin primes below 100",
    "bezout coefficients for 240 and 46", "are 15 and 28 coprime", "continued fraction of sqrt(2)", "continued fraction of 355/113",
    "does the integral of 1/x^2 from 1 to oo converge", "riemann sum of x^2 on [0, 1] with 4 rectangles",
    "logarithmic derivative of x^2 e^x", "is sin(x)/x continuous at 0", "is 1/x continuous at 0",
    "intermediate value theorem x^3 + x - 1 on [0, 1]", "left limit of 1/x at 0", "double angle formulas", "unit circle pi/6",
    "pythagorean theorem a = 3, b = 4", "arc length of radius 2 and angle pi/3", "area of a sector of radius 3 and angle 60 degrees",
    "area of an ellipse with semi-axes 3 and 2", "line through (1,2) with slope 3", "angle between the lines y = x and y = 2x",
    "area of the parallelogram spanned by (1,2) and (3,1)", "volume of the tetrahedron (0,0,0), (1,0,0), (0,1,0), (0,0,1)",
    "center and radius of x^2 + y^2 - 4x + 6y = 3", "20% VAT on 150", "pre-tax price of 120 with 20% VAT",
    "if 3 kg cost 12, how much do 5 kg cost", "convert 1h45 to minutes", "20h30 + 5h45", "speed for 15 km in 1h30",
    "mean of 12, 15 and 9 with weights 1, 2, 3", "45 out of 60 as a percentage", "15% off then 10% off",
    "fuel for 450 km at 6 L/100 km", "fourth root of 81",
    # round 7
    "partial fractions of (x + 1)/(x^2 (x - 1))", "complete the square 2x^2 + 3x + 1", "eigenvalues of [[2,0,0],[0,3,4],[0,4,9]]",
    "kernel of [[1,2],[2,4]]", "rank of [[1,2],[2,4]]", "inverse of 7 mod 26", "solve 6x ≡ 4 mod 10", "1/3 + 1/4 + 1/6",
    "y' + y = x y^2", "tangent line to x^3 at x = 1", "extrema of x^3 - 3x", "u(n+2) = 4u(n+1) - 4u(n), u(0) = 1, u(1) = 4",
    "u(n+1) = 2u(n) + 3, u(0) = 1", "laplace transform of e^(-t) cos(2t)", "limit of x^x as x -> 0", "solve 2^(x+1) = 3^x",
    "legendre symbol (3/7)", "jacobi symbol (2/15)", "primitive roots mod 8", "order of 2 mod 7", "quadratic residues mod 11",
    "pell equation x^2 - 3y^2 = 1", "is 12 perfect", "is 28 perfect", "mersenne primes", "partitions of 6", "10th catalan number",
    "bell number 5", "derangements of 5", "stirling number S(5, 2)", "mobius function of 30", "next prime after 1000",
    "number of primes below 1000", "pythagorean triples up to 30", "65 as a sum of two squares", "100 as a sum of two primes",
    "is 153 an armstrong number", "trailing zeros of 100!", "lattice paths in a 5x5 grid", "number of subsets of {1, 2, 3}",
    "multiplication table of 7", "permutation (1 2 3)(2 3)", "sign of the permutation [3, 1, 2]", "complete graph on 5 vertices",
    "resultant of x^2 - 1 and x - 2", "minimal polynomial of sqrt(2) + sqrt(3)", "groebner basis of x^2 + y, x y - 1",
    "solve m x + 2 = 0 for m", "locus |z - 1| = 2", "number of real solutions of x^3 - 3x + 1 = 0", "sign of x^2 - 5x + 6",
    "quadratic form x^2 + 2xy + 3y^2", "is [[2,-1],[-1,2]] positive definite", "is [[0,1],[-1,0]] orthogonal",
    "condition number of [[1,2],[3,4]]", "pseudoinverse of [[1,2],[2,4]]", "cholesky decomposition of [[4,2],[2,3]]",
    "kronecker product of [[1,2],[3,4]] and [[0,1],[1,0]]", "correlation coefficient of (1,2), (2,4), (3,5), (4,4)",
    "real part of (a + b i)^2", "curvature of y = x^2 at 0", "residue of 1/(z^2 + 1) at i", "poles of z/(z - 1)^2",
    "z-transform of 2^n", "convolution of e^t and sin(t)", "fixed point of cos(x)", "euler method y' = y, y(0) = 1, h = 0.1 to 1",
    "bisection x^3 - 2 on [1, 2]", "integral of e^(-x^2 - y^2) over R^2", "tangent plane to z = x^2 + y^2 at (1, 1)",
    "directional derivative of x^2 y at (1, 2) along (3, 4)", "gaussian integral", "closest point to (1, 2) on the line y = x",
    "box of maximum volume from a 12 by 12 square", "minimum of x^x for x > 0", "maximize 3x + 2y subject to x + y <= 4, x + 3y <= 6, x >= 0, y >= 0",
    "chi-square test observed 10, 20, 30 expected 20, 20, 20", "t test of 5.1, 4.9, 5.3, 5.0 against 5",
    "stationary distribution of [[0.9, 0.1], [0.5, 0.5]]", "95% fluctuation interval for p = 0.3 and n = 100",
    "probability of a full house in poker", "pgf of the binomial distribution", "mgf of the normal distribution",
    "geometric mean of 2 and 8", "20% of 50% of 300", "speed of light in km/h", "beta(2, 3)",
    # geography (Earth data)
    "capital of South Africa", "Ottawa is the capital of which country?", "population of Nigeria in 2050",
    "world population", "distance from London to Sydney step by step", "largest cities in Japan", "most populous countries",
    "10 richest countries", "where is Timbuktu?", "GDP per capita of Germany", "GDP of Japan in 2020",
    "fertility rate in Niger", "CO2 emissions per capita of China", "urbanization rate in Japan", "Japan", "city of Osaka",
    # round 9: physics and chemistry formulas, everyday phrasings, geometry and numbers in words, dates, continents
    "gravitational force between the Earth and the Moon", "escape velocity of the Moon", "work done by a force of 10 N over 3 m",
    "power of 1000 J in 10 s", "pressure of 50 N on 2 m²", "density of 200 g in 50 cm³", "acceleration from 0 to 100 km/h in 8 s",
    "resistors 4 ohms and 6 ohms in parallel", "range of a projectile launched at 30 m/s at 30 degrees",
    "Snell's law n1 = 1, n2 = 1.5, angle 30°", "Snell's law n1 = 1.5, n2 = 1, angle 60°",
    "lens of focal length 10 cm, object at 30 cm", "orbital period of a satellite at 400 km altitude",
    "Coulomb force between 1 µC and -2 µC at 10 cm", "what fraction of carbon 14 remains after 1000 years",
    "buoyant force on 2 L in water", "electric power at 230 V and 2 A", "energy used by a 2 kW heater for 3 hours",
    "wavelength of a 2 eV photon", "frequency of 600 nm light", "ideal gas 2 mol at 300 K and 1 atm",
    "heat needed to warm 2 kg of water from 20 °C to 80 °C", "torque of a force of 20 N at 0.5 m", "time to fall 20 m",
    "pressure at a depth of 10 m in water", "pH of 0.01 M HCl", "pH of 0.1 M acetic acid", "pH of 1e-8 M HCl",
    "concentration of 10 g of glucose in 500 mL", "electron configuration of gold", "atomic number of uranium",
    "price after a 20% discount on $45", "sales tax 8% on $250", "BMI for 70 kg and 1.75 m",
    "what time will it be 3 hours 20 minutes after 10:50 pm", "share 100 in the ratio 1:3",
    "is a 5, 12, 13 triangle right-angled", "is a 4, 5, 6 triangle right-angled", "radius of a circle with area 10",
    "range of x^2 - 1 on [0, 2]", "where is x^3 - x positive", "two thousand twenty six minus nineteen",
    "is 21 a triangular number", "is 30 a triangular number", "probability of drawing 2 aces",
    "probability of drawing 1 heart in 5 cards", "mean of 1, 2 and 3", "1 ton in pounds", "2 cups in mL",
    "100 days after December 20 2026", "most populous countries in Africa", "richest countries in the Americas",
    "compare the population of France and Germany", "area of Brazil", "population density of Japan in 2050",
    "largest countries", "smallest countries in Europe", "most densely populated countries", "area of the Earth",
    "density of Africa", "compare the area of Canada and Russia", "Japan's population density", "area of Paris", "derivative of", "highest mountain in the world",
    "2xy + (x^2 + 3y^2) y' = 0", "(3xy + y^2) + (x^2 + xy) y' = 0", "x y' = y + sqrt(x^2 + y^2)", "y' = sin(x - y)",
    "y' = y^2 - 2/x^2", "y = x y' + y'^2, y(2) = -1", "y'' = y'^2, y(0) = 0, y'(0) = 1", "y y'' = y'^2", "y'' = 2 y y'",
]


LATEX_KEYS = {"latex", "narrow", "label", "tlabel", "xlabel", "ylabel", "ulabel", "vlabel", "plabel", "llabel"}   # formulas: only \\text{} is prose
SKIP_KEYS = {"query", "type"}                                                          # the input, the plot kind


def latex_words(s):
    """The contents of \\text{}, \\mathrm{} and \\operatorname{} (nested braces allowed)."""
    for m in re.finditer(r"\\(?:text|textrm|textbf|textit|mathrm|operatorname)\{", s):
        depth, i = 1, m.end()
        while i < len(s) and depth:
            depth += {"{": 1, "}": -1}.get(s[i], 0)
            i += 1
        yield s[m.end():i - 1]


def prose_texts(o, key=""):
    """Every piece of prose in an answer, wherever it sits in the JSON: titles, captions, plain and plain-text items,
    steps, plot captions and labels, errors and warnings; inline formulas \\( \\) are left out."""
    if isinstance(o, dict):
        if "lang" in o:                 # an item quoting another language on purpose (French verb forms on the English page)
            return
        for k, v in o.items():
            if k not in SKIP_KEYS:
                yield from prose_texts(v, k)
    elif isinstance(o, list):
        for v in o:
            yield from prose_texts(v, key)
    elif isinstance(o, str):
        if key in LATEX_KEYS:
            yield from latex_words(o)
        else:
            yield re.sub(r"\\\((.+?)\\\)|\$[^$]+\$", " ", o, flags=re.S)


def place_names():
    """English names of countries, regions and cities that look French (Québec, Rio de Janeiro), longest first."""
    import json
    data = json.loads((ROOT / "data" / "earth" / "places.json").read_text())
    names = {r[2] for r in data["countries"]} | {r[1] for r in data["admins"]} | {r[1] or r[0] for r in data["cities"]}
    return sorted((n for n in names if n and FRENCH.search(n)), key=len, reverse=True)


def french_in(text, names):
    """The French found in ``text``, once proper names are set aside (None when there is none)."""
    text = ALLOWED.sub(" ", text)
    if not FRENCH.search(text):
        return None
    for n in names:
        if n in text:
            text = text.replace(n, " ")
    hit = FRENCH.search(text)
    return hit and hit.group(0)


def english_in(text, query=""):
    """The English found in a French ``text`` (None when there is none). Words of ``query`` are allowed: the answer may
    quote the input back (« sphere of radius 2 »)."""
    text = ALLOWED_FR.sub(" ", text)
    hit = ENGLISH_PUNCT.search(text)
    if not hit:
        text = CITATION.sub(" ", text)
        echo = re.findall(r"[^\W\d_]+", query)
        if echo:
            text = re.sub(r"\b(?:" + "|".join(map(re.escape, echo)) + r")\b", " ", text)
        hit = ENGLISH.search(text)
    return hit and hit.group(0)


def examples(lang):
    """The examples of the web interface in ``lang`` (static/i18n.js)."""
    src = (ROOT / "static" / "i18n.js").read_text()
    block = src[src.index(f"    {lang}: ["):]
    block = block[:min(i for i in (block.find("\n    ]"), block.find("\n  };")) if i > 0)]
    return [q for _, qs in re.findall(r'\["([^"]+)",\s*\[(.*?)\]\]', block, re.S) for q in re.findall(r'"([^"]*)"', qs)]


def english_examples():
    return examples("en")


def leaks_of(query, names=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = answer(query, "en")
    names = names if names is not None else _NAMES
    return [f"{query!r}: {word!r} in {text.strip()[:100]!r}"
            for text in prose_texts(out) if text for word in [french_in(text, names)] if word]


def english_leaks_of(query):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = answer(query, "fr")
    return [f"{query!r}: {word!r} in {text.strip()[:100]!r}"
            for text in prose_texts(out) if text for word in [english_in(text, query)] if word]


def answer_all(check, queries):
    """``check`` over the queries, in parallel when the platform forks; the problems found."""
    try:
        pool = multiprocessing.get_context("fork").Pool(min(6, os.cpu_count() or 1))
    except ValueError:                          # no fork: one by one
        pool = None
    if pool:
        with pool:
            found = pool.map(check, queries, chunksize=4)
    else:
        found = [check(q) for q in queries]
    return [line for lines in found for line in lines]


_NAMES = place_names()


class EnglishOutputTests(unittest.TestCase):
    def test_no_french_in_english_answers(self):
        """The queries above and every English example of the interface, answered in parallel."""
        queries = list(dict.fromkeys(QUERIES + english_examples()))
        self.assertGreater(len(queries), 400)
        leaks = answer_all(leaks_of, queries)
        self.assertEqual(leaks, [], "\n" + "\n".join(leaks))

    def test_detector(self):
        names = place_names()
        for text in ("la fonction est croissante", "Solutions réelles", "d'où le résultat", "qu'il faut",
                     "1 230 habitants par km²", "Indicateur : OMS"):
            self.assertTrue(french_in(text, names), text)
        for text in ("Integration by parts", "l'Hôpital's rule", "Zijdeman et al. (2015)", "Rio de Janeiro, Brazil",
                     "São Paulo", "Bézout's identity", "Euler's method", "don't", "f'(2) = 3", "y' = x"):
            self.assertIsNone(french_in(text, names), text)
        self.assertEqual(list(prose_texts({"latex": r"\int u\,du \le 1\quad\text{or}\quad x", "query": "de la"})), ["or"])
        self.assertEqual(list(prose_texts({"text": r"Let \(u = x\) and du"})), ["Let   and du"])

    def test_language_does_not_leak_between_queries(self):
        self.assertEqual(answer("det [[1,2],[3,4]]", "en")["pods"][1]["title"], "Determinant")
        self.assertEqual(answer("det [[1,2],[3,4]]", "fr")["pods"][1]["title"], "Déterminant")
        self.assertEqual(i18n.get_lang(), "fr")


class FrenchOutputTests(unittest.TestCase):
    def test_no_english_in_french_answers(self):
        """Every French example of the interface and the queries above, answered in French, in parallel."""
        queries = list(dict.fromkeys(examples("fr") + QUERIES))
        self.assertGreater(len(queries), 300)
        leaks = answer_all(english_leaks_of, queries)
        self.assertEqual(leaks, [], "\n" + "\n".join(leaks))

    def test_detector(self):
        for text in ("Input interpretation", "the function is increasing", "Real solutions", "Indicateur: OMS",
                     "d'après Riley (2005); HMD (2025)", "no solution", "1: 192 588,30 ; 2: 184 951,16", "x0 = 1; x1 = 2"):
            self.assertTrue(english_in(text), text)
        for text in ("Interprétation de la saisie", "La fonction est croissante", "Solutions réelles",
                     "Indicateur : OMS", "d'après United Nations Department of Economic and Social Affairs (2025)",
                     "Our World in Data (CC BY 4.0)", "Mot non pris en charge : « and ».", "Aucune solution", "12:30",
                     "https://ourworldindata.org", "[1; 2, 2, …]", "1 : 192 588,30 ; 2 : 184 951,16"):
            self.assertIsNone(english_in(text), text)
        self.assertIsNone(english_in("Volume : sphere of radius 2 cm", "volume of a sphere of radius 2 cm"))
        self.assertEqual(english_in("sphere of radius 2 cm, the result", "sphere of radius 2 cm"), "the")


if __name__ == "__main__":
    unittest.main()
