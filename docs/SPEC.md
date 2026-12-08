# AquaRoot — Implementation SPEC (v2.0)

Authoritative for interfaces, behaviour and test values. Method: Newton-Raphson for root-finding only.

## 0. Pending decisions (change only the constants, never the structure)
Defined once in `core/solver.py`:
```python
DEFAULT_STOP_RULE = "step"     # "step" | "residual" | "both"; to be confirmed against the class Excel
ITERATION_INDEX_START = 0      # table rows start at n = 0
DEFAULT_TOL = 1e-4
DEFAULT_MAX_ITER = 100
MAX_ITER_CAP = 1000
DERIV_THRESHOLD = 1e-12
DIVERGENCE_GUARD = 1e10
```
Tolerance comparison is `<=` (step <= tol).

## 1. Public interfaces (do not rename)

### core/solver.py
```python
from dataclasses import dataclass, field
from typing import Callable, Literal

StopRule = Literal["step", "residual", "both"]
Status = Literal[
    "converged", "converged_outside_window", "root_outside_window",
    "invalid_input", "domain_error", "zero_derivative", "not_converged",
    "diverging", "invalid_iterate", "target_unreachable",
]
CONVERGED_STATUSES = ("converged", "converged_outside_window")

class DomainFailure(Exception):
    """Raised by f or df when the function is undefined or non-real at x."""

@dataclass(frozen=True)
class IterationRow:
    n: int
    x: float                       # x_n
    fx: float                      # f(x_n)
    dfx: float                     # f'(x_n)
    x_next: float                  # x_{n+1}
    step_error: float              # |x_{n+1} - x_n|
    relative_error_pct: float | None   # step/|x_{n+1}|*100, None if x_{n+1} == 0
    residual_next: float           # |f(x_{n+1})|

@dataclass(frozen=True)
class SolveConfig:
    x0: float
    tol: float = DEFAULT_TOL
    stop_rule: StopRule = DEFAULT_STOP_RULE
    max_iter: int = DEFAULT_MAX_ITER
    window: tuple[float, float] | None = None
    restrict_to_window: bool = False
    lower_bound: float | None = None       # models use 0.0; iterates below it are invalid
    deriv_threshold: float = DERIV_THRESHOLD
    divergence_guard: float = DIVERGENCE_GUARD

@dataclass(frozen=True)
class SolveResult:
    status: Status
    message: str                   # plain language, never a traceback
    root: float | None             # set ONLY for converged statuses
    last_x: float | None           # last iterate / candidate, whatever the status
    residual: float | None         # |f(last_x)| when known
    updates: int                   # number of rows == number of completed updates
    rows: list[IterationRow] = field(default_factory=list)
    config: SolveConfig | None = None

def solve_newton(f: Callable[[float], float], df: Callable[[float], float],
                 config: SolveConfig) -> SolveResult: ...
def validate_config(config: SolveConfig) -> str | None: ...   # message or None
```
`solve_newton` never raises for user-caused problems. It returns a `SolveResult`.

### core/expressions.py
```python
class ExpressionError(ValueError):
    """Message is user-friendly and lists allowed tokens where relevant."""

@dataclass(frozen=True)
class ParsedFunction:
    source: str                    # what the user typed
    normalized: str                # e.g. "2*x**2 - 8"
    derivative_text: str           # human-readable f'(x)
    derivative_is_numerical: bool
    f: Callable[[float], float]    # raises DomainFailure
    df: Callable[[float], float]   # raises DomainFailure

def parse_expression(text: str, derivative_text: str | None = None) -> ParsedFunction: ...
def coefficients_to_expression(coeffs: list[float]) -> str: ...   # descending powers
def parse_coefficient_text(text: str) -> list[float]: ...         # "1, 0, -4" -> [1, 0, -4]
def evaluate_many(fn: Callable[[float], float], xs) -> "np.ndarray": ...  # NaN where undefined
```

