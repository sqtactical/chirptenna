"""Seis tipos planares nuevos (23-11, sin validar hasta que se simulen y se midan): dipolo plegado, Moxon, log-periódica, antena de ranura, espiral
y torniquete. Todos de una o dos caras de cobre sobre una sola placa plana.

Las tres primeras se alimentan por una línea de 50 Ω desde el borde inferior (F.Cu) sobre una tira de masa (B.Cu), como el resto de dipolos
antipodales del proyecto: cada mitad de un elemento cuelga de una cara. La ranura va en la masa, alimentada por una microstrip que la cruza. La
espiral y el torniquete se alimentan con un puerto vertical en el centro («pasante», cable soldado por detrás), igual que el panel de dipolos.

Las fórmulas de tamaño (`estimar_f_*`) no están calibradas: hay que centrar simulando (herramientas/barrido.py --centrar).
"""
import math

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from . import geometria as g
from . import ajuste, conector
from .materiales import C0, ancho_microstrip, eps_eff_microstrip
from .modelo import Antena
from .i18n import tr

BORDE_COBRE = 0.5
K_PLEGADO = 1.0           # f simulada / f de un dipolo recto de la misma longitud: sin calibrar
K_MOXON = 1.0             # A = 0,477 λ efectiva (Moxon de hilo en el aire): sin calibrar
K_LPDA = 1.0              # centro de la banda: λg/4 = media geométrica de los brazos extremos: sin calibrar
K_RANURA = 1.2            # la ranura de λ0/(2√((εr+1)/2)) resuena un ~20 % alta (herramientas/topologias.py, 08-11)
K_ESPIRAL = 2.375         # f de diseño / frecuencia con circunferencia exterior = λ efectiva: radio 27,7 mm a 2,44 GHz (razón axial 0,9 dB con la bobina; 24-11)
K_TORNIQUETE = 55200.0    # f [MHz] = K / largo del brazo [mm] (GPS L1: 35 mm; herramientas/topologias.py)
PAD_VIVO = 3.0
TALADRO_COAX = 1.2


def _info(contorno, extra):
    x0, y0, x1, y1 = contorno.bounds
    extra.update({'placa_mm': [round(x1 - x0, 2), round(y1 - y0, 2)], 'area_placa_cm2': round(contorno.area/100, 2),
                  'f_sin_cortar_MHz': None, 'ajuste': None})
    extra.setdefault('avisos', [])
    return extra


def _placa_por_linea(sup, inf, p):
    """Contorno que envuelve el cobre con el margen, sin salir por debajo del borde del conector, y el cobre recortado a 0,5 mm del borde."""
    margen = p.get('margen_borde', 2.0)
    a_min = conector.ANCHO_MINIMO[conector.tipo(p)]
    contorno = g.contorno_placa([unary_union([sup, inf]).buffer(margen), g.rectangulo(-a_min/2, 0, a_min/2, 6.0)],
                                int(p.get('contorno', 1)), recorte=(-1e4, 0, 1e4, 1e4))
    interior = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    return contorno, sup.intersection(interior), inf.intersection(interior)


def _puerto_linea(w50):
    return {'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, 2.0), 'ancho_linea': w50}


# ------------------------------------------------------------------ dipolo plegado
def estimar_f_plegado(p, eps):
    """Dipolo plegado de largo `largo`: media onda efectiva (el lazo no cambia mucho la resonancia respecto a un dipolo recto)."""
    return K_PLEGADO*C0/(2*p['largo']*1e-3*math.sqrt(eps))


def generar_plegado(p, s, eps):
    """Dipolo plegado antipodal: el conductor inferior (alimentado) lleva su mitad derecha en F.Cu y la izquierda en B.Cu; el superior, entero en
    B.Cu, se cierra con el extremo izquierdo en B.Cu y el derecho por una vía a la mitad de F.Cu. Impedancia ≈ 4 × la del dipolo (~290 Ω):
    un transformador λg/4 de `z_transformador` Ω la lleva a 50 Ω. Queda un cortocircuito en continua entre el vivo y la masa."""
    from . import tipos
    L, sep, wp = p['largo'], p['separacion'], max(p['ancho_pista'], 1.2)         # la vía pide ≥ 1,2 mm de pista
    w50 = ancho_microstrip(50, s.er, s.h)
    zt = max(p['z_transformador'], 55.0)
    wT = ancho_microstrip(zt, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    avisos = []
    if p['ancho_pista'] < 1.2:
        avisos.append(tr('La pista se sube a 1,2 mm: la vía de cierre del lazo necesita ese ancho.'))
    f_est = tipos.estimar_f('dipolo_plegado', p, s.nombre)
    lam0 = C0/f_est*1e3
    l_t = lam0/math.sqrt(eps_eff_microstrip(s.er, s.h, wT))/4
    y_a = BORDE_COBRE + p['largo_alimentacion']
    y_d = y_a + l_t                                                    # el conductor alimentado
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_a), g.rectangulo(-wT/2, y_a, wT/2, y_d + wp/2),
                       g.rectangulo(0.0, y_d - wp/2, L/2, y_d + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wp/2),
                       g.rectangulo(-L/2, y_d - wp/2, 0.0, y_d + wp/2),
                       g.rectangulo(-L/2, y_d - wp/2, -L/2 + wp, y_d + sep + wp/2),
                       g.rectangulo(-L/2, y_d + sep - wp/2, L/2, y_d + sep + wp/2),
                       g.rectangulo(L/2 - wp, y_d - wp/2, L/2, y_d + sep + wp/2)])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    info = _info(contorno, {'hueco_minimo_mm': round(max(sep - wp, 0.2), 2), 'pista_minima_mm': round(min(w50, wT, wp), 3),
                            'radiador_mm': [round(L, 2), round(sep + wp, 2)], 'transformador_mm': round(l_t, 2), 'avisos': avisos})
    return Antena(tipo='dipolo_plegado', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50),
                  vias=[(L/2 - wp/2, y_d)], info=info)


# ------------------------------------------------------------------ dipolo de bigotes (abanico)
K_BIGOTES = 1.0           # f simulada / f de un dipolo recto con el largo del brazo central: sin calibrar


def estimar_f_bigotes(p, eps):
    """Como un dipolo recto de brazos de largo `largo_brazo` (el central, que es recto, y los demás de igual largo de pista)."""
    return K_BIGOTES*C0/(2*2*p['largo_brazo']*1e-3*math.sqrt(eps))


def perfil_giro(u, perfil, k):
    """Cómo se reparte el giro a lo largo del bigote: función creciente de u = s/L ∈ [0, 1] con g(0) = 0 y g(1) = 1.
    4 = recto (sin giro: abanico de rayos rectos).
    0 = lineal (el rumbo cambia a ritmo constante: arco circular); 1 = potencia u^k (k > 1 curva tarde, k < 1 curva pronto);
    2 = exponencial (e^(k·u) − 1)/(e^k − 1) (curva tarde y de golpe); 3 = logarítmica ln(1 + k·u)/ln(1 + k) (curva pronto y se endereza)."""
    u = np.asarray(u, dtype=float)
    k = max(float(k), 0.05)
    perfil = int(perfil or 0)
    if perfil == 4:          # rectos: cada bigote sale con su ángulo y no gira (la curvatura no cuenta)
        return np.zeros_like(u)
    if perfil == 1:
        return u**k
    if perfil == 2:
        return np.expm1(k*u)/np.expm1(k)
    if perfil == 3:
        return np.log1p(k*u)/np.log1p(k)
    return u


def _bigote(n_paso, nivel, signo, p):
    """Polilínea (n, 2) de un bigote que arranca en el origen. `nivel` ∈ [0, 1] (0 = el central, recto; 1 = el más exterior), `signo` ±1 (arriba/abajo).
    El rumbo parte de nivel·abanico/2 y gira otros nivel·curvatura grados a lo largo del brazo (con el reparto de `perfil_giro`),
    siempre alejándose del eje."""
    if nivel <= 0:
        f_largo = 1.0
    elif nivel >= 1:
        f_largo = float(p.get('largo_exterior', 1.0))
    else:        # intermedios (solo con 5): propio si se pide, si no a medio camino entre el central y el exterior
        f_int = float(p.get('largo_intermedio', 0.0) or 0.0)
        f_largo = f_int if f_int > 0 else 1 + (float(p.get('largo_exterior', 1.0)) - 1)*nivel
    L = p['largo_brazo']*f_largo
    n = max(int(L/0.25), 8)
    s = np.linspace(0, L, n + 1)
    fi = np.radians(signo*nivel*(p['abanico']/2 + p['curvatura']*perfil_giro(s/L, p.get('perfil', 0), p.get('exponente', 2.0))))
    x = np.concatenate([[0.0], np.cumsum(np.cos(fi[1:])*np.diff(s))])
    y = np.concatenate([[0.0], np.cumsum(np.sin(fi[1:])*np.diff(s))])
    return np.column_stack([x, y])


