"""The query handlers, one module per topic.

A handler takes the query and the :class:`~symbolic.handlers.common.Result` being built, adds pods and returns
True when the query is its own; :data:`symbolic.engine.HANDLERS` tries them in order of priority. A module
imports only from ``common``, ``generic`` and the modules it needs, never in a circle.

- ``common``: What every handler shares: time limits, formatting of numbers and formulas, the Result being built,
  query cleanup and small parsing helpers.
- ``generic``: The pods of a bare expression, number, matrix, equation or inequality, and the solve command: what is
  shown when no specific command matches.
- ``algebra``: Algebra: simplify, expand, factor, partial fractions, polynomial division and tools, orthogonal
  polynomials, trigonometric formulas.
- ``arithmetic``: Arithmetic and number theory: digits, primes, divisors, gcd, modular arithmetic, equations in
  integers, bases, repeating decimals, integer functions, bits.
- ``calculus``: Calculus: derivatives, integrals, limits, sums and series, convergence, Taylor expansions, areas and
  volumes, equivalents.
- ``chemistry``: Chemistry: molar masses, reactions, element cards, pH and concentrations; lycée chemistry: progress
  tables and limiting reagent, dilution, titration, Beer-Lambert, yield, pKa and buffers.
- ``complex_analysis``: Complex analysis: singularities and residues, Laurent series (at a point or on an annulus),
  contour integrals by the residue theorem, holomorphy and Cauchy-Riemann, harmonic conjugates, principal values.
- ``complex_numbers``: Complex numbers: algebraic, polar and exponential forms, modulus and argument, n-th roots.
- ``dates``: Dates: days between dates, weekdays, adding durations, Easter, Fridays the 13th.
- ``everyday``: Everyday questions: percentages, rounding, Roman numerals, angle and number conversions, interest
  and loans, clock time, sharing, greetings, and phrasings handed to other handlers.
- ``exercises``: Textbook exercises (French lycée and first year): vectors and planes, complex loci, integrals,
  sums, counting, probability, rates, auxiliary sequences.
- ``functions``: Studying a function: domain, zeros, sign, extrema, variations, asymptotes, tangent, inverse,
  user-defined functions « f(x) = … ».
- ``geometry``: Geometry: areas and volumes of shapes, triangles, polygons, analytic geometry, lines, planes and
  spheres.
- ``homework``: Homework wording (US, UK and French classes): lines and graphs, functions, identities, triangles,
  polar coordinates, conics, formulas, calculus and statistics questions.
- ``induction``: Proofs by induction (« par récurrence »): sums, divisibility, inequalities, sequences.
- ``linear_algebra``: Linear algebra: vectors, matrices, matrix equations, projections, rank, kernel, bases;
  bilinear algebra: quadratic forms (Gauss reduction, signature), orthogonal diagonalization, orthogonal
  projections, Gram matrices, inner products and Gram-Schmidt for functions.
- ``logic_sets``: Propositional logic (truth tables, normal forms) and sets and intervals.
- ``multivariable``: Several variables: partial derivatives, gradient, critical points, multiple integrals, limits
  in two variables, Taylor series, line integrals, double integrals over discs in polar coordinates.
- ``numerical``: Numerical methods: numerical requests, ODEs solved numerically, Newton's method, quadrature, linear
  programming.
- ``ode``: Differential equations: single equations and systems, equilibria and phase portraits.
- ``physics``: Physics: temperatures, units and constants, photons, everyday physics formulas; lycée physics: waves,
  sound levels, optics, Newton's second law, momentum, electric fields.
- ``plots``: Plots: graphs of functions and curves, parametric and polar curves, level curves, vector fields, slope
  fields, parametric surfaces.
- ``probability``: Probability: distributions, counting, dice, probability trees, conditional probability.
- ``sequences``: Sequences: arithmetic and geometric sequences, recurrences, guessing a rule, sums of the first
  integers.
- ``statistics``: Statistics: summaries of data, quartiles, regression, confidence intervals, tests.
- ``transforms``: Integral transforms (Laplace, Fourier) and Fourier series: named signals, piecewise functions,
  cosine and sine series, Dirichlet's theorem, Parseval's identity.
"""
