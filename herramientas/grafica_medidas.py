"""Dibuja el S11 medido de las seis antenas fabricadas (la gráfica «Qué está medido» de los README).

    python herramientas/grafica_medidas.py        -> docs/capturas/medidas_<es|en>_<claro|oscuro>.png

Lee los .s1p de vna/medidas/, que son locales (no van al repositorio): solo se puede rehacer en el ordenador donde se midió.
"""
import os
import sys

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from antenas import ajuste  # noqa: E402

BANDA = (2400, 2483.5)
# fichero, nombre (es, en); en el orden de la tabla del README
PLACAS = [('sierpinski_2G4_cal_completa', 'Monopolo de Sierpinski', 'Sierpinski monopole'),
          ('dipolo_coaxial_28-11', 'Dipolo recto con coaxial', 'Straight dipole with coax'),
          ('koch_ajustable_28-11', 'Monopolo de Koch', 'Koch monopole'),
          ('yagi_recta_2dir_2G4_cal_completa', 'Yagi recta de 2 directores', 'Straight Yagi, 2 directors'),
          ('parche_pedido_28-11_b', 'Parche rectangular', 'Rectangular patch'),
          ('jpole_koch_28-11', 'J-pole de Koch', 'Koch J-pole')]
TEXTOS = {'es': ('Cubre la banda', 'Banda incompleta', 'No adapta', 'S11 medido [dB]', 'MHz', 'banda de 2,4 GHz'),
          'en': ('Covers the band', 'Partial band', 'Does not match', 'Measured S11 [dB]', 'MHz', '2.4 GHz band')}
TEMAS = {'claro': dict(fondo='#ffffff', texto='#1f2328', sec='#59636e', rejilla='#d8dee4', linea='#2a78d6', banda='#c8892b'),
         'oscuro': dict(fondo='#0d1117', texto='#f0f6fc', sec='#9198a1', rejilla='#30363d', linea='#3987e5', banda='#e0a040')}


def leer(nombre):
    with open(os.path.join(RAIZ, 'vna', 'medidas', nombre + '.s1p'), encoding='utf-8') as fh:
        f, s = ajuste.leer_s1p(fh.read())[:2]
    return np.asarray(f) / 1e6, 20 * np.log10(np.maximum(np.abs(s), 1e-6))


def dibujar(idioma, tema):
    c, t = TEMAS[tema], TEXTOS[idioma]
    fig, ejes = plt.subplots(2, 3, figsize=(10, 5.2), sharex=True, sharey=True, facecolor=c['fondo'])
    for ax, (fichero, es, en) in zip(ejes.flat, PLACAS):
        f, db = leer(fichero)
        en_banda = db[(f >= BANDA[0]) & (f <= BANDA[1])]
        estado = t[0] if en_banda.max() <= -10 else t[1] if en_banda.min() <= -10 else t[2]
        ax.set_facecolor(c['fondo'])
        ax.axvspan(*BANDA, color=c['banda'], alpha=0.25, lw=0)
        ax.axhline(-10, color=c['sec'], lw=1, ls=(0, (4, 3)))
        ax.plot(f, db, color=c['linea'], lw=2, solid_capstyle='round')
        ax.set_xlim(2000, 2700)
        ax.set_ylim(-40, 0)
        ax.set_yticks([-40, -30, -20, -10, 0])
        ax.set_xticks([2000, 2200, 2400, 2600])
        ax.grid(color=c['rejilla'], lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(colors=c['sec'], labelsize=9, length=0)
        for lado in ax.spines.values():
            lado.set_visible(False)
        ax.set_title(es if idioma == 'es' else en, loc='left', color=c['texto'], fontsize=11, fontweight='bold', pad=18)
        ax.text(0, 1.03, estado, transform=ax.transAxes, color=c['sec'], fontsize=9.5, va='bottom')
        print(f'{idioma} {fichero}: peor {en_banda.max():.1f} dB en la banda, mínimo {db.min():.1f} dB en {f[db.argmin()]:.0f} MHz, {estado}')
    ejes[0, 2].text(2388, -38, t[5], color=c['sec'], fontsize=9, ha='right', va='bottom')
    for ax in ejes[:, 0]:
        ax.set_ylabel(t[3], color=c['sec'], fontsize=9.5)
    for ax in ejes[1]:
        ax.set_xlabel(t[4], color=c['sec'], fontsize=9.5)
    fig.tight_layout(h_pad=1.6, w_pad=1.6)
    fig.savefig(os.path.join(RAIZ, 'docs', 'capturas', f'medidas_{idioma}_{tema}.png'), dpi=150, facecolor=c['fondo'])
    plt.close(fig)


if __name__ == '__main__':
    for idioma in TEXTOS:
        for tema in TEMAS:
            dibujar(idioma, tema)