def generar_bigotes(p, s, eps):
    """Dipolo antipodal de «bigotes de gato»: `brazos` (2 a 6) por lado desde el punto de alimentación, simétrico en x (derecha en F.Cu, izquierda en B.Cu) y en y. Con número
    impar hay un central recto y pares de bigotes arriba y abajo cada vez más abiertos y curvados (3: uno arriba y otro abajo; 5: dos); con número
    par no hay central y el más cercano al eje sale ya abierto (2: uno arriba y otro abajo; 4 y 6: dos y tres pares). Sin central, el largo del
    más exterior es `largo_brazo`·`largo_exterior`. Línea de 50 Ω
    por el boom, como el dipolo."""
    n_b = int(p['brazos'])
    w, wc = p['ancho_pista'], 0.2
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    mitad = n_b//2          # pares (arriba y abajo); con número impar hay además un central recto
    arm = [_bigote(0, 0.0, 1, p)] if n_b % 2 else []
    for k in range(1, mitad + 1):
        for sg in (1, -1):
            arm.append(_bigote(0, k/mitad, sg, p))
    # el abanico baja por debajo del punto de alimentación: el boom llega hasta él con el margen del borde
    y_min = min(float(a[:, 1].min()) for a in arm) - w/2
    y_d = BORDE_COBRE + p['largo_alimentacion'] - min(y_min, 0.0)
    brazos_der = unary_union([g.engordar(a + [0.0, y_d], w) for a in arm])
    brazos_izq = affinity.scale(brazos_der, xfact=-1, yfact=1, origin=(0, y_d))
    cierra = lambda geo: geo.buffer(wc).buffer(-wc)       # cierra las rendijas más estrechas que ~0,4 mm entre bigotes que arrancan juntos
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + w/2), cierra(brazos_der)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + w/2), cierra(brazos_izq)])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    tips = sorted((a[-1, 1] for a in arm))
    sep_tip = float(min(np.diff(tips))) if len(tips) > 1 else 99.0
    x0, y0, x1, y1 = unary_union([brazos_der, brazos_izq]).bounds
    info = _info(contorno, {'hueco_minimo_mm': round(max(sep_tip - w, 0.4), 2), 'pista_minima_mm': round(min(w50, w), 3),
                            'radiador_mm': [round(x1 - x0, 2), round(y1 - y0, 2)], 'avisos': []})
    return Antena(tipo='dipolo_bigotes', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno,
                  puerto={'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, y_d), 'ancho_linea': w50}, vias=[], info=info)


# ------------------------------------------------------------------ Moxon
def estimar_f_moxon(p, eps):
    """El ancho A de un Moxon es ~0,477 λ efectiva (la forma de las colas ajusta el resto)."""
    return K_MOXON*0.477*C0/(p['ancho']*1e-3*math.sqrt(eps))


def generar_moxon(p, s, eps):
    """Rectángulo de Moxon: el elemento excitado (delante, hacia +y) y el reflector (detrás) tienen colas dobladas una hacia la otra, separadas
    `hueco`. El excitado es un dipolo antipodal (derecha en F.Cu, izquierda en B.Cu); el reflector, entero en B.Cu y unido a la tira de masa por
    donde la cruza la línea. Haz hacia +y, unos 6 dBi en el aire."""
    A, B, C, D, wp = p['ancho'], p['cola_excitado'], p['hueco'], p['cola_reflector'], p['ancho_pista']
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    frontal = int(p.get('alimentacion', 0) or 0) == 1
    if frontal:     # el excitado va primero (junto al conector) y el reflector detrás, aislado: la línea no lo cruza. El haz sale hacia −y.
        y_d = BORDE_COBRE + p['largo_alimentacion']
        y_r = y_d + B + C + D
    else:
        y_r = BORDE_COBRE + p['largo_alimentacion']
        y_d = y_r + D + C + B
    zt = float(p.get('z_transformador', 0) or 0)
    if zt > 0:      # transformador λg/4 justo antes del dipolo: la R del Moxon en FR4 sale baja (15–25 Ω) y Zt = √(50·R)
        from . import tipos
        wT = ancho_microstrip(max(zt, 20.0), s.er, s.h)
        l_t = C0/tipos.estimar_f('moxon', p, s.nombre)*1e3/math.sqrt(eps_eff_microstrip(s.er, s.h, wT))/4
        l_t = min(l_t, y_d - BORDE_COBRE - 1.0)
        linea = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d - l_t), g.rectangulo(-wT/2, y_d - l_t, wT/2, y_d + wp/2)])
    else:
        linea = g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + wp/2)
    wb = max(wb, (wT if zt > 0 else 0) + 3*s.h)
    # Geometría ampliada (1-12): pistas distintas para el excitado y el reflector (0 = `ancho_pista`) y colas inclinadas hacia el eje
    wd = float(p.get('ancho_excitado', 0) or 0) or wp
    wr = float(p.get('ancho_reflector', 0) or 0) or wp
    tg = math.tan(math.radians(float(p.get('angulo_colas', 0) or 0)))      # > 0: las puntas de las colas se acercan al eje
    sg = 1 if frontal else -1       # sentido de las colas del excitado (hacia el reflector); las del reflector, al contrario
    xd, xr = A/2 - B*tg, A/2 - D*tg
    if frontal:
        sup = unary_union([linea, g.engordar([(0.0, y_d), (A/2, y_d), (xd, y_d + B)], wd)])
        inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wd/2),
                           g.engordar([(-xr, y_r - D), (-A/2, y_r), (A/2, y_r), (xr, y_r - D)], wr),
                           g.engordar([(0.0, y_d), (-A/2, y_d), (-xd, y_d + B)], wd)])
    else:
        sup = unary_union([linea, g.engordar([(0.0, y_d), (A/2, y_d), (xd, y_d - B)], wd)])
        inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wd/2),
                           g.engordar([(-xr, y_r + D), (-A/2, y_r), (A/2, y_r), (xr, y_r + D)], wr),
                           g.engordar([(0.0, y_d), (-A/2, y_d), (-xd, y_d - B)], wd)])
    avisos_director = []
    if int(p.get('director', 0) or 0) == 1:
        if frontal:     # delante del excitado, con la alimentación frontal, estaría la línea de 50 Ω: la barra la cruzaría
            avisos_director.append(tr('Con la alimentación frontal no cabe el director: la línea de 50 Ω pasa por delante del excitado.'))
        else:           # barra aislada (B.Cu) delante del excitado, en el lado contrario al reflector; no cruza la línea (termina en el excitado)
            Ld = float(p.get('largo_director', 0) or 0) or 0.95*A
            y_dir = y_d + float(p.get('separacion_director', 15.0)) + wd/2
            inf = unary_union([inf, g.engordar([(-Ld/2, y_dir), (Ld/2, y_dir)], wd)])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    info = _info(contorno, {'hueco_minimo_mm': round(C, 2), 'pista_minima_mm': round(min(w50, wp, wd, wr), 3),
                            'radiador_mm': [round(A + wp, 2), round(abs(y_d - y_r) + wp, 2)], 'avisos': avisos_director})
    return Antena(tipo='moxon', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


# ------------------------------------------------------------------ log-periódica
def _brazos_lpda(p):
    """Largos de los brazos de menor a mayor (el menor, junto al conector) y posición y de cada elemento."""
    n, tau, sigma = int(p['elementos']), p['tau'], p['sigma']
    largos = [p['largo_brazo']*tau**(n - 1 - k) for k in range(n)]
    ys = [BORDE_COBRE + p['largo_alimentacion']]
    for k in range(n - 1):
        ys.append(ys[-1] + 4*sigma*largos[k])           # separación d = 2σ · (largo total del elemento)
    return largos, ys


def estimar_f_lpda(p, eps):
    """Centro geométrico de la banda: λg/4 = media geométrica del brazo mayor y el menor."""
    largos, _ = _brazos_lpda(p)
    return K_LPDA*C0/(4*math.sqrt(largos[0]*largos[-1])*1e-3*math.sqrt(eps))


def generar_lpda(p, s, eps):
    """Matriz log-periódica de dipolos antipodales: dos tiras (F.Cu y B.Cu, la línea de 50 Ω) y un dipolo por elemento, cada mitad en su cara, con
    el lado cambiado de un elemento al siguiente (inversión de fase). El elemento menor queda junto al conector; el haz sale hacia él (−y)."""
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    wp = p['ancho_pista']
    largos, ys = _brazos_lpda(p)
    avisos = []
    sup, inf = [g.rectangulo(-w50/2, BORDE_COBRE, w50/2, ys[-1] + wp/2)], [g.rectangulo(-wb/2, BORDE_COBRE, wb/2, ys[-1] + wp/2)]
    for k, (La, y) in enumerate(zip(largos, ys)):
        lado = 1 if k % 2 == 0 else -1
        sup.append(g.rectangulo(0.0, y - wp/2, lado*La, y + wp/2))
        inf.append(g.rectangulo(0.0, y - wp/2, -lado*La, y + wp/2))
    for k in range(len(ys) - 1):
        if ys[k + 1] - ys[k] - wp < 1.0:
            avisos.append(tr('Los elementos {0} y {1} quedan a menos de 1 mm: baja σ o sube el largo.', k + 1, k + 2))
    contorno, sup, inf = _placa_por_linea(unary_union(sup), unary_union(inf), p)
    f_bajo, f_alto = (K_LPDA*C0/(4*La*1e-3*math.sqrt(eps))/1e6 for La in (largos[-1], largos[0]))
    info = _info(contorno, {'hueco_minimo_mm': round(max(min(b - a - wp for a, b in zip(ys[:-1], ys[1:])), 0.3), 2),
                            'pista_minima_mm': round(min(w50, wp), 3), 'radiador_mm': [round(2*largos[-1], 2), round(ys[-1] - ys[0] + wp, 2)],
                            'banda_estimada_MHz': [round(f_bajo), round(f_alto)], 'avisos': avisos})
    return Antena(tipo='lpda', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


# ------------------------------------------------------------------ ranura
def estimar_f_ranura(p, er):
    return K_RANURA*C0/(2*p['largo_ranura']*1e-3*math.sqrt((er + 1)/2))


def generar_ranura(p, s, eps):
    """Ranura de λ/2 en la masa (B.Cu) y una microstrip (F.Cu) que la cruza y acaba en un stub abierto. Radia por las dos caras (bidireccional)."""
    ls, ws, stub, xoff = p['largo_ranura'], p['ancho_ranura'], p['largo_stub'], p['desplazamiento']
    gx = gy = ls*p['lado_masa']
    w50 = ancho_microstrip(50, s.er, s.h)
    masa = g.rectangulo(-gx/2, -gy/2, gx/2, gy/2).buffer(-BORDE_COBRE, join_style='mitre').difference(g.rectangulo(-ls/2, -ws/2, ls/2, ws/2))
    linea = g.rectangulo(xoff - w50/2, -gy/2 + BORDE_COBRE, xoff + w50/2, ws/2 + stub)
    contorno = g.rectangulo(-gx/2, -gy/2, gx/2, gy/2)
    puerto = {'borde': (xoff, -gy/2), 'direccion': (0, 1), 'alimentacion': (xoff, -gy/2 + BORDE_COBRE), 'ancho_linea': w50,
              'largo_linea_mm': gy/2 - ws/2}
    avisos = [] if gx > 1.2*ls else [tr('La masa es pequeña frente a la ranura: sube el lado de la masa.')]
    return Antena(tipo='antena_ranura', parametros=dict(p), capas={'F.Cu': linea, 'B.Cu': masa}, ajuste=ajuste.vacio(),
                  radiador=linea, contorno=contorno, zona_libre=contorno, puerto=puerto,
                  info=_info(contorno, {'hueco_minimo_mm': ws, 'pista_minima_mm': round(w50, 3), 'radiador_mm': [round(ls, 2), ws],
                                        'avisos': avisos}))


# ------------------------------------------------------------------ ranura anular
K_RANURA_ANULAR = 1.2     # como la ranura recta: la formula de λ0/√((εr+1)/2) se queda corta un ~20 % (sin calibrar para el anillo)


def estimar_f_ranura_anular(p, er):
    """Circunferencia media del anillo = una longitud de onda de ranura: 2π·r = K·λ0/√((εr+1)/2)."""
    return K_RANURA_ANULAR*C0/(2*math.pi*p['radio']*1e-3*math.sqrt((er + 1)/2))


def generar_ranura_anular(p, s, eps):
    """Anillo sin cobre en la masa (B.Cu) y una microstrip (F.Cu) que lo cruza por abajo y acaba en un stub abierto dentro de la isla. Radia por las
    dos caras con polarización lineal. La isla del centro se une a la masa con dos puentes finos en los nulos del campo."""
    rm, ws, stub, margen = p['radio'], p['ancho_ranura'], p['largo_stub'], max(p['margen_masa'], 6*s.h)
    ro, ri = rm + ws/2, rm - ws/2
    g_ = 2*(ro + margen)
    w50 = ancho_microstrip(50, s.er, s.h)
    contorno = g.rectangulo(-g_/2, -g_/2, g_/2, g_/2)
    anillo = Point(0, 0).buffer(ro, 96).difference(Point(0, 0).buffer(ri, 96))
    # dos puentes de 0,8 mm en los lados (φ = 0° y 180°, donde la ranura de la microstrip de abajo tiene un nulo del campo) unen la isla a la masa:
    # sin ellos KiCad da «isolated_copper»
    pb = max(0.8, 2*BORDE_COBRE)
    puentes = unary_union([g.rectangulo(ri - 0.3, -pb/2, ro + 0.3, pb/2), g.rectangulo(-ro - 0.3, -pb/2, -ri + 0.3, pb/2)])
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre').difference(anillo.difference(puentes))
    y_fin = -rm + stub
    linea = g.rectangulo(-w50/2, -g_/2 + BORDE_COBRE, w50/2, y_fin)
    puerto = {'borde': (0.0, -g_/2), 'direccion': (0, 1), 'alimentacion': (0.0, -g_/2 + BORDE_COBRE), 'ancho_linea': w50, 'largo_linea_mm': g_/2 - rm}
    avisos = []
    if stub > 2*ri:
        avisos.append(tr('El stub ({0:.1f} mm) es más largo que el diámetro interior del anillo: acaba fuera de la isla.', stub))
    return Antena(tipo='ranura_anular', parametros=dict(p), capas={'F.Cu': linea, 'B.Cu': masa}, ajuste=ajuste.vacio(), radiador=linea,
                  contorno=contorno, zona_libre=contorno, puerto=puerto,
                  info=_info(contorno, {'hueco_minimo_mm': ws, 'pista_minima_mm': round(w50, 3), 'radiador_mm': [round(2*ro, 2), round(2*ro, 2)],
                                        'circunferencia_media_mm': round(2*math.pi*rm, 2), 'avisos': avisos}))


# ------------------------------------------------------------------ espiral y torniquete (alimentación vertical en el centro)
def _puerto_central(w_puerto):
    return {'tipo': 'pasante', 'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, 0.0), 'ancho_linea': w_puerto,
            'ancho_puerto': w_puerto, 'taladro_mm': TALADRO_COAX, 'pad_vivo_mm': PAD_VIVO, 'pad_malla_mm': PAD_VIVO + 1.0}


def estimar_f_espiral(p, er):
    """Frecuencia de diseño ≈ 2,375 × la frecuencia a la que la circunferencia exterior mide una λ efectiva (medio aire, medio FR4): con el radio
    grande la espiral es circular en la banda pero queda reactiva y se adapta con una bobina en serie (`bobina_nH`). La espiral pequeña (radio
    de ~14,6 mm a 2,44 GHz) trabaja pegada a su frecuencia de corte y no da circular."""
    return K_ESPIRAL*C0/(2*math.pi*p['radio']*1e-3*math.sqrt((er + 1)/2))


def generar_espiral(p, s, eps):
    """Espiral de Arquímedes de dos brazos: uno en F.Cu y el mismo girado 180° en B.Cu, alimentados en el centro por un coaxial por detrás. Cada
    brazo mide `ancho_pista` y entre brazos queda `hueco`. Bidireccional con polarización circular (cada cara, un sentido); `sentido` la invierte."""
    R, w, gap = p['radio'], p['ancho_pista'], p['hueco']
    r0 = PAD_VIVO/2 + 0.6
    paso = 2*(w + gap)                           # avance radial por vuelta de cada brazo
    n_vueltas = max((R - r0 - w/2)/paso, 0.25)
    n_pts = max(int(60*n_vueltas), 24)
    esp = -1 if int(p.get('sentido', 0)) else 1
    pts = []
    for i in range(n_pts + 1):
        phi = 2*math.pi*n_vueltas*i/n_pts
        r = r0 + paso*phi/(2*math.pi)
        pts.append((r*math.cos(phi), esp*r*math.sin(phi)))
    brazo = g.engordar(pts, w)
    centro = Point(0, 0).buffer(r0 + w/2, 32)
    sup = unary_union([brazo, centro])
    from shapely import affinity
    inf = unary_union([affinity.rotate(brazo, 180, origin=(0, 0)), centro])
    contorno = Point(0, 0).buffer(R + p.get('margen_borde', 2.0), 96)
    return Antena(tipo='espiral', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=sup, contorno=contorno, zona_libre=contorno, puerto=_puerto_central(PAD_VIVO),
                  info=_info(contorno, {'hueco_minimo_mm': gap, 'pista_minima_mm': w, 'radiador_mm': [round(2*R, 2), round(2*R, 2)],
                                        'vueltas': round(n_vueltas, 2), 'bobina_nH': float(p.get('bobina_nH', 0) or 0),
                                        'avisos': [tr('Alimentación con un coaxial soldado por detrás, en el centro: el cable perturba la cara trasera.')]
                                        + ([tr('Bobina de {0:.1f} nH en serie con el conductor central del coaxial, junto al pad del centro (alta Q, 0402 o 0603): la espiral '
                                               'grande resuena capacitiva y la bobina la adapta. Se aplica por circuito en la simulación; ajusta su valor midiendo.',
                                               float(p['bobina_nH']))] if float(p.get('bobina_nH', 0) or 0) > 0 else [])}))


def estimar_f_torniquete(p, er=None):
    return K_TORNIQUETE/p['largo']*1e6


def generar_torniquete(p, s, eps):
    """Dos dipolos cruzados (X e Y), uno por cada cara en cada brazo, alimentados a la vez por un coaxial por detrás en el centro. Con largos distintos
    (X = L(1 + d), Y = L(1 − d)) uno es inductivo y otro capacitivo y salen a ~90°: polarización circular sin red de fase. El signo de `asimetria`
    elige el sentido de giro. Bidireccional (cada cara, un sentido)."""
    L, d, w, c = p['largo'], p['asimetria'], p['ancho_pista'], max(p['lado_centro'], PAD_VIVO + 1.2)
    lx, ly = L*(1 + d), L*(1 - d)
    cuadro = g.rectangulo(-c/2, -c/2, c/2, c/2)
    sup = unary_union([g.engordar([(0, 0), (-lx, 0)], w), g.engordar([(0, 0), (0, ly)], w), cuadro])
    inf = unary_union([g.engordar([(0, 0), (lx, 0)], w), g.engordar([(0, 0), (0, -ly)], w), cuadro])
    m = p.get('margen_borde', 3.0)
    contorno = g.rectangulo(-lx - m, -ly - m, lx + m, ly + m)
    return Antena(tipo='torniquete', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=sup, contorno=contorno, zona_libre=contorno, puerto=_puerto_central(c),
                  info=_info(contorno, {'pista_minima_mm': w, 'hueco_minimo_mm': 1.0, 'radiador_mm': [round(2*lx, 2), round(2*ly, 2)],
                                        'largo_x_mm': round(lx, 2), 'largo_y_mm': round(ly, 2),
                                        'avisos': [tr('Alimentación con un coaxial soldado por detrás, en el centro: el cable perturba la cara trasera.')]}))


# ------------------------------------------------------------------ monopolo plano de banda ancha (UWB)
K_UWB = 1.0               # f baja = 72 GHz·mm / altura total (Ray, FR4): sin calibrar
K_PARCHE_CP = 1.0         # modelo de línea de transmisión de un parche cuadrado: sin calibrar
K_SERIE = 1.0
K_SIW = 1.0
RELACION_SIW = 1.35       # f de diseño = 1,35 × la frecuencia de corte de la guía


def estimar_f_uwb(p):
    """Borde bajo de la banda: f [GHz] ≈ 72 / altura total [mm] (disco de Ray para FR4); la banda sigue hasta ~3-4 veces más."""
    H = 2*p['radio']*p['relacion'] + p['hueco']
    return K_UWB*72e9/H


def _rectangulo_biselado(a, b, yc, bisel=0.5):
    """Rectángulo de semiancho a y semialto b con las dos esquinas del lado de la alimentación biseladas (el bisel quita `bisel` × a en x y `bisel` × b en y):
    es el monopolo biselado clásico, que adapta mejor en la parte baja de la banda que el rectángulo recto."""
    cx, cy = bisel*a, bisel*b
    return Polygon([(-a + cx, yc - b), (a - cx, yc - b), (a, yc - b + cy), (a, yc + b), (-a, yc + b), (-a, yc - b + cy)])


def _k_elipt(k):
    """Integral elíptica completa de primera especie K(k) por la media aritmético-geométrica."""
    a, b = 1.0, math.sqrt(1 - k*k)
    for _ in range(30):
        a, b = (a + b)/2, math.sqrt(a*b)
    return math.pi/(2*a)


def z_cpw(w, hueco, er):
    """Impedancia (Ω) de una línea coplanar sin plano trasero de tira `w` y hueco `hueco` (mm) sobre un sustrato grueso: εeff = (εr + 1)/2."""
    k = w/(w + 2*hueco)
    return 30*math.pi/math.sqrt((er + 1)/2)*_k_elipt(math.sqrt(1 - k*k))/_k_elipt(k)


def hueco_cpw_50(w, er):
    """Hueco (mm) que da 50 Ω con la tira `w` en una línea coplanar sin plano trasero (bisección)."""
    lo, hi = 0.05, 10*w
    for _ in range(60):
        m = (lo + hi)/2
        if z_cpw(w, m, er) > 50:
            hi = m          # más hueco, más impedancia
        else:
            lo = m
    return (lo + hi)/2


HUECO_MIN_CPW = 0.2        # mm: margen entre cobres de nets distintas en el DRC de KiCad


def generar_uwb_cpw(p, s, eps):
    """Monopolo plano de banda ancha alimentado por una línea coplanar (CPW): la tira de 50 Ω y las dos masas están en la misma cara, y la cara de
    abajo queda vacía. Las masas laterales acaban en el radiador con un chaflán (`chaflan`), que es lo que adapta la banda alta. Sin plano trasero
    el campo no se corta contra el FR4, así que el radiador queda más corto para la misma f que con microstrip."""
    from shapely import affinity
    r, rel, gap, lm = p['radio'], p['relacion'], p['hueco'], p['largo_masa']
    w = max(p['ancho_tira'], 0.5)
    hueco_50 = hueco_cpw_50(w, s.er)
    g_cpw = max(hueco_50, HUECO_MIN_CPW)
    chaf = min(p['chaflan'], lm - 1.0)
    ancho_masa = p['ancho_masa']
    y_base = lm + gap
    yc = y_base + r*rel
    forma = int(p.get('forma', 0))
    if forma == 1:
        radiador = _rectangulo_biselado(r, r*rel, yc)
    else:
        radiador = affinity.scale(Point(0, yc).buffer(r, 96), 1.0, rel, origin=(0, yc))
    tira = g.rectangulo(-w/2, BORDE_COBRE, w/2, y_base + 0.5)
    x_in = w/2 + g_cpw
    lado = [(x_in, BORDE_COBRE), (x_in + ancho_masa, BORDE_COBRE), (x_in + ancho_masa, lm), (x_in + chaf, lm), (x_in, lm - chaf)]
    masa = unary_union([Polygon(lado), Polygon([(-x, y) for x, y in lado])])
    sup = unary_union([tira, radiador, masa])
    avisos = [tr('Línea coplanar sin plano trasero: la simulación del proyecto aún no tiene un puerto coplanar.')]
    if hueco_50 < HUECO_MIN_CPW:
        avisos.append(tr('El hueco de 50 Ω de la línea coplanar sería de {0:.2f} mm, menos que los 0,2 mm que admite el DRC: se deja en 0,2 mm y la línea queda en {1:.0f} Ω. Ensancha la tira para volver a 50 Ω.',
                         hueco_50, z_cpw(w, g_cpw, s.er)))
    # Cobre trasero solo donde van las vías de masa del SMA: dos retazos bajo las masas laterales, lejos de la línea
    x_v = x_in + 0.5
    ata = unary_union([g.rectangulo(x_v, BORDE_COBRE, x_in + ancho_masa, min(6.0, lm)), g.rectangulo(-x_in - ancho_masa, BORDE_COBRE, -x_v, min(6.0, lm))])
    contorno, sup, ata = _placa_por_linea(sup, ata, p)
    info = _info(contorno, {'hueco_minimo_mm': round(min(g_cpw, gap), 3), 'pista_minima_mm': round(w, 3), 'hueco_cpw_mm': round(g_cpw, 3),
                            'radiador_mm': [round(2*r, 2), round(2*r*rel, 2)], 'avisos': avisos,
                            'sin_simulacion': tr('el puerto coplanar no está en el simulador (el de microstrip necesita masa debajo)'),
                            'banda_estimada_MHz': [round(estimar_f_uwb(p)/1e6), round(3.5*estimar_f_uwb(p)/1e6)]})
    aj = dict(ajuste.vacio())
    aj['islas_masa'] = [masa.intersection(contorno)]        # el exportador pone estas piezas de F.Cu en la net GND (no hay masa abajo)
    return Antena(tipo='uwb_cpw', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': ata}, ajuste=aj,
                  radiador=radiador, contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w), info=info)


def generar_uwb(p, s, eps):
    """Monopolo plano (disco, elipse u octógono) alimentado por una microstrip, sobre una masa parcial en B.Cu que acaba a `hueco` del radiador."""
    from shapely import affinity
    from shapely.geometry import Polygon
    r, rel, gap, lm = p['radio'], p['relacion'], p['hueco'], p['largo_masa']
    W = max(p['ancho_placa'], 2*r + 4)
    w50 = ancho_microstrip(50, s.er, s.h)
    y_base = lm + gap
    yc = y_base + r*rel
    if int(p.get('forma', 0)) == 1:
        a, b = r, r*rel
        c = 0.3*min(a, b)
        radiador = Polygon([(-a + c, yc - b), (a - c, yc - b), (a, yc - b + c), (a, yc + b - c), (a - c, yc + b), (-a + c, yc + b),
                            (-a, yc + b - c), (-a, yc - b + c)])
    elif int(p.get('forma', 0)) == 2:
        radiador = _rectangulo_biselado(r, r*rel, yc)
    else:
        radiador = affinity.scale(Point(0, yc).buffer(r, 96), 1.0, rel, origin=(0, yc))
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_base + 0.5), radiador])
    inf = g.rectangulo(-W/2, BORDE_COBRE, W/2, lm)
    avisos = []
    if lm < 3*s.h:
        avisos.append(tr('La masa es muy corta frente al grosor del sustrato: sube el largo de la masa.'))
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    info = _info(contorno, {'hueco_minimo_mm': round(gap, 2), 'pista_minima_mm': round(w50, 3),
                            'radiador_mm': [round(2*r, 2), round(2*r*rel, 2)], 'avisos': avisos,
                            'banda_estimada_MHz': [round(estimar_f_uwb(p)/1e6), round(3.5*estimar_f_uwb(p)/1e6)]})
    return Antena(tipo='monopolo_uwb', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=radiador, contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


# ------------------------------------------------------------------ parche circular de doble alimentación
def _dims_parche(L, W, er, h):
    ee = (er + 1)/2 + (er - 1)/2/math.sqrt(1 + 12*h/W)
    dL = 0.412*h*(ee + 0.3)*(W/h + 0.264)/((ee - 0.258)*(W/h + 0.8))
    return ee, dL


def estimar_f_parche_cp(p, er, h=1.6):
    ee, dL = _dims_parche(p['lado'], p['lado'], er, h)
    return K_PARCHE_CP*C0/(2*(p['lado'] + 2*dL)*1e-3*math.sqrt(ee))


def generar_parche_cp(p, s, eps):
    """Parche cuadrado alimentado por dos bordes contiguos (abajo y a la izquierda) con muesca, cada uno por una línea de `z_ramas` Ω. Las dos
    salen de una T de la línea de 50 Ω y la de la izquierda lleva un meandro de λg/4: 90° de desfase y polarización circular, sin acoplador."""
    from shapely import affinity
    from . import tipos
    L, z, hm = p['lado'], p['z_ramas'], p['hueco_muesca']
    w50 = ancho_microstrip(50, s.er, s.h)
    wz = ancho_microstrip(z, s.er, s.h)
    f_est = estimar_f_parche_cp(p, s.er, s.h)
    Rb = tipos._parche_rectangular_dims(f_est, s)[4]
    d = min(p.get('muesca', 0) or L/math.pi*math.acos(math.sqrt(min(z/Rb, 1.0))), 0.45*L)
    lam0 = C0/f_est*1e3
    lam_g = lam0/math.sqrt(eps_eff_microstrip(s.er, s.h, wz))
    wb = float(p.get('factor_meandro', 1.0) or 1.0)*lam_g/8     # el meandro añade 2·wb = λg/4 (× `factor_meandro`)
    a = b = p['separacion_te']
    hb = max(4*wz, 2.5)
    xT, yT = -L/2 - b, -L/2 - a
    parche = g.rectangulo(-L/2, -L/2, L/2, L/2).difference(unary_union([
        g.rectangulo(-wz/2 - hm, -L/2 - 1, wz/2 + hm, -L/2 + d), g.rectangulo(-L/2 - 1, -wz/2 - hm, -L/2 + d, wz/2 + hm)]))
    ym = yT + (L/2 + a - hb)/2
    r1 = g.engordar([(xT, yT), (0, yT), (0, -L/2 + d)], wz)
    r2 = g.engordar([(xT, yT), (xT, ym), (xT - wb, ym), (xT - wb, ym + hb), (xT, ym + hb), (xT, 0), (-L/2 + d, 0)], wz)
    y0 = yT - p['largo_alimentacion']
    entrada = g.rectangulo(xT - w50/2, y0 + BORDE_COBRE, xT + w50/2, yT + w50/2)
    sup = unary_union([parche, r1, r2, entrada])
    margen = max(6*s.h, p['margen_masa'])
    contorno = g.contorno_placa([sup.buffer(margen)], int(p.get('contorno', 1)), recorte=(-1e4, y0, 1e4, 1e4))
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    radiador = unary_union([parche, r1, r2])
    xp = xT
    if int(p.get('sentido', 0)) == 1:
        esp = lambda geo: affinity.scale(geo, -1.0, 1.0, origin=(0, 0))
        sup, masa, contorno, radiador, xp = esp(sup), esp(masa), esp(contorno), esp(radiador), -xT
    mv = lambda geo: g.mover(geo, 0, -y0)
    contorno = mv(contorno)
    avisos = []
    if wb < 2*wz:
        avisos.append(tr('El meandro de desfase es muy corto: la polarización circular será mala.'))
    info = _info(contorno, {'ancho_linea_50ohm_mm': round(w50, 3), 'pista_minima_mm': round(min(w50, wz), 3), 'hueco_minimo_mm': round(min(hm, hb - wz), 3),
                            'muesca_mm': round(d, 2), 'radiador_mm': [round(L, 2), round(L, 2)], 'R_borde_estimada_ohm': round(Rb, 1),
                            'meandro_mm': round(2*wb, 2), 'polarizacion': 'circular', 'avisos': avisos})
    return Antena(tipo='parche_cp', parametros=dict(p), capas={'F.Cu': mv(sup), 'B.Cu': mv(masa)}, ajuste=ajuste.vacio(),
                  radiador=mv(radiador), contorno=contorno, zona_libre=None,
                  puerto={'borde': (xp, 0.0), 'direccion': (0, 1), 'alimentacion': (xp, 2.0), 'ancho_linea': w50}, info=info)


# ------------------------------------------------------------------ array de parches alimentado en serie
def estimar_f_array_serie(p, er, h=1.6):
    ee, dL = _dims_parche(p['largo'], p['ancho'], er, h)
    return K_SERIE*C0/(2*(p['largo'] + 2*dL)*1e-3*math.sqrt(ee))


def generar_array_serie(p, s, eps):
    """`elementos` parches en fila (eje y, la alimentación llega por abajo) unidos por líneas estrechas, con los centros a `paso` × λg: radian
    en fase hacia delante (perpendicular a la placa). Una sola línea, sin red de reparto; el último parche queda abierto."""
    from . import tipos
    N, L, W, wl, hm = int(p['elementos']), p['largo'], p['ancho'], p['ancho_enlace'], p['hueco_muesca']
    w50 = ancho_microstrip(50, s.er, s.h)
    f_est = estimar_f_array_serie(p, s.er, s.h)
    ee, _ = _dims_parche(L, W, s.er, s.h)
    lam_g = C0/f_est*1e3/math.sqrt(ee)
    paso = max(p['paso']*lam_g, L + 2.0)
    Rb = tipos._parche_rectangular_dims(f_est, s)[4]
    d = min(p.get('muesca', 0) or L/math.pi*math.acos(math.sqrt(min(50/Rb, 1.0))), 0.45*L)
    partes, huecos = [], [g.rectangulo(-w50/2 - hm, -L/2 - 1, w50/2 + hm, -L/2 + d)]
    for k in range(N):
        yk = k*paso
        partes.append(g.rectangulo(-W/2, yk - L/2, W/2, yk + L/2))
        if k < N - 1:
            partes.append(g.rectangulo(-wl/2, yk + L/2 - 0.01, wl/2, yk + paso - L/2 + 0.01))
    sup = unary_union(partes).difference(huecos[0])
    y0 = -L/2 - p['largo_alimentacion']
    linea = g.rectangulo(-w50/2, y0 + BORDE_COBRE, w50/2, -L/2 + d + 0.05)
    sup = unary_union([sup, linea])
    margen = max(6*s.h, p['margen_masa'])
    contorno = g.contorno_placa([sup.buffer(margen)], int(p.get('contorno', 1)), recorte=(-1e4, y0, 1e4, 1e4))
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    mv = lambda geo: g.mover(geo, 0, -y0)
    avisos = []
    if paso - L < 2.0 + 1e-6:
        avisos.append(tr('Los parches quedan casi pegados: sube la separación o baja el largo.'))
    contorno = mv(contorno)
    info = _info(contorno, {'ancho_linea_50ohm_mm': round(w50, 3), 'pista_minima_mm': round(min(w50, wl), 3), 'hueco_minimo_mm': round(min(hm, paso - L), 3),
                            'muesca_mm': round(d, 2), 'radiador_mm': [round(W, 2), round((N - 1)*paso + L, 2)], 'paso_mm': round(paso, 2),
                            'R_borde_estimada_ohm': round(Rb, 1), 'avisos': avisos})
    return Antena(tipo='array_serie', parametros=dict(p), capas={'F.Cu': mv(sup), 'B.Cu': mv(masa)}, ajuste=ajuste.vacio(),
                  radiador=mv(sup), contorno=contorno, zona_libre=None,
                  puerto={'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, 2.0), 'ancho_linea': w50}, info=info)


# ------------------------------------------------------------------ guía de onda integrada en el sustrato (SIW) con ranuras
def estimar_f_siw(p, er):
    """f de diseño = 1,35 × la de corte de la guía (c / (2 a √εr))."""
    return K_SIW*RELACION_SIW*C0/(2*p['ancho_guia']*1e-3*math.sqrt(er))


def generar_siw(p, s, eps):
    """Guía SIW (dos filas de vías unidas por la cara superior y la masa) alimentada por una microstrip con un taper. En la cara superior, `elementos`
    ranuras longitudinales con el desplazamiento alternado, a λg/2: radian en fase hacia delante. Al fondo, una pared de vías a λg/4 de la última."""
    from . import tipos
    a, N, ls, ws, off = p['ancho_guia'], int(p['elementos']), p['largo_ranura'], p['ancho_ranura'], p['desplazamiento']
    paso_v = p['paso_via']
    w50 = ancho_microstrip(50, s.er, s.h)
    f_est = estimar_f_siw(p, s.er)
    lam0 = C0/f_est*1e3
    fc_term = (lam0/(2*a))**2
    lam_g = lam0/math.sqrt(max(s.er - fc_term, 0.05))
    sep = lam_g/2*float(p.get('factor_separacion', 1.0))      # extra (no es un Parametro): replicar diseños de otros con la separación medida
    y_t0 = BORDE_COBRE + p['largo_alimentacion']
    lt, wt = p['largo_taper'], min(p['ancho_taper'], a - 4)
    y_s = y_t0 + lt
    ys = [y_s + 0.75*sep + k*sep for k in range(N)]
    y_fin = ys[-1] + sep/2
    dv = 1.0
    top = g.rectangulo(-a/2 - dv, y_s, a/2 + dv, y_fin + dv)
    ranuras = [g.rectangulo((off if k % 2 == 0 else -off) - ws/2, yk - ls/2, (off if k % 2 == 0 else -off) + ws/2, yk + ls/2) for k, yk in enumerate(ys)]
    top = top.difference(unary_union(ranuras))
    from shapely.geometry import Polygon
    taper = Polygon([(-w50/2, y_t0), (w50/2, y_t0), (wt/2, y_s + 0.01), (-wt/2, y_s + 0.01)])
    linea = g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_t0 + 0.01)
    sup = unary_union([top, taper, linea])
    nv = max(int((y_fin - y_s)/paso_v), 1)
    vias = []
    for i in range(nv + 1):
        y = y_s + i*(y_fin - y_s)/nv
        vias += [(-a/2, y), (a/2, y)]
    nx = max(int(a/paso_v), 1)
    vias += [(-a/2 + j*a/nx, y_fin) for j in range(1, nx)]
    margen = max(p['margen_masa'], 2.0)
    contorno = g.contorno_placa([sup.buffer(margen)], int(p.get('contorno', 1)), recorte=(-1e4, 0, 1e4, 1e4))
    interior = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    avisos = []
    if paso_v > 2.5:
        avisos.append(tr('Las vías quedan muy separadas (paso > 2 × el diámetro): la guía pierde energía por las paredes.'))
    if ls > 0.95*sep:
        avisos.append(tr('Las ranuras son casi tan largas como la separación entre ellas: acórtalas.'))
    info = _info(contorno, {'ancho_linea_50ohm_mm': round(w50, 3), 'pista_minima_mm': round(min(w50, ws), 3), 'hueco_minimo_mm': round(ws, 2),
                            'radiador_mm': [round(a + 2*dv, 2), round(y_fin - y_s, 2)], 'lambda_guia_mm': round(lam_g, 2),
                            'separacion_ranuras_mm': round(sep, 2), 'numero_vias': len(vias), 'avisos': avisos})
    return Antena(tipo='antena_siw', parametros=dict(p), capas={'F.Cu': sup.intersection(interior), 'B.Cu': interior}, ajuste=ajuste.vacio(),
                  radiador=top, contorno=contorno, zona_libre=None, puerto=_puerto_linea(w50), vias=vias, info=info)


# ------------------------------------------------------------------ superdirectiva de dos tiras
K_SUPERDIR = 1.0          # f simulada / f de un dipolo recto del largo `largo`: sin calibrar (estudio MoM en el aire: 0,472 λ resonante)


def estimar_f_superdirectiva(p, eps):
    """El dipolo excitado es resonante por sí solo (~media onda efectiva); el parásito cercano desplaza poco su frecuencia."""
    return K_SUPERDIR*C0/(2*p['largo']*1e-3*math.sqrt(eps))


def reactancia_a_componente(X, f_Hz):
    """('L', nH) para X > 0 o ('C', pF) para X < 0, a la frecuencia f; (None, 0.0) si X = 0 (sin componente)."""
    w = 2*math.pi*f_Hz
    if X > 0:
        return 'L', round(X/w*1e9, 2)
    if X < 0:
        return 'C', round(1e12/(w*-X), 2)
    return None, 0.0


def _carga(aj, avisos, X, f_hz, huella, x, y, w, indice):
    """Prepara el hueco y el componente de carga de una tira horizontal de ancho `w` en (x, y). Devuelve (montado, hueco, ancho de la tira).
    Añade a `aj` la huella, el corte y el elemento concentrado; X > 0 bobina, X < 0 condensador, 0 sin componente."""
    largo_pad, ancho_pad, paso = ajuste.HUELLAS[huella]
    hc = paso - largo_pad + 0.1
    tipo_c, valor = reactancia_a_componente(X, f_hz)
    if tipo_c is None:
        return False, 0.0, w
    wq = max(w, ancho_pad + 0.1)
    if wq > w:
        aviso = tr('La tira se ensancha a {0:.2f} mm para alojar los pads del componente.', wq)
        if aviso not in avisos:
            avisos.append(aviso)
    ref = f'{tipo_c}{indice}'
    aj['componentes'].append(ajuste._componente(ref, huella, x, y, 0, ajuste.texto_componente(tipo_c, valor), True))
    aj['cortes'].append(g.rectangulo(x - hc/2, y - wq/2, x + hc/2, y + wq/2))
    el = {'ref': ref, 'caja': (x - hc/2, y - wq/2, x + hc/2, y + wq/2), 'dir': 'x', 'caps': False}
    el.update({'L_nH': valor, 'Q': ajuste.Q_BOBINA_RED} if tipo_c == 'L' else {'C_pF': valor, 'Q': ajuste.Q_CONDENSADOR_RED})
    aj['condensadores'].append(el)
    aj['notas'].append(tr('{0} = {1} ({2}): {3:+g} Ω a la frecuencia de diseño. Usa un componente de Q alta.', ref, ajuste.texto_componente(tipo_c, valor), huella, X))
    if (tipo_c == 'C' and valor >= 2.0) or (tipo_c == 'L' and valor < 1.0):
        aviso = tr('El elemento concentrado de la FDTD es poco fiable con C ≥ 2 pF o L < 1 nH: comprueba el resultado por circuito sobre la '
                   'impedancia simulada sin carga.')
        if aviso not in avisos:
            avisos.append(aviso)
    return True, hc, wq


def generar_superdirectiva(p, s, eps, clave='superdirectiva'):
    """Dipolo antipodal excitado (derecha en F.Cu, izquierda en B.Cu, con la línea de 50 Ω y su tira de masa) y, delante (+y, la dirección del haz),
    `parasitos` tiras en F.Cu a `separacion` mm una de otra. El largo de la primera es `factor_parasito` × `largo` y cada siguiente es `conicidad`
    veces la anterior. Con `carga_X` ≠ 0 cada parásito se parte por el centro y un componente en serie (bobina si X > 0, condensador si X < 0, 0603
    o 0402) lo carga con esa reactancia a la frecuencia de diseño; con 0 son tiras continuas (una Yagi). Separaciones de 0,08–0,15 λ dan 6,5–7 dBi
    en el aire con un parásito a costa de impedancia baja y banda estrecha (estudio MoM del 04-12); en FR4 y PTFE falta simular y calibrar."""
    from . import tipos
    L1, wp = p['largo'], p['ancho_pista']
    n = int(p.get('parasitos', 1))
    sep = p['separacion']
    X = float(p.get('carga_X', 0) or 0)
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    huella = '0402' if int(p.get('componentes', 0)) == 1 else '0603'
    f_est = tipos.estimar_f(clave, p, s.nombre)
    avisos = []
    aj = ajuste.vacio()
    y_d = BORDE_COBRE + p['largo_alimentacion']
    sup_d = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + wp/2), g.rectangulo(0.0, y_d - wp/2, L1/2, y_d + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wp/2), g.rectangulo(-L1/2, y_d - wp/2, 0.0, y_d + wp/2)])
    piezas, largos, w_max, hc_min = [sup_d], [], wp, 99.0
    for k in range(1, n + 1):
        Lk = L1*p['factor_parasito']*float(p.get('conicidad', 1.0))**(k - 1)
        yk = y_d + k*sep
        montado, hc, wq = _carga(aj, avisos, X, f_est, huella, 0.0, yk, wp, k)
        w_max = max(w_max, wq)
        if montado:
            hc_min = min(hc_min, hc)
            piezas += [g.rectangulo(-Lk/2, yk - wq/2, -hc/2, yk + wq/2), g.rectangulo(hc/2, yk - wq/2, Lk/2, yk + wq/2)]
        else:
            piezas.append(g.rectangulo(-Lk/2, yk - wp/2, Lk/2, yk + wp/2))
        largos.append(round(Lk, 2))
    if sep - w_max < 0.4:
        raise ValueError(tr('La separación ({0:g} mm) es menor que el ancho de las tiras más 0,4 mm.', sep))
    sup = unary_union(piezas)
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    info = _info(contorno, {'hueco_minimo_mm': round(min(sep - w_max, hc_min), 2), 'pista_minima_mm': round(min(w50, wp), 3),
                            'radiador_mm': [round(max([L1] + largos) + w_max, 2), round(n*sep + w_max, 2)], 'separacion_mm': round(sep, 2),
                            'largos_parasitos_mm': largos, 'avisos': avisos})
    info['ajuste'] = aj['notas'] or None
    return Antena(tipo=clave, parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=aj,
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


def generar_yagi_supergain(p, s, eps):
    return generar_superdirectiva(p, s, eps, 'yagi_supergain')


# ------------------------------------------------------------------ fuente de Huygens planar (dipolo + bucle)
K_HUYGENS = 1.0           # f simulada / f de un dipolo recto del largo `largo`: sin calibrar


def estimar_f_huygens(p, eps):
    return K_HUYGENS*C0/(2*p['largo']*1e-3*math.sqrt(eps))


def _huygens_conectado(p, s, eps):
    """«Egyptian axe dipole» planar (Ziolkowski, adaptado): el dipolo antipodal excitado y un bucle que cuelga de sus dos extremos (los lados suben
    desde las puntas de los brazos) y se cierra arriba por un solape: la barra superior de la mitad de F.Cu y la de la mitad de B.Cu se cruzan
    `solape` mm una sobre otra y forman un condensador de placas paralelas con el FR4 de por medio. No hay componente: la capacidad del bucle la
    fija el solape (C ≈ ε0·εr·solape·ancho/h). El bucle tiene el ancho del dipolo y `alto_bucle` de alto."""
    L1, wp, Hb = p['largo'], p['ancho_pista'], p['alto_bucle']
    sol = min(float(p.get('solape', 5.0)), L1 - 2*wp)
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    if Hb < 2*wp + 1.0:
        raise ValueError(tr('El bucle ({0:g} × {1:g} mm) es demasiado pequeño para el ancho de pista.', L1, Hb))
    y_d = BORDE_COBRE + p['largo_alimentacion']
    yt = y_d + Hb
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + wp/2), g.rectangulo(0.0, y_d - wp/2, L1/2, y_d + wp/2),
                       g.rectangulo(L1/2 - wp, y_d - wp/2, L1/2, yt + wp/2), g.rectangulo(-sol/2, yt - wp/2, L1/2, yt + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wp/2), g.rectangulo(-L1/2, y_d - wp/2, 0.0, y_d + wp/2),
                       g.rectangulo(-L1/2, y_d - wp/2, -L1/2 + wp, yt + wp/2), g.rectangulo(-L1/2, yt - wp/2, sol/2, yt + wp/2)])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    c_pf = 8.854e-12*s.er*(sol*wp*1e-6)/(s.h*1e-3)*1e12
    avisos = [tr('El bucle se cierra por un solape de {0:g} mm entre las dos caras: una capacidad de ~{1:.2f} pF (sin contar el borde) con el FR4 de {2:g} mm. '
                 'Su valor depende del grosor y de la εr reales del sustrato.', sol, c_pf, s.h)]
    info = _info(contorno, {'hueco_minimo_mm': round(max(Hb - 2*wp, 0.2), 2), 'pista_minima_mm': round(min(w50, wp), 3),
                            'radiador_mm': [round(L1, 2), round(Hb + wp, 2)], 'capacidad_solape_pF': round(c_pf, 3), 'avisos': avisos})
    return Antena(tipo='huygens_planar', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


def generar_huygens(p, s, eps):
    """Fuente de Huygens planar: un dipolo antipodal excitado (campo E a lo largo de x) y un bucle (momento magnético a lo largo de z: E × H da un haz
    en el eje y). Con `conexion` = 0 el bucle es un parásito rectangular de `ancho_bucle` × `alto_bucle` en F.Cu, a `separacion` mm delante, partido
    en el centro de su lado superior y cargado con una reactancia `carga_X` (bobina si X > 0, condensador si X < 0) que le da la fase de corriente
    que decide hacia dónde sale el haz (+y o −y); con X = 0 va cerrado. Con `conexion` = 1 es el «Egyptian axe dipole» (el bucle cuelga del propio
    dipolo y se cierra con un solape entre caras). Cardioide de ~4–5 dBi con la placa mínima (dipolo eléctrico + magnético colocados, ka < 0,5)."""
    if int(p.get('conexion', 0) or 0) == 1:
        return _huygens_conectado(p, s, eps)
    from . import tipos
    L1, wp = p['largo'], p['ancho_pista']
    sep, Wb, Hb = p['separacion'], p['ancho_bucle'], p['alto_bucle']
    X = float(p.get('carga_X', 0) or 0)
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    huella = '0402' if int(p.get('componentes', 0)) == 1 else '0603'
    if Hb < 2*wp + 1.0 or Wb < 2*wp + 3.0:
        raise ValueError(tr('El bucle ({0:g} × {1:g} mm) es demasiado pequeño para el ancho de pista.', Wb, Hb))
    f_est = tipos.estimar_f('huygens_planar', p, s.nombre)
    avisos = []
    aj = ajuste.vacio()
    y_d = BORDE_COBRE + p['largo_alimentacion']
    sup_d = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + wp/2), g.rectangulo(0.0, y_d - wp/2, L1/2, y_d + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wp/2), g.rectangulo(-L1/2, y_d - wp/2, 0.0, y_d + wp/2)])
    yb0 = y_d + sep
    anillo, wq, hc = _anillo(Wb, Hb - wp, yb0 + wp/2, wp, X, f_est, huella, aj, avisos, 1)
    if sep - max(wp, wq) < 0.4:
        raise ValueError(tr('La separación ({0:g} mm) es menor que el ancho de las tiras más 0,4 mm.', sep))
    sup = unary_union([sup_d, anillo])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    info = _info(contorno, {'hueco_minimo_mm': round(min(sep - wp/2, hc if hc else 99, Hb - 2*wp, Wb - 2*wp), 2),
                            'pista_minima_mm': round(min(w50, wp), 3), 'radiador_mm': [round(max(L1, Wb), 2), round(sep + Hb, 2)],
                            'separacion_mm': round(sep, 2), 'avisos': avisos})
    info['ajuste'] = aj['notas'] or None
    return Antena(tipo='huygens_planar', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=aj,
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


def _anillo(W, H, yb, wp, X, f_hz, huella, aj, avisos, indice):
    """Anillo rectangular de F.Cu de ancho exterior W, con las barras horizontales centradas en yb (abajo) y yb + H (arriba) y de grosor wp.
    Con X ≠ 0 se parte en el centro de la barra superior y un componente en serie lo carga. Devuelve (geometría, ancho de la tira en el hueco,
    hueco del componente o 0)."""
    anillo = g.rectangulo(-W/2, yb - wp/2, W/2, yb + H + wp/2).difference(g.rectangulo(-W/2 + wp, yb + wp/2, W/2 - wp, yb + H - wp/2))
    y_top = yb + H
    montado, hc, wq = _carga(aj, avisos, X, f_hz, huella, 0.0, y_top, wp, indice)
    if montado:
        anillo = anillo.difference(g.rectangulo(-hc/2, y_top - wp/2 - 0.01, hc/2, y_top + wp/2 + 0.01))
        anillo = unary_union([anillo, g.rectangulo(-W/2, y_top - wq/2, -hc/2, y_top + wq/2), g.rectangulo(hc/2, y_top - wq/2, W/2, y_top + wq/2)])
    return anillo, wq, (hc if montado else 0.0)


# ------------------------------------------------------------------ par de bucles superdirectivos (el equivalente magnético)
K_BUCLES = 1.0            # f simulada / f de la fórmula L·C del bucle: sin calibrar
C_FRINGE_SOLAPE = 1.5     # el borde del condensador de solape suma ~50 % a la capacidad de placas paralelas: estimación


def estimar_f_bucles(p, er, h):
    """Resonancia serie del bucle excitado con la capacidad del solape: L del anillo equivalente de radio R (µ0·R·(ln(8R/r) − 2)), r = ancho de pista/4."""
    W, H, wp = p['ancho_bucle'], p['alto_bucle'], p['ancho_pista']
    R, r = math.sqrt(W*H/math.pi)*1e-3, wp*1e-3/4
    L = 4e-7*math.pi*R*(math.log(8*R/r) - 2)
    C = 8.854e-12*er*(float(p.get('solape', 4.0))*wp*1e-6)/(h*1e-3)*C_FRINGE_SOLAPE
    return K_BUCLES/(2*math.pi*math.sqrt(L*C))


def generar_bucles(p, s, eps):
    """Dos bucles rectangulares alineados a lo largo de y (momentos magnéticos paralelos a z, el equivalente magnético del par de dipolos): el excitado
    lleva su mitad derecha en F.Cu y la izquierda en B.Cu, con la alimentación en el centro de la barra inferior y el cierre arriba por un solape
    (condensador de placas paralelas); el parásito, `separacion` mm delante, es un anillo de F.Cu de ancho `factor_parasito` × el del excitado, con un
    componente de reactancia `carga_X` en el centro de su barra superior (0 = anillo cerrado). El haz sale hacia el parásito (+y)."""
    from . import tipos
    W, H, wp, sep = p['ancho_bucle'], p['alto_bucle'], p['ancho_pista'], p['separacion']
    sol = min(float(p.get('solape', 4.0)), W - 2*wp)
    W2 = W*p['factor_parasito']
    X = float(p.get('carga_X', 0) or 0)
    w50 = ancho_microstrip(50, s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h)
    huella = '0402' if int(p.get('componentes', 0)) == 1 else '0603'
    if H < 2*wp + 1.0 or min(W, W2) < 2*wp + 3.0:
        raise ValueError(tr('El bucle ({0:g} × {1:g} mm) es demasiado pequeño para el ancho de pista. Con un sustrato fino el solape da mucha capacidad: reduce el solape.',
                            min(W, W2), H))
    if sep - H - wp < 0.4:
        raise ValueError(tr('La separación ({0:g} mm) es menor que el alto del bucle más el ancho de la pista y 0,4 mm.', sep))
    f_est = estimar_f_bucles(p, s.er, s.h)
    avisos = []
    aj = ajuste.vacio()
    y_d = BORDE_COBRE + p['largo_alimentacion']
    yt = y_d + H
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_d + wp/2), g.rectangulo(0.0, y_d - wp/2, W/2, y_d + wp/2),
                       g.rectangulo(W/2 - wp, y_d - wp/2, W/2, yt + wp/2), g.rectangulo(-sol/2, yt - wp/2, W/2, yt + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y_d + wp/2), g.rectangulo(-W/2, y_d - wp/2, 0.0, y_d + wp/2),
                       g.rectangulo(-W/2, y_d - wp/2, -W/2 + wp, yt + wp/2), g.rectangulo(-W/2, yt - wp/2, sol/2, yt + wp/2)])
    anillo, wq, hc = _anillo(W2, H, y_d + sep, wp, X, f_est, huella, aj, avisos, 1)
    sup = unary_union([sup, anillo])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    c_pf = 8.854e-12*s.er*(sol*wp*1e-6)/(s.h*1e-3)*1e12
    avisos.append(tr('El bucle excitado se cierra por un solape de {0:g} mm entre caras (~{1:.2f} pF sin contar el borde): su valor depende del grosor y de la εr reales.', sol, c_pf))
    info = _info(contorno, {'hueco_minimo_mm': round(min(sep - H - wp, hc if hc else 99, H - 2*wp), 2), 'pista_minima_mm': round(min(w50, wp), 3),
                            'radiador_mm': [round(max(W, W2), 2), round(sep + H + wp, 2)], 'separacion_mm': round(sep, 2),
                            'capacidad_solape_pF': round(c_pf, 3), 'avisos': avisos})
    info['ajuste'] = aj['notas'] or None
    return Antena(tipo='bucles_superdirectivos', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=aj,
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info)


