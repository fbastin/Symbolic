"""Query engine: a (French or English) query -> a list of result "pods".

``answer(query)`` is the single entry point. Each pod is a dict::

    {"title": str, "items": [{"latex", "text", "caption"?}], "plot": {...}?, "primary": bool}

The handlers live in :mod:`symbolic.handlers`, one module per topic; this module holds their order of priority
(``HANDLERS``), the rewriting of textbook wording and the entry point.
"""

from __future__ import annotations

import re
import time

from .geography import handle_geography, handle_place_card
from . import i18n
from .i18n import T
from .latex_input import from_latex
from .parsing import ParseError
from .handlers.common import clean_query, examples_hint, HANDLERS, Result, time_limit, Timeout, TOTAL_BUDGET
from .handlers.generic import handle_generic, handle_solve
from .handlers.algebra import (handle_algebra_measurement, handle_algebra_commands, handle_algebra_extras, handle_discriminant,
                               handle_polynomial_tools, handle_transform, handle_trig_extras, _orthogonal_polynomial)
from .handlers.arithmetic import (_bit_operations, handle_arithmetic_extras, handle_bases, handle_digits,
                                  handle_integer_equation, handle_integer_functions, handle_math_constant,
                                  handle_modular, handle_number_extras, handle_number_phrases, handle_number_property,
                                  handle_number_theory_extras, handle_number_theory_more, handle_repeating)
from .handlers.calculus import (handle_calculus_methods, handle_analysis_extras, handle_analysis_more, handle_area_between, handle_area_under,
                                handle_derivative, handle_equivalent, handle_integral, handle_limit, handle_mean_value,
                                handle_nth_derivative, handle_radius, handle_revolution, handle_series,
                                handle_series_convergence, handle_sum, _infinite_product, _special_function_value)
from .handlers.chemistry import handle_chemistry_kinetics, handle_chemistry_calc, handle_chemistry, handle_chemistry_lycee, handle_element, handle_solutions
from .handlers.complex_analysis import handle_complex_analysis
from .handlers.complex_numbers import handle_complex_forms, handle_complex_parts, handle_nth_roots
from .handlers.computing import handle_computing
from .handlers.practical import handle_practical
from .handlers.checkdigits import handle_check_digits
from .handlers.voting import handle_voting
from .handlers.puzzles import handle_puzzles
from .handlers.calendars import handle_calendars
from .handlers.home import handle_home
from .handlers.everyday_physics import handle_everyday_physics
from .handlers.molecular import handle_molecular
from .handlers.health_kitchen import handle_health_kitchen
from .handlers.gambling import handle_gambling
from .handlers.wordplay import handle_wordplay
from .handlers.language import handle_language
from .handlers.print_photo_geo import handle_print_photo_geo
from .handlers.dates import _fridays_13th, handle_date_extras, handle_dates
from .handlers.everyday import (handle_word_problems, handle_finance_more, handle_angle_conversion, handle_compound_interest, handle_everyday_conversions, handle_everyday_extras,
                                handle_everyday_more, handle_everyday_phrasings, handle_fraction_of, handle_greeting,
                                handle_loan, handle_number_conversions, handle_out_of_scope, handle_percentages,
                                handle_present_value, handle_rephrasings, handle_roman_input, handle_rounding)
from .handlers.exercises import handle_exercises
from .handlers.functions import (handle_extremum, handle_full_study, handle_function_definition, handle_function_extras,
                                 handle_function_study, handle_variations)
from .handlers.geometry import (handle_solids_space, handle_analytic_geometry, handle_geometry, handle_geometry_extras, handle_geometry_radii, handle_line_tools,
                                handle_golden_rectangle, handle_right_triangle, handle_polygon_angles, handle_triangle_sides, _planes_intersection, _sphere_questions)
from .handlers.homework import handle_homework
from .handlers.notation26 import handle_notation26
from .handlers.notation27 import handle_notation27
from .handlers.induction import handle_induction
from .handlers.linear_algebra import (handle_bilinear, handle_linear_algebra_exercises, handle_linear_algebra_extras, handle_linear_algebra_more,
                                      handle_matrix_command, handle_matrix_equation, handle_matrix_extras,
                                      handle_projection, handle_special_matrix, handle_vectors)
from .handlers.logic_sets import handle_logic, handle_sets, handle_shortest_path
from .handlers.discrete import handle_algorithms, handle_coding, handle_counting_principles, handle_cryptography, handle_graphs
from .handlers.inference import handle_inference, handle_inference_more, handle_time_series
from .handlers.learning import handle_learning
from .handlers.round26b import handle_round26b
from .handlers.round27b import handle_round27b
from .handlers.round27c import handle_round27c
from .handlers.multivariable import (handle_multiple_integral, handle_vector_calculus, handle_multivariable, handle_polar_integral, handle_multivariate_series,
                                     _line_integral)
from .handlers.markets import handle_market_finance
from .handlers.economics import handle_economics
from .handlers.biology import handle_biology
from .handlers.engineering import handle_engineering_physics
from .handlers.music import handle_music
from .handlers.sport import handle_sport
from .handlers.weather import handle_weather
from .handlers.ephemerides import handle_ephemerides
from .handlers.operations import handle_operations_research
from .handlers.signals import handle_signals_electronics
from .handlers.numerical import handle_linear_programming, handle_newton, handle_numerical_methods, handle_quadrature, split_numeric_request
from .handlers.ode import handle_ode, handle_ode_methods, handle_ode_system
from .handlers.physics import (handle_astronomy, handle_thermo_circuits, handle_physics_modern, handle_constant, handle_photon, handle_wave_relation, handle_physics, handle_physics_formulas, handle_physics_lycee, handle_physics_more, handle_temperature,
                               handle_units)
from .handlers.plots import _contour_plot, handle_curves, handle_parametric_surface, handle_plot, handle_vector_field
from .handlers.probability import (_distribution_quantile, handle_p_value, handle_counting, handle_counting_extras, handle_dice,
                                   handle_probability, handle_probability_extras, _surjections_multisets)
from .handlers.sequences import handle_first_sums, handle_generating_function, handle_recurrence, handle_sequences, _sequence_from_terms
from .handlers.statistics import (_chi_square_independence, handle_coins, handle_confidence_interval, handle_covariance,
                                  handle_quartiles, handle_regression, handle_statistics, handle_statistics_more,
                                  handle_stats_extras)
from .handlers.transforms import handle_fourier_series, handle_integral_transforms


# ================================================================== the handlers, in order of priority

def handle_early_requests(q, res):
    """Strictly anchored requests from several topics, tried before almost every other handler: they must not
    catch what the general handlers already answer."""
    low = q.lower().replace("’", "'").strip()
    return (_infinite_product(low, res) or _sequence_from_terms(q, low, res) or _orthogonal_polynomial(low, res)
            or _special_function_value(low, res) or _surjections_multisets(low, res) or _distribution_quantile(low, res)
            or _chi_square_independence(q, low, res) or _fridays_13th(low, res) or _bit_operations(q, low, res)
            or _planes_intersection(low, res) or _sphere_questions(low, res) or _line_integral(q, low, res)
            or _contour_plot(q, low, res))


HANDLERS[:] = [
    handle_temperature,
    handle_greeting,
    handle_weather,
    handle_ephemerides,
    handle_print_photo_geo,
    handle_geography,
    handle_out_of_scope,
    handle_early_requests,
    handle_round26b,
    handle_round27b,
    handle_round27c,
    handle_induction,
    handle_exercises,
    handle_homework,
    handle_notation26,
    handle_notation27,
    handle_number_theory_extras,
    handle_number_theory_more,
    handle_counting_extras,
    handle_statistics_more,
    handle_everyday_phrasings,
    handle_rephrasings,
    handle_everyday_more,
    handle_everyday_extras,
    handle_everyday_conversions,
    handle_health_kitchen,
    handle_operations_research,
    handle_signals_electronics,
    handle_check_digits,
    handle_practical,
    handle_computing,
    handle_voting,
    handle_puzzles,
    handle_gambling,
    handle_wordplay,
    handle_language,
    handle_graphs,
    handle_counting_principles,
    handle_coding,
    handle_algorithms,
    handle_inference,
    handle_inference_more,
    handle_physics_modern,
    handle_chemistry_calc,
    handle_finance_more,
    handle_word_problems,
    handle_solids_space,
    handle_calculus_methods,
    handle_algebra_measurement,
    handle_market_finance,
    handle_thermo_circuits,
    handle_chemistry_kinetics,
    handle_numerical_methods,
    handle_cryptography,
    handle_learning,
    handle_time_series,
    handle_economics,
    handle_astronomy,
    handle_biology,
    handle_engineering_physics,
    handle_music,
    handle_sport,
    handle_p_value,
    handle_probability_extras,
    handle_math_constant,
    handle_chemistry_lycee,
    handle_physics,
    handle_physics_more,
    handle_physics_lycee,
    handle_physics_formulas,
    handle_element,
    handle_solutions,
    handle_constant,
    handle_chemistry,
    handle_roman_input,
    handle_trig_extras,
    handle_angle_conversion,
    handle_shortest_path,
    handle_logic,
    handle_sets,
    handle_repeating,
    handle_number_conversions,
    handle_calendars,
    handle_home,
    handle_everyday_physics,
    handle_molecular,
    handle_date_extras,
    handle_dates,
    handle_right_triangle,
    handle_golden_rectangle,
    handle_geometry_radii,
    handle_geometry_extras,
    handle_analytic_geometry,
    handle_triangle_sides,
    handle_polygon_angles,
    handle_line_tools,
    handle_geometry,
    handle_wave_relation,
    handle_photon,
    handle_compound_interest,
    handle_loan,
    handle_present_value,
    handle_fraction_of,
    handle_percentages,
    handle_rounding,
    handle_vector_field,
    handle_parametric_surface,
    handle_vector_calculus,
    handle_linear_programming,
    handle_complex_analysis,
    handle_analysis_more,
    handle_extremum,
    handle_area_under,
    handle_area_between,
    handle_revolution,
    handle_mean_value,
    handle_equivalent,
    handle_analysis_extras,
    handle_series_convergence,
    handle_radius,
    handle_nth_derivative,
    handle_variations,
    handle_newton,
    handle_quadrature,
    handle_algebra_extras,
    handle_discriminant,
    handle_bilinear,
    handle_linear_algebra_exercises,
    handle_linear_algebra_more,
    handle_matrix_equation,
    handle_projection,
    handle_special_matrix,
    handle_linear_algebra_extras,
    handle_matrix_extras,
    handle_complex_parts,
    handle_nth_roots,
    handle_quartiles,
    handle_coins,
    handle_confidence_interval,
    handle_covariance,
    handle_multivariable,
    handle_polar_integral,
    handle_multiple_integral,
    handle_multivariate_series,
    handle_fourier_series,
    handle_generating_function,
    handle_sequences,
    handle_polynomial_tools,
    handle_function_definition,
    handle_ode_methods,
    handle_ode_system,
    handle_ode,
    handle_recurrence,
    handle_arithmetic_extras,
    handle_integer_functions,
    handle_digits,
    handle_derivative,
    handle_integral,
    handle_limit,
    handle_first_sums,
    handle_sum,
    handle_series,
    handle_complex_forms,
    handle_curves,
    handle_plot,
    handle_modular,
    handle_integer_equation,
    handle_vectors,
    handle_regression,
    handle_dice,
    handle_stats_extras,
    handle_statistics,
    handle_probability,
    handle_counting,
    handle_integral_transforms,
    handle_full_study,
    handle_function_extras,
    handle_function_study,
    handle_matrix_command,
    handle_bases,
    handle_number_phrases,
    handle_number_extras,
    handle_algebra_commands,
    handle_transform,
    handle_solve,
    handle_units,
    handle_number_property,
    handle_place_card,
    handle_generic,
]


# ================================================================== answering a query

_STEPS_WORDS = (r"(?:step[- ]by[- ]step|show(?:\s+the)?\s+steps|with\s+steps|steps?|"
                r"[eé]tapes?\s+par\s+[eé]tapes?|pas\s+[aà]\s+pas|avec\s+(?:les\s+)?[eé]tapes|[eé]tapes|"
                r"en\s+d[eé]tail|d[eé]taill?(?:e|é|ée|er|ez)?|explique(?:r|z)?|explain)")
