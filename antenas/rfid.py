"""RFID: bobinas de LF/HF (125–134 kHz, 13,56 MHz) por cálculo analítico y etiqueta UHF (868/915 MHz) con su figura de mérito.

**Bobinas** (`bobina_nfc`): el acoplo es inductivo (campo cercano), no radiado; openEMS no es práctico a 13,56 MHz (λ = 22 m) y aquí no se simula.
Se calcula con fórmulas cerradas (Mohan, lámina de corriente): inductancia, resistencia con efecto pelicular, capacidad parásita (orientativa),
condensador de sintonía, Q, acoplo entre la bobina del lector y la de la etiqueta y alcance por el campo H mínimo.

**Etiqueta UHF** (`etiqueta_uhf`): dipolo con meandros y bucle de adaptación, de una sola cara. El chip no es de 50 Ω: se simula con un puerto de 50 Ω
en su hueco y la figura de mérito es el coeficiente de transferencia de potencia τ = 4·Rc·Ra / |Zc + Za|² y el alcance de Friis. Todo simulado o
calculado, sin medir. Los datos del chip por defecto son típicos y hay que cambiarlos por los de su hoja de datos.
"""
import math

import numpy as np
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import unary_union

from . import geometria as g
from .modelo import Antena
from .i18n import tr
from . import ajuste
from . import conector

MU0 = 4e-7*math.pi
EPS0 = 8.854187817e-12
C0 = 299792458.0
RHO_CU = 1.72e-8            # Ω·m
ESPESOR_CU_MM = 0.035       # 1 oz
BORDE_COBRE = 0.5

# ------------------------------------------------------------------ bobinas planas (LF / HF)
# Mohan et al. 1999, «Simple accurate expressions for planar spiral inductances», lámina de corriente: L = μ0 n² d_avg c1/2 · [ln(c2/ρ) + c3 ρ + c4 ρ²]
_MOHAN = {'cuadrada': (1.27, 2.07, 0.18, 0.13), 'hexagonal': (1.09, 2.23, 0.00, 0.17), 'octogonal': (1.07, 2.29, 0.00, 0.19), 'circular': (1.00, 2.46, 0.00, 0.20)}


def inductancia_espiral(n, d_ext_mm, ancho_mm, sep_mm, forma='cuadrada'):
    """Inductancia (H) de una espiral plana de `n` vueltas, lado o diámetro exterior `d_ext_mm`, pista `ancho_mm` y hueco `sep_mm` (entre pistas)."""
    d_int = d_ext_mm - 2*n*(ancho_mm + sep_mm) + 2*sep_mm
    if d_int <= 0:
        raise ValueError(tr('La bobina no cabe: con {0} vueltas el hueco central sale negativo (diámetro interior {1:.1f} mm)', n, d_int))
    d_avg, rho = (d_ext_mm + d_int)/2e3, (d_ext_mm - d_int)/(d_ext_mm + d_int)
    c1, c2, c3, c4 = _MOHAN[forma]
    return MU0*n*n*d_avg*c1/2*(math.log(c2/rho) + c3*rho + c4*rho*rho)


COS_OCT = math.cos(math.pi/8)
FORMAS = {0: 'cuadrada', 1: 'rectangular', 2: 'circular', 3: 'octogonal'}      # valores del parámetro `forma` de la bobina


def vueltas_que_caben(n, d_ext_mm, ancho_mm, sep_mm, alto_mm=None, redonda=False):
    """Vueltas que caben de verdad: como mucho `n`, dejando un hueco central de al menos una pista (en una bobina rectangular manda el lado corto)."""
    q = ancho_mm + sep_mm
    d = min(d_ext_mm, alto_mm) if alto_mm else d_ext_mm
    if redonda:                 # la espiral redonda u octogonal acaba abajo, a n − 0,25 vueltas: sin esquina que ayude, pide dos pasos más de hueco central
        d -= 2*q
    return max(1, min(int(n), int((d + 2*sep_mm)/(2*q) - 0.5)))


def largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma='cuadrada', alto_mm=None):
    """Longitud de la pista (mm), por el eje de cada vuelta. En la octogonal `d_ext_mm` es el diámetro de vértice a vértice; el paso radial
    de cada vuelta es q/cos(22,5°) para que el hueco entre lados paralelos sea el pedido."""
    q = ancho_mm + sep_mm
    total = 0.0
    for i in range(n):
        if forma == 'rectangular':
            total += 2*((d_ext_mm - ancho_mm - 2*i*q) + ((alto_mm or d_ext_mm) - ancho_mm - 2*i*q))
        elif forma == 'octogonal':
            total += 8*(d_ext_mm - ancho_mm/COS_OCT - 2*i*q/COS_OCT)*math.sin(math.pi/8)
        else:
            d = d_ext_mm - ancho_mm - 2*i*q       # lado (o diámetro) del eje de la vuelta i
            total += 4*d if forma != 'circular' else math.pi*d
    return total


def resistencia(l_mm, ancho_mm, f_Hz, espesor_mm=ESPESOR_CU_MM):
    """Resistencia (Ω) de la pista a la frecuencia dada: continua y con efecto pelicular (corriente en las dos caras de la pista)."""
    r_dc = RHO_CU*l_mm*1e-3/(ancho_mm*1e-3*espesor_mm*1e-3)
    if f_Hz <= 0:
        return r_dc
    delta = math.sqrt(RHO_CU/(math.pi*f_Hz*MU0))*1e3      # mm
    t = espesor_mm
    r = r_dc*t/(2*delta*(1 - math.exp(-t/(2*delta)))) if t > 2*delta else r_dc
    return r*K_PROXIMIDAD


K_PROXIMIDAD = 2.0          # efecto de proximidad entre vueltas vecinas (sube R y baja Q): estimación, sin calibrar con ninguna bobina medida


def capacidad_parasita_pF(n, d_ext_mm, ancho_mm, sep_mm, er, h_mm, forma='cuadrada', alto_mm=None):
    """Capacidad parásita orientativa (pF): entre vueltas (flancos de las pistas) y del cruce de la vía de retorno. Sin calibrar: dentro de ×2."""
    if n < 2:
        return 0.0
    l_vuelta = largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm)/n
    er_ef = (er + 1)/2
    c_lin = EPS0*er_ef*(ESPESOR_CU_MM/sep_mm + 0.7)                       # F/m entre dos pistas vecinas (flancos + borde)
    c_flancos = (n - 1)*c_lin*l_vuelta*1e-3/n**2                          # entre vueltas vecinas con 1/n de la tensión total
    c_cruce = 0.3*(n - 1)*EPS0*er*(ancho_mm*1e-3)**2/(h_mm*1e-3)          # el retorno por B.Cu cruza bajo las vueltas
    return (c_flancos + c_cruce)*1e12


def resonancia_Hz(L_H, C_pF):
    return 1/(2*math.pi*math.sqrt(L_H*C_pF*1e-12)) if L_H > 0 and C_pF > 0 else 0.0


def condensador_sintonia_pF(L_H, f_Hz, c_parasita_pF=0.0):
    """Condensador (pF) que, con la capacidad parásita, resuena con L a f."""
    return 1/((2*math.pi*f_Hz)**2*L_H)*1e12 - c_parasita_pF


E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]


def e24_cercano(valor):
    """Valor E24 más cercano (misma unidad)."""
    if valor <= 0:
        return 0.0
    dec = math.floor(math.log10(valor))
    cand = [m*10**d for d in (dec - 1, dec, dec + 1) for m in E24]
    return min(cand, key=lambda c: abs(math.log(c/valor)))


def inductancia_mutua(r1_mm, r2_mm, z_mm, n1=1, n2=1):
    """Inductancia mutua (H) entre dos espiras circulares coaxiales de radios r1 y r2 a distancia z (integral de Neumann, n puntos); × n1·n2 vueltas."""
    a, b, z = r1_mm*1e-3, r2_mm*1e-3, z_mm*1e-3
    phi = np.linspace(0, 2*math.pi, 2001)
    integrando = np.cos(phi)/np.sqrt(a*a + b*b + z*z - 2*a*b*np.cos(phi))
    integral = float((np.trapezoid if hasattr(np, 'trapezoid') else np.trapz)(integrando, phi))
    return MU0*a*b/2*integral*n1*n2


