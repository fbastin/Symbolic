"""English for the step-by-step solutions of non-linear differential equations: exact equations and integrating
factors, homogeneous equations, y' = f(ax + by + c), Riccati and Clairaut equations, reduction of the order."""

EN = {
    # exact equations
    "On écrit l'équation sous la forme %(f)s :": "We write the equation in the form %(f)s:",
    "Elle n'est pas exacte :": "It is not exact:",
    "Le rapport %(r)s ne dépend que de %(v)s : un facteur intégrant est":
        "The ratio %(r)s depends on %(v)s only: an integrating factor is",
    "On multiplie l'équation par %(mu)s :": "We multiply the equation by %(mu)s:",
    "L'équation est exacte :": "The equation is exact:",
    "On cherche %(F)s telle que %(a)s et %(b)s. En intégrant M par rapport à %(v)s :":
        "We look for %(F)s such that %(a)s and %(b)s. Integrating M with respect to %(v)s:",
    "On dérive par rapport à %(y)s et on identifie avec N :": "We differentiate with respect to %(y)s and match with N:",
    "Les solutions sont les courbes de niveau %(f)s :": "The solutions are the level curves %(f)s:",
    "Équation rendue exacte par un facteur intégrant": "Equation made exact by an integrating factor",
    "Solution du problème de Cauchy, sous forme implicite :": "Solution of the initial value problem, in implicit form:",
    # homogeneous equations
    "Équation homogène : %(f)s ne dépend que du rapport %(r)s.": "Homogeneous equation: %(f)s depends only on the ratio %(r)s.",
    "On se place sur %(i)s.": "We work on %(i)s.",
    "On pose %(v)s, soit %(y)s ; alors %(d)s et l'équation devient :":
        "Let %(v)s, that is %(y)s; then %(d)s and the equation becomes:",
    "Équation à variables séparables en %(v)s :": "Separable equation in %(v)s:",
    "On revient à %(v)s ; les solutions vérifient, sous forme implicite :":
        "Back to %(v)s; the solutions satisfy, in implicit form:",
    # y' = f(ax + by + c)
    "Le second membre ne dépend que de %(u)s :": "The right-hand side depends on %(u)s only:",
    "On pose %(u)s ; alors %(d)s et l'équation devient :": "Let %(u)s; then %(d)s and the equation becomes:",
    "Équation à variables séparables en %(u)s :": "Separable equation in %(u)s:",
    "Équation de la forme %(f)s": "Equation of the form %(f)s",
    # Riccati
    "Équation de Riccati %(f)s :": "Riccati equation %(f)s:",
    "On cherche une solution particulière simple, de la forme %(t)s. En remplaçant et en identifiant :":
        "We look for a simple particular solution of the form %(t)s. Substituting and matching coefficients:",
    "On pose %(s)s : les termes sans %(z)s se simplifient et %(z)s vérifie une équation linéaire :":
        "Let %(s)s: the terms without %(z)s cancel and %(z)s satisfies a linear equation:",
    "On revient à %(y)s (la solution particulière %(y1)s est aussi solution) :":
        "Back to %(y)s (the particular solution %(y1)s is also a solution):",
    # Clairaut
    "Équation de Clairaut %(f)s, avec %(g)s :": "Clairaut equation %(f)s, with %(g)s:",
    "Équation de Clairaut": "Clairaut equation",
    "On dérive les deux membres :": "We differentiate both sides:",
    "Si %(c)s, %(d)s est une constante %(C)s : on obtient une famille de droites.":
        "If %(c)s, %(d)s is a constant %(C)s: this gives a family of straight lines.",
    "Sinon, %(c)s donne %(p)s : c'est la solution singulière, enveloppe de ces droites.":
        "Otherwise, %(c)s gives %(p)s: this is the singular solution, the envelope of these lines.",
    # reduction of the order
    "%(y)s n'apparaît pas : on pose %(p)s, et l'équation devient du premier ordre en %(q)s :":
        "%(y)s does not appear: let %(p)s, and the equation becomes a first-order equation in %(q)s:",
    "%(x)s n'apparaît pas : on pose %(p)s, vue comme fonction de %(y)s, d'où %(d)s (avec %(q)s). "
    "Hors des fonctions constantes (%(z)s), qui sont solutions, l'équation devient :":
        "%(x)s does not appear: let %(p)s, seen as a function of %(y)s, so that %(d)s (with %(q)s). "
        "Apart from the constant functions (%(z)s), which are solutions, the equation becomes:",
    "%(x)s n'apparaît pas : on pose %(p)s, vue comme fonction de %(y)s, d'où %(d)s (avec %(q)s). "
    "L'équation devient :":
        "%(x)s does not appear: let %(p)s, seen as a function of %(y)s, so that %(d)s (with %(q)s). "
        "The equation becomes:",
    "On résout cette équation du premier ordre :": "We solve this first-order equation:",
    "On intègre %(p)s :": "We integrate %(p)s:",
    "On intègre %(p)s, en se plaçant dans le cas %(c)s :": "We integrate %(p)s, taking the case %(c)s:",
    "Il reste l'équation du premier ordre %(e)s :": "There remains the first-order equation %(e)s:",
    "Il reste l'équation du premier ordre %(e)s ; on se place dans le cas %(c)s :":
        "There remains the first-order equation %(e)s; we take the case %(c)s:",
    "Équation d'ordre 2 sans %(y)s : on pose %(p)s": "Second-order equation without %(y)s: let %(p)s",
    "Équation autonome d'ordre 2 : on pose %(p)s, fonction de %(y)s":
        "Autonomous second-order equation: let %(p)s, a function of %(y)s",
    "si %(c)s": "if %(c)s",
    "Solutions :": "Solutions:",
    # initial conditions
    "Pour rester dans les réels près de %(x)s, on écrit %(l)s :": "To stay real near %(x)s, we write %(l)s:",
    "%(s)s vérifie aussi ces conditions : la solution n'est pas unique.":
        "%(s)s also satisfies these conditions: the solution is not unique.",
}