# ------------------------------------------------------------------ array de dos dipolos alimentados con retardo de fase libre
K_ARRAY_SD = 1.0          # f simulada / f de un dipolo recto del largo `largo`: sin calibrar


def estimar_f_array_sd(p, eps):
    return K_ARRAY_SD*C0/(2*p['largo']*1e-3*math.sqrt(eps))


def _haz_array_sd(n, d_mm, desfase, lam0_mm):
    """Dirección del máximo de n dipolos ideales en el aire (dipolos a lo largo de x, array a lo largo de y, normal z) con el retardo progresivo
    `desfase` (°) por elemento: (código 'y+', 'y-', 'z' u 'oblicuo', texto). Sirve para avisar de a dónde apunta la configuración elegida;
    no incluye la placa, la red de alimentación ni el reflector."""
    th = np.linspace(0.0, math.pi, 91)
    ph = np.linspace(0.0, 2*math.pi, 144, endpoint=False)
    TH, PH = np.meshgrid(th, ph, indexing='ij')
    rx, ry, rz = np.sin(TH)*np.cos(PH), np.sin(TH)*np.sin(PH), np.cos(TH)
    kap = 2*math.pi/lam0_mm
    af = sum(np.exp(1j*(kap*k*d_mm*ry - k*math.radians(desfase))) for k in range(n))
    u = (1 - rx**2)*np.abs(af)**2
    i = np.unravel_index(np.argmax(u), u.shape)
    vx, vy, vz = rx[i], ry[i], rz[i]
    if vy > 0.85:
        return 'y+', tr('hacia +y (en el plano de la placa, hacia delante)')
    if vy < -0.85:
        return 'y-', tr('hacia −y (en el plano de la placa, hacia el conector)')
    if abs(vz) > 0.85:
        return 'z', tr('perpendicular a la placa (±z)')
    return 'oblicuo', tr('oblicuo (x {0:+.2f}, y {1:+.2f}, z {2:+.2f})', vx, vy, vz)


