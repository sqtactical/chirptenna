"""Simula con openEMS una antena puesta en una placa ajena (`integrar`) y dice qué parte de la placa la estropea.

Uso: python -m antenas.simular_integrada <trabajo.json>   (proceso aparte; lo lanza `gui/integrar_web.py`)
Trabajo: zip (Gerber original), opciones (las de `integrar.OPCIONES`, con `sitio`), salida (carpeta), precision ('rapida' | 'normal'),
ajustar (bool) y comparar (bool: repite con la masa entera, sin pistas ni cortes, para separar lo que pone la placa).

El modelo: contorno, masa y vías reales. Cada pista ajena deja abierta la ranura que corta en la masa (caso pesimista: la pista real la
puentea un poco por capacidad); si se fundiera con la masa, las ranuras desaparecerían y la comparación con la masa entera no diría nada.
Los planos anchos de otras redes sí cuentan como masa (sus condensadores los unen a ella en RF) y los huecos de menos de 0,4 mm se cierran.
El puerto va en el pie de la antena: la línea se supone de 50 Ω y su pérdida se suma por cálculo.
No están: componentes, batería, caja, pantallas ni cables.
"""
import json
import math
import os
import sys
import traceback

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from . import ajuste, integrar, tipos
from .gerber import _piezas
from .i18n import tr
from .modelo import Antena

PASO = {'rapida': 0.5, 'normal': 0.3}      # 0,3: dos celdas en la ranura de una pista corriente (0,6 mm)
CIERRE, APERTURA = 0.2, 0.15          # semianchura de los huecos que se cierran y de los hilos que se quitan [mm]
ANCHO_PLANO = 2.0                     # cobre de otra red más ancho que esto: plano, cuenta como masa [mm]
RANGO = (0.5, 1.7)                    # de la frecuencia pedida: la primera estimación puede fallar mucho en una placa pequeña
RED_MINIMO = -3.0                     # con peor S11 que esto, una red en π adaptaría en el papel, pero con mucha pérdida y sin banda [dB]
TALLO = 1.0                           # trozo de línea que queda entre el puerto y la zona de la antena [mm]


def _simple(g):
    g = g.buffer(CIERRE, join_style='mitre').buffer(-CIERRE - APERTURA, join_style='mitre').buffer(APERTURA, join_style='mitre').simplify(0.05)
    return unary_union([Polygon(q.exterior, [i for i in q.interiors if Polygon(i).area > 1.0]) for q in _piezas(g) if q.area > 1.0])


def _ralear(puntos, lejos=4.0, cerca=2.0):
    """Quita vías repetidas: a menos de `cerca` mm junto a la antena y de `lejos` en el resto."""
    out = []
    for x, y in sorted(puntos, key=lambda p: abs(p[1])):
        d = cerca if y > -8 else lejos
        if all((x - a)**2 + (y - b)**2 >= d*d for a, b in out):
            out.append((round(x, 3), round(y, 3)))
    return out


