"""Step-by-step solutions (French), rendered by the web UI as an expandable panel."""

from .algebra import det_steps, equation_steps, inverse_steps, system_steps
from .analysis import area_between_steps, extrema_steps, implicit_steps, laplace_steps, recurrence_steps, tangent_steps
from .arith import base_steps, congruence_steps, factor_steps, fraction_steps, gcd_steps, modinv_steps, to_decimal_steps
from .calculus import derivative_steps, integral_steps, limit_steps, series_steps
from .core import NoSteps, Step, flatten, m
from .fourier import fourier_steps
from .inequality import inequality_steps
from .sums import sum_steps
from .linalg import eigen_steps, kernel_steps, rank_steps
from .ode_nonlinear import ode_equations, ode_solve, ode_steps
from .polynomials import complete_square_steps, partial_fraction_steps, poly_division_steps, rational_simplify_steps
from .transforms import expand_steps, factor_poly_steps, gradient_steps, linear_system_steps

__all__ = [
    "NoSteps", "Step", "flatten", "derivative_steps", "integral_steps", "limit_steps", "series_steps",
    "equation_steps", "system_steps", "det_steps", "inverse_steps", "factor_steps", "gcd_steps",
    "expand_steps", "factor_poly_steps", "gradient_steps", "linear_system_steps", "ode_steps", "ode_solve", "ode_equations",
    "inequality_steps", "sum_steps", "area_between_steps", "extrema_steps", "implicit_steps", "laplace_steps",
    "recurrence_steps", "tangent_steps", "base_steps", "congruence_steps", "fraction_steps", "modinv_steps",
    "to_decimal_steps", "complete_square_steps", "partial_fraction_steps", "poly_division_steps", "rational_simplify_steps",
    "eigen_steps", "kernel_steps", "rank_steps", "fourier_steps",
]
