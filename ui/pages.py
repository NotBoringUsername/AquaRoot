"""Home, general root-finding workflow and user instructions."""
import html
import math
from dataclasses import replace
import streamlit as st
from core.expressions import ExpressionError, ParsedFunction, coefficients_to_expression, parse_coefficient_text, parse_expression
from core.formatting import conclusion_for_general, conclusion_for_model, fmt
from core.models import ASSUMPTIONS, ModelInputError, ModelProblem, build_tank, build_river, build_wastewater
from core.solver import CONVERGED_STATUSES, DEFAULT_STOP_RULE, MAX_ITER_CAP, DomainFailure, SolveConfig, SolveResult, solve_newton, validate_config
from ui.charts import PLOT_CONFIG, concentration_figure, convergence_figure, function_figure
from ui.tables import display_dataframe, rows_to_dataframe
from ui.theme import STATUS_LABELS, tile

PRESETS = {'x^2 - 4': '3', 'cos(x) - x': '0.5', 'e^x - 2': '1',
           'x^2 - 1': '0.8', 'x^2 + 1': '1', 'x^3 - 2x + 2': '0'}
DEFAULTS = {'mode': 'Expression', 'expression': 'cos(x) - x', 'coefficients': '1, 0, -4',
            'x0': '0.5', 'tol': '0.0001', 'a': -4.5, 'b': 5.5,
            'stop_rule': DEFAULT_STOP_RULE, 'max_iter': 100, 'derivative': '', 'restrict': False}
RULE_NAMES = {'step': 'Step error', 'residual': 'Residual', 'both': 'Both'}
ERROR_STATUSES = {'invalid_input', 'domain_error'}


def _navigate(page: str) -> None:
    st.session_state['navigation'] = page


def _reset() -> None:
    for key in list(st.session_state):
        if key.startswith('general_'):
            del st.session_state[key]
    for key, value in DEFAULTS.items():
        st.session_state['general_' + key] = value
    st.session_state['general_preset'] = 'cos(x) - x'


def _guess_window() -> None:
    try:
        x0 = float(st.session_state['general_x0'])
        if math.isfinite(x0):
            st.session_state['general_a'], st.session_state['general_b'] = x0 - 5, x0 + 5
    except ValueError:
        pass


def _preset() -> None:
    choice = st.session_state['general_preset']
    if choice in PRESETS:
        st.session_state['general_mode'] = 'Expression'
        st.session_state['general_expression'] = choice
        st.session_state['general_x0'] = PRESETS[choice]
        _guess_window()


def _method() -> None:
    st.latex(r'x_{n+1}=x_n-\frac{f(x_n)}{f\prime(x_n)}')
    st.write('Newton–Raphson follows the tangent at the current point to its crossing of the zero line. '
             'That crossing becomes the next approximation, and the process repeats until the selected stopping rule is met. '
             'A horizontal tangent, a domain boundary or a poor starting value can prevent convergence.')


def home_page() -> None:
    """Introduce the solver and the three water-quality scenarios."""
    st.caption('AquaRoot')
    st.title('Find the crossing. Understand the process.')
    with st.container(border=True, key='home-intro'):
        st.write('Explore Newton–Raphson one tangent at a time. Enter a function or polynomial coefficients, '
                 'choose an initial guess, and see the approximation, errors and complete iteration history. '
                 'AquaRoot connects this method to educational water-quality scenarios.')
        st.button('Open General Solver', type='primary', on_click=_navigate, args=('General Solver',))
    columns = st.columns(3)
    scenarios = [
        ('tank', 'Pollutant Decay', 'How long until a pollutant fades in a tank?'),
        ('wastewater', 'Wastewater', 'When does a two-stage treatment reach its target?'),
        ('river', 'River Pollution', 'How far downstream does concentration reach a target?'),
    ]
    for column, (key, name, description) in zip(columns, scenarios):
        with column, st.container(border=True, key=key + '-card'):
            st.subheader(name)
            st.write(description)
            st.caption('Explore an illustrative concentration model.')
            st.button('View ' + name, on_click=_navigate, args=(name,), key='open_' + key)
    st.caption('Educational models only; not for treatment or regulatory decisions.')
    st.button('How to use AquaRoot', on_click=_navigate, args=('How to use',))