_STEPS_PREFIX = re.compile(rf"^(?!(?:unit\s+)?step\s+(?:response|function|input|signal|size)\b){_STEPS_WORDS}\s*[:,]?\s+(?:(?:la|le|les|l')\s*)?", re.I)   # not « step response of H(s) »
_STEPS_SUFFIX = re.compile(rf"\s*[,:(]?\s*{_STEPS_WORDS}\s*\)?$", re.I)


def split_steps_request(q: str):
    """'étapes dérivée de x^2' -> ('dérivée de x^2', True)."""
    if re.match(r"^\s*(?:convert\s+)?(?:steps?|pas)\s+(?:to|in|into|en)\s+(?:km|kilom[eè]t(?:er|re)s?|miles?|mi)\s+\d[\d\s,]*(?:steps?|pas)?\s*$", q, re.I):
        return q.strip(), False                    # pedometer: "steps to km 10000 steps"
    new =_STEPS_PREFIX.sub("", q, count=1)
    if not (re.search(r"(?:^|[\s,;])\d+\s+(?:steps?|pas|[ée]tapes?)\s*$", new, re.I) and re.search(r"euler|\bh\s*=", new, re.I)):   # « Euler …, 3 steps »
        new = _STEPS_SUFFIX.sub("", new, count=1)
    return new.strip(), new.strip() != q.strip()


def answer(query: str, lang: str = "fr") -> dict:
    """Pods for ``query``; titles, messages and steps in ``lang`` ("fr" or "en")."""
    with i18n.using(lang):
        return _answer(query)


_SUFFIX_CMDS = [
    (r"sous\s+(?:sa\s+)?forme\s+canonique|in\s+vertex\s+form", "forme canonique"),
    (r"simplifi[eé]e?s?|sous\s+forme\s+simplifi[eé]e|simplified|in\s+simplest\s+form", "simplifier"),
    (r"factoris[eé]e?s?|factored|factori[sz]ed|en\s+facteurs(?:\s+premiers)?|in\s+factored\s+form", "factoriser"),
    (r"d[eé]velopp[eé]e?s?|expanded", "développer"),
]


def _suffix_command(q):
    """'sqrt(8) simplifié' -> 'simplifier sqrt(8)'."""
    for pat, cmd in _SUFFIX_CMDS:
        m = re.match(rf"^(.+?)[\s,]+(?:{pat})\s*$", q, re.I)
        if m and not re.match(r"^\s*(?:simplif|factor|d[eé]velop|d[eé]compos|expand)", m.group(1), re.I):
            body = re.sub(r"^(?:mettre|mets|mettez|[eé]crire|put|write)\s+", "", m.group(1), flags=re.I)
            return f"{cmd} {body}"
    return q


def _run_handlers(q, res):
    """Run the handlers on ``q``; returns the error, hint or warning to report (empty if none)."""
    status = {}
    try:
        with time_limit(TOTAL_BUDGET):
            for handler in HANDLERS:
                if handler(q, res):
                    break
    except ParseError as exc:
        status["error"] = str(exc)
        status["hint"] = examples_hint()
    except Timeout:
        status["warning"] = T("Le calcul a été interrompu car il prenait trop de temps.")
    except RecursionError:
        status["error"] = T("Expression trop complexe.")
    except Exception as exc:  # pragma: no cover - last resort
        status["error"] = T("Erreur interne : %(e)s", e=type(exc).__name__)
        status["hint"] = examples_hint()
    return status


def _has_result(res):
    return any(p["title"] != T("Interprétation") for p in res.pods)


# Textbook wording, tried only when the query as typed is not understood. Order matters: each rule sees the previous ones' output.
_EXERCISE_RULES = [
    # « Soit f la fonction définie sur R par f(x) = … », « Soit (u_n) la suite définie par … », « Soit f(x) = … »
    (r"^soit\s+(?:la\s+fonction\s+)?[a-z]\s+(?:la\s+fonction\s+)?d[ée]finie\s+(?:sur\s+\S+\s+)?par\s*:?\s*", ""),
    (r"^soit\s+(?:la\s+suite\s+)?\(?\s*[a-z]\s*(?:_\s*\{?\s*n\s*\}?|\(\s*n\s*\))\s*\)?\s+(?:la\s+suite\s+)?d[ée]finie\s+"
     r"(?:pour\s+tout\s+(?:entier\s+)?(?:naturel\s+)?n\s+)?(?:par\s*)?:?\s*", ""),
    (r"^soit\s+", ""),
    # « … . Calculer f'(x) » -> « …, f'(x) »
    (r"^(.+?=.+?)\s*[.;]\s+(?:(?:calcule[rz]?|d[ée]termine[rz]?|donne[rz]?|en\s+d[ée]duire|compute|find)\s+)?"
     r"(?:la\s+|le\s+|les\s+|the\s+)?(.+)$", r"\1, \2"),
    # « u_0 = 1 et u_{n+1} = … »
    (r"\s+(?:et|and)\s+(?=[a-zA-Z](?:_\{?[\w+\-]+\}?|\s*\([^()]*\))\s*=)", ", "),
    (r"\s+(?:with|avec)\s+(?=[a-z]'*\s*\(\s*-?\d)", ", "),
    # « résoudre dans R l'équation … » -> « résoudre … dans R »
    (r"^(r[ée]soudre|solve|factori[sz]e[rz]?|factor)\s+(?:dans|sur|over|in)\s+(ℝ|ℂ|ℤ|ℕ|R|C|Z|N)\b\s*:?\s*(.+)$", r"\1 \3 dans \2"),
    (r"^(r[ée]soudre|solve|factori[sz]e[rz]?|factor|d[ée]velopper|expand|simplifier|simplify|d[ée]river|differentiate)\s+"
     r"(?:l'\s*(?:[ée]quation|in[ée]quation|expression)|le\s+(?:trin[ôo]me|polyn[ôo]me)|la\s+fonction|"
     r"the\s+(?:equation|inequality|polynomial|expression|function))\s*:?\s*", r"\1 "),
    (r"\b(de|of)\s+(?:la\s+matrice|the\s+matrix)\s+", r"\1 "),
    (r"\bdu\s+(?:vecteur|trin[ôo]me|polyn[ôo]me)\s+", "de "),
    # leading verbs and articles
    (r"^(?:d[ée]termine[rz]?|dresse[rz]?|donne[rz]?|calcule[rz]?|trouve[rz]?|[ée]tablir|exprime[rz]?|"
     r"find|determine|compute|evaluate|calculate|give)\s+", ""),
    (r"^[ée]tudie[rz]?\s+(?=(?:la\s+|les\s+|le\s+|l')?(?:variations?|convexit|signe|parit|sens|limite|d[ée]riv|continuit))", ""),
    (r"^(?:(?:la|le|les|une?|des|the|an?|all(?:\s+the)?)\s+|l'\s*)", ""),
    (r"^montre[rz]?\s+que\s+(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+est\s+(?:strictement\s+)?"
     r"(?:croissante|d[ée]croissante|monotone)(?:\s+sur\s+.+)?$", r"variations de \1"),
    # « dérivée de f(x) = … », « variations de f définie sur R par f(x) = … »
    (r"^((?:d[ée]riv[ée]e|d[ée]river|derivative|differentiate|primitive|antiderivative|int[ée]grale|integral|limite|limit|"
     r"variations|tableau\s+de\s+variations|convexit[ée]|racines|roots|z[ée]ros|zeros|sens\s+de\s+variation|signe|"
     r"(?:ensemble|domaine)\s+de\s+d[ée]finition|domain|range|parit[ée]|p[ée]riode|period|(?:fonction\s+)?r[ée]ciproque|inverse|"
     r"maximum|minimum|extrema|extremums?|critical\s+points|points\s+critiques|inflection\s+points|points?\s+d'inflexion)"
     r"(?:\s+(?:de|of|d'))?)\s*(?:la\s+fonction\s+|the\s+function\s+)?[a-z]\s*\(\s*x\s*\)\s*=\s*", r"\1 "),
    (r"\b[a-z]\s+(?:la\s+fonction\s+)?d[ée]finie\s+(?:sur\s+\S+\s+)?par\s+[a-z]\s*\(\s*x\s*\)\s*=\s*", ""),
    (r"\s+(?:selon|suivant|en\s+fonction\s+de)\s+les\s+valeurs\s+de\s+[a-z]$", ""),
    (r"\s+avec\s+les\s+formules\s+d'euler$", ""),
    # « sur ]-π, π] »: the interval solver reads brackets the usual way
    (r"\b(sur|dans|on|in|over)\s+\](?![^\[\]]*oo)\s*", r"\1 ["),          # an infinite end (]0, +oo[) is left to the solver
    (r"(\[(?![^\[\]]*oo)[^\[\]]+)\[\s*$", r"\1]"),
    # integrals
    (r"^int[ée]grale\s+impropre\b", "intégrale"),
    (r"^(int[ée]grale\s+.+?)\s+converge(?:-t-elle)?$", r"\1"),
    (r"^int[ée]gration\s+par\s+parties\s+(?:de\s+|d')?(.+)$", r"primitive de \1 étape par étape"),
    # sequences
    (r"^([a-z])_?\{?n\}?\s*=\s*(.+?)\s*,\s*(?:limite|limit)$", r"limite de \2 quand n tend vers oo"),
    (r"^([a-z])_?\{?n\}?\s*=\s*(.+?)\s*,\s*(?:sens\s+de\s+variation|variations?|monotonie)$", r"la suite \1_n = \2 est-elle croissante"),
    (r"^somme\s+des\s+entiers(?:\s+naturels)?\s+de\s+(\S+)\s+(?:à|a)\s+(\S+)$", r"somme de k pour k de \1 à \2"),
    (r"^somme\s+des\s+(\S+)\s+premiers\s+entiers(?:\s+naturels)?(?:\s+non\s+nuls)?$", r"somme de k pour k de 1 à \1"),
    (r"^sum\s+of\s+(?:the\s+)?integers\s+from\s+(\S+)\s+to\s+(\S+)$", r"sum of k for k from \1 to \2"),
    # probability and statistics
    (r"^on\s+lance\s+(\d+)\s+fois\s+une\s+pi[èe]ce(?:\s+(?:de\s+monnaie|[ée]quilibr[ée]e))*\s*,?\s*(?:quelle\s+est\s+la\s+)?"
     r"probabilit[ée]\s+d'obtenir\s+(?:exactement\s+)?(\d+)\s+(piles?|faces?)$", r"probabilité d'obtenir \2 \3 sur \1 lancers"),
    (r"^(?:esp[ée]rance|variance|[ée]cart[- ]type|mean|expected\s+value|standard\s+deviation)\s+(?:de\s+|of\s+)"
     r"(?:la\s+loi\s+(?:binomiale|normale|de\s+poisson|g[ée]om[ée]trique)\s+|(?:the\s+)?(?:binomial|normal|poisson)\s+(?:distribution\s+)?)?"
     r"(?:X\s*~\s*)?([BNPG])\s*(\(.+\))$", r"X ~ \1\2"),
    (r"^ajustement\s+affine\s+(?:par\s+(?:la\s+m[ée]thode\s+des\s+)?moindres\s+carr[ée]s\s+)?(?:de|des\s+points)\s+", "régression linéaire de "),
    # algebra
    (r"^produit\s+(?=\[\[)", ""),
    (r"^base\s+de\s+l'image\s+de\s+", "image de "),
    (r"^formule\s+du\s+bin[ôo]me\s+(?:pour|de)\s+", "développer "),
    (r"^ant[ée]c[ée]dents?\s+de\s+(.+?)\s+par\s+(?:la\s+fonction\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+)$", r"résoudre \2 = \1"),
    (r"^valeur\s+approch[ée]e\s+(?:de\s+la\s+solution|des\s+solutions|de\s+la\s+racine)\s+(?:de\s+|d')(.+?=.+?)"
     r"(?:\s+(?:à|a)\s+.+?\s+pr[èe]s)?$", r"résoudre numériquement \1"),
    # « valeur de pi », « valeur numérique de e », "value of pi", "numerical value of sqrt(2)": the bare quantity
    (r"^valeurs?\s+(?:num[ée]riques?\s+|d[ée]cimales?\s+|approch[ée]es?\s+|exactes?\s+)?(?:de\s+|d')(?!.*=)", ""),
    (r"^(?:numerical\s+|decimal\s+|approximate\s+|exact\s+)?values?\s+of\s+(?!.*=)", ""),
    (r"^(?:à|a)\s+partir\s+de\s+quel(?:le)?\s+(?:rang|entier|valeur\s+de\s+n|n)\s*(?:n\s*)?,?\s*(?:a-t-on\s+)?(.+)$", r"résoudre \1"),
    (r"^(?:solutions?|roots?|zeros?)\s+of\s+(.+)$", r"solve \1"),
    (r"^(?:une\s+)?repr[ée]sentation\s+param[ée]trique\s+(?:de\s+la\s+|d'une\s+)droite\b", "droite"),
    (r"^(?:a\s+)?parametric\s+(?:equations?|representation)\s+(?:of\s+)?(?:the\s+)?line\b", "line"),
    (r"^pour\s+quelles\s+valeurs\s+de\s+([a-z])\s*,?\s*(?:l'\s*[ée]quation\s+)?(.+?=.+?)\s+(?:a-t-elle|admet-elle|poss[èe]de-t-elle|"
     r"a|admet|poss[èe]de)\s+.*$", r"\2 selon \1"),
    (r"^for\s+which\s+values\s+of\s+([a-z])\s+does\s+(?:the\s+equation\s+)?(.+?=.+?)\s+have\s+.*$", r"\2 depending on \1"),
    (r"^gcd\s+of\s+(\d+)\s+and\s+(\d+)\s+and\s+(?:the\s+)?b[ée]zout\s+coefficients$", r"bezout coefficients of \1 and \2"),
]
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
             "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _ordinal_word(word):
    w = (word or "").lower()
    m = re.match(r"(\d+)", w)
    return int(m.group(1)) if m else _ORDINALS.get(w)


