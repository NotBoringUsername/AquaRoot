import csv
import io
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from ui.tables import COLUMNS

APP = str(Path(__file__).resolve().parents[1] / 'app.py')


def open_solver():
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value('General Solver').run()
    assert not app.exception
    return app


@pytest.mark.parametrize('page', ['Home', 'General Solver', 'How to use'])
def test_u1_finished_pages_load(page):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    assert len(app.title) == 1


def test_u1_default_solve_and_stale_state():
    app = open_solver()
    assert app.text_input(key='general_tol').proto.default == '0.0001'
    assert app.number_input(key='general_max_iter').proto.default == 100
    app.button(key='solve').click().run()
    assert not app.exception
    result = app.session_state['general_result']
    assert result.root == pytest.approx(.739085, abs=1e-6)
    assert result.updates == 3
    assert any('0.739085' in block.value and 'tile-root' in block.value for block in app.markdown)
    app.text_input(key='general_tol').set_value('1e-8').run()
    assert not app.exception
    assert any('Inputs changed' in warning.value for warning in app.warning)
    assert app.session_state['general_result'] == result
    assert any('stale' in block.value for block in app.markdown)


@pytest.mark.parametrize('text,x0,status', [
    ('x^2 - 4', '3', 'converged'), ('cos(x) - x', '0.5', 'converged'),
    ('e^x - 2', '1', 'converged'), ('x^2 - 1', '0.8', 'converged'),
    ('x^2 + 1', '1', 'zero_derivative'), ('x^3 - 2x + 2', '0', 'not_converged'),
])
def test_presets_solve(text, x0, status):
    app = open_solver()
    app.pills(key='general_preset').set_value(text).run()
    assert app.text_input(key='general_expression').value == text
    assert app.text_input(key='general_x0').value == x0
    app.button(key='solve').click().run()
    assert not app.exception
    assert app.session_state['general_result'].status == status
    if status != 'converged':
        assert app.warning
        assert not any('class="tile tile-root"' in block.value for block in app.markdown)


@pytest.mark.parametrize('value', ['bad', '0', '-1', 'nan', 'inf'])
def test_bad_tolerance_is_field_error(value):
    app = open_solver()
    app.text_input(key='general_tol').set_value(value)
    app.button(key='solve').click().run()
    assert not app.exception
    assert any('Tolerance' in error.value for error in app.error)


def test_reset_clears_result_and_restores_inputs():
    app = open_solver()
    app.button(key='solve').click().run()
    app.button(key='reset').click().run()
    assert not app.exception
    assert 'general_result' not in app.session_state
    assert app.text_input(key='general_expression').value == 'cos(x) - x'


def open_model(page):
    app = AppTest.from_file(APP, default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    return app


@pytest.mark.parametrize('page,key,root,unit', [
    ('Pollutant Decay', 'tank', 11.512925, 'h'),
    ('Wastewater', 'wastewater', 13.920051, 'h'),
    ('River Pollution', 'river', 18.458267, 'km'),
])
def test_u1_model_default_solve_and_stale(page, key, root, unit):
    app = open_model(page)
    assert app.text_input(key=key + '_x0').proto.default == '5'
    assert app.text_input(key=key + '_tol').proto.default == '0.0001'
    assert app.number_input(key=key + '_max_iter').proto.default == 100
    assert any('Educational model:' in text.value for text in app.markdown)
    app.button(key=key + '_solve').click().run()
    assert not app.exception
    result = app.session_state[key + '_result']
    assert result.status == 'converged'
    assert result.root == pytest.approx(root, abs=1e-6, rel=0)
    assert result.config.lower_bound == 0.0
    assert result.updates == 6
    assert any('Root (' + unit + ')' in block.value for block in app.markdown)
    assert any('mg/L' in message.value for message in app.success)
    if key != 'wastewater':
        assert any('Verification' in text.value for text in app.caption)
    app.number_input(key=key + '_T').set_value(15.).run()
    assert not app.exception
    assert any('Inputs changed' in message.value for message in app.warning)
    assert app.session_state[key + '_result'] == result
    app.button(key=key + '_reset').click().run()
    assert key + '_result' not in app.session_state
    assert not app.exception


def test_wastewater_invalid_iterate_ui():
    app = open_model('Wastewater')
    app.text_input(key='wastewater_x0').set_value('30').run()
    assert any('smaller' in message.value for message in app.warning)
    app.button(key='wastewater_solve').click().run()
    assert not app.exception
    assert app.session_state['wastewater_result'].status == 'invalid_iterate'
    assert any('-10.2119' in message.value for message in app.warning)
    assert not any('class="tile tile-root"' in block.value for block in app.markdown)


@pytest.mark.parametrize('target,status,root', [(5., 'target_unreachable', None), (100., 'converged', 0.), (120., 'target_unreachable', None)])
def test_model_prechecks_ui(target, status, root):
    app = open_model('River Pollution')
    app.number_input(key='river_T').set_value(target)
    app.button(key='river_solve').click().run()
    assert not app.exception
    result = app.session_state['river_result']
    assert result.status == status and result.root == root and result.updates == 0
    assert not result.rows
    if root is None:
        assert app.warning
        assert not any('class="tile tile-root"' in block.value for block in app.markdown)


def test_model_field_errors_and_default_preset():
    app = open_model('Pollutant Decay')
    app.number_input(key='tank_k').set_value(-1.)
    app.text_input(key='tank_tol').set_value('bad')
    app.button(key='tank_solve').click().run()
    assert not app.exception
    assert app.session_state['tank_result'].status == 'invalid_input'
    assert any('k' in message.value for message in app.error)
    assert any('Tolerance' in message.value for message in app.error)
    app.button(key='tank_defaults').click().run()
    assert app.number_input(key='tank_k').value == .2
    assert app.text_input(key='tank_tol').value == '0.0001'
    assert any('Inputs changed' in message.value for message in app.warning)


@pytest.mark.parametrize('page,key', [
    ('General Solver', 'general'), ('Pollutant Decay', 'tank'),
    ('Wastewater', 'wastewater'), ('River Pollution', 'river'),
])
def test_iteration_download_keeps_raw_values(page, key, monkeypatch):
    downloads = []
    download_button = st.download_button

    def record_download(label, data, **kwargs):
        downloads.append(data)
        return download_button(label, data, **kwargs)

    monkeypatch.setattr(st, 'download_button', record_download)
    app = open_model(page)
    assert not downloads
    solve_key = 'solve' if key == 'general' else key + '_solve'
    app.button(key=solve_key).click().run()
    assert not app.exception

    [data] = downloads
    reader = csv.DictReader(io.StringIO(data))
    assert reader.fieldnames == COLUMNS
    result = app.session_state[key + '_result']
    for row, exported in zip(result.rows, reader, strict=True):
        assert int(exported['n']) == row.n
        assert float(exported['x_{n+1}']) == row.x_next
        assert float(exported['|f(x_{n+1})|']) == row.residual_next