def antena(pl, r, ideal=False):
    """`modelo.Antena` en ejes locales (alimentación en 0,0; la masa hacia −y) de un resultado de `integrar.calcular`."""
    o, loc = r['opciones'], r['_vuelta']
    cara, ref = o['cara'], r['_ref']
    cont, zona, rad = loc(pl['contorno']), loc(r['_zona']), loc(r['_radiador'])
    cont = Polygon(cont.exterior, [i for i in cont.interiors if Polygon(i).area > 7])
    if ideal:
        lleno = cont.buffer(-integrar.BORDE, join_style='mitre').difference(zona)
        sup, inf = lleno, lleno
        x0, y0, x1, _ = lleno.bounds
        vias = [(x, y) for x in np.arange(x0 + 1, x1, 5) for y in np.arange(-1, y0 + 1, -5) if lleno.buffer(-0.5).contains(Point(x, y))]
    else:
        # todo el cobre de fuera de la zona, con la línea y la red en π fundidas en la masa
        def masa(c):
            otras = pl['redes'].cobre(c, no=(r['_masa'],))
            anchas = otras.buffer(-ANCHO_PLANO/2).buffer(ANCHO_PLANO/2 + 0.01).intersection(otras)
            return unary_union([r['_final'][c].difference(otras.buffer(0.01)), anchas])
        linea = unary_union([r['_linea'], r['_pad']['forma']] + [q for k in r['_componentes'] for q in k['pads']]).buffer(r['info']['hueco_mm'] + 0.1)
        sup = _simple(loc(unary_union([masa(cara).difference(r['_radiador']), linea])).difference(zona))
        inf = _simple(loc(masa(ref)).difference(zona))
        fuera = {(a['fichero'], a['linea']) for a in r['_taladros_fuera']}
        vias = [loc(Point(a['x'], a['y'])) for a in pl['agujeros'] if a['metal'] and (a['fichero'], a['linea']) not in fuera and pl['redes'].en(a['forma'], cara) == r['_masa']]
        vias = [(p.x, p.y) for p in vias]
    vias = _ralear(vias + [loc(Point(v)).coords[0] for v in r['_vias']])
    pie = rad.intersection(box(-3, -0.5, 3, 1.0))
    pie = min(_piezas(pie), key=lambda q: abs(q.centroid.x)) if not pie.is_empty else rad
    w = max(min(r['info']['ancho_linea_mm'], pie.bounds[2] - pie.bounds[0]), 0.6)
    hueco = box(-w/2 - 0.8, -TALLO - 0.8, w/2 + 0.8, 0.01)
    corto = rad.intersection(box(-1e3, -1e3, 1e3, 0)).difference(box(-w/2 - 0.1, -1e3, w/2 + 0.1, 1e3))
    sup = unary_union([sup.difference(hueco), rad.difference(box(-w/2 - 0.8, -1e3, w/2 + 0.8, -0.001)), box(-w/2, -TALLO, w/2, 0.02), corto])
    # el hueco del puerto es más ancho que el real: una vía que caiga en él quedaría suelta pegada al puerto
    vias = [v for v in vias if sup.buffer(-0.1).contains(Point(v)) and inf.buffer(-0.1).contains(Point(v))]
    p = r['parametros']
    fino = min(float(p.get('ancho_pista', 1.0)), w)
    a = Antena(tipo=o['tipo'], parametros={}, capas={'F.Cu': sup, 'B.Cu': inf}, radiador=rad, contorno=cont,
               puerto={'borde': (0.0, -TALLO), 'direccion': (0, 1), 'inicio_mm': 0.0, 'ancho_linea': w, 'ancho_puerto': w}, zona_libre=zona, vias=vias)
    a.info = {'pista_minima_mm': fino, 'hueco_minimo_mm': 1.0}     # la malla la fija PASO, no esto
    return a


def _simular(pl, r, f, paso, progreso, ideal=False):
    from . import simulacion
    return simulacion.simular(antena(pl, r, ideal), r['_sustrato'], f, 'normal', nf2ff=True, progreso=progreso, rango=RANGO, paso=paso)


def ajustar(pl, opciones, paso, progreso, max_sim=4, tolerancia=0.01):
    """Secante sobre la medida principal de la antena hasta que resuene en la frecuencia pedida. Devuelve (calcular, simular, historial)."""
    o = dict(opciones)
    f = o['f_MHz']*1e6
    medida = tipos.CATALOGO[o['tipo']].escala
    hist, mejor, borde = [], None, []
    for k in range(max_sim):
        r = integrar.calcular(pl, o)
        if '_final' not in r:
            progreso(tr('Con esa medida la antena ya no cabe: se deja la anterior.'))
            break
        x = r['parametros'][medida]
        progreso(tr('Simulación {0}: {1} = {2:.2f} mm', k + 1, medida, x))
        s = _simular(pl, r, f, paso, progreso)
        fr = s['f_resonancia_Hz']
        borde.append(bool(s.get('en_borde')))
        hist.append({'medida': round(x, 3), 'f_MHz': round(fr/1e6, 1), 's11_dB': round(float(np.interp(f, s['f_Hz'], 20*np.log10(np.abs(s['s11']) + 1e-9))), 1)})
        progreso(tr('Resuena en {0:.0f} MHz', fr/1e6))
        if mejor is None or abs(fr - f) < abs(mejor[1]['f_resonancia_Hz'] - f):
            mejor = (r, s)
        if abs(fr/f - 1) < tolerancia:
            break
        # la antena entera no escala con su medida (parte es fija): con dos puntos se usa la pendiente medida
        pend = -1.0
        if len(hist) > 1 and not any(borde[-2:]) and abs(math.log(hist[-1]['medida']/hist[-2]['medida'])) > 1e-3:
            pend = math.log(hist[-1]['f_MHz']/hist[-2]['f_MHz'])/math.log(hist[-1]['medida']/hist[-2]['medida'])
            pend = min(max(pend, -1.5), -0.3)
        nuevo = x*min(max((f/fr)**(1/pend), 0.7), 1.3)
        o = dict(o, parametros=dict(o.get('parametros') or {}, **{medida: round(nuevo, 3)}))
    return mejor[0], mejor[1], hist