### core/models.py
```python
class ModelInputError(ValueError):
    errors: dict[str, str]         # field name -> message

@dataclass(frozen=True)
class ModelProblem:
    key: str                       # "tank" | "river" | "wastewater"
    title: str
    x_label: str                   # "Time (h)" or "Distance (km)"
    x_unit: str                    # "h" or "km"
    target: float
    start_concentration: float     # C(0)
    floor: float
    f: Callable[[float], float]    # C(x) - T, raises DomainFailure never (smooth)
    df: Callable[[float], float]
    concentration: Callable[[float], float]
    formula_text: str
    closed_form_root: float | None # tank and river only, else None
    assumptions: str
    def precheck(self) -> "SolveResult | None": ...   # unreachable / trivial cases
    def initial_guess_warning(self, x0: float) -> str | None: ...

def build_tank(C0: float, k: float, T: float) -> ModelProblem: ...
def build_river(C0: float, Cb: float, k: float, u: float, T: float) -> ModelProblem: ...
def build_wastewater(A: float, B: float, k1: float, k2: float, T: float) -> ModelProblem: ...
```

### core/formatting.py
```python
def fmt(x: float | None, places: int = 6) -> str       # 6 decimals; scientific if 0 < |x| < 1e-6
def hours_to_hm(h: float) -> str                        # 13.920051 -> "13 h 55 min"
def conclusion_for_general(result: "SolveResult", source: str) -> str
def conclusion_for_model(problem: "ModelProblem", result: "SolveResult") -> str
```

### ui/charts.py, ui/tables.py
```python
def function_figure(f, result, window, title="f(x)") -> "plotly.graph_objects.Figure"
def concentration_figure(problem, result, x_max: float) -> "plotly.graph_objects.Figure"
def rows_to_dataframe(result) -> "pandas.DataFrame"   # columns in section 5.3 order
```

## 2. Engine behaviour (order of operations is binding)
1. `validate_config` -> `invalid_input` with a field-specific message if: x0 not finite; tol not finite
   or <= 0; max_iter < 1 or > MAX_ITER_CAP; window given with a >= b or non-finite; lower_bound given
   and x0 < lower_bound.
2. Evaluate f(x0). `DomainFailure`, non-finite or complex -> `domain_error`, updates 0.
3. If f(x0) == 0 exactly -> `converged`, root = x0, updates 0.
4. Loop up to max_iter times with current x:
   a. fx = f(x), d = df(x). Any failure -> `domain_error`.
   b. If abs(d) < deriv_threshold -> `zero_derivative`; last_x = x; residual = abs(fx); root None.
   c. x_next = x - fx/d. If not finite -> `diverging`.
   d. If lower_bound is set and x_next < lower_bound -> `invalid_iterate`; the row is NOT recorded;
      the message states the attempted value.
   e. fnext = f(x_next). Failure -> `domain_error`; the row is NOT recorded.
   f. Record `IterationRow` (n counts from 0).
   g. Converged if fnext == 0 exactly, or the stop rule holds:
      step: step_error <= tol; residual: abs(fnext) <= tol; both: both.
      On convergence apply the window rule below and stop. updates = len(rows).
   h. If abs(x_next) > divergence_guard -> `diverging`.
   i. x = x_next.
5. Loop exhausted -> `not_converged`; root None; last_x is the last iterate; message says "last
   approximation, not a root".

Window rule: window None -> `converged`. Root inside [a, b] -> `converged`. Outside and
restrict_to_window False -> `converged_outside_window` (root set). Outside and restrict True ->
`root_outside_window` (root None, last_x = candidate).

## 3. Expression parsing
Pipeline: length check -> tokenize -> normalise -> `ast.parse(mode="eval")` -> validate nodes ->
build SymPy expression from validated nodes by hand -> `sympy.diff` -> evaluate with `math`
(via `lambdify(modules="math")`) -> map `ValueError`, `ZeroDivisionError`, `OverflowError` and complex
results to `DomainFailure`.

- Max 200 characters. Max 200 AST nodes.
- Allowed names: `x`, `pi`, `e`. Allowed functions: `sin cos tan asin acos atan sinh cosh tanh exp
  sqrt abs ln log log10`. `log` and `ln` are both natural log; `log10` is base 10.
