from dataclasses import dataclass, field
import math
from numbers import Integral, Real
from typing import Callable, Literal

DEFAULT_STOP_RULE = "step"     # "step" | "residual" | "both"; to be confirmed against the class Excel
ITERATION_INDEX_START = 0      # table rows start at n = 0
DEFAULT_TOL = 1e-4
DEFAULT_MAX_ITER = 100
MAX_ITER_CAP = 1000
DERIV_THRESHOLD = 1e-12
DIVERGENCE_GUARD = 1e10

StopRule = Literal["step", "residual", "both"]
Status = Literal[
    "converged", "converged_outside_window", "root_outside_window",
    "invalid_input", "domain_error", "zero_derivative", "not_converged",
    "diverging", "invalid_iterate", "target_unreachable",
]
StatusLiteral = Status
CONVERGED_STATUSES = ("converged", "converged_outside_window")

class DomainFailure(Exception):
    """Raised by f or df when the function is undefined or non-real at x."""

@dataclass(frozen=True)
class IterationRow:
    n: int
    x: float                       # x_n
    fx: float                      # f(x_n)
    dfx: float                     # f'(x_n)
    x_next: float                  # x_{n+1}
    step_error: float              # |x_{n+1} - x_n|
    relative_error_pct: float | None   # step/|x_{n+1}|*100, None if x_{n+1} == 0
    residual_next: float           # |f(x_{n+1})|

@dataclass(frozen=True)
class SolveConfig:
    x0: float
    tol: float = DEFAULT_TOL
    stop_rule: StopRule = DEFAULT_STOP_RULE
    max_iter: int = DEFAULT_MAX_ITER
    window: tuple[float, float] | None = None
    restrict_to_window: bool = False
    lower_bound: float | None = None       # models use 0.0; iterates below it are invalid
    deriv_threshold: float = DERIV_THRESHOLD
    divergence_guard: float = DIVERGENCE_GUARD

@dataclass(frozen=True)
class SolveResult:
    status: Status
    message: str                   # plain language, never a traceback
    root: float | None             # set ONLY for converged statuses
    last_x: float | None           # last iterate / candidate, whatever the status
    residual: float | None         # |f(last_x)| when known
    updates: int                   # number of rows == number of completed updates
    rows: list[IterationRow] = field(default_factory=list)
    config: SolveConfig | None = None

def _finite_real(value: object) -> bool:
    """Reject complex, boolean and non-finite numeric inputs."""
    try:
        return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)
    except (OverflowError, TypeError, ValueError):
        return False


def validate_config(config: SolveConfig) -> str | None:
    """Return a field-specific validation message, or None for valid settings."""
    if not _finite_real(config.x0):
        return 'The x0 starting value must be a finite real number.'
    if not _finite_real(config.tol) or config.tol <= 0:
        return 'The tol tolerance must be a finite real number greater than zero.'
    if (not isinstance(config.max_iter, Integral) or isinstance(config.max_iter, bool)
            or not 1 <= config.max_iter <= MAX_ITER_CAP):
        return f'The max_iter iteration limit must be an integer from 1 to {MAX_ITER_CAP}.'
    if config.window is not None:
        if (not isinstance(config.window, (tuple, list)) or len(config.window) != 2
                or not all(_finite_real(value) for value in config.window)
                or config.window[0] >= config.window[1]):
            return 'The window must contain two finite real endpoints with the first smaller than the second.'
    if config.lower_bound is not None:
        if not _finite_real(config.lower_bound):
            return 'The lower_bound must be a finite real number.'
        if config.x0 < config.lower_bound:
            return 'The x0 starting value must be at or above lower_bound.'
    if config.stop_rule not in ('step', 'residual', 'both'):
        return 'The stop_rule must be step, residual or both.'
    for name in ('deriv_threshold', 'divergence_guard'):
        value = getattr(config, name)
        if not _finite_real(value) or value <= 0:
            return f'The {name} must be a finite real number greater than zero.'
    return None


