"""Centra la réplica de la SIW de Maged et al. (PIER Letters 77, 2018) a 5 GHz: εr 10,2, tanδ 0,0022, 0,63 mm (ver `replica_siw_cubesat.py`).

Uso: python herramientas/optimizar_siw_replica.py [--n 40] [--inicio 10] [--semilla 1] [--paso 0,3] [--etiqueta OPT_siw_replica]
Varía largo_ranura, desplazamiento, separación entre ranuras consecutivas y ancho de la guía; el resto son las medidas del artículo. Objetivo (minimizar):
    max(S11 a 5 GHz, −20 dB) + 10·max(0, 0,5 − η) + 0,3·|f_min − 5 GHz| / 100 MHz
Con la primera simulación la antena resonaba un 9 % baja (4,57 GHz) con η de 6–9 %: el artículo da 5,08 dB simulados. Todo simulado, sin medir.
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
os.environ.setdefault('ANTENAS_GPU', '1')
from antenas import tipos, simulacion, materiales, optimizacion, planares   # noqa: E402

F = 5e9
ESPACIO = {'largo_ranura': ('v', (8.5, 12.0)), 'desplazamiento': ('v', (0.3, 3.0)), 'sep': ('v', (5.0, 13.0)), 'ancho_guia': ('v', (13.5, 15.5))}


def limpiar_cache():
    raiz = os.path.join(os.environ.get('TEMP', ''), 'antenas_sim')
    if os.path.isdir(raiz):
        for d in os.listdir(raiz):
            shutil.rmtree(os.path.join(raiz, d), ignore_errors=True)


def evaluar(combo, paso):
    nombre = materiales.nombre_personalizado(10.2, 0.0022, 0.63)
    S = materiales.sustrato_por_nombre(nombre)
    p = tipos.dimensionar('antena_siw', F, {}, nombre)
    p.update(elementos=4, ancho_ranura=0.5, paso_via=1.9, ancho_taper=2.6, largo_taper=6.0, largo_alimentacion=4.51, margen_masa=3.5)
    for k, (_, v) in combo.items():
        if k != 'sep':
            p[k] = v
    # λg que usa el generador (con SU f de diseño, no 5 GHz): si no, la separación pedida sale ~20 % mayor
    lam0 = 299792458/planares.estimar_f_siw(p, S.er)*1e3
    lam_g = lam0/math.sqrt(max(S.er - (lam0/(2*p['ancho_guia']))**2, 0.05))
    p['factor_separacion'] = combo['sep'][1]/(lam_g/2)
    try:
        a = tipos.generar('antena_siw', p, nombre)
        r = simulacion.simular(a, S, F, nf2ff=True, rango=(0.8, 1.2), paso=paso, f_radiacion=F, progreso=lambda m: None)
    except Exception as e:      # noqa: BLE001
        return None, str(e)[:100]
    f, s = np.array(r['f_Hz']), np.abs(np.array(r['s11']))
    i, k5 = int(np.argmin(s)), int(np.argmin(abs(f - F)))
    return {'f_min_MHz': round(float(f[i]/1e6)), 's11_min_dB': round(float(20*np.log10(s[i])), 1), 's11_5GHz_dB': round(float(20*np.log10(s[k5])), 1),
            'banda_10dB_MHz': [round(x/1e6) if x else None for x in r['banda_Hz']], 'G_dBi': round(float(r['ganancia_dBi']), 2),
            'eta': round(float(r['eficiencia_radiacion']), 2), 'direccion_max': r.get('direccion_max')}, None


def objetivo(res):
    return max(res['s11_5GHz_dB'], -20.0) + 10*max(0.0, 0.5 - res['eta']) + 0.3*abs(res['f_min_MHz'] - 5000)/100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=40)
    ap.add_argument('--inicio', type=int, default=10)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--paso', type=float, default=0.3)
    ap.add_argument('--etiqueta', default='OPT_siw_replica')
    a = ap.parse_args()
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, 'puntos.jsonl')
    hechos = [json.loads(l) for l in open(ruta, encoding='utf-8')] if os.path.exists(ruta) else []
    esp = optimizacion.Espacio({k: (c, tuple(l)) for k, (c, l) in ESPACIO.items()})

    def anotar(nombre, combo, u):
        key = json.dumps({k: round(v[1], 4) for k, v in combo.items()}, sort_keys=True)
        for h in hechos:
            if h['clave'] == key:
                return h
        t0 = time.time()
        res, err = evaluar(combo, a.paso)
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
