"""RFID: bobinas planas (cálculo) y etiqueta UHF (geometría y figura de mérito)."""
import math

import pytest

from antenas import rfid, tipos, materiales


def test_resonancia_y_condensador_son_inversos():
    L = 2.2e-6
    c = rfid.condensador_sintonia_pF(L, 13.56e6)
    assert rfid.resonancia_Hz(L, c) == pytest.approx(13.56e6, rel=1e-9)


def test_inductancia_crece_con_las_vueltas_y_con_el_lado():
    base = rfid.inductancia_espiral(4, 40, 0.5, 0.3)
    assert rfid.inductancia_espiral(6, 40, 0.5, 0.3) > base
    assert rfid.inductancia_espiral(4, 60, 0.5, 0.3) > base


def test_inductancia_orden_de_magnitud_nfc():
    # una bobina de tarjeta (~5 vueltas, 40 mm) está en el entorno de 1–4 µH
    assert 1e-6 < rfid.inductancia_espiral(5, 40, 0.5, 0.3) < 4e-6


def test_no_cabe_lanza_error():
    with pytest.raises(ValueError):
        rfid.inductancia_espiral(12, 20, 0.5, 0.5)


def test_mutua_lejana_coincide_con_el_dipolo_magnetico():
    a = b = 20.0
    z = 400.0
    dipolo = rfid.MU0*math.pi*(a*1e-3)**2*(b*1e-3)**2/(2*(z*1e-3)**3)
    assert rfid.inductancia_mutua(a, b, z) == pytest.approx(dipolo, rel=0.03)


def test_acoplo_baja_con_la_distancia():
    L = rfid.inductancia_espiral(3, 70, 1.0, 0.6)
    ks = [rfid.acoplo(L, L, 36, 36, z, 3, 3) for z in (5, 10, 20, 40)]
    assert ks == sorted(ks, reverse=True) and 0 < ks[-1] < ks[0] < 1


def test_tau_es_uno_con_adaptacion_conjugada():
    zc = rfid.impedancia_chip(868e6, 11.0, 1.3)
    assert float(rfid.tau(zc.conjugate(), zc)) == pytest.approx(1.0)
    assert float(rfid.tau(50 + 0j, zc)) < 0.2          # una antena de 50 Ω puros no adapta al chip


def test_alcance_friis_crece_con_ganancia_y_tau():
    r1 = rfid.alcance_friis_m(868e6, 1.0, 2.0, -18)
    assert r1 > rfid.alcance_friis_m(868e6, 0.5, 2.0, -18)
    assert r1 > rfid.alcance_friis_m(868e6, 1.0, 0.0, -18)
    assert 1 < r1 < 30        # metros: orden de magnitud de una etiqueta UHF


def test_bobina_se_genera_y_recorta_vueltas():
    S = materiales.SUSTRATOS['FR4 JLC 1,6 mm']
    p = tipos.dimensionar('bobina_nfc', 13.56e6, {})
    a = tipos.generar('bobina_nfc', p)
    assert a.info['f_resonancia_MHz'] == pytest.approx(13.56, rel=0.03)
    assert a.info['sin_simulacion'] and len(a.vias) == 2
    chica = dict(p, lado=12, vueltas=8)
    b = tipos.generar('bobina_nfc', chica)
    assert any('solo caben' in av for av in b.info['avisos'])
    assert S.er > 0


def test_etiqueta_se_genera_con_hueco_de_chip():
    p = tipos.dimensionar('etiqueta_uhf', 868e6, {})
    a = tipos.generar('etiqueta_uhf', p)
    assert a.puerto['tipo'] == 'coaxial'
    assert a.info['f_estimada_MHz'] == pytest.approx(868, rel=0.05)
    (xa, _), (xb, _) = a.puerto['puntos']
    assert xb - xa == pytest.approx(p['hueco_chip'])
    assert not a.cobre('F.Cu').is_empty and a.cobre('B.Cu').is_empty


def test_etiqueta_bucle_que_no_cabe():
    p = tipos.dimensionar('etiqueta_uhf', 868e6, {})
    with pytest.raises(ValueError):
        tipos.generar('etiqueta_uhf', dict(p, largo_bucle=3, hueco_chip=5))


@pytest.mark.parametrize('c', [dict(forma=1, lado=70, alto=40, placa=1, vueltas=4), dict(forma=2, lado=40, placa=2), dict(forma=3, lado=40, placa=2),
                               dict(forma=1, lado=60, alto=30, placa=0)])
def test_bobina_formas_resuenan_y_caben(c):
    p = tipos.dimensionar('bobina_nfc', 13.56e6, c)
    a = tipos.generar('bobina_nfc', p)
    assert a.info['f_resonancia_MHz'] == pytest.approx(13.56, rel=0.03)
    assert not a.info['avisos'] and len(a.vias) == 2
    assert a.contorno.buffer(1e-6).contains(a.cobre('F.Cu'))


def test_tarjeta_mide_85_6_por_54():
    a = tipos.generar('bobina_nfc', tipos.dimensionar('bobina_nfc', 13.56e6, dict(forma=1, lado=70, alto=40, placa=1, vueltas=4)))
    assert a.info['placa_mm'] == [85.6, 54.0]


def test_rectangular_tiene_mas_pista_que_la_cuadrada_del_lado_menor():
    assert rfid.largo_pista_mm(4, 70, 0.5, 0.3, 'rectangular', 40) > rfid.largo_pista_mm(4, 40, 0.5, 0.3, 'cuadrada')
