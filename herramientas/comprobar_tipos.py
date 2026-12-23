"""Comprobación rápida de todos los tipos de antena (sin simular): para antes de cada release o PR.

Para cada tipo del catálogo y cada banda: dimensiona, genera, comprueba las reglas de fabricación y exporta
(placa KiCad, Gerber, DXF) con el DRC de KiCad. Escribe un resumen en la carpeta de salida.

Uso (desde la raíz):  python herramientas/comprobar_tipos.py [carpeta_salida] [--bandas 866.5,2441.75] [--solo tipo1,tipo2]
                      [--sustrato 'PTFE ZYF265D 1,52 mm'] [--parte 1/4]
Para acabar antes, lanzar a la vez --parte 1/4 … 4/4, cada una con su carpeta de salida.
Sale con código 1 si algún tipo falla al generar o exportar, o tiene errores de DRC o de reglas.
"""
import os
import sys
import json
import time
import argparse
import traceback

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from antenas import tipos, exportar, fabricacion, __version__   # noqa: E402

# Opciones que cambian la geometría de forma notable: se generan y exportan además de los valores por defecto
VARIANTES = [('monopolo_recto', {'conector': 3}), ('ifa', {'conector': 3, 'ajuste': 1, 'red_pi': 1}), ('dipolo_bowtie', {'forma': 3}), ('dipolo_bowtie', {'forma': 3, 'alimentacion': 1}), ('monopolo_sierpinski', {'multibanda': 1}), ('jpole', {'multibanda': 1}), ('ifa', {'multibanda': 1}), ('dipolo_bowtie', {'forma': 2}), ('dipolo_bowtie', {'forma': 2, 'alimentacion': 1}),
             ('panel_dipolos', {'tamano': 1, 'elemento': 1}), ('panel_dipolos', {'tamano': 1, 'elemento': 2}),
             ('panel_dipolos', {'tamano': 2, 'elemento': 2}), ('panel_dipolos', {'tamano': 4, 'elemento': 2}),
             ('colineal_dipolos', {'modular': 1, 'elementos': 4}), ('colineal_dipolos', {'modular': 1, 'elementos': 2}),
             ('superdirectiva', {'carga_X': -20}), ('superdirectiva', {'carga_X': 0}), ('superdirectiva', {'componentes': 1}),
             ('yagi_supergain', {'carga_X': 15}), ('yagi_supergain', {'parasitos': 1}), ('huygens_planar', {'carga_X': 0}), ('huygens_planar', {'carga_X': 20}),
             ('huygens_planar', {'conexion': 1}), ('bucles_superdirectivos', {'carga_X': 15}), ('array_superdirectivo', {'desfase': 150}), ('array_superdirectivo', {'desfase': 300}),
            ('array_superdirectivo', {'elementos': 3}), ('array_superdirectivo', {'elementos': 4}),
            ('array_superdirectivo', {'elementos': 4, 'columnas': 2, 'espejo': 0}), ('array_superdirectivo', {'elementos': 4, 'columnas': 2, 'espejo': 1}), ('array_superdirectivo', {'elementos': 4, 'columnas': 2, 'espejo': 2}),
            ('array_superdirectivo', {'desfase': 0, 'separacion': 55, 'reflector': 1}), ('array_superdirectivo', {'elementos': 3, 'desfase': 0, 'separacion': 55, 'reflector': 1})]