- Allowed operators: `+ - * / ** ^` (and unary minus/plus), parentheses, numeric literals incl. `1e-3`.
- `^` becomes `**`. Implicit multiplication: insert `*` between (number | `x` | `pi` | `e` | `)`) and
  (number | `x` | `pi` | `e` | function name | `(`). Never between a function name and its `(`.
  Examples: `2x^2` -> `2*x**2`, `(x+1)(x-1)` -> `(x+1)*(x-1)`, `2sin(x)` -> `2*sin(x)`, `e^x` -> exp(x).
- A numeric exponent literal with magnitude above 100 is rejected.
- Reject anything else with `ExpressionError`: unknown names or functions, `_`, `.` attribute access,
  `[ ]`, `{ }`, quotes, `;`, `lambda`, comparison operators, empty input.
- Derivative: `sympy.diff`. If the result cannot be evaluated with `math` (for example contains
  `sign`, `Heaviside`, `Derivative`), fall back to a central difference
  `(f(x+h)-f(x-h))/(2h)`, `h = 1e-6*max(1, abs(x))`, and set `derivative_is_numerical=True`.
- `derivative_text` for display is `str()` of the SymPy derivative with `**` shown as `^`.
- Optional user derivative goes through the same parser.
- `coefficients_to_expression([1, 0, -4])` -> an expression equivalent to `x^2 - 4`.
  `parse_coefficient_text` accepts commas and/or whitespace; rejects empty or non-numeric items.

## 4. Water-quality models
Units: concentration mg/L, time h, distance km. The target T is user-defined, not a standard.

| Key | Function f(x) = C(x) − T | C(0) | Floor |
|---|---|---|---|
| tank | C0·exp(−k·t) − T | C0 | 0 |
| river | Cb + (C0−Cb)·exp(−k·d/u) − T | C0 | Cb |
| wastewater | A·exp(−k1·t) + B·exp(−k2·t) − T | A+B | 0 |

Derivatives: tank `−k·C0·exp(−k·t)`; river `−(k/u)(C0−Cb)·exp(−k·d/u)`; wastewater
`−A·k1·exp(−k1·t) − B·k2·exp(−k2·t)`.

Input validation (raise `ModelInputError` with per-field messages): tank C0>0, k>0, T>0.
River C0>0, 0 <= Cb < C0, k>0, u>0, T>0. Wastewater A>0, B>0, k1>0, k2>0, T>0 (any order of k1, k2).
All values must be finite.

`precheck()`, with S = C(0) and F = floor:
- T == S -> `SolveResult(status="converged", root=0.0, updates=0, ...)`
- T > S -> `target_unreachable`, message "Concentration is already below the target at the start."
- T <= F -> `target_unreachable`, message "The target is at or below the long-term floor, so it is never reached."
- otherwise `None`.

`closed_form_root` (only when precheck is None): tank `ln(C0/T)/k`; river `(u/k)*ln((C0-Cb)/(T-Cb))`;
wastewater `None`.

`initial_guess_warning(x0)`: if x0 < 0 return "Start value must be 0 or more."; if f(x0) < 0 return a
message that the guess is past the target and the first step may jump below zero, suggesting a smaller
start. Else `None`.

Models are solved with `SolveConfig(lower_bound=0.0, ...)`.

## 5. User interface

### 5.1 Navigation and state
Sidebar radio in `app.py`: Home, General Solver, Wastewater, Pollutant Decay, River Pollution,
How to use. Each page is a function in `ui/pages.py`. Use `st.set_page_config(layout="wide",
page_title="AquaRoot")`.
After Solve, store in `st.session_state` the result and a snapshot (dict) of the inputs used.
On every rerun compare the current inputs with the snapshot; if different, show `st.warning("Inputs
changed — press Solve")` and visually de-emphasise old results (do not delete them).
A Reset button clears the page's state.

