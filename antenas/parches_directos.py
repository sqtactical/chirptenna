"""Parches con alimentación directa (sonda coaxial por detrás, 09-12) y variantes de banda ancha o polarización circular. Sin validar.

Estudiado el generador de RFLab (docs/desarrollo/rflab_estudio.md): casi todos sus parches se alimentan con una sonda que atraviesa el plano de
masa, en vez de una línea microstrip por el borde. La línea radia, carga el parche y pierde en FR4; nuestros parches de polarización circular,
con ranura en U y con parásito (alimentados por línea) no adaptaban. Aquí la alimentación es un puerto vertical «pasante» (coaxial soldado
por detrás, como la espiral y el torniquete) en el punto del parche donde la resistencia vale 50 Ω; el taladro y el cobre retirado alrededor los
pone el exportador.

Las fórmulas de tamaño son las de libro (modelo de línea de transmisión de Hammerstad, cavidad circular, factor de calidad de Q0 para las
esquinas cortadas) y no están calibradas: hay que centrar simulando (herramientas/barrido.py --centrar).
"""
import math

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from . import geometria as g
from . import ajuste
from .materiales import C0, ancho_microstrip, eps_eff_microstrip
from .modelo import Antena
from .i18n import tr

BORDE_COBRE = 0.5
PAD_VIVO = 3.0
TALADRO_COAX = 1.2
ANCHO_PUERTO = 1.0                 # ancho del puerto vertical de la simulación: del orden de la sonda
Z0 = 50.0

# f simulada / f del modelo de línea de transmisión, medidas con openEMS a 2,4 GHz en FR4 de 1,6 mm (09-12, herramientas/barrido.py, malla de 0,9 × la más fina)
K_SONDA = 0.947                    # parche rectangular con sonda: con la sonda a 7 mm del borde, L = 27,16 mm resuena en 2455 MHz (la fórmula daba 2592)
K_DISCO = 0.953                    # disco con la sonda a 5,7 mm del centro: a = 15,79 mm resuena en 2447 MHz (−25 dB)
K_CP = 0.94                        # esquinas cortadas (0,944) y casi cuadrado (0,928, desadaptado): la resonancia baja un ~5,5 % por la sonda
K_E = 0.95                         # largo del parche en E respecto al rectangular de la misma frecuencia (las ranuras alargan el camino)
K_E_F = 1.06                       # y la frecuencia simulada del parche en E optimizado (largo 27,35 mm, ranuras de 0,57 L) queda un 6 % sobre la del rectangular acortado
K_U = 0.787                        # la ranura en U baja la resonancia un 21 % frente al parche sin ranura
K_GAP = 0.95                       # parche excitado del par (la sonda desadaptada da 0,962)
K_TRIANGULAR = 1.0                 # sin calibrar (la sonda a un tercio de la altura no adaptó: sin resonancia clara)
K_CORTO = 0.917                    # λ/4 con vías: L = 13,16 mm resuena en 2450 MHz
R_PERDIDAS_FR4 = 156.0             # resistencia de pérdidas (dieléctrico y cobre) en paralelo con la del borde, para tanδ = 0,02: la sonda simulada
                                   # adapta a 7 mm (R_ef ≈ 105 Ω) y no a los 10,7 mm de la resistencia de borde sin pérdidas (321 Ω)
TAND_REF = 0.02

TIPOS = {'parche_sonda': 'sonda', 'parche_disco': 'disco', 'parche_cp_truncado': 'cp_truncado', 'parche_casi_cuadrado': 'casi_cuadrado',
         'parche_u': 'u', 'parche_e': 'e', 'parche_gap': 'gap', 'parche_triangular': 'triangular', 'parche_corto': 'corto'}


# ------------------------------------------------------------------ modelo de libro
def _dims(L, W, er, h):
    """εeff y extensión por el campo de borde de un parche de largo L y ancho W (Hammerstad)."""
    ee = (er + 1)/2 + (er - 1)/2/math.sqrt(1 + 12*h/W)
    dL = 0.412*h*(ee + 0.3)*(W/h + 0.264)/((ee - 0.258)*(W/h + 0.8))
    return ee, dL


