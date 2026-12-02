"""Optimiza el Moxon de 2,4 GHz con S11 **y** radiación (el barrido solo con S11 acabó en un dipolo de 2,7 dBi y F/B de 2 dB).

Uso (desde la raíz):
    python herramientas/optimizar_moxon.py [--n 40] [--inicio 10] [--semilla 1] [--paso 0,6] [--etiqueta E]

Cada punto se simula con radiación (GPU, una malla fija). Objetivo a minimizar (dB):
    max(peor S11 en 2400–2483,5 MHz, −15) + 1·max(0, 6 − G_delante) + 0,5·max(0, 15 − F/B)
con G_delante = directividad en +y (θ 90°, φ 90°) + 10·log10(η) y F/B = G_delante − (la misma hacia −y). Se pide pues adaptar, ganar ≥ 6 dBi
hacia delante y un F/B ≥ 15 dB. Se retoma si se corta (`salidas/_barridos/<E>/puntos.jsonl`). Todo simulado, sin medir.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
from antenas import tipos, simulacion, materiales, optimizacion   # noqa: E402

SUSTRATO = 'FR4 JLC 1,6 mm'
F_OBJ = 2441.75e6
BANDA = (2400e6, 2483.5e6)
ESPACIO = {'ancho': ('x', (0.85, 1.1)), 'cola_excitado': ('x', (0.5, 3.0)), 'hueco': ('v', (2.0, 10.0)),
           'cola_reflector': ('x', (0.8, 3.0)), 'ancho_pista': ('v', (1.0, 3.0)), 'z_transformador': ('v', (0.0, 70.0))}


FRONTAL = False     # --frontal: alimentación frontal (reflector aislado, `alimentacion` = 1)
PESO_FB = 0.5


def valor(d, th, ph, t, p):
    return float(d[int(np.argmin(abs(th - t))), int(np.argmin(abs(ph - p)))])


def evaluar(p0, combo, paso):
    p = dict(p0)
    for k, (clase, v) in combo.items():
        p[k] = p0[k]*v if clase == 'x' else v
    S = materiales.SUSTRATOS[SUSTRATO]
    try:
        a = tipos.generar('moxon', p, SUSTRATO)
        r = simulacion.simular(a, S, F_OBJ, nf2ff=True, rango=(0.8, 1.2), paso=paso, f_radiacion=F_OBJ, progreso=lambda m: None)
    except Exception as e:      # noqa: BLE001
        return None, str(e)[:80]
    f, s = np.array(r['f_Hz']), np.abs(np.array(r['s11']))
    m = (f >= BANDA[0]) & (f <= BANDA[1])
    peor = float(20*np.log10(s[m].max()))
    d, th, ph = np.array(r['directividad_dBi_grid']), np.array(r['theta']), np.array(r['phi'])
    eta = float(r['eficiencia_radiacion'])
    ef = 10*math.log10(max(eta, 1e-6))
    delante, detras = (270, 90) if FRONTAL else (90, 270)      # frontal: el haz sale hacia −y (hacia el conector)
    gd, gt = valor(d, th, ph, 90, delante) + ef, valor(d, th, ph, 90, detras) + ef
    res = {'peor_s11_dB': round(peor, 1), 'G_delante_dBi': round(gd, 1), 'FB_dB': round(gd - gt, 1), 'eta': round(eta, 2),
           'G_max_dBi': round(float(r['ganancia_dBi']), 1), 'banda_10dB': [round(x/1e6) if x else None for x in r['banda_Hz']]}
    return res, None


def limpiar_cache():
    """Borra la caché de simulaciones (%TEMP%\\antenas_sim) tras cada punto: cada simulación con diagrama deja decenas de MB y en 373 carpetas
    llenó el disco el 1-12. Solo vale si no hay otra simulación a la vez (el optimizador usa la GPU en exclusiva)."""
    import shutil
    raiz = os.path.join(os.environ.get('TEMP', ''), 'antenas_sim')
    if os.path.isdir(raiz):
        for d in os.listdir(raiz):
            shutil.rmtree(os.path.join(raiz, d), ignore_errors=True)


def objetivo(res):
    return max(res['peor_s11_dB'], -15.0) + 1.0*max(0.0, 6.0 - res['G_delante_dBi']) + PESO_FB*max(0.0, 15.0 - res['FB_dB'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--inicio', type=int, default=10)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--paso', type=float, default=0.6)
    ap.add_argument('--etiqueta', default='OPT_moxon_rad')
    ap.add_argument('--frontal', action='store_true', help='alimentación frontal: reflector aislado y haz hacia −y')
    ap.add_argument('--amplio', action='store_true', help='rangos que salen de los de las pasadas anteriores (colas más cortas, hueco hasta 20 mm, transformador hasta 80 Ω)')
    ap.add_argument('--director', action='store_true', help='añade un director aislado delante del excitado (largo_director, separacion_director)')
    ap.add_argument('--geometria', action='store_true', help='añade ancho_excitado, ancho_reflector, angulo_colas y ancho_boom')
    ap.add_argument('--alrededor', help='ETIQUETA:N, rangos estrechos alrededor de la fila N de una optimización anterior')
    ap.add_argument('--frac', type=float, default=0.15, help='semianchura relativa de los rangos de --alrededor (0,15)')
    ap.add_argument('--peso-fb', type=float, default=0.5, help='peso del F/B que falta hasta 15 dB en el objetivo (0,5)')
    ap.add_argument('--sustrato', default=SUSTRATO, help='nombre del sustrato (p. ej. "PTFE ZYF265D 1,65 mm")')
    a = ap.parse_args()
    global FRONTAL, ESPACIO, PESO_FB, SUSTRATO
    SUSTRATO = a.sustrato
    FRONTAL = a.frontal
    PESO_FB = a.peso_fb
    if FRONTAL:
        ESPACIO = dict(ESPACIO, largo_alimentacion=('v', (10.0, 30.0)))
    if a.amplio:        # el mejor de las pasadas anteriores estaba pegado a cola_excitado ×0,5, cola_reflector ×0,8, hueco 10 y transformador 70
        ESPACIO = dict(ESPACIO, cola_excitado=('x', (0.2, 1.0)), cola_reflector=('x', (0.5, 1.2)), hueco=('v', (6.0, 20.0)),
                       z_transformador=('v', (40.0, 80.0)), ancho_pista=('v', (1.0, 3.5)))
    if a.geometria:     # grados de libertad nuevos: pistas distintas en el excitado y el reflector, colas inclinadas y ancho de la tira de masa
        ESPACIO = dict(ESPACIO, ancho_excitado=('v', (1.0, 3.5)), ancho_reflector=('v', (1.0, 3.5)),
                       angulo_colas=('v', (-20.0, 25.0)), ancho_boom=('v', (4.0, 14.0)), ancho_pista=('v', (1.0, 5.0)))
        if FRONTAL:     # el mejor de la pasada frontal estaba en ancho_pista 3,5 y largo_alimentacion 30 (sus máximos)
            ESPACIO['largo_alimentacion'] = ('v', (10.0, 45.0))
    if a.director:      # barra aislada delante del excitado (solo con la alimentación por detrás, haz hacia +y)
        ESPACIO = dict(ESPACIO, largo_director=('v', (30.0, 60.0)), separacion_director=('v', (6.0, 30.0)))
    if a.alrededor:     # «ETIQUETA:N»: rangos de ±`--frac` alrededor de la fila N de esa optimización (sin salir de los rangos originales)
        et, n = a.alrededor.split(':')
        fila = [json.loads(l) for l in open(os.path.join(RAIZ, 'salidas', '_barridos', et, 'puntos.jsonl'), encoding='utf-8')][int(n)]
        centro = json.loads(fila['clave'])
        ESPACIO = {k: (c, (max(lo, centro[k]*(1 - a.frac)), min(hi, centro[k]*(1 + a.frac)))) if centro.get(k) else (c, (lo, hi))
                   for k, (c, (lo, hi)) in ESPACIO.items()}
    os.environ.setdefault('ANTENAS_GPU', '1')
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, 'puntos.jsonl')
    p0 = tipos.dimensionar('moxon', F_OBJ, {}, SUSTRATO)
    if FRONTAL:
        p0['alimentacion'] = 1
    if a.director:
        p0['director'] = 1
    hechos = [json.loads(l) for l in open(ruta, encoding='utf-8')] if os.path.exists(ruta) else []
    esp = optimizacion.Espacio({k: (c, tuple(l)) for k, (c, l) in ESPACIO.items()})

    def anotar(nombre, combo, u):
        key = json.dumps({k: round(v[1], 4) for k, v in combo.items()}, sort_keys=True)
        for h in hechos:
            if h['clave'] == key:
                return h
        t0 = time.time()
        res, err = evaluar(p0, combo, a.paso)
        limpiar_cache()
        fila = {'n': len(hechos), 'nombre': nombre, 'clave': key, 'u': [float(x) for x in u], 'res': res, 'error': err,
                'y': objetivo(res) if res else 30.0, 't_s': round(time.time() - t0)}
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
