"""Etiqueta RFID UHF: simula una sola o optimiza (bayes) el dipolo con meandros y bucle de adaptación al chip.

Uso (desde la raíz):
    python herramientas/etiqueta_uhf.py --una [param=valor …]               una simulación con los valores por defecto (o los dados)
    python herramientas/etiqueta_uhf.py --n 50 --inicio 12 [--etiqueta E]   optimización bayesiana (retoma desde puntos.jsonl)
Opciones: --sustrato "Flex PI 50 µm", --frecuencia 866.6, --banda 865.6 867.6, --chip-r 11, --chip-c 1.3, --umbral -18, --paso 0.4, --eirp 3.28.

El puerto de la simulación es un hueco de 50 Ω en el sitio del chip; con la impedancia de la antena Za se calcula por circuito la transferencia
de potencia τ = 4 Rc Ra / |Zc + Za|² contra el chip (R en serie con C) y el alcance de Friis con la ganancia simulada. Objetivo: maximizar el
alcance en el peor punto de la banda (se minimiza −alcance). Todo simulado, sin medir; el chip por defecto es típico (cambiarlo por el de la hoja
de datos).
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
from antenas import tipos, simulacion, materiales, optimizacion, rfid   # noqa: E402

ESPACIO = {'largo_brazo': ('v', (10.0, 40.0)), 'amplitud': ('v', (0.5, 3.0)), 'paso': ('v', (2.0, 8.0)), 'largo_bucle': ('v', (4.0, 20.0)),
           'alto_bucle': ('v', (1.0, 8.0)), 'ancho_pista': ('v', (0.4, 1.5))}
OPC = {'sustrato': 'FR4 JLC 1,6 mm', 'f': 866.6e6, 'banda': (865.6e6, 867.6e6), 'chip_r': 11.0, 'chip_c': 1.3, 'umbral': -18.0, 'paso': 0.4, 'eirp': rfid.EIRP_UE_W}


def limpiar_cache():
    raiz = os.path.join(os.environ.get('TEMP', ''), 'antenas_sim')
    if os.path.isdir(raiz):
        for d in os.listdir(raiz):
            shutil.rmtree(os.path.join(raiz, d), ignore_errors=True)


def evaluar(p):
    """Simula la etiqueta con los parámetros `p` y devuelve (resultado, error)."""
    S = materiales.sustrato_por_nombre(OPC['sustrato'])
    try:
        a = tipos.generar('etiqueta_uhf', p, OPC['sustrato'])
        r = simulacion.simular(a, S, OPC['f'], nf2ff=True, rango=(0.8, 1.2), paso=OPC['paso'], f_radiacion=OPC['f'], progreso=lambda m: None)
    except Exception as e:      # noqa: BLE001
        return None, str(e)[:100]
    f, z = np.array(r['f_Hz']), np.array(r['zin'], complex)
    tau = np.array([float(rfid.tau(zk, rfid.impedancia_chip(fk, OPC['chip_r'], OPC['chip_c']))) for fk, zk in zip(f, z)])
    m = (f >= OPC['banda'][0]) & (f <= OPC['banda'][1])
    k0 = int(np.argmin(abs(f - OPC['f'])))
    G = float(r['ganancia_dBi'])
    alc = rfid.alcance_friis_m(f, tau, G, OPC['umbral'], OPC['eirp'])
    kmax = int(np.argmax(tau))
    res = {'tau_centro': round(float(tau[k0]), 3), 'tau_min_banda': round(float(tau[m].min()), 3), 'f_tau_max_MHz': round(float(f[kmax]/1e6), 1),
           'tau_max': round(float(tau[kmax]), 3), 'Za_centro': [round(float(z[k0].real), 1), round(float(z[k0].imag), 1)], 'G_dBi': round(G, 2),
           'eta': round(float(r['eficiencia_radiacion']), 2), 'alcance_centro_m': round(float(alc[k0]), 2), 'alcance_min_banda_m': round(float(alc[m].min()), 2),
           'alcance_max_m': round(float(alc.max()), 2)}
    return res, None


def objetivo(res):
    return -res['alcance_min_banda_m']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--una', action='store_true')
    ap.add_argument('--n', type=int, default=50)
    ap.add_argument('--inicio', type=int, default=12)
    ap.add_argument('--semilla', type=int, default=1)
    ap.add_argument('--etiqueta', default='OPT_etiqueta_uhf')
    ap.add_argument('--sustrato', default=OPC['sustrato'])
    ap.add_argument('--frecuencia', type=float, default=OPC['f']/1e6)
    ap.add_argument('--banda', type=float, nargs=2, default=[OPC['banda'][0]/1e6, OPC['banda'][1]/1e6])
    ap.add_argument('--chip-r', type=float, default=OPC['chip_r'])
    ap.add_argument('--chip-c', type=float, default=OPC['chip_c'], help='pF')
    ap.add_argument('--umbral', type=float, default=OPC['umbral'], help='dBm')
    ap.add_argument('--paso', type=float, default=OPC['paso'])
    ap.add_argument('--eirp', type=float, default=OPC['eirp'], help='W (UE 3,28; EE. UU. 4)')
    ap.add_argument('valores', nargs='*', help='param=valor para --una')
    a = ap.parse_args()
    OPC.update(sustrato=a.sustrato, f=a.frecuencia*1e6, banda=(a.banda[0]*1e6, a.banda[1]*1e6), chip_r=a.chip_r, chip_c=a.chip_c, umbral=a.umbral, paso=a.paso, eirp=a.eirp)
    p0 = tipos.dimensionar('etiqueta_uhf', OPC['f'], {}, OPC['sustrato'])
    if a.una:
        p0.update({k: float(v) for k, v in (x.split('=') for x in a.valores)})
        t0 = time.time()
        res, err = evaluar(p0)
        print(json.dumps({'parametros': p0, 'resultado': res, 'error': err, 't_s': round(time.time() - t0)}, ensure_ascii=False, indent=1))
        return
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
        p = dict(p0, **{k: v[1] for k, v in combo.items()})
        t0 = time.time()
        res, err = evaluar(p)
        limpiar_cache()
        fila = {'n': len(hechos), 'nombre': nombre, 'clave': key, 'u': [float(x) for x in u], 'res': res, 'error': err,
                'y': objetivo(res) if res else 5.0, 't_s': round(time.time() - t0)}
        hechos.append(fila)
        with open(ruta, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(fila, ensure_ascii=False) + '\n')
        print(f"{fila['n']:3d} y={fila['y']:7.2f} {res} {key}", flush=True)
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
