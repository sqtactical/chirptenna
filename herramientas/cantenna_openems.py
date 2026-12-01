"""Cantenna (antena de lata) en openEMS, para contrastar el modelo de hilos de NEC2 de Chirptenna Wire.

Lata cilíndrica de pared PEC (eje z, fondo cerrado en z = 0, boca abierta en z = largo) con una sonda recta que sale de la
pared lateral (z = z_sonda) hacia el eje; entre la pared y la sonda hay un hueco de 1,5 mm con un puerto de 50 Ω. No modela
el conector ni el agujero de la pared. Cotas por defecto: las del ejemplo de Wire a 2441,75 MHz (`docs/ejemplos/cantenna_2441.json`
de Chirptenna-Wire). Uso: `python herramientas/cantenna_openems.py [lata_mm largo_mm sonda_mm z_sonda_mm [diametro_sonda_mm]]`.
Resultados en `salidas/_cantenna/`. Con GPU (`ANTENAS_GPU=1`) tarda unos minutos.
"""
import json
import math
import os
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import numpy as np
from antenas import gpu, simulacion   # simulacion fija CSXCAD_INSTALL_PATH antes de importar CSXCAD
from CSXCAD import ContinuousStructure
from openEMS import openEMS

F0 = 2441.75e6
HUECO = 1.5   # mm entre la pared y el arranque de la sonda (puerto)


