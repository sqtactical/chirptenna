"""Optimiza la J-pole de Koch de 2,4 GHz (ancho de pista, hueco entre brazos, posición de la toma, largo del radiador y del adaptador).

Uso (desde la raíz):
    python herramientas/optimizar_jpole_koch.py [--n 40] [--inicio 10] [--semilla 1] [--cable 80] [--etiqueta E] [--solo-base]

Cada punto se simula en tres casos (GPU) con la malla fijada: A) sin cable, malla 0,4 mm; B) con un hilo metálico de `--cable` mm pegado al brazo de
malla y saliendo de la placa (el coaxial de medida: la antena no tiene masa); C) sin cable, malla 0,55 mm (el resultado de esta antena depende de la malla).
Objetivo (a minimizar): 0,5·media + 0,5·máx de «peor S11 (dB) en 2400–2483,5 MHz» de los tres casos. Optimización bayesiana (`antenas/optimizacion.py`);
se retoma si se corta (`salidas/_barridos/<E>/puntos.jsonl`). Todo simulado, sin medir.
"""
import os
import sys
import json
import copy
import time
import argparse

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
from antenas import tipos, simulacion, materiales, optimizacion   # noqa: E402

SUSTRATO = 'FR4 JLC 1,6 mm'
BANDA = (2400e6, 2483.5e6)
F_OBJ = 2441.75e6
ESPACIO = {'ancho_pista': ('v', (0.8, 2.0)), 'hueco': ('v', (0.8, 3.0)), 'toma': ('v', (0.08, 0.45)),
           'largo_radiador': ('x', (0.9, 1.1)), 'factor_adaptador': ('v', (0.9, 1.15))}


AMPLIO = {'ancho_pista': ('v', (0.8, 4.0)), 'hueco': ('v', (0.6, 4.0)), 'toma': ('v', (0.08, 0.75)),
          'largo_radiador': ('x', (0.8, 1.25)), 'factor_adaptador': ('v', (0.8, 1.4))}
MEJOR_PREVIO = {'ancho_pista': 2.0, 'hueco': 1.1847, 'toma': 0.4183, 'largo_radiador': 1.0442, 'factor_adaptador': 1.0875}


# Tercera tanda: entorno del mejor, más la iteración y el ángulo del Koch, y cuatro casos de malla/cable (más exigente).
FINO = {'ancho_pista': ('v', (1.6, 2.6)), 'hueco': ('v', (0.9, 2.0)), 'toma': ('v', (0.34, 0.5)),
        'largo_radiador': ('x', (0.95, 1.12)), 'factor_adaptador': ('v', (0.98, 1.2)),
        'iteracion': ('v', [1, 2, 3]), 'angulo': ('v', (45.0, 75.0))}
MEJOR_FINO = dict(MEJOR_PREVIO, iteracion=2, angulo=60.0)
CASOS = (('A', 0.4, 0), ('B', 0.4, 1), ('C', 0.55, 0))
CASOS_FINO = (('A', 0.4, 0), ('B', 0.4, 1), ('C', 0.7, 0), ('D', 0.3, 1))


def base():
    ficha = json.load(open(os.path.join(RAIZ, 'salidas', 'pedido_2G4', 'jpole_koch_2G4', 'ficha.json'), encoding='utf-8-sig'))
    return ficha['clave'], ficha['parametros']


def parametros(p0, combo):
    p = dict(p0)
    for k, (clase, v) in combo.items():
        p[k] = p0[k]*v if clase == 'x' else v
    return p


def peor_s11(r):
    f, s = np.array(r['f_Hz']), np.abs(np.array(r['s11']))
    m = (f >= BANDA[0]) & (f <= BANDA[1])
    return float(20*np.log10(s[m].max()))


