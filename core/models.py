"""Educational concentration models and their physical input constraints."""
from dataclasses import dataclass
import math
from numbers import Real
from typing import Callable
from core.solver import DomainFailure, SolveResult

ASSUMPTIONS = ('Educational model: constant first-order rates, no new pollutant inputs, '
               'uniform flow. Not for treatment or regulatory decisions.')


class ModelInputError(ValueError):
    """Per-field model validation messages."""
    errors: dict[str, str]

    def __init__(self, errors: dict[str, str]) -> None:
        self.errors = errors
        super().__init__('; '.join(f'{field}: {message}' for field, message in errors.items()))


@dataclass(frozen=True)
class ModelProblem:
    key: str
    title: str
    x_label: str
    x_unit: str
    target: float
    start_concentration: float
    floor: float
    f: Callable[[float], float]
    df: Callable[[float], float]
    concentration: Callable[[float], float]
    formula_text: str
    closed_form_root: float | None
    assumptions: str

    def precheck(self) -> SolveResult | None:
        """Prove trivial or unreachable targets before any iteration."""
        if self.target == self.start_concentration:
            return SolveResult('converged', 'The concentration equals the target at the start.',
                               0.0, 0.0, 0.0, 0)
        if self.target > self.start_concentration:
            return SolveResult('target_unreachable',
                               'Concentration is already below the target at the start.',
                               None, None, None, 0)
        if self.target <= self.floor:
            return SolveResult('target_unreachable',
                               'The target is at or below the long-term floor, so it is never reached.',
                               None, None, None, 0)
        return None

    def initial_guess_warning(self, x0: float) -> str | None:
        """Warn when the start is invalid or beyond the target crossing."""
        if x0 < 0:
            return 'Start value must be 0 or more.'
        if not math.isfinite(x0):
            return 'Start value must be a finite real number.'
        if self.f(x0) < 0:
            return 'The guess is past the target and the first step may jump below zero; use a smaller start.'
        return None


def _validate(values: dict[str, float]) -> None:
    errors = {}
    for name, value in values.items():
        try:
            finite = isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite:
            errors[name] = 'Enter a finite real number.'
        elif name == 'Cb' and value < 0:
            errors[name] = 'Background concentration must be zero or greater.'
        elif name != 'Cb' and value <= 0:
            errors[name] = 'Enter a value greater than zero.'
    if 'Cb' in values and 'Cb' not in errors and 'C0' not in errors:
        if values['Cb'] >= values['C0']:
            errors['Cb'] = 'Background concentration must be less than C0.'
    if errors:
        raise ModelInputError(errors)


def _real_function(fn: Callable[[float], float]) -> Callable[[float], float]:
    """Keep numerical overflow from escaping through plots or the solver."""
    def checked(x: float) -> float:
        try:
            if not isinstance(x, Real) or not math.isfinite(x):
                raise ValueError
            value = fn(float(x))
            if not math.isfinite(value):
                raise ValueError
            return float(value)
        except (ValueError, OverflowError, ZeroDivisionError, TypeError):
            raise DomainFailure('The model value is outside the finite real numerical range.') from None
    return checked


def _single_stage(key: str, title: str, C0: float, floor: float,
                  rate: float, target: float, unit: str, formula: str) -> ModelProblem:
    """Share the form F + (C0 - F) exp(-rate*x) for tank and river."""
    concentration = _real_function(lambda x: floor + (C0 - floor) * math.exp(-rate * x))
    f = _real_function(lambda x: concentration(x) - target)
    df = _real_function(lambda x: -(C0 - floor) * math.exp(-rate * x) * rate)
    closed = None
    if floor < target < C0:
        # Differences of logs avoid overflowing an otherwise valid ratio.
        try:
            closed = (math.log(C0 - floor) - math.log(target - floor)) / rate
            if not math.isfinite(closed):
                closed = None
        except (ZeroDivisionError, OverflowError):
            closed = None
    return ModelProblem(key, title, 'Time (h)' if unit == 'h' else 'Distance (km)', unit,
                        target, C0, floor, f, df, concentration, formula, closed, ASSUMPTIONS)


def build_tank(C0: float, k: float, T: float) -> ModelProblem:
    """Build first-order pollutant decay in a tank."""
    _validate({'C0': C0, 'k': k, 'T': T})
    return _single_stage('tank', 'Pollutant Decay', C0, 0.0, k, T, 'h',
                         f'C(t) = {C0:g} * exp(-{k:g} * t); f(t) = C(t) - {T:g}')


def build_river(C0: float, Cb: float, k: float, u: float, T: float) -> ModelProblem:
    """Build single-stage river decay with a nonzero background floor."""
    _validate({'C0': C0, 'Cb': Cb, 'k': k, 'u': u, 'T': T})
    rate = k / u
    if not math.isfinite(rate) or rate <= 0:
        raise ModelInputError({'k': 'The k/u rate is outside the finite positive numerical range.',
                               'u': 'Choose a velocity that keeps k/u finite and positive.'})
    return _single_stage('river', 'River Pollution', C0, Cb, rate, T, 'km',
                         f'C(d) = {Cb:g} + ({C0:g} - {Cb:g}) * exp(-({k:g}/{u:g}) * d); f(d) = C(d) - {T:g}')


def build_wastewater(A: float, B: float, k1: float, k2: float, T: float) -> ModelProblem:
    """Build two-stage decay, allowing either order of positive rates."""
    _validate({'A': A, 'B': B, 'k1': k1, 'k2': k2, 'T': T})
    if not math.isfinite(A + B):
        raise ModelInputError({'A': 'The initial total A+B must be finite.',
                               'B': 'The initial total A+B must be finite.'})
    concentration = _real_function(lambda x: A * math.exp(-k1*x) + B * math.exp(-k2*x))
    f = _real_function(lambda x: concentration(x) - T)
    df = _real_function(lambda x: -A * math.exp(-k1*x) * k1 - B * math.exp(-k2*x) * k2)
    formula = f'C(t) = {A:g} * exp(-{k1:g} * t) + {B:g} * exp(-{k2:g} * t); f(t) = C(t) - {T:g}'
    return ModelProblem('wastewater', 'Wastewater', 'Time (h)', 'h', T, A+B, 0.0,
                        f, df, concentration, formula, None, ASSUMPTIONS)
