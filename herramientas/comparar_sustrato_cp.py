"""Compara la eficiencia del mejor punto del parche CP (OPT_parche_cp_1) en FR4 y en PTFE.

Uso: python herramientas/comparar_sustrato_cp.py [--punto 33] [--etiqueta OPT_parche_cp_1] [--ptfe "PTFE ZYF265D 1,65 mm"]
Casos: FR4 (referencia); PTFE con la misma geometría en mm; PTFE redimensionado con los mismos factores. Todo simulado.
"""
import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'herramientas'))
import optimizar_parche_cp as op   # noqa: E402
from antenas import tipos          # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--punto', type=int, default=33)
    ap.add_argument('--etiqueta', default='OPT_parche_cp_1')
    ap.add_argument('--ptfe', default='PTFE ZYF265D 1,65 mm')
    a = ap.parse_args()
    os.environ.setdefault('ANTENAS_GPU', '1')
    ruta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta, 'puntos.jsonl')
    fila = [json.loads(l) for l in open(ruta, encoding='utf-8')][a.punto]
    valores = json.loads(fila['clave'])
    p_fr4 = tipos.dimensionar('parche_cp', op.F_OBJ, {}, op.SUSTRATO)
    # combo con valores absolutos: los 'x' son factores sobre p0, los 'v' directos
    combo = {k: (c, valores[k]) for k, (c, _) in op.ESPACIO.items()}
    casos = [('FR4', op.SUSTRATO, p_fr4), ('PTFE misma geometría', a.ptfe, p_fr4),
             ('PTFE redimensionado', a.ptfe, tipos.dimensionar('parche_cp', op.F_OBJ, {}, a.ptfe))]
    for nombre, sust, p0 in casos:
        op.SUSTRATO = sust
        res, err = op.evaluar(p0, combo, 0.5, op.F_OBJ)
        op.limpiar_cache()
        print(nombre, '|', sust, '|', res, err, flush=True)


if __name__ == '__main__':
    main()
