"""English for the step-by-step prime factorisation and Euclid's algorithm (steps/arith.py)."""

EN = {
    "On divise successivement par les nombres premiers 2, 3, 5, 7… tant que c'est possible.":
        "Divide repeatedly by the primes 2, 3, 5, 7, … as long as possible.",
    r"Le dernier quotient \(%(q)s\) est un nombre premier.": r"The last quotient \(%(q)s\) is prime.",
    r"Le quotient restant \(%(q)s\) n'a aucun diviseur premier \(\leq \sqrt{%(q)s} \approx %(b)s\) : il est premier.":
        r"The remaining quotient \(%(q)s\) has no prime divisor \(\leq \sqrt{%(q)s} \approx %(b)s\), so it is prime.",
    "On regroupe les facteurs identiques :": "Combine repeated factors:",
    r"Algorithme d'Euclide : on remplace \((a, b)\) par \((b, r)\) où \(r\) est le reste de la division "
    r"de \(a\) par \(b\), jusqu'à obtenir un reste nul.":
        r"Euclidean algorithm: replace \((a, b)\) with \((b, r)\), where \(r\) is the remainder when \(a\) "
        r"is divided by \(b\), until the remainder is zero.",
    "Le pgcd est le dernier reste non nul :": "The gcd is the last nonzero remainder:",
    r"\operatorname{pgcd}(%(a)s, %(b)s) = %(g)s": r"\gcd(%(a)s, %(b)s) = %(g)s",
    r"Et \(\operatorname{ppcm}(a, b) = \frac{ab}{\operatorname{pgcd}(a, b)}\) :":
        r"And \(\operatorname{lcm}(a, b) = \frac{ab}{\gcd(a, b)}\):",
    r"\operatorname{ppcm}(%(a)s, %(b)s) = \frac{%(a)s \times %(b)s}{%(g)s} = %(l)s":
        r"\operatorname{lcm}(%(a)s, %(b)s) = \frac{%(a)s \times %(b)s}{%(g)s} = %(l)s",
}
