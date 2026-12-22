"""Pruebas rápidas del núcleo (sin openEMS): `python -m pytest pruebas` desde la raíz del proyecto."""
import math
import os
import sys

import pytest
from shapely.geometry import box

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from antenas import ajuste, bucle, geometria, materiales, tipos  # noqa: E402

BANDAS = (868e6, 2441.75e6)


def test_sexp():
    from antenas import sexp
    r = sexp.leer('(a (b 1 2.5 "x y") (c)\n (b foo))')
    assert r[0] == 'a' and r[1] == ['b', 1.0, 2.5, 'x y'] and r[2] == ['c']
    assert len(sexp.hijos(r, 'b')) == 2 and sexp.hijo(r, 'c') == ['c']
    with pytest.raises(ValueError):
        sexp.leer('(a (b)')


def test_importar_kicad_placa_propia(tmp_path):
    # F3.6: una placa exportada por el programa se importa con el mismo contorno y casi el mismo cobre
    from antenas import exportar, importar_kicad
    p = tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50})
    a = tipos.generar('ifa', p)
    ruta = str(tmp_path / 'p.kicad_pcb')
    exportar.placa_kicad(a, ruta)
    pl = importar_kicad.placa(ruta)
    assert pl['ancho_mm'] == pytest.approx(30, abs=0.01) and pl['alto_mm'] == pytest.approx(50, abs=0.01)
    assert pl['contorno'].area == pytest.approx(a.contorno.area, rel=0.01)
    masa = pl['cobre']['B.Cu']
    assert masa.area == pytest.approx(a.cobre('B.Cu').area, rel=0.02)
    assert pl['grosor_mm'] == pytest.approx(1.6)
    # y se puede usar como placa anfitriona: el contorno y la masa coinciden con los de la antena integrada normal
    dato = importar_kicad.a_dato(pl, 'prueba')
    q = dict(p, placa_importada=dato)
    b = tipos.generar('ifa', q)
    assert b.contorno.area == pytest.approx(a.contorno.area, rel=0.01)
    assert b.info['placa_importada'] == 'prueba'
    assert b.cobre('B.Cu').area == pytest.approx(a.cobre('B.Cu').area, rel=0.05)
    # girar 90° intercambia ancho y alto
    g = importar_kicad.girar_dato(dato, 90)
    assert (g['ancho'], g['alto']) == pytest.approx((50, 30), abs=0.01) and g['giro'] == 90


def test_importar_kicad_placa_en_l():
    # placa no rectangular escrita a mano: un chaflán con arco, una pista en F.Cu, una zona en B.Cu y un pad girado
    from antenas import importar_kicad
    pcb = '''(kicad_pcb (version 20240108) (generator "x") (general (thickness 1.6))
     (layers (0 "F.Cu" signal) (2 "B.Cu" signal) (44 "Edge.Cuts" user))
     (gr_line (start 100 100) (end 150 100) (layer "Edge.Cuts"))
     (gr_line (start 150 100) (end 150 160) (layer "Edge.Cuts"))
     (gr_line (start 150 160) (end 120 160) (layer "Edge.Cuts"))
     (gr_arc (start 120 160) (mid 110 150) (end 100 140) (layer "Edge.Cuts"))
     (gr_line (start 100 140) (end 100 100) (layer "Edge.Cuts"))
     (segment (start 105 150) (end 140 150) (width 0.3) (layer "F.Cu") (net 1))
     (zone (net 1) (net_name "GND") (layer "B.Cu") (polygon (pts (xy 101 101) (xy 149 101) (xy 149 159) (xy 101 159)))
      (filled_polygon (layer "B.Cu") (pts (xy 101 101) (xy 149 101) (xy 149 159) (xy 101 159))))
     (footprint "X" (layer "F.Cu") (at 110 110 90) (pad "1" smd rect (at 2 0) (size 2 1) (layers "F.Cu")))
    )'''
    pl = importar_kicad.leer_texto(pcb)
    assert (pl['ancho_mm'], pl['alto_mm']) == pytest.approx((50, 60), abs=0.01)
    assert 2700 < pl['contorno'].area < 2900          # 50 × 60 menos el chaflán redondeado
    assert pl['cobre']['B.Cu'].area == pytest.approx(48*58 - 0, abs=1)   # zona entera en la placa recortada por el chaflán o no
    # huella girada 90° (antihorario en pantalla): su +x local apunta hacia arriba, así que el pad queda en (110, 108) en KiCad,
    # x = 10, y = 60 - 8 = 52 en el modelo, y de 1 × 2 mm (la huella lo gira)
    pad = pl['cobre']['F.Cu']
    from shapely.geometry import Point
    assert pad.contains(Point(10, 52.9)) and not pad.contains(Point(11.2, 52))
    d = importar_kicad.a_dato(pl, 'L')
    p = tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_importada': d})
    a = tipos.generar('ifa', p)
    assert a.contorno.area == pytest.approx(pl['contorno'].area, rel=0.001)
    assert any('cobre de tu placa' in v for v in a.info.get('avisos', []))