def _rw_taylor(m):
    order = _ordinal_word(m.group(1) or m.group(2) or "")
    at = m.group(4)
    return f"series of {m.group(3)} at x = {at} order {order or 5}"


def _rw_first_terms(m):
    k = _ordinal_word(m.group(1))
    return f"series of {m.group(2)} at x = 0 order {max((k or 4) - 1, 1)}"


def _rw_binomial(m):
    body = m.group(1)
    me = re.search(r"\^\s*\(?\s*(-?\d+(?:/\d+)?)\s*\)?\s*$", body)
    if me and re.fullmatch(r"\d+", me.group(1)):
        return f"expand {body}"
    return f"series of {body} at x = 0 order 3"


def _rw_test(m):
    body = m.group(1).strip()
    return f"does {body if re.match(r'(?:sum|Σ|∑)', body, re.I) else 'sum ' + body} converge"


def _rw_recurring(m):
    whole, dec = m.group(1), m.group(2)
    return f"{whole}.({dec}) as a fraction"


_RW_DUR = (r"\d+(?:\.\d+)?\s*(?:h|heures?|hours?|hrs?)(?:\s*(?:et\s+|and\s+)?\d+\s*(?:min(?:utes?)?)?)?|\d+\s*min(?:utes?)?|"
           r"\d{1,2}:\d{2}")
_RW_DIST = r"\d+(?:\.\d+)?\s*(?:km|miles?|mi)"
_RW_SPEED = r"\d+(?:\.\d+)?\s*(?:km/h|mph)"


def _rw_dur(s):
    """« 1:20 » -> « 1 h 20 » (h:mm durations are read as clock times elsewhere)."""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s.strip())
    return f"{int(m.group(1))} h {m.group(2)}" if m else s.strip()


def _rw_speed_fr(m):
    return f"vitesse moyenne pour {m.group(1)} en {_rw_dur(m.group(2))}"


def _rw_speed_en(m):
    return f"average speed for {m.group(1)} in {_rw_dur(m.group(2))}"


def _rw_permille(m):
    return f"{float(m.group(1)) / 10:g} %"


def _rw_discounts(count, word, p, base):
    """Two or three equal successive changes -> « remise de p % puis remise de p % sur base »."""
    n = {"deux": 2, "trois": 3, "two": 2, "three": 3}.get(count.lower()) or int(count)
    word = word.lower()
    if re.match(r"(?:remise|r[ée]duction|rabais|baisse|discount|reduction|decrease)", word):
        if re.match(r"(?:discount|reduction|decrease)", word):
            return " then ".join([f"{p}% discount"] * n) + f" on {base}"
        return " puis ".join([f"remise de {p} %"] * n) + f" sur {base}"
    if re.match(r"(?:increase|rise)", word):
        return " then ".join([f"{p}% increase"] * n) + f" on {base}"
    return " puis ".join([f"hausse de {p} %"] * n) + f" sur {base}"


def _rw_series_terms(m):
    terms = [t_.strip() for t_ in m.group(1).split("+") if t_.strip()]
    return f"sum of the first {m.group(2)} terms of {', '.join(terms)}"


def _rw_successes(m):
    x_, n_ = int(m.group(1)), int(m.group(2))
    return f"p = {x_ / n_:.10g} with n = {n_}"


