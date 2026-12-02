"""Bobinas RFID de LF/HF por cálculo (no se simulan: campo cercano). Fórmulas en `antenas/rfid.py`.

Uso (desde la raíz):
    python herramientas/bobina_rfid.py [--frecuencia 13.56] [--lado 40] [--vueltas 5] [--ancho 0.5] [--sep 0.3] [--c 62]
    python herramientas/bobina_rfid.py --frecuencia 0.134 --c 1000 --maximo 150        # ¿llega una bobina impresa de 150 mm a LF?
    python herramientas/bobina_rfid.py --lector 70 --lector-vueltas 3 --distancias 5,10,20,30   # acoplo lector–etiqueta (la etiqueta es --lado/--vueltas)
`--frecuencia` va en MHz. Todo calculado, sin medir: la capacidad parásita y la Q son orientativas.
"""
import argparse
import math
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
from antenas import rfid   # noqa: E402


def _linea(a):
    return (f"L {a['L_uH']:.3f} µH · R {a['R_ohm']:.2f} Ω · Cp {a['Cp_pF']:.2f} pF · C ideal {a['C_ideal_pF']:.1f} pF (montado {a['C_montado_pF']:.1f} pF) · "
            f"f {a['f_res_MHz']:.3f} MHz · autorresonancia {a['f_autorresonancia_MHz']:.0f} MHz · Q {a['Q']:.0f} · BW {a['ancho_banda_kHz']:.0f} kHz · "
            f"alcance (0,2 A, 1,5 A/m) {a['alcance_mm']:.0f} mm")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frecuencia', type=float, default=13.56, help='MHz')
    ap.add_argument('--lado', type=float, default=40.0)
    ap.add_argument('--vueltas', type=int, default=5)
    ap.add_argument('--ancho', type=float, default=0.5)
    ap.add_argument('--sep', type=float, default=0.3)
    ap.add_argument('--c', type=float, default=None, help='condensador montado [pF] (por defecto, el E24 que resuena)')
    ap.add_argument('--er', type=float, default=4.5)
    ap.add_argument('--h', type=float, default=1.6)
    ap.add_argument('--maximo', type=float, default=None, help='LF: busca la mayor L con un lado de hasta este valor [mm]')
    ap.add_argument('--lector', type=float, default=None, help='lado de la bobina del lector [mm] (cuadrada)')
    ap.add_argument('--lector-vueltas', type=int, default=3)
    ap.add_argument('--distancias', default='5,10,20,30', help='mm, separadas por comas')
    a = ap.parse_args()
    f = a.frecuencia*1e6
    if a.maximo:
        c = a.c or 1000.0
        L_nec = 1/((2*math.pi*f)**2*c*1e-12)
        mejor = (0.0, None)
        for n in range(1, 41):
            try:
                L = rfid.inductancia_espiral(n, a.maximo, a.ancho, a.sep)
            except ValueError:
                break
            mejor = (L, n) if L > mejor[0] else mejor
        print(f'Con C = {c:g} pF a {a.frecuencia*1e3:g} kHz hace falta L = {L_nec*1e3:.2f} mH.')
        print(f'Una espiral de {a.maximo:g} mm con pista de {a.ancho:g} mm y hueco de {a.sep:g} mm llega a L = {mejor[0]*1e6:.1f} µH con {mejor[1]} vueltas '
              f'({mejor[0]/L_nec*100:.2f} % de lo necesario): {"basta" if mejor[0] >= L_nec else "no llega: hace falta ferrita, hilo bobinado o una C mucho mayor"}.')
        return
    an = rfid.analizar_bobina(a.vueltas, a.lado, a.ancho, a.sep, f, a.er, a.h, c_pF=a.c)
    print(_linea(an))
    for av in an['avisos']:
        print('AVISO:', av)
    if a.lector:
        L1 = rfid.inductancia_espiral(a.lector_vueltas, a.lector, a.ancho*2, a.sep*2)
        an1 = rfid.analizar_bobina(a.lector_vueltas, a.lector, a.ancho*2, a.sep*2, f, a.er, a.h)
        print(f'Lector: {a.lector:g} mm, {a.lector_vueltas} vueltas, L {L1*1e6:.2f} µH, radio medio {an1["radio_medio_mm"]:.1f} mm')
        L2 = an['L_uH']*1e-6
        for z in (float(x) for x in a.distancias.split(',')):
            k = rfid.acoplo(L1, L2, an1['radio_medio_mm'], an['radio_medio_mm'], z, a.lector_vueltas, a.vueltas)
            print(f'  z {z:5.1f} mm: k = {k:.4f}')


if __name__ == '__main__':
    main()