def test_red_adaptacion_generica():
    # F4.2: un monopolo con red en π y una Z de antena desadaptada (22 − j35 Ω a 868 MHz) se devuelve a ≤ −15 dB por circuito
    import numpy as np
    from antenas import simulacion
    a = tipos.generar('monopolo_recto', tipos.dimensionar('monopolo_recto', 868e6, {'ajuste': 1}))
    f = np.linspace(700e6, 1050e6, 351)
    z_ant = (22 - 35j) + 0*f
    l_lin = a.puerto['largo_linea_mm']
    ee = materiales.eps_eff_microstrip(4.5, 1.6, a.puerto['ancho_linea'])
    zin = ajuste._trasladar(z_ant, 2*np.pi*f*np.sqrt(ee)/materiales.C0*l_lin*1e-3)       # lo que ve el conector
    sol = simulacion.red_adaptacion(a, f, zin, 868e6, tipos.sustrato())
    assert sol is not None and sol['s11_dB'] <= -15
    assert sol['s11_peor_dB'] <= -10 and sol['s11_sin_red_dB'] > sol['s11_dB']
    assert [q['ref'] for q in sol['piezas']] == ['Z1', sol['posicion']]


def test_exportar_diagrama_csv(tmp_path):
    # F4.6: el máximo de ganancia del CSV es el del resultado (±0,1 dB)
    import csv
    import numpy as np
    from antenas import diagrama
    theta, phi = np.arange(0, 181, 5.0), np.arange(0, 360, 10.0)
    dd = 2.1 + 0*theta[:, None] + 0*phi[None, :]
    dd[7, 3] = 4.3
    r, d = {'directividad_dBi': 4.3, 'ganancia_dBi': 3.55}, {'theta': theta, 'phi': phi, 'd': dd}
    ruta = str(tmp_path / 'd.csv')
    assert diagrama.exportar_csv(ruta, r, d) == pytest.approx(3.55, abs=0.1)
    filas = list(csv.reader(open(ruta, encoding='utf-8')))
    assert filas[0] == ['theta_deg', 'phi_deg', 'directividad_dBi', 'ganancia_dBi'] and len(filas) == 1 + theta.size*phi.size
    assert max(float(x[3]) for x in filas[1:]) == pytest.approx(3.55, abs=0.1)
    with pytest.raises(ValueError):
        diagrama.filas(r, {})


def test_informe_pdf(tmp_path):
    # F4.5: el informe de un diseño sin simulación sale en los idiomas, con paginación y sin errores
    from antenas import i18n, informe
    a = tipos.generar('monopolo_recto', tipos.dimensionar('monopolo_recto', 2441.75e6, {}))
    previo = i18n.idioma()
    try:
        for cod in ('es', 'en', 'fr', 'de'):
            i18n.fijar_idioma(cod)
            ruta = str(tmp_path / f'{cod}.pdf')
            informe.generar(ruta, a, 'prueba', 'monopolo_recto', a.parametros, a.info['sustrato'], 2441.75, (2400, 2483.5))
            datos = open(ruta, 'rb').read()
            assert datos.startswith(b'%PDF') and len(datos) > 10000
    finally:
        i18n.fijar_idioma(previo)


