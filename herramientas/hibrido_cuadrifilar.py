"""Híbrido de 90° impreso (acoplador de ramas) para la hélice cuadrifilar: diseño y simulación 3D con openEMS.

Uso (desde la raíz):
    python herramientas/hibrido_cuadrifilar.py [--f 1575.42] [--ks 1.0] [--kp 1.0] [--h 1.6] [--er 4.5] [--tand 0.02]
                                              [--paso 0.8] [--etiqueta E] [--wp 0] [--ws 0]

Cuatro ramas de λg/4: dos «serie» de Z0/√2 (35,4 Ω) y dos «derivación» de Z0 (50 Ω), en un cuadrado. Puertos: 1 entrada, 2 salida a −90°,
3 salida a −180° (los dos dipolos de la QHA) y 4 aislado (50 Ω). Sale 1 → 2 → ... con la línea de alimentación de 50 Ω de 20 mm en cada puerto
y el plano de medida en el nudo. Se excita solo el puerto 1 (el híbrido es simétrico: S11, S21, S31 y S41 bastan).

`--ks` y `--kp` multiplican el largo nominal de las ramas serie y derivación (el nudo en T añade capacidad y suele pedir ramas algo más cortas).
Resultado en `salidas/_barridos/<E>/hibrido.json`: pérdidas, desequilibrio de amplitud y error de fase en la banda y en f0.
Valores simulados, sin medir.
"""
import os
import sys
import json
import time
import argparse
import tempfile
import hashlib

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'fase0'))
sys.path.insert(0, RAIZ)
import comun   # noqa: E402,F401  (antes que openEMS)
from CSXCAD import ContinuousStructure   # noqa: E402
from openEMS import openEMS   # noqa: E402
from openEMS.physical_constants import C0, EPS0   # noqa: E402
from antenas import materiales   # noqa: E402

L_ALIM = 20.0       # largo de cada línea de 50 Ω hasta el nudo = largo del puerto MSL
PLANO = 16.0        # plano de medida desde el inicio del puerto (4 mm antes del nudo)


def dimensiones(f_Hz, er, h, w_p=0.0, w_s=0.0):
    """Anchos y largos nominales (λg/4 de cada rama) de las dos impedancias."""
    z_s = 50.0/np.sqrt(2)
    wp = w_p or materiales.ancho_microstrip(50.0, er, h)
    ws = w_s or materiales.ancho_microstrip(z_s, er, h)
    lam = C0/f_Hz*1e3
    ee_p, ee_s = materiales.eps_eff_microstrip(er, h, wp), materiales.eps_eff_microstrip(er, h, ws)
    return {'w50': wp, 'w35': ws, 'L_serie': lam/np.sqrt(ee_s)/4, 'L_deriv': lam/np.sqrt(ee_p)/4, 'ee_50': ee_p, 'ee_35': ee_s}


def simular(f0_MHz, er, tand, h, ks, kp, paso, w_p=0.0, w_s=0.0, fin=1e-5, recta=False):
    """(f [Hz], S de 4 puertos con el 1 excitado, geometría)."""
    f0 = f0_MHz*1e6
    d = dimensiones(f0, er, h, w_p, w_s)
    wp, ws = d['w50'], d['w35']
    Ls, Lp = d['L_serie']*ks, d['L_deriv']*kp        # Ls: ramas horizontales (serie, 35 Ω); Lp: verticales (derivación, 50 Ω)
    clave = hashlib.md5(json.dumps([recta, f0_MHz, er, tand, h, round(Ls, 4), round(Lp, 4), round(wp, 4), round(ws, 4), paso], sort_keys=True).encode()).hexdigest()[:10]
    sim_path = os.path.join(tempfile.gettempdir(), 'antenas_sim', 'hibrido_' + clave)

    FDTD = openEMS(NrTS=3000000, EndCriteria=fin)
    FDTD.SetGaussExcite(f0, 0.8e9)
    FDTD.SetBoundaryCond(['PML_8']*6)
    CSX = ContinuousStructure(); FDTD.SetCSX(CSX)
    mesh = CSX.GetGrid(); mesh.SetDeltaUnit(1e-3)
    kappa = 2*np.pi*f0*EPS0*er*tand
    x0, x1 = -L_ALIM, Ls + L_ALIM
    y0, y1 = -Lp - 12.0, 12.0
    marg = 8.0
    CSX.AddMaterial('FR4', epsilon=er, kappa=kappa).AddBox([x0, y0 - marg, 0], [x1, y1 + marg, h], priority=0)
    CSX.AddMetal('masa').AddBox([x0, y0 - marg, 0], [x1, y1 + marg, 0], priority=10)
    cu = CSX.AddMetal('cobre')
    cajas = [   # (x0, y0, x1, y1)
        (0, -ws/2, Ls, ws/2),                        # serie superior (1–2)
        (0, -Lp - ws/2, Ls, -Lp + ws/2),             # serie inferior (4–3)
        (-wp/2, -Lp, wp/2, 0),                       # derivación izquierda (1–4)
        (Ls - wp/2, -Lp, Ls + wp/2, 0),              # derivación derecha (2–3)
        (-L_ALIM, -wp/2, 0, wp/2),                   # alimentación puerto 1
        (-L_ALIM, -Lp - wp/2, 0, -Lp + wp/2),        # puerto 4
        (Ls, -wp/2, Ls + L_ALIM, wp/2),              # puerto 2
        (Ls, -Lp - wp/2, Ls + L_ALIM, -Lp + wp/2),   # puerto 3
    ]
    if recta:        # validación: línea de 50 Ω continua entre los puertos 1 y 2
        cajas = [(-L_ALIM, -wp/2, Ls + L_ALIM, wp/2)]
    for (a, b, c, e) in cajas:
        cu.AddBox([a, b, h], [c, e, h], priority=10)
    xs, ys = set([x0, x1]), set([y0 - marg, y1 + marg])
    for (a, b, c, e) in cajas:
        xs.update((a, c)); ys.update((b, e))
    lam_min = C0/2.2e9*1e3
    res = min(paso, lam_min/np.sqrt(er)/20)
    mesh.AddLine('x', sorted(xs)); mesh.AddLine('y', sorted(ys))
    mesh.AddLine('z', np.concatenate([np.linspace(0, h, 5), [-12, h + 20]]))
    mesh.SmoothMeshLines('all', res, 1.3)
    pu = []
    def puerto(n, xa, xb, yc, exc):
        return FDTD.AddMSLPort(n, cu, [xa, yc - wp/2, h], [xb, yc + wp/2, 0], 'x', 'z', excite=exc, FeedShift=3.0, MeasPlaneShift=PLANO, priority=20)
    pu = [puerto(1, -L_ALIM, 0, 0, -1), puerto(2, Ls + L_ALIM, Ls, 0, 0)]
    if not recta:
        pu += [puerto(3, Ls + L_ALIM, Ls, -Lp, 0), puerto(4, -L_ALIM, 0, -Lp, 0)]
    if not os.path.exists(os.path.join(sim_path, 'port_ut_1')):
        os.makedirs(os.path.dirname(sim_path), exist_ok=True)
        from antenas import gpu
        if not (gpu.activa() and gpu.ejecutar(FDTD, sim_path)):
            FDTD.Run(sim_path, cleanup=True, verbose=0)
    f = np.linspace(1.1e9, 2.1e9, 401)
    for p in pu:
        p.CalcPort(sim_path, f, ref_impedance=50)
    s = np.array([p.uf_ref/pu[0].uf_inc for p in pu])      # S11, S21, S31, S41
    return f, s, dict(d, Ls=Ls, Lp=Lp, ks=ks, kp=kp)


