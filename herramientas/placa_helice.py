"""QHA sobre su placa de FR4 con alimentación directa a los cuatro pies (sin balun): simulación 3D con openEMS.

Uso (desde la raíz):
    python herramientas/placa_helice.py [--k 0.8] [--D 32] [--vueltas 0.25] [--sentido -1] [--rg 20] [--etiqueta E] [--f 1575.42]

Idea: una alimentación en cuadratura de las cuatro fases (0°, 90°, 180°, 270°) en los cuatro pies de la hélice hace que la suma de las corrientes
de alimentación sea cero: la masa no es referencia de nada y no hace falta balun ni cruce en el centro. Cada pie recibe una microstrip de 50 Ω que llega
desde el borde de la placa (con masa debajo); bajo la hélice no hay masa (hueco cuadrado de semilado `rg`). La estructura tiene simetría de orden 4
(brazos, líneas y marco de masa), así que la matriz S es circulante: basta excitar el puerto 1 y el modo de cuadratura sale de la primera columna,
Γ = Σ_k s_k · e^{−jψk} con ψ = ±90° (los dos sentidos de giro).

Puertos MSL 1 (+x), 2 (+y), 3 (−x), 4 (−y), en el borde de la malla (condición del puerto; ver la lección 95 de CLAUDE.md). Plano de medida a 2 mm del
borde de la masa; entre la masa y el pie quedan (rg − D/2) mm de línea sin masa.
Resultado en `salidas/_barridos/<E>/placa.json`. Simulado, sin medir.
"""
import os
import sys
import json
import math
import argparse
import tempfile
import hashlib
import time

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'fase0'))
sys.path.insert(0, RAIZ)
import comun   # noqa: E402,F401  (antes que openEMS)
from CSXCAD import ContinuousStructure   # noqa: E402
from openEMS import openEMS   # noqa: E402
from openEMS.physical_constants import C0, EPS0   # noqa: E402

LADO = float(os.environ.get('PLACA_LADO', '40'))     # semilado de la placa (PLACA_LADO)
L_PUERTO = 20.0


def brazo(D, vueltas, sentido, h, k, paso):
    r = D/2
    arco = math.hypot(h, vueltas*math.pi*D)
    n = max(int(math.ceil(arco/paso)), 8)
    z = np.linspace(0.0, h, n + 1)
    fi = math.radians(90.0*k) + sentido*2*math.pi*vueltas*z/h
    return np.array([r*np.cos(fi), r*np.sin(fi), z])


