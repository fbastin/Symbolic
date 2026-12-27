# Symbolic

*Version française : [README.md](README.md)*

[![Tests](https://github.com/fbastin/Symbolic/actions/workflows/tests.yml/badge.svg)](https://github.com/fbastin/Symbolic/actions/workflows/tests.yml)

A small, local, WolframAlpha-style computation engine: type a query in English
or French, and it interprets it and returns a series of result panels
(interpretation, exact result, decimal approximation, alternate forms, plot,
roots, derivative, antiderivative…).

The mathematics relies on [SymPy](https://www.sympy.org); the interface is a
framework-free web page (formulas rendered with KaTeX, plots in SVG/canvas).

![Symbolic: the integral of x² eˣ step by step, by repeated integration by parts](docs/capture-en.png)

The interface exists in English and French: **FR / EN** button at the top
right, or `?lang=en` / `?lang=fr` in the address. The browser remembers the
choice; otherwise the language follows the host site, then the browser. Results
(titles, messages, step-by-step solutions) follow the interface language; the
query itself can always be written in either language.

## Running it

```bash
pip install -r requirements.txt      # sympy, numpy, scipy, mpmath
python3 -m symbolic --open           # http://127.0.0.1:8000/
```

Options: `--port 8080`, `--host 0.0.0.0` (not recommended, see *Security*),
`--workers 2` (simultaneous computations, default: number of cores; beyond
that, a query waits 10 s and then gets “server busy”), `--sandbox auto|required|off`
(confinement of the computations, see *Security*).

Online: <https://www.slashbin.net/symbolic/> (see *Hosting on slashbin.net*).

Tests: `python3 -m unittest -v`; the README examples: `python3 tools/check_readme.py`; reference
answers: `python3 tools/golden.py check`, which reports any changed answer among more than 2,000 queries
(`tests/golden.json`; `python3 tools/golden.py update` records a wanted change). GitHub runs all three on
every push to `main`, with Ubuntu 24.04's packages (`.github/workflows/tests.yml`), and
`deploy/deploy_slashbin.sh` publishes nothing if one of them fails. Faster on a multi-core machine:
`python3 tools/run_tests.py` (the same tests, one class per process) and `python3 tools/golden.py check --readme`
(the reference answers and the README examples in one pass); this is what the deployment runs.

## What it can do

| Area | Examples |
|---|---|
| Any expression | `x^3 - 3x`, `x^2 sin x`, `sin(x) cos(y)` → roots, plot, domain, range, parity, derivative, antiderivative, extrema, series, limits |
| Defined functions | `f(x) = x^2 + 1, f(3)`, `u(n) = 3n + 2, u(10)`, `f(x) = x^3 - 2x, f'(2)`, `f(x) = x^2, g(x) = x + 1, f(g(x))`, `find (f ∘ g)(2) where f(x) = x + 1 and g(x) = x^2` |
| Derivatives | `derivative of x^2 sin x`, `d/dx ln x`, `second derivative of x^4`, `derivative of x^3 at x = 2`, `find dy/dx if x^2 + y^2 = 25` |
| Integrals | `integrate sin(x)^2 from 0 to pi`, `integrate e^(-x^2) from -oo to oo`, `integral of 1/(1+x^2)`, `integrate by parts ∫ ln(x) dx`, `improper integral of 1/x^2 from 1 to infinity` |
| Limits | `limit of (1+1/n)^n as n -> oo`, `lim x->0 sin(x)/x`, `limit 1/x as x -> 0+` |
| Sums, products | `sum of 1/n^2 for n from 1 to oo`, `sum k^2, k=1..n`, `sum of i from 1 to 100`, `sum of the first 50 terms of the arithmetic sequence 2, 5, 8, ...`, `sum of the infinite geometric series 8 + 4 + 2 + ...` |
| Series | `taylor series of tan x to order 7`, `taylor series of e^x at 1 to order 4`, `Maclaurin series for cos(x) up to x^6`, `fourth degree Taylor polynomial for ln(x) centered at 1` |
| Sequences | `geometric sequence with first term 5 and ratio 1/2` (general term, sums, behavior), `collatz sequence of 27`, `next term 1, 1, 2, 3, 5, 8`, `find the nth term of 5, 8, 11, 14`, `nth term of the quadratic sequence 2, 6, 12, 20`, `sum of the first 20 terms of 3n - 1` |
| Equations | `solve x^3 - 6x^2 + 11x - 6 = 0`, `sin(x) = 1/2` (general solution x = 2πn + π/6…), `cos(x) = x`, `x + 2y = 5, 3x - y = 1`, `x^2 - 3x < 4`, `solve 2sin(x) - 1 = 0 on [0, 2pi)` (exact or numerical solutions in an interval), `solve 2 sin x = 1 for 0 ≤ x ≤ 360°`, `solve \|2x - 3\| = 7`, `make t the subject of v = u + at`, substitution X = e^x or X = 2^x (negative values discarded), logarithmic equations (domain conditions, rejected values) |
| Several variables | `gradient of x^2 y at (1, 2)`, `critical points of x^3 - 3x + y^2` (classified with the Hessian), `implicit derivative of x^2 + y^2 = 25`, `double integral of x y dx dy, x from 0 to 1, y from 0 to 2`, `limit of x y/(x^2+y^2) as (x,y) -> (0,0)` (paths, polar coordinates), `line integral of y dx + x dy along the segment from (0,0) to (1,2)` |
| Fourier series | `fourier series of x on [-pi, pi]` → coefficients, series, plotted partial sums |
| Numerical computation | add “numerically”: `y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numerically from 0 to 10` (LSODA integration, blow-up detected), `solve cos(x) = x on [0, 2]` |
| Studying a function | `tangent line to ln(x) at x = 1`, `asymptotes of (x^2+1)/(x-1)`, `domain and range of f(x) = sqrt(x - 3)`, `table of variations of x^3 - 3x`, `relative extrema of f(x) = x^3 - 12x`, `intervals where f(x) = x^4 - 4x^3 is increasing`, `where is f(x) = x^3 - 6x^2 concave up`, `is f(x) = x^3 - x even, odd, or neither`, `end behavior of f(x) = -2x^3 + x`, `holes in the graph of (x^2 - 1)/(x - 1)`, `vertex of y = x^2 - 4x + 3` |
| Analysis | `intermediate value theorem x^3 + x - 1 on [0, 1]`, `is f(x) = \|x\| differentiable at 0`, `mean value theorem for f(x) = x^2 on [1, 3]`, `use a linear approximation of sqrt(x) at x = 4 to estimate sqrt(4.1)`, `d/dx of the integral from 0 to x of sin(t^2) dt` |
| Extrema and areas | `maximum of x e^(-x)`, `absolute maximum of f(x) = x^3 - 3x on [0, 3]`, `maximize x y subject to x + y = 10` (Lagrange multipliers), `area between x^2 and x from 0 to 1`, `area under x^2 from 0 to 2`, `volume of the solid formed by rotating y = sqrt(x) from x = 0 to 4 about the x-axis` (disks; shells about the y-axis), `average value of f(x) = x^2 on [0, 3]`, `arc length of y = x^(3/2) from 0 to 4` |
| Series of numbers and power series | `does the series (-1)^n/n converge` (divergence, p-series, ratio and alternating series tests), `ratio test for sum n!/n^n`, `radius of convergence of sum x^n/n`, `interval of convergence of sum (x - 2)^n/n` (with the end points) |
| Numerical methods | `newton's method for x^3 - 2 = 0` (table of iterations), `trapezoidal rule for the integral of x^2 from 0 to 2 with n = 4` (Simpson, midpoint; error), `left Riemann sum of x^2 on [0, 2] with n = 4`, `Euler's method for dy/dx = x + y, y(0) = 1, h = 0.1, 3 steps` |
| Curves | `plot sin(x), cos(x) from -pi to pi`, `x^2 + y^2 = 4` (implicit plot), `parametric plot (cos t, sin 2t)`, `polar plot r = 1 + cos(theta)`, `dy/dx for the parametric curve x = t^2, y = t^3`, `parametric equations x = t^2, y = 2t, find the cartesian equation`, `area inside r = 2cos(theta)` |
| 3D surfaces | `plot sin(x) cos(y) in 3D` (shaded surface, rotate with the mouse or the keyboard); any expression in x and y also shows its surface; `parametric surface (cos u sin v, sin u sin v, cos v)` |
| Fields | `vector field (y, -x)` (arrows, divergence, curl, potential), `slope field y' = x - y` (with solution curves) |
| Logic | `truth table of p and (q or not r)`, `(p => q) <=> (not q => not p)` (tautology?) |
| Sets | `{1, 2, 3} ∪ {3, 4}`, `[0, 2] ∩ [1, 3]`, `(0, 1] ∪ [2, oo)`, `{1, 2} ⊂ {1, 2, 3}`, `power set of {a, b, c}` |
| Algebra | `factor x^4 - 1`, `factor completely 2x^3 - 8x`, `expand (x+1)^5`, `expand and simplify (x + 4)(x - 2)`, `partial fractions (x+1)/(x^3-x)`, `simplify (x^3 - 8)/(x - 2)` (with the excluded values), `linearize cos(x)^3`, `rationalize the denominator 3/sqrt(5)`, `express 3 sin x + 4 cos x in the form R sin(x + α)`, `complete the square for x^2 + 6x + 2`, `discriminant of 3x^2 + 2x + 1`, `condense log(x) + 2 log(y)` |
| Polynomials | `divide x^3 - 2x^2 + 4 by x - 3`, `use synthetic division to divide x^3 - 6x^2 + 11x - 6 by x - 1`, `remainder when x^4 - 3x + 2 is divided by x + 1`, `show that (x - 2) is a factor of x^3 - 3x^2 + 4`, `polynomial through (0,1), (1,3), (2,7)` (Lagrange interpolation), `coefficient of x^3 in (1 + x)^7`, `possible rational roots of 2x^3 - 3x^2 - 8x + 12` |
| Transforms | `laplace transform of t^2 e^t` (with the region of convergence), `fourier transform of exp(-x^2)` |
| Matrices | `[[2,1],[1,3]]`, `eigenvalues {{4,1},{2,3}}`, `inverse [[1,2,3],[0,1,4],[5,6,0]]`, `inverse of the matrix [[2, 1], [5, 3]]`, `determinant of [[1, 2, 3], [4, 5, 6], [7, 8, 10]]`, `SVD of [[3,0],[4,5]]`, `solve [[1,2],[3,4]] X = [5,6]`, `solve using matrices x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2`, `are (1,2,3), (4,5,6), (7,8,9) linearly independent` (dependency relation), `null space basis of [[1,1,1],[1,2,3]]` |
| Vectors | `cross product of (1,2,3) and (4,5,6)`, `magnitude of the vector (3, -4)`, `unit vector in the direction of (3, 4)`, `angle between the vectors (1, 2) and (3, 4)` |
| Analytic geometry | `distance from (1,2) to (4,6)`, `midpoint of (1, 2) and (5, 8)`, `line through (1,2) and (3,4)`, `find the equation of the line through (1, 2) with slope 3`, `x-intercept and y-intercept of 2x + 3y = 6`, `slope of a line perpendicular to y = 2x + 1`, `area of the triangle (0,0), (4,0), (0,3)` (and of any polygon), `circle through (0,0), (1,0), (0,1)`, `intersection of y = x^2 and y = x + 2`, `equation of the circle with center (2, -3) and radius 4`, `plane through (1,0,0), (0,1,0) and (0,0,1)`, `center and radius of x^2 + y^2 - 4x + 6y = 3`, `intersection of the planes x + y = 1 and y + z = 2`, `sphere with center (1,2,3) and radius 2` |
| Conics | `foci of the ellipse x^2/25 + y^2/9 = 1`, `vertices and asymptotes of the hyperbola x^2/9 - y^2/16 = 1`, `focus and directrix of the parabola y = x^2/8` |
| Complex numbers | `divide (2 + 3i)/(1 - i)`, `modulus of 3 + 4i`, `write 1 + i in polar form`, `fifth roots of 1` (drawn on the circle), `e^(i pi/3)`, `find the cube roots of 8`, `use De Moivre's theorem to find (1 + i)^8`, `convert (1, sqrt(3)) to polar coordinates`, `convert r = 2 sin(theta) to rectangular form` |
| Trigonometry | `convert 150 degrees to radians`, `convert 5pi/6 to degrees`, `exact value of sin(5pi/6)`, `cos(225°)`, `amplitude and period of y = 3 sin(2x)`, `find tan(2θ) if tan θ = 3/4`, `verify the identity tan(x) + cot(x) = sec(x)csc(x)` (step-by-step proof: sines and cosines, common denominator, sin² + cos² = 1, factoring; a counterexample when the equation is false), `solve the triangle a = 7, b = 10, A = 30°` (ambiguous case), `law of cosines a = 5, b = 7, C = 60°` |
| Statistics | `statistics of 2, 4, 4, 4, 5, 5, 7, 9`, `mean, median and standard deviation of 4, 8, 15, 16, 23, 42`, `quartiles of 1, 2, 3, 4, 5, 6, 7, 8, 100` (three conventions, outliers), `five number summary of 2, 5, 7, 8, 9, 11, 14`, `95% confidence interval mean 10 sd 2 n = 25` (Student or normal, proportions), `z-score of 85 with mean 70 and standard deviation 10` |
| Regression | `linear regression of (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)`, `least squares regression line for (1, 2), (2, 3), (3, 5), (4, 4), (5, 6)`, `correlation coefficient of (1, 2), (2, 4), (3, 5), (4, 4), (5, 5)` → exact model, r, R², residuals, plot |
| Dice and cards | `probability of rolling 7 with two dice`, `at least one six in 4 rolls`, `probability of drawing 2 aces from a deck without replacement`, `number of 5-card hands with exactly 2 aces`, `probability of a full house in poker` |
| Probability | `P(X = 3) for X ~ B(10, 0.5)`, `P(X < 1.96) for X ~ N(0, 1)`, `X ~ N(100, 15), P(X > 130)` (the second parameter is read as the standard deviation, as in R or SciPy, with a warning that gives the other reading; `X ~ N(100, σ² = 225)` or `X ~ N(100, 15^2)` for the variance), `normal distribution with mean 100 and sd 15, P(X > 130)`, `90th percentile of N(100, 15)`, `binomial n = 10, p = 0.3, P(X ≤ 2)`, `probability the first success is on the 4th trial with p = 0.2`, `expected value of X with values 0, 1, 2 and probabilities 0.2, 0.5, 0.3`, `P(A\|B) with P(A and B) = 0.2 and P(B) = 0.5`, `are A and B independent if P(A) = 0.5, P(B) = 0.4, P(A and B) = 0.2`, `birthday problem 23 people` |
| Counting | `10 choose 3`, `10P3`, `how many ways to arrange the letters of MISSISSIPPI` |
| Numbers | `360`, `is 97 prime`, `22/7`, `pi to 100 digits`, `2^64 + 1`, `MMXXVI`, `15th fibonacci number`, `pascal's triangle 6`, `0.1666...` → fraction, `express 0.3 recurring as a fraction`, `write 0.00045 in standard form`, `write 3.2 × 10^5 as an ordinary number`, `convert 255 to base 16`, `0b1011 xor 0b0110`, `two's complement of -5 in 8 bits`, `golden ratio` |
| Arithmetic | `highest common factor of 84 and 120`, `lowest common multiple of 12 and 18`, `write 360 as a product of prime factors`, `euler totient of 100`, `bezout coefficients for 240 and 46`, `remainder of 2^100 divided by 7` |
| Percentages and rounding | `15% tip on 80`, `increase 80 by 15%`, `price after a 20% discount on $45`, `20% VAT on 150`, `after a 20% decrease the price is £64, what was the original price`, `round 3.14159 to 2 decimals`, `share £64 in the ratio 3:5` |
| Finance | `compound interest 1000 at 5% for 10 years` (monthly, continuous, simple; doubling time), `compound interest on $1000 at 5% compounded monthly for 10 years`, `continuous compounding $5000 at 4% for 3 years`, `monthly payment on a 200000 loan at 3% for 20 years` (amortization table), `present value of 1000 in 5 years at 4%`, `a population of 2000 doubles every 3 years, how many after 10 years` |
| Chemistry | `molar mass of CuSO4·5H2O` (composition, molecular formula), `balance C6H12O6 + O2 -> CO2 + H2O`, `mass of 2 mol of water` (IUPAC atomic masses), `electron configuration of iron` (abbreviated form, Madelung exceptions, period, group, block, shells), `pH of 0.01 M HCl` (strong acids and bases, some weak acids, very dilute solutions) |
| Modular arithmetic | `17^100 mod 13`, `2^(10^18) mod 7`, `inverse of 7 mod 26 step by step`, `x^2 ≡ 2 mod 7`, `x ≡ 2 mod 3, x ≡ 3 mod 5` |
| Integer equations | `x^2 + y^2 = 25 in integers`, `pell equation x^2 - 2y^2 = 1` |
| Recurrences | `u(n+1) = 2u(n) + 1, u(0) = 0`, `u_{n+2} = u_{n+1} + u_n, u_0 = 0, u_1 = 1` → closed form and first terms |
| Units | `100 km/h to m/s`, `72 °F to C`, `1 light year to km`, `how many seconds in a year`, `5 ft 10 in to cm`, `energy of a 500 nm photon`, `convert 45 degrees to radians` (exact value), `1 ton in pounds`, `3h20 + 2h55` |
| Physics | `kinetic energy of a 2 kg mass at 3 m/s`, `weight of 70 kg on the moon`, `period of a pendulum of 1 m`, `free fall from 20 m`, `ohm's law U = 12 V and R = 4 ohms`, `E = mc^2 for 1 g`, `time to travel 100 km at 80 km/h`, `gravitational force between the Earth and the Moon`, `resistors 10 ohms and 20 ohms in parallel`, `heat needed to warm 1 kg of water from 20 °C to 100 °C`, `what fraction of carbon 14 remains after 1000 years`, `a projectile is launched at 20 m/s at 30° to the horizontal, find its range`, `suvat u = 2, a = 3, t = 4, find s`, `s(t) = t^3 - 6t^2 + 9t, find the velocity and acceleration`, `v(t) = 3t^2 - 2t, find the displacement from t = 0 to t = 2` |
| Constants | `speed of light`, `golden ratio`, `speed of light in km/h` (a constant in the unit you ask for) |
| Geometry | `area of a circle of radius 3 cm`, `area of a triangle with sides 3, 4, 5` (Heron, angles, type, inscribed and circumscribed circles), `hypotenuse of a right-angled triangle with sides 6 and 8`, `area of a sector with radius 6 and angle 40°`, `arc length with radius 5 and angle 72°`, `volume of a cone with radius 3 and height 4`, `surface area of a sphere with radius 5` |
| Dates | `what day of the week was July 4, 1776`, `100 days from now` (answers relative to today, never cached), `friday the 13ths in 2026`, `easter 2027`, `is 2028 a leap year`, `how old is someone born on March 3, 1990`, `week number of March 15, 2027`, `time between 8:15 and 17:40` |
| Differential equations | `y'' + y = 0`, `y' = y, y(0) = 1`, `y'' + 2y' + y = sin x`, `solve the differential equation dy/dx = xy with y(0) = 1`, `logistic growth dP/dt = 0.1P(1 - P/1000), P(0) = 100`, non-linear `y' = (x + y)^2`, `2xy + (x^2 + 3y^2) y' = 0`, `y y'' = y'^2`; systems `x' = y, y' = -sin(x) - 0.5 y, x(0) = 2, y(0) = 0` (solution, type of equilibrium, phase portrait) |
| Number theory | `primitive root mod 7`, `65 as a sum of two squares`, `partitions of 10`, `trailing zeros of 100!` |
| Counting and graphs | `permutation (1 2 3)(2 3)` (cycles composed right to left), `complete graph on 5 vertices` (drawing and properties) |
| Advanced algebra | `groebner basis of x^2 + y, x y - 1`, `quadratic form x^2 + 2xy + 3y^2` (matrix, signature, Gauss reduction), `range of values of k for which x^2 + kx + 9 = 0 has no real roots`, `locus of points z such that \|z - 1\| = \|z + i\|` |
| Complex analysis and transforms | `residue of 1/(z^2 + 1) at i`, `z-transform of 2^n` |
| Numerical methods (more) | `fixed point of cos(x)` (iterations, stability), `euler method y' = y, y(0) = 1, h = 0.1 to 1` (compared with the exact solution), `bisection x^3 - 2 on [1, 2]`, `Newton-Raphson for x^3 - 2x - 5 = 0 starting at x = 2` |
| Differential geometry | `curvature of y = x^2 at 0`, `tangent plane to z = x^2 + y^2 at (1, 1)`, `integral of e^(-x^2 - y^2) over R^2` |
| Optimization | `maximize 3x + 2y subject to x + y <= 4, x + 3y <= 6, x >= 0, y >= 0` (linear programming: vertices, plotted feasible region, unbounded or empty problems), `minimum of x^x for x > 0`, `maximize the area of a rectangle with perimeter 100` |
| Tests and distributions | `chi-square test observed 10, 20, 30 expected 20, 20, 20`, `chi-square test of independence for [[10, 20], [30, 40]]`, `0.975 quantile of the t distribution with 10 degrees of freedom`, `stationary distribution of [[0.9, 0.1], [0.5, 0.5]]` (Markov chain), `one sample t test with mean 52, hypothesized mean 50, s = 5, n = 25`, `two proportion z test 45 out of 100 vs 30 out of 100`, `hypothesis test binomial B(20, 0.3), X = 10, 5% significance, one tailed` (critical region), `confidence interval for a proportion with 120 successes out of 400`, `margin of error for p = 0.5, n = 1000 at 95% confidence`, `sample size for a margin of error of 0.03 at 95% confidence` |
| Everyday | `BMI for 70 kg and 1.75 m` (WHO category), `what time will it be 3 hours 20 minutes after 10:50 pm` (past midnight), `y varies directly with x and y = 12 when x = 3, find y when x = 5` |
| Special functions | `chebyshev polynomial T5` (Legendre, Hermite, Laguerre: roots, recurrence, orthogonality) |
| Plots | `plot x^2 + y^2 < 4 and y > 0` (region of the plane), `contour plot of x^2 - y^2` (with a colour scale) |
| Homework | worded as in an assignment: `find the derivative of f(x) = (2x + 1)/(x - 3)`, `u_0 = 2, u_{n+1} = sqrt(u_n + 6), limit` (fixed point, monotonicity, proof), `v_n = u_n - 4 where u_{n+1} = 0.5 u_n + 2, show that v is geometric`, `equation of the plane through (1, 0, 0) with normal vector (1, 2, 3)`, `average annual growth rate for a 50 % increase over 5 years`, `substitution u = sqrt(x) in the integral of 1/(1 + sqrt(x))`, `factor x^4 + 1 over the reals`; US (Algebra, Precalculus, AP Calculus, AP Statistics) and UK (GCSE, A level) wording: “make t the subject”, “factorise fully”, “nth term”, “write … in standard form”, “on [0, 2pi)”, “giving your answer to 3 s.f.” |
| Tree diagrams | drawn whenever the data are conditional: `P(A\|B) with P(A) = 0.3, P(B\|A) = 0.9, P(B\|not A) = 0.2` (branches leading to the result highlighted), partitions `P(M1) = 0.5, P(M2) = 0.3, P(M3) = 0.2, P(D\|M1) = 0.01, P(D\|M2) = 0.02, P(D\|M3) = 0.03, P(M2\|D)` (total probability, Bayes), `tree diagram for 3 coin tosses` |
| Proof by induction | `prove by induction that 1^2 + 2^2 + ... + n^2 = n(n+1)(2n+1)/6`, `prove by induction that 3 divides n^3 - n`, `prove by induction that 6 divides 7^n - 1`: base case, inductive step and conclusion, or a counterexample when the statement is false |
| Complex analysis | `type of singularity of sin(z)/z at 0`, `residue of e^(1/z) at 0`, `residues of 1/(z^4+1)` (poles, orders, residues), `Laurent series of e^(1/z) at 0`, `Laurent series of 1/((z-1)(z-2)) on 1 < \|z\| < 2` (partial fractions, geometric series), `contour integral of 1/z around the unit circle`, `integral of 1/(z^2+1) over \|z\| = 2` (residue theorem), `is f(z) = conj(z) analytic`, `Cauchy-Riemann equations for u = x^2 - y^2, v = 2xy`, `harmonic conjugate of u = e^x cos y` (steps), `real and imaginary parts of e^(iz)`, `principal value of log(1+i)` |
| Fourier series (more) | `Fourier series of a square wave` (square, triangle, sawtooth, rectified sine), `Fourier cosine series of x on [0, pi]`, `Fourier sine series of 1 on [0, pi]` (even or odd extension), `Parseval's identity for f(x) = x on [-pi, pi]` (and the sum it gives), `Fourier coefficients of \|x\| on [-pi, pi]`, convergence (Dirichlet's theorem) |
| Bilinear algebra | `signature of the quadratic form x^2 + 2xy + 3y^2`, `complete the square for the quadratic form x^2 + 4xy + y^2` (steps), `matrix of the quadratic form 2x^2 + 2xy + y^2`, `is the quadratic form x^2 - 2xy + 2y^2 positive definite`, `orthogonally diagonalize [[2,1],[1,2]]`, `orthogonal complement of span{(1,1,0)}`, `Gram matrix of (1,0,1), (0,1,1)`, `inner product of x and x^2 on [0,1]`, `Gram-Schmidt on 1, x, x^2 on [-1, 1]` (Legendre polynomials), `double integral of x^2 + y^2 over the unit disk` (polar coordinates) |
| High school physics and chemistry | `wavelength of a 440 Hz sound in air`, `frequency of a signal with period 2 ms`, `speed of light in glass`, `Newton's second law with F = 10 N and m = 2 kg`, `sound level of two 60 dB sources`, `momentum of a 2 kg mass at 3 m/s`, `electric field between two plates 10 cm apart with 100 V`, `fall height in 3 s`, `half-life of carbon 14`, `limiting reagent of N2 + 3H2 -> 2NH3 with 14 g N2 and 4 g H2` (progress table), `dilute a 0.1 mol/L solution 10 times`, `titration equivalence: 10 mL of 0.1 M HCl with 0.05 M NaOH`, `number of molecules in 2 mol`, `percent yield 5 g obtained of 8 g expected`, `pKa of ammonium`, `pH of a buffer with pKa 4.8, [A-] = 0.1 and [HA] = 0.2` |
| First- and second-year university methods | `kernel and image of [[1,2],[2,4]]`, `verify Cayley-Hamilton for [[2,1],[1,2]]` (and the inverse it gives), `least squares fit A = [[1,1],[1,2],[1,3]], b = (1,2,2)` (normal equations, residual), `basis of span{(1,0,1), (2,0,2), (0,1,0)}`, `is (2x y, x^2) conservative` (and `potential function of (2xy, x^2)`), `Green's theorem for P = x^2 y, Q = x y^2 on [0,1] x [0,1]`, `flux of (x, y, z) through the unit sphere` (divergence theorem), `arc length of the helix (cos t, sin t, t) from 0 to 2pi`, `surface area of z = x^2 + y^2 for x^2 + y^2 <= 1`, `solve y'' - 3y' + 2y = e^(3x), y(0) = 0, y'(0) = 0 using Laplace transform`, `exact equation (2x + y) dx + (x + 2y) dy = 0`, `power series solution of y'' + y = 0`, `Wronskian of sin x and cos x`, `integrating factor for y' + 2y = e^x`, `p-value for z = 2.5` (z, t, chi-square), `generating function of the Fibonacci numbers`, `shortest path from A to D with A-B 1, B-C 2, A-C 4, C-D 1` (Dijkstra's algorithm), `is 561 a Carmichael number`, `are 220 and 284 amicable`, `last two digits of 3^100` (Euler's and Fermat's theorems) |
| Physics and everyday life (more) | `RC time constant R = 10 kΩ, C = 100 µF`, `Carnot efficiency between 300 K and 500 K`, `centripetal force on 1 kg at 2 m/s on a 0.5 m circle`, `spring constant if 5 N stretches 2 cm`, `heat to raise 2 kg of water by 30 °C`, `maximum height of a projectile at 20 m/s and 60 degrees`, `how many grams in a cup of flour`, `inradius of a 3-4-5 triangle`, `space diagonal of a 2 by 3 by 6 box`, `miles per gallon 300 miles 10 gallons` |
| Calculus methods and statistics (more) | `integrate by parts x e^(2x)` (choice of u, steps), `trig substitution integral of 1/sqrt(4 - x^2)`, `L'Hopital's rule lim x->0 (e^x - 1)/x`, `Taylor remainder bound for sin x of degree 3 at x = 0.5`, `surface area of revolution of y = sqrt(x) from 0 to 1 about the x-axis`, `centroid of the region under y = sin x from 0 to pi`, `sum of the power series n x^n`, `improper integral of 1/x^p from 1 to infinity`, `a 10 ft ladder slides down a wall, the bottom moves away at 1 ft/s, how fast is the top sliding when the bottom is 6 ft from the wall`, `two sample t test 5.1, 4.9, 5.3 vs 4.2, 4.5, 4.4` (Welch and Student), `paired t test before 10, 12, 14 after 11, 14, 15`, `one way ANOVA 1, 2, 3; 4, 5, 6; 7, 8, 9`, `normal approximation to binomial n = 100, p = 0.5, P(X <= 55)`, `Mann-Whitney U test 1, 2, 3 vs 4, 5, 6`, `regression slope confidence interval for (1,2), (2,4), (3,5), (4,4), (5,6)` |
| Graphs, coding and science | `minimum spanning tree A-B 1, B-C 2, A-C 3, C-D 1, B-D 4` (Kruskal, Prim), `Euler path in the graph A-B, B-C, C-A, C-D`, `chromatic number of the graph A-B, B-C, C-A, C-D`, `number of spanning trees of K4`, `RSA encryption p = 61, q = 53, e = 17, message 65`, `Hamming distance between 1011101 and 1001001`, `3-bit Gray code`, `Lorentz factor at 0.99c`, `elastic collision 2 kg at 3 m/s with 1 kg at rest`, `Bernoulli equation v1 = 2 m/s, A1 = 0.01 m², A2 = 0.005 m²`, `empirical formula C 40%, H 6.7%, O 53.3%`, `oxidation state of Mn in KMnO4`, `Nernst equation E0 = 0.34 V, n = 2, Q = 0.01` |
| Finance, everyday life and geometry (more) | `NPV of -1000, 300, 400, 500 at 5%` (and the IRR), `future value of an annuity 100 per month for 10 years at 3%`, `straight line depreciation 10000 over 5 years salvage 1000`, `pace for a 10 km run in 50 minutes`, `fuel cost for 300 miles at 30 mpg and $3.50 per gallon`, `split a $120 bill among 4 people with 15% tip`, `cubic yards of concrete for a 10 ft by 10 ft slab 4 inches thick`, `time difference between Tokyo and London`, `volume of a frustum radii 2 and 4 height 3`, `angle between the planes x + y = 1 and y + z = 2`, `reflection of (1, 2) across y = x`, `tangent line to x^2 + y^2 = 25 at (3, 4)`, `solve x + m y = 1, m x + y = 1 for all m`, `propagation of uncertainty for x y with x = 2 ± 0.1 and y = 3 ± 0.2` |
| Operations research | `simplex method max z = 3x + 5y s.t. x <= 4, 2y <= 12, 3x + 2y <= 18` (tableaux), `knapsack problem capacity 10 items (5, 10), (4, 40), (6, 30), (3, 50)`, `assignment problem [[9, 2, 7], [6, 4, 3], [5, 8, 1]]` (Hungarian method), `transportation problem supply 20, 30 demand 10, 25, 15 costs [[8, 6, 10], [9, 12, 13]]`, `M/M/2 queue lambda = 6, mu = 4`, `economic order quantity D = 1000, S = 50, H = 2`, `absorption probabilities of [[1, 0, 0], [0.3, 0.4, 0.3], [0, 0, 1]]`, `Nash equilibrium of the prisoner's dilemma`, `mixed strategy for the zero sum game [[3, -1], [-2, 4]]`, `critical path A 3, B 2 after A, C 4 after A, D 1 after B and C`, `max flow s-a 10, s-b 5, a-b 15, a-t 5, b-t 10` (minimum cut), `maximin decision payoff matrix [[10, 2], [6, 5], [3, 8]]`, `gradient descent on x^2 + 2y^2 from (1, 1) with step 0.1`, `KKT conditions minimize x^2 + y^2 subject to x + y >= 1`, `is x^2 + xy + y^2 convex` |
| Numerical methods, statistics and computing | `Gaussian elimination x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2`, `RK4 for y' = y, y(0) = 1, h = 0.1 up to 0.3`, `Jacobi iteration 4x + y = 9, x + 3y = 7 from (0, 0)`, `power method for [[2, 1], [1, 3]]`, `natural cubic spline through (0, 0), (1, 1), (2, 0)`, `IEEE 754 single precision representation of 0.1`, `machine epsilon double precision`, `2-point Gaussian quadrature of x^4 on [-1, 1]`, `Kruskal-Wallis 1, 2, 3; 4, 5, 6; 7, 8, 9`, `McNemar test b = 10, c = 3`, `power of a z test n = 25 effect size 0.5 alpha 0.05`, `posterior Beta(1, 1) after 7 successes in 10 trials`, `master theorem T(n) = 2T(n/2) + n`, `binary search for 7 in 1, 3, 5, 7, 9, 11`, `Karnaugh map minimize m(0, 1, 2, 5, 6, 7)`, `Huffman code a 45, b 13, c 12, d 16, e 9, f 5` |
| Market finance, thermodynamics and chemistry | `bond price face 1000 coupon 5% 10 years yield 6%`, `yield to maturity price 950 coupon 5% face 1000 10 years`, `Black-Scholes call S = 100, K = 100, r = 0.05, sigma = 0.2, T = 1`, `portfolio variance 60% A sd 10%, 40% B sd 20%, correlation 0.3`, `remaining balance after 5 years on a 200000 loan at 3% over 20 years`, `work of isothermal expansion 1 mol from 10 L to 20 L at 300 K`, `entropy change heating 1 kg of water from 20 °C to 80 °C`, `impedance of a series RLC R = 10, L = 0.1 H, C = 100 µF at 50 Hz`, `Reynolds number water 1 m/s pipe 5 cm`, `diffraction grating 500 lines per mm 600 nm`, `half-life first order k = 0.05 s^-1`, `ICE table N2 + 3 H2 = 2 NH3 K = 0.5, [N2]0 = 1, [H2]0 = 3`, `pH of 0.1 M weak acid Ka = 1.8e-5`, `heat of combustion of propane`, `freezing point depression 0.5 molal in water` |
| Signals, control and electronics | `poles and zeros of the transfer function H(s) = (s + 1)/(s^2 + 3s + 2)`, `is H(s) = 1/(s^3 + 2s^2 + 3s + 1) stable` (Routh array), `step response of H(s) = 1/(s + 2)`, `Bode plot of H(s) = 10/(s + 10)`, `phase margin of G(s) = 10/(s(s + 1))`, `final value theorem F(s) = 5/(s(s + 2))`, `second order system wn = 2, zeta = 0.3 overshoot settling time`, `inverse z-transform of z/(z - 0.5)`, `DFT of 1, 2, 3, 4`, `Nyquist rate for a 20 kHz signal`, `non-inverting amplifier R1 = 1 kΩ, R2 = 9 kΩ`, `Thevenin equivalent E = 12 V, R1 = 4 Ω, R2 = 6 Ω`, `LED resistor 5 V supply, 2 V forward voltage, 20 mA`, `transformer 230 V primary 1000 turns secondary 50 turns`, `resistor color code brown black red` |
| Cryptography, machine learning and time series | `Caesar cipher of HELLO with shift 3`, `decrypt Caesar KHOOR shift 3`, `affine cipher HELLO a = 5, b = 8`, `Diffie-Hellman p = 23, g = 5, a = 6, b = 15`, `discrete logarithm of 13 base 3 mod 17`, `Miller-Rabin test 561`, `Fermat factorization of 5959`, `confusion matrix TP = 40, FP = 10, FN = 5, TN = 45`, `Gini impurity of 0.5, 0.5`, `KL divergence between (0.5, 0.5) and (0.9, 0.1)`, `cross entropy between (1, 0, 0) and (0.7, 0.2, 0.1)`, `k-means k = 2 on 1, 2, 3, 10, 11, 12`, `3-period moving average of 2, 4, 6, 8, 10, 12`, `exponential smoothing alpha 0.3 of 10, 12, 11, 13, 15`, `lag 1 autocorrelation of 1, 3, 2, 4, 3, 5`, `Kaplan-Meier estimate times 3, 5, 5+, 8, 10+` |
| Economics, astronomy, biology and medicine | `price elasticity of demand Q = 100 - 2P at P = 20`, `arc elasticity price 10 to 12 quantity 100 to 90`, `market equilibrium demand Q = 100 - 2P supply Q = 3P - 20`, `consumer surplus demand P = 50 - Q price 20`, `profit maximization R(q) = 100q - q^2, C(q) = 20q + 300`, `Herfindahl index shares 40%, 30%, 20%, 10%`, `real interest rate nominal 5% inflation 2%`, `Schwarzschild radius of the Sun`, `absolute magnitude apparent magnitude 5 distance 10 pc`, `redshift z = 0.1 velocity`, `luminosity of a star with radius 2 solar radii and temperature 10000 K`, `SIR model beta 0.3 gamma 0.1 population 1000 1 infected`, `Hardy-Weinberg p = 0.7`, `dihybrid cross AaBb x AaBb`, `plasma concentration dose 500 mg volume 50 L half-life 6 h after 12 h` |
| Computing, text and colours | `subnet 192.168.1.130/26`, `subnet mask for /27`, `5 left shift 3`, `ASCII code of 'z'`, `UTF-8 encoding of é`, `base64 decode SGVsbG8gd29ybGQ=`, `MD5 of hello`, `unix timestamp 1700000000 to date`, `how long to download 4 GB at 100 Mbps`, `Levenshtein distance between kitten and sitting`, `are listen and silent anagrams`, `Morse code for SOS`, `Soundex of Robert`, `convert #3498db to HSL`, `contrast ratio between #777777 and white`, `complementary color of #FF5733` |
| Engineering, modern physics and chemistry | `Bernoulli equation v1 = 2 m/s v2 = 6 m/s P1 = 200 kPa`, `Torricelli's law height 5 m`, `drag force Cd = 0.3 A = 2 m^2 v = 30 m/s air`, `cantilever beam deflection F = 1 kN L = 2 m E = 200 GPa I = 8e-6 m^4`, `second moment of area of a rectangle b = 10 cm h = 20 cm`, `gear ratio 20 teeth and 60 teeth`, `induced emf N = 100 flux change 0.02 Wb in 0.1 s`, `cyclotron radius electron v = 1e6 m/s B = 0.01 T`, `hydrogen energy levels`, `wavelength of the hydrogen transition n = 3 to n = 2`, `Heisenberg uncertainty electron Δx = 1e-10 m`, `Compton shift at 90 degrees`, `Nernst equation Cu2+/Cu E0 = 0.34 V [Cu2+] = 0.01 M`, `VSEPR shape of NH3` |
| Music, sport, weather and ephemerides | `frequency of A4`, `note with frequency 330 Hz`, `interval between C and G`, `notes in a C major chord`, `Bb major scale`, `quarter note at 120 bpm in ms`, `MIDI note 69 frequency`, `marathon time at 8 min/mile`, `heart rate zones age 30 resting 60`, `one rep max 100 kg 5 reps`, `dew point 25 C 60% humidity`, `heat index 90 F 70% humidity`, `wind chill -10 C wind 30 km/h`, `sunrise and sunset in London on June 21, 2025`, `moon phase on January 1, 2026`, `next full moon after March 1, 2026` |
| Check digits and identifiers | `Luhn check 79927398713`, `is the credit card number 4111 1111 1111 1112 valid`, `IMEI 490154203237518`, `Canadian social insurance number 046 454 286`, `ISBN check digit 978030640615`, `convert ISBN 0-306-40615-2 to ISBN-13`, `ISSN 0317-8471`, `UPC check digit 03600029145`, `validate IBAN GB82 WEST 1234 5698 7654 32`, `IBAN DE89 3704 0044 0532 0130 01`, `French VAT number FR83404833048`, `VIN check digit 1M8GDM9AXKP042788` |
| Elections and voting | `D'Hondt method 8 seats A 100000 B 80000 C 30000 D 20000`, `Sainte-Lague 8 seats A 100000, B 80000, C 30000, D 20000`, `Droop quota 10 seats Yellow 47000, White 16000, Red 15800, Green 12000, Blue 6100, Pink 3100`, `apportion 10 seats among Alpha 47000, Beta 16000 and Gamma 15800 using Webster`, `seat allocation 7 seats with a 5% threshold: A 52000, B 31000, C 12000, D 4000`, `Borda count 5: A>B>C, 3: B>C>A, 2: C>A>B`, `Condorcet winner 4: A>B>C, 3: B>C>A, 2: C>A>B`, `instant runoff 8: A>B>C, 7: B>C>A, 5: C>B>A`, `Shapley-Shubik index [6; 4, 3, 2]`, `Banzhaf power index [51; 40, 30, 20, 10]` |
| Puzzles and recreational mathematics | `solve sudoku 53..7....6..195....98....6.8...6...34..8.3..17...2...6.6....28....419..5....8..79`, `8 queens problem`, `number of solutions to the 10 queens problem`, `magic square of order 5`, `is [[16,3,2,13],[5,10,11,8],[9,6,7,12],[4,15,14,1]] a magic square`, `number of latin squares of order 5`, `tower of hanoi with 3 disks`, `solve the cryptarithm TO + GO = OUT`, `Josephus problem n = 41 k = 3`, `8-puzzle 1 2 3 4 0 6 7 5 8` |
| Calendars and clocks | `business days between January 1 2027 and March 31 2027 in the US`, `working days from 2027-12-20 to 2028-01-05 in the UK`, `public holidays in the US 2027`, `bank holidays 2027 in the UK`, `July 4 1776 in the Julian calendar`, `July 4 1776 in other calendars`, `December 25 2026 in the Hebrew calendar`, `1 Tishrei 5787`, `chinese zodiac 1990`, `Chinese new year 2028`, `orthodox easter 2027`, `Passover 2027`, `Eid al-Fitr 2027`, `what time is it in Sydney`, `time zone of Denver`, `3 pm in New York to Paris`, `how old am I if born on May 3 1980` |
| Games and chance | `Monty Hall problem with 100 doors`, `St Petersburg paradox with a bank of 1 billion`, `convert odds 3:1 to probability`, `bookmaker margin odds 1.9 1.9`, `kelly criterion p = 0.55 odds 1.91 bankroll 1000`, `craps don't pass probability`, `number of bridge deals`, `powerball expected value jackpot 500 million`, `american roulette red`, `elo rating expected score 1600 vs 1400`, `nim heaps 3 4 5 winning move`, `4x4 rubik's cube positions`, `shannon number` |
| Numbers in words and letter games | `3.75 in words`, `$1,234.56 in words`, `21st in words`, `roman numerals for 2026`, `MMXXVI - MCMXCIV`, `scrabble score of quixotic`, `NATO alphabet for hello`, `is "the quick brown fox jumps over the lazy dog" a pangram`, `longest common subsequence of ABCBDAB and BDCABA`, `morse code ... --- ...` |
| Home and everyday life | `paint for a wall 12 ft by 8 ft two coats`, `how many 30 cm tiles for 12 m²`, `concrete slab 10 ft by 12 ft 4 inches thick`, `6/12 roof pitch`, `stairs total rise 108 inches`, `how many bags of mulch for 100 square feet 3 inches deep`, `cost to run a 100 W bulb 5 hours per day at 15 cents per kWh`, `battery life 60 Wh laptop 15 W`, `wire gauge for 20 amps`, `12 AWG to mm²`, `30 mpg to l/100km`, `40 mpg uk to l/100km`, `split 120 dollars among 3 people with 18% tip`, `tip 20% on 85 dollars` |
| Health, cooking and sizes | `due date last period March 1 2027`, `blood alcohol male 180 lbs 4 drinks after 2 hours`, `alcohol units in 500 ml of 5% beer`, `how much water should I drink 80 kg`, `body fat woman height 165 cm waist 75 cm hip 100 cm neck 33 cm`, `sleep calculator wake up at 6:30`, `100 g of flour in cups`, `gas mark 4 in celsius`, `scale a recipe from 4 to 6 servings: 250 g flour, 3 eggs`, `soft boiled egg time`, `shoe size 10 US to EU`, `ring size 7 US` |
| Printing, photography, coordinates | `A3 paper size in inches`, `3000 x 2000 pixels at 300 dpi print size`, `12 pt in mm`, `exposure value f/8 1/250 s`, `depth of field 50 mm f/1.8 distance 3 m`, `crop factor 1.5 50 mm equivalent`, `48.8566 in degrees minutes seconds`, `bearing from Paris to New York`, `1 troy ounce in grams`, `country calling code 44`, `zodiac sign for March 21`, `25th wedding anniversary` |
| Everyday physics and travel | `speed of sound at 68 F`, `boiling point of water at 5000 ft`, `pressure altitude 29.92 inHg`, `how far is the horizon from 100 m`, `stopping distance at 60 mph`, `flight time from London to Tokyo`, `jet lag Paris to Tokyo`, `EV charging time 75 kWh 11 kW from 20% to 80%`, `how long to fill a 50 l tank at 10 l/min`, `water used by a 5 minute shower at 8 l/min`, `solar panel output 400 W 5 sun hours`, `knots to mph 30` |
| Sport | `predict half marathon time from a 10k in 48:30`, `race time predictor 5k in 22:30`, `running pace for 10 km in 50 minutes`, `how long to run 21.1 km at 5:30 per km`, `calories burned running 10 km 70 kg`, `100 m swim pace 1:45 for 1500 m`, `average speed bike ride 60 km in 2 h 30`, `VO2max from MAS 17 km/h` |
| Music, networks and more | `tempo 90 bpm quarter note delay ms`, `transpose C E G up a major third`, `transpose Am chord up 2 semitones`, `circle of fifths`, `is 10.0.5.3 in 10.0.0.0/16`, `bandwidth needed to transfer 50 GB in 2 hours`, `bandwidth 1080p video 2 hours size at 5 Mbps`, `golden ratio rectangle 10 cm`, `mix blue and yellow` |
| Molecular biology and lab | `reverse complement of ATGCGTAA`, `transcribe DNA ATGCGTAA to RNA`, `protein encoded by AUGAAACCCGGGUGA`, `GC content of ATGCGCGTA`, `blood type of children of O and AB`, `how to make 250 ml of 0.1 M NaCl`, `mass of potassium permanganate for 1 l of 0.02 M`, `200 ppb to mg/L`, `radiocarbon age 60% remaining`, `Hardy-Weinberg q2 = 0.16` |
| Business and astronomy | `net present value 1000 per year 5 years 8%`, `NPV 500 per month 3 years 6% initial investment 15000`, `depreciation straight line 10000 over 5 years`, `double declining balance 10000 5 years`, `real rate 5% nominal 3% inflation`, `how old am I on Jupiter if I am 40`, `next solar eclipse` |
| Text and language | `reading time of 2000 words`, `speaking time 1500 words`, `words per minute typing 300 words in 5 minutes`, `how many syllables in beautiful`, `syllable count of elephant`, `plural of mouse`, `plural of cactus`, `what is the plural of child` |
| Geography (Earth data) | `capital of Australia`, `population of Nigeria in 2050` (UN estimate or projection, 80 % range, rank, 1950-2050 curve), `distance from Paris to Tokyo` (great circle, initial bearing, map, steps), `largest cities in Brazil`, `life expectancy in Japan` (children per woman, CO₂ per person, urban share), `GDP per capita of Germany`, `most populous countries`, `where is Timbuktu`, `Canada` (country card), `most populous countries in Africa` (rankings by continent), `compare the population of France and Germany`, `area of Canada` (land area, FAO), `population density of Japan in 2050` (80 % range), `most densely populated countries`, `largest countries in Africa` |

French queries work too (`dérivée de x^2 sin x`, `résoudre …`, `montrer par
récurrence que …`, `capitale de l'Australie`…): the French README lists them.

### Step-by-step solutions

Results that lend themselves to it carry a **Steps** button: it unfolds the
working, written in the interface language, which you can follow one step at a
time or show all at once. Adding “step by step”, “show steps”, « étape par
étape » or « pas à pas » to the query opens this panel directly.

| Computation | Working shown |
|---|---|
| Derivatives | sum, product, quotient and power rules, standard derivatives, chain rule, then simplification |
| Antiderivatives and integrals | linearity, substitution, integration by parts (cyclic too), partial fractions, standard antiderivatives, fundamental theorem for the bounds |
| Equations | isolating the unknown (ln, exponential, roots, sin/cos/tan with k ∈ ℤ), linear and quadratic (discriminant), obvious root + factoring, biquadratic equations, rational equations (excluded values) |
| Linear systems | augmented matrix and Gauss-Jordan elimination, row operations in detail |
| Limits | direct substitution, factoring a 0/0 form, L'Hôpital's rule, leading terms at infinity |
| Taylor expansions | successive derivatives, Taylor's formula |
| Matrices | determinant (2×2, cofactor expansion along a row, triangularization), inverse (2×2 formula, Gauss-Jordan) |
| Arithmetic | prime factorization by repeated division, Euclid's algorithm (gcd, lcm) |
| Expanding, factoring | binomial formula, distributivity; common factor, special products, roots of a quadratic, obvious root then division |
| Gradient | partial derivatives one at a time, the other variables held constant |
| Systems of differential equations | 2×2 linear systems: matrix form, eigenvalues and eigenvectors (real or complex), general solution |
| Differential equations | first-order linear (homogeneous solution, then a constant solution or variation of the constant), separable (constant solutions, separation, integration, explicit form and choice of the branch), constant coefficients of order n (characteristic equation and discriminant, undetermined coefficients with resonance, superposition), initial conditions; non-linear first order: Bernoulli, exact equations (after an integrating factor μ(x) or μ(y) if needed), homogeneous y' = F(y/x), y' = F(ax + by + c), Riccati (particular solution sought among simple forms), Clairaut (singular solution); second order without y (z = y') or without x (z = y' as a function of y); each general solution is checked by substitution, and becomes the answer when SymPy fails or only gives a complex form |
| Inequalities | linear (the direction flips when dividing by a negative number), absolute value (a double inequality or the union of two inequalities), sign tables of products and quotients (critical values, excluded values); the result is compared with SymPy's |
| Sums | sum of a constant term, finite geometric sums and series (convergent when \|q\| < 1), standard sums Σk, Σk², Σk³ by linearity, telescoping sums (partial fractions) |
| Polynomials and fractions | long division term by term, partial fractions (prior division, factoring the denominator, cover-up method or comparing coefficients), vertex form, simplifying a rational function (excluded values), sum of fractions (common denominator) |
| Fourier series | formulas for the coefficients, parity (integral over [0, L] doubled), sin(nπ) = 0 and cos(nπ) = (−1)^n, products of sines and cosines turned into sums, repeated integration by parts, antiderivative of e^(px) cos(kx); the values of n where the general formula does not apply (n = 1 for \|sin x\|) are given apart; each coefficient is compared with the engine's |
| Modular arithmetic and bases | modular inverse (Euclid then back-substitution for Bézout), linear congruence ax ≡ b (gcd, division, inverse), change of base (repeated division, powers of the base) |
| Analysis (more) | implicit derivative, equation of the tangent, extrema (second derivative or change of sign), area between two curves (intersection points, splitting), limits 1^∞, 0^0, ∞^0 (e^(v ln u) then L'Hôpital), Laplace transform (table, linearity, frequency shift), equations a^f = b^g (logarithms) |
| Recurrences | arithmetic, geometric and arithmetic-geometric sequences (fixed point), second-order linear recurrences (characteristic equation, double root), initial conditions |
| Limit of a sequence `u_{n+1} = g(u_n)` | g increasing between u_0 and the fixed point: bounds and monotonicity by induction, monotone convergence theorem, then ℓ = g(ℓ) |
| Proof by induction | base case, inductive step (sums, divisibility, inequalities, recurrent sequences), conclusion |
| Trigonometric identities | written in sines and cosines, common denominator, sin² + cos² = 1, factoring and cancelling, expanding, double-angle formulas; otherwise the difference of the two sides is shown to be 0 |
| Linear algebra | eigenvalues and eigenvectors (characteristic polynomial, then each eigenspace by Gaussian elimination), rank, null space (free variables) |
| Bernoulli equations | substitution z = y^(1−n), linear equation in z, back to y |
| Distances on the Earth | haversine formula (mean radius 6,371.0088 km), differences in latitude and longitude, central angle |

When no readable working is found (for example `cos(x) = x`), the button simply
does not appear.

Syntax: implicit multiplication (`2x`, `x sin x`), `^` for powers, `pi`, `e`,
`i`, `oo` (infinity), `ln`, `log_2(8)`, `|x|`, `n!`, `sin(30°)`, `a mod n`.

A word Symbolic does not know is refused (“Query not understood”) rather than
read as a product of letters: `mod` is never m·o·d. Only the usual notations stay
products of variables: groups `xy`, `xyz`, `abc`, and a coefficient followed by a
variable, `mx`, `kt`, `ax`.

## Layout

```
symbolic/
  parsing.py    safe reading of expressions ("natural" notation, whitelist)
  engine.py     entry point: order of priority of the handlers, rewriting of textbook wording
  handlers/     recognizing queries and computing the panels ("pods"), one module per topic:
                calculus.py, algebra.py, arithmetic.py, probability.py, geometry.py…;
                common.py (shared tools), generic.py (bare expression, equation, solving)
  units.py      unit conversions and physical constants
  chemistry.py  atomic masses, reading chemical formulas, balancing reactions
  geo.py        Earth's geographic data: place lookup, capitals, series, sphere
  geography.py  geography questions (capitals, population, distances, GDP, indicators)
  data/earth/   copy of Earth's data (deploy/sync_earth.py)
  plotting.py   numerical sampling for plots
  numbers.py    Roman numerals, numbers in words (French, English)
  i18n.py       language of the results: T("French text") → text in the chosen language
  locales/      English translations (en_*.py), keyed by the French text
  sandbox.py    confinement of the computing process (Landlock + seccomp)
  steps/        step-by-step solutions (calculus.py, algebra.py, arith.py, transforms.py,
                ode.py, ode_nonlinear.py, inequality.py, sums.py, polynomials.py, analysis.py, linalg.py,
                fourier.py)
  server.py     HTTP server (stdlib) + isolated execution of the queries
  static/       web interface (index.html, i18n.js, app.js, plot.js, style.css)
tests/          end-to-end tests of the engine, the confinement and the translations
tools/          check_readme.py: runs every example of both READMEs through the engine;
                golden.py: compares the answers with those of tests/golden.json;
                run_tests.py: the unit tests on every core;
                phone_audit.py: shows every example at phone width and reports what sticks out;
                handler_overlap.py: runs each query through every handler and reports those that also answer
                (shadowed by an earlier handler), errors that hide a later answer, and competing answers whose
                numbers differ (--disagree)
docs/           README screenshots
deploy/         hosting on slashbin.net (systemd service, script), synchronization with Earth
```

### Geographic data (the Earth project)

Geography answers come from the [Earth](https://github.com/fbastin/Earth)
project, so that both sites give the same figures. `deploy/sync_earth.py` copies
its data into `symbolic/data/earth/` (population and indicators as they are;
countries, cities of at least 15,000 inhabitants and capitals in a lighter
file) and the simplified coastlines and borders into `symbolic/static/world.json`
for the maps. `meta.json` keeps Earth's version and the fingerprint of each
source file:

```bash
python3 deploy/sync_earth.py ~/Earth            # copy (default: $EARTH_DIR, otherwise ~/Earth)
python3 deploy/sync_earth.py --check ~/Earth    # is the copy up to date?
```

`deploy_slashbin.sh` runs the check and warns (without blocking) when Earth has
changed. A few corrections in `symbolic/geo.py` complete Natural Earth's capital
flags: secondary capitals (Kyoto, Johannesburg, Lagos…) set aside, roles of
multiple capitals, chief towns of territories, Astana instead of Nur-Sultan.

Sources and licences: Natural Earth (public domain) and GeoNames (CC BY 4.0)
for places; United Nations, World Population Prospects 2024 (CC BY 3.0 IGO) for
population; World Bank (CC BY 4.0), IMF and OECD for GDP, with the ranges of
the pib-mondial project; Our World in Data (CC BY 4.0) for the indicators,
including the Global Carbon Project for CO₂.

### Translations

French is the source language: every text the engine displays goes through
`T("…")` (with named fields, `T("Valeur en %(x)s", x=…)`), and
`symbolic/locales/en_*.py` gives its English equivalent. The API receives the
language as `api/query?i=…&lang=en`. `tests/test_i18n.py` checks that every text
has its translation (with the same fields), that no translation is orphaned,
that a series of English answers, steps included, contains no French, and that
French answers contain no English and follow French typography (a space before
“:” and “;”). The interface texts are in `static/i18n.js`.

## Security

`sympy.parse_expr` ends with an `eval`. Symbolic:

* refuses dangerous characters and words (`__`, a dot next to a letter in any
  script, quotes, `eval`, `lambda`…), after Unicode NFKC normalization (the
  form in which Python reads identifiers), and evaluates in a namespace limited
  to a whitelist of SymPy functions, without `__builtins__`;
* runs each query in a separate process, with a time limit (≈ 20 s, killed at
  30 s, 40 s of CPU) and a memory limit (2 GB);
* on Linux, confines that process before reading the query (`sandbox.py`,
  without privileges): it closes every inherited descriptor; Landlock only lets
  it read `/usr`, Python's import paths and Symbolic's code, with no writing and
  no TCP connection; a seccomp filter forbids sockets (hence D-Bus and local
  services), `exec`, creating processes (threads remain allowed), `ptrace`, any
  action on another process of the same user (signals, including through
  `rt_sigqueueinfo`, resource limits, priority, scheduling), System V shared
  memory (that of the desktop, which Landlock does not cover), io_uring and
  keyrings. `tests/test_server.py` attempts each of these escapes in a confined
  process, harmlessly for the target if the filter let it through (signal 0,
  unchanged values), and requires a refusal;
* receives the computing process's answer as JSON, never as a pickle: a
  compromised process cannot make the server run code;
* listens only on `127.0.0.1` by default.

`--sandbox auto` (default) confines when the kernel allows it; `--sandbox required`
refuses to compute without confinement (a test computation checks it at start-up).
For a public service, use `required`, and put in front a relay that limits the
rate per address, as on slashbin.net.

## Hosting on slashbin.net

* The engine runs as a systemd user service, `symbolic.service`
  (`deploy/symbolic.service`, linked into `~/.config/systemd/user/`):
  `127.0.0.1:8031`, two computations at a time, `--sandbox required`, cgroup
  caps (2 cores, 3 GB, 64 tasks) and systemd's seccomp filters.
* In the site, `/var/www/slashbin.net/symbolic/`: `index.php` serves
  `index.html`, filling the `data-host-slot` placeholder (link back to Projects,
  in both languages) and giving the site's language (`data-host-lang`);
  `api.php` relays `api/query?i=…&lang=` to the engine, without a session, with
  at most 500 characters per query and 30 computations per minute (400 per
  hour) per address. These three files belong to the site's repository.
* `deploy/deploy_slashbin.sh` runs the tests, copies `symbolic/static/` into the
  site (without touching those three files) and restarts the service.

In a systemd *user* service, `ProtectHome=`, `ProtectSystem=` and `PrivateTmp=`
are silently ignored when AppArmor restricts unprivileged namespaces (Ubuntu
24.04): this is why the process confines itself. The Landlock calls must be
added to `SystemCallFilter=` (they are not in `@system-service`).

## Limits

No general knowledge base outside geography (history, weather, leaders,
currencies, real-time data…): such questions get a message that says so. City
populations are not dated (urban area for large cities, municipality for the
others). Steps do not cover everything: for instance neither non-linear
differential equations that fit none of the forms above, nor sums that are
neither geometric, polynomial nor telescoping; the **Steps** button then does
not appear. Formula rendering loads KaTeX from a CDN: offline, formulas show as
raw LaTeX.

## Licence

Symbolic's code and texts are under the MIT licence: see [LICENSE](LICENSE).

It does not cover the data copied from Earth, `symbolic/data/earth/` and
`symbolic/static/world.json`: they keep the licences of their sources, listed
above (section *Geographic data*); those under CC BY require crediting the
source. KaTeX, loaded from a CDN, is not distributed with Symbolic.
