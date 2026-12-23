"""Lector de Gerber (RS-274X) y taladros (Excellon) sin más dependencias que shapely.

Lo usan la web (Pyodide) y el escritorio para integrar una antena en una placa ya hecha (`integrar.py`). Todo en mm y en
las coordenadas del propio fichero. Al escribir **no se rehace el Gerber**: se añade al final (`anadir`), así lo que hizo
el programa de diseño queda tal cual y solo cambia lo que se pide.
"""
import io
import json
import math
import os
import re
import zipfile

from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import polygonize, unary_union

from .i18n import tr

PULGADA = 25.4
MAX_BYTES = 60_000_000          # tope descomprimido: un zip manipulado no puede llenar la memoria
MAX_FICHEROS = 200
PASO_ARCO = math.radians(6)


class ErrorGerber(ValueError):
    """El fichero no se puede leer con seguridad (se dice por qué)."""


# ------------------------------------------------------------------ expresiones de las macros
_TOKEN = re.compile(r'\s*(?:(\d+\.?\d*|\.\d+)|\$(\d+)|([-+xX/()]))')


def _evaluar(expr, var):
    """Aritmética de las macros de apertura (+ − x / y paréntesis), sin `eval`."""
    toks, i = [], 0
    expr = expr.strip()
    while i < len(expr):
        m = _TOKEN.match(expr, i)
        if not m:
            raise ErrorGerber(tr('Expresión de macro no reconocida: {0}', expr))
        toks.append(float(m.group(1)) if m.group(1) else var.get(int(m.group(2)), 0.0) if m.group(2) else m.group(3).lower())
        i = m.end()
    pos = 0

    def ver():
        return toks[pos] if pos < len(toks) else None

    def factor():
        nonlocal pos
        t = ver()
        pos += 1
        if t == '-':
            return -factor()
        if t == '+':
            return factor()
        if t == '(':
            v = suma()
            pos += 1
            return v
        if not isinstance(t, float):
            raise ErrorGerber(tr('Expresión de macro no reconocida: {0}', expr))
        return t

    def producto():
        nonlocal pos
        v = factor()
        while ver() in ('x', '/') and not isinstance(ver(), float):
            op = toks[pos]
            pos += 1
            b = factor()
            v = v*b if op == 'x' else v/b
        return v

    def suma():
        nonlocal pos
        v = producto()
        while ver() in ('+', '-') and not isinstance(ver(), float):
            op = toks[pos]
            pos += 1
            b = producto()
            v = v + b if op == '+' else v - b
        return v
    return suma()


def _circulo(x, y, d):
    return Point(x, y).buffer(d/2, 16) if d > 0 else Polygon()


def _macro(cuerpo, params, k):
    """Geometría de una macro de apertura (primitivas 1, 4, 5, 7, 20 y 21), en mm."""
    var = {i + 1: v for i, v in enumerate(params)}
    geo = Polygon()
    for orden in cuerpo:
        orden = orden.strip()
        if not orden or orden.startswith('0'):
            continue
        if orden.startswith('$'):
            nombre, expr = orden.split('=', 1)
            var[int(nombre[1:])] = _evaluar(expr, var)
            continue
        v = [_evaluar(c, var) for c in orden.split(',')]
        cod, a = int(v[0]), v[1:]
        expo, giro = 1, 0.0
        if cod == 1:
            expo, g = a[0], _circulo(a[2]*k, a[3]*k, a[1]*k)
            giro = a[4] if len(a) > 4 else 0
        elif cod in (2, 20):
            linea = LineString([(a[2]*k, a[3]*k), (a[4]*k, a[5]*k)])
            expo, g, giro = a[0], (linea.buffer(a[1]*k/2, cap_style='flat') if linea.length > 0 else Polygon()), a[6]
        elif cod == 21:
            expo, g, giro = a[0], box((a[3] - a[1]/2)*k, (a[4] - a[2]/2)*k, (a[3] + a[1]/2)*k, (a[4] + a[2]/2)*k), a[5]
        elif cod == 4:
            n = int(a[1])
            pts = [(a[2 + 2*i]*k, a[3 + 2*i]*k) for i in range(n + 1)]
            expo, g, giro = a[0], Polygon(pts).buffer(0), a[4 + 2*n]
        elif cod == 5:
            n, r = int(a[1]), a[4]/2
            expo = a[0]
            g = Polygon([((a[2] + r*math.cos(2*math.pi*i/n))*k, (a[3] + r*math.sin(2*math.pi*i/n))*k) for i in range(n)])
            giro = a[5]
        elif cod == 7:
            g = _circulo(a[0]*k, a[1]*k, a[2]*k).difference(_circulo(a[0]*k, a[1]*k, a[3]*k))
            r, h = a[2]*k, a[4]*k/2
            g = g.difference(unary_union([box(a[0]*k - r, a[1]*k - h, a[0]*k + r, a[1]*k + h), box(a[0]*k - h, a[1]*k - r, a[0]*k + h, a[1]*k + r)]))
            giro = a[5]
        else:
            raise ErrorGerber(tr('Primitiva de macro {0} no admitida.', cod))
        if giro:
            g = affinity.rotate(g, giro, origin=(0, 0))
        geo = geo.union(g) if expo else geo.difference(g)
    return geo


