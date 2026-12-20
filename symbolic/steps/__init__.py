"""Step-by-step solutions (French), rendered by the web UI as an expandable panel."""

from .algebra import det_steps, equation_steps, inverse_steps, system_steps
from .arith import factor_steps, gcd_steps
from .calculus import derivative_steps, integral_steps, limit_steps, series_steps
from .core import NoSteps, Step, flatten
from .inequality import inequality_steps
from .sums import sum_steps
from .ode import ode_steps
from .transforms import expand_steps, factor_poly_steps, gradient_steps, linear_system_steps

__all__ = [
    "NoSteps", "Step", "flatten", "derivative_steps", "integral_steps", "limit_steps", "series_steps",
    "equation_steps", "system_steps", "det_steps", "inverse_steps", "factor_steps", "gcd_steps",
    "expand_steps", "factor_poly_steps", "gradient_steps", "linear_system_steps", "ode_steps",
    "inequality_steps", "sum_steps",
]
