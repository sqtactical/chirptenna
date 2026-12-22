"""Catálogo de antenas y dimensionado orientativo.

Cada tipo define sus parámetros (con valores por defecto y límites), un parámetro de
escala que se ajusta para llevar la resonancia a la frecuencia objetivo, una
estimación analítica de la frecuencia y la función que genera la geometría.

Las estimaciones de los monopolos están calibradas con el monopolo recto simulado en
la Fase 0 (FR4 εr 4,4, 1,6 mm, masa 40×40 mm: tira de 23,63 mm → 2,463 GHz) y
modelan cada forma con una "longitud eléctrica equivalente". Son orientativas
(±20 %): el ajuste fino se hace simulando (Fase 2). El parche rectangular usa el
modelo de línea de transmisión (±3–5 %).

Encima de las fórmulas va una calibración con las simulaciones (calibracion_estimaciones.json, que
genera herramientas/calibrar_estimaciones.py): un factor f_simulada/f_fórmula por tipo, interpolado
en frecuencia entre las bandas con datos. Sirve para que el ajuste por simulación empiece cerca.
"""
import os
import json
import math
from dataclasses import dataclass, field, replace

import numpy as np
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union

from . import geometria as g
from . import directivas
from . import ancho_banda
from . import jpole
from . import bibanda
from . import bucle
from . import dipolos
from . import tridimensional
from . import arrays_fase, parches_directos, planares
from . import ajuste
from . import conector
from . import integracion
from .tipos_base import Parametro
from .materiales import SUSTRATOS, SUSTRATO_POR_DEFECTO, sustrato_por_nombre, ancho_microstrip, eps_eff_microstrip, lambda0_mm, C0
from .modelo import Antena
from .i18n import tr

BORDE_COBRE = 0.5            # retranqueo del cobre respecto al borde de la placa [mm]

# Calibración de la Fase 0: sqrt(εeff) efectiva de un monopolo impreso = 1,2876 con εr 4,4
_Q_MONOPOLO = (1.2876**2 - 1)/(4.4 - 1)


def eps_eff_monopolo(er):
    return 1 + _Q_MONOPOLO*(er - 1)


@dataclass
class TipoAntena:
    clave: str
    nombre: str
    descripcion: str
    familia: str                      # 'monopolo' o 'parche'
    parametros: list
    escala: str                       # parámetro que se ajusta a la frecuencia
    bandas: list = field(default_factory=lambda: [868e6, 2.4e9])
    escala_conjunta: tuple = ()       # otros parámetros que se escalan en proporción
    precision: str = '±20 % (orientativa; ajustar simulando)'

    def defectos(self):
        return {p.nombre: p.defecto for p in self.parametros}


# ------------------------------------------------------------------ monopolos
# Plano de masa de los monopolos. La masa es la otra mitad de la antena: si es más corta que
# λ/4 efectivo la resonancia sube y el radiador tiene que alargarse (modelo de dipolo
# asimétrico: radiador + masa ≈ λ/2 efectivo).
MODOS_MASA = {0: 'Manual', 1: 'Automática λ/4 (recomendada)', 2: 'Automática compacta (λ/8)',
              3: 'Automática mínima (solo cabe el conector)'}
FRACCION_MASA = {1: 1.0, 2: 0.5}
# Vivaldi antipodal: dos perfiles simulados a 2441,75 MHz en FR4 de 1,6 mm (GPU, 23-11; `salidas/_barridos/VIV_ganancia*_24GHz`):
#   banda ancha  (boca 90, aleta 60, tasa 3, separación 0,15): S11 −28,8 dB, banda −10 dB 1483–2795 MHz, 3,85 dBi, η 89 %
#   alta ganancia (boca 130, aleta 60, tasa 4, separación 0,35): S11 −12,9 dB, banda 2214–2564 MHz, 6,1 dBi, η 88 %
# En otras bandas las medidas de longitud se escalan con λ (sin simular). Con 0 («Manual») `dimensionar` no las toca.
PERFILES_VIVALDI_TEXTO = {0: 'Manual', 1: 'Banda ancha (~4 dBi, más de 1 GHz de banda)', 2: 'Alta ganancia (~6 dBi, boca de ~1 λ, menos banda)'}
PERFILES_VIVALDI = {1: {'ancho_apertura': 90.0, 'largo_aleta': 60.0, 'tasa': 3.0, 'abertura_interior': 0.15},
                    2: {'ancho_apertura': 130.0, 'largo_aleta': 60.0, 'tasa': 4.0, 'abertura_interior': 0.35}}
LONGITUDES_VIVALDI = ('ancho_apertura', 'largo_aleta')
PARAMS_PERFIL_VIVALDI = tuple(PERFILES_VIVALDI[1])
PARAMS_MASA = [
    Parametro('masa', 'Plano de masa', 1, 0, 3, 1, True, opciones=MODOS_MASA,
              ayuda='Automática: largo según λ/4 (o fracción) y ancho ajustado al radiador'),
    Parametro('ancho_placa', 'Ancho de la placa / plano de masa [mm]', 40, 10, 400, 1),
    Parametro('largo_masa', 'Largo del plano de masa [mm]', 40, 10, 400, 1),
]
PARAMS_SOLO_MANUAL = {'ancho_placa', 'largo_masa', 'margen_masa'}
# Alimentación de los parches: por el borde con transformador λ/4 o por muesca hasta el punto de 50 Ω
PARAMS_MUESCA = [
    Parametro('alimentacion', 'Alimentación', 0, 0, 1, 1, True,
              opciones={0: 'Por el borde, con transformador λ/4', 1: 'Por ranura (inset) hasta el punto de 50 Ω'},
              ayuda='La ranura ahorra la cola del transformador (~λg/4 bajo el parche)'),
    Parametro('muesca', 'Profundidad de la ranura desde el borde del parche [mm] (0 = estimada)', 0, 0, 100, 0.1),
    Parametro('hueco_muesca', 'Hueco a cada lado de la línea en la ranura [mm]', 1.0, 0.3, 5, 0.1),
]

# Recortes para aligerar (Yagi y panel): ventanas sin FR4 donde no hay cobre
PARAMS_ALIGERADO = [
    Parametro('aligerado', 'Recortes para aligerar', 0, 0, 1, 1, True,
              opciones={0: 'No', 1: 'Sí: ventanas sin FR4 entre el borde y el centro'},
              ayuda='Menos peso y algo menos de pérdidas; quitar FR4 sube un poco la frecuencia: vuelve a simular'),
    Parametro('margen_aligerado', 'Distancia de las ventanas al cobre [mm]', 2.0, 1.0, 20, 0.5),
    Parametro('nervio', 'Ancho del marco y de los nervios [mm]', 3.0, 1.5, 20, 0.5,
              ayuda='Marco del borde, nervio central y nervios que parten las ventanas largas'),
]
PARAMS_SOLO_ALIGERADO = {'margen_aligerado', 'nervio'}

# Comunes a todos los tipos: forma de la placa de prueba
PARAMS_CONTORNO = [
    Parametro('contorno', 'Contorno de la placa', 1, 0, 1, 1, True,
              opciones={0: 'Rectangular', 1: 'Ajustado a la antena'},
              ayuda='Ajustado: sigue la forma de la antena (envolvente con esquinas redondeadas)'),
    Parametro('margen_borde', 'Margen del cobre al borde [mm]', 2.0, 1.0, 20, 0.5),
]
PARAM_CONECTOR = Parametro('conector', 'Conector', conector.SMA, 0, 3, 1, True, opciones=conector.NOMBRES,
                           ayuda='IPEX: encima de la placa a 3 mm del borde; la masa mínima de los monopolos '
                                 'baja de 12 a 7 mm y el ancho mínimo de 16 a 8 mm. Coaxial soldado: sin conector, '
                                 'con un pad para el vivo en la línea y otro para la malla, unido a la masa. Pad de RF: sin conector, '
                                 'un pad en el extremo de la línea de 50 Ω con dos vías de masa al lado, para llegar a él con la línea de tu producto')


def largo_masa_monopolo(p, le, clave=None):
    """Largo del plano de masa [mm] según el modo. le: longitud equivalente del radiador.

    Con masa = fracción·λeff/4 y radiador + masa = λeff/2  ->  masa = fracción·le/(2 − fracción).
    Con la antena integrada en una placa (`clave` en `integracion.TIPOS`) es lo que queda de placa bajo la zona de antena.
    """
    if clave is not None and integracion.activa(p, clave):
        arriba = _radiador_monopolo(clave, p)[0].bounds[3]
        return max(integracion.largo_masa(p, arriba), 1.0)
    modo = int(p.get('masa', 0))
    # con red en π la línea de 50 Ω necesita sitio para los tres componentes además del SMA
    minimo = (MASA_RED_PI if ajuste.activo(p) and int(p.get('red_pi', 0)) == 1
              else conector.MASA_MINIMA[conector.tipo(p)])
    if modo == 0:
        return max(p['largo_masa'], minimo) if minimo == MASA_RED_PI else p['largo_masa']
    if modo == 3:
        return minimo
    k = FRACCION_MASA[modo]
    return max(minimo, k*le/(2 - k))


MASA_RED_PI = 14.0
K_EQ_PUNTA = {'monopolo_flecha': 0.5, 'monopolo_recto': 1.0, 'monopolo_koch': 1.0, 'monopolo_meandro': 0.6, 'monopolo_hilbert': 0.5}


def _radiador_monopolo(clave, p):
    """Radiador con la alimentación en (0,0), creciendo hacia +y.

    Devuelve (geometría, longitud de la pista, polilínea o None si no es una pista).
    """
    w = p.get('ancho_pista', 1.0)
    if clave in ('ifa', 'pifa'):
        # F invertida: toma de alimentación en (0,0), brazo horizontal a la altura h y cortocircuito a masa
        L, h, d, wf = p['largo_brazo'], p['altura'], p['separacion_toma'], min(p['ancho_pista'], 2.0)
        wc, sd = p['ancho_corto'], PROFUNDIDAD_CORTO
        geo = unary_union([g.rectangulo(-d - wc/2, h - w/2, L - d, h + w/2),
                           g.rectangulo(-wf/2, 0, wf/2, h + w/2),
                           g.rectangulo(-d - wc/2, -sd, -d + wc/2, h + w/2)])
        return geo, geo.area/w, None
    if clave == 'ila':
        # L invertida: tramo vertical desde la alimentación hasta la altura h y brazo horizontal, sin cortocircuito a masa
        L, h, wf = p['largo_brazo'], p['altura'], min(p['ancho_pista'], 2.0)
        geo = unary_union([g.rectangulo(-wf/2, 0, wf/2, h + w/2), g.rectangulo(-wf/2, h - w/2, L, h + w/2)])
        return geo, geo.area/w, None
    if clave == 'mifa':
        # F invertida con el brazo en meandro: la toma en (0,0), el cortocircuito a `separacion_toma` a la izquierda y, a partir de la toma, un
        # zigzag de largo desplegado `largo_brazo` (tramos verticales de `amplitud` cada `paso`)
        L, h, d, wf = p['largo_brazo'], p['altura'], p['separacion_toma'], min(p['ancho_pista'], 2.0)
        wc, sd, A, paso = p['ancho_corto'], PROFUNDIDAD_CORTO, p['amplitud'], p['paso']
        pts = [(-d, h), (0.0, h)]
        resto, x, arriba = L - d, 0.0, True
        for _ in range(400):
            if resto <= 1e-6:
                break
            tramo = min(A, resto)
            pts.append((x, h + (tramo if arriba else 0.0)))
            resto -= tramo
            arriba = not arriba
            if resto <= 1e-6:
                break
            tramo = min(paso, resto)
            x += tramo
            pts.append((x, pts[-1][1]))
            resto -= tramo
        geo = unary_union([g.engordar(pts, w), g.rectangulo(-wf/2, 0, wf/2, h + w/2),
                           g.rectangulo(-d - wc/2, -sd, -d + wc/2, h + w/2)])
        return geo, geo.area/w, None
    if clave == 'monopolo_bibanda':
        # dos tiras λ/4 (la larga para la banda baja y la corta para la alta) unidas por una barra en la alimentación
        L1, razon, sep = p['alto'], p['razon_bandas'], p['separacion']
        xl, xc = -(sep + w)/2, (sep + w)/2
        geo = unary_union([g.rectangulo(xl - w/2, 0, xc + w/2, w), g.rectangulo(xl - w/2, 0, xl + w/2, L1),
                           g.rectangulo(xc - w/2, 0, xc + w/2, L1/razon), g.rectangulo(-w/2, 0, w/2, w)])
        return geo, geo.area/w, None
    if clave in ('monopolo_recto', 'dipolo_sleeve'):
        pts = np.array([(0, 0), (0, p['alto'])], float)
        return g.engordar(pts, w), p['alto'], pts
    if clave == 'monopolo_meandro':
        n, a, h, t = int(p['vueltas']), p['ancho_meandro'], p['alto'], p['tramo_inicial']
        # sube el tramo inicial desde la alimentación, va al lado izquierdo y hace el meandro centrado
        pts = [(0.0, 0.0), (0.0, t)] + [tuple(q) for q in g.meandro(n, a, h - t) + [-a/2, t]]
        limpio = [pts[0]]
        for q in pts[1:]:
            if np.hypot(q[0] - limpio[-1][0], q[1] - limpio[-1][1]) > 1e-9:
                limpio.append(q)
        return g.engordar(limpio, w), g.longitud(limpio), np.array(limpio)
    if clave == 'monopolo_koch':
        pts = g.koch(int(p['iteracion']), (0, 0), (0, p['alto']), p['angulo'])
        return g.engordar(pts, w), g.longitud(pts), pts
    if clave == 'monopolo_flecha':
        pts = g.flecha_sierpinski(int(p['iteracion']), p['alto'])
        return g.engordar(pts, w), g.longitud(pts), pts
    if clave == 'monopolo_hilbert':
        s, d = p['lado'], p['separacion']
        pts = g.hilbert(int(p['orden']))*s + [0, d]
        pts = np.vstack([[0, 0], pts])
        return g.engordar(pts, w), g.longitud(pts), pts
    if clave == 'monopolo_sierpinski':
        h = p['alto']
        base = 2*h*math.tan(math.radians(p['apertura'])/2)
        tri = g.sierpinski(int(p['iteracion']), base, h, p.get('cuello', 1.0))
        return tri, h, None
    raise KeyError(clave)


PROFUNDIDAD_CORTO = 2.0      # el cortocircuito de la F invertida entra tanto en la zona de masa [mm]


def _longitud_equivalente(clave, p):
    if clave in ('ifa', 'pifa', 'ila', 'mifa'):
        return p['largo_brazo'] + p['altura']
    if clave in ('monopolo_recto', 'dipolo_sleeve', 'monopolo_bibanda'):
        return p['alto']
    if clave == 'monopolo_meandro':
        _, l_total, _ = _radiador_monopolo(clave, p)
        return p['alto'] + 0.5*(l_total - p['alto'])
    if clave == 'monopolo_koch':
        return p['alto']*(1 + 0.35*((4/3)**int(p['iteracion']) - 1))
    if clave == 'monopolo_flecha':
        return p['alto']*(1 + 0.35*(1.5**int(p['iteracion']) - 1))
    if clave == 'monopolo_hilbert':
        n = int(p['orden'])
        return p['separacion'] + 0.45*p['lado']*(2**n + 1)
    if clave == 'monopolo_sierpinski':
        return 1.25*p['alto']
    raise KeyError(clave)


def _generar_monopolo(tipo, p, sustrato):
    rad, l_traza, pts = _radiador_monopolo(tipo.clave, p)
    w50 = ancho_microstrip(50, sustrato.er, sustrato.h_linea)
    le = _longitud_equivalente(tipo.clave, p)
    lg = largo_masa_monopolo(p, le, tipo.clave)
    integrada = integracion.activa(p, tipo.clave)
    if integrada and integracion.largo_masa(p, _radiador_monopolo(tipo.clave, p)[0].bounds[3]) < conector.MASA_MINIMA[conector.tipo(p)]:
        zona = integracion.placa(p)[1] - integracion.largo_masa(p, _radiador_monopolo(tipo.clave, p)[0].bounds[3])
        raise ValueError(tr('La zona de antena mide {0:.1f} mm de alto y bajo ella el conector necesita {1:.0f} mm de masa: '
                            'la placa tiene que medir al menos {2:.1f} mm de alto.',
                            zona, conector.MASA_MINIMA[conector.tipo(p)], zona + conector.MASA_MINIMA[conector.tipo(p)]))
    aj = ajuste.vacio()
    f_nom = _f_monopolo(tipo, p, sustrato)*k_sim(p)
    if ajuste.activo(p) and pts is not None:
        # sobrelargo/marcas/tramos en la punta del radiador (coordenadas locales)
        extra, a1, _ = ajuste.alargar_polilinea(pts, p.get('ancho_pista', 1.0), le, K_EQ_PUNTA[tipo.clave],
                                                 f_nom, p)
        if extra is not None:
            rad = unary_union([rad, extra])
        aj = ajuste.unir(aj, ajuste.mover(a1, 0, lg))
    minx, _, maxx, maxy = rad.bounds
    margen = p.get('margen_borde', 2.0)
    if integrada:
        pass                   # contorno, masa y zona libre salen de `integracion.geometria` (abajo)
    elif int(p.get('masa', 0)) == 0:
        # manual: masa centrada con el ancho pedido (o más, si el radiador no cabe)
        semi = max(p['ancho_placa']/2, max(abs(minx), abs(maxx)) + margen)
        gx0, gx1 = -semi, semi
    else:
        # automática: la masa cubre el radiador (aunque no esté centrado) y el conector
        a_min = conector.ANCHO_MINIMO[conector.tipo(p)]
        gx0 = min(minx - margen, -a_min/2)
        gx1 = max(maxx + margen, a_min/2)
    radiador = g.mover(rad, 0, lg)
    if integrada:
        # el conector solo necesita su propio ancho (la mitad del ancho mínimo de una placa de prueba, que lleva masa de sobra)
        semi = (w50/2 + conector.V_VIA_RF + 0.6 if conector.tipo(p) == conector.PAD_RF       # las vías de masa junto al pad
                else conector.ANCHO_MINIMO[conector.tipo(p)]/4)
        geo = integracion.geometria(p, radiador, lg, semi)
        contorno, masa, gx0, gx1, alto_placa = geo['contorno'], geo['masa'], geo['gx0'], geo['gx1'], geo['alto_placa']
        cx0, ancho = gx0, gx1 - gx0
    else:
        contorno = g.contorno_placa([g.rectangulo(gx0, 0, gx1, lg), radiador.buffer(margen)],
                                    int(p.get('contorno', 1)), recorte=(gx0 - 1e3, 0, gx1 + 1e3, 1e4))
        cx0, _, cx1, alto_placa = contorno.bounds
        ancho = cx1 - cx0
        masa = g.rectangulo(gx0, 0, gx1, lg).intersection(contorno.buffer(-BORDE_COBRE, join_style='mitre'))
    entra = 0.01
    if tipo.clave == 'monopolo_sierpinski':
        # el vértice inferior es un punto: la línea entra hasta donde el triángulo es tan ancho como ella
        entra = w50/2/math.tan(math.radians(p['apertura'])/2)
    alim = g.rectangulo(-w50/2, BORDE_COBRE, w50/2, lg + entra)
    zona_libre = geo['zona'] if integrada else g.rectangulo(cx0, lg, cx0 + ancho, alto_placa).intersection(contorno)
    # Si las vueltas de la pista se pisan, el área real queda por debajo de largo × ancho
    solape = None
    if tipo.clave != 'monopolo_sierpinski':
        esperada = l_traza*p.get('ancho_pista', 1.0)
        solape = max(0.0, 1 - rad.area/esperada) if esperada > 0 else 0.0
    # Huecos conocidos por construcción (para la malla de la simulación)
    huecos = {'monopolo_flecha': lambda: p['alto']/2**int(p['iteracion'])*math.sin(math.radians(60)) - p['ancho_pista'],
              'monopolo_hilbert': lambda: p['lado']/(2**int(p['orden']) - 1) - p['ancho_pista'],
              'mifa': lambda: p['paso'] - p['ancho_pista'],
              'monopolo_bibanda': lambda: p['separacion'],
              'monopolo_meandro': lambda: (p['alto'] - p['tramo_inicial'])/(2*int(p['vueltas'])) - p['ancho_pista']}
    hueco = huecos[tipo.clave]() if tipo.clave in huecos else None
    avisos = []
    if lg < 0.95*le:
        avisos.append(tr('Masa de {0:.0f} mm, el {1:.0f} % de λ/4: menos eficiencia y ancho de banda, y el cable pasa a formar parte de la antena (usar ferrita al medir).', lg, 100*lg/((le + lg)/2)))
    sup = unary_union([alim, radiador])
    if ajuste.activo(p) and int(p.get('red_pi', 0)) == 1:
        # red en π en la línea de 50 Ω, lo más cerca posible de la antena pero por encima del SMA
        y_c = 7.0 if conector.tipo(p) == conector.PAD_RF else max(8.6, lg - 4.6)      # con pad de RF, la red va junto al pad (sin SMA)
        aj = ajuste.unir(aj, ajuste.red_pi(0.0, y_c, w50, p, vertical=True, lado=1))
    if aj['cortes']:
        sup = sup.difference(unary_union(aj['cortes']))
    if aj['islas_masa']:
        sup = unary_union([sup] + aj['islas_masa'])
    return Antena(tipo=tipo.clave, parametros=dict(p), capas={'F.Cu': sup, 'B.Cu': masa}, ajuste=aj,
                  radiador=radiador, contorno=contorno, zona_libre=zona_libre,
                  puerto={'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, lg), 'ancho_linea': w50,
                          'largo_linea_mm': lg - BORDE_COBRE},
                  info={'longitud_traza_mm': round(l_traza, 2), 'ancho_linea_50ohm_mm': round(w50, 3),
                        'solape_pistas': None if solape is None else round(solape, 3),
                        'hueco_minimo_mm': None if hueco is None else round(max(hueco, 0.0), 3),
                        # con 4 capas la línea de 50 Ω (~0,4 mm) es la pista más fina y es corta: la malla tiene que verla (lección 25)
                        'pista_minima_mm': (lambda pm: round(min(pm, w50), 3) if sustrato.capas > 2 and pm else pm)(p.get('ancho_pista', p.get('cuello'))),
                        'placa_mm': [round(ancho, 2), round(alto_placa, 2)],
                        'masa_mm': [round(gx1 - gx0 - 2*BORDE_COBRE, 2), round(lg - BORDE_COBRE, 2)],
                        'area_placa_cm2': round(contorno.area/100, 2),
                        'radiador_mm': [round(maxx - minx, 2), round(maxy, 2)], 'avisos': avisos,
                        'f_sin_cortar_MHz': (round(f_nom/(1 + p.get('sobrelargo', 0)/100)/1e6, 1)
                                             if ajuste.activo(p) and int(p.get('marcas', 0)) == 1 else None),
                        'ajuste': aj['notas'] or None})


