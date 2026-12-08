# Setup (Python 3.11+, PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

# Run

```powershell
python -m streamlit run app.py --browser.gatherUsageStats false
```

# Test

```powershell
python -m pytest -q
```
