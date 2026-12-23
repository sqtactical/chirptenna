"""Entrada única de «Poner una antena en mi placa» para la página `web/integrar.html`.

La usan los dos sitios: en la web, desde Pyodide (`web/motor.js`); en el escritorio, desde el servidor local (`gui/integrar_web.py`).
Entra y sale JSON, salvo los .zip (bytes). Las placas cargadas se guardan en memoria con un número (`id`).
"""
import json
import sys

if sys.platform == 'emscripten':          # navegador: GEOS antiguo, operaciones con rejilla robusta (ver robusto.py)
    from . import robusto
    robusto.activar()

from . import i18n, integrar, tipos
from .gerber import ErrorGerber
from .i18n import tr
from .materiales import SUSTRATOS, SUSTRATO_POR_DEFECTO

MAX_PLACAS = 4
_PLACAS = {}
_siguiente = 1


def _json(d):
    return json.dumps(d, ensure_ascii=False, default=float)


def _entrada(texto):
    e = json.loads(texto or '{}')
    i18n.fijar_idioma(e.get('idioma') or i18n.idioma())
    return e


def placa(e):
    if e.get('id') not in _PLACAS:
        raise ValueError(tr('La placa ya no está cargada: vuelve a subir el .zip.'))
    return _PLACAS[e['id']]['placa']


def original(e):
    """El .zip tal como se subió."""
    placa(e)
    return _PLACAS[e['id']]['zip']


def _seguro(f):
    """Los fallos previstos salen como {'error': mensaje}; los demás, también, con su tipo."""
    def g(*a):
        try:
            return f(*a)
        except (ErrorGerber, ValueError) as ex:
            return _json({'error': str(ex)})
        except Exception as ex:
            return _json({'error': tr('No se ha podido calcular ({0}: {1}).', type(ex).__name__, ex)})
    return g


def _tipos():
    out = []
    for c in integrar.TIPOS:
        t = tipos.CATALOGO[c]
        por_nombre = {p.nombre: p for p in t.parametros}
        medidas = [t.escala] + (['separacion_toma'] if c in integrar.A_MASA else [])
        out.append({'clave': c, 'nombre': tr(t.nombre).split(' (')[0], 'medidas': [
            {'nombre': m, 'etiqueta': tr(por_nombre[m].etiqueta), 'minimo': por_nombre[m].minimo, 'maximo': por_nombre[m].maximo} for m in medidas]})
    return out


def _listas():
    return {'tipos': _tipos(), 'sustratos': [[s, tr(s)] for s, v in SUSTRATOS.items() if v.capas == 2]}


@_seguro
def listas(texto):
    """Textos de los selectores en el idioma de la petición (al cambiar de idioma con una placa abierta)."""
    _entrada(texto)
    return _json(_listas())


@_seguro
def cargar(datos, texto='{}'):
    """datos: bytes del .zip. Devuelve el resumen con el dibujo de la placa y las listas de los selectores."""
    global _siguiente
    _entrada(texto)
    if hasattr(datos, 'to_bytes'):        # Uint8Array de JavaScript
        datos = datos.to_bytes()
    datos = bytes(datos)
    pl = integrar.cargar(datos)
    ident, _siguiente = _siguiente, _siguiente + 1
    _PLACAS[ident] = {'placa': pl, 'zip': datos}
    while len(_PLACAS) > MAX_PLACAS:
        _PLACAS.pop(next(iter(_PLACAS)))
    return _json({'id': ident, **integrar.resumen_placa(pl), **_listas(),
                  'sustrato': SUSTRATO_POR_DEFECTO, 'opciones': integrar.OPCIONES})


@_seguro
def calcular(texto):
    e = _entrada(texto)
    return _json(integrar.publico(integrar.calcular(placa(e), e['opciones'])))


@_seguro
def dibujo(texto):
    """La placa otra vez, tras cambiar qué red es la masa."""
    e = _entrada(texto)
    return _json(integrar.dibujo_placa(placa(e), e['opciones']))


@_seguro
def sitio(texto):
    e = _entrada(texto)
    return _json(integrar.sitio_en(placa(e), float(e['x']), float(e['y']), e.get('espejo')))


def exportar(texto):
    """(bytes del .zip o None, JSON)."""
    e = {}
    try:
        e = _entrada(texto)
        datos, info = integrar.exportar(placa(e), e['opciones'], e.get('nombre') or 'placa', e.get('simulado'), bool(e.get('forzar')))
        return datos, _json(info)
    except Exception as ex:
        return None, _json({'error': str(ex)})