def campo_H_eje(n, radio_mm, corriente_A, z_mm):
    """Campo H (A/m) en el eje de una bobina circular de `n` vueltas y radio medio dado, a distancia z, con la corriente dada."""
    a, z = radio_mm*1e-3, z_mm*1e-3
    return n*corriente_A*a*a/(2*(a*a + z*z)**1.5)


def alcance_h_mm(n, radio_mm, corriente_A, h_min_Am=1.5):
    """Distancia (mm) en el eje a la que el campo H cae a `h_min_Am` (ISO 14443: 1,5 A/m mínimo de una etiqueta); 0 si ya no llega ni pegada."""
    if campo_H_eje(n, radio_mm, corriente_A, 0.0) < h_min_Am:
        return 0.0
    lo, hi = 0.0, 1000.0
    for _ in range(60):
        mid = (lo + hi)/2
        if campo_H_eje(n, radio_mm, corriente_A, mid) >= h_min_Am:
            lo = mid
        else:
            hi = mid
    return lo


def _inductancia_forma(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm):
    """L (H) según la forma. Rectangular: se usa el lado de la cuadrada de la misma área exterior (√(largo·alto)); octogonal: Mohan con el diámetro entre lados
    paralelos (d_ext es de vértice a vértice)."""
    if forma == 'rectangular':
        return inductancia_espiral(n, math.sqrt(d_ext_mm*(alto_mm or d_ext_mm)), ancho_mm, sep_mm, 'cuadrada')
    if forma == 'octogonal':
        return inductancia_espiral(n, d_ext_mm*COS_OCT, ancho_mm, sep_mm, 'octogonal')
    return inductancia_espiral(n, d_ext_mm, ancho_mm, sep_mm, forma)


def radio_equivalente_mm(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm=None):
    """Radio (mm) de la espira circular con la misma área media que la espiral."""
    q = ancho_mm + sep_mm
    if forma == 'rectangular':
        return math.sqrt((d_ext_mm - n*q)*((alto_mm or d_ext_mm) - n*q)/math.pi)
    if forma == 'octogonal':
        return 0.5135*(d_ext_mm*COS_OCT - n*q)       # área del octógono = 0,8284 F² (F entre lados): radio del círculo de la misma área
    if forma == 'circular':
        return (d_ext_mm - n*q)/2
    return (d_ext_mm - n*q)/math.sqrt(math.pi)


def analizar_bobina(n, d_ext_mm, ancho_mm, sep_mm, f_Hz, er=4.5, h_mm=1.6, forma='cuadrada', c_pF=None, corriente_A=0.2, alto_mm=None):
    """Todo lo calculable de una bobina plana: L, R, C parásita, condensador de sintonía (E24), Q, ancho de banda y alcance de lectura.
    `forma`: cuadrada, rectangular (con `alto_mm`), circular u octogonal. `c_pF` es el condensador montado (None = el E24 que resuena con la bobina)."""
    L = _inductancia_forma(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm)
    l = largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm)
    R = resistencia(l, ancho_mm, f_Hz)
    Cp = capacidad_parasita_pF(n, d_ext_mm, ancho_mm, sep_mm, er, h_mm, forma, alto_mm)
    c_ideal = condensador_sintonia_pF(L, f_Hz, Cp)
    if c_pF is None:
        c_pF = e24_cercano(c_ideal) if c_ideal > 0 else 0.0
    f_res = resonancia_Hz(L, c_pF + Cp)
    f_prop = resonancia_Hz(L, Cp)
    Q = 2*math.pi*f_Hz*L/R if R > 0 else float('inf')
    radio = radio_equivalente_mm(n, d_ext_mm, ancho_mm, sep_mm, forma, alto_mm)
    avisos = []
    if c_ideal <= 0:
        avisos.append(tr('La capacidad parásita ({0:.1f} pF) ya basta para resonar por encima de la frecuencia: hay que bajar L (menos vueltas o menos lado).', Cp))
    if f_prop < 3*f_Hz:
        avisos.append(tr('La autorresonancia de la bobina ({0:.0f} MHz) queda a menos de 3 veces la frecuencia de trabajo.', f_prop/1e6))
    return {'L_uH': L*1e6, 'R_ohm': R, 'largo_pista_mm': l, 'Cp_pF': Cp, 'C_ideal_pF': c_ideal, 'C_montado_pF': c_pF,
            'f_res_MHz': f_res/1e6, 'f_autorresonancia_MHz': f_prop/1e6, 'Q': Q, 'ancho_banda_kHz': f_Hz/Q/1e3 if Q else None,
            'radio_medio_mm': radio, 'alcance_mm': alcance_h_mm(n, radio, corriente_A), 'avisos': avisos}


