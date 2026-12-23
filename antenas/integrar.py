"""Integrar una antena en una placa ya hecha, a partir de sus Gerber (web y escritorio).

`cargar(zip)` lee la placa; `calcular(placa, opciones)` coloca la antena en un borde, vacía su zona, traza la línea de 50 Ω desde el
pin de RF y diagnostica; `exportar(placa, opciones)` devuelve los Gerber modificados. Las opciones son un dict JSON (`OPCIONES`), así
que las dos interfaces solo cambian ese dict. El Gerber original no se rehace: se le añade cobre y se le borra **solo masa** (`gerber.anadir`).

Coordenadas: las del Gerber, en mm. La antena se genera en ejes locales: alimentación en (0, 0), borde de la masa en y = 0 y el radiador hacia +y.
"""
import dataclasses
import heapq
import io
import json
import math
import re
import zipfile

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import substring, unary_union
from shapely.strtree import STRtree

from . import gerber, tipos
from .gerber import _piezas
from .i18n import N_, tr
from .materiales import SUSTRATO_POR_DEFECTO, lambda0_mm

TIPOS = ('ifa', 'mifa', 'monopolo_meandro', 'monopolo_recto', 'monopolo_koch')
A_MASA = ('ifa', 'mifa')                 # llevan cortocircuito a masa: en continua el pin de RF queda a masa
OPCIONES = {'f_MHz': 2441.75, 'bw_MHz': 83.5, 'sustrato': SUSTRATO_POR_DEFECTO, 'tipo': 'ifa', 'parametros': {}, 'pad': None, 'cara': 'T',
            'sitio': None, 'hueco': 0.2, 'puntos': None, 'red_pi': True, 'masa': None, 'borrar_rf': False, 'h_ref': 0.2104}
BORDE = 0.5                              # cobre al borde de la placa [mm]
SEP = 0.2                                # separación a cobre ajeno [mm]
VIA_D, VIA_PAD = 0.3, 0.6                # vías nuevas: taladro y pad [mm]
FRANJA = 2.5                             # masa cosida junto a la zona de antena [mm]
MIN_COBRE = 0.15                         # pista o isla más fina que se deja [mm]
_RE_RF = re.compile(r'^(rf|ant|antenna|lora|wifi|ble|gps|gnss)?[_\-/ ]?(ant|rf|rfio|rf_?io|antenna|rf_?out|rf_?in|lna_?in|rfi?_?ant)[_\-]?\d*$', re.I)
_RE_GND = re.compile(r'^/?(a|d|p)?gnd\w*$|^vss\w*$|^ground$|^masa$', re.I)


# ------------------------------------------------------------------ redes
def _conectar(cobres, agujeros):
    """Islas de cobre unidas por los taladros metalizados: [(capa, polígono)] y el número de red de cada una."""
    islas = [(c, p) for c, g in cobres.items() for p in _piezas(g)]
    padre = list(range(len(islas)))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i
    if islas and agujeros:
        arbol = STRtree([p for _, p in islas])
        for a in agujeros:
            toca = arbol.query(a.buffer(0.03), predicate='intersects')
            for j in toca[1:]:
                padre[raiz(int(j))] = raiz(int(toca[0]))
    return islas, [raiz(i) for i in range(len(islas))]


class _Redes:
    def __init__(self, cobres, agujeros):
        self.islas, self.red = _conectar(cobres, agujeros)
        self.arbol = STRtree([p for _, p in self.islas]) if self.islas else None

    def en(self, geom, capa):
        """Red de la isla de la capa que toca geom (la de mayor contacto), o None."""
        if self.arbol is None:
            return None
        c = [int(i) for i in self.arbol.query(geom, predicate='intersects') if self.islas[int(i)][0] == capa]
        if not c:
            return None
        return self.red[c[0] if len(c) == 1 else max(c, key=lambda i: self.islas[i][1].intersection(geom).area)]

    def cobre(self, capa, si=None, no=()):
        return unary_union([p for (c, p), r in zip(self.islas, self.red) if c == capa and (si is None or r in si) and r not in no])


def cargar(datos):
    """Placa lista para trabajar, a partir de los bytes del .zip de Gerber."""
    return preparar(gerber.leer_zip(datos))


def preparar(pl):
    agu = []
    for fich, t in pl['taladros'].items():
        for a in t['agujeros']:
            agu.append({'forma': gerber.forma_taladro(a), 'x': a['x'], 'y': a['y'], 'd': a['d'], 'metal': t['metalizado'],
                        'fichero': fich, 'linea': a['linea']})
    pl['agujeros'] = agu
    pl['redes'] = _Redes({c: pl['capas'][c]['cobre'] for c in pl['orden']}, [a['forma'] for a in agu if a['metal']])
    redes = pl['redes']
    # pads: destellos de las caras exteriores que tienen la máscara abierta (los demás son vías tapadas)
    pads = []
    for cara in 'TB':
        mas = pl['mascara'][cara]
        abierta = mas['cobre'] if mas else None
        vistos = set()
        for x, y, forma, red, pin in pl['capas'][cara]['pads']:
            k = (round(x, 2), round(y, 2))
            if k in vistos or (abierta is not None and not abierta.intersects(Point(x, y))):
                continue
            vistos.add(k)
            pads.append({'x': x, 'y': y, 'cara': cara, 'forma': forma, 'nombre': red, 'pin': pin, 'red': redes.en(Point(x, y).buffer(0.02), cara)})
    for x, y, cara, pin, red in pl.get('pines', []):
        for p in pads:
            if (p['cara'] == cara or cara not in 'TB') and abs(p['x'] - x) < 0.05 and abs(p['y'] - y) < 0.05:
                p['nombre'], p['pin'] = p['nombre'] or red, p['pin'] or pin
    pl['pads'] = pads
    area = {}
    for (_, p), r in zip(redes.islas, redes.red):
        area[r] = area.get(r, 0.0) + p.area
    pl['area_red'] = area
    # masa: la red llamada GND; si el Gerber no trae nombres, la de más cobre
    votos = {}
    for p in pads:
        if p['nombre'] and _RE_GND.match(p['nombre']) and p['red'] is not None:
            votos[p['red']] = votos.get(p['red'], 0) + area.get(p['red'], 0)
    pl['masa_por_nombre'] = bool(votos)
    # planos de otra red (alimentación): grandes y macizos. En la zona de la antena se recortan, como la masa
    pl['planos'] = {i for i, (_, p) in enumerate(redes.islas) if p.area > 0.2*pl['contorno'].area and p.buffer(-1.0).area > 0.6*p.area}
    pl['masa'] = max(votos, key=votos.get) if votos else max(area, key=area.get) if area else None
    pl['pads_arbol'] = STRtree([p['forma'] for p in pads]) if pads else None
    return pl


def pad_en(pl, x, y, cara):
    """Pad de la cara bajo el punto (el más pequeño si hay varios), o None."""
    if pl['pads_arbol'] is None:
        return None
    c = [pl['pads'][int(i)] for i in pl['pads_arbol'].query(Point(x, y).buffer(0.15), predicate='intersects')]
    c = [p for p in c if p['cara'] == cara]
    return min(c, key=lambda p: p['forma'].area) if c else None


def candidatos_rf(pl):
    """Pads cuya red o pin se llama como una salida de antena, si el fichero trae nombres."""
    out, vistos = [], set()
    for p in pl['pads']:
        if p['nombre'] and _RE_RF.match(p['nombre']) and p['red'] != pl['masa']:
            k = (round(p['x'], 1), round(p['y'], 1), p['cara'])
            if k not in vistos:
                vistos.add(k)
                out.append({'x': round(p['x'], 3), 'y': round(p['y'], 3), 'cara': p['cara'], 'nombre': p['nombre'], 'pin': p['pin']})
    return out[:12]


# ------------------------------------------------------------------ línea de 50 Ω
def _k_k(k):
    """K(k)/K(k') con la media aritmético-geométrica."""
    def agm(a, b):
        for _ in range(40):
            a, b = (a + b)/2, math.sqrt(a*b)
        return a
    k = min(max(k, 1e-9), 1 - 1e-12)
    return agm(1, k)/agm(1, math.sqrt(1 - k*k))      # K(k) = π/(2·agm(1, k')), así que el cociente se invierte


def z0_coplanar(w, g, h, er):
    """(Z0, εeff) de una coplanar con masa debajo (Wadell): ancho w, hueco g a cada lado y dieléctrico h, cobre sin grosor."""
    a, b = w, w + 2*g
    q0 = _k_k(a/b)
    q1 = _k_k(math.tanh(math.pi*a/4/h)/math.tanh(math.pi*b/4/h))
    ee = (q0 + er*q1)/(q0 + q1)
    return 60*math.pi/math.sqrt(ee)/(q0 + q1), ee