def k_sim(p):
    """Corrección de la estimación analítica que deja `simulacion.ajustar` (f simulada / estimada).
    Solo rotula las marcas de corte y la frecuencia sin cortar: la geometría no la usa."""
    return float(p.get('k_sim', 1.0))


def _f_monopolo(tipo, p, sustrato):
    """Radiador + masa como dipolo asimétrico: si la masa es ≥ λ/4 no influye; si no, la
    resonancia es la de un dipolo de largo radiador + masa."""
    le = _longitud_equivalente(tipo.clave, p)
    lg = largo_masa_monopolo(p, le, tipo.clave)
    cuarto = le if lg >= le else (le + lg)/2
    return C0/(4*cuarto*1e-3*math.sqrt(eps_eff_monopolo(sustrato.er)))


# ------------------------------------------------------------------ parches
def _parche_rectangular_dims(f, s):
    """Modelo de línea de transmisión (Balanis): ancho, largo, εeff y resistencia de borde."""
    lam = lambda0_mm(f)
    W = lam/2*math.sqrt(2/(s.er + 1))
    ee = (s.er + 1)/2 + (s.er - 1)/2/math.sqrt(1 + 12*s.h/W)
    dL = 0.412*s.h*(ee + 0.3)*(W/s.h + 0.264)/((ee - 0.258)*(W/s.h + 0.8))
    L = lam/(2*math.sqrt(ee)) - 2*dL
    k0 = 2*math.pi/lam
    G1 = W/(120*lam)*(1 - (k0*s.h)**2/24) if W < lam else W/(120*lam)
    R_borde = 1/(2*G1)
    return W, L, ee, dL, R_borde


def poligono_parche(minkowski, p):
    """Parche centrado en el origen (rectangular o con bordes de Minkowski)."""
    L, W = p['largo'], p['ancho']
    if minkowski and int(p.get('iteracion', 0)) > 0:
        esquinas = [(-W/2, -L/2), (W/2, -L/2), (W/2, L/2), (-W/2, L/2)]
        return g.isla_minkowski(esquinas, int(p['iteracion']), p['profundidad'])
    parche = g.rectangulo(-W/2, -L/2, W/2, L/2)
    if p.get('ranura_largo', 0) > 0:
        # ranura en U (más banda): base horizontal y dos brazos que suben hacia el borde radiante superior
        a, hs = p['ranura_ancho']*W, p.get('ranura_hueco', 1.0)
        y_b = L/2 - p['ranura_largo']*L
        y_t = L/2 - 0.1*L
        u = unary_union([g.rectangulo(-a/2 - hs/2, y_b - hs/2, a/2 + hs/2, y_b + hs/2),
                         g.rectangulo(-a/2 - hs/2, y_b, -a/2 + hs/2, y_t),
                         g.rectangulo(a/2 - hs/2, y_b, a/2 + hs/2, y_t)])
        parche = parche.difference(u)
    if p.get('parasito_hueco', 0) > 0:
        # parche parásito acoplado por el borde radiante superior (alternativa plana al apilado)
        Lp = p['parasito_factor']*L
        y0 = L/2 + p['parasito_hueco']
        parche = unary_union([parche, g.rectangulo(-W/2, y0, W/2, y0 + Lp)])
    if p.get('corte', 0) > 0:
        # polarización circular: dos esquinas opuestas cortadas (el modo se desdobla en dos a 90°)
        c = p['corte']*min(L, W)
        s = -1 if int(p.get('diagonal', 0)) == 1 else 1
        for sx, sy in ((s, 1), (-s, -1)):
            parche = parche.difference(Polygon([(sx*W/2, sy*L/2), (sx*(W/2 - c), sy*L/2), (sx*W/2, sy*(L/2 - c))]))
    return parche


def _generar_parche(tipo, p, sustrato):
    s = sustrato
    w50 = ancho_microstrip(50, s.er, s.h)
    L, W = p['largo'], p['ancho']
    # Contorno del parche (centrado en el origen), y alimentación por el centro del borde inferior
    parche = poligono_parche(tipo.clave == 'parche_minkowski', p)
    # Transformador λ/4 desde 50 Ω hasta la resistencia de borde estimada
    f_est = _f_parche(tipo, p, s)
    _, _, _, _, R_borde = _parche_rectangular_dims(f_est, s)
    if tipo.clave == 'parche_minkowski':
        R_borde *= p.get('factor_r_borde', 1.0)
    y_borde = parche.bounds[1]
    # en el Minkowski el borde inferior tiene entrantes; se alimenta en el punto más bajo del eje
    eje = LineString([(0, -L), (0, 0)]).intersection(parche)
    y_entrada = eje.bounds[1] if not eje.is_empty else y_borde
    con_muesca = int(p.get('alimentacion', 0)) == 1
    if con_muesca:
        # Muesca (inset): R(d) = R_borde·cos²(π·d/L) desde el borde; la línea de 50 Ω entra hasta R = 50 Ω.
        # En el Minkowski la estimación es orientativa: `simulacion.ajustar` afina la profundidad.
        d_est = L/math.pi*math.acos(math.sqrt(min(50/R_borde, 1.0)))
        d_m = p.get('muesca', 0) or d_est
        d_m = min(d_m, 0.45*L)
        hm = p.get('hueco_muesca', 1.0)
        zt, wt, lt = 50.0, w50, 0.0
    else:
        zt = math.sqrt(50*R_borde)
        wt = ancho_microstrip(zt, s.er, s.h)
        lt = lambda0_mm(f_est)/4/math.sqrt(eps_eff_microstrip(s.er, s.h, wt))
    margen = 6*s.h if int(p.get('masa', 0)) == 1 else max(6*s.h, p['margen_masa'])
    # con ranura la línea solo cruza el margen de masa hasta el SMA (lo que se quería ahorrar)
    l50 = (y_entrada - y_borde) + margen if con_muesca else p['largo_alimentacion']
    con_pi = ajuste.activo(p) and int(p.get('red_pi', 0)) == 1
    if con_pi:
        l50 = max(l50, MASA_RED_PI)                 # sitio para la red en π junto al SMA
    if conector.tipo(p) == conector.IPEX:
        l50 = max(l50, conector.largo_ocupado() + 1.0)   # el IPEX ocupa el arranque de la línea
    y0 = y_entrada - lt - l50
    if con_muesca:
        # la línea sube por la muesca hasta el fondo (punto de 50 Ω), donde se une al parche. La
        # profundidad se mide desde el borde radiante (el más bajo del parche), no desde la entrada: en
        # el Minkowski de iteración 3 la entrante central ya mete la entrada ~L/6 y, sumándola, la línea
        # llegaba casi al centro (R ≈ 0: la simulación dio 1,7 Ω y −15 dBi)
        y_alim = max(y_borde + d_m, y_entrada + 1.0)
        trafo = g.rectangulo(-w50/2, y_entrada - 0.01, w50/2, y_alim + 0.05)
    else:
        y_alim = y_entrada - lt
        trafo = g.rectangulo(-wt/2, y_entrada - lt, wt/2, y_entrada + 0.05)
    linea = g.rectangulo(-w50/2, y0 + BORDE_COBRE, w50/2, y_entrada - lt + 0.01)
    aj = ajuste.vacio()
    if ajuste.activo(p) and tipo.clave == 'parche_rectangular':
        # sobrelargo por el borde radiante superior + marcas de corte paralelas a él
        ext, a1 = ajuste.marcas_parche(-W/2, W/2, parche.bounds[3], L, f_est*k_sim(p), p)
        if ext > 0:
            parche = g.rectangulo(-W/2, -L/2, W/2, L/2 + ext)
        aj = ajuste.unir(aj, a1)
    if con_muesca:
        parche = parche.difference(g.rectangulo(-w50/2 - hm, y_entrada - 1.0, w50/2 + hm, y_alim))
    if con_pi:
        aj = ajuste.unir(aj, ajuste.red_pi(0.0, y0 + max(8.6, l50 - 4.6), w50, p, vertical=True, lado=1))
    minx, miny, maxx, maxy = parche.bounds
    # la masa (toda la placa) sobresale 'margen' alrededor del parche y de la alimentación
    contorno = g.contorno_placa([unary_union([parche, trafo, linea]).buffer(margen)], int(p.get('contorno', 1)),
                                recorte=(-1e4, y0, 1e4, 1e4))
    masa = contorno.buffer(-BORDE_COBRE, join_style='mitre')
    desp = -y0                                      # placa empezando en y=0
    mv = lambda geo: g.mover(geo, 0, desp)
    sup = unary_union([parche, trafo, linea])
    if aj['cortes']:
        sup = sup.difference(unary_union(aj['cortes']))
    if aj['islas_masa']:
        sup = unary_union([sup] + aj['islas_masa'])
    aj = ajuste.mover(aj, 0, desp)
    return Antena(tipo=tipo.clave, parametros=dict(p), ajuste=aj,
                  capas={'F.Cu': mv(sup), 'B.Cu': mv(masa)},
                  radiador=mv(unary_union([parche, trafo])), contorno=mv(contorno), zona_libre=None,
                  puerto={'borde': (0.0, 0.0), 'direccion': (0, 1), 'alimentacion': (0.0, y_entrada - lt + desp),
                          'ancho_linea': w50},
                  info={'ancho_linea_50ohm_mm': round(w50, 3), 'R_borde_estimada_ohm': round(R_borde, 1),
                        'pista_minima_mm': round(min(wt, w50), 3),   # el transformador (la malla debe verlo)
                        'transformador': (None if con_muesca else
                                          {'Z_ohm': round(zt, 1), 'ancho_mm': round(wt, 3), 'largo_mm': round(lt, 2)}),
                        'muesca_mm': round(d_m, 2) if con_muesca else None,
                        'hueco_minimo_mm': round(hm, 3) if con_muesca else None,
                        'placa_mm': [round(contorno.bounds[2] - contorno.bounds[0], 2),
                                     round(contorno.bounds[3] - contorno.bounds[1], 2)],
                        'area_placa_cm2': round(contorno.area/100, 2),
                        'radiador_mm': [round(maxx - minx, 2), round(maxy - miny, 2)],
                        'f_sin_cortar_MHz': (round(f_est*k_sim(p)*L/(L + L*p.get('sobrelargo', 0)/100)/1e6, 1)
                                             if ajuste.activo(p) and int(p.get('marcas', 0)) == 1
                                             and tipo.clave == 'parche_rectangular' else None),
                        'ajuste': aj['notas'] or None})


def _f_parche(tipo, p, s):
    """Frecuencia del modo TM010 por el largo L (modelo de línea de transmisión)."""
    L, W = p['largo'], p['ancho']
    ee = (s.er + 1)/2 + (s.er - 1)/2/math.sqrt(1 + 12*s.h/W)
    dL = 0.412*s.h*(ee + 0.3)*(W/s.h + 0.264)/((ee - 0.258)*(W/s.h + 0.8))
    f = C0/(2*(L + 2*dL)*1e-3*math.sqrt(ee))
    if tipo.clave == 'parche_minkowski' or (tipo.clave == 'array_parches' and int(p['elemento']) == 1):
        # Las muescas alargan el camino de la corriente y bajan la frecuencia: del orden de
        # un 20 %·profundidad por iteración (orientativo, a calibrar simulando).
        f /= (1 + 0.2*p['profundidad']*int(p['iteracion']))
    return f


# ------------------------------------------------------------------ catálogo
PISTA = Parametro('ancho_pista', 'Ancho de la pista del radiador [mm]', 1.0, 0.15, 15, 0.05)