def _reflector_sd(contorno, p, f_est):
    """Reflector opcional bajo la placa (para el haz perpendicular, +z → hacia arriba): lámina PEC de la placa más `margen_reflector` por lado, a
    `separacion_reflector` λ0 por debajo de la cara inferior. Devuelve (dict de `Antena.reflector` o None, datos de `info`)."""
    if int(p.get('reflector', 0)) != 1:
        return None, {}
    lam0 = C0/f_est*1e3
    sep, mr = p['separacion_reflector']*lam0, p['margen_reflector']*lam0
    x0, y0, x1, y1 = contorno.bounds
    r = g.rectangulo(x0 - mr, y0 - mr, x1 + mr, y1 + mr)
    return ({'contorno': r, 'separacion_mm': sep, 'hilos': [], 'taladros': []},
            {'separacion_reflector_mm': round(sep, 2), 'reflector_mm': [round(r.bounds[2] - r.bounds[0], 2), round(r.bounds[3] - r.bounds[1], 2)],
             'grosor_total_mm': round(sep, 1)})


def generar_array_sd(p, s, eps):
    """Dos dipolos antipodales alimentados a la vez (pesos casi libres: amplitud igual, fase `desfase`): el conector da a una T con dos ramas de
    `z_rama` Ω (100 Ω da 50 Ω en paralelo). La rama 1 sube recta al dipolo de abajo; la rama 2 rodea ese dipolo por la izquierda, pasa por encima del
    segundo y baja a su punto de alimentación, y su largo (con `hd`, la altura sobre el segundo dipolo) da el retardo `desfase`: el segundo dipolo
    (el de delante, +y) va retrasado esos grados respecto al primero. Para un haz hacia +y con separación d hace falta un retraso de ~180° − 360·d/λ0
    (~135° a 0,125 λ; con 180° + 360·d/λ0 el haz sale hacia −y, comprobado con el método de momentos el 05-12). Ambas ramas tienen su tira de masa debajo."""
    from . import tipos
    if int(p.get('elementos', 2)) >= 3 or int(p.get('columnas', 1)) >= 2:
        return _generar_array_sd_n(p, s, eps)
    L1, wp, d = p['largo'], p['ancho_pista'], p['separacion']
    w50 = ancho_microstrip(50, s.er, s.h)
    wr = ancho_microstrip(max(float(p['z_rama']), 30.0), s.er, s.h)
    wb = max(p['ancho_boom'], w50 + 3*s.h, wr + 3*s.h)
    if d < wp + 0.4:
        raise ValueError(tr('La separación ({0:g} mm) es menor que el ancho de las tiras más 0,4 mm.', d))
    f_est = tipos.estimar_f('array_superdirectivo', p, s.nombre)
    lam_g = C0/f_est*1e3/math.sqrt(eps_eff_microstrip(s.er, s.h, wr))
    y1 = BORDE_COBRE + p['largo_alimentacion']
    y2 = y1 + d
    yt = y1 - max(8.0, 3*wr)
    Xr = L1/2 + wb/2 + 2.5                                           # eje vertical de la rama 2, a la izquierda de las puntas de B.Cu
    hd_min = max(4.0, (wr + wp)/2 + 3.0)
    base = 2*Xr + d + 2*hd_min                                       # retardo geométrico mínimo (mm de línea de más respecto a la rama 1)
    objetivo = (float(p['desfase']) % 360)/360*lam_g
    n = max(0, math.ceil((base - objetivo)/lam_g - 1e-9))
    delta = objetivo + n*lam_g
    hd = (delta - 2*Xr - d)/2
    avisos = []
    if n > 0:
        avisos.append(tr('El camino mínimo de la rama 2 ya da {0:.0f}° de retardo de más: para llegar al desfase pedido se añaden {1} vuelta(s) de línea completa (λg = {2:.1f} mm).',
                         base/lam_g*360, n, lam_g))
    camino2 = [(0.0, yt), (-Xr, yt), (-Xr, y2 + hd), (0.0, y2 + hd), (0.0, y2)]
    sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, yt), g.rectangulo(-wr/2, yt, wr/2, y1), g.engordar(camino2, wr),
                       g.rectangulo(0.0, y1 - wp/2, L1/2, y1 + wp/2), g.rectangulo(0.0, y2 - wp/2, L1/2, y2 + wp/2)])
    inf = unary_union([g.rectangulo(-wb/2, BORDE_COBRE, wb/2, y1 + wp/2), g.engordar(camino2, wb),
                       g.rectangulo(-L1/2, y1 - wp/2, 0.0, y1 + wp/2), g.rectangulo(-L1/2, y2 - wp/2, 0.0, y2 + wp/2)])
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    refl, datos_refl = _reflector_sd(contorno, p, f_est)
    cod_haz, haz = _haz_array_sd(2, d, float(p['desfase']), C0/f_est*1e3)
    if refl and cod_haz != 'z':
        avisos.append(tr('El reflector solo ayuda con el haz perpendicular a la placa; con este retardo el haz sale {0}.', haz))
    info = _info(contorno, {'hueco_minimo_mm': round(d - wp, 2), 'pista_minima_mm': round(min(w50, wr, wp), 3),
                            'radiador_mm': [round(L1, 2), round(d + wp, 2)], 'separacion_mm': round(d, 2),
                            'retardo_mm': round(delta, 2), 'altura_sobre_dipolo2_mm': round(hd, 2), 'lambda_g_mm': round(lam_g, 2),
                            'haz_estimado': haz, 'direccion_haz': cod_haz, 'avisos': avisos, **datos_refl})
    return Antena(tipo='array_superdirectivo', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info, reflector=refl)


