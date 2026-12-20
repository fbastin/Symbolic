"""English for symbolic/steps/calculus.py (derivatives, integrals, limits, Taylor series)."""

EN = {
    # ------------------------------------------------------------ derivatives
    "La dérivée d'une constante est nulle.": "The derivative of a constant is zero.",
    "La dérivée de %(x)s est 1.": "The derivative of %(x)s is 1.",
    "Règle de la somme : on dérive chaque terme séparément.": "Sum rule: differentiate each term separately.",
    r"Facteur constant : \(\left(c\,u\right)' = c\,u'\) avec \(c = %(c)s\).":
        r"Constant multiple rule: \(\left(c\,u\right)' = c\,u'\) with \(c = %(c)s\).",
    r"Règle du quotient : \(\left(\frac{u}{v}\right)' = \frac{u'v - uv'}{v^2}\) avec \(u = %(u)s\) et \(v = %(v)s\).":
        r"Quotient rule: \(\left(\frac{u}{v}\right)' = \frac{u'v - uv'}{v^2}\) with \(u = %(u)s\) and \(v = %(v)s\).",
    r"Règle du produit : \((u\,v)' = u'\,v + u\,v'\) avec \(u = %(u)s\) et \(v = %(v)s\).":
        r"Product rule: \((u\,v)' = u'\,v + u\,v'\) with \(u = %(u)s\) and \(v = %(v)s\).",
    r"Règle de la puissance : \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) avec \(n = %(n)s\) "
    r"(on écrit \(\sqrt{u} = u^{1/2}\)).":
        r"Power rule: \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) with \(n = %(n)s\) (writing \(\sqrt{u} = u^{1/2}\)).",
    r"Règle de la puissance : \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) avec \(n = %(n)s\).":
        r"Power rule: \(\frac{d}{dx} x^{n} = n\,x^{n-1}\) with \(n = %(n)s\).",
    r"Dérivée d'une puissance composée : \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) avec "
    r"\(u = %(u)s\) et \(n = %(n)s\) (on écrit \(\sqrt{u} = u^{1/2}\)).":
        r"General power rule: \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) with "
        r"\(u = %(u)s\) and \(n = %(n)s\) (writing \(\sqrt{u} = u^{1/2}\)).",
    r"Dérivée d'une puissance composée : \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) avec "
    r"\(u = %(u)s\) et \(n = %(n)s\).":
        r"General power rule: \(\left(u^{n}\right)' = n\,u^{n-1}\,u'\) with \(u = %(u)s\) and \(n = %(n)s\).",
    r"\(\frac{d}{dx} a^{x} = a^{x} \ln a\) avec \(a = %(a)s\).":
        r"\(\frac{d}{dx} a^{x} = a^{x} \ln a\) with \(a = %(a)s\).",
    r"\(\left(a^{u}\right)' = a^{u} \ln(a)\, u'\) avec \(a = %(a)s\) et \(u = %(u)s\).":
        r"\(\left(a^{u}\right)' = a^{u} \ln(a)\, u'\) with \(a = %(a)s\) and \(u = %(u)s\).",
    r"Base et exposant dépendent de %(x)s : on écrit \(%(f)s = e^{%(w)s}\).":
        r"Both the base and the exponent depend on %(x)s: write \(%(f)s = e^{%(w)s}\).",
    "Dérivée usuelle.": "Standard derivative.",
    r"Dérivée d'une fonction composée : \(\left(f(u)\right)' = f'(u)\,u'\) avec "
    r"\(f(t) = %(f)s\), \(f'(t) = %(fp)s\) et \(u = %(u)s\).":
        r"Chain rule: \(\left(f(u)\right)' = f'(u)\,u'\) with "
        r"\(f(t) = %(f)s\), \(f'(t) = %(fp)s\), and \(u = %(u)s\).",
    "Dérivée calculée directement.": "Derivative computed directly.",
    "Dérivée n° %(k)s :": "Derivative of order %(k)s:",
    "On simplifie :": "Simplify:",
    "Résultat :": "Result:",

    # ------------------------------------------------------------ antiderivatives
    "Primitive usuelle du sinus.": "Standard antiderivative of sine.",
    "Primitive usuelle du cosinus.": "Standard antiderivative of cosine.",
    "Primitive usuelle de l'exponentielle.": "Standard antiderivative of the exponential.",
    r"Primitive usuelle : \(\int \frac{1}{u}\,du = \ln|u|\).":
        r"Standard antiderivative: \(\int \frac{1}{u}\,du = \ln|u|\).",
    r"Primitive de la forme \(\int \frac{dx}{a + b x^2}\) : on obtient un arc tangente.":
        r"Integral of the form \(\int \frac{dx}{a + b x^2}\): the result is an arctangent.",
    r"Primitive usuelle : \(\int \frac{dx}{\sqrt{1 - x^2}} = \arcsin x\).":
        r"Standard antiderivative: \(\int \frac{dx}{\sqrt{1 - x^2}} = \arcsin x\).",
    r"Primitive usuelle : \(\int \frac{dx}{\cos^2 x} = \tan x\).":
        r"Standard antiderivative: \(\int \frac{dx}{\cos^2 x} = \tan x\).",
    r"Primitive usuelle : \(\int \frac{dx}{\sin^2 x} = -\cot x\).":
        r"Standard antiderivative: \(\int \frac{dx}{\sin^2 x} = -\cot x\).",
    "Primitive usuelle du sinus hyperbolique.": "Standard antiderivative of the hyperbolic sine.",
    "Primitive usuelle du cosinus hyperbolique.": "Standard antiderivative of the hyperbolic cosine.",
    "Primitive d'une racine de trinôme (formule usuelle).":
        "Antiderivative of the square root of a quadratic (standard formula).",
    "Primitive exprimée avec la fonction d'erreur erf.": "Antiderivative expressed with the error function erf.",
    r"Intégrale d'une constante : \(\int c\,d%(v)s = c\,%(v)s\).":
        r"Integral of a constant: \(\int c\,d%(v)s = c\,%(v)s\).",
    r"On sort le facteur constant %(c)s : \(\int c\,f\,d%(v)s = c \int f\,d%(v)s\).":
        r"Factor out the constant %(c)s: \(\int c\,f\,d%(v)s = c \int f\,d%(v)s\).",
    r"Primitive usuelle : \(\int \frac{1}{%(v)s}\,d%(v)s = \ln|%(v)s|\).":
        r"Standard antiderivative: \(\int \frac{1}{%(v)s}\,d%(v)s = \ln|%(v)s|\).",
    r"Règle de la puissance : \(\int %(v)s^{n}\,d%(v)s = \frac{%(v)s^{n+1}}{n+1}\) avec \(n = %(n)s\).":
        r"Power rule: \(\int %(v)s^{n}\,d%(v)s = \frac{%(v)s^{n+1}}{n+1}\) with \(n = %(n)s\).",
    "Linéarité de l'intégrale : on intègre chaque terme séparément.":
        "Linearity of integration: integrate each term separately.",
    r"L'intégrale devient \(\int %(f)s\,du\).": r"The integral becomes \(\int %(f)s\,du\).",
    r"Changement de variable : on pose \(u = %(u)s\), d'où \(du = %(du)s\,d%(v)s\).":
        r"Substitution: let \(u = %(u)s\), so \(du = %(du)s\,d%(v)s\).",
    r"On revient à la variable %(v)s en remplaçant \(u\) par %(u)s :":
        r"Return to the variable %(v)s by replacing \(u\) with %(u)s:",
    r"Calcul de \(v = \int %(dv)s\,d%(v)s\) :": r"Compute \(v = \int %(dv)s\,d%(v)s\):",
    r"Il reste à calculer \(\int v\,du = \int %(f)s\,d%(v)s\) :":
        r"It remains to compute \(\int v\,du = \int %(f)s\,d%(v)s\):",
    r"Intégration par parties : \(\int u\,dv = u\,v - \int v\,du\) avec \(u = %(u)s\) "
    r"et \(dv = %(dv)s\,d%(v)s\).":
        r"Integration by parts: \(\int u\,dv = u\,v - \int v\,du\) with \(u = %(u)s\) "
        r"and \(dv = %(dv)s\,d%(v)s\).",
    r"Intégration par parties avec \(u = %(u)s\) et \(dv = %(dv)s\,d%(v)s\).":
        r"Integration by parts with \(u = %(u)s\) and \(dv = %(dv)s\,d%(v)s\).",
    r"On retrouve l'intégrale de départ \(I\) : \(I = \ldots + (%(c)s)\,I\). "
    r"On regroupe les \(I\) et on divise par \(%(d)s\).":
        r"The original integral \(I\) reappears: \(I = \ldots + (%(c)s)\,I\). "
        r"Collect the \(I\) terms and divide by \(%(d)s\).",
    "Intégration par parties répétée (méthode cyclique).": "Repeated integration by parts (cyclic method).",
    r"On décompose en éléments simples : \(%(f)s = %(g)s\).": r"Partial fraction decomposition: \(%(f)s = %(g)s\).",
    r"On réécrit l'intégrande : \(%(f)s = %(g)s\).": r"Rewrite the integrand: \(%(f)s = %(g)s\).",
    "On met le trinôme sous forme canonique.": "Complete the square.",
    r"Substitution trigonométrique : \(%(v)s = %(f)s\).": r"Trigonometric substitution: \(%(v)s = %(f)s\).",
    "Primitive usuelle.": "Standard antiderivative.",
    "On ajoute une constante d'intégration :": "Add the constant of integration:",
    r"Théorème fondamental de l'analyse : \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\).":
        r"Fundamental theorem of calculus: \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\).",
    r"Théorème fondamental de l'analyse : \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\) "
    r"(aux bornes infinies, on prend les limites).":
        r"Fundamental theorem of calculus: \(\int_a^b f(%(x)s)\,d%(x)s = F(b) - F(a)\) "
        r"(at an infinite bound, take the limit).",

    # ------------------------------------------------------------ limits
    r"La fonction est continue en \(%(x)s = %(a)s\) : on remplace directement.":
        r"The function is continuous at \(%(x)s = %(a)s\): substitute directly.",
    "Pour un polynôme, la limite à l'infini est celle du terme de plus haut degré %(t)s.":
        "For a polynomial, the limit at infinity is that of the leading term %(t)s.",
    "Fraction rationnelle en l'infini : on ne garde que les termes de plus haut degré %(n)s et %(d)s.":
        "Rational function at infinity: keep only the leading terms %(n)s and %(d)s.",
    r"Forme indéterminée \(\frac{0}{0}\) : on factorise le numérateur et le dénominateur.":
        r"Indeterminate form \(\frac{0}{0}\): factor the numerator and the denominator.",
    "Après simplification par le facteur commun (qui s'annule en %(a)s) :":
        "After canceling the common factor (which vanishes at %(a)s):",
    r"Forme indéterminée \(%(form)s\) : règle de L'Hôpital, "
    r"\(\lim \frac{u}{v} = \lim \frac{u'}{v'}\) avec \(u' = %(du)s\) et \(v' = %(dv)s\).":
        r"Indeterminate form \(%(form)s\): L'Hôpital's rule, "
        r"\(\lim \frac{u}{v} = \lim \frac{u'}{v'}\) with \(u' = %(du)s\) and \(v' = %(dv)s\).",
    "On calcule la nouvelle limite :": "Compute the new limit:",
    r"Le numérateur tend vers %(n)s et le dénominateur vers \(0\) : "
    r"la fonction tend vers l'infini ; le signe du dénominateur donne %(res)s.":
        r"The numerator tends to %(n)s and the denominator to \(0\): "
        r"the function tends to infinity; the sign of the denominator gives %(res)s.",
    "Conclusion :": "Conclusion:",

    # ------------------------------------------------------------ Taylor series
    r"Formule de Taylor à l'ordre %(n)s en \(%(x)s = %(a)s\) :": r"Taylor formula of order %(n)s at \(%(x)s = %(a)s\):",
    "On calcule les dérivées successives et leur valeur en %(a)s :":
        "Compute the successive derivatives and their values at %(a)s:",
    "On remplace dans la formule :": "Substitute into the formula:",
    "Après simplification :": "After simplification:",
}