def _apertura(forma, mods, macros, k):
    """(geometría centrada en el origen, diámetro si es un círculo macizo)."""
    if forma in macros:
        return _macro(macros[forma], mods, k), None
    m = [v*k for v in mods]
    if forma == 'C':
        g, hueco, d = _circulo(0, 0, m[0]), m[1:2], m[0]
    elif forma == 'R':
        g, hueco, d = box(-m[0]/2, -m[1]/2, m[0]/2, m[1]/2), m[2:3], None
    elif forma == 'O':
        r = min(m[0], m[1])/2
        dx, dy = m[0]/2 - r, m[1]/2 - r
        g = (LineString([(-dx, -dy), (dx, dy)]).buffer(r, 16) if dx + dy > 1e-9 else _circulo(0, 0, 2*r))
        hueco, d = m[2:3], None
    elif forma == 'P':
        n, rot = int(mods[1]), math.radians(mods[2]) if len(mods) > 2 else 0.0
        g = Polygon([(m[0]/2*math.cos(rot + 2*math.pi*i/n), m[0]/2*math.sin(rot + 2*math.pi*i/n)) for i in range(n)])
        hueco, d = m[3:4], None
    else:
        raise ErrorGerber(tr('Apertura «{0}» no definida en el fichero.', forma))
    if hueco and hueco[0] > 0:
        g, d = g.difference(_circulo(0, 0, hueco[0])), None
    return g, d


def _arco(p0, p1, centro, horario):
    a0 = math.atan2(p0[1] - centro[1], p0[0] - centro[0])
    a1 = math.atan2(p1[1] - centro[1], p1[0] - centro[0])
    r0, r1 = math.dist(p0, centro), math.dist(p1, centro)
    if horario:
        barrido = (a0 - a1) % (2*math.pi)
    else:
        barrido = (a1 - a0) % (2*math.pi)
    if barrido < 1e-9:
        barrido = 2*math.pi
    n = max(2, int(math.ceil(barrido/PASO_ARCO)))
    s = -1 if horario else 1
    pts = [(centro[0] + (r0 + (r1 - r0)*i/n)*math.cos(a0 + s*barrido*i/n),
            centro[1] + (r0 + (r1 - r0)*i/n)*math.sin(a0 + s*barrido*i/n)) for i in range(1, n)]
    return pts + [p1]


# ------------------------------------------------------------------ Gerber
def _bloques(texto):
    """Órdenes del fichero: ('ext', [partes]) para %…% y ('orden', texto) para el resto."""
    i, n = 0, len(texto)
    while i < n:
        c = texto[i]
        if c == '%':
            j = texto.find('%', i + 1)
            if j < 0:
                raise ErrorGerber(tr('Gerber cortado: falta el cierre de una orden «%».'))
            yield 'ext', [p.replace('\n', '').replace('\r', '').strip() for p in texto[i + 1:j].split('*') if p.strip()]
            i = j + 1
        elif c.isspace():
            i += 1
        else:
            j = texto.find('*', i)
            if j < 0:
                return
            yield 'orden', texto[i:j].replace('\n', '').replace('\r', '').strip()
            i = j + 1


_COORD = re.compile(r'([XYIJ])([-+]?\d+)')