def acoplo(L1_H, L2_H, r1_mm, r2_mm, z_mm, n1, n2):
    """Coeficiente de acoplo k = M / √(L1 L2) entre la bobina del lector (1) y la de la etiqueta (2), coaxiales y a distancia z."""
    M = inductancia_mutua(r1_mm, r2_mm, z_mm, n1, n2)
    return M/math.sqrt(L1_H*L2_H)


# ------------------------------------------------------------------ geometría de la bobina plana (cuadrada, rectangular, redonda u octogonal)
def _puntos_espiral(d_ext, alto, ancho, sep, n):
    """Eje de la espiral rectangular (de fuera hacia dentro, en el sentido horario visto desde arriba; la cuadrada es el caso alto = d_ext)."""
    q = ancho + sep
    ax, ay = (d_ext - ancho)/2, (alto - ancho)/2
    pts = []
    for i in range(n):
        t = i*q
        pts += [(-ax + t, -ay + t), (ax - t, -ay + t), (ax - t, ay - t), (-ax + t, ay - t)]
        if i < n - 1:
            pts.append((-ax + t, -ay + t + q))
    # la última vuelta se queda en el tercer vértice: quitar el cuarto para no pisar la pista siguiente
    return pts[:-1] if n >= 1 else pts


def _puntos_polar(d_ext, ancho, sep, n, lados=None):
    """Eje de la espiral redonda (`lados` = None: un punto cada 5°) u octogonal (8 lados por vuelta): empieza a la izquierda, gira en sentido horario y acaba tras
    n − 0,25 vueltas abajo. En la octogonal `d_ext` es el diámetro de vértice a vértice y el paso radial es q/cos 22,5°, que deja entre lados
    paralelos el hueco pedido."""
    q = ancho + sep
    oct_ = lados == 8
    dr = q/COS_OCT if oct_ else q
    r0 = d_ext/2 - (ancho/2)/(COS_OCT if oct_ else 1.0)
    pasos = lados or 72
    total = int(round(pasos*(n - 0.25)))
    pts = []
    for k in range(total + 1):
        r = r0 - dr*k/pasos
        ang = math.pi - 2*math.pi*k/pasos
        pts.append((r*math.cos(ang), r*math.sin(ang)))
    return pts


def _contorno_bobina(p, cobre, margen):
    """Placa de la bobina: 0 = rectángulo ajustado al cobre, 1 = tarjeta ISO 7810 ID-1 (85,6 × 54 mm, esquinas de 3,18 mm), 2 = redonda ajustada al cobre."""
    x0, y0, x1, y1 = cobre.bounds
    cx, cy = 0.0, 0.0           # la bobina está centrada en el origen: la tarjeta y el disco se centran en ella (los terminales quedan a un lado)
    modo = int(p.get('placa', 0))
    if modo == 1:
        c = g.rectangulo(cx - TARJETA[0]/2, cy - TARJETA[1]/2, cx + TARJETA[0]/2, cy + TARJETA[1]/2)
        return c.buffer(-TARJETA[2], join_style='round').buffer(TARJETA[2], 16)
    if modo == 2:
        return Point(cx, cy).buffer(Point(cx, cy).hausdorff_distance(cobre) + margen, 64)
    return g.contorno_placa([cobre.buffer(margen)], 0)


TARJETA = (85.6, 54.0, 3.18)        # ISO/IEC 7810 ID-1: largo, alto, radio de las esquinas [mm]