def _db(s):
    return 20*np.log10(np.abs(s) + 1e-9)


def _red(s, f):
    """Valores de la red en π que mejor adaptan la Z simulada, y su S11."""
    z = np.interp(f, s['f_Hz'], s['zin'].real) + 1j*np.interp(f, s['f_Hz'], s['zin'].imag)
    if z.real <= 0.5:
        return None
    sols = ajuste.redes_l(z, f)
    if not sols:
        return None
    m = sols[0]
    return {'posicion': m['posicion'], 'serie': ajuste.texto_componente(*m['serie']) if m['serie'][0] != '0 Ω' else '0 Ω',
            'derivacion': ajuste.texto_componente(*m['derivacion']), 's11_dB': m['s11_dB']}


def diagnostico(r, s, ideal=None, ajustada=False):
    """Problemas que solo se ven simulando, con su solución. Mismo formato que `integrar.calcular`."""
    o, out = r['opciones'], []

    def di(nivel, codigo, titulo, detalle, solucion=''):
        out.append({'nivel': nivel, 'codigo': codigo, 'titulo': titulo, 'detalle': detalle, 'solucion': solucion, 'donde': None})
    f, bw = o['f_MHz']*1e6, o['bw_MHz']*1e6
    fr, eta = s['f_resonancia_Hz'], s['eficiencia_radiacion']
    en = (s['f_Hz'] >= f - bw/2) & (s['f_Hz'] <= f + bw/2)
    peor = float(_db(s['s11'])[en].max()) if en.any() else float(np.interp(f, s['f_Hz'], _db(s['s11'])))
    medida = tipos.CATALOGO[o['tipo']].escala
    if abs(fr/f - 1) > 0.02:
        di('aviso', 'sim_frecuencia', tr('Resuena fuera de su sitio'), tr('Sale en {0:.0f} MHz y hace falta en {1:.0f} MHz.', fr/1e6, f/1e6),
           (tr('Está baja: acorta la antena ({0}).', medida) if fr < f else tr('Está alta: alarga la antena ({0}).', medida)) + ' ' + (tr('El ajuste no ha podido llegar: la antena que hace falta no cabe aquí. Agranda la placa, busca otro borde o cambia de antena.') if ajustada
                                                                                                                 else tr('Marca «Ajustar la medida» para que lo haga el programa.')))
    if peor > -10:
        di('aviso' if peor < -6 else 'grave', 'sim_s11', tr('No adapta en toda la banda'), tr('El peor S11 de la banda es {0:.1f} dB (se busca −10 dB o menos).', peor),
           tr('Usa los valores de la red en π calculados, o cambia la separación de la toma en la F invertida.') if peor < RED_MINIMO else
           tr('Está demasiado lejos para corregirlo con una red en π: primero hay que llevar la antena a su frecuencia.'))
    if eta < 0.5:
        di('aviso' if eta > 0.25 else 'grave', 'sim_eficiencia', tr('Poca eficiencia'), tr('Solo radia el {0:.0f} % de la potencia que entra en la antena.', 100*eta),
           tr('Dale más zona libre, ponla en una esquina o un extremo de la placa y alarga la masa.'))
    if ideal is not None:
        d_f, d_eta = fr/ideal['f_resonancia_Hz'] - 1, 10*math.log10(max(eta, 1e-3)/max(ideal['eficiencia_radiacion'], 1e-3))
        if abs(d_f) > 0.02 or d_eta < -1:
            di('aviso', 'sim_placa', tr('Tu placa cambia la antena'),
               tr('Con la masa entera, sin pistas que la corten, resonaría en {0:.0f} MHz ({1:+.1f} %) y con {2:.1f} dB de diferencia en eficiencia.', ideal['f_resonancia_Hz']/1e6, -100*d_f, -d_eta),
               tr('La causa está en la masa: revisa los avisos de pistas que la cortan, cobre suelto y falta de vías, empezando por lo más cercano a la antena.'))
        else:
            di('ok', 'sim_placa', tr('Tu masa no es el problema'), tr('Con una masa entera la antena saldría casi igual ({0:+.1f} % en frecuencia, {1:+.1f} dB en eficiencia).', -100*d_f + 0.0, -d_eta + 0.0),
               tr('Si algo no va bien, está en la antena o en el tamaño de la placa, no en las pistas.'))
    return out, peor


