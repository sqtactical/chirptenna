"""Réplica de la antena de ranuras en SIW de Maged et al. (PIER Letters 77, 2018): 5 GHz, RT/duroid 6010 (εr 10,2; tanδ 0,0022; 0,63 mm).

Uso: python herramientas/replica_siw_cubesat.py [--paso 0,3] [--ancho 14,55] [--sep 6,25] [--desp 0,6] [--etiqueta E]
Datos del artículo: vías d 1 mm y paso 1,9 mm; ancho equivalente de la guía 14 mm (distancia entre filas = 14 + d²/(0,95 s) ≈ 14,55); placa 70,5 × 23,5 mm;
4 ranuras de 11,2 × 0,5 mm; línea de 0,6 mm (4,51 mm) y taper de 6 mm hasta 2,6 mm; ranuras consecutivas a ~6,25 mm (figura). Resultado del artículo:
−10 dB en ~70 MHz alrededor de 5 GHz, 5,08 dB simulados y 4,98 medidos. Todo simulado aquí, sin medir.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
os.environ.setdefault('ANTENAS_GPU', '1')
from antenas import tipos, simulacion, materiales, planares   # noqa: E402

F = 5e9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--paso', type=float, default=0.3)
    ap.add_argument('--ancho', type=float, default=14.55, help='distancia entre filas de vías')
    ap.add_argument('--sep', type=float, default=6.25, help='separación entre ranuras consecutivas [mm]')
    ap.add_argument('--desp', type=float, default=0.6)
    ap.add_argument('--largo-ranura', type=float, default=11.2)
    ap.add_argument('--tand', type=float, default=0.0022, help='tanδ del sustrato (0 para ver si las pérdidas dieléctricas explican η)')
    ap.add_argument('--etiqueta', default='replica_siw')
    a = ap.parse_args()
    nombre = materiales.nombre_personalizado(10.2, a.tand, 0.63)
    S = materiales.sustrato_por_nombre(nombre)
    p = tipos.dimensionar('antena_siw', F, {}, nombre)
    p.update(ancho_guia=a.ancho, elementos=4, largo_ranura=a.largo_ranura, ancho_ranura=0.5, desplazamiento=a.desp, paso_via=1.9,
             ancho_taper=2.6, largo_taper=6.0, largo_alimentacion=4.51, margen_masa=3.5)
    # λg/2 a 5 GHz con la fórmula de la guía (la del generador usa su propia f de diseño)
    lam0 = 299.792458/5.0
    lam_g = lam0/math.sqrt(S.er - (lam0/(2*a.ancho))**2)
    # el generador calcula λg con SU f de diseño (1,35 × la de corte), no con 5 GHz: el factor debe salir de esa λg o la separación no es la pedida
    lam_gen = 299792458/planares.estimar_f_siw(p, S.er)*1e3
    lam_g_gen = lam_gen/math.sqrt(max(S.er - (lam_gen/(2*a.ancho))**2, 0.05))
    p['factor_separacion'] = a.sep/(lam_g_gen/2)
    print(f'λg(5 GHz) = {lam_g:.2f} mm, λg/2 = {lam_g/2:.2f} mm, separación pedida {a.sep} mm, factor {p["factor_separacion"]:.3f}', flush=True)
    ant = tipos.generar('antena_siw', p, nombre)
    print('info:', {k: ant.info.get(k) for k in ('ancho_linea_50ohm_mm', 'separacion_ranuras_mm', 'numero_vias', 'avisos')}, flush=True)
    r = simulacion.simular(ant, S, F, nf2ff=True, rango=(0.8, 1.2), paso=a.paso, f_radiacion=F, progreso=lambda m: print(m, flush=True))
    f, s = np.array(r['f_Hz']), np.abs(np.array(r['s11']))
    i = int(np.argmin(s))
    res = {'f_min_MHz': round(f[i]/1e6), 's11_min_dB': round(float(20*np.log10(s[i])), 1),
           's11_5GHz_dB': round(float(20*np.log10(s[int(np.argmin(abs(f - F)))])), 1),
           'banda_10dB_MHz': [round(x/1e6) if x else None for x in r['banda_Hz']],
           'G_dBi': round(float(r['ganancia_dBi']), 2), 'D_dBi': round(float(r.get('directividad_dBi', float('nan'))), 2),
           'eta': round(float(r['eficiencia_radiacion']), 2), 'direccion_max': r.get('direccion_max'), 'paso': a.paso, 'parametros': p}
    print('RESULTADO', json.dumps(res, ensure_ascii=False, default=str), flush=True)
    d = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(d, exist_ok=True)
    json.dump(res, open(os.path.join(d, 'resultado.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False, default=str)


if __name__ == '__main__':
    main()