def _columna_sd(p, s, eps, N):
    """Una columna de N dipolos antipodales en línea (eje y), a `separacion` mm unos de otros, con retardo progresivo: el elemento k va retrasado
    k·`desfase` grados respecto al 0. El conector sube por un tronco (x = 0, desde y = BORDE_COBRE) hasta el dipolo 0; en su camino salen N − 1 ramas de
    `z_rama` Ω hacia la izquierda (la de más arriba, la más corta, va al elemento 1; cada una sale más abajo cuanto mayor es su elemento, para no
    cruzarse), suben por fuera de las puntas de los brazos de B.Cu y entran a su dipolo por debajo, a media separación. El retardo de cada rama sale
    de la anchura de su lazo (más vueltas de λg si el mínimo ya lo pasa). Las ramas salen en serie sobre el tronco (no en un nodo): el reparto de
    amplitud no es exactamente igual, sin validar. Devuelve los polígonos de F.Cu y B.Cu y los datos de la red."""
    from . import tipos
    L1, wp, d = p['largo'], p['ancho_pista'], p['separacion']
    w50 = ancho_microstrip(50, s.er, s.h)
    wr = ancho_microstrip(max(float(p['z_rama']), 30.0), s.er, s.h)
    avisos = []
    if wr < 0.2:
        wr = 0.2
        avisos.append(tr('Con z_rama = {0:g} Ω la línea sale de menos de 0,2 mm en este sustrato: se dibuja de 0,2 mm (su impedancia real es menor, las ramas en paralelo quedan por debajo de 50 Ω).', float(p['z_rama'])))
    wb = max(p['ancho_boom'], w50 + 3*s.h, wr + 3*s.h)
    if d < wb + wp + 0.8:
        raise ValueError(tr('Con {0} dipolos la separación ({1:g} mm) debe ser al menos el ancho del boom más el de las tiras más 0,8 mm ({2:g} mm): reduce el ancho del boom.',
                            N, d, wb + wp + 0.8))
    f_est = tipos.estimar_f('array_superdirectivo', p, s.nombre)
    lam_g = C0/f_est*1e3/math.sqrt(eps_eff_microstrip(s.er, s.h, wr))
    sep_x = wr + 3.0                                                 # hueco entre los verticales de ramas contiguas
    paso_y = wr + 2.0                                                # y entre salidas de ramas contiguas del tronco
    y_bajo = BORDE_COBRE + max(9.0, wb/2 + 1.0)                      # las vías del conector llegan a ~7,5 mm: la línea fina empieza después
    y_sale = {k: y_bajo + (N - 1 - k)*paso_y for k in range(1, N)}    # la rama de mayor k sale más abajo
    y0 = max(BORDE_COBRE + p['largo_alimentacion'], y_sale[1] + wb/2 + wp/2 + 1.0)
    ys = [y0 + k*d for k in range(N)]
    h = d/2
    Xr, ant = {}, None
    for k in range(1, N):
        minimo = L1/2 + wb/2 + 2.5 if ant is None else ant + sep_x
        objetivo = (k*float(p['desfase']) % 360)/360*lam_g
        n = max(0, math.ceil((k*d + 2*minimo - objetivo)/lam_g - 1e-9))
        Xr[k] = (objetivo + n*lam_g - k*d)/2
        ant = Xr[k]
        if n > 0:
            avisos.append(tr('La rama del dipolo {0} necesita {1} vuelta(s) de línea completa (λg = {2:.1f} mm) para dar el retardo pedido.', k + 1, n, lam_g))
    sup_p = [g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_bajo), g.rectangulo(-wr/2, y_bajo, wr/2, ys[0]),
             g.rectangulo(0.0, ys[0] - wp/2, L1/2, ys[0] + wp/2)]
    inf_p = [g.rectangulo(-wb/2, BORDE_COBRE, wb/2, ys[0] + wp/2), g.rectangulo(-L1/2, ys[0] - wp/2, 0.0, ys[0] + wp/2)]
    for k in range(1, N):
        cam = [(0.0, y_sale[k]), (-Xr[k], y_sale[k]), (-Xr[k], ys[k] - h), (0.0, ys[k] - h), (0.0, ys[k])]
        sup_p += [g.engordar(cam, wr), g.rectangulo(0.0, ys[k] - wp/2, L1/2, ys[k] + wp/2)]
        inf_p += [g.engordar(cam, wb), g.rectangulo(-L1/2, ys[k] - wp/2, 0.0, ys[k] + wp/2)]
    return {'sup': unary_union(sup_p), 'inf': unary_union(inf_p), 'avisos': avisos, 'lam_g': lam_g, 'w50': w50, 'wr': wr, 'wb': wb, 'sep_x': sep_x,
            'ancho_izq': Xr[N - 1] + wb/2, 'retardos': [round(k*d + 2*Xr[k], 2) for k in range(1, N)]}


