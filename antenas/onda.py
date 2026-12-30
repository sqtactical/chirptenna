"""La onda radiada, animada (opcional: se pide con un botón, no alarga las simulaciones normales).

`simulacion.simular(..., onda_f=f)` repite la simulación guardando E como fasor en los tres planos centrales, y E y H en
una superficie que envuelve la antena. Dentro del dominio simulado se usa el plano volcado; fuera, el campo sale de las
corrientes equivalentes de esa superficie (principio de Huygens), así que se ven varias longitudes de onda sin agrandar
la simulación. El navegador dibuja Re{E·e^{jωt}} con la amplitud realzada por √r.

Contraste (Yagi de 2,4 GHz): la reconstrucción coincide con el plano simulado, diferencia mediana del 0,3 %.
"""
import base64
import json
import math
import os

import numpy as np

from antenas.i18n import tr

C0 = 299_792_458.0
NX, NY = 192, 144
EJES = 'xyz'
PLANOS = {0: 'onda_yz', 1: 'onda_xz', 2: 'onda_xy'}      # por el eje normal


def _lambda_mm(f):
    return C0/f*1e3


def _holgura(f):
    """Distancia (mm) de la superficie de Huygens a la antena."""
    return max(6.0, _lambda_mm(f)/16)


def margen_minimo(f):
    """Aire (mm) alrededor de la antena para que quepan la superficie y un poco más de plano fuera de ella."""
    return _holgura(f) + _lambda_mm(f)/12


def volcar(csx, malla, estructura, h, f):
    """Añade los volcados de campo. `estructura`: ((x0, y0, z0), (x1, y1, z1)) en mm. Devuelve lo que hace falta para componer."""
    lineas = [np.sort(np.asarray(malla.GetLines(d))) for d in 'xyz']
    lo = [float(v[9]) for v in lineas]                       # justo por dentro de la PML (8 celdas)
    hi = [float(v[-10]) for v in lineas]
    g = _holgura(f)
    si = [float(max(lo[i], estructura[0][i] - g)) for i in range(3)]
    sf = [float(min(hi[i], estructura[1][i] + g)) for i in range(3)]

    def volcado(nombre, tipo, ini, fin):
        csx.AddDump(nombre, dump_type=tipo, frequency=[f], file_type=1, dump_mode=2).AddBox(ini, fin)

    centro = [(estructura[0][i] + estructura[1][i])/2 for i in range(3)]
    for eje, nombre in PLANOS.items():
        ini, fin = list(lo), list(hi)
        ini[eje] = fin[eje] = h + 2.0 if eje == 2 else centro[eje]
        volcado(nombre, 10, ini, fin)
    for eje in range(3):
        for lado, v in (('a', si[eje]), ('b', sf[eje])):
            ini, fin = list(si), list(sf)
            ini[eje] = fin[eje] = v
            volcado(f'onda_E{eje}{lado}', 10, ini, fin)
            volcado(f'onda_H{eje}{lado}', 11, ini, fin)
    return {'lo': lo, 'hi': hi, 'si': si, 'sf': sf, 'centro': centro, 'f': float(f)}


def _leer(ruta, nombre):
    import h5py
    with h5py.File(os.path.join(ruta, nombre + '.h5'), 'r') as fh:
        c = [fh['Mesh/' + d][:]*1e3 for d in 'xyz']           # el volcado va en metros
        return c, fh['FieldData/FD/f0'][()]                  # (3, nx, ny, nz)


def _anchos(u, a, b):
    bordes = np.r_[u[0] - 1e6, (u[1:] + u[:-1])/2, u[-1] + 1e6]
    return np.clip(bordes[1:], a, b) - np.clip(bordes[:-1], a, b)