CATALOGO = {t.clave: t for t in [
    TipoAntena('monopolo_recto', 'Monopolo recto (referencia)',
               'Tira recta sobre la zona sin masa. Referencia para comparar.', 'monopolo',
               [Parametro('alto', 'Largo de la tira [mm]', 23.6, 3, 200, 0.1), PISTA] + PARAMS_MASA, 'alto'),
    TipoAntena('monopolo_meandro', 'Monopolo en meandro (referencia compacta)',
               'Tira en zigzag: reduce la altura a costa de ancho de banda.', 'monopolo',
               [Parametro('alto', 'Altura total [mm]', 20, 3, 200, 0.1),
                Parametro('ancho_meandro', 'Ancho del meandro [mm]', 8, 1, 100, 0.1),
                Parametro('vueltas', 'Vueltas', 3, 1, 20, 1, True),
                Parametro('tramo_inicial', 'Tramo recto inicial [mm]', 0, 0, 50, 0.1), PISTA] + PARAMS_MASA, 'alto',
               escala_conjunta=('ancho_meandro',)),
    TipoAntena('monopolo_koch', 'Monopolo de Koch',
               'Curva de Koch: la iteración alarga la pista sin aumentar la altura.', 'monopolo',
               [Parametro('alto', 'Altura (distancia entre extremos) [mm]', 20, 3, 200, 0.1),
                Parametro('iteracion', 'Iteración', 2, 0, 4, 1, True),
                Parametro('angulo', 'Ángulo de la indentación [°]', 60, 20, 85, 1), PISTA] + PARAMS_MASA, 'alto'),
    TipoAntena('monopolo_flecha', 'Monopolo de punta de flecha de Sierpinski',
               'Curva de punta de flecha de Sierpinski: una sola pista que rellena un triángulo, de esquina a esquina '
               'de su base. Muy compacta; una curiosidad.', 'monopolo',
               [Parametro('alto', 'Base del triángulo (entre extremos) [mm]', 13, 3, 200, 0.1),
                Parametro('iteracion', 'Iteración', 3, 1, 6, 1, True),
                Parametro('ancho_pista', 'Ancho de la pista [mm]', 0.4, 0.15, 5, 0.05)] + PARAMS_MASA,
               'alto', escala_conjunta=('ancho_pista',), precision='±25 % (sin calibrar)'),
    TipoAntena('monopolo_hilbert', 'Monopolo de Hilbert',
               'Curva de Hilbert: muy compacta; el orden alto exige pistas y huecos finos.', 'monopolo',
               [Parametro('lado', 'Lado del cuadrado [mm]', 15, 3, 100, 0.1),
                Parametro('orden', 'Orden', 3, 1, 5, 1, True),
                Parametro('separacion', 'Separación sobre la masa [mm]', 2, 0, 20, 0.1),
                Parametro('ancho_pista', 'Ancho de la pista del radiador [mm]', 0.6, 0.15, 5, 0.05)] + PARAMS_MASA,
               # la pista debe seguir al paso de la curva (lado/(2^orden − 1)) o las vueltas se pisan
               'lado', escala_conjunta=('ancho_pista', 'separacion')),
    TipoAntena('monopolo_sierpinski', 'Monopolo de Sierpinski',
               'Triángulo de Sierpinski: multibanda, con bandas a razón ~2.', 'monopolo',
               [Parametro('alto', 'Altura [mm]', 25, 3, 200, 0.1),
                Parametro('apertura', 'Ángulo de apertura [°]', 60, 20, 120, 1),
                Parametro('iteracion', 'Iteración', 2, 0, 5, 1, True),
                Parametro('cuello', 'Ancho de las uniones entre triángulos [mm]', 1.0, 0.3, 15, 0.1),
                Parametro('multibanda', 'Bandas', 0, 0, 1, 1, True,
                          opciones={0: 'Una banda', 1: 'Dos bandas (la segunda, a ~3 veces la primera)'},
                          ayuda='Dos bandas: el diseño se ajusta a la banda baja y, con apertura 85° e iteración 2, la segunda '
                                'resonancia cae cerca de 3 veces su frecuencia (868/915 MHz y 2,4 GHz en simulación)')] + PARAMS_MASA,
               'alto'),
    TipoAntena('ifa', 'Antena F invertida (J-pole en F)',
               'Monopolo λ/4 plegado en «F»: brazo horizontal paralelo a la masa, alimentado por una toma y '
               'cortocircuitado a masa con una vía. Compacta y baja.', 'monopolo',
               [Parametro('largo_brazo', 'Largo del brazo horizontal [mm]', 20, 3, 200, 0.1),
                Parametro('altura', 'Altura del brazo sobre la masa [mm]', 7, 1, 50, 0.1),
                Parametro('separacion_toma', 'Distancia entre el cortocircuito y la toma [mm]', 3.5, 1, 30, 0.1,
                          ayuda='Fija la impedancia: más separada, más impedancia'),
                Parametro('ancho_pista', 'Ancho del brazo [mm]', 1.0, 0.3, 10, 0.05),
                Parametro('ancho_corto', 'Ancho del cortocircuito [mm]', 1.0, 0.5, 10, 0.05),
                Parametro('multibanda', 'Bandas', 0, 0, 1, 1, True,
                          opciones={0: 'Una banda', 1: 'Dos bandas (la baja del diseño y 2,4 GHz)'},
                          ayuda='Dos bandas: añade el brazo de 2,4 GHz. Simulada con la baja en 868 MHz (J-pole: dos J-pole unidas; IFA: segunda rama); '
                                'la banda alta es siempre 2,4 GHz')] + PARAMS_MASA, 'largo_brazo',
               precision='±15 % (sin calibrar)'),
    TipoAntena('pifa', 'Antena PIFA (F invertida plana)',
               'Como la F invertida pero con el brazo y el cortocircuito anchos (placas): más banda y menos '
               'sensible a la masa.', 'monopolo',
               [Parametro('largo_brazo', 'Largo del brazo horizontal [mm]', 18, 3, 200, 0.1),
                Parametro('altura', 'Altura del brazo sobre la masa [mm]', 6, 1, 50, 0.1),
                Parametro('separacion_toma', 'Distancia entre el cortocircuito y la toma [mm]', 7, 1, 40, 0.1),
                Parametro('ancho_pista', 'Ancho del brazo [mm]', 7, 0.3, 20, 0.05),
                Parametro('ancho_corto', 'Ancho del cortocircuito [mm]', 4, 0.5, 20, 0.05)] + PARAMS_MASA, 'largo_brazo',
               precision='±20 % (sin calibrar)'),
    TipoAntena('ila', 'Antena L invertida (ILA)',
               'Un tramo vertical y un brazo horizontal paralelo a la masa, sin cortocircuito: la F invertida sin el cortocircuito. Resistencia de entrada baja '
               '(15–30 Ω), el brazo más corto y menos banda.', 'monopolo',
               [Parametro('largo_brazo', 'Largo del brazo horizontal [mm]', 20, 3, 200, 0.1),
                Parametro('altura', 'Altura del brazo sobre la masa [mm]', 5, 1, 50, 0.1,
                          ayuda='Con más altura sube la resistencia de entrada; con poca altura no adapta'),
                Parametro('ancho_pista', 'Ancho del brazo [mm]', 1.0, 0.3, 10, 0.05)] + PARAMS_MASA, 'largo_brazo',
               precision='±20 % (sin calibrar)'),
    TipoAntena('mifa', 'Antena F invertida en meandro (MIFA)',
               'La F invertida con el brazo en zigzag: más compacta que la IFA a costa de ancho de banda y eficiencia.', 'monopolo',
               [Parametro('largo_brazo', 'Largo desplegado del brazo [mm]', 20, 3, 200, 0.1),
                Parametro('altura', 'Altura del brazo sobre la masa [mm]', 3, 1, 50, 0.1),
                Parametro('amplitud', 'Amplitud del meandro [mm]', 2.5, 0.5, 30, 0.1),
                Parametro('paso', 'Paso del meandro [mm]', 1.2, 0.4, 15, 0.05,
                          ayuda='Distancia entre tramos verticales: el hueco entre ellos es paso − ancho; con huecos menores de 0,3 mm la placa no se fabrica'),
                Parametro('separacion_toma', 'Distancia entre el cortocircuito y la toma [mm]', 2.5, 1, 30, 0.1,
                          ayuda='Fija la impedancia: más separada, más impedancia'),
                Parametro('ancho_pista', 'Ancho del brazo [mm]', 0.5, 0.3, 10, 0.05),
                Parametro('ancho_corto', 'Ancho del cortocircuito [mm]', 1.0, 0.5, 10, 0.05)] + PARAMS_MASA, 'largo_brazo',
               precision='±25 % (sin calibrar)'),
    TipoAntena('monopolo_bibanda', 'Monopolo de dos tiras (dos bandas)',
               'Dos tiras λ/4 de distinto largo unidas en la alimentación: la larga resuena en la banda baja y la corta en la alta (razón ~2,2). '
               'Más sencillo que las bibandas de J-pole e IFA: las dos tiras se acoplan y cada una mueve la otra banda.', 'monopolo',
               [Parametro('alto', 'Largo de la tira larga (banda baja) [mm]', 23.6, 3, 200, 0.1),
                Parametro('razon_bandas', 'Razón entre la banda alta y la baja', 2.2, 1.5, 3.5, 0.05,
                          ayuda='La tira corta mide el largo de la larga dividido por esta razón (2,2: 2,44 y 5,4 GHz)'),
                Parametro('separacion', 'Hueco entre las dos tiras [mm]', 3.0, 0.5, 20, 0.1),
                Parametro('ancho_pista', 'Ancho de las tiras [mm]', 1.5, 0.3, 10, 0.05)] + PARAMS_MASA, 'alto',
               precision='±25 % (sin calibrar)'),
    TipoAntena('dipolo_sleeve', 'Dipolo con manga (sleeve)',
               'Tira λ/4 arriba y manga λ/4 de masa debajo: un dipolo alimentado con la línea por dentro de la manga.', 'monopolo',
               [Parametro('alto', 'Largo de la tira [mm]', 23.6, 3, 200, 0.1),
                PISTA] + [
                Parametro('masa', 'Plano de masa', 0, 0, 3, 1, True, opciones=MODOS_MASA,
                          ayuda='Manual: la manga es la masa, de ancho y largo fijos; automática: λ/4'),
                Parametro('ancho_placa', 'Ancho de la manga [mm]', 16, 10, 400, 1),
                Parametro('largo_masa', 'Largo de la manga [mm]', 24, 10, 400, 1)], 'alto',
               precision='±15 % (sin calibrar)'),
    TipoAntena('parche_rectangular', 'Parche rectangular (referencia)',
               'Parche microstrip con transformador λ/4. Directivo (~6 dBi).', 'parche',
               [Parametro('largo', 'Largo L (resonante) [mm]', 29, 3, 200, 0.1),
                Parametro('ancho', 'Ancho W [mm]', 38, 3, 250, 0.1),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el transformador [mm]', 10, 2, 100, 0.5)]
               + PARAMS_MUESCA +
               [Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 15, 3, 100, 1)], 'largo',
               bandas=[2.4e9, 868e6], precision='±3–5 % (modelo de línea de transmisión)'),
    TipoAntena('parche_minkowski', 'Parche de Minkowski',
               'Parche cuadrado con bordes de Minkowski: más pequeño que el rectangular.', 'parche',
               [Parametro('largo', 'Lado (antes de las indentaciones) [mm]', 28, 3, 200, 0.1),
                Parametro('ancho', 'Ancho [mm] (igual al lado = cuadrado)', 28, 3, 250, 0.1),
                Parametro('iteracion', 'Iteración', 1, 0, 3, 1, True),
                Parametro('profundidad', 'Profundidad de la muesca (fracción del tercio)', 0.5, 0.1, 0.9, 0.05),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el transformador [mm]', 10, 2, 100, 0.5)]
               + PARAMS_MUESCA +
               [Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 15, 3, 100, 1)], 'largo',
               bandas=[2.4e9, 868e6]),
    TipoAntena('parche_circular', 'Parche de polarización circular (esquinas cortadas)',
               'Parche casi cuadrado con dos esquinas opuestas cortadas y una sola entrada: la polarización sale '
               'circular (GPS, Iridium) en teoría.', 'parche',
               [Parametro('largo', 'Lado (largo resonante) [mm]', 28, 3, 200, 0.1),
                Parametro('ancho', 'Ancho [mm] (igual al lado = cuadrado)', 28, 3, 250, 0.1),
                Parametro('corte', 'Corte de las esquinas (fracción del lado)', 0.15, 0.03, 0.4, 0.01,
                          ayuda='Cateto del triángulo que se quita en dos esquinas opuestas; más corte, más separación de los dos modos'),
                Parametro('diagonal', 'Diagonal cortada', 0, 0, 1, 1, True,
                          opciones={0: 'Esquinas superior derecha e inferior izquierda', 1: 'Esquinas superior izquierda e inferior derecha'},
                          ayuda='Cambia el sentido de giro (derecho o izquierdo): hay que comprobarlo simulando'),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el transformador [mm]', 10, 2, 100, 0.5)]
               + PARAMS_MUESCA +
               [Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 15, 3, 100, 1)], 'largo',
               bandas=[1.575e9, 2.4e9], precision='±5–10 % (sin calibrar)'),
    TipoAntena('parche_ranura', 'Parche con ranura en U',
               'Parche rectangular con una ranura en U: más ancho de banda que el normal (hasta ~3 veces).', 'parche',
               [Parametro('largo', 'Largo L (resonante) [mm]', 29, 3, 200, 0.1),
                Parametro('ancho', 'Ancho W [mm]', 38, 3, 250, 0.1),
                Parametro('ranura_ancho', 'Ancho de la ranura (fracción del ancho)', 0.5, 0.2, 0.8, 0.01),
                Parametro('ranura_largo', 'Profundidad de la ranura (fracción del largo)', 0.4, 0.1, 0.7, 0.01),
                Parametro('ranura_hueco', 'Ancho de las rendijas de la ranura [mm]', 1.0, 0.3, 5, 0.1),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el transformador [mm]', 10, 2, 100, 0.5)]
               + PARAMS_MUESCA +
               [Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 15, 3, 100, 1)], 'largo',
               bandas=[2.4e9, 868e6], precision='±8 % (sin calibrar)'),
    TipoAntena('parche_apilado', 'Parche con parásito acoplado (alternativa plana al apilado)',
               'Parche con un segundo parche acoplado por el borde radiante, en la misma cara: más ancho de banda '
               'que el simple. Un apilado de verdad necesita una segunda placa.', 'parche',
               [Parametro('largo', 'Largo L (resonante) [mm]', 29, 3, 200, 0.1),
                Parametro('ancho', 'Ancho W [mm]', 38, 3, 250, 0.1),
                Parametro('parasito_hueco', 'Hueco entre el parche y el parásito [mm]', 1.0, 0.3, 10, 0.1,
                          ayuda='Más hueco: acoplo más débil; menos: más acoplo y más banda'),
                Parametro('parasito_factor', 'Largo del parásito (fracción del largo)', 0.96, 0.8, 1.1, 0.01,
                          ayuda='Algo menor que 1: resuena un poco más arriba y ensancha la banda'),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el transformador [mm]', 10, 2, 100, 0.5)]
               + PARAMS_MUESCA +
               [Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 15, 3, 100, 1)], 'largo',
               bandas=[2.4e9, 868e6], precision='±8 % (sin calibrar)'),
    TipoAntena('yagi_koch', 'Quasi-Yagi impresa con dipolo de Koch (directiva)',
               'Dipolo (Koch o recto) alimentado por balun microstrip→CPS; la masa hace de reflector '
               'y 0–8 directores, cada uno algo más corto que el anterior. Ganancia ~4–11 dBi.', 'yagi',
               [Parametro('largo_brazo', 'Largo de cada brazo (entre extremos) [mm]', 16, 3, 200, 0.1),
                Parametro('iteracion', 'Iteración de Koch (0 = dipolo recto)', 2, 0, 3, 1, True),
                Parametro('angulo', 'Ángulo de la indentación [°]', 60, 20, 85, 1),
                Parametro('directores', 'Directores', 1, 0, 8, 1, True),
                Parametro('separacion_director', 'Separación entre dipolo/directores [mm]', 22, 3, 200, 0.5),
                Parametro('factor_director', 'Largo del 1.er director (fracción del dipolo)', 0.8, 0.4, 1.0, 0.01),
                Parametro('reduccion_director', 'Acortamiento de cada director siguiente', 0.03, 0.0, 0.15, 0.005,
                          ayuda='Cada director mide (1 − este valor) veces el anterior'),
                Parametro('ancho_pista', 'Ancho de pista de dipolo y directores [mm]', 1.0, 0.15, 15, 0.05),
                Parametro('ancho_rama', 'Ancho de las ramas del balun/CPS [mm]', 1.5, 0.3, 5, 0.05),
                Parametro('hueco_cps', 'Hueco de la línea de tiras (CPS) [mm]', 1.0, 0.15, 5, 0.05),
                Parametro('alto_cps', 'Largo de la CPS sobre la masa [mm]', 8, 1, 60, 0.5),
                Parametro('largo_balun', 'Distancia de la T al borde de masa [mm]', 10, 3, 60, 0.5),
                Parametro('ancho_rodeo', 'Ancho de los tramos del rodeo λ/2 [mm]', 5, 2, 30, 0.5),
                Parametro('masa', 'Plano de masa (reflector)', 1, 0, 1, 1, True,
                          opciones={0: 'Manual', 1: 'Automática (la mínima que cabe)'},
                          ayuda='Automática: reflector del ancho del dipolo y largo justo para el balun'),
                Parametro('ancho_placa', 'Ancho mínimo de la placa / reflector [mm]', 60, 20, 600, 1),
                Parametro('largo_masa', 'Largo del plano de masa [mm]', 25, 10, 400, 1)],
               'largo_brazo', escala_conjunta=('separacion_director',)),
    TipoAntena('yagi_boom', 'Yagi impresa de doble cara con boom (directiva)',
               'Microstrip por el boom; medio dipolo en cada cara (la línea hace de balun), reflector en la '
               'cara inferior unido a la masa y 0–8 directores, sueltos o unidos al boom. Elementos rectos o '
               'de Koch. Placa estrecha y larga; ganancia ~4,5–11 dBi.', 'yagi',
               [Parametro('largo_brazo', 'Largo de cada brazo del dipolo (entre extremos) [mm]', 24, 3, 300, 0.1),
                Parametro('iteracion', 'Iteración de Koch de los elementos (0 = rectos)', 0, 0, 3, 1, True),
                Parametro('angulo', 'Ángulo de la indentación [°]', 60, 20, 85, 1),
                Parametro('ancho_pista', 'Ancho de los elementos [mm]', 1.5, 0.15, 15, 0.05),
                Parametro('ancho_boom', 'Ancho de la tira de masa del boom [mm]', 8, 4, 30, 0.5),
                Parametro('largo_alimentacion', 'Del conector al reflector [mm]', 8, 4, 60, 0.5),
                Parametro('alimentacion', 'Alimentación del dipolo', 0, 0, 2, 1, True,
                          opciones={0: 'Directa (reflector lejos para adaptar)',
                                    1: 'Transformador λ/4 en el boom (en revisión: radiaba hacia atrás)',
                                    2: 'Dipolo plegado (×4 la impedancia, sin adaptador)'},
                          ayuda='Con parásitos cerca, el dipolo baja a ~10–15 Ω: el transformador o el plegado lo llevan a 50 Ω'),
                Parametro('z_transformador', 'Impedancia del transformador λ/4 [Ω]', 25, 12, 45, 0.5),
                Parametro('separacion_plegado', 'Separación entre los conductores del plegado [mm]', 3.0, 1.0, 30, 0.1,
                          ayuda='Distancia entre ejes del conductor partido y el entero'),
                Parametro('factor_reflector', 'Largo del reflector (fracción del dipolo)', 1.05, 0.9, 1.3, 0.01),
                Parametro('separacion_reflector', 'Separación reflector–dipolo [λ0]', 0.17, 0.05, 0.5, 0.005,
                          ayuda='Lo habitual es 0,15–0,25 λ0; en λ0 para que no encoja con los elementos de Koch'),
                Parametro('directores', 'Directores', 1, 0, 8, 1, True),
                Parametro('separacion_director', 'Separación entre dipolo/directores [λ0]', 0.15, 0.05, 0.5, 0.005),
                Parametro('factor_director', 'Largo del 1.er director (fracción del dipolo)', 0.9, 0.6, 1.0, 0.01),
                Parametro('reduccion_director', 'Acortamiento de cada director siguiente', 0.03, 0.0, 0.15, 0.005,
                          ayuda='Cada director mide (1 − este valor) veces el anterior'),
                Parametro('unir_boom', 'Directores unidos al boom', 0, 0, 1, 1, True,
                          opciones={0: 'Sueltos (cara superior)', 1: 'Unidos por una tira central (cara inferior)'},
                          ayuda='Unidos: toda la antena queda a masa en continua (protege de la estática)')],
               'largo_brazo'),
    TipoAntena('array_parches', 'Array de parches 2×2 / 4×4 (directivo)',
               'Parches rectangulares o de Minkowski con red corporativa en fase. '
               '2×2 ≈ 10–11 dBi y 4×4 ≈ 15–17 dBi ideales, menos las pérdidas de la red (se estiman).',
               'array',
               [Parametro('tamano', 'Tamaño (2 = 2×2, 4 = 4×4)', 2, 2, 4, 2, True),
                Parametro('elemento', 'Elemento (0 = rectangular, 1 = Minkowski)', 0, 0, 1, 1, True),
                Parametro('largo', 'Largo L de cada parche [mm]', 29, 3, 200, 0.1),
                Parametro('ancho', 'Ancho W de cada parche [mm]', 38, 3, 250, 0.1),
                Parametro('iteracion', 'Iteración de Minkowski', 1, 0, 3, 1, True),
                Parametro('profundidad', 'Profundidad de la muesca (fracción del tercio)', 0.5, 0.1, 0.9, 0.05),
                Parametro('separacion', 'Separación entre parches [λ0]', 0.75, 0.5, 1.0, 0.01),
                Parametro('bajada', 'Separación de la red al borde de los parches [mm]', 6.0, 1.0, 30, 0.5),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta el borde [mm]', 10, 2, 100, 0.5),
                Parametro('masa', 'Plano de masa', 1, 0, 1, 1, True, opciones={0: 'Manual (margen)', 1: 'Automática compacta (margen 6h)'}),
                Parametro('margen_masa', 'Margen de masa alrededor [mm]', 10, 3, 100, 1)], 'largo',
               bandas=[2.4e9, 868e6], precision='±3–5 % (rect.) / ±20 % (Minkowski)'),
    TipoAntena('panel_dipolos', 'Panel de dipolos 2×2 / 4×4 sobre reflector (directivo)',
               'Dipolos impresos (un brazo en cada cara) con red en H de tiras paralelas, sobre un reflector '
               'separado por aire (segunda placa o chapa). Coaxial por detrás, al centro. Haz hacia el lado '
               'contrario al reflector; 2×2 ≈ 12–13 dBi y 4×4 ≈ 16–17 dBi, menos las pérdidas de la red.',
               'panel',
               [Parametro('tamano', 'Tamaño (1 = un elemento, 2 = 2×2, 4 = 4×4)', 2, 1, 4, 1, True,
                          ayuda='1 = un solo elemento sobre el reflector (sin red); 3 no existe'),
                Parametro('elemento', 'Elemento', 0, 0, 2, 1, True,
                          opciones={0: 'Dipolo recto', 1: 'Bowtie (pajarita)', 2: 'Bowtie de Sierpinski'},
                          ayuda='Bowtie: más ancho de banda (tolera mejor los desajustes de εr y máscara). '
                                'El Sierpinski es el que mejor adapta en simulación a 2,4 GHz'),
                Parametro('apertura', 'Apertura de la bowtie [°]', 70, 30, 120, 1,
                          ayuda='Ángulo total de cada triángulo (solo con bowtie)'),
                Parametro('iteracion_s', 'Iteración de Sierpinski', 2, 1, 4, 1, True,
                          ayuda='Solo con «Bowtie de Sierpinski»: huecos triangulares en el brazo'),
                Parametro('simetrico', 'Disposición de los dipolos', 1, 0, 1, 1, True,
                          opciones={0: 'Todos iguales (sin vías)', 1: 'Simétrica con cruce (2 vías por bloque)'},
                          ayuda='Todos iguales: el haz sale inclinado ~9° en el plano de los dipolos (2×2)'),
                Parametro('desfase', 'Desfase con línea de retardo [°]', 0, -120, 120, 1,
                          ayuda='Solo en el 2×2: añade un meandro de retardo a los dos dipolos de un lado (el del lado positivo si el desfase es positivo) y el haz se inclina '
                                'hacia ese lado: sen(inclinación) = desfase·λ/(360·separación entre ellos). 0 = sin retardo. En las simulaciones a 2,4 GHz con ±40° el haz no se inclinó'),
                Parametro('plano_desfase', 'Plano de la inclinación', 0, 0, 1, 1, True,
                          opciones={0: 'A lo largo de los brazos (entre columnas, como la elevación de una sectorial vertical)', 1: 'Entre filas (en el plano perpendicular a los brazos)'},
                          ayuda='Con «A lo largo de los brazos» se retardan las columnas (+x con desfase positivo); con «Entre filas», las filas de arriba (+y)'),
                Parametro('largo_brazo', 'Largo de cada brazo del dipolo [mm]', 23, 3, 300, 0.1),
                Parametro('ancho_dipolo', 'Ancho de los brazos [mm]', 3.0, 0.5, 30, 0.1,
                          ayuda='Más ancho: más ancho de banda (y dipolo algo más corto)'),
                Parametro('separacion', 'Separación entre dipolos [λ0]', 0.75, 0.55, 1.0, 0.01),
                Parametro('separacion_reflector', 'Separación placa–reflector [λ0]', 0.25, 0.1, 0.4, 0.005,
                          ayuda='Aire entre la cara inferior y el reflector; ajusta la impedancia'),
                Parametro('margen_reflector', 'Reflector más grande que la placa, por lado [λ0]', 0.2, 0.0, 1.0, 0.01),
                Parametro('reflector', 'Reflector', 1, 0, 1, 1, True,
                          opciones={0: 'Sin reflector (radia por las dos caras)', 1: 'Con reflector (directivo)'},
                          ayuda='Sin reflector el panel es bidireccional y no anula una segunda banda baja; sin validar'),
                Parametro('margen_placa', 'Margen de la placa alrededor del cobre [mm]', 8, 4, 50, 0.5,
                          ayuda='Deja sitio a los taladros M3 de las esquinas'),
                Parametro('taladro_coaxial', 'Taladro del coaxial en el centro [mm]', 1.7, 0.8, 4, 0.1,
                          ayuda='Pasa el dieléctrico; 1,7 mm para RG-316 / RG-174')],
               'largo_brazo'),
]}

