# AquaRoot — Codex Prompt Pack

## How to use (read once)
1. Create an empty repo folder. Copy `AGENTS.md` to its root and `docs/SPEC.md` into `docs/`.
   Codex reads `AGENTS.md` automatically. Commit both before starting.
2. Run the prompts **in order, one per Codex task**. Do not skip ahead and do not merge two prompts.
3. After each task, run `python -m pytest -q` yourself. Do not trust the report alone.
4. If it is green, commit (`git add -A && git commit -m "Milestone N"`). If not, use Prompt FIX.
5. Send the feedback back to Claude (see "What to send back" at the end). Claude will review it
   against the SPEC before you move on.

Milestones: 0 scaffold -> 1 parser -> 2 engine -> 3 General Solver page -> 4 water-quality models ->
5 polish, README, deployment.

---

## Prompt 0 — Scaffold and contracts
```
Read AGENTS.md and docs/SPEC.md fully. Task: Milestone 0, scaffold only. Do not implement any
algorithm yet.

Do:
1. Create the exact file layout from AGENTS.md (empty __init__.py files, tests/ folder).
2. Create requirements.txt with these direct dependencies only: streamlit, sympy, numpy, pandas,
   plotly, pytest. Install them in a fresh virtual environment, then pin each to the exact installed
   version (name==version). Python 3.11+.
3. In core/solver.py define the constants (SPEC section 0), the types (StatusLiteral, StopRule,
   DomainFailure, IterationRow, SolveConfig, SolveResult) exactly as in SPEC section 1, plus
   solve_newton and validate_config as stubs that raise NotImplementedError.
4. In core/expressions.py, core/models.py, core/formatting.py, ui/charts.py and ui/tables.py create
   the public names from SPEC section 1 as stubs (dataclasses and exception classes fully defined;
   functions raise NotImplementedError). Implement ONLY core/formatting.fmt and hours_to_hm now,
   with tests in tests/test_formatting.py: fmt(0.5)=="0.500000", fmt(2.7e-8)=="2.7e-08",
   fmt(0.0)=="0.000000", fmt(None)=="—"; hours_to_hm(13.920051)=="13 h 55 min".
5. Create tests/test_security.py implementing S1 and S2 from the SPEC (source scans of core/ and ui/).
6. app.py: st.set_page_config, sidebar radio with the six pages, each rendering a placeholder title.
   It must run with `python -m streamlit run app.py`.
7. README.md with setup, run and test commands only.

Acceptance: `python -m pytest -q` passes (only formatting and security tests exist); the app starts.
Do not add anything not listed. End with the FINAL REPORT from AGENTS.md.
```

## Prompt 1 — Safe expression parser and derivative
```
Read AGENTS.md and docs/SPEC.md (sections 1 and 3, tests T15, T16, S1). Task: Milestone 1, implement
core/expressions.py completely. Do not touch core/solver.py or any UI file.

Do:
1. Write tests first in tests/test_expressions.py covering: implicit multiplication (2x^2, (x+1)(x-1),
   2sin(x), 3x), e^x, pi, e, ln/log/log10, ^ and **, unary minus, scientific literals like 1e-3,
   rational functions, coefficient mode ("1, 0, -4", "1 0 -4", "2,3"), the derivative text and values
   for x^2-4 (f'(3)==6), sin(x) (f'(0)==1), e^x (f'(1)==e), 1/x (f'(2)==-0.25), and a function whose
   derivative needs the numerical fallback (abs(x) at x=2 -> about 1, derivative_is_numerical True
   or correct symbolic, either is acceptable but the flag must match what happened).
   Also: f raises DomainFailure for ln(x) at -1, sqrt(x) at -4, 1/x at 0, and does not return complex.
   Include every rejection case from T16.
2. Implement the whitelist pipeline exactly as SPEC section 3 describes: tokenizer, implicit
   multiplication rules, ast.parse validation with a node whitelist, hand-built SymPy expression from
   validated nodes, sympy.diff, math-based evaluation, DomainFailure mapping, numerical fallback.
3. Implement evaluate_many (vectorised convenience; a plain loop is fine, NaN where DomainFailure).
4. ExpressionError messages must be friendly and, for unknown names, list the allowed names.

Forbidden: eval, exec, compile, sympify, parse_expr, pickle, and any string passed to SymPy's own
parser. S1 in tests/test_security.py must stay green.

Acceptance: python -m pytest -q is green, including T15 (coefficients vs expression give the same
values at x = -3, 0, 2.5) and T16. End with the FINAL REPORT.
```