def leer_gerber(texto):
    """Lee un Gerber. Devuelve un dict:

    `cobre` (geometría final, con las polaridades aplicadas), `pads` [(x, y, polígono, red, pin)] de los destellos,
    `trazos` [(puntos, ancho)] y `formato` (lo que hace falta para añadir al final con `anadir`).
    """
    ent, dec, omite, k = None, None, 'L', None
    macros, aperturas = {}, {}
    actual, x, y = None, 0.0, 0.0
    modo, cuadrante, region, oscuro, op = 1, False, False, True, 2
    capas, grupo = [], []                         # [(oscuro, [geometrías])]
    pads, trazos, contorno, contornos = [], [], [], []
    funcion, atributos, fin = None, False, False
    red, pin = '', ''                             # atributos X2 del objeto (%TO.N y %TO.P), si los hay

    def cerrar():
        nonlocal grupo
        if grupo:
            capas.append((oscuro, grupo))
            grupo = []

    def valor(txt):
        signo = -1 if txt.startswith('-') else 1
        d = txt.lstrip('+-')
        if omite == 'T':
            d = d.ljust(ent + dec, '0')
        return signo*int(d)/10**dec*k

    def cerrar_contorno():
        nonlocal contorno
        if len(contorno) >= 3:
            contornos.append(contorno)
        contorno = []

    for tipo, orden in _bloques(texto):
        if tipo == 'ext':
            if not orden:
                continue
            p0 = orden[0]
            if p0.startswith('AM'):
                macros[p0[2:]] = orden[1:]
                continue
            for p in orden:
                if p.startswith('FS'):
                    m = re.match(r'FS([LTD]?)([AI]?).*?X(\d)(\d)Y(\d)(\d)', p)
                    if not m or m.group(2) == 'I':
                        raise ErrorGerber(tr('Formato de coordenadas no admitido: {0}', p))
                    omite, ent, dec = m.group(1) or 'L', int(m.group(3)), int(m.group(4))
                elif p.startswith('MO'):
                    k = 1.0 if p[2:4] == 'MM' else PULGADA
                elif p.startswith('ADD'):
                    m = re.match(r'ADD(\d+)([^,]+)(?:,(.*))?$', p)
                    mods = [float(v) for v in re.split('[Xx]', m.group(3))] if m.group(3) else []
                    aperturas[int(m.group(1))] = _apertura(m.group(2), mods, macros, k or 1.0)
                elif p.startswith('LP'):
                    nuevo = p[2:3] != 'C'
                    if nuevo != oscuro:
                        cerrar()
                        oscuro = nuevo
                elif p.startswith('SR'):
                    if re.search(r'[XY]([2-9]|1\d)', p.split('I')[0]):
                        raise ErrorGerber(tr('El Gerber es un panel (repetición de placas): sube el de una sola placa.'))
                elif p.startswith('AB'):
                    raise ErrorGerber(tr('El Gerber usa aperturas de bloque, que este programa no lee.'))
                elif p.startswith(('LM', 'LR', 'LS')):
                    if p not in ('LMN', 'LR0', 'LR0.0', 'LS1', 'LS1.0'):
                        raise ErrorGerber(tr('El Gerber usa aperturas giradas o escaladas ({0}), que este programa no lee.', p))
                elif p.startswith('IPNEG'):
                    raise ErrorGerber(tr('El Gerber es un plano en negativo: expórtalo en positivo.'))
                elif p.startswith('TF.FileFunction'):
                    funcion = p.split(',')[1:]
                elif p.startswith('TO'):
                    atributos = True
                    if p.startswith('TO.N,'):
                        red = p[5:]
                    elif p.startswith('TO.P,'):
                        pin = '_'.join(p[5:].split(',')[:2])
                elif p.startswith('TD'):
                    red, pin = ('' if p in ('TD', 'TD.N') else red), ('' if p in ('TD', 'TD.P') else pin)
            continue
        if orden.startswith(('G04', 'G4 ')):
            m = re.search(r'TF\.FileFunction,([^*]+)', orden)      # KiCad en modo X1: el atributo va en un comentario
            if m:
                funcion = m.group(1).strip().split(',')
            continue
        resto = orden
        while True:
            m = re.match(r'G0*(\d+)', resto)
            if not m:
                break
            g = int(m.group(1))
            resto = resto[m.end():]
            if g in (1, 2, 3):
                modo = g
            elif g == 36:
                region, contorno, contornos = True, [], []
            elif g == 37:
                cerrar_contorno()
                if contornos:
                    # cada contorno de la región es independiente (los huecos van con un corte de ancho cero)
                    grupo.extend(q for q in (Polygon(c).buffer(0) for c in contornos) if not q.is_empty)
                region, contornos = False, []
            elif g == 74:
                cuadrante = True
            elif g == 75:
                cuadrante = False
            elif g == 70:
                k = PULGADA
            elif g == 71:
                k = 1.0
            elif g == 91:
                raise ErrorGerber(tr('Formato de coordenadas no admitido: {0}', 'G91'))
        if re.match(r'M0*2', resto):
            fin = True
            break
        md = re.search(r'D0*(\d+)$', resto)
        d = int(md.group(1)) if md else None
        if d is not None and d >= 10:
            if d not in aperturas:
                raise ErrorGerber(tr('Apertura «{0}» no definida en el fichero.', f'D{d}'))
            actual = aperturas[d]
            continue
        coord = dict(_COORD.findall(resto))
        if d is None and not coord:
            continue
        if ent is None or k is None:
            raise ErrorGerber(tr('El Gerber no indica las unidades o el formato (RS-274X): expórtalo de nuevo.'))
        op = d if d is not None else op
        nx = valor(coord['X']) if 'X' in coord else x
        ny = valor(coord['Y']) if 'Y' in coord else y
        if op == 2:
            if region:
                cerrar_contorno()
        elif op == 1:
            if modo == 1:
                pts = [(nx, ny)]
            else:
                ci, cj = valor(coord.get('I', '0')), valor(coord.get('J', '0'))
                if cuadrante:
                    # un solo cuadrante: I y J sin signo; el centro bueno es el que iguala los radios con arco ≤ 90°
                    cand = []
                    for sx in (1, -1):
                        for sy in (1, -1):
                            c = (x + sx*abs(ci), y + sy*abs(cj))
                            a0, a1 = math.atan2(y - c[1], x - c[0]), math.atan2(ny - c[1], nx - c[0])
                            b = ((a0 - a1) if modo == 2 else (a1 - a0)) % (2*math.pi)
                            if b <= math.pi/2 + 1e-3:
                                cand.append((abs(math.dist((x, y), c) - math.dist((nx, ny), c)), c))
                    centro = min(cand)[1] if cand else (x + ci, y + cj)
                else:
                    centro = (x + ci, y + cj)
                pts = _arco((x, y), (nx, ny), centro, modo == 2)
            if region:
                if not contorno:
                    contorno = [(x, y)]
                contorno.extend(pts)
            elif actual is not None:
                linea = [(x, y)] + pts
                geo, diam = actual
                if diam is not None:
                    trazos.append((linea, diam))
                    if diam > 0:
                        ls = LineString(linea)
                        grupo.append(ls.buffer(diam/2, 8) if ls.length > 0 else _circulo(x, y, diam))
                else:
                    # apertura no redonda arrastrada: envolvente de cada tramo
                    for (ax, ay), (bx, by) in zip(linea, linea[1:]):
                        grupo.append(unary_union([affinity.translate(geo, ax, ay), affinity.translate(geo, bx, by)]).convex_hull)
                    trazos.append((linea, min(geo.bounds[2] - geo.bounds[0], geo.bounds[3] - geo.bounds[1])))
        elif op == 3 and actual is not None and not actual[0].is_empty:
            forma = affinity.translate(actual[0], nx, ny)
            grupo.append(forma)
            if oscuro:
                pads.append((nx, ny, forma, red, pin))
        x, y = nx, ny
    cerrar()
    if ent is None:
        raise ErrorGerber(tr('No es un Gerber RS-274X válido.'))
    cobre = Polygon()
    for osc, geos in capas:
        u = unary_union(geos)
        cobre = cobre.union(u) if osc else cobre.difference(u)
    return {'cobre': cobre.buffer(0), 'pads': pads, 'trazos': trazos, 'funcion': funcion,
            'formato': {'ent': ent, 'dec': dec, 'omite': omite, 'k': k, 'atributos': atributos, 'fin': fin}}


