import math

import numpy as np
import pytest

from core.expressions import (
    ExpressionError, coefficients_to_expression, evaluate_many,
    parse_coefficient_text, parse_expression,
)
from core.solver import DomainFailure


@pytest.mark.parametrize('text,x,expected', [
    ('2x^2', 3, 18), ('(x+1)(x-1)', 3, 8),
    ('2sin(x)', math.pi / 2, 2), ('3x', 2, 6),
    ('e^x', 1, math.e), ('pi', 0, math.pi), ('e', 0, math.e),
    ('ln(x)', math.e, 1), ('log(x)', math.e, 1), ('log10(x)', 100, 2),
    ('x**2', 3, 9), ('-x^2', 3, -9), ('(-x)^2', 3, 9),
    ('+x', 3, 3), ('1e-3*x', 2, .002), ('1E+2x', 2, 200),
    ('(x+1)/(x-1)', 3, 2), ('2pi', 0, 2 * math.pi),
    ('x(x+1)', 2, 6), ('2x^2-8', 3, 10),
    ('cos(x)', 0, 1), ('tan(x)', 0, 0), ('asin(x)', 0, 0),
    ('acos(x)', 1, 0), ('atan(x)', 0, 0), ('sinh(x)', 0, 0),
    ('cosh(x)', 0, 1), ('tanh(x)', 0, 0), ('sqrt(x)', 4, 2),
    ('.5x', 2, 1), ('2 x', 3, 6),
])
def test_supported_syntax(text, x, expected):
    parsed = parse_expression(text)
    assert parsed.source == text
    assert parsed.normalized
    assert parsed.f(x) == pytest.approx(expected)


@pytest.mark.parametrize('text,x,value,derivative', [
    ('x^2-4', 3, 6, '2*x'), ('sin(x)', 0, 1, 'cos(x)'),
    ('e^x', 1, math.e, 'exp(x)'), ('1/x', 2, -.25, '-1/x^2'),
])
def test_symbolic_derivative(text, x, value, derivative):
    parsed = parse_expression(text)
    assert parsed.df(x) == pytest.approx(value)
    assert parsed.derivative_text == derivative
    assert not parsed.derivative_is_numerical


def test_abs_numerical_derivative():
    parsed = parse_expression('abs(x)')
    assert parsed.df(2) == pytest.approx(1, abs=1e-6)
    assert parsed.df(-2) == pytest.approx(-1, abs=1e-6)
    assert parsed.derivative_is_numerical
    assert 'sign' in parsed.derivative_text


@pytest.mark.parametrize('text,x', [
    ('ln(x)', -1), ('sqrt(x)', -4), ('1/x', 0),
    ('x^.5', -4), ('exp(x)', 1000), ('1/x - 1/x', 0),
    ('sqrt(x)^2', -4), ('x', float('inf')), ('x', complex(1, 2)),
])
def test_domain_failure(text, x):
    with pytest.raises(DomainFailure):
        parse_expression(text).f(x)


@pytest.mark.parametrize('text', [
    "__import__('os')", 'x.real', 'sin(', '[1]', 'x**1000', 'foo(x)', 'x' * 300,
    '', '  ', 'x**-101', 'x^+101', 'x**(-101)', 'lambda x: x',
    'x;1', '{1}', 'x < 1', 'sin(x, 2)', 'sin', 'x//2', 'x%2',
    'True', '1e999', 'x_1', 'x if x else 1', 'sin(x=1)', 'x+\nimport os',
])
def test_rejected_expressions(text):
    with pytest.raises(ExpressionError) as caught:
        parse_expression(text)
    assert str(caught.value)
    assert 'Traceback' not in str(caught.value)


def test_unknown_names_list_allowed_names():
    with pytest.raises(ExpressionError) as caught:
        parse_expression('foo(x)')
    message = str(caught.value)
    for name in ('x', 'pi', 'e', 'sin', 'log10'):
        assert name in message


def test_ast_node_limit():
    with pytest.raises(ExpressionError, match='200'):
        parse_expression('+'.join(['x'] * 60))


@pytest.mark.parametrize('text,expected', [
    ('1, 0, -4', [1, 0, -4]), ('1 0 -4', [1, 0, -4]), ('2,3', [2, 3]),
    ('1, 0 -4', [1, 0, -4]), ('1e-3, +2', [.001, 2]),
])
def test_coefficient_input(text, expected):
    assert parse_coefficient_text(text) == expected


@pytest.mark.parametrize('text', ['', ' ', '1,,2', ',1', '1,', 'one,2', 'nan', 'inf', '1e999'])
def test_bad_coefficient_input(text):
    with pytest.raises(ExpressionError):
        parse_coefficient_text(text)


@pytest.mark.parametrize('coeffs', [[], [float('nan')], [float('inf')]])
def test_bad_coefficient_list(coeffs):
    with pytest.raises(ExpressionError):
        coefficients_to_expression(coeffs)


@pytest.mark.parametrize('x', [-3, 0, 2.5])
def test_t15_coefficient_equivalence(x):
    coeffs = parse_coefficient_text('1, 0, -4')
    polynomial = parse_expression(coefficients_to_expression(coeffs))
    expression = parse_expression('x^2-4')
    assert polynomial.f(x) == expression.f(x)
    assert polynomial.df(x) == expression.df(x)


def test_coefficient_zero_and_linear():
    assert parse_expression(coefficients_to_expression([0, 0])).f(5) == 0
    assert parse_expression(coefficients_to_expression([2, 3])).f(4) == 11


@pytest.mark.parametrize('x', [-3, 0, 2.5])
def test_t16_exponential_equivalence(x):
    assert parse_expression('e^x-2').f(x) == parse_expression('exp(x)-2').f(x)


def test_derivative_override():
    parsed = parse_expression('x^2', '3x')
    assert parsed.f(2) == 4
    assert parsed.df(2) == 6
    assert parsed.derivative_text == '3*x'
    assert not parsed.derivative_is_numerical
    with pytest.raises(ExpressionError):
        parse_expression('x', "__import__('os')")
    with pytest.raises(DomainFailure):
        parse_expression('x', '1/x').df(0)


def test_evaluate_many():
    xs = np.array([[-1., 0.], [1., 2.]])
    values = evaluate_many(parse_expression('1/x').f, xs)
    np.testing.assert_allclose(values, [[-1, np.nan], [1, .5]], equal_nan=True)
    assert values.shape == xs.shape
    assert evaluate_many(parse_expression('x').f, []).size == 0