def ancho_linea(er, h, g):
    """(ancho, εeff) de la línea coplanar de 50 Ω con masa debajo. Una microstrip en 1,6 mm mide 3 mm: no pasa entre los pads."""
    lo, hi = 0.05, 10.0
    for _ in range(60):
        m = (lo + hi)/2
        if z0_coplanar(m, g, h, er)[0] > 50:
            lo = m
        else:
            hi = m
    return lo, z0_coplanar(lo, g, h, er)[1]


def perdida_dB(largo, w, ee, s, f):
    """Pérdida estimada de la línea [dB]: dieléctrico + conductor (sin rugosidad ni máscara)."""
    lam = lambda0_mm(f)
    diel = 27.3*s.er/(s.er - 1)*(ee - 1)/math.sqrt(ee)*s.tand/lam if s.er > 1 else 0.0
    rs = math.sqrt(math.pi*f*4e-7*math.pi/5.8e7)
    return largo*(diel + 8.686*rs/(50*w))


# ------------------------------------------------------------------ colocación
def _a_placa(sitio, desp):
    """Función que lleva una geometría local a la placa. desp: cota del borde de la masa a lo largo de la normal."""
    lado, pos, esp = sitio['lado'], sitio['pos'], -1 if sitio.get('espejo') else 1
    # (x, y) local → placa: columnas de la matriz según el lado hacia el que mira la antena
    ax, ay = {'N': ((1, 0), (0, 1)), 'S': ((-1, 0), (0, -1)), 'E': ((0, -1), (1, 0)), 'O': ((0, 1), (-1, 0))}[lado]
    ox, oy = (pos, desp) if lado == 'N' else (pos, -desp) if lado == 'S' else (desp, pos) if lado == 'E' else (-desp, pos)
    m = [ax[0]*esp, ay[0], ax[1]*esp, ay[1], ox, oy]
    det = m[0]*m[3] - m[1]*m[2]
    inv = [m[3]/det, -m[1]/det, -m[2]/det, m[0]/det]
    inv += [-(inv[0]*ox + inv[1]*oy), -(inv[2]*ox + inv[3]*oy)]
    return (lambda g: affinity.affine_transform(g, m)), (lambda g: affinity.affine_transform(g, inv))


def _borde(contorno, lado):
    x0, y0, x1, y1 = contorno.bounds
    return {'N': y1, 'S': -y0, 'E': x1, 'O': -x0}[lado]


def _sustrato(pl, o):
    s = tipos.sustrato(o['sustrato'])
    if len(pl['orden']) > 2 and s.capas == 2:
        s = dataclasses.replace(s, capas=len(pl['orden']), h_ref=float(o['h_ref']))
    elif len(pl['orden']) == 2 and s.capas > 2:
        s = dataclasses.replace(s, capas=2, h_ref=0.0)
    return s


def _radiador(o, contorno, lado):
    """(radiador local, parámetros) del tipo elegido, dimensionado para la placa puesta con ese lado hacia arriba."""
    x0, y0, x1, y1 = contorno.bounds
    ancho, alto = (x1 - x0, y1 - y0) if lado in 'NS' else (y1 - y0, x1 - x0)
    base = dict(tipos.CATALOGO[o['tipo']].defectos(), integrada=1, placa_x=ancho, placa_y=alto, conector=3)
    p = tipos.dimensionar(o['tipo'], o['f_MHz']*1e6, base, o['sustrato'])
    p.pop('_aviso', None)
    if o['tipo'] == 'mifa':
        # la fórmula se queda en la mitad del brazo (no cuenta el acoplo entre tramos): se escala el diseño simulado de 2,4 GHz
        esc = 2441.75/o['f_MHz']
        p.update(largo_brazo=round(36.225*esc, 3), separacion_toma=round(4.0*esc, 3))
    elif o['tipo'] == 'monopolo_recto':
        # el largo bueno depende del sitio: a 2,4 GHz, 18,5 mm en una esquina y 22,2 en el centro del borde (placas de 40 mm); se arranca en medio
        p['alto'] = round(0.87*p['alto'], 3)
    p.update({k: float(v) for k, v in (o.get('parametros') or {}).items() if k in p})
    return tipos._radiador_monopolo(o['tipo'], p)[0], p


def _colocar(pl, o, rad, sitio):
    """Coloca el radiador tan cerca del borde como quepa. Devuelve (a_placa, a_local, zona, retranqueo) o None si no cabe."""
    dentro = pl['contorno'].buffer(-BORDE, join_style='mitre')
    alto_rad = rad.bounds[3]
    solo = rad.intersection(box(-1e3, 0, 1e3, 1e3))
    b = _borde(pl['contorno'], sitio['lado'])
    x0, y0, x1, y1 = pl['contorno'].bounds
    fondo = (y1 - y0) if sitio['lado'] in 'NS' else (x1 - x0)
    for d in np.arange(BORDE, max(BORDE + 0.1, 0.35*fondo), 0.5):
        ida, vuelta = _a_placa(sitio, b - d - alto_rad)
        if dentro.covers(ida(solo).buffer(-0.01)):
            # un monopolo tiene que asomar de la masa: metido en una ranura de 6 mm no radia (simulado: η 9 %, S11 −0,5 dB)
            l0 = lambda0_mm(o['f_MHz']*1e6)
            m, tira = (max(2.0, l0/60), 3.0) if o['tipo'] in A_MASA else (l0/8, l0/10)
            rx0, rx1 = min(rad.bounds[0], -1.0) - m, max(rad.bounds[2], 1.0) + m
            cont = vuelta(pl['contorno'])
            zona = box(rx0, 0, rx1, 1e3).intersection(cont)
            for resto in _piezas(box(-1e3, 0, 1e3, 1e3).intersection(cont).difference(zona)):
                if resto.bounds[2] - resto.bounds[0] < tira:      # una tira de masa estrecha junto a la antena solo estorba
                    zona = zona.union(resto)
            return ida, vuelta, ida(zona.buffer(0)), float(d)
    return None


def sugerir(pl, opciones, n=4):
    """Los mejores sitios para la antena: donde hay menos cosas que quitar y el pin de RF queda más cerca."""
    o = dict(OPCIONES, **(opciones or {}))
    masa, pad = _masa(pl, o), _pad(pl, o)
    rf = pad['red'] if pad else None
    s = _sustrato(pl, o)
    w = ancho_linea(s.er, s.h_linea, float(o['hueco']))[0]
    llegada = box(-w/2 - 0.4, -(6.8 if o['red_pi'] else 2.5), w/2 + (1.6 if o['red_pi'] else 0.4), 0)     # último tramo de la línea
    tramo, cabe = box(-w/2, llegada.bounds[1], w/2, 0), pl['contorno'].buffer(-BORDE + 0.01, join_style='mitre')
    estorbo = [p for i, ((c, p), r) in enumerate(zip(pl['redes'].islas, pl['redes'].red)) if r != masa and r != rf and i not in pl['planos']]
    estorbo += [p['forma'] for p in pl['pads'] if p['red'] == masa]
    estorbo += [a['forma'] for a in pl['agujeros'] if a['d'] > 0.65 or not a['metal']]
    arbol = STRtree(estorbo) if estorbo else None
    x0, y0, x1, y1 = pl['contorno'].bounds
    out = []
    for lado in 'NSEO':
        try:
            rad, _ = _radiador(o, pl['contorno'], lado)
        except (ValueError, ZeroDivisionError):
            continue
        a, b = (x0, x1) if lado in 'NS' else (y0, y1)
        simetrico = abs(rad.bounds[0] + rad.bounds[2]) < 0.5
        for esp in ((False,) if simetrico else (False, True)):
            for pos in np.linspace(a + 1, b - 1, 30):
                sitio = {'lado': lado, 'pos': round(float(pos), 2), 'espejo': esp}
                c = _colocar(pl, o, rad, sitio)
                if c is None:
                    continue
                ida, _, zona, d = c
                if not cabe.covers(ida(tramo)):          # pegada a una esquina la línea se saldría de la placa
                    continue
                quita = sum(estorbo[int(i)].intersection(zona).area for i in arbol.query(zona, predicate='intersects')) if arbol else 0.0
                feed = ida(Point(0, 0))
                lejos = math.dist((feed.x, feed.y), (pad['x'], pad['y'])) if pad else 0.0
                pegado = 150 if pad and zona.buffer(2).intersects(Point(pad['x'], pad['y'])) else 0      # peor, pero no es un estorbo: puede valer
                paso = ida(llegada)
                choca = sum(estorbo[int(i)].intersection(paso).area for i in arbol.query(paso, predicate='intersects')) if arbol else 0.0
                if pad and paso.buffer(0.8).intersects(Point(pad['x'], pad['y'])):
                    choca += 20
                out.append((quita*3 + pegado + choca*5 + lejos*0.4 + d, quita, sitio))
    out.sort(key=lambda t: t[0])
    buenos = []
    for nota, quita, s in out:
        if all(s['lado'] != q['lado'] or abs(s['pos'] - q['pos']) > 8 for q in buenos):
            buenos.append(dict(s, estorbos_mm2=round(quita, 1)))
        if len(buenos) >= n:
            break
    return buenos