def main():
    os.environ.setdefault('ANTENAS_BORRAR_SIM', '1')     # los campos de cada simulación ocupan 0,3–1 GB y aquí no se reutilizan
    trabajo = json.load(open(sys.argv[1], encoding='utf-8-sig'))
    salida = os.path.abspath(trabajo['salida'])          # openEMS cambia el directorio de trabajo

    def progreso(m):
        print(f'PROGRESO {m}', flush=True)
    try:
        with open(trabajo['zip'], 'rb') as fh:
            pl = integrar.cargar(fh.read())
        o = dict(trabajo['opciones'])
        r = integrar.calcular(pl, o)
        if '_final' not in r:
            raise ValueError(tr('Falta elegir el pin de RF o la antena no cabe: no hay nada que simular.'))
        o['sitio'] = r['sitio']
        f = o['f_MHz']*1e6
        paso = min(PASO[trabajo.get('precision', 'normal')], float(r['parametros'].get('ancho_pista', 1.0))/2)
        paso = max(paso, 0.25)
        if trabajo.get('ajustar'):
            r, s, hist = ajustar(pl, o, paso, progreso)
        else:
            s, hist = _simular(pl, r, f, paso, progreso), []
        ideal = None
        if trabajo.get('comparar'):
            progreso(tr('Simulando la misma antena con la masa entera, para comparar…'))
            ideal = _simular(pl, r, f, paso, progreso, ideal=True)
        diag, peor = diagnostico(r, s, ideal, bool(hist))
        flo, fhi = s['banda_Hz']
        avisos = list(s['avisos'])
        if paso > 0.35:
            avisos.append(tr('Con la malla rápida puede no verse el efecto de las ranuras finas de la masa.'))
        medida = tipos.CATALOGO[o['tipo']].escala
        paso_f = max(1, len(s['f_Hz'])//300)
        res = {'ok': True, 'f_MHz': round(s['f_resonancia_Hz']/1e6, 1), 'banda_MHz': None if flo is None else [round(flo/1e6, 1), round(fhi/1e6, 1)],
               'peor_banda_dB': round(peor, 1), 'eficiencia_pct': round(100*s['eficiencia_radiacion'], 1), 'ganancia_dBi': round(s['ganancia_dBi'] - r['info'].get('perdida_dB', 0), 1),
               'perdida_linea_dB': r['info'].get('perdida_dB'), 'red': _red(s, f) if -15 < peor < RED_MINIMO else None, 'historial': hist, 'diagnostico': diag, 'avisos': avisos,
               'parametros': {medida: r['parametros'][medida]}, 'celdas': s['celdas'], 'paso_mm': round(paso, 3),
               'curva': {'f_MHz': [round(v/1e6, 1) for v in s['f_Hz'][::paso_f]], 's11_dB': [round(float(v), 2) for v in _db(s['s11'])[::paso_f]]}}
        if ideal is not None:
            res['ideal'] = {'f_MHz': round(ideal['f_resonancia_Hz']/1e6, 1), 'eficiencia_pct': round(100*ideal['eficiencia_radiacion'], 1),
                            's11_dB': [round(float(v), 2) for v in _db(ideal['s11'])[::paso_f]]}
        from . import biblioteca
        biblioteca.escribir_s1p(os.path.join(salida, 's11_simulado.s1p'), s['f_Hz'], s['s11'], 'Chirptenna · antena integrada')
    except Exception as ex:
        res = {'ok': False, 'error': str(ex), 'traza': traceback.format_exc()}
        progreso(f'ERROR {ex}')
    with open(os.path.join(salida, 'resultado.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=float)
    progreso('FIN')


if __name__ == '__main__':
    main()