def _piezas(geom):
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == 'Polygon':
        return [geom]
    return [q for q in getattr(geom, 'geoms', []) if q.geom_type == 'Polygon' and q.area > 1e-6]


def anadir(texto, pasos, comentario='Chirptenna'):
    """El mismo Gerber con regiones añadidas al final. pasos: [('quitar'|'poner', geometría en mm)], en orden.

    Los huecos de un polígono se escriben partiéndolo (`sin_agujeros`): dentro de «poner» no se pueden borrar sin tocar lo de abajo.
    """
    from .geometria import sin_agujeros
    f = leer_formato(texto)
    corte = [m.start() for m in re.finditer(r'(?:^|(?<=[*%\s]))M0*[02]\*', texto)]
    pos = corte[-1] if corte else len(texto)

    def num(v):
        n = int(round(v/f['k']*10**f['dec']))
        if f['omite'] == 'T':                     # ceros finales omitidos: se escriben todas las cifras
            return ('-' if n < 0 else '') + str(abs(n)).rjust(f['ent'] + f['dec'], '0')
        return str(n)
    out = [f'G04 {comentario}: inicio*']
    if f['atributos']:
        out.append('%TD*%')                       # que las regiones nuevas no hereden la red del último objeto
    for accion, geom in pasos:
        out.append('%LPC*%' if accion == 'quitar' else '%LPD*%')
        for pol in _piezas(geom):
            for t in sin_agujeros(pol):
                c = list(t.exterior.coords)
                out += ['G36*', 'G01*', f'X{num(c[0][0])}Y{num(c[0][1])}D02*']
                out += [f'X{num(a)}Y{num(b)}D01*' for a, b in c[1:]]
                out.append('G37*')
    out += ['%LPD*%', f'G04 {comentario}: fin*', '']
    return texto[:pos] + ('' if texto[:pos].endswith('\n') else '\n') + '\n'.join(out) + (texto[pos:] or 'M02*\n')