def _f_rect(L, W, er, h):
    ee, dL = _dims(L, W, er, h)
    return C0/(2*(L + 2*dL)*1e-3*math.sqrt(ee))


def _j0(x):
    """Bessel J0 por serie (argumentos pequeños: k0·L·senθ < 12)."""
    x = np.asarray(x, float)
    t = np.ones_like(x)
    s = np.ones_like(x)
    for m in range(1, 40):
        t = -t*(x/2)**2/m**2
        s = s + t
    return s


def conductancias(W, L, f):
    """G1 y G12 [S] de la ranura radiante de un parche de ancho W y largo L [mm] a la frecuencia f [Hz] (Balanis, integrales numéricas)."""
    lam = C0/f*1e3
    k0 = 2*math.pi/lam
    th = np.linspace(1e-4, math.pi - 1e-4, 4000)
    x = k0*W/2*np.cos(th)
    f1 = (np.sin(x)/np.cos(th))**2*np.sin(th)**3
    paso = th[1] - th[0]
    g1 = float(np.sum(f1)*paso)/(120*math.pi**2)
    g12 = float(np.sum(f1*_j0(k0*L*np.sin(th)))*paso)/(120*math.pi**2)
    return g1, g12


def r_borde(W, L, f):
    """Resistencia de entrada en el borde radiante: 1/(2(G1 + G12))."""
    g1, g12 = conductancias(W, L, f)
    return 1/(2*(g1 + g12))


def r_borde_una_ranura(W, L, f):
    """Parche de λ/4 con un borde en cortocircuito: solo radia una ranura, R = 1/G1."""
    g1, _ = conductancias(W, L, f)
    return 1/g1


def distancia_sonda(R_borde, L, Z=Z0):
    """Distancia de la sonda al borde radiante para que R(d) = R_borde·cos²(π d/L) valga Z."""
    return L/math.pi*math.acos(math.sqrt(min(Z/R_borde, 1.0)))


def r_con_perdidas(R_borde, tand):
    """Resistencia de borde con las pérdidas del sustrato en paralelo: R_perdidas = 156 Ω × 0,02/tanδ (calibrada con openEMS en FR4; con menos pérdidas
    sube y la sonda se aleja del borde)."""
    if tand <= 0:
        return R_borde
    return 1/(1/R_borde + tand/(TAND_REF*R_PERDIDAS_FR4))


def _info(contorno, extra):
    x0, y0, x1, y1 = contorno.bounds
    extra.update({'placa_mm': [round(x1 - x0, 2), round(y1 - y0, 2)], 'area_placa_cm2': round(contorno.area/100, 2),
                  'f_sin_cortar_MHz': None, 'ajuste': None})
    extra.setdefault('avisos', [])
    extra.setdefault('alimentacion', 'sonda')
    return extra


def _puerto_sonda(x, y):
    return {'tipo': 'pasante', 'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (float(x), float(y)), 'ancho_linea': ANCHO_PUERTO,
            'ancho_puerto': ANCHO_PUERTO, 'taladro_mm': TALADRO_COAX, 'pad_vivo_mm': PAD_VIVO, 'pad_malla_mm': PAD_VIVO + 1.0}


def _montar(clave, p, s, sup, xs, ys, info, vias=()):
    """Antena de una sola cara de cobre sobre un plano de masa completo, con la sonda en (xs, ys)."""
    margen = max(6*s.h, p['margen_masa'])
    contorno = g.contorno_placa([sup.buffer(margen)], int(p.get('contorno', 1)))
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    avisos = info.setdefault('avisos', [])
    avisos.append(tr('Alimentación con un coaxial soldado por detrás (sonda): el vivo sube por un taladro hasta el parche y la malla va al plano de masa.'))
    return Antena(tipo=clave, parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': masa}, ajuste=ajuste.vacio(), radiador=sup, contorno=contorno,
                  zona_libre=None, puerto=_puerto_sonda(xs, ys), vias=list(vias), info=_info(contorno, info))


