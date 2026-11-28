"""Compara la J-pole recta con la de Koch (base de JLC y optimizada) con varios pasos de malla, con y sin cable de 8 cm.

Uso (desde la raíz): python herramientas/comparar_jpole_recta_koch.py [--pasos 0.25,0.3,0.4,0.55,0.7]
Pregunta que contesta: ¿falla la J-pole por el fractal o por el tipo (antena sin masa, sensible al cable y a la malla)?
Salida: salidas/_barridos/JPOLE_RECTA_KOCH.json (peor S11 en 2400–2483,5 MHz, f del mínimo, Z a 2441,75 MHz).
"""
import os
import sys
import json
import copy
import argparse

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'herramientas'))
import optimizar_jpole_koch as o   # noqa: E402
from antenas import tipos, simulacion, materiales   # noqa: E402


def disenos():
    clave, p0 = o.base()
    opt = dict(p0, ancho_pista=2.0, hueco=1.1847, toma=0.4183, factor_adaptador=1.0875, largo_radiador=p0['largo_radiador']*1.0442)
    recta = tipos.dimensionar('jpole', o.F_OBJ, None, o.SUSTRATO)
    return {'recta_defecto': ('jpole', recta), 'koch_base_JLC': (clave, p0), 'koch_optimizada': (clave, opt)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pasos', default='0.25,0.3,0.4,0.55,0.7')
    a = ap.parse_args()
    os.environ.setdefault('ANTENAS_GPU', '1')
    S = materiales.SUSTRATOS[o.SUSTRATO]
    sal = {}
    for nombre, (clave, p) in disenos().items():
        a0 = tipos.generar(clave, p, o.SUSTRATO)
        print(nombre, 'placa', [round(float(v), 1) for v in a0.contorno.bounds], flush=True)
        for paso in [float(x) for x in a.pasos.split(',')]:
            for cable in (0, 80):
                a1 = copy.deepcopy(a0)
                if cable:
                    xm, ym = a1.puerto['pads'][0]
                    w = p['ancho_pista'] if 'ancho_pista' in p else 1.0
                    a1.entorno = [{'nombre': 'cable', 'tipo': 'metal', 'caja': (xm - w/2, ym - cable, 1.5, xm + w/2, ym, 2.5), 'er': 1.0, 'tand': 0.0}]
                try:
                    r = simulacion.simular(a1, S, o.F_OBJ, nf2ff=False, rango=(0.5, 1.5), paso=paso, progreso=lambda m: None)
                except Exception as e:   # noqa: BLE001
                    print(nombre, paso, cable, 'error', str(e)[:80], flush=True)
                    continue
                f, s11, z = np.array(r['f_Hz']), np.abs(np.array(r['s11'])), np.array(r['zin'])
                i = int(np.argmin(s11)); k = int(np.argmin(abs(f - o.F_OBJ)))
                fila = {'peor_banda_dB': round(o.peor_s11(r), 1), 'min_dB': round(float(20*np.log10(s11[i])), 1),
                        'f_min_MHz': round(float(f[i])/1e6, 0), 'Z_2441': [round(float(z[k].real), 1), round(float(z[k].imag), 1)]}
                sal[f'{nombre}|paso{paso:g}|{"cable" if cable else "libre"}'] = fila
                print(nombre, paso, 'cable' if cable else 'libre', fila, flush=True)
    os.makedirs(os.path.join(RAIZ, 'salidas', '_barridos'), exist_ok=True)
    json.dump(sal, open(os.path.join(RAIZ, 'salidas', '_barridos', 'JPOLE_RECTA_KOCH.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