def _number_field(label: str, key: str, errors: list[str], default: str, positive: bool = False,
                  on_change=None, prefix: str = 'general') -> float | None:
    text = st.text_input(label, value=default, key=prefix + '_' + key, on_change=on_change)
    try:
        value = float(text)
        if not math.isfinite(value) or (positive and value <= 0):
            raise ValueError
        return value
    except ValueError:
        message = label + (' must be a finite number greater than zero.' if positive else ' must be a finite real number.')
        st.error(message)
        errors.append(message)
        return None


def _inputs() -> tuple[ParsedFunction | None, SolveConfig | None, list[str], bool]:
    errors = []
    st.subheader('Inputs')
    mode = st.radio('Input mode', ['Expression', 'Coefficients'], horizontal=True, key='general_mode')
    if mode == 'Expression':
        source = st.text_input('f(x)', value=DEFAULTS['expression'], key='general_expression',
                               help='Use x, pi, e and functions such as sin(x), exp(x) or ln(x).')
    else:
        source = ''
        text = st.text_input('Coefficients', value=DEFAULTS['coefficients'], key='general_coefficients',
                            help='Highest power first: 1, 0, -4 means x² − 4.')
        try:
            source = coefficients_to_expression(parse_coefficient_text(text))
        except ExpressionError as error:
            errors.append(str(error))
            st.error(str(error))
    x0 = _number_field('Initial guess', 'x0', errors, DEFAULTS['x0'], on_change=_guess_window)
    tol = _number_field('Tolerance', 'tol', errors, DEFAULTS['tol'], positive=True)
    st.caption('Plot window')
    bounds = st.columns(2)
    a = bounds[0].number_input('From', value=DEFAULTS['a'], key='general_a', format='%g')
    b = bounds[1].number_input('To', value=DEFAULTS['b'], key='general_b', format='%g')
    if a >= b or not (math.isfinite(a) and math.isfinite(b)):
        errors.append('Plot window: From must be finite and smaller than To.')
        st.error(errors[-1])
    rule = st.selectbox('Stopping rule', list(RULE_NAMES), index=list(RULE_NAMES).index(DEFAULT_STOP_RULE),
                        format_func=RULE_NAMES.get, key='general_stop_rule')
    limit = st.number_input('Max iterations', min_value=1, max_value=MAX_ITER_CAP, value=DEFAULTS['max_iter'],
                            step=1, key='general_max_iter')
    with st.expander('Advanced options'):
        derivative = st.text_input('Derivative override (optional)', key='general_derivative')
        restrict = st.checkbox('Restrict root to plot window', key='general_restrict')
    parsed = None
    if source:
        try:
            parsed = parse_expression(source, derivative.strip() or None)
        except ExpressionError as error:
            errors.append(str(error))
            st.error(str(error))
    elif not errors:
        errors.append('Enter a function before solving.')
        st.error(errors[-1])
    clicked = st.button('Solve', type='primary', width='stretch', key='solve')
    st.button('Reset', key='reset', on_click=_reset, width='stretch')
    if parsed:
        st.caption('Interpreted function')
        st.code(parsed.normalized, language=None)
        st.caption('Derivative' + (' · numerical evaluation' if parsed.derivative_is_numerical else ' · symbolic'))
        st.code(parsed.derivative_text, language=None)
    with st.expander('Method and syntax'):
        _method()
        st.caption('Try 2x^2, (x+1)(x-1), e^x, ln(x) or log10(x); log(x) is natural log.')
    config = None
    if not errors:
        config = SolveConfig(x0=x0, tol=tol, stop_rule=rule, max_iter=limit,
                             window=(a, b), restrict_to_window=restrict)
        problem = validate_config(config)
        if problem:
            errors.append(problem)
            st.error(problem)
    return parsed, config, errors, clicked


def _tiles(result: SolveResult | None, stale: bool, unit: str | None = None) -> None:
    converged = result is not None and result.status in CONVERGED_STATUSES
    kind = ('status' if converged else 'error' if result and result.status in ERROR_STATUSES
            else 'warning' if result else 'ready')
    status = STATUS_LABELS[result.status] if result else 'Ready'
    root_label = {'h': 'Root (h)', 'km': 'Root (km)'}.get(unit, 'Root')
    values = [('Status', status, kind), (root_label, fmt(result.root if result else None), 'root' if converged else 'neutral'),
              ('Updates', str(result.updates) if result else '—', 'updates'),
              ('Residual', fmt(result.residual if result else None), 'neutral')]
    wrapper = 'result-tiles stale' if stale else 'result-tiles'
    st.markdown(f'<div class="{wrapper}">' + ''.join(tile(*value) for value in values) + '</div>', unsafe_allow_html=True)