def leer_formato(texto):
    """Formato de coordenadas y unidades de un Gerber (sin leer la geometría)."""
    m = re.search(r'%FS([LTD]?)A.*?X(\d)(\d)Y\d\d\*', texto)
    u = re.search(r'%MO(MM|IN)\*', texto)
    if not m:
        raise ErrorGerber(tr('No es un Gerber RS-274X válido.'))
    g = re.findall(r'G7([01])\*', texto)
    k = (1.0 if u.group(1) == 'MM' else PULGADA) if u else (1.0 if g and g[-1] == '1' else PULGADA)
    return {'ent': int(m.group(2)), 'dec': int(m.group(3)), 'omite': m.group(1) or 'L', 'k': k, 'atributos': '%TO' in texto}


def contorno_de(g):
    """Polígono de la placa a partir de la capa de contorno: el eje de las líneas (o las regiones), el mayor menos sus recortes."""
    lineas = [[(round(a, 3), round(b, 3)) for a, b in pts] for pts, _ in g['trazos']]
    lineas = [l for l in lineas if len(set(l)) > 1]
    if not lineas:
        piezas = _piezas(g['cobre'])
        return max(piezas, key=lambda p: p.area) if piezas else None
    piezas = []
    caja = MultiPoint([p for l in lineas for p in l]).envelope.area
    for tol in (0.05, 0.2, 0.5):                   # hay contornos de EasyEDA con las esquinas abiertas 0,16 mm
        unidas = [LineString(l) for l in _unir_extremos(lineas, tol)]
        piezas = sorted((p for p in polygonize(unary_union(unidas)) if p.area > 0.05), key=lambda p: -p.area)
        if piezas and Polygon(piezas[0].exterior).area > 0.3*caja:
            break
    if not piezas:
        return None
    # el exterior es la envolvente de la unión; lo que queda encerrado en una cara mayor es un recorte
    ext = max(_piezas(unary_union([Polygon(p.exterior) for p in piezas])), key=lambda p: p.area)
    ext = Polygon(ext.exterior)
    huecos = [p for p in piezas if Polygon(p.exterior).area < 0.9*ext.area and _es_recorte(p, piezas)]
    return ext.difference(unary_union(huecos)) if huecos else ext


def _es_recorte(p, piezas):
    """Una cara es un recorte si su borde es un hueco de otra cara mayor (y no una partición de la placa)."""
    borde = Polygon(p.exterior)
    for q in piezas:
        if q is p or q.area <= p.area:
            continue
        for h in q.interiors:
            if Polygon(h).buffer(0.01).contains(borde):
                return True
    return False


