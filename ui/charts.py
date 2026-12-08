"""Plotly figures with explicit Newton geometry and discontinuity gaps."""
import math
from typing import Callable
import numpy as np
import plotly.graph_objects as go
from core.expressions import evaluate_many
from core.formatting import fmt
from core.models import ModelProblem
from core.solver import CONVERGED_STATUSES, SolveResult

INK, MUTED, TEAL = '#083D48', '#5A6A70', '#087E8B'
AQUA, HAIRLINE, DROP = '#48B9CC', '#DCE6E8', '#9FB3B8'
LIME, WHITE = '#D6F25B', '#FFFFFF'
PLOT_CONFIG = {'displayModeBar': False, 'responsive': True, 'scrollZoom': False}


def _style(figure: go.Figure) -> None:
    figure.update_layout(
        template='none', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        font=dict(family='Inter, Segoe UI, system-ui, sans-serif', size=12, color=MUTED),
        margin=dict(l=12, r=16, t=36, b=32), height=350,
        hoverlabel=dict(font=dict(family='ui-monospace, Consolas, monospace', size=12)),
        legend=dict(orientation='h', y=1.14, x=0),
        xaxis=dict(showgrid=False, zeroline=False, showline=False, title='x'),
        yaxis=dict(showgrid=True, gridcolor=HAIRLINE, gridwidth=1, zeroline=False, showline=False),
    )


def _plot_window(result: SolveResult, window: tuple[float, float]) -> tuple[float, float]:
    points = list(window)
    if result.config is not None:
        points.append(result.config.x0)
    points.extend(value for value in (result.root, result.last_x)
                  if value is not None and math.isfinite(value))
    left, right = min(points), max(points)
    span = right - left
    margin = .05 * span if math.isfinite(span) else .05 * max(abs(left), abs(right))
    return left - margin, right + margin


def _samples(f: Callable[[float], float], xs: np.ndarray) -> np.ndarray:
    ys = evaluate_many(f, xs)
    # A pole can fall between samples; test sign-crossing midpoints before joining them.
    crossing = np.flatnonzero(np.isfinite(ys[:-1]) & np.isfinite(ys[1:])
                              & (np.signbit(ys[:-1]) != np.signbit(ys[1:])))
    for index in crossing:
        midpoint = evaluate_many(f, np.array([(xs[index] + xs[index + 1]) / 2]))[0]
        if not math.isfinite(midpoint) or not min(ys[index:index + 2]) <= midpoint <= max(ys[index:index + 2]):
            ys[index + 1] = np.nan
    return ys


def function_figure(f: Callable[[float], float], result: SolveResult,
                    window: tuple[float, float], title: str = 'f(x)') -> go.Figure:
    """Show the function, one tangent per update, and an honest final marker."""
    left, right = _plot_window(result, window)
    xs = np.linspace(left, right, 1000)
    ys = _samples(f, xs)
    finite = ys[np.isfinite(ys)]
    low, high = np.percentile(finite, [2, 98]) if finite.size else (-1., 1.)
    low, high = min(float(low), 0.), max(float(high), 0.)
    padding = .1 * (high - low) if high > low else 1.
    low, high = low - padding, high + padding
    figure = go.Figure(go.Scatter(x=xs, y=ys, mode='lines', name=title,
        connectgaps=False, line=dict(color=INK, width=2.5, shape='linear'),
        hovertemplate='x = %{x:.6g}<br>f(x) = %{y:.6g}<extra></extra>', showlegend=False))
    figure.add_hline(y=0, line=dict(color=MUTED, width=1, dash='dash'))
    for row in result.rows:
        figure.add_trace(go.Scatter(x=[row.x, row.x_next], y=[row.fx, 0], mode='lines',
            name=f'Tangent {row.n}', line=dict(color=AQUA, width=1.5, shape='linear'),
            showlegend=False, hovertemplate=f'Tangent {row.n}<extra></extra>'))
        next_value = evaluate_many(f, np.array([row.x_next]))[0]
        figure.add_trace(go.Scatter(x=[row.x_next, row.x_next], y=[0, next_value], mode='lines',
            name=f'Drop {row.n}', line=dict(color=DROP, width=1, dash='dot', shape='linear'),
            showlegend=False, hoverinfo='skip'))
    if result.rows:
        figure.add_trace(go.Scatter(x=[r.x for r in result.rows], y=[r.fx for r in result.rows],
            mode='markers+text', text=[str(r.n) for r in result.rows], textposition='top center',
            textfont=dict(color=TEAL, size=11), name='Iterates',
            marker=dict(symbol='circle-open', color=TEAL, size=8, line=dict(width=1.5)),
            showlegend=False, hovertemplate='Iterate %{text}<br>x = %{x:.6g}<extra></extra>'))
    if result.status in CONVERGED_STATUSES and result.root is not None:
        root = result.root
        figure.add_shape(type='line', x0=root, x1=root, y0=low, y1=0,
                         line=dict(color=LIME, width=8), layer='below')
        figure.add_trace(go.Scatter(x=[root], y=[0], mode='markers', name='Root',
            marker=dict(symbol='circle', color=WHITE, size=12, line=dict(color=INK, width=2)),
            showlegend=False, hovertemplate='Root = %{x:.6g}<extra></extra>'))
        figure.add_annotation(x=root, y=0, text=f'x = {fmt(root)}', showarrow=False,
            yshift=48, bgcolor=INK, bordercolor=INK, borderpad=8, font=dict(color=WHITE, size=12))
    elif result.last_x is not None and math.isfinite(result.last_x):
        candidate_y = evaluate_many(f, np.array([result.last_x]))[0]
        if not math.isfinite(candidate_y):
            candidate_y = 0.
        figure.add_trace(go.Scatter(x=[result.last_x], y=[candidate_y], mode='markers+text',
            name='Last approximation', text=['last approximation'], textposition='top center',
            textfont=dict(color=MUTED), marker=dict(symbol='diamond-open', color=INK, size=11),
            showlegend=False, hovertemplate='Candidate = %{x:.6g}<extra></extra>'))
    _style(figure)
    figure.update_xaxes(range=[left, right])
    figure.update_yaxes(range=[low, high], title='f(x)')
    return figure