def _posicion(p, d_est):
    """Distancia de la sonda al borde: la pedida o la estimada."""
    return float(p.get('posicion_sonda', 0) or 0) or d_est


def estimar_f(clave, p, er, h=1.6):
    """Frecuencia estimada [Hz] de un tipo de este módulo."""
    return {'parche_sonda': estimar_f_sonda, 'parche_disco': estimar_f_disco, 'parche_cp_truncado': estimar_f_cp, 'parche_casi_cuadrado': estimar_f_cp,
            'parche_u': estimar_f_u, 'parche_e': estimar_f_e, 'parche_gap': estimar_f_gap, 'parche_triangular': estimar_f_triangular,
            'parche_corto': estimar_f_corto}[clave](p, er, h)


# ------------------------------------------------------------------ rectangular con sonda
def estimar_f_sonda(p, er, h=1.6):
    return K_SONDA*_f_rect(p['largo'], p['ancho'], er, h)


def generar_sonda(p, s, eps):
    """Parche rectangular de largo L (la dimensión resonante, en y) y ancho W, con la sonda en el eje a la distancia d del borde de abajo
    donde R(d) = Rb·cos²(π d/L) = 50 Ω."""
    L, W = p['largo'], p['ancho']
    f = estimar_f_sonda(p, s.er, s.h)
    Rb = r_con_perdidas(r_borde(W, L, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, L))
    sup = g.rectangulo(-W/2, -L/2, W/2, L/2)
    return _montar('parche_sonda', p, s, sup, 0.0, -L/2 + d,
                   {'R_borde_estimada_ohm': round(Rb, 1), 'sonda_desde_borde_mm': round(d, 2), 'radiador_mm': [round(W, 2), round(L, 2)],
                    'f_estimada_MHz': round(f/1e6, 1)})


# ------------------------------------------------------------------ circular (TM11)
def _radio_efectivo(a, er, h):
    return a*math.sqrt(1 + 2*h/(math.pi*er*a)*(math.log(math.pi*a/(2*h)) + 1.7726))


def estimar_f_disco(p, er, h=1.6):
    ae = _radio_efectivo(p['radio'], er, h)
    return K_DISCO*1.8412*C0/(2*math.pi*ae*1e-3*math.sqrt(er))


def _j1(x):
    t = x/2
    s = t
    for m in range(1, 40):
        t = -t*(x/2)**2/(m*(m + 1))
        s = s + t
    return s


def sonda_disco(a, ae, k, R_borde, Z=Z0):
    """Radio ρ0 del punto donde R(ρ) = R_borde·(J1(kρ)/J1(ka))² = Z (bisección: J1 crece desde 0 hasta el borde)."""
    ref = _j1(k*ae)
    lo, hi = 0.0, a
    for _ in range(60):
        mid = (lo + hi)/2
        if R_borde*(_j1(k*mid)/ref)**2 < Z:
            lo = mid
        else:
            hi = mid
    return (lo + hi)/2


def generar_disco(p, s, eps):
    """Parche circular que resuena en el modo TM11 (f = 1,8412 c/(2π ae √εr)) con la sonda en el radio ρ0 donde la resistencia vale 50 Ω, a partir de
    una resistencia de borde supuesta (no hay forma cerrada: típicamente 150–300 Ω)."""
    a = p['radio']
    f = estimar_f_disco(p, s.er, s.h)
    ae = _radio_efectivo(a, s.er, s.h)
    k = 2*math.pi*f/C0*1e-3*math.sqrt(s.er)                       # número de onda en el sustrato [1/mm]
    rho = _posicion(p, sonda_disco(a, ae, k, p['r_borde']))
    sup = Point(0, 0).buffer(a, 64)
    return _montar('parche_disco', p, s, sup, rho, 0.0,
                   {'radio_efectivo_mm': round(ae, 2), 'sonda_desde_centro_mm': round(rho, 2), 'radiador_mm': [round(2*a, 2), round(2*a, 2)],
                    'f_estimada_MHz': round(f/1e6, 1)})


