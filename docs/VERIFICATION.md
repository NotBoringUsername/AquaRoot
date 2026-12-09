# AquaRoot verification

The CCS 239 application implements Topic 6, Newton–Raphson for root-finding. The General Solver and the three water-quality examples use the same solver. The results below use the step stopping rule with a tolerance of `0.0001`.

| Example | Approximate root | Completed updates |
| --- | ---: | ---: |
| General Solver, `cos(x) - x` from `0.5` | 0.739085 | 3 |
| Pollutant Decay, default inputs | 11.512925 h | 6 |
| Wastewater, default inputs | 13.920051 h | 6 |
| River Pollution, default inputs | 18.458267 km | 6 |

## Specification checks

On Windows, a fresh Python 3.11.9 environment installed `requirements.txt` and passed `pip check`. Streamlit started on the loopback interface and its health endpoint returned `ok`. `python -m pytest -q` reported `295 passed in 25.18s`. The case IDs refer to section 6 of the [implementation specification](SPEC.md).

| ID | Case | Result |
| --- | --- | --- |
| T1 | Quadratic root and iteration fixture A1 | Pass |
| T2 | Cosine fixed-point equation solved as a root | Pass |
| T3 | Exponential root | Pass |
| T4 | Exact root at the initial guess | Pass |
| T5 | Zero derivative at the initial guess | Pass |
| T6 | Zero derivative after one update | Pass |
| T7 | Quadratic root in a window with matching endpoint signs | Pass |
| T8 | Root outside the window with and without restriction | Pass |
| T9 | Logarithm outside its domain | Pass |
| T10 | Invalid inputs | Pass |
| T11 | Divergence | Pass |
| T12 | Iteration cycle | Pass |
| T13 | Repeated root | Pass |
| T14 | Iteration count at three tolerances | Pass |
| T15 | Equivalent coefficient and expression inputs | Pass |
| T16 | Supported syntax and rejection of disallowed input | Pass |
| T17 | Tank model and closed-form check | Pass |
| T18 | River model and closed-form check | Pass |
| T19 | Wastewater model and iteration fixture A2 | Pass |
| T20 | Wastewater update below zero | Pass |
| T21 | Unreachable targets and a target reached at the start | Pass |
| S1 | Forbidden operations source scan | Pass |
| S2 | Core imports independent of Streamlit and Plotly | Pass |
| U1 | Page loads, default solves, and stale-input warnings | Pass |

## Browser checks

- Opened all six pages in an isolated Chromium session at desktop and 400 px. The page kept its viewport width, and the iteration grid could scroll horizontally inside its container.
- Solved the four default examples in the browser. The `x^2 + 1` preset reported a zero derivative and left the root field blank. The General Solver CSV downloaded with all three iteration rows and full-precision numbers.
- The browser made only local requests. A server-side audit of the walkthrough with bytecode generation disabled observed no outbound connections and no files written by the app. The CSV was generated in memory and downloaded to the browser.

[General Solver after solving](general-solver.png) · [Pollutant Decay after solving](pollutant-decay.png)