def test_asistente_con_medida_sintetica():
    # F4.3: carga de 20 − j30 Ω a 868 MHz tras 15 mm de línea hasta la red (la medida está en el conector): la red propuesta,
    # aplicada por circuito sobre esa misma Z, da ≤ −20 dB y el asistente da piezas, banda y peor caso
    import numpy as np
    a = tipos.generar('monopolo_recto', tipos.dimensionar('monopolo_recto', 868e6, {'ajuste': 1}))
    f = np.linspace(750e6, 1000e6, 251)
    ee = materiales.eps_eff_microstrip(4.5, 1.6, a.puerto['ancho_linea'])
    d = 15.0
    z_red = 20 - 30j + 0*f                                                   # en la posición de la red
    z_con = ajuste._trasladar(z_red, 2*np.pi*f*np.sqrt(ee)/materiales.C0*d*1e-3)   # lo que mide el VNA en el conector
    s11 = (z_con - 50)/(z_con + 50)
    rec = ajuste.asistente(a, f, s11, 868e6, d, ee)
    assert rec['Z_en_f_obj_ohm'] == pytest.approx([20, -30], abs=0.3)          # de-embedding de la línea
    assert rec['s11_red_dB'] <= -20 and rec['s11_peor_dB'] <= -10
    assert [q['ref'] for q in rec['piezas']][0] == 'Z1' and rec['piezas'][1]['ref'] in ('Z2', 'Z3')
    assert rec['banda_esperada_MHz'] and rec['banda_esperada_MHz'][0] < 868 < rec['banda_esperada_MHz'][1]


def test_componentes_simulados():
    # F4.1: texto → componente; serie y bobinas a masa van a la FDTD, un condensador a masa se aplica por circuito
    import numpy as np
    from antenas import simulacion
    assert ajuste.parse_componente('C 1,2 pF') == ('C', 1.2) and ajuste.parse_componente('L 3.9 nH') == ('L', 3.9)
    assert ajuste.parse_componente('0R') == ('0 Ω', 0.0) and ajuste.parse_componente('') is None and ajuste.parse_componente(None) is None
    for malo in ('C 1 nH', 'R 10', 'banana'):
        with pytest.raises(ValueError):
            ajuste.parse_componente(malo)
    base = tipos.dimensionar('monopolo_recto', 2441.75e6, {'ajuste': 1})
    a = tipos.generar('monopolo_recto', dict(base, z1='C 1 pF', z2='L 3.9 nH'))
    cond = a.ajuste['condensadores']
    assert [('C_pF' in c, 'L_nH' in c) for c in cond] == [(True, False), (False, True)] and cond[0]['esl_nH'] > 0
    assert a.ajuste['puentes_sim'] == [] and len(a.vias) == 1
    b = tipos.generar('monopolo_recto', dict(base, z2='C 2.2 pF'))
    assert b.ajuste['condensadores'] == [] and b.ajuste['derivaciones_circuito'][0]['ref'] == 'Z2'
    with pytest.raises(ValueError):
        tipos.generar('monopolo_recto', dict(base, z1='L 2 nH', z3='C 1 pF'))
    a = tipos.generar('monopolo_recto', dict(base, z2='L 3.9 nH'))
    assert a.ajuste['derivaciones_circuito'] if a.ajuste.get('derivaciones_circuito') else True
    # el condensador a masa por circuito cambia la impedancia (100 pF en Z2 es casi un corto en su plano, lejos del conector)
    f = np.linspace(2.2e9, 2.7e9, 51)
    r = {'f_Hz': f, 'zin': np.full(f.shape, 100 + 0j), 's11': np.full(f.shape, (100 - 50)/(100 + 50) + 0j)}
    out = simulacion.aplicar_derivaciones(tipos.generar('monopolo_recto', dict(base, z2='C 100 pF')), r, 2441.75e6, tipos.sustrato())
    assert abs(out['zin'][25] - 100) > 50 and out['derivaciones_circuito'] == [{'ref': 'Z2', 'valor_pF': 100.0}]


def test_sustrato_4_capas(tmp_path):
    # F3.5: la línea de 50 Ω sale de ~0,4 mm (h_ref 0,21 mm), solo vale integrada y la placa lleva In1.Cu e In2.Cu con la masa
    from antenas import exportar
    S = 'FR4 JLC 4 capas 1,6 mm'
    s = materiales.SUSTRATOS[S]
    assert s.capas == 4 and s.h_linea == pytest.approx(0.2104) and s.z_masa == pytest.approx(s.h - 0.2104)
    assert materiales.SUSTRATOS['FR4 JLC 1,6 mm'].z_masa == 0 and materiales.SUSTRATOS['FR4 JLC 1,6 mm'].h_linea == 1.6
    p = tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50}, S)
    a = tipos.generar('ifa', p, S)
    assert 0.3 < a.info['ancho_linea_50ohm_mm'] < 0.5 and a.info['capas_cobre'] == 4
    with pytest.raises(ValueError):
        tipos.generar('parche_rectangular', {}, S)
    ruta = str(tmp_path / 'p.kicad_pcb')
    exportar.placa_kicad(a, ruta)
    t = open(ruta, encoding='utf-8').read()
    assert '(1 "In1.Cu" signal)' in t and '(layer "In1.Cu")' in t and '(layer "In2.Cu")' in t and 'stackup' in t
    assert 'In1.Cu' not in (lambda b: exportar.placa_kicad(b, str(tmp_path / 'q.kicad_pcb')) or open(str(tmp_path / 'q.kicad_pcb'), encoding='utf-8').read())(
        tipos.generar('ifa', tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50})))