def convergence_figure(result: SolveResult) -> go.Figure:
    """Plot nonzero step errors and residuals without replacing exact zeros."""
    figure = go.Figure()
    for field, label, color in [('step_error', 'Step error', INK), ('residual_next', 'Residual', TEAL)]:
        values = [getattr(row, field) if getattr(row, field) > 0 else None for row in result.rows]
        figure.add_trace(go.Scatter(x=[row.n for row in result.rows], y=values,
            mode='lines+markers', name=label, line=dict(color=color, width=1.5, shape='linear'),
            connectgaps=False))
    _style(figure)
    figure.update_xaxes(title='Update n', dtick=1)
    figure.update_yaxes(type='log', title='Error (log scale)')
    return figure


def concentration_figure(problem: ModelProblem, result: SolveResult, x_max: float) -> go.Figure:
    """Plot concentration and the target over a nonnegative physical domain."""
    endpoints = [x_max]
    endpoints.extend(value for value in (result.root, result.last_x)
                     if value is not None and math.isfinite(value) and value >= 0)
    if result.config:
        endpoints.append(result.config.x0)
    right = max(endpoints)
    if right > x_max:
        right *= 1.05
    xs = np.linspace(0, right, 1000)
    ys = evaluate_many(problem.concentration, xs)
    figure = go.Figure(go.Scatter(
        x=xs, y=ys, mode='lines', name='Concentration', connectgaps=False,
        line=dict(color=INK, width=2.5, shape='linear'), fill='tozeroy',
        fillcolor='rgba(72,185,204,.12)', showlegend=False,
        hovertemplate=f'x = %{{x:.6g}} {problem.x_unit}<br>C = %{{y:.6g}} mg/L<extra></extra>'))
    figure.add_hline(y=problem.target, line=dict(color=TEAL, width=1, dash='dash'),
                     annotation_text=f'Target {problem.target:g} mg/L',
                     annotation_position='top left', annotation_font_color=TEAL)
    if result.rows:
        figure.add_trace(go.Scatter(
            x=[row.x for row in result.rows],
            y=[problem.concentration(row.x) for row in result.rows], mode='markers+text',
            name='Iterates', text=[str(row.n) for row in result.rows], textposition='top center',
            textfont=dict(color=TEAL, size=11), showlegend=False,
            marker=dict(symbol='circle-open', color=TEAL, size=8, line=dict(width=1.5))))
    if result.root is not None and result.status in CONVERGED_STATUSES:
        figure.add_shape(type='line', x0=result.root, x1=result.root, y0=0, y1=problem.target,
                         line=dict(color=LIME, width=8), layer='below')
        figure.add_trace(go.Scatter(x=[result.root], y=[problem.target], mode='markers', name='Root',
            marker=dict(symbol='circle', color=WHITE, size=12, line=dict(color=INK, width=2)),
            showlegend=False, hovertemplate=f'Root = %{{x:.6g}} {problem.x_unit}<extra></extra>'))
        figure.add_annotation(x=result.root, y=problem.target, text=f'x = {fmt(result.root)}',
            yshift=48, showarrow=False, bgcolor=INK, bordercolor=INK, borderpad=8,
            font=dict(color=WHITE, size=12))
    elif result.last_x is not None:
        candidate = result.last_x
        label = 'last approximation'
        if candidate < 0:
            # A rejected negative time/distance is not part of the physical curve.
            candidate = result.rows[-1].x_next if result.rows else (result.config.x0 if result.config else 0)
            label = 'last valid approximation'
        values = evaluate_many(problem.concentration, np.array([candidate]))
        if math.isfinite(candidate) and math.isfinite(values[0]):
            figure.add_trace(go.Scatter(x=[candidate], y=values, mode='markers+text',
                name='Last approximation', text=[label], textposition='top center',
                marker=dict(symbol='diamond-open', color=INK, size=11), showlegend=False))
    _style(figure)
    figure.update_xaxes(range=[0, right], title=problem.x_label)
    top = max(problem.start_concentration, problem.target)
    figure.update_yaxes(range=[0, top * 1.12], title='Concentration (mg/L)')
    return figure