## Prompt 2 — Newton-Raphson engine
```
Read AGENTS.md and docs/SPEC.md (sections 0, 1, 2 and the tests T1-T14, fixture A1). Task: Milestone
2, implement core/solver.py (solve_newton and validate_config). Do not touch UI files.

Do:
1. Write tests first in tests/test_solver.py for T1-T14 using parse_expression from
   core/expressions.py. T1 must compare every row with fixture A1. T10 covers validate_config and
   solve_newton returning invalid_input. T15 compares coefficient mode with expression mode.
2. Implement the algorithm in the exact order of operations in SPEC section 2. Do not reorder steps:
   the convergence check comes before the divergence check; a row is recorded only after f(x_n),
   f'(x_n) and f(x_{n+1}) were all evaluated successfully.
3. Statuses and the root/last_x/residual rules must match SPEC sections 1 and 2. root is only set for
   converged and converged_outside_window.
4. Messages: one plain-language sentence each; for zero_derivative include the x value; for
   invalid_iterate include the attempted value with 4 decimals; for not_converged say "last
   approximation, not a root"; for converged_outside_window say the root lies outside the plot
   window; never include "Traceback".
5. Treat any non-finite, complex or DomainFailure from f/df as domain_error.

Do not add another root-finding method, not even for failure recovery.
Acceptance: python -m pytest -q fully green. If a SPEC value looks wrong, leave that test failing and
explain in the report instead of changing it. End with the FINAL REPORT.
```

## Prompt 3 — General Solver page, table and graph
```
Read AGENTS.md and docs/SPEC.md (sections 1, 5.1-5.4, 5.6, test U1). Task: Milestone 3. Implement the
Home, General Solver and How to use pages plus charts and tables. Do not implement model pages yet
(leave their placeholders). Do not change core/ behaviour; if you find a core bug, report it instead
of fixing it silently.

Do:
1. core/formatting.py: conclusion_for_general (one or two plain sentences per status, with a fix tip
   for zero_derivative, diverging, not_converged and domain_error).
2. ui/tables.py: rows_to_dataframe with the 8 columns in SPEC 5.3 (raw floats), and a display helper
   that formats with fmt.
3. ui/charts.py: function_figure exactly as SPEC 5.4. Add unit tests in tests/test_charts.py that
   check: returns a plotly Figure; has one tangent segment trace (or shape) per row; undefined
   regions produce NaN gaps (ln(x) over a window that includes negatives); the window widens to
   include a root outside it (T8).
4. ui/pages.py: home_page, general_solver_page, how_to_page per SPEC 5.2, 5.6. Include preset
   buttons, parsed-function echo via st.code, four result cards, graph, table (st.dataframe) and the
   conclusion box, the stale-results banner and Reset. Tolerance is parsed from text and a bad value
   gives a field message, not a crash.
5. app.py wires the pages. Use the colour palette in SPEC 5.4 with a small CSS block; never put user
   text into HTML.
6. tests/test_ui.py using streamlit.testing.v1.AppTest implementing U1 for the three finished pages.

Acceptance: python -m pytest -q green; run the app and try every preset: x^2+1 from 1 must show
a zero-derivative message and NOT a root; x^3-2x+2 from 0 must show not converged. End with the
FINAL REPORT and list any behaviour you could not verify by test.
```

