"""Optimiza el parche de polarización circular de doble alimentación (`parche_cp`) a 2,4 GHz, con S11 y razón axial.

Uso (desde la raíz):
    python herramientas/optimizar_parche_cp.py [--n 80] [--inicio 20] [--semilla 1] [--paso 0,5] [--frecuencia 2441,75]
        [--alrededor ETIQUETA:N --frac 0,15] [--etiqueta E]

Cada punto se simula con radiación (GPU, malla fija). Objetivo a minimizar:
    max(S11 en la frecuencia central, −20) + 1·max(0, AR − 3) + 8·max(0, 0,5 − η)
con AR = razón axial en el eje (θ = 0°, `ar_dB_theta0`), η = eficiencia de radiación. Un parche en FR4 tiene unos 36 MHz de banda, así que
el S11 se mide en el centro, no en toda la ISM; se guardan también el peor S11 en la banda y la banda a −10 dB. Se retoma si se corta
(`salidas/_barridos/<E>/puntos.jsonl`). Todo simulado, sin medir.
"""
import argparse
import json
import math
import os
import shutil
import sys
import time

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
from antenas import tipos, simulacion, materiales, optimizacion   # noqa: E402

SUSTRATO = 'FR4 JLC 1,6 mm'
BANDA = (2400e6, 2483.5e6)
F_OBJ = 2441.75e6
ESPACIO = {'lado': ('x', (0.9, 1.1)), 'z_ramas': ('v', (60.0, 140.0)), 'muesca': ('v', (3.0, 12.0)), 'hueco_muesca': ('v', (0.3, 2.0)),
           'separacion_te': ('v', (2.0, 14.0)), 'factor_meandro': ('v', (0.5, 1.8)), 'largo_alimentacion': ('v', (6.0, 30.0))}


def limpiar_cache():
    raiz = os.path.join(os.environ.get('TEMP', ''), 'antenas_sim')
    if os.path.isdir(raiz):
        for d in os.listdir(raiz):
            shutil.rmtree(os.path.join(raiz, d), ignore_errors=True)


def evaluar(p0, combo, paso, f_obj):
    p = dict(p0)
    for k, (clase, v) in combo.items():
        p[k] = p0[k]*v if clase == 'x' else v
    S = materiales.SUSTRATOS[SUSTRATO]
    try:
        a = tipos.generar('parche_cp', p, SUSTRATO)
        r = simulacion.simular(a, S, f_obj, nf2ff=True, rango=(0.85, 1.15), paso=paso, f_radiacion=f_obj, progreso=lambda m: None)
    except Exception as e:      # noqa: BLE001
        return None, str(e)[:80]
    f, s = np.array(r['f_Hz']), np.abs(np.array(r['s11']))
    m = (f >= BANDA[0]) & (f <= BANDA[1])
    centro = float(20*np.log10(s[int(np.argmin(abs(f - f_obj)))]))
    res = {'s11_centro_dB': round(centro, 1), 'peor_banda_dB': round(float(20*np.log10(s[m].max())), 1),
           'AR_dB': round(float(r.get('ar_dB_theta0', 99.0)), 1), 'pol': r.get('pol_theta0'), 'eta': round(float(r['eficiencia_radiacion']), 2),
           'G_dBi': round(float(r['ganancia_dBi']), 1), 'f_min_MHz': round(float(f[int(np.argmin(s))]/1e6)),
           'banda_10dB': [round(x/1e6) if x else None for x in r['banda_Hz']]}
    return res, None


def objetivo(res):
    return max(res['s11_centro_dB'], -20.0) + 1.0*max(0.0, res['AR_dB'] - 3.0) + 8.0*max(0.0, 0.5 - res['eta'])


def main():
    global ESPACIO, SUSTRATO
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=80)
    ap.add_argument('--inicio', type=int, default=20)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--paso', type=float, default=0.5)
    ap.add_argument('--frecuencia', type=float, default=2441.75, help='MHz')
    ap.add_argument('--alrededor', help='ETIQUETA:N, rangos estrechos alrededor de la fila N de una optimización anterior')
    ap.add_argument('--frac', type=float, default=0.15)
    ap.add_argument('--etiqueta', default='OPT_parche_cp')
    ap.add_argument('--sustrato', default=SUSTRATO, help='nombre del sustrato (p. ej. "PTFE ZYF265D 1,65 mm")')
    a = ap.parse_args()
    SUSTRATO = a.sustrato
    if SUSTRATO != 'FR4 JLC 1,6 mm':        # el tamaño de partida sale de una calibración de otro sustrato: rango del lado más ancho
        ESPACIO = dict(ESPACIO, lado=('x', (0.8, 1.2)))
    f_obj = a.frecuencia*1e6
    os.environ.setdefault('ANTENAS_GPU', '1')
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, 'puntos.jsonl')
    p0 = tipos.dimensionar('parche_cp', f_obj, {}, SUSTRATO)
    if a.alrededor:
        et, n = a.alrededor.split(':')
        fila = [json.loads(l) for l in open(os.path.join(RAIZ, 'salidas', '_barridos', et, 'puntos.jsonl'), encoding='utf-8')][int(n)]
        centro = json.loads(fila['clave'])
        ESPACIO = {k: (c, (max(lo, centro[k]*(1 - a.frac)), min(hi, centro[k]*(1 + a.frac)))) if centro.get(k) else (c, (lo, hi))
                   for k, (c, (lo, hi)) in ESPACIO.items()}
    hechos = [json.loads(l) for l in open(ruta, encoding='utf-8')] if os.path.exists(ruta) else []
    esp = optimizacion.Espacio({k: (c, tuple(l)) for k, (c, l) in ESPACIO.items()})

    def anotar(nombre, combo, u):
        key = json.dumps({k: round(v[1], 4) for k, v in combo.items()}, sort_keys=True)
        for h in hechos:
            if h['clave'] == key:
                return h
        t0 = time.time()
        res, err = evaluar(p0, combo, a.paso, f_obj)
        limpiar_cache()
        fila = {'n': len(hechos), 'nombre': nombre, 'clave': key, 'u': [float(x) for x in u], 'res': res, 'error': err,
                'y': objetivo(res) if res else 40.0, 't_s': round(time.time() - t0)}
        hechos.append(fila)
        with open(ruta, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(fila, ensure_ascii=False) + '\n')
        print(f"{fila['n']:3d} y={fila['y']:6.2f} {res} {key}", flush=True)
        return fila

    for u in optimizacion.diseno_inicial(a.inicio, esp.dimension, semilla=a.semilla):
        anotar('inicial', esp.decodificar(u), u)
    while len(hechos) < a.n:
        X, y = np.array([h['u'] for h in hechos]), np.array([h['y'] for h in hechos])
        vistos = {h['clave'] for h in hechos}
        for u in optimizacion.proponer(X, y, semilla=a.semilla):
            combo = esp.decodificar(u)
            if json.dumps({k: round(v[1], 4) for k, v in combo.items()}, sort_keys=True) not in vistos:
                anotar('bayes', combo, u)
                break
    mejor = min(hechos, key=lambda h: h['y'])
    print('MEJOR', json.dumps(mejor, ensure_ascii=False))
    json.dump({'mejor': mejor, 'n': len(hechos)}, open(os.path.join(carpeta, 'resumen.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
