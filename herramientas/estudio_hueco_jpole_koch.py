"""Estudio del hueco entre brazos de la J-pole de Koch de 2,4 GHz.

Uso (desde la raíz): python herramientas/estudio_hueco_jpole_koch.py [--huecos 1.5,3,6] [--anchos 1,2] [--n 10]
Para cada (ancho de pista, hueco) fija ambos y optimiza por separado la toma, el factor del adaptador y el largo del radiador (n puntos bayesianos,
casos A: malla 0,4 mm y B: malla 0,4 mm con cable de 8 cm). Así se compara cada hueco con lo mejor que puede dar, no con un diseño pensado para otro.
Salida: salidas/_barridos/HUECO_jpole_koch.json y lista en pantalla. Reanudable (puntos.jsonl).
"""
import os
import sys
import json
import argparse

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'herramientas'))
import optimizar_jpole_koch as o   # noqa: E402
from antenas import optimizacion   # noqa: E402

ESP = {'toma': ('v', (0.1, 0.6)), 'factor_adaptador': ('v', (0.85, 1.3)), 'largo_radiador': ('x', (0.9, 1.2))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--huecos', default='1.5,3,6')
    ap.add_argument('--anchos', default='1,2')
    ap.add_argument('--n', type=int, default=10)
    ap.add_argument('--centro', action='store_true', help='objetivo: S11 en 2436–2447 MHz (centro de la banda); carpeta HUECO_centro')
    a = ap.parse_args()
    if a.centro:
        o.BANDA = (2436e6, 2447e6)
    os.environ.setdefault('ANTENAS_GPU', '1')
    o.CASOS = (('A', 0.4, 0), ('B', 0.4, 1))
    clave, p0 = o.base()
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', 'HUECO_centro_jpole_koch' if a.centro else 'HUECO_jpole_koch')
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, 'puntos.jsonl')
    hechos = [json.loads(l) for l in open(ruta, encoding='utf-8')] if os.path.exists(ruta) else []
    esp = optimizacion.Espacio({k: (c, tuple(l)) for k, (c, l) in ESP.items()})
    resumen = {}
    for w in [float(x) for x in a.anchos.split(',')]:
        for h in [float(x) for x in a.huecos.split(',')]:
            etiqueta = f'w{w:g}_h{h:g}'
            mios = [x for x in hechos if x['etiqueta'] == etiqueta]

            def anotar(combo, u):
                key = json.dumps({k: v[1] for k, v in combo.items()}, sort_keys=True)
                for x in mios:
                    if x['clave'] == key:
                        return
                p = o.parametros(dict(p0, ancho_pista=w, hueco=h), combo)
                res, err = o.evaluar(clave, p, 80.0)
                fila = {'etiqueta': etiqueta, 'clave': key, 'u': [float(t) for t in u], 'casos': res, 'error': err, 'y': o.objetivo(res) if res else 10.0}
                mios.append(fila)
                hechos.append(fila)
                with open(ruta, 'a', encoding='utf-8') as fh:
                    fh.write(json.dumps(fila, ensure_ascii=False) + '\n')
                print(etiqueta, round(fila['y'], 2), fila['casos'], key, flush=True)

            for u in optimizacion.diseno_inicial(max(4, a.n//2), esp.dimension, semilla=1):
                anotar(esp.decodificar(u), u)
            while len(mios) < a.n:
                X = np.array([x['u'] for x in mios]); y = np.array([x['y'] for x in mios])
                vistos = {x['clave'] for x in mios}
                for u in optimizacion.proponer(X, y, semilla=1):
                    combo = esp.decodificar(u)
                    if json.dumps({k: v[1] for k, v in combo.items()}, sort_keys=True) not in vistos:
                        anotar(combo, u)
                        break
            m = min(mios, key=lambda x: x['y'])
            resumen[etiqueta] = {'y': round(m['y'], 2), 'casos': m['casos'], 'clave': m['clave']}
            print('MEJOR', etiqueta, resumen[etiqueta], flush=True)
    json.dump(resumen, open(os.path.join(carpeta, 'resumen.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
