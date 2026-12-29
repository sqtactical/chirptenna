"""La interfaz sin orjson: hasta la 3.13.0 (la última) tiene avisos de seguridad sin versión corregida (GHSA-x24x-6cph-g679 y otros).

Importar este módulo ANTES de `nicegui`: NiceGUI y Plotly usan entonces el `json` de Python. El respaldo de NiceGUI da error
con NaN, infinitos y algunos tipos de numpy (orjson los manda como null o número), así que aquí se limpian antes.
Quitar este módulo cuando salga una versión corregida de orjson y esté en requirements-lock.txt.
"""
import json
import math
import sys
import types

sys.modules['orjson'] = None        # `import orjson` lanza ImportError

import numpy as np                              # noqa: E402
from nicegui.json import builtin_wrapper        # noqa: E402


def limpio(o):
    """`o` con los tipos de numpy pasados a Python y los números no finitos a None."""
    if isinstance(o, dict):
        return {limpio(k): limpio(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [limpio(v) for v in o]
    if isinstance(o, (np.ndarray, np.generic)):
        return limpio(o.tolist())
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


# builtin_wrapper.dumps busca `json` en su módulo al llamarlo, así que vale aunque ya lo haya importado otro
builtin_wrapper.json = types.SimpleNamespace(dumps=lambda o, **k: json.dumps(limpio(o), **k), loads=json.loads,
                                             JSONEncoder=json.JSONEncoder)
