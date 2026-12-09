# AquaRoot

AquaRoot is a Streamlit app for the CCS 239 numerical methods project. It teaches Newton–Raphson root finding through a general solver and three water-quality examples. Each run reports its status, the number of completed updates, the residual, and an approximate root when convergence succeeds. The plots and iteration history show how the solver reached its result, and completed updates can be exported as a CSV at full precision.

## How the method works

Start with a guess for where the function equals zero. At each update, follow the tangent line from the current point to where it crosses the x-axis, using `x_next = x - f(x) / f'(x)`. Repeat until the change in `x`, the residual `|f(x)|`, or both meet the selected tolerance, or until the solver reports a failure.

| Page | What it finds | Result with default inputs |
| --- | --- | --- |
| General Solver | A zero of an expression or polynomial you enter | `cos(x) - x = 0` at `x ≈ 0.739085` |
| Pollutant Decay | Time for a tank concentration to reach the chosen target | `11.512925 h` |
| Wastewater | Time for a two-rate treatment model to reach the chosen target | `13.920051 h` |
| River Pollution | Distance downstream where concentration reaches the chosen target | `18.458267 km` |

## Setup (Python 3.11+, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run

```powershell
python -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Choose **General Solver** and click **Solve** to try the default example. The iteration table starts at row `0`. The default stopping rule uses an absolute step tolerance of `0.0001`.

## Test

```powershell
python -m pytest -q
```

## Project layout

| Path | Purpose |
| --- | --- |
| `app.py` | Starts Streamlit and routes sidebar navigation |
| `core/solver.py` | Shared Newton–Raphson engine, stopping rules, and results |
| `core/expressions.py` | Allowed expression syntax, function evaluation, and derivatives |
| `core/models.py` | Water-quality formulas, inputs, and target checks |
| `core/formatting.py` | Display numbers and explain results |
| `ui/` | Pages, plots, tables, and styling |
| `tests/` | Solver, model, expression, chart, and Streamlit checks |
| [`docs/SPEC.md`](docs/SPEC.md) | Required behavior and reference cases |

## Deploy to Streamlit Community Cloud

1. In Community Cloud, choose **Create app** and select the public GitHub repository and branch.
2. Set the main file path to `app.py`. Keep `requirements.txt` in the repository root.
3. Under **Advanced settings**, select Python 3.11, then deploy. [Streamlit deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

## Limitations

- Newton–Raphson follows one starting value. It can converge to different roots for different guesses, cycle, diverge, or stop where the derivative is too small.
- The General Solver accepts the [expression syntax in the specification](docs/SPEC.md#3-expression-parsing).
- Each model uses a user-chosen target concentration. The model pages display this assumption banner.

> Educational model: constant first-order rates, no new pollutant inputs, uniform flow. Not for treatment or regulatory decisions.