_PARAMS_JPOLE = [
    Parametro('ancho_pista', 'Ancho de las pistas [mm]', 1.0, 0.2, 15, 0.05),
    Parametro('hueco', 'Hueco entre los brazos del adaptador [mm]', 1.0, 0.2, 40, 0.05),
    Parametro('toma', 'Altura de la toma (fracción del adaptador)', 0.2, 0.03, 0.9, 0.01,
              ayuda='Punto donde se suelda el coaxial; más arriba = más impedancia'),
    Parametro('factor_adaptador', 'Corrección del largo del adaptador', 1.0, 0.7, 1.3, 0.01,
              ayuda='El adaptador λ/4 se calcula solo; esto lo alarga o acorta'),
]
for _td in [
    TipoAntena('dipolo', 'Dipolo impreso (recto o de Koch)',
               'Dipolo de media onda, omnidireccional en el plano perpendicular a los brazos (~2 dBi). Con SMA y '
               'balun impreso (un brazo en cada cara) o con coaxial soldado al centro.', 'dipolo',
               [Parametro('largo_brazo', 'Largo de cada brazo (entre extremos) [mm]', 25, 3, 300, 0.1),
                Parametro('iteracion', 'Iteración de Koch (0 = recto)', 0, 0, 3, 1, True),

                Parametro('angulo', 'Ángulo de la indentación [°]', 60, 20, 85, 1),
                Parametro('ancho_pista', 'Ancho de los brazos [mm]', 1.5, 0.15, 15, 0.05),
                Parametro('alimentacion', 'Alimentación', 0, 0, 1, 1, True,
                          opciones={0: 'SMA con balun impreso (un brazo en cada cara)',
                                    1: 'Coaxial soldado al centro (una cara)'},
                          ayuda='Coaxial: vivo al brazo derecho, malla al izquierdo; con ferrita en el cable'),
                Parametro('hueco', 'Hueco central entre brazos (coaxial) [mm]', 1.0, 0.3, 10, 0.05),
                Parametro('largo_alimentacion', 'Largo del boom (balun) [mm]', 20, 4, 200, 0.5,
                          ayuda='Tira de masa bajo la línea: ~λg/4 hace de balun'),
                Parametro('ancho_boom', 'Ancho de la tira de masa del boom [mm]', 8, 4, 30, 0.5)],
               'largo_brazo'),
    TipoAntena('dipolo_bowtie', 'Dipolo bowtie (pajarita)',
               'Dipolo de media onda con brazos triangulares (o triángulos de Sierpinski): más ancho de banda que el '
               'recto y tolera mejor los desajustes de εr. Omnidireccional (~2 dBi). Con SMA y balun impreso o coaxial '
               'al centro.', 'dipolo',
               [Parametro('largo_brazo', 'Largo de cada brazo (entre extremos) [mm]', 25, 3, 300, 0.1),
                Parametro('forma', 'Forma de los brazos', 1, 1, 3, 1, True,
                          opciones={1: 'Bowtie (pajarita)', 2: 'Bowtie de Sierpinski', 3: 'Flecha de Sierpinski (curva)'},
                          ayuda='Bowtie: brazos triangulares; Sierpinski: triángulos con huecos fractales; Flecha: una sola pista fractal por brazo (curiosidad, sin validar)'),
                Parametro('ancho_flecha', 'Ancho de la pista de la flecha [mm]', 0.5, 0.15, 5, 0.05,
                          ayuda='Solo con «Flecha de Sierpinski»'),
                Parametro('apertura', 'Apertura de la bowtie [°]', 70, 30, 120, 1,
                          ayuda='Ángulo total de cada triángulo'),
                Parametro('iteracion_s', 'Iteración de Sierpinski', 2, 1, 5, 1, True,
                          ayuda='Con «Bowtie de Sierpinski»: huecos triangulares en el brazo; con «Flecha»: iteración de la curva (3 es un buen punto de partida)'),
                Parametro('ancho_pista', 'Ancho de la línea de alimentación [mm]', 1.5, 0.15, 15, 0.05),
                Parametro('alimentacion', 'Alimentación', 0, 0, 1, 1, True,
                          opciones={0: 'SMA con balun impreso (un brazo en cada cara)',
                                    1: 'Coaxial soldado al centro (una cara)'},
                          ayuda='Coaxial: vivo al brazo derecho, malla al izquierdo; con ferrita en el cable'),
                Parametro('hueco', 'Hueco central entre brazos (coaxial) [mm]', 1.0, 0.3, 10, 0.05),
                Parametro('largo_alimentacion', 'Largo del boom (balun) [mm]', 20, 4, 200, 0.5,
                          ayuda='Tira de masa bajo la línea: ~λg/4 hace de balun'),
                Parametro('ancho_boom', 'Ancho de la tira de masa del boom [mm]', 8, 4, 30, 0.5)],
               'largo_brazo'),
    TipoAntena('vivaldi', 'Vivaldi antipodal',
               'Dos aletas exponenciales, una en cada cara, directivas hacia la boca. Perfil de banda ancha (~4 dBi, más de 1 GHz de banda a 2,4 GHz) '
               'o de alta ganancia (~6 dBi, ~0,5 GHz). Grande a 868 MHz.', 'vivaldi',
               [Parametro('perfil', 'Perfil', 1, 0, 2, 1, True, opciones=PERFILES_VIVALDI_TEXTO,
                          ayuda='Banda ancha o alta ganancia: fijan la boca, las aletas, la tasa y la separación entre aletas (simulado a 2,4 GHz en FR4; '
                                'otras bandas, escalado con λ sin validar). «Manual» deja las medidas como las pongas.'),
                Parametro('ancho_apertura', 'Ancho de la boca [mm]', 90, 8, 400, 0.5),
                Parametro('largo_aleta', 'Largo de las aletas [mm]', 60, 8, 500, 0.5),
                Parametro('tasa', 'Tasa de apertura exponencial', 3.0, 1.0, 8.0, 0.1,
                          ayuda='Más tasa: la aleta se abre más tarde y de golpe'),
                Parametro('abertura_interior', 'Separación entre aletas en la boca (fracción del ancho)', 0.15, 0.05, 0.5, 0.01),
                Parametro('largo_alimentacion', 'Línea de 50 Ω hasta las aletas [mm]', 10, 4, 100, 0.5),
                Parametro('ancho_boom', 'Ancho de la tira de masa bajo la línea [mm]', 8, 4, 30, 0.5)],
               'ancho_apertura', escala_conjunta=('largo_aleta',), precision='±25 % (sin calibrar)'),
    TipoAntena('colineal_dipolos', 'Colineal de dipolos en serie (línea microstrip)',
               'Varios dipolos en serie sobre una línea central: cada uno es una «U» en la cara de arriba (vivo) y una '
               '«U» invertida en la de abajo (malla), unidos por tramos de microstrip de λg que los ponen en fase. '
               'Más ganancia omnidireccional que un dipolo; placa larga. El coaxial se suelda en el arranque de la '
               'línea.', 'colineal',
               [Parametro('largo_brazo', 'Largo de cada pata de la U [mm]', 22, 3, 300, 0.1),
                Parametro('elementos', 'Número de dipolos', 4, 2, 10, 1, True),
                Parametro('modular', 'Construcción', 0, 0, 1, 1, True,
                          opciones={0: 'Una sola placa larga', 1: 'Módulos iguales que se unen por el canto'},
                          ayuda='Con módulos: una placa por dipolo (todas iguales; la primera con el conector). Se exportan el módulo y la cadena entera'),
                Parametro('encaje', 'Encaje entre módulos', 1, 0, 2, 1, True,
                          opciones={0: 'Canto plano', 1: 'Lengüetas y ranuras (alinean)', 2: 'Cola de milano (alinean y sujetan)'},
                          ayuda='Muescas en el canto de cada módulo para que encajen: alinean las placas al soldarlas'),
                Parametro('forma', 'Forma de los brazos', 0, 0, 3, 1, True,
                          opciones={0: 'U (dos patas)', 1: 'Bowtie (triángulo)', 2: 'Bowtie de Sierpinski', 3: 'U de Koch (patas fractales)'},
                          ayuda='Bowtie: cada brazo es un triángulo en vez de una U; Sierpinski: el triángulo con huecos fractales. Más banda por dipolo (sin calibrar: se afina con el ajuste)'),
                Parametro('iteracion', 'Iteración de Koch de las patas', 1, 1, 3, 1, True,
                          ayuda='Solo con «U de Koch»: cada pata de la U es una curva de Koch de esa iteración (muescas hacia fuera): acorta el dipolo y ensancha la placa. Sin calibrar'),
                Parametro('iteracion_s', 'Iteración de Sierpinski', 2, 1, 4, 1, True,
                          ayuda='Solo con «Bowtie de Sierpinski»: nivel de los huecos triangulares del brazo (más iteración, huecos más pequeños y brazo eléctricamente más largo)'),
                Parametro('conexion', 'Conexión de los dipolos', 0, 0, 1, 1, True,
                          opciones={0: 'En serie (misma polaridad, λg entre dipolos)', 1: 'Alternada (vivo de uno a masa del siguiente, λg/2)'},
                          ayuda='Alternada: array de dipolos bowtie transversales a la línea, cada uno con los brazos cambiados de cara y a media longitud de onda: placa más corta, sin vías, haz perpendicular a la placa. Solo con bowtie o Sierpinski, en una placa'),
                Parametro('apertura', 'Apertura de la bowtie [°]', 50, 20, 100, 1,
                          ayuda='Solo con la conexión alternada: ángulo total de cada triángulo (más apertura, más ancho y más alto, hasta tocar al dipolo vecino)'),
                Parametro('linea_plegada', 'Línea entre dipolos plegada', 0, 0, 1, 1, True, opciones={0: 'Recta', 1: 'Plegada en un bucle'},
                          ayuda='Experimental: un bucle en «C» en el tramo libre entre dipolos los acerca y acorta la placa (~11 % con el tamaño por defecto, ~28 % ya centrada); la línea sigue midiendo λg. Con menos de media longitud de onda entre dipolos desaparecen los lóbulos de rejilla. Solo en una placa y en serie'),
                Parametro('inclinacion', 'Inclinación del haz [°]', 0, -30, 30, 1,
                          ayuda='Alarga (o acorta) los tramos de línea para inclinar el haz respecto a la perpendicular a la colineal, como una sectorial con inclinación fija. '
                                'Positivo: hacia el extremo lejano al conector; negativo: hacia el conector. Sin calibrar'),
                Parametro('separacion_patas', 'Distancia de las patas de la U al eje [mm]', 7, 2, 40, 0.1),
                Parametro('ancho_brazo', 'Ancho de las patas de la U [mm]', 2.5, 0.5, 15, 0.1),
                Parametro('factor_linea', 'Corrección del largo de los tramos de línea', 1.0, 0.7, 1.3, 0.01,
                          ayuda='Cada tramo mide λg (microstrip); esto lo alarga o acorta'),
                Parametro('largo_entrada', 'Línea de 50 Ω desde el conector al primer dipolo [mm]', 8, 4, 100, 0.5),
                Parametro('ancho_boom', 'Ancho de la tira de masa bajo la línea [mm]', 8, 4, 30, 0.5)],
               'largo_brazo', precision='±15 % (sin calibrar)'),
    TipoAntena('colineal_coco', 'Colineal coaxial impresa (COCO)',
               'Tramos de λg/2 de dos tiras superpuestas (una en cada cara) que se cruzan con vías en cada '
               'unión: todos radian en fase. Omnidireccional, ~5–8 dBi según los tramos; placa larga y estrecha. '
               'SMA en un extremo.', 'colineal',
               [Parametro('largo_seccion', 'Largo de cada tramo [mm]', 33, 5, 400, 0.1),
                Parametro('secciones', 'Número de tramos', 4, 2, 10, 1, True),
                Parametro('ancho_pista', 'Ancho de la tira estrecha (el «vivo») [mm]', 1.5, 0.3, 10, 0.05),
                Parametro('ancho_exterior', 'Ancho de la tira ancha (la «malla») [mm]', 6.0, 2, 30, 0.1,
                          ayuda='Debe ser bastante más ancha que la estrecha: con las dos iguales no radia'),
                Parametro('hueco', 'Hueco en cada cruce [mm]', 1.5, 0.5, 5, 0.1)],
               'largo_seccion'),
    TipoAntena('colineal_franklin', 'Colineal Franklin (horquillas)',
               'Monopolo λ/4 sobre masa seguido de elementos λ/2 unidos por horquillas de λ/4 que invierten '
               'la fase. Una sola cara; omnidireccional, ~4–6 dBi. Las horquillas ensanchan la placa.', 'colineal',
               [Parametro('largo_elemento', 'Largo de cada elemento λ/2 [mm]', 50, 5, 500, 0.1),
                Parametro('elementos', 'Elementos λ/2 sobre la base λ/4', 2, 1, 6, 1, True),
                Parametro('factor_horquilla', 'Corrección del largo de las horquillas', 1.0, 0.6, 1.4, 0.01,
                          ayuda='Cada rama mide λ/4 en tiras paralelas; esto la alarga o acorta'),
                Parametro('hueco_horquilla', 'Hueco entre las ramas de la horquilla [mm]', 1.0, 0.3, 10, 0.05),
                Parametro('ancho_pista', 'Ancho de la pista [mm]', 1.0, 0.2, 10, 0.05)] + PARAMS_MASA,
               'largo_elemento'),
]:
    CATALOGO[_td.clave] = _td

CATALOGO['bucle'] = TipoAntena(
    'bucle', 'Bucle impreso (pequeño, con condensador y red en π)',
    'Anillo de cobre alimentado por una línea microstrip, con un condensador de sintonía en el lado opuesto y el otro extremo '
    'a masa. Pequeño y poco sensible a lo que hay cerca, pero de banda estrecha y con una resistencia de entrada de pocos ohmios: '
    'necesita la red en π para adaptarse.', 'bucle',
    [Parametro('lado', 'Lado (o diámetro) del anillo [mm]', 9.0, 3, 80, 0.1,
               ayuda='Perímetro pequeño frente a λ (~λ/4): más pequeño, menos eficiencia y más estrecho'),
     Parametro('capacidad_pF', 'Condensador de sintonía [pF]', 0.2, 0.0, 100, 0.05,
               ayuda='En serie en el anillo (C0G/NP0 de Q alta). Con más capacidad el anillo resuena a menos frecuencia; la capacidad '
                     'parásita del hueco y los pads suma ~0,15 pF. «Ajustar tamaño a la frecuencia» elige este valor'),
     Parametro('forma', 'Forma del anillo', 0, 0, 1, 1, True, opciones={0: 'Cuadrada', 1: 'Redonda'},
               ayuda='El anillo redondo (diámetro = lado) tiene menos perímetro que el cuadrado: resuena más alto. Sin calibrar'),
     Parametro('ancho_pista', 'Ancho de la pista del anillo [mm]', 0.8, 0.2, 10, 0.05,
               ayuda='Más ancha: menos pérdida del cobre y menos inductancia'),
     Parametro('q_condensador', 'Q del condensador (pérdidas)', 250, 20, 2000, 10,
               ayuda='C0G/NP0 de 0402 a 1 GHz: 150–400. Solo afecta a la eficiencia de la simulación'),
     Parametro('ancho_placa', 'Ancho de la placa / plano de masa [mm]', 25, 10, 400, 1),
     Parametro('largo_masa', 'Largo del plano de masa [mm]', 16, 8, 400, 1)],
    'capacidad_pF', precision='±25 % (sin calibrar)')

for _tj in [
    TipoAntena('jpole', 'J-pole impresa',
               'Radiador λ/2 con adaptador λ/4 de tiras paralelas; sin plano de masa. Se alimenta con '
               'coaxial soldado en el punto de toma.', 'jpole',
               [Parametro('largo_radiador', 'Largo del radiador [mm]', 40, 5, 400, 0.1)] + _PARAMS_JPOLE +
               [Parametro('multibanda', 'Bandas', 0, 0, 1, 1, True,
                          opciones={0: 'Una banda', 1: 'Dos bandas (la baja del diseño y 2,4 GHz)'},
                          ayuda='Dos bandas: añade el brazo de 2,4 GHz. Simulada con la baja en 868 MHz (J-pole: dos J-pole unidas; IFA: segunda rama); '
                                'la banda alta es siempre 2,4 GHz')],
               'largo_radiador'),
    TipoAntena('jpole_koch', 'J-pole de Koch (fractal)',
               'J-pole con el radiador en curva de Koch: más corta para la misma frecuencia.', 'jpole',
               [Parametro('largo_radiador', 'Altura del radiador (entre extremos) [mm]', 30, 5, 400, 0.1),
                Parametro('iteracion', 'Iteración de Koch', 2, 1, 4, 1, True),
                Parametro('angulo', 'Ángulo de la indentación [°]', 60, 20, 85, 1)] + _PARAMS_JPOLE,
               'largo_radiador'),
]:
    CATALOGO[_tj.clave] = _tj


# Antenas de varias placas no coplanares y hélices de flex (tridimensional.py): sin validar
_PARAMS_DIPOLO_3D = [
    Parametro('largo_brazo', 'Largo de cada brazo del dipolo [mm]', 22, 3, 300, 0.1),
    Parametro('forma', 'Forma de los brazos', 1, 1, 2, 1, True, opciones={1: 'Bowtie (pajarita)', 2: 'Bowtie de Sierpinski'},
              ayuda='Bowtie: brazos triangulares; Sierpinski: triángulos con huecos fractales'),
    Parametro('apertura', 'Apertura de la bowtie [°]', 70, 30, 120, 1, ayuda='Ángulo total de cada triángulo'),
    Parametro('iteracion_s', 'Iteración de Sierpinski', 2, 1, 5, 1, True, ayuda='Solo con «Bowtie de Sierpinski»'),
    Parametro('ancho_pista', 'Ancho de la línea de alimentación [mm]', 1.5, 0.15, 15, 0.05),
    Parametro('largo_alimentacion', 'Largo del boom (balun) [mm]', 20, 4, 200, 0.5),
    Parametro('ancho_boom', 'Ancho de la tira de masa del boom [mm]', 8, 4, 30, 0.5)]
_PARAMS_HELICE = [
    Parametro('diametro', 'Diámetro del cilindro [mm]', 8, 2, 60, 0.5),
    Parametro('vueltas', 'Vueltas', 6, 0.25, 40, 0.25),
    Parametro('sentido', 'Sentido de giro', 1, -1, 1, 2, True, opciones={1: 'A derechas', -1: 'A izquierdas'}),
    Parametro('ancho_pista', 'Ancho de la raya de flex [mm]', 0.8, 0.15, 5, 0.05),
    Parametro('ancho_placa', 'Ancho de la placa de masa [mm]', 40, 10, 400, 1),
    Parametro('largo_placa', 'Largo de la placa de masa [mm]', 40, 10, 400, 1)]
for _t3 in [
    TipoAntena('diedro', 'Dipolo en V (dos alas)',
               'Dipolo bowtie con los dos brazos doblados hacia arriba (tres placas soldadas en las bisagras): cambia el diagrama del dipolo.',
               'tridimensional',
               _PARAMS_DIPOLO_3D + [Parametro('angulo_v', 'Ángulo de cada ala respecto a la placa central [°]', 25, 0, 80, 1,
                                              ayuda='0 = dipolo plano; más ángulo, V más cerrada'),
                                    Parametro('bisagra', 'Distancia del centro a la bisagra [mm] (0 = automática)', 0, 0, 100, 0.5)],
               'largo_brazo', precision='±25 % (sin calibrar)'),
    TipoAntena('reflector_esquina', 'Reflector de esquina (dipolo + 2 placas)',
               'Dipolo bowtie delante de dos placas reflectoras unidas por el vértice: ~9–11 dBi sin red de alimentación. Tres placas.',
               'tridimensional',
               _PARAMS_DIPOLO_3D + [Parametro('apertura_diedro', 'Ángulo entre las placas reflectoras [°]', 90, 45, 150, 1,
                                              ayuda='90° es el clásico; menos ángulo, más ganancia y más ancho de reflector'),
                                    Parametro('separacion', 'Distancia del dipolo al vértice [mm]', 55, 10, 400, 0.5,
                                              ayuda='~0,5 λ en el aire con 90°'),
                                    Parametro('ancho_reflector', 'Ancho de cada placa reflectora (paralelo al dipolo) [mm]', 150, 20, 800, 1),
                                    Parametro('largo_reflector', 'Largo de cada placa reflectora [mm]', 110, 20, 800, 1)],
               'largo_brazo', precision='±25 % (sin calibrar)'),
    TipoAntena('array_fase', 'Array de 2 dipolos bowtie con línea de retardo',
               'Dos dipolos bowtie en el mismo eje, cada uno con su línea de 50 Ω desde un solo conector (T con transformador λ/4); una rama lleva un meandro '
               'de retardo y el haz se inclina hacia ese dipolo, como una sectorial con inclinación fija (en simulación no se inclina).', 'dipolo',
               [Parametro('largo_brazo', 'Largo de cada brazo de los dipolos [mm]', 25, 3, 300, 0.1),
                Parametro('forma', 'Forma de los brazos', 1, 1, 2, 1, True, opciones={1: 'Bowtie (pajarita)', 2: 'Bowtie de Sierpinski'},
                          ayuda='Bowtie: brazos triangulares; Sierpinski: triángulos con huecos fractales'),
                Parametro('apertura', 'Apertura de la bowtie [°]', 50, 20, 100, 1, ayuda='Ángulo total de cada triángulo'),
                Parametro('iteracion_s', 'Iteración de Sierpinski', 2, 1, 5, 1, True, ayuda='Solo con «Bowtie de Sierpinski»'),
                Parametro('separacion', 'Distancia entre los centros de los dos dipolos [mm]', 70, 10, 600, 0.5,
                          ayuda='~0,5–0,7 λ en el aire. Con menos, los brazos se tocan; con más, aparecen lóbulos laterales'),
                Parametro('desfase', 'Desfase entre los dos dipolos [°]', 40, -120, 120, 1,
                          ayuda='Positivo: retarda al dipolo de arriba (el más lejano al conector) y el haz se inclina hacia él; negativo: hacia el otro. 0 = en fase, haz perpendicular al eje. '
                                'sen(inclinación) = desfase·λ/(360·separación)'),
                Parametro('ancho_pista', 'Ancho de la punta de los brazos [mm]', 1.5, 0.15, 15, 0.05),
                Parametro('largo_alimentacion', 'Largo de la línea con tira de masa hasta cada dipolo [mm]', 20, 10, 200, 0.5,
                          ayuda='Hace de boom/balun de cada dipolo (~λg/4); el meandro del retardo va en este tramo. Con 30 mm no adaptaba (−3 dB): con 20 mm sí'),
                Parametro('ancho_boom', 'Ancho de la tira de masa [mm]', 8, 4, 30, 0.5),
                Parametro('separacion_reflector', 'Separación placa–reflector [λ0]', 0.25, 0.1, 0.4, 0.005,
                          ayuda='Solo con reflector. Aire entre la cara inferior y el reflector (~λ/4: el dipolo ve su imagen en fase)'),
                Parametro('margen_reflector', 'Reflector más grande que la placa, por lado [λ0]', 0.2, 0.0, 1.0, 0.01),
                Parametro('reflector', 'Reflector', 0, 0, 1, 1, True,
                          opciones={0: 'Sin reflector (radia por las dos caras)', 1: 'Con reflector (directivo)'},
                          ayuda='Reflector trasero para el haz perpendicular a la placa (retardo ~0° y separación ~0,5 λ). No sirve con el haz en el plano. Se exporta como segunda placa')],
               'largo_brazo', precision='±25 % (sin calibrar)'),
    TipoAntena('helice_normal', 'Hélice de modo normal en flex',
               'Monopolo helicoidal de λ/4 de hilo sobre una placa de masa: una tira de flex enrollada en un tubo. Compacta a 868 MHz.',
               'tridimensional', _PARAMS_HELICE + [Parametro('altura', 'Altura de la hélice [mm]', 30, 3, 300, 0.5)],
               'altura', precision='±30 % (sin calibrar)'),
    TipoAntena('helice_cuadrifilar', 'Hélice cuadrifilar en flex (GPS)',
               'Cuatro brazos helicoidales de λ/4 en una tira de flex enrollada: polarización circular para GPS L1. Solo geometría, 3D y tira; no se simula aquí.',
               'tridimensional', [q for q in _PARAMS_HELICE if q.nombre != 'vueltas'] +
               [Parametro('vueltas', 'Vueltas de cada brazo', 0.5, 0.25, 4, 0.25), Parametro('altura', 'Altura de la hélice [mm]', 30, 3, 300, 0.5)],
               'altura', precision='±30 % (sin calibrar)'),
    TipoAntena('yagi_bibanda', 'Yagi bibanda (2,4 + 5,8 GHz en una placa)',
               'Dos Yagi con boom en la misma placa, que comparten la línea de 50 Ω: la de la banda baja manda en el tamaño y la de la alta va justo delante. '
               'Elementos rectos; a la banda alta, los elementos de la baja pueden deformar el haz.', 'yagi',
               [q for q in CATALOGO['yagi_boom'].parametros
                if q.nombre in ('largo_brazo', 'ancho_pista', 'ancho_boom', 'largo_alimentacion', 'factor_reflector', 'separacion_reflector',
                                'directores', 'separacion_director', 'factor_director', 'reduccion_director')] +
               [Parametro('razon_bandas', 'Razón entre la banda alta y la baja', 2.375, 1.5, 4.0, 0.005,
                           ayuda='5800/2441,75 = 2,375 para 2,4 y 5,8 GHz'),
                Parametro('ancho_pista_alto', 'Ancho de los elementos de la banda alta [mm]', 0.8, 0.15, 10, 0.05),
                Parametro('factor_brazo_alto', 'Corrección del largo de los brazos de la banda alta', 1.0, 0.7, 1.3, 0.01,
                           ayuda='1 = el brazo de la banda baja dividido por la razón; se afina simulando'),
                Parametro('separacion_bandas', 'Del dipolo bajo al reflector de la banda alta [mm]', 3.0, 1.0, 60, 0.5),
                Parametro('directores_alto', 'Directores de la banda alta', 1, 0, 6, 1, True)],
               'largo_brazo', precision='±25 % (sin calibrar)'),
    TipoAntena('yagi_cruz', 'Yagi en cruz (dos placas encajadas)',
               'Dos Yagi con boom que se cruzan en perpendicular: la horizontal lleva una ranura por la que entra la vertical desde delante. Cada una con su '
               'conector; con ~90° de retardo entre los dos dipolos da polarización circular hacia delante. No se simula desde la interfaz (dos puertos).',
               'tridimensional',
               list(CATALOGO['yagi_boom'].parametros) +
               [Parametro('separacion_b', 'Del dipolo de la placa horizontal al fondo de la ranura [mm]', 3.0, 0.5, 100, 0.5,
                          ayuda='Fija cuánto queda por delante el dipolo de la placa vertical (el retardo entre los dos)'),
                Parametro('largo_alimentacion_b', 'Del conector al reflector en la placa vertical [mm]', 4.0, 4, 60, 0.5)],
               'largo_brazo', precision='±25 % (sin calibrar)'),
]:
    CATALOGO[_t3.clave] = _t3
# valores por defecto: hélice normal para 2,4 GHz (el cable de 31 mm da 2,4 GHz: 2 vueltas de 4 mm y 18 mm de alto); cuadrifilar para GPS L1 (D 32 mm, ¼ de vuelta, 12,5 mm de alto, a izquierdas = RHCP en el modelo: la simulada del 28-11)
CATALOGO['helice_normal'].parametros = [replace(q, defecto={'diametro': 4, 'vueltas': 2, 'altura': 18}[q.nombre]) if q.nombre in ('diametro', 'vueltas', 'altura') else q
                                        for q in CATALOGO['helice_normal'].parametros]
CATALOGO['helice_cuadrifilar'].parametros = [replace(q, defecto={'diametro': 32, 'altura': 12.5, 'vueltas': 0.25, 'sentido': -1}[q.nombre])
                                             if q.nombre in ('diametro', 'altura', 'vueltas', 'sentido') else q
                                             for q in CATALOGO['helice_cuadrifilar'].parametros]


_P_LINEA = [Parametro('ancho_pista', 'Ancho de los elementos [mm]', 1.5, 0.3, 15, 0.05),
            Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω hasta los elementos [mm]', 12, 4, 200, 0.5),
            Parametro('ancho_boom', 'Ancho de la tira de masa bajo la línea [mm]', 8, 4, 30, 0.5)]