## Prompt 4 — Water-quality models and pages
```
Read AGENTS.md and docs/SPEC.md (sections 1, 4, 5.5, tests T17-T21, fixture A2). Task: Milestone 4.

Do:
1. Write tests first in tests/test_models.py for T17-T21 (fixture A2 row by row for wastewater),
   ModelInputError per-field messages for each constraint in SPEC 4, initial_guess_warning, and
   closed_form_root values.
2. Implement core/models.py: build_tank, build_river, build_wastewater, precheck, closed_form_root,
   initial_guess_warning. Use one shared helper for the single-stage form
   F + (C0 - F)*exp(-lambda*x) - T, with F=0, lambda=k for the tank and F=Cb, lambda=k/u for the river.
   Solve with SolveConfig(lower_bound=0.0).
3. core/formatting.py: conclusion_for_model (uses hours_to_hm for time models).
4. ui/charts.py: concentration_figure per SPEC 5.5.
5. ui/pages.py: wastewater_page, tank_page, river_page sharing one helper for the common layout.
   Labelled parameters with units, presets default values, always-visible assumptions banner,
   precheck handling, initial-guess warning, verification line when a closed form exists, iteration
   table, stale-results banner.
6. Extend tests/test_ui.py with U1 coverage for the three model pages (default Solve gives
   11.512925 h, 13.920051 h and 18.458267 km respectively).

Acceptance: python -m pytest -q green. Manually check: wastewater from t0=30 shows the invalid
iterate message; river with T=5 shows target unreachable; no page shows a traceback. End with the
FINAL REPORT.
```

## Prompt 5 — Polish, README, deployment readiness
```
Read AGENTS.md and docs/SPEC.md. Task: Milestone 5. No new features beyond what is listed.

Do:
1. Add CSV download of the iteration table (st.download_button, raw floats) on every solver page.
2. Add the optional error-vs-n chart (log y axis, |x_{n+1}-x_n| and residual) under the table,
   collapsed in an expander, only when there are at least 2 rows.
3. Responsive check: no wide element should force horizontal page scroll at 400 px width; tables
   scroll inside their container.
4. README.md: what the app is, the method in 3 sentences, setup, run, test, project layout, how to
   deploy to Streamlit Community Cloud (public GitHub repo, main file app.py, Python 3.11,
   requirements.txt), known limitations, and the assumptions banner text.
5. Run the full suite and an import-time check that `python -m streamlit run app.py` starts without
   warnings about missing packages. Verify requirements.txt installs in a fresh venv.
6. Re-run S1/S2. Confirm no network calls and no files are written at runtime.
7. Produce a table in your report: every test ID T1-T21, S1, S2, U1 -> pass/fail.

End with the FINAL REPORT.
```

## Prompt FIX — use when something fails
```
Read AGENTS.md and docs/SPEC.md. The previous task left failing tests or wrong behaviour.
Failure details:
<PASTE the pytest output or describe what you saw>

Do: find the root cause, fix it in the smallest possible change, and add or adjust a test only if a
test was genuinely wrong (explain why in the report). Do not touch unrelated files. Do not change
the SPEC. If the SPEC itself seems wrong, stop and describe the conflict instead. End with the
FINAL REPORT.
```

## Prompt CONFIG — after you confirm the class convention with the professor's Excel
```
Read AGENTS.md and docs/SPEC.md section 0. The class convention is: <stop rule: step | residual |
both>, iteration numbering starts at <0 | 1>, comparison is <<= | <>.
Change only the constants in core/solver.py and the tests and fixtures that depend on them. Update
the SPEC section 0 and the README. Run the full suite and report which tests changed and why.
```

---

## What to send back to Claude after each milestone
Paste these into this chat:
1. The complete **FINAL REPORT** from Codex.
2. The last lines of your own `python -m pytest -q` run (pass/fail counts), and the full output of
   any failing test.
3. For Milestones 3 and 4: a screenshot of the General Solver page after Solve and of one model
   page, and what you saw when you tried the presets.
4. Anything Codex asked you or that surprised you.

Claude will check the work against the SPEC, flag deviations, and write the next fix or prompt.