_HOMEWORK_RULES = [
    # method words: « solve … by factoring », « use the quadratic formula to solve … », « solve using matrices … »
    (r"^integrat(?:e|ion)\s+by\s+parts\s*:?\s*(?:of\s+)?(.+)$", r"\1 step by step"),
    (r"^use\s+(?:the\s+|a\s+|an\s+)?(?:[\w'’-]+\s+){0,4}?[\w-]*?(?:rule|theorem|formula|method|substitution|division|identity|identities|test|approximation)\s+to\s+"
     r"(?=(?:find|solve|evaluate|compute|divide|determine|calculate|estimate|simplify|factor|integrate|differentiate|expand)\b)", ""),
    (r"\s+(?:by|using|with)\s+(?:the\s+|a\s+)?(?:factoring|factori[sz]ing|substitution|elimination|graphing|completing\s+the\s+square|quadratic\s+formula|"
     r"matrices|a\s+matrix|an\s+inverse\s+matrix|cramer'?s\s+rule|(?:sum|difference|double[- ]angle|half[- ]angle|addition|compound[- ]angle)\s+(?:formula|identity|identities)|"
     r"u-?substitution|synthetic\s+division|long\s+division|l'h[oô]pital'?s\s+rule|de\s+moivre'?s\s+theorem)\s*$", ""),
    (r"^(solve|divide|factor|evaluate|find|compute)\s+(?:by|using)\s+(?:the\s+|a\s+)?(?:substitution|elimination|factoring|matrices|a\s+matrix|graphing|"
     r"synthetic\s+division|long\s+division|quadratic\s+formula)\s*:?\s+", r"\1 "),
    (r"^(solve|factor|factori[sz]e)\s+(?:completely|fully)\s+", r"\1 "),
    (r"^(factor|factori[sz]e)\s+(.+?)\s+(?:completely|fully)$", r"\1 \2"),
    (r"^(?:expand\s+and\s+simplify|multiply\s+out(?:\s+and\s+simplify)?|multiply)\s+(?=\()", "expand "),
    (r"^divide\s+(?=[^/]+/)(?!.*\bby\b)", ""),
    (r"^solve\s+(?:the\s+)?(?:simultaneous|system\s+of)\s+(?:linear\s+)?equations?\s*:?\s*", "solve "),
    # lines and graphs
    (r"^(?:write\s+|rewrite\s+|put\s+)?(.+?=.+?)\s+in\s+slope[- ]intercept\s+form$", r"solve \1 for y"),
    (r"^slope[- ]intercept\s+form\s+of\s+(?:the\s+line\s+)?(.+)$", r"solve \1 for y"),
    (r"^(?:the\s+)?axis\s+of\s+symmetry\s+of\s+(?:the\s+parabola\s+)?", "vertex of "),
    (r"^(?:the\s+)?(?:gradient|slope)\s+of\s+(?:the\s+)?(?:tangent|curve)(?:\s+line)?\s+(?:to\s+|of\s+)?(?:the\s+curve\s+)?(?:y\s*=\s*|[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+at\s+"
     r"(?:the\s+point\s+)?(?:x\s*=\s*)?(?:\(\s*([^,()]+?)\s*,\s*[^()]+\)|([^,()\s]+))\s*$", r"derivative of \1 at x = \2\3"),
    (r"^((?:equation\s+of\s+)?(?:the\s+)?tangent\b.+?)\s+at\s+(?:the\s+point\s+)?\(\s*([^,()]+?)\s*,\s*[^()]+?\)$", r"\1 at x = \2"),
    # functions
    (r"^([a-z])\s*\(\s*([^()]+?)\s*\)\s+(?:for|if|when|where|given)\s+\1\s*\(\s*x\s*\)\s*=\s*(.+)$", r"\1(x) = \3, \1(\2)"),
    (r"^\(\s*([a-z])\s*(?:∘|o|\\circ)\s*([a-z])\s*\)\s*\(\s*([^()]+)\s*\)\s*,?\s*(?:where|if|for|given(?:\s+that)?|with)\s+(.+)$", r"\4, \1(\2(\3))"),
    (r"^([a-z])\s*\(\s*([a-z])\s*\(\s*([^()]+)\s*\)\s*\)\s*,?\s*(?:where|if|for|given(?:\s+that)?|with)\s+(.+)$", r"\4, \1(\2(\3))"),
    (r"^(?:the\s+)?(?:domain\s+and\s+range|range\s+and\s+domain)\s+of\s+", "domain of "),
    (r"^is\s+(?:the\s+function\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+(?:an?\s+)?(?:even|odd)(?:\s*,?\s*(?:or\s+)?(?:odd|even))?(?:\s*,?\s*or\s+neither)?(?:\s+function)?\s*\??$",
     r"parity of \1"),
    (r"^(?:possible\s+|all\s+(?:possible\s+)?)?rational\s+(?:roots|zeros)\s+of\s+", "roots of "),
    (r"^(?:the\s+)?(?:horizontal|vertical|oblique|slant)\s+(?:and\s+(?:horizontal|vertical|oblique|slant)\s+)?asymptotes?\s+(?:of|for)\s+(?:the\s+graph\s+of\s+)?", "asymptotes of "),
    (r"^(?:the\s+)?(?:relative|local|absolute|global)\s+(extrema|extremum|maximum|minimum|max|min|maxima|minima)\b(?:\s+(?:value|values|points?))?", r"\1"),
    (r"^(?:the\s+)?(?:open\s+)?intervals?\s+(?:where|on\s+which)\s+(?:the\s+function\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+is\s+(?:increasing|decreasing)"
     r"(?:\s+(?:and|or)\s+(?:increasing|decreasing))?$", r"variations of \1"),
    (r"^where\s+is\s+(?:the\s+function\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+(?:increasing|decreasing)(?:\s+(?:and|or)\s+(?:increasing|decreasing))?\s*\??$", r"variations of \1"),
    (r"^(?:where\s+is|(?:the\s+)?intervals?\s+(?:where|on\s+which))\s+(?:the\s+function\s+|the\s+graph\s+of\s+)?(?:[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)\s+(?:is\s+)?concave\s+(?:up|down)(?:ward)?"
     r"(?:\s+(?:and|or)\s+concave\s+(?:up|down))?\s*\??$", r"concavity of \1"),
    (r"^(?:the\s+)?(?:stationary|turning|critical)\s+points?\s+(?:of\s+)?(?:the\s+curve\s+)?(?:y\s*=\s*|[a-z]\s*\(\s*x\s*\)\s*=\s*)?(.+?)"
     r"(?:\s*,?\s+and\s+(?:determine|find|state|classify|identify)\s+their\s+nature)?$", r"critical points of \1"),
    (r"^(differentiate|derivative\s+of|integrate|integral\s+of|second\s+derivative\s+of)\s+y\s*=\s*", r"\1 "),
    (r"^differentiate\s+(.+?)\s+with\s+respect\s+to\s+([a-z])$", r"derivative of \1 with respect to \2"),
    (r"^(?:the\s+)?(?:improper\s+)integral\s+", "integral "),
    (r"^(?:the\s+)?(?:maclaurin\s+(?:series|polynomial|expansion)|taylor\s+(?:series|polynomial|expansion)\s+(?:about|at|around|centered\s+at|centred\s+at)\s+(?:x\s*=\s*)?0)\s+"
     r"(?:for|of)\s+(.+?)\s+up\s+to\s+(?:and\s+including\s+)?(?:the\s+)?(?:term\s+in\s+)?x\s*\^\s*(\d+)(?:\s+term)?$", r"series of \1 at x = 0 order \2"),
    (r"^(?:the\s+)?(?:maclaurin)\s+(?:series|polynomial|expansion)\s+(?:for|of)\s+", "series of "),
    (r"^(?:the\s+)?(?:(\w+)[- ](?:degree|order)\s+)?taylor\s+(?:polynomial|series|expansion)\s+(?:of\s+(?:degree|order)\s+(\d+)\s+)?(?:for|of)\s+(.+?)\s+"
     r"(?:centered|centred|about|around|at|based)\s+(?:at\s+)?(?:x\s*=\s*|a\s*=\s*)?(\S+)$", _rw_taylor),
    (r"^(?:the\s+)?first\s+(\w+)\s+(?:non-?zero\s+)?terms\s+(?:in|of)\s+(?:the\s+(?:binomial\s+|series\s+|maclaurin\s+)?expansion\s+of\s+)?(.*x.*)$", _rw_first_terms),
    (r"^(?:the\s+)?binomial\s+expansion\s+of\s+(.+)$", _rw_binomial),
    (r"^(?:use\s+)?(?:the\s+)?(?:ratio|root|comparison|integral|alternating\s+series|limit\s+comparison|n-?th\s+term|divergence)\s+test\s+(?:for|on|of|to\s+determine\s+whether)\s+"
     r"(?:the\s+series\s+)?(.+?)(?:\s+converges?(?:\s+or\s+diverges?)?)?$", _rw_test),
    (r"^(?:the\s+)?volume\s+(?:of\s+the\s+solid\s+)?(?:formed|generated|obtained|created)?\s*(?:by|when)\s+(?:rotating|revolving)\s+(?:the\s+region\s+(?:under|bounded\s+by)\s+)?"
     r"(?:the\s+curve\s+)?(?:y\s*=\s*)?(.+?)\s+(?:from\s+x\s*=\s*|from\s+|between\s+x\s*=\s*|for\s+)(\S+)\s+(?:to|and|≤\s*x\s*≤)\s+(?:x\s*=\s*)?(\S+)\s+"
     r"(?:about|around)\s+the\s+([xy])[- ]axis$", r"volume of revolution of \1 from \2 to \3 about the \4-axis"),
    (r"^(?:the\s+)?volume\s+(?:by|using)\s+(?:the\s+)?(?:shells?|shell\s+method|cylindrical\s+shells|disks?|discs?|disk\s+method|disc\s+method|washers?|washer\s+method)\s+"
     r"(?:of\s+|for\s+)?(?:y\s*=\s*)?(.+?)\s+(?:for|on|from)\s+(\S+?)\s*(?:≤|<=|to)\s*(?:x\s*(?:≤|<=)\s*)?(\S+)\s+(?:rotated|revolved)\s+(?:about|around)\s+the\s+([xy])[- ]axis$",
     r"volume of revolution of \1 from \2 to \3 about the \4-axis"),
    (r"^((?:left|right|midpoint)\s+)?riemann\s+sum\s+(?:of\s+|for\s+)?(.+?)\s+from\s+(\S+)\s+to\s+(\S+)", r"\1riemann sum of \2 on [\3, \4]"),
    (r"^((?:(?:left|right|midpoint)\s+)?riemann\s+sum\s+.+?)\s+(?:with|using)\s+n\s*=\s*(\d+)(?:\s+(?:rectangles|subintervals))?$", r"\1 with \2 rectangles"),
    (r"^(trapezoidal|trapezoid|simpson'?s?|midpoint)\s+rule\s+(?:for|to|on|applied\s+to)\s+(?:approximate\s+)?(?:the\s+)?(?:integral\s+)?(?:of\s+)?", r"\1 rule "),
    (r"^((?:trapezoidal|trapezoid|simpson'?s?|midpoint)\s+rule\s+.+?)\s+with\s+(\d+)\s+(?:subintervals|intervals|strips|trapezoids|trapezia)$", r"\1 with n = \2"),
    (r"^(?:logistic|exponential)\s+(?:growth|decay|model|equation)\s*:?\s*", ""),
    (r"^(?:the\s+)?(?:area\s+under|area\s+beneath)\s+(?:the\s+curve\s+)?y\s*=\s*(.+?)\s+(?:between|from)\s+x\s*=\s*(\S+)\s+(?:and|to)\s+x\s*=\s*(\S+)$", r"area under \1 from \2 to \3"),
    (r"^maximi[sz]e\s+the\s+area\s+of\s+a\s+rectangle\s+(?:with|whose)\s+perimeter\s+(?:is\s+)?(\d+(?:\.\d+)?)(?:\s*\w+)?$", r"maximize x y subject to 2x + 2y = \1"),
    # statistics and probability
    (r"^(?:(?:the\s+)?(?:mean|median|mode|range|standard\s+deviation|variance|sd|iqr)\s*(?:,\s*(?:and\s+)?|\s+and\s+))+(?:the\s+)?(?:mean|median|mode|range|standard\s+deviation|"
     r"variance|sd|iqr)\s+(?:of\s+)?(?:the\s+data\s+(?:set\s+)?)?", "statistics of "),
    (r"(\d+(?:\.\d+)?)(?:st|nd|rd|th)\s+percentile\s+of\s+(?:X\s*~\s*)?N\s*\(", r"\1th percentile of the normal distribution N("),
    (r"\b(quantile|percentile)\s+of\s+(?:X\s*~\s*)?N\s*\(", r"\1 of the normal distribution N("),
    (r"^(?:the\s+)?(\d+(?:\.\d+)?)(?:st|nd|rd|th)\s+percentile\s+of\s+(?:a|the)\s+normal\s+distribution\s+with\s+(?:a\s+)?mean\s+(?:of\s+)?(-?[\d.]+)\s*,?\s*"
     r"(?:and\s+)?(?:a\s+)?(?:sd|standard\s+deviation|σ)\s+(?:of\s+)?([\d.]+)$", r"\1th percentile of the normal distribution N(\2, \3)"),
    (r"\bnormal\s+distribution\s+with\s+mean\s+([\d.]+)\s+and\s+(?:standard\s+deviation|sd|σ)\s+([\d.]+)", r"normal distribution N(\1, \2)"),
    (r"^(?:the\s+)?(?:random\s+variable\s+)?(?:X\s+(?:has|follows|is)\s+)?(?:a\s+)?normal\s+distribution\s+N\s*\(([^)]*)\)\s*[,.;]?\s*(?:find\s+|calculate\s+)?", r"X ~ N(\1), "),
    (r"^(?:the\s+)?(?:expected\s+value|mean|variance|standard\s+deviation)(?:\s+and\s+(?:the\s+)?(?:variance|standard\s+deviation))?\s+of\s+(?:a\s+)?binomial(?:\s+(?:random\s+variable|distribution))?"
     r"\s+with\s+n\s*=\s*(\d+)\s*(?:,|and)\s*p\s*=\s*([\d.]+)$", r"X ~ B(\1, \2)"),
    (r"^(?:the\s+)?probability\s+(?:that\s+)?the\s+first\s+success\s+(?:is|occurs|happens|comes)\s+on\s+the\s+(\d+)(?:st|nd|rd|th)\s+(?:trial|attempt|try)\s+(?:with|if|when|where)\s+p\s*=\s*([\d.]+)$",
     r"X ~ G(\2), P(X = \1)"),
    (r"^(?:the\s+)?least[- ]squares\s+(?:regression\s+)?line\s+(?:for|of|through)\s+(?:the\s+(?:data|points)\s+)?", "linear regression of "),
    (r"^(?:the\s+)?(?:linear\s+)?regression\s+line\s+(?:for|of|through)\s+", "linear regression of "),
    (r"^(\d+)\s*P\s*(\d+)$", r"permutations of \2 from \1"),
    (r"^(\d+)\s*C\s*(\d+)$", r"\1 choose \2"),
    (r"^(?:the\s+)?probability\s+of\s+drawing\s+(\d+)\s+(?:aces|kings|queens|jacks)\s*(?:from\s+a\s+(?:standard\s+|shuffled\s+)?(?:deck|pack)(?:\s+of\s+(?:52\s+)?cards)?)?\s*(?:without\s+replacement)?$",
     r"hypergeometric N = 52, K = 4, n = \1, P(X = \1)"),
    (r"\s+(?:with\s+)?(\d+)\s+successes\s+(?:out\s+of|in)\s+(\d+)(?:\s+trials)?\b", lambda m: " " + _rw_successes(m)),
    # GCSE and A level
    (r"^(?:(?:write|express|convert)\s+)?(\d*)\.(\d+)\s+recurring\s*(?:as\s+a\s+fraction)?$", _rw_recurring),
    (r"^(?:(?:write|express|convert|put)\s+)?(.+?)\s+(?:in|into|to)\s+standard\s+(?:form|index\s+form)$", r"\1 in scientific notation"),
    (r"^(?:(?:write|express|convert)\s+)?(.+?)\s+(?:as|to)\s+an?\s+ordinary\s+number$", r"\1"),
    (r"^(?:the\s+)?highest\s+common\s+factor\s+(?:\(hcf\)\s+)?(?:of\s+)?", "gcd of "),
    (r"^hcf\s+(?:of\s+)?", "gcd of "),
    (r"^(?:the\s+)?lowest\s+common\s+multiple\s+(?:\(lcm\)\s+)?(?:of\s+)?", "lcm of "),
    (r"^(?:(?:write|express)\s+)?(\d+)\s+as\s+(?:a\s+)?product\s+of\s+(?:its\s+)?prime\s+factors(?:\s+in\s+index\s+form)?$", r"prime factorization of \1"),
    (r"^after\s+an?\s+([\d.]+)\s*%\s+(increase|decrease|rise|drop|discount|reduction)\s*,?\s+(?:the\s+)?(price|value|amount|cost)\s+is\s+[£$€]?\s*([\d.]+)\s*,?\s*"
     r"(?:what\s+(?:was|is)\s+|find\s+|calculate\s+|work\s+out\s+)?(?:the\s+)?original\s+(?:price|value|amount|cost)\s*\??$", r"original \3 if the \3 after a \1% \2 is \4"),
    (r"^after\s+an?\s+([\d.]+)\s*%\s+(increase|decrease|rise|drop|discount|reduction)\s*,?\s+(?:an?\s+|the\s+)?[a-z ]+?\s+(?:costs|is\s+worth|sells\s+for)\s+[£$€]?\s*([\d.]+)\s*,?\s*"
     r"(?:what\s+(?:was|is)\s+|find\s+|calculate\s+|work\s+out\s+)?(?:the\s+)?original\s+(?:price|value|amount|cost)\s*\??$", r"original price if the price after a \1% \2 is \3"),
    (r"^(?:the\s+)?(?:length\s+of\s+the\s+)?hypotenuse\s+of\s+a\s+right(?:-angled|\s+angled)?\s+triangle\s+with\s+(?:sides|legs|shorter\s+sides)\s+(?:of\s+)?", "right triangle with legs "),
    (r"^(?:the\s+)?(?:range\s+of\s+values|set\s+of\s+values|values)\s+of\s+([a-z])\s+for\s+which\s+(?:the\s+equation\s+)?(.+?=.+?)\s+has\s+.*$", r"\2 depending on \1"),
    (r"\s*,?\s+giving\s+(?:your\s+)?answers?\s+(?:to|correct\s+to|in)\s+.+$", ""),
    (r"\s*,?\s+(?:correct\s+)?to\s+\d+\s+(?:s\.?\s?f\.?|d\.?\s?p\.?|significant\s+figures|decimal\s+places)\.?$", ""),
    (r"^(?:the\s+)?(?:n-?th|general)\s+term\s+(?:of\s+)?(?:the\s+(?:arithmetic|geometric|quadratic|linear)\s+sequence\s+)?(.+?)(?:\s*,\s*(?:\.\.\.|…))?$", r"next term of \1"),
    (r"^(?:le\s+)?terme\s+g[ée]n[ée]ral\s+(?:de\s+la\s+suite\s+)?(?:de\s+)?(.+?)(?:\s*,\s*(?:\.\.\.|…))?$", r"terme suivant de \1"),
    (r"^sum\s+(?:of\s+)?the\s+first\s+(\d+)\s+terms\s+of\s+(?:the\s+)?(?:arithmetic|geometric)\s+(?:sequence|series|progression)\s+(.+?)(?:\s*,\s*(?:\.\.\.|…))?$",
     r"sum of the first \1 terms of \2"),
    (r"^sum\s+(?:of\s+)?(?:the\s+)?(?:arithmetic|geometric)\s+(?:series|progression|sequence)\s+(.+?)\s*\+\s*(?:\.\.\.|…)\s+(?:to|for)\s+(\d+)\s+terms$", _rw_series_terms),
    (r"^(?:the\s+)?sum\s+(?:of\s+)?(?:the\s+)?(?:arithmetic|geometric)\s+(?:series|progression|sequence)\s+(?=.*(?:\.\.\.|…))", "sum "),
    (r"^(?:the\s+)?sum\s+(?:of\s+)?(?:the\s+)?infinite\s+(?:geometric\s+)?series\s+(.+?)\s*\+?\s*(?:\.\.\.|…)?$", r"sum to infinity of \1"),
    (r"^(?:la\s+)?somme\s+(?:de\s+la\s+s[ée]rie\s+(?:g[ée]om[ée]trique\s+)?(?:infinie\s+)?|infinie\s+de\s+)(.+?\+.+?)(?:\s*\+\s*|\s*\+?\s*(?:\.\.\.|…))$",
     r"sum to infinity of \1"),
    (r"^(?:la\s+)?somme\s+(?:de\s+|des\s+termes\s+)(?:la\s+s[ée]rie\s+(?:arithm[ée]tique\s+|g[ée]om[ée]trique\s+)?)?(?=.*\+\s*(?:\.\.\.|…)\s*\+)", ""),
    # precalculus
    (r"^(?:the\s+)?magnitude\s+(?:of\s+)?(?:the\s+)?(?:vector\s+)?", "norm of "),
    (r"^(?:a\s+|the\s+)?unit\s+vector\s+(?:in\s+the\s+(?:same\s+)?direction\s+of|parallel\s+to|along)\s+(?:the\s+vector\s+)?", "normalize "),
    (r"^(?:(?:write|express|convert|put)\s+)?(.+?)\s+(?:in|into|to)\s+(?:polar|trigonometric|exponential|euler|modulus[- ]argument)\s+form$", r"polar form of \1"),
    # statistics of a list written with spaces: « écart-type de 2 4 4 4 5 5 7 9 » -> « écart type de 2, 4, 4, … »
    (r"[ée]cart-types?\b", "écart type"),
    (r"^((?:moyenne|m[ée]diane|variance|[ée]cart\s+type|mode|[ée]tendue|quartiles?|mean|median|average|standard\s+deviation|"
     r"range|statisti(?:ques?|cs))(?:\s+(?:de|des|d'|of|for))?\s+)((?:-?\d+(?:\.\d+)?\s+){2,}-?\d+(?:\.\d+)?)$",
     lambda m: m.group(1) + ", ".join(m.group(2).split())),
    # « conversion de 255 en hexadécimal », "conversion of 255 to base 16"
    (r"^conversion\s+(?:de\s+(?:la\s+)?(?:base\s+)?|d')(?=\S+\s+en\s+)", "convertir "),
    (r"^conversion\s+(?:of\s+)?(?=\S+\s+(?:to|into)\s+)", "convert "),
    # "jet lag Paris to Tokyo" -> "time difference between Paris and Tokyo"
    (r"^jet\s*lag\s+(?:from\s+|between\s+)?(.+?)\s+(?:to|and)\s+(.+)$", r"time difference between \1 and \2"),
    (r"^(?:d[ée]calage\s+horaire|jet\s*lag)\s+(?:de\s+|entre\s+)?(.+?)\s+(?:à|a|vers|et)\s+(.+)$", r"décalage horaire entre \1 et \2"),
    # "Hardy-Weinberg q2 = 0.16" -> q^2
    (r"^(hardy[- ]weinberg.*?\b[pq])2(?=\s*=)", r"\1^2"),
    # « pression des pneus 2,2 bar en psi », "tire pressure 32 psi in bar"
    (r"^(?:pression\s+(?:des\s+pneus|d'un\s+pneu|de\s+gonflage)|tyre\s+pressure|tire\s+pressure)\s+(?:de\s+|of\s+)?(?=\d)", ""),
    # « pourboire 15 % sur 64 € » -> « pourboire de 15 % sur 64 € »
    (r"^pourboire\s+(?=\d)", "pourboire de "),
    # « de combien de % passe-t-on de 40 à 50 » -> « évolution de 40 à 50 en pourcentage »
    (r"^(?:de\s+)?combien\s+(?:de\s+)?(?:%|pour\s*cent|pourcents?)\s+(?:passe-t-on|augmente-t-on|baisse-t-on|varie-t-on|d'augmentation|"
     r"de\s+variation|de\s+hausse|de\s+baisse)?\s*(?:pour\s+(?:passer|aller)\s+)?(?:de|entre)\s+(.+?)\s+(?:à|a|et)\s+(.+?)\s*\??$",
     r"évolution de \1 à \2 en pourcentage"),
    (r"^by\s+(?:how\s+many\s+percent|what\s+percent(?:age)?)\s+(?:does\s+it\s+(?:change|increase|decrease|go)|is\s+the\s+change)\s+"
     r"from\s+(.+?)\s+to\s+(.+?)\s*\??$", r"percent change from \1 to \2"),
    # « 3 ‰ de 2000 », « 1 pour mille de 25000 » -> « 0.3 % de 2000 »
    (r"(\d+(?:\.\d+)?)\s*(?:‰|pour\s*mille|per\s*mil(?:l?e)?)(?=\s+(?:de|d'|du|des|of)\s)", _rw_permille),
    # « prix après deux remises de 10 % sur 50 € » -> « remise de 10 % puis remise de 10 % sur 50 € »
    (r"^(?:(?:le\s+)?prix\s+(?:apr[eè]s|avec)\s+|(?:the\s+)?price\s+(?:after|with)\s+)?(deux|trois|two|three|2|3)\s+(?:successive\s+)?"
     r"(remises|r[ée]ductions|rabais|baisses|hausses|augmentations)\s+(?:successives\s+)?de\s+(\d+(?:\.\d+)?)\s*%\s+(?:successives\s+)?"
     r"(?:sur|de)\s+(.+)$", lambda m: _rw_discounts(m.group(1), m.group(2), m.group(3), m.group(4))),
    (r"^(?:(?:the\s+)?price\s+(?:after|with)\s+)?(two|three|2|3)\s+(?:successive\s+|consecutive\s+)?(\d+(?:\.\d+)?)%\s+"
     r"(discounts|reductions|decreases|increases|rises)\s+(?:on|of|from)\s+(.+)$",
     lambda m: _rw_discounts(m.group(1), m.group(3), m.group(2), m.group(4))),
    # « 90 km en 1 h 15 », « vitesse moyenne 100 km en 1:20 », "150 km in 2.5 hours speed"
    (rf"^(?:(?:la\s+)?vitesse\s+(?:moyenne\s+)?(?:pour\s+|sur\s+|de\s+)?)?({_RW_DIST})\s+(?:parcourus?\s+)?en\s+({_RW_DUR})"
     r"(?:\s*,?\s*(?:quelle\s+)?vitesse(?:\s+moyenne)?)?\s*\??$", _rw_speed_fr),
    (rf"^(?:(?:the\s+)?average\s+speed\s+(?:for\s+|over\s+|of\s+)?|speed\s+(?:for\s+)?)?({_RW_DIST})\s+in\s+({_RW_DUR})"
     r"(?:\s*,?\s*(?:what\s+is\s+the\s+)?(?:average\s+)?speed)?\s*\??$", _rw_speed_en),
    # "distance in 2 h 30 min at 80 km/h" -> "distance traveled at 80 km/h in 2 h 30 min"
    (rf"^(?:the\s+)?distance\s+(?:traveled\s+|travelled\s+|covered\s+)?in\s+({_RW_DUR})\s+at\s+({_RW_SPEED})\s*\??$",
     lambda m: f"distance traveled at {m.group(2)} in {_rw_dur(m.group(1))}"),
    (rf"^(?:la\s+)?distance\s+(?:parcourue\s+)?en\s+({_RW_DUR})\s+(?:à|a)\s+({_RW_SPEED})\s*\??$",
     lambda m: f"distance parcourue à {m.group(2)} en {_rw_dur(m.group(1))}"),
    # "distance at 60 mph for 2.5 hours", « distance à 90 km/h pendant 2 h »
    (rf"^(?:the\s+)?distance\s+(?:traveled\s+|travelled\s+|covered\s+)?at\s+({_RW_SPEED})\s+(?:for|in|during)\s+({_RW_DUR})\s*\??$",
     lambda m: f"distance traveled at {m.group(1)} in {_rw_dur(m.group(2))}"),
    (rf"^(?:la\s+)?distance\s+(?:parcourue\s+)?(?:à|a)\s+({_RW_SPEED})\s+(?:pendant|en|durant)\s+({_RW_DUR})\s*\??$",
     lambda m: f"distance parcourue à {m.group(1)} en {_rw_dur(m.group(2))}"),
    # « 1000 € par mois pendant 3 ans à 4 % » -> « épargne de … »; "save 1000 per month for 3 years at 4%" -> "future value of …"
    (r"^(?:[ée]pargner\s+|placer\s+|verser\s+|[ée]conomiser\s+|mettre\s+de\s+c[ôo]t[ée]\s+)?(?=\d[\d\s.]*\s*(?:€|euros?)?\s+(?:par|chaque)\s+"
     r"(?:mois|an|ann[ée]e)\s+(?:pendant|sur|durant)\s+\d+\s+ans?\s+(?:à|a|au\s+taux\s+de)\s+\d)", "épargne de "),
    (r"^(?:save\s+|saving\s+|savings\s+of\s+|invest\s+|investing\s+|deposit\s+|depositing\s+|put\s+(?:aside|away)\s+)?"
     r"(?=[$€£]?\d[\d,.]*\s*(?:€|\$|£|euros?|dollars?)?\s+(?:per|a|each|every)\s+(?:month|year)\s+for\s+\d+\s+years?\s+at\s+\d)",
     "future value of "),
]
_EXERCISE_RULES += [
    # « date dans 100 jours à partir du 1er janvier 2027 » -> « 1er janvier 2027 + 100 jours »
    (r"^(?:quelle\s+(?:est\s+la\s+|sera\s+la\s+)?)?(?:la\s+)?date\s+(?:sera-t-il\s+)?dans\s+(\d+)\s+(jours?|semaines?|mois|ans?|ann[ée]es?)\s+"
     r"(?:à|a)\s+(?:partir|compter)\s+(?:du|de)\s+(.+?)\s*\??$", r"\3 + \1 \2"),
    # "date 100 days from January 1, 2027", "what date is 100 days after January 1, 2027"
    (r"^(?:what\s+(?:is\s+the\s+)?)?date\s+(?:is\s+|will\s+it\s+be\s+)?(\d+)\s+(days?|weeks?|months?|years?)\s+(?:from|after)\s+(.+?)\s*\??$",
     r"\3 + \1 \2"),
]
_EXERCISE_RULES += _HOMEWORK_RULES
_GEOMETRY_WORDS = re.compile(r"vecteur|vector|scalaire|vectoriel|colin[ée]aire|orthogon|align|plan\b|plane\b|droite|line\b|"
                             r"point|distance|milieu|midpoint|norme|norm\b|t[ée]tra[èe]dre|triangle|angle|projet|project", re.I)

