"""Shared design tokens, responsive cards and escaped numerical result tiles."""
import html
import re
import streamlit as st

CSS = """<style>
:root {
 --bg:#F3F7F7; --card:#FFFFFF; --ink:#083D48; --muted:#5A6A70;
 --teal:#087E8B; --aqua:#48B9CC; --tile-aqua:#DCF1F5; --tile-mint:#E2F5E8;
 --lime:#D6F25B; --hairline:#DCE6E8; --warn-bg:#FFF1CC; --warn-tx:#7A4B00;
 --err-bg:#FDE4E1; --err-tx:#9B1C14; --ok-tx:#14633A;
 --ui:'Inter','Segoe UI',system-ui,-apple-system,Roboto,sans-serif;
 --mono:ui-monospace,'JetBrains Mono','Cascadia Mono',Consolas,monospace;
}
html,body,.stApp { font-family:var(--ui); color:var(--ink); background:var(--bg); }
/* Streamlit test hooks cover app width, navigation and native fields. */
[data-testid="stMainBlockContainer"] { max-width:1200px; padding-top:4.5rem; padding-bottom:2rem; }
[data-testid="stSidebar"] { background:var(--card); width:210px; min-width:210px; }
[data-testid="stSidebar"] label { border-radius:999px; padding:8px 12px; }
[data-testid="stSidebar"] label:has(input:checked) { background:var(--ink); color:var(--card); }
[data-testid="stSidebar"] label:has(input:checked) p { color:var(--card); }
h1 { font-size:32px !important; line-height:36px !important; font-weight:700 !important; }
h2,h3 { font-size:16px !important; font-weight:600 !important; }
p { font-size:14px; }
label p,[data-testid="stCaptionContainer"] p { color:var(--muted); font-size:12px; }
input,code,[data-testid="stNumberInput"] input { font-family:var(--mono) !important; font-variant-numeric:tabular-nums; }
[data-testid="stTextInput"] > div,[data-testid="stNumberInput"] > div,
[data-baseweb="select"] > div { background:var(--bg); border:0; border-radius:14px; }
button { border-radius:999px !important; }
button[kind="primary"] { background:var(--ink); color:var(--card); border:0; }
.st-key-inputs,.st-key-graph,.st-key-iterations,.st-key-conclusion,
.st-key-home-intro,.st-key-method,.st-key-help,.st-key-tank-card,.st-key-river-card,.st-key-wastewater-card {
 background:var(--card); border:0 !important; border-radius:24px; padding:24px;
 box-shadow:0 1px 2px rgba(8,61,72,.06),0 8px 24px rgba(8,61,72,.05);
}
.result-tiles { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin-bottom:16px; }
.tile { border-radius:20px; padding:16px; min-height:142px; min-width:0; background:var(--card); container-type:inline-size; }
.tile-label { color:var(--muted); font-size:12px; margin-bottom:28px; }
.tile-value { font:700 22px/1.2 var(--mono); overflow-wrap:anywhere; font-variant-numeric:tabular-nums; }
/* Fit ordinary numeric results to the tile while letting unusually long values wrap. */
.tile-value { font-size:clamp(14px,calc(158cqi / var(--value-length)),30px); }
.tile-status { background:var(--tile-aqua); }
.tile-root { background:var(--lime); }
.tile-updates { background:var(--tile-mint); }
.tile-warning { background:var(--warn-bg); color:var(--warn-tx); }
.tile-error { background:var(--err-bg); color:var(--err-tx); }
.tile-status .tile-value,.tile-warning .tile-value,.tile-error .tile-value { font:600 14px/1.4 var(--ui); }
.tile-status .tile-value { background:var(--ink); color:var(--lime); border-radius:999px; padding:8px; text-align:center; }
.tile-ready .tile-value { font:600 16px var(--ui); }
.stale,.st-key-stale-results .st-key-graph { opacity:.5; }
.stats { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); margin:16px 0; }
.stat { padding:0 16px; min-width:0; border-right:1px solid var(--hairline); }
.stat:first-child { padding-left:0; } .stat:last-child { border:0; }
.stat-label { color:var(--muted); font-size:12px; margin-bottom:8px; }
.stat-value { font:600 16px var(--mono); overflow-wrap:anywhere; }
.st-key-conclusion p { font-size:16px; }
.st-key-assumptions { background:var(--tile-aqua); border-radius:14px; padding:12px 16px; }
.st-key-assumptions p { font-size:13px; margin:0; }
.st-key-graph .annotation .bg { rx:14px; ry:14px; }
/* Alert selectors are Streamlit test hooks; words and icons remain native. */
[data-testid="stAlert"]:has([data-testid="stNotificationContentWarning"]) { background:var(--warn-bg); color:var(--warn-tx); }
[data-testid="stAlert"]:has([data-testid="stNotificationContentError"]) { background:var(--err-bg); color:var(--err-tx); }
[data-testid="stAlert"]:has([data-testid="stNotificationContentSuccess"]) { background:var(--tile-mint); color:var(--ok-tx); }
.st-key-workspace [data-testid="stColumn"] { min-width:0; }
.st-key-iterations { overflow:hidden; }
@media(max-width:900px) {
 .st-key-workspace [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-inputs) { flex-direction:column; }
 .st-key-workspace [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .st-key-inputs) > [data-testid="stColumn"] { width:100% !important; flex:1 1 100% !important; }
}
@media(max-width:700px) {
 [data-testid="stMainBlockContainer"] { padding:4.5rem 16px 24px; }
 .result-tiles { grid-template-columns:repeat(2,minmax(0,1fr)); }
 .tile { min-height:126px; }
 .st-key-inputs,.st-key-graph,.st-key-iterations,.st-key-conclusion { padding:16px; }
 .stats { gap:8px; } .stat { padding:0 8px; } .stat-value { font-size:13px; }
 .st-key-wide-table { display:none; }
 h1 { overflow-wrap:anywhere; }
}
</style>"""

STATUS_LABELS = {
    'converged': '✓ Converged', 'converged_outside_window': '✓ Converged outside window',
    'root_outside_window': '! Outside restricted window', 'invalid_input': '✕ Invalid input',
    'domain_error': '✕ Domain error', 'zero_derivative': '! Zero derivative',
    'not_converged': '! Not converged', 'diverging': '! Diverging',
    'invalid_iterate': '! Invalid iterate', 'target_unreachable': '! Target unreachable',
}


def inject_theme() -> None:
    """Inject one shared stylesheet per Streamlit script run."""
    st.markdown(CSS, unsafe_allow_html=True)


def tile(label: str, value: str, kind: str) -> str:
    """Return escaped HTML restricted to fixed labels, statuses and numbers."""
    if label not in ('Status', 'Root', 'Root (h)', 'Root (km)', 'Updates', 'Residual'):
        raise ValueError('Unknown tile label')
    if kind not in ('status', 'root', 'updates', 'neutral', 'warning', 'error', 'ready'):
        raise ValueError('Unknown tile kind')
    allowed = {'—', 'Ready', *STATUS_LABELS.values()}
    if value not in allowed and not re.fullmatch(r'-?\d+(?:\.\d+)?(?:e[+-]?\d+)?', value):
        raise ValueError('Tiles accept only formatted numbers and fixed status words')
    return (f'<div class="tile tile-{html.escape(kind)}">'
            f'<div class="tile-label">{html.escape(label)}</div>'
            f'<div class="tile-value" style="--value-length:{len(value)}">{html.escape(value)}</div></div>')