### 5.2 General Solver page (see wireframe in the project document)
Inputs: mode radio (Expression / Coefficients); `f(x)` text input (default `cos(x) - x`) or
coefficients text input (default `1, 0, -4`); optional derivative override (expander); x0 text input
(default `0.5`); plot window a and b (default x0−5, x0+5, shown as editable numbers); tolerance as a
text input accepting `1e-6` (default `0.0001`); stopping rule selectbox (default per DEFAULT_STOP_RULE);
max iterations number input (default 100, 1..1000); checkbox "Restrict root to plot window" (off).
Preset buttons: `x^2 - 4` (x0=3), `cos(x) - x` (x0=0.5), `e^x - 2` (x0=1),
`x^2 - 1` (x0=0.8), `x^2 + 1` (x0=1, shows a failure), `x^3 - 2x + 2` (x0=0, shows cycling).
Presets fill the widgets via callbacks. Parse and show the interpreted f(x) and f'(x) with `st.code`
(never inject user text into HTML). Solve button runs parse -> `SolveConfig` -> `solve_newton`.
Results (top to bottom): four cards (Status, Root, Updates, Residual); the graph; the iteration table;
the conclusion/messages box. Status colours: green only for converged statuses, amber for
`root_outside_window`, `not_converged`, `zero_derivative`, `diverging`, red for input and domain
errors. Pair colour with a word or icon.

### 5.3 Iteration table columns (in this order)
`n`, `x_n`, `f(x_n)`, `f'(x_n)`, `x_{n+1}`, `|x_{n+1} - x_n|`, `relative %`, `|f(x_{n+1})|`.
Display with `fmt`. Keep raw floats in the DataFrame used for CSV.

### 5.4 Graph (`function_figure`)
Plotly. Plot f over the window widened to include x0 and the final iterate/root (with 5% margin), 1000
sample points via `evaluate_many`, `connectgaps=False` so undefined points leave gaps. Clip the y-axis
to a robust range (percentiles of finite values, always including 0) so asymptotes do not flatten
the plot. Add: dashed zero line; for every row a tangent segment from (x_n, f(x_n)) to (x_{n+1}, 0)
and a dotted vertical from (x_{n+1}, 0) to (x_{n+1}, f(x_{n+1})); numbered markers at each x_n; a
distinct marker for the accepted root. Mark the candidate (not the root) for non-converged runs.
Use shapes as well as colours. Palette: navy `#083D48`, teal `#087E8B`, aqua `#48B9CC`, off-white
`#F4F8F9`. Never use white text on aqua.

### 5.5 Model pages
Same layout; replace the f(x) field with labelled parameters and units (SPEC section 4 defaults:
tank C0=100, k=0.2, T=10; river C0=100, Cb=5, k=0.2, u=2, T=20; wastewater A=60, B=40, k1=0.5,
k2=0.1, T=10). Start value default 5. Tolerance, stop rule and max iterations as in the General Solver.
"Plot up to" default: tank 25, river 40, wastewater 30. Show the formula (`st.latex` or `st.code`)
and an always-visible assumptions banner: "Educational model: constant first-order rates, no new
pollutant inputs, uniform flow. Not for treatment or regulatory decisions." Run `precheck()` first;
if it returns a result, show it and skip iteration unless it is converged with 0 updates (still show
it). Show `initial_guess_warning`. Plot `concentration_figure`: C vs x, horizontal target line,
vertical marker at the root, iterates on the curve. Add a "Verification" line when
`closed_form_root` exists: closed-form value and the absolute difference from the solver root.
Conclusion: "Under these assumptions, the concentration falls to {T} mg/L after about {root} {unit}"
plus `hours_to_hm` for time models.

### 5.6 Home and How to use
Home: title, one-paragraph description, three scenario cards, link text to each page.
How to use: five numbered steps; syntax table from SPEC section 3; what each input does; what each
status means; note that the models are illustrative.

## 6. Test catalogue (assert numbers to abs tol 1e-6 unless stated; messages need only be non-empty
and traceback-free)

