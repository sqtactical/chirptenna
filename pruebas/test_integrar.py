"""Antena en una placa ajena: lector de Gerber (`antenas/gerber.py`), colocación, línea, exportación y diagnóstico (`antenas/integrar.py`)."""
import io
import json
import os
import re
import zipfile

import pytest
from shapely.geometry import Point, box
from shapely.ops import unary_union

from antenas import gerber, integrar as I, integrar_api, simular_integrada
from pruebas import placa_gerber as PG


@pytest.fixture(scope='module', params=(2, 4))
def placa(request):
    return I.cargar(PG.zip_de(PG.ficheros(request.param)))


@pytest.fixture(scope='module')
def dos():
    return I.cargar(PG.zip_de(PG.ficheros(2)))


@pytest.fixture(scope='module')
def ifa(dos):
    return I.calcular(dos, {'pad': PG.PIN_RF})


# ---- lector
def test_lee_la_placa(placa):
    assert placa['contorno'].bounds == (0, 0, PG.ANCHO, PG.ALTO)
    assert placa['masa_por_nombre'] and not placa['avisos']
    rf = I.candidatos_rf(placa)
    assert len(rf) == 1 and (rf[0]['x'], rf[0]['y'], rf[0]['nombre']) == (*PG.PIN_RF, 'ANT')
    assert sum(not a['metal'] for a in placa['agujeros']) == 2


def test_sin_nombres_la_masa_es_la_red_mayor(dos):
    pl = I.cargar(PG.zip_de(PG.ficheros(2, nombres=False)))
    assert not pl['masa_por_nombre'] and not I.candidatos_rf(pl)
    assert pl['redes'].en(Point(17.5, 38).buffer(0.1), 'T') == pl['masa']
    assert any(d['codigo'] == 'masa_supuesta' for d in I.calcular(pl, {'pad': PG.PIN_RF})['diagnostico'])


def test_unidades_en_pulgadas_y_polaridad():
    t = '%FSLAX24Y24*%\n%MOIN*%\n%ADD10C,0.1*%\nD10*\nX0Y0D03*\n%LPC*%\nX0Y0D03*\n%LPD*%\nX10000Y0D03*\nM02*\n'
    c = gerber.leer_gerber(t)['cobre']
    assert c.bounds == pytest.approx((25.4 - 1.27, -1.27, 25.4 + 1.27, 1.27), abs=0.01)


def test_anadir_quita_y_pone_sin_tocar_lo_demas():
    t = PG.ficheros(2)['p-B_Cu.gbl'].decode()
    antes = gerber.leer_gerber(t)['cobre']
    q, p = box(5, 45, 15, 55), box(8, 48, 12, 52).difference(box(9, 49, 11, 51))
    nuevo = gerber.anadir(t, [('quitar', q), ('poner', p)])
    esperado = unary_union([antes.difference(q), p])
    assert gerber.leer_gerber(nuevo)['cobre'].symmetric_difference(esperado).area < 0.01
    assert nuevo.startswith(t[:t.rindex('M02')].rstrip()[:200])


@pytest.mark.parametrize('datos', (b'no es un zip', PG.zip_de({'leeme.txt': b'hola'}), PG.zip_de({'a.gtl': b'%FSLAX35Y35*%\nM02*'})))
def test_archivos_malos_dan_error_claro(datos):
    with pytest.raises(gerber.ErrorGerber):
        I.cargar(datos)


# ---- línea
def test_z0_coplanar():
    w, ee = I.ancho_linea(4.5, 1.6, 0.2)
    assert I.z0_coplanar(w, 0.2, 1.6, 4.5)[0] == pytest.approx(50, abs=0.05)
    assert 1.15 < w < 1.35 and 2.7 < ee < 2.95            # calculadoras de coplanar con masa: ~1,2–1,3 mm
    # con el hueco muy abierto tiende a la microstrip (3,0 mm en FR4 de 1,6 mm)
    assert 2.7 < I.ancho_linea(4.5, 1.6, 5)[0] < 3.4


# ---- colocación, línea y comprobación
@pytest.mark.parametrize('tipo', I.TIPOS)
def test_todos_los_tipos_caben_y_se_releen(placa, tipo):
    r = I.calcular(placa, {'pad': PG.PIN_RF, 'tipo': tipo})
    assert r['ok'], r['diagnostico']
    assert any(d['codigo'] == 'monopolo_placa' for d in r['diagnostico']) == (tipo not in I.A_MASA)
    if tipo not in I.A_MASA:                              # un monopolo en una ranura de la masa no radia (η 9 % simulado)
        zona, rad, cont = (r['_vuelta'](g).bounds for g in (r['_zona'], r['_radiador'], placa['contorno']))
        assert rad[0] - zona[0] > 12 or abs(zona[0] - cont[0]) < 0.01      # hueco de sobra o fin de la placa
        assert zona[2] - rad[2] > 12 or abs(zona[2] - cont[2]) < 0.01
    fich = I.ficheros_modificados(placa, r)
    assert I.comprobar_exportado(placa, r, fich) == []
    # dentro de la zona solo queda la antena, en todas las capas
    for c in placa['orden']:
        resto = r['_final'][c].intersection(r['_zona'].buffer(-0.01))
        assert resto.difference(r['_radiador'].buffer(0.02)).area < 0.05, c


