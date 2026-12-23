"""Placa sintética en Gerber para probar la integración (`antenas/integrar.py`): un módulo con su pin de RF, pistas, masa en las dos caras y vías.

`python -m pruebas.placa_gerber salida.zip [capas]` la escribe para probarla a mano en la interfaz.
"""
import io
import sys
import zipfile

from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union

ANCHO, ALTO = 40.0, 60.0
PIN_RF = (20.0, 38.0)
PADS = [('GND', 17.5, 38.0), ('ANT', 20.0, 38.0), ('GND', 22.5, 38.0), ('3V3', 14.0, 30.0), ('SDA', 14.0, 27.0), ('SCL', 14.0, 24.0),
        ('GND', 26.0, 30.0), ('IRQ', 26.0, 27.0), ('3V3', 8.0, 8.0), ('SDA', 14.0, 8.0), ('SCL', 20.0, 8.0), ('IRQ', 26.0, 8.0), ('GND', 32.0, 8.0)]
PISTAS_SUP = [('3V3', [(14, 30), (8, 24), (8, 8)]), ('SDA', [(14, 27), (11, 24), (11, 12), (14, 8)]), ('SCL', [(14, 24), (14, 14), (20, 8)])]
PISTAS_INF = [('IRQ', [(29, 27), (29, 11)])]
VIAS_IRQ = [(29.0, 27.0), (29.0, 11.0)]
NPTH = [(3.5, 3.5, 3.2), (36.5, 3.5, 3.2)]


def _num(v):
    return str(int(round(v*1e5)))


def _region(p):
    c = list(p.exterior.coords)
    return ['G36*', f'X{_num(c[0][0])}Y{_num(c[0][1])}D02*'] + [f'X{_num(x)}Y{_num(y)}D01*' for x, y in c[1:]] + ['G37*']


def _fichero(regiones=(), pads=(), pistas=(), vias=(), negativos=(), nombres=True):
    out = ['%FSLAX35Y35*%', '%MOMM*%', '%ADD10R,1.0X1.6*%', '%ADD11C,0.25*%', '%ADD12C,0.6*%', '%LPD*%', 'G01*', 'G75*']
    for r in regiones:
        out += _region(r)
    if negativos:
        out.append('%LPC*%')
        for r in negativos:
            out += _region(r)
        out.append('%LPD*%')
    out.append('D11*')
    for _, pts in pistas:
        out.append(f'X{_num(pts[0][0])}Y{_num(pts[0][1])}D02*')
        out += [f'X{_num(x)}Y{_num(y)}D01*' for x, y in pts[1:]]
    for i, (red, x, y) in enumerate(pads):
        if nombres:
            out += [f'%TO.P,U1,{i + 1}*%', f'%TO.N,{red}*%']
        out += ['D10*', f'X{_num(x)}Y{_num(y)}D03*']
    if nombres:
        out.append('%TD*%')
    out.append('D12*')
    out += [f'X{_num(x)}Y{_num(y)}D03*' for x, y in vias]
    return '\n'.join(out + ['M02*', ''])


def ficheros(capas=2, nombres=True, vias_masa=None, alto=None):
    alto = alto or ALTO
    placa = box(0.5, 0.5, ANCHO - 0.5, alto - 0.5)
    vias = vias_masa if vias_masa is not None else [(x, y) for x in range(4, 40, 8) for y in range(16, 60, 7)
                                                    if all(LineString(p).distance(Point(x, y)) > 1.2 for _, p in PISTAS_SUP + PISTAS_INF)
                                                    and all(abs(x - a) > 1.6 or abs(y - b) > 1.8 for _, a, b in PADS)]
    npth = [Point(x, y).buffer(d/2 + 0.4) for x, y, d in NPTH]
    clar_sup = [LineString(p).buffer(0.125 + 0.25) for _, p in PISTAS_SUP + [('IRQ', [(26, 27), (29, 27)]), ('IRQ', [(29, 11), (26, 8)])]]
    clar_sup += [box(x - 0.75, y - 1.05, x + 0.75, y + 1.05) for r, x, y in PADS if r != 'GND']
    viasirq = [Point(v).buffer(0.55) for v in VIAS_IRQ]
    clar_inf = [LineString(p).buffer(0.375) for _, p in PISTAS_INF] + viasirq
    trozos = lambda g: list(getattr(g, 'geoms', [g]))
    f = {'p-F_Cu.gtl': _fichero([placa], PADS, PISTAS_SUP + [('IRQ', [(26, 27), (29, 27)]), ('IRQ', [(29, 11), (26, 8)])], vias + VIAS_IRQ,
                                trozos(unary_union(clar_sup + viasirq + npth)), nombres),
         'p-B_Cu.gbl': _fichero([placa], (), PISTAS_INF, vias + VIAS_IRQ, trozos(unary_union(clar_inf + npth)), nombres),
         'p-F_Mask.gts': _fichero(pads=PADS, nombres=False), 'p-B_Mask.gbs': _fichero(), 'p-F_Paste.gtp': _fichero(pads=PADS, nombres=False)}
    if capas == 4:
        f['p-In1_Cu.g1'] = _fichero([placa], vias=vias, negativos=trozos(unary_union(viasirq + npth)))
        # plano de 3V3: las vías de masa lo atraviesan con su hueco
        f['p-In2_Cu.g2'] = _fichero([placa], negativos=trozos(unary_union(viasirq + npth + [Point(v).buffer(0.5) for v in vias])))
    e = ['%FSLAX35Y35*%', '%MOMM*%', '%ADD10C,0.1*%', 'G01*', 'D10*', 'X0Y0D02*'] + [f'X{_num(x)}Y{_num(y)}D01*' for x, y in ((ANCHO, 0), (ANCHO, alto), (0, alto), (0, 0))]
    f['p-Edge_Cuts.gm1'] = '\n'.join(e + ['M02*', ''])
    todas = vias + VIAS_IRQ
    f['p-PTH.drl'] = '\n'.join(['M48', '; #@! TF.FileFunction,Plated,1,2,PTH', 'FMAT,2', 'METRIC', 'T1C0.300', '%', 'G90', 'G05', 'T1'] + [f'X{x:.3f}Y{y:.3f}' for x, y in todas] + ['M30', ''])
    f['p-NPTH.drl'] = '\n'.join(['M48', '; #@! TF.FileFunction,NonPlated,1,2,NPTH', 'FMAT,2', 'METRIC', 'T1C3.200', '%', 'G90', 'G05', 'T1'] + [f'X{x:.3f}Y{y:.3f}' for x, y, _ in NPTH] + ['M30', ''])
    return {n: t.encode('utf-8') for n, t in f.items()}


def zip_de(fich):
    s = io.BytesIO()
    with zipfile.ZipFile(s, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, b in fich.items():
            z.writestr(n, b)
    return s.getvalue()


if __name__ == '__main__':
    with open(sys.argv[1], 'wb') as fh:
        fh.write(zip_de(ficheros(int(sys.argv[2]) if len(sys.argv) > 2 else 2)))