# Antenas integradas en una placa (F3.1): (tipo, frecuencia en MHz, opciones). Cada una solo en su banda, con la placa que le cabe
INTEGRADAS = [('ifa', 2441.75, {'integrada': 1, 'placa_x': 30, 'placa_y': 50}),
              ('monopolo_meandro', 2441.75, {'integrada': 1, 'placa_x': 30, 'placa_y': 50}),
              ('monopolo_meandro', 866.5, {'integrada': 1, 'placa_x': 40, 'placa_y': 95}),
              ('ifa', 866.5, {'integrada': 1, 'placa_x': 80, 'placa_y': 120, 'posicion': 1})]   # a 868 MHz la IFA no cabe en 40 × 80


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('salida', nargs='?', default=os.path.join(RAIZ, 'salidas', '_comprobar_tipos'))
    ap.add_argument('--bandas', default='866.5,2441.75', help='frecuencias en MHz, separadas por comas')
    ap.add_argument('--solo', default='', help='tipos a comprobar, separados por comas (por defecto, todos)')
    ap.add_argument('--sustrato', default=None, help='nombre del sustrato (por defecto, el de cada tipo)')
    ap.add_argument('--parte', default='1/1', help='i/n: solo uno de cada n tipos, para repartirlos entre procesos')
    a = ap.parse_args()
    parte, partes = (int(x) for x in a.parte.split('/'))
    bandas = [float(x) for x in a.bandas.split(',') if x]
    claves = [c for c in tipos.CATALOGO if not a.solo or c in a.solo.split(',')][parte - 1::partes]
    casos = ([(c, {}, None) for c in claves] + [(c, x, None) for c, x in VARIANTES if c in claves]
             + [(c, x, f) for c, f, x in INTEGRADAS if c in claves and f in bandas])
    resumen, fallos = [], 0
    otro = [a.sustrato] if a.sustrato else []
    print(f'Chirptenna {__version__}: {len(casos)} casos × {len(bandas)} bandas -> {a.salida}')
    for clave, extra, solo_f in casos:
        for f in bandas:
            if solo_f is not None and f != solo_f:
                continue
            t0 = time.time()
            fila = {'tipo': clave, 'f_MHz': f, 'variante': extra}
            try:
                p = tipos.dimensionar(clave, f*1e6, dict(extra), *otro)
                p.pop('_aviso', None)
                ant = tipos.generar(clave, p, *otro)
                errores_fab = [m for n, m in fabricacion.comprobar(ant) if n == 'error']
                nombre = f'{clave}{"".join(f"_{k}{v}" for k, v in extra.items())}_{f:g}MHz'
                r = exportar.exportar_todo(ant, os.path.join(a.salida, nombre), nombre)
                fila.update(placa_mm=ant.info.get('placa_mm'), drc=r['drc'], fabricacion=errores_fab,
                            logo_mm=r['serigrafia']['logo_mm'], ok=not r['drc'] and not errores_fab)
            except Exception as ex:
                fila.update(ok=False, error=f'{type(ex).__name__}: {ex}', traza=traceback.format_exc())
            fila['s'] = round(time.time() - t0, 1)
            fallos += not fila['ok']
            resumen.append(fila)
            estado = 'OK ' if fila['ok'] else 'MAL'
            detalle = fila.get('error') or '; '.join([f'{t}: {d}' for t, _, d in fila.get('drc', [])][:2] +
                                                    fila.get('fabricacion', [])[:2])
            print(f"  {estado} {clave:22s} {f:8g} MHz  placa {fila.get('placa_mm')}  logo {fila.get('logo_mm')}  "
                  f"{fila['s']:5.1f} s  {detalle}")
    # Guía de la interfaz (galería, básicos y ayudas): cada tipo y parámetro tiene que estar documentado
    from antenas import guia
    for e in guia.comprobar():
        print(f'  MAL guía: {e}')
        fallos += 1
    # Idiomas de la interfaz: ningún texto sin traducir (herramientas/i18n.py)
    import i18n as herr_i18n
    textos_i18n = herr_i18n.extraer()
    for c in herr_i18n.codigos():
        for t in herr_i18n.faltan(c, textos_i18n):
            print(f'  MAL idioma {c}: sin traducir: {t[:90]}')
            fallos += 1
    os.makedirs(a.salida, exist_ok=True)
    with open(os.path.join(a.salida, 'resumen.json'), 'w', encoding='utf-8') as fh:
        json.dump({'version': __version__, 'fallos': fallos, 'casos': resumen}, fh, indent=2, ensure_ascii=False,
                  default=str)
    print(f'{len(resumen) - fallos}/{len(resumen)} bien')
    sys.exit(1 if fallos else 0)


if __name__ == '__main__':
    main()
