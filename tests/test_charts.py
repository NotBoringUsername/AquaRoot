import numpy as np
import plotly.graph_objects as go

from core.expressions import parse_expression
from core.solver import SolveConfig, solve_newton
from ui.charts import function_figure


def figure_for(text, x0, window):
    parsed = parse_expression(text)
    result = solve_newton(parsed.f, parsed.df, SolveConfig(x0=x0, window=window))
    return function_figure(parsed.f, result, window), result


def test_function_geometry_and_style():
    figure, result = figure_for('x^2-4', 3, (-4, 4))
    assert isinstance(figure, go.Figure)
    curve = figure.data[0]
    assert len(curve.x) == 1000
    assert curve.connectgaps is False
    tangents = [trace for trace in figure.data if trace.name.startswith('Tangent ')]
    assert len(tangents) == len(result.rows)
    for trace, row in zip(tangents, result.rows, strict=True):
        assert list(trace.x) == [row.x, row.x_next]
        assert list(trace.y) == [row.fx, 0]
    assert all(trace.line.shape != 'spline' for trace in figure.data)
    assert any(shape.line.color == '#D6F25B' and shape.line.width == 8
               for shape in figure.layout.shapes)
    assert any('x = 2.000000' in note.text for note in figure.layout.annotations)


def test_undefined_samples_are_nan_gaps():
    figure, _ = figure_for('ln(x)', 2, (-3, 3))
    curve = figure.data[0]
    assert np.isnan(np.asarray(curve.y)[np.asarray(curve.x) < 0]).all()
    assert curve.connectgaps is False


def test_t8_window_widens_for_root():
    figure, result = figure_for('x-5', 0, (-1, 1))
    assert result.root == 5
    assert figure.layout.xaxis.range[0] < -1
    assert figure.layout.xaxis.range[1] > 5


def test_failed_candidate_has_no_root_decoration():
    figure, result = figure_for('x^2+1', 1, (-4, 4))
    assert result.status == 'zero_derivative'
    assert any(trace.marker.symbol == 'diamond-open' for trace in figure.data)
    assert not any(shape.line.color == '#D6F25B' for shape in figure.layout.shapes)
    assert not any(trace.name == 'Root' for trace in figure.data)


def test_rational_discontinuity_is_not_connected():
    figure, _ = figure_for('1/x', 1, (-2, 2))
    assert np.isnan(np.asarray(figure.data[0].y)).any()


def test_concentration_style_and_root():
    from core.models import build_tank
    from ui.charts import concentration_figure
    problem = build_tank(100, .2, 10)
    result = solve_newton(problem.f, problem.df, SolveConfig(x0=5, lower_bound=0.0))
    figure = concentration_figure(problem, result, 25)
    assert isinstance(figure, go.Figure)
    assert len(figure.data[0].x) == 1000
    assert figure.data[0].fill == 'tozeroy'
    assert figure.data[0].fillcolor == 'rgba(72,185,204,.12)'
    assert figure.data[0].line.shape == 'linear'
    assert any(shape.line.color == '#087E8B' and shape.line.dash == 'dash' and shape.y0 == 10
               for shape in figure.layout.shapes)
    assert any(shape.line.color == '#D6F25B' and shape.x0 == result.root
               for shape in figure.layout.shapes)
    root = next(trace for trace in figure.data if trace.name == 'Root')
    assert list(root.y) == [10]
    assert figure.layout.xaxis.title.text == 'Time (h)'


def test_unreachable_concentration_has_no_root():
    from core.models import build_river
    from ui.charts import concentration_figure
    problem = build_river(100, 5, .2, 2, 5)
    figure = concentration_figure(problem, problem.precheck(), 40)
    assert not any(trace.name == 'Root' for trace in figure.data)
    assert not any(shape.line.color == '#D6F25B' for shape in figure.layout.shapes)
