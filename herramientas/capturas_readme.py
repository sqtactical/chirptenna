"""Regenera las capturas de docs/capturas/ (README y manuales).

    python herramientas/capturas_readme.py [--tema oscuro|claro] [--salida docs/capturas] [--lanzador script.py]
    python herramientas/capturas_readme.py --portada [--lanzador script.py]     capturas recortadas del README, en es y en
                                                                                (docs/capturas/portada/<idioma>/), también de la web

Qué hace: crea una biblioteca temporal con dos diseños simulados (un monopolo de Sierpinski y una Yagi con boom de
2,4 GHz, a partir de simulaciones ya hechas en `salidas/_validacion3` y `salidas/_validacion4`), arranca la interfaz
contra ella en el puerto 8091 y la fotografía con Edge sin ventana por CDP (espera real, para que Plotly dibuje).
`placa_yagi.png` no sale de aquí (es una vista de la placa y no depende de la interfaz).

`--lanzador`: script que arranque `gui/app.py` con los mismos argumentos; solo hace falta en el entorno virtualizado de la
sesión de Claude (lección 49 de CLAUDE.md), donde NiceGUI da 403 a Plotly.
Requisitos: Edge (o `EDGE` con otra ruta), el paquete `websockets` (lo trae NiceGUI) y las simulaciones citadas.
"""
import argparse
import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PUERTO = 8091
PUERTO_WEB = 8092
CDP = 9333
EDGE = os.environ.get('EDGE', r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')

DISENOS = [('monopolo_sierpinski_demo', 'salidas/_validacion3/monopolo_sierpinski_2441.75MHz'),
           ('yagi_2450_demo', 'salidas/_validacion4/yagi_boom_2441.75MHz_iteracion0_directores3')]


def crear_biblioteca(destino):
    """Guarda los dos diseños de demo (banda de 2,4 GHz) con su simulación."""
    os.environ['CHIRPTENNA_DISENOS'] = str(destino)
    sys.path.insert(0, str(RAIZ))
    from antenas import biblioteca, fabricacion, materiales
    sustrato = list(materiales.SUSTRATOS)[0]
    reglas = list(fabricacion.REGLAS)[0]
    for nombre, rel in DISENOS:
        ruta = RAIZ / rel
        r = json.loads((ruta / 'resultado.json').read_text(encoding='utf-8-sig'))
        biblioteca.guardar(nombre, r['clave'], r['parametros'], sustrato, reglas, 2441.75, 83.5)
        biblioteca.guardar_simulacion(nombre, str(ruta))


def casos(tema):
    # nombre, consulta, alto máximo del recorte, espera en s
    return [{'nombre': n, 'url': f'http://127.0.0.1:{PUERTO}/{c}', 'alto': a, 'espera': e} for n, c, a, e in (
        ('galeria', f'?pestana=galeria&tema={tema}', 1460, 4),
        ('diseno', f'?diseno=monopolo_sierpinski_demo&pestana=diseno&tema={tema}', 1700, 8),
        ('simulacion', f'?diseno=yagi_2450_demo&pestana=simulacion&tema={tema}', 2700, 9),
        ('fabricar', f'?diseno=yagi_2450_demo&pestana=fabricar&tema={tema}', 2000, 6),
        ('medir', f'?diseno=yagi_2450_demo&pestana=medir&tema={tema}', 1300, 5))]


def arriba_de(selector, margen=16):
    """JS: posición vertical (en la página) del primer elemento visible que cumple el selector."""
    return (f"(() => {{ const e = [...document.querySelectorAll({json.dumps(selector)})].find((x) => x.offsetParent);"
            f" return e ? Math.max(0, e.getBoundingClientRect().top + scrollY - {margen}) : 0; }})()")


def casos_portada(idioma, tema, placa):
    """Capturas del README en un idioma: el programa de escritorio y la web lite, de 1280 de ancho."""
    pc = f'http://127.0.0.1:{PUERTO}/'
    web = f'http://127.0.0.1:{PUERTO_WEB}/'
    q = f'&tema={tema}&idioma={idioma}'
    galeria = "document.querySelectorAll('#galeria .ficha svg, #galeria .ficha img').length > 20"
    casos = [{'nombre': 'pc_galeria', 'url': f'{pc}?pestana=galeria{q}', 'espera': 5, 'y': arriba_de('.q-tabs')},
             {'nombre': 'pc_diseno', 'url': f'{pc}?diseno=monopolo_sierpinski_demo&pestana=diseno{q}', 'espera': 9, 'y': arriba_de('.q-tabs')},
             {'nombre': 'pc_simulacion', 'url': f'{pc}?diseno=yagi_2450_demo&pestana=simulacion{q}', 'espera': 10, 'y': arriba_de('.js-plotly-plot', 0), 'alto': 740},
             {'nombre': 'web_galeria', 'url': f'{web}?idioma={idioma}', 'hasta': galeria, 'alto': 740},
             {'nombre': 'integrar', 'url': f'{web}integrar.html?idioma={idioma}', 'hasta': "!!document.getElementById('archivo')", 'archivo': ('#archivo', placa),
              'luego': "!!document.querySelector('#vista .radiador') && !document.getElementById('btn-exportar').disabled", 'y': arriba_de('#trabajo')}]
    return [{'alto': 860, 'fijo': True, **c} for c in casos]


async def fotografiar(tema, lista, perfil):
    """`lista`: [(caso, carpeta)]. Un caso lleva nombre, url, alto y, opcionales, ancho, escala, espera (s), hasta (JS), accion (JS), archivo, luego (JS), y (JS)."""
    import websockets
    edge = subprocess.Popen([EDGE, '--headless=new', '--disable-gpu', '--hide-scrollbars',
                             f'--user-data-dir={perfil}', f'--remote-debugging-port={CDP}',
                             '--window-size=1280,1000', 'about:blank'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        pagina = None
        for _ in range(40):
            try:
                alvos = json.load(urllib.request.urlopen(f'http://127.0.0.1:{CDP}/json'))
                pagina = [a for a in alvos if a['type'] == 'page'][0]
                break
            except Exception:
                time.sleep(0.5)
        if pagina is None:
            raise RuntimeError('Edge no arrancó')
        async with websockets.connect(pagina['webSocketDebuggerUrl'], max_size=None) as ws:
            n = 0

            async def cmd(metodo, **params):
                nonlocal n
                n += 1
                await ws.send(json.dumps({'id': n, 'method': metodo, 'params': params}))
                while True:
                    r = json.loads(await ws.recv())
                    if r.get('id') == n:
                        return r.get('result', {})

            async def js(expresion):
                return (await cmd('Runtime.evaluate', expression=expresion, returnByValue=True)).get('result', {}).get('value')

            async def esperar(expresion, nombre, s=180):
                for _ in range(2 * s):
                    if await js(expresion):
                        return
                    await asyncio.sleep(0.5)
                raise RuntimeError(f'{nombre}: no llegó a cumplirse {expresion}')

            await cmd('Page.enable')
            await cmd('DOM.enable')
            await cmd('Emulation.setEmulatedMedia', features=[{'name': 'prefers-color-scheme', 'value': 'dark' if tema == 'oscuro' else 'light'}])
            for caso, salida in lista:
                nombre, ancho = caso['nombre'], caso.get('ancho', 1280)
                await cmd('Emulation.setDeviceMetricsOverride', width=ancho, height=1000, deviceScaleFactor=caso.get('escala', 1), mobile=ancho < 700)
                # sin el diseño que la web recuerda de la captura anterior
                await cmd('Storage.clearDataForOrigin', origin=f'http://127.0.0.1:{PUERTO_WEB}', storageTypes='local_storage')
                await cmd('Page.navigate', url=caso['url'])
                await asyncio.sleep(caso.get('espera', 1))
                if 'hasta' in caso:
                    await esperar(caso['hasta'], nombre)
                if 'accion' in caso:
                    await js(caso['accion'])
                if 'archivo' in caso:
                    selector, ruta = caso['archivo']
                    raiz = (await cmd('DOM.getDocument'))['root']['nodeId']
                    nodo = (await cmd('DOM.querySelector', nodeId=raiz, selector=selector))['nodeId']
                    await cmd('DOM.setFileInputFiles', files=[str(ruta)], nodeId=nodo)
                if 'luego' in caso:
                    await esperar(caso['luego'], nombre)
                    await asyncio.sleep(2)
                y = await js(caso['y']) if 'y' in caso else 0
                h = caso['alto'] if caso.get('fijo') else min(caso['alto'], await js('document.documentElement.scrollHeight') - y)
                r = await cmd('Page.captureScreenshot', format='png', captureBeyondViewport=True,
                              clip={'x': 0, 'y': y, 'width': ancho, 'height': h, 'scale': 1})
                (salida / f'{nombre}.png').write_bytes(base64.b64decode(r['data']))
                print(f'{salida.name}/{nombre}.png  {ancho} x {h} (y {y:.0f})', flush=True)
    finally:
        edge.terminate()
        try:
            edge.wait(10)
        except subprocess.TimeoutExpired:
            edge.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--tema', default='oscuro', choices=['oscuro', 'claro'])
    ap.add_argument('--salida', default=str(RAIZ / 'docs' / 'capturas'))
    ap.add_argument('--lanzador', default='')
    ap.add_argument('--portada', action='store_true', help='capturas del README (es y en), con la web lite')
    args = ap.parse_args()
    salida = Path(args.salida)
    salida.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        biblioteca = Path(tmp) / 'disenos'
        crear_biblioteca(biblioteca)
        guion = args.lanzador or str(RAIZ / 'gui' / 'app.py')
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        web = None
        srv = subprocess.Popen([sys.executable, guion, '--puerto', str(PUERTO), '--disenos', str(biblioteca)],
                               cwd=str(RAIZ), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(60):
                try:
                    urllib.request.urlopen(f'http://127.0.0.1:{PUERTO}/', timeout=2)
                    break
                except Exception:
                    time.sleep(1)
            lista = [(c, salida) for c in casos(args.tema)]
            if args.portada:
                from pruebas import placa_gerber
                placa = Path(tmp) / 'placa.zip'
                placa.write_bytes(placa_gerber.zip_de(placa_gerber.ficheros(2)))
                subprocess.run([sys.executable, str(RAIZ / 'herramientas' / 'construir_web.py'), str(Path(tmp) / 'web')], check=True, env=env)
                web = subprocess.Popen([sys.executable, '-m', 'http.server', str(PUERTO_WEB), '--bind', '127.0.0.1', '--directory', str(Path(tmp) / 'web')],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                lista = []
                for idioma in ('es', 'en'):
                    carpeta = salida / 'portada' / idioma
                    carpeta.mkdir(parents=True, exist_ok=True)
                    lista += [(c, carpeta) for c in casos_portada(idioma, args.tema, placa)]
            asyncio.run(fotografiar(args.tema, lista, str(Path(tmp) / 'edge')))
        finally:
            srv.terminate()
            if web:
                web.terminate()


if __name__ == '__main__':
    main()