def _stats(result: SolveResult) -> None:
    last = result.rows[-1] if result.rows else None
    rule = RULE_NAMES[result.config.stop_rule] if result.config else '—'
    values = [('Final step', fmt(last.step_error if last else None)),
              ('Relative error %', fmt(last.relative_error_pct if last else None)), ('Stopping rule', rule)]
    markup = '<div class="stats">' + ''.join(
        f'<div class="stat"><div class="stat-label">{html.escape(label)}</div>'
        f'<div class="stat-value">{html.escape(value)}</div></div>' for label, value in values) + '</div>'
    st.markdown(markup, unsafe_allow_html=True)


def _table(result: SolveResult) -> None:
    if result.rows:
        st.dataframe(display_dataframe(result), hide_index=True, width='stretch', height=260)
    else:
        st.caption('No completed updates to display.')


def _iteration_history(result: SolveResult, page: str) -> None:
    with st.container(key='wide-table'):
        with st.container(border=True, key='iterations'):
            st.subheader('Iteration history')
            _table(result)
    if result.rows:
        st.download_button('Download iteration CSV', rows_to_dataframe(result).to_csv(index=False),
                           file_name=f'aquaroot-{page}-iterations.csv', mime='text/csv',
                           on_click='ignore')


def _results(current_parsed: ParsedFunction | None, current_config: SolveConfig | None,
             snapshot: dict) -> None:
    result = st.session_state.get('general_result')
    stale = result is not None and snapshot != st.session_state.get('general_snapshot')
    parsed = st.session_state.get('general_parsed') if result is not None else current_parsed
    if stale:
        st.warning('Inputs changed — press Solve')
    _tiles(result, stale)
    preview = result or SolveResult('not_converged', '', None, None, None, 0, config=current_config)
    with st.container(key='stale-results' if stale else 'current-results'):
        with st.container(border=True, key='graph'):
            title, controls = st.columns([1, 1])
            title.subheader('Function and tangent steps')
            options = ['Function', 'Convergence', 'Table'] if len(preview.rows) >= 2 else ['Function', 'Table']
            if st.session_state.get('general_view') not in options:
                st.session_state['general_view'] = 'Function'
            view = controls.segmented_control('Chart view', options, key='general_view',
                                               label_visibility='collapsed', required=True)
            if view == 'Table':
                _table(preview)
            elif view == 'Convergence':
                st.plotly_chart(convergence_figure(preview), config=PLOT_CONFIG, width='stretch', key='convergence_plot')
                st.caption('Exact zero errors are omitted from the logarithmic axis.')
            elif parsed and preview.config:
                st.plotly_chart(function_figure(parsed.f, preview, preview.config.window),
                                config=PLOT_CONFIG, width='stretch', key='function_plot')
            else:
                st.info('Enter valid inputs to preview the function, then press Solve.')
            _stats(preview)
            if parsed and preview.config:
                st.caption(f'Fig. 1  f(x) = {parsed.source}, x₀ = {fmt(preview.config.x0)}')
        if result is not None:
            _iteration_history(result, 'general')
            with st.container(border=True, key='conclusion'):
                st.subheader('What this means')
                explanation = conclusion_for_general(result, parsed.source if parsed else '')
                if result.status in CONVERGED_STATUSES:
                    st.success('✓ ' + explanation)
                elif result.status in ERROR_STATUSES:
                    st.error('✕ ' + explanation)
                else:
                    st.warning('! ' + explanation)
                st.caption(result.message)


def general_solver_page() -> None:
    """Render inputs, explicit solving, snapshots and the three result views."""
    st.caption('General Solver')
    st.title('Where does f(x) = 0?')
    st.pills('Try an example', list(PRESETS), default=DEFAULTS['expression'], key='general_preset', on_change=_preset,
             label_visibility='collapsed', required=True)
    with st.container(key='workspace'):
        inputs, results = st.columns([.3, .7], gap='medium')
        with inputs, st.container(border=True, key='inputs'):
            parsed, config, errors, clicked = _inputs()
        snapshot = {key: st.session_state.get('general_' + key, default) for key, default in DEFAULTS.items()}
        if clicked:
            result = (SolveResult('invalid_input', 'Correct the marked input fields before solving.', None, None, None, 0)
                      if errors or parsed is None or config is None else solve_newton(parsed.f, parsed.df, config))
            st.session_state['general_result'] = result
            st.session_state['general_snapshot'] = snapshot.copy()
            st.session_state['general_parsed'] = parsed
        with results:
            _results(parsed, config, snapshot)