def _generar_array_sd_n(p, s, eps):
    """Array superdirectivo de N × `columnas` dipolos (N = `elementos`, 2 a 4; ver `_columna_sd`). Con `columnas` = 2, una T de dos líneas de 100 Ω sale
    del conector hacia los troncos de las dos columnas. `espejo` = 0: la columna de la derecha es la de la izquierda trasladada (los lazos de una
    quedan frente a los brazos de la otra, así que la separación mínima es grande). `espejo` = 1: la de la derecha es la imagen especular, con los
    lazos hacia fuera y los brazos hacia el centro (separación libre, por defecto ~λ0/2); espejo = 2: la imagen especular con los lazos hacia el centro (el lado de la red de alimentación) y los brazos hacia fuera; sus brazos de F.Cu y B.Cu cambian de lado, así que su
    corriente va invertida, y se compensa con λg/2 de línea de más en su lado de la T (el nodo se desplaza λg/4 hacia la otra columna)."""
    from shapely import affinity
    from . import tipos
    N = int(p['elementos'])
    L1, wp, d = p['largo'], p['ancho_pista'], p['separacion']
    col = _columna_sd(p, s, eps, N)
    w50, wb, sep_x, avisos = col['w50'], col['wb'], col['sep_x'], list(col['avisos'])
    extra = {}
    if int(p.get('columnas', 1)) < 2:
        sup, inf = col['sup'], col['inf']
    else:
        espejo = int(p.get('espejo', 0))
        f_est = tipos.estimar_f('array_superdirectivo', p, s.nombre)
        wt = ancho_microstrip(100.0, s.er, s.h)
        wbt = max(wb, wt + 3*s.h)
        lam_t = C0/f_est*1e3/math.sqrt(eps_eff_microstrip(s.er, s.h, wt))
        dx_min = {0: L1/2 + col['ancho_izq'] + 3.0, 1: L1 + 4.0, 2: 2*col['ancho_izq'] + 3.0}[espejo]
        dx_p = float(p.get('separacion_columnas', 0))
        dx = max(dx_min, dx_p if dx_p > 0 else (C0/f_est*1e3/2 if espejo == 1 else dx_min))
        if dx_p > 0 and dx > dx_p + 1e-9:
            avisos.append(tr('La separación entre columnas se sube a {0:.1f} mm, el mínimo para que no se toquen.', dx))
        if espejo == 1:                                              # el nodo de la T se desplaza λg/4: λg/2 de diferencia entre los dos lados
            xa, xb = -(dx/2 - lam_t/4), dx/2 + lam_t/4
        elif espejo == 2:                                            # la izquierda es la reflejada y lleva la línea más larga
            xa, xb = -(dx/2 + lam_t/4), dx/2 - lam_t/4
        else:
            xa, xb = -dx/2, dx/2
        if min(-xa, xb) < wbt + 2.0:
            raise ValueError(tr('La separación entre columnas ({0:.1f} mm) es demasiado pequeña para la T de alimentación: aumenta `separacion_columnas`.', dx))
        y_t = BORDE_COBRE + max(9.0, wbt/2 + 1.0)                    # tras las vías del conector
        dy = y_t - BORDE_COBRE
        def _col(x, refl):
            return tuple(affinity.translate(affinity.scale(c, -1.0, 1.0, origin=(0, 0)) if refl else c, x, dy) for c in (col['sup'], col['inf']))
        izq, der = _col(xa, espejo == 2), _col(xb, espejo == 1)
        sup = unary_union([g.rectangulo(-w50/2, BORDE_COBRE, w50/2, y_t + wt/2), g.rectangulo(xa, y_t - wt/2, xb, y_t + wt/2), izq[0], der[0]])
        inf = unary_union([g.rectangulo(-wbt/2, BORDE_COBRE, wbt/2, y_t + wbt/2), g.rectangulo(xa, y_t - wbt/2, xb, y_t + wbt/2), izq[1], der[1]])
        extra = {'columnas': 2, 'espejo': espejo, 'separacion_columnas_mm': round(xb - xa, 1), 'lambda_g_T_mm': round(lam_t, 2)}
    contorno, sup, inf = _placa_por_linea(sup, inf, p)
    if abs(float(p['z_rama'])/N - 50) > 25:
        avisos.append(tr('Con {0} ramas en paralelo, z_rama debería ser unos {1} Ω para dar 50 Ω.', N, 50*N))
    f_ref = tipos.estimar_f('array_superdirectivo', p, s.nombre)
    refl, datos_refl = _reflector_sd(contorno, p, f_ref)
    cod_haz, haz = _haz_array_sd(N, d, float(p['desfase']), C0/f_ref*1e3)
    if refl and cod_haz != 'z':
        avisos.append(tr('El reflector solo ayuda con el haz perpendicular a la placa; con este retardo el haz sale {0}.', haz))
    info = _info(contorno, {'hueco_minimo_mm': round(min(d - wp, sep_x), 2), 'pista_minima_mm': round(min(w50, col['wr'], wp), 3),
                            'radiador_mm': [round(L1, 2), round((N - 1)*d + wp, 2)], 'separacion_mm': round(d, 2),
                            'elementos': N, 'lambda_g_mm': round(col['lam_g'], 2), 'retardos_mm': col['retardos'], 'haz_estimado': haz,
                            'direccion_haz': cod_haz, 'avisos': avisos, **extra, **datos_refl})
    return Antena(tipo='array_superdirectivo', parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': inf}, ajuste=ajuste.vacio(),
                  radiador=unary_union([sup, inf]), contorno=contorno, zona_libre=contorno, puerto=_puerto_linea(w50), info=info, reflector=refl)