# ------------------------------------------------------------------ polarización circular: esquinas cortadas y casi cuadrado
def _q0(f, ee, h):
    return C0*math.sqrt(ee)/(4*f*h*1e-3)


def estimar_f_cp(p, er, h=1.6):
    a = p['lado']
    return K_CP*_f_rect(a, a, er, h)


def generar_cp_truncado(p, s, eps):
    """Parche cuadrado de lado a con dos esquinas opuestas cortadas (catetos c = a/√(2·Q0)) y la sonda en el eje a la distancia donde R = 50 Ω: la
    diagonal de los cortes separa los dos modos degenerados y los deja a 90° entre sí."""
    a = p['lado']
    f = estimar_f_cp(p, s.er, s.h)
    ee, _ = _dims(a, a, s.er, s.h)
    Q0 = _q0(f, ee, s.h)
    c = float(p.get('corte', 0) or 0)*a or a/math.sqrt(2*Q0)
    sup = g.rectangulo(-a/2, -a/2, a/2, a/2)
    sg = -1 if int(p.get('diagonal', 0)) == 1 else 1
    for sx, sy in ((sg, 1), (-sg, -1)):
        sup = sup.difference(Polygon([(sx*a/2, sy*a/2), (sx*(a/2 - c), sy*a/2), (sx*a/2, sy*(a/2 - c))]))
    Rb = r_con_perdidas(r_borde(a, a, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, a))
    return _montar('parche_cp_truncado', p, s, sup, 0.0, -a/2 + d,
                   {'Q0': round(Q0, 1), 'corte_mm': round(c, 3), 'area_quitada_%': round(100*c*c/(a*a), 2), 'R_borde_estimada_ohm': round(Rb, 1),
                    'sonda_desde_borde_mm': round(d, 2), 'radiador_mm': [round(a, 2), round(a, 2)], 'polarizacion': 'circular',
                    'f_estimada_MHz': round(f/1e6, 1),
                    'avisos': [tr('Razón axial estrecha (3 dB en ~0,5–1,5 % de ancho): afina el corte de 0,1 en 0,1 mm y el lado para llevar el mínimo de la razón axial a la frecuencia.')]})


def generar_casi_cuadrado(p, s, eps):
    """Parche de lados a(1 ± δ), con δ = 1/(2·Q0): el lado largo resuena un poco por debajo de f0 y el corto un poco por encima, así que en f0 cada
    modo está a ±45° y los dos quedan a 90°. La sonda va en la diagonal, a igual distancia de dos bordes, donde cada modo aporta 25 Ω (50 Ω en serie)."""
    a = p['lado']
    f = estimar_f_cp(p, s.er, s.h)
    ee, _ = _dims(a, a, s.er, s.h)
    Q0 = _q0(f, ee, s.h)
    delta = float(p.get('asimetria', 0) or 0) or 1/(2*Q0)
    Lx, Ly = a*(1 + delta), a*(1 - delta)
    Rb = r_con_perdidas(r_borde(a, a, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, a, Z0/2))
    sg = -1 if int(p.get('diagonal', 0)) == 1 else 1
    xs = sg*(-Lx/2 + d)
    return _montar('parche_casi_cuadrado', p, s, g.rectangulo(-Lx/2, -Ly/2, Lx/2, Ly/2), xs, -Ly/2 + d,
                   {'Q0': round(Q0, 1), 'lado_x_mm': round(Lx, 3), 'lado_y_mm': round(Ly, 3), 'R_borde_estimada_ohm': round(Rb, 1),
                    'sonda_desde_bordes_mm': round(d, 2), 'radiador_mm': [round(Lx, 2), round(Ly, 2)], 'polarizacion': 'circular',
                    'f_estimada_MHz': round(f/1e6, 1),
                    'avisos': [tr('Diferencia entre lados de solo {0:.2f} mm: la tolerancia de fabricación de JLC (±0,1 mm) ya es una parte importante. La banda de razón axial es estrecha.',
                                  Lx - Ly)]})