for _t4 in [
    TipoAntena('dipolo_plegado', 'Dipolo plegado',
               'Un lazo de media onda cerrado: el conductor alimentado y otro paralelo unidos por los extremos (el de arriba en la cara inferior, con una vía en un extremo). '
               'Impedancia ~290 Ω, que un transformador λ/4 baja a 50 Ω; más banda que el dipolo recto.', 'dipolo',
               [Parametro('largo', 'Largo del dipolo [mm]', 47.5, 5, 500, 0.1),
                Parametro('separacion', 'Separación entre los dos conductores [mm]', 5, 2, 60, 0.5,
                          ayuda='Entre ejes. Más separación, menos impedancia y más banda'),
                Parametro('z_transformador', 'Impedancia del transformador λ/4 [Ω]', 120, 60, 200, 1,
                          ayuda='√(50 Ω · impedancia del lazo): ~120 Ω para un lazo de ~290 Ω')] + _P_LINEA,
               'largo', precision='±25 % (sin calibrar)'),
    TipoAntena('dipolo_bigotes', 'Dipolo de bigotes (abanico)',
               'Un dipolo con 3 o 5 brazos por lado que salen del mismo punto, como los bigotes de un gato: el central recto y los demás más abiertos y curvados, '
               'simétrico en los dos ejes. Un abanico de hilos se parece a un bowtie: más banda que el dipolo fino, en menos espacio. Valores por defecto: el mejor diseño simulado a 2,4 GHz en FR4 '
               '(5 bigotes, pista de 2,3 mm; comprobado con malla fina).', 'dipolo',
               [Parametro('largo_brazo', 'Largo de cada bigote [mm]', 22.5082, 3, 300, 0.1,
                          ayuda='Largo de pista de cada bigote (el central, recto, mide justo esto). Fija la frecuencia: más largo, más baja'),
                Parametro('brazos', 'Bigotes por lado', 5, 2, 6, 1, opciones={2: '2 (uno arriba y otro abajo, sin el central)', 3: '3 (uno arriba y otro abajo del central)', 4: '4 (dos arriba y dos abajo, sin el central)', 5: '5 (dos arriba y dos abajo del central)', 6: '6 (tres arriba y tres abajo, sin el central)'},
                          ayuda='Con más bigotes el abanico se parece más a un bowtie macizo, pero se acoplan entre sí'),
                Parametro('abanico', 'Apertura del abanico en la base [°]', 22.6009, 0, 120, 1,
                          ayuda='Ángulo con el que salen los bigotes más exteriores (el central sale recto). 0 = todos arrancan paralelos'),
                Parametro('curvatura', 'Curvatura del bigote más exterior [°]', 77.5365, 0, 120, 1,
                          ayuda='Cuánto gira, a lo largo de su pista, el bigote más exterior alejándose del eje; los demás giran proporcionalmente menos y el central nada'),
                Parametro('perfil', 'Forma de la curva del bigote', 0, 0, 4, 1,
                          opciones={0: 'Lineal (arco redondo)', 1: 'Polinomio (potencia)', 2: 'Exponencial', 3: 'Logarítmica', 4: 'Recto (sin curvar)'},
                          ayuda='Cómo se reparte el giro a lo largo del bigote. Lineal: arco circular. Potencia y exponencial: recto al principio y curva al final (gancho). '
                                'Logarítmica: curva pronto y luego se endereza'),
                Parametro('exponente', 'Exponente de la curva', 2.0, 0.2, 6.0, 0.1, True,
                          ayuda='Fuerza del perfil: en potencia, el exponente (2 = parábola, 3 = cúbica; < 1 curva pronto); en exponencial y logarítmica, cuánto se aleja de lineal. Sin efecto con perfil lineal'),
                Parametro('largo_exterior', 'Largo del bigote exterior frente al central', 0.8779, 0.4, 2.0, 0.05,
                          ayuda='1 = todos igual de largos (banda ancha). Distinto de 1: los bigotes se escalonan y cada uno resuena en una frecuencia (multibanda)'),
                Parametro('largo_intermedio', 'Largo de los bigotes intermedios frente al central (solo con 5)', 0.0, 0.0, 2.0, 0.05, True,
                          ayuda='Con 5 bigotes por lado, largo de los dos intermedios. 0 = a medio camino entre el central y el exterior')] + _P_LINEA,
               'largo_brazo', precision='±30 % (sin calibrar)'),
    TipoAntena('superdirectiva', 'Superdirectiva de dos tiras',
               'Un dipolo excitado y, a unos 0,1–0,15 λ delante, una tira parásita cargada con una bobina o un condensador en su centro: unos 4,5–5,5 dBi '
               'en menos de la mitad de espacio que una Yagi. A cambio, la impedancia de entrada '
               'sale baja, la banda es estrecha (~1–2 %) y el diagrama es sensible a la carga. Con la carga inductiva (por defecto) el parásito hace de reflector y el haz sale hacia −y, '
               'alejándose de él; con una carga capacitiva sale hacia +y (hacia el parásito).', 'dipolo',
               [Parametro('largo', 'Largo del dipolo excitado [mm]', 45.3248, 5, 500, 0.1),
                Parametro('factor_parasito', 'Largo del parásito frente al excitado', 0.8, 0.7, 1.3, 0.01,
                          ayuda='Menos de 1: el parásito es más corto y hace de director (haz hacia él). Más de 1: hace de reflector'),
                Parametro('separacion', 'Separación entre las dos tiras [mm]', 30, 2, 120, 0.1,
                          ayuda='~0,25 λ a 2,4 GHz (el óptimo con la carga inductiva). Más junta = más ganancia teórica, impedancia más baja, banda más estrecha y más pérdidas'),
                Parametro('carga_X', 'Reactancia de carga del parásito [Ω]', 60, -300, 300, 1,
                          ayuda='Positiva: bobina en serie en el centro del parásito. Negativa: condensador. 0: tira continua sin componente (Yagi de dos elementos). '
                                'El valor es a la frecuencia de diseño (el programa da los nH o pF)'),
                Parametro('componentes', 'Tamaño del componente de carga', 0, 0, 1, 1, True,
                          opciones={0: '0603 (fácil de soldar)', 1: '0402'})] + _P_LINEA,
               'largo', precision='±30 % (sin calibrar)'),
    TipoAntena('yagi_supergain', 'Yagi supergain (directores muy juntos)',
               'Un dipolo excitado y de 1 a 4 directores a solo 0,08–0,15 λ unos de otros (una Yagi normal los separa 0,25–0,35 λ): más ganancia por longitud de boom a costa de impedancia baja '
               'y banda estrecha. Los directores pueden ir continuos o cargados con una bobina o un condensador en el centro. El haz sale hacia los directores (+y).', 'dipolo',
               [Parametro('largo', 'Largo del dipolo excitado [mm]', 46.5, 5, 500, 0.1),
                Parametro('parasitos', 'Número de directores', 2, 1, 4, 1, opciones={1: '1', 2: '2', 3: '3', 4: '4'},
                          ayuda='Cada director añade ganancia pero también largo de placa y más sensibilidad a las medidas'),
                Parametro('factor_parasito', 'Largo del primer director frente al excitado', 0.897, 0.7, 1.3, 0.01,
                          ayuda='Menos de 1: director. Más de 1: sería reflector'),
                Parametro('conicidad', 'Largo de cada director frente al anterior', 0.82, 0.8, 1.1, 0.005,
                          ayuda='1 = todos iguales. Menos de 1: los directores se acortan hacia delante, como en una Yagi normal'),
                Parametro('separacion', 'Separación entre elementos consecutivos [mm]', 16.9, 2, 120, 0.1,
                          ayuda='~0,125 λ a 2,4 GHz. Una Yagi normal: 0,25–0,35 λ'),
                Parametro('carga_X', 'Reactancia de carga de cada director [Ω]', -65, -300, 300, 1,
                          ayuda='0: directores continuos. Positiva: bobina en serie en el centro de cada uno. Negativa: condensador. A la frecuencia de diseño'),
                Parametro('componentes', 'Tamaño del componente de carga', 0, 0, 1, 1, True,
                          opciones={0: '0603 (fácil de soldar)', 1: '0402'})] + _P_LINEA,
               'largo', precision='±30 % (sin calibrar)'),
    TipoAntena('huygens_planar', 'Fuente de Huygens planar (dipolo + bucle)',
               'Un dipolo eléctrico excitado y, delante, un bucle parásito (dipolo magnético) cargado con una bobina o un condensador: sus campos se suman por un lado y se '
               'restan por el otro y dan un diagrama en cardioide (unos 4–5 dBi) con muy poco tamaño. Hacia dónde sale el haz (+y o −y) depende del signo de la carga. '
               'Con el bucle parásito y la carga inductiva por defecto sale hacia +y; el bucle conectado (Egyptian axe) no funciona en simulación.', 'dipolo',
               [Parametro('largo', 'Largo del dipolo excitado [mm]', 48.3559, 5, 500, 0.1),
                Parametro('conexion', 'Bucle', 0, 0, 1, 1,
                          opciones={0: 'Parásito, con componente de carga', 1: 'Conectado al dipolo (Egyptian axe), cerrado por un solape entre caras'},
                          ayuda='Parásito: un anillo aparte delante del dipolo con una bobina o un condensador en su lado superior. Conectado: el bucle cuelga de las puntas de los '
                                'brazos y se cierra con un condensador de placas paralelas formado por el solape de las dos caras (sin componente)'),
                Parametro('ancho_bucle', 'Ancho del bucle parásito [mm]', 23.915, 6, 300, 0.1,
                          ayuda='A lo largo del dipolo. Con el alto da el área del bucle: más área, más momento magnético. Con el bucle conectado vale el largo del dipolo'),
                Parametro('alto_bucle', 'Alto del bucle [mm]', 15.3365, 4, 200, 0.1,
                          ayuda='Con el ancho fija el área del bucle y, con ella, cuánto momento magnético aporta'),
                Parametro('separacion', 'Separación del dipolo al borde cercano del bucle [mm]', 20, 2, 120, 0.1,
                          ayuda='Solo con el bucle parásito'),
                Parametro('carga_X', 'Reactancia de carga del bucle [Ω]', 150, -300, 300, 1,
                          ayuda='Positiva: bobina en serie en su lado superior. Negativa: condensador (el bucle resuena cuando su inductancia se compensa). 0: bucle cerrado. '
                                'Solo con el bucle parásito'),
                Parametro('solape', 'Solape entre las dos caras del bucle conectado [mm]', 5, 1, 40, 0.1,
                          ayuda='Con el bucle conectado: cuánto se cruzan las dos barras superiores. Más solape = más capacidad (~0,03 pF/mm en FR4 de 1,6 mm) y el bucle resuena más bajo'),
                Parametro('componentes', 'Tamaño del componente de carga', 0, 0, 1, 1, True,
                          opciones={0: '0603 (fácil de soldar)', 1: '0402'})] + _P_LINEA,
               'largo', precision='±35 % (sin calibrar)'),
    TipoAntena('bucles_superdirectivos', 'Par de bucles superdirectivo',
               'El equivalente magnético de la superdirectiva de dos tiras: un bucle rectangular excitado y, delante a 0,1–0,15 λ, otro bucle parásito cargado con una bobina o un condensador. '
               'El bucle excitado se cierra por un solape entre las dos caras (un condensador de placas paralelas). Los momentos magnéticos van en z y el haz sale hacia el parásito (+y). No funciona en simulación (R de entrada de unos 2 Ω): se deja por si alguien lo prueba con otro sustrato.', 'dipolo',
               [Parametro('ancho_bucle', 'Ancho del bucle excitado [mm]', 12, 4, 300, 0.1,
                          ayuda='Con el alto y el solape fija la frecuencia de resonancia del bucle: más grande o más solape, más baja'),
                Parametro('alto_bucle', 'Alto de los bucles [mm]', 10, 4, 200, 0.1,
                          ayuda='Los dos bucles miden lo mismo de alto; con el ancho fijan el área y la inductancia'),
                Parametro('solape', 'Solape de cierre del bucle excitado [mm]', 4, 1, 40, 0.1,
                          ayuda='Cuánto se cruzan las barras superiores de las dos caras. Más solape = más capacidad (~0,03 pF/mm en FR4 de 1,6 mm)'),
                Parametro('separacion', 'Separación entre los dos bucles, de centro a centro [mm]', 16, 4, 150, 0.1,
                          ayuda='~0,125 λ a 2,4 GHz. Debe superar el alto del bucle más el ancho de pista y 0,4 mm'),
                Parametro('factor_parasito', 'Ancho del bucle parásito frente al excitado', 1.0, 0.5, 1.5, 0.01,
                          ayuda='Menos de 1: el parásito resuena más alto y hace de director; más de 1, de reflector'),
                Parametro('carga_X', 'Reactancia de carga del bucle parásito [Ω]', 0, -300, 300, 1,
                          ayuda='Positiva: bobina en serie en su barra superior. Negativa: condensador. 0: anillo cerrado'),
                Parametro('componentes', 'Tamaño del componente de carga', 0, 0, 1, 1, True,
                          opciones={0: '0603 (fácil de soldar)', 1: '0402'})] + _P_LINEA,
               'ancho_bucle', precision='±35 % (sin calibrar)'),
    TipoAntena('array_superdirectivo', 'Array superdirectivo de dos dipolos alimentados',
               'Dos dipolos paralelos a 0,1–0,15 λ alimentados a la vez desde un conector con una T y dos ramas de 100 Ω; la rama del dipolo de delante rodea al primero y lleva el retardo de fase '
               '(~180° − 360·d/λ). Con el reflector (por defecto) el haz sale perpendicular a la placa y los valores por defecto son los de 4 dipolos en PTFE ZYF265D de 1,52 mm '
               '(haz a ~20° del cénit); en FR4 la eficiencia baja al 60 %. En el plano (sin reflector, haz hacia +y) no funciona en simulación.', 'dipolo',
               [Parametro('largo', 'Largo de cada dipolo [mm]', 50.4939, 5, 500, 0.1),
                Parametro('elementos', 'Número de dipolos en línea', 4, 2, 4, 1,
                          ayuda='2: T con dos ramas. 3 o 4: ramas sucesivas que salen del tronco, cada una con su retardo (k·desfase). Techo teórico de ganancia ~N². Con 3 o 4 la placa crece por las vueltas de las ramas y z_rama debería ser 50·N Ω'),
                Parametro('columnas', 'Columnas de dipolos', 1, 1, 2, 1,
                          ayuda='2: dos columnas de dipolos alimentadas por una T de dos líneas de 100 Ω (4 filas × 2 columnas = 8 dipolos con elementos = 4). En simulación el S11 no baja de −8 dB'),
                Parametro('espejo', 'Segunda columna reflejada (con λg/2)', 0, 0, 2, 1,
                          ayuda='Solo con 2 columnas. 0: la segunda columna es la primera trasladada (la separación mínima es grande, por los lazos). 1: es su imagen especular, con los lazos hacia fuera y los brazos hacia el centro. 2: imagen especular con los lazos hacia el centro (el lado de la red de alimentación) y los brazos hacia fuera. En 1 y 2 la corriente de una columna va invertida y se compensa con λg/2 de línea de más (el nodo de la T se desplaza λg/4)'),
                Parametro('separacion_columnas', 'Separación entre columnas [mm] (0 = automática)', 0, 0, 300, 0.5,
                          ayuda='Solo con 2 columnas. 0 = el mínimo si no se reflejan, ~λ0/2 si se reflejan. Si se pide menos que el mínimo, se sube'),
                Parametro('separacion', 'Separación entre dipolos contiguos [mm]', 68.6064, 3, 120, 0.1,
                          ayuda='~0,125 λ a 2,4 GHz. Con 3 o 4 dipolos tiene que ser mayor que el ancho de la tira de masa más el de los brazos'),
                Parametro('desfase', 'Retraso entre dipolos contiguos [°]', 37.9262, 0, 360, 1,
                          ayuda='Fase de la corriente de cada dipolo respecto al anterior (el siguiente va hacia +y). Para un haz hacia +y: ~180° − 360·separación/λ (135° a 0,125 λ); con 180° + 360·separación/λ el haz sale hacia −y. El largo de las ramas se calcula para dar este retardo'),
                Parametro('z_rama', 'Impedancia de las ramas [Ω]', 100, 50, 150, 1,
                          ayuda='Las ramas en paralelo deberían dar 50 Ω en el tronco: 100 Ω con dos dipolos. Con tres o cuatro, 100 Ω da 33 o 25 Ω (aceptable); 150 Ω daría líneas de ~0,2 mm en FR4 de 1,6 mm, casi imposibles de fabricar'),
                Parametro('ancho_pista', 'Ancho de los brazos [mm]', 1.5, 0.3, 15, 0.05),
                Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω hasta el primer dipolo [mm]', 20, 6, 200, 0.5),
                Parametro('ancho_boom', 'Ancho de la tira de masa [mm]', 8, 4, 30, 0.5),
                Parametro('separacion_reflector', 'Separación placa–reflector [λ0]', 0.25, 0.1, 0.4, 0.005,
                          ayuda='Solo con reflector. Aire entre la cara inferior y el reflector (~λ/4: el dipolo ve su imagen en fase)'),
                Parametro('margen_reflector', 'Reflector más grande que la placa, por lado [λ0]', 0.2, 0.0, 1.0, 0.01),
                Parametro('reflector', 'Reflector', 1, 0, 1, 1, True,
                          opciones={0: 'Sin reflector (radia por las dos caras)', 1: 'Con reflector (directivo)'},
                          ayuda='Reflector trasero para el haz perpendicular a la placa (retardo ~0° y separación ~0,5 λ). No sirve con el haz en el plano. Se exporta como segunda placa')],
               'largo', precision='±30 % (sin calibrar)'),
    TipoAntena('moxon', 'Moxon (rectángulo directivo)',
               'Dos elementos doblados en rectángulo, el excitado y un reflector, con las colas enfrentadas: unos 6 dBi con muy buena relación delante/atrás en una placa '
               'compacta. El haz sale hacia el elemento excitado (+y).', 'dipolo',
               [Parametro('ancho', 'Ancho del rectángulo [mm]', 45.3, 5, 500, 0.1),
                Parametro('cola_excitado', 'Cola del elemento excitado [mm]', 5.2, 0.5, 100, 0.1),
                Parametro('hueco', 'Hueco entre las colas [mm]', 2.8, 0.5, 50, 0.1,
                          ayuda='~0,03 λ: acoplo entre el excitado y el reflector'),
                Parametro('cola_reflector', 'Cola del reflector [mm]', 5.9, 0.5, 100, 0.1),
                Parametro('z_transformador', 'Impedancia del transformador λg/4 [Ω] (0 = sin)', 0, 0, 80, 0.5,
                          ayuda='El Moxon en FR4 da 15–25 Ω: un tramo λg/4 de √(50·R) Ω junto al dipolo lo lleva a 50 Ω'),
                Parametro('ancho_excitado', 'Ancho de pista del elemento excitado [mm] (0 = el general)', 0, 0, 10, 0.05, True),
                Parametro('ancho_reflector', 'Ancho de pista del reflector [mm] (0 = el general)', 0, 0, 10, 0.05, True),
                Parametro('angulo_colas', 'Inclinación de las colas hacia el eje [°]', 0, -30, 30, 0.5, True,
                          ayuda='0 = colas rectas. Positivo: las puntas de las colas se acercan al eje; el hueco entre ellas se mide en vertical'),
                Parametro('director', 'Director delante del excitado', 0, 0, 1, 1, True,
                          opciones={0: 'Sin director', 1: 'Con un director (solo con la alimentación por detrás)'},
                          ayuda='Una barra aislada delante del dipolo: más ganancia a costa de placa más larga'),
                Parametro('largo_director', 'Largo del director [mm] (0 = 0,95 × el ancho)', 0, 0, 200, 0.1, True),
                Parametro('separacion_director', 'Separación del director al excitado [mm]', 15.0, 2, 60, 0.1, True),
                Parametro('alimentacion', 'Alimentación', 0, 0, 1, 1, True,
                          opciones={0: 'Por detrás (la masa de la línea toca el reflector)',
                                    1: 'Frontal (reflector aislado; el haz sale hacia el conector)'},
                          ayuda='En el Moxon de cable el reflector no está unido a nada. Con la alimentación por detrás, la tira de masa de la '
                                'línea cruza el reflector y lo une al brazo izquierdo; la frontal pone el dipolo junto al conector y el reflector aislado detrás.')] + _P_LINEA,
               'ancho', escala_conjunta=('cola_excitado', 'hueco', 'cola_reflector'), precision='±25 % (sin calibrar)'),
    TipoAntena('lpda', 'Log-periódica de dipolos',
               'Una fila de dipolos antipodales cuyo largo crece con la distancia al conector, sobre una línea de dos caras: directiva (~6–8 dBi) y de banda ancha '
               '(más de una octava). El haz sale hacia los dipolos pequeños, o sea hacia el conector. Placa alargada.', 'dipolo',
               [Parametro('largo_brazo', 'Largo del brazo mayor [mm]', 34.8, 4, 400, 0.1),
                Parametro('elementos', 'Número de dipolos', 7, 3, 16, 1, True, ayuda='Más dipolos, más banda y placa más larga'),
                Parametro('tau', 'Razón τ entre elementos', 0.88, 0.7, 0.97, 0.01, ayuda='Más cerca de 1, más ganancia y más elementos para la misma banda'),
                Parametro('sigma', 'Separación relativa σ', 0.16, 0.05, 0.3, 0.01, ayuda='Distancia entre elementos = 2σ · su largo total')] + _P_LINEA,
               'largo_brazo', precision='±25 % (sin calibrar)'),
    TipoAntena('antena_ranura', 'Antena de ranura',
               'Una ranura de media onda en el plano de masa, alimentada por una microstrip que la cruza y acaba en un stub abierto. Radia por las dos caras, '
               'con polarización lineal.', 'plano',
               [Parametro('largo_ranura', 'Largo de la ranura [mm]', 44.4, 5, 500, 0.1),
                Parametro('ancho_ranura', 'Ancho de la ranura [mm]', 3, 0.5, 30, 0.1),
                Parametro('largo_stub', 'Largo del stub tras la ranura [mm]', 17, 2, 200, 0.5),
                Parametro('desplazamiento', 'Desplazamiento de la línea respecto al centro [mm]', 0, -100, 100, 0.5,
                          ayuda='Mueve el punto de alimentación hacia el extremo de la ranura: baja la impedancia'),
                Parametro('lado_masa', 'Lado de la masa (en largos de ranura)', 2.2, 1.2, 5, 0.1)],
               'largo_ranura', precision='±25 % (sin calibrar)'),
    TipoAntena('espiral', 'Espiral de Arquímedes',
               'Dos brazos en espiral, uno por cada cara, alimentados en el centro por un coaxial: polarización circular y banda ancha, radia por las dos caras '
               '(un sentido de giro en cada una).', 'plano',
               [Parametro('radio', 'Radio exterior [mm]', 27.75, 3, 300, 0.25),
                Parametro('ancho_pista', 'Ancho del brazo [mm]', 1.0, 0.2, 10, 0.05),
                Parametro('hueco', 'Hueco entre brazos [mm]', 1.0, 0.2, 10, 0.05),
                Parametro('sentido', 'Sentido de giro de la espiral', 0, 0, 1, 1, True, opciones={0: 'Antihorario', 1: 'Horario'}),
                Parametro('bobina_nH', 'Bobina en serie en el conector [nH] (0 = sin)', 3.5, 0, 50, 0.1,
                          ayuda='A 2,4 GHz y radio de 27,7 mm la espiral queda capacitiva (Z ≈ 40 − j52 Ω): 3,3–3,6 nH la adaptan a −19 dB')],
               'radio', precision='±30 % (sin calibrar)'),
    TipoAntena('torniquete', 'Torniquete (dipolos cruzados)',
               'Dos dipolos cruzados de largos distintos alimentados a la vez por un coaxial en el centro: el desfase de ~90° sale de la diferencia de largo y da '
               'polarización circular (GPS) sin red de fase. Radia por las dos caras.', 'plano',
               [Parametro('largo', 'Largo del brazo [mm]', 22.6, 3, 300, 0.1),
                Parametro('asimetria', 'Asimetría entre los dos dipolos', 0.08, -0.3, 0.3, 0.01,
                          ayuda='Un dipolo mide L(1 + a) y el otro L(1 − a). El signo elige el sentido de giro'),
                Parametro('ancho_pista', 'Ancho de los brazos [mm]', 2.0, 0.3, 15, 0.1),
                Parametro('lado_centro', 'Lado del cuadrado central [mm]', 4.5, 4.2, 20, 0.1)],
               'largo', precision='±30 % (sin calibrar)'),
]:
    CATALOGO[_t4.clave] = _t4

