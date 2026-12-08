from core.models import ModelProblem
from core.solver import SolveResult


def fmt(x: float | None, places: int = 6) -> str:
    """Format display values, preserving small nonzero magnitudes."""
    if x is None:
        return "—"
    if 0 < abs(x) < 1e-6:
        return f"{x:.{places}g}"
    return f"{x:.{places}f}"


def hours_to_hm(h: float) -> str:
    """Round hours to the nearest minute for display."""
    hours, minutes = divmod(round(h * 60), 60)
    return f"{hours} h {minutes} min"


def conclusion_for_general(result: SolveResult, source: str) -> str:
    """Explain a result without presenting failed candidates as roots."""
    if result.status == 'converged':
        return f'The approximate root is {fmt(result.root)} after {result.updates} updates, with residual {fmt(result.residual)}.'
    if result.status == 'converged_outside_window':
        return f'The approximate root is {fmt(result.root)} and lies outside the original plot window. The graph has widened to include it.'
    messages = {
        'root_outside_window': 'The candidate lies outside your restricted window and is not accepted as a root. Widen the window or remove the restriction.',
        'invalid_input': 'Some inputs are invalid. Correct the marked fields and press Solve.',
        'domain_error': 'The function or derivative is undefined or not finite and real at an iterate. Choose a starting value in its domain or check the function.',
        'zero_derivative': f'The derivative is too close to zero at x = {fmt(result.last_x)}. Choose a different initial guess so the tangent is not horizontal.',
        'not_converged': f'The iteration limit was reached at {fmt(result.last_x)}, the last approximation, not a root. Try another initial guess or increase the iteration limit.',
        'diverging': 'The iterates grew beyond the numerical limit. Try an initial guess closer to a crossing of the zero line.',
        'invalid_iterate': 'The next iterate falls below the allowed lower bound. Try a smaller initial guess within the permitted domain.',
        'target_unreachable': 'The target cannot be reached under the model assumptions. Choose a reachable target.',
    }
    return messages[result.status]


def conclusion_for_model(problem: ModelProblem, result: SolveResult) -> str:
    """Explain physical results with units, assumptions and honest failures."""
    if result.root is not None and result.status in ('converged', 'converged_outside_window'):
        if result.root == 0:
            return f'Under these assumptions, the concentration already equals the target of {fmt(problem.target)} mg/L at the start (0 {problem.x_unit}).'
        duration = f' ({hours_to_hm(result.root)})' if problem.x_unit == 'h' else ''
        return (f'Under these assumptions, the concentration falls to {fmt(problem.target)} mg/L '
                f'after about {fmt(result.root)} {problem.x_unit}{duration}.')
    if result.status == 'target_unreachable':
        return result.message + ' Choose a target above the long-term floor and no greater than the starting concentration.'
    if result.status == 'invalid_iterate':
        return f'The attempted value {result.last_x:.4f} {problem.x_unit} is below zero and is physically invalid. Use a smaller nonnegative initial guess.'
    return conclusion_for_general(result, problem.formula_text)