def _unir_extremos(lineas, tol=0.05):
    """Junta los extremos que casi se tocan (EasyEDA deja esquinas a unas micras): sin eso el contorno no cierra."""
    nodos = []

    def nodo(p):
        for q in nodos:
            if abs(q[0] - p[0]) < tol and abs(q[1] - p[1]) < tol:
                return q
        nodos.append(p)
        return p
    out = []
    for l in lineas:
        a, b = nodo(l[0]), nodo(l[-1])
        medio = [p for p in l[1:-1] if math.dist(p, a) > 1e-6 and math.dist(p, b) > 1e-6]
        if a != b or medio:
            out.append([a] + medio + [b])
    return out


# ------------------------------------------------------------------ Excellon
def leer_taladros(texto, nombre=''):
    """Taladros: {'agujeros': [{'x','y','d','linea','ranura'}], 'metalizado': bool, 'lineas': [...]}. Todo en mm."""
    k, dec, ceros = None, None, 'L'
    herr, actual, x, y = {}, None, 0.0, 0.0
    lineas = texto.splitlines()
    agujeros, cabecera, fresa, ini = [], True, False, None
    arriba = texto.upper()
    metal = not (re.search(r'NON[-_ ]?PLATED|TYPE=NON|NONPLATED', arriba) or re.search(r'NPTH|NON[-_ ]?PLATED', nombre.upper()))
    m = re.search(r'FORMAT=\{?(-?\d*):(-?\d+)', arriba) or re.search(r'FILE_FORMAT=(\d):(\d)', arriba)
    if m:
        dec = abs(int(m.group(2)))

    def num(t):
        if '.' in t:
            return float(t)*k
        d = dec if dec is not None else (3 if k == 1.0 else 4)
        signo, c = (-1 if t.startswith('-') else 1), t.lstrip('+-')
        if ceros == 'L':                           # LZ: se conservan los ceros iniciales, faltan los finales
            c = c.ljust(d + (3 if k == 1.0 else 2), '0')
        return signo*int(c)/10**d*k
    for n, cruda in enumerate(lineas):
        l = cruda.split(';')[0].strip().upper()
        if not l:
            continue
        if l.startswith(('METRIC', 'M71')):
            k = 1.0
        elif l.startswith(('INCH', 'M72')):
            k = PULGADA
        if l.startswith(('METRIC', 'INCH')):
            if ',TZ' in l:
                ceros = 'T'
            mf = re.search(r'0+\.(0+)', l)
            if mf:
                dec = len(mf.group(1))
            continue
        mt = re.match(r'T0*(\d+)(?:[FS]\d+)*C([\d.]+)', l)
        if mt:
            herr[int(mt.group(1))] = float(mt.group(2))*(k or 1.0)
            continue
        if l in ('%', 'M95'):
            cabecera = False
            continue
        if re.fullmatch(r'T\d+', l):
            actual = int(l[1:]) or None
            continue
        if l.startswith(('M15',)):
            fresa, ini = True, (x, y)
            continue
        if l.startswith(('M16', 'M17')):
            fresa = False
            continue
        if l.startswith('G05') or l == 'G81':
            fresa, ini = False, None
        if l.startswith('R') and re.match(r'R\d', l):
            raise ErrorGerber(tr('Los taladros usan repeticiones, que este programa no lee.'))
        if l.startswith(('G91', 'ICI,ON')):
            raise ErrorGerber(tr('Formato de coordenadas no admitido: {0}', l))
        if cabecera and not re.match(r'(G0*\d+)?[XY]', l):
            continue
        partes = l.split('G85')
        puntos = []
        for parte in partes:
            c = dict(re.findall(r'([XY])([-+]?[\d.]+)', parte))
            if not c:
                continue
            if k is None:
                k = PULGADA
            x = num(c['X']) if 'X' in c else x
            y = num(c['Y']) if 'Y' in c else y
            puntos.append((x, y))
        if not puntos:
            continue
        if re.match(r'G0*0(?!\d)', l) or l.startswith('G00'):
            ini = puntos[-1]
            continue
        d = herr.get(actual, 0.0)
        if len(puntos) == 2:
            a, b = puntos
        elif fresa and ini is not None:
            a, b = ini, puntos[-1]
            ini = b
        else:
            a = b = puntos[0]
        agujeros.append({'x': (a[0] + b[0])/2, 'y': (a[1] + b[1])/2, 'd': d, 'linea': n,
                         'ranura': None if a == b else (a, b)})
    return {'agujeros': agujeros, 'metalizado': metal, 'lineas': lineas}


