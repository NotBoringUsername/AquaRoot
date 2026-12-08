# AGENTS.md — AquaRoot (CCS 239 final project)

Read this file and `docs/SPEC.md` before every task. `docs/SPEC.md` is the source of truth for
interfaces, behaviour and expected test values. If this file and the SPEC disagree, the SPEC wins.
If the SPEC is silent or ambiguous, **do not guess silently**: pick the simplest option, write it
under "Assumptions" in your final report, and keep going.

## What we are building
AquaRoot: a Streamlit web app that implements ONE numerical method, the **Newton-Raphson method for
root-finding** (assignment topic 6), as
1. a General Solver for any user-entered function f(x), and
2. three educational water-quality scenarios (pollutant decay, wastewater treatment, river pollution)
   that call the same solver.

Required outputs of the app: number of iterations, approximate root, full iteration table, and a graph
of the function with tangent steps. Inputs: polynomial or expression, initial guess, plot window,
tolerance, max iterations.

## Hard rules
1. Implement **only Newton-Raphson**. Never add bisection, secant, fixed-point or any other
   root-finding method, not even as a fallback.
2. There must be **one** solver: `core/solver.py`. No algorithm logic in `ui/` or `app.py`.
3. `core/` must never import `streamlit` or `plotly`.
4. Never call `eval`, `exec`, `compile`, `sympy.sympify`, `sympy.parse_expr` or `pickle` on user input.
   User text goes through the whitelist parser in `core/expressions.py` only.
5. Keep full float precision internally; round only when displaying.
6. Never show a Python traceback to the user. Every failure becomes a status plus a plain message.
7. Never label a failed candidate as a root. `SolveResult.root` is set only for converged statuses.
8. Do not add dependencies beyond: streamlit, sympy, numpy, pandas, plotly, pytest.
9. No network calls, no files written at runtime, no secrets, no telemetry.
10. Do not refactor or reformat files unrelated to the current task. Do not rename public names in
    SPEC section 1.

## Layout (create exactly this)
```
app.py                  # entry point, sidebar navigation, session state
core/__init__.py
core/solver.py          # Newton-Raphson engine + result types
core/expressions.py     # safe parser, derivative, evaluation
core/models.py          # water-quality model builders and checks
core/formatting.py      # number formatting and plain-language messages
ui/__init__.py
ui/pages.py             # page render functions
ui/charts.py            # plotly figures
ui/tables.py            # rows -> DataFrame
tests/                  # pytest
requirements.txt        # direct deps, pinned
README.md               # setup, run, test, deploy
docs/SPEC.md
```

## Commands
```
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m streamlit run app.py
```

## Workflow for every task
1. Read the task, AGENTS.md and the relevant SPEC sections.
2. Work on that task only. Small, reviewable changes.
3. Write or update tests first when the SPEC gives expected values.
4. Run `python -m pytest -q` and make it pass. Never delete or weaken a test to make it pass.
   If you believe a SPEC value is wrong, leave the test failing, and say so in the report.
5. Finish with the **Final report** below.

## Final report (always end your reply with exactly this)
```
FINAL REPORT
Task: <name>
Files changed: <list>
Commands run and results: <command -> pass/fail, include the last pytest summary line verbatim>
Failing or skipped tests: <name, one-line reason, or "none">
Assumptions I made: <list or "none">
Deviations from SPEC: <list or "none">
Open questions: <list or "none">
Not done / next: <list>
```

## Style
Python 3.11+, type hints on public functions, short docstrings, no wildcard imports, dataclasses for
data. Keep functions small. Comments explain why, not what.