_P_MARGEN = Parametro('margen_masa', 'Margen de masa alrededor [mm]', 8, 2, 60, 0.5)
for _t5 in [
    TipoAntena('monopolo_uwb', 'Monopolo plano de banda ancha (UWB)',
               'Un disco, elipse u octógono sobre una masa parcial, alimentado por una microstrip: cubre de ~2,4 a más de 8 GHz con una sola pieza y '
               'radia casi como un monopolo (omnidireccional).', 'dipolo',
               [Parametro('radio', 'Radio horizontal del radiador [mm]', 14, 2, 150, 0.25),
                Parametro('relacion', 'Relación alto/ancho del radiador', 1.0, 0.5, 1.8, 0.05,
                          ayuda='1 = disco; más de 1 = elipse alargada, menos de 1 = achatada'),
                Parametro('hueco', 'Hueco entre la masa y el radiador [mm]', 1.0, 0.3, 8, 0.1,
                          ayuda='Es lo que más ajusta la adaptación en toda la banda'),
                Parametro('largo_masa', 'Largo de la masa bajo la línea [mm]', 15, 5, 80, 0.5),
                Parametro('ancho_placa', 'Ancho de la masa [mm]', 36, 10, 250, 0.5),
                Parametro('forma', 'Forma del radiador', 0, 0, 2, 1, True, opciones={0: 'Disco o elipse', 1: 'Octógono', 2: 'Rectángulo biselado'})],
               'radio', precision='±25 % (sin calibrar)'),
    TipoAntena('uwb_cpw', 'Monopolo UWB con línea coplanar (CPW)',
               'Un disco, elipse o rectángulo biselado alimentado por una línea coplanar: la tira y las dos masas van en la misma cara y la de abajo queda vacía. '
               'Más compacta que la microstrip (de ~1,7 a 6 GHz en 70 × 40 mm en la bibliografía); el chaflán de las masas ajusta la banda alta. '
               'No se simula todavía (falta el puerto coplanar).', 'dipolo',
               [Parametro('radio', 'Radio horizontal del radiador [mm]', 12, 2, 150, 0.25),
                Parametro('relacion', 'Relación alto/ancho del radiador', 1.0, 0.5, 1.8, 0.05,
                          ayuda='1 = disco; más de 1 = elipse alargada, menos de 1 = achatada'),
                Parametro('hueco', 'Hueco entre la masa y el radiador [mm]', 0.8, 0.3, 8, 0.1,
                          ayuda='Es lo que más ajusta la adaptación en toda la banda'),
                Parametro('largo_masa', 'Largo de las masas laterales [mm]', 12, 4, 80, 0.5),
                Parametro('ancho_masa', 'Ancho de cada masa lateral [mm]', 12, 3, 120, 0.5,
                          ayuda='Las dos masas laterales hacen de plano de tierra: más anchas bajan algo la frecuencia inferior'),
                Parametro('chaflan', 'Chaflán de las masas junto al radiador [mm]', 3, 0, 20, 0.25,
                          ayuda='Un chaflán mayor mejora la banda alta; una pared recta la deja con huecos sin adaptar'),
                Parametro('ancho_tira', 'Ancho de la tira central [mm]', 3.0, 0.5, 8, 0.1,
                          ayuda='El hueco de la línea de 50 Ω se calcula con este ancho'),
                Parametro('forma', 'Forma del radiador', 0, 0, 1, 1, True, opciones={0: 'Disco o elipse', 1: 'Rectángulo biselado'})],
               'radio', precision='±30 % (sin calibrar)'),
    TipoAntena('parche_cp', 'Parche circular (doble alimentación)',
               'Parche cuadrado alimentado por dos bordes contiguos con una línea λ/4 más larga en uno: polarización circular de verdad (GPS, Iridium), '
               'sin cortar esquinas. La banda de razón axial es estrecha.', 'plano',
               [Parametro('lado', 'Lado del parche [mm]', 29, 3, 400, 0.1),
                Parametro('z_ramas', 'Impedancia de las dos ramas [Ω]', 100, 60, 150, 1, ayuda='Dos ramas de 100 Ω en paralelo dan 50 Ω en la T'),
                Parametro('muesca', 'Profundidad de las muescas [mm] (0 = estimada)', 0, 0, 100, 0.1),
                Parametro('hueco_muesca', 'Hueco de las muescas [mm]', 0.6, 0.2, 5, 0.1),
                Parametro('separacion_te', 'Distancia de la T a las esquinas [mm]', 4, 2, 40, 0.5),
                Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω hasta la T [mm]', 12, 4, 100, 0.5),
                _P_MARGEN,
                Parametro('factor_meandro', 'Largo del meandro de retardo (× λg/4)', 1.0, 0.3, 2.5, 0.05, True,
                          ayuda='1 = un cuarto de longitud de onda de retardo (90°); la razón axial mejor puede pedir otro valor porque las dos entradas no son iguales'),
                Parametro('sentido', 'Lado con el meandro de retardo', 0, 0, 1, 1, True, opciones={0: 'Izquierdo (un sentido de giro)', 1: 'Derecho (el contrario)'})],
               'lado', precision='±15 % (sin calibrar)'),
    TipoAntena('array_serie', 'Array de parches en serie',
               'Varios parches en fila unidos por líneas estrechas, con los centros a λg: radian en fase hacia delante y dan ~10–12 dBi con una sola '
               'línea, sin red de reparto. Banda estrecha.', 'plano',
               [Parametro('largo', 'Largo de cada parche [mm]', 28.6, 3, 400, 0.1),
                Parametro('ancho', 'Ancho de cada parche [mm]', 37, 3, 400, 0.1),
                Parametro('elementos', 'Número de parches', 4, 2, 10, 1, True),
                Parametro('paso', 'Separación entre centros (en λg)', 1.0, 0.8, 1.3, 0.01),
                Parametro('ancho_enlace', 'Ancho de la línea entre parches [mm]', 0.6, 0.15, 6, 0.05),
                Parametro('muesca', 'Profundidad de la muesca de entrada [mm] (0 = estimada)', 0, 0, 100, 0.1),
                Parametro('hueco_muesca', 'Hueco de la muesca [mm]', 0.6, 0.2, 5, 0.1),
                Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω [mm]', 12, 4, 100, 0.5),
                _P_MARGEN],
               'largo', precision='±15 % (sin calibrar)'),
    TipoAntena('antena_siw', 'Ranuras en guía SIW',
               'Una guía de onda hecha con dos filas de vías en la propia placa, con ranuras alternadas en la cara superior: ganancia alta con poca pérdida '
               '(más útil a 5,8 GHz o más). Muchas vías.', 'plano',
               [Parametro('ancho_guia', 'Ancho de la guía entre filas de vías [mm]', 39, 5, 300, 0.25),
                Parametro('elementos', 'Número de ranuras', 4, 2, 12, 1, True),
                Parametro('largo_ranura', 'Largo de cada ranura [mm]', 30, 3, 200, 0.5),
                Parametro('ancho_ranura', 'Ancho de las ranuras [mm]', 1.5, 0.4, 8, 0.1),
                Parametro('desplazamiento', 'Desplazamiento de las ranuras del eje [mm]', 4, 0.5, 60, 0.5, ayuda='Más desplazamiento, más radiación por ranura'),
                Parametro('paso_via', 'Paso entre vías [mm]', 2.0, 1.0, 4, 0.1),
                Parametro('ancho_taper', 'Ancho final del taper [mm]', 10, 3, 80, 0.5),
                Parametro('largo_taper', 'Largo del taper [mm]', 15, 4, 100, 0.5),
                Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω [mm]', 12, 4, 100, 0.5),
                Parametro('margen_masa', 'Margen alrededor de la guía [mm]', 4, 2, 40, 0.5)],
               'ancho_guia', precision='±20 % (sin calibrar)'),
    TipoAntena('bobina_nfc', 'Bobina RFID de 13,56 MHz (NFC / HF)',
               'Una espiral plana cuadrada con su condensador de sintonía: el acoplo con el lector es inductivo (campo cercano), no radiado. Se calcula (inductancia, Q, '
               'condensador, alcance), no se simula con openEMS.', 'plano',
               [Parametro('forma', 'Forma de la bobina', 0, 0, 3, 1, True, opciones={0: 'Cuadrada', 1: 'Rectangular', 2: 'Redonda', 3: 'Octogonal'},
                          ayuda='Rectangular: usa el lado y el alto (una bobina de tarjeta). Redonda y octogonal: el lado es el diámetro (en la octogonal, de vértice a vértice)'),
                Parametro('lado', 'Lado exterior de la bobina (o diámetro) [mm]', 40, 5, 300, 0.5),
                Parametro('alto', 'Alto exterior (solo rectangular) [mm]', 40, 5, 300, 0.5),
                Parametro('placa', 'Forma de la placa', 0, 0, 2, 1, True, opciones={0: 'Rectángulo ajustado', 1: 'Tarjeta de crédito (85,6 × 54 mm)', 2: 'Redonda ajustada'},
                          ayuda='La tarjeta ISO 7810 ID-1 lleva las esquinas redondeadas de 3,18 mm; la bobina se centra en ella y los terminales quedan a su izquierda'),
                Parametro('vueltas', 'Número de vueltas', 5, 1, 40, 1, True),
                Parametro('ancho_pista', 'Ancho de la pista [mm]', 0.5, 0.15, 5, 0.05),
                Parametro('separacion', 'Hueco entre pistas [mm]', 0.3, 0.15, 5, 0.05),
                Parametro('condensador_pF', 'Condensador de sintonía [pF]', 62, 0, 3000, 1,
                          ayuda='Condensador montado en paralelo con la bobina para resonar a la frecuencia de diseño; la lista de resultados da el valor E24 más cercano'),
                Parametro('margen', 'Margen de la placa alrededor [mm]', 3, 1, 30, 0.5)],
               'lado', precision='±10 % (fórmula de Mohan, sin medir)'),
    TipoAntena('etiqueta_uhf', 'Etiqueta RFID UHF (868/915 MHz)',
               'Un dipolo con meandros y un bucle de adaptación, de una sola cara, con el hueco del chip en el centro: la impedancia no es de 50 Ω, '
               'sino el conjugado de la del chip. Da el coeficiente de transferencia de potencia y el alcance de lectura.', 'plano',
               [Parametro('largo_brazo', 'Largo de cada brazo (tramo con meandros) [mm]', 20, 4, 150, 0.5),
                Parametro('amplitud', 'Altura de los meandros [mm]', 1.5, 0.2, 10, 0.1),
                Parametro('paso', 'Periodo de los meandros [mm]', 4, 1, 20, 0.25),
                Parametro('largo_bucle', 'Ancho del bucle de adaptación [mm]', 8, 3, 30, 0.25),
                Parametro('alto_bucle', 'Alto del bucle de adaptación [mm]', 3, 1, 15, 0.25),
                Parametro('hueco_chip', 'Hueco del chip [mm]', 1.0, 0.3, 5, 0.1),
                Parametro('ancho_pista', 'Ancho de la pista [mm]', 0.8, 0.15, 3, 0.05),
                Parametro('margen', 'Margen de la placa alrededor [mm]', 2, 1, 30, 0.5)],
               'largo_brazo', precision='±25 % (sin calibrar)'),
]:
    CATALOGO[_t5.clave] = _t5

# Parches con alimentación directa (sonda coaxial por detrás) y variantes de banda ancha y polarización circular (parches_directos.py, 09-12): sin validar
_P_SONDA = Parametro('posicion_sonda', 'Posición de la sonda desde el borde [mm] (0 = estimada)', 0, 0, 500, 0.1,
                     ayuda='Distancia de la sonda al borde radiante de abajo. 0 la calcula con la resistencia de borde (R(d) = R·cos²(πd/L) = 50 Ω); '
                           'más lejos del borde baja la resistencia, más cerca la sube')
_P_PARCHE = [Parametro('largo', 'Largo del parche (dimensión resonante) [mm]', 28.9, 3, 400, 0.1),
             Parametro('ancho', 'Ancho del parche [mm]', 37.4, 3, 400, 0.1)]
for _t6 in [
    TipoAntena('parche_sonda', 'Parche rectangular con sonda',
               'Parche rectangular alimentado por un coaxial que sube por detrás hasta el punto del parche donde la resistencia vale 50 Ω: sin línea que '
               'radie ni transformador. Directivo (~3,5 dBi en FR4 y ~7 dBi en PTFE), banda estrecha.', 'plano',
               _P_PARCHE + [_P_SONDA, _P_MARGEN], 'largo', escala_conjunta=('ancho',), precision='±8 % (modelo de línea de transmisión)'),
    TipoAntena('parche_disco', 'Parche circular (modo TM11)',
               'Disco que resuena en el modo TM11, alimentado por un coaxial por detrás a un radio donde la resistencia vale 50 Ω (a partir de una '
               'resistencia de borde supuesta). Polarización lineal.', 'plano',
               [Parametro('radio', 'Radio del parche [mm]', 16.7, 2, 200, 0.1),
                Parametro('r_borde', 'Resistencia de borde supuesta [Ω]', 200, 50, 600, 5,
                          ayuda='Un disco no tiene fórmula cerrada para la resistencia de borde (típicamente 150–300 Ω): simula una vez y mueve la sonda'),
                Parametro('posicion_sonda', 'Posición de la sonda desde el centro [mm] (0 = estimada)', 0, 0, 200, 0.1), _P_MARGEN],
               'radio', precision='±8 % (modelo de cavidad)'),
    TipoAntena('parche_cp_truncado', 'Parche de polarización circular (esquinas cortadas, sonda)',
               'Parche cuadrado con dos esquinas opuestas cortadas y un solo coaxial por detrás: los dos modos quedan a 90° y la polarización es circular. '
               'La banda de razón axial es estrecha (~1 %).', 'plano',
               [Parametro('lado', 'Lado del parche [mm]', 29.2, 3, 400, 0.1),
                Parametro('corte', 'Esquinas cortadas (fracción del lado; 0 = estimada)', 0, 0, 0.3, 0.005,
                          ayuda='Catetos c = a/√(2·Q0) (~11 % del lado en FR4 de 1,6 mm a 2,4 GHz): afínalo de 0,1 mm en 0,1 mm midiendo la razón axial'),
                Parametro('diagonal', 'Esquinas cortadas', 0, 0, 1, 1, True, opciones={0: 'Abajo-izquierda y arriba-derecha', 1: 'Abajo-derecha y arriba-izquierda'},
                          ayuda='Elige el sentido de giro (derecha o izquierda)'),
                _P_SONDA, _P_MARGEN], 'lado', precision='±8 % (modelo de línea de transmisión)'),
    TipoAntena('parche_casi_cuadrado', 'Parche casi cuadrado (circular, sonda en la diagonal)',
               'Parche de lados a(1 ± 1/(2·Q0)) con la sonda en la diagonal: la forma más sencilla de polarización circular con un solo coaxial.',
               'plano',
               [Parametro('lado', 'Lado medio del parche [mm]', 29.2, 3, 400, 0.1),
                Parametro('asimetria', 'Diferencia relativa entre lados (0 = estimada 1/(2·Q0))', 0, 0, 0.2, 0.001,
                          ayuda='Un lado mide a(1 + δ) y el otro a(1 − δ). Con FR4 de 1,6 mm a 2,4 GHz la diferencia es de solo ~0,8 mm: la tolerancia de fabricación pesa mucho'),
                Parametro('diagonal', 'Diagonal de la sonda', 0, 0, 1, 1, True, opciones={0: 'Abajo-izquierda', 1: 'Abajo-derecha'}, ayuda='Elige el sentido de giro'),
                _P_SONDA, _P_MARGEN], 'lado', precision='±8 % (modelo de línea de transmisión)'),
    TipoAntena('parche_u', 'Parche con ranura en U (sonda)',
               'Parche con una ranura en U en su centro y un coaxial por dentro de la U: la segunda resonancia ensancha la banda al 15–30 % con sustratos gruesos; '
               'con FR4 de 1,6 mm la mejora es pequeña.', 'plano',
               _P_PARCHE + [Parametro('k_ranura', 'Largo de la ranura (× λ0/(2√((εr+1)/2)))', 1.0, 0.5, 1.6, 0.02),
                            Parametro('ancho_ranura', 'Ancho de la ranura [mm]', 1.5, 0.3, 10, 0.1),
                            Parametro('ancho_u', 'Ancho exterior de la U (fracción del ancho del parche)', 0.45, 0.2, 0.8, 0.01),
                            Parametro('base', 'Distancia de la base de la U al borde de la sonda (fracción del largo)', 0.25, 0.1, 0.6, 0.01),
                            _P_SONDA, _P_MARGEN], 'largo', escala_conjunta=('ancho',), precision='±10 % (modelo de línea de transmisión)'),
    TipoAntena('parche_e', 'Parche en E (sonda)',
               'Parche con dos ranuras paralelas que parten del borde radiante de arriba (forma de E): dos resonancias cercanas dan 20–30 % de banda con '
               'sustratos gruesos.', 'plano',
               [Parametro('largo', 'Largo del parche [mm]', 27.5, 3, 400, 0.1),
                Parametro('ancho', 'Ancho del parche [mm]', 37.4, 3, 400, 0.1),
                Parametro('largo_ranura', 'Largo de las ranuras (fracción del largo del parche)', 0.5, 0.2, 0.85, 0.01),
                Parametro('pos_ranura', 'Posición de las ranuras (fracción del ancho, desde el eje)', 0.2, 0.08, 0.4, 0.01),
                Parametro('ancho_ranura', 'Ancho de las ranuras [mm]', 1.5, 0.3, 10, 0.1),
                _P_SONDA, _P_MARGEN], 'largo', escala_conjunta=('ancho',), precision='±10 % (modelo de línea de transmisión)'),
    TipoAntena('parche_gap', 'Parche con parásito acoplado por el borde (sonda o muesca)',
               'Un parche excitado y otro parásito un 4 % más largo, pegado a su borde radiante: dos resonancias solapadas ensanchan la banda (~2 % frente a ~1 %). '
               'Se alimenta con sonda o con muesca.', 'plano',
               _P_PARCHE + [Parametro('factor_parasito', 'Largo del parásito (× el del excitado)', 1.04, 0.9, 1.3, 0.01),
                            Parametro('hueco_acople', 'Hueco entre los dos parches [mm]', 1.0, 0.2, 10, 0.1,
                                      ayuda='Más pequeño acopla más fuerte; si no, la respuesta muestra dos mínimos separados'),
                            Parametro('alimentacion', 'Alimentación', 0, 0, 1, 1, True, opciones={0: 'Sonda (coaxial por detrás)', 1: 'Muesca (línea microstrip desde abajo)'}),
                            Parametro('hueco_muesca', 'Hueco de la muesca [mm]', 0.5, 0.2, 5, 0.1),
                            Parametro('largo_alimentacion', 'Largo de la línea de 50 Ω (con muesca) [mm]', 12, 4, 100, 0.5),
                            _P_SONDA, _P_MARGEN], 'largo', escala_conjunta=('ancho',), precision='±10 % (modelo de línea de transmisión)'),
    TipoAntena('parche_triangular', 'Parche triangular equilátero (sonda)',
               'Triángulo equilátero con la sonda en su eje: un 45 % del área de un parche cuadrado. Polarización lineal.', 'plano',
               [Parametro('lado', 'Lado del triángulo [mm]', 38.3, 3, 500, 0.1),
                Parametro('posicion_sonda', 'Posición de la sonda desde la base [mm] (0 = un tercio de la altura)', 0, 0, 400, 0.1,
                          ayuda='No hay fórmula cerrada para los 50 Ω de un triángulo: se parte del tercio de la altura y se mueve simulando'),
                _P_MARGEN], 'lado', precision='±10 % (modelo de cavidad)'),
    TipoAntena('parche_corto', 'Parche de λ/4 con vías (mitad de área)',
               'Un borde del parche, con una fila de vías a masa, es una pared eléctrica: el parche resuena con la mitad de largo (la mitad de área), '
               'con menos ganancia y menos banda. Alimentado con coaxial.', 'plano',
               [Parametro('largo', 'Largo del parche, del borde abierto a las vías [mm]', 14.5, 2, 200, 0.1),
                Parametro('ancho', 'Ancho del parche [mm]', 37.4, 3, 400, 0.1),
                Parametro('paso_via', 'Paso entre las vías [mm]', 2.6, 1.0, 10, 0.05,
                          ayuda='Menos de λg/20 para que la fila sea una pared; no menos de 1 mm para taladrar de 0,3 mm'),
                _P_SONDA, _P_MARGEN], 'largo', escala_conjunta=('ancho',), precision='±10 % (modelo de línea de transmisión)'),
    TipoAntena('ranura_anular', 'Ranura anular alimentada por microstrip',
               'Un anillo sin cobre en el plano de masa, de circunferencia media λ0/√εe, alimentado por una microstrip que lo cruza y acaba en un stub abierto '
               'de λg/4. Radia por las dos caras con polarización lineal.', 'plano',
               [Parametro('radio', 'Radio medio del anillo [mm]', 14.3, 2, 200, 0.1),
                Parametro('ancho_ranura', 'Ancho del anillo [mm]', 2.0, 0.4, 20, 0.1),
                Parametro('largo_stub', 'Largo del stub tras el cruce [mm]', 16.7, 2, 200, 0.5),
                _P_MARGEN], 'radio', precision='±25 % (sin calibrar)'),
]:
    CATALOGO[_t6.clave] = _t6