def forma_taladro(a):
    return LineString(a['ranura']).buffer(a['d']/2, 12) if a['ranura'] else _circulo(a['x'], a['y'], a['d'])


def quitar_taladros(texto, quitar):
    """El mismo fichero de taladros sin los de `quitar` (índices de línea). Solo si las coordenadas son completas."""
    lineas = texto.splitlines(keepends=True)
    for i in quitar:
        for sig in lineas[i + 1:]:
            l = sig.strip().upper()
            if 'X' in l or 'Y' in l:
                if not ('X' in l and 'Y' in l) and not l.startswith(('M', 'T', '%')):
                    raise ErrorGerber(tr('Los taladros usan coordenadas abreviadas: quita a mano las vías de la zona de la antena.'))
                break
    fuera = set(quitar)
    return ''.join(l for i, l in enumerate(lineas) if i not in fuera)


def escribir_taladros(vias, d):
    """Fichero Excellon nuevo (métrico, con punto decimal) con vías metalizadas de diámetro d."""
    return '\n'.join(['M48', '; #@! TF.FileFunction,Plated,1,2,PTH', ';TYPE=PLATED', ';Chirptenna', 'METRIC,LZ,0000.00000', f'T01C{d:.5f}', '%', 'G05', 'G90', 'T01']
                     + [f'X{x:.5f}Y{y:.5f}' for x, y in vias] + ['T00', 'M30', ''])


# ------------------------------------------------------------------ zip completo
def _papel(nombre, funcion):
    """Qué es cada fichero: ('cobre', n) · 'contorno' · ('mascara', 'T'|'B') · ('pasta', …) · ('serigrafia', …) · None."""
    if funcion:
        f = [c.strip() for c in funcion]
        if f[0] == 'Copper' and len(f) > 1:
            n = int(re.sub(r'\D', '', f[1]) or 0)
            lado = f[2] if len(f) > 2 else ''
            return ('cobre', 'T' if lado == 'Top' or n == 1 else 'B' if lado == 'Bot' else n)
        if f[0] == 'Profile':
            return ('contorno', '')
        lado = 'B' if 'Bot' in f else 'T'
        return {'Soldermask': ('mascara', lado), 'Paste': ('pasta', lado), 'Legend': ('serigrafia', lado)}.get(f[0])
    base = os.path.basename(nombre).lower()
    ext = os.path.splitext(base)[1][1:]
    if re.search(r'assembly|drill|document|custom|courtyard|fab|mechanical', base):
        return None
    if ext in ('txt', 'json', 'drl', 'xln', 'pdf', 'csv', 'gbrjob', 'html', 'md', 'rpt'):
        return None
    exts = {'gtl': ('cobre', 'T'), 'cmp': ('cobre', 'T'), 'gbl': ('cobre', 'B'), 'sol': ('cobre', 'B'), 'gko': ('contorno', ''), 'gm1': ('contorno', ''), 'gml': ('contorno', ''),
            'gts': ('mascara', 'T'), 'stc': ('mascara', 'T'), 'gbs': ('mascara', 'B'), 'sts': ('mascara', 'B'), 'gtp': ('pasta', 'T'), 'gbp': ('pasta', 'B'),
            'gto': ('serigrafia', 'T'), 'gbo': ('serigrafia', 'B')}
    if ext in exts:
        return exts[ext]
    m = re.fullmatch(r'gl?(\d+)', ext) or re.search(r'(?:inner|in)[_\- ]?(?:layer)?[_\- ]?(\d+)', base)
    if m:
        return ('cobre', int(m.group(1)) + 1)
    if re.search(r'edge|outline|profile|contour|board', base):
        return ('contorno', '')
    lado = 'B' if re.search(r'bottom|bot(?![a-z])|b[_.]|back', base) else 'T'
    if 'mask' in base:
        return ('mascara', lado)
    if 'paste' in base:
        return ('pasta', lado)
    if re.search(r'silk|legend', base):
        return ('serigrafia', lado)
    if re.search(r'copper|[fb][_.]cu|top|bottom', base):
        return ('cobre', lado)
    return None