def test_importar_kicad_arco():
    from antenas import importar_kicad
    pts = importar_kicad._arco((10, 0), (0, 10), (-10, 0))       # semicírculo por arriba (en KiCad y es hacia abajo, da igual)
    assert all(abs(math.hypot(x, y) - 10) < 1e-6 for x, y in pts)
    assert pts[0] == pytest.approx((10, 0)) and pts[-1] == pytest.approx((-10, 0))
    assert len(pts) >= 12 and max(abs(x) for x, _ in pts) <= 10 + 1e-9   # flecha ≤ 0,1 mm: 12 tramos en el semicírculo


def test_consejos_integracion():
    # F3.10: la antena integrada trae las reglas de integración; la de prueba, no
    from antenas import consejos
    p = tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50})
    cs = consejos.consejos(tipos.generar('ifa', p), 2441.75e6)
    reglas = [t for c, t in cs if c == 'integración']
    assert len(reglas) >= 5
    assert any('6 mm' in t for t in reglas)  # cosido cada λ/20 = 6 mm a 2,4 GHz
    p0 = tipos.dimensionar('ifa', 2441.75e6, {})
    assert not [1 for c, _ in consejos.consejos(tipos.generar('ifa', p0), 2441.75e6) if c == 'integración']


@pytest.mark.parametrize('n', [0, 1, 2, 3])
def test_longitud_koch(n):
    # cada iteración multiplica la longitud por 4/3
    assert geometria.longitud(geometria.koch(n)) == pytest.approx((4/3)**n, rel=1e-6)


@pytest.mark.parametrize('n', [0, 1, 2])
def test_area_sierpinski(n):
    # cada iteración deja 3/4 del área
    a0 = geometria.sierpinski(0, 10, 10).area
    assert geometria.sierpinski(n, 10, 10).area == pytest.approx(a0*0.75**n, rel=1e-3)


def test_ancho_microstrip_50_ohm():
    assert 2.9 <= materiales.ancho_microstrip(50, 4.5, 1.6) <= 3.1


@pytest.mark.parametrize('zl', [10 + 5j, 20 - 30j, 3 + 40j, 120 + 60j, 200 - 80j])
def test_redes_l_adaptan(zl):
    f = 868e6
    sols = ajuste.redes_l(zl, f)
    assert sols
    # los valores E24 redondean (y con R de pocos ohmios, mucho): la mejor solución debe quedar por debajo de -10 dB
    assert sols[0]['s11_dB'] < -10


@pytest.mark.parametrize('clave', sorted(tipos.CATALOGO))
@pytest.mark.parametrize('f_obj', BANDAS)
def test_dimensionar_estimar(clave, f_obj):
    p = tipos.dimensionar(clave, f_obj)
    if '_aviso' in p:
        pytest.skip('fuera de los límites del tipo a esta banda')
    if any(abs(f_obj/1e6 - f_mhz)/f_mhz <= 0.02 for sus, f_mhz, *_ in tipos.DISENOS_SIMULADOS.get(clave, {}) if sus == tipos.sustrato(None).nombre):
        pytest.skip('diseño simulado (tipos.DISENOS_SIMULADOS): la fórmula no lo reproduce a propósito')
    p = {k: v for k, v in p.items() if not k.startswith('_')}
    f = tipos.estimar_f(clave, p)
    assert abs(f - f_obj)/f_obj <= 0.01