# ------------------------------------------------------------------ banda ancha: ranura en U y E
def estimar_f_u(p, er, h=1.6):
    return K_U*_f_rect(p['largo'], p['ancho'], er, h)


def estimar_f_e(p, er, h=1.6):
    return K_E_F*K_SONDA*_f_rect(p['largo']/K_E, p['ancho'], er, h)


def generar_u(p, s, eps):
    """Parche rectangular con una ranura en U (base a `base`·L del borde de la sonda, brazos hacia el borde de arriba) y la sonda dentro de la U. La
    ranura mide Ls = k·λ0/(2√((εr+1)/2)) por la línea central; el ancho exterior B es `ancho_u`·W y cada brazo Lu = (Ls − B + 2·ws)/2."""
    L, W = p['largo'], p['ancho']
    f = estimar_f_u(p, s.er, s.h)
    lam0 = C0/f*1e3
    ws = p['ancho_ranura']
    Ls = p['k_ranura']*lam0/(2*math.sqrt((s.er + 1)/2))
    B = p['ancho_u']*W
    Lu = (Ls - B + 2*ws)/2
    yb = p['base']*L
    avisos = []
    tope = L - yb - 1.0
    if Lu > tope:
        avisos.append(tr('Los brazos de la U no caben ({0:.1f} mm): se acortan a {1:.1f} mm. Sube el ancho de la U o el largo del parche.', Lu, tope))
        Lu = tope
    parche = g.rectangulo(-W/2, -L/2, W/2, L/2)
    x_int = B/2 - ws
    u = unary_union([g.rectangulo(-B/2, -L/2 + yb, B/2, -L/2 + yb + ws), g.rectangulo(-B/2, -L/2 + yb, -x_int, -L/2 + yb + Lu),
                     g.rectangulo(x_int, -L/2 + yb, B/2, -L/2 + yb + Lu)])
    sup = parche.difference(u)
    Rb = r_con_perdidas(r_borde(W, L, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, L))
    if d < yb + ws + 1.0 or d > yb + Lu:
        avisos.append(tr('La sonda queda fuera de la U ({0:.1f} mm del borde): se pone dentro, a {1:.1f} mm.', d, yb + ws + 2.0))
        d = yb + ws + 2.0
    return _montar('parche_u', p, s, sup, 0.0, -L/2 + d,
                   {'largo_ranura_mm': round(Ls, 2), 'ancho_u_mm': round(B, 2), 'brazo_u_mm': round(Lu, 2), 'hueco_entre_brazos_mm': round(B - 2*ws, 2),
                    'R_borde_estimada_ohm': round(Rb, 1), 'sonda_desde_borde_mm': round(d, 2), 'radiador_mm': [round(W, 2), round(L, 2)],
                    'hueco_minimo_mm': round(ws, 3), 'pista_minima_mm': round(ws, 3), 'f_estimada_MHz': round(f/1e6, 1),
                    'avisos': avisos + [tr('La ranura en U ensancha la banda con sustratos gruesos (h ≳ 0,05 λ); con FR4 de 1,6 mm a 2,4 GHz (0,013 λ) la mejora es pequeña.')]})