def evaluar(clave, p, cable_mm):
    """{caso: peor S11 en la banda (dB)} para una combinación de parámetros; None si la geometría no se puede generar."""
    S = materiales.SUSTRATOS[SUSTRATO]
    try:
        a0 = tipos.generar(clave, p, SUSTRATO)
    except Exception as e:      # noqa: BLE001
        return None, str(e)[:80]
    res = {}
    for caso, paso, cable in ((c, s_, cable_mm*k) for c, s_, k in CASOS):
        a = copy.deepcopy(a0)
        if cable:
            xm, ym = a.puerto['pads'][0]
            w = p['ancho_pista']
            a.entorno = [{'nombre': 'cable', 'tipo': 'metal', 'caja': (xm - w/2, ym - cable, 1.5, xm + w/2, ym, 2.5), 'er': 1.0, 'tand': 0.0}]
        try:
            r = simulacion.simular(a, S, F_OBJ, nf2ff=False, rango=(0.7, 1.3), paso=paso, progreso=lambda m: None)
        except Exception as e:  # noqa: BLE001
            return None, str(e)[:80]
        res[caso] = round(peor_s11(r), 2)
    return res, None


def objetivo(res):
    v = list(res.values())
    return 0.5*float(np.mean(v)) + 0.5*float(np.max(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--inicio', type=int, default=10)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--cable', type=float, default=80.0)
    ap.add_argument('--etiqueta', default='OPT_jpole_koch')
    ap.add_argument('--solo-base', action='store_true')
    ap.add_argument('--fino', action='store_true', help='añade iteración y ángulo; cuatro casos (mallas 0,3/0,4/0,7)')
    ap.add_argument('--amplio', action='store_true', help='rangos ampliados (ancho hasta 4 mm, toma hasta 0,75…)')
    a = ap.parse_args()
    ap_fino = a.fino
    global ESPACIO, CASOS
    if a.amplio:
        ESPACIO = AMPLIO
    if ap_fino:
        ESPACIO, CASOS = FINO, CASOS_FINO
    os.environ.setdefault('ANTENAS_GPU', '1')
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, 'puntos.jsonl')
    clave, p0 = base()
    hechos = [json.loads(l) for l in open(ruta, encoding='utf-8')] if os.path.exists(ruta) else []
    esp = optimizacion.Espacio({k: (c, l if isinstance(l, list) else tuple(l)) for k, (c, l) in ESPACIO.items()})

    def anotar(nombre, combo, u):
        key = json.dumps({k: v[1] for k, v in combo.items()}, sort_keys=True)
        for h in hechos:
            if h['clave'] == key:
                return h
        t0 = time.time()
        res, err = evaluar(clave, parametros(p0, combo), a.cable)
        fila = {'n': len(hechos), 'nombre': nombre, 'clave': key, 'u': [float(x) for x in u], 'casos': res, 'error': err,
                'y': objetivo(res) if res else 10.0, 't_s': round(time.time() - t0)}
        hechos.append(fila)
        with open(ruta, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(fila, ensure_ascii=False) + '\n')
        print(f"{fila['n']:3d} y={fila['y']:6.2f} {fila['casos']} {key}", flush=True)
        return fila

    if ap_fino:
        mf = {k: ('x' if k == 'largo_radiador' else 'v', v) for k, v in MEJOR_FINO.items()}
        anotar('previo', mf, esp.codificar(mf))
    base_combo = {k: (c, 1.0 if c == 'x' else p0[k]) for k, (c, _) in ESPACIO.items()}
    anotar('base', base_combo, esp.codificar(base_combo))
    if a.amplio:
        anotar('previo', {k: ('x' if k == 'largo_radiador' else 'v', v) for k, v in MEJOR_PREVIO.items()},
               esp.codificar({k: ('x' if k == 'largo_radiador' else 'v', v) for k, v in MEJOR_PREVIO.items()}))
    if a.solo_base:
        return
    for u in optimizacion.diseno_inicial(a.inicio, esp.dimension, semilla=a.semilla):
        anotar('inicial', esp.decodificar(u), u)
    while len(hechos) < a.n:
        X = np.array([h['u'] for h in hechos])
        y = np.array([h['y'] for h in hechos])
        vistos = {h['clave'] for h in hechos}
        for u in optimizacion.proponer(X, y, semilla=a.semilla):
            combo = esp.decodificar(u)
            if json.dumps({k: v[1] for k, v in combo.items()}, sort_keys=True) not in vistos:
                anotar('bayes', combo, u)
                break
    mejor = min(hechos, key=lambda h: h['y'])
    print('MEJOR', json.dumps(mejor, ensure_ascii=False))
    json.dump({'mejor': mejor, 'n': len(hechos)}, open(os.path.join(carpeta, 'resumen.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