def simular(f_MHz, D, k, vueltas, sentido, rg, er=4.5, tand=0.02, hb=1.6, wl=3.0, res=1.0, caja_mm=0.0, interno=True):
    f0 = f_MHz*1e6
    lam = C0/f0*1e3
    arco = k*lam/4
    giro = vueltas*math.pi*D
    if arco <= giro:
        raise ValueError(f'el brazo ({arco:.1f} mm) no llega a dar {vueltas} vueltas con D = {D} mm')
    h = math.sqrt(arco**2 - giro**2)
    r = D/2
    clave = hashlib.md5(json.dumps([f_MHz, D, round(k, 4), LADO, vueltas, sentido, rg, er, tand, hb, wl, res, caja_mm, interno], sort_keys=True).encode()).hexdigest()[:10]
    sim_path = os.path.join(tempfile.gettempdir(), 'antenas_sim', 'placa_helice_' + clave)

    fc = 0.4*f0
    FDTD = openEMS(NrTS=600000, EndCriteria=1e-4)
    FDTD.SetGaussExcite(f0, fc)
    FDTD.SetBoundaryCond(['PML_8']*6)
    CSX = ContinuousStructure(); FDTD.SetCSX(CSX)
    mesh = CSX.GetGrid(); mesh.SetDeltaUnit(1e-3)
    kappa = 2*np.pi*f0*EPS0*er*tand
    CSX.AddMaterial('FR4', epsilon=er, kappa=kappa).AddBox([-LADO, -LADO, -hb], [LADO, LADO, 0], priority=0)
    masa = CSX.AddMetal('masa')
    for (a, b, c, d) in ((-LADO, -LADO, -rg, LADO), (rg, -LADO, LADO, LADO), (-rg, rg, rg, LADO), (-rg, -LADO, rg, -rg)):
        masa.AddBox([a, b, -hb], [c, d, -hb], priority=10)
    cu = CSX.AddMetal('cobre')
    xe = rg + 6.0 if interno else LADO          # con puertos concentrados la línea acaba 1 mm después del puerto
    cu.AddBox([r, -wl/2, 0], [xe, wl/2, 0], priority=10)      # +x
    cu.AddBox([-wl/2, r, 0], [wl/2, xe, 0], priority=10)      # +y
    cu.AddBox([-xe, -wl/2, 0], [-r, wl/2, 0], priority=10)    # −x
    cu.AddBox([-wl/2, -xe, 0], [wl/2, -r, 0], priority=10)    # −y
    for kk in range(4):
        cu.AddCurve(brazo(D, vueltas, sentido, h, kk, res/2), priority=10)
    lam_min = C0/(f0 + fc)*1e3
    marg = 0.0 if not interno else 48.0       # aire entre la placa y la capa absorbente (λ/4)
    for dim in 'xy':
        mesh.AddLine(dim, [-LADO - marg, LADO + marg, -LADO, LADO, -rg, rg, -r, r, -wl/2, wl/2, 0, -r - 2, r + 2, rg + 5, rg + 6, -rg - 5, -rg - 6])
    mesh.AddLine('z', list(np.linspace(-hb, 0, 5)) + [h, h + 2, h + lam_min*0.3 + 30 + marg, -hb - 15 - marg])
    paso_m = res if res < lam_min/20 else lam_min/20
    for dim in 'xyz':
        mesh.SmoothMeshLines(dim, paso_m, 1.3)
    plano = L_PUERTO - 2.0
    if interno:
        xp = rg + 5.0
        pu = [FDTD.AddLumpedPort(1, 50, [xp, -wl/2, -hb], [xe, wl/2, 0], 'z', excite=1.0, priority=20),
              FDTD.AddLumpedPort(2, 50, [-wl/2, xp, -hb], [wl/2, xe, 0], 'z', priority=20),
              FDTD.AddLumpedPort(3, 50, [-xe, -wl/2, -hb], [-xp, wl/2, 0], 'z', priority=20),
              FDTD.AddLumpedPort(4, 50, [-wl/2, -xe, -hb], [wl/2, -xp, 0], 'z', priority=20)]
    else:
      pu = [FDTD.AddMSLPort(1, cu, [LADO, -wl/2, 0], [LADO - L_PUERTO, wl/2, -hb], 'x', 'z', excite=-1, FeedShift=3.0, MeasPlaneShift=plano, priority=20),
          FDTD.AddMSLPort(2, cu, [-wl/2, LADO, 0], [wl/2, LADO - L_PUERTO, -hb], 'y', 'z', MeasPlaneShift=plano, priority=20),
          FDTD.AddMSLPort(3, cu, [-LADO, -wl/2, 0], [-LADO + L_PUERTO, wl/2, -hb], 'x', 'z', MeasPlaneShift=plano, priority=20),
          FDTD.AddMSLPort(4, cu, [-wl/2, -LADO, 0], [wl/2, -LADO + L_PUERTO, -hb], 'y', 'z', MeasPlaneShift=plano, priority=20)]
    caja = FDTD.CreateNF2FFBox(start=[-caja_mm, -caja_mm, -hb - 4], stop=[caja_mm, caja_mm, h + 10]) if caja_mm else FDTD.CreateNF2FFBox()
    if not os.path.exists(os.path.join(sim_path, 'port_ut_1')):
        os.makedirs(os.path.dirname(sim_path), exist_ok=True)
        from antenas import gpu
        if not (gpu.activa() and gpu.ejecutar(FDTD, sim_path)):
            FDTD.Run(sim_path, cleanup=True, verbose=0)
    f = np.linspace(f0 - fc, f0 + fc, 401)
    for p in pu:
        p.CalcPort(sim_path, f, ref_impedance=50) if not interno else p.CalcPort(sim_path, f)
    s = np.array([p.uf_ref/pu[0].uf_inc for p in pu])
    theta, phi = np.arange(0, 181, 2.0), np.arange(0, 360, 5.0)
    rad = caja.CalcNF2FF(sim_path, f0, theta, phi, center=[0, 0, h/2*1e-3], read_cached=False)
    campos = {'theta': theta, 'phi': phi, 'E_theta': rad.E_theta[0], 'E_phi': rad.E_phi[0], 'Prad': float(rad.Prad[0]), 'P_inc': float(pu[0].P_inc[int(np.argmin(np.abs(f - f0)))])}
    return f, s, {'h_mm': h, 'arco_mm': arco}, campos