def fuentes(ruta, f):
    """Fuentes equivalentes de las 6 caras: posiciones (m), J·dS y M·dS, agrupadas hasta ~λ/24."""
    caras = {f'{e}{lado}': (_leer(ruta, f'onda_E{e}{lado}'), _leer(ruta, f'onda_H{e}{lado}')) for e in range(3) for lado in 'ab'}
    lim = [[float(caras[f'{e}{lado}'][0][0][e][0]) for lado in 'ab'] for e in range(3)]
    P, J, M = [], [], []
    for clave, ((c, E), (_, H)) in caras.items():
        e, lado = int(clave[0]), clave[1]
        n = np.zeros(3)
        n[e] = 1 if lado == 'b' else -1
        t = [d for d in range(3) if d != e]
        u, v = c[t[0]], c[t[1]]
        dS = np.outer(_anchos(u, *lim[t[0]]), _anchos(v, *lim[t[1]]))
        Ef = np.moveaxis(np.squeeze(E, axis=1 + e), 0, -1)
        Hf = np.moveaxis(np.squeeze(H, axis=1 + e), 0, -1)
        U, V = np.meshgrid(u, v, indexing='ij')
        pos = np.zeros(U.shape + (3,))
        pos[..., e] = c[e][0]
        pos[..., t[0]], pos[..., t[1]] = U, V
        gu, gv = (max(1, int(round(_lambda_mm(f)/24/max(float(np.mean(np.diff(w))), 1e-6)))) if len(w) > 1 else 1 for w in (u, v))

        def juntar(x):
            ni, nj = -(-x.shape[0]//gu), -(-x.shape[1]//gv)
            y = np.zeros((ni*gu, nj*gv) + x.shape[2:], x.dtype)
            y[:x.shape[0], :x.shape[1]] = x
            return y.reshape((ni, gu, nj, gv) + x.shape[2:]).sum(axis=(1, 3))

        peso = juntar(dS[..., None])
        sel = peso[..., 0] > 0
        P.append(juntar(pos*dS[..., None])[sel]/peso[sel])
        J.append(juntar(np.cross(n, Hf)*dS[..., None])[sel])
        M.append(juntar(-np.cross(n, Ef)*dS[..., None])[sel])
    P, J, M = (np.concatenate(x) for x in (P, J, M))
    return P/1e3, J/1e6, M/1e6                               # mm → m, mm² → m²


def exterior(src, puntos_mm, f, eje, progreso=None):
    """Componente `eje` de E en puntos de fuera de la superficie."""
    P, J, M = src
    P, J, M = P.astype(np.float32), J.astype(np.complex64), M.astype(np.complex64)
    Q = (puntos_mm/1e3).astype(np.float32)
    k = np.float32(2*math.pi*f/C0)
    i1, i2 = (eje + 1) % 3, (eje + 2) % 3
    fuera = np.zeros(len(Q), np.complex64)
    bloque = max(1, 1_500_000//len(P))
    avisado = 0
    for i0 in range(0, len(Q), bloque):
        d = Q[i0:i0 + bloque, None, :] - P[None, :, :]
        r = np.maximum(np.sqrt((d*d).sum(-1)), np.float32(1e-4))
        u = d/r[..., None]
        g = np.exp(-1j*k*r)/(np.float32(4*math.pi)*r)
        ar = (u[..., 0]*J[:, 0] + u[..., 1]*J[:, 1] + u[..., 2]*J[:, 2])*u[..., eje]
        c = 1/r - 1j/(k*r*r)
        ej = np.float32(376.73)*(-(1j*k + c)*(J[:, eje] - ar) + 2*c*ar)
        em = (1j*k + 1/r)*(u[..., i1]*M[:, i2] - u[..., i2]*M[:, i1])
        fuera[i0:i0 + bloque] = (g*(ej + em)).sum(1)
        pct = 100*(i0 + bloque)//len(Q)
        if progreso and pct >= avisado + 10:
            avisado = pct - pct % 10
            progreso(tr('Reconstruyendo la onda: {0} %', min(avisado, 100)))
    return fuera


def _bilineal(x, y, V, qx, qy):
    i = np.clip(np.searchsorted(x, qx) - 1, 0, len(x) - 2)
    j = np.clip(np.searchsorted(y, qy) - 1, 0, len(y) - 2)
    a, b = (qx - x[i])/(x[i + 1] - x[i]), (qy - y[j])/(y[j + 1] - y[j])
    return V[i, j]*(1 - a)*(1 - b) + V[i + 1, j]*a*(1 - b) + V[i, j + 1]*(1 - a)*b + V[i + 1, j + 1]*a*b


def componer(ruta, info, contorno, cobre, direccion, h, progreso=None, nx=NX, ny=NY):
    """Datos de la animación a partir de los volcados.

    cobre: [(z, [contornos])] para dibujarlo. direccion: {'theta', 'phi'} del máximo de radiación (grados) o None.
    """
    f = info['f']
    lam = _lambda_mm(f)
    src = fuentes(ruta, f)
    centro = np.array(info['centro'])
    t, p = (math.radians(direccion['theta']), math.radians(direccion['phi'])) if direccion else (math.pi/2, math.pi/2)
    d = np.array([math.sin(t)*math.cos(p), math.sin(t)*math.sin(p), math.cos(t)])
    lejos = (centro + 3*lam*d)[None, :]
    a = int(np.argmax([abs(exterior(src, lejos, f, e)[0]) for e in range(3)]))     # polarización
    # el otro eje del corte: hacia donde más radia; si da casi igual, el que deja ver la placa de frente
    fuerza = {e: max(abs(exterior(src, (centro + s*3*lam*np.eye(3)[e])[None, :], f, a)[0]) for s in (1, -1)) for e in range(3) if e != a}
    b = max(fuerza, key=fuerza.get)
    if b == 2 and a != 2 and fuerza[1 - a] >= 0.89*fuerza[2]:        # 1 dB
        b = 1 - a
    v, u = (2, a + b - 2) if 2 in (a, b) else (a, b)          # z hacia arriba; visto desde arriba, el haz hacia la derecha
    w = 3 - u - v
    coords, E = _leer(ruta, PLANOS[w])
    plano = np.squeeze(E[a], axis=w)
    cu, cv = coords[u], coords[v]
    if u > v:
        plano = plano.T                                       # que el primer índice sea u
    lo_s, hi_s = np.array(info['si']), np.array(info['sf'])
    tam = hi_s - lo_s - 2*_holgura(f)
    ancho = max(4*lam, 1.6*tam[u], 1.6*tam[v]*nx/ny)
    alto = ancho*ny/nx
    us = np.linspace(centro[u] - ancho/2, centro[u] + ancho/2, nx)
    vs = np.linspace(centro[v] + alto/2, centro[v] - alto/2, ny)      # la fila 0 es la de arriba
    U, V = np.meshgrid(us, vs)
    lo, hi = info['lo'], info['hi']
    dentro = ((U > max(cu[1], lo[u])) & (U < min(cu[-2], hi[u])) & (V > max(cv[1], lo[v])) & (V < min(cv[-2], hi[v])))
    campo = np.zeros(U.shape, complex)
    campo[dentro] = _bilineal(cu, cv, plano, U[dentro], V[dentro])
    Q = np.zeros(((~dentro).sum(), 3))
    Q[:, u], Q[:, v], Q[:, w] = U[~dentro], V[~dentro], coords[w][0]
    campo[~dentro] = exterior(src, Q, f, a, progreso)
    r = np.hypot(U - centro[u], V - centro[v])
    campo *= np.sqrt(np.maximum(r, 0.35*lam))
    campo /= np.percentile(np.abs(campo[r > 0.3*lam]), 96) or 1.0
    campo = np.nan_to_num(campo)
    datos = np.clip(np.r_[campo.real.ravel(), campo.imag.ravel()]*90, -127, 127).astype(np.int8)

    def px(punto, z):
        q = (punto[0], punto[1], z)
        return [round(float((q[u] - us[0])/(us[1] - us[0])), 2), round(float((vs[0] - q[v])/(vs[0] - vs[1])), 2)]

    return {'nx': nx, 'ny': ny, 'b': base64.b64encode(datos.tobytes()).decode(),
            'borde': [px(q, h) for q in contorno],
            'cobre': [[px(q, z) for q in pol] for z, anillos in cobre for pol in anillos],
            'campo': EJES[a], 'plano': EJES[min(u, v)] + EJES[max(u, v)], 'horizontal': EJES[u], 'vertical': EJES[v],
            'ancho_mm': float(ancho), 'f_MHz': round(f/1e6, 3)}


_PAGINA = """<!doctype html><meta charset=utf-8>
<style>body{margin:0;background:#0d1117;color:#e6edf3;font:13px system-ui,sans-serif}
canvas{display:block;width:100%;height:auto}div{display:flex;gap:14px;align-items:center;padding:8px 10px}
button{font:inherit;padding:3px 14px}p{margin:0;padding:0 10px 10px;color:#9da7b3;line-height:1.4}</style>
<canvas id=c></canvas><div><button id=p></button><label><span id=lv></span> <input id=v type=range min=0.1 max=2 step=0.1 value=0.7></label></div>
<p id=nota></p><script>
const D=__DATOS__, T=__TEXTOS__;
const n=D.nx*D.ny, raw=atob(D.b), a=new Int8Array(2*n); for(let i=0;i<2*n;i++)a[i]=raw.charCodeAt(i)<<24>>24;
const E=4, x=c.getContext('2d'), m=document.createElement('canvas'); c.width=D.nx*E; c.height=D.ny*E; m.width=D.nx; m.height=D.ny;
const y=m.getContext('2d'), im=y.createImageData(D.nx,D.ny), q=im.data;
const camino=l=>{x.beginPath(); l.forEach((s,i)=>i?x.lineTo(s[0]*E,s[1]*E):x.moveTo(s[0]*E,s[1]*E)); x.closePath();};
function dibuja(w){const co=Math.cos(w), se=Math.sin(w);
 for(let i=0;i<n;i++){const s=Math.tanh(1.4*(a[i]*co-a[n+i]*se)/90), k=Math.abs(s), col=s>0?[255,92,120]:[56,196,255];
  q[4*i]=13+(col[0]-13)*k; q[4*i+1]=17+(col[1]-17)*k; q[4*i+2]=23+(col[2]-23)*k; q[4*i+3]=255;}
 y.putImageData(im,0,0); x.drawImage(m,0,0,c.width,c.height); x.lineJoin=x.lineCap='round';
 x.fillStyle=x.strokeStyle='#f0b13c'; x.lineWidth=1; for(const pol of D.cobre){camino(pol); x.fill(); x.stroke();}
 camino(D.borde); x.strokeStyle='#e6edf3'; x.lineWidth=1.5; x.stroke();}
let w=0, on=true, ant=null; p.textContent=T.pausa; lv.textContent=T.velocidad; nota.textContent=T.nota;
p.onclick=()=>{on=!on; p.textContent=on?T.pausa:T.seguir;};
window.fase=f=>{on=false; w=f; dibuja(w);};
function paso(t){if(ant!==null&&on){w+=Math.min(t-ant,100)/1000*2*Math.PI*+v.value; dibuja(w);} ant=t; requestAnimationFrame(paso);}
dibuja(0); requestAnimationFrame(paso);
</script>"""


def pagina(datos):
    """La animación como página HTML suelta."""
    nota = tr('Campo eléctrico E{0} en el plano {1} ({2} hacia la derecha, {3} hacia arriba) a {4} MHz, ventana de {5} cm de ancho. '
              'Rojo y azul son signos opuestos. La amplitud se realza con la distancia. Simulado, sin medir.',
              datos['campo'], datos['plano'], datos['horizontal'], datos['vertical'], f"{datos['f_MHz']:g}", f"{datos['ancho_mm']/10:.3g}")
    textos = {'pausa': tr('Pausa'), 'seguir': tr('Seguir'), 'velocidad': tr('Velocidad'), 'nota': nota}

    def seguro(o):
        return json.dumps(o).replace('</', '<\\/')

    return _PAGINA.replace('__DATOS__', seguro(datos)).replace('__TEXTOS__', seguro(textos))
