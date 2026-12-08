import math

import pytest

from core.formatting import conclusion_for_model
from core.models import ModelInputError, build_river, build_tank, build_wastewater
from core.solver import SolveConfig, solve_newton

CASES = [
    (build_tank, dict(C0=100, k=.2, T=10), 11.512925, 11.512925465),
    (build_river, dict(C0=100, Cb=5, k=.2, u=2, T=20), 18.458267, 18.458266905),
    (build_wastewater, dict(A=60, B=40, k1=.5, k2=.1, T=10), 13.920051, None),
]


@pytest.mark.parametrize('builder,params,root,closed_form', CASES)
def test_t17_t19_defaults(builder, params, root, closed_form):
    problem = builder(**params)
    assert problem.precheck() is None
    assert problem.concentration(0) == 100
    assert problem.initial_guess_warning(5) is None
    result = solve_newton(problem.f, problem.df, SolveConfig(x0=5, lower_bound=0.0))
    assert result.status == 'converged'
    assert result.root == pytest.approx(root, abs=1e-6, rel=0)
    assert result.updates == 6
    assert problem.f(5) == problem.concentration(5) - params['T']
    if closed_form is None:
        assert problem.closed_form_root is None
    else:
        assert problem.closed_form_root == pytest.approx(closed_form, abs=1e-6, rel=0)
        assert abs(result.root - problem.closed_form_root) < 1e-8
    h = 1e-5
    numerical = (problem.f(5+h) - problem.f(5-h)) / (2*h)
    assert problem.df(5) == pytest.approx(numerical, abs=1e-7)


def test_t19_fixture_a2_every_row():
    problem = build_wastewater(60, 40, .5, .1, 10)
    result = solve_newton(problem.f, problem.df, SolveConfig(x0=5, lower_bound=0.0))
    fixture = [
        (0, 5., 19.186326, -4.888673, 8.924649, 3.924649, 7.077921),
        (1, 8.924649, 7.077921, -1.984644, 12.490992, 3.566342, 1.586871),
        (2, 12.490992, 1.586871, -1.205227, 13.807648, 1.316657, .115685),
        (3, 13.807648, .115685, -1.035663, 13.919350, .111701, .000717),
        (4, 13.919350, .000717, -1.022857, 13.920051, .000701, 3e-8),
        (5, 13.920051, 3e-8, -1.022778, 13.920051, 3e-8, 0.),
    ]
    assert len(result.rows) == len(fixture)
    for row, expected in zip(result.rows, fixture, strict=True):
        actual = (row.n, row.x, row.fx, row.dfx, row.x_next, row.step_error)
        assert actual == pytest.approx(expected[:-1], abs=1e-5, rel=0)
        assert row.residual_next == pytest.approx(expected[-1], abs=1e-7 if row.n >= 4 else 1e-5, rel=0)
        assert row.relative_error_pct == pytest.approx(row.step_error / abs(row.x_next) * 100)


def test_t20_negative_attempt():
    problem = build_wastewater(60, 40, .5, .1, 10)
    result = solve_newton(problem.f, problem.df, SolveConfig(x0=30, lower_bound=0.0))
    assert result.status == 'invalid_iterate'
    assert result.root is None and result.updates == 0
    assert '-10.2119' in result.message
    assert 'smaller' in problem.initial_guess_warning(30)
    assert '-10.2119' in conclusion_for_model(problem, result)


@pytest.mark.parametrize('builder,params,root,closed_form', CASES)
def test_precheck_trivial_and_unreachable(builder, params, root, closed_form):
    for target in (100, 120):
        problem = builder(**dict(params, T=target))
        result = problem.precheck()
        assert result.updates == 0 and result.rows == []
        assert problem.closed_form_root is None
        if target == 100:
            assert result.status == 'converged' and result.root == result.last_x == 0
            assert result.residual == 0
        else:
            assert result.status == 'target_unreachable' and result.root is None
            assert result.message == 'Concentration is already below the target at the start.'


@pytest.mark.parametrize('target', [5, 1])
def test_t21_river_floor(target):
    problem = build_river(100, 5, .2, 2, target)
    result = problem.precheck()
    assert result.status == 'target_unreachable'
    assert result.root is None and result.updates == 0
    assert problem.closed_form_root is None
    assert result.message == 'The target is at or below the long-term floor, so it is never reached.'


INVALID_FIELDS = [(builder, params, field) for builder, params, _, _ in CASES for field in params]


@pytest.mark.parametrize('builder,params,field', INVALID_FIELDS)
@pytest.mark.parametrize('value', [math.nan, math.inf, -math.inf, -1])
def test_constraints_per_field(builder, params, field, value):
    with pytest.raises(ModelInputError) as caught:
        builder(**dict(params, **{field: value}))
    assert field in caught.value.errors
    assert caught.value.errors[field]
    assert 'Traceback' not in str(caught.value)


@pytest.mark.parametrize('builder,params,field', [case for case in INVALID_FIELDS if case[2] != 'Cb'])
def test_positive_constraints_reject_zero(builder, params, field):
    with pytest.raises(ModelInputError) as caught:
        builder(**dict(params, **{field: 0}))
    assert field in caught.value.errors


@pytest.mark.parametrize('background', [100, 101])
def test_background_must_be_below_initial(background):
    with pytest.raises(ModelInputError) as caught:
        build_river(100, background, .2, 2, 20)
    assert 'Cb' in caught.value.errors


def test_valid_zero_floor_and_any_rate_order():
    assert build_river(100, 0, .2, 2, 20).floor == 0
    assert build_wastewater(60, 40, .1, .5, 10).precheck() is None
    assert build_wastewater(60, 40, .1, .1, 10).precheck() is None


def test_multiple_errors_collected():
    with pytest.raises(ModelInputError) as caught:
        build_tank(-1, 0, math.nan)
    assert set(caught.value.errors) == {'C0', 'k', 'T'}


@pytest.mark.parametrize('builder,params,root,closed_form', CASES)
def test_initial_guess_warning_and_conclusion(builder, params, root, closed_form):
    problem = builder(**params)
    assert problem.initial_guess_warning(-1) == 'Start value must be 0 or more.'
    assert problem.initial_guess_warning(0) is None
    assert 'smaller' in problem.initial_guess_warning(root + 5)
    result = solve_newton(problem.f, problem.df, SolveConfig(x0=5, lower_bound=0.0))
    message = conclusion_for_model(problem, result)
    assert 'Under these assumptions' in message and 'mg/L' in message
    assert f'{root:.6f}' in message
    assert problem.x_unit in message
    if problem.key == 'wastewater':
        assert '13 h 55 min' in message
    if problem.x_unit == 'km':
        assert ' min' not in message
