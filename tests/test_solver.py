import math
from dataclasses import replace

import pytest

from core.expressions import (
    ExpressionError, coefficients_to_expression, parse_coefficient_text, parse_expression,
)
from core.solver import (
    CONVERGED_STATUSES, DomainFailure, SolveConfig, solve_newton, validate_config,
)


def solve(text, x0, **kwargs):
    parsed = parse_expression(text)
    config = SolveConfig(x0=x0, **kwargs)
    result = solve_newton(parsed.f, parsed.df, config)
    assert result.config == config
    assert result.updates == len(result.rows)
    assert (result.root is not None) == (result.status in CONVERGED_STATUSES)
    assert result.message and 'Traceback' not in result.message
    return result


def test_t1_fixture_a1():
    result = solve('x^2-4', 3)
    assert result.status == 'converged'
    assert result.root == pytest.approx(2, abs=1e-6, rel=0)
    assert result.updates == 4
    fixture = [
        (0, 3., 5., 6., 2.166667, .833333, .694444),
        (1, 2.166667, .694444, 4.333333, 2.006410, .160256, .025682),
        (2, 2.006410, .025682, 4.012821, 2.000010, .006400, .000041),
        (3, 2.000010, .000041, 4.000020, 2., .000010, 1e-10),
    ]
    for row, expected in zip(result.rows, fixture, strict=True):
        actual = (row.n, row.x, row.fx, row.dfx, row.x_next, row.step_error, row.residual_next)
        assert actual[:-1] == pytest.approx(expected[:-1], abs=1e-5, rel=0)
        assert actual[-1] == pytest.approx(expected[-1], abs=1e-8 if row.n == 3 else 1e-5, rel=0)
        assert row.relative_error_pct == pytest.approx(row.step_error / abs(row.x_next) * 100)
    assert result.last_x == result.root
    assert result.residual == result.rows[-1].residual_next


@pytest.mark.parametrize('text,x0,root,updates', [
    ('cos(x)-x', .5, .739085, 3),
    ('e^x-2', 1, .693147, 4),
])
def test_t2_t3(text, x0, root, updates):
    result = solve(text, x0)
    assert result.status == 'converged'
    assert result.root == pytest.approx(root, abs=1e-6, rel=0)
    assert result.updates == updates


def test_t4_exact_initial_root():
    result = solve('x^2', 0)
    assert result.status == 'converged'
    assert result.root == result.last_x == result.residual == result.updates == 0
    assert result.rows == []


def test_t5_zero_derivative():
    result = solve('x^2-4', 0)
    assert result.status == 'zero_derivative'
    assert result.updates == 0
    assert result.last_x == 0
    assert result.residual == 4
    assert '0' in result.message


def test_t6_zero_derivative_after_update():
    result = solve('x^2+1', 1)
    assert result.status == 'zero_derivative'
    assert result.updates == 1
    assert result.last_x == 0
    assert result.residual == 1
    assert result.rows[0].relative_error_pct is None


def test_t7_same_sign_window():
    result = solve('x^2-1', .8, window=(-2, 2))
    assert result.status == 'converged'
    assert result.root == pytest.approx(1, abs=1e-6, rel=0)
    assert result.updates == 4


@pytest.mark.parametrize('restrict,status,root', [
    (False, 'converged_outside_window', 5), (True, 'root_outside_window', None),
])
def test_t8_window(restrict, status, root):
    result = solve('x-5', 0, window=(-1, 1), restrict_to_window=restrict)
    assert result.status == status
    assert result.root == root
    assert result.last_x == 5
    assert result.residual == 0
    assert result.updates == 1
    if not restrict:
        assert 'outside the plot window' in result.message


def test_t9_initial_domain_error():
    result = solve('ln(x)', -1)
    assert result.status == 'domain_error'
    assert result.updates == 0
    assert result.last_x == -1
    assert result.residual is None


@pytest.mark.parametrize('changes,field', [
    ({'tol': 0}, 'tol'), ({'tol': -1}, 'tol'),
    ({'tol': math.nan}, 'tol'), ({'tol': math.inf}, 'tol'),
    ({'window': (1, 0)}, 'window'), ({'window': (1, 1)}, 'window'),
    ({'window': (0, math.inf)}, 'window'), ({'window': (math.nan, 1)}, 'window'),
    ({'max_iter': 0}, 'max_iter'), ({'max_iter': 1001}, 'max_iter'),
    ({'max_iter': 1.5}, 'max_iter'), ({'max_iter': True}, 'max_iter'),
    ({'x0': math.nan}, 'x0'), ({'x0': math.inf}, 'x0'), ({'x0': 1j}, 'x0'),
    ({'x0': -1, 'lower_bound': 0}, 'lower_bound'),
    ({'lower_bound': math.nan}, 'lower_bound'),
    ({'stop_rule': 'unknown'}, 'stop_rule'),
    ({'deriv_threshold': 0}, 'deriv_threshold'),
    ({'divergence_guard': math.inf}, 'divergence_guard'),
])
def test_t10_invalid_config(changes, field):
    config = replace(SolveConfig(x0=1), **changes)
    message = validate_config(config)
    assert message and field in message
    calls = []
    result = solve_newton(lambda x: calls.append(x), lambda x: calls.append(x), config)
    assert result.status == 'invalid_input'
    assert result.message == message
    assert result.root is result.last_x is result.residual is None
    assert result.updates == 0 and result.rows == []
    assert calls == []


