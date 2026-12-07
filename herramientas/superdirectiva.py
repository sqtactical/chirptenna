"""Estudio rápido de superdirectividad con dos tiras (dipolos) paralelas en el aire, con el MoM de antenas/hilos.py (04-12).

Uso (desde la raíz):  python -X utf8 herramientas/superdirectiva.py   (~1 min, CPU). Un excitado + un parásito con reactancia jX, y
sensibilidad y barrido en frecuencia de los mejores. Solo pérdida del cobre (sin FR4, línea, conector ni masa): da el orden de magnitud,
no sustituye a openEMS. El generador es `planares.generar_superdirectiva`.
"""
import math, sys, itertools
import numpy as np
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from antenas import hilos as H

F0 = 2441.75e6
LAM = H.C0 / F0 * 1e3
W_TIRA = 1.0                      # mm
RADIO = W_TIRA / 4                # radio equivalente de una tira
RS = 0.0144 * 1.5                 # Ω/cuadro, cobre a 2,4 GHz con factor por efecto de borde
RPRIM = RS / W_TIRA               # Ω/mm
Q_COMP = 40.0
TH = np.linspace(0, math.pi, 61)
PH = np.linspace(0, 2 * math.pi, 48, endpoint=False)
TT, PP = np.meshgrid(TH, PH, indexing='ij')