def generar_bobina(p, s, eps):
    """Bobina plana (cuadrada, rectangular, redonda u octogonal) en F.Cu con el retorno del centro por B.Cu (dos vías); los dos terminales quedan a la izquierda,
    listos para el condensador y el chip. La placa puede ser un rectángulo, una tarjeta ID-1 o un disco."""
    d, w, sp = float(p['lado']), float(p['ancho_pista']), float(p['separacion'])
    forma = FORMAS.get(int(p.get('forma', 0)), 'cuadrada')
    alto = float(p.get('alto', d)) if forma == 'rectangular' else d
    redonda = forma in ('circular', 'octogonal')
    n = vueltas_que_caben(p['vueltas'], d, w, sp, alto if forma == 'rectangular' else None, redonda)
    if redonda:
        pts = _puntos_polar(d, w, sp, n, 8 if forma == 'octogonal' else None)
        union = 'mitre' if forma == 'octogonal' else 'round'
    else:
        pts = _puntos_espiral(d, alto, w, sp, n)
        union = 'mitre'
    espiral = LineString(pts).buffer(w/2, cap_style='flat', join_style=union)
    xi, yi = pts[-1]                                # extremo interior
    x0, y0 = pts[0]                                 # extremo exterior (terminal A)
    x_term = -d/2 - 2.0 - w/2
    pad = max(1.6, 2*w)
    # retorno por B.Cu: del centro hacia la izquierda, por debajo de todas las vueltas, hasta fuera
    w_ret = max(w, 1.2)                             # más ancha que la vía (0,8 mm) para que el relleno de KiCad la una sin alivio térmico
    retorno = unary_union([LineString([(xi, yi), (x_term, yi)]).buffer(w_ret/2, cap_style='flat', join_style='mitre'),
                           Point(xi, yi).buffer(w_ret/2 + 0.2, 16)])
    pad_a = g.rectangulo(x_term - pad/2, y0 - pad/2, x_term + pad/2, y0 + pad/2)
    pad_b = g.rectangulo(x_term - pad/2, yi - pad/2, x_term + pad/2, yi + pad/2)
    enlace_a = LineString([(x0, y0), (x_term, y0)]).buffer(w/2, cap_style='flat', join_style='mitre')
    sup = unary_union([espiral, pad_a, pad_b, enlace_a])
    inf = unary_union([retorno, pad_b])
    vias = [(xi, yi), (x_term, yi)]
    margen = max(float(p.get('margen', 3.0)), 2.0)
    contorno = _contorno_bobina(p, unary_union([sup, inf]), margen)
    interior = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    an = analizar_bobina(n, d, w, sp, float(p.get('f_Hz', 13.56e6)), s.er, s.h, forma, float(p['condensador_pF']) or None, alto_mm=alto if forma == 'rectangular' else None)
    info = {'inductancia_uH': round(an['L_uH'], 3), 'resistencia_ohm': round(an['R_ohm'], 3), 'capacidad_parasita_pF': round(an['Cp_pF'], 2),
            'condensador_ideal_pF': round(an['C_ideal_pF'], 1), 'condensador_montado_pF': round(an['C_montado_pF'], 1),
            'f_resonancia_MHz': round(an['f_res_MHz'], 3), 'f_autorresonancia_MHz': round(an['f_autorresonancia_MHz'], 1),
            'Q': round(an['Q'], 1), 'ancho_banda_kHz': round(an['ancho_banda_kHz'], 1) if an['ancho_banda_kHz'] else None,
            'alcance_mm': round(an['alcance_mm'], 1), 'largo_pista_mm': round(an['largo_pista_mm'], 1), 'vueltas_reales': n,
            'pista_minima_mm': round(w, 3), 'hueco_minimo_mm': round(sp, 3), 'numero_vias': len(vias),
            'terminales_mm': [(round(x_term, 2), round(y0, 2)), (round(x_term, 2), round(yi, 2))],
            'sin_simulacion': tr('es una bobina de campo cercano (13,56 MHz, λ ≈ 22 m): se calcula, no se simula con openEMS'),
            'avisos': list(an['avisos'])}
    if n < int(p['vueltas']):
        info['avisos'].append(tr('Con ese lado solo caben {0} vueltas (pediste {1}): sube el lado o baja el ancho de pista y el hueco.', n, int(p['vueltas'])))
    if not interior.buffer(1e-6).contains(unary_union([sup, inf])):
        info['avisos'].append(tr('La bobina no cabe en la placa elegida: el cobre se recorta en el borde. Elige una placa mayor o una bobina más pequeña.'))
    info.update(_info_placa(contorno))
    return Antena(tipo='bobina_nfc', parametros=dict(p), capas={'F.Cu': sup.intersection(interior), 'B.Cu': inf.intersection(interior)}, ajuste=ajuste.vacio(),
                  radiador=espiral, contorno=contorno, zona_libre=None,
                  # sin conector: el «puerto» solo da al exportador un punto sobre el cobre de B.Cu (la tira de retorno) donde poner el pad de masa
                  puerto={'borde': (x_term, yi), 'direccion': (0, 1), 'alimentacion': (x_term, 2*yi), 'ancho_linea': w, 'conector': conector.SIN},
                  vias=vias, info=info)