def metricas(f, s, f0):
    db = 20*np.log10(np.abs(s) + 1e-12)
    dif = np.degrees(np.angle(s[1]/s[2]))                   # ideal: +90° (S21 a −90°, S31 a −180°)
    ok = (db[0] < -15) & (db[3] < -15) & (np.abs(db[1] - db[2]) < 1.0) & (np.abs(dif - 90) < 5)
    i0 = int(np.argmin(np.abs(f - f0)))
    banda = None
    if ok.any():
        idx = np.where(ok)[0]
        cortes = np.split(idx, np.where(np.diff(idx) > 1)[0] + 1)
        mejor = max(cortes, key=lambda g: len(g))
        banda = [round(float(f[mejor[0]])/1e6, 1), round(float(f[mejor[-1]])/1e6, 1)]
    return {'f0': {'S11_dB': round(float(db[0][i0]), 1), 'S21_dB': round(float(db[1][i0]), 2), 'S31_dB': round(float(db[2][i0]), 2),
                   'S41_dB': round(float(db[3][i0]), 1), 'desfase_deg': round(float(dif[i0]), 1),
                   'desequilibrio_dB': round(float(db[1][i0] - db[2][i0]), 2),
                   'perdida_extra_dB': round(float(-10*np.log10(np.sum(np.abs(s[:, i0])**2))), 2)},
            'banda_util_MHz': banda,
            'banda_ancho_MHz': None if banda is None else round(banda[1] - banda[0], 1),
            'mejor_S11_MHz': round(float(f[np.argmin(db[0])])/1e6, 1), 'mejor_S41_MHz': round(float(f[np.argmin(db[3])])/1e6, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--f', type=float, default=1575.42)
    ap.add_argument('--er', type=float, default=4.5)
    ap.add_argument('--tand', type=float, default=0.02)
    ap.add_argument('--h', type=float, default=1.6)
    ap.add_argument('--ks', type=float, default=1.0)
    ap.add_argument('--kp', type=float, default=1.0)
    ap.add_argument('--wp', type=float, default=0.0)
    ap.add_argument('--ws', type=float, default=0.0)
    ap.add_argument('--paso', type=float, default=0.8)
    ap.add_argument('--etiqueta', default='QHA_hibrido')
    a = ap.parse_args()
    os.environ.setdefault('ANTENAS_GPU', '1')
    t0 = time.time()
    f, s, g = simular(a.f, a.er, a.tand, a.h, a.ks, a.kp, a.paso, a.wp, a.ws)
    m = metricas(f, s, a.f*1e6)
    res = {'f_MHz': a.f, 'er': a.er, 'tand': a.tand, 'h': a.h, 'paso': a.paso, 'geometria_mm': {k: round(float(v), 3) for k, v in g.items()}, **m,
           'tiempo_s': round(time.time() - t0)}
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    json.dump(res, open(os.path.join(carpeta, f'hibrido_ks{a.ks:g}_kp{a.kp:g}.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