GRUPO_AJUSTE = {**{_c: 'sin_ajuste' for _c in parches_directos.TIPOS}, 'ranura_anular': 'sin_ajuste', 'bobina_nfc': 'sin_ajuste', 'etiqueta_uhf': 'sin_ajuste', 'monopolo_uwb': 'sin_ajuste', 'uwb_cpw': 'sin_ajuste', 'parche_cp': 'sin_ajuste', 'array_serie': 'sin_ajuste', 'antena_siw': 'sin_ajuste', 'dipolo_plegado': 'sin_ajuste', 'dipolo_bigotes': 'sin_ajuste', 'superdirectiva': 'sin_ajuste', 'yagi_supergain': 'sin_ajuste', 'huygens_planar': 'sin_ajuste', 'bucles_superdirectivos': 'sin_ajuste', 'array_superdirectivo': 'sin_ajuste', 'moxon': 'sin_ajuste', 'lpda': 'sin_ajuste', 'antena_ranura': 'sin_ajuste', 'espiral': 'sin_ajuste', 'torniquete': 'sin_ajuste', 'array_fase': 'sin_ajuste', 'diedro': 'sin_ajuste', 'reflector_esquina': 'sin_ajuste', 'yagi_cruz': 'sin_ajuste', 'yagi_bibanda': 'sin_ajuste', 'helice_normal': 'sin_ajuste', 'helice_cuadrifilar': 'sin_ajuste',
                'monopolo_recto': 'monopolo_pista', 'monopolo_meandro': 'monopolo_pista',
                'monopolo_koch': 'monopolo_pista', 'monopolo_hilbert': 'monopolo_pista', 'monopolo_flecha': 'sin_ajuste',
                'monopolo_sierpinski': 'monopolo', 'jpole': 'jpole', 'jpole_koch': 'jpole', 'yagi_koch': 'yagi',
                'yagi_boom': 'sin_ajuste',
                'parche_rectangular': 'parche_rect', 'parche_minkowski': 'parche', 'parche_circular': 'sin_ajuste', 'parche_ranura': 'sin_ajuste', 'parche_apilado': 'sin_ajuste', 'ifa': 'sin_ajuste', 'pifa': 'sin_ajuste', 'ila': 'sin_ajuste', 'mifa': 'sin_ajuste', 'monopolo_bibanda': 'sin_ajuste', 'dipolo_sleeve': 'sin_ajuste', 'vivaldi': 'sin_ajuste', 'colineal_dipolos': 'sin_ajuste', 'array_parches': 'array',
                'panel_dipolos': 'sin_ajuste', 'dipolo': 'sin_ajuste', 'dipolo_bowtie': 'sin_ajuste', 'colineal_coco': 'sin_ajuste',
                'colineal_franklin': 'sin_ajuste', 'bucle': 'bucle'}

# Medidas secundarias que escalan con λ0. Sus valores por defecto están pensados para F_REFERENCIA;
# con 'escalado' = 1, dimensionar las pone a defecto·λ0(f)/λ0(F_REFERENCIA). No se escalan: los
# parámetros fractales (iteración, ángulo, profundidad, orden, vueltas), los fijados por la
# impedancia con el grosor del FR4 (líneas de 50 Ω, transformadores, ramas del balun de la
# quasi-Yagi), los de fabricación o del conector (margen al borde, largo hasta el SMA) ni los
# ligados al grosor del sustrato (margen de masa de los parches, bajada de la red del array).
# Escalar las pistas también acelera la simulación a baja frecuencia: la malla la fija la pista
# más estrecha y el paso de tiempo, la celda más pequeña.
F_REFERENCIA = 2441.75e6
_MASA = ('ancho_placa', 'largo_masa')
ESCALABLES = {
    'monopolo_recto': ('ancho_pista',) + _MASA,
    'monopolo_meandro': ('ancho_pista', 'tramo_inicial') + _MASA,
    'monopolo_koch': ('ancho_pista',) + _MASA,
    'monopolo_flecha': _MASA,           # la pista va con la base (escala_conjunta)
    'monopolo_hilbert': _MASA,          # pista y separación van con el lado (escala_conjunta), no con λ
    'monopolo_sierpinski': ('cuello',) + _MASA,
    'parche_rectangular': ('largo_alimentacion',),
    'parche_minkowski': ('largo_alimentacion',),
    'parche_circular': ('largo_alimentacion',),
    'parche_ranura': ('largo_alimentacion', 'ranura_hueco'),
    'parche_apilado': ('largo_alimentacion', 'parasito_hueco'),
    'ifa': ('ancho_pista', 'ancho_corto', 'altura', 'separacion_toma') + _MASA,
    'pifa': ('ancho_pista', 'ancho_corto', 'altura', 'separacion_toma') + _MASA,
    'parche_u': ('ancho_ranura',),
    'parche_e': ('ancho_ranura',),
    'parche_gap': ('hueco_acople', 'hueco_muesca', 'largo_alimentacion'),
    'ranura_anular': ('ancho_ranura', 'largo_stub'),
    'ila': ('ancho_pista', 'altura') + _MASA,
    'mifa': ('ancho_pista', 'ancho_corto', 'altura', 'separacion_toma', 'amplitud', 'paso') + _MASA,
    'monopolo_bibanda': ('ancho_pista', 'separacion') + _MASA,
    'dipolo_sleeve': ('ancho_pista',) + _MASA,
    'vivaldi': ('largo_alimentacion',),
    'colineal_dipolos': ('ancho_brazo', 'largo_entrada', 'separacion_patas'),
    'yagi_koch': ('ancho_pista', 'alto_cps', 'largo_balun', 'ancho_rodeo') + _MASA,
    'yagi_boom': ('ancho_pista', 'separacion_plegado'),
    'yagi_cruz': ('ancho_pista', 'separacion_plegado'),
    'yagi_bibanda': ('ancho_pista', 'ancho_pista_alto'),
    'array_parches': ('largo_alimentacion',),
    'panel_dipolos': ('ancho_dipolo',),
    'jpole':('ancho_pista', 'hueco'),
    'jpole_koch': ('ancho_pista', 'hueco'),
    # el boom del dipolo es su balun (~λg/4); su ancho y las tiras del COCO van con el grosor del FR4
    'dipolo': ('ancho_pista', 'hueco', 'largo_alimentacion'),
    'dipolo_bowtie': ('ancho_pista', 'hueco', 'largo_alimentacion', 'ancho_flecha'),
    'array_fase': ('separacion', 'largo_alimentacion', 'ancho_pista'),
    'dipolo_plegado': ('separacion', 'largo_alimentacion', 'ancho_pista'),
    'dipolo_bigotes': ('largo_alimentacion', 'ancho_pista'),
    'superdirectiva': ('separacion', 'largo_alimentacion', 'ancho_pista'),
    'yagi_supergain': ('separacion', 'largo_alimentacion', 'ancho_pista'),
    'huygens_planar': ('ancho_bucle', 'alto_bucle', 'separacion', 'largo_alimentacion', 'ancho_pista'),
    'bucles_superdirectivos': ('alto_bucle', 'separacion', 'largo_alimentacion', 'ancho_pista'),
    'array_superdirectivo': ('separacion', 'largo_alimentacion', 'ancho_pista'),
    'moxon': ('largo_alimentacion', 'ancho_pista'),
    'lpda': ('largo_alimentacion', 'ancho_pista'),
    'antena_ranura': ('ancho_ranura', 'largo_stub'),
    'espiral': ('ancho_pista', 'hueco', 'bobina_nH'),
    'torniquete': ('ancho_pista',),
    'monopolo_uwb': ('hueco', 'largo_masa', 'ancho_placa'),
    'uwb_cpw': ('hueco', 'largo_masa', 'ancho_masa', 'chaflan'),
    'antena_siw': ('largo_ranura', 'ancho_ranura', 'desplazamiento', 'ancho_taper', 'largo_taper'),
    'colineal_franklin': ('ancho_pista', 'hueco_horquilla') + _MASA,
    'bucle': ('lado', 'ancho_pista') + _MASA,
}
PARAM_ESCALADO = Parametro('escalado', 'Medidas secundarias (pistas, huecos, masa…)', 1, 0, 1, 1, True,
                           opciones={0: 'Manuales', 1: 'Proporcionales a λ (referencia 2,4 GHz)'},
                           ayuda='Al ajustar a otra frecuencia, las pistas, huecos y demás medidas se escalan '
                                 'con la longitud de onda: el diseño se mantiene y la simulación es más rápida')


def escalar_secundarios(clave, p, f_obj):
    """Pone las medidas de ESCALABLES[clave] a su valor por defecto escalado con λ0 (en el sitio)."""
    k = F_REFERENCIA/f_obj
    for par in CATALOGO[clave].parametros:
        if par.nombre in ESCALABLES.get(clave, ()):
            p[par.nombre] = round(min(max(par.defecto*k, par.minimo), par.maximo), 2)
    return p


for _t in CATALOGO.values():
    # Forma de la placa: los monopolos y la Yagi usan además el margen al borde; en parches y
    # arrays el borde lo fija el margen de masa
    _t.parametros = _t.parametros + (PARAMS_CONTORNO if _t.familia in ('monopolo', 'yagi', 'jpole', 'dipolo', 'colineal', 'vivaldi', 'bucle')
                                     else [] if _t.familia in ('panel', 'plano')      # rectangular, con los taladros (o circular, o cuadrada)
                                     else PARAMS_CONTORNO[:1]) + [PARAM_ESCALADO]
    # J-pole y panel van con coaxial soldado; la COCO, con SMA (el IPEX no encaja con sus dos tiras)
    if _t.familia not in ('jpole', 'panel') and _t.clave not in ('colineal_coco', 'espiral', 'torniquete', 'bobina_nfc', 'etiqueta_uhf') \
            and not (_t.clave in parches_directos.TIPOS and _t.clave != 'parche_gap'):
        _t.parametros = _t.parametros + [PARAM_CONECTOR]
    _t.parametros = _t.parametros + ajuste.parametros_para(GRUPO_AJUSTE[_t.clave])
    if _t.familia in ('yagi', 'panel'):
        _t.parametros = _t.parametros + PARAMS_ALIGERADO
    if _t.clave in integracion.TIPOS:
        _t.parametros = _t.parametros + integracion.PARAMETROS
# el bucle sin red en π casi no adapta (R de entrada de pocos ohmios): sale con el ajuste y la red activados
CATALOGO['bucle'].parametros = [replace(q, defecto=1) if q.nombre == 'ajuste' else q for q in CATALOGO['bucle'].parametros]


def _marcar_integrada(a, p):
    """Datos de la placa anfitriona en `info` y avisos de una antena integrada."""
    x0, y0, x1, y1 = a.zona_libre.bounds
    a.info['integrada'] = True
    a.info['zona_antena_mm'] = [round(x1 - x0, 2), round(y1 - y0, 2)]
    a.info['posicion_antena'] = integracion.POSICIONES[int(p.get('posicion', 0))]
    d = integracion.importada(p)
    if d:
        from . import importar_kicad
        from shapely import affinity
        a.info['placa_importada'] = d.get('nombre') or tr('placa importada')
        _, cobre = importar_kicad.desde_dato(d)
        en_zona = affinity.translate(cobre, a.contorno.bounds[0], 0).intersection(a.zona_libre).area
        if en_zona > 0.5:
            a.info.setdefault('avisos', []).append(
                tr('Tienes cobre de tu placa en la zona de antena ({0:.1f} mm²): no se ha usado como masa, pero hay que retirarlo en tu diseño '
                   '(pistas, pads y rellenos en todas las capas).', en_zona))


def _aligerar(a, p):
    """Abre en el contorno las ventanas de `geometria.ventanas_aligerado` (lejos del cobre de las dos caras,
    de los taladros y del conector). La simulación pone aire en ellas y la exportación las fresa."""
    evitar = list(a.taladros)
    if a.puerto.get('tipo') == 'pasante':
        evitar.append((*a.puerto['alimentacion'], a.puerto.get('taladro_mm', 2.0)))
    bx, by = a.puerto['borde']
    evitar.append((bx, by, 16.0))                       # el SMA y su soldadura
    cobre = unary_union([a.cobre('F.Cu'), a.cobre('B.Cu')])
    ventanas = g.ventanas_aligerado(a.contorno, cobre, p['margen_aligerado'], p['nervio'], evitar)
    if ventanas:
        antes = a.contorno.area
        a.contorno = a.contorno.difference(unary_union(ventanas))
        a.info['ventanas_aligerado'] = len(ventanas)
        a.info['fr4_quitado_%'] = round(100*(1 - a.contorno.area/antes), 1)
    else:
        a.info.setdefault('avisos', []).append(tr('Recortes: no cabe ninguna ventana con ese margen y ese nervio.'))


def sustrato(nombre=None):
    """Sustrato por nombre: uno de la tabla o uno personalizado (`materiales.nombre_personalizado`)."""
    return sustrato_por_nombre(nombre or SUSTRATO_POR_DEFECTO)


def generar(clave, parametros=None, nombre_sustrato=None):
    tipo = CATALOGO[clave]
    p = tipo.defectos()
    p.update(parametros or {})
    s = sustrato(nombre_sustrato)
    if s.capas > 2 and not (tipo.familia == 'monopolo' and integracion.activa(p, clave)):
        raise ValueError(tr('El sustrato de 4 capas solo vale con una antena integrada en una placa (ifa, monopolo recto, de Koch o en meandro): '
                            'en el resto de tipos la masa está en la cara inferior.'))
    if tipo.familia == 'monopolo':
        a = _generar_monopolo(tipo, p, s)
        if clave in ('ifa', 'pifa', 'mifa'):
            lg = largo_masa_monopolo(p, _longitud_equivalente(clave, p), clave)
            a.vias = [(-p['separacion_toma'], lg - PROFUNDIDAD_CORTO/2)]
            if clave == 'ifa' and int(p.get('multibanda', 0) or 0) == 1:
                bibanda.ifa_dos_ramas(a, p, a.puerto['alimentacion'][1])
        if integracion.activa(p, clave):
            _marcar_integrada(a, p)
    elif clave == 'yagi_boom':
        a = directivas.generar_yagi_boom(p, s, eps_eff_monopolo(s.er))
    elif clave == 'yagi_bibanda':
        a = directivas.generar_yagi_bibanda(p, s, eps_eff_monopolo(s.er))
    elif clave == 'panel_dipolos':
        a = directivas.generar_panel_dipolos(p, s, eps_eff_monopolo(s.er))
    elif tipo.familia == 'yagi':
        a = directivas.generar_yagi(p, s, eps_eff_monopolo(s.er))
    elif tipo.familia == 'bucle':
        a = bucle.generar(p, s, clave)
    elif tipo.familia == 'jpole':
        a = jpole.generar(dict(p, _clave=clave), s, eps_eff_monopolo(s.er))
        if clave == 'jpole' and int(p.get('multibanda', 0) or 0) == 1:
            bibanda.jpole_unida(a, p)
    elif clave in ('dipolo', 'dipolo_bowtie'):
        a = dipolos.generar_dipolo(p, s, eps_eff_monopolo(s.er))
    elif clave == 'array_fase':
        a = arrays_fase.generar_array_fase(p, s, eps_eff_monopolo(s.er))
    elif clave in planares.TIPOS:
        a = getattr(planares, 'generar_' + planares.TIPOS[clave])(p, s, eps_eff_monopolo(s.er))
    elif clave == 'diedro':
        a = tridimensional.generar_diedro(p, s, eps_eff_monopolo(s.er))
    elif clave == 'reflector_esquina':
        a = tridimensional.generar_reflector_esquina(p, s, eps_eff_monopolo(s.er))
    elif clave == 'yagi_cruz':
        a = tridimensional.generar_yagi_cruz(p, s, eps_eff_monopolo(s.er))
    elif clave == 'yagi_bibanda':
        a = directivas.generar_yagi_bibanda(p, s, eps_eff_monopolo(s.er))
    elif clave == 'helice_normal':
        a = tridimensional.generar_helice_normal(p, s, eps_eff_monopolo(s.er))
    elif clave == 'helice_cuadrifilar':
        a = tridimensional.generar_helice_cuadrifilar(p, s, eps_eff_monopolo(s.er))
    elif clave == 'vivaldi':
        a = dipolos.generar_vivaldi(p, s, eps_eff_monopolo(s.er))
    elif clave == 'colineal_dipolos':
        a = dipolos.generar_colineal_dipolos(p, s, eps_eff_monopolo(s.er))
    elif clave == 'colineal_coco':
        a = dipolos.generar_colineal_coco(p, s)
    elif clave == 'colineal_franklin':
        a = dipolos.generar_colineal_franklin(p, s, eps_eff_monopolo(s.er),
                                              largo_masa_monopolo(p, p['largo_elemento']/2))
    elif tipo.familia == 'array':
        mink = int(p['elemento']) == 1
        f_el = _f_parche(tipo, p, s)
        R = _parche_rectangular_dims(f_el, s)[4]
        a = directivas.generar_array(p, s, lambda: poligono_parche(mink, p), f_el, R)
    else:
        a = _generar_parche(tipo, p, s)
    if int(p.get('aligerado', 0)) == 1:
        _aligerar(a, p)
    if (p.get('z1') or p.get('z2') or p.get('z3')) and a.ajuste and a.ajuste.get('componentes') and tipo.familia != 'bucle':
        # F4.1: componentes de la red en π como elementos concentrados de la simulación (z1 serie, z2 y z3 a masa; ver ajuste.parse_componente)
        zs = [ajuste.parse_componente(p.get(k)) for k in ('z1', 'z2', 'z3')]
        a.vias = list(a.vias) + ajuste.montar_componentes(a.ajuste, *zs, a.puerto['ancho_linea'], p)
    if conector.tipo(p) == conector.IPEX and a.puerto.get('tipo') not in ('coaxial', 'pasante'):
        conector.aplicar_ipex(a, ancho_microstrip(50, s.er, s.h_linea))
    elif conector.tipo(p) == conector.COAX and a.puerto.get('tipo') not in ('coaxial', 'pasante'):
        a.puerto['conector'] = conector.COAX
    elif conector.tipo(p) == conector.PAD_RF and a.puerto.get('tipo') not in ('coaxial', 'pasante'):
        a.puerto['conector'] = conector.PAD_RF       # el cobre es el de la línea de 50 Ω hasta el borde; el pad y las vías se añaden al exportar
    f_est = estimar_f(clave, p, nombre_sustrato)
    a.info['f_estimada_MHz'] = round(f_est/1e6, 1)
    a.info['precision_estimacion'] = precision_estimacion(clave, p)
    bw = ancho_banda.estimar(a, f_est, s)
    a.info['ancho_banda_estimado'] = {'f_inf_MHz': round(bw['f_lo']/1e6, 1), 'f_sup_MHz': round(bw['f_hi']/1e6, 1),
                                      'MHz': round((bw['f_hi'] - bw['f_lo'])/1e6, 1),
                                      'porcentaje': round(100*bw['fbw'], 1)}
    a.info['sustrato'] = s.nombre
    if s.capas > 2:
        a.info['capas_cobre'] = int(s.capas)
    return a


MARGEN_BW = 1.5      # el ancho de banda estimado debe superar en este factor al necesario
                     # (tolerancias de εr, grosor y la propia estimación)


def _largo_parche_para(f_obj, p, clave, nombre_sustrato):
    """Largo L que da f_obj manteniendo el ancho W (bisección sobre el modelo)."""
    lo, hi = 3.0, 300.0
    for _ in range(60):
        mid = (lo + hi)/2
        if estimar_f(clave, dict(p, largo=mid), nombre_sustrato) > f_obj:
            lo = mid
        else:
            hi = mid
    return round((lo + hi)/2, 2)