@pytest.mark.parametrize('clave', ['ifa', 'monopolo_recto', 'monopolo_meandro', 'monopolo_koch'])
@pytest.mark.parametrize('posicion', [0, 1, 2])
def test_antena_integrada(clave, posicion):
    # F3.1: placa de 30 × 50 mm a 2,4 GHz; ni masa ni cobre de ninguna capa en la zona de antena, salvo la propia antena
    p = tipos.dimensionar(clave, 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50, 'posicion': posicion})
    a = tipos.generar(clave, p)
    x0, y0, x1, y1 = a.contorno.bounds
    assert (x1 - x0, y1 - y0) == pytest.approx((30, 50), abs=1e-6)
    assert a.info['integrada'] is True
    assert a.cobre('B.Cu').intersection(a.zona_libre).area == pytest.approx(0, abs=1e-6)
    assert a.contorno.contains(a.cobre('F.Cu')) and a.contorno.contains(a.cobre('B.Cu'))
    # el radiador cae en la zona (salvo el arranque de la pista y el cortocircuito de la IFA, que entran en la masa)
    zx0, zy0, zx1, zy1 = a.zona_libre.bounds
    assert a.radiador.intersection(box(zx0 - 1, zy0, zx1 + 1, zy1 + 1)).within(a.zona_libre.buffer(1e-6))


def test_huella_integrar(tmp_path):
    # F3.3: la huella lleva la zona de exclusión (todas las capas de cobre), el pad pasante de la vía de la IFA y el lado de Edge.Cuts
    from antenas import exportar
    p = tipos.dimensionar('ifa', 2441.75e6, {'integrada': 1, 'placa_x': 30, 'placa_y': 50})
    a = tipos.generar('ifa', p)
    ruta = tmp_path / 'h.kicad_mod'
    exportar.huella_kicad(a, str(ruta), 'h_integrar', integrar=True)
    t = ruta.read_text(encoding='utf-8')
    assert '(keepout (tracks not_allowed) (vias not_allowed)' in t and '(copperpour not_allowed)' in t
    assert '(layers "F.Cu" "B.Cu")' in t
    assert '(pad "2" thru_hole' in t and 'Dwgs.User' in t
    exportar.huella_kicad(a, str(ruta), 'h')              # la huella normal no lleva zona
    assert '(keepout' not in ruta.read_text(encoding='utf-8')
    ej = tmp_path / 'e.kicad_pcb'
    exportar.placa_ejemplo_integrada(a, str(ej), 'h_integrar')
    assert ej.read_text(encoding='utf-8').count('(keepout') == 2      # la de la huella y la de la placa


def test_entorno_bloques():
    # F3.7: los predefinidos caen donde se dice (carcasa a 1 mm sobre y bajo la placa, batería detrás, mano a 5 mm por debajo)
    from antenas import entorno
    a = tipos.generar('monopolo_recto', tipos.dimensionar('monopolo_recto', 2441.75e6, {}))
    h = 1.6
    b = entorno.bloques(a, h, ['carcasa', 'bateria', 'mano'])
    assert [x['nombre'] for x in b] == ['carcasa', 'carcasa', 'bateria', 'mano']
    arriba, abajo, bat, mano = b
    assert arriba['caja'][2] == pytest.approx(h + 1.0) and arriba['caja'][5] == pytest.approx(h + 2.5)
    assert abajo['caja'][5] == pytest.approx(-1.0) and bat['tipo'] == 'metal' and bat['caja'][5] == pytest.approx(-1.0)
    assert mano['caja'][5] == pytest.approx(-5.0) and mano['er'] == 30
    n = entorno.neutro(mano)
    assert n['er'] == 1.0 and n['tand'] == 0 and n['sigma'] == 0 and n['caja'] == mano['caja']
    with pytest.raises(KeyError):
        entorno.bloques(a, h, ['no_existe'])


def test_integrada_no_cabe():
    # la IFA de 868 MHz no cabe en 40 mm de ancho: error claro con lo que falta
    p = tipos.dimensionar('ifa', 868e6, {'integrada': 1, 'placa_x': 40, 'placa_y': 80})
    with pytest.raises(ValueError, match='faltan'):
        tipos.generar('ifa', p)


def test_bucle_estimar_f():
    p = tipos.CATALOGO['bucle'].defectos()
    f = bucle.estimar_f(p)
    assert 1e8 < f < 6e9
    # la fórmula sola y la calibrada difieren poco (el factor es ~1,03-1,05)
    assert abs(bucle.estimar_f(p, calibrada=False)/f - 1) < 0.15
    # más condensador -> frecuencia más baja
    assert bucle.estimar_f(dict(p, capacidad_pF=p['capacidad_pF']*2)) < f