def _info_placa(contorno):
    x0, y0, x1, y1 = contorno.bounds
    return {'placa_mm': [round(x1 - x0, 2), round(y1 - y0, 2)], 'area_placa_cm2': round(contorno.area/100, 2), 'f_sin_cortar_MHz': None, 'ajuste': None}


def estimar_f_bobina(p, er, h=1.6):
    """Frecuencia de resonancia (Hz) de la bobina con el condensador montado (`condensador_pF`; 0 = solo la capacidad parásita)."""
    d, w, sp = float(p['lado']), float(p['ancho_pista']), float(p['separacion'])
    forma = FORMAS.get(int(p.get('forma', 0)), 'cuadrada')
    alto = float(p.get('alto', d)) if forma == 'rectangular' else None
    n = vueltas_que_caben(p['vueltas'], d, w, sp, alto, forma in ('circular', 'octogonal'))
    try:
        L = _inductancia_forma(n, d, w, sp, forma, alto)
    except ValueError:
        return 1e6
    return resonancia_Hz(L, float(p['condensador_pF']) + capacidad_parasita_pF(n, d, w, sp, er, h, forma, alto))


# ------------------------------------------------------------------ etiqueta UHF
EIRP_UE_W = 3.28            # 2 W de PRA (ETSI EN 302 208, 865,6–867,6 MHz)
EIRP_EEUU_W = 4.0           # 4 W de PIRE (FCC 15.247, 902–928 MHz)


def impedancia_chip(f_Hz, r_ohm, c_pF):
    """Impedancia del chip como R en serie con C: Zc = R − j/(ω C)."""
    return complex(r_ohm, -1/(2*math.pi*f_Hz*c_pF*1e-12))


def tau(z_antena, z_chip):
    """Coeficiente de transferencia de potencia (0–1) entre la antena y el chip (adaptación conjugada = 1)."""
    z_antena, z_chip = np.asarray(z_antena, complex), complex(z_chip)
    return 4*z_chip.real*z_antena.real/np.abs(z_chip + z_antena)**2


def alcance_friis_m(f_Hz, tau_v, ganancia_dBi, p_umbral_dBm, eirp_W=EIRP_UE_W, g_extra_dB=0.0):
    """Alcance de lectura (m) por Friis: r = λ/(4π) √(EIRP · G · τ / P_umbral). `g_extra_dB` es la pérdida o ganancia por polarización o entorno."""
    lam = C0/np.asarray(f_Hz, float)
    gl = 10**((ganancia_dBi + g_extra_dB)/10)
    p_um = 1e-3*10**(p_umbral_dBm/10)
    return lam/(4*math.pi)*np.sqrt(eirp_W*gl*np.maximum(tau_v, 0)/p_um)


def ganancia_realizada_dBi(ganancia_dBi, tau_v):
    return ganancia_dBi + 10*math.log10(max(float(tau_v), 1e-9))


def estimar_f_etiqueta(p, eps):
    """f (Hz) aproximada de la etiqueta: cada brazo (con sus meandros) es ~λ/4 del medio efectivo; sin calibrar."""
    return C0/(4*largo_brazo_etiqueta(p)*1e-3*math.sqrt(eps))


