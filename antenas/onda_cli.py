"""Calcula la animación de la onda de una simulación ya hecha, en un proceso aparte.

Uso: python -m antenas.onda_cli <carpeta_de_la_simulación>
La carpeta tiene trabajo.json, resultado.json y datos.npz (los de `simular_cli`). Repite la simulación del diseño ya
ajustado guardando el campo, escribe `onda.html` en la carpeta y borra los volcados. Las líneas «PROGRESO» son para el usuario.
"""
import json
import os
import shutil
import sys
import traceback


def progreso(msg):
    print(f'PROGRESO {msg}', flush=True)


def _anillos(geom):
    return [[list(q) for q in g.exterior.coords] for g in getattr(geom, 'geoms', [geom]) if not g.is_empty]


def calcular(carpeta, progreso=progreso):
    from antenas import onda, simulacion, tipos
    from antenas.i18n import tr
    with open(os.path.join(carpeta, 'trabajo.json'), encoding='utf-8-sig') as fh:
        trabajo = json.load(fh)
    with open(os.path.join(carpeta, 'resultado.json'), encoding='utf-8-sig') as fh:
        r = json.load(fh)
    if not r.get('ok') or r.get('motor') == 'matlab':
        raise ValueError(tr('La onda solo se puede calcular de una simulación de openEMS terminada.'))
    sus = tipos.sustrato(trabajo['sustrato'])
    f = float(trabajo['f_obj_Hz'])
    q = {k: v for k, v in r['parametros'].items() if not str(k).startswith('_')}
    p = tipos.CATALOGO[trabajo['clave']].defectos()
    p.update(q)
    a = tipos.generar(trabajo['clave'], p, trabajo['sustrato'])
    caja = trabajo.get('carcasa')
    if caja:
        from antenas import carcasa
        simulacion.ENTORNO_FIJO = lambda ant, h, fc: carcasa.bloques(ant, h, caja, fc)
    multi = int(p.get('multibanda', 0) or 0) == 1
    progreso(tr('Se repite la simulación guardando el campo…'))
    s = simulacion.simular(a, sus, f, r.get('precision', 'normal'), nf2ff=False, progreso=progreso, rango=(0.45, 3.8) if multi else (0.6, 1.4),
                           paso=r.get('paso_malla_mm'), malla=r.get('malla', 'uniforme'), onda_f=f)
    try:
        cobre = [(z, _anillos(a.cobre(c))) for z, c in ((0.0, 'B.Cu'), (sus.h, 'F.Cu')) if a.cobre(c) is not None]
        if a.reflector:
            cobre.append((-a.reflector['separacion_mm'], _anillos(a.reflector['contorno'])))
        datos = onda.componer(s['ruta'], s['onda'], [list(x) for x in a.contorno.exterior.coords], cobre, r.get('direccion_max'),
                              sus.h, progreso)
        ruta = os.path.join(carpeta, 'onda.html')
        with open(ruta, 'w', encoding='utf-8') as fh:
            fh.write(onda.pagina(datos))
    finally:
        shutil.rmtree(s['ruta'], ignore_errors=True)        # los volcados pesan cientos de MB y no se reutilizan
    return ruta


if __name__ == '__main__':
    try:
        calcular(os.path.abspath(sys.argv[1]))           # openEMS cambia el directorio de trabajo
    except Exception as ex:
        traceback.print_exc()
        progreso(f'ERROR {ex}')
        sys.exit(1)
