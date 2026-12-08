import ast
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_s1_no_forbidden_source_operations():
    forbidden = re.compile(r"\b(?:eval|exec|compile)\s*\(|\b(?:sympify|parse_expr|pickle)\b")
    for folder in ("core", "ui"):
        paths = list((ROOT / folder).rglob("*.py"))
        assert paths
        for path in paths:
            assert not forbidden.search(path.read_text(encoding="utf-8")), str(path)


def test_s2_core_does_not_import_ui_libraries():
    paths = list((ROOT / "core").rglob("*.py"))
    assert paths
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not {name.split(".")[0] for name in names} & {"streamlit", "plotly"}, str(path)