def how_to_page() -> None:
    """Explain inputs, supported syntax, statuses and model limitations."""
    st.caption('How to use')
    st.title('From a function to an answer')
    with st.container(border=True, key='help'):
        st.subheader('Five steps')
        st.markdown('1. Open General Solver and choose a preset, expression or coefficients.\n'
                    '2. Enter an initial guess, plot window, tolerance, stopping rule and iteration limit.\n'
                    '3. Review the interpreted function and derivative, then press Solve.\n'
                    '4. Read the status, root, graph and iteration table; a failed candidate is never a root.\n'
                    '5. Change an input and press Solve again, or use Reset to start over.')
        st.subheader('Expression syntax')
        st.table({'Type': ['Powers', 'Multiplication', 'Constants', 'Exponential', 'Logarithms', 'Trigonometry', 'Other functions', 'Rational functions', 'Coefficients'],
                  'Examples': ['x^2 or x**2', '2x, (x+1)(x-1), 2sin(x)', 'pi, e', 'e^x, exp(x)',
                               'ln(x) and log(x): natural; log10(x): base 10',
                               'sin, cos, tan, asin, acos, atan', 'sinh, cosh, tanh, sqrt, abs',
                               '(x+1)/(x-1), 1/x', '1, 0, -4 means x^2 - 4']})
        st.caption('Functions need parentheses; expressions allow at most 200 characters and 200 syntax nodes, with numeric exponents from −100 to 100.')
        st.subheader('What the controls mean')
        for label, explanation in [
            ('Initial guess', 'Where the first tangent is drawn; a different guess can reach a different root or fail.'),
            ('Plot window', 'The starting view of the graph, widened to show the result; it restricts acceptance only when the checkbox is enabled.'),
            ('Tolerance', 'A positive error threshold; scientific notation such as 1e-6 is accepted.'),
            ('Stopping rule', 'Step error tests successive iterates, residual tests |f(x)|, and Both requires both to be within tolerance.'),
            ('Max iterations', 'The maximum number of completed updates, from 1 to 1000; rows start at n = 0.'),
            ('Derivative override', 'Optional user-supplied derivative using the same safe syntax; otherwise symbolic differentiation is used, with a flagged numerical fallback.'),
        ]:
            st.write(f'**{label}.** {explanation}')
        st.subheader('Read the status first')
        descriptions = {
            'converged': 'The stopping rule was met or an exact zero was found.',
            'converged_outside_window': 'The root is accepted and the graph widens to show it.',
            'root_outside_window': 'The candidate is outside the restricted window; widen it or remove the restriction.',
            'invalid_input': 'Correct the highlighted field values.',
            'domain_error': 'Choose a starting point where the function and derivative are defined.',
            'zero_derivative': 'The tangent is too nearly horizontal; try another guess.',
            'not_converged': 'The limit was reached; try a different guess or allow more iterations.',
            'diverging': 'The iterates grew too large; start closer to a zero crossing.',
            'invalid_iterate': 'A model attempted a time or distance below its lower bound.',
            'target_unreachable': 'The model cannot reach the requested target under its assumptions.',
        }
        for status, explanation in descriptions.items():
            message = STATUS_LABELS[status] + ' — ' + explanation
            if status in CONVERGED_STATUSES:
                st.success(message)
            elif status in ERROR_STATUSES:
                st.error(message)
            else:
                st.warning(message)
    with st.container(border=True, key='method'):
        st.subheader('The method')
        _method()
    st.info('Educational models are illustrative, not calibrated, and are not for treatment or regulatory decisions.')


def how_to_use_page() -> None:
    """Preserve the scaffold page name."""
    how_to_page()