def largo_brazo_etiqueta(p):
    """Longitud de cada brazo (mm) por su eje: tramo del bucle + meandros + el tramo recto sobrante."""
    n_per = max(int(p['largo_brazo']/p['paso']), 0)
    return p['largo_bucle']/2 + p['alto_bucle'] + n_per*(p['paso'] + 4*p['amplitud']) + (p['largo_brazo'] - n_per*p['paso'])


def generar_etiqueta(p, s, eps):
    """Dipolo con meandros y bucle de adaptación (T-match en lazo). El chip va en el hueco del centro; el puerto de la simulación es un hueco de 50 Ω ahí:
    la impedancia que sale es la de la antena y τ se calcula contra la del chip (`impedancia_chip`)."""
    w, hueco = float(p['ancho_pista']), float(p['hueco_chip'])
    b, hb = float(p['largo_bucle']), float(p['alto_bucle'])
    A, P, La = float(p['amplitud']), float(p['paso']), float(p['largo_brazo'])
    if b/2 < hueco/2 + w:
        raise ValueError(tr('El bucle ({0:.1f} mm) no cabe alrededor del hueco del chip ({1:.1f} mm)', b, hueco))
    n_per = max(int(La/P), 0)

    def brazo(signo):
        x, y = signo*b/2, hb
        pts = [(x, y)]
        for _ in range(n_per):
            for dx, dy in ((P/4, 0), (0, A), (P/4, 0), (0, -2*A), (P/4, 0), (0, A), (P/4, 0)):
                x, y = x + signo*dx, y + dy
                pts.append((x, y))
        resto = La - n_per*P
        if resto > 1e-6:
            pts.append((x + signo*resto, hb))
        return pts

    # bucle: del pad izquierdo del chip, abajo hasta ... en realidad hacia arriba, por encima del chip, y vuelta al pad derecho
    xi, xd = -hueco/2, hueco/2
    bucle = [(xi, 0), (-b/2, 0), (-b/2, hb), (b/2, hb), (b/2, 0), (xd, 0)]
    piezas = [LineString(bucle).buffer(w/2, cap_style='flat', join_style='mitre'),
              LineString(brazo(-1)).buffer(w/2, cap_style='flat', join_style='mitre'),
              LineString(brazo(1)).buffer(w/2, cap_style='flat', join_style='mitre')]
    # pads del chip (el hueco entre ellos es donde va el puerto)
    pad = max(w, 0.8)
    piezas += [g.rectangulo(xi - pad, -pad/2, xi, pad/2), g.rectangulo(xd, -pad/2, xd + pad, pad/2)]
    cobre = unary_union(piezas)
    margen = max(float(p.get('margen', 2.0)), 1.0)
    contorno = g.contorno_placa([cobre.buffer(margen)], int(p.get('contorno', 0)))
    cobre = cobre.intersection(contorno.buffer(-BORDE_COBRE, join_style='mitre'))
    f_est = estimar_f_etiqueta(p, eps)
    avisos = []
    if A*4 > La:
        avisos.append(tr('Los meandros son muy altos respecto al brazo: la etiqueta se vuelve más una bobina que un dipolo.'))
    info = {'largo_brazo_electrico_mm': round(largo_brazo_etiqueta(p), 1), 'pista_minima_mm': round(w, 3), 'hueco_minimo_mm': round(min(w, P/4 - w/2 if P/4 > w else w), 3),
            'numero_vias': 0, 'f_estimada_MHz': round(f_est/1e6), 'avisos': avisos}
    info.update(_info_placa(contorno))
    return Antena(tipo='etiqueta_uhf', parametros=dict(p), capas={'F.Cu': cobre, 'B.Cu': Polygon()}, ajuste=ajuste.vacio(), radiador=cobre, contorno=contorno,
                  zona_libre=contorno, puerto={'tipo': 'coaxial', 'borde': (0.0, 0.0), 'direccion': (1, 0), 'alimentacion': (xd, 0.0), 'ancho_linea': pad,
                                               'puntos': ((xi, 0.0), (xd, 0.0)), 'pads': ((xi, 0.0), (xd, 0.0))},
                  info=info)
