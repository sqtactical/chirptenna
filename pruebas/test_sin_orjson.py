"""La interfaz no carga orjson y sigue mandando al navegador lo mismo que mandaba con él (gui/sin_orjson.py)."""
import os
import subprocess
import sys

import pytest

pytest.importorskip('nicegui')
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CODIGO = """
from gui import sin_orjson
import json, sys, numpy as np, plotly.graph_objects as go
from nicegui import json as nj, ui
fig = go.Figure(go.Scatter(x=np.arange(3.0), y=np.array([1.0, np.nan, np.inf]))).to_plotly_json()
d = json.loads(nj.dumps({'f': fig, 'n': np.float64('nan'), 'b': np.bool_(True), 'i': np.int32(4), 1: (1.5, float('-inf'))}))
assert d['n'] is None and d['b'] is True and d['i'] == 4 and d['1'] == [1.5, None]
assert sys.modules.get('orjson') is None
assert nj.dumps.__module__ == 'nicegui.json.builtin_wrapper'
"""


def test_json_sin_orjson():
    """En un proceso aparte: el bloqueo de orjson no debe afectar al resto de pruebas."""
    r = subprocess.run([sys.executable, '-c', CODIGO], cwd=RAIZ, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    assert r.returncode == 0, r.stderr[-3000:]