MODEL_PAGES = {
    'tank': {
        'title': 'Pollutant Decay', 'heading': 'How long until it fades?', 'unit': 'h',
        'builder': build_tank, 'x_max': 25.,
        'params': {'C0': (100., 'Initial concentration C0 (mg/L)'),
                   'k': (.2, 'Decay rate k (h⁻¹)'), 'T': (10., 'Target T (mg/L)')},
    },
    'river': {
        'title': 'River Pollution', 'heading': 'How far downstream?', 'unit': 'km',
        'builder': build_river, 'x_max': 40.,
        'params': {'C0': (100., 'Initial concentration C0 (mg/L)'),
                   'Cb': (5., 'Background concentration Cb (mg/L)'),
                   'k': (.2, 'Decay rate k (h⁻¹)'), 'u': (2., 'Velocity u (km/h)'),
                   'T': (20., 'Target T (mg/L)')},
    },
    'wastewater': {
        'title': 'Wastewater', 'heading': 'When is the water clean enough?', 'unit': 'h',
        'builder': build_wastewater, 'x_max': 30.,
        'params': {'A': (60., 'Stage A concentration (mg/L)'), 'B': (40., 'Stage B concentration (mg/L)'),
                   'k1': (.5, 'Stage A decay rate k1 (h⁻¹)'), 'k2': (.1, 'Stage B decay rate k2 (h⁻¹)'),
                   'T': (10., 'Target T (mg/L)')},
    },
}


def _model_defaults(key: str) -> dict:
    schema = MODEL_PAGES[key]
    return {**{field: value[0] for field, value in schema['params'].items()},
            'x0': '5', 'tol': DEFAULTS['tol'], 'stop_rule': DEFAULT_STOP_RULE, 'max_iter': DEFAULTS['max_iter'],
            'x_max': schema['x_max']}


def _model_reset(key: str, clear_result: bool = True) -> None:
    if clear_result:
        for name in list(st.session_state):
            if name.startswith(key + '_'):
                del st.session_state[name]
    for field, value in _model_defaults(key).items():
        st.session_state[key + '_' + field] = value


def _model_inputs(key: str, defaults: dict) -> tuple[ModelProblem | None, SolveConfig | None, list[str], bool]:
    schema = MODEL_PAGES[key]
    errors = []
    parameters, slots = {}, {}
    st.subheader('Inputs')
    for field, (_, label) in schema['params'].items():
        parameters[field] = st.number_input(label, value=defaults[field], key=key + '_' + field, format='%g')
        slots[field] = st.empty()
    if key == 'wastewater':
        st.caption('A is the fast stage in the default example; either order of positive rates is allowed.')
    problem = None
    try:
        problem = schema['builder'](**parameters)
    except ModelInputError as error:
        for field, message in error.errors.items():
            slots[field].error(f'{field}: {message}')
            errors.append(f'{field}: {message}')
    x0 = _number_field(f'Initial guess ({schema["unit"]})', 'x0', errors, defaults['x0'], prefix=key)
    if x0 is not None and x0 < 0:
        errors.append('Start value must be 0 or more.')
        st.error(errors[-1])
    tol = _number_field('Tolerance', 'tol', errors, defaults['tol'], positive=True, prefix=key)
    rule = st.selectbox('Stopping rule', list(RULE_NAMES), index=list(RULE_NAMES).index(DEFAULT_STOP_RULE),
                        format_func=RULE_NAMES.get, key=key + '_stop_rule')
    limit = st.number_input('Max iterations', min_value=1, max_value=MAX_ITER_CAP, value=defaults['max_iter'],
                            step=1, key=key + '_max_iter')
    x_max = st.number_input(f'Plot up to ({schema["unit"]})', value=defaults['x_max'], key=key + '_x_max', format='%g')
    if not math.isfinite(x_max) or x_max <= 0:
        errors.append('Plot up to must be a finite number greater than zero.')
        st.error(errors[-1])
    if problem:
        st.caption('Model formula and target equation')
        st.code(problem.formula_text, language=None)
        if x0 is not None and x0 >= 0:
            try:
                warning = problem.initial_guess_warning(x0)
            except DomainFailure:
                warning = 'The model exceeds the numerical range at this guess; try a smaller start.'
            if warning:
                st.warning('! ' + warning)
    clicked = st.button('Solve', type='primary', width='stretch', key=key + '_solve')
    st.button('Reset', width='stretch', key=key + '_reset', on_click=_model_reset, args=(key,))
    with st.expander('How this model is solved'):
        _method()
        st.caption('The target is user-defined, not a regulatory standard; physical iterates must be nonnegative.')
    config = None
    if not errors:
        config = SolveConfig(x0=x0, tol=tol, stop_rule=rule, max_iter=limit, lower_bound=0.0)
        validation = validate_config(config)
        if validation:
            errors.append(validation)
            st.error(validation)
    return problem, config, errors, clicked


