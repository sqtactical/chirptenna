"""Simula una antena de `salidas/pedido_2G4/<diseño>` a partir de su Gerber de F.Cu (lo que se mandó a JLC) y la compara con el modelo original.

Uso (desde la raíz):
    python herramientas/simular_gerber.py <diseño> [--pasos 0.4,0.25,0.6] [--f 2441.75]

Lee el cobre superior del Gerber (`analisis/analizar_placas.leer_cobre`), lo alinea con el de la `Antena` generada desde `ficha.json` (traslación,
con o sin espejo en y; se queda la mejor coincidencia), da la diferencia entre los dos y simula la antena con el cobre del Gerber para cada paso de malla (mm)
junto a la original con el mismo paso. Muestra la resonancia, el mejor S11 y la impedancia a 2,4 GHz. Resultado en `salidas/_barridos/GERBER_<diseño>.json`.
"""
import os
import sys
import json
import argparse
import copy

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'analisis'))
from antenas import tipos, simulacion, materiales   # noqa: E402  (antes que CSXCAD)
from shapely import affinity   # noqa: E402
from shapely.ops import unary_union   # noqa: E402
import analizar_placas as ap   # noqa: E402

SUSTRATO = 'FR4 JLC 1,6 mm'


def alinear(cobre_g, cobre_m):
    """Gerber → sistema del modelo: la traslación (con o sin espejo en y) que mejor solapa."""
    mejor = None
    for espejo in (False, True):
        g = affinity.scale(cobre_g, 1, -1, origin=(0, 0)) if espejo else cobre_g
        gx0, gy0, gx1, gy1 = g.bounds
        mx0, my0, mx1, my1 = cobre_m.bounds
        g = affinity.translate(g, (mx0 + mx1)/2 - (gx0 + gx1)/2, (my0 + my1)/2 - (gy0 + gy1)/2)
        iou = g.intersection(cobre_m).area/g.union(cobre_m).area
        if mejor is None or iou > mejor[0]:
            mejor = (iou, g, espejo)
    return mejor


def resumen(r):
    f, z = np.array(r['f_Hz']), np.array(r['zin'])
    i = int(np.argmin(np.abs(f - 2.4417e9)))
    mhz = lambda x: None if x is None else round(float(x)/1e6, 1)
    banda = r.get('banda_Hz')
    return {'f_res_MHz': mhz(r.get('f_resonancia_Hz')), 'S11_min_dB': None if r.get('s11_min_dB') is None else round(float(r['s11_min_dB']), 1),
            'f_S11_min_MHz': mhz(r.get('f_min_s11_Hz')), 'banda_MHz': [mhz(b) for b in banda] if banda and None not in banda else banda,
            'Z_2441': [round(float(z[i].real), 1), round(float(z[i].imag), 1)], 'paso_malla_mm': round(float(r['paso_malla_mm']), 3), 'avisos': r.get('avisos')}

def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument('diseno')
    ap_.add_argument('--pasos', default='0.4,0.25,0.6')
    ap_.add_argument('--f', type=float, default=2441.75)
    a = ap_.parse_args()
    os.environ.setdefault('ANTENAS_GPU', '1')
    carpeta = os.path.join(RAIZ, 'salidas', 'pedido_2G4', a.diseno)
    ficha = json.load(open(os.path.join(carpeta, 'ficha.json'), encoding='utf-8-sig'))
    ant = tipos.generar(ficha['clave'], ficha['parametros'], SUSTRATO)
    g_dir = os.path.join(carpeta, 'gerber')
    gtl = next(os.path.join(g_dir, n) for n in os.listdir(g_dir) if n.endswith('F_Cu.gtl'))
    cobre_g, _, _ = ap.leer_cobre(gtl)
    cobre_m = unary_union([ant.capas['F.Cu']]) if not hasattr(ant.capas['F.Cu'], 'geoms') else ant.capas['F.Cu']
    iou, g, espejo = alinear(cobre_g, cobre_m)
    print(f'Gerber frente al modelo: IoU {iou:.4f}, espejo y = {espejo}, área {g.area:.2f} mm² frente a {cobre_m.area:.2f} mm²', flush=True)
    dif = g.symmetric_difference(cobre_m)
    print(f'diferencia simétrica: {dif.area:.3f} mm² (máx. distancia entre bordes ≈ {g.hausdorff_distance(cobre_m):.3f} mm)', flush=True)
    ant_g = copy.deepcopy(ant)
    ant_g.capas['F.Cu'] = g
    salida = {'IoU': round(iou, 4), 'espejo_y': espejo, 'area_gerber_mm2': round(g.area, 2), 'area_modelo_mm2': round(cobre_m.area, 2), 'casos': {}}
    for paso in [float(x) for x in a.pasos.split(',')]:
        for nombre, antena in (('modelo', ant), ('gerber', ant_g)):
            r = simulacion.simular(antena, materiales.SUSTRATOS[SUSTRATO], a.f*1e6, nf2ff=False, rango=(0.7, 1.3), paso=paso)
            res = resumen(r)
            salida['casos'][f'{nombre}_paso{paso:g}'] = res
            print(nombre, paso, json.dumps(res), flush=True)
    os.makedirs(os.path.join(RAIZ, 'salidas', '_barridos'), exist_ok=True)
    json.dump(salida, open(os.path.join(RAIZ, 'salidas', '_barridos', f'GERBER_{a.diseno}.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