def ajustar_ancho_banda(clave, f_obj, bw_necesario, parametros=None, nombre_sustrato=None):
    """Intenta que el ancho de banda estimado cubra bw_necesario (Hz) con margen MARGEN_BW.

    Monopolos/Yagi: ensancha la pista. Parches/arrays rectangulares: ensancha el parche
    (hasta 1,5 × el ancho óptimo). Siempre manteniendo la resonancia en f_obj.
    Devuelve (parámetros, mensaje).
    """
    tipo = CATALOGO[clave]
    p = dimensionar(clave, f_obj, parametros, nombre_sustrato)
    p.pop('_aviso', None)
    s = sustrato(nombre_sustrato)
    objetivo = MARGEN_BW*bw_necesario/f_obj

    def bw_de(q):
        a = generar(clave, q, nombre_sustrato)
        return ancho_banda.estimar(a, estimar_f(clave, q, nombre_sustrato), s)['fbw'], a

    fbw, a = bw_de(p)
    if fbw >= objetivo:
        return p, tr('Ya cubre la banda: {0:.1f} % estimado frente a {1:.1f} % necesario (con margen).', 100*fbw, 100*objetivo)
    candidatos = []
    if 'ancho_pista' in p:
        w0 = p['ancho_pista']
        candidatos = [('ancho_pista', round(w, 2)) for w in [w0*1.25**k for k in range(1, 12)] if w <= 5.0]
    elif clave == 'panel_dipolos':
        w0 = p['ancho_dipolo']
        candidatos = [('ancho_dipolo', round(w, 2)) for w in [w0*1.25**k for k in range(1, 10)] if w <= 15.0]
    elif clave == 'parche_rectangular' or (clave == 'array_parches' and int(p['elemento']) == 0):
        w0 = p['ancho']
        candidatos = [('ancho', round(w0*(1 + 0.05*k), 2)) for k in range(1, 11)]
    mejor = (fbw, p)
    for nombre, valor in candidatos:
        q = dict(p, **{nombre: valor})
        if nombre == 'ancho':
            q['largo'] = _largo_parche_para(f_obj, q, clave, nombre_sustrato)
        else:
            q = dimensionar(clave, f_obj, q, nombre_sustrato)
            q.pop('_aviso', None)
        fq, aq = bw_de(q)
        if (aq.info.get('solape_pistas') or 0) > 0.08:
            break                      # la pista ya no cabe sin pisarse
        if fq > mejor[0]:
            mejor = (fq, q)
        if fq >= objetivo:
            return q, (tr('Ancho de banda ampliado a {0:.1f} % ({1} = {2} mm), necesario {3:.1f} % con margen.', 100*fq, nombre.replace("_", " "), valor, 100*objetivo))
    fbw, q = mejor
    consejo = {'monopolo': tr('baja la iteración/orden, usa la masa λ/4 o un radiador más ancho (Sierpinski)'),
               'yagi': tr('usa dipolo recto (iteración 0) o menos directores'),
               'panel': tr('ensancha los brazos de los dipolos o separa más el reflector'),
               'parche': tr('usa un sustrato más grueso (o con menos εr, como RO4350B)'),
               'array': tr('usa un sustrato más grueso (o con menos εr, como RO4350B)'),
               'dipolo': tr('usa brazos rectos (iteración 0) o más anchos'),
               'vivaldi': tr('abre más la boca o alarga las aletas'),
               'colineal': tr('usa menos tramos o elementos (la banda se estrecha al añadirlos)')}.get(tipo.familia, tr('cambia el tamaño o la forma de los elementos'))
    if clave == 'parche_minkowski' or (clave == 'array_parches' and int(p['elemento']) == 1):
        consejo += ', o parches rectangulares (las muescas estrechan la banda)'
    return q, (tr('No llega: {0:.1f} % estimado frente a {1:.1f} % necesario (con margen). Para ganar ancho de banda: {2}.', 100*fbw, 100*objetivo, consejo))


RUTA_CALIBRACION = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'calibracion_estimaciones.json')


def _cargar_calibracion():
    try:
        with open(RUTA_CALIBRACION, encoding='utf-8') as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


CALIBRACION = _cargar_calibracion()


def clave_calibracion(clave, p):
    """En los tipos con iteración fractal se calibra cada iteración aparte: la geometría cambia mucho
    (el Minkowski de iteración 1 sale un 5 % bajo y el de iteración 3, un 38 % alto)."""
    if p is not None and 'iteracion' in p:
        return f"{clave}@it{int(p['iteracion'])}"
    return clave


def factor_calibracion(clave, f_hz, p=None):
    """f_simulada/f_fórmula del tipo a la frecuencia f (interpolado en log f entre las bandas con
    datos; fuera de ellas, el de la banda más cercana). 1 si no hay simulaciones de ese tipo (e
    iteración)."""
    c = CALIBRACION.get(clave_calibracion(clave, p))
    if not c:
        return 1.0
    puntos = sorted(c['puntos'])                       # [[f_MHz, factor], ...]
    x = math.log(f_hz/1e6)
    if x <= math.log(puntos[0][0]):
        return puntos[0][1]
    for (f0, k0), (f1, k1) in zip(puntos, puntos[1:]):
        if x <= math.log(f1):
            t = (x - math.log(f0))/(math.log(f1) - math.log(f0))
            return k0 + t*(k1 - k0)
    return puntos[-1][1]


def precision_estimacion(clave, p=None):
    c = CALIBRACION.get(clave_calibracion(clave, p))
    if not c:
        return CATALOGO[clave].precision
    if c.get('dispersion_%') is None:
        return tr('calibrada con {0} simulación{1} (sin datos de dispersión)', c['n'], 'es' if c['n'] > 1 else '')
    return tr('±{0:.0f} % (calibrada con {1} simulaciones)', max(c['dispersion_%'], 1.0), c['n'])


def estimar_f(clave, parametros, nombre_sustrato=None, calibrada=True):
    """Frecuencia de resonancia estimada; calibrada=False da la de la fórmula sola."""
    tipo = CATALOGO[clave]
    p = tipo.defectos()
    p.update(parametros or {})
    s = sustrato(nombre_sustrato)
    if clave == 'colineal_dipolos' and int(p.get('conexion', 0) or 0) == 1:
        # alternada: dipolos bowtie transversales: la estimación (y la calibración) del dipolo bowtie, no la de la colineal en serie
        return dipolos.f_alternada(p['largo_brazo'], s.er)                      # ajustada con las simulaciones del 16-11 (la del dipolo bowtie sobreestimaba ~1,5×)
    if clave in ('jpole', 'ifa') and int(p.get('multibanda', 0) or 0) == 1:
        # dos bandas: la banda baja sale de las simulaciones de antenas/bibanda.py (con la calibración de una banda saldría
        # un 10 % alta en la J-pole y un 11 % baja en la IFA, que lleva el brazo alargado)
        if clave == 'jpole':
            return bibanda.F_BAJA_REF*1e6*bibanda.JPOLE_RADIADOR_REF/p['largo_radiador']
        return estimar_f(clave, dict(p, multibanda=0, largo_brazo=p['largo_brazo']/bibanda.IFA_X_BRAZO), nombre_sustrato, calibrada)
    if tipo.familia == 'monopolo':
        f = _f_monopolo(tipo, p, s)
    elif clave == 'yagi_boom':
        f = directivas.estimar_f_yagi_boom(p, eps_eff_monopolo(s.er))
    elif clave == 'yagi_bibanda':
        f = directivas.estimar_f_yagi_bibanda(p, eps_eff_monopolo(s.er))
    elif clave == 'panel_dipolos':
        f = directivas.estimar_f_panel(p, eps_eff_monopolo(s.er))
    elif tipo.familia == 'yagi':
        f = directivas.estimar_f_yagi(p, eps_eff_monopolo(s.er))
    elif tipo.familia == 'bucle':
        f = bucle.estimar_f(p)
    elif tipo.familia == 'jpole':
        f = jpole.estimar_f(p, eps_eff_monopolo(s.er))
    elif clave in ('dipolo', 'dipolo_bowtie'):
        f = dipolos.estimar_f_dipolo(p, eps_eff_monopolo(s.er))
    elif clave == 'array_fase':
        f = arrays_fase.estimar_f_array_fase(p, nombre_sustrato)
    elif clave in planares.TIPOS:
        f = planares.estimar_f(clave, p, s.er, eps_eff_monopolo(s.er), s.h)
    elif clave == 'diedro':
        f = tridimensional.estimar_f_diedro(p, eps_eff_monopolo(s.er))
    elif clave == 'reflector_esquina':
        f = tridimensional.estimar_f_reflector(p, eps_eff_monopolo(s.er))
    elif clave == 'yagi_cruz':
        f = tridimensional.estimar_f_yagi_cruz(p, eps_eff_monopolo(s.er))
    elif clave == 'helice_normal':
        f = tridimensional.estimar_f_helice_normal(p)
    elif clave == 'helice_cuadrifilar':
        f = tridimensional.estimar_f_helice_cuadrifilar(p)
    elif clave == 'vivaldi':
        f = dipolos.estimar_f_vivaldi(p, eps_eff_monopolo(s.er))
    elif clave == 'colineal_dipolos':
        f = dipolos.estimar_f_colineal_dipolos(p, eps_eff_monopolo(s.er))
    elif clave == 'colineal_coco':
        f = dipolos.estimar_f_coco(p, s)
    elif clave == 'colineal_franklin':
        f = dipolos.estimar_f_franklin(p, eps_eff_monopolo(s.er))
    else:
        f = _f_parche(tipo, p, s)
    return f*factor_calibracion(clave, f, p) if calibrada else f


def dimensionar(clave, f_obj, parametros=None, nombre_sustrato=None, fijos=()):
    """Ajusta el parámetro de escala del tipo para que la estimación dé f_obj.

    En los parches cuadrados (Minkowski con ancho = largo) se escalan los dos.
    fijos: parámetros que el escalado con λ no toca (los que el usuario ya fijó: `simulacion.ajustar`
    pasa todos los recibidos, para no deshacer una masa manual de la interfaz o de un lote).
    """
    tipo = CATALOGO[clave]
    p = tipo.defectos()
    p.update(parametros or {})
    s = sustrato(nombre_sustrato)
    if int(p.get('escalado', 0)) == 1:
        guardados = {k: p[k] for k in fijos if k in p}
        escalar_secundarios(clave, p, f_obj)
        p.update(guardados)
    if clave in ('parche_rectangular', 'parche_ranura', 'parche_apilado') or (clave == 'array_parches' and int(p['elemento']) == 0):
        # si la simulación da f = k·f_fórmula, se diseña para f_obj/k
        W, L, *_ = _parche_rectangular_dims(f_obj/factor_calibracion(clave, f_obj, p), s)
        p['ancho'], p['largo'] = round(W, 2), round(L, 2)
        return p
    cuadrado = clave in ('parche_minkowski', 'parche_circular', 'array_parches') and abs(p['ancho'] - p['largo']) < 1e-6
    par = next(q for q in tipo.parametros if q.nombre == tipo.escala)
    proporciones = {k: p[k]/p[tipo.escala] for k in tipo.escala_conjunta}

    def con_escala(x):
        q = dict(p, **{tipo.escala: x})
        for k, r in proporciones.items():
            q[k] = r*x
        if cuadrado:
            q['ancho'] = x
        return q

    lo, hi = par.minimo, par.maximo
    for _ in range(60):                    # la frecuencia baja al crecer la escala
        mid = (lo + hi)/2
        if estimar_f(clave, con_escala(mid), nombre_sustrato) > f_obj:
            lo = mid
        else:
            hi = mid
    p = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in con_escala((lo + hi)/2).items()}
    f_conseguida = estimar_f(clave, p, nombre_sustrato)
    if abs(f_conseguida - f_obj)/f_obj > 0.01:
        p['_aviso'] = (tr('No se alcanza {0:.0f} MHz dentro de los límites de "{1}" (queda en {2:.0f} MHz): cambia otros parámetros.', f_obj/1e6, par.etiqueta, f_conseguida/1e6))
    return p


# Sierpinski de dos bandas: con apertura 85° e iteración 2 la segunda resonancia cae a ~3× la primera. Simulado (06-11,
# FR4 1,6 mm, sin centrar) con la banda alta en 2400–2483,5 MHz y la baja en:
#   868–870 MHz: altura 50,17 mm -> S11 −13,0 y −11,6 dB (malla de 0,7 mm)
#   902–928 MHz y 863–928 MHz: altura 49,7 mm -> S11 −10,0 y −9,7 dB
# Fuera de esas bandas se escala el tamaño de una banda con k_alto (sin simular).
MULTIBANDA_SIERPINSKI = {'apertura': 85, 'iteracion': 2, 'k_alto': 0.98}
MULTIBANDA_ALTURAS = ((860e6, 880e6, 50.17), (880e6, 930e6, 49.7))        # (f_min, f_max, altura [mm]) simuladas
_dimensionar_una_banda = dimensionar

# J-pole recta (08-11, GPU): con el hueco pequeño de antes (1 mm a 2,4 GHz) adapta mal (−7 dB); con un hueco mayor y la toma al 26 %
# del adaptador sí. Multiplicador del hueco que sale de ESCALABLES (1 mm a 2,4 GHz, escalado con λ), simulado y centrado:
#   868 MHz: ×5 (14,1 mm) -> S11 −12,9 dB, η 92 %, banda 841–879 MHz;  2,4 GHz: ×6 (6,0 mm) -> −10,9 dB, η 85 %, 2375–2491 MHz.
# Entre las dos se interpola en log f; fuera de ellas se usa el de la banda más cercana (1,2 GHz da −9,8 dB como mucho y
# 5,8 GHz no adapta). El largo del radiador sale de la calibración de `calibracion_estimaciones.json` con estos huecos.
JPOLE_HUECO = ((868e6, 5.0), (2441.75e6, 6.0))
JPOLE_TOMA = 0.26


def _multiplicador_hueco_jpole(f_obj):
    (f0, k0), (f1, k1) = JPOLE_HUECO
    if f_obj <= f0:
        return k0
    if f_obj >= f1:
        return k1
    t = (math.log(f_obj) - math.log(f0))/(math.log(f1) - math.log(f0))
    return k0 + t*(k1 - k0)


def _dimensionar_con_bandas(clave, f_obj, parametros=None, nombre_sustrato=None, fijos=()):
    """Ver `_dimensionar_una_banda`. El Sierpinski de dos bandas se ajusta a la banda baja con la apertura y la
    iteración fijas de MULTIBANDA_SIERPINSKI."""
    if clave == 'monopolo_sierpinski' and int((parametros or {}).get('multibanda', 0) or 0) == 1:
        q = dict(parametros, apertura=MULTIBANDA_SIERPINSKI['apertura'], iteracion=MULTIBANDA_SIERPINSKI['iteracion'])
        p = _dimensionar_una_banda(clave, f_obj, q, nombre_sustrato, fijos=tuple(fijos) + ('apertura', 'iteracion'))
        aviso = p.pop('_aviso', None)
        p['alto'] = round(MULTIBANDA_SIERPINSKI['k_alto']*p['alto'], 2)
        for f_min, f_max, alto in MULTIBANDA_ALTURAS:
            if f_min <= f_obj < f_max:
                p['alto'] = alto
        if aviso is not None:
            p['_aviso'] = aviso
        return p
    if clave == 'vivaldi' and int((parametros or {}).get('perfil', 0) or 0) in PERFILES_VIVALDI:
        p = _dimensionar_una_banda(clave, f_obj, parametros, nombre_sustrato, fijos=fijos)
        p.pop('_aviso', None)
        k = F_REFERENCIA/f_obj
        par = {q.nombre: q for q in CATALOGO[clave].parametros}
        for nombre, v in PERFILES_VIVALDI[int(p['perfil'])].items():
            if nombre in fijos:
                continue
            v = v*k if nombre in LONGITUDES_VIVALDI else v
            p[nombre] = round(min(max(v, par[nombre].minimo), par[nombre].maximo), 2)
        return p
    dos = clave in ('jpole', 'ifa') and int((parametros or {}).get('multibanda', 0) or 0) == 1
    # el tamaño de partida, el de una banda (la estimación de dos bandas ya incluye el alargado de la IFA)
    p = _dimensionar_una_banda(clave, f_obj, dict(parametros, multibanda=0) if dos else parametros, nombre_sustrato, fijos=fijos)
    if clave == 'bucle' and 'capacidad_pF' not in fijos and p['capacidad_pF'] < bucle.C_MINIMA_MONTADO_PF:
        # un anillo tan pequeño no lleva condensador (menos de 0,1 pF no existe): basta el hueco y se afina con el lado
        p['capacidad_pF'] = 0.0
        par_lado = next(q for q in CATALOGO['bucle'].parametros if q.nombre == 'lado')
        lo, hi = par_lado.minimo, par_lado.maximo
        for _ in range(60):                                 # la frecuencia baja al crecer el lado
            mid = (lo + hi)/2
            if estimar_f('bucle', dict(p, lado=mid), nombre_sustrato) > f_obj:
                lo = mid
            else:
                hi = mid
        p['lado'] = round((lo + hi)/2, 2)
    if dos:
        p['multibanda'] = 1
    if dos and int(p.get('escalado', 0)) == 1:
        # dos bandas: medidas de las pruebas bibanda (antenas/bibanda.py), escaladas con λ desde 868 MHz
        if clave == 'jpole':
            esc = p['ancho_pista']/bibanda.ANCHO_REF
            for k, v in (('largo_radiador', round(bibanda.JPOLE_RADIADOR_REF*esc, 2)), ('hueco', p['ancho_pista']),
                         ('toma', bibanda.JPOLE_TOMA), ('factor_adaptador', bibanda.JPOLE_FACTOR_ADAPTADOR)):
                if k not in fijos:
                    p[k] = v
        elif 'largo_brazo' not in fijos:
            p['largo_brazo'] = round(p['largo_brazo']*bibanda.IFA_X_BRAZO, 2)
        return p
    if clave == 'jpole' and int(p.get('escalado', 0)) == 1:
        # hueco y toma de la J-pole recta calibrados por simulación; lo que el usuario fija (`fijos`) no se toca
        par = next(q for q in CATALOGO['jpole'].parametros if q.nombre == 'hueco')
        if 'hueco' not in fijos:
            p['hueco'] = round(min(max(p['hueco']*_multiplicador_hueco_jpole(f_obj), par.minimo), par.maximo), 2)
        if 'toma' not in fijos:
            p['toma'] = JPOLE_TOMA
    return p


# Diseños superdirectivos simulados (06–07-12): la estimación por la fórmula del dipolo no los reproduce (da 47,4 mm en FR4 frente a los 45–50 mm de los
# óptimos), así que a esa banda y sustrato se usan los valores simulados: (sustrato, f_MHz) -> parámetros; vale a ±2 % de la frecuencia.
# Un tercer elemento opcional de la clave, ((parámetro, valor), …), limita el diseño a esa variante (iteración, número de elementos…).
_PTFE = 'PTFE ZYF265D 1,52 mm'
DISENOS_SIMULADOS = {
    # parches con sonda, ILA y MIFA (09/10-12, barridos RF3/RF5; los dos últimos y el casi cuadrado, optimizados con `barrido.py --modo bayes`)
    'parche_cp_truncado': {('FR4 JLC 1,6 mm', 2441.75): {'lado': 27.07, 'corte': 0.114, 'posicion_sonda': 6.0}},
    'parche_casi_cuadrado': {('FR4 JLC 1,6 mm', 2441.75): {'lado': 27.1188, 'asimetria': 0.0254, 'posicion_sonda': 6.8917}},
    'parche_triangular': {('FR4 JLC 1,6 mm', 2441.75): {'lado': 35.938, 'posicion_sonda': 3.0}},
    'parche_e': {('FR4 JLC 1,6 mm', 2441.75): {'largo': 27.347, 'largo_ranura': 0.5668, 'pos_ranura': 0.1291, 'posicion_sonda': 7.0641}},
    'parche_gap': {('FR4 JLC 1,6 mm', 2441.75): {'largo': 27.602, 'factor_parasito': 1.1, 'hueco_acople': 0.9339, 'posicion_sonda': 6.7172},
                   # PTFE: búsqueda bayesiana RF10 (15 puntos) y verificado con mallas de 0,13, 0,155 y 0,18 mm (14-12)
                   ('PTFE ZYF265D 1,52 mm', 2441.75): {'largo': 36.3362, 'factor_parasito': 0.9666, 'hueco_acople': 2.3054, 'posicion_sonda': 9.2886}},
    'ila': {('FR4 JLC 1,6 mm', 2441.75): {'largo_brazo': 13.574, 'altura': 11.247, 'ancho_pista': 2.0}},
    'mifa': {('FR4 JLC 1,6 mm', 2441.75): {'largo_brazo': 36.225, 'separacion_toma': 4.0}},
    # PTFE de 1,52 mm (18–22-12): óptimos bayesianos RF34, RF43 y RF48–RF52, comprobados con otras dos o tres mallas (docs/desarrollo/campana_18-22-12.md)
    'ifa': {(_PTFE, 2441.75, (('multibanda', 0), ('integrada', 0))): {'largo_brazo': 25.354, 'altura': 6.128, 'separacion_toma': 6.3799, 'ancho_pista': 1.8313}},
    'lpda': {(_PTFE, 2441.75): {'largo_brazo': 54.429, 'tau': 0.8318, 'sigma': 0.1489}},
    'yagi_boom': {(_PTFE, 2441.75, (('iteracion', 0), ('directores', 1), ('alimentacion', 0))):
                  {'factor_reflector': 1.3918, 'separacion_reflector': 0.1739, 'factor_director': 0.7301, 'separacion_director': 0.3325}},
    'torniquete': {(_PTFE, 2441.75): {'largo': 27.132, 'asimetria': 0.079}},
    'superdirectiva': {('FR4 JLC 1,6 mm', 2441.75): {'largo': 45.3248, 'factor_parasito': 0.8, 'separacion': 30.0, 'carga_X': 60},
                       (_PTFE, 2441.75): {'largo': 51.333, 'factor_parasito': 0.751, 'separacion': 31.1137, 'carga_X': 36.775}},
    'huygens_planar': {('FR4 JLC 1,6 mm', 2441.75): {'largo': 48.3559, 'ancho_bucle': 23.915, 'alto_bucle': 15.3365, 'separacion': 20.0, 'carga_X': 150},
                       (_PTFE, 2441.75, (('conexion', 0),)): {'largo': 52.076, 'separacion': 17.824, 'carga_X': 133.08}},
    'dipolo_bigotes': {('FR4 JLC 1,6 mm', 2441.75): {'largo_brazo': 22.5082, 'ancho_pista': 2.301},
                       (_PTFE, 2441.75, (('brazos', 5),)): {'largo_brazo': 24.048, 'abanico': 27.4009, 'largo_exterior': 0.7685}},
    'yagi_supergain': {('FR4 JLC 1,6 mm', 2441.75): {'largo': 46.5, 'parasitos': 2, 'factor_parasito': 0.897, 'conicidad': 0.82, 'separacion': 16.9, 'carga_X': -65}},
    # en FR4 el punto simulado (largo 50,65, separación 53,01, desfase 7,98) daba −31 dB a 2441,75 MHz pero resonaba en 3026 MHz (banda 2968–3086): se descartó (09-12)
    'array_superdirectivo': {('PTFE ZYF265D 1,52 mm', 2441.75): {'largo': 50.4939, 'separacion': 68.6064, 'desfase': 37.9262}},
}


def dimensionar(clave, f_obj, parametros=None, nombre_sustrato=None, fijos=()):
    """Ver `_dimensionar_con_bandas`; con un diseño de `DISENOS_SIMULADOS` para esa banda (±2 %) y sustrato se usan sus valores (salvo los de `fijos`)."""
    p = _dimensionar_con_bandas(clave, f_obj, parametros, nombre_sustrato, fijos=fijos)
    nombre = sustrato(nombre_sustrato).nombre
    for (sus, f_mhz, *variante), valores in DISENOS_SIMULADOS.get(clave, {}).items():
        if sus == nombre and abs(f_obj/1e6 - f_mhz)/f_mhz <= 0.02 and all(p.get(k) == v for k, v in (variante[0] if variante else ())):
            p.update({k: v for k, v in valores.items() if k not in fijos})
            p.pop('_aviso', None)
    return p
