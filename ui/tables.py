"""Raw iteration data and a separately formatted presentation table."""
import pandas as pd
from pandas.io.formats.style import Styler
from core.formatting import fmt
from core.solver import CONVERGED_STATUSES, SolveResult

COLUMNS = ['n', 'x_n', 'f(x_n)', "f'(x_n)", 'x_{n+1}',
           '|x_{n+1} - x_n|', 'relative %', '|f(x_{n+1})|']


def rows_to_dataframe(result: SolveResult) -> pd.DataFrame:
    """Keep the specified columns and full-precision numerical values."""
    return pd.DataFrame([
        [r.n, r.x, r.fx, r.dfx, r.x_next, r.step_error, r.relative_error_pct, r.residual_next]
        for r in result.rows
    ], columns=COLUMNS)


def display_dataframe(result: SolveResult) -> Styler:
    """Format a copy for display and highlight the final completed update."""
    frame = rows_to_dataframe(result)
    styled = frame.style.format({name: fmt for name in COLUMNS[1:]}, na_rep='—')
    styled = styled.set_properties(**{
        'text-align': 'right', 'font-family': 'ui-monospace, Consolas, monospace',
        'font-variant-numeric': 'tabular-nums', 'color': '#083D48',
        'background-color': '#FFFFFF', 'border-bottom': '1px solid #DCE6E8',
    }).set_table_styles([{'selector': 'th', 'props': [
        ('color', '#5A6A70'), ('font-size', '12px'), ('text-align', 'right'),
    ]}])
    if not frame.empty:
        last = frame.index[-1]
        styled = styled.set_properties(subset=pd.IndexSlice[[last], :],
                                       **{'background-color': '#E2F5E8'})
        if result.status in CONVERGED_STATUSES:
            styled = styled.set_properties(subset=pd.IndexSlice[[last], ['x_{n+1}']],
                                           **{'font-weight': 'bold'})
    return styled