def _value_at(fn: Callable[[float], float], x: float) -> float:
    """Map callback failures and non-real values to a uniform domain failure."""
    try:
        value = fn(x)
        if not _finite_real(value):
            raise DomainFailure()
        return float(value)
    except Exception:
        # Callback details may contain raw exceptions or user text, so do not expose them.
        raise DomainFailure() from None


def _window_status(x: float, config: SolveConfig) -> tuple[Status, str]:
    """Classify a converged candidate against the optional plot window."""
    if config.window is None or config.window[0] <= x <= config.window[1]:
        return 'converged', 'The approximate root satisfies the selected stopping rule.'
    if config.restrict_to_window:
        return 'root_outside_window', 'The candidate lies outside the restricted window and is not accepted as a root.'
    return 'converged_outside_window', 'The root lies outside the plot window and is accepted.'


def solve_newton(f: Callable[[float], float], df: Callable[[float], float],
                 config: SolveConfig) -> SolveResult:
    """Run Newton-Raphson in the specified evaluation and stopping order."""
    rows: list[IterationRow] = []

    def finish(status: Status, message: str, last_x: float | None,
               residual: float | None) -> SolveResult:
        root = last_x if status in CONVERGED_STATUSES else None
        return SolveResult(status, message, root, last_x, residual, len(rows), rows, config)

    message = validate_config(config)
    if message is not None:
        return finish('invalid_input', message, None, None)
    x = float(config.x0)
    try:
        fx = _value_at(f, x)
    except DomainFailure:
        return finish('domain_error', f'The function is undefined or not finite and real at x={x}.', x, None)
    if fx == 0:
        return finish('converged', 'The starting value is an exact root with no updates needed.', x, 0.0)

    for n in range(ITERATION_INDEX_START, ITERATION_INDEX_START + config.max_iter):
        try:
            fx = _value_at(f, x)
        except DomainFailure:
            return finish('domain_error', f'The function is undefined or not finite and real at x={x}.', x, None)
        try:
            d = _value_at(df, x)
        except DomainFailure:
            return finish('domain_error', f'The derivative is undefined or not finite and real at x={x}.', x, abs(fx))
        if abs(d) < config.deriv_threshold:
            return finish('zero_derivative',
                          f'The derivative at x={x} is below {config.deriv_threshold}, so choose a different starting value.',
                          x, abs(fx))
        x_next = x - fx / d
        if not math.isfinite(x_next):
            return finish('diverging', 'The next iterate is not finite, so choose a different starting value.', x, abs(fx))
        if config.lower_bound is not None and x_next < config.lower_bound:
            return finish('invalid_iterate',
                          f'The attempted value {x_next:.4f} is below the lower bound, so choose a different starting value.',
                          x_next, None)
        try:
            fnext = _value_at(f, x_next)
        except DomainFailure:
            return finish('domain_error',
                          f'The function is undefined or not finite and real at x={x_next}.', x_next, None)
        step = abs(x_next - x)
        residual = abs(fnext)
        relative = None if x_next == 0 else step / abs(x_next) * 100
        rows.append(IterationRow(n, x, fx, d, x_next, step, relative, residual))
        step_ok, residual_ok = step <= config.tol, residual <= config.tol
        stopped = (step_ok if config.stop_rule == 'step' else
                   residual_ok if config.stop_rule == 'residual' else step_ok and residual_ok)
        if fnext == 0 or stopped:
            status, message = _window_status(x_next, config)
            return finish(status, message, x_next, residual)
        if abs(x_next) > config.divergence_guard:
            return finish('diverging',
                          'The iterate exceeds the divergence guard, so choose a different starting value.',
                          x_next, residual)
        x = x_next
    return finish('not_converged',
                  'The iteration limit was reached; the displayed value is the last approximation, not a root.',
                  x, residual)