| ID | Setup | Expected |
|---|---|---|
| T1 | `x^2-4`, x0=3, tol 1e-4, step | converged, root 2, updates 4, rows per fixture A1 |
| T2 | `cos(x)-x`, x0=0.5 | converged, root 0.739085, updates 3 |
| T3 | `e^x-2`, x0=1 | converged, root 0.693147, updates 4 |
| T4 | `x^2`, x0=0 | converged, root 0, updates 0, rows empty |
| T5 | `x^2-4`, x0=0 | zero_derivative, updates 0, root None |
| T6 | `x^2+1`, x0=1 | zero_derivative, updates 1, last_x 0, root None |
| T7 | `x^2-1`, x0=0.8, window (-2,2) | converged, root 1, updates 4 |
| T8 | `x-5`, x0=0, window (-1,1), restrict False | converged_outside_window, root 5, updates 1; with restrict True: root_outside_window, root None, last_x 5 |
| T9 | `ln(x)`, x0=-1 | domain_error, updates 0 |
| T10 | tol 0; tol -1; window (1,0); max_iter 0; max_iter 1001; x0 nan; blank f | invalid_input (engine) / ExpressionError (blank f) |
| T11 | `atan(x)`, x0=2 | diverging, updates 5, root None; first iterates -3.535744, 13.950959, -279.344066, 122016.998918 |
| T12 | `x^3-2x+2`, x0=0, max_iter 50 | not_converged, updates 50, root None, iterates alternate 1, 0 |
| T13 | `(x-1)^2`, x0=3 | converged, root 1.000061 (abs tol 1e-5), updates 15 |
| T14 | `x^2-4`, x0=3, tol 1e-2 / 1e-4 / 1e-8 | updates 3 / 4 / 5 |
| T15 | coefficients `1, 0, -4` vs `x^2-4` | identical rows to T1 |
| T16 | `e^x - 2` and `exp(x)-2` match T3; `2x^2-8` parses and f(3)=10; `__import__('os')`, `x.real`, `sin(`, `[1]`, `x**1000`, `foo(x)`, a 300-char string | the last six raise ExpressionError; nothing executes |
| T17 | tank defaults, x0=5, lower_bound 0 | converged, root 11.512925, updates 6, closed form 11.512925465 |
| T18 | river defaults, x0=5 | converged, root 18.458267, updates 6, closed form 18.458266905 |
| T19 | wastewater defaults, x0=5 | converged, root 13.920051, updates 6, rows per fixture A2, closed form None |
| T20 | wastewater defaults, x0=30 | invalid_iterate, updates 0, message mentions -10.2119 |
| T21 | river T=5 (=Cb) / tank T=100 (=C0) / tank T=120 | target_unreachable / converged root 0 updates 0 / target_unreachable |
| S1 | source scan | no `eval(`, `exec(`, `compile(`, `sympify`, `parse_expr`, `pickle` in `core/` or `ui/` |
| S2 | import scan | `core/` imports neither `streamlit` nor `plotly` |
| U1 | `streamlit.testing.v1.AppTest` | each page loads without exception; General Solver with defaults and Solve shows root 0.739085 and updates 3; changing an input after Solve shows "Inputs changed" |

### Fixture A1 — `x^2-4`, x0=3 (columns: n, x, fx, dfx, x_next, step, residual_next; tol 1e-5)
```
0  3.000000  5.000000  6.000000  2.166667  0.833333  0.694444
1  2.166667  0.694444  4.333333  2.006410  0.160256  0.025682
2  2.006410  0.025682  4.012821  2.000010  0.006400  0.000041
3  2.000010  0.000041  4.000020  2.000000  0.000010  1.0e-10 (abs tol 1e-8)
```
### Fixture A2 — wastewater defaults, x0=5 (same columns; tol 1e-5)
```
0   5.000000   19.186326  -4.888673   8.924649  3.924649  7.077921
1   8.924649    7.077921  -1.984644  12.490992  3.566342  1.586871
2  12.490992    1.586871  -1.205227  13.807648  1.316657  0.115685
3  13.807648    0.115685  -1.035663  13.919350  0.111701  0.000717
4  13.919350    0.000717  -1.022857  13.920051  0.000701  3e-8 (abs tol 1e-7)
5  13.920051    3e-8      -1.022778  13.920051  3e-8      ~0   (abs tol 1e-7)
```
