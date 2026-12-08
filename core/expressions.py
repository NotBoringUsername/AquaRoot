"""Restricted mathematical expressions and real-valued evaluation."""

import ast
from dataclasses import dataclass
import math
import operator
import re
from typing import Callable

import numpy as np
import sympy as sp

from core.solver import DomainFailure


class ExpressionError(ValueError):
    """A friendly explanation of invalid mathematical input."""


@dataclass(frozen=True)
class ParsedFunction:
    source: str
    normalized: str
    derivative_text: str
    derivative_is_numerical: bool
    f: Callable[[float], float]
    df: Callable[[float], float]


_X = sp.Symbol('x', real=True)
_CONSTANTS = {'x': _X, 'pi': sp.pi, 'e': sp.E}
_FUNCTIONS = {
    name: (getattr(sp, name), getattr(math, name))
    for name in ('sin', 'cos', 'tan', 'asin', 'acos', 'atan',
                 'sinh', 'cosh', 'tanh', 'exp', 'sqrt')
}
_FUNCTIONS.update({'abs': (sp.Abs, abs), 'ln': (sp.log, math.log),
                   'log': (sp.log, math.log),
                   'log10': (lambda x: sp.log(x, 10, evaluate=False), math.log10)})
_ALLOWED = 'Allowed names: x, pi, e. Functions: ' + ', '.join(_FUNCTIONS) + '.'
_NUMBER = r'(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
_TOKEN = rf'{_NUMBER}|[A-Za-z][A-Za-z0-9]*|\*\*|[+*/^()\-]'
_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name,
          ast.Constant, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div,
          ast.Pow, ast.UAdd, ast.USub)
_OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub,
              ast.Mult: operator.mul, ast.Div: operator.truediv,
              ast.Pow: operator.pow}


def _normalize(text: str) -> str:
    """Tokenize before inserting multiplication at token boundaries."""
    if not isinstance(text, str) or not text.strip():
        raise ExpressionError('Enter a mathematical expression. ' + _ALLOWED)
    if len(text) > 200:
        raise ExpressionError('Use at most 200 characters.')
    tokens = []
    position = 0
    while position < len(text):
        if text[position].isspace():
            position += 1
            continue
        match = re.match(_TOKEN, text[position:])
        if match is None:
            raise ExpressionError('Use numbers, arithmetic operators and parentheses. ' + _ALLOWED)
        token = match.group()
        if token[0].isalpha() and token not in _CONSTANTS and token not in _FUNCTIONS:
            raise ExpressionError(f'Unknown name "{token}". ' + _ALLOWED)
        tokens.append('**' if token == '^' else token)
        position += len(token)
    output = []
    for token in tokens:
        if output:
            previous = output[-1]
            left = previous in _CONSTANTS or previous == ')' or re.fullmatch(_NUMBER, previous)
            right = token in _CONSTANTS or token in _FUNCTIONS or token == '(' or re.fullmatch(_NUMBER, token)
            if left and right:
                output.append('*')
        output.append(token)
    return ''.join(output)


def _literal(node: ast.AST) -> float | int | None:
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp):
        value = _literal(node.operand)
        if value is not None:
            return -value if isinstance(node.op, ast.USub) else value
    return None


def _validated_tree(text: str) -> ast.Expression:
    normalized = _normalize(text)
    try:
        tree = ast.parse(normalized, mode='eval')
    except (SyntaxError, ValueError, RecursionError):
        raise ExpressionError('Check the operators and matching parentheses. ' + _ALLOWED) from None
    nodes = list(ast.walk(tree))
    if len(nodes) > 200:
        raise ExpressionError('Use a simpler expression: at most 200 syntax nodes.')
    for node in nodes:
        if not isinstance(node, _NODES):
            raise ExpressionError('Only arithmetic and single-argument functions are allowed.')
        if isinstance(node, ast.Constant):
            if type(node.value) not in (int, float) or not math.isfinite(node.value):
                raise ExpressionError('Use finite real numeric literals.')
        if isinstance(node, ast.Name) and node.id not in _CONSTANTS and node.id not in _FUNCTIONS:
            raise ExpressionError('Unknown name. ' + _ALLOWED)
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _FUNCTIONS:
                raise ExpressionError('Choose an allowed function. ' + _ALLOWED)
            if len(node.args) != 1 or node.keywords:
                raise ExpressionError('Functions take exactly one argument in parentheses.')
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            exponent = _literal(node.right)
            if exponent is not None and abs(exponent) > 100:
                raise ExpressionError('Numeric exponents must be between -100 and 100.')
    return tree