def sitio_en(pl, x, y, espejo=False):
    """Sitio (lado y posición) del borde de la placa más cercano a un punto pinchado."""
    x0, y0, x1, y1 = pl['contorno'].bounds
    lado = min((('N', y1 - y), ('S', y - y0), ('E', x1 - x), ('O', x - x0)), key=lambda t: t[1])[0]
    return {'lado': lado, 'pos': round(x if lado in 'NS' else y, 2), 'espejo': bool(espejo)}


def _masa(pl, o):
    if o.get('masa'):
        x, y = o['masa'][:2]
        for c in ([o['masa'][2]] if len(o['masa']) > 2 else ['T', 'B']):
            r = pl['redes'].en(Point(x, y).buffer(0.05), c)
            if r is not None:
                return r
    return pl['masa']


def _pad(pl, o):
    """Pin de RF elegido: el pad bajo el punto o, si no hay, la pista."""
    if not o.get('pad'):
        return None
    x, y = float(o['pad'][0]), float(o['pad'][1])
    p = pad_en(pl, x, y, o['cara'])
    if p:
        return p
    r = pl['redes'].en(Point(x, y).buffer(0.1), o['cara'])
    if r is None:
        return None
    return {'x': x, 'y': y, 'cara': o['cara'], 'forma': Point(x, y).buffer(0.15), 'nombre': '', 'pin': '', 'red': r}