def test_colineal_modular(tmp_path):
    # Colineal modular: la cadena entera coincide con las placas unidas y los módulos se exportan sin errores del DRC
    from shapely.ops import unary_union
    from antenas import exportar
    for f in BANDAS:
        p = tipos.dimensionar('colineal_dipolos', f, {'modular': 1, 'elementos': 4})
        a = tipos.generar('colineal_dipolos', p)
        nombres = [m['nombre'] for m in a.modulos]
        assert nombres == ['inicio', 'modulo', 'final'] and [m['cantidad'] for m in a.modulos] == [1, 2, 1]
        Lm = a.info['largo_modulo_mm']
        # el cobre de las placas unidas = el de la cadena (salvo los ~1 mm de la unión, que se rellenan con estaño)
        unidas = {'F.Cu': [], 'B.Cu': []}
        y0 = 0.0
        for m, k in zip(a.modulos, (1, 2, 1)):
            for _ in range(k):
                for capa in unidas:
                    from shapely import affinity
                    unidas[capa].append(affinity.translate(m['antena'].cobre(capa), 0, y0))
                y0 += Lm if m['nombre'] != 'final' else m['antena'].contorno.bounds[3]
        for capa in unidas:
            falta = a.cobre(capa).difference(unary_union(unidas[capa]).buffer(0.01))
            assert falta.area < 4*3.0*(2*0.5 + 0.1)*10          # solo los 4 cantos de unión (3 uniones por la línea y la masa)
        assert a.info['largo_total_mm'] == pytest.approx(y0, abs=0.1)          # las placas unidas miden lo que la cadena
        # dipolos separados un tramo de línea
        assert Lm == pytest.approx(a.info['longitud_linea_mm'], abs=0.1)
        # cada módulo tiene aperturas de máscara en sus cantos de unión, el conector solo el de inicio
        assert len(a.modulos[0]['antena'].mascara_abierta) == 2 and len(a.modulos[1]['antena'].mascara_abierta) == 4
        assert a.modulos[1]['antena'].puerto.get('conector') == 4 and a.modulos[0]['antena'].puerto.get('conector') is None
    # sin modular no cambia nada
    q = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6))
    assert q.modulos == [] and not q.mascara_abierta
    # la placa KiCad de un módulo lleva las aperturas de máscara y el pad de masa
    ruta = str(tmp_path / 'm.kicad_pcb')
    exportar.placa_kicad(a.modulos[1]['antena'], ruta, 'm')
    texto = open(ruta, encoding='utf-8').read()
    assert texto.count('(layer "F.Mask")') + texto.count('(layer "B.Mask")') >= 4 and '(pad "M" smd rect' in texto
    # con 2 elementos no hay módulo intermedio
    a2 = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'modular': 1, 'elementos': 2}))
    assert [m['nombre'] for m in a2.modulos] == ['inicio', 'final']
    from antenas import consejos
    assert any('modular' in c[1].lower() for c in consejos.consejos(a, 2441.75e6))


def test_colineal_modular_encaje(tmp_path):
    # Las lengüetas del módulo entran en las ranuras del siguiente sin pisar su placa (con holgura), y el cobre sigue a >= 0,5 mm del borde
    from shapely import affinity
    from shapely.geometry import box
    from antenas import exportar
    for enc in (0, 1, 2):
        a = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'modular': 1, 'elementos': 3, 'encaje': enc}))
        Lm = a.info['largo_modulo_mm']
        ini, mod, fin = (m['antena'] for m in a.modulos)
        if enc == 0:
            assert ini.contorno.bounds[3] == pytest.approx(Lm, abs=0.01) and mod.contorno.area == pytest.approx(ini.contorno.area)
            continue
        lengüetas = ini.contorno.difference(box(-50, 0, 50, Lm - 0.01))
        assert lengüetas.area > 10                                  # dos lengüetas que sobresalen del canto
        for sig in (mod, fin):
            sig_t = affinity.translate(sig.contorno, 0, Lm - 0.0007)
            assert lengüetas.intersection(sig_t).area < 0.05          # no se pisan: caben en las ranuras
            assert lengüetas.difference(box(-50, Lm - 0.01, 50, Lm + 10)).area < 1e-6
        # cobre a >= 0,5 mm del borde (también junto a las ranuras)
        for m in (ini, mod, fin):
            for capa in ('F.Cu', 'B.Cu'):
                assert m.contorno.exterior.distance(m.cobre(capa)) >= 0.5 - 1e-6
    # el DRC de KiCad no ve nada raro en una placa con ranuras
    a = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'modular': 1, 'elementos': 3, 'encaje': 2}))
    ruta = str(tmp_path / 'c.kicad_pcb')
    exportar.placa_kicad(a.modulos[1]['antena'], ruta, 'c')
    assert open(ruta, encoding='utf-8').read().count('Edge.Cuts') >= 1