def test_antena_que_no_cabe_no_se_exporta(dos):
    # 23,2 mm de monopolo y solo 22 mm entre el pin y el borde
    r = I.calcular(dos, {'pad': PG.PIN_RF, 'tipo': 'monopolo_recto', 'parametros': {'alto': 23.2}})
    assert not r['ok'] and any(d['nivel'] == 'grave' for d in r['diagnostico'])


def test_cara_inferior(dos):
    fich = PG.ficheros(2)
    giro = {'p-F_Cu.gtl': 'p-B_Cu.gbl', 'p-B_Cu.gbl': 'p-F_Cu.gtl', 'p-F_Mask.gts': 'p-B_Mask.gbs', 'p-B_Mask.gbs': 'p-F_Mask.gts', 'p-F_Paste.gtp': 'p-B_Paste.gbp'}
    pl = I.cargar(PG.zip_de({giro.get(n, n): b for n, b in fich.items()}))
    assert I.candidatos_rf(pl)[0]['cara'] == 'B'
    r = I.calcular(pl, {'pad': PG.PIN_RF, 'cara': 'B'})
    assert r['ok'] and I.comprobar_exportado(pl, r, I.ficheros_modificados(pl, r)) == []


def test_solo_se_borra_masa(dos, ifa):
    otras = dos['redes'].cobre('T', no=(dos['masa'], ifa['_pad']['red']))
    assert ifa['_quitar']['T'].intersection(otras).area < 1e-3
    assert ifa['_final']['T'].buffer(0.001).covers(otras)


def test_antena_encima_de_pistas_es_grave(dos):
    r = I.calcular(dos, {'pad': PG.PIN_RF, 'sitio': {'lado': 'O', 'pos': 20, 'espejo': False}})
    assert not r['ok'] and {'componentes_en_zona', 'pistas_en_zona'} & {d['codigo'] for d in r['diagnostico']}
    with pytest.raises(ValueError):
        I.exportar(dos, dict(r['opciones'], sitio=r['sitio']))


def test_linea_encima_de_otra_red_es_grave(dos, ifa):
    r = I.calcular(dos, {'pad': PG.PIN_RF, 'sitio': ifa['sitio'], 'puntos': [[14, 27], [30, 30]]})
    assert not r['ok'] and 'linea_choca' in {d['codigo'] for d in r['diagnostico']}


def test_pin_de_masa(dos):
    r = I.calcular(dos, {'pad': [17.5, 38.0]})
    assert [d['codigo'] for d in r['diagnostico'] if d['nivel'] == 'grave'] == ['pin_masa']


def test_verificar_detecta_un_corto(dos, ifa):
    malo = dict(ifa['_final'], T=unary_union([ifa['_final']['T'], box(13, 26, 15, 31)]))
    assert 'corto' in {d[1] for d in I.verificar(dos, ifa, malo)}


def test_verificar_detecta_la_linea_cortada(dos, ifa):
    m = ifa['_eje'].interpolate(0.3, normalized=True).buffer(1.5)
    assert 'abierta' in {d[1] for d in I.verificar(dos, ifa, dict(ifa['_final'], T=ifa['_final']['T'].difference(m)))}


def test_la_mifa_arranca_del_diseno_simulado():
    # la fórmula daba la mitad del brazo fuera de 2,4 GHz y la primera simulación salía un 60 % alta
    pl = I.cargar(PG.zip_de(PG.ficheros(4)))
    p = I.calcular(pl, {'pad': PG.PIN_RF, 'f_MHz': 915, 'bw_MHz': 26, 'tipo': 'mifa'})['parametros']
    assert p['largo_brazo'] == pytest.approx(36.225*2441.75/915, rel=1e-3)


def test_diagnostico_placa_pequena(dos):
    assert 'placa_pequena' in {d['codigo'] for d in I.calcular(dos, {'pad': PG.PIN_RF, 'f_MHz': 866.5, 'bw_MHz': 7, 'tipo': 'mifa'})['diagnostico']}


# ---- exportación
def test_zip_de_entrega(dos, ifa):
    datos, info = I.exportar(dos, {'pad': PG.PIN_RF}, 'prueba')
    z = zipfile.ZipFile(io.BytesIO(datos))
    assert {'prueba_gerber.zip', 'LEEME.txt', 'integracion.json'} <= set(z.namelist())
    dentro = zipfile.ZipFile(io.BytesIO(z.read('prueba_gerber.zip')))
    orig = PG.ficheros(2)
    assert set(orig) | {I.TALADROS_NUEVOS} == set(dentro.namelist())
    assert dentro.read('p-Edge_Cuts.gm1') == orig['p-Edge_Cuts.gm1'] and dentro.read('p-NPTH.drl') == orig['p-NPTH.drl']
    leeme = z.read('LEEME.txt').decode('utf-8')
    assert not re.search(r'\{\w*\}', leeme) and 'no están simuladas' in leeme
    assert json.loads(z.read('integracion.json'))['sitio']


