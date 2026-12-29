"""Página «Antena en tu placa» en el escritorio: sirve `web/integrar.html` y calcula aquí en vez de en el navegador, con simulación.

Es la misma página que la web lite (allí calcula Pyodide). `registrar(app)` añade a la interfaz:
  /integrar/                      la página, sus archivos y los idiomas
  /integrar/api/integrar/<fn>     cargar, calcular, dibujo, sitio, exportar (antenas/integrar_api.py) y simular, estado, parar
Las peticiones llevan la cabecera X-Chirptenna: otra web abierta en el navegador no puede mandarla sin permiso (CORS) y así no
puede usar este servidor.
"""
import json
import os
import subprocess
import sys
import threading
import time
import traceback

from fastapi import Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from nicegui import run

from antenas import gpu, i18n, integrar_api
from antenas.i18n import tr

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVOS = {'integrar.js': os.path.join(RAIZ, 'web', 'integrar.js'), 'estilos.css': os.path.join(RAIZ, 'web', 'estilos.css'),
            'logo.png': os.path.join(RAIZ, 'docs', 'logo', 'chirptenna.png')}
MAX_BYTES = 60_000_000
_trabajos = {}


def _leer(proc, t):
    for linea in proc.stdout:
        if linea.startswith('PROGRESO '):
            t['lineas'].append(linea[9:].rstrip())
    proc.wait()


def _simular(e):
    if any(t['proc'].poll() is None for t in _trabajos.values()):
        return {'error': tr('Ya hay una simulación en marcha')}
    try:
        datos = integrar_api.original(e)
    except ValueError:
        return {'error': tr('La placa ya no está cargada: vuelve a subir el .zip.')}
    carpeta = os.path.join(RAIZ, 'salidas', '_simulaciones', time.strftime('integrada_%Y%m%d_%H%M%S'))
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, 'original.zip'), 'wb') as fh:
        fh.write(datos)
    trabajo = {'zip': os.path.join(carpeta, 'original.zip'), 'opciones': e['opciones'], 'salida': carpeta, 'precision': e.get('precision', 'normal'),
               'ajustar': bool(e.get('ajustar')), 'comparar': bool(e.get('comparar'))}
    with open(os.path.join(carpeta, 'trabajo.json'), 'w', encoding='utf-8') as fh:
        json.dump(trabajo, fh, ensure_ascii=False)
    entorno = dict(os.environ, PYTHONIOENCODING='utf-8', CHIRPTENNA_IDIOMA=i18n.idioma(), ANTENAS_GPU='1' if gpu.disponible()[0] else '0')
    proc = subprocess.Popen([sys.executable, '-u', '-m', 'antenas.simular_integrada', os.path.join(carpeta, 'trabajo.json')], cwd=RAIZ, env=entorno,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    ident = os.path.basename(carpeta)
    _trabajos[ident] = t = {'proc': proc, 'lineas': [], 'carpeta': carpeta, 'parado': False}
    threading.Thread(target=_leer, args=(proc, t), daemon=True).start()
    return {'trabajo': ident}


def _estado(e):
    t = _trabajos.get(e.get('trabajo'))
    if t is None:
        return {'error': tr('No existe esa simulación.')}
    fin = t['proc'].poll() is not None
    res = None
    if fin and not t['parado']:
        ruta = os.path.join(t['carpeta'], 'resultado.json')
        if os.path.exists(ruta):
            with open(ruta, encoding='utf-8') as fh:
                res = json.load(fh)
        else:
            res = {'ok': False, 'error': tr('La simulación terminó sin resultado (mira la consola).')}
    return {'lineas': t['lineas'], 'fin': fin, 'resultado': res}


def _parar(e):
    t = _trabajos.get(e.get('trabajo'))
    if t is None:
        return {'error': tr('No existe esa simulación.')}
    t['parado'] = True
    if t['proc'].poll() is None:
        # con sus hijos: matar solo Python deja el openEMS.exe de la GPU trabajando
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(t['proc'].pid), '/T', '/F'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            t['proc'].kill()
    return {'ok': True}


_LOCALES = {'simular': _simular, 'estado': _estado, 'parar': _parar}
_CALCULO = {'calcular': integrar_api.calcular, 'dibujo': integrar_api.dibujo, 'sitio': integrar_api.sitio, 'listas': integrar_api.listas}


def registrar(app):
    @app.get('/integrar')
    def sin_barra(request: Request):
        q = request.url.query
        return RedirectResponse('/integrar/' + ('?' + q if q else ''))

    @app.get('/integrar/')
    def pagina():
        with open(os.path.join(RAIZ, 'web', 'integrar.html'), encoding='utf-8') as fh:
            return HTMLResponse(fh.read().replace('data-modo="web"', 'data-modo="escritorio"', 1))

    @app.get('/integrar/idiomas/{nombre}')
    def idiomas(nombre: str):
        if nombre == 'idiomas.json':
            return JSONResponse(i18n.idiomas())
        cod = nombre.removesuffix('.json')
        if cod not in i18n.idiomas() or cod == i18n.IDIOMA_BASE:
            return Response(status_code=404)
        return FileResponse(os.path.join(RAIZ, 'antenas', 'idiomas', cod + '.json'))

    @app.get('/integrar/{nombre}')
    def archivo(nombre: str):
        return FileResponse(ARCHIVOS[nombre]) if nombre in ARCHIVOS else Response(status_code=404)

    @app.post('/integrar/api/integrar/{fn}')
    async def api(fn: str, request: Request, arg: str = '{}'):
        if request.headers.get('x-chirptenna') != '1':
            return Response(status_code=403)
        if int(request.headers.get('content-length') or 0) > MAX_BYTES:
            return JSONResponse({'error': tr('El archivo es demasiado grande.')})
        cuerpo = await request.body()
        if fn == 'cargar':
            return Response(await run.io_bound(integrar_api.cargar, cuerpo, arg), media_type='application/json')
        texto = cuerpo.decode('utf-8')
        if fn in _CALCULO:
            return Response(await run.io_bound(_CALCULO[fn], texto), media_type='application/json')
        if fn == 'exportar':
            datos, info = await run.io_bound(integrar_api.exportar, texto)
            return Response(datos, media_type='application/zip') if datos else Response(info, media_type='application/json')
        if fn in _LOCALES:
            try:
                return JSONResponse(_LOCALES[fn](json.loads(texto)))
            except (ValueError, OSError):
                traceback.print_exc()       # el detalle (puede llevar rutas del equipo) se queda en la consola
                return JSONResponse({'error': tr('La simulación terminó sin resultado (mira la consola).')})
        return Response(status_code=404)