def test_t10_blank_expression():
    with pytest.raises(ExpressionError):
        parse_expression('')


def test_valid_config():
    assert validate_config(SolveConfig(x0=0)) is None
    assert validate_config(SolveConfig(x0=0, max_iter=1000, lower_bound=0)) is None


def test_t11_divergence():
    result = solve('atan(x)', 2)
    assert result.status == 'diverging'
    assert result.updates == 5
    assert [row.x_next for row in result.rows[:4]] == pytest.approx(
        [-3.535744, 13.950959, -279.344066, 122016.998918], abs=1e-6, rel=0)
    assert result.last_x == result.rows[-1].x_next
    assert result.residual == result.rows[-1].residual_next


def test_t12_cycle():
    result = solve('x^3-2x+2', 0, max_iter=50)
    assert result.status == 'not_converged'
    assert result.updates == 50
    assert [row.x_next for row in result.rows] == [1, 0] * 25
    assert result.last_x == 0 and result.residual == 2
    assert 'last approximation, not a root' in result.message


def test_t13_repeated_root():
    result = solve('(x-1)^2', 3)
    assert result.status == 'converged'
    assert result.root == pytest.approx(1.000061, abs=1e-5, rel=0)
    assert result.updates == 15


@pytest.mark.parametrize('tol,updates', [(1e-2, 3), (1e-4, 4), (1e-8, 5)])
def test_t14_tolerance(tol, updates):
    assert solve('x^2-4', 3, tol=tol).updates == updates


def test_t15_coefficient_mode():
    text = coefficients_to_expression(parse_coefficient_text('1, 0, -4'))
    assert solve(text, 3) == solve('x^2-4', 3)


@pytest.mark.parametrize('rule,expected', [('step', 4), ('residual', 3), ('both', 4)])
def test_stop_rules(rule, expected):
    assert solve('x^2-4', 3, stop_rule=rule).updates == expected


def test_convergence_before_divergence():
    result = solve('x-5', 0, divergence_guard=1)
    assert result.status == 'converged' and result.root == 5


def test_exact_root_skips_derivative():
    def forbidden(x):
        pytest.fail('The derivative must not run at an exact initial root')
    result = solve_newton(lambda x: 0, forbidden, SolveConfig(x0=3))
    assert result.status == 'converged' and result.updates == 0


def test_invalid_iterate_not_recorded_or_evaluated():
    calls = []
    def f(x):
        calls.append(x)
        return x + 2
    result = solve_newton(f, lambda x: 1, SolveConfig(x0=1, lower_bound=0))
    assert result.status == 'invalid_iterate'
    assert '-2.0000' in result.message
    assert result.updates == 0 and result.rows == []
    assert result.last_x == -2 and result.residual is None
    assert calls == [1, 1]


@pytest.mark.parametrize('bad', [math.nan, math.inf, -math.inf, complex(1, 0)])
@pytest.mark.parametrize('where', ['initial', 'derivative', 'next'])
def test_bad_evaluation_results(bad, where):
    f = lambda x: bad if where == 'initial' or (where == 'next' and x == 0) else x
    df = lambda x: bad if where == 'derivative' else 1
    result = solve_newton(f, df, SolveConfig(x0=1))
    assert result.status == 'domain_error'
    assert result.root is None and result.rows == [] and result.updates == 0
    assert result.message and 'Traceback' not in result.message
    assert result.last_x == (0 if where == 'next' else 1)
    assert result.residual == (1 if where == 'derivative' else None)


@pytest.mark.parametrize('exception', [DomainFailure, ValueError, OverflowError, ZeroDivisionError])
@pytest.mark.parametrize('where', ['initial', 'derivative', 'next'])
def test_evaluation_exceptions(exception, where):
    def fail(x):
        raise exception('Traceback must not be exposed')
    f = fail if where == 'initial' else lambda x: fail(x) if where == 'next' and x == 0 else x
    df = fail if where == 'derivative' else lambda x: 1
    result = solve_newton(f, df, SolveConfig(x0=1))
    assert result.status == 'domain_error'
    assert result.root is None and result.rows == []
    assert 'Traceback' not in result.message


def test_nonfinite_update_is_diverging_before_next_evaluation():
    calls = []
    def f(x):
        calls.append(x)
        return 1e308
    result = solve_newton(f, lambda x: 1e-11, SolveConfig(x0=1))
    assert result.status == 'diverging'
    assert result.rows == [] and calls == [1, 1]
    assert result.last_x == 1 and result.residual == 1e308


def test_failed_next_evaluation_keeps_only_completed_rows():
    def f(x):
        if x < 0:
            raise DomainFailure()
        return x + 1
    result = solve_newton(f, lambda x: 2, SolveConfig(x0=1))
    assert result.status == 'domain_error'
    assert result.updates == 1 and result.rows[0].x_next == 0
    assert result.last_x == -.5 and result.residual is None


def test_inclusive_step_tolerance():
    result = solve_newton(lambda x: 1, lambda x: 2, SolveConfig(x0=1, tol=.5))
    assert result.status == 'converged'
    assert result.updates == 1 and result.residual == 1


def test_derivative_at_threshold_is_allowed():
    result = solve_newton(lambda x: x * 1e-12, lambda x: 1e-12, SolveConfig(x0=1))
    assert result.status == 'converged' and result.root == 0