# round 25 (part A): notations and phrasings of school exercises
_ORDINAL_ROOTS = {"quatrieme": 4, "cinquieme": 5, "sixieme": 6, "septieme": 7, "huitieme": 8, "neuvieme": 9, "dixieme": 10,
                  "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
_EXERCISE_RULES += [
    (r"\b(X|Y)\s*~\s*P\s*\(", r"\1 ~ Poisson("),                                     # P(λ): French notation of Poisson
    (r"\b(X|Y)\s+(?:uniforme|suit\s+une\s+loi\s+uniforme|uniform(?:ly\s+distributed)?)\s+(?:sur|on|over)\s+\[\s*([-\d.]+)\s*[,;]\s*([-\d.]+)\s*\]",
     r"\1 ~ U(\2, \3)"),
    (r"^(?:inverse\s+normal(?:\s+cdf)?|invnorm|norm\.?s?\.?inv|loi\s+normale\s+inverse)\s*\(?\s*(0?[.,]\d+)\s*\)?$",
     r"quantile d'ordre \1 de la loi normale centrée réduite"),
    (r"^racine\s+(quatri[eè]me|cinqui[eè]me|sixi[eè]me|septi[eè]me|huiti[eè]me|neuvi[eè]me|dixi[eè]me)\s+(?:de\s+|d')",
     lambda m: f"racine {_ORDINAL_ROOTS[m.group(1).lower().replace('è', 'e')]}-ième de "),
    (r"^(?:the\s+)?(fourth|fifth|sixth|seventh|eighth|ninth|tenth)\s+root\s+of\s+",
     lambda m: f"racine {_ORDINAL_ROOTS[m.group(1).lower()]}-ième de "),
    (r"^(?:the\s+)?(?:number\s+of\s+)?permutations\s+of\s+(\d+)(?:\s+(?:objects|items|elements|things))?\s+(?:taken\s+)?(\d+)(?:\s+at\s+a\s+time)?$",
     r"arrangements de \2 parmi \1"),
    (r"^(\d+)\s*P\s*(\d+)$", r"arrangements de \2 parmi \1"),
    (r"^(?:l')?arrondi\s+(?:de\s+|d')", "arrondir "),
    (r"^(?:l')?(?:[ée]criture|notation|forme)\s+scientifique\s+(?:de\s+|d')(.+)$", r"\1 en notation scientifique"),
    (r"^(arc(?:sin|cos|tan)|a(?:sin|cos|tan))\s*\(\s*([-\d.,/ ]+?)\s*\)\s+(?:en|in|to)\s+(?:degr[eé]s|degrees|deg|°)$",
     r"\1(\2) rad en degrés"),
    (r"^binomial(?:\s+probability|\s+distribution)?\s*,?\s*n\s*=\s*(\d+)\s*,?\s*p\s*=\s*([\d.]+)\s*,?\s*k\s*=\s*(\d+)$",
     r"P(X = \3) for X ~ B(\1, \2)"),
    (r"(\b[a-z]\b|\d+(?:[.,]\d+)?)\s+(?:(?:[àa]\s+la\s+)?puissance\s+|(?:raised\s+)?to\s+the\s+(?:power\s+(?:of\s+)?|(?=\d)))(-?\d+)(?:(?:th|st|nd|rd)(?:\s+power)?)?\b", r"\1^\2"),
    (r"^(?:le\s+)?(?:quotient|reste)\s+(?:et\s+(?:le\s+)?(?:quotient|reste)\s+)?de\s+la\s+division\s+euclidienne", "division euclidienne"),
    (r"^(?:hex(?:ad[ée]cimal)?\s+)?(?!0[xbo])(?=[0-9a-f]*[a-f])([0-9a-f]+)\s+(?:en|to|in)\s+(?:d[ée]cimal|base\s+10)$", r"0x\1 en décimal"),
    (r"^(?:hex(?:ad[ée]cimal)?)\s+(?!0[xbo])([0-9a-f]+)\s+(?:en|to|in)\s+(?:d[ée]cimal|base\s+10)$", r"0x\1 en décimal"),
    (r"^(?:binary|binaire)\s+([01]+)\s+(?:en|to|in)\s+(?:d[ée]cimal|base\s+10)$", r"0b\1 en décimal"),
    (r"^(?:octal)\s+([0-7]+)\s+(?:en|to|in)\s+(?:d[ée]cimal|base\s+10)$", r"0o\1 en décimal"),
    (r"\b(sin|cos|tan|cot|sec|csc)\s*\(\s*([^()]+?)\s*(?:rad|radians?)\s*\)", r"\1(\2)"),
]


# round 26 (part A): more notations and phrasings (« carré de 5 », « quotient de 17 par 5 », « 45°30' en radians », « 20th derivative »)
_ROMAN_STRICT = re.compile(r"^M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


def _dms_degrees(m):
    from fractions import Fraction
    d = Fraction(m.group(1)) + Fraction(m.group(2)) / 60 + Fraction((m.group(3) or "0").replace(",", ".")) / 3600
    return f"({d.numerator}/{d.denominator})°" if d.denominator != 1 else f"{d.numerator}°"


def _nth_derivative(n, body):
    var = next((v for v in "xtyz" if re.search(rf"(?<![a-z]){v}(?![a-z])", body)), "x")
    return f"d^{n}/d{var}^{n} {body}"


def _with_function(m):
    """« f/2 avec f(x) = x^2 » -> « (x^2)/2 »: the function's expression put in place of f."""
    expr, name, var, body = m.group(1), m.group(2), m.group(3), m.group(4).strip()
    if "'" in expr or not re.search(rf"(?<![A-Za-z]){name}(?![A-Za-z])", expr):
        return m.group(0)
    called = re.sub(rf"(?<![A-Za-z]){name}\s*\(([^()]*)\)",
                    lambda c: "(" + re.sub(rf"(?<![A-Za-z]){var}(?![A-Za-z])", f"({c.group(1)})", body) + ")", expr)
    return re.sub(rf"(?<![A-Za-z]){name}(?![A-Za-z(])", f"({body})", called)


_EXERCISE_RULES += [
    (r"^(?:est-ce\s+que\s+)?(\d+)\s+(?:est\s+)?(?:un\s+)?carr[ée]\s+parfait\s*\??$", r"\1 est-il un carré parfait"),
    (r"^carr[ée]\s+parfait\s+(\d+)$", r"\1 est-il un carré parfait"),
    (r"^(?:le\s+)?carr[ée]\s+(?:de\s+|d')(?!un\b|une\b|c[oô]t[ée]|diagonale|p[ée]rim[èe]tre|aire|surface)(.+)$", r"(\1)^2"),
    (r"^(?:the\s+)?square\s+of\s+(?!side|a\b|an\b|the\s+side|diagonal|perimeter|area)(.+)$", r"(\1)^2"),
    (r"^(?:le\s+)?cube\s+(?:de\s+|d')(?!un\b|une\b|c[oô]t[ée]|ar[eê]te|volume)(\S.*)$", r"(\1)^3"),
    (r"^(?:the\s+)?cube\s+of\s+(?!side|edge|a\b|an\b|volume)(.+)$", r"(\1)^3"),
    (r"^(?:la\s+)?puissance\s+(\d+)\s+(?:de\s+|d')(.+)$", r"(\2)^\1"),
    (r"^(?:le\s+)?(?:quotient|reste)\s+(?:de\s+|d')(\d+)\s*(?:(?:divis[ée]\s+)?par\s+|/\s*)(\d+)$", r"division euclidienne de \1 par \2"),
    (r"^(?:the\s+)?(?:quotient|remainder)\s+(?:of\s+|when\s+)?(\d+)\s+(?:is\s+)?(?:divided\s+)?by\s+(\d+)$", r"division euclidienne de \1 par \2"),
    (r"^(?:la\s+)?somme\s+(?:des\s+(?:termes|entiers|nombres)\s+)?(?:de\s+|d')(-?\d+)\s+(?:à|a|jusqu'à)\s+(-?\d+)$", r"somme de k pour k de \1 à \2"),
    (r"^(?:the\s+)?sum\s+(?:of\s+(?:the\s+)?(?:integers|numbers|terms)\s+)?(?:from\s+)?(-?\d+)\s+(?:to|through)\s+(-?\d+)$", r"sum of k for k from \1 to \2"),
    (r"^(?:the\s+)?sum\s+of\s+(?:the\s+)?squares\s+(?:of|from)\s+(?:the\s+(?:numbers|integers)\s+)?(?:from\s+)?(\d+)\s+(?:to|through)\s+(\d+)$",
     r"sum of k^2 for k from \1 to \2"),
    (r"^(?:the\s+)?sum\s+of\s+(?:the\s+)?cubes\s+(?:of|from)\s+(?:the\s+(?:numbers|integers)\s+)?(?:from\s+)?(\d+)\s+(?:to|through)\s+(\d+)$",
     r"sum of k^3 for k from \1 to \2"),
    (r"(?<![A-Za-z])PI(?![A-Za-z])", "pi"),
    (r"^\s*([mdclxvi]{4,})\s*$", lambda m: m.group(1).upper() if _ROMAN_STRICT.match(m.group(1).upper()) else m.group(0)),
    (r"^(?:la\s+)?r[ée]solution\s+(?:de\s+|d')(?:l'[ée]quation\s+)?", "résoudre "),
    (r"^(?:r[ée]soudre\s+)?(?:l'|une\s+)?(?:[ée]quation\s+)?diophantienne\s+(x\s*\^\s*2\s*-\s*\d+\s*\*?\s*y\s*\^\s*2\s*=\s*-?\s*1)$", r"équation de Pell \1"),
    (r"^r[ée]soudre\s+(?:l'|une\s+)?(?:[ée]quation\s+)?diophantienne\s+", "équation diophantienne "),
    (r"^(?:r[ée]soudre\s+)?(?:l'|une\s+)?(?:[ée]quation\s+)?diff[ée]rentielle\s+(?:lin[ée]aire\s+)?(?:homog[eè]ne\s+)?(?:du\s+(?:premier|second|1er|2nd|2e|"
     r"deuxi[eè]me|troisi[eè]me)\s+ordre|d'ordre\s+\d+)\s+(?:lin[ée]aire\s+)?(?:homog[eè]ne\s+)?(?::\s*)?", "résoudre "),
    (r"^(?:solve\s+)?(?:the\s+|a\s+)?(?:first|second|third|1st|2nd|3rd)[- ]order\s+(?:linear\s+)?(?:homogeneous\s+)?(?:ode|differential\s+equation)\s*:?\s*",
     "solve "),
    (r"^(?:inverser|inverse\s+de)\s+(?:la\s+)?matrice\s+", "inverse de "),
    (r"^(?:invert|inverse\s+of)\s+(?:the\s+)?matrix\s+", "inverse de "),
    (r"^(?:la\s+)?matrice(?:\s+carr[ée]e)?\s+(?=\[)", ""),
    (r"^(?:the\s+)?(?:square\s+)?matrix\s+(?=\[)", ""),
    (r"^inverser\s+(?=[a-z]\s*\()", "réciproque de "),
    (r"^(r[ée]soudre\s+.+?)\s*,?\s+(?:si|avec|pour|lorsque|quand|o[uù])\s+([a-z])\s*(>=|≥|>)\s*(-?[\d.]+)\s*$", r"\1 sur [\4, +oo[ ;\3"),
    (r"^(r[ée]soudre\s+.+?)\s*,?\s+(?:si|avec|pour|lorsque|quand|o[uù])\s+([a-z])\s*(<=|≤|<)\s*(-?[\d.]+)\s*$", r"\1 sur ]-oo, \4] ;\3"),
    (r"^(solve\s+.+?)\s*,?\s+(?:if|for|with|where|when)\s+([a-z])\s*(>=|≥|>)\s*(-?[\d.]+)\s*$", r"\1 sur [\4, +oo[ ;\3"),
    (r"^(solve\s+.+?)\s*,?\s+(?:if|for|with|where|when)\s+([a-z])\s*(<=|≤|<)\s*(-?[\d.]+)\s*$", r"\1 sur ]-oo, \4] ;\3"),
    (r"\[([^\[\]]+), \+oo\[ ;>$", r"]\1, +oo["),
    (r"\[([^\[\]]+), \+oo\[ ;(?:>=|≥)$", r"[\1, +oo["),
    (r"\]-oo, ([^\[\]]+)\] ;<$", r"]-oo, \1["),
    (r"\]-oo, ([^\[\]]+)\] ;(?:<=|≤)$", r"]-oo, \1]"),
    (r"^(?:p|a|npr)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", r"arrangements de \2 parmi \1"),
    (r"^(?:estimate|estimer|estime|approximate|approximer)\s+", ""),
    (r"(\d+)\s*°\s*(\d+)\s*['′](?:\s*(\d+(?:[.,]\d+)?)\s*(?:\"|″|''))?(?=\s+(?:en|in|to)\s+(?:radians?|rad|grades?|gons?)\b)", _dms_degrees),
    (r"^(?:la\s+)?note\s+(?:de\s+)?(\d+(?:[.,]\d+)?)\s+sur\s+(\d+)\s+en\s+pourcentage$", r"\1 sur \2 en pourcentage"),
    (r"^(\d+)\s+in\s+(\d+)\s+(?:chances?\s+|odds\s+)?(?:as\s+an?|in|to|into)\s+percent(?:age)?$", r"\1/\2 as a percentage"),
    (r"^(?:le\s+)?quota\s+(?:de\s+)?(?=\d)", ""),
    (r"^(?:the\s+)?quota\s+of\s+(?=\d)", ""),
    (r"^(?:le\s+)?point\s+milieu\s+(?:de\s+\[?[A-Z]{2}\]?\s*(?:,|avec)\s+|entre\s+|de\s+)", "milieu de "),
    (r"^(?:la\s+)?distance\s+(?:between|entre)\s+(-?\d+(?:\.\d+)?)\s+(?:and|et)\s+(-?\d+(?:\.\d+)?)$", r"|\2 - (\1)|"),
    (r"^(?:l')?intervalle\s+(?=[\[\]].*(?:\bunion\b|∪|\binter(?:section)?\b|∩))", ""),     # a single [1, 5] would read as a vector
    (r"^(?:read|lire)\s+(.+?\s+(?:in\s+words|en\s+(?:toutes\s+)?lettres))$", r"\1"),
    (r"^(?:la\s+)?lecture\s+(?:de\s+|d')(.+?\s+en\s+(?:toutes\s+)?lettres)$", r"\1"),
    (r"^(?:predict|find|give)\s+the\s+next\s+(?:term|number)s?\s+(?:of\s+|in\s+)?(?:the\s+sequence\s+)?", "next term of "),
    (r"^(?:pr[ée]dire|trouver|donner)\s+le\s+(?:terme|nombre)\s+suivant\s+(?:de\s+(?:la\s+suite\s+)?)?", "terme suivant "),
    (r"\bbessel\s+([jy])\s*\(", lambda m: f"bessel{m.group(1).lower()}("),
    (r"^(?:le\s+)?nombre\s+de\s+bernoulli\s+(?:b\s*_?\s*)?(\d+)$", r"bernoulli(\1)"),
    (r"^(?:the\s+)?bernoulli\s+number\s+(?:b\s*_?\s*)?(\d+)$", r"bernoulli(\1)"),
    (r"^(?:l')?allure\s+(?:de\s+la\s+courbe\s+)?(?:de\s+|d')", "étude de "),
    (r"^(?:the\s+)?shape\s+of\s+(?:the\s+(?:graph|curve)\s+of\s+)?", "study of "),
    (r"^(?:la\s+)?gamme\s+(?:de\s+|d')(.+?)\s+sur\s+(\[.+\])$", r"image de \2 par \1"),
    (r"^(?:the\s+)?image\s+of\s+(\[.+\])\s+under\s+(.+)$", r"image de \1 par \2"),
    (r"^(.+?)\s+(?:avec|with|o[uù]|where)\s+([a-z])\s*\(\s*([a-z])\s*\)\s*=\s*(.+)$", _with_function),
    (r"^(?:(?:le\s+)?type|(?:la\s+)?nature|(?:la\s+)?g[ée]om[ée]trie)\s+(?:du\s+|d'un\s+|of\s+(?:a\s+|the\s+)?)?triangle\s+(?:de\s+c[oô]t[ée]s\s+|with\s+sides\s+)?"
     r"(\d+(?:\.\d+)?)[\s,;]+(\d+(?:\.\d+)?)[\s,;]+(\d+(?:\.\d+)?)$", r"triangle de côtés \1, \2, \3"),
    (r"^triangle\s+(?:with\s+sides\s+)?(\d+(?:\.\d+)?)[\s,;]+(\d+(?:\.\d+)?)[\s,;]+(\d+(?:\.\d+)?)$", r"triangle de côtés \1, \2, \3"),
    (r"^(?:un\s+|le\s+)?polygone\s+r[ée]gulier\s+(?:[àa]|de)\s+(\d+)\s+c[oô]t[ée]s$", r"angle intérieur d'un polygone régulier à \1 côtés"),
    (r"^(?:an?\s+|the\s+)?regular\s+polygon\s+with\s+(\d+)\s+sides$", r"interior angle of a regular polygon with \1 sides"),
    (r"^(?:un\s+|le\s+)?cube\s+(?:de\s+c[oô]t[ée]|d'ar[eê]te)\s+", "volume d'un cube de côté "),
    (r"^(?:an?\s+|the\s+)?cube\s+(?:with|of)\s+(?:side|edge)(?:\s+length)?\s+", "volume of a cube with side "),
    (r"^(?:the\s+)?volume\s+of\s+an?\s+(\d+(?:\.\d+)?)\s*[x×]\s*\1\s*[x×]\s*\1\s+cube$", r"volume of a cube with side \1"),
    (r"^(?:(?:the\s+)?unit\s+step(?:\s+function)?|heaviside(?:\s+step)?(?:\s+function)?|(?:la\s+)?fonction\s+(?:[ée]chelon|de\s+heaviside)(?:\s+unit[ée])?|"
     r"[ée]chelon\s+unit[ée])\s+u\s*\((.+)\)$", r"Heaviside(\1)"),
    (r"(?<![A-Za-z])heaviside\s*\(", "Heaviside("),
    (r"^racine\s+(\d+)\s*(?:e|[eè]me|-?i[eè]me)\s+(?:de\s+|d')(.+?)\s+(avec\s+\d+\s+(?:chiffres|d[ée]cimales))$", r"(\2)^(1/\1) \3"),
    (r"^(?:the\s+)?(\d+)(?:st|nd|rd|th)\s+root\s+of\s+(.+?)\s+(to\s+\d+\s+(?:digits|decimal\s+places|places))$", r"(\2)^(1/\1) \3"),
    (r"^(?:the\s+)?(?:first\s+)?digits\s+of\s+(.+?)\s+to\s+(\d+)\s+(?:places|digits|decimal\s+places|decimals)$", r"\1 to \2 digits"),
    (r"^(?:la\s+)?d[ée]riv[ée]e\s+(?:(\d+)\s*(?:e|[eè]me|-?i[eè]me)|d'ordre\s+(\d+))\s+(?:de\s+|du\s+|d')(.+)$",
     lambda m: _nth_derivative(m.group(1) or m.group(2), m.group(3))),
    (r"^(?:the\s+)?(\d+)(?:st|nd|rd|th)\s+derivative\s+of\s+(.+)$", lambda m: _nth_derivative(m.group(1), m.group(2))),
    (r"^(?:the\s+)?derivative\s+of\s+order\s+(\d+)\s+of\s+(.+)$", lambda m: _nth_derivative(m.group(1), m.group(2))),
]


# round 27 (part A): word problems of arithmetic (« la moitié de 7/3 », « carré de la somme de 3 et 4 »), named objects
# (graphe de Petersen, J(41, 3)), systems, limits from one side, matrix powers and more school phrasings
_PETERSEN = "A-B, B-C, C-D, D-E, E-A, A-F, B-G, C-H, D-I, E-J, F-H, H-J, J-G, G-I, I-F"
_NUM27 = r"-?\d+(?:[.,/]\d+)?(?:\^\d+)?"


def _path_ends(m):
    """« plus court chemin A-B 4, B-C 2, A-C 7 »: from the first vertex to the last one, in alphabetical order."""
    names = sorted({v for e in re.findall(r"([A-Za-z0-9]+)\s*(?:->|→|-|–)\s*([A-Za-z0-9]+)", m.group(2)) for v in e})
    if len(names) < 2:
        return m.group(0)
    word = "plus court chemin de {a} à {b}, " if m.group(1).lower().startswith("plus") else "shortest path from {a} to {b}, "
    return word.format(a=names[0], b=names[-1]) + m.group(2)


_EXERCISE_RULES += [
    (r"^(?:la\s+)?moiti[ée]\s+(?:de\s+|d')(.+)$", r"(\1)/2"),
    (r"^(?:le\s+)?(?:tiers)\s+(?:de\s+|d')(.+)$", r"(\1)/3"),
    (r"^(?:le\s+)?(?:quart)\s+(?:de\s+|d')(.+)$", r"(\1)/4"),
    (r"^(?:le\s+)?double\s+(?:de\s+|d')(.+)$", r"2*(\1)"),
    (r"^(?:le\s+)?triple\s+(?:de\s+|d')(.+)$", r"3*(\1)"),
    (r"^(?:one\s+)?half\s+(?:of\s+)?(?=[\d(])(.+)$", r"(\1)/2"),
    (r"^(?:a\s+|one\s+)?third\s+of\s+(?=[\d(])(.+)$", r"(\1)/3"),
    (r"^(?:a\s+|one\s+)?quarter\s+of\s+(?=[\d(])(.+)$", r"(\1)/4"),
    (r"^(?:twice|double)\s+(?:of\s+)?(?=[\d(])(.+)$", r"2*(\1)"),
    (rf"(?:\bla\s+)?\bsomme\s+(?:de\s+|des\s+nombres\s+)({_NUM27})\s+et\s+({_NUM27})(?![\w.,/^])", r"(\1 + \2)"),
    (rf"(?:\ble\s+)?\bproduit\s+(?:de\s+|des\s+nombres\s+)({_NUM27})\s+et\s+({_NUM27})(?![\w.,/^])", r"(\1*\2)"),
    (rf"(?:\bla\s+)?\bdiff[ée]rence\s+(?:de\s+|entre\s+)({_NUM27})\s+et\s+({_NUM27})(?![\w.,/^])", r"(\1 - \2)"),
    (rf"(?:\bthe\s+)?\bsum\s+of\s+({_NUM27})\s+and\s+({_NUM27})(?![\w.,/^])", r"(\1 + \2)"),
    (rf"(?:\bthe\s+)?\bproduct\s+of\s+({_NUM27})\s+and\s+({_NUM27})(?![\w.,/^])", r"(\1*\2)"),
    (rf"(?:\bthe\s+)?\bdifference\s+(?:of|between)\s+({_NUM27})\s+and\s+({_NUM27})(?![\w.,/^])", r"(\1 - \2)"),
    (r"^(?:le\s+)?produit\s+des\s+(?:nombres|entiers)(?:\s+naturels)?\s+de\s+(-?\d+)\s+(?:à|a|jusqu'à)\s+(-?\d+)$", r"produit de k pour k de \1 à \2"),
    (r"^(?:the\s+)?product\s+of\s+(?:the\s+)?(?:numbers|integers)\s+(?:from\s+)?(-?\d+)\s+(?:to|through)\s+(-?\d+)$", r"product of k for k from \1 to \2"),
    (r"^(?:ranger|trier|classer|range[rz]?)\s+(?:dans\s+l'ordre|par\s+ordre|en\s+ordre)\s+(croissant|d[ée]croissant)\s*:?\s*(.+)$", r"trier \2 par ordre \1"),
    (r"^(?:arrange|sort|order)\s+in\s+(ascending|descending)\s+order\s*:?\s*(.+)$", r"sort \2 in \1 order"),
    (r"^(?:la\s+)?racine\s+carr[ée]e\s+(?:de\s+|d')(\d+)\s+(?:simplifi[ée]e|sous\s+forme\s+simplifi[ée]e)$", r"simplifier sqrt(\1)"),
    (r"^(.+?)\s+(?:simplifi[ée]e?s?|sous\s+forme\s+simplifi[ée]e)$", r"simplifier \1"),
    (r"^(?:the\s+)?(?:simplified\s+)?square\s+root\s+of\s+(\d+)\s+simplified$", r"simplify sqrt(\1)"),
    (r"^int[ée]grale\s+par\s+parties\s+(?:de\s+|d')(.+)$", r"intégrale de \1 par parties"),
    (r"^(?:le\s+)?(?:prochain\s+terme|terme\s+suivant|nombre\s+suivant)\s+(?:de\s+(?:la\s+suite\s+)?|dans\s+(?:la\s+suite\s+)?)?:?\s*(?=[-\d])", "terme suivant "),
    (r"^(?:le\s+|r[ée]soudre\s+(?:le\s+)?)?syst[eè]me\s+(?:d'[ée]quations\s+)?(?:diff[ée]rentielles\s+)?(?:lin[ée]aires?\s+)?:?\s*(?=.*=.*[,;].*=)", ""),
    (r"^(?:solve\s+)?(?:the\s+)?system\s+(?:of\s+(?:linear\s+|differential\s+)?equations\s+)?:?\s*(?=.*=.*[,;].*=)", ""),
    (r"(\]\])\s*(?:à\s+la\s+(?:puissance\s+)?|to\s+the\s+(?:power\s+(?:of\s+)?)?|puissance\s+)(\d+)(?:e|[eè]me|-?i[eè]me|th)?(?:\s+power)?$", r"\1^\2"),
    (r"^(?:la\s+|the\s+)?(?:puissance|power)\s+(?:de\s+|d'|of\s+)?(?=\[\[.*\]\]\s*\^\s*\d+$)", ""),
    (r"^(?:une\s+|la\s+)?base\s+orthonorm[ée]e\s+(?:de\s+|à\s+partir\s+de\s+|engendr[ée]e\s+par\s+)(?=\()", "orthonormaliser "),
    (r"^(?:an?\s+|the\s+)?orthonormal\s+basis\s+(?:of|for|from)\s+(?=\()", "gram-schmidt "),
    (r"^(?:la\s+)?(longueur|aire|surface)\s+d'un\s+(arc|secteur)(?:\s+(?:de\s+cercle|circulaire|angulaire))?\s+(?:de|d'angle)\s+([^,]+?°)\s+"
     r"(?:et\s+)?(?:de\s+|d'un\s+|avec\s+un\s+)?rayon\s+(\S+)$", r"\1 d'un \2 de rayon \4 et d'angle \3"),
    (r"^(?:the\s+)?(arc\s+length|area)\s+of\s+(?:an?\s+)?((?:circular\s+)?sector|arc)\s+(?:of|with)\s+(?:(?:central\s+)?angle\s+)?([^,]+?°)\s+(?:and\s+)?"
     r"(?:of\s+|with\s+)?(?:a\s+)?radius\s+(\S+)$", r"\1 of a \2 of radius \4 and angle \3"),
    (r"^(?:l')?angle\s+entre\s+(?:deux|les)\s+droites\s+de\s+pentes?\s+(-?[\d./]+)\s+et\s+(-?[\d./]+)$", r"angle entre les droites y = (\1)x et y = (\2)x"),
    (r"^(?:the\s+)?angle\s+between\s+(?:two|the)\s+lines\s+(?:with|of)\s+slopes?\s+(-?[\d./]+)\s+and\s+(-?[\d./]+)$", r"angle between the lines y = (\1)x and y = (\2)x"),
    (r"^(?:la\s+)?conversion\s+(?:de\s+|d')?(?=\d)", ""),
    (r"^conversion\s+(?:of\s+)?(?=\d)", ""),
    (r"^(?-i:J)\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)$", r"josephus(\1, \2)"),
    (r"(\d+(?:\.\d+)?)\s*%\s*(?:de\s+|d'|of\s+)([a-z])\b(?=.*=)", r"\1/100*\2"),
    (r"^(?:la\s+|une\s+)?congruences?\s*:?\s*(?=.*(?:≡|\bmod\b))", ""),
    (r"^(?:the\s+|a\s+)?congruences?\s*:?\s*(?=.*(?:≡|\bmod\b))", ""),
    (r"(\d|oo)\s+(?:par\s+(?:la\s+)?droite|(?:à|a)\s+droite|par\s+valeurs\s+sup[ée]rieures|from\s+the\s+right|from\s+above)$", r"\1+"),
    (r"(\d|oo)\s+(?:par\s+(?:la\s+)?gauche|(?:à|a)\s+gauche|par\s+valeurs\s+inf[ée]rieures|from\s+the\s+left|from\s+below)$", r"\1-"),
    (r"^(?:the\s+|an?\s+)?(\d+)\s*(?:[x×]|by)\s*(\d+)\s+identity\s+matrix$", r"identity matrix \1x\2"),
    (r"^(?:la\s+)?matrice\s+identit[ée]\s+(\d+)\s*[x×]\s*(\d+)$", r"matrice identité \1x\2"),
    (r"^(simplifier|simplify)\s+(?:l'|une\s+|the\s+|an?\s+)?(?:expression\s+|formule\s+|formula\s+)?(?:bool[ée]enne|logique|boolean|logical)\s*(?:expression\s+|formula\s+)?:?\s*",
     r"\1 "),
    (r"^(?:les\s+|tous\s+les\s+)?chiffres\s+(?:de\s+|du\s+nombre\s+)(\d+\s*!)$", r"\1"),
    (r"^(?:the\s+|all\s+(?:the\s+)?)?digits\s+of\s+(\d+\s*!)$", r"\1"),
    (r"^(plus\s+court\s+chemin|shortest\s+path)\s+(?:dans\s+(?:le\s+graphe\s+)?|in\s+(?:the\s+graph\s+)?)?:?\s*"
     r"((?:[A-Za-z0-9]+\s*(?:->|→|-|–)\s*[A-Za-z0-9]+\s*(?::|=)?\s*\d+(?:\.\d+)?\s*(?:,|;|\bet\b|\band\b)?\s*)+)$", _path_ends),
    (r"\b(?:le\s+|du\s+)?graphe\s+de\s+petersen\b", "du graphe " + _PETERSEN),
    (r"\b(?:the\s+)?petersen\s+graph\b", "the graph " + _PETERSEN),
    (r"^(?:la\s+)?(?:fonction\s+)?gamma\s+(?:de\s+|d'|en\s+)(.+)$", r"gamma(\1)"),
    (r"^(?:the\s+)?gamma\s+function\s+(?:of\s+|at\s+)?(.+)$", r"gamma(\1)"),
    (r"^(?:le\s+)?th[ée]or[eè]me\s+(?:des\s+restes\s+)?chinois\s*:?\s*", "restes chinois "),
    (r"^(?:the\s+)?chinese\s+remainders?(?!\s*theorem)\s*:?\s*(?=\S)", "chinese remainder theorem "),
    (r"^(?:le\s+)?(?:code\s+)?binaire\s+(?:de\s+|du\s+caract[eè]re\s+|de\s+la\s+lettre\s+)([A-Za-z])$", r"code ASCII de \1"),
    (r"^(?:the\s+)?binary\s+(?:code\s+)?of\s+(?:the\s+letter\s+|the\s+character\s+)?([A-Za-z])$", r"ASCII code of \1"),
    (r"^(?-i:(?=.*\d)(?=.*[A-Z]{2})((?:[A-Z]+|\d+)(?:\s*[+×*-]\s*(?:[A-Z]+|\d+))+\s*=\s*(?:[A-Z]+|\d+)))$", r"cryptarithme \1"),
]


# round 28: English phrasings found in the docs review
_EXERCISE_RULES += [
    (r"^(?:for\s+(?:which|what)|from\s+which|(?:what\s+is\s+)?the\s+smallest|smallest)\s+(?:integer\s+|value\s+of\s+)?n\s+"
     r"(?:is|does|do|are|such\s+that|with|so\s+that|for\s+which)\s+(?:we\s+have\s+)?(?=.*\bn\b.*[<>≤≥])(.+?)\s*\??$", r"solve \1"),
    (r"^(\d+)\s*h\s*(\d+)\s*min\s*([+-])\s*(\d+)\s*h\s*(\d+)\s*min$", r"\1h\2 \3 \4h\5"),
    (r"^power[- ]reduc(?:e|tion\s+(?:of|for))\s+(.+)$", r"linearize \1"),
    (r"\s+for\s+(?:each|every)\s+(?:value\s+of\s+)?([a-z])$", r" for all \1"),
    (r"^(\d[\d,.]*)\s+(?:per|a)\s+month\s+(?:annually|per\s+year|yearly|a\s+year)$", r"\1 per month in yearly"),
    (r"\$\s*(\d+(?:\.\d+)?)\s+(?:per|a|/)\s*kWh\b", r"\1 $/kWh"),
    (r"^how\s+many\s+pages\s+(?:is|are|for|make)\s+(\d[\d,]*)\s+words\s*\??$", r"\1 words in pages"),
    (r"^what\s+(?:does|do)\s+(?:an?\s+|the\s+)?uv\s+index\s+(?:of\s+)?(\d+(?:\.\d+)?)\s+mean\s*\??$", r"UV index meaning \1"),
    (r"\b(carbon|uranium|iodine|cobalt|radium|plutonium|radon|potassium|caesium|cesium|strontium)-(\d{1,3})\b", r"\1 \2"),
]

# round 29 (« write » is already stripped by clean_query)
_EXERCISE_RULES += [
    (r"^(?:express\s+|rewrite\s+)?(.+?)\s+(?:in\s+terms\s+of|using)\s+multiple\s+angles$", r"linearize \1"),
]

def _exercise_rewrite(q):
    """« Résoudre dans R l'équation x^2 = 4 » -> « résoudre x^2 = 4 dans R », and similar textbook wordings."""
    s = q
    for _ in range(4):
        before = s
        for pat, rep_ in _EXERCISE_RULES:
            s = re.sub(pat, rep_, s, flags=re.I).strip()
        if _GEOMETRY_WORDS.search(s):          # u(1, 2, -1), A(1, 0, 0): named vectors and points
            s = re.sub(r"(?<![A-Za-z_])[A-Za-z](?:_?\d)?\s*(?=\(\s*-?[\d.]+(?:\s*[,;]\s*-?[\d./]+){1,2}\s*\))", "", s)
        if s == before:
            break
    return s


_PERCENT_TEXT = re.compile(r"(?<=\d)[ \u00a0\u202f]+(?=%(?!\s*\d))")
_PERCENT_TEX = re.compile(r"(?<=\d)\s*(?:\\[,;: ]|~|\s)\s*(?=\\%)")


def _english_percent(node):
    """English writes 12%, French 12 % (the engine's texts are written in French typography): in place, every text and
    LaTeX string of the pods and their steps."""
    if isinstance(node, list):
        for v in node:
            _english_percent(v)
    elif isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str):
                if k in ("latex", "narrow"):
                    node[k] = _PERCENT_TEX.sub("", v)
                elif k in ("text", "caption", "title"):
                    node[k] = _PERCENT_TEXT.sub("", v)
            elif isinstance(v, (list, dict)):
                _english_percent(v)


def _answer(query: str) -> dict:
    t0 = time.monotonic()
    out = {"query": query, "pods": []}
    try:
        q = clean_query(from_latex(query or ""))
    except ParseError as exc:                      # an unknown or unbalanced LaTeX command
        out["error"] = str(exc)
        out["hint"] = examples_hint()
        return out
    q, wants_steps = split_steps_request(q)
    q, numeric = split_numeric_request(q)
    q = clean_query(q)
    if wants_steps:
        out["show_steps"] = True
    if not q:
        out["error"] = T("Saisissez une requête.")
        return out
    res = Result()
    res.numeric = numeric
    status = _run_handlers(_suffix_command(q), res)
    if status.get("error") or (not status.get("warning") and not _has_result(res)):
        # textbook wording (« Résoudre dans R l'équation … », « Soit f(x) = … . Calculer f'(x) »): a second try, reworded
        q2 = _exercise_rewrite(q)
        if q2 != q:
            q2, steps2 = split_steps_request(q2)
            q2, numeric2 = split_numeric_request(q2)
            res2 = Result()
            res2.numeric = numeric or numeric2
            status2 = _run_handlers(_suffix_command(clean_query(q2)), res2)
            if not status2.get("error") and _has_result(res2):
                res, status = res2, status2
                if steps2:
                    out["show_steps"] = True
    out.update(status)
    out["pods"] = res.pods
    if i18n.get_lang() == "en":
        _english_percent(out["pods"])
    if res.volatile:
        out["volatile"] = True
    if res.timed_out:
        out["timed_out"] = res.timed_out
    if not out.get("error") and not out.get("warning") and \
            len([p for p in res.pods if p["title"] != T("Interprétation")]) == 0:
        out["error"] = T("Aucun résultat n'a pu être calculé pour cette requête.")
        out["hint"] = examples_hint()
    out["elapsed"] = round(time.monotonic() - t0, 3)
    return out
