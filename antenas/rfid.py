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


def vueltas_que_caben(n, d_ext_mm, ancho_mm, sep_mm):
    """Vueltas que caben de verdad: como mucho 
, dejando un hueco central de al menos una pista."""
    q = ancho_mm + sep_mm
    return max(1, min(int(n), int((d_ext_mm + 2*sep_mm)/(2*q) - 0.5)))


def largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma='cuadrada'):
    """Longitud de la pista (mm), por el eje de cada vuelta."""
    q = ancho_mm + sep_mm
    total = 0.0
    for i in range(n):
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


def capacidad_parasita_pF(n, d_ext_mm, ancho_mm, sep_mm, er, h_mm, forma='cuadrada'):
    """Capacidad parásita orientativa (pF): entre vueltas (flancos de las pistas) y del cruce de la vía de retorno. Sin calibrar: dentro de ×2."""
    if n < 2:
        return 0.0
    l_vuelta = largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma)/n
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


def analizar_bobina(n, d_ext_mm, ancho_mm, sep_mm, f_Hz, er=4.5, h_mm=1.6, forma='cuadrada', c_pF=None, corriente_A=0.2):
    """Todo lo calculable de una bobina plana: L, R, C parásita, condensador de sintonía (E24), Q, ancho de banda y alcance de lectura.
    `c_pF` es el condensador montado (None = el E24 que resuena con la bobina)."""
    L = inductancia_espiral(n, d_ext_mm, ancho_mm, sep_mm, forma)
    l = largo_pista_mm(n, d_ext_mm, ancho_mm, sep_mm, forma)
    R = resistencia(l, ancho_mm, f_Hz)
    Cp = capacidad_parasita_pF(n, d_ext_mm, ancho_mm, sep_mm, er, h_mm, forma)
    c_ideal = condensador_sintonia_pF(L, f_Hz, Cp)
    if c_pF is None:
        c_pF = e24_cercano(c_ideal) if c_ideal > 0 else 0.0
    f_res = resonancia_Hz(L, c_pF + Cp)
    f_prop = resonancia_Hz(L, Cp)
    Q = 2*math.pi*f_Hz*L/R if R > 0 else float('inf')
    d_medio = d_ext_mm - n*(ancho_mm + sep_mm)           # lado (o diámetro) medio de la espiral
    radio = d_medio/math.sqrt(math.pi) if forma != 'circular' else d_medio/2      # radio de la espira circular de la misma área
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


# ------------------------------------------------------------------ geometría de la bobina plana cuadrada
def _puntos_espiral(d_ext, ancho, sep, n):
    """Eje de la espiral cuadrada (de fuera hacia dentro, en el sentido horario visto desde arriba)."""
    q = ancho + sep
    a = (d_ext - ancho)/2
    pts = []
    for i in range(n):
        t = i*q
        pts += [(-a + t, -a + t), (a - t, -a + t), (a - t, a - t), (-a + t, a - t)]
        if i < n - 1:
            pts.append((-a + t, -a + t + q))
    # la última vuelta se queda en el tercer vértice: quitar el cuarto para no pisar la pista siguiente
    return pts[:-1] if n >= 1 else pts


def generar_bobina(p, s, eps):
    """Bobina plana cuadrada en F.Cu con el retorno del centro por B.Cu (dos vías); los dos terminales quedan en el borde, listos para el condensador y el chip."""
    d, w, sp = float(p['lado']), float(p['ancho_pista']), float(p['separacion'])
    n = vueltas_que_caben(p['vueltas'], d, w, sp)
    pts = _puntos_espiral(d, w, sp, n)
    espiral = LineString(pts).buffer(w/2, cap_style='flat', join_style='mitre')
    xi, yi = pts[-1]                                # extremo interior
    x0, y0 = pts[0]                                 # extremo exterior (terminal A, esquina inferior izquierda)
    x_term = -d/2 - 2.0 - w/2
    pad = max(1.6, 2*w)
    # retorno por B.Cu: del centro hacia la izquierda, por debajo de todas las vueltas, hasta fuera
    w_ret = max(w, 1.2)                             # más ancha que la vía (0,8 mm) para que el relleno de KiCad la una sin alivio térmico
    retorno = unary_union([LineString([(xi, yi), (x_term, yi)]).buffer(w_ret/2, cap_style='flat', join_style='mitre'),
                           Point(xi, yi).buffer(w_ret/2 + 0.2, 16)])
    pad_a = g.rectangulo(x_term - pad/2 - 0.0, y0 - pad/2, x_term + pad/2, y0 + pad/2)
    pad_b = g.rectangulo(x_term - pad/2, yi - pad/2, x_term + pad/2, yi + pad/2)
    enlace_a = LineString([(x0, y0), (x_term, y0)]).buffer(w/2, cap_style='flat', join_style='mitre')
    sup = unary_union([espiral, pad_a, pad_b, enlace_a])
    inf = unary_union([retorno, pad_b])
    # el retorno en F.Cu no puede cruzar al terminal A: sale a la izquierda por el eje y0 (fuera de la espiral), mientras B pasa por B.Cu
    vias = [(xi, yi), (x_term, yi)]
    contorno = g.contorno_placa([sup.buffer(max(p.get('margen', 3.0), 2.0)), inf.buffer(2.0)], int(p.get('contorno', 0)))
    interior = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    an = analizar_bobina(n, d, w, sp, float(p.get('f_Hz', 13.56e6)), s.er, s.h, 'cuadrada', float(p['condensador_pF']) or None)
    info = {'inductancia_uH': round(an['L_uH'], 3), 'resistencia_ohm': round(an['R_ohm'], 3), 'capacidad_parasita_pF': round(an['Cp_pF'], 2),
            'condensador_ideal_pF': round(an['C_ideal_pF'], 1), 'condensador_montado_pF': round(an['C_montado_pF'], 1),
            'f_resonancia_MHz': round(an['f_res_MHz'], 3), 'f_autorresonancia_MHz': round(an['f_autorresonancia_MHz'], 1),
            'Q': round(an['Q'], 1), 'ancho_banda_kHz': round(an['ancho_banda_kHz'], 1) if an['ancho_banda_kHz'] else None,
            'alcance_mm': round(an['alcance_mm'], 1), 'largo_pista_mm': round(an['largo_pista_mm'], 1),
            'pista_minima_mm': round(w, 3), 'hueco_minimo_mm': round(sp, 3), 'numero_vias': len(vias),
            'terminales_mm': [(round(x_term, 2), round(y0, 2)), (round(x_term, 2), round(yi, 2))],
            'sin_simulacion': tr('es una bobina de campo cercano (13,56 MHz, λ ≈ 22 m): se calcula, no se simula con openEMS'),
            'avisos': list(an['avisos'])}
    if n < int(p['vueltas']):
        info['avisos'].append(tr('Con ese lado solo caben {0} vueltas (pediste {1}): sube el lado o baja el ancho de pista y el hueco.', n, int(p['vueltas'])))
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
    n = vueltas_que_caben(p['vueltas'], d, w, sp)
    try:
        L = inductancia_espiral(n, d, w, sp)
    except ValueError:
        return 1e6
    return resonancia_Hz(L, float(p['condensador_pF']) + capacidad_parasita_pF(n, d, w, sp, er, h))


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
    lam = C0/f_Hz
    gl = 10**((ganancia_dBi + g_extra_dB)/10)
    p_um = 1e-3*10**(p_umbral_dBm/10)
    return lam/(4*math.pi)*math.sqrt(eirp_W*gl*np.maximum(tau_v, 0)/p_um)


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