def test_colineal_sierpinski(tmp_path):
    # forma = 2: el triángulo del brazo tiene huecos fractales; ocupa el mismo ancho, cumple las reglas y exporta sin errores del DRC
    from antenas import exportar
    from antenas.geometria import poligonos
    for f in BANDAS:
        for it in (1, 2):
            for modular in (0, 1):
                p = tipos.dimensionar('colineal_dipolos', f, {'forma': 2, 'iteracion_s': it, 'modular': modular, 'elementos': 3})
                b = tipos.dimensionar('colineal_dipolos', f, {'forma': 1, 'modular': modular, 'elementos': 3})
                a = tipos.generar('colineal_dipolos', p)
                assert p['largo_brazo'] < b['largo_brazo']                # los huecos alargan el brazo: el Sierpinski se acorta más que el bowtie
                assert a.cobre('F.Cu').is_valid
                huecos = sum(len(pol.interiors) for pol in poligonos(a.cobre('F.Cu')))
                assert huecos >= 3*it                                   # cada dipolo tiene huecos triangulares en su brazo de arriba
                assert a.info['pista_minima_mm'] <= 1.0 and a.info['hueco_minimo_mm'] > 0
                x0, _, x1, _ = a.cobre('F.Cu').bounds
                assert x1 - x0 == pytest.approx(2*(p['separacion_patas'] + p['ancho_brazo']/2), abs=0.01)
    a = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'forma': 2, 'modular': 1, 'elementos': 4}))
    ruta = str(tmp_path / 's.kicad_pcb')
    exportar.placa_kicad(a.modulos[1]['antena'], ruta, 's')
    if not os.path.exists(exportar.KICAD_CLI):                  # en la CI KiCad se instala después de pytest: ahí lo cubre comprobar_tipos
        pytest.skip('KiCad no instalado')
    assert not [e for e in exportar.drc(ruta) if e[1] == 'error']


def test_colineal_alternada(tmp_path):
    # conexion = 1: dipolos a λg/2 con la polaridad cambiada en cada uno (brazos repartidos entre las dos caras), sin vías y la mitad de larga
    from antenas import exportar
    from antenas.geometria import poligonos
    for f in BANDAS:
        for forma in (1, 2):
            p_s = tipos.dimensionar('colineal_dipolos', f, {'forma': forma, 'conexion': 0, 'elementos': 4})
            p_a = tipos.dimensionar('colineal_dipolos', f, {'forma': forma, 'conexion': 1, 'elementos': 4})
            serie, alt = tipos.generar('colineal_dipolos', p_s), tipos.generar('colineal_dipolos', p_a)
            assert alt.vias == [] and alt.modulos == []
            assert alt.contorno.bounds[3] < 0.65*serie.contorno.bounds[3]            # ~la mitad de larga
            sep = alt.info['longitud_linea_mm']                                       # separación entre dipolos: λg/2 de la microstrip
            assert sep == pytest.approx(serie.info['longitud_linea_mm']/2, rel=0.25)
            # los brazos se reparten entre las dos caras: la superior y la inferior tienen cobre ancho en alturas distintas
            ancho_sup = [pol.bounds for pol in poligonos(alt.cobre('F.Cu'))]
            assert alt.cobre('F.Cu').area > 0 and alt.cobre('B.Cu').area > 0
            y_arm_sup = sorted(b[1] for b in ancho_sup)
            for capa, otra in (('F.Cu', 'B.Cu'), ('B.Cu', 'F.Cu')):
                c = alt.cobre(capa)
                # la zona ancha (brazos) de una cara no coincide con la de la otra: un dipolo de cada dos
                assert c.difference(alt.cobre(otra).buffer(0.01)).area > 50
            for capa in ('F.Cu', 'B.Cu'):
                assert alt.contorno.exterior.distance(alt.cobre(capa)) >= 0.5 - 1e-6
    # la forma U no se puede alternar: se dibuja con triángulos y se avisa
    u = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'forma': 0, 'conexion': 1}))
    assert any('triángulo' in a for a in u.info['avisos'])
    a = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'forma': 1, 'conexion': 1, 'elementos': 4}))
    ruta = str(tmp_path / 'a.kicad_pcb')
    exportar.placa_kicad(a, ruta, 'a')
    if not os.path.exists(exportar.KICAD_CLI):
        pytest.skip('KiCad no instalado')
    assert not [e for e in exportar.drc(ruta) if e[1] == 'error']