def radiacion(s, campos, i0, psi_deg):
    """Cuatro puertos con amplitud 1 y fases 0, ψ, 2ψ, 3ψ: ganancia RHCP/LHCP (dBi, con la eficiencia de radiación del modelo) y razón axial."""
    th, ph = campos['theta'], campos['phi']
    dth, dph = np.radians(th[1] - th[0]), np.radians(ph[1] - ph[0])
    seno = np.sin(np.radians(th))[:, None]
    psi = math.radians(psi_deg)
    paso = int(round(90.0/(ph[1] - ph[0])))
    et = sum(np.exp(1j*psi*m)*np.roll(campos['E_theta'], paso*m, axis=1) for m in range(4))
    ef = sum(np.exp(1j*psi*m)*np.roll(campos['E_phi'], paso*m, axis=1) for m in range(4))
    integral = lambda a, b: float(np.sum((np.abs(a)**2 + np.abs(b)**2)*seno)*dth*dph)
    K = campos['Prad']/integral(campos['E_theta'], campos['E_phi'])
    G = modo_cuadratura(s, psi_deg)
    p_acc = campos['P_inc']*4*(1 - abs(G[i0])**2)
    i_tot = integral(et, ef)
    eta = K*i_tot/p_acc
    er, el = np.abs(et + 1j*ef)/math.sqrt(2), np.abs(et - 1j*ef)/math.sqrt(2)
    d_r, d_l = 4*math.pi*er**2/i_tot, 4*math.pi*el**2/i_tot
    def gan(d, t):
        j = int(np.argmin(np.abs(th - t)))
        return round(10*math.log10(max(float(np.mean(d[j, :]))*eta, 1e-9)), 1)
    ar0 = 20*math.log10((er[0, 0] + el[0, 0])/max(abs(er[0, 0] - el[0, 0]), 1e-9*er[0, 0]))
    sup = th <= 90
    return {'eficiencia_radiacion_%': round(100*eta, 1), 'RHCP_dBi': {t: gan(d_r, t) for t in (0, 30, 60, 90)}, 'LHCP_dBi': {t: gan(d_l, t) for t in (0, 30, 60, 90)},
            'AR_cenit_dB': round(ar0, 1), 'trasera_RHCP_max_dBi': round(10*math.log10(max(float(d_r[~sup].max())*eta, 1e-9)), 1)}


def modo_cuadratura(s, psi_deg):
    psi = math.radians(psi_deg)
    return sum(s[kk]*np.exp(-1j*psi*kk) for kk in range(4))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--f', type=float, default=1575.42)
    ap.add_argument('--D', type=float, default=32.0)
    ap.add_argument('--k', type=float, default=0.8)
    ap.add_argument('--vueltas', type=float, default=0.25)
    ap.add_argument('--sentido', type=float, default=-1.0)
    ap.add_argument('--rg', type=float, default=20.0)
    ap.add_argument('--res', type=float, default=1.0)
    ap.add_argument('--tand', type=float, default=0.02)
    ap.add_argument('--er', type=float, default=4.5)
    ap.add_argument('--caja', type=float, default=0.0)
    ap.add_argument('--etiqueta', default='QHA_placa')
    a = ap.parse_args()
    os.environ.setdefault('ANTENAS_GPU', '1')
    t0 = time.time()
    f, s, g, campos = simular(a.f, a.D, a.k, a.vueltas, a.sentido, a.rg, er=a.er, tand=a.tand, res=a.res, caja_mm=a.caja)
    i0 = int(np.argmin(np.abs(f - a.f*1e6)))
    out = {'k': a.k, 'D': a.D, 'vueltas': a.vueltas, 'sentido': a.sentido, 'rg': a.rg, **{x: round(y, 2) for x, y in g.items()}}
    for psi in (90, -90):
        G = modo_cuadratura(s, psi)
        z = 50*(1 + G)/(1 - G)
        db = 20*np.log10(np.abs(G) + 1e-12)
        cr = np.where((np.imag(z[:-1]) < 0) & (np.imag(z[1:]) >= 0))[0]
        out[f'psi{psi}'] = {'S11_f0_dB': round(float(db[i0]), 1), 'Z_f0': [round(float(z[i0].real), 1), round(float(z[i0].imag), 1)],
                            'f_resonancia_MHz': round(float(f[cr[0]])/1e6, 1) if len(cr) else None,
                            'mejor_S11_dB': round(float(db.min()), 1), 'mejor_S11_MHz': round(float(f[np.argmin(db)])/1e6, 1),
                            'radiacion': radiacion(s, campos, i0, psi)}
    out['s_f0_dB'] = [round(float(20*np.log10(abs(s[kk][i0]))), 1) for kk in range(4)]
    out['tiempo_s'] = round(time.time() - t0)
    carpeta = os.path.join(RAIZ, 'salidas', '_barridos', a.etiqueta)
    os.makedirs(carpeta, exist_ok=True)
    json.dump(out, open(os.path.join(carpeta, f'placa_k{a.k:g}_D{a.D:g}.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