from . import rfid                       # noqa: E402  (RFID: bobina de LF/HF y etiqueta UHF)
generar_bobina = rfid.generar_bobina
generar_etiqueta = rfid.generar_etiqueta

from . import parches_directos           # noqa: E402  (parches con sonda y variantes)
generar_sonda = parches_directos.generar_sonda
generar_disco = parches_directos.generar_disco
generar_cp_truncado = parches_directos.generar_cp_truncado
generar_casi_cuadrado = parches_directos.generar_casi_cuadrado
generar_u = parches_directos.generar_u
generar_e = parches_directos.generar_e
generar_gap = parches_directos.generar_gap
generar_triangular = parches_directos.generar_triangular
generar_corto = parches_directos.generar_corto

TIPOS = {**parches_directos.TIPOS, 'ranura_anular': 'ranura_anular',
         'dipolo_plegado': 'plegado', 'dipolo_bigotes': 'bigotes', 'moxon': 'moxon', 'lpda': 'lpda', 'antena_ranura': 'ranura', 'espiral': 'espiral', 'torniquete': 'torniquete',
         'monopolo_uwb': 'uwb', 'uwb_cpw': 'uwb_cpw', 'parche_cp': 'parche_cp', 'array_serie': 'array_serie', 'antena_siw': 'siw',
         'bobina_nfc': 'bobina', 'etiqueta_uhf': 'etiqueta', 'superdirectiva': 'superdirectiva',
         'yagi_supergain': 'yagi_supergain', 'huygens_planar': 'huygens',
         'bucles_superdirectivos': 'bucles', 'array_superdirectivo': 'array_sd'}