def _build(node: ast.AST) -> tuple[sp.Expr, Callable[[float], float]]:
    """Build symbolic objects and a domain-preserving math evaluator."""
    if isinstance(node, ast.Constant):
        value = node.value
        symbolic = sp.Integer(value) if isinstance(value, int) else sp.Float(value)
        return symbolic, lambda x: value
    if isinstance(node, ast.Name):
        if node.id not in _CONSTANTS:
            raise ExpressionError('Functions need parentheses and an argument. ' + _ALLOWED)
        if node.id == 'x':
            return _X, lambda x: x
        value = math.pi if node.id == 'pi' else math.e
        return _CONSTANTS[node.id], lambda x: value
    if isinstance(node, ast.UnaryOp):
        symbolic, fn = _build(node.operand)
        if isinstance(node.op, ast.USub):
            return sp.Mul(-1, symbolic, evaluate=False), lambda x: -fn(x)
        return symbolic, fn
    if isinstance(node, ast.Call):
        symbolic, fn = _build(node.args[0])
        symbolic_fn, math_fn = _FUNCTIONS[node.func.id]
        if node.func.id == 'log10':
            result = symbolic_fn(symbolic)
        else:
            result = symbolic_fn(symbolic, evaluate=False)
        return result, lambda x: _real(math_fn(fn(x)))
    left, left_fn = _build(node.left)
    right, right_fn = _build(node.right)
    operation = _OPERATORS[type(node.op)]
    if isinstance(node.op, ast.Add):
        symbolic = sp.Add(left, right, evaluate=False)
    elif isinstance(node.op, ast.Sub):
        symbolic = sp.Add(left, sp.Mul(-1, right, evaluate=False), evaluate=False)
    elif isinstance(node.op, ast.Mult):
        symbolic = sp.Mul(left, right, evaluate=False)
    elif isinstance(node.op, ast.Div):
        symbolic = sp.Mul(left, sp.Pow(right, -1, evaluate=False), evaluate=False)
    else:
        symbolic = sp.exp(right, evaluate=False) if left == sp.E else sp.Pow(left, right, evaluate=False)
    return symbolic, lambda x: _real(operation(left_fn(x), right_fn(x)))


def _real(value: float) -> float:
    if isinstance(value, (complex, np.complexfloating)):
        raise ValueError('The value is not real.')
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('The value is not finite.')
    return result


def _checked(fn: Callable[[float], float]) -> Callable[[float], float]:
    def checked(x: float) -> float:
        try:
            return _real(fn(_real(x)))
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            raise DomainFailure(f'The function is undefined or not finite and real at x={x}.') from None
    return checked


def _function(text: str) -> tuple[sp.Expr, Callable[[float], float]]:
    expression, original = _build(_validated_tree(text).body)
    numerical = sp.lambdify(_X, expression, modules='math')

    def guarded(x: float) -> float:
        # Symbolic printing can cancel factors or powers; retain original domain checks.
        _real(original(x))
        return numerical(x)

    return expression, _checked(guarded)


def parse_expression(text: str, derivative_text: str | None = None) -> ParsedFunction:
    """Parse whitelisted mathematics and provide its real-valued derivative."""
    expression, f = _function(text)
    numerical = False
    if derivative_text is not None:
        derivative, df = _function(derivative_text)
    else:
        derivative = sp.diff(expression, _X)
        unsupported = derivative.has(sp.sign, sp.Heaviside, sp.Derivative, sp.DiracDelta)
        try:
            if unsupported:
                raise NotImplementedError
            df = _checked(sp.lambdify(_X, derivative, modules='math'))
        except (NotImplementedError, ValueError, TypeError):
            numerical = True

            def difference(x: float) -> float:
                h = 1e-6 * max(1, abs(x))
                return (f(x + h) - f(x - h)) / (2 * h)

            df = _checked(difference)
    return ParsedFunction(text, str(expression), str(derivative).replace('**', '^'),
                          numerical, f, df)


def parse_coefficient_text(text: str) -> list[float]:
    """Read finite coefficients separated by commas and/or whitespace."""
    if not isinstance(text, str) or not text.strip():
        raise ExpressionError('Enter coefficients from highest power to constant, such as 1, 0, -4.')
    groups = text.split(',')
    if any(not group.strip() for group in groups):
        raise ExpressionError('Supply a number between commas; empty coefficients are not allowed.')
    tokens = [token for group in groups for token in group.split()]
    if any(re.fullmatch(rf'[+-]?{_NUMBER}', token) is None for token in tokens):
        raise ExpressionError('Each coefficient must be a finite real number.')
    try:
        return [_real(float(token)) for token in tokens]
    except (ValueError, OverflowError):
        raise ExpressionError('Each coefficient must be a finite real number.') from None


def coefficients_to_expression(coeffs: list[float]) -> str:
    """Convert descending coefficients to explicit polynomial arithmetic."""
    if not coeffs:
        raise ExpressionError('Enter at least one coefficient.')
    try:
        values = [_real(value) for value in coeffs]
    except (ValueError, TypeError, OverflowError):
        raise ExpressionError('Each coefficient must be a finite real number.') from None
    terms = []
    for index, value in enumerate(values):
        if value == 0:
            continue
        power = len(values) - index - 1
        coefficient = str(int(value)) if value.is_integer() else repr(value)
        term = f'({coefficient})'
        if power:
            term += '*x' if power == 1 else f'*x**{power}'
        terms.append(term)
    return '+'.join(terms) or '0'


def evaluate_many(fn: Callable[[float], float], xs: np.ndarray) -> np.ndarray:
    """Evaluate samples with their original shape, leaving domain gaps as NaN."""
    samples = np.asarray(xs, dtype=float)
    values = np.full(samples.shape, np.nan, dtype=float)
    for index in np.ndindex(samples.shape):
        try:
            values[index] = fn(float(samples[index]))
        except DomainFailure:
            pass
    return values