def generar_e(p, s, eps):
    """Parche en E: dos ranuras paralelas de largo `largo_ranura`·L desde el borde de arriba, a ±`pos_ranura`·W del eje; el parche se acorta un 5 % y la
    sonda va en el dedo central."""
    L, W = p['largo'], p['ancho']
    f = estimar_f_e(p, s.er, s.h)
    ws = p['ancho_ranura']
    Ls = p['largo_ranura']*L
    Ps = p['pos_ranura']*W
    parche = g.rectangulo(-W/2, -L/2, W/2, L/2)
    cortes = [g.rectangulo(sg*Ps - ws/2, L/2 - Ls, sg*Ps + ws/2, L/2 + 1.0) for sg in (-1, 1)]
    sup = parche.difference(unary_union(cortes))
    Wc = 2*(Ps - ws/2)
    Rb = r_con_perdidas(r_borde(W, L, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, L))
    return _montar('parche_e', p, s, sup, 0.0, -L/2 + d,
                   {'largo_ranura_mm': round(Ls, 2), 'dedo_central_mm': round(Wc, 2), 'dedo_exterior_mm': round(W/2 - Ps - ws/2, 2),
                    'R_borde_estimada_ohm': round(Rb, 1), 'sonda_desde_borde_mm': round(d, 2), 'radiador_mm': [round(W, 2), round(L, 2)],
                    'hueco_minimo_mm': round(ws, 3), 'pista_minima_mm': round(ws, 3), 'f_estimada_MHz': round(f/1e6, 1),
                    'avisos': [tr('Como la ranura en U, la banda ancha del parche en E pide un sustrato grueso; con FR4 de 1,6 mm a 2,4 GHz espera poco.')]})


# ------------------------------------------------------------------ parche con parásito acoplado por el borde
def estimar_f_gap(p, er, h=1.6):
    return K_GAP*_f_rect(p['largo'], p['ancho'], er, h)


