"""La reconstrucción de la onda (antenas.onda) frente al campo exacto de un dipolo elemental, sin openEMS."""
import math

import numpy as np
import pytest

from antenas import onda

h5py = pytest.importorskip('h5py')
F = 2.44e9
K = 2*math.pi*F/onda.C0
ETA = 376.73


def campos(pos_mm, momento=(1.0, 0.0, 0.0)):
    """E y H exactos de un dipolo elemental en el origen (I·l = momento), convenio e^{jωt}."""
    p = np.asarray(pos_mm, float)/1e3
    r = np.linalg.norm(p, axis=-1)[..., None]
    u = p/r
    a = np.asarray(momento, complex)
    ar = (u @ a)[..., None]*u
    g = np.exp(-1j*K*r)/(4*math.pi*r)
    e = ETA*g*(-(1j*K + 1/r + 1/(1j*K*r*r))*(a - ar) + 2*(1/r + 1/(1j*K*r*r))*ar)
    h = g*(1j*K + 1/r)*np.cross(a, u)
    return e, h


def test_reconstruye_el_campo_de_un_dipolo(tmp_path):
    lado = 20.0
    u = np.arange(-lado, lado + 0.1, 2.5)
    for e in range(3):
        for letra, v in (('a', -lado), ('b', lado)):
            ejes = [u, u, u]
            ejes[e] = np.array([v])
            pos = np.stack(np.meshgrid(*ejes, indexing='ij'), axis=-1)
            for nombre, campo in zip(('E', 'H'), campos(pos)):
                with h5py.File(tmp_path/f'onda_{nombre}{e}{letra}.h5', 'w') as fh:
                    for d, c in zip('xyz', ejes):
                        fh[f'Mesh/{d}'] = c/1e3
                    fh['FieldData/FD/f0'] = np.moveaxis(campo, -1, 0).astype(np.complex64)
    src = onda.fuentes(str(tmp_path), F)
    puntos = np.array([[60.0, 0, 10], [0, 80, 0], [10, -150, 40], [0, 0, 200], [35, 35, 35]])
    for eje in (0, 2):
        exacto = campos(puntos)[0][:, eje]
        rec = onda.exterior(src, puntos, F, eje)
        escala = np.abs(campos(puntos)[0]).max(axis=1)
        assert np.all(np.abs(rec - exacto) < 0.04*escala), np.abs(rec - exacto)/escala


def test_pagina_suelta():
    p = onda.pagina({'nx': 2, 'ny': 2, 'b': '', 'borde': [], 'cobre': [], 'campo': 'x', 'plano': 'xy', 'horizontal': 'y', 'vertical': 'x',
                     'ancho_mm': 100.0, 'f_MHz': 2441.75})
    assert p.startswith('<!doctype html>') and '__DATOS__' not in p and '__TEXTOS__' not in p