def leer_zip(datos):
    """Lee el zip de fabricación. Devuelve `ficheros` {nombre: bytes}, `capas` (orden de arriba abajo), `contorno`, `mascara`, `pasta`, `taladros`."""
    try:
        z = zipfile.ZipFile(io.BytesIO(datos))
    except zipfile.BadZipFile:
        raise ErrorGerber(tr('El archivo no es un .zip válido.')) from None
    infos = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX')]
    if len(infos) > MAX_FICHEROS or sum(i.file_size for i in infos) > MAX_BYTES:
        raise ErrorGerber(tr('El .zip es demasiado grande para ser el de una placa.'))
    ficheros = {i.filename: z.read(i) for i in infos}
    return interpretar(ficheros)


def _pines_easyeda(crudo):
    """Pines con su red de `FlyingProbeTesting.json` (EasyEDA lo mete en el zip): [(x, y, cara, pin, red)] en mm."""
    try:
        d = json.loads(crudo.decode('utf-8-sig'))
        k = 0.0254 if d.get('lengthUnit') == 'mil' else 1.0
        i = [d['pins']['fields'].index(c) for c in ('PIN_X', 'PIN_Y', 'LAYER', 'PIN_NAME', 'NET_NAME')]
        return [(float(f[i[0]])*k, float(f[i[1]])*k, str(f[i[2]]), str(f[i[3]]), str(f[i[4]])) for f in d['pins']['rows']]
    except (KeyError, ValueError, TypeError, IndexError, AttributeError):
        return []


def interpretar(ficheros):
    capas, extra, taladros, avisos, pines = {}, {}, {}, [], []
    for nombre, crudo in ficheros.items():
        if os.path.basename(nombre) == 'FlyingProbeTesting.json':
            pines = _pines_easyeda(crudo)
            continue
        texto = crudo.decode('utf-8', errors='replace')
        cab = texto[:4000]
        if re.search(r'^M48', cab, re.M) or (nombre.lower().endswith(('.drl', '.xln')) and '%FS' not in cab):
            taladros[nombre] = dict(leer_taladros(texto, os.path.basename(nombre)), texto=texto)
            continue
        if '%FS' not in cab:
            continue
        m = re.search(r'TF\.FileFunction,([^*]+)', cab)
        papel = _papel(nombre, m.group(1).split(',') if m else None)
        if papel is None:
            continue
        tipo, lado = papel
        if tipo == 'serigrafia':                 # no hace falta para nada y es lo más pesado de leer
            continue
        try:
            g = leer_gerber(texto)
        except ErrorGerber as ex:
            raise ErrorGerber(f'{os.path.basename(nombre)}: {ex}') from None
        g.update(nombre=nombre, texto=texto)
        if tipo == 'cobre':
            if lado in capas:
                avisos.append(tr('Hay dos ficheros para la misma capa de cobre: se usa «{0}».', os.path.basename(capas[lado]['nombre'])))
                continue
            capas[lado] = g
        else:
            extra.setdefault((tipo, lado), g)
    if 'T' not in capas or 'B' not in capas:
        raise ErrorGerber(tr('Falta el cobre de la cara superior o inferior: hacen falta las dos para tener una masa debajo de la línea.'))
    orden = ['T'] + sorted(c for c in capas if isinstance(c, int)) + ['B']
    contorno = contorno_de(extra[('contorno', '')]) if ('contorno', '') in extra else None
    if contorno is None:
        todo = unary_union([g['cobre'] for g in capas.values()])
        contorno = box(*todo.bounds).buffer(0.3, join_style='mitre')
        avisos.append(tr('No se encuentra el contorno de la placa: se usa el rectángulo que rodea el cobre. Comprueba que coincide.'))
    if not taladros:
        avisos.append(tr('No hay fichero de taladros: no se puede saber qué une las dos caras.'))
    return {'ficheros': ficheros, 'orden': orden, 'capas': capas, 'contorno': contorno, 'taladros': taladros, 'avisos': avisos, 'pines': pines,
            'mascara': {l: extra.get(('mascara', l)) for l in 'TB'}, 'pasta': {l: extra.get(('pasta', l)) for l in 'TB'}}


__all__ = ['ErrorGerber', 'leer_gerber', 'leer_taladros', 'leer_zip', 'interpretar', 'anadir', 'quitar_taladros', 'escribir_taladros',
           'forma_taladro', 'contorno_de']
