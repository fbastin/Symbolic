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

### Tests

* `python3 tools/run_tests.py`: the end-to-end tests, one class per process on every core
  (`python3 -m unittest -v` runs the same ones, one at a time).
* `python3 tools/golden.py check --readme`: the reference answers, more than 4,000 queries (`tests/golden.json`),
  and every example of the READMEs and of `docs/`. Any changed answer is reported;
  `python3 tools/golden.py update` records a wanted change.
* `python3 tools/golden.py check --shift-days 200`: the same answers, with the engine's clock moved 200 days ahead.
  An answer that then changes depends on today's date: it must be marked `res.volatile = True`, or the server would
  keep a stale value in its cache.
* `python3 tools/verify.py` runs the first two and remembers the fingerprint of the files of a version that passed
  them: the same version is not checked twice (`SYMBOLIC_FORCE_CHECKS=1` runs everything).
  `deploy/deploy_slashbin.sh` publishes nothing if it fails.

GitHub runs these three checks on every push to `main`, in parallel and each of the last two in two halves
(`--shard 0/2`, `--shard 1/2`), with the versions of Ubuntu 24.04's packages (`.github/ci-requirements.txt`,
`.github/workflows/tests.yml`).

## What it can do

A few examples per theme; the full list, more than 900 queries, is in [docs/examples.md](docs/examples.md).

| Area | Examples |
|---|---|
| Calculus | `x^3 - 3x`, `f(x) = x^2 + 1, f(3)`, `derivative of x^2 sin x`, `integrate sin(x)^2 from 0 to pi`, `limit of (1+1/n)^n as n -> oo`, `sum of 1/n^2 for n from 1 to oo` |
| Algebra and equations | `solve x^3 - 6x^2 + 11x - 6 = 0`, `truth table of p and (q or not r)`, `{1, 2, 3} ∪ {3, 4}`, `factor x^4 - 1`, `divide x^3 - 2x^2 + 4 by x - 3`, `[[2,1],[1,3]]` |
| Geometry and plots | `area of a circle of radius 3 cm`, `distance from (1,2) to (4,6)`, `foci of the ellipse x^2/25 + y^2/9 = 1`, `convert 150 degrees to radians`, `plot sin(x), cos(x) from -pi to pi`, `plot sin(x) cos(y) in 3D` |
| Numbers | `360`, `highest common factor of 84 and 120`, `(2 + 3i)/(1 - i)`, `17^100 mod 13`, `primitive root mod 7`, `3.75 in words` |
| Probability and statistics | `statistics of 2, 4, 4, 4, 5, 5, 7, 9`, `linear regression of (1, 2), (2, 4), (3, 5), (4, 4), (5, 6)`, `P(X = 3) for X ~ B(10, 0.5)`, `probability of rolling 7 with two dice`, `10 choose 3`, `permutation (1 2 3)(2 3)` |
| Numerical methods and computing | `y'' + sin(y) = 0, y(0) = 1, y'(0) = 0 numerically from 0 to 10`, `newton's method for x^3 - 2 = 0`, `fixed point of cos(x)`, `maximize 3x + 2y subject to x + y <= 4, x + 3y <= 6, x >= 0, y >= 0`, `simplex method max z = 3x + 5y s.t. x <= 4, 2y <= 12, 3x + 2y <= 18`, `Gaussian elimination x + y + z = 6, 2x - y + z = 3, x + 2y - z = 2` |
| Science | `kinetic energy of a 2 kg mass at 3 m/s`, `speed of light`, `molar mass of CuSO4·5H2O`, `wavelength of a 440 Hz sound in air`, `RC time constant R = 10 kΩ, C = 100 µF`, `Bernoulli equation v1 = 2 m/s v2 = 6 m/s P1 = 200 kPa` |
| Finance and business | `15% tip on 80`, `compound interest 1000 at 5% for 10 years`, `NPV of -1000, 300, 400, 500 at 5%`, `bond price face 1000 coupon 5% 10 years yield 6%`, `present value of 1000 per year for 5 years at 8%`, `increase 80 by 15%` |
| Everyday life | `100 km/h to m/s`, `what day of the week was July 4, 1776`, `business days between January 1 2027 and March 31 2027 in the US`, `BMI for 70 kg and 1.75 m`, `paint for a wall 12 ft by 8 ft two coats`, `due date last period March 1 2027` |
| Homework | `find the derivative of f(x) = (2x + 1)/(x - 3)`, `u_0 = 2, u_{n+1} = sqrt(u_n + 6), limit`, `v_n = u_n - 4 where u_{n+1} = 0.5 u_n + 2, show that v is geometric`, `equation of the plane through (1, 0, 0) with normal vector (1, 2, 3)`, `average annual growth rate for a 50 % increase over 5 years`, `substitution u = sqrt(x) in the integral of 1/(1 + sqrt(x))` |
| Geography | `capital of Australia`, `population of Nigeria in 2050`, `distance from Paris to Tokyo`, `largest cities in Brazil`, `life expectancy in Japan`, `GDP per capita of Germany` |

French queries work too (`dérivée de x^2 sin x`, `résoudre …`, `montrer par
récurrence que …`, `capitale de l'Australie`…): [docs/exemples.md](docs/exemples.md) lists them.

### Step-by-step solutions

Results that lend themselves to it carry a **Steps** button: it unfolds the
working, written in the interface language, which you can follow one step at a
time or show all at once. Adding “step by step”, “show steps”, “étape par
étape”, “pas à pas” or “étapes:” to the query opens this panel directly.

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

A LaTeX formula can be pasted as it is, with or without `$`:
`\prod_{n=1}^{\infty} \frac{n-1}{n}`, `\int_0^1 x^2 \, dx`, `pmatrix` matrices,
`cases` systems. An unknown command is refused by name.

A word Symbolic does not know is refused (“Query not understood”) rather than
read as a product of letters: `mod` is never m·o·d. Only the usual notations stay
products of variables: groups `xy`, `xyz`, `abc`, and a coefficient followed by a
variable, `mx`, `kt`, `ax`.

## Layout

```
symbolic/
  latex_input.py  LaTeX formulas rewritten in Symbolic's syntax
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
tools/          check_readme.py: runs every example of both READMEs and of docs/ through the engine;
                golden.py: compares the answers with those of tests/golden.json;
                run_tests.py: the unit tests on every core;
                verify.py: run_tests.py then golden.py check --readme, once per version of the files;
                phone_audit.py: shows every example at phone width and reports what sticks out;
                handler_overlap.py: runs each query through every handler and reports those that also answer
                (shadowed by an earlier handler), errors that hide a later answer, and competing answers whose
                numbers differ (--disagree)
docs/           README screenshots; examples.md and exemples.md: the full list of examples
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