def simular(lata=83.489, largo=181.578, sonda=27.926, z_sonda=64.353, d_sonda=2.0, paso=1.5, etiqueta='wire_2441'):
    os.environ.setdefault('ANTENAS_GPU', '1')
    R = lata / 2
    pared = 1.0
    ext = 62.0                       # aire alrededor (≈ λ/2) antes de la PML
    carpeta = os.path.join(RAIZ, 'salidas', '_cantenna', etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    sim = os.path.join(os.environ.get('TEMP', carpeta), 'cantenna_sim', etiqueta)
    os.makedirs(sim, exist_ok=True)

    CSX = ContinuousStructure()
    # La lata es un resonador de Q alta: con 400 000 pasos (el 30-11) no bajó de −50 dB y la eficiencia salió > 1.
    fdtd = openEMS(NrTS=int(os.environ.get('CANTENNA_PASOS', '1500000')), EndCriteria=1e-4)
    fdtd.SetCSX(CSX)
    fdtd.SetGaussExcite(2.45e9, 0.6e9)
    fdtd.SetBoundaryCond(['PML_8'] * 6)
    CSX.GetGrid().SetDeltaUnit(1e-3)

    metal = CSX.AddMetal('lata')
    aire = CSX.AddMaterial('interior')
    aire.SetMaterialProperty(epsilon=1.0)
    metal.AddCylinder([0, 0, -pared], [0, 0, largo], R + pared, priority=10)        # cuerpo macizo
    aire.AddCylinder([0, 0, 0], [0, 0, largo + 1], R, priority=11)                   # vaciado (boca abierta)
    sonda_m = CSX.AddMetal('sonda')
    xs0, xs1 = R - HUECO, R - HUECO - sonda
    sonda_m.AddCylinder([xs0, 0, z_sonda], [xs1, 0, z_sonda], d_sonda / 2, priority=20)
    puerto = fdtd.AddLumpedPort(1, 50, [R - HUECO, -0.5, z_sonda - 0.5], [R, 0.5, z_sonda + 0.5], 'x', 1.0, priority=30)

    # malla: fina dentro de la lata y alrededor de la sonda, gruesa fuera
    def lineas(puntos_finos, lim, grueso=4.0):
        mallado = []
        for (a, b, r) in puntos_finos:
            mallado.extend(np.arange(a, b + r / 2, r))
        mallado.extend([-lim, lim])
        from CSXCAD.SmoothMeshLines import SmoothMeshLines
        return SmoothMeshLines(np.unique(np.round(mallado, 4)), grueso, 1.4)
    lim = R + pared + ext
    fino = paso
    x = lineas([(-R - 3, R + 3, fino), (xs1 - 2, R + 2, paso / 2)], lim)
    y = lineas([(-R - 3, R + 3, fino), (-3, 3, paso / 2)], lim)
    z = lineas([(-pared - 2, largo + 3, fino), (z_sonda - 3, z_sonda + 3, paso / 2)], 0)
    zl = list(z[(z > -pared - 2) & (z < largo + 3)]) if len(z) else []
    from CSXCAD.SmoothMeshLines import SmoothMeshLines
    z = SmoothMeshLines(np.unique(np.round(np.concatenate([zl, [-pared - ext, largo + ext + 20]]), 4)), 4.0, 1.4)
    CSX.GetGrid().AddLine('x', x)
    CSX.GetGrid().AddLine('y', y)
    CSX.GetGrid().AddLine('z', z)
    celdas = len(x) * len(y) * len(z)
    print(f'malla {len(x)}x{len(y)}x{len(z)} = {celdas / 1e6:.2f} M celdas', flush=True)

    # Con 1,5 M pasos la caja de campo lejano escribe ~11 GB y llenó el disco (1-12): CANTENNA_SIN_NF2FF=1 simula solo S11 y Z.
    con_nf2ff = os.environ.get('CANTENNA_SIN_NF2FF') != '1'
    # Registro en el dominio de la frecuencia (una sola frecuencia): ocupa megas, no los ~11 GB del registro temporal.
    caja = fdtd.CreateNF2FFBox(frequency=[F0]) if con_nf2ff else None
    t0 = time.time()
    if not (gpu.activa() and gpu.ejecutar(fdtd, sim, print)):
        fdtd.Run(sim, cleanup=True, verbose=0)
    t = time.time() - t0

    f = np.linspace(2.0e9, 2.9e9, 451)
    puerto.CalcPort(sim, f)
    s11 = puerto.uf_ref / puerto.uf_inc
    zin = puerto.uf_tot / puerto.if_tot
    s11db = 20 * np.log10(np.abs(s11))
    ic = int(np.argmin(abs(f - F0)))
    i = int(np.argmin(s11db))
    lo = hi = i
    while lo > 0 and s11db[lo - 1] < -10: lo -= 1
    while hi < len(f) - 1 and s11db[hi + 1] < -10: hi += 1
    theta, phi = np.arange(0, 181, 3.0), np.arange(0, 361, 6.0)
    eta = dmax = float('nan')
    it = ip = 0
    if con_nf2ff:
        r = caja.CalcNF2FF(sim, F0, theta, phi, center=[0, 0, largo / 2 * 1e-3], read_cached=False)
        puerto.CalcPort(sim, [F0])
        eta = float(r.Prad[0]) / float(puerto.P_acc[0])
        dmax = 10 * math.log10(float(r.Dmax[0]))
        d = r.E_norm[0] ** 2
        it, ip = np.unravel_index(np.argmax(d), d.shape)
    res = {'lata_mm': lata, 'largo_mm': largo, 'sonda_mm': sonda, 'z_sonda_mm': z_sonda, 'paso_mm': paso, 'celdas_M': round(celdas / 1e6, 2),
           'tiempo_s': round(t), 's11_2441_dB': round(float(s11db[ic]), 1), 'z_2441_ohm': [round(float(zin[ic].real), 1), round(float(zin[ic].imag), 1)],
           'f_min_s11_MHz': round(float(f[i] / 1e6)), 's11_min_dB': round(float(s11db[i]), 1),
           'banda_10dB_MHz': [round(float(f[lo] / 1e6)), round(float(f[hi] / 1e6))], 'eficiencia': round(eta, 3),
           'directividad_dBi': round(dmax, 2), 'ganancia_dBi': round(dmax + 10 * math.log10(max(eta, 1e-6)), 2),
           'direccion_max': {'theta': float(theta[it]), 'phi': float(phi[ip])}}
    json.dump(res, open(os.path.join(carpeta, 'resultado.json'), 'w', encoding='utf-8'), indent=1)
    print(json.dumps(res, ensure_ascii=False), flush=True)
    return res


if __name__ == '__main__':
    a = [float(v) for v in sys.argv[1:]]
    # 1,0 mm: con 1,5 mm la sonda no se resuelve (Z 17 + j60 Ω en vez de 48 + j4) y con 2,5 mm sale −j530 Ω.
    paso = float(os.environ.get('CANTENNA_PASO', '1.0'))
    d = dict(zip(('lata', 'largo', 'sonda', 'z_sonda', 'd_sonda'), a))
    etq = 'lata_%g_%g_s%g_z%g_p%g' % (d.get('lata', 83.489), d.get('largo', 181.578), d.get('sonda', 27.926), d.get('z_sonda', 64.353), paso)
    simular(paso=paso, etiqueta=etq, **d)