def _model_results(key: str, current_problem: ModelProblem | None,
                   config: SolveConfig | None, snapshot: dict) -> None:
    result = st.session_state.get(key + '_result')
    stale = result is not None and snapshot != st.session_state.get(key + '_snapshot')
    shown_problem = st.session_state.get(key + '_problem') if result is not None else current_problem
    shown_snapshot = st.session_state.get(key + '_snapshot') if result is not None else snapshot
    if stale:
        st.warning('Inputs changed — press Solve')
    _tiles(result, stale, MODEL_PAGES[key]['unit'])
    preview = result or SolveResult('not_converged', '', None, None, None, 0, config=config)
    with st.container(key='stale-results' if stale else 'current-results'):
        with st.container(border=True, key='graph'):
            title, controls = st.columns([1, 1])
            title.subheader('Concentration over distance' if key == 'river' else 'Concentration over time')
            options = ['Function', 'Convergence', 'Table'] if len(preview.rows) >= 2 else ['Function', 'Table']
            view_key = key + '_view'
            if st.session_state.get(view_key) not in options:
                st.session_state[view_key] = 'Function'
            view = controls.segmented_control('Chart view', options, key=view_key,
                                               label_visibility='collapsed', required=True)
            if view == 'Table':
                _table(preview)
            elif view == 'Convergence':
                st.plotly_chart(convergence_figure(preview), config=PLOT_CONFIG,
                                width='stretch', key=key + '_convergence_plot')
                st.caption('Exact zero errors are omitted from the logarithmic axis.')
            elif shown_problem and preview.config:
                st.plotly_chart(concentration_figure(shown_problem, preview, shown_snapshot['x_max']),
                                config=PLOT_CONFIG, width='stretch', key=key + '_concentration_plot')
            else:
                st.info('Enter valid inputs to preview the concentration, then press Solve.')
            _stats(preview)
            if shown_problem and preview.config:
                st.caption(f'Fig. 1  {shown_problem.formula_text}; x₀ = {fmt(preview.config.x0)} {shown_problem.x_unit}')
        if result is not None:
            _iteration_history(result, key)
            with st.container(border=True, key='conclusion'):
                st.subheader('What this means')
                explanation = (conclusion_for_model(shown_problem, result) if shown_problem
                               else conclusion_for_general(result, ''))
                if result.status in CONVERGED_STATUSES:
                    st.success('✓ ' + explanation)
                elif result.status in ERROR_STATUSES:
                    st.error('✕ ' + explanation)
                else:
                    st.warning('! ' + explanation)
                st.caption(result.message)
                if shown_problem and shown_problem.closed_form_root is not None and result.root is not None:
                    exact = shown_problem.closed_form_root
                    st.caption(f'Verification: closed-form value {fmt(exact)} {shown_problem.x_unit}; '
                               f'absolute difference from Newton–Raphson {fmt(abs(result.root - exact))} {shown_problem.x_unit}.')


def _model_page(key: str) -> None:
    """Share model controls, prechecks, solving, snapshots and result presentation."""
    schema = MODEL_PAGES[key]
    defaults = _model_defaults(key)
    st.caption(schema['title'])
    st.title(schema['heading'])
    st.button('Default example', key=key + '_defaults', on_click=_model_reset, args=(key, False))
    with st.container(key='assumptions'):
        st.write(ASSUMPTIONS)
    with st.container(key='workspace'):
        inputs, results = st.columns([.3, .7], gap='medium')
        with inputs, st.container(border=True, key='inputs'):
            problem, config, errors, clicked = _model_inputs(key, defaults)
        snapshot = {field: st.session_state[key + '_' + field] for field in defaults}
        if clicked:
            if errors or problem is None or config is None:
                result = SolveResult('invalid_input', 'Correct the marked input fields before solving.', None, None, None, 0)
            else:
                precheck = problem.precheck()
                result = (replace(precheck, config=config) if precheck is not None
                          else solve_newton(problem.f, problem.df, config))
            st.session_state[key + '_result'] = result
            st.session_state[key + '_snapshot'] = snapshot.copy()
            st.session_state[key + '_problem'] = problem
        with results:
            _model_results(key, problem, config, snapshot)


def wastewater_page() -> None:
    """Render the two-stage treatment scenario."""
    _model_page('wastewater')


def tank_page() -> None:
    """Render the single-stage tank scenario."""
    _model_page('tank')


def river_page() -> None:
    """Render the river scenario with background concentration."""
    _model_page('river')


def pollutant_decay_page() -> None:
    """Preserve the original navigation entry point."""
    tank_page()


def river_pollution_page() -> None:
    """Preserve the original navigation entry point."""
    river_page()