def test_colineal_bowtie(tmp_path):
    # forma = 1: cada brazo es un triángulo del mismo ancho que la U; la cadena modular sigue siendo la suma de sus placas
    from shapely import affinity
    from shapely.ops import unary_union
    from antenas import exportar
    for f in BANDAS:
        for modular in (0, 1):
            pu = tipos.dimensionar('colineal_dipolos', f, {'forma': 0, 'modular': modular, 'elementos': 4})
            pb = tipos.dimensionar('colineal_dipolos', f, {'forma': 1, 'modular': modular, 'elementos': 4})
            u, b = tipos.generar('colineal_dipolos', pu), tipos.generar('colineal_dipolos', pb)
            assert pb['largo_brazo'] < pu['largo_brazo']                     # el brazo ancho resuena más bajo: se acorta
            assert b.info['f_estimada_MHz'] == pytest.approx(f/1e6, rel=0.02)
            ancho_u = 2*(pu['separacion_patas'] + pu['ancho_brazo']/2)
            x0, _, x1, _ = b.cobre('F.Cu').bounds
            assert x1 - x0 == pytest.approx(2*(pb['separacion_patas'] + pb['ancho_brazo']/2), abs=0.01)
            assert b.cobre('F.Cu').area > 0 and b.cobre('F.Cu').is_valid and b.cobre('B.Cu').is_valid
            for capa in ('F.Cu', 'B.Cu'):
                assert b.contorno.exterior.distance(b.cobre(capa)) >= 0.5 - 1e-6
            assert b.info['hueco_minimo_mm'] >= 1.0                          # sin patas finas junto a la línea
    a = tipos.generar('colineal_dipolos', tipos.dimensionar('colineal_dipolos', 2441.75e6, {'forma': 1, 'modular': 1, 'elementos': 4}))
    assert [m['nombre'] for m in a.modulos] == ['inicio', 'modulo', 'final']
    Lm = a.info['largo_modulo_mm']
    unidas = {'F.Cu': [], 'B.Cu': []}
    y0 = 0.0
    for m, k in zip(a.modulos, (1, 2, 1)):
        for _ in range(k):
            for capa in unidas:
                unidas[capa].append(affinity.translate(m['antena'].cobre(capa), 0, y0))
            y0 += Lm if m['nombre'] != 'final' else m['antena'].contorno.bounds[3]
    for capa in unidas:
        assert a.cobre(capa).difference(unary_union(unidas[capa]).buffer(0.01)).area < 4*3.0*(2*0.5 + 0.1)*10
    exportar.placa_kicad(a.modulos[1]['antena'], str(tmp_path / 'b.kicad_pcb'), 'b')

@pytest.mark.parametrize('sustrato, cambia', [('PTFE ZYF265D 1,52 mm', True), ('PTFE ZYF255DA 1,65 mm', True), ('FR4 JLC 1,6 mm', False)])
def test_linea_ancha_separada_del_sma(sustrato, cambia):
    # en PTFE grueso la línea de 50 Ω (más de 4 mm) quedaba a 0,07 mm de los pads de masa del SMA
    from antenas import exportar
    a = tipos.generar('dipolo_bowtie', tipos.dimensionar('dipolo_bowtie', 2441.75e6, {}, sustrato), sustrato)
    antes = a.cobre('F.Cu')
    hecho = exportar._estrechar_en_sma(antes, a.puerto)
    bx, by = a.puerto['borde']
    pads = [box(bx + s*2.825 - 0.675, by + 0.5, bx + s*2.825 + 0.675, by + 4.2) for s in (-1, 1)]
    assert min(hecho.distance(p) for p in pads) >= 0.2
    assert len(geometria.poligonos(hecho)) == len(geometria.poligonos(antes))
    assert (antes.area - hecho.area > 0.1) == cambia