def generar_gap(p, s, eps):
    """Parche excitado de largo L y, pegado a su borde radiante de arriba a `hueco_acople` mm, un parásito del mismo ancho y de largo
    `factor_parasito`·L (≈ 1,04): su resonancia queda un 4 % más baja y se solapa con la del excitado. La sonda va en el excitado (o, con
    `alimentacion` = 1, una muesca con línea microstrip desde abajo)."""
    L, W = p['largo'], p['ancho']
    f = estimar_f_gap(p, s.er, s.h)
    Lp = p['factor_parasito']*L
    g_a = p['hueco_acople']
    excitado = g.rectangulo(-W/2, -L/2, W/2, L/2)
    parasito = g.rectangulo(-W/2, L/2 + g_a, W/2, L/2 + g_a + Lp)
    Rb = r_con_perdidas(r_borde(W, L, f), s.tand)
    d = _posicion(p, distancia_sonda(Rb, L))
    extra = {'f_parasito_estimada_MHz': round(f/p['factor_parasito']/1e6, 1), 'R_borde_estimada_ohm': round(Rb, 1), 'f_estimada_MHz': round(f/1e6, 1),
             'sonda_desde_borde_mm': round(d, 2), 'hueco_minimo_mm': round(g_a, 3),
             'avisos': [tr('Si el hueco es grande o el parásito muy largo, la respuesta muestra dos mínimos separados; si es muy pequeño, se pierde banda.')]}
    if int(p.get('alimentacion', 0)) == 0:
        extra['radiador_mm'] = [round(W, 2), round(L + g_a + Lp, 2)]
        return _montar('parche_gap', p, s, unary_union([excitado, parasito]), 0.0, -L/2 + d, extra)
    # alimentación por muesca desde abajo, con la línea de 50 Ω hasta el borde de la placa (SMA de canto)
    w50 = ancho_microstrip(50, s.er, s.h)
    hm = p['hueco_muesca']
    l50 = p['largo_alimentacion']
    y_ent = -L/2 - l50
    muesca = g.rectangulo(-w50/2 - hm, -L/2 - 1, w50/2 + hm, -L/2 + d)
    sup = unary_union([excitado.difference(muesca), g.rectangulo(-w50/2, y_ent + BORDE_COBRE, w50/2, -L/2 + d), parasito])
    margen = max(6*s.h, p['margen_masa'])
    contorno = g.contorno_placa([sup.buffer(margen)], int(p.get('contorno', 1)), recorte=(-1e4, y_ent, 1e4, 1e4))
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    mv = lambda geo: g.mover(geo, 0, -y_ent)
    extra.update({'radiador_mm': [round(W, 2), round(L + g_a + Lp, 2)], 'alimentacion': 'muesca', 'ancho_linea_50ohm_mm': round(w50, 3),
                  'pista_minima_mm': round(w50, 3), 'muesca_mm': round(d, 2)})
    extra['hueco_minimo_mm'] = round(min(hm, g_a), 3)
    return Antena(tipo='parche_gap', parametros=dict(p), capas={'F.Cu': mv(sup), 'B.Cu': mv(masa)}, ajuste=ajuste.vacio(), radiador=mv(sup),
                  contorno=mv(contorno), zona_libre=None,
                  puerto={'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, 2.0), 'ancho_linea': w50}, info=_info(mv(contorno), extra))


# ------------------------------------------------------------------ triangular equilátero
def estimar_f_triangular(p, er, h=1.6):
    ae = p['lado'] + h/math.sqrt(er)
    return K_TRIANGULAR*2*C0/(3*ae*1e-3*math.sqrt(er))


def generar_triangular(p, s, eps):
    """Parche triangular equilátero de lado a (frecuencia fr = 2c/(3 ae √εr), ae = a + h/√εr) con la base abajo y la sonda en el eje, a un tercio de la
    altura de la base (cerca del centroide); la posición de 50 Ω no tiene forma cerrada: hay que mover la sonda simulando."""
    a = p['lado']
    H = a*math.sqrt(3)/2
    f = estimar_f_triangular(p, s.er, s.h)
    d = _posicion(p, H/3)
    sup = Polygon([(-a/2, -H/3), (a/2, -H/3), (0.0, 2*H/3)])
    return _montar('parche_triangular', p, s, sup, 0.0, -H/3 + d,
                   {'altura_mm': round(H, 2), 'sonda_desde_base_mm': round(d, 2), 'radiador_mm': [round(a, 2), round(H, 2)], 'f_estimada_MHz': round(f/1e6, 1),
                    'avisos': [tr('La posición de la sonda de 50 Ω no tiene fórmula cerrada para un parche triangular: se parte de un tercio de la altura y hay que ajustarla simulando.')]})


# ------------------------------------------------------------------ λ/4 con vías (media área)
def estimar_f_corto(p, er, h=1.6):
    ee, dL = _dims(p['largo'], p['ancho'], er, h)
    return K_CORTO*C0/(4*(p['largo'] + dL)*1e-3*math.sqrt(ee))


def generar_corto(p, s, eps):
    """Parche de λ/4: un borde, con una fila de vías a masa, es una pared eléctrica y el parche resuena con la mitad de largo (la mitad de área). Solo radia
    la ranura del borde abierto (R = 1/G1, unos cientos de ohmios): la sonda va a la distancia d del borde abierto donde R(d) = R1·cos²(π d/(2L)) vale 50 Ω."""
    L, W = p['largo'], p['ancho']
    f = estimar_f_corto(p, s.er, s.h)
    paso = p['paso_via']
    R1 = r_con_perdidas(r_borde_una_ranura(W, 2*L, f), s.tand)
    d_est = 2*L/math.pi*math.acos(math.sqrt(min(Z0/R1, 1.0)))
    d = _posicion(p, d_est)
    n = max(int(math.ceil(W/paso)), 2)
    xs = [(i - (n - 1)/2)*paso for i in range(n)]
    pad = 0.6
    sup = g.rectangulo(-W/2, -L/2, W/2, L/2 + pad/2)
    avisos = []
    if paso < 1.0:
        avisos.append(tr('El paso entre vías ({0:.2f} mm) es muy corto para taladrar de 0,3 mm: sube el paso.', paso))
    return _montar('parche_corto', p, s, sup, 0.0, -L/2 + d,
                   {'R_borde_una_ranura_ohm': round(R1, 1), 'sonda_desde_borde_abierto_mm': round(d, 2), 'vias': n, 'paso_via_mm': round(paso, 3),
                    'radiador_mm': [round(W, 2), round(L + pad/2, 2)], 'f_estimada_MHz': round(f/1e6, 1), 'avisos': avisos
                    + [tr('Con las vías el parche queda en cortocircuito en continua (la sonda toca masa por el parche): es normal.')]},
                   vias=[(x, L/2) for x in xs])