def estimar_f(clave, p, er, eps, h=1.6):
    """Frecuencia estimada (Hz) del tipo `clave`; `er` es la εr del sustrato y `eps` la εeff de una pista impresa."""
    if clave in parches_directos.TIPOS:
        return parches_directos.estimar_f(clave, p, er, h)
    if clave == 'ranura_anular':
        return estimar_f_ranura_anular(p, er)
    if clave == 'bobina_nfc':
        return rfid.estimar_f_bobina(p, er, h)
    if clave == 'etiqueta_uhf':
        return rfid.estimar_f_etiqueta(p, eps)
    if clave in ('monopolo_uwb', 'uwb_cpw'):
        return estimar_f_uwb(p)
    if clave == 'parche_cp':
        return estimar_f_parche_cp(p, er, h)
    if clave == 'array_serie':
        return estimar_f_array_serie(p, er, h)
    if clave == 'antena_siw':
        return estimar_f_siw(p, er)
    if clave in ('superdirectiva', 'yagi_supergain'):
        return estimar_f_superdirectiva(p, eps)
    if clave == 'huygens_planar':
        return estimar_f_huygens(p, eps)
    if clave == 'bucles_superdirectivos':
        return estimar_f_bucles(p, er, h)
    if clave == 'array_superdirectivo':
        return estimar_f_array_sd(p, eps)
    if clave == 'dipolo_plegado':
        return estimar_f_plegado(p, eps)
    if clave == 'dipolo_bigotes':
        return estimar_f_bigotes(p, eps)
    if clave == 'moxon':
        return estimar_f_moxon(p, eps)
    if clave == 'lpda':
        return estimar_f_lpda(p, eps)
    if clave == 'antena_ranura':
        return estimar_f_ranura(p, er)
    if clave == 'espiral':
        return estimar_f_espiral(p, er)
    return estimar_f_torniquete(p)