@pytest.mark.parametrize('capas', (2, 4))
def test_gerbonara_lee_lo_mismo(tmp_path, capas):
    """Contraste con un lector independiente: el cobre exportado es el que se ha dibujado."""
    gb = pytest.importorskip('gerbonara')
    from shapely import affinity
    from shapely.geometry import LineString, Polygon
    pl = I.cargar(PG.zip_de(PG.ficheros(capas)))
    r = I.calcular(pl, {'pad': PG.PIN_RF})
    for c in pl['orden']:
        ruta = tmp_path / pl['capas'][c]['nombre']
        ruta.write_bytes(I.ficheros_modificados(pl, r)[pl['capas'][c]['nombre']])
        cobre = Polygon()
        grupo = []
        previo = True
        for o in list(gb.rs274x.GerberFile.open(ruta).objects) + [None]:
            pol = previo if o is None else o.polarity_dark
            if pol != previo or o is None:
                g = unary_union(grupo)
                cobre = cobre.union(g) if previo else cobre.difference(g)
                grupo, previo = [], pol
            for p in (o.to_primitives(gb.utils.MM) if o is not None else ()):
                n = type(p).__name__
                if n == 'Circle':
                    grupo.append(Point(p.x, p.y).buffer(p.r, 32))
                elif n == 'Line':
                    grupo.append(LineString([(p.x1, p.y1), (p.x2, p.y2)]).buffer(p.width/2, 32))
                elif n == 'Rectangle':
                    grupo.append(affinity.translate(affinity.rotate(box(-p.w/2, -p.h/2, p.w/2, p.h/2), p.rotation, use_radians=True), p.x, p.y))
                elif n == 'ArcPoly':
                    grupo.append(Polygon(p.outline).buffer(0))
                else:
                    raise AssertionError(n)
        assert cobre.symmetric_difference(r['_final'][c]).area < 0.6, c


# ---- API de la página
def test_api_json():
    d = json.loads(integrar_api.cargar(PG.zip_de(PG.ficheros(2)), '{}'))
    assert d['pines_rf'] and d['svg'].startswith('<path') and 'U1' not in d['svg']
    r = json.loads(integrar_api.calcular(json.dumps({'id': d['id'], 'opciones': {'pad': PG.PIN_RF}})))
    assert r['ok'] and r['dibujo'] and not [k for k in r if k.startswith('_')]
    assert 'error' in json.loads(integrar_api.calcular('{"id": -1, "opciones": {}}'))
    assert 'error' in json.loads(integrar_api.cargar(b'x', '{}'))
    zip_, info = integrar_api.exportar(json.dumps({'id': d['id'], 'opciones': {'pad': PG.PIN_RF}, 'nombre': 'p'}))
    assert zip_[:2] == b'PK' and json.loads(info)['vias'] > 4


# ---- modelo de simulación (sin openEMS)
@pytest.mark.parametrize('ideal', (False, True))
def test_modelo_de_simulacion(placa, ideal):
    r = I.calcular(placa, {'pad': PG.PIN_RF})
    a = simular_integrada.antena(placa, r, ideal)
    sup, inf = a.cobre('F.Cu'), a.cobre('B.Cu')
    # el tallo de la línea no toca la masa de la cara de arriba salvo por el cortocircuito de la F invertida
    x, y = a.puerto['borde']
    assert y < 0 and sup.contains(Point(x, y + 0.2)) and inf.contains(Point(x, y))
    assert not inf.intersects(a.zona_libre.buffer(-0.05))
    assert len(a.vias) > 8 and all(sup.buffer(0.05).contains(Point(v)) and inf.buffer(0.05).contains(Point(v)) for v in a.vias if v[1] < 0)


def test_diagnostico_de_la_simulacion(ifa):
    import numpy as np
    f = np.linspace(1.5e9, 3.4e9, 400)

    def sim(f0, eta):
        return {'f_Hz': f, 's11': 1 - 0.95*np.exp(-((f - f0)/8e7)**2) + 0j, 'f_resonancia_Hz': f0, 'eficiencia_radiacion': eta}
    cod = lambda *a: {d['codigo']: d['nivel'] for d in simular_integrada.diagnostico(ifa, *a)[0]}
    assert cod(sim(2.1e9, 0.8))['sim_frecuencia'] == 'aviso'
    assert cod(sim(2.44e9, 0.2))['sim_eficiencia'] == 'grave'
    lejos = [d['solucion'] for d in simular_integrada.diagnostico(ifa, sim(3.2e9, 0.8), None, True)[0]]
    assert any('no cabe' in t for t in lejos) and not any('Marca' in t or 'red en π calculados' in t for t in lejos)
    assert cod(sim(2.44e9, 0.8), sim(2.45e9, 0.82))['sim_placa'] == 'ok'
    assert cod(sim(2.44e9, 0.5), sim(2.6e9, 0.85))['sim_placa'] == 'aviso'


def test_la_web_lleva_los_modulos():
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    t = open(os.path.join(aqui, 'herramientas', 'construir_web.py'), encoding='utf-8').read()
    assert "'gerber'" in t and "'integrar'" in t and "'integrar_api'" in t