def montar(largos, ys, f=F0):
    lam = H.C0 / f * 1e3
    hs = [H.Hilo(0.0, y, -l / 2, l / 2, RADIO) for l, y in zip(largos, ys)]
    k = 2 * math.pi / lam
    X, Y, Z, D, A, W = H._nodos(hs, 30, lam)
    M = H._impedancias(X, Y, Z, D, A, W, k)
    fuentes = [np.where(W == i)[0][len(np.where(W == i)[0]) // 2] for i in range(len(hs))]
    return dict(M=M, X=X, Y=Y, Z=Z, D=D, W=W, k=k, f=f, fuentes=fuentes, n=len(hs))


def resolver(m, V, cargas=None):
    M = m['M'].copy()
    b = np.zeros(len(m['X']), dtype=complex)
    for idx, v in zip(m['fuentes'], V):
        b[idx] = v
    if cargas:
        for i, z in cargas.items():
            M[m['fuentes'][i], m['fuentes'][i]] += z
    return np.linalg.solve(M, b)


def metricas(m, V, cargas=None, dir_deg=(90, 90)):
    I = resolver(m, V, cargas)
    res = dict(corrientes=I, segmentos=(m['X'], m['Y'], m['Z'], m['D']), k=m['k'])
    U = H._campo(res, TT, PP) ** 2
    pot = (U * np.sin(TT)).sum() * (TH[1] - TH[0]) * (PH[1] - PH[0])
    def D_en(th, ph):
        u = H._campo(res, np.array([math.radians(th)]), np.array([math.radians(ph)]))[0] ** 2
        return 4 * math.pi * u / pot
    Dmax = 4 * math.pi * U.max() / pot
    Dd = D_en(*dir_deg)
    Dtras = D_en(dir_deg[0], dir_deg[1] + 180)
    Pent = 0.5 * sum((v * np.conj(I[idx])).real for idx, v in zip(m['fuentes'], V))   # radiada (sin pérdidas)
    Pper = 0.5 * RPRIM * (np.abs(I) ** 2 * m['D']).sum()
    if cargas:
        for i, z in cargas.items():
            Pper += 0.5 * abs(I[m['fuentes'][i]]) ** 2 * abs(z.imag) / Q_COMP
    eta = Pent / (Pent + Pper)
    Zin = V[0] / I[m['fuentes'][0]]
    return dict(D=10 * math.log10(Dd), Dmax=10 * math.log10(Dmax), FB=10 * math.log10(Dd / max(Dtras, 1e-9)),
                eta=eta, G=10 * math.log10(Dd * eta), Zin=Zin, I=I)


def s11(Z, z0=50):
    return 20 * math.log10(max(abs((Z - z0) / (Z + z0)), 1e-9))


if __name__ == '__main__':
    L0 = H.largo_dipolo_resonante(F0, RADIO)
    print(f'λ = {LAM:.1f} mm; dipolo resonante en el aire = {L0:.2f} mm ({L0/LAM:.3f} λ)')

    print('\n== A) Un excitado + un parásito con carga reactiva jX en el centro (haz hacia +y) ==')
    print(' d/λ   d mm  L2/L0   X(Ω)   D dBi  F/B dB   η %   G dBi   Zin             S11 dB')
    mejores = []
    for dl in (0.04, 0.06, 0.08, 0.10, 0.125, 0.15, 0.20, 0.25):
        d = dl * LAM
        best = None
        for f2 in (0.90, 0.95, 1.0, 1.05):
            m = montar([L0, L0 * f2], [0.0, d])
            for X in np.linspace(-150, 150, 31):
                r = metricas(m, [1.0], {1: 1j * X})
                if r['FB'] < 3:
                    continue
                if best is None or r['G'] > best[0]['G']:
                    best = (r, f2, X)
        if best:
            r, f2, X = best
            print(f' {dl:.3f}  {d:5.1f}  {f2:.2f}  {X:6.0f}   {r["D"]:5.2f}  {r["FB"]:6.2f}  {100*r["eta"]:5.1f}  {r["G"]:6.2f}   {r["Zin"].real:6.1f}{r["Zin"].imag:+7.1f}j  {s11(r["Zin"]):6.1f}')
            mejores.append((dl, f2, X, r))

    print('\n== B) Dos excitados con pesos libres (módulo, fase), L1 = L2 = L0 ==')
    print(' d/λ   |V2/V1| fase°   D dBi  F/B dB   η %    G dBi')
    for dl in (0.04, 0.06, 0.08, 0.10, 0.125, 0.15, 0.20, 0.25):
        d = dl * LAM
        m = montar([L0, L0], [0.0, d])
        best = None
        for a in (0.6, 0.8, 1.0, 1.2, 1.5):
            for ph in range(100, 200, 10):
                V = [1.0, a * np.exp(1j * math.radians(ph))]
                r = metricas(m, V)
                if r['FB'] < 3:
                    continue
                if best is None or r['G'] > best[0]['G']:
                    best = (r, a, ph)
        if best:
            r, a, ph = best
            print(f' {dl:.3f}   {a:.1f}    {ph:4d}    {r["D"]:5.2f}  {r["FB"]:6.2f}  {100*r["eta"]:5.1f}   {r["G"]:5.2f}')

    print('\n== C) Referencias: Yagi de 2 elementos (hilos.yagi con excitado en 0, parásito sin carga) ==')
    for dl in (0.15, 0.20, 0.25):
        d = dl * LAM
        m = montar([L0, L0 * 0.95], [0.0, d])
        r = metricas(m, [1.0], {1: 0j})
        print(f' d {dl:.2f} λ: D {r["D"]:.2f} dBi, F/B {r["FB"]:.1f} dB, η {100*r["eta"]:.0f} %, Zin {r["Zin"]:.1f}')

    # --- D) sensibilidad y ancho de banda del mejor con d = 0,08 λ y 0,15 λ ---
    for dl_obj in (0.08, 0.15):
        cand = [c for c in mejores if abs(c[0] - dl_obj) < 1e-6]
        if not cand:
            continue
        dl, f2, X, r = cand[0]
        d = dl * LAM
        print(f'\n== D) d = {dl} λ ({d:.1f} mm), L2 = {f2:.2f} L0, X = {X:.0f} Ω a 2441,75 MHz ==')
        print(' Sensibilidad (G dBi, η %, S11 dB):')
        for etq, dd, ll, xx in [('nominal', d, L0 * f2, X), ('d +0,1 mm', d + 0.1, L0 * f2, X), ('d −0,1 mm', d - 0.1, L0 * f2, X),
                                ('L2 +0,2 mm', d, L0 * f2 + 0.2, X), ('L2 −0,2 mm', d, L0 * f2 - 0.2, X),
                                ('X ±10 %', d, L0 * f2, X * 1.1), ('X −10 %', d, L0 * f2, X * 0.9)]:
            m = montar([L0, ll], [0.0, dd])
            q = metricas(m, [1.0], {1: 1j * xx})
            print(f'   {etq:12s} G {q["G"]:5.2f}  D {q["D"]:5.2f}  F/B {q["FB"]:5.1f}  η {100*q["eta"]:4.1f}  S11 {s11(q["Zin"]):6.1f}')
        print(' Barrido en frecuencia (reactancia fija como L o C de valor constante):')
        w0 = 2 * math.pi * F0
        comp = X / w0 if X > 0 else -1 / (w0 * X)      # L (H) o C (F)
        for df in (-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3):
            f = F0 * (1 + df / 100)
            m = montar([L0, L0 * f2], [0.0, d], f=f)
            w = 2 * math.pi * f
            xx = w * comp if X > 0 else -1 / (w * comp)
            q = metricas(m, [1.0], {1: 1j * xx})
            print(f'   {df:+4.1f} % ({f/1e6:7.1f} MHz) G {q["G"]:5.2f}  F/B {q["FB"]:5.1f}  S11 {s11(q["Zin"]):6.1f}')