# ------------------------------------------------------------------ trazado
def _ruta(inicio, fin, libre, prohibido, estrecho, mala, radio):
    """Camino de `inicio` a `fin` con A* en una rejilla, estirado después. Devuelve [(x, y)] o None.

    prohibido: donde no cabe el eje con el ancho de 50 Ω; estrecho: ídem con el ancho del pad, que vale a menos de `radio` del pin.
    mala: donde falta la masa de referencia (se puede pasar, pero cuesta).
    """
    x0, y0, x1, y1 = libre.bounds
    paso = max(0.25, (x1 - x0)/220, (y1 - y0)/220)
    xs, ys = np.arange(x0, x1 + paso, paso), np.arange(y0, y1 + paso, paso)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    for g in (libre, prohibido, estrecho, mala):
        shapely.prepare(g)
    ok = shapely.contains_xy(libre, X, Y)
    cerca = (X - inicio[0])**2 + (Y - inicio[1])**2 < radio**2
    ok &= np.where(cerca, ~shapely.contains_xy(estrecho, X, Y), ~shapely.contains_xy(prohibido, X, Y))
    ok |= (X - inicio[0])**2 + (Y - inicio[1])**2 < (1.5*paso)**2
    ok |= (X - fin[0])**2 + (Y - fin[1])**2 < (1.5*paso)**2
    peso = 1 + 4.0*shapely.contains_xy(mala, X, Y)

    def celda(p):
        return min(max(int(round((p[0] - x0)/paso)), 0), len(xs) - 1), min(max(int(round((p[1] - y0)/paso)), 0), len(ys) - 1)
    a, b = celda(inicio), celda(fin)
    coste, previo, cola = {a: 0.0}, {}, [(0.0, a)]
    pasos = [(i, j, math.hypot(i, j)) for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
    while cola:
        _, c = heapq.heappop(cola)
        if c == b:
            break
        if previo.get(c, (None, 0))[1] == -1:
            continue
        for i, j, l in pasos:
            n = (c[0] + i, c[1] + j)
            if not (0 <= n[0] < len(xs) and 0 <= n[1] < len(ys)) or not ok[n]:
                continue
            g = coste[c] + l*peso[n]
            if g < coste.get(n, 1e18) - 1e-9:
                coste[n], previo[n] = g, (c, 0)
                heapq.heappush(cola, (g + math.hypot(n[0] - b[0], n[1] - b[1]), n))
    else:
        return None
    cam = [b]
    while cam[-1] != a:
        cam.append(previo[cam[-1]][0])
    pts = [inicio] + [(float(xs[i]), float(ys[j])) for i, j in cam[::-1][1:-1]] + [fin]
    bola = Point(inicio).buffer(radio)
    choca = unary_union([prohibido.difference(bola), estrecho.intersection(bola)])
    libre_paso = libre.buffer(paso)
    shapely.prepare(choca)

    def vale(p, q, viejo):
        s = LineString([p, q])
        if s.intersects(choca) or not libre_paso.covers(s):
            return False
        return s.intersection(mala).length <= LineString(viejo).intersection(mala).length + 0.3
    # estirar: de cada punto al más lejano que se ve sin chocar
    out, i = [pts[0]], 0
    while i < len(pts) - 1:
        j = len(pts) - 1
        while j > i + 1 and not vale(pts[i], pts[j], pts[i:j + 1]):
            j -= 1
        out.append(pts[j])
        i = j
    return [(round(x, 3), round(y, 3)) for x, y in out]


def _tira(linea, w):
    return linea.buffer(w/2, cap_style='flat', join_style='round') if linea.length > 1e-6 else Polygon()


# ------------------------------------------------------------------ red en π
def _red_pi(w, g):
    """Red en π en ejes locales, sobre el último tramo recto: componentes 0402 (Z1 en serie, Z2 y Z3 a masa)."""
    y0, sep, a, b = -3.6, 0.48, 0.5, 0.55
    comp = [{'ref': 'Z1', 'valor': '0 Ω', 'pads': [box(-b/2, y0 + s*sep - a/2, b/2, y0 + s*sep + a/2) for s in (-1, 1)]}]
    xa = w/2 - 0.1
    for ref, y in (('Z2', y0 - 1.5), ('Z3', y0 + 1.5)):
        comp.append({'ref': ref, 'valor': tr('sin montar'), 'pads': [box(xa - a/2, y - b/2, xa + a/2, y + b/2), box(xa + 2*sep - a/2, y - b/2, xa + 2*sep + a/2, y + b/2)]})
    return comp, box(-w, y0 - sep + a/2, w, y0 + sep - a/2)


# ------------------------------------------------------------------ cálculo
def calcular(pl, opciones=None):
    """Todo lo que hay que dibujar, comprobar y exportar para unas opciones. Las claves que empiezan por `_` son geometrías.

    Sin `sitio` prueba los mejores (`sugerir`) hasta dar con uno sin problemas graves.
    """
    o = dict(OPCIONES, **(opciones or {}))
    if not o.get('sitio') and _pad(pl, o) is not None:
        primero, sitios = None, sugerir(pl, o, 6)
        limpios = [q for q in sitios if q['estorbos_mm2'] < 0.1]
        for sitio in (limpios or sitios[:1])[:4]:          # si todos pisan algo no hay nada que buscar: se enseña el menos malo
            r = calcular(pl, dict(o, sitio=sitio))
            primero = primero or r
            if r['ok']:
                break
        else:
            r = primero
        if r is not None:
            r['opciones'] = dict(o, sitio=r['sitio'])
            return r
    s = _sustrato(pl, o)
    masa, pad = _masa(pl, o), _pad(pl, o)
    r = {'opciones': o, 'diagnostico': [], 'info': {}, '_masa': masa, '_pad': pad, '_sustrato': s, 'ok': False}
    diag = r['diagnostico']

    def di(nivel, codigo, titulo, detalle, solucion='', donde=None):
        diag.append({'nivel': nivel, 'codigo': codigo, 'titulo': titulo, 'detalle': detalle, 'solucion': solucion,
                     'donde': None if donde is None else [round(float(v), 2) for v in donde]})
    f = o['f_MHz']*1e6
    lam = lambda0_mm(f)
    cara, ref = o['cara'], pl['orden'][1] if o['cara'] == 'T' else pl['orden'][-2]
    r['_ref'] = ref
    for a in pl['avisos']:
        di('aviso', 'lectura', tr('Al leer los archivos'), a)
    _diagnostico_placa(pl, o, masa, ref, lam, di)
    # antena
    sitio = o.get('sitio')
    if not sitio:
        sug = sugerir(pl, o, 1)
        sitio = sug[0] if sug else {'lado': 'N', 'pos': sum(pl['contorno'].bounds[::2])/2, 'espejo': False}
    r['sitio'] = sitio = {k: sitio.get(k) for k in ('lado', 'pos', 'espejo')}
    try:
        rad, p = _radiador(o, pl['contorno'], sitio['lado'])
    except ValueError as ex:
        di('grave', 'tamano', tr('La antena no cabe'), str(ex), tr('Prueba con la F invertida en meandro, con otro borde de la placa o con otra antena.'))
        return r
    col = _colocar(pl, o, rad, sitio)
    r['parametros'] = {k: v for k, v in p.items() if isinstance(v, (int, float))}
    if col is None:
        di('grave', 'tamano', tr('La antena no cabe en ese sitio'),
           tr('Mide {0:.1f} × {1:.1f} mm y se sale de la placa.', rad.bounds[2] - rad.bounds[0], rad.bounds[3]),
           tr('Muévela, cambia de borde o elige una antena más pequeña (la F invertida en meandro es la más compacta).'))
        return r
    ida, vuelta, zona, retr = col
    w, ee = ancho_linea(s.er, s.h_linea, float(o['hueco']))
    g = float(o['hueco'])
    feed = ida(Point(0, 0))
    r.update({'_zona': zona, '_radiador': ida(rad), '_ida': ida, '_vuelta': vuelta, 'alimentacion': [round(feed.x, 3), round(feed.y, 3)]})
    r['info'] = {'antena_mm': [round(rad.bounds[2] - rad.bounds[0], 1), round(rad.bounds[3], 1)], 'ancho_linea_mm': round(w, 2), 'hueco_mm': round(g, 2),
                 'h_ref_mm': round(s.h_linea, 3), 'retranqueo_mm': round(retr, 1)}
    if retr > BORDE + 2:
        di('aviso', 'retranqueo', tr('La antena queda apartada del borde'), tr('Está a {0:.1f} mm del borde de la placa: cerca del centro radia peor.', retr),
           tr('Muévela a una zona donde el borde sea recto.'), (feed.x, feed.y))
    rf = pad['red'] if pad else None
    if rf == masa:
        di('grave', 'pin_masa', tr('Ese pin está unido a masa'), tr('El punto elegido es de la misma red que la masa.'),
           tr('Elige otro pin o, si la masa detectada no es la correcta, indica cuál es.'), (pad['x'], pad['y']))
        return r
    _zona_ocupada(pl, o, zona, masa, rf, di)
    if pad is None:
        di('info', 'falta_pin', tr('Falta el pin de RF'), tr('Pincha en el pad de la salida de antena del chip o del módulo.'))
        return r
    if zona.intersects(Point(pad['x'], pad['y'])):
        di('grave', 'pin_en_zona', tr('El pin de RF está dentro de la zona de la antena'), tr('Ahí no puede haber masa ni componentes.'), tr('Mueve la antena a otro sitio.'), (pad['x'], pad['y']))
        return r
    _construir(pl, o, r, s, w, g, ee, rad, p, di)
    return r


def _diagnostico_placa(pl, o, masa, ref, lam, di):
    """Problemas de la propia placa, antes de poner la antena."""
    x0, y0, x1, y1 = pl['contorno'].bounds
    lado = max(x1 - x0, y1 - y0)
    if not pl['masa_por_nombre'] and not o.get('masa'):
        di('info', 'masa_supuesta', tr('Masa deducida'), tr('El Gerber no trae los nombres de las redes: se toma como masa la red con más cobre.'),
           tr('Comprueba que la masa pintada es la buena; si no, usa «Indicar la masa».'))
    if lado < lam/4:
        di('aviso', 'placa_pequena', tr('Placa pequeña para esta frecuencia'),
           tr('El lado mayor mide {0:.0f} mm y λ/4 son {1:.0f} mm. La masa es la otra mitad de la antena: habrá menos eficiencia y menos banda.', lado, lam/4),
           tr('Agranda la placa, sube de frecuencia o usa una antena externa con conector.'))
    cob = pl['redes'].cobre(ref, si=(masa,))
    pct = 100*cob.area/pl['contorno'].area
    if pct < 50:
        di('aviso', 'masa_pobre', tr('Poca masa en la capa de referencia'), tr('Solo cubre el {0:.0f} % de la placa.', pct),
           tr('Rellena de masa la cara opuesta a la línea y pasa las pistas a la otra cara.'))
    # pistas largas que cortan la masa de referencia: una ranura de más de λ/10 radia o desvía la corriente de retorno
    cortes = []
    for (c, p), red in zip(pl['redes'].islas, pl['redes'].red):
        if c == ref and red != masa:
            b = p.bounds
            l = math.hypot(b[2] - b[0], b[3] - b[1])
            if l > lam/8 and p.area < 0.25*(b[2] - b[0] + 0.5)*(b[3] - b[1] + 0.5) + 2*l:
                cortes.append((l, p.representative_point()))
    if cortes:
        cortes.sort(key=lambda t: -t[0])
        di('aviso', 'masa_cortada', tr('Pistas que cortan la masa'),
           tr('Pistas de más de {1:.0f} mm en la capa de masa: {0} (la mayor, {2:.0f} mm). Cada una abre una ranura: la corriente de la antena tiene que rodearla.', len(cortes), lam/8, cortes[0][0]),
           tr('Pásalas a la otra cara, o únelas con saltos cortos, y cose la masa con vías a los dos lados.'), (cortes[0][1].x, cortes[0][1].y))
    # islas de masa sueltas: cobre que no toca ningún pad
    con_pad = {p['red'] for p in pl['pads']}
    sueltas = [(p.area, p.representative_point()) for (c, p), red in zip(pl['redes'].islas, pl['redes'].red)
               if red not in con_pad and red != masa and 4 < p.area < 0.2*pl['contorno'].area and max(p.bounds[2] - p.bounds[0], p.bounds[3] - p.bounds[1]) > lam/20]
    if sueltas:
        sueltas.sort(key=lambda t: -t[0])
        di('aviso', 'cobre_suelto', tr('Cobre sin conectar'), tr('Islas de cobre que no están unidas a nada: {0} (la mayor, {1:.0f} mm²). Pueden resonar cerca de la antena.', len(sueltas), sueltas[0][0]),
           tr('Únelas a masa con vías o bórralas.'), (sueltas[0][1].x, sueltas[0][1].y))


def _zona_ocupada(pl, o, zona, masa, rf, di):
    ajeno = []
    for i, ((c, p), red) in enumerate(zip(pl['redes'].islas, pl['redes'].red)):
        if red != masa and i not in pl['planos'] and not (red == rf and o['borrar_rf']) and p.intersects(zona):
            q = p.intersection(zona)
            if q.area > 0.01:
                ajeno.append((q.area, q.representative_point()))
    comp = [p for p in pl['pads'] if p['forma'].intersects(zona) and not (p['red'] == rf and o['borrar_rf'])]
    nombres = sorted({p['pin'].rsplit('_', 1)[0] for p in comp if p['pin'] and not p['pin'].startswith('PAD')})
    if comp:
        q = comp[0]
        di('grave', 'componentes_en_zona', tr('Hay componentes en la zona de la antena'),
           tr('Pads dentro de la zona: {0}', len(comp)) + (' (' + ', '.join(nombres[:8]) + ')' if nombres else '') + '.',
           tr('Mueve la antena a un borde libre o mueve esos componentes en tu programa de diseño.'), (q['x'], q['y']))
    elif ajeno:
        ajeno.sort(key=lambda t: -t[0])
        di('grave', 'pistas_en_zona', tr('Hay pistas en la zona de la antena'), tr('Cobre que no es masa: {0} pistas o islas ({1:.1f} mm²).', len(ajeno), sum(a for a, _ in ajeno)),
           tr('Mueve la antena o lleva esas pistas por otro lado: el programa solo quita masa.'), (ajeno[0][1].x, ajeno[0][1].y))
    malos = [a for a in pl['agujeros'] if a['forma'].intersects(zona) and not (a['metal'] and pl['redes'].en(a['forma'], 'T') in ((masa, rf) if o['borrar_rf'] else (masa,)))]
    if malos and not comp:
        di('grave' if any(a['metal'] for a in malos) else 'aviso', 'taladros_en_zona', tr('Hay taladros en la zona de la antena'),
           tr('Taladros que no son vías de masa: {0}.', len(malos)), tr('Un tornillo metálico junto a la antena la desintoniza: usa uno de plástico o mueve la antena.'), (malos[0]['x'], malos[0]['y']))


def _construir(pl, o, r, s, w, g, ee, rad, p, di):
    """Línea, masa, vías y red en π. Deja en r las geometrías por capa: `_quitar`, `_poner`, `_final`."""
    masa, pad, ref, cara = r['_masa'], r['_pad'], r['_ref'], o['cara']
    zona, ida, f = r['_zona'], r['_ida'], o['f_MHz']*1e6
    lam, redes, cont = lambda0_mm(f), pl['redes'], pl['contorno']
    rf = pad['red']
    # solo se trabaja alrededor de la antena, el pin y la línea: en una placa grande y llena ahorra varios segundos
    ventana = unary_union([zona, pad['forma']] + [Point(q) for q in (o.get('puntos') or [])]).envelope.buffer(12, join_style='mitre')

    def cobre(capa, **k):
        return redes.cobre(capa, **k).intersection(ventana)
    viejo = {c: cobre(c, si=(rf,)) for c in pl['orden']}
    borrar = {c: (viejo[c].difference(pad['forma'].buffer(0.01)) if o['borrar_rf'] else Polygon()) for c in pl['orden']}
    ajeno = {c: cobre(c, no=(masa, rf)) for c in pl['orden']}
    resto_rf = viejo[cara].difference(pad['forma'].buffer(0.05))
    if resto_rf.area > 0.3 and not o['borrar_rf']:
        di('aviso', 'pin_ocupado', tr('El pin de RF ya está conectado a algo'), tr('Tiene {0:.0f} mm² de cobre más: quizá otra antena, un conector o una red de adaptación. Con las dos conectadas ninguna adaptará.', resto_rf.area),
           tr('Elige como inicio la salida de esa red, o marca «Quitar el cobre antiguo de RF».'), (pad['x'], pad['y']))
    # obstáculos en la cara de la línea
    pads_masa = [q['forma'] for q in pl['pads'] if q['red'] == masa and q['cara'] == cara and q['forma'].intersects(ventana)]
    agu = [a['forma'].buffer(0.15) for a in pl['agujeros'] if a['forma'].intersects(ventana) and not a['forma'].intersects(pad['forma']) and not a['forma'].within(zona)]
    duro = unary_union([ajeno[cara]] + pads_masa + agu)
    lado_pad = min(pad['forma'].bounds[2] - pad['forma'].bounds[0], pad['forma'].bounds[3] - pad['forma'].bounds[1])
    wn = max(min(lado_pad, w), MIN_COBRE)
    final_recto = 6.5 if o['red_pi'] else 2.0
    dentro = cont.buffer(-(BORDE + w/2), join_style='mitre').intersection(ventana)
    corto = None
    if o['tipo'] in A_MASA:
        d, wc = p['separacion_toma'], p['ancho_corto']
        corto = box(-d - wc/2, -tipos.PROFUNDIDAD_CORTO, -d + wc/2, 0.01)
    veda = [zona]
    if corto is not None:
        veda.append(ida(corto).buffer(w/2 + g))
    veda = unary_union(veda)
    pre = ida(Point(0, -final_recto))
    feed = tuple(r['alimentacion'])
    prohibido = unary_union([duro.buffer(w/2 + SEP), veda.buffer(w/2)])
    estrecho = unary_union([duro.buffer(wn/2 + MIN_COBRE), veda])
    masa_ref = cobre(ref, si=(masa,))
    mala = cont.intersection(ventana).difference(masa_ref.buffer(0.3).buffer(-0.3))
    ini = (pad['x'], pad['y'])
    if o.get('puntos') is None:
        pts = _ruta(ini, (pre.x, pre.y), dentro, prohibido, estrecho, mala, 3.0)
        if pts is None:
            di('aviso', 'sin_ruta', tr('No se encuentra camino para la línea'), tr('Con {0:.2f} mm de ancho no pasa entre las pistas y los componentes: se dibuja recta para que la muevas.', w),
               tr('Mueve los puntos de la línea, acerca la antena al pin, baja el hueco de la línea o usa una placa de 4 capas (la línea mide unos 0,4 mm).'), ini)
            pts = [ini, (pre.x, pre.y)]
        medios = pts[1:-1]
    else:
        medios = [(float(a), float(b)) for a, b in o['puntos']]
    camino = [ini] + medios + [(pre.x, pre.y), feed]
    camino = [camino[0]] + [q for q0, q in zip(camino, camino[1:]) if math.dist(q0, q) > 0.05]
    eje = LineString(camino)
    r['puntos'] = [[round(a, 3), round(b, 3)] for a, b in medios]
    r['camino'] = [[round(a, 3), round(b, 3)] for a, b in camino]
    # ancho del pad hasta que cabe la línea entera (como mucho 4 mm)
    s_n = 0.0
    if wn < w - 0.02 or _tira(eje, w).buffer(MIN_COBRE).intersects(duro):
        for t in np.arange(0.0, min(4.0, eje.length - final_recto) + 0.01, 0.25):
            s_n = float(t)
            if not _tira(substring(eje, s_n, eje.length), w).buffer(SEP - 0.02).intersects(duro):
                break
    s_n = max(s_n, 0.0)
    fina, ancha = substring(eje, 0, s_n), substring(eje, max(s_n - 0.01, 0), eje.length)
    linea = unary_union([_tira(fina, wn), _tira(ancha, w)])
    pasillo = unary_union([_tira(fina, wn + 2*g), _tira(ancha, w + 2*g)])
    toca = linea.buffer(MIN_COBRE - 0.01).intersection(unary_union([ajeno[cara]] + agu))
    if toca.area > 1e-3:
        q = toca.representative_point()
        di('grave', 'linea_choca', tr('La línea toca otra pista o un taladro'), tr('Hay menos de {0:.2f} mm de separación.', MIN_COBRE), tr('Mueve los puntos de la línea o la antena.'), (q.x, q.y))
    # pads de masa a los que la línea quitaría el cobre
    for q in pads_masa:
        if q.intersection(linea.buffer(MIN_COBRE - 0.01)).area > 1e-3:
            c = q.representative_point()
            di('grave', 'linea_choca', tr('La línea pisa un pad de masa'), tr('Hay menos de {0:.2f} mm de separación.', MIN_COBRE), tr('Mueve los puntos de la línea o la antena.'), (c.x, c.y))
            break
    if not cont.buffer(-BORDE + 0.02).covers(linea):
        di('grave', 'linea_fuera', tr('La línea se sale de la placa'), tr('Tiene que quedar a {0:.1f} mm del borde.', BORDE), tr('Mueve los puntos de la línea.'))
    if linea.intersection(zona).area > w*0.05 + 0.02:
        di('grave', 'linea_en_zona', tr('La línea cruza la zona de la antena'), tr('Solo puede entrar por el punto de alimentación.'), tr('Mueve los puntos de la línea.'))
    # masa nueva: franja junto a la zona y lados de la línea, en la cara de la línea; relleno bajo la línea en la de referencia
    zx0, _, zx1, _ = r['_vuelta'](zona).bounds
    franja = ida(box(zx0, -FRANJA, zx1, 0))
    lados = _tira(ancha, w + 2*g + 3.0)
    componentes, corte = ([], None)
    libre_pi = Polygon()
    pads_pi = []
    if o['red_pi']:
        componentes, corte = _red_pi(w, g)
        for c in componentes:
            c['pads'] = [ida(q) for q in c['pads']]
            pads_pi += c['pads']
        corte = ida(corte)
        linea = linea.difference(corte)
        libre_pi = unary_union([c['pads'][0] for c in componentes[1:]]).buffer(SEP, join_style='mitre')
        lados = unary_union([lados, ida(box(-w/2 - g - 0.6, -6.2, w/2 + 2.4, -1.0))])
        for c in componentes:
            for q in c['pads']:
                if q.buffer(MIN_COBRE).intersects(duro):
                    di('grave', 'red_pi', tr('No cabe la red en π'), tr('El sitio de {0} pisa otro cobre o un pad.', c['ref']), tr('Mueve la antena o quita la red en π.'), (q.centroid.x, q.centroid.y))
                    break
    borde_ok = cont.buffer(-BORDE, join_style='mitre')
    # el pie del radiador puede ser más ancho que la línea: su masa también se aparta (salvo en el cortocircuito a masa)
    pie = ida((rad if corto is None else rad.difference(corto.buffer(0.01))).intersection(box(-1e3, -1e3, 1e3, 1.0)).buffer(max(g, 0.3)))
    quitar = {c: unary_union([zona] + ([pasillo, libre_pi, pie] if c == cara else []) + ([borrar[c]] if o['borrar_rf'] else [])) for c in pl['orden']}
    if corto is not None:
        quitar[cara] = quitar[cara].difference(ida(corto).buffer(0.001))
    nuevo_masa = {c: Polygon() for c in pl['orden']}
    hueco_ajeno = {c: unary_union([ajeno[c], viejo[c].difference(borrar[c])]).buffer(SEP + 0.05) for c in pl['orden']}
    npth = unary_union([a['forma'].buffer(0.3) for a in pl['agujeros'] if not a['metal']])
    nuevo_masa[cara] = unary_union([franja, lados]).difference(unary_union([quitar[cara], hueco_ajeno[cara], npth])).intersection(borde_ok)
    nuevo_masa[ref] = unary_union([franja, _tira(eje, w + 2*g + 6*min(s.h_linea, 1.0))]).difference(unary_union([zona, hueco_ajeno[ref], npth])).intersection(borde_ok)
    masa_fin = {c: unary_union([cobre(c, si=(masa,)).difference(quitar[c]), nuevo_masa[c]]) for c in pl['orden']}
    masa_fin = {c: q.buffer(-MIN_COBRE/2 + 0.01).buffer(MIN_COBRE/2 - 0.01) if c in (cara, ref) else q for c, q in masa_fin.items()}
    # vías nuevas
    vias, quitar_planos = _vias(pl, o, r, eje, s_n, w, g, zx0, zx1, corto, masa_fin, ajeno, viejo, borrar, lam, ee, unary_union(pads_pi) if pads_pi else Polygon())
    for c, q in quitar_planos.items():
        quitar[c] = unary_union([quitar[c], q])
    discos = unary_union([Point(v).buffer(VIA_PAD/2, 16) for v in vias]) if vias else Polygon()
    # el cobre nuevo de masa que no toca masa de verdad (ni por una vía) sobra
    agu_masa = [a['forma'] for a in pl['agujeros'] if a['metal']] + [Point(v).buffer(VIA_D/2) for v in vias]
    for c in (cara, ref):
        vieja = cobre(c, si=(masa,)).difference(quitar[c])
        arbol = STRtree(agu_masa) if agu_masa else None
        piezas = []
        for q in _piezas(nuevo_masa[c]):
            if q.area < 0.3 or q.buffer(-MIN_COBRE/2).is_empty:
                continue
            if q.buffer(0.01).intersection(vieja).area > 0.002 or (arbol is not None and any(
                    redes.en(agu_masa[int(i)], 'T') == masa or int(i) >= len(agu_masa) - len(vias) for i in arbol.query(q, predicate='contains'))):
                piezas.append(q)
        nuevo_masa[c] = unary_union(piezas) if piezas else Polygon()
    poner = {c: nuevo_masa[c] for c in pl['orden']}
    poner[cara] = unary_union([poner[cara], linea, r['_radiador'], discos] + pads_pi)
    if ref != cara:
        poner[ref] = unary_union([poner[ref], discos])
    # nunca se borra cobre ajeno ni el pad de RF (si estorba, ya se ha avisado)
    planos = {c: unary_union([q for i, (k, q) in enumerate(redes.islas) if k == c and i in pl['planos'] and redes.red[i] not in (masa, rf)]) for c in pl['orden']}
    guarda = {c: unary_union([ajeno[c].difference(planos[c].intersection(zona)), viejo[c].difference(borrar[c])]) for c in pl['orden']}
    for c in pl['orden']:
        if c in (cara, ref) or c not in quitar_planos:
            quitar[c] = quitar[c].difference(guarda[c].buffer(0.002))
        quitar[c] = quitar[c].intersection(pl['capas'][c]['cobre'].intersection(ventana).buffer(0.05))
    r['_quitar'], r['_poner'] = quitar, poner
    r['_final'] = {c: unary_union([pl['capas'][c]['cobre'].difference(quitar[c]), poner[c]]) for c in pl['orden']}
    r['_vias'], r['_componentes'], r['_linea'], r['_eje'] = vias, componentes, linea, eje
    r['_taladros_fuera'] = [a for a in pl['agujeros'] if a['metal'] and a['forma'].intersects(zona) and redes.en(a['forma'], 'T') in (masa, rf if o['borrar_rf'] else masa)]
    r['componentes'] = [{'ref': c['ref'], 'valor': c['valor'], 'x': round(sum(q.centroid.x for q in c['pads'])/2, 2), 'y': round(sum(q.centroid.y for q in c['pads'])/2, 2)} for c in componentes]
    _diagnostico_linea(pl, o, r, s, w, g, ee, eje, s_n, wn, mala, masa_fin, ref, lam, di)
    for d in verificar(pl, r):
        di(*d)
    r['ok'] = not any(d['nivel'] == 'grave' for d in r['diagnostico'])


def _vias(pl, o, r, eje, s_n, w, g, zx0, zx1, corto, masa_fin, ajeno, viejo, borrar, lam, ee, pads_pi):
    """Vías de masa: a lo largo de la línea, en la franja junto a la antena y en el cortocircuito de la F invertida."""
    cara, ref, ida = o['cara'], r['_ref'], r['_ida']
    paso = min(3.0, lam/math.sqrt(ee)/20)
    cand = []
    if corto is not None:
        c = corto.centroid
        cand += [ida(Point(c.x + dx, -1.2)) for dx in (0, -1.0, 1.0)]
    n = max(2, int((zx1 - zx0)/paso))
    cand += [ida(Point(x, -1.0)) for x in np.linspace(zx0 + 0.8, zx1 - 0.8, n)]
    off, t = w/2 + g + 0.55, s_n + 0.6
    while t < eje.length - 0.8:
        a, m, b = eje.interpolate(t - 0.05), eje.interpolate(t), eje.interpolate(t + 0.05)
        l = math.dist((a.x, a.y), (b.x, b.y)) or 1
        nx, ny = -(b.y - a.y)/l, (b.x - a.x)/l
        cand += [Point(m.x + k*nx*off, m.y + k*ny*off) for k in (1, -1)]
        t += paso
    interiores = [c for c in pl['orden'] if c not in (cara, ref)]
    prohibe = {c: unary_union([ajeno[c], viejo[c].difference(borrar[c])]) for c in pl['orden']}
    exterior = {c: unary_union([prohibe[c]]).buffer(VIA_PAD/2 + SEP) for c in (cara, ref)}
    taladros = STRtree([a['forma'] for a in pl['agujeros']]) if pl['agujeros'] else None
    pads = [q['forma'] for q in pl['pads']]
    arbol_pads = STRtree(pads) if pads else None
    donde = {c: masa_fin[c].buffer(-(VIA_PAD/2 - 0.05)) for c in (cara, ref)}
    dentro = pl['contorno'].buffer(-(BORDE + VIA_PAD/2))
    for q in list(exterior.values()) + list(donde.values()) + [dentro]:
        shapely.prepare(q)
    puestas, planos = [], {}
    for q in cand:
        if not dentro.covers(q) or any(e.intersects(q) for e in exterior.values()) or not all(d.covers(q) for d in donde.values()):
            continue
        disco = q.buffer(VIA_PAD/2 + 0.1)
        if any(math.dist((q.x, q.y), v) < 1.1 for v in puestas) or pads_pi.intersects(disco):
            continue
        if taladros is not None and len(taladros.query(q.buffer(VIA_D/2 + 0.45), predicate='intersects')):
            continue
        if arbol_pads is not None and len(arbol_pads.query(disco, predicate='intersects')):      # una vía en un pad se traga el estaño
            continue
        vale, corta = True, {}
        for c in interiores:
            if not prohibe[c].intersects(q.buffer(VIA_PAD/2 + SEP)):
                continue
            # un plano de alimentación entero se perfora con su hueco; una pista no se toca
            plano = [z for z in _piezas(prohibe[c]) if z.contains(q.buffer(1.0))]
            if plano:
                corta[c] = q.buffer(VIA_D/2 + 0.3)
            else:
                vale = False
        if vale:
            puestas.append((round(q.x, 3), round(q.y, 3)))
            for c, z in corta.items():
                planos[c] = unary_union([planos.get(c, Polygon()), z])
    return puestas, planos


def _diagnostico_linea(pl, o, r, s, w, g, ee, eje, s_n, wn, mala, masa_fin, ref, lam, di):
    largo = eje.length
    perd = perdida_dB(largo, w, ee, s, o['f_MHz']*1e6)
    r['info'].update({'largo_linea_mm': round(largo, 1), 'perdida_dB': round(perd, 2), 'vias': len(r['_vias']), 'largo_lambda': round(largo*math.sqrt(ee)/lam, 2)})
    if perd > 0.5:
        di('aviso', 'linea_larga', tr('Línea larga'), tr('Mide {0:.0f} mm y pierde unos {1:.1f} dB, a la ida y a la vuelta.', largo, perd), tr('Acerca la antena al pin de RF.'))
    r['_eje_malo'] = Polygon()
    falta = _tira(eje, w + 2*s.h_linea).difference(masa_fin[ref].buffer(0.02))
    falta = unary_union([q for q in _piezas(falta.buffer(-0.05).buffer(0.05)) if q.area > 0.15]) if falta.area > 0.15 else Polygon()
    if falta.area > 0.15:
        q = max(_piezas(falta), key=lambda z: z.area).representative_point()
        di('aviso', 'masa_bajo_linea', tr('Falta masa debajo de la línea'),
           tr('Hay {0:.1f} mm² sin masa bajo la línea: pistas de la otra cara que la cruzan. En ese punto deja de ser de 50 Ω.', falta.area),
           tr('Lleva esas pistas por otro lado o mueve la línea; si no hay más remedio, crúzala en perpendicular.'), (q.x, q.y))
    if s_n > 0.5 and wn < w - 0.05:
        di('info', 'linea_fina', tr('Tramo estrecho junto al pin'), tr('Los primeros {0:.1f} mm van a {1:.2f} mm de ancho en vez de {2:.2f} para caber.', s_n, wn, w),
           '' if s_n < lam/20 else tr('Es largo para esta frecuencia: revisa si puedes despejar esa zona.'), (eje.coords[0][0], eje.coords[0][1]))
    if len(r['_vias']) < 4:
        di('aviso', 'pocas_vias', tr('Pocas vías de masa'), tr('Solo han cabido {0} junto a la antena y la línea.', len(r['_vias'])), tr('Añade vías de masa a mano junto al borde de la zona de la antena.'))
    if o['tipo'] in A_MASA:
        di('info', 'continua', tr('La antena va a masa en continua'), tr('La F invertida une el pin de RF a masa. Si el chip tiene tensión continua en ese pin, hace falta un condensador en serie.'),
           tr('Monta un condensador de 100 pF en Z1 en lugar de 0 Ω.') if o['red_pi'] else tr('Activa la red en π y monta un condensador de 100 pF en Z1.'))
    metal = [q for q in pl['pads'] if q['forma'].area > 25 and r['_zona'].distance(q['forma']) < lam/20]
    if metal:
        di('aviso', 'metal_cerca', tr('Pieza metálica cerca de la antena'), tr('Hay un pad de {0:.0f} mm² a {1:.1f} mm de la zona: un portapilas, un blindaje o un conector alto la desintoniza.', metal[0]['forma'].area, r['_zona'].distance(metal[0]['forma'])),
           tr('Aleja la antena de esa pieza y simula con ella puesta.'), (metal[0]['x'], metal[0]['y']))
    if o['tipo'] not in A_MASA:
        di('aviso', 'monopolo_placa', tr('Un monopolo depende mucho de tu placa'),
           tr('En simulación a 2,4 GHz, el mismo monopolo se ha movido un 20 % en frecuencia según el tamaño de la placa y el sitio, y en placas de 85 mm o más no ha cubierto la banda.'),
           tr('Usa la F invertida, que ha cubierto la banda en todas las placas simuladas, o simula este monopolo en el programa de escritorio antes de fabricar.'))
    di('info', 'sin_simular', tr('Medidas sin simular'), tr('El largo de la antena es una estimación: con tu placa, la batería y la caja la frecuencia puede moverse más de un 10 %.'),
       tr('Simúlala en el programa de escritorio y mide la primera placa antes de fabricar más.'))


# ------------------------------------------------------------------ comprobación
def verificar(pl, r, cobres=None):
    """Compara las redes de antes y después: que no haya cortos ni pistas cortadas y que el pin llegue a la antena."""
    fin = cobres or r['_final']
    o, masa, rf = r['opciones'], r['_masa'], r['_pad']['red']
    fuera = {(a['fichero'], a['linea']) for a in r['_taladros_fuera']}
    agu = [a['forma'] for a in pl['agujeros'] if a['metal'] and (a['fichero'], a['linea']) not in fuera] + [Point(v).buffer(VIA_D/2) for v in r['_vias']]
    despues = fin
    if o['red_pi'] and r['_componentes']:
        z1 = r['_componentes'][0]['pads']          # para comprobar el camino, Z1 montado
        despues = dict(fin, **{o['cara']: unary_union([fin[o['cara']], unary_union(z1).convex_hull])})
    nuevas = _Redes(despues, agu)
    out, mezcla, parte = [], {}, {}
    for p in pl['pads']:
        if p['red'] is None or (o['borrar_rf'] and p['red'] == rf and p is not r['_pad']):
            continue
        n = nuevas.en(Point(p['x'], p['y']).buffer(0.02), p['cara'])
        if n is None:
            n = nuevas.en(p['forma'], p['cara'])
        mezcla.setdefault(n, {})[p['red']] = p
        parte.setdefault(p['red'], {})[n] = p
    juntas = {masa, rf} if o['tipo'] in A_MASA else set()
    for n, viejas in mezcla.items():
        if n is not None and len(viejas) > 1 and not set(viejas) <= juntas:
            q = next(p for red, p in viejas.items() if red != masa)
            out.append(('grave', 'corto', tr('Se unen dos redes que estaban separadas'), tr('El cambio crea un cortocircuito.'), tr('Mueve la línea o la antena.'), (q['x'], q['y'])))
            break
    for red, trozos in parte.items():
        if len(trozos) > 1:
            q = list(trozos.values())[-1]
            out.append(('grave', 'cortada', tr('Un pad pierde su conexión'), tr('Al quitar masa, {0} se queda suelto.', q['pin'] or tr('un pad')), tr('Mueve la línea o la antena.'), (q['x'], q['y'])))
            break
    rad = r['_radiador'].representative_point().buffer(0.05)
    pad = r['_pad']
    if nuevas.en(rad, o['cara']) != nuevas.en(Point(pad['x'], pad['y']).buffer(0.02), o['cara']):
        out.append(('grave', 'abierta', tr('El pin no llega a la antena'), tr('La línea está cortada en algún punto.'), tr('Mueve los puntos de la línea.'), (pad['x'], pad['y'])))
    return out


# ------------------------------------------------------------------ exportar
LEEME = N_("""{titulo}
Chirptenna {version} · {url}

Qué se ha hecho
  - Antena: {antena}, para {f} MHz, en el borde {lado} de la placa.
  - Línea de 50 Ω: {w} mm de ancho, hueco de {g} mm, {l} mm de largo, sobre un dieléctrico de {h} mm (εr {er}).
  - {vias} vías de masa nuevas en «{taladros}» (súbelo con los demás taladros; va dentro del .zip).
  - Se ha quitado la masa de la zona de la antena en todas las capas y {quitadas} vías que había en ella.
  - El resto de tus archivos no cambia. El original no se ha tocado: guárdalo.
{red}
Antes de fabricar
  1. Abre el .zip en un visor de Gerber y mira las dos caras y los taladros alrededor de la antena y de la línea.
  2. Este cambio no está en tu esquema ni en tu diseño: para la versión definitiva, cópialo (antena.dxf ayuda).
  3. No se ha pasado el DRC de tu programa: solo las comprobaciones de Chirptenna.
  4. El pin elegido tiene que ser de 50 Ω. Muchos chips necesitan antes su propia red (mira la hoja de datos); los módulos suelen darla hecha.
  5. {simulado}
  6. Sin metal, batería ni cables sobre la zona de la antena, por ninguna cara.

Avisos
{avisos}
""")
RED_PI = N_("""  - Red en π (0402): monta 0 Ω en Z1 y deja Z2 y Z3 sin montar. Sirven para corregir la antena después de medirla.
""")
LADOS = {'N': N_('superior'), 'S': N_('inferior'), 'E': N_('derecho'), 'O': N_('izquierdo')}
TALADROS_NUEVOS = 'Drill_PTH_Chirptenna.DRL'


def ficheros_modificados(pl, r):
    """{nombre: bytes} con todos los ficheros: los que cambian, cambiados, y los demás tal cual."""
    if '_final' not in r:
        raise ValueError(tr('Falta elegir el pin de RF o la antena no cabe: no hay nada que exportar.'))
    fich = dict(pl['ficheros'])
    for c in pl['orden']:
        g = pl['capas'][c]
        pasos = [(a, q) for a, q in (('quitar', r['_quitar'][c]), ('poner', r['_poner'][c])) if q.area > 1e-4]
        if pasos:
            fich[g['nombre']] = gerber.anadir(g['texto'], pasos).encode('utf-8')
    cara = r['opciones']['cara']
    if r['_componentes']:
        pads = unary_union([q for c in r['_componentes'] for q in c['pads']])
        for que, crece in (('mascara', 0.05), ('pasta', 0.0)):
            g = pl[que][cara]
            if g:
                fich[g['nombre']] = gerber.anadir(g['texto'], [('poner', pads.buffer(crece, join_style='mitre'))]).encode('utf-8')
    por_fich = {}
    for a in r['_taladros_fuera']:
        por_fich.setdefault(a['fichero'], []).append(a['linea'])
    for n, lineas in por_fich.items():
        fich[n] = gerber.quitar_taladros(pl['taladros'][n]['texto'], lineas).encode('utf-8')
    if r['_vias']:
        prim = pl['capas']['T']['nombre']
        fich[prim[:prim.rfind('/') + 1] + TALADROS_NUEVOS] = gerber.escribir_taladros(r['_vias'], VIA_D).encode('utf-8')
    return fich


def comprobar_exportado(pl, r, fich):
    """Vuelve a leer lo exportado y repite la comprobación de redes con lo que de verdad se va a fabricar."""
    otra = gerber.interpretar(fich)
    cobres = {c: otra['capas'][c]['cobre'] for c in otra['orden']}
    dif = sum(cobres[c].symmetric_difference(r['_final'][c]).area for c in pl['orden'])
    n = sum(len(t['agujeros']) for t in otra['taladros'].values())
    esperados = len(pl['agujeros']) - len(r['_taladros_fuera']) + len(r['_vias'])
    out = verificar(pl, r, cobres)
    if dif > 0.02*max(1.0, sum(q.length for q in r['_poner'].values()))*0.05 + 0.5 or n != esperados:
        out.append(('grave', 'relectura', tr('Los archivos exportados no coinciden con el dibujo'), tr('Diferencia de {0:.2f} mm² y {1} taladros en lugar de {2}.', dif, n, esperados), '', None))
    return out


def exportar(pl, opciones, nombre='placa', simulado=None, forzar=False):
    """(bytes del .zip de entrega, resumen). Se niega si hay problemas graves, salvo `forzar`."""
    from . import __version__
    r = calcular(pl, opciones)
    graves = [d for d in r['diagnostico'] if d['nivel'] == 'grave']
    if '_final' not in r or (graves and not forzar):
        raise ValueError(tr('No se exporta: {0}', '; '.join(d['titulo'] for d in graves) or tr('falta elegir el pin de RF')))
    fich = ficheros_modificados(pl, r)
    mal = comprobar_exportado(pl, r, fich)
    if mal and not forzar:
        raise ValueError(tr('No se exporta: {0}', '; '.join(m[2] for m in mal)))
    o, inf = r['opciones'], r['info']
    dentro, fuera = io.BytesIO(), io.BytesIO()
    with zipfile.ZipFile(dentro, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, b in fich.items():
            z.writestr(n, b)
    antena = tr(tipos.CATALOGO[o['tipo']].nombre).split(' (')[0]
    avisos = '\n'.join(f"  - {d['titulo']}: {d['detalle']} {d['solucion']}".rstrip() for d in r['diagnostico'] if d['nivel'] in ('grave', 'aviso')) or '  -'
    texto = tr(LEEME, titulo=nombre, version=__version__, url='https://github.com/sqtactical/chirptenna', antena=antena, f=f"{o['f_MHz']:g}", lado=tr(LADOS[r['sitio']['lado']]),
               w=inf['ancho_linea_mm'], g=inf['hueco_mm'], l=inf['largo_linea_mm'], h=inf['h_ref_mm'], er=r['_sustrato'].er, vias=len(r['_vias']), taladros=TALADROS_NUEVOS,
               quitadas=len(r['_taladros_fuera']), red=tr(RED_PI) if r['_componentes'] else '', avisos=avisos,
               simulado=simulado or tr('Las medidas de la antena no están simuladas: son un punto de partida.'))
    with zipfile.ZipFile(fuera, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{nombre}_gerber.zip', dentro.getvalue())
        z.writestr('LEEME.txt', texto)
        z.writestr('integracion.json', json.dumps(dict(o, sitio=r['sitio'], puntos=r['puntos']), ensure_ascii=False, indent=2, default=float))
        d = _dxf(r)
        if d:
            z.writestr('antena.dxf', d)
    return fuera.getvalue(), {'nombre': nombre, 'vias': len(r['_vias']), 'info': inf}


def _dxf(r):
    """Cobre nuevo en DXF, para copiarlo en el diseño original. None si no hay ezdxf."""
    try:
        import ezdxf
    except ImportError:
        return None
    doc = ezdxf.new('R2010')
    doc.units = 4
    m = doc.modelspace()
    nombres = {'T': 'F_Cu', 'B': 'B_Cu'}

    def pinta(geom, capa):
        for q in _piezas(geom):
            for anillo in [q.exterior] + list(q.interiors):
                m.add_lwpolyline([(x, y) for x, y in anillo.coords], close=True, dxfattribs={'layer': capa})
    for c, q in r['_poner'].items():
        pinta(q, nombres.get(c, f'In{c - 1}_Cu' if isinstance(c, int) else str(c)))
    pinta(r['_zona'], 'Zona_sin_cobre')
    for x, y in r['_vias']:
        m.add_circle((x, y), VIA_D/2, dxfattribs={'layer': 'Vias'})
    s = io.StringIO()
    doc.write(s)
    return s.getvalue().encode('utf-8')


# ------------------------------------------------------------------ dibujo (SVG)
def _d(geom, tol=0.01):
    partes = []
    for q in _piezas(geom.simplify(tol) if tol else geom):
        for anillo in [q.exterior] + list(q.interiors):
            c = list(anillo.coords)[:-1]
            partes.append('M' + 'L'.join(f'{x:.2f} {y:.2f}' for x, y in c) + 'Z')
    return ''.join(partes)


def _ruta_svg(clase, geom, tol=0.01):
    return f'<path class="{clase}" d="{_d(geom, tol)}"/>' if geom is not None and not geom.is_empty else ''


def dibujo_placa(pl, opciones=None):
    """La placa original: {'svg': grupos por capa, 'caja': [x0, y0, x1, y1]} en mm, con y hacia arriba (el visor lo voltea)."""
    o = dict(OPCIONES, **(opciones or {}))
    masa = _masa(pl, o)
    out = [_ruta_svg('pcb', pl['contorno'], 0)]
    for c in reversed(pl['orden']):
        cl = {'T': 'sup', 'B': 'inf'}.get(c, 'int')
        out.append(f'<g class="capa {cl}">' + _ruta_svg('masa', pl['redes'].cobre(c, si=(masa,)), 0.02) + _ruta_svg('pista', pl['redes'].cobre(c, no=(masa,)))
                   + (_ruta_svg('pad', unary_union([p['forma'] for p in pl['pads'] if p['cara'] == c])) if c in ('T', 'B') else '') + '</g>')
    out.append(_ruta_svg('taladro', unary_union([a['forma'] for a in pl['agujeros']])))
    return {'svg': ''.join(out), 'caja': [round(v, 2) for v in pl['contorno'].bounds]}


def dibujo_antena(r):
    """Lo nuevo: zona, cobre añadido, vías, red en π y marcas del diagnóstico."""
    out = []
    if '_zona' in r:
        out.append(_ruta_svg('zona', r['_zona'], 0))
    if '_poner' in r:
        cara = r['opciones']['cara']
        out.append(_ruta_svg('borrado', r['_quitar'][cara]))
        out.append(_ruta_svg('masa-nueva', r['_poner'][cara].difference(unary_union([r['_linea'], r['_radiador']]))))
        out.append(_ruta_svg('linea', r['_linea'], 0))
    if '_radiador' in r:
        out.append(_ruta_svg('radiador', r['_radiador'], 0))
    if r.get('_componentes'):
        out.append(_ruta_svg('pad-nuevo', unary_union([q for c in r['_componentes'] for q in c['pads']]), 0))
    if r.get('_vias'):
        out.append(_ruta_svg('via', unary_union([Point(v).buffer(VIA_D/2) for v in r['_vias']]), 0))
    if r.get('_pad'):
        out.append(_ruta_svg('pin', r['_pad']['forma'].buffer(0.15)))
    return ''.join(out)


def publico(r):
    """El resultado sin geometrías, con el dibujo: lo que se manda a la interfaz."""
    d = {k: v for k, v in r.items() if not k.startswith('_')}
    d['dibujo'] = dibujo_antena(r)
    p = r.get('_pad')
    d['pin'] = None if not p else {'x': round(p['x'], 3), 'y': round(p['y'], 3), 'nombre': p['nombre'], 'pin': p['pin']}
    return d


def resumen_placa(pl, opciones=None):
    """Lo que se enseña al cargar: medidas, capas, pines de RF propuestos y dibujo."""
    x0, y0, x1, y1 = pl['contorno'].bounds
    return {'ancho': round(x1 - x0, 2), 'alto': round(y1 - y0, 2), 'capas': len(pl['orden']), 'pads': len(pl['pads']), 'taladros': len(pl['agujeros']),
            'con_nombres': any(p['nombre'] for p in pl['pads']), 'pines_rf': candidatos_rf(pl), 'avisos': pl['avisos'], **dibujo_placa(pl, opciones)}
